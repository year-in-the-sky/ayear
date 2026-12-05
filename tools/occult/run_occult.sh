#!/bin/bash
# Bedeckungen und enge Begegnungen eines Jahres: stars_prepare.py -> occult (C, CSPICE) -> CSV
# Aufruf: run_occult.sh <SPICE_ROOT> <METAKERNEL> <STARCHARTER_DIR> <JAHR> [STANDORT=KIELSTW]
# Ergebnis im aktuellen Ordner: OCCULT_<STANDORT>_<JAHR>.csv/.pdf/_Planeten.kml (+ _EN), Sternliste stars_occult.csv wird wiederverwendet
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; SC=${3:?STARCHARTER_DIR}; YEAR=${4:?JAHR}
SITE=${5:-KIELSTW}
exe="$here/occult"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/occult.c" -nt "$exe" ] || [ "$here/../eclipse/erdrot.h" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -Wall -I"$SPICE_ROOT/include" -I"$here/../eclipse" "$here/occult.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi
[ -f stars_occult.csv ] || python3 "$here/stars_prepare.py" "$SC" stars_occult.csv
base="OCCULT_${SITE}_$YEAR"
"$exe" "$MK" "$YEAR" "$SITE" stars_occult.csv > "$base.csv"
if [ -f "$here/plot_occult.py" ]; then
    for L in ${AYEAR_LANGS:-de en}; do      # je Sprache ein PDF (englisch: _EN)
        sfx=""; [ "$L" = en ] && sfx="_EN"
        AYEAR_LANG=$L python3 "$here/plot_occult.py" "$base.csv" --out "$base$sfx.pdf" --km "${KM:-300}" \
            --ne "${NATURAL_EARTH:-$here/../../../data/naturalearth}" "${@:6}"
        # Bedeckungszonen der Planetenbedeckungen im Umkreis als KML (Leaflet-Karte der Jahresseite)
        AYEAR_LANG=$L python3 "$here/occult_karten.py" "$base.csv" "${base}_Planeten$sfx.kml" --km "${KM:-300}"
    done
fi
