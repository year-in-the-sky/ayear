#!/usr/bin/env python3
"""
sky_eclipse.py <ECLIPSE.csv> <AUSGABEORDNER> [--site NAME] [--sofi]

Himmelsansichten zu den Finsternissen mit dem Projektmodul himmel (matplotlib, NAIF SPICE DE442):
  (mit --sofi) SOFI_<datum>_zentral.png   Horizontansicht am Ort der groessten Finsternis zum Maximum (Planeten, helle Sterne)
  (mit --sofi) SOFI_<datum>_<site>.png    Horizontansicht am Standort zum lokalen Maximum (nur wenn dort sichtbar)
  MOFI_<datum>.png           Mondbahn durch Halb- und Kernschatten vor dem Sternhintergrund (Zeiten MEZ/MESZ)
Liest die CSV mit lese() aus plot_eclipse.py; plot_eclipse.py --himmel <AUSGABEORDNER> bettet die MOFI-PNGs ein.
Englisch (--lang en oder AYEAR_LANG=en): Dateien mit _EN vor der Endung (MOFI_<datum>_EN.png usw.).
Umgebung: HIMMEL_DATEN (Kataloge), MK, CSPICE_DLL, AYEAR wie in tools/himmel (README.md).
Die Mondbahn kommt aus der CSV (eclipse.c, J2000, geozentrisch); himmel rechnet UTC -> TT selbst.
"""
import argparse
import datetime as dt
import math
import pathlib
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import patheffects  # noqa: E402
from matplotlib.patches import Circle  # noqa: E402

HALO = [patheffects.withStroke(linewidth=3, foreground="white")]   # Schrift ueber Schatten- und Mondkreisen lesbar

sys.path.insert(0, str(pathlib.Path(__file__).parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent)); import sprache as S  # noqa: E402,E702
from plot_eclipse import lese, de  # noqa: E402
from himmel import ephem, karten, kataloge, kern  # noqa: E402
import orte  # noqa: E402

TZ = None          # Zeitzone der Beschriftungen (IANA), aus --tz oder der Ortsliste (main)


def ortszeit(t):
    """gesetzliche Zeit am Standort und Zonenkuerzel (sprache.ortszeit mit der Zone des Standorts)"""
    return S.ortszeit(t, TZ)

DPI = 150
MAG_MIN = 8.0           # Grenzgroesse der Sterne auf den Mondfinsternis-Karten
QUELLE = "himmel, NAIF SPICE DE442"


def stellen(nx, ny):
    """die acht Beschriftungsstellen, zuerst die in Richtung (nx, ny) (Bildkoordinaten, x rechts, y oben)"""
    return sorted(karten.Beschriftung.STELLEN,
                  key=lambda s: -(s[0] * nx + s[1] * ny) / math.hypot(s[0], s[1]))


def pt_je_einheit(ax):
    """Punkte (1/72 Zoll) je Dateneinheit der Achse"""
    p = ax.transData.transform([(0, 0), (1, 0)])
    return (p[1, 0] - p[0, 0]) * 72.0 / ax.figure.dpi


def sterne(k, vmax):
    """wie Karte.sterne, aber groessere Punkte: auf den wenige Grad breiten Mondfinsternis-Karten stehen nur
    ein paar Dutzend Sterne, die sonst als Staub verschwinden"""
    st = kataloge.sterne(vmax)
    ra, dec = k.katalog_ort(st)
    x, y, ok = k.radec(ra, dec)
    m = ok & k.im_bild(x, y) & (st["v"] <= vmax)
    o = np.argsort(st["v"][m])
    x, y, v = x[m][o], y[m][o], st["v"][m][o]
    r = karten.sterngroesse(v, vmax, rmax=5.5, rmin=2.0)
    k.ax.scatter(x, y, s=(2 * r + 1.2) ** 2, c="white", lw=0, zorder=3)
    k.ax.scatter(x, y, s=(2 * r) ** 2, c="#2a2a2a", lw=0, zorder=4)
    k.beschr.hindernis_punkte(x, y, r + 0.8)
    k.sternorte = (x, y, v, st["hip"][m][o])
    k._vmax = vmax


# ------------------------------------------------------------------ Horizontansicht (Sonnenfinsternis)

def horizont(png, t, lat, lon, az, breite, hoehe, titel, quelle):
    """Blick zum Horizont in Richtung az zum Zeitpunkt t (UTC); Sonne und Mond vergroessert mit ihrer
    gegenseitigen Lage (in wahrer Groesse waeren sie auf 110-130 Grad Bildbreite kaum zu sehen)"""
    ort = kern.Ort(lat, lon, 0.0, TZ or S.zeitzone(), "")
    z = kern.Zeit([t])
    xr = karten.r_stereo(breite / 2)
    y0, y1 = -karten.r_stereo(4.0), karten.r_stereo(hoehe)
    w = 12.0
    ah = w * 0.96 * (y1 - y0) / (2 * xr)
    fig = plt.figure(figsize=(w, ah + 0.8), dpi=DPI)
    ax = fig.add_axes([0.02, 0.35 / (ah + 0.8), 0.96, ah / (ah + 0.8)])
    k = karten.Karte(ax, az, 0.0, (-xr, xr, y0, y1), "hor", zeit=z, ort=ort, maxwinkel=100)
    karten._boden(k)
    karten._raster_hor(k)
    k.ekliptik()
    k.sternbildlinien()
    karten.koerper_eintragen(k, z, ort, auswahl=("MERKUR", "VENUS", "MARS", "JUPITER", "SATURN"))
    # Sonne und Mond: Sonnenscheibe 7 pt Radius, Mond im selben Massstab an seinem Ort relativ zur Sonne
    c = {}
    for n in ("SONNE", "MOND"):
        ra, dec, d = ephem.scheinbar(n, z, ort)
        x, y, ok = k.radec(ra, dec)
        c[n] = (float(x[0]), float(y[0]), math.degrees(math.asin(ephem.RADIUS_KM[n] / d[0])))
    xs, ys, rs = c["SONNE"]
    xm, ym, rm = c["MOND"]
    e = pt_je_einheit(ax)
    r_sonne = 2.0 * math.tan(math.radians(rs) / 2)             # wahrer Radius in Karteneinheiten (Mitte)
    f = 7.0 / e / r_sonne
    ax.add_patch(Circle((xs, ys), r_sonne * f, facecolor=karten.FARBE["sonne"], edgecolor="#8a5a00", lw=0.6,
                        zorder=7))
    ax.add_patch(Circle((xs + (xm - xs) * f, ys + (ym - ys) * f), r_sonne * f * rm / rs, facecolor="#2b2b38",
                        edgecolor="#555555", lw=0.4, zorder=7.5))
    k.beschr.hindernis_punkte([xs], [ys], 7.0 + 2.0 + math.hypot(xm - xs, ym - ys) * f * e)
    k.beschr.setze(xs, ys, S.T("Sonne und Mond", "Sun and Moon"), abstand=10, pflicht=True, fontsize=8,
                   color="#8a5a00", fontweight="bold")
    k.sterne(4.5)
    k.sternnamen(namen_bis=1.5, bayer_bis=0)
    k.sternbildnamen(gross=False)
    k.sternnamen(namen_bis=2.0, bayer_bis=3.0)
    ax.set_title(titel, fontsize=11, loc="left")
    fig.text(0.98, 0.012, quelle + S.T(f" · Sonne und Mond {f:.0f}-fach vergrößert",
                                       f" · Sun and Moon enlarged {f:.0f}×") + " · " + QUELLE,
             ha="right", va="bottom", fontsize=7, color="#555555")
    fig.savefig(png, dpi=DPI)
    plt.close(fig)


# ------------------------------------------------------------------ Mondbahn durch den Erdschatten

def mondbahn(f, png):
    """Ausschnitt um die Mondbahn (J2000, geozentrisch): Erdschatten zum Maximum, Bahn mit Zeitmarken,
    Mondscheiben bei den Kontakten mit dem beruehrten Schatten zum Kontaktzeitpunkt, Sterne bis MAG_MIN"""
    k_ = f["kontakte"]
    b = f["bahn"]
    tm = f["t"]

    def lage(t):
        """Bahnwerte linear interpoliert: x, y, f1, f2, sm, ra_s [h], de_s, ra_mond [h], de_mond"""
        r = min(b, key=lambda q: abs((q[0] - t).total_seconds()))
        i = b.index(r)
        q = b[i + 1] if i + 1 < len(b) and r[0] < t else b[max(i - 1, 0)]
        w = 0 if q[0] == r[0] else (t - r[0]).total_seconds() / (q[0] - r[0]).total_seconds()
        x, y, f1, f2, sm, ra_s, de_s = (r[j] + w * (q[j] - r[j]) for j in range(1, 8))
        dm = de_s + y
        return x, y, f1, f2, sm, ra_s, de_s, ra_s + x / math.cos(math.radians(dm)) / 15.0, dm

    x0, y0, f1, f2, sm, ra0, dec0, _, _ = lage(tm)
    ta = k_["P1"][0] if "P1" in k_ else tm - dt.timedelta(hours=2)
    te = k_["P4"][0] if "P4" in k_ else tm + dt.timedelta(hours=2)
    xa, ya = lage(ta)[:2]
    xe, ye = lage(te)[:2]
    # Ausschnitt: Mitte der Bahn zwischen P1 und P4 (Versatz gegen die Schattenmitte zum Maximum)
    xc, yc = (xa + xe) / 2, (ya + ye) / 2
    dc = dec0 + yc
    rac = ra0 + xc / math.cos(math.radians(dc)) / 15.0
    breite = abs(xe - xa) + 2 * sm + 2.8          # Rand fuer die Kontakt-Beschriftungen links und rechts
    hoehe = abs(ye - ya) + 2 * sm + 1.0
    aspekt = min(0.75, max(0.5, hoehe / breite))

    def rd(x, y):
        """Versatz (Ost, Nord) gegen die Schattenmitte zum Maximum -> RA [Grad], Dec"""
        return (ra0 + x / math.cos(math.radians(dec0 + y)) / 15.0) * 15.0, dec0 + y

    # Bild: Kartenbreite 10,8 Zoll, darueber der Titel, darunter Rasterbeschriftung und Quelle
    w, aw = 12.0, 10.8
    ah = aw * aspekt
    hf = ah + 1.15
    fig = plt.figure(figsize=(w, hf), dpi=DPI)
    ax = fig.add_axes([0.6 / w, 0.6 / hf, aw / w, ah / hf])
    xr = karten.r_stereo(breite / 2)
    k = karten.Karte(ax, rac * 15.0, dc, (-xr, xr, -xr * aspekt, xr * aspekt), "aeq", zeit=kern.Zeit([tm]),
                     j2000=True)
    karten._raster_aeq(k, schritt_ra=1.25, schritt_dec=1.0)
    e = pt_je_einheit(ax)
    sterne(k, MAG_MIN)

    def xy(ra_h, dec):
        x, y, _ = k.radec(np.atleast_1d(ra_h * 15.0), np.atleast_1d(dec))
        return float(x[0]), float(y[0])

    xs, ys = xy(ra0, dec0)                          # Schattenmitte zum Maximum
    # Bahn des Mondmittelpunkts in 5-min-Schritten, relativ zur jeweiligen Schattenmitte, aber am Himmel
    t0 = ta - dt.timedelta(minutes=30)
    t1 = te + dt.timedelta(minutes=30)
    t = t0.replace(minute=t0.minute - t0.minute % 5, second=0, microsecond=0)
    zeiten = []
    while t <= t1:
        zeiten.append(t)
        t += dt.timedelta(minutes=5)
    ort_b = [lage(t)[7:9] for t in zeiten]
    ra_b = np.array([p[0] for p in ort_b]) * 15.0
    de_b = np.array([p[1] for p in ort_b])
    k.linie_radec(ra_b, de_b, color="#1a1a1a", lw=1.4, zorder=6, hindernis=True)
    bx, by, _ = k.radec(ra_b, de_b)
    # Bahnrichtung (im Bild) und Normale weg vom Schatten
    ux, uy = bx[-1] - bx[0], by[-1] - by[0]
    lb = math.hypot(ux, uy) or 1.0
    ux, uy = ux / lb, uy / lb
    px, py = -uy, ux
    if px * (bx.mean() - xs) + py * (by.mean() - ys) < 0:
        px, py = -px, -py
    # Kontakte: Mondort und Beschriftung; die Kreise kommen erst nach allen Beschriftungen ins Bild, damit ihre
    # Raender die Texte kreuzen duerfen (Bahn, Zeitstriche, Sterne und andere Texte bleiben frei)
    namen = S.T({"P1": "Eintritt Halbschatten", "U1": "Eintritt Kernschatten", "U2": "Beginn Totalität",
                 "U3": "Ende Totalität", "U4": "Austritt Kernschatten", "P4": "Austritt Halbschatten"},
                {"P1": "Enters penumbra", "U1": "Enters umbra", "U2": "Totality begins",
                 "U3": "Totality ends", "U4": "Leaves umbra", "P4": "Leaves penumbra"})
    kontakte = [(c, k_[c][0], lage(k_[c][0])) for c in ("P1", "U1", "U2", "U3", "U4", "P4") if c in k_]
    r_mond = 2.0 * math.tan(math.radians(sm) / 2) * e          # Mondradius in Punkten
    d = 4.5 / e                                                 # halbe Strichlaenge der Zeitmarken
    marken = [i for i, t in enumerate(zeiten) if t.minute % 30 == 0 and k.im_bild(bx[i:i + 1], by[i:i + 1])[0]]
    for i in marken:
        ax.plot([bx[i] - d * px, bx[i] + d * px], [by[i] - d * py, by[i] + d * py], color="#1a1a1a", lw=1.4,
                zorder=6, solid_capstyle="butt")
        k.beschr.hindernis_linie([bx[i] - d * px, bx[i] + d * px], [by[i] - d * py, by[i] + d * py], 1.5)
    # Vorrang 1: P1 vor, P4 hinter der Scheibe in Bahnrichtung, Kern-Kontakte zuerst zur Schattenseite
    for c, t, l in sorted(kontakte, key=lambda o: o[0][0] != "P"):
        if c == "P1":
            st = stellen(-ux, -uy)
        elif c == "P4":
            st = stellen(ux, uy)
        else:
            st = stellen(-px, -py)
        x, y = xy(l[7], l[8])
        k.beschr.setze(x, y, f"{namen[c]} {ortszeit(t)[0]:%H:%M}", abstand=r_mond + 3.0, stellen=st, pflicht=True,
                       fontsize=8, fontweight="bold", color="#262626", zorder=8, path_effects=HALO)
    # Vorrang 2: Zeitmarken alle 30 min, Uhrzeit bevorzugt auf der schattenabgewandten Seite
    for i in marken:
        k.beschr.setze(bx[i], by[i], f"{ortszeit(zeiten[i])[0]:%H:%M}", abstand=6.0, stellen=stellen(px, py),
                       fontsize=8, fontweight="bold", color="#1a1a1a", zorder=8, path_effects=HALO)
    # Schattenbeschriftung eine halbe Zeile innen am Kreis, an der Stelle im Bild am weitesten von der Bahn
    for rad, farbe, name in ((f1, "#4d4d73", S.T("Halbschatten", "Penumbra")),
                             (f2, "#991a1a", S.T("Kernschatten", "Umbra"))):
        kand = []
        dr = 11.0 / (e * math.radians(1.0))             # 11 pt in Grad: Schrift ganz innerhalb des Kreises
        for gr in range(0, 360, 5):
            wi = math.radians(gr)
            ra_l, de_l = rd((rad - dr) * math.cos(wi), (rad - dr) * math.sin(wi))
            x, y, ok = k.radec(np.array([ra_l]), np.array([de_l]))
            if not (ok[0] and k.im_bild(x, y)[0]):
                continue
            x, y = float(x[0]), float(y[0])
            abst = float(np.min(np.hypot(bx - x, by - y)))
            kand.append((abst, x, y))
        for abst, x, y in sorted(kand, reverse=True):
            if abst * e < r_mond + 8 or k.beschr.setze(
                    x, y, name, stellen=karten.Beschriftung.MITTIG[:1], weich_ok=True, fontsize=8.5,
                    style="italic", color=farbe, zorder=8,
                    path_effects=HALO) is not None:
                break
    # Erdschatten zum Maximum (wandert in 4 h um ~0,2 Grad nach Osten); k.scheibe: Kreis in wahrer Groesse
    k.scheibe(ra0 * 15.0, dec0, f1, "none", edgecolor="#6f6f99", lw=1.4, zorder=5)
    k.scheibe(ra0 * 15.0, dec0, f2, "none", edgecolor="#b31a1a", lw=1.8, zorder=5)
    # Mond zum Maximum
    _, _, _, _, _, _, _, ram, dm = lage(tm)
    k.scheibe(ram * 15.0, dm, sm, "none", edgecolor="#d99a00", lw=2.2, zorder=7)
    # Mondscheiben bei den Kontakten und der beruehrte Schatten zum Kontaktzeitpunkt (duenn)
    for c, t, (x, y, f1c, f2c, smc, ra_s, de_s, ramc, dmc) in kontakte:
        k.scheibe(ramc * 15.0, dmc, smc, "none", edgecolor="#262626", lw=1.1, zorder=6)
        if c[0] == "P":
            k.scheibe(ra_s * 15.0, de_s, f1c, "none", edgecolor="#9a9ac0", lw=0.7, zorder=4.5)
        else:
            k.scheibe(ra_s * 15.0, de_s, f2c, "none", edgecolor="#d97a7a", lw=0.7, zorder=4.5)
    k.sternnamen(namen_bis=2.5, bayer_bis=4.0)
    zone = ortszeit(tm)[1]
    ax.set_title(S.T(f"Mondbahn durch den Erdschatten, {ortszeit(tm)[0]:%d.%m.%Y}, Zeiten {zone} (geozentrisch)",
                     f"Moon's path through Earth's shadow, {S.datum(ortszeit(tm)[0])}, times in {zone} "
                     f"(geocentric)"), fontsize=13, pad=10)
    fig.text(0.6 / w, 0.1 / hf, S.T(
        f"Erdschatten zum Maximum {ortszeit(tm)[0]:%H:%M} {zone} (Mond dort gelb umrandet), dünn: Schatten zum "
        f"Kontaktzeitpunkt · Sterne bis {de(MAG_MIN, 0)} mag (Hipparcos), Äquinoktium J2000 · {QUELLE}",
        f"Earth's shadow at maximum {ortszeit(tm)[0]:%H:%M} {zone} (Moon there outlined in yellow), thin: shadow "
        f"at contact times · stars to {de(MAG_MIN, 0)} mag (Hipparcos), equinox J2000 · {QUELLE}"),
        ha="left", va="bottom", fontsize=8, color="#333333")
    fig.savefig(png, dpi=DPI)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("out")
    ap.add_argument("--site", default=None, help="Standort-Kennung aus data/orte.json (Standard: deren Standard)")
    ap.add_argument("--name", default=None, help="Anzeigename (Standard: aus der Ortsliste)")
    ap.add_argument("--tz", default=None, help="IANA-Zeitzone der Beschriftungen (Standard: aus der Ortsliste)")
    ap.add_argument("--sofi", action="store_true", help="auch Horizontansichten zu Sonnenfinsternissen")
    ap.add_argument("--mofi", choices=["fehlend", "neu", "nein"], default="fehlend",
                    help="Mondbahnbilder (ortsunabhaengig, einmal je Jahr): nur fehlende (Standard), alle neu, keine")
    ap.add_argument("--lang", choices=["de", "en"], default=None, help="Sprache (Standard: AYEAR_LANG oder de)")
    a = ap.parse_args()
    S.setze(a.lang)
    global TZ
    o_liste = orte.ort(a.site)
    a.site = o_liste["id"]
    a.name = a.name or o_liste["name"]["en" if S.en() else "de"]
    TZ = a.tz or o_liste["tz"]
    plt.rcParams.update({"font.family": "DejaVu Sans"})
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    fehler = 0
    jobs = []
    for f in lese(a.csv):
        tag = f"{f['t']:%Y%m%d}"
        if f["art"] == "sofi" and a.sofi:              # Horizontansichten zu Sonnenfinsternissen nur auf Wunsch
            g = f["orte"].get("GROESSTE")
            if g and "MAX" in g["k"]:
                t, h, az = g["k"]["MAX"][:3]
                art = S.T("Totalität" if f["typ"] in ("total", "hybrid") else "Ringphase",
                          "totality" if f["typ"] in ("total", "hybrid") else "the annular phase")
                ns = "N" if g["lat"] >= 0 else "S"
                ow = S.richtung("O") if g["lon"] >= 0 else "W"
                png = pathlib.Path(S.endung(out / f"SOFI_{tag}_zentral.png"))      # _EN: englische Fassung
                jobs.append((png, horizont, (
                    png, t, g["lat"], g["lon"], az, 130, min(85, max(50, h + 25)),
                    S.T(f"Himmel zur {art}, {de(abs(g['lat']), 1)}° {ns}, {de(abs(g['lon']), 1)}° {ow}, "
                        f"{t:%d.%m.%Y %H:%M:%S} UTC",
                        f"Sky during {art}, {de(abs(g['lat']), 1)}° {ns}, {de(abs(g['lon']), 1)}° {ow}, "
                        f"{S.datum(t)} {t:%H:%M:%S} UTC"),
                    S.T("Taghimmel: Sterne nur zur Orientierung", "Daytime sky: stars for orientation only"))))
            o = f["orte"].get(a.site)
            if o and "MAX" in o["k"]:
                t, h, az = o["k"]["MAX"][:3]
                l, zz = ortszeit(t)
                png = pathlib.Path(S.endung(out / f"SOFI_{tag}_{a.site}.png"))
                jobs.append((png, horizont, (
                    png, t, o["lat"], o["lon"], az, 110, min(85, max(50, h + 25)),
                    S.T(f"{a.name}, {l:%d.%m.%Y %H:%M} {zz}: Maximum der Finsternis",
                        f"{a.name}, {S.datum(l)} {l:%H:%M} {zz}: maximum of the eclipse"),
                    S.T("Taghimmel: Sterne nur zur Orientierung", "Daytime sky: stars for orientation only"))))
        elif f["art"] == "mofi" and f["bahn"] and a.mofi != "nein":
            # geozentrisch, also fuer alle Standorte gleich (Zeiten in der Zone des Standards); vorhandene bleiben
            png = pathlib.Path(S.endung(out / f"MOFI_{tag}.png"))                  # liest plot_eclipse.py
            if a.mofi == "neu" or not png.exists() or png.stat().st_mtime < pathlib.Path(a.csv).stat().st_mtime:
                jobs.append((png, mondbahn, (f, png)))
            else:
                print(f"{png.stem}: vorhanden")
    for png, fn, args in jobs:
        try:
            fn(*args)
            ok = png.exists()
            print(f"{png.stem}: {'ok' if ok else S.T('FEHLER', 'ERROR')}")
        except Exception as ex:                       # eine misslungene Ansicht haelt die anderen nicht auf
            ok = False
            print(f"{png.stem}: {S.T('FEHLER', 'ERROR')} {type(ex).__name__}: {ex}")
            plt.close("all")
        fehler += not ok
    sys.exit(1 if fehler else 0)


if __name__ == "__main__":
    main()
