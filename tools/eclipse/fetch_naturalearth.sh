#!/bin/bash
# Natural Earth (Public Domain, naturalearthdata.com; GeoJSON aus github.com/nvkelso/natural-earth-vector) fuer die
# Finsternis-, Bedeckungs- und Kleinplanetenkarten holen. ne_50m_land: Landflaechen fuer Orte ausserhalb Europas
# (passt zur Kueste ne_50m_coastline); ne_110m_land bleibt fuer die Weltkarten. Vorhandene Dateien bleiben.
# Aufruf: fetch_naturalearth.sh <ZIELORDNER> [--neu]
set -euo pipefail
D=${1:?ZIELORDNER}; mkdir -p "$D"; cd "$D"
B=https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson
for f in ne_50m_coastline ne_110m_land ne_50m_land ne_50m_admin_0_boundary_lines_land; do
    [ -s "$f.geojson" ] && [ "${2:-}" != --neu ] && continue
    wget -q -O "$f.geojson.tmp" "$B/$f.geojson" && mv "$f.geojson.tmp" "$f.geojson"
done
ls -l
