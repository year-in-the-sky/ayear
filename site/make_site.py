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
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET

HIER = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "tools" / "ereignisse"))
from zeit import zonen_text, setze_zone, ortszeit  # noqa: E402
import collections  # noqa: E402
import math  # noqa: E402
import himmelsjahr  # noqa: E402  (Neujahrsbeitrag /himmelsjahr-2027/)
import meldung  # noqa: E402  (eigene Meldungen unter /news/)
import asteroiden  # noqa: E402  (/asteroiden/, taeglich frische Vorbeifluege)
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
               start_text="Himmelsereignisse für Norddeutschland und Regionen der Erde, gerechnet für Kiel. "
                          "Zeiten in MEZ/MESZ.",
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
               start_text="Sky events for Northern Germany and regions of the Earth, computed for Kiel. "
                          "Times in CET/CEST.",
               zurueck="All years", standort="Site", impressum="Legal notice and licences", code="Source code",
               lizenz="Results (PDF, KML, maps, data) under CC BY 4.0, code under the MIT licence.",
               sprung="Skip to content", hoehepunkte="Highlights {j}", liste="Events by date",
               naechste="Coming up over Kiel"),
}
REPO_CODE = "https://github.com/year-in-the-sky/ayear"
REPO_SEITE = "https://github.com/year-in-the-sky/year-in-the-sky.github.io"
MASTODON = "https://academiccloud.social/@thomasrinder"   # rel="me": Verifikation im Mastodon-Profil
BLUESKY = "https://bsky.app/profile/year-in-the-sky.github.io"
X_KONTO = "https://x.com/yearintheskykie"
INDEXNOW_KEY = "2baab12fbafea303a9f59be36390d8a6"   # oeffentlich, kein Geheimnis (Protokoll IndexNow)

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
    ("JPL Horizons API, Small-Body Database, Approximate Positions of the Planets", "https://ssd.jpl.nasa.gov/",
     "Sonnensystem-Explorer: Flugbahnen der Raumsonden, Monde, Planetenelemente (Standish), Zwergplaneten, Asteroiden, "
     "Kometen und Punktwolken von Hauptgürtel, Trojanern und Kuipergürtel",
     "Solar System explorer: spacecraft trajectories, moons, planetary elements (Standish), dwarf planets, asteroids, "
     "comets and point clouds of the main belt, Trojans and Kuiper belt",
     "NASA/JPL Solar System Dynamics, frei nutzbar", "NASA/JPL Solar System Dynamics, free to use"),
    ("JPL CNEOS Close Approaches", "https://cneos.jpl.nasa.gov/ca/",
     "nahe Vorbeiflüge von Asteroiden (Seite „Asteroiden heute“)", "close approaches of asteroids (page “Asteroids today”)",
     "NASA/JPL CNEOS, frei nutzbar", "NASA/JPL CNEOS, free to use"),
    ("Solar System Scope Textures", "https://www.solarsystemscope.com/textures/",
     "Texturen von Sonne, Planeten, Mond, Saturnringen und Milchstraße im Sonnensystem-Explorer (verkleinert)",
     "textures of the Sun, planets, Moon, Saturn's rings and the Milky Way in the Solar System explorer (downscaled)",
     "CC BY 4.0, Quelle Solar System Scope (INOVE)", "CC BY 4.0, credit Solar System Scope (INOVE)"),
    ("satellite.js", "https://github.com/shashwatak/satellite-js",
     "SGP4-Bahnrechnung der Erdsatelliten im Sonnensystem-Explorer und auf der Seite Weltweit",
     "SGP4 orbits of Earth satellites in the Solar System explorer and on the Worldwide page",
     "MIT-Lizenz", "MIT licence"),
    ("d3-geo", "https://github.com/d3/d3-geo",
     "Globus auf der Seite Weltweit", "globe on the Worldwide page", "ISC-Lizenz", "ISC licence"),
    ("Astronomy Engine", "https://github.com/cosinekitty/astronomy",
     "Finsternisse auf den Stadtseiten, Gegenprobe der Rechnung im Browser",
     "eclipses on the city pages, cross-check of the calculation in the browser", "MIT-Lizenz", "MIT licence"),
    ("three.js", "https://threejs.org/",
     "3D-Darstellung des Sonnensystem-Explorers", "3D rendering of the Solar System explorer",
     "MIT-Lizenz", "MIT licence"),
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
    ("NASA GIBS: Blue Marble, Black Marble", "https://www.earthdata.nasa.gov/engage/open-data-services-software/earthdata-developer-portal/gibs-api",
     "Satellitenbild und Nachtlichter auf dem Globus der Seite Weltweit", "satellite image and night lights on the globe of the Worldwide page",
     "NASA, US-Regierungswerk (gemeinfrei)", "NASA, US government work (public domain)"),
    ("timezone-boundary-builder, OpenStreetMap", "https://github.com/evansiroky/timezone-boundary-builder",
     "Grenzen der Zeitzonen auf dem Globus (vereinfacht, /welt/daten/zeitzonen.json)", "time zone boundaries on the globe (simplified, /welt/daten/zeitzonen.json)",
     "© OpenStreetMap-Mitwirkende, ODbL 1.0", "© OpenStreetMap contributors, ODbL 1.0"),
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
     "Wettervorhersagen für die Beobachtungsnächte (Abruf auf eigenem Rechner; auf der Seite Weltweit auf Knopfdruck "
     "direkt im Browser)",
     "weather forecasts for the observing nights (fetched on our own machine; on the Worldwide page directly in the "
     "browser when you press the button)",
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
    ("EUMETSAT, Meteosat (MTG-I1, FCI) über EUMETView", "https://view.eumetsat.int/",
     "Wolkenbild auf der Seite Wolken (GeoColour-RGB und IR 10,5 µm, letzte 3 h; im Browser direkt von "
     "view.eumetsat.int), Nachtkarte NASA Black Marble, Küstenlinien Natural Earth",
     "cloud image on the Clouds page (GeoColour RGB and IR 10.5 µm, last 3 h; fetched by the browser directly "
     "from view.eumetsat.int), night map NASA Black Marble, coastlines Natural Earth",
     "EUMETSAT Data Policy: Meteosat-Bilder ab 1 h nach Aufnahme frei mit Quellenangabe „enthält modifizierte "
     "EUMETSAT-Meteosat-Daten“; GeoColour zusätzlich mit Nennung der NASA (Black Marble)",
     "EUMETSAT Data Policy: Meteosat images free with credit “contains modified EUMETSAT Meteosat data” from 1 h "
     "after acquisition; GeoColour also crediting NASA (Black Marble)"),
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


# Die vier gemeinsamen Seiten /himmel/, /heute/, /sonne/, /sonnensystem/ gibt es in zehn Sprachen. Deutsch und Englisch stehen
# im Quelltext, die uebrigen in welt/seiten/<L>.json: {seite: {englischer Text: Uebersetzung}}. Fehlt ein Text, bricht der Bau ab.
WEITERE = ("es", "fr", "pt", "ru", "zh", "ja", "hi", "ar")
VIER_SPRACHEN = ("de", "en") + WEITERE
VIER_AKT = ""                             # Seite, die gerade gebaut wird (setzt vier_seite)
_UEB = {}


def ueb(lang):
    if lang not in _UEB:
        _UEB[lang] = json.loads((HIER / "welt" / "seiten" / f"{lang}.json").read_text(encoding="utf-8"))
    return _UEB[lang]


def S_T(lang, de_, en_):
    if lang in ("de", "en"):
        return de_ if lang == "de" else en_
    if isinstance(en_, (list, tuple)):
        return type(en_)(S_T(lang, None, x) for x in en_)
    try:
        return ueb(lang)[VIER_AKT][en_]
    except KeyError:
        raise SystemExit(f"welt/seiten/{lang}.json, {VIER_AKT or '?'}: Uebersetzung fehlt: {en_[:120]!r}") from None


def vier_pfade(seite_):
    return {l: ("" if l == "de" else l + "/") + seite_ + "/" for l in VIER_SPRACHEN}


def vier_welt(lang, tiefe):
    """relativer Pfad zur Weltseite in der Sprache"""
    import make_welt
    return w(tiefe) + make_welt.TEXTE[lang]["pfad"]


def vier_seite(seite_, lang, *a):
    """eine der vier Seiten in einer der zehn Sprachen"""
    global VIER_AKT
    VIER_AKT = seite_
    return {"himmel": himmelseite, "heute": heuteseite, "sonne": sonnenseite, "sonnensystem": sonnensystemseite}[seite_](lang, *a)


def vier_js(lang, schluessel=None):
    """Texte fuer die Skripte einer Seite in einer weiteren Sprache (vor seite.js geladen); schluessel: nur diese Texte"""
    if lang in ("de", "en"):
        return ""
    import make_welt
    d, x = ueb(lang), make_welt.TEXTE[lang]
    t = {k: d[VIER_AKT][k] for k in schluessel if k in d[VIER_AKT]} if schluessel else {}
    if VIER_AKT == "sonnensystem":
        t["@Moon"] = make_welt.himmelspaket(lang)["namen"]["K:MOND"]      # der Erdmond; „Moon“ ist dort die Objektart
        t.update(zip(("@ISS", "@Tiangong", "@Hubble"), {"ru": ("МКС", "Тяньгун", "Хаббл"), "zh": ("国际空间站", "天宫", "哈勃"), "ja": ("ISS", "天宮", "ハッブル"),
                                                        "hi": ("ISS", "तियांगोंग", "हबल"), "ar": ("محطة الفضاء الدولية", "تيانغونغ", "هابل"),
                                                        }.get(lang, ())))
    o = {"lang": lang, "locale": x["locale"], "komma": lang in ("es", "fr", "pt", "ru"), "rtl": lang == "ar",
         "paket": make_welt.paket_v(lang), "start": make_welt.startort(lang), "ort": d["ort"], "t": t}
    return ("<script>window.YISTX=" + json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>\n")


def vier_schluessel(seite_):
    """englische Texte der Skripte (welt/seiten/schluessel.json, erzeugt von welt/schluessel.mjs)"""
    return json.loads((HIER / "welt" / "seiten" / "schluessel.json").read_text(encoding="utf-8"))[seite_]


MENUE_CSS = ("<style>header{position:relative;z-index:15}.w-menue{position:relative;padding:.35rem 0}.w-menue>summary{cursor:pointer;list-style:none;color:var(--kopflink)}"
             '.w-menue>summary::-webkit-details-marker{display:none}.w-menue>summary::after{content:" ▾"}'
             ".w-menue>div{position:absolute;z-index:12;top:100%;inset-inline-end:0;min-width:11rem;max-width:80vw;display:grid;background:var(--kopf);"
             "border:1px solid rgba(255,255,255,.25);border-radius:8px;padding:.3rem .9rem;box-shadow:0 8px 24px rgba(0,0,0,.4)}"
             ".w-menue>div a{min-height:44px;display:flex!important;align-items:center}.w-sprachen{margin-inline-start:auto}"
             "@media(max-width:699px){.w-menue:not(.w-sprachen)>div{inset-inline-start:0;inset-inline-end:auto}}"
             "[dir=rtl] .sprung{left:auto;right:-999px}[dir=rtl] .sprung:focus{left:auto;right:.5rem}</style>\n")


e_ = html.escape
CSS = (HIER / "stil.css").read_text(encoding="utf-8")
# Versionsstempel fuer stil.css (CSS und Hintergrundbild), damit Browser nach Aenderungen neu laden
_svg = HIER / "hintergrund.svg"
CSS = CSS.replace("hintergrund.svg)", "hintergrund.svg?v=" + hashlib.md5(_svg.read_bytes()).hexdigest()[:8] + ")")
CSS_V = hashlib.md5(CSS.encode()).hexdigest()[:8]
ORT_JS = (HIER / "ort.js").read_text(encoding="utf-8")       # ein Ort fuer die ganze Website; /sat/ laedt /ort.js einzeln
SEITE_JS = (HIER / "seite.js").read_text(encoding="utf-8").rstrip("\n") + "\n\n" + ORT_JS
SEITE_JS_V = hashlib.md5(SEITE_JS.encode()).hexdigest()[:8]

# Besucherzaehler GoatCounter (gehostet, ohne Cookies). Leer = aus.
GOATCOUNTER = "year-in-the-sky"
ZAEHLER_JS = (f'<script data-goatcounter="https://{GOATCOUNTER}.goatcounter.com/count" '
              'async src="//gc.zgo.at/count.js"></script>\n') if GOATCOUNTER else ""
ZAEHLER_DE = ("Sie erhebt selbst keine Daten. " if not GOATCOUNTER else
              "Zur Reichweitenmessung zählt GoatCounter (goatcounter.com) die Seitenaufrufe ohne Cookies: "
              "erfasst werden aufgerufene Seite, verweisende Seite, Browser, Betriebssystem, Bildschirmgröße "
              "und Land. Die IP-Adresse wird dabei nicht gespeichert, es entstehen keine Profile. ")
ZAEHLER_EN = ("It collects no data itself. " if not GOATCOUNTER else
              "To measure reach, GoatCounter (goatcounter.com) counts page views without cookies: it records "
              "the page, the referring page, browser, operating system, screen size and country. "
              "Your IP address is not stored and no profiles are built. ")


# Spendenlink (GitHub Sponsors): nur mit --sponsors bzw. AYEAR_SPONSORS=1 (baue_alles.py --sponsors setzt es fuer alle Teile)
SPONSORS_URL = "https://github.com/sponsors/year-in-the-sky"
SPONSORS = os.environ.get("AYEAR_SPONSORS") == "1"


def spendenlink(lang):
    return (f'<a href="{SPONSORS_URL}">{S_T(lang, "Year in the Sky unterstützen", "Support Year in the Sky")}</a>'
            if SPONSORS else "")


def fusszeile(t, lang, tiefe, zusatz=""):
    """Fusszeile aller Seiten: Quellen, Lizenzhinweis, Impressum, Quellcode (auch von make_interaktiv.py genutzt)"""
    if lang in WEITERE:
        import make_welt
        return make_welt.fuss(lang, tiefe)
    pre = "../" * tiefe + ("en/" if lang == "en" else "")
    sp = spendenlink(lang)
    return (f'<footer class="fuss">{e_(t["fuss"])}{zusatz} {e_(t["lizenz"])}<br>'
            f'<a href="{pre}impressum/">{t["impressum"]}</a> · <a href="{REPO_CODE}">{t["code"]}</a>'
            f' · <a rel="me" href="{MASTODON}">Mastodon</a>'
            f' · <a href="{BLUESKY}">Bluesky</a>'
            f' · <a href="{X_KONTO}">X</a>'
            + (f' · {sp}' if sp else "") + '</footer>')


def sat_url(tiefe, lang):
    return "../" * tiefe + "sat/" + ("en/" if lang == "en" else "")


def kopfnav(t, lang, tiefe, aktiv, andere_url, op=None, planeten_jahr=None):
    """Start · Jahre · Himmel · Planeten · Satelliten · Neues · Sonne · Sonnensystem · Sprache. tiefe = Ebenen bis zur Wurzel des Repos; op = URL-Praefix
    des Orts (Standard: aktueller Ort; "" auf den Seiten fuer alle Orte). andere_url: Adresse der anderen Fassung oder {sprache: pfad}."""
    if lang in WEITERE:
        import make_welt
        return make_welt.nav(lang, andere_url, aktiv or "-")
    start = ort_start(tiefe, lang, op)
    himmel = "../" * tiefe + ("en/" if lang == "en" else "") + "himmel/"
    sat = sat_url(tiefe, lang)                   # eigene Project Page year-in-the-sky/sat (nicht im Bau)
    neues = "../" * tiefe + ("en/" if lang == "en" else "") + "news/"
    sonne = "../" * tiefe + ("en/" if lang == "en" else "") + "sonne/"
    sonnensystem = "../" * tiefe + ("en/" if lang == "en" else "") + "sonnensystem/"
    # Planeten: interaktive Sichtbarkeit des laufenden Jahres (seite.js stellt im Browser auf das aktuelle Jahr um)
    jahre = jahre_von(ZIEL.parent) if ZIEL else []
    heute_j = str(dt.date.today().year)
    pj = str(planeten_jahr) if planeten_jahr else heute_j if not jahre or heute_j in jahre else (jahre[0] if heute_j < jahre[0] else jahre[-1])
    planeten = (w(tiefe) + (OP if op is None else op) + f"{pj}/" + ("en/" if lang == "en" else "") + "interaktiv/")
    pz = f' data-planeten="{jahre[0]} {jahre[-1]}"' if jahre and not planeten_jahr else ""
    punkte = [("start", t["start"], start or "./", ""), ("jahre", t["jahre"], f"{start}#jahre", ""),
              ("himmel", t["himmel"], himmel, ""),
              ("welt", S_T(lang, "Weltweit", "Worldwide"), geteilt(tiefe, lang, "welt/" if lang == "de" else "world/"), ""),
              ("planeten", S_T(lang, "Planeten", "Planets"), planeten, pz),
              ("sat", t["sat"], sat, ""), ("neues", t["neues"], neues, ""), ("sonne", t["sonne"], sonne, ""),
              ("sonnensystem", S_T(lang, "Sonnensystem", "Solar system"), sonnensystem, "")]
    a = "".join(f'<a href="{u}"{z}{" aria-current=\"page\"" if k == aktiv else ""}>{n}</a>' for k, n, u, z in punkte)
    if isinstance(andere_url, dict):
        import make_welt
        a += make_welt.sprachmenue(lang, andere_url)
    else:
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
        "lang_de": "Kiel", "lang_en": "Kiel",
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


OG = HIER / "og"                          # Vorschaubilder 1200x630 je Seitentyp (og_bilder.py), Ziel /og/
OG_V = hashlib.md5(b"".join(p.read_bytes() for p in sorted(OG.glob("*.png")))).hexdigest()[:8] if OG.exists() else "0"
OG_ALT = {"de": "Logo von Year in the Sky (Mondphasen über der Förde) mit dem Thema der Seite",
          "en": "Year in the Sky logo (Moon phases over the Kiel Fjord) with the topic of the page"}


def og_typ(pfad_de):
    """Seitentyp fuer das Vorschaubild aus der Adresse"""
    for k, n in (("monde/", "monde"), ("himmel/", "himmel"), ("heute/", "heute"),
                 ("sonnensystem/", "sonnensystem"), ("sonne/", "sonne"), ("news/", "news")):
        if k in "/" + pfad_de:
            return n
    return "jahr" if re.search(r"(^|/)\d{4}/$", pfad_de) else "start"


def kopf_meta(beschr, pfad_de, pfad_en, lang, typ="website", jsonld=None, og=None, pfade=None):
    """Beschreibung, kanonische Adresse, Sprachfassungen (hreflang), OpenGraph/Twitter und JSON-LD"""
    eigen = pfade[lang] if pfade else pfad_de if lang == "de" else pfad_en
    alle = pfade or {"de": pfad_de, "en": pfad_en}
    hl = "".join(f'<link rel="alternate" hreflang="{k}" href="{BASIS}{p}">\n' for k, p in alle.items())
    loc = {"de": "de_DE", "en": "en_GB", "es": "es_ES", "fr": "fr_FR", "pt": "pt_BR", "ru": "ru_RU", "zh": "zh_CN", "ja": "ja_JP", "hi": "hi_IN", "ar": "ar_AR"}
    bild = f'{BASIS}og/{og or og_typ(pfad_de)}_{"de" if lang == "de" else "en"}.png?v={OG_V}' if OG.exists() else f"{BASIS}og.png"
    groesse = ("1200", "630") if OG.exists() else ("512", "512")
    ld = ""
    if jsonld:
        ld = json.dumps(jsonld, ensure_ascii=False).replace("</", "<\\/")
        ld = f'\n<script type="application/ld+json">{ld}</script>'
    return (f'<meta name="description" content="{e_(beschr)}">\n'
            f'<link rel="canonical" href="{BASIS}{eigen}">\n'
            f'{hl}<link rel="alternate" hreflang="x-default" href="{BASIS}{pfad_en if pfade else pfad_de}">\n'
            f'<meta property="og:title" content="{{titel}}">\n'
            f'<meta property="og:description" content="{e_(beschr)}">\n'
            f'<meta property="og:url" content="{BASIS}{eigen}">\n<meta property="og:type" content="{typ}">\n'
            f'<meta property="og:site_name" content="Year in the Sky">\n'
            f'<meta property="og:locale" content="{loc[lang]}">\n'
            + "".join(f'<meta property="og:locale:alternate" content="{loc[k]}">\n' for k in alle if k != lang) +
            f'<meta property="og:image" content="{bild}">\n<meta property="og:image:width" content="{groesse[0]}">\n'
            f'<meta property="og:image:height" content="{groesse[1]}">\n'
            f'<meta property="og:image:alt" content="{"{titel}" if lang in WEITERE else e_(OG_ALT[lang])}">\n'
            f'<meta name="twitter:card" content="summary_large_image">\n'
            f'<meta name="twitter:title" content="{{titel}}">\n'
            f'<meta name="twitter:description" content="{e_(beschr)}">\n'
            f'<meta name="twitter:image" content="{bild}">' + ld)


def seite(kopf_titel, lang, inhalt, t, tiefe, meta="", js="", kopf_zusatz=""):
    """tiefe = Ebenen bis zur Wurzel des Repos (fuer stil.css, seite.js)"""
    if lang in WEITERE:
        import make_welt
        return make_welt.umsprache(seite(kopf_titel, "en", inhalt, T["en"], tiefe, meta, js, kopf_zusatz), lang)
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
{ZAEHLER_JS}{kopf_zusatz}</head>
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


def beob_zeit(e):
    """UTC-Text der Beobachtungszeit; Opposition ohne beste Zeit (Pluto): Mitternacht UTC der Nacht"""
    if e.get("beste_zeit"):
        return e["beste_zeit"]
    if e["typ"] == "pla" and e["art"] == "opposition" and e.get("nacht"):
        return (dt.date.fromisoformat(e["nacht"]) + dt.timedelta(days=1)).isoformat() + "T00:00:00Z"
    return e["utc"]


def himmel_link(e, tiefe, lang):
    q = f'?t={beob_zeit(e)}' + (f'&amp;az={e["azimut"]}' if e.get("azimut") is not None else "")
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
    if e["typ"] == "pla" and e["art"] == "opposition":      # Kalendereintrag: nachts, nicht zum genauen Zeitpunkt
        d["beginn"] = beob_zeit(e)
        d["ende"] = (dt.datetime.fromisoformat(d["beginn"].replace("Z", "+00:00"))
                     + dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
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
        links.append(f'<li><a href="interaktiv/?t={beob_zeit(e)}">{S_T(lang, "Interaktiv", "Interactive")}</a></li>')
    if e["typ"] == "trab" and e.get("objekt") in ("JUPITER", "SATURN") and MONDSEITE:
        m = int(e["ortszeit"][5:7])
        links.append(f'<li><a href="monde/#{e["objekt"].lower()}-m{m:02d}">'
                     f'{S_T(lang, "Lage der Monde", "Positions of the moons")}</a></li>')
    if e["sicht"] == "ja":
        links.append(f'<li><button type="button" data-ics>{S_T(lang, "In den Kalender", "Add to calendar")}</button></li>')
    if e["id"] in SEITEN:
        links.append(f'<li><a href="{SEITEN[e["id"]][0 if de else 1]}/">{S_T(lang, "Eigene Seite", "Own page")}</a></li>')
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


# ---------------------------------------------------------------- Ereignisseiten, Kalender-Abo (Reichweite)
# Eigene Seite mit sprechender Adresse /<J>/<slug>/ (en: /<J>/en/<slug>/), z. B. /2026/geminiden/, /2026/en/geminids/,
# /2027/sonnenfinsternis-2-august/, fuer die 10-15 wichtigsten Ereignisse eines Jahres; Titel so, wie Leute suchen,
# mit schema.org Event als JSON-LD. Zeiten fuer weitere norddeutsche Orte aus daten/orte_nord_<J>.json (orte_nord.py).
SEITEN = {}                               # id -> (slug de, slug en) im gerade gebauten Jahr (main setzt es)
SEITEN_MAX = 15
SEITEN_MARKE = '<meta name="yis-seite" content="ereignis">'   # erkennt alte Ereignisseiten beim Neubau
MET_GROSS = ("QUA", "PER", "GEM")
PLANET = {"MERKUR", "MERCURY", "VENUS", "MARS", "JUPITER", "SATURN"}
SLUG_MON = {"de": ["januar", "februar", "maerz", "april", "mai", "juni", "juli", "august", "september", "oktober",
                   "november", "dezember"],
            "en": ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
                   "november", "december"]}
SLUG_FREI = {"en", "dateien", "daten", "karten", "interaktiv", "monde", "ereignis"}
GRIECH = dict(zip("αβγδεζηθικλμνξοπρστυφχψω", "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu "
                  "xi omicron pi rho sigma tau upsilon phi chi psi omega".split()))
# weitere Orte fuer Zeiten und Himmelsansicht (Koordinaten der Stadtmitte, GeoNames)
NORD = [{"id": "hamburg", "name": "Hamburg", "lat": 53.5511, "lon": 9.9937},
        {"id": "bremen", "name": "Bremen", "lat": 53.0758, "lon": 8.8072},
        {"id": "rostock", "name": "Rostock", "lat": 54.0887, "lon": 12.1405}]
# Radiant der grossen Stroeme (Sternbild)
RADIANT = {"QUA": ("im Bärenhüter (Bootes)", "in Boötes"), "PER": ("im Perseus", "in Perseus"),
           "GEM": ("in den Zwillingen", "in Gemini"), "SDA": ("im Wassermann", "in Aquarius"),
           "AND": ("in der Andromeda", "in Andromeda"), "LYR": ("in der Leier", "in Lyra"),
           "ORI": ("im Orion", "in Orion"), "LEO": ("im Löwen", "in Leo"), "ETA": ("im Wassermann", "in Aquarius"),
           "DRA": ("im Drachen", "in Draco"), "URS": ("im Kleinen Bären", "in Ursa Minor")}
LAENDER = {"ES": ("Spanien", "Spain"), "PT": ("Portugal", "Portugal"), "MA": ("Marokko", "Morocco"),
        "DZ": ("Algerien", "Algeria"), "TN": ("Tunesien", "Tunisia"), "LY": ("Libyen", "Libya"),
        "EG": ("Ägypten", "Egypt"), "SA": ("Saudi-Arabien", "Saudi Arabia"), "YE": ("Jemen", "Yemen"),
        "SO": ("Somalia", "Somalia"), "GL": ("Grönland", "Greenland"), "IS": ("Island", "Iceland"),
        "IT": ("Italien", "Italy"), "FR": ("Frankreich", "France"), "GB": ("Großbritannien", "United Kingdom"),
        "IE": ("Irland", "Ireland"), "NO": ("Norwegen", "Norway"), "SE": ("Schweden", "Sweden"),
        "FI": ("Finnland", "Finland"), "DK": ("Dänemark", "Denmark"), "DE": ("Deutschland", "Germany"),
        "PL": ("Polen", "Poland"), "RU": ("Russland", "Russia"), "TR": ("Türkei", "Turkey"), "GR": ("Griechenland", "Greece"),
        "US": ("USA", "USA"), "CA": ("Kanada", "Canada"), "MX": ("Mexiko", "Mexico"), "BR": ("Brasilien", "Brazil"),
        "AR": ("Argentinien", "Argentina"), "CL": ("Chile", "Chile"), "AU": ("Australien", "Australia"),
        "NZ": ("Neuseeland", "New Zealand"), "CN": ("China", "China"), "IN": ("Indien", "India"), "JP": ("Japan", "Japan"),
        "IR": ("Iran", "Iran"), "IQ": ("Irak", "Iraq"), "SD": ("Sudan", "Sudan"), "ET": ("Äthiopien", "Ethiopia"),
        "KE": ("Kenia", "Kenya"), "ZA": ("Südafrika", "South Africa"), "ID": ("Indonesien", "Indonesia"),
        "PH": ("Philippinen", "Philippines"), "KZ": ("Kasachstan", "Kazakhstan"), "MN": ("Mongolei", "Mongolia"),
        "AF": ("Afghanistan", "Afghanistan"), "AO": ("Angola", "Angola"), "BB": ("Barbados", "Barbados"),
        "BJ": ("Benin", "Benin"), "BY": ("Belarus", "Belarus"), "CC": ("Kokosinseln", "Cocos Islands"),
        "CD": ("DR Kongo", "DR Congo"), "CI": ("Elfenbeinküste", "Ivory Coast"), "CM": ("Kamerun", "Cameroon"),
        "CO": ("Kolumbien", "Colombia"), "CU": ("Kuba", "Cuba"), "CX": ("Weihnachtsinsel", "Christmas Island"),
        "DO": ("Dominikanische Republik", "Dominican Republic"), "EC": ("Ecuador", "Ecuador"), "EE": ("Estland", "Estonia"),
        "GH": ("Ghana", "Ghana"), "HT": ("Haiti", "Haiti"), "KP": ("Nordkorea", "North Korea"), "KW": ("Kuwait", "Kuwait"),
        "LC": ("St. Lucia", "Saint Lucia"), "LK": ("Sri Lanka", "Sri Lanka"), "LR": ("Liberia", "Liberia"),
        "LS": ("Lesotho", "Lesotho"), "LT": ("Litauen", "Lithuania"), "LV": ("Lettland", "Latvia"), "MT": ("Malta", "Malta"),
        "MW": ("Malawi", "Malawi"), "MY": ("Malaysia", "Malaysia"), "NA": ("Namibia", "Namibia"), "NE": ("Niger", "Niger"),
        "NG": ("Nigeria", "Nigeria"), "PE": ("Peru", "Peru"), "PK": ("Pakistan", "Pakistan"), "PY": ("Paraguay", "Paraguay"),
        "SS": ("Südsudan", "South Sudan"), "TD": ("Tschad", "Chad"), "TG": ("Togo", "Togo"), "TH": ("Thailand", "Thailand"),
        "TZ": ("Tansania", "Tanzania"), "UA": ("Ukraine", "Ukraine"), "UY": ("Uruguay", "Uruguay"),
        "VC": ("St. Vincent", "Saint Vincent"), "VE": ("Venezuela", "Venezuela"), "ZM": ("Sambia", "Zambia")}


def seiten_auswahl(K):
    """die 10-15 wichtigsten Ereignisse eines Katalogs fuer eigene Seiten: immer Hoehepunkte, Finsternisse und die
    grossen Meteorstroeme (Quadrantiden, Perseiden, Geminiden); dazu nach Rang weitere Meteorstroeme und Ausbrueche,
    Planeten (Oppositionen, beste Sichtbarkeit) und helle Kometen ab 0,5, Sternbedeckungen durch den Mond ab 0,6 und
    Begegnungen zweier Planeten ab 0,45, bis hoechstens SEITEN_MAX"""
    hp = set(K.get("hoehepunkte", []))

    def muss(e):
        return (e["id"] in hp or e["typ"] == "fin"
                or (e["typ"] == "met" and e.get("objekt") in MET_GROSS and "ausbruch" not in e["id"]))

    def kann(e):
        r, t = e["rang"], e["typ"]
        return ((t in ("met", "pla", "kom") and r >= 0.5) or (t == "bed" and r >= 0.6)
                or (t == "beg" and e.get("koerper") in PLANET and e.get("objekt") in PLANET and r >= 0.45))
    a = [e for e in K["ereignisse"] if muss(e)]
    rest = sorted((e for e in K["ereignisse"] if not muss(e) and kann(e)), key=lambda e: (-e["rang"], e["utc"]))
    return sorted(a + rest[:max(0, SEITEN_MAX - len(a))], key=lambda e: e["utc"])


def slug_text(s):
    s = "".join(GRIECH.get(c, c) for c in s.lower())
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def titel_name(e, lang):
    """'Geminiden', 'Totale Sonnenfinsternis', 'Mond bedeckt Regulus α Leo' (Titel ohne Zusatz)"""
    return re.split(r": | \(|, | sichtbar | visible ", e["titel_" + lang])[0].strip()


def seiten_slug(e, lang):
    d = dt.date.fromisoformat((e.get("nacht") or e["ortszeit"])[:10])
    tag = f"{d.day}-{SLUG_MON[lang][d.month - 1]}"
    name = titel_name(e, lang)
    if e["typ"] == "met":
        return slug_text(e.get("name_" + lang) or name) + (S_T(lang, "-ausbruch", "-outburst") if "ausbruch" in e["id"] else "")
    if e["typ"] == "fin":
        return S_T(lang, "sonnenfinsternis-", "solar-eclipse-") + tag if e["art"].startswith("sofi") else \
            S_T(lang, "mondfinsternis-", "lunar-eclipse-") + tag
    if e["typ"] == "pla":
        return slug_text(kern_name(e, lang, "") if e["art"] in ("beste_a", "beste_m") else name)
    name = re.sub(r"(\w{3,}) [α-ω]\S* [A-Z][a-z]{2}\b", r"\1", name)      # 'Regulus α Leo' -> 'Regulus'
    return slug_text(name) + "-" + tag


SLUG_DOPPELT = set()     # (Jahr, Ereignis-id), deren Seitenname im selben Jahr doppelt vorkommt


def seiten_slugs(K):
    """{id: (slug de, slug en)} der ausgewaehlten Ereignisse; doppelte bekommen -2, -3"""
    aus, belegt, basis = {}, {"de": set(SLUG_FREI), "en": set(SLUG_FREI)}, {}
    for e in seiten_auswahl(K):
        p = []
        for lang in ("de", "en"):
            s = b = seiten_slug(e, lang)
            n = 2
            while s in belegt[lang]:
                s, n = f"{b}-{n}", n + 1
            belegt[lang].add(s)
            p.append(s)
        aus[e["id"]] = tuple(p)
        basis.setdefault(seiten_slug(e, "de"), []).append(e["id"])
    for ids in basis.values():          # gleicher Name zweimal im Jahr (z. B. zwei Morgensichtbarkeiten der Venus):
        if len(ids) > 1:                # Monat in den Seitentitel, damit die Titel eindeutig sind
            SLUG_DOPPELT.update((str(K.get("jahr")), i) for i in ids)
    return aus


def seiten_pfad(j, slugs, lang, op=None):
    """Pfad ab der Wurzel des Repos: '2026/geminiden/' bzw. '2026/en/geminids/'"""
    return f"{OP if op is None else op}{j}/" + ("en/" if lang == "en" else "") + slugs[0 if lang == "de" else 1] + "/"


def datum_lang(d, lang):
    return f"{d.day}. {MON['de'][d.month - 1]}" if lang == "de" else f"{d.day} {MON['en'][d.month - 1]}"


def nacht_lang(e, lang):
    """'13./14. Dezember', '31. Juli/1. August' (Nacht eines Meteorstroms)"""
    d0 = dt.date.fromisoformat(e["nacht"])
    d1 = d0 + dt.timedelta(days=1)
    if d0.month != d1.month:
        return f"{datum_lang(d0, lang)}/{datum_lang(d1, lang)}"
    return f"{d0.day}./{datum_lang(d1, lang)}" if lang == "de" else f"{d0.day}/{datum_lang(d1, lang)}"


def kern_name(e, lang, j):
    """'Geminiden 2026', 'Partielle Mondfinsternis am 28. August 2026', 'Venus am Abendhimmel 2026' (ohne Ort)"""
    name = titel_name(e, lang)
    t = dt.date.fromisoformat((e["ortszeit"] if e["typ"] == "pla" else e.get("nacht") or e["ortszeit"])[:10])
    am =S_T(lang, f"am {datum_lang(t, lang)} {j}", f"on {datum_lang(t, lang)} {j}").strip()
    if e["typ"] == "met" and "ausbruch" in e["id"]:
        return S_T(lang, f"Möglicher Ausbruch der {name} {j}", f"Possible {name} outburst {j}").replace("  ", " ").strip()
    if e["typ"] == "pla":
        p = name.split()[0]
        if e["art"] == "beste_a":
            return f"{p} " + S_T(lang, "am Abendhimmel", "in the evening sky") + f" {j}".rstrip()
        if e["art"] == "beste_m":
            return f"{p} " + S_T(lang, "am Morgenhimmel", "in the morning sky") + f" {j}".rstrip()
        return f"{name} {am}"
    if e["typ"] in ("fin", "beg", "bed", "klp", "trab", "mond"):
        return f"{name} {am}"
    return f"{name} {j}".strip()


def zone_staedte(e, karten):
    """Sonnenfinsternis: Grossstaedte (weltorte.json) in der Zone der Totalitaet bzw. Ringfoermigkeit und die laengste
    Dauer auf der Zentrallinie, alles aus der eigenen Karte (GeoJSON). -> (staedte, (dauer_text, punkt)) oder None"""
    if e["typ"] != "fin" or not e["art"].startswith("sofi") or not e.get("karte"):
        return None
    geo = next((k[4].args[0] for k in karten if k[2].startswith(e["karte"]) and hasattr(k[4], "args")), None)
    if not geo:
        return None
    zone, mitte = [], []
    for o in geo["ordner"]:
        for f in o["geojson"]["features"]:
            g = f["geometry"]
            if g["type"] == "Polygon" and f["properties"].get("stil") == "zone":
                zone.append(g["coordinates"][0])
            elif g["type"] == "Point" and f["properties"].get("stil") == "punkt":
                mitte.append(f["properties"])

    def drin(lon, lat, ring):
        c = False
        for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
            if (y0 > lat) != (y1 > lat) and lon < x0 + (lat - y0) * (x1 - x0) / (y1 - y0):
                c = not c
        return c
    rein = lambda lat, lon: any(drin(lon + k, lat, r) for r in zone for k in (0, 360, -360))
    staedte = [o for o in WELTORTE if rein(o["lat"], o["lon"])]
    # Laender: Punkte aus zonenpunkte.json (GeoNames) in der Zone, Land ueber die Zeitzone (zone.tab), West nach Ost
    land = {}
    if ZONENPUNKTE:
        zn, pp = ZONENPUNKTE["zonen"], ZONENPUNKTE["p"]
        for i in range(0, len(pp), 3):
            c = ZONE_LAND.get(zn[pp[i + 2]])
            if c and rein(pp[i] / 10, pp[i + 1] / 10):
                land.setdefault(c, []).append((pp[i] / 10, pp[i + 1] / 10, zn[pp[i + 2]].startswith("Europe/")))
    for o in staedte:
        land.setdefault(o.get("land"), [(o["lat"], o["lon"], False)])
    # Reihenfolge West nach Ost (Text); fuer den Titel europaeische Laender zuerst, dann nach Zahl der Orte in der Zone
    wichtig = [c for c, ps in sorted(land.items(), key=lambda x: (not any(p[2] for p in x[1]), -len(x[1]))) if c]
    land = [c for c, _ in sorted(land.items(), key=lambda x: min(p[1] for p in x[1])) if c]
    lang_ = None
    for p in mitte:
        m = re.search(r"Dauer (\d+) min (\d+) s", p.get("beschreibung", ""))
        if m and (lang_ is None or int(m[1]) * 60 + int(m[2]) > lang_[0]):
            lang_ = (int(m[1]) * 60 + int(m[2]), p)
    return staedte, lang_, land, wichtig


WELTORTE = []                             # main laedt data/himmel/weltorte.json (Grossstaedte mit Land)
ZONENPUNKTE = {}                          # main laedt data/himmel/zonenpunkte.json
ZONE_LAND = {}                            # Zeitzone -> Laenderkennung aus zone.tab (Paket tzdata), sonst leer
try:
    import tzdata as _tzd
    for _z in (pathlib.Path(_tzd.__file__).parent / "zoneinfo" / "zone.tab").read_text(encoding="utf-8").splitlines():
        if _z and not _z.startswith("#"):
            _f = _z.split("\t")
            ZONE_LAND[_f[2]] = _f[0]
except (ImportError, OSError):
    pass


def land_namen(codes, lang):
    return [LAENDER[c][0 if lang == "de" else 1] for c in codes if c in LAENDER]


def laender_text(codes, lang, n=99):
    ls = land_namen(codes, lang)[:n]
    if len(ls) > 1:
        return ", ".join(ls[:-1]) + S_T(lang, " und ", " and ") + ls[-1]
    return ls[0] if ls else ""


def seiten_titel(e, lang, j, zone=None):
    k = kern_name(e, lang, j)
    if (str(j), e["id"]) in SLUG_DOPPELT:
        k += f' ({MON[lang][dt.date.fromisoformat(e["ortszeit"][:10]).month - 1]})'
    nord = S_T(lang, "Kiel und Norddeutschland", "Kiel and northern Germany")
    if e["typ"] == "fin" and e["art"].startswith("sofi") and e["sicht"] == "ja":
        tag = datum_lang(dt.date.fromisoformat(e["ortszeit"][:10]), lang)
        return S_T(lang, f"Sonnenfinsternis am {tag} {j} in Norddeutschland: Uhrzeiten und Bedeckung",
                   f"Solar eclipse on {tag} {j} from northern Germany: times and coverage")
    if e["typ"] == "fin" and e["art"].startswith("sofi") and zone and zone[2]:
        # Laender der Zone in Klammern (ohne Praeposition, die bei manchen Laendern einen Artikel braucht)
        ln = land_namen(zone[3], lang)
        teil = S_T(lang, "in Kiel partiell", "partial from Kiel") if e["sicht"] == "ja" else \
            S_T(lang, "in Norddeutschland nicht sichtbar", "not visible from northern Germany")
        if ln:
            return f"{k} ({', '.join(ln[:3])}{' …' if len(ln) > 3 else ''}): {teil}"
    if e["sicht"] == "nein":
        return S_T(lang, f"{k}: in Norddeutschland nicht sichtbar", f"{k}: not visible from northern Germany")
    if e["typ"] == "met" and e.get("nacht"):
        return S_T(lang, f"{k} in der Nacht {nacht_lang(e, lang)}: Zeiten für {nord}",
                   f"{k} on the night of {nacht_lang(e, lang)}: times for {nord}")
    return S_T(lang, f"{k}: Zeiten für {nord}", f"{k}: times for {nord}")


def feed_url(lang, art=""):
    return f"{BASIS}kalender/{ORT['id']}{'_hoehepunkte' if art else ''}_{lang}.ics"


def abo_kasten(lang, jahre, hid="h-abo"):
    """Kalender-Abo (webcal) fuer den Ort: Hoehepunkte und alle beobachtbaren Ereignisse, laufend ueber alle Jahre"""
    if not jahre:
        return ""
    sp = f"{jahre[0]}–{jahre[-1]}"
    name = kurz(ORT, lang)
    hp, alle = feed_url(lang, "hp"), feed_url(lang)
    web = lambda u: "webcal://" + u.split("://", 1)[1]
    goo = lambda u: "https://calendar.google.com/calendar/render?cid=" + urllib.parse.quote(web(u), safe="")
    return (f'<section class="abo flaeche" aria-labelledby="{hid}" style="margin:1.2rem 0">'
            f'<h2 id="{hid}" style="margin-top:0">{S_T(lang, "Kalender abonnieren", "Subscribe to the calendar")}</h2>'
            f'<p>' + S_T(lang, f"Die Ereignisse {sp} für {name} direkt im eigenen Kalender (Handy, Outlook, Google, Apple); "
                               "das Abo aktualisiert sich selbst, Zeiten stehen in UTC und erscheinen in Ortszeit.",
                         f"The events {sp} for {name} right in your own calendar (phone, Outlook, Google, Apple); "
                         "the subscription updates itself, times are stored in UTC and shown in local time.") + '</p>'
            f'<ul style="margin:.4rem 0">'
            f'<li><a href="{web(hp)}">{S_T(lang, "Höhepunkte abonnieren", "Subscribe to the highlights")}</a> '
            f'<small class="leise">{S_T(lang, "Finsternisse, Meteorströme, Planeten, Kometen", "eclipses, meteor showers, planets, comets")}'
            f' · <a href="{goo(hp)}">Google</a></small></li>'
            f'<li><a href="{web(alle)}">{S_T(lang, "Alle beobachtbaren Ereignisse abonnieren", "Subscribe to all observable events")}</a> '
            f'<small class="leise">{S_T(lang, "auch Bedeckungen und Begegnungen", "incl. occultations and conjunctions")}'
            f' · <a href="{goo(alle)}">Google</a></small></li></ul>'
            f'<p class="leise" style="margin:0;font-size:.88rem">' + S_T(lang, "Adressen zum Einfügen in andere Kalender",
                                                                          "Addresses to paste into other calendars") + ':</p>'
            f'<p class="leise" style="margin:.2rem 0 0;font-size:.88rem">{S_T(lang, "Höhepunkte", "Highlights")}: '
            f'<code style="overflow-wrap:anywhere">{e_(hp)}</code><br>{S_T(lang, "Alle", "All")}: '
            f'<code style="overflow-wrap:anywhere">{e_(alle)}</code></p></section>')


def ereignis_start_ende(e):
    """Beginn und Ende (UTC-Text) fuer JSON-LD: wie die Kalenderdatei (beste Zeit, sichtbarer Teil, Dauer)"""
    b = e.get("sicht_von") or e.get("beste_zeit") or e.get("beginn") or e["utc"]
    en = e.get("sicht_bis") if e.get("sicht_von") else (e.get("ende") if e.get("beginn") else None)
    return b, en


def iso_ort(s):
    return ortszeit(dt.datetime.fromisoformat(s.replace("Z", "+00:00"))).isoformat(timespec="minutes")


def zahl(x, n, lang):
    s = f"{x:.{n}f}"
    return s.replace(".", ",") if lang == "de" else s


def anteil(x, lang):
    """0.296 -> '30 %', sehr kleine Werte 'weniger als 1 %'"""
    return f"{round(x * 100)} %" if x >= 0.01 else S_T(lang, "weniger als 1 %", "less than 1 %")


def uz_rund(s, lang):
    """wie uz, aber auf die Minute gerundet: nur fuer die Ortswerte der Sonnenfinsternisse (ORTE_NORD), deren Kieler
    Werte finsternisse_angleichen.py gerundet in den Katalog schreibt. Alle anderen Texte schneiden ab (texte.py, ICS)."""
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00")) + dt.timedelta(seconds=30)
    return uz(t.isoformat(), lang)


def uz(s, lang, mit_tag=False):
    """UTC-Text -> Ortszeit '20:06' (mit_tag: '12. Aug., 20:06' / '12 Aug, 20:06')"""
    t = ortszeit(dt.datetime.fromisoformat(s.replace("Z", "+00:00")))
    return (f"{tag_text(t, lang)}, " if mit_tag else "") + f"{t:%H:%M}"


def gegen(s, lang):
    """beste Zeit gerundet auf die volle Stunde: 'gegen 2 Uhr' / 'around 02:00'"""
    t = ortszeit(dt.datetime.fromisoformat(s.replace("Z", "+00:00")))
    hh = (t + dt.timedelta(minutes=30)).hour
    return S_T(lang, f"gegen {hh} Uhr", f"around {hh:02d}:00")


ORTE_NORD = {}                            # id -> {ort: Werte} aus daten/orte_nord_<J>.json (main laedt es)


def nord_tabelle(e, lang):
    """Zeiten fuer Kiel (Katalog) und die Orte aus NORD (orte_nord.py), je nach Art des Ereignisses; '' ohne Daten"""
    d = ORTE_NORD.get(e["id"])
    if not d or e["typ"] not in ("fin", "bed"):
        return ""
    sofi = e["typ"] == "fin" and e["art"].startswith("sofi")
    mofi = e["typ"] == "fin" and not sofi
    if sofi:
        kopf = [S_T(lang, "Beginn", "Begins"), "Maximum", S_T(lang, "Ende", "Ends"), S_T(lang, "Fläche bedeckt", "Area covered"),
                S_T(lang, "Durchmesser bedeckt", "Diameter covered"),
                S_T(lang, "Sonnenhöhe", "Sun altitude")]
    elif mofi:
        kopf = [S_T(lang, "zu sehen ab", "visible from"), S_T(lang, "bis", "until"),
                S_T(lang, "Mondhöhe zu Beginn", "Moon altitude at start")]
    else:
        kopf = [S_T(lang, "verschwindet", "disappears"), S_T(lang, "erscheint wieder", "reappears"),
                S_T(lang, "Mondhöhe", "Moon altitude")]

    def zeile(name, w):
        if w.get("keine"):
            return [name, S_T(lang, "keine Bedeckung (der Stern zieht knapp am Mond vorbei)",
                              "no occultation (the star passes just beside the Moon)") if e["typ"] == "bed" else
                    S_T(lang, "nicht zu sehen", "not visible")]
        if sofi:
            return [name, uz_rund(w["beginn"], lang), uz_rund(w["utc"], lang), uz_rund(w["ende"], lang),
                    f'{round(w["bedeckung"] * 100)} %' if w.get("bedeckung") is not None else "–",
                    f'{round(w["groesse"] * 100)} %', f'{round(w["hoehe"])}°']
        if mofi:
            return [name, uz(w["sicht_von"], lang), uz(w["sicht_bis"], lang), f'{round(w["hoehe"])}°']
        return [name, uz(w["beginn"], lang), uz(w["ende"], lang), f'{round(w["hoehe"])}°']
    zeilen = ([zeile(ORT["name_" + lang], d.get(ORT["id"], e))]       # Kiel aus derselben Rechnung wie die Orte
              + [zeile(o["name"], d[o["id"]]) for o in NORD if o["id"] in d])
    th = "".join(f"<th>{e_(k)}</th>" for k in [S_T(lang, "Ort", "Place")] + kopf)
    tr = "".join("<tr>" + (f'<td>{e_(z[0])}</td><td colspan="{len(kopf)}">{e_(z[1])}</td>' if len(z) == 2 else
                           "".join(f"<td>{e_(x)}</td>" for x in z)) + "</tr>" for z in zeilen)
    return (f'<table class="nord"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>'
            + f'<p class="leise">{S_T(lang, "Bedeckt: Anteil der Sonnenfläche und des Sonnendurchmessers im Maximum. ", "Covered: fraction of the Sun’s area and diameter at maximum. ") if sofi else ""}'
            + S_T(lang, f"Zeiten {zonen_text(ORT['tz'], lang)}, gerechnet für die Stadtmitte mit NAIF SPICE und JPL DE442. "
                        + ("Gezählt wird, solange die Sonne mindestens 3° hoch steht. " if sofi else
                           "Gezählt wird, solange der Mond mindestens 5° hoch und die Sonne mindestens 3° unter dem "
                           "Horizont steht. " if mofi else "")
                        + ("Die Übersicht als PDF rechnet im Minutenraster und kann 1–3 Minuten abweichen." if sofi else "Der Jahreskalender rechnet in einem Raster von 1–2 Minuten; seine Kieler "
                                           "Zeiten können deshalb um 1–3 Minuten abweichen."),
                  f"Times {zonen_text(ORT['tz'], lang)}, computed for the city centre with NAIF SPICE and JPL DE442. "
                  + ("Counted while the Sun is at least 3° high. " if sofi else
                     "Counted while the Moon is at least 5° high and the Sun at least 3° below the horizon. " if mofi
                     else "")
                  + ("The PDF overview uses a one-minute grid and may differ by 1–3 minutes." if sofi else "The year calendar uses a 1–2 minute grid, so its Kiel times may differ by "
                                     "1–3 minutes.")) + '</p>')


def nord_link(e, tiefe, lang, o):
    return (himmel_link(e, tiefe, lang) + f'&amp;lat={o["lat"]}&amp;lon={o["lon"]}&amp;name={o["name"]}'
            f'&amp;tz={ORT["tz"]}')


def einleitung(e, lang, j, zone):
    """Kurztext aus den eigenen Zahlen: was, wann, wohin schauen"""
    name, de = titel_name(e, lang), lang == "de"
    r, h, text = e.get("richtung_" + lang), e.get("hoehe"), e.get("text_" + lang) or ""
    tl = dt.datetime.fromisoformat(e["ortszeit"])
    tag = datum_lang(tl, lang)
    s = []
    if e["typ"] == "met":
        n = e.get("name_" + lang) or name
        rad = RADIANT.get(e.get("objekt"), ("", ""))[0 if de else 1]
        if "ausbruch" in e["id"]:
            s.append(text)
        else:
            s.append(S_T(lang, f"Die {n} erreichen {j} ihr Maximum am {tag} um {tl:%H:%M} Uhr.",
                         f"The {n} peak in {j} on {tag} at {tl:%H:%M}."))
            if e.get("beste_zeit") and e.get("nacht") and h is not None:
                s.append(S_T(lang, f"Am günstigsten ist in Norddeutschland die Nacht {nacht_lang(e, lang)}, "
                                   f"{gegen(e['beste_zeit'], lang)}: Dann steht der Radiant{(' ' + rad) if rad else ''} "
                                   f"{round(h)}° hoch im {r}.",
                             f"The best time in northern Germany is the night of {nacht_lang(e, lang)}, "
                             f"{gegen(e['beste_zeit'], lang)}, when the radiant{(' ' + rad) if rad else ''} stands "
                             f"{round(h)}° high in the {r}."))
            if e.get("zhr") and e.get("rate_ort") is not None:
                s.append(S_T(lang, f"Die Zenitstundenrate liegt bei {round(e['zhr'])}; unter dunklem Himmel sind dann "
                                   f"höchstens etwa {e['rate_ort']} Meteore je Stunde zu erwarten, mit Stadtlicht deutlich "
                                   "weniger.",
                             f"The zenithal hourly rate is {round(e['zhr'])}; under a dark sky expect at most about "
                             f"{e['rate_ort']} meteors per hour, far fewer with city lights."))
            if e.get("mond") is not None:
                s.append(S_T(lang, f"Der Mond ist zu {round(e['mond'] * 100)} % beleuchtet.",
                             f"The Moon is {round(e['mond'] * 100)} % illuminated."))
        s.append(S_T(lang, "Meteore erscheinen überall am Himmel; ein Fernglas hilft nicht. Am besten liegt man bequem und "
                           "schaut etwa 40° hoch in eine dunkle Himmelsgegend.",
                     "Meteors appear all over the sky; binoculars do not help. Lie back comfortably and look about 40° "
                     "up into a dark part of the sky."))
    elif e["typ"] == "fin" and e["art"].startswith("sofi"):
        z = S_T(lang, "Totalität", "totality") if "total" in e["art"] else S_T(lang, "Ringförmigkeit", "annularity")
        lt = ", ".join(land_namen(zone[2], lang)) if zone else ""
        if e["sicht"] != "nein":                 # zuerst, was man hier sieht
            s.append(S_T(lang, f"Am {tag} {j} ist in Norddeutschland eine partielle Sonnenfinsternis zu sehen.",
                         f"On {tag} {j} a partial solar eclipse is visible from northern Germany.")
                     if "partiell" in e["art"] or zone else f"{name}.")
            s.append(text)
        st = [o["name_" + lang] for o in zone[0]][:6] if zone else []
        if lt:
            s.append(S_T(lang, f"Am {tag} {j} führt die Zone der {z} von West nach Ost durch diese Länder: {lt}.",
                         f"On {tag} {j} the path of {z} crosses these countries from west to east: {lt}.")
                     + (S_T(lang, f" Größere Städte darin sind unter anderem {', '.join(st)}.",
                            f" Larger cities in it include {', '.join(st)}.") if st else ""))
        elif e["sicht"] == "nein":
            s.append(S_T(lang, f"{name} am {tag} {j}.", f"{name} on {tag} {j}."))
        if zone and zone[1]:
            sek, p = zone[1]
            m = re.search(r"([\d,.]+)° ([NS]), ([\d,.]+)° ([OWE])", p["beschreibung"])
            wo = (f" ({m[1]}° {m[2]}, {m[3]}° {m[4]})" if de else
                  f" ({m[1].replace(',', '.')}° {m[2]}, {m[3].replace(',', '.')}° {m[4].replace('O', 'E')})") if m else ""
            s.append(S_T(lang, f"Am längsten dauert die {z} auf der Zentrallinie mit {sek // 60} min {sek % 60} s{wo}.",
                         f"The longest {z} on the central line lasts {sek // 60} min {sek % 60} s{wo}."))
        if e["sicht"] == "nein":
            s.append(S_T(lang, "In Kiel und Norddeutschland ist von dieser Finsternis nichts zu sehen.",
                         "Nothing of this eclipse can be seen from Kiel or northern Germany."))
    elif e["typ"] == "fin":
        s.append(S_T(lang, f"{name} am {tag} {j}.", f"{name} on {tag} {j}.") + " " + text)
        s.append(S_T(lang, "Die Phasen einer Mondfinsternis beginnen überall auf der Erde im selben Augenblick; ob man sie "
                           "sieht, hängt nur davon ab, ob der Mond über dem Horizont steht.",
                     "The phases of a lunar eclipse begin at the same instant everywhere on Earth; whether you see them "
                     "depends only on the Moon being above the horizon."))
    elif e["typ"] == "pla" and e["art"] == "opposition":
        p = name.split()[0]
        s.append(S_T(lang, f"Am {tag} {j} um {tl:%H:%M} Uhr steht {p} in Opposition: der Sonne gegenüber, die ganze Nacht über dem "
                           f"Horizont und so hell wie sonst in diesem Jahr nicht"
                           + (f" ({zahl(e['mag'], 1, lang)} mag)" if e.get("mag") is not None else "") + ".",
                     f"On {tag} {j} at {tl:%H:%M} {p} is at opposition: opposite the Sun, above the horizon all night and brighter "
                     f"than at any other time this year" + (f" ({zahl(e['mag'], 1, lang)} mag)" if e.get("mag") is not None else "") + "."))
        if e.get("beste_zeit") and h is not None:
            s.append(S_T(lang, f"In Kiel steht {p} {gegen(e['beste_zeit'], lang)} am höchsten, {round(h)}° hoch im {r}.",
                         f"From Kiel {p} is highest {gegen(e['beste_zeit'], lang)}, {round(h)}° up in the {r}."))
        s.append(S_T(lang, "Auch einige Wochen vor und nach dem Datum ist er gut zu sehen.",
                     "It is well placed for some weeks before and after the date."))
    else:
        s.append(text)
        if h is not None and r and e["sicht"] == "ja":
            mond = e["typ"] == "bed" or e.get("koerper") == "MOND"
            wer = S_T(lang, "der Mond", "the Moon") if mond else name.split()[0]
            s.append(S_T(lang, f"In Kiel steht {wer} um {tl:%H:%M} Uhr {round(h)}° hoch im {r}.",
                         f"From Kiel {wer} is {round(h)}° high in the {r} at {tl:%H:%M}."))
        if e.get("sonne") is not None and e["sonne"] > -12:
            s.append(S_T(lang, f"Die Sonne steht dann {zahl(-e['sonne'], 1, lang)}° unter dem Horizont, es ist also noch "
                               "Dämmerung.",
                         f"The Sun is then {zahl(-e['sonne'], 1, lang)}° below the horizon, so it is still twilight."))
    return " ".join(x for x in s if x)


def fakten_liste(e, lang, j):
    """(Bezeichnung, Wert) fuer den Kasten oben, nur aus vorhandenen Feldern"""
    tz = zonen_text(ORT["tz"], lang)
    tl = dt.datetime.fromisoformat(e["ortszeit"])
    f = []
    rh = lambda: (f'{e["richtung_" + lang]} ({e["azimut"]}°), {round(e["hoehe"])}° ' + S_T(lang, "hoch", "high")) \
        if e.get("azimut") is not None and e.get("hoehe") is not None and e.get("richtung_" + lang) else None
    if e["typ"] == "met":
        f.append(("Maximum", f"{WT[lang][tl.weekday()]} {tag_text(tl, lang)} {j}, {tl:%H:%M} ({tz})"))
        if e.get("nacht") and e.get("beste_zeit"):
            f.append((S_T(lang, "Beste Zeit in Kiel", "Best time from Kiel"),
                      S_T(lang, "Nacht ", "night of ") + f"{nacht_text(e, lang)}, {gegen(e['beste_zeit'], lang)}"))
        if rh():
            f.append(("Radiant", rh()))
        if e.get("zhr"):
            f.append((S_T(lang, "Zenitstundenrate", "Zenithal hourly rate"), f"{round(e['zhr'])}"
                      + (S_T(lang, f", in Kiel höchstens etwa {e['rate_ort']} je Stunde",
                             f", at most about {e['rate_ort']} per hour from Kiel") if e.get("rate_ort") is not None else "")))
        if e.get("mond") is not None:
            f.append((S_T(lang, "Mond", "Moon"), S_T(lang, f"{round(e['mond'] * 100)} % beleuchtet",
                                                   f"{round(e['mond'] * 100)} % illuminated")))
    elif e["typ"] == "fin" and e["art"].startswith("sofi"):
        f.append((S_T(lang, "Datum", "Date"), f"{WT[lang][tl.weekday()]} {tag_text(tl, lang)} {j}"))
        if e["sicht"] != "nein" and e.get("beginn"):
            f.append((S_T(lang, "In Kiel", "From Kiel"), S_T(lang, "Beginn ", "begins ") + uz(e["beginn"], lang)
                      + S_T(lang, ", Maximum ", ", maximum ") + uz(e["utc"], lang) + S_T(lang, ", Ende ", ", ends ")
                      + uz(e["ende"], lang) + f" ({tz})"))
            if e.get("groesse") is not None:
                f.append((S_T(lang, "Bedeckung in Kiel", "Coverage from Kiel"),
                          S_T(lang, f"{round(e['groesse'] * 100)} % des Durchmessers"
                              + (f", {round(e['bedeckung'] * 100)} % der Fläche" if e.get("bedeckung") is not None else ""),
                              f"{round(e['groesse'] * 100)} % of the diameter"
                              + (f", {round(e['bedeckung'] * 100)} % of the area" if e.get("bedeckung") is not None else ""))))
            if rh():
                f.append((S_T(lang, "Sonne im Maximum", "Sun at maximum"), rh()
                          + (S_T(lang, ", geht während der Finsternis unter", ", sets during the eclipse")
                             if e.get("horizont") == "untergang" else
                             S_T(lang, ", geht während der Finsternis auf", ", rises during the eclipse")
                             if e.get("horizont") == "aufgang" else "")))
        if e.get("max_welt"):
            f.append((S_T(lang, "Größtes Maximum weltweit", "Greatest eclipse worldwide"), uz(e["max_welt"], lang, True)
                      + f" ({tz})" + (f", {S_T(lang, 'Größe', 'magnitude')} {zahl(e['groesse_welt'], 3, lang)}"
                                      + S_T(lang, " (Mond- zu Sonnendurchmesser; ab 1 total)",
                                            " (Moon-to-Sun diameter ratio; total from 1)")
                                      if e.get("groesse_welt") else "")))
    elif e["typ"] == "fin":
        f.append((S_T(lang, "Datum", "Date"), f"{WT[lang][tl.weekday()]} {tag_text(tl, lang)} {j}"))
        for k, de_, en_ in (("beginn", "Halbschatten ab", "Penumbral phase from"),
                            ("kern_beginn", "Kernschatten ab", "Umbral phase from"), ("maximum", "Maximum", "Maximum"),
                            ("kern_ende", "Kernschatten bis", "Umbral phase until"), ("ende", "Halbschatten bis",
                                                                                     "Penumbral phase until")):
            if e.get(k):
                weg = (k == "maximum" and e.get("sicht_von") and not e["sicht_von"] <= e[k] <= e["sicht_bis"])
                f.append((S_T(lang, de_, en_), uz(e[k], lang, True) + f" ({tz})"
                          + (S_T(lang, ", in Kiel nicht zu sehen", ", not visible from Kiel") if weg else "")))
        if e.get("groesse") is not None:
            f.append((S_T(lang, "Größe", "Magnitude"), zahl(e["groesse"], 2, lang) + S_T(lang, " (Kernschatten)", " (umbral)")
                      + (f", {zahl(e['groesse_halb'], 2, lang)}" + S_T(lang, " (Halbschatten)", " (penumbral)")
                         if e.get("groesse_halb") is not None else "")))
        if e["sicht"] != "nein" and e.get("sicht_von"):
            f.append((S_T(lang, "In Kiel zu sehen", "Visible from Kiel"), f'{uz(e["sicht_von"], lang)}–{uz(e["sicht_bis"], lang)}'
                      + (f', {S_T(lang, "Mond", "Moon")} {e["richtung_" + lang]} {round(e["hoehe"])}°' if rh() else "")))
    elif e["typ"] == "bed":
        f.append((S_T(lang, "Datum", "Date"), f"{WT[lang][tl.weekday()]} {tag_text(tl, lang)} {j}"))
        rand = {"dunkel": S_T(lang, "am dunklen Rand", "at the dark limb"), "hell": S_T(lang, "am hellen Rand", "at the bright limb")}
        if e.get("beginn"):
            f.append((S_T(lang, "Verschwindet", "Disappears"), uz(e["beginn"], lang) + f" ({tz})"
                      + (f", {rand[e['rand_ein']]}" if e.get("rand_ein") in rand else "")))
        if e.get("ende"):
            f.append((S_T(lang, "Erscheint wieder", "Reappears"), uz(e["ende"], lang) + f" ({tz})"
                      + (f", {rand[e['rand_aus']]}" if e.get("rand_aus") in rand else "")))
        if rh():
            f.append((S_T(lang, "Mond", "Moon"), rh() + (S_T(lang, f", {round(e['beleuchtung'] * 100)} % beleuchtet",
                                                                f", {round(e['beleuchtung'] * 100)} % illuminated")
                                                          if e.get("beleuchtung") is not None else "")))
    else:
        u = uhr_text(e, tl, lang)
        if e["typ"] == "pla" and e["art"] == "opposition":
            f.append((S_T(lang, "Opposition", "Opposition"),
                      f"{WT[lang][tl.weekday()]} {tag_text(tl, lang)} {j}, {tl:%H:%M} ({tz})"))
        datum = (nacht_text(e, lang) or f"{WT[lang][tl.weekday()]} {tag_text(tl, lang)}") + f" {j}"
        f.append((S_T(lang, "Beste Nacht", "Best night") if e["art"] == "opposition" else S_T(lang, "Datum", "Date"),
                  datum + (f" · {u}" if u else "") + ("" if e["art"] == "opposition" else f" ({tz})")))
        if e.get("beste_zeit") and e["typ"] == "pla":
            f.append((S_T(lang, "Am höchsten", "Highest"), gegen(e["beste_zeit"], lang)))
        if rh() and e["sicht"] == "ja" and e["hoehe"] >= 0:
            f.append((S_T(lang, "Richtung", "Direction"), rh()))
        if e.get("abstand") is not None:
            f.append((S_T(lang, "Abstand", "Separation"), zahl(e["abstand"], 1, lang) + "°"))
    if e.get("ausr") and e["sicht"] != "nein":
        f.append((S_T(lang, "Ausrüstung", "Equipment"), AUSR[e["ausr"]][0 if lang == "de" else 1]))
    m = e["mag"] if e.get("mag") is not None else e.get("mag_obj")
    if m is not None and e["typ"] not in ("met", "fin"):
        f.append((S_T(lang, "Helligkeit", "Brightness"), f"{zahl(m, 1, lang)} mag"))
    return f


# Videos zu Ereignisseiten (Dateien im Pages-Repo unter /video/, ausserhalb der Jahresordner, die der Bau neu anlegt):
# (Ereignis-ID, Jahr) -> Dateiname ohne -de/-en.mp4; Standbild gleichen Namens als .jpg
EREIGNIS_VIDEOS = {("met-gem", "2026"): "geminiden-2026"}


def ereignis_video(e, j, lang, tiefe):
    """Video-Block fuer die Ereignisseite (ohne Autoplay, stumm, Standbild), leer ohne Video"""
    n = EREIGNIS_VIDEOS.get((e["id"], str(j)))
    if not n:
        return ""
    q = f"{w(tiefe)}video/{n}-{lang}"
    ss = geteilt(tiefe, lang, "sonnensystem/") + "#geminiden"
    return (f'<figure class="ereignis-video" style="margin:1rem 0"><video controls muted playsinline preload="metadata" '
            f'poster="{q}.jpg" width="1080" height="1350" style="display:block;width:100%;max-width:420px;height:auto;'
            f'border-radius:10px;background:#02040a"><source src="{q}.mp4" type="video/mp4"></video>'
            f'<figcaption class="leise" style="font-size:.9rem;margin-top:.4rem">'
            + S_T(lang, "So zieht die Erde durch den Staubstrom von 3200 Phaethon (Animation, schematisch). ",
                  "How the Earth passes through the dust stream of 3200 Phaethon (animation, schematic). ")
            + f'<a href="{ss}">{S_T(lang, "Selbst im 3D-Explorer ansehen", "Explore it in 3D yourself")}</a> · '
            f'<a href="{q}.mp4" download>{S_T(lang, "MP4 herunterladen", "Download MP4")}</a></figcaption></figure>')


# Mars zur Opposition: Tag der groessten Annaeherung, Abstand (Mio. km), Durchmesser ("), Sternbild zur Opposition.
# Gerechnet mit Skyfield 1.x und JPL DE440s (stuendlich, +-20 Tage), 1.1.2027
MARS_NAH = {2027: ("2027-02-20", 101.4, 13.8, "LEO"), 2029: ("2029-03-29", 96.8, 14.5, "VIR"),
            2031: ("2031-05-12", 82.8, 16.9, "LIB"), 2033: ("2033-07-05", 63.3, 22.1, "SGR"),
            2035: ("2035-09-11", 56.9, 24.6, "AQR"), 2037: ("2037-11-11", 73.8, 19.0, "TAU"),
            2040: ("2039-12-28", 91.4, 15.3, "GEM")}
MARS_BILD = {"LEO": ("im Löwen", "in Leo"), "VIR": ("in der Jungfrau", "in Virgo"), "LIB": ("in der Waage", "in Libra"),
             "SGR": ("im Schützen", "in Sagittarius"), "AQR": ("im Wassermann", "in Aquarius"),
             "TAU": ("im Stier", "in Taurus"), "GEM": ("in den Zwillingen", "in Gemini")}
RICHTUNG_LANG = {"S": ("Süden", "south"), "SO": ("Südosten", "south-east"), "SW": ("Südwesten", "south-west"),
                 "O": ("Osten", "east"), "W": ("Westen", "west")}
MONDZEITEN = []                           # Auf- und Untergaenge des Mondes im Jahr (main laedt sie): [(UTC, "auf"|"unter")]


def mond_in_nacht(e, lang):
    """Satz, wann der Mond in der Nacht e['nacht'] stoert; '' ohne Daten"""
    if not e.get("nacht") or e.get("mond") is None or not MONDZEITEN:
        return ""
    p = round(e["mond"] * 100)
    if p < 10:
        return S_T(lang, f"Kaum: Er ist nur zu {p} % beleuchtet.", f"Hardly: it is only {p} % illuminated.")
    a = dt.datetime.fromisoformat(e["nacht"] + "T16:00:00+00:00")
    xs = [x for x in MONDZEITEN if a <= x[0] <= a + dt.timedelta(hours=14)]
    vor = S_T(lang, f"Der Mond ist zu {p} % beleuchtet", f"The Moon is {p} % illuminated")
    uhr = lambda t: f"{ortszeit(t):%H:%M}"
    b = dt.datetime.fromisoformat(e["beste_zeit"].replace("Z", "+00:00"))
    vorher, nachher = [x for x in xs if x[0] <= b], [x for x in xs if x[0] > b]
    davor = [x for x in MONDZEITEN if x[0] <= b]           # auch vor der Nacht: Vollmond ist schon nachmittags auf
    oben = bool(davor) and davor[-1][1] == "auf"
    if not oben:
        if vorher:
            return vor + S_T(lang, f", geht in Kiel aber schon um {uhr(vorher[-1][0])} Uhr unter. Danach stört er nicht mehr.",
                             f", but sets at {uhr(vorher[-1][0])} in Kiel. After that it no longer interferes.")
        if nachher:
            return vor + S_T(lang, f" und geht in Kiel erst um {uhr(nachher[0][0])} Uhr auf. Bis dahin stört er nicht.",
                             f" and rises only at {uhr(nachher[0][0])} in Kiel. Until then it does not interfere.")
        return vor + S_T(lang, ", steht nachts aber nicht am Himmel.", ", but is below the horizon at night.")
    s = vor + S_T(lang, " und steht zur besten Zeit am Himmel.", " and is up at the best time.")
    if p >= 40:
        s += S_T(lang, " Schwache Meteore gehen in seinem Licht unter.", " Its light drowns faint meteors.")
    if vorher and 0 <= (ortszeit(vorher[-1][0]).hour - 21) % 24 < 8:
        s += S_T(lang, f" Dunkler ist es vor seinem Aufgang um {uhr(vorher[-1][0])} Uhr.",
                 f" It is darker before it rises at {uhr(vorher[-1][0])}.")
    return s


def kurzantworten(e, j, lang, zone, alle):
    """[(Frage, Antwort als HTML)] zu Sonnenfinsternissen, Meteorstroemen und Mars-Oppositionen, so wie Leute suchen;
    alle Zahlen aus dem Katalog, orte_nord und den Tabellen oben"""
    if e["sicht"] == "nein":
        return []
    tl = dt.datetime.fromisoformat(e["ortszeit"])
    tag, a = datum_lang(tl, lang), []
    if e["typ"] == "fin" and e["art"].startswith("sofi"):
        d = ORTE_NORD.get(e["id"]) or {}
        z = [(ORT["name_" + lang], d.get(ORT["id"]))] + [(o["name"], d.get(o["id"])) for o in NORD]
        z = [(n, x) for n, x in z if x and not x.get("keine") and x.get("bedeckung") is not None]
        if z:
            a.append((S_T(lang, f"Wann ist die Sonnenfinsternis am {tag} {j} zu sehen?",
                          f"When can the solar eclipse on {tag} {j} be seen?"),
                      " ".join(S_T(lang, f"<b>{n}:</b> {uz_rund(x['beginn'], lang)} bis {uz_rund(x['ende'], lang)} Uhr, am stärksten um "
                                         f"{uz_rund(x['utc'], lang)} Uhr mit {anteil(x['bedeckung'], lang)} der Sonnenfläche.",
                                   f"<b>{n}:</b> {uz_rund(x['beginn'], lang)} to {uz_rund(x['ende'], lang)}, deepest at "
                                   f"{uz_rund(x['utc'], lang)} with {anteil(x['bedeckung'], lang)} of the Sun’s area covered.")
                               for n, x in z)))
        lt = ", ".join(land_namen(zone[2], lang)) if zone else ""
        art = S_T(lang, "total" if "total" in e["art"] else "ringförmig", "total" if "total" in e["art"] else "annular")
        if lt:
            a.append((S_T(lang, "Wird es in Norddeutschland dunkel?", "Will it get dark in northern Germany?"),
                      S_T(lang, f"Nein, hier bleibt die Finsternis partiell. {art.capitalize()} ist sie nur in einem schmalen "
                                f"Streifen durch diese Länder: {lt}.",
                          f"No, here the eclipse stays partial. It is {art} only along a narrow path through these "
                          f"countries: {lt}.")))
        a.append((S_T(lang, "Brauche ich eine Finsternisbrille?", "Do I need eclipse glasses?"),
                  S_T(lang, "Ja, von Anfang bis Ende, denn in Norddeutschland bleibt immer ein Teil der Sonne frei. Brillen "
                            "nach ISO 12312-2 sind geeignet, Sonnenbrillen nicht. Ferngläser und Teleskope brauchen einen "
                            "Sonnenfilter vor der Öffnung.",
                      "Yes, from start to finish, because part of the Sun always stays uncovered here. Use glasses that "
                      "meet ISO 12312-2; sunglasses are not safe. Binoculars and telescopes need a solar filter in front "
                      "of the lens.")))
    elif e["typ"] == "met" and e["art"] == "maximum" and e.get("beste_zeit") and e.get("nacht"):
        n = e.get("name_" + lang) or titel_name(e, lang)
        a.append((S_T(lang, f"Wann sieht man {j} die meisten {n}?", f"When are the {n} best in {j}?"),
                  S_T(lang, f"In der Nacht {nacht_lang(e, lang)}, {gegen(e['beste_zeit'], lang)}. Die Zeit gilt in ganz "
                            "Norddeutschland.",
                      f"On the night of {nacht_lang(e, lang)}, {gegen(e['beste_zeit'], lang)}. The time applies across "
                      "northern Germany.")))
        m = mond_in_nacht(e, lang)
        if m:
            a.append((S_T(lang, "Stört der Mond?", "Does the Moon interfere?"), e_(m)))
        x = next((q for q in alle if q["typ"] == "met" and q["art"] == "ausbruch" and q.get("objekt") == e.get("objekt")
                  and q["id"] in SEITEN and q["sicht"] == "ja"), None)
        if x:
            t = dt.datetime.fromisoformat(x["ortszeit"])
            a.append((S_T(lang, f"Gibt es {j} einen Ausbruch?", f"Will there be an outburst in {j}?"),
                      S_T(lang, f"Möglich, aber unsicher: Nach einer Vorhersage, die die IMO (International Meteor "
                                f"Organization) nennt, kreuzt die Erde um {t:%H:%M} Uhr am {datum_lang(t, lang)} eine alte "
                                f"Staubspur. Die Rate könnte dann kurz auf etwa {round(x['zhr'])} steigen, statt der üblichen "
                                f"{round(e['zhr'])}.",
                          f"Possible, but uncertain: according to a prediction listed by the IMO (International Meteor "
                          f"Organization), the Earth crosses an old dust trail at {t:%H:%M} on {datum_lang(t, lang)}. The "
                          f"rate could then briefly rise to about {round(x['zhr'])} instead of the usual {round(e['zhr'])}.")
                      + f' <a href="../{SEITEN[x["id"]][0 if lang == "de" else 1]}/">'
                      + S_T(lang, "Mehr zum möglichen Ausbruch", "More about the possible outburst") + "</a>"))
    elif e["id"] == "pla-mars-opp" and int(j) in MARS_NAH and e.get("beste_zeit"):
        nah, mio, gr, bild = MARS_NAH[int(j)]
        b = min(MARS_NAH.items(), key=lambda q: q[1][1])
        d = dt.date.fromisoformat(nah)
        a = [(S_T(lang, f"Wann ist Mars {j} am besten zu sehen?", f"When is Mars best seen in {j}?"),
              S_T(lang, f"In der Nacht {nacht_lang(e, lang)}, {gegen(e['beste_zeit'], lang)}. Dann steht er in Kiel "
                        f"{round(e['hoehe'])}° hoch im {RICHTUNG_LANG.get(e['richtung_de'], (e['richtung_de'],))[0]}. Auch einige Wochen davor und danach lohnt es sich.",
                  f"On the night of {nacht_lang(e, lang)}, {gegen(e['beste_zeit'], lang)}. It then stands "
                  f"{round(e['hoehe'])}° high in the {RICHTUNG_LANG.get(e['richtung_de'], ('', e['richtung_en']))[1]} from Kiel. The weeks before and after are good too.")),
             (S_T(lang, "Wie finde ich Mars am Himmel?", "How do I find Mars in the sky?"),
              S_T(lang, f"Mars steht zur Opposition {MARS_BILD[bild][0]} und leuchtet rötlich mit {zahl(e['mag'], 1, lang)} mag. "
                        "Ein Fernglas ist nicht nötig.",
                  f"At opposition Mars is {MARS_BILD[bild][1]}, a reddish light of {zahl(e['mag'], 1, lang)} mag. "
                  "No binoculars needed.")),
             (S_T(lang, f"Wie nah kommt Mars {j}?", f"How close does Mars come in {j}?"),
              S_T(lang, f"Am nächsten ist er am {datum_lang(d, lang)} {d.year} mit {zahl(mio, 0, lang)} Millionen Kilometern. Im "
                        f"Teleskop ist die Marsscheibe dann {zahl(gr, 1, lang)}″ groß."
                  + (f" Zum Vergleich: {b[0]} sind es {zahl(b[1][1], 0, lang)} Millionen Kilometer und {zahl(b[1][2], 1, lang)}″."
                     if b[0] != int(j) else " Näher kommt er bis 2040 nicht."),
                  f"It is closest on {datum_lang(d, lang)} {d.year} at {zahl(mio, 0, lang)} million kilometres. In a telescope "
                  f"its disk is then {zahl(gr, 1, lang)}″ across."
                  + (f" For comparison: {zahl(b[1][1], 0, lang)} million kilometres and {zahl(b[1][2], 1, lang)}″ in {b[0]}."
                     if b[0] != int(j) else " It does not come closer before 2040.")))]
    return a


def ereignisseite(e, j, lang, dateien, karten, andere_jahre, jahre, alle=()):
    """eigene Seite eines Ereignisses unter /<J>/<slug>/; andere_jahre: [(Jahr, (slug de, slug en))] desselben
    Ereignisses in anderen Jahren"""
    setze_zone(ORT["tz"])
    t = T[lang]
    de = lang == "de"
    sl = SEITEN[e["id"]]
    tiefe = len(OP and [1]) + (3 if lang == "en" else 2)
    pfad = ("../../" if lang == "en" else "../") + "dateien/"
    pde, pen = seiten_pfad(j, sl, "de"), seiten_pfad(j, sl, "en")
    andere = f"../../{sl[0]}/" if lang == "en" else f"../en/{sl[1]}/"
    zone = zone_staedte(e, karten)
    titel = seiten_titel(e, lang, j, zone)
    karten_ids = [k[2].replace(".geojson", "").replace("_EN", "") for k in karten]
    li = ereignis_li(e, lang, j, dateien, karten_ids, pfad, tiefe)
    # Links des Listeneintrags zeigen auf die Jahresseite (eine Ebene hoeher); der Text steht schon oben
    if e.get("text_" + lang):
        li = li.replace(f'<div class="innen"><p>{e_(e["text_" + lang])}</p>', '<div class="innen">', 1)
    li = (li.replace('<details>', '<details open>', 1).replace('href="#karte-', 'href="../#karte-')
          .replace('href="interaktiv/', 'href="../interaktiv/').replace('href="monde/', 'href="../monde/')
          .replace(f'<li><a href="{sl[0 if de else 1]}/">{S_T(lang, "Eigene Seite", "Own page")}</a></li>', "")
          .replace(f'href="#e-{e["id"]}">{S_T(lang, "Link auf diesen Eintrag", "Link to this entry")}',
                   f'href="../#e-{e["id"]}">{S_T(lang, f"Im Kalender {j}", f"In the {j} calendar")}'))
    fakten = fakten_liste(e, lang, j)
    name = titel_name(e, lang)
    h = [f'<header><div class="innen">{kopfnav(t, lang, tiefe, "jahre", andere)}'
         f'<h1>{e_(titel)}</h1><p>{e_(t["unter"].format(j=j))} · <a href="../">'
         f'{S_T(lang, f"Alle Ereignisse {j}", f"All events {j}")}</a></p></div></header><main id="inhalt">',
         f'<p class="einleitung">{e_(einleitung(e, lang, j, zone))}</p>',
         '<dl class="flaeche fakten" style="display:grid;grid-template-columns:auto 1fr;gap:.3rem 1rem;margin:1rem 0">'
         + "".join(f'<dt class="leise">{e_(a)}</dt><dd style="margin:0">{e_(b)}</dd>' for a, b in fakten) + '</dl>'
         + ereignis_video(e, j, lang, tiefe)]
    fragen = kurzantworten(e, j, lang, zone, alle)
    if fragen:
        h.append(f'<section aria-labelledby="h-kurz" id="kurz"><h2 id="h-kurz">{S_T(lang, "Kurz beantwortet", "Quick answers")}</h2>'
                 + "".join(f'<h3 style="margin:.9rem 0 .2rem;font-size:1.05rem">{e_(f)}</h3><p style="margin:0">{a}</p>'
                           for f, a in fragen) + '</section>')
    # Himmelsansicht (Kiel und weitere Orte)
    if e["sicht"] in ("ja", "nah") and e["typ"] != "mond":
        h.append(f'<p><a class="knopf" href="{himmel_link(e, tiefe, lang)}">'
                 f'{S_T(lang, "In der Himmelskarte ansehen", "View in the sky chart")}</a> '
                 f'<small class="leise">{S_T(lang, "für Kiel, zur angegebenen Zeit; auch für", "for Kiel at the time given; also for")} '
                 + ", ".join(f'<a href="{nord_link(e, tiefe, lang, o)}">{o["name"]}</a>' for o in NORD) + '</small></p>')
    # Zeiten weiterer Orte
    tab = nord_tabelle(e, lang)
    h.append(f'<section aria-labelledby="h-nord"><h2 id="h-nord">{S_T(lang, "Zeiten in Norddeutschland", "Times across northern Germany")}</h2>')
    if tab:
        h.append(tab)
    elif e["sicht"] == "nein":
        h.append('<p>' + S_T(lang, "Von Norddeutschland aus nicht zu sehen.", "Not visible from northern Germany.") + '</p>')
    elif e["typ"] in ("met", "pla", "beg", "kom"):
        h.append('<p>' + S_T(lang, "Datum und Uhrzeit gelten ebenso für Hamburg, Bremen, Rostock und ganz Norddeutschland; "
                                   "Höhe und Richtung weichen dort nur um wenige Grad von Kiel ab.",
                             "Date and time apply equally to Hamburg, Bremen, Rostock and all of northern Germany; "
                             "altitude and direction differ from Kiel by only a few degrees.") + '</p>')
    elif e["typ"] == "fin" and not e["art"].startswith("sofi"):
        h.append('<p>' + S_T(lang, "Die Phasen gelten überall gleich. In Hamburg, Bremen und Rostock unterscheidet sich nur, "
                                   "wann der Mond auf- oder untergeht.",
                             "The phases are the same everywhere. In Hamburg, Bremen and Rostock only the time of moonrise "
                             "or moonset differs.") + '</p>')
    else:
        h.append('<p>' + S_T(lang, "Die Zeiten oben gelten für Kiel; an anderen Orten weichen sie ab.",
                             "The times above are for Kiel; they differ elsewhere.") + '</p>')
    h.append('</section>')
    # Karte der Sonnenfinsternis (Vorschau, KML, Karte auf der Jahresseite)
    if e["typ"] == "fin" and e.get("karte"):
        k = next((k for k in karten if k[2].startswith(e["karte"]) and "_EN" not in k[2]), None)
        if k:
            kid = k[2].replace(".geojson", "")
            kml_l = fassung(k[3], lang, dateien)
            h.append(f'<section class="karten" aria-labelledby="h-karte"><h2 id="h-karte">{S_T(lang, "Karte", "Map")}</h2>'
                     f'<div class="vorschau">{k[4](lang).replace("{W}", "../" * tiefe)}</div>'
                     f'<p><a href="../#karte-{kid}">{S_T(lang, "Karte mit Zoom auf der Jahresseite", "Zoomable map on the year page")}</a>'
                     f' · <a href="{pfad}{kml_l}">{t["kml"]}</a></p></section>')
    h.append(f'<h2>{S_T(lang, "Im Jahreskalender", "In the year calendar")}</h2><ul class="ereignisse">{li}</ul>')
    jl = "".join(f'<a href="{w(tiefe)}{seiten_pfad(y, s, lang)}">{y}</a> ' for y, s in andere_jahre)
    if jl:
        h.append(f'<p>{e_(S_T(lang, f"{name} in anderen Jahren", f"{name} in other years"))}: {jl}</p>')
    h.append(f'<p><a href="../">{S_T(lang, f"Zurück zu allen Ereignissen {j}", f"Back to all events {j}")}</a></p>')
    h.append(abo_kasten(lang, jahre))
    h.append(f'<p class="leise">' + S_T(lang, f"Kieler Werte gerechnet für {ORT['lat']:.2f}° N, {ORT['lon']:.2f}° O.".replace(".", ",", 2),
                                        f"Kiel values computed for {ORT['lat']:.2f}° N, {ORT['lon']:.2f}° E.") + '</p>')
    h.append("</main>" + fusszeile(t, lang, tiefe))
    # Beschreibung: Ereignis, Jahr, Datum, Kiel/Norddeutschland
    kern = kern_name(e, lang, j)
    zeit = (S_T(lang, f" in der Nacht {nacht_lang(e, lang)}", f" on the night of {nacht_lang(e, lang)}")
            if e["typ"] == "met" and e.get("nacht") else "")
    rest = einleitung(e, lang, j, zone)
    beschr = f"{kern}{zeit}: " + S_T(lang, "Zeiten und Himmelsrichtung für Kiel und Norddeutschland. ",
                                     "times and direction for Kiel and northern Germany. ") + rest
    d = ORTE_NORD.get(e["id"]) or {}
    if e["typ"] == "fin" and e["art"].startswith("sofi") and e["sicht"] == "ja" and (d.get(ORT["id"]) or {}).get("bedeckung"):
        k = d[ORT["id"]]
        beschr = (f"{kern}: " + S_T(lang, f"In Kiel {uz_rund(k['beginn'], lang)} bis {uz_rund(k['ende'], lang)} Uhr, Maximum {uz_rund(k['utc'], lang)} "
                                          f"Uhr, {anteil(k['bedeckung'], lang)} der Sonne bedeckt. ",
                                    f"from Kiel {uz_rund(k['beginn'], lang)} to {uz_rund(k['ende'], lang)}, maximum {uz_rund(k['utc'], lang)}, "
                                    f"{anteil(k['bedeckung'], lang)} of the Sun covered. ")
                  + S_T(lang, "Mit Zeiten für Hamburg, Bremen und Rostock.", "With times for Hamburg, Bremen and Rostock."))
    if len(beschr) > 200:
        beschr = beschr[:197].rsplit(" ", 1)[0] + " …"
    b, en = ereignis_start_ende(e)
    eigen = BASIS + (pde if de else pen)
    ld = []
    if e["sicht"] != "nein":
        ev = {"@context": "https://schema.org", "@type": "Event", "name": kern,
              "description": rest, "startDate": iso_ort(b), "url": eigen, "inLanguage": lang,
              "eventStatus": "https://schema.org/EventScheduled",
              "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode", "isAccessibleForFree": True,
              "image": [f"{BASIS}og/ereignis_{lang}.png"],
              "location": {"@type": "Place", "name": ORT.get("lang_" + lang) or ORT["name_" + lang],
                           "address": {"@type": "PostalAddress", "addressLocality": ORT["name_" + lang],
                                       "addressRegion": "Schleswig-Holstein" if ORT["id"] == "kiel" else
                                       ORT.get("region_" + lang) or ORT["name_" + lang], "addressCountry": "DE"},
                           "geo": {"@type": "GeoCoordinates", "latitude": ORT["lat"], "longitude": ORT["lon"]}},
              "organizer": {"@type": "Organization", "name": "Year in the Sky", "url": BASIS}}
        if en:
            ev["endDate"] = iso_ort(en)
        ld.append(ev)
    ld.append({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Year in the Sky", "item": BASIS + OP + ("en/" if lang == "en" else "")},
        {"@type": "ListItem", "position": 2, "name": str(j), "item": BASIS + f"{OP}{j}/" + ("en/" if lang == "en" else "")},
        {"@type": "ListItem", "position": 3, "name": kern, "item": eigen}]})
    js = '<script>YIS.kalender();</script>'
    # in Norddeutschland nicht sichtbare Ereignisse: duenne Seite, fuer Suchmaschinen nicht indexieren (Links folgen),
    # dadurch auch nicht in der Sitemap
    robots = '<meta name="robots" content="noindex, follow">\n' if e["sicht"] == "nein" else ""
    return seite(titel, lang, "\n".join(h), t, tiefe,
                 robots + SEITEN_MARKE + "\n" + kopf_meta(beschr, pde, pen, lang, "article", ld, og="ereignis"), js)


def kalender_feeds(repo):
    """laufende Kalender je Ort und Sprache aus den Jahres-ICS: kalender/<ort>_<lang>.ics (alle) und
    kalender/<ort>_hoehepunkte_<lang>.ics (Ereignisse mit eigener Seite); URL zeigt auf die Ereignisseite"""
    (repo / "kalender").mkdir(exist_ok=True)
    for o in ORTE:
        op = praefix(o)
        jahre = jahre_von(repo / op)
        if not jahre:
            continue
        for lang in ("de", "en"):
            alle, hp = [], []
            for y in jahre:
                q = repo / op / y / "dateien" / f"ereignisse_{o['id']}_{y}_{lang}.ics"
                kj = repo / op / y / "daten" / f"ereignisse_{o['id']}_{y}.json"
                if not q.exists():
                    continue
                ids = seiten_slugs(json.loads(kj.read_text(encoding="utf-8"))) if kj.exists() else {}
                txt = q.read_text(encoding="utf-8").replace("\r\n", "\n")
                for block in re.findall(r"BEGIN:VEVENT\n.*?\nEND:VEVENT", txt, re.S):
                    uid = re.search(r"^UID:(.*)-" + re.escape(o["id"]) + rf"-{y}@", block, re.M)
                    i = uid[1] if uid else None
                    if i in ids:
                        block = re.sub(r"^URL:.*$", "URL:" + BASIS + seiten_pfad(y, ids[i], lang, op), block, flags=re.M)
                        hp.append(block)
                    alle.append(block)
            for art, bl in (("", alle), ("_hoehepunkte", hp)):
                name = (S_T(lang, "Himmel über ", "Sky over ") + o["name_" + lang]
                        + (S_T(lang, " – Höhepunkte", " – highlights") if art else ""))
                kopf = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//Year in the Sky//{o['id']}//{lang.upper()}",
                        "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:" + name,
                        "X-WR-CALDESC:" + S_T(lang, f"Himmelsereignisse {jahre[0]}–{jahre[-1]}, gerechnet für ",
                                              f"Sky events {jahre[0]}–{jahre[-1]}, computed for ")
                        + o["name_" + lang] + f". {BASIS}",
                        "REFRESH-INTERVAL;VALUE=DURATION:P7D", "X-PUBLISHED-TTL:P7D"]
                zeilen = kopf + "\n".join(bl).split("\n") + ["END:VCALENDAR"]
                (repo / "kalender" / f"{o['id']}{art}_{lang}.ics").write_text(
                    "\r\n".join(ics_falten(z) for z in zeilen) + "\r\n", encoding="utf-8", newline="")


def ics_falten(z):
    """RFC 5545: Zeilen ueber 75 Oktette falten (Fortsetzung mit Leerzeichen)"""
    b = z.encode("utf-8")
    if len(b) <= 75:
        return z
    teile, n = [], 75
    while b:
        k = min(n, len(b))
        while k < len(b) and (b[k] & 0xC0) == 0x80:      # nicht mitten im UTF-8-Zeichen trennen
            k -= 1
        teile.append(b[:k].decode("utf-8"))
        b, n = b[k:], 74
    return "\r\n ".join(teile)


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


def gleich_da(e):
    """Eintrag steht direkt in der Jahresseite: alles, was der voreingestellte Filter zeigt (ohne Teleskop, bis 6 mag),
    und alles mit eigener Seite; der Rest kommt in weitere.html. Gleiche Regel wie in seite.js (brauchtMehr)."""
    if e["id"] in SEITEN:
        return True
    m = e["mag"] if e.get("mag") is not None else e.get("mag_obj")
    return not (e["sicht"] != "nein" and e.get("ausr") == "teleskop") and (m is None or float(f"{m:.1f}") <= 6)


def nebenseite(pfad, titel, inhalt, lang, tiefe):
    """kleine Nebendatei einer Jahresseite (noindex), die seite.js nachlaedt; ohne JavaScript direkt lesbar. -> Version"""
    s = (f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" '
         f'content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,follow"><title>{e_(titel)}</title>'
         f'<link rel="stylesheet" href="{w(tiefe)}stil.css"></head><body><main><p><a href="./">'
         f'{S_T(lang, "Zur Jahresseite", "Back to the year page")}</a></p><h1>{e_(titel)}</h1>{inhalt}</main></body></html>')
    schreibe_text(pfad, s)
    return hashlib.md5(s.encode("utf-8")).hexdigest()[:8]


def jahresseite(j, lang, dateien, karten, site, K, heute, jahre):
    ziel_ordner = ZIEL if lang == "de" else ZIEL / "en"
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
            h.append(f'<a class="hp" href="{f"{SEITEN[i][0 if lang == 'de' else 1]}/" if i in SEITEN else f"#e-{i}"}"><span class="dat">{zeit_ort(e, lang)}</span>'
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
        rest = []
        for m in range(1, 13):
            xs = [e for e in K["ereignisse"] if int(e["ortszeit"][5:7]) == m]
            if not xs:
                continue
            spaeter = [e for e in xs if not gleich_da(e)]
            xs = [e for e in xs if gleich_da(e)]
            if spaeter:
                rest.append(f'<section class="monat" data-monat="m{m:02d}"><h2>{MON[lang][m - 1]}</h2><ul class="ereignisse">'
                            + "".join(ereignis_li(e, lang, j, dateien, karten_ids, pfad, tiefe) for e in spaeter)
                            + '</ul></section>')
            h.append(f'<section class="monat" id="m{m:02d}" aria-labelledby="h-m{m:02d}"><h3 id="h-m{m:02d}">'
                     f'{MON[lang][m - 1]}</h3><ul class="ereignisse">'
                     + "".join(ereignis_li(e, lang, j, dateien, karten_ids, pfad, tiefe) for e in xs) + '</ul></section>')
        if rest:                              # Teleskop und schwaecher als 6 mag: eigene Datei, seite.js laedt sie bei Bedarf
            n = sum(1 for e in K["ereignisse"] if not gleich_da(e))
            tt = S_T(lang, f"Weitere {n} Ereignisse {j}: Teleskop oder schwächer als 6 mag",
                     f"{n} more events in {j}: telescope or fainter than 6 mag")
            v = nebenseite(ziel_ordner / "weitere.html", tt, "".join(rest), lang, tiefe)
            h.append(f'<p id="weitere" data-datei="weitere.html?v={v}" data-gesamt="{n_alle}"><a href="weitere.html">{tt}</a></p>')
        h.append(f'<p class="leise">{S_T(lang, f"Kalenderdatei mit allen von {t["ortkurz"]} aus beobachtbaren Ereignissen ab mittlerer Bedeutung", f"Calendar file with all events observable from {t["ortkurz"]} of medium importance or more")}: '
                 f'<a href="{pfad}ereignisse_{ORT["id"]}_{j}_{lang}.ics">ereignisse_{ORT["id"]}_{j}_{lang}.ics</a> · '
                 f'{S_T(lang, "alle Daten", "all data")}: <a href="{hoch}daten/ereignisse_{ORT["id"]}_{j}.json">'
                 f'ereignisse_{ORT["id"]}_{j}.json</a></p></section>')
        h.append(abo_kasten(lang, jahre))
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
        bilder = "".join(f'<section id="karte-{k[2].replace(".geojson", "")}"><h2>{e_(k[0 if de else 1])}</h2>'
                         f'{k[4](lang).replace("{W}", "../" * tiefe)}</section>' for k in karten)
        v = nebenseite(ziel_ordner / "vorschau.html", S_T(lang, f"Kartenvorschauen {j}", f"Map previews {j}"), bilder, lang, tiefe)
        for titel_de, titel_en, geo, kml, vorschau in karten:
            tt = titel_de if de else titel_en
            kml_l = fassung(kml, lang, dateien)
            geo_l = fassung(geo, lang, [g.replace(".kml", ".geojson") for g in dateien])
            kid = geo.replace(".geojson", "")
            h.append(f'<details id="karte-{kid}"><summary>{e_(tt)}</summary><div class="vorschau" data-vorschau="vorschau.html?v={v}">'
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
    ok = t["ortkurz"]
    titel = S_T(lang, f"Himmelsereignisse {j} in {ok}: Finsternisse, Meteore, Planeten | Year in the Sky",
                f"Sky events {j} from {ok}: eclipses, meteors, planets | Year in the Sky")
    reg = ORT.get("region_" + lang) or ORT["name_" + lang]
    top = ""
    if K:                                     # die drei groessten Hoehepunkte mit Datum, wie Leute suchen
        E_ = {e["id"]: e for e in K["ereignisse"]}
        hp = sorted((E_[i] for i in K["hoehepunkte"] if i in E_), key=lambda e: -e["rang"])[:3]
        top = ", ".join(f'{re.split(r": | [(]|, ", e["titel_" + lang])[0]} '
                        f'({nacht_text(e, lang) or tag_text(dt.date.fromisoformat(e["ortszeit"][:10]), lang)})'
                        for e in sorted(hp, key=lambda e: e["utc"]))
    beschr = S_T(lang, f"Himmelsereignisse {j} für {reg} mit Zeiten für {ORT['name_de']}"
                       + (f": {top}" if top else "") + ". Dazu Sternbedeckungen, Planeten, Meteorströme, Kometen, Mond "
                       "und dunkle Nächte, mit Karten, PDFs und Kalender-Abo.",
                 f"Sky events {j} for {reg} with times for {ORT['name_en']}" + (f": {top}" if top else "")
                 + ". Plus occultations, planets, meteor showers, comets, Moon and dark nights, with maps, PDFs and "
                   "calendar subscription.")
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
    titel = S_T(lang, f"Jupitermonde und Saturnmonde {j}: Lage in jeder Nacht", f"Moons of Jupiter and Saturn {j}: "
                f"positions every night") + " | Year in the Sky"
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


START = HIER / "start"                     # Vorschaubilder der Startseite (start_bilder.py), Ziel /start/
START_V = {n: hashlib.md5((HIER / n).read_bytes()).hexdigest()[:8] if (HIER / n).exists() else "0"
           for n in ("start.css", "start.js")}


def start_dateien(repo):
    """/start/: start.css, start.js und die Vorschaubilder der Startseite"""
    z = repo / "start"
    z.mkdir(parents=True, exist_ok=True)
    for n in ("start.css", "start.js"):
        shutil.copy2(HIER / n, z / n)
    for p in sorted(START.glob("*.webp")):
        shutil.copy2(p, z / p.name)
    schreibe_text(z / "meteore.svg", svg_meteore())
    for lang in ("de", "en"):
        schreibe_text(z / f"kachel_sat_{lang}.svg", svg_iss(lang))


def svg_meteore():
    """Illustration fuer Meteorstroeme im Held (Datei /start/meteore.svg): Sternschnuppen ueber einer Kuestenlinie"""
    import random
    r = random.Random(14)
    sterne = "".join(f'<circle cx="{r.uniform(0, 400):.0f}" cy="{r.uniform(0, 300):.0f}" r="{r.choice((.7, .9, 1.2, 1.6))}" '
                     f'fill="#fff" opacity="{r.uniform(.35, .95):.2f}"/>' for _ in range(70))
    spuren = ""
    for x0, y0, l, a, d in ((95, 70, 120, 32, .9), (250, 40, 150, 40, 1), (300, 150, 90, 36, .7), (60, 190, 80, 28, .55),
                            (180, 120, 110, 38, .8), (340, 60, 70, 44, .6), (140, 30, 60, 30, .5)):
        x1, y1 = x0 + l * math.cos(math.radians(a)), y0 + l * math.sin(math.radians(a))
        spuren += (f'<line x1="{x0}" y1="{y0}" x2="{x1:.0f}" y2="{y1:.0f}" stroke="url(#mspur)" stroke-width="{2.6 * d:.1f}" '
                   f'stroke-linecap="round"/>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400" width="400" height="400"><defs><linearGradient id="mhim" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#050a1e"/>'
            '<stop offset=".75" stop-color="#14224a"/><stop offset="1" stop-color="#2a3a66"/></linearGradient>'
            '<linearGradient id="mspur" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            '<stop offset="1" stop-color="#fff6d8"/></linearGradient></defs>'
            f'<rect width="400" height="400" fill="url(#mhim)"/>{sterne}{spuren}'
            '<path d="M0 352 C60 340 110 356 170 346 S280 330 330 342 S380 352 400 348 V400 H0Z" fill="#050913"/></svg>')


def svg_iss(lang):
    """Kachel /sat/ (Datei /start/kachel_sat_<lang>.svg): Ueberflugbahn ueber dem Horizont (Illustration)"""
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 270" width="480" height="270"><defs><linearGradient id="ihim" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#060b22"/>'
            '<stop offset="1" stop-color="#22345f"/></linearGradient></defs><rect width="480" height="270" fill="url(#ihim)"/>'
            '<g fill="#fff" opacity=".7"><circle cx="40" cy="40" r="1"/><circle cx="120" cy="90" r="1.3"/><circle cx="210" cy="30" r="1"/>'
            '<circle cx="330" cy="70" r="1.4"/><circle cx="420" cy="35" r="1"/><circle cx="380" cy="130" r="1"/>'
            '<circle cx="70" cy="140" r="1"/><circle cx="270" cy="110" r="1"/></g>'
            '<path d="M30 235 Q240 -10 450 235" fill="none" stroke="#9fc3ff" stroke-width="2" stroke-dasharray="3 7" opacity=".8"/>'
            '<path d="M30 235 Q160 40 300 95" fill="none" stroke="#fff4c8" stroke-width="3" stroke-linecap="round" opacity=".9"/>'
            '<circle cx="300" cy="95" r="7" fill="#fffbe8"/><circle cx="300" cy="95" r="16" fill="#fffbe8" opacity=".18"/>'
            '<path d="M0 236 C90 228 160 240 240 232 S400 226 480 234 V270 H0Z" fill="#050913"/>'
            '<g fill="#b9c8ea" font-family="system-ui,sans-serif" font-size="15"><text x="22" y="258">'
            + S_T(lang, "W", "W") + '</text><text x="446" y="258">' + S_T(lang, "O", "E") + '</text></g></svg>')


def held_bild(e, w0, lang):
    """Bild zum Ereignis im Held: Meteore als SVG, sonst gerenderte Kugel (start_bilder.py)"""
    if e["typ"] == "met":
        return (f'<img class="held-bild" src="{w0}start/meteore.svg" width="400" height="400" alt="'
                + S_T(lang, "Illustration: Sternschnuppen am Nachthimmel", "Illustration: shooting stars in the night sky")
                + '" loading="lazy" decoding="async">')
    o = {"mercury": "merkur"}.get(str(e.get("objekt") or "").lower(), str(e.get("objekt") or "").lower())
    if e["typ"] == "fin":
        k = ("sonnenfinsternis" if str(e.get("art", "")).startswith("sofi") else
             "mond" if "penumbra" in str(e.get("art", "")) else "mond_rot")
    elif e["typ"] == "pla" and o in ("venus", "mars", "jupiter", "saturn", "merkur"):
        k = o
    else:
        k = "mond"
    alt = {"sonnenfinsternis": ("Illustration: Mond schiebt sich vor die Sonne", "Illustration: the Moon moving in front of the Sun"),
           "mond_rot": ("Illustration: der Mond im Erdschatten", "Illustration: the Moon in Earth's shadow")}.get(
        k, (f"Illustration: {titel_name(e, 'de')}", f"Illustration: {titel_name(e, 'en')}"))
    return (f'<img class="held-bild" src="{w0}start/kugel_{k}.webp" width="400" height="400" alt="{e_(S_T(lang, *alt))}" '
            f'loading="lazy" decoding="async">')


def held_satz(e, lang):
    """kurzer Lockruf zum Ereignis (ohne Fachbegriffe)"""
    o = kurz(ORT, lang)
    p = titel_name(e, lang).split()[0]
    if e["typ"] == "met":
        viel = (e.get("zhr") or 0) >= 80
        return S_T(lang, ("Viele Sternschnuppen möglich: " if viel else "Sternschnuppen möglich: ")
                   + "warm anziehen, nach oben schauen, kein Fernglas nötig.",
                   ("Plenty of shooting stars possible: " if viel else "Shooting stars possible: ")
                   + "dress warmly, look up, no binoculars needed.")
    if e["typ"] == "fin":
        if str(e.get("art", "")).startswith("sofi"):
            return S_T(lang, f"Der Mond schiebt sich vor die Sonne, zu sehen von {o}. Nur mit Finsternisbrille hinsehen!",
                       f"The Moon moves in front of the Sun, visible from {o}. Only look with eclipse glasses!")
        return S_T(lang, f"Der Mond taucht in den Erdschatten ein, zu sehen von {o} mit bloßem Auge.",
                   f"The Moon slips into Earth's shadow, visible from {o} with the naked eye.")
    if e["typ"] == "pla" and e.get("art") == "opposition":
        return S_T(lang, f"{p} steht der Sonne gegenüber: die ganze Nacht am Himmel und so hell wie sonst kaum im Jahr.",
                   f"{p} is opposite the Sun: up all night and about as bright as it gets all year.")
    if e["typ"] == "pla":
        return S_T(lang, f"{p} ist jetzt besonders gut zu sehen, ganz ohne Teleskop.",
                   f"{p} is especially easy to see now, no telescope needed.")
    return S_T(lang, "Ein schöner Anblick, schon mit bloßem Auge oder Fernglas.",
               "A fine sight, with the naked eye or binoculars.")


def held_kandidaten(repo):
    """naechste grosse Ereignisse des Standardorts mit eigener Seite (Rang >= 0,6), ab gestern: [(e, jahr, seitenpfad_de/en)]"""
    if repo is None:
        return []
    o = next((x for x in ORTE if x["id"] == STANDARD), ORTE[0])
    ab = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
    aus = []
    for y in jahre_von(repo / praefix(o)):
        q = repo / praefix(o) / y / "daten" / f"ereignisse_{o['id']}_{y}.json"
        if not q.exists() or int(y) < dt.date.today().year:
            continue
        K = json.loads(q.read_text(encoding="utf-8"))
        sl = seiten_slugs(K)
        for e in seiten_auswahl(K):
            b, en = ereignis_start_ende(e)
            if e["sicht"] == "nein" or e.get("rang", 0) < 0.6 or (en or b) < ab:
                continue
            aus.append((e, y, sl[e["id"]]))
        if len(aus) >= 6:
            break
    return sorted(aus, key=lambda x: x[0]["utc"])[:6]


def held(repo, tiefe, lang, pre):
    """Startseite oben: das naechste grosse Ereignis gross mit Bild, Countdown (start.js) und einem klaren Link.
    Alle Kandidaten stehen im HTML (nur der erste sichtbar); start.js zeigt den ersten, der noch nicht vorbei ist."""
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(ORT["tz"])
    except Exception:
        tz = dt.timezone.utc
    o = next((x for x in ORTE if x["id"] == STANDARD), ORTE[0])
    w0 = w(tiefe)
    arts = []
    for i, (e, y, sl) in enumerate(held_kandidaten(repo)):
        b, en = ereignis_start_ende(e)
        bis = en or (dt.datetime.fromisoformat(b.replace("Z", "+00:00")) + dt.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%MZ")
        if e.get("nacht"):                       # Abend der Beobachtungsnacht (Countdown zaehlt Naechte)
            tag = e["nacht"]
            wann = S_T(lang, f"Nacht {nacht_text(e, lang)}", f"Night of {nacht_text(e, lang)}")
        else:
            tag = e["ortszeit"][:10]
            wann = datum_lang(dt.date.fromisoformat(tag), lang)
        bz = e.get("beste_zeit") or e.get("sicht_von")
        chips = []
        if bz:
            t = dt.datetime.fromisoformat(bz.replace("Z", "+00:00")).astimezone(tz)
            m = round((t.hour * 60 + t.minute) / 10) * 10
            chips.append(("uhr", S_T(lang, f"Beste Zeit etwa {m // 60 % 24}:{m % 60:02d} Uhr",
                                     f"Best around {m // 60 % 24}:{m % 60:02d}")))
        if e["typ"] != "met" and e.get("richtung_" + lang):
            chips.append(("blick", S_T(lang, f"Blick nach {e['richtung_de']}", f"Look {e['richtung_en']}")))
        chips.append(("ausr", {"auge": S_T(lang, "Ohne Teleskop", "Naked eye"), "fernglas": S_T(lang, "Fernglas hilft", "Binoculars help"),
                               "filter": S_T(lang, "Nur mit Finsternisbrille", "Eclipse glasses only"),
                               "teleskop": S_T(lang, "Teleskop nötig", "Telescope needed")}.get(e.get("ausr"), "")))
        if e["typ"] == "met" and e.get("mond") is not None:
            chips.append(("mond", S_T(lang, "Mond stört kaum", "Moon hardly interferes") if e["mond"] < 0.35 else
                          S_T(lang, f"Mond {round(e['mond'] * 100)} % hell", f"Moon {round(e['mond'] * 100)} % lit")))
        url = w0 + seiten_pfad(y, sl, lang, praefix(o))
        name = titel_name(e, lang)
        if e["typ"] == "pla":
            name = kern_name(e, lang, "").strip()
        elif e["typ"] == "fin" and re.search(r"in \S+ partiell|partial from", e["titel_" + lang]):
            # lokale Erscheinung statt der globalen Art: „Totale Sonnenfinsternis, in Kiel partiell“
            name = S_T(lang, "Partielle " + ("Sonnenfinsternis" if str(e.get("art", "")).startswith("sofi") else "Mondfinsternis"),
                       "Partial " + ("solar" if str(e.get("art", "")).startswith("sofi") else "lunar") + " eclipse")
        extra = ""
        if e.get("objekt") == "GEM":
            extra = (f'<a href="{geteilt(tiefe, lang, "sonnensystem/")}#geminiden">'
                     + S_T(lang, "Animation: Woher die Geminiden kommen", "Animation: where the Geminids come from") + '</a>')
        arts.append(
            f'<article class="held-k" data-tag="{tag}"{" data-nacht" if e.get("nacht") else ""} data-bis="{e_(bis)}" data-name="{e_(name)}" data-wann="{e_(wann)}"'
            f'{" hidden" if i else ""}>'
            + (held_bild(e, w0, lang) if i else held_bild(e, w0, lang).replace('loading="lazy"', 'fetchpriority="high"'))
            + '<div class="held-text">'
            f'<p class="held-kicker"><span class="held-count">{e_(wann)}</span></p>'
            f'<h2><a href="{url}">{e_(name)} ' + S_T(lang, f"über {kurz(ORT, lang)}", f"over {kurz(ORT, lang)}") + '</a></h2>'
            f'<p class="held-wann">{e_(wann)} {y}</p><p class="held-satz">{e_(held_satz(e, lang))}</p>'
            '<ul class="held-chips">' + "".join(f'<li class="c-{k}">{e_(x)}</li>' for k, x in chips if x) + '</ul>'
            f'<p class="held-cta"><a class="knopf" href="{url}">'
            + S_T(lang, f"Zeiten und Tipps für {kurz(ORT, lang)}", f"Times and tips for {kurz(ORT, lang)}") + ' →</a>'
            + (f'<span class="held-extra">{extra}</span>' if extra else '') + '</p></div></article>')
    if not arts:
        return ""
    return (f'<section class="held" id="held" data-tz="{e_(o["tz"])}" aria-label="{S_T(lang, "Nächstes großes Ereignis", "Next major event")}">'
            + "".join(arts) + '<p class="held-danach" hidden></p></section>')


def entdecken(tiefe, lang):
    """Bildkacheln zu den interaktiven Seiten (echte Links im HTML, Bilder lazy)"""
    w0 = w(tiefe)
    bild = lambda n, alt: (f'<img src="{w0}start/{n}.webp" width="480" height="270" alt="{e_(alt)}" loading="lazy" '
                           'decoding="async">')
    k = [(geteilt(tiefe, lang, "heute/"), bild("kachel_heute", S_T(lang, "Galaxie M 81, DSS-Foto", "Galaxy M 81, DSS photo")),
          S_T(lang, "Was lohnt sich heute Nacht?", "What's worth seeing tonight?"),
          S_T(lang, "Planeten, Sternhaufen, Galaxien: die besten Ziele für Auge, Fernglas und Teleskop.",
              "Planets, clusters, galaxies: the best targets for eye, binoculars and telescope.")),
         (geteilt(tiefe, lang, "himmel/"), bild("kachel_himmel", S_T(lang, "Orionnebel M 42, DSS-Foto", "Orion Nebula M 42, DSS photo")),
          S_T(lang, "Himmelskarte mit echten Fotos", "Sky map with real photos"),
          S_T(lang, "Wo steht was? Jeder Ort, jede Zeit, mit Blick durchs Teleskop.",
              "What's where? Any place, any time, with a view through the telescope.")),
         (w0 + ("en/" if lang == "en" else "") + "wolken/",
          bild("kachel_wolken", S_T(lang, "Beispiel: Meteosat-Bild über Schleswig-Holstein vom 11. Dezember 2026",
                                    "Example: Meteosat image over Schleswig-Holstein, 11 December 2026"))
          + '<span class="kb-hinweis">' + S_T(lang, "Beispielbild", "Example") + '</span>',
          S_T(lang, "Kommen Wolken?", "Will it be cloudy?"),
          S_T(lang, "Aktuelles Satellitenbild über Norddeutschland, die letzten 3 Stunden als Film.",
              "Latest satellite image over northern Germany, the last 3 hours as a film.")),
         (w0 + "sat/" + ("en/" if lang == "en" else ""),
          f'<img src="{w0}start/kachel_sat_{lang}.svg" width="480" height="270" alt="'
          + S_T(lang, "Illustration: Bahn eines Satelliten über den Himmel", "Illustration: a satellite's path across the sky")
          + '" loading="lazy" decoding="async">',
          S_T(lang, "Wann fliegt die ISS über Kiel?", "When does the ISS pass over Kiel?"),
          S_T(lang, "Helle Überflüge von ISS und Satelliten mit Uhrzeit und Richtung.",
              "Bright passes of the ISS and satellites with time and direction.")),
         (geteilt(tiefe, lang, "sonnensystem/"),
          bild(f"kachel_sonnensystem_{lang}", S_T(lang, "Staubstrom der Geminiden im Sonnensystem-Explorer",
                                                   "Geminid dust stream in the Solar System explorer")),
          S_T(lang, "Sonnensystem in 3D", "Solar System in 3D"),
          S_T(lang, "Planeten, Monde und Meteorströme selbst drehen und vorspulen.",
              "Turn and fast-forward planets, moons and meteor streams yourself.")),
         (geteilt(tiefe, lang, "sonne/"), bild("kachel_sonne", S_T(lang, "Die Sonne (Illustration)", "The Sun (illustration)")),
          S_T(lang, "Sonne und Polarlicht", "Sun and aurora"),
          S_T(lang, "Sonnenflecken heute und ob Polarlicht über Norddeutschland möglich ist.",
              "Sunspots today and whether aurora is possible over northern Germany."))]
    return (f'<section class="entdecken" aria-labelledby="h-entdecken"><h2 id="h-entdecken">'
            + S_T(lang, "Selbst entdecken", "Explore") + '</h2><ul class="kacheln">'
            + "".join(f'<li><a href="{u}"><span class="kb">{b}</span><span class="kt"><b>{e_(t)}</b>'
                      f'<span>{e_(x)}</span></span></a></li>' for u, b, t, x in k) + '</ul></section>')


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
    heute_box = (f'<section class="heute flaeche nacht-start" id="heute" aria-labelledby="h-heute" hidden>'
                 f'<h2 id="h-heute">{S_T(lang, "Heute Nacht über " + kurz(ORT, lang), "Tonight over " + kurz(ORT, lang))} '
                 f'<small class="leise" style="font-weight:400;font-size:.85rem"></small></h2><div class="text"></div>'
                 f'<div class="leiste" aria-hidden="true"></div>'
                 f'<div class="achse" aria-hidden="true">{achse}</div><p class="hilfe leise">' + S_T(
                     lang, "Gelb Tag, blau Dämmerung, dunkelblau richtig dunkel; der helle Rahmen: Mond am Himmel.",
                     "Yellow day, blue twilight, dark blue truly dark; light frame: Moon in the sky.") + '</p></section>')
    inhalt = (f'<header class="kopf-start"><div class="innen">{kopfnav(t, lang, tiefe, "start", andere)}'
              f'<h1>{e_(t["titel"])}</h1><p><span lang="en">Year in the Sky</span> · '
              + S_T(lang, f"Was heute am Himmel über {kurz(ORT, lang)} los ist",
                    f"What's up in the sky over {kurz(ORT, lang)} tonight") + f'</p>'
              f'{ortwahl}</div></header><main id="inhalt">'
              + himmelsjahr.hinweis(sys.modules[__name__], repo, tiefe, lang)
              + held(repo, tiefe, lang, pre) + meldung.hinweis(sys.modules[__name__], tiefe, lang)
              + asteroiden.hinweis(sys.modules[__name__], tiefe, lang) + heute_box + heute_kachel(tiefe, lang)
              + entdecken(tiefe, lang) + geminiden_kachel(repo, tiefe, lang, pre) +
              f'<section class="naechste flaeche" id="naechste" aria-labelledby="h-naechste">'
              f'<h2 id="h-naechste" style="margin-top:0">{e_(t["naechste"])}</h2>'
              f'<ol id="naechste-liste" class="nurjs"></ol>'
              f'<p class="ohnejs">' + S_T(lang, "Die kommenden Ereignisse stehen auf den Jahresseiten.",
                                          "Upcoming events are listed on the year pages.") + '</p>'
              f'<p style="margin:.6rem 0 0;font-size:.92rem"><a id="naechste-alle" href="{pre}{j0}/'
              f'{"en/" if lang == "en" else ""}#ereignisse">{S_T(lang, f"Alle Ereignisse {j0} →", f"All events {j0} →")}'
              f'</a></p></section>'
              f'<section aria-labelledby="h-jahre" id="jahre"><h2 id="h-jahre">{t["jahre"]}</h2>'
              f'<div class="jahre">{links}</div>'
              f'<p style="font-size:.92rem;margin-top:.8rem"><a href="{geteilt(tiefe, lang, "himmel/")}">'
              + S_T(lang, "Himmel für einen beliebigen Ort und Zeitpunkt →", "Sky for any place and time →")
              + f'</a>{himmelsjahr.link(sys.modules[__name__], repo, tiefe, lang)}</p></section>{abo_kasten(lang, jahre)}' + news_kachel(tiefe, lang)
              + '</main>' + fusszeile(t, lang, tiefe))
    reg = ORT.get("region_" + lang) or ORT["name_" + lang]
    sp = f"{jahre[0]}–{jahre[-1]}" if jahre else ""
    titel = S_T(lang, f"Himmelsereignisse {j0} für {ORT['name_de']} und Norddeutschland – mit Uhrzeiten",
                f"Sky events {j0} for {ORT['name_en']} and northern Germany – with local times")
    beschr_start = S_T(lang, f"Das Himmelsjahr {j0}: Wann ist die nächste Finsternis, wann kommen die Perseiden? Himmelsereignisse {sp} für {reg} "
                             f"mit Zeiten für {ORT['name_de']}, Himmelsansicht, Karten, PDFs und Kalender-Abo.",
                       f"When is the next eclipse, when do the Perseids peak? Sky events {sp} for {reg} with times for "
                       f"{ORT['name_en']}, sky view, maps, PDFs and calendar subscription.")
    sat = w(tiefe) + ("sat/ueberfluege.json" if not OP else f"sat/{ORT['id']}/ueberfluege.json")
    cfg = {"wurzel": pre, "ort": ORT["id"], "ortname": ORT["name_" + lang], "tz": ORT["tz"],
           "jahre": [int(y) for y in jahre], "sat": sat, "satseite": w(tiefe) + "sat/" + ("en/" if lang == "en" else ""),
           # Beobachtungswetter vom Wyse (gleicher Ordner wie die Ueberfluege), Link auf den Block in /sat/
           "wetter": sat.replace("ueberfluege.json", "wetter.json"),
           "wetterseite": sat.replace("ueberfluege.json", "") + ("en/" if lang == "en" else "") + "#sat-wetter"}
    if 53.0 <= ORT["lat"] <= 55.9 and 7.4 <= ORT["lon"] <= 14.2:      # Ort im Ausschnitt des Wolkenbilds (wolken.js BOX)
        cfg["wolkenseite"] = w(tiefe) + ("en/" if lang == "en" else "") + "wolken/"
    return seite(titel, lang, inhalt, t, tiefe, kopf_meta(beschr_start, OP, f"{OP}en/", lang, jsonld={
                     "@context": "https://schema.org", "@type": "WebSite", "name": "Year in the Sky",
                     "url": BASIS + OP + ("en/" if lang == "en" else ""), "inLanguage": lang,
                     "description": beschr_start}),
                 f"<script>YIS.startseite({json.dumps(cfg, ensure_ascii=False)});</script>\n" + news_js(tiefe)
                 + f'\n<script src="{w(tiefe)}start/start.js?v={START_V["start.js"]}"></script>',
                 news_css(tiefe) + f'<link rel="stylesheet" href="{w(tiefe)}start/start.css?v={START_V["start.css"]}">\n')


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


def geminiden_kachel(repo, tiefe, lang, pre):
    """Startseite: Hinweis auf die Geminiden-Animation im Sonnensystem-Explorer, vom 1. bis 20. Dezember
    (beim Bau gesetzt; ein kleines Skript blendet ihn nach dem 20. aus, falls die Seite nicht neu gebaut wird)"""
    heute = dt.date.today()
    if heute.month != 12 or heute.day > 20:
        return ""
    g = geminiden_info(repo, lang, OP).get(str(heute.year))
    if not g:
        return ""
    ss = geteilt(tiefe, lang, "sonnensystem/") + "#geminiden"
    seite = (f' · <a href="{pre}{g["seite"][len(OP):]}">' + S_T(lang, f"Beobachtungstipps für {ORT['name_de']} →",
                                                               f"Viewing tips for {ORT['name_en']} →") + '</a>') if g["seite"] else ""
    nacht = S_T(lang, f"in der Nacht {g['nacht']}", f"on the night of {g['nacht']}") if g["nacht"] else ""
    return (f'<section class="flaeche gem-start" id="gem-start" aria-labelledby="h-gem-start">'
            f'<h2 id="h-gem-start" style="margin-top:0">' + S_T(lang, "Geminiden: So zieht die Erde durch den Strom",
                                                                 "Geminids: how the Earth passes through the stream") + '</h2>'
            '<p style="margin:.3rem 0">' + S_T(
                lang, f"Die Geminiden haben {nacht} ihr Maximum. Der Sonnensystem-Explorer zeigt als Animation, wie die "
                      "Erde durch den Staubstrom des Asteroiden 3200 Phaethon zieht.",
                f"The Geminids peak {nacht}. An animation in the Solar System explorer shows the Earth passing through "
                "the dust stream of the asteroid 3200 Phaethon.") + '</p>'
            f'<p style="margin:.4rem 0 0;font-size:.92rem"><a href="{ss}"><b>' + S_T(lang, "Animation ansehen →", "Watch the animation →")
            + f'</b></a>{seite}</p></section>'
            f'<script>if(Date.now()>Date.UTC({heute.year},11,21))document.getElementById("gem-start").hidden=true</script>')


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
    t = T["de" if lang == "de" else "en"]
    tiefe = 1 if lang == "de" else 2
    andere = vier_pfade("himmel")
    inhalt = (f'<header><div class="innen">{kopfnav(t, lang, tiefe, "himmel", andere, op="")}'
              f'<h1>{S_T(lang, "Himmel für Ort und Zeit", "Sky for place and time")}</h1><p>' + S_T(
                  lang, "Ort suchen (über 300 Städte, Sternwarten und Dark-Sky-Orte weltweit) oder Breite und Länge "
                        "eingeben; die Uhrzeit ist die Ortszeit dort, mit Sommerzeit. Ziehen verschiebt, Strg + Mausrad, "
                        "zwei Finger oder + / − zoomen, Doppelklick setzt zurück. Die Adresse enthält Ort und Zeit "
                        "und lässt sich teilen.",
                  "Search a place (over 300 cities, observatories and dark-sky sites worldwide) or enter latitude and "
                  "longitude; the time is the local time there, including daylight saving. Drag to pan, Ctrl + scroll, "
                  "pinch or + / − to zoom, double click resets. The address holds place and time and can be shared.") + '</p>'
              + S_T(lang, '<p>Helle Satelliten-Überflüge der nächsten Tage: <a href="{sat}">Satelliten</a>'
                          ' · <a href="{heute}">Was lohnt sich heute Nacht?</a>'
                          ' · <a href="{welt}">Ort auf dem Globus wählen</a></p>',
                    '<p>Bright satellite passes over the next days: <a href="{sat}">Satellites</a>'
                    ' · <a href="{heute}">What’s worth observing tonight?</a>'
                    ' · <a href="{welt}">Pick a place on the globe</a></p>')
              .replace("{sat}", vier_welt(lang, tiefe) + "#sat" if lang in WEITERE else sat_url(tiefe, lang))
              .replace("{heute}", w(tiefe) + vier_pfade("heute")[lang]).replace("{welt}", vier_welt(lang, tiefe))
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
    paket = (f"\n  {{ const p = await hol(W + 'welt/himmel_{lang}.json?v=' + YISTX.paket); if (p) {{ H.sprachpaket('{lang}', p); YISTX.orte = p.orte; }} }}"
             if lang in WEITERE else "")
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
  opt.sprache = '{lang}';{paket}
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
    kz = MENUE_CSS + vier_js(lang) + f'<link rel="stylesheet" href="{w(tiefe)}himmel/himmelansicht.css?v={hv["himmel.css"]}">\n'
    return seite(S_T(lang, "Himmel für Ort und Zeit | Year in the Sky", "Sky for place and time | Year in the Sky"),
                 lang, inhalt, t, tiefe,
                 kopf_meta(S_T(lang, "Himmelsansicht mit freiem Standort und Zeit.", "Sky view for any location and time."),
                           "himmel/", "en/himmel/", lang, pfade=andere), js, kz)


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
                     "Antwort, Fehlercode oder unlesbare Daten. Solange kein aktueller Server-Stand vorliegt, prüft Ihr "
                     "Browser die Quellen, die diese Seite im Browser lädt, beim Öffnen selbst; das prüft nur, ob die "
                     "Quelle antwortet und wann sie zuletzt geändert wurde, nicht die Daten selbst.",
               "A monitor on the server that also computes /sat/ sends one lightweight request to every external "
               "data source every 30 minutes and records the response, response time, whether the data can be "
               "read, and how old the data are. Green: responding. Yellow: slow, stale data or age unclear. "
               "Red: no answer, an error code or unreadable data. As long as there is no current server status, your "
               "browser checks the sources this site loads in the browser itself when you open this page; this only "
               "checks whether the source answers and when it was last updated, not the data themselves.")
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
                f"für Hobby-Astronomen.</p><p>Verantwortlich: Prof. Thomas Rinder, {haw}.</p>"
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
                "vor einer Beobachtung zu prüfen. Diese Seite setzt keine Cookies. "
                + ZAEHLER_DE +
                "Sie liegt bei GitHub Pages. Erst wenn Sie eine Karte laden, werden Kartenkacheln von "
                "tile.openstreetmap.org abgerufen, das dabei wie jeder Webserver die IP-Adresse sieht. Die Seite "
                "/sat/ holt außerdem den Sonnenwind jede Minute direkt bei services.swpc.noaa.gov (NOAA, USA); "
                "auch dieser Server sieht dabei die IP-Adresse. Beim Öffnen der Seite Neues lädt der Browser die "
                "Meldungen und Vorschaubilder direkt von nasa.gov, esahubble.org und esawebb.org; diese Server "
                "sehen dabei ebenfalls die IP-Adresse. Die Seite Sonne lädt die Sonnenbilder direkt von "
                "sdo.gsfc.nasa.gov und die Fleckengruppen von services.swpc.noaa.gov (beide NASA/NOAA, USA), "
                "alle 15 Minuten neu; „Meinen Standort nutzen“ bleibt im Browser und wird nicht übertragen. Auf der "
                "Seite Weltweit fragt der Browser das Beobachtungswetter erst auf Knopfdruck direkt bei open-meteo.com "
                "ab und überträgt dabei die IP-Adresse und die auf 0,1° gerundeten Koordinaten des gewählten Orts; "
                "Open-Meteo speichert Protokolle bis zu 90 Tage. „Kleinere Orte suchen“ schickt auf Knopfdruck den "
                "Suchtext an geocoding-api.open-meteo.com. „Ort 30 Tage merken“ legt den Ort nur im eigenen "
                "Browser ab (localStorage), „Gemerkten Ort löschen“ entfernt ihn. Wer einen Ort wählt, behält ihn auf "
                "allen Seiten: Ort und Sprachwahl liegen dafür bis zum Schließen des Tabs im eigenen Browser "
                "(sessionStorage). Das Polarlichtoval auf dem Globus lädt der Browser erst nach dem Einschalten direkt "
                "von services.swpc.noaa.gov (NOAA, USA), das dabei die IP-Adresse sieht. Solange "
                "der Server-Monitor keinen aktuellen Stand liefert, prüft der Browser beim Öffnen dieses Impressums "
                "die oben als „dieser Seite (im Browser)“ markierten Quellen mit je einer kleinen Anfrage; auch "
                "diese Server sehen dabei die IP-Adresse.</p>")
    else:
        text = (f"<h2>Legal notice</h2><p>Year in the Sky is a private, non-commercial project for amateur "
                f"astronomers.</p><p>Responsible: Prof. Thomas Rinder, {haw}.</p>"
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
                "before observing. This site sets no cookies. "
                + ZAEHLER_EN +
                "It is hosted on GitHub Pages. Only when you load a map are tiles fetched from tile.openstreetmap.org, which, like any web "
                "server, sees your IP address. The /sat/ page also fetches the solar wind every minute directly from "
                "services.swpc.noaa.gov (NOAA, USA); that server sees your IP address as well. When you open the "
                "News page, your browser loads the news items and preview images directly from nasa.gov, "
                "esahubble.org and esawebb.org; these servers see your IP address as well. The Sun page loads the "
                "solar images directly from sdo.gsfc.nasa.gov and the sunspot groups from services.swpc.noaa.gov "
                "(both NASA/NOAA, USA), refreshed every 15 minutes; “Use my location” stays in the browser and is "
                "not transmitted. On the Worldwide page your browser requests the observing weather directly from "
                "open-meteo.com, only when you press the button, and sends your IP address and the coordinates of the "
                "chosen place rounded to 0.1°; Open-Meteo keeps logs for up to 90 days. “Search smaller places” "
                "sends the search text to geocoding-api.open-meteo.com, only when you press it. Remembering a place for 30 "
                "days stores it only in your own browser (localStorage), and you can delete it there at any time. "
                "A place you choose applies to all pages: place and language are kept in your own browser "
                "(sessionStorage) until you close the tab. The aurora oval on the globe is loaded directly from "
                "services.swpc.noaa.gov (NOAA, USA) only after you switch it on; that server sees your IP address. "
                "As long as the server monitor has no current status, opening this legal notice "
                "makes your browser send one small request to each source marked “this site (in your browser)” "
                "above; these servers see your IP address as well.</p>")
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
              f'</div></header><main id="inhalt">{meldung.hinweis(sys.modules[__name__], tiefe, lang, start=False)}{asteroiden.hinweis(sys.modules[__name__], tiefe, lang)}<p class="news-intro">{e_(intro)}</p>'
              f'<div id="news" class="news" aria-live="polite"><noscript><p>'
              + S_T(lang, "Die Meldungen werden mit JavaScript geladen. Direkt bei den Quellen: ",
                    "The news is loaded with JavaScript. Directly at the sources: ") + links + '.</p></noscript></div>'
              f'<p class="news-quellen">{S_T(lang, "Quellen", "Sources")}: {links}. '
              + S_T(lang, "Bilder von NASA meist gemeinfrei; ESA/Hubble und ESA/Webb unter CC BY 4.0.",
                    "NASA images mostly public domain; ESA/Hubble and ESA/Webb under CC BY 4.0.")
              + '</p><p class="news-quellen">'
              + S_T(lang, "Neue Asteroiden und mögliche Einschläge besprechen Fachleute und Amateure in der ",
                    "Professionals and amateurs discuss new asteroids and possible impacts on the ")
              + '<a href="https://groups.io/g/mpml">Minor Planet Mailing List (MPML)</a>'
              + S_T(lang, ", auf Englisch und öffentlich lesbar.", ", which anyone can read.")
              + '</p></main>' + fusszeile(t, lang, tiefe))
    meta = kopf_meta(S_T(lang, "Aktuelle Meldungen aus Astronomie und Raumfahrt von NASA und ESA.",
                         "Current astronomy and spaceflight news from NASA and ESA."), "news/", "en/news/", lang)
    kz = f'<link rel="stylesheet" href="{w(tiefe)}news/news.css?v={NEWS_V["news.css"]}">\n'
    js = f'<script src="{w(tiefe)}news/news.js?v={NEWS_V["news.js"]}"></script>'
    return seite(f"{titel} | Year in the Sky", lang, inhalt, t, tiefe, meta, js, kz)


HEUTE_V = {n: hashlib.md5((HIER / n).read_bytes()).hexdigest()[:8] if (HIER / n).exists() else "0"
           for n in ("heute.js", "heute.css")}


def naechste_seiten(repo, lang, tiefe):
    """Liste aller Ereignisseiten des Standardorts, die von hier zu sehen sind (alle Jahre); ein kleines Skript zeigt
    nur die naechsten vier, die noch nicht vorbei sind (data-bis). '' ohne Kataloge."""
    if repo is None:
        return ""
    o = next((x for x in ORTE if x["id"] == STANDARD), ORTE[0])
    eintraege = []
    for y in jahre_von(repo / praefix(o)):
        q = repo / praefix(o) / y / "daten" / f"ereignisse_{o['id']}_{y}.json"
        if not q.exists():
            continue
        K = json.loads(q.read_text(encoding="utf-8"))
        sl = seiten_slugs(K)
        for e in seiten_auswahl(K):
            if e["sicht"] == "nein":
                continue
            b, en = ereignis_start_ende(e)
            t = dt.datetime.fromisoformat(e["ortszeit"])
            wann = f"{nacht_text(e, lang)} {y}" if e.get("nacht") else f"{tag_text(t, lang)} {y}"
            eintraege.append((e["utc"], en or b, wann, kern_name(e, lang, y),
                              w(tiefe) + seiten_pfad(y, sl[e["id"]], lang, praefix(o))))
    if not eintraege:
        return ""
    li = "".join(f'<li data-bis="{e_(bis)}"{" hidden" if i >= 4 else ""}><span class="leise">{e_(wann)}</span> '
                 f'<a href="{u}">{e_(name)}</a></li>'
                 for i, (_, bis, wann, name, u) in enumerate(sorted(eintraege)))
    return (f'<section aria-labelledby="h-gross"><h2 id="h-gross">'
            + S_T(lang, "Die nächsten großen Ereignisse", "The next major events") + '</h2>'
            f'<ul id="gross-liste" style="list-style:none;padding:0">{li}</ul>'
            '<script>(function(){var n=0,j=Date.now();document.querySelectorAll("#gross-liste li").forEach(function(l){'
            'var v=Date.parse(l.dataset.bis)<j;l.hidden=v||n>=4;if(!v)n++;});})();</script></section>')


def heuteseite(lang, repo=None):
    """/heute/ und /en/heute/: Was lohnt sich heute Nacht? (heute.js rechnet im Browser mit himmelansicht.js);
    darunter die naechsten Ereignisse mit eigener Seite (naechste_seiten, braucht repo)"""
    t = T["de" if lang == "de" else "en"]
    tiefe = 1 if lang == "de" else 2
    andere = vier_pfade("heute")
    titel = S_T(lang, "Was lohnt sich heute Nacht?", "What's worth observing tonight?")
    intro = S_T(lang, "Mond, Planeten, Messier-Objekte und helle Doppelsterne für die kommende Nacht, sortiert nach "
                      "Zeitfenster in der Dunkelheit, Mond, Gerät und (für Kiel) Wolkenvorhersage. Ein Klick öffnet "
                      "das Ziel zur besten Zeit in der Himmelskarte, mit dem Gesichtsfeld des Geräts.",
                "The Moon, planets, Messier objects and bright double stars for the coming night, ranked by time "
                "window in darkness, the Moon, your device and (for Kiel) the cloud forecast. A click opens the "
                "target at its best time in the sky map, with the device's field of view.")
    if lang in WEITERE:                            # Wolkenbild und Ereignisseiten gibt es nur deutsch und englisch: weiter zur Weltseite
        mehr = (f'<p><a href="{vier_welt(lang, tiefe)}">'
                + S_T(lang, "", "Weather, satellites and the dates of the year for your place") + (" ←" if lang == "ar" else " →") + '</a></p>')
    else:
        mehr = (f'<p><a href="{"../" * tiefe + ("en/" if lang == "en" else "") + "wolken/"}">'
                + S_T(lang, "Wolken im Satellitenbild: wo war es eben noch klar?",
                      "Clouds in the satellite image: where was it clear a moment ago?") + ' →</a></p>'
                + naechste_seiten(repo, lang, tiefe))
    inhalt = (f'<header><div class="innen">{kopfnav(t, lang, tiefe, "", andere, op="")}<h1>{e_(titel)}</h1>'
              f'<p>{e_(intro)}</p></div></header><main id="inhalt"><div id="heute-app">'
              f'<noscript><p>' + S_T(lang, "Die Liste wird im Browser mit JavaScript berechnet.",
                                     "The list is computed in the browser with JavaScript.") + '</p></noscript>'
              f'</div>{mehr}<p class="leise">' + S_T(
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
                         "stars with their best time, for your place and device."), "heute/", "en/heute/", lang, pfade=andere)
    kz = MENUE_CSS + vier_js(lang, vier_schluessel("heute") if lang in WEITERE else None) + f'<link rel="stylesheet" href="{w(tiefe)}heute/heute.css?v={HEUTE_V["heute.css"]}">\n'
    js = (f'<script src="{w(tiefe)}himmel/himmelansicht.js?v={hjs}"></script>\n'
          f'<script src="{w(tiefe)}heute/heute.js?v={HEUTE_V["heute.js"]}"></script>\n'
          f'<script>Heute.seite(document.getElementById("heute-app"), {{wurzel: "{w(tiefe)}", sprache: "{lang}"}});'
          f'</script>')
    kopf = "Sternenhimmel heute in Kiel: Was lohnt sich heute Nacht?" if lang == "de" else titel
    return seite(f"{kopf} | Year in the Sky", lang, inhalt, t, tiefe, meta, js, kz)


SONNE_V = {n: hashlib.md5((HIER / n).read_bytes()).hexdigest()[:8] if (HIER / n).exists() else "0"
           for n in ("sonne.js", "sonne.css", "sonne_ephem.js")}


def sonnenseite(lang):
    """/sonne/ und /en/sonne/: SDO/HMI-Weissbild mit P, B0, L0 (sonne_ephem.js), NOAA-Gruppen, Relativzahl, Archiv"""
    t = T["de" if lang == "de" else "en"]
    tiefe = 1 if lang == "de" else 2
    andere = vier_pfade("sonne")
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
              f'<div id="sonne" data-archiv="{w(tiefe)}sat/sonne-archiv/"><noscript><p>'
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
                         "orientation for your own telescope."), "sonne/", "en/sonne/", lang, pfade=andere)
    kz = MENUE_CSS + vier_js(lang, vier_schluessel("sonne") if lang in WEITERE else None) + f'<link rel="stylesheet" href="{w(tiefe)}sonne/sonne.css?v={SONNE_V["sonne.css"]}">\n'
    js = (f'<script src="{w(tiefe)}sonne/sonne_ephem.js?v={SONNE_V["sonne_ephem.js"]}"></script>\n'
          f'<script src="{w(tiefe)}sonne/sonne.js?v={SONNE_V["sonne.js"]}"></script>')
    return seite(f"{titel} | Year in the Sky", lang, inhalt, t, tiefe, meta, js, kz)


WOLKEN_V = {n: hashlib.md5((HIER / n).read_bytes()).hexdigest()[:8] if (HIER / n).exists() else "0"
            for n in ("wolken.js", "wolken.css")}


def wolkenseite(lang):
    """/wolken/ und /en/wolken/: Meteosat-Wolkenbild über Norddeutschland, im Browser aus dem EUMETView-WMS
    (wolken.js); neuestes Bild mindestens 60 min alt (EUMETSAT-Lizenz, siehe wolken.js)"""
    t = T[lang]
    tiefe = 2 if lang == "en" else 1
    andere = "../../wolken/" if lang == "en" else "../en/wolken/"
    titel = S_T(lang, "Wolken heute Nacht: Satellitenbild für Kiel und Norddeutschland",
                "Clouds tonight: satellite image for Kiel and northern Germany")
    intro = S_T(lang, "Wo war es eben noch klar, und wohin ziehen die Wolken? Das Wolkenbild des Wettersatelliten "
                      "Meteosat über Schleswig-Holstein, Hamburg, Dänemark und Mecklenburg, mit Zeitraffer der letzten "
                      "drei Stunden. Tags in Farbe, nachts mit Eis- und Wasserwolken getrennt. Das neueste Bild ist gut "
                      "eine Stunde alt (Lizenzbedingung von EUMETSAT).",
                "Where was it clear a moment ago, and where are the clouds heading? The cloud image of the Meteosat "
                "weather satellite over Schleswig-Holstein, Hamburg, Denmark and Mecklenburg, with a time-lapse of "
                "the last three hours. In colour by day; at night ice and water clouds are shown apart. The latest "
                "image is just over an hour old (EUMETSAT licence condition).")
    sat = sat_url(tiefe, lang)
    heute = "../" * tiefe + ("en/" if lang == "en" else "") + "heute/"
    weiter = S_T(lang, f'Wie geht es weiter? Die <a href="{sat}#sat-wetter">Vorhersage für die nächsten Nächte</a> '
                       f'(Wolken in drei Schichten, Seeing, Transparenz) und <a href="{heute}">was sich heute Nacht '
                       f'lohnt</a>.',
                 f'What next? The <a href="{sat}#sat-wetter">forecast for the coming nights</a> (clouds in three '
                 f'layers, seeing, transparency) and <a href="{heute}">what is worth observing tonight</a>.')
    erkl = S_T(lang, [
        ("Farbbild bei Nacht", "Nachts sieht Meteosat kein Licht, nur Wärmestrahlung. Das Farbbild (GeoColour) zeigt "
         "daraus Eiswolken weißlich und Wasserwolken bläulich; Wasserwolken sind meist tief, dazu gehört auch Nebel. "
         "Die Wolken liegen halb durchsichtig über einer festen Nachtkarte der NASA mit den Lichtern der Städte. "
         "Diese Lichter sind immer gleich und kein Zeichen für klaren Himmel. Wo weder Weiß noch Blau liegt und das "
         "Bild dunkel bleibt, ist es meist wolkenfrei; dünne oder unauffällige Wolken können aber fehlen."),
        ("Farbbild am Tag", "Wolken sind weiß, Land grün bis braun, Wasser dunkel. Schnee sieht ähnlich aus wie "
         "Wolken, bewegt sich im Zeitraffer aber nicht."),
        ("Infrarot", "Das Bild im Wärmekanal (10,5 µm) zeigt die Temperatur der Oberfläche, die der Satellit sieht. Warme "
         "Flächen sind grau, je kälter, desto heller; kalte, dichte hohe Wolken sind farbig hervorgehoben (violett "
         "und blau, noch kälter magenta, die kältesten gelb bis grün, etwa Gewittertürme). Dünne "
         "Schleierwolken lassen Wärme vom Boden durch und erscheinen nur als schwacher grauer Hauch. Tiefe Wolken "
         "und Nebel sind fast so warm wie der Boden und heben sich kaum ab; für sie ist das Farbbild besser."),
        ("Zeitraffer", "Er zeigt, woher die Wolken kommen und wie schnell sie ziehen. Weil das neueste Bild gut eine "
         "Stunde alt ist, lohnt der Blick auf die Zugrichtung: Ein Feld, das in drei Stunden 100 km weit gezogen "
         "ist, ist jetzt schon etwa 30 km weiter."),
        ("Wie fein ist das Bild?", "Meteosat steht 36 000 km hoch über dem Äquator bei 0° Länge und sieht "
         "Norddeutschland schräg von Süden (gut 60° vom Lot). Ein Messpunkt des Infrarotkanals, der unter dem "
         "Satelliten 1 km groß ist, deckt hier am Boden grob 1 km in Ost-West- und 2,3 km in Nord-Süd-Richtung ab. "
         "Kleine Wolkenlücken und schmale Nebelbänke sieht man deshalb nicht; das Bild taugt zur regionalen "
         "Übersicht, nicht für den Himmel über einem einzelnen Ort."),
        ("Warum gut eine Stunde alt?", "EUMETSAT gibt Meteosat-Daten für die freie Nutzung erst ab einer Stunde "
         "nach der Aufnahme frei; jüngere Bilder öffentlich zu zeigen braucht eine kostenpflichtige Lizenz. Das "
         "neueste Bild hier ist deshalb mindestens 65 Minuten alt, bei Verzögerungen bei EUMETSAT auch älter."),
    ], [
        ("Colour image at night", "At night Meteosat sees no light, only thermal radiation. From it the colour image "
         "(GeoColour) shows ice clouds whitish and water clouds bluish; water clouds are mostly low, and fog is one "
         "of them. The clouds lie semi-transparently over a fixed NASA night map with the city lights. These lights "
         "never change and are no sign of clear sky. Where there is neither white nor blue and the image stays dark, "
         "it is mostly cloud-free, but thin or inconspicuous clouds can be missed."),
        ("Colour image by day", "Clouds are white, land is green to brown, water is dark. Snow looks similar to "
         "cloud but does not move in the time-lapse."),
        ("Infrared", "The image in the thermal channel (10.5 µm) shows the temperature of the surface the satellite sees. "
         "Warm areas are grey, the colder the brighter; cold, dense high clouds are highlighted in colour (violet and "
         "blue, colder still magenta, the coldest yellow to green, such as thunderstorm towers). Thin veils of cloud "
         "let warmth from the ground through and show only as a faint grey haze. Low cloud and fog are nearly as "
         "warm as the ground and barely stand out; the colour image is better for them."),
        ("Time-lapse", "It shows where the clouds come from and how fast they move. As the latest image is just over "
         "an hour old, watch the direction: a field that moved 100 km in three hours is already about 30 km further "
         "on now."),
        ("How detailed is the image?", "Meteosat is 36,000 km above the equator at 0° longitude and sees northern "
         "Germany obliquely from the south (just over 60° from the vertical). A sample of the infrared channel that "
         "is 1 km across below the satellite covers roughly 1 km east–west and 2.3 km north–south on the ground "
         "here. Small gaps in the clouds and narrow fog banks therefore do not show; the image is a regional "
         "overview, not the sky above a single spot."),
        ("Why just over an hour old?", "EUMETSAT releases Meteosat data for free use only from one hour after they "
         "were taken; showing more recent images publicly requires a paid licence. The latest image here is "
         "therefore at least 65 minutes old, and older if EUMETSAT is delayed."),
    ])
    dl = "".join(f"<dt>{e_(a)}</dt><dd>{e_(b)}</dd>" for a, b in erkl)
    quellen = S_T(
        lang, 'Daten: Meteosat-Kanäle aus dem Kartendienst <a href="https://view.eumetsat.int/">EUMETView</a> von '
              'EUMETSAT (GeoColour-RGB und IR 10,5 µm), genutzt nach der <a href="https://user.eumetsat.int/resources/'
              'user-guides/data-registration-and-licensing">EUMETSAT Data Policy</a>; die Nachtkarte im GeoColour-Bild '
              'ist NASA Black Marble. Dein Browser lädt die Bilder direkt von view.eumetsat.int, das dabei deine '
              'IP-Adresse sieht. Ohne Gewähr.',
        'Data: Meteosat channels from the EUMETSAT map service <a href="https://view.eumetsat.int/">EUMETView</a> '
        '(GeoColour RGB and IR 10.5 µm), used under the <a href="https://user.eumetsat.int/resources/user-guides/'
        'data-registration-and-licensing">EUMETSAT Data Policy</a>; the night map in the GeoColour image is NASA '
        'Black Marble. Your browser loads the images directly from view.eumetsat.int, which sees your IP address. '
        'No warranty.')
    inhalt = (f'<header><div class="innen">{kopfnav(t, lang, tiefe, "", andere, op="")}<h1>{e_(titel)}</h1>'
              f'<p>{e_(intro)}</p></div></header><main id="inhalt">'
              f'<div id="wolken"><noscript><p>'
              + S_T(lang, "Das Satellitenbild wird mit JavaScript geladen. Direkt bei EUMETSAT: ",
                    "The satellite image is loaded with JavaScript. Directly at EUMETSAT: ")
              + '<a href="https://view.eumetsat.int/">EUMETView</a>.</p></noscript></div>'
              f'<p>{weiter}</p>'
              f'<h2>{S_T(lang, "So liest man das Bild", "How to read the image")}</h2>'
              f'<dl class="wolken-erkl">{dl}</dl>'
              f'<p class="wolken-quelle">{quellen}</p></main>' + fusszeile(t, lang, tiefe))
    meta = kopf_meta(S_T(lang, "Wolken heute Nacht über Kiel, Hamburg und Schleswig-Holstein: aktuelles "
                               "Meteosat-Satellitenbild mit Zeitraffer der letzten 3 Stunden, Tag und Nacht.",
                         "Clouds tonight over Kiel, Hamburg and Schleswig-Holstein: current Meteosat satellite "
                         "image with a time-lapse of the last 3 hours, day and night."), "wolken/", "en/wolken/", lang)
    kz = f'<link rel="stylesheet" href="{w(tiefe)}wolken/wolken.css?v={WOLKEN_V["wolken.css"]}">\n'
    js = (f'<script src="{w(tiefe)}wolken/wolken.js?v={WOLKEN_V["wolken.js"]}"></script>\n'
          f'<script>Wolken.seite(document.getElementById("wolken"), {{sprache: "{lang}"}});</script>')
    return seite(f"{titel} | Year in the Sky", lang, inhalt, t, tiefe, meta, js, kz)


def wolken_dateien(repo):
    """/wolken/ und /en/wolken/ samt JS und CSS nach repo"""
    (repo / "wolken").mkdir(parents=True, exist_ok=True)
    for n in ("wolken.js", "wolken.css"):
        shutil.copy2(HIER / n, repo / "wolken" / n)
    for lang, ordner in (("de", repo / "wolken"), ("en", repo / "en" / "wolken")):
        schreibe_text(ordner / "index.html", wolkenseite(lang))


# ---------- Sonnensystem-Explorer /sonnensystem/ und /en/sonnensystem/ ----------
SS = HIER / "sonnensystem"                                   # JS-Buendel, CSS, Texturen (Quelltext in SS/src)
SS_DATEN = HIER.parent.parent / "data" / "sonnensystem"      # tools/sonnensystem/sonnensystem.py <ordner>
SS_DATEIEN = ("sonnensystem.js", "sonnensystem.css")
SS_V = {n: hashlib.md5((SS / n).read_bytes()).hexdigest()[:8] if (SS / n).exists() else "0" for n in SS_DATEIEN}


def ss_daten(repo=None):
    """(missionen, koerper) aus data/sonnensystem, sonst aus dem schon veroeffentlichten Stand im Klon"""
    for q in (SS_DATEN, repo / "sonnensystem" / "daten" if repo else None):
        if q and (q / "missionen.json").exists() and (q / "koerper.json").exists():
            return (json.loads((q / "missionen.json").read_text(encoding="utf-8")),
                    json.loads((q / "koerper.json").read_text(encoding="utf-8")), q)
    return None, None, None


def geminiden_info(repo, lang, op=""):
    """Geminiden-Maximum je Jahr aus den Ereignisdateien des Orts (fuer Explorer-Animation und Startseiten-Hinweis):
    {jahr: {utc, zhr, rate, text, nacht, seite}}; seite ab Repo-Wurzel, leer wenn es keine Ereignisseite gibt"""
    aus = {}
    if not repo:
        return aus
    oid = ORT["id"] if op else STANDARD
    for ordner in sorted((repo / op).glob("20[0-9][0-9]")) if (repo / op).exists() else []:
        j = ordner.name
        q = ordner / "daten" / f"ereignisse_{oid}_{j}.json"
        if not q.exists():
            continue
        try:
            e = next((x for x in json.loads(q.read_text(encoding="utf-8"))["ereignisse"] if x.get("id") == "met-gem"), None)
        except (ValueError, KeyError):
            continue
        if not e:
            continue
        seite = f"{op}{j}/" + ("en/geminids/" if lang == "en" else "geminiden/")
        aus[j] = {"utc": e["utc"], "zhr": e.get("zhr"), "rate": e.get("rate_ort"), "text": e.get("text_" + lang, ""),
                  "nacht": nacht_lang(e, lang) if e.get("nacht") else "", "seite": seite if (repo / seite).exists() else ""}
    return aus


def vier_datum(d, lang):
    """Datum in einer weiteren Sprache; im Browser schreibt app.js es ohnehin neu"""
    mon = ueb(lang)["monate"]
    return mon["muster"].format(t=d.day, m=mon["namen"][d.month - 1], j=d.year)


def sonnensystemseite(lang, repo=None, ereignisse=None):
    """3D-Explorer (Three.js) mit Tabelle der Missionen (beim Bau gerechnet, im Browser laufend neu) und Fragen"""
    sys.path.insert(0, str(HIER.parent / "tools" / "sonnensystem"))
    import stand
    t = T["de" if lang == "de" else "en"]
    tiefe = 1 if lang == "de" else 2
    andere = vier_pfade("sonnensystem")
    MD, KD, q = ss_daten(repo)
    de_en = "de" if lang == "de" else "en"
    jetzt = dt.datetime.now(dt.timezone.utc)
    ab = stand.abstaende(MD, KD, jetzt) if MD else {}
    datum = (vier_datum(jetzt, lang) if lang in WEITERE else f"{jetzt.day}. {MON['de'][jetzt.month - 1]} {jetzt.year}" if lang == "de"
             else f"{jetzt.day} {MON['en'][jetzt.month - 1]} {jetzt.year}")
    dv = hashlib.md5(b"".join((q / n).read_bytes() for n in ("missionen.json", "koerper.json"))).hexdigest()[:8] if q else "0"
    titel = S_T(lang, "Sonnensystem 3D: Planeten, Monde und Raumsonden live", "Solar System 3D: planets, moons and spacecraft live")
    intro = S_T(lang, "Fliegen Sie durch das Sonnensystem: Planeten mit Texturen und Schatten, große Monde, Zwergplaneten, "
                      "Asteroiden und Kometen auf ihren Bahnen, dazu die aktuelle Position und Flugbahn von James Webb, "
                      "Parker Solar Probe, Juno, Europa Clipper, Voyager und weiteren Raumsonden. Alles aus frei "
                      "verfügbaren Daten von NASA/JPL.",
                "Fly through the Solar System: textured planets with real shadows, large moons, dwarf planets, asteroids "
                "and comets on their orbits, plus the current position and trajectory of James Webb, Parker Solar Probe, "
                "Juno, Europa Clipper, Voyager and other spacecraft. All from freely available NASA/JPL data.")
    hilfe = S_T(lang, "Ziehen dreht die Ansicht, Mausrad oder zwei Finger zoomen. Ein Klick auf einen Namen fliegt hin, "
                      "„Durchflug“ startet eine Reise von der Sonne bis zu Voyager 1. Unten läuft die Zeit: ⏪ und ⏩ "
                      "ändern das Tempo (auch rückwärts), der Regler springt zwischen 1977 und 2045. Unter „Ebenen“ lassen "
                      "sich Bahnen, Namen, Objektgruppen und das Koordinatensystem ausblenden. Das Gitter ist heliozentrisch-"
                      "ekliptikal: Die Ringe zeigen den Abstand zur Sonne in Astronomischen Einheiten (1 AE = 149,6 Mio. km), "
                      "die Strahlen die ekliptikale Länge in 30°-Schritten, gezählt ab dem Frühlingspunkt (♈\ufe0e, 0°). Die Längen sind von der Sonne aus gemessen: Um den 22./23. September "
                      "steht die Erde auf der 0°-Linie, weil wir die Sonne dann bei 180° sehen. Im März sehen wir die Sonne "
                      "im Frühlingspunkt, und die Erde steht bei 180°. In der Objektliste zeigt „Geminiden“, wie die Erde Mitte "
                      "Dezember durch den Staubstrom des Asteroiden Phaethon zieht (Link: #geminiden).",
                "Drag to turn the view, use the mouse wheel or two fingers to zoom. Click a name to fly there; "
                "“Fly-through” takes you on a journey from the Sun to Voyager 1. Time runs at the bottom: ⏪ and ⏩ "
                "change the speed (backwards too), the slider jumps between 1977 and 2045. “Layers” hides orbits, "
                "labels, groups of objects and the coordinate system. The grid is heliocentric ecliptic: the rings show the "
                "distance from the Sun in astronomical units (1 au = 149.6 million km), the spokes ecliptic longitude in "
                "30° steps, counted from the vernal equinox (♈\ufe0e, 0°). Longitudes are measured from the Sun: around "
                "22/23 September the Earth sits on the 0° line, because we then see the Sun at 180°. In March we see the "
                "Sun in the vernal equinox, and the Earth is at 180°. In the object list, “Geminids” shows how the Earth passes "
                "through the dust stream of the asteroid Phaethon in mid-December (link: #geminiden).")
    abst = lambda au: stand.text(au, lang, None if lang in ("de", "en") else lambda en: S_T(lang, None, en))
    zeilen = []
    for m in (MD or {}).get("missionen", []):
        a = ab.get(m["id"])
        e, s_ = (abst(a[0]), abst(a[1])) if a else (S_T(lang, "keine Bahndaten", "no trajectory data"),) * 2
        art = S_T(lang, "Weltraumteleskop", "Space telescope") if m["art"] == "teleskop" else S_T(lang, "Raumsonde", "Spacecraft")
        zeilen.append(f'<tr data-id="{m["id"]}"><th scope="row"><a href="#{m["id"]}">{e_(m["name"])}</a>'
                      f'<span class="art">{art}</span></th><td class="erde">{e}</td><td class="sonne">{s_}</td></tr>')
    tabelle = (f'<table class="ss-tabelle" id="ss-tabelle"><thead><tr><th scope="col">{S_T(lang, "Mission", "Mission")}</th>'
               f'<th scope="col">{S_T(lang, "Abstand zur Erde", "Distance from Earth")}</th>'
               f'<th scope="col">{S_T(lang, "Abstand zur Sonne", "Distance from the Sun")}</th></tr></thead>'
               f'<tbody>{"".join(zeilen)}</tbody></table>')
    w_ = lambda i, k: abst(ab[i][k]) if ab.get(i) else "–"
    licht = lambda i: (f"{ab[i][1] * stand.AU_KM / 299792.458 / 3600:.1f}".replace(".", "," if lang in ("de", "es", "fr", "pt", "ru") else ".")
                       if ab.get(i) else "–")
    fragen = S_T(lang, [
        ("Wo ist das James-Webb-Teleskop jetzt?",
         "JWST umkreist den Lagrange-Punkt L2 auf einer großen Halobahn, rund 1,5 Millionen km von der Erde entfernt "
         "auf der Nachtseite. Am {datum} betrug der Abstand zur Erde {jwst}. Die Bahn läuft mit der Erde "
         "einmal im Jahr um die Sonne. <a href=\"#jwst\">JWST im Explorer anfliegen</a>."),
        ("Wo ist Voyager 1 jetzt?",
         "Voyager 1 ist das fernste von Menschen gebaute Objekt: am {datum} {voyager1} von der Sonne entfernt. "
         "Ein Funksignal braucht dafür rund {licht} Stunden. <a href=\"#voyager1\">Voyager 1 anfliegen</a>."),
        ("Wie nah kommt Parker Solar Probe der Sonne?",
         "Im sonnennächsten Punkt knapp 7 Millionen km vom Sonnenmittelpunkt, alle 88 Tage. Dort ist sie fast 200 km/s "
         "schnell. Im Explorer zeigt das Infofeld die Geschwindigkeit, mit ⏩ lässt sich ein Umlauf im Zeitraffer "
         "verfolgen. <a href=\"#parker\">Parker Solar Probe anfliegen</a>."),
        ("Wie sind die Sonden ausgerichtet?",
         "Nach den festen Betriebsregeln der Missionen, nicht nach gemessenen Lagedaten: Sonnenschild bzw. Hitzeschild "
         "zeigen zur Sonne (JWST, Euclid, SOHO, Parker Solar Probe, Solar Orbiter), die Solarflügel von Europa Clipper, "
         "JUICE, Psyche, Lucy, Hera und OSIRIS-APEX ebenfalls; Voyager, New Horizons und Juno richten ihre große "
         "Antenne auf die Erde. ISS, Tiangong, Hubble und die BlueBird-Satelliten fliegen erdorientiert in Flugrichtung. "
         "Die Modelle sind vereinfacht und stark vergrößert, damit man sie sieht."),
        ("Welche Schatten sind zu sehen?",
         "Die Sonne beleuchtet alle Körper; Tag- und Nachtseite stimmen also zum gewählten Zeitpunkt. Dazu kommen "
         "Finsternisschatten mit Halbschatten: Die großen Monde werfen ihre Schatten auf Jupiter, Saturn wirft seinen "
         "Schatten auf die Ringe und die Ringe auf Saturn, der Erdmond wird bei einer Mondfinsternis rot."),
        ("Wie genau sind die Positionen?",
         "Die Bahnen der Raumsonden stammen aus JPL Horizons, für die Zukunft aus den geplanten Flugbahnen; "
         "Kursänderungen kommen mit der nächsten Aktualisierung hinzu. Die Planeten laufen auf Keplerbahnen nach "
         "Standish (JPL), auf Bogenminuten genau. Monde, Asteroiden und Kometen folgen ungestörten Keplerbahnen aus "
         "aktuellen Bahnelementen; über Jahre weichen sie deshalb ab. Für Beobachtungen am Himmel ist die "
         "<a href=\"../himmel/\">Himmelsansicht</a> genauer."),
    ], [
        ("Where is the James Webb Space Telescope now?",
         "JWST orbits the Lagrange point L2 on a large halo orbit, about 1.5 million km from Earth on the night side. "
         "On {datum} it was {jwst} from Earth. The orbit travels around the Sun with Earth once a year. "
         "<a href=\"#jwst\">Fly to JWST in the explorer</a>."),
        ("Where is Voyager 1 now?",
         "Voyager 1 is the most distant human-made object: on {datum} it was {voyager1} from the Sun. A radio "
         "signal takes about {licht} hours to cover that distance. <a href=\"#voyager1\">Fly to Voyager 1</a>."),
        ("How close does Parker Solar Probe get to the Sun?",
         "At its closest, just under 7 million km from the centre of the Sun, every 88 days, at almost 200 km/s. In the "
         "explorer the info box shows its speed; use ⏩ to follow an orbit in time-lapse. "
         "<a href=\"#parker\">Fly to Parker Solar Probe</a>."),
        ("How are the spacecraft oriented?",
         "By the fixed operating rules of each mission, not by measured attitude data: the sunshield or heat shield "
         "faces the Sun (JWST, Euclid, SOHO, Parker Solar Probe, Solar Orbiter), as do the solar arrays of Europa "
         "Clipper, JUICE, Psyche, Lucy, Hera and OSIRIS-APEX; Voyager, New Horizons and Juno point their large antenna "
         "at Earth. ISS, Tiangong, Hubble and the BlueBird satellites fly Earth-pointing along their direction of "
         "travel. The models are simplified and greatly enlarged so that they can be seen."),
        ("Which shadows can I see?",
         "The Sun lights every body, so day and night sides match the chosen moment. On top of that there are eclipse "
         "shadows with penumbra: the large moons cast their shadows on Jupiter, Saturn casts its shadow on the rings "
         "and the rings on Saturn, and the Moon turns red during a lunar eclipse."),
        ("How accurate are the positions?",
         "Spacecraft trajectories come from JPL Horizons, for the future from the planned trajectories; course "
         "corrections arrive with the next update. Planets follow Keplerian orbits after Standish (JPL), accurate to "
         "arcminutes. Moons, asteroids and comets follow unperturbed Keplerian orbits from current elements, so they "
         "drift over the years. For observing the sky, the <a href=\"../himmel/\">sky view</a> is more precise."),
    ])
    werte = {"datum": datum, "jwst": w_("jwst", 0), "voyager1": w_("voyager1", 1), "licht": licht("voyager1")}
    fragen = [(f, re.sub(r"\{(\w+)\}", lambda x: werte[x[1]], a)) for f, a in fragen]
    faq = "".join(f"<h3>{e_(f)}</h3><p>{a}</p>" for f, a in fragen)
    quellen = S_T(
        lang,
        'Bahnen der Raumsonden, Monde und Planetenelemente: <a href="https://ssd.jpl.nasa.gov/horizons/">NASA/JPL '
        'Horizons</a> und <a href="https://ssd.jpl.nasa.gov/planets/approx_pos.html">Approximate Positions of the '
        'Planets</a> (E. M. Standish); Zwergplaneten, Asteroiden, Kometen und die Punktwolken von Hauptgürtel, '
        'Trojanern und Kuipergürtel: <a href="https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html">JPL Small-Body '
        'Database</a>. Daten von NASA/JPL, frei nutzbar. Texturen: <a href="https://www.solarsystemscope.com/textures/">'
        'Solar System Scope</a>, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>, verkleinert; '
        'diese beruhen auf Aufnahmen von NASA-Missionen. Pol und Drehung der Körper nach IAU/WGCCRE. '
        'Erdsatelliten: Bahnelemente von <a href="https://celestrak.org/">CelesTrak</a>, täglich über /sat/, gerechnet mit '
        '<a href="https://github.com/shashwatak/satellite-js">satellite.js</a> (SGP4, MIT-Lizenz). '
        'Darstellung mit <a href="https://threejs.org/">three.js</a> (MIT-Lizenz). Die Sondenmodelle sind eigene, '
        'vereinfachte Nachbildungen. Datenstand der Bahnen: <span class="ss-datenstand">'
        + (e_(MD["erzeugt"][:10]) if MD else "–") + '</span>. Ohne Gewähr.',
        'Trajectories of spacecraft, moons and planetary elements: <a href="https://ssd.jpl.nasa.gov/horizons/">'
        'NASA/JPL Horizons</a> and <a href="https://ssd.jpl.nasa.gov/planets/approx_pos.html">Approximate Positions of '
        'the Planets</a> (E. M. Standish); dwarf planets, asteroids, comets and the point clouds of the main belt, '
        'Trojans and Kuiper belt: <a href="https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html">JPL Small-Body Database</a>. '
        'Data by NASA/JPL, free to use. Textures: <a href="https://www.solarsystemscope.com/textures/">Solar System '
        'Scope</a>, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>, downscaled; they are based on '
        'NASA mission imagery. Body poles and rotation after IAU/WGCCRE. Earth satellites: orbital elements from '
        '<a href="https://celestrak.org/">CelesTrak</a>, daily via /sat/, computed with <a href="https://github.com/'
        'shashwatak/satellite-js">satellite.js</a> (SGP4, MIT licence). Rendering with <a href="https://threejs.org/">'
        'three.js</a> (MIT licence). The spacecraft models are our own simplified replicas. Trajectory data as of: '
        '<span class="ss-datenstand">' + (e_(MD["erzeugt"][:10]) if MD else "–") + '</span>. No warranty.')
    noscript = S_T(lang, "Die 3D-Ansicht braucht JavaScript und WebGL. Die Tabelle unten nennt die Positionen trotzdem.",
                   "The 3D view needs JavaScript and WebGL. The table below still lists the positions.")
    inhalt = (f'<header><div class="innen">{kopfnav(t, lang, tiefe, "sonnensystem", andere, op="")}<h1>{e_(titel)}</h1>'
              f'<p>{e_(intro)}</p></div></header><main id="inhalt">'
              f'<div id="ss" class="ss" data-lang="{lang}" data-basis="{w(tiefe)}sonnensystem/" '
              f'data-sat="{w(tiefe)}sat/sonnensystem/" data-satbahnen="{w(tiefe)}sat/bahnen.json" data-v="{dv}" data-wurzel="{w(tiefe)}" data-gem="{e_(json.dumps(geminiden_info(ereignisse or repo, de_en), ensure_ascii=False))}"><noscript><p>{noscript}</p></noscript></div>'
              f'<p class="leise">{e_(hilfe)}</p>'
              f'<h2>{S_T(lang, "Wo sind die Raumsonden gerade?", "Where are the spacecraft right now?")}</h2>'
              f'<p class="leise">{S_T(lang, "Stand", "As of")}: <time id="ss-stand">{datum}</time>. '
              f'{S_T(lang, "Ein Klick auf den Namen fliegt im Explorer hin.", "Click a name to fly there in the explorer.")}</p>'
              f'{tabelle}<section class="ss-faq"><h2>{S_T(lang, "Fragen und Antworten", "Questions and answers")}</h2>{faq}</section>'
              f'<h2>{S_T(lang, "Quellen", "Sources")}</h2><p class="ss-quellen">{quellen}</p></main>' + fusszeile(t, lang, tiefe))
    beschr = S_T(lang, "Sonnensystem 3D live: Wo ist JWST jetzt? Position und Flugbahn von James Webb, Parker Solar Probe, "
                       "Voyager, Juno, Europa Clipper und mehr, dazu Planeten, Monde, Asteroiden und Kometen mit Texturen.",
                 "Solar System 3D live: where is JWST now? Position and trajectory of James Webb, Parker Solar Probe, "
                 "Voyager, Juno, Europa Clipper and more, plus planets, moons, asteroids and comets with textures.")
    meta = kopf_meta(beschr, "sonnensystem/", "en/sonnensystem/", lang, pfade=andere)
    kz = MENUE_CSS + vier_js(lang, vier_schluessel("sonnensystem") if lang in WEITERE else None) + f'<link rel="stylesheet" href="{w(tiefe)}sonnensystem/sonnensystem.css?v={SS_V["sonnensystem.css"]}">\n'
    js = f'<script type="module" src="{w(tiefe)}sonnensystem/sonnensystem.js?v={SS_V["sonnensystem.js"]}"></script>'
    return seite(f"{titel} | Year in the Sky", lang, inhalt, t, tiefe, meta, js, kz)


def sonnensystem_dateien(repo, ereignisse=None):
    """Buendel, CSS, Texturen und Daten nach /sonnensystem/, Seiten nach /sonnensystem/ und /en/sonnensystem/"""
    z = repo / "sonnensystem"
    (z / "tex").mkdir(parents=True, exist_ok=True)
    (z / "daten").mkdir(exist_ok=True)
    for n in SS_DATEIEN:
        shutil.copy2(SS / n, z / n)
    for p in (SS / "tex").iterdir():
        shutil.copy2(p, z / "tex" / p.name)
    if (SS_DATEN / "missionen.json").exists():
        for n in ("missionen.json", "koerper.json"):
            shutil.copy2(SS_DATEN / n, z / "daten" / n)
    for lang, ordner in (("de", z), ("en", repo / "en" / "sonnensystem")):
        schreibe_text(ordner / "index.html", sonnensystemseite(lang, repo, ereignisse))


KERN_JAHRE = ("2026", "2027", "2028")


def sitemap(repo):
    """sitemap.xml mit allen Seiten aller gebauten Orte (DE/EN als Sprachfassungen) und robots.txt"""
    # alle index.html der Seite (Jahre, Orte, Monde, Ereignisseiten, gemeinsame Seiten), ohne noindex-Seiten
    # (z. B. /<J>/interaktiv/); Sprachpaar: die englische Fassung hat ein Pfadstueck "en/" mehr
    # lastmod: nur aendern, wenn sich der Inhalt einer Seite wirklich aendert (Pruefsumme ohne Versionsangaben ?v=...);
    # Stand in sitemap_lastmod.json neben diesem Skript (im Build-Repo, ueberlebt den Neubau des Pages-Repos)
    heute = dt.date.today().isoformat()
    stand_datei = HIER / "sitemap_lastmod.json"
    stand = json.loads(stand_datei.read_text(encoding="utf-8")) if stand_datei.exists() else {}
    neu_stand, lastmod, welt = {}, {}, {}
    pfade = set()
    for p in repo.rglob("index.html"):
        rel = p.parent.relative_to(repo).as_posix()
        if rel.split("/")[0] in (".git", "leaflet", "mock", "sat"):
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        if re.search(r'<meta name="robots" content="[^"]*noindex', text[:6000]):
            continue
        pf = "" if rel == "." else rel + "/"
        pfade.add(pf)
        # der Menuepunkt „Weltweit“ (31.12.2026) zaehlt nicht als Aenderung, sonst waeren alle Seiten „neu“
        glatt = re.sub(r'<a href="[^"]*(?:welt|world)/">(?:Weltweit|Worldwide)</a>', "", re.sub(r"\?v=[0-9a-zA-Z_.-]+", "", text))
        h = hashlib.sha1(glatt.encode("utf-8")).hexdigest()[:16]
        if text.count('<link rel="alternate" hreflang="') > 3 or rel == "welt" or rel.startswith(("en/world", "es/", "fr/", "pt/", "ru/", "zh/", "ja/", "hi/", "ar/")):      # Weltseiten: Sprachfassungen aus dem Seitenkopf
            welt[pf] = re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', text)
        alt = stand.get(pf)
        lastmod[pf] = alt[1] if alt and alt[0] == h else heute
        neu_stand[pf] = [h, lastmod[pf]]
    stand_datei.write_text(json.dumps(neu_stand, ensure_ascii=False, indent=0, sort_keys=True) + "\n",
                           encoding="utf-8", newline="\n")
    pfade -= set(welt)
    de_zu_en = {}
    for p in pfade:
        if p == "en/" or p.startswith("en/") or "/en/" in "/" + p:
            teile = p.split("/")
            i = teile.index("en")
            de_zu_en["/".join(teile[:i] + teile[i + 1:])] = p
    sortkey = lambda p: (p.count("/"), p)
    z = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for de_ in sorted((p for p in pfade if p not in de_zu_en.values()), key=sortkey):
        en_ = de_zu_en.get(de_)
        for eigen in (de_, en_) if en_ in pfade else (de_,):
            alt = (f'<xhtml:link rel="alternate" hreflang="de" href="{BASIS}{de_}"/>'
                   f'<xhtml:link rel="alternate" hreflang="en" href="{BASIS}{en_}"/>'
                   f'<xhtml:link rel="alternate" hreflang="x-default" href="{BASIS}{de_}"/>') if en_ in pfade else ""
            z.append(f"<url><loc>{BASIS}{eigen}</loc><lastmod>{lastmod[eigen]}</lastmod>{alt}</url>")
    for p in sorted(set(de_zu_en.values()) - {de_zu_en.get(d) for d in pfade}, key=sortkey):
        z.append(f"<url><loc>{BASIS}{p}</loc><lastmod>{lastmod[p]}</lastmod></url>")      # en ohne deutsche Fassung
    for p in sorted(welt, key=sortkey):
        alt = "".join(f'<xhtml:link rel="alternate" hreflang="{k}" href="{u}"/>' for k, u in welt[p])
        z.append(f"<url><loc>{BASIS}{p}</loc><lastmod>{lastmod[p]}</lastmod>{alt}</url>")
    z.append("</urlset>")
    (repo / "sitemap.xml").write_text("\n".join(z) + "\n", encoding="utf-8", newline="\n")
    # kleine Sitemap mit dem Kern (Startseiten, Werkzeuge, Jahre und Ereignisseiten KERN_JAHRE), damit Google dort anfaengt
    kern = [x for x in z[2:-1] if re.match(r"<url><loc>" + re.escape(BASIS) + r"(?!\d{4}/|[a-z]{2}/\d{4}/|[^<]*orte/)", x)
            and not any(f"<loc>{BASIS}{p}<" in x for p in welt)
            or re.match(r"<url><loc>" + re.escape(BASIS) + "(" + "|".join(KERN_JAHRE) + r")/(?!(en/)?monde/)", x)
            or re.match(r"<url><loc>" + re.escape(BASIS) + r"(en/)?(heute|himmel|sonne|sonnensystem|welt|world)/<", x)]
    (repo / "sitemap-kern.xml").write_text("\n".join(z[:2] + kern + ["</urlset>"]) + "\n", encoding="utf-8", newline="\n")
    (repo / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASIS}sitemap-kern.xml\nSitemap: {BASIS}sitemap.xml\n", encoding="utf-8",
                                     newline="\n")
    # IndexNow (Bing, Seznam, Yandex u. a.): oeffentlicher Schluessel als Datei im Wurzelverzeichnis;
    # tools/indexnow.py meldet damit die Adressen aus sitemap.xml
    (repo / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY + "\n", encoding="utf-8", newline="\n")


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
    # Ereignisseiten /<J>/<slug>/ und /<J>/en/<slug>/ (alte vorher entfernen: Ordner mit SEITEN_MARKE, dazu der
    # fruehere Ordner ereignis/); Jahresseite und Listeneintraege verlinken sie ueber SEITEN
    global SEITEN, ORTE_NORD, WELTORTE
    auswahl = seiten_auswahl(K) if K else []
    SEITEN = seiten_slugs(K) if K else {}
    # Zuordnung Ereignis -> Seite fuer andere Werkzeuge (Himmelsbot): daten/seiten_<ort>_<J>.json
    if K:
        schreibe_text(ZIEL / "daten" / f"seiten_{oid}_{j}.json", json.dumps(
            {"v": 1, "jahr": int(j), "ort": oid,
             "seiten": {i: {"de": BASIS + seiten_pfad(j, s, "de"), "en": BASIS + seiten_pfad(j, s, "en")}
                        for i, s in SEITEN.items()}}, ensure_ascii=False, indent=1) + "\n")
    wq = HIER.parent.parent / "data" / "himmel" / "weltorte.json"
    WELTORTE = json.loads(wq.read_text(encoding="utf-8"))["orte"] if wq.exists() else []
    global ZONENPUNKTE
    zq = HIER.parent.parent / "data" / "himmel" / "zonenpunkte.json"
    ZONENPUNKTE = json.loads(zq.read_text(encoding="utf-8")) if zq.exists() else {}
    # Zeiten weiterer Orte (tools/ereignisse/orte_nord.py): neben dem Katalog, sonst die schon veroeffentlichte Datei
    nq = eq / f"orte_nord_{oid}_{j}.json"
    ORTE_NORD = {}
    if nq.exists():
        shutil.copy2(nq, ZIEL / "daten" / nq.name)
    nq = ZIEL / "daten" / nq.name
    if nq.exists():
        ORTE_NORD = json.loads(nq.read_text(encoding="utf-8"))["ereignisse"]
    global MONDZEITEN
    MONDZEITEN = []
    for q in (ZIEL / "daten").glob(f"WEB_*_{j}.json"):
        m0, m = dt.datetime(int(j), 1, 1, tzinfo=dt.timezone.utc), json.loads(q.read_text(encoding="utf-8"))["mond"]
        MONDZEITEN = sorted((m0 + dt.timedelta(minutes=x), k) for k in ("auf", "unter") for x in m[k] if x is not None)
    andere_k = {}
    for y in jahre:
        q = repo / OP / y / "daten" / f"ereignisse_{oid}_{y}.json"
        if y != j and q.exists():
            andere_k[y] = seiten_slugs(json.loads(q.read_text(encoding="utf-8")))
    for lang in ("de", "en"):
        basis = ZIEL / ("en" if lang == "en" else "")
        if (basis / "ereignis").exists():
            shutil.rmtree(basis / "ereignis")
        for d in basis.iterdir():
            x = d / "index.html"
            if d.is_dir() and d.name not in SLUG_FREI and x.exists() and SEITEN_MARKE in x.read_text(encoding="utf-8")[:3000]:
                shutil.rmtree(d)
        for e in auswahl:
            aj = [(y, andere_k[y][e["id"]]) for y in sorted(andere_k) if e["typ"] in ("met", "pla") and e["id"] in andere_k[y]
                  and e["art"] in ("maximum", "opposition")]
            schreibe_text(basis / SEITEN[e["id"]][0 if lang == "de" else 1] / "index.html",
                          ereignisseite(e, j, lang, dateien, karten, aj, jahre, K["ereignisse"]))
    schreibe_text(ZIEL / "index.html", jahresseite(j, "de", dateien, karten, site, K, heute, jahre))
    site_en = a.site or o.get("lang_en") or o["name_en"]
    schreibe_text(ZIEL / "en" / "index.html", jahresseite(j, "en", dateien, karten, site_en, K, heute, jahre))
    # gemeinsame Dateien
    schreibe_text(repo / "stil.css", CSS.strip() + "\n")
    schreibe_text(repo / "seite.js", SEITE_JS)
    schreibe_text(repo / "ort.js", ORT_JS)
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
    start_dateien(repo)                            # /start/: start.css, start.js, Vorschaubilder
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
        schreibe_text(ordner / "index.html", heuteseite(lang, repo))
    (repo / "sonne").mkdir(exist_ok=True)
    for n in ("sonne.js", "sonne.css", "sonne_ephem.js"):
        shutil.copy2(HIER / n, repo / "sonne" / n)
    for lang, ordner in (("de", repo / "sonne"), ("en", repo / "en" / "sonne")):
        schreibe_text(ordner / "index.html", sonnenseite(lang))
    wolken_dateien(repo)
    meldung.dateien(sys.modules[__name__], repo)       # /news/asteroid-c4755c1/
    asteroiden.dateien(sys.modules[__name__], repo)    # /asteroiden/
    himmelsjahr.dateien(sys.modules[__name__], repo)   # /himmelsjahr-2027/ (nur wenn das Jahr 2027 gebaut ist)
    if (SS / "sonnensystem.js").exists():
        sonnensystem_dateien(repo)
    sys.modules.setdefault("make_site", sys.modules[__name__])      # make_welt benutzt dieses Modul mit gesetztem Ort
    import make_welt
    make_welt.welt_dateien(repo, repo)             # /welt/, /en/world/, /es/mundo/, /fr/monde-entier/ und Stadtseiten
    (repo / ".nojekyll").write_text("", encoding="utf-8")
    if OG.exists():                                # Vorschaubilder 1200x630 (og_bilder.py)
        shutil.copytree(OG, repo / "og", dirs_exist_ok=True)
    kalender_feeds(repo)
    sitemap(repo)
    print(f"{ZIEL}: Ort {oid}, {len(dateien)} Dateien, {len(karten)} Karten, "
          f"{len(K['ereignisse']) if K else 0} Ereignisse, Himmelsansicht {sorted(jh) or '-'}, "
          f"Orte mit Seiten {[x['id'] for x in gebaut]}")


if __name__ == "__main__":
    main()
