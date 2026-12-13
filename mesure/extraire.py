#!/usr/bin/env python3
# MAGOT-OSM-1 — extraction des hébergements d'un extrait OpenStreetMap (.osm.pbf de Geofabrik).
# Données © contributeurs OpenStreetMap, licence ODbL. Aucune clé, aucun secret.
# Usage : python3 extraire.py <extrait.osm.pbf> <CODE_PAYS> <sortie.json>
# Trois lectures de l'extrait : 1) objets portant tourism=… (ou une forme fermée : disused:tourism…) ; 2) contours membres des relations ;
# 3) positions des points des contours. Un contour ou une relation est placé au centre de son rectangle englobant.
import json, sys, osmium

TYPES = ["hotel", "motel", "guest_house", "apartment", "chalet", "camp_site", "caravan_site", "hostel", "alpine_hut", "wilderness_hut"]
FERMES = ["disused", "abandoned", "was", "closed", "demolished", "removed", "razed"]   # préfixes de cycle de vie OSM
CHAMPS = ["id", "nom", "lat", "lng", "tourism", "adresse", "cp", "pays", "tel", "site", "stars", "etat", "wikidata", "maj", "fin"]

def lire(o, pays):   # « pays » n'est écrit que si l'objet le dit (addr:country) : un extrait national déborde sur ses voisins
    t = dict((k, v) for k, v in ((x.k, x.v) for x in o.tags))
    ty, etat = t.get("tourism", ""), ""
    if ty not in TYPES:
        ty = ""
        for p in FERMES:
            if t.get(p + ":tourism") in TYPES: ty, etat = t[p + ":tourism"], "ferme:" + p; break
    if not ty: return None
    if not etat:
        if any(t.get(p) == "yes" for p in ("disused", "abandoned")): etat = "ferme:marque"
        elif t.get("opening_hours") in ("closed", "off"): etat = "ferme:horaires"
    adr = " ".join(x for x in (t.get("addr:housenumber", ""), t.get("addr:street", "") or t.get("addr:place", "")) if x).strip()
    return {"nom": t.get("name", "").strip(), "tourism": ty, "adresse": adr, "cp": t.get("addr:postcode", "").strip(),
            "pays": t.get("addr:country", "").strip().upper(), "tel": (t.get("phone") or t.get("contact:phone") or "").strip(),
            "site": (t.get("website") or t.get("contact:website") or "").strip(), "stars": t.get("stars", "").strip(), "etat": etat,
            "wikidata": t.get("wikidata", "").strip(), "maj": o.timestamp.strftime("%Y-%m-%d") if o.timestamp else "", "fin": t.get("end_date", "").strip()}

def main(src, pays, dst):
    cles = ["tourism"] + [p + ":tourism" for p in FERMES]
    O, voies, rels = {}, {}, {}
    for o in osmium.FileProcessor(src).with_filter(osmium.filter.KeyFilter(*cles)):
        d = lire(o, pays)
        if not d: continue
        if o.is_node():
            if o.location.valid(): d["lat"], d["lng"] = round(o.location.lat, 6), round(o.location.lon, 6); O["n%d" % o.id] = d
        elif o.is_way(): O["w%d" % o.id] = d; voies[o.id] = [n.ref for n in o.nodes]
        elif o.is_relation(): O["r%d" % o.id] = d; rels[o.id] = [m.ref for m in o.members if m.type == "w"]
    manq = set(w for L in rels.values() for w in L) - set(voies)
    membres = {}
    if manq:
        for o in osmium.FileProcessor(src, osmium.osm.WAY).with_filter(osmium.filter.IdFilter(manq)):
            if o.id in manq: membres[o.id] = [n.ref for n in o.nodes]
    besoin = set(n for L in voies.values() for n in L) | set(n for L in membres.values() for n in L)
    pos = {}
    if besoin:
        for o in osmium.FileProcessor(src, osmium.osm.NODE).with_filter(osmium.filter.IdFilter(besoin)):
            if o.id in besoin and o.location.valid(): pos[o.id] = (o.location.lat, o.location.lon)
    def centre(refs):
        P = [pos[r] for r in refs if r in pos]
        if not P: return None
        return round((min(p[0] for p in P) + max(p[0] for p in P)) / 2, 6), round((min(p[1] for p in P) + max(p[1] for p in P)) / 2, 6)
    sans = 0
    for wid, refs in voies.items():
        c = centre(refs)
        if c: O["w%d" % wid]["lat"], O["w%d" % wid]["lng"] = c
    for rid, ws in rels.items():
        refs = [n for w in ws for n in (voies.get(w) or membres.get(w) or [])]; c = centre(refs)
        if c: O["r%d" % rid]["lat"], O["r%d" % rid]["lng"] = c
    lignes = []
    for i in sorted(O, key=lambda k: (k[0], int(k[1:]))):
        d = O[i]
        if "lat" not in d: sans += 1; continue
        lignes.append([i] + [d[c] for c in CHAMPS[1:]])
    json.dump({"format": "magot-osm-mesure/1", "pays": pays, "champs": CHAMPS, "sans_position": sans, "attribution": "© contributeurs OpenStreetMap · ODbL", "lignes": lignes},
              open(dst, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"{pays} : {len(lignes)} objets écrits, {sans} sans position ({src})")

def filtre():   # expressions pour « osmium tags-filter » : les types gardés, formes fermées comprises
    return " ".join("nwr/" + p + "tourism=" + ",".join(TYPES) for p in [""] + [x + ":" for x in FERMES])

if __name__ == "__main__":
    if sys.argv[1:2] == ["--filtre"]: print(filtre())
    else: main(*sys.argv[1:4])
