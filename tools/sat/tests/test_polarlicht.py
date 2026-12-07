"""Tests fuer polarlicht.py (ohne Netz und ohne SPICE): python3 -m unittest discover -s tests -p "test_polarlicht.py" """
import datetime as dt
import sys
import unittest
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import polarlicht as pl  # noqa: E402

KIEL = {"id": "kiel", "lat": 54.3333, "lon": 10.1803}
MITTERNACHT = dt.datetime(2026, 12, 15, 22, 40, tzinfo=dt.timezone.utc)   # magnetische Mitternacht in Kiel


class Geometrie(unittest.TestCase):
    def test_senkrecht(self):
        az, h = pl.az_hoehe(KIEL, KIEL["lat"], KIEL["lon"], 110.0)
        self.assertAlmostEqual(float(h), 90.0, places=3)

    def test_horizontabstand(self):
        # 110 km hoch steht am Horizont, wenn der Fusspunkt etwa 10,6 Grad (1175 km) entfernt ist
        _, h = pl.az_hoehe(KIEL, KIEL["lat"] + 10.6, KIEL["lon"], 110.0)
        self.assertLess(abs(float(h)), 0.3)

    def test_norden(self):
        az, _ = pl.az_hoehe(KIEL, 62.0, KIEL["lon"], 110.0)
        self.assertLess(min(float(az), 360 - float(az)), 0.5)

    def test_pol(self):
        lat, lon = pl.dipolpol(dt.datetime(2025, 1, 1, tzinfo=dt.timezone.utc))
        self.assertAlmostEqual(lat, 80.8, delta=0.1)
        self.assertAlmostEqual(lon, -72.8, delta=0.2)

    def test_mag_hin_und_zurueck(self):
        pol = pl.dipolpol(MITTERNACHT)
        ml, mo = pl.geo_nach_mag(54.0, 10.0, pol)
        la, lo = pl.mag_nach_geo(ml, mo, pol)
        self.assertAlmostEqual(float(la), 54.0, places=6)
        self.assertAlmostEqual(float(lo), 10.0, places=6)


class Eichung(unittest.TestCase):
    """Faustwerte fuer Kiel (README, Abschnitt Polarlicht)."""

    def test_kp5_nichts(self):
        self.assertEqual(pl.stufe(pl.modell(KIEL, 5.0, MITTERNACHT)), 0)

    def test_kp6_knapp(self):
        g = pl.modell(KIEL, 6.0, MITTERNACHT)
        self.assertEqual(pl.stufe(g), 1)
        self.assertLess(g["oben_max"], 10)

    def test_kp7_10_bis_20(self):
        g = pl.modell(KIEL, 7.0, MITTERNACHT)
        self.assertEqual(pl.stufe(g), 2)
        self.assertTrue(5 <= g["unten_max"] <= 12 and 15 <= g["oben_max"] <= 25, g)
        self.assertIn(pl.richtung(g["az_mitte"]), ("N", "NNW", "NW"))

    def test_kp9_zenit(self):
        g = pl.modell(KIEL, 9.0, MITTERNACHT)
        self.assertTrue(g["zenit"] or g["breite"] >= 300)
        self.assertIn("Zenit", pl.beschreibung(g))


class Nacht(unittest.TestCase):
    def stunden(self, tief, mittel):
        t0 = dt.datetime(2026, 12, 15, 17, tzinfo=dt.timezone.utc)
        return [{"t": (t0 + dt.timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M:%SZ"), "fenster": 1,
                 "w": [tief, mittel, 0]} for i in range(12)]

    def reihe(self, kp):
        t0 = dt.datetime(2026, 12, 15, 15, tzinfo=dt.timezone.utc)
        return [{"t": t0 + dt.timedelta(hours=3 * i), "kp": kp, "art": "vorhergesagt"} for i in range(6)]

    def test_ampeln(self):
        z = ZoneInfo("Europe/Berlin")
        self.assertEqual(pl.nacht(KIEL, self.stunden(0, 0), self.reihe(7.33), z)["ampel"], "gruen")
        self.assertEqual(pl.nacht(KIEL, self.stunden(0, 0), self.reihe(6.0), z)["ampel"], "gelb")
        self.assertEqual(pl.nacht(KIEL, self.stunden(90, 0), self.reihe(7.33), z)["ampel"], "rot")
        self.assertEqual(pl.nacht(KIEL, self.stunden(0, 0), self.reihe(3.0), z)["ampel"], "keins")
        self.assertIsNone(pl.nacht(KIEL, self.stunden(0, 0), [], z))

    def test_kp_erhoeht(self):
        r = self.reihe(5.33)
        self.assertEqual(pl.kp_erhoeht(r, dt.datetime(2026, 12, 15, 20, tzinfo=dt.timezone.utc)), 5.33)
        self.assertIsNone(pl.kp_erhoeht(self.reihe(4.0), dt.datetime(2026, 12, 15, 20, tzinfo=dt.timezone.utc)))


class Ovation(unittest.TestCase):
    def test_band_ueber_null_grad(self):
        # Felder auf 63 Grad N von 340 bis 20 Grad O: Bogen ueber Norden, von NW bis NO
        c = [[x, y, 50 if y == 63 and (x >= 340 or x <= 20) else 0] for x in range(360) for y in range(-90, 91)]
        g = pl.ovation(KIEL, {"coordinates": c})
        self.assertIsNotNone(g)
        self.assertGreater(g["az_von"], 270)
        self.assertLess(g["az_bis"], 90)
        self.assertLess(g["breite"], 120)


if __name__ == "__main__":
    unittest.main()
