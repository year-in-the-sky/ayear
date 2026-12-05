#!/bin/bash
# ayear: alle Himmelsereignisse eines Jahres fuer einen Standort in einem Lauf (MSYS2 UCRT64 oder Linux)
#
# Aufruf: run_year.sh <JAHR> [STANDORT=KIELSTW] [--holen] [--nur teil,teil,...]
#   --holen  vorher frische Eingangsdaten aus dem Netz holen (MPC CometEls.txt ~160 KB,
#            JPL Horizons: SPK der ~300 groessten Kleinplaneten fuer Dez. Vorjahr bis Jan. Folgejahr, ~30 MB)
#   --nur    nur diese Teile: sicht dunkel mond finsternis sofi bedeckung kometen kleinplaneten
#
# Umgebung (Standard = %USERPROFILE%/rechner/ayear):
#   AYEAR        Datenwurzel mit spice/, star-charter/, data/          ($USERPROFILE/rechner/ayear)
#   SPICE_ROOT   CSPICE-Toolkit (include/, lib/cspice.a)               ($AYEAR/spice/toolkit-mingw/cspice)
#   MK           Metakernel                                            ($AYEAR/spice/kernels/ayear.tm)
#   STARCHARTER  star-charter-Fork, gebaut                             ($AYEAR/star-charter)
#   OUT          Arbeits- und Ergebnisordner                           ($AYEAR/charts/<JAHR>)
#   KM           Umkreis fuer Kleinplaneten-Bedeckungen in km          (300)
#
# Ergebnis: alle CSV/PDF/KML im Ordner OUT, die Veroeffentlichungsdateien (PDF, KML) zusaetzlich in OUT/ergebnis/,
# Protokoll je Teil in OUT/log/, Zusammenfassung am Ende. Ein fehlgeschlagener Teil haelt die anderen nicht auf.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
T="$here/tools"

YEAR=${1:?JAHR}; shift
SITE=KIELSTW
if [ $# -gt 0 ] && [[ "$1" != --* ]]; then SITE=$1; shift; fi
HOLEN=0; NUR=""
while [ $# -gt 0 ]; do
    case "$1" in
        --holen) HOLEN=1 ;;
        --nur) NUR=",$2,"; shift ;;
        *) echo "unbekannte Option $1" >&2; exit 2 ;;
    esac
    shift
done

AYEAR=${AYEAR:-$(cygpath -u "${USERPROFILE:-$HOME}" 2>/dev/null || echo "$HOME")/rechner/ayear}
SPICE_ROOT=${SPICE_ROOT:-$AYEAR/spice/toolkit-mingw/cspice}
MK=${MK:-$AYEAR/spice/kernels/ayear.tm}
export STARCHARTER=${STARCHARTER:-$AYEAR/star-charter}
export NATURAL_EARTH=${NATURAL_EARTH:-$AYEAR/data/naturalearth}
OUT=${OUT:-$AYEAR/charts/$YEAR}
KM=${KM:-300}
ELS=$AYEAR/data/comets/CometEls.txt
AD=$AYEAR/data/asteroids/$YEAR
[ -d "$AD" ] || { [ "$YEAR" = 2027 ] && [ -f "$AYEAR/data/asteroids/asteroids.csv" ] && AD=$AYEAR/data/asteroids; }

mkdir -p "$OUT/log" "$OUT/ergebnis"
cd "$OUT" || exit 1
echo "ayear $YEAR $SITE -> $OUT   ($(date))"

declare -a BERICHT
teil() {   # teil <name> <befehl...>: laeuft, wenn gewaehlt; Protokoll in log/<name>.log
    local n=$1; shift
    if [ -n "$NUR" ] && [[ "$NUR" != *",$n,"* ]]; then return; fi
    local t0=$SECONDS
    echo "== $n ($(date +%H:%M:%S))"
    if "$@" > "log/$n.log" 2>&1; then
        BERICHT+=("ok      $n  $((SECONDS - t0)) s")
    else
        BERICHT+=("FEHLER  $n  $((SECONDS - t0)) s, siehe log/$n.log")
        tail -n 5 "log/$n.log" | sed 's/^/   /'
    fi
}

# Pruefungen vorab
[ -f "$MK" ] || { echo "Metakernel fehlt: $MK" >&2; exit 1; }
[ -f "$SPICE_ROOT/lib/cspice.a" ] || { echo "CSPICE fehlt: $SPICE_ROOT" >&2; exit 1; }
if [ "$YEAR" -lt 1600 ] || [ "$YEAR" -gt 2600 ]; then echo "Jahr ausserhalb DE442" >&2; exit 1; fi

holen() {
    mkdir -p "$(dirname "$ELS")" "$AD"
    curl -fsS -o "$ELS.neu" https://www.minorplanetcenter.net/iau/MPCORB/CometEls.txt && mv "$ELS.neu" "$ELS"
    python3 "$T/asteroids/fetch_asteroids.py" "$AD" --jahr "$YEAR" --groesste 300
}
[ $HOLEN = 1 ] && teil holen holen

sicht() {
    for o in MERCURY VENUS MARS JUPITER SATURN URANUS NEPTUNE PLUTO; do
        bash "$T/visibility/run_visibility.sh" "$SPICE_ROOT" "$MK" "$o" "$YEAR" "$SITE" || return 1
    done
}
teil sicht         sicht
teil dunkel        bash "$T/darkness/run_darkness.sh" "$SPICE_ROOT" "$MK" "$YEAR" "$SITE"
teil mond          bash "$T/moon/run_moon.sh" "$SPICE_ROOT" "$MK" "$YEAR" "$SITE"
teil finsternis    bash "$T/eclipse/run_eclipse.sh" "$SPICE_ROOT" "$MK" "$YEAR" "$SITE"
teil sofi          bash "$T/eclipse/sofi_kml.sh" "$SPICE_ROOT" "$MK" "ECLIPSE_${SITE}_$YEAR.csv" 0.25
teil bedeckung     bash "$T/occult/run_occult.sh" "$SPICE_ROOT" "$MK" "$STARCHARTER" "$YEAR" "$SITE"
teil kometen       bash "$T/comets/run_comets.sh" "$SPICE_ROOT" "$MK" "$ELS" "$YEAR" "$SITE"
kleinplaneten() {
    [ -f "$AD/asteroids.csv" ] || { echo "keine Kleinplaneten fuer $YEAR in $AD: einmal mit --holen laufen lassen"; return 1; }
    bash "$T/asteroids/run_asteroids.sh" "$SPICE_ROOT" "$MK" "$AD" "$STARCHARTER/data/stars/tycho2" "$YEAR" "$SITE" "$KM"
}
teil kleinplaneten kleinplaneten

# Veroeffentlichungsdateien sammeln
cp -f ./*_"$YEAR".pdf ./*_"$YEAR"_EN.pdf ./*.kml ergebnis/ 2>/dev/null
echo
echo "Zusammenfassung ayear $YEAR $SITE ($(date))"
printf '  %s\n' "${BERICHT[@]}"
echo "Ergebnis: $OUT/ergebnis ($(ls ergebnis | wc -l) Dateien)"
