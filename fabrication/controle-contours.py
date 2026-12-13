#!/usr/bin/env python3
# Contrôle des contours sur des lieux connus : la fabrication s'arrête si un seul est placé dans le mauvais pays. Usage : python3 controle-contours.py <pays.geojson>
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from fabriquer import Pays
P = Pays(sys.argv[1]); mal = 0
CAS = [("Ferney-Voltaire, Hôtel de France", 46.25568, 6.110959, "FR"), ("Ferney-Voltaire, Appart'City", 46.261101, 6.112438, "FR"), ("Genève, centre", 46.2044, 6.1432, "CH"), ("Annemasse, centre", 46.1944, 6.2376, "FR"),
       ("Saint-Genis-Pouilly, ibis", 46.23531, 6.02653, "FR"), ("Nyon", 46.3833, 6.2396, "CH"), ("Bâle, centre", 47.5596, 7.5886, "CH"), ("Saint-Louis (Haut-Rhin)", 47.5890, 7.5590, "FR"), ("Weil am Rhein", 47.5936, 7.6208, "DE"),
       ("Lille, centre", 50.6366, 3.0635, "FR"), ("Mouscron", 50.7450, 3.2064, "BE"), ("Bruges", 51.2093, 3.2247, "BE"), ("Le Crotoy, port", 50.214875, 1.628926, "FR"), ("Saint-Valery-sur-Somme, Le 1066", 50.186902, 1.638003, "FR"),
       ("Menton", 43.7745, 7.4975, "FR"), ("Vintimille", 43.7912, 7.6076, "IT"), ("Monaco", 43.7384, 7.4246, "MC"), ("Hendaye", 43.3585, -1.7740, "FR"), ("Irun", 43.3390, -1.7894, "ES"), ("Luxembourg-ville", 49.6116, 6.1319, "LU"), ("Vaduz", 47.1410, 9.5209, "LI")]
for nom, la, lo, att in CAS:
    p, pp = P.de(la, lo); bon = p == att; mal += not bon
    print(("OK    " if bon else "ECHEC ") + f"{nom} : pays calculé {p or '(aucun)'}" + (f", pays possibles {pp}" if pp else "") + ("" if bon else f" — attendu {att}"))
print(f"{len(CAS) - mal}/{len(CAS)}"); sys.exit(1 if mal else 0)
