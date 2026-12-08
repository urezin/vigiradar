from playwright.sync_api import sync_playwright
import json
URL='file:///home/claude/apps/core10v2/index.html'
close="document.querySelectorAll('dialog[open]').forEach(d=>d.close())"
with sync_playwright() as p:
  b=p.chromium.launch()
  for lang,start,skip,fin in [('en','Start','Skip','Finish'),('el','Έναρξη','Παράλειψη','Ολοκλήρωση')]:
    for goal in ['core','reset']:
      ctx=b.new_context(viewport={'width':390,'height':844})
      ctx.add_init_script("localStorage.getItem('core10.v2')||localStorage.setItem('core10.v2',JSON.stringify(%s))"%json.dumps({'ob':True,'lang':lang,'goal':goal,'start':'2026-12-08'}))
      pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
      pg.goto(URL);pg.wait_for_timeout(500);pg.evaluate(close)
      pg.locator('#hGoT').click();pg.wait_for_timeout(400)
      st=pg.locator('#dlg button').filter(has_text=start)
      if st.count():st.first.click()
      n=0
      while n<40:
        if pg.locator('.done').count() and pg.locator('.done').first.is_visible():break
        sk=pg.get_by_role('button',name=skip)
        if sk.count()==0:break
        
        try: sk.first.click(timeout=3000)
        except Exception: pg.screenshot(path='/tmp/stuck.png');print('STUCK at',n,pg.evaluate('document.querySelector("#pNextB").getBoundingClientRect().toJSON()'));break
        pg.wait_for_timeout(120);n+=1
      txt=pg.evaluate("document.body.innerText")
      ok=('of 14 days' in txt or 'από 14' in txt) if goal=='reset' else ('of 28 days' in txt or 'από 28' in txt)
      for lab in ['Just right','Ό,τι πρέπει']:
        if pg.get_by_text(lab,exact=True).count():pg.get_by_text(lab,exact=True).first.click()
      f=pg.get_by_role('button',name=fin)
      if f.count():f.first.click();pg.wait_for_timeout(300)
      log=pg.evaluate("window.__core10.S().log.length")
      print(lang,goal,'skips',n,'daycount ok',ok,'log',log,'errs',errs)
      pg.screenshot(path=f'/tmp/flow_{lang}_{goal}.png');ctx.close()
  b.close()
