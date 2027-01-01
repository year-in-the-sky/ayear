"""Abstaende der Missionen zu einem Zeitpunkt (fuer den statischen Text der Seite /sonnensystem/), gleiche Rechnung
wie src/bahnen.js im Browser: Planeten nach Standish, Missionen linear zwischen den Horizons-Stuetzpunkten."""
from __future__ import annotations

import datetime as dt
import math

J2000 = 2451545.0
AU_KM = 149597870.7
PLANET = {399: "3", 499: "499", 599: "599", 199: "199"}


def _kepler(M, e):
    E = M if e < 0.8 else math.pi
    for _ in range(50):
        dE = (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
        E -= dE
        if abs(dE) < 1e-12:
            break
    return E


def planet(pl: dict, d: float) -> tuple:
    T = d / 36525
    a, e, i, L, varpi, om = (v + r * T for v, r in zip(pl["el"], pl["rate"]))
    r = math.radians
    w, M = r(varpi - om), r((L - varpi + 180) % 360 - 180)
    i, om = r(i), r(om)
    E = _kepler(M, e)
    xp, yp = a * (math.cos(E) - e), a * math.sqrt(1 - e * e) * math.sin(E)
    cO, sO, ci, si, cw, sw = math.cos(om), math.sin(om), math.cos(i), math.sin(i), math.cos(w), math.sin(w)
    return ((cO * cw - sO * sw * ci) * xp + (-cO * sw - sO * cw * ci) * yp,
            (sO * cw + cO * sw * ci) * xp + (-sO * sw + cO * cw * ci) * yp,
            (sw * si) * xp + (cw * si) * yp)


def _interp(a: dict, d: float) -> tuple:
    t = a["t"]
    lo, hi = 0, len(t) - 1
    while hi - lo > 1:
        mi = (lo + hi) // 2
        if t[mi] <= d:
            lo = mi
        else:
            hi = mi
    f = 0 if t[hi] == t[lo] else (d - t[lo]) / (t[hi] - t[lo])
    p = a["p"]
    return tuple(p[3 * lo + k] + f * (p[3 * hi + k] - p[3 * lo + k]) for k in range(3))


def abstaende(missionen: dict, koerper: dict, wann: dt.datetime) -> dict:
    """{id: (abstand_erde_au, abstand_sonne_au)} oder None, wenn keine Bahndaten fuer den Zeitpunkt"""
    d = wann.timestamp() / 86400 + 2440587.5 - J2000
    pl = {p["id"]: p for p in koerper["planeten"]}
    erde = planet(pl["3"], d)
    out = {}
    for m in missionen["missionen"]:
        a = next((x for x in m["abschnitte"] if x["t"][0] <= d <= x["t"][-1]), None)
        if not a:
            out[m["id"]] = None
            continue
        rel = _interp(a, d)
        z = (0.0, 0.0, 0.0) if a["zentrum"] == 10 else planet(pl[PLANET[a["zentrum"]]], d)
        p = tuple(z[k] + rel[k] for k in range(3))
        out[m["id"]] = (math.dist(p, erde), math.hypot(*p))
    return out


def text(au: float, lang: str, ueb=None) -> str:
    """ueb: uebersetzt die englischen Muster (weitere Sprachen; Platzhalter wie in app.js abstText)"""
    km = au * AU_KM
    if ueb:
        k = lambda x, n: f"{x:.{n}f}".replace(".", "," if lang in ("es", "fr", "pt", "ru") else ".")
        m, w = (("{n} million km", {"n": k(km / 1e6, 2), "lakh": k(km / 1e5, 1), "wan": k(km / 1e4, 0)}) if au < 0.1 else
                ("{a} au ({n} billion km)", {"a": k(au, 2), "n": k(km / 1e9, 2), "yi": k(km / 1e8, 1), "mio": k(km / 1e6, 0)}))
        s = ueb(m)
        for a, b in w.items():
            s = s.replace("{" + a + "}", b)
        return s
    z = lambda x, n: (f"{x:,.{n}f}".replace(",", "X").replace(".", ",").replace("X", ".") if lang == "de" else f"{x:,.{n}f}")
    if km < 1e6:
        return f"{z(km, 0)} km"
    if au < 0.1:
        return f"{z(km / 1e6, 2)} Mio. km" if lang == "de" else f"{z(km / 1e6, 2)} million km"
    return (f"{z(au, 2)} AE ({z(km / 1e9, 2)} Mrd. km)" if lang == "de"
            else f"{z(au, 2)} au ({z(km / 1e9, 2)} billion km)")
