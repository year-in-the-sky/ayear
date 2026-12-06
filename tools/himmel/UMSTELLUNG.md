# Umstellung von star-charter auf himmel

Stand 6.12.2026: Schritte 0–7 umgesetzt (Neubau Phase 0.2), Schritt 8 (`run_year.sh`) an die Diagramm-Session
übergeben, die die Datei schreibt. Schritte 9–11 folgen im Neubau (Phase 2 und 4).

| # | Aufrufer | vorher (star-charter) | jetzt (himmel) | Stand |
|---|---|---|---|---|
| 0 | einmalig, galvatron | Kataloge in `star-charter/data/` | `bau_kataloge.sh` kopiert die Originaldateien nach `data/himmel/quellen/` (175 MB) und baut daraus `data/himmel/`; Sternbildfiguren aus d3-celestial (BSD) statt star-charter | erledigt |
| 1 | `tools/comets/plot_comets.py` `bahnkarte()` | .sch schreiben, `starchart.bin`, PNG einbinden | `bahnkarte(name, z, quelle)` gibt eine Zeichenfunktion zurück, `karte_zeichnen` setzt `karten.aufsuchkarte` als Vektorgrafik in die PDF-Seite; `--starcharter` wird ignoriert | erledigt |
| 2 | `tools/asteroids/plot_asteroids.py` | importiert `bahnkarte`, `--starcharter`, `dso=0` | folgt Schritt 1; Karte immer für das längste Sichtbarkeitsfenster | erledigt |
| 3 | `run_comets.sh`, `run_asteroids.sh` | `STARCHARTER` → `--starcharter` | Zeilen gestrichen | erledigt |
| 4 | `tools/asteroids/tycho_select.py` | `$STARCHARTER/data/stars/tycho2` | unverändert, liest jetzt `$HIMMEL_DATEN/quellen/stars/tycho2` (dieselben Dateien) | erledigt (Aufruf in run_year.sh) |
| 5 | `tools/occult/stars_prepare.py`, `run_occult.sh` | Argument star-charter-Ordner | Argument Sternordner `$HIMMEL_DATEN/quellen/stars`; dieselben Originaldateien, Sternliste bitgleich | erledigt |
| 6 | `tools/eclipse/sky_eclipse.py`, `run_eclipse.sh` | .sch für star-charter, ΔT-Umweg | `sky_eclipse.py <CSV> <ORDNER>` mit `karten.Karte`/`k.scheibe` (MOFI) und Horizontansichten (SOFI, `--sofi`); läuft immer, gleiche PNG-Namen; Sonne/Mond bei SOFI 4–5× vergrößert (Angabe in der Quellenzeile), heller Hintergrund | erledigt |
| 7 | `tools/eclipse/plot_eclipse.py` | Kommentare | Kommentare angepasst | erledigt |
| 8 | `run_year.sh` | `export STARCHARTER` | `export HIMMEL_DATEN`, Aufrufe für Kleinplaneten und Bedeckungen (an Diagramm-Session) | übergeben |
| 9 | `site/make_site.py` Z. 59, 70, 101 | Impressum „star-charter (Dominic Ford)“ | Quellen laut README „Datenquellen und Lizenzen“ | Phase 2 (Seitenkonzept-Session) |
| 10 | `README.md` (Hauptordner) | star-charter-Build, Patches, CDS-Spiegel | auf himmel umschreiben | offen |
| 11 | `star-charter/` | Fork, 2,8 GB auf galvatron | nach einem vollen Gesamtlauf löschen | Phase 4, nach Thomas' OK |

Prüfung (Lauf 2027, galvatron, `charts/2027_vorher`, `2027_vorher2`, `2027_nachher`):
- Bedeckungen: Sternliste `stars_occult.csv` bitgleich; `OCCULT_KIELSTW_2027.csv` bitgleich, wenn beide Läufe
  dieselben Kerne nutzen (`2027_vorher2` mit den Sterndateien aus star-charter, `2027_nachher` aus `quellen/`).
  Der erste Vergleichslauf `2027_vorher` fiel in die ITRF93-Umstellung der Diagramm-Session (ayear.tm 12:09:38) und
  weicht deshalb um einige Sekunden ab.
- Kometen: gleich (2027 nur 45P bis 10 mag, Bahn zu lang für eine Karte, wie vorher).
- Kleinplaneten: gleiche Liste (19 bis 10 mag, 3 Bedeckungskandidaten), Karten jetzt als Vektorgrafik.
- Finsternis: 3 MOFI-Bilder je Sprache, PDFs vollständig.
- Sternbildfiguren d3-celestial gegen star-charter: 573 von 743 Strecken gleich, Rest Varianten der Figuren
  (z. B. Schütze als „Teekanne“). Serpens Kopf/Schwanz waren in den alten Daten vertauscht, jetzt richtig.

Deep-Sky-Objekte (früher star-charter `plot_dso=1`): wieder da, aus OpenNGC (CC BY-SA 4.0), `data/himmel/dso.json`
(110 Messier + 426 NGC/IC bis ~10 mag), eigene Ebene `aufsuchkarte(deepsky=True)` (Standard an); HimmelAnsicht hat
den Schalter „Messier“. Einzelheiten in README.md, Abschnitt Deep-Sky-Ebene.

## Orte (nachträglich ergänzbar, Stand 6.12.2026)

Ortsliste `data/orte.json` (Format der Diagramm-Session), gelesen über `tools/orte.py`
(`orte.ort("kiel"|"KIELSTW")`, `python3 orte.py <ort> --sh` → `AYEAR_TZ`, `AYEAR_ORT_NAME[_EN]`, `AYEAR_ORT_KURZ[_EN]`,
`AYEAR_ORT_LAT/LON/H`, `AYEAR_ORT_ID`, `AYEAR_ORT_SLUG`; dieselben Variablen setzt `build/run_ort.sh`).
Zeiten über `sprache.ortszeit(t, tz)`: EU-Zonen MEZ/MESZ bzw. CET/CEST wie bisher, sonst zoneinfo (EST/EDT, AEST …).

| Teil | ortsabhängig | Umsetzung |
|---|---|---|
| `eclipse/sky_eclipse.py` Horizontansichten | ja | `--site` aus der Liste, Zeitzone daraus (`--tz` überschreibt), Name `--name` |
| Mondbahn durch den Kernschatten (MOFI) | nur Zeitzone der Beschriftung | einmal je Zone: `HIMMEL_ORDNER` teilen, vorhandene Bilder bleiben (`--mofi fehlend`, Standard; `neu`, `nein`) |
| Aufsuchkarten in Kometen-/Kleinplaneten-PDF | Sichtbarkeitsfenster des Orts | je Ort (billig); `plot_comets/plot_asteroids/ast_kml --ort`, Umgebung `AYEAR_ORT_*` hat Vorrang |
| Pfadkarte Kleinplaneten-Bedeckungen | Ausschnitt um den Ort | ±9° Länge, ±4,75° Breite; für Kiel unverändert 2–20° O, 49,5–59° N |
| `himmel/kern.ORTE`, `referenz_2027.json` | Kiel | aus orte.json (Kiel = KIELSTW 54,3333/10,1803/20 m), Referenz neu |
| HimmelAnsicht | Auswahl | `orte` = orte.json, Standard dessen `standard`, freie Koordinaten bleiben |

Offen (nicht in diesen Dateien): `eclipse/plot_eclipse.py` hat noch eine eigene MEZ-`ortszeit`;
`occult/occult_karten.py` „von Kiel“-Texte (Diagramm-Session stellt auf `AYEAR_ORT_*` um); die C-Programme
(comets.c, asteroids.c) nehmen die Koordinaten aus dem SPICE-Ort `SITE` (orte.tf/orte.bsp aus orte.json, Diagramm-Session);
Texte „nicht über Europa“ und der Kartenhintergrund (Natural Earth, Städteliste) passen nur für Europa.

Nachtrag 6.12.2026: erledigt. plot_eclipse rechnet in Ortszeit, occult_karten/plot_occult je Ort. „über <Region>“
kommt aus `ueber_de`/`ueber_en` in orte.json (ganze Wendung, z. B. „über dem Nordosten der USA“), sonst „über <region_*>“;
für Kiel bleibt „über Europa“. Landflächen außerhalb Europas aus `ne_50m_land` (Natural Earth, gemeinfrei). Der Titel von
`ast_kml.py` nimmt das Jahr aus dem Aufruf (`--jahr`, run_asteroids.sh gibt `$YEAR` weiter). `orte.py --sh` schreibt UTF-8,
damit Umlaute in region_*/ueber_* unter Windows-Python ankommen.
