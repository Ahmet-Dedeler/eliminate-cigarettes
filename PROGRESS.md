# Progress

Site: https://ahmet-dedeler.github.io/eliminate-cigarettes/
Contact: nicotine-ad-evidence@agentmail.to

Older notes had wrong companies, wrong totals and an invalid experiment. They are only in the git history. Don't reuse them.

## 27 December 2026

**Fresh scan** (Google's public data, updated 26 December)
- 1,397 of the 3,906 ads saved in July are gone from the archive. Nearly all of that is ageing: Google drops ads about a year after they last ran. None of the current candidate ads is in Google's table of removed ads.
- British American Tobacco Sweden's ads all stopped by 20 September 2026. British American Tobacco Austria's stopped on 30 June 2026. We don't know why.
- Still running in December: Nikotabako (CUBA pouches), Nicotinos, Haypp (Snusbolaget Norden AB), Nicopods UK, Skruf, Swedish Match, British American Tobacco Czech Republic.

**Google ads checked by eye:** 35, listed in `evidence/ads.json` with screenshots. 23 ran in Denmark, 9 in Poland (three of them the same ads as in Denmark), 2 in the Netherlands and 4 in Germany.

**Vape ads on Facebook and Instagram in Poland.** This is the biggest thing found so far.
- 87 running ads from 11 pages, each with one real vape version and three harmless ones showing an oil diffuser. Up to 290,126 accounts reached by a single ad, against 0 to 1,000 showings for most of the Google ads.
- **Meta had already removed 123 ads from 10 of these 11 pages for breaking its ad rules, and all ten were still running vape ads.** Counted from the 469 ads the library listed for those pages, and checked by opening 221 of the ended ads one by one. Meta doesn't say which rule each one broke.
- 18 more running vape ads: Best VAPE and Air Lab1 (Poland, no decoys), and decoy ads aimed at Czechia, Germany, Bulgaria, Belgium and Luxembourg.
- **Several of the shops appear to be run together.** Two give the same WhatsApp number, four use the same private ad tracker, and Easy Vape has the same Telegram contact on its Polish, Czech, Slovak and German sites. Five other pages lead to copies of one web page. We don't know who owns them. Details are kept private.
- The payer named on most of them is a well-known company that we have no reason to connect to them. Never write it as if it were involved.
- Two ads were left out: 1696769932095930, because its vape picture doesn't load, and 1120204077281628, because the tin in it doesn't say what it holds.
- Meta also runs vape ads from single shops in the Netherlands, Hungary and France. Not written up yet.
- SnusLab was left out: its videos say they show only caffeine pouches.

**Ruled out after opening the ad:** Velo Marketing (Cisco), Philip Morris Polska (recruitment), Japan Tobacco (phone-use app), Vapezone.cz (jewellery), ESHISHA (hot tubs), Essex E-Liquid (fragrance oils), Vape Laboratory (key rings), WoV Video & Vaping (candy, shaving oil), Zigarre.de (grills), zigarrenversand.ch (lighters), Hookah Poland (restaurant), Karol Snuszka (car repair), LCKD, Global Snus and Pouches Denmark (caffeine or energy pouches).

**Left out because it isn't certain**
- Austria: the ban has an exemption for contracts signed before 20 August 2026.
- Sweden: pouch ads are legal with limits.
- Skruf's ZONE ads in Denmark and Finland: Swedish text and small numbers, probably meant for Sweden.
- Tabakwaren Vorfeld and Karlbergs: Google doesn't show us these ads from Turkey.

**Reported to Google:** the 31 ads from Denmark, Poland and the Netherlands. The reason given is Google's own rule that ads must follow the law where they are shown. Five of them were sent twice by mistake because of a script error. Two more were sent again because the first try showed no confirmation, so Google may have those twice too. We saved the confirmation page for 28 of the 31. Don't resend any.

**Reported to Meta:** 54 ads confirmed and 1 sent without a confirmation, all on 27 December. 45 are among the 87 hidden ads, the rest are other vape shops. We stopped there on purpose: they came from one personal account, and many quick reports can get it limited. **Don't send reports in bulk.** Reason given: "Selling or promoting restricted items" and then "Tobacco".

**Reported to the companies the shops use:** InPost, Stripe, Hostinger and Netlify, one message each on 27 December. InPost sent an automatic receipt, no real answers yet. Don't write to them again before they reply or a normal waiting time has passed.

**Polish letters:** sent on 27 December, one each, to customs (KAS), the trade inspectorate in Warsaw, and a Polish coalition that can file the prepared complaint about Meta.

**Other letters, 27 December, 06:11:** sent once each to vzbv (Germany), Smoke Free Partnership, the Campaign for Tobacco-Free Kids and the Turkish Thoracic Society (Türk Toraks Derneği). The letters to the Danish Consumer Ombudsman and Rookpreventie Jeugd **bounced**: their mail servers refuse our mail service's shared domain because it is on a spam blocklist. The addresses are right, and Denmark's complaint form was still down. Our other letters may have landed in spam for the same reason.

**What has gone offline so far:** nothing. On 27 December at 06:10, and again at 10:12, all 44 Turkish shops, the five Netlify pages and the four shops named to Hostinger that we rechecked still answered. Three of the Turkish shops only showed a browser check.

**Outcome of the 31 Google and 54 confirmed Meta reports, read on 27 December at about 03:00:** no decisions yet.

**Turkey, checked 27 December:** online sale is banned (Law 4207 art. 3(11)), and the law orders such sites blocked (Law 4733 art. 8(5)(k)). Even so, 44 shops selling vapes, IQOS or cigarettes were open from an ordinary Turkish connection, 19 of them on .tr addresses. Eight look like one shop under different names. Two other shop names keep being registered with a new number: ten numbered addresses for one were registered between 21 September and 26 December, and six for the other between 3 October and 22 December. The list is not published, so it doesn't advertise them. A complaint is ready for Ahmet to file, because it needs a national ID number. All 44 addresses are in its text, because the form may take only images as attachments. On 27 December, reports about 17 of the .tr shops went to the companies behind their addresses (Atak Domain, Gnet and Natro), and one to tawk.to, whose chat account runs on all eight linked shops. Namecheap got one about the 11 shops whose addresses it registered. Six shops say on their own pages which courier carries their orders: four name Aras Kargo and two name Yurtiçi Kargo. That is the shops' claim and doesn't show the couriers know. Both couriers' own rules exclude these shipments. A report for each is written, but not sent: neither publishes an email address, and their forms need a CAPTCHA or an ID number, so Ahmet has to file them. Some other shops didn't open because of the connection's Safe Internet filter, so don't count those as blocked by the state.

**Going too fast:** opening about 200 library pages at once got us refused (HTTP 403) on 27 December. `src/meta_status.py` now opens one every few seconds and stops if refused.

**TikTok:** not checked. Its library asks for a CAPTCHA.

**The July experiment is closed as invalid.** The reported ads were pouches, which the policy we cited doesn't mention.

## 29 December 2026

**Meta ads: no result.** The checks at 11:00 and 14:03 were both refused (HTTP 403) before any ad opened, so we don't know if the reported ads went faster than the others. Don't read this as "nothing changed". We stopped after two tries. Meta may be refusing this connection or the automatic browser itself, not only our speed.

**Turkish shops:** no shop is confirmed offline. Our check couldn't open 11 of the 44:
- Eight are the linked .com.tr shops. Their registrar, Atak Domain, wrote on 28 December that it had suspended the domain, and its suspension servers are now in the record of all eight. But the shops' old name servers are still in there too, so the shops still open on many connections. A reply asking Atak to fix that was sent on 30 December; all eight still opened that morning.
- Three are blocked only by the Safe Internet filter on our own connection. They count as unknown.

**Replies:** Hostinger wants a separate report for each of the five domains. All five were sent on 30 December; the five shops still opened that morning. InPost couldn't match the contact details to a sender. vzbv thanked us and doesn't say what it will do. Stripe and Namecheap sent automatic receipts. No reply from Netlify, tawk.to, Gnet, Natro or the Polish offices in this inbox yet.

## Next
- The Danish and Dutch letters were sent again from another mailbox on 27 December; the Danish office confirmed it received its letter. Don't use AgentMail for new letters to offices, because some servers refuse it. Don't write to the other offices again before they reply or a normal waiting time has passed.
- File the Turkish complaint and the two courier reports (Ahmet only, the texts are ready).
- Search the other EU countries, and Turkey, for the same hidden ads. Meta refused us again at 04:54 on 27 December and twice on 29 December, so this waits for another day.
- Run `uv run src/meta_status.py` again on another day, once, and not on the same day as the Facebook search. Then compare "yes" with "no" in `private/poland/ads.csv`, page by page. Leave out the unconfirmed one and 2518591068882508, which Meta removed before our reports. Put the result on the Poland page.
- Look at the reported ads again in one to two weeks too.
- At every check from 29 December on, run `private/turkiye/durum.sh` to see which reported shops and pages are gone, and compare it with `durum-2026-12-27.txt` next to it. A browser check or a filter page counts as unknown, not offline.
- At the same checks, read the project inbox (nicotine-ad-evidence@agentmail.to) and summarise any replies for Ahmet. Don't answer them.
- Keep the Facebook search for another day than 29 December, so it doesn't use up the slow Meta check.
- Regulators and health groups: see `docs/where-to-report.md`.
- Look at the Facebook ads again too: which are gone, and which pages came back under new names.
