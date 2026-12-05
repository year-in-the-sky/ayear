"""Hook the SPICE backend into src/ephemCalc/jpl.c (only active with -DUSE_SPICE)."""
import sys
from pathlib import Path

p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8")

def sub(old, new):
    global s
    assert s.count(old) == 1, f"nicht eindeutig: {old[:60]!r}"
    s = s.replace(old, new)

sub('#include "magnitudeEstimate.h"\n',
    '#include "magnitudeEstimate.h"\n\n#ifdef USE_SPICE\n#include "spiceEphem.h"\n#endif\n')

sub('void jpl_setEphemerisNumber(int de_number) {\n',
    'void jpl_setEphemerisNumber(int de_number) {\n'
    '#ifdef USE_SPICE\n'
    '    // With SPICE, the ephemeris is whatever SPK the meta-kernel loads; the DE number is informational only\n'
    '    JPL_EphemNumber = de_number;\n'
    '    jpl_shutdown();\n'
    '    return;\n'
    '#endif\n')

sub('void jpl_computeXYZ(int body_id, double jd, double *x, double *y, double *z) {\n',
    'void jpl_computeXYZ(int body_id, double jd, double *x, double *y, double *z) {\n'
    '#ifdef USE_SPICE\n'
    '    spiceEphem_computeXYZ(body_id, jd, x, y, z);\n'
    '    return;\n'
    '#endif\n')

sub('void jpl_shutdown() {\n',
    'void jpl_shutdown() {\n'
    '#ifdef USE_SPICE\n'
    '    spiceEphem_shutdown();\n'
    '#endif\n')

p.write_text(s, encoding="utf-8", newline="\n")
print("jpl.c gepatcht")
