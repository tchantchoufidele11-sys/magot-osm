#!/usr/bin/env python3
# OV-1 — banc de la fabrication Overture (données fabriquées à la main, aucun accès réseau). Usage : python3 essais-overture.py <dossier temporaire>
import json, os, sys, shutil, hashlib, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import overture as O
import pyarrow as pa, pyarrow.parquet as pq, pyarrow.fs as pafs
from shapely.geometry import box

OK = []; KO = []
def verif(nom, cond, detail=""):
    (OK if cond else KO).append(nom); print(("OK  " if cond else "ÉCHEC ") + nom + ("" if cond else "  — " + str(detail)))

# Vocabulaire du moteur gelé (index-stabilite1.html f3d0f0a1…) : R3B_G, R3B_G_LOCAL, R3B_G_COURANT, règle « _restaurant », H1A_OSM_TUILE + HEB OSM
R3B_G = set("""restaurant bistro diner bar_and_grill fine_dining_restaurant cafeteria fast_food_restaurant sandwich_shop food_court breakfast_restaurant brunch_restaurant cafe coffee_shop
tea_house bakery pastry_shop ice_cream_shop dessert_shop dessert_restaurant confectionery chocolate_shop candy_store bar pub wine_bar cocktail_bar night_club brewery brewpub beer_garden lounge_bar
museum history_museum art_museum art_gallery castle historical_landmark historical_place monument cultural_landmark palace fortress church place_of_worship synagogue mosque hindu_temple
buddhist_temple cathedral performing_arts_theater opera_house concert_hall amphitheatre beach natural_feature mountain_peak lake river waterfall woods scenic_lookout observation_deck park
national_park state_park city_park garden botanical_garden dog_park hiking_area marina plaza stadium sports_complex swimming_pool golf_course gym fitness_center ice_skating_rink sports_club
athletic_field arena amusement_park theme_park water_park zoo aquarium casino spa bowling_alley movie_theater planetarium ferris_wheel wildlife_park amusement_center""".split())
LOCAL = {"book_store", "gift_shop", "market", "farmers_market", "souvenir_store", "antique_store"}
COURANT = {"supermarket", "grocery_store", "convenience_store"}
HEB_OSM = {"hotel", "motel", "hostel", "guest_house", "apartment", "chalet", "camp_site", "caravan_site", "alpine_hut", "wilderness_hut", ""}

def r(id_, b, t, nom="Lieu", x=2.0, y=48.0, s="open", c=0.9, pays="FR", src=("meta",), tel=None):
    return {"id": id_, "nom": nom, "b": b, "t": t, "c": c, "s": s, "x": x, "y": y, "adr": [{"freeform": "1 rue Test", "postcode": "75001", "locality": "Paris", "country": pays}],
            "tel": tel, "web": None, "marque": None, "src": [{"dataset": d, "update_time": "2026-10-01T00:00:00Z"} for d in src]}

def main(tmp):
    shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    T = O.TAB
    # A. table
    verif("A1 chaque type Explore/courses est connu du moteur (aucune nouvelle famille)", all(g in R3B_G or g in LOCAL or g in COURANT or g.endswith("_restaurant") or g in T["a_creer_ov2"] for g in T["primaire"].values()) and
          all(g[0] in R3B_G for g in T["par_basic"].values()), [g for g in T["primaire"].values() if not (g in R3B_G or g in LOCAL or g in COURANT)])
    verif("A2 chaque type hébergement est un type du jeu heb OpenStreetMap", all(g in HEB_OSM for g in list(T["heb_primaire"].values()) + list(T["heb_par_basic"].values())))
    verif("A3 aucune catégorie à la fois Explore et hébergement", not (set(T["primaire"]) & set(T["heb_primaire"])))
    exclus = ["clothing_store", "shoe_store", "electronics_store", "hardware_store", "jewelry_store", "florist", "apartment", "condominium", "restaurant_equipment_and_supply",
              "christian_place_of_worship", "spa", "beauty_salon", "liquor_store", "butcher_shop", "vacation_rental_agent", "travel_agent", "cannabis_tour", "roman_catholic_place_of_worship"]
    verif("A4 exclusions décidées (vêtements, électronique, quincaillerie, bijoux, logements résidentiels, institut « spa », cultes ordinaires…)",
          all(O.classer("", e) is None and e not in T["primaire"] for e in exclus) and O.classer("fashion_and_apparel_store", "clothing_store") is None
          and O.classer("restaurant", "restaurant_equipment_and_supply") is None and O.classer("christian_place_of_worship", "christian_place_of_worship") is None,
          [e for e in exclus if O.classer("", e)])
    verif("A5 courses : supermarchés et supérettes gardés", O.classer("food_and_beverage_store", "grocery_store") == ("lieux", "grocery_store") and O.classer("convenience_store", "convenience_store") == ("lieux", "convenience_store"))
    verif("A6 souvenirs, marchés, musées, plages, parcs d'attractions gardés", O.classer("specialty_store", "souvenir_store") == ("lieux", "souvenir_store") and O.classer("market", "night_market") == ("lieux", "market")
          and O.classer("museum", "textile_museum") == ("lieux", "museum") and O.classer("beach", "beach") == ("lieux", "beach") and O.classer("amusement_park", "amusement_park") == ("lieux", "amusement_park"))
    verif("A7 restaurant inconnu de la table, rattrapé par basic_category", O.classer("restaurant", "zanzibari_restaurant") == ("lieux", "restaurant"))
    verif("A9 visites guidées, stations de ski, domaines viticoles gardés comme candidats (le moteur exigera une confirmation) ; sous un type à créer en OV-2 (liste fermée)", O.classer("travel_service", "boat_tour") == ("lieux", "tour_agency")
          and O.classer("", "ski_resort") == ("lieux", "ski_resort") and O.classer("winery", "wine_tasting_room") == ("lieux", "winery") and O.classer("winery", "winery") == ("lieux", "winery") and O.classer("", "distillery") == ("lieux", "winery") and O.classer("travel_service", "wine_tour") == ("lieux", "tour_agency") and T["a_creer_ov2"] == ["tour_agency", "ski_resort", "winery"])
    verif("A10 contre-test de GPT : le repli sur basic_category ne réintroduit aucune catégorie exclue (logements résidentiels, fournitures, agences)",
          O.classer("lodging", "apartment") is None and O.classer("private_lodging", "condominium") is None and O.classer("hotel", "apartment") is None
          and O.classer("restaurant", "restaurant_equipment_and_supply") is None and O.classer("restaurant", "food_delivery_service") is None
          and O.classer("bar", "bar_supply_store") is None and O.classer("lodging", "vacation_rental_agent") is None and O.classer("hotel", "hotel_supply_service") is None
          and O.classer("restaurant", "") == ("lieux", "restaurant") and O.classer("bar", "hookah_bar") == ("lieux", "bar") and O.classer("lodging", "") == ("heb", "")
          and O.classer("hotel", "nouvelle_categorie_inconnue") is None)
    verif("A8 hébergement : B&B -> guest_house, camping -> camp_site, location de vacances -> chalet, « lodging » générique sans type deviné",
          O.classer("bed_and_breakfast", "bed_and_breakfast") == ("heb", "guest_house") and O.classer("campground", "campground") == ("heb", "camp_site")
          and O.classer("private_lodging", "holiday_rental_home") == ("heb", "chalet") and O.classer("lodging", "lodging") == ("heb", ""))
    # B. fiches
    f, m = O.fiche(r("a1", "specialty_store", "souvenir_store", nom="  Boutique du Port "), "2026-11-18.0")
    verif("B1 fiche au format magot-lieux/1 (19 champs, id « ov: », type équivalent, source)", f and f[0] == "lieux" and len(f[1]) == len(O.CHAMPS) and f[1][0] == "ov:a1" and f[1][1] == "Boutique du Port"
          and f[1][6] == {"ov": "souvenir_store", "g": "souvenir_store", "conf": 0.9, "src": "meta"} and f[1][11] == "FR" and f[1][16] == "2026-10-01" and f[1][17] == "2026-11-18.0", f)
    f, m = O.fiche(r("a2", "restaurant", "pizza_restaurant", s="permanently_closed"), "v")
    verif("B2 fermeture définitive gardée comme preuve (état ferme:overture)", f and f[1][14] == "ferme:overture", f)
    f, m = O.fiche(r("a3", "cafe", "cafe", s="temporarily_closed"), "v")
    verif("B3 fermeture temporaire distinguée (temporaire:overture), jamais « fermé »", f and f[1][14] == "temporaire:overture", f)
    f, m = O.fiche(r("a4", "hotel", "hotel", src=("meta", "microsoft", "meta")), "v")
    verif("B4 hébergement : clé « tourism » comme le jeu heb OSM, sources réunies sans doublon", f and f[0] == "heb" and f[1][6].get("tourism") == "hotel" and "g" not in f[1][6] and f[1][6]["src"] == "meta+microsoft", f)
    verif("B5 sans nom écarté, compté", O.fiche(r("a5", "cafe", "cafe", nom="  "), "v") == (None, "lieux : sans nom, écarté"))
    verif("B6 position absente écartée", O.fiche(dict(r("a6", "cafe", "cafe"), x=None), "v")[0] is None)
    verif("B7 catégorie hors table écartée", O.fiche(r("a7", "electronics_store", "electronics_store"), "v") == (None, "catégorie hors table"))
    f, m = O.fiche(r("a8", "lodging", "lodging"), "v")
    verif("B8 « lodging » générique : aucune clé tourism inventée", f and "tourism" not in f[1][6] and f[1][6]["ov"] == "lodging", f)
    # C. pays par position
    P = O.PaysMonde(["AA", "BB", "AA"], [box(0, 0, 10, 10), box(10, 0, 20, 10), box(30, 0, 31, 1)])
    res = P.de_tous([5, 5, 5, 5, -0.005, 0.5, 50], [5, 15, 10.005, 10, 5, 31.03, 50])
    verif("C1 pays calculé, doute près d'une frontière, un seul pays proche, rien au large", res[0] == ("AA", "") and res[1] == ("BB", "") and res[2] == ("BB", "AA,BB")
          and res[3][1] == "AA,BB" and res[4] == ("AA", "") and res[5] == ("AA", "") and res[6] == ("", ""), res)
    # D. fabrication complète, découpage, déterminisme
    src = []; k = 0
    for i in range(60):
        for j in range(60):
            k += 1; src.append(r(f"p{k:05d}", "restaurant", "french_restaurant", nom=f"Restaurant numéro {k} " + "x" * 40, x=2.0 + i * 0.005, y=48.0 + j * 0.005))
    src += [r("h1", "hotel", "hotel", x=2.1, y=48.1), r("z1", "fashion_and_apparel_store", "clothing_store"), r("f1", "museum", "museum", x=15.5, y=5.5, pays="BB"), r("q1", "cafe", "cafe", x=10.0, y=5.0)]
    man = O.fabriquer(os.path.join(tmp, "b1"), "2026-11-18.0", iter(src), P, 100_000, 2.0, journal=lambda s: None)
    fich = sorted(glob.glob(os.path.join(tmp, "b1", "ov", "2026-11-18.0", "*", "d*.json")))
    tailles = [os.path.getsize(x) for x in fich]; ids = []
    for x in fich: ids += [l[0] for l in json.load(open(x))["lignes"]]
    verif("D1 aucun fichier au-dessus du seuil, chaque fiche une seule fois", max(tailles) <= 100_000 and len(ids) == len(set(ids)) == 3600 + 3, (max(tailles), len(ids)))
    verif("D2 découpage en quatre tant qu'il faut (niveaux > 1 présents)", max(int(os.path.basename(x).split("_")[0][1:]) for x in fich) > 1)
    idx = json.load(open(os.path.join(tmp, "b1", "ov", "2026-11-18.0", "lieux", "index.json")))
    verif("D3 index : chaque case avec sa zone, son nombre et son empreinte", sum(c["n"] for c in idx["cases"]) == 3602 and all(len(c["bbox"]) == 4 for c in idx["cases"]))
    L = {l[0]: l for x in fich for l in json.load(open(x))["lignes"]}
    verif("D4 pays calculé écrit dans la fiche ; doute de frontière noté ; hors contours : sans pays, rien deviné", L["ov:f1"][4] == "BB" and L["ov:q1"][5] == "AA,BB" and L["ov:p00001"][4] == "" and L["ov:p00001"][5] == "", (L["ov:f1"][4:6], L["ov:q1"][4:6]))
    verif("D5 vêtements absents de la base", "ov:z1" not in L)
    verif("D6 en-service désigne la version", json.load(open(os.path.join(tmp, "b1", "ov", "en-service.json")))["version"] == "2026-11-18.0")
    O.fabriquer(os.path.join(tmp, "b2"), "2026-11-18.0", iter(list(reversed(src))), P, 100_000, 2.0, journal=lambda s: None)
    h = lambda d: hashlib.md5(b"".join(open(x, "rb").read() for x in sorted(glob.glob(os.path.join(tmp, d, "ov", "*", "*", "*.json"))))).hexdigest()
    verif("D7 même résultat octet pour octet quel que soit l'ordre de lecture", h("b1") == h("b2"))
    # E. contrôle de mise à jour
    pre = os.path.join(tmp, "b1", "ov", "2026-11-18.0", "manifeste.json")
    try:
        O.fabriquer(os.path.join(tmp, "b3"), "2026-12-16.0", iter(src[:1000] + src[3600:]), P, 100_000, 2.0, precedent=pre, journal=lambda s: None); bloque = False
    except SystemExit as e: bloque = e.code == 3
    verif("E1 perte massive d'un pays : dépôt refusé", bloque)
    def refuse(nom, srcs, couverture="monde", seuil=100_000):
        try: O.fabriquer(os.path.join(tmp, nom), "2026-12-16.0", iter(srcs), P, seuil, 2.0, precedent=pre, journal=lambda s: None, couverture=couverture); return False
        except SystemExit as e: return e.code == 3
    sans_heb = [x for x in src if x["b"] != "hotel"]
    verif("E2 contre-test de GPT : disparition complète du jeu Hébergement -> dépôt refusé", refuse("b4", sans_heb))
    trou = [x for x in src if not (x["b"] == "restaurant" and x["x"] < 2.05 and x["y"] < 48.05)]   # une case de Paris vidée, le pays garde > 90 %
    verif("E3 contre-test de GPT : une case géographique disparaît -> dépôt refusé", refuse("b5", trou))
    verif("E4 mêmes données découpées autrement (seuil différent) : aucun écart, dépôt accepté", not refuse("b6", src, seuil=60_000))
    verif("E5 fabrication régionale après une mondiale : dépôt refusé", refuse("b7", src, couverture="zone -6,41,11,52"))
    verif("E6 nouvelle version identique : acceptée", not refuse("b8", src))
    M = json.load(open(pre))
    verif("L1 licences par fournisseur dans le manifeste et LICENCES.txt (CDLA, Apache 2.0 Foursquare, CC0 AllThePlaces, ODbL des contours)",
          "Apache 2.0" in M["licences"]["Foursquare"] and "CC0" in M["licences"]["AllThePlaces"] and "ODbL" in M["licences"]["pays (contours)"] and M["couverture"] == "monde"
          and "Foursquare" in open(os.path.join(tmp, "b1", "ov", "LICENCES.txt")).read())
    # F. lecture d'un fichier Parquet au schéma Overture (filtre de catégories et de zone)
    sch = pa.schema([("id", pa.string()), ("names", pa.struct([("primary", pa.string())])), ("basic_category", pa.string()), ("taxonomy", pa.struct([("primary", pa.string())])),
                     ("confidence", pa.float64()), ("operating_status", pa.string()), ("bbox", pa.struct([("xmin", pa.float32()), ("ymin", pa.float32())])),
                     ("addresses", pa.list_(pa.struct([("freeform", pa.string()), ("postcode", pa.string()), ("locality", pa.string()), ("country", pa.string())]))),
                     ("phones", pa.list_(pa.string())), ("websites", pa.list_(pa.string())), ("brand", pa.struct([("names", pa.struct([("primary", pa.string())]))])),
                     ("sources", pa.list_(pa.struct([("dataset", pa.string()), ("update_time", pa.string())])))])
    rows = [("r1", "Musée", "museum", "museum", 2.0, 48.0), ("r2", "Habits", "fashion_and_apparel_store", "clothing_store", 2.0, 48.0), ("r3", "Pizza", "restaurant", "pizza_restaurant", 2.0, 48.0),
            ("r4", "Loin", "restaurant", "pizza_restaurant", 120.0, -30.0), ("r5", "Camping", "campground", "campground", 2.0, 48.0)]
    t = pa.Table.from_pylist([{"id": a, "names": {"primary": n}, "basic_category": b, "taxonomy": {"primary": p}, "confidence": 0.8, "operating_status": "open", "bbox": {"xmin": x, "ymin": y},
                               "addresses": [{"freeform": "", "postcode": "", "locality": "", "country": "FR"}], "phones": None, "websites": None, "brand": None,
                               "sources": [{"dataset": "meta", "update_time": "2026-10-01"}]} for a, n, b, p, x, y in rows], schema=sch)
    os.makedirs(os.path.join(tmp, "pq")); pq.write_table(t, os.path.join(tmp, "pq", "a.parquet"))
    lus = [x["id"] for x in O.lire(pafs.LocalFileSystem(), os.path.join(tmp, "pq"), [-10, 35, 30, 60], None)]
    verif("F1 lecture Parquet : catégories de la table seulement, zone respectée", sorted(lus) == ["r1", "r3", "r5"], lus)
    print(f"\n{len(OK)}/{len(OK) + len(KO)} contrôles réussis"); sys.exit(1 if KO else 0)

if __name__ == "__main__": main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/essais-ov")
