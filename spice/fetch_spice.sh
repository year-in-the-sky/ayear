#!/bin/bash
# CSPICE-Quellpaket und Basis-Kernels von NAIF holen.
# Laeuft unter Linux (spaeter Docker) und MSYS2. Aufruf:
#   fetch_spice.sh <SPICE_HOME> [linux|windows]
# Ergebnis:
#   <SPICE_HOME>/_download/   Originalpaket
#   <SPICE_HOME>/toolkit/cspice/
#   <SPICE_HOME>/kernels/{lsk,pck,spk,fk}/
# Eigene Standort-Kernels (fk/kiel.tf, spk/kiel.bsp) kommen nicht von NAIF und
# muessen separat abgelegt werden. kiel.tf muss TKFRAME_EARTH_FIXED_RELATIVE = 'ITRF93' setzen.
# Die combined-BPC wird bei NAIF unter neuem Namen erneuert; dann hier und in ayear.tm anpassen.
set -euo pipefail

SPICE_HOME=${1:?Aufruf: fetch_spice.sh <SPICE_HOME> [linux|windows]}
PLATFORM=${2:-$( [ "$(uname -o 2>/dev/null)" = Msys ] && echo windows || echo linux )}
NAIF=https://naif.jpl.nasa.gov/pub/naif
DE=de442
DE_MD5=446656322267e7b819a26cb08a0d8718

mkdir -p "$SPICE_HOME"/{_download,toolkit,kernels/{lsk,pck,spk,fk}}
cd "$SPICE_HOME"

get() { curl -sSfL --retry 3 -o "$2" "$1"; echo "  $2"; }

echo "Toolkit ($PLATFORM)"
if [ "$PLATFORM" = windows ]; then
    get $NAIF/toolkit/C/PC_Windows_VisualC_64bit/packages/cspice.zip _download/cspice.zip
    [ -d toolkit/cspice ] || (cd toolkit && bsdtar -xf ../_download/cspice.zip 2>/dev/null || unzip -q ../_download/cspice.zip)
else
    get $NAIF/toolkit/C/PC_Linux_GCC_64bit/packages/cspice.tar.Z _download/cspice.tar.Z
    [ -d toolkit/cspice ] || (cd toolkit && gzip -dc ../_download/cspice.tar.Z | tar -xf -)
fi

echo "Kernels"
get $NAIF/generic_kernels/lsk/naif0012.tls                    kernels/lsk/naif0012.tls
get $NAIF/generic_kernels/pck/pck00011.tpc                    kernels/pck/pck00011.tpc
get $NAIF/generic_kernels/pck/gm_de440.tpc                    kernels/pck/gm_de440.tpc
get $NAIF/generic_kernels/pck/earth_1962_260806_2126_combined.bpc kernels/pck/earth_1962_260806_2126_combined.bpc   # ITRF93 bis 2126
get $NAIF/generic_kernels/pck/earth_latest_high_prec.bpc      kernels/pck/earth_latest_high_prec.bpc
get $NAIF/generic_kernels/pck/earth_fixed.tf                  kernels/fk/earth_fixed.tf
get $NAIF/generic_kernels/spk/planets/${DE}_tech-comments.txt kernels/spk/${DE}_tech-comments.txt
get $NAIF/generic_kernels/spk/planets/$DE.bsp                 kernels/spk/$DE.bsp

echo "Pruefsumme $DE.bsp"
echo "$DE_MD5  kernels/spk/$DE.bsp" | md5sum -c -
