"""Alarmregel (himmelsbot.alarm_lohnt): python -m unittest in tools/social/tests"""
import datetime as dt, pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from himmelsbot import alarm_lohnt

J = dt.datetime(2027, 1, 1, 20, 34, tzinfo=dt.timezone.utc)
iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")


def wetter(*wolken, gueltig=6, ab=20):
    return {"gueltig_bis": iso(J + dt.timedelta(hours=gueltig)), "naechte": [{"stunden": [
        {"t": iso(dt.datetime(2027, 1, 1, ab + i, tzinfo=dt.timezone.utc)), "w": w} for i, w in enumerate(wolken)]}]}


KLAR, ZU = [0, 10, 100], [90, 40, 0]


class Alarm(unittest.TestCase):
    def t(self, soll, stufe=2, kp=6.33, kp_max=6.33, w=None):
        self.assertEqual(alarm_lohnt({"stufe": stufe, "kp": kp, "kp_max": kp_max}, w if w is not None else wetter(KLAR, KLAR), J)[0], soll)

    def test_sturm_klar(self): self.t(True)
    def test_grenze(self): self.t(True, kp=5.67, kp_max=5.67); self.t(False, kp=5.33, kp_max=5.33)
    def test_alte_fehlalarme(self): self.t(False, kp=4.0, kp_max=4.0); self.t(False, kp=4.67, kp_max=5.0)
    def test_vorhersage_zaehlt(self): self.t(True, kp=4.0, kp_max=7.0); self.t(True, kp=None, kp_max=7.0)
    def test_schwach(self): self.t(False, stufe=1)
    def test_wolken(self): self.t(False, w=wetter(ZU, ZU))
    def test_reisst_auf(self): self.t(True, w=wetter(ZU, KLAR)); self.t(False, w=wetter(ZU, ZU, KLAR))
    def test_klar_vorbei(self): self.t(False, w=wetter(KLAR, ZU, ZU, ab=19))
    def test_ohne_wetter(self): self.t(False, w={}); self.t(False, w=wetter(KLAR, gueltig=-1)); self.t(False, w=wetter(KLAR, ab=12)); self.t(False, w=wetter(None, None))
    def test_ohne_kp(self): self.t(False, kp=None, kp_max=None)


if __name__ == "__main__":
    unittest.main()
