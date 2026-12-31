#!/usr/bin/env python3
"""karte_bauen.py <zwischenspeicher> <ziel> - Kacheln fuer den Globus (WebP) aus NASA GIBS, gemeinfrei.
Quelle: BlueMarble_ShadedRelief_Bathymetry (EPSG:4326, 512er Kacheln), Stufe 6 = 0,98 km je Pixel; Stufen 3 bis 5
werden daraus verkleinert. Stufe 6 nur dort, wo mehr als offenes Meer zu sehen ist. Dazu grund.webp (4096x2048) und
nacht.webp (VIIRS Black Marble, 4096x2048) und Lichterkacheln n3 bis n6 (nur wo Licht ist; "nur-lichter" als drittes Argument
baut allein diese). Fortsetzbar: vorhandene Kacheln werden nicht noch einmal geholt."""
import concurrent.futures as cf
import io
import json
import pathlib
import sys
import time
import urllib.request

import numpy as np
from PIL import Image

ZW, ZIEL = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
G = "https://gibs.earthdata.nasa.gov/wmts/epsg4326/best/"
TAG, NACHT, S = "BlueMarble_ShadedRelief_Bathymetry", "VIIRS_Black_Marble", 512
KOPF = {"User-Agent": "globe-tiles/1.0"}


def hol(ebene, zeit, z, r, c):
    p = ZW / ebene / f"{z}_{r}_{c}.jpg"
    if p.exists() and p.stat().st_size > 500:
        return p
    p.parent.mkdir(parents=True, exist_ok=True)
    ext, u = ("png", "") if ebene == NACHT else ("jpeg", "")
    for v in range(5):
        try:
            d = urllib.request.urlopen(urllib.request.Request(f"{G}{ebene}/default/{zeit}500m/{z}/{r}/{c}.{ext}", headers=KOPF), timeout=40).read()
            Image.open(io.BytesIO(d)).verify()
            p.write_bytes(d)
            return p
        except Exception as e:
            u = e
            time.sleep(1 + 2 * v)
    raise RuntimeError(f"{ebene} {z}/{r}/{c}: {u}")


def alle(ebene, zeit, z, breit, hoch):
    with cf.ThreadPoolExecutor(12) as ex:
        list(ex.map(lambda k: hol(ebene, zeit, z, *k), [(r, c) for r in range(hoch) for c in range(breit)]))


def mosaik(ebene, zeit, z, breit, hoch, kante):
    b = Image.new("RGB", (breit * kante, hoch * kante))
    for r in range(hoch):
        for c in range(breit):
            b.paste(Image.open(hol(ebene, zeit, z, r, c)).convert("RGB").resize((kante, kante), Image.LANCZOS), (c * kante, r * kante))
    return b


def lichter():
    """Lichterkacheln n3..n6: Grund abgezogen (sonst rauscht der Mondschein mit), Liste der vorhandenen in index.json"""
    t0, idx = time.time(), json.loads((ZIEL / "index.json").read_text(encoding="utf-8"))
    land = [(r, c) for r in range(40) for c in range(80) if idx["stufe6"][r][c] == "1"]
    grund, voll = np.array([26, 26, 33]), Image.new("RGB", (80 * 256, 40 * 256), (26, 26, 33))

    def lade(k):
        try:
            return k, hol(NACHT, "2016-01-01/", 6, *k)
        except RuntimeError as e:
            print("fehlt:", e, flush=True)
            return k, None
    with cf.ThreadPoolExecutor(12) as ex:
        da = [x for x in ex.map(lade, land) if x[1]]
    print("Nachtkacheln", len(da), "von", len(land), round(time.time() - t0), "s", flush=True)

    def eine(x):
        (r, c), p = x
        a = np.asarray(Image.open(p).convert("RGB")).astype(int)
        hell = (a[..., 0] >= a[..., 2]) & (a[..., 0] > 44) | (a.min(axis=2) > 190)   # Stadtlicht ist gelb bis weiss, Mondlicht auf Sand und Eis blaeulich
        a = np.maximum(np.where(hell[..., None], a, 0), grund).astype("uint8")
        return (r, c), Image.fromarray(a), int(hell.sum())
    stufen = {z: set() for z in (3, 4, 5, 6)}

    def ab(b, z, r, c):
        q = ZIEL / f"n{z}" / str(r); q.mkdir(parents=True, exist_ok=True)
        b.save(q / f"{c}.webp", quality=62, method=4); stufen[z].add((r, c))
    with cf.ThreadPoolExecutor(8) as ex:
        for (r, c), b, n in ex.map(eine, da):
            if n < 12:
                continue
            ab(b, 6, r, c); voll.paste(b.resize((256, 256), Image.BOX), (c * 256, r * 256))
    voll.resize((4096, 2048), Image.BOX).save(ZIEL / "nacht.webp", quality=72, method=6)      # Weltbild ohne Mondschein
    for z in (5, 4, 3):
        n = {5: (40, 20), 4: (20, 10), 3: (10, 5)}[z]
        b = voll if z == 5 else voll.resize((n[0] * S, n[1] * S), Image.BOX)
        for r in range(n[1]):
            for c in range(n[0]):
                t = b.crop((c * S, r * S, c * S + S, r * S + S))
                if np.asarray(t).max() > 62:
                    ab(t, z, r, c)
    idx["licht"] = {z: ["".join("1" if (r, c) in m else "0" for c in range(80 >> (6 - z))) for r in range(40 >> (6 - z))] for z, m in stufen.items()}
    (ZIEL / "index.json").write_text(json.dumps(idx, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print({z: len(m) for z, m in stufen.items()}, round(sum(p.stat().st_size for z in stufen for p in (ZIEL / f"n{z}").rglob("*.webp")) / 1e6, 1), "MB,", round(time.time() - t0), "s")


def main():
    t0 = time.time()
    alle(TAG, "", 6, 80, 40)
    print("Kacheln da", round(time.time() - t0), "s", flush=True)
    ZIEL.mkdir(parents=True, exist_ok=True)
    da = {}
    def sechs(k):
        r, c = k
        b = Image.open(ZW / TAG / f"6_{r}_{c}.jpg").convert("RGB")
        a = np.asarray(b, dtype=float)
        if (a[..., 0] + a[..., 1] > a[..., 2] * 1.35).mean() < .0004:      # nur Meer (blau ueberwiegt)
            return None
        q = ZIEL / "6" / str(r); q.mkdir(parents=True, exist_ok=True)
        b.save(q / f"{c}.webp", quality=68, method=4)
        return k
    with cf.ThreadPoolExecutor(8) as ex:
        land = [k for k in ex.map(sechs, [(r, c) for r in range(40) for c in range(80)]) if k]
    da["6"] = ["".join("1" if (r, c) in set(land) else "0" for c in range(80)) for r in range(40)] if land else []
    voll = mosaik(TAG, "", 6, 80, 40, 256)                                   # Stufe 5: 20480 x 10240
    for z in (5, 4, 3):
        n = {5: (40, 20), 4: (20, 10), 3: (10, 5)}[z]
        b = voll if z == 5 else voll.resize((n[0] * S, n[1] * S), Image.LANCZOS)
        for r in range(n[1]):
            for c in range(n[0]):
                q = ZIEL / str(z) / str(r); q.mkdir(parents=True, exist_ok=True)
                b.crop((c * S, r * S, c * S + S, r * S + S)).save(q / f"{c}.webp", quality=70, method=4)
    voll.resize((4096, 2048), Image.LANCZOS).save(ZIEL / "grund.webp", quality=72, method=6)
    voll.resize((2048, 1024), Image.LANCZOS).save(ZIEL / "grund_klein.webp", quality=68, method=6)
    try:
        alle(NACHT, "2016-01-01/", 3, 10, 5)
        mosaik(NACHT, "2016-01-01/", 3, 10, 5, S).resize((4096, 2048), Image.LANCZOS).save(ZIEL / "nacht.webp", quality=66, method=6)
    except Exception as e:
        print("Nachtbild fehlt:", e)
    (ZIEL / "index.json").write_text(json.dumps({"v": 1, "quelle": "NASA GIBS, Blue Marble / Black Marble", "stufe6": da["6"]}, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(len(land), "Landkacheln,", round(sum(p.stat().st_size for p in ZIEL.rglob("*.webp")) / 1e6, 1), "MB,", round(time.time() - t0), "s")


if sys.argv[3:] == ["nur-lichter"]:
    lichter()
else:
    main()
    lichter()
