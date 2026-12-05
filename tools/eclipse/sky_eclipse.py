#!/usr/bin/env python3
"""
sky_eclipse.py <ECLIPSE.csv> <STARCHARTER_DIR> <AUSGABEORDNER> [--site NAME]

Himmelsansichten zu den Finsternissen mit star-charter (Fork mit SPICE-Ephemeriden):
  (mit --sofi) SOFI_<datum>_zentral.png   Horizontansicht am Ort der groessten Finsternis zum Maximum (Planeten, helle Sterne)
  SOFI_<datum>_<site>.png    Horizontansicht am Standort zum lokalen Maximum (nur wenn dort sichtbar)
  MOFI_<datum>.png           Mondbahn durch Halb- und Kernschatten vor dem Sternhintergrund (Zeiten MEZ/MESZ)
Die .sch-Dateien bleiben neben den PNGs liegen. Liest die CSV mit lese() aus plot_eclipse.py.
Englisch (--lang en oder AYEAR_LANG=en): Dateien mit _EN vor der Endung (MOFI_<datum>_EN.png/.sch usw.).

star-charter nimmt julian_date fuer die Sternzeit als UT, gibt dieselbe Zahl aber als TT an SPICE weiter
(keine Delta-T-Korrektur). Bei Bewegungen des Mondes zaehlt das (Delta T ~ 69 s ~ 0,6'): hier wird fuer
Momentaufnahmen und Bahnpunkte JD(UT) + Delta T uebergeben; die Sternzeit verschiebt sich dadurch nur
um 0,3 Grad, unsichtbar auf diesen Karten.
"""
import argparse
import concurrent.futures
import datetime as dt
import math
import os
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent)); import sprache as S  # noqa: E402,E702
from plot_eclipse import lese, ortszeit, de  # noqa: E402

DELTA_T = 69.2          # s, 2027 (Schaetzung IERS/USNO); aendert sich bis ~2035 um < 2 s, fuer Kartenzwecke egal
J2000 = dt.datetime(2000, 1, 1, 12, tzinfo=dt.timezone.utc)


def jd(t, tt=True):
    return 2451545.0 + ((t - J2000).total_seconds() + (DELTA_T if tt else 0)) / 86400.0


PLANETEN = [("sun", "Sonne"), ("moon", "Mond"), ("P1", "Merkur"), ("P2", "Venus"), ("P4", "Mars"),
            ("P5", "Jupiter"), ("P6", "Saturn")]


def kopf(scheme, aus):
    # INCLUDE wird relativ zur .sch-Datei aufgeloest (liegt neben dem PNG)
    rel = pathlib.Path(os.path.relpath(scheme, aus.parent)).as_posix()
    return [
        "DEFAULTS",
        f"INCLUDE {rel}",
        "CHART",
    ]


def horizont(sc_inc, titel, lat, lon, t, alt, az, breite, mond_dunkel, aus, fuss):
    z = kopf(sc_inc / "colour_scheme_dark_bg.sch", aus) + [
        f"title={titel}",
        "projection=stereographic",
        "coords=alt_az",
        f"horizon_latitude={lat:.4f}",
        f"horizon_longitude={lon:.4f}",
        f"julian_date={jd(t):.7f}",
        f"alt_central={alt:.2f}",
        f"az_central={az:.2f}",
        f"angular_width={breite}",
        "width=20",
        "aspect=1",
        "show_horizon=1", "show_zenith=1", "cardinals=1",
        "horizon_cardinal_points_marker_count=8",
        "grid_coords=alt_az", "show_grid_lines=1",
        "shade_twilight=1",
        "mag_min=4.5",
        "plot_galaxy_map=0", "plot_dso=0", "plot_equator=0", "plot_galactic_plane=0",
        "plot_ecliptic=1",
        "constellation_sticks=1", "constellation_names=1",
        "star_names=1", "star_label_mag_min=2",
        "magnitude_key=0", "great_circle_key=0", "dso_symbol_key=0",
        "show_solar_system=1",
        "solar_system_topocentric_correction=1",
        "solar_system_sun_actual_size=1",
        "must_show_all_ephemeris_labels=1",
    ]
    if mond_dunkel:
        z += ["solar_system_show_moon_phase=0", "solar_system_moon_colour=0.05,0.05,0.08"]
    for i, n in PLANETEN:
        z += [f"solar_system_ids={i}", f"solar_system_labels={S.koerper(n)}"]
    z += [f"copyright={fuss}", f"output_filename={aus.as_posix()}"]
    return z


MAG_MIN = 8.0           # Grenzgroesse der Sterne auf den Mondfinsternis-Karten
_HIP = {}


def hip_sterne(sc, grenze):
    """Sterne bis zur Groesse grenze aus dem Hipparcos-Katalog von star-charter: (ra [h], dec [Grad], V);
    nur um Beschriftungen von den Sternpunkten fernzuhalten. Fehlt der Katalog: leere Liste."""
    import gzip
    if grenze in _HIP:
        return _HIP[grenze]
    aus = []
    for p in (sc / "data" / "stars" / "tycho1" / "hip_main.dat.gz",
              sc / "data" / "constellations" / "downloads" / "hip_main.dat.gz"):
        if p.exists():
            with gzip.open(p, "rt", encoding="ascii", errors="replace") as fh:
                for z in fh:
                    f = z.split("|")
                    try:
                        v, ra, de_ = float(f[5]), float(f[8]), float(f[9])
                    except (ValueError, IndexError):
                        continue
                    if v <= grenze:
                        aus.append((ra / 15.0, de_, v))
            break
    _HIP[grenze] = aus
    return aus


def kreis(ra, dec, r, rgb, w=1.5, n=48):  # star-charter: hoechstens 124 arrow-Zeilen je Karte
    """Kreis vom Radius r [Grad] um (ra [h], dec [Grad]) als Folge von arrow-Segmenten."""
    pts = []
    for k in range(n + 1):
        a = 2 * math.pi * k / n
        d = dec + r * math.cos(a)
        pts.append((ra + r * math.sin(a) / math.cos(math.radians(dec)) / 15.0, d))
    return [f"arrow=ra_dec,{a[0]:.5f},{a[1]:.4f},ra_dec,{b[0]:.5f},{b[1]:.4f},0,0,{rgb},{w}"
            for a, b in zip(pts, pts[1:])]


def mondbahn(sc_inc, f, aus):
    """Ausschnitt um die Mondbahn: Bahn, Zeitmarken (abseits des Schattens), Mondscheiben bei den Kontakten
    mit dem beruehrten Schatten zum Kontaktzeitpunkt, Schatten zum Maximum. Alles selbst gezeichnet (arrow/text),
    damit sich die Beschriftungen nicht ueberdecken."""
    k = f["kontakte"]
    b = f["bahn"]
    tm = f["t"]

    def lage(t):
        """Bahnwerte linear interpoliert: x, y, f1, f2, sm, ra_s, de_s, ra_mond, de_mond"""
        r = min(b, key=lambda q: abs((q[0] - t).total_seconds()))
        i = b.index(r)
        q = b[i + 1] if i + 1 < len(b) and r[0] < t else b[max(i - 1, 0)]
        w = 0 if q[0] == r[0] else (t - r[0]).total_seconds() / (q[0] - r[0]).total_seconds()
        x, y, f1, f2, sm, ra_s, de_s = (r[j] + w * (q[j] - r[j]) for j in range(1, 8))
        dm = de_s + y
        return x, y, f1, f2, sm, ra_s, de_s, ra_s + x / math.cos(math.radians(dm)) / 15.0, dm

    x0, y0, f1, f2, sm, ra0, dec0, _, _ = lage(tm)
    ta = k["P1"][0] if "P1" in k else tm - dt.timedelta(hours=2)
    te = k["P4"][0] if "P4" in k else tm + dt.timedelta(hours=2)
    xa, ya = lage(ta)[:2]
    xe, ye = lage(te)[:2]
    # Ausschnitt: Mitte der Bahn zwischen P1 und P4 (Versatz gegen die Schattenmitte zum Maximum)
    xc, yc = (xa + xe) / 2, (ya + ye) / 2
    dc = dec0 + yc
    rac = ra0 + xc / math.cos(math.radians(dc)) / 15.0
    breite = abs(xe - xa) + 2 * sm + 2.8          # Rand fuer die Kontakt-Beschriftungen links und rechts
    hoehe = abs(ye - ya) + 2 * sm + 1.0
    aspekt = min(0.75, max(0.5, hoehe / breite))
    # Richtung der Bahn (Ost, Nord) und Seite abseits des Schattens
    lb = math.hypot(xe - xa, ye - ya) or 1.0
    ux, uy = (xe - xa) / lb, (ye - ya) / lb
    px, py = -uy, ux
    if px * xc + py * yc < 0:                  # Normale zeigt vom Schatten weg
        px, py = -px, -py

    def rd(x, y):
        """Versatz (Ost, Nord) gegen die Schattenmitte zur Zeit t -> RA [h], Dec"""
        return ra0 + x / math.cos(math.radians(dec0 + y)) / 15.0, dec0 + y

    zone = ortszeit(tm)[1]
    z = kopf(sc_inc / "colour_scheme_light_bg.sch", aus) + [
        S.T(f"title=Mondbahn durch den Erdschatten, {ortszeit(tm)[0]:%d.%m.%Y}, Zeiten {zone} (geozentrisch)",
            f"title=Moon's path through Earth's shadow, {S.datum(ortszeit(tm)[0])}, times in {zone} (geocentric)"),
        "projection=gnomonic",
        "coords=ra_dec",
        f"ra_central={rac:.5f}",
        f"dec_central={dc:.4f}",
        f"angular_width={breite:.2f}",
        "width=20",
        f"aspect={aspekt:.2f}",
        f"mag_min={MAG_MIN}",
        "star_names=1", "star_label_mag_min=3",
        "plot_galaxy_map=0", "plot_dso=0", "plot_equator=0", "plot_galactic_plane=0",
        "plot_ecliptic=0",
        "constellation_sticks=0", "constellation_names=0", "constellation_boundaries=0",
        "magnitude_key=0", "great_circle_key=0", "dso_symbol_key=0",
        "show_solar_system=0",
        f"julian_date={jd(tm):.7f}",
    ]
    # Erdschatten zur Zeit des Maximums (wandert in 4 h um ~0,2 Grad nach Osten)
    # (star-charter-Fork: bis 1020 arrow-Zeilen je Karte, N_OVERLAYS_MAX)
    z += kreis(ra0, dec0, f1, "0.45,0.45,0.6", 1.4, n=96)
    z += kreis(ra0, dec0, f2, "0.7,0.1,0.1", 1.8, n=96)
    # Bahn des Mondmittelpunkts in 5-min-Schritten, relativ zur jeweiligen Schattenmitte, aber am Himmel
    t0 = ta - dt.timedelta(minutes=30)
    t1 = te + dt.timedelta(minutes=30)
    pts = []
    t = t0
    while t <= t1:
        pts.append(lage(t)[7:9])
        t += dt.timedelta(minutes=5)
    z += [f"arrow=ra_dec,{a[0]:.5f},{a[1]:.4f},ra_dec,{c[0]:.5f},{c[1]:.4f},0,0,0.1,0.1,0.1,1.6"
          for a, c in zip(pts, pts[1:])]
    # Zeitmarken alle 30 min: Strich quer zur Bahn, Uhrzeit auf der schattenabgewandten Seite
    t = t0.replace(minute=0 if t0.minute < 30 else 30, second=0, microsecond=0)
    while t <= t1:
        if t >= t0:
            x, y, *_r, ram, dm = lage(t)
            ra_s, de_s = _r[3], _r[4]
            cd = math.cos(math.radians(dm)) * 15.0
            z.append(f"arrow=ra_dec,{ram - 0.06 * px / cd:.5f},{dm - 0.06 * py:.4f},"
                     f"ra_dec,{ram + 0.06 * px / cd:.5f},{dm + 0.06 * py:.4f},0,0,0.1,0.1,0.1,1.6")
            sg = 1 if py > 0 else -1                # senkrecht ueber/unter dem Strich, schattenabgewandt
            z.append(f"text=ra_dec,{ram:.5f},{dm + sg * 0.09:.4f},0,{-sg},"
                     f"1.3,1,0,0.1,0.1,0.1,{ortszeit(t)[0]:%H:%M}")
        t += dt.timedelta(minutes=30)
    # Mond zum Maximum (Summe bei Totalitaet mit 6 Kontakten ~910 arrow-Zeilen, Grenze 1020)
    x, y, *_r, ram, dm = lage(tm)
    z += kreis(ram, dm, sm, "0.85,0.6,0.0", 2.2, n=48)
    # Mondscheiben bei den Kontakten und der beruehrte Schatten zum Kontaktzeitpunkt (duenn)
    namen = S.T({"P1": "Eintritt Halbschatten", "U1": "Eintritt Kernschatten", "U2": "Beginn Totalität",
                 "U3": "Ende Totalität", "U4": "Austritt Kernschatten", "P4": "Austritt Halbschatten"},
                {"P1": "Enters penumbra", "U1": "Enters umbra", "U2": "Totality begins",
                 "U3": "Totality ends", "U4": "Leaves umbra", "P4": "Leaves penumbra"})
    # Textmasse in Grad (gemessen: fette Schrift 1,2 auf 20 cm Kartenbreite), Lage am Himmel als (Ost, Nord) in Grad
    zb, zh = 0.0062 * breite, 0.016 * breite
    cdc = math.cos(math.radians(dc)) * 15.0

    def kasten(tx, ty, xal, yal, txt):
        """Ausdehnung eines Textes (Ost, Nord) in Grad; xal 1: Text erstreckt sich nach Ost (links im Bild)"""
        X, Y, w = (tx - rac) * cdc, ty - dc, len(txt) * zb
        xa = (X, X + w) if xal == 1 else (X - w, X) if xal == -1 else (X - w / 2, X + w / 2)
        ya = (Y, Y + zh) if yal == -1 else (Y - zh, Y) if yal == 1 else (Y - zh / 2, Y + zh / 2)
        return xa[0] - 0.02, xa[1] + 0.02, ya[0] - 0.01, ya[1] + 0.01

    def frei(b, belegt):
        return all(b[1] < q[0] or b[0] > q[1] or b[3] < q[2] or b[2] > q[3] for q in belegt)

    # Hindernisse: Sterne bis zur Grenzgroesse der Karte (Hipparcos; Punktgroesse geschaetzt) und gesetzte Texte
    sterne = []
    for ra, de_, v in hip_sterne(sc_inc.parent.parent, MAG_MIN):
        X, Y = ((ra - rac + 12) % 24 - 12) * cdc, de_ - dc
        if abs(X) < breite and abs(Y) < breite:
            r = (0.004 + 0.002 * max(0.0, MAG_MIN - v)) * breite
            sterne.append((X - r, X + r, Y - r, Y + r))
    belegt, offen = [], []
    for c in [c for c in ("P1", "U1", "U2", "U3", "U4", "P4") if c in k]:
        t = k[c][0]
        x, y, f1c, f2c, smc, ra_s, de_s, ram, dm = lage(t)
        z += kreis(ram, dm, smc, "0.15,0.15,0.15", 1.2, n=36)
        if c[0] == "P":
            z += kreis(ra_s, de_s, f1c, "0.6,0.6,0.75", 0.8, n=60)
        else:
            z += kreis(ra_s, de_s, f2c, "0.85,0.45,0.45", 0.8, n=60)
        cd = math.cos(math.radians(dm)) * 15.0
        txt = f"{namen[c]} {ortszeit(t)[0]:%H:%M}"
        offen.append((c, ram, dm, smc, cd, txt))
    # P1/P4: vor bzw. hinter der Bahn neben der Scheibe, bei Ueberschneidung mit einem Stern quer zur Bahn
    # verschoben. Kern-Kontakte: zuerst zur Schattenseite, sonst gegenueber (jenseits der Zeitmarken), sonst
    # eine Zeile weiter aussen, bis sich der Text mit keinem anderen und keinem Stern ueberschneidet.
    offen.sort(key=lambda o: o[0][0] != "P")
    for c, ram, dm, smc, cd, txt in offen:
        kand = []
        if c[0] == "P":
            s = -1 if c == "P1" else 1
            ab = smc + 0.08
            xal = 1 if s * ux > 0 else -1          # Ost liegt links: Versatz nach Ost -> Text rechtsbuendig
            for q in (0, 1, -1, 2, -2, 3, -3):
                tx = ram + s * ab * ux / cd + q * 0.6 * zh * px / cd
                ty = dm + s * ab * uy + q * 0.6 * zh * py
                kand.append((tx, ty, xal, 0))
        else:
            for stufe in range(5):
                for seite in (-1, 1):                # -1: zur Schattenseite, +1: abgewandt
                    ab = smc + 0.08 + stufe * 1.15 * zh
                    kand.append((ram + seite * ab * px / cd, dm + seite * ab * py, 0,
                                 (1 if py > 0 else -1) * (-seite)))
        wahl = next((w for w in kand if frei(kasten(*w, txt), belegt + sterne)), None) \
            or next((w for w in kand if frei(kasten(*w, txt), belegt)), kand[0])
        tx, ty, xal, yal = wahl
        belegt.append(kasten(tx, ty, xal, yal, txt))
        z.append(f"text=ra_dec,{tx:.5f},{ty:.4f},{xal},{yal},1.2,1,0,0.15,0.15,0.15,{txt}")
    # Schattenbeschriftung auf dem Kreis, in Richtung der Bildmitte um 30 Grad gedreht, nur wenn im Bild
    # Stelle auf dem Kreis (knapp innen), die im Bild liegt und am weitesten von der Mondbahn entfernt ist
    for rad, farbe, name in ((f1, "0.3,0.3,0.45", S.T("Halbschatten", "Penumbra")),
                             (f2, "0.6,0.1,0.1", S.T("Kernschatten", "Umbra"))):
        beste = None
        for gr in range(0, 360, 5):
            w = math.radians(gr)
            lx, ly = (rad - 0.07) * math.cos(w), (rad - 0.07) * math.sin(w)
            if abs(lx - xc) > breite / 2 - 0.35 or abs(ly - yc) > breite * aspekt / 2 - 0.15:
                continue
            abst = abs((lx - xc) * px + (ly - yc) * py)    # Abstand von der Bahngeraden
            if beste is None or abst > beste[0]:
                beste = (abst, lx, ly)
        if beste and beste[0] > sm + 0.15:
            r_, d_ = rd(beste[1], beste[2])
            z.append(f"text=ra_dec,{r_:.5f},{d_:.4f},0,0,1.2,0,1,{farbe},{name}")
    z += [S.T(f"copyright=Erdschatten zum Maximum {ortszeit(tm)[0]:%H:%M} {zone} (Mond dort gelb umrandet), "
              f"dünn: Schatten zum Kontaktzeitpunkt · star-charter, NAIF SPICE DE442",
              f"copyright=Earth's shadow at maximum {ortszeit(tm)[0]:%H:%M} {zone} (Moon there outlined in yellow), "
              f"thin: shadow at contact times · star-charter, NAIF SPICE DE442"),
          f"output_filename={aus.as_posix()}"]
    return z


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("starcharter")
    ap.add_argument("out")
    ap.add_argument("--site", default="KIELSTW")
    ap.add_argument("--name", default="STW Kiel")
    ap.add_argument("--sofi", action="store_true", help="auch Horizontansichten zu Sonnenfinsternissen")
    ap.add_argument("--lang", choices=["de", "en"], default=None, help="Sprache (Standard: AYEAR_LANG oder de)")
    a = ap.parse_args()
    S.setze(a.lang)
    sc = pathlib.Path(a.starcharter).resolve()
    inc = sc / "examples" / "include_files"
    out = pathlib.Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    jobs = []
    for f in lese(a.csv):
        if f["art"] == "sofi" and a.sofi:              # Horizontansichten zu Sonnenfinsternissen nur auf Wunsch
            tag = f"{f['t']:%Y%m%d}"
            dunkel = f["typ"] in ("total", "ringfoermig", "hybrid")
            g = f["orte"].get("GROESSTE")
            if g and "MAX" in g["k"]:
                t, h, az = g["k"]["MAX"][:3]
                art = S.T("Totalität" if f["typ"] in ("total", "hybrid") else "Ringphase",
                          "totality" if f["typ"] in ("total", "hybrid") else "the annular phase")
                ns = "N" if g["lat"] >= 0 else "S"
                ow = S.richtung("O") if g["lon"] >= 0 else "W"
                png = pathlib.Path(S.endung(out / f"SOFI_{tag}_zentral.png"))      # _EN: englische Fassung
                jobs.append((png.stem, horizont(
                    inc, S.T(f"Himmel zur {art}, {de(abs(g['lat']), 1)}° {ns}, {de(abs(g['lon']), 1)}° {ow}, "
                             f"{t:%d.%m.%Y %H:%M:%S} UTC",
                             f"Sky during {art}, {de(abs(g['lat']), 1)}° {ns}, {de(abs(g['lon']), 1)}° {ow}, "
                             f"{S.datum(t)} {t:%H:%M:%S} UTC"),
                    g["lat"], g["lon"], t, min(h, 60), az, 130, dunkel,
                    png,
                    S.T("Sonne und Mond in wahrer Größe · star-charter, NAIF SPICE DE442",
                        "Sun and Moon at true size · star-charter, NAIF SPICE DE442"))))
            o = f["orte"].get(a.site)
            if o and "MAX" in o["k"]:
                t, h, az = o["k"]["MAX"][:3]
                l, zz = ortszeit(t)
                png = pathlib.Path(S.endung(out / f"SOFI_{tag}_{a.site}.png"))
                jobs.append((png.stem, horizont(
                    inc, S.T(f"{a.name}, {l:%d.%m.%Y %H:%M} {zz}: Maximum der Finsternis",
                             f"{a.name}, {S.datum(l)} {l:%H:%M} {zz}: maximum of the eclipse"),
                    o["lat"], o["lon"], t, max(h - 10, 30), az, 110, False,
                    png,
                    S.T("Taghimmel: Sterne nur zur Orientierung · star-charter, NAIF SPICE DE442",
                        "Daytime sky: stars for orientation only · star-charter, NAIF SPICE DE442"))))
        elif f["art"] == "mofi" and f["bahn"]:
            tag = f"{f['t']:%Y%m%d}"
            png = pathlib.Path(S.endung(out / f"MOFI_{tag}.png"))                  # liest plot_eclipse.py
            jobs.append((png.stem, mondbahn(inc, f, png)))
    exe = sc / "bin" / ("starchart.bin")
    fehler = 0

    def zeichne(job):   # star-charter je Ansicht als eigener Prozess, parallel
        name, zeilen = job
        sch = out / f"{name}.sch"
        sch.write_text("\n".join(zeilen) + "\n", encoding="utf-8", newline="\n")
        return name, subprocess.run([str(exe), str(sch)], cwd=sc / "examples", capture_output=True, text=True)

    n = int(os.environ.get("AYEAR_JOBS", 0)) or max(1, (os.cpu_count() or 3) - 2)
    with concurrent.futures.ThreadPoolExecutor(max_workers=n) as pool:
        ergebnisse = list(pool.map(zeichne, jobs))
    for name, r in ergebnisse:
        ok = r.returncode == 0 and (out / f"{name}.png").exists()
        print(f"{name}: {'ok' if ok else S.T('FEHLER', 'ERROR')}")
        if not ok:
            fehler += 1
            print((r.stdout + r.stderr)[-1500:])
    sys.exit(1 if fehler else 0)


if __name__ == "__main__":
    main()
