from playwright.sync_api import sync_playwright
import re,json
URL='file:///home/claude/apps/core10v2/index.html'
EN=re.compile(r"\b(the|your|and|with|minutes?|Start|Rest|Next|Done|Today|Settings|days?|moves|session)\b")
def leftovers(t,names):
    out=[]
    for line in t.split('\n'):
        l=line.strip()
        if not l or l in names: continue
        if EN.search(l) and not re.search('[α-ωΑ-Ω]',l): out.append(l)
    return out
with sync_playwright() as p:
    b=p.chromium.launch();ctx=b.new_context(viewport={'width':390,'height':844},locale='el-GR')
    pg=ctx.new_page();errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto(URL);pg.wait_for_timeout(600)
    names=set(pg.evaluate("window.__core10.EX.map(e=>e.n)"))
    lang=pg.evaluate("window.__core10.S().lang");print('default lang',lang, 'html lang',pg.evaluate("document.documentElement.lang"))
    # onboarding
    print('onboarding leftovers',leftovers(pg.evaluate("document.body.innerText"),names)[:8])
    pg.evaluate("""()=>{const S=window.__core10.S();S.ob=true;localStorage.setItem('core10.v2',JSON.stringify(S))}""");pg.reload();pg.wait_for_timeout(600)
    bad={}
    for h in ['today','plan','moves','progress']:
        pg.evaluate(f"location.hash='{h}'");pg.reload();pg.wait_for_timeout(500)
        bad[h]=leftovers(pg.evaluate("document.body.innerText"),names)
    for k,v in bad.items(): print(k,len(v),v[:10])
    pg.screenshot(path='/tmp/el_today.png')
    b.close();print('errors',errs)
