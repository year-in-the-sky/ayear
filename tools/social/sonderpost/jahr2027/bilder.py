"""Grafiken zum Jahrespost 2027: je Sprache 4 PNG (1080x1440), aus den Daten der Seite.
Aufruf: python bilder.py [de en ja ru]; danach python bilder.py web fuer die Grafiken der Seite /himmelsjahr-2027/.
Braucht Chrome und Pillow."""
import datetime as dt, json, math, os, random, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
from PIL import Image
from texte import SPR, MON, MON_GEN_RU, N, U, K
HIER = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.normpath(os.path.join(HIER, "../../../../../year-in-the-sky.github.io"))
TZ = ZoneInfo("Europe/Berlin")
CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"
W, H = 1080, 1440
lies = lambda p: json.load(open(os.path.join(WEB, p), encoding="utf-8"))
DAT, HIM = lies("2027/daten/ereignisse_kiel_2027.json")["ereignisse"], lies("2027/daten/HIMMEL_2027.json")
LAND, SOFI = lies("land110.json")["ringe"], lies("2027/karten/SOFI_20270802.geojson")
LAT, LON = math.radians(54.3333), 10.1803
R, D = math.radians, math.degrees


# ---- Astronomie (Positionen aus HIMMEL_2027.json, DE442) ----
def jd(t):
    return t.timestamp() / 86400 + 2440587.5


def lst(t):
    return R((280.46061837 + 360.98564736629 * (jd(t) - 2451545) + LON) % 360)


def altaz(ra, de, t, r=None):
    """Grad -> (Hoehe, Azimut) in rad; r in km: mit Parallaxe"""
    ra, de, s = R(ra), R(de), lst(t)
    x, y, z = math.cos(de) * math.cos(ra - s), math.cos(de) * math.sin(ra - s), math.sin(de)   # x: Meridian, y: Osten
    if r:
        u = math.atan(0.99664719 * math.tan(LAT))
        x, y, z = x * r - 6378.137 * math.cos(u), y * r, z * r - 6356.752 * math.sin(u)
        n = math.sqrt(x * x + y * y + z * z)
        x, y, z = x / n, y / n, z / n
    hoch = x * math.cos(LAT) + z * math.sin(LAT)
    nord = -x * math.sin(LAT) + z * math.cos(LAT)
    return math.asin(hoch), math.atan2(y, nord) % (2 * math.pi)


def ort(k, t):
    b = HIM["koerper"][k]
    f = (jd(t) - b["t0"]) / b["dt"]
    i = int(f)
    f -= i
    m = lambda a: a[i] + f * (a[i + 1] - a[i])
    ra0, ra1 = b["ra"][i], b["ra"][i + 1]
    return ra0 + f * ((ra1 - ra0 + 180) % 360 - 180), m(b["dec"]), m(b["d"])


def sofi(t):
    """(dx, dy, rm) des Mondes in Sonnenradien, oben = Zenit, rechts = Westen (Blick nach Suedosten)"""
    s, m = ort("SONNE", t), ort("MOND", t)
    rs, rmk = s[2], m[2]
    hs, as_ = altaz(s[0], s[1], t, rs)
    hm, am = altaz(m[0], m[1], t, rmk)
    rad_s, rad_m = math.asin(695700 / rs), math.asin(1737.4 / rmk)
    rad_m *= 1 + math.sin(hm) * 6371 / rmk   # etwas groesser, weil naeher
    return (am - as_) * math.cos(hs) / rad_s, (hm - hs) / rad_s, rad_m / rad_s


# ---- Ereigniszeilen ----
def lokal(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(TZ)


def name(i, spr, e=None):
    k = i if i in N else i.rsplit("-", 1)[0]
    if k not in N:
        k = next(x for x in N if i.startswith(x))
    s = N[k][SPR.index(spr)]
    if "{m}" in s:
        m = f"{e['mag']:.1f}".replace("-", "−")
        s = s.replace("{m}", U[spr]["mag"].format(m if spr in ("en", "ja") else m.replace(".", ",")))
    return s


def termin(e, spr):
    """(Monat, Tag-Text, Zeit-Text, zweiter Monat oder None) wie auf der Seite"""
    u, t = U[spr], lokal(e["utc"])
    if e["typ"] == "met" or e.get("art") == "opposition":
        b = lokal(e["beste_zeit"]) if e.get("beste_zeit") else t
        a = (b - dt.timedelta(hours=12)).date()
        z = a + dt.timedelta(days=1)
        strich = "–" if spr == "ja" else "./" if spr == "de" else "/"
        tag = f"{a.day}{strich}{z.day}" + {"de": ".", "ja": "日"}.get(spr, "")
        if a.month != z.month and spr == "ja":
            tag = f"{a.day}–1日"
        zeit = u["ganz"] if e["typ"] == "pla" else u["gegen"].format(uhr(b if e.get("beste_zeit") else t, spr))
        return a.month, tag, zeit, a, z
    tag = f"{t.day}" + {"de": ".", "ja": "日"}.get(spr, "")
    zeit = {"beste_a": u["abend"], "beste_m": u["morgen"]}.get(e.get("art")) or uhr(t, spr, True)
    return t.month, tag, zeit, t.date(), None


def uhr(t, spr, genau=False):
    if spr == "ja":
        return f"{t.hour}:{t.minute:02d}" if genau or t.minute != 0 else f"{t.hour}時"
    if spr == "de" and not genau:   # wie auf der Seite: auf volle Stunde
        return f"{t.hour}:{t.minute:02d}" if t.minute > 45 or 15 < t.minute <= 45 else f"{t.hour} Uhr"
    return f"{t.hour:02d}:{t.minute:02d}"


def runden(e):
    """beste Zeit auf die volle Stunde wie die Seite („gegen 4 Uhr“)"""
    if e["typ"] == "met" and e.get("beste_zeit"):
        t = dt.datetime.fromisoformat(e["beste_zeit"].replace("Z", "+00:00")) + dt.timedelta(minutes=30)
        e = dict(e, beste_zeit=t.replace(minute=0, second=0).isoformat())
    return e


def ist_gold(e):   # Schwellen wie der Himmelsbot
    r, t = e["rang"], e["typ"]
    return r >= .5 or (t in ("fin", "kom") and r >= .3) or (t == "met" and r >= .35)


def auswahl():
    out = []
    for e in DAT:
        a = e.get("art")
        if (e["typ"] in ("met", "pla", "fin", "kom", "beg") or (e["typ"] == "klp" and a == "hell")
                or (e["typ"] == "bed" and a == "mond" and e.get("mag", 9) < 3.3)):
            out.append(runden(e))
        elif a in ("vollmond_super", "vollmond_mini"):
            out.append(dict(e, id="voll-gross" if a == "vollmond_super" else "voll-klein"))
    return out


# ---- Zeichnen ----
CSS = """*{box-sizing:border-box;margin:0;padding:0}html,body{width:1080px;height:1440px;overflow:hidden}
body{background:linear-gradient(#070c18,#0f1a38);color:#eef2fb;position:relative;font-family:"Segoe UI",sans-serif}
body:lang(ja){font-family:"Yu Gothic UI","Yu Gothic",sans-serif}
.gold{color:#e3c07c}.leise{color:#aeb9d2}svg{position:absolute;left:0;top:0}
.k .n:lang(ja){word-break:keep-all}
.marke{position:absolute;display:flex;align-items:center;gap:14px;font-size:29px;font-weight:600}.marke img{width:52px;height:52px}
.fuss{position:absolute;left:56px;right:56px;bottom:30px;display:flex;justify-content:space-between;align-items:center;font-size:25px}
"""
LOGO = "file:///" + os.path.join(WEB, "logo.svg").replace("\\", "/")


def seite(spr, css, rumpf):
    return f'<!DOCTYPE html><html lang="{spr}"><meta charset="utf-8"><style>{CSS}{css}</style><body>{rumpf}</body></html>'


def sterne_deko(n, saat, h=H):
    z = random.Random(saat)
    return "".join(f'<circle cx="{z.randrange(W)}" cy="{z.randrange(h)}" r="{z.choice((.8, 1, 1.4))}" fill="#dfe7ff" opacity="{z.choice((.2, .35, .5))}"/>' for _ in range(n))


def fuss(spr):
    u = "year-in-the-sky.github.io" + ("" if spr == "de" else "/en")
    return f'<div class="fuss"><span class="marke" style="position:static"><img src="{LOGO}">Year in the Sky</span><span class="gold">{u}</span></div>'


def himmel(spr, W=W, H=H, cy=800, hz=1180, F=640, maske=True, namen=True):
    """SVG: Sternenhimmel ueber Kiel am 1.1.2027 um 0 Uhr, Blick nach Suedosten, darunter die Foerde (hz = Horizont)"""
    u, t = U[spr], dt.datetime(2026, 12, 31, 23, 0, tzinfo=dt.timezone.utc)
    az0, h0, cx = R(143), R(34), W / 2

    def p(ra, de):
        h, a = altaz(ra, de, t)
        c = math.sin(h0) * math.sin(h) + math.cos(h0) * math.cos(h) * math.cos(a - az0)
        if c < -.2:
            return None
        k = 2 / (1 + c) * F / 1.0
        return (cx + k * math.cos(h) * math.sin(a - az0),
                cy - k * (math.cos(h0) * math.sin(h) - math.sin(h0) * math.cos(h) * math.cos(a - az0)), h)
    s = ['<defs><linearGradient id="hg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#050914"/><stop offset=".55" stop-color="#101f49"/><stop offset=".8" stop-color="#2b3f7a"/><stop offset=".86" stop-color="#6a5a86"/></linearGradient>'
         '<linearGradient id="wg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#26315f"/><stop offset="1" stop-color="#070c18"/></linearGradient>'
         '<linearGradient id="vg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000"/><stop offset=".27" stop-color="#333"/><stop offset=".36" stop-color="#fff"/></linearGradient>'
         '<mask id="vm"><rect width="' + f'{W}" height="{H}' + '" fill="url(#vg)"/></mask>'
         '<radialGradient id="gl"><stop offset="0" stop-color="#fff" stop-opacity=".9"/><stop offset=".25" stop-color="#ffe9b8" stop-opacity=".4"/><stop offset="1" stop-color="#ffe9b8" stop-opacity="0"/></radialGradient></defs>',
         f'<rect width="{W}" height="{H}" fill="url(#hg)"/><g{" mask=" + chr(34) + "url(#vm)" + chr(34) if maske else ""}>']
    pos = {}
    for ra, de, v, bv, hip in HIM["sterne"]:
        q = p(ra, de)
        if q:
            pos[hip] = q
    for a, b in HIM["linien"]:
        if a in pos and b in pos and abs(pos[a][0] - pos[b][0]) < 500:
            s.append(f'<line x1="{pos[a][0]:.0f}" y1="{pos[a][1]:.0f}" x2="{pos[b][0]:.0f}" y2="{pos[b][1]:.0f}" stroke="#9fc1ff" stroke-opacity=".33" stroke-width="1.6"/>')
    for ra, de, v, bv, hip in HIM["sterne"]:
        q = pos.get(hip)
        bv = .5 if bv is None else bv
        if q and -50 < q[0] < W + 50 and q[1] < hz:
            f = "#cfe0ff" if bv < .2 else "#fff" if bv < .8 else "#ffe2b5" if bv < 1.4 else "#ffc79a"
            r = max(.8, 5.6 - .95 * v)
            if v < 1.3:
                s.append(f'<circle cx="{q[0]:.0f}" cy="{q[1]:.0f}" r="{r * 4:.0f}" fill="url(#gl)" opacity=".5"/>')
            s.append(f'<circle cx="{q[0]:.1f}" cy="{q[1]:.1f}" r="{r:.1f}" fill="{f}" opacity="{1 if v < 3.5 else .75}"/>')
    s.append("</g>")
    txt = lambda x, y, w, k="", a="start", g=26: f'<text x="{x:.0f}" y="{y:.0f}" font-size="{g}" text-anchor="{a}" fill="{k or "#b9c8ea"}">{w}</text>'
    for k, wort, farbe in () if not namen else (("JUPITER", u["jup"], "#ffe2a8"), ("MARS", u["mars"], "#ff9c74")):
        b = ort(k, t)
        q = p(b[0], b[1])
        s.append(f'<circle cx="{q[0]:.0f}" cy="{q[1]:.0f}" r="44" fill="url(#gl)"/><circle cx="{q[0]:.0f}" cy="{q[1]:.0f}" r="9" fill="{farbe}"/>'
                 + f'<text x="{q[0] + 24:.0f}" y="{q[1] + 10:.0f}" font-size="32" font-weight="700" fill="{farbe}">{wort}</text>')
    if namen:
        q = pos[32349]; s.append(txt(q[0] + 22, q[1] + 32, u["sir"]))
        q = pos[26311]; s.append(txt(q[0] - 60, q[1] + 70, u["ori"], a="end"))
        q = pos[49669]; s.append(txt(q[0] - 60, q[1] - 20, u["leo"], a="end"))
        if W < 1500:   # im breiten Bild stiesse der Name an die Jahreszahl
            q = pos[37826]; s.append(txt(q[0] + 170, q[1] + 140, u["gem"], a="middle"))
    # Horizont: Foerde mit Silhouetten
    dx = (W - 1080) / 2   # Motive in der Mitte, Land ueber die ganze Breite
    z = random.Random(5)
    land = f"M0 {hz} L0 {hz - 34} " + " ".join(f"L{x} {hz - 26 - 14 * math.sin(x / 130) - z.random() * 9:.0f}" for x in range(20, W + 1, 20)) + f" L{W} {hz} Z"
    s.append("".join(feuerwerk(*f) for f in ((345 + dx, hz - 118, 52, "#ffd98a", 1), (815 + dx, hz - 105, 60, "#ff9fb0", 2), (712 + dx, hz - 82, 34, "#a9d0ff", 3))))
    s.append(f'<path d="{land}" fill="#0a1022"/>')
    # Marine-Ehrenmal Laboe (vereinfacht) und Portalkran
    s.append(f'<path transform="translate({dx} 0)" d="M905 {hz - 20} C930 {hz - 60} 940 {hz - 100} 944 {hz - 142} L958 {hz - 142} L964 {hz - 20} Z" fill="#0a1022"/>')
    lt = hz - 22   # Leuchtturm links
    s.append(f'<g transform="translate({dx} 0)"><path d="M150 {lt} L160 {lt - 96} L184 {lt - 96} L194 {lt} Z" fill="#dfe6f6"/><path d="M153.300 {lt - 32} L190.700 {lt - 32} L187 {lt - 64} L157 {lt - 64} Z" fill="#b8433f"/>'
             f'<rect x="154" y="{lt - 102}" width="36" height="7" fill="#0a1022"/><rect x="162" y="{lt - 122}" width="20" height="20" fill="#ffe9a8"/><path d="M158 {lt - 122} L172 {lt - 140} L186 {lt - 122} Z" fill="#b8433f"/>'
             f'<circle cx="172" cy="{lt - 112}" r="60" fill="url(#gl)"/></g>')
    for x in range(30, W, 37):
        s.append(f'<circle cx="{x + z.randrange(20)}" cy="{hz - 12 - z.randrange(14)}" r="2" fill="#ffd98a" opacity=".85"/>')
    s.append(f'<rect y="{hz}" width="{W}" height="{H - hz}" fill="url(#wg)"/>')
    for i in range(60):
        y = hz + 6 + z.random() ** 1.6 * 70
        s.append(f'<rect x="{z.randrange(W - 20)}" y="{y:.0f}" width="{z.randrange(14, 60)}" height="2" fill="#ffd98a" opacity="{z.choice((.12, .2, .3))}"/>')
    s.append(f'<g transform="translate({dx} 0)"><path fill="#0a1022" d="M520 {hz + 26} L640 {hz + 26} L622 {hz + 42} L538 {hz + 42} Z"/><path d="M578 {hz + 20} L578 {hz - 96} L634 {hz + 14} Z" fill="#e8edf9"/><path d="M572 {hz + 20} L572 {hz - 80} L528 {hz + 14} Z" fill="#c3cde6"/></g>')
    return "".join(s)


def bild1(spr):
    u, s = U[spr], himmel(spr)
    g = {"de": 82, "en": 82, "ja": 82, "ru": 82}[spr]
    css = f""".jahr{{position:absolute;top:92px;width:100%;text-align:center;font:200 270px/1 "Segoe UI Light","Segoe UI";letter-spacing:10px;color:#fff;text-shadow:0 0 60px #7fa6ff88}}
.gr{{position:absolute;top:50px;width:100%;text-align:center;font-size:{g}px;line-height:1.15;font-weight:600;white-space:nowrap}}
.un{{position:absolute;top:392px;width:100%;text-align:center;font-size:33px;color:#dbe4f8}}.hi{{position:absolute;bottom:116px;width:100%;text-align:center;font-size:25px;color:#c5cfe6}}
.alle{{position:absolute;bottom:0}}"""
    return seite(spr, css, f'<svg width="1080" height="1440">{s}</svg><div class="gr gold">{u["gruss"]}</div><div class="jahr" style="top:140px;font-size:236px">2027</div>'
                 f'<div class="un">{u["unter"]}</div><div class="hi">{u["himmel"]}</div>{fuss(spr)}')


def feuerwerk(x, y, r, f, saat):
    z, s = random.Random(saat), []
    for i in range(28):
        w = 2 * math.pi * i / 28
        l = r * (.75 + .3 * z.random())
        a, b = math.cos(w), math.sin(w)
        s.append(f'<path d="M{x + a * l * .3:.0f} {y + b * l * .3:.0f} Q{x + a * l * .8:.0f} {y + b * l * .8:.0f} {x + a * l:.0f} {y + b * l + 9:.0f}" stroke="{f}" stroke-width="2" fill="none" opacity=".75"/><circle cx="{x + a * l:.0f}" cy="{y + b * l + 9:.0f}" r="2.6" fill="{f}"/>')
    return "".join(s)


def sonne(cx, cy, r, t, i):
    dx, dy, rm = sofi(t)
    return (f'<circle cx="{cx}" cy="{cy}" r="{r * 1.5:.0f}" fill="url(#sg)"/><clipPath id="c{i}"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#sf)"/><circle cx="{cx + dx * r:.1f}" cy="{cy - dy * r:.1f}" r="{rm * r:.1f}" fill="#0a1226" clip-path="url(#c{i})"/>')


def symbol(k):
    s = {"meteor": '<path d="M12 78 L62 34" stroke="url(#mg)" stroke-width="5" stroke-linecap="round"/><circle cx="64" cy="32" r="6" fill="#fff"/><path d="M34 92 L70 62" stroke="url(#mg)" stroke-width="3"/><circle cx="71" cy="61" r="3.5" fill="#fff"/><path d="M6 40 L34 16" stroke="url(#mg)" stroke-width="3"/><circle cx="35" cy="15" r="3.5" fill="#fff"/>',
         "jupiter": '<clipPath id="jc"><circle cx="50" cy="50" r="36"/></clipPath><g clip-path="url(#jc)"><rect width="100" height="100" fill="#ead7b5"/><rect y="28" width="100" height="9" fill="#b98a5e"/><rect y="42" width="100" height="5" fill="#d3b18a"/><rect y="56" width="100" height="10" fill="#a87350"/><rect y="74" width="100" height="6" fill="#cba981"/><ellipse cx="64" cy="66" rx="9" ry="5" fill="#c4573b"/></g><circle cx="4" cy="50" r="2.5" fill="#fff"/><circle cx="96" cy="50" r="2.5" fill="#fff"/>',
         "mars": '<circle cx="50" cy="50" r="32" fill="#d9683c"/><path d="M26 54 Q40 42 54 54 T80 50 Q78 66 62 66 Q40 70 26 54Z" fill="#8f3d22" opacity=".7"/><ellipse cx="50" cy="20.5" rx="10" ry="3" fill="#fff"/>',
         "mofi": '<defs><linearGradient id="mf" x1=".5" y1="0" x2=".5" y2="1"><stop offset="0" stop-color="#6d7387"/><stop offset=".5" stop-color="#dfe3ec"/><stop offset="1" stop-color="#f5f6f9"/></linearGradient></defs><circle cx="50" cy="50" r="34" fill="url(#mf)"/><circle cx="40" cy="58" r="7" fill="#b9bfcd" opacity=".7"/><circle cx="60" cy="44" r="9" fill="#a9afbf" opacity=".6"/><circle cx="60" cy="68" r="5" fill="#b9bfcd" opacity=".7"/>',
         "plejaden": '<path d="M44 14 A36 36 0 1 0 44 86 A46 46 0 0 1 44 14Z" fill="#e8ebf3"/>' + "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#bcd4ff"/>' for x, y, r in ((62, 50, 5.5), (82, 46, 4), (80, 36, 2.8), (56, 32, 4), (48, 44, 3.6), (52, 62, 3.8), (44, 30, 2.6))),
         "saturn": '<ellipse cx="50" cy="50" rx="47" ry="11" fill="none" stroke="#cdb482" stroke-width="6" transform="rotate(-14 50 50)"/><circle cx="50" cy="50" r="24" fill="#ead29a"/><path d="M26.5 55 A24 24 0 0 1 26 46 L74 40 A24 24 0 0 1 74 46Z" fill="#d1b174" opacity=".6"/><path d="M4.4 61.4 A47 11 -14 0 0 95.6 38.6" fill="none" stroke="#e0c997" stroke-width="6"/>'}[k]
    return f'<svg viewBox="0 0 100 100" width="104" height="104" style="position:static;flex:none"><defs><linearGradient id="mg" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#9fc1ff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient></defs>{s}</svg>'


def karte(x0, y0, b, h, u):
    lo0, lo1, la1 = -17, 50, 61
    f = b / (lo1 - lo0)
    p = lambda lo, la: f"{x0 + (lo - lo0) * f:.1f} {y0 + (la1 - la) * f * 1.28:.1f}"
    s = [f'<clipPath id="kc"><rect x="{x0}" y="{y0}" width="{b}" height="{h}" rx="16"/></clipPath><g clip-path="url(#kc)"><rect x="{x0}" y="{y0}" width="{b}" height="{h}" fill="#0b1430"/>']
    for r in LAND:
        s.append('<path d="M' + "L".join(p(r[i], r[i + 1]) for i in range(0, len(r), 2)) + 'Z" fill="#2c3b63" stroke="#4a5d8f" stroke-width="1"/>')
    for o in SOFI["ordner"]:
        for e in o["geojson"]["features"]:
            g, st = e["geometry"], e["properties"].get("stil")
            if st == "zone":
                s.append('<path d="M' + "L".join(p(*q[:2]) for q in g["coordinates"][0]) + 'Z" fill="#e3c07c" fill-opacity=".8"/>')
            elif st == "mitte" and g["type"] == "LineString":
                s.append('<path d="M' + "L".join(p(*q[:2]) for q in g["coordinates"]) + '" fill="none" stroke="#5a3a00" stroke-width="2"/>')
    kx, ky = map(float, p(10.18, 54.33).split())
    s.append(f'<circle cx="{kx}" cy="{ky}" r="7" fill="#ff7d6b" stroke="#fff" stroke-width="2"/><text x="{kx + 14}" y="{ky + 9}" font-size="27" font-weight="700" fill="#fff">{ {"ja": "キール", "ru": "Киль"}.get(u, "Kiel")}</text>')
    s.append(f'<text x="{x0 + 18}" y="{y0 + h - 18}" font-size="26" font-weight="600" fill="#e3c07c">{U[u]["total"]}</text></g><rect x="{x0}" y="{y0}" width="{b}" height="{h}" rx="16" fill="none" stroke="#3a4a72"/>')
    return "".join(s)


def lang_termin(e, spr):
    m, tag, zeit, a, z = termin(e, spr)
    if spr == "ja":
        return (f"{a.month}月{a.day}日～{z.day}日" if z else f"{a.month}月{a.day}日") + f"　{zeit}"
    mo = MON_GEN_RU[m - 1] if spr == "ru" else MON[spr][m - 1] + ("." if spr == "de" and m in (1, 2, 4, 8, 9, 10, 11, 12) else "")
    return f"{tag} {mo}, {zeit}" + (" Uhr" if spr == "de" and ":" in zeit else "")


def bild2(spr):
    u, tz = U[spr], lambda h, m: dt.datetime(2027, 8, 2, h, m, tzinfo=TZ)
    mx = max((tz(10, 20) + dt.timedelta(minutes=i) for i in range(100)), key=groesse)
    print(spr, "SoFi gerechnet: Maximum", mx.strftime("%H:%M"), "Groesse %.3f" % groesse(mx), "10:18 %.3f 12:05 %.3f" % (groesse(tz(10, 18)), groesse(tz(12, 5))))
    s = ['<defs><radialGradient id="sg"><stop offset=".6" stop-color="#ffcf6b" stop-opacity=".55"/><stop offset="1" stop-color="#ffcf6b" stop-opacity="0"/></radialGradient><radialGradient id="sf"><stop offset="0" stop-color="#fff3cf"/><stop offset=".8" stop-color="#ffd261"/><stop offset="1" stop-color="#f5a93a"/></radialGradient></defs>', sterne_deko(110, 3)]
    s.append(sonne(262, 470, 118, tz(11, 10), 9))
    for i, (h, m) in enumerate(((10, 30), (10, 50), (11, 30), (11, 50))):
        x = 105 + i * 105
        s.append(sonne(x, 672, 30, tz(h, m), i) + f'<text x="{x}" y="736" font-size="23" text-anchor="middle" fill="#c5cfe6">{h}:{m}</text>')
    s.append(f'<text x="262" y="626" font-size="0"></text>' + karte(500, 316, 524, 424, spr))
    kar = []
    alle = {e["id"]: e for e in auswahl()}
    for i, sy, *zus in K:
        e = alle.get(i) or next(e for k, e in alle.items() if k.startswith(i))
        kar.append(f'<div class="k">{symbol(sy)}<div><div class="d">{lang_termin(e, spr)}</div><div class="n">{name(e["id"], spr, e)}</div><div class="z">{zus[SPR.index(spr)]}</div></div></div>')
    kl = {"ru": 23, "ja": 23}.get(spr, 25)
    css = f"""h1{{position:absolute;left:56px;top:34px;font-size:40px;font-weight:600}}h2{{position:absolute;left:56px;top:92px;font-size:{58 if spr != "ru" else 54}px;line-height:1.2;white-space:nowrap}}
.t{{position:absolute;left:56px;top:174px;right:40px;font-size:29px;line-height:1.42}}
.g{{position:absolute;left:40px;right:40px;top:766px;display:grid;grid-template-columns:1fr 1fr;gap:14px}}
.k{{display:flex;gap:14px;align-items:center;background:#16213f;border:1px solid #33436e;border-left:6px solid #c9a86a;border-radius:12px;height:130px;padding:0 10px 0 12px}}
.d{{font-size:23px;color:#e3c07c;font-weight:600;white-space:nowrap}}.n{{font-size:{kl}px;font-weight:700;line-height:1.18}}.z{{font-size:21px;color:#c0cae2;line-height:1.25}}"""
    return seite(spr, css, f'<svg width="1080" height="1440">{"".join(s)}</svg><h1 class="gold">{u["h2"]}</h1><h2>{u["sofi"]}: <span style="font-weight:400;font-size:.68em">{u["sofidat"]}</span></h2>'
                 f'<div class="t">{u["sofitxt"]}<br>{u["sofimax"]}<br><b style="color:#ff9f93">{u["filter"]}</b></div><div class="g">{"".join(kar)}</div>{fuss(spr)}')


def groesse(t):
    dx, dy, rm = sofi(t)
    return (1 + rm - math.hypot(dx, dy)) / 2


def bild34(spr, teil):
    u = U[spr]
    mon = range(1, 7) if teil == 3 else range(7, 13)
    z = {m: [] for m in mon}
    for e in auswahl():
        m, tag, zeit, a, _ = termin(e, spr)
        if m in z:
            nein = e["sicht"] == "nein"
            if spr == "de" and ":" in zeit and zeit[0].isdigit():
                pass
            z[m].append((a, zeit, f'<div class="r{" x" if nein else ""}"><span class="t">{tag}</span><span class="n">{"<i>★</i>" if ist_gold(e) else ""}{name(e["id"], spr, e)}</span><span class="z">{u["nicht"] if nein else zeit}</span></div>'))
    mo = {m: ([], []) for m in mon}
    for e in DAT:
        if e["typ"] == "mond" and lokal(e["utc"]).month in mo:
            a = e["art"]
            if a == "neumond" or a.startswith("vollmond"):
                mo[lokal(e["utc"]).month][a != "neumond"].append(str(lokal(e["utc"]).day) + (".," if spr == "de" else ","))
    b = []
    for m in mon:
        zeilen = "".join(x[2] for x in sorted(z[m], key=lambda x: x[0])) or f'<div class="r x"><span class="n">{u["nichts"]}</span></div>'
        n, v = (" ".join(q).rstrip(",") for q in mo[m])
        b.append(f'<section><div class="m"><b>{MON[spr][m - 1]}</b><div class="p"><span><em class="nm"></em>{n}</span><span><em class="vm"></em>{v}</span></div></div><div class="l">{zeilen}</div></section>')
    n = sum(len(v) for v in z.values())
    print(spr, teil, "Zeilen", n)
    css = f"""h1{{position:absolute;left:44px;top:30px;font-size:46px;font-weight:600;white-space:nowrap}}
.leg{{position:absolute;left:46px;top:98px;font-size:23px;display:flex;gap:30px;color:#c5cfe6;align-items:center}}.leg span{{display:flex;align-items:center;gap:9px}}
em{{display:inline-block;width:19px;height:19px;border-radius:50%;border:2px solid #dfe5f3;flex:none}}.vm{{background:#fff3cf;border-color:#fff3cf}}.nm{{background:#0a1022}}i{{font-style:normal;color:#e3c07c;margin-right:7px}}
main{{position:absolute;left:36px;right:36px;top:136px;height:1080px;display:flex;flex-direction:column;justify-content:space-between}}
section{{display:flex;border:1px solid #2c3b63;background:#111b36;border-radius:12px;overflow:hidden}}.m{{width:138px;background:#1b2a52;padding:4px 0 4px 14px;flex:none;display:flex;flex-direction:column;justify-content:center}}
.m b{{font-size:34px;line-height:1.1}}.p{{font-size:21px;color:#d5ddef;line-height:1.2}}.p span{{display:flex;align-items:center;gap:7px;white-space:nowrap}}.p em{{width:15px;height:15px}}
.l{{flex:1;padding:3px 16px 5px 12px}}.r{{display:flex;font-size:{27 if spr != "ja" else 26}px;line-height:{31 if teil == 3 else 32}px;white-space:nowrap}}.t{{width:{102 if spr != "ja" else 116}px;color:#e3c07c;font-weight:600;flex:none}}.n{{flex:1}}.z{{color:#c5cfe6;text-align:right}}.x,.x .t,.x .z{{color:#a9b5d0}}
.u{{position:absolute;left:44px;right:44px;top:1226px;font-size:22px;line-height:1.35;color:#c5cfe6}}.u b{{color:#eef2fb}}"""
    return seite(spr, css, f'<svg width="1080" height="1440">{sterne_deko(14, teil, 130)}</svg><h1>{u["j1" if teil == 3 else "j2"]}</h1><div class="leg"><span><i style="margin:0">★</i>{u["hoehe"]}</span><span><em class="nm"></em>{u["neu"]}</span><span><em class="vm"></em>{u["voll"]}</span></div>'
                 f'<main>{"".join(b)}</main><div class="u">{u["zeiten"]}<br><b>{u["mehr1"]}</b> {u["mehr2"]}</div>{fuss(spr)}')


def chrome(html, z, W=W, H=H):
    """HTML als PNG nach z"""
    q = os.path.join(os.environ.get("BILD_TMP") or HIER, os.path.basename(z) + ".html")
    with open(q, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as prof:   # eigenes Profil: parallele Laeufe stoeren sich nicht
        subprocess.run([CHROME, "--headless=new", "--hide-scrollbars", "--allow-file-access-from-files", f"--user-data-dir={prof}",
                        "--no-first-run", f"--window-size={W},{H}", f"--screenshot={z}", "file:///" + q.replace("\\", "/")],
                       check=True, capture_output=True, timeout=60)
    im = Image.open(z).convert("RGB")
    assert im.size == (W, H), im.size
    return im


def rendern(spr, nr, wort, html):
    z = os.path.join(HIER, f"{nr}_{wort}_{spr}.png")
    chrome(html, z).save(z)
    assert os.path.getsize(z) < 976_000, z   # Grenze von Bluesky
    return f"{os.path.basename(z)} {os.path.getsize(z) // 1024} KB"


SOFI_DEFS = ('<defs><radialGradient id="sg"><stop offset=".6" stop-color="#ffcf6b" stop-opacity=".55"/><stop offset="1" stop-color="#ffcf6b" stop-opacity="0"/></radialGradient>'
             '<radialGradient id="sf"><stop offset="0" stop-color="#fff3cf"/><stop offset=".8" stop-color="#ffd261"/><stop offset="1" stop-color="#f5a93a"/></radialGradient></defs>')


def web():
    """Grafiken der Beitragsseite /himmelsjahr-2027/ nach build/site/himmelsjahr/ (vorher die PNG der Posts bauen)"""
    ziel = os.path.normpath(os.path.join(HIER, "../../../../site/himmelsjahr"))
    os.makedirs(ziel, exist_ok=True)
    tmp = os.environ.get("BILD_TMP") or HIER
    auf = [("start", 1600, 560, seite("de", "html,body{width:1600px;height:560px}", f'<svg width="1600" height="560">{himmel("de", 1600, 560, 230, 450, 560, False, False)}</svg>'))]
    for spr in ("de", "en"):
        for n, b, h, cy, hz, F in (("breit", 1600, 900, 430, 770, 560), ("hoch", 900, 1300, 640, 1120, 560)):
            auf.append((f"held_{n}_{spr}", b, h, seite(spr, f"html,body{{width:{b}px;height:{h}px}}", f'<svg width="{b}" height="{h}">{himmel(spr, b, h, cy, hz, F, False)}</svg>')))
        u = U[spr]
        auf.append((f"og_{spr}", 1200, 630, seite(spr, "html,body{width:1200px;height:630px}.a{position:absolute;width:100%;text-align:center}",
            f'<svg width="1200" height="630">{himmel(spr, 1200, 630, 330, 530, 400, False, False)}<defs><linearGradient id="og" x1="0" y1="0" x2="0" y2="1"><stop offset=".45" stop-color="#050914" stop-opacity=".72"/><stop offset="1" stop-color="#050914" stop-opacity="0"/></linearGradient></defs><rect width="1200" height="520" fill="url(#og)"/></svg>'
            f'<div class="a gold" style="top:22px;font-size:56px;font-weight:600">{u["gruss"]}</div><div class="a" style="top:78px;font:200 170px/1.1 Segoe UI Light">2027</div>'
            f'<div class="a" style="top:268px;font-size:31px">{u["unter"]}</div><div class="a" style="bottom:14px;font-size:28px;font-weight:600">Year in the Sky</div>')))
    def eins(a):
        n, b, h, html = a
        im = chrome(html, os.path.join(tmp, n + ".png"), b, h)
        if n.startswith("og"):
            im.save(os.path.join(ziel, n + ".png"), optimize=True)
        else:
            im.save(os.path.join(ziel, n + ".webp"), quality=84, method=6)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(eins, auf))
    for spr in SPR:
        for n in ("1_titel", "2_hoehepunkte", "3_jan-jun", "4_jul-dez"):
            Image.open(os.path.join(HIER, f"{n}_{spr}.png")).convert("RGB").save(os.path.join(ziel, f"{n}_{spr}.webp"), quality=86, method=6)
    svg = lambda n, s: open(os.path.join(ziel, n), "w", encoding="utf-8", newline="\n").write(s + "\n")
    tz = lambda h, m: dt.datetime(2027, 8, 2, h, m, tzinfo=TZ)
    for spr in ("de", "en"):
        s = SOFI_DEFS + sonne(262, 190, 126, tz(11, 10), 9)
        for i, (h, m) in enumerate(((10, 30), (10, 50), (11, 30), (11, 50))):
            s += sonne(90 + i * 115, 415, 32, tz(h, m), i) + f'<text x="{90 + i * 115}" y="483" font-size="25" text-anchor="middle" fill="#c5cfe6">{h}:{m}</text>'
        svg(f"sofi_{spr}.svg", f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 524 500" font-family="Segoe UI,system-ui,sans-serif">{s}</svg>')
        svg(f"karte_{spr}.svg", f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 524 424" font-family="Segoe UI,system-ui,sans-serif">{karte(0, 0, 524, 424, spr)}</svg>')
    for k in dict.fromkeys(x[1] for x in K):
        svg(f"sym_{k}.svg", symbol(k).replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1).replace(' style="position:static;flex:none"', ""))
    print(sum(os.path.getsize(os.path.join(ziel, f)) for f in os.listdir(ziel)) // 1024, "KB in", ziel)


if __name__ == "__main__" and sys.argv[1:] == ["web"]:
    web()
elif __name__ == "__main__":
    auftr = [(spr, nr, w, f()) for spr in sys.argv[1:] or SPR for nr, w, f in (
        (1, "titel", lambda: bild1(spr)), (2, "hoehepunkte", lambda: bild2(spr)),
        (3, "jan-jun", lambda: bild34(spr, 3)), (4, "jul-dez", lambda: bild34(spr, 4)))]
    with ThreadPoolExecutor(4) as pool:
        print("\n".join(pool.map(lambda a: rendern(*a), auftr)))
