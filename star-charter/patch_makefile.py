"""Optional SPICE support in star-charter's Makefile: make SPICE_ROOT=... SPICE_METAKERNEL=..."""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")

def sub(old, new):
    global s
    assert s.count(old) == 1, f"nicht eindeutig: {old[:60]!r}"
    s = s.replace(old, new)

# Native Windows paths under MSYS2 (pwd -W), so SRCDIR works for the MinGW binary at run time
sub("CWD=$(shell pwd)\n", "CWD=$(shell pwd -W 2>/dev/null || pwd)\n")

sub("ephemCalc/jpl.c \\\n", "ephemCalc/jpl.c ephemCalc/spiceEphem.c \\\n")
sub("ephemCalc/jpl.h ", "ephemCalc/jpl.h ephemCalc/spiceEphem.h ")

sub('-D SRCDIR=\\"$(CWD)/$(LOCAL_SRCDIR)/\\"\n',
    '-D SRCDIR=\\"$(CWD)/$(LOCAL_SRCDIR)/\\"\n'
    '\n'
    '# Ephemerides from NAIF SPICE kernels instead of JPL ASCII files (fork ayear):\n'
    '#   make SPICE_ROOT=/path/to/cspice SPICE_METAKERNEL=/path/to/ayear.tm\n'
    'ifneq ($(SPICE_ROOT),)\n'
    'SWITCHES += -D USE_SPICE=1 -I $(SPICE_ROOT)/include -D SPICE_METAKERNEL=\\"$(SPICE_METAKERNEL)\\"\n'
    'LIBS     := $(SPICE_ROOT)/lib/cspice.a $(LIBS)\n'
    'endif\n')

p.write_text(s, encoding="utf-8", newline="\n")
print("Makefile gepatcht")
