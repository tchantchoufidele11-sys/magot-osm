#!/usr/bin/env bash
# WD-1 : une tranche. tranche.sh NUMERO SOURCE.json CITES.txt SORTIE   (rien n'est publié)
set -euo pipefail
N=$1; SRC=$2; CITES=$3; S=$4; D=$(dirname "$0"); UA="magot-osm/1.0 (https://github.com/tchantchoufidele11-sys/magot-osm)"; lire() { python3 -c "import json,sys;print(json.load(open(sys.argv[1]))[sys.argv[2]])" "$SRC" "$1"; }
U=$(lire adresse); TOTAL=$(lire total); ETAG=$(lire etag); NB=$(lire nombre); AVANT=${AVANT:-4000000}; APRES=${APRES:-40000000}; PAS=${PAS:-500000000}
A=$(( TOTAL * N / NB )); B=$(( TOTAL * (N + 1) / NB )); D0=$(( A > AVANT ? A - AVANT : 0 )); F0=$(( B + APRES < TOTAL ? B + APRES : TOTAL )); mkdir -p "$S"; T=$(mktemp -d "${TRAVAIL:-/tmp}/wd1.XXXX"); trap 'rm -rf "$T"' EXIT
refus() { echo "::error::tranche $N refusée : $1"; exit 1; }
# chaque morceau : réponse 206, exactement les octets demandés, du même fichier. Lecture coupée à la taille attendue plus un octet.
morceau() { local i e code cr et t=$(( $2 - $1 + 1 )); for i in 1 2 3 4 5; do : > "$T/h"; { curl -sL --max-time 3600 --speed-limit 10000 --speed-time 120 -A "$UA" -H "Range: bytes=$1-$2" -H "If-Match: $ETAG" -D "$T/h" "$U" || true; } | head -c $((t + 1)) > "$T/m" || true
    e=$(tr -d '\r' < "$T/h" | awk '/^HTTP\//{t=""} {t=t $0 "\n"} END{printf "%s", t}'); code=$(head -1 <<< "$e" | awk '{print $2}'); cr=$(grep -i '^content-range:' <<< "$e" | head -1 | sed 's/^[^:]*: *//' || true); et=$(grep -i '^etag:' <<< "$e" | head -1 | awk '{print $2}' || true)
    case "$code" in ''|429|5??) sleep $((i * ${PAUSE:-30})); continue;; esac; [ "$code" = 206 ] || refus "réponse $code au lieu de 206"; [ "$cr" = "bytes $1-$2/$TOTAL" ] || refus "Content-Range « $cr »"; [ "$et" = "$ETAG" ] || refus "le fichier a changé ($et au lieu de $ETAG)"
    [ "$(stat -c %s "$T/m")" = "$t" ] && { cat "$T/m" >> "$T/f"; return 0; }; sleep $((i * ${PAUSE:-30})); done; refus "morceau $1-$2 incomplet après cinq essais (réponse ${code:-aucune})"; }
: > "$T/f"; a=$(date +%s); for ((p = D0; p < F0; p += PAS)); do q=$(( p + PAS < F0 ? p + PAS - 1 : F0 - 1 )); morceau $p $q; done; rm -f "$T/m"; b=$(date +%s); echo "tranche $N : octets $A à $B, téléchargée en $((b - a)) s"
TM=""; [ -x /usr/bin/time ] && TM="/usr/bin/time -f découpage:%MKo,%es"; $TM "${DECOUPE:-$D/decoupe}" "$T/f" "$D0" "$A" "$B" "$TOTAL" "$S/decoupe.json" | node --max-old-space-size=3000 "$D/tranche.mjs" "$N" "$CITES" "$S"; cp "$SRC" "$S/source.json"; echo "tranche $N : lue en $(( $(date +%s) - b )) s"
