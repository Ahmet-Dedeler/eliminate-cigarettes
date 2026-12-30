"""Meta Ad Library harvester: parameters, pagination, normalization, errors.

Every test is offline: HTTP is replaced by a fake session.
"""
import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import meta_harvest  # noqa: E402
from meta_harvest import (  # noqa: E402
    InvalidToken,
    MetaAdLibrary,
    harvest,
    init_db,
    normalize,
    store,
    strip_access_token,
)

TOKEN = "EAAsecretTOKENvalue123"

SNAPSHOT = f"https://www.facebook.com/ads/archive/render_ad/?id=111&access_token={TOKEN}"


def record(ad_id="111", **extra):
    raw = {
        "id": ad_id,
        "page_id": "900",
        "page_name": "Puff Store",
        "ad_creative_bodies": ["Buy vapes online", "Free shipping"],
        "ad_creative_link_titles": ["Vape deals", "Buy vapes online"],
        "ad_delivery_start_time": "2026-05-01T07:00:00+0000",
        "ad_delivery_stop_time": "2026-06-15T07:00:00+0000",
        "ad_snapshot_url": SNAPSHOT.replace("id=111", f"id={ad_id}"),
        "eu_total_reach": 4200,
        "publisher_platforms": ["facebook", "instagram"],
    }
    raw.update(extra)
    return raw


class FakeResponse:
    def __init__(self, status, payload=None, text=None):
        self.status_code = status
        self._payload = payload
        self.text = text if text is not None else json.dumps(payload)

    def json(self):
        if self._payload is None:
            raise ValueError("not json")
        return self._payload


class FakeSession:
    """Returns queued responses in order and records every request."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, dict(params) if params else None))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def error(code, message="boom"):
    return {"error": {"message": message, "type": "OAuthException", "code": code}}


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(meta_harvest.time, "sleep", lambda s: None)


def make_lib(responses, **kw):
    session = FakeSession(responses)
    return MetaAdLibrary(TOKEN, session=session, **kw), session


# --- parameters -----------------------------------------------------------

def test_build_params_defaults():
    lib = MetaAdLibrary(TOKEN, session=FakeSession([]))
    p = lib.build_params("DE", "vape")
    assert p["ad_reached_countries"] == '["DE"]'
    assert p["ad_type"] == "ALL"
    assert p["ad_active_status"] == "ALL"
    assert p["search_terms"] == "vape"
    assert "eu_total_reach" in p["fields"].split(",")
    assert "ad_snapshot_url" in p["fields"].split(",")
    assert p["limit"] == meta_harvest.PAGE_SIZE
    assert "ad_delivery_date_min" not in p
    assert lib.endpoint == "https://graph.facebook.com/v23.0/ads_archive"


def test_build_params_days_and_options():
    lib = MetaAdLibrary(TOKEN, api_version="v24.0", active_status="ACTIVE", days=30,
                        session=FakeSession([]))
    p = lib.build_params("FR", "snus", limit=10)
    expected = (datetime.now(timezone.utc) - timedelta(days=30)).date().isoformat()
    assert p["ad_delivery_date_min"] == expected
    assert p["ad_active_status"] == "ACTIVE"
    assert p["limit"] == 10
    assert lib.endpoint.endswith("/v24.0/ads_archive")


# --- pagination -----------------------------------------------------------

def next_url(after):
    return (f"https://graph.facebook.com/v23.0/ads_archive?access_token={TOKEN}"
            f"&limit=2&after={after}")


def test_pagination_follows_next_and_stops_at_max():
    page1 = {"data": [record("1"), record("2")], "paging": {"next": next_url("a")}}
    page2 = {"data": [record("3"), record("4")], "paging": {"next": next_url("b")}}
    page3 = {"data": [record("5")]}
    lib, session = make_lib([FakeResponse(200, page1), FakeResponse(200, page2),
                             FakeResponse(200, page3)])
    ids = [a["id"] for a in lib.paginate("DE", "vape", 3)]
    assert ids == ["1", "2", "3"]
    assert len(session.calls) == 2
    assert session.calls[0][0] == lib.endpoint
    assert session.calls[0][1]["ad_reached_countries"] == '["DE"]'
    # the next page is fetched from paging.next as-is, with no extra params
    assert session.calls[1] == (next_url("a"), None)


def test_pagination_stops_when_no_next_or_empty_page():
    page1 = {"data": [record("1")], "paging": {"next": next_url("a")}}
    page2 = {"data": [], "paging": {"next": next_url("b")}}
    lib, session = make_lib([FakeResponse(200, page1), FakeResponse(200, page2)])
    assert [a["id"] for a in lib.paginate("DE", "vape", 100)] == ["1"]
    assert len(session.calls) == 2


# --- normalization and storage -------------------------------------------

def test_normalize_maps_meta_record_to_ads_row():
    ad = normalize(record(), "DE", "vape", TOKEN)
    assert ad.ad_id == "meta:111"
    assert json.loads(ad.raw)["id"] == "111"
    assert ad.platform == "meta"
    assert ad.region == "DE"
    assert ad.advertiser == "Puff Store"
    assert ad.advertiser_id == "900"
    assert ad.ad_text == "Buy vapes online\nFree shipping\nVape deals"
    assert ad.first_shown == "2026-05-01"
    assert ad.last_shown == "2026-06-15"
    assert ad.audience_size == "4200"
    assert ad.matched_term == "vape"
    assert ad.ambiguous == 0


def test_normalize_handles_missing_fields_and_ambiguous_terms():
    ad = normalize({"id": 5, "page_name": "Velo"}, "FR", "Velo", TOKEN)
    assert ad.ad_id == "meta:5"
    assert ad.ad_text == ""
    assert ad.first_shown == "" and ad.last_shown == ""
    assert ad.video_url == ""
    assert ad.audience_size == ""
    assert ad.ambiguous == 1


def test_access_token_removed_from_snapshot_url_and_raw():
    raw = record(ad_creative_bodies=[f"see {SNAPSHOT}"],
                 nested={"link": f"https://x/?a=1&access_token={TOKEN}&b=2"})
    ad = normalize(raw, "DE", "vape", TOKEN)
    assert ad.video_url == "https://www.facebook.com/ads/archive/render_ad/?id=111"
    assert TOKEN not in ad.video_url
    assert TOKEN not in ad.raw
    assert "access_token" not in ad.raw
    assert strip_access_token("https://x/?b=2") == "https://x/?b=2"


def test_store_dedupes_and_harvest_logs(tmp_path):
    db = tmp_path / "ads.db"
    conn = init_db(db)
    page = {"data": [record("1"), record("2")]}
    lib, _ = make_lib([FakeResponse(200, page), FakeResponse(200, page)])
    total = harvest(lib, conn, ["DE"], ["vape", "snus"], 100)
    assert total == 4  # rows written, counting repeats
    rows = conn.execute("SELECT ad_id, platform, matched_term FROM ads ORDER BY ad_id").fetchall()
    assert rows == [("meta:1", "meta", "snus"), ("meta:2", "meta", "snus")]
    log = conn.execute("SELECT region, term, fetched FROM harvest_log ORDER BY id").fetchall()
    assert log == [("DE", "vape", 2), ("DE", "snus", 2)]

    # re-running replaces rather than duplicates
    store(conn, [normalize(record("1", page_name="Renamed"), "FR", "vape", TOKEN)])
    assert conn.execute("SELECT COUNT(*) FROM ads").fetchone()[0] == 2
    assert conn.execute("SELECT region, advertiser FROM ads WHERE ad_id='meta:1'").fetchone() == (
        "FR", "Renamed")
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"ads", "harvest_log"} <= tables
    cols = [r[1] for r in conn.execute("PRAGMA table_info(ads)")]
    import tiktok_harvest
    tiktok_db = sqlite3.connect(":memory:")
    try:
        tiktok_db.executescript(tiktok_harvest.SCHEMA)
        assert cols == [r[1] for r in tiktok_db.execute("PRAGMA table_info(ads)")]
    finally:
        tiktok_db.close()
    conn.close()


def test_stored_rows_never_contain_token(tmp_path):
    conn = init_db(tmp_path / "ads.db")
    lib, _ = make_lib([FakeResponse(200, {"data": [record("1")]})])
    harvest(lib, conn, ["DE"], ["vape"], 100)
    dump = "\n".join(conn.iterdump())
    assert TOKEN not in dump
    conn.close()


# --- errors ---------------------------------------------------------------

@pytest.mark.parametrize("status,payload", [
    (400, error(613, "Calls to this api have exceeded the rate limit.")),
    (429, error(4, "too many")),
    (429, None),
])
def test_rate_limit_is_retried_then_succeeds(status, payload):
    lib, session = make_lib([FakeResponse(status, payload),
                             FakeResponse(200, {"data": [record("1")]})])
    assert [a["id"] for a in lib.paginate("DE", "vape", 10)] == ["1"]
    assert len(session.calls) == 2


def test_transient_5xx_is_retried():
    lib, session = make_lib([FakeResponse(503, None), FakeResponse(500, error(1)),
                             FakeResponse(200, {"data": [record("1")]})])
    assert [a["id"] for a in lib.paginate("DE", "vape", 10)] == ["1"]
    assert len(session.calls) == 3


def test_rate_limit_gives_up_after_max_attempts():
    lib, session = make_lib([FakeResponse(429, error(613))] * 3, max_attempts=3)
    with pytest.raises(meta_harvest.RateLimited):
        list(lib.paginate("DE", "vape", 10))
    assert len(session.calls) == 3


def test_backoff_grows_exponentially(monkeypatch):
    waits = []
    monkeypatch.setattr(meta_harvest.time, "sleep", lambda s: waits.append(s))
    lib, _ = make_lib([FakeResponse(429, error(613))] * 4, max_attempts=4)
    with pytest.raises(meta_harvest.RateLimited):
        list(lib.paginate("DE", "vape", 10))
    assert len(waits) == 3
    assert waits[0] < waits[1] < waits[2]
    assert waits[1] >= 2 * 30 and waits[2] >= 4 * 30


def test_invalid_token_fails_fast():
    lib, session = make_lib([FakeResponse(400, error(190, "Invalid OAuth access token."))])
    with pytest.raises(InvalidToken, match="190"):
        list(lib.paginate("DE", "vape", 10))
    assert len(session.calls) == 1


def test_invalid_token_stops_whole_sweep(tmp_path, capsys):
    conn = init_db(tmp_path / "ads.db")
    lib, session = make_lib([FakeResponse(400, error(190))] * 4)
    with pytest.raises(InvalidToken):
        harvest(lib, conn, ["DE", "FR"], ["vape", "snus"], 10)
    assert len(session.calls) == 1
    assert TOKEN not in capsys.readouterr().err
    conn.close()


def test_single_query_failure_does_not_stop_sweep(tmp_path, capsys):
    conn = init_db(tmp_path / "ads.db")
    lib, session = make_lib([
        FakeResponse(400, error(100, "Invalid parameter")),
        FakeResponse(200, {"data": [record("7")]}),
    ])
    total = harvest(lib, conn, ["DE"], ["vape", "snus"], 10)
    assert total == 1
    assert len(session.calls) == 2
    assert conn.execute("SELECT ad_id FROM ads").fetchall() == [("meta:7",)]
    log = conn.execute("SELECT term, fetched FROM harvest_log ORDER BY id").fetchall()
    assert log == [("vape", 0), ("snus", 1)]
    assert "error DE/vape" in capsys.readouterr().err
    conn.close()


def test_connection_error_message_does_not_leak_token(tmp_path, capsys):
    conn = init_db(tmp_path / "ads.db")
    exc = requests.ConnectionError(
        f"HTTPSConnectionPool: url: /v23.0/ads_archive?access_token={TOKEN}")
    lib, _ = make_lib([exc] * 4 + [FakeResponse(200, {"data": [record("8")]})],
                      max_attempts=4)
    harvest(lib, conn, ["DE"], ["vape", "snus"], 10)
    err = capsys.readouterr().err
    assert TOKEN not in err
    assert conn.execute("SELECT ad_id FROM ads").fetchall() == [("meta:8",)]
    conn.close()


# --- CLI ------------------------------------------------------------------

def test_missing_token_exits_with_clear_message(monkeypatch, capsys, tmp_path):
    monkeypatch.delenv("META_ACCESS_TOKEN", raising=False)
    rc = meta_harvest.main(["--db", str(tmp_path / "ads.db")])
    assert rc == 2
    err = capsys.readouterr().err
    assert "META_ACCESS_TOKEN" in err
    assert "Traceback" not in err
    assert not (tmp_path / "ads.db").exists()


def test_cli_accepts_countries_alias_and_options(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("META_ACCESS_TOKEN", TOKEN)
    seen = {}

    def fake_get(self, url, params=None, timeout=None):
        seen["url"] = url
        seen["params"] = params
        return FakeResponse(200, {"data": [record("1")]})

    monkeypatch.setattr(requests.Session, "get", fake_get)
    db = tmp_path / "ads.db"
    rc = meta_harvest.main(["--countries", "de", "--terms", "vape", "--days", "10",
                            "--active-status", "INACTIVE", "--api-version", "v24.0",
                            "--max-per-query", "5", "--db", str(db)])
    assert rc == 0
    assert seen["url"].endswith("/v24.0/ads_archive")
    assert seen["params"]["ad_reached_countries"] == '["DE"]'
    assert seen["params"]["ad_active_status"] == "INACTIVE"
    assert seen["params"]["limit"] == 5
    assert "ad_delivery_date_min" in seen["params"]
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT platform, region FROM ads").fetchall() == [("meta", "DE")]
    out = capsys.readouterr()
    assert TOKEN not in out.out + out.err
    conn.close()


def test_cli_invalid_token_returns_error(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("META_ACCESS_TOKEN", TOKEN)
    monkeypatch.setattr(requests.Session, "get",
                        lambda self, url, params=None, timeout=None: FakeResponse(400, error(190)))
    rc = meta_harvest.main(["--regions", "DE", "--terms", "vape", "--db", str(tmp_path / "a.db")])
    assert rc == 1
    err = capsys.readouterr().err
    assert "190" in err and "Traceback" not in err and TOKEN not in err


def test_defaults_match_tiktok_harvester():
    import tiktok_harvest
    assert meta_harvest.TERMS_GENERIC == tiktok_harvest.TERMS_GENERIC
    assert meta_harvest.TERMS_BRAND == tiktok_harvest.TERMS_BRAND
    assert meta_harvest.AMBIGUOUS == tiktok_harvest.AMBIGUOUS
    ap_default = meta_harvest.DEFAULT_REGIONS
    assert ap_default == "FR,DE,IT,ES,GB,PL,NL,SE"


def test_missing_meta_id_does_not_become_bare_prefix():
    assert normalize({"page_name": "x"}, "DE", "vape", TOKEN).ad_id == ""
    assert normalize({"id": None}, "DE", "vape", TOKEN).ad_id == ""
    assert normalize({"id": ""}, "DE", "vape", TOKEN).ad_id == ""


def test_meta_id_does_not_overwrite_tiktok_row_with_same_numeric_id(tmp_path):
    import tiktok_harvest

    conn = init_db(tmp_path / "ads.db")
    tiktok_ad = tiktok_harvest.normalize({"id": "111", "name": "TikTok Shop"}, "DE", "vape")
    tiktok_harvest.store(conn, [tiktok_ad])

    lib, _ = make_lib([FakeResponse(200, {"data": [record("111")]})])
    harvest(lib, conn, ["DE"], ["vape"], 10)

    rows = conn.execute(
        "SELECT ad_id, platform, advertiser FROM ads ORDER BY ad_id").fetchall()
    assert rows == [("111", "tiktok", "TikTok Shop"), ("meta:111", "meta", "Puff Store")]
    conn.close()


# --- malformed success responses -----------------------------------------

def test_200_non_json_is_retried_then_recovers():
    lib, session = make_lib([
        FakeResponse(200, None, text="<html>truncated"),
        FakeResponse(200, {"data": [record("1")]}),
    ])
    assert [a["id"] for a in lib.paginate("DE", "vape", 10)] == ["1"]
    assert len(session.calls) == 2


def test_200_non_json_persistent_raises_instead_of_ending_quietly(tmp_path, capsys):
    lib, session = make_lib([FakeResponse(200, None, text="<html>oops")] * 3,
                            max_attempts=3)
    with pytest.raises(meta_harvest.TransientError, match="not valid JSON"):
        list(lib.paginate("DE", "vape", 10))
    assert len(session.calls) == 3

    # through harvest(), the failure is reported and the next query still runs
    conn = init_db(tmp_path / "ads.db")
    lib, _ = make_lib([FakeResponse(200, None, text="<html>oops")] * 3
                      + [FakeResponse(200, {"data": [record("9")]})], max_attempts=3)
    harvest(lib, conn, ["DE"], ["vape", "snus"], 10)
    assert "error DE/vape" in capsys.readouterr().err
    assert conn.execute("SELECT ad_id FROM ads").fetchall() == [("meta:9",)]
    conn.close()


def test_200_json_that_is_not_an_object_is_transient():
    lib, session = make_lib([FakeResponse(200, [], text="[]")] * 2, max_attempts=2)
    with pytest.raises(meta_harvest.TransientError, match="not a JSON object"):
        list(lib.paginate("DE", "vape", 10))
    assert len(session.calls) == 2

    lib, session = make_lib([FakeResponse(200, [], text="[]"),
                             FakeResponse(200, {"data": [record("1")]})])
    assert [a["id"] for a in lib.paginate("DE", "vape", 10)] == ["1"]


def test_malformed_error_message_redacts_token():
    lib, _ = make_lib([FakeResponse(200, None, text=f"bad access_token={TOKEN}")] * 2,
                      max_attempts=2)
    with pytest.raises(meta_harvest.TransientError) as exc:
        list(lib.paginate("DE", "vape", 10))
    assert TOKEN not in str(exc.value)


@pytest.mark.parametrize("status,exc_name", [
    (429, "RateLimited"),
    (500, "TransientError"),
    (503, "TransientError"),
])
def test_non_json_error_statuses_keep_their_meaning(status, exc_name):
    lib, session = make_lib([FakeResponse(status, None, text="<html>")] * 2, max_attempts=2)
    with pytest.raises(getattr(meta_harvest, exc_name)):
        list(lib.paginate("DE", "vape", 10))
    assert len(session.calls) == 2


def test_non_json_4xx_is_still_a_plain_error():
    lib, session = make_lib([FakeResponse(400, None, text="<html>")])
    with pytest.raises(RuntimeError):
        list(lib.paginate("DE", "vape", 10))
    assert len(session.calls) == 1
