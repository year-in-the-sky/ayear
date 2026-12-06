#!/usr/bin/env python3
"""
pruefen_horizons.py [--komet ZEILE_AUS_CometEls] - Stichprobe himmel gegen JPL Horizons (Netz noetig)

Vergleicht fuer Kiel (kern.ORTE["Kiel"] aus data/orte.json: 54,3333 N, 10,1803 O, 20 m) zu einigen Zeitpunkten 2027:
  scheinbare topozentrische RA/Dec des Datums und Az/Alt ohne Refraktion (Horizons QUANTITIES 2, 4, airless)
  fuer Sonne, Mond, Mars, Jupiter, (1) Ceres (SPK) und optional einen Kometen (Zweikoerperbahn aus MPC-Elementen)
  sowie astrometrische geozentrische RA/Dec J2000 (QUANTITIES 1) fuer Ceres (Aufsuchkarte).
Ausgabe: Abweichungen in Bogensekunden.
"""
import argparse
import datetime as dt
import math
import os
import pathlib
import sys
import urllib.parse
import urllib.request

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from himmel import ephem, kern  # noqa: E402

API = "https://ssd.jpl.nasa.gov/api/horizons.api"
ORT = kern.ORTE["Kiel"]
ZEITEN = ["2027-01-05 23:40", "2027-03-01 20:00", "2027-06-21 21:30", "2027-10-15 03:00"]


def horizons(cmd, t, quant, topo=True):
    p = {"format": "text", "COMMAND": f"'{cmd}'", "EPHEM_TYPE": "'OBSERVER'", "TLIST": f"'{t}'",
         "QUANTITIES": f"'{quant}'", "ANG_FORMAT": "'DEG'", "APPARENT": "'AIRLESS'", "EXTRA_PREC": "'YES'",
         "TIME_TYPE": "'UT'", "CSV_FORMAT": "'YES'"}
    if topo:
        p.update({"CENTER": "'coord@399'", "COORD_TYPE": "'GEODETIC'",
                  "SITE_COORD": f"'{ORT.lon},{ORT.lat},{ORT.h / 1000}'"})
    else:
        p["CENTER"] = "'500@399'"
    txt = urllib.request.urlopen(API + "?" + urllib.parse.urlencode(p), timeout=60).read().decode()
    z = txt.split("$$SOE")[1].split("$$EOE")[0].strip().splitlines()[0]
    w = [x.strip() for x in z.split(",")]
    zahlen = [float(x) for x in w[1:] if x and x.replace(".", "", 1).replace("-", "", 1).replace("+", "", 1).isdigit()]
    return zahlen


def horizons_elemente(cmd, t):
    """oskulierende heliozentrische Elemente (Ekliptik J2000) zum Zeitpunkt t (TDB ~ UT hier egal)"""
    p = {"format": "text", "COMMAND": f"'{cmd}'", "EPHEM_TYPE": "'ELEMENTS'", "TLIST": f"'{t}'",
         "CENTER": "'500@10'", "REF_PLANE": "'ECLIPTIC'", "REF_SYSTEM": "'J2000'", "CSV_FORMAT": "'YES'",
         "OUT_UNITS": "'AU-D'"}
    txt = urllib.request.urlopen(API + "?" + urllib.parse.urlencode(p), timeout=60).read().decode()
    w = [x.strip() for x in txt.split("$$SOE")[1].split("$$EOE")[0].strip().splitlines()[0].split(",")]
    return dict(zip(("EC", "QR", "IN", "OM", "W", "Tp"), map(float, w[2:8])))


def bogensek(a, b):
    return ((a - b + 180) % 360 - 180) * 3600


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--komet", default=None, help="Horizons-Bezeichnung;MPC-Zeile (q e i knoten peri tp_jd H n)")
    a = ap.parse_args()
    ayear = pathlib.Path(os.environ.get("AYEAR", pathlib.Path.home() / "rechner" / "ayear"))
    ephem.lade(ayear / "data" / "asteroids" / "a000001.bsp")
    ziele = [("SONNE", "10"), ("MOND", "301"), ("MARS", "499"), ("JUPITER", "599"), (20000001, "1;")]
    if a.komet:
        des, w = a.komet.split("|")
        ziele.append((ephem.Bahn(*map(float, w.split()[:6]), name=des), des))
    print(f"{'Ziel':10s} {'Zeit UTC':16s} {'dRA*cos':>8s} {'dDec':>7s} {'dAz*cos':>8s} {'dAlt':>7s}  [\"]")
    for t in ZEITEN:
        u = dt.datetime.fromisoformat(t).replace(tzinfo=dt.timezone.utc)
        z = kern.Zeit([u])
        for ziel, cmd in ziele:
            try:
                h = horizons(cmd, t, "2,4")
            except Exception as e:                      # noqa: BLE001
                print(f"{str(ziel):10s} {t}  Horizons-Fehler: {e}")
                continue
            ra, dec, _ = ephem.scheinbar(ziel, z, ORT)
            az, alt = kern.azalt(ra, dec, z, ORT, refraktion_an=False)
            c = math.cos(math.radians(h[1]))
            n = ziel.name if isinstance(ziel, ephem.Bahn) else str(ziel)
            print(f"{n:10s} {t:16s} {bogensek(ra[0], h[0]) * c:8.2f} {(dec[0] - h[1]) * 3600:7.2f} "
                  f"{bogensek(az[0], h[2]) * math.cos(math.radians(h[3])):8.2f} {(alt[0] - h[3]) * 3600:7.2f}")
    print("astrometrisch J2000, geozentrisch (Aufsuchkarte):")
    for t in ZEITEN:
        u = dt.datetime.fromisoformat(t).replace(tzinfo=dt.timezone.utc)
        h = horizons("1;", t, "1", topo=False)
        ra, dec, _ = ephem.astrometrisch(20000001, kern.Zeit([u]))
        print(f"{'Ceres':10s} {t:16s} {bogensek(ra[0], h[0]) * math.cos(math.radians(h[1])):8.2f} "
              f"{(dec[0] - h[1]) * 3600:7.2f}")
    # Zweikoerperbahn (ephem.Bahn) mit JPLs eigenen oskulierenden Elementen zum Zeitpunkt: prueft den Code,
    # unabhaengig von Unterschieden zwischen MPC- und JPL-Bahnloesung
    print("Bahn aus JPL-Elementen zur Epoche (astrometrisch J2000, geozentrisch):")
    for cmd, n in (("1;", "Ceres"),) + (((a.komet.split("|")[0], "Komet"),) if a.komet else ()):
        for t in ZEITEN[1:3]:
            e = horizons_elemente(cmd, t)
            b = ephem.Bahn(e["QR"], e["EC"], e["IN"], e["OM"], e["W"], e["Tp"], name=n)
            u = dt.datetime.fromisoformat(t).replace(tzinfo=dt.timezone.utc)
            for tage in (0, 30):
                tt = (u + dt.timedelta(days=tage)).strftime("%Y-%m-%d %H:%M")
                h = horizons(cmd, tt, "1", topo=False)
                ra, dec, _ = ephem.astrometrisch(b, kern.Zeit([u + dt.timedelta(days=tage)]))
                print(f"{n:10s} Epoche {t} +{tage:2d} d {bogensek(ra[0], h[0]) * math.cos(math.radians(h[1])):9.2f} "
                      f"{(dec[0] - h[1]) * 3600:8.2f}")
    print("Zeitzonen: ", kern.utc("2027-03-28 02:30", "Europe/Berlin"), kern.utc("2027-10-31 02:30", "Europe/Berlin"),
          kern.utc("2027-07-01 22:00", "America/New_York"), np.round(kern.gast(kern.Zeit([u]))[0], 6))


if __name__ == "__main__":
    main()
