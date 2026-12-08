from playwright.sync_api import sync_playwright
import shutil
CAP={
'en':{'today':('YOUR 10-MINUTE PILATES COACH','A new plan every day, free'),
'builder':('BUILD ANY WORKOUT','Pick body areas, minutes and intensity'),
'player':('VOICE COACHING, MOVE BY MOVE','Moving figure, form tips and a timer'),
'moves':('37 MOVES, MAT AND WALL','Cues, common mistakes and easier versions'),
'progress':('SEE YOUR PROGRESS','Streaks, weekly minutes and body balance'),
'plan':('28-DAY PLANS FOR EVERY GOAL','Core, posture, glutes and flexibility')},
'el':{'today':('Ο ΠΡΟΠΟΝΗΤΗΣ ΣΟΥ PILATES ΣΕ 10 ΛΕΠΤΑ','Νέο πρόγραμμα κάθε μέρα, δωρεάν'),
'builder':('ΦΤΙΑΞΕ ΤΗΝ ΠΡΟΠΟΝΗΣΗ ΣΟΥ','Διάλεξε περιοχές, λεπτά και ένταση'),
'player':('ΦΩΝΗΤΙΚΗ ΚΑΘΟΔΗΓΗΣΗ','Κινούμενη φιγούρα, συμβουλές και χρονόμετρο'),
'moves':('37 ΑΣΚΗΣΕΙΣ ΣΤΟ ΣΤΡΩΜΑ ΚΑΙ ΣΤΟΝ ΤΟΙΧΟ','Οδηγίες, συχνά λάθη και πιο εύκολες εκδοχές'),
'progress':('ΔΕΣ ΤΗΝ ΠΡΟΟΔΟ ΣΟΥ','Σερί, λεπτά ανά εβδομάδα και ισορροπία σώματος'),
'plan':('ΠΡΟΓΡΑΜΜΑΤΑ 28 ΗΜΕΡΩΝ','Κορμός, στάση, γλουτοί και ευλυγισία')}}
ORDER=['today','builder','player','moves','progress','plan']
T="""<html><body style="margin:0;width:1080px;height:1920px;overflow:hidden;background:radial-gradient(120%% 70%% at 50%% 0%%,#ff5a6e 0%%,#8a2342 38%%,#0c0911 72%%);font-family:%s">
<div style="padding:110px 80px 0;text-align:center;color:#fff">
<div style="font:%s;font-size:%dpx;line-height:1.02;letter-spacing:.5px">%s</div>
<div style="font:500 40px Roboto,sans-serif;margin-top:22px;opacity:.9">%s</div></div>
<div style="position:absolute;left:50%%;top:%dpx;transform:translateX(-50%%);width:780px;height:1386px;border-radius:64px;padding:16px;background:#1b1424;box-shadow:0 40px 120px #000c,0 0 0 2px #ffffff22">
<img src="file://%s" style="width:100%%;height:100%%;object-fit:cover;object-position:top;border-radius:50px;display:block"></div></body></html>"""
with sync_playwright() as p:
  b=p.chromium.launch();pg=b.new_page(viewport={'width':1080,'height':1920})
  for lang in ['en','el']:
    for k,n in enumerate(ORDER):
      h,s=CAP[lang][n]
      if lang=='en': font,fs="400 1px Anton,Impact,sans-serif",96 if len(h)<24 else 84
      else: font,fs="800 1px Roboto,sans-serif;font-stretch:75%",80 if len(h)<26 else 66
      top=500
      html=T%('Roboto',font,fs,h,s,top,f'/tmp/raw_{lang}_{n}.png')
      open('/tmp/st.html','w').write(html);pg.goto('file:///tmp/st.html');pg.wait_for_timeout(250)
      pg.screenshot(path=f'/tmp/store/phone-{lang}-{k+1}-{n}.png')
  # feature graphic
  for lang,h,s in [('en','FREE PILATES AT HOME','10-minute guided workouts with a voice coach'),('el','ΔΩΡΕΑΝ PILATES ΣΤΟ ΣΠΙΤΙ','Καθοδηγούμενες προπονήσεις 10 λεπτών με φωνή')]:
    pg.set_viewport_size({'width':1024,'height':500})
    font="400 84px Anton,Impact,sans-serif" if lang=='en' else "800 70px Roboto,sans-serif;font-stretch:75%"
    html=f"""<html><body style="margin:0;width:1024px;height:500px;overflow:hidden;background:linear-gradient(120deg,#ff5a6e 0%,#e2405c 45%,#5a1830 100%);font-family:Roboto">
<div style="position:absolute;left:56px;top:70px;width:520px;color:#fff">
<div style="display:flex;align-items:center;gap:14px;font:700 36px Roboto"><img src="file:///home/claude/vigiradar/mobile/core10/assets/icon-only.png" style="width:64px;height:64px;border-radius:16px">Core10 Pilates</div>
<div style="font:{font};line-height:1.0;margin-top:30px">{h}</div>
<div style="font:500 28px Roboto;margin-top:18px;opacity:.95">{s}</div></div>
<div style="position:absolute;right:40px;top:40px;width:400px;height:420px;border-radius:36px;overflow:hidden;box-shadow:0 20px 60px #0008">
<img src="file:///tmp/raw_{lang}_player.png" style="width:100%;object-fit:cover;object-position:0 -60px;transform:scale(1.0);display:block"></div></body></html>"""
    open('/tmp/st.html','w').write(html);pg.goto('file:///tmp/st.html');pg.wait_for_timeout(250)
    pg.screenshot(path=f'/tmp/store/feature-graphic-{lang}.png')
  b.close()
from PIL import Image
Image.open('/home/claude/vigiradar/mobile/core10/assets/icon-only.png').convert('RGB').resize((512,512),Image.LANCZOS).save('/tmp/store/icon-512.png')
