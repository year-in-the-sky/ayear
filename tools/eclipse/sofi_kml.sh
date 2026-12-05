#!/bin/bash
# KML aller zentralen Sonnenfinsternissen (total, ringfoermig) eines Jahres fuer Google Earth und die Jahresseite
# Aufruf: sofi_kml.sh <SPICE_ROOT> <METAKERNEL> <ECLIPSE_<SITE>_<JAHR>.csv> [RASTERSCHRITT=0.25]
# Liest die sofi-Zeilen aus der Ausgabe von eclipse (run_eclipse.sh) und erzeugt je Finsternis im aktuellen Ordner:
#   ZONE_<JJJJMMTT>.csv         Zentrallinie, Grenzen, Linien gleicher Dauer (zone, Schritt 15 s)
#   ZONE_<JJJJMMTT>_raster.csv  Groesse im Maximum auf dem Gitter (zone ... raster), nur Zwischenergebnis
#   SOFI_<JJJJMMTT>.kml         alles zusammen (zone_kml.py), englisch SOFI_<JJJJMMTT>_EN.kml
# Parallel: die Finsternisse gleichzeitig, das Raster je Finsternis in Breitenstreifen auf mehrere Prozesse verteilt
# (AYEAR_JOBS, Standard Kerne - 2). Einzeln etwa 2 min (Zone) + 7 min (Raster bei 0,25 Grad) je Finsternis.
# NUR_KML=1: Zone und Raster nicht neu rechnen, wenn vorhanden.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; CSV=${3:?ECLIPSE.csv}; W=${4:-0.25}
exe="$here/zone"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/zone.c" -nt "$exe" ] || [ "$here/erdrot.h" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -I"$SPICE_ROOT/include" "$here/zone.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi
N=${AYEAR_JOBS:-$(( $(nproc) > 3 ? $(nproc) - 2 : 1 ))}
mapfile -t FI < <(grep -E '^sofi,(total|ringfoermig|hybrid)' "$CSV" || true)
[ ${#FI[@]} -gt 0 ] || { echo "keine zentrale Sonnenfinsternis"; exit 0; }
P=$(( N / ${#FI[@]} )); [ "$P" -lt 1 ] && P=1          # Prozesse je Finsternis fuer das Raster

finsternis() {   # finsternis <typ> <utc>
    local typ=$1 utc=$2 tag art=total
    tag=$(echo "$utc" | cut -c1-10 | tr -d -)
    [ "$typ" = ringfoermig ] && art=ring
    [ "$typ" = hybrid ] && art=hybrid
    echo "== $tag $typ $utc"
    if [ -n "${NUR_KML:-}" ] && [ -s "ZONE_$tag.csv" ] && [ -s "ZONE_${tag}_raster.csv" ]; then
        echo "   NUR_KML: Zone und Raster vorhanden, nur KML neu"
    else
        "$exe" "$MK" "$utc" 15 > "ZONE_$tag.csv"
        # Rasterbereich: Ausdehnung der Zentrallinie +- 45 Grad (Halbschatten reicht ~ 3500 km beidseits)
        local lo0 lo1 la0 la1
        read -r lo0 lo1 la0 la1 < <(awk -F, '$1=="mitte"{if(n++==0){a=b=$5;c=d=$6}
            if($5<a)a=$5; if($5>b)b=$5; if($6<c)c=$6; if($6>d)d=$6}
            END{l0=a-45; l1=b+45; if(l0<-180)l0=-180; if(l1>180)l1=180; b0=c-45; b1=d+45; if(b0<-85)b0=-85; if(b1>85)b1=85;
                printf "%d %d %d %d\n", l0, l1, b0, b1}' "ZONE_$tag.csv")
        # Breitenstreifen auf dem Gitter: Zeilen r0..r1 je Prozess
        local zeilen pids=() i r0 r1 b0 b1
        zeilen=$(awk -v a="$la0" -v b="$la1" -v w="$W" 'BEGIN{printf "%d", int((b - a) / w + 1e-9) + 1}')
        echo "   Raster lon $lo0..$lo1 lat $la0..$la1 Schritt $W, $zeilen Zeilen in $P Teilen"
        for ((i = 0; i < P; i++)); do
            r0=$(( i * zeilen / P )); r1=$(( (i + 1) * zeilen / P - 1 ))
            [ "$r1" -lt "$r0" ] && continue
            b0=$(awk -v a="$la0" -v w="$W" -v r="$r0" 'BEGIN{printf "%.6f", a + r * w}')
            b1=$(awk -v a="$la0" -v w="$W" -v r="$r1" 'BEGIN{printf "%.6f", a + r * w}')
            "$exe" "$MK" "$utc" raster "$W" "$lo0" "$lo1" "$b0" "$b1" > "ZONE_${tag}_raster.teil$i" &
            pids+=($!)
        done
        for p in "${pids[@]}"; do wait "$p"; done
        head -1 "ZONE_${tag}_raster.teil0" > "ZONE_${tag}_raster.csv"
        for ((i = 0; i < P; i++)); do
            if [ -f "ZONE_${tag}_raster.teil$i" ]; then
                grep -v '^g,lon' "ZONE_${tag}_raster.teil$i" >> "ZONE_${tag}_raster.csv" || true
            fi
        done
        rm -f "ZONE_${tag}_raster".teil*
    fi
    local L sfx
    for L in ${AYEAR_LANGS:-de en}; do      # je Sprache eine KML (englisch: _EN)
        sfx=""; [ "$L" = en ] && sfx="_EN"
        AYEAR_LANG=$L python3 "$here/zone_kml.py" "ZONE_$tag.csv" "SOFI_$tag$sfx.kml" --art "$art" \
            --raster "ZONE_${tag}_raster.csv"
    done
}

pids=()
for z in "${FI[@]}"; do
    IFS=, read -r _ typ utc _ <<< "$z"
    finsternis "$typ" "$utc" > "sofi_$(echo "$utc" | cut -c1-10 | tr -d -).log" 2>&1 &
    pids+=($!)
done
f=0
for p in "${pids[@]}"; do wait "$p" || f=1; done
cat sofi_*.log; rm -f sofi_*.log
exit $f
