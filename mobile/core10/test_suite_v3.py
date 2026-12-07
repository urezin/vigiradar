import asyncio, json
from playwright.async_api import async_playwright
URL="file://" + __import__("os").path.abspath(__import__("os").path.join(__import__("os").path.dirname(__file__),"www/index.html")) + ""
fails=[];notes=[]
def F(m): fails.append(m)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        pg=await b.new_page(viewport={"width":390,"height":844})
        errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
        await pg.route("**/fonts.g*/**",lambda r:r.abort())
        await pg.clock.install()
        await pg.goto(URL);await pg.wait_for_timeout(300)
        for _ in range(4): await pg.click("#oN"); await pg.wait_for_timeout(80)
        # builder combinations
        res=await pg.evaluate("""()=>{const C=__core10;const S=C.S();const out=[];let n=0;const BACKY=['rollup','teaser','swan','swim','legpull','plank','saw','scissor'];
          const areasL=[['core'],['glutes'],['back'],['full'],['recovery'],['core','glutes'],['back','recovery']];
          for(const equip of ['mat','wall'])for(const level of [1,2,3])for(const areas of areasL)for(const min of [5,10,15,20,30])for(const stand of [false,true])for(const back of [false,true])for(const hard of [false,true]){
            S.equip=equip;S.level=level;const st=C.buildCustom({areas,min,stand,back,hard});n++;
            if(!st){if(!(stand&&equip==='mat'))out.push(['null',equip,level,areas.join('+'),min,stand,back,hard]);continue}
            const ex=st.filter(x=>!x.rest);const sec=st.reduce((a,b)=>a+b.s,0);
            if(stand&&ex.some(x=>!x.ex.st))out.push(['floor move in standing-only',areas.join('+')]);
            if(back&&ex.some(x=>BACKY.includes(x.ex.id)))out.push(['back-unfriendly move',areas.join('+')]);
            if(equip==='mat'&&ex.some(x=>x.ex.w))out.push(['wall move without wall']);
            if(sec>min*60*1.1)out.push(['too long',min,Math.round(sec/60)]);
            if(ex.length<3&&min>=10)out.push(['too few moves',min,ex.length,areas.join('+'),stand,equip,level])}
          S.equip='wall';S.level=1;return [n,out]}""")
        notes.append(f"builder checked: {res[0]} combinations, {len(res[1])} problems")
        seen=set()
        for x in res[1]:
            k=json.dumps(x[:4]);
            if k not in seen: seen.add(k); F("builder "+json.dumps(x))
        # energy low shortens session
        base=await pg.evaluate("()=>{const t=document.querySelector('#hChips .chip').textContent;return t}")
        await pg.locator("#energy button").nth(0).click(); await pg.wait_for_timeout(200)
        low=await pg.evaluate("()=>document.querySelector('#hChips .chip').textContent")
        if not ("gentle" in low and int(low.split()[0])<int(base.split()[0])): F(f"low energy did not shorten session: {base} -> {low}")
        await pg.locator("#energy button").nth(1).click(); await pg.wait_for_timeout(100)
        # build -> save -> appears in My workouts -> start it
        await pg.click("#buildB"); await pg.wait_for_timeout(150)
        await pg.click("[data-a=glutes]"); await pg.click("[data-t=hard]"); await pg.click("#bG"); await pg.wait_for_timeout(200)
        if not await pg.query_selector("#pvS"): F("no Save button in built workout preview")
        await pg.click("#pvS"); await pg.wait_for_timeout(100); await pg.click("#pvC"); await pg.wait_for_timeout(200)
        await pg.click("nav [data-s=today]"); await pg.wait_for_timeout(200)
        if await pg.locator("#mineL li").count()!=1: F("saved workout not in My workouts")
        await pg.locator("#mineL li").first.locator("b").click(); await pg.wait_for_timeout(200)
        await pg.click("#pvG"); await pg.wait_for_timeout(200)
        # rest step breath bubble, then work step rep counter
        await pg.clock.run_for(5200)  # ready -> first move
        await pg.clock.run_for(9000)
        rep=await pg.text_content("#pRep")
        if not rep or ("Rep" not in rep and "Hold" not in rep): F(f"rep counter missing: {rep!r}")
        await pg.click("#pNextB"); await pg.wait_for_timeout(100); await pg.clock.run_for(1000)
        br=await pg.evaluate("()=>[document.getElementById('pBr').hidden,document.getElementById('pBr').textContent]")
        if br[0] or "Breathe" not in br[1]: F(f"breathing guide not shown during rest: {br}")
        for _ in range(60):
            if await pg.query_selector("#fd"): break
            await pg.click("#pNextB"); await pg.wait_for_timeout(20)
        await pg.click("#fd"); await pg.wait_for_timeout(200)
        # progress insights
        await pg.click("nav [data-s=prog]"); await pg.wait_for_timeout(300)
        cells=await pg.locator("#heat i").count()
        if cells<78 or cells>91: F(f"heatmap has {cells} cells")
        if await pg.locator("#heat i.l1, #heat i.l2, #heat i.l3").count()<1: F("heatmap does not show today's session")
        bal=await pg.evaluate("()=>[...document.querySelectorAll('#bal em')].map(e=>e.textContent)")
        if not any(x!='0m' for x in bal): F(f"body balance empty after a session: {bal}")
        if "of 60 min" not in (await pg.text_content("#goal")): F("weekly goal ring missing")
        # backup / restore round trip
        await pg.click("#bkB"); code=await pg.input_value("#bkT"); await pg.click("#bkC")
        await pg.evaluate("()=>{const S=__core10.S();S.log=[];S.mine=[]}")
        await pg.click("#bkR"); await pg.fill("#rsT",code); await pg.click("#rsY"); await pg.wait_for_timeout(200)
        n=await pg.evaluate("()=>[__core10.S().log.length,__core10.S().mine.length]")
        if n!=[1,1]: F(f"restore did not bring data back: {n}")
        await pg.click("#bkR"); await pg.fill("#rsT","garbage"); await pg.click("#rsY"); await pg.wait_for_timeout(100)
        n2=await pg.evaluate("()=>__core10.S().log.length")
        if n2!=1: F("invalid backup code changed data")
        await pg.keyboard.press("Escape")
        # favourites
        await pg.click("nav [data-s=moves]"); await pg.wait_for_timeout(150)
        await pg.click(".mv[data-id=bridge]"); await pg.click("#dF"); await pg.click("#dC")
        await pg.locator("#mF button",has_text="Favourites").click(); await pg.wait_for_timeout(100)
        if await pg.locator("#mGrid .mv").count()!=1: F("favourites filter wrong")
        # overflow on new screens
        for w in (360,):
            await pg.set_viewport_size({"width":w,"height":800})
            for scr in ("today","prog","moves"):
                await pg.click(f"nav [data-s={scr}]"); await pg.wait_for_timeout(150)
                ow=await pg.evaluate("()=>[document.documentElement.scrollWidth,document.getElementById('main').scrollWidth,document.getElementById('main').clientWidth]")
                if ow[0]>w or ow[1]>ow[2]+1: F(f"overflow {scr} at {w}px: {ow}")
        await pg.click("nav [data-s=today]"); await pg.wait_for_timeout(200); await pg.screenshot(path="/tmp/v3_today.png",full_page=False)
        await pg.evaluate("document.getElementById('main').scrollTop=900"); await pg.wait_for_timeout(200); await pg.screenshot(path="/tmp/v3_today2.png")
        await pg.click("nav [data-s=prog]"); await pg.wait_for_timeout(200); await pg.screenshot(path="/tmp/v3_prog.png")
        await pg.evaluate("document.getElementById('main').scrollTop=700"); await pg.wait_for_timeout(200); await pg.screenshot(path="/tmp/v3_prog2.png")
        await pg.click("nav [data-s=today]"); await pg.click("#buildB"); await pg.wait_for_timeout(200); await pg.screenshot(path="/tmp/v3_builder.png")
        if errs: F(f"page errors: {errs[:3]}")
        await b.close()
    print("\n".join(notes)); print("V3 FAILURES:",len(fails)); print("\n".join(fails))
asyncio.run(main())
