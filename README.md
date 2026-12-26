# eliminate-cigarettes

Finds nicotine and tobacco ads in the public ad archives that big platforms must publish in the EU, checks each one by eye against the law of the country it ran in, and reports it.

**Results: [ahmet-dedeler.github.io/eliminate-cigarettes](https://ahmet-dedeler.github.io/eliminate-cigarettes/)**

What we found in December 2026:

- **Facebook and Instagram, Poland:** 87 running vape ads from 11 pages, each hidden among harmless versions that show an oil diffuser. The biggest had reached 290,126 accounts. Meta had already removed 123 earlier ads from 10 of those pages, but the pages could keep advertising. [Evidence](https://ahmet-dedeler.github.io/eliminate-cigarettes/poland.html)
- **Google:** 31 nicotine pouch ads in Denmark, Poland and the Netherlands, which ban them. Reported to Google on 27 December 2026.

> **Correction, 26 December 2026.** Earlier versions wrongly named *Velo Marketing Limited* as a British American Tobacco company. It is an unrelated agency, and the ads of theirs we opened were for Cisco. They also gave Skruf Snus AB the wrong parent (it is Imperial Brands) and labelled ads by the advertiser's name instead of by what the ad shows. All earlier totals and the removal experiment are withdrawn. Please don't cite them.

## The rule this project runs on

**A company name says nothing about an ad.** Searching for nicotine words in advertiser names turned up a jeweller, a hot tub shop, a car mechanic, a candy seller and a recruitment campaign. So nothing gets named in public until the ad itself has been opened, read and saved.

| Step | Where |
|---|---|
| Find candidates by advertiser name | `src/google_harvest.py`, `src/classify.py` |
| Find ads on Facebook and Instagram | `src/meta_search.py` |
| Open each ad, save a screenshot, write down what it says | by hand, into `evidence/ads.json` and `docs/ads/`. For Meta, `src/meta_open.py` saves every version |
| Match the product and country to the law | [docs/law.md](docs/law.md) |
| Report it | [docs/where-to-report.md](docs/where-to-report.md) |
| Publish | `python3 src/build_site.py` and `python3 src/build_poland.py` |
| See whether reported ads stopped | Google: `python3 src/follow_up.py` (scans about 14 GB). Meta: `uv run src/meta_status.py` |

Everything the scripts produce before the second step is a lead, not a finding. That includes the dossiers from `src/evidence.py`. Don't send them to anyone without opening the ads.

## Running it

```bash
python3 src/google_harvest.py --limit 50000   # candidates from Google's public BigQuery data
python3 src/build_site.py                     # evidence/ads.json -> docs/index.html
python3 -m pytest -q tests
```

The harvester needs a Google Cloud project. The table is about 146 GB, so one full scan uses about 15% of BigQuery's free monthly terabyte. Do a dry run first.

TikTok (`src/tiktok_harvest.py`) gets rate-limited after about 12 requests and then asks for a CAPTCHA, so it is not covered yet. Meta keeps ads shown to people in the EU [for a year](https://about.fb.com/news/2023/08/new-features-and-additional-transparency-measures-as-the-digital-services-act-comes-into-effect/).

## Things that will trip you up

- Google drops an ad from the archive about a year after it last ran. A missing ad was not necessarily removed.
- Removed ads stay in a separate table with no advertiser and no content. Save the ad before you report it.
- "Times shown" is a range, covers a limited period and counts showings, not people.
- One Meta ad can have several versions, and the library may show a harmless one first. Open them all.
- Looking up ads quickly gets you blocked. Go slowly, and stop if you see a CAPTCHA.
- Google's archive doesn't cover the UK, so the UK advertising regulator can't act on anything here.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). If a company or an ad is listed wrongly, open an issue or write to nicotine-ad-evidence@agentmail.to.
