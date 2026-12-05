#!/usr/bin/env python3
"""
patch_msys_system.py <STARCHARTER_DIR>

MSYS2/MinGW: Hilfsprogramme unter data_processing/ laufen nativ unter Windows.
  1. system() geht dort an cmd.exe ("mkdir -p a/b" -> "Syntaxfehler"). Unter _WIN32 wird jeder
     system()-Aufruf an "sh -c" weitergereicht (MSYS2-sh liegt im PATH der Setup-Shell).
  2. Makefiles backen $(shell pwd) als SRCDIR ein (/c/Users/...), das ein natives Programm nicht oeffnen
     kann. Wie im Haupt-Makefile: $(shell pwd -W 2>/dev/null || pwd) -> C:/Users/...
  3. Binaere Ausgabedateien (galaxymap.dat) im Windows-Textmodus verfaelscht: Programme mit main()
     setzen beim Start _set_fmode(_O_BINARY).
Idempotent; unter Linux ohne Wirkung (pwd -W schlaegt fehl, _WIN32 ist nicht gesetzt).
"""
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1])
SHIM = """
/* MSYS2: system() ueber sh statt cmd.exe (eingefuegt von patch_msys_system.py) */
#ifdef _WIN32
#include <stdio.h>
#include <stdlib.h>
static int msys_system(const char *cmd) {
    char buf[8192];
    size_t k = 0;
    const char *p;
    k += snprintf(buf, sizeof buf, "sh -c \\"");
    for (p = cmd; *p && k < sizeof buf - 4; p++) {
        if (*p == '"' || *p == '\\\\' || *p == '$' || *p == '`') buf[k++] = '\\\\';
        buf[k++] = *p;
    }
    buf[k++] = '"';
    buf[k] = 0;
    return system(buf);
}
#define system(c) msys_system(c)
#endif
"""

geaendert = []
for c in root.glob("data_processing/**/src/*.c"):
    s = c.read_text(encoding="utf-8", errors="surrogateescape", newline="")
    if "system(" not in s or "msys_system" in s:
        continue
    # nach dem letzten #include am Dateianfang einfuegen
    incs = list(re.finditer(r'^#include .*$', s, re.M))
    if not incs:
        continue
    pos = incs[-1].end()
    s = s[:pos] + "\n" + SHIM + s[pos:]
    c.write_text(s, encoding="utf-8", errors="surrogateescape", newline="")
    geaendert.append(str(c.relative_to(root)))

# 3. Binaerer Standard-Dateimodus: die Hilfsprogramme schreiben Binaerdaten mit fopen(..., "w")
#    (z. B. galaxymap.dat); im Windows-Textmodus wird vor jedes 0x0A ein 0x0D gesetzt.
BINMODE = """
/* MSYS2: fopen ohne 'b' wie unter Linux (eingefuegt von patch_msys_system.py) */
#ifdef _WIN32
#include <fcntl.h>
__attribute__((constructor)) static void msys_binmode(void) { _set_fmode(_O_BINARY); }
#endif
"""
for c in root.glob("data_processing/**/src/*.c"):
    s = c.read_text(encoding="utf-8", errors="surrogateescape", newline="")
    if "int main(" not in s or "msys_binmode" in s:
        continue
    incs = list(re.finditer(r'^#include .*$', s, re.M))
    if not incs:
        continue
    pos = incs[-1].end()
    s = s[:pos] + "\n" + BINMODE + s[pos:]
    c.write_text(s, encoding="utf-8", errors="surrogateescape", newline="")
    geaendert.append(str(c.relative_to(root)) + " (binmode)")

for m in root.glob("data_processing/**/Makefile"):
    s = m.read_text(encoding="utf-8", newline="")
    t = re.sub(r'^CWD=\$\(shell pwd\)\s*$', 'CWD=$(shell pwd -W 2>/dev/null || pwd)', s, flags=re.M)
    if t != s:
        m.write_text(t, encoding="utf-8", newline="")
        geaendert.append(str(m.relative_to(root)))

print("geaendert:", *geaendert, sep="\n  ") if geaendert else print("nichts zu tun")
