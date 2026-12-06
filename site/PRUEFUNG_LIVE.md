# Live-Prüfung durch Fable, 6.12.2026 abends (alles aufgeklappt)

Bekannt vorab (Thomas): Kartenvorschauen auf den Jahresseiten zeigen Pfad und Linien ohne Land und Küsten. Liegt bei der Seitenkonzept-Session.

## Teil A: Start, /himmel/, Impressum, /sat/ (DE/EN)

### Hoch
1. /himmel/: Wechselt man das Datum in ein anderes Jahr, verschwinden Sonne, Mond und Planeten, und der Taghimmel wird als Nacht gezeichnet. Nachgeladen wird nur bahnen_<Startjahr>.json. Lösung: beim Jahreswechsel die passende Bahndatei laden; außerhalb 2026–2040 einen Hinweis zeigen.
2. /himmel/, Aufsuchkarte: Die Objektauswahl ist immer deaktiviert und enthält nur „–“, die Karte ist fast leer. Lösung: Objekte füllen (Planeten, Kometen, Messier) oder Ansicht und Feld ausblenden.
3. /himmel/, Häkchen „Grenzen“ wirkt nicht, denn sternkatalog.json hat keinen Schlüssel `grenzen`. Lösung: Daten nachliefern oder das Häkchen entfernen.

### Mittel
4. /himmel/ startet mit dem 1.3.2026 21:00 statt mit „jetzt“.
5. /himmel/ Desktop: Das Mausrad zoomt die Karte, statt die Seite zu scrollen. Lösung: Zoom nur mit Strg+Rad oder über Knöpfe.
6. /himmel/: Es gibt keine Legende für Messier, Ekliptik, Höhenkreise und Sterngrößen. Ein Klick auf ein Objekt liefert keine Angaben. Uranus und Neptun sind so fett beschriftet wie Saturn.
7. /himmel/ Handy: Ein Hochkant-Kasten mit 40 % Leerfläche, Messier-Nummern überdecken die Sternbildnamen. Lösung: quadratischer Kasten, Messier am Handy standardmäßig aus.
8. /himmel/, eigener Ort: Falsche Eingaben werden stumm verändert oder ignoriert. Lösung: Fehlermeldung am Feld; Zeitzone aus den Koordinaten ableiten oder eine bessere Auswahl anbieten.
9. Falsche Sprachlinks: /en/ „All passes →“ führt auf das deutsche /sat/, und /sat/en/ „Sky“ führt auf das deutsche /himmel/.
10. Impressum Handy: Die Tabelle ist 507 px breit, die Seite scrollt seitlich.
11. Impressum: Es fehlen OpenNGC (CC BY-SA 4.0) und Skyfield. /sat/ nennt DE440s, der Rest DE442.
12. Start, „Heute Nacht“: Es werden alle sieben Planeten aufgezählt, ohne Zeit, Richtung oder Sichtbarkeit. Lösung: nur gut sichtbare Planeten, mit Tageszeit und Richtung.
13. Start, „Als Nächstes“: „Geminiden: Maximum, Mo 14:23“ ist eine Tagzeit. Lösung: „beste Nacht 13./14. Dez.“ angeben.
14. /sat/: BlueBird/BlueWalker sind nicht erklärt und machen 90 % der Liste aus. Der Unterschied zwischen „Durchgänge“ und „Überflüge“ ist unklar. Das Auswahlkriterium für „Heute Nacht“ (3 Einträge gegenüber 10 in der Tagesliste) fehlt.

### Kosmetisch
15. Start, Kachel 2038: zweimal „Ringförmige SoFi, in Kiel partiell“. Lösung: Datum dazuschreiben (und nachprüfen).
16. Start, „Heute Nacht“-Balken: Farben ohne Erklärung. Bei Satelliten ist unklar, ob die Uhrzeit Beginn oder Höchststand meint.
17. „STW Kiel“ ist auf EN und DE unverständlich. /en/impressum/ hat eine Zeile „Sternbildgrenzen …“ auf Deutsch.
18. /himmel/: Der Knopf EN/DE schaltet nur die Karte um. ▶ und Regler haben kein aria-label.
19. Die Fußzeile von /himmel/ nennt „© OpenStreetMap“, obwohl dort keine Karte ist.
20. /sat/: Der Filter „Satellitenketten“ ist leer, „(± 1,5)“ ist Rauschen. Das EN-Datum 03/12/2026 ist für US-Leser mehrdeutig. Navigation und Fußzeile weichen vom Rest ab.
21. Impressum: „Weitere Konstellationen“ ist missverständlich. Kontakt nur über Issues (das bewertet Thomas).

## Teil D: /<J>/interaktiv/ (2026, 2027, 2040)

### Hoch
1. Die Zeiten für Voll- und Neumond weichen bis etwa 30 min ab, die Viertel stimmen. Beispiel: Vollmond 24.12.2026, angezeigt 02:53, richtig 02:28 MEZ (mit Wolfram geprüft). Vermutlich ist das Extremum von Elongation oder Beleuchtung gerechnet statt der Differenz der ekliptikalen Längen 180°/0°. Prüfen, ob auch PDFs/CSV betroffen sind.
2. Die Beobachtungsfenster sind rein geometrisch gerechnet. Dadurch entstehen Scheinfenster, etwa Venus bei 3° Elongation oder Merkur bei 5°. Es braucht eine Mindesthöhe bzw. Mindestelongation bei Sonne unter −6°, sonst „nicht sichtbar“.

### Mittel
3. Die Etiketten der Fenster sind falsch oder uneinheitlich: morgens, abends, ganze Nacht, nachts.
4. Auf- und Untergänge sind ohne Refraktion und für den Scheibenmittelpunkt gerechnet. Das ergibt etwa 10 min Abweichung von üblichen Angaben. Besser −0,83° für Sonne und Mond verwenden; PDFs prüfen.
5. Ein Klick auf einen Tag im Mondkalender springt immer auf 22:00 und Blick nach Süden. Der Mond steht dann oft unter dem Horizont oder außerhalb des Bildes, und die Seite scrollt nicht.
6. Die Zeitangaben sind gemischt: MEZ und MESZ, Kalendertag und Nacht.
7. Das Planetendiagramm ist mit fünf Planeten unlesbar, die Legende fehlt (rote Linie, Mondlinien, Richtung der Zeitachse).
8. Rot und Blau sind im Mondkalender mehrfach belegt.
9. Die Beschriftungen der Mondkurve sind abgeschnitten („Su“, „15′“), die Legende der Punkte fehlt.
10. Die Messier-Etiketten überdecken Namen.

### Kosmetisch
11. „Prototyp“ steht auf der Live-Seite, „STW Kiel“.
12. Die Spalten Aufgang/Untergang passen bei der Sonne nicht zur zeitlichen Reihenfolge, „–“ bleibt unerklärt.
13. „Deneb“ steht im Steinbock (gemeint ist Deneb Algedi), „Schütze“ unter dem Horizont.
14. Das Mausrad zoomt.
15. Am Handy verdeckt der Tooltip das Diagramm, ein Schließen-Knopf fehlt.
16. Mini- und Supermond sind im Dunkelmodus schwach.
17. Bei ungültigem ?t= gibt es keinen Hinweis, der Sprachlink verliert ?t=, und nachts zeigt das Datumsfeld den Vortag.

## Teil C: Jahresseiten 2028–2040 (alle per curl, 2031/2035en/2040 im Browser)
Ohne Befund geprüft: 555 Links, Anker, MEZ/MESZ und Wochentage aller ~12 500 Einträge, keine Platzhalter, DE und EN gleich.

### Hoch
1. Die Karte „Kleinplaneten-Bedeckungen (Schattenpfade um Kiel)“ ist in allen Jahren leer: nur der 300-km-Kreis und Kiel, die geojson hat immer 3577 Byte. Die Liste führt aber 4–6 solche Bedeckungen pro Jahr.
2. Bei Sonnenfinsternissen, die in Kiel nicht sichtbar sind, stehen in der Liste falsche Zeiten (das Kieler geometrische Maximum statt des globalen). Beispiele: 14.1.2029 18:31 statt 17:12 UTC, 3.11.2032 04:13 statt 05:33, 2.9.2035 01:05 statt 01:55. Dazu drei verschiedene Zeiten für 2035.
3. 2028, Höhepunkt „Ringförmige SoFi 26.1., in Kiel partiell 17:46, 68 %“: Die Sonne steht dann 9° unter dem Horizont. Maximum und Größe auf die Zeit über dem Horizont begrenzen, „bei Sonnenuntergang“ angeben.
4. 2028, Höhepunkt „Komet 22P/Kopff 4,0 mag, bloßes Auge“ ist unplausibel (üblich 8–10 mag; 2034 auf der Seite 7,1 mag). Ebenso 141P 6,0 mag (2036). H und n prüfen, Kometen nicht automatisch als „bloßes Auge“-Höhepunkt führen.
5. Bei 9 partiellen SoFi ohne Kiel-Sichtbarkeit steht „Verlauf … auf der Karte“, es gibt aber keine Karte/KML; 2040 hat gar keine Finsterniskarte.

### Mittel
6. Mondfinsternisse mit dem Mond unter dem Horizont stehen als „bloßes Auge, SO −12°“ (z. B. 6.7.2028, 26.6.2029, 15.6.2030, 2031, 2037, 2039). Halbschattenfinsternisse laufen als „bloßes Auge“.
7. Oppositionsdaten liegen teils einen Tag nach dem Almanach, intern 00:00 UTC. Besser „Nacht 4./5. Mai“.
8. „Merkur/Venus am besten“: teils ohne „abends/morgens“; der Link zur Himmelsansicht öffnet 13:00 bei Taghimmel.
9. Leaflet: scrollWheelZoom erst nach Klick.
10. Karte der Planeten-Sternbedeckungen: 25 Kästchen ohne Legende, meist TYC-Sterne am Taghimmel.
11. „am hellsten“ am Jahresrand ist kein echtes Maximum (21/157 Kleinplaneten, 7/38 Kometen).
12. Kometen: PDF bis 10 mag, Liste bis 11,9 mag. 2040 hat keinen Kometen und die Seite keinen Hinweis darauf.
13. Höhepunkte: Die totale SoFi 2035 fehlt, dafür eine MoFi mit Größe 0,11; SoFi mit 2–4 % als Höhepunkt; „bloßes Auge“ für eine Merkurbedeckung in der Dämmerung.
14. 290 Mondbedeckungen von Sternen mit 6,5–8,3 mag gelten schon bei Sonne über −4° als sichtbar. Strengere Grenze nötig.

### Kosmetisch
15. EN: aria-label „Vorschau“, Dezimalkomma bei Dateigrößen.
16. „STW Kiel“, „von Sternwarte der HAW Kiel aus“.
17. Chip „bloßes Auge“ neben „in Kiel nicht sichtbar“.
18. Handy: Die Legende der Finsterniskarte verdeckt die halbe Karte; Abstände. Dunkelmodus: Kästchen in der Kartenlegende schwarz, Popup halbtransparent.
19. Einträge mit Ortszeit am 1.1. des Folgejahrs.
20. Kometen-PDF 2031 ohne Aufsuchkarte („Bahn zu lang“).

## Teil B: Jahresseiten 2026 und 2027, DE/EN, im Detail

### Hoch
1. Bei allen Mondbedeckungen zeigt die Liste die Mitte der Bedeckung, nicht Ein- oder Austritt. Beispiel 20.2.2027 A Leo: Liste 21:11, Eintritt 20:40, Austritt 21:44. „Nur Austritt“ Nunki 13.8.2027: Liste 21:02, Austritt 21:42. ICS und Himmelsansicht hängen ebenfalls daran. Besser Eintritt und Austritt zeigen, Listenzeit = sichtbares Ereignis.
2. Planetenbedeckungen „(nicht in Kiel)“ mit „Irgendwo auf der Erde sichtbar“, obwohl die eigene KML „nirgends bei dunklem Himmel“ sagt (z. B. 14.1. und 27.1.2027). Diese streichen oder ehrlich beschriften.
3. Bei „Merkur/Venus am besten“ öffnet die Himmelsansicht 12:00 UTC, also Taghimmel. Sie sollte den Dämmerungszeitpunkt, die Horizontansicht und den Azimut zeigen.
4. Mondphasenzeiten bis 30 min falsch (unabhängig bestätigt, siehe D1), z. B. Neumond 12.8.2026 19:46 statt 19:37.
5. Kartenvorschauen ohne Land (bekannt).

### Mittel
6. Meteorströme: Die Uhrzeit ist das Maximum, oft am Tag. Radiantenrichtung und -höhe gelten für eine andere Zeit. Besser „beste Zeit: Nacht 12./13., etwa 3 Uhr“.
7. Kleinplaneten: Die Liste nennt 2027 zehn und 2026 vier Pfade nahe Kiel, die Karte zeigt je nur einen. Die Kartenlinks fehlen, der Abstand ist widersprüchlich (209 bzw. 233 km).
8. Karte 12.8.2026: Das Totalitätspolygon hat eine waagerechte Linie über die Arktis und ein graues Band. Die Grenze „Finsternis bei Sonnenuntergang“ fehlt. Das sieht kaputt aus.
9. Finsterniskarten: Größenlinien ohne Zahlen, Kiel nicht markiert. Bei der Planetenkarte steht die Legende nur in der KML.
10. Handy: Die Ebenenauswahl verdeckt die Karte und sollte eingeklappt starten.
11. SoFi 2.8.2027: Die Seite nennt „41 % des Durchmessers“, das PDF „29,6 % bedeckt“. Beide Werte nennen. PDF in UTC, Seite in MEZ/MESZ.
12. MoFi 28.8.2026: „bloßes Auge“, Mond aber W 1° bei Dämmerung. Hinweis fehlt.
13. 62 Bedeckungen unter 5° Höhe bzw. bei Sonne über −3° gelten als sichtbar. Mindesthöhe und Dämmerungsgrenze nach Sternhelligkeit.
14. „1 h 51 min bei Dunkelheit“ meint die Zeit zwischen Sonnen- und Planetenuntergang. Abends/morgens fehlt teilweise.
15. Jahresband ohne Skala und Tooltip, am Handy unlesbar. Mond-Definition anders als im PDF.
16. Halbschatten-MoFi 21.2.2027: „leichte Abdunklung … mit bloßem Auge gut erkennbar“ widerspricht sich.
17. Pluto (14,5 mag) „ganze Nacht zu sehen“, Uranus 5,6 mag als „bloßes Auge“.

### Kosmetisch
18. Neumond mit „bloßes Auge“.
19. „STW Kiel“ (auch PDF-Titel).
20. Katalognamen „h02 Sgr“, „A Leo“ usw. ohne Erklärung.
21. EN: Komma in Dateigrößen.
22. Zähler dreimal übereinander, leere Monatsüberschriften bei 0 Treffern.
23. ICS ohne Beschreibung, Richtung und Ort.
24. Handy: Links untereinander.
25. Himmelsansicht: Radiant nicht markiert, am Taghimmel Sterne und Messier sichtbar.
26. Standardliste voller „Mond nahe schwacher Stern“ in 5–8° Höhe.
