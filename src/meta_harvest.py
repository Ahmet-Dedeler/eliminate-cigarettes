"""
Harvest nicotine/tobacco advertising from Meta's Ad Library API.

The Ad Library API exists because the EU Digital Services Act (Art. 39)
requires very large platforms to publish a public repository of the ads they
serve. Meta's API returns ads of any type that were delivered to the EU, the
UK or Brazil during the past year, with EU-specific reach and targeting data.

Meta's advertising standards prohibit tobacco and nicotine advertising:

    "Ads must not promote the sale or use of tobacco or nicotine products
     and related paraphernalia."
    -- https://transparency.meta.com/policies/ad-standards/restricted-goods-services/tobacco-related-products/

The API needs an access token from an account whose identity has been
confirmed (https://www.facebook.com/ads/library/api/). The token is read from
META_ACCESS_TOKEN and is never printed or stored: snapshot URLs and paging
links carry it in their query string, so it is stripped before anything is
written to the database.

    META_ACCESS_TOKEN=... python3 src/meta_harvest.py --regions FR,DE --days 365
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sqlite3
import sys
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests

GRAPH = "https://graph.facebook.com"
DEFAULT_API_VERSION = "v23.0"
PAGE_SIZE = 100

FIELDS = [
    "id",
    "page_id",
    "page_name",
    "ad_creative_bodies",
    "ad_creative_link_titles",
    "ad_creative_link_descriptions",
    "ad_delivery_start_time",
    "ad_delivery_stop_time",
    "ad_snapshot_url",
    "publisher_platforms",
    "languages",
    "eu_total_reach",
    "beneficiary_payers",
    "target_ages",
    "target_gender",
    "target_locations",
]

# Same search terms as tiktok_harvest.py. The API does not translate keywords,
# so "nikotin" is kept to catch ads written in German, Swedish or Danish.
TERMS_GENERIC = ["vape", "puff", "nicotine", "e-cigarette", "snus", "nikotin", "cigarette"]
TERMS_BRAND = ["velo", "zyn", "vuse", "iqos", "elfbar", "lost mary", "glo", "nordic spirit"]

# Terms that are ambiguous in some languages and need classifier confirmation
# rather than being trusted on keyword match alone. "velo" is French for bicycle;
# "puff" is a common English word; "glo" appears in unrelated brand names.
AMBIGUOUS = {"velo", "puff", "glo", "zyn"}

# Same default regions as tiktok_harvest.py. GB is kept: unlike Google's
# archive, Meta's API covers ads delivered to the UK as well as the EU.
DEFAULT_REGIONS = "FR,DE,IT,ES,GB,PL,NL,SE"

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "ads.db"

# Same tables as tiktok_harvest.py, so both harvesters share ads.db.
SCHEMA = """
CREATE TABLE IF NOT EXISTS ads (
    ad_id            TEXT PRIMARY KEY,
    platform         TEXT NOT NULL,
    region           TEXT NOT NULL,
    advertiser       TEXT,
    advertiser_id    TEXT,
    ad_text          TEXT,
    first_shown      TEXT,
    last_shown       TEXT,
    video_url        TEXT,
    audience_size    TEXT,
    matched_term     TEXT,
    ambiguous        INTEGER DEFAULT 0,
    raw              TEXT,
    harvested_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ads_region     ON ads(region);
CREATE INDEX IF NOT EXISTS idx_ads_advertiser ON ads(advertiser);
CREATE INDEX IF NOT EXISTS idx_ads_last_shown ON ads(last_shown);

CREATE TABLE IF NOT EXISTS harvest_log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    region       TEXT,
    term         TEXT,
    total_hits   INTEGER,
    fetched      INTEGER,
    ran_at       TEXT
);
"""


@dataclass
class Ad:
    ad_id: str
    platform: str
    region: str
    advertiser: str
    advertiser_id: str
    ad_text: str
    first_shown: str
    last_shown: str
    video_url: str
    audience_size: str
    matched_term: str
    ambiguous: int
    raw: str
    harvested_at: str


class RateLimited(Exception):
    """Raised when Meta asks us to slow down (error 613 or HTTP 429)."""


class TransientError(Exception):
    """Raised on server-side failures (HTTP 5xx) that may clear on retry."""


class InvalidToken(Exception):
    """Raised when Meta rejects the access token (error 190)."""


def strip_access_token(url: str) -> str:
    """Drop access_token from a URL's query string, keeping the other params."""
    if not url:
        return ""
    parts = urlsplit(url)
    if "access_token" not in parts.query:
        return url
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if k != "access_token"]
    return urlunsplit(parts._replace(query=urlencode(query)))


def _scrub(value, token: str):
    """Remove the token from every string inside a JSON-like value."""
    if isinstance(value, dict):
        return {k: _scrub(v, token) for k, v in value.items() if k != "access_token"}
    if isinstance(value, list):
        return [_scrub(v, token) for v in value]
    if isinstance(value, str):
        value = strip_access_token(value) if "access_token=" in value else value
        return value.replace(token, "REDACTED") if token else value
    return value


class MetaAdLibrary:
    def __init__(
        self,
        token: str,
        api_version: str = DEFAULT_API_VERSION,
        active_status: str = "ALL",
        days: int | None = None,
        cooldown: float = 1.0,
        max_attempts: int = 4,
        session: requests.Session | None = None,
    ):
        self.token = token
        self.api_version = api_version
        self.active_status = active_status
        self.days = days
        self.cooldown = cooldown
        self.max_attempts = max_attempts
        self.session = session or requests.Session()

    @property
    def endpoint(self) -> str:
        return f"{GRAPH}/{self.api_version}/ads_archive"

    def build_params(self, country: str, term: str, limit: int = PAGE_SIZE) -> dict:
        params = {
            "access_token": self.token,
            "ad_reached_countries": json.dumps([country]),
            "ad_type": "ALL",
            "ad_active_status": self.active_status,
            "search_terms": term,
            "fields": ",".join(FIELDS),
            "limit": limit,
        }
        if self.days:
            since = datetime.now(timezone.utc) - timedelta(days=self.days)
            params["ad_delivery_date_min"] = since.date().isoformat()
        return params

    def _redact(self, text: str) -> str:
        return text.replace(self.token, "REDACTED") if self.token else text

    def _get(self, url: str, params: dict | None) -> dict:
        try:
            r = self.session.get(url, params=params, timeout=45)
        except requests.RequestException as exc:
            # Connection errors quote the full URL, token included.
            raise TransientError(self._redact(str(exc))) from None

        try:
            payload = r.json()
            parsed = True
        except ValueError:
            payload, parsed = None, False
        error = payload.get("error") if isinstance(payload, dict) else None
        code = error.get("code") if isinstance(error, dict) else None
        message = self._redact(str(error.get("message", ""))) if isinstance(error, dict) else ""

        if code == 190:
            raise InvalidToken(f"Meta rejected the access token (error 190): {message}")
        if code == 613 or r.status_code == 429:
            raise RateLimited(f"rate limited (http {r.status_code}, code {code}): {message}")
        if r.status_code >= 500:
            raise TransientError(f"http {r.status_code}: {message or 'server error'}")
        if error or r.status_code >= 400:
            raise RuntimeError(f"http {r.status_code}, code {code}: {message or 'request failed'}")
        # A 2xx body that is not a JSON object is a broken response, not an
        # empty page. Treat it as transient so it is retried instead of
        # silently ending the query.
        if not parsed or not isinstance(payload, dict):
            kind = "not valid JSON" if not parsed else "not a JSON object"
            snippet = self._redact((getattr(r, "text", "") or "")[:120]).replace(chr(10), " ")
            raise TransientError(f"http {r.status_code}: response body is {kind}: {snippet!r}")
        return payload

    def _get_with_retry(self, url: str, params: dict | None, country: str, term: str) -> dict:
        for attempt in range(self.max_attempts):
            try:
                return self._get(url, params)
            except (RateLimited, TransientError) as exc:
                if attempt == self.max_attempts - 1:
                    raise
                wait = (30 if isinstance(exc, RateLimited) else 5) * 2 ** attempt
                wait += random.uniform(0, 2)
                print(
                    f"    {exc} on {country}/{term}, retrying in {wait:.0f}s",
                    file=sys.stderr,
                )
                time.sleep(wait)
        raise AssertionError("unreachable")

    def paginate(self, country: str, term: str, max_ads: int) -> Iterator[dict]:
        """Yield raw ad dicts for one country and term, following paging.next."""
        url: str | None = self.endpoint
        params: dict | None = self.build_params(country, term, min(PAGE_SIZE, max_ads))
        seen = 0
        while url and seen < max_ads:
            payload = self._get_with_retry(url, params, country, term)
            ads = payload.get("data") or []
            if not ads:
                return
            for ad in ads:
                yield ad
                seen += 1
                if seen >= max_ads:
                    return
            # paging.next already carries every parameter, including the token
            url = (payload.get("paging") or {}).get("next")
            params = None
            if url:
                time.sleep(self.cooldown + random.uniform(0, 0.5))


def _date(value) -> str:
    """Meta reports delivery times as ISO datetimes; keep the date part."""
    text = str(value or "")
    return text[:10] if len(text) >= 10 else ""


def _join_text(raw: dict) -> str:
    parts: list[str] = []
    for key in ("ad_creative_bodies", "ad_creative_link_titles"):
        for item in raw.get(key) or []:
            item = str(item).strip()
            if item and item not in parts:
                parts.append(item)
    return "\n".join(parts)


def normalize(raw: dict, region: str, term: str, token: str = "") -> Ad:
    """Flatten an Ad Library record into the shared ads schema."""
    clean = _scrub(raw, token)
    raw_id = str(clean.get("id") or "").strip()
    reach = clean.get("eu_total_reach")
    return Ad(
        # The ads table is shared with TikTok and keyed on ad_id alone, so
        # prefix Meta ids to keep a numeric collision from replacing a TikTok
        # row. The original Library ID stays in raw.
        ad_id=f"meta:{raw_id}" if raw_id else "",
        platform="meta",
        region=region,
        # The Page that ran the ad is the closest thing to an advertiser name
        # the API gives; beneficiary_payers stays in raw for review.
        advertiser=str(clean.get("page_name", "") or ""),
        advertiser_id=str(clean.get("page_id", "") or ""),
        ad_text=_join_text(clean),
        first_shown=_date(clean.get("ad_delivery_start_time")),
        last_shown=_date(clean.get("ad_delivery_stop_time")),
        video_url=strip_access_token(str(clean.get("ad_snapshot_url", "") or "")),
        audience_size="" if reach is None else str(reach),
        matched_term=term,
        ambiguous=int(term.lower() in AMBIGUOUS),
        raw=json.dumps(clean, ensure_ascii=False),
        harvested_at=datetime.now(timezone.utc).isoformat(),
    )


def init_db(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    return conn


def store(conn: sqlite3.Connection, ads: list[Ad]) -> int:
    if not ads:
        return 0
    cols = list(asdict(ads[0]).keys())
    sql = (
        f"INSERT OR REPLACE INTO ads ({','.join(cols)}) "
        f"VALUES ({','.join('?' for _ in cols)})"
    )
    conn.executemany(sql, [tuple(asdict(a).values()) for a in ads])
    conn.commit()
    return len(ads)


def harvest(
    lib: MetaAdLibrary,
    conn: sqlite3.Connection,
    regions: list[str],
    terms: list[str],
    max_per_query: int,
) -> int:
    """Run every region x term query, skipping over single failures."""
    grand_total = 0
    for region in regions:
        for term in terms:
            batch = []
            try:
                for raw in lib.paginate(region, term, max_per_query):
                    batch.append(normalize(raw, region, term, lib.token))
            except InvalidToken:
                # Every other query would fail the same way, so stop here.
                store(conn, batch)
                raise
            except Exception as exc:  # keep the sweep alive across single failures
                print(f"    error {region}/{term}: {lib._redact(str(exc))}", file=sys.stderr)
            n = store(conn, batch)
            grand_total += n
            conn.execute(
                "INSERT INTO harvest_log (region, term, total_hits, fetched, ran_at) "
                "VALUES (?,?,?,?,?)",
                (region, term, None, n, datetime.now(timezone.utc).isoformat()),
            )
            conn.commit()
            if n:
                print(f"  stored {n:>4} for {region}/{term}")
    return grand_total


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--regions", "--countries", dest="regions", default=DEFAULT_REGIONS,
                    help="comma-separated country codes (default: %(default)s)")
    ap.add_argument("--terms", default=",".join(TERMS_GENERIC + TERMS_BRAND))
    ap.add_argument("--max-per-query", type=int, default=100)
    ap.add_argument("--days", type=int, default=None,
                    help="only ads delivered in the last N days (default: API window)")
    ap.add_argument("--db", type=Path, default=DB_PATH,
                    help="SQLite database (default: data/ads.db)")
    ap.add_argument("--active-status", choices=["ALL", "ACTIVE", "INACTIVE"], default="ALL")
    ap.add_argument("--api-version", default=DEFAULT_API_VERSION)
    args = ap.parse_args(argv)

    token = os.environ.get("META_ACCESS_TOKEN", "").strip()
    if not token:
        print(
            "META_ACCESS_TOKEN is not set. The Meta Ad Library API needs an access "
            "token from an identity-confirmed account; see "
            "https://www.facebook.com/ads/library/api/",
            file=sys.stderr,
        )
        return 2

    regions = [r.strip().upper() for r in args.regions.split(",") if r.strip()]
    terms = [t.strip() for t in args.terms.split(",") if t.strip()]

    lib = MetaAdLibrary(
        token,
        api_version=args.api_version,
        active_status=args.active_status,
        days=args.days,
    )
    conn = init_db(args.db)
    try:
        grand_total = harvest(lib, conn, regions, terms, args.max_per_query)
    except InvalidToken as exc:
        print(str(exc), file=sys.stderr)
        conn.close()
        return 1

    total_rows = conn.execute("SELECT COUNT(*) FROM ads WHERE platform = 'meta'").fetchone()[0]
    advertisers = conn.execute(
        "SELECT COUNT(DISTINCT advertiser) FROM ads WHERE platform = 'meta' AND advertiser != ''"
    ).fetchone()[0]
    print(f"\nharvested {grand_total} rows this run")
    print(f"database now holds {total_rows} Meta ads from {advertisers} advertisers")
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
