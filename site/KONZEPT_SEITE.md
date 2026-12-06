# Seitenkonzept year-in-the-sky.github.io

Stand 6.12.2026. Entstanden in drei Runden mit Codex (gpt-6.1-sol) und Fable (claude-fable-5-2). Deren Antworten
waren ungeprüfte Befunde. Wo sie sich widersprachen, ist unten begründet entschieden. Nichts an `make_site.py`,
`plot_*.py` oder `build/tools/himmel/` geändert, nichts gepusht.

Mock zum Anklicken: `build/site/mock/mock_seite.html`, eine eigenständige Datei, Doppelklick genügt. Die
Einzelseiten `index.html`, `2027.html` und `modul.html` daneben brauchen einen Webserver. Erzeugt wird alles mit
`mockdaten.py`, `mockseiten.py` und `einzeldatei.py`. Mond- und Dämmerungsdaten 2027 im Mock sind echt (aus
`WEB_KIELSTW_2027.json`). Finsternis-, Bedeckungs-, Kometen- und Planetenzeilen sind als Platzhalter markiert.

## 1. Leitidee

Heute ist die Seite ein PDF-Regal. Wer wissen will, *wann* etwas los ist, muss PDFs öffnen. Künftig führen
**Datum und Beobachtbarkeit von Kiel aus** durch die Seite. PDFs, Karten und interaktive Diagramme vertiefen.

Grundlage ist **eine Datei je Jahr, `ereignisse_<J>.json`**. Ein neues Skript `ereignisse.py` erzeugt sie aus den
CSVs, die die Rechenläufe ohnehin schreiben (ECLIPSE, OCCULT, MOON, DARK, Planeten, COMETS, ASTEROIDS), und aus
`WEB_KIELSTW_<J>.json` (Dämmerung, Mond, Planeten). Es wird nichts neu gerechnet. Alle Texte entstehen aus
DE/EN-Bausteinen je Ereignistyp, es gibt keinen Freitext pro Jahr. So bleiben 14 Jahrgänge × 2 Sprachen pflegbar.

**Zielgruppen**, in dieser Reihenfolge:
1. Aktive Amateure in Norddeutschland. Sie kommen wieder, oft am Handy, und fragen: „Was lohnt sich demnächst?“
2. Planer: Astrofotografie, Verein, Schule. Sie sitzen am Desktop und wollen Listen und Kalenderexport.
3. Besucher über Suchmaschinen („Mondfinsternis 2028 Kiel Uhrzeit“). Sie brauchen die Antwort als HTML-Text.
4. Nachnutzer, die sich für Methode, Code und Lizenz interessieren. Dafür reichen Fußzeile und Impressum.

Die Texte der Höhepunkte sind so geschrieben, dass auch Laien sie verstehen.

## 2. Seitenstruktur

```
/                         Startseite DE        /en/  EN
/<J>/                     Jahresseite DE       /<J>/en/
/<J>/interaktiv/          Planeten, Mond, Dämmerung interaktiv (Modul Diagramm-Session, Prototyp steht)
/himmel/?t=&lat=&lon=&az= Himmelsansicht, Kiel vorbelegt, Standort frei (Modul, s. Abschnitt 7)
/ereignisse/              Seltene Ereignisse 2027–2040 (später)
/impressum/               bleibt
<J>/daten/WEB_KIELSTW_<J>.json  Daten der Diagramme (~360 KB)
<J>/ereignisse_<J>.json   Ereigniskatalog (sprachneutral)
<J>/ereignisse_<J>.ics    Jahreskalender (je Sprache)
naechte.json              Vorschau für die Startseite (klein, alle Jahre)
```

Die Kopfnavigation ist auf allen Seiten gleich: **Start · Jahre · Himmel · English/Deutsch**. Sie hat vier Einträge
und bricht auch bei 360 px nicht um. Der Sprachwechsel behält den Anker. Bestehende URLs bleiben unverändert.

### Startseite
1. Kopf: *Year in the Sky* (`lang="en"`), dazu ein Satz: „Himmelsereignisse für Kiel und Norddeutschland,
   gerechnet für die Sternwarte der HAW Kiel. Zeiten in MEZ/MESZ.“
2. **Als Nächstes über Kiel**: drei kommende, von Kiel aus sichtbare Ereignisse, je mit Datum, Uhrzeit, einer Zeile
   Text und einem Link auf den Eintrag der Jahresseite. JS wählt die Ereignisse nach dem heutigen Datum aus. Ohne JS
   steht dort nur ein Link „Ereignisse des Jahres“. Eine beim Bau eingefrorene Vorschau wäre 2035 veraltet.
3. **Heute Nacht**, ein Satz unter dem Block, nur wenn das Datum in einem gerechneten Jahr liegt: „Heute Nacht
   (6./7. Dez., Kiel): astronomisch dunkel 18:10–6:13, ohne Mond 4,3 h. Mond 66 % beleuchtet, unter 1:58.“
4. **Jahre**: Raster 2027–2040, das laufende Jahr per JS hervorgehoben, je Kachel zwei Stichworte aus den
   Höhepunkten.
5. Link „Seltene Ereignisse 2027–2040“, sobald es die Seite gibt.
6. Zitat und Fußzeile bleiben wie heute.

### Jahresseite
1. Kopf: „Himmel über Kiel 2027“, darunter „Year in the Sky 2027 · Stand der Rechnung <Datum> · Zeiten MEZ/MESZ“
   und ‹ 2026 · Alle Jahre · 2028 ›. Nicht vorhandene Jahre erscheinen als Text, nicht als Link.
2. Hinweis Vorausrechnung: eine Zeile, Einzelheiten zum Aufklappen. Darunter Sprunglinks „Zur Ereignisliste ·
   Themen und PDFs · Karten“.
3. **Höhepunkte 2027**: 3–5 Einträge. Am Handy steht je Eintrag eine Zeile (Datum, Titel, Ausrüstung), der Rest
   klappt auf: ein Satz, Blickrichtung mit Höhe, Ausrüstung, Links „Zum Eintrag“ und „Himmelsansicht“.
4. **Jahresband**: statisches SVG mit den dunklen Stunden je Nacht, den Vollmonden und Marken für die Höhepunkte.
   Darunter stehen die zwölf Monate als HTML-Links #m01…#m12. Am Desktop bilden sie eine Zeile, am Handy 2 × 6
   Knöpfe zu 44 px. Das SVG ist `aria-hidden`, weil die Liste dasselbe enthält. Das Band ersetzt eine eigene
   Monatsnavigation.
5. **Ereignisse nach Datum**: statisches HTML, nach Monaten gegliedert und ohne JS vollständig lesbar. Jeder Eintrag
   ist ein `<details>`. Zugeklappt zeigt er Zeit (`<time>`), Titel und Kiel-Bezug („Kiel: partiell sichtbar“ oder
   „weltweit, in Kiel nicht sichtbar“). Aufgeklappt folgen ein Satz, Blickrichtung, Ausrüstung und die Links: PDF,
   Karte, Himmelsansicht, „In den Kalender“ und „Link auf diesen Eintrag“. Desktop und Handy teilen dasselbe Markup,
   nur das CSS-Grid ändert sich.
   Filter (nur mit JS sichtbar): Checkboxen für die Typen Finsternis, Bedeckung, Mond, Planeten, Kometen und
   Kleinplaneten, dazu „nur von Kiel aus beobachtbar“, alles in `fieldset`/`legend`. Dazu kommen „Zurücksetzen“
   und eine Trefferzahl mit `role="status"`. Leere Monate verschwinden. Am Handy ist der Filter eingeklappt
   („Filtern · 35 Ereignisse“). Führt ein Anker auf einen ausgefilterten Eintrag, wird der Filter gelöst und der
   Eintrag aufgeklappt.
6. **Themen und PDFs**: eine schlichte Liste (Finsternisse, Bedeckungen, Kleinplaneten, Kometen, Mond und dunkle
   Nächte, Planeten). Jeder Punkt hat einen Satz, PDF-Links mit Größe (OCCULT 7 MB, ECLIPSE 2 MB: am Handy wichtig),
   den Link „Interaktiv“ und die KML. Die bisherigen Kacheln und ein eigener Download-Block entfallen, sonst stünden
   dieselben PDFs doppelt da.
7. **Karten**: je Karte ein zugeklapptes `<details>` mit statischer SVG-Vorschau, die aus dem GeoJSON entsteht.
   Erst der Knopf „Karte laden“ holt Leaflet und die OSM-Kacheln. Das entlastet das Handy und schützt die
   Privatsphäre: Ohne Klick gehen keine IP-Adressen an unpkg oder OSM.
8. Fußzeile wie heute.

## 3. Wireframes

Startseite, Desktop:
```
┌──────────────────────────────────────────────────────────────────────────┐
│ Start  Jahre  Himmel  English                                            │
│ Year in the Sky                                                          │
│ Himmelsereignisse für Kiel und Norddeutschland … Zeiten in MEZ/MESZ.     │
├──────────────────────────────────────────────────────────────────────────┤
│ ┌ Als Nächstes über Kiel ───────────┐  Jahre                             │
│ │ 2. Aug., 11:00                    │  ┏2027━━━━━━━━┓ ┌2028────────┐    │
│ │ Totale SoFi, in Kiel partiell     │  ┃SoFi 2.8. … ┃ │…           │    │
│ │ 20. Feb.  Mars in Opposition      │  ┗━━━━━━━━━━━━┛ └────────────┘    │
│ │ 18. Okt.  Saturn in Opposition    │  ┌2029┐ ┌2030┐ …  ┌2040┐          │
│ │ ───────────────────────────────── │  Seltene Ereignisse 2027–2040 →    │
│ │ Heute Nacht (6./7. Dez., Kiel):   │                                    │
│ │ dunkel 18:10–6:13, Mond 66 % …    │                                    │
│ └───────────────────────────────────┘                                    │
│              ┃ „Year in the Sky kommt aus der Zeit …“ (Zitat)            │
└──────────────────────────────────────────────────────────────────────────┘
```

Jahresseite, Handy (360 px):
```
┌──────────────────────────────┐
│ Start Jahre Himmel English   │
│ Himmel über Kiel 2027        │
│ Stand 5.12.2026 · MEZ/MESZ   │
│ [‹ 2026] [Alle Jahre][2028 ›]│
├──────────────────────────────┤
│ ▸ Vorausrechnung: …          │
│ Zur Ereignisliste · Themen … │
│ Höhepunkte 2027              │
│ ┃20. Feb. Mars Opp.   Auge ▸ │
│ ┃17. Apr. Mond/Regulus Fgl ▸ │
│ ┃ 2. Aug. SoFi partiell  F ▸ │
│ Ereignisse nach Datum        │
│ ▁▃▅█▅▃ ▁▃█▅ … (Jahresband)   │
│ [Jan][Feb][Mär][Apr][Mai][Jun]│
│ [Jul][Aug][Sep][Okt][Nov][Dez]│
│ ▸ Filtern · 35 Ereignisse    │
│ Januar                       │
│ 7. Jan., 21:56          Kiel │
│ Neumond: dunkle Nächte    ▸  │
│ …                            │
└──────────────────────────────┘
```

Eintrag aufgeklappt:
```
│ 2. Aug., 11:00   Totale Sonnenfinsternis, in Kiel partiell   Kiel: partiell sichtbar │
│                  Totalität über Spanien und Nordafrika; in Kiel bedeckt der Mond …    │
│                  Blickrichtung S, 50°. Ausrüstung: Sonnenfilter.                       │
│                  PDF Finsternisse · Karte · Himmelsansicht · In den Kalender · Link   │
```

## 4. Bedien- und Info-Elemente

Aufwand: S = bis ein halber Tag, M = 1–2 Tage, L = mehr. Die Angaben gelten jeweils für DE und EN zusammen.

| Element | Zweck | Aufwand |
|---|---|---|
| `ereignisse.py` → `ereignisse_<J>.json` | eine Datenbasis für Liste, Höhepunkte, Vorschau, ICS | M |
| Plausibilitätsprüfung beim Bau | CSV-Kopfzeilen, 12–13 Vollmonde, 2–7 Finsternisse, eindeutige IDs, verschwundene IDs melden, fehlende Übersetzungsbausteine → Abbruch | S |
| Ereignisliste nach Monaten (statisch) | „was ist wann los“ ohne PDF, für Suchmaschinen lesbar | M |
| Filter (Typ, nur Kiel) mit Trefferzahl | Liste eingrenzen, ohne JS entbehrlich | S |
| „In den Kalender“ je Eintrag (JS-Blob) + Jahres-ICS (statisch) | Planung; Jahres-ICS ist der Rückfall für iOS | S |
| Kopfnavigation + ‹ Vorjahr · Alle Jahre · Folgejahr › | zwischen Jahren und Sprachen wechseln, ohne über die Startseite zu gehen | S |
| Höhepunkte 3–5 je Jahr, Regeln + optional `auswahl.json` | Einstieg in ein Jahr; ersetzt „Die fünf lohnendsten Beobachtungen“ | M |
| „Als Nächstes über Kiel“ (Startseite) | Grund zum Wiederkommen | S |
| „Heute Nacht“ (Startseite) | Dunkelheit und Mond auf einen Blick | S |
| `naechte.json` (klein) | Daten für „Heute Nacht“ und „Als Nächstes“, damit die Startseite nicht 330 KB lädt | S |
| Jahresband (SVG) + Monatslinks | Jahresüberblick: dunkle Phasen, Vollmonde, Höhepunkte | S |
| Themenliste mit PDF-Größen, Diagramm-Link, KML | Vertiefung, ersetzt Kacheln und Download-Block | S |
| Karten eingeklappt, SVG-Vorschau, Laden auf Klick | Handy, Ladezeit, Datenschutz | M |
| Stichworte je Jahr auf der Startseite | Jahre unterscheidbar machen | S |
| „Stand der Rechnung“ je Jahresseite | Nachvollziehbarkeit nach Neurechnung | S |
| Dunkelmodus über `prefers-color-scheme` (CSS-Variablen) | Nachtnutzung; eigene Link- und Hinweisfarben, 4,5:1 geprüft, Hintergrund-SVG gedimmt und invertiert | S |
| Barrierefreiheit: Sprunglink, Fokusrahmen, `lang`, `details`, Textalternativen | Pflicht, kein Extra | S |
| Einbindung `/<J>/interaktiv/` | Link aus Themenliste, Höhepunkten und Einträgen (`?t=`) | S |
| Einbindung `/himmel/` | Link aus allen sichtbaren Ereignissen mit Zeit und Blickrichtung | S (Modul selbst L) |
| `/ereignisse/` Seltene Ereignisse 2027–2040 | Suchmaschinen, Langfristplanung | S |

## 5. Ereigniskatalog

```json
{"v":1, "jahr":2027, "stand":"2026-12-05", "ort":{"id":"KIELSTW","lat":54.3333,"lon":10.1803},
 "ereignisse":[
  {"id":"sofi-20270802", "typ":"fin", "art":"sofi_partiell_kiel",
   "zeiten":{"beginn":"…Z","max":"2027-08-02T09:0xZ","ende":"…Z"},
   "kiel":"ja|nein|unbekannt", "ausruestung":"auge|fernglas|teleskop|sonnenfilter",
   "hoehe":50, "azimut":180, "mag":null, "groesse":0.3,
   "text":{"baustein":"sofi_kiel_partiell","param":{"groesse":0.3}},
   "pdf":"ECLIPSE", "karte":"SOFI_20270802", "rang":0.92}
 ]}
```

- **Zeiten** stehen in UTC und tragen ihre Bedeutung (Beginn, Maximum, Ende). Angezeigt wird MEZ/MESZ über
  `Europe/Berlin`: im Browser mit `Intl`, im Generator mit `zoneinfo`. Achtung: Unter Windows fehlt `tzdata`
  (`pip install tzdata`), sonst greift die EU-Regel wie in `mockdaten.py`. Ins ICS kommen UTC-Zeiten.
  Kontaktzeiten und Beobachtungsfenster werden getrennt bezeichnet.
- **IDs** bestehen aus Typ und Objekt, nicht aus Uhrzeit oder Titel: `bed-mond-regulus-1`, `kom-12p-max`,
  `pla-mars-opp`. Das Datum gehört nur bei Finsternissen dazu. So überleben die Anker eine Neurechnung. Der Bau
  meldet IDs, die gegenüber dem letzten Stand verschwunden sind.
- **kiel** kennt „unbekannt“. Eine fehlende Berechnung darf nicht als „unsichtbar“ erscheinen.
- **Rang** für die Höhepunkte, nach Regeln: von Kiel aus sichtbar, Höhe, Dunkelheit, Seltenheit, Helligkeit.
  `auswahl.json` je Jahr kann Einträge ergänzen, ausschließen oder umsortieren, ausschließlich über IDs. Eine
  unbekannte ID bricht den Bau ab.
- **Größe**: Die Ereignisliste hängt von Schwellen ab (siehe Fragen). Zielgröße sind 40–120 Einträge je Jahr. Die
  vollständigen Listen bleiben in den PDFs.
- Filter und ICS lesen `data-`Attribute im HTML, die Jahresseite lädt also gar kein JSON. Das JSON ist für die
  Startseite, für Nachnutzer und für `/ereignisse/` da.

## 6. Reihenfolge der Umsetzung

1. `ereignisse.py` mit Plausibilitätsprüfung; Ereignisliste auf der Jahresseite; Karten einklappen; Themenliste
   statt Kacheln (M). Danach ist die Seite schon deutlich nützlicher.
2. Kopfnavigation, Jahreswechsel, Stand der Rechnung, Barrierefreiheits-Grundlagen (S).
3. `naechte.json`, „Als Nächstes über Kiel“, „Heute Nacht“, Stichworte auf den Jahreskacheln (S–M).
4. Höhepunkte mit Regeln und `auswahl.json`; Filter; ICS (M).
5. Jahresband; Dunkelmodus (S je).
6. `/<J>/interaktiv/` verlinken, sobald freigegeben; `/himmel/` einhängen, sobald das Modul im Browser läuft (S je).
7. `/ereignisse/` über alle Jahre (S).

Schritte 1–5 gehören in `make_site.py`. Das sollte erst geschehen, wenn die Diagramm-Session ihren Link in
`make_site.py` gesetzt hat, damit sich die Änderungen nicht überschneiden. `ereignisse.py` ist eigenständig und
kann sofort entstehen.

## 7. Abstimmung mit den laufenden Modulen

- **Diagramme** (Session „Interaktive Planeten- und Mond-Diagramme“, Angaben der Session vom 6.12.): Die Seiten
  heißen `<J>/interaktiv/` und `<J>/en/interaktiv/`. Die Daten liegen in `<J>/daten/WEB_KIELSTW_<J>.json`
  (~360 KB, gzip ~145 KB). `himmel.js` und `himmel.css` liegen einmal im Wurzelordner, mit eigenem SVG und ohne
  Bibliothek. Eingebaut wird das Modul über `<main id="hb" data-json="…">` mit den Containern `#hb-sicht`,
  `#hb-himmel-box` und `#hb-mond`, die `himmel.js` derzeit alle drei braucht. Das Konzept übernimmt diesen Aufbau.
  Für den Ereigniskatalog liefert die JSON je Planet die besten Nächte (`beste`) und Beobachtungsfenster
  (`fenster`), dazu Mondphasen, Apsiden, Super- und Minimond sowie die Dämmerung. Daraus speisen sich die
  Planeten- und Mondeinträge sowie `naechte.json`. Finsternisse, Bedeckungen und Kometen kommen aus den übrigen
  CSVs. Wünsche an das Modul: Es soll einen Zeitpunkt aus der Adresse (`?t=`) annehmen, damit Ereignislinks an die
  richtige Stelle springen. Für `/himmel/` soll `#hb-himmel-box` auch allein laufen, ohne die anderen beiden
  Container. Am Handy soll es Tippen statt Hover unterstützen; das ist dort schon als offen notiert. Noch ist es
  ein Prototyp für 2027, der auf Thomas' OK wartet.
- **Himmelsansicht**: Die Session „star-charter-Ersatz“ baut in Python (`build/tools/himmel/`) Karten für die PDFs.
  Die Himmelsansicht im Browser rechnet mit `build/site/himmel.js` der Diagramm-Session (siehe §11.9). Das
  `web/himmel.js` der Himmelskarten-Session bleibt eine Demo. Den Sternkatalog liefert die Himmelskarten-Session
  über `sternkatalog.py [--vmax] [--epoche] [--grenzen]` als `sternkatalog.json`. Er umfasst 1641 Sterne bis
  5,0 mag plus alle Liniensterne, Namen DE/EN/Bayer, 749 Linien und 89 Sternbilder, J2000 mit Eigenbewegung bis
  2034. Er wiegt 108 KB, gzip ~40 KB; mit IAU-Grenzen sind es 330 KB. Festgelegt: **`/sternkatalog.json` im
  Wurzelordner neben `himmel.js`, gültig für alle Jahre, ohne Sternbildgrenzen**. Die Grenzen kosten 220 KB und
  sind für die Ansicht entbehrlich. Laden wird der Katalog nur `/himmel/` und die Himmelsbox auf
  `<J>/interaktiv/`. Eine Epoche (2034) reicht für 2026–2042. Bei ±8 Jahren Abstand liegt der Fehler im Median bei
  0,4″, zu 95 % unter 3,4″, am größten bei Arktur mit 18″. Das ist weniger als ein Pixel. Erst um 2050 ist ein
  Neubau mit `--epoche 2050` nötig. Einzelheiten in `himmel-api.md`
  im gemeinsamen Notizordner.
- Beide Module übernehmen CSS-Variablen und Kopfnavigation der Seite, damit Dunkelmodus und Stil überall gleich sind.

## 8. Bewusst weggelassen

Suche, Konten, Favoriten, Benachrichtigungen, Wetter. Umrechnung der Ereignisliste auf andere Standorte: Die
Liste bleibt bei Kiel, mit dem Satz, dass Zeiten in Norddeutschland nur um Minuten abweichen. Der freie Standort
gehört in `/himmel/`. Ebenfalls weggelassen: Seiten je Monat oder je Ereignis (Anker genügen), JSON-LD, ein eigener
Download-Block, der Filter „bloßes Auge“ (die Ausrüstung steht im Eintrag), Links auf PDF-Seitenzahlen (sie
brechen bei jeder Layoutänderung, und iOS ignoriert `#page`), Rotlicht auf der ganzen Seite (wenn überhaupt, dann
nur in `/himmel/`).

## 9. Wer was vorgeschlagen hat

- Beide: Ereigniskatalog als Grundlage, Liste nach Datum, ICS, Standortwahl nur in den Modulen, keine Ereignis-Seiten.
- Codex: Kiel im Titel, „lieber drei brauchbare als fünf erzwungene“ Höhepunkte, IDs aus der Ereignisidentität,
  Formularsemantik, Hintergrund-Kontrast, Manifest der vorhandenen Jahre.
- Fable: „Heute Nacht“, Jahresband, Stichworte auf den Jahreskacheln, `data-`Attribute statt JSON auf der
  Jahresseite, kleine `naechte.json`, iOS-Rückfall für ICS, „Stand der Rechnung“.
- Entschieden habe ich:
  - **Jahresband ja.** Codex war dagegen. Es kostet wenig, die Daten liegen vor, und es ersetzt die
    Monatsnavigation, statt sie zu verdoppeln.
  - **Karten in der Jahresseite eingeklappt statt auf eigener Seite.** Codex wollte eine eigene Seite. Die Karte
    gehört zum Ereignis. Laden auf Klick löst das Gewicht- und Datenschutzproblem auch ohne eigene Seite.
  - **Dunkelmodus ohne Schalter.** Das ist weniger Bedienung und braucht keinen gespeicherten Zustand.
  - **Diagramme auf einer Seite `/<J>/interaktiv/`.** Fable schlug `/planeten/` und `/mond/` getrennt vor. Ich
    folge dem Prototyp, der beides auf einer Seite zeigt.

## 10. Offene Fragen an Thomas

1. **Schwellen der Ereignisliste**: Bis zu welcher Sternhelligkeit kommen Mondbedeckungen in die Liste (etwa bis
   4 mag, also nur hellere Sterne)? Kommen alle Kleinplaneten-Bedeckungen hinein oder nur solche mit Pfad näher als
   100 km? Davon hängt ab, ob ein Jahr 60 oder 400 Einträge hat.
2. **Höhepunkte**: Reicht die Automatik, oder willst du je Jahr kurz mit `auswahl.json` nachsteuern? Das wären
   14 kleine Dateien.
3. **CSV-Rohdaten**: Liegen die CSVs der Läufe 2027–2040 noch (Laufordner `OUT`, ggf. auf galvatron)? Sonst müsste
   `run_year.sh` für jedes Jahr einmal laufen, damit `ereignisse.py` Futter hat. Bisher landen nur PDF/KML in
   `ergebnis_<J>`.
4. **Neubau-Rhythmus**: Werden alle Jahre jährlich neu gerechnet, wegen Kometen und Kleinplaneten, oder bleiben
   sie nach dem Bau stehen? Das betrifft „Stand der Rechnung“, die Anker-Stabilität und die Git-Historie (das Repo
   hat 479 MB `.git` bei 419 MB Inhalt, und jeder Neulauf kommt mit bis zu 33 MB je Jahrgang hinzu).
5. **Englischer Jahrestitel**: „Sky over Kiel 2027“ oder „… Northern Germany“? Und soll der deutsche Titel
   „Himmel über Kiel 2027“ lauten, mit „Year in the Sky 2027“ als Unterzeile?
6. **Dunkelmodus**: Soll das Hintergrund-SVG im Dunkeln invertiert und stark gedimmt erscheinen (wie im Mock),
   oder lieber ganz entfallen?
7. **Leaflet**: Weiter von unpkg laden oder lokal ablegen? Mit „Laden auf Klick“ betrifft das nur noch Leute, die
   eine Karte öffnen.
8. **Meteorströme** (Perseiden, Geminiden) fehlen bisher ganz. Sollen sie in den Katalog? Das wäre eine kleine
   feste Tabelle plus die Mondphase zum Maximum.
9. **Himmelsansicht im Browser**: Soll `/himmel/` auf `himmel.js` der Diagramm-Session aufbauen, mit dem
   Sternkatalog aus der Himmelskarten-Session? Und welche Session übernimmt das?

## 11. Entscheidungen von Thomas (6.12.2026)

1. **Ereignisliste**: alles, was gerechnet ist (~400 Einträge je Jahr), mit Filtern nach Helligkeit und Ausrüstung
   (bloßes Auge / Fernglas / Teleskop). Damit ist der Filter „bloßes Auge“ aus Abschnitt 8 doch gewollt.
2. **Höhepunkte**: Automatik nach Regeln, optional übersteuerbar mit `auswahl_<J>.json` (`dazu`/`weg`).
3. **CSV-Rohdaten**: liegen auf galvatron vollständig vor, 26–32 CSVs je Jahr in
   `C:\Users\ssh-claude\rechner\ayear\charts\<J>\` (2027 direkt in `charts\`). Kein Neulauf nötig.
4. **Rhythmus**: Planeten, Mond und Finsternisse bleiben nach dem Bau stehen. Kometen und Kleinplaneten werden
   jährlich nachgerechnet. Die Seite zeigt „Stand der Rechnung“ je Teil.
5. **Titel**: „Himmel über Norddeutschland und Regionen der Erde“. Die Seite soll über Kiel hinausgehen. Die
   Ereignisliste bleibt bei Kiel; `/himmel/` und die Finsternis-/Bedeckungskarten decken andere Regionen ab.
   EN: „Sky over Northern Germany and regions of the Earth“ (von Thomas bestätigt). Unterzeile
   „Year in the Sky <J> · Zeiten MEZ/MESZ für Kiel“.
6. **Dunkelmodus**: automatisch; Hintergrund-SVG invertiert und stark gedimmt.
7. **Leaflet**: lokal im Repo, Kacheln erst nach Klick auf „Karte laden“.
8. **Meteorströme**: die großen 8–10 als feste Tabelle (IMO) mit gerechneter Mondphase und Radiantenhöhe über
   Kiel zum Maximum.
9. **/himmel/**: baut auf `himmel.js` der Diagramm-Session auf; Sternkatalog (bis ~5 mag) und Koordinatenrechnung
   als Referenz aus `build/tools/himmel/` der Himmelskarten-Session.

## 12. Orte (Anforderung von Thomas, 6.12.2026)

Regionen oder Orte sollen nachträglich dazukommen können, ohne dass alles neu gerechnet wird. Kiel ist nur der
erste Eintrag einer Ortsliste.

**Ortsliste `data/orte.json`** (Format mit der Diagramm-Session abgestimmt; sie legt die Rechenseite fest, auf
galvatron `$AYEAR/data/orte.json`):

```json
{"v": 1, "standard": "kiel", "orte": [
  {"id": "kiel", "kuerzel": "KIELSTW", "naif": 399800, "name_de": "Kiel", "name_en": "Kiel",
   "lang_de": "Sternwarte der HAW Kiel", "lang_en": "Observatory of Kiel University of Applied Sciences",
   "lat": 54.3333, "lon": 10.1803, "hoehe": 20, "tz": "Europe/Berlin",
   "region_de": "Norddeutschland", "region_en": "Northern Germany", "seit": 2027}]}
```

- `standard`: Ort in der Wurzel der Seite (Kiel). `naif`: Körper-Code des Orts in SPICE (3998xx, nie umnummerieren).
- `id`: URL-Kennung (a–z, 0–9, -). `kuerzel` (A–Z0–9, höchstens 16 Zeichen): Kennung in den Dateinamen der Rechnung (`ECLIPSE_<kuerzel>_<J>.csv`,
  `WEB_<kuerzel>_<J>.json` …). `region_*`, `seit` sind optional.
- Lage und Länge müssen zu `WEB_<kuerzel>_<J>.json` passen; `ereignisse.py` bricht sonst ab (Abweichung > 0,01°).
- `tz` ist ein IANA-Name. Mit Zonendaten (Linux, `tzdata`) geht jede Zone; ohne nur europäische Zonen über die
  EU-Regel in `tools/ereignisse/zeit.py`. Kurznamen: MEZ/MESZ bzw. CET/CEST, WEZ/WESZ, OEZ/OESZ; sonst „Ortszeit (Zone)“.

**Was je Ort entsteht, was einmal:**

| einmal je Jahr (ortsunabhängig) | je Ort und Jahr |
|---|---|
| Finsternispfade und Zonen (SOFI-KML), Bahnen, Kataloge, `meteore_imo.csv`, `sternkatalog.json`, Himmelsdaten `daten_<J>.js` | CSVs und `WEB_<kuerzel>_<J>.json` der Rechnung, PDFs, `ereignisse_<ort>_<J>.json`, `ereignisse_<ort>_<J>_de/en.ics`, `heute_<ort>_<J>.json`, Jahres- und Startseite |

Ein neuer Ort braucht nur seine eigenen Läufe; vorhandene Orte bleiben unberührt.

**Aufrufe:**
`ereignisse.py <CSV> <J> <AUS> --ort <id> [--orte data/orte.json]` und
`make_site.py <ERGEBNISSE> <REPO> <J> --ort <id> [--orte …] --ereignisse <AUS>`.
`make_site.py` schreibt die Startseiten aller gebauten Orte neu, damit die Ortswahl den neuen Ort kennt.

**URL-Schema** (Kiel-URLs bleiben):

| | Kiel (Standardort) | weitere Orte |
|---|---|---|
| Startseite | `/`, `/en/` | `/<ort>/`, `/<ort>/en/` |
| Jahresseite | `/<J>/`, `/<J>/en/` | `/<ort>/<J>/`, `/<ort>/<J>/en/` |
| Interaktiv | `/<J>/interaktiv/` | `/<ort>/<J>/interaktiv/` |
| Satelliten | `/sat/ueberfluege.json` | `/sat/<ort>/ueberfluege.json` (optional; fehlt sie, entfällt der Teil) |
| für alle | `/himmel/`, `/impressum/`, `/stil.css`, `/seite.js`, `/karte.js`, `/leaflet/` | |

Die Himmelsansicht bekommt den Ort über `?ort=&lat=&lon=&tz=`. Die Links aus der Liste eines anderen Orts setzen
das selbst.

**Texte aus der Liste:**
- Titel: „Himmel über {region} und Regionen der Erde“; ohne Region steht der Ortsname.
- Unterzeile: „Year in the Sky {J} · Zeiten {Zone} für {Name}“.
- Startseite: „gerechnet für: {lang} · Zeiten {Zone}“.
- „Als Nächstes über {Name}“, „nur von {Name} aus sichtbar“, Kalendername „Himmel über {Name} {J}“.
- Ereignistexte („In {Name} bedeckt der Mond …“) kommen aus `texte.py`.

**Ortswahl:** Sie erscheint im Kopf der Startseite, sobald mehr als ein Ort gebaut ist. Das sind Links, kein
Formular, und sie funktionieren auch ohne JS.

**Getestet:** Kiel und ein Testort mit den Kiel-CSVs und der Zone Europe/London. Die Zeiten verschieben sich um
eine Stunde, Ortswahl und Texte stimmen. Es fehlt nur `/<ort>/<J>/interaktiv/`, weil `make_interaktiv.py` dafür
noch einen Ortsordner als Ziel braucht.
