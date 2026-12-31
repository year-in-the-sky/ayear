#!/usr/bin/env python3
"""sprachzonen.py - Zeitzone -> Sprache der Weltseite (src/sprachzonen.json), aus tzdata zone.tab (gemeinfrei).
Nur Laender, in denen eine der zehn Sprachen Amts- oder allgemeine Verkehrssprache ist; sonst kein Eintrag."""
import json
import pathlib
import tzdata

LAND = {k: v.split() for k, v in {
    "de": "DE AT CH LI LU", "en": "GB IE US CA AU NZ ZA NG GH KE UG ZM ZW BW NA MW LS SZ SL LR GM JM TT BB BS BZ GY AG DM GD KN LC VC MT SG PH PK FJ PG SB VU WS TO KI TV NR MH FM PW GU AS MP VI VG AI BM KY FK GI GG JE IM MS TC SH MU SC RW SS NF CC CX PN",
    "es": "ES MX GT HN SV NI CR PA CU DO PR CO VE EC PE BO PY CL AR UY GQ", "pt": "PT BR AO MZ CV GW ST",
    "fr": "FR MC BE SN CI ML BF NE TG BJ GN GA CG CD CM CF TD DJ MG HT GP MQ GF RE YT NC PF PM WF BL MF BI KM TF",
    "ru": "RU BY KZ KG", "zh": "CN TW HK MO", "ja": "JP", "hi": "IN",
    "ar": "EG SA AE QA KW BH OM YE IQ JO SY LB PS LY TN DZ MA MR SD EH"}.items()}
je = {l: s for s, ll in LAND.items() for l in ll}
zonen = {}
for z in (pathlib.Path(tzdata.__file__).parent / "zoneinfo" / "zone.tab").read_text(encoding="utf-8").splitlines():
    if z and not z.startswith("#"):
        land, _, name = z.split("\t")[:3]
        if land in je:
            zonen[name] = je[land]
ziel = pathlib.Path(__file__).parent / "src" / "sprachzonen.json"
ziel.write_text(json.dumps({"land": je, "zone": dict(sorted(zonen.items()))}, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
print(len(je), "Laender,", len(zonen), "Zonen,", ziel.stat().st_size, "Byte")
