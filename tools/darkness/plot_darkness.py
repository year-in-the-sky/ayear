#!/usr/bin/env python3
"""
plot_darkness.py - Jahreschart Dunkelheit fuer Astrofotografie (3 Felder) aus der CSV von darkness.c.

  oben:   Mondbeleuchtung in %, Neumond (gefuellt) / Vollmond (offen)
  mitte:  Nachtachse (Normalzeit der Zone AYEAR_TZ, rechts Sommerzeit), Sonne bei -12/-18 Grad, Mondauf-/untergang,
          dunkelblau = echte Dunkelheit (Sonne und Mond unten), grau = Sonne unten, Mond oben
  unten:  Stunden echter Dunkelheit pro Nacht, beste Nacht je Lunation markiert

Aufruf: plot_darkness.py <csv> --year 2027 --out DARK_2027.pdf [--site NAME]  (Standard: AYEAR_ORT_NAME bzw. "STW Kiel")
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

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent)); import sprache as S  # noqa: E402,E702

UTC = dt.timezone.utc
NORMAL = dt.timedelta(0)   # Versatz der Normalzeit des Standorts, gesetzt in main() aus S.normalzeit
PIVOT = 12          # Ortszeit < 12 Uhr gehoert zur Nacht des Vortags

C_DUNKEL = "#1f2f8f"
C_MOND = "#b8b8b8"
C_SONNE18 = "#e06000"
C_SONNE12 = "#f0a040"
C_MONDAUF = "#2a9d2a"
C_MONDUNTER = "#8a2be2"


def parse(s):
    return dt.datetime.fromisoformat(s.replace("Z", "")).replace(tzinfo=UTC)


def dst_periods(year):
    """Abschnitte des Jahres (UTC, naiv), in denen die gesetzliche Zeit des Standorts von der Normalzeit
    abweicht; stundenweise aus S.ortszeit, ohne eigene Regel (Suedhalbkugel: zwei Abschnitte)."""
    norm = S.normalzeit(year)[0]
    t, ende = dt.datetime(year, 1, 1), dt.datetime(year + 1, 1, 1)
    perioden, beginn = [], None
    while t < ende:
        lo, _ = S.ortszeit(t)
        sommer = lo - t != norm
        if sommer and beginn is None:
            beginn = t
        elif not sommer and beginn is not None:
            perioden.append((beginn, t))
            beginn = None
        t += dt.timedelta(hours=1)
    if beginn is not None:
        perioden.append((beginn, ende))
    return perioden


def uhr(h):
    """Achswert in Stunden -> '05:00' bzw. '05:30' (halbe Stunden bei krummen Versaetzen)"""
    h %= 24
    m = int(round((h - int(h)) * 60))
    return f"{int(h):02d}:{m:02d}"


def lokal(t):
    """Normalzeit des Standorts ohne Sprung; die Sommerzeit steht auf der rechten Achse"""
    return t + NORMAL


def nacht(t):
    l = lokal(t)
    d = l.date()
    return d - dt.timedelta(days=1) if l.hour < PIVOT else d


def y_wert(t):
    l = lokal(t)
    h = l.hour + l.minute / 60 + l.second / 3600
    return h + 24 if h < PIVOT else h


def xnum(d):
    return mdates.date2num(dt.datetime.combine(d, dt.time(0)))


def lese(pfad):
    ev, fen, phase, bel = [], [], [], []
    with open(pfad, newline="") as f:
        for r in csv.DictReader(f):
            e = r["ereignis"]
            if e == "fenster":
                fen.append((r["art"], parse(r["utc"]), parse(r["utc_ende"])))
            elif e == "phase":
                phase.append((r["art"], parse(r["utc"])))
            elif e == "beleuchtung":
                bel.append((parse(r["utc"]), float(r["wert"])))
            else:
                ev.append((e, r["art"], parse(r["utc"])))
    return ev, fen, phase, bel


def im_jahr(d, year):
    return d.year == year


def linie(ev, name, art, year):
    """eine y-Reihe pro Nacht (NaN, wo das Ereignis fehlt)"""
    tage = {}
    for e, a, t in ev:
        if e == name and a == art:
            n = nacht(t)
            if im_jahr(n, year):
                tage[n] = y_wert(t)
    d0 = dt.date(year, 1, 1)
    xs, ys = [], []
    for i in range((dt.date(year + 1, 1, 1) - d0).days):
        d = d0 + dt.timedelta(days=i)
        xs.append(xnum(d) + 0.5)
        ys.append(tage.get(d, math.nan))
    return xs, ys


def balken(ax, fen, art, year, farbe, label):
    xs, unten, hoehe = [], [], []
    for a, t0, t1 in fen:
        if a != art:
            continue
        n = nacht(t0)
        if not im_jahr(n, year):
            continue
        y0, y1 = y_wert(t0), y_wert(t1)
        if nacht(t1) != n:          # Fenster ueber den Mittag (kommt nicht vor, Sicherheit)
            y1 = PIVOT + 24
        xs.append(xnum(n))
        unten.append(y0)
        hoehe.append(y1 - y0)
    ax.bar(xs, hoehe, bottom=unten, width=1.0, align="edge", color=farbe,
           linewidth=0, label=label)


def dunkelstunden(fen, year):
    h = {}
    for a, t0, t1 in fen:
        if a != "dunkel":
            continue
        n = nacht(t0)
        if im_jahr(n, year):
            h[n] = h.get(n, 0.0) + (t1 - t0).total_seconds() / 3600
    return h


def beste_naechte(h, phase, year):
    """je Lunation (Vollmond bis Vollmond) die Nacht mit den meisten dunklen Stunden"""
    voll = sorted(t for a, t in phase if a == "vollmond")
    grenzen = [dt.date(year, 1, 1)] + [nacht(t) for t in voll] + [dt.date(year + 1, 1, 1)]
    out = []
    for a, b in zip(grenzen[:-1], grenzen[1:]):
        kand = [(v, n) for n, v in h.items() if a <= n < b]
        if not kand:
            continue
        v, n = max(kand)
        if v >= 0.5 and n not in (dt.date(year, 1, 1), dt.date(year, 12, 31)):
            out.append((n, v))
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("csv")
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--site", default=None, help="Standortname (Standard: S.ort_name())")
    p.add_argument("--sun", type=float, default=-18)
    p.add_argument("--moon", type=float, default=-5)
    p.add_argument("--sun2", type=float, default=-12)
    p.add_argument("--ymin", type=float, default=16)
    p.add_argument("--ymax", type=float, default=33)
    p.add_argument("--title", default=None)
    p.add_argument("--lang", choices=["de", "en"], default=None)
    a = p.parse_args()
    S.setze(a.lang)
    a.site = a.site or S.ort_name()
    year = a.year
    global NORMAL
    NORMAL, norm_k = S.normalzeit(year)
    som = S.sommerzeit(year)
    perioden = dst_periods(year) if som else []

    ev, fen, phase, bel = lese(a.csv)

    fig, (ax1, ax2, ax3) = plt.subplots(
        3, 1, figsize=(16.5, 11.7), sharex=True,
        gridspec_kw=dict(height_ratios=[1, 3.2, 1.3], hspace=0.08))
    x0, x1 = xnum(dt.date(year, 1, 1)), xnum(dt.date(year + 1, 1, 1))

    # --- oben: Mondbeleuchtung
    bx = [mdates.date2num(lokal(t).replace(tzinfo=None)) for t, f in bel]
    by = [100 * f for t, f in bel]
    ax1.fill_between(bx, by, color="#e8d77a", alpha=0.6, linewidth=0)
    ax1.plot(bx, by, color="#9a8520", lw=1)
    for art, t in phase:
        if not im_jahr(lokal(t).date(), year):
            continue
        xx = mdates.date2num(lokal(t).replace(tzinfo=None))
        if art == "neumond":
            ax1.plot(xx, 104, "o", ms=8, color="black", clip_on=False)
            ax2.axvline(xx, color="black", lw=0.6, ls=":", alpha=0.6)
        else:
            ax1.plot(xx, 104, "o", ms=8, mfc="white", mec="black", clip_on=False)
    ax1.set_ylim(0, 100)
    ax1.set_yticks([0, 25, 50, 75, 100])
    ax1.set_ylabel(S.T("Mond beleuchtet [%]", "Moon illuminated [%]"))
    ax1.grid(True, alpha=0.3)

    # --- mitte: Nachtachse
    for a_dst, b_dst in perioden:
        ax2.axvspan(mdates.date2num(a_dst), mdates.date2num(b_dst), color="#d0d0d0", alpha=0.25, lw=0, zorder=0)
    balken(ax2, fen, "mondhell", year, C_MOND,
           S.T(f"Sonne < {a.sun:g}°, Mond über {a.moon:g}°", f"Sun < {a.sun:g}°, Moon above {a.moon:g}°"))
    balken(ax2, fen, "dunkel", year, C_DUNKEL,
           S.T(f"dunkel: Sonne < {a.sun:g}° und Mond < {a.moon:g}°",
               f"dark: Sun < {a.sun:g}° and Moon < {a.moon:g}°"))
    for name, grad, farbe, ls in (("sonne", a.sun, C_SONNE18, "-"), ("sonne2", a.sun2, C_SONNE12, "--")):
        for art in ("ab", "auf"):
            xs, ys = linie(ev, name, art, year)
            ax2.plot(xs, ys, color=farbe, ls=ls, lw=1.6,
                     label=f"{S.T('Sonne', 'Sun')} {grad:g}°" if art == "ab" else None)
    for art, farbe, lab in (("auf", C_MONDAUF, S.T("Mondaufgang", "moonrise")),
                            ("unter", C_MONDUNTER, S.T("Monduntergang", "moonset"))):
        pts = [(xnum(nacht(t)) + 0.5, y_wert(t)) for e, ar, t in ev
               if e == "mond" and ar == art and im_jahr(nacht(t), year)]
        pts = [q for q in pts if a.ymin <= q[1] <= a.ymax]
        ax2.plot([q[0] for q in pts], [q[1] for q in pts], ".", ms=3.5, color=farbe,
                 label=f"{lab} ({a.moon:g}°)")
    ax2.set_ylim(a.ymax, a.ymin)
    ticks = list(range(int(math.ceil(a.ymin)), int(a.ymax) + 1))
    ax2.set_yticks(ticks)
    ax2.set_yticklabels([f"{t % 24:02d}:00" for t in ticks])
    ax2.set_ylabel(f"{norm_k} ({S.versatz_text(NORMAL)})")
    if perioden:
        # Sommerzeit: graues Band (oben), rechte Achse in Sommerzeit (= Normalzeit + d)
        som_td, som_k = som
        d = (som_td - NORMAL).total_seconds() / 3600
        a_dst = max(perioden, key=lambda q: q[1] - q[0])[0]
        ax2.text(mdates.date2num(a_dst) + 3, a.ymax - 0.3,
                 S.T(f"Sommerzeit ({som_k}, rechte Achse)", f"summer time ({som_k}, right axis)"),
                 fontsize=9, color="#555555")
        sec = ax2.secondary_yaxis("right", functions=(lambda y: y + d, lambda y: y - d))
        sec.set_yticks([t + d for t in ticks])
        sec.set_yticklabels([uhr(t + d) for t in ticks])
        sec.set_ylabel(f"{som_k} ({S.versatz_text(som_td)})")
    ax2.grid(True, alpha=0.3)

    # --- unten: Stunden Dunkelheit
    h = dunkelstunden(fen, year)
    ns = sorted(h)
    ax3.bar([xnum(n) for n in ns], [h[n] for n in ns], width=1.0, align="edge",
            color=C_DUNKEL, linewidth=0)
    hmax = max(h.values()) if h else 1
    for n, v in beste_naechte(h, phase, year):
        xx = xnum(n) + 0.5
        ax3.plot(xx, v + 0.25, "v", color="#d00000", ms=6)
        # am Jahresrand nach innen ausrichten, damit die Beschriftung in der Achse bleibt
        ha, tx = "center", xx
        if xx - x0 < 6:
            ha, tx = "left", max(xx - 1.5, x0 + 0.5)
        elif x1 - xx < 6:
            ha, tx = "right", min(xx + 1.5, x1 - 0.5)
        hm = round(60 * v)
        ax3.text(tx, v + 0.7, f"{S.datum(n, jahr=False)}\n{hm // 60}:{hm % 60:02d} h",
                 ha=ha, va="bottom", fontsize=7.5, color="#d00000")
    ax3.set_ylim(0, hmax * 1.45 + 0.5)
    ax3.set_ylabel(S.T("dunkle Stunden", "dark hours"))
    ax3.grid(True, alpha=0.3)
    ax3.set_xlim(x0, x1)
    ax3.xaxis.set_major_locator(mdates.MonthLocator())
    ax3.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: S.monat_kurz(mdates.num2date(v).month)))
    ax3.xaxis.set_minor_locator(mdates.DayLocator(bymonthday=[8, 15, 22]))
    ax3.set_xlabel(S.T(f"Nacht (Datum des Abends), {year}", f"night (evening date), {year}"))
    hd, lb = ax2.get_legend_handles_labels()
    # Zeichen ueber der Beleuchtungskurve und im unteren Teil erklaeren
    from matplotlib.lines import Line2D
    hd += [Line2D([], [], ls="", marker="o", ms=2.7, color="black"),
           Line2D([], [], ls="", marker="o", ms=2.7, mfc="white", mec="black"),
           Line2D([], [], ls="", marker="v", ms=2, color="#d00000")]
    lb += [S.T("Neumond (oben; gepunktete Linie)", "New Moon (top; dotted line)"),
           S.T("Vollmond (oben)", "Full Moon (top)"),
           S.T("dunkelste Nacht je Mondzyklus (Vollmond bis Vollmond)",
               "darkest night per lunar cycle (Full Moon to Full Moon)")]
    ax3.legend(hd, lb, loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=4, fontsize=9,
               frameon=False, handlelength=2.5, markerscale=3)

    titel = a.title or S.T(f"Astrofoto-Dunkelheit {year} – {a.site}   "
                           f"(Sonne < {a.sun:g}°, Mond < {a.moon:g}°)",
                           f"Darkness for astrophotography {year} – {a.site}   "
                           f"(Sun < {a.sun:g}°, Moon < {a.moon:g}°)")
    fig.suptitle(titel, fontsize=14, y=0.93)
    fig.text(0.97, 0.01, S.T("Ephemeriden: NAIF SPICE, DE442; Mittelpunkte, geometrische Höhe",
                             "Ephemerides: NAIF SPICE, DE442; centres, geometric altitude"),
             ha="right", fontsize=7, color="#777777")
    fig.savefig(a.out, bbox_inches="tight", pad_inches=0.3)
    print(S.T("geschrieben:", "written:"), a.out)


if __name__ == "__main__":
    main()
