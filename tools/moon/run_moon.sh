#!/bin/bash
# Mondphase und Winkeldurchmesser: moon (C, CSPICE) -> CSV -> plot_moon.py -> PDF
# Aufruf (MSYS2 UCRT64 oder Linux):
#   run_moon.sh <SPICE_ROOT> <METAKERNEL> <JAHR> [STANDORT=KIELSTW] [weitere Plot-Optionen]
# EVENING_UTC (21 = 22:00 MEZ): Uhrzeit fuer die Phasenscheiben im Kalender
# Ergebnis im aktuellen Ordner: MOON_<STANDORT>_<JAHR>.csv und .pdf
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; YEAR=${3:?JAHR}
SITE=${4:-KIELSTW}; shift $(( $# < 4 ? $# : 4 ))
EVENING_UTC=${EVENING_UTC:-21}

exe="$here/moon"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/moon.c" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -I"$SPICE_ROOT/include" "$here/moon.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi

base="MOON_${SITE}_$YEAR"
"$exe" "$MK" "$YEAR" "$SITE" "$EVENING_UTC" > "$base.csv"
for L in ${AYEAR_LANGS:-de en}; do (          # Sprachen parallel; je Sprache ein PDF (englisch: _EN)
    sfx=""; zn=MEZ; [ "$L" = en ] && { sfx="_EN"; zn=CET; }
    AYEAR_LANG=$L python3 "$here/plot_moon.py" "$base.csv" --year "$YEAR" --out "$base$sfx.pdf" \
        --evening "$(printf "%02d:00 $zn" $(( (EVENING_UTC + 1) % 24 )))" "$@"
) & done
for p in $(jobs -p); do wait "$p" || exit 1; done
