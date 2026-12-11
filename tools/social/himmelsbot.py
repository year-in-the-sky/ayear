#!/usr/bin/env python3
"""Himmelsbot: postet Ereignisse von Year in the Sky auf Mastodon, Bluesky und X.

Liest die veroeffentlichten Ereignisdaten der Seite (…/<Jahr>/daten/ereignisse_<ort>_<Jahr>.json)
und postet taeglich um 15:30 Uhr hoechstens einen Beitrag je Plattform, mit Screenshot der Himmelskarte:
  - vor dem Beobachtungsfenster eines Hoehepunkts einen eigenen Hinweis
    („Heute Nacht …“, „Heute Abend …“, „Morgen …“; Grundlage ist die beste Beobachtungszeit),
  - sonst montags einen Wochenueberblick „Diese Woche am Himmel“,
  - sonst „Heute Nacht lohnt sich …“: die besten Ziele und die Wolkenlage, gelesen aus /heute/.
Fuer /heute/ und die Bilder braucht es Chrome (headless) und Pillow; ohne Bild wird trotzdem gepostet.
Ohne Zustand: was gepostet wird, folgt allein aus dem Datum. Doppelposts bei wiederholtem Lauf
verhindern ein Idempotency-Key (Mastodon) bzw. ein fester Record-Schluessel (Bluesky).
Jede Plattform ist aktiv, sobald ihre Umgebungsvariablen gesetzt sind.

Umgebung (Zugangsdaten nur als Secret, nie ins Repo):
  MASTODON_INSTANZ      z. B. https://academiccloud.social
  MASTODON_TOKEN        Zugriffstoken mit Recht write:statuses
  BLUESKY_HANDLE        z. B. yearinthesky.bsky.social
  BLUESKY_APP_PASSWORT  App-Passwort (nicht das Kontopasswort)
  X_CLIENT_ID           Client-ID der X-App (OAuth 2.0, oeffentlicher Client)
  X_TOKEN_DATEI         JSON mit Zugangs- und Erneuerungstoken (x_anmelden.py); X laeuft auf dem Wyse

Aufruf:
  himmelsbot.py                     heute (Europe/Berlin), postet
  himmelsbot.py --probe             nur anzeigen, nichts posten
  himmelsbot.py --datum 2027-08-01  so tun, als waere dieser Tag
  himmelsbot.py --probe --von 2027-01-01 --bis 2027-01-31   alle Posts eines Zeitraums anzeigen
Sonst nur Standardbibliothek.
"""
import argparse, datetime as dt, json, os, re, sys, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

SEITE = "https://year-in-the-sky.github.io"
TZ = ZoneInfo("Europe/Berlin")
# je Plattform: Zeichengrenze, Laenge eines Links (None = volle Laenge), Eintraege im Wochenpost, Hashtags
PLATTFORM = {
    "mastodon": dict(max=500, link=23, woche_max=6, tags="#Astronomie #Sternenhimmel #Kiel"),
    "bluesky": dict(max=300, link=None, woche_max=4, tags="#Astronomie #Kiel"),
    "x": dict(max=280, link=23, woche_max=4, tags="#Astronomie #Kiel"),   # X: nur Text (Bilder kosten extra)
}
WOCHENTAG = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MONAT = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
         "Oktober", "November", "Dezember"]
# Hoehepunkt: von der Seite als solcher markiert, oder hoher Rang, oder seltene Art
RANG_HOEHEPUNKT = 0.5
RANG_ART = {"fin": 0.3, "kom": 0.3, "met": 0.35}   # niedrigere Schwelle fuer seltene Arten
# Wochenueberblick: nur ab diesem Rang
RANG_WOCHE = 0.08
JE_TYP = {"trab": 1, "bed": 2}   # Jupitermonde und Sternbedeckungen sonst uebermaechtig

_cache = {}


def seiten(ort, jahr):
    """eigene Ereignisseiten der Seite: {id: {"de": url, "en": url}} aus daten/seiten_<ort>_<jahr>.json"""
    if ("seiten", ort, jahr) not in _cache:
        pfad = f"/{jahr}/" if ort == "kiel" else f"/{ort}/{jahr}/"
        try:
            with urllib.request.urlopen(f"{SEITE}{pfad}daten/seiten_{ort}_{jahr}.json", timeout=30) as r:
                _cache[("seiten", ort, jahr)] = json.load(r).get("seiten", {})
        except (urllib.error.URLError, ValueError):
            _cache[("seiten", ort, jahr)] = {}   # ohne eigene Seiten: Link auf die Jahresseite
    return _cache[("seiten", ort, jahr)]


def lade_jahr(ort, jahr):
    if (ort, jahr) in _cache:
        return _cache[(ort, jahr)]
    pfad = f"/{jahr}/" if ort == "kiel" else f"/{ort}/{jahr}/"
    url = f"{SEITE}{pfad}daten/ereignisse_{ort}_{jahr}.json"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            d = json.load(r)
    except urllib.error.HTTPError as f:
        if f.code == 404:
            d = None
        else:
            raise
    _cache[(ort, jahr)] = (d, pfad)
    return d, pfad


def ortszeit(e):
    """lokaler Zeitpunkt des Ereignisses (Beginn bzw. beste Zeit)"""
    if e.get("ortszeit"):
        return dt.datetime.fromisoformat(e["ortszeit"]).astimezone(TZ)
    for k in ("beste_zeit", "beginn", "mitte", "utc"):
        if isinstance(e.get(k), str) and "T" in e[k]:
            return dt.datetime.fromisoformat(e[k].replace("Z", "+00:00")).astimezone(TZ)
    return None


def lokal(text):
    return dt.datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(TZ)


def beobachtung(e):
    """beste Beobachtungszeit: beste_zeit bzw. hoechster Stand, sonst der nominelle Zeitpunkt"""
    for k in ("beste_zeit", "hoehe_zeit"):
        if isinstance(e.get(k), str) and "T" in e[k]:
            return lokal(e[k])
    return ortszeit(e)


def fenster(e):
    """(Art, Tag des Posts): Posts erscheinen morgens am Tag vor dem Beobachtungsfenster.
    nacht  = Fenster in der kommenden Nacht (nach Mitternacht oder laut Feld 'nacht'),
    abend  = heute Abend ab 18 Uhr, tag = morgen tagsueber oder frueh morgens"""
    b = e["_b"]
    if e.get("nacht"):
        n = dt.date.fromisoformat(e["nacht"])
        return ("abend" if b.date() == n and b.hour >= 18 else "nacht"), n
    if b.hour >= 18:
        return "abend", b.date()
    if b.hour < 6:
        return "nacht", b.date() - dt.timedelta(days=1)
    return "tag", b.date() - dt.timedelta(days=1)


def ereignisse(ort, von, bis):
    """alle sichtbaren Ereignisse, deren beste Beobachtungszeit (lokal) in [von, bis] liegt"""
    out = []
    for jahr in range(von.year, bis.year + 1):
        d, pfad = lade_jahr(ort, jahr)
        if not d:
            continue
        hp = set(d.get("hoehepunkte", []))
        for e in d["ereignisse"]:
            if e.get("sicht") == "nein":
                continue
            if (e.get("typ") == "bed" and e.get("art") != "mond") or (e.get("typ") == "klp" and e.get("art") == "bedeckung"):
                continue          # Kleinplaneten-Bedeckungen: fuer die Allgemeinheit zu speziell
            t, b = ortszeit(e), beobachtung(e)
            if t is None or not (von <= b.date() <= bis):
                continue
            eigene = seiten(ort, jahr).get(e["id"], {}).get("de")
            e = dict(e, _t=t, _b=b, _link=eigene or f"{SEITE}{pfad}#e-{e['id']}",
                     _hp=e["id"] in hp or e.get("rang", 0) >= RANG_ART.get(e.get("typ"), RANG_HOEHEPUNKT))
            out.append(e)
    return sorted(out, key=lambda e: e["_b"])


def laenge(text, pf):
    """Zeichen, wie die Plattform zaehlt"""
    k = PLATTFORM[pf]["link"]
    t = re.sub(r"https?://\S+", "x" * k, text) if k else text
    if pf == "x":   # X zaehlt Zeichen ausserhalb dieser Bereiche doppelt (z. B. • und …)
        return sum(1 if (o := ord(c)) <= 4351 or 8192 <= o <= 8205 or 8208 <= o <= 8223 or 8242 <= o <= 8247
                   else 2 for c in t)
    return len(t)


def ohne_link(text):
    """X: ein Post mit Link kostet ein Vielfaches; die Seite steht dort im Profil"""
    text = re.sub(r"^Alle Ereignisse: https?://\S+$", "Alle Ereignisse: Link im Profil", text, flags=re.M)
    text = re.sub(r"^https?://\S+\n?", "", text, flags=re.M)
    text = re.sub(r"\s*https?://\S+", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def kuerze(satz, frei):
    """Text auf frei Zeichen kuerzen, moeglichst an einem Satzende"""
    if len(satz) <= frei:
        return satz
    teil = satz[:frei - 1]
    p = teil.rfind(". ")
    return teil[:p + 1] if p >= 12 else teil.rstrip() + "…"   # lieber ein ganzer kurzer Satz als ein abgerissener


def zeit_kurz(t):
    return f"{WOCHENTAG[t.weekday()]} {t:%H:%M}"


def nominell(e):
    """Nebeninfo zum nominellen Zeitpunkt, wenn er deutlich von der Beobachtungszeit abweicht"""
    t, b = e["_t"], e["_b"]
    if abs((t - b).total_seconds()) < 45 * 60:
        return ""
    name = ("rechnerisches Maximum" if e.get("typ") == "met" else
            "genaue Opposition" if "-opp" in e["id"] else "genauer Zeitpunkt")
    return f" ({name}: {WOCHENTAG[t.weekday()]} {t.day}. {MONAT[t.month - 1]}, {t:%H:%M} Uhr)"


def post_hoehepunkt(e, pf):
    b, P = e["_b"], PLATTFORM[pf]
    art, tag = fenster(e)
    folge = tag + dt.timedelta(days=1)
    if art == "nacht":
        if tag.month == folge.month:
            wann = f"Heute Nacht ({tag.day}./{folge.day}. {MONAT[folge.month - 1]}), am besten gegen {b:%H:%M} Uhr"
        else:
            wann = f"Heute Nacht ({tag.day}. {MONAT[tag.month - 1]}/{folge.day}. {MONAT[folge.month - 1]}), am besten gegen {b:%H:%M} Uhr"
    elif art == "abend":
        wann = f"Heute Abend, {b:%H:%M} Uhr"
    else:
        wann = f"Morgen{' früh' if b.hour < 9 else ''}, {WOCHENTAG[b.weekday()]} {b.day}. {MONAT[b.month - 1]}, {b:%H:%M} Uhr"
    kopf = f"{wann}, am Himmel über Kiel:\n{e['titel_de']}{nominell(e)}"
    fuss = f"\n\n{e['_link']}\n{P['tags']}"
    frei = P["max"] - laenge(kopf + fuss, pf) - 2
    text = e.get("text_de", "")
    if e.get("typ") == "met":
        # die beste Zeit steht schon in der Kopfzeile; die Rate allgemeinverstaendlich
        text = re.sub(r"^Beste Zeit: [^,]*, etwa \d+ Uhr, ", "", text)
        text = re.sub(r"Zenitstundenrate \d+; unter dunklem Himmel dann höchstens etwa (\d+) je Stunde\.",
                      r"Unter ideal dunklem Himmel bis zu etwa \1 Meteore pro Stunde, in der Stadt deutlich weniger.", text)
        text = text[:1].upper() + text[1:]
    if e.get("hinweis_de"):
        text = f"{text} {e['hinweis_de']}".strip()
    while True:   # X zaehlt manche Zeichen doppelt: notfalls weiter kuerzen
        post = kopf + ("\n\n" + kuerze(text, frei) if text and frei > 40 else "") + fuss
        if laenge(post, pf) <= P["max"] or frei <= 40:
            return post
        frei -= laenge(post, pf) - P["max"]


def post_woche(montag, liste, pf):
    P = PLATTFORM[pf]
    sonntag = montag + dt.timedelta(days=6)
    if montag.month == sonntag.month:
        spanne = f"{montag.day}.–{sonntag.day}. {MONAT[sonntag.month - 1]}"
    else:
        spanne = f"{montag.day}. {MONAT[montag.month - 1]} – {sonntag.day}. {MONAT[sonntag.month - 1]}"
    kopf = f"Diese Woche am Himmel über Kiel ({spanne}):\n"
    jahr = sonntag.year if sonntag.year != montag.year and sonntag.day >= 4 else montag.year
    fuss = f"\nAlle Ereignisse: {SEITE}/{jahr}/\n{P['tags']}"
    start = dt.datetime.combine(montag, dt.time(8, 0), TZ)    # was vor dem Post (07:15) liegt, ist vorbei
    kandidaten = sorted((e for e in liste if e["_b"] >= start and (e.get("rang", 0) >= RANG_WOCHE or e["_hp"])
                         and not (e.get("typ") == "bed" and (e.get("mag") or 0) > 6.5)),
                        key=lambda e: (not e["_hp"], -e.get("rang", 0)))
    wahl, je_typ = [], {}
    for e in kandidaten:          # Abwechslung: je Art hoechstens JE_TYP Eintraege
        if len(wahl) >= P["woche_max"]:
            break
        if je_typ.get(e["typ"], 0) >= JE_TYP.get(e["typ"], 2) and not e["_hp"]:
            continue
        je_typ[e["typ"]] = je_typ.get(e["typ"], 0) + 1
        wahl.append(e)
    zeilen = []
    for e in sorted(wahl, key=lambda e: e["_b"]):
        z = f"• {zeit_kurz(e['_b'])} {e['titel_de']}"
        m = re.match(r"(.*) und (\d+) weiteres? Ereignis(?:se)?$", e["titel_de"])
        if e.get("typ") == "trab" and m and e.get("beginn") and e.get("ende"):
            # Sammeleintrag einer Nacht: Zeitspanne statt einer Uhrzeit, die nur fuers erste Ereignis gilt
            n = int(m.group(2))
            z = (f"• {zeit_kurz(lokal(e['beginn']))}–{lokal(e['ende']):%H:%M} {m.group(1)} "
                 f"(dazu {n} weitere{'s' if n == 1 else ''} Mondereignis{'' if n == 1 else 'se'} in dieser Nacht)")
        if laenge(kopf + "\n".join(zeilen + [z]) + "\n" + fuss, pf) > P["max"]:
            continue
        zeilen.append(z)
    if not zeilen:
        return None
    return kopf + "\n".join(zeilen) + "\n" + fuss


def posts_fuer(tag, pf, ort="kiel"):
    """(schluessel, text) aller Posts, die an diesem Tag faellig sind"""
    out = []
    for e in ereignisse(ort, tag, tag + dt.timedelta(days=1)):
        if e["_hp"] and fenster(e)[1] == tag:
            out.append((f"hp-{ort}-{tag:%Y-%m-%d}-{e['id']}", post_hoehepunkt(e, pf)))
    if tag.weekday() == 0:
        p = post_woche(tag, ereignisse(ort, tag, tag + dt.timedelta(days=6)), pf)
        if p:
            out.append((f"woche-{ort}-{tag:%Y-%m-%d}", p))
    return out


# ---- Abendpost „Heute Nacht lohnt sich“ und Bilder der Seite (headless Chrome) ----
_bilder_lauf = {}
GERAET_TEXT = "eines Dobson-Teleskops 200/1200 mit 25-mm-Okular"   # Standardgeraet von /heute/ (v_dob)


def chrome():
    import shutil
    for p in (os.environ.get("CHROME"), r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser")):
        if p and os.path.exists(p):
            return p
    raise SystemExit("kein Chrome gefunden (Umgebungsvariable CHROME setzen)")


def _chrome(*args):
    import subprocess
    r = subprocess.run([chrome(), "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                        "--virtual-time-budget=25000", *args], capture_output=True, timeout=180)
    return r.stdout.decode("utf-8", errors="replace")


def _text(html):
    import html as h
    return h.unescape(re.sub(r"<[^>]+>", "", html)).strip()


import functools


@functools.lru_cache(maxsize=None)
def heute_seite(tag):
    """liest /heute/ fuer die Nacht ab `tag` (gleiche Rechnung wie die Seite): Ziele und Wolken"""
    dom = _chrome("--window-size=1100,1500", "--dump-dom", f"{SEITE}/heute/?datum={tag:%Y-%m-%d}")
    if "Nacht vom" not in dom:   # Seite nicht fertig gerechnet (Chrome-Fehler, Netz): nicht als „nichts los“ werten
        raise RuntimeError(f"/heute/ nicht geladen ({len(dom)} Zeichen DOM)")
    import html as h
    ziele = []
    for li in re.findall(r'<li id="ziel-\d+" class="heute-ziel">(.*?)</li>', dom, re.S):
        m = re.search(r'<h3><a href="([^"]+)">(.*?)</a> <small class="leise">(.*?)</small>', li, re.S)
        z = re.search(r"<p><b>(.*?)</b>, (.*?) ·", li, re.S)
        if m and z:
            ziele.append(dict(link=urllib.parse.urljoin(f"{SEITE}/heute/", h.unescape(m.group(1))), name=_text(m.group(2)), typ=_text(m.group(3)),
                              zeit=_text(z.group(1)).replace("beste Zeit ", ""), hoch=_text(z.group(2))))
    w = re.search(r'<span class="ampel (\w+)"><span class="punkt"[^>]*>.*?</span>(.*?)</span>', dom, re.S)
    wetter = (w.group(1), _text(w.group(2))) if w else None
    return ziele, wetter


def karten_bild(url, pfad):
    """Screenshot der Himmelskarte, auf die dunkle Kartenflaeche zugeschnitten, 1600x900 PNG"""
    from PIL import Image
    roh = pfad + ".roh.png"
    _chrome("--window-size=1100,1500", "--force-device-scale-factor=1.4545", f"--screenshot={os.path.abspath(roh)}", url)
    im = Image.open(roh).convert("RGB")
    os.remove(roh)
    def lauf(werte):
        """laengste Folge dunkler Pixel; Luecken bis 60 px (Sterne, Beschriftungen) werden ueberbrueckt"""
        best, start, letzt = (0, 0), None, None
        for i, v in enumerate(werte):
            if v < 230:
                if start is None or i - letzt > 60:
                    start = i
                letzt = i
                if letzt - start > best[1] - best[0]:
                    best = (start, letzt)
        return best
    def anteil(punkte):   # 0 = Zeile/Spalte ueberwiegend dunkel (Kartenflaeche), 999 = hell
        return 0 if sum(sum(im.getpixel(p)) < 300 for p in punkte) >= 0.4 * len(punkte) else 999
    xs = range(im.width // 5, im.width * 4 // 5, 16)
    oben, unten = lauf([anteil([(x, y) for x in xs]) for y in range(im.height)])
    mitte = (oben + unten) // 2
    ys = range(oben + (unten - oben) // 5, unten - (unten - oben) // 5, 16)
    links, rechts = lauf([anteil([(x, y) for y in ys]) for x in range(im.width)])
    links, rechts = links + 3, rechts - 2
    if unten - oben < 400 or rechts - links < 800:
        raise RuntimeError("Karte nicht gefunden")
    # ganze Karte (Himmelskreis bzw. Okularfeld, Ort/Zeit und Fotonachweis bleiben), Zoomknoepfe
    # unten rechts uebermalt, seitlich mit Kartenfarbe auf 16:9 aufgefuellt
    from PIL import ImageDraw
    karte = im.crop((links, oben + 2, rechts, unten - 1))
    grund = im.getpixel((links + 5, oben + 5))
    ImageDraw.Draw(karte).rectangle((karte.width - 85, karte.height - 230, karte.width, karte.height), fill=grund)
    out = Image.new("RGB", (round(karte.height * 16 / 9), karte.height), grund)
    out.paste(karte, ((out.width - karte.width) // 2, 0))
    out.resize((1600, 900), Image.LANCZOS).save(pfad, optimize=True)
    return pfad


def datum_lang(t):
    return f"{t.day}. {MONAT[t.month - 1]} {t.year}"


def post_abend(tag, ziele, wetter, pf):
    P, folge = PLATTFORM[pf], tag + dt.timedelta(days=1)
    nacht = (f"{tag.day}./{folge.day}. {MONAT[folge.month - 1]}" if tag.month == folge.month else
             f"{tag.day}. {MONAT[tag.month - 1]}/{folge.day}. {MONAT[folge.month - 1]}")
    kopf = f"Heute Nacht ({nacht}) lohnt sich am Himmel über Kiel:"
    if not wetter:
        wolken = ""
    elif wetter[0] == "gruen":
        wolken = f"\nWolkenvorhersage (DWD): {wetter[1]}."
    else:
        wolken = f"\nWolkenvorhersage (DWD): {wetter[1]}. Falls es aufreißt, lohnt der Blick trotzdem."
    fuss = f"\n\n{SEITE}/heute/\n{P['tags']}"
    for n, mit_hoehe in ((3, True), (3, False), (2, False), (1, False)):
        zeilen = [f"• {z['name']} ({z['typ']}), am besten {z['zeit']} Uhr" + (f", {z['hoch']}" if mit_hoehe else "")
                  for z in ziele[:n]]
        text = kopf + "\n" + "\n".join(zeilen) + wolken + fuss
        if laenge(text, pf) <= P["max"]:
            return text
    return text


def tagesplan(tag, pf, ort="kiel", bilder=True, ordner="."):
    """hoechstens ein Post je Tag und Plattform: Hoehepunkt vor Wochenueberblick vor Abendpost.
    Liefert [(schluessel, text, [bild])] mit bild = {"pfad", "alt"} (leer, wenn kein Bild)."""
    faellig = posts_fuer(tag, pf, ort)
    ziele, wetter = heute_seite(tag) if (bilder or not faellig) else ([], None)
    bild_url, alt = None, None
    if faellig:
        schluessel, text = faellig[0]
        if schluessel.startswith("hp-"):
            e = next(x for x in ereignisse(ort, tag, tag + dt.timedelta(days=2)) if schluessel.endswith(x["id"]))
            b = e["_b"]
            bild_url = (f"{SEITE}/himmel/?ansicht=ganzhimmel&t={b:%Y-%m-%dT%H}:{b.minute // 10 * 10:02d}")
            alt = (f"Ganzhimmelskarte von Year in the Sky für Kiel, {datum_lang(b)}, {b:%H:%M} Uhr, "
                   f"beste Beobachtungszeit ({e['titel_de']}).")
        else:   # Wochenueberblick: der Himmel am Montagabend
            bild_url = f"{SEITE}/himmel/?ansicht=ganzhimmel&t={tag:%Y-%m-%d}T22:00"
            alt = f"Ganzhimmelskarte von Year in the Sky für Kiel, Montag, {datum_lang(tag)}, 22 Uhr."
    else:
        if not ziele:
            return []
        schluessel, text = f"abend-{ort}-{tag:%Y-%m-%d}", post_abend(tag, ziele, wetter, pf)
    if not bild_url and ziele:
        # Bild: das beste Ziel mit Foto (Galaxie, Sternhaufen, Nebel); Planeten zeichnet die Karte
        # nur als Scheibchen, dann lieber der ganze Himmel um 22 Uhr
        z = next((z for z in ziele[:6] if "foto=0" not in z["link"]), None)
        if z:
            bild_url = re.sub(r"&hinweis=[^&]*", "", z["link"])   # ohne Hinweisblase ueber der Karte
            wann = tag + dt.timedelta(days=1) if int(z["zeit"][:2]) < 12 else tag
            alt = (f"Ausschnitt der Himmelskarte von Year in the Sky mit eingeblendeter Aufnahme (DSS) von "
                   f"{z['name']} ({z['typ']}), Gesichtsfeld {GERAET_TEXT}, Kiel, {datum_lang(wann)}, {z['zeit']} Uhr.")
        else:
            bild_url = f"{SEITE}/himmel/?ansicht=ganzhimmel&t={tag:%Y-%m-%d}T22:00"
            alt = f"Ganzhimmelskarte von Year in the Sky für Kiel am {datum_lang(tag)} um 22 Uhr."
    bild = []
    if bilder and bild_url:
        try:
            pfad = os.path.join(ordner, f"bild-{schluessel}.png")
            if pfad not in _bilder_lauf:
                _bilder_lauf[pfad] = karten_bild(bild_url, pfad)
            bild = [{"pfad": _bilder_lauf[pfad], "alt": alt, "url": bild_url}]
        except Exception as f:   # ohne Bild posten statt gar nicht
            print("Bild fehlgeschlagen:", f)
    return [(schluessel, text, bild)]


def anfrage(url, daten=None, kopf=None, json_daten=None):
    kopf = dict(kopf or {}, **{"User-Agent": "year-in-the-sky-himmelsbot"})
    if json_daten is not None:
        daten = json.dumps(json_daten).encode()
        kopf["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=daten, method="POST" if daten else "GET", headers=kopf)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


# ---- Mastodon ----
def poste_mastodon(text, schluessel):
    instanz = os.environ["MASTODON_INSTANZ"].rstrip("/")
    daten = urllib.parse.urlencode({"status": text, "visibility": "public", "language": "de"}).encode()
    r = anfrage(f"{instanz}/api/v1/statuses", daten, {
        "Authorization": f"Bearer {os.environ['MASTODON_TOKEN']}", "Idempotency-Key": schluessel})
    return r.get("url")


# ---- Bluesky ----
BSKY = "https://bsky.social/xrpc"
_B32 = "234567abcdefghijklmnopqrstuvwxyz"
_bsky_sitzung = None


def tid(schluessel):
    """fester Record-Schluessel (TID) aus dem Post-Schluessel: gleicher Post -> gleiche TID,
    ein zweiter Versuch scheitert dann am vorhandenen Record statt doppelt zu posten"""
    m = re.search(r"(\d{4}-\d{2}-\d{2})", schluessel)
    import hashlib
    h = int(hashlib.sha256(schluessel.encode()).hexdigest(), 16)
    basis = dt.datetime.fromisoformat(m.group(1)) if m else dt.datetime(2026, 1, 1)
    us = int(basis.replace(tzinfo=dt.timezone.utc).timestamp() * 1e6) + h % 86_400_000_000
    n = (us << 10) | (h >> 64) % 1024
    return "".join(_B32[(n >> (5 * i)) & 31] for i in range(12, -1, -1))


def facetten(text):
    """Links und Hashtags als anklickbare Facetten (Byte-Positionen in UTF-8)"""
    out = []
    for m in re.finditer(r"https?://\S+|#\w+", text):
        a = len(text[:m.start()].encode())
        b = a + len(m.group().encode())
        if m.group().startswith("#"):
            f = {"$type": "app.bsky.richtext.facet#tag", "tag": m.group()[1:]}
        else:
            f = {"$type": "app.bsky.richtext.facet#link", "uri": m.group()}
        out.append({"index": {"byteStart": a, "byteEnd": b}, "features": [f]})
    return out


# DID des Kontos: bleibt gleich, auch wenn sich das Handle aendert (seit 9.12.2026 year-in-the-sky.github.io)
BSKY_DID = "did:plc:e3bx6go5yfbgrwfbhvs4sb6q"


def bsky_anmelden():
    """Anmeldung mit dem Handle aus BLUESKY_HANDLE, ersatzweise mit der DID (falls das Handle veraltet ist)"""
    pw = os.environ["BLUESKY_APP_PASSWORT"]
    try:
        return anfrage(f"{BSKY}/com.atproto.server.createSession",
                       json_daten={"identifier": os.environ["BLUESKY_HANDLE"], "password": pw})
    except Exception as f:
        print("Bluesky-Anmeldung mit Handle fehlgeschlagen, nehme DID:", f)
        return anfrage(f"{BSKY}/com.atproto.server.createSession", json_daten={"identifier": BSKY_DID, "password": pw})


def poste_bluesky(text, schluessel):
    global _bsky_sitzung
    if _bsky_sitzung is None:
        _bsky_sitzung = bsky_anmelden()
    s = _bsky_sitzung
    link = next(iter(re.findall(r"https?://\S+", text)), None)
    post = {"$type": "app.bsky.feed.post", "text": text, "langs": ["de"], "facets": facetten(text),
            "createdAt": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")}
    if link:
        post["embed"] = {"$type": "app.bsky.embed.external", "external": {
            "uri": link, "title": "Year in the Sky – Himmelsjahr Norddeutschland",
            "description": "Himmelsereignisse 2026–2040 für Kiel und Norddeutschland"}}
    try:
        r = anfrage(f"{BSKY}/com.atproto.repo.createRecord", kopf={"Authorization": f"Bearer {s['accessJwt']}"},
                    json_daten={"repo": s["did"], "collection": "app.bsky.feed.post", "rkey": tid(schluessel),
                                "record": post})
    except urllib.error.HTTPError as f:
        rumpf = f.read().decode(errors="replace")
        if f.code == 400 and "already exists" in rumpf.lower():
            return "schon vorhanden"
        raise SystemExit(f"Bluesky {f.code}: {rumpf}")
    return r.get("uri")


# ---- X ----
# OAuth 2.0 (neue X-Apps haben kein OAuth 1.0a mehr): das Zugangstoken gilt rund 2 h, das Erneuerungstoken
# wird bei jeder Erneuerung ersetzt. Beide liegen in X_TOKEN_DATEI (JSON, nur auf dem Wyse, nie im Repo);
# angelegt einmalig mit x_anmelden.py.
X_TOKEN_URL = "https://api.x.com/2/oauth2/token"


def x_zugang():
    import time
    pfad = os.environ["X_TOKEN_DATEI"]
    with open(pfad, encoding="utf-8") as f:
        t = json.load(f)
    if t.get("access_token") and t.get("expires_at", 0) > time.time() + 120:
        return t["access_token"]
    daten = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": t["refresh_token"],
                                    "client_id": os.environ["X_CLIENT_ID"]}).encode()
    r = anfrage(X_TOKEN_URL, daten, {"Content-Type": "application/x-www-form-urlencoded"})
    neu = {"access_token": r["access_token"], "refresh_token": r.get("refresh_token", t["refresh_token"]),
           "expires_at": int(time.time()) + int(r.get("expires_in", 7200))}
    tmp = pfad + ".neu"   # sofort sichern: das alte Erneuerungstoken gilt ab jetzt nicht mehr
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(neu, f)
    os.chmod(tmp, 0o600)
    os.replace(tmp, pfad)
    return neu["access_token"]


# Exitcodes fuer x_lauf.py (Wyse): ob ein Fehlschlag spaeter am Tag wiederholt werden darf
X_SPAETER = 75      # sicher nichts gepostet (Daten, Token, 429, 5xx vor Annahme): spaeter noch einmal
X_UNKLAR = 2        # Verbindung waehrend des Postens gerissen: vielleicht gepostet, also nicht wiederholen
X_ENDGUELTIG = 78   # Anmeldung ungueltig oder kein Guthaben: heute nicht mehr, Thomas muss handeln


class XFehler(Exception):
    def __init__(self, text, code):
        super().__init__(text)
        self.code = code


def x_gepostet_datei():
    return os.path.join(os.path.dirname(os.environ["X_TOKEN_DATEI"]), "x_gepostet.json")


def x_schon_gepostet(schluessel):
    try:
        with open(x_gepostet_datei(), encoding="utf-8") as f:
            return json.load(f).get(schluessel)
    except (OSError, ValueError, AttributeError):
        return None


def x_merke_gepostet(schluessel, url):
    pfad = x_gepostet_datei()
    try:
        with open(pfad, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    d[schluessel] = url
    d = dict(sorted(d.items())[-60:])   # nur die letzten Wochen behalten
    with open(pfad + ".neu", "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)
    os.replace(pfad + ".neu", pfad)


def x_bild(zugang, bild):
    """Bild hochladen (braucht den Bereich media.write) und Alt-Text setzen; liefert die Media-ID.
    Scheitert das, postet der Aufrufer ohne Bild: ein Post ohne Bild ist besser als keiner."""
    kopf = {"Authorization": f"Bearer {zugang}"}
    rumpf, typ = multipart({"media_category": "tweet_image"}, "media", bild["pfad"])
    r = anfrage("https://api.x.com/2/media/upload", rumpf, dict(kopf, **{"Content-Type": typ}))
    mid = (r.get("data") or {}).get("id") or r.get("media_id_string")
    if not mid:
        raise ValueError(f"keine Media-ID: {str(r)[:200]}")
    try:
        anfrage("https://api.x.com/2/media/metadata", kopf=kopf,
                json_daten={"id": mid, "metadata": {"alt_text": {"text": bild["alt"][:1000]}}})
    except Exception as f:  # noqa: BLE001  Bild ohne Alt-Text ist noch brauchbar
        print("X-Alt-Text fehlgeschlagen:", f)
    return mid


def poste_x(text, schluessel, bilder=()):
    url = "https://api.x.com/2/tweets"
    vorher = x_schon_gepostet(schluessel)
    if vorher:   # auch wenn sich der Text seitdem geaendert hat (Wolkenampel): nie zweimal je Schluessel
        return f"schon vorhanden: {vorher}"
    try:
        zugang = x_zugang()
    except urllib.error.HTTPError as f:
        rumpf = f.read().decode(errors="replace")[:300]
        code = X_ENDGUELTIG if f.code in (400, 401) else X_SPAETER
        raise XFehler(f"X-Anmeldung {f.code}: {rumpf}" + (" (x_anmelden.py erneut ausfuehren)" if code == X_ENDGUELTIG else ""), code)
    except Exception as f:  # noqa: BLE001  Netz beim Erneuern: noch nichts gepostet
        raise XFehler(f"X-Anmeldung: {f}", X_SPAETER)
    post = {"text": text}
    if bilder:
        try:
            post["media"] = {"media_ids": [x_bild(zugang, bilder[0])]}
        except urllib.error.HTTPError as f:
            hinweis = " (Token ohne media.write? x_anmelden.py erneut ausfuehren)" if f.code in (401, 403) else ""
            print(f"X-Bild fehlgeschlagen ({f.code}: {f.read().decode(errors='replace')[:200]}){hinweis}; poste ohne Bild")
        except Exception as f:  # noqa: BLE001
            print(f"X-Bild fehlgeschlagen ({f}); poste ohne Bild")
    try:
        r = anfrage(url, kopf={"Authorization": f"Bearer {zugang}"}, json_daten=post)
    except urllib.error.HTTPError as f:   # X hat geantwortet: der Post ist sicher nicht angenommen
        rumpf = f.read().decode(errors="replace")[:300]
        if f.code == 403 and "duplicate" in rumpf.lower():   # X lehnt gleichen Text ab: lief schon einmal
            x_merke_gepostet(schluessel, "duplicate")
            return "schon vorhanden"
        code = X_ENDGUELTIG if f.code in (401, 402, 403) else X_SPAETER
        raise XFehler(f"X {f.code}: {rumpf}", code)
    except Exception as f:  # noqa: BLE001  Zeitueberschreitung/Abbruch: Ausgang offen
        raise XFehler(f"X: Verbindung beim Posten abgebrochen ({f}); vielleicht gepostet, keine Wiederholung", X_UNKLAR)
    link = f"https://x.com/i/status/{r['data']['id']}"
    x_merke_gepostet(schluessel, link)
    return link


# ---- Sonderpost: einmaliger Beitrag mit Bildern aus einer JSON-Datei ----
def bildgroesse(pfad):
    with open(pfad, "rb") as f:
        kopf = f.read(24)
    if kopf[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit(f"kein PNG: {pfad}")
    return int.from_bytes(kopf[16:20], "big"), int.from_bytes(kopf[20:24], "big")


def multipart(felder, datei_feld, pfad):
    grenze = "----himmelsbot" + os.urandom(8).hex()
    teile = []
    for k, v in felder.items():
        teile.append(f'--{grenze}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    with open(pfad, "rb") as f:
        inhalt = f.read()
    teile.append(f'--{grenze}\r\nContent-Disposition: form-data; name="{datei_feld}"; '
                 f'filename="{os.path.basename(pfad)}"\r\nContent-Type: image/png\r\n\r\n'.encode() + inhalt + b"\r\n")
    teile.append(f"--{grenze}--\r\n".encode())
    return b"".join(teile), f"multipart/form-data; boundary={grenze}"


def mastodon_schon_da(instanz, kopf, erste_zeile):
    """Idempotency-Key gilt bei Mastodon nur kurz; daher zusaetzlich die eigenen letzten Beitraege pruefen"""
    try:
        ich = anfrage(f"{instanz}/api/v1/accounts/verify_credentials", kopf=kopf)
    except urllib.error.HTTPError as f:
        if f.code != 403:
            raise
        print("Hinweis: Token ohne read:accounts, Doppelpost-Pruefung nur per Idempotency-Key")
        return None
    try:   # oeffentliche Beitraege, ohne Token (der braeuchte dafuer read:statuses)
        letzte = anfrage(f"{instanz}/api/v1/accounts/{ich['id']}/statuses?limit=40")
    except urllib.error.HTTPError:
        print("Hinweis: eigene Beitraege nicht lesbar, Doppelpost-Pruefung nur per Idempotency-Key")
        return None
    for s in letzte:
        if erste_zeile in re.sub(r"<[^>]+>", "", s.get("content", "")).replace("&#39;", "'").replace("&quot;", '"'):
            return s.get("url")
    return None


def sonder_mastodon(text, bilder, sprache, schluessel):
    import time
    instanz = os.environ["MASTODON_INSTANZ"].rstrip("/")
    kopf = {"Authorization": f"Bearer {os.environ['MASTODON_TOKEN']}"}
    da = mastodon_schon_da(instanz, kopf, text.splitlines()[0].replace("🔭", "").strip())
    if da:
        return f"schon vorhanden: {da}"
    ids = []
    for b in bilder:
        rumpf, typ = multipart({"description": b["alt"]}, "file", b["pfad"])
        m = anfrage(f"{instanz}/api/v2/media", rumpf, dict(kopf, **{"Content-Type": typ}))
        for _ in range(30):  # grosse Bilder verarbeitet Mastodon nachtraeglich
            if m.get("url"):
                break
            time.sleep(2)
            m = anfrage(f"{instanz}/api/v1/media/{m['id']}", kopf=kopf)
        ids.append(m["id"])
    daten = urllib.parse.urlencode([("status", text), ("visibility", "public"), ("language", sprache)]
                                   + [("media_ids[]", i) for i in ids]).encode()
    r = anfrage(f"{instanz}/api/v1/statuses", daten, dict(kopf, **{"Idempotency-Key": schluessel}))
    return r.get("url")


def sonder_bluesky(text, bilder, sprache, schluessel):
    global _bsky_sitzung
    if _bsky_sitzung is None:
        _bsky_sitzung = bsky_anmelden()
    s = _bsky_sitzung
    kopf = {"Authorization": f"Bearer {s['accessJwt']}"}
    rkey = tid(schluessel)
    try:  # schon gepostet? dann keine Bilder erneut hochladen
        anfrage(f"{BSKY}/com.atproto.repo.getRecord?" + urllib.parse.urlencode(
            {"repo": s["did"], "collection": "app.bsky.feed.post", "rkey": rkey}), kopf=kopf)
        return "schon vorhanden"
    except urllib.error.HTTPError as f:
        if f.code != 400:
            raise
    bilder_embed = []
    for b in bilder:
        with open(b["pfad"], "rb") as f:
            blob = anfrage(f"{BSKY}/com.atproto.repo.uploadBlob", f.read(),
                           dict(kopf, **{"Content-Type": "image/png"}))["blob"]
        w, h = bildgroesse(b["pfad"])
        bilder_embed.append({"alt": b["alt"], "image": blob, "aspectRatio": {"width": w, "height": h}})
    post = {"$type": "app.bsky.feed.post", "text": text, "langs": [sprache], "facets": facetten(text),
            "createdAt": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
            "embed": {"$type": "app.bsky.embed.images", "images": bilder_embed}}
    try:
        r = anfrage(f"{BSKY}/com.atproto.repo.createRecord", kopf=kopf, json_daten={
            "repo": s["did"], "collection": "app.bsky.feed.post", "rkey": rkey, "record": post})
    except urllib.error.HTTPError as f:
        rumpf = f.read().decode(errors="replace")
        if f.code == 400 and "already exists" in rumpf.lower():
            return "schon vorhanden"
        raise SystemExit(f"Bluesky {f.code}: {rumpf}")
    return r.get("uri")


def sonderpost(datei, plattformen, probe):
    """JSON: {"schluessel": "sonder-JJJJ-MM-TT-name", "posts": [{"sprache": "de", "text": "...",
    "mastodon_tags": "#...", "bilder": [{"datei": "x.png", "alt": "..."}]}]}; Bildpfade relativ zur JSON"""
    with open(datei, encoding="utf-8") as f:
        sp = json.load(f)
    ordner = os.path.dirname(os.path.abspath(datei))
    fehler = []
    for p in sp["posts"]:
        for b in p["bilder"]:
            b["pfad"] = os.path.join(ordner, b["datei"])
            if not os.path.exists(b["pfad"]):
                fehler.append(f"fehlt: {b['datei']}")
                continue
            groesse = os.path.getsize(b["pfad"])
            print(f"  Bild {b['datei']} {bildgroesse(b['pfad'])} {groesse // 1024} KB, Alt {len(b['alt'])} Zeichen")
            if groesse > 976_000:
                fehler.append(f"zu gross fuer Bluesky (max. ~1 MB): {b['datei']}")
        if len(p["bilder"]) > 4:
            fehler.append("hoechstens 4 Bilder je Post")
    auftraege = []
    for pf in plattformen:
        for p in sp["posts"]:
            text = p["text"] + (f"\n\n{p['mastodon_tags']}" if pf == "mastodon" and p.get("mastodon_tags") else "")
            schluessel = f"{sp['schluessel']}-{p['sprache']}"
            print(f"=== {pf} {schluessel} ({laenge(text, pf)} Zeichen, {len(p['bilder'])} Bilder)\n{text}\n")
            if laenge(text, pf) > PLATTFORM[pf]["max"]:
                fehler.append(f"zu lang: {pf} {schluessel}")
            auftraege.append((pf, text, p, schluessel))
    if fehler:  # erst alles pruefen, dann posten: nie halb
        sys.exit("\n".join(fehler))
    if not probe:
        gescheitert = set()
        for pf, text, p, schluessel in auftraege:
            if pf in gescheitert:   # nach einem Fehler auf dieser Plattform nichts weiter dort
                continue
            poster = sonder_mastodon if pf == "mastodon" else sonder_bluesky
            try:
                print("gepostet:", pf, schluessel, poster(text, p["bilder"], p["sprache"], schluessel))
            except (urllib.error.HTTPError, SystemExit) as f:
                rumpf = f.read().decode(errors="replace")[:300] if isinstance(f, urllib.error.HTTPError) else ""
                print(f"FEHLER {pf} {schluessel}: {f} {rumpf}")
                gescheitert.add(pf)
        if gescheitert:
            sys.exit("Sonderpost unvollstaendig: " + ", ".join(sorted(gescheitert)))
    print("Sonderpost" + (" (Probe, nichts gepostet)" if probe else " fertig"))


POSTER = {"mastodon": (("MASTODON_INSTANZ", "MASTODON_TOKEN"), poste_mastodon),
          "bluesky": (("BLUESKY_HANDLE", "BLUESKY_APP_PASSWORT"), poste_bluesky),
          "x": (("X_CLIENT_ID", "X_TOKEN_DATEI"), poste_x)}


def dran(geplant):
    """zwei Cron-Zeilen (13:30 und 14:30 UTC), damit der Lauf ganzjaehrig um 15:30 Ortszeit kommt:
    nur die zur aktuellen Zeitzone passende postet. Ohne Angabe (Handstart) immer."""
    if not geplant:
        return True
    utc_stunde = 15 - int(dt.datetime.now(TZ).utcoffset().total_seconds() // 3600)
    return geplant.split()[1] == str(utc_stunde)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--probe", action="store_true", help="nur anzeigen, nichts posten")
    a.add_argument("--datum", help="Tag JJJJ-MM-TT (Standard: heute in Berlin)")
    a.add_argument("--plattform", choices=list(PLATTFORM), action="append",
                   help="nur diese Plattform(en); Standard: alle mit gesetzten Zugangsdaten (Probe: alle)")
    a.add_argument("--von"), a.add_argument("--bis")
    a.add_argument("--ohne-bild", action="store_true", help="Tageslauf ohne Screenshot")
    a.add_argument("--ausgabe", help="Ordner fuer die Screenshots (Standard: RUNNER_TEMP bzw. .)")
    a.add_argument("--sonderpost", help="einmaliger Post mit Bildern aus dieser JSON-Datei statt des Tageslaufs")
    x = a.parse_args()
    if x.sonderpost:   # Sonderposts mit Bildern nur Mastodon und Bluesky
        pf = x.plattform or [p for p, (env, _) in POSTER.items()
                             if p != "x" and (x.probe or all(os.environ.get(v) for v in env))]
        return sonderpost(x.sonderpost, pf, x.probe)
    if x.von:
        tage = [dt.date.fromisoformat(x.von) + dt.timedelta(days=i) for i in
                range((dt.date.fromisoformat(x.bis) - dt.date.fromisoformat(x.von)).days + 1)]
    else:
        tage = [dt.date.fromisoformat(x.datum) if x.datum else dt.datetime.now(TZ).date()]
    if len(tage) > 1 and not x.probe:
        sys.exit("--von/--bis nur mit --probe")
    plattformen = x.plattform or [p for p, (env, _) in POSTER.items() if x.probe or all(os.environ.get(v) for v in env)]
    if not plattformen:
        print("keine Plattform mit Zugangsdaten, nichts zu tun")
    if not x.datum and not x.von and not dran(os.environ.get("GEPLANT", "")):
        return print("geplanter Lauf gehoert zur anderen Jahreszeit (MEZ/MESZ), nichts zu tun")
    ordner = x.ausgabe or os.environ.get("RUNNER_TEMP") or "."
    os.makedirs(ordner, exist_ok=True)
    n = 0
    for pf in plattformen:
        for tag in tage:
            # Zeitraum-Probe: nur Hoehepunkte und Wochenueberblick, ohne Abendpost und Bilder (schnell)
            try:
                plan = ([(k, t, []) for k, t in posts_fuer(tag, pf)] if len(tage) > 1 else
                        tagesplan(tag, pf, bilder=not x.ohne_bild, ordner=ordner))
            except Exception as f:   # Daten oder /heute/ nicht da: fuer X (Wyse) spaeter noch einmal
                if pf != "x":
                    raise
                raise XFehler(f"Daten fuer den Post fehlen: {type(f).__name__}: {f}", X_SPAETER) from f
            for schluessel, text, bild in plan:
                if pf == "x":
                    text = ohne_link(text)
                n += 1
                print(f"=== {pf} {tag} {schluessel} ({laenge(text, pf)} Zeichen)\n{text}")
                for b in bild:
                    print(f"[Bild {b['pfad']}\n Alt: {b['alt']}\n Quelle: {b['url']}]")
                print()
                if laenge(text, pf) > PLATTFORM[pf]["max"]:
                    sys.exit(f"zu lang: {pf} {schluessel}")
                if not x.probe:
                    if bild and pf == "x":
                        print("gepostet:", poste_x(text, schluessel, bild))
                    elif bild:
                        poster = sonder_mastodon if pf == "mastodon" else sonder_bluesky
                        print("gepostet:", poster(text, bild, "de", schluessel))
                    else:
                        print("gepostet:", POSTER[pf][1](text, schluessel))
    print(f"{n} Posts" + (" (Probe, nichts gepostet)" if x.probe else ""))


if __name__ == "__main__":
    try:
        main()
    except XFehler as f:
        print("FEHLER", f, file=sys.stderr)
        sys.exit(f.code)
