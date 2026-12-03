# Images de présentation (Microsoft Store 3840×2160, Mac App Store 2880×1800, iPhone 6,9" 1320×2868, iPad 13" 2064×2752)
# python3 composer.py        → toutes les images ; python3 composer.py mac → seulement celles du Mac
# à partir des captures brutes de brut/ (captures-ordi.py, captures-mobile.py)
import os, sys, html
from playwright.sync_api import sync_playwright
H = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(H, 'brut')
ICON = os.path.abspath(os.path.join(H, '..', '..', 'windows', 'build', 'icon.png'))
OUT_MS = os.path.join(H, '..', 'captures'); OUT_AP = os.path.join(H, '..', 'apple', 'captures')
os.makedirs(OUT_MS, exist_ok=True); os.makedirs(OUT_AP, exist_ok=True)
ACC = '#d97a45'

ORDI = [
  ('1-modifier-le-texte', 'modifier', 'Modifiez le <em>vrai texte</em> de vos PDF',
   'Même police, même taille, même couleur : l’ancien texte disparaît vraiment du fichier.',
   ['Factures, devis, fiches de paie', 'Chiffres dans la police d’origine', 'Le texte reste copiable']),
  ('2-signature', 'signature', 'Signez en <em>un geste</em>',
   'Dessinée, tapée ou importée, posée exactement où vous voulez.',
   ['Signature électronique horodatée', 'Mémorisée sur votre appareil', 'Nom et date ajoutés en un clic']),
  ('3-impression', 'impression', 'Imprimez <em>exactement</em> ce que vous voyez',
   'Aperçu des feuilles et tous les réglages au même endroit.',
   ['Recto verso, A4, A3, A5, Lettre', '1, 2 ou 4 pages par feuille', 'Numérisation depuis l’imprimante']),
  ('4-separer-les-pages', 'separer', 'Séparez, fusionnez, <em>réorganisez</em>',
   'Une page par fichier, par parties ou seulement les pages choisies.',
   ['Fusion de PDF, Word, Excel et images', 'Pivoter, dupliquer, supprimer', 'Texte des pages scannées reconnu']),
  ('5-lecture', 'lecture', 'Le lecteur PDF <em>rapide et léger</em>',
   'Ouvrez, lisez, cherchez. Vos documents restent sur votre ordinateur.',
   ['Gratuit, sans publicité', 'Sans compte ni inscription', '100 % hors ligne']),
  ('6-personnaliser', 'personnaliser', 'Pyramid PDF, <em>à votre image</em>',
   'Thèmes clair ou sombre, couleurs et disposition des outils.',
   ['4 thèmes, 11 couleurs', '3 dispositions, taille réglable', 'Onglets pour plusieurs documents']),
]
MOBILE = [
  ('1-modifier', 'modifier', 'Modifiez le <em>vrai texte</em>', 'Même police, même couleur. L’ancien texte disparaît vraiment.'),
  ('2-signature', 'signature', 'Signez en <em>un geste</em>', 'Dessinée ou tapée, posée où vous voulez.'),
  ('3-separer', 'separer', 'Séparez <em>vos pages</em>', 'Une page par fichier, par parties ou à la carte.'),
  ('4-lecture', 'lecture', 'Lisez, imprimez, <em>scannez</em>', 'Scanner de documents et imprimante du Wi-Fi.'),
  ('5-clair', 'clair', 'Clair ou sombre, <em>à votre goût</em>', 'Vos documents restent sur votre appareil.'),
]
CSS = f"""
*{{box-sizing:border-box;margin:0}} html,body{{width:100%;height:100%;overflow:hidden}}
body{{font-family:'Inter Display','Inter',system-ui,sans-serif;color:#f6f1ec;-webkit-font-smoothing:antialiased;
  background:radial-gradient(1200px 800px at 88% 8%,rgba(217,122,69,.55),transparent 60%),
             radial-gradient(900px 700px at 0% 100%,rgba(217,122,69,.22),transparent 60%),
             linear-gradient(155deg,#221e22 0%,#141216 55%,#0f0e11 100%);position:relative}}
body:before{{content:'';position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.05) 1px,transparent 1px);background-size:26px 26px;
  -webkit-mask-image:linear-gradient(180deg,#000,transparent 75%)}}
em{{font-style:normal;background:linear-gradient(90deg,#ffb27e,{ACC});-webkit-background-clip:text;background-clip:text;color:transparent}}
.brand{{display:flex;align-items:center;gap:14px;font-weight:600;letter-spacing:.2px;color:#e9e1da}}
.brand img{{border-radius:22%;box-shadow:0 8px 24px rgba(0,0,0,.35)}}
h1{{font-weight:800;letter-spacing:-1.5px;line-height:1.03}}
.sub{{color:#cbc2ba;line-height:1.35;font-weight:450}}
ul{{list-style:none;padding:0}} li{{display:flex;align-items:center;gap:14px;color:#efe8e2;font-weight:550}}
li i{{flex:none;border-radius:50%;background:{ACC};display:grid;place-items:center;box-shadow:0 0 0 6px rgba(217,122,69,.16)}}
li i:after{{content:'';border:solid #fff;border-width:0 3px 3px 0;transform:rotate(45deg) translate(-1px,-2px)}}
.shot{{position:absolute;overflow:hidden;background:#000;box-shadow:0 50px 140px rgba(0,0,0,.65),0 0 0 1px rgba(255,255,255,.10)}}
.shot img{{display:block;width:100%}}
"""
def ordi_html(src, title, sub, pts, top=150):
    li = ''.join(f'<li><i style="width:30px;height:30px"></i>{html.escape(p)}</li>' for p in pts)
    return f"""<html><head><meta charset=utf-8><style>{CSS}
    .l{{position:absolute;left:96px;top:0;bottom:0;width:640px;display:flex;flex-direction:column;justify-content:center;gap:34px}}
    .brand{{font-size:26px}} h1{{font-size:78px}} .sub{{font-size:28px;max-width:600px}} ul{{display:grid;gap:18px;margin-top:6px}} li{{font-size:25px}}
    li i:after{{width:7px;height:13px}}
    .shot{{left:790px;top:{top}px;width:1240px;border-radius:22px}}
    </style></head><body><div class=l><div class=brand><img src="file://{ICON}" width=54 height=54>Pyramid PDF</div>
    <h1>{title}</h1><div class=sub>{html.escape(sub)}</div><ul>{li}</ul></div>
    <div class=shot><img src="file://{src}"></div></body></html>"""
def mobile_html(src, title, sub, dev):
    if dev == 'iphone':
        top, hs, ss, w, left, y, rad, bez = 84, 38, 18, 330, 55, 318, 46, 9
    else:
        top, hs, ss, w, left, y, rad, bez = 110, 62, 26, 760, 136, 380, 34, 12
    return f"""<html><head><meta charset=utf-8><style>{CSS}
    .t{{position:absolute;left:0;right:0;top:{top}px;text-align:center;padding:0 28px;display:flex;flex-direction:column;align-items:center;gap:{round(hs*.38)}px}}
    .brand{{font-size:{round(ss*.95)}px;gap:10px}} .brand img{{width:{round(ss*1.9)}px;height:{round(ss*1.9)}px}}
    h1{{font-size:{hs}px;letter-spacing:-1px;max-width:{w+80}px}} .sub{{font-size:{ss}px;max-width:{w+60}px}}
    .shot{{left:{left}px;top:{y}px;width:{w}px;border-radius:{rad}px;border:{bez}px solid #0b0a0c;outline:1.5px solid rgba(255,255,255,.14);outline-offset:-1px}}
    </style></head><body><div class=t><div class=brand><img src="file://{ICON}">Pyramid PDF</div><h1>{title}</h1><div class=sub>{html.escape(sub)}</div></div>
    <div class=shot><img src="file://{src}"></div></body></html>"""
def render(pg, doc, path):
    tmp = os.path.join(H, '_tmp.html'); open(tmp, 'w').write(doc)
    pg.goto('file://' + tmp); pg.wait_for_timeout(500); pg.screenshot(path=path); os.remove(tmp)
with sync_playwright() as p:
    b = p.chromium.launch()
    MAC = len(sys.argv) > 1 and sys.argv[1] == 'mac'
    # Mac App Store : 16/10, 2880×1800
    pg = b.new_page(viewport={'width': 1920, 'height': 1200}, device_scale_factor=1.5)
    for n, src, t, s, pts in ORDI: render(pg, ordi_html(os.path.join(B, src + '.png'), t, s, pts, top=212), os.path.join(OUT_AP, 'mac-' + n + '.png'))
    if MAC: b.close(); print('ok'); sys.exit()
    pg = b.new_page(viewport={'width': 1920, 'height': 1080}, device_scale_factor=2)
    for n, src, t, s, pts in ORDI: render(pg, ordi_html(os.path.join(B, src + '.png'), t, s, pts), os.path.join(OUT_MS, n + '.png'))
    for dev, vp, dpr in [('iphone', (440, 956), 3), ('ipad', (1032, 1376), 2)]:
        pg = b.new_page(viewport={'width': vp[0], 'height': vp[1]}, device_scale_factor=dpr)
        for n, src, t, s in MOBILE: render(pg, mobile_html(os.path.join(B, f'{dev}-{src}.png'), t, s, dev), os.path.join(OUT_AP, f'{dev}-{n}.png'))
    b.close()
print('ok')
