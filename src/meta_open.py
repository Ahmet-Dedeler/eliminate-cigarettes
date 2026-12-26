# /// script
# dependencies = ["playwright"]
# ///
"""
Open Meta ads one by one, signed out, and save every version of each (text, picture address, screenshot).

    mkdir -p net && uv run src/meta_open.py AD_ID ...

Look at all versions: some vape ads hide behind harmless ones that the library may show first.
"""
import sys,asyncio,json,re,os
from playwright.async_api import async_playwright
CARD="""()=>{const ds=[...document.querySelectorAll('[role=dialog]')];const d=ds[ds.length-1];return {text:d.innerText,img:[...d.querySelectorAll('img')].filter(i=>i.naturalWidth>=200&&i.width>120).map(i=>i.src),vid:[...d.querySelectorAll('video')].map(v=>[v.poster,v.src])}}"""
async def one(ctx,i,sem):
    if os.path.exists(f'net/{i}.json'): return
    async with sem:
        p=await ctx.new_page(); o={'id':i,'versions':[]}
        try:
            await p.goto(f'https://www.facebook.com/ads/library/?id={i}',wait_until='domcontentloaded',timeout=25000)
            d=p.get_by_role('dialog').filter(has_text='Library ID').first; await d.wait_for(timeout=15000)
            await d.get_by_text(re.compile('See (ad|summary) details')).first.click(); await p.wait_for_timeout(2200)
            D=p.get_by_role('dialog').last
            for lab in ('European Union','About the advertiser','Advertiser and payer'):
                e=D.get_by_text(lab,exact=True)
                if await e.count():
                    try: await e.last.click(timeout=2000); await p.wait_for_timeout(700)
                    except Exception: pass
            c=await p.evaluate(CARD); o['text']=c['text']; m=re.search(r'1 of (\d+)',c['text']); n=int(m[1]) if m else 1; o['n']=n
            for k in range(1,min(n,6)+1):
                if k>1:
                    # version thumbnails sit under the card, about 21px wide in a row
                    ok=await p.evaluate("""k=>{const ds=[...document.querySelectorAll('[role=dialog]')];const d=ds[ds.length-1];const t=[...d.querySelectorAll('img')].filter(i=>i.width>25&&i.width<90&&i.getBoundingClientRect().top>300&&i.getBoundingClientRect().left<560);const s=t.slice(-%d);if(s[k-1]){s[k-1].click();return true}return false}"""%n,k)
                    if not ok: break
                    await p.wait_for_timeout(1000); c=await p.evaluate(CARD)
                t=c['text']; a=t.find('Sponsored'); b=t.find('Transparency by location'); o['versions'].append({'k':k,'text':t[a+9:b],'img':c['img'],'vid':c['vid']})
                await p.screenshot(path=f'net/{i}_v{k}.jpg',type='jpeg',quality=60,clip={'x':0,'y':0,'width':560,'height':1000})
        except Exception as e: o['err']=str(e)[:200]
        await p.close()
        if not o.get('err'): json.dump(o,open(f'net/{i}.json','w'),ensure_ascii=False)
        print(i,o.get('err','ok'),len(o['versions']),'of',o.get('n'),flush=True)
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.launch(channel='chrome',headless=True); ctx=await b.new_context(locale='en-GB',viewport={'width':1200,'height':1500})
        sem=asyncio.Semaphore(5); await asyncio.gather(*[one(ctx,i,sem) for i in sys.argv[1:]]); await b.close()
asyncio.run(main())
