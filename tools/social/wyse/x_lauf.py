#!/usr/bin/env python3
"""Himmelsbot auf dem Wyse: postet taeglich ab 15:30 Uhr (Europe/Berlin) den Tagespost auf Mastodon, Bluesky
und X (himmelsbot.py --plattform ...), je Plattform getrennt, damit ein Ausfall die anderen nicht aufhaelt.
Es laufen nur Plattformen, deren Zugangsdaten gesetzt sind; X_AUS=1 schaltet X ganz ab (auch den Alarm).
Schlaegt ein Versuch fehl, kommt bis 22 Uhr alle 45 Minuten ein neuer, hoechstens 4 je Tag. Nie doppelt:
  - Mastodon und Bluesky: himmelsbot.py prueft vor jedem Post, ob es ihn schon gibt; wiederholen ist sicher,
  - X: gepostete Schluessel stehen in /daten/x_gepostet.json; ein Versuch mit offenem Ausgang (Exitcode 2 oder
    Neustart mitten im Versuch) wird nicht wiederholt.
Zustand je Tag in /daten/<plattform>_zustand.json. X_PROBE=1: nur anzeigen, nichts posten (alle Plattformen).

Dazu alle 10 Minuten der Polarlicht-Alarm (himmelsbot.py --polarlicht) auf denselben Plattformen; Stand je
Nacht in /daten/polar_stand.json."""
import datetime as dt, json, os, subprocess, sys, time
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Berlin")
VON, BIS = dt.time(15, 30), dt.time(22, 0)
ABSTAND = dt.timedelta(minutes=45)
MAX_VERSUCHE = 4
DATEN = os.environ.get("LAUF_DATEN", "/daten")
SPAETER, UNKLAR, ENDGUELTIG = 75, 2, 78
POLAR_TAKT = dt.timedelta(minutes=10)
PROBE = os.environ.get("X_PROBE") == "1"
X_AUS = os.environ.get("X_AUS") == "1"
ZUGANG = {"mastodon": ("MASTODON_INSTANZ", "MASTODON_TOKEN"),
          "bluesky": ("BLUESKY_HANDLE", "BLUESKY_APP_PASSWORT"),
          "x": ("X_CLIENT_ID", "X_TOKEN_DATEI")}
AKTIV = [p for p, namen in ZUGANG.items() if all(os.environ.get(n) for n in namen) and not (p == "x" and X_AUS)]


def lies(pf):
    try:
        with open(f"{DATEN}/{pf}_zustand.json", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def schreibe(pf, z):
    pfad = f"{DATEN}/{pf}_zustand.json"
    with open(pfad + ".neu", "w", encoding="utf-8", newline="\n") as f:
        json.dump(z, f)
    os.replace(pfad + ".neu", pfad)


def log(*a):
    print(dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M"), *a, flush=True)


def polar():
    """Polarlicht-Alarm; Fehler nur melden, der naechste Takt versucht es wieder (Stand verhindert Doppelposts)"""
    args = [sys.executable, "/app/himmelsbot.py", "--polarlicht"]
    for p in AKTIV:
        args += ["--plattform", p]
    if PROBE:
        args.append("--probe")
    try:
        r = subprocess.run(args, timeout=300, capture_output=True, text=True,
                           env=dict(os.environ, POLAR_STAND=f"{DATEN}/polar_stand.json"))
    except subprocess.TimeoutExpired:
        return log("Polarlicht-Alarm: Zeitueberschreitung")
    aus = (r.stdout + r.stderr).strip()
    if r.returncode or "gepostet" in aus:
        log("Polarlicht-Alarm:", aus[-1500:])


def poste(pf):
    """ein Versuch; Rueckgabe Exitcode"""
    args = [sys.executable, "/app/himmelsbot.py", "--plattform", pf, "--ausgabe", "/tmp"]
    if PROBE:
        args.append("--probe")
    try:
        return subprocess.run(args, timeout=900).returncode
    except subprocess.TimeoutExpired:
        return SPAETER   # haengt vor dem Posten (Chrome, Daten); der Post selbst hat ein eigenes Zeitlimit


def tagespost(pf, jetzt):
    """Tagespost einer Plattform, wenn er dran ist"""
    heute = jetzt.date().isoformat()
    z = lies(pf)
    if z.get("tag") != heute:
        z = {"tag": heute, "versuche": 0, "fertig": False, "naechster": None, "laeuft": False}
    if z.get("laeuft"):   # Neustart mitten im Versuch
        z["laeuft"] = False
        if pf == "x":
            log("x: letzter Versuch wurde unterbrochen, Ausgang offen: heute kein weiterer")
            z["fertig"] = True
        schreibe(pf, z)
    faellig = z["naechster"] is None or jetzt >= dt.datetime.fromisoformat(z["naechster"])
    if not (VON <= jetzt.time() < BIS and not z["fertig"] and faellig and z["versuche"] < MAX_VERSUCHE):
        return
    z.update(versuche=z["versuche"] + 1, laeuft=True)
    schreibe(pf, z)
    rc = poste(pf)
    z["laeuft"] = False
    nochmal = rc == SPAETER if pf == "x" else rc != 0
    if nochmal and z["versuche"] < MAX_VERSUCHE:
        z["naechster"] = (dt.datetime.now(TZ) + ABSTAND).isoformat()
        log(f"{pf}: Versuch {z['versuche']} fehlgeschlagen (Exitcode {rc}); neuer Versuch ab {z['naechster'][11:16]}")
    else:
        z["fertig"] = True
        if nochmal:
            text = f"aufgegeben nach {z['versuche']} Versuchen (Exitcode {rc})"
        else:
            text = {0: "fertig", UNKLAR: "Ausgang offen (vielleicht gepostet), keine Wiederholung",
                    ENDGUELTIG: "Anmeldung oder Guthaben pruefen (x_anmelden.py / console.x.com)"}.get(rc, f"Fehler {rc}")
        log(f"{pf}: {text}")
    schreibe(pf, z)


def main():
    log("x_lauf bereit:", ", ".join(AKTIV) or "keine Plattform mit Zugangsdaten", "(Probe)" if PROBE else "",
        "(X abgeschaltet)" if X_AUS else "")
    naechster_polar = dt.datetime.now(TZ)
    while True:
        if AKTIV and dt.datetime.now(TZ) >= naechster_polar:
            naechster_polar = dt.datetime.now(TZ) + POLAR_TAKT
            polar()
        for pf in AKTIV:
            try:
                tagespost(pf, dt.datetime.now(TZ))
            except Exception as f:   # z. B. Platte voll: andere Plattformen und Alarm weiterlaufen lassen
                log(f"{pf}: {type(f).__name__}: {f}")
        time.sleep(60)


if __name__ == "__main__":
    main()
