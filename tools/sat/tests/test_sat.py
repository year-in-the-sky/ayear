"""Tests fuer sat.py.

Reine Rechenhilfen laufen ueberall mit numpy. Die Gesamtrechnung braucht spiceypy und die SPICE-Kernels (naif0012.tls, geophysical.ker,
earth_latest_high_prec.bpc, de440s.bsp); sie laeuft mit festen Bahndaten vom 6.12.2026 (tests/daten/omm) offline.
Ordner der Kernels: SAT_EPH (Standard /daten/eph).

    python3 -m unittest discover -s tests -v
"""
import datetime as dt
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))
import numpy as np  # noqa: E402
import sat  # noqa: E402

EPH = Path(os.environ.get("SAT_EPH", "/daten/eph"))
KIEL = (54.3333, 10.1803)


class Geometrie(unittest.TestCase):
    def test_ecef_hin_und_zurueck(self):
        for lat, lon in ((54.3333, 10.1803), (-33.87, 151.21), (0.0, -170.0), (89.0, 45.0)):
            la, lo = sat.ecef_zu_geo(*sat.geo_zu_ecef(lat, lon))
            self.assertAlmostEqual(float(la), lat, places=7)
            self.assertAlmostEqual(float(lo), lon, places=7)

    def test_abstand_und_zielpunkt(self):
        # Kiel - Hamburg etwa 88 km
        self.assertAlmostEqual(float(sat.abstand_km(*KIEL, 53.5503, 9.9930)), 87.6, delta=1.0)
        la, lo = sat.ziel_punkt(*KIEL, 90.0, 50.0)
        self.assertAlmostEqual(float(sat.abstand_km(*KIEL, la, lo)), 50.0, places=3)
        self.assertAlmostEqual(sat.richtung_grad(*KIEL, la, lo), 90.0, delta=0.5)

    def test_strahl_trifft_fusspunkt(self):
        # Koerper senkrecht ueber Kiel, Satellit dazwischen: Strahl trifft Kiel
        oben = sat.geo_zu_ecef(*KIEL, 384000.0)
        s = sat.geo_zu_ecef(*KIEL, 500.0)
        g, treffer = sat.strahl_boden(s[:, None], oben[:, None])
        self.assertTrue(treffer[0])
        la, lo = sat.ecef_zu_geo(*g[:, 0])
        self.assertLess(float(sat.abstand_km(*KIEL, la, lo)), 0.01)
        # Strahl, der an der Erde vorbeigeht
        g, treffer = sat.strahl_boden(np.array([[7000.0], [0.0], [0.0]]), np.array([[7000.0], [-400000.0], [0.0]]))
        self.assertFalse(treffer[0])

    def test_helligkeit(self):
        self.assertAlmostEqual(float(sat.helligkeit(-1.8, 1000.0, math.pi / 2)), -1.8, places=6)
        self.assertAlmostEqual(float(sat.helligkeit(0.0, 500.0, math.pi / 2)), 5 * math.log10(0.5), places=6)
        self.assertLess(float(sat.helligkeit(0.0, 1000.0, 0.3)), 0.0)        # fast voll beleuchtet: heller
        self.assertTrue(math.isnan(float(sat.helligkeit(0.0, 1000.0, math.pi))))  # Rueckseite: unsichtbar


class Kleinkram(unittest.TestCase):
    def test_namen(self):
        self.assertEqual(sat.schoener_name("SPACEMOBILE-006"), "BlueBird 6")
        self.assertEqual(sat.schoener_name("BLUEWALKER-3"), "BlueWalker 3")
        self.assertEqual(sat.nummer("SPACEMOBILE-013"), 13)
        self.assertIsNone(sat.nummer("HST"))
        self.assertEqual(sat.richtung_de(100.0), "O")
        self.assertEqual(sat.richtung_de(350.0), "N")

    def test_haufen(self):
        m = 1 / 1440.0
        kompakt = [(10 + i * m, 10 + (i + 3) * m) for i in range(6)]           # 6 Ueberfluege in 5 min
        verteilt = [(11 + i * 4 * m, 11 + (i * 4 + 3) * m) for i in range(6)]  # 6 Ueberfluege in 20 min
        einzeln = [(12.0, 12.0 + 3 * m)]
        h = sat.haufen_bilden(kompakt + verteilt + einzeln, 30.0, 5, 10.0)
        self.assertEqual(len(h), 1)
        self.assertEqual(len(h[0]), 6)
        self.assertAlmostEqual(h[0][0][0], 10.0)

    def test_orte(self):
        with tempfile.TemporaryDirectory() as tmp:
            konfig = json.loads((HIER.parent / "konfig.json").read_text(encoding="utf-8"))
            orte = sat.lade_orte(konfig, Path(tmp), HIER / "daten" / "orte_test.json", offline=True)
            self.assertEqual([o["id"] for o in orte], ["kiel", "hamburg"])
            self.assertEqual([o["standard"] for o in orte], [True, False])
            # ohne Liste: Kiel aus der Konfiguration
            orte = sat.lade_orte(konfig, Path(tmp), None, offline=True)
            self.assertEqual(orte[0]["id"], "kiel")


@unittest.skipUnless((EPH / "de440s.bsp").exists(), "de440s.bsp fehlt (SAT_EPH)")
class Gesamtrechnung(unittest.TestCase):
    """Feste Bahndaten vom 6.12.2026, Rechenzeitpunkt 6.12.2026 12:16 UTC, Kiel und Hamburg."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        aus = Path(cls.tmp.name) / "aus"
        rc = sat.main(["--aus", str(aus), "--daten", str(HIER / "daten"), "--eph", str(EPH),
                       "--orte", str(HIER / "daten" / "orte_test.json"),
                       "--jetzt", "2026-12-06T12:16:00Z", "--offline"])
        assert rc == 0
        cls.aus = aus
        cls.kiel = json.loads((aus / "kiel" / "satelliten.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def ereignisse(self, art, name=None):
        return [e for e in self.kiel["ereignisse"] if e["art"] == art and (name is None or e["sat"]["name"] == name)]

    def test_iss_gegen_heavens_above(self):
        # Heavens-Above, Kiel 54.3333/10.1803, 20 m; Zeiten UTC (Tabelle in MEZ minus 1 h)
        ha = [("2026-12-11T06:28:58", 14, -0.5), ("2026-12-13T06:27:52", 24, -1.3), ("2026-12-14T05:40:10", 18, -1.0),
              ("2026-12-15T04:52:48", 13, -0.8), ("2026-12-15T06:27:27", 37, -2.3)]
        iss = self.ereignisse("ueberflug", "ISS")
        for beginn, hoehe, mag in ha:
            t = dt.datetime.fromisoformat(beginn + "+00:00")
            nah = min(iss, key=lambda e: abs(dt.datetime.fromisoformat(e["zeiten"]["beginn"].replace("Z", "+00:00")) - t))
            d = abs(dt.datetime.fromisoformat(nah["zeiten"]["beginn"].replace("Z", "+00:00")) - t).total_seconds()
            self.assertLess(d, 5, beginn)
            self.assertAlmostEqual(nah["max"]["hoehe"], hoehe, delta=1.0, msg=beginn)
            self.assertAlmostEqual(nah["mag"], mag, delta=1.0, msg=beginn)

    def test_erdschatten(self):
        # Abendliche BlueBird-Ueberfluege im Dezember enden im Erdschatten
        ue = self.ereignisse("ueberflug")
        self.assertTrue(any(e["schatten"] == "eintritt" for e in ue))
        gruende = {"horizont", "schatten", "daemmerung"}
        for e in ue:
            self.assertIn(e["beginn_grund"], gruende)
            self.assertIn(e["ende_grund"], gruende)
            if e["schatten"] == "eintritt":
                self.assertEqual(e["ende_grund"], "schatten")
            if e["ende_grund"] == "horizont":
                self.assertLess(e["ende"]["hoehe"], 11.0)
            if e["beginn_grund"] == "horizont":
                self.assertLess(e["beginn"]["hoehe"], 11.0)
        # Ein Teil der Ueberfluege beginnt oder endet nicht am Horizont (Daemmerung oder Schatten)
        self.assertTrue(any(e["beginn_grund"] != "horizont" or e["ende_grund"] != "horizont" for e in ue))
        u = json.loads((self.aus / "kiel" / "ueberfluege.json").read_text(encoding="utf-8"))
        self.assertTrue(all("ende_grund" in x for x in u["ueberfluege"]))

    def test_transits(self):
        tr = {(e["sat"]["norad"], e["art"]): e for e in self.kiel["ereignisse"] if e["art"].startswith("transit_")}
        e = tr[(100242, "transit_sonne")]                      # BlueBird 11 vor der Sonne, 7.12.2026
        t = dt.datetime.fromisoformat(e["zeiten"]["max"].replace("Z", "+00:00"))
        self.assertLessEqual(abs((t - dt.datetime(2026, 12, 7, 11, 58, 53, 800000, dt.timezone.utc)).total_seconds()), 1.0)
        self.assertTrue(e["ort_im_streifen"])
        self.assertLess(e["abstand_ort_km"], 10)
        self.assertTrue(20 < e["breite_km"] < 80)
        self.assertTrue(1.0 < e["dauer_s"] < 4.0)
        self.assertEqual(e["sicherheit"], "gut")
        e = tr[(61049, "transit_sonne")]                       # BlueBird 4, 11.12.2026, ueber Kiel, vorlaeufig
        self.assertTrue(e["ort_im_streifen"])
        self.assertEqual(e["sicherheit"], "vorlaeufig")
        self.assertIn((69591, "transit_mond"), tr)             # BlueBird 10 vor dem Mond, 6.12.2026
        for e in tr.values():
            self.assertLessEqual(e["abstand_ort_km"], 100.0)
        gj = json.loads((self.aus / "kiel" / "transits.geojson").read_text(encoding="utf-8"))
        ids = {f["properties"]["id"] for f in gj["features"]}
        self.assertTrue({e["id"] for e in tr.values() if e["karte"]} <= ids)

    def test_begegnung_iss_venus(self):
        b = [e for e in self.ereignisse("begegnung", "ISS") if e["ziel"]["id"] == "venus"]
        self.assertTrue(any(e["zeiten"]["max"].startswith("2026-12-15T04:55") and e["abstand_grad"] < 1 for e in b))
        for e in self.ereignisse("begegnung"):
            self.assertLessEqual(e["mag"], self.kiel["schwellen"]["mag_liste"])

    def test_ueberfluege_format(self):
        u = json.loads((self.aus / "kiel" / "ueberfluege.json").read_text(encoding="utf-8"))
        self.assertEqual(u["erzeugt"], "2026-12-06T12:16:00Z")
        self.assertEqual(u["gueltig_bis"], "2026-12-09T12:16:00Z")
        for x in u["ueberfluege"]:
            for k in ("name", "max", "mag", "hoehe_max", "von", "bis"):
                self.assertIn(k, x)
            self.assertTrue(x["max"].endswith("Z"))
        self.assertEqual(sorted(u["ueberfluege"], key=lambda x: x["beginn"]), u["ueberfluege"])

    def test_spuren(self):
        sp = json.loads((self.aus / "kiel" / "spuren.json").read_text(encoding="utf-8"))["spuren"]
        ue = self.ereignisse("ueberflug")
        self.assertEqual({e["id"] for e in ue}, set(sp))
        for e in ue:
            s = sp[e["id"]]
            t = [p[0] for p in s["p"]]
            self.assertEqual(t, sorted(t))
            self.assertTrue(all(b - a <= 10.05 for a, b in zip(t, t[1:])))
            self.assertIn(s["von"], ("horizont", "schatten"))
            self.assertIn(s["bis"], ("horizont", "schatten"))
            self.assertTrue(all(p[2] >= 0 for p in s["p"]))
            # Beginn, hoechster Punkt und Ende des sichtbaren Teils liegen auf der Spur
            t0 = dt.datetime.fromisoformat(s["t0"].replace("Z", "+00:00"))
            for k in ("beginn", "max", "ende"):
                tk = dt.datetime.fromisoformat(e["zeiten"][k].replace("Z", "+00:00"))
                p = min(s["p"], key=lambda q: abs(q[0] - (tk - t0).total_seconds()))
                self.assertLessEqual(abs(p[0] - (tk - t0).total_seconds()), 1.0, k)
                self.assertAlmostEqual(p[2] / 10, e[k]["hoehe"], delta=0.11)
            if e["schatten"] == "eintritt":
                self.assertEqual(s["bis"], "schatten")

    def test_mehrere_orte(self):
        hh = json.loads((self.aus / "hamburg" / "satelliten.json").read_text(encoding="utf-8"))
        self.assertEqual(hh["ort"]["id"], "hamburg")
        self.assertNotEqual([e["zeiten"]["max"] for e in hh["ereignisse"]][:5],
                            [e["zeiten"]["max"] for e in self.kiel["ereignisse"]][:5])
        idx = json.loads((self.aus / "orte.json").read_text(encoding="utf-8"))
        self.assertEqual([o["id"] for o in idx["orte"]], ["kiel", "hamburg"])
        bahnen = json.loads((self.aus / "bahnen.json").read_text(encoding="utf-8"))
        self.assertEqual({b["norad"] for b in bahnen["satelliten"]}, {25544, 61049, 69591, 100242})
        self.assertIn("MEAN_MOTION", bahnen["satelliten"][0]["omm"])


if __name__ == "__main__":
    unittest.main()
