#!/bin/bash
# Kleinplaneten eines Jahres: Bahnen -> Tycho-2-Auswahl -> Sichtbarkeit und Bedeckungen (CSV) -> PDF
# Aufruf: run_asteroids.sh <SPICE_ROOT> <METAKERNEL> <ASTEROIDEN_ORDNER> <TYCHO2_ORDNER> <JAHR> [STANDORT=KIELSTW] [KM=300]
#   ASTEROIDEN_ORDNER: aus fetch_asteroids.py (SPK je Kleinplanet + asteroids.csv), z. B. <ayear>/data/asteroids
#   TYCHO2_ORDNER: tyc2.dat.NN.gz, z. B. <star-charter>/data/stars/tycho2
# Ergebnis im aktuellen Ordner: ASTEROIDS_<STANDORT>_<JAHR>.csv/.pdf/_Bedeckungen.kml (Zwischendateien ast_bahn.csv, ast_sterne.csv)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; AD=${3:?ASTEROIDEN}; TY=${4:?TYCHO2}; YEAR=${5:?JAHR}
SITE=${6:-KIELSTW}; KM=${7:-300}
exe="$here/asteroids"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/asteroids.c" -nt "$exe" ] || [ "$here/../eclipse/erdrot.h" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -I"$SPICE_ROOT/include" -I"$here/../eclipse" "$here/asteroids.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi
"$exe" "$MK" "$YEAR" "$SITE" "$AD" bahn > ast_bahn.csv
python3 "$here/tycho_select.py" ast_bahn.csv "$TY" ast_sterne.csv
base="ASTEROIDS_${SITE}_$YEAR"
# parallel in N Prozessen (AYEAR_JOBS, Standard: Kerne - 2), je Prozess jeder N-te Kleinplanet
N=${AYEAR_JOBS:-$(( $(nproc) > 3 ? $(nproc) - 2 : 1 ))}
pids=()
for ((k = 0; k < N; k++)); do
    "$exe" "$MK" "$YEAR" "$SITE" "$AD" ast_sterne.csv "$KM" "$k/$N" > "$base.teil$k" &
    pids+=($!)
done
for p in "${pids[@]}"; do wait "$p"; done
cat "$base.teil0" > "$base.csv"
for ((k = 1; k < N; k++)); do cat "$base.teil$k" >> "$base.csv"; done
rm -f "$base".teil*
for L in ${AYEAR_LANGS:-de en}; do (          # Sprachen parallel; je Sprache PDF und KML (englisch: _EN)
    sfx=""; [ "$L" = en ] && sfx="_EN"
    if [ -f "$here/plot_asteroids.py" ]; then
        sc=()
        [ -n "${STARCHARTER:-}" ] && sc=(--starcharter "$STARCHARTER")
        AYEAR_LANG=$L python3 "$here/plot_asteroids.py" "$base.csv" --out "$base$sfx.pdf" --km "$KM" \
            --katalog "$AD/asteroids.csv" --ne "${NATURAL_EARTH:-$here/../../../data/naturalearth}" "${sc[@]}"
    fi
    # Schattenpfade im Umkreis als KML (Google Earth, Leaflet-Karte der Jahresseite)
    AYEAR_LANG=$L python3 "$here/ast_kml.py" "$base.csv" "${base}_Bedeckungen$sfx.kml" --km "$KM"
) & done
for p in $(jobs -p); do wait "$p" || exit 1; done
