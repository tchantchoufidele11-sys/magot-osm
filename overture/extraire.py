#!/usr/bin/env python3
# MAGOT-OVERTURE-1 — mesure M0 : lieux Overture Maps (thème « places ») autour de quelques villes. Mesure seulement, aucun branchement.
# Données © Overture Maps Foundation et ses fournisseurs (Meta, Microsoft, Foursquare, etc.), licences CDLA Permissive 2.0 / Apache 2.0 / CC0 selon l'origine.
# Usage : python3 extraire.py <zone.parquet> <cle> <lat> <lng> <km> <sortie.json.gz>
import gzip, json, math, sys
import pyarrow.parquet as pq

CHAMPS = ["id", "nom", "lat", "lng", "km", "basic", "taxo", "hierarchie", "confiance", "etat", "adresse", "cp", "ville", "pays", "tel", "site", "sociaux", "marque", "sources", "maj"]
def g(d, *ks):
    for k in ks:
        if d is None: return None
        d = d.get(k) if isinstance(d, dict) else None
    return d
def hav(a, b, c, d):
    p = math.pi / 180; x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))
def main(src, cle, lat, lng, km, dst):
    lat, lng, km = float(lat), float(lng), float(km); t = pq.read_table(src); cols = set(t.column_names)
    if "geometry" in cols: t = t.drop(["geometry"])
    L = []; schema = {c: str(t.schema.field(c).type)[:200] for c in t.column_names}
    for r in t.to_pylist():
        bb = r.get("bbox") or {}; la = bb.get("ymin"); lo = bb.get("xmin")
        if la is None or lo is None: continue
        d = hav(lat, lng, la, lo)
        if d > km: continue
        a = (r.get("addresses") or [{}])[0] or {}; tx = r.get("taxonomy") or {}; cat = r.get("categories") or {}
        S = r.get("sources") or []
        L.append([r.get("id"), g(r, "names", "primary") or "", round(la, 6), round(lo, 6), round(d, 3), r.get("basic_category") or "", tx.get("primary") or cat.get("primary") or "",
                  ">".join(tx.get("hierarchy") or []), r.get("confidence"), r.get("operating_status") or "", a.get("freeform") or "", a.get("postcode") or "", a.get("locality") or "", a.get("country") or "",
                  (r.get("phones") or [""])[0] or "", (r.get("websites") or [""])[0] or "", len(r.get("socials") or []), g(r, "brand", "names", "primary") or "",
                  sorted(set((s.get("dataset") or "") for s in S if s)), max([str(s.get("update_time") or "")[:10] for s in S if s] or [""])])
    L.sort(key=lambda l: l[4])
    with gzip.open(dst, "wt", encoding="utf-8") as f:
        json.dump({"format": "magot-overture-mesure/1", "zone": cle, "centre": [lat, lng], "km": km, "champs": CHAMPS, "schema": schema, "lignes": L}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{cle} : {len(L)} lieux Overture dans {km:g} km (fichier lu : {t.num_rows} lignes)")
if __name__ == "__main__": main(*sys.argv[1:7])
