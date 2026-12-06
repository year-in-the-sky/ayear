#!/usr/bin/env python3
"""
plot_comets.py <COMETS.csv> --out <PDF> [--ort KIELSTW] [--site "STW Kiel"] [--grenze 10]

Kometen aus comets.c, nur Naechte, in denen der Komet vom Standort aus bei Sonne <= -12 Grad mindestens 10 Grad hoch
steht und heller als die Grenzhelligkeit ist.
  je Komet bis --grenze mag eine Seite: Helligkeit, Sichtbarkeit vom Standort (beste Hoehe je Nacht, Abend/Morgen),
  Eckdaten und, wenn die Bahn klein genug ist, eine Aufsuchkarte (tools/himmel, Daten in $HIMMEL_DATEN)
Standort (Name, Kurzname, Zeitzone) aus der Umgebung AYEAR_TZ/AYEAR_ORT_* (build/run_ort.sh), sonst --ort aus der
Ortsliste data/orte.json (tools/orte.py), Standard deren Standardort;
--site ersetzt nur den angezeigten Namen. Die CSV muss fuer denselben Standort gerechnet sein.
Helligkeiten nach MPC-Formel, bei Kometen oft um mehrere Groessenklassen falsch.
"""
import argparse
import csv
import datetime as dt
import os
import pathlib
import subprocess
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import sprache as S  # noqa: E402
import orte  # noqa: E402

FARBEN = ["#1f2f8f", "#c00000", "#e08000", "#2a7f3a", "#7a3fa0", "#555555"]


def de(v, n=1):
    """Zahl mit Dezimalkomma (de) bzw. Dezimalpunkt (en)"""
    return S.zahl(v, n)


def datumsachse():
    """Achsenformat fuer Tagesdaten: 05.08. (de) bzw. 5 Aug (en)"""
    if S.en():
        return FuncFormatter(lambda x, _: S.datum(mdates.num2date(x), False))
    return mdates.DateFormatter("%d.%m.")


def zeitachse(axis, d0, d1):
    """Datumsachse ohne Ueberlappung: bis 120 Tage Montage (05.08. bzw. 5 Aug), sonst Monatsanfaenge mit
    kurzem Monatsnamen in der aktiven Sprache"""
    tage = (d1 - d0).days
    if tage < 120:
        axis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO, interval=1 if tage < 70 else 2))
        axis.set_major_formatter(datumsachse())
    else:
        axis.set_major_locator(mdates.MonthLocator())
        axis.set_major_formatter(FuncFormatter(lambda x, _: S.monat_kurz(mdates.num2date(x).month)))


def magformat(v, _=None):
    """Achsenbeschriftung fuer Helligkeiten mit Dezimalkomma (de)"""
    return de(v, 0) if abs(v - round(v)) < 1e-6 else de(v, 1)


def lese(pfad):
    k, bahn = {}, {}
    with open(pfad, encoding="utf-8") as f:
        for r in csv.reader(f):
            if not r or r[0] == "ereignis":
                continue
            if r[0] == "komet":
                k.setdefault(r[1], []).append(dict(
                    d=dt.date.fromisoformat(r[2]), m=float(r[3]), r=float(r[4]), delta=float(r[5]),
                    el=float(r[6]), h=float(r[7]), t=dt.datetime.fromisoformat(r[8]),
                    ra=float(r[9]), dec=float(r[10])))
            elif r[0] == "bahn":
                bahn[r[1]] = dict(q=float(r[3]), e=float(r[4]), i=float(r[5]), T=r[6], H=r[7], n=r[8])
    return k, bahn


def setze_ort(kennung=None):
    """Standort fuer diesen Lauf: Vorrang hat die Umgebung (build/run_ort.sh bzw. "orte.py ORT --sh" setzen AYEAR_TZ,
    AYEAR_ORT_NAME[_EN], AYEAR_ORT_LANG/KURZ/REGION[_EN], AYEAR_ORT_KARTE, AYEAR_ORT_LAT/LON/H); fehlt sie, kommt
    der Ort aus der Ortsliste (kennung bzw. deren Standardort) und wird mit orte.umgebung in die Umgebung geschrieben,
    damit sprache.py (ort_name, ortszeit, ort_region) ihn sieht. Gibt (Laenge, Breite) zurueck."""
    if os.environ.get("AYEAR_ORT_LAT") and os.environ.get("AYEAR_ORT_LON"):
        if kennung and os.environ.get("AYEAR_ORT_ID") and kennung.upper() != os.environ["AYEAR_ORT_ID"].upper():
            print(f"Hinweis: --ort {kennung} ignoriert, die Umgebung gibt {os.environ['AYEAR_ORT_ID']} vor",
                  file=sys.stderr)
        return pos()
    os.environ.update({k: str(v) for k, v in orte.umgebung(orte.ort(kennung)).items()})
    return pos()


def pos():
    """(Laenge, Breite) des Standorts aus AYEAR_ORT_LON/LAT, sonst Standardort der Ortsliste"""
    if os.environ.get("AYEAR_ORT_LAT") and os.environ.get("AYEAR_ORT_LON"):
        return float(os.environ["AYEAR_ORT_LON"]), float(os.environ["AYEAR_ORT_LAT"])
    o = orte.ort(None)
    return o["lon"], o["lat"]


def ort_name(kurz=False):
    """Name (z. B. "STW Kiel") bzw. Kurzname (z. B. "Kiel" fuer "von Kiel aus") in der aktiven Sprache (sprache.py)"""
    return S.ort_name(kurz)


def zonen(jahr, tz=None):
    """Zonenkuerzel des Standorts in einem Jahr, Normalzeit zuerst: MEZ/MESZ (CET/CEST), EST/EDT, AEST, UTC+5,5"""
    so = S.sommerzeit(jahr, tz)
    return S.normalzeit(jahr, tz)[1] + (f"/{so[1]}" if so else "")


def bahnkarte(name, z, quelle=None):
    """Aufsuchkarte der Bahn (himmel.karten, Vektorgrafik direkt in die PDF-Seite): gibt eine Funktion zurueck,
    die die Karte in eine Achse zeichnet. z: Orte zur besten Hoehe je Nacht (ra in h, dec in Grad, J2000).
    Datumsmarken mit Helligkeit, hoechstens ~12; ueberlappende laesst die Beschriftung weg."""
    from himmel import karten
    if quelle is None:
        quelle = S.T("Bahnelemente MPC/JPL Horizons, NAIF SPICE · Hipparcos, IAU, Figuren d3-celestial · himmel",
                     "Orbital elements MPC/JPL Horizons, NAIF SPICE · Hipparcos, IAU, figures d3-celestial · himmel")
    titel = (f"{name}: {S.T('Bahn', 'Path')} {S.datum(z[0]['d'], False)}–{S.datum(z[-1]['d'])}\n"
             f"({S.T('Position zur besten Höhe der Nacht', 'position at best altitude of the night')})")
    schr = max(1, len(z) // 12)
    marken = [(i, f"{S.datum(z[i]['d'], False)} {de(z[i]['m'])} mag") for i in range(0, len(z), schr)]
    if marken[-1][0] != len(z) - 1:
        marken.append((len(z) - 1, f"{S.datum(z[-1]['d'], False)} {de(z[-1]['m'])} mag"))

    def zeichne(ax):
        karten.aufsuchkarte(ax, [x["ra"] * 15.0 for x in z], [x["dec"] for x in z], [x["t"] for x in z],
                            titel=titel, marken=marken, quelle=quelle)
    return zeichne


def karte_zeichnen(fig, rect, karte):
    """Bahnkarte in die Seite: Zeichenfunktion aus bahnkarte()"""
    a3 = fig.add_axes(rect)
    karte(a3)


def lese_quellen(pfad):
    """name -> (quelle, perihel) aus fetch_comets.py"""
    q = {}
    if pfad and pathlib.Path(pfad).exists():
        with open(pfad, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                q[r["name"]] = (r["quelle"], r["perihel"])
    return q


def fusszeile(fig, verworfen=0):
    """Quellenangabe und Bahnrechnung (de/en)"""
    t = S.T("Bahnelemente: Minor Planet Center (CometEls.txt), Zweikörperbahn mit NAIF SPICE; periodische Kometen, "
            "deren MPC-Elemente zu einer früheren oder späteren Erscheinung gehören, mit oskulierenden Elementen zur "
            "Jahresmitte von JPL Horizons (numerisch integriert mit Planetenstörungen). Erloschene Kometen (D) und "
            "Bruchstücke neben dem Hauptkern fehlen.",
            "Orbital elements: Minor Planet Center (CometEls.txt), two-body orbit with NAIF SPICE; periodic comets whose "
            "MPC elements belong to an earlier or later apparition use osculating elements for mid-year from JPL "
            "Horizons (numerically integrated with planetary perturbations). Defunct comets (D) and fragments next to "
            "the main nucleus are omitted.")
    if verworfen:
        t += S.T(f" {verworfen} periodische Kometen ohne Horizons-Bahn sind weggelassen.",
                 f" {verworfen} periodic comets without a Horizons orbit are omitted.")
    t += S.T(" Helligkeit m = H + 5 lg Δ + 2,5 n lg r; Kometen weichen davon oft um mehrere Größenklassen ab.",
             " Magnitude m = H + 5 log Δ + 2.5 n log r; comets often deviate from it by several magnitudes.")
    import textwrap
    fig.text(0.06, 0.05, "\n".join(textwrap.wrap(t, int(230 * fig.get_figwidth() / 16.5))), fontsize=8, color="#555555", va="top")


def seite_komet(pdf, n, z, bb, site, jahr, grenze, karte=None, quelle=None, verworfen=0):
    """eine Seite je Komet: oben Helligkeit, unten Sichtbarkeit vom Standort (beste Hoehe je Nacht, Abend/Morgen),
    rechts die Eckdaten; optional die Bahnkarte (himmel) unten rechts"""
    z = [x for x in z if x["m"] <= grenze]
    fig = plt.figure(figsize=(16.5, 11.7))
    b = min(z, key=lambda x: x["m"])
    zr = f"{S.datum(z[0]['d'], False)} – {S.datum(z[-1]['d'], False)}"
    fig.suptitle(S.T(f"{n}: {jahr} von {site} aus sichtbar ({zr}), "
                     f"am hellsten {de(b['m'])} mag am {S.datum(b['d'], False)}",
                     f"{n}: visible from {site} in {jahr} ({zr}), "
                     f"brightest {de(b['m'])} mag on {S.datum(b['d'], False)}"), fontsize=15, y=0.96)
    d0 = min(x["d"] for x in z) - dt.timedelta(days=5)
    d1 = max(x["d"] for x in z) + dt.timedelta(days=5)

    def segmente(werte):
        seg = [[werte[0]]]
        for a, c in zip(werte, werte[1:]):
            if (c["d"] - a["d"]).days > 1:
                seg.append([])
            seg[-1].append(c)
        return seg

    ax = fig.add_axes([0.08, 0.55, 0.54, 0.34])
    for s in segmente(z):
        ax.plot([x["d"] for x in s], [x["m"] for x in s], color="#1f2f8f", lw=2.2)
    unten = max(10.2, max(x["m"] for x in z) + 0.2)
    oben = min(5.6, min(x["m"] for x in z) - 0.3)
    ax.set_ylim(unten, oben)
    ax.set_ylabel(S.T("Gesamthelligkeit [mag] (Vorhersage)", "total magnitude [mag] (predicted)"))
    for g, txt in ((6, S.T("freiäugig an dunklem Ort", "naked eye at a dark site")),
                   (9, S.T("Fernglas", "binoculars"))):
        ax.axhline(g, color="#999999", lw=0.8, ls=":")
        ax.text(0.01, g - 0.05, txt, ha="left", va="bottom", fontsize=8, color="#666666",
                transform=ax.get_yaxis_transform())
    ax.set_xlim(d0, d1)
    ax.grid(True, alpha=0.3)
    ax.set_title(S.T("Helligkeit in den Nächten, in denen er zu sehen ist",
                     "Magnitude on the nights it is visible"), fontsize=10)

    a2 = fig.add_axes([0.08, 0.1, 0.54, 0.36], sharex=ax)
    abend = [x for x in z if S.ortszeit(x["t"])[0].hour >= 12]
    morgen = [x for x in z if x not in abend]
    if abend:
        a2.bar([x["d"] for x in abend], [x["h"] for x in abend], width=0.85, color="#e08000",
           label=S.T("Abendhimmel", "evening sky"))
    if morgen:
        a2.bar([x["d"] for x in morgen], [x["h"] for x in morgen], width=0.85, color="#1f2f8f",
           label=S.T("Morgenhimmel", "morning sky"))
    a2.set_ylabel(S.T(f"beste Höhe in {site} [°]\n(Sonne ≤ −12°)", f"best altitude at {site} [°]\n(Sun ≤ −12°)"))
    a2.set_ylim(0, min(90, max(30, max(x["h"] for x in z) * 1.3 + 14)))   # Platz fuer Uhrzeiten und Legende
    a2.axhline(10, color="#999999", lw=0.8, ls=":")
    a2.grid(True, alpha=0.3)
    a2.legend(fontsize=8.5, loc="upper right", ncol=2)
    zeitachse(a2.xaxis, d0, d1)
    ax.yaxis.set_major_formatter(FuncFormatter(magformat))
    ax.tick_params(labelbottom=True)                                  # Datum auch unter der Helligkeitskurve
    # Uhrzeit der besten Hoehe an einigen Balken
    jeder = max(1, len(z) // 10)
    for x in z[::jeder]:
        lt, _ = S.ortszeit(x["t"])
        a2.text(x["d"], x["h"] + 0.6, f"{lt:%H:%M}", ha="center", va="bottom",
                fontsize=7, rotation=90)
    kurz, zr = ort_name(kurz=True), zonen(jahr)
    a2.set_title(S.T(f"Sichtbarkeit von {kurz}: beste Höhe je Nacht und Uhrzeit ({zr})",
                     f"Visibility from {kurz}: best altitude per night and time ({zr})"), fontsize=10)

    lt, zn = S.ortszeit(b["t"])
    ae = S.T("AE", "au")
    txt = [S.T(f"am hellsten: {S.datum(b['d'])}, {de(b['m'])} mag", f"brightest: {S.datum(b['d'])}, {de(b['m'])} mag"),
           S.T(f"   dann um {lt:%H:%M} {zn} {de(b['h'], 0)}° hoch",
               f"   then at {lt:%H:%M} {zn}, {de(b['h'], 0)}° high"),
           S.T(f"   Abstand zur Sonne {de(b['el'], 0)}°", f"   elongation {de(b['el'], 0)}°"),
           S.T(f"   Sonne–Komet {de(b['r'], 2)} AE, Erde–Komet {de(b['delta'], 2)} AE",
               f"   Sun–comet {de(b['r'], 2)} au, Earth–comet {de(b['delta'], 2)} au"),
           S.T(f"sichtbar (≤ {de(grenze, 0)} mag, ≥ 10° bei Sonne ≤ −12°): {len(z)} Nächte",
               f"visible (≤ {de(grenze, 0)} mag, ≥ 10° with Sun ≤ −12°): {len(z)} nights"),
           f"{S.T('Perihel', 'Perihelion')} {S.datum(dt.date.fromisoformat(bb['T'][:10])) if bb.get('T') else ''}, "
           f"q = {de(bb.get('q', 0), 3)} {ae}, e = {de(bb.get('e', 0), 3)}"]
    if quelle and quelle[0] == "horizons":
        txt.append(S.T("   (Bahn dieser Erscheinung: JPL Horizons, mit Störungen)",
                       "   (orbit of this apparition: JPL Horizons, perturbed)"))
    fig.text(0.66, 0.87, "\n".join(txt), fontsize=10.5, va="top", linespacing=1.6)
    if not karte:
        fig.text(0.66, 0.35, S.T("Keine Sternkarte: die Bahn am Himmel ist für eine\nlesbare Karte zu lang (über 30°).",
                                 "No star chart: the path across the sky is too long\nfor a readable chart (over 30°)."),
                 fontsize=9.5, color="#555555", va="top")
    if karte:
        karte_zeichnen(fig, [0.655, 0.13, 0.32, 0.43], karte)
    fusszeile(fig, verworfen)
    pdf.savefig(fig)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--out", required=True)
    ap.add_argument("--ort", default=None, help="Standort-ID aus data/orte.json (Standard: deren Standardort)")
    ap.add_argument("--site", default=None, help="angezeigter Standortname (Standard: Name aus der Ortsliste)")
    ap.add_argument("--grenze", type=float, default=10.0, help="nur Kometen bis zu dieser Helligkeit")
    ap.add_argument("--lang", choices=["de", "en"], default=None, help="Sprache (Standard: AYEAR_LANG oder de)")
    ap.add_argument("--quellen", default=None, help="Bahnquellen aus fetch_comets.py (name,quelle,perihel)")
    ap.add_argument("--jahr", type=int, default=None,
                    help="Jahr fuer Titel und Hinweis (Standard: aus der CSV; bei leerer CSV sonst das laufende Jahr)")
    a = ap.parse_args()
    S.setze(a.lang)
    try:
        setze_ort(a.ort)
    except KeyError as f:
        sys.exit(f"plot_comets.py: {f.args[0]}")
    a.lauf = a.site or S.ort_name(lang=True)     # Fliesstext: langer Name; Titel und Achsen: Titelname
    a.site = a.site or ort_name()
    k, bahn = lese(a.csv)
    qu = lese_quellen(a.quellen)
    verworfen = sum(1 for v in qu.values() if v[0] == "verworfen")
    import re
    k = {n: v for n, v in k.items() if not re.match(r"^(\d+D[-/]|D/)", n)}     # erloschene Kometen nie zeigen
    jahr = a.jahr or (min(x["d"] for z in k.values() for x in z).year if k else dt.date.today().year)
    ordner = pathlib.Path(a.out).resolve().parent / "kometen"
    ordner.mkdir(exist_ok=True)
    # nur Kometen, die in einer sichtbaren Nacht die Grenzhelligkeit erreichen; je Komet eine Seite
    namen = [n for n in sorted(k, key=lambda n: min(x["m"] for x in k[n]))
             if min(x["m"] for x in k[n]) <= a.grenze]
    with PdfPages(a.out) as pdf0:
        pdf = S.MitVorbehalt(pdf0, S.vorbehalt(jahr, "kometen"))
        if not namen:                            # keine Seite waere ein leeres PDF: Hinweisseite
            fig = plt.figure(figsize=(11.69, 8.27))
            fig.text(0.5, 0.6, S.T(f"Kometen {jahr} von {a.site} aus", f"Comets {jahr} from {a.site}"),
                     ha="center", fontsize=18)
            fig.text(0.5, 0.48, S.T(f"Kein heute bekannter Komet wird {jahr} von {a.lauf} aus heller als "
                                    f"{de(a.grenze, 0)} mag.",
                                    f"No comet known today becomes brighter than {de(a.grenze, 0)} mag "
                                    f"from {a.lauf} in {jahr}."), ha="center", fontsize=12)
            fig.text(0.5, 0.42, S.T("Neu entdeckte Kometen können jederzeit dazukommen.",
                                    "Newly discovered comets may appear at any time."),
                     ha="center", fontsize=11, color="#555555")
            fusszeile(fig, verworfen)
            pdf.savefig(fig)
            plt.close(fig)
        for n in namen:
            karte = None
            z = [x for x in k[n] if x["m"] <= a.grenze]
            if kompakt(z):
                karte = bahnkarte(n, z)
            seite_komet(pdf, n, k[n], bahn.get(n, {}), a.site, jahr, a.grenze, karte, qu.get(n), verworfen)
    print("geschrieben:", a.out, f"({len(namen)} Kometen bis {a.grenze} mag)")


def kompakt(z, max_grad=30.0):
    """Bahnkarte nur, wenn die Bahn klein genug ist, um auf der Karte lesbar zu bleiben"""
    import math
    dec0 = sum(x["dec"] for x in z) / len(z)
    ras = [x["ra"] for x in z]
    w = (max(ras) - min(ras)) * 15 * math.cos(math.radians(dec0))
    h = max(x["dec"] for x in z) - min(x["dec"] for x in z)
    return max(w, h) <= max_grad


if __name__ == "__main__":
    main()
