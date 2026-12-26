# /// script
# dependencies = ["playwright"]
# ///
"""
Check whether ads in Meta's public Ad Library are still running, signed out.

    uv run src/meta_status.py                    # every ad in evidence/meta-ads.json
    uv run src/meta_status.py AD_ID ...          # only these

Prints one line per ad and appends the results to evidence/meta-status.jsonl.

active    still running
inactive  stopped, no reason given. The advertiser may have ended it.
removed   Meta says it took the ad down for breaking its Advertising Standards.
          That is not proof that a report caused it.
unknown   the page didn't load or Meta changed it. Not logged. Look by hand.

It opens one ad every few seconds on purpose. Opening 200 at once got us refused
(HTTP 403) on 27 December 2026. If Meta refuses, the script stops; try again hours later.
"""

import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "evidence" / "meta-status.jsonl"


class Refused(Exception):
    """Meta is turning us away. Stop instead of pushing."""


async def status(browser, ad_id: str) -> str:
    page = await browser.new_page(locale="en-US")
    try:
        reply = await page.goto(f"https://www.facebook.com/ads/library/?id={ad_id}", wait_until="domcontentloaded", timeout=45000)
        if reply and reply.status in (403, 429):
            raise Refused(f"HTTP {reply.status}")
        text = ""
        for _ in range(20):
            await page.wait_for_timeout(800)
            dialogs = await page.locator("[role=dialog]").all_inner_texts()
            text = next((d for d in dialogs if ad_id in d and "Sponsored" in d), "")
            if text:
                break
        if "content was removed because" in text:
            return "removed"
        head = text.split("Library ID")[0]
        return "inactive" if "Inactive" in head else "active" if "Active" in head else "unknown"
    except Refused:
        raise
    except Exception:  # a page that won't load is reported, not hidden
        return "unknown"
    finally:
        await page.close()


async def main(ids: list[str]) -> None:
    results = []
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel="chrome", headless=True)
        with LOG.open("a") as log:
            for ad_id in ids:
                try:
                    result = await status(browser, ad_id)
                except Refused as why:
                    print(f"Meta refused ({why}) after {len(results)} ads. Stopping, try again in a few hours.")
                    break
                results.append(result)
                print(ad_id, result, flush=True)
                if result != "unknown":
                    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
                    log.write(json.dumps({"checked": now, "id": ad_id, "status": result}) + "\n")
                await asyncio.sleep(4)
        await browser.close()
    print({s: results.count(s) for s in sorted(set(results))})


if __name__ == "__main__":
    wanted = sys.argv[1:] or [a["id"] for a in json.loads((ROOT / "evidence" / "meta-ads.json").read_text())["ads"]]
    asyncio.run(main(wanted))
