#!/usr/bin/env bash
# WD-0 : mesure seule. Tranches réparties dans le grand fichier Wikidata, une par une ; rien n'est publié ni gardé.
set -euo pipefail
S=${1:-wd0-sortie}; NOMBRE=${NOMBRE:-12}; OCTETS=${OCTETS:-100000000}; BASE=${BASE:-https://dumps.wikimedia.org/wikidatawiki}; UA="magot-osm/1.0 (https://github.com/tchantchoufidele11-sys/magot-osm; mesure ponctuelle)"
mkdir -p "$S" t; D=$(dirname "$0")
if [ -z "${SANS_POSITIONS:-}" ]; then curl -sfL --retry 3 -A "$UA" -o t/geo.gz "$BASE/latest/wikidatawiki-latest-geo_tags.sql.gz"; ls -l t/geo.gz; node "$D/mesure.mjs" positions t/geo.gz "$S/positions.json"; rm t/geo.gz; fi
U="$BASE/entities/latest-all.json.bz2"; curl -sfLI --retry 3 -H "Accept-Encoding: identity" -A "$UA" "$U" | tr -d '\r' > t/tete; TOTAL=$(grep -i '^content-length:' t/tete | tail -1 | awk '{print $2}'); DATE=$(grep -i '^last-modified:' t/tete | tail -1 | cut -d' ' -f2-); ETAG=$(grep -i '^etag:' t/tete | tail -1 | awk '{print $2}'); echo "fichier : $TOTAL octets, $DATE, $ETAG"; [ "$TOTAL" -gt $((OCTETS * NOMBRE)) ]
# WD-01 : une tranche n'est acceptée que si le serveur répond 206, avec EXACTEMENT les octets demandés, du même fichier (même ETag, même taille totale). Les en-têtes sont lus AVANT le contenu, et la lecture est
# coupée à la taille de la tranche plus un octet : un serveur qui ignore la demande ne peut jamais faire télécharger les 100 Go.
refus() { echo "tranche refusée : $1"; exit 1; }
tranche() { local e code cr et i; for i in 1 2 3; do rm -f t/h t/r/m.bz2; : > t/h
    { curl -sL --max-time 1800 -A "$UA" -H "Range: bytes=$1-$2" -H "If-Match: $ETAG" -D t/h "$U" || true; } | head -c $((OCTETS + 1)) > t/r/m.bz2 || true
    # seules comptent les en-têtes de la dernière réponse (après redirection)
    e=$(tr -d '\r' < t/h | awk '/^HTTP\//{t=""} {t=t $0 "\n"} END{printf "%s", t}'); code=$(echo "$e" | head -1 | awk '{print $2}'); cr=$(echo "$e" | grep -i '^content-range:' | head -1 | sed 's/^[^:]*: *//' || true); et=$(echo "$e" | grep -i '^etag:' | head -1 | awk '{print $2}' || true)
    case "$code" in ''|429|5??) sleep $((i * ${PAUSE:-20})); continue;; esac
    [ "$code" = 206 ] || refus "réponse $code au lieu de 206"
    [ "$cr" = "bytes $1-$2/$TOTAL" ] || refus "Content-Range « $cr » au lieu de « bytes $1-$2/$TOTAL »"
    [ "$et" = "$ETAG" ] || refus "le fichier a changé pendant la mesure ($et au lieu de $ETAG)"
    [ "$(stat -c %s t/r/m.bz2)" = "$OCTETS" ] && return 0; sleep $((i * ${PAUSE:-20})); done; refus "incomplète après trois essais (réponse ${code:-aucune})"; }
[ -n "$TOTAL" ] && [ -n "$ETAG" ] || refus "taille ou version du fichier absente"; case "$ETAG" in W/*) refus "version faible : $ETAG";; esac
DEB=$(command -v lbzip2 || command -v bzip2); TT=0; TD=0; LUS=0
for n in $(seq 0 $((NOMBRE - 1))); do A=$(( TOTAL / NOMBRE * n + TOTAL / NOMBRE / 2 )); B=$((A + OCTETS - 1)); rm -rf t/r; mkdir t/r
  a=$(date +%s%N); tranche "$A" "$B"; b=$(date +%s%N); TT=$((TT + b - a))
  # une tranche commence au milieu d'un bloc : bzip2recover remet chaque bloc entier dans son propre petit fichier
  (cd t/r && bzip2recover m.bz2 > /dev/null 2>&1) || true; rm t/r/m.bz2; ls t/r | wc -l
  # le premier et le dernier bloc sont coupés : écartés ; les autres se suivent
  (cd t/r && ls | sort | sed '1d;$d' | xargs cat > ../blocs.bz2); LUS=$((LUS + $(stat -c %s t/blocs.bz2))); a=$(date +%s%N); "$DEB" -dc t/blocs.bz2 > t/m.json; b=$(date +%s%N); TD=$((TD + b - a)); node --max-old-space-size=6000 "$D/mesure.mjs" morceau t/m.json "$S/m$n.json"; rm -f t/m.json t/blocs.bz2; done
echo "{\"nombre\":$NOMBRE,\"octets\":$OCTETS,\"lus\":$LUS,\"total\":$TOTAL,\"date\":\"$DATE\",\"secondesTelechargement\":$(awk "BEGIN{print $TT/1e9}"),\"secondesDecompression\":$(awk "BEGIN{print $TD/1e9}")}" > "$S/tranches.json"
node "$D/mesure.mjs" bilan "$S"
