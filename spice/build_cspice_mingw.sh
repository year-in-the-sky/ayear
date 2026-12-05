#!/bin/bash
# CSPICE (Windows-Quellpaket N0067) mit MinGW-gcc (MSYS2 UCRT64) zu cspice.a/csupport.a bauen.
# Aufruf in der UCRT64-Shell:  build_cspice_mingw.sh <SPICE_HOME>
# Quelle: <SPICE_HOME>/toolkit/cspice (entpacktes cspice.zip, unveraendert)
# Ziel:   <SPICE_HOME>/toolkit-mingw/cspice/{include,lib,exe}
# Getrennter Baum, damit der MSVC-Build in toolkit/ unberuehrt bleibt.
set -euo pipefail
SPICE_HOME=$(cd "${1:?Aufruf: build_cspice_mingw.sh <SPICE_HOME>}" && pwd)
src="$SPICE_HOME/toolkit/cspice"
root="$SPICE_HOME/toolkit-mingw/cspice"

rm -rf "$SPICE_HOME/toolkit-mingw"
mkdir -p "$root/lib" "$root/exe" "$root/src"
cp -r "$src/include" "$root/"
cp -r "$src/src/cspice" "$src/src/csupport" "$src/src/brief_c" "$root/src/"

# -std=gnu99: gcc>=15 nimmt sonst C23 an, und f2c-Funktionszeiger "f()" brechen.
# -fpermissive: gcc>=14 macht implizites int u. a. (alter f2c-Code) sonst zu Fehlern.
# Flags wie in mkprodct.bat des Windows-Pakets (gleiche f2c-Konfiguration, LLP64)
DEFS="-D_COMPLEX_DEFINED -DMSDOS -DOMIT_BLANK_CC -DNON_ANSI_STDIO"
FLAGS="-std=gnu99 -fpermissive -O2 -w $DEFS -I$root/include"
echo "$(gcc --version | head -1)"

cd "$root/src/cspice"
echo "cspice: $(ls *.c | wc -l) Dateien"
ls *.c | grep -v '^zzsecprt\.c$' | xargs -P "$(nproc)" -n 20 gcc -c $FLAGS
gcc -c -std=gnu99 -fpermissive -O0 -w $DEFS -I"$root/include" zzsecprt.c   # wie bei NAIF ohne Optimierung
ar crs "$root/lib/cspice.a" *.o && rm -f *.o

cd "$root/src/csupport"
gcc -c $FLAGS *.c
ar crs "$root/lib/csupport.a" *.o && rm -f *.o
ls -l "$root/lib"

# brief als Gegenprobe
cd "$root/src/brief_c"
gcc $FLAGS *.c "$root/lib/csupport.a" "$root/lib/cspice.a" -lm -o "$root/exe/brief.exe"
if [ -f "$SPICE_HOME/kernels/spk/de442.bsp" ]; then
    "$root/exe/brief.exe" -t "$SPICE_HOME/kernels/spk/de442.bsp" | head -8
fi
