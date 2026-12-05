#!/usr/bin/env python3
"""
tycho_select.py <BAHN.csv> <TYCHO2_ORDNER> <AUSGABE.csv> [--vmax 11.5] [--breite 0.08]

Waehlt aus Tycho-2 (tyc2.dat.NN.gz, VizieR I/259) die Sterne, die hoechstens --breite Grad neben der Bahn eines
Kleinplaneten liegen (Bahn = taegliche Orte aus `asteroids ... bahn`, linear unterteilt). Die topozentrische
Parallaxe eines Kleinplaneten ist < 10", die Breite reicht also mit Reserve.
V = VT - 0,090 (BT - VT) (Tycho-Umrechnung); mittlere Orte J2000 werden mit der Eigenbewegung auf J1991.25
zurueckgerechnet, damit asteroids.c dieselbe Epoche wie bei Hipparcos nimmt.
Ausgabe: nr,id,ra,dec,pmra,pmdec,v   (nr = Kleinplanet; ein Stern kann mehrfach vorkommen)
"""
import argparse
import csv
import gzip
import math
import pathlib
from collections import defaultdict

ZELLE = 0.25


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bahn")
    ap.add_argument("tycho")
    ap.add_argument("out")
    ap.add_argument("--vmax", type=float, default=11.5)
    ap.add_argument("--breite", type=float, default=0.08)
    a = ap.parse_args()

    bahnen = defaultdict(list)
    with open(a.bahn, encoding="utf-8") as f:
        for r in csv.reader(f):
            if r and r[0] == "bahn":
                bahnen[int(r[1])].append((float(r[3]) * 15.0, float(r[4])))
    # Bahnpunkte im Abstand <= breite/2 in ein Zellenraster
    raster = defaultdict(list)
    for nr, pts in bahnen.items():
        for (ra1, de1), (ra2, de2) in zip(pts, pts[1:]):
            dra = (ra2 - ra1 + 540.0) % 360.0 - 180.0
            c = math.cos(math.radians((de1 + de2) / 2))
            laenge = math.hypot(dra * c, de2 - de1)
            k = max(1, int(laenge / (a.breite / 2)) + 1)
            for i in range(k + 1):
                ra = (ra1 + dra * i / k) % 360.0
                de = de1 + (de2 - de1) * i / k
                raster[(int(ra // ZELLE), int((de + 90) // ZELLE))].append((nr, ra, de))
    print(f"{len(bahnen)} Bahnen, {sum(len(v) for v in raster.values())} Bahnpunkte")

    nra = int(360 / ZELLE)
    n_out = 0
    with open(a.out, "w", encoding="utf-8", newline="\n") as o:
        o.write("nr,id,ra,dec,pmra,pmdec,v\n")
        for datei in sorted(pathlib.Path(a.tycho).glob("tyc2.dat.*.gz")):
            with gzip.open(datei, "rt", encoding="latin-1") as f:
                for z in f:
                    s = z.split("|")
                    if len(s) < 20 or not s[2].strip():
                        continue
                    try:
                        bt = float(s[17]) if s[17].strip() else None
                        vt = float(s[19]) if s[19].strip() else None
                    except ValueError:
                        continue
                    if vt is None and bt is None:
                        continue
                    v = vt - 0.090 * (bt - vt) if (vt is not None and bt is not None) else (vt or bt)
                    if v > a.vmax:
                        continue
                    ra, de = float(s[2]), float(s[3])
                    ci, cj = int(ra // ZELLE), int((de + 90) // ZELLE)
                    treffer = set()
                    c = math.cos(math.radians(de))
                    for di in (-1, 0, 1):
                        for dj in (-1, 0, 1):
                            for nr, pra, pde in raster.get(((ci + di) % nra, cj + dj), ()):
                                if nr in treffer:
                                    continue
                                dra = (ra - pra + 540.0) % 360.0 - 180.0
                                if (dra * c) ** 2 + (de - pde) ** 2 <= a.breite ** 2:
                                    treffer.add(nr)
                    if not treffer:
                        continue
                    pa = float(s[4]) if s[4].strip() else 0.0
                    pd = float(s[5]) if s[5].strip() else 0.0
                    jahre = 8.75
                    ra91 = ra - pa / 3.6e6 / max(c, 1e-6) * jahre
                    de91 = de - pd / 3.6e6 * jahre
                    tid = "TYC " + "-".join(x.lstrip("0") or "0" for x in s[0].split())
                    for nr in sorted(treffer):
                        o.write(f"{nr},{tid},{ra91:.8f},{de91:.8f},{pa:.1f},{pd:.1f},{v:.2f}\n")
                        n_out += 1
    print(f"{n_out} Stern-Bahn-Paare bis {a.vmax} mag -> {a.out}")


if __name__ == "__main__":
    main()
