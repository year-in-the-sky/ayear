#!/usr/bin/env python3
"""Himmelsbot: postet Ereignisse von Year in the Sky auf Mastodon.

Liest die veroeffentlichten Ereignisdaten der Seite (…/<Jahr>/daten/ereignisse_<ort>_<Jahr>.json)
und postet
  - montags einen Wochenueberblick „Diese Woche am Himmel“,
  - am Vortag eines Hoehepunkts einen eigenen Hinweis.
Ohne Zustand: was gepostet wird, folgt allein aus dem Datum. Ein Idempotency-Key verhindert
Doppelposts, wenn derselbe Lauf wiederholt wird.

Umgebung:
  MASTODON_INSTANZ  z. B. https://astrodon.social
  MASTODON_TOKEN    Zugriffstoken mit Recht write:statuses (nur als Secret, nie ins Repo)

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
MAX_ZEICHEN = 500
LINK_ZEICHEN = 23          # Mastodon zaehlt jeden Link als 23 Zeichen
TAGS = "#Astronomie #Sternenhimmel #Kiel"
WOCHENTAG = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
MONAT = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
         "Oktober", "November", "Dezember"]
# Hoehepunkt: von der Seite als solcher markiert, oder hoher Rang, oder seltene Art
RANG_HOEHEPUNKT = 0.5
RANG_ART = {"fin": 0.3, "kom": 0.3, "met": 0.35}   # niedrigere Schwelle fuer seltene Arten
# Wochenueberblick: hoechstens so viele Eintraege, nur ab diesem Rang
WOCHE_MAX = 6
RANG_WOCHE = 0.08
JE_TYP = {"trab": 1, "bed": 2}   # Jupitermonde und Sternbedeckungen sonst uebermaechtig

_cache = {}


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


def ereignisse(ort, von, bis):
    """alle sichtbaren Ereignisse mit lokalem Datum in [von, bis]"""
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
            t = ortszeit(e)
            if t is None or not (von <= t.date() <= bis):
                continue
            e = dict(e, _t=t, _link=f"{SEITE}{pfad}#e-{e['id']}",
                     _hp=e["id"] in hp or e.get("rang", 0) >= RANG_ART.get(e.get("typ"), RANG_HOEHEPUNKT))
            out.append(e)
    return sorted(out, key=lambda e: e["_t"])


def laenge(text):
    return len(re.sub(r"https?://\S+", "x" * LINK_ZEICHEN, text))


def kuerze(satz, frei):
    """Text auf frei Zeichen kuerzen, moeglichst an einem Satzende"""
    if len(satz) <= frei:
        return satz
    teil = satz[:frei - 1]
    p = teil.rfind(". ")
    return teil[:p + 1] if p > frei * .5 else teil.rstrip() + "…"


def zeit_kurz(t):
    return f"{WOCHENTAG[t.weekday()]} {t:%H:%M}"


def post_hoehepunkt(e):
    t = e["_t"]
    kopf = f"Morgen am Himmel über Kiel, {WOCHENTAG[t.weekday()]} {t.day}. {MONAT[t.month - 1]}, {t:%H:%M} Uhr:\n{e['titel_de']}"
    fuss = f"\n\n{e['_link']}\n{TAGS}"
    frei = MAX_ZEICHEN - laenge(kopf + fuss) - 2
    text = e.get("text_de", "")
    if e.get("hinweis_de"):
        text = f"{text} {e['hinweis_de']}".strip()
    return kopf + ("\n\n" + kuerze(text, frei) if text and frei > 40 else "") + fuss


def post_woche(montag, liste):
    sonntag = montag + dt.timedelta(days=6)
    if montag.month == sonntag.month:
        spanne = f"{montag.day}.–{sonntag.day}. {MONAT[sonntag.month - 1]}"
    else:
        spanne = f"{montag.day}. {MONAT[montag.month - 1]} – {sonntag.day}. {MONAT[sonntag.month - 1]}"
    kopf = f"Diese Woche am Himmel über Kiel ({spanne}):\n"
    jahr = sonntag.year if sonntag.year != montag.year and sonntag.day >= 4 else montag.year
    fuss = f"\nAlle Ereignisse: {SEITE}/{jahr}/\n{TAGS}"
    kandidaten = sorted((e for e in liste if (e.get("rang", 0) >= RANG_WOCHE or e["_hp"])
                         and not (e.get("typ") == "bed" and (e.get("mag") or 0) > 6.5)),
                        key=lambda e: (not e["_hp"], -e.get("rang", 0)))
    wahl, je_typ = [], {}
    for e in kandidaten:          # Abwechslung: je Art hoechstens JE_TYP Eintraege
        if len(wahl) >= WOCHE_MAX:
            break
        if je_typ.get(e["typ"], 0) >= JE_TYP.get(e["typ"], 2) and not e["_hp"]:
            continue
        je_typ[e["typ"]] = je_typ.get(e["typ"], 0) + 1
        wahl.append(e)
    wahl.sort(key=lambda e: e["_t"])
    zeilen = []
    for e in wahl:
        z = f"• {zeit_kurz(e['_t'])} {e['titel_de']}"
        if laenge(kopf + "\n".join(zeilen + [z]) + fuss) > MAX_ZEICHEN:
            break
        zeilen.append(z)
    if not zeilen:
        return None
    return kopf + "\n".join(zeilen) + "\n" + fuss


def posts_fuer(tag, ort="kiel"):
    """(schluessel, text) aller Posts, die an diesem Tag faellig sind"""
    out = []
    morgen = tag + dt.timedelta(days=1)
    for e in ereignisse(ort, morgen, morgen):
        if e["_hp"]:
            out.append((f"hp-{ort}-{e['id']}", post_hoehepunkt(e)))
    if tag.weekday() == 0:
        p = post_woche(tag, ereignisse(ort, tag, tag + dt.timedelta(days=6)))
        if p:
            out.append((f"woche-{ort}-{tag:%Y-%m-%d}", p))
    return out


def poste(text, schluessel):
    instanz = os.environ["MASTODON_INSTANZ"].rstrip("/")
    token = os.environ["MASTODON_TOKEN"]
    daten = urllib.parse.urlencode({"status": text, "visibility": "public", "language": "de"}).encode()
    req = urllib.request.Request(f"{instanz}/api/v1/statuses", data=daten, method="POST", headers={
        "Authorization": f"Bearer {token}", "Idempotency-Key": schluessel,
        "User-Agent": "year-in-the-sky-himmelsbot"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r).get("url")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--probe", action="store_true", help="nur anzeigen, nichts posten")
    a.add_argument("--datum", help="Tag JJJJ-MM-TT (Standard: heute in Berlin)")
    a.add_argument("--von"), a.add_argument("--bis")
    x = a.parse_args()
    if x.von:
        tage = [dt.date.fromisoformat(x.von) + dt.timedelta(days=i) for i in
                range((dt.date.fromisoformat(x.bis) - dt.date.fromisoformat(x.von)).days + 1)]
    else:
        tage = [dt.date.fromisoformat(x.datum) if x.datum else dt.datetime.now(TZ).date()]
    if len(tage) > 1 and not x.probe:
        sys.exit("--von/--bis nur mit --probe")
    n = 0
    for tag in tage:
        for schluessel, text in posts_fuer(tag):
            n += 1
            print(f"=== {tag} {schluessel} ({laenge(text)} Zeichen)\n{text}\n")
            if laenge(text) > MAX_ZEICHEN:
                sys.exit(f"zu lang: {schluessel}")
            if not x.probe:
                print("gepostet:", poste(text, schluessel))
    print(f"{n} Posts" + (" (Probe, nichts gepostet)" if x.probe else ""))


if __name__ == "__main__":
    main()
