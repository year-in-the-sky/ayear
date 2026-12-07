#!/usr/bin/env python3
"""Taktgeber im Container: rechnet taeglich um 04:15 Europe/Berlin und veroeffentlicht nach year-in-the-sky/sat.

- Das Beobachtungswetter (wetter.py) wird alle 3 Stunden neu gerechnet, jeweils um hh:40 UTC zu den Stunden
  1, 4, 7, ..., 22, also gut eineinhalb Stunden nach den ICON-D2-Laeufen; danach wird ebenfalls veroeffentlicht.

- Polarlicht (polarlicht.py) alle 30 Minuten um hh:25 und hh:55 UTC: holt nur die kleine Kp-Vorhersage von NOAA. Erst wenn
  Kp (3 h zurueck bis 6 h voraus) mindestens 5 erreicht und es an einem Ort dunkel ist, kommt das OVATION-Raster dazu
  und es wird veroeffentlicht; einmal noch, wenn die Lage wieder ruhig ist (Kurzfristteil leeren). Sonst kein Push.

- Beim Start wird sofort gerechnet, wenn der letzte Erfolg laenger als 20 h zurueckliegt (z. B. nach Neustart).
- Nach einem Fehler neuer Versuch nach einer Stunde.
- Veroeffentlicht wird nur, wenn SAT_REPO gesetzt ist und /schluessel/id_ed25519 existiert: ein einzelner
  Commit (ohne Vorgeschichte) wird auf main des Seiten-Repos gezwungen, damit die Historie nicht waechst.

Aufruf: python3 laufen.py            (Dauerbetrieb)
        python3 laufen.py --einmal   (einmal rechnen und veroeffentlichen)
        python3 laufen.py --einmal --ohne-push
        python3 laufen.py --wetter [--ohne-push]  (nur das Beobachtungswetter rechnen und veroeffentlichen)
        python3 laufen.py --polarlicht [--ohne-push]  (nur den Polarlicht-Kurzfristteil, Push nur bei Bedarf)
        python3 laufen.py --baum <ordner>   (nur Seitenbaum aus dem letzten Ergebnis bauen, zum Ansehen)
"""
from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

HIER = Path(__file__).resolve().parent
DATEN = Path(os.environ.get("SAT_DATEN", "/daten"))
AUS = DATEN / "aus"
ZUSTAND = DATEN / "zustand.json"
SCHLUESSEL = Path(os.environ.get("SAT_SCHLUESSEL", "/schluessel/id_ed25519"))
REPO = os.environ.get("SAT_REPO", "").strip()
ZONE = ZoneInfo("Europe/Berlin")
UHRZEIT = (4, 15)
WETTER_UTC = (1, 40)          # erste Stunde und Minute in UTC, dann alle 3 Stunden
POLAR_MIN = (25, 55)          # Minuten jeder Stunde (UTC) fuer den Polarlicht-Check
KNOWN_HOSTS = HIER / "known_hosts"


def log(*a):
    print(dt.datetime.now(ZONE).strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


def zustand() -> dict:
    try:
        return json.loads(ZUSTAND.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def merke(**werte):
    z = zustand()
    z.update(werte)
    ZUSTAND.write_text(json.dumps(z, indent=1), encoding="utf-8", newline="\n")


def rechnen() -> bool:
    r = subprocess.run([sys.executable, str(HIER / "sat.py"), "--aus", str(AUS), "--daten", str(DATEN)])
    return r.returncode == 0


def wetter_rechnen() -> bool:
    r = subprocess.run([sys.executable, str(HIER / "wetter.py"), "--aus", str(AUS), "--daten", str(DATEN)])
    return r.returncode == 0


def polarlicht_rechnen() -> bool:
    r = subprocess.run([sys.executable, str(HIER / "polarlicht.py"), "--aus", str(AUS)])
    return r.returncode == 0


def polarlicht_aktiv() -> bool:
    """Hat irgendein Ort einen Kurzfristteil (OVATION) in polarlicht.json?"""
    for p in AUS.glob("*/polarlicht.json"):
        try:
            if json.loads(p.read_text(encoding="utf-8")).get("jetzt"):
                return True
        except (OSError, ValueError):
            pass
    return False


def git(*args, cwd: Path):
    env = dict(os.environ)
    env["GIT_SSH_COMMAND"] = (f"ssh -i {SCHLUESSEL} -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes "
                              f"-o UserKnownHostsFile={KNOWN_HOSTS}")
    subprocess.run(["git", "-c", "user.name=year-in-the-sky-sat", "-c", "user.email=sat@year-in-the-sky.invalid",
                    *args], cwd=cwd, env=env, check=True)


def seite(vorlage: Path, ziel: Path, ort: dict, tiefe: int):
    """index.html aus der Vorlage: Ortsname einsetzen, Pfade zu sat.js/sat.css auf die Ordnertiefe stellen."""
    text = vorlage.read_text(encoding="utf-8")
    text = text.replace("{{ORT_DE}}", ort["name_de"]).replace("{{ORT_EN}}", ort["name_en"])
    text = text.replace("{{PFAD}}", ort["pfad"]).replace("{{WURZEL}}", "../" * tiefe)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(text, encoding="utf-8", newline="\n")


def baue_baum(baum: Path) -> str:
    """Seitenbaum: Standardort in der Wurzel, weitere Orte unter /<id>/, je mit en/."""
    if baum.exists():
        shutil.rmtree(baum)
    baum.mkdir(parents=True)
    for name in ("sat.js", "wetter.js", "sat.css", "logo.svg", "favicon.svg", "favicon-16.png", "favicon-32.png", "apple-touch-icon.png"):
        shutil.copy2(HIER / "web" / name, baum / name)
    shutil.copytree(HIER / "web" / "leaflet", baum / "leaflet")   # Karte ohne fremdes CDN
    for name in ("bahnen.json", "orte.json"):
        shutil.copy2(AUS / name, baum / name)
    orte = json.loads((AUS / "orte.json").read_text(encoding="utf-8"))["orte"]
    for o in orte:
        rel = "" if o["standard"] else o["id"] + "/"
        ziel = baum / rel
        ziel.mkdir(parents=True, exist_ok=True)
        for name in ("satelliten.json", "transits.geojson", "ueberfluege.json", "spuren.json"):
            shutil.copy2(AUS / o["id"] / name, ziel / name)
        for name in ("wetter.json", "polarlicht.json"):
            if (AUS / o["id"] / name).exists():
                shutil.copy2(AUS / o["id"] / name, ziel / name)
        o = dict(o, pfad="sat/" + rel)
        tiefe = 0 if o["standard"] else 1
        seite(HIER / "web" / "index.html", ziel / "index.html", o, tiefe)
        seite(HIER / "web" / "en" / "index.html", ziel / "en" / "index.html", o, tiefe + 1)
    (baum / ".nojekyll").write_text("", encoding="utf-8")
    return json.loads((AUS / "bahnen.json").read_text(encoding="utf-8"))["erzeugt"]


def veroeffentlichen(was: str = "Satelliten") -> bool:
    if not REPO or not SCHLUESSEL.exists():
        log("Veroeffentlichen aus (SAT_REPO oder Schluessel fehlt); Ergebnis liegt in", AUS)
        return True
    baum = DATEN / "veroeffentlichung"
    try:
        stand = baue_baum(baum)
    except OSError as e:
        log("FEHLER beim Bauen des Seitenbaums:", e)
        return False
    try:
        git("init", "-q", "-b", "main", cwd=baum)
        git("add", "-A", cwd=baum)
        git("commit", "-q", "-m", f"{was}, Satelliten Stand {stand}", cwd=baum)
        git("push", "-q", "--force", REPO, "main", cwd=baum)
    except subprocess.CalledProcessError as e:
        log("FEHLER beim Veroeffentlichen:", e)
        return False
    log("veroeffentlicht:", was, stand)
    return True


def ein_lauf(push: bool = True) -> bool:
    log("Rechnung beginnt")
    if not rechnen():
        log("FEHLER in der Rechnung")
        merke(letzter_fehler=dt.datetime.now(dt.timezone.utc).isoformat())
        return False
    if wetter_rechnen():                     # Wetter gleich mitnehmen; Fehler hier stoppen die Satelliten nicht
        merke(wetter_erfolg=dt.datetime.now(dt.timezone.utc).isoformat())
    if push and not veroeffentlichen():
        merke(letzter_fehler=dt.datetime.now(dt.timezone.utc).isoformat())
        return False
    merke(letzter_erfolg=dt.datetime.now(dt.timezone.utc).isoformat())
    return True


def wetter_lauf(push: bool = True) -> bool:
    log("Wetter beginnt")
    if not wetter_rechnen():
        log("FEHLER im Wetter")
        merke(wetter_fehler=dt.datetime.now(dt.timezone.utc).isoformat())
        return False
    if push and not veroeffentlichen("Wetter"):
        merke(wetter_fehler=dt.datetime.now(dt.timezone.utc).isoformat())
        return False
    merke(wetter_erfolg=dt.datetime.now(dt.timezone.utc).isoformat())
    return True


def polar_lauf(push: bool = True) -> bool:
    """Kurzfristteil neu; veroeffentlicht nur, wenn er etwas zeigt oder gerade geleert wurde."""
    vorher = bool(zustand().get("polar_aktiv"))
    if not polarlicht_rechnen():
        log("FEHLER im Polarlicht-Check")
        return False
    jetzt_aktiv = polarlicht_aktiv()
    if (jetzt_aktiv or vorher) and push and not veroeffentlichen("Polarlicht"):
        return False
    merke(polar_aktiv=jetzt_aktiv, polar_erfolg=dt.datetime.now(dt.timezone.utc).isoformat())
    return True


def naechster_polartermin(jetzt: dt.datetime) -> dt.datetime:
    u = jetzt.astimezone(dt.timezone.utc).replace(second=0, microsecond=0)
    for k in range(0, 121):
        t = u + dt.timedelta(minutes=k)
        if t.minute in POLAR_MIN and t > jetzt:
            return t
    return u + dt.timedelta(minutes=30)


def naechster_wettertermin(jetzt: dt.datetime) -> dt.datetime:
    u = jetzt.astimezone(dt.timezone.utc)
    t = u.replace(hour=WETTER_UTC[0], minute=WETTER_UTC[1], second=0, microsecond=0) - dt.timedelta(days=1)
    while t <= u:
        t += dt.timedelta(hours=3)
    return t


def naechster_termin(jetzt: dt.datetime) -> dt.datetime:
    lokal = jetzt.astimezone(ZONE)
    ziel = lokal.replace(hour=UHRZEIT[0], minute=UHRZEIT[1], second=0, microsecond=0)
    if ziel <= lokal:
        ziel = (lokal + dt.timedelta(days=1)).replace(hour=UHRZEIT[0], minute=UHRZEIT[1], second=0, microsecond=0)
    return ziel


def dauerbetrieb():
    jetzt = dt.datetime.now(dt.timezone.utc)
    z = zustand()
    faellig = jetzt
    if z.get("letzter_erfolg") and jetzt - dt.datetime.fromisoformat(z["letzter_erfolg"]) < dt.timedelta(hours=20):
        faellig = naechster_termin(jetzt)
    w_faellig = jetzt
    if z.get("wetter_erfolg") and jetzt - dt.datetime.fromisoformat(z["wetter_erfolg"]) < dt.timedelta(hours=3):
        w_faellig = naechster_wettertermin(jetzt)
    p_faellig = naechster_polartermin(jetzt)
    while True:
        log("naechster Lauf:", faellig.astimezone(ZONE).strftime("%Y-%m-%d %H:%M"),
            "| Wetter:", w_faellig.astimezone(ZONE).strftime("%Y-%m-%d %H:%M"))
        naechst = min(faellig, w_faellig, p_faellig)
        # in kurzen Stuecken schlafen, damit Uhrsprung oder Ruhezustand nicht den Termin verschieben
        while dt.datetime.now(dt.timezone.utc) < naechst:
            time.sleep(min(600.0, max(1.0, (naechst - dt.datetime.now(dt.timezone.utc)).total_seconds())))
        jetzt = dt.datetime.now(dt.timezone.utc)
        if jetzt >= faellig:
            if ein_lauf():                   # rechnet das Wetter mit
                faellig = naechster_termin(dt.datetime.now(dt.timezone.utc))
                w_faellig = naechster_wettertermin(dt.datetime.now(dt.timezone.utc))
            else:
                faellig = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1)
        elif jetzt >= w_faellig:
            if wetter_lauf():
                w_faellig = naechster_wettertermin(dt.datetime.now(dt.timezone.utc))
            else:
                w_faellig = min(dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=45),
                                naechster_wettertermin(dt.datetime.now(dt.timezone.utc)))
        elif jetzt >= p_faellig:
            polar_lauf()                     # Fehler: einfach zum naechsten Termin wieder
        if jetzt >= p_faellig:
            p_faellig = naechster_polartermin(dt.datetime.now(dt.timezone.utc))


if __name__ == "__main__":
    DATEN.mkdir(parents=True, exist_ok=True)
    if "--baum" in sys.argv:
        print(baue_baum(Path(sys.argv[sys.argv.index("--baum") + 1])))
        sys.exit(0)
    if "--wetter" in sys.argv:
        sys.exit(0 if wetter_lauf(push="--ohne-push" not in sys.argv) else 1)
    if "--polarlicht" in sys.argv:
        sys.exit(0 if polar_lauf(push="--ohne-push" not in sys.argv) else 1)
    if "--einmal" in sys.argv:
        sys.exit(0 if ein_lauf(push="--ohne-push" not in sys.argv) else 1)
    dauerbetrieb()
