#!/bin/bash
# Sichtbarkeits-Chart bauen: visibility (C, CSPICE) -> CSV + Hoehenraster -> plot_visibility.py -> PDF
# Aufruf (MSYS2 UCRT64 oder Linux):
#   run_visibility.sh <SPICE_ROOT> <METAKERNEL> <OBJEKT> <JAHR> [STANDORT=KIELSTW] [weitere Plot-Optionen]
# Einstellungen per Umgebung (Standard in Klammern):
#   HORIZON (-0.5667, Auf-/Untergang Objekt)  SUN_HORIZON (-0.8333, Sonne)  WIN_HEIGHT (3 Merkur/Venus, sonst 5)  WIN_SUN (-6)
#   ZONE (ort = Kurven in Normalzeit der Zone AYEAR_TZ, Sommerzeit grau mit eigener Achse; oder fester Offset wie +1)
#   YMIN (15.75 = 15:45, Sonnenuntergang im Dezember)  YMAX (33 = 9:00 Folgetag)  STEP (10 min Raster)  CONTOUR (5 Grad)
# Beispiele:
#   run_visibility.sh .../toolkit-mingw/cspice .../kernels/ayear.tm MERCURY 2027
#   YMIN=12 YMAX=36 run_visibility.sh ... JUPITER 2027
# Ergebnis im aktuellen Ordner: <OBJEKT>_<JAHR>.csv, <OBJEKT>_<JAHR>_hoehe.csv, <OBJEKT>_<JAHR>.pdf
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; OBJ=${3:?OBJEKT}; YEAR=${4:?JAHR}
SITE=${5:-KIELSTW}; shift $(( $# < 5 ? $# : 5 ))
# Auf-/Untergang wie ueblich: Planet Mittelpunkt mit Refraktion (-0.5667), Sonne oberer Rand mit Refraktion (-0.8333).
# Beobachtungsfenster: Planet mindestens WIN_HEIGHT hoch (Merkur/Venus 3, sonst 5 Grad), Sonne unter WIN_SUN (-6).
HORIZON=${HORIZON:--0.5667}; SUN_HORIZON=${SUN_HORIZON:--0.8333}
case "$OBJ" in MERCURY|VENUS) WIN_HEIGHT=${WIN_HEIGHT:-3} ;; *) WIN_HEIGHT=${WIN_HEIGHT:-5} ;; esac
WIN_SUN=${WIN_SUN:--6}
ZONE=${ZONE:-ort}; YMIN=${YMIN:-15.75}; YMAX=${YMAX:-33}; STEP=${STEP:-10}; CONTOUR=${CONTOUR:-5}
# Raster-Offset in Stunden: fester Wert wie +1, sonst Normalzeit der Standortzone (sprache.normalzeit)
case "$ZONE" in
    [-+0-9.]*) OFFSET=$ZONE ;;
    *) OFFSET=$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import sprache as S
print(S.normalzeit(int(sys.argv[2]))[0].total_seconds() / 3600)' "$here/.." "$YEAR") ;;
esac

exe="$here/visibility"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/visibility.c" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -I"$SPICE_ROOT/include" "$here/visibility.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi

base="${OBJ// /_}_$YEAR"
"$exe" "$MK" "$OBJ" "$YEAR" "$SITE" "$HORIZON" "$SUN_HORIZON" \
    --grid "${base}_hoehe.csv" --offset "$OFFSET" --ymin "$YMIN" --ymax "$YMAX" --step "$STEP" \
    --fenster-hoehe "$WIN_HEIGHT" --fenster-sonne "$WIN_SUN" > "$base.csv"
for L in ${AYEAR_LANGS:-de en}; do (          # Sprachen parallel; je Sprache ein PDF (englisch: _EN)
    sfx=""; [ "$L" = en ] && sfx="_EN"
    AYEAR_LANG=$L python3 "$here/plot_visibility.py" "$base.csv" --year "$YEAR" --out "$base$sfx.pdf" \
        --zone "$ZONE" --ymin "$YMIN" --ymax "$YMAX" --grid "${base}_hoehe.csv" --contour-step "$CONTOUR" \
        --horizon "$WIN_HEIGHT" --sun-horizon "$WIN_SUN" "$@"
) & done
for p in $(jobs -p); do wait "$p" || exit 1; done
