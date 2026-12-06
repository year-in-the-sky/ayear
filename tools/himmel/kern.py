"""
himmel.kern - Zeit und Koordinaten fuer beliebigen Ort und beliebige Zeit (numpy, ohne SPICE)

Zeit
    utc(lokal, tz)            lokale Uhrzeit (naiv oder ISO-Text) in Zone tz ("Europe/Berlin", Sommerzeit
                              ueber zoneinfo) -> datetime in UTC
    lokal(t_utc, tz)          UTC -> lokale Zeit (aware)
    jd(t_utc)                 Julianisches Datum (UTC) fuer datetime oder Liste
    Zeit(t_utc)               Zeitachse: .jd_ut1, .jd_tt, .T (Jhdt. TT seit J2000), .et (s TDB seit J2000)
Koordinaten (Grad; Vektoren als (..., 3))
    praezession(T)            Matrix J2000 -> mittleres Aequinoktium des Datums (IAU 2006, Capitaine)
    nutation(T)               (dpsi, deps, eps) in Grad, verkuerzte Reihe (~0,5")
    matrix_datum(T)           J2000 -> wahres Aequinoktium des Datums (N * P)
    gast(zeit)                scheinbare Sternzeit Greenwich in Grad
    sterne_datum(...)         Katalogsterne -> scheinbare RA/Dec des Datums (Eigenbewegung, Aberration,
                              Praezession, Nutation)
    j2000_datum(vek, zeit)    Vektor J2000 -> wahres Aequinoktium des Datums
    topozentrisch(vek, zeit, ort)   geozentrischer Vektor (Datum, km) -> topozentrisch
    azalt(ra, dec, zeit, ort, refraktion=True)  RA/Dec des Datums -> Azimut (N=0, O=90), Hoehe
    radec(az, alt, zeit, ort, refraktion=True)  Umkehrung
    refraktion(h_wahr, p, T)  Saemundsson; refraktion_weg(h_scheinbar) Bennett

Genauigkeit: Ort der Sterne besser als 1" (ohne Lichtablenkung, Aberration ohne Exzentrizitaetsterm 0,3"),
Sternzeit mit UT1 = UTC (|DUT1| < 0,9 s). Fuer Karten und Aufsuchkarten reicht das reichlich.
"""
import datetime as dt
import math
from dataclasses import dataclass
from zoneinfo import ZoneInfo

import numpy as np

AS = math.pi / (180.0 * 3600.0)            # Bogensekunde in rad
DAT = 37.0                                  # TAI-UTC seit 2017; neue Schaltsekunden sind nicht angekuendigt
TT_TAI = 32.184
WGS_A, WGS_F = 6378.137, 1 / 298.257223563


@dataclass
class Ort:
    """Beobachtungsort: Breite, Laenge (Ost positiv) in Grad, Hoehe in m, Zeitzone (IANA)"""
    lat: float
    lon: float
    h: float = 0.0
    tz: str = "Europe/Berlin"
    name: str = ""
    druck: float = 1010.0                   # hPa, fuer die Refraktion
    temp: float = 10.0                      # Grad C

    def vektor_itrs(self):
        """geozentrischer Ortsvektor (km) im erdfesten System, WGS84"""
        p, l = math.radians(self.lat), math.radians(self.lon)
        e2 = WGS_F * (2 - WGS_F)
        n = WGS_A / math.sqrt(1 - e2 * math.sin(p) ** 2)
        hk = self.h / 1000.0
        return np.array([(n + hk) * math.cos(p) * math.cos(l), (n + hk) * math.cos(p) * math.sin(l),
                         (n * (1 - e2) + hk) * math.sin(p)])


def _orte_liste():
    """Orte aus data/orte.json (tools/orte.py), Schluessel Kurzname DE ("Kiel"), Standardort zuerst"""
    try:
        import pathlib
        import sys
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
        import orte
        std, alle = orte.standard(), orte.alle()
        return {o["kurz"]["de"]: Ort(o["lat"], o["lon"], o["h"], o["tz"], o["kurz"]["de"])
                for o in sorted(alle.values(), key=lambda o: o["id"] != std)}
    except Exception:                           # ohne tools/orte.py: Kiel wie in den PDFs (KIELSTW)
        return {"Kiel": Ort(54.3333, 10.1803, 20, "Europe/Berlin", "Kiel")}


ORTE = _orte_liste()  # Orte aus data/orte.json (Kiel = KIELSTW wie in den PDFs) zuerst, dazu eine feste Auswahl
for _k, _o in {         # (ein gleichnamiger Ort aus orte.json hat Vorrang); weitere ueber Ort(...)
    "Hamburg": Ort(53.5511, 9.9937, 10, "Europe/Berlin", "Hamburg"),
    "Berlin": Ort(52.5200, 13.4050, 35, "Europe/Berlin", "Berlin"),
    "München": Ort(48.1372, 11.5756, 520, "Europe/Berlin", "München"),
    "Wien": Ort(48.2082, 16.3738, 180, "Europe/Vienna", "Wien"),
    "Zürich": Ort(47.3769, 8.5417, 410, "Europe/Zurich", "Zürich"),
    "London": Ort(51.5072, -0.1276, 20, "Europe/London", "London"),
    "New York": Ort(40.7128, -74.0060, 10, "America/New_York", "New York"),
}.items():
    ORTE.setdefault(_k, _o)


# ------------------------------------------------------------------ Zeit

def utc(lokal, tz="Europe/Berlin"):
    """lokale Zeit -> UTC. lokal: datetime (naiv = in Zone tz) oder ISO-Text 'JJJJ-MM-TT HH:MM'.
    Bei der doppelten Stunde im Herbst gilt die erste (Sommerzeit, fold=0)."""
    if isinstance(lokal, str):
        lokal = dt.datetime.fromisoformat(lokal)
    if lokal.tzinfo is None:
        lokal = lokal.replace(tzinfo=ZoneInfo(tz))
    return lokal.astimezone(dt.timezone.utc)


def lokal(t_utc, tz="Europe/Berlin"):
    if t_utc.tzinfo is None:
        t_utc = t_utc.replace(tzinfo=dt.timezone.utc)
    return t_utc.astimezone(ZoneInfo(tz))


_J2000_UTC = dt.datetime(2000, 1, 1, 12, tzinfo=dt.timezone.utc)


def jd(t):
    """Julianisches Datum (UTC-Zeitskala) fuer datetime oder Folge davon"""
    if isinstance(t, dt.datetime):
        if t.tzinfo is None:
            t = t.replace(tzinfo=dt.timezone.utc)
        return 2451545.0 + (t - _J2000_UTC).total_seconds() / 86400.0
    return np.array([jd(x) for x in t])


class Zeit:
    """Zeitachse aus UTC (datetime, Folge davon oder JD-Array). dut1 = UT1-UTC in s."""

    def __init__(self, t, dut1=0.0):
        if isinstance(t, dt.datetime) or (isinstance(t, (list, tuple)) and t and isinstance(t[0], dt.datetime)):
            t = jd(t)
        self.jd_utc = np.asarray(t, float)
        self.jd_ut1 = self.jd_utc + dut1 / 86400.0
        self.jd_tt = self.jd_utc + (DAT + TT_TAI) / 86400.0
        self.T = (self.jd_tt - 2451545.0) / 36525.0
        self.et = (self.jd_tt - 2451545.0) * 86400.0          # TDB ~ TT (< 2 ms)

    def __len__(self):
        return self.jd_utc.size


# ------------------------------------------------------------------ Drehungen

def _r1(a):
    c, s = np.cos(a), np.sin(a)
    o, z = np.ones_like(a), np.zeros_like(a)
    return np.stack([np.stack([o, z, z], -1), np.stack([z, c, s], -1), np.stack([z, -s, c], -1)], -2)


def _r2(a):
    c, s = np.cos(a), np.sin(a)
    o, z = np.ones_like(a), np.zeros_like(a)
    return np.stack([np.stack([c, z, -s], -1), np.stack([z, o, z], -1), np.stack([s, z, c], -1)], -2)


def _r3(a):
    c, s = np.cos(a), np.sin(a)
    o, z = np.ones_like(a), np.zeros_like(a)
    return np.stack([np.stack([c, s, z], -1), np.stack([-s, c, z], -1), np.stack([z, z, o], -1)], -2)


def vektor(ra, dec):
    """RA/Dec (Grad) -> Einheitsvektor (..., 3)"""
    r, d = np.radians(ra), np.radians(dec)
    return np.stack([np.cos(d) * np.cos(r), np.cos(d) * np.sin(r), np.sin(d)], -1)


def kugel(v):
    """Vektor (..., 3) -> (ra [0, 360), dec) in Grad"""
    v = np.asarray(v, float)
    r = np.linalg.norm(v, axis=-1)
    return np.degrees(np.arctan2(v[..., 1], v[..., 0])) % 360.0, np.degrees(np.arcsin(v[..., 2] / r))


# ------------------------------------------------------------------ Praezession, Nutation, Sternzeit

def eps_mittel(T):
    """mittlere Schiefe der Ekliptik (IAU 2006) in rad"""
    return (84381.406 - 46.836769 * T - 0.0001831 * T ** 2 + 0.00200340 * T ** 3) * AS


def praezession(T):
    """J2000 -> mittleres Aequinoktium des Datums (IAU 2006, Winkel zeta, z, theta nach Capitaine et al. 2003)"""
    T = np.asarray(T, float)
    zeta = (2.650545 + 2306.083227 * T + 0.2988499 * T ** 2 + 0.01801828 * T ** 3 - 0.000005971 * T ** 4) * AS
    z = (-2.650545 + 2306.077181 * T + 1.0927348 * T ** 2 + 0.01826837 * T ** 3 - 0.000028596 * T ** 4) * AS
    th = (2004.191903 * T - 0.4294934 * T ** 2 - 0.04182264 * T ** 3 - 0.000007089 * T ** 4) * AS
    return _r3(-z) @ _r2(th) @ _r3(-zeta)


def nutation(T):
    """verkuerzte Nutationsreihe (IAU 1980, vier groesste Terme; Fehler < 0,5"): dpsi, deps, eps_wahr in rad"""
    T = np.asarray(T, float)
    om = np.radians(125.04452 - 1934.136261 * T)
    ls = np.radians(280.4665 + 36000.7698 * T)
    lm = np.radians(218.3165 + 481267.8813 * T)
    dpsi = (-17.20 * np.sin(om) - 1.32 * np.sin(2 * ls) - 0.23 * np.sin(2 * lm) + 0.21 * np.sin(2 * om)) * AS
    deps = (9.20 * np.cos(om) + 0.57 * np.cos(2 * ls) + 0.10 * np.cos(2 * lm) - 0.09 * np.cos(2 * om)) * AS
    e0 = eps_mittel(T)
    return dpsi, deps, e0 + deps


def matrix_datum(T):
    """J2000 -> wahres Aequinoktium des Datums: N(T) @ P(T)"""
    T = np.asarray(T, float)
    dpsi, deps, e = nutation(T)
    n = _r1(-e) @ _r3(-dpsi) @ _r1(eps_mittel(T))
    return n @ praezession(T)


def gast(zeit):
    """scheinbare Sternzeit Greenwich (Grad): Erdrotationswinkel + Praezession (IAU 2006) + Gleichung der Aequinoktien"""
    du = zeit.jd_ut1 - 2451545.0
    era = 2 * np.pi * ((0.7790572732640 + 0.00273781191135448 * du + du) % 1.0)
    T = zeit.T
    gmst = era + (0.014506 + 4612.156534 * T + 1.3915817 * T ** 2 - 0.00000044 * T ** 3) * AS
    dpsi, _, e = nutation(T)
    return np.degrees(gmst + dpsi * np.cos(e)) % 360.0


# ------------------------------------------------------------------ Sterne

def _beta_erde(T):
    """Geschwindigkeit der Erde / c im J2000-Aequatorsystem, Kreisbahnnaeherung (Fehler ~0,3")"""
    T = np.asarray(T, float)
    m = np.radians(357.52911 + 35999.05029 * T)
    l = np.radians(280.46646 + 36000.76983 * T) + np.radians(1.914602 * np.sin(m) + 0.019993 * np.sin(2 * m))
    k = 20.49552 * AS
    e = eps_mittel(0.0)
    bx, by = k * np.sin(l), -k * np.cos(l)                  # ekliptikal; Erde laeuft bei Sonnenlaenge - 90 Grad
    return np.stack([bx, by * np.cos(e), by * np.sin(e)], -1)


def sterne_datum(ra, dec, pmra, pmdec, zeit, epoche=2000.0, aberration=True):
    """Katalogsterne (ICRS, Epoche 'epoche', pm in mas/a, pmra mit cos dec) -> scheinbare RA/Dec des Datums.
    zeit: Zeit mit einem Zeitpunkt (Skalar). Ergebnis in Grad."""
    T = float(np.ravel(zeit.T)[0])
    jahre = 2000.0 + T * 100.0 - epoche
    d0 = np.radians(dec)
    dec1 = dec + jahre * np.asarray(pmdec, float) / 3.6e6
    ra1 = ra + jahre * np.asarray(pmra, float) / 3.6e6 / np.maximum(np.cos(d0), 1e-9)
    u = vektor(ra1, dec1)
    if aberration:
        b = _beta_erde(T)
        u = u + b - (u @ b)[..., None] * u
        u /= np.linalg.norm(u, axis=-1)[..., None]
    return kugel(u @ matrix_datum(T).T)


def j2000_datum(v, zeit):
    """Vektor(en) im J2000-System -> wahres Aequinoktium des Datums; v (n, 3) zu n Zeitpunkten oder (3,)"""
    m = matrix_datum(zeit.T)
    v = np.asarray(v, float)
    if m.ndim == 2:
        return v @ m.T
    return np.einsum("nij,nj->ni", m, v)


def topozentrisch(v, zeit, ort):
    """geozentrischer Vektor (km, wahres Aequinoktium des Datums) -> topozentrisch (gleiche Achsen)"""
    g = np.radians(gast(zeit))
    r = ort.vektor_itrs()
    c, s = np.cos(g), np.sin(g)
    obs = np.stack([c * r[0] - s * r[1], s * r[0] + c * r[1], np.full_like(g, r[2])], -1)
    return np.asarray(v, float) - obs


# ------------------------------------------------------------------ Horizont

def refraktion(h, druck=1010.0, temp=10.0):
    """Refraktion (Grad) fuer die wahre Hoehe h (Grad), Saemundsson; unter -2 Grad keine"""
    h = np.asarray(h, float)
    hh = np.maximum(h, -1.9)
    r = 1.02 / np.tan(np.radians(hh + 10.3 / (hh + 5.11))) / 60.0
    r *= druck / 1010.0 * 283.0 / (273.0 + temp)
    return np.where(h > -2.0, r, 0.0)


def refraktion_weg(h, druck=1010.0, temp=10.0):
    """Refraktion (Grad) fuer die scheinbare Hoehe h (Grad), Bennett"""
    h = np.asarray(h, float)
    hh = np.maximum(h, -1.5)
    r = 1.0 / np.tan(np.radians(hh + 7.31 / (hh + 4.4))) / 60.0
    r *= druck / 1010.0 * 283.0 / (273.0 + temp)
    return np.where(h > -1.6, r, 0.0)


def azalt(ra, dec, zeit, ort, refraktion_an=True):
    """RA/Dec des Datums (Grad) -> Azimut (Nord 0, Ost 90) und Hoehe (Grad), optional mit Refraktion"""
    lst = gast(zeit) + ort.lon
    H = np.radians(lst - np.asarray(ra, float))
    d, p = np.radians(dec), math.radians(ort.lat)
    alt = np.degrees(np.arcsin(np.sin(p) * np.sin(d) + np.cos(p) * np.cos(d) * np.cos(H)))
    az = np.degrees(np.arctan2(-np.cos(d) * np.sin(H), np.sin(d) * np.cos(p) - np.cos(d) * np.sin(p) * np.cos(H)))
    if refraktion_an:
        alt = alt + refraktion(alt, ort.druck, ort.temp)
    return az % 360.0, alt


def radec(az, alt, zeit, ort, refraktion_an=True):
    """Azimut/Hoehe (scheinbar, wenn refraktion_an) -> RA/Dec des Datums (Grad)"""
    alt = np.asarray(alt, float)
    if refraktion_an:
        alt = alt - refraktion_weg(alt, ort.druck, ort.temp)
    a, h, p = np.radians(az), np.radians(alt), math.radians(ort.lat)
    d = np.arcsin(np.sin(p) * np.sin(h) + np.cos(p) * np.cos(h) * np.cos(a))
    H = np.arctan2(-np.cos(h) * np.sin(a), np.sin(h) * np.cos(p) - np.cos(h) * np.sin(p) * np.cos(a))
    lst = gast(zeit) + ort.lon
    return (lst - np.degrees(H)) % 360.0, np.degrees(d)


def winkelabstand(ra1, dec1, ra2, dec2):
    """Winkelabstand (Grad)"""
    a, b = vektor(ra1, dec1), vektor(ra2, dec2)
    return np.degrees(np.arctan2(np.linalg.norm(np.cross(a, b), axis=-1), np.sum(a * b, axis=-1)))
