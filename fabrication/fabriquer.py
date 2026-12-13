#!/usr/bin/env python3
# MAGOT-INTERNATIONAL-1, INT-1 — fabrication pilote de la base OpenStreetMap de Magot : hébergements (jeu « heb ») et lieux d'Explore (jeu « lieux »).
# Données © contributeurs OpenStreetMap, licence ODbL. Aucune décision métier : ni doublon, ni catégorie, ni affichage. Le moteur de l'app décide.
# Usage : python3 fabriquer.py <dossier de sortie> <pays.geojson> <version> [--seuil OCTETS] [--precedent manifeste.json] [--accepter] <extrait1.jsonl.gz> …
import gzip, hashlib, json, math, os, re, sys, collections
from shapely.geometry import shape, Point
from shapely.strtree import STRtree
from shapely.prepared import prep

ICI = os.path.dirname(os.path.abspath(__file__)); T = json.load(open(os.path.join(ICI, "tab-osm.json"), encoding="utf-8"))
CLES, PREF, HEB, SUP = T["cles"], T["prefixes_fermeture"], set(T["heb"]), set(T["supermarche"]); TAB = {k: set(v) for k, v in T["tab"].items()}
CHAMPS = ["id", "nom", "lat", "lng", "pays", "pays_possibles", "t", "num", "rue", "cp", "ville", "pays_declare", "tel", "site", "etat", "fin", "maj", "version", "unite"]
FORMAT = "magot-lieux/1"; ATTRIBUTION = "© contributeurs OpenStreetMap"; LICENCE = "ODbL 1.0 — https://opendatacommons.org/licenses/odbl/1-0/"
NUMERIQUE = re.compile(r"^[0-9][0-9 \-–/]*$")

def valeurs(v): return [x.strip() for x in str(v or "").split(";") if x.strip()]

def lire_objet(i, ver, maj, lat, lng, t, aujourdhui):
    """Étiquettes d'activité (en cours ou fermées), fermeture, jeu. La fermeture est lue AVANT tout filtre de catégorie ou de nom."""
    act = {}; etat = ""
    for k in CLES:
        if t.get(k): act[k] = t[k]
    for p in PREF:   # forme fermée : « disused:tourism=hotel » sans « tourism=hotel »
        for k in CLES:
            v = t.get(p + ":" + k)
            if v and k not in act: act[k] = v; etat = etat or ("ferme:" + p)
    if not etat:
        if t.get("disused") == "yes" or t.get("abandoned") == "yes": etat = "ferme:marque"
        elif re.match(r"^\s*(closed|off)\s*$", str(t.get("opening_hours", "")), re.I): etat = "ferme:horaires"
    fin = str(t.get("end_date", "")).strip(); fin_ok = bool(re.match(r"^\d{4}(-\d{2}(-\d{2})?)?$", fin))
    if not etat and fin_ok and fin <= aujourdhui[:len(fin)]: etat = "ferme:date"
    heb = any(x in HEB for x in valeurs(act.get("tourism")))
    lieu = (not heb) and (any(x in TAB[k] for k in CLES for x in valeurs(act.get(k))) or any(x in SUP for x in valeurs(act.get("shop"))))
    return act, etat, (fin if fin_ok else ""), ("heb" if heb else ("lieux" if lieu else ""))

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

def unites(H):
    """Unité numérotée d'un même ensemble (hébergement seulement) : nom numérique, au moins cinq voisins numériques de même type dans 300 m,
    ET une preuve d'appartenance partagée avec eux (même exploitant, même marque, même site, même téléphone ou même adresse). Sans preuve : fiche normale."""
    num = [o for o in H if NUMERIQUE.match(o["nom"])]; G = collections.defaultdict(list)
    for o in num: G[(o["type"], int(o["lat"] * 300), int(o["lng"] * 300))].append(o)
    def preuves(o):
        t = o["t0"]; P = []
        for k in ("operator", "brand"):
            if t.get(k): P.append(k + "=" + t[k].strip().lower())
        w = (t.get("website") or t.get("contact:website") or "").strip().lower().rstrip("/")
        if w: P.append("site=" + re.sub(r"^https?://(www\.)?", "", w))
        ph = re.sub(r"\D", "", t.get("phone") or t.get("contact:phone") or "")[-9:]
        if len(ph) >= 8: P.append("tel=" + ph)
        if t.get("addr:street") and t.get("addr:housenumber"): P.append("adr=" + (t["addr:housenumber"] + " " + t["addr:street"]).strip().lower())
        return P
    bilan = collections.Counter()
    for o in num:
        V = [m for i in (-1, 0, 1) for j in (-1, 0, 1) for m in G.get((o["type"], int(o["lat"] * 300) + i, int(o["lng"] * 300) + j), ()) if m is not o and abs(m["lat"] - o["lat"]) < 0.0027 and abs(m["lng"] - o["lng"]) < 0.0045]
        if len(V) < 5: bilan["nom numérique isolé : fiche normale"] += 1; continue
        P = preuves(o); commun = [p for p in P if sum(1 for m in V if p in preuves(m)) >= 5]
        if commun: o["unite"] = hashlib.md5(commun[0].encode()).hexdigest()[:10]; bilan["unité marquée (preuve : " + commun[0].split("=")[0] + ")"] += 1
        else: bilan["cinq voisins numériques mais aucune preuve commune : fiche normale"] += 1
    return bilan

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
        act, etat, fin, jeu = lire_objet(i, ver, maj, lat, lng, t, aujourdhui)
        if not jeu: C["étiquette hors table de l'app : écarté"] += 1; continue
        C[jeu + " : objets extraits"] += 1
        if etat: ferm[jeu + " " + etat] += 1
        nom = str(t.get("name") or "").strip() or (str(t.get("old_name") or "").strip() if etat else "")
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
        for k in ("cuisine", "stars", "wikidata", "memorial", "opening_hours", "operator", "brand"):
            if t.get(k): tt[k] = t[k]
        J[jeu].append({"id": i, "nom": nom, "lat": lat, "lng": lng, "pays": p, "pp": pp, "t": tt, "t0": t, "type": typ, "etat": etat, "fin": fin, "maj": maj, "ver": ver, "unite": ""})
        C[jeu + " : fiches écrites"] += 1
    bu = unites(J["heb"])
    for k in sorted(C): P(f"  {k} : {C[k]}")
    P("  fermetures gardées :", dict(sorted(ferm.items()))); P("  dates de fin futures (gardées ouvertes) :", sum(1 for j in J.values() for o in j if o["fin"] and not o["etat"]))
    P("  noms numériques, hébergement :", dict(bu)); P("")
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
