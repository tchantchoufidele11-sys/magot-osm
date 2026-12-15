#!/usr/bin/env python3
# MAGOT-INTERNATIONAL-1, INT-1 — fabrication pilote de la base OpenStreetMap de Magot : hébergements (jeu « heb ») et lieux d'Explore (jeu « lieux »).
# Données © contributeurs OpenStreetMap, licence ODbL. Aucune décision métier : ni doublon, ni catégorie, ni affichage. Le moteur de l'app décide.
# Usage : python3 fabriquer.py <dossier de sortie> <pays.geojson> <version> [--seuil OCTETS] [--precedent manifeste.json] [--accepter] <extrait1.jsonl.gz> …
import gzip, hashlib, json, math, os, re, sys, collections
from shapely.geometry import shape, Point
from shapely.strtree import STRtree
from shapely.prepared import prep

ICI = os.path.dirname(os.path.abspath(__file__)); T = json.load(open(os.path.join(ICI, "tab-osm.json"), encoding="utf-8"))
CLES, PREF, HEB, SUP = T["cles"], T["prefixes_fermeture"], set(T["heb"]), set(T["supermarche"]); TAB = {k: set(v) for k, v in T["tab"].items()}; OCC = T.get("indices_occupant", [])
NEGATIF = {"no", "none", "false", "0", "vacant", "empty", "unknown"}
CHAMPS = ["id", "nom", "lat", "lng", "pays", "pays_possibles", "t", "num", "rue", "cp", "ville", "pays_declare", "tel", "site", "etat", "fin", "maj", "version", "unite"]
FORMAT = "magot-lieux/1"; ATTRIBUTION = "© contributeurs OpenStreetMap"; LICENCE = "ODbL 1.0 — https://opendatacommons.org/licenses/odbl/1-0/"
NUMERIQUE = re.compile(r"^[0-9][0-9 \-–/]*$")

def valeurs(v): return [x.strip() for x in str(v or "").split(";") if x.strip()]

def jeu_de(act):
    heb = any(x in HEB for x in valeurs(act.get("tourism")))
    lieu = (not heb) and (any(x in TAB[k] for k in CLES for x in valeurs(act.get(k))) or any(x in SUP for x in valeurs(act.get("shop"))))
    return "heb" if heb else ("lieux" if lieu else "")

EXCL = {k: set(v) for k, v in T.get("exclus_fabrication", {}).items()}
def epurer(d, t):
    """Retire les valeurs que Loïc a exclues de la base (15 déc. 2026) et les lieux de culte non touristiques. Ne classe rien : enlève seulement."""
    out = {}
    touristique = t.get("tourism") == "attraction" or bool(t.get("historic")) or bool(t.get("heritage"))
    for k, v in d.items():
        L = [x for x in valeurs(v) if x not in EXCL.get(k, ()) and not (k == "amenity" and x == "place_of_worship" and not touristique)]
        if L: out[k] = ";".join(L)
    return out

def lire_objet(i, ver, maj, lat, lng, t, aujourdhui):
    """Fiches d'un objet : liste de (étiquettes d'activité, état, date de fin, jeu, autre activité). La fermeture est lue AVANT tout filtre de catégorie ou de nom.
    Les activités ACTUELLES (« amenity=restaurant ») et les ANCIENNES activités fermées (« disused:tourism=hotel ») sont lues séparément (audit GPT d'INT-1) :
    une ancienne activité ne ferme jamais l'activité actuelle. Un ancien hôtel devenu restaurant donne un restaurant ouvert (jeu « lieux ») ET un hébergement
    fermé (jeu « heb »), chacun portant la trace de l'autre. Seule une marque portant sur l'objet entier (disused=yes, horaires « closed », date de fin passée)
    ferme l'activité actuelle."""
    cur = epurer({k: t[k] for k in CLES if t.get(k)}, t); anc = {}; pref = {}
    for p in PREF:   # forme fermée : « disused:tourism=hotel »
        for k in CLES:
            v = epurer({k: t.get(p + ":" + k)}, t).get(k) if t.get(p + ":" + k) else None
            if v and k not in anc: anc[k] = v; pref[k] = p
    etat = ""
    if t.get("disused") == "yes" or t.get("abandoned") == "yes": etat = "ferme:marque"
    elif re.match(r"^\s*(closed|off)\s*$", str(t.get("opening_hours", "")), re.I): etat = "ferme:horaires"
    fin = str(t.get("end_date", "")).strip(); fin_ok = bool(re.match(r"^\d{4}(-\d{2}(-\d{2})?)?$", fin))
    if not etat and fin_ok and fin <= aujourdhui[:len(fin)]: etat = "ferme:date"
    fin = fin if fin_ok else ""; F = []; jc = jeu_de(cur); ja = jeu_de(anc) if anc else ""
    trace = lambda d, pr=None: ";".join(((pr[k] + ":") if pr else "") + k + "=" + d[k] for k in CLES if k in d)
    if jc: F.append((cur, etat, fin, jc, ("ancien", trace(anc, pref)) if ja else None))
    # « office=no », « craft=none »… disent l'absence d'activité : ce ne sont pas des preuves d'occupation (audit GPT de r5)
    occ = {k: t[k] for k in list(CLES) + OCC if t.get(k) and str(t[k]).strip().lower() not in NEGATIF}   # tout indice d'activité actuelle, y compris hors des catégories de l'app (office, craft…)
    if ja and ja != jc:   # ancienne activité d'un autre jeu que l'activité actuelle (ou seule) : fiche fermée, preuve de fermeture gardée
        k0 = next((k for k in CLES if k in anc and jeu_de({k: anc[k]})), next(iter(anc)))
        F.append((anc, "ferme:" + pref[k0], "", ja, ("actuel", ";".join(k + "=" + occ[k] for k in occ)) if occ else None))
    return F

class Pays:
    """Pays d'un point par sa position (contours précis, voir contours.py) ; pays possibles à moins de ~1 km d'un contour.
    Un pays peut avoir plusieurs contours (terre, eaux territoriales) : le point prend le pays de l'un quelconque d'entre eux."""
    def __init__(self, geojson, marge=0.01):
        G = json.load(open(geojson, encoding="utf-8")); self.codes = []; self.geoms = []; self.marge = marge
        for f in G["features"]:
            p = f.get("properties") or {}; c = p.get("iso") or p.get("ISO_A2_EH") or p.get("ISO_A2") or ""
            if not c or c == "-99": c = {"FRA": "FR", "NOR": "NO", "KOS": "XK"}.get(p.get("ADM0_A3", ""), "")
            if not c: continue
            g = shape(f["geometry"]); b = g.bounds
            if b[2] < -32 or b[0] > 46 or b[3] < 26 or b[1] > 73: continue   # Europe seulement
            self.codes.append(c); self.geoms.append(g)
        self.arbre = STRtree(self.geoms); self.prep = [prep(g) for g in self.geoms]; self.larges = [prep(g.buffer(marge)) for g in self.geoms]
    def de(self, lat, lng):
        pt = Point(lng, lat); dans = []; proches = []
        for k in self.arbre.query(pt.buffer(self.marge)):
            k = int(k)
            if self.prep[k].contains(pt): dans.append(self.codes[k])
            if self.larges[k].contains(pt): proches.append(self.codes[k])
        pays = sorted(set(dans))[0] if dans else ""; poss = sorted(set(proches))
        if not pays and len(poss) == 1: return poss[0], ""   # trait de côte grossier des contours : un seul pays à moins de ~1 km, aucun doute
        if not pays and not poss:   # îlot, jetée, estuaire : un seul pays à moins de ~5 km
            loin = sorted(set(self.codes[int(k)] for k in self.arbre.query(pt.buffer(5 * self.marge)) if self.geoms[int(k)].distance(pt) <= 5 * self.marge))
            if len(loin) == 1: return loin[0], ""
            return "", ",".join(loin)
        return pays, ("" if (len(poss) <= 1 and pays) else ",".join(poss))   # « pays_possibles » vide = aucun doute

def case_de(lat, lng, niv):
    pas = 0.5 / (2 ** (niv - 1)); return (niv, math.floor((lat + 90) / pas), math.floor((lng + 180) / pas))
def nom_case(c): return "c%d_%d_%d" % c
def bbox_case(c):
    pas = 0.5 / (2 ** (c[0] - 1)); return [round(c[2] * pas - 180, 6), round(c[1] * pas - 90, 6), round((c[2] + 1) * pas - 180, 6), round((c[1] + 1) * pas - 90, 6)]
def texte(lignes): return "\n".join(json.dumps(l, ensure_ascii=False, separators=(",", ":")) for l in lignes)

def decouper(lignes, seuil, niv=1, niv_max=8):
    """Découpage géographique seul : une case trop lourde est coupée en quatre, jamais par rubrique. Un objet n'est écrit que dans une case."""
    G = collections.defaultdict(list)
    for l in lignes: G[case_de(l[2], l[3], niv)].append(l)
    out = {}
    for c, L in G.items():
        if len(texte(L).encode()) + 700 > seuil and niv < niv_max and len(L) > 1: out.update(decouper(L, seuil, niv + 1, niv_max))   # 700 octets : en-tête du fichier
        else: out[c] = sorted(L, key=lambda l: (l[0][0], int(l[0][1:])))
    return out

def metres(a, b, c, d):
    x = math.sin(math.radians(c - a) / 2) ** 2 + math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.sin(math.radians(d - b) / 2) ** 2
    return 2 * 6371008.8 * math.asin(min(1, math.sqrt(x)))

def unites(H):
    """Unité numérotée d'un même ensemble (hébergement seulement) : nom numérique, au moins cinq voisins numériques de même type à 300 m RÉELS au plus,
    ET une preuve d'appartenance PROPRE AU SITE partagée avec eux. Règles (audit GPT d'INT-1) :
    - la marque n'est jamais une preuve ;
    - exploitant, site ou téléphone ne comptent que s'ils ne sont portés par aucun hébergement à plus de 2 km (sinon : chaîne, standard, site de groupe) ;
    - un voisin dont l'adresse complète contredit celle de l'objet ne compte pas, sauf si la preuve est l'adresse elle-même ;
    - sans preuve : fiche normale. Jamais de suppression."""
    def preuves(o):
        if "_p" in o: return o["_p"]
        t = o["t0"]; P = []
        if t.get("operator"): P.append("operator=" + t["operator"].strip().lower())
        w = (t.get("website") or t.get("contact:website") or "").strip().lower().rstrip("/")
        if w: P.append("site=" + re.sub(r"^https?://(www\.)?", "", w))
        ph = re.sub(r"\D", "", t.get("phone") or t.get("contact:phone") or "")[-9:]
        if len(ph) >= 8: P.append("tel=" + ph)
        o["_a"] = (t["addr:housenumber"] + " " + t["addr:street"] + " " + t.get("addr:postcode", "")).strip().lower() if t.get("addr:street") and t.get("addr:housenumber") else ""
        if o["_a"]: P.append("adr=" + o["_a"])
        o["_p"] = P; return P
    E = {}   # emprise de chaque preuve sur TOUS les hébergements : une preuve portée à plus de 2 km est générique
    for o in H:
        for p in preuves(o):
            e = E.get(p)
            if e is None: E[p] = [o["lat"], o["lng"], o["lat"], o["lng"]]
            else: e[0] = min(e[0], o["lat"]); e[1] = min(e[1], o["lng"]); e[2] = max(e[2], o["lat"]); e[3] = max(e[3], o["lng"])
    generique = lambda p: not p.startswith("adr=") and metres(E[p][0], E[p][1], E[p][2], E[p][3]) > 2000
    num = [o for o in H if NUMERIQUE.match(o["nom"])]; G = collections.defaultdict(list)
    for o in num: G[(o["type"], math.floor(o["lat"] * 200), math.floor(o["lng"] * 200))].append(o)   # cases de 0,005° (≥ 300 m jusqu'à 57° de latitude) ; la distance réelle décide
    bilan = collections.Counter()
    for o in num:
        pas = 1 if abs(o["lat"]) < 57 else (2 if abs(o["lat"]) < 74 else 6)
        V = [m for i in range(-1, 2) for j in range(-pas, pas + 1) for m in G.get((o["type"], math.floor(o["lat"] * 200) + i, math.floor(o["lng"] * 200) + j), ()) if m is not o and metres(o["lat"], o["lng"], m["lat"], m["lng"]) <= 300]
        if len(V) < 5: bilan["nom numérique isolé (moins de cinq voisins numériques à 300 m) : fiche normale"] += 1; continue
        P = preuves(o); commun = []; gen = 0
        for p in P:
            if generique(p): gen += 1; continue
            if sum(1 for m in V if p in preuves(m) and (p.startswith("adr=") or not (o["_a"] and m["_a"] and o["_a"] != m["_a"]))) >= 5: commun.append(p)
        if commun: o["unite"] = hashlib.md5(commun[0].encode()).hexdigest()[:10]; bilan["unité marquée (preuve : " + commun[0].split("=")[0] + ")"] += 1
        elif gen: bilan["cinq voisins numériques, preuve générique seulement (portée à plus de 2 km) : fiche normale"] += 1
        else: bilan["cinq voisins numériques mais aucune preuve commune : fiche normale"] += 1
    return bilan

def couverture(pays, couverts, tol=0.004):
    """Territoires réellement couverts par cette fabrication, pour distinguer « zone couverte sans résultat » et « zone non couverte » (audit GPT d'INT-2).
    Contours des pays couverts (terre et eaux territoriales), simplifiés puis élargis : un point d'un pays couvert n'est jamais déclaré hors couverture ;
    en contrepartie la couverture déborde d'environ 1 km au plus chez le voisin. Les enclaves étrangères (trous) ne sont pas retirées."""
    from shapely.ops import unary_union
    g = unary_union([pays.geoms[k] for k in range(len(pays.codes)) if pays.codes[k] in couverts])
    g = g.simplify(tol, preserve_topology=True).buffer(1.5 * tol).simplify(0.5 * tol, preserve_topology=True)
    polys = list(g.geoms) if g.geom_type == "MultiPolygon" else [g]
    return [[[round(x, 4), round(y, 4)] for x, y in q.exterior.coords] for q in polys if not q.is_empty]

def main(argv):
    out, geo, version = argv[0], argv[1], argv[2]; rest = argv[3:]; seuil = 300000; precedent = None; accepter = False; fichiers = []; couverts = None
    while rest:
        a = rest.pop(0)
        if a == "--seuil": seuil = int(rest.pop(0))
        elif a == "--precedent": precedent = rest.pop(0)
        elif a == "--accepter": accepter = True
        elif a == "--pays": couverts = set(rest.pop(0).upper().split(","))
        else: fichiers.append(a)
    R = []; P = lambda *a: (R.append(" ".join(str(x) for x in a)), print(*a, flush=True))
    aujourdhui = version[:10]; pays = Pays(geo)
    # 1. lecture et fusion déterministe : un objet présent dans plusieurs extraits est gardé une fois ; la version la plus récente l'emporte,
    #    puis la date, puis l'ordre des caractères. Le résultat ne dépend pas de l'ordre des fichiers.
    O = {}; par_extrait = {}; communs = 0
    for f in fichiers:
        n = 0
        for ligne in gzip.open(f, "rt", encoding="utf-8"):
            i, ver, maj, lat, lng, t = json.loads(ligne); n += 1; cle = (ver, maj, json.dumps(t, sort_keys=True, ensure_ascii=False))
            if i in O:
                communs += 1
                if cle <= O[i][0]: continue
            O[i] = (cle, ver, maj, lat, lng, t)
        par_extrait[os.path.basename(f)] = n
    P("# MAGOT-INTERNATIONAL-1 — INT-1, fabrication pilote OpenStreetMap, version", version); P("extraits :", par_extrait, "| objets distincts :", len(O), "| objets présents dans plusieurs extraits :", communs); P("")
    # 2. fermeture (avant tout filtre), jeu, nom, pays
    J = {"heb": [], "lieux": []}; C = collections.Counter(); ferm = collections.Counter()
    for i, (_, ver, maj, lat, lng, t) in O.items():
      F = lire_objet(i, ver, maj, lat, lng, t, aujourdhui)
      if not F: C["étiquette hors table de l'app : écarté"] += 1; continue
      if len(F) > 1: C["objet à deux fiches : activité actuelle ouverte dans un jeu, ancienne activité fermée dans l'autre"] += 1
      for act, etat, fin, jeu, autre in F:
        C[jeu + " : objets extraits"] += 1
        if etat: ferm[jeu + " " + etat] += 1
        nom = str(t.get("name") or "").strip() or (str(t.get("old_name") or "").strip() if etat else "")
        # ancienne activité d'un objet qui a une activité actuelle, de la table ou non (une banque dans un ancien restaurant) : seul son ancien nom
        # l'identifie. Elle ne prend jamais le nom de l'occupant actuel ; sans ancien nom elle est écartée comme non identifiable (audit GPT de r3).
        if autre and autre[0] == "actuel": nom = str(t.get("old_name") or "").strip()
        if not nom:
            C[jeu + (" : fermeture sans nom (non identifiable), écartée" if etat else " : sans nom, écarté")] += 1; continue
        p, pp = pays.de(lat, lng)
        if not p and not pp: C[jeu + " : hors des contours de pays (mer, hors Europe), gardé sans pays"] += 1
        # pays couverts par cette fabrication : un extrait national déborde sur ses voisins, dont il ne contient qu'une bande. Une fiche d'un pays
        # non couvert est écartée (elle ferait croire à une couverture) ; une fiche au pays incertain est gardée si un pays possible est couvert.
        if couverts is not None and (p or pp) and not ((p in couverts) or (set(pp.split(",")) & couverts)):
            C[jeu + " : pays non couvert par cette fabrication (bande frontalière d'un extrait), écarté"] += 1; continue
        typ = next((x for x in valeurs(act.get("tourism")) if x in HEB), "") if jeu == "heb" else ""
        tt = {k: act[k] for k in CLES if k in act}
        for k in ("cuisine", "stars", "wikidata", "heritage", "memorial", "opening_hours", "operator", "brand"):
            if t.get(k) and not (autre and autre[0] == "actuel"): tt[k] = t[k]   # les précisions de l'objet décrivent son activité actuelle, pas l'ancienne
        if autre and autre[1]: tt[autre[0]] = autre[1]
        # l'ancienne activité fermée ne reçoit jamais les coordonnées commerciales de l'activité actuelle (téléphone, site, exploitant) : elles serviraient
        # à un rapprochement faux. Elle garde l'adresse, qui est celle du bâtiment (audit GPT de r1).
        t0 = {k: v for k, v in t.items() if k.startswith("addr:")} if (autre and autre[0] == "actuel") else t
        J[jeu].append({"id": i, "nom": nom, "lat": lat, "lng": lng, "pays": p, "pp": pp, "t": tt, "t0": t0, "type": typ, "etat": etat, "fin": fin, "maj": maj, "ver": ver, "unite": ""})
        C[jeu + " : fiches écrites"] += 1
    # anciennes activités fermées d'objets occupés par autre chose : liste complète, pour contrôle sur la fabrication réelle
    AA = [(jeu, o["id"], o["nom"], o["t"].get("actuel", ""), o["etat"]) for jeu in J for o in J[jeu] if o["t"].get("actuel")]
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "anciennes-activites.txt"), "w", encoding="utf-8").write("jeu | id | nom (ancien nom OpenStreetMap) | occupant actuel | état\n" + "\n".join(" | ".join(x) for x in sorted(AA)) + "\n")
    C["ancienne activité fermée d'un objet occupé par autre chose, gardée sous son ancien nom"] = len(AA)
    bu = unites(J["heb"])
    for k in sorted(C): P(f"  {k} : {C[k]}")
    P("  fermetures gardées :", dict(sorted(ferm.items()))); P("  dates de fin futures (gardées ouvertes) :", sum(1 for j in J.values() for o in j if o["fin"] and not o["etat"]))
    P("  noms numériques, hébergement :", dict(bu)); P("")
    os.makedirs(os.path.join(out, "osm", version), exist_ok=True)
    if couverts:
        cv = couverture(pays, couverts); corps = json.dumps({"format": "magot-couverture/1", "base": "osm", "version": version, "pays": sorted(couverts), "polygones": cv}, separators=(",", ":"))
        open(os.path.join(out, "osm", version, "couverture.json"), "w").write(corps); P(f"  couverture : {len(cv)} contour(s), {sum(len(q) for q in cv)} points, {len(corps)//1000} ko"); P("")
    # 3. lignes, cases, fichiers
    man = {"format": "magot-manifeste/1", "base": "osm", "version": version, "attribution": ATTRIBUTION, "licence": LICENCE, "format_lignes": FORMAT, "champs": CHAMPS, "seuil_octets": seuil,
           "extraits": par_extrait, "pays_couverts": sorted(couverts) if couverts else None, "jeux": {}}
    for jeu, objs in J.items():
        L = []
        for o in objs:
            t = o["t0"]
            L.append([o["id"], o["nom"], o["lat"], o["lng"], o["pays"], o["pp"], o["t"], t.get("addr:housenumber", ""), t.get("addr:street") or t.get("addr:place") or "", t.get("addr:postcode", ""), t.get("addr:city", ""),
                      str(t.get("addr:country", "")).upper(), t.get("phone") or t.get("contact:phone") or "", t.get("website") or t.get("contact:website") or "", o["etat"], o["fin"], o["maj"], o["ver"], o["unite"]])
        cases = decouper(L, seuil); idx = []; tot = 0; d = os.path.join(out, "osm", version, jeu); os.makedirs(d, exist_ok=True)
        for c in sorted(cases):
            corps = json.dumps({"format": FORMAT, "base": "osm", "jeu": jeu, "case": nom_case(c), "version": version, "attribution": ATTRIBUTION, "licence": LICENCE, "champs": CHAMPS, "lignes": cases[c]}, ensure_ascii=False, separators=(",", ":")).encode()
            open(os.path.join(d, nom_case(c) + ".json"), "wb").write(corps); tot += len(corps)
            idx.append({"case": nom_case(c), "niveau": c[0], "bbox": bbox_case(c), "n": len(cases[c]), "octets": len(corps), "md5": hashlib.md5(corps).hexdigest(), "ids": hashlib.md5(",".join(l[0] for l in cases[c]).encode()).hexdigest()})
        json.dump({"format": "magot-index/1", "base": "osm", "jeu": jeu, "version": version, "cases": idx}, open(os.path.join(d, "index.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        pp = collections.Counter(l[4] or "(sans pays)" for l in L); oc = sorted(x["octets"] for x in idx); q = lambda p: oc[min(len(oc) - 1, int(p * len(oc)))] if oc else 0
        man["jeux"][jeu] = {"fiches": len(L), "cases": len(idx), "octets": tot, "par_pays": dict(sorted(pp.items())), "par_niveau": dict(sorted(collections.Counter(x["niveau"] for x in idx).items())),
                            "ids": sorted(l[0] for l in L) if os.environ.get("MAGOT_IDS") else None, "empreinte_ids": hashlib.md5(",".join(sorted(l[0] for l in L)).encode()).hexdigest()}
        P(f"== jeu « {jeu} » : {len(L)} fiches, {len(idx)} fichiers, {tot/1e6:.1f} Mo | par fichier : médiane {q(.5)//1000} ko, 90e centile {q(.9)//1000} ko, maximum {(oc[-1] if oc else 0)//1000} ko | fichiers au-dessus du seuil de {seuil//1000} ko : {sum(1 for o_ in oc if o_ > seuil)}")
        P("   cases par niveau (1 = 0,5° ; chaque niveau coupe en quatre) :", man["jeux"][jeu]["par_niveau"]); P("   fiches par pays :", man["jeux"][jeu]["par_pays"])
        P("   pays incertain (à moins de ~1 km d'un contour) :", sum(1 for l in L if l[5]), "| dont trois pays possibles ou plus :", sum(1 for l in L if l[5].count(",") >= 2), "| pays déclaré différent du pays calculé :", sum(1 for l in L if l[11] and l[4] and l[11] != l[4]))
        man["jeux"][jeu]["par_case"] = {x["case"]: [x["n"], x["ids"]] for x in idx}
    # 4. contrôle de mise à jour : par pays, par jeu, par case
    alertes = []
    if precedent:
        A = json.load(open(precedent, encoding="utf-8"))
        for jeu in man["jeux"]:
            a, b = A["jeux"].get(jeu, {}), man["jeux"][jeu]
            for p_, n in (a.get("par_pays") or {}).items():
                m = b["par_pays"].get(p_, 0)
                if n >= 50 and m < 0.9 * n: alertes.append(f"{jeu}, pays {p_} : {n} → {m} fiches (perte de plus de 10 %)")
            for c, (n, _) in (a.get("par_case") or {}).items():
                if c not in b["par_case"] and n >= 20 and not any(_meme_zone(k, c) for k in b["par_case"]): alertes.append(f"{jeu}, case {c} : {n} fiches, case disparue")   # une case coupée ou regroupée n'est pas une case disparue
                elif c in b["par_case"] and n >= 20 and b["par_case"][c][0] < 0.5 * n: alertes.append(f"{jeu}, case {c} : {n} → {b['par_case'][c][0]} fiches (perte de plus de 50 %)")
        P(""); P("== contrôle par rapport à la version", A.get("version"), ":", "aucun écart anormal" if not alertes else f"{len(alertes)} écart(s)")
        for a_ in alertes[:30]: P("   ALERTE", a_)
    json.dump(man, open(os.path.join(out, "osm", version, "manifeste.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(out, "osm", version, "rapport.txt"), "w", encoding="utf-8").write("\n".join(R) + "\n")
    if alertes and not accepter:
        print("DÉPÔT REFUSÉ : écarts anormaux (relancer avec --accepter après examen)"); sys.exit(3)
    # la version en service est désignée par un seul fichier : revenir en arrière = y remettre l'ancienne version
    json.dump({"format": "magot-service/1", "base": "osm", "version": version}, open(os.path.join(out, "osm", "en-service.json"), "w", encoding="utf-8"))

def _meme_zone(a, b):
    """Vrai si les cases a et b se recouvrent (l'une contient l'autre) : une case coupée ou regroupée n'est pas une case disparue."""
    def bb(n): niv, r, c = (int(x) for x in n[1:].split("_")); return bbox_case((niv, r, c))
    A, B = bb(a), bb(b); return A[0] < B[2] and B[0] < A[2] and A[1] < B[3] and B[1] < A[3]

if __name__ == "__main__": main(sys.argv[1:])
