#!/usr/bin/env python3
"""Himmelsbot fuer X auf dem Wyse: postet taeglich ab 15:30 Uhr (Europe/Berlin) den Tagespost
(himmelsbot.py --plattform x). Schlaegt ein Versuch fehl, ohne dass etwas gepostet wurde (Exitcode 75),
kommt bis 22 Uhr alle 45 Minuten ein neuer, hoechstens 4 je Tag. Nie doppelt:
  - himmelsbot.py merkt sich gepostete Schluessel in /daten/x_gepostet.json und prueft vor jedem Post,
  - ein Versuch mit offenem Ausgang (Exitcode 2, Verbindung riss beim Posten) wird nicht wiederholt,
  - laeuft der Container waehrend eines Versuchs neu an, gilt der Versuch als offen.
Zustand je Tag in /daten/x_zustand.json. X_PROBE=1: nur anzeigen, nichts posten.

Dazu alle 10 Minuten der Polarlicht-Alarm (himmelsbot.py --polarlicht) auf X und, wenn in .env deren
Zugangsdaten stehen, auch auf Mastodon und Bluesky; Stand je Nacht in /daten/polar_stand.json."""
import datetime as dt, json, os, subprocess, sys, time
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Berlin")
VON, BIS = dt.time(15, 30), dt.time(22, 0)
ABSTAND = dt.timedelta(minutes=45)
MAX_VERSUCHE = 4
ZUSTAND = "/daten/x_zustand.json"
SPAETER, UNKLAR, ENDGUELTIG = 75, 2, 78


def lies():
    try:
        with open(ZUSTAND, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def schreibe(z):
    with open(ZUSTAND + ".neu", "w", encoding="utf-8") as f:
        json.dump(z, f)
    os.replace(ZUSTAND + ".neu", ZUSTAND)


def log(*a):
    print(dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M"), *a, flush=True)


POLAR_TAKT = dt.timedelta(minutes=10)


def polar():
    """Polarlicht-Alarm; Fehler nur melden, der naechste Takt versucht es wieder (Stand verhindert Doppelposts)"""
    args = [sys.executable, "/app/himmelsbot.py", "--polarlicht"]
    if os.environ.get("X_PROBE") == "1":
        args.append("--probe")
    try:
        r = subprocess.run(args, timeout=300, capture_output=True, text=True,
                           env=dict(os.environ, POLAR_STAND="/daten/polar_stand.json"))
    except subprocess.TimeoutExpired:
        return log("Polarlicht-Alarm: Zeitueberschreitung")
    aus = (r.stdout + r.stderr).strip()
    if r.returncode or "gepostet" in aus:
        log("Polarlicht-Alarm:", aus[-1500:])


def main():
    log("x_lauf bereit", "(Probe)" if os.environ.get("X_PROBE") == "1" else "")
    naechster_polar = dt.datetime.now(TZ)
    while True:
        if dt.datetime.now(TZ) >= naechster_polar:
            naechster_polar = dt.datetime.now(TZ) + POLAR_TAKT
            polar()
        jetzt = dt.datetime.now(TZ)
        heute = jetzt.date().isoformat()
        z = lies()
        if z.get("tag") != heute:
            z = {"tag": heute, "versuche": 0, "fertig": False, "naechster": None, "laeuft": False}
        if z.get("laeuft"):   # Neustart mitten im Versuch: Ausgang offen, heute nicht mehr
            log("letzter Versuch wurde unterbrochen, Ausgang offen: heute kein weiterer")
            z.update(laeuft=False, fertig=True)
            schreibe(z)
        faellig = z["naechster"] is None or jetzt >= dt.datetime.fromisoformat(z["naechster"])
        if VON <= jetzt.time() < BIS and not z["fertig"] and faellig and z["versuche"] < MAX_VERSUCHE:
            z.update(versuche=z["versuche"] + 1, laeuft=True)
            schreibe(z)
            args = [sys.executable, "/app/himmelsbot.py", "--plattform", "x", "--ausgabe", "/tmp"]
            if os.environ.get("X_PROBE") == "1":
                args.append("--probe")
            try:
                rc = subprocess.run(args, timeout=900).returncode
            except subprocess.TimeoutExpired:
                rc = SPAETER   # haengt vor dem Posten (Chrome, Daten); der Post selbst hat ein eigenes Zeitlimit
            z["laeuft"] = False
            if rc == SPAETER and z["versuche"] < MAX_VERSUCHE:
                z["naechster"] = (dt.datetime.now(TZ) + ABSTAND).isoformat()
                log(f"Versuch {z['versuche']} fehlgeschlagen, nichts gepostet; neuer Versuch ab {z['naechster'][11:16]}")
            else:
                z["fertig"] = True
                log({0: "fertig", SPAETER: f"aufgegeben nach {z['versuche']} Versuchen",
                     UNKLAR: "Ausgang offen (vielleicht gepostet), keine Wiederholung",
                     ENDGUELTIG: "Anmeldung oder Guthaben pruefen (x_anmelden.py / console.x.com)"}.get(rc, f"Fehler {rc}"))
            schreibe(z)
        time.sleep(60)


if __name__ == "__main__":
    main()
