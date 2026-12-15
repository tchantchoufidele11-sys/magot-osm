#!/usr/bin/env python3
# MAGOT-INTERNATIONAL-2 — faisabilité (3) : échantillons bruts pour l'essai de décodage dans un navigateur : pied de fichier Parquet et octets d'un
# groupe de lignes (Saint-Valery ; Paris, groupe le plus proche du centre), lus par plages HTTP comme le ferait le téléphone. Aucun secret.
import json, math, sys, urllib.request, os
S3 = "https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/"
idx = json.load(open(sys.argv[1])); M = json.load(open(sys.argv[2])); R = M["version"]; os.makedirs(sys.argv[3], exist_ok=True)
def plage(url, a, b):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"Range": f"bytes={a}-{b}"}), timeout=120) as r: return r.read()
def taille(url):
    with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60) as r: return int(r.headers["Content-Length"])
out = {}
for nom, lat, lng in (("saint-valery", 50.1856, 1.6326), ("paris", 48.8566, 2.3522)):
    G = [r for r in idx if r[5] <= lng <= r[7] and r[6] <= lat <= r[8]]
    G.sort(key=lambda r: (r[7] - r[5]) * (r[8] - r[6])); g = G[0]
    url = S3 + f"release/{R}/theme=places/type=place/{g[0]}"; n = taille(url)
    fin = plage(url, n - 8, n - 1); lp = int.from_bytes(fin[:4], "little"); pied = plage(url, n - 8 - lp, n - 1)
    corps = plage(url, g[2], min(n - 1, g[2] + g[3] + 262144 - 1))   # marge : index de pages et intervalles entre colonnes
    open(f"{sys.argv[3]}/{nom}-pied.bin", "wb").write(pied); open(f"{sys.argv[3]}/{nom}-groupe.bin", "wb").write(corps)
    out[nom] = {"fichier": g[0], "groupe": g[1], "debut": g[2], "octets": g[3], "lignes": g[4], "bbox": g[5:], "taille_fichier": n, "pied_octets": len(pied)}
    print(nom, out[nom], flush=True)
json.dump(out, open(f"{sys.argv[3]}/echantillons.json", "w"), indent=1)
