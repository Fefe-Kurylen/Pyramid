'use strict';
const { app, BrowserWindow, ipcMain, dialog, nativeTheme, Menu, shell, net, safeStorage } = require('electron');
const os = require('os');
const path = require('path');
const fs = require('fs');

// Garde les réglages de l’ancienne version « Pyramid »
app.setPath('userData', path.join(app.getPath('appData'), 'Pyramid'));
const isMac = process.platform === 'darwin';
if (isMac){
  // Menu Mac standard (Pyramid PDF, Édition pour Cmd+C/V/Z, Fenêtre) : indispensable aux raccourcis clavier
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    { role: 'appMenu', label: 'Pyramid PDF' },
    { role: 'fileMenu', label: 'Fichier' },
    { role: 'editMenu', label: 'Édition' },
    { role: 'viewMenu', label: 'Affichage' },
    { role: 'windowMenu', label: 'Fenêtre' }
  ]));
} else Menu.setApplicationMenu(null);
nativeTheme.themeSource = 'dark';

let win = null, ready = false, lastDir = null;
const pending = [];
const fileArgs = argv => argv.slice(1).filter(a => /\.(pdf|png|jpe?g|webp|gif|bmp|tiff?|svg|docx|xlsx?|ods|txt|md|csv|html?)$/i.test(a) && fs.existsSync(a));

function sendFiles(files){
  if (!win || !ready){ pending.push(...files); return; }
  for (const f of files){
    try {
      lastDir = path.dirname(f);
      win.webContents.send('open-file', { name: path.basename(f), data: fs.readFileSync(f) });
    } catch (e) { dialog.showErrorBox('Pyramid PDF', `Impossible d’ouvrir ${path.basename(f)}`); }
  }
}

function createWindow(){
  win = new BrowserWindow({
    width: 1400, height: 900, minWidth: 820, minHeight: 560,
    backgroundColor: '#1e2026', title: 'Pyramid PDF', show: true,
    icon: path.join(__dirname, 'app', 'icon.png'),
    titleBarStyle: isMac ? 'hiddenInset' : 'hidden',
    ...(isMac ? { trafficLightPosition: { x: 16, y: 19 } } : { titleBarOverlay: { color: '#262930', symbolColor: '#e8eaf0', height: 52 } }),
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, sandbox: true, spellcheck: false, v8CacheOptions: 'bypassHeatCheck', backgroundThrottling: false }
  });
  win.loadFile(path.join(__dirname, 'app', 'index.html'), process.env.PYR_DEBUG ? { query: { debug: '1' } } : undefined);
  win.webContents.on('will-prevent-unload', e => {
    const c = dialog.showMessageBoxSync(win, {
      type: 'warning', title: 'Pyramid PDF', buttons: ['Quitter sans exporter', 'Annuler'], defaultId: 1, cancelId: 1,
      message: 'Certaines modifications n’ont pas été exportées.', detail: 'Si tu quittes maintenant, elles seront perdues.'
    });
    if (c === 0) e.preventDefault();
  });
  win.webContents.setWindowOpenHandler(({ url }) => { if (/^https?:/i.test(url)) shell.openExternal(url); return { action: 'deny' }; });
  const home = require('url').pathToFileURL(path.join(__dirname, 'app', 'index.html')).href;
  win.webContents.on('will-navigate', (e, url) => { if (url.split('#')[0] !== home) e.preventDefault(); });
  win.on('closed', () => { win = null; ready = false; });
}

const fromApp = e => { try { return !!win && e.sender === win.webContents && String(e.senderFrame && e.senderFrame.url || '').startsWith('file:'); } catch { return false; } };
ipcMain.handle('save', async (e, { name, data }) => {
  if (!fromApp(e)) return null;
  name = String(name || 'document.pdf').replace(/[\\/:*?"<>|]/g, '_');
  const r = await dialog.showSaveDialog(win, {
    title: 'Exporter le PDF',
    defaultPath: path.join(lastDir || app.getPath('documents'), name),
    filters: [{ name: 'Document PDF', extensions: ['pdf'] }]
  });
  if (r.canceled || !r.filePath) return null;
  await fs.promises.writeFile(r.filePath, Buffer.from(data));
  lastDir = path.dirname(r.filePath);
  return r.filePath;
});
// Séparer les pages : plusieurs PDF enregistrés d'un coup dans un dossier choisi (sans écraser un fichier existant)
/* PYR-017 : la clé privée de l'identité numérique est chiffrée par le système (Windows DPAPI, trousseau macOS) */
ipcMain.handle('secret-enc', (e, text) => {
  if (!fromApp(e) || typeof text !== 'string') return null;
  try { return safeStorage.isEncryptionAvailable() ? safeStorage.encryptString(text).toString('base64') : null; } catch { return null; }
});
ipcMain.handle('secret-dec', (e, b64) => {
  if (!fromApp(e) || typeof b64 !== 'string') return null;
  try { return safeStorage.decryptString(Buffer.from(b64, 'base64')); } catch { return null; }
});
ipcMain.handle('save-many', async (e, files) => {
  if (!fromApp(e) || !Array.isArray(files) || !files.length) return null;
  const r = await dialog.showOpenDialog(win, { title: 'Enregistrer les pages séparées dans…', defaultPath: lastDir || app.getPath('documents'), properties: ['openDirectory', 'createDirectory'], buttonLabel: 'Enregistrer ici' });
  if (r.canceled || !r.filePaths || !r.filePaths[0]) return null;
  const dir = r.filePaths[0];
  /* PYR-018 : tous les fichiers sont écrits (plus de limite silencieuse) ; le compte exact revient à l'interface */
  let written = 0, failed = 0;
  for (const f of files){
    try {
      const base = String(f.name || 'document.pdf').replace(/[\\/:*?"<>|]/g, '_').replace(/^\.+/, '') || 'document.pdf';
      let out = path.join(dir, base), k = 2;
      while (fs.existsSync(out)) out = path.join(dir, base.replace(/(\.pdf)?$/i, ` (${k++})$1`));
      await fs.promises.writeFile(out, Buffer.from(f.data)); written++;
    } catch { failed++; }
  }
  lastDir = dir;
  return { dir, written, failed };
});
ipcMain.on('titlebar', (e, o) => {
  if (!win || !fromApp(e) || !o) return;
  try {
    const light = /^#?([0-9a-f]{6})$/i.test(o.color) && parseInt(o.color.replace('#','').slice(0,2), 16) > 200;
    nativeTheme.themeSource = light ? 'light' : 'dark';
    if (!isMac && win.setTitleBarOverlay) win.setTitleBarOverlay({ color: o.color, symbolColor: o.symbolColor, height: Math.max(28, Math.min(80, o.height|0)) });
  } catch {}
});
const tmpHtml = html => { const f = path.join(os.tmpdir(), `pyramid-${process.pid}-${Date.now()}-${Math.random().toString(36).slice(2)}.html`); fs.writeFileSync(f, html, 'utf8'); return f; };
ipcMain.handle('html2pdf', async (e, html) => {
  if (!fromApp(e)) return null;
  const f = tmpHtml(String(html || ''));
  const w = new BrowserWindow({ show: false, webPreferences: { javascript: false, sandbox: true } });
  try {
    await w.loadFile(f);
    const pdf = await w.webContents.printToPDF({ pageSize: 'A4', printBackground: true, margins: { top: 0.6, bottom: 0.6, left: 0.6, right: 0.6 } });
    return new Uint8Array(pdf);
  } finally { w.destroy(); fs.promises.unlink(f).catch(() => {}); }
});
ipcMain.handle('printers', async e => {
  if (!fromApp(e)) return [];
  try { return (await win.webContents.getPrintersAsync()).map(p => ({ name: p.name, displayName: p.displayName || p.name, isDefault: !!p.isDefault })); } catch { return []; }
});
const PAPER_MM = { A4: [210, 297], A3: [297, 420], A5: [148, 210], Letter: [215.9, 279.4], Legal: [215.9, 355.6] };
/* Mise en page calculée par la fenêtre (printLayout, comme Acrobat) : feuilles de W × H mm, chaque page placée en mm
   (centre cx/cy, taille w/h, rotation 90°, zone de découpe clip). Même calcul pour l'aperçu et l'impression. */
function layoutHtml(sheets, o){
  const num = v => (Number.isFinite(+v) ? +v : 0).toFixed(2);
  const paper = PAPER_MM[o.paper] ? o.paper : 'A4', land = !!o.landscape;
  const W = Math.max(50, Math.min(500, +o.W || 210)), H = Math.max(50, Math.min(500, +o.H || 297));
  let body = '';
  for (const sh of sheets){
    if (!Array.isArray(sh)) continue;
    body += '<div class="s">' + sh.filter(p => p && /^data:image\/(jpeg|png);base64,/.test(p.src)).map(p => {
      const [x0, y0, cw, ch] = Array.isArray(p.clip) ? p.clip : [0, 0, W, H];
      return `<div class="c" style="left:${num(x0)}mm;top:${num(y0)}mm;width:${num(cw)}mm;height:${num(ch)}mm">` +
        `<img src="${p.src}" style="left:${num(p.cx - x0)}mm;top:${num(p.cy - y0)}mm;width:${num(p.w)}mm;height:${num(p.h)}mm;transform:translate(-50%,-50%)${p.rot ? ' rotate(90deg)' : ''}${o.border ? ';outline:0.25mm solid #000' : ''}"></div>`;
    }).join('') + '</div>';
  }
  return `<!DOCTYPE html><html><head><meta charset="utf-8"><style>@page{size:${paper} ${land ? 'landscape' : 'portrait'};margin:0}
html,body{margin:0;padding:0;background:#fff}
.s{position:relative;width:${num(W)}mm;height:${num(H - 0.6)}mm;overflow:hidden;page-break-after:always;break-after:page}
.s:last-child{page-break-after:auto;break-after:auto}
.c{position:absolute;overflow:hidden}
.c img{position:absolute;display:block;object-fit:fill${o.color === false ? ';filter:grayscale(1)' : ''}}</style></head><body>${body}</body></html>`;
}
ipcMain.handle('print', async (e, pages, o) => {
  if (!fromApp(e) || !Array.isArray(pages)) return { ok: false };
  o = o || {};
  if (o.layout){
    if (!pages.some(sh => Array.isArray(sh) && sh.length)) return { ok: false, err: 'aucune page' };
    const paper = PAPER_MM[o.paper] ? o.paper : 'A4', land = !!o.landscape;
    const f = tmpHtml(layoutHtml(pages, o));
    const w = new BrowserWindow({ show: false, webPreferences: { javascript: false, sandbox: true } });
    try {
      await w.loadFile(f);
      const opts = {
        silent: !o.dialog, printBackground: true, color: o.color !== false, landscape: land, pageSize: paper,
        margins: { marginType: 'none' }, copies: Math.max(1, Math.min(99, o.copies | 0 || 1)), collate: o.collate !== false,
        duplexMode: ['simplex', 'shortEdge', 'longEdge'].includes(o.duplexMode) ? o.duplexMode : 'simplex',
        scaleFactor: 100
      };
      if (o.deviceName) opts.deviceName = String(o.deviceName);
      return await new Promise(res => w.webContents.print(opts, (success, err) => res({ ok: !!success, err: success ? '' : String(err || '') })));
    } finally { w.destroy(); fs.promises.unlink(f).catch(() => {}); }
  }
  const paper = PAPER_MM[o.paper] ? o.paper : 'A4', land = !!o.landscape;
  const [pw, ph] = PAPER_MM[paper], W = land ? ph : pw, H = land ? pw : ph;
  const per = [1, 2, 4].includes(o.per) ? o.per : 1, actual = o.fit === 'actual' && per === 1;
  const cols = per === 4 ? 2 : (per === 2 ? (land ? 2 : 1) : 1), rows = per / cols;
  // 1 page par feuille : taille exacte (taille réelle) ou ajustée à la zone imprimable
  /* Tout en millimètres (jamais vw/vh : sous Windows l'impression les calcule parfois en points de l'imprimante → page énorme dont on ne voit qu'un coin).
     Ajuster : marge de sécurité de 5 mm (zone que toutes les imprimantes savent imprimer) ; Taille réelle : feuille entière. */
  const pad = actual ? 0 : 5, gap = per === 1 ? 0 : 4;
  const ok = pages.filter(p => p && /^data:image\/(jpeg|png);base64,/.test(p.src));
  if (!ok.length) return { ok: false, err: 'aucune page' };
  let body = '';
  for (let i = 0; i < ok.length; i += per){
    body += '<div class="s">' + ok.slice(i, i + per).map(p => {
      const st = actual ? ` class="a" style="width:${(+p.w * 25.4 / 72).toFixed(2)}mm;height:${(+p.h * 25.4 / 72).toFixed(2)}mm"` : '';
      return `<div class="c"><img src="${p.src}"${st}></div>`;
    }).join('') + '</div>';
  }
  const html = `<!DOCTYPE html><html><head><meta charset="utf-8"><style>@page{size:${paper} ${land ? 'landscape' : 'portrait'};margin:0}
html,body{margin:0;padding:0;background:#fff}
.s{width:${W}mm;height:${(H - 0.6).toFixed(2)}mm;box-sizing:border-box;padding:${pad}mm;display:grid;gap:${gap}mm;grid-template-columns:repeat(${cols},minmax(0,1fr));grid-template-rows:repeat(${rows},minmax(0,1fr));overflow:hidden;page-break-after:always;break-after:page}
.s:last-child{page-break-after:auto;break-after:auto}
.c{position:relative;min-width:0;min-height:0;overflow:hidden}
.c img{position:absolute;inset:0;display:block;width:100%;height:100%;object-fit:contain${o.color === false ? ';filter:grayscale(1)' : ''}}
.c img.a{inset:auto;left:50%;top:50%;transform:translate(-50%,-50%);object-fit:fill}</style></head><body>${body}</body></html>`;
  const f = tmpHtml(html);
  const w = new BrowserWindow({ show: false, webPreferences: { javascript: false, sandbox: true } });
  try {
    await w.loadFile(f);
    const opts = {
      silent: true, printBackground: true, color: o.color !== false, landscape: land, pageSize: paper,
      margins: { marginType: 'none' }, copies: Math.max(1, Math.min(99, o.copies | 0 || 1)), collate: o.collate !== false,
      duplexMode: ['simplex', 'shortEdge', 'longEdge'].includes(o.duplexMode) ? o.duplexMode : 'simplex',
      scaleFactor: 100
    };
    if (o.deviceName) opts.deviceName = String(o.deviceName);
    return await new Promise(res => w.webContents.print(opts, (success, err) => res({ ok: !!success, err: success ? '' : String(err || '') })));
  } finally { w.destroy(); fs.promises.unlink(f).catch(() => {}); }
});
const TSA_OK = ['http://timestamp.digicert.com', 'http://timestamp.sectigo.com', 'https://freetsa.org/tsr'];
ipcMain.handle('tsa', async (e, url, body) => {
  if (!fromApp(e) || !TSA_OK.includes(url)) throw new Error('Autorité non autorisée');
  const r = await net.fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/timestamp-query' }, body: Buffer.from(body) });
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return new Uint8Array(await r.arrayBuffer());
});
ipcMain.handle('app-version', e => fromApp(e) ? app.getVersion() : '');

/* ---------- Scanner avec le téléphone ----------
   Petit serveur sur le réseau local (même Wi-Fi) : le téléphone ouvre la page du QR code (scan.html), photographie
   les pages, les redresse, puis les envoie ; elles arrivent ici et s'ouvrent en un PDF dans un nouvel onglet.
   Adresse protégée par un code secret aléatoire ; arrêt automatique après 30 min sans activité. */
const SCAN = { server: null, token: '', port: 0, url: '', urls: [], idle: null, phones: 0 };
function lanAddresses(){
  const out = [];
  for (const [name, list] of Object.entries(os.networkInterfaces())) for (const a of list || []) {
    if (a.family !== 'IPv4' && a.family !== 4) continue;
    if (a.internal || a.address.startsWith('169.254.')) continue;
    const virt = /vmware|virtualbox|vethernet|hyper-v|docker|wsl|loopback|tailscale|zerotier|vpn/i.test(name);
    const priv = /^(192\.168\.|10\.|172\.(1[6-9]|2\d|3[01])\.)/.test(a.address);
    out.push({ ip: a.address, score: (priv ? 2 : 0) + (virt ? -3 : 0) + (/^192\.168\./.test(a.address) ? 1 : 0) + (/wi-?fi|wlan|sans fil/i.test(name) ? 1 : 0) });
  }
  return out.sort((a, b) => b.score - a.score).map(a => a.ip);
}
const scanSend = (ch, d) => { try { if (win) win.webContents.send(ch, d); } catch {} };
function scanTouch(){ clearTimeout(SCAN.idle); SCAN.idle = setTimeout(scanStop, 30 * 60 * 1000); }
function scanStop(){
  clearTimeout(SCAN.idle);
  if (SCAN.server) { try { SCAN.server.close(); SCAN.server.closeAllConnections && SCAN.server.closeAllConnections(); } catch {} }
  SCAN.server = null; SCAN.token = ''; SCAN.url = '';
  scanSend('scan-event', { type: 'stopped' });
}
function scanStart(){
  if (SCAN.server) { scanTouch(); return Promise.resolve(); }
  const http = require('http'), crypto = require('crypto');
  SCAN.token = crypto.randomBytes(12).toString('hex');
  const page = fs.readFileSync(path.join(__dirname, 'scan.html'));
  const batches = new Map();
  const server = http.createServer((req, res) => {
    const base = '/s/' + SCAN.token;
    const u = (req.url || '').split('?')[0];
    const send = (code, body, type = 'application/json') => { res.writeHead(code, { 'Content-Type': type, 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff' }); res.end(body); };
    if (!SCAN.token || (u !== base && !u.startsWith(base + '/'))) return send(404, 'Introuvable', 'text/plain; charset=utf-8');
    scanTouch();
    if (req.method === 'GET' && (u === base || u === base + '/')) return send(200, page, 'text/html; charset=utf-8');
    if (req.method === 'POST' && u === base + '/hello') {
      SCAN.phones++; scanSend('scan-event', { type: 'phone' });
      return send(200, JSON.stringify({ name: os.hostname() }));
    }
    if (req.method === 'POST' && u === base + '/page') {
      const batch = String(req.headers['x-batch'] || '').slice(0, 40), idx = parseInt(req.headers['x-index']), total = parseInt(req.headers['x-total']);
      if (!batch || !(idx >= 0) || !(total > 0) || total > 300 || idx >= total) return send(400, '{"ok":false}');
      const chunks = []; let size = 0, tooBig = false;
      req.on('data', c => { size += c.length; if (size > 30 * 1024 * 1024) { tooBig = true; req.destroy(); } else chunks.push(c); });
      req.on('end', () => {
        if (tooBig) return;
        const buf = Buffer.concat(chunks);
        if (buf.length < 4 || buf[0] !== 0xFF || buf[1] !== 0xD8) return send(415, '{"ok":false}');   // JPEG uniquement
        let b = batches.get(batch); if (!b) { b = { pages: [], total, at: Date.now() }; batches.set(batch, b); }
        b.pages[idx] = buf;
        const got = b.pages.filter(Boolean).length;
        scanSend('scan-event', { type: 'progress', got, total });
        if (got === total) { batches.delete(batch); scanSend('scan-pages', { pages: b.pages.map(x => new Uint8Array(x)) }); }
        send(200, '{"ok":true}');
      });
      return;
    }
    send(404, 'Introuvable', 'text/plain; charset=utf-8');
  });
  return new Promise((resolve, reject) => {
    server.on('error', reject);
    server.listen(0, '0.0.0.0', () => {
      SCAN.server = server; SCAN.port = server.address().port;
      SCAN.urls = lanAddresses().map(ip => `http://${ip}:${SCAN.port}/s/${SCAN.token}`);
      SCAN.url = SCAN.urls[0] || ''; scanTouch(); resolve();
    });
  });
}
ipcMain.handle('scan-start', async e => {
  if (!fromApp(e)) return null;
  try { await scanStart(); } catch (err) { return { ok: false, error: String(err && err.message || err) }; }
  if (!SCAN.url) { scanStop(); return { ok: false, error: 'Aucun réseau Wi-Fi ou local trouvé sur cet ordinateur.' }; }
  let qr = '';
  try { qr = await require('qrcode').toDataURL(SCAN.url, { margin: 1, width: 520, errorCorrectionLevel: 'M', color: { dark: '#111111', light: '#ffffff' } }); } catch {}
  return { ok: true, url: SCAN.url, urls: SCAN.urls, qr };
});
ipcMain.handle('scan-stop', e => { if (fromApp(e)) scanStop(); return true; });
app.on('before-quit', () => { if (SCAN.server) scanStop(); });

/* ---------- Numériser depuis une imprimante / un scanner (scanner.js) ---------- */
let scannerMod = null;
const scanner = () => { if (!scannerMod) { scannerMod = require('./scanner.js'); scannerMod.initManual(app.getPath('userData')); } return scannerMod; };
const scErr = err => ({ ok: false, error: String(err && err.message || err) });
ipcMain.handle('scanners', async e => { if (!fromApp(e)) return []; try { return await scanner().list(); } catch { return []; } });
ipcMain.handle('scanner-info', async (e, id) => { if (!fromApp(e)) return null; try { return { ok: true, ...(await scanner().info(String(id))) }; } catch (err) { return scErr(err); } });
ipcMain.handle('scanner-add', async (e, addr) => {
  if (!fromApp(e)) return null;
  try { const d = await scanner().probe(String(addr || '').slice(0, 200)); return { ok: true, id: d.id, kind: d.kind, name: d.name, host: d.host, manual: true }; } catch (err) { return scErr(err); }
});
ipcMain.handle('scanner-forget', (e, addr) => { if (fromApp(e)) scanner().forget(String(addr)); return true; });
ipcMain.handle('scanner-scan', async (e, id, o) => {
  if (!fromApp(e)) return null;
  try {
    const pages = await scanner().scan(String(id), o || {}, n => scanSend('scanner-event', { type: 'page', n }));
    return { ok: true, pages };
  } catch (err) { return scErr(err); }
});
ipcMain.handle('scanner-cancel', e => fromApp(e) ? scanner().cancel() : false);

/* ---------- Reconnaissance du texte des pages scannées (OCR, hors ligne) ----------
   Tesseract (modèle français inclus dans ocr/) tourne dans un fil séparé du processus principal ;
   la fenêtre envoie l'image de la page rendue en haute définition et reçoit les lignes avec leurs positions. */
let ocrWorker = null, ocrQueue = Promise.resolve();
const unpacked = p => p.replace(/app\.asar([\\/])/, 'app.asar.unpacked$1');
async function getOcr(){
  if (ocrWorker) return ocrWorker;
  const T = require('tesseract.js');
  const wp = unpacked(path.join(path.dirname(require.resolve('tesseract.js')), 'worker-script', 'node', 'index.js'));
  ocrWorker = await T.createWorker('fra', T.OEM.LSTM_ONLY, {
    langPath: unpacked(path.join(__dirname, 'ocr')), cachePath: path.join(app.getPath('userData'), 'ocr-cache'),
    gzip: true, workerPath: wp, logger: () => {}, errorHandler: () => {}
  });
  await ocrWorker.setParameters({ preserve_interword_spaces: '1', user_defined_dpi: '300' });
  return ocrWorker;
}
ipcMain.handle('ocr', (e, img) => {
  if (!fromApp(e)) return null;
  const job = ocrQueue.then(async () => {
    const w = await getOcr();
    const { data } = await w.recognize(Buffer.from(img), {}, { blocks: true, text: false });
    const lines = [];
    for (const b of data.blocks || []) for (const par of b.paragraphs || []) for (const l of par.lines || []) {
      const words = (l.words || []).filter(wd => wd.text && wd.text.trim()).map(wd => ({ t: wd.text, c: wd.confidence, b: wd.bbox, bold: !!wd.is_bold }));
      if (words.length) lines.push({ conf: l.confidence, bbox: l.bbox, base: l.baseline, words });
    }
    return { lines };
  });
  ocrQueue = job.catch(() => {});
  return job.catch(err => ({ error: String(err && err.message || err) }));
});
app.on('before-quit', () => { if (ocrWorker) { ocrWorker.terminate().catch(() => {}); ocrWorker = null; } });

// Mises à jour : uniquement par les Stores (Microsoft Store, App Store, Google Play) — plus de téléchargement GitHub
ipcMain.on('ready', e => {
  if (!fromApp(e)) return; ready = true; const f = pending.splice(0); sendFiles(f); });

// Mac : fichiers ouverts depuis le Finder (double-clic, glisser sur l’icône)
app.on('open-file', (e, f) => { e.preventDefault(); if (fs.existsSync(f)) sendFiles([f]); });
if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('second-instance', (e, argv, cwd) => {
    if (!win) return;
    if (win.isMinimized()) win.restore();
    win.focus();
    sendFiles(fileArgs(argv.map((a, i) => i === 0 ? a : path.resolve(cwd || process.cwd(), a))));
  });
  app.whenReady().then(() => { createWindow(); sendFiles(fileArgs(process.argv)); });
  app.on('window-all-closed', () => app.quit());
  app.on('activate', () => { if (!win) createWindow(); });
}
