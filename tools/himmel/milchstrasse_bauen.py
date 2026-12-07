#!/usr/bin/env python3
"""
milchstrasse_bauen.py [--toleranz 0.15]

Milchstrassen-Umrisse fuer Karten und /himmel/ aus d3-celestial (data/mw.json, (c) 2015 Olaf Frohn, BSD-3-Clause;
Grundlage: Milky Way Outline Catalog, Jose R. Vieira). Liest
  $AYEAR/data/himmel/quellen/constellations/d3-celestial/mw.json   (5 Helligkeitsstufen ol1 ... ol5, GeoJSON,
                                                                    Laenge = Rektaszension -180 ... 180 Grad)
und schreibt
  $AYEAR/data/himmel/milchstrasse.json   {quelle, stufen: [[ring, ...] je Stufe], ring = [[ra, dec], ...]}
J2000, ra 0 ... 360, auf 0,01 Grad gerundet, Ringe mit Douglas-Peucker vereinfacht (Toleranz in Grad am Himmel).
Innerhalb einer Stufe gilt die Gerade-Ungerade-Regel (dunkle Wolken wie der Cygnus-Riss sind Loecher).
"""
import argparse
import json
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from himmel import kataloge  # noqa: E402

QUELLE = ("Milchstraße: d3-celestial mw.json, (c) 2015 Olaf Frohn, BSD-3-Clause, nach dem Milky Way Outline Catalog "
          "von Jose R. Vieira")


def _vektor(p):
    a, d = math.radians(p[0]), math.radians(p[1])
    return (math.cos(d) * math.cos(a), math.cos(d) * math.sin(a), math.sin(d))


def _abstand_grad(p, a, b):
    """Winkelabstand des Punkts p vom Grosskreisbogen a-b (Grad), fuer kurze Boegen"""
    vp, va, vb = _vektor(p), _vektor(a), _vektor(b)
    n = (va[1] * vb[2] - va[2] * vb[1], va[2] * vb[0] - va[0] * vb[2], va[0] * vb[1] - va[1] * vb[0])
    ln = math.sqrt(sum(x * x for x in n))
    if ln < 1e-12:
        return math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(vp, va))))))
    return abs(math.degrees(math.asin(max(-1.0, min(1.0, sum(x * y for x, y in zip(vp, n)) / ln)))))


def vereinfache(pk, tol):
    """Douglas-Peucker (iterativ) fuer einen offenen Linienzug"""
    if len(pk) < 3:
        return pk
    behalten = [False] * len(pk)
    behalten[0] = behalten[-1] = True
    stapel = [(0, len(pk) - 1)]
    while stapel:
        i, j = stapel.pop()
        best, k = -1.0, None
        for m in range(i + 1, j):
            d = _abstand_grad(pk[m], pk[i], pk[j])
            if d > best:
                best, k = d, m
        if k is not None and best > tol:
            behalten[k] = True
            stapel += [(i, k), (k, j)]
    return [p for p, b in zip(pk, behalten) if b]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--toleranz", type=float, default=0.15)
    a = ap.parse_args()
    q = kataloge.ordner() / "quellen" / "constellations" / "d3-celestial" / "mw.json"
    mw = json.loads(q.read_text(encoding="utf-8"))
    stufen, n0, n1 = [], 0, 0
    for f in sorted(mw["features"], key=lambda f: f["id"]):
        ringe = []
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for poly in polys:
            for ring in poly:
                pk = [[p[0] % 360.0, p[1]] for p in ring]
                if pk[0] == pk[-1]:
                    pk = pk[:-1]
                n0 += len(pk)
                # geschlossener Ring: an zwei gegenueberliegenden Punkten teilen, beide Haelften vereinfachen
                h = len(pk) // 2
                v = vereinfache(pk[:h + 1], a.toleranz)[:-1] + vereinfache(pk[h:] + [pk[0]], a.toleranz)[:-1]
                if len(v) >= 3:
                    ringe.append([[round(p[0], 2), round(p[1], 2)] for p in v])
                    n1 += len(v)
        stufen.append(ringe)
    aus = kataloge.ordner() / "milchstrasse.json"
    aus.write_text(json.dumps({"quelle": QUELLE, "aequinoktium": "J2000", "stufen": stufen}, ensure_ascii=False,
                              separators=(",", ":")), encoding="utf-8", newline="\n")
    print(f"{aus}: {len(stufen)} Stufen, Ringe {[len(s) for s in stufen]}, Punkte {n0} -> {n1}, "
          f"{aus.stat().st_size / 1e3:.0f} KB")


if __name__ == "__main__":
    main()
