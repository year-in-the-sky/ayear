#!/bin/bash
# ayear: alle Himmelsereignisse eines Jahres, fuer alle Orte der Ortsliste oder die genannten (MSYS2 UCRT64 oder Linux)
#
# Aufruf: run_year.sh <JAHR> [ORT ...] [--holen] [--nur teil,teil,...]
#   ORT      id oder kuerzel aus data/orte.json; ohne Angabe alle Orte (der Standardort zuerst)
#   --holen  vorher frische Eingangsdaten aus dem Netz holen (holen.sh: MPC CometEls.txt ~160 KB,
#            JPL Horizons: SPK der ~300 groessten Kleinplaneten fuer Dez. Vorjahr bis Jan. Folgejahr, ~30 MB,
#            Kometenbahnen anderer Erscheinungen). Ohne --holen braucht der Lauf kein Netz; fehlt etwas,
#            scheitert der Teil mit Hinweis. Mehrere Jahre: alle_jahre.sh (holt einmal vorab)
#   --nur    nur diese Teile. Je Jahr einmal (ortsunabhaengig): himmel monde sofi
#            je Ort (run_ort.sh): sicht dunkel mond finsternis bedeckung kometen kleinplaneten web ereignisse
#            (sofi liest die Finsternis-CSV des ersten Orts; web braucht sicht und mond; ereignisse alle Ortsteile)
#
# Ablauf: holen -> himmel (HIMMEL_<J>.json) -> je Ort run_ort.sh (nacheinander, jeder nutzt alle Kerne)
#         -> sofi (Zentralzonen der Sonnenfinsternisse als KML, aus den globalen Zeilen der Finsternis-CSV).
# Danach baut make_site.py die Seiten (mit --ereignisse <ort-ordner>/ereignisse); das ist nicht Teil dieses Laufs.
#
# Umgebung (Standard = %USERPROFILE%/rechner/ayear):
#   AYEAR        Datenwurzel mit spice/, data/                         ($USERPROFILE/rechner/ayear)
#   AYEAR_ORTE   Ortsliste                                             ($AYEAR/data/orte.json)
#   SPICE_ROOT   CSPICE-Toolkit (include/, lib/cspice.a)               ($AYEAR/spice/toolkit-mingw/cspice)
#   MK           Metakernel                                            ($AYEAR/spice/kernels/ayear.tm)
#   HIMMEL_DATEN Sternkataloge des himmel-Moduls (Hipparcos, Tycho-2, IAU) ($AYEAR/data/himmel)
#   CHARTS       Wurzel der Ergebnisse                                 ($AYEAR/charts)
#   KM           Umkreis fuer Kleinplaneten-Bedeckungen in km          (300)
#
# monde: Jupiter-, Saturn- und Marsmonde (tools/monde, NAIF-Mondkernel jup365/sat441/mar099s in spice/kernels/spk/monde)
#        -> MONDE_<J>.csv (Ereignisse, liest ereignisse.py), monde_<J>.json (Lage, fuer /himmel/ und das Monatsschema)
# Ergebnis: ortsunabhaengig in CHARTS/<JAHR>/ (SOFI_*.kml, HIMMEL_<J>.json, bahnen_<J>.json, MONDE_<J>.csv,
# monde_<J>.json, auch in ergebnis/), je Ort in
# CHARTS/<JAHR>/<KUERZEL>/ (siehe run_ort.sh). Protokolle in log/, Zusammenfassung am Ende.
# Ein fehlgeschlagener Teil haelt die anderen nicht auf.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
T="$here/tools"

YEAR=${1:?JAHR}; shift
ORTE=(); HOLEN=0; NUR=""
while [ $# -gt 0 ]; do
    case "$1" in
        --holen) HOLEN=1 ;;
        --nur) NUR=",$2,"; shift ;;
        --*) echo "unbekannte Option $1" >&2; exit 2 ;;
        *) ORTE+=("$1") ;;
    esac
    shift
done

export AYEAR=${AYEAR:-$(cygpath -u "${USERPROFILE:-$HOME}" 2>/dev/null || echo "$HOME")/rechner/ayear}
export AYEAR_ORTE=${AYEAR_ORTE:-$AYEAR/data/orte.json}
export SPICE_ROOT=${SPICE_ROOT:-$AYEAR/spice/toolkit-mingw/cspice}
export MK=${MK:-$AYEAR/spice/kernels/ayear.tm}
export HIMMEL_DATEN=${HIMMEL_DATEN:-$AYEAR/data/himmel}
export NATURAL_EARTH=${NATURAL_EARTH:-$AYEAR/data/naturalearth}
export CHARTS=${CHARTS:-$AYEAR/charts}
export KM=${KM:-300}
ELS=$AYEAR/data/comets/CometEls.txt
AD=$AYEAR/data/asteroids/$YEAR
OUT=$CHARTS/$YEAR

[ -f "$MK" ] || { echo "Metakernel fehlt: $MK" >&2; exit 1; }
[ -f "$SPICE_ROOT/lib/cspice.a" ] || { echo "CSPICE fehlt: $SPICE_ROOT" >&2; exit 1; }
[ -f "$AYEAR_ORTE" ] || { echo "Ortsliste fehlt: $AYEAR_ORTE" >&2; exit 1; }
if [ "$YEAR" -lt 1600 ] || [ "$YEAR" -gt 2600 ]; then echo "Jahr ausserhalb DE442" >&2; exit 1; fi
if [ ${#ORTE[@]} -eq 0 ]; then
    mapfile -t ORTE < <(python3 -c "import json,sys; d=json.load(open(sys.argv[1],encoding='utf-8')); print('\n'.join(o['kuerzel'] for o in sorted(d['orte'], key=lambda o: o['id'] != d['standard'])))" "$AYEAR_ORTE" | tr -d '\r')
fi
ERSTER=$(python3 -c "import json,sys; d=json.load(open(sys.argv[1],encoding='utf-8')); print(next(o['kuerzel'] for o in d['orte'] if sys.argv[2] in (o['id'], o['kuerzel'])))" "$AYEAR_ORTE" "${ORTE[0]}" | tr -d '\r')

mkdir -p "$OUT/log" "$OUT/ergebnis"
cd "$OUT" || exit 1
echo "ayear $YEAR, Orte ${ORTE[*]} -> $OUT   ($(date))"
rm -f log/*.status

waehlt() { [ -z "$NUR" ] || [[ "$NUR" == *",$1,"* ]]; }
teil() {   # teil <name> <befehl...>: laeuft, wenn gewaehlt; Protokoll in log/<name>.log, Ergebnis in log/<name>.status
    local n=$1; shift
    waehlt "$n" || return 0
    local t0=$SECONDS
    echo "== $n beginnt ($(date +%H:%M:%S))"
    if "$@" > "log/$n.log" 2>&1; then
        echo "ok      $n  $((SECONDS - t0)) s" > "log/$n.status"
    else
        echo "FEHLER  $n  $((SECONDS - t0)) s, siehe log/$n.log" > "log/$n.status"
        tail -n 5 "log/$n.log" | sed "s/^/   $n: /"
    fi
    echo "== $n fertig ($(date +%H:%M:%S), $((SECONDS - t0)) s)"
}

holen() {   # alle Netz-Abrufe des Jahres (holen.sh); danach rechnet der Lauf ohne Netz
    bash "$here/holen.sh" "$YEAR"
}
himmel() {   # Himmelsansicht der Webseite: grosse Datei (Diagramme) und kompakte Bahntabellen (HimmelAnsicht)
    local mk; mk="$(cygpath -m "$MK" 2>/dev/null || echo "$MK")"
    MK="$mk" python3 "$T/himmel/export.py" "HIMMEL_$YEAR.json" --jahr "$YEAR" --vmax 6.0 --ohne-grenzen || return 1
    MK="$mk" python3 "$T/himmel/bahnen.py" "bahnen_$YEAR.json" --jahr "$YEAR"
}
monde() {
    bash "$T/monde/run_monde.sh" "$SPICE_ROOT" "$MK" "$YEAR"
}
sofi() {
    local csv="$OUT/$ERSTER/ECLIPSE_${ERSTER}_$YEAR.csv"
    [ -f "$csv" ] || { echo "Finsternis-CSV fehlt: $csv (Teil finsternis fuer $ERSTER)"; return 1; }
    bash "$T/eclipse/sofi_kml.sh" "$SPICE_ROOT" "$MK" "$csv" 0.25
}

[ $HOLEN = 1 ] && teil holen holen
# SPICE-Rahmen und Ortsvektoren einmal vorab: run_ort.sh schriebe orte.bsp sonst neu, waehrend himmel/monde im
# Hintergrund sie geoeffnet haben (unter Windows gesperrt, der Ort scheiterte dann sofort)
# (alle_jahre.sh erledigt das einmal fuer alle Jahre und setzt AYEAR_ORTE_KERNEL_FERTIG)
if [ -z "${AYEAR_ORTE_KERNEL_FERTIG:-}" ]; then
    python3 "$here/spice/orte_kernel.py" --orte "$AYEAR_ORTE" --kernels "$(dirname "$MK")" --spice-root "$SPICE_ROOT" \
        > /dev/null || { echo "orte_kernel.py fehlgeschlagen" >&2; exit 1; }
fi
export AYEAR_ORTE_KERNEL_FERTIG=1
# ereignisse (in run_ort.sh) liest bahnen_<J>.json aus himmel und MONDE_<J>.csv aus monde: run_ort wartet auf
# diese Statusdateien
waehlt himmel && export AYEAR_HIMMEL_STATUS="$OUT/log/himmel.status"
waehlt monde && export AYEAR_MONDE_STATUS="$OUT/log/monde.status"
{ teil himmel himmel; teil monde monde; } &

# Ortsteile: --nur ohne Ortsteil -> keinen Ort rechnen
ortsteile=sicht,dunkel,mond,finsternis,bedeckung,kometen,kleinplaneten,web,ereignisse
nur_ort=""
if [ -n "$NUR" ]; then
    for t in ${ortsteile//,/ }; do waehlt "$t" && nur_ort="$nur_ort,$t"; done
    nur_ort=${nur_ort#,}
fi
if [ -z "$NUR" ] || [ -n "$nur_ort" ]; then
    for o in "${ORTE[@]}"; do
        n=ort_$o
        t0=$SECONDS
        if bash "$here/run_ort.sh" "$o" "$YEAR" ${nur_ort:+--nur "$nur_ort"} > "log/$n.log" 2>&1; then
            echo "ok      Ort $o  $((SECONDS - t0)) s" > "log/$n.status"
        else
            echo "FEHLER  Ort $o  $((SECONDS - t0)) s, siehe log/$n.log" > "log/$n.status"
        fi
        sed -n '/^Zusammenfassung/,$p' "log/$n.log"
    done
fi
wait
teil sofi sofi

cp -f ./SOFI_*.kml ./HIMMEL_"$YEAR".json ./bahnen_"$YEAR".json ./MONDE_"$YEAR".csv ./monde_"$YEAR".json ergebnis/ 2>/dev/null
echo
echo "Zusammenfassung ayear $YEAR ($(date))"
for f in log/holen.status log/himmel.status log/monde.status log/ort_*.status log/sofi.status; do
    [ -f "$f" ] && sed 's/^/  /' "$f"
done
echo "Ergebnis: $OUT/ergebnis (ortsunabhaengig) und $OUT/<KUERZEL>/ergebnis je Ort"
