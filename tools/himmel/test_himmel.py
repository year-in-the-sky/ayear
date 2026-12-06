#!/usr/bin/env python3
"""test_himmel.py [ISO-Zeit lokal] - Kurztest von Kern und SPICE: Orte fuer Kiel ausgeben (Vergleich mit Horizons)"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from himmel import ephem, kataloge, kern  # noqa: E402

t = sys.argv[1] if len(sys.argv) > 1 else "2027-03-01 21:00"
ort = kern.ORTE["Kiel"]
u = kern.utc(t, ort.tz)
z = kern.Zeit([u])
print(f"{t} {ort.tz} = {u:%Y-%m-%d %H:%M} UTC, GAST {kern.gast(z)[0] / 15:.6f} h")
for k in ("SONNE", "MOND", "MERKUR", "VENUS", "MARS", "JUPITER", "SATURN"):
    ra, dec, d = ephem.scheinbar(k, z, ort)
    az, alt = kern.azalt(ra, dec, z, ort, refraktion_an=False)
    m = ephem.helligkeit(k, z)[0]
    print(f"{k:8s} RA {ra[0]:10.5f} Dec {dec[0]:+9.5f}  Az {az[0]:8.4f} Alt {alt[0]:+8.4f}  "
          f"d {d[0]:.6e} km  {m:+.2f} mag")
h = kataloge.sterne(2.0)
i = list(h["hip"]).index(27989)
ra, dec = kern.sterne_datum(h["ra"][i:i + 1], h["dec"][i:i + 1], h["pmra"][i:i + 1], h["pmdec"][i:i + 1], z)
az, alt = kern.azalt(ra, dec, z, ort, refraktion_an=False)
print(f"Beteigeuze RA {ra[0]:10.5f} Dec {dec[0]:+9.5f}  Az {az[0]:8.4f} Alt {alt[0]:+8.4f}  "
      f"({kataloge.name(27989)}, {len(h['hip'])} Sterne bis 2 mag)")
f = kataloge.sterne_feld(83.8, -5.4, 2.0, 11.0)
print(f"Feld um M42, r = 2 Grad, bis 11 mag: {len(f['ra'])} Sterne, davon Tycho {sum(1 for x in f['id'] if x.startswith('TYC'))}")
print("Sternbilder", len(kataloge.sternbilder()), kataloge.sternbild_name("UMA"), kataloge.sternbild_name("UMA", "en"))
