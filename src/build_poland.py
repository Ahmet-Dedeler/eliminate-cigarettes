"""
Generate the page about vape ads on Facebook and Instagram (docs/poland.html)
from evidence/meta-ads.json.

Every ad in that file was opened in Meta's public Ad Library and its vape
version was looked at. Shop addresses are left out on purpose, because printing
them would send people to the sellers.

    python3 src/build_poland.py
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

from build_site import day

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "evidence" / "meta-ads.json"
REMOVED = ROOT / "evidence" / "meta-removed.json"
OUT = ROOT / "docs" / "poland.html"

STYLE = """
:root{color-scheme:light dark;--line:color-mix(in srgb,currentColor 18%,transparent)}
body{font:17px/1.6 system-ui,sans-serif;max-width:64rem;margin:0 auto;padding:2.5rem 1rem 4rem}
header,.text{max-width:44rem}
h1{font-size:2rem;line-height:1.2;margin:0 0 1rem}h2{margin:3rem 0 .5rem;line-height:1.25}
li{margin:.5rem 0}figure{margin:1.5rem 0}figure img{width:100%;height:auto;border-radius:8px}figcaption{font-size:.92rem;opacity:.78}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.95rem}
th,td{text-align:left;padding:.45rem .7rem .45rem 0;border-bottom:1px solid var(--line)}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(9rem,1fr));gap:.8rem;margin-top:1.25rem}
.grid a{text-decoration:none;color:inherit;font-size:.85rem;line-height:1.35}.grid img{width:100%;height:13rem;object-fit:contain;background:#1b1b1c;border-radius:6px;display:block;margin-bottom:.3rem}
"""


def split(ads: list[dict]) -> tuple[list[dict], list[dict]]:
    """Ads seen in Poland that hide behind decoy versions, and all the others."""
    core = [a for a in ads if a["decoy_versions"] and a["reach_by_country"].get("Poland")]
    ids = {a["id"] for a in core}
    return core, [a for a in ads if a["id"] not in ids]


def by_page(ads: list[dict]) -> list[tuple[str, list[dict]]]:
    pages: dict[str, list[dict]] = {}
    for ad in ads:
        pages.setdefault(ad["page"], []).append(ad)
    return sorted(pages.items(), key=lambda p: -sum(a["reach"] for a in p[1]))


def table(ads: list[dict], removed: list[dict]) -> str:
    rows = "".join(
        f"<tr><td>{escape(name)}</td><td class=n>{len(mine)}</td><td class=n>{max(a['reach'] for a in mine):,}</td>"
        f"<td class=n>{sum(r['page_id'] == mine[0]['page_id'] for r in removed)}</td>"
        f"<td>{escape(', '.join(sorted({c for a in mine for c in a['targeted']})))}</td><td>{day(min(a['started'] for a in mine))}</td></tr>"
        for name, mine in by_page(ads)
    )
    return (
        "<div class=scroll><table><thead><tr><th>Facebook page</th><th class=n>Running ads</th>"
        "<th class=n>Reach of its biggest ad</th><th class=n>Already removed by Meta</th><th>Aimed at</th><th>Oldest one started</th></tr></thead>"
        f"<tbody>{rows}</tbody></table></div>"
    )


def grid(ads: list[dict]) -> str:
    return "<div class=grid>" + "".join(
        f"""<a href="{escape(a['url'])}"><img src="meta/{a['id']}.jpg" alt="Vape ad by {escape(a['page'])}" loading="lazy">{escape(a['page'])}<br>{a['reach']:,} accounts</a>"""
        for a in ads
    ) + "</div>"


def build(data: dict, removed: list[dict]) -> str:
    core, other = split(data["ads"])
    top = max(core, key=lambda a: a["reach"])
    pages = len(by_page(core))
    total = sum(a["reach"] for a in core)
    checked = day(data["checked"])
    core_pages = {a["page_id"] for a in core}
    gone = [r for r in removed if r["page_id"] in core_pages]
    warned = len({r["page_id"] for r in gone})
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hidden vape ads on Facebook and Instagram in Poland</title>
<meta name="description" content="{len(core)} vape ads were running on Facebook and Instagram in Poland on {checked}, each one hidden among harmless versions of the same ad.">
<style>{STYLE}</style></head><body>
<header>
<p><a href="./">All findings</a></p>
<h1>Hidden vape ads on Facebook and Instagram in Poland</h1>
<p>Poland bans e-cigarette ads and bans selling e-cigarettes online. On {checked} we found {len(core)} vape ads from {pages} Facebook pages running there anyway. The biggest one had reached <strong>{top['reach']:,} accounts</strong>.</p>
<p>Each of these ads has four versions. One, in Polish or Russian, sells vapes. The other three show an oil diffuser, with text in Thai, Arabic, and either Urdu or Tamil. We think the harmless versions are there to get past Meta's review, but only Meta can confirm that.</p>
<p><strong>Meta already knows about most of these pages.</strong> It had removed {len(gone)} earlier ads from {warned} of the {pages} pages for breaking its ad rules. All {warned} could still advertise, and were running vape ads when we checked.</p>
</header>
<figure><img src="meta/four-versions.jpg" alt="Four versions of one ad: a vape for 37 zloty with Polish text, and three pictures of an oil diffuser with Thai, Urdu and Arabic text">
<figcaption>The four versions of one ad, as Meta's Ad Library shows them. This page calls itself “Zabka” but we have seen nothing that connects it to the Żabka shops.</figcaption></figure>
<div class=text>
<h2>Which rules this breaks</h2>
<ul>
<li><strong>Advertising.</strong> “Zabrania się reklamy … papierosów elektronicznych, pojemników zapasowych”, including online (art. 8(1) point 4). The fine is up to 200,000 zloty (art. 12).</li>
<li><strong>Online sales.</strong> Distance selling of e-cigarettes, refills and their parts is banned (art. 7f).</li>
<li><strong>Strength and size.</strong> Liquid may hold at most 20 mg/ml of nicotine and come in containers of at most 10 ml (art. 11c(1)). Several of these ads offer “5% 30ml” bottles. If 5% is the nicotine strength, that is about 50 mg/ml.</li>
<li><strong>Meta's own rules</strong> also <a href="https://transparency.meta.com/policies/ad-standards/restricted-goods-services/tobacco-related-products/">ban ads for e-cigarettes</a>.</li>
</ul>
<p>The law is the <a href="https://api.sejm.gov.pl/eli/acts/DU/2026/1214/text.pdf">Act of 9 November 1995, Dz.U. 2026 poz. 1214</a>.</p>
<h2>The pages</h2>
<p>They use the same diffuser pictures, and many share the same sales text and take orders through Telegram. Some pages had a different name before, so they may have been taken over from their owners.</p>
<p><strong>Several of the shops appear to be run together.</strong> We compared the public pages of the shops the ads lead to:</p>
<ul>
<li>The shops behind Easy Vape and KV give the same WhatsApp number in their terms.</li>
<li>The shops behind Easy Vape, KV, Dymek Store and Daily Dose of Vibes use the same private ad tracker. Its login page is in Russian.</li>
<li>Easy Vape also has Czech, Slovak and German versions of its shop, all with the same Polish phone number, email and Telegram contact.</li>
<li>Five other pages lead to copies of one small web page that sends people to Telegram: Yutegabena, Crown Fortune, There's More To Orlando, Rhrhht and Lucky Quest.</li>
</ul>
<p>The shops also sell what the law doesn't allow at all. Five of them list 30 ml bottles marked 50 mg or 70 mg, and so do the Czech, Slovak and German versions. All four countries limit nicotine refills to 10 ml and 20 mg/ml. We don't know who owns the shops, and we leave out their addresses so this page doesn't advertise them.</p>
</div>
{table(core, removed)}
<div class=text>
<p>Together the {len(core)} ads add up to {total:,} in reach. That is not a number of people, because the same account can see several of the ads. Most were set to reach ages 18 to 44 or 45. The largest group reached was 18 to 24, with 43% of the total and 58% for the biggest ad.</p>
<p>Most of these ads name the same well-known company as the one paying. We have seen nothing that connects that company to them, and think the name may have been typed in falsely, so we don't repeat it here. </p>
<h2>All {len(core)} ads</h2>
<p>Each picture links to the ad in Meta's library, where you can click through its versions.</p>
</div>
{grid(core)}
<div class=text>
<h2>{len(other)} more vape ads we found</h2>
<p>These are either aimed at other countries (Czechia, Germany, Bulgaria, Belgium and Luxembourg) or come from ordinary vape shops that don't hide what they sell.</p>
</div>
{table(other, removed)}
{grid(other)}
<div class=text>
<h2>How we checked</h2>
<ul>
<li>We used Meta's public <a href="https://www.facebook.com/ads/library/">Ad Library</a> without signing in, opened every version of every ad, and looked at each vape picture.</li>
<li>One more ad, reach 81,459, has the same text and decoys but its vape picture doesn't load. We left it out. We also left out one ad for a tin that doesn't say what it holds.</li>
<li>Reach is Meta's own estimate of how many EU accounts saw an ad at least once.</li>
<li>“Already removed” counts ads marked “This content was removed because it didn't follow our Advertising Standards”. Meta hides what those ads showed and doesn't say which rule they broke. The <a href="https://github.com/Ahmet-Dedeler/eliminate-cigarettes/blob/main/evidence/meta-removed.json">full list</a> covers the ads the library loaded for us, so the real number may be higher.</li>
<li>This isn't every such ad. Meta's search shows many more that have already ended.</li>
<li>We reported 45 of these 87 ads to Meta on 27 December 2026, some from every page.</li>
</ul>
<h2>Results</h2>
<p><strong>29 December 2026: no result yet.</strong> We tried twice to check whether the ads we reported are gone. Meta's library refused both times before any ad opened. So we don't know yet if the reports made a difference.</p>
<p>When the check works, we will compare the ads we reported with the ones we didn't, page by page. Even then it can't prove much: we didn't pick the reported ads at random. They were mostly the ones with the biggest reach.</p>
<p>The data is in <a href="https://github.com/Ahmet-Dedeler/eliminate-cigarettes/blob/main/evidence/meta-ads.json">evidence/meta-ads.json</a>. Shop addresses are left out so this page doesn't advertise them. Regulators and journalists can ask for them at nicotine-ad-evidence@agentmail.to.</p>
<p>A project by Ahmet Dedeler. Free to reuse with a link.</p>
</div>
</body></html>
"""


def main() -> None:
    OUT.write_text(build(json.loads(SOURCE.read_text()), json.loads(REMOVED.read_text())["removed"]), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
