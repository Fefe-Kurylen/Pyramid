"""Signature Mac App Store, sans certificat à garder (même principe que ios_signing.py) :
   setup   → crée un certificat « Apple Distribution » (signature de l'appli), un certificat
             « Mac Installer Distribution » (signature du .pkg) et un profil Mac App Store (API App Store Connect),
             les range dans un trousseau temporaire et écrit windows/build/mas.provisionprofile
   cleanup → supprime le profil et révoque les deux certificats (les versions déjà envoyées à Apple ne sont pas touchées)
   Variables : ASC_KEY_ID, ASC_ISSUER_ID, ASC_KEY_PATH, BUNDLE_ID, WORK (dossier de travail)."""
import base64, json, os, subprocess, sys, time, urllib.request, urllib.error
import jwt

E = os.environ
WORK = E.get('WORK', '/tmp/mas-signing'); os.makedirs(WORK, exist_ok=True)
STATE = os.path.join(WORK, 'state.json')
KEYCHAIN = os.path.join(WORK, 'mas.keychain-db')

def api(method, path, body=None):
    tok = jwt.encode({'iss': E['ASC_ISSUER_ID'], 'iat': int(time.time()), 'exp': int(time.time()) + 1100, 'aud': 'appstoreconnect-v1'},
                     open(E['ASC_KEY_PATH']).read(), algorithm='ES256', headers={'kid': E['ASC_KEY_ID'], 'typ': 'JWT'})
    req = urllib.request.Request('https://api.appstoreconnect.apple.com' + path, method=method,
                                 data=json.dumps(body).encode() if body else None,
                                 headers={'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req) as r:
            d = r.read(); return r.status, (json.loads(d) if d else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:800]

def sh(*a): subprocess.run(a, check=True)

def save(st): json.dump(st, open(STATE, 'w'))

def cert(kind, label, st):
    key, csr = os.path.join(WORK, label + '.key'), os.path.join(WORK, label + '.csr')
    sh('openssl', 'genrsa', '-out', key, '2048')
    sh('openssl', 'req', '-new', '-key', key, '-subj', f'/CN=Pyramid PDF CI {label}/C=FR', '-out', csr)
    s, d = api('POST', '/v1/certificates', {'data': {'type': 'certificates', 'attributes': {'certificateType': kind, 'csrContent': open(csr).read()}}})
    if s != 201: sys.exit(f'Certificat {kind} refusé ({s}) : {d}')
    st.setdefault('certs', []).append(d['data']['id']); save(st)
    der, pem, p12 = (os.path.join(WORK, label + x) for x in ('.cer', '.pem', '.p12'))
    open(der, 'wb').write(base64.b64decode(d['data']['attributes']['certificateContent']))
    sh('openssl', 'x509', '-inform', 'DER', '-in', der, '-out', pem)
    sh('openssl', 'pkcs12', '-export', '-inkey', key, '-in', pem, '-keypbe', 'PBE-SHA1-3DES', '-certpbe', 'PBE-SHA1-3DES',
       '-macalg', 'sha1', '-passout', 'pass:ci', '-out', p12)
    sh('security', 'import', p12, '-k', KEYCHAIN, '-P', 'ci', '-T', '/usr/bin/codesign', '-T', '/usr/bin/productbuild', '-T', '/usr/bin/pkgbuild')
    print('✅ Certificat', d['data']['attributes']['name'], f'({kind})')
    return d['data']['id']

def setup():
    st = {}
    sh('security', 'create-keychain', '-p', 'ci', KEYCHAIN)
    sh('security', 'set-keychain-settings', '-lut', '21600', KEYCHAIN)
    sh('security', 'unlock-keychain', '-p', 'ci', KEYCHAIN)
    old = subprocess.run(['security', 'list-keychains', '-d', 'user'], capture_output=True, text=True).stdout.split()
    sh('security', 'list-keychains', '-d', 'user', '-s', KEYCHAIN, *[k.strip('"') for k in old])
    app_cert = cert('DISTRIBUTION', 'app', st)
    cert('MAC_INSTALLER_DISTRIBUTION', 'installer', st)
    sh('security', 'set-key-partition-list', '-S', 'apple-tool:,apple:,codesign:', '-s', '-k', 'ci', KEYCHAIN)
    s, d = api('GET', f"/v1/bundleIds?filter[identifier]={E['BUNDLE_ID']}")
    bid = [b for b in d['data'] if b['attributes']['identifier'] == E['BUNDLE_ID']][0]['id']
    pname = f'Pyramid PDF Mac App Store CI {int(time.time())}'
    s, d = api('POST', '/v1/profiles', {'data': {'type': 'profiles', 'attributes': {'name': pname, 'profileType': 'MAC_APP_STORE'},
            'relationships': {'bundleId': {'data': {'type': 'bundleIds', 'id': bid}}, 'certificates': {'data': [{'type': 'certificates', 'id': app_cert}]}}}})
    if s != 201: sys.exit(f'Profil refusé ({s}) : {d}')
    st['profile'] = d['data']['id']; save(st)
    open('windows/build/mas.provisionprofile', 'wb').write(base64.b64decode(d['data']['attributes']['profileContent']))
    print('✅ Profil', pname)
    print(subprocess.run(['security', 'find-identity', '-v', KEYCHAIN], capture_output=True, text=True).stdout)

def cleanup():
    if not os.path.exists(STATE): return
    st = json.load(open(STATE))
    if st.get('profile'): print('profil supprimé', api('DELETE', f"/v1/profiles/{st['profile']}")[0])
    for c in st.get('certs', []): print('certificat révoqué', api('DELETE', f'/v1/certificates/{c}')[0])
    subprocess.run(['security', 'delete-keychain', KEYCHAIN])

{'setup': setup, 'cleanup': cleanup}[sys.argv[1]]()
