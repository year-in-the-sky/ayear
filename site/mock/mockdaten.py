"""Erzeugt mockdaten.js aus WEB_KIELSTW_2027.json: Naechte (Dunkelstunden, Mond), Phasen, Apsiden.
Aufruf: python mockdaten.py <WEB_KIELSTW_2027.json> <ausgabe.js>"""
import json, sys, datetime as dt


class Berlin(dt.tzinfo):
    """MEZ/MESZ nach EU-Regel (letzter Sonntag Maerz/Oktober, 01:00 UTC); unter Windows fehlt tzdata"""
    @staticmethod
    def _grenzen(j):
        def letzter_so(m):
            x = dt.datetime(j, m, 31)
            return x - dt.timedelta(days=(x.weekday() + 1) % 7)
        return letzter_so(3).replace(hour=1), letzter_so(10).replace(hour=1)

    def utcoffset(self, x):
        return dt.timedelta(hours=1) + self.dst(x)

    def dst(self, x):
        a, b = self._grenzen(x.year)
        u = x.replace(tzinfo=None) - dt.timedelta(hours=1)   # Naeherung fuer Ortszeit -> UTC
        return dt.timedelta(hours=1) if a <= u < b else dt.timedelta(0)

    def fromutc(self, x):
        a, b = self._grenzen(x.year)
        u = x.replace(tzinfo=None)
        return (x + dt.timedelta(hours=2 if a <= u < b else 1)).replace(tzinfo=self)


d = json.load(open(sys.argv[1], encoding="utf-8"))
T0 = dt.datetime(2027, 1, 1, tzinfo=dt.timezone.utc)
BER = Berlin()
t = lambda m: T0 + dt.timedelta(minutes=m)
s18 = d["sonne"]["hm18"]
auf18, ab18 = sorted(s18["auf"]), sorted(s18.get("ab", s18.get("unter", [])))
mauf, munt = sorted(d["mond"]["auf"]), sorted(d["mond"]["unter"])
ab_ = d["mond"]["abend"]

def mond_oben(m):
    """Mond ueber dem Horizont zur Minute m: letztes Ereignis vor m ist ein Aufgang"""
    a = max((x for x in mauf if x <= m), default=None)
    u = max((x for x in munt if x <= m), default=None)
    if a is None:
        return False
    return u is None or a > u

naechte = []
for i in range(365):
    abend = dt.datetime(2027, 1, 1, 12, tzinfo=BER) + dt.timedelta(days=i)
    m0 = (abend.astimezone(dt.timezone.utc) - T0).total_seconds() / 60
    m1 = m0 + 1440
    beg = next((x for x in ab18 if m0 <= x < m1), None)
    end = next((x for x in auf18 if beg is not None and beg < x < m1), None)
    dunkel = 0
    if beg is not None and end is not None:
        dunkel = sum(1 for m in range(int(beg), int(end), 10) if not mond_oben(m)) * 10 / 60
    k = int(round((m0 + 540 - ab_["t0"]) / ab_["dt"]))   # Beleuchtung am Abend (ca. 21 Uhr)
    f = ab_["f"][k] if 0 <= k < len(ab_["f"]) else None
    mu = next((x for x in munt if m0 + 360 <= x < m1), None)
    ma = next((x for x in mauf if m0 + 360 <= x < m1), None)
    hh = lambda m: t(m).astimezone(BER).strftime("%H:%M") if m is not None else None
    naechte.append(dict(datum=abend.strftime("%Y-%m-%d"), dunkel=round(dunkel, 1),
                        beg=hh(beg), end=hh(end), mond=f, mauf=hh(ma), munter=hh(mu)))

ph = [dict(typ=p[0], zeit=t(p[1]).astimezone(BER).isoformat(timespec="minutes"), durchm=p[2])
      for p in d["mond"]["phasen"] if 0 <= p[1] < 525600]
aps = [dict(typ=a[0], zeit=t(a[1]).astimezone(BER).isoformat(timespec="minutes"), km=a[2])
       for a in d["mond"]["apsiden"] if 0 <= a[1] < 525600]
out = dict(naechte=naechte, phasen=ph, apsiden=aps,
           supermond=t(d["mond"]["super"]).astimezone(BER).isoformat(timespec="minutes"))
open(sys.argv[2], "w", encoding="utf-8", newline="\n").write(
    "const MOCK = " + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n")
print(len(naechte), "Naechte,", len(ph), "Phasen,", len(aps), "Apsiden; Beispiel:", naechte[60], ph[:2])
