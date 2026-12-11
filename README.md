# ayear – Year in the Sky

Rechnung und Auswertung für das **Himmelsjahr**: jedes Jahr die interessanten Himmelsereignisse für Hobby-Astronomen
in Norddeutschland (Finsternisse, Bedeckungen durch Mond, Planeten und Kleinplaneten, Planeten, Kometen, Mond, dunkle Nächte),
als PDF und KML, deutsch und englisch. Ergebnisse und Karten: <https://year-in-the-sky.github.io>.

*Computation and analysis for **Year in the Sky**, the yearly sky events for amateur astronomers in Northern Germany.
Results and maps: <https://year-in-the-sky.github.io>. Documentation below is in German.*

Auf der Seite / On the site:
[Heute Nacht am Himmel](https://year-in-the-sky.github.io/heute/) ·
[Himmelsjahr 2026](https://year-in-the-sky.github.io/2026/) ·
[Himmelsjahr 2027](https://year-in-the-sky.github.io/2027/) ·
[Geminiden 2026](https://year-in-the-sky.github.io/2026/geminiden/) ·
[Satelliten, ISS und Polarlicht](https://year-in-the-sky.github.io/sat/) ·
[Himmelsansicht](https://year-in-the-sky.github.io/himmel/) ·
[English: tonight's sky](https://year-in-the-sky.github.io/en/heute/) ·
[Sky year 2026](https://year-in-the-sky.github.io/2026/en/)

Lizenz: Code MIT (`LICENSE`), Ergebnisse (PDF, KML, Karten) CC BY 4.0. Verwendete Werkzeuge und Daten mit ihren
Lizenzen: <https://year-in-the-sky.github.io/impressum/>.

> **Geplant: star-charter fliegt raus.** Die Aufsuchkarten (Kometen, Kleinplaneten), die Himmelsansichten bei
> Finsternissen und die Sternliste für Bedeckungen werden künftig ohne star-charter erzeugt: eigene, schlichte Karten
> mit matplotlib aus Hipparcos und Tycho-2. Grund: großer Build- und Datenaufwand (Windows-Patches, rund 2,8 GB
> Kataloge) bei wenig Kontrolle über Beschriftung und Sprache. Bis dahin bleibt der Ordner `star-charter/` in Gebrauch.
>
> *Planned: star-charter will be removed. Finder charts, eclipse sky views and the occultation star list will be
> produced without it (simple matplotlib charts from Hipparcos and Tycho-2).*

SPICE (NAIF CSPICE N0067) und star-charter (Fork mit SPICE-Ephemeriden) bauen.
Dieser Ordner enthält nur Skripte und kleine Konfiguration.
Die Daten (Toolkit, Kernels, Kataloge) liegen nicht im Repo, sondern auf dem Rechenrechner unter `%USERPROFILE%\rechner\ayear\` (anpassbar per `AYEAR`).

## Inhalt

| Datei                                | Zweck                                                                                    |
|--------------------------------------|------------------------------------------------------------------------------------------|
| `setup/install_vs_buildtools.ps1`    | VS 2022 Build Tools (MSVC) still installieren                                            |
| `setup/install_msys2.ps1`            | MSYS2 UCRT64 + gcc, cairo, gsl, libpng, python/numpy                                     |
| `spice/fetch_spice.sh`               | CSPICE-Paket und Basis-Kernels von NAIF holen, MD5 von DE442 prüfen (Linux und MSYS2)    |
| `spice/build_cspice_msvc.bat`        | CSPICE mit MSVC (`makeall.bat`) → `cspice.lib`, Hilfsprogramme                           |
| `spice/build_cspice_mingw.sh`        | CSPICE mit MinGW-gcc → `toolkit-mingw/cspice/lib/cspice.a`, `csupport.a`                 |
| `spice/ayear.tm`                     | Metakernel (Vorlage, `PATH_VALUES` anpassen)                                                         |
| `spice/test/test_de442.c`            | Rauchtest: Abstände Erde–Sonne/Mond/Mars/Jupiter                                         |
| `spice/test/test_sites.c`            | Standort-Kernels prüfen (Segment-Rahmen, Lage, Sonnenstand Kiel)                         |
| `star-charter/spiceEphem.[ch]`       | SPICE-Backend hinter `jpl_computeXYZ()`                                                  |
| `star-charter/patch_*.py`            | Einbau in `jpl.c` und `Makefile` (für einen Upstream-Klon)                               |
| `star-charter/patch_apply.sh`        | alle Patches auf einen frischen Klon anwenden                                            |
| `star-charter/build_starcharter.sh`  | `setup.sh --ephemeris 0` (Kataloge, ohne JPL-ASCII-Ephemeriden) bzw. nur `make`          |
| `star-charter/msys_shim/`            | `sitecustomize.py`: `os.system()` der Python-Skripte unter MSYS2 über bash statt cmd.exe |
| `tools/visibility/visibility.c`      | Auf-/Untergänge von Objekt und Sonne für ein Jahr (CSPICE `gfposc_c`, Topo-Rahmen) → CSV |
| `tools/visibility/plot_visibility.py`| Chart nach Vorlage MERCURY.pdf, Ortszeit MEZ/MESZ oder fester Offset, Achse wählbar      |
| `tools/visibility/run_visibility.sh` | kompiliert bei Bedarf, rechnet und zeichnet: `<OBJEKT>_<JAHR>.csv/.pdf`                  |
| `tools/darkness/darkness.c`          | Astrofoto-Dunkelheit: Sonne < −18°, Mond < −5°, Dämmerung −12°, Mondphasen → CSV          |
| `tools/darkness/plot_darkness.py`    | 3-Felder-Chart: Mondbeleuchtung, Nachtachse MEZ/MESZ, dunkle Stunden pro Nacht            |
| `tools/darkness/run_darkness.sh`     | kompiliert bei Bedarf, rechnet und zeichnet: `DARK_<STANDORT>_<JAHR>.csv/.pdf`            |
| `tools/moon/moon.c`                  | Mondphasen, Viertel, Perigäum/Apogäum, Winkeldurchmesser (geozentrisch und Standort) → CSV |
| `tools/moon/plot_moon.py`            | Mondkalender 12×31 (Phase, Größe ∝ Durchmesser) und Durchmesserkurve                      |
| `tools/moon/run_moon.sh`             | kompiliert bei Bedarf, rechnet und zeichnet: `MOON_<STANDORT>_<JAHR>.csv/.pdf`            |
| `tools/eclipse/eclipse.c`            | Sonnen- und Mondfinsternisse: Kegelmodell, Kontakte, Zentrallinie, Ablauf am Standort → CSV |
| `tools/eclipse/plot_eclipse.py`      | Entwurf: Übersicht + eine Seite je Finsternis (Karte/Standortansicht bzw. Schattendiagramm) |
| `tools/eclipse/sky_eclipse.py`       | Himmelsansichten zu jeder Finsternis mit star-charter (.sch erzeugen, rendern)              |
| `tools/eclipse/run_eclipse.sh`       | kompiliert bei Bedarf, rechnet und zeichnet: `ECLIPSE_<STANDORT>_<JAHR>.csv/.pdf`         |
| `tools/occult/stars_prepare.py`      | Sternliste für Bedeckungen aus den star-charter-Katalogen (Hipparcos, Tycho-2, Namen)     |
| `tools/occult/occult.c`              | Bedeckungen und enge Begegnungen von Mond und Planeten, topozentrisch → CSV               |
| `tools/occult/plot_occult.py`        | Listen der beobachtbaren Ereignisse als PDF                                               |
| `tools/occult/run_occult.sh`         | alles zusammen: `OCCULT_<STANDORT>_<JAHR>.csv/.pdf`                                       |
| `tools/comets/run_comets.sh`         | Kometen aus MPC-Elementen: `COMETS_<STANDORT>_<JAHR>.csv/.pdf`                            |
| `tools/asteroids/fetch_asteroids.py` | SPK der großen Kleinplaneten von JPL Horizons holen                                       |
| `tools/asteroids/run_asteroids.sh`   | Sichtbarkeit und Sternbedeckungen: `ASTEROIDS_<STANDORT>_<JAHR>.csv/.pdf`                 |
| `tools/asteroids/ast_kml.py`         | Schattenpfade der Kleinplaneten-Bedeckungen als KML (My Maps)                             |
| `tools/eclipse/zone.c`, `zone_kml.py`| Zentralzone (total/ringförmig), Linien gleicher Dauer und Größe als KML                   |
| `tools/eclipse/sofi_kml.sh`          | KML aller zentralen Sonnenfinsternisse eines Jahres                                       |
| `run_year.sh`                        | alle Teile eines Jahres in einem Lauf                                                     |
| `holen.sh`, `alle_jahre.sh`          | alle Netz-Abrufe vorab; Gesamtlauf über mehrere Jahre                                     |

## Sichtbarkeits-Chart

```
run_visibility.sh <SPICE_ROOT> <METAKERNEL> MERCURY 2027 [KIELSTW] [--zone MEZ|+1] [--ymin 16 --ymax 33]
```

Objektnamen wie in den Ephemeriden (MERCURY, VENUS, MARS, JUPITER, SATURN, URANUS, NEPTUNE, PLUTO, MOON). Fehlt in der SPK der Körper selbst, nimmt das Programm das Baryzentrum.
Auf- und Untergang heißt hier: Mittelpunkt bei 0° geometrischer Höhe im Rahmen `<STANDORT>_TOPO`, scheinbare Position (LT+S). Andere Horizonthöhe: 5. Argument von `visibility`.
Der Chart zeigt Auf-/Untergänge (Objekt durchgezogen, Sonne strichpunktiert) und die Beobachtungsfenster (Objekt über, Sonne unter dem Horizont; SPICE-Fensterarithmetik) farbig hinterlegt, abends blau, morgens grün. Dazu kommen Höhenlinien des Objekts im Fenster und je Sichtbarkeitsperiode eine Markierung am Tag mit dem längsten Fenster (Datum, Dauer, maximale Höhe). Die Kurven laufen in MEZ; die Sommerzeit ist grau hinterlegt, rechts steht die MESZ-Achse.
Kontrolle Kiel 2027: Sonnenaufgang 1.1. 07:48 UTC, -untergang 21.6. 19:50 UTC; die Kugeltrigonometrie gibt 07:47,6 bzw. 19:49,7.

## Astrofoto-Dunkelheit

```
run_darkness.sh <SPICE_ROOT> <METAKERNEL> 2027 [KIELSTW]     # Grenzen per SUN=-18 MOON=-5 SUN2=-12
```

Dunkel heißt: Sonnenmittelpunkt unter −18° und Mondmittelpunkt unter −5° (geometrische Höhe, `<STANDORT>_TOPO`, LT+S), berechnet als SPICE-Fensterdifferenz.
Oben steht die Mondbeleuchtung (`phaseq_c`) mit Neu- und Vollmond (Extrema des Winkels Sonne–Mond, `gfsep_c`; weicht vom Längen-Neumond um bis zu etwa eine Stunde ab).
In der Mitte liegt die Nachtachse in MEZ: dunkelblau = dunkel, grau = Sonne unten, Mond oben. Die Linien zeigen die Sonne bei −18° und −12°, die Punkte Mondauf- und -untergang.
Unten stehen die dunklen Stunden pro Nacht; die beste Nacht je Lunation (Vollmond bis Vollmond) ist rot markiert.
Kiel 2027: in den Nächten vom 10.05. bis 01.08. keine astronomische Dunkelheit (Sonne nie unter −18°); beste Nacht der Dezember-Lunation 25.12. mit 12:12 h.

## Mondphase und Winkeldurchmesser

```
run_moon.sh <SPICE_ROOT> <METAKERNEL> 2027 [KIELSTW]     # EVENING_UTC=21: Uhrzeit der Phasenscheiben (22:00 MEZ)
```

Oben steht ein Kalender mit 12 Zeilen für die Monate und 31 Spalten für die Tage. Jede Scheibe zeigt die Phase am Abend; ihre Größe ist proportional zum geozentrischen Winkeldurchmesser.
In den Zellen stehen die Hauptphasen mit Uhrzeit in MEZ und P/A für Perigäum und Apogäum. Der größte Vollmond hat einen roten Ring, der kleinste einen blauen.
Unten läuft der Durchmesser in Bogenminuten, einmal geozentrisch und einmal vom Standort aus (schwankt täglich um etwa 1,5 %). Neumond und Vollmond sind Extrema der Elongation (`gfsep_c`), die Viertel liegen bei Elongation = 90°, Perigäum und Apogäum findet `gfdist_c`.
Kontrolle 2027: Am 06.02. hat der Neumond eine Elongation von 0,27° (ringförmige Sonnenfinsternis). Größter Vollmond 22.01. mit 33,40′ (Perigäum 21.01., 357 288 km), kleinster 18.07. mit 29,42′.

## Finsternisse (Entwurf)

```
run_eclipse.sh <SPICE_ROOT> <METAKERNEL> 2027 [KIELSTW]
```

Für jeden Neu- und Vollmond wird die Geometrie geprüft, mit scheinbaren Positionen (LT+S).
- Sonnenfinsternis: γ ist der kleinste Abstand der Schattenachse vom Erdmittelpunkt in Erdradien. Den Halbschatten- und Kernschattenradius liefert das Kegelmodell. Die Zentrallinie ist der Schnitt der Achse mit dem Erdellipsoid (`surfpt_c`, IAU_EARTH).
- Mondfinsternis: Halbschatten und Kernschatten werden mit der Vergrößerung um 2 % nach Chauvenet gerechnet. Die Kontakte findet eine Bisektion.
- Am Standort: Größe und Bedeckungsgrad im Minutentakt, dazu die Höhe von Sonne bzw. Mond.
- Kontaktzeiten C1–C4 und Maximum für den Standort und den Ort der größten Finsternis: Beobachter als feste Position in IAU_EARTH (`spkcpo_c`), Kontakte per Bisektion auf die Sekunde.
- Umrisse: Größe auf einem 2°-Raster der ganzen Erde (nur bei Sonne über dem Horizont, daher enthält die äußere Grenze auch die Auf- und Untergangsgrenzen). Daraus Linien gleicher Größe (0,2 … 0,8) und Isochronen des Maximums (halbstündlich, UTC).
- Zentralzone: 36 Mantellinien des Kernschattenkegels je Minute mit dem Ellipsoid geschnitten; Nord- und Südgrenze sind die äußersten Punkte quer zur Bahn.

Himmelsansichten (`sky_eclipse.py`, mit star-charter): Horizontansicht am Ort der größten Finsternis und am Standort, Mondbahn durch Halb- und Kernschatten vor dem Sternhintergrund. star-charter gibt `julian_date` als TT an SPICE; das Skript addiert ΔT = 69,2 s. Höchstens 124 `arrow`-Zeilen je Karte, `INCLUDE` relativ zur .sch-Datei.
In `run_eclipse.sh` mit `STARCHARTER=<star-charter-Ordner>`; die PNGs landen in `himmel/` und kommen als eigene Seiten ins PDF.

Kontrolle 2027 gegen NASA/Espenak:
- 06.02. ringförmig, γ −0,2952. Das Programm gibt den Betrag aus. Ringphase am Ort der größten Finsternis 7 min 46 s (NASA 7 min 51 s).
- 02.08. total, γ 0,1421, Maximum 10:06:41 UTC (TD 10:07:50). Totalität 6 min 27 s bei 25,5° N, 33,3° O (NASA 6 min 23 s).
- Die Größen der Halbschatten-Finsternisse am 20.02., 18.07. und 17.08. liegen um wenige Hundertstel über den NASA-Werten (Chauvenet statt Danjon).

In Kiel ist 2027 Folgendes zu sehen:
- 02.08.: partielle Sonnenfinsternis, 10:17:41 bis 12:05:48 MESZ, Maximum 11:10:54 MESZ, 29,6 % der Sonnenfläche bedeckt (Größe 0,406).
- Nacht 20./21.02.: Halbschatten-Mondfinsternis, ganz sichtbar.

### Zentrale Sonnenfinsternisse als KML (Google My Maps / Google Earth)

Alle totalen und ringförmigen Finsternisse eines Jahres in einem Lauf (liest die `sofi`-Zeilen von `eclipse`):

```
sofi_kml.sh <SPICE_ROOT> <METAKERNEL> ECLIPSE_KIELSTW_2027.csv [0.25]   # -> SOFI_<JJJJMMTT>.kml, ≈ 10 min je Finsternis
```

Einzeln:

```
zone <METAKERNEL> 2027-08-02T10:07 [15]  > ZONE_20270802.csv      # gcc -I<cspice>/include zone.c cspice.a -lm
zone <METAKERNEL> 2027-08-02T10:07 raster 0.25 > ZONE_20270802_raster.csv   # Größe im Maximum, ≈ 6 min
python3 zone_kml.py ZONE_20270802.csv SOFI_20270802.kml --art total --raster ZONE_20270802_raster.csv
# ringförmig: --art ring; Rasterbereich: zone ... raster 0.25 <lon0> <lon1> <lat0> <lat1> (sofi_kml.sh: Zentrallinie ± 45°)
```

- `zone.c` legt alle 15 s eine Senkrechte zur Zentrallinie und sucht auf ihr per Bisektion die Grenze der Zentralzone (innerer Kontakt, |r_Mond − r_Sonne| = Abstand; total oder ringförmig) und die Stellen mit 1 … 8 min Dauer. Dauer = C3 − C2 am Ort, Sonne und Mond topozentrisch (LT+S). Laufzeit ≈ 80 s.
- Erdorientierung aus `erdrot.h` (Präzession IAU 1976, Nutation IAU 1980 mit den vier größten Termen, GMST 1982, UT1 = UTC). Gegen ITRF93 (Erd-BPC, Ende 2026) 10–40 m. Das IAU_EARTH-Modell aus pck00011 liegt dagegen ≈ 9,6 km daneben; Zentrallinie, Kernschatten und Kontakte in `eclipse.c` hängen noch daran.
- Kontrolle 02.08.2027: größte Dauer 6 min 27 s, Pfadbreite über Ägypten 259 km (NASA ≈ 258 km). Cádiz, Málaga, Tarifa, Tanger, Bengasi, Luxor, Dschidda, Mekka liegen in der Zone, Sevilla und Kairo knapp außerhalb.
- Nicht berücksichtigt: Mondrandprofil und Geländehöhe; an den Grenzen 1–2 km Reserve einplanen.
- Mit `--raster`: Linien gleicher Größe 0,1 … 0,9 (10-%-Schritte des Sonnendurchmessers, Beschriftung mit dem bedeckten Flächenanteil) und Linien der Uhrzeit des Maximums alle 10 min, beide nur, wo die Sonne im Maximum über dem Horizont steht (Raster 0,25°, Konturen mit matplotlib).
- Beschriftungen als Punkte entlang der Linien; Punkte der Zentrallinie alle 5 min mit deutscher Zeit (MEZ/MESZ nach EU-Regel) und UTC, Dauer, Beginn und Ende der Totalität bzw. Ringphase, Sonnenhöhe.
- Import in Google My Maps: neue Karte, Ebene → Importieren → KML wählen. Damit Linien beschriftet erscheinen, in der Ebene „Beschriftungen festlegen“ → Name.

Karten: Natural Earth (Public Domain) als GeoJSON in `<ayear>/data/naturalearth`, holen mit `tools/eclipse/fetch_naturalearth.sh <ordner>`; anderer Ort per `NATURAL_EARTH=`.
## Bedeckungen und Begegnungen

```
run_occult.sh <SPICE_ROOT> <METAKERNEL> <STARCHARTER_DIR> 2027 [KIELSTW]
```

- Sterne: Hipparcos (hip_main) und Tycho-2-Sterne ohne HIP-Nummer, beide bis 9 mag (für den Mond nur bis 8,5 mag), höchstens 18° von der Ekliptik, mit Eigenbewegung auf das Datum. Namen aus dem Kostjuk-Kreuzindex (Bayer/Flamsteed) und der IAU-Namensliste. Die Liste `stars_occult.csv` wird im Arbeitsordner einmal erzeugt.
- Körper: Mond und Planeten bis Pluto, topozentrisch vom Standort, astrometrisch (Lichtlaufzeit; die Aberration ist für Körper und Stern gleich). Zeitraster Mond 10 min, Planeten 1 h. Lokale Minima des Abstands werden mit dem Goldenen Schnitt verfeinert, Ein- und Austritt per Bisektion.
- Beobachtbar von Kiel aus (plot_occult.py): Körper mindestens 5° hoch und Sonne tief genug für die Helligkeit: Planeten und Sterne bis 1,5 mag −3°, bis 4 mag −6°, schwächere −9°. Sterne schwächer als 4 mag nur am dunklen Mondrand, bei über 90 % Beleuchtung nur bis 6,5 mag. Nichts am Taghimmel. Enge Begegnungen werden zum besten beobachtbaren Zeitpunkt nahe dem Minimum angegeben (Mond ±6 h, Planeten ±36 h).
- Rand hell/dunkel über den Positionswinkel zur Sonne. Höhen ohne Refraktion. Der Standort hängt an IAU_EARTH (≈ 6 km), deshalb stimmen die Kontaktzeiten nur auf wenige Sekunden.
- Kleinplaneten und Kometen: siehe die nächsten beiden Abschnitte.

## Kometen

```
STARCHARTER=<STARCHARTER_DIR> run_comets.sh <SPICE_ROOT> <METAKERNEL> <CometEls.txt> 2027 [KIELSTW] [GRENZMAG]
```

- Bahnelemente: MPC `CometEls.txt` (feste Spalten), Zweikörperbahn mit `conics_c` (Elemente ekliptikal, nach J2000 gedreht, GM der Sonne aus dem PCK).
- Helligkeit m = H + 5 lg Δ + 2,5 n lg r. Kometen weichen davon oft um mehrere Größenklassen ab.
- Sichtbar: Sonne ≤ −12°, Komet ≥ 10° hoch. Das PDF hat je Komet bis 10 mag (`--grenze`) eine Seite mit Helligkeit, bester Höhe je Nacht (Abend/Morgen, Ortszeit) und, wenn die Bahn kompakt genug ist, einer star-charter-Karte.

## Kleinplaneten

```
python3 fetch_asteroids.py <ayear>/data/asteroids          # einmalig, JPL Horizons, ~4 MB
STARCHARTER=<STARCHARTER_DIR> run_asteroids.sh <SPICE_ROOT> <METAKERNEL> <ayear>/data/asteroids <STARCHARTER_DIR>/data/stars/tycho2 2027 [KIELSTW] [KM=300]
```

- Kleinplaneten: feste Liste (45 große und helle) oder mit `--groesste 300` die 300 größten nummerierten nach JPL SBDB (Durchmesser) plus die feste Liste; je eine SPK (Typ 21) von JPL Horizons, H, G und Durchmesser aus dem Objektkopf.
- Helligkeit nach dem H,G-System. Sichtbar: Sonne ≤ −12°, Kleinplanet ≥ 10° hoch, bis 11 mag in der CSV.
- Sternbedeckungen: `tycho_select.py` nimmt Tycho-2-Sterne bis V = 11,5 (V = VT − 0,090 (BT − VT)) im Streifen von 0,08° um jede Bahn. `asteroids.c` sucht in 10-min-Schritten topozentrisch den kleinsten Abstand; Abstand quer zum Pfad = Winkelabstand × Δ. Kandidat, wenn er unter R + KM liegt.
- KML (`ast_kml.py`, läuft am Ende von `run_asteroids.sh` mit): `ASTEROIDS_<SITE>_<JAHR>_Bedeckungen.kml` mit den Schattenpfaden: Band (grün beobachtbar, grau nicht), Ränder, Mittellinie mit Zeitpunkten alle 10 s, nächster beobachtbarer Ort, Umkreis um Kiel. Standard: nur im Umkreis beobachtbare Ereignisse; `--umkreis` auch Tagesereignisse im Umkreis, `--alle` jeden berechneten Pfad.
- PDF (`plot_asteroids.py`): Übersicht der Sichtbarkeit bis 10 mag, Tabelle, je Kleinplanet bis 9 mag eine Seite mit Bahnkarte, zuletzt die Bedeckungskandidaten mit Bewertung (Stern ≥ 10°, Sonne ≤ −12°, Kiel im Pfad). Die Pfadlage ist auf einige 10 bis über 100 km unsicher; echte Beobachtungen vorher mit Gaia-Sternörtern prüfen.

## Kataloge für star-charter

CDS Strasbourg ist seit Ende November 2026 offline. `build_starcharter.sh` setzt deshalb `STARCHARTER_CDS_MIRROR=https://vizier.cfa.harvard.edu/ftp/cats/` (VizieR-Spiegel CfA). Der Fork-Commit 74aa655 wertet die Variable in `dataFetch.py` aus; leer gesetzt gilt wieder das Original.

## Jahreslauf

```
run_year.sh 2028                 # alles für 2028, Standort KIELSTW, Ergebnis in <ayear>/charts/2028/ergebnis
run_year.sh 2028 --holen         # vorher holen.sh 2028: CometEls.txt, Kleinplaneten-SPK (~30 MB), Kometenbahnen (Horizons)
run_year.sh 2028 --nur sofi,kleinplaneten
holen.sh 2026 2027 2028          # nur die Netz-Abrufe, CometEls.txt einmal fuer alle Jahre
alle_jahre.sh 2026 2040 --holen  # Gesamtlauf: einmal holen, orte_kernel.py einmal, dann je Jahr run_year.sh (--straenge N parallel)
```

- Netz braucht nur der Holen-Schritt (`holen.sh`, `--holen`). Danach rechnet `run_year.sh` ohne Netz; fehlt eine Kometenbahn im
  Horizons-Cache (`data/comets/horizons/<J>`), scheitert der Teil `kometen` mit der Liste und dem Hinweis, erst zu holen.
  Nach einem neuen `CometEls.txt` immer auch die Jahre holen (die Auswahl der Kometen hängt davon ab).

- Teile in dieser Reihenfolge: `sicht` (Planeten Merkur bis Pluto), `dunkel`, `mond`, `finsternis`, `sofi` (KML der zentralen Sonnenfinsternisse), `bedeckung` (Mond/Planeten), `kometen`, `kleinplaneten` (PDF und KML). Protokoll je Teil in `log/`, ein Fehler hält die anderen nicht auf, Zusammenfassung am Ende.
- Pfade per Umgebung (`AYEAR`, `SPICE_ROOT`, `MK`, `STARCHARTER`, `OUT`, `KM`), Standard ist `%USERPROFILE%/rechner/ayear`.
- Kleinplaneten brauchen SPK je Jahr (`data/asteroids/<JAHR>`, 01.12. Vorjahr bis 31.01. Folgejahr): einmal `--holen`. Kometen: `CometEls.txt` kurz vor dem Lauf frisch holen, die Bahnelemente altern schnell.
- Parallel: CSPICE ist nicht threadsicher, deshalb laufen Teile, Körper, Sternteile, Finsternis-Raster und Sprachen als eigene Prozesse. Anzahl über `AYEAR_JOBS` (Standard: Kerne − 2).
- Laufzeit 2027 (16 Kerne, MSYS2): rund 3,5 min, davon zentrale Sonnenfinsternisse ≈ 2,8 min, Kleinplaneten ≈ 1 min, Bedeckungen ≈ 1 min.
- Sicherer Zeitraum: DE442 reicht von 1550 bis 2650, das Skript erlaubt 1600 bis 2600. Lokale Umstände (Kontaktzeiten am Ort) sind etwa 1972 bis 2040 genau, weil UT1 = UTC und UTC = TT − 69,184 s angenommen wird; außerhalb wächst der Fehler mit ΔT. Kometen: nur aktuelle MPC-Elemente, neue Kometen fehlen. Kleinplaneten-Bahnen werden über Jahre unsicher, Pfade sind dann nur Kandidaten.

## Was ins Repo kommt

| ins Repo                                                    | nicht ins Repo (siehe `.gitignore`)                               |
|-------------------------------------------------------------|-------------------------------------------------------------------|
| `run_year.sh`, `tools/`, `setup/`, `spice/` (Skripte, `ayear.tm`, Tests), `star-charter/` (Patches) | CSPICE-Toolkit, Kernels (`*.bsp`, `*.bpc`, …), Kataloge     |
| `README.md`, `.gitignore`                                   | heruntergeladene Daten (`data/`, `CometEls.txt`, Kleinplaneten-SPK) |
| `ergebnisse/<JAHR>/*.pdf` und `*.kml` (die Veröffentlichung) | Zwischendateien (`*.csv`, Raster, `*.sch`, `*.png`, `log/`), Programme |

Nach einem Lauf `<ayear>/charts/<JAHR>/ergebnis/` nach `ergebnisse/<JAHR>/` kopieren.

Geplant für den vollen Durchlauf: alle Ergebnisse zweisprachig (Deutsch und Englisch, je eigene PDF/KML) und je Jahr eine GitHub-Seite (Pages) mit allen Ergebnisdateien und den wichtigsten Karten zu den Ereignissen. Der star-charter-Fork mit SPICE-Backend ist ein eigenes Repo.

## Ablauf auf dem Rechenrechner

```
setup/install_vs_buildtools.ps1          # einmalig
setup/install_msys2.ps1                  # einmalig
spice/fetch_spice.sh  <SPICE_HOME> windows
spice/build_cspice_msvc.bat  <SPICE_HOME>
spice/build_cspice_mingw.sh  <SPICE_HOME>
star-charter/build_starcharter.sh  <star-charter>  <SPICE_HOME>/toolkit-mingw/cspice  <SPICE_HOME>/kernels/ayear.tm
```

Die `.sh`-Skripte laufen in der MSYS2-UCRT64-Shell. Unter Linux/Docker nimmt `fetch_spice.sh` das Linux-Paket `cspice.tar.Z`; das hat sein eigenes `makeall.csh`.

## Kernels (Stand 2026-12-05)

| Datei                            | Inhalt                                             | Prüfung / Hinweis                                                |
|----------------------------------|----------------------------------------------------|------------------------------------------------------------------|
| `spk/de442.bsp`                  | JPL DE442 (Feb. 2025), 1550–2650, aktuellste DE    | MD5 `446656322267e7b819a26cb08a0d8718` = NAIF `aa_checksums.txt` |
| `lsk/naif0012.tls`               | Schaltsekunden (letzte: Ende 2016)                 | –                                                                |
| `pck/pck00011.tpc`               | IAU-Rotationsmodelle, Radien                       | –                                                                |
| `pck/gm_de440.tpc`               | GM-Werte zur DE440-Familie                         | –                                                                |
| `pck/earth_latest_high_prec.bpc` | Erdorientierung ITRF93, Stand 2026-12-04           | ab und zu erneuern                                               |
| `fk/earth_fixed.tf`              | NAIF-Vorlage für den Rahmen `EARTH_FIXED`          | –                                                                |
| `fk/kiel.tf`                     | eigene Topo-Rahmen `<SITE>_TOPO` (eigen)           | setzt `EARTH_FIXED = IAU_EARTH`: ~0,09° Längenfehler (~6 km)     |
| `spk/kiel.bsp`                   | eigene Standorte 399800–399804 (pinpoint)          | Typ 8, Rahmen `EARTH_FIXED` (10081), 3000 v. Chr.–3000           |

Nicht geladen, bei Bedarf nachholen: `de442s.bsp` (31 MB, 1849–2150), `de441_part-1/2.bsp` (je 1,5 GB, −13200 bis +17191),
`earth_1962_260806_2126_combined.bpc` (ITRF93 bis 2126), Mond-Orientierung `moon_pa_de440_200625.bpc` mit Frames-Kernel.

## Stolpersteine

- GCC ≥ 14/15: CSPICE (f2c-Code) braucht `-std=gnu99 -fpermissive`.
- SPICE löst relative Pfade im Metakernel gegen das Arbeitsverzeichnis auf, deshalb absolute `PATH_VALUES`.
- SPICE ist nicht threadsicher; in star-charter (OpenMP) laufen alle SPICE-Aufrufe in `#pragma omp critical (spice)`.
- star-charter unter MinGW (Fork-Commits 047fc5d … dc19da8, reproduzierbar mit `patch_msys_system.py` und `patch_mingw.py`):
  - `system()` und `popen()` laufen über cmd.exe. Deshalb gehen Aufrufe über `sh -c`, und statt `zcat` wird `gzip -dc` verwendet.
  - Der Textmodus der Windows-Laufzeit verfälscht Binärdateien (Sternkatalog `.bin`, `galaxymap.dat`). Abhilfe: `_set_fmode(_O_BINARY)`.
  - Die Windows-Laufzeit erlaubt nur 512 offene Dateien. Abhilfe: `_setmaxstdio(8192)`.
  - `glob.h`/`wordexp.h` gibt es nicht. Ersatz: `src/coreUtils/winGlob.h`; `gethostname()` wird durch `%COMPUTERNAME%` ersetzt.
  - Makefiles in `data_processing` setzen `SRCDIR` auf einen Windows-Pfad (`pwd -W`).
  - Mit `--ephemeris 0` erzeugt `runExamples.py` nichts. Beispielkarten deshalb direkt erzeugen: `cd examples && ../bin/starchart.bin orion.sch`.
  - Python unter Windows schreibt Text mit CRLF. Die Patch-Skripte öffnen Dateien deshalb mit `newline=""`.
- Der Rechenrechner muss am Netzteil wach bleiben, sonst trennt der moderne Standby das Netz. Dafür gibt es `setup/Wachhalten.ps1`.
