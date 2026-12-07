#!/bin/bash
# ayear: alle ortsabhaengigen Teile fuer einen Ort und ein oder mehrere Jahre (MSYS2 UCRT64 oder Linux)
#
# Aufruf: run_ort.sh <ORT> [JAHR ...] [--nur teil,teil,...]
#   ORT     id oder kuerzel aus data/orte.json (z. B. kiel oder KIELSTW)
#   JAHR    ohne Angabe das laufende Jahr
#   --nur   nur diese Teile: sicht dunkel mond finsternis bedeckung kometen kleinplaneten web ereignisse
#           (web braucht sicht und mond, ereignisse braucht alle anderen)
#
# Ein neuer Ort: in data/orte.json eintragen (eindeutige id, kuerzel, naif 3998xx), dann run_ort.sh <ort> <jahre>.
# Vorher erzeugt orte_kernel.py die SPICE-Rahmen und Ortsvektoren neu (spice/kernels/fk/orte.tf, spk/orte.bsp).
# Ortsunabhaengiges (Sonnenfinsternis-Pfade/KML, Himmelsansicht, Kometen-Elemente, Kleinplaneten-SPK) kommt aus
# run_year.sh und wird hier nur gelesen.
#
# Umgebung wie run_year.sh: AYEAR, SPICE_ROOT, MK, HIMMEL_DATEN, KM, AYEAR_ORTE (Ortsliste), CHARTS ($AYEAR/charts)
# Ergebnis: $CHARTS/<JAHR>/<KUERZEL>/ (CSV, PDF, KML, WEB-JSON), Veroeffentlichungsdateien zusaetzlich in
# .../<KUERZEL>/ergebnis/, Ereigniskatalog in .../<KUERZEL>/ereignisse/, Protokolle in .../<KUERZEL>/log/.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
T="$here/tools"

ORT=${1:?ORT}; shift
JAHRE=(); NUR=""
while [ $# -gt 0 ]; do
    case "$1" in
        --nur) NUR=",$2,"; shift ;;
        [0-9][0-9][0-9][0-9]) JAHRE+=("$1") ;;
        *) echo "unbekannte Option $1" >&2; exit 2 ;;
    esac
    shift
done
[ ${#JAHRE[@]} -eq 0 ] && JAHRE=("$(date +%Y)")

export AYEAR=${AYEAR:-$(cygpath -u "${USERPROFILE:-$HOME}" 2>/dev/null || echo "$HOME")/rechner/ayear}
export AYEAR_ORTE=${AYEAR_ORTE:-$AYEAR/data/orte.json}
SPICE_ROOT=${SPICE_ROOT:-$AYEAR/spice/toolkit-mingw/cspice}
MK=${MK:-$AYEAR/spice/kernels/ayear.tm}
export HIMMEL_DATEN=${HIMMEL_DATEN:-$AYEAR/data/himmel}
export NATURAL_EARTH=${NATURAL_EARTH:-$AYEAR/data/naturalearth}
KM=${KM:-300}
ELS=$AYEAR/data/comets/CometEls.txt

[ -f "$MK" ] || { echo "Metakernel fehlt: $MK" >&2; exit 1; }
[ -f "$SPICE_ROOT/lib/cspice.a" ] || { echo "CSPICE fehlt: $SPICE_ROOT" >&2; exit 1; }
[ -f "$AYEAR_ORTE" ] || { echo "Ortsliste fehlt: $AYEAR_ORTE" >&2; exit 1; }

# Ort aus der Liste: kuerzel, id, Zeitzone, Namen (setzt AYEAR_TZ usw. fuer die Plot-Skripte)
eval "$(python3 - "$AYEAR_ORTE" "$ORT" <<'EOF'
import json, shlex, sys
sys.stdout.reconfigure(encoding="utf-8")   # Windows-Python schreibt sonst cp1252: Umlaute kaemen in bash kaputt an
d = json.load(open(sys.argv[1], encoding="utf-8"))
o = next((o for o in d["orte"] if sys.argv[2] in (o["id"], o["kuerzel"])), None)
if o is None:
    sys.exit(f"echo 'Ort {sys.argv[2]} steht nicht in {sys.argv[1]}' >&2; exit 1")
# NAME = kurz_* (Titel, enge Beschriftungen; Rueckfall lang_*), LANG = lang_* (Fliesstext), KURZ = name_* ("von Kiel aus")
for k, v in (("SITE", o["kuerzel"]), ("ORT_ID", o["id"]), ("AYEAR_TZ", o["tz"]),
             ("AYEAR_ORT_NAME", o.get("kurz_de") or o["lang_de"]), ("AYEAR_ORT_NAME_EN", o.get("kurz_en") or o["lang_en"]),
             ("AYEAR_ORT_LANG", o["lang_de"]), ("AYEAR_ORT_LANG_EN", o["lang_en"]),
             ("AYEAR_ORT_KURZ", o["name_de"]), ("AYEAR_ORT_KURZ_EN", o["name_en"]), ("AYEAR_ORT_KARTE", o.get("karte", "")),
             ("AYEAR_ORT_REGION", o.get("region_de", "")), ("AYEAR_ORT_REGION_EN", o.get("region_en", "")),
             ("AYEAR_ORT_UEBER", o.get("ueber_de", "")), ("AYEAR_ORT_UEBER_EN", o.get("ueber_en", "")),
             ("AYEAR_ORT_LAT", o["lat"]), ("AYEAR_ORT_LON", o["lon"]), ("AYEAR_ORT_H", o["hoehe"])):
    print(f"export {k}={shlex.quote(str(v))}")
EOF
)" || exit 1

# SPICE-Rahmen und Ortsvektoren aus der Ortsliste (schnell; noetig, wenn der Ort neu ist); aus run_year.sh schon
# erledigt (AYEAR_ORTE_KERNEL_FERTIG), dort laufen himmel/monde parallel und halten orte.bsp offen
if [ -z "${AYEAR_ORTE_KERNEL_FERTIG:-}" ]; then
    python3 "$here/spice/orte_kernel.py" --orte "$AYEAR_ORTE" --kernels "$(dirname "$MK")" --spice-root "$SPICE_ROOT" \
        > /dev/null || { echo "orte_kernel.py fehlgeschlagen" >&2; exit 1; }
fi

teil() {   # teil <name> <befehl...>: laeuft, wenn gewaehlt; Protokoll in log/<name>.log, Ergebnis in log/<name>.status
    local n=$1; shift
    if [ -n "$NUR" ] && [[ "$NUR" != *",$n,"* ]]; then return 0; fi
    local t0=$SECONDS
    echo "== $SITE $YEAR $n beginnt ($(date +%H:%M:%S))"
    if "$@" > "log/$n.log" 2>&1; then
        echo "ok      $n  $((SECONDS - t0)) s" > "log/$n.status"
    else
        echo "FEHLER  $n  $((SECONDS - t0)) s, siehe log/$n.log" > "log/$n.status"
        tail -n 5 "log/$n.log" | sed "s/^/   $n: /"
    fi
    echo "== $SITE $YEAR $n fertig ($(date +%H:%M:%S), $((SECONDS - t0)) s)"
}
sicht() {
    local o pids=() f=0
    bash "$T/visibility/run_visibility.sh" "$SPICE_ROOT" "$MK" MERCURY "$YEAR" "$SITE" || return 1   # baut das Programm
    for o in VENUS MARS JUPITER SATURN URANUS NEPTUNE PLUTO; do
        bash "$T/visibility/run_visibility.sh" "$SPICE_ROOT" "$MK" "$o" "$YEAR" "$SITE" > "log/sicht_$o.log" 2>&1 &
        pids+=($!)
    done
    for p in "${pids[@]}"; do wait "$p" || f=1; done
    cat log/sicht_*.log; rm -f log/sicht_*.log
    return $f
}
kleinplaneten() {
    [ -f "$AD/asteroids.csv" ] || { echo "keine Kleinplaneten fuer $YEAR in $AD: einmal run_year.sh $YEAR --holen"; return 1; }
    bash "$T/asteroids/run_asteroids.sh" "$SPICE_ROOT" "$MK" "$AD" "$HIMMEL_DATEN/quellen/stars/tycho2" "$YEAR" "$SITE" "$KM"
}
ereignisse() {
    if [ -n "${AYEAR_HIMMEL_STATUS:-}" ]; then   # aus run_year.sh: warten, bis bahnen_<J>.json fertig ist (hoechstens 3 h)
        local i=0
        while [ ! -f "$AYEAR_HIMMEL_STATUS" ] && [ $i -lt 1080 ]; do sleep 10; i=$((i + 1)); done
        grep -q '^ok' "$AYEAR_HIMMEL_STATUS" 2>/dev/null || { echo "himmel (bahnen_$YEAR.json) nicht ok: $AYEAR_HIMMEL_STATUS"; return 1; }
    fi
    if [ -n "${AYEAR_MONDE_STATUS:-}" ]; then    # ebenso MONDE_<J>.csv (Planetenmonde); fehlt es, fehlen nur die Monde
        local i=0
        while [ ! -f "$AYEAR_MONDE_STATUS" ] && [ $i -lt 360 ]; do sleep 10; i=$((i + 1)); done
    fi
    python3 "$T/ereignisse/ereignisse.py" . "$YEAR" ereignisse --ort "$ORT_ID" --orte "$AYEAR_ORTE"
}

fehler=0
for YEAR in "${JAHRE[@]}"; do
    if [ "$YEAR" -lt 1600 ] || [ "$YEAR" -gt 2600 ]; then echo "Jahr $YEAR ausserhalb DE442" >&2; fehler=1; continue; fi
    AD=$AYEAR/data/asteroids/$YEAR
    [ -d "$AD" ] || { [ "$YEAR" = 2027 ] && [ -f "$AYEAR/data/asteroids/asteroids.csv" ] && AD=$AYEAR/data/asteroids; }
    OUT=${CHARTS:-$AYEAR/charts}/$YEAR/$SITE
    mkdir -p "$OUT/log" "$OUT/ergebnis" "$OUT/ereignisse"
    cd "$OUT" || exit 1
    rm -f log/*.status
    echo "ayear $YEAR $SITE ($ORT_ID, $AYEAR_TZ) -> $OUT   ($(date))"

    # parallel wie bisher; Bedeckungen und Kleinplaneten nacheinander, weil beide selbst alle Kerne nutzen
    teil sicht         sicht &
    teil dunkel        bash "$T/darkness/run_darkness.sh" "$SPICE_ROOT" "$MK" "$YEAR" "$SITE" &
    teil mond          bash "$T/moon/run_moon.sh" "$SPICE_ROOT" "$MK" "$YEAR" "$SITE" &
    teil kometen       bash "$T/comets/run_comets.sh" "$SPICE_ROOT" "$MK" "$ELS" "$YEAR" "$SITE" &
    teil finsternis    bash "$T/eclipse/run_eclipse.sh" "$SPICE_ROOT" "$MK" "$YEAR" "$SITE" &
    { teil bedeckung   bash "$T/occult/run_occult.sh" "$SPICE_ROOT" "$MK" "$HIMMEL_DATEN/quellen/stars" "$YEAR" "$SITE"
      teil kleinplaneten kleinplaneten; } &
    wait
    teil web           bash "$T/web/run_web.sh" "$SPICE_ROOT" "$MK" "$YEAR" "$SITE"
    teil ereignisse    ereignisse

    cp -f ./*_"$YEAR".pdf ./*_"$YEAR"_EN.pdf ./*"$YEAR"*.kml ./WEB_*_"$YEAR".json ergebnis/ 2>/dev/null
    echo
    echo "Zusammenfassung ayear $YEAR $SITE ($(date))"
    for n in sicht dunkel mond finsternis bedeckung kometen kleinplaneten web ereignisse; do
        [ -f "log/$n.status" ] && sed 's/^/  /' "log/$n.status"
    done
    grep -q FEHLER log/*.status 2>/dev/null && fehler=1
    echo "Ergebnis: $OUT/ergebnis ($(ls ergebnis | wc -l) Dateien), Ereignisse: $OUT/ereignisse"
done
exit $fehler
