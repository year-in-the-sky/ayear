"""SPICE (TLE -> getelm -> SPK Typ 10 -> spkpos ITRF93) gegen Skyfield und gegen die veroeffentlichten Spuren."""
import json, math, sys
from pathlib import Path
import numpy as np
import spiceypy as sp
from sgp4 import omm
from sgp4.api import Satrec
from sgp4.exporter import export_tle
from skyfield.api import load, EarthSatellite, wgs84

H = Path(__file__).parent
for k in ("naif0012.tls", "geophysical.ker", "earth_hp.bpc", "pck00011.tpc", "de440s.bsp"):
    sp.furnsh(str(H / k))
LAT, LON, HM = 54.3333, 10.1803, 20.0
RE, F = 6378.137, 1 / 298.257223563
STATION = sp.georec(math.radians(LON), math.radians(LAT), HM / 1000, RE, F)
LA, LO = math.radians(LAT), math.radians(LON)
OST = np.array([-math.sin(LO), math.cos(LO), 0])
NORD = np.array([-math.sin(LA) * math.cos(LO), -math.sin(LA) * math.sin(LO), math.cos(LA)])
OBEN = np.array([math.cos(LA) * math.cos(LO), math.cos(LA) * math.sin(LO), math.sin(LA)])
GEOPHS = [sp.bodvcd(399, n, 1)[1][0] for n in ("J2", "J3", "J4", "KE", "QO", "SO", "ER", "AE")]


def pruefsumme(z):
    return str(sum(int(c) if c.isdigit() else (1 if c == "-" else 0) for c in z[:68]) % 10)


def tle_aus_omm(o):
    s = Satrec()
    omm.initialize(s, o)
    l1, l2 = export_tle(s)
    nr = "99999"                      # sechsstellige NORAD-Nummern passen nicht ins TLE; fuer SGP4 egal
    l1 = l1[:2] + nr + l1[7:]; l2 = l2[:2] + nr + l2[7:]
    return l1[:68] + pruefsumme(l1), l2[:68] + pruefsumme(l2)


def azalt(v):
    d = v - STATION
    e, n, u = d @ OST, d @ NORD, d @ OBEN
    return math.degrees(math.atan2(e, n)) % 360, math.degrees(math.atan2(u, math.hypot(e, n)))


def winkel(a1, h1, a2, h2):
    a1, h1, a2, h2 = map(math.radians, (a1, h1, a2, h2))
    c = math.sin(h1) * math.sin(h2) + math.cos(h1) * math.cos(h2) * math.cos(a1 - a2)
    return math.degrees(math.acos(max(-1, min(1, c))))


bahnen = json.loads((H / "bahnen.json").read_text(encoding="utf-8"))["satelliten"]
spuren = json.loads((H / "spuren.json").read_text(encoding="utf-8"))["spuren"]
ts = load.timescale()
kiel = wgs84.latlon(LAT, LON, elevation_m=HM)
spk = H / "vergleich.bsp"
if spk.exists():
    spk.unlink()
h = sp.spkopn(str(spk), "vergleich", 0)
ids = {}
for i, b in enumerate(bahnen):
    l1, l2 = tle_aus_omm(b["omm"])
    ep, el = sp.getelm(1957, [l1, l2])
    body = -900000 - i
    # Typ 10 braucht zwei Elementsaetze; der zweite ist derselbe Satz, eine Minute spaeter gestempelt
    # Bereich: Epoche -2 d bis +12 d
    el2 = np.concatenate([el, el])
    sp.spkw10(h, body, 399, "J2000", ep - 2 * 86400, ep + 12 * 86400, "TLE", GEOPHS, 1, el, [ep])
    ids[b["norad"]] = (body, b, l1, l2)
sp.spkcls(h)
sp.furnsh(str(spk))

zeilen, alle_sky, alle_pub, alle_km = [], [], [], []
for eid, s in spuren.items():
    norad = int(eid.split("-")[1])
    if norad not in ids:
        continue
    body, b, l1, l2 = ids[norad]
    sat = EarthSatellite.from_omm(ts, b["omm"])
    t0 = sp.str2et(s["t0"].replace("Z", ""))
    d_sky, d_pub, d_km = [], [], []
    for p in s["p"]:
        et = t0 + p[0]
        v, _ = sp.spkpos(str(body), et, "ITRF93", "NONE", "399")
        a_sp, h_sp = azalt(np.array(v))
        utc = sp.et2utc(et, "ISOC", 3)
        t = ts.utc(int(utc[:4]), int(utc[5:7]), int(utc[8:10]), int(utc[11:13]), int(utc[14:16]), float(utc[17:]))
        alt, az, _ = (sat - kiel).at(t).altaz()
        d_sky.append(winkel(a_sp, h_sp, az.degrees, alt.degrees))
        d_pub.append(winkel(a_sp, h_sp, p[1] / 10, p[2] / 10))
        x_sf = sat.at(t).frame_xyz(__import__("skyfield.framelib", fromlist=["itrs"]).itrs).km
        d_km.append(float(np.linalg.norm(np.array(v) - x_sf)))
    alter = (t0 - sp.str2et(b["omm"]["EPOCH"])) / 86400
    zeilen.append((b["name"], eid, round(alter, 2), max(d_sky), max(d_pub), max(d_km)))
    alle_sky += d_sky; alle_pub += d_pub; alle_km += d_km


def kz(x):
    x = np.array(x)
    return f"Median {np.median(x):.4f}, 95 % {np.percentile(x, 95):.4f}, Max {x.max():.4f}"


print(f"Spuren verglichen: {len(zeilen)}, Punkte: {len(alle_sky)}")
print("SPICE gegen Skyfield (Grad):        ", kz(alle_sky))
print("SPICE gegen Skyfield (km, ITRF):    ", kz(alle_km))
print("SPICE gegen veroeffentlichte Spur (Grad, Spur auf 0,1 Grad gerundet):", kz(alle_pub))
je = {}
for n, eid, alter, ms, mp, mk in zeilen:
    je.setdefault(n, []).append((alter, ms, mk))
print("\nje Satellit: Anzahl Spuren, max. Abweichung SPICE-Skyfield in Grad und km, Alter der Elemente in Tagen")
for n, w in sorted(je.items()):
    print(f"  {n:14s} {len(w):3d}  {max(x[1] for x in w):.4f} Grad  {max(x[2] for x in w):.3f} km  Alter {min(x[0] for x in w):.1f}-{max(x[0] for x in w):.1f} d")
json.dump({"zeilen": zeilen}, open(H / "vergleich.json", "w"), indent=1)
