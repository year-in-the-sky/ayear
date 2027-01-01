#!/usr/bin/env python3
"""
finsternisse_angleichen.py <PAGES_KLON> [--schreiben]

Uebernimmt die genauen Kieler Werte der Sonnenfinsternisse aus orte_nord_<ort>_<J>.json (NAIF SPICE) in den Katalog,
die Startseitendaten und die Jahres-ICS. Der Katalog rechnet im Minutenraster und lag 1-3 Minuten daneben; ohne
diesen Schritt widersprechen sich Kopf und Ortstabelle der Ereignisseite. Nach orte_nord.py ausfuehren, auch nach
einer neuen Jahresrechnung. Zeiten werden auf die Minute gerundet.
"""
import datetime as dt
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from zeit import ortszeit, setze_zone  # noqa: E402

repo, schreiben = pathlib.Path(sys.argv[1]), "--schreiben" in sys.argv


def minute(s):
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00")) + dt.timedelta(seconds=30)
    return t.replace(second=0, microsecond=0)


iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")
speichern = lambda p, d: p.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8",
                                      newline="\n")
for p in sorted(repo.glob("20*/daten/ereignisse_*_20*.json")):
    j, K = int(p.parent.parent.name), json.loads(p.read_text(encoding="utf-8"))
    ort = K["ort"]["id"]
    nord, hq = p.parent / f"orte_nord_{ort}_{j}.json", p.parent / f"heute_{ort}_{j}.json"
    if not nord.exists():
        continue
    setze_zone(K["ort"]["tz"])
    N, H = json.loads(nord.read_text(encoding="utf-8"))["ereignisse"], json.loads(hq.read_text(encoding="utf-8"))
    ics = {x: (p.parent.parent / "dateien" / f"ereignisse_{ort}_{j}_{x}.ics") for x in ("de", "en")}
    I = {x: q.read_bytes().decode("utf-8") for x, q in ics.items() if q.exists()}
    n = 0
    for e in K["ereignisse"]:
        k = (N.get(e["id"]) or {}).get(ort) or {}
        if e["typ"] != "fin" or not e["art"].startswith("sofi") or e["sicht"] != "ja" or "bedeckung" not in k:
            continue
        b, m, z = (minute(k[x]) for x in ("beginn", "utc", "ende"))
        alt_m, neu_m = e["ortszeit"][11:16], f"{ortszeit(m):%H:%M}"
        alt = [(round(e[x] * 100), round(k[x] * 100)) for x in ("groesse", "bedeckung")]

        def text(s):
            s = s.replace(alt_m, neu_m)
            for (a, c), worte in zip(alt, (("des Sonnendurchmessers", "of the Sun"), ("der Sonnenfl", "of its area"))):
                for w in worte:
                    s = re.sub(rf"(?<!\d){a}( ?%) {w}", rf"{c}\1 {w}", s)
            return s
        vorher = (e["beginn"], e["utc"], e["ende"])
        for x in ("text_de", "text_en"):
            e[x] = text(e[x])
        e.update(beginn=iso(b), utc=iso(m), ende=iso(z), ortszeit=ortszeit(m).isoformat(timespec="minutes"),
                 groesse=k["groesse"], bedeckung=k["bedeckung"])
        for h in H["ereignisse"]:
            if h["id"] == e["id"]:
                h.update(t=e["utc"], xde=e["text_de"], xen=e["text_en"])
        for x in I:
            def block(g):
                s = text(g[0])
                s = re.sub(r"DTSTART:\w+", "DTSTART:" + b.strftime("%Y%m%dT%H%M%SZ"), s)
                return re.sub(r"DTEND:\w+", "DTEND:" + z.strftime("%Y%m%dT%H%M%SZ"), s)
            I[x] = re.sub(rf"UID:{re.escape(e['id'])}-.*?END:VEVENT", block, I[x], flags=re.S)
        n += 1
        print(e["id"], [s[11:16] for s in vorher], "->", [s[11:16] for s in (e["beginn"], e["utc"], e["ende"])], alt)
        print("   ", e["text_de"], "|", e["text_en"])
    if n and schreiben:
        K["ereignisse"].sort(key=lambda e: e["utc"])
        speichern(p, K); speichern(hq, H)
        for x, s in I.items():
            ics[x].write_bytes(s.encode("utf-8"))
