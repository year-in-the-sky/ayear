#!/bin/bash
# star-charter (Fork, Branch spice-ephemeris) mit SPICE-Ephemeriden bauen.
# Laeuft in der MSYS2-UCRT64-Shell; unter Linux/Docker genauso (dann Linux-CSPICE).
#
# Aufruf: build_starcharter.sh <STARCHARTER_DIR> <SPICE_ROOT> <METAKERNEL> [setup|make|resume|examples]
#   STARCHARTER_DIR  Klon von github.com/dcf21/star-charter (mit patch_apply.sh angepasst)
#   SPICE_ROOT       CSPICE-Baum mit include/ und lib/cspice.a (MinGW: toolkit-mingw/cspice)
#   METAKERNEL       Metakernel (z. B. ayear.tm); wird zur Laufzeit von starchart.bin geladen
#   setup            (Standard) komplettes setup.sh: Kataloge holen, aufbereiten, bauen, Beispiele.
#                    Mit --ephemeris 0, damit KEINE JPL-ASCII-Ephemeriden geladen werden.
#   make             nur neu kompilieren
#   resume           setup.sh ab der Milchstrassen-Karte fortsetzen (nach abgebrochenem Setup)
#   examples         nur die Beispielkarten (runExamples.py) erzeugen
#
# Die Patches (spiceEphem.c/.h, jpl.c, Makefile) liegen im Fork auf dem Branch spice-ephemeris.
# Fuer einen frischen Upstream-Klon:  patch_apply.sh (spiceEphem.* kopieren, patch_jpl.py, patch_makefile.py).
set -euo pipefail
SC=$(cd "${1:?STARCHARTER_DIR fehlt}" && pwd)
# Unter MSYS2 native Pfade (C:/...), weil das fertige starchart.bin ein Windows-Programm ist
winpath() { (cd "$(dirname "$1")" && echo "$(pwd -W 2>/dev/null || pwd)/$(basename "$1")"); }
export SPICE_ROOT=$(cd "${2:?SPICE_ROOT fehlt}" && (pwd -W 2>/dev/null || pwd))
export SPICE_METAKERNEL=$(winpath "${3:?METAKERNEL fehlt}")
MODE=${4:-setup}

[ -f "$SPICE_ROOT/lib/cspice.a" ] || { echo "kein $SPICE_ROOT/lib/cspice.a"; exit 1; }
[ -f "$SPICE_METAKERNEL" ]        || { echo "kein Metakernel $SPICE_METAKERNEL"; exit 1; }
echo "SPICE_ROOT=$SPICE_ROOT"
echo "SPICE_METAKERNEL=$SPICE_METAKERNEL"

# CDS Strasbourg ist seit Ende Nov. 2026 offline (Sicherheitsvorfall): Kataloge vom VizieR-Spiegel CfA.
# Ueberschreibbar; leer setzen (STARCHARTER_CDS_MIRROR=) fuer das Original.
export STARCHARTER_CDS_MIRROR=${STARCHARTER_CDS_MIRROR-https://vizier.cfa.harvard.edu/ftp/cats/}
echo "STARCHARTER_CDS_MIRROR=$STARCHARTER_CDS_MIRROR"

# MSYS2: os.system() der Python-Skripte ueber bash statt cmd.exe (siehe msys_shim/sitecustomize.py)
if [ -n "${MSYSTEM:-}" ]; then
    export PYTHONPATH="$(cd "$(dirname "$0")/msys_shim" && pwd -W)${PYTHONPATH:+;$PYTHONPATH}"
    echo "PYTHONPATH=$PYTHONPATH"
fi

cd "$SC"
grep -q USE_SPICE Makefile || { echo "Makefile ohne SPICE-Patch (Branch spice-ephemeris?)"; exit 1; }

case "$MODE" in
    setup) ./setup.sh --ephemeris 0 ;;
    make)  make clean && make ;;
    # setup.sh ab der Milchstrassen-Karte fortsetzen (Kataloge liegen schon da, kein erneuter Download)
    resume) { echo 'cwd=$(pwd)'; sed -n '/Make a blurred map of the Milky Way/,$p' setup.sh; } \
                | bash -s -- --ephemeris 0 ;;
    examples) ./runExamples.py --ephemeris 0 ;;
    *)     echo "unbekannter Modus $MODE"; exit 1 ;;
esac

ls -l bin/starchart.bin
