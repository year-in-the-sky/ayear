#!/usr/bin/env python3
"""
baue_alles.py <CHARTS> <ZIEL> [--jahre J ...] [--orte data/orte.json] [--ohne-ereignisse] [--leeren] [--sponsors]

Baut die komplette Seite aus den Ergebnissen aller Jahre und Orte, so wie run_year.sh/run_ort.sh sie ablegen:
  <CHARTS>/<J>/                 HIMMEL_<J>.json, bahnen_<J>.json, SOFI_*.kml (oder dieselben in ergebnis/)
  <CHARTS>/<J>/<KUERZEL>/       CSV des Orts (Eingabe von ereignisse.py)
  <CHARTS>/<J>/<KUERZEL>/ergebnis/   PDF, KML, WEB_<KUERZEL>_<J>.json
  <CHARTS>/<J>/<KUERZEL>/ereignisse/ Ereigniskatalog (wird hier neu gerechnet, ausser --ohne-ereignisse)

Je Jahr und Ort (Orte aus der Ortsliste, ab "seit"): ereignisse.py, dann make_site.py; danach make_interaktiv.py
je Ort (Standardort /<J>/interaktiv/, weitere /<ort>/<J>/interaktiv/). make_site.py legt dabei /himmel/, Leaflet, Impressum, Sitemap und die Startseiten an.
Gibt es mehrere Jahre, laeuft make_site.py fuer die frueheren Jahre ein zweites Mal, damit deren Jahresleiste
die spaeteren Jahre kennt. ZIEL ist ein eigener Ordner (nicht das Git-Repo); veroeffentlicht wird mit
veroeffentlichen.sh. Nur Standardbibliothek.
"""
import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HIER = pathlib.Path(__file__).resolve().parent
TOOLS = HIER.parent / "tools"
PY = sys.executable


def lauf(*args):
    print("  $", " ".join(str(a) for a in args), flush=True)
    r = subprocess.run([PY, *map(str, args)], text=True, capture_output=True,
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"), encoding="utf-8", errors="replace")
    for z in (r.stdout + r.stderr).strip().splitlines()[-3:]:
        print("    " + z)
    if r.returncode:
        raise SystemExit(f"Fehler ({r.returncode}) in {args[0]}")


def erste(*pfade):
    return next((p for p in pfade if p.exists()), None)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("charts")
    ap.add_argument("ziel")
    ap.add_argument("--jahre", nargs="*", help="nur diese Jahre (Standard: alle Jahresordner in CHARTS)")
    ap.add_argument("--orte", default=str(HIER.parent.parent / "data" / "orte.json"))
    ap.add_argument("--ohne-ereignisse", action="store_true", help="vorhandene ereignisse/ unveraendert nehmen")
    ap.add_argument("--sponsors", action="store_true", help="Spendenlink (GitHub Sponsors) einblenden; Standard aus")
    ap.add_argument("--leeren", action="store_true", help="ZIEL vorher loeschen (nur wenn es eine gebaute Seite ist)")
    a = ap.parse_args()
    os.environ["AYEAR_SPONSORS"] = "1" if a.sponsors else "0"     # gilt fuer make_site.py und make_interaktiv.py
    charts, ziel, orte_pfad = pathlib.Path(a.charts), pathlib.Path(a.ziel), pathlib.Path(a.orte)
    liste = json.loads(orte_pfad.read_text(encoding="utf-8"))
    std = liste.get("standard") or liste["orte"][0]["id"]
    orte = sorted(liste["orte"], key=lambda o: o["id"] != std)
    if ziel.exists() and any(ziel.iterdir()):
        if not a.leeren:
            raise SystemExit(f"{ziel} ist nicht leer (--leeren loescht es vorher)")
        if not (ziel / ".nojekyll").exists() or (ziel / ".git").exists():
            raise SystemExit(f"{ziel} sieht nicht wie eine gebaute Seite aus; nicht geloescht")
        shutil.rmtree(ziel)
    ziel.mkdir(parents=True, exist_ok=True)
    jahre = sorted(a.jahre or [p.name for p in charts.iterdir() if p.is_dir() and re.fullmatch(r"\d{4}", p.name)])
    if not jahre:
        raise SystemExit(f"keine Jahresordner in {charts}")

    plan = []                                       # (jahr, ort, ordner, ergebnis-sammlung)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="ayear_bau_"))
    try:
        for j in jahre:
            jd = charts / j
            for o in orte:
                if int(o.get("seit", 0)) > int(j):
                    continue
                od = jd / o["kuerzel"]
                if not (od / "ergebnis").is_dir():
                    print(f"{j} {o['id']}: {od / 'ergebnis'} fehlt, uebersprungen")
                    continue
                # make_site liest PDF/KML aus einem Ordner: Ortsergebnisse plus die ortsunabhaengigen SOFI-KML
                sammel = tmp / j / o["id"]
                sammel.mkdir(parents=True)
                for p in (od / "ergebnis").iterdir():
                    shutil.copy2(p, sammel / p.name)
                for p in list(jd.glob("SOFI_*.kml")) + list((jd / "ergebnis").glob("SOFI_*.kml")):
                    if not (sammel / p.name).exists():
                        shutil.copy2(p, sammel / p.name)
                plan.append((j, o, od, sammel))
        if not plan:
            raise SystemExit("nichts zu bauen")

        print("== Ereignisse")
        for j, o, od, _ in plan:
            if a.ohne_ereignisse and (od / "ereignisse" / f"ereignisse_{o['id']}_{j}.json").exists():
                continue
            lauf(TOOLS / "ereignisse" / "ereignisse.py", od, j, od / "ereignisse", "--ort", o["id"], "--orte", orte_pfad)

        def seite(j, o, od, sammel):
            jd = charts / j
            himmel = erste(jd / f"bahnen_{j}.json", jd / "ergebnis" / f"bahnen_{j}.json")
            args = [HIER / "make_site.py", sammel, ziel, j, "--ort", o["id"], "--orte", orte_pfad,
                    "--ereignisse", od / "ereignisse"]
            if himmel:
                args += ["--himmel", himmel]
            lauf(*args)

        print("== Seiten")
        for x in plan:
            seite(*x)
        if len(jahre) > 1:
            print("== Jahresleisten der frueheren Jahre")
            for x in plan:
                if x[0] != jahre[-1]:
                    seite(*x)

        print("== Interaktiv")
        for j, o, od, _ in plan:
            web = od / "ergebnis" / f"WEB_{o['kuerzel']}_{j}.json"
            hj = erste(charts / j / f"HIMMEL_{j}.json", charts / j / "ergebnis" / f"HIMMEL_{j}.json")
            if web.exists() and hj:
                lauf(HIER / "make_interaktiv.py", web, hj, ziel, j, "--ort", o["id"], "--orte", orte_pfad)
            else:
                print(f"  {j}: WEB- oder HIMMEL-JSON fehlt, keine interaktive Seite")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # /himmel/orte.json ist eine feste Adresse: der Wyse-Container holt dort die Ortsliste
    ho = ziel / "himmel" / "orte.json"
    if not ho.exists() or ho.read_bytes() != orte_pfad.read_bytes():
        raise SystemExit(f"{ho} fehlt oder weicht von {orte_pfad} ab")
    # Skripte und Stile im Bau muessen den Quellen entsprechen (eine alte himmel.js hat schon einmal falsch gezeichnet)
    hw = HIER.parent / "tools" / "himmel" / "web"
    paare = [(hw / "himmel.js", ziel / "himmel" / "himmelansicht.js"), (hw / "himmel.css", ziel / "himmel" / "himmelansicht.css"),
             (HIER / "seite.js", ziel / "seite.js"), (HIER / "hintergrund.svg", ziel / "hintergrund.svg"),
             (HIER / "land110.json", ziel / "land110.json"), (HIER / "logo" / "logo.svg", ziel / "logo.svg"),
             (HIER / "logo" / "favicon.svg", ziel / "favicon.svg"), (HIER / "logo" / "og.png", ziel / "og.png")]
    if (ziel / "diagramme.js").exists():          # make_interaktiv.py legt sie in die Wurzel
        paare += [(hw / "himmel.js", ziel / "himmel.js"), (hw / "himmel.css", ziel / "himmel.css"),
                  (HIER / "diagramme.js", ziel / "diagramme.js"), (HIER / "diagramme.css", ziel / "diagramme.css")]
    for q, k in paare:
        mq, mk = (hashlib.md5(p.read_bytes()).hexdigest() if p.exists() else "fehlt" for p in (q, k))
        if mq != mk:
            raise SystemExit(f"{k} ({mk[:8]}) entspricht nicht {q} ({mq[:8]})")
        print(f"  {k.relative_to(ziel)}: {mk[:8]} = Quelle")
    if (ziel / "sat").exists():
        raise SystemExit(f"{ziel / 'sat'} darf es nicht geben (verdeckt die Project Page year-in-the-sky/sat)")
    n = groesse = 0
    for p in ziel.rglob("*"):
        if p.is_file():
            n += 1
            groesse += p.stat().st_size
    print(f"== Fertig: {ziel}, {n} Dateien, {groesse / 1e6:.1f} MB, Jahre {jahre}, "
          f"Orte {sorted({o['id'] for _, o, _, _ in plan})}")


if __name__ == "__main__":
    main()
