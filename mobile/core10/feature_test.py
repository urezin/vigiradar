from playwright.sync_api import sync_playwright
import json
URL='file:///home/claude/apps/core10v2/index.html'
close="document.querySelectorAll('dialog[open]').forEach(d=>d.close())"
res=[]
def ok(n,c):res.append((n,bool(c)));print(('PASS' if c else 'FAIL'),n)
with sync_playwright() as p:
  b=p.chromium.launch();ctx=b.new_context(viewport={'width':390,'height':844})
  ctx.add_init_script("localStorage.getItem('core10.v2')||localStorage.setItem('core10.v2',JSON.stringify({ob:true,lang:'en',start:'2026-12-08'}))")
  pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
  pg.goto(URL);pg.wait_for_timeout(500);pg.evaluate(close)
  # hide move via UI
  pg.locator('nav button').nth(2).click();pg.wait_for_timeout(300)
  pg.locator('.mv[data-id="hundred"]').click();pg.wait_for_timeout(300)
  pg.locator('#dH').click();pg.wait_for_timeout(300)
  hid=pg.evaluate("window.__core10.S().hide");ok('hide saved',hid==['hundred'])
  ok('grid label hidden','hidden' in pg.locator('.mv[data-id="hundred"]').inner_text())
  found=pg.evaluate("""()=>{const c=window.__core10;let n=0;for(let d=1;d<=28;d++){const i=c.dayInfo(d);const st=c.build(i.min,i.focus,d);if(st.some(s=>s.ex&&s.ex.id==='hundred'))n++}return n}""")
  ok('hidden move never in plan',found==0)
  bc=pg.evaluate("""()=>{const c=window.__core10;let n=0;for(let k=0;k<50;k++){const st=c.buildCustom({areas:['core'],min:20,stand:false,back:false,hard:false});if(st&&st.some(s=>s.ex&&s.ex.id==='hundred'))n++}return n}""")
  ok('hidden move never in builder',bc==0)
  # unhide
  pg.locator('.mv[data-id="hundred"]').click();pg.wait_for_timeout(300);pg.locator('#dH').click();pg.wait_for_timeout(200)
  ok('unhide',pg.evaluate("window.__core10.S().hide.length")==0)
  # fav boost: favourite toe taps; count first-move appearances
  base=pg.evaluate("""()=>{const c=window.__core10;let n=0;for(let d=1;d<=28;d++){const i=c.dayInfo(d);const st=c.build(i.min,i.focus,d);const ex=st.filter(s=>s.ex);if(ex.slice(1,4).some(s=>s.ex.id==='taps'))n++}return n}""")
  pg.evaluate("()=>{const S=window.__core10.S();S.fav=['taps']}")
  boosted=pg.evaluate("""()=>{const c=window.__core10;let n=0;for(let d=1;d<=28;d++){const i=c.dayInfo(d);const st=c.build(i.min,i.focus,d);const ex=st.filter(s=>s.ex);if(ex.slice(1,4).some(s=>s.ex.id==='taps'))n++}return n}""")
  ok(f'fav boost {base}->{boosted}',boosted>=base)
  # cooldown sweat
  pg.evaluate("()=>{window.__core10.S().cool='sweat'}")
  last=pg.evaluate("()=>{const c=window.__core10;const st=c.build(10,'core',3);return st[st.length-1].ex.id}")
  ok('sweat ends without child pose',last!='child')
  pg.evaluate("()=>{window.__core10.S().cool='stretch'}")
  last=pg.evaluate("()=>{const c=window.__core10;const st=c.build(10,'core',3);return st[st.length-1].ex.id}")
  ok('stretch ends with child pose',last=='child')
  # preview reorder
  pg.locator('nav button').nth(0).click();pg.wait_for_timeout(300);pg.locator('#hGoT').click();pg.wait_for_timeout(400)
  names=lambda: pg.evaluate("[...document.querySelectorAll('#dlg .seq li b')].map(b=>b.textContent)")
  n0=names();pg.locator('#dlg [data-u]').first.click();pg.wait_for_timeout(200);n1=names()
  ok('reorder moves item up',n1[0]==n0[1] and n1[1]==n0[0])
  ok('first item has no up button',pg.locator('#dlg .seq li').first.locator('[data-u]').count()==0)
  # player easier
  pg.locator('#dlg .btn').last.click();pg.wait_for_timeout(1200);pg.locator('#pNextB').click();pg.wait_for_timeout(500)
  ok('easier visible during move',pg.locator('#pEasy').is_visible())
  pg.locator('#pEasy').click();pg.wait_for_timeout(200)
  ok('easier shows mod','Easier' in pg.locator('#pCue').inner_text())
  pg.locator('#pNextB').click();pg.wait_for_timeout(300)
  ok('easier hidden in rest',not pg.locator('#pEasy').is_visible())
  # finish
  for k in range(40):
    if pg.locator('.done').count():break
    pg.locator('#pNextB').click();pg.wait_for_timeout(80)
  t=pg.locator('.done').inner_text();ok('kcal on finish','kcal' in t)
  pg.screenshot(path='/tmp/ft_done.png')
  # settings
  pg.evaluate(close);
  for k in range(3):
    if pg.locator('#openSet').is_visible():break
    pg.wait_for_timeout(300)
  b2=pg.locator('.done .btn').last
  if b2.count():b2.click();pg.wait_for_timeout(500)
  pg.evaluate(close);pg.click('#openSet');pg.wait_for_timeout(300)
  ok('music volume setting',pg.locator('#sMv button').count()==3)
  pg.locator('#sMv button').first.click();ok('mvol saved',abs(pg.evaluate("window.__core10.S().mvol")-0.3)<1e-9)
  ok('finish-with setting',pg.locator('#sCo button').count()==2)
  pg.locator('#sMv').scroll_into_view_if_needed();pg.screenshot(path='/tmp/ft_set.png')
  ok('no js errors',not errs);print(errs)
  b.close()
print('FAILED:',[n for n,c in res if not c])
