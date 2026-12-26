"""
Did the ads we reported stop running?

Reads evidence/ads.json, asks Google's public archive when each ad was last
shown in the country we reported it for, and writes evidence/follow-up.json.

    python3 src/follow_up.py --dry-run   # how much BigQuery will scan
    python3 src/follow_up.py

What each result means:
  still shown       Google lists a showing there after the day we reported it
  not shown since   no showing there since the report. That can also mean the
                    advertiser stopped by itself, so it isn't proof of removal
  removed           Google lists the ad in its table of removed ads
  gone              the ad is in neither table
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADS = ROOT / "evidence" / "ads.json"
OUT = ROOT / "evidence" / "follow-up.json"
DATASET = "bigquery-public-data.google_ads_transparency_center"
REPORTED = "2026-12-27"
# Not reported to Google: German law doesn't ban pouch ads.
NOT_REPORTED = {"DE"}


def query(sql: str, dry_run: bool = False) -> str:
    cmd = ["bq", "query", "--nouse_legacy_sql", "--format=json", "--max_rows=10000"]
    if project := os.environ.get("BQ_PROJECT"):
        cmd.insert(1, f"--project_id={project}")
    if dry_run:
        cmd.append("--dry_run")
    done = subprocess.run([*cmd, sql], capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"BigQuery failed: {(done.stderr or done.stdout)[-800:]}")
    return done.stdout


def rows(text: str) -> list[dict]:
    start = text.find("[")
    return json.loads(text[start:]) if start >= 0 else []


def state(last: str | None, removed: bool, present: bool) -> str:
    if removed:
        return "removed"
    if not present:
        return "gone"
    return "still shown" if last and last > REPORTED else "not shown since"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    ads = json.loads(ADS.read_text())["ads"]
    # The first country listed for an ad is the one its report named.
    reported = [(a["id"], a["shown"][0]["country"]) for a in ads if a["shown"][0]["country"] not in NOT_REPORTED]
    ids = ",".join(f"'{i}'" for i in sorted(dict(reported)))
    live_sql = f"""SELECT creative_id, ARRAY(SELECT AS STRUCT rs.region_code, rs.last_shown
        FROM UNNEST(region_stats) rs) AS regions
        FROM `{DATASET}.creative_stats` WHERE creative_id IN ({ids})"""
    removed_sql = f"""SELECT DISTINCT REGEXP_EXTRACT(creative_page_url, r'creative/(CR[0-9]+)') AS id
        FROM `{DATASET}.removed_creative_stats`
        WHERE REGEXP_EXTRACT(creative_page_url, r'creative/(CR[0-9]+)') IN ({ids})"""
    if args.dry_run:
        print(query(live_sql, True), query(removed_sql, True))
        return

    live = {r["creative_id"]: {x["region_code"]: x["last_shown"] for x in r["regions"]} for r in rows(query(live_sql))}
    removed = {r["id"] for r in rows(query(removed_sql))}
    results = [{"id": i, "country": c, "last_shown": live.get(i, {}).get(c),
                "result": state(live.get(i, {}).get(c), i in removed, i in live)} for i, c in reported]
    OUT.write_text(json.dumps({"reported": REPORTED, "checked": datetime.now(timezone.utc).date().isoformat(),
                               "results": results}, indent=1))
    counts: dict[str, int] = {}
    for r in results:
        counts[r["result"]] = counts.get(r["result"], 0) + 1
    print(counts)


if __name__ == "__main__":
    main()
