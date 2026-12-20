# Séparer les pages : une page par fichier, toutes les N pages, par parties, sélection ; onglets + téléchargements
import asyncio, os, subprocess, sys, time
from playwright.async_api import async_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, 'windows', 'app'); DOC = os.path.join(ROOT, 'tests', 'docs', 'multi.pdf')
def ok(n, c, i=''):
  print(('✅ ' if c else '❌ ') + n + ('' if c else '  → ' + str(i)[:300])); return c
async def main():
  srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8793', '-d', APP], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
  res = True
  try:
    async with async_playwright() as p:
      b = await p.chromium.launch(); pg = await b.new_page(viewport={'width':1400,'height':900}, accept_downloads=True)
      errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
      # depuis la 1.4.25, ✂️ est masqué par défaut dans la barre fixe : on l'affiche comme le ferait le réglage « Boutons de la barre »
      await pg.add_init_script("localStorage.setItem('pyramid-settings', JSON.stringify({ hide: [] }))")
      await pg.goto('http://127.0.0.1:8793/index.html?debug'); await pg.wait_for_timeout(800)
      await pg.set_input_files('#fOpen', DOC); await pg.wait_for_timeout(1500)
      n = await pg.evaluate("window.__pyr.S.pages.length")
      res &= ok(f'document de {n} pages ouvert', n >= 3, n)
      # lecture : menu ⋯ n'existe que sur téléphone → passer en modification pour la barre de pages
      await pg.click('#editBtn'); await pg.wait_for_timeout(800)
      res &= ok('bouton ✂️ Séparer visible dans la barre de pages', await pg.is_visible('#splitBtn'))
      # 1) une page par fichier → onglets
      await pg.click('#splitBtn'); await pg.wait_for_timeout(300)
      prev = await pg.inner_text('[data-prev]'); res &= ok('aperçu : une page par fichier', f'{n} fichiers' in prev, prev)
      await pg.check('input[name=dst][value=tabs]'); await pg.click('[data-ok]'); await pg.wait_for_timeout(2500)
      tabs = await pg.evaluate("(()=>{const P=window.__pyr; return P.TABS.map((t,i)=>i===P.TABS.length-1 ? P.S.pages.length : t.pages.length)})()")
      res &= ok('une page par fichier → un onglet par page', len(tabs) == n + 1 and all(x == 1 for x in tabs[1:]), tabs)
      names = await pg.evaluate("[...document.querySelectorAll('.tab')].map(t=>t.textContent.trim())")
      res &= ok('noms « … - page N »', any('page 2' in x for x in names), names)
      await pg.evaluate("window.__pyr.switchTab(0)"); await pg.wait_for_timeout(600)
      # 2) par parties → téléchargements
      await pg.click('#splitBtn'); await pg.wait_for_timeout(300)
      await pg.fill('[data-ranges]', f'1-2, 3-{n}'); await pg.wait_for_timeout(100)
      prev = await pg.inner_text('[data-prev]'); res &= ok('aperçu des parties', '2 fichiers' in prev, prev)
      got = []
      pg.on('download', lambda d: got.append(d))
      await pg.click('[data-ok]'); await pg.wait_for_timeout(4000)
      res &= ok('2 fichiers téléchargés', len(got) == 2, [d.suggested_filename for d in got])
      counts = []
      for d in got:
        f = '/tmp/' + d.suggested_filename; await d.save_as(f)
        counts.append(int([l for l in subprocess.run(['pdfinfo', f], capture_output=True, text=True).stdout.splitlines() if l.startswith('Pages')][0].split()[-1]))
      res &= ok('pages par fichier = 2 et reste', counts == [2, n - 2], counts)
      # 3) toutes les 2 pages : aperçu
      await pg.click('#splitBtn'); await pg.wait_for_timeout(300); await pg.click('input[value=every]')
      prev = await pg.inner_text('[data-prev]'); exp = (n + 1) // 2
      res &= ok('toutes les 2 pages → aperçu', f'{exp} fichier' in prev, prev)
      await pg.click('[data-x]'); await pg.wait_for_timeout(300)
      # 4) sélection de miniatures (Ctrl+clic) → bouton ✂️ de la barre de sélection → 1 fichier
      await pg.locator('.thumb').nth(0).click(modifiers=['Control']); await pg.wait_for_timeout(300)
      await pg.locator('.thumb').nth(2).click(modifiers=['Control']); await pg.wait_for_timeout(300)
      await pg.click('[data-a=split]'); await pg.wait_for_timeout(300)
      prev = await pg.inner_text('[data-prev]'); res &= ok('sélection → 1 fichier', '1 fichier' in prev, prev)
      await pg.check('input[name=dst][value=tabs]'); await pg.click('[data-ok]'); await pg.wait_for_timeout(2000)
      k = await pg.evaluate("window.__pyr.S.pages.length"); res &= ok('fichier de la sélection = 2 pages', k == 2, k)
      res &= ok('pas d’erreur', not errs, errs)
      await b.close()
  finally: srv.kill()
  print('RÉSULTAT', '✅' if res else '❌')
asyncio.run(main())
