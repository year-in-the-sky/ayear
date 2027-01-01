#!/usr/bin/env python3
"""
ereignisse.py <CSV_ORDNER> <JAHR> <AUSGABE_ORDNER> [--ort kiel] [--orte data/orte.json] [--auswahl DATEI]
(Standard fuer --auswahl: auswahl/auswahl_<ort>_<J>.json neben diesem Skript, {"dazu": [ids], "weg": [ids]})
Der Ort kommt aus der Ortsliste (Kennung, Kuerzel der Rechnung, Namen, Zeitzone); ein neuer Ort braucht nur seine
eigenen CSVs, die ortsunabhaengigen Teile (Meteortabelle, Finsternispfade) bleiben.

Ereigniskatalog eines Jahres fuer die Webseite, aus den CSVs der Rechenlaeufe (nichts wird neu gerechnet ausser
Meteorstrom-Radiant und Sonnenlaenge):
  ECLIPSE_<S>_<J>.csv (S = kuerzel des Orts), OCCULT_<S>_<J>.csv, ASTEROIDS_<S>_<J>.csv, COMETS_<S>_<J>.csv, DARK_<S>_<J>.csv,
  WEB_<S>_<J>.json (Planeten, Mond, Daemmerung, Positionen) und meteore_imo.csv (neben diesem Skript).
Ausgabe im AUSGABE_ORDNER:
  ereignisse_<ort>_<J>.json    alle Ereignisse mit Filterattributen (Helligkeit, Ausruestung), Rang, Hoehepunkte
  ereignisse_<ort>_<J>_de.ics, _en.ics   Kalender (vom Ort aus beobachtbare Ereignisse ab Rang 0,4)
  heute_<ort>_<J>.json         klein: je Nacht Dunkelheit/Mond/Planeten und die wichtigsten Ereignisse (Startseite)
Prueft die Eingaben (Kopfzeilen, Anzahl Vollmonde/Finsternisse, eindeutige IDs, verschwundene IDs gegenueber
einem vorhandenen ereignisse_<ort>_<J>.json, IDs in der Auswahl) und bricht bei Fehlern ab.
Nur Standardbibliothek. Zeiten intern UTC; Anzeige in der Zeitzone des Orts (zeit.py).
"""
import argparse
import collections
import csv
import datetime as dt
import json
import math
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from zeit import ortszeit, setze_zone, utc_aus_text  # noqa: E402
import texte  # noqa: E402
from texte import titel_text, richtung  # noqa: E402

HIER = pathlib.Path(__file__).parent
KML_ORDNER = []          # wo SOFI_<YYYYMMDD>.kml liegen kann (charts/<J>/, charts/<J>/ergebnis/); setzt main
FEHLER = []
WARN = []


def fehler(t):
    FEHLER.append(t)


# ---------------------------------------------------------------- Einlesen
def lies_csv(pfad, kopf_beginn):
    if not pfad.exists():
        WARN.append(f"fehlt: {pfad.name}")
        return []
    with open(pfad, encoding="utf-8", newline="") as f:
        z = list(csv.reader(f))
    if not z or ",".join(z[0]).replace(" ", "")[:len(kopf_beginn)] != kopf_beginn:
        fehler(f"{pfad.name}: Kopfzeile unerwartet: {','.join(z[0])[:80] if z else '(leer)'}")
        return []
    return z[1:]


def zahl(s, n=None):
    try:
        return float(s)
    except (TypeError, ValueError):
        return n


WEB_ZU_BAHN = {"MOON": "MOND", "MERCURY": "MERKUR", "VENUS": "VENUS", "MARS": "MARS", "JUPITER": "JUPITER",
               "SATURN": "SATURN", "URANUS": "URANUS", "NEPTUNE": "NEPTUN", "SUN": "SONNE"}


def lagrange4(y0, y1, y2, y3, f):
    """kubisch durch die Stuetzstellen -1, 0, 1, 2; f relativ zu Stelle 0 (wie himmel.js)"""
    return (-f * (f - 1) * (f - 2) * y0 + 3 * (f + 1) * (f - 1) * (f - 2) * y1
            - 3 * (f + 1) * f * (f - 2) * y2 + (f + 1) * f * (f - 1) * y3) / 6


class Web:
    """WEB_<S>_<J>.json: Zeiten in Minuten seit <J>-01-01 00:00 UTC (planeten, mond, ort).
    Positionen aus bahnen_<J>.json (tools/himmel/bahnen.py: geozentrisch, scheinbar, Aequinoktium des Datums,
    kubisch wie himmel.js); aeltere WEB-Dateien mit pos[K] = {t0, dt, d:[ra, dec, ...]} gehen weiter."""

    def __init__(self, pfad, jahr, bahnen=None):
        self.d = json.loads(pfad.read_text(encoding="utf-8"))
        self.t0 = dt.datetime(jahr, 1, 1, tzinfo=dt.timezone.utc)
        self.lat = math.radians(self.d["ort"]["lat"])
        self.lon = self.d["ort"]["lon"]
        self.b = json.loads(bahnen.read_text(encoding="utf-8"))["koerper"] if bahnen else None

    def hat(self, k):
        return k in self.d.get("pos", {}) or bool(self.b and WEB_ZU_BAHN.get(k) in self.b)

    def bahn(self, k, t):
        """(ra, dec, Abstand km) aus bahnen_<J>.json"""
        e = self.b[WEB_ZU_BAHN[k]]
        n, x = len(e["ra"]), (jd(t) - e["t0"]) / e["dt"]
        i = max(1, min(n - 3, math.floor(x)))
        f, ks = x - i, (i - 1, i, i + 1, i + 2)
        ra = [e["ra"][i] + (e["ra"][j] - e["ra"][i] + 540) % 360 - 180 for j in ks]
        w = lambda a: lagrange4(*(a[j] for j in ks), f)
        return lagrange4(*ra, f) % 360, w(e["dec"]), w(e["d"])

    def minute(self, t):
        return (t - self.t0).total_seconds() / 60

    def zeit(self, m):
        return self.t0 + dt.timedelta(minutes=m)

    def radec(self, k, t):
        if "pos" not in self.d:
            return self.bahn(k, t)[:2]
        p = self.d["pos"][k]
        x = (self.minute(t) - p["t0"]) / p["dt"]
        i = max(0, min(int(x), len(p["d"]) // 2 - 2))
        f = x - i
        r0, d0, r1, d1 = p["d"][2 * i:2 * i + 4]
        dr = (r1 - r0 + 180) % 360 - 180
        return r0 + f * dr, d0 + f * (d1 - d0)

    def hoehe_az(self, k, t):
        """Hoehe und Azimut (Grad, Azimut von Nord ueber Ost) wie im Browser: H = theta + laenge - ra"""
        if "pos" not in self.d:                    # topozentrische Hoehe: Parallaxe (beim Mond bis 1 Grad)
            ra, de, d = self.bahn(k, t)
            h, az = stern_hoehe_az(ra, de, t, math.degrees(self.lat), self.lon)
            return h - math.degrees(math.asin(6378.1 / d * math.cos(math.radians(h)))), az
        ra, de = self.radec(k, t)
        th = 360.9856235 * self.minute(t) / 1440
        return hoehe_az_aus(math.radians(th + self.lon - ra), math.radians(de), self.lat)


def hoehe_az_aus(H, de, phi):
    s = math.sin(phi) * math.sin(de) + math.cos(phi) * math.cos(de) * math.cos(H)
    h = math.degrees(math.asin(max(-1, min(1, s))))
    az = math.degrees(math.atan2(math.sin(H), math.cos(H) * math.sin(phi) - math.tan(de) * math.cos(phi))) + 180
    return h, az % 360


def jd(t):
    return t.timestamp() / 86400 + 2440587.5


def stern_hoehe_az(ra_grad, dec_grad, t, lat, lon):
    """Fester Himmelsort (J2000, Praezession vernachlaessigt, < 0,5 Grad bis 2040) ueber GMST"""
    gmst = (280.46061837 + 360.98564736629 * (jd(t) - 2451545.0)) % 360
    return hoehe_az_aus(math.radians(gmst + lon - ra_grad), math.radians(dec_grad), math.radians(lat))


def sonnenlaenge(t):
    """Scheinbare ekliptikale Laenge der Sonne (Meeus, Kap. 25, niedrige Genauigkeit, ~0,01 Grad), J2000-bezogen"""
    T = (jd(t) - 2451545.0) / 36525
    L0 = 280.46646 + 36000.76983 * T
    M = math.radians(357.52911 + 35999.05029 * T)
    C = (1.914602 - 0.004817 * T) * math.sin(M) + 0.019993 * math.sin(2 * M) + 0.000289 * math.sin(3 * M)
    return (L0 + C - 0.01397 * (t.year - 2000)) % 360     # auf J2000 zurueck (Praezession 50,3"/Jahr)


GRIECH = dict(zip("αβγδεζηθικλμνξοπρστυφχψω", "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu "
                                                  "nu xi omicron pi rho sigma tau upsilon phi chi psi omega".split()))


def slug(s):
    s = "".join(GRIECH.get(c, c) + ("-" if c in GRIECH else "") for c in s.lower())
    s = s.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


# ---------------------------------------------------------------- Ereignisse
E = []


def neu(id_, typ, art, utc, **k):
    e = dict(id=id_, typ=typ, art=art, utc=utc.strftime("%Y-%m-%dT%H:%M:%SZ"), **k)
    e.setdefault("sicht", "unbekannt")
    e.setdefault("rang", 0.1)
    E.append(e)
    return e


# ---------------------------------------------------------------- zentrale Sichtbarkeitsregel
# Eine Regel fuer alle Ereignisarten: Hoehe des Objekts, Sonnenhoehe und Helligkeit (mag) zur Zeit des Ereignisses
# (bei Bedeckungen zur Zeit des sichtbaren Ein- oder Austritts) -> sichtbar ja/nein und Ausruestung.
# Begruendung der Stufen: unter 5 Grad verschlucken Dunst und Horizont fast alles, nur sehr helle Objekte (Venus,
# Jupiter, Mond, Sonne) gehen ab 3 Grad. Die Daemmerungsgrenzen folgen der Grenzhelligkeit des Himmels: bei Sonne
# -3 Grad sieht man Objekte bis etwa 1 mag, bei -6 Grad (Ende der buergerlichen Daemmerung) bis etwa 4 mag, bei
# -9 Grad bis etwa 6 mag, fuer schwaechere braucht es Sonne unter -12 Grad (nautische Nacht). Ausruestung nach der
# Grenzgroesse: Auge 4,5 mag unter Stadtrandhimmel, Fernglas 8 mag; neben dem hellen Mond (Bedeckungen,
# Begegnungen) Auge 2 mag, Fernglas 6 mag, und Sterne schwaecher als 4 mag nur am dunklen Mondrand.
REGEL_HOEHE, REGEL_HOEHE_HELL = 5.0, 3.0               # Mindesthoehe; HELL fuer Objekte <= 0 mag
REGEL_SONNE = ((1.0, -3.0), (4.0, -6.0), (6.0, -9.0))  # (bis mag, Sonne hoechstens); schwaecher: -12
REGEL_SONNE_SCHWACH = -12.0
REGEL_AUSR = (4.5, 8.0)                                # Auge, Fernglas
REGEL_AUSR_MOND = (2.0, 6.0)                           # dicht am Mond
REGEL_RAND_MAG = 4.0                                   # schwaechere Sterne nur am dunklen Mondrand

REGEL_DE = ("Ein Ereignis gilt als sichtbar, wenn das Objekt zu dieser Zeit (bei Bedeckungen beim Ein- oder "
            "Austritt) mindestens 5° hoch steht, sehr helle Objekte bis 0 mag mindestens 3°, und die Sonne tief "
            "genug unter dem Horizont ist: für Objekte bis 1 mag 3°, bis 4 mag 6°, bis 6 mag 9°, für schwächere "
            "12°. Die Ausrüstung richtet sich nach der Helligkeit: bis 4,5 mag bloßes Auge, bis 8 mag Fernglas, "
            "sonst Teleskop, dicht neben dem Mond bis 2 mag Auge und bis 6 mag Fernglas (Sterne schwächer als "
            "4 mag nur am dunklen Mondrand), Sonnenfinsternisse nur mit Sonnenfilter. Ereignisse der Planetenmonde "
            "zählen nur, wenn der Planet zusätzlich mindestens 10° hoch steht und die Sonne für die Monde tief genug "
            "ist: Jupitermonde ab 6°, Titan ab 9°, Iapetus und die Marsmonde ab 12° unter dem Horizont; sie brauchen "
            "ein Teleskop.")
REGEL_EN = ("An event counts as visible if the object is at least 5° high at that time (for occultations at "
            "disappearance or reappearance), very bright objects up to 0 mag at least 3°, and the Sun is far "
            "enough below the horizon: 3° for objects up to 1 mag, 6° up to 4 mag, 9° up to 6 mag, 12° for "
            "fainter ones. The equipment follows from the brightness: naked eye up to 4.5 mag, binoculars up to "
            "8 mag, otherwise a telescope, and right next to the Moon naked eye up to 2 mag and binoculars up to "
            "6 mag (stars fainter than 4 mag only at the dark limb), solar eclipses only with a solar filter. Events of "
            "planetary moons count only if the planet is also at least 10° high and the Sun is low enough for the "
            "moons: Jupiter's moons from 6°, Titan from 9°, Iapetus and the Martian moons from 12° below the horizon; "
            "they need a telescope.")


def ausruestung(m, mond_nah=False):
    """Ausruestung nach der Helligkeit (zentrale Regel); m None = hell"""
    auge, fernglas = REGEL_AUSR_MOND if mond_nah else REGEL_AUSR
    if m is None:
        return "auge"
    return "auge" if m <= auge else "fernglas" if m <= fernglas else "teleskop"


def sonne_grenze(m):
    """hoechste Sonnenhoehe, bei der ein Objekt der Helligkeit m noch zu sehen ist"""
    for bis, s in REGEL_SONNE:
        if m is None or m <= bis:
            return s
    return REGEL_SONNE_SCHWACH


def regel(h, sonne, m, mond_nah=False, rand=None):
    """Zentrale Sichtbarkeitsregel. h: Hoehe des Objekts, sonne: Sonnenhoehe (Grad), m: Helligkeit (mag, None = hell),
    mond_nah: Objekt dicht am Mond (strengere Ausruestung), rand: 'hell'/'dunkel' (Mondrand beim Kontakt).
    Ergebnis (sicht, ausr): ('ja', 'auge'|'fernglas'|'teleskop') oder ('nein', None)."""
    if h is None or sonne is None:
        return "nein", None
    hmin = REGEL_HOEHE_HELL if m is None or m <= 0 else REGEL_HOEHE
    if h < hmin or sonne > sonne_grenze(m):
        return "nein", None
    if mond_nah and rand == "hell" and m is not None and m > REGEL_RAND_MAG:
        return "nein", None
    return "ja", ausruestung(m, mond_nah)


def ausr_aus_mag(m, auge=4.5, fernglas=8.0):
    if m is None:
        return "auge"
    return "auge" if m <= auge else "fernglas" if m <= fernglas else "teleskop"


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ") if t else None


def abenddatum(t):
    """Abenddatum (Ortszeit) der Nacht, in die t faellt: vor 12 Uhr zaehlt der Vorabend"""
    return (ortszeit(t) - dt.timedelta(hours=12)).date()


def sonne_h(web, t):
    return web.hoehe_az("SUN", t)[0]


def planet_mag(web, k, t):
    """Helligkeit eines Planeten (Schluessel wie KNAME_ZU_WEB oder WEB) am Tag von t aus WEB_*.json"""
    kw = KNAME_ZU_WEB.get(k.upper(), k.upper())
    p = web.d["planeten"].get(kw)
    if not p:
        return MAG_SCHWACH.get(k.upper())
    m = p["mag"]
    i = max(0, min(len(m["v"]) - 1, round((web.minute(t) - m["t0"]) / m["dt"])))
    return m["v"][i]


PLANET_DE = {"MERCURY": "Merkur", "VENUS": "Venus", "MARS": "Mars", "JUPITER": "Jupiter", "SATURN": "Saturn",
             "URANUS": "Uranus", "NEPTUNE": "Neptun", "PLUTO": "Pluto"}
PLANET_EN = {"MERCURY": "Mercury", "NEPTUNE": "Neptune"}
KNAME_ZU_WEB = {"MOND": "MOON", "MERKUR": "MERCURY", "VENUS": "VENUS", "MARS": "MARS", "JUPITER": "JUPITER",
                "SATURN": "SATURN", "URANUS": "URANUS", "NEPTUN": "NEPTUNE", "PLUTO": "PLUTO"}
HELL = {"VENUS", "JUPITER", "MARS", "SATURN", "MERKUR"}
# typische Helligkeit der schwachen Planeten (mag): fuer Ausruestung und Helligkeitsfilter bei Bedeckungen/Begegnungen
MAG_SCHWACH = {"URANUS": 5.7, "NEPTUN": 7.8, "NEPTUNE": 7.8, "PLUTO": 14.4}


def finsternisse(z, web, jahr):
    sofi = [r for r in z if r[0] == "sofi"]
    mofi = [r for r in z if r[0] == "mofi"]
    sk = [r for r in z if r[0] == "skontakt"]
    ko = [r for r in z if r[0] == "kontakt"]
    lokal = [r for r in z if r[0] == "lokal"]
    if not 2 <= len(sofi) + len(mofi) <= 7:
        fehler(f"Finsternisse: {len(sofi)} Sonne + {len(mofi)} Mond, erwartet 2..7")
    nah_bei = lambda s, t, std: abs((utc_aus_text(s[2]) - t).total_seconds()) < std * 3600
    for r in sofi:
        t = utc_aus_text(r[2])                     # groesste Finsternis weltweit (Zeile sofi, wie im PDF)
        tag = t.date()
        am_ort = [s for s in sk if s[1] != "GROESSTE" and nah_bei(s, t, 8)]
        welt = [s for s in sk if s[1] == "GROESSTE" and nah_bei(s, t, 8)]
        c1 = next((s for s in am_ort if s[3] == "C1"), None)
        c4 = next((s for s in am_ort if s[3] == "C4"), None)
        gw = next((s for s in welt if s[3] == "MAX"), None)
        # Verlauf am Ort (Minutenschritte): Groesse > 0; sichtbar nach der zentralen Regel (Sonne -26,7 mag:
        # mindestens 3 Grad hoch), ueber dem Horizont = Sonnenhoehe > -1 Grad (Refraktion, Sonnenradius)
        lk = [l for l in lokal if nah_bei(l, t, 8) and zahl(l[3], 0) > 0]
        lk_s = [l for l in lk if regel(zahl(l[5], -90), -90, -26.7)[0] == "ja"]
        lk_h = [l for l in lk if zahl(l[5], -90) > -1]
        sichtbar = bool(lk_s)
        kml = f"SOFI_{tag:%Y%m%d}"
        karte = kml if any((p / f"{kml}.kml").exists() for p in KML_ORDNER) else None
        zentral = r[1] != "partiell"
        e = neu(f"sofi-{tag:%Y%m%d}", "fin", "sofi_" + r[1], t, sicht="ja" if sichtbar else "nein",
                ausr="filter" if sichtbar else None, karte=karte, pdf="ECLIPSE",
                groesse_welt=round(zahl(gw[6]), 3) if gw else None, max_welt=iso(t),
                _hp_immer=zentral)             # totale/ringfoermige weltweit immer Hoehepunkt (siehe hoehepunkte)
        if sichtbar:
            b = max(lk_s, key=lambda l: zahl(l[3]))
            g = zahl(b[3])
            tb = utc_aus_text(b[2])
            e.update(utc=iso(tb), groesse=round(g, 3), bedeckung=round(zahl(b[4]), 3),
                     hoehe=round(zahl(b[5]), 1), azimut=round(zahl(b[6])),
                     beginn=iso(utc_aus_text(lk_s[0][2])), ende=iso(utc_aus_text(lk_s[-1][2])))
            if c1 and zahl(c1[4], -90) < REGEL_HOEHE_HELL:
                e["horizont"] = "aufgang"              # laeuft schon, wenn die Sonne hoch genug steht
            if c4 and zahl(c4[4], -90) < REGEL_HOEHE_HELL:
                e["horizont"] = "untergang"            # Sonne geht waehrend der Finsternis unter
            # Hoehepunkt nur ab 10 % Groesse in Kiel
            e["rang"] = 0.85 + 0.15 * min(g, 1) if g >= 0.1 else 0.45
        else:
            if gw:
                e["groesse"] = round(zahl(gw[6]), 3)
            if lk_h:                                   # nur knapp ueber dem Horizont: praktisch nicht zu sehen
                e["horizont"] = "untergang" if zahl(lk_h[0][5]) > zahl(lk_h[-1][5]) else "aufgang"
            e["rang"] = 0.6 if zentral else 0.2
    for r in mofi:
        t = utc_aus_text(r[2])
        um, pm = zahl(r[3], 0), zahl(r[4], 0)
        art = r[1]
        k = {s[1]: utc_aus_text(s[2]) for s in ko if nah_bei(s, t, 6)}
        # massgeblicher Abschnitt: Kernschatten U1-U4; Halbschattenfinsternis: mittleres Drittel P1-P4
        if art != "penumbral" and "U1" in k and "U4" in k:
            a, b = k["U1"], k["U4"]
        elif "P1" in k and "P4" in k:
            d3 = (k["P4"] - k["P1"]) / 3
            a, b = k["P1"] + d3, k["P4"] - d3
        else:
            a = b = t
        # Mond als helles Objekt (-3 mag nominal, auch verfinstert): mind. 3 Grad hoch, Sonne unter -3 Grad
        proben = []
        x = a
        while x <= b:
            h, az = web.hoehe_az("MOON", x)
            s = sonne_h(web, x)
            proben.append((x, h, az, s, regel(h, s, -3)[0] == "ja" and h >= REGEL_HOEHE))   # MoFi: mind. 5 Grad
            x += dt.timedelta(minutes=2)
        ok = [p for p in proben if p[4]]
        sichtbar = len(ok) * 2 >= 15                 # mindestens 15 min sichtbar (2-min-Schritte)
        hmax, smax = web.hoehe_az("MOON", t)[0], sonne_h(web, t)
        if art == "penumbral":                       # Halbschatten: zum Maximum Mond mind. 10 Grad, Sonne unter -12 Grad
            sichtbar = hmax >= 10 and smax < -12
        grund = (None if sichtbar else "horizont" if hmax < 0 else "hell" if smax > -6 else
                 "tief" if hmax < (10 if art == "penumbral" else REGEL_HOEHE) else
                 "hell" if art == "penumbral" and smax >= -12 else "kurz")
        if sichtbar:                               # Hoehe zum Maximum, sonst zur besten sichtbaren Zeit
            p = (next((p for p in ok if abs((p[0] - t).total_seconds()) <= 60), None)
                 or max(ok, key=lambda p: p[1]))
            hm_ok, ha, aza = p[0], p[1], p[2]
        if art == "penumbral":
            ausr = "fernglas" if pm >= 0.9 and sichtbar else None
            rang = 0.45 if pm >= 0.9 else 0.25
        else:
            ausr = "auge" if sichtbar else None
            rang = 0.95 if art == "total" else 0.8 if um >= 0.3 else 0.5
        max_sicht = sichtbar and any(abs((p[0] - t).total_seconds()) <= 60 for p in ok)
        e = neu(f"mofi-{t:%Y%m%d}", "fin", "mofi_" + art, t, groesse=round(um if art != "penumbral" else pm, 3),
                groesse_halb=round(pm, 3), sicht="ja" if sichtbar else "nein", ausr=ausr, pdf="ECLIPSE",
                rang=rang if max_sicht else rang * 0.6 if sichtbar else 0.1)
        if grund:
            e["grund"] = grund
        if sichtbar and not max_sicht:               # Listenzeit im sichtbaren Fenster, nicht beim Maximum
            e["utc"], e["maximum"] = iso(hm_ok), iso(t)
        if sichtbar:
            e.update(hoehe=round(ha, 1), azimut=round(aza), hoehe_zeit=iso(hm_ok),
                     sicht_von=iso(ok[0][0]), sicht_bis=iso(ok[-1][0]),
                     hoehe_max=round(max(p[1] for p in ok), 1),
                     daemmerung=all(p[3] > -6 for p in ok) or None,
                     teilweise=(len(ok) < len(proben)) or None)
        if "P1" in k and "P4" in k:
            e["beginn"], e["ende"] = iso(k["P1"]), iso(k["P4"])
        if "U1" in k and "U4" in k:
            e["kern_beginn"], e["kern_ende"] = iso(k["U1"]), iso(k["U4"])
        if "U2" in k and "U3" in k:
            e["total_beginn"], e["total_ende"] = iso(k["U2"]), iso(k["U3"])


def bedeckungen(z, web):
    zaehl = collections.Counter()
    n_mond = 0
    # Gitterpunkte der Planetenbedeckungen (pk): irgendwo auf der Erde bei dunklem Himmel beobachtbar?
    pk = collections.defaultdict(list)
    for r in z:
        if r[0] == "pk" and (len(r) <= 10 or zahl(r[10], -1) < 0):
            pk[(r[1], r[2])].append((zahl(r[8], -90), zahl(r[9], 90)))
    for r in z:
        if r[0] == "bed":
            koerper, obj, v = r[1], r[3], zahl(r[4])
            t, te, ta = utc_aus_text(r[2]), utc_aus_text(r[5]), utc_aus_text(r[6])
            h1, h2, s1, s2 = zahl(r[7], -90), zahl(r[8], -90), zahl(r[9], 90), zahl(r[10], 90)
            r_ein, r_aus = r[11] or None, r[12] or None
            ist_planet = obj.upper() in KNAME_ZU_WEB
            mond = koerper == "MOND"
            m = planet_mag(web, obj, t) if ist_planet else v
            # zentrale Regel je Kontakt (Hoehe/Sonne/Mondrand zur Zeit des Ein- bzw. Austritts)
            ein = regel(h1, s1, m, mond_nah=mond, rand=r_ein)[0] == "ja"
            aus = regel(h2, s2, m, mond_nah=mond, rand=r_aus)[0] == "ja"
            if not (ein or aus):
                continue
            if mond:
                n_mond += 1
            zaehl[(koerper, obj)] += 1
            ausr = ausruestung(m, mond_nah=True) if mond else "teleskop"   # Stern neben hellem Planeten
            tk, hk, sk_ = (te, h1, s1) if ein else (ta, h2, s2)            # sichtbarer Kontakt
            _, az = web.hoehe_az(KNAME_ZU_WEB.get(koerper, "MOON"), tk)
            if ist_planet:
                rang = 0.9 if m is not None and m <= 1.5 else 0.7 if m is not None and m <= 6 else 0.5
            elif v is not None and v <= 1.5:
                rang = 0.85
            elif v is not None and v <= 3:
                rang = 0.6
            elif not mond:
                rang = 0.55
            else:
                rang = max(0.12, 0.45 - 0.05 * (v or 9))
            if hk < 15:
                rang *= 0.6
            if not (ein and aus):
                rang *= 0.85
            neu(f"bed-{slug(koerper)}-{slug(obj)}-{zaehl[(koerper, obj)]}", "bed", "mond" if mond
                else "planet", tk, koerper=koerper, objekt=obj, mag=None if ist_planet else v, sicht="ja", ausr=ausr,
                beginn=iso(te) if ein else None, ende=iso(ta) if aus else None, mitte=iso(t),
                rand_ein=r_ein, rand_aus=r_aus, nur="ein" if ein and not aus else "aus" if aus and not ein else None,
                hoehe=round(hk, 1), sonne=round(sk_, 1), azimut=round(az), beleuchtung=zahl(r[15]),
                pdf="OCCULT", rang=round(rang, 2), mag_obj=round(m, 1) if ist_planet and m is not None else None,
                _hp_nein=sk_ > -6)                     # keine Hoehepunkte in der hellen Daemmerung
        elif r[0] == "nah" and r[9]:
            koerper, obj, v = r[1], r[3], zahl(r[4])
            t = utc_aus_text(r[9])
            ab, h, sh = zahl(r[10]), zahl(r[11]), zahl(r[12])
            beide_planeten = obj.upper() in KNAME_ZU_WEB
            m = planet_mag(web, obj, t) if beide_planeten else v
            mk = None if koerper == "MOND" else planet_mag(web, koerper, t)
            mm = max(x for x in (m, mk, -30) if x is not None)       # das schwaechere der beiden zaehlt
            sicht, ausr = regel(h, sh, mm, mond_nah=koerper == "MOND")
            # Begegnungen sind nur mit Auge oder Fernglas ein Ereignis (Mond neben Teleskopstern: weglassen)
            if sicht != "ja" or ausr == "teleskop" and not beide_planeten:
                continue
            # Mond neben einem nur im Fernglas sichtbaren Objekt tief am Horizont: kein Ereignis fuer die Liste
            if koerper == "MOND" and ausr != "auge" and h < 10:
                continue
            if not beide_planeten and (v or 0) > 4 and h < 10:     # schwacher Stern tief am Horizont
                continue
            zaehl[("nah", koerper, obj)] += 1
            hell = ausr == "auge"
            _, az = web.hoehe_az(KNAME_ZU_WEB.get(koerper, "MOON"), t)
            if koerper != "MOND" and beide_planeten:
                rang = 0.7 if ab < 0.5 and hell else 0.45
            elif hell:
                rang = 0.6 if ab < 1.5 else 0.4
            else:
                rang = 0.2
            if h is not None and h < 15:
                rang *= 0.6
            neu(f"beg-{slug(koerper)}-{slug(obj)}-{zaehl[('nah', koerper, obj)]}", "beg", "begegnung", t,
                koerper=koerper, objekt=obj, abstand=round(ab, 2), mag=None if beide_planeten else v, sicht="ja",
                ausr=ausr, hoehe=round(h, 1), sonne=round(sh, 1), azimut=round(az), pdf="OCCULT", rang=rang,
                mag_obj=round(m, 1) if beide_planeten and m is not None else None)
        elif r[0] == "welt":
            koerper, obj, v = r[1], r[3], zahl(r[4])
            t = utc_aus_text(r[2])
            m = planet_mag(web, obj, t) if obj.upper() in KNAME_ZU_WEB else v
            # nur, wenn sie irgendwo auf der Erde nach der zentralen Regel zu sehen ist
            if not any(regel(hk, hs, m)[0] == "ja" for hk, hs in pk.get((r[1], r[2]), [])):
                continue
            zaehl[("welt", koerper, obj)] += 1
            neu(f"welt-{slug(koerper)}-{slug(obj)}-{zaehl[('welt', koerper, obj)]}", "bed", "planet_welt", t,
                koerper=koerper, objekt=obj, mag=v, sicht="nein", pdf="OCCULT",
                karte="OCCULT_Planeten", rang=0.15 if (v or 9) > 6 else 0.3)
    return n_mond


def hellste(z, kennung, spalte_name, rand=False):
    """je Objekt die Zeile mit der kleinsten Helligkeit (Spalte 3); dazu erster/letzter Tag des Objekts.
    Liegt das Minimum am Rand der Datenreihe (z. B. 1.1. oder 31.12.), ist es kein echtes Maximum -> weglassen."""
    best, tage = {}, collections.defaultdict(list)
    for r in z:
        if r[0] == kennung:
            m = zahl(r[3])
            if m is None:
                continue
            tage[r[spalte_name]].append(r[2][:10])
            if r[spalte_name] not in best or m < best[r[spalte_name]][0]:
                best[r[spalte_name]] = (m, r)
    return {n: (m, r) for n, (m, r) in best.items() if rand or min(tage[n]) < r[2][:10] < max(tage[n])}


def kleinplaneten(z, web):
    for r in z:
        if r[0] == "bed":
            t = utc_aus_text(r[2])
            vs, ma, abst, rad, dauer, hs, sonne, abfall = (zahl(r[i]) for i in (4, 5, 6, 7, 8, 9, 10, 11))
            sicht, ausr = regel(hs, sonne, vs)
            if sicht != "ja" or (abfall is not None and abfall < 0.3):   # Abfall unter 0,3 mag: kaum zu sehen
                continue
            if r[3].startswith("TYC") and vs is not None and vs < 6:    # TYC-Stern heller als 6 mag: Katalogfehler
                continue
            drin = abst is not None and rad is not None and abst <= rad
            nr = r[1].split()[0]
            neu(f"klp-{nr}-{slug(r[3])}", "klp", "bedeckung", t, objekt=r[1], stern=r[3], mag=vs, abstand=abst,
                radius=rad, dauer=dauer, abfall=abfall, sicht="ja" if drin else "nah", ausr=ausr,
                hoehe=hs, sonne=sonne, pdf="ASTEROIDS", karte="ASTEROIDS_Bedeckungen",
                rang=round((0.45 if drin else 0.2) + (0.1 if (vs or 12) <= 9 and (abfall or 0) >= 1 else 0), 2))
    for name, (m, r) in hellste(z, "sicht", 1).items():
        if m > 9.5:
            continue
        t = utc_aus_text(r[8]) if r[8] else utc_aus_text(r[2] + "T23:00:00")
        h = zahl(r[7])
        sicht, ausr = regel(h, sonne_h(web, t), m)
        neu(f"klp-{r[1].split()[0]}-hell", "klp", "hell", t, objekt=name, mag=m, sicht=sicht,
            ausr=ausr, hoehe=h,
            azimut=round(stern_hoehe_az(zahl(r[9]) * 15, zahl(r[10]), t, math.degrees(web.lat), web.lon)[1]),
            pdf="ASTEROIDS", rang=0.45 if m <= 6.5 else 0.25)


KOMET_AUGE, KOMET_FERNGLAS, KOMET_HOEHEPUNKT = 3.0, 7.0, 6.0   # bloßes Auge unter 3 mag, Fernglas bis 7 mag


def kometen(z, web):
    for name, (m, r) in hellste(z, "komet", 1, rand=True).items():   # auch Maximum am Rand des Jahres
        if m > 10:                                # wie im PDF: nur bis 10 mag
            continue
        tage = sorted(q[2][:10] for q in z if q[0] == "komet" and q[1] == name and (zahl(q[3]) or 99) <= 10)
        t = utc_aus_text(r[8]) if r[8] else utc_aus_text(r[2] + "T23:00:00")
        _, az = stern_hoehe_az(zahl(r[9]) * 15, zahl(r[10]), t, math.degrees(web.lat), web.lon)
        h = zahl(r[7])
        sicht, ausr = regel(h, sonne_h(web, t), m)
        if ausr:                                  # Kometen wirken flaechig: vorsichtiger als die Regel fuer Punktquellen
            ausr = "auge" if m < KOMET_AUGE else "fernglas" if m <= KOMET_FERNGLAS else "teleskop"
        neu(f"kom-{slug(name)}-hell", "kom", "hell", t, objekt=name, mag=m, sicht=sicht, ausr=ausr,
            hoehe=h, azimut=round(az), vorlaeufig=True, pdf="COMETS", von=tage[0], bis=tage[-1],
            rang=0.9 if m <= 5 else 0.6 if m <= 7 else 0.3 if m <= 9 else 0.15,
            _hp_nein=m >= KOMET_HOEHEPUNKT)       # Hoehepunkt nur, wenn heller als 6 mag


def ekl_laenge(web, k, t):
    """geozentrische ekliptikale Laenge (Grad, Aequinoktium des Datums) aus Rektaszension und Deklination"""
    ra, de = (math.radians(x) for x in web.radec(k, t))
    eps = math.radians(23.4393 - 0.0130 * (jd(t) - 2451545.0) / 36525)
    return math.degrees(math.atan2(math.sin(ra) * math.cos(eps) + math.tan(de) * math.sin(eps), math.cos(ra))) % 360


def opposition_genau(web, k, t, el, i):
    """Zeitpunkt der Opposition (Laengenunterschied zur Sonne 180 Grad) auf die Minute. Die WEB-Tabelle hat nur einen
    Wert je Tag (0 Uhr UTC); ihr groesster Wert traf bis 1.1.2027 oft den falschen Kalendertag.
    Pluto steht nicht in bahnen_<J>.json: Scheitel der Parabel durch die drei groessten Elongationen."""
    if web.hat(k) and web.hat("SUN"):
        f = lambda x: (ekl_laenge(web, k, x) - ekl_laenge(web, "SUN", x)) % 360 - 180     # faellt durch 0
        a, b = t - dt.timedelta(days=4), t + dt.timedelta(days=4)
        if f(a) > 0 > f(b):
            while b - a > dt.timedelta(seconds=30):
                m = a + (b - a) / 2
                a, b = (m, b) if f(m) > 0 else (a, m)
            return a
    y0, y1, y2 = el[i - 1], el[i], el[i + 1]
    n = y0 - 2 * y1 + y2
    return t + dt.timedelta(days=0.5 * (y0 - y2) / n if n else 0)


def planeten(web, jahr):
    P = web.d["planeten"]
    for k, p in P.items():
        m = p["mag"]
        el, v = m["el"], m["v"]
        tag = lambda i: web.zeit(m["t0"] + i * m["dt"])
        if k in ("MARS", "JUPITER", "SATURN", "URANUS", "NEPTUNE", "PLUTO"):
            i = max(range(len(el)), key=lambda j: el[j])
            if el[i] > 170 and 0 < i < len(el) - 1 and tag(i).year == jahr:
                nacht = abenddatum(tag(i))
                lage, sicht, ausr = {}, "ja", ausruestung(v[i])
                if web.hat(k):                     # Pluto steht nicht in bahnen_<J>.json
                    # Hoehe in der Nacht der Opposition zur Kulmination (hoechster Stand, 15-min-Schritte)
                    t0 = dt.datetime(nacht.year, nacht.month, nacht.day, 18, tzinfo=dt.timezone.utc)
                    h, az, t = max((web.hoehe_az(k, t0 + dt.timedelta(minutes=15 * n)) + (t0 + dt.timedelta(
                        minutes=15 * n),) for n in range(4 * 12)), key=lambda q: q[0])
                    sicht, ausr = regel(h, sonne_h(web, t), v[i])
                    lage = dict(hoehe=round(h, 1), azimut=round(az), beste_zeit=iso(t))
                neu(f"pla-{slug(PLANET_DE[k])}-opp", "pla", "opposition", opposition_genau(web, k, tag(i), el, i), objekt=k, mag=v[i], sicht=sicht,
                    ausr=ausr, **lage, nacht=nacht.isoformat(), pdf=k,
                    rang={"MARS": 0.75, "JUPITER": 0.7, "SATURN": 0.65}.get(k, 0.2))
        if k in ("MERCURY", "VENUS"):
            for j, b in enumerate(p.get("beste", [])):
                nacht, _, _, dauer, art = b
                t = web.zeit(0) + dt.timedelta(days=nacht)
                if t.year != jahr:
                    continue
                i = min(max(0, nacht + int(-m["t0"] / 1440)), len(v) - 1)
                bz = beste_daemmerung(web, k, t.date(), art)
                if bz is None:
                    continue
                zeit, tb, h, az, abst, sb = bz
                if h < REGEL_HOEHE:                # bei Sonne -7 Grad mind. 5 Grad hoch, sonst kein "am besten"
                    continue
                sicht, ausr = regel(h, sb, v[i])
                neu(f"pla-{slug(PLANET_DE[k])}-beste-{j + 1}", "pla", "beste_" + art, tb,
                    objekt=k, mag=v[i], dauer_min=dauer, tageszeit=zeit, abstand_sonne_min=abst, beste_zeit=iso(tb),
                    sonne=sb,
                    hoehe=round(h, 1), azimut=round(az), sicht=sicht, ausr=ausr, pdf=k,
                    rang=(0.55 if k == "MERCURY" and dauer >= 90 else 0.35) if k == "MERCURY" else 0.5)


BESTE_SONNE = -7.0      # Merkur/Venus: Beobachtungszeitpunkt, wenn die Sonne 7 Grad unter dem Horizont steht


def kreuzung(f, a, b, wert, schritt=2):
    """erster Zeitpunkt in [a, b], an dem f(t) den Wert kreuzt (Minutenschritte, linear verfeinert), sonst None"""
    t, y = a, f(a) - wert
    while t < b:
        t2 = t + dt.timedelta(minutes=schritt)
        y2 = f(t2) - wert
        if (y <= 0 < y2) or (y > 0 >= y2):
            return t + (t2 - t) * (abs(y) / (abs(y) + abs(y2)))
        t, y = t2, y2
    return None


def beste_daemmerung(web, k, abend, art):
    """Merkur/Venus in der Nacht mit Abenddatum abend: Zeitpunkt in der Daemmerung (Sonne -7 Grad) am Abend
    und am folgenden Morgen; art a/m legt fest, n/x nimmt den mit dem hoeheren Planeten.
    Ergebnis (tageszeit 'abend'|'morgen', zeit, hoehe, azimut, Minuten Sonnenuntergang->Planetenuntergang bzw.
    Planetenaufgang->Sonnenaufgang, Sonnenhoehe) oder None"""
    sh = lambda t: sonne_h(web, t)
    ph = lambda t: web.hoehe_az(k, t)[0]
    mittag = dt.datetime(abend.year, abend.month, abend.day, 11, tzinfo=dt.timezone.utc)
    mag = planet_mag(web, k, mittag)
    kand = []
    for zeit, a, b in (("abend", mittag, mittag + dt.timedelta(hours=13)),
                       ("morgen", mittag + dt.timedelta(hours=13), mittag + dt.timedelta(hours=24))):
        # Sonne -7 Grad; steht der Planet dann zu tief, in 1-Grad-Schritten heller bis zur Grenze der Regel
        sb = BESTE_SONNE
        tb = kreuzung(sh, a, b, sb)
        if tb is None:
            continue
        while regel(ph(tb), sb, mag)[0] != "ja" and sb + 1 <= sonne_grenze(mag):
            t2 = kreuzung(sh, a, b, sb + 1)
            if t2 is None:
                break
            sb, tb = sb + 1, t2
        h, az = web.hoehe_az(k, tb)
        if zeit == "abend":
            s0 = kreuzung(sh, a, b, -0.83)
            p0 = kreuzung(ph, s0, s0 + dt.timedelta(hours=8), -0.57) if s0 else None
            abst = (p0 - s0).total_seconds() / 60 if s0 and p0 and ph(s0) > 0 else None
        else:
            s0 = kreuzung(sh, a, b, -0.83)
            p0 = kreuzung(ph, s0 - dt.timedelta(hours=8), s0, -0.57) if s0 else None
            abst = (s0 - p0).total_seconds() / 60 if s0 and p0 and ph(s0) > 0 else None
        kand.append((zeit, tb, h, az, round(abst) if abst else None, sb))
    if art in ("a", "m"):
        kand = [c for c in kand if c[0] == ("abend" if art == "a" else "morgen")] or kand
    return max(kand, key=lambda c: c[2]) if kand else None


def mond(web, jahr):
    d = web.d["mond"]
    vm = 0
    for typ, m, durchm in d["phasen"]:
        t = web.zeit(m)
        if t.year != jahr:
            continue
        art = {"NM": "neumond", "EV": "erstes_viertel", "VM": "vollmond", "LV": "letztes_viertel"}[typ]
        vm += typ == "VM"
        sup = typ == "VM" and m == d["super"]
        mini = typ == "VM" and m == d["mini"]
        neu(f"mond-{art}-{t:%m}-{t:%d}", "mond", art + ("_super" if sup else "_mini" if mini else ""), t,
            sicht="ja", ausr="auge" if typ != "NM" else None, pdf="MOON" if typ != "NM" else "DARK",
            rang=0.4 if sup else 0.15 if typ in ("VM", "NM") else 0.05)
    if vm not in (12, 13):
        fehler(f"Mond: {vm} Vollmonde, erwartet 12 oder 13")


# ---------------------------------------------------------------- Planetenmonde (tools/monde: MONDE_<J>.csv, monde_<J>.json)
# Sichtbarkeit: die zentrale Regel (regel) fuer den Planeten, dazu Planet mindestens 10 Grad hoch (die Monde stehen
# dicht am hellen Planeten, tief am Horizont verschwimmt alles) und die Sonne tief genug fuer die Monde selbst:
# Galileische Monde (5-6 mag) ab Sonne -6 Grad, Titan (8 mag) ab -9 Grad, Iapetus und Marsmonde (10-13 mag) ab -12 Grad.
MOND_HOEHE = 10.0
MOND_SONNE = {"JUPITER": -6.0, "TITAN": -9.0, "IAPETUS": -12.0, "MARS": -12.0}
MOND_MAG = {"IO": 5.0, "EUROPA": 5.3, "GANYMEDE": 4.6, "CALLISTO": 5.7, "TITAN": 8.4}



def mondsicht(web, planet, t, sonne_max):
    """(sichtbar, Hoehe, Azimut) des Planeten fuer ein Mondereignis zur Zeit t"""
    h, az = web.hoehe_az(planet, t)
    s = sonne_h(web, t)
    sicht, _ = regel(h, s, planet_mag(web, planet, t))
    return sicht == "ja" and h >= MOND_HOEHE and s <= sonne_max, h, az


def beste_nachtzeit(web, planet, abend, sonne_max, schritt=10):
    """Zeit der groessten Hoehe des Planeten in der Nacht nach dem Abend 'abend' (Datum), in der er nach mondsicht
    sichtbar ist, und Dauer des sichtbaren Fensters (min): (t, h, az, dauer) oder None"""
    t0 = dt.datetime(abend.year, abend.month, abend.day, 12, tzinfo=dt.timezone.utc)
    best, n = None, 0
    for i in range(0, 24 * 60, schritt):
        t = t0 + dt.timedelta(minutes=i)
        ok, h, az = mondsicht(web, planet, t, sonne_max)
        if ok:
            n += schritt
            if best is None or h > best[1]:
                best = (t, h, az)
    return best + (n,) if best else None


class MondLage:
    """monde_<J>.json: Lage der Monde (Aequatorradien, x Ost, y Nord, z zur Erde), kubisch wie himmel.js"""

    def __init__(self, pfad, jahr):
        self.d = json.loads(pfad.read_text(encoding="utf-8"))
        self.t0 = dt.datetime(jahr, 1, 1, tzinfo=dt.timezone.utc)

    def xyz(self, planet, t):
        p, d = self.d["planeten"][planet], self.d
        x = ((t - self.t0).total_seconds() / 60 - d["t0"]) / d["dt"]
        i = max(1, min(d["n"] - 3, math.floor(x)))
        f = x - i
        out = []
        for a in p["xyz"]:
            out.append(tuple(lagrange4(*(a[3 * j + k] for j in (i - 1, i, i + 1, i + 2)), f) / (100 if k < 2 else 10)
                             for k in range(3)))
        return out

    def tag(self, planet, t, k):
        g = self.d["planeten"][planet]["tag"]
        x = ((t - self.t0).total_seconds() / 60 - self.d["tag_t0"]) / 1440
        i = max(0, min(len(g["r"]) - 2, math.floor(x)))
        f = x - i
        if k == "s":
            return tuple(g["s"][3 * i + j] * (1 - f) + g["s"][3 * i + 3 + j] * f for j in range(3))
        return g[k][i] * (1 - f) + g[k][i + 1] * f


ABPLATTUNG = {"JUPITER": 0.0649, "SATURN": 0.0980}


def mond_zustand(lage, planet, t):
    """Lage der Monde fuer das Schema: je Mond [u, v, Zustand] mit u entlang des Aequators (nach Osten), v zum Nordpol
    (Aequatorradien), Zustand '' (frei), 'vor' (vor der Scheibe), 'hinter' (verdeckt), 'finster' (im Planetenschatten);
    dazu die Schatten auf der Scheibe [[u, v], ...]. Kugel/Ellipse genuegt fuer das Bild, die Zeiten kommen aus monde.c."""
    pa = math.radians(lage.tag(planet, t, "pa"))
    B = math.radians(lage.tag(planet, t, "b"))
    s = lage.tag(planet, t, "s")
    ca, sa = math.cos(pa), math.sin(pa)
    rot = lambda x, y: (x * ca - y * sa, x * sa + y * ca)
    bp = math.sqrt((1 - ABPLATTUNG[planet]) ** 2 * math.cos(B) ** 2 + math.sin(B) ** 2)   # scheinbarer Polradius
    monde, schatten = [], []
    for x, y, z in lage.xyz(planet, t):
        u, v = rot(x, y)
        auf = (u * u + (v / bp) ** 2) < 1
        ms = x * s[0] + y * s[1] + z * s[2]
        senk = math.sqrt(max(0.0, x * x + y * y + z * z - ms * ms))
        zust = "vor" if auf and z > 0 else "hinter" if auf else "finster" if ms < 0 and senk < 1 else ""
        monde.append([round(u, 2), round(v, 2), zust])
        disk = ms * ms - (x * x + y * y + z * z) + 1
        if ms > 0 and disk >= 0:
            tt = ms - math.sqrt(disk)
            px, py, pz = x - tt * s[0], y - tt * s[1], z - tt * s[2]
            if tt > 0 and pz > 0:
                schatten.append([round(c, 2) for c in rot(px, py)])
    return monde, schatten


def lies_monde(q, jahr):
    """MONDE_<J>.csv und monde_<J>.json neben dem Ortsordner (wie bahnen_<J>.json) -> (Zeilen, MondLage) oder Nones"""
    for o in (q.resolve().parent, q.resolve().parent / "ergebnis", q):
        c, j = o / f"MONDE_{jahr}.csv", o / f"monde_{jahr}.json"
        if c.exists() and j.exists():
            return lies_csv(c, "planet,mond,art,utc"), MondLage(j, jahr), c
    WARN.append(f"MONDE_{jahr}.csv/monde_{jahr}.json fehlen: keine Planetenmonde")
    return None, None, None


def trabanten(z, web, jahr):
    """Ereignisse der Monde von Jupiter (Phaenomene, gegenseitige Ereignisse), Saturn (Titan, Iapetus) und Mars
    (Hinweis zur Opposition). Je Planet und Nacht ein Eintrag mit allen sichtbaren Phaenomenen."""
    naechte = collections.defaultdict(list)       # (planet, abend) -> [(t, code, mond, mond2, wert)]
    # Durchgaenge und Schatten als Intervalle (fuer doppelte Schattendurchgaenge)
    iv = collections.defaultdict(list)
    offen = {}
    # Monde hinter dem Planeten oder in seinem Schatten (alle Phaenomene, sichtbar oder nicht): dort sieht man
    # keine gegenseitige Bedeckung oder Verfinsterung, und ein verfinsterter Mond wirft keinen Schatten
    weg, weg_auf = collections.defaultdict(list), {}
    for r in sorted(z, key=lambda r: r[3]):
        if r[2] in ("occ_d", "ecl_d"):
            weg_auf[(r[0], r[1], r[2][:3])] = utc_aus_text(r[3])
        elif r[2] in ("occ_r", "ecl_r") and (r[0], r[1], r[2][:3]) in weg_auf:
            weg[(r[0], r[1])].append((weg_auf.pop((r[0], r[1], r[2][:3])), utc_aus_text(r[3])))

    def versteckt(planet, mond_, t):
        return any(a <= t <= b for a, b in weg[(planet, mond_)])
    for r in sorted(z, key=lambda r: r[3]):
        planet, mond_, art, t = r[0], r[1], r[2], utc_aus_text(r[3])
        if art in ("sha_i", "sha_e") and planet == "JUPITER":
            if art == "sha_i":
                offen[mond_] = t
            elif mond_ in offen:
                iv[mond_].append((offen.pop(mond_), t))
        if art[:3] in ("tra", "sha", "occ", "ecl") and r[4] == "1":
            smax = MOND_SONNE["JUPITER" if planet == "JUPITER" else mond_]
            ok, h, az = mondsicht(web, planet, t, smax)
            if ok:
                naechte[(planet, abenddatum(t))].append((t, art, mond_, None, None, h, az))
        elif art in ("mut_occ", "mut_ecl"):
            verlust = float(r[7])
            if verlust < 0.1:                 # schwaecher als 10 % sieht man nicht
                continue
            if versteckt(planet, mond_, t) or versteckt(planet, r[4], t):
                continue
            ok, h, az = mondsicht(web, planet, t, MOND_SONNE["JUPITER"])
            if ok:
                dauer = (utc_aus_text(r[6]) - utc_aus_text(r[5])).total_seconds() / 60
                naechte[(planet, abenddatum(t))].append((t, art, mond_, r[4], (verlust, dauer), h, az))
    # doppelte Schattendurchgaenge: Ueberlappung zweier Schattenintervalle, sichtbar ab der ersten sichtbaren Minute
    ms = sorted(iv)
    for a in range(len(ms)):
        for b in range(a + 1, len(ms)):
            for x0, x1 in iv[ms[a]]:
                for y0, y1 in iv[ms[b]]:
                    s0, s1 = max(x0, y0), min(x1, y1)
                    if s1 <= s0:
                        continue
                    t = s0
                    while t <= s1:
                        ok, h, az = mondsicht(web, "JUPITER", t, MOND_SONNE["JUPITER"])
                        if ok:
                            naechte[("JUPITER", abenddatum(t))].append((t, "dsh_i", ms[a], ms[b], s1, h, az))
                            break
                        t += dt.timedelta(minutes=5)
    for (planet, abend), xs in sorted(naechte.items()):
        xs.sort(key=lambda x: x[0])
        codes = {x[1] for x in xs}
        mond_ = "TITAN" if planet == "SATURN" else None
        # Teleskop-Ereignisse bleiben unter 0,5: sie stehen in der Liste, verdraengen aber auf der Startseite
        # ("Als Naechstes", ab 0,5) nicht die Ereignisse fuer bloßes Auge und Fernglas
        rang = (0.45 if "dsh_i" in codes else
                0.4 if any(x[1].startswith("mut") and x[4][0] >= 0.3 for x in xs) else
                0.3 if codes & {"sha_i", "sha_e", "mut_occ", "mut_ecl"} else 0.2)
        if planet == "SATURN":
            rang = 0.45 if codes & {"sha_i", "tra_i"} else 0.3
        h, az = max((x[5], x[6]) for x in xs)
        liste = [[iso(x[0]), x[1], x[2]] + ([x[3], round(x[4][0], 2), round(x[4][1])] if x[1].startswith("mut") else
                                          [x[3], iso(x[4])] if x[1] == "dsh_i" else []) for x in xs]
        kurz = "jupiter" if planet == "JUPITER" else "titan"
        neu(f"trab-{kurz}-{abend:%Y%m%d}", "trab", kurz, xs[0][0], objekt=planet, mond=mond_, liste=liste,
            beginn=iso(xs[0][0]), ende=iso(xs[-1][0]), mag=MOND_MAG["TITAN" if planet == "SATURN" else "IO"],
            sicht="ja", ausr="teleskop", hoehe=round(h, 1), azimut=round(az), rang=rang)
    # Iapetus: groesste Elongationen; sichtbar, wenn Saturn in der Nacht dunkel genug hoch steht
    for r in z:
        if r[1] != "IAPETUS":
            continue
        t = utc_aus_text(r[3])
        b = beste_nachtzeit(web, "SATURN", abenddatum(t), MOND_SONNE["IAPETUS"])
        west = r[2] == "gel_w"
        neu(f"trab-iapetus-{t:%Y%m%d}", "trab", "iapetus_w" if west else "iapetus_o", t, objekt="SATURN",
            mond="IAPETUS", abstand_bogensek=float(r[4]), nacht=abenddatum(t).isoformat(), mag=10.2 if west else 11.9,
            sicht="ja" if b and b[3] >= 60 else "nein", ausr="teleskop", beste_zeit=iso(b[0]) if b else None,
            hoehe=round(b[1], 1) if b else None, azimut=round(b[2]) if b else None, rang=0.25 if west else 0.15)
    # Mars: Phobos und Deimos zur Opposition
    opp = next((e for e in E if e["id"] == "pla-mars-opp"), None)
    if opp:
        # Mitternacht (UTC) der Oppositionsnacht, wie die Tageswerte von tools/monde
        t = dt.datetime.fromisoformat(opp["nacht"] + "T00:00:00+00:00") + dt.timedelta(days=1)
        tag = t.strftime("%Y-%m-%d")
        w = {r[1]: r for r in z if r[0] == "MARS" and r[3][:10] == tag}
        if "PHOBOS" in w and "DEIMOS" in w:
            b = beste_nachtzeit(web, "MARS", dt.date.fromisoformat(opp["nacht"]), MOND_SONNE["MARS"])
            neu(f"trab-mars-{t:%Y%m%d}", "trab", "mars", t, objekt="MARS", nacht=opp["nacht"],
                phobos=[float(w["PHOBOS"][4]), float(w["PHOBOS"][5])], deimos=[float(w["DEIMOS"][4]),
                                                                              float(w["DEIMOS"][5])],
                mars_radius=float(w["PHOBOS"][6]), mag_mars=opp["mag"], mag=float(w["PHOBOS"][5]),
                sicht="ja" if b and b[3] >= 60 else "nein", ausr="teleskop", beste_zeit=iso(b[0]) if b else None,
                hoehe=round(b[1], 1) if b else None, azimut=round(b[2]) if b else None, rang=0.3)


def schema_monde(lage, web, jahr):
    """Lage der Monde je Abend fuer das Monatsschema (make_site): zur Zeit der groessten Hoehe in der dunklen Nacht"""
    out = {}
    for planet, smax in (("JUPITER", MOND_SONNE["JUPITER"]), ("SATURN", MOND_SONNE["TITAN"])):
        reihen = []
        tag = dt.date(jahr, 1, 1)
        while tag.year == jahr:
            b = beste_nachtzeit(web, planet, tag, smax, schritt=15)
            if b and b[3] >= 30:
                t = b[0]
                monde, schatten = mond_zustand(lage, planet, t)
                reihen.append(dict(d=tag.isoformat(), t=iso(t), h=round(b[1]), m=monde, s=schatten,
                                   **({"b": round(lage.tag(planet, t, "b"), 1)} if planet == "SATURN" else {})))
            tag += dt.timedelta(days=1)
        out[planet] = dict(monde=lage.d["planeten"][planet]["monde"], naechte=reihen)
    return out


def zeit_aus_laenge(L, jahr):
    """Zeitpunkt (UTC) im Jahr, an dem die Sonnenlaenge L erreicht ist (Bisektion), sonst None"""
    t0 = dt.datetime(jahr, 1, 1, tzinfo=dt.timezone.utc)
    ts = [t0 + dt.timedelta(hours=6 * i) for i in range(4 * 366)]
    cand = None
    for a, b in zip(ts, ts[1:]):
        da = (sonnenlaenge(a) - L + 180) % 360 - 180
        db = (sonnenlaenge(b) - L + 180) % 360 - 180
        if da <= 0 < db and b.year == jahr:
            for _ in range(30):
                c = a + (b - a) / 2
                if (sonnenlaenge(c) - L + 180) % 360 - 180 <= 0:
                    a = c
                else:
                    b = c
            cand = a
    return cand


def nacht_von(t, dark):
    """Daten der Nacht, in die t faellt (Abenddatum in Ortszeit)"""
    abend = (ortszeit(t) - dt.timedelta(hours=12)).date() if ortszeit(t).hour < 12 else ortszeit(t).date()
    return dark.get(abend.isoformat())


METEOR_MAG = 6.5        # Meteorstroeme brauchen dunklen Himmel: wie ein Objekt von 6,5 mag (Sonne unter -12 Grad)
METEOR_RADIANT = 10.0   # und den Radianten mindestens 10 Grad hoch (darunter kaum Meteore)


def beste_hoehe(ra, dec, abend, web):
    """hoechste Radiantenhoehe in der Nacht mit Abenddatum abend, solange es nach der zentralen Regel dunkel genug
    ist (Sonne unter sonne_grenze(METEOR_MAG)): (hoehe, azimut, zeit) oder (-90, None, None)"""
    best = (-90, None, None)
    if abend is None:
        return best
    lat, lon = math.degrees(web.lat), web.lon
    t = dt.datetime(abend.year, abend.month, abend.day, 12, tzinfo=dt.timezone.utc)
    grenze = sonne_grenze(METEOR_MAG)
    for _ in range(24 * 6):
        if sonne_h(web, t) <= grenze:
            h, az = stern_hoehe_az(ra, dec, t, lat, lon)
            if h > best[0]:
                best = (h, az, t)
        t += dt.timedelta(minutes=10)
    return best


def lies_tabelle(name):
    return [r for r in csv.DictReader(l for l in open(HIER / name, encoding="utf-8") if not l.startswith("#"))]


def stroeme(jahr):
    """meteore_imo.csv hat je Strom eine Zeile je Kalenderjahr (Spalte jahr); fuer ein Jahr ohne eigenen IMO-Kalender
    gilt die Zeile des naechstliegenden Jahres (bei Gleichstand das spaetere)."""
    beste = {}
    for s in lies_tabelle("meteore_imo.csv"):
        k, d = s["kuerzel"], (abs(int(s["jahr"]) - jahr), -int(s["jahr"]))
        if k not in beste or d < beste[k][0]:
            beste[k] = (d, s)
    return [s for _, s in beste.values()]


def meteore(web, jahr, dark):
    lat, lon = math.degrees(web.lat), web.lon
    for s in stroeme(jahr):
        cand = zeit_aus_laenge(float(s["laenge_max"]), jahr)
        if cand is None:
            continue
        # Beobachtung in der Nacht um das Maximum: hoechste Radiantenhoehe in astronomischer Dunkelheit
        # Spalte nacht (MM-TT, Abenddatum): von der IMO genannte Hauptnacht, falls angegeben; sonst die Nacht um das Maximum
        abend = dt.date.fromisoformat(f"{jahr}-{s['nacht']}") if s.get("nacht") else abenddatum(cand)
        best = beste_hoehe(float(s["ra"]), float(s["dec"]), abend, web)
        f = web_beleuchtung(web, best[2] or cand)
        zhr = float(s["zhr"])
        hr = zhr * math.sin(math.radians(max(best[0], 0))) if best[0] > -90 else 0
        rang = (0.85 if zhr >= 80 else 0.5 if zhr >= 20 else 0.3) * (1 if f < 0.35 else 0.75 if f < 0.7 else 0.55)
        if best[0] < 15:
            rang *= 0.5
        sicht = "ja" if best[0] >= METEOR_RADIANT else "nein"
        neu(f"met-{s['kuerzel'].lower()}", "met", "maximum", cand, objekt=s["kuerzel"],
            name_de=s["name_de"], name_en=s["name_en"], zhr=zhr, rate_ort=round(hr), v=float(s["v"]),
            mond=round(f, 2), hoehe=round(best[0], 1) if best[1] is not None else None,
            azimut=round(best[1]) if best[1] is not None else None,
            beste_zeit=iso(best[2]), nacht=abend.isoformat() if best[2] else None,
            sicht=sicht, ausr="auge" if sicht == "ja" else None, rang=round(rang, 2))
    # moegliche Ausbrueche (Vorhersagen der IMO fuer dieses Jahr)
    n = collections.Counter()
    zeilen = [s for s in lies_tabelle("meteore_ausbrueche.csv") if int(s["jahr"]) == jahr]
    gruppen = {}                                  # mehrere Zeitpunkte desselben Stroms binnen 24 h: ein Ereignis
    for s in zeilen:
        g = next((k for k in gruppen if s["utc"] and k[0] == s["kuerzel"] and k[1] and
                  abs((utc_aus_text(s["utc"]) - utc_aus_text(k[1])).total_seconds()) < 86400), None)
        gruppen.setdefault(g or (s["kuerzel"], s["utc"], len(gruppen)), []).append(s)
    for gr in gruppen.values():
        s = max(gr, key=lambda q: float(q["zhr"] or 0))
        ra, dec = float(s["ra"]), float(s["dec"])
        zhr = float(s["zhr"]) if s["zhr"] else None
        if s["utc"]:                              # fester Zeitpunkt: Hoehe genau dann, nur bei Dunkelheit
            t = utc_aus_text(s["utc"])
            h, az = stern_hoehe_az(ra, dec, t, lat, lon)
            dunkel = sonne_h(web, t) <= sonne_grenze(METEOR_MAG)
            genau = True
        else:                                     # nur Sonnenlaenge: beste Hoehe in der Nacht
            t = zeit_aus_laenge(float(s["laenge"]), jahr)
            if t is None:
                continue
            h, az, tb = beste_hoehe(ra, dec, abenddatum(t), web)
            dunkel, genau = tb is not None, False
            if tb is None:
                h, az = stern_hoehe_az(ra, dec, t, lat, lon)
        f = web_beleuchtung(web, t)
        sicht = "ja" if dunkel and h >= METEOR_RADIANT else "nein"
        rang = 0.3
        if sicht == "ja" and h > 20:              # Hoehepunkt nur bei Radiant ueber 20 Grad
            rang = (0.75 if (zhr or 0) >= 100 else 0.55) * (1 if f < 0.35 else 0.9 if f < 0.7 else 0.8)
        k = s["kuerzel"].lower()
        n[k] += 1
        neu(f"met-{k}-ausbruch-{n[k]}", "met", "ausbruch" if genau else "ausbruch_nacht", t, objekt=s["kuerzel"],
            name_de=s["name_de"], name_en=s["name_en"], zhr=zhr, mond=round(f, 2),
            hoehe=round(h, 1), azimut=round(az), dunkel=dunkel, hinweis_de=s["hinweis_de"],
            hinweis_en=s["hinweis_en"], sicht=sicht, ausr="auge" if sicht == "ja" else None, rang=round(rang, 2),
            beste_zeit=iso(tb) if not genau else None, nacht=abenddatum(tb if not genau and tb else t).isoformat())
        if len(gr) > 1:
            E[-1]["zeiten"] = [[ortszeit(utc_aus_text(q["utc"])).strftime("%H:%M"), float(q["zhr"] or 0)]
                               for q in sorted(gr, key=lambda q: q["utc"])]


def web_beleuchtung(web, t):
    a = web.d["mond"]["abend"]
    i = round((web.minute(t) - a["t0"]) / a["dt"])
    i = max(0, min(i, len(a["f"]) - 1))
    return a["f"][i]


# ---------------------------------------------------------------- Naechte
def naechte(dark_z, web, jahr):
    """je Abenddatum: a/e = astronomische Dunkelheit (Sonne < -18 Grad), f = mondfreie Fenster, m = Beleuchtung"""
    sonne_ab = sorted(utc_aus_text(r[2]) for r in dark_z if r[0] == "sonne" and r[1] == "ab")
    sonne_auf = sorted(utc_aus_text(r[2]) for r in dark_z if r[0] == "sonne" and r[1] == "auf")
    fen = [(utc_aus_text(r[2]), utc_aus_text(r[3])) for r in dark_z if r[0] == "fenster" and r[1] == "dunkel"]
    m_auf = [web.zeit(x) for x in web.d["mond"]["auf"]]
    m_unt = [web.zeit(x) for x in web.d["mond"]["unter"]]
    out = {}
    tag = dt.date(jahr, 1, 1)
    while tag.year == jahr:
        mittag = dt.datetime(tag.year, tag.month, tag.day, 11, tzinfo=dt.timezone.utc)
        ende = mittag + dt.timedelta(days=1)
        a = next((x for x in sonne_ab if mittag <= x < ende), None)
        e = next((x for x in sonne_auf if (a or mittag) < x < ende), None)
        ff = [(x, y) for x, y in fen if mittag <= x < ende]
        sichtbar = []
        nacht0 = mittag + dt.timedelta(hours=6)
        for k, p in web.d["planeten"].items():     # mindestens 30 min ueber dem Horizont bei Dunkelheit
            dauer = sum(max(0, (min(web.zeit(t1), ende) - max(web.zeit(t0), nacht0)).total_seconds())
                        for art, t0, t1 in p.get("fenster", []))
            if dauer >= 1800:
                sichtbar.append(k)
        # gut sichtbare Planeten (hell) mit laengstem Fenster in der Nacht, Richtung in dessen Mitte
        gut = []
        for k in ("MERCURY", "VENUS", "MARS", "JUPITER", "SATURN"):
            iv = [(max(web.zeit(t0), nacht0), min(web.zeit(t1), ende))
                  for art, t0, t1 in web.d["planeten"].get(k, {}).get("fenster", [])]
            iv = [(x, y) for x, y in iv if (y - x).total_seconds() >= 1800]
            if iv:
                x, y = max(iv, key=lambda q: q[1] - q[0])
                _, az = web.hoehe_az(k, x + (y - x) / 2)
                gut.append((k, x, y, az))
        out[tag.isoformat()] = dict(
            a=a, e=e, f=ff, m=web_beleuchtung(web, mittag + dt.timedelta(hours=9)),
            ma=next((x for x in m_auf if mittag + dt.timedelta(hours=5) <= x < ende), None),
            mu=next((x for x in m_unt if mittag + dt.timedelta(hours=5) <= x < ende), None), p=sichtbar, g=gut)
        tag += dt.timedelta(days=1)
    return out


def hm(t):
    return ortszeit(t).strftime("%H:%M") if t else None


def tageszeit(x, y):
    """abend/nacht/morgen nach der Mitte des Fensters (Ortszeit), ganz bei mehr als 7 h"""
    if (y - x).total_seconds() > 7 * 3600:
        return "ganz"
    m = ortszeit(x + (y - x) / 2)
    h = m.hour + m.minute / 60
    return "abend" if 12 <= h < 22 else "nacht" if h >= 22 or h < 3 else "morgen"


# ---------------------------------------------------------------- Hoehepunkte, Kalender
def hoehepunkte(auswahl):
    kand = sorted((e for e in E if e["sicht"] == "ja" and e.get("ausr") and not e.get("_hp_nein")),
                  key=lambda e: -e["rang"])
    weg = set(auswahl.get("weg", []))
    # totale/ringfoermige/hybride Sonnenfinsternisse weltweit immer Hoehepunkt
    dazu = [e["id"] for e in E if e.get("_hp_immer")] + list(auswahl.get("dazu", []))
    wahl, typen, tage = [], collections.Counter(), set()
    for e in kand:
        if len(wahl) >= 5 or e["rang"] < 0.55:
            break
        if e["id"] in weg or typen[e["typ"]] >= 2 or e["utc"][:10] in tage:
            continue
        wahl.append(e["id"])
        typen[e["typ"]] += 1
        tage.add(e["utc"][:10])
    for e in kand:                       # mindestens drei
        if len(wahl) >= 3:
            break
        if e["id"] not in wahl and e["id"] not in weg:
            wahl.append(e["id"])
    for i in dazu:
        if i not in wahl:
            wahl.append(i)
    wahl = [i for i in wahl if i not in weg]
    zeit = {e["id"]: e["utc"] for e in E}
    return sorted(wahl, key=lambda i: zeit[i])


def ics(lang, jahr, ids_hp, ort, url):
    def esc(s):
        return s.replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")
    z = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//Year in the Sky//{jahr}//{lang.upper()}",
         "CALSCALE:GREGORIAN", "X-WR-CALNAME:" + esc(("Himmel über " if lang == "de" else "Sky over ")
                                                     + ort["name_" + lang] + f" {jahr}")]
    stempel = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    base = url + ("en/" if lang == "en" else "")
    p = lambda s: dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")
    for e in E:
        if e["sicht"] != "ja" or (e["rang"] < 0.4 and e["id"] not in ids_hp):
            continue
        if e["typ"] == "bed":                 # sichtbarer Kontakt; bei beiden Kontakten bis zum Austritt
            t = p(e["utc"]) - dt.timedelta(minutes=10)
            t2 = p(e["ende"]) + dt.timedelta(minutes=5) if e.get("ende") and e.get("beginn") else \
                p(e["utc"]) + dt.timedelta(minutes=5)
        elif e.get("beste_zeit") and e["typ"] in ("met", "pla"):
            t = p(e["beste_zeit"]) - dt.timedelta(minutes=30)
            t2 = t + dt.timedelta(minutes=90 if e["typ"] == "met" else 60)
        elif e["typ"] == "fin" and e.get("sicht_von"):
            t, t2 = p(e["sicht_von"]), p(e["sicht_bis"])
        else:
            t = p(e.get("beginn") or e["utc"])
            t2 = p(e["ende"]) if e.get("ende") else t + dt.timedelta(minutes=30)
        if t2 <= t:
            t2 = t + dt.timedelta(minutes=10)
        besch = e["text_" + lang]
        if e.get("azimut") is not None and e.get("hoehe") is not None and e["hoehe"] >= 0:
            besch += ("\n" + ("Richtung " if lang == "de" else "Direction ") + e["richtung_" + lang] + ", "
                      + texte.zahl(e["hoehe"], 0, lang) + ("° hoch" if lang == "de" else "° high"))
        besch += "\n" + ("Ort: " if lang == "de" else "Location: ") + ort["name_" + lang]
        z += ["BEGIN:VEVENT", f"UID:{e['id']}-{ort['id']}-{jahr}@year-in-the-sky.github.io", f"DTSTAMP:{stempel}",
              f"DTSTART:{t:%Y%m%dT%H%M%SZ}", f"DTEND:{t2:%Y%m%dT%H%M%SZ}",
              "SUMMARY:" + esc(e["titel_" + lang]), "DESCRIPTION:" + esc(besch),
              "LOCATION:" + esc(ort["name_" + lang]), f"URL:{base}#e-{e['id']}", "END:VEVENT"]
    z.append("END:VCALENDAR")
    return "\r\n".join(z) + "\r\n"


# ---------------------------------------------------------------- Hauptprogramm
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("jahr", type=int)
    ap.add_argument("aus")
    ap.add_argument("--ort", default="kiel", help="Kennung aus der Ortsliste")
    ap.add_argument("--orte", default=str(HIER.parents[2] / "data" / "orte.json"))
    ap.add_argument("--auswahl")
    ap.add_argument("--himmel", help="bahnen_<J>.json (Standard: neben dem Ortsordner, also $CHARTS/<J>/)")
    a = ap.parse_args()
    liste = json.loads(pathlib.Path(a.orte).read_text(encoding="utf-8"))
    orte = liste["orte"]
    standard = liste.get("standard", orte[0]["id"])
    ort = next((o for o in orte if o["id"] == a.ort), None)
    if not ort:
        sys.exit(f"Ort {a.ort} fehlt in {a.orte}")
    setze_zone(ort["tz"])
    texte.ORT.update(de=ort["name_de"], en=ort["name_en"])
    q, j, S, oid = pathlib.Path(a.csv), a.jahr, ort["kuerzel"], ort["id"]
    # der Standardort (Kiel) bleibt unter /<J>/, weitere Orte unter /<ort>/<J>/
    url = f"https://year-in-the-sky.github.io/{'' if oid == standard else oid + '/'}{j}/"
    aus = pathlib.Path(a.aus)
    aus.mkdir(parents=True, exist_ok=True)
    bahnen = pathlib.Path(a.himmel) if a.himmel else next(
        (p for p in (q.resolve().parent / f"bahnen_{j}.json", q.resolve().parent / "ergebnis" / f"bahnen_{j}.json",
                     q / f"bahnen_{j}.json") if p.exists()), None)
    web = Web(q / f"WEB_{S}_{j}.json", j, bahnen)
    if "pos" not in web.d and not bahnen:
        sys.exit(f"bahnen_{j}.json fehlt (neben {q.resolve()} oder --himmel); WEB_{S}_{j}.json hat keine Positionen")
    for k in ("lat", "lon"):
        if abs(web.d["ort"][k] - ort[k]) > 0.01:
            fehler(f"WEB_{S}_{j}.json: {k} {web.d['ort'][k]} passt nicht zu orte.json ({ort[k]})")

    KML_ORDNER[:] = [q.resolve().parent, q.resolve().parent / "ergebnis", q]
    ecl = lies_csv(q / f"ECLIPSE_{S}_{j}.csv", "ereignis,art,utc")
    occ = lies_csv(q / f"OCCULT_{S}_{j}.csv", "ereignis,art,utc")
    ast = lies_csv(q / f"ASTEROIDS_{S}_{j}.csv", "ereignis,objekt,utc")
    com = lies_csv(q / f"COMETS_{S}_{j}.csv", "ereignis,name,datum")
    drk = lies_csv(q / f"DARK_{S}_{j}.csv", "ereignis,art,utc")

    finsternisse(ecl, web, j)
    n_mond = bedeckungen(occ, web)
    kleinplaneten(ast, web)
    kometen(com, web)
    planeten(web, j)
    mond(web, j)
    mz, lage, mpfad = lies_monde(q, j)
    if mz is not None:
        trabanten(mz, web, j)
    nae = naechte(drk, web, j)
    meteore(web, j, nae)

    # nur Ereignisse, deren Ortszeit in diesem Jahr liegt (Silvesternacht nach Mitternacht gehoert zum Folgejahr)
    E[:] = [e for e in E if ortszeit(dt.datetime.strptime(e["utc"], "%Y-%m-%dT%H:%M:%SZ")).year == j]
    E.sort(key=lambda e: e["utc"])
    for e in E:                          # kein Ausruestungs-Chip, wenn nicht sichtbar
        if e["sicht"] == "nein":
            e["ausr"] = None
    ids = collections.Counter(e["id"] for e in E)
    for i, n in ids.items():
        if n > 1:
            fehler(f"ID doppelt: {i} ({n}x)")
    for e in E:
        for lang in ("de", "en"):
            e["titel_" + lang], e["text_" + lang] = titel_text(e, lang)
        if e.get("hoehe") is not None and e["hoehe"] < 0:    # nie negative Hoehen anzeigen
            e["hoehe"] = e["azimut"] = None
        if e.get("azimut") is not None:
            e["richtung_de"], e["richtung_en"] = richtung(e["azimut"], "de"), richtung(e["azimut"], "en")
        e["ortszeit"] = ortszeit(dt.datetime.strptime(e["utc"], "%Y-%m-%dT%H:%M:%SZ")
                                 .replace(tzinfo=dt.timezone.utc)).isoformat(timespec="minutes")
        e["rang"] = round(e["rang"], 2)
        for k in [k for k, v in e.items() if v is None]:
            del e[k]

    auswahl = {}
    pa = pathlib.Path(a.auswahl) if a.auswahl else HIER / "auswahl" / f"auswahl_{oid}_{j}.json"
    if pa.exists():
        auswahl = json.loads(pa.read_text(encoding="utf-8"))
        for i in auswahl.get("dazu", []) + auswahl.get("weg", []):
            if i not in ids:
                fehler(f"{pa.name}: unbekannte ID {i}")
    hp = hoehepunkte(auswahl)
    for e in E:                          # interne Merker nicht ausgeben
        for k in [k for k in e if k.startswith("_")]:
            del e[k]

    alt = aus / f"ereignisse_{oid}_{j}.json"
    if alt.exists():
        weg = {e["id"] for e in json.loads(alt.read_text(encoding="utf-8"))["ereignisse"]} - set(ids)
        if weg:
            WARN.append(f"{len(weg)} IDs gegenueber dem letzten Stand verschwunden, z. B. {sorted(weg)[:5]}")
    if FEHLER:
        print("FEHLER:\n  " + "\n  ".join(FEHLER), file=sys.stderr)
        sys.exit(1)

    def stand(name):
        if not name:
            return None
        p = q / name
        return dt.date.fromtimestamp(p.stat().st_mtime).isoformat() if p.exists() else None
    teile = {"fin": f"ECLIPSE_{S}_{j}.csv", "bed": f"OCCULT_{S}_{j}.csv", "klp": f"ASTEROIDS_{S}_{j}.csv",
             "kom": f"COMETS_{S}_{j}.csv", "pla": f"WEB_{S}_{j}.json", "mond": f"WEB_{S}_{j}.json",
             "trab": str(mpfad) if mpfad else None}
    kopf = dict(v=1, jahr=j, ort=dict(web.d["ort"], **ort), erzeugt=dt.date.today().isoformat(),
                stand={k: stand(v) for k, v in teile.items()}, hoehepunkte=hp,
                anzahl=dict(collections.Counter(e["typ"] for e in E)))
    alt.write_text(json.dumps(dict(kopf, ereignisse=E), ensure_ascii=False, separators=(",", ":")),
                   encoding="utf-8", newline="\n")
    if lage is not None:                 # Lage der Monde je Abend (Monatsschema in make_site)
        (aus / f"monde_{oid}_{j}.json").write_text(json.dumps(dict(jahr=j, ort=oid, tz=ort["tz"],
                                                                   planeten=schema_monde(lage, web, j)),
                                                              ensure_ascii=False, separators=(",", ":")),
                                                   encoding="utf-8", newline="\n")
    for lang in ("de", "en"):
        (aus / f"ereignisse_{oid}_{j}_{lang}.ics").write_text(ics(lang, j, set(hp), ort, url), encoding="utf-8",
                                                              newline="")
    # klein fuer die Startseite
    pl = {k: PLANET_DE[k] for k in PLANET_DE}
    def abend(e):                        # Meteorstroeme/Oppositionen: Abenddatum der besten Nacht (Feld nacht)
        return e.get("nacht") if e["typ"] in ("met", "pla") else None
    def zeit_start(e):                   # Opposition: Mitternacht der Nacht, sonst fiele sie schon am Abend aus der Liste
        if e["art"] != "opposition":
            return e["utc"]
        return (dt.date.fromisoformat(e["nacht"]) + dt.timedelta(days=1)).isoformat() + "T00:00:00Z"
    kurz = [dict(id=e["id"], t=zeit_start(e), de=e["titel_de"], en=e["titel_en"], r=e["rang"], a=e.get("ausr"),
                 xde=e["text_de"], xen=e["text_en"], typ=e["typ"], **({"n": abend(e)} if abend(e) else {}))
            for e in E if e["sicht"] == "ja" and e["rang"] >= 0.4 or e["id"] in hp]
    nn = [dict(d=d, a=hm(n["a"]), e=hm(n["e"]), f=[[hm(x), hm(y)] for x, y in n["f"]],
               dh=round(sum((y - x).total_seconds() for x, y in n["f"]) / 3600, 1), m=round(n["m"], 2),
               ma=hm(n["ma"]), mu=hm(n["mu"]), p=[pl[k] for k in n["p"] if k != "PLUTO"],
               pe=[PLANET_EN.get(k, k.title()) for k in n["p"] if k != "PLUTO"],
               g=[dict(de=pl[k], en=PLANET_EN.get(k, k.title()), v=hm(x), b=hm(y), az=round(az) % 360,
                       z=tageszeit(x, y)) for k, x, y, az in n["g"]]) for d, n in nae.items()]
    (aus / f"heute_{oid}_{j}.json").write_text(json.dumps(dict(jahr=j, ort=oid, tz=ort["tz"], hoehepunkte=hp, ereignisse=kurz, naechte=nn),
                                                    ensure_ascii=False, separators=(",", ":")),
                                         encoding="utf-8", newline="\n")
    print(f"{oid} {j}: {len(E)} Ereignisse {kopf['anzahl']}, davon Mondbedeckungen beobachtbar {n_mond}; "
          f"Hoehepunkte {hp}")
    for w in WARN:
        print("Hinweis:", w)


if __name__ == "__main__":
    main()
