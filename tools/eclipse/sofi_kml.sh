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
        # Rasterbereich: ganze partielle Zone. Erst ein Grobraster (2 Grad) ueber die ganze Erde, dann der Rahmen
        # aller Punkte mit Groesse > 0 plus 3 Grad Rand (die feinen Groessenlinien laufen so bis zum Zonenrand).
        local lo0 lo1 la0 la1 grob=() j
        for ((j = 0; j < P; j++)); do
            "$exe" "$MK" "$utc" raster 2 -180 180 $(( -84 + j * 168 / P / 2 * 2 )) \
                $(( j == P - 1 ? 84 : -84 + ((j + 1) * 168 / P / 2 * 2) - 2 )) > "ZONE_${tag}_grob.teil$j" &
            grob+=($!)
        done
        for p in "${grob[@]}"; do wait "$p"; done
        read -r lo0 lo1 la0 la1 < <(cat "ZONE_${tag}_grob".teil* | awk -F, '$1=="g" && $4+0 > 0 {if(n++==0){a=b=$2;c=d=$3}
            if($2<a)a=$2; if($2>b)b=$2; if($3<c)c=$3; if($3>d)d=$3}
            END{l0=a-3; l1=b+3; if(l0<-180)l0=-180; if(l1>180)l1=180; b0=c-3; b1=d+3; if(b0<-89)b0=-89; if(b1>89)b1=89;
                printf "%d %d %d %d\n", l0, l1, b0, b1}')
        rm -f "ZONE_${tag}_grob".teil*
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
