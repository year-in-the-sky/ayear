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
| `polarlicht.py` | Polarlicht-Schätzung: Kp-Vorhersage (NOAA SWPC), Ovalmodell je Kp mit Dipolpol aus IGRF-14, OVATION-Raster bei erhöhtem Kp, Umrechnung in Richtung und Höhe über dem Horizont (Abschnitt „Polarlicht“). Wird von `wetter.py` genutzt; allein aufgerufen schreibt es `weltraum.json` (Kp, Hp30/Hp60, Sonnenwind-Stand) und erneuert den Kurzfristteil der `polarlicht.json` |
| `pruefung/polarlicht_testfall.py` | Künstlicher Testfall: hebt Kp in gespeicherten Rohdaten an, nimmt in den ersten beiden Nächten die Wolken weg und legt ein OVATION-Ersatzraster dazu |
| `laufen.py` | Taktgeber im Container: täglich 04:15 Europe/Berlin, Wetter alle 3 h um hh:40 UTC (1, 4, …, 22 Uhr UTC), Nachholen nach Neustart, Veröffentlichen per Force-Push. `--wetter` rechnet und veröffentlicht nur das Wetter |
| `web/` | Die Seite `/sat/` (DE und `en/`), `sat.js`, `wetter.js` (Block „Beobachtungsnächte“), `sat.css` |
| `Dockerfile`, `compose.yaml` | Container `sat` (Projekt `sat`, keine Ports, 1 GB, 2 CPUs) |
| `known_hosts` | GitHub-Hostschlüssel (ed25519, SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU) |

## Was gerechnet wird

- **Überflüge**:
  - Der Satellit steht in der Sonne, die Sonne in Kiel unter −6°, der Satellit über 10° Höhe.
  - In die Liste kommen Überflüge bis 3,5 mag, in die Box „Heute Nacht“ bis 1,5 mag. Die Box zeigt höchstens 8
    Einträge: alle besonderen Ereignisse und dazu die hellsten Überflüge.
- **Begegnungen**: Mond, Merkur bis Saturn und 16 Sterne bis 1,6 mag, mit Abstand unter 1° (Mond, Venus, Jupiter: unter 3°, `begegnung_grad_hell`) während eines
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

## Polarlicht (seit 7.12.2026)

Orte: die Ortsliste der Seite (`orte_url`) und dazu `orte_zusatz` aus `konfig.json` (seit 7.12.2026 Reykjavík und
Calgary, um das Polarlicht in anderen Längen zu zeigen; sie bekommen /sat/<id>/ wie jeder Ort).

Je Nacht gibt es in `wetter.json` eine Zeile `polarlicht` (Ampel, Satz DE/EN), je Ort zusätzlich `polarlicht.json` mit
der Kp-Reihe, dem Leuchtband jeder Nacht (`naechte[].geometrie.band`, für die Himmelsansicht) und dem Kurzfristteil
`jetzt` (nur bei erhöhtem Kp). Alles ist eine Schätzung; auf der Seite steht deshalb immer „etwa“ bzw. „Schätzung“.

**Daten** (alle frei):

| Quelle | Adresse | Lizenz |
|---|---|---|
| Kp-Vorhersage, 3-h-Werte, gemessen/geschätzt/vorhergesagt für 3 Tage | `services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json` | NOAA, gemeinfrei |
| OVATION (Wahrscheinlichkeit je 1 × 1°, für die nächste halbe bis ganze Stunde) | `services.swpc.noaa.gov/json/ovation_aurora_latest.json` (0,9 MB) | NOAA, gemeinfrei |
| Sonnenwind Bz und Geschwindigkeit (Kurzfassung, je 60 Byte) | `services.swpc.noaa.gov/products/summary/solar-wind-mag-field.json`, `…/solar-wind-speed.json` | NOAA, gemeinfrei |
| Kp gemessen (nur für die Eichung) | `kp.gfz.de/app/json/?start=…&end=…&index=Kp` (früher kp.gfz-potsdam.de, leitet um) | GFZ, CC BY 4.0 (steht im JSON unter `meta.license`) |
| Hp30/Hp60 (vorläufig, wenige Minuten nach jeder halben Stunde), letzte 24 h | `kp.gfz.de/app/json/?start=…Z&end=…Z&index=Hp30` bzw. `Hp60` | GFZ, CC BY 4.0, Yamazaki et al. 2022 |
| Sonnenwind zur Erde propagiert, letzte Stunde je Minute, mit Ankunftszeit (`propagated_time_tag`) | `services.swpc.noaa.gov/products/geospace/propagated-solar-wind-1-hour.json` (7 KB, CORS `*`, max-age 60) | NOAA, gemeinfrei |

`products/solar-wind/mag-2-hour.json` gibt es nicht mehr (404). Die vollen Reihen liegen unter `json/rtsw/rtsw_mag_1m.json`
und `rtsw_wind_1m.json` (neueste zuerst, Zeiten ohne `Z` in UTC, mehrere Sonden: nur `active: true` nehmen), sind aber je
1,5–2 MB groß; sie dienen nur als Ausweichquelle im Browser. GFZ sendet keinen CORS-Kopf, deshalb holt der Wyse Hp30/Hp60. Der 3-Tage-Text
(`text/3-day-forecast.txt`) enthält dieselben Kp-Werte wie die JSON-Vorhersage und wird nicht gebraucht.

**Geometrie.** Leuchthöhe: Unterkante 110 km (grün, 557,7 nm), Oberkante 250 km (rot, 630 nm). Jeder Fußpunkt
(Breite, Länge) wird für beide Höhen vom Ort aus in Azimut und Höhe über dem Horizont umgerechnet (Erde als Kugel, ohne
Refraktion). Ergebnis: Richtung von–bis und Mitte (Azimut des höchsten Punkts), größte Höhe der Unter- und der
Oberkante, Breite am Horizont und das Band je 5° Azimut (`[az, unten, oben]`). Ein Punkt 110 km hoch steht am
Horizont, wenn sein Fußpunkt 1175 km (10,6°) entfernt ist, 250 km hoch bei 1757 km (15,8°).

**Kurzfristig (OVATION).** Alle Felder ab 10 % (etwa NOAAs „view line“) gehen in die Geometrie. Geholt wird das Raster
nur, wenn Kp von 3 h vor bis 6 h nach jetzt mindestens 5 erreicht und es an einem Ort dunkel ist (Sonne unter −6°).
Gültig bis Vorhersagezeit + 75 min.

**Weltraumwetter-Lauf (seit 7.12.2026).** `laufen.py` ruft alle 30 min (hh:25, hh:55 UTC) `polarlicht.py` auf. Das holt
Kp-Vorhersage, Hp30/Hp60 und einen Sonnenwind-Stand (propagiert, sonst die Kurzfassungen) nach `aus/weltraum.json`
und erneuert den Kurzfristteil der `polarlicht.json`. Keine Satelliten, kein Wetter. Veröffentlicht wird nur, wenn sich
ein Fingerabdruck aus Kp, Hp30/Hp60 und `jetzt` je Ort (ohne Zeitstempel und ohne Sonnenwind) geändert hat und der
letzte Push (auch der des Wetter- oder Tageslaufs) mindestens `POLAR_ABSTAND` = 25 min her ist. Weil Hp30 jede halbe
Stunde einen neuen Wert bekommt, sind das höchstens zwei Pages-Builds pro Stunde.

**Sonnenwind live (Browser).** `wetter.js` holt beim Öffnen von /sat/ und danach alle 60 s (nicht bei verborgenem Tab;
beim Zurückkehren sofort) den propagierten Sonnenwind direkt bei NOAA. Ist er älter als 15 min oder fehlt, kommen die
RTSW-Minutenwerte der aktiven Sonde (Ankunft grob 1,5 Mio. km / v), zuletzt der Stand aus `weltraum.json`. Angezeigt:
Mess- und Ankunftszeit, Bz (GSM), Bt, v, Dichte, Bz-Kurve der letzten Stunde, Hp30 mit Stand. „Günstig für
Polarlicht“, wenn in den letzten 20 min mindestens 10 Bz-Werte vorliegen, 80 % davon und ihr Mittel unter −5 nT liegen
und die mittlere Geschwindigkeit über 500 km/s; sonst „ruhig“. Ist die letzte Messung älter als 15 min, steht ein roter
Hinweis da, die Werte werden blass und es gibt keine Einstufung. Prüfen: `pruefung/sonnenwind_aufnahme.mjs <ordner> [url]`
(Fälle live, günstig, alt, fehler mit ersetztem `fetch`).

**3 Tage (Ovalmodell).** Die äquatorseitige Grenze des sichtbaren Polarlichts liegt um magnetische Mitternacht bei
der korrigierten geomagnetischen Breite (CGM, AACGM-v2) `KP_TABELLE` (Kp dazwischen linear) und rückt zu anderen
magnetischen Ortszeiten polwärts: +5° · (1 − cos(2π · MLT/24)), also 5° um 6 und 18 Uhr MLT, 10° mittags. Das Band
reicht mindestens 6° weiter polwärts, bei starken Stürmen bis 70° CGM (um Mitternacht), damit Orte im hohen Norden
nicht „südlich“ des Ovals landen. Betrag der CGM-Breite, also auch Südlicht. Gerechnet wird auf Fußpunkten im Umkreis
von 17° um den Ort (Raster 0,5°). CGM-Breite aus `cgm_110km_2027.npz` (AACGM-v2 2.7.1, IGRF-14, 110 km Höhe, Epoche
2027-01-01, 1°-Raster, 94 KB; neu rechnen mit `pruefung/cgm_raster.py` in einem Linux-Python mit `pip install aacgmv2`,
dort gibt es Wheels bzw. gcc). MLT aus der Länge im Dipol aus IGRF-14 (2025.0 plus säkulare Änderung; Ende 2026 Pol
80,87° N, 72,84° W) und der des Sonnenunterpunkts; der Unterschied zur AACGM-MLT ändert die Grenze um weniger als
0,1°. Je dunkle Stunde (Sonne unter −12°) gilt der Kp des 3-h-Stücks; die Nacht bekommt die beste Stunde.

**Ampel je Nacht.** Gelb „möglich“, wenn die Oberkante mindestens 5° hoch steht (meist nur auf Fotos); grün „lohnt
sich“, wenn auch die Unterkante mindestens 5° erreicht. Erst ab Kp 2 (darunter ist das Oval zu schwach; das Modell
kennt nur die Lage, nicht die Helligkeit). OVATION holt der Lauf für einen dunklen Ort, wenn Kp ≥ 5 ist oder das
Ovalmodell dort bei Kp + 1 etwas zeigt (Reykjavík also schon bei ruhigem Feld). Nur in Stunden mit freiem Himmel: tiefe und mittlere Wolken
zusammen (1 − (1 − tief)(1 − mittel)) höchstens 50 %. Sonst rot „möglich, aber Nordhimmel bewölkt“; ohne sichtbares
Band „nicht zu erwarten (Kp bis n)“ (grau, auf der Startseite nicht gezeigt). Für Kiel heißt das: gelb ab Kp 6− (5,67,
bei NOAA schon G2), grün ab Kp 7. Hohe Wolken zählen nicht, weil Polarlicht durch dünne Schleier meist durchscheint.

### Eichung

Die Tabelle ist so gewählt, dass für Kiel (Dipol-Breite 54,4°, CGM 50,9°) die Faustwerte für 54° N herauskommen: Kp 6 knapp über
dem Nordhorizont, meist nur auf Fotos; Kp 7 etwa 10–20°; Kp 8 hoch im Norden; Kp 9 bis über den Zenit. Unter Kp 5 ist
sie grob nach Feldstein/Starkov fortgesetzt und für Norddeutschland ohne Belang. Geeicht wurde bis 7.12.2026 in
Dipol-Breite (`KP_TABELLE_DIPOL`); `python3 polarlicht.py --umrechnen` setzt jeden Grenzpunkt auf Kiels magnetischem
Mitternachtsmeridian in CGM um (−2,4° bei Kp 0 bis −3,8° bei Kp 9). So bleibt Kiel gleich, und andere Längen
bekommen das Oval dort, wo es nach dem wirklichen Feld liegt. Kiel um magnetische Mitternacht
(`python3 polarlicht.py --eichung`):

| Kp | Grenze (CGM-Breite) | Richtung | Unterkante max | Oberkante max | Breite am Horizont | Stufe |
|---|---|---|---|---|---|---|
| 4 | 65,5° | N (NNW–NNO) | −2° | 3° | 50° | 0 |
| 5 | 64,7° | N (NW–NNO) | −2° | 4° | 60° | 0 |
| 6 | 62,1° | N (NW–NO) | 0° | 7° | 85° | 1 |
| 6,67 | 58,3° | N (NW–NO) | 4° | 14° | 110° | 1 |
| 7 | 56,5° | N (WNW–NO) | 9° | 21° | 120° | 2 |
| 7,67 | 53,8° | NNW (WNW–ONO) | 20° | 39° | 145° | 2 |
| 8 | 52,4° | N (WNW–ONO) | 32° | 55° | 155° | 2 |
| 8,67 | 49,5° | ringsum | 86° | 88° | 345° | 2 |
| 9 | 48,0° | ringsum | 86° | 88° | 360° | 2 |

Gegenprobe mit gemessenen Kp (GFZ, endgültig) in den beiden großen Sturmnächten, Kiel, dunkle Stunden (Ortszeit):

| Nacht | Ortszeit | Kp (GFZ) | Modell | Beobachtet in Norddeutschland |
|---|---|---|---|---|
| 10./11.5.2024 | 00:00 | 8,67 | ringsum, Unterkante 77°, Oberkante 84° | Polarlicht über den ganzen Himmel, Korona im Zenit |
| | 01:30 | 8,67 | durch den Zenit | |
| | 03:00 | 9,00 | durch den Zenit | |
| 10./11.10.2024 | 21:00 | 8,33 | NNW (W–ONO), Unterkante 28°, Oberkante 51° | hoch im Norden, rote Bögen bis weit hinauf |
| | 22:30 | 8,33 | N (W–ONO), 60° / 75° | |
| | 00:00 | 8,67 | ringsum, 77° / 84° | stellenweise Korona im Zenit |
| | 03:00 | 8,33 | NNW (W–NO), 38° / 60° | |
| | 06:00 | 7,67 | NNW (WNW–NNO), 4° / 13° (gelb) | Morgendämmerung |

Das Modell trifft beide Nächte in der Größenordnung. Es kennt aber keine Sturmstärke über Kp 9 hinaus. Im Mai 2024 lag
Dst bei −412 nT, im Oktober bei etwa −335 nT, Kp war fast gleich. Jeder Kp-9-Sturm erscheint deshalb gleich stark.

**Unsicherheit**, wie auf der Seite angegeben: Richtung etwa ±10°, Höhe ±5–10°. Größere Fehler kommen aus der
Kp-Vorhersage selbst (mehr als einen Tag voraus oft um 1–2 Stufen daneben) und aus der Zeit: Substürme dauern
15–60 min, das Modell rechnet mit 3-h-Mitteln. Bis 7.12.2026 rechnete das Modell im Dipol; der weicht je nach Länge
um 1–5° verschieden von CGM ab (Kiel −3,5°, Reykjavík −5°, Calgary −1°). Seitdem CGM, siehe oben.

**Ferne Orte** (Modell, je Ort um magnetische Mitternacht; Faustwerte in Klammern):

| Ort | CGM-Breite | Kp 4 | Kp 5 | Kp 6 | Kp 7 |
|---|---|---|---|---|---|
| Kiel | 50,9° | – | – | Oberkante 7° | 9° / 21° |
| Calgary | 57,7° | gelb, 3° / 12° | gelb, 4° / 14° | 10° / 24° | Zenit (Kp 5–6 im Norden, ab 7 oben) |
| Toronto | 52,4° | – | – | gelb, 1° / 7° | 10° / 24° |
| Reykjavík | 64,2° | 34° / 57° | 62° / 77° | Zenit | Zenit (oft schon bei Kp 2–3) |
| Madrid | 33,3° | – | – | – | – (Kp 9: gelb, Oberkante 5°) |

Gegenprobe Stürme 2024 an acht Orten: `python3 pruefung/polarlicht_stuerme.py` (ohne Netz, Kp vom GFZ eingetragen).
Kiel, München, Calgary, Toronto, Hobart grün; Madrid und Rom gelb (Mai), Madrid im Oktober Grenzfall (Oberkante knapp
unter 5°); Reykjavík im Mai ohne astronomische Nacht. Nach dem ersten echten Sturm (Kp ≥ 6) gegen Meldungen prüfen.

**Prüfen:** `python3 -m unittest discover -s tests -p "test_polarlicht.py"` (ohne Netz und SPICE). Testfall auf der
Seite: `wetter.py --roh-speichern R`, dann `pruefung/polarlicht_testfall.py R` und `wetter.py --roh R --jetzt <Abend>`.

## Dateien der Seite

| Datei | Inhalt |
|---|---|
| `ueberfluege.json` | Kurzform für die Startseite, im Format der Konzept-Session: `erzeugt`, `gueltig_bis` (erzeugt + 3 Tage) und `ueberfluege[]` mit `name`, `max`, `mag`, `hoehe_max`, `von`, `bis`, außerdem `art`, `norad`, `beginn`, `ende`, `von_az`, `bis_az`, `schatten`, `sicherheit` |
| `satelliten.json` | Alle Ereignisse eines Ortes (`art`: `ueberflug`, `begegnung`, `transit_sonne`, `transit_mond`, `kette`) |
| `transits.geojson` | Streifen und Mittellinien der Transits eines Ortes |
| `bahnen.json` | Ortsunabhängig: OMM-Datensätze der Kernsatelliten mit Standardhelligkeit, dazu die Kettengruppen (für Stufe 2) |
| `orte.json` | Index der gerechneten Orte |
| `wetter.json` | Beobachtungsnächte je Ort, je Nacht auch `polarlicht` (ohne Band) |
| `polarlicht.json` | Polarlicht je Ort: `kp` ([t, kp, art]), `naechte[]` mit `geometrie.band`, `jetzt` (OVATION oder null) |
| `weltraum.json` | Ortsunabhängig, alle 30 min: `kp`, `hp30`/`hp60` ([beginn, wert]), `sonnenwind` (`quelle`, `reihe` [t, ankunft, bz, bt, v, n]), je mit `…_geholt` |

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
