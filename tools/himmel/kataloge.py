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
