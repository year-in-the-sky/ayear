#!/usr/bin/env python3
"""Taktgeber im Container: rechnet taeglich um 04:15 Europe/Berlin und veroeffentlicht nach year-in-the-sky/sat.

- Das Beobachtungswetter (wetter.py) wird alle 3 Stunden neu gerechnet, jeweils um hh:40 UTC zu den Stunden
  1, 4, 7, ..., 22, also gut eineinhalb Stunden nach den ICON-D2-Laeufen; danach wird ebenfalls veroeffentlicht.

- Polarlicht und Weltraumwetter (polarlicht.py) alle 30 Minuten um hh:25 und hh:55 UTC: Kp-Vorhersage (NOAA),
  Hp30/Hp60 (GFZ) und ein Sonnenwind-Stand (NOAA, nur Rueckfall; die Seite holt den Sonnenwind selbst jede Minute)
  nach weltraum.json. Erst wenn Kp (3 h zurueck bis 6 h voraus) mindestens 5 erreicht und es an einem Ort dunkel
  ist, kommt das OVATION-Raster dazu. Veroeffentlicht wird nur, wenn sich Kp, Hp30/Hp60 oder der Kurzfristteil
  geaendert haben (Fingerabdruck ohne Zeitstempel und ohne Sonnenwind), und hoechstens alle POLAR_ABSTAND Minuten.

- Im selben Takt prueft quellen.py alle externen Datenquellen (je eine leichte Anfrage) nach quellen-status.json,
  das das Impressum als Ampel zeigt. Dafuer wird zusaetzlich veroeffentlicht, wenn sich eine Ampel aendert oder
  der letzte Push laenger als QUELLEN_SPAETESTENS Minuten her ist (sonst zeigt das Impressum "Monitor offline").

- Einmal am Tag (erster Polarlicht-Takt ab SONNE_AB UTC) schreibt sonne_archiv.py (= tools/sonne/archiv.py) das
  Tagesarchiv der Sonnenbilder nach /daten/sonne-archiv; es geht als /sat/sonne-archiv/ mit dem naechsten Push raus
  (die Seite /sonne/ liest es dort). Bei Fehlern neuer Versuch im naechsten Takt.

- Beim Start wird sofort gerechnet, wenn der letzte Erfolg laenger als 20 h zurueckliegt (z. B. nach Neustart).
- Nach einem Fehler neuer Versuch nach einer Stunde.
- Veroeffentlicht wird nur, wenn SAT_REPO gesetzt ist und /schluessel/id_ed25519 existiert: ein einzelner
  Commit (ohne Vorgeschichte) wird auf main des Seiten-Repos gezwungen, damit die Historie nicht waechst.

Aufruf: python3 laufen.py            (Dauerbetrieb)
        python3 laufen.py --einmal   (einmal rechnen und veroeffentlichen)
        python3 laufen.py --einmal --ohne-push
        python3 laufen.py --wetter [--ohne-push]  (nur das Beobachtungswetter rechnen und veroeffentlichen)
        python3 laufen.py --polarlicht [--ohne-push]  (Polarlicht-Kurzfristteil und Quellen-Monitor, Push nur bei Bedarf)
        python3 laufen.py --quellen   (nur den Quellen-Monitor, ohne Push)
        python3 laufen.py --sonne     (Sonnen-Tagesarchiv jetzt schreiben, ohne Push)
        python3 laufen.py --baum <ordner>   (nur Seitenbaum aus dem letzten Ergebnis bauen, zum Ansehen)
"""
from __future__ import annotations

import datetime as dt
import hashlib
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
POLAR_ABSTAND = 25            # Minuten mindestens zwischen zwei Polarlicht-Veroeffentlichungen (Pages-Builds schonen)
QUELLEN_SPAETESTENS = 90      # Minuten: spaetestens dann wieder pushen, damit quellen-status.json frisch bleibt
SONNE = DATEN / "sonne-archiv"
SONNE_AB = (0, 40)            # UTC: Bild von 00:00 UTC ist dann bei SDO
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


def fingerabdruck() -> str:
    """Was sich fuer die Seite inhaltlich aendert: Kp, Hp30/Hp60 und der Kurzfristteil je Ort, ohne Zeitstempel
    und ohne den Sonnenwind-Stand (der aendert sich jede Minute und ist nur Rueckfall)."""
    teile = []
    try:
        w = json.loads((AUS / "weltraum.json").read_text(encoding="utf-8"))
        teile.append([w.get("kp"), w.get("hp30"), w.get("hp60")])
    except (OSError, ValueError):
        teile.append(None)
    for p in sorted(AUS.glob("*/polarlicht.json")):
        try:
            j = json.loads(p.read_text(encoding="utf-8")).get("jetzt")
        except (OSError, ValueError):
            j = None
        if j:
            j = {k: v for k, v in j.items() if k != "sonnenwind"}
        teile.append([p.parent.name, j])
    return hashlib.sha256(json.dumps(teile, sort_keys=True).encode("utf-8")).hexdigest()[:16]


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
    text = text.replace("{{JAHR}}", str(min(max(dt.date.today().year, 2026), 2040)))   # Navigation: Planeten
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
    for name in ("weltraum.json", "quellen-status.json"):
        if (AUS / name).exists():
            shutil.copy2(AUS / name, baum / name)
    if (SONNE / "index.json").exists():
        shutil.copytree(SONNE, baum / "sonne-archiv")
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
    # jeder Push nimmt weltraum.json mit: Fingerabdruck und Zeit fuer den Polarlicht-Check merken
    merke(polar_fingerabdruck=fingerabdruck(), polar_push=dt.datetime.now(dt.timezone.utc).isoformat())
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


def quellen_pruefen() -> list | None:
    """Quellen-Monitor: schreibt AUS/quellen-status.json, gibt die Ampeln zurueck (None bei Fehler)."""
    try:
        import quellen
        AUS.mkdir(parents=True, exist_ok=True)
        pfad = str(AUS / "quellen-status.json")
        stand = quellen.lauf(quellen.lade(pfad))
        quellen.schreibe(stand, pfad)
    except Exception as e:                   # der Monitor darf den Polarlicht-Takt nie stoppen
        log("WARNUNG im Quellen-Monitor:", e)
        return None
    rot = [q["id"] for q in stand["quellen"] if q["ampel"] != "gruen"]
    log("Quellen:", "alle gruen" if not rot else "nicht gruen: " + ", ".join(rot))
    return [list(x) for x in quellen.ampeln(stand)]


def sonnenarchiv(erzwingen: bool = False) -> bool:
    """Tagesarchiv der Sonnenbilder einmal am Tag; True, wenn sich index.json geaendert hat."""
    jetzt = dt.datetime.now(dt.timezone.utc)
    heute = jetzt.date().isoformat()
    if not erzwingen and (zustand().get("sonne_tag") == heute or (jetzt.hour, jetzt.minute) < SONNE_AB):
        return False
    skript = HIER / "sonne_archiv.py"
    if not skript.exists():
        return False
    idx = SONNE / "index.json"
    vorher = idx.read_bytes() if idx.exists() else b""
    r = subprocess.run([sys.executable, str(skript), str(SONNE)])
    if r.returncode != 0:
        log("WARNUNG im Sonnenarchiv (naechster Takt versucht es wieder)")
        return False
    neu = idx.read_bytes() if idx.exists() else b""
    # erst als erledigt merken, wenn das heutige Bild drin ist; sonst im naechsten Takt noch einmal
    try:
        tage = json.loads(neu.decode("utf-8")).get("tage", [])
        if tage and tage[-1].get("datum") == heute:
            merke(sonne_tag=heute)
    except ValueError:
        pass
    return neu != vorher


def polar_lauf(push: bool = True) -> bool:
    """Weltraumwetter, Kurzfristteil und Quellen-Monitor neu; veroeffentlicht nur bei Aenderungen und nicht zu oft."""
    z = zustand()
    ok = polarlicht_rechnen()                # auch bei Fehler (z. B. Kp fehlt) kann weltraum.json neu sein
    if not ok:
        log("WARNUNG im Polarlicht-Check (Teile fehlen)")
    ampeln = quellen_pruefen()
    sonne_neu = sonnenarchiv()
    jetzt = dt.datetime.now(dt.timezone.utc)
    fa = fingerabdruck()
    try:
        zuletzt = dt.datetime.fromisoformat(z.get("polar_push", ""))
    except ValueError:
        zuletzt = None
    frueh = zuletzt is not None and jetzt - zuletzt < dt.timedelta(minutes=POLAR_ABSTAND)
    gruende = []
    if fa != z.get("polar_fingerabdruck"):
        gruende.append("Weltraumwetter")
    if sonne_neu:
        gruende.append("Sonnenarchiv")
    if ampeln is not None and ampeln != z.get("quellen_ampeln"):
        gruende.append("Quellen-Ampel")
    if ampeln is not None and (zuletzt is None or jetzt - zuletzt > dt.timedelta(minutes=QUELLEN_SPAETESTENS)):
        gruende.append("Quellen-Stand")
    if not gruende:
        log("Polarlicht/Weltraumwetter und Quellen unveraendert, kein Push")
    elif frueh:
        log(", ".join(gruende), "geaendert, aber letzter Push vor weniger als", POLAR_ABSTAND, "min")
    elif push:
        if not veroeffentlichen(" + ".join(gruende)):
            return False
        if ampeln is not None:
            merke(quellen_ampeln=ampeln)
    merke(polar_aktiv=polarlicht_aktiv(), polar_erfolg=jetzt.isoformat())
    return ok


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
    if "--sonne" in sys.argv:
        sonnenarchiv(erzwingen=True)
        sys.exit(0 if (SONNE / "index.json").exists() else 1)
    if "--quellen" in sys.argv:
        sys.exit(0 if quellen_pruefen() is not None else 1)
    if "--polarlicht" in sys.argv:
        sys.exit(0 if polar_lauf(push="--ohne-push" not in sys.argv) else 1)
    if "--einmal" in sys.argv:
        sys.exit(0 if ein_lauf(push="--ohne-push" not in sys.argv) else 1)
    dauerbetrieb()
