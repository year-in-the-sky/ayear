# Year in the Sky weltweit – Konzept (31.12.2026, mit Codex erarbeitet)

Ziel: Die Seite soll für Menschen überall etwas taugen, ohne dass Kiel in der Suche verliert.
Kern ist eine neue Seite mit drehbarem Globus. Ein Tipp auf einen Punkt oder eine Stadt, und darunter stehen
Nacht, Planeten, Satelliten, Beobachtungswetter und Himmelskarte für genau diesen Ort in dessen Ortszeit.

## Entscheidungen

| Frage | Entscheidung | Grund |
|---|---|---|
| Wo | eigene Seite im Haupt-Repo: `/welt/`, `/en/world/`, `/es/mundo/`, `/fr/monde-entier/`, `/pt/mundo/`, `/ru/mir/`, `/zh/shijie/`, `/ja/sekai/`, `/hi/duniya/`, `/ar/alam/` | `/sat/` gehört dem Container-Repo, Jahresseiten sind je Ort vorgerechnet |
| Kiel | bleibt fester Standard aller bestehenden Seiten; Adressen, Canonicals und Texte unverändert | Auffindbarkeit |
| Rechnen | alles im Browser: Bahnen aus `/himmel/bahnen_<J>.json` (SPICE), Satelliten per SGP4 (satellite.js, MIT) aus `/sat/bahnen.json` | keine Last auf dem Wyse, jeder Ort möglich |
| Globus | Satellitenbild als WebGL-Kugel (`src/bild.js`), darüber Canvas mit d3-geo für Gradnetz, Grenzen, Orte und Ebenen; ohne WebGL bleibt die einfache Karte | Berge und Küsten erkennbar, Zoom bis zu einzelnen Inseln |
| Startort | Adresse, sonst gemerkter Ort, sonst Stadt aus der Zeitzone des Browsers (Europe/Berlin: Kiel) | kein Netzabruf, keine Freigabe nötig; steht als Vermutung dabei |
| Ein Ort für alles | `ort.js` (an `seite.js` angehängt, einzeln für `/sat/`): gewählter Ort und Sprache in sessionStorage, Ortszeile mit Ortszeit und Versatz auf allen DE/EN-Seiten, Links nehmen den Ort mit; Seiten mit festem Ort sagen das ausdrücklich | ohne Ortswahl bleiben die Kiel-Seiten unverändert |
| Zeitzone | Stadt: hinterlegt; freier Punkt: nächste Stadt bis 600 km, sonst nautische Zone nach Länge; sichtbar und änderbar | an Grenzen ist die nächste Stadt nur ein Vorschlag |
| Nacht | Ortsmittag bis Ortsmittag, Intervalle unter −6°, −12°, −18°; Polartag und Polarnacht werden benannt | ein festes Fenster 16–8 Uhr passt nicht überall |
| Wetter | Open-Meteo direkt aus dem Browser, **erst nach Knopfdruck**, dann für alle Orte dieses Besuchs; Koordinaten auf 0,1° gerundet, 1 h im Speicher | IP und Koordinaten gehen an Dritte, Logs dort 90 Tage |
| Ortssuche | erst die eigene Ortsliste (Orte ab 5000 Einwohnern), kleinere Orte über die Open-Meteo-Ortssuche nur auf Knopfdruck | Dörfer finden, ohne beim Tippen etwas zu senden |
| Himmelsjahr | `jahr.js` (astronomy-engine) rechnet Finsternisse, Mondphasen, Meteorströme, Planeten und Begegnungen für jeden Ort im Browser; `ort.js` stellt Start- und Jahresseiten damit auf den gewählten Ort um, der Kieler Inhalt bleibt aufklappbar darunter | ein Ort gilt überall; das ausgelieferte HTML bleibt Kiel |
| Wetterrechnung | dieselben Formeln wie `tools/sat/wetter.py` (Wolken, Transparenz, Seeing) | gleiche Aussage wie auf `/sat/`, gegeneinander prüfbar |
| Sprachen | DE, EN, ES, FR, PT, RU, ZH, JA, HI, AR für die Weltseite; Stadtseiten in EN, ES, FR; Jahresseiten DE/EN | großer Nutzerkreis bei tragbarer Pflege |
| Sprache folgt dem Ort | bei Ortswahl von Hand Wechsel in die Landessprache (`src/sprachzonen.json`), Knopf zurück in die bisherige Sprache; Sprachwahl von Hand gilt dann fest; „Mein Standort“, Meer und Pole wechseln nichts | Wunsch des Betreibers, nie ohne Rückweg |
| Himmelskarte | außer Deutsch mit englischer Beschriftung und Hinweis; Satellitenbahn wird eingezeichnet | `himmel.js` ist fest zweisprachig, Umbau lohnt noch nicht |
| hreflang | nur zwischen vorhandenen Fassungen; `x-default` der neuen Seiten ist Englisch | bestehende Seiten behalten ihre Zuordnung |

Open-Meteo: ohne Schlüssel, nichtkommerziell, 10 000 Abrufe je Tag und IP, CC BY 4.0 mit Link neben den Daten.
Ein Ort kostet gut fünf Abrufe. Am 31.12.2026 geprüft: Wolkenschichten, Druckflächen, Sicht und Aerosol gibt es auch für
Sydney, Quito, Tokio, den Südpol und den offenen Pazifik.

## Städte

Auf dem Globus und in der Suche: rund 320 Orte aus `weltorte.json`, dazu 64 822 Orte ab 5000 Einwohnern (GeoNames, 1 MB, erst bei Suche oder Zoom geladen) und jeder freie Punkt.

Eigene Seiten nur für zwölf Städte, 18 Sprachfassungen: New York, London, Tokio, Sydney, Kapstadt, Reykjavík (EN);
Madrid, Mexiko-Stadt, Santiago de Chile, Buenos Aires (ES, EN); Paris, Montréal (FR, EN).

Viele dünne Seiten mit ausgetauschtem Ortsnamen würden der ganzen Domain schaden. Jede Stadtseite trägt deshalb
gerechnete Angaben, die nur dort gelten und ohne JavaScript im HTML stehen: dunkle Stunden je Monat, örtlich
sichtbare Finsternisse mit Kontaktzeiten und Höhe, Planeten je Monat, Meteorströme mit Radiantenhöhe und Mond,
Sonnenhöchststand, Sterne, die nie auf- oder untergehen. Weitere Städte erst, wenn diese Seiten in der Search Console Zugriffe zeigen.

## Ladezeit

Bedienbarer Globus unter 250 KB komprimiert. Himmelskarte mit Sternkatalog erst, wenn der Abschnitt in Sicht kommt,
Zeitzonenpunkte nur bei freien Punkten, Wetter nur nach Knopfdruck. Keine fremden Skripte oder Schriften.

## Ebenen und Datenquellen des Globus

| Ebene | Quelle | Abruf |
|---|---|---|
| Satellitenbild, Nachtlichter | NASA GIBS, Blue Marble mit Relief und Black Marble; Kacheln in `/welt/karte/` (`karte_bauen.py`, nur im Pages-Repo, Tag 38 MB, Lichter 7 MB) | eigene Seite |
| Grenzen, Ländernamen | Natural Earth, `daten/grenzen.json`, `laender_<l>.json` | eigene Seite |
| Zeitzonen | timezone-boundary-builder aus OpenStreetMap (ODbL), vereinfacht; Versatz rechnet der Browser für jetzt | eigene Seite |
| Sonnenwind, Kp | `/sat/weltraum.json` | eigene Seite |
| Polarlichtoval | NOAA SWPC, OVATION | direkt bei NOAA, erst nach dem Einschalten |

## Grenzen

- Satelliten hängen am Wyse. Bahndaten älter als 3 Tage werden gekennzeichnet, ab 10 Tagen nicht mehr gezeigt.
- Starlink-Ketten, Vorübergänge vor Sonne und Mond und Polarlicht gibt es weiter nur auf `/sat/` für die dortigen Orte.
- Seeing ist eine grobe Schätzung.
- Himmelsjahr ohne Sternbedeckungen und Kometen; diese gibt es nur in den Kieler Jahresseiten.

## Etappen

1. **Globus mit freiem Standort** (DE/EN): Nacht, Planeten, Satelliten, Wetter, Himmelskarte.
   Abnahme: Kiel, Tokio, Sydney, Reykjavík, Quito, Pol und Datumsgrenze gegen unabhängige Quellen; Wetter gegen `wetter.py`;
   vor dem Knopfdruck kein Abruf bei Open-Meteo; Handy und Desktop ohne Konsolenfehler.
2. **Spanisch und Französisch** für die Weltseite. Abnahme: Texte von Codex gegengelesen, hreflang vollständig.
3. **Stadtseiten**. Abnahme: Finsternisse gegen veröffentlichte Werte, Inhalt ohne JavaScript vollständig.
4. **Navigation und Sitemap**: Punkt „Weltweit“ auf allen DE/EN-Seiten. Abnahme: alte Adressen unverändert erreichbar.

## Pflege

- `site/welt/`: Quelltext in `src/`, Bündel mit `npm run bau`. Seiten baut `site/make_welt.py` (auch über `teilbau_gemeinsam.py`).
- Einmal im Jahr: `node staedte.mjs <Jahr>` in `site/welt/`, danach Teilbau.
- Vorschaubild: `og_bild.py <kacheln>`; Lichterkacheln neu: `karte_bauen.py <zw> <ziel> nur-lichter`.
