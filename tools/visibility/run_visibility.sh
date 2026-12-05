#!/bin/bash
# Sichtbarkeits-Chart bauen: visibility (C, CSPICE) -> CSV + Hoehenraster -> plot_visibility.py -> PDF
# Aufruf (MSYS2 UCRT64 oder Linux):
#   run_visibility.sh <SPICE_ROOT> <METAKERNEL> <OBJEKT> <JAHR> [STANDORT=KIELSTW] [weitere Plot-Optionen]
# Einstellungen per Umgebung (Standard in Klammern):
#   HORIZON (0)  SUN_HORIZON (=HORIZON, -6 = buergerliche Daemmerung)
#   ZONE (MEZ = Kurven MEZ, Sommerzeit grau mit MESZ-Achse; oder fester Offset wie +1)
#   YMIN (15.75 = 15:45, Sonnenuntergang im Dezember)  YMAX (33 = 9:00 Folgetag)  STEP (10 min Raster)  CONTOUR (5 Grad)
# Beispiele:
#   run_visibility.sh .../toolkit-mingw/cspice .../kernels/ayear.tm MERCURY 2027
#   YMIN=12 YMAX=36 run_visibility.sh ... JUPITER 2027
# Ergebnis im aktuellen Ordner: <OBJEKT>_<JAHR>.csv, <OBJEKT>_<JAHR>_hoehe.csv, <OBJEKT>_<JAHR>.pdf
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; OBJ=${3:?OBJEKT}; YEAR=${4:?JAHR}
SITE=${5:-KIELSTW}; shift $(( $# < 5 ? $# : 5 ))
HORIZON=${HORIZON:-0}; SUN_HORIZON=${SUN_HORIZON:-$HORIZON}
ZONE=${ZONE:-MEZ}; YMIN=${YMIN:-15.75}; YMAX=${YMAX:-33}; STEP=${STEP:-10}; CONTOUR=${CONTOUR:-5}
case "${ZONE^^}" in MEZ|CET|EU) OFFSET=1 ;; *) OFFSET=$ZONE ;; esac

exe="$here/visibility"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/visibility.c" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -I"$SPICE_ROOT/include" "$here/visibility.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi

base="${OBJ// /_}_$YEAR"
"$exe" "$MK" "$OBJ" "$YEAR" "$SITE" "$HORIZON" "$SUN_HORIZON" \
    --grid "${base}_hoehe.csv" --offset "$OFFSET" --ymin "$YMIN" --ymax "$YMAX" --step "$STEP" > "$base.csv"
for L in ${AYEAR_LANGS:-de en}; do (          # Sprachen parallel; je Sprache ein PDF (englisch: _EN)
    sfx=""; [ "$L" = en ] && sfx="_EN"
    AYEAR_LANG=$L python3 "$here/plot_visibility.py" "$base.csv" --year "$YEAR" --out "$base$sfx.pdf" \
        --zone "$ZONE" --ymin "$YMIN" --ymax "$YMAX" --grid "${base}_hoehe.csv" --contour-step "$CONTOUR" \
        --horizon "$HORIZON" --sun-horizon "$SUN_HORIZON" "$@"
) & done
for p in $(jobs -p); do wait "$p" || exit 1; done
