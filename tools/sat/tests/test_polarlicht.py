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


def mag_mitternacht(ort):
    pol = pl.dipolpol(MITTERNACHT)
    _, ml = pl.geo_nach_mag(ort["lat"], ort["lon"], pol)
    t0 = dt.datetime(2026, 12, 15, 0, tzinfo=dt.timezone.utc)
    ts = [t0 + dt.timedelta(minutes=10 * i) for i in range(144)]
    return min(ts, key=lambda t: min(float(pl.mlt(ml, t, pol)), 24 - float(pl.mlt(ml, t, pol))))


class FerneOrte(unittest.TestCase):
    """CGM statt Dipol (seit 7.12.2026): Werte aus AACGM-v2 2.7.1 und bekannte Faustregeln."""
    CALGARY = {"id": "calgary", "lat": 51.0447, "lon": -114.0719}
    REYKJAVIK = {"id": "reykjavik", "lat": 64.1355, "lon": -21.8954}
    MADRID = {"id": "madrid", "lat": 40.42, "lon": -3.70}
    TROMSOE = {"id": "tromsoe", "lat": 69.65, "lon": 18.96}

    def test_cgm_raster(self):
        for o, soll in ((KIEL, 50.91), (self.CALGARY, 57.66), (self.REYKJAVIK, 64.16)):
            self.assertAlmostEqual(float(pl.cgm_breite(o["lat"], o["lon"])), soll, delta=0.3)

    def test_kiel_wie_geeicht(self):
        # die Umrechnung der Tabelle haelt Kiel an der Eichung
        self.assertEqual(pl.umrechnen(KIEL), pl.KP_TABELLE)

    def test_calgary_frueher_als_kiel(self):
        # Calgary liegt magnetisch 7 Grad noerdlicher als Kiel, obwohl geographisch 3 Grad suedlicher
        g = pl.modell(self.CALGARY, 6.0, mag_mitternacht(self.CALGARY))
        self.assertEqual(pl.stufe(g), 2)
        self.assertEqual(pl.stufe(pl.modell(self.CALGARY, 4.0, mag_mitternacht(self.CALGARY))), 1)

    def test_reykjavik_schon_bei_kp4(self):
        g = pl.modell(self.REYKJAVIK, 4.0, mag_mitternacht(self.REYKJAVIK))
        self.assertEqual(pl.stufe(g), 2)
        self.assertGreater(g["oben_max"], 40)

    def test_madrid_kp9_tief_im_norden(self):
        g = pl.modell(self.MADRID, 9.0, mag_mitternacht(self.MADRID))
        self.assertEqual(pl.stufe(g), 1)
        self.assertLess(g["oben_max"], 10)

    def test_tromsoe_auch_bei_kp9(self):
        # bei starkem Sturm wird das Oval breiter; Tromsoe liegt dann nicht suedlich, sondern im Band
        self.assertEqual(pl.stufe(pl.modell(self.TROMSOE, 9.0, mag_mitternacht(self.TROMSOE))), 2)

    def test_suedlicht(self):
        hobart = {"id": "hobart", "lat": -42.88, "lon": 147.33}
        g = pl.modell(hobart, 7.0, mag_mitternacht(hobart))
        self.assertEqual(pl.stufe(g), 2)
        self.assertIn(pl.richtung(g["az_mitte"]), ("S", "SSO", "SSW", "SO", "SW"))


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

    def test_reykjavik_ruhiges_feld(self):
        # Kp 3 ist in Kiel nichts, in Reykjavik schon eine Polarlichtnacht
        z = ZoneInfo("Atlantic/Reykjavik")
        rey = {"id": "reykjavik", "lat": 64.1355, "lon": -21.8954}
        self.assertEqual(pl.nacht(KIEL, self.stunden(0, 0), self.reihe(3.0), ZoneInfo("Europe/Berlin"))["ampel"], "keins")
        self.assertIn(pl.nacht(rey, self.stunden(0, 0), self.reihe(3.0), z)["ampel"], ("gruen", "gelb"))

    def test_jetzt_je_ort(self):
        # OVATION fuer Reykjavik schon bei Kp 3 (Nacht), fuer Kiel erst ab Kp 5
        rey = {"id": "reykjavik", "lat": 64.1355, "lon": -21.8954}
        t = dt.datetime(2026, 12, 15, 23, tzinfo=dt.timezone.utc)
        ov = {"Forecast Time": "2026-12-15T23:30:00Z", "Observation Time": "2026-12-15T23:00:00Z", "coordinates": []}
        aus = pl.jetzt_teil([KIEL, rey], self.reihe(3.0), t, ov=ov, wind={})
        self.assertIsNone(aus["kiel"])
        self.assertIsNotNone(aus["reykjavik"])
        aus = pl.jetzt_teil([KIEL, rey], self.reihe(5.33), t, ov=ov, wind={})
        self.assertIsNotNone(aus["kiel"])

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
