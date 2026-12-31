#!/usr/bin/env python3
"""Teilbau der ortsunabhaengigen Seiten ohne Jahresergebnisse: Startseiten, /himmel/, /impressum/, /heute/,
/sonnensystem/ und die gemeinsamen Dateien (seite.js, stil.css, himmel/himmelansicht.*), so wie make_site.main() sie schreibt.

    python3 teilbau_gemeinsam.py <PAGES_KLON> <ZIEL> [--orte data/orte.json]

Liest Jahreslisten und Bahndateien aus dem Pages-Klon (nur lesend) und schreibt nach <ZIEL> nur die neu gebauten
Dateien, mit gleichen relativen Pfaden. Zum Uebernehmen in den Klon: Dateien kopieren und gezielt committen.
Gedacht fuer kleine Aenderungen an make_site.py, seite.js oder himmel.js, ohne die ganze Seite neu zu bauen.
"""
import argparse
import pathlib
import shutil

import make_site as m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("klon")
    ap.add_argument("ziel")
    ap.add_argument("--orte", default=str(m.HIER.parent.parent / "data" / "orte.json"))
    a = ap.parse_args()
    klon, ziel = pathlib.Path(a.klon), pathlib.Path(a.ziel)
    m.lade_orte(a.orte)
    o = next(x for x in m.ORTE if x["id"] == m.STANDARD)
    m.setze_ort(o)
    m.ZIEL = klon / str(m.dt.date.today().year)       # Jahre fuer die Navigation (Planeten)
    (ziel / "himmel").mkdir(parents=True, exist_ok=True)
    m.schreibe_text(ziel / "seite.js", m.SEITE_JS)
    m.schreibe_text(ziel / "ort.js", m.ORT_JS)
    m.schreibe_text(ziel / "stil.css", m.CSS.strip() + "\n")
    hw = m.HIER.parent / "tools" / "himmel" / "web"
    shutil.copy2(hw / "himmel.js", ziel / "himmel" / "himmelansicht.js")
    shutil.copy2(hw / "himmel.css", ziel / "himmel" / "himmelansicht.css")
    jb = sorted(int(p.stem[7:]) for p in (klon / "himmel").glob("bahnen_*.json"))
    jd = sorted(int(p.stem[6:]) for p in (klon / "himmel").glob("daten_*.js"))
    m.schreibe_text(ziel / "himmel" / "index.html", m.himmelseite("de", jb, jd))
    m.schreibe_text(ziel / "en" / "himmel" / "index.html", m.himmelseite("en", jb, jd))
    gebaut = [x for x in m.ORTE if m.jahre_von(klon / m.praefix(x))]
    for x in gebaut:
        m.setze_ort(x)
        m.schreibe_text(ziel / m.OP / "index.html", m.startseite(klon, "de", gebaut))
        m.schreibe_text(ziel / m.OP / "en" / "index.html", m.startseite(klon, "en", gebaut))
    m.setze_ort(o)
    m.start_dateien(ziel)                             # /start/: start.css, start.js, Vorschaubilder
    for lang, ordner in (("de", ziel / "impressum"), ("en", ziel / "en" / "impressum")):
        m.schreibe_text(ordner / "index.html", m.impressum(lang))
    m.impressum_dateien(ziel)
    (ziel / "heute").mkdir(parents=True, exist_ok=True)
    for n in ("heute.js", "heute.css"):
        shutil.copy2(m.HIER / n, ziel / "heute" / n)
    for lang, ordner in (("de", ziel / "heute"), ("en", ziel / "en" / "heute")):
        m.schreibe_text(ordner / "index.html", m.heuteseite(lang, klon))
    m.himmelsjahr.dateien(m, klon, ziel)              # Neujahrsbeitrag /himmelsjahr-2027/
    m.wolken_dateien(ziel)                            # /wolken/ (Meteosat-Wolkenbild)
    if (m.SS / "sonnensystem.js").exists():          # Sonnensystem-Explorer (Daten aus data/sonnensystem)
        m.sonnensystem_dateien(ziel, klon)   # Geminiden-Daten aus den Ereignisdateien des Klons
    import make_welt                                  # Weltseiten und Stadtseiten
    make_welt.welt_dateien(ziel, klon)
    print("gebaut:", sorted(str(p.relative_to(ziel)) for p in ziel.rglob("*") if p.is_file()))


if __name__ == "__main__":
    main()
