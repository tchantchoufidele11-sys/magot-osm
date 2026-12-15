#!/usr/bin/env python3
# MAGOT-INTERNATIONAL-2 — mesure de faisabilité (aucun branchement) : lire Overture Maps « places » DIRECTEMENT chez ses hébergeurs publics
# (Amazon S3, Microsoft Azure), par zone, sans héberger la base. Mesure : fichiers, groupes de lignes, index, octets et temps par zone, CORS.
# Aucune clé, aucun secret. Données © Overture Maps Foundation (CDLA Permissive 2.0 et autres licences selon l'origine).
import json, math, sys, time, urllib.request
import pyarrow.fs as pafs, pyarrow.parquet as pq

S3_BUCKET, S3_HTTP = "overturemaps-us-west-2", "https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/"
AZ_HTTP = "https://overturemapswestus2.blob.core.windows.net/"
ORIGINE = "https://tchantchoufidele11-sys.github.io"
ZONES = [("saint-valery", 50.1856, 1.6326, 10), ("paris", 48.8566, 2.3522, 10), ("bruxelles", 50.8467, 4.3525, 10), ("geneve", 46.2044, 6.1432, 10),
         ("lyon-64", 45.7640, 4.8357, 64), ("new-york", 40.7128, -74.0060, 10), ("tokyo", 35.6762, 139.6503, 10), ("dakar", 14.7167, -17.4677, 10), ("village-cantal", 45.03, 2.66, 20)]
out = {"zones": {}, "cors": {}, "fichiers": []}
def log(*a): print(*a, flush=True)
def bbox_zone(lat, lng, km):
    d = km / 111.0; dl = km / (111.0 * max(0.1, math.cos(lat * math.pi / 180))); return (lng - dl, lat - d, lng + dl, lat + d)
fs = pafs.S3FileSystem(anonymous=True, region="us-west-2")
rel = sorted(x.path.split("/")[-1] for x in fs.get_file_info(pafs.FileSelector(S3_BUCKET + "/release/")) if x.type == pafs.FileType.Directory)
log("versions publiées :", rel[-5:]); R = rel[-1]; out["version"] = R
base = f"{S3_BUCKET}/release/{R}/theme=places/type=place/"
F = [x for x in fs.get_file_info(pafs.FileSelector(base)) if x.path.endswith(".parquet")]
log("fichiers places :", len(F), "taille totale Go :", round(sum(x.size for x in F) / 1e9, 2))
# index des groupes de lignes : fichier, rang, octets (début, longueur), bbox, lignes ; lu dans les pieds de fichier seulement
idx = []; t0 = time.time(); pied = 0
for x in F:
    with fs.open_input_file(x.path) as f:
        m = pq.ParquetFile(f).metadata; pied += m.serialized_size
        noms = [m.schema.column(i).path for i in range(m.num_columns)]
        def col(n): return noms.index(n) if n in noms else None
        cx0, cx1, cy0, cy1 = col("bbox.xmin"), col("bbox.xmax"), col("bbox.ymin"), col("bbox.ymax")
        for g in range(m.num_row_groups):
            rg = m.row_group(g)
            deb = min(((rg.column(i).dictionary_page_offset or 0) or rg.column(i).data_page_offset) for i in range(rg.num_columns))
            st = lambda c, k: getattr(rg.column(c).statistics, k) if c is not None and rg.column(c).statistics is not None and rg.column(c).statistics.has_min_max else None
            idx.append([x.path.split("/")[-1], g, deb, sum(rg.column(i).total_compressed_size for i in range(rg.num_columns)), rg.num_rows, st(cx0, "min"), st(cy0, "min"), st(cx1, "max"), st(cy1, "max")])
    out["fichiers"].append([x.path.split("/")[-1], x.size])
log("index lu en", round(time.time() - t0, 1), "s ; groupes :", len(idx), "; pieds de fichiers Mo :", round(pied / 1e6, 1))
sansbbox = sum(1 for r in idx if None in r[5:]); out["index"] = {"groupes": len(idx), "groupes_sans_bbox": sansbbox, "pieds_mo": round(pied / 1e6, 1),
  "octets_groupe": {"mediane": sorted(r[3] for r in idx)[len(idx) // 2], "max": max(r[3] for r in idx)}, "lignes_groupe_mediane": sorted(r[4] for r in idx)[len(idx) // 2]}
ij = json.dumps([[r[0], r[1], r[2], r[3], r[4]] + [round(v, 4) if isinstance(v, float) else v for v in r[5:]] for r in idx], separators=(",", ":"))
out["index"]["taille_index_json_ko"] = round(len(ij) / 1024, 1)
import gzip; out["index"]["taille_index_gzip_ko"] = round(len(gzip.compress(ij.encode())) / 1024, 1)
log("index :", out["index"])
# zones : groupes qui touchent la zone, octets à lire, temps réel d'une lecture par plages HTTP (S3 puis Azure), lignes réellement dans la zone
def plage(url, deb, n, origine=None):
    rq = urllib.request.Request(url, headers={"Range": f"bytes={deb}-{deb + n - 1}", **({"Origin": origine} if origine else {})}); t = time.time()
    with urllib.request.urlopen(rq, timeout=120) as r: b = r.read(); h = dict(r.headers)
    return b, time.time() - t, h
for nom, lat, lng, km in ZONES:
    o, s, e, n = bbox_zone(lat, lng, km)
    G = [r for r in idx if None not in r[5:] and not (r[7] < o or r[5] > e or r[8] < s or r[6] > n)]
    octets = sum(r[3] for r in G); lignes = sum(r[4] for r in G)
    z = {"bbox": [round(v, 4) for v in (o, s, e, n)], "groupes": len(G), "octets_mo": round(octets / 1e6, 2), "lignes_des_groupes": lignes}
    for site, http in (("s3", S3_HTTP), ("azure", AZ_HTTP)):
        t = time.time(); lus = 0; err = ""
        try:
            for r in G[:40]:
                url = http + ("" if site == "s3" else "") + f"release/{R}/theme=places/type=place/{r[0]}"
                b, dt, h = plage(url, r[2], r[3]); lus += len(b)
        except Exception as x: err = str(x)[:160]
        z[site] = {"s": round(time.time() - t, 2), "octets_mo": round(lus / 1e6, 2), "groupes_lus": min(len(G), 40), "erreur": err}
    # lignes réellement dans le rayon (lecture filtrée par pyarrow sur S3)
    try:
        import pyarrow.dataset as ds
        t = time.time(); d = ds.dataset(base, filesystem=fs, format="parquet")
        flt = (ds.field("bbox", "xmin") >= o) & (ds.field("bbox", "xmax") <= e) & (ds.field("bbox", "ymin") >= s) & (ds.field("bbox", "ymax") <= n)
        tb = d.to_table(filter=flt, columns=["id", "categories", "confidence"]); z["lignes_dans_zone"] = tb.num_rows; z["lecture_pyarrow_s"] = round(time.time() - t, 1)
    except Exception as x: z["lignes_dans_zone"] = None; z["erreur_pyarrow"] = str(x)[:160]
    out["zones"][nom] = z; log(nom, z)
# CORS : le téléphone peut-il lire directement (en-tête Access-Control-Allow-Origin sur une lecture par plage) ?
r0 = idx[0]
for site, http in (("s3", S3_HTTP), ("azure", AZ_HTTP)):
    try:
        b, dt, h = plage(http + f"release/{R}/theme=places/type=place/{r0[0]}", r0[2], 1024, ORIGINE)
        out["cors"][site] = {k: v for k, v in h.items() if k.lower().startswith("access-control")} or "aucun en-tête CORS"
    except Exception as x: out["cors"][site] = "erreur " + str(x)[:160]
log("CORS :", out["cors"])
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
open(sys.argv[2], "w").write(ij)
