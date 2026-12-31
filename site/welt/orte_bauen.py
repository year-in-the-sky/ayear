#!/usr/bin/env python3
"""orte_bauen.py <cities5000.txt> <admin1CodesASCII.txt> <ziel> - grosse Ortsliste der Weltseite aus GeoNames (CC BY 4.0).
ziel/orte.json: nach Einwohnern sortiert, spaltenweise {"n": Namen mit \\n, "l": Laender je Ort (2 Zeichen), "p": [lat*100, lon*100, Hoehe, Zone, Region]}
ziel/orte_<sprache>.json: {"index": Name} in der Schrift der Sprache (ru, zh, ja, hi, ar) fuer Orte ab 30 000 Einwohnern."""
import json, pathlib, re, sys
q, adm, ziel = (pathlib.Path(a) for a in sys.argv[1:4])
region = {z.split("\t")[0]: z.split("\t")[1] for z in adm.read_text(encoding="utf-8").splitlines()}
o = [z.split("\t") for z in q.read_text(encoding="utf-8").splitlines()]
o = [z for z in o if z[7] not in ("PPLX", "PPLH", "PPLQ", "PPLW")]                       # keine Stadtteile, keine aufgegebenen Orte
o.sort(key=lambda z: -int(z[14] or 0))
zonen, regionen, p = {}, {}, []
for z in o:
    p += [round(float(z[4]) * 100), round(float(z[5]) * 100), max(0, int(z[15] or z[16] or 0)) if int(z[15] or z[16] or 0) < 6000 else 0,
          zonen.setdefault(z[17], len(zonen)), regionen.setdefault(region.get(f"{z[8]}.{z[10]}", ""), len(regionen))]
S = {"ru": r"[А-Яа-яЁё\- ]+", "zh": r"[\u4e00-\u9fff·]+", "ja": r"[\u30a0-\u30ff\u4e00-\u9fff・=]*[\u30a0-\u30ff][\u30a0-\u30ff\u4e00-\u9fff・=]*",
     "hi": r"[\u0900-\u097f \-]+", "ar": r"[\u0621-\u063a\u0641-\u064a \-]+"}
ziel.mkdir(parents=True, exist_ok=True)
schreib = lambda n, d: (ziel / n).write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
schreib("orte.json", {"v": 1, "quelle": "GeoNames (geonames.org), CC BY 4.0", "zonen": list(zonen), "regionen": list(regionen), "n": "\n".join(z[1] for z in o), "l": "".join(z[8] for z in o), "p": p})
for s, m in S.items():
    d = {}
    for i, z in enumerate(o):
        if int(z[14] or 0) < 30000: break
        t = [a for a in z[3].split(",") if re.fullmatch(m, a)]
        if s == "ja" and z[8] == "JP": t = [a for a in z[3].split(",") if re.fullmatch(r"[\u4e00-\u9fff\u3040-\u30ff]+", a)] or t
        if s == "ja": t.sort(key=lambda a: not re.search(r"[\u4e00-\u9fff]", a) if z[8] == "JP" else 0)
        if t: d[i] = t[0]
    schreib(f"orte_{s}.json", d); print(s, len(d), [d.get(i) for i in (3, 20, 60)])
print(len(o), "Orte", [z[1] for z in o[:5]])
