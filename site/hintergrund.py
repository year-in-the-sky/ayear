"""Erzeugt hintergrund.svg: ruhiger Seitenhintergrund für Himmelsjahr / Year in the Sky.

Motive (alle berechnet, nichts übernommen):
- Sternfeld (fester Zufallssamen)
- Himmelskugel in Orthographischer Projektion mit Äquatorgitter und Ekliptik (ε = 23,44°)
- Keplerellipse (e = 0,6) mit Brennpunkt und flächengleichen Sektoren gleicher Zeit
  (Kepler-Gleichung M = E − e sin E numerisch gelöst)
- Analemma aus Zeitgleichung und Sonnendeklination (NOAA/Almanach-Näherung)
- Mondphasenreihe (Terminator als Ellipsenbogen)
- Nebel als überlappende Ellipsen mit Radialverläufen (ohne Filter), Ringnebel,
  Spiralgalaxie aus zwei logarithmischen Spiralen (Steigung 15°)
- Orion aus J2000-Örtern (RA/Dek), helle Sterne mit vier Beugungsspitzen
- schematische Planeten: Jupiter mit Bändern und Galileischen Monden, Saturn mit
  Ring vorn/hinten und Cassini-Teilung, Mars, Venus
- einige Wellenlinien und Formeln als SVG-Text in generischer Serifenschrift

Aufruf: python hintergrund.py  -> schreibt hintergrund.svg neben dieses Skript.
"""
import math
import random
from pathlib import Path

B, H = 1600, 1000          # viewBox
TINTE = "#1d2a4a"           # dunkles Blaugrau (Textfarbe der Seite, leicht blauer)
BLAU = "#1747a6"            # Linkfarbe der Seite
WARM = "#a8701a"            # Ekliptik/Sonne, passend zu .lbl.zeit
SCHRIFT = "Georgia,'Times New Roman',serif"

teile = []


def f(x):
    """Kurze Zahl für das SVG."""
    s = f"{x:.1f}"
    return s[:-2] if s.endswith(".0") else s


def pfad(punkte, zu=False):
    if not punkte:
        return ""
    d = "M" + " ".join(f"{f(x)},{f(y)}" for x, y in punkte)
    return d + ("Z" if zu else "")


# --------------------------------------------------------------- Definitionen
ROSE = "#a8506a"            # gedämpftes Emissionsrot
defs = [
    # Nebel: weiche Radialverläufe, keine Filter (billig beim Scrollen)
    f'<radialGradient id="nb"><stop offset="0" stop-color="{BLAU}" stop-opacity=".09"/>'
    f'<stop offset="1" stop-color="{BLAU}" stop-opacity="0"/></radialGradient>',
    f'<radialGradient id="nw"><stop offset="0" stop-color="{WARM}" stop-opacity=".09"/>'
    f'<stop offset="1" stop-color="{WARM}" stop-opacity="0"/></radialGradient>',
    f'<radialGradient id="nr"><stop offset="0" stop-color="{ROSE}" stop-opacity=".08"/>'
    f'<stop offset="1" stop-color="{ROSE}" stop-opacity="0"/></radialGradient>',
    # Ringnebel: innen hohl, Ring, außen auslaufend
    f'<radialGradient id="rn"><stop offset=".45" stop-color="{BLAU}" stop-opacity=".02"/>'
    f'<stop offset=".72" stop-color="{ROSE}" stop-opacity=".22"/>'
    f'<stop offset="1" stop-color="{ROSE}" stop-opacity="0"/></radialGradient>',
    # Sternglanz
    f'<radialGradient id="gl"><stop offset="0" stop-color="{BLAU}" stop-opacity=".22"/>'
    f'<stop offset="1" stop-color="{BLAU}" stop-opacity="0"/></radialGradient>',
    # Planeten (Licht von links oben)
    '<radialGradient id="pj" fx=".35" fy=".3"><stop offset="0" stop-color="#efe6d4"/>'
    '<stop offset="1" stop-color="#c7ad86"/></radialGradient>',
    '<radialGradient id="ps" fx=".35" fy=".3"><stop offset="0" stop-color="#f0e8d2"/>'
    '<stop offset="1" stop-color="#c9b07c"/></radialGradient>',
    '<radialGradient id="pm" fx=".35" fy=".3"><stop offset="0" stop-color="#e3b9a0"/>'
    '<stop offset="1" stop-color="#b56a44"/></radialGradient>',
    '<radialGradient id="pv" fx=".35" fy=".3"><stop offset="0" stop-color="#f6f1e4"/>'
    '<stop offset="1" stop-color="#d6c7a2"/></radialGradient>',
    '<radialGradient id="gk"><stop offset="0" stop-color="#c9a873" stop-opacity=".35"/>'
    '<stop offset="1" stop-color="#c9a873" stop-opacity="0"/></radialGradient>',
    # heller Stern mit Glanz und vier Beugungsspitzen (Einheitsgröße, skaliert per use)
    f'<g id="st"><circle r="7" fill="url(#gl)"/>'
    f'<path d="M0,-11L.45,0 0,11 -.45,0ZM-11,0L0,.45 11,0 0,-.45Z" fill="{TINTE}" fill-opacity=".28"/>'
    f'<circle r="1.5" fill="{TINTE}" fill-opacity=".45"/></g>',
]

# -------------------------------------------------------------------- Nebel
# (cx, cy, rx, ry, Drehung, Verlauf) – mehrere überlappende Ellipsen je Wolke
nebel = [
    # warme Wolke links unten (hinter Formeln/Saturn)
    (150, 770, 200, 110, -15, "nw"), (230, 720, 120, 70, 25, "nw"), (90, 830, 110, 60, 10, "nr"),
    # bläuliche Reflexionswolke rechts oben (um Orion und Analemma)
    (1440, 330, 190, 130, 20, "nb"), (1520, 260, 110, 80, -30, "nb"), (1370, 400, 90, 60, 0, "nr"),
    # schwacher Schleier rechts unten
    (1500, 820, 150, 90, -20, "nb"),
]
g = []
for cx, cy, rx, ry, rot, ver in nebel:
    g.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" transform="rotate({rot} {cx} {cy})" fill="url(#{ver})"/>')
teile.append("".join(g))

# ---------------------------------------------------------------- Sternfeld
rnd = random.Random(1609)  # Astronomia nova
sterne = []
for _ in range(420):
    x, y = rnd.uniform(0, B), rnd.uniform(0, H)
    m = rnd.random() ** 3              # viele schwache, wenige helle
    r = 0.5 + 1.5 * m
    o = 0.10 + 0.22 * m
    sterne.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill-opacity="{o:.2f}"/>')
teile.append(f'<g fill="{TINTE}">' + "".join(sterne) + "</g>")

# ------------------------------------------------- Himmelskugel (orthographisch)
KX, KY, KR = 230, 390, 190
NEIG = math.radians(25)    # Blick leicht von oben auf den Himmelsnordpol
DREH = math.radians(-20)


def proj(ra, dec):
    """Kugelpunkt (ra, dec im Bogenmaß) -> (x, y, sichtbar)."""
    x = math.cos(dec) * math.cos(ra + DREH)
    y = math.cos(dec) * math.sin(ra + DREH)
    z = math.sin(dec)
    # Drehung um die x-Achse (Neigung zum Betrachter)
    y2 = y * math.cos(NEIG) - z * math.sin(NEIG)
    z2 = y * math.sin(NEIG) + z * math.cos(NEIG)
    return KX + KR * x, KY - KR * z2, y2 < 0   # y2 < 0: Vorderseite


def kurve(pkt_fn, n=180):
    """Zerlegt eine Kurve in sichtbare und verdeckte Teilstücke."""
    vorn, hinten, akt, sicht_alt = [], [], [], None
    for i in range(n + 1):
        x, y, s = pkt_fn(i / n)
        if sicht_alt is not None and s != sicht_alt:
            (vorn if sicht_alt else hinten).append(akt)
            akt = [akt[-1]]
        akt.append((x, y))
        sicht_alt = s
    (vorn if sicht_alt else hinten).append(akt)
    return vorn, hinten


vorn_d, hinten_d = [], []
for dec in range(-60, 61, 30):
    v, h = kurve(lambda t, d=dec: proj(2 * math.pi * t, math.radians(d)))
    vorn_d += v
    hinten_d += h
for ra in range(0, 180, 30):
    # Meridian als voller Großkreis durch beide Pole (ra und ra + 180°)
    def meridian(t, a=math.radians(ra)):
        th = 2 * math.pi * t
        return proj(a + (math.pi if math.cos(th) < 0 else 0), math.asin(math.sin(th)))
    v, h = kurve(meridian)
    vorn_d += v
    hinten_d += h

# Ekliptik: Großkreis, um ε gegen den Äquator geneigt
EPS = math.radians(23.44)


def ekl(t):
    lam = 2 * math.pi * t
    ra = math.atan2(math.sin(lam) * math.cos(EPS), math.cos(lam))
    dec = math.asin(math.sin(EPS) * math.sin(lam))
    return proj(ra, dec)


ev, eh = kurve(ekl, 240)

g = [f'<g fill="none" stroke="{BLAU}" stroke-width="0.9">']
g.append(f'<circle cx="{KX}" cy="{KY}" r="{KR}" stroke-opacity=".22" stroke-width="1.2"/>')
g.append(f'<path d="{" ".join(pfad(p) for p in hinten_d)}" stroke-opacity=".07" stroke-dasharray="3 4"/>')
g.append(f'<path d="{" ".join(pfad(p) for p in vorn_d)}" stroke-opacity=".16"/>')
g.append(f'<path d="{" ".join(pfad(p) for p in eh)}" stroke="{WARM}" stroke-opacity=".12" stroke-dasharray="3 4"/>')
g.append(f'<path d="{" ".join(pfad(p) for p in ev)}" stroke="{WARM}" stroke-opacity=".30" stroke-width="1.4"/>')
# Himmelspol und Ekliptikpol
px, py, _ = proj(0, math.pi / 2)
g.append(f'<circle cx="{f(px)}" cy="{f(py)}" r="2.2" fill="{BLAU}" fill-opacity=".3" stroke="none"/>')
g.append("</g>")
g.append(f'<g font-family="{SCHRIFT}" font-style="italic" fill="{TINTE}" fill-opacity=".30" font-size="15">'
         f'<text x="{f(px + 8)}" y="{f(py - 6)}">P</text>'
         f'<text x="{KX + KR - 30}" y="{KY + KR - 40}" fill="{WARM}" fill-opacity=".5">ε = 23,44°</text></g>')
teile.append("".join(g))

# ------------------------------------------------------------ Keplerellipse
EX, EY = 1360, 640         # Mittelpunkt
A, E = 190, 0.6
BB = A * math.sqrt(1 - E * E)
FX = EX + A * E            # Brennpunkt (Sonne), rechts


def kepler(M):
    Ee = M
    for _ in range(30):
        Ee -= (Ee - E * math.sin(Ee) - M) / (1 - E * math.cos(Ee))
    return Ee


def bahn(Ee):
    return EX + A * math.cos(Ee), EY - BB * math.sin(Ee)


N = 12                      # 12 gleiche Zeitschritte
bahnpkt = [bahn(kepler(2 * math.pi * k / N)) for k in range(N)]
g = [f'<g stroke="{BLAU}" fill="none">']
# Sektoren: abwechselnd leicht gefüllt
for k in range(0, N, 2):
    E1, E2 = kepler(2 * math.pi * k / N), kepler(2 * math.pi * (k + 1) / N)
    bogen = [bahn(E1 + (E2 - E1) * s / 24) for s in range(25)]
    g.append(f'<path d="M{f(FX)},{EY} L{pfad(bogen)[1:]}Z" fill="{BLAU}" fill-opacity=".045" stroke="none"/>')
g.append(f'<ellipse cx="{EX}" cy="{EY}" rx="{A}" ry="{f(BB)}" stroke-opacity=".28" stroke-width="1.3"/>')
g.append('<path d="' + " ".join(f"M{f(FX)},{EY}L{f(x)},{f(y)}" for x, y in bahnpkt)
         + '" stroke-opacity=".13" stroke-width=".8"/>')
# Achsen und zweiter Brennpunkt
g.append(f'<path d="M{EX - A - 20},{EY}H{EX + A + 20}M{EX},{f(EY - BB - 14)}V{f(EY + BB + 14)}" '
         f'stroke-opacity=".10" stroke-dasharray="2 4"/>')
g.append(f'<circle cx="{f(EX - A * E)}" cy="{EY}" r="2" stroke-opacity=".3"/>')
g.append("</g>")
g.append(f'<circle cx="{f(FX)}" cy="{EY}" r="6" fill="{WARM}" fill-opacity=".35"/>')
for x, y in bahnpkt:
    g.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="2" fill="{BLAU}" fill-opacity=".3"/>')
g.append(f'<g font-family="{SCHRIFT}" font-style="italic" fill="{TINTE}" fill-opacity=".32" font-size="16">'
         f'<text x="{f(EX - A / 2 - 6)}" y="{EY - 8}">a</text>'
         f'<text x="{EX + 6}" y="{f(EY - BB / 2)}">b</text>'
         f'<text x="{f(FX - 4)}" y="{EY + 24}">F</text></g>')
teile.append("".join(g))

# ------------------------------------------------------------------ Analemma
AX, AY, AS = 1540, 345, 3.6   # Ort und Maßstab (px pro Grad)
ana = []
for n in range(0, 366, 2):
    L = (280.460 + 0.9856474 * n) % 360
    gm = math.radians((357.528 + 0.9856003 * n) % 360)
    lam = math.radians(L + 1.915 * math.sin(gm) + 0.020 * math.sin(2 * gm))
    eps = math.radians(23.439)
    ra = math.degrees(math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam))) % 360
    dec = math.degrees(math.asin(math.sin(eps) * math.sin(lam)))
    eot = (L - ra + 180) % 360 - 180          # Grad; 1° = 4 min
    ana.append((AX - eot * AS * 2.2, AY - dec * AS))   # x gestreckt für Lesbarkeit der Acht
g = [f'<path d="{pfad(ana, True)}" fill="none" stroke="{WARM}" stroke-opacity=".32" stroke-width="1.3"/>']
g.append(f'<path d="M{AX},{f(AY - 26 * AS)}V{f(AY + 26 * AS)}M{AX - 50},{AY}H{AX + 50}" '
         f'stroke="{TINTE}" stroke-opacity=".10" stroke-dasharray="2 4"/>')
g.append(f'<text x="{AX - 20}" y="{f(AY - 27 * AS)}" font-family="{SCHRIFT}" font-style="italic" '
         f'font-size="14" fill="{TINTE}" fill-opacity=".30">δ⊙, Δt</text>')
teile.append("".join(g))

# --------------------------------------------------------------- Mondphasen
MX0, MY, MR, MD = 26, 930, 11, 31
g = [f'<g stroke="{TINTE}" stroke-opacity=".22" stroke-width=".9">']
for k in range(8):
    cx = MX0 + k * MD
    ph = 2 * math.pi * k / 8            # 0 = Neumond
    g.append(f'<circle cx="{cx}" cy="{MY}" r="{MR}" fill="none"/>')
    if k == 0:
        continue
    # beleuchteter Teil: Rand-Halbkreis + Terminator (Ellipse mit Halbachse |cos ph|·R)
    rx = abs(math.cos(ph)) * MR
    seite = 1 if k <= 4 else 0          # Halbkreis rechts (zunehmend) oder links
    if k == 4:
        g.append(f'<circle cx="{cx}" cy="{MY}" r="{MR}" fill="{WARM}" fill-opacity=".20" stroke="none"/>')
        continue
    sweep_rand = 1 if seite else 0
    # Terminator: bei Sichel (cos>0) zur hellen Seite gewölbt, bei Dreiviertel zur dunklen
    gibbous = math.cos(ph) < 0
    sweep_term = (1 if gibbous else 0) if seite else (0 if gibbous else 1)
    d = (f"M{cx},{MY - MR}A{MR},{MR} 0 0 {sweep_rand} {cx},{MY + MR}"
         f"A{f(rx)},{MR} 0 0 {sweep_term} {cx},{MY - MR}Z")
    g.append(f'<path d="{d}" fill="{WARM}" fill-opacity=".20" stroke="none"/>')
g.append("</g>")
teile.append("".join(g))

# ------------------------------------------------------------- Wellenlinien
wellen = []
for j, (amp, lam, phi, y0, op) in enumerate([(14, 260, 0, 965, .10), (9, 173, 1.1, 975, .08), (20, 410, 2.2, 955, .06)]):
    pts = [(x, y0 + amp * math.sin(2 * math.pi * x / lam + phi)) for x in range(400, B + 1, 8)]
    wellen.append(f'<path d="{pfad(pts)}" fill="none" stroke="{BLAU}" stroke-opacity="{op}" stroke-width="1"/>')
teile.append("".join(wellen))

# ------------------------------------------------------------------ Formeln
formeln = [
    (30, 632, 20, "T² / a³ = 4π² / G M"),
    (30, 664, 18, "F = G m₁m₂ / r²"),
    (30, 694, 16, "M = E − e sin E"),
    (1270, 905, 18, "r = a(1 − e²) / (1 + e cos ν)"),
    (1290, 478, 16, "dA/dt = const."),
]
g = [f'<g font-family="{SCHRIFT}" font-style="italic" fill="{TINTE}" fill-opacity=".26">']
for x, y, s, t in formeln:
    g.append(f'<text x="{x}" y="{y}" font-size="{s}">{t}</text>')
g.append("</g>")
teile.append("".join(g))

# ---------------------------------------------------------- Spiralgalaxie
# zwei logarithmische Spiralarme r = a·e^(bθ), Steigungswinkel 15°, schräg gesehen
GX, GY, GNEIG, GDREH = 285, 800, 0.5, math.radians(-30)
bsp = math.tan(math.radians(15))


def gal(r, th):
    x, y = r * math.cos(th), r * math.sin(th) * GNEIG
    return (GX + x * math.cos(GDREH) - y * math.sin(GDREH),
            GY + x * math.sin(GDREH) + y * math.cos(GDREH))


arme = []
for arm in (0, math.pi):
    arme.append([gal(4 * math.exp(bsp * t / 30 * 3 * math.pi), t / 30 * 3 * math.pi + arm) for t in range(31)])
d = " ".join(pfad(a) for a in arme)
g = [f'<ellipse cx="{GX}" cy="{GY}" rx="58" ry="30" transform="rotate(-30 {GX} {GY})" fill="url(#nb)"/>',
     f'<g fill="none" stroke="{BLAU}" stroke-linecap="round">'
     f'<path d="{d}" stroke-opacity=".05" stroke-width="7"/>'
     f'<path d="{d}" stroke-opacity=".10" stroke-width=".9"/></g>',
     f'<ellipse cx="{GX}" cy="{GY}" rx="13" ry="7" transform="rotate(-30 {GX} {GY})" fill="url(#gk)"/>']
teile.append("".join(g))

# -------------------------------------------------------------- Ringnebel
teile.append(f'<ellipse cx="1560" cy="868" rx="17" ry="13" transform="rotate(25 1560 868)" fill="url(#rn)"/>'
             f'<circle cx="1560" cy="868" r=".9" fill="{TINTE}" fill-opacity=".4"/>')

# ------------------------------------------------------- Orion (J2000-Örter)
# (Name, RA in h, Dek in °, Helligkeit mag)
ORION = {
    "Betelgeuse": (5.9195, 7.407, 0.5), "Bellatrix": (5.4189, 6.350, 1.64),
    "Meissa": (5.5853, 9.934, 3.39), "Mintaka": (5.5334, -0.299, 2.23),
    "Alnilam": (5.6036, -1.202, 1.69), "Alnitak": (5.6793, -1.943, 1.77),
    "Saiph": (5.7959, -9.670, 2.09), "Rigel": (5.2423, -8.202, 0.13),
}
LINIEN = [("Betelgeuse", "Meissa"), ("Meissa", "Bellatrix"), ("Betelgeuse", "Bellatrix"),
          ("Betelgeuse", "Alnitak"), ("Bellatrix", "Mintaka"), ("Alnitak", "Alnilam"),
          ("Alnilam", "Mintaka"), ("Alnitak", "Saiph"), ("Mintaka", "Rigel")]
OX, OY, OS, RA0 = 1385, 350, 9.5, 5.6   # Mitte, px pro Grad, Bezugs-RA


def orion(ra, dec):
    # gnomonisch genähert: Osten (größere RA) links, wie am Himmel
    return OX - (ra - RA0) * 15 * math.cos(math.radians(dec)) * OS, OY - dec * OS


op = {n: orion(ra, de) for n, (ra, de, _) in ORION.items()}
g = ['<path d="' + "".join(f"M{f(op[a][0])},{f(op[a][1])}L{f(op[b][0])},{f(op[b][1])}" for a, b in LINIEN)
     + f'" stroke="{BLAU}" stroke-opacity=".14" stroke-width=".8" fill="none"/>']
for n, (ra, de, mag) in ORION.items():
    x, y = op[n]
    if mag < 1:
        farbe = WARM if n == "Betelgeuse" else BLAU
        g.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="9" fill="url(#gl)"/>'
                 f'<use href="#st" transform="translate({f(x)} {f(y)}) scale(.9)"/>'
                 f'<circle cx="{f(x)}" cy="{f(y)}" r="2.2" fill="{farbe}" fill-opacity=".45"/>')
    else:
        g.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(2.6 - 0.45 * mag)}" fill="{TINTE}" fill-opacity=".38"/>')
# Orionnebel M42 im Schwert (RA 5h35,3m, Dek −5,39°)
mx, my = orion(5.588, -5.39)
g.append(f'<ellipse cx="{f(mx)}" cy="{f(my)}" rx="9" ry="6" fill="url(#nr)"/>'
         f'<ellipse cx="{f(mx)}" cy="{f(my)}" rx="4" ry="3" fill="{ROSE}" fill-opacity=".10"/>')
teile.append("".join(g))

# ------------------------------------------------ helle Sterne mit Spitzen
hell = [(70, 150, 1.0), (500, 215, .8), (84, 560, 1.1), (335, 600, .8), (1585, 600, .9),
        (1235, 815, 1.0), (700, 150, .6), (980, 185, .6), (36, 865, .8), (1270, 250, .7),
        (860, 600, .5), (1585, 960, .7)]
teile.append("".join(f'<use href="#st" transform="translate({x} {y}) scale({s})"/>' for x, y, s in hell))

# --------------------------------------------------------------- Planeten
PLAN = 'fill-opacity=".55"'
g = []
# Jupiter mit Bändern und den vier Galileischen Monden in einer Reihe
JX, JY, JR = 1330, 180, 21
g.append(f'<clipPath id="jc"><circle cx="{JX}" cy="{JY}" r="{JR}"/></clipPath>')
g.append(f'<circle cx="{JX}" cy="{JY}" r="{JR}" fill="url(#pj)" {PLAN}/>')
baender = [(-12, 2.2), (-6, 3.6), (5, 4.0), (12, 2.0)]
g.append(f'<g clip-path="url(#jc)" fill="#9a7a52" fill-opacity=".16">'
         + "".join(f'<ellipse cx="{JX}" cy="{JY + dy}" rx="{JR + 2}" ry="{h}"/>' for dy, h in baender)
         + f'<ellipse cx="{JX + 7}" cy="{JY + 7}" rx="3.2" ry="1.9" fill="#a8506a" fill-opacity=".45"/></g>')
for dx, r in [(-78, 2.1), (-40, 1.9), (44, 2.6), (96, 2.4)]:
    g.append(f'<circle cx="{JX + dx}" cy="{JY}" r="{r}" fill="{TINTE}" fill-opacity=".32"/>')
# Mars und Venus als kleine Scheiben
g.append(f'<circle cx="1572" cy="172" r="6.5" fill="url(#pm)" {PLAN}/>')
g.append(f'<circle cx="310" cy="690" r="8" fill="url(#pv)" fill-opacity=".7"/>')
# Saturn: Ring hinten, Kugel, Ring vorn
SX, SY = 118, 800
ro, ri, sk = (56, 15.5), (35, 9.5), (45.5, 12.4)


def ringhaelfte(oben):
    s1, s2 = (1, 0) if oben else (0, 1)
    return (f"M{-ro[0]},0A{ro[0]},{ro[1]} 0 0 {s1} {ro[0]},0L{ri[0]},0"
            f"A{ri[0]},{ri[1]} 0 0 {s2} {-ri[0]},0Z")


ring = f'fill="#b99a62" fill-opacity=".26"'
cass = f'fill="none" stroke="#f7f8fb" stroke-opacity=".7" stroke-width="1.1"'
g.append(f'<g transform="translate({SX} {SY}) rotate(-16)">'
         f'<path d="{ringhaelfte(True)}" {ring}/>'
         f'<path d="M{-sk[0]},0A{sk[0]},{sk[1]} 0 0 1 {sk[0]},0" {cass}/>'
         f'<circle r="20" fill="url(#ps)" {PLAN}/>'
         f'<ellipse cy="-6" rx="19" ry="2.2" fill="#9a7a52" fill-opacity=".10"/>'
         f'<path d="{ringhaelfte(False)}" {ring}/>'
         f'<path d="M{-sk[0]},0A{sk[0]},{sk[1]} 0 0 0 {sk[0]},0" {cass}/></g>')
teile.append("".join(g))

# -------------------------------------------------------------------- Datei
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {B} {H}" width="{B}" height="{H}" '
       f'preserveAspectRatio="xMidYMid slice">'
       f'<defs>{"".join(defs)}</defs>'
       f'<rect width="{B}" height="{H}" fill="#f7f8fb"/>'
       + "".join(teile) + "</svg>\n")
ziel = Path(__file__).with_name("hintergrund.svg")
with open(ziel, "w", encoding="utf-8", newline="\n") as fh:
    fh.write(svg)
print(ziel, len(svg.encode("utf-8")), "Bytes")
