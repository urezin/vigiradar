from playwright.sync_api import sync_playwright
import json
URL='file:///home/claude/apps/core10v2/index.html'
close="document.querySelectorAll('dialog[open]').forEach(d=>d.close())"
fails=[]
def ok(n,c):
    print('PASS' if c else 'FAIL',n)
    if not c:fails.append(n)
with sync_playwright() as p:
  b=p.chromium.launch()
  def page(lang,handler):
    ctx=b.new_context(viewport={'width':390,'height':844},device_scale_factor=2)
    ctx.add_init_script("localStorage.setItem('core10.v2',JSON.stringify({ob:true,lang:'%s',start:'2026-12-08',vmode:'off'}))"%lang)
    pg=ctx.new_page();pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)))
    pg.route('**/api/health-ai',handler)
    pg.goto(URL);pg.wait_for_timeout(500);pg.evaluate(close);return pg
  # 1 AI success
  pg=page('el',lambda r:r.fulfill(status=200,content_type='application/json',body=json.dumps({'reply':'Ήπιες κινήσεις θα βοηθήσουν.','session':'period','areas':[],'minutes':8,'source':'ai'})))
  pg.fill('#askQ','πονάει η κοιλιά μου');pg.click('#askB');pg.wait_for_timeout(800)
  ok('ai reply shown','Ήπιες κινήσεις' in pg.locator('#askR').inner_text())
  ok('ai session card',pg.locator('#askR .askcard').count()==1 and 'περιόδου' in pg.locator('#askR .askcard').inner_text())
  pg.locator('#askR .askcard').click();pg.wait_for_timeout(400);ok('opens need sheet',pg.locator('#nG').count()==1)
  pg.evaluate(close);pg.evaluate("document.getElementById('ask').scrollIntoView({block:'center'})");pg.wait_for_timeout(300);pg.screenshot(path='/tmp/ai_el.png');ok('no errors',not pg.errs)
  # 2 offline fallback (503) with chip
  pg=page('en',lambda r:r.fulfill(status=503,body='{}'))
  pg.locator('#askS button').nth(1).click();pg.wait_for_timeout(800)
  ok('fallback neck',pg.locator('#askR .askcard').count()==1 and 'Neck' in pg.locator('#askR .askcard').inner_text())
  # 3 network abort fallback unknown -> start button
  pg=page('en',lambda r:r.abort())
  pg.fill('#askQ','just want to move');pg.click('#askB');pg.wait_for_timeout(900)
  ok('generic fallback button',pg.locator('#askGo').count()==1)
  pg.click('#askGo');pg.wait_for_timeout(400);ok('preview opened',pg.locator('#dlg[open]').count()==1)
  # 4 areas from AI
  pg=page('de',lambda r:r.fulfill(status=200,content_type='application/json',body=json.dumps({'reply':'Kräftige deinen Po.','session':None,'areas':['glutes'],'minutes':12})))
  pg.fill('#askQ','Po trainieren');pg.click('#askB');pg.wait_for_timeout(800)
  pg.click('#askGo');pg.wait_for_timeout(400);ok('areas preview',pg.locator('#dlg[open] .seq li').count()>=3)
  # 5 crisis
  pg=page('en',lambda r:r.fulfill(status=200,content_type='application/json',body=json.dumps({'reply':'','crisis':True})))
  pg.fill('#askQ','x x');pg.click('#askB');pg.wait_for_timeout(600)
  ok('crisis message','alone' in pg.locator('#askR').inner_text() and pg.locator('#askR .askcard').count()==0)
  b.close()
print('FAILED',fails)
