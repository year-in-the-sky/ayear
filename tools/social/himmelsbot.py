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
    "mastodon": dict(max=500, link=23, woche_max=6, tags="#Astronomie #Sternenhimmel #Kiel",
                     tags_en="#Astronomy #Stargazing #Astrodon #Kiel"),
    "bluesky": dict(max=300, link=None, woche_max=4, tags="#Astronomie #Kiel", tags_en="#Astronomy #Stargazing #Kiel"),
    "x": dict(max=280, link=23, woche_max=4, tags="#Astronomie #Kiel", tags_en="#Astronomy #Stargazing"),
}
SPRACHEN = ("de", "en")   # jeder Tagespost auch auf Englisch, als eigener Post kurz danach
WOCHENTAG = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
WOCHENTAG_EN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONAT_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
            "October", "November", "December"]


def tags(pf, spr):
    return PLATTFORM[pf]["tags_en" if spr == "en" else "tags"]


def nacht_text(tag, spr):
    """'11./12. Dezember' bzw. '11/12 December' (ueber den Monatswechsel mit beiden Monaten)"""
    folge = tag + dt.timedelta(days=1)
    M = MONAT_EN if spr == "en" else MONAT
    if spr == "en":
        return (f"{tag.day}/{folge.day} {M[folge.month - 1]}" if tag.month == folge.month else
                f"{tag.day} {M[tag.month - 1]}/{folge.day} {M[folge.month - 1]}")
    return (f"{tag.day}./{folge.day}. {M[folge.month - 1]}" if tag.month == folge.month else
            f"{tag.day}. {M[tag.month - 1]}/{folge.day}. {M[folge.month - 1]}")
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
            eigene = seiten(ort, jahr).get(e["id"], {})
            e = dict(e, _t=t, _b=b, _link=eigene.get("de") or f"{SEITE}{pfad}#e-{e['id']}",
                     _link_en=eigene.get("en") or f"{SEITE}{pfad}en/#e-{e['id']}",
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
    text = re.sub(r"^All events: https?://\S+$", "All events: link in bio", text, flags=re.M)
    text = re.sub(r"^https?://\S+\n?", "", text, flags=re.M)
    text = re.sub(r"\s*https?://\S+", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def kuerze(satz, frei):
    """Text auf frei Zeichen kuerzen, moeglichst an einem Satzende"""
    if len(satz) <= frei:
        return satz
    teil = satz[:frei - 1]
    p = teil.rfind(". ")
    if p >= 12:
        return teil[:p + 1]          # lieber ein ganzer kurzer Satz als ein abgerissener
    k = teil.rfind(", ")
    return teil[:k] + "." if k >= 30 else teil.rstrip() + "…"   # sonst am letzten Komma


def zeit_kurz(t, spr="de"):
    return f"{(WOCHENTAG_EN if spr == 'en' else WOCHENTAG)[t.weekday()]} {t:%H:%M}"


def nominell(e, spr="de"):
    """Nebeninfo zum nominellen Zeitpunkt, wenn er deutlich von der Beobachtungszeit abweicht"""
    t, b = e["_t"], e["_b"]
    if abs((t - b).total_seconds()) < 45 * 60:
        return ""
    if spr == "en":
        name = ("calculated peak" if e.get("typ") == "met" else
                "exact opposition" if "-opp" in e["id"] else "exact time")
        return f" ({name}: {WOCHENTAG_EN[t.weekday()]} {t.day} {MONAT_EN[t.month - 1]}, {t:%H:%M})"
    name = ("rechnerisches Maximum" if e.get("typ") == "met" else
            "genaue Opposition" if "-opp" in e["id"] else "genauer Zeitpunkt")
    return f" ({name}: {WOCHENTAG[t.weekday()]} {t.day}. {MONAT[t.month - 1]}, {t:%H:%M} Uhr)"


def post_hoehepunkt(e, pf, spr="de"):
    b, P = e["_b"], PLATTFORM[pf]
    art, tag = fenster(e)
    folge = tag + dt.timedelta(days=1)
    if spr == "en":
        if art == "nacht":
            wann = f"Tonight ({nacht_text(tag, 'en')}), best around {b:%H:%M}"
        elif art == "abend":
            wann = f"This evening at {b:%H:%M}"
        else:
            wann = (f"Tomorrow{' morning' if b.hour < 9 else ''}, {WOCHENTAG_EN[b.weekday()]} {b.day} "
                    f"{MONAT_EN[b.month - 1]}, {b:%H:%M}")
        kopf = f"{wann}, in the sky over Kiel (northern Germany):\n{e['titel_en']}{nominell(e, 'en')}"
        fuss = f"\n\n{e['_link_en']}\n{tags(pf, 'en')}"
        text = e.get("text_en", "")
        if e.get("typ") == "met":
            text = re.sub(r"^Best time: [^,]*, around [\d:]+, ", "", text)
            text = re.sub(r"Zenithal hourly rate \d+; under a dark sky then at most about (\d+) per hour\.",
                          r"Up to about \1 meteors per hour under an ideally dark sky, fewer in town.", text)
            text = vorne(text[:1].upper() + text[1:], r"Up to about \d+ meteors[^.]*\.")
        if e.get("hinweis_en"):
            text = f"{text} {e['hinweis_en']}".strip()
        return _gekuerzt(kopf, text, fuss, pf)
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
    text = e.get("text_de", "")
    if e.get("typ") == "met":
        # die beste Zeit steht schon in der Kopfzeile; die Rate allgemeinverstaendlich
        text = re.sub(r"^Beste Zeit: [^,]*, etwa \d+ Uhr, ", "", text)
        text = re.sub(r"Zenitstundenrate \d+; unter dunklem Himmel dann höchstens etwa (\d+) je Stunde\.",
                      r"Bis zu etwa \1 Meteore pro Stunde unter ideal dunklem Himmel, in der Stadt weniger.", text)
        text = vorne(text[:1].upper() + text[1:], r"Bis zu etwa \d+ Meteore[^.]*\.")
    if e.get("hinweis_de"):
        text = f"{text} {e['hinweis_de']}".strip()
    return _gekuerzt(kopf, text, fuss, pf)


def vorne(text, muster):
    """den Satz zu muster an den Anfang ziehen (beim Kuerzen bleibt das Wichtigste)"""
    m = re.search(muster, text)
    return f"{m.group()} {(text[:m.start()] + text[m.end():]).strip()}".replace("  ", " ").strip() if m else text


def _gekuerzt(kopf, text, fuss, pf):
    P = PLATTFORM[pf]
    # X postet ohne Link (ohne_link): der dadurch frei werdende Platz geht an den Text
    lang = (lambda s: laenge(ohne_link(s), pf)) if pf == "x" else (lambda s: laenge(s, pf))
    frei = P["max"] - lang(kopf + fuss) - 2
    while True:   # X zaehlt manche Zeichen doppelt: notfalls weiter kuerzen
        post = kopf + ("\n\n" + kuerze(text, frei) if text and frei > 40 else "") + fuss
        if lang(post) <= P["max"] or frei <= 40:
            return post
        frei -= lang(post) - P["max"]


def post_woche(montag, liste, pf, spr="de"):
    P = PLATTFORM[pf]
    sonntag = montag + dt.timedelta(days=6)
    jahr = sonntag.year if sonntag.year != montag.year and sonntag.day >= 4 else montag.year
    if spr == "en":
        spanne = (f"{montag.day}–{sonntag.day} {MONAT_EN[sonntag.month - 1]}" if montag.month == sonntag.month else
                  f"{montag.day} {MONAT_EN[montag.month - 1]} – {sonntag.day} {MONAT_EN[sonntag.month - 1]}")
        kopf = f"This week in the sky over Kiel, northern Germany ({spanne}):\n"
        fuss = f"\nAll events: {SEITE}/{jahr}/en/\n{tags(pf, 'en')}"
    else:
        if montag.month == sonntag.month:
            spanne = f"{montag.day}.–{sonntag.day}. {MONAT[sonntag.month - 1]}"
        else:
            spanne = f"{montag.day}. {MONAT[montag.month - 1]} – {sonntag.day}. {MONAT[sonntag.month - 1]}"
        kopf = f"Diese Woche am Himmel über Kiel ({spanne}):\n"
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
        titel = e["titel_en" if spr == "en" else "titel_de"]
        z = f"• {zeit_kurz(e['_b'], spr)} {titel}"
        m = re.match(r"(.*) \+ (\d+) more events?$" if spr == "en" else r"(.*) und (\d+) weiteres? Ereignis(?:se)?$", titel)
        if e.get("typ") == "trab" and m and e.get("beginn") and e.get("ende") and spr == "en":
            n = int(m.group(2))
            z = (f"• {zeit_kurz(lokal(e['beginn']), 'en')}–{lokal(e['ende']):%H:%M} {m.group(1)} "
                 f"(plus {n} more moon event{'' if n == 1 else 's'} that night)")
        elif e.get("typ") == "trab" and m and e.get("beginn") and e.get("ende"):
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


def posts_fuer(tag, pf, ort="kiel", spr="de"):
    """(schluessel, text) aller Posts, die an diesem Tag faellig sind; englische Schluessel enden auf -en"""
    out, s = [], ("-en" if spr == "en" else "")
    for e in ereignisse(ort, tag, tag + dt.timedelta(days=1)):
        if e["_hp"] and fenster(e)[1] == tag:
            out.append((f"hp-{ort}-{tag:%Y-%m-%d}-{e['id']}{s}", post_hoehepunkt(e, pf, spr)))
    if tag.weekday() == 0:
        p = post_woche(tag, ereignisse(ort, tag, tag + dt.timedelta(days=6)), pf, spr)
        if p:
            out.append((f"woche-{ort}-{tag:%Y-%m-%d}{s}", p))
    return out


# ---- Abendpost „Heute Nacht lohnt sich“ und Bilder der Seite (headless Chrome) ----
_bilder_lauf = {}
GERAET_TEXT = "eines Dobson-Teleskops 200/1200 mit 25-mm-Okular"   # Standardgeraet von /heute/ (v_dob)
GERAET_TEXT_EN = "of a 200/1200 Dobsonian with a 25 mm eyepiece"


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
def heute_seite(tag, spr="de"):
    """liest /heute/ (bzw. /en/heute/) fuer die Nacht ab `tag` (gleiche Rechnung wie die Seite): Ziele und Wolken"""
    basis = f"{SEITE}/en/heute/" if spr == "en" else f"{SEITE}/heute/"
    dom = _chrome("--window-size=1100,1500", "--dump-dom", f"{basis}?datum={tag:%Y-%m-%d}")
    if ("Night of" if spr == "en" else "Nacht vom") not in dom:   # Seite nicht fertig gerechnet (Chrome-Fehler, Netz): nicht als „nichts los“ werten
        raise RuntimeError(f"/heute/ nicht geladen ({len(dom)} Zeichen DOM)")
    import html as h
    ziele = []
    for li in re.findall(r'<li id="ziel-\d+" class="heute-ziel">(.*?)</li>', dom, re.S):
        m = re.search(r'<h3><a href="([^"]+)">(.*?)</a> <small class="leise">(.*?)</small>', li, re.S)
        z = re.search(r"<p><b>(.*?)</b>, (.*?) ·", li, re.S)
        if m and z:
            ziele.append(dict(link=urllib.parse.urljoin(basis, h.unescape(m.group(1))), name=_text(m.group(2)), typ=_text(m.group(3)),
                              zeit=re.sub(r"^(beste Zeit|best at|best time) ", "", _text(z.group(1))), hoch=_text(z.group(2))))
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


def datum_lang(t, spr="de"):
    return f"{t.day} {MONAT_EN[t.month - 1]} {t.year}" if spr == "en" else f"{t.day}. {MONAT[t.month - 1]} {t.year}"


def post_abend(tag, ziele, wetter, pf, spr="de"):
    P = PLATTFORM[pf]
    if spr == "en":
        kopf = f"Worth a look tonight ({nacht_text(tag, 'en')}) in the sky over Kiel, northern Germany:"
        wolken = ("" if not wetter else f"\nCloud forecast (DWD): {wetter[1]}." if wetter[0] == "gruen" else
                  f"\nCloud forecast (DWD): {wetter[1]}. If it clears up, it's still worth a look.")
        fuss = f"\n\n{SEITE}/en/heute/\n{tags(pf, 'en')}"
        for n, mit_hoehe in ((3, True), (3, False), (2, False), (1, False)):
            zeilen = [f"• {z['name']} ({z['typ']}), best at {z['zeit']}" + (f", {z['hoch']}" if mit_hoehe else "")
                      for z in ziele[:n]]
            text = kopf + "\n" + "\n".join(zeilen) + wolken + fuss
            if laenge(text, pf) <= P["max"]:
                return text
        return text
    nacht = nacht_text(tag, "de")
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


def tagesplan(tag, pf, ort="kiel", bilder=True, ordner=".", spr="de"):
    """hoechstens ein Post je Tag, Plattform und Sprache: Hoehepunkt vor Wochenueberblick vor Abendpost.
    Liefert [(schluessel, text, [bild])] mit bild = {"pfad", "alt"} (leer, wenn kein Bild)."""
    en = spr == "en"
    faellig = posts_fuer(tag, pf, ort, spr)
    ziele, wetter = heute_seite(tag, spr) if (bilder or not faellig) else ([], None)
    himmel = f"{SEITE}/en/himmel/" if en else f"{SEITE}/himmel/"
    bild_url, alt = None, None
    if faellig:
        schluessel, text = faellig[0]
        if schluessel.startswith("hp-"):
            e = next(x for x in ereignisse(ort, tag, tag + dt.timedelta(days=2))
                     if schluessel.removesuffix("-en").endswith(x["id"]))
            b = e["_b"]
            bild_url = (f"{himmel}?ansicht=ganzhimmel&t={b:%Y-%m-%dT%H}:{b.minute // 10 * 10:02d}")
            alt = (f"All-sky chart from Year in the Sky for Kiel, {datum_lang(b, 'en')}, {b:%H:%M}, best viewing time "
                   f"({e['titel_en']})." if en else
                   f"Ganzhimmelskarte von Year in the Sky für Kiel, {datum_lang(b)}, {b:%H:%M} Uhr, "
                   f"beste Beobachtungszeit ({e['titel_de']}).")
        else:   # Wochenueberblick: der Himmel am Montagabend
            bild_url = f"{himmel}?ansicht=ganzhimmel&t={tag:%Y-%m-%d}T22:00"
            alt = (f"All-sky chart from Year in the Sky for Kiel, Monday, {datum_lang(tag, 'en')}, 22:00." if en else
                   f"Ganzhimmelskarte von Year in the Sky für Kiel, Montag, {datum_lang(tag)}, 22 Uhr.")
    else:
        if not ziele:
            return []
        schluessel = f"abend-{ort}-{tag:%Y-%m-%d}" + ("-en" if en else "")
        text = post_abend(tag, ziele, wetter, pf, spr)
    if not bild_url and ziele:
        # Bild: das beste Ziel mit Foto (Galaxie, Sternhaufen, Nebel); Planeten zeichnet die Karte
        # nur als Scheibchen, dann lieber der ganze Himmel um 22 Uhr
        # (Sterne fuellen das Okularfeld nur als ueberstrahlter Fleck: obj=S:... auslassen)
        z = next((z for z in ziele[:6] if "foto=0" not in z["link"]
                  and not urllib.parse.unquote(z["link"]).partition("obj=")[2].startswith("S:")), None)
        if z:
            bild_url = re.sub(r"&hinweis=[^&]*", "", z["link"])   # ohne Hinweisblase ueber der Karte
            wann = tag + dt.timedelta(days=1) if int(z["zeit"][:2]) < 12 else tag
            alt = (f"Detail of the sky chart from Year in the Sky with a photo (DSS) of {z['name']} ({z['typ']}), "
                   f"field of view {GERAET_TEXT_EN}, Kiel, {datum_lang(wann, 'en')}, {z['zeit']}." if en else
                   f"Ausschnitt der Himmelskarte von Year in the Sky mit eingeblendeter Aufnahme (DSS) von "
                   f"{z['name']} ({z['typ']}), Gesichtsfeld {GERAET_TEXT}, Kiel, {datum_lang(wann)}, {z['zeit']} Uhr.")
        else:
            bild_url = f"{himmel}?ansicht=ganzhimmel&t={tag:%Y-%m-%d}T22:00"
            alt = (f"All-sky chart from Year in the Sky for Kiel on {datum_lang(tag, 'en')} at 22:00." if en else
                   f"Ganzhimmelskarte von Year in the Sky für Kiel am {datum_lang(tag)} um 22 Uhr.")
    bild = []
    ersatz = (f"{himmel}?ansicht=ganzhimmel&t={tag:%Y-%m-%d}T22:00",
              f"All-sky chart from Year in the Sky for Kiel on {datum_lang(tag, 'en')} at 22:00." if en else
              f"Ganzhimmelskarte von Year in the Sky für Kiel am {datum_lang(tag)} um 22 Uhr.")
    for url, alttext in dict([(bild_url, alt), ersatz]).items() if bilder and bild_url else ():
        try:
            pfad = os.path.join(ordner, f"bild-{schluessel}.png")
            if pfad not in _bilder_lauf:
                _bilder_lauf[pfad] = (karten_bild(url, pfad), url, alttext)
            pfad, url, alttext = _bilder_lauf[pfad]
            bild = [{"pfad": pfad, "alt": alttext, "url": url}]
            break
        except Exception as f:   # zweiter Anlauf mit der Ganzhimmelskarte, sonst ohne Bild posten statt gar nicht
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
def poste_mastodon(text, schluessel, sprache="de"):
    instanz = os.environ["MASTODON_INSTANZ"].rstrip("/")
    daten = urllib.parse.urlencode({"status": text, "visibility": "public", "language": sprache}).encode()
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


def poste_bluesky(text, schluessel, sprache="de"):
    global _bsky_sitzung
    if _bsky_sitzung is None:
        _bsky_sitzung = bsky_anmelden()
    s = _bsky_sitzung
    link = next(iter(re.findall(r"https?://\S+", text)), None)
    post = {"$type": "app.bsky.feed.post", "text": text, "langs": [sprache], "facets": facetten(text),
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


def poste_x(text, schluessel, bilder=(), sprache="de", video=None):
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
    if video:   # ohne Video waere der Post sinnlos: Fehler hier bricht ab, bevor etwas gepostet ist
        try:
            post["media"] = {"media_ids": [x_video(zugang, video)]}
        except urllib.error.HTTPError as f:
            raise XFehler(f"X-Video {f.code}: {f.read().decode(errors='replace')[:300]}", X_SPAETER)
        except Exception as f:  # noqa: BLE001
            raise XFehler(f"X-Video: {f}", X_SPAETER)
    elif bilder:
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


def multipart(felder, datei_feld, pfad, inhaltstyp="image/png"):
    grenze = "----himmelsbot" + os.urandom(8).hex()
    teile = []
    for k, v in felder.items():
        teile.append(f'--{grenze}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    with open(pfad, "rb") as f:
        inhalt = f.read()
    teile.append(f'--{grenze}\r\nContent-Disposition: form-data; name="{datei_feld}"; '
                 f'filename="{os.path.basename(pfad)}"\r\nContent-Type: {inhaltstyp}\r\n\r\n'.encode() + inhalt + b"\r\n")
    teile.append(f"--{grenze}--\r\n".encode())
    return b"".join(teile), f"multipart/form-data; boundary={grenze}"


def videogroesse(pfad):
    """Breite, Hoehe und Dauer (s) einer MP4 aus den Boxen tkhd/mvhd (ohne ffprobe)"""
    with open(pfad, "rb") as f:
        d = f.read()
    if d[4:8] != b"ftyp":
        raise SystemExit(f"kein MP4: {pfad}")
    i = d.find(b"mvhd")
    if i < 0:
        raise SystemExit(f"MP4 ohne mvhd: {pfad}")
    v = d[i + 4]
    skala, dauer = ((int.from_bytes(d[i + 24:i + 28], "big"), int.from_bytes(d[i + 28:i + 36], "big")) if v == 1 else
                    (int.from_bytes(d[i + 16:i + 20], "big"), int.from_bytes(d[i + 20:i + 24], "big")))
    w = h = 0
    j = d.find(b"tkhd")
    while j >= 0 and not (w and h):   # erste Spur mit Bildgroesse (Ton hat 0 x 0)
        ende = j + 8 + (92 if d[j + 4] == 1 else 80)   # Kopf 8 + Version/Flags 4 ... Breite, Hoehe (16.16) am Ende
        w, h = int.from_bytes(d[ende - 8:ende - 4], "big") >> 16, int.from_bytes(d[ende - 4:ende], "big") >> 16
        j = d.find(b"tkhd", j + 4)
    return w, h, dauer / max(skala, 1)


def mastodon_medium(instanz, kopf, m, versuche=30):
    """Mastodon verarbeitet grosse Bilder und Videos nachtraeglich: warten, bis die Datei bereit ist"""
    import time
    for _ in range(versuche):
        if m.get("url"):
            return m
        time.sleep(2 if versuche <= 30 else 4)
        m = anfrage(f"{instanz}/api/v1/media/{m['id']}", kopf=kopf)
    raise SystemExit(f"Mastodon: Medium {m.get('id')} nicht fertig verarbeitet")


def bsky_video(s, kopf, v):
    """Video ueber den Video-Dienst von Bluesky (app.bsky.video.uploadVideo); liefert den Blob fuer app.bsky.embed.video"""
    import time
    doc = s.get("didDoc") or anfrage(f"https://plc.directory/{s['did']}")
    pds = urllib.parse.urlparse(next(x["serviceEndpoint"] for x in doc["service"]
                                     if x.get("id", "").endswith("atproto_pds"))).hostname
    dienst = anfrage(f"{BSKY}/com.atproto.server.getServiceAuth?" + urllib.parse.urlencode(
        {"aud": f"did:web:{pds}", "lxm": "com.atproto.repo.uploadBlob",
         "exp": int(time.time()) + 1800}), kopf=kopf)["token"]
    with open(v["pfad"], "rb") as f:
        inhalt = f.read()
    url = "https://video.bsky.app/xrpc/app.bsky.video.uploadVideo?" + urllib.parse.urlencode(
        {"did": s["did"], "name": os.path.basename(v["pfad"])})
    try:
        job = anfrage(url, inhalt, {"Authorization": f"Bearer {dienst}", "Content-Type": "video/mp4"})
    except urllib.error.HTTPError as f:
        rumpf = f.read().decode(errors="replace")
        try:
            job = json.loads(rumpf) if f.code == 409 and "already_exists" in rumpf else None
        except ValueError:
            job = None
        js = (job or {}).get("jobStatus", job or {})
        if not (js.get("blob") or js.get("jobId")):   # gleiches Video schon da: Blob oder Job-ID im Rumpf
            raise SystemExit(f"Bluesky-Video {f.code}: {rumpf[:300]}")
    job = job.get("jobStatus", job)
    for _ in range(90):
        if job.get("blob"):
            return job["blob"]
        if job.get("state") == "JOB_STATE_FAILED":
            raise SystemExit(f"Bluesky-Video fehlgeschlagen: {job.get('error') or job.get('message')}")
        time.sleep(4)
        job = anfrage("https://video.bsky.app/xrpc/app.bsky.video.getJobStatus?" + urllib.parse.urlencode(
            {"jobId": job["jobId"]}))["jobStatus"]   # Status ist ohne Anmeldung abrufbar
    raise SystemExit("Bluesky-Video: Verarbeitung dauert zu lange")


def x_video(zugang, v):
    """Video in Teilen hochladen (v2 initialize/append/finalize), auf die Verarbeitung warten, Alt-Text setzen"""
    import time
    kopf = {"Authorization": f"Bearer {zugang}"}
    groesse = os.path.getsize(v["pfad"])
    r = anfrage("https://api.x.com/2/media/upload/initialize", kopf=kopf, json_daten={
        "media_type": "video/mp4", "total_bytes": groesse, "media_category": "tweet_video"})
    mid = (r.get("data") or {}).get("id")
    if not mid:
        raise ValueError(f"keine Media-ID: {str(r)[:200]}")
    with open(v["pfad"], "rb") as f:
        nr = 0
        while True:
            stueck = f.read(4 * 1024 * 1024)
            if not stueck:
                break
            grenze = "----himmelsbot" + os.urandom(8).hex()
            rumpf = (f'--{grenze}\r\nContent-Disposition: form-data; name="segment_index"\r\n\r\n{nr}\r\n'
                     f'--{grenze}\r\nContent-Disposition: form-data; name="media"; filename="teil{nr}"\r\n'
                     f'Content-Type: application/octet-stream\r\n\r\n').encode() + stueck + f"\r\n--{grenze}--\r\n".encode()
            req = urllib.request.Request(f"https://api.x.com/2/media/upload/{mid}/append", data=rumpf, method="POST",
                                         headers=dict(kopf, **{"Content-Type": f"multipart/form-data; boundary={grenze}",
                                                               "User-Agent": "year-in-the-sky-himmelsbot"}))
            with urllib.request.urlopen(req, timeout=120) as antwort:
                antwort.read()
            nr += 1
    r = anfrage(f"https://api.x.com/2/media/upload/{mid}/finalize", kopf=kopf, json_daten={})
    if r.get("errors") or not r.get("data"):
        raise ValueError(f"X-Finalize: {str(r)[:200]}")
    info = r["data"].get("processing_info")
    for _ in range(60):
        if not info or info.get("state") == "succeeded":
            break
        if info.get("state") == "failed":
            raise ValueError(f"X-Video fehlgeschlagen: {info}")
        time.sleep(max(2, int(info.get("check_after_secs") or 3)))
        r = anfrage("https://api.x.com/2/media/upload?" + urllib.parse.urlencode(
            {"command": "STATUS", "media_id": mid}), kopf=kopf)
        info = (r.get("data") or {}).get("processing_info")
    if info and info.get("state") != "succeeded":
        raise ValueError(f"X-Video nicht fertig verarbeitet: {info}")
    try:
        anfrage("https://api.x.com/2/media/metadata", kopf=kopf,
                json_daten={"id": mid, "metadata": {"alt_text": {"text": v["alt"][:1000]}}})
    except Exception as f:  # noqa: BLE001
        print("X-Alt-Text fehlgeschlagen:", f)
    return mid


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


def sonder_mastodon(text, bilder, sprache, schluessel, video=None):
    instanz = os.environ["MASTODON_INSTANZ"].rstrip("/")
    kopf = {"Authorization": f"Bearer {os.environ['MASTODON_TOKEN']}"}
    da = mastodon_schon_da(instanz, kopf, text.splitlines()[0].replace("🔭", "").strip())
    if da:
        return f"schon vorhanden: {da}"
    ids = []
    for b in ([video] if video else bilder):
        rumpf, typ = multipart({"description": b["alt"]}, "file", b["pfad"], "video/mp4" if video else "image/png")
        m = anfrage(f"{instanz}/api/v2/media", rumpf, dict(kopf, **{"Content-Type": typ}))
        ids.append(mastodon_medium(instanz, kopf, m, 75 if video else 30)["id"])
    daten = urllib.parse.urlencode([("status", text), ("visibility", "public"), ("language", sprache)]
                                   + [("media_ids[]", i) for i in ids]).encode()
    r = anfrage(f"{instanz}/api/v1/statuses", daten, dict(kopf, **{"Idempotency-Key": schluessel}))
    return r.get("url")


def sonder_bluesky(text, bilder, sprache, schluessel, video=None):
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
    if video:
        w, h, _ = videogroesse(video["pfad"])
        einbettung = {"$type": "app.bsky.embed.video", "video": bsky_video(s, kopf, video), "alt": video["alt"],
                      "aspectRatio": {"width": w, "height": h}}
    bilder_embed = []
    for b in ([] if video else bilder):
        with open(b["pfad"], "rb") as f:
            blob = anfrage(f"{BSKY}/com.atproto.repo.uploadBlob", f.read(),
                           dict(kopf, **{"Content-Type": "image/png"}))["blob"]
        w, h = bildgroesse(b["pfad"])
        bilder_embed.append({"alt": b["alt"], "image": blob, "aspectRatio": {"width": w, "height": h}})
    post = {"$type": "app.bsky.feed.post", "text": text, "langs": [sprache], "facets": facetten(text),
            "createdAt": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
            "embed": einbettung if video else {"$type": "app.bsky.embed.images", "images": bilder_embed}}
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
    "mastodon_tags": "#...", "bilder": [{"datei": "x.png", "alt": "..."}]}]}; Bildpfade relativ zur JSON.
    Statt "bilder" geht "video": {"datei": "x.mp4", "alt": "..."} (MP4 H.264, hoechstens 3 min und 50 MB)"""
    with open(datei, encoding="utf-8") as f:
        sp = json.load(f)
    ordner = os.path.dirname(os.path.abspath(datei))
    fehler = []
    for p in sp["posts"]:
        p.setdefault("bilder", [])
        v = p.get("video")
        if v:
            v["pfad"] = os.path.join(ordner, v["datei"])
            if p["bilder"]:
                fehler.append("entweder bilder oder video, nicht beides")
            if not os.path.exists(v["pfad"]):
                fehler.append(f"fehlt: {v['datei']}")
            else:
                w, h, dauer = videogroesse(v["pfad"])
                mb = os.path.getsize(v["pfad"]) / 1e6
                print(f"  Video {v['datei']} {w}x{h} {dauer:.1f} s {mb:.1f} MB, Alt {len(v['alt'])} Zeichen")
                if mb > 40 or dauer > 140:   # Mastodon 40 MB, X 140 s, Bluesky 50 MB/3 min
                    fehler.append(f"Video zu gross oder zu lang (max. 40 MB, 140 s): {v['datei']}")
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
            tags = p.get(f"{pf}_tags")   # mastodon_tags, bluesky_tags, x_tags (je optional)
            text = p.get(f"{pf}_text") or p["text"]   # x_text: eigene Fassung fuer 280 Zeichen
            text += f"\n\n{tags}" if tags else ""
            schluessel = f"{sp['schluessel']}-{p['sprache']}"
            medien = "1 Video" if p.get("video") else f"{len(p['bilder'])} Bilder"
            print(f"=== {pf} {schluessel} ({laenge(text, pf)} Zeichen, {medien})\n{text}\n")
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
            poster = {"mastodon": sonder_mastodon, "bluesky": sonder_bluesky,
                      "x": lambda t, b, s, k, video=None: poste_x(t, k, b, s, video)}[pf]
            try:
                print("gepostet:", pf, schluessel, poster(text, p["bilder"], p["sprache"], schluessel, video=p.get("video")))
            except (urllib.error.HTTPError, SystemExit, XFehler) as f:
                rumpf = f.read().decode(errors="replace")[:300] if isinstance(f, urllib.error.HTTPError) else ""
                print(f"FEHLER {pf} {schluessel}: {f} {rumpf}")
                gescheitert.add(pf)
        if gescheitert:
            sys.exit("Sonderpost unvollstaendig: " + ", ".join(sorted(gescheitert)))
    print("Sonderpost" + (" (Probe, nichts gepostet)" if probe else " fertig"))


# ---- Polarlicht-Alarm (laeuft auf dem Wyse alle 10 min) ----
# Quelle: /sat/polarlicht.json fuer Kiel, Teil "jetzt" (OVATION-Kurzfrist, nur bei Dunkelheit und erhoehtem Kp).
# stufe 1: tief im Norden, meist nur auf Fotos; stufe 2: mit blossem Auge. Hoechstens ein Alarm je Nacht
# und Plattform. Stand in POLAR_STAND (JSON).
# Seit 2.1.2027 strenger, weil vier Alarme bei Kp 4-5 oder Wolken kamen (alarm_lohnt): nur Stufe 2, Kp mindestens 6-
# (gemessen oder fuer die naechsten 6 h vorhergesagt) und der Nordhimmel laut /sat/wetter.json jetzt oder in der
# naechsten Stunde wenigstens halb frei. Fehlt eine Angabe: kein Alarm.
POLAR_KP_AB = 5.67
POLAR_URL = os.environ.get("POLAR_URL") or f"{SEITE}/sat/polarlicht.json"   # Test: anderer Ort


def alarm_lohnt(j, wetter, jetzt):
    """(ja/nein, Grund) nach den Regeln oben; Wolken wie in polarlicht.nacht(): tiefe und mittlere zusammen"""
    if j["stufe"] < 2:
        return False, "nur schwach, hoechstens auf Fotos"
    kp = max((x for x in (j.get("kp"), j.get("kp_max")) if isinstance(x, (int, float))), default=0)
    if kp < POLAR_KP_AB:
        return False, f"Kp {kp:.2f} zu niedrig"
    if not wetter or lokal(wetter["gueltig_bis"]) < jetzt:
        return False, "Wolkenvorhersage fehlt oder ist veraltet"
    frei = []
    for n in wetter["naechte"]:
        for s in n["stunden"]:
            if s.get("w") and -dt.timedelta(hours=1) < lokal(s["t"]) - jetzt <= dt.timedelta(hours=1):
                frei.append((1 - s["w"][0] / 100) * (1 - s["w"][1] / 100))
    if not frei:
        return False, "keine Wolkenvorhersage fuer jetzt"
    return (True, "lohnt") if max(frei) >= 0.5 else (False, f"Nordhimmel bewoelkt ({100 * max(frei):.0f} % frei)")


def polar_texte(j, pf):
    """(de, en) fuer den Alarm aus dem jetzt-Teil"""
    bis = lokal(j["gueltig_bis"]).strftime("%H:%M")
    kp = f"Kp {j['kp']:.0f}" if isinstance(j.get("kp"), (int, float)) else ""
    gross = lambda s: s[:1].upper() + s[1:]
    if j["stufe"] >= 2:
        de = (f"Polarlicht-Alarm für Kiel: Jetzt lohnt der Blick nach Norden, auch mit bloßem Auge.\n"
              f"{gross(j['text_de'])}.")
        en = (f"Aurora alert for Kiel, northern Germany: look north now, naked-eye visible.\n"
              f"{gross(j['text_en'])}.")
    else:
        de = f"Polarlicht möglich über Kiel, tief im Norden, meist nur auf Fotos.\n{gross(j['text_de'])}."
        en = f"Aurora possible over Kiel, northern Germany, low in the north, mostly on camera.\n{gross(j['text_en'])}."
    de += ("\nDunkler Ort, freie Sicht nach Norden" if j["stufe"] >= 2 else "\nKamera lang belichten, Blick nach Norden")
    en += ("\nDark spot, clear view north" if j["stufe"] >= 2 else "\nLong exposure, facing north")
    de += f", gilt bis etwa {bis} Uhr" + (f", {kp}." if kp else ".")
    en += f", until about {bis} local time" + (f", {kp}." if kp else ".")
    de += f"\n\n{SEITE}/sat/\n#Polarlicht #Nordlicht #Kiel"
    en += f"\n\n{SEITE}/sat/en/\n#Aurora #NorthernLights #Germany"
    return {"de": de, "en": en}


def polarlicht_alarm(plattformen, sprachen, probe):
    jetzt = dt.datetime.now(dt.timezone.utc)
    url = POLAR_URL + (f"?nc={int(jetzt.timestamp())}" if POLAR_URL.startswith("http") else "")
    with urllib.request.urlopen(url, timeout=30) as r:
        d = json.load(r)
    j = d.get("jetzt")
    if not j or not j.get("stufe"):
        return print("kein Polarlicht ueber Kiel")
    # Plausibel und frisch? Sonst lieber kein Alarm (ein Fehlalarm um 2 Uhr nachts aergert mehr als ein verpasster)
    if (j["stufe"] not in (1, 2) or not j.get("text_de") or not j.get("text_en")
            or lokal(j["gueltig_bis"]) < jetzt or lokal(d["jetzt_erzeugt"]) < jetzt - dt.timedelta(minutes=50)):
        return print("Polarlicht-Daten veraltet oder unvollstaendig, kein Alarm:", d.get("jetzt_erzeugt"))
    try:
        wurl = url.replace("polarlicht.json", "wetter.json")
        with urllib.request.urlopen(wurl, timeout=30) as r:
            wetter = json.load(r)
        ja, grund = alarm_lohnt(j, wetter, jetzt)
    except Exception as f:  # noqa: BLE001
        ja, grund = False, f"Wolkenvorhersage nicht lesbar ({type(f).__name__}: {f})"
    if not ja:
        return print("kein Alarm:", grund)
    nacht = (jetzt.astimezone(TZ) - dt.timedelta(hours=12)).date().isoformat()   # 0-12 Uhr gehoert zur Vornacht
    pfad = os.environ.get("POLAR_STAND", "polar_stand.json")
    try:
        with open(pfad, encoding="utf-8") as f:
            stand = json.load(f)
    except (OSError, ValueError):
        stand = {}
    stand = {k: v for k, v in stand.items() if k >= (dt.date.fromisoformat(nacht) - dt.timedelta(days=7)).isoformat()}
    heute = stand.setdefault(nacht, {})
    fehler = []
    for pf in plattformen:
        texte = polar_texte(j, pf)
        for spr in sprachen:
            schon = heute.get(f"{pf}-{spr}", 0)
            if schon >= j["stufe"]:
                continue
            text = ohne_link(texte[spr]) if pf == "x" else texte[spr]
            if laenge(text, pf) > PLATTFORM[pf]["max"]:   # lange Richtungsangabe: lieber ohne Link als gar nicht
                text = ohne_link(text)
            schluessel = f"polar-kiel-{nacht}-s{j['stufe']}" + ("-en" if spr == "en" else "")
            print(f"=== {pf} {schluessel} ({laenge(text, pf)} Zeichen)\n{text}\n")
            if laenge(text, pf) > PLATTFORM[pf]["max"]:
                fehler.append(f"zu lang: {pf} {spr}")
                continue
            if probe:
                continue
            try:
                print("gepostet:", POSTER[pf][1](text, schluessel, sprache=spr) if pf != "x"
                      else poste_x(text, schluessel))
            except XFehler as f:
                fehler.append(f"{pf} {spr}: {f}")
                if f.code == X_UNKLAR:   # vielleicht gepostet: nicht wiederholen
                    heute[f"{pf}-{spr}"] = j["stufe"]
                continue
            except Exception as f:  # noqa: BLE001  naechster Takt versucht es wieder
                fehler.append(f"{pf} {spr}: {type(f).__name__}: {f}")
                continue
            heute[f"{pf}-{spr}"] = j["stufe"]
            with open(pfad + ".neu", "w", encoding="utf-8") as f:   # nach jedem Post sichern
                json.dump(stand, f, indent=1)
            os.replace(pfad + ".neu", pfad)
    if fehler:
        sys.exit("Polarlicht-Alarm unvollstaendig: " + "; ".join(fehler))


# ---- Asteroiden naeher als der Mond (Wyse, hoechstens ein Post je Tag, Plattform und Sprache) ----
# Quelle /sat/asteroiden.json. Dran sind Vorbeifluege der letzten AST_TAGE Tage (viele werden erst danach entdeckt) und der
# naechsten 24 h, die noch nicht gepostet sind; der naechste kommt ins Bild, die anderen als Namen. Stand in AST_STAND (JSON).
AST_URL = os.environ.get("AST_URL") or f"{SEITE}/sat/asteroiden.json"
AST_SEITE = os.environ.get("AST_SEITE") or SEITE
AST_TAGE = 4


def ast_neue(d, schon, jetzt):
    """noch nicht gepostete Vorbeifluege naeher als der Mond, der naechste zuerst; sehr unsichere Zeiten zaehlen nicht"""
    grenze = (jetzt - dt.timedelta(days=AST_TAGE), jetzt + dt.timedelta(hours=24))
    return sorted((x for x in d["vorbei"] + d["kommt"] if x["ld"] < 1 and x["des"] not in schon
                   and x.get("pm") is not None and x["pm"] <= 720 and grenze[0] <= lokal(x["t"]) <= grenze[1]), key=lambda x: x["ld"])


def ast_text(neue, spr, jetzt, pf):
    """(Text, Kennungen der genannten Asteroiden); Zeiten deutsch in Ortszeit, englisch in UTC, auf die Minute abgeschnitten wie auf der Seite"""
    x, de = neue[0], spr == "de"
    t = lokal(x["t"]) if de else lokal(x["t"]).astimezone(dt.timezone.utc)
    vorbei = t <= jetzt
    km = f"{round(x['km'], -3):,}"
    zahl = lambda w: f"{w:.0f}" if w >= 10 else f"{w:.1f}"
    gr = "–".join(zahl(w) for w in x["d"]) if x.get("d") else None
    etwa = (x.get("pm") or 0) > 10
    danach = vorbei and x.get("erst") and x["erst"] > x["t"][:10]
    if de:
        text = (f"☄️ Asteroid {x['name']} {'ist' if vorbei else 'fliegt'} am {t.day}. {MONAT[t.month - 1]} {'gegen' if etwa else 'um'} "
                f"{t.hour}:{t:%M} Uhr in {km.replace(',', '.')} km Abstand an der Erde {'vorbeigeflogen' if vorbei else 'vorbei'}. "
                f"Das sind {x['ld'] * 100:.0f} % der Mondentfernung.\n\n"
                + (f"Größe etwa {gr.replace('.', ',')} m. " if gr else "") + ("Entdeckt wurde er erst danach." if danach else "")).strip()
        rest, url = "Auch näher als der Mond: ", f"{SEITE}/asteroiden/"
    else:
        text = (f"☄️ Asteroid {x['name']} {'passed' if vorbei else 'will pass'} Earth on {t.day} {MONAT_EN[t.month - 1]} at "
                f"{'about ' if etwa else ''}{t:%H:%M} UTC, {km} km away. That is {x['ld'] * 100:.0f}% of the Moon's distance.\n\n"
                + (f"Size: about {gr} m. " if gr else "") + ("It was discovered only afterwards." if danach else "")).strip()
        rest, url = "Also closer than the Moon: ", f"{SEITE}/en/asteroiden/"
    fuss = "" if pf == "x" else f"\n\n{url}"
    for n in range(min(3, len(neue) - 1), -1, -1):
        ganz = text + ("\n\n" + rest + ", ".join(y["name"] for y in neue[1:n + 1]) + "." if n else "") + fuss
        if laenge(ganz, pf) <= PLATTFORM[pf]["max"]:
            return ganz, [y["des"] for y in neue[:n + 1]]
    raise ValueError("Asteroiden-Post zu lang")


def ast_bild(x, spr, ordner):
    url = f"{AST_SEITE}/{'en/' if spr == 'en' else ''}asteroiden/?bild={urllib.parse.quote(x['des'])}"
    if 'data-fertig="1"' not in _chrome("--window-size=1000,563", "--dump-dom", url):
        raise RuntimeError("Bildseite nicht fertig geladen")
    pfad = os.path.join(ordner, f"ast_{spr}.png")
    _chrome("--window-size=1000,563", "--force-device-scale-factor=1.6", f"--screenshot={os.path.abspath(pfad)}", url)
    if not os.path.exists(pfad) or os.path.getsize(pfad) < 20000:
        raise RuntimeError("Bild fehlt")
    p = f"{x['ld'] * 100:.0f}"
    return {"pfad": pfad, "url": url, "alt": (f"Schema: Die Bahn von Asteroid {x['name']} verläuft in {p} % der Mondentfernung an der Erde vorbei." if spr == "de"
                                              else f"Diagram: the path of asteroid {x['name']} passes the Earth at {p}% of the Moon's distance.")}


def asteroiden_post(plattformen, sprachen, probe, ordner):
    jetzt = dt.datetime.now(TZ)
    with urllib.request.urlopen(AST_URL + (f"?nc={int(jetzt.timestamp())}" if AST_URL.startswith("http") else ""), timeout=30) as r:
        d = json.load(r)
    if d.get("v") != 1 or jetzt - lokal(d["erzeugt"]) > dt.timedelta(hours=36):
        return print("Asteroiden-Daten veraltet, kein Post")
    pfad, heute = os.environ.get("AST_STAND", "ast_stand.json"), jetzt.date().isoformat()
    try:
        with open(pfad, encoding="utf-8") as f:
            stand = json.load(f)
    except FileNotFoundError:
        stand = {}          # unlesbar: lieber abbrechen als doppelt posten

    def sichern():
        with open(pfad + ".neu", "w", encoding="utf-8") as f:
            json.dump(stand, f, indent=1)
        os.replace(pfad + ".neu", pfad)
    fehler, bilder = [], {}
    for pf in plattformen:
        for spr in sprachen:
            s = stand.setdefault(f"{pf}-{spr}", {"tag": "", "namen": []})
            neue = ast_neue(d, s["namen"], jetzt)
            if s["tag"] == heute or not neue:
                continue
            try:
                text, genannt = ast_text(neue, spr, jetzt, pf)
                k = (neue[0]["des"], spr)
                bild = [bilder.setdefault(k, None) or ast_bild(neue[0], spr, ordner)]
                bilder[k] = bild[0]
                schluessel = f"ast-{heute}-{spr}"
                print(f"=== {pf} {schluessel} ({laenge(text, pf)} Zeichen)\n{text}\n[Bild {bild[0]['pfad']}\n Alt: {bild[0]['alt']}]\n")
                if probe:
                    continue
                vorher = list(s["namen"])
                if pf == "x":       # X erkennt Doppeltes nicht: vor dem Senden vormerken, auch fuer einen Abbruch mittendrin
                    s.update(tag=heute, namen=(vorher + genannt)[-60:])
                    sichern()
                try:
                    print("gepostet:", poste_x(text, schluessel, bild) if pf == "x" else
                          (sonder_mastodon if pf == "mastodon" else sonder_bluesky)(text, bild, spr, schluessel))
                except XFehler as f:
                    if f.code != X_UNKLAR:   # sicher nicht gepostet: morgen wieder dran
                        s["namen"] = vorher
                        sichern()
                    raise
                s.update(tag=heute, namen=(vorher + genannt)[-60:])
                sichern()
            except (Exception, SystemExit) as f:  # noqa: BLE001  andere Plattformen laufen weiter; Mastodon und Bluesky
                fehler.append(f"{pf} {spr}: {type(f).__name__}: {f}")   # erkennen Doppeltes, der naechste Takt darf wiederholen
    if fehler:
        sys.exit("Asteroiden-Post unvollstaendig: " + "; ".join(fehler))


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
    a.add_argument("--sprache", choices=SPRACHEN, action="append", help="nur diese Sprache(n); Standard: alle")
    a.add_argument("--polarlicht", action="store_true", help="Polarlicht-Alarm pruefen und ggf. posten (Wyse, alle 10 min)")
    a.add_argument("--asteroiden", action="store_true", help="neue Vorbeifluege naeher als der Mond posten (Wyse, taeglich)")
    x = a.parse_args()
    if x.sonderpost:   # X nimmt nur das erste Bild
        pf = x.plattform or [p for p, (env, _) in POSTER.items()
                             if x.probe or all(os.environ.get(v) for v in env)]
        return sonderpost(x.sonderpost, pf, x.probe)
    if x.asteroiden:
        pf = x.plattform or [p for p, (env, _) in POSTER.items() if x.probe or all(os.environ.get(v) for v in env)]
        return asteroiden_post(pf, x.sprache or SPRACHEN, x.probe, x.ausgabe or ".")
    if x.polarlicht:
        pf = x.plattform or [p for p, (env, _) in POSTER.items() if x.probe or all(os.environ.get(v) for v in env)]
        return polarlicht_alarm(pf, x.sprache or SPRACHEN, x.probe)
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
        for tag, spr in ((t, s) for t in tage for s in (x.sprache or SPRACHEN)):
            # Zeitraum-Probe: nur Hoehepunkte und Wochenueberblick, ohne Abendpost und Bilder (schnell)
            try:
                plan = ([(k, t, []) for k, t in posts_fuer(tag, pf, spr=spr)] if len(tage) > 1 else
                        tagesplan(tag, pf, bilder=not x.ohne_bild, ordner=ordner, spr=spr))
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
                        print("gepostet:", poster(text, bild, spr, schluessel))
                    else:
                        print("gepostet:", POSTER[pf][1](text, schluessel, spr))
    print(f"{n} Posts" + (" (Probe, nichts gepostet)" if x.probe else ""))


if __name__ == "__main__":
    try:
        main()
    except XFehler as f:
        print("FEHLER", f, file=sys.stderr)
        sys.exit(f.code)
