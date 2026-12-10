#!/usr/bin/env python3
"""Beobachtungswetter fuer die naechsten Naechte (Year in the Sky, /sat/).

Holt kostenlose Vorhersagen von Open-Meteo und rechnet je Ort und Nacht eine Einschaetzung:
  - Wolken in drei Schichten (DWD ICON ueber Open-Meteo, /v1/dwd-icon),
  - Transparenz 1-5 aus Aerosol (CAMS, aerosol_optical_depth), relativer Feuchte und Sichtweite
    (Sichtweite aus dem Open-Meteo-Modellmix, weil ICON sie dort nicht liefert),
  - Seeing 1-5 als eigene grobe Schaetzung aus Jetstream, Windscherung und Schichtung zwischen den Druckflaechen
    (Richardson-Zahl) sowie dem Bodenwind,
  - Sonne (astronomische Dunkelheit, Sonne unter -18 Grad), Mondhoehe und beleuchteter Anteil mit NASA/NAIF SPICE,
  - je Nacht eine Ampel (gruen/gelb/rot) mit kurzem Satz.

Eine Nacht laeuft von 16 Uhr bis 8 Uhr Ortszeit. Gewertet werden die Stunden, in denen die Sonne tiefer als -12 Grad
steht (nautische Dunkelheit und darunter); gibt es solche nicht (Hochsommer im Norden), die unter -8 Grad.

Aufruf:  python3 wetter.py --aus <ordner> [--daten <ordner>] [--naechte 5] [--jetzt 2026-12-07T12:00:00Z]
         python3 wetter.py --aus <ordner> --roh <ordner>   (Antworten der Dienste aus Dateien statt aus dem Netz)
Ergebnis: <aus>/<ort>/wetter.json, Zeiten in UTC.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import spiceypy as sp

import polarlicht
import sat

UA = sat.UA
ICON = "https://api.open-meteo.com/v1/dwd-icon"
MIX = "https://api.open-meteo.com/v1/forecast"
CAMS = "https://air-quality-api.open-meteo.com/v1/air-quality"
STUFEN = (850, 700, 500, 300, 250, 200)          # Druckflaechen in hPa, von unten nach oben
G = 9.81
NACHT_VON, NACHT_STUNDEN = 16, 16                # 16 Uhr bis 8 Uhr Ortszeit
GUELTIG_H = 12.0                                 # danach zeigt die Seite die Vorhersage nicht mehr
UNSICHER_AB_H = 54.0                             # Naechte, die spaeter beginnen, gelten als unsicher

log = sat.log


# ---------------------------------------------------------------------------------------------------------- Abruf

def hole_json(url: str, werte: dict, versuche: int = 3) -> dict:
    voll = url + "?" + urllib.parse.urlencode(werte, safe=",")
    fehler = None
    for i in range(versuche):
        try:
            req = urllib.request.Request(voll, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.loads(r.read().decode("utf-8"))
            if d.get("error"):
                raise RuntimeError(d.get("reason", "Fehler"))
            return d
        except Exception as e:  # noqa: BLE001
            fehler = e
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"{url}: {fehler}")


def hole_ort(o: dict, roh: Path | None) -> dict:
    """Die drei Antworten fuer einen Ort; ICON ist Pflicht, Sichtweite und Aerosol sind optional."""
    if roh:
        lies = lambda n: json.loads((roh / f"{o['id']}_{n}.json").read_text(encoding="utf-8"))  # noqa: E731
        aus = {"icon": lies("icon")}
        for n in ("mix", "cams"):
            try:
                aus[n] = lies(n)
            except OSError:
                aus[n] = None
        return aus
    lage = {"latitude": f"{o['lat']:.4f}", "longitude": f"{o['lon']:.4f}", "timezone": "UTC", "forecast_days": 6,
            "past_days": 1}                              # die schon laufende Nacht nach Mitternacht
    felder = ["cloud_cover_low", "cloud_cover_mid", "cloud_cover_high", "relative_humidity_2m",
              "wind_speed_10m", "wind_gusts_10m", "temperature_2m", "dew_point_2m"]
    for p in STUFEN:
        felder += [f"wind_speed_{p}hPa", f"wind_direction_{p}hPa", f"temperature_{p}hPa", f"geopotential_height_{p}hPa"]
    aus = {"icon": hole_json(ICON, dict(lage, hourly=",".join(felder), wind_speed_unit="ms"))}
    try:
        aus["mix"] = hole_json(MIX, dict(lage, hourly="visibility"))
    except RuntimeError as e:
        log(f"WARNUNG Sichtweite {o['id']}: {e}")
        aus["mix"] = None
    try:
        aus["cams"] = hole_json(CAMS, dict(lage, hourly="aerosol_optical_depth"))
    except RuntimeError as e:
        log(f"WARNUNG Aerosol {o['id']}: {e}")
        aus["cams"] = None
    return aus


# plausible Wertebereiche je Feldanfang; was ausserhalb liegt, gilt als fehlender Wert
GRENZEN = (("cloud_cover", 0, 100), ("relative_humidity", 0, 100), ("wind_speed", 0, 200), ("wind_gusts", 0, 200),
           ("wind_direction", 0, 360), ("temperature", -100, 60), ("dew_point", -100, 60),
           ("geopotential_height", -1000, 40000), ("visibility", 0, 1e6), ("aerosol_optical_depth", 0, 10))


def reihe(antwort: dict | None, feld: str) -> dict:
    """Stundenwerte als {UTC-datetime: wert}; fehlende und unplausible Werte fallen weg."""
    if not antwort:
        return {}
    h = antwort.get("hourly") or {}
    lo, hi = next(((a, b) for p, a, b in GRENZEN if feld.startswith(p)), (-math.inf, math.inf))
    aus, weg = {}, 0
    for t, v in zip(h.get("time", []), h.get(feld, []) or []):
        if v is None:
            continue
        try:
            x = float(v)
            zeit = dt.datetime.fromisoformat(t).replace(tzinfo=dt.timezone.utc)
        except (TypeError, ValueError):
            weg += 1
            continue
        if math.isfinite(x) and lo <= x <= hi:
            aus[zeit] = x
        else:
            weg += 1
    if weg:
        log(f"WARNUNG {feld}: {weg} unplausible Werte verworfen")
    return aus


def mitte(r: dict, t: dt.datetime):
    """Wert fuer die Stunde [t, t+1h): Mittel der Werte zu Beginn und Ende, sonst der eine vorhandene."""
    a, b = r.get(t), r.get(t + dt.timedelta(hours=1))
    if a is None and b is None:
        return None
    if a is None or b is None:
        return a if b is None else b
    return (a + b) / 2.0


# ---------------------------------------------------------------------------------------------- Einschaetzungen

def bedeckung(tief: float, mittel: float, hoch: float) -> float:
    """Wirksame Bedeckung in %: Schichten als unabhaengig angenommen, hohe (oft duenne) Wolken zu 70 % gewertet."""
    frei = (1 - tief / 100) * (1 - mittel / 100) * (1 - 0.7 * hoch / 100)
    return 100.0 * (1.0 - frei)


def himmel_klasse(b: float) -> str:
    return "klar" if b <= 25 else ("teils" if b <= 60 else "zu")


def transparenz(aod, rf, sicht_km):
    """1 (schlecht) bis 5 (sehr gut). Aerosol-Dicke bei 550 nm als Grundwert, Feuchte und Sichtweite begrenzen."""
    if aod is None:
        t = 4.0
    else:
        t = 5.0 if aod <= 0.08 else 4.0 if aod <= 0.15 else 3.0 if aod <= 0.25 else 2.0 if aod <= 0.40 else 1.0
    if rf is not None:
        t -= 2.0 if rf >= 95 else 1.0 if rf >= 85 else 0.0
    if sicht_km is not None:
        t = min(t, 1.0 if sicht_km < 4 else 2.0 if sicht_km < 10 else 3.0 if sicht_km < 20 else 5.0)
    return int(max(1, min(5, round(t))))


def seeing(stufen: list, wind10, boeen10):
    """1 (schlecht) bis 5 (sehr gut), grobe Schaetzung.

    stufen: [(p hPa, z m, T Grad C, Geschwindigkeit m/s, Richtung Grad)] von unten nach oben.
    Abzuege: Jetstream (staerkster Wind auf 300-200 hPa), turbulente Schichten (Richardson-Zahl Ri = N^2/S^2 klein:
    Scherung schlaegt die stabile Schichtung) und Bodenwind/Boeen.
    """
    if len(stufen) < 3:
        return None, {}
    jet = max((s[3] for s in stufen if s[0] <= 300), default=0.0)
    abzug_jet = max(0.0, min(2.5, (jet - 15.0) / 14.0))
    def uv(s):
        r = math.radians(s[4])
        return -s[3] * math.sin(r), -s[3] * math.cos(r)
    abzug_turb, scher_max, ri_min = 0.0, 0.0, None
    for a, b in zip(stufen, stufen[1:]):
        dz = b[1] - a[1]
        if dz <= 50:
            continue
        ua, va = uv(a)
        ub, vb = uv(b)
        s2 = ((ub - ua) ** 2 + (vb - va) ** 2) / dz ** 2
        th_a = (a[2] + 273.15) * (1000.0 / a[0]) ** 0.2857
        th_b = (b[2] + 273.15) * (1000.0 / b[0]) ** 0.2857
        n2 = G / ((th_a + th_b) / 2) * (th_b - th_a) / dz
        scher_max = max(scher_max, math.sqrt(s2) * 1000.0)
        ri = n2 / s2 if s2 > 1e-10 else 99.0
        ri_min = ri if ri_min is None else min(ri_min, ri)
        if ri < 0.25:
            abzug_turb += 1.0
        elif ri < 1.0:
            abzug_turb += 0.5
    abzug_turb = min(2.0, abzug_turb)
    abzug_boden = 0.0
    if wind10 is not None:
        abzug_boden = 1.0 if wind10 >= 8 else 0.5 if wind10 >= 5 else 0.0
    if boeen10 is not None and boeen10 >= 14:
        abzug_boden = max(abzug_boden, 1.0)
    wert = int(max(1, min(5, round(5.0 - abzug_jet - abzug_turb - abzug_boden))))
    return wert, {"jet": round(jet, 1), "scherung": round(scher_max, 1),
                  "ri": None if ri_min is None else round(min(ri_min, 99.0), 2)}


# ------------------------------------------------------------------------------------------------- Astronomie

class Himmel:
    """Sonnen- und Mondhoehe mit SPICE (ITRF93, Ellipsoid, Lichtzeit und Aberration); Hoehen ohne Refraktion."""

    def __init__(self, o: dict):
        # WGS84 (die geladenen Kernels enthalten keine Erdradien; azlcpo braucht sie im Kernel-Pool)
        sp.pdpool("BODY399_RADII", [sat.A_WGS, sat.A_WGS, sat.B_WGS])
        self.re, self.f = sat.A_WGS, (sat.A_WGS - sat.B_WGS) / sat.A_WGS
        self.ort = sp.georec(math.radians(o["lon"]), math.radians(o["lat"]), o.get("hoehe", 0.0) / 1000.0,
                             self.re, self.f)

    @staticmethod
    def et(t: dt.datetime) -> float:
        return sp.str2et(t.astimezone(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S") + " UTC")

    def hoehe(self, koerper: str, t: dt.datetime) -> float:
        aus = sp.azlcpo("ELLIPSOID", koerper, self.et(t), "LT+S", False, True, self.ort, "EARTH", "ITRF93")
        return math.degrees(aus[0][2])

    def mondlicht(self, t: dt.datetime) -> tuple[float, bool]:
        """Beleuchteter Anteil der Mondscheibe und ob er zunimmt."""
        e = self.et(t)
        phase = sp.phaseq(e, "MOON", "SUN", "EARTH", "LT+S")
        k = (1 + math.cos(phase)) / 2
        k2 = (1 + math.cos(sp.phaseq(e + 3600.0, "MOON", "SUN", "EARTH", "LT+S"))) / 2
        return k, k2 > k

    def uebergaenge(self, koerper: str, t0: dt.datetime, t1: dt.datetime, grenze: float, schritt_min: int = 5):
        """Zeiten, zu denen die Hoehe die Grenze kreuzt: [(zeit, steigt)] (lineare Interpolation)."""
        aus, t = [], t0
        h0 = self.hoehe(koerper, t)
        while t < t1:
            tn = t + dt.timedelta(minutes=schritt_min)
            h1 = self.hoehe(koerper, tn)
            if (h0 - grenze) * (h1 - grenze) < 0:
                anteil = (grenze - h0) / (h1 - h0)
                aus.append((t + dt.timedelta(seconds=anteil * schritt_min * 60), h1 > h0))
            t, h0 = tn, h1
        return aus


def iso(t: dt.datetime | None):
    return None if t is None else t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------------------------------- Naechte

def satz(ampel: str, art: str, von_h: int | None, bis_h: int | None, ganz: bool, dunst: bool, unruhig: bool):
    """Kurzer Satz je Nacht, deutsch und englisch. Stunden als Ortszeit (0-23)."""
    def de_h(h):
        return f"{h} Uhr"
    def en_h(h):
        return f"{h:02d}:00"
    if art == "zu":
        de, en = "Bewölkt", "Cloudy"
    elif art == "nebel":
        de, en = "Nebel oder Dunst", "Fog or haze"
    elif art == "ganz":
        de, en = "Gut die ganze Nacht", "Good all night"
    elif art == "ab":
        de, en = f"Gut ab {de_h(von_h)}", f"Good from {en_h(von_h)}"
    elif art == "bis":
        de, en = f"Gut bis {de_h(bis_h)}", f"Good until {en_h(bis_h)}"
    elif art == "von_bis":
        de, en = f"Gut von {von_h} bis {de_h(bis_h)}", f"Good {en_h(von_h)}–{en_h(bis_h)}"
    elif art == "luecke":
        if bis_h is not None and bis_h != (von_h + 1) % 24:
            de, en = f"Lücken von {von_h} bis {de_h(bis_h)}", f"Clear spells {en_h(von_h)}–{en_h(bis_h)}"
        else:
            de, en = f"Lücken um {de_h(von_h)}", f"Clear spells around {en_h(von_h)}"
    elif art == "teils":
        de, en = "Wechselnd bewölkt", "Partly cloudy"
    else:
        de, en = "Klar, aber dunstig", "Clear but hazy"
    if ampel != "rot" and art not in ("dunst", "nebel"):
        if dunst:
            de, en = de + ", dunstig", en + ", hazy"
        elif unruhig:
            de, en = de + ", unruhige Luft", en + ", turbulent air"
    return de, en


def laeufe(flags: list[bool]) -> list[tuple[int, int]]:
    """Zusammenhaengende Bereiche [a, b) mit True."""
    aus, a = [], None
    for i, f in enumerate(flags + [False]):
        if f and a is None:
            a = i
        if not f and a is not None:
            aus.append((a, i))
            a = None
    return aus


def bewerte(stunden: list[dict], zone: ZoneInfo):
    """Ampel und Satz aus den Stunden einer Nacht (nur die mit fenster=1 zaehlen)."""
    fenster = [i for i, s in enumerate(stunden) if s["fenster"] and s["w"] is not None]
    if not fenster:
        return "rot", ("Keine Daten", "No data"), None, None
    ortsh = lambda i: dt.datetime.fromisoformat(stunden[i]["t"].replace("Z", "+00:00")).astimezone(zone).hour  # noqa: E731
    gut = [bool(s["fenster"] and s["w"] is not None and s["himmel"] == "klar" and s["tr"] >= 3) for s in stunden]
    klar = [bool(s["fenster"] and s["w"] is not None and s["himmel"] == "klar") for s in stunden]
    brauchbar = [bool(s["fenster"] and s["w"] is not None and s["himmel"] != "zu") for s in stunden]
    nebel = sum(1 for i in fenster if stunden[i].get("sicht") is not None and stunden[i]["sicht"] < 1.0)
    n = len(fenster)
    beste = max(laeufe(gut), key=lambda ab: (ab[1] - ab[0], -ab[0]), default=None)
    lang = beste[1] - beste[0] if beste else 0
    def mittel(feld, ab):
        werte = [stunden[i][feld] for i in range(*ab) if stunden[i][feld] is not None]
        return sum(werte) / len(werte) if werte else None
    if beste and (lang >= 3 or lang >= max(2, n // 2)):
        tr = mittel("tr", beste)
        se = mittel("s", beste)
        ampel = "gruen"
        a, b = beste
        if a <= fenster[0] and b >= fenster[-1] + 1:
            art = "ganz"
        elif a <= fenster[0]:
            art = "bis"
        elif b >= fenster[-1] + 1:
            art = "ab"
        else:
            art = "von_bis"
        von_h, bis_h = ortsh(a), (ortsh(b - 1) + 1) % 24
        return ampel, satz(ampel, art, von_h, bis_h, False, tr is not None and tr < 3.5,
                           se is not None and se < 2.5), beste, (tr, se)
    if nebel >= max(2, n // 2):
        return "rot", satz("rot", "nebel", None, None, False, False, False), None, None
    if beste:                                            # kurze gute Phase
        a, b = beste
        return "gelb", satz("gelb", "luecke", ortsh(a), (ortsh(b - 1) + 1) % 24, False, False, False), beste, None
    kl = max(laeufe(klar), key=lambda ab: ab[1] - ab[0], default=None)
    if kl and kl[1] - kl[0] >= 2:                        # klar, aber Transparenz schlecht
        return "gelb", satz("gelb", "dunst", None, None, False, True, False), kl, None
    if sum(brauchbar) >= 3:
        br = max(laeufe(brauchbar), key=lambda ab: ab[1] - ab[0])
        return "gelb", satz("gelb", "teils", None, None, False, False, False), br, None
    return "rot", satz("rot", "zu", None, None, False, False, False), None, None


def rechne_ort(o: dict, antworten: dict, jetzt: dt.datetime, naechte: int, kp: list | None = None) -> dict:
    zone = ZoneInfo(o.get("tz", "Europe/Berlin"))
    icon = antworten["icon"]
    r = {f: reihe(icon, f) for f in icon.get("hourly", {}) if f != "time"}
    sicht = reihe(antworten.get("mix"), "visibility")
    aod = reihe(antworten.get("cams"), "aerosol_optical_depth")
    himmel = Himmel(o)
    lokal = jetzt.astimezone(zone)
    tag = lokal.date() - dt.timedelta(days=1 if lokal.hour < 8 else 0)
    ergebnis = []
    while len(ergebnis) < naechte:
        beginn = dt.datetime(tag.year, tag.month, tag.day, NACHT_VON, tzinfo=zone)
        stunden_t = []
        for k in range(NACHT_STUNDEN):
            # Ortszeit Stunde fuer Stunde; ueber die Zeitumstellung hinweg in UTC weiterzaehlen
            stunden_t.append(beginn.astimezone(dt.timezone.utc) + dt.timedelta(hours=k))
        ende = stunden_t[-1] + dt.timedelta(hours=1)
        vorhanden = sum(1 for t in stunden_t if mitte(r.get("cloud_cover_low", {}), t) is not None)
        if vorhanden < NACHT_STUNDEN * 0.75:
            break
        sonnen_h = [himmel.hoehe("SUN", t + dt.timedelta(minutes=30)) for t in stunden_t]
        grenze = -12.0 if min(sonnen_h) < -12.0 else -8.0
        stunden = []
        for t, hs in zip(stunden_t, sonnen_h):
            w = [mitte(r.get(f"cloud_cover_{s}", {}), t) for s in ("low", "mid", "high")]
            ok = all(x is not None for x in w)
            rf = mitte(r.get("relative_humidity_2m", {}), t)
            vis = mitte(sicht, t)
            vis_km = None if vis is None else vis / 1000.0
            a = mitte(aod, t)
            stufen = []
            for p in STUFEN:
                werte = [mitte(r.get(f"{f}_{p}hPa", {}), t) for f in ("geopotential_height", "temperature", "wind_speed")]
                richtung = r.get(f"wind_direction_{p}hPa", {}).get(t)
                if all(x is not None for x in werte) and richtung is not None:
                    stufen.append((p, werte[0], werte[1], werte[2], richtung))
            wind = mitte(r.get("wind_speed_10m", {}), t)
            boeen = mitte(r.get("wind_gusts_10m", {}), t)
            se, info = seeing(stufen, wind, boeen)
            b = bedeckung(*w) if ok else None
            stunden.append({
                "t": iso(t),
                "w": [round(x) for x in w] if ok else None,
                "b": None if b is None else round(b),
                "himmel": None if b is None else himmel_klasse(b),
                "s": se, "tr": transparenz(a, rf, vis_km),
                "aod": None if a is None else round(a, 3), "rf": None if rf is None else round(rf),
                "sicht": None if vis_km is None else round(vis_km, 1),
                "wind": None if wind is None else round(wind, 1), "jet": info.get("jet"),
                "scherung": info.get("scherung"), "ri": info.get("ri"),
                "sonne": round(hs, 1), "mond": round(himmel.hoehe("MOON", t + dt.timedelta(minutes=30)), 1),
                "fenster": 1 if hs < grenze else 0,
            })
        ampel, (satz_de, satz_en), beste, mittel = bewerte(stunden, zone)
        astro = himmel.uebergaenge("SUN", stunden_t[0], ende, -18.0)
        naut = himmel.uebergaenge("SUN", stunden_t[0], ende, -12.0)
        mond = himmel.uebergaenge("MOON", stunden_t[0], ende, 0.0, 10)
        mitternacht = (beginn + dt.timedelta(hours=8)).astimezone(dt.timezone.utc)
        licht, zunehmend = himmel.mondlicht(mitternacht)
        def erstes(liste, steigt):
            return next((iso(t) for t, s in liste if s == steigt), None)
        fen = [s for s in stunden if s["fenster"]]
        def median(feld, liste):
            w = sorted(s[feld] for s in liste if s[feld] is not None)
            return w[len(w) // 2] if w else None
        bewertet = [stunden[i] for i in range(*beste)] if beste else fen
        ergebnis.append({
            "datum": tag.isoformat(),
            "beginn": iso(stunden_t[0]), "ende": iso(ende),
            "ampel": ampel, "satz_de": satz_de, "satz_en": satz_en,
            "beste": None if not beste else {"von": stunden[beste[0]]["t"],
                                               "bis": iso(dt.datetime.fromisoformat(stunden[beste[1] - 1]["t"].replace("Z", "+00:00")) + dt.timedelta(hours=1))},
            "seeing": median("s", bewertet), "transparenz": median("tr", bewertet),
            "dunkel": {"ab": erstes(astro, False), "bis": erstes(astro, True)},
            "nautisch": {"ab": erstes(naut, False), "bis": erstes(naut, True)},
            "grenze": grenze,
            "mond": {"auf": erstes(mond, True), "unter": erstes(mond, False), "licht": round(licht, 3),
                     "zunehmend": zunehmend},
            "unsicher": (stunden_t[0] - jetzt).total_seconds() / 3600.0 > UNSICHER_AB_H,
            "polarlicht": polarlicht.nacht(o, stunden, kp, zone) if kp else None,
            "stunden": stunden,
        })
        tag += dt.timedelta(days=1)
    return {"v": 1, "erzeugt": iso(jetzt), "gueltig_bis": iso(jetzt + dt.timedelta(hours=GUELTIG_H)),
            "ort": {"id": o["id"], "name_de": o["name_de"], "name_en": o["name_en"], "tz": o.get("tz", "Europe/Berlin"),
                    "lat": o["lat"], "lon": o["lon"]},
            "quellen": {"wolken": "DWD ICON über Open-Meteo", "aerosol": "Copernicus CAMS über Open-Meteo",
                        "sicht": "Open-Meteo (Modellmix)"},
            "naechte": ergebnis}


def polarlicht_datei(w: dict, kp: list, jetzt_teil, jetzt: dt.datetime) -> dict:
    """<ort>/polarlicht.json: Kp-Reihe, je Nacht das Leuchtband des Ovalmodells, dazu der Kurzfristteil (OVATION)."""
    naechte = []
    for n in w["naechte"]:
        p = n.get("polarlicht")
        if p:
            naechte.append(dict(p, datum=n["datum"], beginn=n["beginn"], ende=n["ende"]))
        if p and p.get("geometrie"):              # wetter.json bleibt schlank: das Band steht nur hier
            n["polarlicht"] = dict(p, geometrie={k: v for k, v in p["geometrie"].items() if k != "band"})
    return {"v": 1, "erzeugt": w["erzeugt"], "gueltig_bis": w["gueltig_bis"], "ort": w["ort"],
            "hoehen_km": [polarlicht.H_UNTEN, polarlicht.H_OBEN], "kp": polarlicht.kp_kurz(kp, jetzt) if kp else [],
            "naechte": naechte, "jetzt": jetzt_teil, "jetzt_erzeugt": iso(jetzt),
            "quellen": {"kp": "NOAA SWPC", "oval": "NOAA SWPC OVATION", "modell": "eigene Schätzung"}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--aus", required=True, type=Path)
    ap.add_argument("--daten", type=Path, default=sat.HIER / "daten")
    ap.add_argument("--eph", type=Path)
    ap.add_argument("--konfig", type=Path, default=sat.HIER / "konfig.json")
    ap.add_argument("--orte", type=Path)
    ap.add_argument("--naechte", type=int, default=5)
    ap.add_argument("--jetzt")
    ap.add_argument("--roh", type=Path, help="Antworten <ort>_icon.json, _mix.json, _cams.json aus diesem Ordner")
    ap.add_argument("--roh-speichern", type=Path, help="Antworten zusaetzlich hier ablegen")
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args(argv)
    jetzt = (dt.datetime.fromisoformat(a.jetzt.replace("Z", "+00:00")) if a.jetzt
             else dt.datetime.now(dt.timezone.utc)).replace(microsecond=0)
    konfig = json.loads(a.konfig.read_text(encoding="utf-8"))
    a.daten.mkdir(parents=True, exist_ok=True)
    sat.lade_kernel(a.eph or a.daten / "eph", a.offline)
    orte = sat.lade_orte(konfig, a.daten, a.orte, a.offline or bool(a.roh))
    kp, jetzt_teile = [], {}
    try:                                                  # Polarlicht: Kp-Vorhersage, bei erhoehtem Kp auch OVATION
        kp_cache = a.daten / "kp_roh.json"
        if a.roh:
            kp_roh = json.loads((a.roh / "kp.json").read_text(encoding="utf-8"))
        else:
            try:
                kp_roh = polarlicht.hole(polarlicht.KP_URL)
                if not polarlicht.kp_reihe(kp_roh):
                    raise ValueError("keine brauchbaren Kp-Werte")
                kp_cache.write_text(json.dumps(kp_roh), encoding="utf-8", newline="\n")
            except Exception as e:  # noqa: BLE001  letzte gute Kp-Vorhersage (bis 1 Tag alt) statt gar keiner
                if not kp_cache.exists() or time.time() - kp_cache.stat().st_mtime > 86400:
                    raise
                log(f"WARNUNG Kp: {e}; nehme den Stand von {dt.datetime.fromtimestamp(kp_cache.stat().st_mtime, dt.timezone.utc):%H:%M} UTC")
                kp_roh = json.loads(kp_cache.read_text(encoding="utf-8"))
        if a.roh_speichern:
            a.roh_speichern.mkdir(parents=True, exist_ok=True)
            (a.roh_speichern / "kp.json").write_text(json.dumps(kp_roh), encoding="utf-8", newline="\n")
        kp = polarlicht.kp_reihe(kp_roh)
        if not a.roh:
            jetzt_teile = polarlicht.jetzt_teil(orte, kp, jetzt)
        elif (a.roh / "ovation.json").exists():         # Testfall: OVATION-Raster und Sonnenwind aus Dateien
            jetzt_teile = polarlicht.jetzt_teil(
                orte, kp, jetzt, ov=json.loads((a.roh / "ovation.json").read_text(encoding="utf-8")),
                wind=json.loads((a.roh / "sonnenwind.json").read_text(encoding="utf-8")))
    except Exception as e:  # noqa: BLE001
        log(f"WARNUNG Polarlicht: {e}")
    fehler = 0
    for o in orte:
        try:
            antworten = hole_ort(o, a.roh)
            if a.roh_speichern:
                a.roh_speichern.mkdir(parents=True, exist_ok=True)
                for n, d in antworten.items():
                    if d:
                        (a.roh_speichern / f"{o['id']}_{n}.json").write_text(json.dumps(d), encoding="utf-8", newline="\n")
            w = rechne_ort(o, antworten, jetzt, a.naechte, kp)
            pl = polarlicht_datei(w, kp, jetzt_teile.get(o["id"]), jetzt)
        except Exception as e:  # noqa: BLE001
            log(f"FEHLER Wetter {o['id']}: {e}")
            fehler += 1
            continue
        sat.schreibe(a.aus / o["id"] / "wetter.json", w)
        sat.schreibe(a.aus / o["id"] / "polarlicht.json", pl)
        log(f"Wetter {o['id']}: " + "; ".join(f"{n['datum']} {n['ampel']} {n['satz_de']}" for n in w["naechte"]))
        log(f"Polarlicht {o['id']}: " + "; ".join(f"{n['datum']} {n['ampel']} {n['satz_de']}" for n in pl["naechte"]))
    sp.kclear()
    return 0 if fehler == 0 else 3 if fehler < len(orte) else 2   # 3: ein Teil der Orte, laufen.py wiederholt


if __name__ == "__main__":
    sys.exit(main())
