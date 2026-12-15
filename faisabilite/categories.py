#!/usr/bin/env python3
# MAGOT-INTERNATIONAL-2 — liste complète des catégories Overture « places » (basic_category, taxonomy.primary) avec leurs effectifs mondiaux,
# pour écrire la table Overture -> catégories Magot (à valider par Loïc). Aucun branchement, aucun secret.
import json, sys, pyarrow.fs as pafs, pyarrow.dataset as ds, pyarrow.compute as pc
fs = pafs.S3FileSystem(anonymous=True, region="us-west-2"); B = "overturemaps-us-west-2"
R = sorted(x.path.split("/")[-1] for x in fs.get_file_info(pafs.FileSelector(B + "/release/")) if x.type == pafs.FileType.Directory)[-1]
d = ds.dataset(f"{B}/release/{R}/theme=places/type=place/", filesystem=fs, format="parquet")
import collections
cb, ct, cp, cs = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(); n = 0
sc = d.scanner(columns={"b": ds.field("basic_category"), "t": ds.field("taxonomy", "primary"), "s": ds.field("operating_status")}, batch_size=200000)
for rb in sc.to_batches():   # par paquets : mémoire bornée
    b, t, s_ = rb.column(0).to_pylist(), rb.column(1).to_pylist(), rb.column(2).to_pylist(); n += len(b)
    cb.update(b); ct.update(t); cs.update(s_); cp.update(f"{x or '-'}>{y or '-'}" for x, y in zip(b, t))
out = {"version": R, "lieux": n, "operating_status": {str(k): v for k, v in cs.items()},
       "basic_category": cb.most_common(), "taxonomy_primary": ct.most_common(), "paires": cp.most_common()}
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False)
print(R, n, "basic", len(out["basic_category"]), "taxonomie", len(out["taxonomy_primary"]), "paires", len(out["paires"]), out["operating_status"])
