// Electron : identité numérique chiffrée par le système (safeStorage) + signature valide avec e-mail
const { _electron: electron } = require('/home/claude/pyramid/windows/node_modules/playwright-core');
const path = require('path'), fs = require('fs'), { execFileSync } = require('child_process');
const W = '/home/claude/pyramid/windows';
(async () => {
  const app = await electron.launch({ executablePath: require(path.join(W, 'node_modules', 'electron')), args: ['--no-sandbox', '--password-store=basic', W], cwd: W,
    env: { ...process.env, PYR_DEBUG: '1', APPDATA: '/tmp/e23-appdata', XDG_CONFIG_HOME: '/tmp/e23-appdata' } });
  const win = await app.firstWindow(); await win.waitForSelector('#fOpen', { state: 'attached' });
  const errs = []; win.on('pageerror', e => errs.push(e.message));
  await win.setInputFiles('#fOpen', '/home/claude/pyramid/tests/docs/paie.pdf'); await win.waitForTimeout(2000);
  await win.evaluate(async () => { await window.__pyr.createId('Félix Test', 'felix@example.com', ''); });
  const raw = await win.evaluate(() => localStorage.getItem('pdfe-id'));
  const j = JSON.parse(raw);
  console.log(j.key.startsWith('os:') ? '✅' : '❌', 'clé chiffrée par le système (safeStorage)', j.key.slice(0, 3), raw.includes('PRIVATE KEY') ? '❌ clair' : '');
  const b64 = await win.evaluate(async () => { const P = window.__pyr; const by = await P.exportPdf([0], 's.pdf', { id: P.ID, reason: 'Test', loc: '', tsa: null }, { returnBytes: true });
    let s = ''; const u = new Uint8Array(by); for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768)); return btoa(s); });
  fs.writeFileSync('/tmp/e23.pdf', Buffer.from(b64, 'base64'));
  const out = execFileSync('pdfsig', ['/tmp/e23.pdf']).toString();
  console.log(/Signature is Valid/.test(out) ? '✅' : '❌', 'signature valide (pdfsig)', /felix@example.com|Félix/.test(out) ? '' : out.slice(0, 200));
  await app.close();
  // relance : la clé se relit après redémarrage
  const app2 = await electron.launch({ executablePath: require(path.join(W, 'node_modules', 'electron')), args: ['--no-sandbox', '--password-store=basic', W], cwd: W,
    env: { ...process.env, PYR_DEBUG: '1', APPDATA: '/tmp/e23-appdata', XDG_CONFIG_HOME: '/tmp/e23-appdata' } });
  const w2 = await app2.firstWindow(); await w2.waitForSelector('#fOpen', { state: 'attached' }); await w2.waitForTimeout(2500);
  const nm = await w2.evaluate(async () => { const id = await window.__pyr.idLoad(); return id && id.name; });
  console.log(nm === 'Félix Test' ? '✅' : '❌', 'identité relue après redémarrage', nm);
  const gone = await w2.evaluate(async () => await window.__pyr.forgetId());
  console.log(gone ? '✅' : '❌', 'effacement vérifié');
  console.log(errs.length ? '❌ erreurs ' + errs.slice(0, 2) : '✅ aucune erreur');
  await app2.close();
})().catch(e => { console.error('❌', e); process.exit(1); });
