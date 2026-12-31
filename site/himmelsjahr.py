"""Neujahrsbeitrag „Das Himmelsjahr 2027“: /himmelsjahr-2027/ und /en/himmelsjahr-2027/, dazu der Hinweis auf den
Startseiten. Wird von make_site.py aufgerufen (m = das Modul make_site mit gesetztem Standardort).
Grafiken in himmelsjahr/: erzeugt von tools/social/sonderpost/jahr2027/bilder.py (Aufruf: python bilder.py web).
Alle Termine kommen aus /2027/daten/ereignisse_kiel_2027.json, nichts ist von Hand eingetragen."""
import datetime as dt
import hashlib
import json
import pathlib
import re
import shutil

J = "2027"
PFAD = f"himmelsjahr-{J}/"
HIER = pathlib.Path(__file__).resolve().parent
QUELLE = HIER / "himmelsjahr"
CSS_V = hashlib.md5((QUELLE / "himmelsjahr.css").read_bytes()).hexdigest()[:8]
BILD_V = hashlib.md5(b"".join(p.read_bytes() for p in sorted(QUELLE.iterdir()) if p.suffix != ".css")).hexdigest()[:8]
GRUSS = [("de", "Deutsch", "Alles Gute für 2027!", "Ein gesundes neues Jahr und viele klare Nächte."),
         ("en", "English", "Happy New Year!", "Health, happiness and clear skies for 2027."),
         ("ja", "日本語", "あけましておめでとうございます", "2027年が、素敵な星空に出会える一年になりますように。"),
         ("ru", "Русский", "С Новым годом!", "Здоровья, счастья и ясного неба в 2027 году!")]
# Karten: Ereignis, Symbol, Satz de/en
KARTEN = [("met-qua", "meteor", "Der Mond ist nur zu 14 % beleuchtet und stört kaum.", "The Moon is only 14% lit and hardly interferes."),
          ("pla-jupiter-opp", "jupiter", "Die ganze Nacht zu sehen, so hell wie sonst nie im Jahr.", "Up all night and at its brightest of the year."),
          ("pla-mars-opp", "mars", "Der rote Planet leuchtet neun Tage nach Jupiter am hellsten.", "The red planet peaks nine days after Jupiter."),
          ("mofi-20270220", "mofi", "Ein leichter Schatten am Mondrand, gerade so zu bemerken.", "A faint shading on the Moon’s edge, just about noticeable."),
          ("met-per-ausbruch-1", "meteor", "Gegen 1:46 Uhr sind mehr Sternschnuppen als sonst möglich. Der Mond ist zu 83 % beleuchtet.",
           "More meteors than usual are possible around 01:46. The Moon is 83% lit."),
          ("bed-mond-alcyone-eta-tau-1", "plejaden", "Der hellste Stern der Plejaden verschwindet bis 1:47 Uhr hinter dem Mond.",
           "The brightest star of the Pleiades vanishes behind the Moon until 01:47."),
          ("pla-saturn-opp", "saturn", "Mit bloßem Auge gut zu finden, die Ringe zeigt schon ein kleines Teleskop.",
           "Easy to find with the naked eye; a small telescope shows the rings."),
          ("met-gem", "meteor", "Viele helle Sternschnuppen, aber der fast volle Mond stört.", "Many bright meteors, but the nearly full Moon interferes.")]
FREMD = {"ja": ("2027年、キールの空の見どころ", "ドイツ北部の港町キールから見える2027年の主な天文現象をまとめました。"
                "時刻はすべてキールの現地時間（中央ヨーロッパ時間・夏時間）で、日本時間ではありません。画像を押すと拡大します。",
                ("新年のあいさつと、年明け0時のキールの星空", "2027年の注目現象と8月2日の日食", "1月から6月の天文現象の一覧", "7月から12月の天文現象の一覧")),
         "ru": ("Небо над Килем в 2027 году", "Главные астрономические события 2027 года, видимые из Киля на севере Германии. "
                "Время везде местное для Киля (CET/CEST), не московское. Нажмите на картинку, чтобы увеличить её.",
                ("Новогоднее поздравление и звёздное небо над Килем в полночь", "Главные события 2027 года и солнечное затмение 2 августа",
                 "События с января по июнь", "События с июля по декабрь"))}
GRAFIK = ("1_titel", "2_hoehepunkte", "3_jan-jun", "4_jul-dez")


def daten(repo):
    p = repo / J / "daten" / f"ereignisse_kiel_{J}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() and QUELLE.exists() else None


def ist_gold(e):   # Schwellen wie im Himmelsbot
    return e["rang"] >= .5 or (e["typ"] in ("fin", "kom") and e["rang"] >= .3) or (e["typ"] == "met" and e["rang"] >= .35)


def ist_wichtig(e):
    a = e.get("art") or ""
    return (e["typ"] in ("met", "pla", "fin", "kom", "beg") or (e["typ"] == "klp" and a == "hell")
            or (e["typ"] == "bed" and a == "mond" and e.get("mag", 9) < 3.3) or a in ("vollmond_super", "vollmond_mini"))


def galerie(spr, basis, alt):
    return ('<ul class="hj-galerie">' + "".join(
        f'<li><a href="{basis}{n}_{spr}.webp?v={BILD_V}"><img src="{basis}{n}_{spr}.webp?v={BILD_V}" width="1080" height="1440" '
        f'alt="{a}" loading="lazy" decoding="async"></a></li>' for n, a in zip(GRAFIK, alt)) + '</ul>')


def seite(m, repo, lang):
    K = daten(repo)
    S = lambda de, en: m.S_T(lang, de, en)
    t, tiefe = m.T[lang], 2 if lang == "en" else 1
    w0 = "../" * tiefe
    b = f"{w0}{PFAD}"
    jahr = f'{w0}{J}/{"en/" if lang == "en" else ""}'
    sp = repo / J / "daten" / f"seiten_kiel_{J}.json"
    seiten = json.loads(sp.read_text(encoding="utf-8"))["seiten"] if sp.exists() else {}
    ziel = lambda e: w0 + seiten[e["id"]][lang][len(m.BASIS):] if e["id"] in seiten else f'{jahr}#e-{e["id"]}'
    E = {e["id"]: e for e in K["ereignisse"]}
    h = [f'<header><div class="innen">{m.kopfnav(t, lang, tiefe, "", f"../en/{PFAD}" if lang == "de" else f"../../{PFAD}")}'
         f'<h1>{S("Das Himmelsjahr 2027", "The year in the sky 2027")}</h1></div></header><main id="inhalt" class="hj">']
    # Held: der berechnete Himmel ueber Kiel um Mitternacht
    h.append(f'<section class="hj-held"><picture><source media="(max-width:700px)" srcset="{b}held_hoch_{lang}.webp?v={BILD_V}" width="900" height="1300">'
             f'<img src="{b}held_breit_{lang}.webp?v={BILD_V}" width="1600" height="900" fetchpriority="high" alt="'
             + S("Berechneter Sternenhimmel über Kiel zum Jahreswechsel: Jupiter und Mars beim Löwen, dazu Zwillinge, Orion und Sirius über der Förde mit Segelboot, Leuchtturm und Feuerwerk",
                 "Computed night sky over Kiel at New Year: Jupiter and Mars near Leo, with Gemini, Orion and Sirius above the fjord with a sailing boat, a lighthouse and fireworks")
             + f'"></picture><div class="hj-titel"><p class="hj-gruss">{S("Alles Gute für", "Happy New Year")}</p><p class="hj-jahr">{J}</p></div></section>'
             f'<p class="hj-unter leise">{S("So steht der Himmel in der Neujahrsnacht um 0 Uhr über Kiel, Blick nach Südosten.", "The sky over Kiel at midnight on New Year’s night, looking south-east.")}</p>')
    h.append(f'<section aria-label="{S("Neujahrsgrüße", "New Year greetings")}"><ul class="hj-gruesse">' + "".join(
        f'<li lang="{l}"><small>{n}</small><b>{g}</b><span>{x}</span>'
        + (f'<a href="#{l}">{ {"ja": "日本語の画像へ", "ru": "К картинкам на русском"}[l]} →</a>' if l in FREMD else "") + '</li>'
        for l, n, g, x in GRUSS) + '</ul></section>')
    # Sonnenfinsternis gross
    e = E["sofi-20270802"]
    h.append(f'<section class="hj-sofi" aria-labelledby="h-sofi"><div class="hj-sofi-text"><p class="hj-dat">{S("Montag, 2. August 2027", "Monday, 2 August 2027")}</p>'
             f'<h2 id="h-sofi">{S("Die Sonnenfinsternis des Jahres", "The solar eclipse of the year")}</h2><p>{m.e_(e["text_" + lang])}</p><p>'
             + S("Im Süden Spaniens und in Nordafrika wird sie total: Dort verschwindet die Sonne ganz.",
                 "In southern Spain and North Africa it is total: there the Sun disappears completely.")
             + f'</p><p><a class="hj-knopf" href="{ziel(e)}">{S("Zeiten und Karte zur Finsternis", "Eclipse times and map")} →</a></p></div>'
             f'<img src="{b}sofi_{lang}.svg?v={BILD_V}" width="524" height="500" loading="lazy" alt="'
             + S("Ansicht aus Kiel: um 11:10 Uhr verdeckt der Mond rechts unten 41 % des Sonnendurchmessers, darunter vier Phasen von 10:30 bis 11:50 Uhr",
                 "View from Kiel: at 11:10 the Moon covers 41% of the Sun’s diameter at the lower right, with four phases from 10:30 to 11:50 below")
             + f'"><img src="{b}karte_{lang}.svg?v={BILD_V}" width="524" height="424" loading="lazy" alt="'
             + S("Karte: Die Zone der Totalität läuft über Südspanien und Nordafrika, Kiel liegt weit nördlich davon",
                 "Map: the path of totality crosses southern Spain and North Africa, far south of Kiel") + '"></section>')
    h.append(f'<section aria-labelledby="h-hj-hoehe"><h2 id="h-hj-hoehe">{S("Weitere Höhepunkte", "More highlights")}</h2><ul class="hj-karten">' + "".join(
        f'<li><a href="{ziel(E[i])}"><img src="{b}sym_{s}.svg?v={BILD_V}" width="104" height="104" alt="" loading="lazy"><span><small>{m.zeit_ort(E[i], lang)}</small>'
        f'<b>{m.e_(E[i]["titel_" + lang])}</b><span>{S(de, en)}</span></span></a></li>' for i, s, de, en in KARTEN) + '</ul></section>')
    # Jahr nach Monaten: wichtige Ereignisse offen, die uebrigen zum Aufklappen
    n = len(K["ereignisse"])
    h.append(f'<section aria-labelledby="h-hj-monate"><h2 id="h-hj-monate">{S(f"Alle {n} Ereignisse nach Monaten", f"All {n} events by month")}</h2><p class="leise">'
             + S("Zeiten in MEZ/MESZ, gerechnet für Kiel. Ein Stern markiert Höhepunkte. Ein Klick führt zum Eintrag mit Himmelsansicht und Kalenderdatei. Opposition heißt: Der Planet steht der Sonne am Himmel gegenüber und ist besonders gut zu sehen. „mag“ gibt die Helligkeit an, kleinere Zahlen sind heller.",
                 "Times in CET/CEST, computed for Kiel. A star marks highlights. Click an entry for the sky view and calendar file. Opposition means the planet is opposite the Sun in the sky and at its best. “mag” is brightness; smaller numbers are brighter.") + '</p><div class="hj-monate">')

    def titel(e):   # im Englischen "8/6–9/11" ausschreiben, sonst je nach Land mehrdeutig
        t = e["titel_" + lang]
        return re.sub(r"\b(\d+)/(\d+)–(\d+)/(\d+)\b", lambda x: f"{x[2]} {m.MON['en'][int(x[1]) - 1][:3]}–{x[4]} {m.MON['en'][int(x[3]) - 1][:3]}", t) if lang == "en" else t

    def zeile(e, kurz=False):
        o = dt.datetime.fromisoformat(e["ortszeit"])
        nein = e["sicht"] == "nein"
        u = S("nicht in Kiel", "not in Kiel") if nein else m.uhr_text(e, o, lang)
        u = re.sub(r"^(Nacht|night), ", "", u)
        stern = "" if kurz or not ist_gold(e) else f'<i title="{S("Höhepunkt", "highlight")}">★</i> '
        return (f'<li{" class=nein" if nein else ""}><span class="d">{m.nacht_text(e, lang) or m.tag_text(o, lang)}</span>'
                f'<a href="{ziel(e)}">{stern}{m.e_(titel(e))}</a><span class="u">{u}</span></li>')
    for mo in range(1, 13):
        alle = [e for e in K["ereignisse"] if int((e.get("nacht") or e["ortszeit"])[5:7]) == mo and (e.get("nacht") or e["ortszeit"])[:4] == J]
        phasen = lambda *a: ", ".join(str(int(e["ortszeit"][8:10])) + ("." if lang == "de" else "") for e in alle if e["typ"] == "mond" and (e.get("art") or "").startswith(a))
        wichtig, rest = [e for e in alle if ist_wichtig(e)], [e for e in alle if not ist_wichtig(e)]
        h.append(f'<section class="flaeche"><h3>{m.MON[lang][mo - 1]}<small><em class="nm"></em>{S("Neumond", "New Moon")} {phasen("neumond")} '
                 f'<em class="vm"></em>{S("Vollmond", "Full Moon")} {phasen("vollmond")}</small></h3>'
                 + (f'<ul>{"".join(zeile(e) for e in wichtig)}</ul>' if wichtig else f'<p class="leise">{S("Kurze, helle Nächte: Zeit für den Sommerhimmel.", "Short, bright nights: time for the summer sky.")}</p>')
                 + f'<details><summary>{S(f"{len(rest)} weitere: Mondphasen, Sternbedeckungen, Jupitermonde", f"{len(rest)} more: Moon phases, occultations, moons of Jupiter")}</summary>'
                 f'<ul>{"".join(zeile(e, True) for e in rest)}</ul></details></section>')
    h.append('</div></section>')
    h.append(f'<section aria-labelledby="h-hj-teilen"><h2 id="h-hj-teilen">{S("Das Jahr in vier Bildern", "The year in four pictures")}</h2><p class="leise">'
             + S("Zum Anschauen, Teilen und Ausdrucken (CC BY 4.0, Year in the Sky). Ein Klick öffnet das Bild in voller Größe.",
                 "To view, share and print (CC BY 4.0, Year in the Sky). Click a picture for full size.") + '</p>'
             + galerie(lang, b, S(("Neujahrsgruß mit dem Sternenhimmel über Kiel", "Höhepunkte 2027 mit der Sonnenfinsternis am 2. August", "Ereignisse Januar bis Juni", "Ereignisse Juli bis Dezember"),
                                  ("New Year greeting with the night sky over Kiel", "Highlights of 2027 with the solar eclipse on 2 August", "Events January to June", "Events July to December")))
             + '</section>')
    for l, (ti, tx, alt) in FREMD.items():
        h.append(f'<section id="{l}" lang="{l}" aria-labelledby="h-hj-{l}"><h2 id="h-hj-{l}">{ti}</h2><p>{tx}</p>{galerie(l, b, alt)}</section>')
    h.append(f'<p class="hj-ende"><a class="hj-knopf" href="{jahr}">{S("Zur Jahresseite 2027 mit Filter, Karten und Kalender", "Year page 2027 with filters, maps and calendar")} →</a></p></main>'
             + m.fusszeile(t, lang, tiefe))
    titel = S("Das Himmelsjahr 2027 über Kiel: alle Ereignisse in Bildern | Year in the Sky", "The year in the sky 2027 over Kiel: all events in pictures | Year in the Sky")
    beschr = S("Sonnenfinsternis am 2. August, Jupiter und Mars im Februar, Perseiden, Saturn und mehr: das Himmelsjahr 2027 für Kiel und Norddeutschland mit allen Terminen und Grafiken.",
               "Solar eclipse on 2 August, Jupiter and Mars in February, Perseids, Saturn and more: the sky in 2027 for Kiel and northern Germany with all dates and graphics.")
    meta = m.kopf_meta(beschr, PFAD, f"en/{PFAD}", lang, typ="article", jsonld={
        "@context": "https://schema.org", "@type": "Article", "headline": S("Das Himmelsjahr 2027", "The year in the sky 2027"),
        "description": beschr, "inLanguage": lang, "datePublished": "2027-01-01", "image": f"{m.BASIS}{PFAD}og_{lang}.png",
        "author": {"@type": "Organization", "name": "Year in the Sky", "url": m.BASIS}})
    meta = re.sub(re.escape(m.BASIS) + r"og/start_\w\w\.png\?v=\w+", f"{m.BASIS}{PFAD}og_{lang}.png?v={BILD_V}", meta)
    meta = meta.replace(m.e_(m.OG_ALT[lang]), S("Neujahrsgruß 2027 mit dem Sternenhimmel über Kiel", "New Year greeting 2027 with the night sky over Kiel"))
    return m.seite(titel, lang, "".join(h), t, tiefe, meta, "", f'<link rel="stylesheet" href="{b}himmelsjahr.css?v={CSS_V}">\n')


def hinweis(m, repo, tiefe, lang):
    """Startseite, ganz oben: Neujahrskarte vom 31.12.2026 bis 31.1.2027 (danach blendet ein kleines Skript sie aus,
    falls die Seite nicht neu gebaut wird)"""
    if m.OP or not dt.date(2026, 12, 31) <= dt.date.today() <= dt.date(2027, 1, 31) or not daten(repo):
        return ""
    S = lambda de, en: m.S_T(lang, de, en)
    url = m.geteilt(tiefe, lang, PFAD)
    bild = f'{"../" * tiefe}{PFAD}start.webp?v={BILD_V}'
    return (f'<section class="hj-start" id="hj-start" aria-labelledby="h-hj-start"><img src="{bild}" width="1600" height="560" alt="" fetchpriority="high">'
            f'<div><p class="hj-start-g">{S("Alles Gute für 2027!", "Happy New Year 2027!")}</p>'
            f'<h2 id="h-hj-start"><a href="{url}">{S("Das Himmelsjahr 2027", "The year in the sky 2027")}</a></h2>'
            f'<p>{S("Sonnenfinsternis im August, Jupiter und Mars im Februar, Sternschnuppen und mehr: alle Termine in Bildern.", "Solar eclipse in August, Jupiter and Mars in February, meteors and more: all dates in pictures.")}</p>'
            f'<p class="hj-start-l"><a class="knopf" href="{url}">{S("Zum Neujahrsbeitrag", "See the New Year special")} →</a> '
            '<span><a lang="ja" href="' + url + '#ja">日本語</a> · <a lang="ru" href="' + url + '#ru">Русский</a></span></p></div></section>'
            '<script>if(Date.now()>Date.UTC(2027,0,31,23))document.getElementById("hj-start").hidden=true</script>')


def link(m, repo, tiefe, lang):
    """Startseite, Abschnitt Jahre: bleibender Link auf den Beitrag bis Ende 2027"""
    if m.OP or dt.date.today().year > 2027 or not daten(repo):
        return ""
    return f' · <a href="{m.geteilt(tiefe, lang, PFAD)}">{m.S_T(lang, "Das Himmelsjahr 2027 in Bildern →", "The year 2027 in pictures →")}</a>'


def dateien(m, repo, ziel=None):
    """Beitrag samt Grafiken nach ziel (Standard: repo); repo liefert die Daten"""
    ziel = ziel or repo
    if not daten(repo):
        return
    (ziel / PFAD).mkdir(parents=True, exist_ok=True)
    for p in QUELLE.iterdir():
        shutil.copy2(p, ziel / PFAD / p.name)
    for lang, ordner in (("de", ziel / PFAD), ("en", ziel / "en" / PFAD)):
        m.schreibe_text(ordner / "index.html", seite(m, repo, lang))
