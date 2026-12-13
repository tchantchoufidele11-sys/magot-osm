#!/usr/bin/env python3
# MAGOT-INTERNATIONAL-1, INT-1 — contours précis des pays, pour calculer le pays de chaque établissement.
# Source : Overture Maps, thème « divisions » (contours tirés d'OpenStreetMap, cohérents entre pays voisins), type division_area, sous-type « country ».
# Essais du 13 déc. 2026 : Natural Earth plaçait quatre hôtels de Ferney-Voltaire en Suisse ; geoBoundaries laissait des trous entre pays
# (contours de qualités inégales : Saint-Louis, Haut-Rhin, dans aucun pays). Ces deux sources sont abandonnées.
# Usage : python3 contours.py <division_area.parquet> <sortie.geojson>
import json, sys, collections
import pyarrow.parquet as pq
from shapely import wkb
from shapely.geometry import mapping
def main(src, out):
    t = pq.read_table(src); print("colonnes :", t.column_names); cols = set(t.column_names)
    garder = [c for c in ("id", "country", "subtype", "class", "is_land", "is_territorial", "geometry") if c in cols]; F = []; C = collections.Counter()
    for r in t.select(garder).to_pylist():
        if r.get("subtype") != "country" or not r.get("country") or r.get("geometry") is None: continue
        g = wkb.loads(r["geometry"]).simplify(0.00003, preserve_topology=True)   # ~3 m : allège sans déplacer la frontière
        if g.is_empty: continue
        cl = str(r.get("class") or ("land" if r.get("is_land") else "maritime")); C[r["country"] + " " + cl] += 1
        F.append({"type": "Feature", "properties": {"iso": r["country"], "classe": cl, "source": "Overture Maps divisions (OpenStreetMap)"}, "geometry": mapping(g)})
    json.dump({"type": "FeatureCollection", "features": F}, open(out, "w", encoding="utf-8"))
    print("contours de pays :", dict(sorted(C.items())))
if __name__ == "__main__": main(sys.argv[1], sys.argv[2])
