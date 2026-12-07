# SGP4 mit Skyfield gegen NAIF SPICE (SPK Typ 10)

Stand 7.12.2026, Lauf 2026-12-07T03:15:00Z, Ort Kiel. Skript: `spice_vergleich.py`
(spiceypy mit CSPICE N0067, Skyfield 1.55, sgp4 2.27).

Weg wie früher mit mkspk: OMM von CelesTrak als TLE geschrieben (sechsstellige NORAD-Nummern durch 99999
ersetzt, für SGP4 ohne Bedeutung), `getelm`, `spkw10` (Typ 10, Konstanten aus `geophysical.ker`),
`spkpos` in ITRF93 mit `earth_latest_high_prec.bpc`, Azimut/Höhe über WGS84.

| Vergleich | Median | 95 % | Max |
|---|---|---|---|
| SPICE gegen Skyfield, Winkel am Himmel | 0,0016° | 0,0044° | 0,0056° |
| SPICE gegen Skyfield, Ort im ITRF | 54 m | 67 m | 80 m |
| SPICE gegen veröffentlichte Spur (auf 0,1° gerundet) | 0,038° | 0,060° | 0,080° |

150 Spuren, 8274 Punkte, ISS, BlueWalker 3 und BlueBird 1–13, Alter der Elemente 0,8–10,7 Tage.
Die gleichbleibenden ~60 m sind Rahmenunterschiede (Skyfield ohne Polbewegung), keine Bahnrechnung.
Das ist weit unter der Unsicherheit der Bahnelemente selbst (einige km nach wenigen Tagen).

Ergebnis: Beide Wege rechnen dasselbe. Seit 7.12.2026 rechnet `sat.py` mit SPICE (Entscheidung Thomas);
Skyfield wird nur noch von diesem Vergleichsskript benutzt. Alte und neue Fassung von `sat.py` liefern mit den
festen Testdaten und mit dem Lauf vom 7.12.2026 dieselben Ereignisse (175 von 175 IDs gleich).
