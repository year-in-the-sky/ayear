#!/usr/bin/env python3
"""
stars_prepare.py <STERNE_ORDNER> <AUSGABE.csv> [--vmax 9.0] [--tvmax 9.0] [--beta 18]

Sternliste fuer occult.c aus den Originalkatalogen in <STERNE_ORDNER> (ueblich $HIMMEL_DATEN/quellen/stars mit
tycho1/, tycho2/, bayerAndFlamsteed/, brightStars/; siehe tools/himmel/bau_kataloge.sh):
  Hipparcos (I/239, hip_main.dat.gz): Position ICRS zur Epoche J1991.25, Eigenbewegung, V
  Kostjuk-Kreuzindex (IV/27A):         Bayer/Flamsteed + Sternbild zu HIP
  IAU-WGSN-Namensliste:                Eigenname zu HIP
  Tycho-2 (I/259):                     zusaetzlich Sterne ohne HIP-Nummer bis tvmax (fuer Planetenbedeckungen;
                                       occult.c nimmt fuer den Mond weiter nur Sterne bis 8,5 mag)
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
    ap.add_argument("sterne")
    ap.add_argument("out")
    ap.add_argument("--vmax", type=float, default=9.0)
    ap.add_argument("--beta", type=float, default=18.0)
    ap.add_argument("--tvmax", type=float, default=9.0, help="Tycho-2-Sterne ohne HIP bis zu dieser V (0 = keine)")
    a = ap.parse_args()
    d = pathlib.Path(a.sterne)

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
        nt = tycho2(d / "tycho2", o, a.tvmax, a.beta) if a.tvmax > 0 else 0
    print(f"{n} Hipparcos-Sterne bis {a.vmax} mag, {nt} Tycho-2-Sterne (ohne HIP) bis {a.tvmax} mag, "
          f"|beta| <= {a.beta} Grad -> {a.out}")


def tycho2(ordner, o, vmax, beta_max):
    """Tycho-2 (I/259, tyc2.dat.NN.gz), nur Sterne ohne HIP-Nummer (die kommen aus Hipparcos).
    Felder durch | getrennt: 0 TYC1 TYC2 TYC3, 1 pflag, 2 mRAdeg, 3 mDEdeg (ICRS, Epoche J2000), 4 pmRA*cos(dec),
    5 pmDE (mas/a), 17 BT, 19 VT, 23 HIP, 24 RAdeg, 25 DEdeg (beobachtet, ~J1991). V = VT - 0,090 (BT - VT).
    Ausgabe wie Hipparcos auf J1991.25 zurueckgerechnet; hip = 0."""
    n = 0
    for pf in sorted(ordner.glob("tyc2.dat.*.gz")):
        with gzip.open(pf, "rt", encoding="latin-1") as f:
            for z in f:
                s = z.split("|")
                if len(s) < 26 or s[23].strip():
                    continue
                try:
                    vt = float(s[19])
                except ValueError:
                    continue
                bt = float(s[17]) if s[17].strip() else None
                v = vt - 0.090 * (bt - vt) if bt is not None else vt
                if v > vmax:
                    continue
                if s[1].strip() == "X" or not s[2].strip():     # keine mittlere Position: beobachtete, ohne EB
                    ra, de, pa, pd, jahre = float(s[24]), float(s[25]), 0.0, 0.0, 0.0
                else:
                    ra, de = float(s[2]), float(s[3])
                    pa, pd = float(s[4] or 0), float(s[5] or 0)
                    jahre = 2000.0 - 1991.25
                    de0 = de
                    de -= jahre * pd / 3.6e6
                    ra -= jahre * pa / 3.6e6 / max(math.cos(math.radians(de0)), 1e-6)
                r, dd = math.radians(ra), math.radians(de)
                beta = math.asin(math.sin(dd) * math.cos(EPS) - math.cos(dd) * math.sin(EPS) * math.sin(r))
                if abs(math.degrees(beta)) > beta_max:
                    continue
                t1, t2, t3 = s[0].split()
                o.write(f"0,{ra % 360:.8f},{de:.8f},{pa:.2f},{pd:.2f},{v:.2f},TYC {int(t1)}-{int(t2)}-{int(t3)}\n")
                n += 1
    return n


if __name__ == "__main__":
    main()
