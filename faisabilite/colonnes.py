#!/usr/bin/env python3
# MAGOT-INTERNATIONAL-2 — faisabilité (2) : poids de chaque colonne, compression, octets par zone en ne lisant que les colonnes utiles,
# et volume des seuls lieux utiles à Magot (hébergements + familles d'Explore) par zone et pour le monde entier. Aucun branchement, aucun secret.
import json, math, sys, time, collections
import pyarrow.fs as pafs, pyarrow.parquet as pq, pyarrow.dataset as ds, pyarrow.compute as pc
fs = pafs.S3FileSystem(anonymous=True, region="us-west-2"); B = "overturemaps-us-west-2"
R = sorted(x.path.split("/")[-1] for x in fs.get_file_info(pafs.FileSelector(B + "/release/")) if x.type == pafs.FileType.Directory)[-1]
base = f"{B}/release/{R}/theme=places/type=place/"; F = [x.path for x in fs.get_file_info(pafs.FileSelector(base)) if x.path.endswith(".parquet")]
UTILES = ["names.primary", "basic_category", "taxonomy.primary", "taxonomy.hierarchy", "confidence", "operating_status", "bbox.xmin", "bbox.ymin", "addresses", "phones", "websites", "brand.names.primary", "sources"]
poids = collections.Counter(); codecs = collections.Counter(); groupes = []
for p in F:
    with fs.open_input_file(p) as f:
        m = pq.ParquetFile(f).metadata
        for g in range(m.num_row_groups):
            rg = m.row_group(g); cols = {}
            for i in range(rg.num_columns):
                c = rg.column(i); poids[c.path_in_schema] += c.total_compressed_size; codecs[c.compression] += 1; cols[c.path_in_schema] = c.total_compressed_size
            st = lambda n: next((rg.column(i).statistics for i in range(rg.num_columns) if rg.column(i).path_in_schema == n), None)
            x0, x1, y0, y1 = st("bbox.xmin").min, st("bbox.xmax").max, st("bbox.ymin").min, st("bbox.ymax").max
            util = sum(v for k, v in cols.items() if any(k == u or k.startswith(u + ".") for u in UTILES))
            groupes.append((x0, y0, x1, y1, sum(cols.values()), util, rg.num_rows))
tot = sum(poids.values()); out = {"version": R, "codecs": dict(codecs), "total_go": round(tot / 1e9, 2),
  "colonnes_mo": {k: round(v / 1e6, 1) for k, v in poids.most_common(40)}, "part_colonnes_utiles": round(sum(g[5] for g in groupes) / tot, 3)}
print(json.dumps({k: out[k] for k in ("version", "codecs", "total_go", "part_colonnes_utiles")}), flush=True); print(json.dumps(out["colonnes_mo"]), flush=True)
# familles utiles (basic_category Overture → Magot) : mesure seulement, table provisoire, pas une règle de l'app
HEB = {"lodging", "private_lodging", "hotel", "bed_and_breakfast", "campground", "hostel", "motel", "resort", "inn", "guest_house", "vacation_rental", "rv_park", "cabin", "chalet"}
EXP = {"restaurant", "cafe", "bar", "pub", "bakery", "fast_food_restaurant", "casual_eatery", "coffee_shop", "food_and_beverage_store", "museum", "monument", "historic_site", "landmark_and_historical_building",
       "park", "beach", "viewpoint", "tourist_attraction", "art_gallery", "theater", "castle", "church", "religious_organization", "zoo", "aquarium", "amusement_park", "nature_reserve", "garden", "hiking_trail",
       "fashion_and_apparel_store", "gift_shop", "bookstore", "grocery_store", "supermarket", "convenience_store", "market", "winery", "brewery", "ice_cream_shop", "tea_room", "chocolatier", "spa", "attraction"}
d = ds.dataset(base, filesystem=fs, format="parquet")
t = time.time(); T = d.to_table(columns=["basic_category", "operating_status"]); n = T.num_rows
bc = pc.value_counts(T.column("basic_category")).to_pylist(); bc = sorted(((x["values"], x["counts"]) for x in bc), key=lambda x: -x[1])
nh = sum(c for v, c in bc if v in HEB); ne = sum(c for v, c in bc if v in EXP)
out["monde"] = {"lieux": n, "hebergements": nh, "explore_approx": ne, "lecture_s": round(time.time() - t, 1), "top_categories": bc[:60]}
print(json.dumps({k: v for k, v in out["monde"].items() if k != "top_categories"}), flush=True)
ZONES = [("saint-valery", 50.1856, 1.6326, 10), ("paris", 48.8566, 2.3522, 10), ("bruxelles", 50.8467, 4.3525, 10), ("geneve", 46.2044, 6.1432, 10), ("lyon-64", 45.7640, 4.8357, 64),
         ("new-york", 40.7128, -74.0060, 10), ("tokyo", 35.6762, 139.6503, 10), ("dakar", 14.7167, -17.4677, 10), ("village-cantal", 45.03, 2.66, 20)]
out["zones"] = {}
for nom, lat, lng, km in ZONES:
    dd = km / 111.0; dl = km / (111.0 * max(0.1, math.cos(lat * math.pi / 180))); o, s, e, nn = lng - dl, lat - dd, lng + dl, lat + dd
    G = [g for g in groupes if not (g[2] < o or g[0] > e or g[3] < s or g[1] > nn)]
    flt = (ds.field("bbox", "xmin") >= o) & (ds.field("bbox", "xmax") <= e) & (ds.field("bbox", "ymin") >= s) & (ds.field("bbox", "ymax") <= nn)
    tb = d.to_table(filter=flt, columns=["basic_category"]); v = tb.column("basic_category").to_pylist()
    z = {"octets_tout_mo": round(sum(g[4] for g in G) / 1e6, 1), "octets_colonnes_utiles_mo": round(sum(g[5] for g in G) / 1e6, 1), "lieux_rectangle": len(v),
         "hebergements": sum(1 for x in v if x in HEB), "explore_approx": sum(1 for x in v if x in EXP)}
    out["zones"][nom] = z; print(nom, json.dumps(z), flush=True)
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
