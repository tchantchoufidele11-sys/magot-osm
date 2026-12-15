#!/usr/bin/env python3
# MAGOT-INTERNATIONAL-1, INT-1 — extraction brute d'un extrait OpenStreetMap : hébergements et lieux d'Explore, formes fermées comprises.
# Données © contributeurs OpenStreetMap, licence ODbL. Aucune clé. Aucune décision : ce script recopie des étiquettes, il ne classe pas.
# Usage : python3 extraire.py --filtre                       → expressions pour « osmium tags-filter »
#         python3 extraire.py <extrait.osm(.pbf)> <CODE> <sortie.jsonl.gz>
import gzip, json, os, sys, osmium
T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tab-osm.json"), encoding="utf-8"))
CLES, PREF = T["cles"], T["prefixes_fermeture"]
VAL = {k: list(T["tab"][k]) for k in CLES}; VAL["shop"] = VAL["shop"] + T["supermarche"]; VAL["tourism"] = VAL["tourism"] + T["heb"]
GARDE = ["name", "old_name", "disused", "abandoned", "end_date", "opening_hours", "memorial", "cuisine", "stars", "wikidata", "heritage", "phone", "contact:phone", "website", "contact:website",
         "addr:housenumber", "addr:street", "addr:place", "addr:postcode", "addr:city", "addr:country", "operator", "brand"] + T.get("indices_occupant", []) + CLES + [p + ":" + k for p in PREF for k in CLES]

def filtre(exact=False):
    # exact : « clé=v1,v2 » (valeurs exactes). Sinon une expression par valeur, « clé=valeur* », qui attrape aussi « restaurant;bar » ; le tri exact est refait ensuite.
    if exact: return " ".join("nwr/" + p + k + "=" + ",".join(VAL[k]) for k in CLES for p in [""] + [x + ":" for x in PREF])
    return " ".join("nwr/" + p + k + "=" + v + "*" for k in CLES for p in [""] + [x + ":" for x in PREF] for v in VAL[k])

def utile(t):
    for k in CLES:
        for cle in [k] + [p + ":" + k for p in PREF]:
            if any(x.strip() in VAL[k] for x in str(t.get(cle, "")).split(";")): return True
    return False

def main(src, code, dst):
    cles = CLES + [p + ":" + k for p in PREF for k in CLES]
    O, voies, rels = {}, {}, {}
    for o in osmium.FileProcessor(src).with_filter(osmium.filter.KeyFilter(*cles)):
        t = {x.k: x.v for x in o.tags if x.k in GARDE}
        if not utile(t): continue
        d = {"v": o.version, "d": o.timestamp.strftime("%Y-%m-%d") if o.timestamp else "", "t": t}
        if o.is_node():
            if o.location.valid(): d["p"] = [round(o.location.lat, 6), round(o.location.lon, 6)]; O["n%d" % o.id] = d
        elif o.is_way(): O["w%d" % o.id] = d; voies[o.id] = [n.ref for n in o.nodes]
        elif o.is_relation(): O["r%d" % o.id] = d; rels[o.id] = [m.ref for m in o.members if m.type == "w"]
    manq = set(w for L in rels.values() for w in L) - set(voies); membres = {}
    if manq:
        for o in osmium.FileProcessor(src, osmium.osm.WAY).with_filter(osmium.filter.IdFilter(manq)):
            if o.id in manq: membres[o.id] = [n.ref for n in o.nodes]
    besoin = set(n for L in voies.values() for n in L) | set(n for L in membres.values() for n in L); pos = {}
    if besoin:
        for o in osmium.FileProcessor(src, osmium.osm.NODE).with_filter(osmium.filter.IdFilter(besoin)):
            if o.id in besoin and o.location.valid(): pos[o.id] = (o.location.lat, o.location.lon)
    def centre(refs):   # centre du rectangle englobant
        P = [pos[r] for r in refs if r in pos]
        return [round((min(p[0] for p in P) + max(p[0] for p in P)) / 2, 6), round((min(p[1] for p in P) + max(p[1] for p in P)) / 2, 6)] if P else None
    for wid, refs in voies.items():
        c = centre(refs)
        if c: O["w%d" % wid]["p"] = c
    for rid, ws in rels.items():
        c = centre([n for w in ws for n in (voies.get(w) or membres.get(w) or [])])
        if c: O["r%d" % rid]["p"] = c
    n = sans = 0
    with gzip.open(dst, "wt", encoding="utf-8") as f:
        for i in sorted(O, key=lambda k: (k[0], int(k[1:]))):
            d = O[i]
            if "p" not in d: sans += 1; continue
            f.write(json.dumps([i, d["v"], d["d"], d["p"][0], d["p"][1], d["t"]], ensure_ascii=False, separators=(",", ":")) + "\n"); n += 1
    print(f"{code} : {n} objets extraits, {sans} sans position ({src})")

if __name__ == "__main__":
    if sys.argv[1:2] == ["--filtre"]: print(filtre())
    elif sys.argv[1:2] == ["--filtre-exact"]: print(filtre(True))
    else: main(*sys.argv[1:4])
