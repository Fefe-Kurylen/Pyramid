"""Qafila : retrait de l'App Store (demande de Félix du 07/12/2026, « on corrigera avant de publier »).
Annule toute soumission de vérification en cours et retire l'appli de la vente dans tous les pays."""
import os, time, json, urllib.request, urllib.error
import jwt

APP = "6836232597"
key = open(os.environ["ASC_KEY_PATH"]).read()
tok = jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": int(time.time()), "exp": int(time.time()) + 1100, "aud": "appstoreconnect-v1"},
                 key, algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"], "typ": "JWT"})

def call(method, path, body=None):
    req = urllib.request.Request("https://api.appstoreconnect.apple.com" + path, method=method,
                                 data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            t = r.read()
            return json.loads(t) if t else {}
    except urllib.error.HTTPError as e:
        print("ERREUR", method, path, e.code, e.read().decode()[:600])
        return None

# 1. Soumissions de vérification en cours → annulées
for s in (call("GET", f"/v1/reviewSubmissions?filter[app]={APP}&limit=20") or {}).get("data", []):
    st = s["attributes"].get("state")
    print("REVIEW", s["id"], st)
    if st in ("READY_FOR_REVIEW", "WAITING_FOR_REVIEW", "IN_REVIEW", "UNRESOLVED_ISSUES"):
        r = call("PATCH", f"/v1/reviewSubmissions/{s['id']}", {"data": {"type": "reviewSubmissions", "id": s["id"], "attributes": {"canceled": True}}})
        print("  annulée" if r is not None else "  annulation refusée")

# 2. Retrait de la vente : aucun pays, ni les nouveaux
av = call("GET", f"/v1/apps/{APP}/appAvailabilityV2")
if av and av.get("data"):
    aid = av["data"]["id"]
    print("DISPONIBILITÉ", aid, av["data"]["attributes"])
    terr = call("GET", f"/v2/appAvailabilities/{aid}/territoryAvailabilities?limit=200") or {}
    n = 0
    for t in terr.get("data", []):
        if t["attributes"].get("available"):
            r = call("PATCH", f"/v1/territoryAvailabilities/{t['id']}", {"data": {"type": "territoryAvailabilities", "id": t["id"], "attributes": {"available": False}}})
            n += r is not None
    print("PAYS RETIRÉS", n)
else:
    print("DISPONIBILITÉ introuvable")

for v in (call("GET", f"/v1/apps/{APP}/appStoreVersions?limit=10") or {}).get("data", []):
    a = v["attributes"]
    print("VERSION", a["versionString"], a.get("appStoreState"), a.get("appVersionState"))
for s in (call("GET", f"/v1/reviewSubmissions?filter[app]={APP}&limit=20") or {}).get("data", []):
    print("REVIEW APRÈS", s["id"], s["attributes"].get("state"))
