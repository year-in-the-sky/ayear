#!/bin/bash
# SPICE-Anschluss in einen frischen star-charter-Klon (Upstream dcf21/star-charter) einspielen.
# Im Fork ist das bereits auf dem Branch spice-ephemeris committet; dies ist der Weg fuer Docker/Upstream.
# Aufruf: patch_apply.sh <STARCHARTER_DIR>
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
SC=${1:?STARCHARTER_DIR fehlt}
PY=$(command -v python3 || command -v python)
cp "$here/spiceEphem.c" "$here/spiceEphem.h" "$SC/src/ephemCalc/"
"$PY" -I "$here/patch_jpl.py" "$SC/src/ephemCalc/jpl.c"
"$PY" -I "$here/patch_makefile.py" "$SC/Makefile"
"$PY" -I "$here/patch_msys_system.py" "$SC"
"$PY" -I "$here/patch_mingw.py" "$SC"
