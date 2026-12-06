#!/usr/bin/env python3
"""
zone_kml.py <ZONE.csv> <AUSGABE.kml> [--art total|ring] [--titel "..."] [--raster RASTER.csv] [--k 1.05] [--lang de|en]

KML fuer Google My Maps / Google Earth aus der Ausgabe von zone.c:
  Zentralzone (Totalitaet oder Ringphase) als Flaeche, Nord- und Suedgrenze, Linien gleicher Dauer (1-8 min),
  Zentrallinie, Punkte alle 5 min mit Uhrzeit (UTC und Zonenzeit des Standorts aus AYEAR_TZ), Dauer, Sonnenhoehe und -richtung;
  mit --raster Linien gleicher Groesse der partiellen Phase und Uhrzeit des Maximums.
Import in Google My Maps: Neue Karte -> Importieren -> Datei waehlen.
"""
import argparse
import csv
import datetime as dt
import pathlib
import sys
from xml.sax.saxutils import escape

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent)); import sprache as S  # noqa: E402,E702


def de(v, n=1):
    return S.zahl(v, n)


def dzeit(t):
    """UTC -> gesetzliche Zeit der Standortzone (AYEAR_TZ, Standard Europe/Berlin) und Kuerzel"""
    return S.ortszeit(t)


def zeit_wort():
    """Bezeichnung der Zonenzeit fuer die Beschreibung (deutsch, englisch)"""
    if S.zeitzone() == "Europe/Berlin":
        return "deutscher Zeit", "Central European time"
    k = S.ort_name(kurz=True)
    return f"Ortszeit von {k}", f"{k} local time"


def mmss(s):
    s = round(s)
    return f"{s // 60} min {s % 60:02d} s"


def himmelsrichtung(az):
    return S.richtung(["N", "NO", "O", "SO", "S", "SW", "W", "NW"][int((az + 22.5) // 45) % 8])


def lese(pfad):
    mitte, linien = [], {}
    i = -1
    with open(pfad, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            t = dt.datetime.fromisoformat(r["utc"])
            if r["ereignis"] == "mitte":
                if mitte and t <= mitte[-1]["t"]:
                    continue                      # doppelte Anfangszeile
                i += 1
                mitte.append(dict(i=i, t=t, lon=float(r["lon"]), lat=float(r["lat"]), dauer=float(r["w1"]),
                                  h=float(r["w2"]), az=float(r[None][0]) if r.get(None) else 0.0))
            elif r["ereignis"] == "linie":
                linien.setdefault((r["art"], r["seite"]), []).append(
                    (i, float(r["lon"]), float(r["lat"]), float(r["w1"])))
    return mitte, linien


def stuecke(pts):
    """zusammenhaengende Abschnitte (aufeinanderfolgende Senkrechten)"""
    seg = [[pts[0]]] if pts else []
    for a, b in zip(pts, pts[1:]):
        if b[0] - a[0] > 2:
            seg.append([])
        seg[-1].append(b)
    return seg


def coords(pts):
    return " ".join(f"{p[1]:.5f},{p[2]:.5f},0" for p in pts)


# Webkarten (Leaflet, OSM, Google My Maps) nutzen die Mercatorprojektion bis 85,05 Grad Breite; was darueber liegt,
# zeichnen sie als waagerechte Linie am Kartenrand (Totalitaet 12.8.2026 bis 89 Grad N). Daher Linien und Flaechen
# bei +-85 Grad kappen; der Polbereich ist ohnehin Packeis.
BMAX = 85.0


def _rand(a, b, g):
    t = (g - a[1]) / (b[1] - a[1])
    return (a[0] + t * (b[0] - a[0]), g)


def kappe_linie(pts):
    """(lon, lat)-Folge -> Teilstuecke innerhalb |lat| <= BMAX (mit Randpunkt)"""
    teile, cur, vor = [], [], None
    for p in pts:
        drin = abs(p[1]) <= BMAX
        if vor is not None and drin != (abs(vor[1]) <= BMAX):
            g = BMAX if max(vor[1], p[1]) > BMAX else -BMAX
            cur.append(_rand(vor, p, g))
            if not drin:
                teile.append(cur)
                cur = []
        if drin:
            cur.append(p)
        vor = p
    if cur:
        teile.append(cur)
    return [t for t in teile if len(t) >= 2]


def kappe_flaeche(pts):
    """Polygon (lon, lat) auf |lat| <= BMAX beschneiden (Sutherland-Hodgman an beiden Breitenkreisen)"""
    for g, innen in ((BMAX, lambda q: q[1] <= BMAX), (-BMAX, lambda q: q[1] >= -BMAX)):
        aus = []
        for a, b in zip(pts, pts[1:] + pts[:1]):
            if innen(b):
                if not innen(a):
                    aus.append(_rand(a, b, g))
                aus.append(b)
            elif innen(a):
                aus.append(_rand(a, b, g))
        pts = aus
        if not pts:
            return []
    return pts + [pts[0]] if pts[0] != pts[-1] else pts


def kc(pts, n=5):
    """(lon, lat)-Paare als KML-Koordinaten"""
    return " ".join(f"{x:.{n}f},{y:.{n}f},0" for x, y in pts)


def bedeckung(g, k=1.075):
    """Bedeckter Anteil der Sonnenflaeche bei Groesse g (Sonnenradius 1, Mondradius k)"""
    import math
    d = 1 + k - 2 * g
    if d >= 1 + k:
        return 0.0
    if d <= k - 1:
        return 1.0
    a = math.acos((d * d + 1 - k * k) / (2 * d))
    b = math.acos((d * d + k * k - 1) / (2 * d * k))
    c = 0.5 * math.sqrt((-d + 1 + k) * (d + 1 - k) * (d - 1 + k) * (d + 1 + k))
    return (a + k * k * b - c) / math.pi


def beschriftungsorte(sg, abstand_grad=15.0):
    """Punkte entlang einer Linie etwa alle abstand_grad Grad (mindestens einer, in der Mitte)"""
    import math
    lang = [0.0]
    for (x1, y1), (x2, y2) in zip(sg, sg[1:]):
        lang.append(lang[-1] + math.hypot((x2 - x1) * math.cos(math.radians((y1 + y2) / 2)), y2 - y1))
    n = max(1, int(lang[-1] // abstand_grad))
    ziele = [lang[-1] * (i + 0.5) / n for i in range(n)]
    return [sg[min(range(len(sg)), key=lambda j: abs(lang[j] - z))] for z in ziele]


def partiell(pfad, k_mond=1.05):
    """Linien gleicher Groesse 0,1 ... 0,9 im Maximum (nur wo die Sonne dann ueber dem Horizont steht)"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    pts = {}
    with open(pfad, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            pts[(float(r["lon"]), float(r["lat"]))] = (float(r["groesse"]), float(r["h_sonne"]),
                                                       dt.datetime.fromisoformat(r["utc"]))
    lons = sorted({p[0] for p in pts})
    lats = sorted({p[1] for p in pts})
    g = np.full((len(lats), len(lons)), np.nan)
    tz = np.full((len(lats), len(lons)), np.nan)
    hz = np.full((len(lats), len(lons)), np.nan)        # Sonnenhoehe im Maximum, nur wo die Finsternis stattfindet
    sz = np.full((len(lats), len(lons)), np.nan)        # wahre Sonnenzeit des Maximums (h), Auf- oder Untergang
    il = {v: i for i, v in enumerate(lons)}
    ib = {v: i for i, v in enumerate(lats)}
    t_ref = min(p[2] for p in pts.values()).replace(hour=0, minute=0, second=0, microsecond=0)
    for (lo, la), (m, h, t) in pts.items():
        if m > 0:
            hz[ib[la], il[lo]] = h
            sz[ib[la], il[lo]] = (t.hour + t.minute / 60 + lo / 15) % 24
        if h > -0.6:                                     # Sonne (mit Refraktion) ueber dem Horizont
            g[ib[la], il[lo]] = m
            if m > 0:
                tz[ib[la], il[lo]] = (t - t_ref).total_seconds() / 60.0
    cs = plt.contour(lons, lats, g, levels=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9])
    out = ["<Style id=\"part\"><LineStyle><color>ffb06020</color><width>1.5</width></LineStyle></Style>",
           "<Style id=\"partlabel\"><IconStyle><scale>0.5</scale><Icon><href>"
           "http://maps.google.com/mapfiles/kml/shapes/placemark_circle.png</href></Icon></IconStyle></Style>",
           S.T("<Folder><name>Partielle Finsternis (Größe 0,1 … 0,9)</name>",
               "<Folder><name>Partial eclipse (magnitude 0.1 … 0.9)</name>")]
    for lev, segs in zip(cs.levels, cs.allsegs):
        name = S.T(f"Größe {de(lev, 1)}: {round(lev * 100)} % des Sonnendurchmessers, "
                   f"≈ {round(bedeckung(lev, k_mond) * 100)} % der Fläche bedeckt",
                   f"Magnitude {de(lev, 1)}: {round(lev * 100)} % of the Sun's diameter, "
                   f"≈ {round(bedeckung(lev, k_mond) * 100)} % of its area covered")
        for sg in (t for s0 in segs if len(s0) >= 4 for t in kappe_linie([tuple(q) for q in s0])):
            c = kc(sg, 4)
            out.append(f"<Placemark><name>{escape(name)}</name><styleUrl>#part</styleUrl><LineString>"
                       f"<tessellate>1</tessellate><coordinates>{c}</coordinates></LineString></Placemark>")
            for x, y in beschriftungsorte(sg):
                out.append(f"<Placemark><name>{round(lev * 100)} %</name><description>{escape(name)}</description>"
                           f"<styleUrl>#partlabel</styleUrl><Point><coordinates>{x:.4f},{y:.4f},0</coordinates>"
                           "</Point></Placemark>")
    out.append("</Folder>")
    # Uhrzeit des Maximums (alle 10 min), nur wo die Finsternis bei Sonne ueber dem Horizont zu sehen ist
    stufen = [v for v in range(0, 48 * 60, 10) if np.nanmin(tz) < v < np.nanmax(tz)]
    ci = plt.contour(lons, lats, tz, levels=stufen)
    out += ["<Style id=\"zeit\"><LineStyle><color>ff606060</color><width>1</width></LineStyle></Style>",
            "<Style id=\"zeitlabel\"><IconStyle><scale>0.4</scale><Icon><href>"
            "http://maps.google.com/mapfiles/kml/shapes/placemark_circle.png</href></Icon></IconStyle></Style>",
            S.T("<Folder><name>Uhrzeit des Maximums (alle 10 min)</name>",
                "<Folder><name>Time of maximum (every 10 min)</name>")]
    for lev, segs in zip(ci.levels, ci.allsegs):
        t = t_ref + dt.timedelta(minutes=float(lev))
        lt, zz = dzeit(t)
        name = f"Maximum {lt:%H:%M} {zz} ({t:%H:%M} UTC)"
        for sg in (t for s0 in segs if len(s0) >= 4 for t in kappe_linie([tuple(q) for q in s0])):
            c = kc(sg, 4)
            out.append(f"<Placemark><name>{escape(name)}</name><styleUrl>#zeit</styleUrl><LineString>"
                       f"<tessellate>1</tessellate><coordinates>{c}</coordinates></LineString></Placemark>")
            for x, y in beschriftungsorte(sg):
                out.append(f"<Placemark><name>{lt:%H:%M} {zz}</name>"
                           f"<description>{escape(name)}</description><styleUrl>#zeitlabel</styleUrl><Point>"
                           f"<coordinates>{x:.4f},{y:.4f},0</coordinates></Point></Placemark>")
    out.append("</Folder>")
    # Grenze: Maximum genau bei Sonnenauf- bzw. -untergang (jenseits davon ist das Maximum nicht zu sehen)
    ch = plt.contour(lons, lats, hz, levels=[-0.6])
    stuecke_h = [t for s0 in ch.allsegs[0] if len(s0) >= 4 for t in kappe_linie([tuple(q) for q in s0])]
    if stuecke_h:
        out += ["<Style id=\"horizont_weg\"><LineStyle><color>ff0060d0</color><width>2</width></LineStyle></Style>",
                S.T("<Folder><name>Partielle Finsternis: Maximum bei Sonnenaufgang bzw. -untergang</name>",
                    "<Folder><name>Partial eclipse: maximum at sunrise or sunset</name>")]
        for sg in stuecke_h:
            x, y = sg[len(sg) // 2]
            j, i = int(np.argmin([abs(v - y) for v in lats])), int(np.argmin([abs(v - x) for v in lons]))
            abend = not (sz[j, i] < 12)                   # nan (Rand) -> Untergang
            name = (S.T("Maximum bei Sonnenuntergang", "Maximum at sunset") if abend
                    else S.T("Maximum bei Sonnenaufgang", "Maximum at sunrise"))
            beschr = (S.T("Hier steht die Sonne im Maximum genau am Horizont. Jenseits der Linie ist sie dann "
                          "schon untergegangen; dort ist nur der Beginn der Finsternis zu sehen.",
                          "Here the Sun is exactly on the horizon at maximum. Beyond the line it has already set "
                          "by then; only the start of the eclipse can be seen there.") if abend
                      else S.T("Hier steht die Sonne im Maximum genau am Horizont. Jenseits der Linie geht sie "
                               "erst danach auf; dort ist nur das Ende der Finsternis zu sehen.",
                               "Here the Sun is exactly on the horizon at maximum. Beyond the line it rises only "
                               "afterwards; only the end of the eclipse can be seen there."))
            out.append(f"<Placemark><name>{escape(name)}</name><description>{escape(beschr)}</description>"
                       f"<styleUrl>#horizont_weg</styleUrl><LineString><tessellate>1</tessellate>"
                       f"<coordinates>{kc(sg, 4)}</coordinates></LineString></Placemark>")
        out.append("</Folder>")
    plt.close("all")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("out")
    ap.add_argument("--art", choices=["total", "ring", "hybrid"], default="total")
    ap.add_argument("--titel", default=None)
    ap.add_argument("--k", type=float, default=None, help="Verhaeltnis Mond-/Sonnenradius fuer die Flaechenangabe")
    ap.add_argument("--raster", default=None, help="Groessenraster aus 'zone ... raster' fuer Linien der partiellen Phase")
    ap.add_argument("--lang", choices=["de", "en"], default=None, help="Sprache (Standard: AYEAR_LANG oder de)")
    a = ap.parse_args()
    S.setze(a.lang)
    mitte, linien = lese(a.csv)
    gr = max(mitte, key=lambda m: m["dauer"])
    ring = a.art == "ring"
    PH = S.T("Ringphase" if ring else "Totalität", "annularity" if ring else "totality")                 # Phase
    ZO = S.T("Zone der ringförmigen Phase" if ring else "Zone der Totalität",
             "Path of annularity" if ring else "Path of totality")
    tg = gr["t"]
    hyb = a.art == "hybrid"                   # Mitte total, Enden ringfoermig; Zone = zentrale Zone
    if hyb:
        PH = S.T("Zentralphase", "central phase")
        ZO = S.T("Zentrale Zone (Mitte total, Enden ringförmig)", "Central path (total in the middle, annular at the ends)")
    titel = a.titel or S.T(f"{'Hybride' if hyb else 'Ringförmige' if ring else 'Totale'} Sonnenfinsternis {S.datum_lang(tg)}",
                           f"{'Hybrid' if hyb else 'Annular' if ring else 'Total'} solar eclipse {S.datum_lang(tg)}")
    _, zz0 = dzeit(tg)
    polar = any(abs(m["lat"]) > BMAX for m in mitte) or any(abs(p[2]) > BMAX for v in linien.values() for p in v)
    zw_de, zw_en = zeit_wort()
    k = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
         f"<name>{escape(titel)}</name>",
         "<description>" + escape(S.T(
             f"{ZO} mit Grenzen und Linien gleicher Dauer, gerechnet mit NAIF SPICE (DE442), "
             "Erdorientierung nach IAU 1976/1980. Glatter Mond, Geländehöhe 0: an den Grenzen 1–2 km Reserve "
             f"einplanen. Zeiten in UTC und {zw_de} ({zz0}), die Ortszeit vor Ort weicht meist ab.",
             f"{ZO} with limits and lines of equal duration, computed with NAIF SPICE (DE442), "
             "Earth orientation after IAU 1976/1980. Smooth Moon, terrain height 0: allow a 1–2 km margin at "
             f"the limits. Times in UTC and {zw_en} ({zz0}); local time on site usually differs.")
                + (S.T(f" Jenseits von {de(BMAX, 0)}° Breite nicht gezeichnet (Rand der Webkarten).",
                       f" Not drawn beyond {de(BMAX, 0)}° latitude (edge of web maps).") if polar else ""))
         + "</description>",
         '<Style id="zone"><LineStyle><color>ff0000c0</color><width>0</width></LineStyle>'
         "<PolyStyle><color>400000ff</color></PolyStyle></Style>",
         '<Style id="grenze"><LineStyle><color>ff0000c0</color><width>3</width></LineStyle></Style>',
         '<Style id="dauer"><LineStyle><color>ff2080e0</color><width>1.5</width></LineStyle></Style>',
         '<Style id="dauerlabel"><IconStyle><scale>0.4</scale><Icon><href>'
         "http://maps.google.com/mapfiles/kml/shapes/placemark_circle.png</href></Icon></IconStyle></Style>",
         '<Style id="mitte"><LineStyle><color>ff000000</color><width>2</width></LineStyle></Style>',
         '<Style id="punkt"><IconStyle><scale>0.7</scale><Icon><href>'
         "http://maps.google.com/mapfiles/kml/shapes/placemark_circle.png</href></Icon></IconStyle></Style>",
         '<Style id="max"><IconStyle><scale>1.2</scale><Icon><href>'
         "http://maps.google.com/mapfiles/kml/shapes/star.png</href></Icon></IconStyle></Style>"]
    # Zone: Nordgrenze vorwaerts, Suedgrenze rueckwaerts, je zusammenhaengendem Abschnitt
    n = {p[0]: p for p in linien.get(("grenze", "N"), [])}
    s = {p[0]: p for p in linien.get(("grenze", "S"), [])}
    beide = [i for i in sorted(n) if i in s]
    k.append(f"<Folder><name>{ZO}</name>")
    for seg in stuecke([n[i] for i in beide]):
        poly = kappe_flaeche([(p[1], p[2]) for p in seg + [s[p[0]] for p in reversed(seg)]])
        if len(poly) < 4:
            continue
        k.append(f'<Placemark><name>{ZO}</name><styleUrl>#zone</styleUrl><Polygon><outerBoundaryIs>'
                 f"<LinearRing><coordinates>{kc(poly)}</coordinates></LinearRing></outerBoundaryIs></Polygon>"
                 "</Placemark>")
    for seite, name in (("N", S.T("Nordgrenze der", "Northern limit of")), ("S", S.T("Südgrenze der", "Southern limit of"))):
        for seg in (t for s0 in stuecke(linien.get(("grenze", seite), []))
                    for t in kappe_linie([(p[1], p[2]) for p in s0])):
            k.append(f"<Placemark><name>{name} {PH}</name><styleUrl>#grenze</styleUrl>"
                     f"<LineString><tessellate>1</tessellate><coordinates>{kc(seg)}</coordinates></LineString>"
                     "</Placemark>")
    k.append(f"</Folder><Folder><name>{S.T('Dauer der', 'Duration of')} {PH}</name>")
    for sek in ("60", "120", "180", "240", "300", "360", "420", "480"):
        for seite in ("N", "S"):
            for seg in (t for s0 in stuecke(linien.get((sek, seite), []))
                        for t in kappe_linie([(p[1], p[2]) for p in s0])):
                nord = S.T("Nord", "north") if seite == "N" else S.T("Süd", "south")
                k.append(f"<Placemark><name>{int(sek) // 60} min {S.T('', 'of ')}{PH} ({nord})"
                         f"</name><styleUrl>#dauer</styleUrl><LineString><tessellate>1</tessellate>"
                         f"<coordinates>{kc(seg)}</coordinates></LineString></Placemark>")
                for x, y in beschriftungsorte(seg, 12.0):
                    k.append(f"<Placemark><name>{int(sek) // 60} min</name><description>"
                             f"{S.T('Linie gleicher Dauer', 'Line of equal duration')}: "
                             f"{int(sek) // 60} min {S.T('', 'of ')}{PH}</description><styleUrl>#dauerlabel</styleUrl><Point>"
                             f"<coordinates>{x:.5f},{y:.5f},0</coordinates></Point></Placemark>")
    zl = S.T("Zentrallinie", "Central line")
    k.append(f"</Folder><Folder><name>{zl}</name>")
    for seg in kappe_linie([(m["lon"], m["lat"]) for m in mitte]):
        k.append(f"<Placemark><name>{zl}</name><styleUrl>#mitte</styleUrl><LineString><tessellate>1</tessellate>"
                 f"<coordinates>{kc(seg)}</coordinates></LineString></Placemark>")
    letzte = None
    for m in mitte:
        if abs(m["lat"]) > BMAX and m is not gr:          # Webkarte reicht nur bis 85 Grad
            continue
        if m is not gr and letzte and (m["t"] - letzte).total_seconds() < 300 - 1:
            continue
        if m is not gr:
            letzte = m["t"]
        mesz, zz = dzeit(m["t"])
        c2 = mesz - dt.timedelta(seconds=m["dauer"] / 2)
        c3 = mesz + dt.timedelta(seconds=m["dauer"] / 2)
        beschr = S.T(f"{PH} {c2:%H:%M:%S} – {c3:%H:%M:%S} {zz}<br/>"
                     f"Mitte der {PH} {m['t']:%H:%M:%S} UTC ({mesz:%H:%M} {zz})<br/>"
                     f"Dauer {mmss(m['dauer'])}<br/>Sonne {de(m['h'], 0)}° hoch im {himmelsrichtung(m['az'])} ",
                     f"{PH.capitalize()} {c2:%H:%M:%S} – {c3:%H:%M:%S} {zz}<br/>"
                     f"Mid-{PH} {m['t']:%H:%M:%S} UTC ({mesz:%H:%M} {zz})<br/>"
                     f"Duration {mmss(m['dauer'])}<br/>Sun {de(m['h'], 0)}° high in the {himmelsrichtung(m['az'])} ") + \
                 (f"({de(m['az'], 0)}°)<br/>{de(m['lat'], 3)}° {'N' if m['lat'] >= 0 else 'S'}, "
                  f"{de(abs(m['lon']), 3)}° {S.richtung('O') if m['lon'] >= 0 else 'W'}")
        name = (f"{S.T('Größte Dauer', 'Greatest duration')}: {mmss(m['dauer'])}" if m is gr
                else f"{mesz:%H:%M} {zz} · {mmss(m['dauer'])}")
        k.append(f"<Placemark><name>{escape(name)}</name><description><![CDATA[{beschr}]]></description>"
                 f"<styleUrl>#{'max' if m is gr else 'punkt'}</styleUrl><Point><coordinates>"
                 f"{m['lon']:.5f},{m['lat']:.5f},0</coordinates></Point></Placemark>")
    k.append("</Folder>")
    if a.raster:
        k += partiell(a.raster, a.k or (0.95 if ring else 1.05))
    k.append("</Document></kml>")
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(k) + "\n")
    ns = "N" if gr["lat"] >= 0 else "S"
    print(S.T(f"{a.out}: {len(mitte)} Punkte der Zentrallinie, größte Dauer {mmss(gr['dauer'])} "
              f"bei {abs(gr['lat']):.2f}° {ns}, {abs(gr['lon']):.2f}° {'O' if gr['lon'] >= 0 else 'W'} "
              f"um {gr['t']:%H:%M:%S} UTC",
              f"{a.out}: {len(mitte)} points on the central line, greatest duration {mmss(gr['dauer'])} "
              f"at {abs(gr['lat']):.2f}° {ns}, {abs(gr['lon']):.2f}° {'E' if gr['lon'] >= 0 else 'W'} "
              f"at {gr['t']:%H:%M:%S} UTC"))


if __name__ == "__main__":
    main()
