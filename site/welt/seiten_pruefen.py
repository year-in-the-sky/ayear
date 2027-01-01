#!/usr/bin/env python3
"""Prueft die Uebersetzungen der vier gemeinsamen Seiten: seiten_pruefen.py VORLAGE.json SPRACHE.json …
Gleiche Schluessel, gleiche Platzhalter, gleiche HTML-Marken und Ziele, nichts leer; meldet Texte, die gleich wie im Englischen sind."""
import json
import re
import sys

V = json.load(open(sys.argv[1], encoding="utf-8"))
ERSATZ = {"{n} million km": [["{n}"], ["{lakh}"], ["{wan}"]], "{a} au ({n} billion km)": [["{a}", "{n}"], ["{a}", "{yi}"], ["{a}", "{mio}"]]}
schlecht = 0
for datei in sys.argv[2:]:
    D = json.load(open(datei, encoding="utf-8"))
    for s in V:
        for art, k in [("fehlt", k) for k in V[s] if k not in D.get(s, {})] + [("zu viel", k) for k in D.get(s, {}) if k not in V[s]]:
            print(datei, s, art, repr(k[:80])); schlecht += 1
        for k, en in V[s].items():
            t = D.get(s, {}).get(k)
            if t is None or s == "monate":
                continue
            f = lambda r, x: sorted(re.findall(r, x))
            ph = f(r"\{\w+\}", t)
            if ph != f(r"\{\w+\}", en) and ph not in ERSATZ.get(en, []):
                print(datei, s, "Platzhalter", repr(en[:60]), ph); schlecht += 1
            if f(r"<[^>]+>", t) != f(r"<[^>]+>", en):
                print(datei, s, "HTML", repr(en[:60])); schlecht += 1
            if not t.strip() or "\n" in t:
                print(datei, s, "leer/Umbruch", repr(en[:60])); schlecht += 1
            if t == en and re.search(r"[a-z]{4}", en):
                print(datei, s, "  gleich:", en[:70])
    if len(D.get("monate", {}).get("namen", [])) != 12:
        print(datei, "monate"); schlecht += 1
print("Fehler:", schlecht)
sys.exit(bool(schlecht))
