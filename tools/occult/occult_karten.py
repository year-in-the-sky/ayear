#!/usr/bin/env python3
"""
occult_karten.py <OCCULT_<SITE>_<JAHR>.csv> <AUSGABE.kml> [--km 300] [--lang de|en]

Bedeckungszonen der Sternbedeckungen durch Planeten aus den pk-Zeilen von occult.c
(Gitter: Welt 2 Grad, Umgebung des Standorts 0,2 Grad (FEIN); je Punkt Mitte der Bedeckung, Hoehe von Planet und Sonne).
Als Modul: seiten_karten(pdf, ...) fuer plot_occult.py (je Ereignis eine Seite wie bei den Kleinplaneten:
Karte des Umkreises, Weltkarte, Bewertung). Als Skript: KML aller Ereignisse, deren Zone den Umkreis beruehrt.
Beobachtbar heisst wie in plot_occult.sicht(): Planet mindestens 5 Grad hoch, Sonne tief genug fuer die Helligkeit des Sterns.
"""
import argparse
import csv
import json
import math
import os
import pathlib
import sys
import textwrap
from xml.sax.saxutils import escape

hier = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(hier))
sys.path.insert(0, str(hier.parent))
sys.path.insert(0, str(hier.parent / "asteroids"))
import sprache as S  # noqa: E402
from plot_occult import PLANETEN, de, himmel, kiel_txt, lokal, objname, parse, sicht, sonne_max  # noqa: E402
from plot_occult import zonen as zonen_kuerzel  # noqa: E402
from plot_asteroids import STAEDTE, VERSATZ, europa, kreis, km_ab, ort, richtung  # noqa: E402

# Standort (Laenge Ost positiv, Breite) aus run_ort.sh, Standard Kiel
ORT = (float(os.environ.get("AYEAR_ORT_LON") or 10.1803), float(os.environ.get("AYEAR_ORT_LAT") or 54.3333))


def fein_box(lon, lat):
    """Ausschnitt des feinen Gitters wie fein_ausschnitt() in occult.c: Laenge +-9 Grad, Breite +-4,75 Grad um den
    Standort, Ecken auf 0,2 Grad gerundet; innerhalb 0,5 Grad um Kiel der bisherige Ausschnitt 2..20 / 49,5..59"""
    if abs(lon - 10.1803) <= 0.5 and abs(lat - 54.3333) <= 0.5:
        return (2.0, 20.0, 49.5, 59.0)
    lo0 = math.floor((lon - 9.0) / 0.2 + 0.5) * 0.2
    la0 = math.floor((lat - 4.75) / 0.2 + 0.5) * 0.2
    return (lo0, lo0 + 18.0, max(la0, -88.0), min(la0 + 9.5, 88.0))


FEIN = fein_box(*ORT)               # Ausschnitt des feinen Gitters (lon0, lon1, lat0, lat1)


def box_text():
    """Ausschnitt des feinen Gitters als Text, z. B. 2–20° O, 49,5–59° N"""
    def z(v):
        return de(abs(v), 0 if abs(v - round(v)) < 1e-6 else 1)

    def ow(v):
        return S.T("O", "E") if v >= 0 else "W"

    def ns(v):
        return "N" if v >= 0 else "S"
    lo0, lo1, la0, la1 = FEIN
    lo = f"{z(lo0)}–{z(lo1)}° {ow(lo1)}" if (lo0 >= 0) == (lo1 >= 0) else f"{z(lo0)}° {ow(lo0)} – {z(lo1)}° {ow(lo1)}"
    la = f"{z(la0)}–{z(la1)}° {ns(la1)}" if (la0 >= 0) == (la1 >= 0) else f"{z(la0)}° {ns(la0)} – {z(la1)}° {ns(la1)}"
    return f"{lo}, {la}"
W = {"g": 2.0, "f": 0.2}
NE_DIR = None
ICON = "http://maps.google.com/mapfiles/kml/shapes/"


def lese_karten(pfad):
    """Ereignisse (bed ohne Mond, welt) mit ihren Gitterpunkten; Schluessel (KOERPER, utc-Text)"""
    ev, reihen = {}, []
    with open(pfad, encoding="utf-8") as f:
        for r in csv.reader(f):
            if not r:
                continue
            if r[0] in ("bed", "welt") and r[1] != "MOND":
                ev[(r[1], r[2])] = dict(k=r[1], t=parse(r[2]), obj=objname(r[3]), planet=r[3] in PLANETEN,
                                        v=float(r[4]) if r[4] else None, art=r[0], punkte=[], alle=[],
                                        t1=parse(r[5]) if r[0] == "bed" else None,
                                        t2=parse(r[6]) if r[0] == "bed" else None)
                if r[0] == "bed":           # Kontakte am Standort (fuer dieselbe Bewertung wie in der Tabelle)
                    ev[(r[1], r[2])].update(h1=float(r[7]), h2=float(r[8]), s1=float(r[9]), s2=float(r[10]),
                                            r1=r[11], r2=r[12], bel=float(r[15]) if r[15] else None)
            elif r[0] == "pk":
                reihen.append(r)
    for r in reihen:
        e = ev.get((r[1], r[2]))
        if e is None:
            continue
        lo, la = float(r[5]), float(r[6])
        # Randabstand in Bogensekunden (< 0 bedeckt); aeltere CSV ohne diese Spalte enthalten nur bedeckte Punkte
        q = dict(gitter=r[4], lon=lo, lat=la, t=parse(r[7]), hk=float(r[8]), hs=float(r[9]),
                 rq=float(r[10]) if len(r) > 10 else -1.0)
        e["alle"].append(q)
        if q["rq"] >= 0:
            continue
        q["ok"] = sicht(q["hk"], q["hs"], e["v"], e["planet"]) is not None
        q["d"] = km_ab(ORT[0], ORT[1], lo, la)
        e["punkte"].append(q)
    return sorted(ev.values(), key=lambda e: e["t"])


def bewerten(e, radius):
    """Bewertung fuer den Umkreis; setzt e['bester'] (naechster beobachtbarer Ort) und e['im_umkreis']"""
    fein = [q for q in e["punkte"] if q["gitter"] == "f"]
    im = [q for q in fein if q["d"] <= radius]
    e["im_umkreis"] = bool(im)
    ok = [q for q in im if q["ok"]]
    e["bester"] = min(ok, key=lambda q: q["d"]) if ok else None
    welt_ok = [q for q in e["punkte"] if q["ok"]]
    e["welt_ok"] = bool(welt_ok)
    # naechster beobachtbarer Ort auf der ganzen Erde (feines Gitter bevorzugt, wo vorhanden)
    e["bester_welt"] = e["bester"] or (min(welt_ok, key=lambda q: q["d"]) if welt_ok else None)
    p = objname(e["k"])
    o = S.ort_name(kurz=True)
    if e["bester"]:
        b = e["bester"]
        wo = (f"in {o}" if b["d"] < 15 else
              S.T(f"{de(b['d'], 0)} km\u00a0{richtung(b['lon'], b['lat'])} von {o}",
                  f"{de(b['d'], 0)} km\u00a0{richtung(b['lon'], b['lat'])} of {o}"))
        return S.T(f"beobachtbar {wo}: {p} {de(b['hk'], 0)}° hoch, Sonne {de(b['hs'], 0)}°",
                   f"observable {wo}: {p} {de(b['hk'], 0)}° high, Sun {de(b['hs'], 0)}°"), True
    if im:
        hk = max(q["hk"] for q in im)
        hs = min(q["hs"] for q in im)
        if hk < 5:
            txt = S.T(f"Zone im Umkreis, aber {p} zur Mitte der Bedeckung höchstens {de(hk, 0)}° hoch",
                      f"zone within the radius, but {p} at most {de(hk, 0)}° high at mid-occultation")
        else:
            smax = sonne_max(e["v"], e["planet"])
            txt = S.T(f"Zone im Umkreis, aber {himmel(hs)} (Sonne ≥\u00a0{de(hs, 0)}°, nötig ≤\u00a0{de(smax, 0)}°)",
                      f"zone within the radius, but {himmel(hs)} (Sun ≥\u00a0{de(hs, 0)}°, needs ≤\u00a0{de(smax, 0)}°)")
    else:
        txt = S.T(f"Zone erreicht den Umkreis von {de(radius, 0)} km nicht",
                  f"zone does not reach the {de(radius, 0)} km radius")
    if welt_ok:
        b = e["bester_welt"]
        txt += S.T(f"; beobachtbar am nächsten {de(b['d'], 0)} km\u00a0{richtung(b['lon'], b['lat'])} von {o} "
                   f"({ort_txt(b)})",
                   f"; nearest observable {de(b['d'], 0)} km\u00a0{richtung(b['lon'], b['lat'])} of {o} ({ort_txt(b)})")
    else:
        txt += S.T("; nirgends bei dunklem Himmel", "; nowhere against a dark sky")
    return txt, False


def ort_txt(q):
    """geographische Lage als Text, z. B. 35° S, 150° O"""
    la = f"{de(abs(q['lat']), 0)}°\u00a0{S.T('N', 'N') if q['lat'] >= 0 else 'S'}"
    lo = f"{de(abs(q['lon']), 0)}°\u00a0{S.T('O', 'E') if q['lon'] >= 0 else 'W'}"
    return f"{la}, {lo}"


def achsen(g):
    """Gitterachsen wie die Schleifen in occult.c: (lons, lats) als Listen"""
    w = W[g]
    lo0, lo1, la0, la1 = (-180.0, 178.0, -88.0, 88.0) if g == "g" else FEIN
    n_lo = int(math.floor((lo1 - lo0) / w + 1e-6)) + 1
    n_la = int(math.floor((la1 - la0) / w + 1e-6)) + 1
    return [lo0 + i * w for i in range(n_lo)], [la0 + i * w for i in range(n_la)]


def felder(e, g):
    """Felder auf dem Gitter g: lons, lats, Q (Randabstand in Bogensekunden, < 0 bedeckt), M (Reserve der
    Beobachtbarkeit in Grad, >= 0 beobachtbar), T (Minuten nach dem Ereignis, nur wo bedeckt). Das Weltgitter
    bekommt eine Spalte bei 180 Grad (Kopie von -180), damit die Flaechen an der Datumsgrenze schliessen."""
    import numpy as np
    lons, lats = achsen(g)
    w = W[g]
    Q = np.full((len(lats), len(lons)), 600.0)
    M = np.full_like(Q, -90.0)
    T = np.full_like(Q, np.nan)
    smax = sonne_max(e["v"], e["planet"])
    for q in e["alle"]:
        if q["gitter"] != g:
            continue
        i, j = round((q["lat"] - lats[0]) / w), round((q["lon"] - lons[0]) / w)
        if 0 <= i < len(lats) and 0 <= j < len(lons):
            Q[i, j] = q["rq"]
            M[i, j] = min(q["hk"] - 5.0, smax - q["hs"])
            if q["rq"] < 0:
                T[i, j] = (q["t"] - e["t"]).total_seconds() / 60.0
    if g == "g":
        lons = lons + [180.0]
        Q, M, T = (np.hstack([F, F[:, :1]]) for F in (Q, M, T))
    return np.array(lons), np.array(lats), Q, M, T


def flaechen(lons, lats, F):
    """Gebiet F < 0 als Polygone (je Polygon: [aussen, loch, ...], Ringe als [(lon, lat), ...])"""
    import numpy as np
    import contourpy
    if not (F < 0).any():
        return []
    cg = contourpy.contour_generator(lons, lats, F, fill_type="OuterOffset")
    pts, offs = cg.filled(-1e12, 0.0)
    out = []
    for p, o in zip(pts, offs):
        ringe = [[(float(x), float(y)) for x, y in p[o[i]:o[i + 1]]] for i in range(len(o) - 1)]
        ringe = [r for r in ringe if len(r) >= 4]
        if ringe:
            out.append(ringe)
    return out


def zonen(lons, lats, Q, M):
    """(grau, gruen): bedeckt, aber nicht beobachtbar (Q < 0 und M < 0) bzw. beobachtbar (Q < 0 und M >= 0)"""
    import numpy as np
    s = Q / 60.0                                   # Bogenminuten, grob vergleichbar mit Grad Hoehe
    return flaechen(lons, lats, np.maximum(s, M)), flaechen(lons, lats, np.maximum(s, -M - 1e-6))


def _clip(ring, xmin, xmax, ymin, ymax):
    """Sutherland-Hodgman: Ring auf ein achsenparalleles Rechteck (Grenzen duerfen unendlich sein)"""
    def schnitt(a, b, achse, wert):
        t = (wert - a[achse]) / (b[achse] - a[achse])
        return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
    pts = ring[:-1] if ring and ring[0] == ring[-1] else ring
    for achse, wert, innen in ((0, xmin, lambda p: p[0] >= xmin), (0, xmax, lambda p: p[0] <= xmax),
                               (1, ymin, lambda p: p[1] >= ymin), (1, ymax, lambda p: p[1] <= ymax)):
        if math.isinf(wert) or not pts:
            continue
        neu = []
        for k, b in enumerate(pts):
            a = pts[k - 1]
            if innen(b):
                if not innen(a):
                    neu.append(schnitt(a, b, achse, wert))
                neu.append(b)
            elif innen(a):
                neu.append(schnitt(a, b, achse, wert))
        pts = neu
    return pts + pts[:1] if len(pts) >= 3 else []


def ohne_box(polys, box):
    """Polygone ohne das Rechteck box (lon_l, lon_r, lat_u, lat_o): in vier konvexen Teilgebieten zugeschnitten"""
    bl, br, bu, bo = box
    inf = math.inf
    teile = ((-inf, bl, -inf, inf), (br, inf, -inf, inf), (bl, br, -inf, bu), (bl, br, bo, inf))
    out = []
    for ringe in polys:
        for t in teile:
            aussen = _clip(ringe[0], *t)
            if not aussen:
                continue
            out.append([aussen] + [r for r in (_clip(h, *t) for h in ringe[1:]) if r])
    return out


def box_fein():
    """Rechteck, das das feine Gitter abdeckt (Zellraender)"""
    lons, lats = achsen("f")
    h = W["f"] / 2
    return lons[0] - h, lons[-1] + h, lats[0] - h, lats[-1] + h


def _linien_ohne_box(segs, box):
    """Polylinien ohne die Teile im Rechteck box (Liang-Barsky je Strecke)"""
    bl, br, bu, bo = box
    out = []
    for s in segs:
        akt = []
        for a, b in zip(s[:-1], s[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            t0, t1 = 0.0, 1.0
            for p, q in ((-dx, a[0] - bl), (dx, br - a[0]), (-dy, a[1] - bu), (dy, bo - a[1])):
                if p == 0:
                    if q < 0:
                        t0, t1 = 1.0, 0.0
                else:
                    r = q / p
                    if p < 0:
                        t0 = max(t0, r)
                    else:
                        t1 = min(t1, r)
            pt = lambda t: (a[0] + t * dx, a[1] + t * dy)   # noqa: E731
            if t0 >= t1:                                 # Strecke ganz ausserhalb
                if not akt:
                    akt = [tuple(a)]
                akt.append(tuple(b))
                continue
            if t0 > 0:
                if not akt:
                    akt = [tuple(a)]
                akt.append(pt(t0))
            if len(akt) > 1:
                out.append(akt)
            akt = [pt(t1), tuple(b)] if t1 < 1 else []
        if len(akt) > 1:
            out.append(akt)
    return out


SCHRITTE = (1, 2, 5, 10, 15, 30, 60, 120)


def isochronen(e, mit_welt=True):
    """Linien gleicher Bedeckungsmitte (volle Minuten der Ortszeit):
    [(Ortszeit-Text, gitter, [Segment, ...]), ...]; Welt ohne das feine Gebiet, dort das feine Gitter mit
    gleichen und, wo das Gebiet klein ist, zusaetzlichen Zwischenlinien."""
    import numpy as np
    import contourpy
    import datetime as dt
    t0 = e["t"]
    m0 = t0.minute + t0.second / 60

    def stufen(T, schritt):
        lo, hi = np.nanmin(T), np.nanmax(T)
        return [x - m0 for x in range(int(math.floor((lo + m0) / schritt) * schritt),
                                      int(math.ceil((hi + m0) / schritt) * schritt) + 1, schritt)]

    def linien(lons, lats, T, levels):
        cg = contourpy.contour_generator(lons, lats, np.ma.masked_invalid(T))
        return [(lev, [[(float(x), float(y)) for x, y in s] for s in cg.lines(lev) if len(s) > 1]) for lev in levels]

    def text(lev):
        lt, zn = lokal(t0 + dt.timedelta(minutes=float(lev)))
        return f"{lt:%H:%M} {S.zone_name(zn)}"

    out = []
    netz = {}
    for g in ("g", "f") if mit_welt else ("f",):
        lons, lats, Q, M, T = felder(e, g)
        if np.isfinite(T).sum() >= 4:
            netz[g] = (lons, lats, T)
    sw = None
    if "g" in netz:
        T = netz["g"][2]
        sw = next((s for s in SCHRITTE if (np.nanmax(T) - np.nanmin(T)) / s <= 10), SCHRITTE[-1])
        for lev, segs in linien(*netz["g"], stufen(T, sw)):
            segs = _linien_ohne_box(segs, box_fein()) if "f" in netz else segs
            if segs:
                out.append((text(lev), "g", segs))
    if "f" in netz:
        T = netz["f"][2]
        kand = [s for s in SCHRITTE if sw is None or sw % s == 0]
        sf = next((s for s in kand if (np.nanmax(T) - np.nanmin(T)) / s <= 8), kand[-1])
        for lev, segs in linien(*netz["f"], stufen(T, sf)):
            if segs:
                out.append((text(lev), "f", segs))
    return out


def grosskreis(a, b, n=64):
    """Punkte auf dem Grosskreis von a nach b (lon, lat in Grad), Laengen stetig (auch ueber 180 Grad)"""
    def v(p):
        lo, la = map(math.radians, p)
        return (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la))
    va, vb = v(a), v(b)
    w = math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(va, vb)))))
    out = []
    for i in range(n + 1):
        t = i / n
        if w < 1e-9:
            p = va
        else:
            fa, fb = math.sin((1 - t) * w) / math.sin(w), math.sin(t * w) / math.sin(w)
            p = tuple(fa * x + fb * y for x, y in zip(va, vb))
        lo = math.degrees(math.atan2(p[1], p[0]))
        la = math.degrees(math.atan2(p[2], math.hypot(p[0], p[1])))
        if out:
            while lo - out[-1][0] > 180:
                lo -= 360
            while lo - out[-1][0] < -180:
                lo += 360
        out.append((lo, la))
    return out


def ne_linien(name):
    pf = os.path.join(NE_DIR or "", name)
    if not NE_DIR or not os.path.exists(pf):
        return []
    with open(pf, encoding="utf-8") as fh:
        out = []
        for ft in json.load(fh)["features"]:
            g = ft["geometry"]
            out += [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
        return out


_NE = {}


def land(ax, box):
    """Landflaechen (Natural Earth 1:50 Mio., sonst 1:110 Mio.) im Ausschnitt box = (lon0, lon1, lat0, lat1); nur
    ausserhalb der Europakarte (dort wie bisher nur Kuesten und Grenzen)"""
    from matplotlib.patches import Polygon as Poly
    pf = os.path.join(NE_DIR or "", "ne_50m_land.geojson")
    if not os.path.exists(pf):
        pf = os.path.join(NE_DIR or "", "ne_110m_land.geojson")
    if not NE_DIR or not os.path.exists(pf):
        return
    with open(pf, encoding="utf-8") as fh:
        for ft in json.load(fh)["features"]:
            g = ft["geometry"]
            for p in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
                r = p[0]
                if (max(q[0] for q in r) < box[0] or min(q[0] for q in r) > box[1]
                        or max(q[1] for q in r) < box[2] or min(q[1] for q in r) > box[3]):
                    continue
                ax.add_patch(Poly([(q[0], q[1]) for q in r], closed=True, fc="#f3efe4", ec="none", zorder=0.5))


def karten_staedte():
    """Staedteliste der Karte: Europakarte wie bisher, sonst keine (nur der Standort selbst)"""
    return STAEDTE if europa() else []


def kueste(ax, box=None, grenzen=True):
    for name, farbe, lw in ((("ne_50m_admin_0_boundary_lines_land.geojson", "#b0a898", 0.6),) if grenzen else ()) + \
            (("ne_50m_coastline.geojson", "#5a6b7d", 0.6),):
        if name not in _NE:
            _NE[name] = ne_linien(name)
        for r in _NE[name]:
            xs = [q[0] for q in r]
            ys = [q[1] for q in r]
            if box and (max(xs) < box[0] or min(xs) > box[1] or max(ys) < box[2] or min(ys) > box[3]):
                continue
            ax.plot(xs, ys, color=farbe, lw=lw, zorder=1)


def kontakte_kiel(e):
    """Ein- und Austritt am Standort (Ortszeit, Zone geschuetzt vor Umbruch)"""
    l1, z1 = lokal(e["t1"])
    l2, _ = lokal(e["t2"])
    o = S.ort_name(kurz=True)
    return S.T(f"in {o}: Eintritt {l1:%H:%M:%S}, Austritt {l2:%H:%M:%S}\u00a0{S.zone_name(z1)}",
               f"in {o}: disappearance {l1:%H:%M:%S}, reappearance {l2:%H:%M:%S}\u00a0{S.zone_name(z1)}")


def label_ort(segs, box, n_txt=9):
    """Ort fuer die Zeitbeschriftung einer Isochrone: Punkt auf der Linie mit Abstand zum Kartenrand, moeglichst
    frei von den Staedten und ihren Namen und nahe der Mitte der Linie; None, wenn die Linie nur am Rand laeuft.
    Rechnung in Punkten der Karte (etwa 0,038 Grad Laenge bzw. 0,019 Grad Breite je Punkt)."""
    lo0, lo1, la0, la1 = box
    px, py = (lo1 - lo0) / 470.0, (la1 - la0) / 500.0
    wl, hl = n_txt * 2.2 + 3, 7.0                        # halbe Breite/Hoehe der Beschriftung (7,5 pt)
    staedte = []
    for n, lo, la in karten_staedte() or [(S.ort_name(kurz=True), *ORT)]:     # ohne Staedteliste: nur der Standort
        ox, oy = VERSATZ.get(n, (4, -9))
        wn = len(ort(n)) * 2.1 + 2
        cx = lo + ((ox + wn) if ox >= 0 else (ox - wn)) * px
        staedte.append((cx, la + (oy + 3) * py, wn, 6.0))        # Name
        staedte.append((lo, la, 3.0, 3.0))                       # Punkt
    best, bw = None, -1e9
    for s in segs:
        n = len(s)
        for i, (x, y) in enumerate(s):
            if not (lo0 + (wl + 4) * px <= x <= lo1 - (wl + 4) * px and la0 + (hl + 4) * py <= y <= la1 - (hl + 4) * py):
                continue
            frei = min(max((abs(x - cx) / px) - (wl + wn), (abs(y - cy) / py) - (hl + hn))
                       for cx, cy, wn, hn in staedte)
            w = min(frei, 15.0) - 20.0 * abs(i / max(n - 1, 1) - 0.5) + 0.01 * n
            if w > bw:
                best, bw = (x, y), w
    return best


def polstuecke(pts):
    """Linie in Stuecke ohne Laengensprung (Weg ueber einen Pol: kein waagerechter Strich am Rand)"""
    out, akt = [], [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        if abs(b[0] - a[0]) > 20:
            out.append(akt)
            akt = []
        akt.append(b)
    out.append(akt)
    return [x for x in out if len(x) > 1]


def titel(e):
    lt, zn = lokal(e["t"])
    p = objname(e["k"])
    v = f" ({de(e['v'])} mag)" if e["v"] is not None else ""
    return S.T(f"{p} bedeckt {e['obj']}{v} am {S.datum(lt)} gegen {lt:%H:%M} {S.zone_name(zn)}",
               f"{p} occults {e['obj']}{v} on {S.datum(lt)} at about {lt:%H:%M} {S.zone_name(zn)}")


def zone_zeichnen(ax, fl, gruen, grau, alpha):
    """Bedeckungszone als glatte Flaechen (Konturen der Randabstands- und Beobachtbarkeitsfelder)"""
    import numpy as np
    lons, lats, Q, M, _ = fl
    s = Q / 60.0
    for F, farbe in ((np.maximum(s, M), grau), (np.maximum(s, -M - 1e-6), gruen)):
        if (F < 0).any():
            ax.contourf(lons, lats, F, levels=[-1e12, 0], colors=[farbe], alpha=alpha, zorder=2, antialiased=True)


def seite_karte(pdf, e, radius, site):
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.suptitle(titel(e), fontsize=14)
    gruen, grau = "#2ca02c", "#999999"
    # Umkreis, feines Gitter
    ax = fig.add_axes([0.06, 0.07, 0.56, 0.84])
    kueste(ax, (FEIN[0] - 7, FEIN[1] + 10, FEIN[2] - 5.5, FEIN[3] + 5))     # Kiel: -5..30, 44..64
    if not europa():
        land(ax, (FEIN[0] - 7, FEIN[1] + 10, FEIN[2] - 5.5, FEIN[3] + 5))
    zone_zeichnen(ax, felder(e, "f"), gruen, grau, 0.35)
    lons_f, lats_f = achsen("f")
    iso = isochronen(e, mit_welt=False)
    for txt, _, segs in iso:
        for s in segs:
            ax.plot([p[0] for p in s], [p[1] for p in s], color="#7a4b00", lw=0.8, zorder=3)
        m = label_ort(segs, (lons_f[0], lons_f[-1], lats_f[0], lats_f[-1]), len(txt))
        if m is not None:
            ax.annotate(txt.replace(" ", "\u00a0"), m, fontsize=7.5, color="#7a4b00", ha="center", va="center",
                        zorder=8, bbox=dict(facecolor="white", edgecolor="none", alpha=0.9, pad=0.4))
    k = kreis(*ORT, radius)
    ax.plot([p[0] for p in k], [p[1] for p in k], color="#1f2f8f", lw=1.0, ls=":", zorder=3)
    kd = os.environ.get("AYEAR_ORT_KURZ") or "Kiel"           # deutscher Kurzname wie in STAEDTE
    if kd not in [n for n, _, _ in karten_staedte()]:         # Standort nicht in der Staedteliste: eigenes Zeichen
        ax.plot(*ORT, "s", ms=5, color="#1f2f8f", zorder=5)
        ax.annotate(S.ort_name(kurz=True), ORT, xytext=(4, -9), textcoords="offset points", fontsize=7.5,
                    color="#1f2f8f", zorder=6, ha="left", bbox=dict(facecolor="white", edgecolor="none", alpha=0.6, pad=0.3))
    for n, lo, la in karten_staedte():                        # nur die im Ausschnitt erscheinen (Achsen begrenzt)
        ax.plot(lo, la, "s" if n == kd else "o", ms=5 if n == kd else 3, color="#1f2f8f", zorder=5)
        ax.annotate(ort(n), (lo, la), xytext=VERSATZ.get(n, (4, -9)), textcoords="offset points", fontsize=7.5,
                    color="#1f2f8f", zorder=6, ha="right" if VERSATZ.get(n, (4, 0))[0] < 0 else "left",
                    bbox=dict(facecolor="white", edgecolor="none", alpha=0.6, pad=0.3))
    b = e.get("bester_welt")
    if b and FEIN[0] <= b["lon"] <= FEIN[1] and FEIN[2] <= b["lat"] <= FEIN[3]:
        ax.plot(b["lon"], b["lat"], "*", ms=14, color="#d62728", zorder=7)
    ax.set_xlim(lons_f[0], lons_f[-1])        # genau das gerechnete Gitter (oben 58,9 Grad), kein leerer Streifen
    ax.set_ylim(lats_f[0], lats_f[-1])
    ax.set_aspect(1 / math.cos(math.radians(round(ORT[1], 1))))    # Kiel: 54,3 Grad wie bisher
    ax.grid(True, alpha=0.3)
    ax.set_xlabel(S.T("geogr. Länge [°]", "longitude [°]"))
    ax.set_ylabel(S.T("geogr. Breite [°]", "latitude [°]"))
    braun = (S.T("braun: Mitte der Bedeckung; ", "brown: mid-occultation; ") if iso else "")
    ax.set_title(S.T(f"Bedeckungszone: grün zur Mitte der Bedeckung beobachtbar, grau bedeckt, aber Tag oder {objname(e['k'])} zu tief;\n"
                     f"{braun}gepunktet: {de(radius, 0)} km um {site}",
                     f"Occultation zone: green observable at mid-occultation, grey occulted but daylight or {objname(e['k'])} too low;\n"
                     f"{braun}dotted: {de(radius, 0)} km around {site}"), fontsize=8.5)
    # Weltkarte, grobes Gitter
    aw = fig.add_axes([0.66, 0.55, 0.32, 0.32])
    kueste(aw, grenzen=False)
    zone_zeichnen(aw, felder(e, "g"), gruen, grau, 0.45)
    aw.plot(*ORT, "s", ms=4, color="#1f2f8f", zorder=5)
    if e.get("bester_welt"):
        b = e["bester_welt"]
        gk = grosskreis(ORT, (b["lon"], b["lat"]))
        for versatz in (0, 360, -360):    # ueber die Datumsgrenze hinweg auf beiden Seiten zeichnen
            for st in polstuecke(gk):     # am Pol nicht waagerecht am Kartenrand entlang
                aw.plot([p[0] + versatz for p in st], [p[1] for p in st], color="#d62728", lw=0.8, zorder=4)
        for x in (b["lon"], b["lon"] + 360, b["lon"] - 360):   # an der Datumsgrenze auf beiden Seiten
            if -180 <= x <= 180:
                aw.plot(x, b["lat"], "*", ms=10, color="#d62728", zorder=6, clip_on=False)
    aw.set_xlim(-180, 180)
    aw.set_ylim(-90, 90)
    aw.set_aspect("equal")
    aw.set_xticks(range(-180, 181, 60))
    aw.set_yticks(range(-90, 91, 30))
    aw.tick_params(labelsize=7)
    aw.grid(True, alpha=0.3)
    aw.set_title(S.T("Zone auf der ganzen Erde (2°-Gitter)", "Zone on the whole Earth (2° grid)"), fontsize=9)
    # Text
    p = objname(e["k"])
    txt = [S.T(f"Planet {p}, Objekt {e['obj']}", f"Planet {p}, object {e['obj']}")
           + (f", V\u00a0=\u00a0{de(e['v'])}\u00a0mag" if e["v"] is not None else "")]
    if e["art"] == "bed" and e["t1"]:
        txt.append(kontakte_kiel(e))
        txt.append("   " + kiel_txt(e))
    txt += ["", S.T("Bewertung:", "Assessment:")] + textwrap.wrap(e["bewertung"], 46)
    if e.get("bester_welt"):
        b = e["bester_welt"]
        tl, z2 = lokal(b["t"])
        txt += ["", S.T("Nächster Beobachtungsort (roter Stern):", "Nearest observing site (red star):"),
                f"   {ort_txt(b)}",
                S.T(f"   Mitte der Bedeckung {tl:%H:%M}\u00a0{S.zone_name(z2)} ({b['t']:%H:%M}\u00a0UTC)",
                    f"   mid-occultation {tl:%H:%M}\u00a0{S.zone_name(z2)} ({b['t']:%H:%M}\u00a0UTC)"),
                S.T(f"   {objname(e['k'])} {de(b['hk'], 0)}° hoch, Sonne {de(b['hs'], 0)}°",
                    f"   {objname(e['k'])} {de(b['hk'], 0)}° high, Sun {de(b['hs'], 0)}°")]
    zeilen = []
    for z in txt:
        zeilen += textwrap.wrap(z, 46, subsequent_indent="   ") or [""]
    fs = 9.5 if len(zeilen) <= 12 else max(7.0, 9.5 * 12 / len(zeilen))   # passt ueber den Hinweis unten
    fig.text(0.66, 0.47, "\n".join(zeilen), fontsize=fs, va="top", linespacing=1.45 if fs == 9.5 else 1.3)
    hinweis = S.T("Gitter 0,2° (Karte links) bzw. 2° (Weltkarte); je Ort die Mitte der Bedeckung. Ein- und Austritt "
                  "liegen je nach Planetengröße Sekunden bis über eine Stunde auseinander. Rechnung: NAIF SPICE DE442, "
                  "Hipparcos und Tycho-2, Erdrotation IAU 1976/1980.",
                  "Grid 0.2° (left map) or 2° (world map); for each place the mid-occultation time. Disappearance and "
                  "reappearance are seconds to over an hour apart, depending on the planet's size. Computation: NAIF "
                  "SPICE DE442, Hipparcos and Tycho-2, Earth rotation IAU 1976/1980.")
    fig.text(0.66, 0.03, "\n".join(textwrap.wrap(hinweis, 60)), fontsize=8, va="bottom", color="#444444")
    pdf.savefig(fig)
    plt.close(fig)


def seiten_karten(pdf, csv_pfad, radius, site, ne=None):
    """je Planetenbedeckung eine Kartenseite; gibt die Ereignisse zurueck"""
    global NE_DIR
    NE_DIR = ne
    ev = [e for e in lese_karten(csv_pfad) if e["punkte"]]
    for e in ev:
        e["bewertung"], e["ok"] = bewerten(e, radius)
        seite_karte(pdf, e, radius, site)
    return ev


# ---------------- KML ----------------
def coords(pts):
    return " ".join(f"{lo:.4f},{la:.4f},0" for lo, la in pts)


def laenge(s):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(s[:-1], s[1:]))


def mitte(s, anteil=0.5):
    """Punkt auf dem Anteil der Laenge der Linie"""
    rest = laenge(s) * anteil
    for a, b in zip(s[:-1], s[1:]):
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        if d >= rest and d > 0:
            t = rest / d
            return a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
        rest -= d
    return s[-1]


def kml_ereignis(e):
    lt, zn = lokal(e["t"])
    kopf = escape(titel(e)) + "<br/>" + escape(e["bewertung"])
    if e["art"] == "bed" and e["t1"]:
        kopf += "<br/>" + escape(kontakte_kiel(e).replace("\u00a0", " ")) + "<br/>" + escape(kiel_txt(e))
    name = f"{S.datum(lt)} {lt:%H:%M} {S.zone_name(zn)} · {objname(e['k'])} {S.T('bedeckt', 'occults')} {e['obj']}"
    out = [f"<Folder><name>{escape(name)}</name><description><![CDATA[{kopf}]]></description>"]
    # Zonen als glatte Flaechen: Weltgitter 2 Grad ohne das feine Gebiet um den Standort, dort das 0,2-Grad-Gitter
    box = box_fein()
    hat_fein = any(q["gitter"] == "f" for q in e["alle"])
    for g in ("g", "f"):
        lons, lats, Q, M, _ = felder(e, g)
        if g == "f" and not hat_fein:
            continue
        grau, gruen = zonen(lons, lats, Q, M)
        for polys, ok in ((grau, False), (gruen, True)):
            if g == "g" and hat_fein:
                polys = ohne_box(polys, box)
            nb = (S.T("beobachtbar", "observable") if ok
                  else S.T("bedeckt, aber Tag/Planet zu tief", "occulted, but daylight/planet too low"))
            for ringe in polys:
                innen = "".join(f"<innerBoundaryIs><LinearRing><coordinates>{coords(r)}</coordinates></LinearRing>"
                                "</innerBoundaryIs>" for r in ringe[1:])
                out.append(f"<Placemark><name>{nb}</name><styleUrl>#{'band_ok' if ok else 'band_nein'}</styleUrl>"
                           f"<Polygon><outerBoundaryIs><LinearRing><coordinates>{coords(ringe[0])}</coordinates>"
                           f"</LinearRing></outerBoundaryIs>{innen}</Polygon></Placemark>")
    # Linien gleicher Bedeckungsmitte mit Zeitbeschriftung (Weltlinien ab mittlerem Zoom, feine Linien nah)
    for txt, g, segs in isochronen(e):
        for s in segs:
            out.append(f"<Placemark><name>{escape(txt)}</name><description>"
                       f"{escape(S.T('Mitte der Bedeckung', 'Mid-occultation'))} {escape(txt)}</description>"
                       f"<styleUrl>#zeit</styleUrl><LineString><tessellate>1</tessellate><coordinates>"
                       f"{coords(s)}</coordinates></LineString></Placemark>")
        lang = [s for s in segs if laenge(s) > (8.0 if g == "g" else 1.0)] or [max(segs, key=laenge)]
        for s in lang:
            # Weltlinien etwa alle 30 Grad beschriften, damit in jedem Ausschnitt eine Zeit steht; feine einmal
            n = max(1, round(laenge(s) / 30.0)) if g == "g" else 1
            for m in (mitte(s, (i + 0.5) / n) for i in range(n)):
                out.append(f"<Placemark><name>{escape(txt)}</name><styleUrl>#{'lbl' if g == 'g' else 'lbl_f'}</styleUrl>"
                           f"<Point><coordinates>{m[0]:.4f},{m[1]:.4f},0</coordinates></Point></Placemark>")
    if e.get("bester_welt"):
        b = e["bester_welt"]
        tl, z2 = lokal(b["t"])
        if b["d"] > 15:
            out.append(f"<Placemark><name>{escape(S.T('Weg zum nächsten Beobachtungsort', 'Way to the nearest observing site'))}"
                       f" ({de(b['d'], 0)} km)</name><styleUrl>#weg</styleUrl><LineString><coordinates>"
                       f"{coords(grosskreis(ORT, (b['lon'], b['lat'])))}</coordinates></LineString></Placemark>")
        out.append(f"<Placemark><name>{escape(S.T('Nächster Beobachtungsort', 'Nearest observing site'))}</name>"
                   f"<description><![CDATA[{ort_txt(b)}, {de(b['d'], 0)} km "
                   + S.T(f"{richtung(b['lon'], b['lat'])} von {S.ort_name(kurz=True)}",
                         f"{richtung(b['lon'], b['lat'])} of {S.ort_name(kurz=True)}")
                   + f" ({b['t']:%H:%M} UTC)<br/>"
                   + S.T(f"Mitte {tl:%H:%M} {S.zone_name(z2)}, {objname(e['k'])} {de(b['hk'], 0)}° hoch, "
                         f"Sonne {de(b['hs'], 0)}°",
                         f"mid-event {tl:%H:%M} {S.zone_name(z2)}, {objname(e['k'])} {de(b['hk'], 0)}° high, "
                         f"Sun {de(b['hs'], 0)}°")
                   + f"<br/>{kopf}]]></description><styleUrl>#best</styleUrl><Point><coordinates>"
                   f"{b['lon']:.4f},{b['lat']:.4f},0</coordinates></Point></Placemark>")
    out.append("</Folder>")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("out")
    ap.add_argument("--km", type=float, default=300.0)
    ap.add_argument("--lang", choices=["de", "en"], default=None)
    a = ap.parse_args()
    S.setze(a.lang)
    ev = [e for e in lese_karten(a.csv) if e["punkte"]]
    for e in ev:
        e["bewertung"], e["ok"] = bewerten(e, a.km)
    wahl = ev                                    # alle Planetenbedeckungen, weltweit
    jahr = ev[0]["t"].year if ev else ""
    o = S.ort_name(kurz=True)
    titel_doc = S.T(f"Sternbedeckungen durch Planeten {jahr}, weltweit (fein um {o})",
                    f"Occultations by planets {jahr}, worldwide (detailed around {o})")
    zz = zonen_kuerzel(jahr)
    if S.zeitzone() == "Europe/Berlin":
        zt = S.T(f"in deutscher Zeit ({zz})", f"in German local time ({zz})")
    else:
        zt = S.T(f"in Ortszeit ({zz})", f"in local time ({zz})")
    k = ['<?xml version="1.0" encoding="UTF-8"?>', '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
         f"<name>{escape(titel_doc)}</name>",
         "<description>" + escape(S.T(
             f"Bedeckungszonen aus NAIF SPICE (DE442) und Sternörtern aus Hipparcos und Tycho-2 (bis 9 mag): weltweit im 2°-Gitter, um {o} "
             f"({box_text()}) im 0,2°-Gitter. Grün: Planet mindestens 5° hoch und Sonne tief genug für die "
             f"Helligkeit des Sterns. Linien: Mitte der Bedeckung {zt}. Roter Stern "
             f"und rote Linie: nächster Ort zu {o}, an dem die Bedeckung beobachtbar ist, und der Weg dorthin.",
             "Occultation zones from NAIF SPICE (DE442) and star positions from Hipparcos and Tycho-2 (to 9 mag): worldwide on a 2° grid, "
             f"around {o} ({box_text()}) on a 0.2° grid. Green: planet at least 5° high and Sun low enough "
             f"for the star's brightness. Lines: mid-occultation {zt}. Red star "
             f"and red line: nearest place to {o} where the occultation is observable, and the way there.")) + "</description>",
         '<Style id="band_ok"><LineStyle><width>0</width></LineStyle><PolyStyle><color>5530b030</color></PolyStyle></Style>',
         '<Style id="band_nein"><LineStyle><width>0</width></LineStyle><PolyStyle><color>40909090</color></PolyStyle></Style>',
         '<Style id="zeit"><LineStyle><color>ff004b7a</color><width>1.2</width></LineStyle></Style>',
         '<Style id="weg"><LineStyle><color>ff2827d6</color><width>1.5</width></LineStyle></Style>',
         '<Style id="lbl"><IconStyle><scale>0</scale></IconStyle><LabelStyle><color>ff004b7a</color>'
         '<scale>0.8</scale></LabelStyle></Style>',
         '<Style id="lbl_f"><IconStyle><scale>0</scale></IconStyle><LabelStyle><color>ff004b7a</color>'
         '<scale>0.7</scale></LabelStyle></Style>',
         f'<Style id="best"><IconStyle><scale>1.2</scale><color>ff2827d6</color><Icon><href>{ICON}star.png</href>'
         "</Icon></IconStyle></Style>",
         f'<Style id="ort"><IconStyle><scale>1.0</scale><Icon><href>{ICON}square.png</href></Icon></IconStyle></Style>',
         f"<Folder><name>{S.T('Standort', 'Site')}</name>",
         f"<Placemark><name>{escape(S.ort_name())}</name><styleUrl>#ort</styleUrl><Point><coordinates>{ORT[0]},{ORT[1]},0"
         "</coordinates></Point></Placemark>",
         "</Folder>"]
    for e in wahl:
        k += kml_ereignis(e)
    k.append("</Document></kml>")
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(k) + "\n")
    print(S.T(f"{a.out}: {len(wahl)} Planetenbedeckungen weltweit, {sum(e['im_umkreis'] for e in ev)} im Umkreis",
              f"{a.out}: {len(wahl)} planet occultations worldwide, {sum(e['im_umkreis'] for e in ev)} within the radius"))


if __name__ == "__main__":
    import matplotlib
    matplotlib.use("Agg")
    main()
