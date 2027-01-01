#!/usr/bin/env python3
"""
make_welt.py - Weltseite mit Globus in vier Sprachen und Stadtseiten (Konzept: KONZEPT_WELTWEIT.md)

    python3 make_welt.py <PAGES_KLON> <ZIEL>        nur diese Seiten bauen (liest himmel/bahnen_*.json aus dem Klon)

Aus make_site.py kommen Kopf, Fuss und Navigation der deutschen und englischen Fassung. Spanisch und Franzoesisch gibt
es nur hier; ihre uebrigen Links zeigen auf die englischen Seiten. Texte: welt/texte.json und welt/staedte_texte.json,
gerechnete Angaben der Stadtseiten: welt/staedte_<J>.json (node welt/staedte.mjs <J>).
"""
import datetime as dt
import hashlib
import json
import pathlib
import re
import shutil
import sys

import make_site as m

WELT = m.HIER / "welt"
TEXTE = json.loads((WELT / "texte.json").read_text(encoding="utf-8"))
NAMEN = json.loads((WELT / "namen.json").read_text(encoding="utf-8"))
SPRACHEN = ("de", "en", "es", "fr", "pt", "ru", "zh", "ja", "hi", "ar")
RTL = ("ar",)
OG_LOCALE = {"de": "de_DE", "en": "en_GB", "es": "es_ES", "fr": "fr_FR", "pt": "pt_BR", "ru": "ru_RU",
             "zh": "zh_CN", "ja": "ja_JP", "hi": "hi_IN", "ar": "ar_AR"}
WURZEL = "../../"                                  # en/world/, es/mundo/, fr/monde-entier/; welt/ liegt eine Ebene hoeher
e_ = m.e_


def vers(p):
    return hashlib.md5(p.read_bytes()).hexdigest()[:8] if p.exists() else "0"


# Bieten wir die Browsersprache selbst an, soll der Browser nicht uebersetzen (aus „trayectoria“ wurde „Karriereweg“); Rueckweg ist die Sprachwahl
KEIN_UEBERSETZER = ('<script>(function(){var l=(navigator.languages&&navigator.languages[0]||navigator.language||"").slice(0,2).toLowerCase();'
                    f'if("{" ".join(TEXTE)}".split(" ").indexOf(l)<0)return;var h=document.documentElement,m=document.createElement("meta");'
                    'h.setAttribute("translate","no");h.classList.add("notranslate");m.name="google";m.content="notranslate";document.head.appendChild(m)})()</script>\n')


S_NAV = {"de": "Sprachen", "en": "Languages", "es": "Idiomas", "fr": "Langues", "pt": "Idiomas", "ru": "Языки", "zh": "语言",
         "ja": "言語", "hi": "भाषाएँ", "ar": "اللغات"}


def tiefe_von(pfad):
    return pfad.count("/")


def meta(titel, beschr, pfade, lang):
    """Canonical, hreflang nur zwischen vorhandenen Fassungen ({sprache: pfad}), x-default Englisch, OpenGraph"""
    og = f"{m.BASIS}welt/og.jpg?v={hashlib.md5((WELT / 'og.jpg').read_bytes()).hexdigest()[:8]}"
    alt = "".join(f'<link rel="alternate" hreflang="{k}" href="{m.BASIS}{p}">\n' for k, p in pfade.items())
    return (f'<meta name="description" content="{e_(beschr)}">\n<link rel="canonical" href="{m.BASIS}{pfade[lang]}">\n{alt}'
            f'<link rel="alternate" hreflang="x-default" href="{m.BASIS}{pfade["en"]}">\n'
            f'<meta property="og:title" content="{e_(titel)}">\n<meta property="og:description" content="{e_(beschr)}">\n'
            f'<meta property="og:url" content="{m.BASIS}{pfade[lang]}">\n<meta property="og:type" content="website">\n'
            f'<meta property="og:site_name" content="Year in the Sky">\n<meta property="og:locale" content="{OG_LOCALE[lang]}">\n'
            f'<meta property="og:image" content="{og}">\n<meta property="og:image:width" content="1200">\n'
            f'<meta property="og:image:height" content="630">\n<meta name="twitter:card" content="summary_large_image">')


def nav(lang, pfade, aktiv="welt"):
    """Hauptnavigation; am Ende je ein Link auf die anderen Sprachfassungen (data-sprache: app.js haengt den Ort an)"""
    tiefe = tiefe_von(pfade[lang])
    pre, x = "../" * tiefe, TEXTE[lang]
    if lang in ("de", "en"):
        k = m.kopfnav(m.T[lang], lang, tiefe, aktiv, "@@", op="")
        k = re.sub(r'<a href="@@".*?</a></nav>', "", k)
    else:
        en, da, ei = pre + "en/", "" if aktiv == "welt" else pre + x["pfad"], pre + lang + "/"      # eigene Abschnitte in der eigenen Sprache
        punkte = [(x["n_nacht"], da + "#nacht"), (x["n_wetter"], da + "#wetter"), (x["planeten"], da + "#planeten"), (x["pjK"], da + "#planetenjahr"), (x["n_sat"], da + "#sat"), (x["n_karte"], da + "#himmel"), (x["jahrK"], da + "#jahr")]
        mehr = [(x["n_heute"], ei + "heute/", "heute"), (x["n_himmel"], ei + "himmel/", "himmel"), (x["n_sonne"], ei + "sonne/", "sonne"), (x["n_ss"], ei + "sonnensystem/", "sonnensystem"), (x["n_start"], en, "")]
        k = (f'<nav class="kopfnav" aria-label="{x["nav"]}">' + "".join(f'<a href="{u}">{e_(n)}</a>' for n, u in punkte)
             + f'<details class="w-menue"><summary>{x["n_mehr"]}</summary><div>' + "".join(f'<a href="{u}" hreflang="{lang if s else "en"}"{" aria-current=\"page\"" if s == aktiv else ""}>{e_(n)}</a>' for n, u, s in mehr) + "</div></details>")
    return k + sprachmenue(lang, pfade) + "</nav>"


def sprachmenue(lang, pfade):
    """Links auf die anderen Sprachfassungen {sprache: pfad}; bei vielen Sprachen als Aufklappmenue"""
    pre = "../" * tiefe_von(pfade[lang])
    andere = "".join(f'<a href="{pre}{p}" lang="{s}" hreflang="{s}" data-sprache>{TEXTE[s]["sprachname"]}</a>'
                     for s, p in pfade.items() if s != lang)
    if len(pfade) > 4:                              # viele Sprachen: eigene Zeile
        return f'<details class="w-menue w-sprachen"><summary>{TEXTE[lang]["sprachname"]}</summary><div role="group" aria-label="{S_NAV[lang]}">{andere}</div></details>'
    return andere


# Ort der vier gemeinsamen Seiten, solange niemand einen gewaehlt hat (de, en: Kiel)
START = {"es": "madrid", "fr": "paris", "pt": "sao-paulo", "ru": "moskau", "zh": "peking", "ja": "tokio", "hi": "neu-delhi", "ar": "kairo"}


def startort(lang):
    o = next(o for o in json.loads((m.HIER.parent.parent / "data" / "himmel" / "weltorte.json").read_text(encoding="utf-8"))["orte"] if o["id"] == START[lang])
    return {"id": o["id"], "name": NAMEN[lang].get(o["id"]) or o["name_en"], "lat": o["lat"], "lon": o["lon"], "tz": o["tz"]}


def paket_v(lang):
    return hashlib.md5(json.dumps(himmelspaket(lang), ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()[:8]


def umsprache(s, lang):
    """Rahmen einer englisch gebauten Seite (make_site.seite) in der Sprache lang"""
    x = TEXTE[lang]
    return (s.replace('<html lang="en">', f'<html lang="{lang}"{" dir=\"rtl\"" if lang in RTL else ""}>', 1)
             .replace('<a class="logo" href="../../en/"', f'<a class="logo" href="../../{x["pfad"]}"', 1).replace('aria-label="Home page"', f'aria-label="{x["startseite"]}"', 1)
             .replace(f'<a class="sprung" href="#inhalt">{m.T["en"]["sprung"]}</a>', f'<a class="sprung" href="#inhalt">{x["sprung"]}</a>', 1)
             .replace("</title>", "</title>\n" + KEIN_UEBERSETZER.strip(), 1))


def fuss(lang, tiefe):
    if lang in ("de", "en"):
        return m.fusszeile(m.T[lang], lang, tiefe)
    x, en = TEXTE[lang], "../" * tiefe + "en/"
    return (f'<footer class="fuss">{e_(x["quellen"])}<br><a href="{en}" hreflang="en">{e_(x["n_start"])}</a> · '
            f'<a href="{en}impressum/" hreflang="en">{e_(x["n_impressum"])}</a> · <a href="{m.REPO_CODE}">GitHub</a> · '
            f'<a rel="me" href="{m.MASTODON}">Mastodon</a> · <a href="{m.BLUESKY}">Bluesky</a></footer>')


def rahmen(lang, pfade, titel, h1, intro, inhalt, beschr, js="", aktiv="welt"):
    tiefe, x = tiefe_von(pfade[lang]), TEXTE[lang]
    k = (f'<header><div class="innen">{nav(lang, pfade, aktiv)}<h1>{e_(h1)}</h1><p>{e_(intro)}</p></div></header>'
         f'<main id="inhalt">{inhalt}</main>{fuss(lang, tiefe)}')
    css = KEIN_UEBERSETZER
    css += '<meta name="format-detection" content="telephone=no,address=no,date=no"><meta name="chrome" content="nointentdetection">\n' + f'<link rel="stylesheet" href="{"../" * tiefe}welt/welt.css?v={vers(WELT / "welt.css")}">\n'
    basis = lang if lang in ("de", "en") else "en"
    s = m.seite(f"{titel} | Year in the Sky", basis, k, m.T[basis], tiefe, meta(titel, beschr, pfade, lang), js, css)
    if basis != lang:
        s = (s.replace('<html lang="en">', f'<html lang="{lang}"{" dir=\"rtl\"" if lang in RTL else ""}>', 1).replace('aria-label="Home page"', f'aria-label="{x["startseite"]}"', 1)
             .replace(f'<a class="sprung" href="#inhalt">{m.T["en"]["sprung"]}</a>', f'<a class="sprung" href="#inhalt">{x["sprung"]}</a>', 1))
    return s


def js_json(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def weltseite(lang, jahre):
    pfade = {s: TEXTE[s]["pfad"] for s in SPRACHEN}
    x, pre = TEXTE[lang], "../" * tiefe_von(pfade[lang])
    st = staedte_liste(lang)
    staedte = (f'<h2>{x["staedte"]}</h2><p>{x["staedteIntro"]}</p><ul class="w-staedte">'
               + "".join(f'<li><a href="{pre}{p}">{e_(n)}</a></li>' for n, p in st) + "</ul>") if st else ""
    inhalt = f"""<noscript><p class="hinweis">{x["noscript"]}</p></noscript>
<div class="w-info" id="w-sprachinfo" role="status" hidden></div>
<div class="w-suchzeile"><div class="w-suchfeld"><label for="w-suche">{x["suche"]}<input id="w-suche" type="text" role="combobox" aria-expanded="false" aria-controls="w-treffer" aria-autocomplete="list" autocomplete="off" spellcheck="false" placeholder="{e_(x["sucheHilfe"])}"></label>
<button type="button" id="w-meiner">{x["meiner"]}</button><ul id="w-treffer" role="listbox" aria-label="{x["suche"]}" hidden></ul></div>
<label class="w-folge"><input type="checkbox" id="w-sprachfolge" checked> {x["spFolgt"]}</label></div>
<p id="w-meldung" role="status"></p>
<div class="w-kopf"><div class="w-links"><div class="w-globusbox"><canvas id="w-bild" aria-hidden="true"></canvas><canvas id="w-globus" tabindex="0" role="application" aria-label="{e_(x["globus"])}"></canvas>
<div class="w-zoom"><button type="button" id="w-plus" aria-label="{x["groesser"]}">+</button><button type="button" id="w-minus" aria-label="{x["kleiner"]}">−</button></div></div>
<div class="w-globusleiste"><details class="w-ebenenbox"><summary>{x["ebenen"]}</summary><div id="w-ebenen"></div></details><button type="button" id="w-zumort">{x["zumOrt"]}</button><button type="button" id="w-erde">{x["ganzeErde"]}</button></div>
<p class="leise">{e_(x["bedienung"])}</p><p class="leise" id="w-zonenerkl" hidden>{e_(x["zonenErkl"])}</p><p class="leise" id="w-zonehier" hidden></p><p class="leise" id="w-sw" hidden></p><p class="leise" id="w-iss"></p></div>
<div class="w-rechts" id="nacht"><div class="w-ort" id="w-ort"></div></div></div>
<div class="w-nachtwahl"><p><b id="w-tag">{x["heuteNacht"]}</b> <span id="w-nachtkopf"></span></p><div class="w-datum"><button type="button" id="w-zurueck" aria-label="{x["zurueck"]}">‹</button><input type="date" id="w-datum" aria-label="{x["datum"]}" min="{jahre[0]}-01-01" max="{jahre[-1]}-12-31"><button type="button" id="w-vor" aria-label="{x["vor"]}">›</button><button type="button" id="w-heutek">{x["heute"]}</button></div></div>
<h2 id="wetter">{x["wetter"]}</h2><p class="w-kontext"></p><div id="w-wetter"></div>
<h2 id="planeten">{x["sonne"]} · {x["mond"]} · {x["planeten"]}</h2><p class="w-kontext"></p><div id="w-nacht"></div>
<h2 id="planetenjahr"><span id="w-pjtitel">{x["pjK"]}</span></h2><p><label>{x["jahrW"]} <select id="w-pjwahl">{"".join(f"<option>{j}</option>" for j in jahre)}</select></label></p><div id="w-pj"></div>
<h2 id="sat">{x["sat"]}</h2><p class="w-kontext"></p><p>{e_(x["satIntro"])}</p><div id="w-sat"></div>
<h2 id="himmel">{x["himmel"]}</h2><p>{e_(x["himmelIntro"])}</p>
<div class="w-regler"><label for="w-zeit">{x["himmelZeit"]}</label><input type="range" id="w-zeit" step="1"><output id="w-zeittext" for="w-zeit"></output></div><p id="w-fluginfo" role="status"></p>
<div id="w-karte-box"><svg id="w-karte" role="img" aria-label="{x["himmel"]}"></svg><p id="w-klaedt">{x["himmelLaedt"]}</p></div>
<p><a id="w-gross" href="{pre}{"" if lang == "de" else lang + "/"}himmel/">{e_(x["himmelGross"])}</a><br><a id="w-heute" href="{pre}{"" if lang == "de" else lang + "/"}heute/">{e_(x["heuteLink"])}</a></p>
<h2 id="jahr"><span id="w-jahrtitel">{x["jahrK"]}</span></h2><p><label>{x["jahrW"]} <select id="w-jahrwahl">{"".join(f"<option>{j}</option>" for j in jahre)}</select></label></p><div id="w-jahr"></div>
{staedte}<details class="w-text"><summary>{x["details"]}</summary>{"".join(f"<p>{e_(a)}</p>" for a in x["wie"])}<p class="leise">{e_(x["datenschutz"])}</p><p class="leise">{e_(x["quellen"])}</p></details>
<div id="w-toast" role="status" aria-live="polite" hidden></div>"""
    heim = {s: [TEXTE[s]["spNeu"], TEXTE[s]["spWeiter"]] for s in SPRACHEN if s != lang}
    hjs = m.HIER.parent / "tools" / "himmel" / "web"
    karten_v = "" if lang in ("de", "en") else hashlib.md5(json.dumps(himmelspaket(lang), ensure_ascii=False).encode("utf-8")).hexdigest()[:8]
    js = (f'<link rel="stylesheet" href="{pre}himmel/himmelansicht.css?v={vers(hjs / "himmel.css")}">\n'
          f'<script>window.WELT = {{sprache: "{lang}", wurzel: "{pre}", jahre: {json.dumps(jahre)}, texte: {js_json(x)}, namen: {js_json(NAMEN.get(lang, {}))}, heim: {js_json(heim)}, jahrjs: "{pre}welt/jahr.js?v={vers(WELT / "jahr.js")}", kartenV: "{karten_v}"}};</script>\n'
          f'<script src="{pre}himmel/himmelansicht.js?v={vers(hjs / "himmel.js")}"></script>\n'
          f'<script src="{pre}welt/welt.js?v={vers(WELT / "welt.js")}"></script>')
    return rahmen(lang, pfade, x["titel"], x["h1"], x["introKurz"], inhalt, x["beschreibung"], js)


# ---------------------------------------------------------------- Stadtseiten
STEXTE = json.loads((WELT / "staedte_texte.json").read_text(encoding="utf-8"))
SDATEI = max(WELT.glob("staedte_2*.json"))               # juengstes gerechnetes Jahr
SDATEN = json.loads(SDATEI.read_text(encoding="utf-8"))
STAEDTE = {s["id"]: s for s in SDATEN["staedte"]}


def stadt_pfad(lang, i):
    return TEXTE[lang]["pfad"] + STEXTE[lang]["orte"][i]["slug"] + "/"


def stadt_name(lang, i):
    return STAEDTE[i]["namen"][lang]


def datum(lang, d, jahr=True, kurz=False):
    j, mo, t = (int(v) for v in d.split("-"))
    n = STEXTE[lang]["kurz" if kurz else "monate"][mo - 1]
    if lang == "es" and not kurz:
        return f"{t} de {n}" + (f" de {j}" if jahr else "")
    return f"{'1er' if lang == 'fr' and t == 1 else t} {n}" + (f" {j}" if jahr else "")


def zahl(lang, x, n=0):
    s = f"{x:.{n}f}"
    return (s if lang == "en" else s.replace(".", ",")).replace("-", "−")


def und(lang, l):
    return l[0] if len(l) == 1 else ", ".join(l[:-1]) + STEXTE[lang]["und"] + l[-1]


def tabelle(kopf, zeilen, klasse=""):
    k = "".join(f'<th scope="col">{e_(x)}</th>' for x in kopf)
    z = "".join("<tr>" + "".join(f'<th scope="row">{c}</th>' if i == 0 else f"<td>{c}</td>" for i, c in enumerate(r)) + "</tr>" for r in zeilen)
    return f'<div class="w-rollt" tabindex="0" role="region" aria-label="{e_(kopf[0])}"><table class="w-tab {klasse}"><thead><tr>{k}</tr></thead><tbody>{z}</tbody></table></div>'


def stadtseite(lang, i):
    x, s, j = STEXTE[lang], STAEDTE[i], SDATEN["jahr"]
    o, ort = x["orte"][i], stadt_name(lang, i)
    pfade = {l: stadt_pfad(l, i) for l in ("en", "es", "fr") if i in STEXTE[l]["orte"]}
    pre, welt = "../" * tiefe_von(pfade[lang]), "../"
    f = lambda k, **w: e_(x[k].format(ort=ort, j=j, **w))
    spanne = lambda a, b: f"{a}–{b}"
    # Dunkelheit
    dunkel = tabelle(x["dK"], [[x["monate"][q["m"] - 1], q["aufgang"] or "–", q["untergang"] or "–",
                                spanne(q["dunkelAb"], q["dunkelBis"]) if q["dunkelAb"] else f'<span class="leise">{x["nieDunkel"]}</span>',
                                f'{q["mittag"]}°', f'{q["monatDunkel"]} h', f'{q["monatOhneMond"]} h'] for q in s["monate"]])
    od = s["ohneDunkel"]
    dunkel += f'<p>{f("ohneDunkel", a=datum(lang, od[0], False), b=datum(lang, od[1], False), n=od[2])}</p>' if od else ""
    dunkel += f'<p>{f("zenit", a=datum(lang, s["zenit"][0], False), b=datum(lang, s["zenit"][1], False))}</p>' if len(s["zenit"]) == 2 else ""
    # Planeten
    pl = tabelle([x["dK"][0], *x["planeten"].values()], [[x["monate"][q["m"] - 1]] + [
        f'{spanne(v["von"], v["bis"])}<small>{v["hoch"]}°</small>' if v else "–" for v in (q["planeten"][p] for p in x["planeten"])] for q in s["monate"]])
    # Finsternisse
    def zeit(p, tag):
        z = p["z"] if p["d"] == tag else f'{p["z"]} ({datum(lang, p["d"], False, True)})'
        return f'{z}<small>{e_(x["hoch"].format(h=p["h"]) if p["oben"] else x["unterH"])}</small>'

    def finsternis(q, sonne):
        # Totalitaet ganz unter dem Horizont: am Ort ist nur eine partielle Mondfinsternis zu sehen (wie in jahr.js)
        voll = q.get("totalVon") and any(q[k]["oben"] for k in ("totalVon", "max", "totalBis"))
        art = f'{x["art"]["partial" if q.get("totalVon") and not voll else q["art"]]}' + (f'<small>{x["prozent"].format(p=q["bedeckt"])}</small>' if sonne and q["art"] != "total" and q["max"]["oben"] else "")
        if q.get("zentralVon") and q["art"] == "total":
            art += f'<small>{x["sofiDauer"].format(a=q["zentralVon"]["z"], m=q["zentralSek"] // 60, s=q["zentralSek"] % 60)}</small>'
        if voll:
            m = lambda p: p["z"] if p["oben"] else f'{p["z"]} ({x["unterH"]})'
            art += f'<small>{e_(x["mofiDauer"].format(a=m(q["totalVon"]), b=m(q["totalBis"])))}</small>'
        t = q["beginn"]["d"]
        return [datum(lang, t), art, zeit(q["beginn"], t), zeit(q["max"], t), zeit(q["ende"], t)]
    sofi = tabelle(x["fK"], [finsternis(q, True) for q in s["sofi"][:3]])
    mofi = tabelle(x["fK"], [finsternis(q, False) for q in s["mofi"][:3]])
    # Meteorstroeme
    def strom(q):
        n = f'{x["met"][q["name"]]}'
        if "nacht" not in q:
            return [n, datum(lang, q["max"]["d"], False), "–", "–", f'<span class="leise">{x["metHell"]}</span>', "–"]
        b = str(dt.date.fromisoformat(q["nacht"]) + dt.timedelta(days=1))
        nacht = e_(x["metNacht"].format(a=datum(lang, q["nacht"], False, True), b=datum(lang, b, False, True)))
        if q["hoch"] < 3:
            return [n, nacht, "–", "–", f'<span class="leise">{x["metNie"]}</span>', "–"]
        return [n, nacht, q["um"], f'{q["hoch"]}°', x["metRate"].format(n=q["rate"]), x["mondDa" if q["mondDa"] else "mondWeg"].format(p=q["mondlicht"])]
    met = tabelle(x["mK"], [strom(q) for q in s["meteore"]])
    st = s["sterne"]
    sterne = " ".join(f(k, s=und(lang, st[k])) for k in ("immer", "nie", "oben") if st[k])
    hs, tx = TEXTE[lang]["hs"], TEXTE[lang]
    breite = lambda v, a, b: f"{zahl(lang, abs(v), 2)}° {a if v >= 0 else b}"
    u = lambda v: "UTC" + ("" if not v else f"{'+' if v > 0 else '−'}{abs(v) // 60}" + (f":{abs(v) % 60:02d}" if v % 60 else ""))
    meth = f("meth", lat=breite(s["lat"], hs[0], hs[1]), lon=breite(s["lon"], hs[2], hs[3]), h=s["hoehe"], tz=s["tz"],
             utc=" / ".join(dict.fromkeys(u(v) for v in s["utc"])))
    andere = "".join(f'<li><a href="../{STEXTE[lang]["orte"][k]["slug"]}/">{e_(n)}</a></li>'
                     for n, k in sorted((stadt_name(lang, k), k) for k in x["orte"] if k != i))
    inhalt = f"""<p><a class="w-haupt" href="{welt}?ort={i}">{f("knopf")}</a></p>
<h2>{f("ueberT")}</h2>{"".join(f"<p>{e_(p)}</p>" for p in o["p"])}
<h2>{f("finT")}</h2><h3>{x["sofiT"]}</h3>{sofi}<p class="leise">{e_(x["sofiI"])}</p>
<h3>{x["mofiT"]}</h3>{mofi}<p class="leise">{e_(x["mofiI"])}</p>
<h2>{x["planT"]}</h2><p>{e_(x["planI"])}</p>{pl}
<h2>{x["dunkelT"]}</h2><p>{e_(x["dunkelI"])}</p>{dunkel}
<h2>{x["metT"]}</h2><p>{e_(x["metI"])}</p>{met}
<h2>{x["sterneT"]}</h2><p>{sterne}</p>
<h2>{x["andereT"]}</h2><ul class="w-staedte">{andere}<li><a href="{welt}">{e_(x["ueberall"])}</a></li></ul>
<h2>{x["methT"]}</h2><p class="leise">{meth}</p>"""
    return rahmen(lang, pfade, f("titel").replace("&amp;", "&"), x["h1"].format(ort=ort, j=j), x["intro"].format(ort=ort, j=j), inhalt,
                  x["beschreibung"].format(ort=ort, j=j), aktiv="")


def himmelspaket(lang):
    """Sprachpaket der Himmelskarte: welt/himmeltexte.json und himmelnamen.txt, dazu Planeten, Richtungen und Stroeme aus texte.json"""
    h = json.loads((WELT / "himmeltexte.json").read_text(encoding="utf-8"))[lang]
    x, r = TEXTE[lang], TEXTE[lang]["kurz"]
    sp = ["es", "fr", "pt", "ru", "zh", "ja", "hi", "ar"].index(lang) + 1
    namen = {"K:SONNE": h["sonne"], "K:MOND": h["mond"]}
    namen.update({"K:" + k: x[k] for k in ("MERKUR", "VENUS", "MARS", "JUPITER", "SATURN", "URANUS", "NEPTUN")})
    namen.update({"R:" + k: v for k, v in x["meteore"].items()})
    for z in (WELT / "himmelnamen.txt").read_text(encoding="utf-8").splitlines():
        t = z.split("|")
        if z[:1] != "#" and len(t) == 9 and t[sp] != "-":
            namen[t[0]] = t[sp]
    txt = {k: h[k] for k in ("bildbreite", "zenit", "hoehe", "az", "abstand", "ae", "aeL", "unter", "ueber", "stern", "ekl", "richtung", "hell", "heller", "koord", "km",
                             "radiant", "aktiv", "zhr", "ausbruch", "radiantL", "vorScheibe", "bedeckt", "sTotal", "sTeil", "mTotal", "mTeil", "mHalb")}
    txt.update({"sTeilL": h["sTeil"], "mag": x["mag"], "mondVon": {"JUPITER": h["mondVonJ"], "SATURN": h["mondVonS"]}},
               N=r[0], NO=r[2], O=r[4], SO=r[6], S=r[8], SW=r[10], W=r[12], NW=r[14])
    htxt = {k: h[k] for k in ("laedt", "fehlt", "strg", "rein", "raus", "zurueck", "zu", "legende", "sterne", "planet", "monde", "netzH", "linien", "grenzen", "milch",
                              "messier", "ganz", "klick")}
    htxt.update(ekl=h["eklL"], radiant=h["radiantLeg"])
    d = m.ueb(lang)                                  # /himmel/: Bedienfeld, Blick durchs Geraet
    txt.update(d["txt"]), htxt.update(d["htxt"])
    return {"locale": x["locale"], "rtl": lang == "ar", "komma": lang in ("es", "fr", "pt", "ru"), "r16": r, "txt": txt, "htxt": htxt,
            "dso": {k: h[k] for k in ("G", "OC", "GC", "NB", "CN", "PN", "AS")}, "namen": namen, "steuer": d["steuer"], "orte": NAMEN[lang]}


def staedte_liste(lang):
    """[(Name, Pfad)] der Stadtseiten in dieser Sprache; die deutsche Weltseite verweist auf die englischen"""
    l = lang if lang in STEXTE else "en"
    eigen = NAMEN.get(lang, {}) if l != lang else {}          # Linktext in der Sprache der Seite, Ziel englisch
    return sorted((eigen.get(i) or stadt_name(l, i), stadt_pfad(l, i)) for i in STEXTE[l]["orte"])


def welt_dateien(ziel, klon):
    """alle Weltseiten nach ziel; klon liefert die Jahre der Bahntabellen"""
    jahre = sorted(int(p.stem[7:]) for p in (pathlib.Path(klon) / "himmel").glob("bahnen_*.json"))
    vorher = m.ZIEL
    m.ZIEL = pathlib.Path(klon) / m.STANDARD          # kopfnav liest daraus die gebauten Jahre (Link „Planeten“)
    (ziel / "welt").mkdir(parents=True, exist_ok=True)
    for n in ("welt.js", "jahr.js", "welt.css", "og.jpg"):
        shutil.copy2(WELT / n, ziel / "welt" / n)
    for s in ("de", "en"):                             # Texte fuer jahr.js auf Start- und Jahresseiten (ort.js)
        m.schreibe_text(ziel / "welt" / f"texte_{s}.json", json.dumps(TEXTE[s], ensure_ascii=False, separators=(",", ":")) + "\n")
    for s in SPRACHEN:                                 # Himmelskarte in den uebrigen Sprachen (HimmelAnsicht.sprachpaket)
        if s not in ("de", "en"):
            m.schreibe_text(ziel / "welt" / f"himmel_{s}.json", json.dumps(himmelspaket(s), ensure_ascii=False, separators=(",", ":")) + "\n")
    shutil.copytree(WELT / "daten", ziel / "welt" / "daten", dirs_exist_ok=True)      # Ortsliste, Zeitzonen, Grenzen; karte/ liegt nur im Pages-Repo (karte_bauen.py)
    for lang in SPRACHEN:
        m.schreibe_text(ziel / TEXTE[lang]["pfad"] / "index.html", weltseite(lang, jahre))
    for lang, x in STEXTE.items():
        for i in x["orte"]:
            m.schreibe_text(ziel / stadt_pfad(lang, i) / "index.html", stadtseite(lang, i))
    vier_seiten(ziel, pathlib.Path(klon))
    m.ZIEL = vorher


def vier_seiten(ziel, klon):
    """/himmel/, /heute/, /sonne/, /sonnensystem/ in allen zehn Sprachen; Jahre, Ereignisse und Bahndaten aus dem Klon"""
    jb = sorted(int(p.stem[7:]) for p in (klon / "himmel").glob("bahnen_*.json"))
    jd = sorted(int(p.stem[6:]) for p in (klon / "himmel").glob("daten_*.js"))
    arg = {"himmel": (jb, jd), "heute": (klon,), "sonne": (), "sonnensystem": (klon, klon)}
    for s, a in arg.items():
        for lang, p in m.vier_pfade(s).items():
            m.schreibe_text(ziel / p / "index.html", m.vier_seite(s, lang, *a))


if __name__ == "__main__":
    m.lade_orte(m.HIER.parent.parent / "data" / "orte.json")
    m.setze_ort(next(o for o in m.ORTE if o["id"] == m.STANDARD))
    welt_dateien(pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[1]))
