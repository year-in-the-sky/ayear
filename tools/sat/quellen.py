#!/usr/bin/env python3
"""Quellen-Monitor: prüft alle externen Datenquellen von Year in the Sky.

Je Quelle eine leichte Anfrage (HEAD oder kleiner GET). Erfasst werden
Statuscode, Antwortzeit, Lesbarkeit (JSON/XML/Bild) und, wo es einen
Zeitstempel gibt, das Alter der Daten. Ergebnis: quellen-status.json.

Ampel je Quelle:
  gruen  liefert
  gelb   langsam (> LANGSAM_MS) oder Daten älter als die Grenze der Quelle
  rot    keine Antwort, Fehlercode oder unlesbar ("rot_seit" hält den
         ersten Fehlschlag fest, "letzt_ok" den letzten Erfolg)

Nur Standardbibliothek, läuft im sat-Container und lokal.
Aufruf: python3 quellen.py [AUSGABE.json]   (Standard: /daten/aus/quellen-status.json)
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

UA = "year-in-the-sky-quellenmonitor/1.0 (+https://year-in-the-sky.github.io/impressum/)"
TIMEOUT = 20
LANGSAM_MS = 5000
MAX_BYTES = 2_000_000

SWPC = "https://services.swpc.noaa.gov"
OM_PARAM = "latitude=53.55&longitude=9.99&hourly=cloud_cover&forecast_days=1"


def _iso(s):
    s = str(s).strip().replace(" ", "T")
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    d = datetime.fromisoformat(s)
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d


def zeit_zeilen_letzte(spalte):
    """SWPC-Produkte: Liste von Listen, erste Zeile ist Kopf."""
    def f(daten):
        kopf = daten[0]
        i = kopf.index(spalte)
        return max(_iso(z[i]) for z in daten[1:] if z[i])
    return f


def zeit_objekte_letzte(feld):
    def f(daten):
        if isinstance(daten, dict):
            daten = [daten]
        return max(_iso(o[feld]) for o in daten if o.get(feld))
    return f


def zeit_gfz(daten):
    return _iso(daten["datetime"][-1])


def zeit_rss(wurzel):
    """Neuester Eintrag im RSS-Feed (pubDate)."""
    zeiten = []
    for el in wurzel.iter("pubDate"):
        try:
            zeiten.append(parsedate_to_datetime(el.text.strip()))
        except Exception:
            pass
    return max(zeiten) if zeiten else None


def zeit_horizons(daten):
    if "signature" not in daten or daten.get("error") or "Mars" not in daten.get("result", ""):
        raise ValueError("Horizons liefert keine Objektdaten")
    return None


def zeit_openmeteo(daten):
    if not daten.get("hourly", {}).get("cloud_cover"):
        raise ValueError("keine Wolkendaten")
    return None


def gfz_url():
    jetzt = datetime.now(timezone.utc)
    a = (jetzt - timedelta(hours=6)).strftime("%Y-%m-%dT%H:00:00Z")
    e = jetzt.strftime("%Y-%m-%dT%H:%M:00Z")
    return f"https://kp.gfz.de/app/json/?start={a}&end={e}&index=Hp30"


# gruppe: seite = lädt der Browser live, wyse = rechnet der sat-Container,
# bau = Jahresbau (Ephemeriden, Kometen)
# art: json | xml | bild | kopf (nur HEAD, Alter aus Last-Modified)
# gelb_min: Daten älter als so viele Minuten -> gelb
QUELLEN = [
    dict(id="swpc-rtsw-mag", name="NOAA SWPC Echtzeit-Sonnenwind (Magnetfeld)",
         name_en="NOAA SWPC real-time solar wind (magnetic field)",
         url=SWPC + "/json/rtsw/rtsw_mag_1m.json", art="kopf", gelb_min=15, gruppe="seite"),
    dict(id="swpc-rtsw-wind", name="NOAA SWPC Echtzeit-Sonnenwind (Plasma)",
         name_en="NOAA SWPC real-time solar wind (plasma)",
         url=SWPC + "/json/rtsw/rtsw_wind_1m.json", art="kopf", gelb_min=15, gruppe="seite"),
    dict(id="swpc-propagiert", name="NOAA SWPC Sonnenwind an der Erde (propagiert)",
         name_en="NOAA SWPC solar wind propagated to Earth",
         url=SWPC + "/products/geospace/propagated-solar-wind-1-hour.json", art="json",
         zeit=zeit_zeilen_letzte("time_tag"), gelb_min=30, gruppe="wyse"),
    dict(id="swpc-wind-kurz", name="NOAA SWPC Sonnenwind-Kurzfassung",
         name_en="NOAA SWPC solar wind summary",
         url=SWPC + "/products/summary/solar-wind-speed.json", art="json",
         zeit=zeit_objekte_letzte("time_tag"), gelb_min=15, gruppe="seite"),
    dict(id="swpc-kp-vorhersage", name="NOAA SWPC Kp-Vorhersage",
         name_en="NOAA SWPC Kp forecast",
         url=SWPC + "/products/noaa-planetary-k-index-forecast.json", art="json",
         gruppe="wyse"),
    dict(id="swpc-ovation", name="NOAA SWPC OVATION-Polarlichtoval",
         name_en="NOAA SWPC OVATION aurora oval",
         url=SWPC + "/json/ovation_aurora_latest.json", art="kopf", gelb_min=30, gruppe="wyse"),
    dict(id="swpc-regionen", name="NOAA SWPC Sonnenflecken-Regionen",
         name_en="NOAA SWPC solar regions",
         url=SWPC + "/json/solar_regions.json", art="json",
         zeit=zeit_objekte_letzte("observed_date"), gelb_min=2 * 1440, gruppe="seite"),
    dict(id="gfz-hp30", name="GFZ Potsdam Hp30-Index",
         name_en="GFZ Potsdam Hp30 index",
         url=gfz_url, art="json", zeit=zeit_gfz, gelb_min=150, gruppe="wyse"),
    dict(id="sdo-bild", name="NASA SDO Sonnenbild (HMI)",
         name_en="NASA SDO solar image (HMI)",
         url="https://sdo.gsfc.nasa.gov/assets/img/latest/latest_1024_HMIIF.jpg",
         art="kopf", gelb_min=180, gruppe="seite"),
    dict(id="nasa-news", name="NASA News-Feed", name_en="NASA news feed",
         url="https://www.nasa.gov/news-release/feed/", art="xml", zeit=zeit_rss,
         gruppe="seite"),
    dict(id="esahubble-news", name="ESA/Hubble News-Feed", name_en="ESA/Hubble news feed",
         url="https://esahubble.org/news/feed/", art="xml", zeit=zeit_rss, gruppe="seite"),
    dict(id="esawebb-news", name="ESA/Webb News-Feed", name_en="ESA/Webb news feed",
         url="https://esawebb.org/news/feed/", art="xml", zeit=zeit_rss, gruppe="seite"),
    dict(id="cds-hips2fits", name="CDS hips2fits (DSS-Himmelsbilder)",
         name_en="CDS hips2fits (DSS sky images)",
         url="https://alasky.cds.unistra.fr/hips-image-services/hips2fits?hips=CDS/P/DSS2/color"
             "&width=16&height=16&fov=0.1&ra=83.6&dec=22.0&projection=TAN&format=jpg",
         art="bild", gruppe="seite"),
    dict(id="osm-kacheln", name="OpenStreetMap-Kacheln", name_en="OpenStreetMap tiles",
         url="https://tile.openstreetmap.org/0/0/0.png", art="kopf", gruppe="seite"),
    dict(id="openmeteo-icon", name="Open-Meteo DWD ICON (Bewölkung)",
         name_en="Open-Meteo DWD ICON (cloud cover)",
         url="https://api.open-meteo.com/v1/dwd-icon?" + OM_PARAM, art="json",
         zeit=zeit_openmeteo, gruppe="wyse"),
    dict(id="openmeteo-welt", name="Open-Meteo Weltmodell (Bewölkung)",
         name_en="Open-Meteo global model (cloud cover)",
         url="https://api.open-meteo.com/v1/forecast?" + OM_PARAM, art="json",
         zeit=zeit_openmeteo, gruppe="wyse"),
    dict(id="openmeteo-luft", name="Open-Meteo CAMS (Luft, Staub)",
         name_en="Open-Meteo CAMS (air, dust)",
         url="https://air-quality-api.open-meteo.com/v1/air-quality?"
             "latitude=53.55&longitude=9.99&hourly=aerosol_optical_depth&forecast_days=1",
         art="json", gruppe="wyse"),
    # CelesTrak sperrt bei zu häufigen GP-Abrufen (gleicher Datensatz höchstens alle 2 h): darum nur die
    # Übersichtsseite, also "Server erreichbar"; ob die Bahnelemente frisch sind, zeigt /sat/ selbst.
    dict(id="celestrak", name="CelesTrak (Server erreichbar)", name_en="CelesTrak (server reachable)",
         url="https://celestrak.org/NORAD/elements/", art="kopf", gruppe="wyse"),
    dict(id="naif-erde", name="NASA NAIF Erdorientierung (SPICE)",
         name_en="NASA NAIF Earth orientation (SPICE)",
         url="https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/earth_latest_high_prec.bpc",
         art="kopf", gelb_min=10 * 1440, gruppe="wyse"),
    dict(id="jpl-horizons", name="JPL Horizons", name_en="JPL Horizons",
         url="https://ssd.jpl.nasa.gov/api/horizons.api?format=json&COMMAND=%27499%27"
             "&OBJ_DATA=%27YES%27&MAKE_EPHEM=%27NO%27",
         art="json", zeit=zeit_horizons, gruppe="bau"),
    dict(id="jpl-cneos-cad", name="NASA CNEOS nahe Asteroiden", name_en="NASA CNEOS close approaches",
         url="https://ssd-api.jpl.nasa.gov/cad.api?dist-max=1LD&limit=1", art="json", gruppe="wyse"),
    dict(id="mpc-kometen", name="Minor Planet Center Kometenbahnen",
         name_en="Minor Planet Center comet orbits",
         url="https://www.minorplanetcenter.net/iau/MPCORB/CometEls.txt", art="kopf",
         gelb_min=7 * 1440, gruppe="bau"),
]


def jetzt_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def pruefe(q):
    erg = dict(code=None, ms=None, alter_min=None, fehler=None, unklar=None)
    methode = "HEAD" if q["art"] == "kopf" else "GET"
    t0 = time.monotonic()
    try:
        url = q["url"]() if callable(q["url"]) else q["url"]   # auch das Bauen der Adresse darf scheitern
        req = urllib.request.Request(url, method=methode, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            erg["code"] = r.status
            daten = r.read(MAX_BYTES) if methode == "GET" else b""
            kopf_zeit = r.headers.get("Last-Modified")
            typ = r.headers.get("Content-Type", "")
        erg["ms"] = round((time.monotonic() - t0) * 1000)
        zeit = None
        if q["art"] == "json":
            obj = json.loads(daten.decode("utf-8"))
            if not obj or (isinstance(obj, dict) and (obj.get("error") or obj.get("reason"))):
                raise ValueError("leere Antwort oder Fehlermeldung im JSON")
            if q.get("zeit"):
                zeit = q["zeit"](obj)
        elif q["art"] == "xml":
            wurzel = ET.fromstring(daten)
            if q.get("zeit"):
                zeit = q["zeit"](wurzel)
        elif q["art"] == "bild":
            if not typ.startswith("image/") or len(daten) < 1000:
                raise ValueError(f"kein Bild ({typ}, {len(daten)} B)")
        elif q.get("gelb_min"):
            if not kopf_zeit:
                erg["unklar"] = "kein Last-Modified"
            else:
                zeit = parsedate_to_datetime(kopf_zeit)
        if zeit is not None:
            erg["alter_min"] = round((datetime.now(timezone.utc) - zeit).total_seconds() / 60)
            if erg["alter_min"] < -10:
                erg["unklar"] = "Zeitstempel in der Zukunft"
    except urllib.error.HTTPError as e:
        erg["code"] = e.code
        erg["fehler"] = f"HTTP {e.code}"
    except Exception as e:  # Zeitüberschreitung, DNS, unlesbar ...
        erg["fehler"] = (type(e).__name__ + ": " + str(e))[:160]
    if erg["ms"] is None:
        erg["ms"] = round((time.monotonic() - t0) * 1000)

    if erg["fehler"]:
        erg["ampel"] = "rot"
    elif (erg["ms"] > LANGSAM_MS or erg["unklar"]
          or (q.get("gelb_min") and erg["alter_min"] is not None
              and erg["alter_min"] > q["gelb_min"])):
        erg["ampel"] = "gelb"
    else:
        erg["ampel"] = "gruen"
    return erg


def lauf(alt=None):
    """Prüft alle Quellen; 'alt' ist der vorige Stand (für rot_seit/letzt_ok)."""
    alt_je = {q["id"]: q for q in (alt or {}).get("quellen", [])}
    jetzt = jetzt_iso()
    with ThreadPoolExecutor(max_workers=6) as pool:
        ergebnisse = list(pool.map(pruefe, QUELLEN))
    aus = []
    for q, e in zip(QUELLEN, ergebnisse):
        vor = alt_je.get(q["id"], {})
        if e["ampel"] == "rot":
            rot_seit = vor.get("rot_seit") or jetzt
            letzt_ok = vor.get("letzt_ok")
        else:
            rot_seit = None
            letzt_ok = jetzt
        aus.append(dict(
            id=q["id"], name=q["name"], name_en=q["name_en"], gruppe=q["gruppe"],
            url=(q["url"]() if callable(q["url"]) else q["url"]).split("?")[0],
            ampel=e["ampel"], code=e["code"], ms=e["ms"], alter_min=e["alter_min"],
            gelb_min=q.get("gelb_min"), fehler=e["fehler"] or e["unklar"],
            letzt_ok=letzt_ok, rot_seit=rot_seit))
    return {"v": 1, "erzeugt": jetzt, "takt_min": 30, "quellen": aus}


def ampeln(stand):
    """Kurzform zum Vergleichen: ändert sich eine Ampel, wird veröffentlicht."""
    return tuple((q["id"], q["ampel"]) for q in (stand or {}).get("quellen", []))


def lade(pfad):
    try:
        with open(pfad, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def schreibe(stand, pfad):
    tmp = pfad + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(stand, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, pfad)


def main():
    pfad = sys.argv[1] if len(sys.argv) > 1 else "/daten/aus/quellen-status.json"
    stand = lauf(lade(pfad))
    schreibe(stand, pfad)
    for q in stand["quellen"]:
        alter = "" if q["alter_min"] is None else f"  Alter {q['alter_min']} min"
        print(f"{q['ampel']:5} {q['code'] or '---':>3} {q['ms']:6} ms  {q['id']:20}{alter}"
              + (f"  {q['fehler']}" if q["fehler"] else ""))


if __name__ == "__main__":
    main()
