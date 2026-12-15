#!/usr/bin/env python3
# OV-1 — supprime les anciens déploiements du projet Cloudflare Pages (données obsolètes), en gardant les N plus récents (le courant et le précédent).
# Le jeton est lu dans l'environnement (secret GitHub), jamais affiché. Usage : python3 nettoyer-pages.py <projet> <N>
import json, os, sys, urllib.request
def api(meth, chemin):
    q = urllib.request.Request("https://api.cloudflare.com/client/v4/accounts/" + os.environ["CLOUDFLARE_ACCOUNT_ID"] + chemin, method=meth,
                               headers={"Authorization": "Bearer " + os.environ["CLOUDFLARE_API_TOKEN"]})
    return json.load(urllib.request.urlopen(q, timeout=60))
def main(projet, garder):
    D = []; page = 1
    while True:
        r = api("GET", f"/pages/projects/{projet}/deployments?page={page}&per_page=25")
        D += r.get("result") or []
        if len(r.get("result") or []) < 25: break
        page += 1
    D.sort(key=lambda d: d.get("created_on") or "", reverse=True)
    prod = [d for d in D if d.get("environment") == "production"]
    print(f"déploiements : {len(D)} (production : {len(prod)}) ; gardés : {[d['id'][:8] + ' ' + d['created_on'][:10] for d in prod[:garder]]}")
    for d in [d for d in D if d not in prod[:garder]]:
        r = api("DELETE", f"/pages/projects/{projet}/deployments/{d['id']}?force=true")
        print("supprimé", d["id"][:8], d.get("created_on", "")[:10], "ok" if r.get("success") else r.get("errors"))
if __name__ == "__main__": main(sys.argv[1], int(sys.argv[2]))
