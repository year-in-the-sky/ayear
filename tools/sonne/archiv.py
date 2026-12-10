#!/usr/bin/env python3
"""Tagesarchiv fuer die Seite /sonne/: ein kleines SDO/HMI-Weissbild je Tag (00:00 UTC) der letzten Rotation,
dazu die NOAA-Relativzahl (SWPC solar_regions.json) und die vorlaeufige internationale Relativzahl (SILSO EISN).

    python3 archiv.py <PAGES_KLON>/sonne/archiv [--tage 27] [--groesse 384] [--qualitaet 70] [--commit]

Schreibt <ziel>/JJJJ-MM-TT.jpg (384 px, ~20 KB) und <ziel>/index.json:
    {"stand": ISO, "tage": [{"datum", "datei", "quelle", "bildzeit", "rz", "gruppen", "flecken", "eisn"}, ...]}
aelteste zuerst; Bilder aelter als --tage werden geloescht. Vorhandene Bilder werden nicht neu geholt, Zahlen schon
(SWPC und SILSO korrigieren nachtraeglich). sonne.js nimmt dieses Archiv, sobald index.json da ist, sonst die
SDO-Bilder direkt.

--commit: im Git-Repo des Ziels nur die Dateien unter <ziel> committen und pushen (pull --rebase davor), wenn sich
etwas geaendert hat. Gedacht fuer den Wyse-Container (alle 30 min oder einmal am Tag gegen 01:30 UTC); Zugang zum
Repo wie beim Satelliten-Container. Ohne --commit nur Dateien schreiben.

Quellen: Courtesy of NASA/SDO and the HMI science team; NOAA SWPC; WDC-SILSO, Royal Observatory of Belgium, Brussels.
Braucht Pillow.
"""
import argparse
import csv
import datetime as dt
import io
import json
import pathlib
import subprocess
import sys
import urllib.error
import urllib.request

from PIL import Image

SDO = "https://sdo.gsfc.nasa.gov/assets/img/browse/{d:%Y/%m/%d}/{d:%Y%m%d}_{hms}_1024_HMIIF.jpg"
REGIONEN = "https://services.swpc.noaa.gov/json/solar_regions.json"
EISN = "https://www.sidc.be/SILSO/DATA/EISN/EISN_current.csv"
UA = {"User-Agent": "year-in-the-sky-sonnenarchiv/1 (+https://year-in-the-sky.github.io/impressum/)"}
AUTOR = "Year in the Sky <year-in-the-sky@users.noreply.github.com>"


def hole(url, zeit=60):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=zeit) as r:
        return r.read()


def bild_holen(tag):
    """erstes vorhandenes Bild ab 00:00 UTC (Viertelstunden bis 02:00), sonst None"""
    for k in range(9):
        t = dt.datetime.combine(tag, dt.time()) + dt.timedelta(minutes=15 * k)
        url = SDO.format(d=t, hms=t.strftime("%H%M%S"))
        try:
            return hole(url), url, t
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
    return None


def verkleinern(roh, groesse, qualitaet):
    im = Image.open(io.BytesIO(roh)).convert("RGB")
    # untere Zeile mit SDO-Zeitstempel bleibt dran (Herkunft); Scheibe fuellt das Bild fast ganz
    im = im.resize((groesse, groesse), Image.LANCZOS)
    aus = io.BytesIO()
    im.save(aus, "JPEG", quality=qualitaet, optimize=True, progressive=True)
    return aus.getvalue()


def relativzahlen():
    """{datum: (R, g, f)} aus SWPC; {datum: EISN} aus SILSO (Fehler: leer)"""
    rz, eisn = {}, {}
    try:
        tage = {}
        for x in json.loads(hole(REGIONEN)):
            tage.setdefault(x["observed_date"], []).append(x)
        for d, xs in tage.items():
            mit = [x for x in xs if isinstance(x.get("number_spots"), int) and 0 < x["number_spots"] < 1000]
            f = sum(x["number_spots"] for x in mit)
            rz[d] = (10 * len(mit) + f, len(mit), f)
    except Exception as e:                       # noqa: BLE001 - Archiv soll auch ohne Zahlen laufen
        print("SWPC nicht erreichbar:", e, file=sys.stderr)
    try:
        for z in csv.reader(io.StringIO(hole(EISN).decode("ascii", "replace"))):
            if len(z) >= 5 and z[0].strip().isdigit():
                d = f"{int(z[0]):04d}-{int(z[1]):02d}-{int(z[2]):02d}"
                w = float(z[4])
                if 0 <= w < 1000:                         # SILSO schreibt -1 fuer "fehlt"
                    eisn[d] = int(w)
    except Exception as e:                       # noqa: BLE001
        print("SILSO nicht erreichbar:", e, file=sys.stderr)
    return rz, eisn


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ziel")
    ap.add_argument("--tage", type=int, default=27)
    ap.add_argument("--groesse", type=int, default=384)
    ap.add_argument("--qualitaet", type=int, default=70)
    ap.add_argument("--commit", action="store_true")
    a = ap.parse_args()
    ziel = pathlib.Path(a.ziel)
    ziel.mkdir(parents=True, exist_ok=True)
    idx_pfad = ziel / "index.json"
    try:
        alt = {t["datum"]: t for t in json.loads(idx_pfad.read_text("utf-8")).get("tage", [])} if idx_pfad.exists() else {}
    except (ValueError, KeyError, TypeError, AttributeError) as err:   # kaputter Index: neu aufbauen statt stehenbleiben
        print("index.json unlesbar, baue neu:", err, file=sys.stderr)
        alt = {}
    heute = dt.datetime.now(dt.timezone.utc).date()
    rz, eisn = relativzahlen()
    tage = []
    for k in range(a.tage - 1, -1, -1):
        tag = heute - dt.timedelta(days=k)
        d = tag.isoformat()
        datei = f"{d}.jpg"
        e = dict(alt.get(d, {}))
        if not (ziel / datei).exists():
            try:
                b = bild_holen(tag)
                if b:                                # kaputtes Bild (z. B. Fehlerseite) scheitert hier, nicht im ganzen Lauf
                    (ziel / datei).write_bytes(verkleinern(b[0], a.groesse, a.qualitaet))
                    e.update(quelle=b[1], bildzeit=b[2].strftime("%Y-%m-%dT%H:%M:%SZ"))
            except Exception as err:             # noqa: BLE001 - naechster Lauf versucht es wieder
                print(d, "SDO-Fehler:", err, file=sys.stderr)
        if not (ziel / datei).exists():
            continue
        e.update(datum=d, datei=datei)
        if d in rz:
            e.update(rz=rz[d][0], gruppen=rz[d][1], flecken=rz[d][2])
        if d in eisn:
            e["eisn"] = eisn[d]
        tage.append(e)
    behalten = {t["datei"] for t in tage}
    for p in ziel.glob("*.jpg"):
        if p.name not in behalten:
            p.unlink()
    neu = {"stand": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "quellen": "Courtesy of NASA/SDO and the HMI science team; NOAA SWPC; "
                      "WDC-SILSO, Royal Observatory of Belgium, Brussels",
           "tage": tage}
    if alt and [alt.get(t["datum"]) for t in tage] == tage and len(alt) == len(tage):
        print("unverändert")
    else:
        idx_pfad.write_text(json.dumps(neu, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"{len(tage)} Tage, neuestes {tage[-1]['datum'] if tage else '-'}")
    if a.commit:
        commit(ziel)


def commit(ziel):
    git = ["git", "-C", str(ziel)]
    subprocess.run(git + ["add", "-A", "--", "."], check=True)
    if subprocess.run(git + ["diff", "--cached", "--quiet", "--", "."]).returncode == 0:
        return
    subprocess.run(git + ["-c", "user.name=Year in the Sky", "-c",
                          "user.email=year-in-the-sky@users.noreply.github.com", "commit", "-q",
                          "-m", "Sonne: Tagesarchiv aktualisiert", "--", "."], check=True)
    subprocess.run(git + ["pull", "-q", "--rebase"], check=True)
    subprocess.run(git + ["push", "-q"], check=True)


if __name__ == "__main__":
    main()
