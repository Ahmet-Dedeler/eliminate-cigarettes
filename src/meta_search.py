# /// script
# dependencies = ["playwright"]
# ///
"""
Search the public Meta Ad Library, signed out, and save every ad card found.

    uv run src/meta_search.py out.json "q:PL:active:jednorazówki" "page:PL:all:163111600212302"

Each search is KIND:COUNTRY:STATUS:VALUE. KIND is q (words) or page (a page id), STATUS is active or all.
It runs one search at a time with a pause, and stops if Meta refuses (HTTP 403).
Results are leads. Open each one with src/meta_open.py before saying anything about it.
"""
import sys,asyncio,json,re,urllib.parse
from playwright.async_api import async_playwright
JS="""()=>{const o=[];for(const s of document.querySelectorAll('span,div')){if(s.childElementCount==0&&/^Library ID: \\d+$/.test(s.textContent.trim())){let c=s;while(c.parentElement&&(c.parentElement.innerText.match(/Library ID: /g)||[]).length==1)c=c.parentElement;
o.push({id:s.textContent.match(/\\d+/)[0],text:c.innerText,img:[...c.querySelectorAll('img')].map(i=>i.src).filter(u=>/scontent|fbcdn/.test(u)),poster:[...c.querySelectorAll('video')].map(v=>[v.poster,v.src]),page:[...c.querySelectorAll('a[href*="facebook.com/"]')].map(a=>a.href).slice(0,2)})}}return o}"""
async def one(ctx,spec,sem):
    k,c,st,v=spec.split(':',3)
    u=f'https://www.facebook.com/ads/library/?active_status={st}&ad_type=all&country={c}&media_type=all&'+(f'search_type=page&view_all_page_id={v}' if k=='page' else f'search_type=keyword_{"exact_phrase" if " " in v else "unordered"}&q='+urllib.parse.quote(v))
    async with sem:
        p=await ctx.new_page(); n=None; R=[]
        try:
            r=await p.goto(u,wait_until='domcontentloaded',timeout=25000)
            if r and r.status in (403,429): await p.close(); return spec,f'REFUSED {r.status}',[]
            try: await p.get_by_text(re.compile(r'^~?[\d,.]+ results?$|No ads match')).first.wait_for(timeout=12000)
            except Exception: pass
            m=re.search(r'~?[\d,.]+ results?|No ads match',await p.inner_text('body')); n=m and m[0]
            last=-1
            for _ in range(8):
                await p.mouse.wheel(0,9000); await p.wait_for_timeout(1400); R=await p.evaluate(JS)
                if len(R)==last: break
                last=len(R)
        except Exception as e: n='ERR '+str(e)[:80]
        await p.close(); return spec,n,R
async def main():
    async with async_playwright() as pw:
        b=await pw.chromium.launch(channel='chrome',headless=True); ctx=await b.new_context(locale='en-GB',viewport={'width':1300,'height':1600})
        sem=asyncio.Semaphore(1); X=[]
        for spec in sys.argv[2:]:
            r=await one(ctx,spec,sem); X.append(r); print(r[0],'|',r[1],'| got',len({a['id'] for a in r[2]}),flush=True)
            json.dump({s:{'n':n,'ads':R} for s,n,R in X},open(sys.argv[1],'w'),ensure_ascii=False)
            if str(r[1]).startswith('REFUSED'): print('Meta refused. Stopping, try again in a few hours.'); break
            await asyncio.sleep(12)
        await b.close()
asyncio.run(main())
