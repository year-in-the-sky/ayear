"""
himmel.kataloge - die von kataloge_bauen.py aufbereiteten Dateien laden

Ordner: Umgebung HIMMEL_DATEN, sonst $AYEAR/data/himmel (AYEAR Standard ~/rechner/ayear).

    sterne(vmax=6.5)                     Hipparcos bis vmax: dict mit hip, ra, dec, pmra, pmdec, v, bv (Epoche J2000)
    sterne_feld(ra, dec, radius, vmax)   Hipparcos + Tycho-2 in einem Kreis (Grad); id als Text
    name(hip, sprache)                   bester Name: Eigenname, Bayer, Flamsteed ("" ohne)
    sternbilder(), linien(), grenzen()   wie in kataloge_bauen.py beschrieben
    sternbild_name(abk, sprache)
"""
import functools
import json
import math
import os
import pathlib

import numpy as np

from . import kern


def ordner():
    if os.environ.get("HIMMEL_DATEN"):
        return pathlib.Path(os.environ["HIMMEL_DATEN"])
    return pathlib.Path(os.environ.get("AYEAR", pathlib.Path.home() / "rechner" / "ayear")) / "data" / "himmel"


@functools.lru_cache(None)
def _npz(name):
    with np.load(ordner() / name) as f:
        return {k: f[k] for k in f.files}


@functools.lru_cache(None)
def _json(name):
    return json.loads((ordner() / name).read_text(encoding="utf-8"))


def sterne(vmax=6.5):
    h = _npz("sterne_hip.npz")
    m = h["v"] <= vmax
    return {k: v[m] for k, v in h.items()}


def sterne_feld(ra, dec, radius, vmax=11.0):
    """alle Sterne bis vmax im Umkreis radius (Grad) um ra/dec (J2000): dict mit ra, dec, pmra, pmdec, v, bv, id, hip"""
    h = sterne(min(vmax, 20.0))
    dh = kern.winkelabstand(ra, dec, h["ra"], h["dec"]) <= radius
    teile = [{"ra": h["ra"][dh], "dec": h["dec"][dh], "pmra": h["pmra"][dh], "pmdec": h["pmdec"][dh],
              "v": h["v"][dh], "bv": h["bv"][dh], "hip": h["hip"][dh],
              "id": np.array([f"HIP {x}" for x in h["hip"][dh]], dtype=object)}]
    if vmax > 9.0:
        t = _npz("sterne_tyc2.npz")
        lo, hi = np.searchsorted(t["dec"], [dec - radius, dec + radius])
        s = slice(lo, hi)
        m = (t["v"][s] <= vmax) & (kern.winkelabstand(ra, dec, t["ra"][s], t["dec"][s]) <= radius)
        idx = np.arange(lo, hi)[m]
        teile.append({"ra": t["ra"][idx], "dec": t["dec"][idx], "pmra": t["pmra"][idx], "pmdec": t["pmdec"][idx],
                      "v": t["v"][idx], "bv": t["bv"][idx], "hip": np.zeros(idx.size, np.int32),
                      "id": np.array([f"TYC {a}-{b}-{c}" for a, b, c in
                                      zip(t["tyc1"][idx], t["tyc2"][idx], t["tyc3"][idx])], dtype=object)})
    return {k: np.concatenate([x[k] for x in teile]) for k in teile[0]}


def sternnamen():
    return _json("sternnamen.json")


# deutsche Schreibweise der Eigennamen, wo sie vom IAU-Namen abweicht (sonst gilt der IAU-Name in beiden Sprachen)
EIGEN_DE = {"Vega": "Wega", "Betelgeuse": "Beteigeuze", "Altair": "Atair", "Arcturus": "Arktur",
            "Procyon": "Prokyon", "Capella": "Kapella", "Spica": "Spika", "Castor": "Kastor",
            "Polaris": "Polarstern", "Alcor": "Alkor"}


def eigenname(n, sprache="de"):
    return EIGEN_DE.get(n, n) if sprache == "de" else n


def name(hip, sprache="de", kurz=False):
    """Eigenname (in der Sprache), sonst Bayer, sonst Flamsteed; kurz: nur Eigenname oder Bayer-Buchstabe"""
    e = sternnamen().get(str(int(hip)))
    if not e:
        return ""
    ei = eigenname(e[0], sprache) if e[0] else ""
    if kurz:
        return ei or (e[1].split()[0] if e[1] else "")
    return ei or e[1] or e[2]


def sternbilder():
    return _json("sternbilder.json")


def sternbild_name(abk, sprache="de"):
    b = sternbilder().get(abk.upper())
    return (b["en"] if sprache == "en" else b["de"]) if b else abk


def linien():
    return _json("linien.json")


def grenzen():
    return _json("grenzen.json")


# ------------------------------------------------------------------ Milchstrasse und Meteorstroeme

def milchstrasse():
    """Umrisse in 5 Helligkeitsstufen (milchstrasse_bauen.py, d3-celestial/Vieira): [[ring, ...] je Stufe],
    ring = [[ra, dec], ...] J2000; innerhalb einer Stufe Gerade-Ungerade-Regel. [] ohne Datei."""
    try:
        return _json("milchstrasse.json")["stufen"]
    except FileNotFoundError:
        return []


EREIGNISSE = pathlib.Path(__file__).resolve().parent.parent / "ereignisse"


def _csv(name):
    import csv
    with open(EREIGNISSE / name, encoding="utf-8") as f:
        return list(csv.DictReader(z for z in f if not z.startswith("#")))


@functools.lru_cache(None)
def meteore(jahr=2027):
    """grosse Meteorstroeme (IMO, ereignisse/meteore_imo.csv, Zeile des naechstliegenden Jahres) mit Radiantendrift
    (meteore_radianten.csv): [{kuerzel, de, en, von, bis, zhr, punkte: [(MM-TT, ra, dec), ...]}], J2000"""
    beste = {}
    for s in _csv("meteore_imo.csv"):
        k, d = s["kuerzel"], (abs(int(s["jahr"]) - jahr), -int(s["jahr"]))
        if k not in beste or d < beste[k][0]:
            beste[k] = (d, s)
    pk = {}
    for r in _csv("meteore_radianten.csv"):
        pk.setdefault(r["kuerzel"], []).append((r["datum"], float(r["ra"]), float(r["dec"])))
    aus = []
    for _, s in sorted(beste.values(), key=lambda x: x[1]["aktiv_von"]):
        k = s["kuerzel"]
        aus.append({"kuerzel": k, "de": s["name_de"], "en": s["name_en"], "von": s["aktiv_von"], "bis": s["aktiv_bis"],
                    "zhr": float(s["zhr"]), "punkte": pk.get(k) or [("", float(s["ra"]), float(s["dec"]))]})
    return aus


def _datum_aus_laenge(L, jahr):
    """Datum (UT), an dem die Sonne die Laenge L (Grad, J2000) erreicht; Naeherung der mittleren Sonne mit
    Mittelpunktsgleichung, auf etwa eine Stunde genau (reicht fuer die Aktivitaetstage eines Ausbruchs)"""
    import datetime as dt
    t = dt.datetime(jahr, 1, 1, tzinfo=dt.timezone.utc)
    for _ in range(3):
        d = (t - dt.datetime(2000, 1, 1, 12, tzinfo=dt.timezone.utc)).total_seconds() / 86400
        g = math.radians(357.528 + 0.9856003 * d)
        lam = (280.460 + 0.9856474 * d + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g)) % 360
        t += dt.timedelta(days=((L - lam + 180) % 360 - 180) / 0.9856)
    return t


def ausbrueche():
    """moegliche Ausbrueche kleiner Stroeme, die nicht in meteore() stehen (ereignisse/meteore_ausbrueche.csv):
    [{kuerzel, de, en, jahr, von, bis, zhr, punkte}] mit einem Tag Spielraum um die Vorhersage"""
    import datetime as dt
    gross = {m["kuerzel"] for m in meteore()}
    aus = {}
    for s in _csv("meteore_ausbrueche.csv"):
        if s["kuerzel"] in gross:
            continue
        j = int(s["jahr"])
        t = (dt.datetime.fromisoformat(s["utc"].replace("Z", "+00:00")) if s["utc"]
             else _datum_aus_laenge(float(s["laenge"]), j))
        a, b = t - dt.timedelta(days=1), t + dt.timedelta(days=1)
        k = (s["kuerzel"], j)
        if k in aus:
            continue
        aus[k] = {"kuerzel": s["kuerzel"], "de": s["name_de"], "en": s["name_en"], "jahr": j,
                  "von": f"{a.month:02d}-{a.day:02d}", "bis": f"{b.month:02d}-{b.day:02d}",
                  "zhr": float(s["zhr"]) if s["zhr"] else 0.0, "punkte": [("", float(s["ra"]), float(s["dec"]))]}
    return list(aus.values())


def _tag(mmtt, bezug):
    """MM-TT -> Tag (1 ... 365, Jan 0 = 0) im Gemeinjahr; vor dem Bezugstag (Aktivitaetsbeginn) +365"""
    import datetime as dt
    m, t = int(mmtt[:2]), int(mmtt[3:])
    n = 0 if (m, t) == (1, 0) else (dt.date(2027, m, t) - dt.date(2026, 12, 31)).days
    return n + 365 if bezug is not None and n < bezug - 1e-9 else n


def radiant(strom, datum):
    """scheinbarer Radiant (ra, dec J2000) eines Stroms von meteore() am Datum (datetime/date, UT) oder None, wenn
    der Strom dann nicht aktiv ist. Zwischen den IMO-Stellen linear, an den Enden mit der Drift fortgesetzt."""
    v = _tag(strom["von"], None)
    b = _tag(strom["bis"], v)
    d = _tag(f"{datum.month:02d}-{datum.day:02d}", v) + (getattr(datum, "hour", 0) + getattr(datum, "minute", 0) / 60) / 24
    if d > b + 1:
        return None
    p = [(_tag(m, v - 15) if m else (v + b) / 2, ra, de) for m, ra, de in strom["punkte"]]
    p.sort()
    if len(p) == 1:
        return p[0][1], p[0][2]
    i = 0
    while i < len(p) - 2 and d > p[i + 1][0]:
        i += 1
    (t0, r0, d0), (t1, r1, d1) = p[i], p[i + 1]
    dr = ((r1 - r0 + 540) % 360) - 180
    f = (d - t0) / (t1 - t0)
    return (r0 + f * dr) % 360, d0 + f * (d1 - d0)


# ------------------------------------------------------------------ Deep-Sky (OpenNGC, CC BY-SA 4.0; dso_bauen.py)

DSO_TYP = {"de": {"G": "Galaxie", "OC": "offener Sternhaufen", "GC": "Kugelsternhaufen", "NB": "Nebel",
                  "CN": "Sternhaufen mit Nebel", "PN": "planetarischer Nebel", "AS": "Sterngruppe"},
           "en": {"G": "galaxy", "OC": "open cluster", "GC": "globular cluster", "NB": "nebula",
                  "CN": "cluster with nebula", "PN": "planetary nebula", "AS": "asterism"}}


@functools.lru_cache(None)
def _dso_alle():
    j = _json("dso.json")
    f = {k: i for i, k in enumerate(j["felder"])}
    d = j["d"]
    nan = lambda v: np.nan if v is None else v          # noqa: E731
    aus = {k: np.array([e[f[k]] for e in d], dtype=object) for k in ("id", "typ", "art", "name")}
    for k in ("ra", "dec", "v", "b", "maj", "min", "pa"):
        aus[k] = np.array([nan(e[f[k]]) for e in d], float)
    aus["m"] = np.array([e[f["m"]] or 0 for e in d], int)
    h = np.where(np.isnan(aus["v"]), aus["b"], aus["v"])
    aus["mag"] = h                                       # V, sonst B (NaN ohne Angabe)
    return aus


def dso(vmax=None, nur_messier=False, dubletten=False):
    """Deep-Sky-Objekte (J2000): dict mit id, typ (G, OC, GC, NB, CN, PN, AS), art (OpenNGC-Typ), ra, dec, v, b,
    mag (V, sonst B), maj, min (Bogenminuten), pa (Grad), m (Messier-Nr., 0 ohne), name; fehlende Werte NaN.
    vmax begrenzt nur die NGC/IC-Objekte, Messier-Objekte sind immer dabei; nur_messier: nur M 1 bis M 110.
    M 102 ist nach OpenNGC eine Dublette von M 101 (art 'Dup') und fehlt ausser mit dubletten=True."""
    a = _dso_alle()
    m = np.ones(len(a["ra"]), bool)
    if not dubletten:
        m &= a["art"] != "Dup"
    if nur_messier:
        m &= a["m"] > 0
    if vmax is not None:
        m &= (a["m"] > 0) | (np.nan_to_num(a["mag"], nan=99.0) <= vmax)
    return {k: v[m] for k, v in a.items()}


def dso_bezeichnung(m, ident):
    """Beschriftung: 'M 42' fuer Messier-Objekte, sonst die Katalognummer ('NGC 891')"""
    return f"M {int(m)}" if m else str(ident)
