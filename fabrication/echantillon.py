#!/usr/bin/env python3
# Copie, pour examen, les fichiers de case qui contiennent quelques villes. Usage : python3 echantillon.py <dossier version> <dossier de sortie>
import json, os, shutil, sys
V, OUT = sys.argv[1], sys.argv[2]
VILLES = {"saint-valery": (50.1856, 1.6326), "abbeville": (50.1054, 1.8332), "paris": (48.8566, 2.3522), "lille": (50.6366, 3.0635), "bruges": (51.2093, 3.2247), "bruxelles": (50.8467, 4.3525),
          "geneve": (46.2044, 6.1432), "annemasse": (46.1944, 6.2376), "bale": (47.5596, 7.5886), "saint-louis": (47.5890, 7.5590), "zermatt": (46.0207, 7.7491), "gueret (rural)": (46.1717, 1.8717)}
for jeu in ("heb", "lieux"):
    I = json.load(open(f"{V}/{jeu}/index.json", encoding="utf-8")); os.makedirs(f"{OUT}/{jeu}", exist_ok=True)
    for nom, (la, lo) in VILLES.items():
        for c in I["cases"]:
            b = c["bbox"]
            if b[0] <= lo < b[2] and b[1] <= la < b[3]:
                shutil.copy(f"{V}/{jeu}/{c['case']}.json", f"{OUT}/{jeu}/{c['case']}.json"); print(jeu, nom, c["case"], "niveau", c["niveau"], c["n"], "fiches,", c["octets"] // 1000, "ko")
