#!/usr/bin/env python3
"""
plot_occult.py <OCCULT.csv> --out <PDF> [--site NAME (Standard sprache.ort_name())] [--vmax 7.0]

Liste der beobachtbaren Ereignisse aus occult.c:
  1. Hoehepunkte: Bedeckungen von Planeten und hellen Sternen (bis 3,5 mag) durch den Mond,
     Sternbedeckungen durch Planeten
  2. Enge Begegnungen: Mond und Planeten bei hellen Sternen, Planeten untereinander
  3. alle beobachtbaren Sternbedeckungen durch den Mond bis vmax (monatsweise)
Ein Kontakt gilt als beobachtbar, wenn der Koerper mindestens 5 Grad hoch steht und der Himmel fuer die
Helligkeit des Objekts dunkel genug ist (siehe sicht()); kein Ereignis am Taghimmel.
Zeiten in der Zonenzeit des Standorts (AYEAR_TZ); Standortname aus sprache.ort_name().
"""
import argparse
import csv
import datetime as dt
import pathlib
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent)); import sprache as S  # noqa: E402,E702

UTC = dt.timezone.utc
PLANETEN = {"MERKUR": "Merkur", "VENUS": "Venus", "MARS": "Mars", "JUPITER": "Jupiter", "SATURN": "Saturn",
            "URANUS": "Uranus", "NEPTUN": "Neptun", "PLUTO": "Pluto", "MOND": "Mond"}
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
          "November", "Dezember"]


def parse(s):
    return dt.datetime.fromisoformat(s).replace(tzinfo=UTC)


def lokal(t):
    """UTC -> gesetzliche Zeit der Standortzone (AYEAR_TZ) naiv und Kuerzel"""
    return S.ortszeit(t)


def zonen(jahr):
    """Kuerzel der Zone im Jahr fuer Fusszeilen, z. B. MEZ/MESZ bzw. CET/CEST, ohne Sommerzeit nur eins"""
    jahr = jahr or dt.date.today().year
    so = S.sommerzeit(jahr)
    return S.normalzeit(jahr)[1] + (f"/{so[1]}" if so else "")


def de(v, n=1):
    """Zahl in der aktiven Sprache, ohne negative Null (-0,3 auf 0 Stellen -> 0)"""
    v = round(v, n)
    return S.zahl(v + 0.0 if v != 0 else 0.0, n)


def mag(e):
    """Helligkeit fuer die mag-Spalte; Planeten (ohne Helligkeit in der CSV): –"""
    return de(e["v"], 1) if e["v"] is not None else "–"


def objname(s):
    return S.koerper(s) if s in PLANETEN else s


def sonne_max(v, planet):
    """hoechste Sonnenhoehe, bei der das Objekt am Fernrohr sicher zu sehen ist"""
    if planet or (v is not None and v <= 1.5):
        return -3.0
    if v <= 4.0:
        return -6.0
    return -9.0


def sicht(h, hs, v=None, planet=True, rand="", bel=None):
    """'' = dunkel, 'D' = helle Daemmerung (noch ausreichend fuer das Objekt), None = nicht beobachtbar.
    Vom Standort aus nur, wenn der Koerper mindestens 5 Grad hoch steht und der Himmel fuer die Helligkeit des
    Objekts dunkel genug ist. Schwache Sterne (> 4 mag) nur am dunklen Mondrand; bei fast vollem Mond
    (> 90 %) nur bis 6,5 mag."""
    if h < 5 or hs > sonne_max(v, planet):
        return None
    if not planet and v is not None and v > 4.0:
        if rand == "hell":
            return None
        if bel is not None and bel > 0.9 and v > 6.5:
            return None
    return "" if hs <= -12 else "D"


def lese(pfad):
    bed, nah, welt = [], [], []
    with open(pfad, encoding="utf-8") as f:
        for r in csv.reader(f):
            if not r or r[0] == "ereignis":
                continue
            if r[0] == "bed":
                v = float(r[4]) if r[4] else None
                bed.append(dict(k=r[1], t=parse(r[2]), obj=objname(r[3]), planet=r[3] in PLANETEN, v=v,
                                t1=parse(r[5]), t2=parse(r[6]), h1=float(r[7]), h2=float(r[8]),
                                s1=float(r[9]), s2=float(r[10]), r1=r[11], r2=r[12],
                                pa1=float(r[13]), pa2=float(r[14]), bel=float(r[15]) if r[15] else None))
            elif r[0] == "nah":
                nah.append(dict(k=r[1], t=parse(r[2]), obj=objname(r[3]), planet=r[3] in PLANETEN,
                                v=float(r[4]) if r[4] else None, sep=float(r[5]), h=float(r[6]), hs=float(r[7]),
                                bel=float(r[8]) if r[8] else None,
                                ts=parse(r[9]) if len(r) > 9 and r[9] else None,
                                seps=float(r[10]) if len(r) > 10 and r[10] else None,
                                hsicht=float(r[11]) if len(r) > 11 and r[11] else None,
                                hssicht=float(r[12]) if len(r) > 12 and r[12] else None))
            elif r[0] == "welt":
                welt.append(dict(k=r[1], t=parse(r[2]), obj=objname(r[3]), planet=r[3] in PLANETEN,
                                 v=float(r[4]) if r[4] else None, dgeo=float(r[5]), rad=float(r[6]),
                                 par=float(r[7]), h=float(r[8]), hs=float(r[9]), rand=float(r[10])))
    return bed, nah, welt


def datum(t):
    lt, zone = lokal(t)
    return f"{S.wochentag(lt)} {S.datum(lt, jahr=False)} {lt:%H:%M} {S.zone_name(zone)}"


def himmel(hs):
    """Himmel bei Sonnenhoehe hs, fuer Begruendungen: ueber -0,8 Grad Taghimmel, sonst zu helle Daemmerung"""
    return S.T("Taghimmel", "daylight") if hs > -0.8 else S.T("Dämmerung zu hell", "twilight too bright")


def kiel_txt(e):
    """Bewertung einer Planetenbedeckung am Standort aus den beiden Kontakten (gleiche Regel wie sicht(), auch fuer
    die Kartenseite): beobachtbar, sonst je Kontakt der Grund (Koerper unter 5 Grad bzw. Sonne zu hoch)"""
    v1 = sicht(e["h1"], e["s1"], e["v"], e["planet"], e["r1"], e["bel"])
    v2 = sicht(e["h2"], e["s2"], e["v"], e["planet"], e["r2"], e["bel"])
    o = S.ort_name(kurz=True)
    if v1 is not None or v2 is not None:
        nur = ("" if v1 is not None and v2 is not None else
               S.T(" (nur Eintritt)", " (disappearance only)") if v1 is not None else
               S.T(" (nur Austritt)", " (reappearance only)"))
        return S.T(f"in {o} beobachtbar", f"observable in {o}") + nur + (
            S.T(" (Dämmerung)", " (twilight)") if "D" in (v1, v2) else "")
    p = objname(e["k"])
    smax = sonne_max(e["v"], e["planet"])

    h1, h2, s1, s2 = e["h1"], e["h2"], e["s1"], e["s2"]
    tief1, tief2 = h1 < 5, h2 < 5

    def hell(hs):
        return S.T("am Taghimmel", "in daylight") if hs > -0.8 else S.T("zu hell", "too bright")
    if tief1 and tief2:
        g = (f"{de(h1, 0)}°" if de(h1, 0) == de(h2, 0) else
             S.T(f"Eintritt {de(h1, 0)}°, Austritt {de(h2, 0)}°", f"disapp. {de(h1, 0)}°, reapp. {de(h2, 0)}°"))
        return S.T(f"in {o}, aber {p} zu tief ({g})", f"in {o}, but {p} too low ({g})")
    if not tief1 and not tief2:
        g = (f"{de(s1, 0)}°" if de(s1, 0) == de(s2, 0) else f"{de(s1, 0)}°/{de(s2, 0)}°")
        w = himmel(min(s1, s2))
        return S.T(f"in {o}, aber {w} (Sonne {g}, nötig ≤\u00a0{de(smax, 0)}°)",
                   f"in {o}, but {w} (Sun {g}, needs ≤\u00a0{de(smax, 0)}°)")
    hs, ht = (s1, h2) if tief2 else (s2, h1)
    ein = S.T("Eintritt", "disapp.")
    aus = S.T("Austritt", "reapp.")
    a_hell, a_tief = (ein, aus) if tief2 else (aus, ein)
    return S.T(f"in {o}, aber {a_hell} {hell(hs)} (Sonne {de(hs, 0)}°, nötig ≤\u00a0{de(smax, 0)}°), {a_tief} {p} zu tief ({de(ht, 0)}°)",
               f"in {o}, but {a_hell} {hell(hs)} (Sun {de(hs, 0)}°, needs ≤\u00a0{de(smax, 0)}°), {a_tief} {p} too low ({de(ht, 0)}°)")


def planeten_tabelle(bed, welt):
    """alle Bedeckungen durch Planeten, egal ob am Standort sichtbar: bed-Zeilen und welt-Zeilen"""
    z = []
    o = S.ort_name(kurz=True)
    for e in bed:
        if e["k"] == "MOND":
            continue
        kiel = kiel_txt(e)
        dauer = (e["t2"] - e["t1"]).total_seconds() / 60
        z.append((e["t"], [datum(e["t"]), objname(e["k"]), e["obj"], mag(e),
                           f"{de(dauer, 0)} min in {o}", kiel]))
    for w in welt:
        frei = w["rand"]
        kiel = S.T(f"nur anderswo ({o}: {de(frei, 1)}\" vorbei; {objname(w['k'])} {de(w['h'], 0)}°, "
                   f"Sonne {de(w['hs'], 0)}°)",
                   f"elsewhere only ({o}: misses by {de(frei, 1)}\"; {objname(w['k'])} {de(w['h'], 0)}°, "
                   f"Sun {de(w['hs'], 0)}°)")
        z.append((w["t"], [datum(w["t"]), objname(w["k"]), w["obj"], mag(w),
                           f"{de(w['dgeo'], 1)}\" < {de(w['rad'], 1)}\" + {de(w['par'], 1)}\"",
                           kiel]))
    return [r for _, r in sorted(z, key=lambda x: x[0])]


def kontakt_txt(t, h, hs, rand, vis, tag=None):
    """Kontakt als Text; liegt er auf einem anderen Ortsdatum als die Zeile (tag), steht das Datum davor"""
    if vis is None:
        return "–"
    lt = lokal(t)[0]
    z = (f"{S.datum(lt, jahr=False)} " if tag is not None and lt.date() != tag else "") + f"{lt:%H:%M:%S}"
    rand = {"hell": S.T("hell", "bright"), "dunkel": S.T("dunkel", "dark")}.get(rand, rand)
    return z + (f" {rand}" if rand else "") + f" {de(h, 0)}°" + {"": "", "D": S.T(" (D)", " (T)")}[vis]


def tabelle(pdf, titel, kopf, zeilen, breiten, fuss, pro_seite=38):
    if not zeilen:
        zeilen = [[S.T("keine", "none")] + [""] * (len(kopf) - 1)]
    for i in range(0, len(zeilen), pro_seite):
        fig = plt.figure(figsize=(11.7, 16.5))
        fig.suptitle(titel + (f" ({i // pro_seite + 1})" if len(zeilen) > pro_seite else ""), fontsize=14, y=0.975)
        ax = fig.add_axes([0.04, 0.05, 0.92, 0.9])
        ax.axis("off")
        teil = zeilen[i:i + pro_seite]
        tb = ax.table(cellText=teil, colLabels=kopf, colWidths=breiten, loc="upper center", cellLoc="left")
        tb.auto_set_font_size(False)
        tb.set_fontsize(8)
        tb.scale(1, 1.55)
        for (r, c), cell in tb.get_celld().items():
            cell.set_edgecolor("#cccccc")
            cell.PAD = 0.1 * min(1.0, 0.08 / breiten[c])     # Innenabstand absolut etwa gleich, nicht je Spaltenbreite
            if r == 0:
                cell.set_facecolor("#e8ecf4")
                cell.set_text_props(weight="bold")
        fig.text(0.04, 0.015, "\n".join(textwrap.fill(x, 185) for x in fuss.split("\n")), fontsize=7.5,
                 color="#555555", va="bottom")
        pdf.savefig(fig)
        plt.close(fig)


def bed_zeile(e):
    """Tabellenzeile; Datum, Wochentag und Zone gehoeren zum ersten angezeigten (beobachtbaren) Kontakt in
    Ortszeit, nicht zur Mitte. Rueckgabe: Zeile, (v1, v2), Zeitpunkt fuer die Sortierung"""
    v1 = sicht(e["h1"], e["s1"], e["v"], e["planet"], e["r1"], e["bel"])
    v2 = sicht(e["h2"], e["s2"], e["v"], e["planet"], e["r2"], e["bel"])
    t = e["t1"] if v1 is not None or v2 is None else e["t2"]
    lt, zone = lokal(t)
    return [f"{S.wochentag(lt)} {S.datum(lt, jahr=False)} {S.zone_name(zone)}",
            objname(e["k"]), e["obj"], mag(e),
            kontakt_txt(e["t1"], e["h1"], e["s1"], e["r1"], v1, lt.date()),
            kontakt_txt(e["t2"], e["h2"], e["s2"], e["r2"], v2, lt.date()),
            f"{de(100 * e['bel'], 0)} %" if e["bel"] is not None else ""], (v1, v2), t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--out", required=True)
    ap.add_argument("--site", default=None, help="Standortname (Standard sprache.ort_name())")
    ap.add_argument("--vmax", type=float, default=7.0)
    ap.add_argument("--lang", choices=["de", "en"], default=None)
    ap.add_argument("--km", type=float, default=300.0, help="Umkreis fuer die Karten der Planetenbedeckungen")
    ap.add_argument("--ne", default=None, help="Natural-Earth-Ordner (Kuesten, Grenzen) fuer die Karten")
    a = ap.parse_args()
    S.setze(a.lang)
    a.site = a.site or S.ort_name()
    o = S.ort_name(kurz=True)
    bed, nah, welt = lese(a.csv)
    jahr = bed[0]["t"].year if bed else ""
    zz = zonen(jahr)
    fuss = S.T(f"{a.site}, Zeiten {zz}. Kontakt: Uhrzeit, Mondrand (hell/dunkel), Höhe des Körpers. "
               "Beobachtbar nur, wenn der Körper mindestens 5° hoch steht und die Sonne tief genug ist: Planeten und "
               "Sterne bis 1,5 mag −3°, bis 4 mag −6°, schwächere −9°; schwächere als 4 mag nur am dunklen Rand, "
               f"bei über 90 % Mondbeleuchtung nur bis 6,5 mag. (D) = Sonne noch über −12°. – = von {o} aus nicht "
               "beobachtbar. Datum und Zone gelten für den ersten angezeigten Kontakt; ein Kontakt am Folgetag trägt sein Datum. "
               "Dunkler Rand nur, wenn der unbeleuchtete Randstreifen breiter als 5 % des Mondradius ist (fast Vollmond: hell). "
               "Rechnung: NAIF SPICE DE442, Hipparcos (Mond bis 8,5 mag), Tycho-2; Standort in ITRF93.",
               f"{a.site}, times {zz}. Contact: time, lunar limb (bright/dark), altitude of the body. "
               "Observable only if the body is at least 5° high and the Sun is low enough: planets and "
               "stars to 1.5 mag −3°, to 4 mag −6°, fainter −9°; fainter than 4 mag only at the dark limb, "
               "above 90 % lunar illumination only to 6.5 mag. (T) = Sun still above −12° (twilight). – = not "
               f"observable from {o}. Date and zone refer to the first contact shown; a contact on the next day carries its date. "
               "Dark limb only if the unlit strip at the limb is wider than 5 % of the lunar radius (near full Moon: bright). "
               "Computation: NAIF SPICE DE442, Hipparcos (Moon to 8.5 mag), Tycho-2; site in ITRF93.")
    kopf = S.T(["Datum", "Körper", "Objekt", "mag", "Eintritt", "Austritt", "Mond"],
               ["Date", "Body", "Object", "mag", "Disappearance", "Reappearance", "Moon"])
    breiten = [0.13, 0.08, 0.24, 0.05, 0.2, 0.2, 0.07]

    hoehe, alle = [], []
    zeilen = sorted((bed_zeile(e) + (e,) for e in bed), key=lambda x: x[2])    # nach dem angezeigten Kontakt
    for z, (v1, v2), _, e in zeilen:
        if v1 is None and v2 is None:
            continue
        if e["k"] != "MOND" or e["planet"] or (e["v"] is not None and e["v"] <= 3.5):
            hoehe.append(z)
        if e["k"] == "MOND" and not e["planet"] and e["v"] is not None and e["v"] <= a.vmax:
            alle.append(z)

    nz = []
    for e in sorted(nah, key=lambda x: x["t"]):
        # nur, was vom Standort aus zu sehen ist: bester beobachtbarer Zeitpunkt nahe dem Minimum (aus occult.c)
        if e.get("ts") is None:
            continue
        # zum beobachtbaren Zeitpunkt muss es noch eine enge Begegnung sein
        grenze = (3.0 if e["planet"] else 2.0) if e["k"] == "MOND" else (2.0 if e["planet"] else 1.0)
        if e["seps"] > grenze:
            continue
        lm, zm = lokal(e["t"])
        nz.append([datum(e["ts"]),
                   objname(e["k"]), e["obj"], mag(e),
                   f"{de(e['seps'], 2)}°", f"{de(e['hsicht'], 0)}°", f"{de(e['hssicht'], 0)}°",
                   f"{de(e['sep'], 2)}° {S.T('am', 'on')} {S.datum(lm, jahr=False)} {lm:%H:%M}"])

    with PdfPages(a.out) as pdf:
        tabelle(pdf, S.T(f"Bedeckungen {jahr}: Planeten, helle Sterne bis 3,5 mag, Bedeckungen durch Planeten",
                         f"Occultations {jahr}: planets, bright stars to 3.5 mag, occultations by planets"),
                kopf, hoehe, breiten, fuss)
        tabelle(pdf, S.T(f"Enge Begegnungen {jahr} (topozentrisch, kleinster Abstand der Mittelpunkte)",
                         f"Close conjunctions {jahr} (topocentric, minimum separation of centres)"),
                S.T(["beste Sicht", "Körper", "Objekt", "mag", "Abstand", "Höhe", "Sonne",
                     "kleinster Abstand (ggf. am Tag)"],
                    ["best view", "Body", "Object", "mag", "Sep.", "Alt.", "Sun",
                     "minimum separation (maybe by day)"]),
                nz, [0.16, 0.08, 0.22, 0.05, 0.08, 0.06, 0.06, 0.25],
                S.T(f"{a.site}. Mond bei Sternen bis 3 mag unter 1,5°, Mond–Planet unter 3°, Planet bei Sternen bis "
                    "3,5 mag unter 1°, Planeten untereinander unter 2°. Beste Sicht: Körper über 5°, Sonne unter −3° (Planeten, Sterne bis 1,5 mag) bzw. −6°; Mond ±6 h, Planeten ±36 h um das Minimum.",
                    f"{a.site}. Moon near stars to 3 mag within 1.5°, Moon–planet within 3°, planet near stars to "
                    "3.5 mag within 1°, planet–planet within 2°. Best view: body above 5°, Sun below −3° (planets, stars to 1.5 mag) or −6°; Moon ±6 h, planets ±36 h around the minimum."))
        tabelle(pdf, S.T(f"Alle Bedeckungen durch Planeten {jahr}, irgendwo auf der Erde",
                         f"All occultations by planets {jahr}, anywhere on Earth"),
                S.T(["Mitte", "Planet", "Objekt", "mag", "Dauer / Abstand geoz.", o],
                    ["Mid-event", "Planet", "Object", "mag", "Duration / geoc. sep.", o]),
                planeten_tabelle(bed, welt), [0.14, 0.07, 0.15, 0.04, 0.16, 0.44],
                S.T("Vollständige Liste aller Sterne der Liste (Hipparcos und Tycho-2 bis 9 mag, |β| ≤ 18°) und Planeten, die "
                    "ein Planet irgendwo auf der Erde bedeckt (geozentrischer Abstand < Planetenradius + "
                    f"Horizontalparallaxe), auch am Tag. Mitte: in {o} bzw. geozentrisch, {zz}. Abstand geoz.: "
                    f"kleinster geozentrischer Abstand < Planetenradius + Parallaxe. {o}: wie weit der Stern in {o} am "
                    "Planetenrand vorbeigeht, Höhe des Planeten und der Sonne.",
                    "Complete list of all stars in the catalogue (Hipparcos and Tycho-2 to 9 mag, |β| ≤ 18°) and planets "
                    "occulted by a planet anywhere on Earth (geocentric separation < planet radius + "
                    f"horizontal parallax), daytime included. Mid-event: in {o} or geocentric, {zz}. Geoc. sep.: "
                    f"minimum geocentric separation < planet radius + parallax. {o}: how far the star passes the "
                    f"planet's limb as seen from {o}, altitude of planet and Sun."))
        tabelle(pdf, S.T(f"Sternbedeckungen durch den Mond {jahr} bis {de(a.vmax, 1)} mag, beobachtbar",
                         f"Lunar occultations of stars {jahr} to {de(a.vmax, 1)} mag, observable"),
                kopf, alle, breiten, fuss, pro_seite=48)
        from occult_karten import seiten_karten     # je Planetenbedeckung eine Karte (Zone auf der Erde)
        nk = len(seiten_karten(pdf, a.csv, a.km, a.site, a.ne))
    print(S.T(f"geschrieben: {a.out}  Höhepunkte {len(hoehe)}, Begegnungen {len(nz)}, Mondbedeckungen {len(alle)}, Karten {nk}",
              f"written: {a.out}  highlights {len(hoehe)}, conjunctions {len(nz)}, lunar occultations {len(alle)}, maps {nk}"))


if __name__ == "__main__":
    main()
