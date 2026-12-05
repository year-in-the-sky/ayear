#!/usr/bin/env python3
"""
plot_eclipse.py - Finsternisse eines Jahres aus der CSV von eclipse.c (mehrseitiges PDF).

  Seite 1:  Uebersicht aller Finsternisse mit Sichtbarkeit am Standort
  Sonne:    links Zentrallinie (Plattkarte, Laenge/Breite), rechts Ansicht vom Standort
            (Mondscheibe vor der Sonne alle 10 min) und Bedeckungsgrad ueber der Zeit
  Mond:     Schattendiagramm (Halb-/Kernschatten, Mondbahn, Kontakte), Kontakttabelle mit Mondhoehe

Aufruf: plot_eclipse.py <csv> --year 2027 --out ECLIPSE_2027.pdf [--site "STW Kiel"]
"""
import argparse
import csv
import datetime as dt
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent)); import sprache as S  # noqa: E402,E702

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle
from matplotlib.ticker import FuncFormatter

UTC = dt.timezone.utc
TYP = {"total": ("total", "total"), "ringfoermig": ("ringförmig", "annular"), "hybrid": ("hybrid", "hybrid"), "partiell": ("partiell", "partial"),
       "penumbral": ("Halbschatten", "penumbral")}
KONTAKT = {"P1": ("Beginn Halbschatten", "Penumbral phase begins"), "U1": ("Beginn partiell", "Partial phase begins"),
           "U2": ("Beginn total", "Totality begins"), "MAX": ("Maximum", "Maximum"),
           "U3": ("Ende total", "Totality ends"), "U4": ("Ende partiell", "Partial phase ends"),
           "P4": ("Ende Halbschatten", "Penumbral phase ends")}
ORDNUNG = ["P1", "U1", "U2", "MAX", "U3", "U4", "P4"]


def typ(t):
    return S.T(*TYP[t])


def parse(s):
    return dt.datetime.fromisoformat(s.replace("Z", "")).replace(tzinfo=UTC)


def last_sunday(y, m):
    d = dt.date(y, m, 31)
    return d - dt.timedelta(days=(d.weekday() + 1) % 7)


def ortszeit(t):
    """gesetzliche Zeit (MEZ/MESZ) und Kuerzel"""
    a = dt.datetime.combine(last_sunday(t.year, 3), dt.time(1), UTC)
    b = dt.datetime.combine(last_sunday(t.year, 10), dt.time(1), UTC)
    if a <= t < b:
        return (t + dt.timedelta(hours=2)).replace(tzinfo=None), S.zone_name("MESZ")
    return (t + dt.timedelta(hours=1)).replace(tzinfo=None), S.zone_name("MEZ")


def oz(t, fmt="%H:%M"):
    l, z = ortszeit(t)
    return f"{l:{fmt}} {z}"


def de(v, n=2):
    return S.zahl(v, n)


def lese(pfad):
    """Ereignisse den Finsternissen zuordnen (Zeilen folgen jeweils ihrer mofi/sofi-Zeile)"""
    fin, akt = [], None
    with open(pfad, newline="") as f:
        for r in csv.DictReader(f):
            e = r["ereignis"]
            w = [r.get(f"w{i}") or "" for i in range(1, 11)]
            if e in ("mofi", "sofi"):
                akt = dict(art=e, typ=r["art"], t=parse(r["utc"]), w=w, kontakte={}, bahn=[],
                           zentral=[], lokal=[], kern=[], raster=[], orte={}, global_={})
                fin.append(akt)
            elif e == "pruef" or akt is None:
                if e == "pruef":
                    SYZ[r["art"]] = SYZ.get(r["art"], 0) + 1
                akt = None if e == "pruef" else akt
            elif e == "kontakt":
                akt["kontakte"][r["art"]] = (parse(r["utc"]), float(w[0]), float(w[1]))
            elif e == "bahn":
                akt["bahn"].append((parse(r["utc"]), *map(float, w[:7])))
            elif e == "zentral":
                akt["zentral"].append((parse(r["utc"]), float(w[0]), float(w[1])))
            elif e == "lokal":
                akt["lokal"].append((parse(r["utc"]), *map(float, w[:8])))
            elif e == "kern":
                akt["kern"].append((parse(r["utc"]), float(w[0]), float(w[1]), float(w[2])))
            elif e == "raster":
                t = parse(r["utc"]) if r["utc"] else None
                akt["raster"].append((t, float(w[0]), float(w[1]), float(w[2]), float(w[3] or 0),
                                      float(w[5]) if w[5] else (1.0 if float(w[2]) > 0 else -1.0)))
            elif e == "global":
                akt["global_"][r["art"]] = parse(r["utc"])
            elif e == "ort":
                akt["orte"][r["art"]] = dict(lon=float(w[0]), lat=float(w[1]), k={})
            elif e == "skontakt":
                akt["orte"][r["art"]]["k"][w[0]] = (parse(r["utc"]), float(w[1]), float(w[2]),
                                                     float(w[3]), float(w[4]))
    return sorted(fin, key=lambda f: f["t"])


SYZ = {}                # Anzahl gepruefter Neu- und Vollmonde (aus den pruef-Zeilen)


def sichtbar(f):
    if f["art"] == "mofi":
        hs = [h for t, h, az in f["kontakte"].values()]
        if min(hs) > 0:
            return S.T("ganz sichtbar", "fully visible")
        ku = [f["kontakte"][c][1] for c in ("U1", "MAX", "U4") if c in f["kontakte"]]
        if max(hs) > 0 and f["typ"] != "penumbral" and ku and max(ku) <= 0:
            return S.T("nur Halbschattenphase (Mond geht auf/unter)",
                       "penumbral phase only (Moon rises/sets)")
        if max(hs) > 0:
            return S.T("teilweise sichtbar (Mond geht auf/unter)", "partly visible (Moon rises/sets)")
        return S.T("nicht sichtbar (Mond unter dem Horizont)", "not visible (Moon below the horizon)")
    lok = [x for x in f["lokal"] if x[3] > 0]
    if not lok:
        return S.T("nicht sichtbar", "not visible")
    m = max(lok, key=lambda x: x[2])
    return S.T(f"partiell, max. {de(100 * m[2], 1)} % bedeckt um {oz(m[0])}",
               f"partial, max. {de(100 * m[2], 1)} % covered at {oz(m[0])}")


def titel(f):
    l, z = ortszeit(f["t"])
    if S.en():
        was = "solar eclipse" if f["art"] == "sofi" else "lunar eclipse"
        if f["typ"] == "penumbral":
            a, b = l - dt.timedelta(hours=12), l + dt.timedelta(hours=12)
            return f"Penumbral {was} on the night of {a.day if a.month == b.month else S.datum(a, False)}/{S.datum(b)}"
        return f"{typ(f['typ']).capitalize()} {was} on {S.datum(l)}"
    was = "Sonnenfinsternis" if f["art"] == "sofi" else "Mondfinsternis"
    if f["typ"] == "penumbral":
        return f"Halbschatten-{was} in der Nacht {(l - dt.timedelta(hours=12)):%d.}/{(l + dt.timedelta(hours=12)):%d.%m.%Y}"
    return f"{typ(f['typ']).capitalize()}e {was} am {l:%d.%m.%Y}"


def seite_uebersicht(pdf, fin, year, site):
    fig = plt.figure(figsize=(11.7, 8.3))
    fig.suptitle(S.T(f"Finsternisse {year} – Übersicht und Sichtbarkeit in {site}",
                     f"Eclipses {year} – overview and visibility from {site}"), fontsize=15, y=0.94)
    zeilen = []
    for f in fin:
        if f["art"] == "sofi":
            kenn = f"γ = {de(float(f['w'][0]), 4)}"
            if f["typ"] != "partiell":
                u = float(f['w'][1])
                kenn += f",  {S.T('Kernschatten', 'umbra') if u > 0 else S.T('Gegenschatten', 'antumbra')} {de(abs(u), 0)} km"
        else:
            kenn = S.T(f"Größe Kernschatten {de(float(f['w'][0]), 3)},  Halbschatten {de(float(f['w'][1]), 3)}",
                       f"umbral magnitude {de(float(f['w'][0]), 3)},  penumbral {de(float(f['w'][1]), 3)}")
        zeilen.append([S.datum(f["t"]), f"{f['t']:%H:%M} UTC",
                       (S.T("Sonne ", "Sun, ") if f["art"] == "sofi" else S.T("Mond ", "Moon, ")) + typ(f["typ"]),
                       kenn, sichtbar(f)])
    ax = fig.add_axes([0.04, 0.35, 0.92, 0.5])
    ax.axis("off")
    tb = ax.table(cellText=zeilen, colLabels=[S.T("Datum", "Date"), "Maximum", S.T("Art", "Type"),
                                              S.T("Kenngrößen (global)", "Parameters (global)"),
                                              S.T(f"in {site}", f"from {site}")],
                  loc="upper center", cellLoc="left", colLoc="left", colWidths=[0.10, 0.08, 0.13, 0.35, 0.34])
    tb.auto_set_font_size(False)
    tb.set_fontsize(9.5)
    tb.scale(1, 2.0)
    fig.text(0.05, 0.25,
             S.T(f"Geprüft: alle {SYZ.get('neumond', 0)} Neumonde und {SYZ.get('vollmond', 0)} Vollmonde des Jahres (Kegelmodell mit NAIF SPICE, DE442).\n"
                 "Mondschatten um 2 % vergrößert (Chauvenet); NASA/Espenak rechnet nach Danjon, die Größen weichen um wenige Hundertstel ab.\n"
                 "γ: kleinster Abstand der Schattenachse vom Erdmittelpunkt in Erdradien, positiv nördlich, negativ südlich\n"
                 "(wie bei NASA/Espenak). Zeiten am Standort in gesetzlicher Zeit.",
                 f"Checked: all {SYZ.get('neumond', 0)} new moons and {SYZ.get('vollmond', 0)} full moons of the year (cone model with NAIF SPICE, DE442).\n"
                 "Shadow enlarged by 2 % (Chauvenet); NASA/Espenak use Danjon's method, magnitudes differ by a few hundredths.\n"
                 "γ: least distance of the shadow axis from Earth's centre in Earth radii, positive north, negative south\n"
                 "(as NASA/Espenak). Times at the site in civil time."),
             fontsize=9.5, color="#333333", va="top")
    pdf.savefig(fig)
    plt.close(fig)


NE_DIR = None
HIMMEL = None                 # Ordner mit MOFI_*.png aus sky_eclipse.py (star-charter)
ORT = (10.14, 54.32)          # Laenge, Breite des Standorts (Kiel)


def _geo(name):
    import json, os
    pfad = os.path.join(NE_DIR, name)
    if not NE_DIR or not os.path.exists(pfad):
        return []
    with open(pfad, encoding="utf-8") as fh:
        return json.load(fh)["features"]


def _ringe(geom):
    t, c = geom["type"], geom["coordinates"]
    if t == "LineString":
        return [c]
    if t == "MultiLineString":
        return c
    if t == "Polygon":
        return c[:1]
    if t == "MultiPolygon":
        return [p[0] for p in c]
    return []


def hintergrund(ax):
    """Land, Kuesten, Staatsgrenzen aus Natural Earth (GeoJSON); fehlt der Ordner, bleibt die Karte leer"""
    from matplotlib.patches import Polygon as Poly
    for ft in _geo("ne_110m_land.geojson"):
        for r in _ringe(ft["geometry"]):
            ax.add_patch(Poly(r, closed=True, fc="#f3efe4", ec="none", zorder=0.5))
    for ft in _geo("ne_50m_admin_0_boundary_lines_land.geojson"):
        for r in _ringe(ft["geometry"]):
            ax.plot([q[0] for q in r], [q[1] for q in r], color="#b0a898", lw=0.4, zorder=0.7)
    for ft in _geo("ne_50m_coastline.geojson"):
        for r in _ringe(ft["geometry"]):
            ax.plot([q[0] for q in r], [q[1] for q in r], color="#5a6b7d", lw=0.5, zorder=0.8)


def _gitter(f):
    """Raster (1°) aus eclipse.c -> Laengen, Breiten, Groesse (NaN ausserhalb des Sichtbarkeitsgebiets),
    Minuten des Maximums nach P1 (NaN ausserhalb), stetige Randfunktion (> 0 = Finsternis sichtbar)."""
    lons = sorted({r[1] for r in f["raster"]})
    lats = sorted({r[2] for r in f["raster"]})
    il = {v: i for i, v in enumerate(lons)}
    ib = {v: i for i, v in enumerate(lats)}
    mag = np.full((len(lats), len(lons)), np.nan)
    rand = np.full((len(lats), len(lons)), -1.0)
    zeit = np.full((len(lats), len(lons)), np.nan)
    t0 = f["global_"].get("P1") or f["t"]
    for t, lo, la, m, _, rd in f["raster"]:
        rand[ib[la], il[lo]] = rd
        if m > 0:
            mag[ib[la], il[lo]] = m
        if t is not None and m > 0:
            zeit[ib[la], il[lo]] = (t - t0).total_seconds() / 60
    return np.array(lons), np.array(lats), mag, zeit, t0, rand


def _lesbar(texte, groesse=8):
    """Beschriftungen von Hoehenlinien mit hellem Hintergrund"""
    for t in texte:
        t.set_fontsize(groesse)
        t.set_bbox(dict(facecolor="white", edgecolor="none", alpha=0.85, pad=0.6))


def _grenzen(f):
    """Nord- und Suedgrenze der Zentralzone aus den Kernschatten-Umrissen (kern-Zeilen):
    je Zeitpunkt die beiden Umrisspunkte, die am weitesten quer zur Bahnrichtung liegen."""
    nach_t = {}
    for t, _, lo, la in f["kern"]:
        nach_t.setdefault(t, []).append((lo, la))
    zl = {z[0]: (z[1], z[2]) for z in f["zentral"]}
    zt = sorted(zl)
    links, rechts, umrisse = [], [], []
    for t in sorted(nach_t):
        p = np.array(nach_t[t])
        umrisse.append(p)
        if len(p) < 6:
            continue
        i = min(range(len(zt)), key=lambda k: abs((zt[k] - t).total_seconds()))
        a, b = zt[max(i - 1, 0)], zt[min(i + 1, len(zt) - 1)]
        c = math.cos(math.radians(zl[zt[i]][1]))
        d = np.array([(zl[b][0] - zl[a][0]) * c, zl[b][1] - zl[a][1]])
        if not d.any():
            continue
        n = np.array([-d[1], d[0]]) / np.hypot(*d)          # links der Bahnrichtung
        q = (p - p.mean(axis=0)) * [c, 1]
        s = q @ n
        links.append(p[s.argmax()])
        rechts.append(p[s.argmin()])
    return np.array(links), np.array(rechts), umrisse


def karte_umrisse(ax, f):
    """Partielle Zone (Groesse > 0 bei Sonne ueber dem Horizont), Linien gleicher Groesse,
    Isochronen des Maximums und Grenzen der Zentralzone."""
    if f["raster"]:
        lons, lats, mag, zeit, t0, rand = _gitter(f)
        # Grenze aus der stetigen Randfunktion: glatt auch an der Auf- und Untergangsgrenze
        ax.contourf(lons, lats, rand, levels=[0, 99], colors=["#fff3b0"], alpha=0.55, zorder=1.5)
        ax.contour(lons, lats, rand, levels=[0], colors="#1f2f8f", linewidths=1.4, zorder=3)
        cs = ax.contour(lons, lats, np.ma.masked_invalid(mag), levels=[0.2, 0.4, 0.6, 0.8], colors="#1f2f8f",
                        linewidths=0.7, zorder=3)
        _lesbar(ax.clabel(cs, fmt=lambda v: de(v, 1), inline=True, inline_spacing=4), 8)
        # Isochronen auf volle halbe Stunden UTC
        start = t0.replace(minute=0, second=0) + dt.timedelta(minutes=30)
        stufen, namen = [], {}
        t = start
        while t < (f["global_"].get("P4") or t0 + dt.timedelta(hours=8)):
            v = (t - t0).total_seconds() / 60
            stufen.append(v)
            namen[v] = f"{t:%H:%M}"
            t += dt.timedelta(minutes=30)
        if stufen and np.isfinite(zeit).any():
            ci = ax.contour(lons, lats, np.ma.masked_invalid(zeit), levels=stufen, colors="#555555",
                            linewidths=0.6, linestyles="--", zorder=3)
            _lesbar(ax.clabel(ci, fmt=lambda v: namen.get(v, ""), inline=True, inline_spacing=4), 7.5)
    if f["kern"]:
        links, rechts, umrisse = _grenzen(f)
        farbe = "#c00000" if f["typ"] in ("total", "hybrid") else "#e08000"
        for p in umrisse:
            if len(p) >= 3:
                ax.fill(p[:, 0], p[:, 1], color=farbe, alpha=0.35, lw=0, zorder=2)
        for g in (links, rechts):
            if len(g):
                ax.plot(g[:, 0], g[:, 1], color=farbe, lw=0.9, zorder=3.5)


def kontakt_tabelle(fig, rect, f, site):
    """Exakte Kontaktzeiten (skontakt) fuer den Standort und den Ort der groessten Finsternis."""
    ax = fig.add_axes(rect)
    ax.axis("off")
    kopf = S.T(["Ort", "1. Kontakt", "2. Kontakt", "Maximum", "3. Kontakt", "4. Kontakt", "Größe", "Bedeckung", "Dauer"],
               ["Location", "1st contact", "2nd contact", "Maximum", "3rd contact", "4th contact", "Magnitude",
                "Obscuration", "Duration"])
    zeilen = []
    for name, o in f["orte"].items():
        k = o["k"]
        if not k:
            continue
        lab = site if name != "GROESSTE" else f"{S.T('größte Finsternis', 'greatest eclipse')}\n({de(abs(o['lat']), 1)}° {'N' if o['lat'] >= 0 else 'S'}, " \
                                         f"{de(abs(o['lon']), 1)}° {S.richtung('O') if o['lon'] >= 0 else 'W'})"
        z = [lab]
        for c in ("C1", "C2", "MAX", "C3", "C4"):
            if c in k:
                t, h = k[c][0], k[c][1]
                s = f"{t:%H:%M:%S} UTC"
                if name == site:
                    s += f"\n{oz(t, '%H:%M:%S')}"
                z.append(s + f"\nh = {de(h, 0)}°")
            else:
                z.append("–")
        m = k.get("MAX")
        z += [de(m[3], 3) if m else "–", f"{de(100 * m[4], 1)} %" if m else "–"]
        if m and m[1] <= 0:                     # Maximum mit Sonne unter dem Horizont: nicht zu sehen
            z[0] += "\n" + S.T("(Sonne beim Maximum\nunter dem Horizont)", "(Sun below the horizon\nat maximum)")
        if "C2" in k and "C3" in k:
            d = (k["C3"][0] - k["C2"][0]).total_seconds()
            z.append(f"{int(d // 60)} min {int(round(d % 60))} s")
        else:
            z.append("–")
        zeilen.append(z)
    if not zeilen:
        return
    tb = ax.table(cellText=zeilen, colLabels=kopf, loc="center", cellLoc="center",
                  colWidths=[0.2] + [0.11] * 5 + [0.07, 0.08, 0.1])
    tb.auto_set_font_size(False)
    tb.set_fontsize(7.5)
    tb.scale(1, 3.0)
    for (r, c), cell in tb.get_celld().items():
        cell.set_edgecolor("#bbbbbb")
        if r == 0:
            cell.set_facecolor("#e8ecf4")


def seite_sonne(pdf, f, site):
    fig = plt.figure(figsize=(16.5, 11.7))
    fig.suptitle(titel(f) + f"   (Maximum {f['t']:%H:%M} UTC, γ = {de(float(f['w'][0]), 4)})", fontsize=15, y=0.95)

    # Karte: Plattkarte mit Natural Earth; Ausschnitt = Gebiet, in dem die Finsternis zu sehen ist
    ax = fig.add_axes([0.04, 0.25, 0.56, 0.63])
    ax.set_facecolor("#d8e6f3")
    hintergrund(ax)
    sicht = [r for r in f["raster"] if r[3] > 0]
    if sicht:
        # zusammenhaengender Laengenbereich um die groesste Finsternis (Stuecke jenseits der Datumsgrenze weglassen)
        ul = sorted({r[1] for r in sicht})
        laeufe = [[ul[0]]]
        for a in ul[1:]:
            if a - laeufe[-1][-1] > 2.5:
                laeufe.append([])
            laeufe[-1].append(a)
        g = f["orte"].get("GROESSTE")
        ref = g["lon"] if g else max(sicht, key=lambda r: r[3])[1]
        lauf = min(laeufe, key=lambda l: 0 if l[0] - 2 <= ref <= l[-1] + 2 else min(abs(ref - l[0]), abs(ref - l[-1])) + 1)
        sicht = [r for r in sicht if lauf[0] <= r[1] <= lauf[-1]]
    lo = [r[1] for r in sicht] or [z[1] for z in f["zentral"]] or [-180, 180]
    la = [r[2] for r in sicht] or [z[2] for z in f["zentral"]] or [-90, 90]
    x0, x1 = max(-180, min(lo) - 4), min(180, max(lo) + 4)
    y0, y1 = max(-90, min(la) - 4), min(90, max(la) + 4)
    karte_umrisse(ax, f)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.set_xticks(range(-180, 181, 15))
    ax.set_yticks(range(-90, 91, 15))
    ax.set_xbound(x0, x1)
    ax.set_ybound(y0, y1)
    ax.grid(True, color="white", lw=0.6, alpha=0.7)
    ax.set_xlabel(S.T("geogr. Länge [°]", "Longitude [°]"))
    ax.set_ylabel(S.T("geogr. Breite [°]", "Latitude [°]"))
    if f["zentral"]:
        lon = [z[1] for z in f["zentral"]]
        lat = [z[2] for z in f["zentral"]]
        seg_x, seg_y = [[lon[0]]], [[lat[0]]]
        for a, b, c in zip(lon[1:], lat[1:], lon[:-1]):
            if abs(a - c) > 180:
                seg_x.append([]); seg_y.append([])
            seg_x[-1].append(a); seg_y[-1].append(b)
        for xs, ys in zip(seg_x, seg_y):
            ax.plot(xs, ys, color="#c00000" if f["typ"] in ("total", "hybrid") else "#e08000", lw=2.5)
        for z in f["zentral"]:
            if z[0].minute % 30 == 0 and z[0].second < 60:
                ax.plot(z[1], z[2], "o", color="black", ms=3)
                ax.annotate(f"{z[0]:%H:%M}", (z[1], z[2]), xytext=(5, 5), textcoords="offset points", fontsize=8,
                            zorder=6, bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=0.6))
        gm = min(f["zentral"], key=lambda z: abs((z[0] - f["t"]).total_seconds()))
        ax.plot(gm[1], gm[2], "*", color="black", ms=14)
        ax.annotate(S.T("größte Finsternis", "greatest eclipse"), (gm[1], gm[2]), xytext=(-12, -22), textcoords="offset points", fontsize=8.5,
                    ha="right", zorder=6, weight="bold",
                    bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=0.6))
    ax.plot(*ORT, "s", color="#1f2f8f", ms=7)
    ax.annotate(site, ORT, xytext=(6, 4), textcoords="offset points", fontsize=8, color="#1f2f8f")
    ax.set_title(S.T(f"Zone {typ(f['typ'])} (rot), Linien gleicher Größe (blau), Uhrzeit des Maximums in UTC "
                     f"(grau gestrichelt) · Küsten: Natural Earth",
                     f"{typ(f['typ']).capitalize()} zone (red), lines of equal magnitude (blue), time of maximum "
                     f"in UTC (grey dashed) · coastlines: Natural Earth"), fontsize=9.5)
    kontakt_tabelle(fig, [0.04, 0.02, 0.56, 0.15], f, site)

    # Standort
    lok = f["lokal"]
    if not any(x[3] > 0 for x in lok):     # Sonne die ganze Zeit unter dem Horizont: Mond "durch die Erde"
        lok = []
    if not lok:
        fig.text(0.7, 0.5, S.T(f"in {site} nicht sichtbar", f"not visible from {site}"), fontsize=14)
    else:
        a2 = fig.add_axes([0.67, 0.45, 0.30, 0.41])
        rs = lok[0][7]
        a2.add_patch(Circle((0, 0), rs, color="#ffcc33", zorder=1))
        hell = [x for x in lok if x[3] > 0]           # nur sichtbare Zeitpunkte (Sonne ueber dem Horizont)
        for x in hell:
            t = x[0]
            if t.minute % 20 == 0:
                a2.add_patch(Circle((x[5], x[6]), x[8], fc="none", ec="#2d3a5a", lw=0.8, alpha=0.8, zorder=2))
                a2.annotate(oz(t, "%H:%M").split()[0], (x[5], x[6]), ha="center", va="center", fontsize=7,
                            color="#2d3a5a")
        m = max(hell, key=lambda x: x[2])
        a2.add_patch(Circle((m[5], m[6]), m[8], color="#1c2438", alpha=0.85, zorder=3))
        a2.set_xlim(-1.2, 1.2)               # dx > 0: groesserer Azimut = westlich (Blick nach Sueden)
        a2.set_ylim(-1.0, 1.0)
        a2.set_aspect("equal")
        a2.set_xticks([-1, -0.5, 0, 0.5, 1])
        a2.set_yticks([-1, -0.5, 0, 0.5, 1])
        a2.xaxis.set_major_formatter(FuncFormatter(lambda v, _: de(v, 1)))
        a2.yaxis.set_major_formatter(FuncFormatter(lambda v, _: de(v, 1)))
        a2.set_xlabel(S.T("← Osten     Azimut-Richtung [°]     Westen →", "← East     azimuth direction [°]     West →"))
        a2.set_ylabel(S.T("Richtung Höhe [°]", "altitude direction [°]"))
        a2.set_title(S.T(f"Blick von {site}: Mond relativ zur Sonne, alle 20 min ({ortszeit(m[0])[1]}), dunkel = Maximum",
                         f"View from {site}: Moon relative to Sun, every 20 min ({ortszeit(m[0])[1]}), dark = maximum"),
                     fontsize=10)
        a2.grid(True, alpha=0.3)

        a3 = fig.add_axes([0.64, 0.12, 0.33, 0.25])
        xs = [mdates.date2num(ortszeit(x[0])[0]) for x in lok]
        a3.fill_between(xs, [100 * x[2] for x in lok], color="#1c2438", alpha=0.7, label=S.T("Bedeckung [%]", "Obscuration [%]"))
        a3.plot(xs, [100 * x[1] for x in lok], color="#c00000", lw=1.2, label=S.T("Größe [%]", "Magnitude [%]"))
        a3.set_ylabel("%")
        a3.set_ylim(0, max(5, 130 * max(x[1] for x in lok)))
        a4 = a3.twinx()
        a4.plot(xs, [x[3] for x in lok], color="#e08000", ls="--", label=S.T("Sonnenhöhe [°]", "Sun altitude [°]"))
        unter = [x3 for x3, x in zip(xs, lok) if x[3] <= 0]
        if unter:
            a3.axvspan(min(unter), max(unter), color="0.85", zorder=0,
                       label=S.T("Sonne unter dem Horizont", "Sun below the horizon"))
        a4.set_ylabel(S.T("Sonnenhöhe [°]", "Sun altitude [°]"))
        a3.xaxis.set_major_locator(mdates.MinuteLocator(byminute=[0, 15, 30, 45]))
        a3.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
        a3.set_xlabel(ortszeit(lok[0][0])[1])
        a3.grid(True, alpha=0.3)
        h1, l1 = a3.get_legend_handles_labels()
        h2, l2 = a4.get_legend_handles_labels()
        a3.legend(h1 + h2, l1 + l2, fontsize=8, loc="upper left")
        k = next((o["k"] for n, o in f["orte"].items() if n != "GROESSTE"), {})
        if {"C1", "MAX", "C4"} <= set(k) and min(k[c][1] for c in ("C1", "MAX", "C4")) <= 0:
            auf = k["C1"][1] <= 0                       # Sonne geht waehrend der Finsternis auf bzw. unter
            fig.text(0.64, 0.025,
                     S.T(f"{site}: Sonne geht während der Finsternis {'auf' if auf else 'unter'}\n"
                         f"(Kontakte {oz(k['C1'][0], '%H:%M')} – {oz(k['C4'][0], '%H:%M')}, Sonne {de(k['C1'][1], 0)}° … "
                         f"{de(k['C4'][1], 0)}°)\nsichtbar: {sichtbar(f)}",
                         f"{site}: the Sun {'rises' if auf else 'sets'} during the eclipse\n"
                         f"(contacts {oz(k['C1'][0], '%H:%M')} – {oz(k['C4'][0], '%H:%M')}, Sun {de(k['C1'][1], 0)}° … "
                         f"{de(k['C4'][1], 0)}°)\nvisible: {sichtbar(f)}"), fontsize=9)
        elif {"C1", "MAX", "C4"} <= set(k):
            fig.text(0.64, 0.025,
                     S.T(f"{site}: Beginn {oz(k['C1'][0], '%H:%M:%S')}, Maximum {oz(k['MAX'][0], '%H:%M:%S')}, "
                         f"Ende {oz(k['C4'][0], '%H:%M:%S')}\n"
                         f"maximal {de(100 * k['MAX'][4], 1)} % der Sonnenfläche bedeckt (Größe {de(k['MAX'][3], 3)}), "
                         f"Sonne {de(k['MAX'][1], 0)}° hoch",
                         f"{site}: begins {oz(k['C1'][0], '%H:%M:%S')}, maximum {oz(k['MAX'][0], '%H:%M:%S')}, "
                         f"ends {oz(k['C4'][0], '%H:%M:%S')}\n"
                         f"up to {de(100 * k['MAX'][4], 1)} % of the Sun's disc covered (magnitude {de(k['MAX'][3], 3)}), "
                         f"Sun {de(k['MAX'][1], 0)}° high"), fontsize=9)
    fig.text(0.97, 0.01, "NAIF SPICE, DE442", ha="right", fontsize=7,
             color="#777777")
    pdf.savefig(fig)
    plt.close(fig)


def seite_mond(pdf, f, site):
    fig = plt.figure(figsize=(16.5, 11.7))
    fig.suptitle(titel(f) + S.T(f"   (Maximum {f['t']:%H:%M} UTC, Größe Halbschatten {de(float(f['w'][1]), 3)})",
                                f"   (Maximum {f['t']:%H:%M} UTC, penumbral magnitude {de(float(f['w'][1]), 3)})"),
                 fontsize=15, y=0.95)
    ax = fig.add_axes([0.04, 0.1, 0.55, 0.78])
    b = f["bahn"]
    png = pathlib.Path(S.endung(HIMMEL / f"MOFI_{f['t']:%Y%m%d}.png")) if HIMMEL else None   # _EN: englische Karte
    if png and png.exists():
        # eine Grafik je Mondfinsternis: Mondbahn durch den Erdschatten vor den Sternen (star-charter)
        ax.set_position([0.01, 0.23, 0.98, 0.68])   # Karte gross, Kontakte darunter
        ax.imshow(plt.imread(str(png)), interpolation="none")   # Bild unveraendert ins PDF
        ax.axis("off")
        b = []
    if b:                                   # ohne star-charter: eigenes Schattendiagramm
        _schattendiagramm(ax, f, b, min(b, key=lambda x: abs((x[0] - f["t"]).total_seconds())))
    _kontakte_mond(fig, f, site, unten=not b)
    pdf.savefig(fig)
    plt.close(fig)


def _schattendiagramm(ax, f, b, mid):
    f1, f2, sm = mid[3], mid[4], mid[5]
    ax.add_patch(Circle((0, 0), f1, color="#c8c8d8", zorder=0))
    ax.add_patch(Circle((0, 0), f2, color="#6a5a6a", zorder=1))
    ax.plot([x[1] for x in b], [x[2] for x in b], color="#555555", lw=0.8, zorder=2)
    for k in ORDNUNG:
        if k not in f["kontakte"]:
            continue
        t = f["kontakte"][k][0]
        x = min(b, key=lambda q: abs((q[0] - t).total_seconds()))
        ax.add_patch(Circle((x[1], x[2]), sm, fc="#f4e7a6" if k != "MAX" else "#e8c860", ec="#7a6a30",
                            lw=0.8, alpha=0.9, zorder=3))
        ax.annotate(f"{k}\n{oz(t)}", (x[1], x[2] - sm), ha="center", va="top", fontsize=8, zorder=4)
    lim = f1 + 2.5 * sm
    ax.set_xlim(lim, -lim)                 # Osten links (Blick an den Himmel)
    ax.set_ylim(-lim, lim)
    ax.set_aspect("equal")
    ax.set_xlabel(S.T("← Osten     Abstand von der Schattenmitte [°]     Westen →",
                      "← East     distance from shadow centre [°]     West →"))
    ax.set_ylabel(S.T("Norden ↑ [°]", "North ↑ [°]"))
    ax.grid(True, alpha=0.25)
    ax.set_title(S.T("Mondbahn durch Halb- und Kernschatten (geozentrisch, äquatorial ausgerichtet)",
                     "Moon's path through penumbra and umbra (geocentric, equatorial orientation)"), fontsize=10)


def _kontakte_mond(fig, f, site, unten=False):
    zeilen = []
    for k in ORDNUNG:
        if k in f["kontakte"]:
            t, h, az = f["kontakte"][k]
            l, z = ortszeit(t)
            zeilen.append([k, S.T(*KONTAKT[k]), f"{t:%H:%M:%S}",
                           S.T(oz(t, "%d.%m. %H:%M"), f"{S.datum(l, False)} {l:%H:%M} {z}"), f"{de(h, 1)}°",
                           f"{de(az, 0)}°"])
    a2 = fig.add_axes([0.06, 0.01, 0.52, 0.2] if unten else [0.62, 0.5, 0.36, 0.36])
    a2.axis("off")
    tb = a2.table(cellText=zeilen, colLabels=["", S.T("Kontakt", "Contact"), "UTC", S.T("Ortszeit", "Local time"),
                                              S.T("Mondhöhe", "Moon alt."), S.T("Azimut", "Azimuth")],
                  loc="upper center", cellLoc="left", colWidths=[0.07, 0.27, 0.13, 0.27, 0.13, 0.11])
    tb.auto_set_font_size(False)
    tb.set_fontsize(10)
    tb.scale(1, 1.8)
    a2.set_title(S.T(f"Kontakte und Mond in {site}", f"Contacts and Moon at {site}"), fontsize=11)
    tx, ty = (0.62, 0.17) if unten else (0.62, 0.42)
    fig.text(tx, ty, f"{site}: {sichtbar(f)}", fontsize=11)
    neg = float(f['w'][0]) < 0
    fig.text(tx, ty - 0.04, S.T(f"Größe Kernschatten {de(float(f['w'][0]), 3)}"
                                + (" (negativ: Mond streift den Kernschatten nicht)" if neg else ""),
                                f"Umbral magnitude {de(float(f['w'][0]), 3)}"
                                + (" (negative: Moon misses the umbra)" if neg else "")),
             fontsize=9, color="#333333")
    fig.text(0.97, 0.01, "NAIF SPICE, DE442", ha="right", fontsize=7,
             color="#777777")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("csv")
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--site", default="STW Kiel")
    p.add_argument("--ne", default=None, help="Ordner mit Natural-Earth-GeoJSON (Kuesten, Land, Grenzen)")
    p.add_argument("--himmel", default=None, help="Ordner mit den PNGs aus sky_eclipse.py (star-charter)")
    p.add_argument("--lang", choices=["de", "en"], default=None, help="Sprache (Standard: AYEAR_LANG oder de)")
    a = p.parse_args()
    S.setze(a.lang)
    global NE_DIR, HIMMEL
    NE_DIR = a.ne
    HIMMEL = pathlib.Path(a.himmel) if a.himmel else None
    fin = lese(a.csv)
    with PdfPages(a.out) as pdf:
        seite_uebersicht(pdf, fin, a.year, a.site)
        for f in fin:                       # eine Seite je Finsternis
            (seite_sonne if f["art"] == "sofi" else seite_mond)(pdf, f, a.site)
    print(S.T("geschrieben:", "written:"), a.out, S.T(f"({1 + len(fin)} Seiten)", f"({1 + len(fin)} pages)"))



if __name__ == "__main__":
    main()
