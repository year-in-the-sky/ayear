#!/bin/bash
# Finsternisse eines Jahres: eclipse (C, CSPICE) -> CSV -> plot_eclipse.py -> PDF (eine Seite je Finsternis)
# Aufruf: run_eclipse.sh <SPICE_ROOT> <METAKERNEL> <JAHR> [STANDORT=KIELSTW] [weitere Plot-Optionen]
# NATURAL_EARTH: Ordner mit ne_50m_coastline/ne_110m_land/ne_50m_admin_0_boundary_lines_land.geojson
#   (Standard <ayear>/data/naturalearth, holen mit fetch_naturalearth.sh)
# Himmelsansichten (MOFI_*.png) mit tools/himmel; Kataloge aus HIMMEL_DATEN (Standard <ayear>/data/himmel)
# HIMMEL_ORDNER: Ordner der MOFI-Bilder (Standard himmel/ im aktuellen Ordner). Die Bilder sind geozentrisch und
#   haengen nur von der Zeitzone der Beschriftung ab: mehrere Standorte einer Zone teilen sich einen Ordner, vorhandene
#   Bilder werden nicht neu gezeichnet. Standort, Name und Zeitzone kommen aus data/orte.json (tools/orte.py).
# Ergebnis im aktuellen Ordner: ECLIPSE_<STANDORT>_<JAHR>.csv und .pdf
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; YEAR=${3:?JAHR}
SITE=${4:-KIELSTW}; shift $(( $# < 4 ? $# : 4 ))
# Standort: AYEAR_TZ, AYEAR_ORT_* aus der Umgebung (build/run_ort.sh), sonst aus der Ortsliste (tools/orte.py)
if [ -z "${AYEAR_ORT_LAT:-}" ] || [ -z "${AYEAR_ORT_LON:-}" ]; then
    orte_sh=$(python3 "$here/../orte.py" "$SITE" --sh | tr -d '\r') \
        || { echo "Standort $SITE fehlt in der Ortsliste (data/orte.json)" >&2; exit 1; }
    eval "$orte_sh"
fi
exe="$here/eclipse"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/eclipse.c" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -I"$SPICE_ROOT/include" "$here/eclipse.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi
base="ECLIPSE_${SITE}_$YEAR"
# Parallel (AYEAR_JOBS, Standard Kerne - 2): jeder Neu- und Vollmond (Kandidat) in einem eigenen Prozess,
# das Weltraster einer Sonnenfinsternis zusaetzlich in N Breitenbaender geteilt (das ist der teure Teil)
N=${AYEAR_JOBS:-$(( $(nproc) > 3 ? $(nproc) - 2 : 1 ))}
teile=()
while read -r j art; do
    art=${art%$'\r'}                            # das Windows-Programm schreibt CRLF
    if [ "$art" = s ]; then
        for ((r = 0; r < N; r++)); do teile+=("$j/$r/$N"); done
    else
        teile+=("$j")
    fi
done < <("$exe" "$MK" "$YEAR" "$SITE" anzahl)
pids=()
for ((i = 0; i < ${#teile[@]}; i++)); do
    "$exe" "$MK" "$YEAR" "$SITE" "${teile[$i]}" > "$base.teil$i" &
    pids+=($!)
    while [ "$(jobs -rp | wc -l)" -ge "$N" ]; do sleep 0.2; done
done
for p in "${pids[@]}"; do wait "$p"; done
head -1 "$base.teil0" > "$base.csv"
for ((i = 0; i < ${#teile[@]}; i++)); do grep -v '^ereignis,' "$base.teil$i" >> "$base.csv" || true; done
rm -f "$base".teil*
for L in ${AYEAR_LANGS:-de en}; do (          # Sprachen parallel; je Sprache ein PDF (englisch: _EN), Himmelsansichten je Sprache
    sfx=""; [ "$L" = en ] && sfx="_EN"
    # Himmelsansichten mit tools/himmel (matplotlib, SPICE ueber cspice.dll aus SPICE_ROOT und MK); PNG in himmel/
    export MK
    [ -f "$SPICE_ROOT/lib/cspice.dll" ] && export CSPICE_DLL="$SPICE_ROOT/lib/cspice.dll"
    hd=${HIMMEL_ORDNER:-himmel}
    AYEAR_LANG=$L python3 "$here/sky_eclipse.py" "$base.csv" "$hd" --site "$SITE"
    himmel=(--himmel "$hd")
    if [ -f "$here/plot_eclipse.py" ]; then
        ne=${NATURAL_EARTH:-$here/../../../data/naturalearth}
        AYEAR_LANG=$L python3 "$here/plot_eclipse.py" "$base.csv" --year "$YEAR" --out "$base$sfx.pdf" --ne "$ne" \
            "${himmel[@]}" "$@"
    fi
) & done
for p in $(jobs -p); do wait "$p" || exit 1; done
