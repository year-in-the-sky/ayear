#!/bin/bash
# Mondphase und Winkeldurchmesser: moon (C, CSPICE) -> CSV -> plot_moon.py -> PDF
# Aufruf (MSYS2 UCRT64 oder Linux):
#   run_moon.sh <SPICE_ROOT> <METAKERNEL> <JAHR> [STANDORT=KIELSTW] [weitere Plot-Optionen]
# EVENING_UTC: Uhrzeit (UTC) fuer die Phasenscheiben im Kalender; Standard 22:00 Normalzeit der
# Zone AYEAR_TZ (Kiel: 21 = 22:00 MEZ)
# Ergebnis im aktuellen Ordner: MOON_<STANDORT>_<JAHR>.csv und .pdf
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
tools=$(cd "$here/.." && pwd)
SPICE_ROOT=${1:?SPICE_ROOT}; MK=${2:?METAKERNEL}; YEAR=${3:?JAHR}
SITE=${4:-KIELSTW}; shift $(( $# < 4 ? $# : 4 ))
# Normalzeit der Zone (sprache.normalzeit): Versatz in Stunden
versatz=$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import sprache as S
print(f"{S.normalzeit(int(sys.argv[2]))[0].total_seconds() / 3600:g}")' "$tools" "$YEAR" | tr -d '\r')
EVENING_UTC=${EVENING_UTC:-$(python3 -c 'import sys; print(f"{(22 - float(sys.argv[1])) % 24:g}")' "$versatz" | tr -d '\r')}

exe="$here/moon"; [ -n "${MSYSTEM:-}" ] && exe="$exe.exe"
if [ ! -x "$exe" ] || [ "$here/moon.c" -nt "$exe" ]; then
    gcc -O2 -std=gnu99 -I"$SPICE_ROOT/include" "$here/moon.c" "$SPICE_ROOT/lib/cspice.a" -lm -o "$exe"
fi

base="MOON_${SITE}_$YEAR"
"$exe" "$MK" "$YEAR" "$SITE" "$EVENING_UTC" > "$base.csv"
for L in ${AYEAR_LANGS:-de en}; do (          # Sprachen parallel; je Sprache ein PDF (englisch: _EN)
    sfx=""; [ "$L" = en ] && sfx="_EN"
    # Beschriftung der Abendstunde in Normalzeit mit Zonenkuerzel der Sprache (Kiel: 22:00 MEZ / 22:00 CET)
    abend=$(AYEAR_LANG=$L python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import sprache as S
v, k = S.normalzeit(int(sys.argv[2])); m = round((float(sys.argv[3]) * 60 + v.total_seconds() / 60)) % 1440
print(f"{m // 60:02d}:{m % 60:02d} {k}")' "$tools" "$YEAR" "$EVENING_UTC")
    AYEAR_LANG=$L python3 "$here/plot_moon.py" "$base.csv" --year "$YEAR" --out "$base$sfx.pdf" \
        --evening "$abend" "$@"
) & done
for p in $(jobs -p); do wait "$p" || exit 1; done
