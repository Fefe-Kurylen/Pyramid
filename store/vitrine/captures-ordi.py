# Captures brutes de l'appli ordinateur (windows/app) pour les images du Microsoft Store — 1440×900 ×2
import os, subprocess, sys, time
from playwright.sync_api import sync_playwright
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, '..', '..')
APP = os.path.join(ROOT, 'windows', 'app'); DOCS = os.path.join(ROOT, 'tests', 'docs')
OUT = os.path.join(H, 'brut'); os.makedirs(OUT, exist_ok=True)
FACT = os.path.join(H, 'facture-demo.pdf')
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8793', '-d', APP], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
NATIVE = """window.native = { platform:'win32', save: async()=>true, saveMany: async()=>true, onOpenFile(){}, setTitleBar(){}, ready(){}, version: async()=>'1.4.19',
  print: async()=>true, printers: async()=>[{name:'HP OfficeJet Pro 9010', isDefault:true},{name:'Microsoft Print to PDF'}], tsa: async()=>{throw new Error('x')},
  html2pdf: async()=>null, ocr: async()=>[], scanStart: async()=>null, scanStop: async()=>{}, onScan(){}, scanners: async()=>[], scannerInfo: async()=>null,
  scannerAdd: async()=>null, scannerForget: async()=>{}, scannerScan: async()=>({ok:false}), scannerCancel: async()=>{}, onScanner(){} };"""
def page(p, theme='graphite', native=False):
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1440, 'height': 900}, device_scale_factor=2)
    pg.add_init_script("localStorage.setItem('pyramid-settings', JSON.stringify({theme:'%s', icons:'m'}))" % theme)
    if native: pg.add_init_script(NATIVE)
    pg.goto('http://127.0.0.1:8793/index.html?debug'); pg.wait_for_timeout(900); return b, pg
def line_xy(pg, start):
    return pg.evaluate("""async (st)=>{const P=window.__pyr; const Ls=await P.getLines(P.cur()); const L=Ls.find(l=>l.str.startsWith(st)); if(!L) return null;
      const s=P.S.scale,r=document.querySelector('#ov').getBoundingClientRect(); return [r.left+(L.x+Math.min(30,L.w/2))*s, r.top+(L.y-L.fs*0.3)*s]}""", start)
try:
  with sync_playwright() as p:
    # 1. lecture
    b, pg = page(p); pg.set_input_files('#fOpen', [FACT, os.path.join(DOCS, 'paie.pdf')]); pg.wait_for_timeout(2500)
    pg.evaluate("window.__pyr.switchTab && window.__pyr.switchTab(0)"); pg.wait_for_timeout(1500)
    pg.mouse.move(1300, 850); pg.wait_for_timeout(400); pg.screenshot(path=f'{OUT}/lecture.png')
    # 2. modifier le texte
    pg.click('#editBtn'); pg.wait_for_timeout(2500)
    pg.evaluate("window.__pyr.zoomTo(1.25)"); pg.wait_for_timeout(1200)
    pg.evaluate("document.querySelector('#pageWrap') && (document.querySelector('#pageWrap').scrollTop = 120)"); pg.wait_for_timeout(800)
    xy = line_xy(pg, 'Pose de parquet')
    pg.mouse.click(*xy); pg.wait_for_timeout(1500)
    pg.keyboard.press('Control+A'); pg.keyboard.type('Pose de parquet noyer massif — 32 m²'); pg.wait_for_timeout(600)
    xy2 = line_xy(pg, 'Total TTC')
    pg.mouse.move(1300, 850); pg.wait_for_timeout(300); pg.screenshot(path=f'{OUT}/modifier.png')
    b.close()
    # 3. signature tapée, posée sur la facture
    b, pg = page(p); pg.set_input_files('#fOpen', FACT); pg.wait_for_timeout(2500)
    pg.evaluate("document.querySelector('#rSign').click()"); pg.wait_for_timeout(900)
    pg.click('[data-tab=type]'); pg.fill('[data-name]', 'Claire Dumas'); pg.wait_for_timeout(300)
    pg.locator('[data-f]').nth(1).click(); pg.wait_for_timeout(300)
    pg.locator('.btn.primary').last.click(); pg.wait_for_timeout(800)
    pg.evaluate("(() => { const sp=[...document.querySelectorAll('#reader span')].find(e=>/Bon pour accord/.test(e.textContent)); sp && sp.scrollIntoView({block:'center'}); })()"); pg.wait_for_timeout(1200)
    r = pg.evaluate("(() => { const sp=[...document.querySelectorAll('#reader span')].find(e=>/Bon pour accord/.test(e.textContent)); const q=sp.getBoundingClientRect(); return [q.left, q.bottom]; })()")
    pg.mouse.move(r[0] + 90, r[1] + 32); pg.wait_for_timeout(300); pg.mouse.click(r[0] + 90, r[1] + 32); pg.wait_for_timeout(1200)
    pg.evaluate("document.querySelector('#reader').scrollTop -= 160"); pg.wait_for_timeout(900)
    pg.mouse.move(1430, 890); pg.wait_for_timeout(400); pg.screenshot(path=f'{OUT}/signature.png')
    b.close()
    # 4. impression
    b, pg = page(p, native=True); pg.set_input_files('#fOpen', FACT); pg.wait_for_timeout(2500)
    pg.evaluate("document.querySelector('#rPrint').click()"); pg.wait_for_timeout(2500); pg.screenshot(path=f'{OUT}/impression.png')
    b.close()
    # 5. séparer les pages
    b, pg = page(p); pg.set_input_files('#fOpen', os.path.join(DOCS, 'multi.pdf')); pg.wait_for_timeout(2500)
    pg.evaluate("window.openSplit ? 0 : 0"); pg.click('#editBtn'); pg.wait_for_timeout(1500)
    pg.evaluate("document.querySelector('#splitBtn').click()"); pg.wait_for_timeout(1800); pg.screenshot(path=f'{OUT}/separer.png')
    b.close()
    # 6. personnaliser (thème clair)
    b, pg = page(p, 'clair'); pg.set_input_files('#fOpen', FACT); pg.wait_for_timeout(2500)
    pg.evaluate("document.querySelector('#setBtn').click()"); pg.wait_for_timeout(1200); pg.screenshot(path=f'{OUT}/personnaliser.png')
    b.close()
    # 7. accueil
    b, pg = page(p); pg.wait_for_timeout(800); pg.screenshot(path=f'{OUT}/accueil.png'); b.close()
finally: srv.kill()
