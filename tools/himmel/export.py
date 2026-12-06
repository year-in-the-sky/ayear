#!/usr/bin/env python3
"""
himmel.export - Daten fuer die interaktive Ansicht (web/himmel.js) als JSON

    python3 export.py <AUSGABE.json> --jahr 2027 [--vmax 6.5] [--kleinplanet 20000001:Ceres:a000001.bsp:3.34:0.12]
                      [--komet "Name:q:e:i:knoten:peri:tp_jd:H:n"] [--feld 10.5] [--ohne-grenzen]

Inhalt (alle Winkel in Grad, Aequinoktium des Datums zur Jahresmitte; Zeiten als JD UTC):
  sterne      [[ra, dec, V, B-V, hip], ...] bis vmax (Eigenbewegung bis Jahresmitte, Praezession, Nutation)
  namen       {hip: [eigenname, bayer]} fuer die enthaltenen Sterne
  linien      [[hip, hip], ...] Sternbildfiguren
  bilder      [[abk, de, en, [[ra, dec], ...]], ...] Beschriftungsorte
  grenzen     [[[ra, dec], ...], ...] Sternbildgrenzen
  koerper     {NAME: {de, en, art, t0, dt, ra[], dec[], d[] (km), mag[] (je Tag), r (km)}}
              Sonne/Planeten taeglich, Mond stuendlich; scheinbar, geozentrisch (JS rechnet topozentrisch)
  objekte     wie koerper (Kleinplaneten, Kometen), taeglich, mit feld: [[ra, dec, V, id], ...] Sterne bis --feld
              entlang der Bahn (fuer die Aufsuchkarte im Browser)
  orte        Auswahlliste [[name, lat, lon, h, tz], ...]
  deepsky     Messier-Objekte [[m, typ, ra, dec, mag, maj, min, pa, name, id], ...] (OpenNGC, CC BY-SA 4.0;
              typ G/OC/GC/NB/CN/PN/AS wie kataloge.dso, Groessen in Bogenminuten, fehlende Werte null)
"""
import argparse
import datetime as dt
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from himmel import ephem, kataloge, kern  # noqa: E402

NAMEN = {"SONNE": ("Sonne", "Sun"), "MOND": ("Mond", "Moon"), "MERKUR": ("Merkur", "Mercury"),
         "VENUS": ("Venus", "Venus"), "MARS": ("Mars", "Mars"), "JUPITER": ("Jupiter", "Jupiter"),
         "SATURN": ("Saturn", "Saturn"), "URANUS": ("Uranus", "Uranus"), "NEPTUN": ("Neptun", "Neptune")}


def _r(a, n):
    return [round(float(x), n) for x in np.ravel(a)]


def zeitachse(jahr, schritt_tage):
    t0 = dt.datetime(jahr - 1, 12, 31, tzinfo=dt.timezone.utc)
    n = int(round((367 + 2) / schritt_tage)) + 1
    return t0, [t0 + dt.timedelta(days=i * schritt_tage) for i in range(n)]


def bahn_eintrag(ziel, jahr, schritt, de, en, art, mag_fn=None, r_km=0.0):
    t0, tt = zeitachse(jahr, schritt)
    z = kern.Zeit(tt)
    ra, dec, d = ephem.scheinbar(ziel, z)
    e = {"de": de, "en": en, "art": art, "t0": round(kern.jd(t0), 5), "dt": schritt, "ra": _r(ra, 4),
         "dec": _r(dec, 4), "d": _r(d, 0), "r": r_km}
    if mag_fn is not None:
        _, tage = zeitachse(jahr, 1.0)
        e["mag"] = _r(mag_fn(kern.Zeit(tage)), 2)
    return e


def feldsterne(ra, dec, vmax, mitte_T):
    """Sterne bis vmax in Kreisen entlang der Bahn (alle 5 Tage, Radius 6 Grad), Aequinoktium des Datums"""
    gesehen, aus = set(), []
    for a, b in zip(ra[::5], dec[::5]):
        f = kataloge.sterne_feld(a, b, 6.0, vmax)
        neu = [i for i, s in enumerate(f["id"]) if s not in gesehen]
        if not neu:
            continue
        gesehen.update(f["id"][neu])
        r2, d2 = kern.sterne_datum(f["ra"][neu], f["dec"][neu], f["pmra"][neu], f["pmdec"][neu],
                                   kern.Zeit(kern.jd(mitte_T)), aberration=False)
        aus += [[round(float(x), 4), round(float(y), 4), round(float(v), 1), s]
                for x, y, v, s in zip(r2, d2, f["v"][neu], f["id"][neu])]
    return aus


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("aus")
    ap.add_argument("--jahr", type=int, required=True)
    ap.add_argument("--vmax", type=float, default=6.5)
    ap.add_argument("--feld", type=float, default=10.5)
    ap.add_argument("--kleinplanet", action="append", default=[], help="spkid:Name:datei.bsp:H:G")
    ap.add_argument("--komet", action="append", default=[], help="Name:q:e:i:knoten:peri:tp_jd:H:n")
    ap.add_argument("--ohne-grenzen", action="store_true")
    a = ap.parse_args()

    mitte = dt.datetime(a.jahr, 7, 2, tzinfo=dt.timezone.utc)
    zm = kern.Zeit([mitte])
    h = kataloge.sterne(a.vmax)
    ra, dec = kern.sterne_datum(h["ra"], h["dec"], h["pmra"], h["pmdec"], zm, aberration=False)
    sterne = [[round(float(r), 4), round(float(d), 4), round(float(v), 2),
               None if np.isnan(bv) else round(float(bv), 2), int(hp)]
              for r, d, v, bv, hp in zip(ra, dec, h["v"], h["bv"], h["hip"])]
    alle = kataloge.sterne(20.0)
    ra_a, dec_a = kern.sterne_datum(alle["ra"], alle["dec"], alle["pmra"], alle["pmdec"], zm, aberration=False)
    hipset = set(int(x) for x in h["hip"])
    namen = {}
    for hp in hipset:
        n = kataloge.sternnamen().get(str(hp))
        if n and (n[0] or n[1]):
            namen[str(hp)] = [n[0], n[1]]
    # Linien: Sterne der Figuren, die schwaecher als vmax sind, zusaetzlich aufnehmen
    linien, extra = [], set()
    for k, ketten in kataloge.linien().items():
        for kette in ketten:
            for p, q in zip(kette, kette[1:]):
                linien.append([p, q])
                extra.update(x for x in (p, q) if x not in hipset)
    idx = {int(x): i for i, x in enumerate(alle["hip"])}
    for hp in sorted(extra):
        if hp in idx:
            i = idx[hp]
            sterne.append([round(float(ra_a[i]), 4), round(float(dec_a[i]), 4), round(float(alle["v"][i]), 2),
                           None if np.isnan(alle["bv"][i]) else round(float(alle["bv"][i]), 2), hp])
    M = kern.matrix_datum(float(zm.T[0]))

    def datum(pkte):
        p = np.asarray(pkte, float)
        r, d = kern.kugel(kern.vektor(p[:, 0], p[:, 1]) @ M.T)
        return [[round(float(x), 3), round(float(y), 3)] for x, y in zip(r, d)]

    bilder = [[k, b["de"], b["en"], datum(b["orte"]) if b["orte"] else []]
              for k, b in kataloge.sternbilder().items()]
    grenzen = [] if a.ohne_grenzen else [datum(z) for zz in kataloge.grenzen().values() for z in zz]
    # Messier-Objekte (OpenNGC, CC BY-SA 4.0) ohne die Dublette M 102
    ds = kataloge.dso(nur_messier=True)
    ds_ort = datum(np.column_stack([ds["ra"], ds["dec"]]))
    nn = lambda v, n: None if np.isnan(v) else round(float(v), n)      # noqa: E731
    deepsky = [[int(ds["m"][i]), str(ds["typ"][i]), ds_ort[i][0], ds_ort[i][1], nn(ds["mag"][i], 1),
                nn(ds["maj"][i], 1), nn(ds["min"][i], 1), nn(ds["pa"][i], 0), str(ds["name"][i]), str(ds["id"][i])]
               for i in range(len(ds["m"]))]

    koerper = {}
    for n, (de, en) in NAMEN.items():
        koerper[n] = bahn_eintrag(n, a.jahr, 1 / 24 if n == "MOND" else 1.0, de, en,
                                  "mond" if n == "MOND" else "sonne" if n == "SONNE" else "planet",
                                  None if n == "MOND" else (lambda z, n=n: ephem.helligkeit(n, z)),
                                  ephem.RADIUS_KM[n])
        print(n, len(koerper[n]["ra"]))
    objekte = {}
    for s in a.kleinplanet:
        spk, name, datei, H, G = s.split(":")
        if datei:
            ephem.lade(datei if pathlib.Path(datei).is_absolute() else
                       pathlib.Path(ephem._AYEAR) / "data" / "asteroids" / datei)
        H, G = float(H), float(G)

        def mag(z, spk=int(spk), H=H, G=G):
            i, r, d = ephem.phasenwinkel(spk, z)
            al = np.radians(i)
            phi = (1 - G) * np.exp(-3.33 * np.tan(al / 2) ** 0.63) + G * np.exp(-1.87 * np.tan(al / 2) ** 1.22)
            return H + 5 * np.log10(r * d) - 2.5 * np.log10(phi)
        e = bahn_eintrag(int(spk), a.jahr, 1.0, name, name, "kleinplanet", mag)
        e["feld"] = feldsterne(e["ra"], e["dec"], a.feld, mitte) if a.feld > 0 else []
        objekte[name] = e
        print(name, len(e["ra"]), "Feldsterne", len(e["feld"]))
    for s in a.komet:
        name, *w = s.split(":")
        b = ephem.Bahn(*map(float, w[:6]), name=name, H=float(w[6]), n=float(w[7]))
        e = bahn_eintrag(b, a.jahr, 1.0, name, name, "komet", lambda z, b=b: ephem.helligkeit(b, z))
        e["feld"] = feldsterne(e["ra"], e["dec"], a.feld, mitte) if a.feld > 0 else []
        objekte[name] = e
    orte = [[o.name, o.lat, o.lon, o.h, o.tz] for o in kern.ORTE.values()]
    d = {"version": 1, "jahr": a.jahr, "aequinoktium_jd": round(kern.jd(mitte), 3), "vmax": a.vmax,
         "sterne": sterne, "namen": namen, "linien": linien, "bilder": bilder, "grenzen": grenzen,
         "koerper": koerper, "objekte": objekte, "orte": orte, "deepsky": deepsky,
         "quelle": "Hipparcos, Tycho-2, IAU; NAIF SPICE DE442; JPL Horizons; Deep-Sky OpenNGC (CC BY-SA 4.0)"}
    js = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
    if a.aus.endswith(".js"):                  # fuer file:// ohne Server: <script src="daten_2027.js">
        js = f"window.HIMMEL_DATEN = {js};\n"
    pathlib.Path(a.aus).write_text(js, encoding="utf-8", newline="\n")
    print(f"{a.aus}: {len(sterne)} Sterne, {len(linien)} Linien, {len(koerper)} Koerper, {len(objekte)} Objekte, "
          f"{pathlib.Path(a.aus).stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
