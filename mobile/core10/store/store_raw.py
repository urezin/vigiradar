from playwright.sync_api import sync_playwright
import json,datetime,random
random.seed(3)
URL='file:///home/claude/apps/core10v2/index.html'
today=datetime.date(2026,12,8)
start=today-datetime.timedelta(days=11)
log=[];done={}
for d in range(0,11):
    if d in (4,8):continue
    dt=start+datetime.timedelta(days=d);done[str(d+1)]=True
    m=random.choice([10,12,12,14,15])
    log.append({'date':dt.isoformat(),'name':'Day %d'%(d+1),'min':m,'f':{'core':m*25,'glutes':m*15,'back':m*10,'stretch':m*8},'t':random.choice([7,8,19,20])})
for w in range(2,9):
    for k in range(random.choice([2,3,4])):
        dt=today-datetime.timedelta(days=7*w+k*2);m=random.choice([10,12,15,20])
        log.append({'date':dt.isoformat(),'name':'Core blast','min':m,'f':{'core':m*30,'glutes':m*20},'t':8})
log.sort(key=lambda x:x['date'])
close="document.querySelectorAll('dialog[open]').forEach(d=>d.close())"
with sync_playwright() as p:
  b=p.chromium.launch()
  for lang in ['en','el']:
    S={'ob':True,'lang':lang,'look':'cine','goal':'core','level':1,'equip':'wall','mins':10,'start':start.isoformat(),'done':done,'log':log,'energy':{},'wgoal':60,'fav':['hundred','bridge']}
    ctx=b.new_context(viewport={'width':390,'height':693},device_scale_factor=3)
    ctx.add_init_script("localStorage.setItem('core10.v2',JSON.stringify(%s));Date.now=(o=>()=>o()-0)(Date.now)"%json.dumps(S))
    pg=ctx.new_page();pg.goto(URL);pg.wait_for_timeout(900);pg.evaluate(close)
    nav=dict(en=['Today','Plan','Moves','Progress'],el=['Σήμερα','Πρόγραμμα','Ασκήσεις','Πρόοδος'])[lang]
    def tab(i):pg.locator('nav button, nav a').filter(has_text=nav[i]).first.click();pg.wait_for_timeout(700);pg.evaluate("scrollTo(0,0)")
    tab(0);pg.screenshot(path=f'/tmp/raw_{lang}_today.png')
    pg.locator('#buildB').click();pg.wait_for_timeout(500)
    # pick areas
    for lab in (['Core','Glutes & legs'] if lang=='en' else ['Κορμός','Γλουτοί & πόδια']):
        l=pg.locator('#dlg button').filter(has_text=lab)
        if l.count():l.first.click()
    pg.wait_for_timeout(300);pg.screenshot(path=f'/tmp/raw_{lang}_builder.png');pg.evaluate(close);pg.wait_for_timeout(200)
    tab(3);pg.screenshot(path=f'/tmp/raw_{lang}_progress.png')
    tab(2);pg.screenshot(path=f'/tmp/raw_{lang}_moves.png')
    tab(1);pg.screenshot(path=f'/tmp/raw_{lang}_plan.png')
    tab(0);pg.locator('#hGoT').click();pg.wait_for_timeout(400)
    st=pg.locator('#dlg button').filter(has_text='Έναρξη' if lang=='el' else 'Start')
    if st.count():st.first.click()
    pg.wait_for_timeout(1200);pg.locator('#pNextB').click();pg.wait_for_timeout(5200)
    pg.screenshot(path=f'/tmp/raw_{lang}_player.png')
    ctx.close()
  b.close()
