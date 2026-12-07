# himmel – Himmelskarten ohne star-charter

Schlankes Modul für Year in the Sky: eigene Kataloge, ein Rechenkern für Ort und Zeit, statische Karten mit
matplotlib für die PDFs und eine interaktive SVG-Ansicht mit wenig Vanilla-JS für die Seiten. Es ersetzt
star-charter (Aufsuchkarten, Himmelsansichten bei Finsternissen, Sternliste für Bedeckungen).

*Slim replacement for star-charter: own catalogues, a coordinate core for any place and time, static matplotlib
charts (DE/EN) and an interactive SVG sky view in plain JavaScript.*

## Dateien

| Datei | Inhalt |
|---|---|
| `kataloge_bauen.py` | einmalig: CDS/IAU-Originaldateien → `$AYEAR/data/himmel/` (≈ 61 MB) |
| `kataloge.py` | Laden: Sterne (Hipparcos, Tycho-2), Namen, Sternbildlinien, -grenzen, -namen DE/EN |
| `kern.py` | Zeit (Zeitzone über `zoneinfo`), Präzession, Nutation, Sternzeit, Aberration, RA/Dec ↔ Az/Alt, Refraktion |
| `ephem.py` | SPICE/DE442 über ctypes (`cspice.dll`): Sonne, Mond, Planeten, Kleinplaneten-SPK, Kometen-Bahnelemente |
| `karten.py` | statische Karten: `aufsuchkarte`, `horizontansicht`, `ganzhimmel`, Beschriftung ohne Überlappung |
| `export.py` | JSON/JS-Datenexport für die interaktive Ansicht |
| `web/himmel.js`, `web/himmel.css` | interaktive Ansicht (SVG, keine Fremdbibliothek) mit Steuerung |
| `web/demo.html`, `web/bundeln.py` | Demo-Seite; `bundeln.py` bettet alles in eine HTML-Datei (läuft per Doppelklick) |
| `sternkatalog.py` | kompakter Sternkatalog (JSON, J2000, mit Messier) für die Seite `/himmel/` |
| `bahnen.py` | kompakte Bahntabellen eines Jahres (Sonne bis Neptun, grobes Raster) für die Seite |
| `referenz.py` | Python-Referenz `hoehe_azimut(körper, utc, ort)` und Testwerte, gegen die die JS-Rechnung geprüft wird |
| `beispiel.py` | Beispielkarten: Aufsuchkarte Ceres 2027, Horizontansicht und Ganzhimmel Kiel 16.2.2027 |
| `pruefen_horizons.py`, `test_himmel.py` | Stichprobe gegen JPL Horizons, Kurztest |
| `bau_kataloge.sh` | einmalig auf galvatron: Kataloge und `cspice.dll` bauen, Kurztest |
| `dso_bauen.py` | einmalig: OpenNGC (`data/himmel/quellen/dso/`) → `data/himmel/dso.json` (Messier, NGC/IC bis 10 mag) |

## Einrichten (einmalig, galvatron)

```bash
bash build/tools/himmel/bau_kataloge.sh     # Kataloge nach data/himmel, cspice.dll aus cspice.a
```

Die Originaldateien liegen unter `data/himmel/quellen/` (175 MB; Liste im Kopf von `kataloge_bauen.py`).
`bau_kataloge.sh` hat sie beim ersten Lauf aus `star-charter/data` dorthin kopiert; danach braucht nichts mehr
star-charter. Die d3-celestial-Dateien liegen auch im Repo unter `data/himmel/quellen/constellations/d3-celestial/`.

`data/himmel/`: `sterne_hip.npz` (117 955 Sterne, Epoche J2000), `sterne_tyc2.npz` (2,31 Mio. Tycho-2-Sterne ohne
HIP bis 12,5 mag, nach Dec sortiert), `sternnamen.json` (3647, 411 Eigennamen IAU-WGSN), `sternbilder.json`
(89 mit deutschem und lateinischem Namen, Beschriftungsorten), `linien.json`, `grenzen.json` (IAU, J2000).

Umgebung: `AYEAR` (Standard `~/rechner/ayear`), `HIMMEL_DATEN`, `CSPICE_DLL`, `MK` (Metakernel).

## API (Python)

```python
import sys; sys.path.insert(0, "build/tools")
import sprache as S
from himmel import kern, ephem, kataloge, karten

ort = kern.ORTE["Kiel"]      # aus data/orte.json; frei: kern.Ort(lat, lon, h, tz, name)
t = kern.utc("2027-02-16 21:20", ort.tz)        # lokale Wandzeit -> UTC, Sommerzeit über zoneinfo
z = kern.Zeit([t])                              # Zeitachse: jd_ut1, jd_tt, T, et

ra, dec, d = ephem.scheinbar("MARS", z, ort)    # scheinbar, topozentrisch, wahres Äquinoktium (wie Horizons Q2)
az, alt = kern.azalt(ra, dec, z, ort)           # mit Refraktion (refraktion_an=False: ohne)
ra, dec, d = ephem.astrometrisch(20000001, z)   # astrometrisch J2000 (Aufsuchkarten), nach ephem.lade(spk)
m = ephem.helligkeit("SATURN", z)
k = ephem.Bahn(q, e, i, knoten, peri, tp_jd, name="C/…", H=8, n=4)  # Komet (MPC-Elemente, Ekliptik J2000)

h = kataloge.sterne(6.5)                        # Hipparcos bis 6,5 mag
f = kataloge.sterne_feld(ra0, dec0, 5.0, 11.0)  # Hipparcos + Tycho-2 im Kreis
ra_d, dec_d = kern.sterne_datum(h["ra"], h["dec"], h["pmra"], h["pmdec"], z)   # scheinbar zum Datum
```

Karten (zeichnen in eine vorhandene Achse; Sprache über `S.setze("en")`, Dateiname über `S.endung`):

```python
fig = plt.figure(figsize=(8, 7.2)); ax = fig.add_axes([0.07, 0.08, 0.9, 0.85])
k = karten.aufsuchkarte(ax, ra, dec, zeiten, marken=[(i, "12.03. 8,3 mag"), ...], titel=..., quelle=...)
k = karten.horizontansicht(ax, t, ort, az_mitte=180, breite=110, hoehe=72, vmax=5.0)
k = karten.ganzhimmel(ax, t, ort, vmax=4.8, grenzen=False)
# weitere Einträge auf jeder Karte:
k.objekt(ra, dec, "Ceres", farbe=karten.FARBE["spur"])     # Punkt mit Beschriftung
k.spur(ra, dec, marken)                                     # Bahnspur mit Datumsmarken
k.scheibe(ra, dec, radius_grad, farbe, alpha=0.3)           # Mond, Sonne, Kern-/Halbschatten in wahrer Größe
k.beschr.setze(x, y, "Text")                                # freie Beschriftung, nur an freier Stelle
```

Beschriftung: jede Marke wird an der ersten freien von acht Stellen um ihren Punkt gesetzt, sonst weggelassen
(Objekte und Planeten erzwingen ihre Marke). Reihenfolge: Spur und Datumsmarken, Namen der hellsten Sterne,
Sternbildnamen (dürfen schwache Sterne verdecken), übrige Sternnamen.

## Deep-Sky-Ebene

```bash
python3 build/tools/himmel/dso_bauen.py        # data/himmel/quellen/dso/{NGC,addendum}.csv -> data/himmel/dso.json
```

`dso.json` (≈ 41 kB, 536 Objekte): alle 110 Messier-Objekte und 426 NGC/IC-Objekte bis 10 mag (V, ohne V die
B-Helligkeit) aus OpenNGC, ohne Dubletten, nicht existierende Objekte, Sterne und Dunkelwolken. Felder `id, typ,
art, ra, dec, v, b, maj, min, pa, m, name` (J2000 in Grad, Größe in Bogenminuten, Positionswinkel Nord über Ost,
Messier-Nummer, erster gebräuchlicher Name englisch). `typ`: G Galaxie, OC offener Haufen, GC Kugelhaufen, NB Nebel
(Emission, Reflexion, HII, Supernova-Rest), CN Haufen mit Nebel, PN planetarischer Nebel, AS Sterngruppe.

Sonderfälle der Messier-Liste (nach OpenNGC):
- M 40 (Doppelstern Winnecke 4, `**`), M 45 (Plejaden, Mel 22) und M 102 stehen in `addendum.csv`, nicht in NGC.csv.
- M 102 ist in OpenNGC eine Dublette von M 101; `dso.json` führt es mit den Daten von M 101 und `art` „Dup“,
  `kataloge.dso()` und die Karten lassen es weg (109 gezeichnete Messier-Objekte).
- M 24 ist die Kleine Sagittarius-Sternwolke (IC 4715, `*Ass`), M 73 eine Sterngruppe (NGC 6994, „Other“):
  beide als Sterngruppe (AS, punktierter Kreis).
- M 42 ist in OpenNGC Haufen mit Nebel (Cl+N); M 43 eigenes HII-Gebiet (NGC 1982). Einige Messier-Objekte haben
  keine Helligkeit in OpenNGC (z. B. M 22, M 35, M 62, M 70); sie sind trotzdem enthalten.
- Große Nebel ohne Helligkeit in OpenNGC (IC 1396, Rosettennebel NGC 2237) fallen unter die NGC/IC-Auswahl nicht.

```python
d = kataloge.dso(vmax=9.0)                 # NGC/IC bis 9 mag, Messier immer; nur_messier=True, dubletten=True
k = karten.aufsuchkarte(ax, ra, dec, zeiten, deepsky=True)     # Standard an (Kometen- und Kleinplanetenkarten)
k = karten.ganzhimmel(ax, t, ort, deepsky=True)                # nur Messier, Standard aus
k = karten.horizontansicht(ax, t, ort, deepsky=True)           # nur Messier, Standard aus
k.deepsky(vmax=10, nur_messier=False, namen=True)              # auf jeder Karte
```

Symbole wie in Sternatlanten: Galaxie Ellipse (Achsenverhältnis und Positionswinkel), offener Haufen gestrichelter
Kreis, Kugelhaufen Kreis mit Kreuz, Nebel Quadrat, Haufen mit Nebel Quadrat mit Kreis, planetarischer Nebel Kreis
mit vier Strahlen. Größe nach der Objektgröße im Kartenmaßstab, mindestens 2,4 pt Radius; Farbe `FARBE["dso"]`.
In der Aufsuchkarte gilt die Grenze NGC/IC = Sterngrenze + 0,5 mag, höchstens 10 mag; die Hinweiszeile nennt
OpenNGC. Symbole liegen unter den Sternen; die Namen („M 42“, „NGC 891“) kommen zuletzt, nach Spur, Sternnamen und
Sternbildnamen, nur an freie Stellen (Messier-Namen dürfen wie Sternbildnamen schwache Sterne verdecken).

Interaktive Ansicht: `export.py` schreibt die Messier-Objekte als `deepsky` ins Datenpaket (≈ 7 kB, Äquinoktium
des Datums); `himmel.js` zeichnet sie in allen drei Ansichten (`optionen.deepsky`, Standard an, Schalter „Messier“
in der Steuerung), Namen nach den Sternnamen, Hover mit Name, Typ, Helligkeit, Größe, Katalognummer, Az/Alt.

## Milchstraße, Meteor-Radianten, Horizontsilhouette (Dezember 2026)

- **Milchstraße**: `milchstrasse_bauen.py` (galvatron) macht aus d3-celestial `mw.json` (5 Helligkeitsstufen nach dem
  Milky Way Outline Catalog von J. R. Vieira) `data/himmel/milchstrasse.json` (Douglas-Peucker 0,15°, 51 KB);
  `sternkatalog.py` übernimmt die Stufen 1, 3, 5 als `milchstrasse` (~22 KB). Innerhalb einer Stufe gilt die
  Gerade-Ungerade-Regel (Löcher wie der Cygnus-Riss). `karten.py` zeichnet sie als weiches Rasterbild unter allem
  anderen (`Karte.milchstrasse()`, Raster in galaktischen Koordinaten, 0,1°), in `aufsuchkarte`, `horizontansicht`
  und `ganzhimmel`. `himmel.js` zeichnet Flächen (drei Stufen je 7–8 % Deckkraft); Punkte weiter als 154° von der
  Bildmitte werden auf diesen Kreis geklemmt, und liegt der Gegenpunkt der Bildmitte in einer Stufe, kehrt ein großes
  Außenrechteck die Füllung um. In der Dämmerung blendet sie aus (Sonne −6° … −14°), am Tag fehlt sie.
- **Radianten**: `kataloge.meteore(jahr)` und `kataloge.radiant(strom, datum)` aus `ereignisse/meteore_imo.csv`
  (Namen, Aktivität, ZHR) und `ereignisse/meteore_radianten.csv` (IMO-Kalender 2027, Table 6: Lage alle 5 Tage).
  Zwischen den Stellen linear, an den Enden mit der Drift fortgesetzt; nur am Datum aktive Ströme. `sternkatalog.py`
  schreibt sie als `meteore`; `himmel.js` zeigt sie in Horizont- und Ganzhimmelansicht (Stern mit 8 Strahlen, Name,
  Info mit Aktivitätszeit und ZHR), `karten.py` in `horizontansicht`/`ganzhimmel` (`radianten=True`).
- **Horizontsilhouette** (nur `himmel.js`, Horizontansicht): festes Profil je 0,1° Azimut, sanfte Hügel (≤ 1,3°),
  Baumgruppen (≤ 2°) und ein paar Häuser mit Kirchturm, nicht ortsgetreu. Eigene Ebene über den Sternen, unter Mond,
  Planeten, Radianten und Satellitenspuren. Auf schmalen Bildschirmen bis 2,2-fach überhöht.

## Interaktive Ansicht

```bash
python3 build/tools/himmel/export.py daten_2027.js --jahr 2027 \
    --kleinplanet 20000001:Ceres:a000001.bsp:3.34:0.12 --komet "Name:q:e:i:knoten:peri:tp_jd:H:n"
python3 build/tools/himmel/web/bundeln.py demo.html himmel_demo_2027.html     # optional: eine Datei
```

```html
<link rel="stylesheet" href="himmel.css">
<div id="steuerung"></div>
<div style="position:relative;height:70vh"><svg id="himmel"></svg></div>
<script src="daten_2027.js"></script><script src="himmel.js"></script>
<script>
  const h = new HimmelAnsicht(document.getElementById("himmel"), window.HIMMEL_DATEN,
      {ansicht: "ganzhimmel", sprache: "de", zeit: HimmelAnsicht.lokalNachUtc(2027, 2, 16, 21, 20, "Europe/Berlin")});
  HimmelAnsicht.steuerung(document.getElementById("steuerung"), h);   // Ort, Datum, Uhrzeit, Ansicht, Sprache
</script>
```

Methoden: `setzeOrt({name, lat, lon, h, tz})`, `setzeZeit(msUTC)`, `setzeAnsicht("ganzhimmel"|"horizont"|"karte")`,
`setzeObjekt(name)`, `setzeSprache("de"|"en")`, `optionen.{linien, grenzen, namen, raster, ekliptik, vmax, deepsky}` +
`zeichne()`, Rückruf `beiAenderung`. Helfer: `HimmelAnsicht.lokalNachUtc`, `HimmelAnsicht.wandzeit`,
`HimmelAnsicht.rechne.{gast, azalt, refraktion, stelle, topo}`.

Bedienung: ziehen verschiebt (Horizont und Aufsuchkarte: drehen), Mausrad zoomt (mehr Sterne beim Hineinzoomen,
in der Aufsuchkarte bis 11 mag aus Tycho-2), Doppelklick setzt zurück, Hover zeigt Name, Helligkeit, RA/Dec,
Az/Alt, Abstand. Mond mit Lichtgestalt, Himmelsfarbe nach Sonnenhöhe, Ort per Liste oder Eingabe (Breite, Länge,
Höhe, IANA-Zeitzone), Datum und Uhrzeit in Ortszeit mit Sommerzeit.

Daten: alle Orte im Äquinoktium des Datums zur Jahresmitte; Sonne, Planeten täglich, Mond stündlich, geozentrisch
scheinbar; himmel.js rechnet topozentrisch. Größe 2,3 MB mit zwei Kleinplaneten samt Feldsternen bis 10,5 mag
(davon 1,4 MB Feldsterne; `--feld 0` lässt sie weg, `--ohne-grenzen` spart 0,2 MB).

Die Seiten `/himmel/` und `/<J>/interaktiv/` nutzen `web/himmel.js` (auf der Seite `himmel/himmelansicht.js`).

### Kompaktdaten für die öffentliche Seite (~170 KB je Jahr statt 2,3 MB)

```bash
python3 build/tools/himmel/sternkatalog.py data/himmel/sternkatalog.json          # einmal, ~114 KB mit Messier
python3 build/tools/himmel/bahnen.py bahnen_2027.json --jahr 2027                  # je Jahr, ~52 KB
```

```js
const orte = await (await fetch("/himmel/orte.json")).json();        // Inhalt von data/orte.json
const opt = HimmelAnsicht.ausAdresse(location.search, orte);         // t, ort | lat/lon/tz/h/name, az/alt, ansicht
const daten = await HimmelAnsicht.laden({katalog: "/sternkatalog.json", bahnen: "/himmel/bahnen_2027.json"});
opt.beiAenderung = h => history.replaceState(null, "", "?" + h.adresse());
const h = new HimmelAnsicht(svg, Object.assign(daten, {orte}), opt);  // oder new HimmelAnsicht(svg, {katalog, bahnen, orte}, opt)
```

`bahnen_<J>.json`: Sonne bis Neptun scheinbar geozentrisch (Äquinoktium des Datums) im groben Raster, himmel.js
interpoliert kubisch: Mond 12 h, Merkur 1 d, Sonne/Venus/Mars 4 d, Jupiter/Saturn/Uranus 5 d, Neptun 10 d,
Helligkeit alle 2 d. Rastertest 2027 (größter Fehler gegen 30-min-Werte) ≤ 2,2″, Node-Test gegen
`referenz_2027.json` (11 Fälle, topozentrisch) ≤ 1,2″; Sterne J2000 → Datum (Präzession IAU 1976, Nutation
Hauptterme) ≤ 21″ (fehlende Aberration). Die Tabellen reichen vom 29.12. des Vorjahres bis 4.1. des Folgejahres.
Kometen und Kleinplaneten mit Feldsternen gibt es nur in der großen Form aus `export.py`; beide Formen gehen.

Orte: `opt.orte` bzw. `daten.orte` ist der Inhalt von `data/orte.json` (Format der Diagramm-Session: `id`, `kuerzel`,
`name_de/_en`, `lat`, `lon`, `hoehe`, `tz`, `standard`); Auswahl in der Steuerung, Standard ist `standard`,
freie Koordinaten bleiben möglich. Ohne Liste gilt Kiel/KIELSTW (54,3333 N, 10,1803 O, 20 m).
Weitere Methoden: `waehleOrt(id|kuerzel)`, `setzeBlick(az, alt)`, `blick()`, `adresse()`, `tippe(x, y)`.

## Sternkatalog für die Seite und Referenzwerte

```bash
python3 build/tools/himmel/sternkatalog.py data/himmel/sternkatalog.json [--vmax 5.0] [--epoche 2034.0] [--grenzen]
python3 build/tools/himmel/referenz.py data/himmel/referenz_2027.json --katalog data/himmel/sternkatalog.json
```

`sternkatalog.json`: `sterne {felder:[ra,dec,v,bv,hip], d:[…flach…]}` (J2000/ICRS, Eigenbewegung bis zur Epoche,
nach Helligkeit sortiert; alle Sterne bis vmax und jeder Stern einer Sternbildfigur), `namen {hip:[de,en,bayer]}`
(deutsche Schreibweise: Wega, Beteigeuze, Arktur, …), `linien [[hip,hip]]`, `bilder [[abk,de,en,[[ra,dec]…]]]`,
`deepsky` (Messier, J2000), mit `--grenzen` auch die IAU-Grenzen. Im Browser: Präzession J2000 → Datum (himmel.js einmal zur Jahresmitte),
Sternzeit, Az/Alt; die jährliche Aberration (bis 20″) darf für die Anzeige fehlen.

`referenz.py` schreibt Testfälle (Kiel = KIELSTW aus data/orte.json um beide Sommerzeitwechsel, Wien, London, New York, Sydney, Reykjavík)
mit Ortszeit, Zone, UTC, ms, JD(UT), GAST, Sonne…Neptun und acht hellen Sternen: RA/Dec scheinbar topozentrisch,
Az/Alt ohne und mit Refraktion; dazu `t_min`, `theta` und `ra_web` in der Zeitbasis der WEB_*.json
(Minuten seit Jahresbeginn UTC, θ = 360,9856235°/Tag · t, H = θ + Länge − ra_web).

```python
from himmel import referenz, kern
referenz.hoehe_azimut("MOND", kern.utc("2027-02-16 21:20", "Europe/Berlin"), kern.ORTE["Kiel"])
referenz.stern_hoehe_azimut(ra2000, dec2000, utc, ort, pmra=0, pmdec=0, epoche=2000.0)
```

## Genauigkeit (Stichprobe gegen JPL Horizons, Kiel, vier Zeitpunkte 2027)

| | RA/Dec scheinbar topozentr. | Az/Alt (ohne Refraktion) |
|---|---|---|
| Sonne, Mond, Mars, Jupiter, Ceres (Python) | ≤ 0,35″ | ≤ 2″ |
| dieselben in himmel.js (aus den Exportdaten) | ≤ 1,2″ | ≤ 3,4″ |
| Ceres astrometrisch J2000 (Aufsuchkarte) | 0,00″ | – |
| `ephem.Bahn` mit JPL-Elementen zur Epoche, +30 d | 0,00″ / ≤ 0,6″ | – |

Az-Rest ≈ 1,7″ kommt von UT1 = UTC und fehlender Polbewegung. Kometen über MPC-Elemente weichen dagegen von
Horizons um die Differenz der Bahnlösungen ab (P/2007 K2: 3–10′), das betrifft die bestehende Kometenrechnung
genauso. Lauf: `python3 pruefen_horizons.py --komet "DES=P/2007 K2;CAP;NOFRAG|2.319433 0.686938 7.5895 188.1803 347.0295 2461431.3107"`.

## Grenzen und offene Punkte

- Deep-Sky nur Messier und NGC/IC bis 10 mag (siehe Deep-Sky-Ebene); keine Objekte aus anderen Katalogen
  (Hyaden, Collinder, Melotte außer M 45), keine Dunkelwolken.
- Lichtablenkung an der Sonne fehlt; Nutation nur mit den vier größten Termen (< 0,5″).
- Zeitzonenwechsel: bei der übersprungenen Stunde im Frühjahr gilt die alte Zone, bei der doppelten Stunde im
  Herbst die erste (Sommerzeit).

## Datenquellen und Lizenzen

| Daten | Quelle | Bedingungen |
|---|---|---|
| Sterne | Hipparcos (ESA 1997, CDS I/239), Tycho-2 (Høg et al. 2000, CDS I/259) | frei mit Quellenangabe (CDS) |
| Bayer/Flamsteed | Kostjuk 2002, CDS IV/27A | frei mit Quellenangabe (CDS) |
| Eigennamen | IAU Working Group on Star Names (WGSN), `starNames_iau.txt` | frei mit Quellenangabe (IAU) |
| Sternbildgrenzen | Davenhall & Leggett 1989, CDS VI/49 (J2000) | frei mit Quellenangabe (CDS) |
| Sternbildfiguren, Beschriftungsorte | d3-celestial `constellations.lines.json`, `constellations.json` (Olaf Frohn; Figuren nach der IAU-Sternbildseite) | BSD-3-Clause, © 2015 Olaf Frohn; Lizenztext in `data/himmel/quellen/constellations/d3-celestial/LICENSE`, bei Weitergabe der Daten mitgeben |
| deutsche Sternbild- und Sternnamen | eigene Liste (`DEUTSCH` in `kataloge_bauen.py`, `EIGEN_DE` in `kataloge.py`) | eigenes Werk |
| Ephemeriden | NAIF SPICE, JPL DE442 | gemeinfrei (NASA) |
| Landflächen, Küsten, Grenzen (Finsternis-, Bedeckungs-, Kleinplanetenkarten) | Natural Earth, https://www.naturalearthdata.com, GeoJSON aus https://github.com/nvkelso/natural-earth-vector (`ne_110m_land`, `ne_50m_land`, `ne_50m_coastline`, `ne_50m_admin_0_boundary_lines_land`), geholt mit `eclipse/fetch_naturalearth.sh` nach `data/naturalearth/` | gemeinfrei (public domain); `ne_50m_land` (seit 6.12.2026) für die Landflächen um Orte außerhalb Europas, sonst `ne_110m_land` |
| Milchstraße | d3-celestial `mw.json` (Olaf Frohn) nach dem Milky Way Outline Catalog von José R. Vieira | BSD-3-Clause, © 2015 Olaf Frohn (wie die Figuren) |
| Meteorströme, Radiantendrift | IMO Meteor Shower Calendar 2027 (Table 5 und 6), https://www.imo.net/ | Werte mit Quellenangabe |
| Deep-Sky-Objekte | OpenNGC (Mattia Verga), https://github.com/mattiaverga/OpenNGC, `NGC.csv`, `addendum.csv` (Stand Commit be3cd6c, 18.10.2026) | CC BY-SA 4.0; Originale, README und Herkunft in `data/himmel/quellen/dso/`; `dso.json` als Auszug ebenfalls CC BY-SA 4.0, Namensnennung „OpenNGC (CC BY-SA 4.0)“ auf Karten und Seite |

Die Figuren aus d3-celestial sind Koordinatenzüge; `kataloge_bauen.py` ordnet jeden Punkt dem nächsten
Hipparcos-Stern zu (Abstand < 0,1°, alle 893 Punkte). Bis Dezember 2026 kamen Figuren und Beschriftungsorte aus dem
star-charter-Datenordner (Lizenz unklar); die alten Dateien liegen auf galvatron unter `data/himmel/alt_starcharter/`.
Quellenzeile auf Karten und Seite: „Hipparcos, Tycho-2, IAU · Sternbildfiguren d3-celestial (BSD) · himmel“.
