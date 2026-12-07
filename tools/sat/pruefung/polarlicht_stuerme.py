#!/usr/bin/env python3
"""Gegenprobe des Ovalmodells mit den beiden grossen Stuermen 2024 an Orten in verschiedenen Laengen (ohne Netz).

    python3 pruefung/polarlicht_stuerme.py

Kp: GFZ Potsdam, endgueltige Werte (kp.gfz.de, CC BY 4.0), je 3 h ab der genannten UTC-Zeit.
Je Ort und dunkle Stunde (Sonne unter -12 Grad) die Geometrie des Modells; am Ende die beste Stunde der Nacht.
Beobachtet (Presse, Sichtungsmeldungen): beide Naechte Polarlicht ueber ganz Deutschland, in Spanien und Italien tief
im Norden (Fotos), in Nordamerika bis in den Sueden der USA; Mai 2024 in Tasmanien ueber den ganzen Himmel.
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import polarlicht as pl  # noqa: E402

UTC = dt.timezone.utc
STUERME = {
    "10./11.5.2024": ("2024-05-10T12:00:00Z", [3.667, 7.667, 8.667, 8.667, 9.0, 8.333, 8.333, 9.0, 8.667]),
    "10./11.10.2024": ("2024-10-10T12:00:00Z", [3.667, 7.667, 8.333, 8.667, 8.333, 7.667, 7.667, 7.667, 6.333]),
}
# erwartete Mindeststufe je Sturm (Mai, Oktober). Reykjavik im Mai: keine astronomische Nacht (Sonne nie unter -12
# Grad), das Modell rechnet dann nicht. Madrid im Oktober: Grenzfall (Fotos vor allem aus Nordspanien), Stufe 0 erlaubt.
ORTE = [("Kiel", 54.3333, 10.1803, (2, 2)), ("München", 48.14, 11.58, (2, 2)), ("Madrid", 40.42, -3.70, (1, 0)),
        ("Rom", 41.90, 12.50, (1, 1)), ("Reykjavík", 64.1355, -21.8954, (0, 2)),
        ("Calgary", 51.0447, -114.0719, (2, 2)), ("Toronto", 43.65, -79.38, (2, 2)), ("Hobart", -42.88, 147.33, (2, 2))]


def reihe(start, werte):
    t0 = dt.datetime.fromisoformat(start.replace("Z", "+00:00"))
    return [{"t": t0 + dt.timedelta(hours=3 * i), "kp": k, "art": "gemessen"} for i, k in enumerate(werte)]


def main():
    fehler = 0
    for nr, (sturm, (start, werte)) in enumerate(STUERME.items()):
        r = reihe(start, werte)
        print(f"== {sturm}")
        for name, lat, lon, erw in ORTE:
            erwartet = erw[nr]
            o = {"id": name, "lat": lat, "lon": lon}
            best = None
            for h in range(0, 27):
                t = r[0]["t"] + dt.timedelta(hours=h, minutes=30)
                if pl.sonnenhoehe(lat, lon, t) > -12.0:
                    continue
                k = pl.kp_zu(r, t)
                g = pl.modell(o, k["kp"], t)
                if g and (best is None or (pl.stufe(g), g["oben_max"]) > (pl.stufe(best[1]), best[1]["oben_max"])):
                    best = (t, g, k["kp"])
            if best is None:
                print(f"  {name:10s} nichts (oder nicht dunkel)")
                st = 0
            else:
                t, g, kp = best
                st = pl.stufe(g)
                print(f"  {name:10s} Stufe {st} um {t:%H:%M} UTC, Kp {kp:.2f}: {pl.beschreibung(g)}")
            if st < erwartet:
                print(f"     ^ erwartet Stufe {erwartet} (beobachtet)")
                fehler += 1
    print("Abweichungen:", fehler)
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
