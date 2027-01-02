#!/usr/bin/env python3
"""Nahe Vorbeifluege von Asteroiden fuer /asteroiden/: Liste der NASA (JPL CNEOS, Close-Approach-API) als kleine JSON-Datei.

vorbei: letzte 30 Tage, naeher als 1 Mondentfernung; kommt: naechste 60 Tage, bis 5 Mondentfernungen.
Dazu je vergangenem Objekt der Tag der ersten Beobachtung (Small-Body Database, wird zwischengespeichert).
Zeiten sind in der Quelle TDB, hier UTC (TDB-UTC = 69,2 s). Groesse aus der Helligkeit H mit Albedo 0,25 bis 0,05.
Bei Fehlern bleibt die alte Datei stehen (Exitcode 1). Nur Standardbibliothek.
Aufruf: python3 asteroiden.py [AUSGABE.json]   (Standard: /daten/aus/asteroiden.json)"""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

CAD = "https://ssd-api.jpl.nasa.gov/cad.api"
SBDB = "https://ssd-api.jpl.nasa.gov/sbdb.api"
UA = "year-in-the-sky-sat/1.0 (+https://year-in-the-sky.github.io/asteroiden/)"
AE_KM, LD_KM = 149597870.7, 384400.0
TDB_UTC = 69.2
ZURUECK, VORAUS, VORAUS_LD = 30, 60, 5


def hole(url, versuche=3):
    for i in range(versuche):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
                return json.load(r)
        except Exception:  # noqa: BLE001
            if i == versuche - 1:
                raise
            time.sleep(5 * (i + 1))


def sigma_min(s):
    """'< 00:01', '01:56' oder '2_03:15' (Tage_Stunden:Minuten) -> Minuten; None, wenn unlesbar"""
    m = re.fullmatch(r"\s*<?\s*(?:(\d+)_)?(\d+):(\d+)\s*", s or "")
    return None if not m else int(m[1] or 0) * 1440 + int(m[2]) * 60 + int(m[3])


def meter(h):
    """(kleinster, groesster) Durchmesser in m aus der absoluten Helligkeit"""
    return [1329e3 / a ** 0.5 * 10 ** (-h / 5) for a in (0.25, 0.05)]


def zeile(felder, werte):
    r = dict(zip(felder, werte))
    t = dt.datetime(2000, 1, 1, 12, tzinfo=dt.timezone.utc) + dt.timedelta(days=float(r["jd"]) - 2451545.0, seconds=-TDB_UTC)
    km = float(r["dist"]) * AE_KM
    if not 6000 < km < 1e8:
        raise ValueError(f"unplausibler Abstand {r['des']}: {km}")
    d = meter(float(r["h"])) if r.get("h") else None
    return {"des": r["des"], "name": re.sub(r"^\((.*)\)$", r"\1", (r.get("fullname") or r["des"]).strip()),
            "t": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "pm": sigma_min(r.get("t_sigma_f")), "km": round(km), "ld": round(km / LD_KM, 4),
            "km_von": round(float(r["dist_min"]) * AE_KM), "km_bis": round(float(r["dist_max"]) * AE_KM),
            "v": round(float(r["v_rel"]), 2), "d": [round(x, 1) for x in d] if d else None, "bahn": r["orbit_id"]}


def liste(von, bis, ld):
    q = urllib.parse.urlencode({"date-min": von, "date-max": bis, "dist-max": f"{ld}LD", "sort": "date", "fullname": "true"})
    d = hole(f"{CAD}?{q}")
    if "fields" not in d and int(d.get("count", -1)) != 0:
        raise ValueError("Antwort ohne Felder: " + str(d)[:200])
    return [zeile(d["fields"], w) for w in d.get("data", [])]


def erste_beobachtung(des):
    d = hole(f"{SBDB}?{urllib.parse.urlencode({'des': des})}", 2)
    return dt.date.fromisoformat(d["orbit"]["first_obs"]).isoformat()


def rechne(alt, jetzt):
    genau = lambda t: t.strftime("%Y-%m-%dT%H:%M:%S")
    vorbei = liste(genau(jetzt - dt.timedelta(days=ZURUECK)), genau(jetzt), 1)
    kommt = liste(genau(jetzt), genau(jetzt + dt.timedelta(days=VORAUS)), VORAUS_LD)
    bekannt = {(x["des"], x["bahn"]): x.get("erst") for x in alt.get("vorbei", [])}
    ende = time.monotonic() + 150          # Zeitbudget: faellt diese Abfrage aus, kommt die Liste trotzdem
    for x in vorbei[::-1]:
        x["erst"] = bekannt.get((x["des"], x["bahn"]))
        if not x["erst"] and time.monotonic() < ende:
            try:
                x["erst"] = erste_beobachtung(x["des"])
            except Exception as e:  # noqa: BLE001  ohne dieses Datum bleibt die Zeile brauchbar
                print("WARNUNG erste Beobachtung", x["des"], e)
            time.sleep(0.5)
    return {"v": 1, "erzeugt": jetzt.strftime("%Y-%m-%dT%H:%M:%SZ"), "vorbei": vorbei[::-1], "kommt": kommt}


def main():
    ziel = sys.argv[1] if len(sys.argv) > 1 else "/daten/aus/asteroiden.json"
    try:
        with open(ziel, encoding="utf-8") as f:
            alt = json.load(f)
    except (OSError, ValueError):
        alt = {}
    try:
        neu = rechne(alt, dt.datetime.now(dt.timezone.utc))
    except Exception as e:  # noqa: BLE001
        print("FEHLER Asteroiden:", type(e).__name__, e)
        return 1
    # Im Mittel kommen mehrere je Monat: eine ploetzlich leere Liste ist eher ein Fehler der Quelle
    if not neu["vorbei"] and len(alt.get("vorbei", [])) > 2:
        print("FEHLER Asteroiden: Liste ploetzlich leer, alte Datei bleibt")
        return 1
    with open(ziel + ".neu", "w", encoding="utf-8", newline="\n") as f:
        json.dump(neu, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(ziel + ".neu", ziel)
    print(f"Asteroiden: {len(neu['vorbei'])} vorbei, {len(neu['kommt'])} kommen")
    return 0


if __name__ == "__main__":
    sys.exit(main())
