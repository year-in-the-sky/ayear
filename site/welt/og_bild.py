#!/usr/bin/env python3
"""og_bild.py <kacheln>: Vorschaubild welt/og.jpg (1200x630), Globus mit Nachtseite, ohne Text in einer Sprache."""
import pathlib
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

K, HIER = pathlib.Path(sys.argv[1]), pathlib.Path(__file__).resolve().parent
tag, nacht = (np.asarray(Image.open(K / f).convert("RGB").resize((4096, 2048), Image.LANCZOS)) / 255 for f in ("grund.webp", "nacht.webp"))
N, R, lo0, la0 = 1120, 540, np.radians(22), np.radians(30)
y, x = np.mgrid[N / 2:-N / 2:-1, -N / 2:N / 2] / R
q = x * x + y * y
z = np.sqrt(np.clip(1 - q, 0, 1))
la = np.arcsin(np.clip(y * np.cos(la0) + z * np.sin(la0), -1, 1))
lo = lo0 + np.arctan2(x, z * np.cos(la0) - y * np.sin(la0))
u, v = ((lo / (2 * np.pi) + .5) % 1 * 4095).astype(int), ((.5 - la / np.pi) * 2047).astype(int)
sl, sb = np.radians(-68), np.radians(-20)                                    # Sonne im Westen: Europa und Afrika in der Nacht
h = np.sin(la) * np.sin(sb) + np.cos(la) * np.cos(sb) * np.cos(lo - sl)
f = np.clip((h + .2) / .3, 0, 1)[..., None]
c = tag[v, u] ** .8 * 1.12
licht = np.clip(nacht[v, u] - np.array([.12, .12, .15]), 0, 1) ** .62 * np.array([1.5, 1.2, .75])
c = (c * np.array([.2, .24, .38]) + licht) * (1 - f) + c * f
c *= (.7 + .3 * np.clip(z / .35, 0, 1))[..., None]
a = np.clip((1 - np.sqrt(q)) * R + .5, 0, 1)
kugel = Image.fromarray((np.dstack([np.clip(c, 0, 1), a]) * 255).astype("uint8"), "RGBA").resize((560, 560), Image.LANCZOS)
b = Image.new("RGB", (1200, 630), (9, 14, 30)); d = ImageDraw.Draw(b)
for px, py, s in np.random.default_rng(3).uniform([0, 0, .4], [1200, 630, 1.5], (150, 3)):
    d.ellipse([px - s, py - s, px + s, py + s], fill=(190, 200, 225))
b.paste(kugel, (40, 35), kugel)
F = pathlib.Path("C:/Windows/Fonts")
d.text((640, 215), "Year in the Sky", font=ImageFont.truetype(F / "georgiab.ttf", 64), fill=(236, 196, 104))
d.rectangle([642, 312, 762, 315], fill=(236, 196, 104))
d.text((640, 345), "year-in-the-sky.github.io", font=ImageFont.truetype(F / "segoeui.ttf", 32), fill=(200, 210, 232))
b.save(HIER / "og.jpg", quality=88)
