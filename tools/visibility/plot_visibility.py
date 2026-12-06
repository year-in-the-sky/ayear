#!/usr/bin/env python3
"""Sichtbarkeits-Chart (Auf-/Untergang Objekt und Sonne ueber ein Jahr) aus der CSV von visibility.

Vorbild: MERCURY.pdf. Durchgezogen = Objekt, strichpunktiert = Sonne,
gruen = Aufgang, blau = Untergang. y-Achse = Ortszeit ueber Mitternacht.

Beispiel:
  visibility ayear.tm MERCURY 2027 KIELSTW 0 > mercury_2027.csv
  plot_visibility.py mercury_2027.csv --year 2027 --out MERCURY_2027.pdf
"""
import argparse
import csv
import datetime as dt
import functools
import pathlib
import sys

import matplotlib
import numpy as np
matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent)); import sprache as S  # noqa: E402,E702

UTC = dt.timezone.utc


def is_ortszone(zone: str) -> bool:
    """True: Zeitzone des Standorts (AYEAR_TZ, z. B. 'ort'); False: fester Offset wie '+1'."""
    try:
        float(zone)
        return False
    except ValueError:
        return True


@functools.lru_cache(maxsize=None)
def normal_stunden(year: int) -> float:
    """Versatz der Normalzeit (Winterzeit) des Standorts in Stunden, z. B. 1.0 fuer MEZ."""
    return S.normalzeit(year)[0].total_seconds() / 3600


def offset_hours(t_utc: dt.datetime, zone: str) -> float:
    """Offset der Kurven in Stunden. Ortszone: Kurven in Normalzeit des Standorts ohne Spruenge; die
    Sommerzeit zeigt der Chart als graues Band mit eigener Achse rechts. Sonst feste Zahl wie '+1'."""
    return normal_stunden(t_utc.year) if is_ortszone(zone) else float(zone)


def dst_periods(year: int):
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
    """Achswert in Stunden -> ' 5:00' bzw. ' 5:30' (halbe Stunden bei krummen Versaetzen)"""
    h %= 24
    m = int(round((h - int(h)) * 60))
    return f"{int(h):2d}:{m:02d}"


def read_csv(path):
    """Auf-/Untergaenge {(koerper, rise|set): [t]} und Beobachtungsfenster {art: [(t0, t1)]}."""
    ev, win = {}, {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            t = dt.datetime.fromisoformat(r["utc"]).replace(tzinfo=UTC)
            if r["ereignis"] == "fenster":
                t1 = dt.datetime.fromisoformat(r["utc_ende"]).replace(tzinfo=UTC)
                win.setdefault(r["koerper"], []).append((t, t1))
            else:
                ev.setdefault((r["koerper"], r["ereignis"]), []).append(t)
    return ev, win


def read_grid(path):
    """Hoehenraster (tag, y, hoehe_objekt, hoehe_sonne) -> Tage, y-Werte, Matrizen [y, tag]."""
    rows = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            rows[(r["tag"], round(float(r["y"]), 4))] = (float(r["hoehe_objekt"]), float(r["hoehe_sonne"]))
    days = sorted({k[0] for k in rows})
    ys = sorted({k[1] for k in rows})
    obj = np.array([[rows[(d, y)][0] for d in days] for y in ys])
    sun = np.array([[rows[(d, y)][1] for d in days] for y in ys])
    return [dt.date.fromisoformat(d) for d in days], ys, {"obj": obj, "sun": sun}


def local_y(t, zone, pivot):
    """Ortszeit als Achswert; Zeiten vor <pivot> Uhr gehoeren zur Nacht davor (Achse > 24 h)."""
    loc = t + dt.timedelta(hours=offset_hours(t, zone))
    h = loc.hour + loc.minute / 60 + loc.second / 3600
    return loc, (h + 24 if h < pivot else h)


def day_x(day):
    return mdates.date2num(dt.datetime.combine(day, dt.time()) + dt.timedelta(hours=12))


def night_of(loc, h):
    """Datum der Nacht (Abenddatum) zu einer Ortszeit mit Achswert h (> 24 = nach Mitternacht)."""
    return loc.date() - dt.timedelta(days=1) if h >= 24 else loc.date()


def best_days(win, year, zone, pivot, min_minutes=10):
    """Je Sichtbarkeitsperiode der Tag mit dem laengsten Fenster.

    Eine Periode = Naechte mit Fenster ohne Luecke, egal welcher Art (abend/morgen/nacht):
    bei aeusseren Planeten gehen Morgen-, Ganznacht- und Abendfenster um die Opposition ineinander ueber.
    Mehrere Fenster in einer Nacht (z. B. Mond) zaehlen zusammen.
    Rueckgabe: Liste (nacht, y_anfang, y_ende, minuten, art).
    art = Fensterart mit den meisten Minuten in der besten Nacht; enthaelt die Periode eine Nacht mit
    Fenster 'nacht' oder 'mitte' oder gehen darin Morgen- und Abendfenster ineinander ueber (Opposition),
    dann 'nacht', damit die Markierung jedes Jahr dieselbe Farbe hat, auch wenn das laengste Fenster
    zufaellig als 'morgen' oder 'abend' zaehlt."""
    nights, arten = {}, {}
    for art, wins in win.items():
        for t0, t1 in wins:
            l0, y0 = local_y(t0, zone, pivot)
            _, y1 = local_y(t1, zone, pivot)
            n = night_of(l0, y0)
            d = nights.setdefault(n, [float("inf"), float("-inf"), 0.0, art])
            d[0], d[1] = min(d[0], y0), max(d[1], y1)
            d[2] += (t1 - t0).total_seconds() / 60
            a_n = arten.setdefault(n, {})
            a_n[art] = a_n.get(art, 0.0) + (t1 - t0).total_seconds() / 60
    for n, d in nights.items():
        d[3] = max(arten[n], key=arten[n].get)
    perioden, akt, last = [], [], None
    for n in sorted(nights):
        if not (dt.date(year, 1, 1) <= n <= dt.date(year, 12, 31)):
            continue
        if last is not None and (n - last).days > 1:
            perioden.append(akt)
            akt = []
        akt.append((n, *nights[n]))
        last = n
    if akt:
        perioden.append(akt)
    best = []
    for p in perioden:
        b = max(p, key=lambda w: w[3])
        alle = set().union(*(arten[w[0]] for w in p))
        if alle & {"nacht", "mitte"} or {"morgen", "abend"} <= alle:
            b = (*b[:4], "nacht")
        best.append(b)
    # Am Jahresrand abgeschnittene Perioden: Maximum liegt evtl. im Nachbarjahr, nicht markieren
    rand = (dt.date(year, 1, 1), dt.date(year, 12, 31))
    return [b for b in best if b[3] >= min_minutes and b[0] not in rand]


def window_series(wins, year, zone, pivot, morning):
    """Fenster je Nacht als (x, y_anfang, y_ende); x = Datum des Endes (morgens) bzw. Anfangs."""
    xs, y0s, y1s = [], [], []
    last = None
    for t0, t1 in sorted(wins):
        l0, y0 = local_y(t0, zone, pivot)
        l1, y1 = local_y(t1, zone, pivot)
        day = (l1 if morning else l0).date()
        if not (dt.date(year, 1, 1) <= day <= dt.date(year + 1, 1, 1)):
            continue
        if last is not None and (day - last).days > 1:
            xs.append(float("nan")); y0s.append(float("nan")); y1s.append(float("nan"))
        xs.append(day_x(day)); y0s.append(y0); y1s.append(y1)
        last = day
    return xs, y0s, y1s


def series(times, year, zone, pivot):
    """Datum/Uhrzeit (Ortszeit) je Ereignis; Linien bei Spruengen unterbrechen."""
    xs, ys = [], []
    last = None
    for t in sorted(times):
        loc, h = local_y(t, zone, pivot)
        day = night_of(loc, h)     # Abenddatum: kein Sprung um Mitternacht
        if not (dt.date(year, 1, 1) <= day <= dt.date(year + 1, 1, 1)):
            continue
        x = day_x(day)
        if last is not None and (abs(h - last[1]) > 3 or (day - last[0]).days > 3):
            xs.append(float("nan"))
            ys.append(float("nan"))
        xs.append(x)
        ys.append(h)
        last = (day, h)
    return xs, ys


NAMEN = {"MERCURY": ("Merkur", "Mercury"), "VENUS": ("Venus", "Venus"), "MARS": ("Mars", "Mars"),
         "JUPITER": ("Jupiter", "Jupiter"), "SATURN": ("Saturn", "Saturn"), "URANUS": ("Uranus", "Uranus"),
         "NEPTUNE": ("Neptun", "Neptune"), "PLUTO": ("Pluto", "Pluto")}


def name(k):
    """Koerpername aus SPICE (MERCURY ...) in der aktiven Sprache"""
    n = NAMEN.get(k.upper().split()[0])
    return S.T(*n) if n else k.title()


def platziere(fig, ax, beschriftungen, ymin, ymax):
    """Beschriftungen der besten Tage setzen: je Kandidat (ueber, unter, rechts, links vom Balken) die
    Box in die Achse schieben (nicht ueber Achsbeschriftung oder Blattrand) und den Kandidaten waehlen,
    der am wenigsten Linien und andere Beschriftungen ueberdeckt."""
    if not beschriftungen:
        return
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    px = fig.dpi / 72.0                                   # Pixel je Punkt
    axbb = ax.get_window_extent(r)
    rand = 7 * px                                         # Abstand zum Achsrahmen (Ticks innen)
    # Hindernisse: Linien als dichte Punktfolge in Pixeln, feste Texte als Rechtecke
    pkt = []
    for ln in ax.lines:
        xy = ax.transData.transform(np.column_stack(ln.get_data()).astype(float))
        for (xa, ya), (xb, yb) in zip(xy[:-1], xy[1:]):
            if not np.isfinite([xa, ya, xb, yb]).all():
                continue
            n = max(1, int(np.hypot(xb - xa, yb - ya) / (1.5 * px)))
            for k in range(n + 1):
                pkt.append((xa + (xb - xa) * k / n, ya + (yb - ya) * k / n))
    pkt = np.array(pkt) if pkt else np.zeros((0, 2))
    belegt = [(t.get_window_extent(r), 0.2) for t in ax.texts]    # Hoehenlinien-Zahlen, Hinweise: weniger wichtig

    def flaeche(a, b):
        w = min(a.x1, b.x1) - max(a.x0, b.x0)
        h = min(a.y1, b.y1) - max(a.y0, b.y0)
        return w * h if w > 0 and h > 0 else 0.0

    stil = dict(textcoords="offset points", fontsize=7, color="0.15", zorder=6,
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.75))
    for text, x, y0, y1, ymid in beschriftungen:
        kand = []
        if y1 < ymax - 0.2:
            kand.append(((x, y1), (0, 4), "center", "bottom"))
        if y0 > ymin + 0.2:
            kand.append(((x, y0), (0, -4), "center", "top"))
        kand += [((x, ymid), (5, 0), "left", "center"), ((x, ymid), (-5, 0), "right", "center")]
        best = None
        for rang, (xy, off, ha, va) in enumerate(kand):
            an = ax.annotate(text, xy, xytext=off, ha=ha, va=va, **stil)
            bb = an.get_window_extent(r).padded(1.5 * px)
            sx = sy = 0.0
            if bb.x0 < axbb.x0 + rand:
                sx = axbb.x0 + rand - bb.x0
            elif bb.x1 > axbb.x1 - rand:
                sx = axbb.x1 - rand - bb.x1
            if bb.y0 < axbb.y0 + rand:
                sy = axbb.y0 + rand - bb.y0
            elif bb.y1 > axbb.y1 - rand:
                sy = axbb.y1 - rand - bb.y1
            an.xyann = (off[0] + sx / px, off[1] + sy / px)
            bb = bb.translated(sx, sy)
            treffer = int(((pkt[:, 0] >= bb.x0) & (pkt[:, 0] <= bb.x1) &
                           (pkt[:, 1] >= bb.y0) & (pkt[:, 1] <= bb.y1)).sum()) if len(pkt) else 0
            ueber = sum(g * flaeche(bb, o) for o, g in belegt)
            wert = 10 * treffer + ueber / px ** 2 + 0.05 * (abs(sx) + abs(sy)) / px + 3 * rang
            if best is None or wert < best[0]:
                if best is not None:
                    best[1].remove()
                best = (wert, an, bb)
            else:
                an.remove()
        belegt.append((best[2], 1.0))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--out", required=True, help="PDF/PNG/SVG")
    ap.add_argument("--zone", default="ort",
                    help="ort: Kurven in Normalzeit der Standortzone (AYEAR_TZ), Sommerzeit grau mit eigener "
                         "Achse rechts; oder fester Offset, z. B. +1")
    ap.add_argument("--ymin", type=float, default=15.75, help="untere Achsgrenze, Stunde (Standard 15.75 = 15:45)")
    ap.add_argument("--ymax", type=float, default=33, help="obere Achsgrenze, Stunde > 24 = naechster Tag (Standard 33 = 9:00)")
    ap.add_argument("--site", default=None, help="Standort-Text fuer die Achse (Standard: S.ort_name())")
    ap.add_argument("--title", default=None)
    ap.add_argument("--grid", default=None, help="Hoehenraster von visibility --grid fuer Hoehenlinien")
    ap.add_argument("--contour-step", type=float, default=5, help="Abstand der Hoehenlinien in Grad (Standard 5)")
    ap.add_argument("--horizon", type=float, default=0, help="Horizont Objekt in Grad (wie bei visibility)")
    ap.add_argument("--sun-horizon", type=float, default=None, help="Horizont Sonne in Grad (Standard = --horizon)")
    ap.add_argument("--lang", choices=["de", "en"], default=None, help="Sprache der Beschriftung (Standard de)")
    a = ap.parse_args()
    S.setze(a.lang)
    a.site = a.site or S.ort_name()
    if a.sun_horizon is None:
        a.sun_horizon = a.horizon

    ev, win = read_csv(a.csv)
    obj = next(k for (k, _) in ev if k != "SUN")
    pivot = min(a.ymin, 12.0)

    fig, ax = plt.subplots(figsize=(11.69, 8.27))

    grid = read_grid(a.grid) if a.grid else None

    def max_hoehe(day, y0, y1):
        """Groesste Hoehe des Objekts im Fenster des Tages (aus dem Raster), sonst None."""
        if grid is None:
            return None
        days, ys, z = grid                # Rasterspalte = Abenddatum der Nacht (y > 24 h = Folgemorgen)
        if day not in days:
            return None
        j = days.index(day)
        rows = [i for i, y in enumerate(ys) if y0 <= y <= y1]
        return max((z["obj"][i, j] for i in rows), default=None)

    # Beobachtungsfenster farbig hinterlegt: Objekt ueber, Sonne unter dem Horizont
    fill = {"abend": ("#4a6cff", S.T("Sichtbarkeit abends", "evening visibility")),
            "morgen": ("#2fbf2f", S.T("Sichtbarkeit morgens", "morning visibility")),
            "nacht": ("#9a7fd1", S.T("Sichtbarkeit die ganze Nacht oder mitten in der Nacht",
                                     "visibility all night or in the middle of the night")),
            "mitte": ("#9a7fd1", S.T("Sichtbarkeit die ganze Nacht oder mitten in der Nacht",
                                     "visibility all night or in the middle of the night"))}
    benannt = set()                     # jede Legendenzeile nur einmal und nur, wenn etwas gezeichnet ist
    for art in ("abend", "morgen", "nacht", "mitte"):
        if art not in win:
            continue
        morning = art == "morgen"
        xs, y0s, y1s = window_series(win[art], a.year, a.zone, pivot, morning=morning)
        # eine einzelne Nacht ergibt keine Flaeche (fill_between braucht zwei Punkte): dann ohne Legende
        if not any(p == p and q == q for p, q in zip(xs, xs[1:])):
            continue
        color, label = fill[art]
        ax.fill_between(xs, y0s, y1s, color=color, alpha=0.28, linewidth=0,
                        label=None if label in benannt else label, zorder=1)
        benannt.add(label)

    # bester Tag je Sichtbarkeitsperiode = laengstes Beobachtungsfenster (Nacht, alle Fensterarten)
    beschriftungen = []                 # werden am Ende platziert, wenn alle Linien und Achsen stehen
    for night, y0, y1, minuten, art in best_days(win, a.year, a.zone, pivot):
        color = fill[art][0]
        x = day_x(night)
        ax.plot([x, x], [y0, y1], color=color, linewidth=2.2, solid_capstyle="butt", zorder=4)
        ymid = (max(y0, a.ymin) + min(y1, a.ymax)) / 2
        ax.plot([x], [ymid], marker="o", markersize=4, color=color, zorder=5)
        if art == "nacht" and fill["nacht"][1] not in benannt:
            # violette Markierung erklaeren, auch wenn keine Ganznacht-Flaeche gezeichnet ist
            ax.plot([], [], color=color, linewidth=2.2, marker="o", markersize=4,
                    label=(S.T("beste Nacht um die Opposition", "best night around opposition")
                           if obj not in ("MERCURY", "VENUS") else
                           S.T("beste Nacht der Sichtbarkeitsperiode", "best night of the apparition")))
            benannt.add(fill["nacht"][1])
        h, m = divmod(int(round(minuten)), 60)
        tag = S.datum(night, jahr=False)
        text = f"{tag}\n{h} h {m:02d} min" if h else f"{tag}\n{m} min"
        hmax = max_hoehe(night, y0, y1)
        if hmax is not None:
            text += f", max {hmax:.0f}°"
        beschriftungen.append((text, x, y0, y1, ymid))

    # Hoehenlinien des Objekts, nur wo es sichtbar ist (Objekt ueber, Sonne unter dem Horizont)
    if grid is not None:
        days, ys, z = grid
        X, Y = np.meshgrid([day_x(d) for d in days], ys)
        hide = (z["obj"] <= a.horizon) | (z["sun"] >= a.sun_horizon)
        Z = np.ma.array(z["obj"], mask=hide)
        levels = np.arange(a.contour_step, 90, a.contour_step)
        cs = ax.contour(X, Y, Z, levels=levels, colors="0.3", linewidths=0.6, zorder=2)
        ax.clabel(cs, fmt=lambda v: f"{v:.0f}°", fontsize=7, inline=True, inline_spacing=2)

    style = {("rise", False): ("#00e000", "-"), ("set", False): ("#0000ff", "-"),
             ("rise", True): ("#00e000", "-."), ("set", True): ("#0000ff", "-.")}
    for (body, kind), times in ev.items():
        xs, ys = series(times, a.year, a.zone, pivot)
        color, ls = style[(kind, body == "SUN")]
        ax.plot(xs, ys, color=color, linestyle=ls, linewidth=1.0,
                label=f"{S.T('Sonne', 'Sun') if body == 'SUN' else name(body)} "
                      f"{S.T('Aufgang', 'rise') if kind == 'rise' else S.T('Untergang', 'set')}")

    ax.set_xlim(dt.datetime(a.year, 1, 1), dt.datetime(a.year + 1, 1, 1))
    ax.set_ylim(a.ymin, a.ymax)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: S.monat_kurz(mdates.num2date(x).month)))
    ticks = [h for h in range(int(np.ceil(a.ymin)), int(np.floor(a.ymax)) + 1)]
    ax.set_yticks(ticks)
    ax.set_yticklabels([f"{h % 24:2d}:00" for h in ticks])
    rechts = False                      # rechte Achse mit Sommerzeit gezeichnet
    if is_ortszone(a.zone):
        norm, norm_k = S.normalzeit(a.year)
        zone_txt = f"{norm_k}, {S.versatz_text(norm)}"
        som = S.sommerzeit(a.year)
        perioden = dst_periods(a.year) if som else []
        if perioden:
            # Sommerzeit: graues Band, rechte Achse in Sommerzeit (= Normalzeit + d)
            som_td, som_k = som
            d = (som_td - norm).total_seconds() / 3600
            for beginn, ende in perioden:
                ax.axvspan(beginn, ende, color="0.92", zorder=0, linewidth=0)
            beginn, ende = max(perioden, key=lambda p: p[1] - p[0])
            ax.text(beginn + (ende - beginn) / 2, a.ymin + 0.15,
                    S.T(f"Sommerzeit ({som_k}, rechte Achse)", f"summer time ({som_k}, right axis)"),
                    ha="center", va="bottom", fontsize=8, color="0.45")
            sec = ax.secondary_yaxis("right", functions=(lambda y: y + d, lambda y: y - d))
            sec.set_yticks([h + d for h in ticks])
            sec.set_yticklabels([uhr(h + d) for h in ticks])
            sec.tick_params(direction="in")
            sec.set_ylabel(f"{som_k} ({S.versatz_text(som_td)})")
            rechts = True
    else:
        zone_txt = f"UTC{float(a.zone):+g}"
    ax.set_ylabel(S.T(f"Uhrzeit ({zone_txt}) in {a.site}", f"time ({zone_txt}) at {a.site}"))
    ax.set_xlabel(S.T("Datum des Abends (Zeiten nach Mitternacht gehören zum Folgetag)",
                      "date of the evening (times after midnight belong to the next day)"))
    ax.set_title(a.title or S.T(f"Sichtbarkeit {name(obj)}", f"{name(obj)} visibility"))
    ax.text(1.0, -0.06, str(a.year), transform=ax.transAxes, ha="right", va="top")
    ax.tick_params(direction="in", top=True, right=not rechts)
    # Legende unter dem Diagramm: bei aeusseren Planeten ist die Nachtmitte belegt
    leg = ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.09), fontsize=8, frameon=False, ncol=4)
    # Definition der Flaechen und Linien (unter der Legende)
    fig.canvas.draw()
    unten = leg.get_window_extent().transformed(ax.transAxes.inverted()).y0
    hz = f"{a.horizon:.0f}".replace("-", "−")
    sz = f"{a.sun_horizon:.0f}".replace("-", "−")
    ax.text(0.5, unten - 0.015, S.T(
        f"Flächen: {name(obj)} mindestens {hz}° hoch und Sonne unter {sz}° (bürgerliche Dämmerung vorbei). "
        "Auf- und Untergang mit Refraktion; Sonne: oberer Rand.\n"
        f"Dünne graue Linien: Höhe von {name(obj)} in Grad. Senkrechter Balken: längstes Fenster der "
        "Sichtbarkeitsperiode (Punkt: Mitte), daneben Datum, Dauer und größte Höhe.",
        f"Shaded: {name(obj)} at least {hz}° high and the Sun below {sz}° (end of civil twilight). "
        "Rise and set with refraction; Sun: upper limb.\n"
        f"Thin grey lines: altitude of {name(obj)} in degrees. Vertical bar: longest window of the "
        "apparition (dot: middle), labelled with date, duration and greatest altitude."),
        transform=ax.transAxes, ha="center", va="top", fontsize=7.5, color="0.35")
    platziere(fig, ax, beschriftungen, a.ymin, a.ymax)
    fig.savefig(a.out, bbox_inches="tight")
    print(f"{S.T('geschrieben', 'written')}: {a.out}")


if __name__ == "__main__":
    main()
