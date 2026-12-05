#!/bin/bash
# Natural Earth (Public Domain) als GeoJSON fuer die Finsternis-Karten holen.
# Aufruf: fetch_naturalearth.sh <ZIELORDNER>
set -euo pipefail
D=${1:?ZIELORDNER}; mkdir -p "$D"; cd "$D"
B=https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson
for f in ne_50m_coastline ne_110m_land ne_50m_admin_0_boundary_lines_land; do
    wget -q -O "$f.geojson" "$B/$f.geojson"
done
ls -l
