# Vraie modification du texte : après export, l'ancien texte n'est plus dans le fichier et le nouveau est du vrai texte.
# Usage : python3 tests/realtext.py  (sert windows/app, ouvre plusieurs PDF, modifie des lignes à la souris, exporte, vérifie avec pdftotext)
import asyncio, base64, os, subprocess, sys, time
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, 'windows', 'app')
DOCS = os.path.join(ROOT, 'tests', 'docs')
OUT = '/tmp/rt'; os.makedirs(OUT, exist_ok=True)
# (fichier, début de la ligne d'origine, nouveau texte, texte d'origine qui ne doit plus exister)
CASES = [
  ('paie.pdf', 'Salaire de base', 'Salaire mensuel brut', 'Salaire de base'),
  ('paie.pdf', '2 501,04', '2 789,37', '2 501,04'),
  ('paie.pdf', 'Net à payer', 'Net à payer avant impôt sur le revenu : 2 987,65 EUR', '2 633,35'),
  ('paie.pdf', 'VIR-2026', 'VIR-2026-11-0077', 'VIR-2026-10-0042'),
  ('lettre.pdf', 'Devis n°', 'Devis n° 2026-099', '2026-042'),
  ('rl.pdf', 'Petit texte de', 'Petit texte modifié', 'Petit texte de'),
  ('rl.pdf', 'Texte espacé', 'Texte espacé modifié', 'lettre par lettre'),
  ('rl.pdf', 'Texteinclin', 'Texte penché', 'degrés'),
  ('inv.pdf', '1 250,00', '1 480,00 €', '1 250,00'),
  ('inv.pdf', 'Client :', 'Client : Félix Bois – 3 avenue de Hongrie, 13200 Arles', 'Martin Dupont'),
]
def ok(name, cond, info=''):
  print(('✅ ' if cond else '❌ ') + name + ('' if cond else '  → ' + str(info)[:300])); return cond
async def main():
  srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8791', '-d', APP], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
  res = True
  try:
    async with async_playwright() as p:
      b = await getattr(p, os.environ.get('ENGINE', 'chromium')).launch()
      for doc in [d for d in dict.fromkeys(c[0] for c in CASES) if not os.environ.get('DOC') or d == os.environ['DOC']]:
        pg = await b.new_page(viewport={'width':1400, 'height':1000})
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: m.type in ('error','warning') and errs.append(m.text[:300] + ' @ ' + str(m.location)))
        await pg.goto('http://127.0.0.1:8791/index.html?debug'); await pg.wait_for_timeout(800)
        path = os.path.join(DOCS, doc) if os.path.exists(os.path.join(DOCS, doc)) else os.path.join(OUT, doc)
        await pg.set_input_files('#fOpen', path); await pg.wait_for_timeout(1500)
        await pg.click('#editBtn'); await pg.wait_for_timeout(1200)
        for d, start, new, old in [c for c in CASES if c[0] == doc]:
          L = await pg.evaluate("""async (st)=>{const P=window.__pyr; const Ls=await P.getLines(P.cur()); const L=Ls.find(l=>l.str.startsWith(st)); if(!L) return null;
            const s=P.S.scale,r=document.querySelector('#ov').getBoundingClientRect(); const co=Math.cos(L.ang), si=Math.sin(L.ang), u=Math.min(8,L.w/2), v=-L.fs*0.3;
            return [r.left+(L.x+u*co-v*si)*s, r.top+(L.y+u*si+v*co)*s, L.str]}""", start)
          if not L: res &= ok(f'{doc} : ligne « {start} » trouvée', False); continue
          print('   ligne', L[2][:40], flush=True)
          await pg.mouse.click(L[0], L[1]); await pg.wait_for_timeout(1300)
          await pg.keyboard.press('Control+A'); await pg.keyboard.type(new); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(400)
        print('   export…', flush=True)
        b64 = await pg.evaluate("""async ()=>{const P=window.__pyr; const by=await Promise.race([P.exportPdf(P.S.pages.map((_,i)=>i),'x.pdf',null,{returnBytes:true, redact:true}), new Promise(r=>setTimeout(()=>r(null),60000))]); if(!by) return 'TIMEOUT';
          let s=''; const u=new Uint8Array(by); for(let i=0;i<u.length;i+=32768) s+=String.fromCharCode.apply(null,u.subarray(i,i+32768)); return btoa(s)}""")
        if b64 == 'TIMEOUT': res &= ok(f'{doc} : export terminé', False, errs); await pg.close(); continue
        outp = os.path.join(OUT, 'out-' + doc); open(outp, 'wb').write(base64.b64decode(b64))
        txt = subprocess.run(['pdftotext', '-raw', outp, '-'], capture_output=True, text=True).stdout
        fr = subprocess.run(['pdffonts', outp], capture_output=True, text=True); fonts = fr.stdout
        res &= ok(f'{doc} : polices intégrées valides (pdffonts sans erreur)', 'invalid' not in fr.stderr.lower() and 'error' not in fr.stderr.lower(), fr.stderr)
        img = subprocess.run(['pdfimages', '-list', outp], capture_output=True, text=True).stdout.count('\n') - 2
        norm = lambda s: ''.join(s.split())
        for d, start, new, old in [c for c in CASES if c[0] == doc]:
          res &= ok(f'{doc} : « {new} » écrit en vrai texte', norm(new) in norm(txt), norm(txt)[:400])
          res &= ok(f'{doc} : ancien « {old} » retiré du fichier', norm(old) not in norm(txt), norm(txt)[:400])
        res &= ok(f'{doc} : aucune image ajoutée (pas de texte collé en image)', img <= (1 if doc == 'images.pdf' else 0), f'{img} images')
        res &= ok(f'{doc} : pas d’erreur', not errs, errs)
        subprocess.run(['pdftoppm', '-r', '110', '-png', '-f', '1', '-l', '1', outp, os.path.join(OUT, 'png-' + doc[:-4])])
        print('   polices :', ' | '.join(l.split()[0] for l in fonts.splitlines()[2:]))
        await pg.close()
      await b.close()
  finally:
    srv.kill()
  print('RÉSULTAT', '✅' if res else '❌')
asyncio.run(main())
