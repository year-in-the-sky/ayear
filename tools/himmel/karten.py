"""
himmel.karten - statische Himmelskarten mit matplotlib (fuer die PDFs), zweisprachig ueber tools/sprache.py

    aufsuchkarte(ax, spur, ...)        Ausschnitt um ein Objekt, Bahnspur mit Datumsmarken (RA/Dec, J2000 oder Datum)
    horizontansicht(ax, zeit, ort, az_mitte, ...)   Blick zum Horizont in eine Richtung (Az/Alt, Horizont gerade)
    ganzhimmel(ax, zeit, ort, ...)     ganzer sichtbarer Himmel, Zenit in der Mitte, Norden oben, Osten links

Alle drei geben ein Karte-Objekt zurueck; damit lassen sich weitere Dinge eintragen (karte.spur, karte.kreis,
karte.objekt, karte.text). Beschriftungen laufen ueber karte.beschr (Beschriftung): jede Marke wird an der ersten
freien von acht Stellen um ihren Punkt gesetzt, sonst weggelassen; Sterne, Linien und Spuren gelten als Hindernis.
Projektion: stereografisch (winkeltreu), Sterngroesse nach Helligkeit.
"""
import functools
import math
import pathlib
import sys

import numpy as np
from matplotlib.patches import Circle, Polygon

from . import kataloge, kern

try:
    import sprache as S
except ImportError:                                       # tools/ als Suchpfad
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
    import sprache as S

FARBE = {"stern": "#000000", "linie": "#7a9cc6", "grenze": "#b9b9b9", "raster": "#d6dde6", "ekliptik": "#d9a441",
         "spur": "#c0392b", "text": "#222222", "bild": "#5b7fae", "planet": "#1f5fa8", "boden": "#e9e4da",
         "horizont": "#6b5d45", "mond": "#7f7f7f", "sonne": "#e69b00"}
PLANETEN = ("MERKUR", "VENUS", "MARS", "JUPITER", "SATURN", "URANUS", "NEPTUN")
FARBE["dso"] = "#8a3fa8"                                  # Deep-Sky-Objekte (Symbole und Namen)
FARBE["milch"] = "#8ea3cc"                                # Milchstrasse (Flaeche, je Stufe dichter)
FARBE["radiant"] = "#16876a"                              # Radiant eines aktiven Meteorstroms


def _galaktisch(ra, dec):
    """RA/Dec J2000 (Grad) -> galaktische Laenge/Breite (Grad)"""
    a, d, g = np.radians(np.asarray(ra, float) - 192.85948), np.radians(dec), math.radians(27.12825)
    b = np.degrees(np.arcsin(np.sin(d) * math.sin(g) + np.cos(d) * math.cos(g) * np.cos(a)))
    l = 122.93192 - np.degrees(np.arctan2(np.cos(d) * np.sin(a), np.sin(d) * math.cos(g) - np.cos(d) * math.sin(g) * np.cos(a)))
    return l % 360.0, b


@functools.lru_cache(None)
def _milch_raster(schritt=0.1):
    """Milchstrasse als Raster in galaktischen Koordinaten (Zellen schritt x schritt Grad): uint8 [l, b] mit der Zahl
    der Stufen 0 ... 3, in denen die Zelle liegt. Je Stufe Gerade-Ungerade-Regel mit einem Strahl von der Zelle zum
    galaktischen Nordpol (der sicher draussen liegt): Kanten zaehlen, die die Spalte der Zelle oberhalb kreuzen."""
    stufen = kataloge.milchstrasse()
    if not stufen:
        return None
    n_l, n_b = round(360 / schritt), round(180 / schritt)
    bz = -90.0 + (np.arange(n_b) + 0.5) * schritt
    summe = np.zeros((n_l, n_b), np.uint8)
    for st in [stufen[i] for i in (0, 2, 4)]:
        M = np.zeros((n_l, n_b + 1), np.int32)
        for ring in st:
            a = np.asarray(ring, float)
            l, b = _galaktisch(a[:, 0], a[:, 1])
            for p in range(len(l)):
                q = (p + 1) % len(l)
                d = ((l[q] - l[p] + 540.0) % 360.0) - 180.0
                if d == 0:
                    continue
                lo, hi = (l[p], l[p] + d) if d > 0 else (l[p] + d, l[p])
                for i in range(math.ceil(lo / schritt - 0.5), math.floor(hi / schritt - 0.5) + 1):
                    lc = (i + 0.5) * schritt
                    if not (lo <= lc < hi):
                        continue
                    bc = b[p] + (b[q] - b[p]) * (lc - l[p]) / d
                    M[i % n_l, np.searchsorted(bz, bc)] += 1
        C = np.cumsum(M[:, ::-1], axis=1)[:, ::-1]
        summe += (C[:, 1:] % 2).astype(np.uint8)
    return summe


def _sp():
    return "en" if S.en() else "de"


def zeitangabe(zeit_utc, ort):
    """'Kiel · 1. März 2027, 21:00 MEZ' in der aktiven Sprache, Zone aus zoneinfo"""
    lt = kern.lokal(zeit_utc, ort.tz)
    z = lt.tzname()
    if not S.en():
        z = {"CET": "MEZ", "CEST": "MESZ"}.get(z, z)
    return f"{ort.name} · {S.datum_lang(lt.date())}, {lt:%H:%M} {z}"


# ------------------------------------------------------------------ Beschriftung ohne Ueberlappung

class Beschriftung:
    """sammelt belegte Flaechen (Anzeige-Pixel) und setzt Texte nur an freie Stellen"""
    STELLEN = [(1, 0, "left", "center"), (-1, 0, "right", "center"), (0, 1, "center", "bottom"),
               (0, -1, "center", "top"), (1, 1, "left", "bottom"), (-1, 1, "right", "bottom"),
               (1, -1, "left", "top"), (-1, -1, "right", "top")]

    def __init__(self, ax):
        self.ax = ax
        self.fig = ax.figure
        self.r = self.fig.canvas.get_renderer()
        self.boxen = np.zeros((0, 4))
        self.weich = np.zeros(0, bool)          # weiche Hindernisse (schwache Sterne): nur fuer Sternbildnamen frei
        self.rahmen = ax.get_window_extent(self.r)

    def _px(self, x, y):
        return self.ax.transData.transform(np.column_stack([np.atleast_1d(x), np.atleast_1d(y)]))

    def hindernis_punkte(self, x, y, r_pt, weich=False):
        """Punkte mit Radius r_pt (Punkte, Skalar oder Feld) als belegt eintragen; weich: Feld oder bool"""
        p = self._px(x, y)
        r = np.broadcast_to(np.asarray(r_pt, float) * self.fig.dpi / 72.0, (len(p),))
        b = np.column_stack([p[:, 0] - r, p[:, 1] - r, p[:, 0] + r, p[:, 1] + r])
        self.boxen = np.vstack([self.boxen, b])
        self.weich = np.concatenate([self.weich, np.broadcast_to(np.asarray(weich, bool), (len(p),))])

    def hindernis_linie(self, x, y, breite_pt=2.0):
        """Linienzug als Kette kleiner Kaesten eintragen (vorher dicht genug abgetastet)"""
        p = self._px(x, y)
        if len(p) < 2:
            return
        seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
        n = np.maximum(1, (seg / 4.0).astype(int))
        q = np.vstack([np.linspace(p[i], p[i + 1], n[i], endpoint=False) for i in range(len(seg))] + [p[-1:]])
        q = q[np.isfinite(q).all(1)]
        self.hindernis_punkte(*self.ax.transData.inverted().transform(q).T, breite_pt)

    kreis = None                                    # (cx, cy, r) in Pixeln bei runder Karte

    def frei(self, bb, weich_ok=False):
        b = self.boxen[~self.weich] if weich_ok else self.boxen
        if not (bb.x0 >= self.rahmen.x0 and bb.x1 <= self.rahmen.x1 and bb.y0 >= self.rahmen.y0
                and bb.y1 <= self.rahmen.y1):
            return False
        if self.kreis is not None:
            cx, cy, r = self.kreis
            if max(math.hypot(x - cx, y - cy) for x in (bb.x0, bb.x1) for y in (bb.y0, bb.y1)) > r:
                return False
        if not len(b):
            return True
        return not np.any((b[:, 0] < bb.x1) & (b[:, 2] > bb.x0) & (b[:, 1] < bb.y1) & (b[:, 3] > bb.y0))

    def belege(self, bb):
        self.boxen = np.vstack([self.boxen, [bb.x0, bb.y0, bb.x1, bb.y1]])
        self.weich = np.append(self.weich, False)

    def setze(self, x, y, text, abstand=3.0, stellen=None, pflicht=False, weich_ok=False, **kw):
        """Text an (x, y) (Datenkoordinaten) an der ersten freien Stelle; None, wenn keine frei ist
        (pflicht=True: dann an der ersten Stelle trotzdem)"""
        kw.setdefault("fontsize", 7)
        kw.setdefault("color", FARBE["text"])
        kw.setdefault("zorder", 6)
        erste = None
        for dx, dy, ha, va in (stellen or self.STELLEN):
            t = self.ax.annotate(text, (x, y), xytext=(dx * abstand, dy * abstand), textcoords="offset points",
                                 ha=ha, va=va, annotation_clip=False, **kw)
            bb = t.get_window_extent(self.r).expanded(1.04, 1.08)
            if self.frei(bb, weich_ok):
                self.belege(bb)
                if erste is not None:
                    erste.remove()
                return t
            if pflicht and erste is None:
                erste = t
                continue
            t.remove()
        if erste is not None:
            self.belege(erste.get_window_extent(self.r))
        return erste

    MITTIG = [(0, 0, "center", "center"), (0, 1, "center", "center"), (0, -1, "center", "center"),
              (1, 0, "center", "center"), (-1, 0, "center", "center"), (1, 1, "center", "center"),
              (-1, -1, "center", "center"), (0, 2, "center", "center"), (0, -2, "center", "center")]

    def setze_mittig(self, x, y, text, **kw):
        """Text mittig auf (x, y), bei Belegung leicht verschoben (bis ~2 Zeilen); schwache Sterne duerfen
        darunter liegen"""
        return self.setze(x, y, text, abstand=9, stellen=self.MITTIG, weich_ok=True, **kw)


# ------------------------------------------------------------------ Karte und Projektion

def r_stereo(winkel):
    """Abstand vom Kartenmittelpunkt (Projektionseinheiten) fuer einen Winkel in Grad"""
    return 2.0 * math.tan(math.radians(winkel) / 2.0)


def sterngroesse(v, vmax, rmax=3.2, rmin=0.35):
    """Punktradius (pt) nach Helligkeit"""
    v = np.asarray(v, float)
    f = np.clip((vmax + 0.6 - v) / (vmax + 2.1), 0.0, 1.0)
    return rmin + (rmax - rmin) * f ** 1.6


class Karte:
    """Stereografische Karte. rahmen 'aeq' (lon = RA, Osten links) oder 'hor' (lon = Azimut).
    Fuer 'hor' werden RA/Dec des Datums mit zeit und ort in Az/Alt (mit Refraktion) umgerechnet."""

    def __init__(self, ax, lon0, lat0, grenzen_xy, rahmen="aeq", zeit=None, ort=None, spiegeln=None,
                 j2000=True, maxwinkel=150.0, kreis=None):
        self.ax, self.lon0, self.lat0, self.rahmen = ax, lon0, lat0, rahmen
        self.zeit, self.ort, self.j2000, self.maxwinkel = zeit, ort, j2000, maxwinkel
        self.spiegeln = (rahmen == "aeq") if spiegeln is None else spiegeln
        x0, x1, y0, y1 = grenzen_xy
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        self.kreis = kreis                                   # Radius des runden Kartenrands (Ganzhimmel)
        self.clip = None
        if kreis:
            for s in ax.spines.values():
                s.set_visible(False)
            c = Circle((0, 0), kreis, transform=ax.transData, fill=False, lw=1.0, color="#444444", zorder=9)
            ax.add_patch(c)
            self.clip = Circle((0, 0), kreis, transform=ax.transData)
        else:
            for s in ax.spines.values():
                s.set_linewidth(0.8)
        ax.figure.canvas.draw()                              # Renderer und Transformationen festlegen
        self.beschr = Beschriftung(ax)
        if kreis:
            c = ax.transData.transform([(0, 0), (kreis, 0)])
            self.beschr.kreis = (c[0, 0], c[0, 1], c[1, 0] - c[0, 0])

    # --- Projektion
    def p(self, lon, lat):
        """(lon, lat) im Rahmen -> x, y, sichtbar"""
        l = np.radians(np.asarray(lon, float) - self.lon0)
        b, b0 = np.radians(np.asarray(lat, float)), math.radians(self.lat0)
        cosc = math.sin(b0) * np.sin(b) + math.cos(b0) * np.cos(b) * np.cos(l)
        k = 2.0 / np.maximum(1.0 + cosc, 1e-9)
        x = k * np.cos(b) * np.sin(l)
        y = k * (math.cos(b0) * np.sin(b) - math.sin(b0) * np.cos(b) * np.cos(l))
        if self.spiegeln:
            x = -x
        ok = cosc > math.cos(math.radians(self.maxwinkel))
        if self.kreis:
            ok &= np.hypot(x, y) <= self.kreis * 1.0001
        return x, y, ok

    def im_bild(self, x, y):
        x0, x1 = self.ax.get_xlim()
        y0, y1 = self.ax.get_ylim()
        m = (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1)
        if self.kreis:
            m &= np.hypot(x, y) <= self.kreis
        return m

    def radec(self, ra, dec):
        """RA/Dec (Katalog J2000 bzw. Datum, wie die Karte) -> x, y, sichtbar"""
        if self.rahmen == "aeq":
            return self.p(ra, dec)
        az, alt = kern.azalt(ra, dec, self.zeit, self.ort)
        return self.p(az, alt)

    def _clip(self, art):
        if self.clip is not None:
            art.set_clip_path(self.clip)
        return art

    # --- Bausteine
    def linie(self, lon, lat, hindernis=True, im_rahmen=True, **kw):
        """Linienzug in Rahmenkoordinaten; Spruenge (unsichtbar, Seitenwechsel) trennen ihn"""
        x, y, ok = self.p(lon, lat)
        x, y = np.where(ok, x, np.nan), np.where(ok, y, np.nan)
        lim = 4 * max(abs(v) for v in self.ax.get_xlim() + self.ax.get_ylim())
        sprung = np.r_[False, np.hypot(np.diff(x), np.diff(y)) > lim / 4]
        x[sprung], y[sprung] = np.nan, np.nan
        kw.setdefault("lw", 0.6)
        (l,) = self.ax.plot(x, y, solid_capstyle="round", **kw)
        self._clip(l)
        if hindernis:
            m = np.isfinite(x) & self.im_bild(np.nan_to_num(x, nan=1e9), np.nan_to_num(y, nan=1e9))
            if m.sum() > 1:
                xx, yy = np.where(m, x, np.nan), np.where(m, y, np.nan)
                self.beschr.hindernis_linie(xx, yy, kw["lw"] + 0.8)
        return l

    def linie_radec(self, ra, dec, **kw):
        if self.rahmen == "aeq":
            return self.linie(ra, dec, **kw)
        az, alt = kern.azalt(ra, dec, self.zeit, self.ort)
        return self.linie(az, alt, **kw)

    def gross_kreis(self, ra1, dec1, ra2, dec2, n=12):
        """Punkte auf dem Grosskreis zwischen zwei Orten (fuer Sternbildlinien)"""
        a, b = kern.vektor(ra1, dec1), kern.vektor(ra2, dec2)
        t = np.linspace(0, 1, n)[:, None]
        return kern.kugel(a * (1 - t) + b * t)

    def sterne(self, vmax, weich_ab=None):
        """Sterne bis vmax (Hipparcos; ueber 9 mag und im Rahmen 'aeq' auch Tycho-2 im Ausschnitt)"""
        if self.rahmen == "aeq" and vmax > 9.0:
            ra_m, dec_m = self.mitte_radec()
            st = kataloge.sterne_feld(ra_m, dec_m, self.radius_grad(), vmax)
        else:
            st = kataloge.sterne(vmax)
        ra, dec = self.katalog_ort(st)
        x, y, ok = self.radec(ra, dec)
        m = ok & self.im_bild(x, y) & (st["v"] <= vmax)
        if self.rahmen == "hor":
            m &= kern.azalt(ra, dec, self.zeit, self.ort)[1] > -0.5
        o = np.argsort(st["v"][m])
        x, y, v = x[m][o], y[m][o], st["v"][m][o]
        r = sterngroesse(v, vmax)
        weich_ab = vmax - 2.0 if weich_ab is None else weich_ab
        # weisser Hof trennt dicht stehende Sterne
        self._clip(self.ax.scatter(x, y, s=(2 * r + 1.0) ** 2, c="white", lw=0, zorder=3))
        self._clip(self.ax.scatter(x, y, s=(2 * r) ** 2, c=FARBE["stern"], lw=0, zorder=4))
        self.beschr.hindernis_punkte(x, y, r + 0.6, weich=v > weich_ab)
        self.sternorte = (x, y, v, st["hip"][m][o])
        self._vmax = vmax
        return len(x)

    def sternnamen(self, namen_bis=2.5, bayer_bis=4.0):
        """Eigennamen bis namen_bis, Bayer-Buchstaben bis bayer_bis an freie Stellen (hellste zuerst)"""
        x, y, v, hip = self.sternorte
        vmax = self._vmax
        if not hasattr(self, "_benannt"):
            self._benannt = set()
        for xi, yi, vi, h in zip(x, y, v, hip):
            if h <= 0 or vi > max(namen_bis, bayer_bis) or h in self._benannt:
                continue
            n = kataloge.sternnamen().get(str(int(h)))
            if not n:
                continue
            eigen = vi <= namen_bis and bool(n[0])
            t = kataloge.eigenname(n[0], _sp()) if eigen else (n[1].split()[0] if n[1] else "")
            if t and self.beschr.setze(xi, yi, t, abstand=sterngroesse(vi, vmax) + 1.5,
                                       fontsize=7 if n[0] and vi <= namen_bis else 6.5,
                                       style="italic" if eigen else "normal",
                                       weich_ok=vi <= namen_bis) is not None:
                self._benannt.add(h)

    def deepsky(self, vmax=10.0, nur_messier=False, namen=True, min_pt=2.4, farbe=None):
        """Deep-Sky-Objekte aus OpenNGC (kataloge.dso) mit den ueblichen Atlas-Symbolen: Galaxie Ellipse (Lage
        nach Positionswinkel), offener Sternhaufen gestrichelter Kreis, Kugelsternhaufen Kreis mit Kreuz, Nebel
        Quadrat, Haufen mit Nebel Quadrat mit Kreis, planetarischer Nebel Kreis mit vier Strahlen, Sterngruppe
        punktierter Kreis. Groesse nach Objektgroesse im Kartenmassstab, mindestens min_pt (Radius, pt).
        vmax gilt fuer NGC/IC (Messier immer); nur_messier: nur M 1 bis M 110. namen=False: Beschriftung spaeter
        mit deepsky_namen() (aufsuchkarte: Symbole vor den Sternen, Namen nach den Sternnamen).
        Gibt die Zahl der eingezeichneten Objekte zurueck."""
        from matplotlib.collections import LineCollection, PolyCollection
        farbe = farbe or FARBE["dso"]
        d = kataloge.dso(vmax=vmax, nur_messier=nur_messier)
        ra, dec = self._nach_karte(d["ra"], d["dec"])
        x, y, ok = self.radec(ra, dec)
        m = ok & self.im_bild(x, y)
        if self.rahmen == "hor":
            m &= kern.azalt(ra, dec, self.zeit, self.ort)[1] > 0.0
        self._dso = []
        if not m.any():
            return 0
        d = {k: v[m] for k, v in d.items()}
        ra, dec, x, y = ra[m], dec[m], x[m], y[m]
        # Richtungen Nord und Ost und Massstab (Karteneinheiten je Grad) am Ort jedes Objekts
        h = 0.05
        vz = np.where(dec > 89.0, -1.0, 1.0)
        xn, yn, _ = self.radec(ra, dec + vz * h)
        xe, ye, _ = self.radec(ra + h / np.maximum(np.cos(np.radians(dec)), 0.02), dec)
        nx, ny = (xn - x) * vz, (yn - y) * vz
        ex, ey = xe - x, ye - y
        je_grad = np.hypot(nx, ny) / h
        nx, ny = nx / np.maximum(np.hypot(nx, ny), 1e-12), ny / np.maximum(np.hypot(nx, ny), 1e-12)
        ex, ey = ex / np.maximum(np.hypot(ex, ey), 1e-12), ey / np.maximum(np.hypot(ex, ey), 1e-12)
        x0, x1 = self.ax.get_xlim()
        pt_je_einheit = self.ax.get_window_extent(self.beschr.r).width / (x1 - x0) * 72.0 / self.ax.figure.dpi
        e = 1.0 / pt_je_einheit                                    # Karteneinheiten je pt
        halb_pt = np.nan_to_num(d["maj"], nan=0.0) / 120.0 * je_grad * pt_je_einheit
        verh = np.clip(np.nan_to_num(d["min"] / d["maj"], nan=1.0), 0.25, 1.0)
        pa = np.radians(np.nan_to_num(d["pa"], nan=0.0))
        w = np.linspace(0, 2 * np.pi, 37)
        poly = {"-": [], "--": [], ":": []}
        striche = []
        for i in range(len(x)):
            t = d["typ"][i]
            a = max(halb_pt[i], min_pt)
            n, o = np.array([nx[i], ny[i]]), np.array([ex[i], ey[i]])
            c = np.array([x[i], y[i]])
            if t == "G":
                u = math.cos(pa[i]) * n + math.sin(pa[i]) * o           # grosse Achse (PA von Nord ueber Ost)
                v = -math.sin(pa[i]) * n + math.cos(pa[i]) * o
                b = max(a * verh[i], 1.0)
                poly["-"].append(c + e * (a * np.cos(w)[:, None] * u + b * np.sin(w)[:, None] * v))
                r = a
            elif t in ("NB", "CN"):
                q = a * 0.9
                ecken = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
                poly["-"].append(np.array([c + e * q * (s * o + z * n) for s, z in ecken]))
                if t == "CN":
                    poly["-"].append(c + e * 0.6 * q * np.column_stack([np.cos(w), np.sin(w)]))
                r = q * 1.2
            else:
                kreis = c + e * a * np.column_stack([np.cos(w), np.sin(w)])
                poly["--" if t == "OC" else ":" if t == "AS" else "-"].append(kreis)
                if t == "GC":
                    striche += [[c - e * a * n, c + e * a * n], [c - e * a * o, c + e * a * o]]
                elif t == "PN":
                    for s in (n, -n, o, -o):
                        striche.append([c + e * a * s, c + e * (a + 1.6) * s])
                    a += 1.6
                r = a
            self._dso.append((float(x[i]), float(y[i]), float(r), kataloge.dso_bezeichnung(d["m"][i], d["id"][i]),
                              int(d["m"][i]), float(np.nan_to_num(d["mag"][i], nan=99.0))))
        stil = {"-": "solid", "--": (0, (2.2, 1.4)), ":": (0, (0.8, 1.2))}
        for k, p in poly.items():
            if p:
                self._clip(self.ax.add_collection(PolyCollection(p, closed=True, facecolors="none", edgecolors=farbe,
                                                                 linewidths=0.6, linestyles=stil[k], zorder=2.5)))
        if striche:
            self._clip(self.ax.add_collection(LineCollection(striche, colors=farbe, linewidths=0.5, zorder=2.5)))
        # Messier zuerst, dann nach Helligkeit: bestimmt die Reihenfolge der Beschriftung
        self._dso.sort(key=lambda s: (0 if s[4] else 1, s[4] if s[4] else s[5]))
        if namen:
            self.deepsky_namen(farbe=farbe)
        return len(self._dso)

    def deepsky_namen(self, farbe=None, fontsize=6.0):
        """Namen der mit deepsky() gezeichneten Objekte ('M 42', 'NGC 891') an freie Stellen, nach allen anderen
        Beschriftungen aufrufen (niedrige Prioritaet). Symbole bis 12 pt Radius werden vorher Hindernis; die
        Namen duerfen wie Sternbildnamen schwache Sterne verdecken. Gibt die Zahl der gesetzten Namen zurueck."""
        liste = getattr(self, "_dso", None) or []
        farbe = farbe or FARBE["dso"]
        klein = [s for s in liste if s[2] <= 12.0]
        if klein:
            self.beschr.hindernis_punkte([s[0] for s in klein], [s[1] for s in klein],
                                         [s[2] + 0.5 for s in klein])
        n = 0
        for x, y, r, text, mnr, _ in liste:
            if self.beschr.setze(x, y, text, abstand=min(r, 12.0) + 1.2, fontsize=fontsize, color=farbe,
                                 zorder=5, weich_ok=True) is not None:
                n += 1
        return n

    def katalog_ort(self, st):
        """Katalogsterne zur Kartenzeit: J2000 mit Eigenbewegung oder scheinbar zum Datum"""
        if self.zeit is None:
            return st["ra"], st["dec"]
        if self.rahmen == "aeq" and self.j2000:
            jahre = float(np.ravel(self.zeit.T)[0]) * 100.0
            d = st["dec"] + jahre * st["pmdec"] / 3.6e6
            return st["ra"] + jahre * st["pmra"] / 3.6e6 / np.maximum(np.cos(np.radians(st["dec"])), 1e-9), d
        return kern.sterne_datum(st["ra"], st["dec"], st["pmra"], st["pmdec"], self.zeit)

    def _hip_orte(self):
        h = kataloge.sterne(20.0)
        ra, dec = self.katalog_ort(h)
        return dict(zip(h["hip"].tolist(), zip(ra, dec)))

    def sternbildlinien(self):
        ort = self._hip_orte()
        for k, ketten in kataloge.linien().items():
            for kette in ketten:
                p = [ort.get(h) for h in kette]
                for a, b in zip(p, p[1:]):
                    if a is None or b is None:
                        continue
                    ra, dec = self.gross_kreis(a[0], a[1], b[0], b[1])
                    self.linie_radec(ra, dec, color=FARBE["linie"], lw=0.7, zorder=2, hindernis=False)

    def _nach_karte(self, ra, dec):
        """Orte J2000 (Grenzen, Beschriftungsorte) in das Kartensystem (Datum, falls noetig)"""
        if self.zeit is None or (self.rahmen == "aeq" and self.j2000):
            return np.asarray(ra, float), np.asarray(dec, float)
        return kern.kugel(kern.vektor(ra, dec) @ kern.matrix_datum(float(np.ravel(self.zeit.T)[0])).T)

    def sternbildgrenzen(self):
        for k, zuege in kataloge.grenzen().items():
            for zug in zuege:
                a = np.array(zug)
                ra, dec = self._nach_karte(a[:, 0], a[:, 1])
                self.linie_radec(ra, dec, color=FARBE["grenze"], lw=0.5, ls=(0, (3, 2)), zorder=1,
                                 hindernis=False)

    def sternbildnamen(self, gross=True):
        sp, ort = _sp(), None
        for k, b in kataloge.sternbilder().items():
            gesetzt = False
            for o in b["orte"]:
                ra, dec = self._nach_karte([o[0]], [o[1]])
                x, y, ok = self.radec(ra, dec)
                if ok[0] and self.im_bild(x, y)[0]:
                    t = (b["en"] if sp == "en" else b["de"])
                    gesetzt = self.beschr.setze_mittig(x[0], y[0], t.upper() if gross else t, fontsize=7,
                                                       color=FARBE["bild"], alpha=0.9, zorder=5) is not None
                    if gesetzt:
                        break
            if not gesetzt and self.rahmen == "aeq":     # kleiner Ausschnitt: Name an den sichtbaren Linien
                if ort is None:
                    ort = self._hip_orte()
                p = [ort[h] for kette in kataloge.linien().get(k, []) for h in kette if h in ort]
                if p:
                    a = np.array(p)
                    x, y, ok = self.radec(a[:, 0], a[:, 1])
                    m = ok & self.im_bild(x, y)
                    if m.sum() >= 2:
                        t = (b["en"] if sp == "en" else b["de"])
                        self.beschr.setze_mittig(x[m].mean(), y[m].mean(), t.upper(), fontsize=7,
                                                 color=FARBE["bild"], alpha=0.9, zorder=5)

    def ekliptik(self):
        lam = np.linspace(0, 360, 721)
        e = kern.eps_mittel(0.0)
        v = np.column_stack([np.cos(np.radians(lam)), np.sin(np.radians(lam)) * math.cos(e),
                             np.sin(np.radians(lam)) * math.sin(e)])
        ra, dec = kern.kugel(v)
        ra, dec = self._nach_karte(ra, dec)
        self.linie_radec(ra, dec, color=FARBE["ekliptik"], lw=0.6, ls=(0, (6, 3)), zorder=1, hindernis=False)

    def mitte_radec(self):
        if self.rahmen == "aeq":
            return self.lon0, self.lat0
        return tuple(float(v[0]) for v in kern.radec([self.lon0], [self.lat0], self.zeit, self.ort))

    def radius_grad(self):
        x0, x1 = self.ax.get_xlim()
        y0, y1 = self.ax.get_ylim()
        r = max(math.hypot(x0, y0), math.hypot(x1, y1), math.hypot(x0, y1), math.hypot(x1, y0))
        return math.degrees(2 * math.atan(r / 2.0)) + 0.5

    def objekt(self, ra, dec, text, farbe=None, groesse=4.0, marker="o", **kw):
        """Einzelobjekt (Planet, Mond, Komet) mit Beschriftung"""
        x, y, ok = self.radec(np.atleast_1d(ra), np.atleast_1d(dec))
        if not (ok[0] and self.im_bild(x, y)[0]):
            return None
        self._clip(self.ax.scatter(x, y, s=(2 * groesse) ** 2, c=farbe or FARBE["planet"], marker=marker,
                                   edgecolors="white", linewidths=0.6, zorder=7))
        self.beschr.hindernis_punkte(x, y, groesse + 0.8)
        return self.beschr.setze(x[0], y[0], text, abstand=groesse + 2, pflicht=True, fontsize=7.5,
                                 color=farbe or FARBE["planet"], fontweight="bold", **kw)

    def scheibe(self, ra, dec, radius_grad, farbe, **kw):
        """ausgedehnte Scheibe (Sonne, Mond, Schatten) in wahrer Groesse, Rand als Kreis um den Mittelpunkt"""
        a = np.linspace(0, 2 * np.pi, 73)
        c = kern.vektor(ra, dec)
        u = np.cross(c, [0, 0, 1.0])
        u = u / np.linalg.norm(u) if np.linalg.norm(u) > 1e-9 else np.array([1.0, 0, 0])
        w = np.cross(c, u)
        r = math.radians(radius_grad)
        p = c[None] * math.cos(r) + math.sin(r) * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w)
        ra2, dec2 = kern.kugel(p)
        x, y, ok = self.radec(ra2, dec2)
        if not ok.any():
            return None
        poly = Polygon(np.column_stack([x, y]), closed=True, facecolor=farbe, zorder=kw.pop("zorder", 6), **kw)
        self.ax.add_patch(self._clip(poly))
        self.beschr.hindernis_punkte(x[ok], y[ok], 1.0)
        return poly

    def spur(self, ra, dec, marken=None, farbe=None, pfeil=True, lw=1.4):
        """Bahnspur. marken: Liste (index, text) fuer Datumsmarken; Text an freier Stelle, sonst weggelassen"""
        farbe = farbe or FARBE["spur"]
        self.linie_radec(np.asarray(ra), np.asarray(dec), color=farbe, lw=lw, zorder=6, hindernis=True)
        x, y, ok = self.radec(np.asarray(ra), np.asarray(dec))
        if pfeil and len(x) > 2 and ok[-1] and ok[-2]:
            self.ax.annotate("", (x[-1], y[-1]), (x[-2], y[-2]),
                             arrowprops=dict(arrowstyle="-|>", color=farbe, lw=lw, mutation_scale=9), zorder=6)
        gesetzt = []
        for i, t in (marken or []):
            if not (ok[i] and self.im_bild(x[i:i + 1], y[i:i + 1])[0]):
                continue
            self.ax.scatter([x[i]], [y[i]], s=16, c="white", edgecolors=farbe, linewidths=1.0, zorder=7)
            self.beschr.hindernis_punkte([x[i]], [y[i]], 3.0)
            if self.beschr.setze(x[i], y[i], t, abstand=4.5, fontsize=6.8, color=farbe) is not None:
                gesetzt.append(i)
        return gesetzt

    def text(self, x, y, s, **kw):
        return self.ax.text(x, y, s, transform=self.ax.transAxes, **kw)

    # --- Milchstrasse und Meteor-Radianten
    def _umkehr(self, x, y):
        """Kartenpunkt (x, y) -> (lon, lat) im Rahmen (Umkehrung der stereografischen Projektion)"""
        x = -x if self.spiegeln else x
        rho = np.hypot(x, y)
        c = 2.0 * np.arctan(rho / 2.0)
        b0 = math.radians(self.lat0)
        with np.errstate(invalid="ignore", divide="ignore"):
            s = np.where(rho > 0, y * np.sin(c) / np.where(rho > 0, rho, 1), 0.0)
            lat = np.degrees(np.arcsin(np.clip(np.cos(c) * math.sin(b0) + s * math.cos(b0), -1, 1)))
        lon = self.lon0 + np.degrees(np.arctan2(x * np.sin(c), rho * math.cos(b0) * np.cos(c) - y * math.sin(b0) * np.sin(c)))
        return lon % 360.0, lat

    def milchstrasse(self, aufloesung=700):
        """Milchstrasse als weiches Rasterbild unter allem anderen (drei Stufen, d3-celestial/Vieira)"""
        R = _milch_raster()
        if R is None:
            return None
        x0, x1 = self.ax.get_xlim()
        y0, y1 = self.ax.get_ylim()
        nx = aufloesung
        ny = max(2, int(round(nx * (y1 - y0) / (x1 - x0))))
        X, Y = np.meshgrid(np.linspace(x0, x1, nx), np.linspace(y0, y1, ny))
        lon, lat = self._umkehr(X.ravel(), Y.ravel())
        if self.rahmen == "hor":
            ra, dec = kern.radec(lon, lat, self.zeit, self.ort)
        else:
            ra, dec = lon, lat
        if self.zeit is not None and not (self.rahmen == "aeq" and self.j2000):   # Datum -> J2000
            ra, dec = kern.kugel(kern.vektor(ra, dec) @ kern.matrix_datum(float(np.ravel(self.zeit.T)[0])))
        l, b = _galaktisch(ra, dec)
        n_l, n_b = R.shape
        st = R[(l / 360.0 * n_l).astype(int) % n_l, np.clip(((b + 90.0) / 180.0 * n_b).astype(int), 0, n_b - 1)]
        bild = np.zeros((ny, nx, 4))
        bild[..., :3] = [int(FARBE["milch"][i:i + 2], 16) / 255 for i in (1, 3, 5)]
        bild[..., 3] = np.array([0.0, 0.13, 0.24, 0.36])[st].reshape(ny, nx)
        im = self.ax.imshow(bild, extent=(x0, x1, y0, y1), origin="lower", interpolation="bilinear", zorder=-1,
                            aspect="auto")
        self.ax.set_xlim(x0, x1)
        self.ax.set_ylim(y0, y1)
        self._clip(im)
        return bool(st.any())

    def radianten(self, datum):
        """Radianten der am Datum (datetime UTC) aktiven grossen Meteorstroeme (IMO, mit Drift) eintragen"""
        sp = _sp()
        for m in kataloge.meteore(datum.year) + [a for a in kataloge.ausbrueche() if a["jahr"] == datum.year]:
            r = kataloge.radiant(m, datum)
            if r is None:
                continue
            ra, dec = self._nach_karte([r[0]], [r[1]])
            name = m["en" if sp == "en" else "de"]
            x, y, ok = self.radec(ra, dec)
            if not (ok[0] and self.im_bild(x, y)[0]):
                continue
            self._clip(self.ax.scatter(x, y, s=81, c=FARBE["radiant"], marker=(8, 2, 0), linewidths=1.1, zorder=7))
            self.beschr.hindernis_punkte(x, y, 5.0)
            self.beschr.setze(x[0], y[0], S.T(f"Radiant {name}", f"{name} radiant"), abstand=6.0, pflicht=True,
                              fontsize=7.5, color=FARBE["radiant"], fontweight="bold")

    def helligkeitsskala(self, werte=None, ort=(0.015, 0.015)):
        """kleine Legende der Sterngroessen unten links"""
        vmax = self._vmax
        werte = werte or [w for w in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11) if w <= vmax][:: (2 if vmax > 8 else 1)]
        x0, y0 = ort
        t = self.ax.transAxes
        for i, w in enumerate(werte):
            xx = x0 + 0.012 + i * 0.045
            self.ax.scatter([xx], [y0 + 0.035], s=(2 * sterngroesse(w, vmax)) ** 2, c=FARBE["stern"], transform=t,
                            zorder=10, clip_on=False)
            self.ax.text(xx, y0 + 0.005, S.zahl(w, 0), transform=t, ha="center", va="bottom", fontsize=6,
                         color="#555555", zorder=10)
        self.ax.text(x0 + 0.012 + len(werte) * 0.045, y0 + 0.02, "mag", transform=t, fontsize=6, color="#555555",
                     va="center")


# ------------------------------------------------------------------ Raster

def _raster_aeq(k, schritt_ra, schritt_dec):
    """RA/Dec-Netz, Beschriftung am unteren und linken Rand"""
    ax = k.ax
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    ra_m, dec_m = k.mitte_radec()
    r = k.radius_grad()
    d_lo, d_hi = max(-90, dec_m - r), min(90, dec_m + r)
    decs = np.arange(math.floor(d_lo / schritt_dec) * schritt_dec, d_hi + 1e-9, schritt_dec)
    if d_hi > 89 or d_lo < -89 or r > 60:
        ras = np.arange(0, 360, schritt_ra)
    else:
        weite = 1.2 * r / math.cos(math.radians(min(max(abs(d_lo), abs(d_hi)), 85)))
        ras = np.arange(math.floor((ra_m - weite) / schritt_ra) * schritt_ra, ra_m + weite + 1e-9, schritt_ra)
    lab = dict(fontsize=6.5, color="#7b8794")
    for d in decs:
        if abs(d) >= 90:
            continue
        ra = np.linspace(0, 360, 721)
        x, y, ok = k.p(ra, np.full_like(ra, d))
        k.linie(ra, np.full_like(ra, d), color=FARBE["raster"], lw=0.5, zorder=0, hindernis=False)
        m = ok & (y > y0) & (y < y1)
        i = np.where(m[:-1] & m[1:] & (np.sign(x[:-1] - x0) != np.sign(x[1:] - x0)))[0]
        if len(i):
            j = i[np.argmin(np.abs(y[i]))]
            yy = y[j] + (y[j + 1] - y[j]) * (x0 - x[j]) / (x[j + 1] - x[j])
            ax.text(x0 - 0.01 * (x1 - x0), yy, f"{S.zahl(d, 0) if d % 1 == 0 else S.zahl(d, 1)}°".replace("-", "−"),
                    ha="right", va="center", **lab)
    gesehen = set()
    for a in ras % 360.0:
        if round(a, 4) in gesehen:
            continue
        gesehen.add(round(a, 4))
        dec = np.linspace(-89.5, 89.5, 359)
        x, y, ok = k.p(np.full_like(dec, a), dec)
        k.linie(np.full_like(dec, a), dec, color=FARBE["raster"], lw=0.5, zorder=0, hindernis=False)
        m = ok & (x > x0) & (x < x1)
        i = np.where(m[:-1] & m[1:] & (np.sign(y[:-1] - y0) != np.sign(y[1:] - y0)))[0]
        if len(i):
            j = i[0]
            xx = x[j] + (x[j + 1] - x[j]) * (y0 - y[j]) / (y[j + 1] - y[j])
            h = a / 15.0
            hh, mm = int(h), int(round((h - int(h)) * 60))
            if mm == 60:
                hh, mm = hh + 1, 0
            ax.text(xx, y0 - 0.012 * (y1 - y0), f"{hh % 24}h" + (f"{mm:02d}m" if mm else ""), ha="center",
                    va="top", **lab)


def _raster_hor(k, schritt_alt=10, schritt_az=10, beschriften=True):
    """Hoehenkreise und Azimutlinien; Himmelsrichtungen am Horizont"""
    for h in range(schritt_alt, 90, schritt_alt):
        az = np.linspace(0, 360, 721)
        k.linie(az, np.full_like(az, h), color=FARBE["raster"], lw=0.5, zorder=0, hindernis=False)
    for a in range(0, 360, schritt_az):
        alt = np.linspace(0, 90 if a % 90 == 0 else 80, 91)
        k.linie(np.full_like(alt, a), alt, color=FARBE["raster"], lw=0.5, zorder=0, hindernis=False)
    if not beschriften:
        return
    for a, n in zip(range(0, 360, 45), ("N", "NO", "O", "SO", "S", "SW", "W", "NW")):
        x, y, ok = k.p([a], [0.0])
        if ok[0] and k.im_bild(x, y)[0]:
            k.ax.annotate(S.richtung(n), (x[0], y[0]), xytext=(0, -3), textcoords="offset points", ha="center",
                          va="top", fontsize=8, fontweight="bold", color=FARBE["horizont"], zorder=8,
                          annotation_clip=False)


def _boden(k):
    """Flaeche unter dem Horizont"""
    az = np.linspace(0, 360, 1441)
    x, y, ok = k.p(az, np.zeros_like(az))
    x0, x1 = k.ax.get_xlim()
    y0, y1 = k.ax.get_ylim()
    if k.kreis:
        return
    m = ok & (x >= x0 - 1) & (x <= x1 + 1)
    xs, ys = x[m], y[m]
    o = np.argsort(xs)
    xs, ys = xs[o], ys[o]
    poly = np.vstack([[x0, y0], [x0, np.interp(x0, xs, ys)], np.column_stack([xs, ys]), [x1, np.interp(x1, xs, ys)],
                      [x1, y0]])
    k.ax.add_patch(Polygon(poly, closed=True, facecolor=FARBE["boden"], edgecolor=FARBE["horizont"], lw=1.0,
                           zorder=8))


# ------------------------------------------------------------------ Planeten, Sonne, Mond

def koerper_eintragen(k, zeit, ort, auswahl=PLANETEN + ("MOND", "SONNE"), topo=True):
    """Sonne, Mond, Planeten zur Kartenzeit eintragen (aus SPICE); gibt {name: (ra, dec)} zurueck"""
    from . import ephem
    aus = {}
    for n in auswahl:
        if k.rahmen == "aeq" and k.j2000:
            ra, dec, d = ephem.astrometrisch(n, zeit)
        else:
            ra, dec, d = ephem.scheinbar(n, zeit, ort if topo else None)
        aus[n] = (ra[0], dec[0])
        name = S.koerper(n)
        if n in ("SONNE", "MOND"):
            r = math.degrees(math.asin(ephem.RADIUS_KM[n] / d[0]))
            farbe = FARBE["sonne"] if n == "SONNE" else FARBE["mond"]
            p = k.scheibe(ra[0], dec[0], r, farbe, edgecolor="#555555", lw=0.4)
            if p is not None:
                k.objekt(ra, dec, name, farbe=farbe, groesse=5.0 if n == "MOND" else 6.0, marker="o")
        else:
            m = float(ephem.helligkeit(n, zeit)[0])
            k.objekt(ra, dec, name, groesse=max(2.0, min(4.5, 3.5 - 0.5 * m)))
    return aus


# ------------------------------------------------------------------ die drei Kartenformen

def aufsuchkarte(ax, ra, dec, zeiten, titel=None, marken=None, vmax=None, breite=None, j2000=True,
                 quelle=None, spur_farbe=None, deepsky=True):
    """Aufsuchkarte um eine Bahnspur.
    ra, dec: Orte (Grad) der Spur zu den Zeitpunkten zeiten (datetime UTC); j2000: Orte und Karte im Aequinoktium
    J2000 (astrometrisch, wie Sternkataloge), sonst des Datums. marken: Liste (index, text), Standard: Datum.
    vmax, breite (Grad): Grenzgroesse und Kartenbreite, Standard aus der Spur.
    deepsky: Deep-Sky-Objekte (OpenNGC; Messier und NGC/IC bis vmax + 0,5, hoechstens 10 mag) als eigene Ebene
    unter den Sternen, Namen nach den Sternnamen."""
    ra, dec = np.asarray(ra, float), np.asarray(dec, float)
    v = kern.vektor(ra, dec).mean(0)
    ra0, dec0 = kern.kugel(v)
    ra0, dec0 = float(ra0), float(dec0)
    ausdehnung = float(kern.winkelabstand(ra0, dec0, ra, dec).max())
    breite = breite or max(8.0, min(100.0, 2.4 * ausdehnung + 4.0))
    vmax = vmax or (6.5 if breite > 60 else 7.5 if breite > 35 else 8.5 if breite > 20 else 9.5 if breite > 10
                    else 11.0)
    bb = ax.get_window_extent()
    aspekt = bb.height / bb.width if bb.width else 1.0
    xr = r_stereo(breite / 2)
    tm = zeiten[len(zeiten) // 2]
    k = Karte(ax, ra0, dec0, (-xr, xr, -xr * aspekt, xr * aspekt), "aeq", zeit=kern.Zeit([tm]), j2000=j2000)
    milch = k.milchstrasse()
    schritt = next(s for s in (1, 2, 5, 10, 15, 30) if breite / s <= 10)
    _raster_aeq(k, schritt_ra=schritt * 1.0 if breite < 30 else 15.0 * max(1, round(schritt / 15)), schritt_dec=schritt)
    k.ekliptik()
    k.sternbildgrenzen()
    k.sternbildlinien()
    # Spur und Datumsmarken vor den Sternnamen: sie haben Vorrang
    if marken is None:
        n = len(ra)
        schr = max(1, n // 12)
        marken = [(i, S.datum(zeiten[i], False)) for i in range(0, n, schr)]
    k.spur(ra, dec, marken, farbe=spur_farbe)
    dso_vmax = min(10.0, vmax + 0.5)
    if deepsky:
        k.deepsky(vmax=dso_vmax, namen=False)
    k.sterne(vmax)
    k.sternnamen(namen_bis=1.5, bayer_bis=0)
    k.sternbildnamen()
    k.sternnamen(namen_bis=2.5 if breite > 20 else 4.5, bayer_bis=4.5 if breite > 20 else 6.0)
    if deepsky:
        # Platz der Helligkeitsskala (unten links, wird danach gezeichnet) fuer die Deep-Sky-Namen sperren
        from matplotlib.transforms import Bbox
        k.beschr.belege(Bbox(ax.transAxes.transform([(0.0, 0.0), (0.42, 0.085)])))
        k.deepsky_namen()
    k.helligkeitsskala()
    if titel:
        ax.set_title(titel, fontsize=10, loc="left")
    hinweis = S.T(f"Äquinoktium {'J2000' if j2000 else 'des Datums'} · Sterne bis {S.zahl(vmax, 1)} mag",
                  f"Equinox {'J2000' if j2000 else 'of date'} · stars to {S.zahl(vmax, 1)} mag")
    if milch:
        hinweis += S.T(" · Milchstraße: d3-celestial (BSD)", " · Milky Way: d3-celestial (BSD)")
    if deepsky:   # eigene Zeile: in einer Zeile lief der Hinweis bei schmalen Karten rechts hinaus
        hinweis += S.T(f"\nDeep-Sky: Messier, NGC/IC bis {S.zahl(dso_vmax, 1)} mag (OpenNGC, CC BY-SA 4.0)",
                       f"\ndeep-sky: Messier, NGC/IC to {S.zahl(dso_vmax, 1)} mag (OpenNGC, CC BY-SA 4.0)")
    # Hinweis und Quelle untereinander, unter den Stundenmarken der Rektaszension (fester Abstand in Punkten;
    # direkt unter dem Rahmen ueberlagerten sie sich)
    ax.annotate(hinweis + (f"\n{quelle}" if quelle else ""), xy=(0.0, 0.0), xycoords="axes fraction",
                xytext=(0, -11), textcoords="offset points", ha="left", va="top", fontsize=6,
                color="#777777", linespacing=1.4, annotation_clip=False)
    return k


def horizontansicht(ax, zeit_utc, ort, az_mitte=180.0, breite=100.0, hoehe=60.0, unten=4.0, vmax=5.0,
                    koerper=True, titel=None, quelle=None, deepsky=False, radianten=True):
    """Blick zum Horizont: Azimut az_mitte, Sichtfeld breite x hoehe (Grad), Horizont als gerade Linie;
    deepsky: Messier-Objekte eintragen; radianten: Radianten aktiver Meteorstroeme"""
    z = kern.Zeit([zeit_utc])
    xr = r_stereo(breite / 2)
    k = Karte(ax, az_mitte, 0.0, (-xr, xr, -r_stereo(unten), r_stereo(hoehe)), "hor", zeit=z, ort=ort,
              maxwinkel=100)
    k.milchstrasse()
    _boden(k)
    _raster_hor(k)
    k.sternbildlinien()
    if koerper:
        koerper_eintragen(k, z, ort)
    if radianten:
        k.radianten(zeit_utc)
    if deepsky:
        k.deepsky(nur_messier=True, namen=False)
    k.sterne(vmax)
    k.sternnamen(namen_bis=1.5, bayer_bis=0)
    k.sternbildnamen(gross=False)
    k.sternnamen(namen_bis=1.8, bayer_bis=3.0)
    if deepsky:
        k.deepsky_namen()
    if titel is None:
        titel = zeitangabe(zeit_utc, ort)
    ax.set_title(titel, fontsize=10, loc="left")
    if quelle:
        k.text(1.0, -0.03, quelle, ha="right", va="top", fontsize=6, color="#777777")
    return k


def ganzhimmel(ax, zeit_utc, ort, vmax=4.8, koerper=True, titel=None, quelle=None, grenzen=False, deepsky=False,
               radianten=True):
    """ganzer Himmel ueber dem Ort: Zenit in der Mitte, Horizont als Rand, Norden oben, Osten links;
    deepsky: Messier-Objekte eintragen; radianten: Radianten aktiver Meteorstroeme"""
    z = kern.Zeit([zeit_utc])
    R = r_stereo(90.0) * 1.0
    k = Karte(ax, 180.0, 90.0, (-R * 1.08, R * 1.08, -R * 1.08, R * 1.08), "hor", zeit=z, ort=ort,
              maxwinkel=91, kreis=R)
    k.milchstrasse()
    _raster_hor(k, 30, 30, beschriften=False)
    for a, n in zip(range(0, 360, 45), ("N", "NO", "O", "SO", "S", "SW", "W", "NW")):
        x, y, _ = k.p([a], [-3.5])
        ax.text(x[0], y[0], S.richtung(n), ha="center", va="center", fontsize=8 if len(n) == 1 else 6.5,
                fontweight="bold", color=FARBE["horizont"])
    if grenzen:
        k.sternbildgrenzen()
    k.ekliptik()
    k.sternbildlinien()
    if koerper:
        koerper_eintragen(k, z, ort)
    if radianten:
        k.radianten(zeit_utc)
    if deepsky:
        k.deepsky(nur_messier=True, namen=False, min_pt=2.0)
    k.sterne(vmax)
    k.sternnamen(namen_bis=1.5, bayer_bis=0)
    k.sternbildnamen(gross=False)
    if deepsky:
        k.deepsky_namen(fontsize=5.5)
    if titel is None:
        titel = zeitangabe(zeit_utc, ort)
    ax.set_title(titel, fontsize=10)
    if quelle:
        k.text(1.0, 0.0, quelle, ha="right", va="bottom", fontsize=6, color="#777777")
    return k
