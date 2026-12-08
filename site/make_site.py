#!/usr/bin/env python3
"""
make_site.py <ERGEBNIS_ORDNER> <SEITEN_REPO> <JAHR> [--ort kiel] [--orte data/orte.json] [--ereignisse ORDNER]
             [--himmel DATEN_JS] [--site NAME]

Baut die Seite fuer GitHub Pages (year-in-the-sky.github.io), deutsch und englisch, nach build/site/KONZEPT_SEITE.md:
Orte: Ortsliste data/orte.json. Der erste Ort (Kiel) liegt in der Wurzel, jeder weitere unter <ort>/:
  /<J>/, /<J>/en/, /, /en/ (Kiel)   und   /<ort>/<J>/, /<ort>/<J>/en/, /<ort>/, /<ort>/en/ (weitere Orte).
  /himmel/, /impressum/ und stil.css, seite.js usw. gelten fuer alle Orte. Ein neuer Ort braucht nur seine eigenen
  Ergebnisse und ereignisse_<ort>_<J>.*; die Startseiten aller gebauten Orte werden mit Ortswahl neu geschrieben.
Je Ort (P = "" fuer Kiel, sonst "<ort>/"):
  <SEITEN_REPO>/P<JAHR>/index.html, P<JAHR>/en/index.html   Jahresseite (Hoehepunkte, Jahresband, Ereignisliste, Themen,
                                                          Karten auf Klick)
  <SEITEN_REPO>/P<JAHR>/dateien/         alle PDF und KML des Jahres, dazu ereignisse_<ort>_<J>_de/en.ics
  <SEITEN_REPO>/P<JAHR>/daten/           ereignisse_<ort>_<J>.json, heute_<ort>_<J>.json (tools/ereignisse)
  <SEITEN_REPO>/P<JAHR>/karten/*.geojson Karten aus den KML, fuer Leaflet
  <SEITEN_REPO>/Pindex.html, Pen/        Startseite (Als Naechstes, Heute Nacht, Jahre, Zitat, Ortswahl)
  <SEITEN_REPO>/himmel/, en/himmel/      Himmelsansicht (HimmelAnsicht aus tools/himmel/web), daten_<J>.js
  <SEITEN_REPO>/impressum/, en/impressum/
  <SEITEN_REPO>/stil.css, seite.js, karte.js, hintergrund.svg, leaflet/, sternkatalog.json
--ereignisse: Ordner mit ereignisse_<ort>_<J>.json, heute_<ort>_<J>.json, ereignisse_<ort>_<J>_de/en.ics
  (Standard: ERGEBNIS_ORDNER).
--himmel: bahnen_<J>.json (kompakt) oder daten_<J>.js (alt) fuer die Himmelsansicht (tools/himmel); ohne: vorhandene
  bleiben. Dazu kommen /sternkatalog.json (data/himmel) und /himmel/orte.json (Kopie von data/orte.json),
  /himmel/weltorte.json und /himmel/zonenpunkte.json (data/himmel, aus tools/himmel/weltorte_bauen.py).
Nur Standardbibliothek. Leaflet (build/site/leaflet/, lokal) wird erst auf Klick geladen.
"""
import argparse
import datetime as dt
import fnmatch
import functools
import hashlib
import html
import json
import os
import pathlib
import re
import shutil
import sys
import xml.etree.ElementTree as ET

HIER = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "tools" / "ereignisse"))
from zeit import zonen_text, setze_zone, ortszeit  # noqa: E402
import collections  # noqa: E402
import math  # noqa: E402
NS = {"k": "http://www.opengis.net/kml/2.2"}
LEAFLET_LOKAL = HIER / "leaflet"          # leaflet.js, leaflet.css, images/, LICENSE (Leaflet 1.9.4, BSD-2-Clause,
                                          # von unpkg.com/leaflet@1.9.4, SRI-geprueft am 6.12.2026)

# Ergebnisdateien: Kuerzel, Muster -> (Titel de, Titel en, Beschreibung de, Beschreibung en)
DATEIEN = [
    ("ECLIPSE", "ECLIPSE_*_{j}.pdf", "Finsternisse", "Eclipses",
     "Alle Sonnen- und Mondfinsternisse des Jahres, Ablauf von Kiel aus, Karten und Himmelsansichten.",
     "All solar and lunar eclipses of the year, circumstances from Kiel, maps and sky views."),
    ("OCCULT", "OCCULT_*_{j}.pdf", "Bedeckungen und Begegnungen", "Occultations and conjunctions",
     "Sternbedeckungen durch Mond und Planeten, alle Planetenbedeckungen weltweit, enge Begegnungen.",
     "Occultations of stars by the Moon and planets, all planetary occultations worldwide, close conjunctions."),
    ("ASTEROIDS", "ASTEROIDS_*_{j}.pdf", "Kleinplaneten", "Asteroids",
     "Sichtbarkeit der hellsten Kleinplaneten und Sternbedeckungen mit Schattenpfad bis 300 km um Kiel.",
     "Visibility of the brightest asteroids and stellar occultations with shadow paths within 300 km of Kiel."),
    ("COMETS", "COMETS_*_{j}.pdf", "Kometen", "Comets",
     "Kometen bis 10 mag mit Helligkeit, bester Höhe je Nacht und Aufsuchkarte.",
     "Comets brighter than 10 mag with brightness, best altitude per night and finder chart."),
    ("MOON", "MOON_*_{j}.pdf", "Mond", "Moon",
     "Mondkalender, Phasen, Perigäum und Apogäum, scheinbarer Durchmesser.",
     "Moon calendar, phases, perigee and apogee, apparent diameter."),
    ("DARK", "DARK_*_{j}.pdf", "Dunkle Nächte", "Dark nights",
     "Astrofoto-Dunkelheit: Sonne unter −18°, Mond unter dem Horizont, dunkle Stunden je Nacht.",
     "Astrophotography darkness: Sun below −18°, Moon below the horizon, dark hours per night."),
]
PLANETEN = [("MERCURY", "Merkur", "Mercury"), ("VENUS", "Venus", "Venus"), ("MARS", "Mars", "Mars"),
            ("JUPITER", "Jupiter", "Jupiter"), ("SATURN", "Saturn", "Saturn"), ("URANUS", "Uranus", "Uranus"),
            ("NEPTUNE", "Neptun", "Neptune"), ("PLUTO", "Pluto", "Pluto")]
TYPEN = [("fin", "Finsternisse", "Eclipses"), ("bed", "Bedeckungen", "Occultations"),
         ("beg", "Begegnungen", "Conjunctions"), ("pla", "Planeten", "Planets"), ("mond", "Mond", "Moon"),
         ("met", "Meteore", "Meteors"), ("kom", "Kometen", "Comets"), ("klp", "Kleinplaneten", "Asteroids"),
         ("trab", "Planetenmonde", "Planet moons")]
AUSR = {"auge": ("bloßes Auge", "naked eye"), "fernglas": ("Fernglas", "binoculars"),
        "teleskop": ("Teleskop", "telescope"), "filter": ("Sonnenfilter", "solar filter")}
MON = {"de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
              "November", "Dezember"],
       "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December"]}
MON_K = {"de": ["Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.", "Sep.", "Okt.", "Nov.", "Dez."],
         "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]}

TITEL_DE = "Himmel über Norddeutschland und Regionen der Erde"
TITEL_EN = "Sky over Northern Germany and regions of the Earth"
T = {
    "de": dict(lang="de", titel=TITEL_DE, unter="Year in the Sky {j} · Zeiten MEZ/MESZ für Kiel",
               karten="Karten", ergebnisse="PDFs und Karten nach Thema", ortname="Kiel", planeten="Sichtbarkeit der Planeten",
               kml="KML (Google Earth, GIS)", andere="English", andere_url="en/",
               fuss="Gerechnet mit NAIF SPICE (JPL DE442), JPL Horizons, Minor Planet Center, Hipparcos/Tycho-2, "
                    "IMO. Alle Angaben ohne Gewähr.", osm=" Kartenhintergrund © OpenStreetMap-Mitwirkende.",
               jahre="Jahre", start="Start", himmel="Himmel", sat="Satelliten", neues="Neues", sonne="Sonne",
               start_text="Himmelsereignisse für Norddeutschland und Regionen der Erde, gerechnet für die Sternwarte "
                          "der HAW Kiel. Zeiten in MEZ/MESZ.",
               zurueck="Alle Jahre", standort="Standort", impressum="Impressum und Lizenzen", code="Quellcode",
               lizenz="Ergebnisse (PDF, KML, Karten, Daten) unter CC BY 4.0, Code unter MIT-Lizenz.",
               sprung="Zum Inhalt", hoehepunkte="Höhepunkte {j}", liste="Ereignisse nach Datum",
               naechste="Als Nächstes über Kiel"),
    "en": dict(lang="en", titel=TITEL_EN, unter="Year in the Sky {j} · times CET/CEST for Kiel",
               karten="Maps", ergebnisse="PDFs and maps by topic", ortname="Kiel", planeten="Visibility of the planets",
               kml="KML (Google Earth, GIS)", andere="Deutsch", andere_url="../",
               fuss="Computed with NAIF SPICE (JPL DE442), JPL Horizons, Minor Planet Center, Hipparcos/Tycho-2, "
                    "IMO. No warranty.", osm=" Map background © OpenStreetMap contributors.",
               jahre="Years", start="Home", himmel="Sky", sat="Satellites", neues="News", sonne="Sun",
               start_text="Sky events for Northern Germany and regions of the Earth, computed for the observatory of "
                          "Kiel University of Applied Sciences. Times in CET/CEST.",
               zurueck="All years", standort="Site", impressum="Legal notice and licences", code="Source code",
               lizenz="Results (PDF, KML, maps, data) under CC BY 4.0, code under the MIT licence.",
               sprung="Skip to content", hoehepunkte="Highlights {j}", liste="Events by date",
               naechste="Coming up over Kiel"),
}
REPO_CODE = "https://github.com/year-in-the-sky/ayear"
REPO_SEITE = "https://github.com/year-in-the-sky/year-in-the-sky.github.io"

# Impressum und Lizenzen: (Name, Link, Verwendung de, Verwendung en, Lizenz/Bedingungen de, en)
QUELLEN = [
    ("NAIF SPICE Toolkit (CSPICE)", "https://naif.jpl.nasa.gov/naif/toolkit.html",
     "Rechenkern für Ephemeriden, Zeiten und Geometrie, auch der Satellitenüberflüge (SGP4 als SPK Typ 10)",
     "computation core for ephemerides, time and geometry, also of the satellite passes (SGP4 as SPK type 10)",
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
     "Sternörter und Helligkeiten für Bedeckungen, Himmelskarten und Himmelsansicht",
     "star positions and magnitudes for occultations, sky charts and the sky view",
     "ESA, über CDS Strasbourg (VizieR I/239, I/259), frei mit Quellenangabe",
     "ESA, via CDS Strasbourg (VizieR I/239, I/259), free with attribution"),
    (("Bayer/Flamsteed (Kostjuk 2002), Sternbildgrenzen (Davenhall & Leggett 1989)",
      "Bayer/Flamsteed (Kostjuk 2002), constellation boundaries (Davenhall & Leggett 1989)"), "https://cdsarc.cds.unistra.fr/",
     "Sternbezeichnungen und Sternbilder", "star designations and constellations",
     "CDS IV/27A, VI/49, frei mit Quellenangabe", "CDS IV/27A, VI/49, free with attribution"),
    ("IAU Working Group on Star Names (WGSN)", "https://exopla.net/star-names/modern-iau-star-names/",
     "Eigennamen der Sterne", "proper names of stars", "IAU, frei mit Quellenangabe", "IAU, free with attribution"),
    ("d3-celestial (Olaf Frohn)", "https://github.com/ofrohn/d3-celestial",
     "Sternbildfiguren und Beschriftungsorte; Umrisse der Milchstraße (mw.json, nach dem Milky Way Outline Catalog "
     "von José R. Vieira)", "constellation figures and label positions; Milky Way outlines (mw.json, after the Milky "
     "Way Outline Catalog by José R. Vieira)",
     "BSD-3-Clause, © 2015 Olaf Frohn", "BSD-3-Clause, © 2015 Olaf Frohn"),
    ("OpenNGC (Mattia Verga)", "https://github.com/mattiaverga/OpenNGC",
     "Messier-Objekte in der Himmelsansicht", "Messier objects in the sky view",
     "CC BY-SA 4.0", "CC BY-SA 4.0"),
    ("Milky Way Panorama (Axel Mellinger); HiPS: CDS Strasbourg", "http://www.milkywaysky.com/",
     "Foto-Hintergrund der Himmelskarte bei weitem Feld", "photo background of the sky map at wide fields",
     "nichtkommerzielle Nutzung mit Quellenangabe", "non-commercial use with credit"),
    ("Digitized Sky Survey (STScI/NASA), Pan-STARRS1 DR1 (STScI/MAST); HiPS und hips2fits: CDS Strasbourg",
     "https://alasky.cds.unistra.fr/hips-image-services/hips2fits",
     "Fotos der Messier-Objekte und im Blick durchs Gerät. The Digitized Sky Surveys were produced at the Space Telescope Science Institute under U.S. Government grant NAG W-2166.",
     "Photos of Messier objects and in the view through the instrument. The Digitized Sky Surveys were produced at the Space Telescope Science Institute under U.S. Government grant NAG W-2166.",
     "nichtkommerzielle Nutzung mit Quellenangabe (STScI DSS-Bedingungen); HiPS ODbL-1.0",
     "non-commercial use with credit (STScI DSS terms); HiPS ODbL-1.0"),
    ("GeoNames (cities15000, countryInfo)", "https://www.geonames.org/",
     "Orte der Himmelsansicht mit Koordinaten, Höhe und Zeitzone; Zeitzone bei freien Koordinaten über die nächste Stadt",
     "places of the sky view with coordinates, elevation and time zone; time zone for free coordinates from the nearest city",
     "CC BY 4.0, Daten verändert (Auswahl, deutsche Namen)", "CC BY 4.0, data modified (selection, German names)"),
    ("International Meteor Organization (IMO)", "https://www.imo.net/",
     "Meteorströme (Maximum, Radiant und seine Drift, Zenitstundenrate)",
     "meteor showers (maximum, radiant and its drift, ZHR)",
     "Werte aus dem IMO-Meteorstromkalender, mit Quellenangabe", "values from the IMO shower calendar, with attribution"),
    ("Natural Earth", "https://www.naturalearthdata.com/",
     "Küsten und Grenzen in den PDF-Karten, Landflächen (1:110 Mio.) in den Kartenvorschauen", "coastlines and borders in the PDF maps, land areas (1:110 million) in the map previews", "gemeinfrei", "public domain"),
    ("Python, Matplotlib, NumPy", "https://matplotlib.org/",
     "Auswertung, Diagramme, PDFs", "analysis, charts, PDFs",
     "PSF-Lizenz, Matplotlib-Lizenz, BSD-3-Clause", "PSF licence, Matplotlib licence, BSD-3-Clause"),
    ("Leaflet 1.9.4", "https://leafletjs.com/",
     "interaktive Karten auf dieser Seite", "interactive maps on this site", "BSD-2-Clause", "BSD-2-Clause"),
    ("OpenStreetMap", "https://www.openstreetmap.org/copyright",
     "Kartenhintergrund (Kacheln von tile.openstreetmap.org)", "map background (tiles from tile.openstreetmap.org)",
     "© OpenStreetMap-Mitwirkende, ODbL", "© OpenStreetMap contributors, ODbL"),
    ("CelesTrak", "https://celestrak.org/",
     "Bahndaten (OMM) der Satelliten für die Überflüge", "orbital data (OMM) of satellites for the passes",
     "frei mit Quellenangabe", "free with attribution"),
    ("NOAA Space Weather Prediction Center", "https://www.swpc.noaa.gov/",
     "Polarlicht: Kp-Vorhersage für drei Tage, Kurzfristvorhersage OVATION; Sonnenwind (nur /sat/, im Browser jede Minute direkt von NOAA); "
     "Fleckengruppen mit NOAA-Nummern und Relativzahl auf der Seite Sonne (solar_regions.json, im Browser direkt von NOAA)",
     "aurora: three-day Kp forecast, OVATION short-term forecast; solar wind (/sat/ only, fetched by the browser directly from NOAA every minute); "
     "sunspot groups with NOAA numbers and sunspot number on the Sun page (solar_regions.json, fetched by the browser directly from NOAA)",
     "NOAA, US-Regierungswerk (gemeinfrei)", "NOAA, US government work (public domain)"),
    ("GFZ Potsdam, Kp- und Hpo-Index", "https://kp.gfz.de/",
     "gemessene Kp-Werte zur Eichung der Polarlicht-Schätzung; Hp30/Hp60 alle 30 Minuten (nur /sat/)",
     "measured Kp values for calibrating the aurora estimate; Hp30/Hp60 every 30 minutes (/sat/ only)",
     "Matzka et al. (2021), Yamazaki et al. (2022), CC BY 4.0", "Matzka et al. (2021), Yamazaki et al. (2022), CC BY 4.0"),
    ("Open-Meteo.com", "https://open-meteo.com/",
     "Wettervorhersagen für die Beobachtungsnächte (Abruf auf eigenem Rechner, nicht im Browser)",
     "weather forecasts for the observing nights (fetched on our own machine, not in the browser)",
     "CC BY 4.0, nicht-kommerzielle Nutzung frei", "CC BY 4.0, free for non-commercial use"),
    ("Deutscher Wetterdienst (DWD), Modell ICON", "https://www.dwd.de/",
     "Wolken in drei Schichten, Feuchte, Wind und Temperatur auf den Druckflächen (über Open-Meteo)",
     "clouds in three layers, humidity, wind and temperature on the pressure levels (via Open-Meteo)",
     "Datenbasis: Deutscher Wetterdienst, CC BY 4.0", "Source: Deutscher Wetterdienst, CC BY 4.0"),
    ("Copernicus Atmosphere Monitoring Service (CAMS)", "https://atmosphere.copernicus.eu/",
     "Aerosol-Dicke für die Transparenz (über Open-Meteo)", "aerosol optical depth for the transparency (via Open-Meteo)",
     "enthält modifizierte Copernicus-Informationen; CC BY 4.0",
     "contains modified Copernicus information; CC BY 4.0"),
    ("GCC / MSYS2", "https://www.msys2.org/",
     "Übersetzen der C-Programme", "compiling the C programs", "GPL (nur Werkzeug, nicht im Ergebnis)",
     "GPL (build tool only, not part of the results)"),
    ("NASA News", "https://www.nasa.gov/news/",
     "Meldungen und Vorschaubilder auf der Seite Neues (im Browser direkt von nasa.gov)",
     "news items and preview images on the News page (fetched by the browser directly from nasa.gov)",
     "Bilder meist US-Regierungswerk (gemeinfrei), Quelle NASA; Texte englisch, mit Link zum Original",
     "images mostly US government work (public domain), credit NASA; texts with link to the original"),
    ("ESA/Hubble News", "https://esahubble.org/news/",
     "Meldungen und Vorschaubilder auf der Seite Neues (im Browser direkt von esahubble.org)",
     "news items and preview images on the News page (fetched by the browser directly from esahubble.org)",
     "Bilder und Texte CC BY 4.0, Quelle ESA/Hubble", "images and texts CC BY 4.0, credit ESA/Hubble"),
    ("NASA Solar Dynamics Observatory (SDO), HMI", "https://sdo.gsfc.nasa.gov/",
     "Weißlichtbilder der Sonne (HMI-Intensitygram) auf der Seite Sonne, aktuell, als Zeitraffer der letzten "
     "7–27 Tage und je Tag der letzten Rotation (im Browser direkt von sdo.gsfc.nasa.gov)",
     "white-light images of the Sun (HMI intensitygram) on the Sun page, current, as a time-lapse of the last 7–27 "
     "days and one per day of the last rotation (fetched by the browser directly from sdo.gsfc.nasa.gov)",
     "Courtesy of NASA/SDO and the HMI science team; frei mit Quellenangabe",
     "Courtesy of NASA/SDO and the HMI science team; free with credit"),
    ("SILSO, Royal Observatory of Belgium, Brüssel", "https://www.sidc.be/SILSO/",
     "internationale Sonnenfleckenrelativzahl (Verweis; vorläufige Tageswerte EISN fürs geplante Tagesarchiv)",
     "international sunspot number (link; provisional daily values EISN for the planned daily archive)",
     "Source: WDC-SILSO, Royal Observatory of Belgium, Brussels; CC BY-NC 4.0",
     "Source: WDC-SILSO, Royal Observatory of Belgium, Brussels; CC BY-NC 4.0"),
    ("Jean Meeus, Astronomical Algorithms (2. Aufl. 1998)", "https://en.wikipedia.org/wiki/Jean_Meeus",
     "Sonnenort, P, B₀, L₀ und Carrington-Rotation auf der Seite Sonne (im Browser gerechnet, geprüft gegen SunPy)",
     "solar position, P, B₀, L₀ and Carrington rotation on the Sun page (computed in the browser, checked against SunPy)",
     "Formeln, eigene Umsetzung (MIT)", "formulae, own implementation (MIT)"),
    ("ESA/Webb News", "https://esawebb.org/news/",
     "Meldungen und Vorschaubilder auf der Seite Neues (im Browser direkt von esawebb.org)",
     "news items and preview images on the News page (fetched by the browser directly from esawebb.org)",
     "Bilder und Texte CC BY 4.0, Quelle ESA/Webb", "images and texts CC BY 4.0, credit ESA/Webb"),
]


def S_T(lang, de_, en_):
    return de_ if lang == "de" else en_


e_ = html.escape
CSS = (HIER / "stil.css").read_text(encoding="utf-8")
# Versionsstempel fuer stil.css (CSS und Hintergrundbild), damit Browser nach Aenderungen neu laden
_svg = HIER / "hintergrund.svg"
CSS = CSS.replace("hintergrund.svg)", "hintergrund.svg?v=" + hashlib.md5(_svg.read_bytes()).hexdigest()[:8] + ")")
CSS_V = hashlib.md5(CSS.encode()).hexdigest()[:8]
SEITE_JS = (HIER / "seite.js").read_text(encoding="utf-8")
SEITE_JS_V = hashlib.md5(SEITE_JS.encode()).hexdigest()[:8]


# Spendenlink (GitHub Sponsors): nur mit --sponsors bzw. AYEAR_SPONSORS=1 (baue_alles.py --sponsors setzt es fuer alle Teile)
SPONSORS_URL = "https://github.com/sponsors/year-in-the-sky"
SPONSORS = os.environ.get("AYEAR_SPONSORS") == "1"


def spendenlink(lang):
    return (f'<a href="{SPONSORS_URL}">{S_T(lang, "Year in the Sky unterstützen", "Support Year in the Sky")}</a>'
            if SPONSORS else "")


def fusszeile(t, lang, tiefe, zusatz=""):
    """Fusszeile aller Seiten: Quellen, Lizenzhinweis, Impressum, Quellcode (auch von make_interaktiv.py genutzt)"""
    pre = "../" * tiefe + ("en/" if lang == "en" else "")
    sp = spendenlink(lang)
    return (f'<footer class="fuss">{e_(t["fuss"])}{zusatz} {e_(t["lizenz"])}<br>'
            f'<a href="{pre}impressum/">{t["impressum"]}</a> · <a href="{REPO_CODE}">{t["code"]}</a>'
            + (f' · {sp}' if sp else "") + '</footer>')


def sat_url(tiefe, lang):
    return "../" * tiefe + "sat/" + ("en/" if lang == "en" else "")


def kopfnav(t, lang, tiefe, aktiv, andere_url, op=None):
    """Start · Jahre · Himmel · Satelliten · Neues · Sonne · Sprache. tiefe = Ebenen bis zur Wurzel des Repos; op = URL-Praefix
    des Orts (Standard: aktueller Ort; "" auf den Seiten fuer alle Orte)."""
    start = ort_start(tiefe, lang, op)
    himmel = "../" * tiefe + ("en/" if lang == "en" else "") + "himmel/"
    sat = sat_url(tiefe, lang)                   # eigene Project Page year-in-the-sky/sat (nicht im Bau)
    neues = "../" * tiefe + ("en/" if lang == "en" else "") + "news/"
    sonne = "../" * tiefe + ("en/" if lang == "en" else "") + "sonne/"
    punkte = [("start", t["start"], start or "./"), ("jahre", t["jahre"], f"{start}#jahre"),
              ("himmel", t["himmel"], himmel), ("sat", t["sat"], sat), ("neues", t["neues"], neues),
              ("sonne", t["sonne"], sonne)]
    a = "".join(f'<a href="{u}"{" aria-current=\"page\"" if k == aktiv else ""}>{n}</a>' for k, n, u in punkte)
    a += (f'<a href="{andere_url}" lang="{"en" if lang == "de" else "de"}" '
          f'hreflang="{"en" if lang == "de" else "de"}">{t["andere"]}</a>')
    return f'<nav class="kopfnav" aria-label="{S_T(lang, "Hauptnavigation", "Main navigation")}">{a}</nav>'


JS = """
function karte(id, url){
  // gleich eine Ansicht setzen: ohne sie zeichnet Leaflet manche Linien (Zone bis 85°) beim spaeteren fitBounds nicht
  const m = L.map(id, {worldCopyJump:true, scrollWheelZoom:false, maxBoundsViscosity: 1}).setView([30, 0], 2);   // Mausrad erst nach Klick (Seite scrollt sonst nicht)
  m.once('click focus', () => m.scrollWheelZoom.enable());
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    {maxZoom: 18, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'}).addTo(m);
  fetch(url).then(r => r.json()).then(d => {
    const ctl = L.control.layers(null, null, {collapsed: innerWidth < 700}).addTo(m);   // am Handy eingeklappt
    const labels = [];
    let gesamt = null, hatOrt = false;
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
          const mk = st.includes('max') ? L.marker(ll)
            : st.includes('best')            // bester Beobachtungsort: Punkt statt grosser Nadel (verdeckt sonst die Mitte)
              ? L.circleMarker(ll, {radius: 6, color: '#fff', weight: 2, fillColor: '#2a6fdb', fillOpacity: 1})
              : L.circleMarker(ll, {radius: 3, color: '#222', weight: 1, fillOpacity: .8});
          if (f.properties.name && !st.includes('max') && !st.includes('best')) {
            mk.bindTooltip(f.properties.name, {permanent: true, direction: 'right', className: 'lbl'});
            mk.zmin = st === 'partlabel' ? 4 : null;          // Grad der Bedeckung ab Zoom 4 (darunter zu dicht)
            labels.push(mk);
          }
          if (st === 'ort') hatOrt = true;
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
    if (d.ort && !hatOrt)                    // Standort markieren, falls die Karte ihn nicht selbst hat
      L.circleMarker([d.ort.lat, d.ort.lon], {radius: 6, color: '#fff', weight: 2, fillColor: '#d4145a', fillOpacity: 1})
        .bindTooltip(d.ort.name, {permanent: true, direction: 'right', className: 'lbl'}).addTo(m);
    if (gesamt)                              // Rahmen auf ±80° begrenzen (Mercator endet bei 85°)
      gesamt = L.latLngBounds([Math.max(gesamt.getSouth(), -80), gesamt.getWest()], [Math.min(gesamt.getNorth(), 80), gesamt.getEast()]);
    m.fitBounds(gesamt || [[20, -30], [65, 40]]);
    m.setMaxBounds([[-85, -1e3], [85, 1e3]]);   // kein grauer Rand ueber 85° (erst nach fitBounds, sonst zeichnet Leaflet ohne Ansicht)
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
# Logo (Entwurf C): build/site/logo/ wird in die Wurzel der Seite kopiert; favicon.svg = logo_klein.svg, og.png 512 px
LOGO = HIER / "logo"
LOGO_V = hashlib.md5(b"".join(p.read_bytes() for p in sorted(LOGO.glob("*")))).hexdigest()[:8] if LOGO.exists() else "0"

# ---------------------------------------------------------------- Orte
# Ortsliste data/orte.json; der Standardort ("standard", Kiel) liegt in der Wurzel (/<J>/), weitere unter /<id>/<J>/.
KIEL = {"id": "kiel", "kuerzel": "KIELSTW", "name_de": "Kiel", "name_en": "Kiel",
        "lang_de": "Sternwarte der HAW Kiel", "lang_en": "Observatory of Kiel University of Applied Sciences",
        "lat": 54.3333, "lon": 10.1803, "hoehe": 20, "tz": "Europe/Berlin",
        "region_de": "Norddeutschland", "region_en": "Northern Germany"}
ORTE = [KIEL]
STANDARD = "kiel"                         # Ort in der Wurzel ("standard" in orte.json)
ORT = KIEL
OP = ""                                   # URL-Praefix des Orts: "" fuer den ersten, sonst "<id>/"


def lade_orte(pfad):
    global ORTE, STANDARD
    if pfad and pathlib.Path(pfad).exists():
        liste = json.loads(pathlib.Path(pfad).read_text(encoding="utf-8"))
        ORTE = liste["orte"]
        STANDARD = liste.get("standard", ORTE[0]["id"])
        ORTE.sort(key=lambda o: o["id"] != STANDARD)          # Standardort zuerst (Ortswahl, Sitemap)
    return ORTE


def praefix(o):
    return "" if o["id"] == STANDARD else o["id"] + "/"


def kurz(o, lang):
    """kurzer Ortsname fuer Titel und enge Stellen (orte.json: kurz_<lang>), sonst lang_<lang>, zuletzt name_<lang>
    (wie make_interaktiv.py)"""
    return o.get("kurz_" + lang) or o.get("kurz") or o.get("lang_" + lang) or o["name_" + lang]


def setze_ort(o):
    """Ort fuer alle folgenden Seiten; passt Titel, Unterzeile und 'Als Naechstes ueber' an."""
    global ORT, OP
    ORT, OP = o, praefix(o)
    for lang in ("de", "en"):
        t, name = T[lang], o["name_" + lang]
        reg = o.get("region_" + lang) or name
        z = zonen_text(o["tz"], lang)
        t["titel"] = S_T(lang, f"Himmel über {reg} und Regionen der Erde", f"Sky over {reg} and regions of the Earth")
        t["unter"] = S_T(lang, f"Year in the Sky {{j}} · Zeiten {z} für {kurz(o, lang)}",
                         f"Year in the Sky {{j}} · times {z} for {kurz(o, lang)}")
        t["start_text"] = S_T(lang, f"gerechnet für: {o.get('lang_de') or name} · Zeiten {z}",
                              f"computed for: {o.get('lang_en') or name} · times {z}")
        t["naechste"] = S_T(lang, f"Als Nächstes über {name}", f"Coming up over {name}")
        t["ortname"] = name
        t["ortkurz"] = kurz(o, lang)


def w(tiefe):
    return "../" * tiefe


def ort_start(tiefe, lang, op=None):
    """relativer Pfad zur Startseite des Orts (Kiel: / bzw. /en/, sonst /<id>/ bzw. /<id>/en/)"""
    return w(tiefe) + (OP if op is None else op) + ("en/" if lang == "en" else "")


def geteilt(tiefe, lang, name):
    """relativer Pfad zu einer Seite fuer alle Orte (himmel/, impressum/)"""
    return w(tiefe) + ("en/" if lang == "en" else "") + name


def kopf_meta(beschr, pfad_de, pfad_en, lang):
    """Beschreibung, kanonische Adresse und Sprachfassungen (hreflang) fuer Suchmaschinen"""
    eigen = pfad_de if lang == "de" else pfad_en
    return (f'<meta name="description" content="{e_(beschr)}">\n'
            f'<link rel="canonical" href="{BASIS}{eigen}">\n'
            f'<link rel="alternate" hreflang="de" href="{BASIS}{pfad_de}">\n'
            f'<link rel="alternate" hreflang="en" href="{BASIS}{pfad_en}">\n'
            f'<link rel="alternate" hreflang="x-default" href="{BASIS}{pfad_de}">\n'
            f'<meta property="og:title" content="{{titel}}">\n'
            f'<meta property="og:description" content="{e_(beschr)}">\n'
            f'<meta property="og:url" content="{BASIS}{eigen}">\n<meta property="og:type" content="website">\n'
            f'<meta property="og:locale" content="{"de_DE" if lang == "de" else "en_GB"}">\n'
            f'<meta property="og:image" content="{BASIS}og.png">\n<meta property="og:image:width" content="512">\n'
            f'<meta property="og:image:height" content="512">')


def seite(kopf_titel, lang, inhalt, t, tiefe, meta="", js="", kopf_zusatz=""):
    """tiefe = Ebenen bis zur Wurzel des Repos (fuer stil.css, seite.js)"""
    pre = w(tiefe)
    meta = meta.replace("{titel}", e_(kopf_titel))
    # Logo links im Titel, als Link zur Startseite (erste h1 im Kopf)
    start = pre + ("en/" if lang == "en" else "")
    logo = (f'<a class="logo" href="{start}" aria-label="{S_T(lang, "Startseite", "Home page")}">'
            f'<img src="{pre}logo.svg?v={LOGO_V}" alt="" width="40" height="40"></a>')
    i = inhalt.find("<header")
    j = inhalt.find("<h1", i) if i >= 0 else -1
    if j >= 0:
        k = inhalt.find(">", j) + 1
        inhalt = inhalt[:k] + logo + inhalt[k:]
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="msvalidate.01" content="339094EED65F6CF83B2E66010290F10C">
<title>{e_(kopf_titel)}</title>
<link rel="icon" href="{pre}favicon.svg?v={LOGO_V}" type="image/svg+xml">
<link rel="icon" href="{pre}favicon-32.png?v={LOGO_V}" sizes="32x32" type="image/png">
<link rel="icon" href="{pre}favicon-16.png?v={LOGO_V}" sizes="16x16" type="image/png">
<link rel="apple-touch-icon" href="{pre}apple-touch-icon.png?v={LOGO_V}">
{meta}
<link rel="stylesheet" href="{pre}stil.css?v={CSS_V}">
<script>document.documentElement.classList.add('js')</script>
{kopf_zusatz}</head>
<body>
<a class="sprung" href="#inhalt">{t["sprung"]}</a>
{inhalt}
<script src="{pre}seite.js?v={SEITE_JS_V}"></script>
{js}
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


ZIEL = None
MONDSEITE = False                         # /<J>/monde/ gebaut (main setzt es vor den Jahresseiten)


def version(name, ordner="karten"):
    """Kurzer Inhalts-Hash als ?v=..., damit Browser (GitHub Pages: max-age 600) neue Daten sofort laden"""
    p = ZIEL / ordner / name if ZIEL else None
    return hashlib.md5(p.read_bytes()).hexdigest()[:8] if p and p.exists() else "0"


def groesse(p, lang="de"):
    n = p.stat().st_size if p.exists() else 0
    s = f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{max(1, round(n / 1024))} kB"
    return s.replace(".", ",") if lang == "de" else s


WT = {"de": ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]}


def tag_text(t, lang):
    return f"{t.day}. {MON_K[lang][t.month - 1]}" if lang == "de" else f"{t.day} {MON_K[lang][t.month - 1]}"


def nacht_text(e, lang):
    """'12./13. Aug.' (Abenddatum e['nacht'] und der Morgen danach) oder None"""
    if not e.get("nacht"):
        return None
    d0 = dt.date.fromisoformat(e["nacht"])
    d1 = d0 + dt.timedelta(days=1)
    if d0.month != d1.month:
        return f"{tag_text(d0, lang)}/{tag_text(d1, lang)}"
    return f"{d0.day}./{tag_text(d1, lang)}" if lang == "de" else f"{d0.day}/{tag_text(d1, lang)}"


def uhr_text(e, t, lang):
    """Uhrzeit, bei Planeten die Tageszeit statt einer Minute; mit Feld nacht: 'Nacht, gegen 3 Uhr'"""
    if e.get("nacht"):
        if e["art"] == "opposition":
            return S_T(lang, "ganze Nacht", "all night")
        n = S_T(lang, "Nacht", "night")
        if e.get("beste_zeit"):                  # Ortszeit mit dem Versatz des Ereignisses
            b = dt.datetime.fromisoformat(e["beste_zeit"].replace("Z", "+00:00")).astimezone(t.tzinfo)
            hh = (b + dt.timedelta(minutes=30)).hour
            return n + S_T(lang, f", gegen {hh} Uhr", f", around {hh:02d}:00")
        return n
    if e["art"] == "ausbruch_nacht":           # nur die Nacht ist vorhergesagt
        return S_T(lang, "nachts", "at night")
    if e["typ"] == "pla":
        return {"opposition": S_T(lang, "ganze Nacht", "all night"), "beste_a": S_T(lang, "abends", "evening"),
                "beste_m": S_T(lang, "morgens", "morning")}.get(e["art"], "")
    return f"{t:%H:%M}"


def zeit_ort(e, lang):
    """'Mo 2. Aug. · 11:10' (Hoehepunkte)"""
    t = dt.datetime.fromisoformat(e["ortszeit"])
    u = uhr_text(e, t, lang)
    if nacht_text(e, lang):
        return f"{nacht_text(e, lang)} · {u}"
    return f"{WT[lang][t.weekday()]} {tag_text(t, lang)}" + (f" · {u}" if u else "")


def sicht_text(e, lang):
    k, name = e["sicht"], ORT["name_" + lang]
    if k == "ja":
        if e["typ"] == "fin" and e["art"].startswith("sofi") and e["art"] != "sofi_partiell":
            return S_T(lang, f"{name}: partiell", f"{name}: partial")
        h, r = e.get("hoehe"), e.get("richtung_" + lang)
        if r is None or h is None:
            return name
        return f"{name}: " + ("Radiant " if e["typ"] == "met" else "") + f"{r}, {round(h)}°"
    if k == "nah":
        return S_T(lang, f"Pfad nahe {name}", f"path near {name}")
    if k == "nein":
        return S_T(lang, f"in {name} nicht sichtbar", f"not visible from {name}")
    return ""


def chip(a, lang):
    return f'<span class="chip {a}">{AUSR[a][0 if lang == "de" else 1]}</span>'


def pdf_zu(kuerzel, j, dateien, lang):
    if not kuerzel:
        return None
    for d in dateien:
        if d.endswith(".pdf") and not d.endswith("_EN.pdf") and (fnmatch.fnmatch(d, f"{kuerzel}_*_{j}.pdf")
                                                                 or d == f"{kuerzel}_{j}.pdf"):
            return fassung(d, lang, dateien)
    return None


def himmel_link(e, tiefe, lang):
    q = f'?t={e.get("beste_zeit") or e["utc"]}' + (f'&amp;az={e["azimut"]}' if e.get("azimut") is not None else "")
    if e["typ"] == "met" and e.get("azimut") is not None and (e.get("hoehe") or 0) > 35:
        # hoher Radiant: Blick so weit heben, dass er im Bild liegt (Ansicht reicht etwa 25 Grad ueber die Mitte)
        q += f'&amp;alt={min(60, round(e["hoehe"] - 15))}'
    if OP:                                     # anderer Ort: Kennung aus orte.json (Kiel ist Standard der Ansicht)
        q += f'&amp;ort={ORT["id"]}'
    return geteilt(tiefe, lang, "himmel/") + q


def ereignis_li(e, lang, j, dateien, karten_ids, pfad, tiefe):
    de = lang == "de"
    a = e.get("ausr") if e["sicht"] != "nein" else None     # kein Chip bei „nicht sichtbar“ oder ohne Ausruestung
    d = {"typ": e["typ"], "sicht": e["sicht"], "ausr": a or "", "utc": e["utc"]}
    m = e["mag"] if e.get("mag") is not None else e.get("mag_obj")     # mag_obj: Helligkeit eines schwachen Planeten
    if m is not None:
        d["mag"] = f'{m:.1f}'
    for k in ("beginn", "ende"):
        if e.get(k):
            d[k] = e[k]
    attrs = " ".join(f'data-{k}="{e_(v)}"' for k, v in d.items())
    links = []
    pdf = pdf_zu(e.get("pdf"), j, dateien, lang)
    if pdf:
        links.append(f'<li><a href="{pfad}{pdf}">PDF</a></li>')
    if e.get("karte"):
        # "SOFI_2026…" passt als Anfang; "OCCULT_Planeten" steht fuer OCCULT_<ORT>_<J>_Planeten (Anfang und Ende)
        kopf, _, rest = e["karte"].partition("_")
        k = next((i for i in karten_ids if i.startswith(e["karte"])), None) or \
            next((i for i in karten_ids if rest and i.startswith(kopf + "_") and i.endswith("_" + rest)), None)
        if k:
            links.append(f'<li><a href="#karte-{k}">{S_T(lang, "Karte", "Map")}</a></li>')
    if e["sicht"] in ("ja", "nah") and e["typ"] != "mond":
        links.append(f'<li><a href="{himmel_link(e, tiefe, lang)}">{S_T(lang, "Himmelsansicht", "Sky view")}</a></li>')
    if e["typ"] in ("pla", "mond"):
        links.append(f'<li><a href="interaktiv/?t={e["utc"]}">{S_T(lang, "Interaktiv", "Interactive")}</a></li>')
    if e["typ"] == "trab" and e.get("objekt") in ("JUPITER", "SATURN") and MONDSEITE:
        m = int(e["ortszeit"][5:7])
        links.append(f'<li><a href="monde/#{e["objekt"].lower()}-m{m:02d}">'
                     f'{S_T(lang, "Lage der Monde", "Positions of the moons")}</a></li>')
    if e["sicht"] == "ja":
        links.append(f'<li><button type="button" data-ics>{S_T(lang, "In den Kalender", "Add to calendar")}</button></li>')
    links.append(f'<li><a href="#e-{e["id"]}">{S_T(lang, "Link auf diesen Eintrag", "Link to this entry")}</a></li>')
    zus = []
    # Dauer: bei Finsternissen nur der von hier sichtbare Teil (MoFi sicht_von/bis, SoFi beginn/ende = sichtbarer Teil)
    v0, v1 = (e.get("sicht_von"), e.get("sicht_bis")) if e.get("sicht_von") else (e.get("beginn"), e.get("ende"))
    if v0 and v1 and e["typ"] in ("fin", "bed") and e["sicht"] != "nein":
        b0 = dt.datetime.fromisoformat(v0.replace("Z", "+00:00"))
        b1 = dt.datetime.fromisoformat(v1.replace("Z", "+00:00"))
        zus.append((S_T(lang, "von hier sichtbar ", "visible from here for ") if e["typ"] == "fin" else
                    S_T(lang, "Dauer ", "Duration ")) + f"{(b1 - b0).seconds // 60} min")
    if e.get("vorlaeufig"):
        zus.append(S_T(lang, "vorläufig", "provisional"))
    t = dt.datetime.fromisoformat(e["ortszeit"])
    u = uhr_text(e, t, lang)
    nt = nacht_text(e, lang)
    return (f'<li id="e-{e["id"]}" {attrs}><details><summary><span class="dat"><time datetime="{e["ortszeit"]}">'
            f'{nt or tag_text(t, lang)}</time><small>{u if nt else WT[lang][t.weekday()] + (" " + u if u else "")}</small></span>'
            f'<span><span class="titel">{e_(e["titel_" + lang])}</span><span class="d">{chip(a, lang) if a else ""}'
            f'{e_(sicht_text(e, lang))}</span></span></summary>'
            f'<div class="innen">' + (f'<p>{e_(e["text_" + lang])}</p>' if e.get("text_" + lang) else '')
            + (f'<p class="leise">{e_(" · ".join(zus))}</p>' if zus else "")
            + f'<ul>{"".join(links)}</ul></div></details></li>')


def jahresband(K, heute, lang, j):
    """SVG: dunkle Stunden je Nacht (ohne Mond), Vollmonde, Hoehepunkte; Klick springt zum Monat (seite.js)"""
    W, H = 732, 64
    start = dt.date(j, 1, 1)
    tag = lambda iso: (dt.date.fromisoformat(iso[:10]) - start).days
    def tip(n):                                  # Tooltip je Nacht: Datum und dunkle Stunden ohne Mond
        d = dt.date.fromisoformat(n["d"])
        h = f'{n["dh"]:.1f}'.replace(".", "," if lang == "de" else ".")
        return S_T(lang, f"{tag_text(d, lang)}: {h} h dunkel ohne Mond", f"{tag_text(d, lang)}: {h} h dark without Moon")
    bars = "".join(f'<rect x="{i * 2}" y="{H - 4 - n["dh"] / 11 * (H - 18):.1f}" width="2" '
                   f'height="{n["dh"] / 11 * (H - 18):.1f}"><title>{e_(tip(n))}</title></rect>'
                   for i, n in enumerate(heute["naechte"]) if n["dh"] > 0)
    vm = "".join(f'<circle cx="{tag(e["ortszeit"]) * 2 + 1}" cy="6" r="3.2"/>'
                 for e in K["ereignisse"] if e["typ"] == "mond" and e["art"].startswith("vollmond"))
    hp = {e["id"]: e for e in K["ereignisse"]}
    mk = "".join(f'<path d="M{tag(hp[i]["ortszeit"]) * 2 + 1 - 5},{H} l5,-8 l5,8z"/>' for i in K["hoehepunkte"])
    tk = "".join(f'<line x1="{tag(f"{j}-{m:02d}-01") * 2}" x2="{tag(f"{j}-{m:02d}-01") * 2}" y1="12" y2="{H}"/>'
                 for m in range(2, 13))
    # Hoehenskala: Hilfslinien bei 4 und 8 h, beschriftet am rechten Rand
    sk = "".join(f'<line x1="0" x2="{W}" y1="{H - 4 - h / 11 * (H - 18):.1f}" y2="{H - 4 - h / 11 * (H - 18):.1f}"/>'
                 for h in (4, 8))
    skt = "".join(f'<text x="{W - 3}" y="{H - 4 - h / 11 * (H - 18) - 2:.1f}" text-anchor="end">{h} h</text>' for h in (4, 8))
    svg = (f'<svg viewBox="0 0 {W} {H}" data-jahr="{j}" aria-hidden="true" focusable="false">'
           f'<g stroke="var(--leise)" stroke-width=".6" stroke-dasharray="3 3" opacity=".7">{sk}</g>'
           f'<g fill="var(--band)" opacity=".55">{bars}</g><g stroke="var(--rand)" stroke-width="1">{tk}</g>'
           f'<g fill="var(--leise)" font-size="9" font-family="system-ui,sans-serif">{skt}</g>'
           f'<g fill="none" stroke="var(--text)" stroke-width="1.2">{vm}</g><g fill="var(--gold)">{mk}</g></svg>')
    leg = S_T(lang, '<span><i style="background:var(--band);opacity:.55"></i>dunkle Stunden je Nacht (Sonne unter −18°, '
                    'Mond unter dem Horizont; Linien bei 4 und 8 h)</span><span>○ Vollmond</span><span><i style="width:0;height:0;border-radius:0;border-left:.4rem solid transparent;border-right:.4rem solid transparent;border-bottom:.65rem solid var(--gold)"></i>'
                    'Höhepunkt</span>',
              '<span><i style="background:var(--band);opacity:.55"></i>dark hours per night (Sun below −18°, Moon '
              'below the horizon; lines at 4 and 8 h)</span><span>○ full Moon</span><span><i style="width:0;height:0;border-radius:0;border-left:.4rem solid transparent;border-right:.4rem solid transparent;border-bottom:.65rem solid var(--gold)"></i>'
              'highlight</span>')
    mon = "".join(f'<a href="#m{m:02d}">{MON_K[lang][m - 1].rstrip(".")}</a>' for m in range(1, 13))
    return (f'<div class="band">{svg}<div class="legende" aria-hidden="true">{leg}</div>'
            f'<nav class="monate" aria-label="{S_T(lang, "Monate", "Months")}">{mon}</nav></div>')


LAND = HIER / "land110.json"           # Natural Earth 1:110 Mio. (gemeinfrei), vereinfacht; seite.js zeichnet es ein
LAND_V = hashlib.md5(LAND.read_bytes()).hexdigest()[:8] if LAND.exists() else "0"

# Legende je Kartenart: (Farbe, Form, Text DE, Text EN); Form "f" = Flaeche, "l" = Linie, "p" = Punkt
LEGENDE = {
    "sofi": [("#c00000", "f", "Zentralzone: hier total bzw. ringförmig", "central zone: total or annular here"),
             ("#000000", "l", "Zentrallinie", "central line"),
             ("#e08020", "l", "Dauer der Zentralphase (Minuten)", "duration of the central phase (minutes)"),
             ("#2060b0", "l", "partiell: höchstens bedeckter Anteil des Sonnendurchmessers, 10 % … 90 %",
              "partial: largest fraction of the Sun's diameter covered, 10 % … 90 %"),
             ("#e08020", "d", "gestrichelt: größte Phase bei Sonnenauf- bzw. -untergang (in der Karte)",
              "dashed: maximum at sunrise or sunset (in the map)")],
    "asteroiden": [("#30b030", "f", "Schattenpfad, von dort beobachtbar", "shadow path, observable there"),
                   ("#909090", "f", "Schattenpfad, aber Tag oder Stern zu tief", "shadow path, but daytime or star too low"),
                   ("#1f6f1f", "l", "Rand des Schattens", "edge of the shadow"),
                   ("#000000", "l", "Mittellinie", "centre line"),
                   ("#2a6fdb", "p", "nächster Beobachtungsort je Ereignis (Karte)", "nearest observing site per event (map)"),
                   ("#1f2f8f", "l", "Umkreis 300 km", "300 km radius")],
    "planeten": [("#30b030", "f", "Zone der Bedeckung, beobachtbar", "occultation zone, observable"),
                 ("#909090", "f", "bedeckt, aber Tag oder Planet unter dem Horizont",
                  "occulted, but daytime or planet below the horizon"),
                 ("#7a4b00", "l", "Uhrzeit der Bedeckung", "time of the occultation")],
}
# Namen zur Orientierung in der Kartenvorschau (Reihenfolge = Vorrang)
GEO_NAMEN = [(15, 52, "Europa", "Europe"), (20, 8, "Afrika", "Africa"), (-100, 45, "Nordamerika", "North America"),
             (-60, -15, "Südamerika", "South America"), (90, 45, "Asien", "Asia"), (134, -25, "Australien", "Australia"),
             (-40, 75, "Grönland", "Greenland"), (-35, 35, "Atlantik", "Atlantic"), (-150, 15, "Pazifik", "Pacific"),
             (165, 25, "Pazifik", "Pacific"), (75, -20, "Indischer Ozean", "Indian Ocean"), (0, 85, "Arktis", "Arctic"),
             (45, 24, "Arabien", "Arabia"), (-3, 40, "Spanien", "Spain"), (-1, 47, "Frankreich", "France"),
             (5, 59, "Nordsee", "North Sea"), (20, 64, "Skandinavien", "Scandinavia"), (15, 37, "Mittelmeer", "Mediterranean"),
             (-18, 65, "Island", "Iceland"), (172, -41, "Neuseeland", "New Zealand"), (160, -35, "Tasmansee", "Tasman Sea"),
             (-150, -30, "Südpazifik", "South Pacific"), (-15, -25, "Südatlantik", "South Atlantic"),
             (146, -30, "Australien", "Australia"), (174, -38, "Neuseeland", "New Zealand"), (0, -75, "Antarktis", "Antarctica"),
             (90, -78, "Antarktis", "Antarctica"), (-90, -78, "Antarktis", "Antarctica"), (180, -82, "Antarktis", "Antarctica"),
             (60, -60, "Südpolarmeer", "Southern Ocean"), (-60, -60, "Südpolarmeer", "Southern Ocean"),
             (150, -60, "Südpolarmeer", "Southern Ocean"), (-150, -60, "Südpolarmeer", "Southern Ocean"),
             (-70, -50, "Patagonien", "Patagonia"), (20, -32, "Südafrika", "South Africa")]
HINWEIS = {"planeten": ("Die Vorschau zeigt das erste Ereignis; alle Ereignisse in der Karte.",
                        "The preview shows the first event; all events in the map.")}


def karten_vorschau(geo, ort, art, lang):
    """Statische SVG-Vorschau einer Karte aus dem GeoJSON (Rahmen-Ordner): Plattkarte mit Gradnetz, Land (Natural
    Earth, von seite.js aus land110.json eingezeichnet), Pfaden, dem Ort als Punkt und einer Legende"""
    import math
    de = lang == "de"
    fs = [f for o in geo["ordner"] if o.get("sichtbar", True) for f in o["geojson"]["features"]]
    rahmen = [f for o in geo["ordner"] if o.get("rahmen") and o.get("sichtbar", True) for f in o["geojson"]["features"]]
    pts = []
    for f in rahmen or fs:
        g = f["geometry"]
        cs = [g["coordinates"]] if g["type"] == "Point" else g["coordinates"] if g["type"] == "LineString" \
            else [p for r in g["coordinates"] for p in r]
        pts += cs
    if not pts:
        return ""
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    # den Ort mit in den Ausschnitt, wenn er nicht weit weg liegt (zeigt, wo der Pfad relativ zu ihm ist)
    if art == "planeten" or x0 - 25 <= ort["lon"] <= x1 + 25 and y0 - 25 <= ort["lat"] <= y1 + 25:
        x0, x1 = min(x0, ort["lon"] - 2), max(x1, ort["lon"] + 2)
        y0, y1 = min(y0, ort["lat"] - 1.5), max(y1, ort["lat"] + 1.5)
    dx, dy = max(x1 - x0, 4), max(y1 - y0, 3)
    x0, x1, y0, y1 = x0 - dx * .08, x1 + dx * .08, max(-89, y0 - dy * .1), min(89, y1 + dy * .1)
    W = 800
    # Seitenverhaeltnis 0,4 … 0,65: sehr flache oder hohe Ausschnitte werden erweitert statt verzerrt
    for _ in range(3):
        k = math.cos(math.radians((y0 + y1) / 2))
        r = (y1 - y0) / ((x1 - x0) * k)
        if r < .4:
            d = ((x1 - x0) * k * .4 - (y1 - y0)) / 2
            y0, y1 = y0 - d, y1 + d
            if y0 < -89:
                y0, y1 = -89, y1 + (-89 - y0)
            if y1 > 89:
                y0, y1 = max(-89, y0 - (y1 - 89)), 89
        elif r > .65:
            d = ((y1 - y0) / (.65 * k) - (x1 - x0)) / 2
            x0, x1 = x0 - d, x1 + d
    H = max(200, min(520, round(W * (y1 - y0) / ((x1 - x0) * k))))
    X = lambda lon: (lon - x0) / (x1 - x0) * W
    Y = lambda lat: (y1 - lat) / (y1 - y0) * H
    P = lambda p: f"{X(p[0]):.0f},{Y(p[1]):.0f}"

    def linie(cs):
        """auf ganze Pixel gerundet, Punkte unter 3 px Abstand weglassen (Vorschau, nicht Karte)"""
        aus, letzt = [], None
        for q in cs:
            x, y = X(q[0]), Y(q[1])
            if letzt is None or abs(x - letzt[0]) + abs(y - letzt[1]) >= 3:
                aus.append(f"{x:.0f},{y:.0f}")
                letzt = (x, y)
        if cs and aus[-1] != P(cs[-1]):
            aus.append(P(cs[-1]))
        return " ".join(aus)
    teile = []
    netz = max(1, round((x1 - x0) / 8 / 5) * 5) if x1 - x0 > 10 else 1
    for gl in range(int(x0 // netz) * netz, int(x1) + 1, netz):
        teile.append(f'<line x1="{X(gl):.1f}" x2="{X(gl):.1f}" y1="0" y2="{H}"/>')
    for gb in range(int(y0 // netz) * netz, int(y1) + 1, netz):
        teile.append(f'<line y1="{Y(gb):.1f}" y2="{Y(gb):.1f}" x1="0" x2="{W}"/>')
    form = []
    for f in fs:
        g, p = f["geometry"], f["properties"]
        farbe = p.get("farbe", "#333")
        if g["type"] == "Polygon":
            form.append(f'<polygon points="{linie(g["coordinates"][0])}" fill="{p.get("flaeche", farbe)}" '
                        f'fill-opacity="{max(p.get("deckkraft", .2), .25)}" stroke="{farbe}" stroke-width="1"/>')
        elif g["type"] == "LineString" and p.get("breite", 1) != 0:
            form.append(f'<polyline points="{linie(g["coordinates"])}" fill="none" stroke="{farbe}" '
                        f'stroke-width="{min(p.get("breite", 1.5), 3)}"'
                        + (' stroke-dasharray="8 6"' if "weg" in (p.get("stil") or "") else "") + '/>')
    # Werte an den Linien: Bedeckung (partlabel) bis zu zweimal je Wert, Dauer (dauerlabel) einmal; nahe der Bildmitte,
    # ohne Ueberlappung mit schon gesetzten Werten
    # belegte Textkaesten (Mitte x, y, halbe Breite); der Ort mit seiner Beschriftung zuerst
    ox0, oy0 = min(max(X(ort["lon"]), 18), W - 18), min(max(Y(ort["lat"]), 18), H - 18)
    gesetzt = [(ox0 + (-90 if ox0 > W / 2 else 90), oy0, 140)]
    frei = lambda x, y, hw: all(abs(x - a) > hw + b_ + 8 or abs(y - b) > 22 for a, b, b_ in gesetzt)
    # einige geografische Namen zur Orientierung (nur innerhalb, ohne Ueberlappung, nicht auf Pfad oder Zone)
    pfad = [(X(q[0]), Y(q[1])) for f in fs if f["properties"].get("stil") not in ("part", "dauer")
            for q in (f["geometry"]["coordinates"] if f["geometry"]["type"] == "LineString" else
                      f["geometry"]["coordinates"][0] if f["geometry"]["type"] == "Polygon" else [])]
    geo_n = 0
    for lon, lat, n_de, n_en in GEO_NAMEN:
        if geo_n >= 4:
            break
        lon = min((lon + v for v in (-360, 0, 360)), key=lambda l: abs(l - (x0 + x1) / 2))   # Datumsgrenze
        x, y = X(lon), Y(lat)
        t = n_de if de else n_en
        if any(t in z for z in form[-geo_n:] if geo_n):         # derselbe Name an zweiter Stelle
            continue
        hw = len(t) * 5 + 6
        rand = len(t) * 9 + 6                  # halbe Breite in Handy-Schrift (stil.css), damit nichts am Rand abbricht
        if rand <= x <= W - rand and 20 <= y <= H - 14 and frei(x, y, hw)                 and all(abs(x - a) > hw + 10 or abs(y - 5 - b) > 22 for a, b in pfad):
            form.append(f'<text class="geo" x="{x:.0f}" y="{y:.0f}" text-anchor="middle">{e_(t)}</text>')
            gesetzt.append((x, y, hw))
            geo_n += 1
    for stil, klasse, mal in (("dauerlabel", "wert dauer", 1), ("partlabel", "wert", 2)):
        kand = {}
        for f in fs:
            g, p = f["geometry"], f["properties"]
            if g["type"] == "Point" and p.get("stil") == stil and p.get("name"):
                x, y = X(g["coordinates"][0]), Y(g["coordinates"][1])
                if 36 <= x <= W - 36 and 18 <= y <= H - 12:
                    kand.setdefault(p["name"], []).append(((x - W / 2) ** 2 + (y - H / 2) ** 2, x, y))
        for n, ks in kand.items():
            ks.sort()
            wahl = []
            for _, x, y in ks:
                hw = len(n) * 4 + 4
                if len(wahl) < mal and frei(x, y, hw) and all((x - a) ** 2 + (y - b) ** 2 > 160 ** 2 for a, b in wahl):
                    wahl.append((x, y))
                    gesetzt.append((x, y, hw))
            # am Handy entfallen (stil.css, Klasse zwei) die zweite Beschriftung je Wert und jeder zweite Dauerwert
            zahl = int("".join(c for c in n if c.isdigit()) or 0)
            ungerade = zahl % 2 == 0 if stil == "dauerlabel" else zahl % 20 == 0    # Handy: 1, 3, 5 min; 10, 30, 50 %
            for i, (x, y) in enumerate(wahl):
                form.append(f'<text class="{klasse}{" zwei" if i or ungerade else ""}" x="{x:.0f}" y="{y + 4:.0f}" '
                            f'text-anchor="middle">{e_(n)}</text>')
    # Ort als Punkt mit Namen (liegt er ausserhalb, ein Pfeil am Rand mit Namen)
    name = kurz(ort, lang)
    ox, oy = X(ort["lon"]), Y(ort["lat"])
    if 0 <= ox <= W and 0 <= oy <= H:
        links = ox > W - 160
        form.append(f'<g class="ort"><circle cx="{ox:.0f}" cy="{oy:.0f}" r="6" fill="#d4145a" stroke="#fff" '
                    f'stroke-width="2"/><text x="{ox + (-10 if links else 10):.0f}" y="{oy + 5:.0f}" '
                    f'text-anchor="{"end" if links else "start"}">{e_(name)}</text></g>')
    else:
        # Pfeil am Rand in Richtung des Orts, kein Punkt (sonst saehe es aus, als laege der Ort dort)
        cx, cy = min(max(ox, 18), W - 18), min(max(oy, 18), H - 18)
        w = math.degrees(math.atan2(oy - cy, ox - cx))
        wo = S_T(lang, f"{e_(name)}<tspan class=\"zwei\">: außerhalb dieses Ausschnitts</tspan>",
                 f"{e_(name)}<tspan class=\"zwei\">: outside this map section</tspan>")
        tx, ty = cx + (-16 if cx > W / 2 else 16), cy + (22 if cy < 40 else -12)
        form.append(f'<g class="ort"><path d="M12,0 L-6,-8 L-6,8z" transform="translate({cx:.0f},{cy:.0f}) rotate({w:.0f})" '
                    f'fill="#d4145a" stroke="#fff" stroke-width="1.5"/><text x="{tx:.0f}" y="{ty:.0f}" '
                    f'text-anchor="{"end" if cx > W / 2 else "start"}">{wo}</text></g>')
    svg = (f'<svg viewBox="0 0 {W} {H}" role="img" data-box="{x0:.3f} {x1:.3f} {y0:.3f} {y1:.3f}" '
           f'data-land="{{W}}land110.json?v={LAND_V}" aria-label="{S_T(lang, "Kartenvorschau", "Map preview")}">'
           f'<rect width="{W}" height="{H}" class="meer"/><g class="land"></g>'
           f'<g class="netz">{"".join(teile)}</g>{"".join(form)}</svg>')
    leg = []
    for farbe, f_, t_de, t_en in LEGENDE.get(art, []):
        zeichen = (f'<i class="fl" style="background:{farbe}"></i>' if f_ == "f" else
                   f'<i class="pu" style="background:{farbe}"></i>' if f_ == "p" else
                   f'<i class="li" style="border-color:{farbe};border-top-style:dashed"></i>' if f_ == "d" else
                   f'<i class="li" style="border-color:{farbe}"></i>')
        leg.append(f'<li>{zeichen}{e_(t_de if de else t_en)}</li>')
    leg.append(f'<li><i class="pu"></i>{e_(name)}</li>' if 0 <= ox <= W and 0 <= oy <= H else
               f'<li><i class="pf"></i>{e_(S_T(lang, f"Richtung {name} (außerhalb des Ausschnitts)", f"direction of {name} (outside the section)"))}</li>')
    leg.append(f'<li><i class="fl land"></i>{S_T(lang, "Land (Natural Earth)", "land (Natural Earth)")}</li>')
    h = HINWEIS.get(art)
    return (svg + '<ul class="kleg">' + "".join(leg) + '</ul>'
            + (f'<p class="leise">{e_(h[0] if de else h[1])}</p>' if h else ""))


def jahresseite(j, lang, dateien, karten, site, K, heute, jahre):
    t = T[lang]
    de = lang == "de"
    tiefe = len(OP and [1]) + (2 if lang == "en" else 1)
    pfad = "../dateien/" if lang == "en" else "dateien/"
    kp = "../karten/" if lang == "en" else "karten/"
    en_ = "en/" if lang == "en" else ""
    hoch = "../" if lang == "en" else ""
    vor, nach = (str(int(j) - 1) in jahre), (str(int(j) + 1) in jahre)
    jw = (f'<nav class="jahrwahl" aria-label="{S_T(lang, "Jahrgänge", "Years")}">'
          + (f'<a href="../{hoch}{int(j) - 1}/{en_}" rel="prev">‹ {int(j) - 1}</a>'
             if vor else f'<span aria-disabled="true">‹ {int(j) - 1}</span>')
          + f'<a href="{ort_start(tiefe, lang)}#jahre">{t["zurueck"]}</a>'
          + (f'<a href="../{hoch}{int(j) + 1}/{en_}" rel="next">{int(j) + 1} ›</a>'
             if nach else f'<span aria-disabled="true">{int(j) + 1} ›</span>') + '</nav>')
    andere = "../" if lang == "en" else "en/"
    h = [f'<header><div class="innen">{kopfnav(t, lang, tiefe, "jahre", andere)}'
         f'<h1>{e_(t["titel"])} <span class="jahr">{j}</span></h1>'
         f'<p>{e_(t["unter"].format(j=j))}</p>{jw}</div></header><main id="inhalt">']
    h.append('<p class="leise">' + " · ".join(
        f'<a href="#{a}">{n}</a>' for a, n in (("ereignisse", t["liste"]), ("themen", t["ergebnisse"]),
                                               ("karten", t["karten"])) if a != "karten" or karten)
             + f' · <a href="interaktiv/">{S_T(lang, "Planeten und Mond interaktiv", "Planets and Moon, interactive")}</a>'
             + (f' · <a href="monde/">{S_T(lang, "Jupiter- und Saturnmonde", "Moons of Jupiter and Saturn")}</a>'
                if MONDSEITE else "") + '</p>')
    if K:
        E = {e["id"]: e for e in K["ereignisse"]}
        karten_ids = [k[2].replace(".geojson", "").replace("_EN", "") for k in karten]
        # Hoehepunkte als Kacheln
        h.append(f'<section aria-labelledby="h-hoehe"><h2 id="h-hoehe">{e_(t["hoehepunkte"].format(j=j))}</h2>'
                 '<div class="hoehe">')
        for i in K["hoehepunkte"]:
            e = E[i]
            h.append(f'<a class="hp" href="#e-{i}"><span class="dat">{zeit_ort(e, lang)}</span>'
                     f'<b>{e_(e["titel_" + lang])}</b><small>{chip(e["ausr"], lang) if e.get("ausr") and e["sicht"] != "nein" else ""}'
                     f'{e_(e["text_" + lang])}</small></a>')
        h.append('</div></section>')
        # Ereignisliste
        n_alle = len(K["ereignisse"])
        h.append(f'<section aria-labelledby="h-ereignisse" id="ereignisse"><h2 id="h-ereignisse">{t["liste"]} '
                 f'<small class="leise" style="font-weight:400">· {n_alle} {S_T(lang, "Einträge", "entries")}</small></h2>')
        h.append(jahresband(K, heute, lang, int(j)))
        arten = "".join(f'<option value="{k}">{d if de else en}</option>' for k, d, en in TYPEN if K["anzahl"].get(k))
        ausr = "".join(f'<label><input type="checkbox" name="ausr" value="{k}"{"" if k == "teleskop" else " checked"}> '
                       f'{AUSR[k][0 if de else 1]}</label>' for k in ("auge", "fernglas", "teleskop"))
        h.append(
            f'<details class="filterbox nurjs" open><summary>{S_T(lang, "Filtern", "Filter")} · <span id="filter-zahl" role="status"></span>'
            f'</summary><form id="filter" class="filter" onsubmit="return false">'
            f'<fieldset><legend>{S_T(lang, "Ausrüstung", "Equipment")}</legend>{ausr}</fieldset>'
            f'<label>{S_T(lang, "Art", "Type")} <select id="art"><option value="">{S_T(lang, "alle", "all")}</option>'
            f'{arten}</select></label>'
            f'<label>{S_T(lang, "heller als", "brighter than")} <input type="range" id="mag" min="-4" max="14" step="1" '
            f'value="6"><output id="mag-wert" for="mag">6 mag</output></label>'
            '<small class="leise" style="flex-basis:100%;margin-top:-.3rem">'
            + S_T(lang, "mag: Helligkeit in Größenklassen, je kleiner, desto heller; bloßes Auge bis etwa 6 mag",
                  "mag: brightness in magnitudes, smaller is brighter; naked eye to about 6 mag") + '</small>'
            f'<label><input type="checkbox" id="nurort"> {S_T(lang, f"nur von {t["ortkurz"]} aus sichtbar", f"only visible from {t["ortkurz"]}")}</label>'
            f'<a class="leise" href="{geteilt(tiefe, lang, "impressum/")}#sichtbar">{S_T(lang, "Was heißt sichtbar?", "What counts as visible?")}</a>'
            f'<button type="reset">{S_T(lang, "Zurücksetzen", "Reset")}</button>'
            f'<a class="ics" href="{pfad}ereignisse_{ORT["id"]}_{j}_{lang}.ics" download>'
            f'{S_T(lang, "Kalender (.ics) ↓", "Calendar (.ics) ↓")}</a>'
            f'</form></details>')
        for m in range(1, 13):
            xs = [e for e in K["ereignisse"] if int(e["ortszeit"][5:7]) == m]
            if not xs:
                continue
            h.append(f'<section class="monat" id="m{m:02d}" aria-labelledby="h-m{m:02d}"><h3 id="h-m{m:02d}">'
                     f'{MON[lang][m - 1]}</h3><ul class="ereignisse">'
                     + "".join(ereignis_li(e, lang, j, dateien, karten_ids, pfad, tiefe) for e in xs) + '</ul></section>')
        h.append(f'<p class="leise">{S_T(lang, f"Kalenderdatei mit allen von {t["ortkurz"]} aus beobachtbaren Ereignissen ab mittlerer Bedeutung", f"Calendar file with all events observable from {t["ortkurz"]} of medium importance or more")}: '
                 f'<a href="{pfad}ereignisse_{ORT["id"]}_{j}_{lang}.ics">ereignisse_{ORT["id"]}_{j}_{lang}.ics</a> · '
                 f'{S_T(lang, "alle Daten", "all data")}: <a href="{hoch}daten/ereignisse_{ORT["id"]}_{j}.json">'
                 f'ereignisse_{ORT["id"]}_{j}.json</a></p></section>')
    # PDFs und Karten nach Thema (kompakt)
    h.append(f'<section aria-labelledby="h-themen" id="themen"><h2 id="h-themen">{t["ergebnisse"]}</h2><ul class="themen">')
    for kurz, muster, tde, ten, bde, ben in DATEIEN:
        for d in dateien:
            if fnmatch.fnmatch(d, muster.format(j=j)) and not d.endswith("_EN.pdf"):
                f = fassung(d, lang, dateien)
                kml = [x for x in dateien if x.endswith(".kml") and not x.endswith("_EN.kml") and (
                    (kurz == "ECLIPSE" and x.startswith("SOFI_")) or x.startswith(kurz + "_"))]
                h.append(f'<li><a href="{pfad}{f}?v={version(f, "dateien")}" title="{e_(bde if de else ben)}">'
                         f'{e_(tde if de else ten)}</a> <small>PDF {groesse(ZIEL / "dateien" / f, lang)}</small>'
                         + "".join(f' · <a href="{pfad}{fassung(x, lang, dateien)}">KML'
                                   f'{" " + tag_text(dt.date(int(x[5:9]), int(x[9:11]), int(x[11:13])), lang) if x.startswith("SOFI") else ""}</a>'
                                   for x in kml)
                         + (f' · <a href="interaktiv/">{S_T(lang, "interaktiv", "interactive")}</a>'
                            if kurz in ("MOON", "DARK") else "") + '</li>')
    pl = [(f"{k}_{j}.pdf", a, b) for k, a, b in PLANETEN if f"{k}_{j}.pdf" in dateien]
    if pl:
        h.append(f'<li>{t["planeten"]}: ' + ", ".join(
            f'<a href="{pfad}{fassung(d, lang, dateien)}">{e_(a if de else b)}</a>' for d, a, b in pl)
                 + f' <small>PDF</small> · <a href="interaktiv/">{S_T(lang, "interaktiv", "interactive")}</a></li>')
    if MONDSEITE:
        h.append(f'<li><a href="monde/">{S_T(lang, "Jupiter- und Saturnmonde", "Moons of Jupiter and Saturn")}</a> <small>'
                 + S_T(lang, "Lage in jeder Nacht, Iapetus, Marsmonde", "positions every night, Iapetus, moons of Mars")
                 + '</small></li>')
    if K and K["anzahl"].get("met"):
        h.append(f'<li><a href="#ereignisse">{S_T(lang, "Meteorströme", "Meteor showers")}</a> <small>'
                 + S_T(lang, "in der Ereignisliste (Art „Meteore“)", "in the event list (type “Meteors”)") + '</small></li>')
    h.append('</ul></section>')
    # Karten
    if karten:
        h.append(f'<section aria-labelledby="h-karten" id="karten" class="karten"><h2 id="h-karten">{t["karten"]}</h2>'
                 f'<p class="leise">' + S_T(lang, "Die Karten laden erst auf Klick; dann werden Leaflet und Kartenkacheln "
                                                  "von OpenStreetMap abgerufen.",
                                            "Maps load only on click; Leaflet and map tiles from OpenStreetMap are "
                                            "fetched then.") + '</p>')
        for titel_de, titel_en, geo, kml, vorschau in karten:
            tt = titel_de if de else titel_en
            kml_l = fassung(kml, lang, dateien)
            geo_l = fassung(geo, lang, [g.replace(".kml", ".geojson") for g in dateien])
            kid = geo.replace(".geojson", "")
            h.append(f'<details id="karte-{kid}"><summary>{e_(tt)}</summary><div class="vorschau">{vorschau(lang).replace("{W}", "../" * tiefe)}'
                     f'<button type="button" data-karte="{kp}{geo_l}?v={version(geo_l)}" data-id="{kid}">'
                     f'{S_T(lang, "Karte laden", "Load map")}</button>'
                     f'<a href="{pfad}{kml_l}?v={version(kml_l, "dateien")}">{t["kml"]}</a></div></details>')
        h.append('</section>')
    # Stand der Rechnung (klein, am Ende)
    if K:
        namen = {"fin": S_T(lang, "Finsternisse", "eclipses"), "bed": S_T(lang, "Bedeckungen", "occultations"),
                 "pla": S_T(lang, "Planeten", "planets"), "mond": S_T(lang, "Mond", "Moon"),
                 "kom": S_T(lang, "Kometen", "comets"), "klp": S_T(lang, "Kleinplaneten", "asteroids"),
                 "trab": S_T(lang, "Planetenmonde", "planet moons")}
        nach_datum = {}
        for k, d in K["stand"].items():
            if d:
                nach_datum.setdefault(d, []).append(namen[k])
        fmt = lambda d: (f"{int(d[8:])}.{int(d[5:7])}.{d[:4]}" if de else d)
        stand = "; ".join(f'{", ".join(v)} {fmt(d)}' for d, v in sorted(nach_datum.items()))
        h.append(f'<p class="stand" id="stand">{S_T(lang, "Stand der Rechnung", "Computed on")}: {e_(stand)} '
                 '(NAIF SPICE, JPL DE442). ' + S_T(
                     lang, "Finsternisse, Mond und Planeten stehen fest; Kometen und Kleinplaneten werden jährlich "
                           "nachgerechnet, später entdeckte Kometen fehlen, Schattenpfade der Kleinplaneten sind "
                           f"Kandidaten. Meteorströme: Werte der IMO, gerundet. Zeiten gerechnet für {site}; in der "
                           "Umgebung weichen sie um wenige Minuten ab.",
                     "Eclipses, Moon and planets are fixed; comets and asteroids are recomputed every year, comets "
                     "discovered later are missing, asteroid shadow paths are candidates. Meteor showers: IMO values, "
                     f"rounded. Times computed for {site}; nearby they differ by a few minutes.") + (S_T(lang, " Kometen: kein bekannter Komet heller als 10 mag.",
                      " Comets: no known comet brighter than 10 mag.")
                  if not any(e["typ"] == "kom" for e in K["ereignisse"]) else "") + '</p>')
    h.append("</main>" + fusszeile(t, lang, tiefe, (e_(t["osm"]) if karten else "") + f' {t["standort"]}: {e_(site)}.'))
    titel = f'{t["titel"]} {j} | Year in the Sky'
    reg = ORT.get("region_" + lang) or ORT["name_" + lang]
    beschr = S_T(lang, f"Himmelsereignisse {j} für {reg}: Sonnen- und Mondfinsternisse, Sternbedeckungen, "
                       f"Planeten, Meteorströme, Kometen, Kleinplaneten, Mond und dunkle Nächte, mit Zeiten für "
                       f"{ORT['name_de']}, Karten und PDFs.",
                 f"Sky events {j} for {reg}: solar and lunar eclipses, occultations, planets, meteor "
                 f"showers, comets, asteroids, Moon and dark nights, with times for {ORT['name_en']}, maps and PDFs.")
    js = (f'<script src="{w(tiefe)}karte.js"></script>'
          f'<script type="application/json" id="leaflet-quelle">{json.dumps(LEAFLET_Q(tiefe))}</script>'
          '<script>YIS.filter();YIS.kalender();YIS.karten();</script>')
    return seite(titel, lang, "\n".join(h), t, tiefe, kopf_meta(beschr, f"{OP}{j}/", f"{OP}{j}/en/", lang), js)


# ---------------------------------------------------------------- Planetenmonde: Monatsschema /<J>/monde/
MOND_KURZ = {"de": {"IO": "I", "EUROPA": "E", "GANYMEDE": "G", "CALLISTO": "K", "TETHYS": "Te", "DIONE": "D",
                    "RHEA": "R", "TITAN": "Ti", "IAPETUS": "Ia"},
             "en": {"IO": "I", "EUROPA": "E", "GANYMEDE": "G", "CALLISTO": "C", "TETHYS": "Te", "DIONE": "D",
                    "RHEA": "R", "TITAN": "Ti", "IAPETUS": "Ia"}}
MOND_NAME = {"de": {"IO": "Io", "EUROPA": "Europa", "GANYMEDE": "Ganymed", "CALLISTO": "Kallisto", "TETHYS": "Tethys",
                    "DIONE": "Dione", "RHEA": "Rhea", "TITAN": "Titan", "IAPETUS": "Iapetus"},
             "en": {"IO": "Io", "EUROPA": "Europa", "GANYMEDE": "Ganymede", "CALLISTO": "Callisto",
                    "TETHYS": "Tethys", "DIONE": "Dione", "RHEA": "Rhea", "TITAN": "Titan", "IAPETUS": "Iapetus"}}
# halbe Breite des Schemas in Aequatorradien: Jupiter bis Kallisto (26,3), Saturn bis Titan (20,3); Iapetus ausserhalb
# steht als Pfeil am Rand
MOND_HALB = {"JUPITER": 27.5, "SATURN": 23.0}
# zwei Fassungen je Monat: breit (Desktop) und schmal (Handy, per CSS umgeschaltet); Breite, Datumsspalte, Zeilenhoehe
SCHEMA = {"breit": dict(W=720, L=92, ZH=28), "schmal": dict(W=380, L=50, ZH=32)}


# moegliche Stellen einer Mondbeschriftung relativ zum Punkt: (dx, dy, Anker m/s/e = Mitte/Anfang/Ende)
MOND_LAGEN = [(0, -6, "m"), (0, 13, "m"), (5, 4, "s"), (-5, 4, "e"), (5, -4, "s"), (-5, -4, "e"), (5, 12, "s"),
              (-5, 12, "e")]


def _ueber(a, b):
    """Ueberlappen sich die Rechtecke a und b (x0, y0, x1, y1)?"""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def mond_schema(planet, reihen, monde, lang, art="breit"):
    """SVG: je Nacht eine Zeile, Planet in der Mitte, Monde auf der Aequatorlinie (nur der Ost-West-Abstand,
    massstabsgerecht; die kleine Abweichung nach Nord/Sued ist weggelassen, damit jede Zeile fuer sich bleibt).
    Osten links, Westen rechts. Buchstaben stehen abwechselnd ueber und unter dem Punkt, wenn Monde eng stehen."""
    W, L, ZH = SCHEMA[art]["W"], SCHEMA[art]["L"], SCHEMA[art]["ZH"]
    cx = L + (W - L) / 2
    s = (W - L) / 2 / MOND_HALB[planet]
    if planet == "SATURN":                    # Platz fuer Monde knapp ueber/unter der Scheibe samt Beschriftung
        ZH = max(ZH, round(2 * (s + 8)) + 6)
    H = 22 + ZH * len(reihen) + 4
    o = [f'<svg viewBox="0 0 {W} {H}" class="mschema ms-{art}" role="img" aria-label="'
         + e_(S_T(lang, f"Lage der {'Jupiter' if planet == 'JUPITER' else 'Saturn'}monde je Nacht",
                  f"Positions of {'Jupiter' if planet == 'JUPITER' else 'Saturn'}'s moons each night")) + '">',
         f'<text x="{L + 4}" y="13" class="ms-ow">← {S_T(lang, "Ost", "East")}</text>'
         f'<text x="{W - 4}" y="13" class="ms-ow" text-anchor="end">{S_T(lang, "West", "West")} →</text>']
    for n, r in enumerate(reihen):
        y = round(22 + ZH * n + ZH / 2)
        d = r["datum"]
        dat = f"{d.day}.{d.month}." if lang == "de" else f'{MON_K["en"][d.month - 1]} {d.day}'
        o.append(f'<g transform="translate(0 {y})">'
                 + (f'<rect y="-{ZH // 2}" width="{W}" height="{ZH}" class="ms-zeile"/>' if n % 2 == 0 else ""))
        if art == "breit":
            o.append(f'<text x="4" y="4" class="ms-dat">{dat} <tspan class="ms-uhr">{r["uhr"]}</tspan></text>')
        else:
            o.append(f'<text x="3" y="-2" class="ms-dat">{dat}</text><text x="3" y="11" class="ms-uhr">{r["uhr"]}</text>')
        if planet == "SATURN":
            rx = 2.27 * s
            ry = max(0.6, rx * abs(math.sin(math.radians(r.get("b", 0)))))
            o.append(f'<ellipse cx="{cx:.0f}" rx="{rx:.0f}" ry="{ry:.1f}" class="ms-ring"/>')
        o.append(f'<circle cx="{cx:.0f}" r="{s:.1f}" class="ms-planet"/>')
        for u, v in r["s"]:
            o.append(f'<circle cx="{cx - u * s:.0f}" cy="{-v * s:.0f}" r="2.2" class="ms-schatten"/>')
        # sichtbare Monde von Ost nach West; Beschriftung oben, bei Gedraenge abwechselnd unten
        sicht = []
        for k, (u, v, z) in enumerate(r["m"]):
            name = MOND_KURZ[lang][monde[k]]
            if abs(u) > MOND_HALB[planet] - 1.2:      # ausserhalb oder am Rand (Iapetus): Pfeil am Rand
                # in Zeilenmitte buendig am Rand (vorher am unteren Zeilenrand, dicht an der naechsten Zeile)
                rand, anker = (L + 4, "start") if u > 0 else (W - 4, "end")
                o.append(f'<text x="{rand}" y="4" class="ms-mtext ms-m{k}" style="text-anchor:{anker}">'
                         f'{"‹ " if u > 0 else ""}{name}{" ›" if u < 0 else ""}</text>')
                continue
            if z == "hinter":                         # hinter der Scheibe: nicht zu sehen
                continue
            # nicht vor der Scheibe, aber im Ost-West-Bild darauf (Saturn: Mond noerdlich/suedlich der Scheibe):
            # knapp ueber bzw. unter den Scheibenrand setzen, damit es nicht wie ein Durchgang aussieht
            my, x = 0.0, cx - u * s
            if z != "vor" and abs(u) < 1.15:
                if planet == "SATURN":
                    my = -(s + 4) if v >= 0 else s + 4
                else:                                  # Jupiter: knapp neben den Scheibenrand
                    x = cx - (1 if u >= 0 else -1) * (s + 5)
            sicht.append((x, my, k, z, name))
        sicht.sort()
        # Beschriftungen: je Mond die erste freie Stelle (oben, unten, rechts, links, schraeg), geprueft gegen die
        # Scheibe, alle Mondpunkte und schon gesetzte Beschriftungen; innerhalb der eigenen Zeile
        punkte = [(x - 3.6, my - 3.6, x + 3.6, my + 3.6) for x, my, *_ in sicht]
        scheibe = (cx - 0.8 * s, -0.8 * s, cx + 0.8 * s, 0.8 * s)
        gesetzt = []
        lagen = []
        for i, (x, my, k, z, name) in enumerate(sicht):
            w = 6.4 * len(name) + 2
            best = None
            for n_, (tx, ty, a_) in enumerate(MOND_LAGEN):
                x0 = x + tx - (w / 2 if a_ == "m" else 0 if a_ == "s" else w)
                box = (x0, my + ty - 8, x0 + w, my + ty + 1)
                treffer = sum(_ueber(box, b) for j, b in enumerate(punkte) if j != i) + sum(_ueber(box, b) for b in gesetzt)
                if z != "vor":
                    treffer += _ueber(box, scheibe)
                raus = box[1] < -ZH / 2 + 1 or box[3] > ZH / 2 - 1
                wert = treffer * 10 + raus * 4 + n_ * 0.1
                if best is None or wert < best[0]:
                    best = (wert, tx, ty, a_, box)
            gesetzt.append(best[4])
            lagen.append(best[1:4])
        for (x, my, k, z, name), (tx, ty, a_) in zip(sicht, lagen):
            anker = {"m": "", "s": ' style="text-anchor:start"', "e": ' style="text-anchor:end"'}[a_]
            if z == "finster":
                o.append(f'<g class="ms-fgrp" transform="translate({x:.0f} {my:.0f})"><circle r="3.2" class="ms-finster"/>'
                         f'<text x="{tx}" y="{ty}"{anker}>{name}</text></g>')
                continue
            o.append(f'<g class="ms-m{k}{" ms-vor" if z == "vor" else ""}" transform="translate({x:.0f} {my:.0f})">'
                     f'<circle r="3.2"/><text x="{tx}" y="{ty}"{anker}>{name}</text></g>')
        o.append("</g>")
    o.append("</svg>")
    return "".join(o)


def mond_legende(lang, planet):
    monde = (["IO", "EUROPA", "GANYMEDE", "CALLISTO"] if planet == "JUPITER" else
             ["TETHYS", "DIONE", "RHEA", "TITAN", "IAPETUS"])
    teile = [f'<span><svg width="12" height="12" aria-hidden="true"><circle cx="6" cy="6" r="4" class="ms-mond ms-m{k}"/>'
             f'</svg> {MOND_KURZ[lang][m]} = {MOND_NAME[lang][m]}</span>' for k, m in enumerate(monde)]
    teile += [f'<span><svg width="12" height="12" aria-hidden="true"><circle cx="6" cy="6" r="4" class="ms-finster"/></svg> '
              f'{S_T(lang, "leerer Kreis: Mond im Schatten des Planeten, gerade unsichtbar", "empty circle: moon in the planet’s shadow, invisible for now")}</span>',
              f'<span><svg width="12" height="12" aria-hidden="true"><circle cx="6" cy="6" r="5.5" class="ms-planet"/>'
              f'<circle cx="6" cy="6" r="3" class="ms-mond ms-vor ms-m0"/></svg> '
              f'{S_T(lang, "Punkt auf der Scheibe: Mond zieht vor dem Planeten vorbei", "dot on the disk: moon passing in front of the planet")}</span>',
              f'<span><svg width="12" height="12" aria-hidden="true"><circle cx="6" cy="6" r="5.5" class="ms-planet"/>'
              f'<circle cx="6" cy="6" r="2" class="ms-schatten"/></svg> '
              f'{S_T(lang, "schwarzer Punkt: Schatten eines Mondes auf der Scheibe", "black dot: shadow of a moon on the disk")}</span>',
              f'<span>{S_T(lang, "Fehlt ein Mond, steht er gerade hinter dem Planeten.", "A missing moon is behind the planet at that moment.")}</span>']
    if planet == "SATURN":
        teile.append(f'<span><svg width="26" height="14" aria-hidden="true"><text x="1" y="11" class="ms-mtext ms-m4" '
                     f'style="text-anchor:start;font-size:12px">Ia ›</text></svg> {S_T(lang, "am Rand: Iapetus außerhalb des Bildes, in Pfeilrichtung", "at the edge: Iapetus outside the frame, in the direction of the arrow")}</span>')
    return '<p class="ms-legende">' + "".join(teile) + '</p>'


def mondseite(j, lang, M, K, tz):
    t = T[lang]
    de = lang == "de"
    tiefe = len(OP and [1]) + (3 if lang == "en" else 2)
    andere = "../en/monde/" if de else "../../monde/"
    zur = "../" if de else "../"
    setze_zone(tz)
    h = [f'<header><div class="innen">{kopfnav(t, lang, tiefe, "jahre", andere)}'
         f'<h1>{S_T(lang, "Jupiter- und Saturnmonde", "Moons of Jupiter and Saturn")} <span class="jahr">{j}</span></h1>'
         f'<p>{e_(t["unter"].format(j=j))}</p>'
         f'<nav class="jahrwahl"><a href="{zur}">{S_T(lang, f"‹ zurück zum Jahr {j}", f"‹ back to {j}")}</a></nav>'
         f'</div></header><main id="inhalt">']
    h.append('<p>' + S_T(
        lang,
        "Die hellen Monde von Jupiter und Saturn wechseln von Nacht zu Nacht ihren Platz. Jede Zeile zeigt eine "
        "Nacht: Datum und Uhrzeit des Moments, in dem der Planet am höchsten am dunklen Himmel steht. Norden ist oben, "
        "Osten links und Westen rechts, so wie man den Planeten mit bloßem Auge oder im Fernglas sieht. Ein "
        "Teleskop zeigt das Bild oft auf dem Kopf (Osten dann rechts) oder seitenverkehrt: Ost und West findet "
        "man, indem man das Teleskop ruhen lässt; der Planet wandert im Bild nach Westen. Die Abstände sind "
        "maßstabsgerecht, die Größe der Punkte nicht. Monate ohne Zeilen: Der Planet steht dann zu nah an der Sonne.",
        "The bright moons of Jupiter and Saturn change places from night to night. Each row shows one night: date and "
        "time of the moment when the planet stands highest in a dark sky. North is up, east left and west right, "
        "as seen with the naked eye or in binoculars. A telescope often shows the view upside down (east then on "
        "the right) or mirrored: to find east and west, let the telescope rest; the planet drifts towards the "
        "west in the field. Distances are to scale, the size of the dots is not. Months without rows: the planet is "
        "too close to the Sun then.") + '</p>')
    h.append('<p class="leise">' + S_T(
        lang, "Jupitermonde sind schon im Fernglas zu sehen; Saturnmonde außer Titan brauchen ein Teleskop. "
              "Durchgänge, Schatten, Verfinsterungen und Bedeckungen stehen in der Ereignisliste des Jahres "
              "(Art „Planetenmonde“, Ausrüstung „Teleskop“ anhaken).",
        "Jupiter's moons show even in binoculars; Saturn's moons other than Titan need a telescope. Transits, "
        "shadows, eclipses and occultations are in the year's event list (type “Planet moons”, tick "
        "“telescope”).") + f' <a href="{zur}#ereignisse">{S_T(lang, "Zur Ereignisliste", "To the event list")}</a></p>')
    for planet in ("JUPITER", "SATURN"):
        P = M["planeten"].get(planet)
        if not P or not P["naechte"]:
            continue
        pn = S_T(lang, "Jupiter", "Jupiter") if planet == "JUPITER" else "Saturn"
        h.append(f'<section aria-labelledby="h-{planet.lower()}" id="{planet.lower()}"><h2 id="h-{planet.lower()}">'
                 f'{S_T(lang, f"{pn}monde", f"Moons of {pn}")}</h2>' + mond_legende(lang, planet))
        if planet == "SATURN":
            h.append('<p class="leise">' + S_T(
                lang, "Iapetus entfernt sich bis zu 60 Saturnradien vom Planeten; steht er außerhalb des Bildes, "
                      "zeigt ein Pfeil am Rand die Richtung. Der Ring ist mit seiner Neigung gezeichnet; die Monde "
                      "stehen im Fernrohr etwas über oder unter der Ringlinie, hier sind sie der Übersicht halber "
                      "auf die Linie gesetzt (der Ost-West-Abstand stimmt).",
                "Iapetus moves up to 60 Saturn radii from the planet; when it is outside the frame, an arrow at the "
                "edge shows its direction. The ring is drawn with its tilt; in the telescope the moons sit a little "
                "above or below the ring line, here they are placed on the line for clarity (the east-west distance "
                "is correct).") + '</p>')
        nach_monat = collections.defaultdict(list)       # nach dem Kalenderdatum des gezeigten Moments
        for r in P["naechte"]:
            tt = ortszeit(dt.datetime.fromisoformat(r["t"].replace("Z", "+00:00")))
            if tt.year != int(j):
                continue
            nach_monat[tt.month].append(dict(r, uhr=f"{tt:%H:%M}", datum=tt.date()))
        for m in sorted(nach_monat):
            rr = nach_monat[m]
            nn = len(rr)
            h.append(f'<details id="{planet.lower()}-m{m:02d}"><summary>{MON[lang][m - 1]} {j} '
                     f'<small class="leise">· {nn} {S_T(lang, "Nacht" if nn == 1 else "Nächte", "night" if nn == 1 else "nights")}'
                     f'</small></summary><div class="ms-rahmen">{mond_schema(planet, rr, P["monde"], lang)}'
                     f'{mond_schema(planet, rr, P["monde"], lang, "schmal")}</div></details>')
        h.append('</section>')
    # Hinweise: Iapetus, Titan, Marsmonde aus dem Ereigniskatalog
    ev = [e for e in (K or {}).get("ereignisse", []) if e["typ"] == "trab" and e["art"] not in ("jupiter",)]
    h.append(f'<section aria-labelledby="h-hinweise" id="hinweise"><h2 id="h-hinweise">{S_T(lang, "Hinweise", "Notes")}</h2>'
             '<p class="leise">' + S_T(
                 lang, "Größte Elongation: Der Mond steht so weit östlich oder westlich vom Planeten wie auf seiner "
                       "ganzen Bahn und ist dann am leichtesten vom hellen Planeten zu trennen. mag: Helligkeit in Größenklassen; je kleiner "
                       "die Zahl, desto heller (1 mag Unterschied ist etwa der Faktor 2,5). Grobe Richtwerte, je nach "
                       "Öffnung und Himmel: bloßes Auge unter dunklem Himmel bis etwa 6 mag, Fernglas bis etwa 9 mag, "
                       "kleines Teleskop bis etwa 11 bis 12 mag.",
                 "Greatest elongation: the moon stands as far east or west of the planet as anywhere in its orbit and is "
                 "easiest to separate from the bright planet then. mag: brightness in magnitudes; the smaller the number, "
                 "the brighter (a difference of 1 mag is a brightness factor of about 2.5). Rough guide, depending on "
                 "aperture and sky: naked eye under a dark sky about 6 mag, binoculars about 9 mag, a small telescope "
                 "about 11 to 12 mag.") + '</p><ul class="ms-hinweise">')
    for e in ev:
        h.append(f'<li><b>{e_(nacht_text(e, lang) or tag_text(dt.datetime.fromisoformat(e["ortszeit"]), lang))}: '
                 f'{e_(e["titel_" + lang])}</b> {e_(sicht_text(e, lang))}<br><small>{e_(e["text_" + lang])}</small></li>')
    if not any(e["art"] == "titan" for e in ev):
        # Titan-Durchgaenge gibt es nur um die Kantenstellung der Ringe (2025, 2038/39, um 2053); sichtbar hier
        # (tools/monde, 2026-2040) Anfang 2026 und 2039; 2038 nur am Taghimmel oder zu tief
        jj = int(j)
        if jj == 2038:
            de = ("Titan zieht 2038 zwar wieder vor der Saturnscheibe vorbei, aber nur, wenn Saturn hier am Taghimmel "
                  "oder zu tief steht. Beobachten lässt es sich wieder 2039.")
            en = ("Titan crosses Saturn's disk again in 2038, but only while Saturn is in the daytime sky here or too "
                  "low. It can be observed again in 2039.")
        else:
            w = ("Anfang 2026", "2039", "early 2026", "2039") if jj < 2039 else ("2039", "um 2053", "2039", "around 2053")
            de = ("Titan zieht in diesem Jahr nicht vor der Saturnscheibe vorbei; das geschieht nur in den Jahren um die "
                  f"Kantenstellung der Saturnringe (hier zuletzt zu sehen {w[0]}, wieder {w[1]}).")
            en = ("Titan does not cross Saturn's disk this year; that only happens in the years around the ring-plane "
                  f"crossing (last seen here in {w[2]}, next in {w[3]}).")
        h.append('<li>' + S_T(lang, de, en) + '</li>')
    if not any(e["art"] == "mars" for e in ev):
        h.append('<li>' + S_T(lang, "Mars steht in diesem Jahr nicht in Opposition; seine Monde Phobos und Deimos sind "
                                    "dann außer Reichweite.",
                              "Mars is not at opposition this year; its moons Phobos and Deimos are then out of "
                              "reach.") + '</li>')
    h.append('</ul></section>')
    h.append('<p class="stand">' + S_T(lang, "Gerechnet mit NAIF SPICE, JPL DE442 und den Mondephemeriden jup365 und "
                                             "sat441 (NAIF); geprüft gegen IMCCE (Abweichung meist unter 5 s).",
                                       "Computed with NAIF SPICE, JPL DE442 and the satellite ephemerides jup365 and "
                                       "sat441 (NAIF); checked against IMCCE (differences mostly below 5 s).") + '</p>')
    h.append("</main>" + fusszeile(t, lang, tiefe))
    titel = S_T(lang, f"Jupiter- und Saturnmonde {j}", f"Moons of Jupiter and Saturn {j}") + " | Year in the Sky"
    beschr = S_T(lang, f"Lage der Jupiter- und Saturnmonde in jeder Nacht {j}, mit Hinweisen zu Iapetus und den Marsmonden.",
                 f"Positions of the moons of Jupiter and Saturn on every night of {j}, with notes on Iapetus and "
                 f"the moons of Mars.")
    return seite(titel, lang, "\n".join(h), t, tiefe, kopf_meta(beschr, f"{OP}{j}/monde/", f"{OP}{j}/en/monde/", lang))


def LEAFLET_Q(tiefe):
    p = w(tiefe) + "leaflet/"
    return {"css": p + "leaflet.css", "js": p + "leaflet.js"}


def zitat(lang):
    """Zitat auf der Startseite (Claude, beim Bau der Seite)."""
    text = S_T(lang,
               "Die meisten guten Dinge sind für wenige wichtig.",
               "Most good things matter to a few.")
    quelle = S_T(lang, "Claude (Anthropic), beim Bau dieser Seite", "Claude (Anthropic), while building this site")
    return (f'<blockquote class="zitat"><p>{e_(text)}</p>'
            f'<footer>– {e_(quelle)}</footer></blockquote>')


def jahre_von(ordner):
    return sorted(p.name for p in ordner.iterdir() if p.is_dir() and re.fullmatch(r"\d{4}", p.name)) \
        if ordner.exists() else []


def stichworte(ordner, y, lang):
    p = ordner / y / "daten" / f"ereignisse_{ORT['id']}_{y}.json"
    if not p.exists():
        return ""
    K = json.loads(p.read_text(encoding="utf-8"))
    E = {e["id"]: e for e in K["ereignisse"]}
    hp = sorted(K["hoehepunkte"], key=lambda i: -E[i]["rang"])[:2]
    tt = [re.sub(r"\s*\(.*?\)", "", E[i]["titel_" + lang]) for i in hp]
    if len(set(tt)) < len(tt):                   # zwei gleiche Titel (z. B. zwei Finsternisse): Datum davor
        mon = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
        tt = [(f"{int(E[i]['utc'][8:10])}.{int(E[i]['utc'][5:7])}.: " if lang == "de" else
               f"{int(E[i]['utc'][8:10])} {mon[int(E[i]['utc'][5:7]) - 1]}: ") + x for i, x in zip(hp, tt)]
    return " · ".join(tt)


def himmel_kachel(tiefe, lang, jahr):
    """Startseite: Hinweis auf die Himmelskarte mit Fotos (DSS) und Blick durchs Gerät, mit drei Beispielen"""
    h = geteilt(tiefe, lang, "himmel/")
    bild = "../" * tiefe + "himmel/dss/M042.jpg"
    bsp = [(f"{h}?t={jahr}-01-15T21:30&az=165&alt=35&foto=1",
            S_T(lang, "Winterhimmel um Orion mit Milchstraße als Foto", "Winter sky around Orion with the Milky Way as a photo")),
           (f"{h}?obj=M:51&durch=1&fov=1&geraet=v_stw_vf&t={jahr}-04-15T23:00",
            S_T(lang, "Whirlpool-Galaxie M 51 durch das Sternwarten-Teleskop", "Whirlpool Galaxy M 51 through the observatory telescope")),
           (f"{h}?obj=M:31&durch=1&fov=1&geraet=v_tele&t={jahr}-10-15T22:00",
            S_T(lang, "Andromedagalaxie mit dem 300-mm-Teleobjektiv", "Andromeda Galaxy with a 300 mm telephoto lens"))]
    return (f'<section class="flaeche" aria-labelledby="h-himmelkarte" style="display:flex;gap:1rem;flex-wrap:wrap;'
            f'align-items:flex-start;margin:1.2rem 0"><a href="{e_(bsp[0][0])}" style="flex:0 0 auto">'
            f'<img src="{bild}" width="240" height="180" alt="'
            + S_T(lang, "Orionnebel M 42, Foto des Digitized Sky Survey", "Orion Nebula M 42, Digitized Sky Survey photo")
            + '" style="display:block;max-width:100%;height:auto;border-radius:6px"></a><div style="flex:1 1 16rem">'
            f'<h2 id="h-himmelkarte" style="margin-top:0">' + S_T(lang, "Himmelskarte mit Fotos", "Sky map with photos")
            + '</h2><p>' + S_T(lang,
                               "Der Himmel für jeden Ort und jede Zeit, jetzt mit echten Himmelsfotos: als Hintergrund der "
                               "Karte und im Blick durch Teleskop oder Kamera, gedreht wie bei azimutaler oder "
                               "parallaktischer Montierung. Objekt anklicken, Gerät wählen, fertig.",
                               "The sky for any place and time, now with real sky photos: as background of the map and "
                               "in the view through a telescope or camera, rotated as with an alt-azimuth or equatorial "
                               "mount. Click an object, choose an instrument, done.")
            + '</p><ul style="margin:.4rem 0 0;padding-left:1.2rem">'
            + "".join(f'<li><a href="{e_(u)}">{e_(x)}</a></li>' for u, x in bsp)
            + '</ul><p class="leise" style="font-size:.8rem;margin:.4rem 0 0">'
            + S_T(lang, "Fotos: DSS (STScI/NASA), Mellinger, über CDS Strasbourg", "Photos: DSS (STScI/NASA), Mellinger, via CDS Strasbourg")
            + '</p></div></section>')


def startseite(repo, lang, gebaut):
    """Startseite des aktuellen Orts; Ortswahl, sobald mehr als ein Ort gebaut ist"""
    t = T[lang]
    tiefe = len(OP and [1]) + (1 if lang == "en" else 0)
    ordner = repo / OP
    jahre = jahre_von(ordner)
    pre = "../" if lang == "en" else ""
    links = "".join(f'<a href="{pre}{y}/{"en/" if lang == "en" else ""}" data-jahr="{y}"><b>{y}</b>'
                    f'<small>{e_(stichworte(ordner, y, lang))}</small></a>' for y in jahre)
    andere = "../" if lang == "en" else "en/"
    ortwahl = ""
    if len(gebaut) > 1:
        ortwahl = (f'<nav class="ortwahl" aria-label="{S_T(lang, "Ort", "Location")}">{S_T(lang, "Ort:", "Location:")} '
                   + "".join(f'<a href="{ort_start(tiefe, lang, praefix(o))}"'
                             f'{" aria-current=\"page\"" if o["id"] == ORT["id"] else ""}>{e_(kurz(o, lang))}</a>'
                             for o in gebaut) + '</nav>')
    jetzt = str(dt.date.today().year)
    j0 = jetzt if jetzt in jahre else (jahre[0] if jahre else jetzt)
    achse = "".join(f"<span>{x}</span>" for x in ("16 h", "20", "0", "4", "8 h"))
    inhalt = (f'<header><div class="innen">{kopfnav(t, lang, tiefe, "start", andere)}'
              f'<h1>{e_(t["titel"])}</h1><p><span lang="en">Year in the Sky</span> · {e_(t["start_text"])}</p>'
              f'{ortwahl}</div></header><main id="inhalt"><div class="start">'
              f'<section class="naechste flaeche" id="naechste" aria-labelledby="h-naechste">'
              f'<h2 id="h-naechste" style="margin-top:0">{e_(t["naechste"])}</h2>'
              f'<ol id="naechste-liste" class="nurjs"></ol>'
              f'<p class="ohnejs">' + S_T(lang, "Die kommenden Ereignisse stehen auf den Jahresseiten.",
                                          "Upcoming events are listed on the year pages.") + '</p>'
              f'<p style="margin:.6rem 0 0;font-size:.92rem"><a id="naechste-alle" href="{pre}{j0}/'
              f'{"en/" if lang == "en" else ""}#ereignisse">{S_T(lang, f"Alle Ereignisse {j0} →", f"All events {j0} →")}'
              f'</a></p></section>'
              f'<section class="heute flaeche" id="heute" aria-labelledby="h-heute" hidden>'
              f'<h2 id="h-heute">{S_T(lang, "Heute Nacht", "Tonight")} <small class="leise" style="font-weight:400;'
              f'font-size:.85rem"></small></h2><div class="text"></div><div class="leiste" aria-hidden="true"></div>'
              f'<div class="achse" aria-hidden="true">{achse}</div><p class="hilfe leise">' + S_T(
                  lang, "Leiste von 16 bis 8 Uhr: gelb Tag, blau Dämmerung, dunkel astronomisch dunkel; "
                        "der helle Rahmen zeigt, wann der Mond am Himmel steht.",
                  "Bar from 4 pm to 8 am: yellow day, blue twilight, dark astronomically dark; "
                  "the light frame shows when the Moon is in the sky.") + '</p></section></div>'
              + heute_kachel(tiefe, lang) + news_kachel(tiefe, lang) +
              f'<section aria-labelledby="h-jahre" id="jahre"><h2 id="h-jahre">{t["jahre"]}</h2>'
              f'<div class="jahre">{links}</div>'
              f'<p style="font-size:.92rem;margin-top:.8rem"><a href="{geteilt(tiefe, lang, "himmel/")}">'
              + S_T(lang, "Himmel für einen beliebigen Ort und Zeitpunkt →", "Sky for any place and time →")
              + f'</a></p></section>{zitat(lang)}</main>' + fusszeile(t, lang, tiefe))
    titel = f'Year in the Sky – {t["titel"]}'
    sat = w(tiefe) + ("sat/ueberfluege.json" if not OP else f"sat/{ORT['id']}/ueberfluege.json")
    cfg = {"wurzel": pre, "ort": ORT["id"], "ortname": ORT["name_" + lang], "tz": ORT["tz"],
           "jahre": [int(y) for y in jahre], "sat": sat, "satseite": w(tiefe) + "sat/" + ("en/" if lang == "en" else ""),
           # Beobachtungswetter vom Wyse (gleicher Ordner wie die Ueberfluege), Link auf den Block in /sat/
           "wetter": sat.replace("ueberfluege.json", "wetter.json"),
           "wetterseite": sat.replace("ueberfluege.json", "") + ("en/" if lang == "en" else "") + "#sat-wetter"}
    return seite(titel, lang, inhalt, t, tiefe, kopf_meta(f'{t["titel"]}. {t["start_text"][:1].upper()}{t["start_text"][1:]}', OP, f"{OP}en/", lang),
                 f"<script>YIS.startseite({json.dumps(cfg, ensure_ascii=False)});</script>\n" + news_js(tiefe),
                 news_css(tiefe))


def heute_kachel(tiefe, lang):
    """Startseite: die besten drei Ziele der Nacht (heute.js, nachgeladen nach dem Seitenaufbau), Link auf /heute/"""
    hw = HIER.parent / "tools" / "himmel" / "web"
    hjs = hashlib.md5((hw / "himmel.js").read_bytes()).hexdigest()[:8] if (hw / "himmel.js").exists() else "0"
    cfg = {"wurzel": w(tiefe), "sprache": lang, "ort": ORT["id"], "ziel": geteilt(tiefe, lang, "heute/")}
    lade = (f'{w(tiefe)}himmel/himmelansicht.js?v={hjs}', f'{w(tiefe)}heute/heute.js?v={HEUTE_V["heute.js"]}')
    return (f'<link rel="stylesheet" href="{w(tiefe)}heute/heute.css?v={HEUTE_V["heute.css"]}">'
            f'<section class="heute-kachel" id="lohnt" aria-labelledby="h-lohnt" hidden><h2 id="h-lohnt">'
            + S_T(lang, "Heute Nacht lohnt sich", "Worth observing tonight")
            + f' <small class="leise" style="font-weight:400;font-size:.85rem">'
            + S_T(lang, "Dobson 200 mm, ab 25° Höhe", "200 mm Dobsonian, above 25°")
            + '</small></h2><div id="lohnt-box" aria-live="polite"></div></section>'
            f'<script>addEventListener("load", () => {{ const s = u => new Promise((ok, nein) => document.body.append('
            f'Object.assign(document.createElement("script"), {{src: u, onload: ok, onerror: nein}}))); '
            f's({json.dumps(lade[0])}).then(() => s({json.dumps(lade[1])})).then(() => Heute.kachel('
            f'document.getElementById("lohnt-box"), {json.dumps(cfg, ensure_ascii=False)})).catch(() => {{}}); }});</script>')


def news_css(tiefe):
    return f'<link rel="stylesheet" href="{w(tiefe)}news/news.css?v={NEWS_V["news.css"]}">\n'


def news_js(tiefe):
    return f'<script src="{w(tiefe)}news/news.js?v={NEWS_V["news.js"]}"></script>'


def news_kachel(tiefe, lang):
    """Startseite: neueste Meldung von NASA/ESA (news.js fuellt #news-start), Link auf /news/"""
    return (f'<section class="news-start" aria-labelledby="h-news-start"><h2 id="h-news-start">'
            + S_T(lang, "Neues von NASA und ESA", "Latest from NASA and ESA") + '</h2>'
            f'<div id="news-start" aria-live="polite"></div><p style="font-size:.92rem;margin:.4rem 0 0">'
            + S_T(lang, "Englischsprachige Meldungen direkt von den Quellen; ein Klick öffnet den Originalartikel. ",
                  "Straight from the sources; a click opens the original article. ")
            + f'<a href="{geteilt(tiefe, lang, "news/")}">' + S_T(lang, "Alle Neuigkeiten →", "All news →")
            + '</a></p></section>')


def himmelseite(lang, jahre_bahnen, jahre_daten):
    """Himmelsansicht mit freiem Standort und Zeit; ?t=ISO-UTC&lat=&lon=&tz=&ort=&az=&ansicht="""
    t = T[lang]
    tiefe = 2 if lang == "en" else 1
    andere = "../../himmel/" if lang == "en" else "../en/himmel/"
    inhalt = (f'<header><div class="innen">{kopfnav(t, lang, tiefe, "himmel", andere, op="")}'
              f'<h1>{S_T(lang, "Himmel für Ort und Zeit", "Sky for place and time")}</h1><p>' + S_T(
                  lang, "Ort suchen (über 300 Städte, Sternwarten und Dark-Sky-Orte weltweit) oder Breite und Länge "
                        "eingeben; die Uhrzeit ist die Ortszeit dort, mit Sommerzeit. Ziehen verschiebt, Strg + Mausrad, "
                        "zwei Finger oder + / − zoomen, Doppelklick setzt zurück. Die Adresse enthält Ort und Zeit "
                        "und lässt sich teilen.",
                  "Search a place (over 300 cities, observatories and dark-sky sites worldwide) or enter latitude and "
                  "longitude; the time is the local time there, including daylight saving. Drag to pan, Ctrl + scroll, "
                  "pinch or + / − to zoom, double click resets. The address holds place and time and can be shared.") + '</p>'
              + S_T(lang, f'<p>Helle Satelliten-Überflüge der nächsten Tage: <a href="{sat_url(tiefe, lang)}">Satelliten</a>'
                          f' · <a href="{geteilt(tiefe, lang, "heute/")}">Was lohnt sich heute Nacht?</a></p>',
                    f'<p>Bright satellite passes over the next days: <a href="{sat_url(tiefe, lang)}">Satellites</a>'
                    f' · <a href="{geteilt(tiefe, lang, "heute/")}">What’s worth observing tonight?</a></p>')
              + '</div></header>'
              f'<main id="inhalt"><div id="steuerung"></div><div id="himmel-box"><svg id="himmel" role="img" '
              f'aria-label="{S_T(lang, "Himmelsansicht", "Sky view")}"></svg></div>'
              f'<p class="leise" id="himmel-hinweis">' + S_T(
                  lang, "Daten: Hipparcos, Tycho-2, IAU (Sternbilder, Sternnamen), d3-celestial (Figuren, Milchstraße); "
                        "Meteorströme IMO; Sonne, Mond, Planeten NAIF SPICE DE442; Orte und Zeitzonen GeoNames; "
                        "Polarlicht-Schätzung nach Kp und OVATION von NOAA SWPC.",
                  "Data: Hipparcos, Tycho-2, IAU (constellations, star names), d3-celestial (figures, Milky Way); "
                  "meteor showers IMO; Sun, Moon, planets NAIF SPICE DE442; places and time zones GeoNames; "
                  "aurora estimate from Kp and OVATION by NOAA SWPC.") + '</p></main>' + fusszeile(t, lang, tiefe))
    hw = HIER.parent / "tools" / "himmel" / "web"
    hv = {n: hashlib.md5((hw / n).read_bytes()).hexdigest()[:8] if (hw / n).exists() else "0"
          for n in ("himmel.js", "himmel.css")}
    # Sternkatalog mit Versionszeichen: sonst sieht man nach einem Update bis zu 10 min den alten (max-age 600)
    skq = HIER.parent.parent / "data" / "himmel" / "sternkatalog.json"
    hv["katalog"] = hashlib.md5(skq.read_bytes()).hexdigest()[:8] if skq.exists() else "0"
    js = f"""<script src="{w(tiefe)}himmel/himmelansicht.js?v={hv['himmel.js']}"></script>
<script>
(async () => {{
  const W = '{w(tiefe)}', H = HimmelAnsicht;
  const bahnen = {json.dumps(sorted(jahre_bahnen))}, alt = {json.dumps(sorted(jahre_daten))};
  const naechstes = (j, js) => js.includes(j) ? j : js.reduce((a, b) => Math.abs(b - j) < Math.abs(a - j) ? b : a, js[0]);
  // Ortsliste: orte.json (Standardort, auch fuer den Satelliten-Container) + weltorte.json (Suche)
  const hol = u => fetch(u).then(r => r.ok ? r.json() : null).catch(() => null);
  const [orte0, welt] = await Promise.all([hol(W + 'himmel/orte.json'), hol(W + 'himmel/weltorte.json')]);
  const orte = welt ? H.orteZusammen(orte0, welt) : orte0;
  H.zonenUrl = W + 'himmel/zonenpunkte.json';     // Zeitzone fuer freie Koordinaten (naechste Stadt)
  const opt = await H.zoneErgaenzen(H.ausAdresse(location.search, orte));
  opt.sprache = '{lang}';
  const j = new Date(opt.zeit ?? Date.now()).getUTCFullYear();
  let daten;
  if (bahnen.length) {{                          // kompakt: sternkatalog.json + bahnen_<J>.json
    const jj = naechstes(j, bahnen);
    daten = await H.laden({{katalog: W + 'sternkatalog.json?v={hv['katalog']}', bahnen: W + 'himmel/bahnen_' + jj + '.json'}});
  }} else {{                                       // alt: daten_<J>.js setzt window.HIMMEL_DATEN
    await new Promise((ok, nein) => document.body.append(Object.assign(document.createElement('script'),
      {{src: W + 'himmel/daten_' + naechstes(j, alt) + '.js', onload: ok, onerror: nein}})));
    daten = window.HIMMEL_DATEN;
  }}
  const h = new H(document.getElementById('himmel'), daten, opt);
  H.steuerung(document.getElementById('steuerung'), h);
  // Ort und Zeit in der Adresse (teilbar); auch nach der Zonenableitung, die erst nach dem change-Ereignis fertig ist
  const merke = () => history.replaceState(null, '', '?' + h.adresse());
  let merkT = null;
  h.beiAenderung = () => {{ clearTimeout(merkT); merkT = setTimeout(merke, 250); }};
  ['pointerup', 'change', 'keyup'].forEach(t => addEventListener(t, () => setTimeout(merke)));
  // Polarlicht-Schätzung aus dem Satelliten-Container (/sat/<ort>/polarlicht.json); Schalter erscheint nur mit Daten
  const so = await hol(W + 'sat/orte.json');
  const pl = [];
  for (const o of (so && so.orte) || []) {{
    const p = await hol(W + 'sat/' + (o.standard ? '' : o.id + '/') + 'polarlicht.json');
    if (!p || !p.ort || Date.parse(p.erzeugt) < Date.now() - 2 * 86400e3) continue;
    const b = (p.naechte || []).filter(n => n.geometrie && n.geometrie.band)
      .map(n => ({{von: Date.parse(n.beginn), bis: Date.parse(n.ende), band: n.geometrie.band, art: 'modell'}}));
    const j = p.jetzt;
    if (j && j.geometrie && j.geometrie.band)
      b.push({{von: Date.parse(j.beobachtung), bis: Date.parse(j.gueltig_bis), band: j.geometrie.band, art: 'jetzt'}});
    pl.push({{lat: p.ort.lat, lon: p.ort.lon, baender: b}});
  }}
  h.setzePolarlicht(pl);
}})();
</script>"""
    kz = f'<link rel="stylesheet" href="{w(tiefe)}himmel/himmelansicht.css?v={hv["himmel.css"]}">\n'
    return seite(S_T(lang, "Himmel für Ort und Zeit | Year in the Sky", "Sky for place and time | Year in the Sky"),
                 lang, inhalt, t, tiefe,
                 kopf_meta(S_T(lang, "Himmelsansicht mit freiem Standort und Zeit.", "Sky view for any location and time."),
                           "himmel/", "en/himmel/", lang), js, kz)


def sichtbar_regel():
    """REGEL_DE/REGEL_EN aus tools/ereignisse/ereignisse.py (dort gilt die Regel; per ast gelesen, ohne Import)"""
    import ast
    q = HIER.parent / "tools" / "ereignisse" / "ereignisse.py"
    r = {}
    if q.exists():
        for k in ast.parse(q.read_text(encoding="utf-8")).body:
            if isinstance(k, ast.Assign) and len(k.targets) == 1 and getattr(k.targets[0], "id", "") in ("REGEL_DE", "REGEL_EN"):
                r[k.targets[0].id] = ast.literal_eval(k.value)
    return r


QM_V = {n: hashlib.md5((HIER / n).read_bytes()).hexdigest()[:8] if (HIER / n).exists() else "0"
        for n in ("quellen.js", "quellen.css")}


def quellenmonitor(lang, tiefe):
    """Abschnitt im Impressum: Ampel je externer Quelle, quellen.js liest /sat/quellen-status.json."""
    kopf = S_T(lang, "Erreichbarkeit der Quellen", "Availability of the sources")
    text = S_T(lang, "Ein Monitor auf dem Server, der auch /sat/ rechnet, fragt alle 30 Minuten jede externe "
                     "Datenquelle einmal leicht an und hält Antwort, Antwortzeit, Lesbarkeit und das Alter der Daten "
                     "fest. Grün: liefert. Gelb: langsam, Daten älter als üblich oder Alter unklar. Rot: keine "
                     "Antwort, Fehlercode oder unlesbare Daten.",
               "A monitor on the server that also computes /sat/ sends one lightweight request to every external "
               "data source every 30 minutes and records the response, response time, whether the data can be "
               "read, and how old the data are. Green: responding. Yellow: slow, stale data or age unclear. "
               "Red: no answer, an error code or unreadable data.")
    lade = S_T(lang, "Stand wird geladen …", "Loading status …")
    return (f'<h2 id="erreichbarkeit">{kopf}</h2><p>{text}</p>'
            f'<div id="quellenmonitor" data-quelle="{w(tiefe)}sat/quellen-status.json" '
            f'data-beispiel="{w(tiefe)}impressum/quellen-beispiel.json" aria-live="polite">'
            f'<p class="leise">{lade}</p><noscript><p class="leise">'
            f'{S_T(lang, "Die Ampeln brauchen JavaScript.", "The status lights need JavaScript.")}</p></noscript></div>')


def impressum(lang):
    t = T[lang]
    tiefe = 2 if lang == "en" else 1
    de = lang == "de"
    qm = quellenmonitor(lang, tiefe)
    zeilen = "".join(
        f'<tr><td><a href="{u}">{e_(n if isinstance(n, str) else n[0 if de else 1])}</a></td><td>{e_(vd if de else ve)}</td>'
        f'<td>{e_(ld if de else le)}</td></tr>' for n, u, vd, ve, ld, le in QUELLEN)
    haw = '<a href="https://www.haw-kiel.de/">' + ("Hochschule für Angewandte Wissenschaften Kiel" if de else
                                                    "Kiel University of Applied Sciences") + "</a>"
    issues = f'<a href="{REPO_CODE}/issues">{REPO_CODE.replace("https://", "")}/issues</a>'
    regel = sichtbar_regel().get("REGEL_DE" if de else "REGEL_EN")
    regel = (f'<h2 id="sichtbar">{S_T(lang, "Was heißt „sichtbar“?", "What does “visible” mean?")}</h2>'
             f'<p>{e_(regel)}</p>') if regel else ""
    if de:
        text = (f"<h2>Impressum</h2><p>Year in the Sky (Himmelsjahr) ist ein privates, nicht-kommerzielles Projekt "
                f"für Hobby-Astronomen.</p><p>Verantwortlich: Prof. Thomas Rinder, {haw}, Sternwarte.</p>"
                f"<p>Kontakt: über die Issues des Quellcode-Repositorys, {issues}.</p>"
                + (f"<p>Wer das Projekt unterstützen möchte: {spendenlink(lang)}.</p>" if SPONSORS else "") +
                "<h2>Lizenzen</h2>"
                '<p>Ergebnisse (PDFs, KML, Karten, Daten und Texte dieser Seite): '
                '<a href="https://creativecommons.org/licenses/by/4.0/deed.de">CC BY 4.0</a>, '
                "Namensnennung „Year in the Sky“.<br>"
                f'Quellcode (Rechnung, Auswertung, Seitengenerator): MIT-Lizenz, <a href="{REPO_CODE}">{REPO_CODE}</a>.<br>'
                f'Seite selbst: <a href="{REPO_SEITE}">{REPO_SEITE}</a>.</p>'
                f"{regel}"
                "<h2>Werkzeuge und Daten</h2>"
                '<table class="quellen"><thead><tr><th>Werkzeug / Daten</th><th>wofür</th><th>Lizenz, Bedingungen</th></tr></thead>'
                f"<tbody>{zeilen}</tbody></table>{qm}"
                "<h2>Haftung und Datenschutz</h2><p>Alle Angaben ohne Gewähr; Zeiten und Orte sind gerechnet und "
                "vor einer Beobachtung zu prüfen. Diese Seite setzt keine Cookies und erhebt selbst keine Daten. "
                "Sie liegt bei GitHub Pages. Erst wenn Sie eine Karte laden, werden Kartenkacheln von "
                "tile.openstreetmap.org abgerufen, das dabei wie jeder Webserver die IP-Adresse sieht. Die Seite "
                "/sat/ holt außerdem den Sonnenwind jede Minute direkt bei services.swpc.noaa.gov (NOAA, USA); "
                "auch dieser Server sieht dabei die IP-Adresse. Beim Öffnen der Seite Neues lädt der Browser die "
                "Meldungen und Vorschaubilder direkt von nasa.gov, esahubble.org und esawebb.org; diese Server "
                "sehen dabei ebenfalls die IP-Adresse. Die Seite Sonne lädt die Sonnenbilder direkt von "
                "sdo.gsfc.nasa.gov und die Fleckengruppen von services.swpc.noaa.gov (beide NASA/NOAA, USA), "
                "alle 15 Minuten neu; „Meinen Standort nutzen“ bleibt im Browser und wird nicht übertragen.</p>")
    else:
        text = (f"<h2>Legal notice</h2><p>Year in the Sky is a private, non-commercial project for amateur "
                f"astronomers.</p><p>Responsible: Prof. Thomas Rinder, {haw}, observatory.</p>"
                f"<p>Contact: via the issues of the source code repository, {issues}.</p>"
                + (f"<p>If you would like to support the project: {spendenlink(lang)}.</p>" if SPONSORS else "") +
                "<h2>Licences</h2>"
                '<p>Results (PDFs, KML, maps, data and the text of this site): '
                '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>, '
                "attribution “Year in the Sky”.<br>"
                f'Source code (computation, analysis, site generator): MIT licence, <a href="{REPO_CODE}">{REPO_CODE}</a>.<br>'
                f'This site: <a href="{REPO_SEITE}">{REPO_SEITE}</a>.</p>'
                f"{regel}"
                "<h2>Tools and data</h2>"
                '<table class="quellen"><thead><tr><th>Tool / data</th><th>used for</th><th>licence, terms</th></tr></thead>'
                f"<tbody>{zeilen}</tbody></table>{qm}"
                "<h2>Disclaimer and privacy</h2><p>No warranty; times and places are computed and should be checked "
                "before observing. This site sets no cookies and collects no data itself. It is hosted on GitHub "
                "Pages. Only when you load a map are tiles fetched from tile.openstreetmap.org, which, like any web "
                "server, sees your IP address. The /sat/ page also fetches the solar wind every minute directly from "
                "services.swpc.noaa.gov (NOAA, USA); that server sees your IP address as well. When you open the "
                "News page, your browser loads the news items and preview images directly from nasa.gov, "
                "esahubble.org and esawebb.org; these servers see your IP address as well. The Sun page loads the "
                "solar images directly from sdo.gsfc.nasa.gov and the sunspot groups from services.swpc.noaa.gov "
                "(both NASA/NOAA, USA), refreshed every 15 minutes; “Use my location” stays in the browser and is "
                "not transmitted.</p>")
    andere = "../../impressum/" if lang == "en" else "../en/impressum/"
    inhalt = (f'<header><div class="innen">{kopfnav(t, lang, tiefe, "", andere, op="")}<h1>{e_(t["impressum"])}</h1>'
              f'</div></header><main class="text" id="inhalt">{text}</main>' + fusszeile(t, lang, tiefe))
    meta = kopf_meta(S_T(lang, "Impressum, Lizenzen und verwendete Werkzeuge und Daten von Year in the Sky.",
                         "Legal notice, licences, and the tools and data used by Year in the Sky."),
                     "impressum/", "en/impressum/", lang)
    kz = f'<link rel="stylesheet" href="{w(tiefe)}impressum/quellen.css?v={QM_V["quellen.css"]}">\n'
    js = f'<script src="{w(tiefe)}impressum/quellen.js?v={QM_V["quellen.js"]}"></script>'
    return seite(f'{t["impressum"]} | Year in the Sky', lang, inhalt, t, tiefe, meta, js=js, kopf_zusatz=kz)


def impressum_dateien(repo):
    """quellen.js/.css und die Beispiel-Statusdatei (solange der Monitor nichts veroeffentlicht) nach /impressum/."""
    (repo / "impressum").mkdir(parents=True, exist_ok=True)
    for n in ("quellen.js", "quellen.css", "quellen-beispiel.json"):
        shutil.copy2(HIER / n, repo / "impressum" / n)


NEWS_V = {n: hashlib.md5((HIER / n).read_bytes()).hexdigest()[:8] if (HIER / n).exists() else "0"
          for n in ("news.js", "news.css")}
NEWS_QUELLEN = [("NASA", "https://www.nasa.gov/news/"), ("ESA/Hubble", "https://esahubble.org/news/"),
                ("ESA/Webb", "https://esawebb.org/news/")]


def newsseite(lang):
    """/news/ und /en/news/: Meldungen von NASA, ESA/Hubble, ESA/Webb; holt site/news.js direkt im Browser (CORS)"""
    t = T[lang]
    tiefe = 2 if lang == "en" else 1
    andere = "../../news/" if lang == "en" else "../en/news/"
    links = ", ".join(f'<a href="{u}">{n}</a>' for n, u in NEWS_QUELLEN)
    titel = S_T(lang, "Neues aus Astronomie und Raumfahrt", "News from astronomy and spaceflight")
    intro = S_T(lang, "Aktuelle Meldungen von NASA, ESA/Hubble und ESA/Webb. Die Meldungen sind englischsprachig "
                      "und kommen direkt von den Quellen; ein Klick öffnet den Originalartikel.",
                "Current news from NASA, ESA/Hubble and ESA/Webb, loaded directly from the sources; a click opens "
                "the original article.")
    inhalt = (f'<header><div class="innen">{kopfnav(t, lang, tiefe, "neues", andere, op="")}<h1>{e_(titel)}</h1>'
              f'</div></header><main id="inhalt"><p class="news-intro">{e_(intro)}</p>'
              f'<div id="news" class="news" aria-live="polite"><noscript><p>'
              + S_T(lang, "Die Meldungen werden mit JavaScript geladen. Direkt bei den Quellen: ",
                    "The news is loaded with JavaScript. Directly at the sources: ") + links + '.</p></noscript></div>'
              f'<p class="news-quellen">{S_T(lang, "Quellen", "Sources")}: {links}. '
              + S_T(lang, "Bilder von NASA meist gemeinfrei; ESA/Hubble und ESA/Webb unter CC BY 4.0.",
                    "NASA images mostly public domain; ESA/Hubble and ESA/Webb under CC BY 4.0.")
              + '</p></main>' + fusszeile(t, lang, tiefe))
    meta = kopf_meta(S_T(lang, "Aktuelle Meldungen aus Astronomie und Raumfahrt von NASA und ESA.",
                         "Current astronomy and spaceflight news from NASA and ESA."), "news/", "en/news/", lang)
    kz = f'<link rel="stylesheet" href="{w(tiefe)}news/news.css?v={NEWS_V["news.css"]}">\n'
    js = f'<script src="{w(tiefe)}news/news.js?v={NEWS_V["news.js"]}"></script>'
    return seite(f"{titel} | Year in the Sky", lang, inhalt, t, tiefe, meta, js, kz)


HEUTE_V = {n: hashlib.md5((HIER / n).read_bytes()).hexdigest()[:8] if (HIER / n).exists() else "0"
           for n in ("heute.js", "heute.css")}


def heuteseite(lang):
    """/heute/ und /en/heute/: Was lohnt sich heute Nacht? (heute.js rechnet im Browser mit himmelansicht.js)"""
    t = T[lang]
    tiefe = 2 if lang == "en" else 1
    andere = "../../heute/" if lang == "en" else "../en/heute/"
    titel = S_T(lang, "Was lohnt sich heute Nacht?", "What's worth observing tonight?")
    intro = S_T(lang, "Mond, Planeten, Messier-Objekte und helle Doppelsterne für die kommende Nacht, sortiert nach "
                      "Zeitfenster in der Dunkelheit, Mond, Gerät und (für Kiel) Wolkenvorhersage. Ein Klick öffnet "
                      "das Ziel zur besten Zeit in der Himmelskarte, mit dem Gesichtsfeld des Geräts.",
                "The Moon, planets, Messier objects and bright double stars for the coming night, ranked by time "
                "window in darkness, the Moon, your device and (for Kiel) the cloud forecast. A click opens the "
                "target at its best time in the sky map, with the device's field of view.")
    inhalt = (f'<header><div class="innen">{kopfnav(t, lang, tiefe, "", andere, op="")}<h1>{e_(titel)}</h1>'
              f'<p>{e_(intro)}</p></div></header><main id="inhalt"><div id="heute-app">'
              f'<noscript><p>' + S_T(lang, "Die Liste wird im Browser mit JavaScript berechnet.",
                                     "The list is computed in the browser with JavaScript.") + '</p></noscript>'
              f'</div><p class="leise">' + S_T(
                  lang, "Daten: Sonne, Mond, Planeten NAIF SPICE DE442; Messier-Objekte OpenNGC (CC BY-SA 4.0), "
                        "Vorschaubilder DSS (STScI/NASA, CDS); Sterne Hipparcos; Wolken DWD ICON über Open-Meteo "
                        "(CC BY 4.0). Ohne Gewähr.",
                  "Data: Sun, Moon, planets NAIF SPICE DE442; Messier objects OpenNGC (CC BY-SA 4.0), previews "
                  "DSS (STScI/NASA, CDS); stars Hipparcos; clouds DWD ICON via Open-Meteo (CC BY 4.0). "
                  "No warranty.") + '</p></main>' + fusszeile(t, lang, tiefe))
    hw = HIER.parent / "tools" / "himmel" / "web"
    hjs = hashlib.md5((hw / "himmel.js").read_bytes()).hexdigest()[:8] if (hw / "himmel.js").exists() else "0"
    meta = kopf_meta(S_T(lang, "Welche Himmelsobjekte lohnen sich heute Nacht? Mond, Planeten, Messier-Objekte und "
                               "Doppelsterne mit bester Zeit, für Ort und Gerät.",
                         "Which sky objects are worth observing tonight? Moon, planets, Messier objects and double "
                         "stars with their best time, for your place and device."), "heute/", "en/heute/", lang)
    kz = f'<link rel="stylesheet" href="{w(tiefe)}heute/heute.css?v={HEUTE_V["heute.css"]}">\n'
    js = (f'<script src="{w(tiefe)}himmel/himmelansicht.js?v={hjs}"></script>\n'
          f'<script src="{w(tiefe)}heute/heute.js?v={HEUTE_V["heute.js"]}"></script>\n'
          f'<script>Heute.seite(document.getElementById("heute-app"), {{wurzel: "{w(tiefe)}", sprache: "{lang}"}});'
          f'</script>')
    return seite(f"{titel} | Year in the Sky", lang, inhalt, t, tiefe, meta, js, kz)


SONNE_V = {n: hashlib.md5((HIER / n).read_bytes()).hexdigest()[:8] if (HIER / n).exists() else "0"
           for n in ("sonne.js", "sonne.css", "sonne_ephem.js")}


def sonnenseite(lang):
    """/sonne/ und /en/sonne/: SDO/HMI-Weissbild mit P, B0, L0 (sonne_ephem.js), NOAA-Gruppen, Relativzahl, Archiv"""
    t = T[lang]
    tiefe = 2 if lang == "en" else 1
    andere = "../../sonne/" if lang == "en" else "../en/sonne/"
    titel = S_T(lang, "Sonnenflecken verfolgen", "Tracking sunspots")
    intro = S_T(lang, "Die Sonne von heute im Weißlicht, aufgenommen vom Solar Dynamics Observatory der NASA, mit den "
                      "Fleckengruppen der NOAA und dem Gradnetz der Sonne. Die Ausrichtung lässt sich so drehen, wie "
                      "die Sonne im eigenen Fernrohr erscheint.",
                "Today's Sun in white light, taken by NASA's Solar Dynamics Observatory, with the NOAA sunspot "
                "groups and the solar grid. The orientation can be turned to match the view in your own telescope.")
    warnung = S_T(
        lang, "<strong>Nie ungeschützt in die Sonne blicken.</strong> Weder mit bloßem Auge noch durch Fernglas, "
              "Fernrohr oder Kamerasucher: schon ein kurzer Blick kann das Auge dauerhaft schädigen. Beobachten Sie "
              "nur mit einem zertifizierten Sonnenfilter (Folie oder Glas nach ISO 12312-2 bzw. für Fernrohre "
              "ausgewiesen), der fest <em>vor</em> dem Objektiv sitzt, unbeschädigt ist und nicht verrutschen kann, "
              "oder per Projektion auf einen Schirm. Okular-Sonnenfilter, Rauchglas, Sonnenbrillen, CDs oder "
              "belichteter Film schützen nicht. Sucherfernrohr abdecken, Kinder nie allein beobachten lassen.",
        "<strong>Never look at the Sun without protection.</strong> Not with the naked eye, nor through binoculars, "
        "a telescope or a camera viewfinder: even a brief look can damage the eye permanently. Observe only with a "
        "certified solar filter (film or glass to ISO 12312-2 or made for telescopes) fixed securely <em>in front "
        "of</em> the objective, undamaged and unable to slip, or by projection onto a screen. Eyepiece sun "
        "filters, smoked glass, sunglasses, CDs or exposed film do not protect. Cover the finder scope, and never "
        "let children observe unsupervised.")
    erkl = S_T(lang, [
        ("P (Positionswinkel)", "Winkel der Rotationsachse der Sonne gegen die Nordrichtung am Himmel, positiv nach "
         "Osten; schwankt im Jahr zwischen −26° und +26°."),
        ("B₀", "heliographische Breite der Scheibenmitte: um bis zu 7,25° sieht man mehr vom Nord- oder Südpol."),
        ("L₀ und Carrington-Rotation", "Carrington-Länge des Zentralmeridians; sie nimmt um 13,2° am Tag ab. Eine "
         "Rotation dauert von der Erde aus gesehen 27,28 Tage. Westlich der Mitte gilt L = L₀ + Abstand."),
        ("Zenit oben", "So steht das Bild im Fernrohr auf einer azimutalen Montierung (Dobson, Fotostativ) oder "
         "mit Filterbrille: oben ist der Zenit. Der parallaktische Winkel q dreht sich dabei im Lauf des Tages."),
        ("Himmelsnord oben", "So steht das Bild auf einer parallaktisch ausgerichteten Montierung, Norden oben, "
         "Osten links. Ohne Nachführung wandert die Sonne Richtung W aus dem Bild."),
        ("Im Fernrohr", "Ein Linsen- oder Spiegelfernrohr ohne Zenitspiegel dreht das Bild um 180°; ein "
         "Zenitspiegel macht es seitenverkehrt. Bei der Projektion hängt es davon ab, von welcher Seite man auf den "
         "Schirm schaut. Am einfachsten: das Fernrohr kurz anhalten und beobachten, wohin die Sonne driftet (W)."),
        ("Relativzahl", "Nach Rudolf Wolf R = 10·g + f (g Gruppen, f Einzelflecken), hier aus den Meldungen der "
         "NOAA. Die internationale Relativzahl von SILSO wird mit Beobachternetz und Faktor bestimmt und weicht "
         "etwas ab."),
    ], [
        ("P (position angle)", "angle of the solar rotation axis against celestial north, positive towards east; "
         "varies over the year between −26° and +26°."),
        ("B₀", "heliographic latitude of the disc centre: up to 7.25° more of the north or south pole is visible."),
        ("L₀ and Carrington rotation", "Carrington longitude of the central meridian; it decreases by 13.2° per "
         "day. One rotation, seen from Earth, takes 27.28 days. West of the centre, L = L₀ + distance."),
        ("Zenith up", "the view through a telescope on an alt-az mount (Dobsonian, photo tripod) or with eclipse "
         "glasses: the zenith is at the top. The parallactic angle q turns during the day."),
        ("Celestial north up", "the view on a polar-aligned equatorial mount, north up, east left. Without "
         "tracking the Sun drifts out of the field towards W."),
        ("In the telescope", "a refractor or reflector without a star diagonal rotates the image by 180°; a "
         "diagonal mirrors it. With projection it depends on which side of the screen you look at. Easiest: stop "
         "the drive and watch where the Sun drifts (W)."),
        ("Sunspot number", "after Rudolf Wolf R = 10·g + s (g groups, s individual spots), here from the NOAA "
         "reports. The international sunspot number from SILSO uses a network of observers and a scale factor and "
         "differs somewhat."),
    ])
    dl = "".join(f"<dt>{e_(a)}</dt><dd>{e_(b)}</dd>" for a, b in erkl)
    quellen = S_T(
        lang, 'Bilder: Courtesy of NASA/SDO and the HMI science team (<a href="https://sdo.gsfc.nasa.gov/">'
              'sdo.gsfc.nasa.gov</a>). Fleckengruppen und Relativzahl: <a href="https://www.swpc.noaa.gov/">NOAA '
              'Space Weather Prediction Center</a>. Internationale Relativzahl: <a href="https://www.sidc.be/SILSO/">'
              'WDC-SILSO, Royal Observatory of Belgium, Brüssel</a>. P, B₀, L₀ nach Meeus, im Browser gerechnet. '
              'Ohne Gewähr.',
        'Images: Courtesy of NASA/SDO and the HMI science team (<a href="https://sdo.gsfc.nasa.gov/">'
        'sdo.gsfc.nasa.gov</a>). Sunspot groups and number: <a href="https://www.swpc.noaa.gov/">NOAA Space Weather '
        'Prediction Center</a>. International sunspot number: <a href="https://www.sidc.be/SILSO/">WDC-SILSO, Royal '
        'Observatory of Belgium, Brussels</a>. P, B₀, L₀ after Meeus, computed in the browser. No warranty.')
    inhalt = (f'<header><div class="innen">{kopfnav(t, lang, tiefe, "sonne", andere, op="")}<h1>{e_(titel)}</h1>'
              f'<p>{e_(intro)}</p></div></header><main id="inhalt">'
              f'<div class="sonne-warnung" role="note">{warnung}</div>'
              f'<div id="sonne" data-archiv="{w(tiefe)}sonne/archiv/"><noscript><p>'
              + S_T(lang, "Bild und Daten werden mit JavaScript geladen. Direkt bei den Quellen: ",
                    "Image and data are loaded with JavaScript. Directly at the sources: ")
              + '<a href="https://sdo.gsfc.nasa.gov/data/">SDO</a>, '
                '<a href="https://www.swpc.noaa.gov/products/solar-region-summary">NOAA SWPC</a>.</p></noscript></div>'
              f'<h2>{S_T(lang, "Die Rotation im Zeitraffer", "The rotation as a time-lapse")}</h2>'
              f'<p class="leise">{S_T(lang, "SDO-Bilder alle 6 Stunden (bei 27 Tagen alle 12 Stunden), Sonnennord oben, Osten links. Die Flecken ziehen in etwa 13,5 Tagen von Ost nach West über die Scheibe und werden zum Rand hin schmal (Verkürzung). Das Carrington-Netz dreht mit der Sonne; die Kreise zeigen die NOAA-Gruppen. Die Bilder werden erst geladen, wenn der Abschnitt sichtbar wird (bis zu 4 MB).", "SDO images every 6 hours (every 12 hours for 27 days), solar north up, east left. The spots cross the disc from east to west in about 13.5 days and become narrow towards the limb (foreshortening). The Carrington grid rotates with the Sun; the circles mark the NOAA groups. The images are only loaded once this section comes into view (up to 4 MB).")}</p>'
              f'<div id="sonne-film"></div>'
              f'<h2>{S_T(lang, "Die letzte Rotation", "The last rotation")}</h2>'
              f'<p class="leise">{S_T(lang, "Ein Bild je Tag um 0 Uhr UTC, das neueste zuerst. So sieht man, wie die Gruppen über die Scheibe wandern, wachsen und vergehen. Ein Klick öffnet das große Bild.", "One image per day at 0 h UTC, newest first: watch the groups cross the disc, grow and decay. A click opens the large image.")}</p>'
              f'<div id="sonne-archiv"></div>'
              f'<h2>{S_T(lang, "So liest man das Bild", "How to read the image")}</h2>'
              f'<dl class="sonne-erkl">{dl}</dl>'
              f'<p class="sonne-quellen">{quellen}</p></main>' + fusszeile(t, lang, tiefe))
    meta = kopf_meta(S_T(lang, "Sonnenflecken verfolgen: aktuelles SDO-Weißlichtbild mit NOAA-Gruppen, P, B0, L0 "
                               "und Ausrichtung fürs eigene Fernrohr.",
                         "Tracking sunspots: current SDO white-light image with NOAA groups, P, B0, L0 and the "
                         "orientation for your own telescope."), "sonne/", "en/sonne/", lang)
    kz = f'<link rel="stylesheet" href="{w(tiefe)}sonne/sonne.css?v={SONNE_V["sonne.css"]}">\n'
    js = (f'<script src="{w(tiefe)}sonne/sonne_ephem.js?v={SONNE_V["sonne_ephem.js"]}"></script>\n'
          f'<script src="{w(tiefe)}sonne/sonne.js?v={SONNE_V["sonne.js"]}"></script>')
    return seite(f"{titel} | Year in the Sky", lang, inhalt, t, tiefe, meta, js, kz)


def sitemap(repo):
    """sitemap.xml mit allen Seiten aller gebauten Orte (DE/EN als Sprachfassungen) und robots.txt"""
    heute = dt.date.today().isoformat()
    paare = [("impressum/", "en/impressum/"), ("himmel/", "en/himmel/"), ("news/", "en/news/"), ("heute/", "en/heute/"),
             ("sonne/", "en/sonne/")]
    for o in ORTE:
        op = praefix(o)
        js = jahre_von(repo / op)
        if not js:
            continue
        paare.append((op, f"{op}en/"))
        for y in js:
            paare.append((f"{op}{y}/", f"{op}{y}/en/"))
            if (repo / op / y / "interaktiv").exists():
                paare.append((f"{op}{y}/interaktiv/", f"{op}{y}/en/interaktiv/"))
    z = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for de_, en_ in paare:
        for eigen in (de_, en_):
            z.append(f"<url><loc>{BASIS}{eigen}</loc><lastmod>{heute}</lastmod>"
                     f'<xhtml:link rel="alternate" hreflang="de" href="{BASIS}{de_}"/>'
                     f'<xhtml:link rel="alternate" hreflang="en" href="{BASIS}{en_}"/></url>')
    z.append("</urlset>")
    (repo / "sitemap.xml").write_text("\n".join(z) + "\n", encoding="utf-8", newline="\n")
    (repo / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASIS}sitemap.xml\n", encoding="utf-8",
                                     newline="\n")


def schreibe_text(p, s):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s, encoding="utf-8", newline="\n")


def main():
    global ZIEL
    ap = argparse.ArgumentParser()
    ap.add_argument("ergebnisse")
    ap.add_argument("repo")
    ap.add_argument("jahr")
    ap.add_argument("--ort", default=None, help="Kennung aus der Ortsliste (Standard: \"standard\" der Liste)")
    ap.add_argument("--orte", default=str(HIER.parent.parent / "data" / "orte.json"))
    ap.add_argument("--site", default=None, help="Standortname in der Fusszeile (Standard: lang_de aus orte.json)")
    ap.add_argument("--ereignisse")
    ap.add_argument("--himmel")
    ap.add_argument("--sponsors", action="store_true", help="Spendenlink (GitHub Sponsors) in Fusszeile und Impressum")
    a = ap.parse_args()
    if a.sponsors:
        global SPONSORS
        SPONSORS = True
    lade_orte(a.orte)
    o = next((x for x in ORTE if x["id"] == (a.ort or STANDARD)), None)
    if not o:
        raise SystemExit(f"Ort {a.ort} fehlt in {a.orte}")
    setze_ort(o)
    quelle, repo, j = pathlib.Path(a.ergebnisse), pathlib.Path(a.repo), a.jahr
    eq = pathlib.Path(a.ereignisse) if a.ereignisse else quelle
    oid = o["id"]
    ZIEL = repo / OP / j
    for x in ("dateien", "karten", "daten", "en"):
        (ZIEL / x).mkdir(parents=True, exist_ok=True)
    (repo / "en").mkdir(exist_ok=True)
    dateien = []
    for p in sorted(quelle.iterdir()):
        if p.suffix.lower() in (".pdf", ".kml") and j in p.name.replace("-", ""):
            shutil.copy2(p, ZIEL / "dateien" / p.name)
            dateien.append(p.name)
    # Ereigniskatalog (tools/ereignisse/ereignisse.py --ort <id>)
    K = heute = None
    if (eq / f"ereignisse_{oid}_{j}.json").exists():
        for n in (f"ereignisse_{oid}_{j}.json", f"heute_{oid}_{j}.json"):
            shutil.copy2(eq / n, ZIEL / "daten" / n)
        for lang in ("de", "en"):
            n = f"ereignisse_{oid}_{j}_{lang}.ics"
            shutil.copy2(eq / n, ZIEL / "dateien" / n)
        K = json.loads((ZIEL / "daten" / f"ereignisse_{oid}_{j}.json").read_text(encoding="utf-8"))
        heute = json.loads((ZIEL / "daten" / f"heute_{oid}_{j}.json").read_text(encoding="utf-8"))
    else:
        print(f"Hinweis: kein ereignisse_{oid}_{j}.json in {eq}; Jahresseite ohne Ereignisliste")
    # Karten: zentrale Sonnenfinsternisse, Kleinplaneten- und Planetenbedeckungen
    karten = []

    def schreibe(d, k):
        for v in (d, fassung(d, "en", dateien)):           # deutsche und (falls da) englische Karte
            kv = k if v == d else dict(kml_zu_karte(quelle / v), **{x: k[x] for x in k if x != "ordner"})
            if v != d:
                for oe, o_de in zip(kv["ordner"], k["ordner"]):
                    oe["rahmen"], oe["sichtbar"] = o_de.get("rahmen", True), o_de.get("sichtbar", True)
            kv = dict(kv, ort=dict(lat=o["lat"], lon=o["lon"], name=kurz(o, "de" if v == d else "en")))
            (ZIEL / "karten" / v.replace(".kml", ".geojson")).write_text(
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
            for oe in k["ordner"]:                      # Rahmen nur aus Zone und Zentrallinie
                oe["rahmen"] = not oe["name"].startswith(("Partielle", "Uhrzeit"))
                oe["sichtbar"] = not oe["name"].startswith("Uhrzeit")
            e = fassung(d, "en", dateien)
            if e != d:                                 # Titel aus der englischen KML
                en = ET.parse(quelle / e).getroot().find("k:Document/k:name", NS).text
            # Datum im Titel ist das UT-Datum der KML; liegt das Maximum in Ortszeit am naechsten Tag, Ortsdatum nehmen
            ev = next((x for x in (K or {}).get("ereignisse", []) if x.get("karte") == d[:-4]), None)
            if ev:
                ut, lo = dt.date(int(m[1]), int(m[2]), int(m[3])), dt.date.fromisoformat(ev["ortszeit"][:10])
                if ut != lo:
                    f_ = lambda t, l: f"{t.day}. {MON['de'][t.month - 1]} {t.year}" if l == "de" else f"{t.day} {MON['en'][t.month - 1]} {t.year}"
                    name, en = name.replace(f_(ut, "de"), f_(lo, "de")), en.replace(f_(ut, "en"), f_(lo, "en"))
            schreibe(d, k)
            karten.append((name, en, d.replace(".kml", ".geojson"), d, functools.partial(karten_vorschau, k, o, "sofi")))
    for d in dateien:
        if d.startswith("ASTEROIDS_") and d.endswith("_Bedeckungen.kml"):
            k = kml_zu_karte(quelle / d)
            k["label_zoom"] = 7
            schreibe(d, k)
            n_de, n_en = o["name_de"], o["name_en"]
            karten.append((f"Sternbedeckungen durch Kleinplaneten (Schattenpfade um {n_de})",
                           f"Stellar occultations by asteroids (shadow paths near {n_en})",
                           d.replace(".kml", ".geojson"), d, functools.partial(karten_vorschau, k, o, "asteroiden")))
    for d in dateien:
        if d.startswith("OCCULT_") and d.endswith("_Planeten.kml"):
            k = kml_zu_karte(quelle / d)
            k["label_zoom"] = 3
            for i, oe in enumerate(k["ordner"]):          # Standort und erstes Ereignis an, Rahmen um dessen Zone
                oe["rahmen"] = i == 1
                oe["sichtbar"] = i <= 1
            schreibe(d, k)
            karten.append((f"Sternbedeckungen durch Planeten (weltweit, fein um {o['name_de']}; Ereignis rechts oben wählen)",
                           f"Stellar occultations by planets (worldwide, detailed near {o['name_en']}; pick the event top right)",
                           d.replace(".kml", ".geojson"), d, functools.partial(karten_vorschau, k, o, "planeten")))
    # Planetenmonde: Monatsschema /<J>/monde/ aus monde_<ort>_<J>.json (ereignisse.py)
    global MONDSEITE
    mq = eq / f"monde_{oid}_{j}.json"
    MONDSEITE = mq.exists()
    if MONDSEITE:
        shutil.copy2(mq, ZIEL / "daten" / mq.name)
        M = json.loads(mq.read_text(encoding="utf-8"))
        schreibe_text(ZIEL / "monde" / "index.html", mondseite(j, "de", M, K, o["tz"]))
        schreibe_text(ZIEL / "en" / "monde" / "index.html", mondseite(j, "en", M, K, o["tz"]))
    site = a.site or o.get("lang_de") or o["name_de"]
    jahre = jahre_von(repo / OP)
    schreibe_text(ZIEL / "index.html", jahresseite(j, "de", dateien, karten, site, K, heute, jahre))
    site_en = a.site or o.get("lang_en") or o["name_en"]
    schreibe_text(ZIEL / "en" / "index.html", jahresseite(j, "en", dateien, karten, site_en, K, heute, jahre))
    # gemeinsame Dateien
    schreibe_text(repo / "stil.css", CSS.strip() + "\n")
    schreibe_text(repo / "seite.js", SEITE_JS)
    schreibe_text(repo / "karte.js", JS.strip() + "\n")
    shutil.copy2(HIER / "hintergrund.svg", repo / "hintergrund.svg")
    shutil.copy2(LAND, repo / "land110.json")
    for q in LOGO.glob("*"):                       # Logo, Favicons, og.png in die Wurzel
        shutil.copy2(q, repo / q.name)
    if not (LEAFLET_LOKAL / "leaflet.js").exists():
        raise SystemExit("build/site/leaflet/ fehlt (Leaflet 1.9.4: leaflet.js, leaflet.css, images/, LICENSE)")
    shutil.copytree(LEAFLET_LOKAL, repo / "leaflet", dirs_exist_ok=True)
    # Himmelsansicht (fuer alle Orte)
    hw = HIER.parent / "tools" / "himmel" / "web"
    (repo / "himmel").mkdir(exist_ok=True)
    if (hw / "himmel.js").exists():
        shutil.copy2(hw / "himmel.js", repo / "himmel" / "himmelansicht.js")
        shutil.copy2(hw / "himmel.css", repo / "himmel" / "himmelansicht.css")
    if a.himmel:                                   # bahnen_<J>.json (kompakt) oder daten_<J>.js (alt)
        hq = pathlib.Path(a.himmel)
        shutil.copy2(hq, repo / "himmel" / (f"bahnen_{j}.json" if hq.suffix == ".json" else f"daten_{j}.js"))
        mj = hq.parent / f"monde_{j}.json"           # Lage der Planetenmonde (tools/monde), fuer den Zoom in /himmel/
        if mj.exists():
            shutil.copy2(mj, repo / "himmel" / mj.name)
    sk = HIER.parent.parent / "data" / "himmel" / "sternkatalog.json"
    if sk.exists():
        shutil.copy2(sk, repo / "sternkatalog.json")
    if a.orte and pathlib.Path(a.orte).exists():
        shutil.copy2(a.orte, repo / "himmel" / "orte.json")
    # Ortssuche und Zeitzonen der Himmelsansicht (tools/himmel/weltorte_bauen.py, GeoNames); getrennt von orte.json,
    # die der Satelliten-Container liest
    for n in ("weltorte.json", "zonenpunkte.json"):
        q = HIER.parent.parent / "data" / "himmel" / n
        if q.exists():
            shutil.copy2(q, repo / "himmel" / n)
    jb = sorted(int(p.stem[7:]) for p in (repo / "himmel").glob("bahnen_*.json"))
    jd = sorted(int(p.stem[6:]) for p in (repo / "himmel").glob("daten_*.js"))
    jh = jb or jd
    if jh:
        schreibe_text(repo / "himmel" / "index.html", himmelseite("de", jb, jd))
        schreibe_text(repo / "en" / "himmel" / "index.html", himmelseite("en", jb, jd))
    # Startseiten aller gebauten Orte neu (die Ortswahl kennt dann auch einen neuen Ort)
    gebaut = [x for x in ORTE if jahre_von(repo / praefix(x))]
    for x in gebaut:
        setze_ort(x)
        schreibe_text(repo / OP / "index.html", startseite(repo, "de", gebaut))
        schreibe_text(repo / OP / "en" / "index.html", startseite(repo, "en", gebaut))
    setze_ort(o)
    for lang, ordner in (("de", repo / "impressum"), ("en", repo / "en" / "impressum")):
        schreibe_text(ordner / "index.html", impressum(lang))
    impressum_dateien(repo)
    (repo / "news").mkdir(exist_ok=True)
    for n in ("news.js", "news.css"):
        shutil.copy2(HIER / n, repo / "news" / n)
    for lang, ordner in (("de", repo / "news"), ("en", repo / "en" / "news")):
        schreibe_text(ordner / "index.html", newsseite(lang))
    (repo / "heute").mkdir(exist_ok=True)
    for n in ("heute.js", "heute.css"):
        shutil.copy2(HIER / n, repo / "heute" / n)
    for lang, ordner in (("de", repo / "heute"), ("en", repo / "en" / "heute")):
        schreibe_text(ordner / "index.html", heuteseite(lang))
    (repo / "sonne").mkdir(exist_ok=True)
    for n in ("sonne.js", "sonne.css", "sonne_ephem.js"):
        shutil.copy2(HIER / n, repo / "sonne" / n)
    for lang, ordner in (("de", repo / "sonne"), ("en", repo / "en" / "sonne")):
        schreibe_text(ordner / "index.html", sonnenseite(lang))
    (repo / ".nojekyll").write_text("", encoding="utf-8")
    sitemap(repo)
    print(f"{ZIEL}: Ort {oid}, {len(dateien)} Dateien, {len(karten)} Karten, "
          f"{len(K['ereignisse']) if K else 0} Ereignisse, Himmelsansicht {sorted(jh) or '-'}, "
          f"Orte mit Seiten {[x['id'] for x in gebaut]}")


if __name__ == "__main__":
    main()
