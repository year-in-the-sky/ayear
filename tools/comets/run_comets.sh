#!/bin/bash
# Kometen eines Jahres: comets (C, CSPICE) -> CSV -> plot_comets.py -> PDF
# Aufruf: run_comets.sh <SPICE_ROOT> <METAKERNEL> <CometEls.txt> <JAHR> [STANDORT=KIELSTW] [GRENZMAG=12]
#   CometEls.txt: https://www.minorplanetcenter.net/iau/MPCORB/CometEls.txt (vorher holen, ~160 KB)
#   STARCHARTER: star-charter-Ordner; wenn gesetzt, Bahnkarten fuer Kometen bis 10 mag
# Ergebnis im aktuellen Ordner: COMETS_<STANDORT>_<JAHR>.csv und .pdf, Karten in kometen/
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; ELS=${3:?CometEls.txt}; YEAR=${4:?JAHR}
SITE=${5:-KIELSTW}; GRENZ=${6:-12}
exe="$here/comets"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/comets.c" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -I"$SPICE_ROOT/include" "$here/comets.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi
base="COMETS_${SITE}_$YEAR"
# erloschene Kometen und Bruchstuecke weglassen; periodische Kometen einer anderen Erscheinung mit gestoerter
# Bahn von JPL Horizons (zwischengespeichert neben CometEls.txt), siehe fetch_comets.py
python3 "$here/fetch_comets.py" "$ELS" "$YEAR" "$base.els" "${base}_bahnquelle.csv" --grenze "$GRENZ"
"$exe" "$MK" "$YEAR" "$SITE" "$base.els" "$GRENZ" > "$base.csv"
sc=()
[ -n "${STARCHARTER:-}" ] && sc=(--starcharter "$STARCHARTER")
for L in ${AYEAR_LANGS:-de en}; do (          # Sprachen parallel; je Sprache ein PDF (englisch: _EN)
    sfx=""; [ "$L" = en ] && sfx="_EN"
    AYEAR_LANG=$L python3 "$here/plot_comets.py" "$base.csv" --out "$base$sfx.pdf" --quellen "${base}_bahnquelle.csv" "${sc[@]}"
) & done
for p in $(jobs -p); do wait "$p" || exit 1; done
