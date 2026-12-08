from playwright.sync_api import sync_playwright
URL='file:///home/claude/apps/core10v2/index.html'
close="document.querySelectorAll('dialog[open]').forEach(d=>d.close())"
fails=[]
with sync_playwright() as p:
  b=p.chromium.launch();pg=b.new_page(viewport={'width':360,'height':740})
  pg.add_init_script("localStorage.setItem('core10.v2',JSON.stringify({ob:true,lang:'en',start:'2026-12-08'}))")
  errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
  pg.goto(URL);pg.wait_for_timeout(600);pg.evaluate(close)
  n=pg.locator('.need').count();print('cards',n)
  if n!=13:fails.append('card count')
  for i in range(n):
    pg.evaluate(close);pg.locator('.need').nth(i).scroll_into_view_if_needed();pg.locator('.need').nth(i).click();pg.wait_for_timeout(250)
    name=pg.locator('#dlg h2').inner_text();pg.locator('#nG').click();pg.wait_for_timeout(250)
    k=pg.locator('#dlg .seq li').count();pg.locator('#dlg .btn').last.click();pg.wait_for_timeout(500)
    for j in range(60):
      if pg.locator('.done').count():break
      pg.locator('#pNextB').click();pg.wait_for_timeout(40)
    ok=pg.locator('.done').count()>0;print(name,'moves',k,'finished',ok)
    if not ok:fails.append(name)
    pg.wait_for_timeout(300);pg.locator('.done .btn').last.click();pg.wait_for_timeout(400)
  logn=pg.evaluate("window.__core10.S().log.length");print('log',logn)
  if logn!=13:fails.append('log')
  if errs:fails.append(str(errs[:2]))
  b.close()
print('FAILED',fails)
