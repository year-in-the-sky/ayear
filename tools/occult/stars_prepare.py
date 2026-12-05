#!/usr/bin/env python3
"""
stars_prepare.py <STARCHARTER_DIR> <AUSGABE.csv> [--vmax 8.5] [--beta 18]

Sternliste fuer occult.c aus den Katalogen, die star-charter schon geladen hat:
  Hipparcos (I/239, hip_main.dat.gz): Position ICRS zur Epoche J1991.25, Eigenbewegung, V
  Kostjuk-Kreuzindex (IV/27A):         Bayer/Flamsteed + Sternbild zu HIP
  IAU-WGSN-Namensliste:                Eigenname zu HIP
Nur Sterne bis vmax und mit |ekliptikaler Breite| <= beta (Mond bis 5,3 Grad + Parallaxe,
Planeten bis ~8 Grad, Pluto 2027 bei -3 Grad; 18 Grad reicht mit Reserve).
Ausgabe: hip,ra,dec,pmra,pmdec,v,name   (Grad, mas/a, mag; Epoche J1991.25)
"""
import argparse
import gzip
import math
import pathlib
import re

GRIECH = {"alp": "α", "alf": "α", "ksi": "ξ", "bet": "β", "gam": "γ", "del": "δ", "eps": "ε", "zet": "ζ", "eta": "η", "the": "θ",
          "iot": "ι", "kap": "κ", "lam": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "omi": "ο", "pi": "π",
          "rho": "ρ", "sig": "σ", "tau": "τ", "ups": "υ", "phi": "φ", "chi": "χ", "psi": "ψ", "ome": "ω"}
EPS = math.radians(23.4392911)


def bayer(b):
    m = re.match(r"([a-z]+)(\d*)", b.strip())
    if not m or m.group(1)[:3] not in GRIECH:
        return b.strip()
    return GRIECH[m.group(1)[:3]] + (m.group(2).lstrip("0") and m.group(2).lstrip("0") or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sc")
    ap.add_argument("out")
    ap.add_argument("--vmax", type=float, default=8.5)
    ap.add_argument("--beta", type=float, default=18.0)
    a = ap.parse_args()
    d = pathlib.Path(a.sc) / "data" / "stars"

    namen = {}
    for z in (d / "bayerAndFlamsteed" / "catalog.dat").read_text(encoding="latin-1").splitlines():
        hip = z[31:37].strip()
        if not hip:
            continue
        fl, by, cst = z[64:67].strip(), z[68:73].strip(), z[74:77].strip()
        if by:
            namen[int(hip)] = f"{bayer(by)} {cst}"
        elif fl:
            namen[int(hip)] = f"{fl} {cst}"
    eigen = {}
    for z in (d / "brightStars" / "starNames_iau.txt").read_text(encoding="utf-8", errors="replace").splitlines():
        if z.startswith("#") or not z.strip():
            continue
        t = z.split()
        k = next((i for i, x in enumerate(t) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x)), None)
        if k is None or k < 5 or not t[k - 4].isdigit():
            continue
        eigen[int(t[k - 4])] = t[0]

    n = 0
    with gzip.open(d / "tycho1" / "hip_main.dat.gz", "rt", encoding="latin-1") as f, \
            open(a.out, "w", encoding="utf-8", newline="\n") as o:
        o.write("hip,ra,dec,pmra,pmdec,v,name\n")
        for z in f:
            s = z.split("|")
            try:
                hip, v = int(s[1]), float(s[5])
                ra, de = float(s[8]), float(s[9])
            except ValueError:
                continue
            if v > a.vmax:
                continue
            pa = float(s[12]) if s[12].strip() else 0.0
            pd = float(s[13]) if s[13].strip() else 0.0
            r, dd = math.radians(ra), math.radians(de)
            beta = math.asin(math.sin(dd) * math.cos(EPS) - math.cos(dd) * math.sin(EPS) * math.sin(r))
            if abs(math.degrees(beta)) > a.beta:
                continue
            nm = " ".join(x for x in (eigen.get(hip), namen.get(hip)) if x) or f"HIP {hip}"
            o.write(f"{hip},{ra:.8f},{de:.8f},{pa:.2f},{pd:.2f},{v:.2f},{nm.replace(',', ' ')}\n")
            n += 1
    print(f"{n} Sterne bis {a.vmax} mag, |beta| <= {a.beta} Grad -> {a.out}")


if __name__ == "__main__":
    main()
