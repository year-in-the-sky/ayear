#!/bin/bash
# einmalig: Originaldateien nach data/himmel/quellen sichern, Kataloge nach data/himmel und cspice.dll fuer
# himmel.ephem bauen, danach Kurztest. star-charter wird nur beim ersten Mal als Fundort der CDS-Dateien gelesen.
set -e
A=${AYEAR:-/c/Users/ssh-claude/rechner/ayear}
Q=$A/data/himmel/quellen
cd "$A"
md5sum build/tools/himmel/*.py
if [ ! -f "$Q/stars/tycho1/hip_main.dat.gz" ]; then
  S=$A/star-charter/data
  mkdir -p "$Q/stars/tycho1" "$Q/stars/tycho2" "$Q/stars/bayerAndFlamsteed" "$Q/stars/brightStars" \
           "$Q/constellations/downloads"
  cp -p "$S/stars/tycho1/hip_main.dat.gz" "$Q/stars/tycho1/"
  cp -p "$S"/stars/tycho2/tyc2.dat.*.gz "$Q/stars/tycho2/"
  cp -p "$S/stars/bayerAndFlamsteed/catalog.dat" "$Q/stars/bayerAndFlamsteed/"
  cp -p "$S/stars/brightStars/starNames_iau.txt" "$Q/stars/brightStars/"
  cp -p "$S/constellations/downloads/boundaries.dat" "$Q/constellations/downloads/"
fi
ls "$Q/constellations/d3-celestial/constellations.json" "$Q/constellations/d3-celestial/constellations.lines.json" \
   "$Q/constellations/d3-celestial/LICENSE"
du -sh "$Q"
python3 build/tools/himmel/kataloge_bauen.py "$Q" data/himmel
ls -la data/himmel
L=$A/spice/toolkit-mingw/cspice/lib
[ -f "$L/cspice.dll" ] || gcc -shared -static-libgcc -o "$L/cspice.dll" -Wl,--whole-archive "$L/cspice.a" -Wl,--no-whole-archive -lm
ls -la "$L/cspice.dll"
python3 build/tools/himmel/test_himmel.py "2027-03-01 21:00"
