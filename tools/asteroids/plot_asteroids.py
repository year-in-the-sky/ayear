#!/usr/bin/env python3
"""
plot_asteroids.py <ASTEROIDS.csv> --out <PDF> [--katalog asteroids.csv] [--grenze 10]
                  [--einzel 9] [--km 300] [--ort KIELSTW] [--site "STW Kiel"]

Seiten:
  1. Uebersicht: in welchen Naechten die Kleinplaneten bis --grenze mag vom Standort aus zu sehen sind (Farbe = Helligkeit)
  2. Tabelle: Sichtbarkeitsfenster, hellste Nacht, Opposition, beste Hoehe
  3. je Kleinplanet bis --einzel mag eine Seite: Helligkeit, beste Hoehe je Nacht, Aufsuchkarte (tools/himmel)
  4. Sternbedeckungen durch Kleinplaneten: alle Kandidaten mit Bahnmitte <= R + km vom Standort und Bewertung,
     ob sie beobachtbar waeren (Stern >= 10 deg hoch, Sonne <= -12 deg, Ort im Schattenpfad)
Standort (Name, Kurzname, Koordinaten, Zeitzone) aus der Umgebung AYEAR_TZ/AYEAR_ORT_* (build/run_ort.sh), sonst
--ort aus der Ortsliste data/orte.json (tools/orte.py), Standard deren Standardort; --site ersetzt nur den angezeigten Namen. Die CSV muss fuer denselben Standort gerechnet sein.
Eingabe: Zeilen 'sicht' und 'bed' aus asteroids.c (Spalten siehe dort).
"""
import argparse
import csv
import datetime as dt
import math
import os
import pathlib
import sys
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "comets"))
import plot_comets  # noqa: E402
from plot_comets import bahnkarte, de, karte_zeichnen, magformat, ort_name, zeitachse, zonen  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import sprache as S  # noqa: E402

QUELLE = "JPL Horizons (SPK), NAIF SPICE · Hipparcos, IAU, Figuren d3-celestial · himmel"


def lese(pfad):
    sicht, bed, pfade = {}, [], {}
    p0 = pos()                                   # Abstaende der Pfadpunkte vom Standort
    with open(pfad, encoding="utf-8") as f:
        for r in csv.reader(f):
            if not r or r[0] == "ereignis":
                continue
            if r[0] == "sicht":
                sicht.setdefault(r[1], []).append(dict(
                    d=dt.date.fromisoformat(r[2]), m=float(r[3]), r=float(r[4]), delta=float(r[5]),
                    el=float(r[6]), h=float(r[7]), t=dt.datetime.fromisoformat(r[8]),
                    ra=float(r[9]), dec=float(r[10])))
            elif r[0] == "bed":
                bed.append(dict(name=r[1], t=dt.datetime.fromisoformat(r[2]), stern=r[3], v=float(r[4]),
                                m=float(r[5]), quer=float(r[6]), R=float(r[7]), dauer=float(r[8]),
                                h=float(r[9]), hs=float(r[10]), drop=float(r[11]),
                                vkm=float(r[12]) if len(r) > 12 and r[12] else None, schluessel=(r[1], r[2])))
            elif r[0] == "pfad":
                lon, lat = float(r[5]), float(r[6])
                pfade.setdefault((r[1], r[2]), []).append(dict(
                    k=float(r[3]), t=dt.datetime.fromisoformat(r[4]), lon=lon, lat=lat, hs=float(r[7]),
                    hsun=float(r[8]), d=km_ab(*p0, lon, lat)))
    for e in bed:
        e["pfad"] = pfade.get(e["schluessel"], [])
    return sicht, bed


def auf_jahr(sicht, bed, jahr):
    """nur Naechte und Ereignisse des Kalenderjahres (die Rechnung laeuft ueber den Jahreswechsel hinaus)"""
    sicht = {n: [x for x in z if x["d"].year == jahr] for n, z in sicht.items()}
    sicht = {n: z for n, z in sicht.items() if z}
    bed = [e for e in bed if ortszeit(e["t"])[0].year == jahr]
    return sicht, bed


def hauptjahr(sicht):
    """Jahr der Rechnung: das haeufigste Jahr der Naechte"""
    from collections import Counter
    c = Counter(x["d"].year for z in sicht.values() for x in z)
    return c.most_common(1)[0][0]


def katalog(pfad):
    k = {}
    if pfad and pathlib.Path(pfad).exists():
        with open(pfad, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                k[f"{r['nummer']} {r['name']}"] = r
    return k


def ortszeit(t):
    """UTC -> (gesetzliche Zeit am Standort, Zonenkuerzel)"""
    return S.ortszeit(t)


def setze_ort(kennung=None):
    """Standort waehlen (Umgebung AYEAR_ORT_* vor --ort/Ortsliste), siehe plot_comets.setze_ort; setzt auch KIEL"""
    global KIEL
    KIEL = plot_comets.setze_ort(kennung)
    return KIEL


def pos():
    """(Laenge, Breite) des Standorts (AYEAR_ORT_LON/LAT, sonst Standardort der Ortsliste)"""
    return plot_comets.pos()


def kurz():
    """Kurzname des Standorts fuer "von Kiel", "in Kiel" in der aktiven Sprache"""
    return ort_name(kurz=True)


def harz(km):
    """Groessenvergleich fuer den Umkreis, nur fuer Kiel und 300 km"""
    if (os.environ.get("AYEAR_ORT_KURZ") or "Kiel") == "Kiel" and abs(km - 300) < 1:
        return S.T(" (etwa bis zum Harz)", " (roughly as far as the Harz)")
    return ""


def europa():
    """True, wenn der Standort die Europakarte nutzt (AYEAR_ORT_KARTE = "europa", Kiel): Europa-Texte und
    Staedteliste wie bisher; sonst Ausschnitt um den Standort ohne Staedteliste"""
    return S.ort_region()[1] == "europa"


def ueber_region():
    """("über Europa", "over Europe") fuer die Europakarte, sonst ueber die Region des Standorts bzw. um den Ort"""
    if europa():
        return "über Europa", "over Europe"
    ue = os.environ.get("AYEAR_ORT_UEBER", "")         # orte.json ueber_de/_en: ganze Wendung mit Artikel
    if ue:                                              # ("über dem Nordosten der USA")
        return ue, os.environ.get("AYEAR_ORT_UEBER_EN") or ue
    reg = os.environ.get("AYEAR_ORT_REGION", "")
    if reg:
        return f"über {reg}", f"over {os.environ.get('AYEAR_ORT_REGION_EN') or reg}"
    kd = os.environ.get("AYEAR_ORT_KURZ") or kurz()
    return f"in der Nähe von {kd}", f"near {os.environ.get('AYEAR_ORT_KURZ_EN') or kd}"


def fenster(z):
    """zusammenhaengende Abschnitte sichtbarer Naechte (Luecken bis 3 Tage ueberbrueckt)"""
    seg = [[z[0]]]
    for a, b in zip(z, z[1:]):
        if (b["d"] - a["d"]).days > 3:
            seg.append([])
        seg[-1].append(b)
    return seg


def seite_uebersicht(pdf, sicht, namen, grenze, site, jahr):
    fig = plt.figure(figsize=(11.69, 8.27))
    ax = fig.add_axes([0.15, 0.17, 0.60, 0.73])
    cmap = plt.get_cmap("viridis_r")
    norm = matplotlib.colors.Normalize(vmin=6.5, vmax=grenze)
    for i, n in enumerate(namen):
        z = [x for x in sicht[n] if x["m"] <= grenze]
        ax.scatter([x["d"] for x in z], [i] * len(z), c=[x["m"] for x in z], cmap=cmap, norm=norm,
                   marker="s", s=14, linewidths=0)
        b = min(z, key=lambda x: x["m"])
        ax.text(1.01, i, f"{de(b['m'])} mag {S.T('am', 'on')} {S.datum(b['d'], False)}" + (S.T(f" (steigt bis {jahr + 1})", f" (brighter into {jahr + 1})") if b is z[-1] and b['d'].month == 12 else ""), transform=ax.get_yaxis_transform(),
                va="center", fontsize=8.5 if len(namen) <= 25 else 6.5)
    ax.set_yticks(range(len(namen)))
    ax.set_yticklabels(namen, fontsize=9 if len(namen) <= 25 else 7)
    ax.invert_yaxis()
    ax.set_xlim(dt.date(jahr, 1, 1), dt.date(jahr, 12, 31))
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: S.monat_kurz(mdates.num2date(x).month)))
    ax.grid(True, axis="x", alpha=0.3)
    # Farbskala waagerecht unter der Grafik, rechts bleibt Platz fuer die Beschriftungen
    cax = fig.add_axes([0.15, 0.10, 0.35, 0.018])
    cb = fig.colorbar(matplotlib.cm.ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation="horizontal")
    cb.ax.invert_xaxis()
    cb.ax.tick_params(labelsize=8)
    cb.ax.xaxis.set_major_formatter(FuncFormatter(magformat))
    fig.text(0.515, 0.109, S.T("Helligkeit [mag]", "magnitude [mag]"), fontsize=9, va="center")      # rechts neben der Skala, frei von der Fussnote
    fig.suptitle(S.T(f"Kleinplaneten bis {de(grenze, 0)} mag: Nächte, in denen sie von {site} aus zu sehen sind ({jahr})",
                     f"Minor planets to {de(grenze, 0)} mag: nights on which they are visible from {site} ({jahr})"),
                 fontsize=14)
    fig.text(0.06, 0.02, S.T(f"sichtbar = Sonne ≤ −12° und Kleinplanet ≥ 10° hoch, heller als {de(grenze, 0)} mag. "
                             "Helligkeit aus H, G (IAU-System) mit den Bahnen von JPL Horizons. Ohne Fernglas ist "
                             "keiner zu sehen; Ceres und Vesta reichen im Fernglas.",
                             f"visible = Sun ≤ −12° and minor planet ≥ 10° high, brighter than {de(grenze, 0)} mag. "
                             "Magnitude from H, G (IAU system) with orbits from JPL Horizons. None is visible to the "
                             "naked eye; Ceres and Vesta are within reach of binoculars."),
             fontsize=8, color="#555555", wrap=True)
    pdf.savefig(fig)
    plt.close(fig)


def seite_tabelle(pdf, sicht, namen, kat, grenze, site, jahr):
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.suptitle(S.T(f"Kleinplaneten bis {de(grenze, 0)} mag von {site} aus ({jahr})",
                     f"Minor planets to {de(grenze, 0)} mag from {site} ({jahr})"), fontsize=14)
    kopf = [S.T("Kleinplanet", "Minor planet"), "Ø [km]", S.T("sichtbar (≤ ", "visible (≤ ") + de(grenze, 0) + " mag)",
            S.T("am hellsten", "brightest"), S.T("Opposition ≈", "opposition ≈"),
            S.T("beste Höhe", "best altitude"), S.T("Nächte", "nights")]
    zeilen = []
    pfeil = False
    for n in namen:
        z = [x for x in sicht[n] if x["m"] <= grenze]
        pfeil = pfeil or (min(z, key=lambda x: x["m"]) is z[-1] and z[-1]["d"].month == 12)
        b = min(z, key=lambda x: x["m"])
        o = max(sicht[n], key=lambda x: x["el"])
        hb = max(z, key=lambda x: x["h"])
        lt, zn = ortszeit(hb["t"])
        fen = "; ".join(f"{S.datum(s[0]['d'], False)}–{S.datum(s[-1]['d'], False)}" for s in fenster(z))
        d = kat.get(n, {}).get("durchmesser_km", "")
        zeilen.append([n, de(float(d), 0) if d else "", fen, f"{S.datum(b['d'], False)}  {de(b['m'])} mag" + (" →" if b is z[-1] and b['d'].month == 12 else ""),
                       S.datum(o["d"], False) if o["el"] > 170 else "–",
                       f"{de(hb['h'], 0)}° ({S.datum(hb['d'], False)} {lt:%H:%M} {zn})", str(len(z))])
    ax = fig.add_axes([0.03, 0.08, 0.94, 0.82])
    ax.axis("off")
    t = ax.table(cellText=zeilen, colLabels=kopf, loc="upper center", cellLoc="left",
                 colWidths=[0.14, 0.06, 0.30, 0.13, 0.09, 0.20, 0.06])
    t.auto_set_font_size(False)
    t.set_fontsize(8.5)
    t.scale(1, 1.45)
    for (r, c), cell in t.get_celld().items():
        if r == 0:
            cell.set_facecolor("#e6eaf2")
            cell.set_text_props(weight="bold")
    fuss = S.T("Opposition: Tag mit dem größten Abstand zur Sonne, nur wenn er über 170° liegt. "
               f"Beste Höhe: höchste Stellung bei Sonne ≤ −12° in {kurz()} (Datum der Nacht, Uhrzeit Ortszeit)."
               + (f" →: wird bis zur Opposition {jahr + 1} noch heller." if pfeil else ""),
               "Opposition: day of largest elongation, only if it exceeds 170°. "
               f"Best altitude: highest position with Sun ≤ −12° at {kurz()} (date of the night, local time)."
               + (f" →: keeps brightening until opposition in {jahr + 1}." if pfeil else ""))
    fig.text(0.03, 0.05, "\n".join(textwrap.wrap(fuss, 190)), fontsize=8, color="#555555", va="top")
    pdf.savefig(fig)
    plt.close(fig)


def seite_einzeln(pdf, n, z_alle, kat, grenze, site, karte, kartenfenster=None):
    z = [x for x in z_alle if x["m"] <= grenze]
    b = min(z, key=lambda x: x["m"])
    fig = plt.figure(figsize=(11.69, 8.27))
    fen = ", ".join(f"{S.datum(s[0]['d'], False)} – {S.datum(s[-1]['d'], False)}" for s in fenster(z))
    fig.suptitle(S.T(f"{n}: von {site} aus sichtbar {fen}, am hellsten {de(b['m'])} mag am {S.datum(b['d'], False)}",
                     f"{n}: visible from {site} {fen}, brightest {de(b['m'])} mag on {S.datum(b['d'], False)}"),
                 fontsize=13)
    d0 = z[0]["d"] - dt.timedelta(days=5)
    d1 = z[-1]["d"] + dt.timedelta(days=5)
    ax = fig.add_axes([0.08, 0.55, 0.54, 0.31])      # Abstand zum Seitentitel
    for s in fenster(z):
        ax.plot([x["d"] for x in s], [x["m"] for x in s], color="#1f2f8f", lw=2.2)
    ax.set_ylim(max(x["m"] for x in z) + 0.2, min(x["m"] for x in z) - 0.3)
    ax.set_xlim(d0, d1)
    ax.set_ylabel(S.T("Helligkeit [mag]", "magnitude [mag]"))
    ax.yaxis.set_major_formatter(FuncFormatter(magformat))
    ax.grid(True, alpha=0.3)
    ax.set_title(S.T("Helligkeit in den Nächten, in denen er zu sehen ist",
                     "Magnitude on the nights it is visible"), fontsize=10)
    a2 = fig.add_axes([0.08, 0.1, 0.54, 0.36], sharex=ax)
    abend = [x for x in z if ortszeit(x["t"])[0].hour >= 12]
    morgen = [x for x in z if x not in abend]
    if abend:
        a2.bar([x["d"] for x in abend], [x["h"] for x in abend], width=0.85, color="#e08000",
           label=S.T("Abend/vor Mitternacht", "evening/before midnight"))
    if morgen:
        a2.bar([x["d"] for x in morgen], [x["h"] for x in morgen], width=0.85, color="#1f2f8f",
           label=S.T("nach Mitternacht/Morgen", "after midnight/morning"))
    a2.set_ylim(0, min(90, max(x["h"] for x in z) * 1.3 + 14))      # Platz fuer Uhrzeiten und Legende
    a2.set_ylabel(S.T(f"beste Höhe in {site} [°]\n(Sonne ≤ −12°)", f"best altitude at {site} [°]\n(Sun ≤ −12°)"))
    a2.grid(True, alpha=0.3)
    a2.legend(fontsize=8.5, loc="upper right", ncol=2)
    zeitachse(a2.xaxis, d0, d1)
    plt.setp(ax.get_xticklabels(), visible=False)
    jeder = max(1, len(z) // 12)
    for x in z[::jeder]:
        lt, _ = ortszeit(x["t"])
        a2.text(x["d"], x["h"] + 0.8, f"{lt:%H:%M}", ha="center", va="bottom", fontsize=7, rotation=90)
    zr = zonen(z[0]["d"].year)
    a2.set_title(S.T(f"beste Höhe je Nacht und Uhrzeit ({zr})", f"best altitude per night and time ({zr})"),
                 fontsize=10)
    lt, zn = ortszeit(b["t"])
    o = max(z_alle, key=lambda x: x["el"])
    k = kat.get(n, {})
    txt = [S.T(f"am hellsten: {S.datum(b['d'])}, {de(b['m'])} mag", f"brightest: {S.datum(b['d'])}, {de(b['m'])} mag"),
           S.T(f"   dann um {lt:%H:%M} {zn} {de(b['h'], 0)}° hoch", f"   then at {lt:%H:%M} {zn}, {de(b['h'], 0)}° high"),
           S.T(f"   Abstand Sonne {de(b['r'], 2)} AE, Erde {de(b['delta'], 2)} AE",
               f"   distance Sun {de(b['r'], 2)} au, Earth {de(b['delta'], 2)} au"),
           S.T(f"größter Sonnenabstand {de(o['el'], 0)}° am {S.datum(o['d'], False)}",
               f"max. elongation {de(o['el'], 0)}° on {S.datum(o['d'], False)}"),
           S.T(f"{len(z)} Nächte sichtbar (≤ {de(grenze, 0)} mag,", f"{len(z)} nights visible (≤ {de(grenze, 0)} mag,"),
           S.T("   ≥ 10° hoch bei Sonne ≤ −12°)", "   ≥ 10° high with Sun ≤ −12°)")]
    if k.get("durchmesser_km"):
        hh = k.get("H", "")
        try:
            hh = de(float(hh), 2)
        except ValueError:
            pass
        txt.append(S.T("Durchmesser", "Diameter") + f" ≈ {de(float(k['durchmesser_km']), 0)} km, H = {hh}")
    fig.text(0.65, 0.88, "\n".join(txt), fontsize=9.5, va="top", linespacing=1.5)
    if karte:
        karte_zeichnen(fig, [0.655, 0.11, 0.32, 0.47], karte)
        if kartenfenster:
            k0, k1 = kartenfenster
            fig.text(0.815, 0.016, S.T(f"Sternkarte: nur das längste Sichtbarkeitsfenster "
                                       f"{S.datum(k0, False)}–{S.datum(k1, False)}",
                                       f"Star chart: longest visibility window only, "
                                       f"{S.datum(k0, False)}–{S.datum(k1, False)}"),
                     ha="center", fontsize=8, color="#555555")
    fig.text(0.06, 0.02, S.T("Bahn: JPL Horizons (SPK, aktuelle Bahnlösung), Positionen mit NAIF SPICE; "
                             "Helligkeit nach dem H,G-System.",
                             "Orbit: JPL Horizons (SPK, current orbit solution), positions with NAIF SPICE; "
                             "magnitude from the H,G system."), fontsize=8, color="#555555")
    pdf.savefig(fig)
    plt.close(fig)


KIEL = pos()                     # (Laenge, Breite) des Standorts; Name bleibt fuer occult/occult_karten.py
NE_DIR = None
STAEDTE = [("Kiel", 10.14, 54.32), ("Hamburg", 9.99, 53.55), ("Lübeck", 10.69, 53.87), ("Flensburg", 9.44, 54.79),
           ("Rostock", 12.10, 54.09), ("Schwerin", 11.42, 53.63), ("Bremen", 8.80, 53.08), ("Hannover", 9.73, 52.37),
           ("Braunschweig", 10.52, 52.27), ("Magdeburg", 11.63, 52.13), ("Berlin", 13.40, 52.52),
           ("Brocken", 10.62, 51.80), ("Göttingen", 9.93, 51.54), ("Osnabrück", 8.05, 52.28),
           ("Kopenhagen", 12.57, 55.68), ("Odense", 10.39, 55.40), ("Aarhus", 10.20, 56.16),
           ("Groningen", 6.57, 53.22), ("Stettin", 14.55, 53.43)]


# Beschriftungsversatz in Punkten (Standard rechts unten), damit dicht liegende Orte frei bleiben
VERSATZ = {"Hannover": (-4, 3), "Braunschweig": (4, 3), "Magdeburg": (4, -9), "Kopenhagen": (4, 3),
           "Lübeck": (4, 3), "Schwerin": (4, -9), "Osnabrück": (-4, -9), "Hamburg": (-4, -9), "Göttingen": (4, -9), "Brocken": (4, -9)}
ORTE_EN = {"Kopenhagen": "Copenhagen", "Stettin": "Szczecin"}


def ort(n):
    """Ortsname auf der Karte in der aktiven Sprache"""
    return S.T(n, ORTE_EN.get(n, n))


def km_ab(lon1, lat1, lon2, lat2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def richtung(lon, lat, von=None):
    """Himmelsrichtung vom Standort (oder von von = (Laenge, Breite)) aus"""
    lon0, lat0 = von or pos()
    y = math.sin(math.radians(lon - lon0)) * math.cos(math.radians(lat))
    x = (math.cos(math.radians(lat0)) * math.sin(math.radians(lat))
         - math.sin(math.radians(lat0)) * math.cos(math.radians(lat)) * math.cos(math.radians(lon - lon0)))
    az = (math.degrees(math.atan2(y, x)) + 360) % 360
    return S.richtung(["N", "NNO", "NO", "ONO", "O", "OSO", "SO", "SSO", "S", "SSW", "SW", "WSW", "W", "WNW", "NW",
                       "NNW"][int((az + 11.25) // 22.5) % 16])


def gut(q):
    return q["hs"] >= 10 and q["hsun"] <= -12


def auswerten(e, radius):
    """Pfad im Umkreis: naechster Punkt der Mittellinie, naechster beobachtbarer Punkt im Band, Bewertung"""
    pf = e.get("pfad", [])
    mitte = [q for q in pf if abs(q["k"]) < 1e-6]
    e["d_mitte"] = min((q["d"] for q in mitte), default=None)
    im = [q for q in pf if q["d"] <= radius]
    e["im_umkreis"] = bool(im)
    ok = [q for q in im if gut(q)]
    ok_m = [q for q in ok if abs(q["k"]) < 1e-6] or ok
    e["bester"] = min(ok_m, key=lambda q: q["d"]) if ok_m else None
    if not pf:
        ue = ueber_region()
        return S.T(f"kein Schattenpfad {ue[0]}", f"no shadow path {ue[1]}"), False
    if not im:
        if e["d_mitte"] is None:
            return S.T(f"Pfad > {de(radius, 0)} km von {kurz()}", f"path > {de(radius, 0)} km from {kurz()}"), False
        return S.T(f"Pfad > {de(radius, 0)} km von {kurz()} (Mitte {de(e['d_mitte'], 0)} km)",
                   f"path > {de(radius, 0)} km from {kurz()} (centre {de(e['d_mitte'], 0)} km)"), False
    if e["bester"]:
        b = e["bester"]
        return S.T(f"beobachtbar: {de(b['d'], 0)} km {richtung(b['lon'], b['lat'])} von {kurz()}, Stern {de(b['hs'], 0)}°, "
                   f"Sonne {de(b['hsun'], 0)}°",
                   f"observable: {de(b['d'], 0)} km {richtung(b['lon'], b['lat'])} of {kurz()}, star {de(b['hs'], 0)}°, "
                   f"Sun {de(b['hsun'], 0)}°"), True
    hs = max(q["hs"] for q in im)
    hsun = min(q["hsun"] for q in im)
    if hsun > -0.8:
        return S.T("im Umkreis überall Taghimmel", "daylight everywhere in the radius"), False
    if hs < 10:
        return S.T(f"Stern im Umkreis höchstens {de(hs, 0)}° hoch", f"star at most {de(hs, 0)}° high in the radius"), False
    return S.T(f"zu hell (Sonne im Umkreis ≥ {de(hsun, 0)}°)", f"too bright (Sun in the radius ≥ {de(hsun, 0)}°)"), False


def kreis(lon, lat, r_km, n=180):
    d = r_km / 6371.0
    la, lo = math.radians(lat), math.radians(lon)
    pts = []
    for i in range(n + 1):
        a = 2 * math.pi * i / n
        l2 = math.asin(math.sin(la) * math.cos(d) + math.cos(la) * math.sin(d) * math.cos(a))
        o2 = lo + math.atan2(math.sin(a) * math.sin(d) * math.cos(la), math.cos(d) - math.sin(la) * math.sin(l2))
        pts.append((math.degrees(o2), math.degrees(l2)))
    return pts


def ausschnitt():
    """Kartenausschnitt der Pfadkarte (Laenge x0..x1, Breite y0..y1): +-9 Grad Laenge, +-4,75 Grad Breite um den
    Standort; Mitte auf ganze Grad (Laenge, 1 Grad nach Osten wie bisher) bzw. Viertelgrad (Breite) gerundet,
    damit Kiel wie bisher 2..20, 49,5..59 zeigt"""
    lon0, lat0 = pos()
    xm, ym = round(lon0) + 1, round(lat0 * 4) / 4
    return xm - 9, xm + 9, ym - 4.75, ym + 4.75


def hintergrund(ax):
    import json
    import os
    if not NE_DIR:
        return
    x0, x1, y0, y1 = ausschnitt()
    if not europa():                     # ausserhalb der Europakarte zusaetzlich die Landflaechen (Natural Earth)
        from matplotlib.patches import Polygon as Poly
        pf = os.path.join(NE_DIR, "ne_50m_land.geojson")        # 1:50 Mio. passt zur Kueste; sonst 1:110 Mio.
        if not os.path.exists(pf):
            pf = os.path.join(NE_DIR, "ne_110m_land.geojson")
        if os.path.exists(pf):
            with open(pf, encoding="utf-8") as fh:
                for ft in json.load(fh)["features"]:
                    g = ft["geometry"]
                    for p in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
                        r = p[0]
                        if (max(q[0] for q in r) < x0 - 7 or min(q[0] for q in r) > x1 + 10
                                or max(q[1] for q in r) < y0 - 5.5 or min(q[1] for q in r) > y1 + 5):
                            continue
                        ax.add_patch(Poly([(q[0], q[1]) for q in r], closed=True, fc="#f3efe4", ec="none",
                                          zorder=0.5))
    for name, farbe, lw in (("ne_50m_admin_0_boundary_lines_land.geojson", "#b0a898", 0.6),
                            ("ne_50m_coastline.geojson", "#5a6b7d", 0.8)):
        pf = os.path.join(NE_DIR, name)
        if not os.path.exists(pf):
            continue
        with open(pf, encoding="utf-8") as fh:
            for ft in json.load(fh)["features"]:
                g = ft["geometry"]
                ringe = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
                for r in ringe:
                    xs = [q[0] for q in r]
                    ys = [q[1] for q in r]
                    if max(xs) < x0 - 7 or min(xs) > x1 + 10 or max(ys) < y0 - 5.5 or min(ys) > y1 + 5:
                        continue
                    ax.plot(xs, ys, color=farbe, lw=lw, zorder=1)


def seite_pfad(pdf, e, radius, site):
    fig = plt.figure(figsize=(11.69, 8.27))
    lt, zn = ortszeit(e["t"])
    fig.suptitle(S.T(f"{e['name']} bedeckt {e['stern']} ({de(e['v'])} mag) am {S.datum(lt)} gegen {lt:%H:%M} {zn}",
                     f"{e['name']} occults {e['stern']} ({de(e['v'])} mag) on {S.datum(lt)} at about {lt:%H:%M} {zn}"),
                 fontsize=14)
    ax = fig.add_axes([0.06, 0.07, 0.60, 0.84])      # links Platz für "geogr. Breite [°]"
    hintergrund(ax)
    pf = e["pfad"]
    lines = {}
    for q in pf:
        lines.setdefault(q["k"], []).append(q)
    ks = sorted(lines)
    # Band: Vierecke zwischen den aeussersten Linien, gruen wo beobachtbar (Mitte des Vierecks)
    lo_, hi_ = lines[ks[0]], lines[ks[-1]]
    nach_t = {q["t"]: q for q in hi_}
    mitte_t = {q["t"]: q for q in lines.get(0.0, [])}
    for a, b in zip(lo_, lo_[1:]):
        if a["t"] not in nach_t or b["t"] not in nach_t:
            continue
        c, d = nach_t[b["t"]], nach_t[a["t"]]
        m = mitte_t.get(a["t"], a)
        farbe = "#2ca02c" if gut(m) else "#999999"
        ax.fill([a["lon"], b["lon"], c["lon"], d["lon"]], [a["lat"], b["lat"], c["lat"], d["lat"]],
                color=farbe, alpha=0.35, lw=0, zorder=2)
    for k in (ks[0], ks[-1]):
        ax.plot([q["lon"] for q in lines[k]], [q["lat"] for q in lines[k]], color="#1f6f1f", lw=0.8, ls="--",
                zorder=3)
    m = lines.get(0.0, [])
    ax.plot([q["lon"] for q in m], [q["lat"] for q in m], color="black", lw=1.4, zorder=4)
    # Zeitmarken auf der Mittellinie alle 10 s, Beschriftung alle 30 s (Ortszeit)
    x0, x1, y0, y1 = ausschnitt()
    for q in m:
        if q["t"].second % 10 == 0 and x0 <= q["lon"] <= x1 and y0 <= q["lat"] <= y1:
            ax.plot(q["lon"], q["lat"], "o", ms=3, color="black", zorder=5)
            if q["t"].second % 30 == 0:
                tl, _ = ortszeit(q["t"])
                rechts = q["lon"] > x1 - 0.12 * (x1 - x0)      # am rechten Rand nach links beschriften
                ax.annotate(f"{tl:%H:%M:%S}", (q["lon"], q["lat"]), xytext=(-6 if rechts else 6, 4),
                            textcoords="offset points", ha="right" if rechts else "left", fontsize=8, zorder=6,
                            bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=0.5))
    lon0, lat0 = pos()
    k = kreis(lon0, lat0, radius)
    ax.plot([p[0] for p in k], [p[1] for p in k], color="#1f2f8f", lw=1.0, ls=":", zorder=3)
    # Standort als Quadrat mit Kurznamen, dazu (nur Europakarte) die Staedte im Ausschnitt (ohne den Standort)
    kd = os.environ.get("AYEAR_ORT_KURZ") or "Kiel"           # deutscher Kurzname wie in STAEDTE
    punkte = [(kd, kurz(), lon0, lat0, True)] + [
        (n, ort(n), lo, la, False) for n, lo, la in (STAEDTE if europa() else [])
        if x0 <= lo <= x1 and y0 <= la <= y1 and n != kd and km_ab(lon0, lat0, lo, la) > 5]
    for n, txt, lo, la, st in punkte:
        ax.plot(lo, la, "s" if st else "o", ms=5 if st else 3, color="#1f2f8f", zorder=5)
        v = VERSATZ.get(n, (4, -9))
        ax.annotate(txt, (lo, la), xytext=v, textcoords="offset points", fontsize=7.5,
                    color="#1f2f8f", zorder=6, ha="right" if v[0] < 0 else "left",
                    bbox=dict(facecolor="white", edgecolor="none", alpha=0.6, pad=0.3))
    if e.get("bester"):
        b = e["bester"]
        ax.plot(b["lon"], b["lat"], "*", ms=14, color="#d62728", zorder=7)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect(1 / math.cos(math.radians(round(lat0, 1))))
    ax.grid(True, alpha=0.3)
    ax.set_xlabel(S.T("geogr. Länge [°]", "longitude [°]"))
    ax.set_ylabel(S.T("geogr. Breite [°]", "latitude [°]"))
    ax.set_title(S.T(f"Schattenpfad (Breite {de(2 * e['R'], 0)} km), grün: Stern ≥ 10° und Sonne ≤ −12°; "
                     f"gepunktet: {de(radius, 0)} km um {site}",
                     f"Shadow path (width {de(2 * e['R'], 0)} km), green: star ≥ 10° and Sun ≤ −12°; "
                     f"dotted: {de(radius, 0)} km around {site}"), fontsize=9)
    txt = [S.T(f"Kleinplanet {e['name']}, {de(e['m'])} mag, Ø ≈ {de(2 * e['R'], 0)} km",
               f"Minor planet {e['name']}, {de(e['m'])} mag, Ø ≈ {de(2 * e['R'], 0)} km"),
           S.T(f"Stern {e['stern']}, V = {de(e['v'])} mag", f"Star {e['stern']}, V = {de(e['v'])} mag"),
           S.T(f"Helligkeitsabfall {de(e['drop'])} mag", f"Magnitude drop {de(e['drop'])} mag"),
           S.T(f"Dauer auf der Mittellinie ≈ {de(2 * e['R'] / e['vkm'], 1)} s",
               f"Duration on the central line ≈ {de(2 * e['R'] / e['vkm'], 1)} s") if e.get("vkm") else "",
           S.T(f"Mittellinie {de(e['d_mitte'], 0)} km von {kurz()}", f"Central line {de(e['d_mitte'], 0)} km from {kurz()}")
           if e.get("d_mitte") is not None else "", ""]
    if e.get("bester"):
        b = e["bester"]
        tl, z2 = ortszeit(b["t"])
        txt += [S.T("Nächster Beobachtungsort (roter Stern):", "Nearest observing site (red star):"),
                f"   {de(b['lat'], 3)}° N, {de(b['lon'], 3)}° {S.T('O', 'E')}",
                S.T(f"   {de(b['d'], 0)} km {richtung(b['lon'], b['lat'])} von {kurz()}",
                    f"   {de(b['d'], 0)} km {richtung(b['lon'], b['lat'])} of {kurz()}"),
                S.T(f"   Mitte {tl:%H:%M:%S} {z2}", f"   mid-event {tl:%H:%M:%S} {z2}"),
                S.T(f"   Stern {de(b['hs'], 0)}° hoch, Sonne {de(b['hsun'], 0)}°",
                    f"   star {de(b['hs'], 0)}° high, Sun {de(b['hsun'], 0)}°")]
    else:
        txt += [e["bewertung"]]
    fig.text(0.69, 0.86, "\n".join(txt), fontsize=10, va="top", linespacing=1.55)
    hinweis = S.T("Die Lage des Pfades ist auf einige 10 bis über 100 km unsicher (Bahn des Kleinplaneten, "
                  "Tycho-2-Sternort). Gerade deshalb sind solche Ereignisse ein guter Prüfstein: Mehrere Beobachter "
                  "quer zum Pfad verteilt zeigen, wo der Schatten wirklich lief. Kurz vorher mit Gaia-Sternörtern "
                  "und der neuesten Bahn nachrechnen (z. B. Occult Watcher, IOTA/ES).",
                  "The path position is uncertain by a few tens to over 100 km (minor planet orbit, Tycho-2 star "
                  "position). That is exactly why such events are a good test: several observers spread across "
                  "the path show where the shadow really went. Recompute shortly before with Gaia star positions "
                  "and the latest orbit (e.g. Occult Watcher, IOTA/ES).")
    fig.text(0.69, 0.30, "\n".join(textwrap.wrap(hinweis, 52)), fontsize=8.5, va="top", color="#444444")
    pdf.savefig(fig)
    plt.close(fig)


def grad(v):
    return f"{de(0.0 if round(v) == 0 else v, 0)}°"          # kein "-0°"


ZEILEN_JE_SEITE = 24          # feste Zeilenhoehe, damit die Tabelle nie in die Texte darunter laeuft
KURZLISTE = 20                # bis zu so vielen Kandidaten alle auf der ersten Seite, sonst Anhang
ZEILE_H = 0.027               # Zeilenhoehe in Bildanteilen (A4 quer)


def tabelle_bed(fig, liste, km, oben):
    """Bedeckungstabelle mit fester Zeilenhoehe ab y = oben (Bildanteil); gibt die Unterkante zurueck"""
    kn = kurz()
    kopf = S.T(["Datum, Ortszeit", "Kleinplanet", "Stern", "V Stern", "Abfall", "Pfad-\nbreite", f"Mittellinie\nvon {kn}",
                f"Höhe Stern\nin {kn}", f"Sonne\nin {kn}", f"im Umkreis {de(km, 0)} km"],
               ["Date, local time", "Minor planet", "Star", "V star", "Drop", "Path\nwidth", f"Central line\nfrom {kn}",
                f"Star alt.\nat {kn}", f"Sun\nat {kn}", f"within {de(km, 0)} km"])
    zeilen, farben = [], []
    for e in liste:
        lt, zn = ortszeit(e["t"])
        zeilen.append([f"{S.datum(lt, False)} {lt:%H:%M} {zn}", e["name"], e["stern"], de(e["v"]), f"{de(e['drop'])} mag",
                       f"{de(2 * e['R'], 0)} km",
                       f"{de(e['d_mitte'], 0)} km" if e.get("d_mitte") is not None else S.T("> 1.500 km", "> 1,500 km"),
                       grad(e["h"]), grad(e["hs"]), e["bewertung"]])
        farben.append("#d8f0d0" if e["ok"] else "white")
    h = (len(zeilen) + 1.6) * ZEILE_H                      # Kopfzeile zweizeilig: 1,6 Zeilen
    ax = fig.add_axes([0.02, oben - h, 0.96, h])
    ax.axis("off")
    t = ax.table(cellText=zeilen, colLabels=kopf, cellLoc="left", bbox=[0, 0, 1, 1],
                 colWidths=[0.11, 0.10, 0.11, 0.05, 0.06, 0.06, 0.07, 0.07, 0.05, 0.32])
    t.auto_set_font_size(False)
    t.set_fontsize(7.5)
    n = len(zeilen)
    for (r, c), cell in t.get_celld().items():
        cell.set_height((1.6 if r == 0 else 1.0) / (n + 1.6))
        if r == 0:
            cell.set_facecolor("#e6eaf2")
            cell.set_text_props(weight="bold", ha="center")
        else:
            cell.set_facecolor(farben[r - 1])
    return oben - h


def seite_bedeckungen(pdf, bed, km, site, jahr, n_ast, vmax):
    kand = sorted(bed, key=lambda e: e["t"])
    alle = [e for e in kand if e["im_umkreis"]]          # Schattenpfad auf der Erde im Umkreis
    rest = len(kand) - len(alle)
    gute = [e for e in alle if e["ok"]]
    titel = S.T(f"Sternbedeckungen durch Kleinplaneten bis {de(km, 0)} km um {site} ({jahr})",
                f"Occultations by minor planets within {de(km, 0)} km of {site} ({jahr})")
    kn, hz = kurz(), harz(km)
    erklaerung = S.T(
        f"Mittellinie von {kn}: kleinster Abstand der Pfadmitte auf der Erde. Abfall: Helligkeitsverlust des "
        f"Lichtpunkts Stern + Kleinplanet während der Bedeckung. Höhe Stern und Sonne: am Standort {kn}. "
        f"Sterne aus Tycho-2 bis V = {de(vmax)} mag (mit Eigenbewegung), Bahnen von JPL Horizons, {n_ast} Kleinplaneten. "
        "Die Pfadlage ist auf einige 10 bis über 100 km unsicher.",
        f"Central line from {kn}: smallest distance of the path centre on the Earth. Drop: magnitude drop of the "
        f"combined light of star + minor planet during the occultation. Star and Sun altitude: at the {kn} site. "
        f"Stars from Tycho-2 to V = {de(vmax)} mag (with proper motion), orbits from JPL Horizons, {n_ast} minor planets. "
        "The path position is uncertain by a few tens to over 100 km.")
    # Seite 1: Fazit und die beobachtbaren Ereignisse
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.suptitle(titel, fontsize=14)
    if not alle:
        kopf = S.T(f"Kein Kleinplanet bedeckt {jahr} einen Stern bis {de(vmax)} mag so, dass sein Schattenpfad "
                   f"höchstens {de(km, 0)} km von {kn} entfernt über die Erde läuft{hz}.",
                   f"No minor planet occults a star to {de(vmax)} mag in {jahr} with a shadow path on the Earth "
                   f"within {de(km, 0)} km of {kn}{hz}.")
        gd = ""
    else:
        if len(alle) == 1:
            kopf = S.T(f"Ein Kandidat mit einem Stern bis {de(vmax)} mag (schwächere sind mit der Kamera kaum zu "
                       f"messen), dessen Schattenpfad höchstens {de(km, 0)} km von {kn} entfernt über die Erde läuft"
                       f"{hz}.",
                       f"One candidate with a star to {de(vmax)} mag (fainter ones are hard to measure with a "
                       f"camera) whose shadow path on the Earth passes at most {de(km, 0)} km from {kn}"
                       f"{hz}.")
        else:
            kopf = S.T(f"{len(alle)} Kandidaten mit Sternen bis {de(vmax)} mag (schwächere sind mit der Kamera kaum "
                       f"zu messen), deren Schattenpfad höchstens {de(km, 0)} km von {kn} entfernt über die Erde "
                       f"läuft{hz}.",
                       f"{len(alle)} candidates with stars to {de(vmax)} mag (fainter ones are hard to measure with a "
                       f"camera) whose shadow path on the Earth passes at most {de(km, 0)} km from {kn}"
                       f"{hz}.")
        kopf += S.T(" Beobachtbar heißt: irgendwo im Umkreis liegt der Pfad bei Stern ≥ 10° und Sonne ≤ −12°.",
                    " Observable means: somewhere within the radius the path has star ≥ 10° and Sun ≤ −12°.")
        if not gute:
            gd = S.T(" Das trifft auf keinen zu.", " This applies to none.")
        elif len(gute) == 1:
            gd = S.T(" Das trifft auf einen zu (grün); dafür gibt es eine Karte auf der folgenden Seite.",
                     " This applies to one (green); its map is on the following page.")
        else:
            gd = S.T(f" Das trifft auf {len(gute)} zu (grün), je mit einer Karte auf den folgenden Seiten.",
                     f" This applies to {len(gute)} (green), each with a map on the following pages.")
        if len(gute) < len(alle):
            gd += S.T(" Die nicht beobachtbaren (Tag oder Stern zu tief) stehen nur in dieser PDF. Die Karte der "
                      "Webseite (KML) zeigt " + ("die beobachtbaren und dazu " if gute else "nur ")
                      + f"die Ereignisse der Ereignisliste, auch mit Sternen schwächer als {de(vmax)} mag.",
                      " The unobservable ones (daylight or star too low) appear only in this PDF. The map on the "
                      "website (KML) shows " + ("the observable ones plus " if gute else "only ")
                      + f"the events of the event list, including stars fainter than {de(vmax)} mag.")
    weg, ue = "", ueber_region()
    if rest == 1:
        weg = S.T(f" Ein{'' if not alle else ' weiterer'} Kandidat kommt nur von {kn} aus gesehen (senkrecht zur Sichtlinie) so nahe vorbei; "
                  f"sein Pfad auf der Erde liegt weiter weg oder nicht {ue[0]} (Stern dort unter dem Horizont). "
                  "Er steht nicht in der Liste.",
                  f" One{'' if not alle else ' further'} candidate comes this close only as seen from {kn} (perpendicular to the line of "
                  f"sight); its path on the Earth lies farther away or not {ue[1]} (star below the horizon "
                  "there). It is not listed.")
    elif rest:
        weg = S.T(f" {rest}{'' if not alle else ' weitere'} Kandidaten kommen nur von {kn} aus gesehen (senkrecht zur Sichtlinie) so nahe "
                  f"vorbei; ihr Pfad auf der Erde liegt weiter weg oder nicht {ue[0]} (Stern dort unter dem "
                  "Horizont). Sie stehen nicht in der Liste.",
                  f" {rest}{'' if not alle else ' further'} candidates come this close only as seen from {kn} (perpendicular to the line of "
                  f"sight); their path on the Earth lies farther away or not {ue[1]} (star below the horizon "
                  "there). They are not listed.")
    fazit = (kopf + gd + weg
             + ("" if len(alle) <= KURZLISTE else S.T(" Hier stehen nur die beobachtbaren, die vollständige Liste "
                                                     "folgt nach den Karten.",
                                                     " Only the observable ones are listed here; the full list "
                                                     "follows the maps.")))
    fig.text(0.03, 0.90, "\n".join(textwrap.wrap(fazit, 140)), fontsize=10, va="top", linespacing=1.4)
    liste = alle if len(alle) <= KURZLISTE else gute
    if liste:
        zl = len(textwrap.wrap(fazit, 140))
        tabelle_bed(fig, liste[:ZEILEN_JE_SEITE], km, min(0.80, 0.885 - 0.026 * zl))
    fig.text(0.03, 0.06, "\n".join(textwrap.wrap(erklaerung, 190)), fontsize=8, va="top", color="#555555")
    pdf.savefig(fig)
    plt.close(fig)
    return alle, titel, erklaerung


def seiten_alle_bedeckungen(pdf, alle, km, titel, erklaerung):
    if len(alle) <= KURZLISTE:                          # passt schon auf die erste Seite
        return
    teile = [alle[i:i + ZEILEN_JE_SEITE] for i in range(0, len(alle), ZEILEN_JE_SEITE)]
    for i, teil in enumerate(teile, 1):
        fig = plt.figure(figsize=(11.69, 8.27))
        fig.suptitle(f"{titel}: {S.T('alle Kandidaten', 'all candidates')} ({i}/{len(teile)})", fontsize=14)
        tabelle_bed(fig, teil, km, 0.90)
        fig.text(0.03, 0.06, "\n".join(textwrap.wrap(erklaerung + S.T(" Grün: beobachtbar.", " Green: observable."),
                                                     190)), fontsize=8,
                 va="top", color="#555555")
        pdf.savefig(fig)
        plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--out", required=True)
    ap.add_argument("--katalog", default=None)
    ap.add_argument("--ort", default=None, help="Standort-ID aus data/orte.json (Standard: deren Standardort)")
    ap.add_argument("--site", default=None, help="angezeigter Standortname (Standard: Name aus der Ortsliste)")
    ap.add_argument("--grenze", type=float, default=10.0)
    ap.add_argument("--einzel", type=float, default=9.0, help="eigene Seite fuer Kleinplaneten bis zu dieser Helligkeit")
    ap.add_argument("--km", type=float, default=300,
                    help="Umkreis um den Standort fuer Bedeckungen (Kiel bis zum Harz ~300 km)")
    ap.add_argument("--vmax", type=float, default=8.0,
                    help="Bedeckungen nur fuer Sterne bis zu dieser Helligkeit (schwaecher kaum fotografisch messbar)")
    ap.add_argument("--ne", default=None, help="Natural-Earth-Ordner (GeoJSON) fuer die Pfadkarten")
    ap.add_argument("--lang", choices=["de", "en"], default=None, help="Sprache (Standard: AYEAR_LANG oder de)")
    a = ap.parse_args()
    S.setze(a.lang)
    try:
        setze_ort(a.ort)
    except KeyError as f:
        sys.exit(f"plot_asteroids.py: {f.args[0]}")
    a.site = a.site or ort_name()
    global NE_DIR
    NE_DIR = a.ne
    sicht, bed = lese(a.csv)
    bed = [e for e in bed if e["v"] <= a.vmax]
    kat = katalog(a.katalog)
    jahr = hauptjahr(sicht)
    sicht, bed = auf_jahr(sicht, bed, jahr)        # nichts aus dem Folgejahr (Rechnung laeuft bis 01.01. mittags)
    namen = sorted((n for n in sicht if min(x["m"] for x in sicht[n]) <= a.grenze),
                   key=lambda n: min(x["m"] for x in sicht[n]))
    ordner = pathlib.Path(a.out).resolve().parent / "kleinplaneten"
    ordner.mkdir(exist_ok=True)
    with PdfPages(a.out) as pdf0:
        pdf = S.MitVorbehalt(pdf0, S.vorbehalt(jahr, "kleinplaneten"))
        seite_uebersicht(pdf, sicht, namen, a.grenze, a.site, jahr)
        seite_tabelle(pdf, sicht, namen, kat, a.grenze, a.site, jahr)
        for n in namen:
            z = [x for x in sicht[n] if x["m"] <= a.grenze]
            if min(x["m"] for x in z) > a.einzel:
                continue
            karte = None
            f = max(fenster(z), key=len)                 # Karte nur fuer das laengste Sichtbarkeitsfenster
            karte = bahnkarte(n, f, QUELLE)
            seite_einzeln(pdf, n, sicht[n], kat, a.grenze, a.site, karte,
                          (f[0]["d"], f[-1]["d"]) if len(fenster(z)) > 1 else None)
        for e in bed:
            e["bewertung"], e["ok"] = auswerten(e, a.km)
        alle, titel, erkl = seite_bedeckungen(pdf, bed, a.km, a.site, jahr, len(kat) or len(sicht), a.vmax)
        for e in sorted(bed, key=lambda e: e["t"]):
            if e["ok"]:                                  # Karte nur fuer beobachtbare Ereignisse
                seite_pfad(pdf, e, a.km, a.site)
        seiten_alle_bedeckungen(pdf, alle, a.km, titel, erkl)
    print("geschrieben:", a.out, f"({len(namen)} Kleinplaneten bis {a.grenze} mag, {len(bed)} Bedeckungskandidaten)")


if __name__ == "__main__":
    main()
