#!/bin/bash
# ayear: alle Netz-Abrufe vor den Rechenlaeufen, damit run_year.sh/run_ort.sh danach ohne Netz durchgehen.
#
# Aufruf: holen.sh <JAHR> [JAHR ...] [--ohne-els]
#   1. MPC CometEls.txt (~160 KB) einmal fuer alle Jahre (--ohne-els: vorhandene Datei behalten)
#   2. je Jahr: JPL-Horizons-SPK der ~300 groessten Kleinplaneten (data/asteroids/<J>, ~30 MB, Vorhandenes bleibt)
#      und die Horizons-Bahnen der Kometen, deren MPC-Elemente zu einer anderen Erscheinung gehoeren
#      (data/comets/horizons/<J>, siehe tools/comets/fetch_comets.py --holen)
# Die Kometen-Auswahl haengt von CometEls.txt ab: nach einem neuen CometEls.txt immer auch die Jahre holen.
# Umgebung wie run_year.sh (AYEAR, Standard %USERPROFILE%/rechner/ayear). Exitcode 1, wenn ein Abruf scheiterte.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
T="$here/tools"
export AYEAR=${AYEAR:-$(cygpath -u "${USERPROFILE:-$HOME}" 2>/dev/null || echo "$HOME")/rechner/ayear}
ELS=$AYEAR/data/comets/CometEls.txt
GRENZ=${GRENZ:-12}      # wie run_comets.sh

JAHRE=(); ELS_HOLEN=1
for a in "$@"; do
    case "$a" in
        --ohne-els) ELS_HOLEN=0 ;;
        --*) echo "unbekannte Option $a" >&2; exit 2 ;;
        *) JAHRE+=("$a") ;;
    esac
done
[ ${#JAHRE[@]} -gt 0 ] || { echo "Aufruf: holen.sh <JAHR> [JAHR ...] [--ohne-els]" >&2; exit 2; }

fehler=0
tmp=$(mktemp -d)
mkdir -p "$(dirname "$ELS")"
if [ $ELS_HOLEN = 1 ]; then
    if curl -fsS --retry 3 -o "$ELS.neu" https://www.minorplanetcenter.net/iau/MPCORB/CometEls.txt; then
        mv "$ELS.neu" "$ELS"; echo "CometEls.txt geholt ($(wc -l < "$ELS") Kometen)"
    else
        echo "CometEls.txt: Abruf gescheitert, behalte $( [ -f "$ELS" ] && date -r "$ELS" +%F || echo 'nichts')"
        rm -f "$ELS.neu"; fehler=1
    fi
fi
[ -f "$ELS" ] || { echo "CometEls.txt fehlt: $ELS" >&2; exit 1; }

for J in "${JAHRE[@]}"; do
    echo "== $J: Kleinplaneten"
    AD=$AYEAR/data/asteroids/$J
    mkdir -p "$AD"
    python3 "$T/asteroids/fetch_asteroids.py" "$AD" --jahr "$J" --groesste 300 || { echo "   $J: Kleinplaneten FEHLER"; fehler=1; }
    echo "== $J: Kometen (Horizons)"
    python3 "$T/comets/fetch_comets.py" "$ELS" "$J" --holen --grenze "$GRENZ" || { echo "   $J: Kometen FEHLER"; fehler=1; }
    # Probe wie im Rechenlauf (ohne Netz): fehlt noch etwas, scheitert sie mit Liste
    python3 "$T/comets/fetch_comets.py" "$ELS" "$J" "$tmp/probe.els" "$tmp/probe.csv" --grenze "$GRENZ" 2>&1 \
        | tail -n 2 | sed 's/^/   /'
    [ "${PIPESTATUS[0]}" = 0 ] || fehler=1
done
rm -rf "$tmp"
exit $fehler
