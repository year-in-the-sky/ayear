#!/usr/bin/env python3
"""
og_bilder.py: Vorschaubilder fuer OpenGraph/Twitter (1200x630 PNG) je Seitentyp und Sprache.

Schreibt build/site/og/<typ>_<lang>.png; make_site.py kopiert den Ordner nach /og/ und setzt og:image passend
zur Seite (kopf_meta). Logo: logo-entwurf/c/avatar_512.png (Entwurf C), Schrift Georgia wie im Schriftzug.
Nur bei Aenderungen an Texten oder Logo neu laufen lassen; braucht Pillow.
"""
import pathlib
import random

from PIL import Image, ImageDraw, ImageFont

HIER = pathlib.Path(__file__).resolve().parent
ZIEL = HIER / "og"
LOGO = HIER / "logo-entwurf" / "c" / "avatar_512.png"
W, H = 1200, 630
SCHRIFT = pathlib.Path("C:/Windows/Fonts")

# typ: (Zeile 1, Zeile 2) je Sprache
TEXTE = {
    "start": {"de": ("Himmelsereignisse 2026–2040", "Finsternisse · Meteore · Planeten · Bedeckungen"),
              "en": ("Sky events 2026–2040", "Eclipses · meteors · planets · occultations")},
    "jahr": {"de": ("Das Himmelsjahr", "Ereignisse mit Zeiten, Karten und PDFs"),
             "en": ("The year in the sky", "Events with times, maps and PDFs")},
    "ereignis": {"de": ("Wann und wohin schauen", "Uhrzeit, Richtung und Höhe für den Ort"),
                 "en": ("When and where to look", "Time, direction and altitude for the site")},
    "monde": {"de": ("Jupiter- und Saturnmonde", "Lage der Monde in jeder Nacht"),
              "en": ("Moons of Jupiter and Saturn", "Positions on every night")},
    "himmel": {"de": ("Himmelsansicht", "für jeden Ort und Zeitpunkt"),
               "en": ("Sky view", "for any place and time")},
    "heute": {"de": ("Was lohnt sich heute Nacht?", "Mond, Planeten und Deep-Sky-Objekte"),
              "en": ("What's worth seeing tonight?", "Moon, planets and deep-sky objects")},
    "sonne": {"de": ("Sonnenflecken verfolgen", "Aktuelles Bild mit den NOAA-Gruppen"),
              "en": ("Follow the sunspots", "Today's Sun with the NOAA regions")},
    "sonnensystem": {"de": ("Sonnensystem in 3D", "Planeten, Monde und Raumsonden live"),
                     "en": ("Solar System in 3D", "Planets, moons and spacecraft live")},
    "news": {"de": ("Neues aus dem All", "Meldungen von NASA und ESA"),
             "en": ("News from space", "Stories from NASA and ESA")},
}
UNTER = {"de": "Himmelsjahr Norddeutschland", "en": "Sky over Northern Germany"}


def schrift(name, groesse):
    for n in name:
        p = SCHRIFT / n
        if p.exists():
            return ImageFont.truetype(str(p), groesse)
    return ImageFont.load_default(groesse)


def grund():
    """dunkler Verlauf (Farben des Logos) mit Sternen, immer gleich (fester Zufallsstart)"""
    im = Image.new("RGB", (W, H))
    px = im.load()
    a, b = (0x1b, 0x2a, 0x52), (0x07, 0x0c, 0x18)
    for y in range(H):
        for x in range(W):
            r = min(1.0, (((x - 330) / 900) ** 2 + ((y - 200) / 700) ** 2) ** 0.5)
            px[x, y] = tuple(round(a[i] + (b[i] - a[i]) * r) for i in range(3))
    d = ImageDraw.Draw(im)
    rnd = random.Random(7)
    for _ in range(170):
        x, y, s = rnd.uniform(0, W), rnd.uniform(0, H), rnd.choice((0.7, 1, 1, 1.4, 1.9))
        g = rnd.randint(140, 245)
        d.ellipse((x - s, y - s, x + s, y + s), fill=(g, g, min(255, g + 10)))
    return im


def bild(typ, lang, basis, logo):
    im = basis.copy()
    im.paste(logo, (70, (H - logo.height) // 2), logo)
    d = ImageDraw.Draw(im)
    x = 70 + logo.width + 60
    gold, hell, leise = (0xe8, 0xc5, 0x6b), (0xf3, 0xf5, 0xfa), (0xb8, 0xc2, 0xd8)
    d.text((x, 120), "Year in the Sky", font=schrift(["georgiab.ttf", "georgia.ttf"], 66), fill=gold)
    d.text((x, 205), UNTER[lang], font=schrift(["georgia.ttf"], 32), fill=leise)
    z1, z2 = TEXTE[typ][lang]
    f1 = 54
    while f1 > 30 and d.textlength(z1, font=schrift(["segoeuib.ttf", "arialbd.ttf"], f1)) > W - x - 50:
        f1 -= 2
    d.text((x, 300), z1, font=schrift(["segoeuib.ttf", "arialbd.ttf"], f1), fill=hell)
    d.text((x, 300 + f1 + 22), z2, font=schrift(["segoeui.ttf", "arial.ttf"], 30), fill=leise)
    d.line((x, 280, x + 120, 280), fill=gold, width=3)
    d.text((x, 530), "year-in-the-sky.github.io", font=schrift(["segoeui.ttf", "arial.ttf"], 26), fill=leise)
    return im


def main():
    ZIEL.mkdir(exist_ok=True)
    logo = Image.open(LOGO).convert("RGBA").resize((420, 420), Image.LANCZOS)
    basis = grund()
    for typ in TEXTE:
        for lang in ("de", "en"):
            p = ZIEL / f"{typ}_{lang}.png"
            bild(typ, lang, basis, logo).save(p, optimize=True)
            print(p.name, p.stat().st_size // 1024, "kB")


if __name__ == "__main__":
    main()
