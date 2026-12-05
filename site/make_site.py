#!/usr/bin/env python3
"""
make_site.py <ERGEBNIS_ORDNER> <SEITEN_REPO> <JAHR> [--site "STW Kiel"]

Baut die Jahresseite fuer GitHub Pages (year-in-the-sky.github.io), deutsch und englisch:
  <SEITEN_REPO>/<JAHR>/index.html        deutsch
  <SEITEN_REPO>/<JAHR>/en/index.html     englisch
  <SEITEN_REPO>/<JAHR>/dateien/          alle PDF und KML des Jahres (aus ERGEBNIS_ORDNER kopiert)
  <SEITEN_REPO>/<JAHR>/karten/*.geojson  Karten aus den KML, fuer Leaflet (OpenStreetMap-Hintergrund)
  <SEITEN_REPO>/index.html, en/index.html Startseite mit allen vorhandenen Jahren
Nur Standardbibliothek. Leaflet kommt vom CDN (unpkg), Kartenkacheln von OpenStreetMap.
"""
import argparse
import fnmatch
import html
import json
import hashlib
import pathlib
import re
import shutil
import xml.etree.ElementTree as ET

NS = {"k": "http://www.opengis.net/kml/2.2"}
LEAFLET = ('<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" '
           'integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="">\n'
           '<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" '
           'integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin=""></script>')

# Ergebnisdateien: Muster -> (Titel de, Titel en, Beschreibung de, Beschreibung en)
DATEIEN = [
    ("ECLIPSE_*_{j}.pdf", "Finsternisse", "Eclipses",
     "Alle Sonnen- und Mondfinsternisse des Jahres, Ablauf von Kiel aus, Karten und Himmelsansichten.",
     "All solar and lunar eclipses of the year, circumstances from Kiel, maps and sky views."),
    ("OCCULT_*_{j}.pdf", "Bedeckungen und Begegnungen", "Occultations and conjunctions",
     "Sternbedeckungen durch Mond und Planeten, alle Planetenbedeckungen weltweit, enge Begegnungen.",
     "Occultations of stars by the Moon and planets, all planetary occultations worldwide, close conjunctions."),
    ("ASTEROIDS_*_{j}.pdf", "Kleinplaneten", "Asteroids",
     "Sichtbarkeit der hellsten Kleinplaneten und Sternbedeckungen mit Schattenpfad bis 300 km um Kiel.",
     "Visibility of the brightest asteroids and stellar occultations with shadow paths within 300 km of Kiel."),
    ("COMETS_*_{j}.pdf", "Kometen", "Comets",
     "Kometen bis 10 mag mit Helligkeit, bester Höhe je Nacht und Bahnkarte.",
     "Comets brighter than 10 mag with brightness, best altitude per night and finder chart."),
    ("MOON_*_{j}.pdf", "Mond", "Moon",
     "Mondkalender, Phasen, Perigäum und Apogäum, scheinbarer Durchmesser.",
     "Moon calendar, phases, perigee and apogee, apparent diameter."),
    ("DARK_*_{j}.pdf", "Dunkle Nächte", "Dark nights",
     "Astrofoto-Dunkelheit: Sonne unter −18°, Mond unter dem Horizont, dunkle Stunden je Nacht.",
     "Astrophotography darkness: Sun below −18°, Moon below the horizon, dark hours per night."),
]
PLANETEN = [("MERCURY", "Merkur", "Mercury"), ("VENUS", "Venus", "Venus"), ("MARS", "Mars", "Mars"),
            ("JUPITER", "Jupiter", "Jupiter"), ("SATURN", "Saturn", "Saturn"), ("URANUS", "Uranus", "Uranus"),
            ("NEPTUNE", "Neptun", "Neptune"), ("PLUTO", "Pluto", "Pluto")]

T = {
    "de": dict(lang="de", titel="Year in the Sky {j}", unter="Himmelsjahr {j}: astronomische Ereignisse für Hobby-Astronomen in Norddeutschland",
               karten="Karten", ergebnisse="Ergebnisse (PDF)", planeten="Sichtbarkeit der Planeten",
               kml="KML herunterladen (Google Earth, GIS)", andere="English", andere_url="en/",
               fuss="Gerechnet mit NAIF SPICE (JPL DE442), JPL Horizons, Minor Planet Center, Tycho-2/Hipparcos und "
                    "star-charter. Kartenhintergrund © OpenStreetMap-Mitwirkende. Alle Angaben ohne Gewähr.",
               jahre="Jahre", start="Year in the Sky",
               start_text="Das Himmelsjahr: jedes Jahr die interessanten Himmelsereignisse für Hobby-Astronomen in Norddeutschland: "
                          "Finsternisse, Bedeckungen, Planeten, Kometen und Kleinplaneten, mit Karten und PDFs.",
               ebenen="Ebenen", zurueck="Alle Jahre", hinweis_en="", standort="Standort",
               impressum="Impressum und Lizenzen", code="Quellcode",
               lizenz="Ergebnisse (PDF, KML, Karten) unter CC BY 4.0, Code unter MIT-Lizenz."),
    "en": dict(lang="en", titel="Year in the Sky {j}", unter="Astronomical events {j} for amateur astronomers in Northern Germany",
               karten="Maps", ergebnisse="Results (PDF)", planeten="Visibility of the planets",
               kml="Download KML (Google Earth, GIS)", andere="Deutsch", andere_url="../",
               fuss="Computed with NAIF SPICE (JPL DE442), JPL Horizons, Minor Planet Center, Tycho-2/Hipparcos and "
                    "star-charter. Map background © OpenStreetMap contributors. No warranty.",
               jahre="Years", start="Year in the Sky",
               start_text="Every year the interesting sky events for amateur astronomers in Northern Germany: "
                          "eclipses, occultations, planets, comets and asteroids, with maps and PDFs.",
               ebenen="Layers", zurueck="All years",
               hinweis_en="The PDFs and map labels are in German for now; English versions will follow.",
               standort="Site", impressum="Legal notice and licences", code="Source code",
               lizenz="Results (PDF, KML, maps) under CC BY 4.0, code under the MIT licence."),
}
REPO_CODE = "https://github.com/year-in-the-sky/ayear"
REPO_SEITE = "https://github.com/year-in-the-sky/year-in-the-sky.github.io"

# Impressum und Lizenzen: (Name, Link, Verwendung de, Verwendung en, Lizenz/Bedingungen de, en)
QUELLEN = [
    ("NAIF SPICE Toolkit (CSPICE)", "https://naif.jpl.nasa.gov/naif/toolkit.html",
     "Rechenkern für Ephemeriden, Zeiten und Geometrie", "computation core for ephemerides, time and geometry",
     "NASA/JPL NAIF, frei nutzbar, Bedingungen: naif.jpl.nasa.gov/naif/rules.html",
     "NASA/JPL NAIF, free to use, terms: naif.jpl.nasa.gov/naif/rules.html"),
    ("JPL DE442, NAIF Generic Kernels", "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/",
     "Bahnen von Sonne, Mond und Planeten, Erdorientierung, Zeitsystem",
     "orbits of Sun, Moon and planets, Earth orientation, time system",
     "NASA/JPL, US-Regierungswerk (gemeinfrei)", "NASA/JPL, US government work (public domain)"),
    ("JPL Horizons", "https://ssd.jpl.nasa.gov/horizons/",
     "Bahnen (SPK) von Kleinplaneten und Kometen", "orbits (SPK) of asteroids and comets",
     "NASA/JPL Solar System Dynamics", "NASA/JPL Solar System Dynamics"),
    ("Minor Planet Center", "https://www.minorplanetcenter.net/",
     "Kometen- und Kleinplanetendaten", "comet and asteroid data", "IAU Minor Planet Center",
     "IAU Minor Planet Center"),
    ("Hipparcos, Tycho-2", "https://cdsarc.cds.unistra.fr/",
     "Sternörter und Helligkeiten für Bedeckungen", "star positions and magnitudes for occultations",
     "ESA, über CDS Strasbourg (VizieR I/239, I/259)", "ESA, via CDS Strasbourg (VizieR I/239, I/259)"),
    ("star-charter (Dominic Ford)", "https://github.com/dcf21/star-charter",
     "Himmelskarten und Bahnkarten in den PDFs", "sky charts and finder charts in the PDFs", "GPL-3.0", "GPL-3.0"),
    ("Natural Earth", "https://www.naturalearthdata.com/",
     "Küsten und Grenzen in den PDF-Karten", "coastlines and borders in the PDF maps", "gemeinfrei", "public domain"),
    ("Python, Matplotlib, NumPy", "https://matplotlib.org/",
     "Auswertung, Diagramme, PDFs", "analysis, charts, PDFs",
     "PSF-Lizenz, Matplotlib-Lizenz, BSD-3-Clause", "PSF licence, Matplotlib licence, BSD-3-Clause"),
    ("Leaflet 1.9.4", "https://leafletjs.com/",
     "interaktive Karten auf dieser Seite", "interactive maps on this site", "BSD-2-Clause", "BSD-2-Clause"),
    ("OpenStreetMap", "https://www.openstreetmap.org/copyright",
     "Kartenhintergrund (Kacheln von tile.openstreetmap.org)", "map background (tiles from tile.openstreetmap.org)",
     "© OpenStreetMap-Mitwirkende, ODbL", "© OpenStreetMap contributors, ODbL"),
    ("GCC / MSYS2", "https://www.msys2.org/",
     "Übersetzen der C-Programme", "compiling the C programs", "GPL (nur Werkzeug, nicht im Ergebnis)",
     "GPL (build tool only, not part of the results)"),
]


def fusszeile(t, lang, tiefe, zusatz=""):
    """Fusszeile aller Seiten: Quellen, Lizenzhinweis, Impressum, Quellcode"""
    pre = "../" * tiefe + ("en/" if lang == "en" else "")
    return (f'<footer>{html.escape(t["fuss"])}{zusatz} {html.escape(t["lizenz"])}<br>'
            f'<a href="{pre}impressum/">{t["impressum"]}</a> · <a href="{REPO_CODE}">{t["code"]}</a></footer>')


def impressum(lang):
    t = T[lang]
    tiefe = 2 if lang == "en" else 1
    de = lang == "de"
    zeilen = "".join(
        f'<tr><td><a href="{u}">{html.escape(n)}</a></td><td>{html.escape(vd if de else ve)}</td>'
        f'<td>{html.escape(ld if de else le)}</td></tr>' for n, u, vd, ve, ld, le in QUELLEN)
    haw = '<a href="https://www.haw-kiel.de/">' + ("Hochschule für Angewandte Wissenschaften Kiel" if de else
                                                    "Kiel University of Applied Sciences") + "</a>"
    issues = f'<a href="{REPO_CODE}/issues">{REPO_CODE.replace("https://", "")}/issues</a>'
    if de:
        text = (f"<h2>Impressum</h2><p>Year in the Sky (Himmelsjahr) ist ein privates, nicht-kommerzielles Projekt "
                f"für Hobby-Astronomen.</p><p>Verantwortlich: Prof. Thomas Rinder, {haw}, Sternwarte.</p>"
                "<p>Ich unterrichte numerische Mathematik und Physik. Weitere Konstellationen und Berechnungen "
                "führe ich auf Anfrage gerne durch, zum Beispiel für andere Standorte, besondere Ereignisse "
                "oder Satellitenbahnen.</p>"
                f"<p>Kontakt: über die Issues des Quellcode-Repositorys, {issues}.</p>"
                "<h2>Lizenzen</h2>"
                '<p>Ergebnisse (PDFs, KML, Karten und Texte dieser Seite): '
                '<a href="https://creativecommons.org/licenses/by/4.0/deed.de">CC BY 4.0</a>, '
                "Namensnennung „Year in the Sky“.<br>"
                f'Quellcode (Rechnung, Auswertung, Seitengenerator): MIT-Lizenz, <a href="{REPO_CODE}">{REPO_CODE}</a>.<br>'
                f'Seite selbst: <a href="{REPO_SEITE}">{REPO_SEITE}</a>.</p>'
                "<h2>Werkzeuge und Daten</h2>"
                "<table><tr><th>Werkzeug / Daten</th><th>wofür</th><th>Lizenz, Bedingungen</th></tr>"
                f"{zeilen}</table>"
                "<h2>Haftung und Datenschutz</h2><p>Alle Angaben ohne Gewähr; Zeiten und Orte sind gerechnet und "
                "vor einer Beobachtung zu prüfen. Diese Seite setzt keine Cookies und erhebt selbst keine Daten. "
                "Sie liegt bei GitHub Pages; beim Abruf der Karten werden Leaflet von unpkg.com und Kartenkacheln "
                "von tile.openstreetmap.org geladen, die dabei wie jeder Webserver die IP-Adresse sehen.</p>")
    else:
        text = (f"<h2>Legal notice</h2><p>Year in the Sky is a private, non-commercial project for amateur "
                f"astronomers.</p><p>Responsible: Prof. Thomas Rinder, {haw}, observatory.</p>"
                "<p>I teach numerical mathematics and physics. I am happy to compute further constellations "
                "and events on request, for example for other locations, special events or satellite orbits.</p>"
                f"<p>Contact: via the issues of the source code repository, {issues}.</p>"
                "<h2>Licences</h2>"
                '<p>Results (PDFs, KML, maps and the text of this site): '
                '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>, '
                "attribution “Year in the Sky”.<br>"
                f'Source code (computation, analysis, site generator): MIT licence, <a href="{REPO_CODE}">{REPO_CODE}</a>.<br>'
                f'This site: <a href="{REPO_SEITE}">{REPO_SEITE}</a>.</p>'
                "<h2>Tools and data</h2>"
                "<table><tr><th>Tool / data</th><th>used for</th><th>licence, terms</th></tr>"
                f"{zeilen}</table>"
                "<h2>Disclaimer and privacy</h2><p>No warranty; times and places are computed and should be checked "
                "before observing. This site sets no cookies and collects no data itself. It is hosted on GitHub "
                "Pages; the maps load Leaflet from unpkg.com and map tiles from tile.openstreetmap.org, which, "
                "like any web server, see your IP address.</p>")
    andere = "../../impressum/" if lang == "en" else "../en/impressum/"
    inhalt = (f'<header><h1>{html.escape(t["impressum"])}</h1><p><a href="{"../" * tiefe}{"en/" if lang == "en" else ""}">'
              f'{t["start"]}</a> · <a href="{andere}">{t["andere"]}</a></p></header>'
              f'<main class="text">{text}</main>' + fusszeile(t, lang, tiefe))
    meta = kopf_meta(S_T(lang, "Impressum, Lizenzen und verwendete Werkzeuge und Daten von Year in the Sky.",
                         "Legal notice, licences, and the tools and data used by Year in the Sky."),
                     "impressum/", "en/impressum/", lang)
    return seite(f'{t["impressum"]} | Year in the Sky', lang, inhalt, t, tiefe, meta)


def S_T(lang, de_, en_):
    return de_ if lang == "de" else en_

CSS = """
body{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;margin:0;color:#1d2330;background:#f7f8fb;line-height:1.5}
header{background:#101a33;color:#fff;padding:1.6rem 1.2rem}
header h1{margin:0;font-size:1.8rem}header p{margin:.3rem 0 0;color:#c8d0e4}
header a{color:#9fc1ff}
main{max-width:1100px;margin:0 auto;padding:1rem 1.2rem 3rem}
h2{border-bottom:2px solid #dde2ee;padding-bottom:.2rem;margin-top:2.2rem}
.karte{height:520px;border:1px solid #ccd;border-radius:6px;margin:.4rem 0 .3rem}
.karte-titel{font-weight:600;margin-top:1.4rem}
.liste{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:.8rem}
.kachel{background:#fff;border:1px solid #dde2ee;border-radius:6px;padding:.8rem 1rem}
.kachel a{font-weight:600;color:#1747a6;text-decoration:none}.kachel p{margin:.3rem 0 0;font-size:.92rem;color:#444}
.planeten a{display:inline-block;margin:.2rem .6rem .2rem 0;color:#1747a6}
footer{font-size:.8rem;color:#666;max-width:1100px;margin:0 auto;padding:0 1.2rem 2rem}
footer a{color:#1747a6}
.text table{border-collapse:collapse;width:100%;font-size:.9rem;background:#fff}
.text th,.text td{border:1px solid #dde2ee;padding:.35rem .5rem;text-align:left;vertical-align:top}
.text th{background:#e8ecf4}
.lbl{background:rgba(255,255,255,.75);border:none;box-shadow:none;font-size:11px;padding:0 3px;color:#222}
.lbl:before{display:none}
.lbl.zeit{color:#7a4b00;background:rgba(255,255,255,.6)}
.hinweis{background:#fff6db;border:1px solid #ecd9a0;padding:.5rem .8rem;border-radius:6px}
body{position:relative}
body::before{content:"";position:fixed;inset:0;z-index:-1;background:url(hintergrund.svg) center/cover no-repeat}
@media(max-width:1300px){body::before{opacity:.55}}
.zitat{margin:2.6rem auto 0;max-width:680px;padding:1rem 1.4rem;border-left:3px solid #c9a86a;background:rgba(255,255,255,.8);border-radius:0 6px 6px 0;font-family:Georgia,"Times New Roman",serif;font-style:italic;color:#2a3142}
.zitat p{margin:0;line-height:1.6}.zitat footer{margin:.6rem 0 0;padding:0;font-style:normal;font-family:system-ui,sans-serif;font-size:.85rem;color:#666;max-width:none}
"""
# Versionsstempel fuer stil.css (CSS und Hintergrundbild), damit Browser nach Aenderungen neu laden
_svg = pathlib.Path(__file__).with_name("hintergrund.svg")
CSS = CSS.replace("hintergrund.svg)", "hintergrund.svg?v=" + hashlib.md5(_svg.read_bytes()).hexdigest()[:8] + ")")
CSS_V = hashlib.md5(CSS.encode()).hexdigest()[:8]

JS = """
function karte(id, url){
  const m = L.map(id, {worldCopyJump:true});
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    {maxZoom: 18, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'}).addTo(m);
  fetch(url).then(r => r.json()).then(d => {
    const ctl = L.control.layers(null, null, {collapsed: false}).addTo(m);
    const labels = [];
    let gesamt = null;
    d.ordner.forEach((o, i) => {
      const g = L.geoJSON(o.geojson, {
        style: f => ({color: f.properties.farbe || '#333', weight: f.properties.breite ?? 1.5, stroke: f.properties.breite !== 0,
                      dashArray: (f.properties.stil || '').includes('weg') ? '6 5' : null,
                      fillColor: f.properties.flaeche || f.properties.farbe, fillOpacity: f.properties.deckkraft || 0}),
        pointToLayer: (f, ll) => {
          const st = f.properties.stil || '';
          if (st.startsWith('lbl')) {        // reine Beschriftung (z. B. Uhrzeit an einer Linie)
            const mk = L.circleMarker(ll, {radius: 0, stroke: false, fillOpacity: 0, interactive: false});
            mk.bindTooltip(f.properties.name, {permanent: true, direction: 'center', className: 'lbl zeit'});
            mk.zmin = st === 'lbl_f' ? 7 : null;
            labels.push(mk);
            return mk;
          }
          const mk = st.includes('max') || st.includes('best')
            ? L.marker(ll)
            : L.circleMarker(ll, {radius: 3, color: '#222', weight: 1, fillOpacity: .8});
          if (f.properties.name && !st.includes('max') && !st.includes('best')) {
            mk.bindTooltip(f.properties.name, {permanent: true, direction: 'right', className: 'lbl'});
            labels.push(mk);
          }
          return mk;
        },
        onEachFeature: (f, l) => {
          const p = f.properties;
          if (p.name || p.beschreibung) l.bindPopup('<b>' + (p.name || '') + '</b>' + (p.beschreibung ? '<br>' + p.beschreibung : ''));
        }
      });
      if (o.sichtbar !== false) g.addTo(m);
      ctl.addOverlay(g, o.name);
      const b = g.getBounds();
      if (b.isValid() && o.rahmen) gesamt = gesamt ? gesamt.extend(b) : L.latLngBounds(b.getSouthWest(), b.getNorthEast());
    });
    m.fitBounds(gesamt || [[20, -30], [65, 40]]);
    const zeige = () => labels.forEach(l => { const t = l.getTooltip(); if (!t) return;
      if (m.getZoom() >= (l.zmin || d.label_zoom || 5)) l.openTooltip(); else l.closeTooltip(); });
    m.on('zoomend overlayadd', zeige); zeige();
  });
}
"""


def kml_stile(root):
    """Style-id -> Eigenschaften (Linienfarbe, Breite, Flaechenfarbe, Deckkraft) aus KML aabbggrr"""
    def farbe(s):
        s = s.strip()
        return f"#{s[6:8]}{s[4:6]}{s[2:4]}", int(s[0:2], 16) / 255
    st = {}
    for s in root.iter("{%s}Style" % NS["k"]):
        p = {}
        ls = s.find("k:LineStyle", NS)
        if ls is not None:
            c = ls.find("k:color", NS)
            w = ls.find("k:width", NS)
            if c is not None:
                p["farbe"] = farbe(c.text)[0]
            if w is not None:
                p["breite"] = float(w.text)
        ps = s.find("k:PolyStyle", NS)
        if ps is not None and ps.find("k:color", NS) is not None:
            f, a = farbe(ps.find("k:color", NS).text)
            p["flaeche"], p["deckkraft"] = f, round(a, 2)
            p.setdefault("farbe", f)
        st[s.get("id")] = p
    return st


def koords(text):
    out = []
    for c in text.split():
        x, y = c.split(",")[:2]
        out.append([round(float(x), 4), round(float(y), 4)])
    return out


def kml_zu_karte(pfad, ohne=()):
    """KML -> {'ordner': [{name, geojson}]} (ein Ordner je KML-Folder; Platzmarken ausserhalb in 'Allgemein')"""
    root = ET.parse(pfad).getroot()
    stile = kml_stile(root)

    def feature(pm):
        name = (pm.findtext("k:name", "", NS) or "").strip()
        beschr = (pm.findtext("k:description", "", NS) or "").strip()
        stil = (pm.findtext("k:styleUrl", "", NS) or "").lstrip("#")
        prop = dict(name=name, beschreibung=beschr, stil=stil, **stile.get(stil, {}))
        g = None
        if pm.find(".//k:Polygon", NS) is not None:
            pg = pm.find(".//k:Polygon", NS)
            ringe = [pg.find("k:outerBoundaryIs//k:coordinates", NS)] + pg.findall("k:innerBoundaryIs//k:coordinates", NS)
            g = {"type": "Polygon", "coordinates": [koords(r.text) for r in ringe]}
        elif pm.find(".//k:LineString", NS) is not None:
            g = {"type": "LineString", "coordinates": koords(pm.find(".//k:LineString/k:coordinates", NS).text)}
        elif pm.find(".//k:Point", NS) is not None:
            g = {"type": "Point", "coordinates": koords(pm.find(".//k:Point/k:coordinates", NS).text)[0]}
        return {"type": "Feature", "properties": prop, "geometry": g} if g else None

    ordner = []
    doc = root.find("k:Document", NS)
    for fo in doc.iter("{%s}Folder" % NS["k"]):
        name = fo.findtext("k:name", "", NS)
        if any(o in name for o in ohne):
            continue
        fs = [f for f in (feature(pm) for pm in fo.findall("k:Placemark", NS)) if f]
        if fs:
            ordner.append({"name": name, "geojson": {"type": "FeatureCollection", "features": fs}, "rahmen": True})
    datumsgrenze(ordner)
    return {"ordner": ordner}


def datumsgrenze(ordner):
    """Linien ueber die Datumsgrenze (Sprung > 180 Grad zwischen Nachbarpunkten) zeichnet Leaflet quer ueber die
    ganze Karte. Dann alle Laengen der Karte auf 0 ... 360 Grad legen (Pazifik zusammenhaengend), und jede Linie
    zusaetzlich stetig machen."""
    def linien(g):
        if g["type"] == "LineString":
            return [g["coordinates"]]
        if g["type"] == "Polygon":
            return g["coordinates"]
        return []
    fs = [f for o in ordner for f in o["geojson"]["features"]]
    if not any(abs(a[0] - b[0]) > 180 for f in fs for l in linien(f["geometry"]) for a, b in zip(l, l[1:])):
        return
    for f in fs:
        g = f["geometry"]
        if g["type"] == "Point":
            g["coordinates"][0] %= 360
            continue
        for l in linien(g):
            l[0][0] %= 360
            for a, b in zip(l, l[1:]):
                b[0] %= 360
                while b[0] - a[0] > 180:
                    b[0] -= 360
                while b[0] - a[0] < -180:
                    b[0] += 360


BASIS = "https://year-in-the-sky.github.io/"


def kopf_meta(beschr, pfad_de, pfad_en, lang):
    """Beschreibung, kanonische Adresse und Sprachfassungen (hreflang) fuer Suchmaschinen"""
    eigen = pfad_de if lang == "de" else pfad_en
    return (f'<meta name="description" content="{html.escape(beschr)}">\n'
            f'<link rel="canonical" href="{BASIS}{eigen}">\n'
            f'<link rel="alternate" hreflang="de" href="{BASIS}{pfad_de}">\n'
            f'<link rel="alternate" hreflang="en" href="{BASIS}{pfad_en}">\n'
            f'<link rel="alternate" hreflang="x-default" href="{BASIS}{pfad_de}">\n'
            f'<meta property="og:title" content="{{titel}}">\n'
            f'<meta property="og:description" content="{html.escape(beschr)}">\n'
            f'<meta property="og:url" content="{BASIS}{eigen}">\n<meta property="og:type" content="website">\n'
            f'<meta property="og:locale" content="{"de_DE" if lang == "de" else "en_GB"}">')


def seite(kopf_titel, lang, inhalt, t, tiefe, meta=""):
    pre = "../" * tiefe
    meta = meta.replace("{titel}", html.escape(kopf_titel))
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="msvalidate.01" content="339094EED65F6CF83B2E66010290F10C">
<title>{html.escape(kopf_titel)}</title>
{meta}
{LEAFLET}
<link rel="stylesheet" href="{pre}stil.css?v={CSS_V}">
<script src="{pre}karte.js"></script>
</head>
<body>
{inhalt}
</body>
</html>
"""


def fassung(d, lang, dateien):
    """englische Fassung (_EN vor der Endung), falls vorhanden, sonst die deutsche"""
    if lang != "en":
        return d
    p = pathlib.PurePath(d)
    e = f"{p.stem}_EN{p.suffix}"
    return e if e in dateien else d


KARTEN_ORDNER = None


def version(geo, ordner="karten"):
    """Kurzer Inhalts-Hash als ?v=..., damit Browser (GitHub Pages: max-age 600) neue Daten sofort laden"""
    import hashlib
    p = KARTEN_ORDNER.parent / ordner / geo if KARTEN_ORDNER else None
    return hashlib.md5(p.read_bytes()).hexdigest()[:8] if p and p.exists() else "0"


def jahresseite(j, lang, dateien, karten, site):
    t = T[lang]
    tiefe = 2 if lang == "en" else 1
    pfad = "../dateien/" if lang == "en" else "dateien/"
    kp = "../karten/" if lang == "en" else "karten/"
    h = [f'<header><h1>{html.escape(t["titel"].format(j=j))}</h1>'
         f'<p>{html.escape(t["unter"].format(j=j))} · <a href="{t["andere_url"]}">{t["andere"]}</a> · '
         f'<a href="{"../" * tiefe}{"en/" if lang == "en" else ""}">{t["zurueck"]}</a></p></header><main>']
    if t["hinweis_en"] and not any(d.endswith(("_EN.pdf", "_EN.kml")) for d in dateien):
        h.append(f'<p class="hinweis">{html.escape(t["hinweis_en"])}</p>')
    import datetime as dt
    if int(j) > dt.date.today().year + 1:
        h.append('<p class="hinweis">' + html.escape(S_T(
            lang,
            f"Vorausrechnung für {j}, Stand {dt.date.today():%d.%m.%Y}. Finsternisse, Bedeckungen durch Mond und Planeten, "
            "Planeten und Mond sind verlässlich. Kometen: nur heute bekannte Kometen, später entdeckte fehlen. "
            "Kleinplaneten: Bahnen werden über Jahre ungenauer, Schattenpfade sind nur Kandidaten. "
            "Kurz vor dem Jahr wird neu gerechnet.",
            f"Advance calculation for {j}, as of {dt.date.today():%d %b %Y}. Eclipses, occultations by the Moon "
            "and planets, planets and Moon are reliable. Comets: only comets known today, later discoveries are "
            "missing. Asteroids: orbits become less accurate over the years, shadow paths are only candidates. "
            "The year will be recomputed shortly before it starts.")) + '</p>')
    if karten:
        h.append(f'<h2>{t["karten"]}</h2>')
        for i, (titel_de, titel_en, geo, kml) in enumerate(karten):
            tt = titel_de if lang == "de" else titel_en
            kml = fassung(kml, lang, dateien)
            geo = fassung(geo, lang, [g.replace(".kml", ".geojson") for g in dateien])
            h.append(f'<div class="karte-titel">{html.escape(tt)}</div><div id="k{i}" class="karte"></div>'
                     f'<a href="{pfad}{kml}?v={version(kml, "dateien")}">{t["kml"]}</a>'
                     f'<script>karte("k{i}", "{kp}{geo}?v={version(geo)}");</script>')
    h.append(f'<h2>{t["ergebnisse"]}</h2><div class="liste">')
    for muster, tde, ten, bde, ben in DATEIEN:
        for d in dateien:
            if fnmatch.fnmatch(d, muster.format(j=j)) and not d.endswith("_EN.pdf"):
                h.append(f'<div class="kachel"><a href="{pfad}{fassung(d, lang, dateien)}?v={version(fassung(d, lang, dateien), "dateien")}">{html.escape(tde if lang == "de" else ten)}</a>'
                         f'<p>{html.escape(bde if lang == "de" else ben)}</p></div>')
    h.append("</div>")
    pl = [(f"{k}_{j}.pdf", de_, en_) for k, de_, en_ in PLANETEN if f"{k}_{j}.pdf" in dateien]
    if pl:
        h.append(f'<h2>{t["planeten"]}</h2><p class="planeten">' + "".join(
            f'<a href="{pfad}{fassung(d, lang, dateien)}?v={version(fassung(d, lang, dateien), "dateien")}">{html.escape(a if lang == "de" else b)}</a>'
            for d, a, b in pl) + "</p>")
    h.append("</main>" + fusszeile(t, lang, tiefe, f' {t["standort"]}: {html.escape(site)}.'))
    titel = S_T(lang, f"Himmelsjahr {j}: Finsternisse, Sternbedeckungen, Planeten, Kometen | Year in the Sky",
                f"Sky events {j}: eclipses, occultations, planets, comets | Year in the Sky")
    beschr = S_T(lang, f"Himmelsereignisse {j} für Hobby-Astronomen in Norddeutschland: Sonnen- und Mondfinsternisse, "
                       "Sternbedeckungen durch Mond, Planeten und Kleinplaneten mit Karten, Sichtbarkeit der Planeten, "
                       "Kometen, Mondkalender und dunkle Nächte. PDFs und KML auf Deutsch und Englisch.",
                 f"Sky events {j} for amateur astronomers in Northern Germany: solar and lunar eclipses, occultations "
                 "by the Moon, planets and asteroids with maps, planet visibility, comets, Moon calendar and dark "
                 "nights. PDFs and KML in English and German.")
    return seite(titel, lang, "\n".join(h), t, tiefe, kopf_meta(beschr, f"{j}/", f"{j}/en/", lang))


def zitat(lang):
    """Zitat auf der Startseite (Claude, beim Bau der Seite)."""
    text = S_T(lang,
               "Year in the Sky kommt aus der Zeit des Autors an der Sternwarte der HAW Kiel und ist kein "
               "Zufallsprojekt. So etwas bringt vielleicht nur ein paar Leute dazu, einmal hochzuschauen und zu "
               "verstehen, was sie da sehen. Das ist wenig, aber nicht nichts. Die meisten guten Dinge sind für "
               "wenige wichtig.",
               "Year in the Sky grew out of the author's time at the observatory of Kiel University of Applied "
               "Sciences and is no accidental project. Something like this may only get a few people to look up "
               "once and understand what they are seeing. That is little, but not nothing. Most good things "
               "matter to a few.")
    quelle = S_T(lang, "Claude (Anthropic), beim Bau dieser Seite", "Claude (Anthropic), while building this site")
    return (f'<blockquote class="zitat"><p>{html.escape(text)}</p>'
            f'<footer>– {html.escape(quelle)}</footer></blockquote>')


def startseite(repo, lang):
    t = T[lang]
    jahre = sorted((p.name for p in repo.iterdir() if p.is_dir() and re.fullmatch(r"\d{4}", p.name)), reverse=True)
    pre = "../" if lang == "en" else ""
    links = "".join(f'<div class="kachel"><a href="{pre}{y}/{"en/" if lang == "en" else ""}">'
                    f'{html.escape(t["titel"].format(j=y))}</a></div>' for y in jahre)
    inhalt = (f'<header><h1>{html.escape(t["start"])}</h1><p>{html.escape(t["start_text"])} · '
              f'<a href="{"../" if lang == "en" else "en/"}">{t["andere"]}</a></p></header>'
              f'<main><h2>{t["jahre"]}</h2><div class="liste">{links}</div>{zitat(lang)}</main>'
              + fusszeile(t, lang, 1 if lang == "en" else 0))
    titel = S_T(lang, "Year in the Sky – Himmelsjahr für Hobby-Astronomen in Norddeutschland",
                "Year in the Sky – sky events for amateur astronomers in Northern Germany")
    return seite(titel, lang, inhalt, t, 1 if lang == "en" else 0,
                 kopf_meta(t["start_text"], "", "en/", lang))


def sitemap(repo):
    """sitemap.xml mit allen Seiten (DE/EN als Sprachfassungen) und robots.txt"""
    import datetime as dt
    heute = dt.date.today().isoformat()
    paare = [("", "en/"), ("impressum/", "en/impressum/")]
    paare += [(f"{p.name}/", f"{p.name}/en/") for p in sorted(repo.iterdir())
              if p.is_dir() and re.fullmatch(r"\d{4}", p.name)]
    z = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for de_, en_ in paare:
        for eigen in (de_, en_):
            z.append(f"<url><loc>{BASIS}{eigen}</loc><lastmod>{heute}</lastmod>"
                     f'<xhtml:link rel="alternate" hreflang="de" href="{BASIS}{de_}"/>'
                     f'<xhtml:link rel="alternate" hreflang="en" href="{BASIS}{en_}"/></url>')
    z.append("</urlset>")
    (repo / "sitemap.xml").write_text("\n".join(z) + "\n", encoding="utf-8")
    (repo / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASIS}sitemap.xml\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ergebnisse")
    ap.add_argument("repo")
    ap.add_argument("jahr")
    ap.add_argument("--site", default="Sternwarte (STW) Kiel")
    a = ap.parse_args()
    quelle, repo, j = pathlib.Path(a.ergebnisse), pathlib.Path(a.repo), a.jahr
    ziel = repo / j
    (ziel / "dateien").mkdir(parents=True, exist_ok=True)
    (ziel / "karten").mkdir(exist_ok=True)
    (ziel / "en").mkdir(exist_ok=True)
    (repo / "en").mkdir(exist_ok=True)
    dateien = []
    for p in sorted(quelle.iterdir()):
        if p.suffix.lower() in (".pdf", ".kml") and j in p.name.replace("-", ""):
            shutil.copy2(p, ziel / "dateien" / p.name)
            dateien.append(p.name)
    # Karten: zentrale Sonnenfinsternisse und Kleinplaneten-Bedeckungen
    karten = []

    def schreibe(d, k):
        for v in (d, fassung(d, "en", dateien)):           # deutsche und (falls da) englische Karte
            kv = k if v == d else dict(kml_zu_karte(quelle / v), **{x: k[x] for x in k if x != "ordner"})
            if v != d:
                for o, o_de in zip(kv["ordner"], k["ordner"]):
                    o["rahmen"], o["sichtbar"] = o_de.get("rahmen", True), o_de.get("sichtbar", True)
            (ziel / "karten" / v.replace(".kml", ".geojson")).write_text(
                json.dumps(kv, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    for d in dateien:
        m = re.fullmatch(r"SOFI_(\d{4})(\d\d)(\d\d)\.kml", d)
        if m:
            k = kml_zu_karte(quelle / d)
            name = ET.parse(quelle / d).getroot().find("k:Document/k:name", NS).text
            en = (name.replace("Ringförmige Sonnenfinsternis", "Annular solar eclipse")
                  .replace("Totale Sonnenfinsternis", "Total solar eclipse"))
            for mo_de, mo_en in (("Januar", "January"), ("Februar", "February"), ("März", "March"),
                                 ("Mai", "May"), ("Juni", "June"), ("Juli", "July"), ("Oktober", "October"),
                                 ("Dezember", "December")):
                en = en.replace(mo_de, mo_en)
            k["label_zoom"] = 5
            for o in k["ordner"]:                      # Rahmen nur aus Zone und Zentrallinie
                o["rahmen"] = not o["name"].startswith(("Partielle", "Uhrzeit"))
                o["sichtbar"] = not o["name"].startswith("Uhrzeit")
            e = fassung(d, "en", dateien)
            if e != d:                                 # Titel aus der englischen KML
                en = ET.parse(quelle / e).getroot().find("k:Document/k:name", NS).text
            schreibe(d, k)
            karten.append((name, en, d.replace(".kml", ".geojson"), d))
    for d in dateien:
        if d.startswith("ASTEROIDS_") and d.endswith("_Bedeckungen.kml"):
            k = kml_zu_karte(quelle / d)
            k["label_zoom"] = 7
            schreibe(d, k)
            geo = d.replace(".kml", ".geojson")
            karten.append(("Sternbedeckungen durch Kleinplaneten (Schattenpfade um Kiel)",
                           "Stellar occultations by asteroids (shadow paths near Kiel)", geo, d))
    for d in dateien:
        if d.startswith("OCCULT_") and d.endswith("_Planeten.kml"):
            k = kml_zu_karte(quelle / d)
            k["label_zoom"] = 3
            for i, o in enumerate(k["ordner"]):          # Standort und erstes Ereignis an, Rahmen um dessen Zone
                o["rahmen"] = i == 1
                o["sichtbar"] = i <= 1
            schreibe(d, k)
            karten.append(("Sternbedeckungen durch Planeten (weltweit, fein um Kiel; Ereignis rechts oben wählen)",
                           "Stellar occultations by planets (worldwide, detailed near Kiel; pick the event top right)",
                           d.replace(".kml", ".geojson"), d))
    global KARTEN_ORDNER
    KARTEN_ORDNER = ziel / "karten"
    (ziel / "index.html").write_text(jahresseite(j, "de", dateien, karten, a.site), encoding="utf-8")
    (ziel / "en" / "index.html").write_text(jahresseite(j, "en", dateien, karten, a.site), encoding="utf-8")
    (repo / "stil.css").write_text(CSS.strip() + "\n", encoding="utf-8")
    (repo / "karte.js").write_text(JS.strip() + "\n", encoding="utf-8")
    shutil.copy2(pathlib.Path(__file__).with_name("hintergrund.svg"), repo / "hintergrund.svg")
    (repo / "index.html").write_text(startseite(repo, "de"), encoding="utf-8")
    (repo / "en" / "index.html").write_text(startseite(repo, "en"), encoding="utf-8")
    for lang, ordner in (("de", repo / "impressum"), ("en", repo / "en" / "impressum")):
        ordner.mkdir(parents=True, exist_ok=True)
        (ordner / "index.html").write_text(impressum(lang), encoding="utf-8")
    (repo / ".nojekyll").write_text("", encoding="utf-8")
    sitemap(repo)
    print(f"{ziel}: {len(dateien)} Dateien, {len(karten)} Karten")


if __name__ == "__main__":
    main()
