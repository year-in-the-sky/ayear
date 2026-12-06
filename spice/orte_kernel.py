#!/usr/bin/env python3
"""orte_kernel.py - SPICE-Kernel der Beobachtungsorte aus data/orte.json erzeugen.

Schreibt <kernels>/fk/orte.tf  (EARTH_FIXED = ITRF93, je Ort Koerper <kuerzel> und Rahmen <kuerzel>_TOPO:
                                +X Nord, +Y West, +Z Zenit, wie das fruehere kiel.tf)
        <kernels>/spk/orte.bsp (Ortsvektoren, WGS84, ueber orte_spk.c)
ayear.tm laedt beide. Nach einer Aenderung an orte.json einfach erneut aufrufen (run_ort.sh tut das).

Aufruf: orte_kernel.py [--orte data/orte.json] [--kernels $AYEAR/spice/kernels] [--spice-root CSPICE]
"""
import argparse
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

HIER = pathlib.Path(__file__).resolve().parent


def lies_orte(pfad):
    d = json.loads(pathlib.Path(pfad).read_text(encoding="utf-8"))
    orte = d["orte"]
    ids, kz, naif = set(), set(), set()
    for o in orte:
        for k in ("id", "kuerzel", "naif", "lat", "lon", "hoehe", "tz"):
            if k not in o:
                sys.exit(f"orte.json: Ort {o.get('id', '?')} ohne {k}")
        if not re.fullmatch(r"[a-z0-9-]+", o["id"]):
            sys.exit(f"orte.json: id {o['id']!r} nur a-z0-9-")
        if not re.fullmatch(r"[A-Z][A-Z0-9]{0,15}", o["kuerzel"]):
            sys.exit(f"orte.json: kuerzel {o['kuerzel']!r} nur A-Z0-9, hoechstens 16 Zeichen")
        if not 399800 <= o["naif"] <= 399999:
            sys.exit(f"orte.json: naif {o['naif']} ausserhalb 399800-399999")
        for menge, wert in ((ids, o["id"]), (kz, o["kuerzel"]), (naif, o["naif"])):
            if wert in menge:
                sys.exit(f"orte.json: {wert} doppelt")
            menge.add(wert)
    if d.get("standard") not in ids:
        sys.exit("orte.json: standard fehlt oder ist kein Ort")
    return d


def tf_text(orte):
    z = ["KPL/FK", "", "   Beobachtungsorte fuer ayear, erzeugt von build/spice/orte_kernel.py aus data/orte.json.",
         "   Nicht von Hand aendern. EARTH_FIXED = ITRF93 (Erdorientierung aus den BPCs im Metakernel).", "",
         "\\begindata", "",
         "TKFRAME_EARTH_FIXED_RELATIVE = 'ITRF93'",
         "TKFRAME_EARTH_FIXED_SPEC     = 'MATRIX'",
         "TKFRAME_EARTH_FIXED_MATRIX   = ( 1 0 0  0 1 0  0 0 1 )", ""]
    for o in orte:
        k, n, f = o["kuerzel"], o["naif"], 1000000 + o["naif"]
        z += [f"NAIF_BODY_NAME += '{k}'", f"NAIF_BODY_CODE += {n}", "",
              f"FRAME_{k}_TOPO = {f}", f"FRAME_{f}_NAME = '{k}_TOPO'", f"FRAME_{f}_CLASS = 4",
              f"FRAME_{f}_CLASS_ID = {f}", f"FRAME_{f}_CENTER = {n}", f"OBJECT_{n}_FRAME = '{k}_TOPO'", "",
              f"TKFRAME_{k}_TOPO_RELATIVE = 'EARTH_FIXED'", f"TKFRAME_{k}_TOPO_SPEC = 'ANGLES'",
              f"TKFRAME_{k}_TOPO_UNITS = 'DEGREES'", f"TKFRAME_{k}_TOPO_AXES = ( 3, 2, 3 )",
              f"TKFRAME_{k}_TOPO_ANGLES = ( {-o['lon']:.7f}, {-(90 - o['lat']):.7f}, 180.0 )", ""]
    z += ["\\begintext", ""]
    return "\n".join(z)


def main():
    ayear = pathlib.Path(os.environ.get("AYEAR", pathlib.Path.home() / "rechner" / "ayear"))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--orte", default=str(ayear / "data" / "orte.json"))
    ap.add_argument("--kernels", default=str(ayear / "spice" / "kernels"))
    ap.add_argument("--spice-root", default=str(ayear / "spice" / "toolkit-mingw" / "cspice"))
    a = ap.parse_args()
    d = lies_orte(a.orte)
    k = pathlib.Path(a.kernels)
    tf = k / "fk" / "orte.tf"
    tf.write_text(tf_text(d["orte"]), encoding="utf-8", newline="\n")
    exe = HIER / ("orte_spk.exe" if os.name == "nt" or os.environ.get("MSYSTEM") else "orte_spk")
    quelle = HIER / "orte_spk.c"
    if not exe.exists() or quelle.stat().st_mtime > exe.stat().st_mtime:
        sr = pathlib.Path(a.spice_root)
        subprocess.run([shutil.which("gcc") or "gcc", "-O2", "-std=gnu99", f"-I{sr / 'include'}", str(quelle),
                        str(sr / "lib" / "cspice.a"), "-lm", "-o", str(exe)], check=True)
    lsk = k / "lsk" / "naif0012.tls"
    bsp = k / "spk" / "orte.bsp"
    args = [f"{o['kuerzel']}:{o['naif']}:{o['lat']}:{o['lon']}:{o['hoehe']}" for o in d["orte"]]
    p = lambda x: str(x).replace("\\", "/")
    subprocess.run([str(exe), p(lsk), p(tf), p(bsp)] + args, check=True)
    print(f"geschrieben: {tf}, {bsp} ({len(d['orte'])} Orte, Standard {d['standard']})")


if __name__ == "__main__":
    main()
