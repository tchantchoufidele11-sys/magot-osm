#!/usr/bin/env python3
# MAGOT-OSM-1 — mesure M0 : volumes réels, cases de 0,5°, résultats par rayon et par groupe de catégories, fermetures, frontières.
# Usage : python3 m0.py <sortie.txt> <cases.csv> <pays1.json> [<pays2.json> …]     (fichiers écrits par extraire.py, ou partitions magot-osm-heb/1)
import json, math, sys, collections, random, statistics
random.seed(1)
out, csv, fichiers = sys.argv[1], sys.argv[2], sys.argv[3:]
S = []; P = lambda *a: S.append(" ".join(str(x) for x in a))
GROUPES = {"hotel": ["hotel", "motel"], "bnb": ["guest_house"], "gite": ["chalet", "apartment"], "camping": ["camp_site", "caravan_site"], "autre": ["hostel"], "refuges (proposés)": ["alpine_hut", "wilderness_hut"]}
GR = {t: g for g, T in GROUPES.items() for t in T}
O = {}; conflits = collections.Counter(); communs = 0; parPays = {}
for f in fichiers:
    d = json.load(open(f, encoding="utf-8")); C = d["champs"]; nom = d.get("pays") or d.get("partition") or f
    parPays[nom] = collections.Counter()
    for l in d["lignes"]:
        o = dict(zip(C, l)); o.setdefault("maj", ""); o.setdefault("fin", ""); o["_ext"] = {nom}
        parPays[nom]["objets"] += 1; parPays[nom][o["tourism"]] += 1
        if not str(o["nom"]).strip(): parPays[nom]["sans nom"] += 1
        if o["etat"]: parPays[nom]["fermés"] += 1
        a = O.get(o["id"])
        if not a: O[o["id"]] = o; continue
        communs += 1; a["_ext"] |= o["_ext"]
        # fusion déterministe, indépendante de l'ordre des fichiers : la valeur renseignée l'emporte ; deux valeurs différentes : la fiche
        # modifiée le plus récemment, puis la plus petite valeur (ordre des caractères)
        for k in C:
            if k == "id" or a.get(k) == o.get(k): continue
            x, y = a.get(k), o.get(k)
            if x in ("", None): a[k] = y; conflits[k + " : renseigné d'un seul côté"] += 1
            elif y in ("", None): conflits[k + " : renseigné d'un seul côté"] += 1
            else: conflits[k + " : deux valeurs"] += 1; a[k] = y if (str(o.get("maj")), str(y)) > (str(a.get("maj")), str(x)) and str(o.get("maj")) != str(a.get("maj")) else min(str(x), str(y)) if str(o.get("maj")) == str(a.get("maj")) else x
L = list(O.values()); N = len(L)
P("# MAGOT-OSM-1 — mesure M0"); P("fichiers :", ", ".join(fichiers)); P("")
P("== par extrait")
for n, c in parPays.items(): P(f"  {n} : {c['objets']} objets | sans nom {c['sans nom']} | fermés {c['fermés']} | " + ", ".join(f"{t} {c[t]}" for t in GR if c[t]))
P(f"objets distincts après fusion : {N} | objets présents dans plusieurs extraits : {communs} | écarts à la fusion : {dict(conflits)}")
expl = [o for o in L if str(o["nom"]).strip() and not o["etat"]]
P(""); P("== objets extraits / fiches exploitables (nommées, non fermées)")
P(f"  extraits {N} | sans nom {sum(1 for o in L if not str(o['nom']).strip())} ({100*sum(1 for o in L if not str(o['nom']).strip())/N:.1f} %) | fermés {sum(1 for o in L if o['etat'])} | exploitables {len(expl)} ({100*len(expl)/N:.1f} %)")
for g, T in GROUPES.items():
    a = [o for o in L if o["tourism"] in T]; e = [o for o in a if str(o["nom"]).strip() and not o["etat"]]
    P(f"  {g:20} extraits {len(a):7} | exploitables {len(e):7}" + (f" ({100*len(e)/len(a):.0f} %)" if a else ""))
P(""); P("== fermetures")
P("  nature :", dict(collections.Counter(o["etat"] for o in L if o["etat"]).most_common()))
P("  date de fin (end_date) renseignée :", sum(1 for o in L if o["fin"]), "| dont future (après 2026-12-13) :", sum(1 for o in L if str(o["fin"])[:10] > "2026-12-13"))
P(""); P("== colonnes remplies (objets extraits)")
for c in ("nom", "adresse", "cp", "pays", "tel", "site", "stars", "wikidata", "maj"):
    k = sum(1 for o in L if str(o.get(c, "")).strip()); P(f"  {c:9} {k:7} ({100*k/N:.0f} %)")
P("  origine (n point, w contour, r relation) :", dict(collections.Counter(o["id"][0] for o in L)))
P("  année de dernière modification :", dict(sorted(collections.Counter(str(o["maj"])[:4] for o in L if o["maj"]).items())))

def ligne(o): return [o["id"], o["nom"], o["lat"], o["lng"], o["tourism"], o["adresse"], o["cp"], o["pays"], o["tel"], o["site"], o["stars"], o["etat"], o["wikidata"], o["maj"]]
def octets(ls): return sum(len(json.dumps(ligne(o), ensure_ascii=False, separators=(",", ":")).encode()) + 1 for o in ls)
def case(lat, lng, pas=0.5): return (math.floor((lat + 90) / pas), math.floor((lng + 180) / pas))
tot = octets(L); P(""); P(f"== poids : {tot} octets pour {N} lignes ({tot/N:.0f} octets par ligne, colonne maj comprise)")
G = collections.defaultdict(list)
for o in L: G[case(o["lat"], o["lng"])].append(o)
T = sorted(((len(v), octets(v), k) for k, v in G.items()), reverse=True); nb = [t[0] for t in T]; oc = [t[1] for t in T]
q = lambda a, p: sorted(a)[min(len(a) - 1, int(p * len(a)))]
P(""); P("== grille de 0,5° (identifiant de case : ligne = (lat + 90) × 2, colonne = (lng + 180) × 2)")
P(f"  cases non vides : {len(T)} | lignes par case : médiane {q(nb,.5)}, 90e centile {q(nb,.9)}, 99e centile {q(nb,.99)}, maximum {max(nb)}")
P(f"  octets par case : médiane {q(oc,.5)}, 90e centile {q(oc,.9)}, 99e centile {q(oc,.99)}, maximum {max(oc)}")
P(f"  cases de plus de 100 ko : {sum(1 for o in oc if o > 1e5)} | de plus de 250 ko : {sum(1 for o in oc if o > 2.5e5)} | de plus de 500 ko : {sum(1 for o in oc if o > 5e5)} | de plus de 1 Mo : {sum(1 for o in oc if o > 1e6)}")
P("  vingt cases les plus denses (coin sud-ouest ; lignes ; ko ; un nom de la case) :")
for n, o, k in T[:20]:
    ex = next((x["nom"] for x in G[k] if x["tourism"] == "hotel" and x["nom"]), ""); P(f"    lat {k[0]*0.5-90:6.1f} lng {k[1]*0.5-180:6.1f} : {n:6} lignes, {o/1000:7.0f} ko — {ex}")
with open(csv, "w", encoding="utf-8") as f:
    f.write("ligne,colonne,lat_sud,lng_ouest,lignes,octets\n")
    for n, o, k in sorted(T, key=lambda t: t[2]): f.write(f"{k[0]},{k[1]},{k[0]*0.5-90},{k[1]*0.5-180},{n},{o}\n")

def hav(a, b, c, d):
    p = math.pi / 180; x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))
H = collections.defaultdict(list)
for o in L: H[case(o["lat"], o["lng"], 0.1)].append(o)
def autour(la, lo, km):
    dla = km / 111.0; dlo = km / (111.0 * max(0.05, math.cos(la * math.pi / 180))); c = collections.Counter()
    for i in range(math.floor((la - dla + 90) / 0.1), math.floor((la + dla + 90) / 0.1) + 1):
        for j in range(math.floor((lo - dlo + 180) / 0.1), math.floor((lo + dlo + 180) / 0.1) + 1):
            for o in H.get((i, j), ()):
                if hav(la, lo, o["lat"], o["lng"]) <= km: c["tous"] += 1; c[GR.get(o["tourism"], "?")] += 1; c["x:" + GR.get(o["tourism"], "?")] += (1 if str(o["nom"]).strip() and not o["etat"] else 0)
    return c
pas = max(1, N // 2500); cent = sorted(L, key=lambda o: o["id"])[::pas]
P(""); P(f"== résultats autour d'un centre ({len(cent)} centres = 1 hébergement sur {pas} ; les bords des extraits sous-comptent)")
for km in (1, 10, 50, 150):
    R = [(autour(o["lat"], o["lng"], km), o) for o in cent]; v = [r[0]["tous"] for r in R]; mx = max(R, key=lambda r: r[0]["tous"])
    P(f"  {km:3} km, toutes catégories : médiane {q(v,.5)}, 90e centile {q(v,.9)}, maximum {mx[0]['tous']} (autour de « {mx[1]['nom']} », {mx[1]['lat']:.3f}, {mx[1]['lng']:.3f}) | au-dessus de 400 : {100*sum(1 for x in v if x > 400)/len(v):.2f} %")
    gp = [max(r[0][g] for g in GROUPES) for r in R]; P(f"         par groupe interrogé (le plus chargé des groupes) : maximum {max(gp)} | centres dont un groupe dépasse 400 : {100*sum(1 for x in gp if x > 400)/len(gp):.2f} %")
    for g in GROUPES:
        w = [r[0][g] for r in R]; P(f"           {g:20} médiane {q(w,.5):6}, 90e centile {q(w,.9):6}, maximum {max(w):6} | au-dessus de 400 : {100*sum(1 for x in w if x > 400)/len(w):.2f} % | maximum exploitable {max(r[0]['x:'+g] for r in R)}")

def touchees(la, lo, km, pas=0.5):
    dla = km / 111.0; n = 0
    for i in range(math.floor((la - dla) / pas), math.floor((la + dla) / pas) + 1):
        y = min(max(la, i * pas), (i + 1) * pas); dy = (la - y) * 111.0
        if abs(dy) > km: continue
        r = math.sqrt(max(0, km * km - dy * dy)); cmin = min(math.cos(i * pas * math.pi / 180), math.cos((i + 1) * pas * math.pi / 180))
        dlo = r / (111.0 * max(cmin, 1e-6)); n += math.floor((lo + dlo) / pas) - math.floor((lo - dlo) / pas) + 1
    return n
P(""); P("== géométrie : cases de 0,5° touchées par une recherche, moyenne / maximum (4 000 centres au hasard par latitude ; longitudes négatives et positives)")
P("  latitude |   1 km |  10 km |  50 km | 150 km")
for la0 in (36, 43, 47, 50, 55, 60, 65, 70):
    row = []
    for km in (1, 10, 50, 150):
        v = [touchees(la0 + random.random() * 0.5, random.choice((-9, -0.25, 2, 25)) + random.random() * 0.5, km) for _ in range(4000)]; row.append(f"{statistics.mean(v):5.1f}/{max(v):3}")
    P(f"  {la0:5}°   | " + " | ".join(row))
open(out, "w", encoding="utf-8").write("\n".join(S) + "\n"); print("\n".join(S))
