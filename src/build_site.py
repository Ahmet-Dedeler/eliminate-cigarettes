"""
Generate the public evidence page (docs/index.html) from evidence/ads.json.

Only ads that a person or agent has opened and looked at belong in that file.
An earlier version of this page listed ads by the advertiser's name and got
companies wrong, so nothing here is inferred from a name.

    python3 src/build_site.py
"""

from __future__ import annotations

import json
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "evidence" / "ads.json"
META = ROOT / "evidence" / "meta-ads.json"
IMAGES = ROOT / "docs" / "ads"
OUT = ROOT / "docs" / "index.html"

# Country sections, in the order they appear. Each law was read in the official text.
COUNTRIES: dict[str, dict[str, str]] = {
    "DK": {
        "name": "Denmark",
        "rule": "Pouch ads are banned.",
        "law": (
            "“Alle former for reklame for tobaksvarer, tobakssurrogater og urtebaserede rygeprodukter "
            "er forbudt.” All forms of advertising are prohibited, and nicotine products without tobacco "
            "are included (§ 1 no. 3 and § 3)."
        ),
        "link": "https://www.retsinformation.dk/eli/lta/2021/586",
        "link_text": "Danish Tobacco Advertising Act, LBK 586/2021",
    },
    "PL": {
        "name": "Poland",
        "rule": "Pouch ads are banned.",
        "law": (
            "“Zabrania się reklamy wyrobów tytoniowych, woreczków nikotynowych, papierosów "
            "elektronicznych…” Advertising nicotine pouches is prohibited, including online (art. 8(1) point 4)."
        ),
        "link": "https://api.sejm.gov.pl/eli/acts/DU/2026/1214/text.pdf",
        "link_text": "Act of 9 November 1995, Dz.U. 2026 poz. 1214",
    },
    "NL": {
        "name": "Netherlands",
        "rule": "Pouch ads and pouch sales are both banned.",
        "law": (
            "“Elke vorm van reclame of sponsoring is verboden.” Every form of advertising is prohibited, and "
            "since 1 January 2025 this covers tobacco-free nicotine products for oral use (art. 5(1) and 5(9))."
        ),
        "link": "https://wetten.overheid.nl/BWBR0004302/",
        "link_text": "Tabaks- en rookwarenwet",
    },
    "DE": {
        "name": "Germany",
        "rule": "Different case: no law bans the ads, but courts have blocked the sale.",
        "law": (
            "German courts have treated nicotine pouches as food that may not lawfully be sold. The European "
            "Commission disagrees that pouches are food, and the EU's top court hasn't ruled. So we don't call these "
            "ads illegal. We list them because of their size."
        ),
        "link": "https://www.gesetze-bayern.de/Content/Document/Y-300-Z-BECKRS-B-2023-N-16399?hl=true",
        "link_text": "Munich Administrative Court, 31 May 2023, M 26b K 20.6308",
    },
}


def day(iso: str) -> str:
    """2026-12-25 -> 25 Dec 2026."""
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%b %Y}"


def shown(row: dict) -> str:
    """Describe how often Google says the ad was shown in one country."""
    low, high = row["shown_min"], row["shown_max"]
    if low is None:
        return "Google hasn't published a count yet"
    if not low:
        return f"up to {high:,} times"
    if high is None:
        return f"more than {low:,} times"
    return f"{low:,} to {high:,} times"


def card(ad: dict, code: str) -> str:
    row = next(r for r in ad["shown"] if r["country"] == code)
    if row["first_shown"] == row["last_shown"]:
        dates = f"Shown {day(row['first_shown'])}"
    else:
        dates = f"Shown {day(row['first_shown'])} to {day(row['last_shown'])}"
    english = f"<p class=en>{escape(ad['english'])}</p>" if ad["english"] else ""
    return f"""<article id="{ad['id'] if code == ad['shown'][0]['country'] else ad['id'] + '-' + code}">
<a href="ads/{ad['id']}.jpg"><img src="ads/thumb/{ad['id']}.jpg" alt="The ad as shown in Google's archive" loading="lazy"></a>
<h3>{escape(ad['product'])}</h3>
<p class=who>{escape(ad['advertiser'])} ({escape(ad['advertiser_country'])})</p>
<p class=q lang="">“{escape(ad['text'])}”</p>{english}
<p class=meta>{dates}, {shown(row)}.<br><a href="{escape(ad['url'])}">See it in Google's archive</a></p>
</article>"""


def section(code: str, ads: list[dict]) -> str:
    c = COUNTRIES[code]
    mine = [a for a in ads if any(r["country"] == code for r in a["shown"])]
    if not mine:
        return ""
    noun = "ad" if len(mine) == 1 else "ads"
    return f"""<section id="{code.lower()}"><h2>{c['name']}: {len(mine)} {noun}</h2>
<p><strong>{c['rule']}</strong> {c['law']} <a href="{escape(c['link'])}">{escape(c['link_text'])}</a></p>
<div class=grid>{''.join(card(a, code) for a in mine)}</div></section>"""


def build(data: dict, meta: dict) -> str:
    ads = data["ads"]
    core = [a for a in meta["ads"] if a["decoy_versions"] and a["reach_by_country"].get("Poland")]
    missing = [a["id"] for a in ads if not all((IMAGES / sub / f"{a['id']}.jpg").exists() for sub in ("", "thumb"))]
    if missing:
        raise SystemExit(f"No saved picture for: {', '.join(missing)}")
    banned = [a for a in ads if any(r["country"] != "DE" for r in a["shown"])]
    german = [r["shown_min"] or 0 for a in ads for r in a["shown"] if r["country"] == "DE"]
    sections = "".join(section(code, ads) for code in COUNTRIES)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Vape and nicotine pouch ads running in countries that ban them</title>
<meta name="description" content="Vape ads on Facebook and Instagram in Poland and nicotine pouch ads on Google in Denmark, Poland and the Netherlands, each one opened and checked.">
<style>
:root{{color-scheme:light dark;--line:color-mix(in srgb,currentColor 18%,transparent)}}
body{{font:17px/1.6 system-ui,sans-serif;max-width:64rem;margin:0 auto;padding:2.5rem 1rem 4rem}}
header,.text,section>p{{max-width:44rem}}
h1{{font-size:2rem;line-height:1.2;margin:0 0 1rem}}h2{{margin:3rem 0 .5rem;line-height:1.25}}h3{{font-size:1rem;margin:.8rem 0 0}}
li{{margin:.5rem 0}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,18rem),1fr));gap:1.25rem;margin-top:1.25rem}}
article{{border:1px solid var(--line);border-radius:10px;padding:.75rem;overflow-wrap:anywhere}}
article img{{width:100%;height:12rem;object-fit:contain;background:#1b1b1c;border-radius:6px;display:block}}
article p{{margin:.35rem 0;font-size:.92rem;line-height:1.45}}.who,.en,.meta{{opacity:.78}}.en{{font-style:italic}}
</style></head><body>
<header>
<h1>Vape and nicotine pouch ads keep running in countries that ban them</h1>
<p>We look through the public ad archives of Google and Meta, open the ads ourselves, and check them against the law of each country. These are the two things we found in December 2026.</p>
<h2><a href="poland.html">Facebook and Instagram: hidden vape ads in Poland</a></h2>
<p>{len(core)} running vape ads from {len({a['page'] for a in core})} Facebook pages, each one hidden among harmless versions that show an oil diffuser. The biggest had reached {max(a['reach'] for a in core):,} accounts. <a href="poland.html">See the ads and the evidence</a>.</p>
<h2>Google: nicotine pouch ads in Denmark, Poland and the Netherlands</h2>
<p>Denmark, Poland and the Netherlands ban advertising nicotine pouches. In December 2026 Google's own public ad archive still showed pouch ads running there. We opened {len(banned)} of them, and each one is below with a screenshot, its dates and the law. (Three ran in both Denmark and Poland.)</p>
<ul>
<li><strong>Google's ad policy never mentions pouches.</strong> Its <a href="https://support.google.com/adspolicy/answer/16489929">tobacco rule for ads</a> names cigarettes, snus and e-cigarettes, but the words “nicotine” and “pouch” aren't in it. Its <a href="https://support.google.com/googleplay/android-developer/answer/9878810">app store rule</a> already bans apps that sell “products containing nicotine (such as e-cigarettes, vape pens and nicotine pouches)”.</li>
<li><strong>Google does tell advertisers to obey local law.</strong> Its <a href="https://support.google.com/adspolicy/answer/6023676">legal requirements policy</a> says ads must comply with the law “of any area your ads target”.</li>
<li><strong>In Germany the numbers are much bigger.</strong> Four ads from one shop, Haypp, were shown at least {sum(german) // 1_000_000} million times in 2026. The law there is less clear, so they are listed separately.</li>
</ul>
<p>We reported all {len(banned)} ads to Google, and the Dutch ones to the Dutch regulator (NVWA), on 27 December 2026 (Istanbul time). Results will be added here.</p>
</header>
{sections}
<div class=text>
<h2>What this does not show</h2>
<ul>
<li>We found no court ruling about a Google ad like these. A shop based in one EU country may argue that only its home country's rules apply to it.</li>
<li>“Shown” counts are Google's own ranges and count showings, not people. They run up to 27 September 2026, while the dates run to late December.</li>
<li>Some ads have several versions. The screenshot is the first one Google displays.</li>
<li>This is not every pouch ad on Google, only ads we opened and could read. Ads we couldn't see or weren't sure about were left out.</li>
<li>The CUBA sale banners don't name the product. We list them as nicotine pouches because the same company's <a href="#CR04577108516627546113">text ad</a> calls CUBA that.</li>
</ul>
<h2>Corrections</h2>
<p>An earlier version of this site, online until 26 December 2026, was wrong and has been withdrawn. Please don't cite its figures.</p>
<ul>
<li><strong>Velo Marketing Limited is not a nicotine advertiser and is not connected to British American Tobacco.</strong> It is a marketing agency, and the ads of theirs we opened were for Cisco. We listed it because its name contains the name of a nicotine brand. We apologise to the company.</li>
<li><strong>Skruf Snus AB belongs to Imperial Brands</strong>, not to British American Tobacco.</li>
<li>Many ads we called “snus” were for tobacco-free pouches, which have different rules. The old totals and the experiment on whether reports lead to removals are withdrawn for that reason.</li>
</ul>
<p>If something here is wrong, <a href="https://github.com/Ahmet-Dedeler/eliminate-cigarettes/issues">open an issue</a> or write to nicotine-ad-evidence@agentmail.to and it will be fixed.</p>
<h2>Check it yourself</h2>
<p>The ads come from Google's <a href="https://adstransparency.google.com/?region=anywhere">Ads Transparency Center</a> and its public BigQuery data, read on {day(data['scan_date'])}. The full list is in <a href="https://github.com/Ahmet-Dedeler/eliminate-cigarettes/blob/main/evidence/ads.json">ads.json</a>. To report an ad yourself, see <a href="https://github.com/Ahmet-Dedeler/eliminate-cigarettes/blob/main/docs/where-to-report.md">where to report</a>.</p>
<p>A project by Ahmet Dedeler. Free to reuse with a link.</p>
</div>
</body></html>
"""


def main() -> None:
    OUT.write_text(build(json.loads(SOURCE.read_text()), json.loads(META.read_text())), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
