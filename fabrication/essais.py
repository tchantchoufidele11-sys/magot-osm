#!/usr/bin/env python3
# MAGOT-INTERNATIONAL-1, INT-1 — banc de la fabrication : données fabriquées à la main, aucun réseau. Usage : python3 essais.py [dossier de travail]
import gzip, hashlib, json, os, shutil, subprocess, sys, tempfile
ICI = os.path.dirname(os.path.abspath(__file__)); W = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(); os.makedirs(W, exist_ok=True)
ok = n = 0
def t(cle, titre, cond, detail=""):
    global ok, n; n += 1; ok += bool(cond); print(("OK    " if cond else "ECHEC ") + cle + " — " + titre + ("" if cond else "  " + str(detail)[:600]))
def nd(i, lat, lon, tags, v=1, d="2026-01-02"):
    return f' <node id="{i}" lat="{lat}" lon="{lon}" version="{v}" timestamp="{d}T00:00:00Z">' + "".join(f'<tag k="{k}" v="{x}"/>' for k, x in tags.items()) + "</node>\n"
def osm(corps): return "<?xml version='1.0' encoding='UTF-8'?>\n<osm version=\"0.6\" generator=\"essai\">\n" + corps + "</osm>\n"
A = ""
A += nd(1, 50.1, 1.8, {"tourism": "hotel", "name": "Hôtel Un", "addr:housenumber": "10 bis", "addr:street": "Rue Victor Hugo", "addr:postcode": "80100", "stars": "3"})
A += nd(2, 50.11, 1.81, {"disused:tourism": "hotel", "name": "Hôtel Fermé"})                                   # forme fermée seule, sans tourism=hotel
A += nd(3, 50.12, 1.82, {"disused:amenity": "restaurant", "old_name": "Ancien Resto"})                        # fermé, identifiable par son ancien nom
A += nd(33, 50.121, 1.821, {"abandoned:amenity": "cafe"})                                                     # fermé, non identifiable
A += nd(4, 50.13, 1.83, {"amenity": "restaurant", "name": "Le 1066"}) + nd(5, 50.131, 1.831, {"amenity": "restaurant", "name": "404"})
for k in range(6): A += nd(10 + k, 50.2 + k * 0.00009, 1.7, {"tourism": "hotel", "name": str(k + 1)})          # six hôtels numériques à 10 m, sans preuve commune
for k in range(7): A += nd(20 + k, 50.3 + k * 0.00009, 1.7, {"tourism": "apartment", "name": str(4700 + k), "operator": "Parc des Essais"})   # sept logements d'un même exploitant
A += nd(30, 50.14, 1.84, {"shop": "hairdresser", "name": "Coiffure"}) + nd(31, 50.141, 1.841, {"shop": "supermarket", "name": "Super U"})
A += nd(32, 50.142, 1.842, {"amenity": "restaurant;bar", "name": "Deux Activités"}) + nd(37, 50.143, 1.843, {"amenity": "public_bath", "name": "Bains"})
A += nd(34, 50.15, 1.85, {"tourism": "hotel", "amenity": "restaurant", "name": "Hôtel Restaurant"})
A += nd(35, 50.16, 1.86, {"amenity": "restaurant", "name": "Ferme Bientôt", "end_date": "2027-06-30"}) + nd(36, 50.161, 1.861, {"amenity": "restaurant", "name": "A Fermé", "end_date": "2025-06"})
A += nd(40, 50.0, 2.0005, {"amenity": "cafe", "name": "Café Frontière"}) + nd(41, 50.9995, 2.0005, {"amenity": "cafe", "name": "Café Trois Pays"})
A += nd(43, 50.3, -1.004, {"amenity": "cafe", "name": "Café du Port"}) + nd(44, 50.3, -1.03, {"amenity": "cafe", "name": "Café de la Jetée"}) + nd(45, 52.0, 1.0, {"amenity": "cafe", "name": "Café Voisin Lointain"}) + nd(46, 51.004, 1.0, {"amenity": "cafe", "name": "Café Voisin Proche"})
A += nd(42, 50.4, 1.2, {"amenity": "bar", "name": "Bar Déclaré", "addr:country": "be"})
A += nd(50, 50.5, 1.5, {"amenity": "pub", "name": "Pub Limite"}) + nd(51, 50.2, -0.3, {"tourism": "museum", "name": "Musée Ouest"}) + nd(52, 50.6, 1.6, {"amenity": "restaurant"})
A += nd(61, 50.7, 1.1, {}) + nd(62, 50.701, 1.1, {}) + nd(63, 50.701, 1.102, {}) + nd(64, 50.7, 1.102, {}) + nd(71, 50.8, 1.3, {}) + nd(72, 50.804, 1.304, {})
A += ' <way id="100" version="1" timestamp="2026-03-04T00:00:00Z"><nd ref="61"/><nd ref="62"/><nd ref="63"/><nd ref="64"/><nd ref="61"/><tag k="tourism" v="guest_house"/><tag k="name" v="Maison Contour"/></way>\n'
A += ' <way id="101" version="1" timestamp="2024-01-01T00:00:00Z"><nd ref="71"/><nd ref="72"/></way>\n'
A += ' <relation id="200" version="1" timestamp="2026-06-07T00:00:00Z"><member type="way" ref="101" role="outer"/><tag k="type" v="multipolygon"/><tag k="tourism" v="museum"/><tag k="name" v="Musée Relation"/></relation>\n'
# --- audit GPT d'INT-1 : activité actuelle et ancienne activité fermée
A += nd(300, 49.2, 0.2, {"amenity": "restaurant", "disused:tourism": "hotel", "name": "Chez Paul", "old_name": "Hôtel du Nord", "cuisine": "french", "phone": "0123456789", "website": "https://paul.example", "operator": "SARL Paul", "addr:housenumber": "3", "addr:street": "Rue du Nord", "addr:postcode": "80000", "addr:city": "Essai"})
A += nd(301, 49.21, 0.2, {"tourism": "hotel", "disused:amenity": "restaurant", "name": "Hôtel du Lac", "old_name": "La Table du Lac"}) + nd(302, 49.22, 0.2, {"amenity": "cafe", "disused:shop": "bakery", "name": "Café Neuf"})
A += nd(303, 49.23, 0.2, {"amenity": "restaurant", "disused:tourism": "hotel", "disused": "yes", "name": "Tout Fermé"}) + nd(304, 49.24, 0.2, {"amenity": "cafe", "disused:amenity": "restaurant", "name": "Café Ex-Resto"})
A += nd(305, 49.26, 0.2, {"amenity": "bank", "disused:amenity": "restaurant", "name": "Banque X", "phone": "0199999999", "website": "https://banque.example"})                                   # banque dans un ancien restaurant, sans ancien nom
A += nd(306, 49.27, 0.2, {"amenity": "bank", "disused:amenity": "restaurant", "name": "Banque X", "old_name": "Ancien Bistrot", "phone": "0199999999", "website": "https://banque.example", "addr:street": "Rue Basse", "addr:housenumber": "8"})
A += nd(307, 49.28, 0.2, {"tourism": "hotel", "disused:amenity": "restaurant", "name": "Hôtel Sans Table"})                                                                                    # hôtel dont le restaurant a fermé, ancien nom inconnu
A += nd(308, 49.29, 0.2, {"office": "lawyer", "disused:amenity": "restaurant", "name": "Cabinet Durand", "phone": "0188888888"})                                                             # cabinet d'avocat dans un ancien restaurant
A += nd(309, 49.31, 0.2, {"craft": "plumber", "disused:tourism": "hotel", "name": "Plomberie Martin", "old_name": "Hôtel de la Poste", "website": "https://plombier.example", "addr:street": "Rue Haute", "addr:housenumber": "5"})
A += nd(318, 49.32, 0.2, {"craft": "plumber", "disused:tourism": "hotel", "name": "Plomberie Dupont", "website": "https://dupont.example"})                                                    # plombier dans un ancien hôtel, sans ancien nom
for k, (cle, val) in enumerate([("office", "no"), ("craft", "no"), ("healthcare", "none"), ("club", "NO")]):   # valeurs négatives : aucune occupation
    A += nd(360 + k, 49.33 + k * 0.01, 0.2, {cle: val, "disused:amenity": "restaurant", "name": "Ancien Resto %d" % k, "phone": "017777777%d" % k})
A += nd(370, 49.38, 0.25, {"shop": "vacant", "disused:shop": "bakery", "name": "Boulangerie Fermée", "phone": "0166666666"})   # local vide : pas un occupant (cas le plus fréquent dans les données réelles)
# OV-1 (décisions de Loïc du 15 déc. 2026) : lieux de culte touristiques seulement ; mêmes exclusions de commerces que la base Overture
A += nd(380, 49.40, 0.25, {"amenity": "place_of_worship", "name": "Cathédrale Notre-Dame", "tourism": "attraction", "wikidata": "Q2981"})
A += nd(381, 49.41, 0.25, {"amenity": "place_of_worship", "name": "Église Saint-Martin", "heritage": "2", "wikidata": "Q22966661"})
A += nd(382, 49.42, 0.25, {"amenity": "place_of_worship", "name": "Salle paroissiale", "wikidata": "Q1"})
A += nd(383, 49.43, 0.25, {"amenity": "place_of_worship", "name": "Chapelle de quartier"})
A += nd(384, 49.44, 0.25, {"shop": "clothes", "name": "Boutique Mode"})
A += nd(385, 49.45, 0.25, {"shop": "butcher;cheese", "name": "Boucherie Fromagerie"})
A += nd(386, 49.46, 0.25, {"shop": "wine", "name": "Caviste"})
A += nd(387, 49.47, 0.25, {"disused:amenity": "place_of_worship", "name": "Ancienne chapelle"})
A += nd(388, 49.48, 0.25, {"shop": "souvenir", "name": "Souvenirs du Port"})
# --- audit GPT d'INT-1 : unités numérotées
for k in range(6): A += nd(310 + k, 49.3 + k * 0.00009, 0.3, {"tourism": "hotel", "name": str(k + 1), "brand": "Ibis", "addr:housenumber": str(k + 1), "addr:street": "Rue de la Gare"})   # même marque seulement
for k in range(6): A += nd(320 + k, 49.35 + (k % 3) * 0.0005, 0.4 + (k // 3) * 0.0043, {"tourism": "apartment", "name": str(100 + k), "operator": "Domaine Écarté"})   # même exploitant, deux groupes de trois à 313 m l'un de l'autre (dans l'ancien rectangle, hors des 300 m réels)
for k in range(7): A += nd(330 + k, 49.4 + k * 0.00009, 0.5, {"tourism": "apartment", "name": str(200 + k), "operator": "Grande Chaîne", "phone": "+33 1 00 00 00 00"})
A += nd(337, 49.25, 0.9, {"tourism": "hotel", "name": "Autre Hôtel", "operator": "Grande Chaîne", "phone": "+33 1 00 00 00 00"})                                         # même exploitant et même standard à 30 km : génériques
for k in range(7): A += nd(340 + k, 49.45 + k * 0.00009, 0.6, {"tourism": "apartment", "name": str(300 + k), "operator": "Résidence Sud", "addr:housenumber": str(2 * k + 1), "addr:street": "Rue du Sud"})   # adresses contradictoires
for k in range(7): A += nd(350 + k, 49.5 + k * 0.00009, 0.7, {"tourism": "apartment", "name": str(400 + k), "addr:housenumber": "12", "addr:street": "Rue du Parc", "addr:postcode": "80000"})              # même adresse
B = nd(1, 50.1, 1.8, {"tourism": "hotel", "name": "Hôtel Un Rénové"}, v=2, d="2026-05-05") + nd(80, 50.2, 2.5, {"amenity": "restaurant", "name": "Resto Voisin"})
open(f"{W}/a.osm", "w", encoding="utf-8").write(osm(A)); open(f"{W}/b.osm", "w", encoding="utf-8").write(osm(B))
carre = lambda c, x0, y0, x1, y1: {"type": "Feature", "properties": {"iso": c}, "geometry": {"type": "Polygon", "coordinates": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}}
json.dump({"type": "FeatureCollection", "features": [carre("AA", -1, 49, 2, 51), carre("BB", 2, 49, 4, 51), carre("CC", -1, 51, 4, 53)]}, open(f"{W}/pays.geojson", "w"))
def run(*a, env=None): return subprocess.run([sys.executable] + list(a), capture_output=True, text=True, env=dict(os.environ, **(env or {})))
for x in "ab": r = run(f"{ICI}/extraire.py", f"{W}/{x}.osm", x.upper(), f"{W}/{x}.jsonl.gz"); assert r.returncode == 0, r.stderr
EX = [json.loads(l) for l in gzip.open(f"{W}/a.jsonl.gz", "rt", encoding="utf-8")]; ids = [e[0] for e in EX]
t("E-1", "extraction : la coiffure (hors table) et les bains publics (attrapés par « pub* ») ne sont pas extraits ; l'objet sans étiquette utile non plus", "n30" not in ids and "n37" not in ids and "n61" not in ids, ids)
t("E-2", "extraction : forme fermée seule (disused:tourism=hotel), valeurs multiples (restaurant;bar), contour et relation extraits avec une position", all(x in ids for x in ("n2", "n3", "n33", "n32", "w100", "r200")) and next(e for e in EX if e[0] == "w100")[3:5] == [50.7005, 1.101], ids)
def fab(nom, fichiers, *opts, env=None):
    d = f"{W}/{nom}"; shutil.rmtree(d, ignore_errors=True); r = run(f"{ICI}/fabriquer.py", d, f"{W}/pays.geojson", "2026-12-13", *opts, *fichiers, env=env); return d, r
def lire(d, jeu):
    I = json.load(open(f"{d}/osm/2026-12-13/{jeu}/index.json")); L = {}
    for c in I["cases"]:
        f = json.load(open(f"{d}/osm/2026-12-13/{jeu}/{c['case']}.json"))
        for l in f["lignes"]: assert l[0] not in L, ("doublon", l[0]); L[l[0]] = dict(zip(f["champs"], l), _case=c["case"], _bbox=c["bbox"])
    return I, L
d1, r1 = fab("s1", [f"{W}/a.jsonl.gz", f"{W}/b.jsonl.gz"]); d2, r2 = fab("s2", [f"{W}/b.jsonl.gz", f"{W}/a.jsonl.gz"])
t("F-0", "la fabrication se termine sans erreur", r1.returncode == 0 and r2.returncode == 0, r1.stderr[-600:] + r2.stderr[-600:])
IH, H = lire(d1, "heb"); IL, L = lire(d1, "lieux")
def arbre(d): return {os.path.relpath(os.path.join(p, f), d): hashlib.md5(open(os.path.join(p, f), "rb").read()).hexdigest() for p, _, F in os.walk(d) for f in F if f != "rapport.txt"}
t("F-1", "fusion déterministe : l'objet présent dans deux extraits est gardé une fois, dans sa version la plus récente, et les fichiers sont identiques quel que soit l'ordre des extraits", H["n1"]["nom"] == "Hôtel Un Rénové" and H["n1"]["version"] == 2 and {k: v for k, v in arbre(d1).items() if "manifeste" not in k} == {k: v for k, v in arbre(d2).items() if "manifeste" not in k}, H.get("n1"))
t("F-2", "fermeture lue avant tout filtre : « disused:tourism=hotel » seul donne une fiche d'hébergement fermée ; un restaurant fermé sans nom est identifié par son ancien nom ; une fermeture sans aucun nom est écartée et comptée", H["n2"]["etat"] == "ferme:disused" and H["n2"]["t"].get("tourism") == "hotel" and L["n3"]["nom"] == "Ancien Resto" and L["n3"]["etat"] == "ferme:disused" and "n33" not in L and "fermeture sans nom" in r1.stdout, [H.get("n2"), L.get("n3")])
t("F-3", "noms numériques dans Explore : « Le 1066 » et « 404 » restent des fiches normales", L["n4"]["unite"] == "" and L["n5"]["unite"] == "" and L["n5"]["nom"] == "404", [L.get("n4"), L.get("n5")])
t("F-4", "contre-test de GPT : six hôtels au nom numérique espacés de 10 m, sans preuve commune : aucune unité, six fiches normales", all(H[f"n{10+k}"]["unite"] == "" for k in range(6)), [H[f"n{10+k}"]["unite"] for k in range(6)])
t("F-5", "sept logements au nom numérique du même exploitant : marqués comme unités d'un même ensemble (même exploitant), jamais supprimés", len({H[f"n{20+k}"]["unite"] for k in range(7)}) == 1 and H["n20"]["unite"] != "", [H[f"n{20+k}"]["unite"] for k in range(7)])
t("F-6", "table de l'app : coiffure absente ; supermarché gardé ; valeurs multiples gardées ; hôtel-restaurant dans le jeu hébergement seulement ; objet sans nom écarté", "n30" not in L and "n31" in L and "n32" in L and "n34" in H and "n34" not in L and "n52" not in L, sorted(L))
t("F-7", "date de fin future : fiche gardée ouverte, date transmise ; date de fin passée : fermée", L["n35"]["etat"] == "" and L["n35"]["fin"] == "2027-06-30" and L["n36"]["etat"] == "ferme:date", [L.get("n35"), L.get("n36")])
t("F-8", "pays par établissement : calculé par la position ; à moins de 1 km d'un contour, les pays possibles sont listés, sans limite à deux (point à trois pays)", H["n1"]["pays"] == "AA" and H["n1"]["pays_possibles"] == "" and L["n40"]["pays"] == "BB" and L["n40"]["pays_possibles"] == "AA,BB" and L["n41"]["pays_possibles"] == "AA,BB,CC" and L["n80"]["pays"] == "BB", [L.get("n40"), L.get("n41")])
t("F-9", "pays déclaré dans l'adresse transmis à part, sans remplacer le pays calculé", L["n42"]["pays"] == "AA" and L["n42"]["pays_declare"] == "BE", L.get("n42"))
t("F-10", "cases : identifiants entiers ; un point posé sur une limite appartient à la case dont il est le coin sud-ouest ; longitude négative", L["n50"]["_case"] == "c1_281_363" and L["n50"]["_bbox"][:2] == [1.5, 50.5] and L["n51"]["_case"] == "c1_280_359" and L["n51"]["_bbox"][0] == -0.5, [L["n50"]["_case"], L["n50"]["_bbox"], L["n51"]["_case"], L["n51"]["_bbox"]])
t("F-11", "contour et relation : fiches écrites au centre de leur emprise", H["w100"]["nom"] == "Maison Contour" and L["r200"]["nom"] == "Musée Relation" and abs(L["r200"]["lat"] - 50.802) < 1e-6, [H.get("w100"), L.get("r200")])
t("F-17", "trait de côte : un lieu juste hors du contour, avec un seul pays à moins de 1 km puis à moins de 5 km, reçoit ce pays sans doute", L["n43"]["pays"] == "AA" and L["n43"]["pays_possibles"] == "" and L["n44"]["pays"] == "AA", [L.get("n43"), L.get("n44")])
d7, r7 = fab("s7", [f"{W}/a.jsonl.gz", f"{W}/b.jsonl.gz"], "--pays", "AA,BB"); I7, L7 = lire(d7, "lieux"); M7 = json.load(open(f"{d7}/osm/2026-12-13/manifeste.json"))
t("F-18", "pays couverts : une fiche d'un pays non couvert (bande frontalière d'un extrait) est écartée et comptée ; une fiche au pays incertain dont un pays possible est couvert est gardée ; le manifeste liste les pays couverts", "n45" not in L7 and "n46" in L7 and "n41" in L7 and "n4" in L7 and M7["pays_couverts"] == ["AA", "BB"] and "pays non couvert" in r7.stdout, [sorted(L7)[:8], M7.get("pays_couverts")])
etat = lambda D, i: D[i]["etat"] if i in D else None
t("F-19", "contre-test de GPT : ancien hôtel devenu restaurant (amenity=restaurant + disused:tourism=hotel) : le restaurant reste OUVERT dans Explore et garde la trace de l'ancien hôtel ; l'hôtel est une fiche fermée de l'hébergement, sous son ancien nom, avec la trace de l'activité actuelle", etat(L, "n300") == "" and L["n300"]["t"].get("ancien") == "disused:tourism=hotel" and L["n300"]["t"].get("cuisine") == "french" and etat(H, "n300") == "ferme:disused" and H["n300"]["nom"] == "Hôtel du Nord" and H["n300"]["t"].get("actuel") == "amenity=restaurant" and "cuisine" not in H["n300"]["t"] and "amenity" not in H["n300"]["t"], [L.get("n300"), H.get("n300")])
t("F-25", "contre-test de GPT : l'ancien hôtel fermé ne reçoit ni le téléphone, ni le site, ni l'exploitant du restaurant actuel ; il garde l'adresse du bâtiment ; le restaurant garde tout", L["n300"]["tel"] == "0123456789" and L["n300"]["site"] == "https://paul.example" and L["n300"]["t"].get("operator") == "SARL Paul" and H["n300"]["tel"] == "" and H["n300"]["site"] == "" and "operator" not in H["n300"]["t"] and H["n300"]["num"] == "3" and H["n300"]["rue"] == "Rue du Nord" and H["n300"]["cp"] == "80000" and H["n300"]["ville"] == "Essai" and L["n300"]["rue"] == "Rue du Nord", [L.get("n300"), H.get("n300")])
t("F-20", "même règle dans l'autre sens et dans le même jeu : hôtel dont le restaurant a fermé : hôtel ouvert, restaurant fermé dans Explore SOUS SON ANCIEN NOM ; café installé dans une ancienne boulangerie ou un ancien restaurant : café ouvert, une seule fiche ; marque portant sur l'objet entier (disused=yes) : l'activité actuelle est fermée", etat(H, "n301") == "" and "amenity" not in H["n301"]["t"] and etat(L, "n301") == "ferme:disused" and L["n301"]["nom"] == "La Table du Lac" and etat(L, "n302") == "" and etat(L, "n304") == "" and L["n304"]["t"]["amenity"] == "cafe" and L["n304"]["t"].get("ancien") == "disused:amenity=restaurant" and etat(L, "n303") == "ferme:marque", [H.get("n301"), L.get("n301"), L.get("n302"), L.get("n303"), L.get("n304")])
t("F-26", "contre-test de GPT : une banque (hors table) occupe un ancien restaurant. Sans ancien nom : aucune fiche (« Banque X, restaurant fermé » n'existe pas). Avec ancien nom : restaurant fermé nommé « Ancien Bistrot », avec la trace de l'occupant actuel et l'adresse du bâtiment, sans le téléphone ni le site de la banque", "n305" not in L and "n305" not in H and etat(L, "n306") == "ferme:disused" and L["n306"]["nom"] == "Ancien Bistrot" and L["n306"]["tel"] == "" and L["n306"]["site"] == "" and L["n306"]["rue"] == "Rue Basse" and L["n306"]["t"].get("actuel") == "amenity=bank" and L["n306"]["t"].get("amenity") == "restaurant" and "n306" not in H, [L.get("n305"), L.get("n306")])
t("F-27", "ancien nom obligatoire aussi quand l'activité actuelle est dans la table : hôtel ouvert dont le restaurant a fermé sans ancien nom connu, et restaurant fermé d'un ancien hôtel sans ancien nom : aucune fiche de l'ancienne activité sous le nom actuel ; l'activité actuelle reste", etat(H, "n307") == "" and "n307" not in L and "n303" not in H and etat(L, "n303") == "ferme:marque", [H.get("n307"), L.get("n307"), H.get("n303")])
t("F-28", "contre-tests de GPT : l'occupant actuel est hors des catégories de l'app (office, craft). Cabinet d'avocat dans un ancien restaurant, sans ancien nom : aucune fiche (pas de « Cabinet Durand, restaurant fermé » avec le téléphone de l'avocat). Plombier dans un ancien hôtel : sans ancien nom, aucune fiche ; avec ancien nom, hôtel fermé « Hôtel de la Poste », trace de l'occupant, adresse gardée, sans le site du plombier", "n308" not in L and "n308" not in H and "n318" not in H and "n318" not in L and etat(H, "n309") == "ferme:disused" and H["n309"]["nom"] == "Hôtel de la Poste" and H["n309"]["site"] == "" and H["n309"]["rue"] == "Rue Haute" and H["n309"]["t"].get("actuel") == "craft=plumber" and "n309" not in L, [L.get("n308"), H.get("n309"), H.get("n318")])
t("F-30", "contre-test de GPT : office=no, craft=no, healthcare=none, club=NO ne sont pas des preuves d'occupation : le restaurant fermé garde sa fiche de fermeture, son nom et son téléphone, sans trace d'occupant", all(etat(L, f"n{360+k}") == "ferme:disused" and L[f"n{360+k}"]["nom"] == f"Ancien Resto {k}" and L[f"n{360+k}"]["tel"] == f"017777777{k}" and "actuel" not in L[f"n{360+k}"]["t"] for k in range(4)), [L.get(f"n{360+k}") for k in range(4)])
t("F-31", "trouvé sur la fabrication réelle : « shop=vacant » (local vide) n'est pas un occupant : la boulangerie fermée garde sa fiche de fermeture sous son nom, avec son téléphone, sans trace d'occupant", etat(L, "n370") == "ferme:disused" and L["n370"]["nom"] == "Boulangerie Fermée" and L["n370"]["tel"] == "0166666666" and "actuel" not in L["n370"]["t"] and L["n370"]["t"].get("shop") == "bakery", L.get("n370"))
t("F-32", "OV-1 : lieux de culte touristiques seulement (attraction ou monument protégé) ; Wikidata seul ne suffit pas ; « heritage » transmis au moteur (audit GPT) ; ancien lieu de culte ordinaire non fabriqué", "n380" in L and "n381" in L and L["n381"]["t"].get("heritage") == "2" and "n382" not in L and "n383" not in L and "n387" not in L, [x for x in ("n380", "n381", "n382", "n383", "n387") if x in L])
t("F-33", "OV-1 : vêtements et caviste exclus comme dans la base Overture ; « boucherie;fromagerie » garde la fromagerie seule ; souvenirs gardés", "n384" not in L and "n386" not in L and L.get("n385", {}).get("t", {}).get("shop") == "cheese" and "n388" in L, [L.get(x, {}).get("t") for x in ("n384", "n385", "n386", "n388")])
AAT = open(f"{d1}/anciennes-activites.txt", encoding="utf-8").read().splitlines()
t("F-29", "contrôle : la fabrication écrit la liste complète des anciennes activités gardées dans un objet occupé (une ligne par fiche, avec l'occupant) : exactement les fiches n300 (hébergement), n301, n306 (lieux) et n309 (hébergement)", sorted(x.split(" | ")[0] + " " + x.split(" | ")[1] for x in AAT[1:]) == ["heb n300", "heb n309", "lieux n301", "lieux n306"], AAT)
U = lambda a, b: [H[f"n{k}"]["unite"] for k in range(a, b)]
t("F-21", "contre-test de GPT : six hôtels numériques de même marque, adresses différentes : aucune unité (la marque n'est pas une preuve)", not any(U(310, 316)), U(310, 316))
t("F-22", "contre-test de GPT : distance réelle : six logements du même exploitant en deux groupes de trois distants de 313 m (deux voisins seulement à 300 m réels) : aucune unité", not any(U(320, 326)), U(320, 326))
t("F-23", "preuve générique : exploitant et standard téléphonique portés aussi par un hôtel à 30 km : aucune unité ; adresses complètes contradictoires malgré un exploitant commun : aucune unité ; même adresse complète : unités marquées", not any(U(330, 337)) and not any(U(340, 347)) and len(set(U(350, 357))) == 1 and U(350, 357)[0] != "", [U(330, 337), U(340, 347), U(350, 357)])
def dans_anneau(R, x, y):
    d = False
    for k in range(len(R) - 1):
        (x1, y1), (x2, y2) = R[k], R[k + 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: d = not d
    return d
CV = json.load(open(f"{d7}/osm/2026-12-13/couverture.json")); couv = lambda lat, lng: any(dans_anneau(R, lng, lat) for R in CV["polygones"])
t("F-24", "couverture : la fabrication écrit les territoires réellement couverts (pays demandés), indépendamment des établissements : un point du pays couvert sans aucun établissement est couvert ; un point du pays voisin non couvert, à 100 km, ne l'est pas ; sans liste de pays, aucun fichier de couverture", CV["pays"] == ["AA", "BB"] and couv(49.05, -0.9) and couv(50.0, 3.9) and not couv(52.0, 1.0) and not couv(51.05, 1.0) and couv(50.999, 1.0) and not os.path.exists(f"{d1}/osm/2026-12-13/couverture.json"), [CV["pays"], [len(R) for R in CV["polygones"]]])
d3, r3 = fab("s3", [f"{W}/a.jsonl.gz", f"{W}/b.jsonl.gz"], "--seuil", "900"); I3, L3 = lire(d3, "lieux"); I3h, H3 = lire(d3, "heb")
dans = lambda o: o["_bbox"][0] <= o["lng"] < o["_bbox"][2] and o["_bbox"][1] <= o["lat"] < o["_bbox"][3]
t("F-12", "case trop lourde coupée en quatre, plusieurs fois s'il le faut : mêmes fiches, chacune dans une seule case, chaque fiche dans l'emprise de sa case, niveaux supérieurs à 1 présents", sorted(L3) == sorted(L) and sorted(H3) == sorted(H) and all(dans(o) for o in list(L3.values()) + list(H3.values())) and max(c["niveau"] for c in I3h["cases"]) > 1, [max(c["niveau"] for c in I3h["cases"]), len(I3["cases"])])
t("F-13", "découpage géographique seul : restaurants, cafés, musée et supermarché d'une même case sont dans le même fichier", L["n4"]["_case"] == L["n30" if "n30" in L else "n31"]["_case"] == L["n32"]["_case"] == L["n3"]["_case"], [L["n4"]["_case"], L["n31"]["_case"]])
man = f"{d1}/osm/2026-12-13/manifeste.json"; shutil.copy(man, f"{W}/precedent.json")
d4, r4 = fab("s4", [f"{W}/a.jsonl.gz", f"{W}/b.jsonl.gz"], "--precedent", f"{W}/precedent.json", "--seuil", "900")
t("F-14", "contrôle de mise à jour : mêmes données, cases découpées autrement : aucun écart, dépôt accepté", r4.returncode == 0 and "aucun écart anormal" in r4.stdout, r4.stdout[-400:])
P = json.load(open(man)); P["jeux"]["lieux"]["par_pays"]["AA"] = 500; P["jeux"]["lieux"]["par_case"]["c1_300_300"] = [40, "x"]; json.dump(P, open(f"{W}/precedent2.json", "w"))
d5, r5 = fab("s5", [f"{W}/a.jsonl.gz", f"{W}/b.jsonl.gz"], "--precedent", f"{W}/precedent2.json"); d6, r6 = fab("s6", [f"{W}/a.jsonl.gz", f"{W}/b.jsonl.gz"], "--precedent", f"{W}/precedent2.json", "--accepter")
t("F-15", "contrôle de mise à jour : un pays qui perd plus de 10 % de ses fiches et une case disparue : dépôt refusé, version en service non désignée ; accepté seulement sur demande explicite", r5.returncode == 3 and "pays AA" in r5.stdout and "case disparue" in r5.stdout and not os.path.exists(f"{d5}/osm/en-service.json") and r6.returncode == 0 and os.path.exists(f"{d6}/osm/en-service.json"), r5.stdout[-500:])
M = json.load(open(man)); F1 = json.load(open(f"{d1}/osm/2026-12-13/heb/{H['n1']['_case']}.json"))
t("F-16", "licence et attribution dans le manifeste et dans chaque fichier ; version en service désignée par un seul fichier", "OpenStreetMap" in M["attribution"] and "ODbL" in M["licence"] and "OpenStreetMap" in F1["attribution"] and json.load(open(f"{d1}/osm/en-service.json"))["version"] == "2026-12-13", M.get("attribution"))
print(f"{ok}/{n}"); sys.exit(0 if ok == n else 1)
