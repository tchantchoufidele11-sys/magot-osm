#!/usr/bin/env python3
# MAGOT-OSM — mesure pour Explore : volumes par clé et valeur, part nommée, cases de 0,5°, résultats par rayon.
# Usage : python3 m0-explore.py <sortie.txt> <cases.csv> <pays1.json.gz> [<pays2.json.gz> …]
import gzip, json, math, sys, collections
out, csv, fichiers = sys.argv[1], sys.argv[2], sys.argv[3:]
S = []; P = lambda *a: S.append(" ".join(str(x) for x in a))
# familles de MESURE (approximatives : la correspondance réelle avec les rubriques et les exclusions de l'app est à cadrer)
EXCLUS_SHOP = {"hairdresser", "beauty", "car", "car_repair", "car_parts", "funeral_directors", "weapons", "massage", "tattoo", "estate_agent", "laundry", "dry_cleaning", "storage_rental", "motorcycle", "tyres", "copyshop", "money_lender", "pawnbroker", "bookmaker", "lottery", "e-cigarette", "hearing_aids", "medical_supply", "optician", "trade", "doityourself", "hardware", "kitchen", "bathroom_furnishing", "electrical", "agrarian", "gas", "fuel", "truck", "caravan", "boat", "rental", "printing", "insurance", "travel_agency", "mobile_phone", "telecommunication", "computer", "electronics", "appliance", "funeral", "locksmith", "glaziery", "paint", "flooring", "tiles", "security", "pest_control", "cannabis", "erotic", "hifi", "vacuum_cleaner", "sewing", "dairy_kitchen", "outpost", "wholesale", "cash_and_carry", "pet_grooming", "tanning"}
def famille(k, v):
    if k == "amenity":
        if v in ("restaurant", "food_court"): return "restaurants"
        if v == "fast_food": return "restauration rapide"
        if v in ("cafe", "ice_cream"): return "cafés et pâtisseries"
        if v in ("bar", "pub", "biergarten", "nightclub"): return "bars"
        if v == "place_of_worship": return "lieux de culte"
        if v == "casino": return "loisirs"
        return "culture"
    if k == "shop":
        if v in EXCLUS_SHOP: return "commerces exclus (liste de Loïc, élargie)"
        if v in ("supermarket", "convenience"): return "courses"
        if v in ("bakery", "pastry", "confectionery", "chocolate", "tea", "coffee"): return "cafés et pâtisseries"
        return "boutiques"
    if k == "tourism":
        if v in ("zoo", "theme_park", "aquarium"): return "loisirs"
        if v in ("viewpoint", "picnic_site"): return "nature"
        if v == "information": return "information touristique"
        return "culture"
    if k == "historic": return "culture (historic)"
    if k == "leisure": return "nature" if v in ("park", "garden", "nature_reserve", "bird_hide", "dog_park") else ("aires de jeux" if v == "playground" else "loisirs")
    return "nature"
O = {}; communs = 0; par = {}
for f in fichiers:
    d = json.load(gzip.open(f, "rt", encoding="utf-8")); par[d["pays"]] = len(d["lignes"])
    for l in d["lignes"]:
        if l[0] in O: communs += 1; continue
        O[l[0]] = l
L = list(O.values()); N = len(L); del O
P("# MAGOT-OSM — mesure pour Explore (lieux OpenStreetMap)"); P("extraits :", par, "| objets distincts :", N, "| présents dans plusieurs extraits :", communs); P("")
nomme = lambda l: bool(l[1]); ok = lambda l: bool(l[1]) and not l[9] and not l[10]
P("== par famille de mesure : extraits / nommés / exploitables (nommés, non fermés, pas un hébergement)")
F = collections.defaultdict(lambda: [0, 0, 0])
for l in L:
    x = F[famille(l[4], l[5])]; x[0] += 1; x[1] += nomme(l); x[2] += ok(l)
for g, x in sorted(F.items(), key=lambda t: -t[1][0]): P(f"  {g:45} {x[0]:8} / {x[1]:8} / {x[2]:8}  ({100*x[2]/x[0]:.0f} %)")
P(f"  {'TOTAL':45} {N:8} / {sum(1 for l in L if nomme(l)):8} / {sum(1 for l in L if ok(l)):8}")
P(""); P("== fermés :", sum(1 for l in L if l[9]), "| dont par préfixe :", dict(collections.Counter(l[9] for l in L if l[9]).most_common(8)), "| aussi hébergement :", sum(1 for l in L if l[10]))
P(""); P("== cinquante valeurs les plus fréquentes (clé=valeur : extraits / nommés)")
V = collections.defaultdict(lambda: [0, 0])
for l in L: x = V[l[4] + "=" + l[5]]; x[0] += 1; x[1] += nomme(l)
for k, x in sorted(V.items(), key=lambda t: -t[1][0])[:50]: P(f"  {k:38} {x[0]:8} / {x[1]:8}")
P(f"  valeurs distinctes : {len(V)}")
P(""); P("== colonnes (objets exploitables) : adresse %.0f %%, téléphone %.0f %%, site %.0f %%" % tuple(100 * sum(1 for l in L if ok(l) and l[i]) / max(1, sum(1 for l in L if ok(l))) for i in (6, 7, 8)))
P("  année de dernière modification :", dict(sorted(collections.Counter(l[11] for l in L if l[11]).items())))
E = [l for l in L if ok(l) and not famille(l[4], l[5]).startswith(("commerces exclus", "information"))]
P(""); P(f"== lieux retenus pour la suite de la mesure (exploitables, hors commerces exclus et information) : {len(E)}")
OCT = 150   # octets par ligne au format complet (estimation : 129 mesurés pour l'Hébergement, plus la rubrique)
def case(lat, lng, pas=0.5): return (math.floor((lat + 90) / pas), math.floor((lng + 180) / pas))
G = collections.Counter(case(l[2], l[3]) for l in E); nb = sorted(G.values()); q = lambda a, p: a[min(len(a) - 1, int(p * len(a)))]
P(f"== grille de 0,5° : {len(G)} cases | lieux par case : médiane {q(nb,.5)}, 90e centile {q(nb,.9)}, 99e centile {q(nb,.99)}, maximum {nb[-1]}")
P(f"  poids estimé ({OCT} octets par ligne) : médiane {q(nb,.5)*OCT//1000} ko, 90e centile {q(nb,.9)*OCT//1000} ko, maximum {nb[-1]*OCT//1000} ko | cases de plus de 1 Mo : {sum(1 for n in nb if n*OCT > 1e6)} | de plus de 5 Mo : {sum(1 for n in nb if n*OCT > 5e6)}")
for pas in (0.25, 0.125):
    g = sorted(collections.Counter(case(l[2], l[3], pas) for l in E).values()); P(f"  grille de {pas}° : {len(g)} cases | maximum {g[-1]} lieux ({g[-1]*OCT//1000} ko) | cases de plus de 1 Mo : {sum(1 for n in g if n*OCT > 1e6)}")
P("  quinze cases de 0,5° les plus denses (coin sud-ouest ; lieux ; un nom) :")
ex = {}
for l in E:
    k = case(l[2], l[3])
    if k not in ex and l[4] == "tourism" and l[5] == "museum": ex[k] = l[1]
for k, n in G.most_common(15): P(f"    lat {k[0]*0.5-90:6.1f} lng {k[1]*0.5-180:6.1f} : {n:7} lieux, {n*OCT//1000:6} ko — {ex.get(k, '')}")
with open(csv, "w", encoding="utf-8") as f:
    f.write("ligne,colonne,lat_sud,lng_ouest,lieux\n")
    for k, n in sorted(G.items()): f.write(f"{k[0]},{k[1]},{k[0]*0.5-90},{k[1]*0.5-180},{n}\n")
def hav(a, b, c, d):
    p = math.pi / 180; x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))
H = collections.defaultdict(list)
for l in E: H[case(l[2], l[3], 0.05)].append((l[2], l[3], famille(l[4], l[5])))
def autour(la, lo, km):
    dla = km / 111.0; dlo = km / (111.0 * max(0.05, math.cos(la * math.pi / 180))); c = collections.Counter()
    for i in range(math.floor((la - dla + 90) / 0.05), math.floor((la + dla + 90) / 0.05) + 1):
        for j in range(math.floor((lo - dlo + 180) / 0.05), math.floor((lo + dlo + 180) / 0.05) + 1):
            for a, b, fa in H.get((i, j), ()):
                if hav(la, lo, a, b) <= km: c["tous"] += 1; c[fa] += 1
    return c
resto = sorted((l for l in E if l[4] == "amenity" and l[5] == "restaurant"), key=lambda l: l[0]); cent = resto[::max(1, len(resto) // 1500)]
P(""); P(f"== lieux autour d'un centre ({len(cent)} centres = des restaurants pris régulièrement ; donc là où il y a de la vie)")
fam = sorted(set(famille(l[4], l[5]) for l in E))
for km in (1, 5, 10, 20):
    R = [autour(l[2], l[3], km) for l in cent]; v = sorted(r["tous"] for r in R)
    P(f"  {km:2} km, toutes familles : médiane {q(v,.5)}, 90e centile {q(v,.9)}, maximum {v[-1]} | au-dessus de 400 : {100*sum(1 for x in v if x > 400)/len(v):.0f} %")
    for g in fam:
        w = sorted(r[g] for r in R); P(f"       {g:28} médiane {q(w,.5):6}, 90e centile {q(w,.9):6}, maximum {w[-1]:7} | au-dessus de 400 : {100*sum(1 for x in w if x > 400)/len(w):.0f} %")
open(out, "w", encoding="utf-8").write("\n".join(S) + "\n"); print("\n".join(S))
