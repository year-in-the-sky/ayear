#!/bin/bash
# Finsternisse eines Jahres: eclipse (C, CSPICE) -> CSV -> plot_eclipse.py -> PDF (eine Seite je Finsternis)
# Aufruf: run_eclipse.sh <SPICE_ROOT> <METAKERNEL> <JAHR> [STANDORT=KIELSTW] [weitere Plot-Optionen]
# NATURAL_EARTH: Ordner mit ne_50m_coastline/ne_110m_land/ne_50m_admin_0_boundary_lines_land.geojson
#   (Standard <ayear>/data/naturalearth, holen mit fetch_naturalearth.sh)
# STARCHARTER: star-charter-Ordner (Fork, gebaut); wenn gesetzt, kommen Himmelsansichten dazu
# Ergebnis im aktuellen Ordner: ECLIPSE_<STANDORT>_<JAHR>.csv und .pdf
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; YEAR=${3:?JAHR}
SITE=${4:-KIELSTW}; shift $(( $# < 4 ? $# : 4 ))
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
    himmel=()
    if [ -n "${STARCHARTER:-}" ]; then
        # Himmelsansichten mit star-charter (Fork mit SPICE); PNG und .sch in himmel/
        AYEAR_LANG=$L python3 "$here/sky_eclipse.py" "$base.csv" "$STARCHARTER" himmel --site "$SITE"
        himmel=(--himmel himmel)
    fi
    if [ -f "$here/plot_eclipse.py" ]; then
        ne=${NATURAL_EARTH:-$here/../../../data/naturalearth}
        AYEAR_LANG=$L python3 "$here/plot_eclipse.py" "$base.csv" --year "$YEAR" --out "$base$sfx.pdf" --ne "$ne" \
            "${himmel[@]}" "$@"
    fi
) & done
for p in $(jobs -p); do wait "$p" || exit 1; done
