#!/usr/bin/env python3
"""
plot_moon.py - Jahreschart Mondphase und Winkeldurchmesser aus der CSV von moon.c.

  oben:   Mondkalender 12 Monate x 31 Tage; Scheibe mit Phase zur Abendstunde,
          Groesse proportional zum Winkeldurchmesser; Hauptphasen mit Uhrzeit (Ortszeit),
          P/A = Perigaeum/Apogaeum, Ring = groesster (rot) / kleinster (blau) Vollmond
  unten:  Winkeldurchmesser in Bogenminuten (geozentrisch und vom Standort),
          Perigaeum/Apogaeum beschriftet, Vollmond/Neumond markiert

Aufruf: plot_moon.py <csv> --year 2027 --out MOON_2027.pdf [--site NAME]
"""
import argparse
import csv
import datetime as dt
import math
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib import patheffects
from matplotlib.patches import Polygon

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent)); import sprache as S  # noqa: E402,E702

UTC = dt.timezone.utc
NORMAL = dt.timedelta(hours=1)  # Normalzeit der Zone, wird in main() aus S.normalzeit gesetzt

HINTERGRUND = "#0f1626"
DUNKEL = "#353c4c"
HELL = "#f4e7a6"
SYMBOL = {"neumond": "●", "erstes_viertel": "◐", "vollmond": "○", "letztes_viertel": "◑"}
NAME = {"neumond": ("Neumond", "New Moon"), "erstes_viertel": ("Erstes Viertel", "First Quarter"),
        "vollmond": ("Vollmond", "Full Moon"), "letztes_viertel": ("Letztes Viertel", "Last Quarter")}


def parse(s):
    return dt.datetime.fromisoformat(s.replace("Z", "")).replace(tzinfo=UTC)


def lokal(t):
    """Normalzeit ohne Sprung (Kalenderraster, Kurve)"""
    return (t + NORMAL).replace(tzinfo=None)


def oz(t):
    """gesetzliche Zeit (mit Sommerzeit) fuer Beschriftungen, auf die Minute gerundet (wie die Webseite)"""
    return S.ortszeit(t + dt.timedelta(seconds=30))[0]


def oz_text(t, datum=True):
    l, z = S.ortszeit(t + dt.timedelta(seconds=30))
    return (f"{S.datum(l, jahr=False)} " if datum else "") + f"{l:%H:%M} {z}"


def lese(pfad):
    tage, serie, phasen, apsiden = [], [], [], []
    with open(pfad, newline="") as f:
        for r in csv.DictReader(f):
            e, t = r["ereignis"], parse(r["utc"])
            if e == "tag":
                tage.append((t, float(r["wert1"]), float(r["wert2"]), r["wert3"] == "1",
                             float(r["wert4"])))
            elif e == "serie":
                serie.append((t, float(r["wert1"]), float(r["wert2"])))
            elif e == "phase":
                phasen.append((r["art"], t))
            elif e == "apsis":
                apsiden.append((r["art"], t, float(r["wert1"]), float(r["wert2"])))
    return tage, serie, sorted(phasen, key=lambda p: p[1]), sorted(apsiden, key=lambda p: p[1])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("csv")
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--site", default=None, help="Standard S.ort_name()")
    p.add_argument("--evening", default=None, help="Standard 22:00 Normalzeit der Zone")
    p.add_argument("--title", default=None)
    p.add_argument("--lang", choices=["de", "en"], default=None)
    a = p.parse_args()
    S.setze(a.lang)
    global NORMAL
    year = a.year
    NORMAL, nz = S.normalzeit(year)
    sz = S.sommerzeit(year)
    zonen = f"{nz}/{sz[1]}" if sz else nz  # Kiel: MEZ/MESZ bzw. CET/CEST
    if a.site is None:
        a.site = S.ort_name()
    if a.evening is None:
        a.evening = f"22:00 {nz}"
    tage, serie, phasen, apsiden = lese(a.csv)

    fig = plt.figure(figsize=(16.5, 11.7))
    ax = fig.add_axes([0.05, 0.36, 0.92, 0.56])
    ax2 = fig.add_axes([0.05, 0.07, 0.92, 0.22])

    # --- Kalender
    ax.set_facecolor(HINTERGRUND)
    ax.set_xlim(0.5, 31.5)
    ax.set_ylim(12.5, 0.5)
    ax.set_aspect("auto")
    dmax = max(t[4] for t in tage)
    # Kreise in einer Achse mit ungleichen Skalen: Verhaeltnis ausgleichen
    bb = ax.get_position()
    sx = (bb.width * 16.5) / 31.0
    sy = (bb.height * 11.7) / 12.0
    for t, f, pa, zun, dgeo in tage:
        d = lokal(t).date()
        if d.year != year:
            continue
        r = 0.33 * dgeo / dmax
        # Ellipse vermeiden: in y-Einheiten zeichnen und x mit sy/sx strecken
        x, y = d.day, d.month - 0.12
        scheibe_xy(ax, x, y, r, pa, zun, sy / sx)

    # Hauptphasen und Apsiden in die Zellen
    # Texte mit dunklem Rand, damit sie auf Scheibe und Rahmen lesbar bleiben
    rand = [patheffects.withStroke(linewidth=2.2, foreground=HINTERGRUND)]
    for art, t in phasen:
        l = oz(t)
        if l.year != year:
            continue
        ax.text(l.day, l.month + 0.40, f"{SYMBOL[art]} {l:%H:%M}", ha="center", va="bottom",
                fontsize=6.5, color="#ffd75e" if art == "vollmond" else "#cfd6e6", zorder=6, path_effects=rand)
    for art, t, km, dd in apsiden:
        l = oz(t)
        if l.year != year:
            continue
        ax.text(l.day + 0.40, l.month - 0.40, "P" if art == "perigaeum" else "A", ha="right",
                va="top", fontsize=7, fontweight="bold", zorder=6, path_effects=rand,
                color="#ff6b6b" if art == "perigaeum" else "#6bb8ff")

    # groesster / kleinster Vollmond (Durchmesser zum Zeitpunkt des Vollmonds, geozentrisch)
    def d_bei(t):
        return min(serie, key=lambda s: abs((s[0] - t).total_seconds()))[1]
    vm = [(d_bei(t), t) for art, t in phasen if art == "vollmond" and oz(t).year == year]
    if vm:
        # Rahmen am Zellrand statt Ring um die Scheibe: verdeckt weder P/A noch die Uhrzeit
        for (dd, t), farbe in ((max(vm), "#ff4d4d"), (min(vm), "#4da6ff")):
            l = oz(t)
            ax.add_patch(matplotlib.patches.FancyBboxPatch(
                (l.day - 0.46, l.month - 0.46), 0.92, 0.92, boxstyle="round,pad=0,rounding_size=0.12",
                mutation_aspect=1, fill=False, ec=farbe, lw=1.6, zorder=5))
    # Tage, die es nicht gibt
    for m in range(1, 13):
        for d in range(29, 32):
            try:
                dt.date(year, m, d)
            except ValueError:
                ax.add_patch(matplotlib.patches.Rectangle((d - 0.5, m - 0.5), 1, 1, color="white", lw=0))
    ax.set_xticks(range(1, 32))
    ax.set_yticks(range(1, 13))
    ax.set_yticklabels([S.monat_kurz(m) for m in range(1, 13)])
    ax.tick_params(length=0, labelsize=9)
    ax.xaxis.tick_top()
    for k in range(1, 32):
        ax.axvline(k + 0.5, color="#ffffff", lw=0.3, alpha=0.15)
    for k in range(1, 13):
        ax.axhline(k + 0.5, color="#ffffff", lw=0.3, alpha=0.15)

    # --- Durchmesserkurve
    sx_ = [mdates.date2num(lokal(t)) for t, g, o in serie]
    ax2.plot(sx_, [o for t, g, o in serie], color="#9aa6c0", lw=0.6, label=S.T(f"vom Standort {a.site}", f"from site {a.site}"))
    ax2.plot(sx_, [g for t, g, o in serie], color="#1f2f8f", lw=1.6, label=S.T("geozentrisch", "geocentric"))
    x0_, x1_ = mdates.date2num(dt.datetime(year, 1, 1)), mdates.date2num(dt.datetime(year + 1, 1, 1))
    for art, t, km, dd in apsiden:
        if lokal(t).year != year:
            continue
        xx = mdates.date2num(lokal(t))
        per = art == "perigaeum"
        # ueber/unter beiden Kurven (die Standortkurve schwankt taeglich um bis zu 0,5′)
        nah = [s for s in serie if abs((s[0] - t).total_seconds()) < 1.5 * 86400]
        if per:
            yy = max([dd] + [max(g, o) for _, g, o in nah]) + 0.08
        else:
            yy = min([dd] + [min(g, o) for _, g, o in nah]) - 0.08
        ha, tx = "center", xx
        if xx - x0_ < 5:
            ha, tx = "left", max(xx - 1, x0_ + 1)
        elif x1_ - xx < 5:
            ha, tx = "right", min(xx + 1, x1_ - 1)
        ax2.text(tx, yy, f"{S.zahl(dd, 2)}′",
                 ha=ha, va="bottom" if per else "top", fontsize=6.5,
                 color="#c03030" if per else "#2060c0")
    for art, t in phasen:
        if lokal(t).year != year or art not in ("vollmond", "neumond"):
            continue
        xx = mdates.date2num(lokal(t))
        if art == "vollmond":
            ax2.plot(xx, d_bei(t), "o", ms=7, mfc="#ffd75e", mec="black", mew=0.6, zorder=5)
        else:
            ax2.plot(xx, d_bei(t), "o", ms=5, mfc="black", mec="black", zorder=5)
    ax2.plot([], [], "o", ms=7, mfc="#ffd75e", mec="black", ls="", label=S.T("Vollmond", "Full Moon"))
    ax2.plot([], [], "o", ms=5, mfc="black", ls="", label=S.T("Neumond", "New Moon"))
    gs = [g for t, g, o in serie] + [o for t, g, o in serie]
    ax2.set_ylim(min(gs) - 0.45, max(gs) + 0.45)
    ax2.set_xlim(mdates.date2num(dt.datetime(year, 1, 1)), mdates.date2num(dt.datetime(year + 1, 1, 1)))
    ax2.xaxis.set_major_locator(mdates.MonthLocator())
    ax2.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: S.monat_kurz(mdates.num2date(v).month)))
    ax2.set_ylabel(S.T("Winkeldurchmesser in Bogenminuten (60′ = 1°)", "apparent diameter in arcminutes (60′ = 1°)"))
    ax2.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: S.zahl(v, 1)))
    ax2.grid(True, alpha=0.3)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=4, fontsize=9, frameon=False)

    # Legende Kalender
    txt = (S.T(f"Scheibe: Phase um {a.evening}, Größe ∝ Winkeldurchmesser (geozentrisch).   ",
               f"Disc: phase at {a.evening}, size ∝ apparent diameter (geocentric).   ")
           + "   ".join(f"{SYMBOL[k]} {S.T(*NAME[k])}" for k in SYMBOL)
           + S.T(f" (Zeit {zonen})   P Perigäum   A Apogäum   ", f" (time {zonen})   P perigee   A apogee   ")
           + S.T("Rahmen rot/blau: größter/kleinster Vollmond", "frame red/blue: largest/smallest Full Moon"))
    fig.text(0.05, 0.315, txt, fontsize=8.5, color="#333333")
    if vm:
        (gd, gt), (kd, kt) = max(vm), min(vm)
        de = lambda v, n: S.zahl(v, n)
        gz = oz_text(gt)
        kz = oz_text(kt)
        fig.text(0.05, 0.297,
                 S.T(f"Größter Vollmond {gz}: {de(gd, 2)}′,  "
                     f"kleinster {kz}: {de(kd, 2)}′  "
                     f"(Verhältnis {de(gd / kd, 3)})",
                     f"Largest Full Moon {gz}: {de(gd, 2)}′,  "
                     f"smallest {kz}: {de(kd, 2)}′  "
                     f"(ratio {de(gd / kd, 3)})"),
                 fontsize=8.5, color="#333333")

    titel = a.title or S.T(f"Mondphase und Winkeldurchmesser {year} – {a.site}",
                           f"Moon phase and apparent diameter {year} – {a.site}")
    fig.suptitle(titel, fontsize=14, y=0.975)
    nv = S.versatz_text(NORMAL)
    sde = f", Sommerzeit {sz[1]} ({S.versatz_text(sz[0])})" if sz else ""
    sen = f", summer time {sz[1]} ({S.versatz_text(sz[0])})" if sz else ""
    fig.text(0.97, 0.01, S.T(f"Ephemeriden: NAIF SPICE, DE442; Zeiten {nz} ({nv}){sde}; "
                             f"Diagramm unten in {nz}",
                             f"Ephemerides: NAIF SPICE, DE442; times {nz} ({nv}){sen}; "
                             f"lower chart in {nz}"),
             ha="right", fontsize=7, color="#777777")
    fig.savefig(a.out)
    print(S.T("geschrieben:", "written:"), a.out)


def scheibe_xy(ax, x, y, r, pa, zun, k, n=48):
    """wie scheibe(), aber x-Richtung mit Faktor k gestaucht, damit der Kreis rund bleibt"""
    c = math.cos(math.radians(pa))
    s = 1 if zun else -1
    kreis = [(x + k * r * math.cos(2 * math.pi * i / (2 * n)), y + r * math.sin(2 * math.pi * i / (2 * n)))
             for i in range(2 * n)]
    ax.add_patch(Polygon(kreis, closed=True, color=DUNKEL, lw=0))
    pts = []
    for i in range(n + 1):
        p = -math.pi / 2 + math.pi * i / n
        pts.append((x + s * k * r * math.cos(p), y + r * math.sin(p)))
    for i in range(n + 1):
        p = math.pi / 2 - math.pi * i / n
        pts.append((x - s * k * r * c * math.cos(p), y + r * math.sin(p)))
    ax.add_patch(Polygon(pts, closed=True, color=HELL, lw=0))


if __name__ == "__main__":
    main()
