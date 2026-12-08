from playwright.sync_api import sync_playwright
import re,json,itertools
URL='file:///home/claude/apps/core10v2/index.html'
SEED="""localStorage.setItem('core10.v2',JSON.stringify(Object.assign(JSON.parse(localStorage.getItem('core10.v2')||'{}'),%s)))"""
close="document.querySelectorAll('dialog[open]').forEach(d=>d.close())"
OVF="""()=>{const W=innerWidth;const bad=[];document.querySelectorAll('body *').forEach(e=>{const r=e.getBoundingClientRect();if(r.width&&r.height&&e.offsetParent!==null&&(r.right>W+1)&&!e.closest('.hs,.posters,.chips,.seg,.scrollx,[style*="overflow"]')){let p=e.parentElement,sc=false;while(p){const o=getComputedStyle(p).overflowX;if(o==='auto'||o==='scroll'||o==='hidden'){sc=true;break}p=p.parentElement}if(!sc)bad.push((e.id||e.className||e.tagName)+':'+Math.round(r.right))}});return [document.documentElement.scrollWidth>W+1,bad.slice(0,5)]}"""
ENG="""(names)=>{const out=new Set();const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;while(n=w.nextNode()){const t=n.data.trim();if(!t||names.includes(t))continue;const p=n.parentElement;if(!p||p.closest('svg,script,style,.notr')||p.offsetParent===null)continue;if(/[a-z]{3,}/.test(t)&&!/[α-ωά-ώ]/i.test(t)&&!names.some(x=>t.includes(x)))out.add(t)}return [...out]}"""
res=[];eng={}
with sync_playwright() as p:
    b=p.chromium.launch()
    for W,look,lang,big in itertools.product([360,390,720],['cine','bright'],['en','el'],[False,True]):
        ctx=b.new_context(viewport={'width':W,'height':800})
        ctx.add_init_script(SEED%json.dumps({'ob':True,'look':look,'lang':lang,'big':big,'start':'2026-12-04','log':[{'date':'2026-12-07','min':12,'name':'Day 3'}]}))
        pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        pg.goto(URL);pg.wait_for_timeout(500);pg.evaluate(close)
        names=pg.evaluate("window.__core10.EX.map(e=>e.n)")
        for lab in (['Today','Plan','Moves','Progress'] if lang=='en' else ['Σήμερα','Πρόγραμμα','Ασκήσεις','Πρόοδος']):
            pg.locator('nav button, nav a').filter(has_text=lab).first.click();pg.wait_for_timeout(350)
            o=pg.evaluate(OVF)
            if o[0] or o[1]:res.append((W,look,lang,big,lab,o))
            if lang=='el':
                for t in pg.evaluate(ENG,names):eng.setdefault(t,lab)
        pg.evaluate(close);pg.click('#openSet');pg.wait_for_timeout(300)
        o=pg.evaluate(OVF)
        if o[0] or o[1]:res.append((W,look,lang,big,'settings',o))
        if lang=='el':
            for t in pg.evaluate(ENG,names):eng.setdefault(t,'settings')
        if errs:res.append((W,look,lang,big,'ERR',errs[:2]))
        ctx.close()
    b.close()
print('overflow/errors:',len(res))
for r in res[:25]:print(r)
print('english leftovers in el:',len(eng))
for k,v in list(eng.items())[:60]:print(v,'|',k)
