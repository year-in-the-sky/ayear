#!/usr/bin/env python3
"""
kataloge_bauen.py <QUELLE> <ZIEL>  [--tycho-vmax 12.5]

Einmalig: Sternkataloge, Sternbildlinien, -grenzen und Namen in kompakte eigene Dateien unter <ZIEL>
(ueblich: $AYEAR/data/himmel) aufbereiten. <QUELLE> ist ein Ordner mit den Originaldateien (ueblich
$AYEAR/data/himmel/quellen; alle frei, Herkunft und Lizenz in README.md):

  stars/tycho1/hip_main.dat.gz                 Hipparcos (I/239, CDS), Position J1991.25, Eigenbewegung, V, B-V
  stars/tycho2/tyc2.dat.NN.gz                  Tycho-2 (I/259, CDS), mittlere Position J2000, BT, VT
  stars/bayerAndFlamsteed/catalog.dat          Kostjuk-Kreuzindex (IV/27A, CDS): Bayer/Flamsteed zu HIP
  stars/brightStars/starNames_iau.txt          IAU-WGSN-Eigennamen zu HIP
  constellations/downloads/boundaries.dat      Sternbildgrenzen (VI/49, CDS, bound_20: J2000, interpoliert)
  constellations/d3-celestial/                 constellations.json (Namen, Beschriftungsort) und
                                               constellations.lines.json (Figuren) aus d3-celestial,
                                               (c) 2015 Olaf Frohn, BSD-3-Clause (LICENSE liegt daneben)

Ergebnis in <ZIEL>:
  sterne_hip.npz    hip, ra, dec [Grad, ICRS, Epoche J2000], pmra (mas/a, mit cos dec), pmdec, v, bv
  sterne_tyc2.npz   Tycho-2 ohne HIP-Nummer bis --tycho-vmax, nach dec sortiert: ra, dec (Epoche J2000), pmra,
                    pmdec, v, bv (float32), tyc1, tyc2, tyc3
  sternnamen.json   {hip: [eigenname, bayer, flamsteed]}
  sternbilder.json  {ABK: {lat, de, en, orte: [[ra_grad, dec], ...]}}
  linien.json       {ABK: [[hip, hip, ...], ...]}
  grenzen.json      {ABK: [[[ra_grad, dec], ...], ...]}   geschlossene Linienzuege, J2000
"""
import argparse
import gzip
import json
import pathlib
import re
import unicodedata

import numpy as np

# Deutsche Namen der 88 Sternbilder (Serpens in zwei Teilen wie in VI/49); englisch gelten die lateinischen Namen
DEUTSCH = {
    "AND": "Andromeda", "ANT": "Luftpumpe", "APS": "Paradiesvogel", "AQR": "Wassermann", "AQL": "Adler",
    "ARA": "Altar", "ARI": "Widder", "AUR": "Fuhrmann", "BOO": "Bärenhüter", "CAE": "Grabstichel",
    "CAM": "Giraffe", "CNC": "Krebs", "CVN": "Jagdhunde", "CMA": "Großer Hund", "CMI": "Kleiner Hund",
    "CAP": "Steinbock", "CAR": "Kiel des Schiffs", "CAS": "Kassiopeia", "CEN": "Zentaur", "CEP": "Kepheus",
    "CET": "Walfisch", "CHA": "Chamäleon", "CIR": "Zirkel", "COL": "Taube", "COM": "Haar der Berenike",
    "CRA": "Südliche Krone", "CRB": "Nördliche Krone", "CRV": "Rabe", "CRT": "Becher", "CRU": "Kreuz des Südens",
    "CYG": "Schwan", "DEL": "Delfin", "DOR": "Schwertfisch", "DRA": "Drache", "EQU": "Füllen",
    "ERI": "Eridanus", "FOR": "Chemischer Ofen", "GEM": "Zwillinge", "GRU": "Kranich", "HER": "Herkules",
    "HOR": "Pendeluhr", "HYA": "Wasserschlange", "HYI": "Kleine Wasserschlange", "IND": "Indianer",
    "LAC": "Eidechse", "LEO": "Löwe", "LMI": "Kleiner Löwe", "LEP": "Hase", "LIB": "Waage", "LUP": "Wolf",
    "LYN": "Luchs", "LYR": "Leier", "MEN": "Tafelberg", "MIC": "Mikroskop", "MON": "Einhorn", "MUS": "Fliege",
    "NOR": "Winkelmaß", "OCT": "Oktant", "OPH": "Schlangenträger", "ORI": "Orion", "PAV": "Pfau",
    "PEG": "Pegasus", "PER": "Perseus", "PHE": "Phönix", "PIC": "Maler", "PSC": "Fische",
    "PSA": "Südlicher Fisch", "PUP": "Achterdeck des Schiffs", "PYX": "Schiffskompass", "RET": "Netz",
    "SGE": "Pfeil", "SGR": "Schütze", "SCO": "Skorpion", "SCL": "Bildhauer", "SCT": "Schild",
    "SER": "Schlange", "SER1": "Schlange (Kopf)", "SER2": "Schlange (Schwanz)", "SEX": "Sextant",
    "TAU": "Stier", "TEL": "Fernrohr", "TRI": "Dreieck", "TRA": "Südliches Dreieck", "TUC": "Tukan",
    "UMA": "Großer Bär", "UMI": "Kleiner Bär", "VEL": "Segel des Schiffs", "VIR": "Jungfrau",
    "VOL": "Fliegender Fisch", "VUL": "Fuchs"}
GRIECH = {"alp": "α", "alf": "α", "bet": "β", "gam": "γ", "del": "δ", "eps": "ε", "zet": "ζ", "eta": "η",
          "the": "θ", "iot": "ι", "kap": "κ", "lam": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "ksi": "ξ", "omi": "ο",
          "pi": "π", "rho": "ρ", "sig": "σ", "tau": "τ", "ups": "υ", "phi": "φ", "chi": "χ", "psi": "ψ", "ome": "ω"}
HOCH = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def schluessel(name):
    """lateinischer Name -> Vergleichsschluessel (ohne Leerzeichen, Unterstriche, Gross/klein)"""
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", name.lower())


def bayer(b, cst):
    m = re.match(r"([a-z]+)(\d*)", b.strip())
    if not m or m.group(1)[:3] not in GRIECH:
        return f"{b.strip()} {cst}"
    return GRIECH[m.group(1)[:3]] + m.group(2).lstrip("0").translate(HOCH) + f" {cst}"


def figuren_d3(d3, ra, dec, v):
    """Sternbilder aus d3-celestial (Olaf Frohn, BSD-3-Clause): Namen, Beschriftungsort, Figuren.
    Die Figuren sind dort Koordinatenzuege (J2000); jeder Punkt wird dem naechsten Hipparcos-Stern bis 7 mag
    zugeordnet (Abstand < 0,1 Grad). Serpens: Kopf -> SER1, Schwanz -> SER2.
    Rueckgabe: {ABK: lat}, {ABK: [[ra, dec]]}, {ABK: [[hip, ...], ...]}"""
    namen = json.loads((d3 / "constellations.json").read_text(encoding="utf-8"))["features"]
    figuren = json.loads((d3 / "constellations.lines.json").read_text(encoding="utf-8"))["features"]

    def abk(f, i):
        k = f["id"].upper()
        return k if k != "SER" else ("SER1", "SER2")[i]

    lat, orte, linien = {}, {}, {}
    zaehl = {}
    for f in namen:
        i = zaehl.get(f["id"], 0)
        zaehl[f["id"]] = i + 1
        k = abk(f, i)
        lat[k] = f["properties"]["name"]
        x, y = f["geometry"]["coordinates"]
        orte[k] = [[round(x % 360.0, 3), round(y, 3)]]
    m = v <= 7.0
    hp, xr, xd = np.flatnonzero(m), np.radians(ra[m]), np.radians(dec[m])
    xyz = np.stack([np.cos(xd) * np.cos(xr), np.cos(xd) * np.sin(xr), np.sin(xd)], axis=1)
    fehl = []
    for f in figuren:
        k = f["id"].upper()
        if k == "SER":       # Reihenfolge Kopf/Schwanz ist in der Figurendatei anders: nach RA (Kopf ~235, Schwanz ~280)
            r = [x % 360.0 for zug in f["geometry"]["coordinates"] for x, _ in zug]
            k = "SER1" if sum(r) / len(r) < 255.0 else "SER2"
        for zug in f["geometry"]["coordinates"]:
            kette = []
            for x, y in zug:
                r, d = np.radians(x % 360.0), np.radians(y)
                c = xyz @ np.array([np.cos(d) * np.cos(r), np.cos(d) * np.sin(r), np.sin(d)])
                j = int(np.argmax(c))
                if np.degrees(np.arccos(min(1.0, c[j]))) > 0.1:
                    fehl.append((k, x, y))
                    continue
                kette.append(int(hp[j]))
            if len(kette) > 1:
                linien.setdefault(k, []).append(kette)
    return lat, orte, linien, fehl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("quelle")
    ap.add_argument("ziel")
    ap.add_argument("--tycho-vmax", type=float, default=12.5)
    ap.add_argument("--figuren", default=None, help="Ordner mit d3-celestial constellations*.json "
                                                     "(Standard <QUELLE>/constellations/d3-celestial)")
    a = ap.parse_args()
    q, z = pathlib.Path(a.quelle), pathlib.Path(a.ziel)
    z.mkdir(parents=True, exist_ok=True)
    st, kb = q / "stars", q / "constellations"

    # --- Hipparcos ---
    rows = []
    with gzip.open(st / "tycho1" / "hip_main.dat.gz", "rt", encoding="latin-1") as f:
        for zl in f:
            s = zl.split("|")
            try:
                hip = int(s[1])
                if s[8].strip():
                    ra, de = float(s[8]), float(s[9])
                else:                                # ohne Astrometrie (z. B. xi UMa): Ort aus hms/dms (J1991.25)
                    h_, m_, s_ = (float(x) for x in s[3].split())
                    g_, n_, t_ = (float(x) for x in s[4].split())
                    ra = 15.0 * (h_ + m_ / 60.0 + s_ / 3600.0)
                    de = (-1.0 if s[4].strip().startswith("-") else 1.0) * (abs(g_) + n_ / 60.0 + t_ / 3600.0)
                v = float(s[5]) if s[5].strip() else float(s[44])   # ohne V: Hp-Helligkeit
            except ValueError:
                continue
            pa = float(s[12]) if s[12].strip() else 0.0
            pd = float(s[13]) if s[13].strip() else 0.0
            bv = float(s[37]) if s[37].strip() else np.nan
            rows.append((hip, ra, de, pa, pd, v, bv))
    h = np.array(rows, dtype=float)
    jahre = 2000.0 - 1991.25                     # J1991.25 -> J2000 (linear, reicht fuer < 1 mas/a * ...)
    dec = h[:, 2] + jahre * h[:, 4] / 3.6e6
    ra = (h[:, 1] + jahre * h[:, 3] / 3.6e6 / np.cos(np.radians(h[:, 2]))) % 360.0
    np.savez_compressed(z / "sterne_hip.npz", hip=h[:, 0].astype(np.int32), ra=ra, dec=dec,
                        pmra=h[:, 3].astype(np.float32), pmdec=h[:, 4].astype(np.float32),
                        v=h[:, 5].astype(np.float32), bv=h[:, 6].astype(np.float32))
    print(f"Hipparcos: {len(h)} Sterne")

    # --- Tycho-2 ohne HIP ---
    t = {k: [] for k in ("ra", "dec", "pmra", "pmdec", "v", "bv", "t1", "t2", "t3")}
    for pf in sorted((st / "tycho2").glob("tyc2.dat.*.gz")):
        with gzip.open(pf, "rt", encoding="latin-1") as f:
            for zl in f:
                s = zl.split("|")
                if len(s) < 26 or s[23].strip():
                    continue
                try:
                    vt = float(s[19])
                except ValueError:
                    vt = None
                bt = float(s[17]) if s[17].strip() else None
                if vt is None and bt is None:
                    continue
                if vt is None:
                    v, bv = bt - 0.2, np.nan           # nur BT: grobe Naeherung
                elif bt is None:
                    v, bv = vt, np.nan
                else:
                    v, bv = vt - 0.090 * (bt - vt), 0.850 * (bt - vt)
                if v > a.tycho_vmax:
                    continue
                if s[1].strip() == "X" or not s[2].strip():   # keine mittlere Position: beobachtete (~J1991)
                    r, d, pa, pd = float(s[24]), float(s[25]), 0.0, 0.0
                else:
                    r, d = float(s[2]), float(s[3])
                    pa, pd = float(s[4] or 0), float(s[5] or 0)
                t1, t2, t3 = s[0].split()
                for k, w in zip(t, (r, d, pa, pd, v, bv, int(t1), int(t2), int(t3))):
                    t[k].append(w)
    o = np.argsort(np.array(t["dec"]))
    np.savez_compressed(z / "sterne_tyc2.npz",
                        ra=np.array(t["ra"], np.float64)[o], dec=np.array(t["dec"], np.float64)[o],
                        pmra=np.array(t["pmra"], np.float32)[o], pmdec=np.array(t["pmdec"], np.float32)[o],
                        v=np.array(t["v"], np.float32)[o], bv=np.array(t["bv"], np.float32)[o],
                        tyc1=np.array(t["t1"], np.int16)[o], tyc2=np.array(t["t2"], np.int16)[o],
                        tyc3=np.array(t["t3"], np.int8)[o])
    print(f"Tycho-2 ohne HIP bis {a.tycho_vmax} mag: {len(o)} Sterne")

    # --- Sternnamen ---
    namen = {}
    for zl in (st / "bayerAndFlamsteed" / "catalog.dat").read_text(encoding="latin-1").splitlines():
        hp = zl[31:37].strip()
        if not hp:
            continue
        fl, by, cst = zl[64:67].strip(), zl[68:73].strip(), zl[74:77].strip()
        e = namen.setdefault(int(hp), ["", "", ""])
        if by:
            e[1] = bayer(by, cst)
        if fl:
            e[2] = f"{fl} {cst}"
    for zl in (st / "brightStars" / "starNames_iau.txt").read_text(encoding="utf-8", errors="replace").splitlines():
        if zl.startswith(("#", "$")) or not zl.strip():
            continue
        s = zl.split()
        k = next((i for i, x in enumerate(s) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x)), None)
        if k is None or k < 5 or not s[k - 4].isdigit():
            continue
        namen.setdefault(int(s[k - 4]), ["", "", ""])[0] = s[0]
    (z / "sternnamen.json").write_text(json.dumps({str(k): v for k, v in sorted(namen.items())},
                                                  ensure_ascii=False, separators=(",", ":")),
                                       encoding="utf-8", newline="\n")
    print(f"Sternnamen: {len(namen)} HIP-Sterne, {sum(1 for v in namen.values() if v[0])} mit Eigennamen")

    # --- Sternbilder: Namen, Beschriftungsorte, Linien, Grenzen ---
    hipnr = h[:, 0].astype(np.int64)
    lat, orte, linien_i, fehl = figuren_d3(pathlib.Path(a.figuren or kb / "d3-celestial"), ra, dec, h[:, 5])
    linien = {k: [[int(hipnr[i]) for i in kette] for kette in v] for k, v in linien_i.items()}
    if fehl:
        print("Figurpunkte ohne Hipparcos-Stern (< 0,1 Grad):", fehl)
    bilder = {k: {"lat": v, "de": DEUTSCH.get(k, v), "en": v, "orte": orte[k]} for k, v in lat.items()}
    grenzen, vor = {}, None
    for zl in (kb / "downloads" / "boundaries.dat").read_text(encoding="latin-1").splitlines():
        s = zl.split()
        if len(s) < 3:
            continue
        k = s[2].upper()
        p = [round(float(s[0]) * 15.0, 5), round(float(s[1]), 5)]
        if k != vor:
            grenzen.setdefault(k, []).append([])
            vor = k
        grenzen[k][-1].append(p)
    for k in grenzen:                         # ein Linienzug je Sternbild ist ein geschlossener Umriss
        if len(grenzen[k]) == 1 and grenzen[k][0][0] != grenzen[k][0][-1]:
            grenzen[k][0].append(grenzen[k][0][0])
    if set(grenzen) != set(bilder):
        print("Grenzen und Sternbilder passen nicht:", sorted(set(grenzen) ^ set(bilder)))
    for name, obj in (("sternbilder", bilder), ("linien", linien), ("grenzen", grenzen)):
        (z / f"{name}.json").write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")),
                                        encoding="utf-8", newline="\n")
    ohne = sorted(set(bilder) - set(DEUTSCH))
    print(f"Sternbilder: {len(bilder)} (ohne dt. Namen: {ohne}), Linien {len(linien)}, Grenzen {len(grenzen)}")


if __name__ == "__main__":
    main()
