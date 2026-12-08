# Sonne: Tagesarchiv und Prüfung

Die Seite `/sonne/` (site/sonne.js, sonne_ephem.js, sonne.css, `make_site.sonnenseite`) läuft ganz im Browser:
SDO/HMI-Bild direkt von sdo.gsfc.nasa.gov (`<image>` in SVG, kein CORS nötig), NOAA-Gruppen von
services.swpc.noaa.gov (CORS `*`), P/B0/L0 nach Meeus. Ohne eigenes Archiv zeigt sie für die letzte Rotation die
256-px-Bilder von 00:00 UTC direkt bei SDO.

## Prüfung der Ephemeride

    python vergleich_sunpy.py      # braucht node, sunpy, astropy

Stand 8.12.2026, 200 Zeitpunkte 2026–2040 für Kiel: P 0,006°, B0 0,006°, L0 0,065° (Meeus gegen SunPy systematisch
+0,05°, im 1024er-Bild 0,4 px), Höhe 0,009°, Azimut 0,019°, q 0,012°, Carrington-Rotation immer gleich.
Lage im Bild: NOAA-Gruppen über ihre Carrington-Länge (westlich der Mitte = L − L0) passen auf das SDO-Bild;
die Spalte `location` von SWPC gilt für eine andere Uhrzeit und wird nur in der Tabelle gezeigt.

## Tagesarchiv (offen: Wyse)

`archiv.py <Pages-Klon>/sonne/archiv --commit` holt je Tag ein Bild von 00:00 UTC (384 px, ~10 KB), die
NOAA-Relativzahl und SILSO-EISN und schreibt `index.json`. sonne.js nimmt das Archiv, sobald dessen neuester Tag
höchstens zwei Tage alt ist; sonst wieder SDO direkt. Gedacht für den Wyse, im Satelliten-Container oder einem
eigenen kleinen Container, einmal am Tag gegen 01:30 UTC (oder alle 30 min, schreibt nur bei Änderung).
Braucht Pillow und Schreibzugang zum Pages-Repo wie der Satelliten-Container.

Alternative (nur Vorschlag, nicht angelegt): ein GitHub-Actions-Workflow im Pages-Repo mit `schedule: cron "30 1 * * *"`,
`pip install pillow`, `python archiv.py sonne/archiv --commit` mit `contents: write`. Actions sind Thomas' Sache.

## Zeitraffer (seit 8.12.2026)

Abschnitt `#sonne-film` in sonne.js (`film()`, `spuren()`): Daumenkino aus SDO-Browsebildern
`browse/JJJJ/MM/TT/JJJJMMTT_hhmmss_512_HMIIF.jpg`, alle 6 h (7 oder 14 Tage) bzw. 12 h (27 Tage), höchstens 56 Bilder,
etwa 4 MB; Laden erst, wenn der Abschnitt sichtbar wird. Geprüfte Alternativen: Helioviewer-API sendet kein CORS,
die SDO-Filme `latest_*.mp4` decken nur 48 h ab. NOAA-Gruppen wandern über die zeitlich nächste Tagesmeldung
(Carrington-Länge) mit. Sobald das Wyse-Archiv läuft, könnte der Zeitraffer auf eigene Bilder umgestellt werden.
