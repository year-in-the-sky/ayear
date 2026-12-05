#!/usr/bin/env python3
"""
fetch_asteroids.py <ZIELORDNER> [--start 2026-12-01] [--stop 2028-01-31] [nummer ...]

Holt fuer grosse/helle Kleinplaneten je eine SPK-Datei (Typ 21, aktuelle Bahnloesung) von der
JPL-Horizons-API (https://ssd.jpl.nasa.gov/api/horizons.api, EPHEM_TYPE=SPK) und schreibt dazu
asteroids.csv: nummer,name,spkid,datei,H,G,durchmesser_km
H, G und Radius kommen aus dem Objektkopf der Horizons-Antwort (OBJ_DATA=YES); fehlt der Durchmesser,
wird er aus H mit Albedo 0,15 geschaetzt.
Nur Standardbibliothek. Bereits vorhandene Dateien werden nicht erneut geholt.
"""
import argparse
import base64
import json
import math
import pathlib
import re
import time
import urllib.parse
import urllib.request

# Groesste und hellste Kleinplaneten (Opposition bis ~11 mag, Durchmesser meist > 100 km)
LISTE = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 19, 20, 22, 23, 24, 27, 29, 31, 39, 40,
         41, 42, 43, 44, 45, 51, 52, 65, 87, 88, 107, 324, 349, 354, 433, 511, 532, 704]
API = "https://ssd.jpl.nasa.gov/api/horizons.api"


def hole(nr, start, stop):
    q = {"format": "json", "COMMAND": f"'{nr};'", "EPHEM_TYPE": "SPK", "OBJ_DATA": "YES",
         "START_TIME": f"'{start}'", "STOP_TIME": f"'{stop}'"}
    url = API + "?" + urllib.parse.urlencode(q)
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def groesste(n):
    """Nummern der n groessten nummerierten Kleinplaneten mit bekanntem Durchmesser (SBDB-Query-API)"""
    q = {"fields": "pdes,diameter", "sb-kind": "a", "sb-ns": "n",
         "sb-cdata": json.dumps({"AND": ["diameter|GT|50"]})}
    url = "https://ssd-api.jpl.nasa.gov/sbdb_query.api?" + urllib.parse.urlencode(q)
    with urllib.request.urlopen(url, timeout=120) as r:
        j = json.loads(r.read().decode("utf-8"))
    zeilen = [(int(p), float(d)) for p, d in j["data"] if d]
    zeilen.sort(key=lambda x: -x[1])
    return [p for p, _ in zeilen[:n]]


def zahl(text, schluessel):
    m = re.search(rf"\b{schluessel}\s*=\s*([-+0-9.]+)", text)
    return float(m.group(1)) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ziel")
    ap.add_argument("--jahr", type=int, default=None, help="setzt --start/--stop auf 01.12. Vorjahr bis 31.01. Folgejahr")
    ap.add_argument("--start", default="2026-12-01")
    ap.add_argument("--stop", default="2028-01-31")
    ap.add_argument("--groesste", type=int, default=0,
                    help="statt der festen Liste die N groessten nummerierten Kleinplaneten (JPL SBDB, Durchmesser)")
    ap.add_argument("nummern", nargs="*", type=int)
    a = ap.parse_args()
    if a.jahr:
        a.start, a.stop = f"{a.jahr - 1}-12-01", f"{a.jahr + 1}-01-31"
    if a.groesste:
        a.nummern = sorted(set(groesste(a.groesste)) | set(LISTE))      # feste Liste (helle, z. B. Eros) bleibt
        print(f"SBDB: {len(a.nummern)} Kleinplaneten, kleinster Durchmesser in der Liste siehe asteroids.csv")
    ziel = pathlib.Path(a.ziel)
    ziel.mkdir(parents=True, exist_ok=True)
    zeilen = []
    for nr in a.nummern or LISTE:
        datei = ziel / f"a{nr:06d}.bsp"
        kopf = ziel / f"a{nr:06d}.txt"
        if not datei.exists():
            try:
                j = hole(nr, a.start, a.stop)
            except Exception as e:  # noqa: BLE001
                print(f"{nr}: Fehler {e}")
                continue
            if "spk" not in j:
                print(f"{nr}: keine SPK in der Antwort: {str(j.get('result', j))[:300]}")
                continue
            datei.write_bytes(base64.b64decode(j["spk"]))
            kopf.write_text(j.get("result", ""), encoding="utf-8")
            time.sleep(1.0)                     # die API schonen
        txt = kopf.read_text(encoding="utf-8") if kopf.exists() else ""
        # Kopfzeile: "JPL/HORIZONS   1 Ceres (A801 AA)   2026-Dec-05 ..."
        m = re.search(r"JPL/HORIZONS\s+\d+\s+(.+?)\s+\(", txt)
        name = m.group(1).strip() if m else str(nr)
        sid = re.search(r"^\s*ID\s*=\s*'?(\d+)", txt, re.M)
        spkid = sid.group(1) if sid else str(20000000 + nr)
        h, g = zahl(txt, "H"), zahl(txt, "G")
        rad = zahl(txt, "RAD")
        d = 2 * rad if rad else (1329.0 / math.sqrt(0.15) * 10 ** (-h / 5) if h is not None else None)
        zeilen.append(f"{nr},{name.replace(',', ' ')},{spkid},{datei.name},{h if h is not None else ''},"
                      f"{g if g is not None else 0.15},{d:.1f}" if d else
                      f"{nr},{name},{spkid},{datei.name},{h or ''},{g or 0.15},")
        print(f"{nr:5d} {name:15s} SPK {spkid} H={h} G={g} D={d and round(d)} km  {datei.stat().st_size} B"
)
    (ziel / "asteroids.csv").write_text("nummer,name,spkid,datei,H,G,durchmesser_km\n" + "\n".join(zeilen) + "\n",
                                        encoding="utf-8")
    print(f"{len(zeilen)} Kleinplaneten -> {ziel / 'asteroids.csv'}")


if __name__ == "__main__":
    main()
