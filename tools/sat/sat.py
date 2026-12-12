#!/usr/bin/env python3
"""Ueberfluege heller Satelliten fuer Kiel (Year in the Sky, Satelliten Stufe 1).

Holt OMM-Bahndaten von CelesTrak und rechnet mit NASA/NAIF SPICE (SGP4 als SPK Typ 10, Erdorientierung ITRF93,
JPL DE440s) fuer die kommenden Tage:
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
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import spiceypy as sp
from sgp4 import omm
from sgp4.api import Satrec
from sgp4.exporter import export_tle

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
SUCH_S = 60.0            # Gitter fuer die Suche nach Auf- und Untergaengen
R_SCHATTEN = 6378.1366   # Erdkugel fuer den Schattentest
J2000_JD = 2451545.0
NAIF = "https://naif.jpl.nasa.gov/pub/naif/generic_kernels/"
# Datei -> (Pfad bei NAIF, nach wie vielen Tagen neu holen; None = nie)
KERNEL = {"naif0012.tls": ("lsk/naif0012.tls", None),
          "geophysical.ker": ("pck/geophysical.ker", None),
          "earth_latest_high_prec.bpc": ("pck/earth_latest_high_prec.bpc", 7),
          "de440s.bsp": ("spk/planets/de440s.bsp", None)}


def log(*a):
    print(*a, file=sys.stderr, flush=True)


class Zeit:
    """Zeitpunkt(e) als ET (TDB-Sekunden ab J2000), skalar oder als numpy-Feld."""

    def __init__(self, et):
        self.et = np.asarray(et, dtype=float) if np.ndim(et) else float(et)

    @property
    def tt(self):
        """Julianisches Datum (TDB; von TT hoechstens 2 ms verschieden)."""
        return J2000_JD + self.et / 86400.0

    def __len__(self):
        return len(self.et)

    def __getitem__(self, i):
        return Zeit(self.et[i])

    def utc_datetime(self) -> dt.datetime:
        """UTC auf die Sekunde gerundet."""
        return dt.datetime.strptime(sp.et2utc(self.et, "ISOC", 0), "%Y-%m-%dT%H:%M:%S").replace(
            tzinfo=dt.timezone.utc)

    def utc_strftime(self, fmt: str) -> str:
        """Wie bisher: ohne %S im Format auf die volle Minute gerundet."""
        if "%S" in fmt:
            return self.utc_datetime().strftime(fmt)
        d = dt.datetime.strptime(sp.et2utc(self.et + 30.0, "ISOC", 3), "%Y-%m-%dT%H:%M:%S.%f")
        return d.replace(second=0, microsecond=0).strftime(fmt)


def zeit_jd(jd: float) -> Zeit:
    return Zeit((jd - J2000_JD) * 86400.0)


def zeit_iso(text: str) -> Zeit:
    return Zeit(sp.str2et(text.replace("Z", "").replace("+00:00", "")))


def iso(t) -> str:
    """UTC auf die Sekunde gerundet."""
    return t.utc_strftime("%Y-%m-%dT%H:%M:%SZ")


def lade_kernel(ordner: Path, offline: bool = False):
    """SPICE-Kernels bei NAIF holen (fehlend oder zu alt) und laden; bei Netzfehler den alten Stand nehmen."""
    ordner.mkdir(parents=True, exist_ok=True)
    for datei, (pfad, tage) in KERNEL.items():
        z = ordner / datei
        alt = z.exists() and tage is not None and time.time() - z.stat().st_mtime > tage * 86400
        if not offline and (not z.exists() or alt):
            try:
                req = urllib.request.Request(NAIF + pfad, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=300) as r:
                    inhalt = r.read()
                # nur echte Kernel uebernehmen (Binaer DAF/..., Text KPL/...), keine Fehlerseite mit Status 200
                if not inhalt[:8].startswith((b"DAF/", b"KPL/", b"\\begintext", b"NAIF/DAF")) or len(inhalt) < 1000:
                    raise ValueError(f"kein SPICE-Kernel ({inhalt[:16]!r}, {len(inhalt)} Bytes)")
                tmp = z.with_name(z.name + ".neu")
                tmp.write_bytes(inhalt)
                tmp.replace(z)
                log(f"Kernel {datei} geholt ({len(inhalt) // 1024} kB)")
            except Exception as e:  # noqa: BLE001
                log(f"WARNUNG Kernel {datei}: {e}" + ("; nehme den alten Stand" if z.exists() else ""))
        if not z.exists():
            raise FileNotFoundError(f"Kernel fehlt: {z}")
        sp.furnsh(str(z))


def pos(ziel, et, rahmen: str, korrektur: str = "NONE", von: str = "EARTH"):
    """Ort von ziel (NAIF-Name oder -Code) relativ zu von in km; skalar (3,), Feld (3,N)."""
    if np.ndim(et):
        p, _ = sp.spkpos(str(ziel), list(np.asarray(et, dtype=float)), rahmen, korrektur, von)
        return np.asarray(p, dtype=float).reshape(-1, 3).T
    p, _ = sp.spkpos(str(ziel), float(et), rahmen, korrektur, von)
    return np.asarray(p, dtype=float)


def drehung(et):
    """Drehmatrizen J2000 -> ITRF93, Form (N,3,3)."""
    return np.array([sp.pxform("J2000", "ITRF93", float(e)) for e in np.atleast_1d(et)])


def im_licht(r, sonne):
    """Satellit (geozentrisch, (3,N)) in der Sonne? Schatten der Erdkugel, Sonne als Punkt."""
    d = einheit(sonne - r)
    t = -np.sum(r * d, axis=0)
    naechst = r + t * d
    return ~((t > 0) & (np.linalg.norm(naechst, axis=0) < R_SCHATTEN))


# ---------------------------------------------------------------- Bahndaten

def hole(abfrage: dict, daten: Path, max_alter_s: float = 7200.0, offline: bool = False) -> list:
    """OMM-Datensaetze von CelesTrak, hoechstens alle 2 h neu (CelesTrak-Regeln); bei Fehler alter Stand."""
    schluessel = "_".join(f"{k}-{v}" for k, v in sorted(abfrage.items())).replace("/", "")
    datei = daten / "omm" / f"{schluessel}.json"

    def alter_stand() -> list:
        try:
            w = json.loads(datei.read_text(encoding="utf-8"))
            return w if isinstance(w, list) else []
        except Exception as e:  # noqa: BLE001  fehlender oder kaputter Zwischenstand
            if datei.exists():
                log(f"WARNUNG {schluessel}: Zwischenstand unlesbar ({e})")
            return []

    if offline:
        return alter_stand()
    if datei.exists() and time.time() - datei.stat().st_mtime < max_alter_s:
        w = alter_stand()
        if w:
            return w
    url = CELESTRAK + "?" + urllib.parse.urlencode({**abfrage, "FORMAT": "json"})
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=60) as r:
            werte = json.loads(r.read().decode("utf-8"))
        if not isinstance(werte, list) or not all(isinstance(x, dict) and "EPOCH" in x for x in werte):
            raise ValueError("keine Liste von OMM-Datensaetzen")
        if not werte and alter_stand():
            raise ValueError("leere Antwort")   # einen guten Stand nicht mit nichts ueberschreiben
    except Exception as e:  # noqa: BLE001
        w = alter_stand()
        log(f"WARNUNG {schluessel}: {e}; " + ("nehme den alten Stand" if w else "keine Daten"))
        return w
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.write_text(json.dumps(werte), encoding="utf-8", newline="\n")
    return werte


class Satellit:
    """Bahnelemente eines Satelliten; gerechnet wird ueber ein SPK-Segment Typ 10 mit dem NAIF-Code `code`."""
    _naechster = -100000001

    def __init__(self, rec: dict, name: str):
        self.name = name
        s = Satrec()
        omm.initialize(s, rec)
        self.inclo = s.inclo
        l1, l2 = export_tle(s)
        # sechsstellige NORAD-Nummern passen nicht ins TLE-Feld; fuer SGP4 spielt die Nummer keine Rolle
        l1, l2 = l1[:2] + "99999" + l1[7:], l2[:2] + "99999" + l2[7:]
        self.tle = (l1[:68] + pruefsumme(l1), l2[:68] + pruefsumme(l2))
        self.code = Satellit._naechster
        Satellit._naechster -= 1


def pruefsumme(zeile: str) -> str:
    return str(sum(int(c) if c.isdigit() else (1 if c == "-" else 0) for c in zeile[:68]) % 10)


def satellit(rec: dict, name: str) -> Satellit:
    return Satellit(rec, name)


# Teile, die in diesem Lauf wegen eines Fehlers ausgelassen wurden (Satelliten, Orte); main() endet dann mit 3,
# laufen.py veroeffentlicht den Rest und rechnet spaeter noch einmal (dann mit neuen Bahndaten)
UEBERSPRUNGEN: list[str] = []


def ueberspringe(was: str, grund) -> None:
    UEBERSPRUNGEN.append(was)
    log(f"  {was}: uebersprungen ({type(grund).__name__}: {str(grund).strip().splitlines()[0][:120] if str(grund).strip() else ''})")


def omm_plausibel(r: dict, jetzt: dt.datetime) -> str | None:
    """Grund, warum ein OMM-Datensatz unbrauchbar ist, oder None. Grenzen grosszuegig, nur Unsinn faellt raus."""
    try:
        e, n, i, b = (float(r[k]) for k in ("ECCENTRICITY", "MEAN_MOTION", "INCLINATION", "BSTAR"))
        epoche = dt.datetime.fromisoformat(str(r["EPOCH"])).replace(tzinfo=dt.timezone.utc)
        int(r["NORAD_CAT_ID"])
    except (KeyError, TypeError, ValueError) as f:
        return f"Feld fehlt oder kaputt ({f})"
    if not all(math.isfinite(x) for x in (e, n, i, b)):
        return "nicht endliche Werte"
    if not 0.0 <= e < 0.9:
        return f"Exzentrizitaet {e}"
    if not 0.9 < n < 17.5:
        return f"mittlere Bewegung {n} U/d"
    if not 0.0 <= i <= 180.0:
        return f"Neigung {i}"
    if epoche > jetzt + dt.timedelta(days=1):
        return f"Epoche in der Zukunft ({r['EPOCH']})"
    return None


def sicherer_satellit(rec: dict, name: str, jetzt: dt.datetime) -> Satellit | None:
    """Satellit nur aus plausiblen Bahndaten, die SGP4 zur Epoche auch rechnen kann; sonst None (und vermerkt)."""
    grund = omm_plausibel(rec, jetzt)
    if grund:
        ueberspringe(name, ValueError(grund))
        return None
    try:
        s = Satellit(rec, name)
        probe = Satrec.twoline2rv(*s.tle)
        fehler, _r, _v = probe.sgp4(probe.jdsatepoch, probe.jdsatepochF)
        if fehler:
            raise ValueError(f"SGP4-Fehler {fehler} zur Epoche")
        return s
    except Exception as f:  # noqa: BLE001
        ueberspringe(name, f)
        return None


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

    def __init__(self, konfig: dict, eph_ordner: Path, offline: bool = False):
        lade_kernel(eph_ordner, offline)
        self.geophs = [float(sp.bodvcd(399, n, 1)[1][0]) for n in ("J2", "J3", "J4", "KE", "QO", "SO", "ER", "AE")]
        self.spk = eph_ordner / f"satelliten_lauf_{os.getpid()}.bsp"
        # Ziele: NAIF-Name (Mond, Planeten) oder feste Richtung J2000 (Sterne)
        self.ziele = [("mond", "Mond", "Moon", "MOON")]
        for key, de, en in konfig["planeten"]:
            self.ziele.append((de.lower(), de, en, key.upper()))
        for de, en, ra, dec, _v in konfig["sterne"]:
            self.ziele.append((de.lower(), de, en, np.array(sp.radrec(1.0, math.radians(ra), math.radians(dec)))))

    def bahnen(self, sats: list, et_a: float, et_b: float):
        """Alle Satelliten als SPK Typ 10 (SGP4) in eine Lauf-Datei schreiben und laden.
        Liefert die Codes der Satelliten, deren Segment nicht geschrieben werden konnte."""
        self.weg()
        h = sp.spkopn(str(self.spk), "sat", 0)
        kaputt = set()
        for s in sats:
            try:
                ep, el = sp.getelm(1957, list(s.tle))
                sp.spkw10(h, s.code, 399, "J2000", min(et_a, ep) - 3600.0, et_b + 3600.0, "SGP4",
                          self.geophs, 1, list(el), [ep])
            except Exception as f:  # noqa: BLE001
                ueberspringe(s.name, f)
                kaputt.add(s.code)
        sp.spkcls(h)
        sp.furnsh(str(self.spk))
        return kaputt

    def weg(self):
        if self.spk.exists():
            sp.unload(str(self.spk))
            self.spk.unlink()


class Rechnung:
    """Ereignisse fuer einen Ort."""

    def __init__(self, konfig: dict, umg: Umgebung, ort: dict, t_lauf, tage: float | None):
        self.k = konfig
        self.s = konfig["schwellen"]
        self.o = ort
        self.ziele = umg.ziele
        self.st = geo_zu_ecef(ort["lat"], ort["lon"], ort["hoehe"] / 1000.0)      # Beobachter im ITRF93, km
        self.ost, self.nord, self.oben = enu(ort["lat"], ort["lon"])
        self.t_lauf = t_lauf
        self.t0 = zeit_jd(self.t_lauf.tt - 2.0 / 24)
        self.t1 = zeit_jd(self.t_lauf.tt + (tage or self.s["tage"]))
        self.ereignisse: list[dict] = []
        self.transit_features: list[dict] = []
        self.spuren: dict[str, dict] = {}     # Bahnspur am Himmel je Ueberflug (spuren.json)
        self.ketten_stand: list[dict] = []    # je Starlink-Start: Anzahl, Bahnneigung, sichtbare Ketten

    def gitter(self, ta: float, tb: float, schritt_s: float):
        n = max(2, int(math.ceil((tb - ta) * 86400.0 / schritt_s)) + 1)
        return zeit_jd(np.linspace(ta, tb, n))

    # ---- Geometrie am Ort (Richtungen im J2000, Hoehe/Azimut ueber das ITRF93)
    def st_j2000(self, R):
        """Beobachter geozentrisch im J2000, (3,N)."""
        return np.einsum("nji,j->in", R, self.st)

    def altaz(self, v, R):
        """Topozentrische Vektoren im J2000 (3,N) -> Hoehe, Azimut (Grad, geometrisch), Entfernung (km)."""
        w = np.einsum("nij,jn->in", R, v)
        e, n, u = self.ost @ w, self.nord @ w, self.oben @ w
        return (np.degrees(np.arctan2(u, np.hypot(e, n))), np.degrees(np.arctan2(e, n)) % 360.0,
                np.linalg.norm(w, axis=0))

    def topo(self, sat, et):
        """Satellit vom Beobachter aus (J2000, ohne Lichtlaufzeit), geozentrischer Ort, Drehmatrizen."""
        R = drehung(et)
        r = pos(sat.code, et, "J2000")
        return r - self.st_j2000(R), r, R

    def richtung(self, ziel, et: float):
        """Scheinbare Richtung eines Ziels vom Beobachter aus, J2000 (3,)."""
        if not isinstance(ziel, str):
            return ziel
        z, _ = sp.spkcpo(ziel, et, "J2000", "OBSERVER", "LT+S", list(self.st), "EARTH", "ITRF93")
        return np.asarray(z[:3], dtype=float)

    def hoehe_itrf(self, sat, et):
        v = pos(sat.code, et, "ITRF93") - (self.st[:, None] if np.ndim(et) else self.st)
        return np.degrees(np.arcsin(np.clip((self.oben @ v) / np.linalg.norm(v, axis=0), -1, 1)))

    # ---- Ueberfluege
    def durchgaenge(self, sat, schritt_s=SCHRITT_S):
        """Alle Durchgaenge ueber den Horizont mit Bahn-, Sonnen- und Helligkeitsgroessen auf einem Gitter."""
        et = np.append(np.arange(self.t0.et, self.t1.et, SUCH_S), self.t1.et)
        oben = self.hoehe_itrf(sat, et) > 0.0
        start = None
        for i in np.nonzero(oben[1:] != oben[:-1])[0]:
            t = self.horizont(sat, et[i], et[i + 1], oben[i])
            if not oben[i]:
                start = t
            elif start is not None:
                yield self.durchgang(sat, Zeit(start).tt, Zeit(t).tt, schritt_s)
                start = None

    def horizont(self, sat, a: float, b: float, oben_a: bool) -> float:
        """Auf- oder Untergang zwischen a und b (ET) auf 0,01 s genau; geliefert wird die Seite ueber dem Horizont."""
        while b - a > 0.01:
            m = 0.5 * (a + b)
            if (self.hoehe_itrf(sat, m) > 0.0) == oben_a:
                a = m
            else:
                b = m
        return a if oben_a else b

    def durchgang(self, sat, ta, tb, schritt_s):
        tg = self.gitter(ta, tb, schritt_s)
        topo, s, R = self.topo(sat, tg.et)
        alt, az, entf = self.altaz(topo, R)
        st = self.st_j2000(R)
        sonne = pos("SUN", tg.et, "J2000", "LT+S")
        phase = np.radians(winkel_grad(sonne - s, st - s))
        sonne_alt = self.altaz(sonne - st, R)[0]
        return {"t": tg, "alt": alt, "az": az, "entf": entf, "topo": topo, "R": R,
                "licht": im_licht(s, sonne), "sonne_alt": sonne_alt, "phase": phase}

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
        t0_tt = zeit_iso(t0).tt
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
        R_mitte = d["R"][v["im"]:v["im"] + 1]
        richt = d["topo"][:, i0:i1 + 1]
        weit = self.s.get("begegnung_grad_hell", {})   # Mond, Venus, Jupiter: lohnende Fotomotive auch etwas weiter weg
        for key, de, en, koerper in self.ziele:
            grenze = max(self.s["begegnung_grad"], weit.get(key, 0.0))
            zv = self.richtung(koerper, t_mitte.et)[:, None]
            if self.altaz(zv, R_mitte)[0][0] < 0:
                continue
            grob = winkel_grad(richt, zv)
            j = int(np.argmin(grob))
            if grob[j] > grenze + 3.0:
                continue
            tj = d["t"][i0 + j].tt
            tf = self.gitter(tj - 4.0 / 86400, tj + 4.0 / 86400, 0.05)
            topo, s, R = self.topo(sat, tf.et)
            fein = winkel_grad(topo, zv)
            m = int(np.argmin(fein))
            if fein[m] > grenze:
                continue
            if key == "mond" and fein[m] < 0.3:
                continue  # Durchgang vor dem Mond: steht als Transit in der Liste
            alt, az, entf = self.altaz(topo, R)
            sonne = pos("SUN", float(tf.et[m]), "J2000", "LT+S")
            st = self.st_j2000(R[m:m + 1])[:, 0]
            phase = math.radians(float(winkel_grad(sonne - s[:, m], st - s[:, m])))
            mag = float(helligkeit(std_mag, entf[m], phase))
            if not math.isfinite(mag) or mag > self.s["mag_liste"]:
                continue
            self.ereignisse.append({
                "id": f"sat-{info['norad']}-beg-{key}-{tf[m].utc_strftime('%Y%m%dt%H%M')}",
                "typ": "sat", "art": "begegnung",
                "sat": {"norad": info["norad"], "name": sat.name},
                "ziel": {"id": key, "de": de, "en": en},
                "zeiten": {"max": iso(tf[m])},
                "max": {"hoehe": round(float(alt[m]), 1), "azimut": round(float(az[m]), 1)},
                "abstand_grad": round(float(fein[m]), 2),
                "mag": round(mag, 1) if math.isfinite(mag) else None, "mag_spanne": info["spanne"],
                "sicherheit": self.sicherheit(tf[m]),
            })

    # ---- Transits
    def transits(self, sat, info, d):
        rad = self.s["transit_radius_km"]
        o = self.o
        for key, koerper in (("mond", "MOON"), ("sonne", "SUN")):
            mitte = len(d["t"]) // 2
            t_mitte = d["t"][mitte]
            if t_mitte.tt - self.t_lauf.tt > self.s["transit_max_tage"]:
                continue
            zv = self.richtung(koerper, t_mitte.et)[:, None]
            if self.altaz(zv, d["R"][mitte:mitte + 1])[0][0] < 0:
                continue
            grob = winkel_grad(d["topo"], zv)
            # 100 km Versatz des Beobachters verschiebt den Satelliten um bis zu ~rad/Entfernung
            grenze = np.degrees(np.arctan((rad + 30.0) / d["entf"])) + 1.0
            kand = np.nonzero(grob < grenze)[0]
            if kand.size == 0:
                continue
            tj = d["t"][int(kand[np.argmin(grob[kand])])].tt
            tf = self.gitter(tj - 60.0 / 86400, tj + 60.0 / 86400, FEIN_S)
            s = pos(sat.code, tf.et, "ITRF93")
            k = pos(koerper, tf.et, "ITRF93", "LT+S")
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

    def durchgaenge_sicher(self, sat, **kw) -> list:
        """Durchgaenge eines Satelliten; ein unbrauchbarer Bahnsatz (etwa SPICE(BADMECCENTRICITY) bei
        frisch gestarteten Ketten) wird uebersprungen, statt die ganze Rechnung abzubrechen"""
        try:
            return list(self.durchgaenge(sat, **kw))
        except Exception as f:  # noqa: BLE001  (meist SpiceyError, etwa SPICE(BADMECCENTRICITY))
            ueberspringe(sat.name, f)
            return []

    # ---- Ketten frisch gestarteter Satelliten
    def ketten(self, gruppen: list):
        kk = self.k["ketten"]
        for start, praefix, sats in gruppen:
            sicht = []
            for sat in sats:
                for d in self.durchgaenge_sicher(sat, schritt_s=5.0):
                    v = self.sichtbar(d, kk["std_mag"])
                    if v:
                        sicht.append((d["t"][v["i0"]].tt, d["t"][v["i1"]].tt, d, v))
            log(f"  Kette {start}: {len(sats)} Objekte, {len(sicht)} sichtbare Einzelueberfluege")
            n_ev = len(self.ereignisse)
            for h in haufen_bilden(sicht, 30.0, kk["min_sichtbar"], kk["max_spreizung_min"]):
                spreizung = (h[-1][0] - h[0][0]) * 1440.0
                mitte = h[len(h) // 2]
                d, v = mitte[2], mitte[3]
                t_b = zeit_jd(h[0][0]); t_e = zeit_jd(max(x[1] for x in h))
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
                "neigung_grad": round(float(np.degrees(np.median([x.inclo for x in sats]))), 1),
                "sichtbar": len(sicht), "ketten": sum(1 for e in self.ereignisse[n_ev:] if e["art"] == "kette")})

    # ---- Ablauf
    def rechne(self, satelliten: list, gruppen: list):
        for b in satelliten:
            if b["eintrag"]["alter_tage"] > 14:
                continue
            sat, info, std_mag = b["sat"], b["info"], b["eintrag"]["std_mag"]
            n0, nt, sp0 = len(self.ereignisse), len(self.transit_features), set(self.spuren)
            try:
                for d in self.durchgaenge_sicher(sat):
                    v = self.sichtbar(d, std_mag)
                    if v and v["mag"] <= self.s["mag_liste"]:
                        self.ereignisse.append(self.ueberflug_ereignis(sat, info, d, v))
                    if v:
                        self.begegnungen(sat, info, d, v, std_mag)
                    self.transits(sat, info, d)
            except Exception as f:  # noqa: BLE001  nur diesen Satelliten verwerfen, die anderen bleiben
                del self.ereignisse[n0:], self.transit_features[nt:]
                for k in set(self.spuren) - sp0:
                    del self.spuren[k]
                ueberspringe(sat.name, f)
                continue
            log(f"  {sat.name}: {len(self.ereignisse) - n0} Ereignisse")
        n0, nt = len(self.ereignisse), len(self.ketten_stand)
        try:
            self.ketten(gruppen)
        except Exception as f:  # noqa: BLE001
            del self.ereignisse[n0:], self.ketten_stand[nt:]
            ueberspringe("Ketten", f)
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
                       "rechnung": "SGP4 (SPK Typ 10) mit NASA/NAIF SPICE"},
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
        gueltig = zeit_jd(min(self.t1.tt, self.t_lauf.tt + gueltig_tage))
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


def lade_satelliten(konfig: dict, daten: Path, t_lauf, offline: bool):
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
            name = eintrag.get("name") or schoener_name(str(r.get("OBJECT_NAME", "?")))
            sat = sicherer_satellit(r, name, t_lauf.utc_datetime())
            if sat is None:
                continue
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
            satelliten.append({"eintrag": b, "omm": r, "sat": sat,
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
            sats = [s for s in (sicherer_satellit(r, str(r["OBJECT_NAME"]), t_lauf.utc_datetime()) for r in gruppe) if s]
            if sats:
                gruppen.append((start, praefix, sats))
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
        try:
            werte = json.loads(cache.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            log(f"WARNUNG Ortsliste (Zwischenstand) unlesbar: {e}")
    if not isinstance(werte, dict):
        werte = None
    orte = []
    # orte_zusatz (konfig.json): Orte nur fuer /sat/ (z. B. Polarlicht in anderen Laengen), hinter der Ortsliste
    ids = {str(o.get("id")) for o in (werte or {}).get("orte", [])}
    zusatz = [o for o in konfig.get("orte_zusatz", []) if str(o.get("id")) not in ids]
    for o in (werte or {}).get("orte", []) + zusatz:
        try:
            orte.append({"id": str(o["id"]), "name_de": o.get("name_de", o["id"]),
                         "name_en": o.get("name_en", o.get("name_de", o["id"])),
                         "lat": float(o["lat"]), "lon": float(o["lon"]), "hoehe": float(o.get("hoehe", 0)),
                         "tz": o.get("tz", "Europe/Berlin")})
            p = orte[-1]
            if not (-90 <= p["lat"] <= 90 and -180 <= p["lon"] <= 180 and -500 <= p["hoehe"] <= 6000):
                orte.pop()
                raise ValueError(f"Koordinaten unplausibel ({p['lat']}, {p['lon']}, {p['hoehe']} m)")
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
    ap.add_argument("--eph", type=Path, help="Ordner der SPICE-Kernels (Standard: <daten>/eph; fehlende werden bei NAIF geholt)")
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
    umg = Umgebung(konfig, a.eph or a.daten / "eph", a.offline)
    t_lauf = zeit_iso((jetzt or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%S.%f"))
    satelliten, gruppen, bahnen = lade_satelliten(konfig, a.daten, t_lauf, a.offline)
    if not satelliten:
        log("FEHLER: keine Bahndaten, nichts geschrieben")
        return 2
    tage = a.tage or konfig["schwellen"]["tage"]
    kaputt = umg.bahnen([b["sat"] for b in satelliten] + [x for _s, _p, g in gruppen for x in g],
                        t_lauf.et - 86400.0, t_lauf.et + (tage + 1) * 86400.0)
    if kaputt:
        satelliten = [b for b in satelliten if b["sat"].code not in kaputt]
        gruppen = [(s, p, [x for x in g if x.code not in kaputt]) for s, p, g in gruppen]
        gruppen = [x for x in gruppen if x[2]]
    orte = lade_orte(konfig, a.daten, a.orte, a.offline)
    schreibe(a.aus / "bahnen.json", {
        "v": 1, "erzeugt": iso(t_lauf), "quelle": "CelesTrak (celestrak.org), OMM/GP",
        "satelliten": [dict(b["eintrag"], omm=b["omm"]) for b in satelliten],
        "ketten": [{"start": s, "name": p, "anzahl": len(g)} for s, p, g in gruppen]})
    index = []
    try:
        alt_index = {o["id"]: o for o in json.loads((a.aus / "orte.json").read_text(encoding="utf-8"))["orte"]}
    except Exception:  # noqa: BLE001
        alt_index = {}
    for o in orte:
        t_ort = time.time()
        log(f"Ort {o['id']} ({o['lat']:.4f}, {o['lon']:.4f})")
        ziel = a.aus / o["id"]
        try:
            r = Rechnung(konfig, umg, o, t_lauf, a.tage)
            r.rechne(satelliten, gruppen)
            ergebnis = r.ergebnis(bahnen)
            transits = {"type": "FeatureCollection", "features": r.transit_features}
            spuren = {"stand": iso(t_lauf), "spuren": r.spuren}
            ueber = r.ueberfluege(konfig["schwellen"].get("gueltig_tage", 3.0))
        except Exception as f:  # noqa: BLE001  ein Ort bricht nicht alle ab; seine alten Dateien bleiben stehen
            ueberspringe(f"Ort {o['id']}", f)
            if o["id"] in alt_index and (ziel / "satelliten.json").exists():
                index.append(alt_index[o["id"]])
            continue
        schreibe(ziel / "satelliten.json", ergebnis)
        schreibe(ziel / "transits.geojson", transits)
        schreibe(ziel / "spuren.json", spuren)
        schreibe(ziel / "ueberfluege.json", ueber)
        arten: dict[str, int] = {}
        for e in r.ereignisse:
            arten[e["art"]] = arten.get(e["art"], 0) + 1
        log(f"Ort {o['id']}: {len(r.ereignisse)} Ereignisse {arten} in {time.time() - t_ort:.0f} s")
        index.append({"id": o["id"], "name_de": o["name_de"], "name_en": o["name_en"], "standard": o["standard"],
                      "ereignisse": len(r.ereignisse)})
    if not index:
        log("FEHLER: kein Ort gerechnet, nichts veroeffentlicht")
        return 2
    schreibe(a.aus / "orte.json", {"v": 1, "erzeugt": iso(t_lauf), "orte": index})
    umg.weg()
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    log(f"fertig in {time.time() - t_start:.0f} s fuer {len(orte)} Ort(e), Speicher hoechstens {rss:.0f} MB")
    if UEBERSPRUNGEN:
        log("TEILWEISE: uebersprungen: " + ", ".join(sorted(set(UEBERSPRUNGEN))))
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
