import asyncio, json, itertools
from playwright.async_api import async_playwright
URL="file://" + __import__("os").path.abspath(__import__("os").path.join(__import__("os").path.dirname(__file__),"www/index.html")) + ""
fails=[]; notes=[]
def F(m): fails.append(m)
async def newpage(b, w=390, theme="light", pre=None, clock=False):
    pg=await b.new_page(viewport={"width":w,"height":844}, color_scheme=theme)
    pg.errs=[]
    pg.on("pageerror", lambda e: pg.errs.append("pageerror: "+str(e)))
    pg.on("console", lambda m: m.type=="error" and "fonts" not in m.text and "ERR_FAILED" not in m.text and pg.errs.append(m.text))
    await pg.route("**/fonts.g*/**", lambda r: r.abort())
    if clock: await pg.clock.install()
    if pre: await pg.add_init_script(pre)
    await pg.goto(URL); await pg.wait_for_timeout(400)
    return pg
async def onboard(pg):
    for _ in range(4): await pg.click("#oN"); await pg.wait_for_timeout(120)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch()
        # 1. pose sanity
        pg=await newpage(b)
        bad=await pg.evaluate("""()=>{const out=[];const segs=[[1,2],[2,3],[4,5],[5,6],[1,4],[1,7],[7,8],[4,9],[9,10]];
          for(const e of __core10.EX){for(const P of [e.a,e.b]){if(P.length!==11||P.flat().some(v=>!isFinite(v)))out.push(e.id+': bad points')}
           for(const [i,j] of segs){const L=P=>Math.hypot(P[i][0]-P[j][0],P[i][1]-P[j][1]);const r=L(e.b)/L(e.a);if(r<0.7||r>1.43)out.push(e.id+' seg '+i+'-'+j+' ratio '+r.toFixed(2))}}return out}""")
        notes.append(f"poses checked: {await pg.evaluate('__core10.EX.length')} moves, {len(bad)} limb-length warnings")
        for x in bad: F("pose "+x)
        # 2. plans for every combination
        res=await pg.evaluate("""()=>{const out=[];let n=0;const S=__core10.S();const keep=JSON.stringify(S);
          for(const goal of Object.keys(__core10.GOALS))for(const level of [1,2,3])for(const equip of ['mat','wall'])for(const mins of [10,15,20]){
           Object.assign(S,{goal,level,equip,mins});
           for(let d=1;d<=28;d++){const t=__core10.dayInfo(d);const st=__core10.build(t.min,t.focus,d+level*31);n++;
            const ex=st.filter(s=>!s.rest);const sec=st.reduce((a,b)=>a+b.s,0);
            if(ex.length<3)out.push([goal,level,equip,mins,d,'only '+ex.length+' moves']);
            if(sec<t.min*60*0.6||sec>t.min*60*1.15)out.push([goal,level,equip,mins,d,'time '+Math.round(sec/60)+' vs '+t.min]);
            if(equip==='mat'&&ex.some(s=>s.ex.w))out.push([goal,level,equip,mins,d,'wall move in mat plan']);
            for(let i=1;i<ex.length;i++)if(ex[i].ex.id===ex[i-1].ex.id)out.push([goal,level,equip,mins,d,'same move twice in a row'])}}
          Object.assign(S,JSON.parse(keep));return [n,out]}""")
        notes.append(f"plans checked: {res[0]} days across 72 goal/level/equipment/time combinations, {len(res[1])} problems")
        for x in res[1][:15]: F("plan "+json.dumps(x))
        await pg.close()
        # 3. full flow + overflow at 360 / 390 / 720
        for w in (360,390,720):
            pg=await newpage(b,w)
            await onboard(pg); await pg.wait_for_timeout(300)
            for scr in ("today","plan","moves","prog"):
                await pg.click(f"nav [data-s={scr}]"); await pg.wait_for_timeout(250)
                ow=await pg.evaluate("()=>[document.documentElement.scrollWidth,document.getElementById('main').scrollWidth,document.getElementById('main').clientWidth]")
                if ow[0]>w or ow[1]>ow[2]+1: F(f"overflow {scr} at {w}px: {ow}")
            if pg.errs: F(f"errors at {w}px: {pg.errs[:3]}")
            await pg.close()
        # 4. preview, swap, workout to the end
        pg=await newpage(b)
        await onboard(pg); await pg.click("#hGo"); await pg.wait_for_timeout(300)
        before=await pg.eval_on_selector_all("#dlg .seq b","e=>e.map(x=>x.textContent)")
        await pg.click("#dlg [data-i]:nth-of-type(1)") if False else await pg.locator("#dlg [data-i]").nth(1).click()
        after=await pg.eval_on_selector_all("#dlg .seq b","e=>e.map(x=>x.textContent)")
        if before==after: F("swap did not change the move list")
        if len(set(after))!=len(after): F("swap created a duplicate move")
        await pg.click("#pvG"); await pg.wait_for_timeout(300)
        if not await pg.is_visible("#pl"): F("player did not open")
        for _ in range(60):
            if await pg.query_selector("#fd"): break
            await pg.click("#pNextB"); await pg.wait_for_timeout(40)
        if not await pg.query_selector("#fd"): F("workout did not reach the finish screen")
        await pg.locator("#fe button").nth(1).click(); await pg.click("#fd"); await pg.wait_for_timeout(300)
        st=await pg.evaluate("()=>{const S=__core10.S();return [S.log.length,Object.keys(S.done).length,document.getElementById('streakN').textContent]}")
        if st[0]!=1 or st[1]!=1: F(f"workout not saved correctly: log={st[0]} days={st[1]}")
        if st[2]!="1": F(f"streak shows {st[2]} after a workout")
        saved=await pg.evaluate("()=>JSON.parse(localStorage.getItem('core10.v2')).log.length")
        if saved!=1: F("progress not written to storage")
        if pg.errs: F(f"errors in workout flow: {pg.errs[:3]}")
        await pg.screenshot(path="/tmp/t_today_after.png")
        await pg.close()
        # 5. one-sided move switches side halfway (fake clock)
        pg=await newpage(b,clock=True)
        await onboard(pg)
        await pg.click("nav [data-s=moves]"); await pg.wait_for_timeout(100)
        await pg.click(".mv[data-id=lunge]"); await pg.click("#dT")
        await pg.clock.run_for(5000+21000)
        tag=await pg.text_content("#pTag"); tf=await pg.evaluate("()=>document.getElementById('pFig').style.transform")
        await pg.screenshot(path="/tmp/t_switch.png")
        if tag!="Other side" or "scaleX(-1)" not in tf: F(f"switch sides not shown (tag={tag!r}, transform={tf!r})")
        await pg.clock.run_for(25000)
        if not await pg.query_selector("#fd"): F("timed move did not finish on its own")
        await pg.close()
        # 6. data from the first version carries over
        v1=json.dumps({"level":2,"equip":"mat","sound":False,"start":"2026-12-01","done":{"1":True,"2":True},"log":[{"date":"2026-12-01","name":"Day 1","min":10},{"date":"2026-12-02","name":"Day 2","min":12}]})
        pg=await newpage(b,pre=f"try{{localStorage.clear();localStorage.setItem('core10.v1',{json.dumps(v1)})}}catch(e){{}}")
        m=await pg.evaluate("()=>{const S=__core10.S();return [S.ob,S.level,S.equip,S.log.length,Object.keys(S.done).length,document.getElementById('dlg').open]}")
        if m!=[True,2,"mat",2,2,False]: F(f"v1 import wrong: {m}")
        await pg.close()
        # 7. dark theme + reduced motion render without errors
        pg=await b.new_page(viewport={"width":390,"height":844}, color_scheme="dark", reduced_motion="reduce")
        errs=[]; pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.route("**/fonts.g*/**", lambda r: r.abort())
        await pg.goto(URL); await pg.wait_for_timeout(300); await onboard(pg); await pg.wait_for_timeout(300)
        await pg.screenshot(path="/tmp/t_dark.png")
        if errs: F(f"dark/reduced-motion errors: {errs}")
        await b.close()
    print("\n".join(notes)); print("FAILURES:",len(fails)); print("\n".join(fails))
asyncio.run(main())
