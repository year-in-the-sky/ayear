#!/bin/bash
# KML aller zentralen Sonnenfinsternissen (total, ringfoermig) eines Jahres fuer Google My Maps / Google Earth
# Aufruf: sofi_kml.sh <SPICE_ROOT> <METAKERNEL> <ECLIPSE_<SITE>_<JAHR>.csv> [RASTERSCHRITT=0.25]
# Liest die sofi-Zeilen aus der Ausgabe von eclipse (run_eclipse.sh) und erzeugt je Finsternis im aktuellen Ordner:
#   ZONE_<JJJJMMTT>.csv         Zentrallinie, Grenzen, Linien gleicher Dauer (zone, Schritt 15 s)
#   ZONE_<JJJJMMTT>_raster.csv  Groesse im Maximum auf dem Gitter (zone ... raster), nur Zwischenergebnis
#   SOFI_<JJJJMMTT>.kml         alles zusammen (zone_kml.py)
# Rechenzeit je Finsternis etwa 2 min (Zone) + 7 min (Raster bei 0,25 Grad).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; CSV=${3:?ECLIPSE.csv}; W=${4:-0.25}
exe="$here/zone"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/zone.c" -nt "$exe" ] || [ "$here/erdrot.h" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -I"$SPICE_ROOT/include" "$here/zone.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi
grep -E '^sofi,(total|ringfoermig|hybrid)' "$CSV" | while IFS=, read -r _ typ utc _; do
    tag=$(echo "$utc" | cut -c1-10 | tr -d -)
    art=total; [ "$typ" = ringfoermig ] && art=ring
    echo "== $tag $typ $utc"
    if [ -n "${NUR_KML:-}" ] && [ -s "ZONE_$tag.csv" ] && [ -s "ZONE_${tag}_raster.csv" ]; then
        echo "   NUR_KML: Zone und Raster vorhanden, nur KML neu"
    else
    "$exe" "$MK" "$utc" 15 > "ZONE_$tag.csv"
    # Rasterbereich: Ausdehnung der Zentrallinie +- 45 Grad (Halbschatten reicht ~ 3500 km beidseits)
    read -r lo0 lo1 la0 la1 < <(awk -F, '$1=="mitte"{if(n++==0){a=b=$5;c=d=$6}
        if($5<a)a=$5; if($5>b)b=$5; if($6<c)c=$6; if($6>d)d=$6}
        END{l0=a-45; l1=b+45; if(l0<-180)l0=-180; if(l1>180)l1=180; b0=c-45; b1=d+45; if(b0<-85)b0=-85; if(b1>85)b1=85;
            printf "%d %d %d %d\n", l0, l1, b0, b1}' "ZONE_$tag.csv")
    echo "   Raster lon $lo0..$lo1 lat $la0..$la1 Schritt $W"
    "$exe" "$MK" "$utc" raster "$W" "$lo0" "$lo1" "$la0" "$la1" > "ZONE_${tag}_raster.csv"
    fi
    for L in ${AYEAR_LANGS:-de en}; do      # je Sprache eine KML (englisch: _EN)
        sfx=""; [ "$L" = en ] && sfx="_EN"
        AYEAR_LANG=$L python3 "$here/zone_kml.py" "ZONE_$tag.csv" "SOFI_$tag$sfx.kml" --art "$art" \
            --raster "ZONE_${tag}_raster.csv"
    done
done
