#!/bin/bash
# Daten fuer die interaktiven Diagramme der Webseite, je Ort:
#   sky (C, CSPICE) -> SKY_<STANDORT>_<JAHR>.csv, dann export_web.py -> WEB_<STANDORT>_<JAHR>.json
#   (Sichtbarkeitsdiagramm, Mondkalender, Daemmerung, Auf-/Untergaenge)
# Die Daten der Himmelsansicht (HIMMEL_<JAHR>.json) sind ortsunabhaengig und entstehen einmal je Jahr in
# run_year.sh (tools/himmel/export.py).
# Aufruf (MSYS2 UCRT64 oder Linux), im Ergebnisordner des Orts, nach den Teilen sicht und mond:
#   run_web.sh <SPICE_ROOT> <METAKERNEL> <JAHR> [STANDORT=KIELSTW]
# AYEAR_ORT_NAME (aus run_ort.sh): Name des Orts fuer die JSON, sonst "STW Kiel"
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; YEAR=${3:?JAHR}; SITE=${4:-KIELSTW}

exe="$here/sky"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/sky.c" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -I"$SPICE_ROOT/include" "$here/sky.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi
"$exe" "$MK" "$YEAR" "$SITE" > "SKY_${SITE}_$YEAR.csv"
python3 "$here/export_web.py" . --year "$YEAR" --site "$SITE" --site-name "${AYEAR_ORT_NAME:-STW Kiel}"
