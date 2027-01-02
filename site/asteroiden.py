"""/asteroiden/ und /en/asteroiden/: Asteroiden, die naeher als der Mond vorbeifliegen. Die Zahlen laedt asteroiden.js aus
/sat/asteroiden.json (tools/sat/asteroiden.py auf dem Wyse). Wird von make_site.py aufgerufen (m = das Modul)."""
import hashlib
import pathlib
import re
import shutil

PFAD = "asteroiden/"
QUELLE = pathlib.Path(__file__).resolve().parent / "asteroiden"
V = hashlib.md5(b"".join(p.read_bytes() for p in sorted(QUELLE.iterdir()))).hexdigest()[:8]
TITEL = ("Asteroiden heute: Vorbeiflüge näher als der Mond", "Asteroids today: flybys closer than the Moon")
KURZ = ("Welcher Asteroid fliegt heute an der Erde vorbei? Täglich aktuelle Liste mit Uhrzeit, Abstand, Größe und Tempo, dazu die Vorschau auf die nächsten 60 Tage.",
        "Which asteroid is passing Earth today? Daily updated list with time, distance, size and speed, plus a 60-day preview.")


def seite(m, lang):
    S = lambda de, en: m.S_T(lang, de, en)
    i = 0 if lang == "de" else 1
    t, tiefe = m.T[lang], 1 + i
    w0 = "../" * tiefe
    inhalt = (
        f'<header><div class="innen">{m.kopfnav(t, lang, tiefe, "neues", f"../en/{PFAD}" if lang == "de" else f"../../{PFAD}", op="")}<h1>{m.e_(TITEL[i])}</h1></div></header>'
        f'<main id="inhalt"><p>' + S("Allein im Dezember 2026 kamen 20 bekannte Asteroiden der Erde näher als der Mond. Viele solcher Brocken werden erst kurz vorher entdeckt, manche erst danach. Die Liste wird mehrmals am Tag aus den Daten der NASA erneuert.",
                                      "In December 2026 alone, 20 known asteroids came closer to Earth than the Moon. Many such objects are discovered only shortly before, some only afterwards. The list is refreshed several times a day from NASA data.") + '</p>'
        f'<div id="ast" data-lang="{lang}" data-quelle="{w0}sat/asteroiden.json"><noscript><p>'
        + S('Die Liste braucht JavaScript. Die Originaldaten stehen bei der <a href="https://cneos.jpl.nasa.gov/ca/">NASA</a>.', 'The list needs JavaScript. The original data are at <a href="https://cneos.jpl.nasa.gov/ca/">NASA</a>.')
        + f'</p></noscript><p id="ast-heute" class="ast-heute" aria-live="polite">{S("Die Liste wird geladen …", "Loading the list …")}</p><div id="ast-karte"></div>'
        f'<section hidden><h2>{S("Letzte 30 Tage: näher als der Mond", "Past 30 days: closer than the Moon")}</h2><div id="ast-vorbei"></div></section>'
        f'<section hidden><h2>{S("Nächste 60 Tage: bis fünf Mondentfernungen", "Next 60 days: within five lunar distances")}</h2><div id="ast-kommt"></div></section>'
        f'<p id="ast-stand" class="leise" hidden></p></div>'
        f'<h2>{S("Ist das gefährlich?", "Is this dangerous?")}</h2><p>'
        + S("Diese Asteroiden fliegen vorbei. Die meisten sind nur wenige bis einige Dutzend Meter groß. Gerade die kleinen sind so lichtschwach, dass die Suchteleskope sie oft erst in Erdnähe finden. Neue Objekte tauchen deshalb auch rückwirkend in der Liste auf.",
            "These asteroids fly past. Most measure only a few to a few dozen metres. The small ones are so faint that survey telescopes often find them only close to Earth, so new objects can also appear in the list after the event.")
        + "</p><p>" + S(f'Sehr selten trifft ein kleiner Brocken tatsächlich die Atmosphäre und verglüht, wie am Neujahrsmorgen 2027 sehr wahrscheinlich <a href="{m.geteilt(tiefe, lang, m.meldung.PFAD)}">C4755C1 über dem Pazifik</a>. Er hat noch keine endgültige Bezeichnung und fehlt deshalb hier.',
                         f'Very rarely a small body actually hits the atmosphere and burns up, as <a href="{m.geteilt(tiefe, lang, m.meldung.PFAD)}">C4755C1 very probably did over the Pacific</a> on New Year’s Day 2027. It has no official designation yet and is therefore missing here.')
        + f'</p><h2>{S("So sind die Zahlen zu lesen", "How to read the numbers")}</h2><ul><li>'
        + S("<b>Abstand:</b> vom Mittelpunkt der Erde. Der Mond ist im Mittel 384.400 km entfernt.", "<b>Distance:</b> from the centre of the Earth. The Moon is 384,400 km away on average.") + '</li><li>'
        + S("<b>Größe:</b> nur aus der Helligkeit geschätzt, daher die Spanne. Je dunkler die Oberfläche, desto größer der Asteroid.", "<b>Size:</b> estimated from brightness only, hence the range. The darker the surface, the larger the asteroid.") + '</li><li>'
        + S("<b>Uhrzeit:</b> Moment der größten Nähe. Bei „etwa“ ist er auf mehr als zehn Minuten unsicher.", "<b>Time:</b> moment of closest approach. “About” means it is uncertain by more than ten minutes.") + '</li><li>'
        + S("<b>Zuerst beobachtet:</b> Tag der ältesten bekannten Aufnahme.", "<b>First observed:</b> day of the oldest known observation.") + '</li></ul>'
        f'<p class="leise">{S("Daten", "Data")}: <a href="https://cneos.jpl.nasa.gov/ca/">NASA/JPL CNEOS</a>, <a href="https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html">Small-Body Database</a>.</p></main>' + m.fusszeile(t, lang, tiefe))
    bild = f"{m.BASIS}{PFAD}vorschau_{lang}.png?v={V}"
    meta = m.kopf_meta(KURZ[i], PFAD, f"en/{PFAD}", lang)
    meta = re.sub(re.escape(m.BASIS) + r"og/\w+\.png\?v=\w+", bild, meta).replace('content="1200"', 'content="1600"').replace('content="630"', 'content="900"')
    meta = meta.replace(m.e_(m.OG_ALT[lang]), S("Schema: Asteroid 2026 YR3 fliegt innerhalb der Mondbahn an der Erde vorbei", "Diagram: asteroid 2026 YR3 passes Earth inside the Moon's orbit"))
    return m.seite(f"{TITEL[i]} | Year in the Sky", lang, inhalt, t, tiefe, meta, f'<script src="{w0}{PFAD}asteroiden.js?v={V}" defer></script>',
                   f'<link rel="stylesheet" href="{w0}{PFAD}asteroiden.css?v={V}">\n')


def hinweis(m, tiefe, lang):
    """Zeile mit Link auf der Neuigkeitenseite"""
    return (f'<p class="flaeche"><a href="{m.geteilt(tiefe, lang, PFAD)}"><b>{m.S_T(lang, "Asteroiden heute", "Asteroids today")}</b></a>: '
            + m.S_T(lang, "welche näher als der Mond vorbeifliegen, täglich neu.", "which ones pass closer than the Moon, updated daily.") + '</p>')


def dateien(m, repo):
    (repo / PFAD).mkdir(parents=True, exist_ok=True)
    for p in QUELLE.iterdir():
        shutil.copy2(p, repo / PFAD / p.name)
    for lang, ordner in (("de", repo / PFAD), ("en", repo / "en" / PFAD)):
        m.schreibe_text(ordner / "index.html", seite(m, lang))
