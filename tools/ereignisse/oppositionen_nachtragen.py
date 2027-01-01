#!/usr/bin/env python3
"""
oppositionen_nachtragen.py <PAGES_KLON> [--schreiben]

Berichtigt in den veroeffentlichten Katalogen (<J>/daten/ereignisse_<ort>_<J>.json) den Zeitpunkt der Oppositionen
(Felder utc, ortszeit), ohne das Jahr neu zu rechnen; gleiche Rechnung wie ereignisse.py (opposition_genau).
Nacht, beste Zeit, Hoehe und heute_<ort>_<J>.json bleiben, sie waren richtig. Ohne --schreiben nur anzeigen.
"""
import datetime as dt
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ereignisse as er  # noqa: E402

repo = pathlib.Path(sys.argv[1])
n = tage = 0
for p in sorted(repo.glob("20*/daten/ereignisse_*_20*.json")):
    j = int(p.parent.parent.name)
    K = json.loads(p.read_text(encoding="utf-8"))
    er.setze_zone(K["ort"]["tz"])
    web = er.Web(next(p.parent.glob(f"WEB_*_{j}.json")), j, repo / "himmel" / f"bahnen_{j}.json")
    for e in K["ereignisse"]:
        if e["typ"] != "pla" or e["art"] != "opposition":
            continue
        m = web.d["planeten"][e["objekt"]]["mag"]
        el = m["el"]
        i = max(range(len(el)), key=lambda q: el[q])
        t = er.opposition_genau(web, e["objekt"], web.zeit(m["t0"] + i * m["dt"]), el, i)
        o = er.ortszeit(t).isoformat(timespec="minutes")
        n += 1
        tage += o[:10] != e["ortszeit"][:10]
        print(j, e["objekt"], e["ortszeit"], "->", o)
        e["utc"], e["ortszeit"] = er.iso(t), o
    K["ereignisse"].sort(key=lambda e: e["utc"])
    if "--schreiben" in sys.argv:
        p.write_text(json.dumps(K, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
print(n, "Oppositionen,", tage, "mit anderem Datum")
