#!/bin/bash
# Bedeckungen und enge Begegnungen eines Jahres: stars_prepare.py -> occult (C, CSPICE) -> CSV
# Aufruf: run_occult.sh <SPICE_ROOT> <METAKERNEL> <STERNE_ORDNER> <JAHR> [STANDORT=KIELSTW]
#   STERNE_ORDNER: Originalkataloge, ueblich $HIMMEL_DATEN/quellen/stars (tools/himmel/bau_kataloge.sh)
# Ergebnis im aktuellen Ordner: OCCULT_<STANDORT>_<JAHR>.csv/.pdf/_Planeten.kml (+ _EN), Sternliste stars_occult.csv wird wiederverwendet
# Parallel: Mond in mehreren Sternteilen, jeder Planet in einem eigenen Prozess (AYEAR_JOBS, Standard Kerne - 2)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; SC=${3:?STERNE_ORDNER}; YEAR=${4:?JAHR}
SITE=${5:-KIELSTW}
# Standort: AYEAR_TZ, AYEAR_ORT_* aus der Umgebung (build/run_ort.sh), sonst aus der Ortsliste (tools/orte.py)
if [ -z "${AYEAR_ORT_LAT:-}" ] || [ -z "${AYEAR_ORT_LON:-}" ]; then
    orte_sh=$(python3 "$here/../orte.py" "$SITE" --sh | tr -d '\r') \
        || { echo "Standort $SITE fehlt in der Ortsliste (data/orte.json)" >&2; exit 1; }
    eval "$orte_sh"
fi
exe="$here/occult"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/occult.c" -nt "$exe" ] || [ "$here/../eclipse/erdrot.h" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -Wall -I"$SPICE_ROOT/include" -I"$here/../eclipse" "$here/occult.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi
if [ ! -s stars_occult.csv ] || [ "$here/stars_prepare.py" -nt stars_occult.csv ]; then
    python3 "$here/stars_prepare.py" "$SC" stars_occult.csv
fi
base="OCCULT_${SITE}_$YEAR"

N=${AYEAR_JOBS:-$(( $(nproc) > 3 ? $(nproc) - 2 : 1 ))}
M=$(( N > 9 ? N - 8 : 1 ))
teile=()
for ((i = 0; i < M; i++)); do teile+=("0 $i/$M"); done
for k in 1 2 3 4 5 6 7 8; do teile+=("$k 0/1"); done
pids=()
for ((i = 0; i < ${#teile[@]}; i++)); do
    read -r k t <<< "${teile[$i]}"
    "$exe" "$MK" "$YEAR" "$SITE" stars_occult.csv "$k" "$t" > "$base.teil$i" &
    pids+=($!)
    while [ "$(jobs -rp | wc -l)" -ge "$N" ]; do sleep 1; done
done
for p in "${pids[@]}"; do wait "$p"; done
head -1 "$base.teil0" > "$base.csv"
for ((i = 0; i < ${#teile[@]}; i++)); do grep -v '^ereignis,' "$base.teil$i" >> "$base.csv" || true; done
rm -f "$base".teil*

if [ -f "$here/plot_occult.py" ]; then
    pids=()
    for L in ${AYEAR_LANGS:-de en}; do      # je Sprache ein PDF und eine KML (englisch: _EN), Sprachen parallel
        (
            sfx=""; [ "$L" = en ] && sfx="_EN"
            AYEAR_LANG=$L python3 "$here/plot_occult.py" "$base.csv" --out "$base$sfx.pdf" --km "${KM:-300}" \
                --ne "${NATURAL_EARTH:-$here/../../../data/naturalearth}" "${@:6}"
            # Bedeckungszonen der Planetenbedeckungen (weltweit, fein um den Standort) fuer die Jahresseite
            AYEAR_LANG=$L python3 "$here/occult_karten.py" "$base.csv" "${base}_Planeten$sfx.kml" --km "${KM:-300}"
        ) &
        pids+=($!)
    done
    for p in "${pids[@]}"; do wait "$p"; done
fi
