#!/bin/bash
# Astrofoto-Dunkelheit: darkness (C, CSPICE) -> CSV -> plot_darkness.py -> PDF (3 Felder)
# Aufruf (MSYS2 UCRT64 oder Linux):
#   run_darkness.sh <SPICE_ROOT> <METAKERNEL> <JAHR> [STANDORT=KIELSTW] [weitere Plot-Optionen]
# Einstellungen per Umgebung (Standard): SUN (-18)  MOON (-5)  SUN2 (-12)  YMIN (16)  YMAX (33)
# Ergebnis im aktuellen Ordner: DARK_<STANDORT>_<JAHR>.csv und .pdf
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; YEAR=${3:?JAHR}
SITE=${4:-KIELSTW}; shift $(( $# < 4 ? $# : 4 ))
SUN=${SUN:--18}; MOON=${MOON:--5}; SUN2=${SUN2:--12}; YMIN=${YMIN:-16}; YMAX=${YMAX:-33}

exe="$here/darkness"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/darkness.c" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -I"$SPICE_ROOT/include" "$here/darkness.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi

base="DARK_${SITE}_$YEAR"
"$exe" "$MK" "$YEAR" "$SITE" "$SUN" "$MOON" "$SUN2" > "$base.csv"
for L in ${AYEAR_LANGS:-de en}; do (          # Sprachen parallel; je Sprache ein PDF (englisch: _EN)
    sfx=""; [ "$L" = en ] && sfx="_EN"
    AYEAR_LANG=$L python3 "$here/plot_darkness.py" "$base.csv" --year "$YEAR" --out "$base$sfx.pdf" \
        --sun "$SUN" --moon "$MOON" --sun2 "$SUN2" --ymin "$YMIN" --ymax "$YMAX" "$@"
) & done
for p in $(jobs -p); do wait "$p" || exit 1; done
