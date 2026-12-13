#!/usr/bin/env python3
# MAGOT-OSM — mesure pour Explore : lieux OpenStreetMap utiles à un voyageur (restauration, commerces, culture, nature, loisirs).
# Données © contributeurs OpenStreetMap, licence ODbL. Mesure seulement : la correspondance avec les rubriques de l'app reste à cadrer.
# Usage : python3 extraire-explore.py <extrait.osm.pbf> <CODE_PAYS> <sortie.json.gz>
import gzip, json, sys, osmium

# valeurs gardées par clé ; « * » = toutes les valeurs sauf les exclues
GARDE = {
 "amenity": {"restaurant", "fast_food", "food_court", "cafe", "ice_cream", "bar", "pub", "biergarten", "theatre", "cinema", "arts_centre", "place_of_worship", "marketplace", "casino", "nightclub", "planetarium", "fountain"},
 "shop": "*",
 "tourism": {"museum", "gallery", "attraction", "artwork", "viewpoint", "picnic_site", "zoo", "theme_park", "aquarium", "information"},
 "historic": "*",
 "leisure": {"park", "garden", "nature_reserve", "water_park", "miniature_golf", "amusement_arcade", "bowling_alley", "golf_course", "marina", "playground", "swimming_area", "beach_resort", "bird_hide", "sports_centre", "ice_rink", "escape_game", "trampoline_park", "adult_gaming_centre", "dog_park", "horse_riding"},
 "natural": {"beach", "peak", "waterfall", "cave_entrance", "spring", "cliff", "volcano", "hot_spring", "glacier", "bay", "cape", "arch", "rock", "geyser", "dune"},
}
ORDRE = ["amenity", "shop", "tourism", "historic", "leisure", "natural"]
HEB = {"hotel", "motel", "guest_house", "apartment", "chalet", "camp_site", "caravan_site", "hostel", "alpine_hut", "wilderness_hut"}
FERMES = ["disused", "abandoned", "was", "closed", "demolished", "removed", "razed"]
CHAMPS = ["id", "nom", "lat", "lng", "cle", "valeur", "adresse", "tel", "site", "etat", "heb", "maj"]

def lire(o):
    t = {x.k: x.v for x in o.tags}
    cle = val = etat = ""
    for k in ORDRE:
        v = t.get(k)
        if v and (GARDE[k] == "*" or v in GARDE[k]) and v not in ("no", "vacant", "yes"): cle, val = k, v; break
    if not cle:
        for p in FERMES:
            for k in ORDRE:
                v = t.get(p + ":" + k)
                if v and (GARDE[k] == "*" or v in GARDE[k]) and v not in ("no", "vacant", "yes"): cle, val, etat = k, v, "ferme:" + p; break
            if cle: break
    if not cle: return None
    if not etat and (any(t.get(p) == "yes" for p in ("disused", "abandoned")) or t.get("opening_hours") in ("closed", "off")): etat = "ferme:marque"
    return [t.get("name", "").strip(), None, None, cle, val, 1 if (t.get("addr:street") or t.get("addr:place")) else 0, 1 if (t.get("phone") or t.get("contact:phone")) else 0,
            1 if (t.get("website") or t.get("contact:website")) else 0, etat, 1 if t.get("tourism") in HEB else 0, o.timestamp.strftime("%Y") if o.timestamp else ""]

def main(src, pays, dst):
    cles = ORDRE + [p + ":" + k for p in FERMES for k in ORDRE]
    O, voies, rels = {}, {}, {}
    for o in osmium.FileProcessor(src).with_filter(osmium.filter.KeyFilter(*cles)):
        d = lire(o)
        if not d: continue
        if o.is_node():
            if o.location.valid(): d[1], d[2] = round(o.location.lat, 5), round(o.location.lon, 5); O["n%d" % o.id] = d
        elif o.is_way(): O["w%d" % o.id] = d; voies[o.id] = [n.ref for n in o.nodes][:400:8] or [n.ref for n in o.nodes][:1]   # un point sur 8 suffit au rectangle englobant
        elif o.is_relation(): O["r%d" % o.id] = d; rels[o.id] = [m.ref for m in o.members if m.type == "w"][:40]
    manq = set(w for L in rels.values() for w in L) - set(voies); membres = {}
    if manq:
        for o in osmium.FileProcessor(src, osmium.osm.WAY).with_filter(osmium.filter.IdFilter(manq)):
            if o.id in manq: membres[o.id] = [n.ref for n in o.nodes][:400:8]
    besoin = set(n for L in voies.values() for n in L) | set(n for L in membres.values() for n in L); pos = {}
    if besoin:
        for o in osmium.FileProcessor(src, osmium.osm.NODE).with_filter(osmium.filter.IdFilter(besoin)):
            if o.id in besoin and o.location.valid(): pos[o.id] = (o.location.lat, o.location.lon)
    def centre(refs):
        P = [pos[r] for r in refs if r in pos]
        return (round((min(p[0] for p in P) + max(p[0] for p in P)) / 2, 5), round((min(p[1] for p in P) + max(p[1] for p in P)) / 2, 5)) if P else None
    for wid, refs in voies.items():
        c = centre(refs)
        if c: O["w%d" % wid][1], O["w%d" % wid][2] = c
    for rid, ws in rels.items():
        c = centre([n for w in ws for n in (voies.get(w) or membres.get(w) or [])])
        if c: O["r%d" % rid][1], O["r%d" % rid][2] = c
    lignes = [[i] + d for i, d in O.items() if d[1] is not None]
    with gzip.open(dst, "wt", encoding="utf-8") as f:
        json.dump({"format": "magot-osm-mesure-explore/1", "pays": pays, "champs": CHAMPS, "sans_position": len(O) - len(lignes), "attribution": "© contributeurs OpenStreetMap · ODbL", "lignes": lignes}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{pays} (Explore) : {len(lignes)} objets écrits, {len(O) - len(lignes)} sans position ({src})")

def filtre():   # expressions pour « osmium tags-filter » : les mêmes clés et valeurs que GARDE, formes fermées comprises
    E = []
    for k in ORDRE:
        for p in [""] + [x + ":" for x in FERMES]: E.append("nwr/" + p + k + ("" if GARDE[k] == "*" else "=" + ",".join(sorted(GARDE[k]))))
    return " ".join(E)

if __name__ == "__main__":
    if sys.argv[1:2] == ["--filtre"]: print(filtre())
    else: main(*sys.argv[1:4])
