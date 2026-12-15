#!/usr/bin/env python3
# MAGOT-INTERNATIONAL-2 — liste complète des catégories Overture « places » (basic_category, taxonomy.primary) avec leurs effectifs mondiaux,
# pour écrire la table Overture -> catégories Magot (à valider par Loïc). Aucun branchement, aucun secret.
import json, sys, pyarrow.fs as pafs, pyarrow.dataset as ds, pyarrow.compute as pc
fs = pafs.S3FileSystem(anonymous=True, region="us-west-2"); B = "overturemaps-us-west-2"
R = sorted(x.path.split("/")[-1] for x in fs.get_file_info(pafs.FileSelector(B + "/release/")) if x.type == pafs.FileType.Directory)[-1]
d = ds.dataset(f"{B}/release/{R}/theme=places/type=place/", filesystem=fs, format="parquet")
T = d.to_table(columns=["basic_category", "taxonomy", "operating_status"])
bc = pc.value_counts(T.column("basic_category")).to_pylist()
tp = pc.value_counts(pc.struct_field(T.column("taxonomy"), "primary")).to_pylist()
paires = pc.value_counts(pc.binary_join_element_wise(pc.fill_null(T.column("basic_category"), "-"), pc.fill_null(pc.struct_field(T.column("taxonomy"), "primary"), "-"), ">")).to_pylist()
st = pc.value_counts(T.column("operating_status")).to_pylist()
out = {"version": R, "lieux": T.num_rows, "operating_status": {str(x["values"]): x["counts"] for x in st},
       "basic_category": sorted(([x["values"], x["counts"]] for x in bc), key=lambda x: -x[1]),
       "taxonomy_primary": sorted(([x["values"], x["counts"]] for x in tp), key=lambda x: -x[1]),
       "paires": sorted(([x["values"], x["counts"]] for x in paires), key=lambda x: -x[1])}
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False)
print(R, T.num_rows, "basic", len(out["basic_category"]), "taxonomie", len(out["taxonomy_primary"]), "paires", len(out["paires"]), out["operating_status"])
