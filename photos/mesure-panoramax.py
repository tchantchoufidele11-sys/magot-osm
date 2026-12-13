#!/usr/bin/env python3
# MAGOT-PHOTOS-GRATUITES — mesure M0 : photos de rue libres (Panoramax) autour des hôtels et restaurants OpenStreetMap de trois zones.
# Aucune clé. Mesure seulement. Les images restent sous la licence de chaque photo (CC BY-SA 4.0, licence ouverte Etalab… selon l'instance).
# Usage : python3 mesure-panoramax.py <heb FR.json.gz> <heb BE.json.gz> <explore FR.json.gz> <explore BE.json.gz> <dossier de sortie>
import gzip, io, json, math, os, sys, time, urllib.parse, urllib.request
from PIL import Image
API = "https://api.panoramax.xyz/api/search"; UA = {"User-Agent": "magot-osm (mesure ponctuelle)"}
ZONES = [("saint-valery", 50.1856, 1.6326, 10), ("abbeville", 50.1054, 1.8332, 10), ("bruges", 51.2093, 3.2247, 10)]
MAX_IMG = 70   # images gardées par zone (échantillon visuel)
def hav(a, b, c, d):
    p = math.pi / 180; x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742000 * math.asin(math.sqrt(x))
def cap(a, b, c, d):   # direction de (a,b) vers (c,d), en degrés depuis le nord
    p = math.pi / 180; y = math.sin((d - b) * p) * math.cos(c * p); x = math.cos(a * p) * math.sin(c * p) - math.sin(a * p) * math.cos(c * p) * math.cos((d - b) * p)
    return (math.degrees(math.atan2(y, x)) + 360) % 360
def get(params):
    u = API + "?" + urllib.parse.urlencode(params)
    for essai in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r: return json.load(r).get("features", [])
        except Exception as e:
            err = str(e)[:80]; time.sleep(2 + 3 * essai)
    return {"erreur": err}
def fiche(f, la, lo):
    p = f.get("properties") or {}; c = (f.get("geometry") or {}).get("coordinates") or [None, None]; io_ = p.get("pers:interior_orientation") or {}
    lic = next((l.get("title") or l.get("href") for l in f.get("links", []) if l.get("rel") == "license"), "") or p.get("license") or ""
    via = next((l.get("href") for l in f.get("links", []) if l.get("rel") == "via"), "")
    fov = io_.get("field_of_view"); A = f.get("assets") or {}
    return {"id": f.get("id"), "d": round(hav(la, lo, c[1], c[0]), 1) if c[0] is not None else None, "lat": c[1], "lng": c[0], "date": str(p.get("datetime") or "")[:10], "azimut": p.get("view:azimuth"), "fov": fov,
            "pano": bool(fov and fov >= 300) or p.get("type") == "equirectangular", "licence": str(p.get("license") or lic)[:60], "producteur": p.get("geovisio:producer") or ", ".join(x.get("name", "") for x in f.get("providers", [])),
            "instance": via, "sd": (A.get("sd") or {}).get("href"), "thumb": (A.get("thumb") or {}).get("href")}
def cibles(hebs, exps, la0, lo0, km):
    T = []
    for f in hebs:
        d = json.load(gzip.open(f, "rt", encoding="utf-8"))
        for l in d["lignes"]:
            if l[4] in ("hotel", "motel") and l[1] and not l[11] and abs(l[2] - la0) < 0.2 and hav(la0, lo0, l[2], l[3]) <= km * 1000: T.append({"osm": l[0], "nom": l[1], "type": "hôtel", "lat": l[2], "lng": l[3], "contour": l[0][0] != "n"})
    for f in exps:
        d = json.load(gzip.open(f, "rt", encoding="utf-8"))
        for l in d["lignes"]:
            if l[4] == "amenity" and l[5] == "restaurant" and l[1] and not l[9] and abs(l[2] - la0) < 0.2 and hav(la0, lo0, l[2], l[3]) <= km * 1000: T.append({"osm": l[0], "nom": l[1], "type": "restaurant", "lat": l[2], "lng": l[3], "contour": l[0][0] != "n"})
    vus = set(); return [t for t in sorted(T, key=lambda t: hav(la0, lo0, t["lat"], t["lng"])) if not (t["osm"] in vus or vus.add(t["osm"]))]
def image(c, t, chemin):
    try:
        with urllib.request.urlopen(urllib.request.Request(c["sd"] or c["thumb"], headers=UA), timeout=60) as r: im = Image.open(io.BytesIO(r.read())).convert("RGB")
        if c["pano"] and c["azimut"] is not None:   # panorama : on découpe la vue tournée vers l'établissement (± 50°), bande centrale
            w, h = im.size; rel = ((cap(c["lat"], c["lng"], t["lat"], t["lng"]) - c["azimut"] + 540) % 360) - 180; cx = w / 2 + rel / 360 * w; dw = w * 100 / 360
            im = Image.open(io.BytesIO(b"")) if False else Image.fromarray(__import__("numpy").roll(__import__("numpy").asarray(im), int(w / 2 - cx), axis=1)).crop((int(w / 2 - dw / 2), int(h * 0.25), int(w / 2 + dw / 2), int(h * 0.78)))
        im.thumbnail((720, 720)); im.save(chemin, "JPEG", quality=72); return True
    except Exception as e: c["erreur_image"] = str(e)[:80]; return False
def main(hf, hb, ef, eb, out):
    os.makedirs(out, exist_ok=True); R = {"date": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "api": API, "zones": {}}
    for z, la0, lo0, km in ZONES:
        T = cibles([hf, hb], [ef, eb], la0, lo0, km); os.makedirs(f"{out}/{z}", exist_ok=True); n_img = 0
        for i, t in enumerate(T):
            dla = 30 / 111000; dlo = 30 / (111000 * math.cos(t["lat"] * math.pi / 180))
            a = get({"bbox": f"{t['lng']-dlo},{t['lat']-dla},{t['lng']+dlo},{t['lat']+dla}", "limit": 100}); time.sleep(0.12)
            if isinstance(a, dict): t["erreur"] = a["erreur"]; continue
            P = [fiche(f, t["lat"], t["lng"]) for f in a]; P = [p for p in P if p["d"] is not None and p["d"] <= 30]
            t["a_30m"] = len(P); t["a_30m_dates"] = sorted(set(p["date"][:4] for p in P))
            if not P: continue
            o = get({"place_position": f"{t['lng']},{t['lat']}", "place_distance": "4-30", "place_fov_tolerance": 30, "limit": 30}); time.sleep(0.12)
            if isinstance(o, dict): t["erreur"] = o["erreur"]; continue
            C = [fiche(f, t["lat"], t["lng"]) for f in o]; C = [c for c in C if c["d"] is not None]
            t["orientees"] = len(C); t["orientees_depuis_2022"] = sum(1 for c in C if c["date"] >= "2022"); t["orientees_plates"] = sum(1 for c in C if not c["pano"])
            if not C: continue
            # choix : la plus récente parmi celles prises entre 6 et 25 m ; sinon la plus récente
            B = sorted([c for c in C if 6 <= c["d"] <= 25] or C, key=lambda c: c["date"], reverse=True)[0]; t["choix"] = B
            if n_img < MAX_IMG and (i % max(1, len(T) // 200) == 0):
                nom = f"{z}/{t['osm']}.jpg"
                if image(B, t, f"{out}/{nom}"): t["image"] = nom; n_img += 1
        R["zones"][z] = {"centre": [la0, lo0], "km": km, "cibles": T}
        print(z, ":", len(T), "cibles |", sum(1 for t in T if t.get("a_30m")), "avec une photo à moins de 30 m |", sum(1 for t in T if t.get("orientees")), "avec une photo tournée vers l'établissement |", n_img, "images gardées", flush=True)
    json.dump(R, open(f"{out}/mesure-panoramax.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
if __name__ == "__main__": main(*sys.argv[1:6])
