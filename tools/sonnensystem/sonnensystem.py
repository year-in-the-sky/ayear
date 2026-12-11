#!/usr/bin/env python3
"""Daten fuer den Sonnensystem-Explorer (/sonnensystem/): alles aus freien Quellen von NASA/JPL, als statische JSON.

    python3 sonnensystem.py <ZIELORDNER> [--nur missionen|koerper] [--schnell]

Schreibt in ZIELORDNER:
  missionen.json  Bahnen laufender Missionen aus JPL Horizons (Vektoren, ekliptikal J2000, au), je Abschnitt um die
                  Sonne oder um einen Planeten (Erde fuer JWST/Euclid/SOHO, Jupiter fuer Juno ab der Ankunft).
                  Die Stuetzpunkte sind so ausgeduennt, dass lineare Interpolation hoechstens 0,4 % (um Planeten 0,8 %) vom Abstand zum
                  Zentrum abweicht.
  koerper.json    Planeten (Keplerelemente mit Raten nach Standish, JPL "Approximate Positions of the Planets",
                  gueltig 1800-2050), grosse Monde (oskulierende Elemente aus Horizons, relativ zum Planeten),
                  Zwergplaneten, ausgewaehlte Asteroiden und Kometen (JPL SBDB) und eine Punktwolke aus
                  Hauptguertel, Jupiter-Trojanern und Kuipergeguertel (JPL SBDB Query API).

Fehlertolerant: schlaegt eine Abfrage fehl oder sind die Daten unplausibel, bleibt der alte Stand dieses Teils aus
der vorhandenen Datei erhalten (sofern da); die uebrigen Teile werden trotzdem neu geschrieben.
Rueckgabe: 0 alles neu, 3 teilweise (alter Stand fuer einzelne Teile), 1 nichts geschrieben.
Nur Standardbibliothek.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

UA = "year-in-the-sky-sonnensystem/1.0 (+https://year-in-the-sky.github.io/sonnensystem/)"
HORIZONS = "https://ssd.jpl.nasa.gov/api/horizons.api"
SBDB = "https://ssd-api.jpl.nasa.gov/sbdb.api"
SBDB_Q = "https://ssd-api.jpl.nasa.gov/sbdb_query.api"
STANDISH = "https://ssd.jpl.nasa.gov/planets/approx_pos.html"
J2000 = 2451545.0
ENDE = "2045-01-01"                         # Zeitregler der Seite bis hierhin (Standish gilt bis 2050)

# Missionen: Horizons-ID, Abschnitte (Zentrum, ab, Schrittweite); "ab" None = ab Beginn der Daten
MISSIONEN = [
    dict(id="jwst", hz="-170", name="James Webb", farbe="#ffd27a", art="teleskop",
         abschnitte=[("399", None, "12 h")],
         de="Das Weltraumteleskop von NASA, ESA und CSA (Start 25. Dezember 2021) beobachtet im Infraroten mit einem "
            "6,5-m-Spiegel. Es umkreist den Lagrange-Punkt L2, rund 1,5 Millionen km von der Erde auf der sonnenabgewandten Seite.",
         en="The NASA/ESA/CSA space telescope (launched 25 December 2021) observes in the infrared with a 6.5 m "
            "mirror. It orbits the Lagrange point L2, about 1.5 million km from Earth on the side facing away from the Sun."),
    dict(id="euclid", hz="-680", name="Euclid", farbe="#b9a6ff", art="teleskop",
         abschnitte=[("399", None, "12 h")],
         de="Das ESA-Teleskop (Start 1. Juli 2023) kartiert Milliarden Galaxien, um Dunkle Materie und Dunkle Energie "
            "zu vermessen. Es kreist wie JWST um L2.",
         en="The ESA telescope (launched 1 July 2023) maps billions of galaxies to measure dark matter and dark "
            "energy. Like JWST it orbits L2."),
    dict(id="soho", hz="-21", name="SOHO", farbe="#ffb36b", art="teleskop",
         abschnitte=[("399", None, "12 h")],
         de="Das Sonnenobservatorium von ESA und NASA (Start 2. Dezember 1995) blickt vom Lagrange-Punkt L1, 1,5 "
            "Millionen km sonnenwärts, ununterbrochen auf die Sonne und hat nebenbei über 5000 Kometen entdeckt.",
         en="The ESA/NASA solar observatory (launched 2 December 1995) watches the Sun without a break from the "
            "Lagrange point L1, 1.5 million km sunward, and has found more than 5000 comets along the way."),
    dict(id="parker", hz="-96", name="Parker Solar Probe", farbe="#ff6b4a", art="sonde",
         abschnitte=[("10", None, "6 h")],
         de="Die NASA-Sonde (Start 12. August 2018) fliegt durch die äußere Sonnenkorona. Im sonnennächsten Punkt "
            "ist sie knapp 7 Millionen km vom Sonnenmittelpunkt entfernt und das schnellste je gebaute Objekt.",
         en="The NASA probe (launched 12 August 2018) flies through the outer solar corona. At its closest it is "
            "just under 7 million km from the centre of the Sun and the fastest object ever built."),
    dict(id="solo", hz="-144", name="Solar Orbiter", farbe="#ffa24a", art="sonde",
         abschnitte=[("10", None, "12 h")],
         de="Die Sonde von ESA und NASA (Start 10. Februar 2020) kommt der Sonne näher als Merkur. Venus-Vorbeiflüge "
            "kippen ihre Bahn immer weiter, damit sie als erste die Pole der Sonne fotografieren kann.",
         en="The ESA/NASA probe (launched 10 February 2020) gets closer to the Sun than Mercury. Venus flybys tilt "
            "its orbit step by step so that it can be the first to photograph the Sun's poles."),
    dict(id="bepi", hz="-121", name="BepiColombo", farbe="#9fd6ff", art="sonde",
         abschnitte=[("10", None, "12 h")],
         de="Die Mission von ESA und JAXA (Start 20. Oktober 2018) bringt zwei Orbiter zum Merkur. Nach sechs "
            "Merkur-Vorbeiflügen erreicht sie den Planeten Ende 2026.",
         en="The ESA/JAXA mission (launched 20 October 2018) carries two orbiters to Mercury. After six Mercury "
            "flybys it reaches the planet in late 2026."),
    dict(id="juno", hz="-61", name="Juno", farbe="#ffcf5c", art="sonde",
         abschnitte=[("10", None, "1 d"), ("599", "2016-06-20", "3 h")],
         de="Die NASA-Sonde (Start 5. August 2011) umkreist Jupiter seit Juli 2016 auf einer langgestreckten Polbahn "
            "und hat auch Ganymed, Europa und Io aus der Nähe besucht.",
         en="The NASA probe (launched 5 August 2011) has orbited Jupiter since July 2016 on a long polar orbit and "
            "has also visited Ganymede, Europa and Io up close."),
    dict(id="clipper", hz="-159", name="Europa Clipper", farbe="#7fe0c4", art="sonde",
         abschnitte=[("10", None, "1 d"), ("599", "2030-04-15", "6 h")],
         de="Die NASA-Sonde (Start 14. Oktober 2024) soll klären, ob der Ozean unter dem Eis des Jupitermonds Europa "
            "lebensfreundlich ist. Sie holt Schwung an Mars (2025) und Erde (Dezember 2026) und erreicht Jupiter 2030.",
         en="The NASA probe (launched 14 October 2024) will find out whether the ocean beneath the ice of Jupiter's "
            "moon Europa could support life. It gains speed at Mars (2025) and Earth (December 2026) and reaches "
            "Jupiter in 2030."),
    dict(id="juice", hz="-28", name="JUICE", farbe="#6fb7ff", art="sonde",
         abschnitte=[("10", None, "1 d")],
         de="Der Jupiter Icy Moons Explorer der ESA (Start 14. April 2023) erreicht Jupiter 2031 und soll später als "
            "erste Sonde einen fremden Mond umkreisen, Ganymed.",
         en="ESA's Jupiter Icy Moons Explorer (launched 14 April 2023) reaches Jupiter in 2031 and will later become "
            "the first probe to orbit another planet's moon, Ganymede."),
    dict(id="psyche", hz="-255", name="Psyche", farbe="#d0a0ff", art="sonde",
         abschnitte=[("10", None, "1 d")],
         de="Die NASA-Sonde (Start 13. Oktober 2023) fliegt zum metallreichen Asteroiden (16) Psyche, vielleicht der "
            "Kern eines zerbrochenen Kleinplaneten. Ankunft 2029.",
         en="The NASA probe (launched 13 October 2023) is heading for the metal-rich asteroid (16) Psyche, perhaps "
            "the core of a shattered planetesimal. Arrival 2029."),
    dict(id="lucy", hz="-49", name="Lucy", farbe="#ffe08a", art="sonde",
         abschnitte=[("10", None, "1 d")],
         de="Die NASA-Sonde (Start 16. Oktober 2021) besucht so viele Asteroiden wie keine vor ihr, vor allem "
            "Jupiter-Trojaner, die Jupiter auf seiner Bahn vorauseilen und folgen. Letztes Ziel 2033: Patroclus und Menoetius.",
         en="The NASA probe (launched 16 October 2021) visits more asteroids than any before, above all Jupiter "
            "Trojans that lead and trail Jupiter in its orbit. Final target in 2033: Patroclus and Menoetius."),
    dict(id="hera", hz="-91", name="Hera", farbe="#ff9ad5", art="sonde",
         abschnitte=[("10", None, "1 d")],
         de="Die ESA-Sonde (Start 7. Oktober 2024) besucht den Doppelasteroiden Didymos und Dimorphos, um den "
            "Einschlag der NASA-Sonde DART von 2022 zu vermessen: ein Test der Asteroidenabwehr.",
         en="The ESA probe (launched 7 October 2024) visits the binary asteroid Didymos and Dimorphos to survey the "
            "2022 impact of NASA's DART probe: a test of planetary defence."),
    dict(id="apex", hz="-64", name="OSIRIS-APEX", farbe="#a8e06a", art="sonde",
         abschnitte=[("10", None, "1 d")],
         de="Die frühere OSIRIS-REx (Start 8. September 2016) brachte 2023 Proben vom Asteroiden Bennu zur Erde. Jetzt "
            "fliegt sie zu Apophis, der am 13. April 2029 sehr nah an der Erde vorbeizieht.",
         en="Formerly OSIRIS-REx (launched 8 September 2016), it returned samples of asteroid Bennu to Earth in 2023. "
            "Now it is heading for Apophis, which passes very close to Earth on 13 April 2029."),
    dict(id="nh", hz="-98", name="New Horizons", farbe="#c9d3ff", art="sonde",
         abschnitte=[("10", None, "2 d")],
         de="Die NASA-Sonde (Start 19. Januar 2006) flog 2015 an Pluto und 2019 an Arrokoth vorbei, dem fernsten je "
            "besuchten Objekt, und fliegt weiter durch den Kuipergürtel.",
         en="The NASA probe (launched 19 January 2006) flew past Pluto in 2015 and Arrokoth in 2019, the most "
            "distant object ever visited, and keeps flying through the Kuiper belt."),
    dict(id="voyager1", hz="-31", name="Voyager 1", farbe="#e8e8e8", art="sonde",
         abschnitte=[("10", None, "2 d")],
         de="Die NASA-Sonde (Start 5. September 1977) besuchte Jupiter und Saturn, ist seit 2012 im interstellaren "
            "Raum und das fernste von Menschen gebaute Objekt.",
         en="The NASA probe (launched 5 September 1977) visited Jupiter and Saturn, has been in interstellar space "
            "since 2012 and is the most distant human-made object."),
    dict(id="voyager2", hz="-32", name="Voyager 2", farbe="#d6d6d6", art="sonde",
         abschnitte=[("10", None, "2 d")],
         de="Die NASA-Sonde (Start 20. August 1977) ist bis heute die einzige, die Uranus (1986) und Neptun (1989) "
            "besucht hat. Seit 2018 ist sie im interstellaren Raum.",
         en="The NASA probe (launched 20 August 1977) is still the only one to have visited Uranus (1986) and "
            "Neptune (1989). It has been in interstellar space since 2018."),
]

# grosse Monde: Horizons-ID, Planet (NAIF), Name de/en, Radius km
MONDE = [
    ("301", "399", "Mond", "Moon", 1737.4),
    ("401", "499", "Phobos", "Phobos", 11.1), ("402", "499", "Deimos", "Deimos", 6.2),
    ("501", "599", "Io", "Io", 1821.6), ("502", "599", "Europa", "Europa", 1560.8),
    ("503", "599", "Ganymed", "Ganymede", 2634.1), ("504", "599", "Kallisto", "Callisto", 2410.3),
    ("601", "699", "Mimas", "Mimas", 198.2), ("602", "699", "Enceladus", "Enceladus", 252.1),
    ("603", "699", "Tethys", "Tethys", 531.1), ("604", "699", "Dione", "Dione", 561.4),
    ("605", "699", "Rhea", "Rhea", 763.8), ("606", "699", "Titan", "Titan", 2574.7),
    ("608", "699", "Iapetus", "Iapetus", 734.5),
    ("701", "799", "Ariel", "Ariel", 578.9), ("702", "799", "Umbriel", "Umbriel", 584.7),
    ("703", "799", "Titania", "Titania", 788.4), ("704", "799", "Oberon", "Oberon", 761.4),
    ("705", "799", "Miranda", "Miranda", 235.8),
    ("801", "899", "Triton", "Triton", 1353.4),
    ("901", "999", "Charon", "Charon", 606.0),
]

# Kleinkoerper aus SBDB: Suchbegriff, Art, Name de, Name en, Notiz de/en (kurz)
KLEIN = [
    ("134340", "zwerg", "Pluto", "Pluto", "Zwergplanet, 2015 von New Horizons besucht.", "Dwarf planet, visited by New Horizons in 2015."),
    ("1", "zwerg", "Ceres", "Ceres", "Größtes Objekt im Asteroidengürtel, Zwergplanet; 2015–2018 von Dawn umkreist.", "Largest object in the asteroid belt, a dwarf planet; orbited by Dawn 2015–2018."),
    ("136199", "zwerg", "Eris", "Eris", "Zwergplanet, fast so groß wie Pluto; ihre Entdeckung 2005 führte zur neuen Planetendefinition.", "Dwarf planet almost as large as Pluto; its discovery in 2005 led to the new definition of a planet."),
    ("136108", "zwerg", "Haumea", "Haumea", "Rasch rotierender, eiförmiger Zwergplanet mit Ring.", "Fast-spinning, egg-shaped dwarf planet with a ring."),
    ("136472", "zwerg", "Makemake", "Makemake", "Zwergplanet im Kuipergürtel.", "Dwarf planet in the Kuiper belt."),
    ("225088", "zwerg", "Gonggong", "Gonggong", "Großes Objekt jenseits von Neptun.", "Large object beyond Neptune."),
    ("50000", "zwerg", "Quaoar", "Quaoar", "Kuipergürtel-Objekt mit Ring weit außerhalb der Roche-Grenze.", "Kuiper belt object with a ring far outside its Roche limit."),
    ("90377", "zwerg", "Sedna", "Sedna", "Extrem langgestreckte Bahn, Umlauf etwa 11 000 Jahre.", "Extremely elongated orbit, period about 11,000 years."),
    ("4", "asteroid", "Vesta", "Vesta", "Zweitgrößter Asteroid, 2011–2012 von Dawn umkreist.", "Second-largest asteroid, orbited by Dawn 2011–2012."),
    ("2", "asteroid", "Pallas", "Pallas", "Großer Asteroid mit stark geneigter Bahn.", "Large asteroid with a steeply inclined orbit."),
    ("16", "asteroid", "Psyche", "Psyche", "Metallreicher Asteroid, Ziel der Sonde Psyche (Ankunft 2029).", "Metal-rich asteroid, target of the Psyche probe (arrival 2029)."),
    ("433", "asteroid", "Eros", "Eros", "Erdnaher Asteroid; 2001 landete NEAR Shoemaker auf ihm.", "Near-Earth asteroid; NEAR Shoemaker landed on it in 2001."),
    ("3200", "asteroid", "Phaethon", "Phaethon", "Ursprung der Geminiden: sein Staub erzeugt jedes Jahr Mitte Dezember den reichsten Meteorstrom.", "Parent of the Geminids: its dust produces the richest meteor shower every mid-December."),
    ("101955", "asteroid", "Bennu", "Bennu", "Von OSIRIS-REx besucht; Proben 2023 zur Erde gebracht.", "Visited by OSIRIS-REx; samples returned to Earth in 2023."),
    ("162173", "asteroid", "Ryugu", "Ryugu", "Von Hayabusa2 besucht; Proben 2020 zur Erde gebracht.", "Visited by Hayabusa2; samples returned to Earth in 2020."),
    ("99942", "asteroid", "Apophis", "Apophis", "Zieht am 13. April 2029 in rund 32 000 km Abstand an der Erde vorbei.", "Passes Earth at about 32,000 km on 13 April 2029."),
    ("65803", "asteroid", "Didymos", "Didymos", "Doppelasteroid; DART traf 2022 den Mond Dimorphos, Hera sieht nach.", "Binary asteroid; DART hit its moon Dimorphos in 2022, Hera follows up."),
    ("617", "asteroid", "Patroclus", "Patroclus", "Doppelter Jupiter-Trojaner, letztes Ziel von Lucy (2033).", "Binary Jupiter Trojan, Lucy's final target (2033)."),
    ("3548", "asteroid", "Eurybates", "Eurybates", "Jupiter-Trojaner, Lucy-Vorbeiflug 2027.", "Jupiter Trojan, Lucy flyby in 2027."),
    ("486958", "asteroid", "Arrokoth", "Arrokoth", "Doppelkörper im Kuipergürtel, 2019 von New Horizons besucht.", "Contact binary in the Kuiper belt, visited by New Horizons in 2019."),
    ("1P", "komet", "1P/Halley", "1P/Halley", "Der berühmteste Komet, alle 75–76 Jahre; nächste Sonnennähe 2061. Ursprung der Orioniden und Eta-Aquariiden.", "The most famous comet, every 75–76 years; next perihelion 2061. Parent of the Orionids and Eta Aquariids."),
    ("2P", "komet", "2P/Encke", "2P/Encke", "Kürzeste bekannte Umlaufzeit eines großen Kometen, 3,3 Jahre; Ursprung der Tauriden.", "Shortest known period of a major comet, 3.3 years; parent of the Taurids."),
    ("67P", "komet", "67P/Tschurjumow-Gerassimenko", "67P/Churyumov–Gerasimenko", "Von Rosetta umkreist, 2014 landete Philae.", "Orbited by Rosetta; Philae landed in 2014."),
    ("109P", "komet", "109P/Swift-Tuttle", "109P/Swift–Tuttle", "Ursprung der Perseiden im August.", "Parent of the Perseids in August."),
    ("55P", "komet", "55P/Tempel-Tuttle", "55P/Tempel–Tuttle", "Ursprung der Leoniden im November.", "Parent of the Leonids in November."),
    ("21P", "komet", "21P/Giacobini-Zinner", "21P/Giacobini–Zinner", "Ursprung der Draconiden im Oktober.", "Parent of the Draconids in October."),
    ("12P", "komet", "12P/Pons-Brooks", "12P/Pons–Brooks", "Mit bloßem Auge sichtbar im Frühjahr 2024, Umlauf 71 Jahre.", "Naked-eye comet in spring 2024, period 71 years."),
    ("C/2023 A3", "komet", "C/2023 A3 (Tsuchinshan-ATLAS)", "C/2023 A3 (Tsuchinshan–ATLAS)", "Heller Komet im Oktober 2024.", "Bright comet in October 2024."),
    ("3I", "komet", "3I/ATLAS", "3I/ATLAS", "Dritter bekannter interstellarer Besucher (2025), auf hyperbolischer Bahn.", "Third known interstellar visitor (2025), on a hyperbolic orbit."),
]


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def hole(url: str, params: dict | None = None, versuche: int = 3, zeit_s: int = 120) -> str:
    if params:
        url += "?" + urllib.parse.urlencode(params)
    fehler = None
    for i in range(versuche):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=zeit_s) as r:
                return r.read().decode("utf-8")
        except Exception as e:  # noqa: BLE001
            fehler = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"{url[:120]}: {fehler}")


def horizons(params: dict) -> str:
    p = {"format": "json", "OBJ_DATA": "NO", "MAKE_EPHEM": "YES", "CSV_FORMAT": "YES", "REF_PLANE": "ECLIPTIC",
         "REF_SYSTEM": "ICRF", "OUT_UNITS": "AU-D"}
    p.update({k: (f"'{v}'" if k in ("COMMAND", "CENTER", "START_TIME", "STOP_TIME", "STEP_SIZE", "TLIST") else v)
              for k, v in params.items()})
    d = json.loads(hole(HORIZONS, p))
    if "error" in d:
        raise RuntimeError(d["error"][:300])
    return d["result"]


MON = {m: i + 1 for i, m in enumerate(("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"))}


def hz_datum(s: str) -> dt.datetime:
    m = re.match(r"(\d{4})-([A-Z]{3})-(\d\d) (\d\d):(\d\d)", s)
    return dt.datetime(int(m[1]), MON[m[2]], int(m[3]), int(m[4]), int(m[5]))


def vektoren(cmd: str, zentrum: str, start: str, stop: str, schritt: str) -> list[tuple]:
    """(jd, x, y, z) ekliptikal J2000 in au; Start/Ende werden auf die Datenabdeckung gekuerzt"""
    for _ in range(3):
        try:
            res = horizons({"COMMAND": cmd, "EPHEM_TYPE": "VECTORS", "CENTER": f"500@{zentrum}",
                            "START_TIME": start, "STOP_TIME": stop, "STEP_SIZE": schritt, "VEC_TABLE": "1"})
            break
        except RuntimeError as e:
            t = str(e)
            m = re.search(r"prior to A\.D\. (\d{4}-[A-Z]{3}-\d\d \d\d:\d\d)", t)
            n = re.search(r"after A\.D\. (\d{4}-[A-Z]{3}-\d\d \d\d:\d\d)", t)
            if m:
                start = (hz_datum(m[1]) + dt.timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M")
            elif n:
                stop = (hz_datum(n[1]) - dt.timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M")
            else:
                raise
    else:
        raise RuntimeError(f"{cmd}: Zeitraum nicht abzugrenzen")
    a, b = res.find("$$SOE"), res.find("$$EOE")
    if a < 0 or b < 0:
        raise RuntimeError(f"{cmd}: keine Daten ($$SOE fehlt)")
    zeilen = []
    for z in res[a + 5:b].strip().splitlines():
        f = [x.strip() for x in z.split(",")]
        zeilen.append((float(f[0]), float(f[2]), float(f[3]), float(f[4])))
    return zeilen


def ausduennen(pkt: list[tuple], rel: float = 4e-3, absolut: float = 2e-7) -> list[tuple]:
    """Ramer-Douglas-Peucker in der Zeit: behaelt Punkte, ohne die lineare Interpolation zu weit abweicht"""
    n = len(pkt)
    if n < 3:
        return pkt
    behalten = [False] * n
    behalten[0] = behalten[-1] = True
    stapel = [(0, n - 1)]
    while stapel:
        i, j = stapel.pop()
        if j - i < 2:
            continue
        ti, tj = pkt[i][0], pkt[j][0]
        schlimm, k_max = 0.0, -1
        for k in range(i + 1, j):
            f = (pkt[k][0] - ti) / (tj - ti)
            dx = pkt[k][1] - (pkt[i][1] + f * (pkt[j][1] - pkt[i][1]))
            dy = pkt[k][2] - (pkt[i][2] + f * (pkt[j][2] - pkt[i][2]))
            dz = pkt[k][3] - (pkt[i][3] + f * (pkt[j][3] - pkt[i][3]))
            r = math.sqrt(pkt[k][1] ** 2 + pkt[k][2] ** 2 + pkt[k][3] ** 2)
            fehler = math.sqrt(dx * dx + dy * dy + dz * dz) / max(absolut, rel * r)
            if fehler > schlimm:
                schlimm, k_max = fehler, k
        if schlimm > 1:
            behalten[k_max] = True
            stapel += [(i, k_max), (k_max, j)]
    return [p for p, b in zip(pkt, behalten) if b]


GRENZE = {"10": 250.0, "399": 0.05, "599": 0.3, "199": 0.05}     # plausibler Hoechstabstand vom Zentrum, au


def mission(m: dict) -> dict:
    abschnitte = []
    grenzen = [a[1] for a in m["abschnitte"][1:]] + [None]
    for (zentrum, ab, schritt), bis in zip(m["abschnitte"], grenzen):
        pkt = vektoren(m["hz"], zentrum, ab or "1977-01-01", bis or ENDE, schritt)
        if len(pkt) < 10:
            raise RuntimeError(f"{m['id']}: nur {len(pkt)} Punkte")
        for p in pkt:
            r = math.sqrt(p[1] ** 2 + p[2] ** 2 + p[3] ** 2)
            if not math.isfinite(r) or r > GRENZE.get(zentrum, 250.0):
                raise RuntimeError(f"{m['id']}: unplausibler Abstand {r:.4g} au um {zentrum}")
        roh = len(pkt)
        pkt = ausduennen(pkt, rel=4e-3 if zentrum == "10" else 8e-3)
        stellen = 7 if zentrum != "10" else 6
        abschnitte.append({"zentrum": int(zentrum),
                           "t": [round(p[0] - J2000, 3) for p in pkt],
                           "p": [round(v, stellen) for p in pkt for v in p[1:]]})
        log(f"  {m['name']} um {zentrum}: {roh} -> {len(pkt)} Punkte")
    a = {k: m[k] for k in ("id", "name", "farbe", "art", "de", "en")}
    a.update(hz=m["hz"], abschnitte=abschnitte)
    return a


def standish() -> list[dict]:
    """Tabelle 1 (1800-2050) aus https://ssd.jpl.nasa.gov/planets/approx_pos.html"""
    s = html.unescape(hole(STANDISH))
    i = s.find("Table 1")
    pre = s[s.find("<pre>", i) + 5:s.find("</pre>", i)]
    zeilen = [z for z in pre.splitlines() if re.match(r"^\s*(Mercury|Venus|EM Bary|Mars|Jupiter|Saturn|Uranus|Neptune|-?\d)", z)
              and not z.strip().startswith("---")]
    namen = {"Mercury": "199", "Venus": "299", "EM Bary": "3", "Mars": "499", "Jupiter": "599", "Saturn": "699",
             "Uranus": "799", "Neptune": "899"}
    planeten = []
    k = 0
    while k < len(zeilen) - 1:
        m = re.match(r"^\s*(Mercury|Venus|EM Bary|Mars|Jupiter|Saturn|Uranus|Neptune)\s+(.*)$", zeilen[k])
        if m:
            werte = [float(x) for x in m[2].split()]
            raten = [float(x) for x in zeilen[k + 1].split()]
            if len(werte) != 6 or len(raten) != 6:
                raise RuntimeError(f"Standish: Zeile {m[1]} unvollstaendig")
            planeten.append({"id": namen[m[1]], "el": werte, "rate": raten})
            k += 2
        else:
            k += 1
    if len(planeten) != 8 or not 5.1 < planeten[4]["el"][0] < 5.3:
        raise RuntimeError(f"Standish: {len(planeten)} Planeten gelesen, unplausibel")
    return planeten


def elemente(cmd: str, zentrum: str, jd: float) -> dict:
    res = horizons({"COMMAND": cmd, "EPHEM_TYPE": "ELEMENTS", "CENTER": f"500@{zentrum}", "TLIST": f"{jd}",
                    "TP_TYPE": "ABSOLUTE"})
    a, b = res.find("$$SOE"), res.find("$$EOE")
    f = [x.strip() for x in res[a + 5:b].strip().splitlines()[0].split(",")]
    # JDTDB, Kalender, EC, QR, IN, OM, W, Tp, N, MA, TA, A, AD, PR
    e = dict(e=float(f[2]), q=float(f[3]), i=float(f[4]), om=float(f[5]), w=float(f[6]), n=float(f[8]),
             ma=float(f[9]), a=float(f[11]), epoche=round(float(f[0]) - J2000, 4))
    if not (0 <= e["e"] < 1 and 0 < e["a"] < 0.2):
        raise RuntimeError(f"{cmd}: unplausible Elemente {e}")
    return e


def sbdb(s: str) -> dict:
    d = json.loads(hole(SBDB, {"sstr": s, "phys-par": "1"}))
    if "orbit" not in d:
        raise RuntimeError(f"SBDB {s}: {str(d)[:200]}")
    el = {x["name"]: x["value"] for x in d["orbit"]["elements"]}
    phys = {x["name"]: x["value"] for x in d.get("phys_par", [])}
    e = float(el["e"])
    r = dict(e=e, q=float(el["q"]), i=float(el["i"]), om=float(el["om"]), w=float(el["w"]),
             tp=round(float(el["tp"]) - J2000, 5), epoche=round(float(d["orbit"]["epoch"]) - J2000, 1),
             name=d["object"]["fullname"].strip())
    if el.get("a") and e < 1:
        r["a"] = float(el["a"])
    if phys.get("diameter"):
        r["radius"] = round(float(phys["diameter"]) / 2, 1)
    if not (0 <= e < 10 and 0 < r["q"] < 200):
        raise RuntimeError(f"SBDB {s}: unplausibel {r}")
    return r


def wolke(art: str, cdata: str, limit: int) -> dict:
    """Punktwolke: Elemente kompakt, mittlere Anomalie auf eine gemeinsame Epoche gerechnet"""
    p = {"fields": "a,e,i,om,w,ma,epoch,H", "sb-cdata": cdata, "limit": str(limit)}
    if art in ("TJN", "TNO", "MBA"):
        p["sb-class"] = art
    d = json.loads(hole(SBDB_Q, p, zeit_s=300))
    epoche = None
    werte = []
    for a, e, i, om, w, ma, ep, h in d["data"]:
        try:
            a, e, i, om, w, ma, ep = map(float, (a, e, i, om, w, ma, ep))
        except (TypeError, ValueError):
            continue
        if not (0 < a < 200 and 0 <= e < 0.99):
            continue
        epoche = epoche or ep
        n = 0.9856076686 / a ** 1.5                       # Grad/Tag
        ma = (ma + n * (epoche - ep)) % 360
        werte += [round(a, 4), round(e, 4), round(i, 2), round(om, 2), round(w, 2), round(ma, 2)]
    if len(werte) < 6 * 50:
        raise RuntimeError(f"Wolke {art}: nur {len(werte) // 6} Objekte")
    log(f"  Wolke {art}: {len(werte) // 6} Objekte")
    return {"art": art, "epoche": round(epoche - J2000, 1), "el": werte}


def koerper(alt: dict) -> tuple[dict, bool]:
    ganz = True
    jd = round(dt.datetime.now(dt.timezone.utc).timestamp() / 86400 + 2440587.5) + 0.5

    def teil(name, f, *args):
        nonlocal ganz
        try:
            return f(*args)
        except Exception as e:  # noqa: BLE001
            ganz = False
            log(f"WARNUNG {name}: {e}; alter Stand bleibt")
            return None

    out = {"planeten": teil("Standish", standish) or alt.get("planeten")}
    alte_monde = {m["id"]: m for m in alt.get("monde", [])}
    out["monde"] = []
    for mid, planet, de, en, radius in MONDE:
        el = teil(f"Mond {de}", elemente, mid, planet, jd)
        if el:
            out["monde"].append(dict(id=mid, planet=int(planet), de=de, en=en, radius=radius, **el))
        elif mid in alte_monde:
            out["monde"].append(alte_monde[mid])
        time.sleep(0.3)
    alte_klein = {k["s"]: k for k in alt.get("klein", [])}
    out["klein"] = []
    for s, art, de, en, nde, nen in KLEIN:
        el = teil(f"SBDB {s}", sbdb, s)
        if el:
            out["klein"].append(dict(s=s, art=art, de=de, en=en, notiz_de=nde, notiz_en=nen, **el))
        elif s in alte_klein:
            out["klein"].append(alte_klein[s])
        time.sleep(0.3)
    alte_w = {w["art"]: w for w in alt.get("wolken", [])}
    out["wolken"] = []
    for art, cdata, limit in (("MBA", '{"AND":["H|LT|12.6"]}', 6000), ("TJN", '{"AND":["H|LT|12.5"]}', 1500),
                              ("TNO", '{"AND":["H|LT|7.2"]}', 2000)):
        w = teil(f"Wolke {art}", wolke, art, cdata, limit) or alte_w.get(art)
        if w:
            out["wolken"].append(w)
    return out, ganz


def schreibe(p: Path, d: dict):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    tmp.replace(p)


def lies(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ziel")
    ap.add_argument("--nur", choices=("missionen", "koerper"))
    a = ap.parse_args()
    ziel = Path(a.ziel)
    ziel.mkdir(parents=True, exist_ok=True)
    jetzt = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    ergebnisse = []
    if a.nur != "koerper":
        alt = {m["id"]: m for m in lies(ziel / "missionen.json").get("missionen", [])}
        neu, ganz = [], True
        for m in MISSIONEN:
            try:
                neu.append(mission(m))
            except Exception as e:  # noqa: BLE001
                ganz = False
                log(f"WARNUNG {m['name']}: {e}; alter Stand bleibt" if m["id"] in alt else f"WARNUNG {m['name']}: {e}; fehlt")
                if m["id"] in alt:
                    neu.append(alt[m["id"]])
            time.sleep(0.5)
        if len(neu) >= len(MISSIONEN) // 2:
            schreibe(ziel / "missionen.json", {"v": 1, "erzeugt": jetzt, "ende": ENDE, "quelle": "NASA/JPL Horizons",
                                               "missionen": neu})
            ergebnisse.append(ganz)
        else:
            log("FEHLER: zu wenige Missionen, missionen.json nicht geschrieben")
            ergebnisse.append(None)
    if a.nur != "missionen":
        out, ganz = koerper(lies(ziel / "koerper.json"))
        if out.get("planeten") and len(out["monde"]) >= 10 and len(out["klein"]) >= 10:
            schreibe(ziel / "koerper.json", {"v": 1, "erzeugt": jetzt, "quelle": "NASA/JPL (Standish, Horizons, SBDB)",
                                             **out})
            ergebnisse.append(ganz)
        else:
            log("FEHLER: Koerperdaten unvollstaendig, koerper.json nicht geschrieben")
            ergebnisse.append(None)
    if all(e is None for e in ergebnisse):
        return 1
    return 0 if all(ergebnisse) else 3


if __name__ == "__main__":
    sys.exit(main())
