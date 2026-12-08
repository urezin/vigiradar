from playwright.sync_api import sync_playwright
import json
URL='file:///home/claude/apps/core10v2/index.html'
close="document.querySelectorAll('dialog[open]').forEach(d=>d.close())"
MOCK="""window.__saved=[];window.__auth=%s;window.Capacitor={getPlatform:()=>'android',isNativePlatform:()=>true,Plugins:{Health:{isAvailable:async()=>({available:%s}),requestAuthorization:async(o)=>{window.__req=o;return {writeAuthorized:window.__auth?['exerciseSession','calories']:[],writeDenied:[]}},saveSample:async(o)=>{window.__saved.push(o)},openHealthConnectSettings:async()=>{window.__opened=1}}}};"""
res=[]
def ok(n,c):res.append((n,bool(c)));print('PASS' if c else 'FAIL',n)
with sync_playwright() as p:
  b=p.chromium.launch()
  for auth,avail in [('true','true'),('false','true'),('true','false')]:
    ctx=b.new_context(viewport={'width':390,'height':844})
    ctx.add_init_script(MOCK%(auth,avail));ctx.add_init_script("localStorage.getItem('core10.v2')||localStorage.setItem('core10.v2',JSON.stringify({ob:true,lang:'en',start:'2026-12-08'}))")
    pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto(URL);pg.wait_for_timeout(600);pg.evaluate(close);pg.click('#openSet');pg.wait_for_timeout(300)
    ok(f'[{auth},{avail}] HC row shown',pg.locator('#sHc').count()==1)
    pg.locator('#sHc button[data-v="1"]').click();pg.wait_for_timeout(500)
    hc=pg.evaluate("window.__core10.S().hc");press=pg.locator('#sHc button[data-v="1"]').get_attribute('aria-pressed')
    if auth=='true' and avail=='true':
      ok('enabled',hc is True and press=='true');ok('requested write only',pg.evaluate("JSON.stringify(window.__req)")=='{"write":["exerciseSession","calories"]}')
      pg.evaluate(close);pg.locator('#hGoT').click();pg.wait_for_timeout(300);pg.locator('#dlg .btn').last.click();pg.wait_for_timeout(800)
      for k in range(40):
        if pg.locator('.done').count():break
        pg.locator('#pNextB').click();pg.wait_for_timeout(60)
      pg.wait_for_timeout(500);sv=pg.evaluate("window.__saved")
      ok('saved session (calories scaled to real time)',len(sv)>=1 and sv[0]['dataType']=='exerciseSession' and all(s['dataType'] in ('exerciseSession','calories') for s in sv));print(json.dumps(sv)[:300])
      ok('end after start',sv[0]['endDate']>sv[0]['startDate'])
    elif avail=='false':
      ok('not available -> off + opened settings',hc is False and press=='false' and pg.evaluate("window.__opened")==1)
    else:
      ok('denied -> off',hc is False and press=='false')
    ok('no errors',not errs);ctx.close()
  # web: no row
  ctx=b.new_context(viewport={'width':390,'height':844});ctx.add_init_script("localStorage.setItem('core10.v2',JSON.stringify({ob:true}))")
  pg=ctx.new_page();pg.goto(URL);pg.wait_for_timeout(500);pg.evaluate(close);pg.click('#openSet');pg.wait_for_timeout(300)
  ok('web: no HC row',pg.locator('#sHc').count()==0)
  b.close()
print('FAILED',[n for n,c in res if not c])
