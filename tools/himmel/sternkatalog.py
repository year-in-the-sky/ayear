#!/usr/bin/env python3
"""
sternkatalog.py <AUSGABE.json> [--vmax 5.0] [--epoche 2034.0] [--grenzen]

Kompakter Sternkatalog fuer die Seite /himmel/ (himmel.js der Diagramm-Session), aus data/himmel:
  sterne   {felder: [ra, dec, v, bv, hip], d: [flach, 5 Werte je Stern]}  ICRS/J2000, Eigenbewegung bis --epoche,
           alle Sterne bis vmax und dazu jeder Stern einer Sternbildfigur; bv null, wo unbekannt
  namen    {hip: [de, en, bayer]}  Eigenname DE/EN (IAU-WGSN, deutsche Schreibweise wo ueblich) und Bayer
  linien   [[hip, hip], ...]       Sternbildfiguren als Strecken
  bilder   [[abk, de, en, [[ra, dec], ...]], ...]  Sternbildnamen mit Beschriftungsorten (J2000)
  deepsky  [[m, typ, ra, dec, mag, maj, min, pa, name, id], ...]  Messier (OpenNGC, CC BY-SA 4.0), J2000, ~8 KB
  grenzen  [[[ra, dec], ...], ...]  nur mit --grenzen (IAU, J2000, + ~150 KB)
  milchstrasse [[ring, ...] je Stufe hell -> ...]  drei Helligkeitsstufen (aussen, mittel, hell), Ring [[ra, dec], ...],
           Gerade-Ungerade-Regel je Stufe (milchstrasse_bauen.py, d3-celestial), ~30 KB
  meteore  [[kuerzel, de, en, von, bis, zhr, [[MM-TT, ra, dec], ...](, jahr)], ...]  grosse Stroeme mit Radiantendrift
           (IMO), dazu vorhergesagte Ausbrueche kleiner Stroeme mit Jahr
Winkel in Grad auf 4 Stellen (0,36"). Die Umrechnung J2000 -> Datum -> Horizont zeigt himmel/referenz.py.
"""
import argparse
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from himmel import kataloge  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("aus")
    ap.add_argument("--vmax", type=float, default=5.0)
    ap.add_argument("--epoche", type=float, default=2034.0)
    ap.add_argument("--grenzen", action="store_true")
    a = ap.parse_args()

    h = kataloge.sterne(20.0)
    linien = [[p, q] for ketten in kataloge.linien().values() for k in ketten for p, q in zip(k, k[1:])]
    in_linien = {x for l in linien for x in l}
    m = (h["v"] <= a.vmax) | np.isin(h["hip"], list(in_linien))
    j = a.epoche - 2000.0
    dec = h["dec"][m] + j * h["pmdec"][m] / 3.6e6
    ra = (h["ra"][m] + j * h["pmra"][m] / 3.6e6 / np.cos(np.radians(h["dec"][m]))) % 360.0
    o = np.argsort(h["v"][m])
    d = []
    for r, de, v, bv, hp in zip(ra[o], dec[o], h["v"][m][o], h["bv"][m][o], h["hip"][m][o]):
        d += [round(float(r), 4), round(float(de), 4), round(float(v), 2),
              None if np.isnan(bv) else round(float(bv), 2), int(hp)]
    hips = set(int(x) for x in h["hip"][m])
    namen = {}
    for hp in sorted(hips):
        n = kataloge.sternnamen().get(str(hp))
        if n and (n[0] or n[1]):
            namen[str(hp)] = [kataloge.eigenname(n[0], "de"), n[0], n[1]]
    fehlt = in_linien - hips
    if fehlt:
        print("Liniensterne ohne Katalogeintrag:", sorted(fehlt))
    linien = [l for l in linien if l[0] in hips and l[1] in hips]
    bilder = [[k, b["de"], b["en"], b["orte"]] for k, b in kataloge.sternbilder().items()]
    aus = {"version": 1, "epoche": a.epoche, "aequinoktium": "J2000 (ICRS)", "vmax": a.vmax,
           "quelle": "Hipparcos (ESA 1997, CDS I/239), Namen IAU WGSN und Kostjuk (CDS IV/27A), Grenzen CDS VI/49; "
                     "Sternbildfiguren und Beschriftungsorte: d3-celestial, (c) 2015 Olaf Frohn, BSD-3-Clause; "
                     "aufbereitet mit ayear build/tools/himmel",
           "sterne": {"felder": ["ra", "dec", "v", "bv", "hip"], "d": d}, "namen": namen, "linien": linien,
           "bilder": bilder}
    # Messier-Objekte (OpenNGC, CC BY-SA 4.0), J2000, Zeilen wie export.py: [m, typ, ra, dec, mag, maj, min, pa, name, id]
    ds = kataloge.dso(nur_messier=True)
    nn = lambda v, n: None if np.isnan(v) else round(float(v), n)      # noqa: E731
    aus["deepsky"] = [[int(ds["m"][i]), str(ds["typ"][i]), round(float(ds["ra"][i]), 4), round(float(ds["dec"][i]), 4),
                       nn(ds["mag"][i], 1), nn(ds["maj"][i], 1), nn(ds["min"][i], 1), nn(ds["pa"][i], 0),
                       str(ds["name"][i]), str(ds["id"][i])] for i in range(len(ds["m"]))]
    aus["quelle"] += "; Deep-Sky OpenNGC (CC BY-SA 4.0)"
    # Milchstrasse (milchstrasse_bauen.py): Stufen 1, 3, 5 von d3-celestial reichen fuer drei Helligkeitsstufen
    ms = kataloge.milchstrasse()
    if ms:
        aus["milchstrasse"] = [ms[i] for i in (0, 2, 4)]
        aus["quelle"] += "; Milchstraße d3-celestial (BSD-3-Clause) nach J. R. Vieira"
    # Meteorstroeme (IMO): [kuerzel, de, en, von, bis, zhr, [[MM-TT, ra, dec], ...]] J2000, Radiantendrift
    aus["meteore"] = [[m["kuerzel"], m["de"], m["en"], m["von"], m["bis"], m["zhr"], [list(p) for p in m["punkte"]]]
                      for m in kataloge.meteore()]
    # Ausbrueche kleiner Stroeme (nur in ihrem Jahr): achtes Feld = Jahr
    aus["meteore"] += [[m["kuerzel"], m["de"], m["en"], m["von"], m["bis"], m["zhr"], [list(p) for p in m["punkte"]],
                        m["jahr"]] for m in kataloge.ausbrueche()]
    aus["quelle"] += "; Meteorströme IMO Meteor Shower Calendar"
    if a.grenzen:
        aus["grenzen"] = [[[round(p[0], 3), round(p[1], 3)] for p in z]
                          for zz in kataloge.grenzen().values() for z in zz]
    pathlib.Path(a.aus).write_text(json.dumps(aus, ensure_ascii=False, separators=(",", ":")), encoding="utf-8",
                                   newline="\n")
    print(f"{a.aus}: {len(d) // 5} Sterne (bis {a.vmax} mag + Liniensterne), {len(namen)} Namen, "
          f"{len(linien)} Linien, {len(bilder)} Sternbilder, {pathlib.Path(a.aus).stat().st_size / 1e3:.0f} KB")


if __name__ == "__main__":
    main()
