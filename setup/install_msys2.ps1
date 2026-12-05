# MSYS2 (UCRT64) nach C:\msys64 installieren und die Pakete fuer CSPICE/star-charter holen.
# So auf dem Rechenrechner am 2026-12-05 gelaufen. Release und SHA256 bei neuer Version anpassen:
# https://github.com/msys2/msys2-installer/releases
$ErrorActionPreference = 'Stop'
$rel  = '2026-11-20'
$name = 'msys2-base-x86_64-20261120.sfx.exe'
$sha  = '4f6dadfdb2c9be5fc1938e30b635cb72bb4344c35e8b6fd225bc3250fcab5897'
if (Test-Path C:\msys64) { throw 'C:\msys64 existiert schon' }
$f = Join-Path $env:TEMP $name
Invoke-WebRequest -UseBasicParsing "https://github.com/msys2/msys2-installer/releases/download/$rel/$name" -OutFile $f
if ((Get-FileHash $f -Algorithm SHA256).Hash.ToLower() -ne $sha) { throw 'Pruefsumme falsch' }
& $f -y -oC:\ | Out-Null

$ErrorActionPreference = 'Continue'
$b = 'C:\msys64\usr\bin\bash.exe'
$env:MSYSTEM = 'UCRT64'; $env:CHERE_INVOKING = '1'
& $b -lc 'true'
& $b -lc 'pacman -Syuu --noconfirm'      # 1. Lauf aktualisiert pacman/msys-runtime
& $b -lc 'pacman -Syuu --noconfirm'      # 2. Lauf den Rest
& $b -lc ('pacman -S --needed --noconfirm make git wget gzip ' +
          'mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-pkgconf mingw-w64-ucrt-x86_64-cmake ' +
          'mingw-w64-ucrt-x86_64-cairo mingw-w64-ucrt-x86_64-gsl mingw-w64-ucrt-x86_64-libpng mingw-w64-ucrt-x86_64-zlib ' +
          'mingw-w64-ucrt-x86_64-python mingw-w64-ucrt-x86_64-python-numpy mingw-w64-ucrt-x86_64-python-matplotlib mingw-w64-ucrt-x86_64-imagemagick')
& $b -lc 'gcc --version | head -1; pkg-config --modversion cairo gsl libpng; python3 --version'
