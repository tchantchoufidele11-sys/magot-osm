#!/usr/bin/env python3
# MAGOT-INTERNATIONAL-2 — mesure du volume mondial RÉEL de la future base Magot (part Overture) : lieux utiles à Magot (table PROVISOIRE de mesure,
# la vraie table sera validée par Loïc), fiches au format ligne JSON, poids par case de 0,5°, nombre de fichiers selon la taille de fichier.
# Rien n'est publié. Aucun secret.
import json, math, sys, time, collections
import pyarrow as pa, pyarrow.fs as pafs, pyarrow.dataset as ds, pyarrow.compute as pc
FAM = {  # basic_category -> famille Magot (mesure seulement)
 "heb": "hotel lodging private_lodging bed_and_breakfast resort campground rv_park inn",
 "restaurants": "restaurant casual_eatery fast_food_restaurant food_truck_stand food_court",
 "cafes": "cafe coffee_shop smoothie_juice_bar non_alcoholic_beverage_venue",
 "bars": "bar lounge dance_club nightlife_venue brewery winery distillery alcoholic_beverage_venue",
 "culture": "museum art_gallery historic_site monument castle fort sculpture_statue memorial_site religious_landmark christian_place_of_worship hindu_place_of_worship muslim_place_of_worship buddhist_place_of_worship jewish_place_of_worship place_of_worship theatre_venue performing_arts_venue music_venue cultural_center planetarium science_attraction street_art movie_theater library",
 "nature": "park beach lake mountain national_park nature_reserve garden forest waterfall hot_springs island canyon scenic_viewpoint recreational_trail_or_path marina pier lighthouse",
 "loisirs": "amusement_park amusement_attraction zoo aquarium animal_attraction golf_course casino arcade gaming_venue skating_rink festival_venue fairgrounds rural_attraction",
 "commerces": "fashion_and_apparel_store food_and_beverage_store convenience_store shopping_mall department_store books_music_and_video_store flowers_and_gifts_store specialty_store market farmers_market toys_and_games_store arts_crafts_and_hobby_store second_hand_store sporting_goods_store discount_store superstore warehouse_club_store shopping"}
F = {c: f for f, L in FAM.items() for c in L.split()}
fs = pafs.S3FileSystem(anonymous=True, region="us-west-2"); B = "overturemaps-us-west-2"
R = sorted(x.path.split("/")[-1] for x in fs.get_file_info(pafs.FileSelector(B + "/release/")) if x.type == pafs.FileType.Directory)[-1]
d = ds.dataset(f"{B}/release/{R}/theme=places/type=place/", filesystem=fs, format="parquet")
cols = {"id": ds.field("id"), "nom": ds.field("names", "primary"), "b": ds.field("basic_category"), "t": ds.field("taxonomy", "primary"), "c": ds.field("confidence"),
        "s": ds.field("operating_status"), "x": ds.field("bbox", "xmin"), "y": ds.field("bbox", "ymin"), "adr": ds.field("addresses"), "tel": ds.field("phones"), "web": ds.field("websites"),
        "marque": ds.field("brand", "names", "primary"), "src": ds.field("sources")}
sc = d.scanner(columns=cols, filter=ds.field("basic_category").isin(list(F)), batch_size=100000)
case = collections.Counter(); casen = collections.Counter(); fam = collections.Counter(); etat = collections.Counter(); pays = collections.Counter(); n = 0; octets = 0; t0 = time.time(); ex = []
for rb in sc.to_batches():
    D = rb.to_pydict()
    for i in range(rb.num_rows):
        a = (D["adr"][i] or [{}])[0] or {}; S = D["src"][i] or []
        lig = [D["id"][i], D["nom"][i] or "", round(D["y"][i], 6), round(D["x"][i], 6), a.get("country") or "", F[D["b"][i]], D["b"][i] + ">" + (D["t"][i] or ""), round(D["c"][i] or 0, 2),
               D["s"][i] or "", a.get("freeform") or "", a.get("postcode") or "", a.get("locality") or "", (D["tel"][i] or [""])[0] or "", (D["web"][i] or [""])[0] or "", D["marque"][i] or "",
               "+".join(sorted(set(s.get("dataset") or "" for s in S if s))), max([str(s.get("update_time") or "")[:10] for s in S if s] or [""])]
        b = len(json.dumps(lig, ensure_ascii=False, separators=(",", ":")).encode()) + 1
        k = (math.floor((D["y"][i] + 90) * 2), math.floor((D["x"][i] + 180) * 2)); case[k] += b; casen[k] += 1
        fam[lig[5]] += 1; etat[lig[8] or "(absent)"] += 1; pays[lig[4]] += 1; n += 1; octets += b
        if len(ex) < 5: ex.append(lig)
    if n and n % 2000000 < rb.num_rows: print(f"{n} fiches, {octets/1e9:.2f} Go, {time.time()-t0:.0f} s", flush=True)
def grille(pas, seuil, plafond=25 * 1048576):
    """fichiers si la base est découpée en cases de « pas » degrés, chaque case coupée en quatre tant qu'elle dépasse « seuil » (estimation à partir des cases de 0,5°)"""
    G = collections.Counter(); f = int(pas * 2)
    for (r, c), b in case.items(): G[(r // f, c // f)] += b
    tot = 0; trop = 0
    for b in G.values():
        m = max(1, math.ceil(b / seuil)); tot += m
        if b / m > plafond: trop += 1
    return {"cases": len(G), "fichiers": tot, "cases_au_dessus_de_25_Mio_par_fichier": trop}
def fichiers(seuil):   # découpage en quatre jusqu'au seuil : approximé par case de 0,5° -> plafond(octets/seuil) arrondi à la puissance de 4 supérieure
    tot = 0
    for k, b in case.items():
        m = max(1, math.ceil(b / seuil)); p = 1
        while p < m: p *= 4
        tot += min(p, m * 2)   # au pire un facteur 2 de cases à moitié pleines
    return tot
out = {"version": R, "fiches": n, "octets_go": round(octets / 1e9, 2), "familles": dict(fam), "etats": dict(etat), "cases_05": len(case),
       "case_max_mo": round(max(case.values()) / 1e6, 1), "pays_top": pays.most_common(25), "exemples": ex,
       "fichiers_selon_seuil": {f"{s//1000} ko": fichiers(s) for s in (300_000, 1_000_000, 3_000_000, 10_000_000)},
       "grilles": {f"{p}° / {sl//1000000} Mo": grille(p, sl) for p in (0.5, 1, 2, 4, 8) for sl in (1_000_000, 5_000_000, 20_000_000)},
       "fiches_par_pays_FR_BE_CH": {p: pays[p] for p in ("FR", "BE", "CH")}, "duree_s": round(time.time() - t0)}
print(json.dumps({k: v for k, v in out.items() if k not in ("exemples",)}, ensure_ascii=False), flush=True)
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
json.dump({f"{r},{c}": [b, casen[(r, c)]] for (r, c), b in case.items()}, open(sys.argv[1].replace(".json", "-cases.json"), "w"))
