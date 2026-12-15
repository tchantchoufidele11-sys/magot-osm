#!/usr/bin/env python3
# OSM-M1 (préparation) — partition du monde en extraits Geofabrik de taille bornée, sans recouvrement (feuilles de l'arbre des régions).
# Lit l'index public de Geofabrik (aucune clé). Usage : python3 osm-monde-partition.py <taille_max_Mo> <sortie.json>
import json, sys, urllib.request
I = json.load(urllib.request.urlopen("https://download.geofabrik.de/index-v1-nogeom.json", timeout=60))
R = {f["properties"]["id"]: f["properties"] for f in I["features"]}
enf = {}
for k, p in R.items(): enf.setdefault(p.get("parent"), []).append(k)
def taille(k):
    u = R[k]["urls"].get("pbf")
    try: q = urllib.request.Request(u, method="HEAD"); return int(urllib.request.urlopen(q, timeout=30).headers.get("Content-Length") or 0)
    except Exception: return -1
MAX = float(sys.argv[1]) * 1e6; out = []; T = {}
def descendre(k):
    t = T[k] = taille(k)
    if t > MAX and enf.get(k): [descendre(e) for e in sorted(enf[k])]
    else: out.append({"id": k, "nom": R[k]["name"], "octets": t, "url": R[k]["urls"]["pbf"], "trop_gros": t > MAX})
for c in sorted(enf.get(None, [])): descendre(c)
json.dump({"max_mo": sys.argv[1], "extraits": out, "total_go": round(sum(max(0, x["octets"]) for x in out) / 1e9, 2)}, open(sys.argv[2], "w"), indent=1)
print(len(out), "extraits ;", round(sum(max(0, x["octets"]) for x in out) / 1e9, 1), "Go ; trop gros :", [(x["id"], round(x["octets"] / 1e9, 1)) for x in out if x["trop_gros"]])
