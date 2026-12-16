#!/usr/bin/env python3
# PERF-ARCHI-1, lot A — base SIRENE « hébergement » préparée à l'avance, un fichier par département (GO de Loïc et de GPT, 16 déc. 2026).
# Source : fichiers stock officiels de l'INSEE (data.gouv.fr, licence ouverte Etalab 2.0) : StockEtablissement,
# StockUniteLegale (format Parquet). Aucune clé, aucun appel à l'API.
# Même ensemble que la route /sirene/dep du Worker de TEST (variante B, date du jour) : établissements du département (code commune) dont l'activité
# ACTUELLE est l'hébergement (NAF rév. 2 55.10Z/55.20Z/55.30Z/55.90Z, rév. 1 55.1A…55.2F, NAF 2025 55.x0Y), avec leurs valeurs
# ACTUELLES (actifs et fermés : une fermeture est une preuve). Chaque enregistrement a la forme d'un établissement de l'API Sirene 3.11
# (siret, uniteLegale, adresseEtablissement, periodesEtablissement[période en cours]) : l'app le lit avec fs2DepRec, inchangée.
# Fraîcheur : « arrete » = plus grande date de dernier traitement présente dans le stock. L'app demande ensuite au Worker les seuls établissements
# traités depuis cette date (créations, modifications, fermetures, changements d'activité, unité légale modifiée).
# Usage : python3 sirene.py ETAB.parquet UL.parquet SORTIE_DIR [deps séparés par des virgules ; vide = tous]
import duckdb, json, os, sys, gzip, time, collections

PREFIXES = ["55.10", "55.20", "55.30", "55.90"]; REV1 = ["55.1A", "55.1C", "55.1D", "55.1E", "55.2A", "55.2C", "55.2E", "55.2F"]; NAF = [x + "*" for x in PREFIXES] + REV1
UL_CH = ["denominationUniteLegale", "denominationUsuelle1UniteLegale", "sigleUniteLegale", "nomUniteLegale", "nomUsageUniteLegale", "prenomUsuelUniteLegale",
         "etatAdministratifUniteLegale", "statutDiffusionUniteLegale", "activitePrincipaleUniteLegale"]
AD_CH = ["numeroVoieEtablissement", "indiceRepetitionEtablissement", "typeVoieEtablissement", "libelleVoieEtablissement", "complementAdresseEtablissement",
         "codePostalEtablissement", "libelleCommuneEtablissement", "codeCommuneEtablissement", "coordonneeLambertAbscisseEtablissement", "coordonneeLambertOrdonneeEtablissement"]
PE_CH = ["etatAdministratifEtablissement", "activitePrincipaleEtablissement", "enseigne1Etablissement", "enseigne2Etablissement", "enseigne3Etablissement",
         "denominationUsuelleEtablissement", "dateDebut"]

def dep_de(code_commune):
    c = str(code_commune or "")
    return c[:3] if c.startswith("97") else c[:2]

def main(etab, ul, out, deps=""):
    t0 = time.time(); os.makedirs(out, exist_ok=True)
    con = duckdb.connect(); con.execute("PRAGMA threads=4"); con.execute("SET memory_limit='5GB'")
    cols = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{etab}')").fetchall(); noms = {c[0] for c in cols}
    manque = [c for c in ["siret", "siren", "statutDiffusionEtablissement", "dateCreationEtablissement", "dateDernierTraitementEtablissement"] + AD_CH + PE_CH if c not in noms]
    if manque: raise SystemExit("colonnes absentes du stock établissements : " + ", ".join(manque))
    # 1. SIRET dont l'activité actuelle est l'hébergement (stock)
    # r1 (comparaison avec la route /sirene/dep, Somme) : l'API, avec « date = aujourd'hui », ne rend que l'activité ACTUELLE ; ses codes « 55.10* »
    # attrapent aussi les codes sans lettre (« 55.10 », anciens établissements fermés). Même ensemble ici : activité actuelle, mêmes préfixes.
    cond = " OR ".join(["activitePrincipaleEtablissement LIKE '" + x + "%'" for x in PREFIXES] + ["activitePrincipaleEtablissement IN (" + ",".join("'" + x + "'" for x in REV1) + ")"])
    con.execute(f"CREATE TABLE cible AS SELECT DISTINCT siret FROM read_parquet('{etab}') WHERE {cond}")
    n_cible = con.execute("SELECT count(*) FROM cible").fetchone()[0]
    sel_e = ", ".join("e." + c for c in ["siret", "siren", "statutDiffusionEtablissement", "dateCreationEtablissement", "dateDernierTraitementEtablissement"] + AD_CH + PE_CH)
    sel_u = ", ".join("u." + c for c in UL_CH + ["dateDernierTraitementUniteLegale"] if True)
    ulcols = {c[0] for c in con.execute(f"DESCRIBE SELECT * FROM read_parquet('{ul}')").fetchall()}
    manque = [c for c in UL_CH + ["siren", "dateDernierTraitementUniteLegale"] if c not in ulcols]
    if manque: raise SystemExit("colonnes absentes du stock unités légales : " + ", ".join(manque))
    con.execute(f"""CREATE TABLE r AS SELECT {sel_e}, {sel_u} FROM read_parquet('{etab}') e JOIN cible c USING (siret)
        LEFT JOIN read_parquet('{ul}') u ON u.siren = e.siren""")
    arrete_e = con.execute(f"SELECT max(CAST(dateDernierTraitementEtablissement AS VARCHAR)) FROM read_parquet('{etab}')").fetchone()[0]
    arrete_u = con.execute(f"SELECT max(CAST(dateDernierTraitementUniteLegale AS VARCHAR)) FROM read_parquet('{ul}')").fetchone()[0]
    arrete = min(str(arrete_e or "")[:10], str(arrete_u or "")[:10])   # la plus ancienne des deux : les mises à jour partent de là (prudent)
    rows = con.execute("SELECT * FROM r ORDER BY siret").fetchall(); names = [d[0] for d in con.description]
    voulus = set(x.strip().upper() for x in deps.split(",") if x.strip())
    par_dep = collections.defaultdict(list); ecart = 0
    def v(x):
        if x is None: return None
        if isinstance(x, float) and x != x: return None
        s = str(x); return s if s != "" else None
    for row in rows:
        d = dict(zip(names, row)); dep = dep_de(d.get("codeCommuneEtablissement"))
        if not dep or (voulus and dep not in voulus): ecart += (0 if voulus else 1); continue
        # r2 (audit GPT) : dates réelles de traitement, établissement et unité légale (mêmes champs que l'API) : l'app garde la fiche la plus récente
        rec = {"siret": v(d["siret"]), "statutDiffusionEtablissement": v(d["statutDiffusionEtablissement"]), "dateCreationEtablissement": v(d["dateCreationEtablissement"]),
               "dateDernierTraitementEtablissement": v(d.get("dateDernierTraitementEtablissement")),
               "uniteLegale": {k: v(d.get(k)) for k in UL_CH + ["dateDernierTraitementUniteLegale"]}, "adresseEtablissement": {k: v(d.get(k)) for k in AD_CH},
               "periodesEtablissement": [dict({k: v(d.get(k)) for k in PE_CH}, dateFin=None)]}
        for blk in ("uniteLegale", "adresseEtablissement"): rec[blk] = {k: x for k, x in rec[blk].items() if x is not None}
        rec["periodesEtablissement"][0] = {k: x for k, x in rec["periodesEtablissement"][0].items() if x is not None or k == "dateFin"}
        par_dep[dep].append(rec)
    man = {"format": "magot-sirene/1", "jeu": "heb", "arrete": arrete, "source": "INSEE, base Sirene (stock), licence ouverte Etalab 2.0", "naf": NAF,
           "deps": {}, "total": 0, "cibles": n_cible, "sans_departement": ecart}
    for dep, L in sorted(par_dep.items()):
        corps = json.dumps({"header": {"total": len(L), "arrete": arrete, "dep": dep, "jeu": "heb"}, "etablissements": L}, ensure_ascii=False, separators=(",", ":"))
        with open(os.path.join(out, "heb-" + dep + ".json"), "w", encoding="utf-8") as f: f.write(corps)
        man["deps"][dep] = {"n": len(L), "octets": len(corps.encode("utf-8")), "actifs": sum(1 for x in L if (x["periodesEtablissement"][0].get("etatAdministratifEtablissement") == "A"))}
        man["total"] += len(L)
    with open(os.path.join(out, "manifeste.json"), "w", encoding="utf-8") as f: json.dump(man, f, ensure_ascii=False, indent=1)
    print(f"SIRENE heb : {man['total']} établissements, {len(man['deps'])} départements, arrêté {arrete}, cibles {n_cible}, sans département {ecart}, {round(time.time() - t0)} s")
    return man

if __name__ == "__main__":
    main(*sys.argv[1:5])
