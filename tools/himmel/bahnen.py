#!/usr/bin/env python3
"""
himmel.bahnen - kompakte Bahntabellen eines Jahres fuer die oeffentliche Himmelsansicht (web/himmel.js)

    python3 bahnen.py <AUSGABE.json> --jahr 2027

Zusammen mit sternkatalog.json (J2000, ~110 KB) ersetzt das die grosse Datei aus export.py (2,2 MB) auf der Seite.
Inhalt: {"v": 2, "jahr", "koerper": {NAME: {de, en, art, r (km), t0 (JD UTC), dt (Tage), ra[], dec[], d[] (km),
         mt0, mdt, mag[]}}}
scheinbar und geozentrisch, Aequinoktium des Datums (JS rechnet topozentrisch). Das Raster ist grob; himmel.js
interpoliert kubisch (4 Punkte). Rastertest 2027 gegen 30-min- bzw. 6-h-Werte (groesster Fehler):
    Mond 12 h 2,2"   Sonne/Venus 4 d 0,3"   Merkur 1 d 0,6"   Mars 4 d 0,9"   Jupiter/Saturn/Uranus 5 d 0,3"
    Neptun 10 d 0,6"      (linear waeren es beim Mond 4')
Die Tabellen beginnen am 29.12. des Vorjahres und enden am 4.1. des Folgejahres (jede Zeitzone plus Randpunkte).
"""
import argparse
import datetime as dt
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from himmel import ephem, kern  # noqa: E402

KOERPER = {  # Name: (de, en, art, Raster in Tagen)
    "SONNE": ("Sonne", "Sun", "sonne", 4.0), "MOND": ("Mond", "Moon", "mond", 0.5),
    "MERKUR": ("Merkur", "Mercury", "planet", 1.0), "VENUS": ("Venus", "Venus", "planet", 4.0),
    "MARS": ("Mars", "Mars", "planet", 4.0), "JUPITER": ("Jupiter", "Jupiter", "planet", 5.0),
    "SATURN": ("Saturn", "Saturn", "planet", 5.0), "URANUS": ("Uranus", "Uranus", "planet", 5.0),
    "NEPTUN": ("Neptun", "Neptune", "planet", 10.0)}
MAG_TAGE = 2.0   # Helligkeit: Raster, linear interpoliert (Merkur aendert sich am schnellsten, < 0,1 mag)


def _r(a, n):
    return [round(float(x), n) if n else int(round(float(x))) for x in np.ravel(a)]


def achse(jahr, schritt):
    t0 = dt.datetime(jahr - 1, 12, 29, tzinfo=dt.timezone.utc)
    t1 = dt.datetime(jahr + 1, 1, 4, tzinfo=dt.timezone.utc)
    n = int(np.ceil((t1 - t0).total_seconds() / 86400 / schritt)) + 1
    return t0, [t0 + dt.timedelta(days=i * schritt) for i in range(n)]


def eintrag(n, jahr):
    de, en, art, schritt = KOERPER[n]
    t0, tt = achse(jahr, schritt)
    ra, dec, d = ephem.scheinbar(n, kern.Zeit(tt))
    e = {"de": de, "en": en, "art": art, "r": ephem.RADIUS_KM[n], "t0": round(kern.jd(t0), 5), "dt": schritt,
         "ra": _r(ra, 4), "dec": _r(dec, 4), "d": _r(d, 0)}
    if n != "MOND":
        m0, mt = achse(jahr, MAG_TAGE)
        e.update(mt0=round(kern.jd(m0), 5), mdt=MAG_TAGE, mag=_r(ephem.helligkeit(n, kern.Zeit(mt)), 2))
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("aus")
    ap.add_argument("--jahr", type=int, required=True)
    a = ap.parse_args()
    d = {"v": 2, "jahr": a.jahr, "koerper": {n: eintrag(n, a.jahr) for n in KOERPER},
         "quelle": "NAIF SPICE DE442 · himmel"}
    p = pathlib.Path(a.aus)
    p.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    print(f"{p}: {sum(len(e['ra']) for e in d['koerper'].values())} Stuetzstellen, {p.stat().st_size / 1e3:.0f} KB")


if __name__ == "__main__":
    main()
