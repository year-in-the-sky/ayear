"""Eigene Meldungen unter /news/<PFAD>/ und /en/news/<PFAD>/, dazu Hinweise auf Start- und Neuigkeitenseite.
Wird von make_site.py aufgerufen (m = das Modul make_site). Erste Meldung: Asteroid C4755C1 am 1. Januar 2027.
Karte in meldung/: gerechnet aus den 1000 Bahnen von JPL Scout und der GLM-Datei von GOES-18."""
import datetime as dt
import hashlib
import pathlib
import re
import shutil

PFAD = "news/asteroid-c4755c1/"
STAND = "2027-01-01"
GEAENDERT = "2027-01-02"
ENDE = dt.date(2027, 1, 15)          # so lange Hinweis auf der Startseite
QUELLE = pathlib.Path(__file__).resolve().parent / "meldung"
BILD_V = hashlib.md5(b"".join(p.read_bytes() for p in sorted(QUELLE.iterdir()))).hexdigest()[:8]
TITEL = ("Asteroid C4755C1: wahrscheinlich ein Einschlag über dem Pazifik",
         "Asteroid C4755C1: a probable impact over the Pacific")
KURZ = ("Am Neujahrsmorgen ist sehr wahrscheinlich ein etwa metergroßer Asteroid nördlich von Hawaii in die Atmosphäre eingetreten. "
        "Entdeckt wurde er erst rund eindreiviertel Stunden vorher.",
        "On New Year's Day an asteroid about a metre across very probably entered the atmosphere north of Hawaii. "
        "It had been discovered only about an hour and three quarters earlier.")
GL = "https://groups.io/g/mpml/message/"
ABLAUF = [("8:09–8:19", "07:09–07:19", "Alessandra Serrano von der Catalina-Himmelsüberwachung in Arizona entdeckt das Objekt. Es entstehen vier Aufnahmen.",
           "Alessandra Serrano of the Catalina Sky Survey in Arizona discovers the object. Four images are taken."),
          ("8:35", "07:35", "Das System Scout der NASA rechnet mögliche Bahnen. Fast alle treffen die Erde.",
           "NASA's Scout system computes possible orbits. Almost all of them hit the Earth."),
          ("9:56:46", "08:56:46", "Der Wettersatellit GOES-18 registriert einen Lichtblitz von 0,6 Sekunden bei 31,3° Nord, 159,4° West.",
           "The weather satellite GOES-18 registers a 0.6-second flash at 31.3° north, 159.4° west."),
          ("11:10–11:15", "10:10–10:15", "Eine Messstation auf Hawaii, rund 1350 km entfernt, zeichnet Infraschall aus der Richtung des Blitzes auf.",
           "A station on Hawaii, about 1,350 km away, records infrasound from the direction of the flash."),
          ("etwa 11:42", "about 10:42", "Ein schwächeres Signal erreicht Midway, rund 1770 km entfernt.",
           "A weaker signal reaches Midway, about 1,770 km away.")]


def seite(m, lang):
    S = lambda de, en: m.S_T(lang, de, en)
    i = 0 if lang == "de" else 1
    t, tiefe = m.T[lang], 2 if lang == "de" else 3
    w0 = "../" * tiefe
    bild = f"{w0}{PFAD}karte_{lang}.webp?v={BILD_V}"
    a = lambda u, x: f'<a href="{u}">{x}</a>'
    h = [f'<header><div class="innen">{m.kopfnav(t, lang, tiefe, "neues", f"../../en/{PFAD}" if lang == "de" else f"../../../{PFAD}", op="")}'
         f'<h1>{m.e_(TITEL[i])}</h1></div></header><main id="inhalt" class="meldung">'
         f'<p class="leise">{S("1. Januar 2027, ergänzt am 2. Januar. Alle Uhrzeiten in MEZ.", "1 January 2027, updated 2 January. All times in UTC.")}</p>'
         f'<p class="m-kurz">{m.e_(KURZ[i])}</p>'
         f'<p class="m-stand"><b>{S("Noch nicht amtlich bestätigt (Stand 2. Januar).", "Not yet officially confirmed (as of 2 January).")}</b> '
         + S("In der Feuerball-Liste der NASA steht das Ereignis bisher nicht, und der Asteroid hat noch keine endgültige Bezeichnung. C4755C1 ist die vorläufige Kennung.",
             "The event is not yet in NASA's fireball list, and the asteroid has no official designation so far. C4755C1 is its temporary label.") + '</p>'
         f'<figure><a href="{w0}{PFAD}karte_{lang}.png?v={BILD_V}"><img src="{bild}" width="1600" height="840" fetchpriority="high" alt="'
         + S("Karte des Nordpazifiks: Der Lichtblitz liegt nördlich von Hawaii im Streifen der berechneten Eintrittsorte. Gestrichelte Linien führen zu den Messstationen auf Hawaii und Midway, unten rechts die Lichtkurve des Blitzes.",
             "Map of the North Pacific: the flash lies north of Hawaii within the band of computed entry points. Dashed lines lead to the stations on Hawaii and Midway; the light curve of the flash is at the lower right.")
         + '"></a><figcaption class="leise">' + S("Orange: Eintrittsorte aus den möglichen Bahnen. Der Blitz liegt im dünner besetzten Teil des Streifens. Ein Klick vergrößert die Karte.",
                                                  "Orange: entry points from the possible orbits. The flash lies in the sparser part of the band. Click the map to enlarge it.") + '</figcaption></figure>']
    h.insert(1, f'<h2>{S("Der Anflug als Animation", "The approach, animated")}</h2><div id="einschlag" class="einschlag" data-lang="{lang}" data-basis="{w0}{PFAD}" data-v="{BILD_V}" '
             f'data-tag="{w0}sonnensystem/tex/erde_2k.jpg" data-nacht="{w0}sonnensystem/tex/erde_nacht_1k.jpg"><noscript>{S("Die Animation braucht JavaScript.", "The animation needs JavaScript.")}</noscript></div>'
             f'<p class="leise m-klein">' + S("Ein möglicher Ablauf: Gezeigt ist eine Bahn, die zu den vier Messungen und zum Blitz passt. Ohne den Blitz läge der wahrscheinlichste Eintrittsort weiter südöstlich. Asteroid und Leuchten sind stark vergrößert, der Infraschall läuft mit 0,29 km/s.",
                                      "A possible course of events: shown is an orbit that fits the four measurements and the flash. Without the flash, the most likely entry point would be further southeast. Asteroid and glow are greatly enlarged; the infrasound travels at 0.29 km/s.") + '</p>')
    h.append(f'<h2>{S("Was passiert ist", "What happened")}</h2><dl class="m-ablauf">' + "".join(
        f'<div><dt>{x[i]}</dt><dd>{m.e_(x[2 + i])}</dd></div>' for x in ABLAUF) + '</dl>')
    h.append(f'<h2>{S("War das gefährlich?", "Was it dangerous?")}</h2><p>'
             + S("Nein. Aus der Helligkeit ergibt sich eine Größe von grob 0,6 bis 1,5 Metern. So kleine Körper zerbrechen und verglühen als heller Feuerball, höchstens kleine Stücke erreichen den Boden, in diesem Fall das Meer. Der Ort liegt rund 1000 km nördlich der Insel Kauai über offenem Wasser.",
                 "No. Its brightness suggests a size of very roughly 0.6 to 1.5 metres. Bodies this small break up and burn as a bright fireball; at most small pieces reach the surface, in this case the sea. The location is over open water, about 1,000 km north of the island of Kauai.") + '</p>')
    h.append(f'<h2>{S("Warum das besonders ist", "Why this is special")}</h2><p>'
             + S("Asteroiden dieser Größe treffen die Erde immer wieder, aber fast nie sieht sie jemand kommen. Die Liste der ESA nennt mit Stand September 2026 nur 13 Objekte, die vor dem Einschlag entdeckt wurden. Das erste war 2008 TC3 im Oktober 2008.",
                 "Asteroids of this size hit the Earth regularly, but hardly ever does anyone see them coming. As of September 2026, ESA's list has only 13 objects that were discovered before impact. The first was 2008 TC3 in October 2008.") + '</p>')
    h.append(f'<h2>{S("Was wir selbst nachgerechnet haben", "What we checked ourselves")}</h2><ul><li>'
             + S("<b>Blitz:</b> In der Originaldatei des Satelliten stehen 152 Einzelsignale in 0,62 Sekunden, praktisch an einem Punkt. Im Umkreis von 5 Grad, rund 550 km, war es zwischen 8:56 und 10:56 Uhr das einzige Ereignis. Ein Gewitter ist damit sehr unwahrscheinlich.",
                 "<b>Flash:</b> The satellite's original file holds 152 single signals within 0.62 seconds, practically at one point. Within 5 degrees, about 550 km, it was the only event between 07:56 and 09:56. That makes a thunderstorm very unlikely.")
             + '</li><li>' + S("<b>Bahn:</b> Von 1000 möglichen Bahnen aus Scout treffen in unserer Rechnung 977 die Erde. Die am besten passende führt 41 km am Blitzort vorbei und ist 14 Sekunden früher dort, mit etwa 15 km/s.",
                               "<b>Orbit:</b> Of 1,000 possible orbits from Scout, 977 hit the Earth in our computation. The best match passes 41 km from the flash and arrives 14 seconds earlier, at about 15 km/s.")
             + '</li><li>' + S(f"<b>Eigene Bahnbestimmung:</b> Aus den vier Messungen allein ergibt sich ein Eintritt um 9:47:34 Uhr bei 23,9° Nord, 148,3° West. Eine {a(GL + '42530', 'unabhängige Rechnung')} kommt fast auf dasselbe. Zehn Minuten Beobachtung lassen aber viel Spielraum. Eine Bahn, die genau zum Blitz führt, ist ebenfalls möglich, passt jedoch schlechter zu den Messungen: Die mittlere Abweichung steigt von 0,4 auf 0,8 Bogensekunden.",
                               f"<b>Our own orbit:</b> The four measurements alone give an entry at 08:47:34 at 23.9° north, 148.3° west. An {a(GL + '42530', 'independent computation')} arrives at almost the same result. But ten minutes of observation leave a lot of room. An orbit leading exactly to the flash is also possible, though it fits the measurements less well: the mean deviation rises from 0.4 to 0.8 arcseconds.")
             + '</li><li>' + S("<b>Schall:</b> Richtung und Laufzeit passen für beide Stationen, mit 0,28 bis 0,31 km/s. Die Schallaufzeichnungen selbst haben wir nicht ausgewertet.",
                               "<b>Sound:</b> Direction and travel time fit for both stations, at 0.28 to 0.31 km/s. We did not analyse the sound recordings themselves.") + '</li></ul><p>'
             + S("Die Bahn beruht auf nur vier Aufnahmen aus zehn Minuten, deshalb ist der Streifen auf der Karte so lang. Erst Blitz und Schall grenzen den Ort ein.",
                 "The orbit rests on only four images taken within ten minutes, which is why the band on the map is so long. Only the flash and the sound narrow down the place.") + '</p>')
    h.append(f'<h2>{S("Wie sicher ist das?", "How certain is it?")}</h2><p>'
             + S(f"Rob Seaman von der Catalina-Himmelsüberwachung nennt die Entdeckung {a(GL + '42533', 'echt und solide')}. Der Bahnexperte Bill Gray {a(GL + '42531', 'mahnt dagegen zur Vorsicht')}: Bei vier Beobachtungen aus zehn Minuten könne das Objekt am Ende noch als nicht existent gestrichen werden.",
                 f"Rob Seaman of the Catalina Sky Survey calls the discovery {a(GL + '42533', 'real and solid')}. Orbit expert Bill Gray {a(GL + '42531', 'urges caution')}: with four observations from ten minutes, the object could still end up being struck off as non-existent.") + '</p><p>'
             + S(f"Klarheit könnte eine weitere Aufnahme bringen. Ein zweites Teleskop in Arizona hat nach dem Objekt gesucht, und nach einer {a(GL + '42534', 'Rechnung von Paul Friend')} könnte es dort knapp am Bildrand liegen. Ob es wirklich zu sehen ist, ist noch offen.",
                 f"Another image could settle the matter. A second telescope in Arizona looked for the object, and according to a {a(GL + '42534', 'calculation by Paul Friend')} it may lie just inside the edge of the frame. Whether it can actually be seen there is still open.") + '</p>')
    h.append(f'<h2>{S("Quellen", "Sources")}</h2><p>'
             + S(f"Auf das Objekt machten Fachleute und Amateure in der {a('https://groups.io/g/mpml', 'Minor Planet Mailing List (MPML)')} aufmerksam ({a(GL + '42526', 'erster Hinweis auf einen Einschlag')}). Den Blitz fand Paul Friend nach einem Hinweis von Hanjie Tan ({a(GL + '42528', 'Blitz')}, {a(GL + '42529', 'Infraschall')}), nach eigenen Angaben mit Hilfe der KI Claude. Auch unsere Nachrechnung und dieser Text sind mit Claude entstanden.",
                 f"Professionals and amateurs drew attention to the object on the {a('https://groups.io/g/mpml', 'Minor Planet Mailing List (MPML)')} ({a(GL + '42526', 'first note of a likely impact')}). Paul Friend found the flash following a suggestion by Hanjie Tan ({a(GL + '42528', 'flash')}, {a(GL + '42529', 'infrasound')}), by his own account with the help of the AI Claude. Our check and this text were also made with Claude.".replace("by his own account", "according to the post"))
             + '</p><p>' + S("Daten: ", "Data: ") + ", ".join((a("https://cneos.jpl.nasa.gov/scout/", "NASA/JPL Scout"), a("https://registry.opendata.aws/noaa-goes/", "NOAA GOES-18 GLM"),
                                       a("https://www.minorplanetcenter.net/iau/NEO/toconfirm_tabular.html", "Minor Planet Center"), a("https://cneos.jpl.nasa.gov/fireballs/", S("NASA-Feuerball-Liste", "NASA fireball list")),
                                       a("https://neo.ssa.esa.int/past-impactors", S("ESA-Liste früherer Einschläge", "ESA list of past impactors")))) + '.</p>'
             f'<p><a class="knopf" href="{w0}{"en/" if lang == "en" else ""}sonnensystem/">{S("Zum Sonnensystem in 3D", "Explore the solar system in 3D")} →</a></p><p><a href="{m.geteilt(tiefe, lang, "asteroiden/")}">{S("Welche Asteroiden heute nah an der Erde vorbeifliegen", "Which asteroids are passing close to Earth today")} →</a></p></main>' + m.fusszeile(t, lang, tiefe))
    url = f"{m.BASIS}{PFAD}karte_{lang}.png?v={BILD_V}"
    meta = m.kopf_meta(KURZ[i], PFAD, f"en/{PFAD}", lang, typ="article", jsonld={
        "@context": "https://schema.org", "@type": "NewsArticle", "headline": TITEL[i], "description": KURZ[i], "inLanguage": lang,
        "datePublished": STAND, "dateModified": GEAENDERT, "image": url, "author": {"@type": "Organization", "name": "Year in the Sky", "url": m.BASIS}})
    meta = re.sub(re.escape(m.BASIS) + r"og/news_\w\w\.png\?v=\w+", url, meta).replace('content="1200"', 'content="1600"').replace('content="630"', 'content="840"')
    meta = meta.replace(m.e_(m.OG_ALT[lang]), S("Karte des Nordpazifiks mit Blitzort und berechneten Eintrittsorten", "Map of the North Pacific with the flash and computed entry points"))
    css = ('<style>.meldung{max-width:52rem}.m-kurz{font-size:1.15rem}.m-stand{background:var(--hinweis);border:1px solid var(--hinweisrand);border-radius:8px;padding:.7rem .9rem}'
           '.meldung figure{margin:1.2rem 0}.meldung img{display:block;width:100%;height:auto;border-radius:10px}.meldung figcaption{font-size:.9rem;margin-top:.4rem}'
           '.m-klein{font-size:.9rem;margin-top:.4rem}.m-ablauf{margin:0}.m-ablauf div{display:grid;grid-template-columns:8rem 1fr;gap:.2rem 1rem;padding:.5rem 0;border-top:1px solid var(--rand)}'
           '.m-ablauf dt{font-weight:600}.m-ablauf dd{margin:0}@media(max-width:560px){.m-ablauf div{grid-template-columns:1fr}}</style>\n')
    css += f'<link rel="stylesheet" href="{w0}{PFAD}einschlag.css?v={BILD_V}">\n'
    js = f'<script src="{w0}{PFAD}einschlag.js?v={BILD_V}" defer></script>'
    return m.seite(f"{TITEL[i]} | Year in the Sky", lang, "".join(h), t, tiefe, meta, js, css)


def hinweis(m, tiefe, lang, start=True):
    """Karte mit Link; auf der Startseite nur bis ENDE (danach blendet ein Skript sie aus), unter /news/ dauerhaft"""
    if start and (m.OP or dt.date.today() > ENDE):
        return ""
    S = lambda de, en: m.S_T(lang, de, en)
    i = 0 if lang == "de" else 1
    url = m.geteilt(tiefe, lang, PFAD)
    return (f'<section class="flaeche" id="meldung" aria-labelledby="h-meldung" style="display:flex;flex-wrap:wrap;gap:.8rem 1.2rem;align-items:center;margin:1.2rem 0">'
            f'<a href="{url}" tabindex="-1" aria-hidden="true" style="flex:1 1 260px;max-width:360px"><img src="{"../" * tiefe}{PFAD}karte_{lang}.webp?v={BILD_V}" width="1600" height="840" alt="" loading="lazy" style="display:block;width:100%;height:auto;border-radius:8px"></a>'
            f'<div style="flex:2 1 300px"><p class="leise" style="margin:0;font-size:.9rem">{S("Meldung vom 1. Januar 2027", "News, 1 January 2027")}</p>'
            f'<h2 id="h-meldung" style="margin:.2rem 0 .4rem"><a href="{url}">{m.e_(TITEL[i])}</a></h2><p style="margin:0">{m.e_(KURZ[i])}</p></div></section>'
            + (f'<script>if(Date.now()>Date.UTC({ENDE.year},{ENDE.month - 1},{ENDE.day + 1}))document.getElementById("meldung").hidden=true</script>' if start else ""))


def dateien(m, repo):
    (repo / PFAD).mkdir(parents=True, exist_ok=True)
    for p in QUELLE.iterdir():
        shutil.copy2(p, repo / PFAD / p.name)
    for lang, ordner in (("de", repo / PFAD), ("en", repo / "en" / PFAD)):
        m.schreibe_text(ordner / "index.html", seite(m, lang))
