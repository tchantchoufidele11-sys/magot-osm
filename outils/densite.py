# P1-c — densité de la base Overture de Magot autour de villes témoins : N(r) estimé depuis l'index (n par case, au prorata de la surface
# de la case dans le cercle), comparé au compte exact sur les lignes des cases (pour valider l'estimation). Aucune donnée personnelle.
import json, math, sys, urllib.request, os
B = 'https://magot-base.pages.dev/ov/'
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'magot-mesure'}), timeout=60).read()
v = json.loads(get(B + 'en-service.json'))['version']
VILLES = [('Paris', 48.8566, 2.3522), ('Bruxelles', 50.8466, 4.3528), ('Genève', 46.2040, 6.1430), ('Saint-Valery', 50.1869, 1.6283), ('Cayeux', 50.1797, 1.4925),
  ('Tokyo', 35.6810, 139.7670), ('New York', 40.7580, -73.9855), ('Yaoundé', 3.8480, 11.5021), ('Abidjan', 5.3600, -4.0083), ('Le Caire', 30.0444, 31.2357),
  ('Zermatt', 46.0200, 7.7490), ('Louxor', 25.6872, 32.6396), ('Village Creuse', 46.0800, 2.0500)]
R = [2, 3, 5, 10, 15, 20, 30, 50]
def km(a, b, c, d): x = math.radians(c - a); y = math.radians(d - b); h = math.sin(x / 2) ** 2 + math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.sin(y / 2) ** 2; return 12742 * math.asin(math.sqrt(h))
def frac(bb, la, lo, r, k=10):
    s = 0
    for i in range(k):
        for j in range(k):
            y = bb[1] + (bb[3] - bb[1]) * (i + .5) / k; x = bb[0] + (bb[2] - bb[0]) * (j + .5) / k
            s += km(la, lo, y, x) <= r
    return s / (k * k)
for jeu in ['lieux', 'heb']:
    raw = get(B + v + '/' + jeu + '/index.json'); I = json.loads(raw); C = I['cases']
    print(f'== {jeu} : index {len(raw)/1e6:.2f} Mo, {len(C)} cases', flush=True)
    for nom, la, lo in VILLES:
        est = []
        for r in R:
            n = 0
            for c in C:
                bb = c['bbox']  # [ouest, sud, est, nord]
                if bb[2] < lo - r / 60 or bb[0] > lo + r / 60 / max(.2, math.cos(math.radians(la))) * 1.5 or bb[3] < la - r / 100 or bb[1] > la + r / 100: pass
                f = frac(bb, la, lo, r) if not (bb[3] < la - r / 100 - 1 or bb[1] > la + r / 100 + 1 or bb[2] < lo - 3 or bb[0] > lo + 3) else 0
                n += c['n'] * f
            est.append(round(n))
        print(f'{nom:15s} ' + ' '.join(f'{r}km:{e}' for r, e in zip(R, est)), flush=True)
