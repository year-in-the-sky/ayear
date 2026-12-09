#!/usr/bin/env python3
"""
make_interaktiv.py <WEB_JSON> <HIMMEL_JSON> <SEITEN_ORDNER> <JAHR> [--ort <id>] [--orte data/orte.json]

Baut die interaktive Seite eines Jahres, deutsch und englisch:
  <SEITEN_ORDNER>/<JAHR>/interaktiv/index.html      deutsch
  <SEITEN_ORDNER>/<JAHR>/en/interaktiv/index.html   englisch
  <SEITEN_ORDNER>/<JAHR>/daten/<WEB_JSON>           Daten aus tools/web/export_web.py
  <SEITEN_ORDNER>/<JAHR>/daten/<HIMMEL_JSON>        Daten aus tools/himmel/export.py
  <SEITEN_ORDNER>/diagramme.js, diagramme.css       Diagramme (eigenes SVG, ohne Fremdbibliothek)
  <SEITEN_ORDNER>/himmel.js, himmel.css             HimmelAnsicht (tools/himmel/web)
Weitere Orte (--ort ungleich "standard" der Ortsliste) liegen unter <SEITEN_ORDNER>/<ort>/<JAHR>/..., Daten dort in
<ort>/<JAHR>/daten/; JS/CSS bleiben in der Wurzel. Namen und Zeitzone kommen aus der Ortsliste.
Stil und Fusszeile kommen aus make_site.py. Nur Standardbibliothek.
"""
import argparse
import hashlib
import html
import json
import pathlib
import re
import shutil

import make_site as MS

HIER = pathlib.Path(__file__).resolve().parent
HIMMEL_WEB = HIER.parent / "tools" / "himmel" / "web"
DATEIEN = [(HIER, "diagramme.js"), (HIER, "diagramme.css"), (HIMMEL_WEB, "himmel.js"), (HIMMEL_WEB, "himmel.css")]


TEXT = {
    "de": dict(titel="Year in the Sky {j} – interaktiv",
               unter="Planeten, Himmel zum Datum und Mondkalender {j} für {name}",
               proto="Die Daten stammen aus denselben Rechnungen wie die PDFs "
                     "(NAIF SPICE, JPL DE442), Ort {ort}. Uhrzeiten in {zone}.",
               sicht="Sichtbarkeit der Planeten",
               sicht_text="Wann stehen die Planeten am Nachthimmel? Fahren Sie mit der Maus über einen Tag (am Handy: tippen) "
                          "für Auf- und Untergänge, Helligkeit, Dämmerung und Mondphase. Planeten lassen sich einzeln an- und ausschalten.",
               himmel="Himmel zum Datum",
               himmel_text="Der Himmel über {name} mit Sternen, Mond und Planeten. Tag oben wählen, Uhrzeit mit dem Regler; "
                           "die Adresse merkt sich den Zeitpunkt zum Weitergeben.",
               mond="Mondkalender",
               zurueck="Jahresseite {j}", andere="English", andere_url="../../en/interaktiv/"),
    "en": dict(titel="Year in the Sky {j} – interactive",
               unter="Planets, sky by date and Moon calendar {j} for {name}",
               proto="The data come from the same computations as the PDFs "
                     "(NAIF SPICE, JPL DE442), site {ort}. Times in {zone}.",
               sicht="Visibility of the planets",
               sicht_text="When are the planets in the night sky? Hover over a day (on a phone: tap) for rise and set times, "
                          "brightness, twilight and Moon phase. Switch planets on and off individually.",
               himmel="Sky by date",
               himmel_text="The sky above {name} with stars, the Moon and planets. Pick a day above, set the time with the slider; "
                           "the address keeps the moment for sharing.",
               mond="Moon calendar",
               zurueck="Year page {j}", andere="Deutsch", andere_url="../../../interaktiv/"),
}


def kurz_hash(p):
    return hashlib.md5(pathlib.Path(p).read_bytes()).hexdigest()[:8]


MEZ_ZONEN = {"Europe/Berlin", "Europe/Vienna", "Europe/Zurich", "Europe/Copenhagen", "Europe/Amsterdam",
             "Europe/Brussels", "Europe/Paris", "Europe/Prague", "Europe/Warsaw", "Europe/Rome", "Europe/Madrid",
             "Europe/Oslo", "Europe/Stockholm", "Europe/Luxembourg", "Europe/Budapest", "CET"}


def ort_aus_liste(pfad, ort_id):
    """Eintrag aus data/orte.json (id oder kuerzel; None = Standardort) und ob er der Standardort ist"""
    d = json.loads(pathlib.Path(pfad).read_text(encoding="utf-8"))
    ort_id = ort_id or d["standard"]
    o = next((o for o in d["orte"] if ort_id in (o["id"], o["kuerzel"])), None)
    if o is None:
        raise SystemExit(f"Ort {ort_id} fehlt in {pfad}")
    return o, o["id"] == d["standard"]


def zonen_text(tz, lang):
    if tz in MEZ_ZONEN:
        return "MEZ/MESZ" if lang == "de" else "CET/CEST"
    return f"Ortszeit ({tz})" if lang == "de" else f"local time ({tz})"


def seite(lang, j, web_url, himmel_url, ort, v, eingebettet=None, name="Kiel", tz="Europe/Berlin", extra=0, op=""):
    """v: {datei: kurzer Hash} fuer ?v=; eingebettet: (web_json, himmel_json) als Text oder None;
    name: kurzer Ortsname fuer Fliesstext, extra: zusaetzliche Ordnertiefe (1 fuer /<ort>/<J>/),
    op: URL-Praefix des Orts fuer die Navigation ("" in der Wurzel, sonst "<id>/")"""
    t = {k: (x.replace("{name}", name).replace("{zone}", zonen_text(tz, lang)) if isinstance(x, str) else x)
         for k, x in TEXT[lang].items()}
    tiefe = (3 if lang == "en" else 2) + extra
    pre = "../" * tiefe
    s = MS.T[lang]
    andere = "../../interaktiv/" if lang == "en" else "../en/interaktiv/"
    jahr_url = "../"
    daten = ""
    if eingebettet:
        daten = (f'<script type="application/json" id="hb-daten">{eingebettet[0]}</script>'
                 f'<script type="application/json" id="hb-himmel-daten">{eingebettet[1]}</script>')
    # Kopf wie auf der uebrigen Seite: Navigation (Start, Jahre, Himmel, Satelliten, Sprache) und Logo (make_site.seite);
    # der Sprachlink traegt hb-sprache, damit diagramme.js den Zeitpunkt (?t=) mitgibt
    nav = MS.kopfnav(s, lang, tiefe, "planeten", andere, op=op, planeten_jahr=j).replace(f'<a href="{andere}" lang=', f'<a class="hb-sprache" href="{andere}" lang=', 1)
    inhalt = (f'<header><div class="innen">{nav}<h1>{html.escape(t["titel"].format(j=j))}</h1>'
              f'<p>{html.escape(t["unter"].format(j=j))} · '
              f'<a href="{jahr_url}">{html.escape(t["zurueck"].format(j=j))}</a></p></div></header>'
              f'<main id="inhalt"><div id="hb" data-json="{web_url}" data-himmel="{himmel_url}">'
              f'<p class="hb-proto">{html.escape(t["proto"].format(ort=ort))}</p>'
              f'<h2>{t["sicht"]}</h2><p>{html.escape(t["sicht_text"])}</p><div id="hb-sicht"></div>'
              f'<h2 id="hb-himmel">{t["himmel"]}</h2><p>{html.escape(t["himmel_text"])}</p><div id="hb-himmel-box"></div>'
              f'<h2>{t["mond"]}</h2><div id="hb-mond"></div>'
              + daten
              + '</div></main>' + MS.fusszeile(s, lang, tiefe, f' {s["standort"]}: {html.escape(ort)}.'))
    # Kopf (Favicons, stil.css, seite.js, Logo im Titel) aus make_site.seite
    zusatz = (f'<link rel="stylesheet" href="{pre}himmel.css?v={v["himmel.css"]}">\n'
              f'<link rel="stylesheet" href="{pre}diagramme.css?v={v["diagramme.css"]}">\n'
              f'<script src="{pre}himmel.js?v={v["himmel.js"]}" defer></script>\n'
              f'<script src="{pre}diagramme.js?v={v["diagramme.js"]}" defer></script>\n')
    return MS.seite(t["titel"].format(j=j), lang, inhalt, s, tiefe, meta='<meta name="robots" content="noindex">',
                    kopf_zusatz=zusatz)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("json")
    ap.add_argument("himmel")
    ap.add_argument("ordner")
    ap.add_argument("jahr", type=int)
    ap.add_argument("--site", default=None, help="Ortsname im Text; Standard kurz_* bzw. lang_* aus der Ortsliste")
    ap.add_argument("--ort", default=None, help="id oder kuerzel aus der Ortsliste; Standard: deren standard")
    ap.add_argument("--orte", default=str(HIER.parent.parent / "data" / "orte.json"))
    ap.add_argument("--eingebettet", action="store_true",
                    help="Daten, CSS und JS in die HTML schreiben (Test ohne Webserver, file://)")
    a = ap.parse_args()
    wurzel = pathlib.Path(a.ordner)
    if pathlib.Path(a.orte).exists():
        eintrag, standard = ort_aus_liste(a.orte, a.ort)
    elif a.ort:
        raise SystemExit(f"Ortsliste fehlt: {a.orte}")
    else:
        eintrag, standard = {"name_de": "Kiel", "name_en": "Kiel", "tz": "Europe/Berlin"}, True
    o = wurzel if standard else wurzel / eintrag["id"]       # Seiten und Daten des Orts
    extra = 0 if standard else 1
    j = a.jahr
    (o / str(j) / "daten").mkdir(parents=True, exist_ok=True)
    v = {}
    for ordner, name in DATEIEN:
        shutil.copyfile(ordner / name, wurzel / name)
        v[name] = kurz_hash(wurzel / name)
    if not (wurzel / "stil.css").exists():            # Testordner ohne die uebrige Seite
        (wurzel / "stil.css").write_text(MS.CSS.strip() + "\n", encoding="utf-8", newline="\n")
        if (HIER / "hintergrund.svg").exists():
            shutil.copyfile(HIER / "hintergrund.svg", wurzel / "hintergrund.svg")
        (wurzel / "seite.js").write_text(MS.SEITE_JS, encoding="utf-8", newline="\n")
        if MS.LOGO.exists():                           # Logo und Favicons wie make_site in die Wurzel
            for p in MS.LOGO.glob("*"):
                shutil.copyfile(p, wurzel / p.name)
    ziele = []
    for quelle in (a.json, a.himmel):
        ziel = o / str(j) / "daten" / pathlib.Path(quelle).name
        shutil.copyfile(quelle, ziel)
        ziele.append(ziel)
    for lang in ("de", "en"):
        tiefe_daten = "../daten/" if lang == "de" else "../../daten/"
        web_url, himmel_url = (f"{tiefe_daten}{z.name}?v={kurz_hash(z)}" for z in ziele)
        pfad = o / str(j) / ("en/" if lang == "en" else "") / "interaktiv" / "index.html"
        pfad.parent.mkdir(parents=True, exist_ok=True)
        einb = tuple(z.read_text(encoding="utf-8").replace("</", "<\\/") for z in ziele) if a.eingebettet else None
        site = a.site or eintrag.get(f"kurz_{lang}") or eintrag.get(f"lang_{lang}") or "Kiel"
        text = seite(lang, j, web_url, himmel_url, site, v, einb, eintrag.get(f"name_{lang}", "Kiel"),
                     eintrag.get("tz", "Europe/Berlin"), extra, "" if standard else f"{eintrag['id']}/")
        if a.eingebettet:            # alles in eine Datei: laeuft per Doppelklick ohne Webserver
            pre = "../" * ((3 if lang == "en" else 2) + extra)
            text = re.sub(r'<link rel="stylesheet" href="[^"]*stil\.css[^"]*">',
                          lambda _: "<style>" + MS.CSS.replace("url(hintergrund.svg", f"url({pre}hintergrund.svg") + "</style>", text)
            for name in ("himmel", "diagramme"):
                css = (wurzel / f"{name}.css").read_text(encoding="utf-8")
                js = (wurzel / f"{name}.js").read_text(encoding="utf-8").replace("</script", "<\\/script")
                text = re.sub(rf'<link rel="stylesheet" href="[^"]*{name}\.css[^"]*">', lambda _: "<style>" + css + "</style>", text)
                text = re.sub(rf'<script src="[^"]*{name}\.js[^"]*" defer></script>', "", text)
                text = text.replace("</body>", "<script>" + js + "</script>\n</body>")
        pfad.write_text(text, encoding="utf-8", newline="\n")
        print("geschrieben:", pfad)


if __name__ == "__main__":
    main()
