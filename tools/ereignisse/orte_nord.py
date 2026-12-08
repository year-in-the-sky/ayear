#!/usr/bin/env python3
"""
orte_nord.py <ereignisse_<ort>_<J>.json> <AUSGABE.json> [--sterne data/himmel/sternkatalog.json] [--schritt 5]

Zeiten der ortsabhaengigen Ereignisse mit eigener Seite (make_site.seiten_auswahl: Sonnen- und Mondfinsternisse,
Sternbedeckungen durch den Mond) fuer weitere norddeutsche Orte (make_site.NORD: Hamburg, Bremen, Rostock).
make_site.py liest die Ausgabe (orte_nord_<ort>_<J>.json neben dem Ereigniskatalog) fuer die Tabelle
"Zeiten in Norddeutschland".

Rechnung mit himmel.ephem (NAIF SPICE, DE442; topozentrisch, scheinbar, Refraktion wie himmel.kern), Raster
--schritt Sekunden, danach auf die Sekunde verfeinert:
  Sichtbarkeit nach der Regel von ereignisse.py (REGEL_HOEHE*, regel()), damit die Orte zum Katalog passen:
  Sonnenfinsternis: Abstand Sonne-Mond gegen die Summe der scheinbaren Radien; sichtbar, solange die Sonne
                    (mit Refraktion) mindestens 3 Grad hoch steht. Groesse = bedeckter Anteil des Durchmessers.
  Mondfinsternis:   Kontaktzeiten aus dem Katalog (gelten ueberall); sichtbar, solange der Mond mindestens 5 Grad hoch
                    und die Sonne mindestens 3 Grad unter dem Horizont steht, innerhalb der Kernschattenphase
                    (Halbschattenfinsternis: mittleres Drittel).
  Sternbedeckung:   Stern (sternkatalog.json, Epoche des Katalogs) gegen den topozentrischen Mondrand.
Zur Kontrolle rechnet es dasselbe fuer den Ort des Katalogs und schreibt die Abweichung zum Katalog mit ("kontrolle").
"""
import argparse
import datetime as dt
import json
import math
import pathlib
import re
import sys

import numpy as np

HIER = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))
sys.path.insert(0, str(HIER.parent.parent / "site"))
from himmel import ephem, kern  # noqa: E402
import make_site  # noqa: E402

R_MOND = 1737.4
H_SONNE, H_MOND = 3.0, 5.0                  # ereignisse.py: REGEL_HOEHE_HELL (Sonne), REGEL_HOEHE (Mond bei MoFi)
R_SONNE = 696000.0


def utc(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def txt(t):
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def raster(t0, t1, s):
    n = int((t1 - t0).total_seconds() // s) + 1
    return [t0 + dt.timedelta(seconds=i * s) for i in range(n)]


def hoehe(ziel, ts, ort):
    z = kern.Zeit(ts)
    ra, dec, d = ephem.scheinbar(ziel, z, ort)
    az, h = kern.azalt(ra, dec, z, ort)
    return az, h, ra, dec, d


def sonne_mond(ts, ort):
    """Abstand der Mitten, Radien (Grad), Sonnenhoehe und -azimut"""
    z = kern.Zeit(ts)
    ras, decs, ds = ephem.scheinbar("SONNE", z, ort)
    ram, decm, dm = ephem.scheinbar("MOND", z, ort)
    az, h = kern.azalt(ras, decs, z, ort)
    s = kern.winkelabstand(ras, decs, ram, decm)
    return np.asarray(s), np.degrees(np.arcsin(R_SONNE / ds)), np.degrees(np.arcsin(R_MOND / dm)), az, h


def fein(f, ts, i):
    """Uebergang von f zwischen ts[i-1] und ts[i] auf die Sekunde (f: Liste von Zeiten -> bool-Array)"""
    a, b = ts[i - 1], ts[i]
    tt = raster(a, b, 1)
    w = f(tt)
    j = int(np.argmax(w != w[0])) if (w != w[0]).any() else len(tt) - 1
    return tt[j]


def sofi(e, ort, schritt):
    m = utc(e.get("max_welt") or e["utc"])
    ts = raster(m - dt.timedelta(hours=3.5), m + dt.timedelta(hours=3.5), schritt)
    s, rs, rm, az, h = sonne_mond(ts, ort)
    fin = s < rs + rm
    sicht = fin & (h >= H_SONNE)
    if not sicht.any():
        return {"keine": True}
    idx = np.flatnonzero(sicht)
    i0, i1 = idx[0], idx[-1]

    def f(tt):
        s_, rs_, rm_, _, h_ = sonne_mond(tt, ort)
        return (s_ < rs_ + rm_) & (h_ >= H_SONNE)
    b = fein(f, ts, i0) if i0 > 0 else ts[0]
    en = fein(f, ts, i1 + 1) if i1 + 1 < len(ts) else ts[-1]
    g = np.where(sicht, (rs + rm - s) / (2 * rs), -1)
    k = int(np.argmax(g))
    # auf die Sekunde um das Maximum
    tt = raster(ts[max(0, k - 1)], ts[min(len(ts) - 1, k + 1)], 1)
    s2, rs2, rm2, az2, h2 = sonne_mond(tt, ort)
    g2 = np.where(h2 >= H_SONNE, (rs2 + rm2 - s2) / (2 * rs2), -1)
    k2 = int(np.argmax(g2))
    gr = float(g2[k2])
    # bedeckter Flaechenanteil zweier Kreise
    d, r1, r2 = float(s2[k2]), float(rs2[k2]), float(rm2[k2])
    if d <= abs(r2 - r1):
        fl = 1.0 if r2 >= r1 else (r2 / r1) ** 2
    else:
        a1 = r1 ** 2 * math.acos((d * d + r1 * r1 - r2 * r2) / (2 * d * r1))
        a2 = r2 ** 2 * math.acos((d * d + r2 * r2 - r1 * r1) / (2 * d * r2))
        a3 = 0.5 * math.sqrt(max(0.0, (-d + r1 + r2) * (d + r1 - r2) * (d - r1 + r2) * (d + r1 + r2)))
        fl = (a1 + a2 - a3) / (math.pi * r1 * r1)
    hz = None
    if fin[i1] and i1 + 1 < len(ts) and fin[i1 + 1]:
        hz = "untergang"
    elif i0 > 0 and fin[i0 - 1]:
        hz = "aufgang"
    w = {"beginn": txt(b), "utc": txt(tt[k2]), "ende": txt(en), "groesse": round(gr, 3), "bedeckung": round(fl, 3),
         "hoehe": round(float(h2[k2]), 1), "azimut": round(float(az2[k2]))}
    if hz:
        w["horizont"] = hz
    return w


def mofi(e, ort, schritt):
    halb = "halbschatten" in e["art"] or "penumbral" in e["art"] or not e.get("kern_beginn")
    if halb:
        p1, p4 = utc(e["beginn"]), utc(e["ende"])
        a, b = p1 + (p4 - p1) / 3, p4 - (p4 - p1) / 3
    else:
        a, b = utc(e["kern_beginn"]), utc(e["kern_ende"])
    ts = raster(a, b, schritt)
    if ts[-1] < b:
        ts.append(b)

    def f(tt):
        _, hm, *_ = hoehe("MOND", tt, ort)
        _, hs, *_ = hoehe("SONNE", tt, ort)
        return (hm >= H_MOND) & (hs <= -3.0)
    v = f(ts)
    if not v.any():
        return {"keine": True}
    idx = np.flatnonzero(v)
    i0, i1 = idx[0], idx[-1]
    von = fein(f, ts, i0) if i0 > 0 else ts[0]
    bis = fein(f, ts, i1 + 1) if i1 + 1 < len(ts) else ts[-1]
    az, h, *_ = hoehe("MOND", [von], ort)
    return {"sicht_von": txt(von), "sicht_bis": txt(bis), "hoehe": round(float(h[0]), 1), "azimut": round(float(az[0]))}


def stern(objekt, katalog):
    """RA/Dec (Grad, J2000, Epoche des Katalogs) eines Sterns aus 'Regulus α Leo' bzw. 'Alcyone η Tau'"""
    m = re.search(r"([α-ω]\S*) ([A-Z][a-z]{2})", objekt)
    namen = katalog["namen"]
    hip = next((int(h) for h, n in namen.items() if (m and n[2] == f"{m[1]} {m[2]}")
                or n[0] == objekt.split()[0]), None)
    if hip is None:
        return None
    d, f = katalog["sterne"]["d"], katalog["sterne"]["felder"]
    k = len(f)
    for i in range(0, len(d), k):
        if d[i + f.index("hip")] == hip:
            return d[i + f.index("ra")], d[i + f.index("dec")]
    return None


def bed(e, ort, schritt, katalog):
    st = stern(e["objekt"], katalog)
    if not st:
        return None
    m = utc(e.get("mitte") or e["utc"])
    ts = raster(m - dt.timedelta(minutes=90), m + dt.timedelta(minutes=90), max(1, schritt // 2))
    ep = float(katalog.get("epoche", 2000.0))

    def f(tt):
        z = kern.Zeit(tt)
        ram, decm, dm = ephem.scheinbar("MOND", z, ort)
        rs, ds = kern.sterne_datum(np.array([st[0]]), np.array([st[1]]), 0.0, 0.0, kern.Zeit([tt[len(tt) // 2]]),
                                   epoche=ep)
        sep = kern.winkelabstand(ram, decm, float(np.ravel(rs)[0]), float(np.ravel(ds)[0]))
        return np.asarray(sep) < np.degrees(np.arcsin(R_MOND / dm))
    v = f(ts)
    if not v.any():
        return {"keine": True}
    idx = np.flatnonzero(v)
    b = fein(f, ts, idx[0])
    en = fein(f, ts, idx[-1] + 1)
    az, h, *_ = hoehe("MOND", [b], ort)
    return {"beginn": txt(b), "ende": txt(en), "hoehe": round(float(h[0]), 1), "azimut": round(float(az[0]))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("katalog")
    ap.add_argument("ausgabe")
    ap.add_argument("--sterne", default=str(HIER.parent.parent.parent / "data" / "himmel" / "sternkatalog.json"))
    ap.add_argument("--schritt", type=int, default=5)
    a = ap.parse_args()
    K = json.loads(pathlib.Path(a.katalog).read_text(encoding="utf-8"))
    sterne = json.loads(pathlib.Path(a.sterne).read_text(encoding="utf-8"))
    o = K.get("ort") if isinstance(K.get("ort"), dict) else None
    heim = kern.Ort(o["lat"], o["lon"], o.get("h", 0), o["tz"], o["name"]) if o else None
    orte = [(n["id"], kern.Ort(n["lat"], n["lon"], 0, "Europe/Berlin", n["name"])) for n in make_site.NORD]
    aus, kontrolle = {}, {}
    for e in make_site.seiten_auswahl(K):
        if e["typ"] == "fin" and e["sicht"] == "nein":
            continue
        if e["typ"] == "fin":
            rechne = (lambda ort, e=e: sofi(e, ort, a.schritt)) if e["art"].startswith("sofi") else \
                (lambda ort, e=e: mofi(e, ort, a.schritt))
        elif e["typ"] == "bed" and e.get("koerper") == "MOND":
            rechne = lambda ort, e=e: bed(e, ort, a.schritt, sterne)
        else:
            continue
        w = {i: rechne(ort) for i, ort in orte}
        if any(x is None for x in w.values()):
            print(f"{e['id']}: nicht gerechnet (Stern fehlt im Katalog)", file=sys.stderr)
            continue
        if heim:
            kw = rechne(heim)
            w[o["id"]] = kw                      # Ort des Katalogs, gleiche Rechnung (Tabelle einheitlich)
            kontrolle[e["id"]] = {"gerechnet": kw, "katalog": {k: e.get(k) for k in kw}}
        aus[e["id"]] = w
        print(e["id"], json.dumps(w, ensure_ascii=False), flush=True)
    pathlib.Path(a.ausgabe).write_text(json.dumps({"v": 1, "jahr": K.get("jahr"), "orte": make_site.NORD,
                                                   "quelle": "NAIF SPICE DE442 · ayear orte_nord.py",
                                                   "ereignisse": aus, "kontrolle": kontrolle},
                                                  ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
