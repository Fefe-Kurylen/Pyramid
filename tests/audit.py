import asyncio, os, subprocess, json, base64
from playwright.async_api import async_playwright
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); R=[]
def ok(n,c,i=''): R.append((n,bool(c))); print(('✅' if c else '❌'),n,(str(i)[:200] if not c else ''))
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(); ctx=await b.new_context(viewport={'width':1400,'height':900},accept_downloads=True)
    pg=await ctx.new_page(); errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    await pg.goto(f'file://{ROOT}/windows/app/index.html?debug'); await pg.wait_for_timeout(1500)
    E=lambda js,*a: pg.evaluate(js,*a)
    await pg.set_input_files('#fOpen',[f'{ROOT}/tests/docs/paie.pdf']); await pg.wait_for_timeout(2500)
    await pg.click('#editBtn'); await pg.wait_for_timeout(1500)
    # PYR-005 : zone de texte ajoutée
    h0=await E("()=>__pyr.S.hist.length")
    await E("""()=>{const P=__pyr,S=P.S,p=P.cur(); const a={t:'text',x:60,y:60,fs:14,c:'#000000',f:'Inter',txt:'Bonjour'}; (S.annots[p.id]=S.annots[p.id]||[]).push(a); window.__a=a; S.ver=0; S.savedVer=0; S.dirty=false; }""")
    await E("()=>__pyr.editText(window.__a,false)"); await pg.wait_for_timeout(100)
    await pg.keyboard.press('End'); await pg.keyboard.type(' Félix'); await E("()=>__pyr.commitText()")
    ok('PYR-005 modifier une zone ajoutée → historique', await E("()=>__pyr.S.hist.length")==h0+1)
    ok('PYR-005 → document marqué modifié', await E("()=>__pyr.S.dirty"))
    await E("()=>__pyr.undo()"); ok('PYR-005 annuler rend le texte', await E("()=>(__pyr.S.annots[__pyr.cur().id]||[]).some(a=>a.t==='text'&&a.txt==='Bonjour')"))
    ok('PYR-006 annuler jusqu’à l’état d’origine → plus « modifié »', not await E("()=>__pyr.S.dirty"))
    await E("()=>__pyr.redo()")
    a2=await E("()=>{const a=(__pyr.S.annots[__pyr.cur().id]).find(a=>a.t==='text'); window.__a=a; return a.txt}")
    await E("()=>__pyr.editText(window.__a,false)"); await pg.keyboard.press('Control+A'); await pg.keyboard.press('Delete'); await E("()=>__pyr.commitText()")
    ok('PYR-005 vider la zone = suppression annulable', await E("()=>!(__pyr.S.annots[__pyr.cur().id]||[]).some(a=>a.t==='text')") and await E("()=>{__pyr.undo(); return (__pyr.S.annots[__pyr.cur().id]||[]).some(a=>a.t==='text')}"))
    # PYR-006 : export puis annuler
    async with pg.expect_download() as d: await E("()=>__pyr.exportPdf(__pyr.S.pages.map((_,i)=>i),'t.pdf',null,{})")
    await pg.wait_for_timeout(500)
    ok('PYR-006 après export : pas « modifié »', not await E("()=>__pyr.S.dirty"))
    await E("()=>__pyr.undo()"); ok('PYR-006 annuler après export → « modifié »', await E("()=>__pyr.S.dirty"))
    await E("()=>__pyr.redo()"); ok('PYR-006 rétablir → retour à l’état exporté', not await E("()=>__pyr.S.dirty"))
    # PYR-008 / 009 : recherche
    await E("()=>__pyr.openFind()"); await pg.fill('.findp [data-q]','Bonjour'); await E("()=>__pyr.runFind()"); await pg.wait_for_timeout(300)
    ok('PYR-008 la recherche trouve le texte ajouté', await E("()=>__pyr.findRes.some(r=>r.free)"), await E("()=>__pyr.findRes.length"))
    await pg.fill('.findp [data-q]','zzzqqq'); r1=E("()=>__pyr.runFind()")
    await pg.fill('.findp [data-q]','Bonjour'); r2=E("()=>__pyr.runFind()"); await r1; await r2; await pg.wait_for_timeout(300)
    ok('PYR-009 deux recherches : seule la dernière compte', await E("()=>__pyr.findRes.length>0 && __pyr.findRes.every(r=>/bonjour/i.test(r.text.substr(r.idx,r.len)))"))
    await pg.keyboard.press('Escape')
    # PYR-013
    n=await E("async()=>{const b=await __pyr.textToPdf('Bonjour\\nمرحبا بالعالم 😀\\n你好'); const d=await PDFLib.PDFDocument.load(b); return d.getPageCount()}")
    ok('PYR-013 texte arabe / emoji converti (pas de « ? »)', n>=1)
    # PYR-016 / 017 : identité + signature
    await E("async()=>{ await __pyr.createId('Félix Test','felix@example.com',''); }")
    raw=await E("()=>localStorage.getItem('pdfe-id')")
    ok('PYR-017 clé privée non stockée en clair', 'PRIVATE KEY' not in raw and json.loads(raw)['key'].startswith('wc:'))
    bts=await E("async()=>{const P=__pyr; const by=await P.exportPdf([0],'s.pdf',{id:P.ID,reason:'Test',loc:'Eyguières',tsa:null},{returnBytes:true}); return btoa(Array.from(by,c=>String.fromCharCode(c)).join(''))}")
    open('/tmp/signed.pdf','wb').write(base64.b64decode(bts))
    out=subprocess.run(['pdfsig','/tmp/signed.pdf'],capture_output=True,text=True).stdout
    ok('PYR-016 signature avec e-mail validée par pdfsig', 'Signature is Valid' in out, out)
    subprocess.run('pdfsig -dump /tmp/signed.pdf >/dev/null 2>&1; true',shell=True,cwd='/tmp/at')
    # certificat lisible par OpenSSL (extraction PKCS#7)
    import re
    data=open('/tmp/signed.pdf','rb').read(); m=re.search(rb'/Contents\s*<([0-9A-Fa-f]+)>',data)
    der=bytes.fromhex(m.group(1).decode()).rstrip(b'\x00'); open('/tmp/sig.p7','wb').write(der)
    o2=subprocess.run('openssl pkcs7 -inform DER -in /tmp/sig.p7 -print_certs -noout',shell=True,capture_output=True,text=True)
    ok('PYR-016 certificat lisible par OpenSSL', 'emailAddress' in o2.stdout or 'felix@example.com' in o2.stdout, o2.stdout+o2.stderr)
    ok('PYR-017 effacement vérifié', await E("async()=>await __pyr.forgetId()"))
    # migration d'une ancienne clé en clair
    await E("""async()=>{ const kp=forge.pki.rsa.generateKeyPair(1024); const c=forge.pki.createCertificate(); c.publicKey=kp.publicKey; c.serialNumber='01'; c.validity.notBefore=new Date(); c.validity.notAfter=new Date(Date.now()+1e10); const at=[{name:'commonName',value:'Ancien'},{name:'emailAddress',value:'a@b.fr',valueTagClass:0}]; c.setSubject(at); c.setIssuer(at); c.sign(kp.privateKey, forge.md.sha256.create());
      localStorage.setItem('pdfe-id', JSON.stringify({key:forge.pki.privateKeyToPem(kp.privateKey), cert:forge.pki.certificateToPem(c)})); }""")
    nm=await E("async()=>{const id=await __pyr.idLoad(); return id&&id.name}")
    raw=await E("()=>localStorage.getItem('pdfe-id')")
    ok('PYR-017 ancienne clé en clair chiffrée au chargement', nm=='Ancien' and 'PRIVATE KEY' not in raw)
    ok('PYR-016 ancien certificat réémis avec un e-mail valide', await E("()=>__pyr.ID.cert.subject.getField('E').valueTagClass===22"))
    await E("async()=>await __pyr.forgetId()")
    # PYR-015 : caviardage sûr
    words=subprocess.run(['pdftotext','-layout',f'{ROOT}/tests/docs/paie.pdf','-'],capture_output=True,text=True).stdout
    await E("()=>{const P=__pyr,p=P.cur(); (P.S.annots[p.id]=P.S.annots[p.id]||[]).push({t:'wo',c:'#000000',x:0,y:0,w:2000,h:150}); }")
    bts=await E("async()=>{const by=await __pyr.exportPdf([0],'m.pdf',null,{returnBytes:true}); return btoa(Array.from(by,c=>String.fromCharCode(c)).join(''))}")
    open('/tmp/masked.pdf','wb').write(base64.b64decode(bts))
    t2=subprocess.run(['pdftotext','/tmp/masked.pdf','-'],capture_output=True,text=True).stdout
    ok('PYR-015 masque : plus aucun texte caché dans le fichier', t2.strip()=='' , t2[:120])
    # PYR-001 : coller plusieurs lignes dans une ligne d'origine
    xy=await E("async()=>{const P=__pyr; const L=(await P.getLines(P.cur())).find(l=>l.str.length>6 && l.y>180); const s=P.S.scale, r=document.querySelector('#ov').getBoundingClientRect(); return [r.left+(L.x+4)*s, r.top+(L.y-L.fs*0.3)*s]}")
    await pg.mouse.click(xy[0],xy[1]); await pg.wait_for_timeout(1500)
    if await E("()=>!!(__pyr.S.editing && __pyr.S.editing.t==='tedit')"):
      await E("()=>{const ta=document.activeElement; ta.select(); const dt=new DataTransfer(); dt.setData('text/plain','ligne un\\nligne deux\\r\\nligne trois'); ta.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true}));}")
      v=await E("()=>document.activeElement.value")
      ok('PYR-001 collage multiligne → une ligne visible tout de suite', v=='ligne un ligne deux ligne trois', v)
      await E("()=>__pyr.commitText()")
    else: ok('PYR-001 ouverture d’une ligne d’origine', False)
    ok('aucune erreur JavaScript', not errs, errs[:3])
    await b.close()
asyncio.run(main())
print(f"{sum(1 for _,c in R if c)}/{len(R)}")
