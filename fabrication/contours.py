#!/usr/bin/env python3
# MAGOT-INTERNATIONAL-1, INT-1 — contours précis des pays, pour calculer le pays de chaque établissement.
# Source : geoBoundaries (gbOpen, niveau ADM0, licences ouvertes par pays), à défaut Natural Earth 1:10 000 000 (trop grossier près des frontières :
# mesuré le 13 déc. 2026, quatre hôtels de Ferney-Voltaire y tombaient en Suisse). Le rapport dit quelle source sert pour chaque pays.
# Usage : python3 contours.py <sortie.geojson> <natural-earth.geojson> FRA:FR BEL:BE CHE:CH …
import json, sys, urllib.request
UA = {"User-Agent": "magot-osm (fabrication pilote)"}
def lire(u, t=120):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r: return r.read()
def main(out, ne, pays):
    F = []; faits = {}
    for p in pays:
        iso3, iso2 = p.split(":")
        try:
            meta = json.loads(lire(f"https://www.geoboundaries.org/api/current/gbOpen/{iso3}/ADM0/")); g = json.loads(lire(meta["gjDownloadURL"], 300))
            for f in g["features"]: F.append({"type": "Feature", "properties": {"iso": iso2, "source": "geoBoundaries", "licence": meta.get("boundaryLicense", ""), "origine": meta.get("boundarySource", "")}, "geometry": f["geometry"]})
            faits[iso2] = "geoBoundaries (" + str(meta.get("boundarySource", ""))[:60] + " ; " + str(meta.get("boundaryLicense", ""))[:60] + ")"
        except Exception as e: faits[iso2] = "ÉCHEC geoBoundaries : " + str(e)[:80]
    N = json.load(open(ne, encoding="utf-8"))
    for f in N["features"]:
        q = f.get("properties") or {}; c = q.get("ISO_A2_EH") or q.get("ISO_A2") or ""
        if not c or c == "-99": c = {"FRA": "FR", "NOR": "NO", "KOS": "XK"}.get(q.get("ADM0_A3", ""), "")
        if not c or (c in faits and not faits[c].startswith("ÉCHEC")): continue
        F.append({"type": "Feature", "properties": {"iso": c, "source": "Natural Earth"}, "geometry": f["geometry"]})
        if c in faits: faits[c] += " → Natural Earth"
    json.dump({"type": "FeatureCollection", "features": F}, open(out, "w", encoding="utf-8")); json.dump(faits, open(out + ".sources.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k, v in sorted(faits.items()): print("contour", k, ":", v)
if __name__ == "__main__": main(sys.argv[1], sys.argv[2], sys.argv[3:])
