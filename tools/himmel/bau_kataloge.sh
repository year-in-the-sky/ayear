#!/bin/bash
# einmalig: Originaldateien nach data/himmel/quellen sichern, Kataloge nach data/himmel und cspice.dll fuer
# himmel.ephem bauen, danach Kurztest.
set -e
A=${AYEAR:-/c/Users/ssh-claude/rechner/ayear}
Q=$A/data/himmel/quellen
cd "$A"
md5sum build/tools/himmel/*.py
[ -f "$Q/stars/tycho1/hip_main.dat.gz" ] || { echo "Quellkataloge fehlen in $Q (Hipparcos, Tycho-2, Bayer/Flamsteed, IAU-Namen, Grenzen von CDS laden)" >&2; exit 1; }
ls "$Q/constellations/d3-celestial/constellations.json" "$Q/constellations/d3-celestial/constellations.lines.json" \
   "$Q/constellations/d3-celestial/LICENSE"
du -sh "$Q"
python3 build/tools/himmel/kataloge_bauen.py "$Q" data/himmel
ls -la data/himmel
L=$A/spice/toolkit-mingw/cspice/lib
[ -f "$L/cspice.dll" ] || gcc -shared -static-libgcc -o "$L/cspice.dll" -Wl,--whole-archive "$L/cspice.a" -Wl,--no-whole-archive -lm
ls -la "$L/cspice.dll"
python3 build/tools/himmel/test_himmel.py "2027-03-01 21:00"
