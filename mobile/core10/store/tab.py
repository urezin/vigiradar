from playwright.sync_api import sync_playwright
import json
URL='file:///home/claude/apps/core10v2/index.html'
close="document.querySelectorAll('dialog[open]').forEach(d=>d.close())"
with sync_playwright() as p:
  b=p.chromium.launch()
  for W,H in [(820,1180),(1180,820),(1024,1366)]:
    ctx=b.new_context(viewport={'width':W,'height':H},device_scale_factor=1,has_touch=True)
    ctx.add_init_script("localStorage.setItem('core10.v2',JSON.stringify(%s))"%json.dumps({'ob':True,'lang':'en','start':'2026-12-02','log':[{'date':'2026-12-07','min':12,'name':'Day 6'}]}))
    pg=ctx.new_page();pg.goto(URL);pg.wait_for_timeout(600);pg.evaluate(close)
    pg.screenshot(path=f'/tmp/tab_{W}_today.png')
    pg.locator('nav button').nth(2).click();pg.wait_for_timeout(400);pg.screenshot(path=f'/tmp/tab_{W}_moves.png')
    pg.locator('nav button').nth(0).click();pg.wait_for_timeout(300);pg.locator('#hGoT').click();pg.wait_for_timeout(400);pg.locator('#dlg .btn').last.click();pg.wait_for_timeout(1500)
    pg.screenshot(path=f'/tmp/tab_{W}_play.png')
    print(W,H,pg.evaluate("[document.documentElement.scrollWidth,innerWidth,getComputedStyle(document.querySelector('main')||document.body).maxWidth]"))
    ctx.close()
  b.close()
