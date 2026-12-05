# star-charter (wird ersetzt)

**Dieser Ordner fliegt raus.** star-charter erzeugt derzeit die Aufsuchkarten für Kometen und Kleinplaneten, die
Himmelsansichten bei Finsternissen und liefert die Kataloge für die Sternliste der Bedeckungen
(`tools/occult/stars_prepare.py`). Das wird durch eigene, schlichte Karten mit matplotlib aus Hipparcos und Tycho-2
ersetzt. Danach werden diese Patches, das SPICE-Backend und die Build-Skripte entfernt.

Grund: großer Aufwand (eigener Windows-Build mit Patches, rund 2,8 GB Kataloge, Grenzen wie höchstens 1020
Pfeil-Zeilen je Karte) bei wenig Kontrolle über Beschriftung, Überlappungen und Sprache (DE/EN).

Bis dahin ist der Ordner noch in Gebrauch; siehe `README.md` im Hauptordner.

*This folder will be removed: finder charts, eclipse sky views and the occultation star list will be produced with
simple matplotlib charts from Hipparcos and Tycho-2 instead of star-charter.*
