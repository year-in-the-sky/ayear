#!/usr/bin/env python3
"""Himmelsbot: postet Ereignisse von Year in the Sky auf Mastodon und Bluesky.

Liest die veroeffentlichten Ereignisdaten der Seite (…/<Jahr>/daten/ereignisse_<ort>_<Jahr>.json)
und postet
  - montags einen Wochenueberblick „Diese Woche am Himmel“,
  - morgens vor dem Beobachtungsfenster eines Hoehepunkts einen eigenen Hinweis
    („Heute Nacht …“, „Heute Abend …“, „Morgen …“; Grundlage ist die beste Beobachtungszeit).
Ohne Zustand: was gepostet wird, folgt allein aus dem Datum. Doppelposts bei wiederholtem Lauf
verhindern ein Idempotency-Key (Mastodon) bzw. ein fester Record-Schluessel (Bluesky).
Jede Plattform ist aktiv, sobald ihre Umgebungsvariablen gesetzt sind.

Umgebung (Zugangsdaten nur als Secret, nie ins Repo):
  MASTODON_INSTANZ      z. B. https://academiccloud.social
  MASTODON_TOKEN        Zugriffstoken mit Recht write:statuses
  BLUESKY_HANDLE        z. B. yearinthesky.bsky.social
  BLUESKY_APP_PASSWORT  App-Passwort (nicht das Kontopasswort)

Aufruf:
  himmelsbot.py                     heute (Europe/Berlin), postet
  himmelsbot.py --probe             nur anzeigen, nichts posten
  himmelsbot.py --datum 2027-08-01  so tun, als waere dieser Tag
  himmelsbot.py --probe --von 2027-01-01 --bis 2027-01-31   alle Posts eines Zeitraums anzeigen
Nur Standardbibliothek.
"""
import argparse, datetime as dt, json, os, re, sys, urllib.error, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

SEITE = "https://year-in-the-sky.github.io"
TZ = ZoneInfo("Europe/Berlin")
# je Plattform: Zeichengrenze, Laenge eines Links (None = volle Laenge), Eintraege im Wochenpost, Hashtags
PLATTFORM = {
    "mastodon": dict(max=500, link=23, woche_max=6, tags="#Astronomie #Sternenhimmel #Kiel"),
    "bluesky": dict(max=300, link=None, woche_max=4, tags="#Astronomie #Kiel"),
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
    return len(re.sub(r"https?://\S+", "x" * k, text)) if k else len(text)


def kuerze(satz, frei):
    """Text auf frei Zeichen kuerzen, moeglichst an einem Satzende"""
    if len(satz) <= frei:
        return satz
    teil = satz[:frei - 1]
    p = teil.rfind(". ")
    return teil[:p + 1] if p > frei * .5 else teil.rstrip() + "…"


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
    if e.get("hinweis_de"):
        text = f"{text} {e['hinweis_de']}".strip()
    return kopf + ("\n\n" + kuerze(text, frei) if text and frei > 40 else "") + fuss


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


def poste_bluesky(text, schluessel):
    global _bsky_sitzung
    if _bsky_sitzung is None:
        _bsky_sitzung = anfrage(f"{BSKY}/com.atproto.server.createSession", json_daten={
            "identifier": os.environ["BLUESKY_HANDLE"], "password": os.environ["BLUESKY_APP_PASSWORT"]})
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
        _bsky_sitzung = anfrage(f"{BSKY}/com.atproto.server.createSession", json_daten={
            "identifier": os.environ["BLUESKY_HANDLE"], "password": os.environ["BLUESKY_APP_PASSWORT"]})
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
          "bluesky": (("BLUESKY_HANDLE", "BLUESKY_APP_PASSWORT"), poste_bluesky)}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--probe", action="store_true", help="nur anzeigen, nichts posten")
    a.add_argument("--datum", help="Tag JJJJ-MM-TT (Standard: heute in Berlin)")
    a.add_argument("--plattform", choices=list(PLATTFORM), action="append",
                   help="nur diese Plattform(en); Standard: alle mit gesetzten Zugangsdaten (Probe: alle)")
    a.add_argument("--von"), a.add_argument("--bis")
    a.add_argument("--sonderpost", help="einmaliger Post mit Bildern aus dieser JSON-Datei statt des Tageslaufs")
    x = a.parse_args()
    if x.sonderpost:
        pf = x.plattform or [p for p, (env, _) in POSTER.items() if x.probe or all(os.environ.get(v) for v in env)]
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
    n = 0
    for pf in plattformen:
        for tag in tage:
            for schluessel, text in posts_fuer(tag, pf):
                n += 1
                print(f"=== {pf} {tag} {schluessel} ({laenge(text, pf)} Zeichen)\n{text}\n")
                if laenge(text, pf) > PLATTFORM[pf]["max"]:
                    sys.exit(f"zu lang: {pf} {schluessel}")
                if not x.probe:
                    print("gepostet:", POSTER[pf][1](text, schluessel))
    print(f"{n} Posts" + (" (Probe, nichts gepostet)" if x.probe else ""))


if __name__ == "__main__":
    main()
