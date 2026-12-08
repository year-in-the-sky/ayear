#!/usr/bin/env python3
"""Prueft site/sonne_ephem.js (P, B0, L0, Carrington-Rotation, Hoehe, Azimut, parallaktischer Winkel) gegen
SunPy/Astropy. Braucht node sowie sunpy und astropy (z. B. in einer venv):

    python vergleich_sunpy.py            # 200 Zeitpunkte 2026-2040, Kiel

Grenzen: P, B0 < 0,01°, L0 < 0,1° (Meeus gegen SunPy: systematisch +0,05°, im 1024er-Bild 0,4 px), Hoehe/Azimut/q < 0,05° (ohne Refraktion).
"""
import json
import pathlib
import subprocess
import sys

import numpy as np
import astropy.units as u
from astropy.coordinates import EarthLocation, AltAz, get_sun
from astropy.time import Time
from sunpy.coordinates import sun

HIER = pathlib.Path(__file__).resolve().parent
JS = HIER.parent.parent / "site" / "sonne_ephem.js"
LAT, LON = 54.3333, 10.1803

rng = np.random.default_rng(7)
jds = Time("2026-01-01").jd + np.sort(rng.uniform(0, 15 * 365.25, 200))
zeiten = Time(jds, format="jd", scale="utc")
ms = [(t.unix * 1000) for t in zeiten]

node = ("const S=require(process.argv[1]);const ms=JSON.parse(process.argv[2]);"
        "console.log(JSON.stringify(ms.map(m=>{const d=new Date(m),e=S.ephem(d),o=S.ort(d,%r,%r,e);"
        "return [e.P,e.B0,e.L0,e.CR,o.hoehe,o.az,o.q];})))" % (LAT, LON))
js = np.array(json.loads(subprocess.check_output(["node", "-e", node, str(JS), json.dumps(ms)], text=True)))

P = sun.P(zeiten).to_value(u.deg)
B0 = sun.B0(zeiten).to_value(u.deg)
L0 = sun.L0(zeiten).to_value(u.deg)
CR = np.floor(sun.carrington_rotation_number(zeiten)).astype(int)
ort = EarthLocation(lat=LAT * u.deg, lon=LON * u.deg, height=20 * u.m)
s = get_sun(zeiten)
aa = s.transform_to(AltAz(obstime=zeiten, location=ort))      # ohne Druck: keine Refraktion
# parallaktischer Winkel aus Stundenwinkel (astropy-Deklination, scheinbare Rektaszension)
lst = zeiten.sidereal_time("apparent", longitude=LON * u.deg).to_value(u.deg)
from astropy.coordinates import GCRS
app = s.transform_to("tete") if hasattr(s, "transform_to") else s
H = np.radians(lst - app.ra.to_value(u.deg))
d = np.radians(app.dec.to_value(u.deg))
f = np.radians(LAT)
q = np.degrees(np.arctan2(np.sin(H), np.tan(f) * np.cos(d) - np.sin(d) * np.cos(H)))


def winkel(a, b):
    return np.abs((a - b + 180) % 360 - 180)


erg = {
    "P": winkel(js[:, 0], P).max(), "B0": winkel(js[:, 1], B0).max(), "L0": winkel(js[:, 2], L0).max(),
    "CR falsch": int((js[:, 3].astype(int) != CR).sum()),
    "Hoehe": winkel(js[:, 4], aa.alt.to_value(u.deg)).max(), "Azimut (Hoehe > 5°)":
        winkel(js[:, 5], aa.az.to_value(u.deg))[aa.alt.to_value(u.deg) > 5].max(),
    "q": winkel(js[:, 6], q).max(),
}
for k, v in erg.items():
    print(f"{k:22s} {v:.4f}" if isinstance(v, float) else f"{k:22s} {v}")
d = ((js[:, 2] - L0 + 180) % 360 - 180); print("L0 JS-SunPy Mittel %.4f Streuung %.4f" % (d.mean(), d.std()))
print("Beispiel", zeiten[0].iso, "JS", np.round(js[0, :3], 3), "SunPy", round(P[0], 3), round(B0[0], 3), round(L0[0], 3))
ok = (erg["P"] < 0.01 and erg["B0"] < 0.01 and erg["L0"] < 0.1 and erg["CR falsch"] == 0
      and erg["Hoehe"] < 0.05 and erg["Azimut (Hoehe > 5°)"] < 0.05 and erg["q"] < 0.05)
print("OK" if ok else "ABWEICHUNG")
sys.exit(0 if ok else 1)
