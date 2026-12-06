"""
himmel.ephem - Sonne, Mond, Planeten, Kleinplaneten (SPK) und Kometen (Bahnelemente) aus NAIF SPICE/DE442

Ohne spiceypy: CSPICE als DLL ueber ctypes. Die DLL entsteht einmal aus der statischen Bibliothek des Projekts:
    gcc -shared -static-libgcc -o cspice.dll -Wl,--whole-archive cspice.a -Wl,--no-whole-archive -lm
Umgebung:  CSPICE_DLL (Standard $AYEAR/spice/toolkit-mingw/cspice/lib/cspice.dll),
           MK         (Standard $AYEAR/spice/kernels/ayear.tm), AYEAR (Standard ~/rechner/ayear)

    from himmel import ephem, kern
    z = kern.Zeit([kern.utc("2027-03-01 21:00")])
    ra, dec, dist = ephem.scheinbar("MARS", z, ort=kern.ORTE["Kiel"])    # topozentrisch, wahres Aequinoktium
    ephem.lade("C:/.../2000004.bsp");  ephem.scheinbar(2000004, z)       # Kleinplanet aus Horizons-SPK
    k = ephem.Bahn(q=1.2, e=0.99, i=45, knoten=120, peri=80, tp_jd=2461500.5)  # Komet, Zweikoerperbahn
    ephem.scheinbar(k, z)
Alle Orte sind scheinbar wie SPICE 'LT+S' (Lichtlaufzeit, Aberration), danach Praezession/Nutation (himmel.kern).
"""
import ctypes as C
import math
import os
import pathlib

import numpy as np

from . import kern

_AYEAR = pathlib.Path(os.environ.get("AYEAR", pathlib.Path.home() / "rechner" / "ayear"))
_lib = None
GM_SONNE = 132712440041.279419          # km^3/s^2, gm_de440.tpc
KOERPER = {   # Name im Projekt (sprache.koerper) -> SPICE-Name
    "SONNE": "SUN", "MOND": "MOON", "MERKUR": "MERCURY", "VENUS": "VENUS", "MARS": "MARS BARYCENTER",
    "JUPITER": "JUPITER BARYCENTER", "SATURN": "SATURN BARYCENTER", "URANUS": "URANUS BARYCENTER",
    "NEPTUN": "NEPTUNE BARYCENTER", "PLUTO": "PLUTO BARYCENTER"}
RADIUS_KM = {"SONNE": 696000.0, "MOND": 1737.4, "MERKUR": 2439.7, "VENUS": 6051.8, "MARS": 3389.5,
             "JUPITER": 69911.0, "SATURN": 58232.0, "URANUS": 25362.0, "NEPTUN": 24622.0, "PLUTO": 1188.3}


class SpiceFehler(RuntimeError):
    pass


def _dll():
    global _lib
    if _lib is not None:
        return _lib
    pfad = os.environ.get("CSPICE_DLL", str(_AYEAR / "spice" / "toolkit-mingw" / "cspice" / "lib" / "cspice.dll"))
    if hasattr(os, "add_dll_directory"):
        for d in (os.path.dirname(pfad), r"C:\msys64\ucrt64\bin"):
            if os.path.isdir(d):
                os.add_dll_directory(d)
    lib = C.CDLL(pfad)
    D3, D6 = C.c_double * 3, C.c_double * 6
    sig = {
        "furnsh_c": ([C.c_char_p], None), "unload_c": ([C.c_char_p], None),
        "erract_c": ([C.c_char_p, C.c_int, C.c_char_p], None), "errprt_c": ([C.c_char_p, C.c_int, C.c_char_p], None),
        "failed_c": ([], C.c_int), "reset_c": ([], None), "getmsg_c": ([C.c_char_p, C.c_int, C.c_char_p], None),
        "str2et_c": ([C.c_char_p, C.POINTER(C.c_double)], None),
        "spkpos_c": ([C.c_char_p, C.c_double, C.c_char_p, C.c_char_p, C.c_char_p, D3, C.POINTER(C.c_double)], None),
        "spkezr_c": ([C.c_char_p, C.c_double, C.c_char_p, C.c_char_p, C.c_char_p, D6, C.POINTER(C.c_double)], None),
        "conics_c": ([C.c_double * 8, C.c_double, D6], None),
        "stelab_c": ([D3, D3, D3], None),
        "pxform_c": ([C.c_char_p, C.c_char_p, C.c_double, (C.c_double * 3) * 3], None),
    }
    for n, (a, r) in sig.items():
        f = getattr(lib, n)
        f.argtypes, f.restype = a, r
    lib.erract_c(b"SET", 0, C.create_string_buffer(b"RETURN", 16))
    lib.errprt_c(b"SET", 0, C.create_string_buffer(b"NONE", 16))
    _lib = lib
    lade(os.environ.get("MK", str(_AYEAR / "spice" / "kernels" / "ayear.tm")))
    return lib


def _pruefe():
    if _lib.failed_c():
        b = C.create_string_buffer(1841)
        _lib.getmsg_c(b"LONG", 1841, b)
        _lib.reset_c()
        raise SpiceFehler(b.value.decode(errors="replace"))


def lade(pfad):
    """Kernel oder Metakernel laden (z. B. SPK eines Kleinplaneten aus Horizons)"""
    lib = _dll()
    lib.furnsh_c(str(pfad).replace("\\", "/").encode())
    _pruefe()


def et(text):
    """SPICE-Zeittext ('2027-03-01T20:00:00 UTC') -> ET"""
    lib, x = _dll(), C.c_double()
    lib.str2et_c(text.encode(), C.byref(x))
    _pruefe()
    return x.value


def _name(k):
    if isinstance(k, (int, np.integer)):
        return str(int(k)).encode()
    return KOERPER.get(str(k).upper(), str(k)).encode()


def zustand(ziel, ets, bezug="EARTH", korrektur="LT+S", rahmen="J2000"):
    """Zustandsvektoren (n, 6) in km, km/s und Lichtlaufzeiten (n,)"""
    lib = _dll()
    ets = np.atleast_1d(np.asarray(ets, float))
    out, lt = np.empty((ets.size, 6)), np.empty(ets.size)
    s, l = (C.c_double * 6)(), C.c_double()
    zn, bn, kn, rn = _name(ziel), _name(bezug), korrektur.encode(), rahmen.encode()
    for i, e in enumerate(ets):
        lib.spkezr_c(zn, float(e), rn, kn, bn, s, C.byref(l))
        _pruefe()
        out[i], lt[i] = s[:], l.value
    return out, lt


def position(ziel, ets, bezug="EARTH", korrektur="LT+S", rahmen="J2000"):
    """Ortsvektoren (n, 3) in km"""
    lib = _dll()
    ets = np.atleast_1d(np.asarray(ets, float))
    out = np.empty((ets.size, 3))
    p, l = (C.c_double * 3)(), C.c_double()
    zn, bn, kn, rn = _name(ziel), _name(bezug), korrektur.encode(), rahmen.encode()
    for i, e in enumerate(ets):
        lib.spkpos_c(zn, float(e), rn, kn, bn, p, C.byref(l))
        _pruefe()
        out[i] = p[:]
    return out


def _ekl_j2000(e):
    lib = _dll()
    m = ((C.c_double * 3) * 3)()
    lib.pxform_c(b"ECLIPJ2000", b"J2000", float(e), m)
    _pruefe()
    return np.array([list(r) for r in m])


class Bahn:
    """Zweikoerperbahn um die Sonne (Kometen, MPC-Elemente): Periheldistanz q (AE), Exzentrizitaet e,
    Neigung i, Knoten, Perihelargument (Grad, Ekliptik J2000), Periheldurchgang tp_jd (TT), Name optional.
    Fuer Kleinplaneten lieber die SPK aus Horizons (mit Stoerungen)."""
    AE = 149597870.7

    def __init__(self, q, e, i, knoten, peri, tp_jd, name="", H=None, n=None, G=None):
        self.name, self.H, self.n, self.G = name, H, n, G
        tp = (tp_jd - 2451545.0) * 86400.0
        self.elts = (C.c_double * 8)(q * self.AE, e, math.radians(i), math.radians(knoten), math.radians(peri),
                                     0.0, tp, GM_SONNE)
        self.m = None

    def helio(self, e):
        """heliozentrischer Zustand (km, km/s) im J2000-Aequatorsystem"""
        lib = _dll()
        s = (C.c_double * 6)()
        lib.conics_c(self.elts, float(e), s)
        _pruefe()
        if self.m is None:
            self.m = _ekl_j2000(e)
        return np.concatenate([self.m @ np.array(s[:3]), self.m @ np.array(s[3:])])


def _bahn_geozentrisch(b, ets, aberration=True):
    """wie spkpos 'LT+S' ('LT' ohne aberration) fuer eine Bahn: Lichtlaufzeit iteriert, dann Aberration (stelab)"""
    lib = _dll()
    out = np.empty((len(ets), 3))
    erde, _ = zustand("EARTH", ets, "SOLAR SYSTEM BARYCENTER", "NONE")
    for k, e in enumerate(ets):
        lt = 0.0
        for _ in range(4):
            sonne = position("SUN", e - lt, "SOLAR SYSTEM BARYCENTER", "NONE")[0]
            r = sonne + b.helio(e - lt)[:3] - erde[k, :3]
            lt = np.linalg.norm(r) / 299792.458
        if not aberration:
            out[k] = r
            continue
        a = (C.c_double * 3)()
        lib.stelab_c((C.c_double * 3)(*r), (C.c_double * 3)(*erde[k, 3:]), a)
        _pruefe()
        out[k] = np.array(a[:])
    return out


def geozentrisch(ziel, zeit, korrektur="LT+S"):
    """geozentrischer scheinbarer ('LT+S') oder astrometrischer ('LT') Ortsvektor (n, 3) km, J2000-Achsen"""
    if isinstance(ziel, Bahn):
        return _bahn_geozentrisch(ziel, zeit.et, korrektur == "LT+S")
    return position(ziel, zeit.et, korrektur=korrektur)


def astrometrisch(ziel, zeit):
    """astrometrische RA/Dec J2000 (ICRF, nur Lichtlaufzeit; so stehen Sterne in den Katalogen) und Abstand km,
    geozentrisch: fuer Aufsuchkarten im Aequinoktium J2000"""
    v = geozentrisch(ziel, zeit, "LT")
    ra, dec = kern.kugel(v)
    return ra, dec, np.linalg.norm(v, axis=-1)


def scheinbar(ziel, zeit, ort=None):
    """scheinbare RA/Dec des Datums (Grad) und Abstand (km); mit ort topozentrisch.
    ziel: Projektname ('MARS', 'MOND' ...), SPICE-Name/-Nummer oder Bahn."""
    v = kern.j2000_datum(geozentrisch(ziel, zeit), zeit)
    if ort is not None:
        v = kern.topozentrisch(v, zeit, ort)
    ra, dec = kern.kugel(v)
    return ra, dec, np.linalg.norm(v, axis=-1)


def phasenwinkel(ziel, zeit):
    """Phasenwinkel (Grad), Abstand Sonne (AE) und Erde (AE), geozentrisch"""
    g = geozentrisch(ziel, zeit)
    s = position("SUN", zeit.et)
    if isinstance(ziel, Bahn):
        h = np.array([ziel.helio(e)[:3] for e in zeit.et])
    else:
        h = g - s
    r, d = np.linalg.norm(h, axis=-1), np.linalg.norm(g, axis=-1)
    i = np.degrees(np.arccos(np.clip(np.sum(h * g, -1) / (r * d), -1, 1)))
    return i, r / Bahn.AE, d / Bahn.AE


_SATURNPOL = kern.vektor(40.589, 83.537)


def helligkeit(ziel, zeit):
    """scheinbare Helligkeit (mag): Planeten nach Meeus (Kap. 41), Mond grob, Bahn mit H, n (Komet) oder H, G"""
    if str(ziel).upper() == "SONNE":
        d = np.linalg.norm(position("SUN", zeit.et), axis=-1) / Bahn.AE
        return -26.74 + 5 * np.log10(d)
    i, r, d = phasenwinkel(ziel, zeit)
    l5 = 5 * np.log10(r * d)
    if isinstance(ziel, Bahn):
        if ziel.n is not None:                        # Komet: m = H + 5 lg d + 2,5 n lg r
            return ziel.H + 5 * np.log10(d) + 2.5 * ziel.n * np.log10(r)
        a = np.radians(i)
        G = ziel.G if ziel.G is not None else 0.15
        phi = (1 - G) * np.exp(-3.33 * np.tan(a / 2) ** 0.63) + G * np.exp(-1.87 * np.tan(a / 2) ** 1.22)
        return ziel.H + l5 - 2.5 * np.log10(phi)
    n = str(ziel).upper()
    if n == "MOND":
        return -12.73 + 0.026 * i + 4e-9 * i ** 4
    if n == "SATURN":
        g = geozentrisch("SATURN", zeit)
        sb = np.abs(np.sum(-g / np.linalg.norm(g, axis=-1)[:, None] * _SATURNPOL, -1))
        return -8.88 + l5 - 2.60 * sb + 1.25 * sb ** 2     # Ring; ohne den kleinen Term 0,044 |dU|
    k = {"MERKUR": (-0.42, 0.0380, -0.000273, 0.000002), "VENUS": (-4.40, 0.0009, 0.000239, -0.00000065),
         "MARS": (-1.52, 0.016, 0, 0), "JUPITER": (-9.40, 0.005, 0, 0), "URANUS": (-7.19, 0, 0, 0),
         "NEPTUN": (-6.87, 0, 0, 0), "PLUTO": (-1.0, 0, 0, 0)}.get(n)
    if k is None:
        return np.full(i.shape, np.nan)
    return k[0] + l5 + k[1] * i + k[2] * i ** 2 + k[3] * i ** 3
