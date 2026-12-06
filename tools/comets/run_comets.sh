#!/bin/bash
# Kometen eines Jahres: comets (C, CSPICE) -> CSV -> plot_comets.py -> PDF
# Aufruf: run_comets.sh <SPICE_ROOT> <METAKERNEL> <CometEls.txt> <JAHR> [STANDORT=KIELSTW] [GRENZMAG=12]
#   CometEls.txt: https://www.minorplanetcenter.net/iau/MPCORB/CometEls.txt (vorher holen, ~160 KB)
#   HIMMEL_DATEN: Sternkataloge fuer die Aufsuchkarten (tools/himmel), Standard $AYEAR/data/himmel
# Ergebnis im aktuellen Ordner: COMETS_<STANDORT>_<JAHR>.csv und .pdf
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; ELS=${3:?CometEls.txt}; YEAR=${4:?JAHR}
SITE=${5:-KIELSTW}; GRENZ=${6:-12}
# Standort: AYEAR_TZ, AYEAR_ORT_* aus der Umgebung (build/run_ort.sh), sonst aus der Ortsliste (tools/orte.py)
if [ -z "${AYEAR_ORT_LAT:-}" ] || [ -z "${AYEAR_ORT_LON:-}" ]; then
    orte_sh=$(python3 "$here/../orte.py" "$SITE" --sh | tr -d '\r') \
        || { echo "Standort $SITE fehlt in der Ortsliste (data/orte.json)" >&2; exit 1; }
    eval "$orte_sh"
fi
exe="$here/comets"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/comets.c" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -I"$SPICE_ROOT/include" "$here/comets.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi
base="COMETS_${SITE}_$YEAR"
# erloschene Kometen und Bruchstuecke weglassen; periodische Kometen einer anderen Erscheinung mit gestoerter
# Bahn von JPL Horizons (zwischengespeichert neben CometEls.txt), siehe fetch_comets.py
python3 "$here/fetch_comets.py" "$ELS" "$YEAR" "$base.els" "${base}_bahnquelle.csv" --grenze "$GRENZ"
"$exe" "$MK" "$YEAR" "$SITE" "$base.els" "$GRENZ" > "$base.csv"
for L in ${AYEAR_LANGS:-de en}; do (          # Sprachen parallel; je Sprache ein PDF (englisch: _EN)
    sfx=""; [ "$L" = en ] && sfx="_EN"
    AYEAR_LANG=$L python3 "$here/plot_comets.py" "$base.csv" --out "$base$sfx.pdf" --quellen "${base}_bahnquelle.csv" --ort "$SITE" --jahr "$YEAR"
) & done
for p in $(jobs -p); do wait "$p" || exit 1; done
