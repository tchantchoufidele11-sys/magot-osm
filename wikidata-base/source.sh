#!/usr/bin/env bash
# WD-1 : choisit UNE version du fichier Wikidata pour toute la fabrication (adresse, taille, empreinte ETag). source.sh NOMBRE SORTIE.json
set -euo pipefail
NOMBRE=$1; S=$2; BASE=${BASE:-https://dumps.wikimedia.org/wikidatawiki}; UA="magot-osm/1.0 (https://github.com/tchantchoufidele11-sys/magot-osm)"
tete() { curl -sfLI --retry 3 -H "Accept-Encoding: identity" -A "$UA" "$1" | tr -d '\r'; }; champ() { grep -i "^$1:" <<< "$T" | tail -1 | cut -d' ' -f2-; }
U="$BASE/entities/latest-all.json.bz2"; T=$(tete "$U"); TOTAL=$(champ content-length); ETAG=$(champ etag); DATE=$(champ last-modified)
[ -n "$TOTAL" ] && [ -n "$ETAG" ] && [ -n "$DATE" ] || { echo "taille, version ou date absente"; exit 1; }; case "$ETAG" in W/*) echo "version faible"; exit 1;; esac
# « latest » peut changer pendant la fabrication : on préfère l'adresse datée du MÊME fichier (même taille, même ETag)
for i in $(seq 0 8); do J=$(date -u -d "$DATE -$i day" +%Y%m%d); V="$BASE/entities/$J/wikidata-$J-all.json.bz2"; T=$(tete "$V" 2>/dev/null || true); if [ "$(champ etag || true)" = "$ETAG" ] && [ "$(champ content-length || true)" = "$TOTAL" ]; then U=$V; break; fi; done
python3 - "$U" "$TOTAL" "$ETAG" "$DATE" "$NOMBRE" "$(date -u -d "$DATE" +%Y-%m-%d)" > "$S" <<'P'
import json,sys
a=sys.argv; print(json.dumps(dict(adresse=a[1],total=int(a[2]),etag=a[3],date=a[4],nombre=int(a[5]),jour=a[6])))
P
cat "$S"
