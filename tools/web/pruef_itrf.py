#!/usr/bin/env python3
"""pruef_itrf.py - Standortrahmen (kiel.tf) gegen das himmel-Modul pruefen.

Rechnet mit pruef_itrf (SPICE, Rahmen <standort>_TOPO wie alle ayear-Rechnungen) und mit
himmel.referenz.hoehe_azimut (eigene Sternzeit, ITRF-unabhaengig) Hoehe/Azimut fuer Sonne, Mond und Planeten
zu den Kieler Zeitpunkten der Referenz und gibt die Abweichungen in Bogensekunden aus.

Aufruf: pruef_itrf.py <pruef_itrf.exe> <metakernel> [<metakernel> ...] [--standort KIELSTW]
"""
import argparse
import datetime as dt
import math
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from himmel import kern, referenz  # noqa: E402

ZEITEN = ["2027-01-01 22:00", "2027-03-28 01:59", "2027-03-28 03:00", "2027-06-21 23:30", "2027-10-31 02:30",
          "2027-12-24 18:00", "2030-07-01 23:00", "2035-01-15 20:00", "2040-12-20 21:00"]
NAMEN = {"SUN": "SONNE", "MOON": "MOND", "MERCURY": "MERKUR", "VENUS": "VENUS", "MARS BARYCENTER": "MARS",
         "JUPITER BARYCENTER": "JUPITER", "SATURN BARYCENTER": "SATURN", "URANUS BARYCENTER": "URANUS",
         "NEPTUNE BARYCENTER": "NEPTUN"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("exe")
    ap.add_argument("mk", nargs="+")
    ap.add_argument("--standort", default="KIELSTW")
    a = ap.parse_args()
    utcs = [kern.utc(z, "Europe/Berlin") for z in ZEITEN]
    iso = [u.strftime("%Y-%m-%dT%H:%M:%S") for u in utcs]
    for mk in a.mk:
        aus = subprocess.run([a.exe, mk, a.standort] + iso, capture_output=True, text=True, check=True).stdout
        zeilen = [z.split(",") for z in aus.splitlines()]
        lat, lon, h, rel = float(zeilen[0][1]), float(zeilen[0][2]), float(zeilen[0][3]), zeilen[0][4]
        ort = kern.Ort(lat, lon, h, "Europe/Berlin", a.standort)
        print(f"{pathlib.Path(mk).name}: EARTH_FIXED = {rel}, Standort {lat:.5f} N {lon:.5f} O {h:.0f} m")
        jahr_max = {}
        for _, t, k, az, alt in zeilen[1:]:
            u = dt.datetime.fromisoformat(t).replace(tzinfo=dt.timezone.utc)
            r = referenz.hoehe_azimut(NAMEN[k], u, ort)
            daz = ((float(az) - r["az"] + 540) % 360 - 180) * math.cos(math.radians(float(alt))) * 3600
            dalt = (float(alt) - r["alt"]) * 3600
            j = t[:4]
            m = jahr_max.setdefault(j, [0, 0, 0])
            m[0] = max(m[0], abs(daz)); m[1] = max(m[1], abs(dalt)); m[2] = max(m[2], math.hypot(daz, dalt))
        for j, (x, y, z) in sorted(jahr_max.items()):
            print(f"  {j}: max |dAz·cos h| {x:6.2f}″  |dHoehe| {y:6.2f}″  Gesamt {z:6.2f}″")


if __name__ == "__main__":
    main()
