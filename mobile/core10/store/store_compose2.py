from playwright.sync_api import sync_playwright
import shutil
CAP0={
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
CAP2={
'es':{'today':('TU COACH DE PILATES EN 10 MINUTOS','Un plan nuevo cada día, gratis'),'builder':('CREA CUALQUIER ENTRENO','Elige zonas, minutos e intensidad'),'player':('COACH DE VOZ, EJERCICIO A EJERCICIO','Figura en movimiento, consejos y temporizador'),'moves':('37 EJERCICIOS EN ESTERILLA Y PARED','Indicaciones, errores comunes y versiones fáciles'),'progress':('MIRA TU PROGRESO','Rachas, minutos por semana y equilibrio corporal'),'plan':('PLANES DE 28 DÍAS PARA CADA META','Core, postura, glúteos y flexibilidad')},
'fr':{'today':('TON COACH PILATES EN 10 MINUTES','Un nouveau programme chaque jour, gratuit'),'builder':('CRÉE TA SÉANCE','Choisis zones, minutes et intensité'),'player':('COACHING VOCAL, EXERCICE PAR EXERCICE','Silhouette animée, conseils et minuteur'),'moves':('37 EXERCICES AU TAPIS ET AU MUR','Consignes, erreurs fréquentes et versions faciles'),'progress':('SUIS TES PROGRÈS','Séries, minutes par semaine et équilibre du corps'),'plan':('PROGRAMMES DE 28 JOURS','Gainage, posture, fessiers et souplesse')},
'de':{'today':('DEIN PILATES-COACH IN 10 MINUTEN','Jeden Tag ein neuer Plan, kostenlos'),'builder':('STELL DEIN WORKOUT ZUSAMMEN','Zonen, Minuten und Intensität wählen'),'player':('SPRACH-COACHING FÜR JEDE ÜBUNG','Bewegte Figur, Tipps und Timer'),'moves':('37 ÜBUNGEN AUF MATTE UND WAND','Hinweise, häufige Fehler und leichtere Varianten'),'progress':('SIEH DEINEN FORTSCHRITT','Serien, Minuten pro Woche und Körperbalance'),'plan':('28-TAGE-PLÄNE FÜR JEDES ZIEL','Core, Haltung, Po und Beweglichkeit')},
'it':{'today':('IL TUO COACH DI PILATES IN 10 MINUTI','Un piano nuovo ogni giorno, gratis'),'builder':('CREA IL TUO ALLENAMENTO','Scegli zone, minuti e intensità'),'player':('COACH VOCALE, ESERCIZIO PER ESERCIZIO','Figura in movimento, consigli e timer'),'moves':('37 ESERCIZI SU TAPPETINO E MURO','Indicazioni, errori comuni e versioni facili'),'progress':('GUARDA I TUOI PROGRESSI','Serie, minuti a settimana ed equilibrio del corpo'),'plan':('PIANI DI 28 GIORNI PER OGNI OBIETTIVO','Core, postura, glutei e flessibilità')},
'pt':{'today':('SEU COACH DE PILATES EM 10 MINUTOS','Um plano novo todo dia, grátis'),'builder':('MONTE QUALQUER TREINO','Escolha áreas, minutos e intensidade'),'player':('COACH DE VOZ, EXERCÍCIO A EXERCÍCIO','Figura em movimento, dicas e cronômetro'),'moves':('37 EXERCÍCIOS NO TAPETE E NA PAREDE','Instruções, erros comuns e versões fáceis'),'progress':('VEJA SEU PROGRESSO','Sequências, minutos por semana e equilíbrio'),'plan':('PLANOS DE 28 DIAS PARA CADA META','Core, postura, glúteos e flexibilidade')}}
FEAT={'en':('FREE PILATES AT HOME','10-minute guided workouts with a voice coach'),'el':('ΔΩΡΕΑΝ PILATES ΣΤΟ ΣΠΙΤΙ','Καθοδηγούμενες προπονήσεις 10 λεπτών με φωνή'),'es':('PILATES GRATIS EN CASA','Entrenos guiados de 10 minutos con coach de voz'),'fr':('PILATES GRATUIT À LA MAISON','Séances guidées de 10 minutes avec coach vocal'),'de':('KOSTENLOSES PILATES ZU HAUSE','Geführte 10-Minuten-Workouts mit Sprach-Coach'),'it':('PILATES GRATIS A CASA','Allenamenti guidati di 10 minuti con coach vocale'),'pt':('PILATES GRÁTIS EM CASA','Treinos guiados de 10 minutos com coach de voz')}
CAP=dict(CAP2,**CAP0)
for _l,_v in {'en': ('FOR HOW YOU FEEL', 'Period comfort, back relief, sleep and more'), 'el': ('ΓΙΑ ΤΟ ΠΩΣ ΝΙΩΘΕΙΣ', 'Περίοδος, μέση, ύπνος και άλλα'), 'es': ('SEGÚN CÓMO TE SIENTES', 'Alivio menstrual, lumbar, sueño y más'), 'fr': ('SELON TON RESSENTI', 'Règles, dos, sommeil et plus'), 'de': ('FÜR DEIN BEFINDEN', 'Periode, Rücken, Schlaf und mehr'), 'it': ('IN BASE A COME TI SENTI', 'Mestruazioni, schiena, sonno e altro'), 'pt': ('PARA COMO VOCÊ SE SENTE', 'Cólicas, lombar, sono e mais')}.items():CAP[_l]['needs']=_v
ORDER=['today','builder','player','moves','progress','plan','needs']
T="""<html><body style="margin:0;width:1080px;height:1920px;overflow:hidden;background:radial-gradient(120%% 70%% at 50%% 0%%,#ff5a6e 0%%,#8a2342 38%%,#0c0911 72%%);font-family:%s">
<div style="padding:110px 80px 0;text-align:center;color:#fff">
<div style="font:%s;font-size:%dpx;line-height:1.02;letter-spacing:.5px">%s</div>
<div style="font:500 40px Roboto,sans-serif;margin-top:22px;opacity:.9">%s</div></div>
<div style="position:absolute;left:50%%;top:%dpx;transform:translateX(-50%%);width:780px;height:1386px;border-radius:64px;padding:16px;background:#1b1424;box-shadow:0 40px 120px #000c,0 0 0 2px #ffffff22">
<img src="file://%s" style="width:100%%;height:100%%;object-fit:cover;object-position:top;border-radius:50px;display:block"></div></body></html>"""
with sync_playwright() as p:
  b=p.chromium.launch();pg=b.new_page(viewport={'width':1080,'height':1920})
  for lang in CAP:
    for k,n in enumerate(ORDER):
      h,s=CAP[lang][n]
      font,fs=("400 1px Anton,Impact,sans-serif",96 if len(h)<24 else (84 if len(h)<32 else 76)) if lang!="el" else ("800 1px Roboto,sans-serif;font-stretch:75%",80 if len(h)<26 else 66)
      top=500
      html=T%('Roboto',font,fs,h,s,top,f'/tmp/raw_{lang}_{n}.png')
      open('/tmp/st.html','w').write(html);pg.goto('file:///tmp/st.html');pg.wait_for_timeout(250)
      pg.screenshot(path=f'/tmp/store/phone-{lang}-{k+1}-{n}.png')
  # feature graphic
  for lang,(h,s) in FEAT.items():
    pg.set_viewport_size({'width':1024,'height':500})
    font="400 76px Anton,Impact,sans-serif" if lang!="el" else "800 70px Roboto,sans-serif;font-stretch:75%"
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

