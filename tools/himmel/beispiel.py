#!/usr/bin/env python3
"""
beispiel.py <AUSGABE> [--lang de|en]

Beispiel-Ersatz fuer star-charter mit himmel:
  1. Aufsuchkarte (1) Ceres 1.1.-5.6.2027 (SPK aus Horizons, $AYEAR/data/asteroids/a000001.bsp), Datumsmarken
     mit Helligkeit, Aequinoktium J2000
  2. Horizontansicht Kiel, 16.2.2027 21:20 MEZ (beste Hoehe von Ceres), Blick nach Sueden, Ceres eingetragen
  3. Ganzhimmel-Karte Kiel zur selben Zeit
Ausgabe: PNG (150 dpi) und PDF je Karte, englisch mit _EN.
"""
import argparse
import datetime as dt
import os
import pathlib
import sys

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import sprache as S  # noqa: E402
from himmel import ephem, karten, kern  # noqa: E402

AYEAR = pathlib.Path(os.environ.get("AYEAR", pathlib.Path.home() / "rechner" / "ayear"))


def speichern(fig, aus, name):
    for e in ("png", "pdf"):
        p = pathlib.Path(S.endung(aus / f"{name}.{e}"))
        fig.savefig(p, dpi=150)
        print("->", p)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ausgabe")
    ap.add_argument("--lang", default=None)
    a = ap.parse_args()
    S.setze(a.lang)
    aus = pathlib.Path(a.ausgabe)
    aus.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "pdf.fonttype": 42})
    quelle = S.T("Kataloge Hipparcos, Tycho-2, IAU · Bahn JPL Horizons (SPK), NAIF SPICE DE442 · himmel",
                 "Catalogues Hipparcos, Tycho-2, IAU · orbit JPL Horizons (SPK), NAIF SPICE DE442 · himmel")

    # 1. Aufsuchkarte Ceres
    ephem.lade(AYEAR / "data" / "asteroids" / "a000001.bsp")
    tage = [dt.datetime(2027, 1, 1, 23, tzinfo=dt.timezone.utc) + dt.timedelta(days=i) for i in range(156)]
    z = kern.Zeit(tage)
    ra, dec, _ = ephem.astrometrisch(20000001, z)
    i, r, d = ephem.phasenwinkel(20000001, z)
    al = np.radians(i)
    phi = 0.88 * np.exp(-3.33 * np.tan(al / 2) ** 0.63) + 0.12 * np.exp(-1.87 * np.tan(al / 2) ** 1.22)
    mag = 3.34 + 5 * np.log10(r * d) - 2.5 * np.log10(phi)            # H = 3,34, G = 0,12 (asteroids.csv)
    marken = [(k, f"{S.datum(tage[k], False)} {S.zahl(mag[k], 1)} mag") for k in range(0, len(tage), 14)]
    fig = plt.figure(figsize=(8.0, 7.2))
    ax = fig.add_axes([0.07, 0.08, 0.9, 0.85])
    karten.aufsuchkarte(ax, ra, dec, tage, marken=marken,
                        titel=S.T(f"(1) Ceres 2027: Bahn {S.datum(tage[0], False)}–{S.datum(tage[-1])}",
                                  f"(1) Ceres 2027: path {S.datum(tage[0], False)}–{S.datum(tage[-1])}"),
                        quelle=quelle)
    speichern(fig, aus, "AUFSUCH_Ceres_2027")

    # 2. Horizontansicht und 3. Ganzhimmel, Kiel 16.2.2027 21:20 MEZ
    ort = kern.ORTE["Kiel"]
    t = kern.utc("2027-02-16 21:20", ort.tz)
    zt = kern.Zeit([t])
    rc, dc, _ = ephem.scheinbar(20000001, zt, ort)
    fig = plt.figure(figsize=(9.6, 7.8))
    ax = fig.add_axes([0.02, 0.06, 0.96, 0.86])
    k = karten.horizontansicht(ax, t, ort, az_mitte=180, breite=110, hoehe=72, quelle=quelle.replace(
        S.T("Bahn", "orbit"), "Ceres"))
    k.objekt(rc, dc, "Ceres", farbe=karten.FARBE["spur"], groesse=3.0)
    speichern(fig, aus, "HORIZONT_Kiel_20270216")

    fig = plt.figure(figsize=(7.5, 8.0))
    ax = fig.add_axes([0.03, 0.03, 0.94, 0.9])
    k = karten.ganzhimmel(ax, t, ort, quelle="Hipparcos, IAU, d3-celestial · NAIF SPICE DE442 · himmel")
    k.objekt(rc, dc, "Ceres", farbe=karten.FARBE["spur"], groesse=3.0)
    speichern(fig, aus, "GANZHIMMEL_Kiel_20270216")


if __name__ == "__main__":
    main()
