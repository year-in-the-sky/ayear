#!/usr/bin/env python3
"""Ueberfluege heller Satelliten fuer Kiel (Year in the Sky, Satelliten Stufe 1).

Holt OMM-Bahndaten von CelesTrak und rechnet mit SGP4 (Skyfield) und DE440s fuer die kommenden Tage:
  - sichtbare Ueberfluege (Satellit in der Sonne, Sonne in Kiel unter -6 Grad, Hoehe ueber 10 Grad),
  - Begegnungen mit Mond, Planeten und hellen Sternen unter 1 Grad waehrend eines sichtbaren Ueberflugs,
  - Durchgaenge vor Mond und Sonne, deren Mittellinie hoechstens 100 km von Kiel entfernt liegt,
  - Ketten frisch gestarteter Starlink-Satelliten.

Aufruf:  python3 sat.py --aus <ordner> [--daten <ordner>] [--tage 10] [--jetzt 2026-12-06T12:00:00Z]
Ergebnis: <aus>/satelliten.json und <aus>/transits.geojson. Zeiten in UTC.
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

import numpy as np
from sgp4 import omm
from sgp4.api import Satrec
from skyfield.api import EarthSatellite, Loader, Star, wgs84
from skyfield.framelib import itrs

HIER = Path(__file__).resolve().parent
CELESTRAK = "https://celestrak.org/NORAD/elements/gp.php"
UA = "year-in-the-sky-sat/1.0 (+https://year-in-the-sky.github.io/sat/)"
A_WGS = 6378.137
B_WGS = 6356.752314245
E2 = 1.0 - (B_WGS / A_WGS) ** 2
R_ERDE = 6371.0
RADIUS = {"mond": 1737.4, "sonne": 695700.0}
SCHRITT_S = 2.0          # Gitter fuer Ueberfluege
SPUR_S = 10.0            # Abstand der Spurpunkte fuer die Himmelskarte
FEIN_S = 0.02            # Gitter fuer Transits


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def iso(t) -> str:
    """UTC auf die Sekunde gerundet."""
    return t.utc_strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- Bahndaten

def hole(abfrage: dict, daten: Path, max_alter_s: float = 7200.0, offline: bool = False) -> list:
    """OMM-Datensaetze von CelesTrak, hoechstens alle 2 h neu (CelesTrak-Regeln); bei Fehler alter Stand."""
    schluessel = "_".join(f"{k}-{v}" for k, v in sorted(abfrage.items())).replace("/", "")
    datei = daten / "omm" / f"{schluessel}.json"
    if offline:
        return json.loads(datei.read_text(encoding="utf-8")) if datei.exists() else []
    if datei.exists() and time.time() - datei.stat().st_mtime < max_alter_s:
        return json.loads(datei.read_text(encoding="utf-8"))
    url = CELESTRAK + "?" + urllib.parse.urlencode({**abfrage, "FORMAT": "json"})
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            werte = json.loads(r.read().decode("utf-8"))
        if not isinstance(werte, list):
            raise ValueError("keine Liste")
    except Exception as e:  # noqa: BLE001
        if datei.exists():
            log(f"WARNUNG {schluessel}: {e}; nehme den alten Stand")
            return json.loads(datei.read_text(encoding="utf-8"))
        log(f"WARNUNG {schluessel}: {e}; keine Daten")
        return []
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_text(json.dumps(werte), encoding="utf-8", newline="\n")
    return werte


def satellit(rec: dict, ts, name: str) -> EarthSatellite:
    s = Satrec()
    omm.initialize(s, rec)
    sat = EarthSatellite.from_satrec(s, ts)
    sat.name = name
    return sat


def schoener_name(objekt: str) -> str:
    n = objekt.strip()
    if n.upper().startswith("BLUEWALKER"):
        return "BlueWalker " + n[len("BLUEWALKER"):].strip(" -_")
    if n.upper().startswith("SPACEMOBILE"):
        return "BlueBird " + n[len("SPACEMOBILE"):].strip(" -_").lstrip("0")
    return n.title()


def nummer(objekt: str) -> int | None:
    ziffern = "".join(ch for ch in objekt.split("-")[-1] if ch.isdigit())
    return int(ziffern) if ziffern else None


# ---------------------------------------------------------------- Geometrie

def einheit(v):
    return v / np.linalg.norm(v, axis=0)


def winkel_grad(u, v):
    """Winkel zwischen Spaltenvektoren (3,N) bzw. (3,) in Grad."""
    c = np.sum(einheit(u) * einheit(v), axis=0)
    return np.degrees(np.arccos(np.clip(c, -1.0, 1.0)))


def ecef_zu_geo(x, y, z):
    ep2 = (A_WGS / B_WGS) ** 2 - 1.0
    p = np.hypot(x, y)
    th = np.arctan2(z * A_WGS, p * B_WGS)
    lat = np.arctan2(z + ep2 * B_WGS * np.sin(th) ** 3, p - E2 * A_WGS * np.cos(th) ** 3)
    return np.degrees(lat), np.degrees(np.arctan2(y, x))


def geo_zu_ecef(lat, lon, h=0.0):
    la, lo = np.radians(lat), np.radians(lon)
    n = A_WGS / np.sqrt(1.0 - E2 * np.sin(la) ** 2)
    return np.array([(n + h) * np.cos(la) * np.cos(lo), (n + h) * np.cos(la) * np.sin(lo),
                     (n * (1.0 - E2) + h) * np.sin(la)])


def enu(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    ost = np.array([-np.sin(lo), np.cos(lo), np.zeros_like(lo)])
    nord = np.array([-np.sin(la) * np.cos(lo), -np.sin(la) * np.sin(lo), np.cos(la)])
    oben = np.array([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])
    return ost, nord, oben


def abstand_km(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = p2 - p1, np.radians(lon2 - lon1)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * R_ERDE * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def richtung_grad(lat1, lon1, lat2, lon2):
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0


def ziel_punkt(lat, lon, richtung, d_km):
    p1, l1, th, d = math.radians(lat), math.radians(lon), math.radians(richtung), d_km / R_ERDE
    p2 = math.asin(math.sin(p1) * math.cos(d) + math.cos(p1) * math.sin(d) * math.cos(th))
    l2 = l1 + math.atan2(math.sin(th) * math.sin(d) * math.cos(p1), math.cos(d) - math.sin(p1) * math.sin(p2))
    return math.degrees(p2), (math.degrees(l2) + 540.0) % 360.0 - 180.0


def strahl_boden(s, k):
    """Strahl von Koerper k durch Satellit s (ITRS km, (3,N)) bis zum Ellipsoid. Liefert Punkt und Trefferflag."""
    d = einheit(s - k)
    f = A_WGS / B_WGS
    s2 = s.copy(); s2[2] *= f
    d2 = d.copy(); d2[2] *= f
    a = np.sum(d2 * d2, axis=0)
    b = 2 * np.sum(s2 * d2, axis=0)
    c = np.sum(s2 * s2, axis=0) - A_WGS ** 2
    disk = b * b - 4 * a * c
    treffer = disk > 0
    lam = (-b - np.sqrt(np.where(treffer, disk, 0))) / (2 * a)
    treffer &= lam > 0
    return s + lam * d, treffer


def helligkeit(std_mag, entf_km, phase_rad):
    """Standardhelligkeit (1000 km, halb beleuchtet) auf Entfernung und Phasenwinkel umrechnen (diffuse Kugel)."""
    f = np.sin(phase_rad) + (np.pi - phase_rad) * np.cos(phase_rad)
    f = np.where(f > 1e-6, f, np.nan)
    return std_mag + 5 * np.log10(entf_km / 1000.0) - 2.5 * np.log10(f)


# ---------------------------------------------------------------- Rechnung

class Umgebung:
    """Ephemeride, Zeitskala und Vergleichsziele; einmal geladen, fuer alle Orte."""

    def __init__(self, konfig: dict, eph_ordner: Path):
        lade = Loader(str(eph_ordner), verbose=False)
        self.eph = lade("de440s.bsp")
        self.ts = lade.timescale(builtin=True)
        self.erde, self.sonne, self.mond = self.eph["earth"], self.eph["sun"], self.eph["moon"]
        self.ziele = [("mond", "Mond", "Moon", self.mond)]
        for key, de, en in konfig["planeten"]:
            self.ziele.append((de.lower(), de, en, self.eph[key]))
        for de, en, ra, dec, _v in konfig["sterne"]:
            self.ziele.append((de.lower(), de, en, Star(ra_hours=ra / 15.0, dec_degrees=dec)))


class Rechnung:
    """Ereignisse fuer einen Ort."""

    def __init__(self, konfig: dict, umg: Umgebung, ort: dict, t_lauf, tage: float | None):
        self.k = konfig
        self.s = konfig["schwellen"]
        self.o = ort
        self.eph, self.ts = umg.eph, umg.ts
        self.erde, self.sonne, self.mond = umg.erde, umg.sonne, umg.mond
        self.ziele = umg.ziele
        self.ort = wgs84.latlon(ort["lat"], ort["lon"], elevation_m=ort["hoehe"])
        self.beob = self.erde + self.ort
        self.t_lauf = t_lauf
        self.t0 = self.ts.tt_jd(self.t_lauf.tt - 2.0 / 24)
        self.t1 = self.ts.tt_jd(self.t_lauf.tt + (tage or self.s["tage"]))
        self.ereignisse: list[dict] = []
        self.transit_features: list[dict] = []
        self.spuren: dict[str, dict] = {}     # Bahnspur am Himmel je Ueberflug (spuren.json)
        self.ketten_stand: list[dict] = []    # je Starlink-Start: Anzahl, Bahnneigung, sichtbare Ketten

    def gitter(self, ta: float, tb: float, schritt_s: float):
        n = max(2, int(math.ceil((tb - ta) * 86400.0 / schritt_s)) + 1)
        return self.ts.tt_jd(np.linspace(ta, tb, n))

    # ---- Ueberfluege
    def durchgaenge(self, sat, schritt_s=SCHRITT_S):
        """Alle Durchgaenge ueber den Horizont mit Bahn-, Sonnen- und Helligkeitsgroessen auf einem Gitter."""
        t, ev = sat.find_events(self.ort, self.t0, self.t1, altitude_degrees=0.0)
        start = None
        for ti, e in zip(t, ev):
            if e == 0:
                start = ti
            elif e == 2 and start is not None:
                yield self.durchgang(sat, start.tt, ti.tt, schritt_s)
                start = None

    def durchgang(self, sat, ta, tb, schritt_s):
        tg = self.gitter(ta, tb, schritt_s)
        topo = (sat - self.ort).at(tg)
        alt, az, entf = topo.altaz()
        geo = sat.at(tg)
        sonne_geo = self.erde.at(tg).observe(self.sonne).position.km
        beob_geo = self.ort.at(tg).position.km
        s = geo.position.km
        phase = np.radians(winkel_grad(sonne_geo - s, beob_geo - s))
        sonne_alt = self.beob.at(tg).observe(self.sonne).apparent().altaz()[0].degrees
        return {"t": tg, "alt": alt.degrees, "az": az.degrees, "entf": entf.km, "topo": topo.position.km,
                "licht": geo.is_sunlit(self.eph), "sonne_alt": sonne_alt, "phase": phase}

    def sichtbar(self, d, std_mag):
        maske = d["licht"] & (d["sonne_alt"] < self.s["sonne_max"]) & (d["alt"] >= self.s["min_hoehe"])
        idx = np.nonzero(maske)[0]
        if idx.size == 0:
            return None
        i0, i1 = int(idx[0]), int(idx[-1])
        im = i0 + int(np.argmax(d["alt"][i0:i1 + 1]))
        mag = helligkeit(std_mag, d["entf"][i0:i1 + 1], d["phase"][i0:i1 + 1])
        mag = np.where(maske[i0:i1 + 1], mag, np.nan)
        if np.all(np.isnan(mag)):
            return None
        schatten = None
        n = len(d["alt"])
        if i1 < n - 1 and d["alt"][i1 + 1] >= self.s["min_hoehe"] and not d["licht"][i1 + 1]:
            schatten = "eintritt"
        elif i0 > 0 and d["alt"][i0 - 1] >= self.s["min_hoehe"] and not d["licht"][i0 - 1]:
            schatten = "austritt"
        return {"i0": i0, "i1": i1, "im": im, "mag": float(np.nanmin(mag)), "schatten": schatten,
                "beginn_grund": self.grund(d, i0 - 1), "ende_grund": self.grund(d, i1 + 1)}

    def grund(self, d, i):
        """Warum der sichtbare Teil an Gitterpunkt i (Nachbar des ersten/letzten sichtbaren) nicht weitergeht."""
        if i < 0 or i >= len(d["alt"]) or d["alt"][i] < self.s["min_hoehe"]:
            return "horizont"
        if not d["licht"][i]:
            return "schatten"
        return "daemmerung"

    @staticmethod
    def punkt(d, i):
        return {"hoehe": round(float(d["alt"][i]), 1), "azimut": round(float(d["az"][i]), 1)}

    def sicherheit(self, t) -> str:
        tage = t.tt - self.t_lauf.tt
        return "gut" if tage <= self.s["transit_gut_tage"] else "vorlaeufig"

    def spur(self, d, v, schritt=SPUR_S):
        """Spur am Himmel: beleuchteter Teil ueber dem Horizont rund um den sichtbaren Abschnitt, alle `schritt` s.
        Punkte [s ab t0 (0,1 s), Azimut*10, Hoehe*10] (geometrische Hoehe, ohne Refraktion); i0, im, i1 sind immer dabei."""
        n = len(d["alt"])
        oben = d["licht"] & (d["alt"] >= 0.0)
        a, b = v["i0"], v["i1"]
        while a > 0 and oben[a - 1]:
            a -= 1
        while b < n - 1 and oben[b + 1]:
            b += 1
        tage = d["t"].tt
        t0 = iso(d["t"][a])                       # auf volle Sekunden gerundet; Punktzeiten relativ dazu
        t0_tt = self.ts.from_datetime(dt.datetime.fromisoformat(t0.replace("Z", "+00:00"))).tt
        sek = (tage - t0_tt) * 86400.0
        schritt_i = max(1, int(round(schritt / ((tage[1] - tage[0]) * 86400.0)))) if n > 1 else 1
        idx = sorted(set(range(a, b + 1, schritt_i)) | {a, b, v["i0"], v["im"], v["i1"]})
        def warum(i):
            return "horizont" if i < 0 or i >= n or d["alt"][i] < 0.0 else "schatten"
        return {"t0": t0, "von": warum(a - 1), "bis": warum(b + 1),
                "p": [[round(float(sek[i]), 1), int(round(float(d["az"][i]) * 10)), int(round(float(d["alt"][i]) * 10))]
                      for i in idx]}

    def ueberflug_ereignis(self, sat, info, d, v):
        t_max = d["t"][v["im"]]
        eid = f"sat-{info['norad']}-{t_max.utc_strftime('%Y%m%dt%H%M')}"
        self.spuren[eid] = self.spur(d, v)
        return {
            "id": eid,
            "typ": "sat", "art": "ueberflug",
            "sat": {"norad": info["norad"], "name": sat.name},
            "zeiten": {"beginn": iso(d["t"][v["i0"]]), "max": iso(t_max), "ende": iso(d["t"][v["i1"]])},
            "beginn": self.punkt(d, v["i0"]), "max": self.punkt(d, v["im"]), "ende": self.punkt(d, v["i1"]),
            "entfernung_km": round(float(d["entf"][v["im"]])),
            "mag": round(v["mag"], 1), "mag_spanne": info["spanne"],
            "schatten": v["schatten"], "beginn_grund": v["beginn_grund"], "ende_grund": v["ende_grund"],
            "sicherheit": "gut" if t_max.tt - self.t_lauf.tt <= 3.0 else "vorlaeufig",
        }

    # ---- Begegnungen
    def begegnungen(self, sat, info, d, v, std_mag):
        i0, i1 = v["i0"], v["i1"]
        t_mitte = d["t"][v["im"]]
        richt = d["topo"][:, i0:i1 + 1]
        for key, de, en, koerper in self.ziele:
            ziel = self.beob.at(t_mitte).observe(koerper).apparent()
            z_alt = ziel.altaz()[0].degrees
            if z_alt < 0:
                continue
            zv = ziel.position.km[:, None]
            grob = winkel_grad(richt, zv)
            j = int(np.argmin(grob))
            if grob[j] > self.s["begegnung_grad"] + 3.0:
                continue
            tj = d["t"][i0 + j].tt
            tf = self.gitter(tj - 4.0 / 86400, tj + 4.0 / 86400, 0.05)
            topo = (sat - self.ort).at(tf)
            fein = winkel_grad(topo.position.km, zv)
            m = int(np.argmin(fein))
            if fein[m] > self.s["begegnung_grad"]:
                continue
            if key == "mond" and fein[m] < 0.3:
                continue  # Durchgang vor dem Mond: steht als Transit in der Liste
            alt, az, entf = topo.altaz()
            g = sat.at(tf[m])
            phase = math.radians(float(winkel_grad(
                self.erde.at(tf[m]).observe(self.sonne).position.km - g.position.km,
                self.ort.at(tf[m]).position.km - g.position.km)))
            mag = float(helligkeit(std_mag, entf.km[m], phase))
            if not math.isfinite(mag) or mag > self.s["mag_liste"]:
                continue
            self.ereignisse.append({
                "id": f"sat-{info['norad']}-beg-{key}-{tf[m].utc_strftime('%Y%m%dt%H%M')}",
                "typ": "sat", "art": "begegnung",
                "sat": {"norad": info["norad"], "name": sat.name},
                "ziel": {"id": key, "de": de, "en": en},
                "zeiten": {"max": iso(tf[m])},
                "max": {"hoehe": round(float(alt.degrees[m]), 1), "azimut": round(float(az.degrees[m]), 1)},
                "abstand_grad": round(float(fein[m]), 2),
                "mag": round(mag, 1) if math.isfinite(mag) else None, "mag_spanne": info["spanne"],
                "sicherheit": self.sicherheit(tf[m]),
            })

    # ---- Transits
    def transits(self, sat, info, d):
        rad = self.s["transit_radius_km"]
        o = self.o
        for key, koerper in (("mond", self.mond), ("sonne", self.sonne)):
            t_mitte = d["t"][len(d["t"]) // 2]
            if t_mitte.tt - self.t_lauf.tt > self.s["transit_max_tage"]:
                continue
            ziel = self.beob.at(t_mitte).observe(koerper).apparent()
            if ziel.altaz()[0].degrees < 0:
                continue
            grob = winkel_grad(d["topo"], ziel.position.km[:, None])
            # 100 km Versatz des Beobachters verschiebt den Satelliten um bis zu ~rad/Entfernung
            grenze = np.degrees(np.arctan((rad + 30.0) / d["entf"])) + 1.0
            kand = np.nonzero(grob < grenze)[0]
            if kand.size == 0:
                continue
            tj = d["t"][int(kand[np.argmin(grob[kand])])].tt
            tf = self.gitter(tj - 60.0 / 86400, tj + 60.0 / 86400, FEIN_S)
            s = sat.at(tf).frame_xyz(itrs).km
            k = self.erde.at(tf).observe(koerper).apparent().frame_xyz(itrs).km
            g, treffer = strahl_boden(s, k)
            lat, lon = ecef_zu_geo(*g)
            ost, nord, oben = enu(lat, lon)
            u = einheit(k - g)
            k_alt = np.degrees(np.arcsin(np.clip(np.sum(oben * u, axis=0), -1, 1)))
            gueltig = treffer & (k_alt >= self.s["transit_koerper_min_hoehe"])
            if not gueltig.any():
                continue
            dist = np.where(gueltig, abstand_km(o["lat"], o["lon"], lat, lon), np.inf)
            c = int(np.argmin(dist))
            if dist[c] > rad:
                continue
            self.transit_ereignis(sat, info, key, tf, s, k, lat, lon, k_alt, ost, nord, u, gueltig, dist, c)

    def min_abstand_von(self, q, s, k):
        """Kleinster Winkel Satellit-Koerper von Bodenpunkt q (ITRS km) aus, ueber die Zeitreihe s, k."""
        return winkel_grad(s - q[:, None], k - q[:, None])

    def halbbreite(self, lat_c, lon_c, quer, s, k, rho_grad):
        """Abstand quer zur Mittellinie, bei dem der Satellit gerade noch den Rand des Koerpers streift."""
        def drin(x):
            la, lo = ziel_punkt(lat_c, lon_c, quer, x)
            return float(np.min(self.min_abstand_von(geo_zu_ecef(la, lo), s, k))) < rho_grad
        if not drin(0.0):
            return 0.0
        a, b = 0.0, 1.0
        while drin(b) and b < 200.0:
            a, b = b, b * 2
        for _ in range(20):
            m = 0.5 * (a + b)
            a, b = (m, b) if drin(m) else (a, m)
        return 0.5 * (a + b)

    def transit_ereignis(self, sat, info, key, tf, s, k, lat, lon, k_alt, ost, nord, u, gueltig, dist, c):
        o = self.o
        lat_c, lon_c = float(lat[c]), float(lon[c])
        # Zeitfenster um die Mitte fuer Breite und Dauer (Durchgang dauert unter 2 s)
        w = slice(max(0, c - 150), min(len(tf), c + 151))
        sw, kw = s[:, w], k[:, w]
        g_c = geo_zu_ecef(lat_c, lon_c)
        rho = math.degrees(math.asin(RADIUS[key] / float(np.linalg.norm(k[:, c] - g_c))))
        nb = [i for i in (c - 25, c + 25) if 0 <= i < len(tf) and gueltig[i]]
        if len(nb) == 2:
            bahn = richtung_grad(float(lat[nb[0]]), float(lon[nb[0]]), float(lat[nb[1]]), float(lon[nb[1]]))
        else:
            bahn = 0.0
        w_links = self.halbbreite(lat_c, lon_c, (bahn - 90.0) % 360.0, sw, kw, rho)
        w_rechts = self.halbbreite(lat_c, lon_c, (bahn + 90.0) % 360.0, sw, kw, rho)
        sep_c = self.min_abstand_von(g_c, sw, kw)
        dauer = float(np.count_nonzero(sep_c < rho)) * FEIN_S
        kiel = geo_zu_ecef(o["lat"], o["lon"], o["hoehe"] / 1000.0)
        kiel_min = float(np.min(self.min_abstand_von(kiel, s, k)))
        az = math.degrees(math.atan2(float(np.dot(ost[:, c], u[:, c])), float(np.dot(nord[:, c], u[:, c])))) % 360
        t_c = tf[c]
        eid = f"sat-{info['norad']}-transit-{key}-{t_c.utc_strftime('%Y%m%dt%H%M')}"
        # Mittellinie im Umkreis von 1,6 x Radius, ausgeduennt
        nah = np.nonzero(gueltig & (dist <= 1.6 * self.s["transit_radius_km"]))[0]
        schritt = max(1, len(nah) // 150)
        linie = [[round(float(lon[i]), 4), round(float(lat[i]), 4)] for i in nah[::schritt]]
        if nah.size and linie[-1] != [round(float(lon[nah[-1]]), 4), round(float(lat[nah[-1]]), 4)]:
            linie.append([round(float(lon[nah[-1]]), 4), round(float(lat[nah[-1]]), 4)])
        halb = 0.5 * (w_links + w_rechts)
        rand_l, rand_r = [], []
        for x, y in linie:
            rand_l.append(list(reversed([round(v, 4) for v in ziel_punkt(y, x, (bahn - 90) % 360, w_links)])))
            rand_r.append(list(reversed([round(v, 4) for v in ziel_punkt(y, x, (bahn + 90) % 360, w_rechts)])))
        if len(linie) >= 2:
            self.transit_features.append({"type": "Feature", "properties": {"id": eid, "teil": "streifen"},
                                          "geometry": {"type": "Polygon",
                                                       "coordinates": [rand_l + rand_r[::-1] + [rand_l[0]]]}})
            self.transit_features.append({"type": "Feature", "properties": {"id": eid, "teil": "mittellinie"},
                                          "geometry": {"type": "LineString", "coordinates": linie}})
        self.ereignisse.append({
            "id": eid, "typ": "sat", "art": f"transit_{key}",
            "sat": {"norad": info["norad"], "name": sat.name},
            "zeiten": {"max": iso(t_c)},
            "koerper": {"hoehe": round(float(k_alt[c]), 1), "azimut": round(az, 1)},
            "ort_naechst": {"lat": round(lat_c, 4), "lon": round(lon_c, 4)},
            "abstand_ort_km": round(float(dist[c]), 1),
            "richtung_vom_ort": round(richtung_grad(o["lat"], o["lon"], lat_c, lon_c)),
            "breite_km": round(2 * halb, 1),
            "dauer_s": round(dauer, 2),
            "entfernung_km": round(float(np.linalg.norm(s[:, c] - g_c))),
            "ort_im_streifen": kiel_min < rho,
            "ort_abstand_grad": round(kiel_min, 2),
            "karte": eid if len(linie) >= 2 else None,
            "sicherheit": self.sicherheit(t_c),
        })

    # ---- Ketten frisch gestarteter Satelliten
    def ketten(self, gruppen: list):
        kk = self.k["ketten"]
        for start, praefix, sats in gruppen:
            sicht = []
            for sat in sats:
                for d in self.durchgaenge(sat, schritt_s=5.0):
                    v = self.sichtbar(d, kk["std_mag"])
                    if v:
                        sicht.append((d["t"][v["i0"]].tt, d["t"][v["i1"]].tt, d, v))
            log(f"  Kette {start}: {len(sats)} Objekte, {len(sicht)} sichtbare Einzelueberfluege")
            n_ev = len(self.ereignisse)
            for h in haufen_bilden(sicht, 30.0, kk["min_sichtbar"], kk["max_spreizung_min"]):
                spreizung = (h[-1][0] - h[0][0]) * 1440.0
                mitte = h[len(h) // 2]
                d, v = mitte[2], mitte[3]
                t_b = self.ts.tt_jd(h[0][0]); t_e = self.ts.tt_jd(max(x[1] for x in h))
                self.ereignisse.append({
                    "id": f"sat-kette-{start}-{t_b.utc_strftime('%Y%m%dt%H%M')}",
                    "typ": "sat", "art": "kette",
                    "sat": {"norad": None, "name": f"{praefix} {start}"},
                    "zeiten": {"beginn": iso(t_b), "max": iso(d["t"][v["im"]]), "ende": iso(t_e)},
                    "beginn": self.punkt(d, v["i0"]), "max": self.punkt(d, v["im"]), "ende": self.punkt(d, v["i1"]),
                    "beginn_grund": v["beginn_grund"], "ende_grund": v["ende_grund"],
                    "anzahl": len(h), "spreizung_min": round(spreizung, 1),
                    "mag": round(min(x[3]["mag"] for x in h), 1), "mag_spanne": kk["spanne"],
                    "sicherheit": "vorlaeufig",
                })
            self.ketten_stand.append({
                "start": start, "name": praefix, "anzahl": len(sats),
                "neigung_grad": round(float(np.degrees(np.median([x.model.inclo for x in sats]))), 1),
                "sichtbar": len(sicht), "ketten": sum(1 for e in self.ereignisse[n_ev:] if e["art"] == "kette")})

    # ---- Ablauf
    def rechne(self, satelliten: list, gruppen: list):
        for b in satelliten:
            if b["eintrag"]["alter_tage"] > 14:
                continue
            sat, info, std_mag = b["sat"], b["info"], b["eintrag"]["std_mag"]
            n0 = len(self.ereignisse)
            for d in self.durchgaenge(sat):
                v = self.sichtbar(d, std_mag)
                if v and v["mag"] <= self.s["mag_liste"]:
                    self.ereignisse.append(self.ueberflug_ereignis(sat, info, d, v))
                if v:
                    self.begegnungen(sat, info, d, v, std_mag)
                self.transits(sat, info, d)
            log(f"  {sat.name}: {len(self.ereignisse) - n0} Ereignisse")
        n0 = len(self.ereignisse)
        self.ketten(gruppen)
        log(f"  Ketten: {len(self.ereignisse) - n0} Ereignisse")
        self.ereignisse.sort(key=lambda e: e["zeiten"].get("beginn", e["zeiten"]["max"]))

    def ort_kurz(self) -> dict:
        o = self.o
        return {"id": o["id"], "name": o["name_de"], "name_de": o["name_de"], "name_en": o["name_en"],
                "lat": o["lat"], "lon": o["lon"], "hoehe": o["hoehe"], "tz": o.get("tz", "Europe/Berlin")}

    def ergebnis(self, bahnen: list) -> dict:
        return {
            "v": 1,
            "stand": iso(self.t_lauf),
            "quelle": {"bahndaten": "CelesTrak (celestrak.org), OMM/GP", "ephemeride": "JPL DE440s",
                       "rechnung": "SGP4 mit Skyfield"},
            "ort": self.ort_kurz(),
            "zeitraum": {"beginn": iso(self.t0), "ende": iso(self.t1)},
            "schwellen": self.s,
            "bahnen": bahnen,
            "ereignisse": self.ereignisse,
            "ketten_stand": self.ketten_stand,
        }

    def ueberfluege(self, gueltig_tage: float) -> dict:
        """Kurzform fuer die Startseite (Format der Konzept-Session, neubau-seite-2027.md), plus Zusatzfelder."""
        liste = []
        for e in self.ereignisse:
            if e["art"] not in ("ueberflug", "kette"):
                continue
            liste.append({
                "name": e["sat"]["name"], "art": e["art"], "norad": e["sat"]["norad"],
                "beginn": e["zeiten"]["beginn"], "max": e["zeiten"]["max"], "ende": e["zeiten"]["ende"],
                "mag": e["mag"], "hoehe_max": round(e["max"]["hoehe"]),
                "von": richtung_de(e["beginn"]["azimut"]), "bis": richtung_de(e["ende"]["azimut"]),
                "von_az": round(e["beginn"]["azimut"]), "bis_az": round(e["ende"]["azimut"]),
                "schatten": e.get("schatten"), "beginn_grund": e.get("beginn_grund"),
                "ende_grund": e.get("ende_grund"), "sicherheit": e["sicherheit"],
            })
        gueltig = self.ts.tt_jd(min(self.t1.tt, self.t_lauf.tt + gueltig_tage))
        return {"v": 1, "erzeugt": iso(self.t_lauf), "gueltig_bis": iso(gueltig),
                "ort": {"id": self.o["id"], "name_de": self.o["name_de"], "name_en": self.o["name_en"]},
                "ueberfluege": liste}


# ---------------------------------------------------------------- Bahndaten und Orte laden

RICHT_DE = ["N", "NNO", "NO", "ONO", "O", "OSO", "SO", "SSO", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


def richtung_de(az: float) -> str:
    return RICHT_DE[int(round(az / 22.5)) % 16]


def haufen_bilden(sicht: list, fenster_min: float, min_anzahl: int, max_spreizung_min: float) -> list:
    """Sichtbare Einzelueberfluege (beginn_tt, ende_tt, ...) zu Ketten zusammenfassen.

    Ein Haufen umfasst alle Ueberfluege, die hoechstens fenster_min nach dem ersten des Haufens beginnen. Als Kette
    gilt ein Haufen mit mindestens min_anzahl Ueberfluegen, deren Beginn hoechstens max_spreizung_min auseinander liegt.
    """
    sicht = sorted(sicht, key=lambda x: x[0])
    haufen, akt = [], []
    for x in sicht:
        if akt and x[0] - akt[0][0] > fenster_min / 1440.0:
            haufen.append(akt)
            akt = []
        akt.append(x)
    if akt:
        haufen.append(akt)
    return [h for h in haufen
            if len(h) >= min_anzahl and (h[-1][0] - h[0][0]) * 1440.0 <= max_spreizung_min]


def lade_satelliten(konfig: dict, daten: Path, ts, t_lauf, offline: bool):
    """Kernsatelliten und Kettengruppen einmal fuer alle Orte; dazu die ortsunabhaengige Bahnliste."""
    satelliten, bahnen = [], []
    for eintrag in konfig["satelliten"]:
        recs = hole(eintrag["abfrage"], daten, offline=offline)
        muster = eintrag.get("name_muster")
        if muster:
            recs = [r for r in recs if muster in str(r.get("OBJECT_NAME", "")).upper()
                    and " DEB" not in str(r.get("OBJECT_NAME", "")).upper()
                    and "R/B" not in str(r.get("OBJECT_NAME", "")).upper()]
        for r in recs:
            name = eintrag.get("name") or schoener_name(r["OBJECT_NAME"])
            epoche = dt.datetime.fromisoformat(r["EPOCH"]).replace(tzinfo=dt.timezone.utc)
            alter = (t_lauf.utc_datetime() - epoche).total_seconds() / 86400.0
            std_mag = eintrag["std_mag"]
            ab = eintrag.get("std_mag_ab_nummer")
            if ab and (nummer(r["OBJECT_NAME"]) or 0) >= ab[0]:
                std_mag = ab[1]
            b = {"norad": int(r["NORAD_CAT_ID"]), "name": name, "objekt": r["OBJECT_NAME"],
                 "epoche": epoche.strftime("%Y-%m-%dT%H:%M:%SZ"), "alter_tage": round(alter, 2),
                 "std_mag": std_mag, "spanne": eintrag["spanne"]}
            bahnen.append(b)
            if alter > 14:
                log(f"WARNUNG {name}: Bahndaten {alter:.1f} Tage alt, uebersprungen")
            satelliten.append({"eintrag": b, "omm": r, "sat": satellit(r, ts, name),
                               "info": {"norad": b["norad"], "spanne": eintrag["spanne"]}})
    kk = konfig["ketten"]
    praefixe = tuple(kk["name_beginnt"])
    starts: dict[str, list] = {}
    for r in hole(kk["abfrage"], daten, offline=offline):
        n = str(r.get("OBJECT_NAME", "")).upper()
        if n.startswith(praefixe):
            starts.setdefault(str(r.get("OBJECT_ID", ""))[:8], []).append(r)
    gruppen = []
    for start, gruppe in sorted(starts.items()):
        if len(gruppe) >= kk["min_anzahl"]:
            praefix = gruppe[0]["OBJECT_NAME"].split()[0].split("-")[0].title()
            gruppen.append((start, praefix, [satellit(r, ts, r["OBJECT_NAME"]) for r in gruppe]))
    return satelliten, gruppen, bahnen


def lade_orte(konfig: dict, daten: Path, orte_datei: Path | None, offline: bool) -> list:
    """Ortsliste aus data/orte.json (Datei, sonst URL aus der Konfiguration, sonst letzter Stand, sonst Kiel)."""
    werte = None
    cache = daten / "orte.json"
    if orte_datei:
        werte = json.loads(orte_datei.read_text(encoding="utf-8"))
    elif konfig.get("orte_url") and not offline:
        try:
            req = urllib.request.Request(konfig["orte_url"], headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                werte = json.loads(r.read().decode("utf-8"))
            cache.write_text(json.dumps(werte, ensure_ascii=False), encoding="utf-8", newline="\n")
        except Exception as e:  # noqa: BLE001
            log(f"WARNUNG Ortsliste {konfig['orte_url']}: {e}")
    if werte is None and cache.exists():
        werte = json.loads(cache.read_text(encoding="utf-8"))
    orte = []
    for o in (werte or {}).get("orte", []):
        try:
            orte.append({"id": str(o["id"]), "name_de": o.get("name_de", o["id"]),
                         "name_en": o.get("name_en", o.get("name_de", o["id"])),
                         "lat": float(o["lat"]), "lon": float(o["lon"]), "hoehe": float(o.get("hoehe", 0)),
                         "tz": o.get("tz", "Europe/Berlin")})
        except (KeyError, TypeError, ValueError) as e:
            log(f"WARNUNG Ort uebersprungen ({e}): {o!r}"[:200])
    ok = [o for o in orte if all(c.isalnum() or c == "-" for c in o["id"]) and o["id"] == o["id"].lower()]
    if not ok:
        ok = [konfig["ort"]]
    standard = (werte or {}).get("standard") or ok[0]["id"]
    if standard not in {o["id"] for o in ok}:
        standard = ok[0]["id"]
    return [dict(o, standard=(o["id"] == standard)) for o in ok]


def schreibe(pfad: Path, werte):
    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = pfad.with_name(pfad.name + ".neu")
    tmp.write_text(json.dumps(werte, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    tmp.replace(pfad)


def main(argv=None) -> int:
    import resource
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--aus", required=True, type=Path)
    ap.add_argument("--daten", type=Path, default=HIER / "daten")
    ap.add_argument("--eph", type=Path, help="Ordner mit de440s.bsp (Standard: <daten>/eph)")
    ap.add_argument("--konfig", type=Path, default=HIER / "konfig.json")
    ap.add_argument("--orte", type=Path, help="Ortsliste (Format data/orte.json); sonst orte_url bzw. letzter Stand")
    ap.add_argument("--tage", type=float)
    ap.add_argument("--jetzt", help="Rechenzeitpunkt (ISO, UTC), sonst jetzt")
    ap.add_argument("--offline", action="store_true", help="nur zwischengespeicherte Bahndaten nehmen")
    a = ap.parse_args(argv)
    jetzt = dt.datetime.fromisoformat(a.jetzt.replace("Z", "+00:00")) if a.jetzt else None
    konfig = json.loads(a.konfig.read_text(encoding="utf-8"))
    a.daten.mkdir(parents=True, exist_ok=True)
    a.aus.mkdir(parents=True, exist_ok=True)
    t_start = time.time()
    umg = Umgebung(konfig, a.eph or a.daten / "eph")
    t_lauf = umg.ts.from_datetime(jetzt or dt.datetime.now(dt.timezone.utc))
    satelliten, gruppen, bahnen = lade_satelliten(konfig, a.daten, umg.ts, t_lauf, a.offline)
    if not satelliten:
        log("FEHLER: keine Bahndaten, nichts geschrieben")
        return 2
    orte = lade_orte(konfig, a.daten, a.orte, a.offline)
    schreibe(a.aus / "bahnen.json", {
        "v": 1, "erzeugt": iso(t_lauf), "quelle": "CelesTrak (celestrak.org), OMM/GP",
        "satelliten": [dict(b["eintrag"], omm=b["omm"]) for b in satelliten],
        "ketten": [{"start": s, "name": p, "anzahl": len(g)} for s, p, g in gruppen]})
    index = []
    for o in orte:
        t_ort = time.time()
        log(f"Ort {o['id']} ({o['lat']:.4f}, {o['lon']:.4f})")
        r = Rechnung(konfig, umg, o, t_lauf, a.tage)
        r.rechne(satelliten, gruppen)
        ziel = a.aus / o["id"]
        schreibe(ziel / "satelliten.json", r.ergebnis(bahnen))
        schreibe(ziel / "transits.geojson", {"type": "FeatureCollection", "features": r.transit_features})
        schreibe(ziel / "spuren.json", {"stand": iso(t_lauf), "spuren": r.spuren})
        schreibe(ziel / "ueberfluege.json", r.ueberfluege(konfig["schwellen"].get("gueltig_tage", 3.0)))
        arten: dict[str, int] = {}
        for e in r.ereignisse:
            arten[e["art"]] = arten.get(e["art"], 0) + 1
        log(f"Ort {o['id']}: {len(r.ereignisse)} Ereignisse {arten} in {time.time() - t_ort:.0f} s")
        index.append({"id": o["id"], "name_de": o["name_de"], "name_en": o["name_en"], "standard": o["standard"],
                      "ereignisse": len(r.ereignisse)})
    schreibe(a.aus / "orte.json", {"v": 1, "erzeugt": iso(t_lauf), "orte": index})
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    log(f"fertig in {time.time() - t_start:.0f} s fuer {len(orte)} Ort(e), Speicher hoechstens {rss:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
