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

- Einmal in der Woche (erster Polarlicht-Takt ab SONNE_AB UTC, SSYS_TAGE nach dem letzten Erfolg) holt
  sonnensystem.py (= tools/sonnensystem/sonnensystem.py) Bahnen von Raumsonden, Monden und Kleinkoerpern bei JPL
  nach /daten/sonnensystem; sie gehen als /sat/sonnensystem/ raus (der Explorer /sonnensystem/ nimmt die neuere
  Fassung von dort oder von der Hauptseite). Teilerfolg (Exitcode 3) oder Fehler: neuer Versuch am naechsten Tag.

- Im Polarlicht-Takt holt asteroiden.py alle AST_STUNDEN die nahen Vorbeifluege (NASA CNEOS) nach asteroiden.json
  (Seite /asteroiden/ und Bot); bei Fehlern bleibt die alte Datei, der naechste Takt versucht es wieder.

- Beim Start wird sofort gerechnet, wenn der letzte Erfolg laenger als 20 h zurueckliegt (z. B. nach Neustart).
- Nach einem Fehler neuer Versuch nach einer Stunde.
- Veroeffentlicht wird nur, wenn SAT_REPO gesetzt ist und /schluessel/id_ed25519 existiert: ein einzelner
  Commit (ohne Vorgeschichte) wird auf main des Seiten-Repos gezwungen, damit die Historie nicht waechst.

Aufruf: python3 laufen.py            (Dauerbetrieb)
        python3 laufen.py --einmal   (einmal rechnen und veroeffentlichen)
        python3 laufen.py --einmal --ohne-push
        python3 laufen.py --wetter [--ohne-push]  (nur das Beobachtungswetter rechnen und veroeffentlichen)
        python3 laufen.py --sonnensystem   (Sonnensystem-Bahnen sofort neu holen, ohne Push)
        python3 laufen.py --polarlicht [--ohne-push]  (Polarlicht-Kurzfristteil und Quellen-Monitor, Push nur bei Bedarf)
        python3 laufen.py --quellen   (nur den Quellen-Monitor, ohne Push)
        python3 laufen.py --sonne     (Sonnen-Tagesarchiv jetzt schreiben, ohne Push)
        python3 laufen.py --asteroiden (nahe Vorbeifluege jetzt holen, ohne Push)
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
AST_STUNDEN = 4               # so oft die Liste der nahen Asteroiden neu holen
WETTER_UTC = (1, 40)          # erste Stunde und Minute in UTC, dann alle 3 Stunden
POLAR_MIN = (25, 55)          # Minuten jeder Stunde (UTC) fuer den Polarlicht-Check
POLAR_ABSTAND = 25            # Minuten mindestens zwischen zwei Polarlicht-Veroeffentlichungen (Pages-Builds schonen)
QUELLEN_SPAETESTENS = 90      # Minuten: spaetestens dann wieder pushen, damit quellen-status.json frisch bleibt
SONNE = DATEN / "sonne-archiv"
SSYS = DATEN / "sonnensystem"
SSYS_TAGE = 7                 # Abstand der Sonnensystem-Laeufe in Tagen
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


def skript(name: str, *args, zeit_s: int = 900) -> int:
    """Teilskript mit Zeitgrenze ausfuehren; ein haengendes Skript blockiert so nie den ganzen Takt.
    Rueckgabe: Exitcode (0 gut, 3 teilweise), -1 bei Zeitueberschreitung oder Startfehler."""
    try:
        return subprocess.run([sys.executable, str(HIER / name), *args], timeout=zeit_s).returncode
    except subprocess.TimeoutExpired:
        log(f"FEHLER: {name} nach {zeit_s} s abgebrochen")
    except OSError as e:
        log(f"FEHLER: {name} nicht gestartet: {e}")
    return -1


def rechnen() -> int:
    """0 alles gerechnet, 3 teilweise (einzelne Satelliten/Orte ausgelassen), sonst Fehler"""
    return skript("sat.py", "--aus", str(AUS), "--daten", str(DATEN), zeit_s=3600)


def wetter_rechnen() -> int:
    """0 alle Orte, 3 nur ein Teil der Orte, sonst Fehler"""
    return skript("wetter.py", "--aus", str(AUS), "--daten", str(DATEN))


def polarlicht_rechnen() -> bool:
    return skript("polarlicht.py", "--aus", str(AUS)) == 0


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
                    *args], cwd=cwd, env=env, check=True, timeout=300)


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
    for name in ("weltraum.json", "quellen-status.json", "asteroiden.json"):
        if (AUS / name).exists():
            shutil.copy2(AUS / name, baum / name)
    if (SONNE / "index.json").exists():
        shutil.copytree(SONNE, baum / "sonne-archiv")
    if sonnensystem_gut():
        (baum / "sonnensystem").mkdir()
        for name in ("missionen.json", "koerper.json"):
            shutil.copy2(SSYS / name, baum / "sonnensystem" / name)
    orte = json.loads((AUS / "orte.json").read_text(encoding="utf-8"))["orte"]
    for o in orte:
        if not all((AUS / o["id"] / n).exists() for n in ("satelliten.json", "transits.geojson", "ueberfluege.json", "spuren.json")):
            log(f"WARNUNG: Ort {o['id']} unvollstaendig, nicht veroeffentlicht")   # die anderen Orte gehen trotzdem raus
            continue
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
        git("init", "-q", "-b", "main", cwd=baum)
        git("add", "-A", cwd=baum)
        git("commit", "-q", "-m", f"{was}, Satelliten Stand {stand}", cwd=baum)
        git("push", "-q", "--force", REPO, "main", cwd=baum)
    except Exception as e:  # noqa: BLE001  das Ergebnis bleibt liegen; der naechste Polarlicht-Takt pusht nach
        log("FEHLER beim Veroeffentlichen (wird nachgeholt):", e)
        merke(push_offen=True)
        return False
    merke(push_offen=False)
    log("veroeffentlicht:", was, stand)
    # jeder Push nimmt weltraum.json mit: Fingerabdruck und Zeit fuer den Polarlicht-Check merken
    merke(polar_fingerabdruck=fingerabdruck(), polar_push=dt.datetime.now(dt.timezone.utc).isoformat())
    return True


def ein_lauf(push: bool = True) -> str:
    """'gut', 'teil' (einzelne Satelliten oder Orte ausgelassen, Rest veroeffentlicht) oder 'fehler'.
    Ein fehlgeschlagener Push zaehlt nicht als Rechenfehler: er wird im Polarlicht-Takt nachgeholt."""
    log("Rechnung beginnt")
    rc = rechnen()
    if rc not in (0, 3):
        log("FEHLER in der Rechnung")
        merke(letzter_fehler=dt.datetime.now(dt.timezone.utc).isoformat())
        return "fehler"
    if wetter_rechnen() in (0, 3):           # Wetter gleich mitnehmen; Fehler hier stoppen die Satelliten nicht
        merke(wetter_erfolg=dt.datetime.now(dt.timezone.utc).isoformat())
    if push:
        veroeffentlichen("Satelliten" if rc == 0 else "Satelliten (teilweise)")
    merke(letzter_erfolg=dt.datetime.now(dt.timezone.utc).isoformat())
    return "gut" if rc == 0 else "teil"


def wetter_lauf(push: bool = True) -> str:
    """'gut', 'teil' (einige Orte fehlen, spaeter noch einmal) oder 'fehler'"""
    log("Wetter beginnt")
    rc = wetter_rechnen()
    if rc not in (0, 3):
        log("FEHLER im Wetter")
        merke(wetter_fehler=dt.datetime.now(dt.timezone.utc).isoformat())
        return "fehler"
    if push:
        veroeffentlichen("Wetter")
    merke(wetter_erfolg=dt.datetime.now(dt.timezone.utc).isoformat())
    return "gut" if rc == 0 else "teil"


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
    if not (HIER / "sonne_archiv.py").exists():
        return False
    idx = SONNE / "index.json"
    vorher = idx.read_bytes() if idx.exists() else b""
    if skript("sonne_archiv.py", str(SONNE), zeit_s=600) != 0:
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


def sonnensystem_gut() -> bool:
    """Beide Sonnensystem-Dateien da, lesbar und plausibel (sonst wird nichts davon veroeffentlicht)."""
    try:
        m = json.loads((SSYS / "missionen.json").read_text(encoding="utf-8"))
        k = json.loads((SSYS / "koerper.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return (m.get("v") == 1 and k.get("v") == 1 and len(m.get("missionen", [])) >= 5
            and len(k.get("planeten", [])) == 8 and len(k.get("monde", [])) >= 10)


def sonnensystem(erzwingen: bool = False) -> bool:
    """Sonnensystem-Bahnen einmal pro Woche; True, wenn sich eine der Dateien geaendert hat."""
    jetzt = dt.datetime.now(dt.timezone.utc)
    heute = jetzt.date().isoformat()
    z = zustand()
    if not erzwingen:
        if (jetzt.hour, jetzt.minute) < SONNE_AB or z.get("ssys_versuch") == heute:
            return False
        try:
            if jetzt.date() - dt.date.fromisoformat(z.get("ssys_tag", "")) < dt.timedelta(days=SSYS_TAGE):
                return False
        except ValueError:
            pass
    if not (HIER / "sonnensystem.py").exists():
        return False
    merke(ssys_versuch=heute)                 # hoechstens ein Versuch pro Tag, auch wenn JPL hakt
    namen = ("missionen.json", "koerper.json")
    vorher = [(SSYS / n).read_bytes() if (SSYS / n).exists() else b"" for n in namen]
    rc = skript("sonnensystem.py", str(SSYS), zeit_s=900)
    if rc == 0 and sonnensystem_gut():
        merke(ssys_tag=heute)
        log("Sonnensystem: Bahnen neu")
    else:
        log(f"WARNUNG im Sonnensystem-Lauf (Exitcode {rc}, morgen neuer Versuch)")
    nachher = [(SSYS / n).read_bytes() if (SSYS / n).exists() else b"" for n in namen]
    return nachher != vorher and sonnensystem_gut()


def asteroiden(erzwingen: bool = False) -> bool:
    """Nahe Vorbeifluege alle AST_STUNDEN; True, wenn sich die Liste (ohne Zeitstempel) geaendert hat."""
    if not (HIER / "asteroiden.py").exists():
        return False
    jetzt = dt.datetime.now(dt.timezone.utc)
    zuletzt = zeitpunkt(zustand(), "ast_zeit")
    if not erzwingen and zuletzt and jetzt - zuletzt < dt.timedelta(hours=AST_STUNDEN, minutes=-10):
        return False

    def inhalt():
        try:
            d = json.loads((AUS / "asteroiden.json").read_text(encoding="utf-8"))
            return [d.get("vorbei"), d.get("kommt")]
        except (OSError, ValueError):
            return None
    vorher = inhalt()
    if skript("asteroiden.py", str(AUS / "asteroiden.json"), zeit_s=600) != 0:
        log("WARNUNG Asteroiden (naechster Takt versucht es wieder)")
        return False
    merke(ast_zeit=jetzt.isoformat())
    return inhalt() != vorher


def polar_lauf(push: bool = True) -> bool:
    """Weltraumwetter, Kurzfristteil und Quellen-Monitor neu; veroeffentlicht nur bei Aenderungen und nicht zu oft."""
    z = zustand()
    ok = polarlicht_rechnen()                # auch bei Fehler (z. B. Kp fehlt) kann weltraum.json neu sein
    if not ok:
        log("WARNUNG im Polarlicht-Check (Teile fehlen)")
    ampeln = quellen_pruefen()
    sonne_neu = sonnenarchiv()
    ssys_neu = sonnensystem()
    ast_neu = asteroiden()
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
    if ssys_neu:
        gruende.append("Sonnensystem")
    if ast_neu:
        gruende.append("Asteroiden")
    if ampeln is not None and ampeln != z.get("quellen_ampeln"):
        gruende.append("Quellen-Ampel")
    if ampeln is not None and (zuletzt is None or jetzt - zuletzt > dt.timedelta(minutes=QUELLEN_SPAETESTENS)):
        gruende.append("Quellen-Stand")
    if z.get("push_offen"):
        gruende.append("nachgeholt")
        frueh = False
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


def zeitpunkt(z: dict, schluessel: str) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(z[schluessel])
    except (KeyError, TypeError, ValueError):
        return None


NACHRECHNEN = dt.timedelta(hours=2, minutes=10)   # nach Teilerfolg: dann sind die Bahndaten (2-h-Cache) neu
NACHRECHNEN_MAX = 2                                # hoechstens so oft je Tag, danach erst wieder um 04:15


def sicher(name: str, aufgabe, *args):
    """Ein Takt darf nie den Dauerbetrieb beenden: unerwartete Fehler protokollieren und weiter."""
    try:
        return aufgabe(*args)
    except Exception as e:  # noqa: BLE001
        log(f"FEHLER (unerwartet) in {name}: {type(e).__name__}: {e}")
        return "fehler"


def dauerbetrieb():
    jetzt = dt.datetime.now(dt.timezone.utc)
    z = zustand()
    faellig = jetzt
    t = zeitpunkt(z, "letzter_erfolg")
    if t and jetzt - t < dt.timedelta(hours=20):
        faellig = naechster_termin(jetzt)
    w_faellig = jetzt
    t = zeitpunkt(z, "wetter_erfolg")
    if t and jetzt - t < dt.timedelta(hours=3):
        w_faellig = naechster_wettertermin(jetzt)
    p_faellig = naechster_polartermin(jetzt)
    nachrechnungen = 0
    while True:
        log("naechster Lauf:", faellig.astimezone(ZONE).strftime("%Y-%m-%d %H:%M"),
            "| Wetter:", w_faellig.astimezone(ZONE).strftime("%Y-%m-%d %H:%M"))
        naechst = min(faellig, w_faellig, p_faellig)
        # in kurzen Stuecken schlafen, damit Uhrsprung oder Ruhezustand nicht den Termin verschieben
        while dt.datetime.now(dt.timezone.utc) < naechst:
            time.sleep(min(600.0, max(1.0, (naechst - dt.datetime.now(dt.timezone.utc)).total_seconds())))
        jetzt = dt.datetime.now(dt.timezone.utc)
        if jetzt >= faellig:
            planmaessig = faellig.astimezone(ZONE).hour == UHRZEIT[0] and faellig.astimezone(ZONE).minute == UHRZEIT[1]
            if planmaessig:
                nachrechnungen = 0
            erg = sicher("Satelliten", ein_lauf)       # rechnet das Wetter mit
            jetzt = dt.datetime.now(dt.timezone.utc)
            if erg == "gut" or (erg == "teil" and nachrechnungen >= NACHRECHNEN_MAX):
                faellig = naechster_termin(jetzt)
            elif erg == "teil":                      # ausgelassene Teile spaeter mit neuen Bahndaten noch einmal
                nachrechnungen += 1
                faellig = min(jetzt + NACHRECHNEN, naechster_termin(jetzt))
            else:
                faellig = jetzt + dt.timedelta(hours=1)
            if erg != "fehler":
                w_faellig = naechster_wettertermin(jetzt)
        elif jetzt >= w_faellig:
            erg = sicher("Wetter", wetter_lauf)
            jetzt = dt.datetime.now(dt.timezone.utc)
            if erg == "gut":
                w_faellig = naechster_wettertermin(jetzt)
            else:                                    # Fehler oder fehlende Orte: in 45 min noch einmal
                w_faellig = min(jetzt + dt.timedelta(minutes=45), naechster_wettertermin(jetzt))
        elif jetzt >= p_faellig:
            sicher("Polarlicht", polar_lauf)         # Fehler: einfach zum naechsten Termin wieder
        if jetzt >= p_faellig:
            p_faellig = naechster_polartermin(dt.datetime.now(dt.timezone.utc))


if __name__ == "__main__":
    DATEN.mkdir(parents=True, exist_ok=True)
    if "--baum" in sys.argv:
        print(baue_baum(Path(sys.argv[sys.argv.index("--baum") + 1])))
        sys.exit(0)
    if "--wetter" in sys.argv:
        sys.exit(0 if wetter_lauf(push="--ohne-push" not in sys.argv) != "fehler" else 1)
    if "--sonne" in sys.argv:
        sonnenarchiv(erzwingen=True)
        sys.exit(0 if (SONNE / "index.json").exists() else 1)
    if "--sonnensystem" in sys.argv:
        sonnensystem(erzwingen=True)
        sys.exit(0 if sonnensystem_gut() else 1)
    if "--asteroiden" in sys.argv:
        asteroiden(erzwingen=True)
        sys.exit(0 if (AUS / "asteroiden.json").exists() else 1)
    if "--quellen" in sys.argv:
        sys.exit(0 if quellen_pruefen() is not None else 1)
    if "--polarlicht" in sys.argv:
        sys.exit(0 if polar_lauf(push="--ohne-push" not in sys.argv) else 1)
    if "--einmal" in sys.argv:
        sys.exit(0 if ein_lauf(push="--ohne-push" not in sys.argv) != "fehler" else 1)
    dauerbetrieb()
