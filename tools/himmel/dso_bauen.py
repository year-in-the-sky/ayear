#!/usr/bin/env python3
"""
dso_bauen.py [QUELLE] [ZIEL]  [--vmax 10.0]

Einmalig: schlanke Deep-Sky-Liste aus OpenNGC (Mattia Verga, CC BY-SA 4.0,
https://github.com/mattiaverga/OpenNGC) nach data/himmel/dso.json.
QUELLE (Standard $AYEAR/data/himmel/quellen/dso) enthaelt die Originaldateien NGC.csv und addendum.csv
(database_files/ im Repo, Semikolon-getrennt, Positionen J2000), dazu README.md und NGC_guide.txt.

Auswahl:
  - alle 110 Messier-Objekte (Spalte M; M 40, M 45 und M 102 stehen in addendum.csv; M 102 ist dort nach
    OpenNGC-Konvention eine Dublette von M 101 und bekommt dessen Daten mit art "Dup")
  - NGC/IC-Objekte (NGC.csv) bis --vmax (V, ohne V die B-Helligkeit); ohne Dubletten, nicht existierende
    Objekte, Einzel- und Doppelsterne, Sterngruppen und "Other"

Ergebnis dso.json:
  {quelle, lizenz, url, stand, felder: [id, typ, art, ra, dec, v, b, maj, min, pa, m, name], d: [[...], ...]}
  id    Katalogname ("NGC 1976", "IC 434", "Mel 22", "M 40")
  typ   G Galaxie, OC offener Haufen, GC Kugelsternhaufen, NB Nebel (Emission, Reflexion, HII, SNR),
        CN Haufen mit Nebel, PN planetarischer Nebel, AS Sterngruppe/Doppelstern (nur Messier: M 24, M 40, M 73)
  art   Typ in OpenNGC (G, OCl, GCl, HII, SNR, Cl+N, ..., Dup)
  ra, dec  J2000 in Grad (4 Stellen); v, b mag; maj, min Bogenminuten; pa Grad (Nord ueber Ost); m Messier-Nr.
  name  erster gebraeuchlicher Name (englisch, OpenNGC), sonst ""
Fehlende Werte: null. Reihenfolge: Messier nach Nummer, dann nach Helligkeit.
"""
import argparse
import csv
import json
import os
import pathlib
import re

TYP = {"G": "G", "GPair": "G", "GTrpl": "G", "GGroup": "G", "OCl": "OC", "GCl": "GC", "Cl+N": "CN",
       "PN": "PN", "HII": "NB", "EmN": "NB", "Neb": "NB", "RfN": "NB", "SNR": "NB",
       "*Ass": "AS", "**": "AS", "*": "AS", "Other": "AS"}
NICHT_NGC = {"Dup", "NonEx", "*", "**", "*Ass", "Other", "Nova", "DrkN"}
FELDER = ["id", "typ", "art", "ra", "dec", "v", "b", "maj", "min", "pa", "m", "name"]


def _zahl(s):
    s = (s or "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def _winkel(s, stunden):
    s = s.strip()
    if not s:
        return None
    vz = -1.0 if s.startswith("-") else 1.0
    g, m, x = (abs(float(t)) for t in s.lstrip("+-").split(":"))
    w = vz * (g + m / 60.0 + x / 3600.0)
    return w * 15.0 if stunden else w


def _id(name):
    """NGC0224 -> NGC 224, IC0434 -> IC 434, Mel022 -> Mel 22, M040 -> M 40"""
    t = re.match(r"^([A-Za-z]+)0*(\d+)(.*)$", name)
    return f"{t.group(1)} {t.group(2)}{t.group(3)}" if t else name


def lesen(datei):
    with open(datei, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def eintrag(z, art=None, m=None):
    rd = lambda v, n: None if v is None else round(v, n)      # noqa: E731
    name = (z.get("Common names") or "").split(",")[0].strip()
    return [_id(z["Name"]), TYP.get(z["Type"], "AS"), art or z["Type"], rd(_winkel(z["RA"], True), 4),
            rd(_winkel(z["Dec"], False), 4), _zahl(z["V-Mag"]), _zahl(z["B-Mag"]), _zahl(z["MajAx"]),
            _zahl(z["MinAx"]), _zahl(z["PosAng"]), m if m is not None else (int(z["M"]) if z["M"].strip() else None),
            name]


def main():
    a0 = pathlib.Path(os.environ.get("AYEAR", pathlib.Path.home() / "rechner" / "ayear"))
    ap = argparse.ArgumentParser()
    ap.add_argument("quelle", nargs="?", default=str(a0 / "data" / "himmel" / "quellen" / "dso"))
    ap.add_argument("ziel", nargs="?", default=str(a0 / "data" / "himmel" / "dso.json"))
    ap.add_argument("--vmax", type=float, default=10.0)
    a = ap.parse_args()
    q = pathlib.Path(a.quelle)
    ngc, add = lesen(q / "NGC.csv"), lesen(q / "addendum.csv")

    messier, andere, dup = {}, [], []
    for z, aus_ngc in [(z, True) for z in ngc] + [(z, False) for z in add]:
        m = int(z["M"]) if z["M"].strip() else None
        if z["Type"] == "Dup":
            if m is not None and z["Name"].startswith("M"):          # M102 (addendum): Dublette von M 101
                dup.append((int(z["Name"][1:]), m))
            continue
        if m is not None:
            if m in messier:
                raise SystemExit(f"Messier {m} doppelt: {messier[m][0]} und {z['Name']}")
            messier[m] = eintrag(z)
        elif aus_ngc and z["Type"] not in NICHT_NGC:
            v, b = _zahl(z["V-Mag"]), _zahl(z["B-Mag"])
            h = v if v is not None else b
            if h is not None and h <= a.vmax:
                andere.append(eintrag(z))
    for nr, master in dup:                                          # M 102 -> Daten von M 101, art "Dup"
        e = list(messier[master])
        e[0], e[2], e[10], e[11] = f"M {nr}", "Dup", nr, f"= M {master} (OpenNGC)"
        messier[nr] = e
    fehlt = sorted(set(range(1, 111)) - set(messier))
    if fehlt or len(messier) != 110:
        raise SystemExit(f"Messier unvollstaendig: {len(messier)}, fehlen {fehlt}")

    def hell(e):
        return e[5] if e[5] is not None else e[6] if e[6] is not None else 99.0
    d = [messier[k] for k in sorted(messier)] + sorted(andere, key=hell)
    aus = {"quelle": "OpenNGC (Mattia Verga), database_files/NGC.csv und addendum.csv",
           "lizenz": "CC BY-SA 4.0", "url": "https://github.com/mattiaverga/OpenNGC",
           "stand": (q / "QUELLE.txt").read_text(encoding="utf-8").split("\n")[0].strip()
           if (q / "QUELLE.txt").exists() else "",
           "felder": FELDER, "d": d}
    p = pathlib.Path(a.ziel)
    p.write_text(json.dumps(aus, ensure_ascii=False, separators=(",", ":")).replace("],[", "],\n["),
                 encoding="utf-8", newline="\n")
    typen = {}
    for e in andere:
        typen[e[1]] = typen.get(e[1], 0) + 1
    print(f"{p}: {len(messier)} Messier, {len(andere)} NGC/IC bis {a.vmax} mag {typen}, "
          f"{p.stat().st_size / 1e3:.0f} kB")


if __name__ == "__main__":
    main()
