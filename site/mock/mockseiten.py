"""Baut den klickbaren Mock (index.html, 2027.html, modul.html) aus mockdaten.js.
Mond- und Daemmerungsdaten sind echt (WEB_KIELSTW_2027.json), Ereignisse mit Kennzeichen 'ph' sind Platzhalter."""
import json, pathlib, html, datetime as dt

HIER = pathlib.Path(__file__).parent
s = (HIER / "mockdaten.js").read_text(encoding="utf-8")
M = json.loads(s[s.index("{"):s.rindex("}") + 1])
MON = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
TYPEN = {"fin": "Finsternis", "bed": "Bedeckung", "mond": "Mond", "pla": "Planeten", "kom": "Kometen", "klp": "Kleinplaneten"}
e = html.escape

# Ereignisse: (id, iso-Ortszeit, typ, titel, kiel, ausr, richtung, text, platzhalter, karte, pdf)
E = [
    ("sofi-20270206", "2027-02-06T16:00", "fin", "Ringförmige Sonnenfinsternis", "weltweit, in Kiel nicht sichtbar", "", "",
     "Ringförmig über Südamerika und Westafrika. Von Kiel aus nicht zu sehen.", True, "sofi-20270206", "ECLIPSE"),
    ("mofi-20270220", "2027-02-20T23:13", "fin", "Halbschatten-Mondfinsternis", "Kiel: sichtbar", "Auge", "SO, 35°",
     "Leichte Abdunklung des Mondes am Südrand, mit bloßem Auge kaum zu erkennen.", True, "", "ECLIPSE"),
    ("pla-mars-opp", "2027-02-20T00:00", "pla", "Mars in Opposition (−1,3 mag)", "Kiel: ganze Nacht", "Auge", "S, 50°",
     "Mars steht der Sonne gegenüber, ist die ganze Nacht zu sehen und am hellsten.", True, "", "MARS"),
    ("bed-mond-regulus-1", "2027-04-17T22:41", "bed", "Mond bedeckt Regulus", "Kiel: sichtbar", "Fernglas", "SW, 38°",
     "Der helle Stern verschwindet am dunklen Mondrand.", True, "", "OCCULT"),
    ("kom-beispiel-max", "2027-05-10T03:30", "kom", "Komet am hellsten (Beispiel)", "Kiel: Morgenhimmel", "Teleskop", "O, 18°",
     "Platzhalter für einen Kometen aus der Kometenliste.", True, "", "COMETS"),
    ("klp-beispiel-1", "2027-06-02T01:12", "klp", "Kleinplanet bedeckt Stern (Schattenpfad 40 km von Kiel)", "Kiel: knapp außerhalb", "Teleskop", "S, 22°",
     "Platzhalter: Schattenpfad aus der Kleinplaneten-Karte.", True, "klp", "ASTEROIDS"),
    ("mofi-20270718", "2027-07-18T17:03", "fin", "Halbschatten-Mondfinsternis", "Kiel: Mond unter dem Horizont", "", "",
     "Sehr flach, von Kiel aus nicht beobachtbar.", True, "", "ECLIPSE"),
    ("sofi-20270802", "2027-08-02T11:00", "fin", "Totale Sonnenfinsternis, in Kiel partiell", "Kiel: partiell sichtbar", "Sonnenfilter", "S, 50°",
     "Totalität über Spanien, Nordafrika und Ägypten; in Kiel bedeckt der Mond einen Teil der Sonne. Nur mit Sonnenfilter beobachten.",
     True, "sofi-20270802", "ECLIPSE"),
    ("mofi-20270817", "2027-08-17T09:14", "fin", "Halbschatten-Mondfinsternis", "Kiel: Mond unter dem Horizont", "", "",
     "Am Vormittag, von Kiel aus nicht zu sehen.", True, "", "ECLIPSE"),
    ("pla-saturn-opp", "2027-10-18T00:00", "pla", "Saturn in Opposition", "Kiel: ganze Nacht", "Teleskop", "S, 38°",
     "Saturn ist die ganze Nacht zu sehen; im Teleskop mit Ringen.", True, "", "SATURN"),
]
for p in M["phasen"]:                         # echte Voll- und Neumonde
    if p["typ"] in ("VM", "NM"):
        z = p["zeit"][:16]
        sup = p["typ"] == "VM" and p["zeit"] == M["supermond"]
        if p["typ"] == "VM":
            E.append((f"mond-vm-{z[:10]}", z, "mond", "Vollmond" + (" (größter des Jahres)" if sup else ""),
                      "Kiel", "Auge", "", "Mondphase aus der Rechnung.", False, "", "MOON"))
        else:
            E.append((f"mond-nm-{z[:10]}", z, "mond", "Neumond: dunkle Nächte", "Kiel", "", "",
                      "Um Neumond sind die Nächte mondlos, gut für Astrofotografie.", False, "", "DARK"))
E.sort(key=lambda x: x[1])
HOEHE = ["sofi-20270802", "pla-mars-opp", "bed-mond-regulus-1", "pla-saturn-opp"]
STICH = {2027: "Totale SoFi 2.8. (Kiel partiell) · Mars in Opposition"}

def wann(iso, mit_zeit=True):
    d = dt.datetime.fromisoformat(iso)
    t = f"{d.day}. {MON[d.month - 1][:3]}{'.' if d.month != 5 else ''}"
    return t + (f", {d:%H:%M}" if mit_zeit and not iso.endswith("00:00") else "")

def kopf(titel_html, aktiv, unter="", jahrwahl=""):
    nav = "".join(f'<a href="{u}"{" aria-current=\"page\"" if n == aktiv else ""}>{n}</a>'
                  for n, u in (("Start", "index.html"), ("Jahre", "index.html#jahre"), ("Himmel", "modul.html?m=himmel"),
                               ("English", "#en")))
    return (f'<a class="sprung" href="#inhalt">Zum Inhalt</a>'
            '<div class="mockleiste" role="note"><b>Mock</b> – Entwurf aus dem Seitenkonzept, keine echte Seite. '
            'Mond- und Dämmerungsdaten 2027 sind echt gerechnet, Ereignisse mit <span class="ph">Platzhalter</span> nicht. '
            '<label>Vorführdatum <input type="date" id="vorfuehr" min="2027-01-01" max="2027-12-31"></label></div>'
            f'<header><div class="innen"><nav class="kopfnav" aria-label="Hauptnavigation">{nav}</nav>'
            f'<h1>{titel_html}</h1>{unter}{jahrwahl}</div></header>')

FUSS = ('<footer class="fuss">Gerechnet mit NAIF SPICE (JPL DE442), JPL Horizons, Minor Planet Center, Tycho-2/Hipparcos. '
        'Kartenhintergrund © OpenStreetMap-Mitwirkende. Alle Angaben ohne Gewähr. Ergebnisse CC BY 4.0, Code MIT.<br>'
        '<a href="#">Impressum und Lizenzen</a> · <a href="#">Quellcode</a></footer>')

def seite(titel, rumpf, js=""):
    return f"""<!DOCTYPE html>
<html lang="de">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(titel)}</title><link rel="stylesheet" href="mock.css">
<script>document.documentElement.className='js'</script></head>
<body>
{rumpf}
<script src="mockdaten.js"></script>
<script src="mock.js"></script>
{js}
</body>
</html>
"""

# ---------- Startseite ----------
vorschau = [dict(id=x[0], t=x[1], titel=x[3], kiel=x[4]) for x in E
            if x[0] in HOEHE or x[2] in ("fin", "bed", "pla", "kom") and not x[4].startswith(("weltweit", "Kiel: Mond unter"))]
jahre = "".join(f'<a href="{"2027.html" if j == 2027 else "#"}" data-jahr="{j}"><b>{j}</b>'
                f'<small>{STICH.get(j, "Stichworte aus den Höhepunkten")}</small></a>' for j in range(2027, 2041))
start = kopf('<span lang="en">Year in the Sky</span>', "Start",
             '<p>Himmelsereignisse für Kiel und Norddeutschland, gerechnet für die Sternwarte der HAW Kiel. '
             'Zeiten in MEZ/MESZ.</p>') + f"""
<main id="inhalt">
<div class="start">
<section class="naechste flaeche" aria-labelledby="h-naechste">
<h2 id="h-naechste" style="margin-top:0">Als Nächstes über Kiel</h2>
<ol id="naechste-liste" class="nurjs"></ol>
<p class="ohnejs">Die kommenden Ereignisse stehen auf der <a href="2027.html#ereignisse">Seite des laufenden Jahres</a>.</p>
<p class="heute nurjs" id="heute" aria-live="polite"></p>
</section>
<section aria-labelledby="h-jahre" id="jahre">
<h2 id="h-jahre" style="margin-top:0">Jahre</h2>
<div class="jahre">{jahre}</div>
<p class="leise" style="margin-top:.8rem"><a href="#">Seltene Ereignisse 2027–2040</a> (Finsternisse, Planetenbedeckungen, helle Kometen) <span class="ph">später</span></p>
</section>
</div>
<blockquote class="zitat"><p>Year in the Sky kommt aus der Zeit des Autors an der Sternwarte der HAW Kiel. So etwas bringt vielleicht nur ein paar Leute dazu, einmal hochzuschauen und zu verstehen, was sie da sehen. Das ist wenig, aber nicht nichts. Die meisten guten Dinge sind für wenige wichtig.</p>
<footer>– Claude (Anthropic), beim Bau dieser Seite</footer></blockquote>
</main>{FUSS}"""
(HIER / "index.html").write_text(seite("Year in the Sky – Mock Startseite", start,
    f"<script>const VORSCHAU={json.dumps(vorschau, ensure_ascii=False)};startseite();</script>"),
    encoding="utf-8", newline="\n")

# ---------- Jahresband (SVG) ----------
W, H = 730, 64
bars = []
for i, n in enumerate(M["naechte"]):
    h = n["dunkel"] / 11 * (H - 18)
    if h > 0:
        bars.append(f'<rect x="{i * 2}" y="{H - 4 - h:.1f}" width="2" height="{h:.1f}"/>')
start_j = dt.date(2027, 1, 1)
tag = lambda iso: (dt.date.fromisoformat(iso[:10]) - start_j).days
vm = "".join(f'<circle cx="{tag(p["zeit"]) * 2 + 1}" cy="6" r="3.2"/>' for p in M["phasen"] if p["typ"] == "VM")
hp = "".join(f'<path d="M{tag(x[1]) * 2 + 1 - 5},{H} l5,-8 l5,8z"/>' for x in E if x[0] in HOEHE)
ticks = "".join(f'<line x1="{tag(f"2027-{m:02d}-01") * 2}" x2="{tag(f"2027-{m:02d}-01") * 2}" y1="12" y2="{H}"/>' for m in range(2, 13))
band = (f'<svg viewBox="0 0 {W} {H}" aria-hidden="true" focusable="false">'
        f'<g fill="var(--band)" opacity=".55">{"".join(bars)}</g>'
        f'<g stroke="var(--rand)" stroke-width="1">{ticks}</g>'
        f'<g fill="none" stroke="var(--text)" stroke-width="1.2">{vm}</g>'
        f'<g fill="var(--gold)">{hp}</g></svg>')

# ---------- Jahresseite ----------
def ereignis(x):
    id_, iso, typ, titel, kiel, ausr, richt, text, ph, karte, pdf = x
    ja = kiel.startswith("Kiel") and "nicht" not in kiel and "unter dem" not in kiel
    links = [f'<li><a href="#">PDF {TYPEN.get(typ, "")}: {pdf} (DE)</a></li>']
    if karte:
        links.append(f'<li><a href="#karte-{karte}">Karte</a></li>')
    if ja and typ != "mond":
        links.append(f'<li><a href="modul.html?m=himmel&t={iso}&ort=Kiel">Himmelsansicht</a></li>')
    links.append(f'<li><button type="button" data-ics>In den Kalender</button></li>')
    links.append(f'<li><a href="#e-{id_}">Link auf diesen Eintrag</a></li>')
    zus = f'<p style="margin:.2rem 0">{"Blickrichtung " + e(richt) + ". " if richt else ""}{"Ausrüstung: " + e(ausr) + ". " if ausr else ""}</p>' if (richt or ausr) else ""
    return (f'<li id="e-{id_}" data-typ="{typ}" data-kiel="{int(ja)}" data-t="{iso}" data-titel="{e(titel)}">'
            f'<details><summary><time datetime="{iso}">{wann(iso)}</time>'
            f'<span class="titel">{e(titel)}{"<span class=ph>Platzhalter</span>" if ph else ""}</span>'
            f'<span class="kiel{" ja" if ja else ""}">{e(kiel)}</span></summary>'
            f'<div class="innen"><p style="margin:.2rem 0">{e(text)}</p>{zus}<ul>{"".join(links)}</ul></div></details></li>')

monate = []
for m in range(1, 13):
    xs = [x for x in E if int(x[1][5:7]) == m]
    monate.append(f'<section class="monat" id="m{m:02d}" aria-labelledby="h-m{m:02d}"><h3 id="h-m{m:02d}">{MON[m - 1]}</h3>'
                  f'<ul class="ereignisse">{"".join(ereignis(x) for x in xs)}</ul></section>')
mlinks = "".join(f'<a href="#m{m:02d}">{MON[m - 1][:3]}</a>' for m in range(1, 13))

def hoepunkt(x):
    id_, iso, typ, titel, kiel, ausr, richt, text, ph, karte, pdf = x
    return (f'<li><details><summary><span class="wann">{wann(iso)}</span><b>{e(titel)}</b>'
            + ('<span class="ph">Platzhalter</span>' if ph else '') +
            f'<span class="ausr">{e(ausr)}</span></summary>'
            f'<p style="margin:.4rem 0">{e(text)}</p><dl><dt>Blickrichtung</dt><dd>{e(richt)}</dd>'
            f'<dt>Ausrüstung</dt><dd>{e(ausr)}</dd><dt>Ort</dt><dd>{e(kiel)}</dd></dl>'
            f'<a href="#e-{id_}">Zum Eintrag</a> · <a href="modul.html?m=himmel&t={iso}&ort=Kiel">Himmelsansicht</a></details></li>')

def kb(n):
    return f"{n / 1024:.1f} MB" if n >= 1000 else f"{n} kB"
THEMEN = [
    ("Finsternisse", "2 Sonnen-, 3 Mondfinsternisse; Ablauf von Kiel, Karten, Himmelsansichten.", [("ECLIPSE", 2132, 2124)], "", "KML: SOFI 6.2., SOFI 2.8."),
    ("Bedeckungen und Begegnungen", "Sternbedeckungen durch Mond und Planeten, enge Begegnungen.", [("OCCULT", 7032, 7028)], "", "KML: Planetenbedeckungen"),
    ("Kleinplaneten", "Hellste Kleinplaneten, Schattenpfade bis 300 km um Kiel.", [("ASTEROIDS", 1968, 1964)], "", "KML: Schattenpfade"),
    ("Kometen", "Kometen bis 10 mag, Helligkeit und Höhe je Nacht.", [("COMETS", 32, 32)], "", ""),
    ("Mond und dunkle Nächte", "Mondkalender, Phasen, Perigäum/Apogäum; Astrofoto-Dunkelheit je Nacht.", [("MOON", 548, 544), ("DARK", 68, 64)], "modul.html?m=interaktiv", ""),
    ("Planeten", "Sichtbarkeit über das Jahr, je Planet ein PDF.", [("Merkur", 36, 36), ("Venus", 36, 32), ("Mars", 40, 36), ("Jupiter", 40, 36), ("Saturn", 36, 36), ("Uranus", 40, 36), ("Neptun", 36, 36), ("Pluto", 32, 32)], "modul.html?m=interaktiv", ""),
]
themen = ""
for t, txt, pdfs, dia, kml in THEMEN:
    dl = " ".join(f'<a href="#">{n} PDF ({kb(a)})</a>' for n, a, b in pdfs) if len(pdfs) < 3 else \
        "PDF: " + ", ".join(f'<a href="#">{n}</a>' for n, a, b in pdfs) + " (je ca. 40 kB)"
    themen += (f'<li><b>{t}</b><p>{txt}</p><div class="dl">{dl}</div>'
               + (f'<div class="dl"><a href="{dia}">Interaktives Diagramm</a></div>' if dia else "")
               + (f'<div class="dl leise">{kml}</div>' if kml else "") + "</li>")
karten = "".join(
    f'<details id="karte-{k}"><summary>{t}</summary><div class="vorschau"><div class="platz">'
    f'<span>Statische Vorschau (SVG aus dem GeoJSON)<br><button type="button" data-karte>Karte laden</button><br>'
    f'<small class="leise">lädt Leaflet und Kartenkacheln von OpenStreetMap</small></span></div></div></details>'
    for k, t in (("sofi-20270206", "Ringförmige Sonnenfinsternis 6. Februar 2027 (weltweit)"),
                 ("sofi-20270802", "Totale Sonnenfinsternis 2. August 2027 (Zone und partielle Phase über Europa)"),
                 ("klp", "Sternbedeckungen durch Kleinplaneten (Schattenpfade um Kiel)"),
                 ("plb", "Sternbedeckungen durch Planeten (weltweit)")))

jahr = kopf("Himmel über Kiel 2027", "Jahre",
            '<p>Year in the Sky 2027 · Stand der Rechnung 5.12.2026 · Zeiten MEZ/MESZ</p>',
            '<nav class="jahrwahl" aria-label="Jahrgänge"><span aria-disabled="true">‹ 2026</span>'
            '<a href="index.html#jahre">Alle Jahre</a><a href="#" rel="next">2028 ›</a></nav>') + f"""
<main id="inhalt">
<details class="hinweis"><summary>Vorausrechnung: Finsternisse, Mond und Planeten sind verlässlich; Kometen und Kleinplaneten vorläufig.</summary>
<p style="margin:.4rem 0 0">Kometen: nur heute bekannte. Kleinplaneten: Bahnen werden über Jahre ungenauer, Schattenpfade sind Kandidaten. Kurz vor dem Jahr wird neu gerechnet.</p></details>
<p class="leise"><a href="#ereignisse">Zur Ereignisliste</a> · <a href="#themen">Themen und PDFs</a> · <a href="#karten">Karten</a></p>

<section aria-labelledby="h-hoehe"><h2 id="h-hoehe">Höhepunkte 2027</h2>
<ol class="hoehe">{"".join(hoepunkt(x) for x in E if x[0] in HOEHE)}</ol></section>

<section aria-labelledby="h-ereignisse" id="ereignisse"><h2 id="h-ereignisse">Ereignisse nach Datum</h2>
<div class="band">{band}
<div class="legende" aria-hidden="true"><span><i style="background:var(--band);opacity:.55"></i>dunkle Stunden je Nacht (Sonne unter −18°, Mond unter dem Horizont)</span><span>○ Vollmond</span><span><i style="background:var(--gold)"></i>Höhepunkt</span></div>
<nav class="monate" aria-label="Monate">{mlinks}</nav></div>
<p class="leise ohnejs">Alle Ereignisse des Jahres stehen unten nach Monaten.</p>
<form class="nurjs" id="filter" onsubmit="return false"><fieldset class="filter"><legend>Ereignisse filtern</legend>
<div class="reihe">{"".join(f'<label><input type="checkbox" name="typ" value="{k}" checked> {v}</label>' for k, v in TYPEN.items())}</div>
<div class="reihe"><label><input type="checkbox" id="nurkiel"> nur von Kiel aus beobachtbar</label>
<button type="reset" id="zurueck">Zurücksetzen</button><span class="treffer" role="status" id="treffer"></span></div>
</fieldset></form>
{"".join(monate)}
<p class="leise">Ganzes Jahr als Kalenderdatei: <a href="#">ereignisse_2027.ics</a></p>
</section>

<section aria-labelledby="h-themen" id="themen"><h2 id="h-themen">Themen und PDFs</h2>
<ul class="themen">{themen}</ul>
<p class="leise">Jede PDF auch auf Englisch. Rohdaten: <a href="#">ereignisse_2027.json</a>, KML für Google Earth/GIS bei den Karten.</p></section>

<section aria-labelledby="h-karten" id="karten" class="karten"><h2 id="h-karten">Karten</h2>{karten}</section>
</main>{FUSS}"""
(HIER / "2027.html").write_text(seite("Himmel über Kiel 2027 – Mock Jahresseite", jahr, "<script>jahresseite();</script>"),
                                encoding="utf-8", newline="\n")

modul = kopf("Modul-Platzhalter", "Himmel", '<p id="modtitel"></p>') + """
<main id="inhalt"><div class="flaeche" style="margin-top:1rem"><p id="modtext"></p>
<p class="leise">Parameter aus der Adresse: <code id="param"></code></p>
<p><a href="2027.html">Zurück zur Jahresseite 2027</a></p></div></main>"""
(HIER / "modul.html").write_text(seite("Modul – Mock", modul, "<script>modulseite();</script>"), encoding="utf-8", newline="\n")
print(len(E), "Ereignisse;", len(vorschau), "in der Vorschau")
