#!/usr/bin/env python3
"""
occult_karten.py <OCCULT_<SITE>_<JAHR>.csv> <AUSGABE.kml> [--km 300] [--lang de|en]

Bedeckungszonen der Sternbedeckungen durch Planeten aus den pk-Zeilen von occult.c
(Gitter: Welt 2 Grad, Norddeutschland/Daenemark 0,2 Grad; je Punkt Mitte der Bedeckung, Hoehe von Planet und Sonne).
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
from plot_occult import PLANETEN, de, lokal, objname, parse, sicht  # noqa: E402
from plot_asteroids import KIEL, STAEDTE, VERSATZ, kreis, km_ab, ort, richtung  # noqa: E402

FEIN = (2.0, 20.0, 49.5, 59.0)      # Ausschnitt des feinen Gitters (lon0, lon1, lat0, lat1)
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
                                        v=float(r[4]) if r[4] else None, art=r[0], punkte=[],
                                        t1=parse(r[5]) if r[0] == "bed" else None,
                                        t2=parse(r[6]) if r[0] == "bed" else None)
            elif r[0] == "pk":
                reihen.append(r)
    for r in reihen:
        e = ev.get((r[1], r[2]))
        if e is None:
            continue
        lo, la = float(r[5]), float(r[6])
        q = dict(gitter=r[4], lon=lo, lat=la, t=parse(r[7]), hk=float(r[8]), hs=float(r[9]))
        q["ok"] = sicht(q["hk"], q["hs"], e["v"], e["planet"]) is not None
        q["d"] = km_ab(KIEL[0], KIEL[1], lo, la)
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
    if e["bester"]:
        b = e["bester"]
        wo = (S.T("in Kiel", "in Kiel") if b["d"] < 15 else
              S.T(f"{de(b['d'], 0)} km {richtung(b['lon'], b['lat'])} von Kiel",
                  f"{de(b['d'], 0)} km {richtung(b['lon'], b['lat'])} of Kiel"))
        return S.T(f"beobachtbar {wo}: {p} {de(b['hk'], 0)}° hoch, Sonne {de(b['hs'], 0)}°",
                   f"observable {wo}: {p} {de(b['hk'], 0)}° high, Sun {de(b['hs'], 0)}°"), True
    if im:
        hk = max(q["hk"] for q in im)
        hs = min(q["hs"] for q in im)
        if hk < 5:
            txt = S.T(f"Zone im Umkreis, aber {p} höchstens {de(hk, 0)}° hoch",
                      f"zone within the radius, but {p} at most {de(hk, 0)}° high")
        else:
            txt = S.T(f"Zone im Umkreis, aber Taghimmel (Sonne ≥ {de(hs, 0)}°)",
                      f"zone within the radius, but daylight (Sun ≥ {de(hs, 0)}°)")
    else:
        txt = S.T(f"Zone erreicht den Umkreis von {de(radius, 0)} km nicht",
                  f"zone does not reach the {de(radius, 0)} km radius")
    if welt_ok:
        b = e["bester_welt"]
        txt += S.T(f"; beobachtbar am nächsten {de(b['d'], 0)} km {richtung(b['lon'], b['lat'])} von Kiel "
                   f"({ort_txt(b)})",
                   f"; nearest observable {de(b['d'], 0)} km {richtung(b['lon'], b['lat'])} of Kiel ({ort_txt(b)})")
    else:
        txt += S.T("; nirgends bei dunklem Himmel", "; nowhere against a dark sky")
    return txt, False


def ort_txt(q):
    """geographische Lage als Text, z. B. 35° S, 150° O"""
    la = f"{de(abs(q['lat']), 0)}° {S.T('N', 'N') if q['lat'] >= 0 else 'S'}"
    lo = f"{de(abs(q['lon']), 0)}° {S.T('O', 'E') if q['lon'] >= 0 else 'W'}"
    return f"{la}, {lo}"


def streifen(punkte, w):
    """benachbarte Gitterzellen gleicher Klasse je Breitenreihe zu Rechtecken zusammenfassen"""
    reihen = {}
    for q in punkte:
        reihen.setdefault(round(q["lat"], 2), []).append(q)
    out = []
    for la, rq in sorted(reihen.items()):
        rq.sort(key=lambda q: q["lon"])
        lauf = None
        for q in rq:
            if lauf and q["ok"] == lauf[2] and abs(q["lon"] - lauf[1] - w) < w / 4:
                lauf[1] = q["lon"]
            else:
                if lauf:
                    out.append(tuple(lauf) + (la,))
                lauf = [q["lon"], q["lon"], q["ok"]]
        if lauf:
            out.append(tuple(lauf) + (la,))
    # (lon_links, lon_rechts, ok, lat) als Zellraender
    return [(a - w / 2, b + w / 2, ok, la - w / 2, la + w / 2) for a, b, ok, la in out]


def isochronen(e):
    """Linien gleicher Bedeckungsmitte im feinen Gitter: [(Ortszeit-Text, [Segment, ...]), ...]"""
    import numpy as np
    import matplotlib.pyplot as plt
    fein = [q for q in e["punkte"] if q["gitter"] == "f"]
    if len(fein) < 4:
        return []
    lons = np.round(np.arange(FEIN[0], FEIN[1] + 1e-6, W["f"]), 2)
    lats = np.round(np.arange(FEIN[2], FEIN[3] + 1e-6, W["f"]), 2)
    t0 = e["t"]
    z = np.full((len(lats), len(lons)), np.nan)
    ix = {v: i for i, v in enumerate(lons)}
    iy = {v: i for i, v in enumerate(lats)}
    for q in fein:
        i, j = iy.get(round(q["lat"], 2)), ix.get(round(q["lon"], 2))
        if i is not None and j is not None:
            z[i, j] = (q["t"] - t0).total_seconds() / 60.0
    if np.all(np.isnan(z)):
        return []
    lo, hi = np.nanmin(z), np.nanmax(z)
    schritt = next(s for s in (1, 2, 5, 10, 15, 30, 60) if (hi - lo) / s <= 8)
    # volle Minuten der Ortszeit
    m0 = t0.minute + t0.second / 60
    stufen = [x - m0 for x in range(int(math.floor((lo + m0) / schritt) * schritt),
                                    int(math.ceil((hi + m0) / schritt) * schritt) + 1, schritt)]
    if len(stufen) < 1:
        return []
    fig = plt.figure()
    cs = fig.add_subplot().contour(lons, lats, np.ma.masked_invalid(z), levels=sorted(set(stufen)))
    out = []
    import datetime as dt
    for lev, segs in zip(cs.levels, cs.allsegs):
        segs = [s for s in segs if len(s) > 1]
        if segs:
            lt, zn = lokal(t0 + dt.timedelta(minutes=float(lev)))
            out.append((f"{lt:%H:%M} {S.zone_name(zn)}", segs))
    plt.close(fig)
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


def titel(e):
    lt, zn = lokal(e["t"])
    p = objname(e["k"])
    v = f" ({de(e['v'])} mag)" if e["v"] is not None else ""
    return S.T(f"{p} bedeckt {e['obj']}{v} am {S.datum(lt)} gegen {lt:%H:%M} {S.zone_name(zn)}",
               f"{p} occults {e['obj']}{v} on {S.datum(lt)} at about {lt:%H:%M} {S.zone_name(zn)}")


def seite_karte(pdf, e, radius, site):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.suptitle(titel(e), fontsize=14)
    gruen, grau = "#2ca02c", "#999999"
    # Umkreis, feines Gitter
    ax = fig.add_axes([0.04, 0.07, 0.58, 0.84])
    kueste(ax, (-5, 30, 44, 64))
    fein = [q for q in e["punkte"] if q["gitter"] == "f"]
    for a, b, ok, la0, la1 in streifen(fein, W["f"]):
        ax.add_patch(Rectangle((a, la0), b - a, la1 - la0, color=gruen if ok else grau, alpha=0.35, lw=0, zorder=2))
    for txt, segs in isochronen(e):
        for s in segs:
            ax.plot(s[:, 0], s[:, 1], color="#7a4b00", lw=0.8, zorder=3)
        s = max(segs, key=len)
        m = s[len(s) // 2]
        ax.annotate(txt, (m[0], m[1]), fontsize=7.5, color="#7a4b00", ha="center", va="center", zorder=6,
                    bbox=dict(facecolor="white", edgecolor="none", alpha=0.8, pad=0.4))
    k = kreis(*KIEL, radius)
    ax.plot([p[0] for p in k], [p[1] for p in k], color="#1f2f8f", lw=1.0, ls=":", zorder=3)
    for n, lo, la in STAEDTE:
        ax.plot(lo, la, "s" if n == "Kiel" else "o", ms=5 if n == "Kiel" else 3, color="#1f2f8f", zorder=5)
        ax.annotate(ort(n), (lo, la), xytext=VERSATZ.get(n, (4, -9)), textcoords="offset points", fontsize=7.5,
                    color="#1f2f8f", zorder=6, ha="right" if VERSATZ.get(n, (4, 0))[0] < 0 else "left",
                    bbox=dict(facecolor="white", edgecolor="none", alpha=0.6, pad=0.3))
    b = e.get("bester_welt")
    if b and FEIN[0] <= b["lon"] <= FEIN[1] and FEIN[2] <= b["lat"] <= FEIN[3]:
        ax.plot(b["lon"], b["lat"], "*", ms=14, color="#d62728", zorder=7)
    ax.set_xlim(FEIN[0], FEIN[1])
    ax.set_ylim(FEIN[2], FEIN[3])
    ax.set_aspect(1 / math.cos(math.radians(54.3)))
    ax.grid(True, alpha=0.3)
    ax.set_xlabel(S.T("geogr. Länge [°]", "longitude [°]"))
    ax.set_ylabel(S.T("geogr. Breite [°]", "latitude [°]"))
    ax.set_title(S.T(f"Bedeckungszone: grün beobachtbar, grau bedeckt, aber Tag oder {objname(e['k'])} zu tief;\n"
                     f"braun: Mitte der Bedeckung; gepunktet: {de(radius, 0)} km um {site}",
                     f"Occultation zone: green observable, grey occulted but daylight or {objname(e['k'])} too low;\n"
                     f"brown: mid-occultation; dotted: {de(radius, 0)} km around {site}"), fontsize=8.5)
    # Weltkarte, grobes Gitter
    aw = fig.add_axes([0.66, 0.55, 0.32, 0.32])
    kueste(aw, grenzen=False)
    for a, b, ok, la0, la1 in streifen([q for q in e["punkte"] if q["gitter"] == "g"], W["g"]):
        aw.add_patch(Rectangle((a, la0), b - a, la1 - la0, color=gruen if ok else grau, alpha=0.45, lw=0, zorder=2))
    aw.plot(*KIEL, "s", ms=4, color="#1f2f8f", zorder=5)
    if e.get("bester_welt"):
        aw.plot(e["bester_welt"]["lon"], e["bester_welt"]["lat"], "*", ms=10, color="#d62728", zorder=6)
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
           + (f", V = {de(e['v'])} mag" if e["v"] is not None else "")]
    if e["art"] == "bed" and e["t1"]:
        l1, z1 = lokal(e["t1"])
        l2, _ = lokal(e["t2"])
        txt.append(S.T(f"in Kiel: Eintritt {l1:%H:%M:%S}, Austritt {l2:%H:%M:%S} {S.zone_name(z1)}",
                       f"in Kiel: disappearance {l1:%H:%M:%S}, reappearance {l2:%H:%M:%S} {S.zone_name(z1)}"))
    txt += ["", S.T("Bewertung:", "Assessment:")] + textwrap.wrap(e["bewertung"], 46)
    if e.get("bester_welt"):
        b = e["bester_welt"]
        tl, z2 = lokal(b["t"])
        txt += ["", S.T("Nächster Beobachtungsort (roter Stern):", "Nearest observing site (red star):"),
                f"   {ort_txt(b)}",
                S.T(f"   Mitte der Bedeckung {tl:%H:%M} {S.zone_name(z2)} ({b['t']:%H:%M} UTC)",
                    f"   mid-occultation {tl:%H:%M} {S.zone_name(z2)} ({b['t']:%H:%M} UTC)"),
                S.T(f"   {objname(e['k'])} {de(b['hk'], 0)}° hoch, Sonne {de(b['hs'], 0)}°",
                    f"   {objname(e['k'])} {de(b['hk'], 0)}° high, Sun {de(b['hs'], 0)}°")]
    zeilen = []
    for z in txt:
        zeilen += textwrap.wrap(z, 46, subsequent_indent="   ") or [""]
    fig.text(0.66, 0.47, "\n".join(zeilen), fontsize=9.5, va="top", linespacing=1.45)
    hinweis = S.T("Gitter 0,2° (Karte links) bzw. 2° (Weltkarte); je Ort die Mitte der Bedeckung. Ein- und Austritt "
                  "liegen je nach Planetengröße Sekunden bis über eine Stunde auseinander. Rechnung: NAIF SPICE DE442, "
                  "Hipparcos, Erdrotation IAU 1976/1980.",
                  "Grid 0.2° (left map) or 2° (world map); for each place the mid-occultation time. Disappearance and "
                  "reappearance are seconds to over an hour apart, depending on the planet's size. Computation: NAIF "
                  "SPICE DE442, Hipparcos, Earth rotation IAU 1976/1980.")
    fig.text(0.66, 0.08, "\n".join(textwrap.wrap(hinweis, 60)), fontsize=8, va="bottom", color="#444444")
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


def kml_ereignis(e):
    lt, zn = lokal(e["t"])
    kopf = escape(titel(e)) + "<br/>" + escape(e["bewertung"])
    if e["art"] == "bed" and e["t1"]:
        l1, z1 = lokal(e["t1"])
        l2, _ = lokal(e["t2"])
        kopf += "<br/>" + S.T(f"in Kiel: Eintritt {l1:%H:%M:%S}, Austritt {l2:%H:%M:%S} {S.zone_name(z1)}",
                              f"in Kiel: disappearance {l1:%H:%M:%S}, reappearance {l2:%H:%M:%S} {S.zone_name(z1)}")
    name = f"{S.datum(lt)} {lt:%H:%M} {S.zone_name(zn)} · {objname(e['k'])} {S.T('bedeckt', 'occults')} {e['obj']}"
    out = [f"<Folder><name>{escape(name)}</name><description><![CDATA[{kopf}]]></description>"]
    # Weltgitter 2 Grad ohne die Zellen, die das feine Gitter um den Standort ganz abdeckt; dazu das feine Gitter
    fein = bool([q for q in e["punkte"] if q["gitter"] == "f"])
    grob = [q for q in e["punkte"] if q["gitter"] == "g"
            and not (fein and FEIN[0] + 1 <= q["lon"] <= FEIN[1] - 1 and FEIN[2] + 1 <= q["lat"] <= FEIN[3] - 1)]
    for gitter, pts in (("g", grob), ("f", [q for q in e["punkte"] if q["gitter"] == "f"])):
        for a, b, ok, la0, la1 in streifen(pts, W[gitter]):
            nb = (S.T("beobachtbar", "observable") if ok
                  else S.T("bedeckt, aber Tag/Planet zu tief", "occulted, but daylight/planet too low"))
            ring = [(a, la0), (b, la0), (b, la1), (a, la1), (a, la0)]
            out.append(f"<Placemark><name>{nb}</name><styleUrl>#{'band_ok' if ok else 'band_nein'}</styleUrl>"
                       f"<Polygon><outerBoundaryIs><LinearRing><coordinates>{coords(ring)}</coordinates>"
                       "</LinearRing></outerBoundaryIs></Polygon></Placemark>")
    for txt, segs in isochronen(e):
        for s in segs:
            out.append(f"<Placemark><name>{escape(txt)}</name><description>"
                       f"{escape(S.T('Mitte der Bedeckung', 'Mid-occultation'))} {escape(txt)}</description>"
                       f"<styleUrl>#zeit</styleUrl><LineString><tessellate>1</tessellate><coordinates>"
                       f"{coords([(x, y) for x, y in s])}</coordinates></LineString></Placemark>")
    if e.get("bester_welt"):
        b = e["bester_welt"]
        tl, z2 = lokal(b["t"])
        out.append(f"<Placemark><name>{escape(S.T('Nächster Beobachtungsort', 'Nearest observing site'))}</name>"
                   f"<description><![CDATA[{ort_txt(b)}, {de(b['d'], 0)} km "
                   + S.T(f"{richtung(b['lon'], b['lat'])} von Kiel", f"{richtung(b['lon'], b['lat'])} of Kiel")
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
    titel_doc = S.T(f"Sternbedeckungen durch Planeten {jahr}, weltweit (fein um Kiel)",
                    f"Occultations by planets {jahr}, worldwide (detailed around Kiel)")
    k = ['<?xml version="1.0" encoding="UTF-8"?>', '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
         f"<name>{escape(titel_doc)}</name>",
         "<description>" + escape(S.T(
             "Bedeckungszonen aus NAIF SPICE (DE442) und Hipparcos-Sternörtern: weltweit im 2°-Gitter, um Kiel "
             "(2–20° O, 49,5–59° N) im 0,2°-Gitter. Grün: Planet mindestens 5° hoch und Sonne tief genug für die "
             "Helligkeit des Sterns. Linien: Mitte der Bedeckung in deutscher Zeit (MEZ/MESZ). Roter Stern: "
             "nächster Ort zu Kiel, an dem die Bedeckung beobachtbar ist.",
             "Occultation zones from NAIF SPICE (DE442) and Hipparcos star positions: worldwide on a 2° grid, "
             "around Kiel (2–20° E, 49.5–59° N) on a 0.2° grid. Green: planet at least 5° high and Sun low enough "
             "for the star's brightness. Lines: mid-occultation in German local time (CET/CEST). Red star: "
             "nearest place to Kiel where the occultation is observable.")) + "</description>",
         '<Style id="band_ok"><LineStyle><width>0</width></LineStyle><PolyStyle><color>5530b030</color></PolyStyle></Style>',
         '<Style id="band_nein"><LineStyle><width>0</width></LineStyle><PolyStyle><color>40909090</color></PolyStyle></Style>',
         '<Style id="zeit"><LineStyle><color>ff004b7a</color><width>1.2</width></LineStyle></Style>',
         '<Style id="kreis"><LineStyle><color>ff8f2f1f</color><width>2</width></LineStyle></Style>',
         f'<Style id="best"><IconStyle><scale>1.2</scale><color>ff2827d6</color><Icon><href>{ICON}star.png</href>'
         "</Icon></IconStyle></Style>",
         f'<Style id="ort"><IconStyle><scale>1.0</scale><Icon><href>{ICON}square.png</href></Icon></IconStyle></Style>',
         f"<Folder><name>{S.T('Standort', 'Site')}</name>",
         f"<Placemark><name>STW Kiel</name><styleUrl>#ort</styleUrl><Point><coordinates>{KIEL[0]},{KIEL[1]},0"
         "</coordinates></Point></Placemark>",
         f"<Placemark><name>{escape(S.T(f'Umkreis {de(a.km, 0)} km um Kiel', f'Radius {de(a.km, 0)} km around Kiel'))}"
         f"</name><styleUrl>#kreis</styleUrl><LineString><tessellate>1</tessellate><coordinates>"
         f"{coords(kreis(*KIEL, a.km))}</coordinates></LineString></Placemark>",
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
