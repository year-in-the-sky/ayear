#!/usr/bin/env python3
"""Kuenstlicher Polarlicht-Testfall: hebt Kp in gespeicherten Rohdaten an und legt ein OVATION-Raster dazu.

    python3 polarlicht_testfall.py <roh-ordner> [--kp 7.33,6,8.67] [--ovation-kp 7]

<roh-ordner> stammt aus  wetter.py --roh-speichern <roh-ordner>. Danach:
    wetter.py --aus <aus> --roh <roh-ordner> --jetzt <Zeit in der ersten Nacht>
Die drei Kp-Werte gelten fuer die Abende/Naechte (15-06 UTC) der ersten drei Tage ab dem ersten vorhergesagten Wert.
Das OVATION-Raster ist das eigene Ovalmodell (Wahrscheinlichkeit 50 % im Band), also kein echtes NOAA-Raster.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np  # noqa: E402

import polarlicht as pl  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("roh", type=Path)
    ap.add_argument("--kp", default="7.33,6,8.67")
    ap.add_argument("--ovation-kp", type=float, default=7.0)
    a = ap.parse_args()
    werte = [float(x) for x in a.kp.split(",")]
    roh = json.loads((a.roh / "kp.json").read_text(encoding="utf-8"))
    vorh = [z for z in roh if z.get("observed") != "observed"]
    tag0 = dt.datetime.fromisoformat(vorh[0]["time_tag"]).date()
    for z in roh:
        t = dt.datetime.fromisoformat(z["time_tag"])
        tag = (t - dt.timedelta(hours=12)).date()          # Abend und folgende Nacht zaehlen zusammen
        i = (tag - tag0).days
        if z.get("observed") == "observed" or not 0 <= i < len(werte):
            continue
        if t.hour >= 15 or t.hour < 6:
            z["kp"] = werte[i]
            z["observed"] = "predicted" if i else "estimated"
    (a.roh / "kp.json").write_text(json.dumps(roh), encoding="utf-8", newline="\n")
    # die ersten beiden Naechte ohne tiefe und mittlere Wolken (gruen/gelb), die dritte bleibt wie vorhergesagt
    bis = dt.datetime.combine(tag0 + dt.timedelta(days=2), dt.time(9))
    for f in a.roh.glob("*_icon.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        h = d["hourly"]
        for i, t in enumerate(h["time"]):
            if dt.datetime.fromisoformat(t) < bis:
                h["cloud_cover_low"][i] = 5
                h["cloud_cover_mid"][i] = 5
        f.write_text(json.dumps(d), encoding="utf-8", newline="\n")
    # OVATION-Ersatz: Modellband fuer 21:30 UTC des ersten Abends
    t = dt.datetime.combine(tag0, dt.time(21, 30), dt.timezone.utc)
    pol = pl.dipolpol(t)
    mlon = np.arange(-180.0, 180.0, 1.0)
    grenze = pl.grenze_kp(a.ovation_kp) + pl.MLT_HUB * (1 - np.cos(2 * np.pi * pl.mlt(mlon, t, pol) / 24))
    gitter = {}
    for tiefe in np.arange(0.0, pl.OVAL_BREITE + 0.01, 0.5):
        la, lo = pl.mag_nach_geo(grenze + tiefe, mlon, pol)
        for x, y in zip(np.round(lo) % 360, np.round(la)):
            gitter[(int(x), int(y))] = 50
    coords = [[x, y, gitter.get((x, y), 0)] for x in range(360) for y in range(-90, 91)]
    ov = {"Observation Time": (t - dt.timedelta(minutes=45)).strftime("%Y-%m-%dT%H:%M:%SZ"),
          "Forecast Time": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "Data Format": "[Longitude, Latitude, Aurora]",
          "coordinates": coords}
    (a.roh / "ovation.json").write_text(json.dumps(ov), encoding="utf-8", newline="\n")
    (a.roh / "sonnenwind.json").write_text(json.dumps({"bz": -14, "bt": 18, "v": 720,
                                                        "t_mag": ov["Observation Time"], "t_wind": ov["Observation Time"]}),
                                           encoding="utf-8", newline="\n")
    print("Kp angehoben ab", tag0, werte, "| OVATION-Ersatz fuer", t.isoformat())


if __name__ == "__main__":
    main()
