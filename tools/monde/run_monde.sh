#!/bin/bash
# Helle Monde von Jupiter, Saturn und Mars: monde (C, CSPICE) -> MONDE_<JAHR>.csv und monde_<JAHR>.json
# Aufruf (MSYS2 UCRT64 oder Linux):
#   run_monde.sh <SPICE_ROOT> <METAKERNEL> <JAHR> [MONDKERNEL-ORDNER]
# Mondkernel (NAIF generic_kernels/spk/satellites): jup365.bsp, sat441.bsp, mar099s.bsp; Standard
# <Ordner des Metakernels>/spk/monde. Ortsunabhaengig (geozentrisch), Ergebnis im aktuellen Ordner.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; YEAR=${3:?JAHR}
KD=${4:-$(dirname "$MK")/spk/monde}
for k in jup365.bsp sat441.bsp mar099s.bsp; do
    [ -f "$KD/$k" ] || { echo "Mondkernel fehlt: $KD/$k (NAIF generic_kernels/spk/satellites/$k)" >&2; exit 1; }
done

exe="$here/monde"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/monde.c" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -I"$SPICE_ROOT/include" "$here/monde.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi
m() { cygpath -m "$1" 2>/dev/null || echo "$1"; }
"$exe" "$(m "$MK")" "$YEAR" "MONDE_$YEAR.csv" "monde_$YEAR.json" \
    "$(m "$KD/jup365.bsp")" "$(m "$KD/sat441.bsp")" "$(m "$KD/mar099s.bsp")"
echo "MONDE_$YEAR.csv: $(($(wc -l < "MONDE_$YEAR.csv") - 1)) Zeilen, monde_$YEAR.json: $(wc -c < "monde_$YEAR.json") Bytes"
