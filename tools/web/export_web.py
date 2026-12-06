#!/usr/bin/env python3
"""export_web.py - kompakte JSON je Jahr fuer die interaktiven Diagramme der Webseite.

Liest die CSVs, aus denen auch die PDFs entstehen, plus die CSV von sky.c:
  <OBJ>_<JAHR>.csv            visibility (Auf-/Untergang Planet und Sonne, Beobachtungsfenster)
  MOON_<SITE>_<JAHR>.csv      moon (Phase, Durchmesser, Hauptphasen, Apsiden)
  SKY_<SITE>_<JAHR>.csv       sky (Helligkeit, Daemmerung, Mondauf-/-untergang)
Schreibt WEB_<SITE>_<JAHR>.json.

Zeiten: ganze Minuten seit <JAHR>-01-01 00:00 UTC (vor Jahresbeginn negativ). Die Umrechnung in
die gesetzliche Zeit des Orts macht der Browser aus ort.tz (IANA-Zone aus data/orte.json, Umgebung AYEAR_TZ).

Aufruf: export_web.py <ordner> --year 2027 [--site KIELSTW] [--site-name "STW Kiel"] [--tz Europe/Berlin] [--out datei.json]
"""
import argparse
import csv
import datetime as dt
import importlib.util
import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import sprache as S  # noqa: E402

UTC = dt.timezone.utc
PLANETEN = ["MERCURY", "VENUS", "MARS", "JUPITER", "SATURN", "URANUS", "NEPTUNE", "PLUTO"]
ART = {"abend": "a", "morgen": "m", "nacht": "n", "mitte": "x"}


def zeit(s):
    return dt.datetime.fromisoformat(s.replace("Z", "")).replace(tzinfo=UTC)


class Uhr:
    def __init__(self, jahr):
        self.t0 = dt.datetime(jahr, 1, 1, tzinfo=UTC)

    def __call__(self, t):
        return round((t - self.t0).total_seconds() / 60)


def r(v, n):
    v = round(v, n)
    return int(v) if n == 0 else v


def raster(werte, uhr, n):
    """gleichmaessige Reihe [(t, wert...)] -> {t0, dt, werte flach}"""
    t0 = uhr(werte[0][0])
    schritt = uhr(werte[1][0]) - t0
    for i, w in enumerate(werte):
        assert uhr(w[0]) == t0 + i * schritt, "Reihe nicht gleichmaessig"
    return {"t0": t0, "dt": schritt, "d": [r(x, n) for w in werte for x in w[1:]]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ordner")
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--site", default=os.environ.get("SITE") or "KIELSTW")
    ap.add_argument("--site-name", default=None, help="Standard: AYEAR_ORT_NAME bzw. STW Kiel")
    ap.add_argument("--tz", default=None, help="IANA-Zone, Standard: AYEAR_TZ bzw. Europe/Berlin")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    a.site_name = a.site_name or S.ort_name()
    a.tz = a.tz or S.zeitzone()
    normal = S.normalzeit(a.year, a.tz)[0]
    o = pathlib.Path(a.ordner)
    j = a.year
    uhr = Uhr(j)

    # Plot-Skript der Sichtbarkeit laden: beste Naechte genau wie im PDF
    hier = pathlib.Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location("pv", hier.parent / "visibility" / "plot_visibility.py")
    pv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pv)

    daten = {"v": 1, "jahr": j, "quelle": "NAIF SPICE, JPL DE442",
             "zeit": f"Minuten seit {j}-01-01T00:00Z", "planeten": {}}

    # --- sky.c
    mag, sonne, mond_ag = {}, {}, {"auf": [], "unter": []}
    with open(o / f"SKY_{a.site}_{j}.csv", newline="") as f:
        for z in csv.DictReader(f):
            e, k = z["ereignis"], z["koerper"]
            if e == "ort":
                daten["ort"] = {"id": k, "ort_id": os.environ.get("ORT_ID", ""), "name": a.site_name,
                                "lat": r(float(z["wert1"]), 5), "lon": r(float(z["wert2"]), 5), "tz": a.tz}
                if os.environ.get("AYEAR_ORT_H"):
                    daten["ort"]["h"] = float(os.environ["AYEAR_ORT_H"])
            elif e == "mag":
                mag.setdefault(k, []).append((zeit(z["utc"]), float(z["wert1"]), float(z["wert2"])))
            elif e == "sonne":
                sonne.setdefault(k, {"auf": [], "ab": []})[z["wert1"]].append(uhr(zeit(z["utc"])))
            elif e == "mond":
                mond_ag[k].append(uhr(zeit(z["utc"])))
    daten["sonne"] = {("h" + k.replace("-", "m")): v for k, v in sonne.items()}   # h0, hm6, hm12, hm18

    # --- Planeten (visibility)
    for p in PLANETEN:
        pfad = o / f"{p}_{j}.csv"
        if not pfad.exists():
            continue
        ev, win = pv.read_csv(pfad)
        d = {"auf": [uhr(t) for t in sorted(ev.get((p, "rise"), []))],
             "ab": [uhr(t) for t in sorted(ev.get((p, "set"), []))],
             "fenster": sorted([ART[k], uhr(t0), uhr(t1)] for k, w in win.items() for t0, t1 in w)}
        beste = pv.best_days(win, j, "ort", 12.0)
        d["beste"] = [[(n - dt.date(j, 1, 1)).days, r(y0, 3), r(y1, 3), r(m, 0), ART[art]]
                      for n, y0, y1, m, art in beste]
        m = raster([(t, v, e) for t, v, e in mag[p]], uhr, 2)
        d["mag"] = {"t0": m["t0"], "dt": m["dt"], "v": m["d"][0::2], "el": [r(x, 1) for x in m["d"][1::2]]}
        daten["planeten"][p] = d

    # --- Mond (moon)
    tage, serie, phasen, apsiden = [], [], [], []
    with open(o / f"MOON_{a.site}_{j}.csv", newline="") as f:
        for z in csv.DictReader(f):
            e, t = z["ereignis"], zeit(z["utc"])
            if e == "tag":
                tage.append((t, float(z["wert1"]), float(z["wert2"]), float(z["wert3"])))
            elif e == "serie":
                serie.append((t, float(z["wert1"]), float(z["wert2"])))
            elif e == "phase":
                phasen.append((z["art"], t))
            elif e == "apsis":
                apsiden.append((z["art"], t, float(z["wert1"]), float(z["wert2"])))
    phasen.sort(key=lambda p: p[1])
    apsiden.sort(key=lambda p: p[1])

    def d_bei(t):          # wie plot_moon.py: Durchmesser (geozentrisch) zum naechsten Serienpunkt
        return min(serie, key=lambda s: abs((s[0] - t).total_seconds()))[1]

    kurz = {"neumond": "NM", "erstes_viertel": "EV", "vollmond": "VM", "letztes_viertel": "LV"}
    vm = [(d_bei(t), t) for art, t in phasen if art == "vollmond" and (t + normal).year == j]
    td = raster(tage, uhr, 4)
    daten["mond"] = {
        "auf": mond_ag["auf"], "unter": mond_ag["unter"],
        "abend": {"t0": td["t0"], "dt": td["dt"], "f": td["d"][0::3], "pa": [r(x, 1) for x in td["d"][1::3]],
                  "zu": [int(x) for x in td["d"][2::3]]},
        "d": raster(serie, uhr, 3),
        "phasen": [[kurz[a_], uhr(t), r(d_bei(t), 3)] for a_, t in phasen],
        "apsiden": [["P" if a_ == "perigaeum" else "A", uhr(t), int(km), r(dd, 3)] for a_, t, km, dd in apsiden],
        "super": uhr(max(vm)[1]) if vm else None, "mini": uhr(min(vm)[1]) if vm else None,
    }

    out = pathlib.Path(a.out or o / f"WEB_{a.site}_{j}.json")
    out.write_text(json.dumps(daten, separators=(",", ":"), ensure_ascii=False), encoding="utf-8", newline="\n")
    print(f"geschrieben: {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
