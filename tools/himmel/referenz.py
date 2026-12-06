#!/usr/bin/env python3
"""
himmel.referenz - Python-Referenz fuer Hoehe und Azimut, gegen die die JS-Rechnung der Seite geprueft wird

    from himmel import referenz, kern
    referenz.hoehe_azimut("MOND", kern.utc("2027-02-16 21:20", "Europe/Berlin"), kern.ORTE["Kiel"])
    -> {ra, dec (scheinbar, topozentrisch, Datum), az, alt (wahr), alt_ref (mit Refraktion), abstand_km}
    referenz.stern_hoehe_azimut(ra2000, dec2000, utc, ort, pmra=0, pmdec=0)   (Katalogort J2000, Epoche 2000)

CLI: python3 referenz.py <AUSGABE.json> [--katalog sternkatalog.json]
Schreibt Testfaelle (Orte in mehreren Zeitzonen, Zeiten um die Sommerzeitwechsel, alle Koerper, einige helle
Sterne) mit Ortszeit, UTC, JD(UT), scheinbarer Sternzeit, RA/Dec und Az/Alt. Genauigkeit gegen JPL Horizons:
RA/Dec <= 0,35", Az/Alt <= 2" (siehe README). Sterne: Praezession IAU 2006, Nutation (4 Terme), jaehrliche
Aberration (bis 20"); wer im Browser die Aberration weglaesst, darf bis ~20" abweichen.
"""
import argparse
import datetime as dt
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from himmel import ephem, kern  # noqa: E402

KOERPER = ("SONNE", "MOND", "MERKUR", "VENUS", "MARS", "JUPITER", "SATURN", "URANUS", "NEPTUN")
STERNE = {32349: "Sirius", 11767: "Polaris", 91262: "Vega", 27989: "Betelgeuse", 24436: "Rigel",
          65474: "Spica", 80763: "Antares", 113368: "Fomalhaut"}
FAELLE = [   # (Ort, Ortszeit, Zone)
    (kern.ORTE["Kiel"], "2027-01-01 22:00"), (kern.ORTE["Kiel"], "2027-03-28 01:59"),
    (kern.ORTE["Kiel"], "2027-03-28 03:00"), (kern.ORTE["Kiel"], "2027-06-21 23:30"),
    (kern.ORTE["Kiel"], "2027-10-31 02:30"), (kern.ORTE["Kiel"], "2027-12-24 18:00"),
    (kern.ORTE["Wien"], "2027-08-12 23:00"), (kern.ORTE["London"], "2027-08-02 10:00"),
    (kern.ORTE["New York"], "2027-07-01 22:00"),
    (kern.Ort(-33.8688, 151.2093, 50, "Australia/Sydney", "Sydney"), "2027-05-01 21:00"),
    (kern.Ort(64.1466, -21.9426, 30, "Atlantic/Reykjavik", "Reykjavik"), "2027-02-20 23:00"),
]


def hoehe_azimut(koerper, utc, ort):
    z = kern.Zeit([utc])
    ra, dec, d = ephem.scheinbar(koerper, z, ort)
    az, alt = kern.azalt(ra, dec, z, ort, refraktion_an=False)
    return {"ra": float(ra[0]), "dec": float(dec[0]), "az": float(az[0]), "alt": float(alt[0]),
            "alt_ref": float(alt[0] + kern.refraktion(alt[0], ort.druck, ort.temp)), "abstand_km": float(d[0])}


def stern_hoehe_azimut(ra2000, dec2000, utc, ort, pmra=0.0, pmdec=0.0, epoche=2000.0):
    z = kern.Zeit([utc])
    ra, dec = kern.sterne_datum(np.array([ra2000]), np.array([dec2000]), np.array([pmra]), np.array([pmdec]), z,
                                epoche=epoche)
    az, alt = kern.azalt(ra, dec, z, ort, refraktion_an=False)
    return {"ra": float(ra[0]), "dec": float(dec[0]), "az": float(az[0]), "alt": float(alt[0]),
            "alt_ref": float(alt[0] + kern.refraktion(alt[0], ort.druck, ort.temp))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("aus")
    ap.add_argument("--katalog", default=None, help="sternkatalog.json: Sternorte daraus (wie die Seite sie hat)")
    a = ap.parse_args()
    if a.katalog:
        k = json.loads(pathlib.Path(a.katalog).read_text(encoding="utf-8"))
        d, ep = k["sterne"]["d"], k["epoche"]
        sterne = {d[i + 4]: (d[i], d[i + 1]) for i in range(0, len(d), 5) if d[i + 4] in STERNE}
    else:
        from himmel import kataloge
        h = kataloge.sterne(3.0)
        ep = 2000.0
        sterne = {int(x): (float(r), float(de)) for x, r, de in zip(h["hip"], h["ra"], h["dec"]) if int(x) in STERNE}
    faelle = []
    for ort, lokal in FAELLE:
        u = kern.utc(lokal, ort.tz)
        z = kern.Zeit([u])
        f = {"ort": {"name": ort.name, "lat": ort.lat, "lon": ort.lon, "h": ort.h, "tz": ort.tz},
             "ortszeit": lokal, "zone": kern.lokal(u, ort.tz).tzname(), "utc": u.strftime("%Y-%m-%dT%H:%M:%SZ"),
             "ms": int(u.timestamp() * 1000), "jd_ut": round(float(z.jd_utc[0]), 7),
             "gast": round(float(kern.gast(z)[0]), 6), "koerper": {}, "sterne": {}}
        # Zeitbasis der Diagramm-Session (WEB_<SITE>_<J>.json): Minuten seit <J>-01-01 00:00 UTC,
        # theta = 360,9856235 Grad/Tag * t; ra_web = ra + theta - gast  (dann H = theta + lon - ra_web)
        t_min = (u - dt.datetime(u.year, 1, 1, tzinfo=dt.timezone.utc)).total_seconds() / 60.0
        theta = (360.9856235 * t_min / 1440.0) % 360.0
        f.update(t_min=round(t_min, 4), theta=round(theta, 6))
        for n in KOERPER:
            w = {k: round(v, 5) for k, v in hoehe_azimut(n, u, ort).items()}
            w["ra_web"] = round((w["ra"] + theta - f["gast"]) % 360.0, 5)
            f["koerper"][n] = w
        for hp, (r, de) in sterne.items():
            # Katalogorte gelten zur Epoche ep (Eigenbewegung schon eingerechnet): ohne weitere Eigenbewegung
            w = stern_hoehe_azimut(r, de, u, ort, epoche=ep)
            f["sterne"][STERNE[hp]] = {"hip": hp, "ra2000": r, "dec2000": de, **{k: round(v, 5) for k, v in w.items()}}
        faelle.append(f)
    aus = {"beschreibung": "Referenzwerte himmel (Python, SPICE DE442) fuer die JS-Rechnung: ra/dec scheinbar "
                           "topozentrisch zum wahren Aequinoktium des Datums (Grad), az ab Nord ueber Ost, alt ohne "
                           "Refraktion, alt_ref mit Refraktion (Saemundsson, 1010 hPa, 10 Grad C), gast in Grad, "
                           "UT1 = UTC. t_min = Minuten seit Jahresbeginn UTC, theta = 360.9856235 Grad/Tag * t, "
                           "ra_web = ra + theta - gast (Stundenwinkel H = theta + lon - ra_web, wie WEB_*.json). Sterne aus dem Katalog (J2000, Epoche des Katalogs) mit Praezession, Nutation "
                           "und jaehrlicher Aberration.",
           "epoche_katalog": ep, "faelle": faelle}
    pathlib.Path(a.aus).write_text(json.dumps(aus, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"{a.aus}: {len(faelle)} Faelle")
    for f in faelle[:3]:
        m = f["koerper"]["MOND"]
        print(f["ort"]["name"], f["ortszeit"], f["zone"], f["utc"], "Mond az", m["az"], "alt", m["alt"])


if __name__ == "__main__":
    main()
