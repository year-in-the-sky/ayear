#!/usr/bin/env python3
"""Vorschaubilder der Startseite (Ziel build/site/start/, von make_site.py nach /start/ kopiert).

    python3 start_bilder.py [--meteosat 2026-12-13T11:00:00Z]

Erzeugt einmalig (Ergebnis wird eingecheckt):
  kugel_<name>.webp   gerenderte Kugeln aus den Texturen des Sonnensystem-Explorers (Held der Startseite)
  kachel_<name>.webp  Bildkacheln „Entdecken“ (16:9): DSS-Fotos, Meteosat-Ausschnitt, Geminiden-Strom, Sonne
Quellen: sonnensystem/tex (Texturen wie im Explorer), himmel/dss (DSS, STScI/NASA), Geminiden-Video-Standbild,
Meteosat-Bild von EUMETView (einmal beim Erzeugen abgerufen, mit Aufnahmezeit im Dateinamen der Quelle).
"""
import argparse
import io
import pathlib
import urllib.request

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HIER = pathlib.Path(__file__).resolve().parent
KLON = HIER.parent.parent / "year-in-the-sky.github.io"
TEX = KLON / "sonnensystem" / "tex"
ZIEL = HIER / "start"


def kugel(tex, n=360, lon0=0.0, licht=(-0.55, 0.25, 0.8), tag=None, rand=0.0, roh=False):
    """Orthografische Kugel aus einer Rektangular-Textur; Licht als Richtungsvektor (x rechts, y oben, z zum Betrachter)"""
    t = np.asarray(Image.open(tex).convert("RGB"), dtype=np.float32) / 255
    H, W = t.shape[:2]
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    u = (x + .5) / n * 2 - 1 - 0
    v = 1 - (y + .5) / n * 2
    r2 = u * u + v * v
    innen = r2 <= 1
    z = np.sqrt(np.clip(1 - r2, 0, 1))
    lat = np.arcsin(np.clip(v, -1, 1))
    lon = np.arctan2(u, z) + np.radians(lon0)
    px = ((lon / (2 * np.pi) + .5) % 1 * (W - 1)).astype(int)
    py = ((.5 - lat / np.pi) * (H - 1)).clip(0, H - 1).astype(int)
    farbe = t[py, px]
    if roh:                                       # selbstleuchtend (Sonne): nur Randverdunkelung
        hell = 0.35 + 0.65 * z ** 0.5
    else:
        L = np.array(licht, dtype=np.float32); L /= np.linalg.norm(L)
        d = np.clip(u * L[0] + v * L[1] + z * L[2], 0, 1)
        hell = 0.04 + 1.05 * d ** 0.8
    if tag is not None:
        farbe = farbe * np.array(tag, dtype=np.float32)
    bild = np.clip(farbe * hell[..., None], 0, 1)
    alpha = np.clip((1 - np.sqrt(r2)) * n / 2, 0, 1)    # weicher Rand
    rgba = np.dstack([bild, alpha]) * 255
    return Image.fromarray(rgba.astype(np.uint8), "RGBA")


def auf_nacht(img, groesse, glanz=None):
    """Kugel auf dunklen Nachthintergrund mit wenigen Sternen setzen"""
    w, h = groesse
    g = Image.new("RGB", groesse, (7, 11, 28))
    rng = np.random.default_rng(7)
    d = ImageDraw.Draw(g)
    for _ in range(int(w * h / 2500)):
        sx, sy = rng.uniform(0, w), rng.uniform(0, h)
        b = int(rng.uniform(90, 230))
        d.point((sx, sy), fill=(b, b, min(255, b + 15)))
    if glanz:                                      # Korona/Leuchten
        hof = Image.new("RGBA", groesse, (0, 0, 0, 0))
        hd = ImageDraw.Draw(hof)
        cx, cy, r = glanz[0], glanz[1], glanz[2]
        hd.ellipse((cx - r, cy - r, cx + r, cy + r), fill=glanz[3])
        hof = hof.filter(ImageFilter.GaussianBlur(r / 3))
        g.paste(hof, (0, 0), hof)
    x0, y0 = (w - img.width) // 2, (h - img.height) // 2
    g.paste(img, (x0, y0), img)
    return g


def speichere(img, name, q=72):
    ZIEL.mkdir(exist_ok=True)
    p = ZIEL / name
    img.convert("RGB").save(p, "WEBP", quality=q, method=6)
    print(p.name, img.size, p.stat().st_size, "B")


def zuschnitt(img, w, h):
    """auf Seitenverhältnis w:h mittig zuschneiden und skalieren"""
    s = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meteosat", default="2026-12-11T11:00:00Z", help="Aufnahmezeit des Wolkenbilds (UTC)")
    a = ap.parse_args()
    N = 400                                         # Held: quadratisch 400 px (angezeigt bis 200 CSS-px)
    k = lambda n, **kw: kugel(TEX / f"{n}_1k.jpg", n=300, **kw)
    speichere(auf_nacht(k("mond", lon0=0), (N, N)), "kugel_mond.webp")
    speichere(auf_nacht(k("mond", lon0=0, licht=(0, 0, 1), tag=(1.0, .42, .25)), (N, N)), "kugel_mond_rot.webp")
    speichere(auf_nacht(k("jupiter", lon0=40), (N, N)), "kugel_jupiter.webp")
    speichere(auf_nacht(k("mars", lon0=-60), (N, N)), "kugel_mars.webp")
    speichere(auf_nacht(k("venus", lon0=0, licht=(.6, .1, .8)), (N, N)), "kugel_venus.webp")
    speichere(auf_nacht(k("merkur", lon0=0), (N, N)), "kugel_merkur.webp")
    # Saturn mit Ring (Ring als Ellipse aus der Ringtextur, vorne über der Kugel)
    s = k("saturn", lon0=0)
    sat = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    ring = Image.open(TEX / "saturn_ring.png").convert("RGBA")
    rr = np.asarray(ring.resize((256, 1)), dtype=np.uint8)[0]
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    cx = cy = N / 2
    ex, ey = (xx - cx) / 172, (yy - cy) / 48          # Ring stark geneigt
    rd = np.sqrt(ex * ex + ey * ey)
    idx = ((rd - .62) / (1 - .62) * 255).astype(int)
    ok = (rd >= .62) & (rd <= 1)
    rimg = np.zeros((N, N, 4), np.uint8)
    rimg[ok] = rr[idx[ok].clip(0, 255)]
    ring_img = Image.fromarray(rimg, "RGBA")
    hinten = ring_img.copy(); hinten.putalpha(Image.fromarray(((yy < cy) & ok).astype(np.uint8) * np.asarray(ring_img)[..., 3]))
    vorne = ring_img.copy(); vorne.putalpha(Image.fromarray(((yy >= cy) & ok).astype(np.uint8) * np.asarray(ring_img)[..., 3]))
    sat.paste(hinten, (0, 0), hinten)
    s2 = s.resize((220, 220), Image.LANCZOS)
    sat.paste(s2, ((N - 220) // 2, (N - 220) // 2), s2)
    sat.paste(vorne, (0, 0), vorne)
    speichere(auf_nacht(sat, (N, N)), "kugel_saturn.webp")
    # Sonne (selbstleuchtend) und Sonnenfinsternis (Mond als schwarze Scheibe, versetzt)
    so = kugel(TEX / "sonne_1k.jpg", n=280, roh=True, tag=(1.15, .95, .7))
    speichere(auf_nacht(so, (N, N), glanz=(N / 2, N / 2, 170, (255, 170, 60, 110))), "kugel_sonne.webp")
    fi = auf_nacht(so, (N, N), glanz=(N / 2, N / 2, 170, (255, 170, 60, 90)))
    d = ImageDraw.Draw(fi)
    d.ellipse((N / 2 - 142 + 75, N / 2 - 142 - 35, N / 2 + 142 + 75, N / 2 + 142 - 35), fill=(5, 6, 12))
    fi = fi.crop((0, 0, N, N))
    speichere(fi, "kugel_sonnenfinsternis.webp")

    # Kacheln 16:9, 480x270
    KW, KH = 480, 270
    def dss(m):
        return Image.open(KLON / "himmel" / "dss" / f"{m}.jpg").convert("RGB")
    speichere(zuschnitt(dss("M081"), KW, KH), "kachel_heute.webp")
    speichere(zuschnitt(dss("M042"), KW, KH), "kachel_himmel.webp")
    for lang, f in (("de", "geminiden-2026-de.jpg"), ("en", "geminiden-2026-en.jpg")):
        p = Image.open(KLON / "video" / f).convert("RGB")       # 1080x1350: Strom mit Erde in der Mitte
        speichere(zuschnitt(p.crop((0, 420, 1080, 1030)), KW, KH), f"kachel_sonnensystem_{lang}.webp")
    sk = kugel(TEX / "sonne_1k.jpg", n=230, roh=True, tag=(1.15, .95, .7))
    speichere(auf_nacht(sk, (KW, KH), glanz=(KW / 2, KH / 2, 140, (255, 170, 60, 110))), "kachel_sonne.webp")
    # Meteosat GeoColour über Schleswig-Holstein (gleicher Ausschnitt wie /wolken/), mit Küsten
    R = 6378137
    mx = lambda lon: R * np.radians(lon)
    my = lambda lat: R * np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))
    bbox = ",".join(f"{v:.0f}" for v in (mx(7.3), my(52.95), mx(14.3), my(55.95)))
    W = "https://view.eumetsat.int/geoserver/wms?service=WMS&version=1.3.0&request=GetMap&crs=EPSG:3857"
    q = f"&bbox={bbox}&width=960&height=640"
    hol = lambda u: Image.open(io.BytesIO(urllib.request.urlopen(u, timeout=60).read()))
    bild = hol(W + q + f"&layers=mtg_fd:rgb_geocolour&styles=&format=image/jpeg&time={a.meteosat}").convert("RGB")
    kueste = hol(W + q + "&layers=backgrounds:ne_10m_coastline&styles=&format=image/png&transparent=true").convert("RGBA")
    k_arr = np.asarray(kueste).copy()
    k_arr[..., :3] = 255; k_arr[..., 3] = (k_arr[..., 3] * .7).astype(np.uint8)
    kueste = Image.fromarray(k_arr, "RGBA")
    bild.paste(kueste, (0, 0), kueste)
    speichere(zuschnitt(bild, KW, KH), "kachel_wolken.webp", q=75)


if __name__ == "__main__":
    main()
