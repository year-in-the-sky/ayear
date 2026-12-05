#!/usr/bin/env python3
"""
patch_mingw.py <STARCHARTER_DIR>

MinGW-Luecken im Hauptprogramm (alles nur unter _WIN32 wirksam, idempotent, Zeilenenden bleiben):
  1. kein <glob.h>/<wordexp.h>: deepSkyOutlines.c bindet src/coreUtils/winGlob.h ein
     (liegt neben diesem Skript und wird mitkopiert)
  2. kein gethostname() ohne Winsock: orbitalElements.c nimmt %COMPUTERNAME%
  3. nur 512 offene Dateien in der Windows-CRT: main.c ruft _setmaxstdio(8192)
  4. Textmodus der Windows-CRT: main.c setzt _set_fmode(_O_BINARY), fopen wie unter Linux
  5. popen() ueber cmd.exe kennt zcat nicht: starListReader.c nimmt gzip -dc
"""
import pathlib
import shutil
import sys

root = pathlib.Path(sys.argv[1])
shutil.copy(pathlib.Path(__file__).with_name("winGlob.h"), root / "src/coreUtils/winGlob.h")
c = root / "src/astroGraphics/deepSkyOutlines.c"
s = c.read_text(encoding="utf-8", newline="")
alt = "#include <glob.h>\n#include <wordexp.h>\n"
neu = "#ifdef _WIN32\n#include \"coreUtils/winGlob.h\"\n#else\n#include <glob.h>\n#include <wordexp.h>\n#endif\n"
if "winGlob.h" in s:
    print("schon gepatcht")
elif alt in s:
    c.write_text(s.replace(alt, neu, 1), encoding="utf-8", newline="")
    print("gepatcht:", c.relative_to(root))
else:
    sys.exit("Include-Zeilen nicht gefunden")

o = root / "src/ephemCalc/orbitalElements.c"
s = o.read_text(encoding="utf-8", newline="")
alt = "    gethostname(set->file_creation_hostname, sizeof(set->file_creation_hostname));\n"
neu = ("#ifdef _WIN32\n"
       "    snprintf(set->file_creation_hostname, sizeof(set->file_creation_hostname), \"%s\",\n"
       "             getenv(\"COMPUTERNAME\") ? getenv(\"COMPUTERNAME\") : \"unknown\");\n"
       "#else\n" + alt + "#endif\n")
if "COMPUTERNAME" in s:
    print("schon gepatcht:", o.relative_to(root))
elif alt in s:
    o.write_text(s.replace(alt, neu, 1), encoding="utf-8", newline="")
    print("gepatcht:", o.relative_to(root))
else:
    sys.exit("gethostname-Zeile nicht gefunden")

# 3. Windows-CRT erlaubt nur 512 offene FILE*-Streams (Linux 1024); star-charter braucht mehr
#    ("Too many open files" beim Zeichnen der Deep-Sky-Umrisse). Beim Start auf 8192 anheben.
m = root / "src/main.c"
s = m.read_text(encoding="utf-8", newline="")
alt = "    // Initialise sub-modules\n"
neu = ("#ifdef _WIN32\n"
       "    _setmaxstdio(8192);  // MinGW: Standardgrenze 512 offene Dateien ist zu knapp\n"
       "#endif\n\n" + alt)
if "_setmaxstdio" in s:
    print("schon gepatcht:", m.relative_to(root))
elif alt in s:
    m.write_text(s.replace(alt, neu, 1), encoding="utf-8", newline="")
    print("gepatcht:", m.relative_to(root))
else:
    sys.exit("Einstiegspunkt in main.c nicht gefunden")

# 4. Textmodus: Windows-fopen(..., "r") uebersetzt CRLF und endet bei 0x1A; star-charter liest
#    Binaerdateien (Sternkatalog .bin, Milchstrassen-Karte) mit "r". Standardmodus auf binaer setzen,
#    dann verhaelt sich jedes fopen wie unter Linux.
s = m.read_text(encoding="utf-8", newline="")
alt = "    _setmaxstdio(8192);  // MinGW: Standardgrenze 512 offene Dateien ist zu knapp\n"
neu = alt + "    _set_fmode(_O_BINARY);  // MinGW: fopen ohne 'b' wie unter Linux (kein Textmodus)\n"
if "_set_fmode" in s:
    print("schon gepatcht: binaerer Standardmodus")
elif alt in s:
    s = s.replace(alt, neu, 1).replace("#include <stdio.h>\n", "#include <stdio.h>\n#ifdef _WIN32\n#include <fcntl.h>\n#endif\n", 1)
    m.write_text(s, encoding="utf-8", newline="")
    print("gepatcht: binaerer Standardmodus in", m.relative_to(root))
else:
    sys.exit("_setmaxstdio-Zeile fehlt (Schritt 3)")

# 5. popen() geht unter Windows an cmd.exe, und zcat ist in MSYS2 nur ein sh-Skript: gzip -dc nehmen.
r = root / "src/astroGraphics/starListReader.c"
s = r.read_text(encoding="utf-8", newline="")
alt = '    sprintf(cmd, "zcat %s", ascii_star_catalogue);\n'
neu = ('#ifdef _WIN32\n    sprintf(cmd, "gzip -dc \\"%s\\"", ascii_star_catalogue);  // cmd.exe kennt zcat nicht\n'
       '#else\n' + alt + '#endif\n')
if "gzip -dc" in s:
    print("schon gepatcht:", r.relative_to(root))
elif alt in s:
    r.write_text(s.replace(alt, neu, 1), encoding="utf-8", newline="")
    print("gepatcht:", r.relative_to(root))
else:
    sys.exit("zcat-Zeile nicht gefunden")
