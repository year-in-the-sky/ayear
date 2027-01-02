"""Asteroiden-Post: nie doppelt, Ausfaelle je Plattform getrennt (alles gestellt, kein Netz)"""
import datetime as dt, json, os, pathlib, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import himmelsbot as h

JETZT = dt.datetime.now(dt.timezone.utc)
iso = lambda std: (JETZT + dt.timedelta(hours=std)).strftime("%Y-%m-%dT%H:%M:%SZ")


def a(des, std=-20, ld=.4, pm=1):
    return {"des": des, "name": des, "t": iso(std), "pm": pm, "km": ld * 384400, "ld": ld, "v": 9, "d": [5.4, 12], "erst": None}


class Post(unittest.TestCase):
    def setUp(self):
        self.o = tempfile.TemporaryDirectory(); self.stand = os.path.join(self.o.name, "stand.json"); self.raus = []

    def lauf(self, vorbei, kommt=(), fehler=None, probe=False, pfs=("mastodon", "bluesky", "x")):
        q = os.path.join(self.o.name, "a.json")
        json.dump({"v": 1, "erzeugt": iso(0), "vorbei": vorbei, "kommt": list(kommt)}, open(q, "w"))
        def poster(pf):
            def f(text, *r):
                if fehler and pf in fehler:
                    raise fehler[pf]
                self.raus.append((pf, text)); return "ok"
            return f
        with mock.patch.multiple(h, AST_URL=pathlib.Path(q).as_uri(), ast_bild=lambda *r: {"pfad": "x", "alt": "y"}, poste_x=poster("x"),
                                 sonder_mastodon=poster("mastodon"), sonder_bluesky=poster("bluesky")), \
                mock.patch.dict(os.environ, AST_STAND=self.stand), mock.patch("builtins.print"):
            try:
                h.asteroiden_post(pfs, ("de", "en"), probe, self.o.name)
            except SystemExit as f:
                return str(f)

    def morgen(self):
        s = json.load(open(self.stand))
        for v in s.values(): v["tag"] = "2000-01-01"
        json.dump(s, open(self.stand, "w"))

    def test_einmal(self):
        self.lauf([a("A")]); self.lauf([a("A")]); self.assertEqual(len(self.raus), 6)
        self.morgen(); self.lauf([a("A")]); self.assertEqual(len(self.raus), 6)
        self.lauf([a("A"), a("B")]); self.assertEqual(len(self.raus), 12)

    def test_auswahl(self):
        self.lauf([a("ALT", -200), a("UNSICHER", pm=900), a("OHNE", pm=None)], [a("FERN", 5, 2), a("SPAET", 40)]); self.assertEqual(self.raus, [])
        self.lauf([], [a("BALD", 5)]); self.assertIn("fliegt", self.raus[0][1])

    def test_bluesky_faellt_aus(self):
        self.assertIn("bluesky", self.lauf([a("A")], fehler={"bluesky": SystemExit("weg")}))
        self.assertEqual({p for p, _ in self.raus}, {"mastodon", "x"})
        self.lauf([a("A")]); self.assertEqual([p for p, _ in self.raus].count("bluesky"), 2); self.assertEqual(len(self.raus), 6)

    def test_x_unklar_nie_wieder(self):
        self.lauf([a("A")], fehler={"x": h.XFehler("?", h.X_UNKLAR)}, pfs=("x",)); self.morgen(); self.lauf([a("A")], pfs=("x",)); self.assertEqual(self.raus, [])

    def test_x_abbruch_nie_wieder(self):
        with self.assertRaises(KeyboardInterrupt):
            self.lauf([a("A")], fehler={"x": KeyboardInterrupt()}, pfs=("x",))
        self.morgen(); self.lauf([a("A")], pfs=("x",)); self.assertEqual([t for _, t in self.raus if "am" in t.split()], [])

    def test_x_sicher_nicht_gepostet(self):
        self.lauf([a("A")], fehler={"x": h.XFehler("429", h.X_SPAETER)}, pfs=("x",)); self.lauf([a("A")], pfs=("x",)); self.assertEqual(self.raus, [])
        self.morgen(); self.lauf([a("A")], pfs=("x",)); self.assertEqual(len(self.raus), 2)

    def test_probe_ohne_spur(self):
        self.lauf([a("A")], probe=True); self.assertFalse(os.path.exists(self.stand))

    def test_viele(self):
        l = [a(f"2026 X{i}") for i in range(6)]; self.lauf(l, pfs=("x",)); self.morgen(); self.lauf(l, pfs=("x",))
        de = " ".join(t for _, t in self.raus[::2]); self.assertTrue(all(x["des"] in de for x in l)); self.assertTrue(all(len(t) <= 280 for _, t in self.raus))


if __name__ == "__main__":
    unittest.main()
