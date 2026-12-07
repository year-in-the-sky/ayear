# Satelliten über Kiel und weiteren Orten (Stufe 1)

Der Wyse (octobot) rechnet jeden Morgen um 04:15 Uhr die Überflüge heller Satelliten für zehn Tage, und zwar für
jeden Ort aus `data/orte.json`. Das Ergebnis kommt als statische Seite in das Repo `year-in-the-sky/sat` und ist dann
unter `https://year-in-the-sky.github.io/sat/` zu sehen. Der Standardort (Kiel) liegt in der Wurzel, weitere Orte
unter `/sat/<ort>/`. Entscheidungen und Begründung stehen in
`build/site/WYSE_FUNKTION.md`.

## Dateien

| Datei | Zweck |
|---|---|
| `sat.py` | Rechnung. Bahndaten von CelesTrak, SGP4 als SPK Typ 10 mit NASA/NAIF SPICE (spiceypy), Erdorientierung ITRF93, JPL DE440s. Schreibt `bahnen.json` und `orte.json` sowie je Ort `<ort>/satelliten.json`, `<ort>/ueberfluege.json` und `<ort>/transits.geojson` |
| `tests/` | `python3 -m unittest discover -s tests` (braucht spiceypy und `SAT_EPH` mit den SPICE-Kernels). Feste Bahndaten vom 6.12.2026 |
| `konfig.json` | Ersatzort, URL der Ortsliste (`orte_url`), Schwellen, Satellitenliste mit Standardhelligkeiten, helle Sterne, Planeten |
| `wetter.py` | Beobachtungsnächte: holt DWD ICON (Wolken in drei Schichten, Wind und Temperatur auf 850–200 hPa), Sichtweite (Open-Meteo-Modellmix) und CAMS-Aerosol über Open-Meteo, schätzt Seeing 1–5 (Jetstream, Richardson-Zahl zwischen den Druckflächen, Bodenwind) und Transparenz 1–5 (AOD, Feuchte, Sicht), rechnet Dunkelheit und Mond mit SPICE und je Nacht (16–8 Uhr) eine Ampel mit Satz. Schreibt `<ort>/wetter.json`. `--roh-speichern`/`--roh` legen die Antworten ab bzw. lesen sie wieder (Tests ohne Netz) |
| `laufen.py` | Taktgeber im Container: täglich 04:15 Europe/Berlin, Wetter alle 3 h um hh:40 UTC (1, 4, …, 22 Uhr UTC), Nachholen nach Neustart, Veröffentlichen per Force-Push. `--wetter` rechnet und veröffentlicht nur das Wetter |
| `web/` | Die Seite `/sat/` (DE und `en/`), `sat.js`, `wetter.js` (Block „Beobachtungsnächte“), `sat.css` |
| `Dockerfile`, `compose.yaml` | Container `sat` (Projekt `sat`, keine Ports, 1 GB, 2 CPUs) |
| `known_hosts` | GitHub-Hostschlüssel (ed25519, SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU) |

## Was gerechnet wird

- **Überflüge**:
  - Der Satellit steht in der Sonne, die Sonne in Kiel unter −6°, der Satellit über 10° Höhe.
  - In die Liste kommen Überflüge bis 3,5 mag, in die Box „Heute Nacht“ bis 1,5 mag. Die Box zeigt höchstens 8
    Einträge: alle besonderen Ereignisse und dazu die hellsten Überflüge.
- **Begegnungen**: Mond, Merkur bis Saturn und 16 Sterne bis 1,6 mag, mit Abstand unter 1° während eines
  sichtbaren Überflugs.
- **Transits** vor Sonne und Mond:
  - Der Strahl vom Körper durch den Satelliten wird bis zum Ellipsoid verfolgt. Aufgeführt wird ein Transit, wenn
    die Mittellinie höchstens 100 km von Kiel entfernt liegt und der Körper dort höher als 10° steht.
  - Die Streifenbreite wird numerisch bestimmt, als Querabstand, bei dem der Satellit den Rand gerade noch
    streift.
  - Gerechnet wird bis 5 Tage voraus; ab Tag 2 sind Transits als „vorläufig“ markiert.
- **Ketten**:
  - Starlink-Starts aus der CelesTrak-Gruppe `last-30-days` mit mindestens 10 Objekten.
  - Als Kette gilt es, wenn mindestens 5 Objekte innerhalb von 10 Minuten sichtbar überziehen.
  - Weitere Präfixe, etwa `KUIPER`, lassen sich in `konfig.json` unter `ketten.name_beginnt` ergänzen.

**Helligkeit** wird aus der Standardhelligkeit (1000 km, halb beleuchtet), der Entfernung und dem Phasenwinkel einer
diffus streuenden Kugel gerechnet. Die Standardhelligkeiten sind Schätzwerte:

| Satellit | Standardhelligkeit |
|---|---|
| ISS | −1,8 |
| Tiangong | −0,9 |
| Hubble | 2,2 (von Kiel aus nie sichtbar) |
| BlueWalker 3 | 2,0 |
| BlueBird 1–5 | 2,0 |
| BlueBird ab 6 (Block 2) | 1,0 |

Die BlueBirds heißen bei CelesTrak `SPACEMOBILE-0nn`.

## Prüfung (6.12.2026)

- **ISS gegen Heavens-Above** (Kiel, 11.–15.12.2026, 5 Überflüge): Beginn, höchster Punkt und Ende stimmen auf
  1–2 s, die Höhen auf 1°. Die Helligkeit weicht um 0,0–0,7 mag ab.
- **SPICE statt Skyfield (7.12.2026)**: Seit der Umstellung rechnet `sat.py` mit SPICE. Mit den festen Bahndaten der
  Tests liefern alte und neue Fassung dieselben Ereignisse (Zeiten auf 0–2 s, Höhen und Azimute auf 0,1–0,3° am Rand
  eines Gitterschritts, Transitstreifen auf 0,002°). Vergleich der Bahnrechnung: `tests/SPICE_VERGLEICH.md`.
- **Transits**: Drei Fälle wurden unabhängig mit Skyfield nachgerechnet (topozentrischer Abstand
  Satellit–Körper am angegebenen Ort). Das Ergebnis lag bei 0,001–0,019°, der Sonnenradius beträgt 0,27°.

## Dateien der Seite

| Datei | Inhalt |
|---|---|
| `ueberfluege.json` | Kurzform für die Startseite, im Format der Konzept-Session: `erzeugt`, `gueltig_bis` (erzeugt + 3 Tage) und `ueberfluege[]` mit `name`, `max`, `mag`, `hoehe_max`, `von`, `bis`, außerdem `art`, `norad`, `beginn`, `ende`, `von_az`, `bis_az`, `schatten`, `sicherheit` |
| `satelliten.json` | Alle Ereignisse eines Ortes (`art`: `ueberflug`, `begegnung`, `transit_sonne`, `transit_mond`, `kette`) |
| `transits.geojson` | Streifen und Mittellinien der Transits eines Ortes |
| `bahnen.json` | Ortsunabhängig: OMM-Datensätze der Kernsatelliten mit Standardhelligkeit, dazu die Kettengruppen (für Stufe 2) |
| `orte.json` | Index der gerechneten Orte |

## Orte

Die Ortsliste hat das Format von `data/orte.json` (KONZEPT_SEITE §12). Sie wird bei jedem Lauf von `orte_url`
(`https://year-in-the-sky.github.io/himmel/orte.json`)
geholt; geht das nicht, gilt der letzte Stand in `daten/orte.json`, sonst Kiel. Ein neuer Ort wird damit beim
nächsten Tageslauf mitgerechnet. Je Ort dauert ein Lauf etwa 3–4 min bei höchstens etwa 220 MB Speicher.

## Betrieb auf dem Wyse

```bash
cd ~/sat
docker compose -p sat up -d --build             # Dauerbetrieb
docker logs sat                                 # Protokoll
docker exec sat python3 /app/laufen.py --einmal # sofort rechnen und veröffentlichen
```

Ergebnisse liegen in `~/sat/daten/aus/` (je Ort ein Unterordner), die OMM-Zwischenspeicher in `~/sat/daten/omm/`. CelesTrak wird höchstens
alle 2 h abgefragt. Die SPICE-Kernels liegen in `~/sat/daten/eph/`. Fehlende holt `sat.py` bei NAIF, die Erdorientierung
(`earth_latest_high_prec.bpc`) wöchentlich neu.

Veröffentlicht wird, sobald `SAT_REPO` gesetzt ist (in `~/sat/.env`, z. B.
`SAT_REPO=git@github.com:year-in-the-sky/sat.git`) und der Deploy-Key unter `~/sat/schluessel/id_ed25519` liegt.
Der Key braucht Schreibrecht nur auf dieses Repo. Jeder Lauf ersetzt die Historie durch einen einzigen Commit.

## Einbindung in die Hauptseite

```html
<div id="sat-heute" data-quelle="/sat/satelliten.json"></div>
<script src="/sat/sat.js" defer></script>
```

Das zeigt die Box „Heute Nacht über Kiel“. `sat.js` lädt Leaflet erst auf Klick aus `/leaflet/` (lokal im
Seiten-Repo, KONZEPT_SEITE §11.7). Fehlt es dort, erscheint stattdessen ein Link zu OpenStreetMap.
