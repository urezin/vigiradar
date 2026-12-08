from playwright.sync_api import sync_playwright
import json,re
URL='file:///home/claude/apps/core10v2/index.html'
close="document.querySelectorAll('dialog[open]').forEach(d=>d.close())"
ENG="""(names)=>{const EN=/\\b(the|your|and|with|minutes?|Start|Rest|Next|Done|Today|Settings|days?|moves|session|Day|Week|of)\\b/;const out=new Set();const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;while(n=w.nextNode()){const t=n.data.trim();if(!t||names.includes(t))continue;const p=n.parentElement;if(!p||p.closest('svg,script,style,.notr,option')||p.offsetParent===null)continue;let s=t;names.forEach(x=>{s=s.split(x).join('')});if(EN.test(s))out.add(t)}return [...out]}"""
with sync_playwright() as p:
  b=p.chromium.launch()
  for lang in ['es','fr','de','it','pt','el']:
    ctx=b.new_context(viewport={'width':390,'height':844})
    ctx.add_init_script("localStorage.getItem('core10.v2')||localStorage.setItem('core10.v2',JSON.stringify(%s))"%json.dumps({'ob':True,'lang':lang,'start':'2026-12-02','log':[{'date':'2026-12-07','min':12,'name':'Day 6'}],'done':{'1':True,'2':True}}))
    pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto(URL);pg.wait_for_timeout(600);pg.evaluate(close)
    names=pg.evaluate("window.__core10.EX.map(e=>e.n).concat(['Core10','Coach Mara','Pilates','Core','OK'])")
    left=set()
    btns=pg.locator('nav button')
    for i in range(btns.count()):
        btns.nth(i).click();pg.wait_for_timeout(400);left|=set(pg.evaluate(ENG,names))
    pg.evaluate(close);pg.click('#openSet');pg.wait_for_timeout(300);left|=set(pg.evaluate(ENG,names));pg.screenshot(path=f'/tmp/ml_set_{lang}.png')
    pg.evaluate(close);btns.nth(0).click();pg.wait_for_timeout(300);pg.locator('#hGoT').click();pg.wait_for_timeout(400)
    pg.locator('#dlg .btn').last.click();pg.wait_for_timeout(1500);pg.locator('#pNextB').click();pg.wait_for_timeout(800)
    left|=set(pg.evaluate(ENG,names));pg.screenshot(path=f'/tmp/ml_play_{lang}.png')
    sample=pg.evaluate("trV('Rest. Breathe in through the nose, and out slowly. Next up, Roll-Up')") if False else ''
    print(lang,'html',pg.evaluate('document.documentElement.lang'),'errs',errs[:1],'left',sorted(left)[:12])
    ctx.close()
  b.close()
