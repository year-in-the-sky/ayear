# Satelliten-Überflüge mit dem Wyse – Konzepte zur Auswahl

Stand: 6.12.2026. **Entschieden: Variante B in zwei Stufen** (Thomas, 6.12.2026).

**Umsetzung Stufe 1** (Code in `build/tools/sat/`, siehe README dort):
- Gebaut und geprüft:
  - die Rechnung, für jeden Ort aus `data/orte.json` (KONZEPT_SEITE §12); der Standardort liegt unter `/sat/`,
    weitere Orte unter `/sat/<ort>/`;
  - `ueberfluege.json` im Format der Konzept-Session und das ortsunabhängige `bahnen.json`;
  - die Seite `/sat/` (DE/EN);
  - 13 Tests mit festen Bahndaten.
- Auf dem Wyse liegen das Image `sat-local:1` und ein Deploy-Key-Paar unter `~/sat/schluessel/`.
- Offen:
  - Thomas trägt den Deploy-Key ein.
  - Der Container geht in den Dauerbetrieb, aber erst nach Freigabe der Hauptsession.
  - Der erste Push folgt erst nach deren Bescheid.
  - Woher der Container `orte.json` holt, ist noch nicht festgelegt.

## 1. Funktion

Der Wyse holt täglich frische Bahndaten der ISS und anderer heller Satelliten. Dazu gehören die chinesische
Station Tiangong, BlueWalker 3, die BlueBirds von AST SpaceMobile und Hubble. Daraus entstehen für heute und die
kommenden Tage:

- **Sichtbare Überflüge**: Beginn, höchster Punkt und Ende mit Uhrzeit, Höhe, Richtung und geschätzter Helligkeit.
  Sichtbar heißt: Der Satellit steht in der Sonne, am Beobachtungsort ist es dunkel (Sonne unter −6°) und der
  Satellit steigt über 10° Höhe.
- **Besondere Ereignisse**:
  - Durchgang vor Mond oder Sonne, also Transit. Die Zentrallinie ist nur wenige Kilometer breit. Deshalb gehört
    zu jedem Transit eine Karte mit dem Streifen, von dem aus er zu sehen ist.
  - Enge Begegnungen mit Planeten, hellen Sternen oder dem Mond, etwa unter 1°.
  - Eintritt in den Erdschatten oder Austritt daraus während eines Überflugs, wenn das sichtbar ist.
- **Anzeige**: Die Startseite zeigt eine Box „Heute Nacht“. `/satelliten/` bekommt eine Liste mit Filtern. Auf
  `/himmel/` werden die Bahnspuren eingeblendet, wenn die Variante das hergibt.

## 2. Fachliche Randbedingungen (gelten für alle Varianten)

- **Datenquelle**:
  - CelesTrak, GP-Daten als OMM/JSON: Gruppen `stations`, `visual` und gezielt einzelne NORAD-Nummern. Das ist
    frei, braucht kein Konto und wird etwa alle 2 h aktualisiert. CelesTrak verlangt, dass man nur abruft, wenn es
    neue Daten gibt. Einmal täglich ist unkritisch.
  - Space-Track bleibt außen vor. Es braucht ein Konto und hat Weitergabebeschränkungen.
  - Heavens-Above ist nur Vergleich, nicht Quelle, weil es keine API hat.
- **Rechnung**: SGP4, in Python mit `sgp4`/Skyfield und im Browser mit einer SGP4-Portierung. Mond, Sonne und
  Planeten kommen aus der vorhandenen Rechnung (himmel.js bzw. DE442).
- **Genauigkeit**:
  - Mit frischen Daten liegt die ISS am ersten Tag auf etwa 1 km genau. Danach wächst der Fehler auf einige km
    pro Tag. Bahnanhebungen der ISS sind vorher nicht in den Bahndaten.
  - Überflüge sind deshalb bis etwa 7–10 Tage brauchbar, mit einer Unsicherheit von Sekunden bis etwa einer Minute.
  - Transits sind nur 1–2 Tage im Voraus verlässlich. Für die Tage 3–5 werden sie als „vorläufig“ gezeigt,
    weiter hinaus gar nicht.
- **Helligkeit**:
  - Gerechnet wird aus der Standardhelligkeit, der Entfernung und dem Phasenwinkel.
  - Die Standardhelligkeiten müssen wir je Satellit selbst pflegen; CelesTrak liefert keine. Als Ausgangspunkt
    dient die Liste von McCants, für BlueWalker und BlueBird kommen Literaturwerte hinzu.
  - BlueWalker und BlueBird schwanken stark mit der Lage. Für sie wird eine Spanne angegeben.
- **Ort**: Die Ereignisliste bleibt bei Kiel, wie in KONZEPT_SEITE.md §11.5. Ein freier Ort ist nur möglich, wo
  der Browser selbst rechnet (Variante B).
- **Zeiten** in UTC im JSON, Anzeige MEZ/MESZ über `Intl` (wie §5).

## 3. Varianten

### A – Wyse rechnet vorab für Kiel, Ergebnis als JSON auf Pages

Ablauf: Ein Container auf dem Wyse startet täglich um 04:00 per Cron oder systemd-Timer. Er holt die Bahndaten,
rechnet 10 Tage für Kiel, schreibt `satelliten.json` (etwa 20–50 KB) samt `stand` und pusht sie.

- **Ziel des Pushs**: ein eigenes Repo `year-in-the-sky/sat`, als Project Page unter `/sat/`. Es enthält nur eine
  Datei und wird jeden Tag als einzelner Commit überschrieben (orphan + force-push). Die Historie des Haupt-Repos
  bleibt so sauber, und make_site.py braucht nur einen `fetch("/sat/satelliten.json")`.
- **Schreibrecht**: ein Deploy-Key mit Schreibrecht nur auf dieses eine Repo. Ein persönliches Token entfällt.
- **Wyse aus**: Die Daten reichen 10 Tage. Ist `stand` älter als 36 h, zeigt die Seite „Daten von <Datum>,
  Zeiten ungenauer“. Ab 3 Tagen blendet sie Transits aus, ab 10 Tagen die ganze Box. Nichts geht kaputt.
- **Von außen erreichbar** muss der Wyse dafür nicht sein. Er braucht nur ausgehende Verbindungen zu CelesTrak und
  GitHub: keine Portfreigabe, keine Besucher-IPs, keine Last durch Besucher.
- **Aufwand**: etwa 2–3 Arbeitstage.
  - Container: Python, sgp4/Skyfield, DE-Ephemeride klein, z. B. de440s.
  - Rechnung samt Prüfung gegen Heavens-Above.
  - Transitstreifen als GeoJSON für Leaflet.
  - Box auf der Startseite.

### B – Hybrid: Wyse liefert Bahndaten und Kiel-Ereignisse, der Browser rechnet für jeden Ort

Wie A, zusätzlich legt der Wyse die kuratierten Bahndaten (etwa 30 Satelliten, unter 20 KB) als `bahnen.json`
daneben. Auf `/himmel/` und `/satelliten/` rechnet der Browser mit einer lokal eingebundenen SGP4-Portierung,
nämlich satellite.js (MIT, etwa 40 KB) oder einer eigenen kleinen Portierung. Er rechnet Überflüge, Transits und
Begegnungen für den gewählten Ort, Mond und Planeten kommen aus himmel.js.

- **Vorteile**:
  - Passt zu `/himmel/` mit freiem Standort (§11.9) und zum Titel „Regionen der Erde“.
  - Der Besucher-Standort verlässt den Browser nicht. Datenschutz ist damit unproblematisch.
  - Kiel bleibt vorab gerechnet: schnell, und es funktioniert auch ohne JS in der Liste.
- **Wyse aus**: wie bei A.
- **Aufwand**: A plus etwa 2–3 Tage für den JS-Teil und die Prüfung JS gegen Python mit festen Referenzfällen,
  wie es die Himmelskarten-Session mit `referenz_2027.json` macht.

### C – Dienst auf dem Wyse, den die Seite live abfragt (verworfen)

`https://<name>/api/ueberfluege?lat=&lon=` auf dem Wyse. Erreichbar wäre er über eine Portfreigabe mit DynDNS und
Let's Encrypt oder über einen Tunnel (Cloudflare Tunnel, Tailscale Funnel); dazu CORS für
`year-in-the-sky.github.io`.

Gründe dagegen:
- **Datenschutz**: Jede Anfrage bringt IP-Adresse und Standort des Besuchers auf einen Rechner in deinem Heimnetz.
  Das erfordert eine Datenschutzerklärung mit Verarbeitung, Speicherdauer und gegebenenfalls einem
  Auftragsverarbeiter (Cloudflare). Heute braucht die Seite das nicht.
- **Sicherheit**: Ein öffentlich erreichbarer Dienst im Heimnetz neben iRide müsste gehärtet, aktualisiert und
  mit Rate-Limits gegen Missbrauch und Last geschützt werden.
- **Verfügbarkeit**: Ist der Wyse oder die Leitung aus, ist die Funktion sofort weg. Bei A und B gilt das erst
  nach Tagen.
- **Kein Mehrwert**: B liefert dasselbe, nämlich jeden Ort, ohne Server.

### D – Ohne Wyse: GitHub Actions (Alternative zum Abwägen)

Derselbe Code wie A läuft täglich als geplanter Workflow im `sat`-Repo.

- **Vorteile**: Er ist auch dann da, wenn der Wyse oder das Heimnetz aus ist, und es gibt keinen Schlüssel im
  Heimnetz.
- **Nachteile**:
  - GitHub schaltet geplante Workflows ab, wenn ein Repo 60 Tage ohne Aktivität ist. Ob der tägliche
    Force-Push das zuverlässig verhindert, wäre zu prüfen.
  - Geplante Läufe starten oft verspätet.
  - CelesTrak sperrt gelegentlich IP-Bereiche mit vielen Abrufen, und GitHub-Runner teilen sich IPs.
  - Du hast weniger Kontrolle, und es ist kein Wyse-Projekt.
- **Kombination**: Der Wyse ist die Hauptquelle, ein Actions-Lauf springt nur ein, wenn `stand` älter als 2 Tage
  ist.

### E – galvatron (verworfen)

galvatron ist ein Notebook und nicht jeden Morgen an. Für die jährliche Rechnung passt er, für tägliche Daten
nicht.

## 4. Empfehlung

**B, in zwei Stufen.**

1. **Stufe 1 = A**: Wyse-Container, Kiel, `sat`-Repo, Box „Heute Nacht“ und Transitkarte. Das bringt schnell
   etwas Sichtbares.
2. **Stufe 2**: `bahnen.json` und die Browser-Rechnung für `/himmel/` mit freiem Ort, sobald himmel.js steht.

Die Rückfallebene D lohnt sich, wenn sich im ersten Monat zeigt, dass der Wyse öfter ausfällt.

Zum Aufwand gesamt: etwa 5 Arbeitstage, davon Stufe 1 etwa 2–3.

## 5. Offene Punkte (Entscheidungen von Thomas)

1. **Variante**: A, B, D oder eine Kombination?
2. **Satellitenliste**:
   - Vorschlag: ISS, Tiangong, Hubble, BlueWalker 3 und die BlueBirds, dazu die etwa 20 hellsten aus der
     CelesTrak-Gruppe `visual`.
   - Sollen frisch gestartete Starlink-Ketten („Perlenkette“) als eigener Typ dazu?
3. **Schwellen**:
   - Mindesthöhe 10°?
   - Helligkeit bis 3,5 mag für die Liste und bis 1,5 mag für die Box „Heute Nacht“?
   - Begegnung mit Planet oder Stern unter 1° oder unter 0,5°?
4. **Transits**: nur für Kiel und Umgebung, etwa 100 km, oder für ganz Norddeutschland? Ein größeres Gebiet heißt
   mehr Treffer, aber Anfahrt nötig.
5. **Zeitraum**: 10 Tage für Überflüge und 3 Tage für Transits, mit dem Hinweis „vorläufig“ ab Tag 3?
6. **Repo**: eigenes `sat`-Repo oder ein Ordner im Haupt-Repo? Ein Ordner im Haupt-Repo bringt 365 Commits im Jahr.
7. **Ereigniskatalog**: Sollen Satelliten-Ereignisse in den Jahreskatalog (§5)? Vorschlag: nein, sie sind zu
   kurzlebig. Sie bekommen nur den neuen Typ `sat` im gleichen Format, damit Filter und Darstellung wiederverwendet
   werden.
8. **Impressum und Quellen**:
   - CelesTrak als Datenquelle nennen.
   - Bei B zusätzlich satellite.js (MIT) in den Lizenzhinweisen.
   - Keine neuen Datenschutzangaben, solange nicht C gewählt wird.
9. **Wyse**: Er wurde am 6.12.2026 nach einem Neustart um 12:02 lesend angesehen. Die Ressourcen reichen
   reichlich.
   - Ubuntu 24.04, 4 CPUs, 7,6 GiB RAM (6,3 verfügbar), Docker 29.10.
   - `/` 28 von 114 GB belegt; `/emmc` ist mit 29 GB frei.
   - Es laufen zwei Container: `iride` (geschützt, wird nicht angefasst) und `brouter` (Port 17777).
   - Der neue Container braucht etwa 300 MB, die Ephemeride etwa 30 MB, und er läuft einmal täglich wenige
     Minuten.
   - Vor dem Bau prüfen: Zeitzone und NTP, und ob der Wyse nach einem Neustart den Zeitplan sicher wieder
     aufnimmt. Der Timeout vor dem Neustart zeigt, dass er zwischendurch weg sein kann; die 10-Tage-Reserve
     fängt das ab.
10. **Abstimmung**: Die Seitenkonzept-Session muss die Box „Heute Nacht“ und den Pfad `/sat/` einplanen. Die
    Diagramm-Session muss bei Stufe 2 die Bahnspuren in himmel.js aufnehmen.

## 6. Entscheidungen von Thomas (6.12.2026)

1. **Variante**: B in zwei Stufen. Stufe 1 ist der Wyse-Container mit den Kiel-Ereignissen, Stufe 2 die
   Browser-Rechnung auf `/himmel/`.
2. **Satelliten**: die Kernliste (ISS, Tiangong, Hubble, BlueWalker 3, BlueBirds) **plus frisch gestartete
   Starlink-Ketten** als eigener Typ. Die hellsten 20 aus `visual` kommen nicht dazu.
   - Als frisch gestartet gilt ein Start der letzten etwa 3 Wochen. Erkannt wird er an der internationalen
     Kennung bzw. dem Startdatum in den OMM-Daten der CelesTrak-Gruppe `starlink`.
   - Eine Kette wird als ein Ereignis mit Länge und Dauer gezeigt, nicht als Dutzende Einzelüberflüge.
   - Die Helligkeit ist stark lageabhängig und wird nur als grobe Spanne angegeben.
3. **Schwellen**:
   - Mindesthöhe 10°.
   - Liste bis 3,5 mag, Box „Heute Nacht“ bis 1,5 mag.
   - Begegnung mit Planet oder Stern unter 1°.
4. **Transits**: Kiel plus 100 km, mit Streifen auf der Leaflet-Karte.
5. **Repo**: eigenes Repo `year-in-the-sky/sat`, Project Page `/sat/`, mit einem täglich überschriebenen Commit
   und einem Deploy-Key nur für dieses Repo.

Noch offen, als Vorschlag gesetzt, solange Thomas nicht widerspricht:
- Punkt 5 aus Abschnitt 5: 10 Tage Überflüge, Transits ab Tag 3 als „vorläufig“.
- Punkt 7: kein Eintrag in den Jahreskatalog.
- Punkt 8: CelesTrak und satellite.js im Impressum.

Vor dem Bau ist außerdem **Thomas' ausdrückliches OK** nötig, ebenso fürs Anlegen des Repos `sat` und des
Deploy-Keys. Beides richtet Thomas selbst ein oder gibt es frei.
