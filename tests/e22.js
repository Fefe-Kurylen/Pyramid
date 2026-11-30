// Electron (file://) : vraie modification du texte à l'export (polices locales lues par XHR, fontkit, retrait de l'ancien texte)
const { _electron: electron } = require('/home/claude/pdfapp/node_modules/playwright-core');
const path = require('path'), fs = require('fs'), { execFileSync } = require('child_process');
const W = path.join(__dirname, '..', 'windows');
(async () => {
  const app = await electron.launch({ executablePath: require(path.join(W, 'node_modules', 'electron')), args: ['--no-sandbox', W], cwd: W,
    env: { ...process.env, PYR_DEBUG: '1', APPDATA: '/tmp/e22-appdata', XDG_CONFIG_HOME: '/tmp/e22-appdata' } });
  const win = await app.firstWindow(); await win.waitForSelector('#fOpen', { state: 'attached' });
  const errs = []; win.on('pageerror', e => errs.push(e.message));
  await win.setInputFiles('#fOpen', path.join(__dirname, 'docs', 'inv.pdf')); await win.waitForTimeout(1500);
  await win.click('#editBtn'); await win.waitForTimeout(1200);
  const L = await win.evaluate(async () => { const P = window.__pyr; const L = (await P.getLines(P.cur())).find(l => l.str.startsWith('Remise')); const s = P.S.scale, r = document.querySelector('#ov').getBoundingClientRect(); return [r.left + (L.x + 6) * s, r.top + (L.y - L.fs * 0.3) * s]; });
  await win.mouse.click(L[0], L[1]); await win.waitForTimeout(1300);
  await win.keyboard.press('Control+A'); await win.keyboard.type('Rénovation complète'); await win.keyboard.press('Enter'); await win.waitForTimeout(400);
  const b64 = await win.evaluate(async () => { const P = window.__pyr; const by = await P.exportPdf([0], 'x.pdf', null, { returnBytes: true, redact: true }); if (!by) return null;
    let s = ''; const u = new Uint8Array(by); for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768)); return btoa(s); });
  if (!b64){ console.log('❌ export'); process.exitCode = 1; await app.close(); return; }
  fs.writeFileSync('/tmp/e22.pdf', Buffer.from(b64, 'base64'));
  const txt = execFileSync('pdftotext', ['-raw', '/tmp/e22.pdf', '-']).toString(), fonts = execFileSync('pdffonts', ['/tmp/e22.pdf']).toString();
  const okNew = /Rénovation complète/.test(txt), okOld = !/Remise en état/.test(txt), imgs = execFileSync('pdfimages', ['-list', '/tmp/e22.pdf']).toString().trim().split('\n').length - 2;
  console.log(okNew ? '✅' : '❌', 'nouveau texte en vrai texte'); console.log(okOld ? '✅' : '❌', 'ancien texte retiré'); console.log(imgs === 0 ? '✅' : '❌', 'aucune image');
  console.log(errs.length ? '❌ erreurs ' + errs : '✅ aucune erreur'); console.log('polices :', fonts.split('\n').slice(2).map(l => l.split(' ')[0]).filter(Boolean).join(' | '));
  if (!(okNew && okOld && imgs === 0 && !errs.length)) process.exitCode = 1;
  await app.close().catch(() => {}); process.exit();
})();
