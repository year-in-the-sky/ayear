#!/bin/bash
# ayear: Gesamtlauf ueber mehrere Jahre (MSYS2 UCRT64 oder Linux)
#
# Aufruf: alle_jahre.sh <VON> <BIS> [--holen] [--straenge N] [weitere Optionen fuer run_year.sh, z. B. --nur ...]
#   --holen       vorab einmal holen.sh fuer alle Jahre (CometEls.txt nur einmal, dann je Jahr SPK und Kometen)
#   --straenge N  N Jahre gleichzeitig (Standard 1). Das erste Jahr laeuft immer allein vorweg, damit die
#                 C-Programme in tools/ einmal uebersetzt sind, bevor parallele Laeufe sie benutzen.
# Ablauf: [holen] -> orte_kernel.py einmal -> run_year.sh je Jahr (ohne Netz) -> Zusammenfassung.
# Protokoll je Jahr in CHARTS/<J>/lauf.log; Umgebung wie run_year.sh.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
VON=${1:?VON}; BIS=${2:?BIS}; shift 2
HOLEN=0; N=1; REST=()
while [ $# -gt 0 ]; do
    case "$1" in
        --holen) HOLEN=1 ;;
        --straenge) N=$2; shift ;;
        *) REST+=("$1") ;;
    esac
    shift
done
export AYEAR=${AYEAR:-$(cygpath -u "${USERPROFILE:-$HOME}" 2>/dev/null || echo "$HOME")/rechner/ayear}
export AYEAR_ORTE=${AYEAR_ORTE:-$AYEAR/data/orte.json}
export SPICE_ROOT=${SPICE_ROOT:-$AYEAR/spice/toolkit-mingw/cspice}
export MK=${MK:-$AYEAR/spice/kernels/ayear.tm}
export CHARTS=${CHARTS:-$AYEAR/charts}
JAHRE=($(seq "$VON" "$BIS"))
t0=$SECONDS
echo "ayear Gesamtlauf ${VON}-${BIS}, $N Straenge ($(date))"

if [ $HOLEN = 1 ]; then
    bash "$here/holen.sh" "${JAHRE[@]}" || echo "holen: nicht alles geholt, betroffene Teile scheitern mit Hinweis"
fi
python3 "$here/spice/orte_kernel.py" --orte "$AYEAR_ORTE" --kernels "$(dirname "$MK")" --spice-root "$SPICE_ROOT" \
    > /dev/null || { echo "orte_kernel.py fehlgeschlagen" >&2; exit 1; }
export AYEAR_ORTE_KERNEL_FERTIG=1

jahr() {
    mkdir -p "$CHARTS/$1"
    bash "$here/run_year.sh" "$1" "${REST[@]}" > "$CHARTS/$1/lauf.log" 2>&1
    echo "== $1 fertig ($(date +%H:%M:%S))"
}
jahr "${JAHRE[0]}"
laufend=0
for J in "${JAHRE[@]:1}"; do
    jahr "$J" &
    laufend=$((laufend + 1))
    if [ $laufend -ge "$N" ]; then wait -n; laufend=$((laufend - 1)); fi
done
wait

echo; echo "Zusammenfassung ${VON}-${BIS} ($(( (SECONDS - t0) / 60 )) min)"
for J in "${JAHRE[@]}"; do
    f=$(grep -h FEHLER "$CHARTS/$J"/log/*.status 2>/dev/null | sed "s/^/  $J: /")
    [ -n "$f" ] && echo "$f" || echo "  $J: ok"
done
