"""Logo-Entwuerfe Year in the Sky: drei Bildmarken als SVG plus Uebersicht (HTML)."""
import math, random, sys, os

AUS = sys.argv[1]
os.makedirs(AUS, exist_ok=True)

NACHT = "#101a33"
TIEF = "#070c18"
GOLD = "#c9a86a"
HELLGOLD = "#e8cf98"
BLAU = "#9fc1ff"
ROSE = "#e59ab0"
WEISS = "#f3f5fa"


def sterne(n, seed, r_max, cx=256, cy=256, r_kreis=232, ausser=None):
    random.seed(seed)
    out = []
    while len(out) < n:
        x, y = random.uniform(40, 472), random.uniform(40, 472)
        if math.hypot(x - cx, y - cy) > r_kreis - 14:
            continue
        if ausser and ausser(x, y):
            continue
        r = random.choice([1.2, 1.4, 1.8, 2.2, r_max])
        o = random.choice([.45, .6, .75, .9])
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{WEISS}" opacity="{o}"/>')
    return "".join(out)


def stern4(x, y, s, farbe):
    """vierzackiger Funkelstern"""
    k = s * .22
    return (f'<path d="M{x},{y - s} Q{x + k},{y - k} {x + s},{y} Q{x + k},{y + k} {x},{y + s} '
            f'Q{x - k},{y + k} {x - s},{y} Q{x - k},{y - k} {x},{y - s}Z" fill="{farbe}"/>')


def mond(cx, cy, r, k, hell, dunkel, zunehmend=True):
    """Mondphase: k = beleuchteter Anteil 0..1"""
    s = 1 if zunehmend else 0
    rx = abs(1 - 2 * k) * r
    innen = 1 - s if k < .5 else s
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{dunkel}"/>'
            f'<path d="M{cx},{cy - r} A{r},{r} 0 0 {s} {cx},{cy + r} A{rx:.2f},{r} 0 0 {innen} {cx},{cy - r}Z" fill="{hell}"/>')


def svg(inhalt, clip=True):
    c = ('<defs><clipPath id="k"><circle cx="256" cy="256" r="240"/></clipPath>'
         f'<radialGradient id="g" cx=".5" cy=".35" r=".75"><stop offset="0" stop-color="#1b2a52"/>'
         f'<stop offset="1" stop-color="{TIEF}"/></radialGradient></defs>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512">{c}'
            f'<circle cx="256" cy="256" r="240" fill="url(#g)"/><g clip-path="url(#k)">{inhalt}</g>'
            f'<circle cx="256" cy="256" r="236" fill="none" stroke="{GOLD}" stroke-width="8"/></svg>')


# A: Jahresbahn - Ring mit 12 Monatsstrichen, Sonne oben, Mondsichel, Sterne
def entwurf_a():
    t = [sterne(40, 1, 2.6, ausser=lambda x, y: 120 < math.hypot(x - 256, y - 256) < 180)]
    r = 150
    t.append(f'<circle cx="256" cy="256" r="{r}" fill="none" stroke="{GOLD}" stroke-width="6"/>')
    for i in range(12):
        w = math.radians(i * 30)
        l = 22 if i % 3 == 0 else 13
        x1, y1 = 256 + (r - l / 2) * math.sin(w), 256 - (r - l / 2) * math.cos(w)
        x2, y2 = 256 + (r + l / 2) * math.sin(w), 256 - (r + l / 2) * math.cos(w)
        t.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{GOLD}" '
                 f'stroke-width="{5 if i % 3 == 0 else 3.5}" stroke-linecap="round"/>')
    # Sonne auf der Bahn (Sommersonnenwende, oben rechts)
    w = math.radians(45)
    sx, sy = 256 + r * math.sin(w), 256 - r * math.cos(w)
    t.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="34" fill="{NACHT}"/>')
    t.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="24" fill="{HELLGOLD}"/>')
    for i in range(8):
        v = math.radians(i * 45)
        t.append(f'<line x1="{sx + 30 * math.cos(v):.1f}" y1="{sy + 30 * math.sin(v):.1f}" '
                 f'x2="{sx + 40 * math.cos(v):.1f}" y2="{sy + 40 * math.sin(v):.1f}" stroke="{HELLGOLD}" '
                 f'stroke-width="5" stroke-linecap="round"/>')
    # Mond innen
    t.append(mond(256, 256, 62, .32, WEISS, "#1f2c50"))
    t.append(stern4(318, 200, 13, WEISS))
    return svg("".join(t))


# B: Y-Sternbild - Monogramm aus Sternen und Linien
def entwurf_b():
    P = [(160, 150), (218, 214), (256, 262), (352, 140), (304, 205), (256, 330), (256, 392)]
    kanten = [(0, 1), (1, 2), (3, 4), (4, 2), (2, 5), (5, 6)]
    t = [sterne(55, 7, 2.4, ausser=lambda x, y: any(math.hypot(x - a, y - b) < 26 for a, b in P))]
    # Bogen: Ekliptik
    t.append(f'<path d="M40,330 Q256,160 472,330" fill="none" stroke="{ROSE}" stroke-width="3" '
             f'stroke-dasharray="2 9" stroke-linecap="round" opacity=".8"/>')
    for a, b in kanten:
        (x1, y1), (x2, y2) = P[a], P[b]
        t.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{BLAU}" stroke-width="5" '
                 f'stroke-linecap="round" opacity=".85"/>')
    groesse = [17, 9, 14, 20, 10, 9, 13]
    for (x, y), s in zip(P, groesse):
        t.append(f'<circle cx="{x}" cy="{y}" r="{s * .75 + 6}" fill="{TIEF}"/>')
        t.append(stern4(x, y, s * 1.6, HELLGOLD if s >= 13 else WEISS))
    # kleiner Planet auf der Ekliptik
    t.append(f'<circle cx="402" cy="274" r="9" fill="{ROSE}"/>')
    return svg("".join(t))


# C: Kieler Horizont - Leuchtturm, Mondphasen-Bogen, Wasser
def entwurf_c():
    t = [sterne(45, 3, 2.4, ausser=lambda x, y: y > 330)]
    # Mondphasen im Bogen
    winkel = [-72, -47, -21, 6, 33]
    phase = [.12, .4, .75, 1, .55]
    for i, (wg, k) in enumerate(zip(winkel, phase)):
        w = math.radians(wg)
        x, y = 256 + 185 * math.sin(w), 350 - 185 * math.cos(w)
        r = 27 if k == 1 else 21
        t.append(mond(round(x, 1), round(y, 1), r, k, HELLGOLD if k == 1 else WEISS, "#22305a", zunehmend=i < 3))
    # Wasser
    t.append(f'<rect x="0" y="345" width="512" height="200" fill="{TIEF}"/>')
    for j, yy in enumerate([372, 398, 424]):
        t.append(f'<path d="M{70 + j * 30},{yy} q20,-7 40,0 t40,0 t40,0" fill="none" stroke="{BLAU}" '
                 f'stroke-width="3" stroke-linecap="round" opacity="{.5 - j * .12}"/>')
    # Leuchtturm
    t.append(f'<path d="M418,286 L180,300 L180,330Z" fill="{HELLGOLD}" opacity=".16"/>')
    t.append(f'<path d="M398,347 L405,290 L431,290 L438,347Z" fill="{WEISS}"/>')
    t.append(f'<path d="M401,326 L435,326 L436,338 L400,338Z" fill="#a8506a"/>')
    t.append(f'<path d="M403,304 L433,304 L434,316 L402,316Z" fill="#a8506a"/>')
    t.append(f'<rect x="408" y="273" width="20" height="17" rx="2" fill="{HELLGOLD}"/>')
    t.append(f'<path d="M405,273 L418,258 L431,273Z" fill="{WEISS}"/>')
    t.append(f'<rect x="370" y="345" width="96" height="6" rx="3" fill="{WEISS}" opacity=".9"/>')
    return svg("".join(t))


entw = {"a_jahresbahn": entwurf_a(), "b_sternbild_y": entwurf_b(), "c_kieler_horizont": entwurf_c()}
for n, s in entw.items():
    open(os.path.join(AUS, f"logo_{n}.svg"), "w", encoding="utf-8", newline="\n").write(s)

zeilen = []
for n in entw:
    f = f"logo_{n}.svg"
    zeilen.append(
        f'<div class="z"><div class="n">{n}</div>'
        f'<div class="hell"><img src="{f}" width="200"><img src="{f}" width="64"><img src="{f}" width="32"><img src="{f}" width="16">'
        f'<span class="wort"><img src="{f}" width="44"><b>Year in the Sky</b></span></div>'
        f'<div class="dunkel"><img src="{f}" width="200"><img src="{f}" width="64"><img src="{f}" width="32"><img src="{f}" width="16">'
        f'<span class="wort"><img src="{f}" width="44"><b>Year in the Sky</b></span></div></div>')
html = ('<!DOCTYPE html><meta charset="utf-8"><style>body{margin:0;font-family:system-ui;background:#ccc}'
        '.z{display:flex;align-items:center;gap:0}.n{width:130px;padding:8px;font-size:13px}'
        '.hell,.dunkel{display:flex;align-items:center;gap:18px;padding:14px 18px;width:720px}'
        '.hell{background:#f7f8fb;color:#101a33}.dunkel{background:#0c1222;color:#e3e7f0}'
        '.wort{display:flex;align-items:center;gap:10px;font-family:Georgia,serif;font-size:24px}</style>'
        + "".join(zeilen))
open(os.path.join(AUS, "uebersicht.html"), "w", encoding="utf-8", newline="\n").write(html)
print("ok")
