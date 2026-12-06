#!/usr/bin/env python3
"""
orte.py - Standortliste fuer alle ayear-Werkzeuge (data/orte.json), damit Orte und Regionen ohne Neurechnung des
Ganzen ergaenzt werden koennen. Format (build/spice/orte_kernel.py prueft es streng):
  {"v": 1, "standard": "kiel", "orte": [{"id": "kiel", "kuerzel": "KIELSTW", "naif": 399800,
     "name_de": "Kiel", "name_en": "Kiel", "lang_de": "Sternwarte (STW) Kiel", "lang_en": "...",
     "lat": .., "lon": .. (Ost positiv), "hoehe": m, "tz": "Europe/Berlin", "region_de": .., "region_en": .., "seit": 2027}]}
  Gelesen wird tolerant (auch name/kurz als Text oder {"de","en"}, h|hoehe, breite/laenge, Liste ohne Huelle).
Schluessel ist das SPICE-Kuerzel (KIELSTW), das auch die C-Programme als Standort bekommen; die id (kiel, fuer URLs
/<ort>/<J>/) wird ebenso angenommen. Ohne Datei gilt der eingebaute Standard KIELSTW.
Datei: Umgebung AYEAR_ORTE, sonst $AYEAR/data/orte.json, sonst <repo>/data/orte.json.

    import orte
    o = orte.ort("KIELSTW")      -> {"id": "KIELSTW", "slug": "kiel", "name": {"de","en"} (lang, Fliesstext),
                                     "kurz": {"de","en"} (name_*, "von Kiel aus"), "titel": {"de","en"} (Feld kurz,
                                     "STW Kiel", fuer Titel; sonst = name), "region": {"de","en"}, "lat", "lon", "h", "tz", "naif"}
    orte.alle(), orte.standard()
CLI fuer die run-Skripte:  eval "$(python3 orte.py KIELSTW --sh)"   (wie build/run_ort.sh)
    -> export AYEAR_TZ  AYEAR_ORT_NAME[_EN] (Titel)  AYEAR_ORT_LANG[_EN]  AYEAR_ORT_KURZ[_EN]  AYEAR_ORT_REGION[_EN]  AYEAR_ORT_UEBER[_EN]
              AYEAR_ORT_KARTE  AYEAR_ORT_LAT  AYEAR_ORT_LON  AYEAR_ORT_H  AYEAR_ORT_ID  AYEAR_ORT_SLUG   (orte.umgebung(o))
"""
import json
import os
import pathlib
import shlex
import sys

EINGEBAUT = {"id": "KIELSTW", "slug": "kiel", "naif": 399800,
             "name": {"de": "Sternwarte (STW) Kiel", "en": "Kiel observatory (STW)"}, "kurz": {"de": "Kiel", "en": "Kiel"},
             "titel": {"de": "STW Kiel", "en": "STW Kiel"},
             "region": {"de": "Norddeutschland", "en": "Northern Germany"}, "karte": "europa",
             "lat": 54.3333, "lon": 10.1803, "h": 20.0, "tz": "Europe/Berlin"}


def datei():
    if os.environ.get("AYEAR_ORTE"):
        return pathlib.Path(os.environ["AYEAR_ORTE"])
    if os.environ.get("AYEAR"):
        p = pathlib.Path(os.environ["AYEAR"]) / "data" / "orte.json"
        if p.exists():
            return p
    return pathlib.Path(__file__).resolve().parent.parent.parent / "data" / "orte.json"


def _zwei(w, ersatz):
    if isinstance(w, dict):
        de = w.get("de") or w.get("en") or ersatz
        return {"de": de, "en": w.get("en") or de}
    return {"de": w or ersatz, "en": w or ersatz}


def _paar(e, stamm):
    """name_de/name_en -> {"de","en"} oder None"""
    if e.get(f"{stamm}_de") or e.get(f"{stamm}_en"):
        return {"de": e.get(f"{stamm}_de"), "en": e.get(f"{stamm}_en")}
    return None


def _norm(k, e):
    g = lambda *ns, d=None: next((e[n] for n in ns if n in e and e[n] is not None), d)  # noqa: E731
    i = str(g("kuerzel", "kennung", "code", "id", d=k) or "").upper()
    slug = str(g("id", d=i)).lower()
    # Format orte.json: lang_* = voller Name, name_* = kurzer Name ("von Kiel aus")
    lang, kurzp = _paar(e, "lang"), _paar(e, "name")
    name = _zwei(lang or g("name", "titel") or kurzp, i)
    kurz = _zwei(kurzp if lang else g("kurz", "kurzname"), name["de"] or i)
    # Titelname fuer Titel und enge Beschriftungen ("STW Kiel"): Feld kurz bzw. kurz_de/kurz_en, sonst der lange Name
    titel = _zwei(_paar(e, "kurz") or (g("kurz") if lang else None) or name, name["de"] or i)
    region = _zwei(_paar(e, "region") or g("region"), "")
    # ueber_de/_en: ganze Wendung mit Artikel ("über dem Nordosten der USA"); leer = Rueckfall "über <Region>"
    ueber = _zwei(_paar(e, "ueber") or g("ueber"), "")
    return {"id": i, "slug": slug, "naif": g("naif"), "name": name, "kurz": kurz, "titel": titel, "region": region,
            "ueber": ueber, "karte": g("karte", d=""),
            "lat": float(g("lat", "breite")), "lon": float(g("lon", "laenge")),
            "h": float(g("h", "hoehe", "alt", d=0.0)), "tz": g("tz", "zeitzone", d="Europe/Berlin")}


def _laden():
    p = datei()
    if not p.exists():
        return EINGEBAUT["id"], {EINGEBAUT["id"]: dict(EINGEBAUT)}
    d = json.loads(p.read_text(encoding="utf-8"))
    std = None
    if isinstance(d, dict) and "orte" in d:
        std, d = d.get("standard"), d["orte"]
    if isinstance(d, dict):
        liste = [_norm(k, v) for k, v in d.items()]
    else:
        liste = [_norm(None, v) for v in d]
    o = {x["id"]: x for x in liste}
    if EINGEBAUT["id"] not in o:
        o[EINGEBAUT["id"]] = dict(EINGEBAUT)
    return (_schluessel(o, std) if std else None) or EINGEBAUT["id"], o


def _schluessel(o, i):
    """Kuerzel (KIELSTW) oder id (kiel) -> Kuerzel; None, wenn unbekannt"""
    i = str(i)
    if i.upper() in o:
        return i.upper()
    return next((k for k, v in o.items() if v.get("slug") == i.lower()), None)


def alle():
    return _laden()[1]


def standard():
    return _laden()[0]


def ort(i=None):
    s, o = _laden()
    k = _schluessel(o, i) if i else s
    if k is None:
        raise KeyError(f"Ort {i} fehlt in {datei()} (bekannt: {', '.join(sorted(o))})")
    return o[k]


def umgebung(o):
    """Umgebungsvariablen eines Orts, Vertrag wie build/run_ort.sh (sprache.ort_name/ort_region lesen sie):
    NAME = Titelname (kurz_*, "STW Kiel"), LANG = langer Name (Fliesstext), KURZ = name_* ("von Kiel aus"),
    REGION = region_*, UEBER = ueber_* ("über dem Nordosten der USA", optional), KARTE = Kartenhintergrund ("europa", leer = um den Ort), dazu TZ, LAT, LON, H, ID, SLUG"""
    return {"AYEAR_TZ": o["tz"], "AYEAR_ORT_NAME": o["titel"]["de"], "AYEAR_ORT_NAME_EN": o["titel"]["en"],
            "AYEAR_ORT_LANG": o["name"]["de"], "AYEAR_ORT_LANG_EN": o["name"]["en"],
            "AYEAR_ORT_KURZ": o["kurz"]["de"], "AYEAR_ORT_KURZ_EN": o["kurz"]["en"],
            "AYEAR_ORT_REGION": o["region"]["de"], "AYEAR_ORT_REGION_EN": o["region"]["en"],
            "AYEAR_ORT_UEBER": o.get("ueber", {}).get("de", ""), "AYEAR_ORT_UEBER_EN": o.get("ueber", {}).get("en", ""),
            "AYEAR_ORT_KARTE": o.get("karte") or "", "AYEAR_ORT_LAT": o["lat"], "AYEAR_ORT_LON": o["lon"],
            "AYEAR_ORT_H": o["h"], "AYEAR_ORT_ID": o["id"], "AYEAR_ORT_SLUG": o["slug"]}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")   # Windows-Python schreibt sonst cp1252, bash gibt "ü" als 0xFC weiter
    a =[x for x in sys.argv[1:] if not x.startswith("--")]
    o = ort(a[0] if a else None)
    if "--sh" in sys.argv:
        for k, v in umgebung(o).items():
            print(f"export {k}={shlex.quote(str(v))}")
    else:
        print(json.dumps(o, ensure_ascii=False))
