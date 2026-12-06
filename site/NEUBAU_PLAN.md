# Neubau Year in the Sky – zusammengeführter Plan (Stand 6.12.2026)

Quellen:
- `build/site/KONZEPT_SEITE.md` (Seitenkonzept, Abschnitt 11 = Thomas' Entscheidungen);
- `build/tools/himmel/README.md` und `UMSTELLUNG.md` (star-charter-Ersatz);
- Notiz `interaktiv-prototyp-2027.md` der Diagramm-Session;
- `build/site/WYSE_FUNKTION.md`, sobald die Wyse-Session ein Ergebnis hat.

## Was fertig vorliegt

| Baustein | Stand | Ort |
|---|---|---|
| Seitenkonzept + Mock | fertig, Entscheidungen eingetragen | `build/site/KONZEPT_SEITE.md`, `build/site/mock/` |
| Interaktive Diagramme 2027 (Sichtbarkeit, Mondkalender, Himmelsansicht) | Prototyp, lokal ansehbar, nicht gepusht | `test-interaktiv/2027/…/index.html`; Code `build/tools/web/` (sky.c, export_web.py, run_web.sh), `build/site/make_interaktiv.py`, `build/site/himmel.js` |
| himmel-Modul (star-charter-Ersatz) | fertig: Kataloge (Hipparcos 118 k, Tycho-2 2,3 Mio.), Rechenkern, matplotlib-Karten, Web-Komponente `HimmelAnsicht`, Tests | `build/tools/himmel/`, Daten `data/himmel/` auf galvatron |
| Genauigkeit himmel gegen JPL Horizons | Python ≤ 0,35″, JS ≤ 1,2″ (RA/Dec) | README himmel |
| Sternkatalog für die Seite | eine Epoche (2034), gültig 2026–2042, Median 0,4′ | himmel-Session |
| CSV-Rohdaten 2027–2040 | vollständig auf galvatron | `rechner\ayear\charts\<J>\` |

## Befund, der alle Jahrgänge betrifft

`kiel.tf` setzt `EARTH_FIXED = IAU_EARTH`. Das sind etwa 0,087° Fehler in der Erdorientierung. Daraus folgen
etwa +5′ in RA im Rahmen `KIELSTW_TOPO` und etwa 21 s bei Auf- und Untergängen, in **allen PDFs und Diagrammen**.

Behebung: `ITRF93` mit NAIF-Erd-BPC (Langzeitvorhersage bis 2040). Weil der Neubau ohnehin alles neu rechnet,
gehört das in Phase 0.

## Phasen

### Phase 0 – Fundament (galvatron, einmal)
1. `kiel.tf`/Metakernel auf ITRF93 + `earth_*_predict.bpc` umstellen; gegen `himmel/referenz_2027.json` prüfen (Ziel < 2″).
2. star-charter-Umstellung nach `UMSTELLUNG.md` Schritte 0–8:
   - Kometen- und Kleinplaneten-Karten mit `karten.aufsuchkarte`;
   - `tycho_select.py` und `stars_prepare.py` aus `data/himmel/`;
   - `sky_eclipse.py` mit `karten.horizontansicht`;
   - `STARCHARTER` aus den run-Skripten entfernen.
3. Lizenz der Sternbildlinien und Beschriftungsorte klären. Sie stammen aus dem star-charter-Datenordner, oder man nimmt eine freie Quelle (z. B. Stellarium, GPL/CC).
4. Meteorstrom-Tabelle (IMO, 8–10 Ströme) in `data/` mit Rechnung von Mondphase und Radiantenhöhe für Kiel.

### Phase 1 – Daten (ein voller Lauf, alle 14 Jahre)
1. `run_year.sh` bekommt den Teil `web`. Er erzeugt `WEB_KIELSTW_<J>.json`.
2. Neues Skript `ereignisse.py` macht aus den CSVs `ereignisse_<J>.json` mit allen Ereignissen und Filterattributen
   (Helligkeit, Ausrüstung).
3. Daraus entstehen auch die Höhepunkte nach Regeln, übersteuerbar mit `auswahl_<J>.json`, die ICS-Datei je
   Sprache und `naechte.json`.
4. Ein Gesamtlauf 2027–2040: alle PDFs, KMLs, Web-JSONs und Ereignisse neu, mit ITRF93 und ohne star-charter.

### Phase 2 – Seite (`make_site.py`)
1. Titel „Himmel über Norddeutschland und Regionen der Erde“ / „Sky over Northern Germany and regions of the
   Earth“, Unterzeile „Year in the Sky <J> · Zeiten MEZ/MESZ für Kiel“.
2. Kopfnavigation: Start · Jahre · Himmel · Sprache.
3. Startseite:
   - „Als Nächstes über Kiel“;
   - „Heute Nacht“;
   - Jahreskacheln mit Stichworten;
   - Zitat und Hintergrund wie bisher.
4. Jahresseite:
   - Höhepunkte;
   - Jahresband;
   - Ereignisliste mit Filtern (bloßes Auge / Fernglas / Teleskop, Helligkeit);
   - Karten eingeklappt, Laden auf Klick, Leaflet lokal;
   - PDFs nach Themen;
   - „Stand der Rechnung“ je Teil.
5. `/<J>/interaktiv/`: Diagramme aus dem Prototyp. Dazu kommen:
   - `?t=`;
   - Tippen statt Hover;
   - CSS-Variablen.
6. `/himmel/`: freier Standort und lokale Zeit, Sternkatalog aus himmel. Dazu `?t=&lat=&lon=`.
7. Dunkelmodus automatisch; das Hintergrund-SVG wird invertiert und gedimmt.
8. Impressum und Quellen: star-charter raus; neu Hipparcos, Tycho-2, IAU und himmel.

### Phase 2b – Satelliten-Überflüge (Wyse, `build/site/WYSE_FUNKTION.md` §6)
Gewählt ist Variante B in zwei Stufen.

**Stufe 1:** Ein Container auf dem Wyse holt täglich OMM-Daten von CelesTrak.
- Satelliten: ISS, Tiangong, Hubble, BlueWalker 3, BlueBirds sowie frisch gestartete Starlink-Ketten (jünger als 3 Wochen, je Kette ein Ereignis).
- Er rechnet die Überflüge über Kiel für 10 Tage, Transits ab Tag 3 vorläufig.
- Schwellen: Höhe ab 10°, Liste bis 3,5 mag, Box „Heute Nacht“ bis 1,5 mag, Begegnungen unter 1°.
- Transits für Kiel plus 100 km, mit Streifen auf der Leaflet-Karte.
- Ergebnis sind `ueberfluege.json` und `bahnen.json` im eigenen Repo `year-in-the-sky/sat` (Project Page `/sat/`). Ein Commit wird täglich überschrieben, gepusht wird mit einem Deploy-Key nur für dieses Repo.

**Stufe 2:** SGP4 im Browser (satellite.js lokal oder eigene Portierung) auf `/himmel/` und `/satelliten/` für jeden Standort.
- Geprüft wird JS gegen Python mit festen Referenzfällen.

**Anbindung an die Hauptseite:**
- Die Box „Heute Nacht“ auf der Startseite liest `/sat/ueberfluege.json`. Ist die Datei veraltet oder fehlt sie, entfällt die Box.
- Die Kopfnavigation bekommt keinen fünften Eintrag; `/satelliten/` wird von „Heute Nacht“ und von `/himmel/` verlinkt.
- Kein Eintrag in den Jahreskatalog.
- Ins Impressum kommen CelesTrak und satellite.js.

**Voraussetzungen von Thomas:** sein OK zum Bau, das Repo `sat` und den Deploy-Key; beides richtet er selbst ein oder gibt es frei.

### Phase 3 – Prüfen und veröffentlichen (einmal)
1. Prüf-Agenten parallel:
   - PDFs je Jahr;
   - Ereignislisten gegen PDFs/CSVs;
   - Diagramme gegen Horizons;
   - Seite am Handy und mit Screenreader;
   - Links.
2. Befunde hoch/mittel beheben. Kosmetisches kommt auf die Später-Liste.
3. Einmal veröffentlichen.

### Phase 4 – Aufräumen
- `star-charter/` aus dem Repo nehmen; 2,8 GB auf galvatron löschen (Daten bleiben unter `data/himmel/quellen/`).
- Git-Größe des Pages-Repos: 479 MB `.git`, mit dem Neubau kommen bis zu 460 MB hinzu. Optionen sind ein
  neuer Verlauf (orphan branch) oder es so zu lassen. Das entscheidet Thomas.

## Parallelisierung
- Phase 0.1 (ITRF93) und 0.2 (Umstellung) berühren verschiedene Dateien und können parallel laufen. Phase 0.3
  und 0.4 sind klein.
- Phase 2 kann am Prototyp-Jahr 2027 schon parallel zu Phase 1 beginnen.
- `make_site.py` schreibt nur eine Session, damit sich nichts überschneidet.

## Entschieden (Thomas, 6.12.2026)
1. Himmelsansicht: `HimmelAnsicht` aus dem himmel-Modul, für `/<J>/interaktiv/` und `/himmel/`. Sichtbarkeit und
   Mondkalender bleiben aus dem Prototyp.
2. ITRF93 jetzt im Neubau (Phase 0.1).
3. Sternbildlinien und Beschriftungen aus einer freien Quelle mit klarer Lizenz.
4. Pages-Repo: neuer Verlauf beim Neubau. Orphan-Branch, alter Verlauf als Tag/Archiv; Force-Push erst im
   Moment des Veröffentlichens, nach Thomas' OK.
5. Satelliten (Phase 2b) gehören in den Neubau. Repo `sat` und Deploy-Key richtet Thomas ein.

6. **Orte nachträglich ergänzbar**, ohne Gesamtneuberechnung:
   - Eine Ortsliste `data/orte.json` (Kennung, Name DE/EN, Koordinaten, Höhe, Zeitzone, Region) steuert Rechnung, Seiten und Satelliten.
   - Ortsabhängige Teile rechnen je Ort (`run_ort.sh <ort>`); Ortsunabhängiges (Finsternis-Pfade, Bahnen, Kataloge) nur einmal.
   - Kiel bleibt unter `/<J>/`, weitere Orte kommen unter `/<ort>/<J>/`.
   - Das Format legt die Diagramm-Session fest, abgestimmt mit der Konzept-Session.
7. Mockup als Vorlage für die Seite: `build/site/mock/neubau_mockup.html`.

## Arbeitsteilung (parallel)
| Session | Aufgabe | schreibt |
|---|---|---|
| himmelskarten | Phase 0.2 Umstellung star-charter, 0.3 freie Sternbildquelle | `tools/himmel/`, `tools/comets/`, `tools/asteroids/`, `tools/occult/stars_prepare.py`, `tools/eclipse/sky_eclipse.py`, run-Skripte außer `run_year.sh` |
| Diagramme | Phase 0.1 ITRF93; Prototyp mit `HimmelAnsicht`, `?t=`, Tippen, CSS-Variablen; Teil `web` in `run_year.sh` | `kiel.tf`/Metakernel, `tools/web/`, `site/make_interaktiv.py`, `run_year.sh` |
| seitenkonzept | Phase 0.4 Meteorströme, Phase 1 `ereignisse.py`, danach Phase 2 `make_site.py` | `tools/ereignisse/`, `data/meteore`, `site/make_site.py` |
| wyse-funktion | Phase 2b Stufe 1 (Container, Rechnung, Tests), ohne Veröffentlichung, bis Repo und Key da sind | eigener Ordner `sat/` |
| hier | Abstimmung, Phase 1 Gesamtlauf, Phase 3 Prüfung, Veröffentlichung | – |

## Offene Entscheidungen für Thomas (erledigt, siehe oben)
1. Himmelsansicht: `HimmelAnsicht` (himmel-Modul) oder die eigene im Prototyp.
2. ITRF93-Korrektur jetzt im Neubau oder später.
3. Sternbildlinien: Lizenz prüfen oder freie Quelle nehmen.
4. Git-Verlauf des Pages-Repos neu anlegen oder behalten.
5. Wyse-Satelliten (Phase 2b): OK zum Bau; Repo `year-in-the-sky/sat` + Deploy-Key.
