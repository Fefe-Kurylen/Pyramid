// Impression réelle sous Windows (workflow print-windows.yml) : Pyramid imprime en silencieux sur l'imprimante donnée,
// avec les réglages donnés ; le pilote écrit le résultat dans un fichier (port fichier) qui est ensuite comparé.
// node tests/print-win.js <pdf> <imprimante> <fit|actual> <sortie attendue> <copie>
const { _electron: electron } = require('../windows/node_modules/playwright-core');
const fs = require('fs'), path = require('path');
const [DOC, PRN, FIT, OUT, COPY] = process.argv.slice(2);
(async () => {
  try { fs.unlinkSync(OUT); } catch {}
  const app = await electron.launch({ args: [path.join(__dirname, '..', 'windows')], cwd: path.join(__dirname, '..', 'windows') });
  const w = await app.firstWindow(); await w.waitForTimeout(2000);
  await w.evaluate(([f, p]) => localStorage.setItem('pyramid-print', JSON.stringify({ fit:f, paper:'A4', per:1, quality:300, color:'color', copies:1, collate:true, range:'all', printer:p })), [FIT, PRN]);
  await w.setInputFiles('#fOpen', DOC); await w.waitForTimeout(3000);
  await w.click('#rPrint'); await w.waitForSelector('[data-ok]'); await w.waitForTimeout(1500);
  console.log('imprimantes :', await w.evaluate(() => [...document.querySelectorAll('[data-printer] option')].map(o => o.value).join(' | ')));
  await w.selectOption('[data-printer]', PRN).catch(e => console.log('choix imprimante :', e.message));
  await w.click('[data-ok]');
  let t = '';
  for (let i = 0; i < 120; i++){ t = await w.evaluate(() => (document.querySelector('#jobs') || {}).innerText || ''); if (/envoyée|impossible|annulée/i.test(t)) break; await w.waitForTimeout(500); }
  console.log('travail :', t.replace(/\s+/g, ' '));
  for (let i = 0; i < 60 && !(fs.existsSync(OUT) && fs.statSync(OUT).size > 1000); i++) await new Promise(r => setTimeout(r, 1000));
  await new Promise(r => setTimeout(r, 4000));
  if (fs.existsSync(OUT)){ fs.copyFileSync(OUT, COPY); console.log('sortie :', COPY, fs.statSync(COPY).size, 'octets'); }
  else console.log('!! aucune sortie de l’imprimante');
  await app.close().catch(() => {}); process.exit(0);
})().catch(e => { console.error(e); process.exit(1); });
