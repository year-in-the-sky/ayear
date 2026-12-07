#!/usr/bin/env python3
"""Polarlicht-Schaetzung fuer Year in the Sky (/sat/, Beobachtungsnaechte und Himmelsansicht).

Zwei Wege, dieselbe Geometrie:
  - kurzfristig: das OVATION-Raster von NOAA SWPC (Wahrscheinlichkeit je 1 x 1 Grad, gilt fuer die naechste halbe bis
    eine Stunde). Jedes Feld ueber der Schwelle wird vom Beobachtungsort aus in Azimut und Hoehe umgerechnet.
  - bis 3 Tage: ein einfaches Modell des Polarlichtovals je Kp (NOAA-Vorhersage in 3-h-Stuecken). Die aequatorseitige
    Grenze haengt von Kp und der magnetischen Ortszeit (MLT) ab und ist in Dipol-Breite angegeben (Pol aus IGRF-14).
    Die Grenzwerte je Kp sind an bekannten Naechten geeicht (README, Abschnitt Polarlicht).

Leuchthoehe: Unterkante 110 km (gruen, 557,7 nm), Oberkante 250 km (rot, 630 nm). Erde als Kugel (R = 6371 km), ohne
Refraktion; das ist gegen die Unsicherheit des Ovals (einige Grad) vernachlaessigbar.

Ergebnis einer Geometrie (dict): az_von, az_bis, az_mitte (Grad, N = 0, O = 90), unten_max und oben_max (groesste Hoehe
der Unter- und der Oberkante), breite (Grad am Horizont), zenit (bool), band [[az, lo, hi], ...] in 5-Grad-Schritten.

Aufruf:  python3 polarlicht.py --aus <ordner> [--orte <orte.json>]   (nur der Teil "jetzt", fuer den Stundenlauf)
         python3 polarlicht.py --eichung                              (Tabelle fuer das README)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

R = 6371.0
H_UNTEN, H_OBEN = 110.0, 250.0
KP_URL = "https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json"
OVATION_URL = "https://services.swpc.noaa.gov/json/ovation_aurora_latest.json"
MAG_URL = "https://services.swpc.noaa.gov/products/summary/solar-wind-mag-field.json"
WIND_URL = "https://services.swpc.noaa.gov/products/summary/solar-wind-speed.json"
PROP_URL = "https://services.swpc.noaa.gov/products/geospace/propagated-solar-wind-1-hour.json"
HP_URL = "https://kp.gfz.de/app/json/?start={start}&end={ende}&index={index}"
UA = "year-in-the-sky-sat/1.0 (+https://year-in-the-sky.github.io/sat/)"

KP_JETZT_AB = 5.0          # OVATION nur holen, wenn Kp (jetzt bis +6 h) mindestens so hoch ist
OVATION_SCHWELLE = 10      # Prozent; etwa die "view line" von NOAA
JETZT_GUELTIG_MIN = 75     # nach der Vorhersagezeit von OVATION
GELB_OBEN = 5.0            # Oberkante mindestens so hoch: "moeglich" (meist nur auf Fotos)
GRUEN_UNTEN = 5.0          # Unterkante mindestens so hoch: "lohnt" (mit blossem Auge)
OVAL_BREITE = 6.0          # Grad magnetischer Breite vom aequatorseitigen Rand nach Norden
MLT_HUB = 5.0              # Grenze liegt um 6/18 MLT 5 Grad, mittags 10 Grad polwaerts der Mitternachtsgrenze

# Aequatorseitige Grenze des sichtbaren Polarlichts um magnetische Mitternacht, Dipol-Breite in Grad, je Kp.
# Geeicht fuer Kiel (Dipol-Breite 54,4 Grad): Kp 6 knapp ueber dem Nordhorizont, Kp 7 etwa 10-20 Grad,
# Kp 8 (10.10.2024) hoch im Norden, Kp 9 (10./11.5.2024) bis ueber den Zenit. Unter Kp 5 nach Feldstein/Starkov grob.
KP_TABELLE = [(0, 70.5), (1, 70.0), (2, 69.4), (3, 68.8), (4, 68.0), (5, 67.3), (6, 64.8), (7, 59.6), (8, 55.8),
              (9, 51.8)]

# IGRF-14: Dipolkoeffizienten 2025.0 (nT) und saekulare Aenderung 2025-2030 (nT/Jahr)
IGRF_2025 = (-29350.0, -1410.3, 4545.5)
IGRF_SV = (12.6, 10.0, -21.5)

RICHTUNGEN_DE = ["N", "NNO", "NO", "ONO", "O", "OSO", "SO", "SSO", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
RICHTUNGEN_EN = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def log(*a):
    print(dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------------------------------------------- Geomagnetik

def dipolpol(t: dt.datetime) -> tuple[float, float]:
    """Geomagnetischer Nordpol (Breite, Laenge in Grad) aus IGRF-14 fuer den Zeitpunkt t."""
    j = t.year + (t.timetuple().tm_yday - 0.5) / 365.25 - 2025.0
    g10, g11, h11 = (c + s * j for c, s in zip(IGRF_2025, IGRF_SV))
    b0 = math.sqrt(g10 ** 2 + g11 ** 2 + h11 ** 2)
    return 90.0 - math.degrees(math.acos(-g10 / b0)), math.degrees(math.atan2(-h11, -g11))


def _drehung(pol):
    """Matrix geographisch -> magnetisch (z zum Dipolpol, x in der Ebene des Pol-Meridians)."""
    plat, plon = map(math.radians, pol)
    z = np.array([math.cos(plat) * math.cos(plon), math.cos(plat) * math.sin(plon), math.sin(plat)])
    x0 = np.array([0.0, 0.0, 1.0]) - z * math.sin(plat)       # geographischer Nordpol, senkrecht zu z
    x = x0 / np.linalg.norm(x0)
    x = -x                                                      # mlon 0 auf der dem Pol abgewandten Seite (180 Grad)
    y = np.cross(z, x)
    return np.vstack([x, y, z])


def einheit(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    return np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], axis=-1)


def geo_nach_mag(lat, lon, pol):
    v = einheit(lat, lon) @ _drehung(pol).T
    return np.degrees(np.arcsin(np.clip(v[..., 2], -1, 1))), np.degrees(np.arctan2(v[..., 1], v[..., 0]))


def mag_nach_geo(mlat, mlon, pol):
    v = einheit(mlat, mlon) @ _drehung(pol)
    return np.degrees(np.arcsin(np.clip(v[..., 2], -1, 1))), np.degrees(np.arctan2(v[..., 1], v[..., 0]))


def unterpunkt_sonne(t: dt.datetime) -> tuple[float, float]:
    """Breite und Laenge des Sonnenunterpunkts (NOAA-Naeherung, etwa 0,1 Grad)."""
    t = t.astimezone(dt.timezone.utc)
    n = (t - dt.datetime(2000, 1, 1, 12, tzinfo=dt.timezone.utc)).total_seconds() / 86400.0
    L = math.radians((280.460 + 0.9856474 * n) % 360)
    g = math.radians((357.528 + 0.9856003 * n) % 360)
    lam = L + math.radians(1.915) * math.sin(g) + math.radians(0.020) * math.sin(2 * g)
    eps = math.radians(23.439 - 0.0000004 * n)
    dekl = math.asin(math.sin(eps) * math.sin(lam))
    ra = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))
    gmst = (280.46061837 + 360.98564736629 * n) % 360
    lon = (math.degrees(ra) - gmst + 540) % 360 - 180
    return math.degrees(dekl), lon


def sonnenhoehe(lat: float, lon: float, t: dt.datetime) -> float:
    slat, slon = unterpunkt_sonne(t)
    c = float(einheit(lat, lon) @ einheit(slat, slon))
    return 90.0 - math.degrees(math.acos(max(-1.0, min(1.0, c))))


def mlt(mlon, t: dt.datetime, pol):
    """Magnetische Ortszeit in Stunden (0 = magnetische Mitternacht)."""
    slat, slon = unterpunkt_sonne(t)
    _, smlon = geo_nach_mag(slat, slon, pol)
    return (12.0 + (np.asarray(mlon) - float(smlon)) / 15.0) % 24.0


def grenze_kp(kp: float) -> float:
    """Aequatorseitige Grenze um magnetische Mitternacht (Dipol-Breite) fuer einen Kp-Wert."""
    kp = max(0.0, min(9.0, float(kp)))
    for (k0, b0), (k1, b1) in zip(KP_TABELLE, KP_TABELLE[1:]):
        if kp <= k1:
            return b0 + (b1 - b0) * (kp - k0) / (k1 - k0)
    return KP_TABELLE[-1][1]


# ---------------------------------------------------------------------------------------------------- Geometrie

def az_hoehe(ort: dict, lat, lon, h_km):
    """Azimut (N = 0, O = 90) und Hoehe ueber dem Horizont fuer Punkte in h_km Hoehe ueber (lat, lon)."""
    o = einheit(ort["lat"], ort["lon"])
    p = einheit(lat, lon) * (R + h_km)
    d = p - o * R
    la, lo = math.radians(ort["lat"]), math.radians(ort["lon"])
    ost = np.array([-math.sin(lo), math.cos(lo), 0.0])
    nord = np.array([-math.sin(la) * math.cos(lo), -math.sin(la) * math.sin(lo), math.cos(la)])
    e, n, u = d @ ost, d @ nord, d @ o
    return np.degrees(np.arctan2(e, n)) % 360.0, np.degrees(np.arctan2(u, np.hypot(e, n)))


def auswerten(ort: dict, lat, lon, schritt: int = 5) -> dict | None:
    """Leuchtband aus Fusspunkten (lat, lon): Richtung, Hoehen und Band je Azimut-Schritt; None, wenn nichts ueber
    dem Horizont steht."""
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    if not lat.size:
        return None
    az, unten = az_hoehe(ort, lat, lon, H_UNTEN)
    _, oben = az_hoehe(ort, lat, lon, H_OBEN)
    sicht = oben > 0.5
    if not sicht.any():
        return None
    az, unten, oben = az[sicht], unten[sicht], oben[sicht]
    zenit = bool((unten > 80).any())
    fach = np.round(az / schritt).astype(int) % (360 // schritt)
    band = []
    for f in sorted(set(fach.tolist())):
        m = fach == f
        band.append([f * schritt, round(max(0.0, float(unten[m].min())), 1), round(float(oben[m].max()), 1)])
    # zusammenhaengender Bogen: die groesste Luecke im Kreis trennt Anfang und Ende
    belegt = sorted(b[0] for b in band)
    if len(belegt) * schritt >= 360:
        von, bis, breite = 0.0, 360.0, 360.0
    else:
        luecken = [((belegt[(i + 1) % len(belegt)] - belegt[i]) % 360, i) for i in range(len(belegt))]
        _, i = max(luecken)
        von, bis = belegt[(i + 1) % len(belegt)], belegt[i]
        breite = (bis - von) % 360 + schritt
    i_max = int(np.argmax(oben))
    return {"az_von": float(von), "az_bis": float(bis), "az_mitte": round(float(az[i_max]), 1),
            "unten_max": round(float(unten.max()), 1), "oben_max": round(float(oben.max()), 1),
            "breite": float(min(360.0, breite)), "zenit": zenit, "band": band}


def modell(ort: dict, kp: float, t: dt.datetime, pol=None) -> dict | None:
    """Leuchtband nach dem Ovalmodell fuer Kp zur Zeit t."""
    pol = pol or dipolpol(t)
    mlon = np.arange(-180.0, 180.0, 1.0)
    grenze = grenze_kp(kp) + MLT_HUB * (1.0 - np.cos(2 * np.pi * mlt(mlon, t, pol) / 24.0))
    tiefe = np.arange(0.0, OVAL_BREITE + 0.01, 0.5)
    mlat = (grenze[:, None] + tiefe[None, :]).ravel()
    mlo = np.repeat(mlon, tiefe.size)
    lat, lon = mag_nach_geo(mlat, mlo, pol)
    return auswerten(ort, lat, lon)


def ovation(ort: dict, daten: dict, schwelle: int = OVATION_SCHWELLE) -> dict | None:
    """Leuchtband aus dem OVATION-Raster (Felder ueber der Schwelle, nur Nordhalbkugel bzw. Halbkugel des Ortes)."""
    c = np.asarray(daten["coordinates"], float)
    m = (c[:, 2] >= schwelle) & (np.sign(c[:, 1]) == (1 if ort["lat"] >= 0 else -1))
    lon = np.where(c[m, 0] > 180, c[m, 0] - 360, c[m, 0])
    return auswerten(ort, c[m, 1], lon)


# ------------------------------------------------------------------------------------------------------- Texte

def richtung(az: float, en: bool = False) -> str:
    return (RICHTUNGEN_EN if en else RICHTUNGEN_DE)[int(((az % 360) + 11.25) // 22.5) % 16]


def gerundet(h: float) -> int:
    """Hoehe fuer den Text: auf 5 Grad, mindestens 5."""
    return int(max(5, 5 * round(h / 5)))


def beschreibung(g: dict, en: bool = False) -> str:
    """'Richtung N (NW-NO), bis etwa 15° hoch' bzw. englisch."""
    if g["zenit"] or g["breite"] >= 300:
        return ("all round, up to and beyond the zenith" if en else "ringsum, bis über den Zenit")
    r = richtung(g["az_mitte"], en)
    a, b = richtung(g["az_von"], en), richtung(g["az_bis"], en)
    # Wortverbinder nach dem Strich: "W–NO" und "21–2 Uhr" brechen nicht auseinander
    spanne = (f" (from {a} to {b})" if en else f" (von {a} bis {b})") if a != b else ""
    h = gerundet(g["oben_max"])
    return (f"towards {r}{spanne}, up to about {h}° above the horizon" if en
            else f"Richtung {r}{spanne}, bis etwa {h}° über dem Horizont")


def stufe(g: dict | None) -> int:
    if not g:
        return 0
    if g["unten_max"] >= GRUEN_UNTEN:
        return 2
    return 1 if g["oben_max"] >= GELB_OBEN else 0


# ----------------------------------------------------------------------------------------------------- Abruf

def hole(url: str, versuche: int = 3):
    fehler = None
    for i in range(versuche):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            fehler = e
            time.sleep(4 * (i + 1))
    raise RuntimeError(f"{url}: {fehler}")


def kp_reihe(roh) -> list[dict]:
    """NOAA-Kp-Vorhersage -> [{t (Beginn, UTC), kp, art}] mit art gemessen/geschaetzt/vorhergesagt."""
    art = {"observed": "gemessen", "estimated": "geschaetzt", "predicted": "vorhergesagt"}
    aus = []
    zeilen = roh[1:] if roh and isinstance(roh[0], list) else roh       # altes Tabellenformat mit Kopfzeile
    for z in zeilen:
        if isinstance(z, list):
            z = {"time_tag": z[0], "kp": z[1], "observed": z[2]}
        try:
            t = dt.datetime.fromisoformat(str(z["time_tag"]).replace("Z", "")).replace(tzinfo=dt.timezone.utc)
            aus.append({"t": t, "kp": float(z["kp"]), "art": art.get(z.get("observed"), "vorhergesagt")})
        except (KeyError, TypeError, ValueError):
            continue
    return sorted(aus, key=lambda x: x["t"])


def kp_zu(reihe: list[dict], t: dt.datetime) -> dict | None:
    for z in reihe:
        if z["t"] <= t < z["t"] + dt.timedelta(hours=3):
            return z
    return None


def kp_erhoeht(reihe: list[dict], jetzt: dt.datetime, ab: float | None = None) -> float | None:
    """Hoechster Kp von 3 h vor bis 6 h nach jetzt, wenn er mindestens 'ab' (Standard KP_JETZT_AB) erreicht."""
    ab = KP_JETZT_AB if ab is None else ab
    werte = [z["kp"] for z in reihe if jetzt - dt.timedelta(hours=3) <= z["t"] + dt.timedelta(hours=3)
             and z["t"] <= jetzt + dt.timedelta(hours=6)]
    m = max(werte, default=0.0)
    return m if m >= ab else None


def iso(t: dt.datetime | None):
    return None if t is None else t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sonnenwind() -> dict:
    """Bz (GSM, nT) und Geschwindigkeit (km/s) aus den Kurzfassungen von SWPC; Fehler -> leere Werte."""
    aus = {}
    try:
        m = hole(MAG_URL)[0]
        aus.update(bz=m.get("bz_gsm"), bt=m.get("bt"), t_mag=m.get("time_tag"))
    except Exception as e:  # noqa: BLE001
        log("WARNUNG Sonnenwind (Magnetfeld):", e)
    try:
        w = hole(WIND_URL)[0]
        aus.update(v=w.get("proton_speed"), t_wind=w.get("time_tag"))
    except Exception as e:  # noqa: BLE001
        log("WARNUNG Sonnenwind (Geschwindigkeit):", e)
    return aus


def sonnenwind_stand(jetzt: dt.datetime) -> dict | None:
    """Letzte Stunde Sonnenwind fuer den Rueckfall der Seite: an die Erde propagierte Werte (DSCOVR/ACE, NOAA),
    sonst die Kurzfassung. {quelle, reihe: [[t_messung, t_ankunft, bz, bt, v, n]], ...}"""
    try:
        roh = hole(PROP_URL)
        kopf, zeilen = roh[0], roh[1:]
        i = {k: kopf.index(k) for k in ("time_tag", "propagated_time_tag", "bz", "bt", "speed", "density")}
        reihe = []
        for z in zeilen:
            def zahl(k):
                try:
                    return None if z[i[k]] is None else round(float(z[i[k]]), 2)
                except (TypeError, ValueError):
                    return None
            reihe.append([str(z[i["time_tag"]]).replace(".000", ""), str(z[i["propagated_time_tag"]]).replace(".000", ""),
                          zahl("bz"), zahl("bt"), zahl("speed"), zahl("density")])
        reihe.sort(key=lambda r: r[0])
        if reihe:
            return {"quelle": "propagiert", "geholt": iso(jetzt), "reihe": reihe}
    except Exception as e:  # noqa: BLE001
        log("WARNUNG Sonnenwind (propagiert):", e)
    w = sonnenwind()
    if w.get("bz") is None and w.get("v") is None:
        return None
    return {"quelle": "kurzfassung", "geholt": iso(jetzt),
            "reihe": [[w.get("t_mag") or w.get("t_wind"), None, w.get("bz"), w.get("bt"), w.get("v"), None]]}


def hp_reihe(index: str, jetzt: dt.datetime, stunden: int = 24) -> list | None:
    """GFZ Hp30 bzw. Hp60 (vorlaeufig, CC BY 4.0) der letzten Stunden: [[beginn, wert]]; Fehler -> None."""
    try:
        f = "%Y-%m-%dT%H:%M:%SZ"
        roh = hole(HP_URL.format(start=(jetzt - dt.timedelta(hours=stunden)).strftime(f), ende=jetzt.strftime(f),
                                 index=index))
        return [[t, w] for t, w in zip(roh["datetime"], roh[index]) if w is not None and w >= 0]
    except Exception as e:  # noqa: BLE001
        log(f"WARNUNG GFZ {index}:", e)
        return None


def weltraum_datei(aus: Path, jetzt: dt.datetime, reihe: list[dict] | None, stand: dict | None) -> dict:
    """aus/weltraum.json: Kp (NOAA), Hp30/Hp60 (GFZ) und Sonnenwind-Stand; was nicht kam, bleibt vom letzten Mal."""
    p = aus / "weltraum.json"
    try:
        alt = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        alt = {}
    d = {"v": 1, "erzeugt": iso(jetzt)}
    for name, wert in (("hp30", hp_reihe("Hp30", jetzt)), ("hp60", hp_reihe("Hp60", jetzt)),
                       ("kp", kp_kurz(reihe, jetzt) if reihe else None), ("sonnenwind", stand)):
        if wert:
            d[name], d[name + "_geholt"] = wert, iso(jetzt)
        elif alt.get(name):
            d[name], d[name + "_geholt"] = alt[name], alt.get(name + "_geholt")
    d["quellen"] = ["GFZ Potsdam, Hp30/Hp60 (CC BY 4.0)", "NOAA SWPC (gemeinfrei)"]
    p.with_name("weltraum.json.neu").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")),
                                                encoding="utf-8", newline="\n")
    p.with_name("weltraum.json.neu").replace(p)
    return d


def jetzt_teil(orte: list[dict], reihe: list[dict], jetzt: dt.datetime, ov: dict | None = None,
               wind: dict | None = None) -> dict:
    """Kurzfristteil je Ort: {ort_id: {...} oder None}. Holt OVATION nur bei erhoehtem Kp und Dunkelheit."""
    kp = kp_erhoeht(reihe, jetzt)
    dunkel = {o["id"]: sonnenhoehe(o["lat"], o["lon"], jetzt) < -6.0 for o in orte}
    if kp is None or not any(dunkel.values()):
        return {o["id"]: None for o in orte}
    if ov is None:
        ov = hole(OVATION_URL)
    if wind is None:
        wind = sonnenwind()
    t_vorh = dt.datetime.fromisoformat(ov["Forecast Time"].replace("Z", "+00:00"))
    t_beob = dt.datetime.fromisoformat(ov["Observation Time"].replace("Z", "+00:00"))
    aktuell = kp_zu(reihe, jetzt)
    aus = {}
    for o in orte:
        if not dunkel[o["id"]]:
            aus[o["id"]] = None
            continue
        g = ovation(o, ov, OVATION_SCHWELLE)
        aus[o["id"]] = {
            "beobachtung": iso(t_beob), "vorhersage": iso(t_vorh),
            "gueltig_bis": iso(t_vorh + dt.timedelta(minutes=JETZT_GUELTIG_MIN)),
            "kp": None if not aktuell else aktuell["kp"], "kp_art": None if not aktuell else aktuell["art"],
            "kp_max": kp, "schwelle": OVATION_SCHWELLE, "sonnenwind": wind,
            "stufe": stufe(g), "geometrie": g,
            "text_de": beschreibung(g) if g else None, "text_en": beschreibung(g, True) if g else None,
        }
    return aus


# -------------------------------------------------------------------------------------------- Naechte (3 Tage)

def nacht(o: dict, stunden: list[dict], reihe: list[dict], zone) -> dict | None:
    """Polarlicht-Zeile einer Nacht aus den Stunden von wetter.py (t, fenster, w=[tief, mittel, hoch]).

    Je dunkle Stunde: Kp des 3-h-Stuecks, Ovalmodell zur Stundenmitte, Nordhimmel frei, wenn tiefe und mittlere Wolken
    zusammen hoechstens die Haelfte bedecken. None, wenn fuer keine dunkle Stunde ein Kp-Wert vorliegt.
    """
    pol = None
    werte = []
    for s in stunden:
        if not s.get("fenster"):
            continue
        t = dt.datetime.fromisoformat(s["t"].replace("Z", "+00:00"))
        k = kp_zu(reihe, t + dt.timedelta(minutes=30))
        if not k:
            continue
        pol = pol or dipolpol(t)
        g = modell(o, k["kp"], t + dt.timedelta(minutes=30), pol) if k["kp"] >= 4.0 else None
        w = s.get("w")
        frei = None if not w else (1 - w[0] / 100) * (1 - w[1] / 100) >= 0.5
        werte.append({"t": t, "kp": k["kp"], "art": k["art"], "g": g, "st": stufe(g), "frei": frei})
    if not werte:
        return None
    kp_max = max(w["kp"] for w in werte)
    moeglich = [w for w in werte if w["st"] > 0]
    def bestes(liste):
        return max(liste, key=lambda w: (w["st"], w["g"]["oben_max"]))
    def stunde(t):
        return t.astimezone(zone).hour
    if not moeglich:
        de = f"nicht zu erwarten (Kp bis {round(kp_max)})"
        en = f"not expected (Kp up to {round(kp_max)})"
        return {"ampel": "keins", "kp_max": kp_max, "satz_de": de, "satz_en": en}
    frei = [w for w in moeglich if w["frei"] is not False]
    b = bestes(frei or moeglich)
    g = b["g"]
    if not frei:
        ampel = "rot"
        de, en = "möglich, aber Nordhimmel bewölkt", "possible, but northern sky cloudy"
    else:
        ampel = "gruen" if b["st"] == 2 else "gelb"
        de = ("lohnt sich: " if ampel == "gruen" else "möglich: ") + beschreibung(g)
        en = ("worth a look: " if ampel == "gruen" else "possible: ") + beschreibung(g, True)
        if ampel == "gelb":
            de, en = de + ", eher auf Fotos", en + ", mostly in photos"
        gute = sorted(w["t"] for w in frei if w["st"] >= b["st"])
        a, z = stunde(gute[0]), (stunde(gute[-1]) + 1) % 24
        de += f", am ehesten {a}–⁠{z} Uhr"
        en += f", best {a:02d}:00–⁠{z:02d}:00"
    return {"ampel": ampel, "kp_max": kp_max, "satz_de": de, "satz_en": en, "zeit": iso(b["t"] + dt.timedelta(minutes=30)),
            "kp": b["kp"], "kp_art": b["art"], "geometrie": g}


# ------------------------------------------------------------------------------------------------------ Eichung

def eichung(ort: dict) -> list[str]:
    """Tabelle fuer das README: Kiel um magnetische Mitternacht je Kp."""
    pol = dipolpol(dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc))
    mb, ml = geo_nach_mag(ort["lat"], ort["lon"], pol)
    # magnetische Mitternacht fuer den Ort im Dezember 2026 suchen
    t0 = dt.datetime(2026, 12, 15, 18, tzinfo=dt.timezone.utc)
    ts = [t0 + dt.timedelta(minutes=10 * i) for i in range(72)]
    tm = min(ts, key=lambda t: min(float(mlt(ml, t, pol)), 24 - float(mlt(ml, t, pol))))
    zeilen = [f"Pol {pol[0]:.2f}° N, {pol[1]:.2f}° O; {ort['name_de']}: Dipol-Breite {float(mb):.1f}°, "
              f"magnetische Mitternacht etwa {tm:%H:%M} UTC",
              "", "| Kp | Grenze (Dipol-Breite) | Richtung | Unterkante max | Oberkante max | Breite am Horizont | Stufe |",
              "|---|---|---|---|---|---|---|"]
    for kp in (4, 5, 6, 6.67, 7, 7.67, 8, 8.67, 9):
        g = modell(ort, kp, tm, pol)
        if not g:
            zeilen.append(f"| {kp:g} | {grenze_kp(kp):.1f}° | – | – | – | – | 0 |")
            continue
        zeilen.append(f"| {kp:g} | {grenze_kp(kp):.1f}° | {richtung(g['az_mitte'])} ({richtung(g['az_von'])}–"
                      f"{richtung(g['az_bis'])}) | {g['unten_max']:.0f}° | {g['oben_max']:.0f}° | {g['breite']:.0f}° | "
                      f"{stufe(g)} |")
    return zeilen


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--aus", type=Path)
    ap.add_argument("--orte", type=Path, help="orte.json (Index aus sat.py); Standard <aus>/orte.json")
    ap.add_argument("--jetzt")
    ap.add_argument("--eichung", action="store_true")
    a = ap.parse_args(argv)
    if a.eichung:
        print("\n".join(eichung({"id": "kiel", "name_de": "Kiel", "lat": 54.3333, "lon": 10.1803})))
        return 0
    jetzt = (dt.datetime.fromisoformat(a.jetzt.replace("Z", "+00:00")) if a.jetzt
             else dt.datetime.now(dt.timezone.utc)).replace(microsecond=0)
    # Orte: Index aus sat.py (nur id und Namen); Koordinaten stehen in der polarlicht.json des letzten Wetterlaufs
    index = json.loads((a.orte or a.aus / "orte.json").read_text(encoding="utf-8"))["orte"]
    daten = {}
    for o in index:
        try:
            daten[o["id"]] = json.loads((a.aus / o["id"] / "polarlicht.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue                                   # ohne Wetterlauf keine Datei; der naechste Wetterlauf legt sie an
    orte = [dict(d["ort"], id=i) for i, d in daten.items()]
    try:
        reihe = kp_reihe(hole(KP_URL))
    except Exception as e:  # noqa: BLE001
        log("WARNUNG Kp-Vorhersage:", e)
        reihe = None
    stand = sonnenwind_stand(jetzt)
    weltraum_datei(a.aus, jetzt, reihe, stand)
    if reihe is None:
        return 1                                       # ohne Kp kein Kurzfristteil; weltraum.json ist trotzdem neu
    wind = None
    if stand and stand["reihe"]:
        z = stand["reihe"][-1]
        wind = {"bz": z[2], "bt": z[3], "v": z[4], "t_mag": z[0], "t_wind": z[0]}
    teil = jetzt_teil(orte, reihe, jetzt, wind=wind)
    for o in orte:
        p = a.aus / o["id"] / "polarlicht.json"
        d = daten[o["id"]]
        d["jetzt"] = teil.get(o["id"])
        d["jetzt_erzeugt"] = iso(jetzt)
        d["kp"] = kp_kurz(reihe, jetzt)
        p.with_name("polarlicht.json.neu").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")),
                                                      encoding="utf-8", newline="\n")
        p.with_name("polarlicht.json.neu").replace(p)
        log(f"Polarlicht jetzt {o['id']}:", "-" if not d["jetzt"] else d["jetzt"]["text_de"] or "nicht sichtbar")
    return 0


def kp_kurz(reihe: list[dict], jetzt: dt.datetime) -> list:
    """Kp-Reihe fuer die Seite: von gestern bis zum Ende der Vorhersage, [t, kp, art]."""
    return [[iso(z["t"]), z["kp"], z["art"]] for z in reihe if z["t"] >= jetzt - dt.timedelta(hours=24)]


if __name__ == "__main__":
    sys.exit(main())
