# Captures brutes de l'appli téléphone (mobile/www, WebKit + faux Capacitor) : iPhone 6,9" 1320×2868 et iPad 13" 2064×2752
import os, subprocess, sys, time, traceback
from playwright.sync_api import sync_playwright
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(H, '..', '..')
WWW = os.path.join(ROOT, 'mobile', 'www'); DOCS = os.path.join(ROOT, 'tests', 'docs'); FACT = os.path.join(H, 'facture-demo.pdf')
OUT = os.path.join(H, 'brut'); os.makedirs(OUT, exist_ok=True)
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8794', '-d', WWW], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
MOCK = """
window.Capacitor = { isNativePlatform: () => true, getPlatform: () => 'ios', Plugins: {
  Filesystem: { writeFile: async o => ({ uri: 'file:///cache/' + o.path }) }, Share: { share: async () => {} },
  App: { addListener: () => ({ remove(){} }), getLaunchUrl: async () => null, getInfo: async () => ({ version: '1.4.4' }) },
  PyramidNative: { addListener: () => ({ remove(){} }), printPdf: async () => {}, tsa: async () => { throw new Error('x'); }, readUri: async () => ({}),
    scanBrowse: async () => ({ list: [] }), httpReq: async () => ({ status: 0 }),
    subStatus: async () => ({ active: true, trial: true, loaded: true, price: '0,99 €', expires: Date.now() + 12*864e5 }), subBuy: async () => ({}), subRestore: async () => ({}), subManage: async () => ({}) } } };
localStorage.setItem('pyramid-settings', JSON.stringify(%s));
"""
DEV = {'iphone': dict(viewport={'width': 440, 'height': 956}, device_scale_factor=3, is_mobile=True, has_touch=True,
          user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148'),
       'ipad': dict(viewport={'width': 1032, 'height': 1376}, device_scale_factor=2, is_mobile=True, has_touch=True,
          user_agent='Mozilla/5.0 (iPad; CPU OS 26_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148')}
def sess(p, dev, settings='{}'):
    br = p.webkit.launch(); pg = br.new_context(**DEV[dev]).new_page(); pg.add_init_script(MOCK % settings)
    pg.goto('http://127.0.0.1:8794/index.html?debug'); pg.wait_for_timeout(1500); return br, pg
js = lambda pg, sel: pg.evaluate(f"(() => {{ const e = document.querySelector('{sel}'); e && e.click(); return !!e; }})()")
def line_xy(pg, start):
    return pg.evaluate("""async (st)=>{const P=window.__pyr; const Ls=await P.getLines(P.cur()); const L=Ls.find(l=>l.str.startsWith(st)); if(!L) return null;
      const s=P.S.scale,r=document.querySelector('#ov').getBoundingClientRect(); return [r.left+(L.x+Math.min(30,L.w/2))*s, r.top+(L.y-L.fs*0.3)*s]}""", start)
def shot(pg, dev, nom): pg.wait_for_timeout(700); pg.screenshot(path=f'{OUT}/{dev}-{nom}.png')
def run(name, f):
    try: f()
    except Exception: print('ÉCHEC', name); traceback.print_exc(limit=1)
with sync_playwright() as p:
    for dev in DEV:
        def lecture():
            br, pg = sess(p, dev); pg.set_input_files('#fOpen', FACT); pg.wait_for_timeout(3000); shot(pg, dev, 'lecture'); br.close()
        def modifier():
            br, pg = sess(p, dev); pg.set_input_files('#fOpen', FACT); pg.wait_for_timeout(3000)
            js(pg, '#editBtn'); pg.wait_for_timeout(3500)
            xy = line_xy(pg, 'Pose de parquet'); pg.mouse.click(*xy); pg.wait_for_timeout(1500)
            pg.keyboard.press('Meta+A'); pg.keyboard.press('Control+A'); pg.keyboard.type('Pose de parquet noyer massif — 32 m²'); pg.wait_for_timeout(700)
            shot(pg, dev, 'modifier'); br.close()
        def signature():
            br, pg = sess(p, dev); pg.set_input_files('#fOpen', FACT); pg.wait_for_timeout(3000)
            js(pg, '#rSign'); pg.wait_for_timeout(900)
            pg.click('[data-tab=type]'); pg.fill('[data-name]', 'Claire Dumas'); pg.locator('[data-f]').nth(1).click(); pg.wait_for_timeout(300)
            pg.locator('.btn.primary').last.click(); pg.wait_for_timeout(900)
            pg.evaluate("(() => { const sp=[...document.querySelectorAll('#reader span')].find(e=>/Bon pour accord/.test(e.textContent)); sp && sp.scrollIntoView({block:'center'}); })()"); pg.wait_for_timeout(1200)
            r = pg.evaluate("(() => { const sp=[...document.querySelectorAll('#reader span')].find(e=>/Bon pour accord/.test(e.textContent)); const q=sp.getBoundingClientRect(); return [q.left, q.bottom]; })()")
            pg.mouse.move(r[0] + 40, r[1] + 16); pg.mouse.click(r[0] + 40, r[1] + 16); pg.wait_for_timeout(1300)
            pg.evaluate("document.querySelector('#reader').scrollTop -= %d" % (260 if dev == 'iphone' else 380)); pg.wait_for_timeout(900)
            shot(pg, dev, 'signature'); br.close()
        def accueil():
            br, pg = sess(p, dev); shot(pg, dev, 'accueil'); br.close()
        def separer():
            br, pg = sess(p, dev); pg.set_input_files('#fOpen', os.path.join(DOCS, 'multi.pdf')); pg.wait_for_timeout(3000)
            js(pg, '#rMore'); pg.wait_for_timeout(700)
            pg.evaluate("(() => { const b=[...document.querySelectorAll('.menu button')].find(e=>/Séparer/.test(e.textContent)); b && b.click(); })()"); pg.wait_for_timeout(1500)
            shot(pg, dev, 'separer'); br.close()
        def clair():
            br, pg = sess(p, dev, '{"theme":"clair"}'); pg.set_input_files('#fOpen', os.path.join(DOCS, 'paie.pdf')); pg.wait_for_timeout(3500); shot(pg, dev, 'clair'); br.close()
        for n, f in [('lecture', lecture), ('modifier', modifier), ('signature', signature), ('accueil', accueil), ('separer', separer), ('clair', clair)]: run(dev + ' ' + n, f)
srv.terminate()
