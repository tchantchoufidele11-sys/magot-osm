#!/usr/bin/env python3
# OV-1 — fabrication de la base Magot à partir d'Overture Maps (thème « places ») : lieux d'Explore et des courses (jeu « lieux »), hébergements (jeu « heb »).
# Données Overture Maps Foundation (licence CDLA Permissive 2.0 ; sources d'origine citées dans chaque fiche).
# Aucune décision métier : ni doublon, ni fusion, ni affichage. La fabrication garde les catégories de fabrication/tab-overture.json (décisions de Loïc
# et de GPT du 15 déc. 2026) et recopie le reste. Le moteur de l'app décide.
# Format des fiches : « magot-lieux/1 », mêmes 19 champs que la base OpenStreetMap (fabriquer.py), source « ov ».
# Usage : python3 overture.py <sortie> <version|auto> [--bbox xmin,ymin,xmax,ymax] [--seuil OCTETS] [--pas DEGRES] [--precedent manifeste.json] [--accepter]
#                                [--source DOSSIER_PARQUET_LOCAL] [--contours FICHIER_WKB|aucun]
import hashlib, json, math, os, re, sys, time, collections, shutil

ICI = os.path.dirname(os.path.abspath(__file__)); TAB = json.load(open(os.path.join(ICI, "tab-overture.json"), encoding="utf-8"))
CHAMPS = ["id", "nom", "lat", "lng", "pays", "pays_possibles", "t", "num", "rue", "cp", "ville", "pays_declare", "tel", "site", "etat", "fin", "maj", "version", "unite"]
FORMAT = "magot-lieux/1"; BASE = "ov"
ATTRIBUTION = "© Overture Maps Foundation et ses sources (voir « src » dans chaque fiche)"; LICENCE = "par fournisseur d'origine : CDLA Permissive 2.0, Apache 2.0 (Foursquare), CC0 1.0 (AllThePlaces) — détail dans manifeste.json (« licences ») et LICENCES.txt"
BUCKET = "overturemaps-us-west-2"
EXCLUS = set(TAB["exclus"])
# Licences par fournisseur d'origine (docs.overturemaps.org/attribution, relu le 15 déc. 2026) ; chaque fiche nomme ses fournisseurs dans t.src
LICENCES = {"Meta": "CDLA Permissive 2.0 — Data from Meta.", "Microsoft": "CDLA Permissive 2.0 — Data from Microsoft.", "PinMeTo": "CDLA Permissive 2.0 — Data from PinMeTo.",
            "Krick": "CDLA Permissive 2.0 — Data from Krick.", "RenderSEO": "CDLA Permissive 2.0 — Data from RenderSEO.", "DAC": "CDLA Permissive 2.0 — Data from DAC.",
            "BrightQuery": "CDLA Permissive 2.0 — Data from BrightQuery.", "Birdeye": "CDLA Permissive 2.0 — Data from Birdeye.", "Uberall": "CDLA Permissive 2.0 — Data from Uberall.",
            "OpenTravel Alliance": "CDLA Permissive 2.0 — Data from OpenTravel Alliance.",
            "Foursquare": "Apache 2.0 — Copyright 2024 Foursquare Labs, Inc. All rights reserved. Données transformées au schéma Overture (NOTICE : https://docs.overturemaps.org/attribution/).",
            "AllThePlaces": "CC0 1.0 — Data from AllThePlaces.", "Overture": "CDLA Permissive 2.0 — Overture Maps Foundation.",
            "pays (contours)": "ODbL — © OpenStreetMap contributors, Overture Maps Foundation (thème divisions ; sert seulement au calcul du pays)"}

def classer(basic, primaire):
    """(jeu, type équivalent) ou None : la fiche n'entre pas dans la base. Exclusions d'abord, puis taxonomy.primary, puis repli encadré sur basic_category."""
    basic = basic or ""; primaire = primaire or ""
    if primaire in EXCLUS or basic in EXCLUS: return None
    if primaire in TAB["heb_primaire"]: return ("heb", TAB["heb_primaire"][primaire])
    if primaire in TAB["primaire"]: return ("lieux", TAB["primaire"][primaire])
    if basic in TAB["par_basic"]:
        g, motif = TAB["par_basic"][basic]
        if not primaire or re.search(motif, primaire): return ("lieux", g)
    if basic in TAB["heb_par_basic"] and not primaire: return ("heb", TAB["heb_par_basic"][basic])
    return None

ETATS = {"permanently_closed": "ferme:overture", "temporarily_closed": "temporaire:overture"}

def fiche(r, version):
    """Ligne de la base (sans le pays calculé) ou (None, motif)."""
    cl = classer(r.get("b") or "", r.get("t") or "")
    if not cl: return None, "catégorie hors table"
    jeu, g = cl; nom = str(r.get("nom") or "").strip()
    if not nom: return None, jeu + " : sans nom, écarté"
    lat, lng = r.get("y"), r.get("x")
    if lat is None or lng is None or not (-90 <= lat <= 90 and -180 <= lng <= 180): return None, jeu + " : position absente, écarté"
    a = (r.get("adr") or [{}])[0] or {}; S = [s for s in (r.get("src") or []) if s]
    t = {"ov": r.get("t") or r.get("b") or ""}
    if jeu == "heb":
        if g: t["tourism"] = g   # même clé que le jeu « heb » OpenStreetMap : le moteur lit la tuile comme pour OSM
    else: t["g"] = g             # type équivalent de la table Google du moteur
    if r.get("c") is not None: t["conf"] = round(float(r["c"]), 2)
    src = "+".join(sorted(set(str(s.get("dataset") or "") for s in S if s.get("dataset"))))
    if src: t["src"] = src
    if r.get("marque"): t["marque"] = r["marque"]
    tel = (r.get("tel") or [""])[0] or ""; site = (r.get("web") or [""])[0] or ""
    maj = max([str(s.get("update_time") or "")[:10] for s in S] or [""])
    etat = ETATS.get(r.get("s") or "", "")
    return (jeu, ["ov:" + str(r["id"]), nom, round(float(lat), 6), round(float(lng), 6), "", "", t, "", a.get("freeform") or "", a.get("postcode") or "",
                  a.get("locality") or "", str(a.get("country") or "").upper(), tel, site, etat, "", maj, version, ""]), None

# ---------- découpage : cases de « pas » degrés (niveau 1), coupées en quatre tant qu'un fichier dépasse le seuil ----------
def case_de(lat, lng, niv, pas):
    p = pas / (2 ** (niv - 1)); return (niv, math.floor((lat + 90) / p), math.floor((lng + 180) / p))
def nom_case(c): return "d%d_%d_%d" % c
def bbox_case(c, pas):
    p = pas / (2 ** (c[0] - 1)); return [round(c[2] * p - 180, 6), round(c[1] * p - 90, 6), round((c[2] + 1) * p - 180, 6), round((c[1] + 1) * p - 90, 6)]
def corps(jeu, c, version, lignes):
    return json.dumps({"format": FORMAT, "base": BASE, "jeu": jeu, "case": nom_case(c), "version": version, "attribution": ATTRIBUTION, "licence": LICENCE,
                       "champs": CHAMPS, "lignes": lignes}, ensure_ascii=False, separators=(",", ":")).encode()
def decouper(lignes, seuil, pas, niv=1, niv_max=12):
    """Découpage géographique seul. Un objet n'est écrit que dans une case. Taille mesurée sur le fichier réel (en-tête compris)."""
    G = collections.defaultdict(list)
    for l in lignes: G[case_de(l[2], l[3], niv, pas)].append(l)
    out = {}
    for c, L in G.items():
        L.sort(key=lambda l: l[0])
        if niv < niv_max and len(L) > 1 and len(corps("lieux", c, "0000-00-00.0", L)) + 64 > seuil: out.update(decouper(L, seuil, pas, niv + 1, niv_max))
        else: out[c] = L
    return out

# ---------- pays par position (contours Overture divisions, sous-type country), calcul vectorisé ----------
class PaysMonde:
    """Même règle que Pays (fabriquer.py) : pays du contour qui contient le point ; pays possibles à moins de ~1 km ; un seul pays à ~1 km -> ce pays ;
    aucun : un seul pays à ~5 km -> ce pays. Monde entier."""
    def __init__(self, codes, geoms, marge=0.01):
        import shapely
        from shapely.strtree import STRtree
        self.codes = codes; self.geoms = geoms; self.marge = marge; self.arbre = STRtree(geoms)
        for g in geoms: shapely.prepare(g)   # contours préparés : test vectorisé ~1 000 fois plus rapide que la requête de l'arbre point par point
    def de_tous(self, lats, lngs):
        import numpy as np, shapely
        n = len(lats); X = np.array(lngs, dtype=float); Y = np.array(lats, dtype=float); pts = shapely.points(X, Y)
        dans = [set() for _ in range(n)]; proches = [set() for _ in range(n)]; loin = [set() for _ in range(n)]
        if n == 0: return []
        m = 5 * self.marge
        for k in self.arbre.query(shapely.box(X.min() - m, Y.min() - m, X.max() + m, Y.max() + m)).tolist():   # contours qui touchent la zone des points
            g = self.geoms[k]; c = self.codes[k]
            pl = np.nonzero(shapely.dwithin(g, pts, m))[0]
            if not len(pl): continue
            for i in pl.tolist(): loin[i].add(c)
            pp = pl[shapely.dwithin(g, pts[pl], self.marge)]
            for i in pp.tolist(): proches[i].add(c)
            if len(pp):
                for i in pp[shapely.intersects(g, pts[pp])].tolist(): dans[i].add(c)
        out = []
        for i in range(n):
            pays = sorted(dans[i])[0] if dans[i] else ""; poss = sorted(proches[i])
            if not pays and len(poss) == 1: out.append((poss[0], ""))
            elif not pays and not poss:
                L = sorted(loin[i]); out.append((L[0], "") if len(L) == 1 else ("", ",".join(L)))
            else: out.append((pays, "" if (len(poss) <= 1 and pays) else ",".join(poss)))
        return out

def charger_contours(fs, release, cache):
    """Contours des pays (Overture divisions, division_area, sous-type country), simplifiés à ~3 m comme contours.py. Mis en cache (WKB)."""
    import pyarrow.dataset as ds, shapely
    from shapely import wkb
    if cache and os.path.exists(cache):
        D = json.load(open(cache)); return D["codes"], [wkb.loads(bytes.fromhex(h)) for h in D["wkb"]]
    d = ds.dataset(f"{BUCKET}/release/{release}/theme=divisions/type=division_area/", filesystem=fs, format="parquet")
    t0 = time.time(); print("contours : lecture de", len(d.files), "fichiers", flush=True)
    t = d.to_table(columns=["country", "subtype", "geometry"], filter=ds.field("subtype") == "country")
    print(f"contours : {t.num_rows} contours lus en {time.time()-t0:.0f} s", flush=True)
    codes, geoms = [], []
    for c, g in zip(t.column("country").to_pylist(), t.column("geometry").to_pylist()):
        if not c or g is None: continue
        G = wkb.loads(g).simplify(0.00003, preserve_topology=True)
        if not G.is_empty: codes.append(c); geoms.append(G)
    if cache: json.dump({"codes": codes, "wkb": [shapely.to_wkb(g, hex=True) for g in geoms]}, open(cache, "w"))
    return codes, geoms

# ---------- lecture d'Overture ----------
def lire(fs, chemin, bbox, rapport):
    import pyarrow.dataset as ds
    d = ds.dataset(chemin, filesystem=fs, format="parquet")
    prim = sorted(set(TAB["primaire"]) | set(TAB["heb_primaire"])); basics = sorted(set(TAB["par_basic"]) | set(TAB["heb_par_basic"]))   # tri final par classer()
    filtre = ds.field("taxonomy", "primary").isin(prim) | ds.field("basic_category").isin(basics)
    if bbox:
        x0, y0, x1, y1 = bbox
        filtre = filtre & (ds.field("bbox", "xmin") >= x0) & (ds.field("bbox", "xmin") < x1) & (ds.field("bbox", "ymin") >= y0) & (ds.field("bbox", "ymin") < y1)
    cols = {"id": ds.field("id"), "nom": ds.field("names", "primary"), "b": ds.field("basic_category"), "t": ds.field("taxonomy", "primary"), "c": ds.field("confidence"),
            "s": ds.field("operating_status"), "x": ds.field("bbox", "xmin"), "y": ds.field("bbox", "ymin"), "adr": ds.field("addresses"), "tel": ds.field("phones"),
            "web": ds.field("websites"), "marque": ds.field("brand", "names", "primary"), "src": ds.field("sources")}
    for rb in d.scanner(columns=cols, filter=filtre, batch_size=100000).to_batches():
        D = rb.to_pydict(); K = list(D)
        for i in range(rb.num_rows): yield {k: D[k][i] for k in K}

def _bbox_nom(c, pas):
    n, r, k = (int(x) for x in c[1:].split("_")); return bbox_case((n, r, k), pas)
def controle(A, man):
    """Écarts anormaux entre la version précédente A et la nouvelle (audit GPT d'OV-1) : jeu disparu, fabrication régionale à la place d'une mondiale,
    perte de plus de 10 % sur un jeu ou un pays, case disparue ou vidée (une case recoupée ou regroupée n'est pas une perte)."""
    al = []
    if A.get("couverture", "monde") == "monde" and man.get("couverture") != "monde":
        al.append(f"fabrication régionale ({man.get('couverture')}) à la place de la couverture mondiale")
    pa_, pb_ = A.get("pas_base_degres", 2), man.get("pas_base_degres", 2)
    for jeu, a in A["jeux"].items():
        b = man["jeux"].get(jeu)
        if not b: al.append(f"jeu « {jeu} » disparu ({a.get('fiches')} fiches)"); continue
        if a.get("fiches", 0) >= 50 and b["fiches"] < 0.9 * a["fiches"]: al.append(f"{jeu} : {a['fiches']} → {b['fiches']} fiches (perte de plus de 10 %)")
        for p_, n in (a.get("par_pays") or {}).items():
            m = b["par_pays"].get(p_, 0)
            if n >= 50 and m < 0.9 * n: al.append(f"{jeu}, pays {p_} : {n} → {m} fiches (perte de plus de 10 %)")
        nb = {c: v[0] for c, v in (b.get("par_case") or {}).items()}; bb = {c: _bbox_nom(c, pb_) for c in nb}
        for c, (n, _) in (a.get("par_case") or {}).items():
            if n < 20: continue
            if c in nb: m = nb[c]
            else:
                x0, y0, x1, y1 = _bbox_nom(c, pa_); e = 1e-9
                fines = [k for k, q in bb.items() if q[0] >= x0 - e and q[2] <= x1 + e and q[1] >= y0 - e and q[3] <= y1 + e]
                larges = [k for k, q in bb.items() if q[0] <= x0 + e and q[2] >= x1 - e and q[1] <= y0 + e and q[3] >= y1 - e]
                m = sum(nb[k] for k in fines) if fines else (max(nb[k] for k in larges) if larges else 0)
            if m < 0.5 * n: al.append(f"{jeu}, case {c} : {n} → {m} fiches (case disparue ou vidée de plus de 50 %)")
    return al

def fabriquer(out, version, lignes_source, contours, seuil, pas, precedent=None, accepter=False, journal=print, couverture="monde"):
    R = []
    def P(*a):
        s = " ".join(str(x) for x in a); R.append(s); journal(s)
    t0 = time.time(); C = collections.Counter(); ferm = collections.Counter()
    tmp = os.path.join(out, "_cases"); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    tampon = collections.defaultdict(list); nt = 0
    def vider():
        for k, L in tampon.items():
            with open(os.path.join(tmp, k + ".jsonl"), "a", encoding="utf-8") as f: f.write("".join(json.dumps(l, ensure_ascii=False, separators=(",", ":")) + "\n" for l in L))
        tampon.clear()
    # 1. tri en cases de « pas » degrés, sur disque (la mémoire ne tient pas le monde entier)
    for r in lignes_source:
        f, motif = fiche(r, version)
        if not f: C[motif] += 1; continue
        jeu, l = f; C[jeu + " : fiches écrites"] += 1
        if l[14]: ferm[jeu + " " + l[14]] += 1
        _, rr, cc = case_de(l[2], l[3], 1, pas); tampon[f"{jeu}_{rr}_{cc}"].append(l); nt += 1
        if nt % 500000 == 0: vider(); journal(f"  … {nt} fiches, {time.time()-t0:.0f} s")
    vider()
    P(f"== Overture {version} : {nt} fiches retenues en {time.time()-t0:.0f} s")
    for k in sorted(C): P(f"  {k} : {C[k]}")
    P("  fermetures (preuve Overture « operating_status ») :", dict(sorted(ferm.items())))
    # 2. pays, découpage, fichiers
    man = {"format": "magot-manifeste/1", "base": BASE, "version": version, "attribution": ATTRIBUTION, "licence": LICENCE, "format_lignes": FORMAT, "champs": CHAMPS,
           "seuil_octets": seuil, "pas_base_degres": pas, "nom_des_cases": "d<niveau>_<rangée>_<colonne> ; niveau 1 = pas_base_degres, chaque niveau coupe en quatre",
           "table": hashlib.md5(json.dumps(TAB, sort_keys=True).encode()).hexdigest(), "couverture": couverture, "licences": LICENCES, "jeux": {}}
    fichiers = sorted(os.listdir(tmp)); idx = collections.defaultdict(list); par_pays = collections.defaultdict(collections.Counter)
    incertain = collections.Counter(); sans_pays = collections.Counter(); diff = collections.Counter(); ids = collections.defaultdict(list); tot = collections.Counter()
    t1 = time.time()
    for q_, nf in enumerate(fichiers):
        if q_ % 200 == 0: journal(f"  … case {q_}/{len(fichiers)}, {time.time()-t1:.0f} s")
        jeu = nf.split("_")[0]
        L = [json.loads(x) for x in open(os.path.join(tmp, nf), encoding="utf-8")]
        if contours is not None:
            for l, (p, pp) in zip(L, contours.de_tous([l[2] for l in L], [l[3] for l in L])): l[4], l[5] = p, pp
        for l in L:
            par_pays[jeu][l[4] or "(sans pays)"] += 1; incertain[jeu] += bool(l[5]); sans_pays[jeu] += not l[4]
            diff[jeu] += bool(l[4] and l[11] and l[4] != l[11]); ids[jeu].append(l[0])
        d = os.path.join(out, BASE, version, jeu); os.makedirs(d, exist_ok=True)
        for c, LL in decouper(L, seuil, pas).items():
            b = corps(jeu, c, version, LL); open(os.path.join(d, nom_case(c) + ".json"), "wb").write(b); tot[jeu] += len(b)
            idx[jeu].append({"case": nom_case(c), "niveau": c[0], "bbox": bbox_case(c, pas), "n": len(LL), "octets": len(b), "md5": hashlib.md5(b).hexdigest(),
                             "ids": hashlib.md5(",".join(l[0] for l in LL).encode()).hexdigest()})
        os.remove(os.path.join(tmp, nf))
    shutil.rmtree(tmp, ignore_errors=True)
    for jeu in sorted(idx):
        X = sorted(idx[jeu], key=lambda x: x["case"]); d = os.path.join(out, BASE, version, jeu)
        json.dump({"format": "magot-index/1", "base": BASE, "jeu": jeu, "version": version, "pas_base_degres": pas, "cases": X}, open(os.path.join(d, "index.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, separators=(",", ":"))
        oc = sorted(x["octets"] for x in X); q = lambda p: oc[min(len(oc) - 1, int(p * len(oc)))] if oc else 0; n = sum(x["n"] for x in X)
        man["jeux"][jeu] = {"fiches": n, "cases": len(X), "octets": tot[jeu], "par_pays": dict(sorted(par_pays[jeu].items())),
                            "par_niveau": dict(sorted(collections.Counter(x["niveau"] for x in X).items())), "empreinte_ids": hashlib.md5(",".join(sorted(ids[jeu])).encode()).hexdigest(),
                            "par_case": {x["case"]: [x["n"], x["ids"]] for x in X}}
        P(f"== jeu « {jeu} » : {n} fiches, {len(X)} fichiers, {tot[jeu]/1e6:.1f} Mo | par fichier : médiane {q(.5)//1000} ko, 90e centile {q(.9)//1000} ko, maximum {(oc[-1] if oc else 0)//1000} ko"
          f" | au-dessus du seuil de {seuil//1000} ko : {sum(1 for o in oc if o > seuil)} (case d'une seule fiche, ou niveau maximal)")
        P("   cases par niveau :", man["jeux"][jeu]["par_niveau"])
        P("   sans pays calculé :", sans_pays[jeu], "| pays incertain (à moins de ~1 km d'un contour) :", incertain[jeu], "| pays déclaré par Overture différent du pays calculé :", diff[jeu])
        P("   pays les plus fournis :", par_pays[jeu].most_common(12))
    P("== fichiers à publier :", sum(len(v) for v in idx.values()) + len(idx) + 3, "(limite de l'offre gratuite de Cloudflare Pages : 20 000 par site ; 25 Mio par fichier)")
    # 3. contrôle de mise à jour : par pays, par case (même règle que la base OpenStreetMap)
    alertes = controle(json.load(open(precedent, encoding="utf-8")), man) if precedent else []
    if precedent:
        P("== contrôle par rapport à la version précédente :", "aucun écart anormal" if not alertes else f"{len(alertes)} écart(s)")
        for a_ in alertes[:30]: P("   ALERTE", a_)
    json.dump(man, open(os.path.join(out, BASE, version, "manifeste.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(out, BASE, version, "rapport.txt"), "w", encoding="utf-8").write("\n".join(R) + "\n")
    if alertes and not accepter: print("DÉPÔT REFUSÉ : écarts anormaux (relancer avec --accepter après examen)"); sys.exit(3)
    json.dump({"format": "magot-service/1", "base": BASE, "version": version, "couverture": couverture}, open(os.path.join(out, BASE, "en-service.json"), "w", encoding="utf-8"))
    open(os.path.join(out, BASE, "LICENCES.txt"), "w", encoding="utf-8").write("Base Magot « ov » — données Overture Maps Foundation, licences par fournisseur d'origine (voir « src » dans chaque fiche) :\n" +
        "\n".join(f"- {k} : {v}" for k, v in LICENCES.items()) + "\n")
    return man

def main(a):
    out, version = a[0], a[1]; opt = {}; i = 2
    while i < len(a):
        if a[i] == "--accepter": opt["accepter"] = True; i += 1
        else: opt[a[i][2:]] = a[i + 1]; i += 2
    import pyarrow.fs as pafs
    if opt.get("source"): fs = pafs.LocalFileSystem(); chemin = opt["source"]; release = version
    else:
        fs = pafs.S3FileSystem(anonymous=True, region="us-west-2")
        rel = sorted(x.path.split("/")[-1] for x in fs.get_file_info(pafs.FileSelector(BUCKET + "/release/")) if x.type == pafs.FileType.Directory)
        release = rel[-1] if version == "auto" else version
        if release not in rel: print("version absente d'Overture :", release, "— disponibles :", rel); sys.exit(2)
        chemin = f"{BUCKET}/release/{release}/theme=places/type=place/"
    bbox = [float(x) for x in opt["bbox"].split(",")] if opt.get("bbox") else None
    if opt.get("seulement") == "contours":
        codes, geoms = charger_contours(fs, release, opt.get("contours")); print("contours en cache :", len(geoms), "(", len(set(codes)), "pays )"); return
    contours = None
    if opt.get("contours") != "aucun":
        t0 = time.time(); codes, geoms = charger_contours(fs, release, opt.get("contours")); contours = PaysMonde(codes, geoms)
        print(f"contours de pays : {len(geoms)} ({len(set(codes))} pays) en {time.time()-t0:.0f} s", flush=True)
    fabriquer(out, release, lire(fs, chemin, bbox, None), contours, int(opt.get("seuil", 1_000_000)), float(opt.get("pas", 2)), opt.get("precedent"), opt.get("accepter", False),
              journal=lambda s: print(s, flush=True), couverture="monde" if not bbox else "zone " + opt["bbox"])

if __name__ == "__main__": main(sys.argv[1:])
