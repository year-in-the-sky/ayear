#!/usr/bin/env python3
"""
ast_kml.py <ASTEROIDS_<SITE>_<JAHR>.csv> <AUSGABE.kml> [--km 300] [--umkreis | --alle]

KML fuer Google My Maps / Google Earth: Schattenpfade der Sternbedeckungen durch Kleinplaneten
aus den pfad-Zeilen von asteroids.c. Je Ereignis ein Ordner mit
  Schattenband (gruen: Stern >= 10 Grad und Sonne <= -12 Grad, grau sonst), Nord-/Suedrand, Mittellinie,
  Zeitpunkten auf der Mittellinie alle 10 s (deutsche Zeit), naechstem beobachtbaren Ort zu Kiel (Stern-Symbol).
Dazu der Umkreis um den Standort. Standard: nur Ereignisse, die im Umkreis beobachtbar sind;
--umkreis: jeder Pfad, der den Umkreis beruehrt (auch am Tag); --alle: jeder berechnete Pfad.
"""
import argparse
import pathlib
import sys
from xml.sax.saxutils import escape

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from plot_asteroids import KIEL, auf_jahr, auswerten, de, gut, hauptjahr, kreis, lese, ortszeit, richtung  # noqa: E402
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import sprache as S  # noqa: E402

ICON = "http://maps.google.com/mapfiles/kml/shapes/"


def coords(pts):
    return " ".join(f"{lo:.5f},{la:.5f},0" for lo, la in pts)


def linie(name, stil, pts, beschr=""):
    return (f"<Placemark><name>{escape(name)}</name>"
            + (f"<description><![CDATA[{beschr}]]></description>" if beschr else "")
            + f"<styleUrl>#{stil}</styleUrl><LineString><tessellate>1</tessellate>"
            f"<coordinates>{coords(pts)}</coordinates></LineString></Placemark>")


def punkt(name, stil, lo, la, beschr=""):
    return (f"<Placemark><name>{escape(name)}</name>"
            + (f"<description><![CDATA[{beschr}]]></description>" if beschr else "")
            + f"<styleUrl>#{stil}</styleUrl><Point><coordinates>{lo:.5f},{la:.5f},0</coordinates></Point></Placemark>")


def ereignis(e, radius):
    lt, zn = ortszeit(e["t"])
    titel = f"{S.datum(lt)} {lt:%H:%M} {zn} · {e['name']} {S.T('bedeckt', 'occults')} {e['stern']} ({de(e['v'])} mag)"
    kopf = (S.T(f"Kleinplanet {e['name']} ({de(e['m'])} mag, Ø ≈ {de(2 * e['R'], 0)} km) bedeckt "
                f"{e['stern']} (V = {de(e['v'])} mag)<br/>Helligkeitsabfall {de(e['drop'])} mag",
                f"Minor planet {e['name']} ({de(e['m'])} mag, Ø ≈ {de(2 * e['R'], 0)} km) occults "
                f"{e['stern']} (V = {de(e['v'])} mag)<br/>Magnitude drop {de(e['drop'])} mag")
            + (S.T(f", Dauer auf der Mittellinie ≈ {de(2 * e['R'] / e['vkm'], 1)} s",
                   f", duration on the central line ≈ {de(2 * e['R'] / e['vkm'], 1)} s") if e.get("vkm") else "")
            + f"<br/>{escape(e['bewertung'])}<br/>"
            + S.T("Pfadlage auf einige 10 bis über 100 km unsicher; "
                  "kurz vorher mit Gaia-Sternort und neuester Bahn nachrechnen (Occult Watcher, IOTA/ES).",
                  "Path position uncertain by a few tens to over 100 km; "
                  "recompute shortly before with Gaia star position and latest orbit (Occult Watcher, IOTA/ES)."))
    out = [f"<Folder><name>{escape(titel)}</name><description><![CDATA[{kopf}]]></description>"]
    lines = {}
    for q in e["pfad"]:
        lines.setdefault(q["k"], []).append(q)
    ks = sorted(lines)
    lo_, hi_ = lines[ks[0]], {q["t"]: q for q in lines[ks[-1]]}
    mi = {q["t"]: q for q in lines.get(0.0, [])}
    # Band in Abschnitten gleicher Beobachtbarkeit
    ab = []
    for a in lo_:
        if a["t"] not in hi_:
            continue
        g = gut(mi.get(a["t"], a))
        if not ab or ab[-1][0] != g:
            ab.append((g, [ab[-1][1][-1]] if ab else []))
        ab[-1][1].append(a)
    for g, seg in ab:
        if len(seg) < 2:
            continue
        ring = [(q["lon"], q["lat"]) for q in seg] + [(hi_[q["t"]]["lon"], hi_[q["t"]]["lat"]) for q in reversed(seg)]
        ring.append(ring[0])
        nb = (S.T("beobachtbar", "observable") if g
              else S.T("nicht beobachtbar (Tag/Stern zu tief)", "not observable (daylight/star too low)"))
        out.append(f"<Placemark><name>{nb}</name>"
                   f"<styleUrl>#{'band_ok' if g else 'band_nein'}</styleUrl><Polygon><outerBoundaryIs><LinearRing>"
                   f"<coordinates>{coords(ring)}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>")
    for k, seite in ((ks[0], "Rand"), (ks[-1], "Rand")):
        out.append(linie(S.T(f"{seite} des Schattens", "Shadow edge"), "rand", [(q["lon"], q["lat"]) for q in lines[k]]))
    m = lines.get(0.0, [])
    out.append(linie(f"{S.T('Mittellinie', 'Central line')} {e['name']}", "mitte", [(q["lon"], q["lat"]) for q in m],
                     kopf))
    for q in m:
        if q["t"].second % 10 or q["d"] > 1.5 * radius:
            continue
        tl, z2 = ortszeit(q["t"])
        out.append(punkt(f"{tl:%H:%M:%S}", "zeit", q["lon"], q["lat"],
                         S.T(f"Mitte der Bedeckung {tl:%H:%M:%S} {z2} ({q['t']:%H:%M:%S} UTC)<br/>"
                             f"Stern {de(q['hs'], 0)}° hoch, Sonne {de(q['hsun'], 0)}°<br/>"
                             f"{de(q['d'], 0)} km {richtung(q['lon'], q['lat'])} von Kiel",
                             f"Mid-occultation {tl:%H:%M:%S} {z2} ({q['t']:%H:%M:%S} UTC)<br/>"
                             f"star {de(q['hs'], 0)}° high, Sun {de(q['hsun'], 0)}°<br/>"
                             f"{de(q['d'], 0)} km {richtung(q['lon'], q['lat'])} of Kiel")))
    if e.get("bester"):
        b = e["bester"]
        tl, z2 = ortszeit(b["t"])
        out.append(punkt(f"{S.T('Nächster Beobachtungsort', 'Nearest observing site')} {e['name']}", "best",
                         b["lon"], b["lat"],
                         S.T(f"{de(b['lat'], 3)}° N, {de(b['lon'], 3)}° O, {de(b['d'], 0)} km "
                             f"{richtung(b['lon'], b['lat'])} von Kiel<br/>Mitte {tl:%H:%M:%S} {z2}<br/>"
                             f"Stern {de(b['hs'], 0)}° hoch, Sonne {de(b['hsun'], 0)}°<br/>{kopf}",
                             f"{de(b['lat'], 3)}° N, {de(b['lon'], 3)}° E, {de(b['d'], 0)} km "
                             f"{richtung(b['lon'], b['lat'])} of Kiel<br/>mid-event {tl:%H:%M:%S} {z2}<br/>"
                             f"star {de(b['hs'], 0)}° high, Sun {de(b['hsun'], 0)}°<br/>{kopf}")))
    out.append("</Folder>")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("out")
    ap.add_argument("--km", type=float, default=300.0)
    ap.add_argument("--vmax", type=float, default=8.0, help="nur Sterne bis zu dieser Helligkeit")
    ap.add_argument("--umkreis", action="store_true")
    ap.add_argument("--alle", action="store_true")
    ap.add_argument("--titel", default=None)
    ap.add_argument("--lang", choices=["de", "en"], default=None, help="Sprache (Standard: AYEAR_LANG oder de)")
    a = ap.parse_args()
    S.setze(a.lang)
    sicht, bed = lese(a.csv)
    bed = [e for e in bed if e["v"] <= a.vmax]
    if sicht:                                     # nur Ereignisse des Kalenderjahres (Ortszeit)
        _, bed = auf_jahr(sicht, bed, hauptjahr(sicht))
    wahl = []
    for e in bed:
        if not e["pfad"]:
            continue
        e["bewertung"], e["ok"] = auswerten(e, a.km)
        if a.alle or (a.umkreis and e["im_umkreis"]) or e["ok"]:
            wahl.append(e)
    wahl.sort(key=lambda e: e["t"])
    jahr = wahl[0]["t"].year if wahl else ""
    if not jahr:                                  # keine Ereignisse: Jahr aus dem Dateinamen (..._2028_...)
        import re
        m = re.search(r"_(\d{4})(?:_|\.)", pathlib.Path(a.out).name)
        jahr = m.group(1) if m else ""
    titel = a.titel or S.T(f"Sternbedeckungen durch Kleinplaneten {jahr} um Kiel ({de(a.km, 0)} km)",
                           f"Occultations by minor planets {jahr} around Kiel ({de(a.km, 0)} km)")
    k = ['<?xml version="1.0" encoding="UTF-8"?>', '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
         f"<name>{escape(titel)}</name>",
         "<description>" + escape(S.T(
             "Schattenpfade aus JPL-Horizons-Bahnen (SPK) und Tycho-2-Sternörtern, gerechnet mit NAIF SPICE. "
             f"Sterne bis {de(a.vmax)} mag. Grün: Stern mindestens 10° hoch und Sonne mindestens 12° unter dem Horizont. "
             "Zeiten in deutscher Zeit (MEZ/MESZ).",
             "Shadow paths from JPL Horizons orbits (SPK) and Tycho-2 star positions, computed with NAIF SPICE. "
             f"Stars to {de(a.vmax)} mag. Green: star at least 10° high and Sun at least 12° below the horizon. "
             "Times in German local time (CET/CEST).") + (" " + S.vorbehalt(jahr, "kleinplaneten")).rstrip()) + "</description>",
         '<Style id="band_ok"><LineStyle><width>0</width></LineStyle><PolyStyle><color>5530b030</color></PolyStyle></Style>',
         '<Style id="band_nein"><LineStyle><width>0</width></LineStyle><PolyStyle><color>40909090</color></PolyStyle></Style>',
         '<Style id="rand"><LineStyle><color>ff1f6f1f</color><width>1.5</width></LineStyle></Style>',
         '<Style id="mitte"><LineStyle><color>ff000000</color><width>2</width></LineStyle></Style>',
         '<Style id="kreis"><LineStyle><color>ff8f2f1f</color><width>2</width></LineStyle></Style>',
         f'<Style id="zeit"><IconStyle><scale>0.4</scale><Icon><href>{ICON}placemark_circle.png</href></Icon>'
         "</IconStyle></Style>",
         f'<Style id="best"><IconStyle><scale>1.2</scale><color>ff2827d6</color><Icon><href>{ICON}star.png</href>'
         "</Icon></IconStyle></Style>",
         f'<Style id="ort"><IconStyle><scale>1.0</scale><Icon><href>{ICON}square.png</href></Icon></IconStyle></Style>',
         f"<Folder><name>{S.T('Standort', 'Site')}</name>",
         punkt("STW Kiel", "ort", *KIEL),
         linie(S.T(f"Umkreis {de(a.km, 0)} km um Kiel", f"Radius {de(a.km, 0)} km around Kiel"), "kreis",
               kreis(*KIEL, a.km)),
         "</Folder>"]
    for e in wahl:
        k += ereignis(e, a.km)
    k.append("</Document></kml>")
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(k) + "\n")
    ok = sum(1 for e in wahl if e["ok"])
    print(f"{a.out}: {len(wahl)} Ereignisse in der Karte, davon {ok} im Umkreis beobachtbar")


if __name__ == "__main__":
    main()
