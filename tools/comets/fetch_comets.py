#!/usr/bin/env python3
"""
fetch_comets.py <CometEls.txt> <JAHR> <AUS_ELS> <AUS_QUELLEN.csv> [--cache DIR] [--grenze 12] [--holen]
fetch_comets.py <CometEls.txt> <JAHR> --holen [--cache DIR] [--grenze 12]     (nur den Horizons-Cache fuellen)

Bereitet die MPC-Kometenbahnen fuer ein Jahr vor (Eingabe fuer comets.c, gleiches Format):
  - erloschene/verlorene Kometen ("D/", "nD") fallen weg, ebenso ihre Bruchstuecke;
  - Bruchstuecke ("141P-A/...", "C/2019 Y4-B ...") fallen weg, wenn der Hauptkern in der Liste steht,
    sonst bleibt je Komet nur das erste Bruchstueck;
  - periodische Kometen, deren Bahnelemente von einer anderen Erscheinung stammen (Jahresmitte mehr als
    0,4 Umlaeufe vom MPC-Perihel entfernt), bekommen oskulierende Elemente zur Jahresmitte von JPL Horizons
    (numerisch integriert mit Planetenstoerungen und, soweit bestimmt, nichtgravitativen Kraeften). Dann
    gehoeren Perihelzeit und Bahn zur Erscheinung des Jahres. Klappt das nicht (kein Netz, Horizons kennt den
    Kometen nicht), faellt der Komet weg statt mit einer falschen Zweikoerperbahn zu erscheinen.
    Nur fuer Kometen, die ueberhaupt in die Naehe der Grenzhelligkeit kommen koennen (grober Vorfilter).
AUS_QUELLEN.csv: name,quelle,perihel   (quelle = mpc | horizons | verworfen)
Antworten von Horizons werden in --cache abgelegt (Standard: <Ordner von CometEls>/horizons/<JAHR>).
Netz nur mit --holen (Holen-Schritt: holen.sh bzw. run_year.sh --holen); der Rechenlauf liest nur den Cache
und bricht mit Hinweis ab, wenn dort ein benoetigter Komet fehlt (statt ihn still wegzulassen).
Nur Standardbibliothek.
"""
import argparse
import datetime as dt
import math
import pathlib
import re
import sys
import time
import urllib.parse
import urllib.request

API = "https://ssd.jpl.nasa.gov/api/horizons.api"


def feld(z, a, b):
    return z[a - 1:b].strip()


def dezimaljahr(j, m, t):
    d = dt.datetime(j, m, 1) + dt.timedelta(days=t - 1)
    a = dt.datetime(d.year, 1, 1)
    return d.year + (d - a).total_seconds() / ((dt.datetime(d.year + 1, 1, 1) - a).total_seconds())


def jd_kalender(jd):
    """JD (TDB) -> (jahr, monat, tag mit Bruchteil)"""
    d = dt.datetime(2000, 1, 1, 12) + dt.timedelta(days=jd - 2451545.0)
    tag = d.day + (d.hour * 3600 + d.minute * 60 + d.second + d.microsecond / 1e6) / 86400.0
    return d.year, d.month, tag


def erloschen(name):
    return bool(re.match(r"^(\d+D[-/]|D/)", name))


def hauptname(name):
    """Name ohne Bruchstueck-Kennung ('141P-A/Machholz' -> '141P/Machholz'), sonst None"""
    m = re.match(r"^(\d+P)-[A-Z]+\d*(/.*)$", name)
    if m:
        return m.group(1) + m.group(2)
    m = re.match(r"^([CPXI]/\d{4} [A-Z]+\d*)-[A-Z]+\d*(\s.*)?$", name)
    if m:
        return m.group(1) + (m.group(2) or "")
    return None


def bezeichnung(name):
    """Horizons-Bezeichnung: '21P/Giacobini-Zinner' -> '21P', 'P/2019 LD2 (ATLAS)' -> 'P/2019 LD2'"""
    m = re.match(r"^(\d+P(-[A-Z]+\d*)?)/", name)
    if m:
        return m.group(1)
    return name.split(" (")[0].strip()


class CacheFehlt(Exception):
    """Horizons-Antwort nicht im Cache und kein Netz erlaubt (Rechenlauf ohne --holen)"""


def horizons(des, jahr, cache, netz=False):
    """oskulierende heliozentrische Elemente (Ekliptik J2000, AE, Tage) zum 01.07. des Jahres.
    Cache: <des>.txt (Antwort mit Elementen) oder <des>.fehlt (Horizons antwortete ohne Elemente).
    Ohne netz wird nur der Cache gelesen; fehlt der Eintrag, CacheFehlt."""
    stamm = "".join(ch if ch.isalnum() else "_" for ch in des)
    datei = cache / (stamm + ".txt")
    fehlt = cache / (stamm + ".fehlt")
    if datei.exists():
        txt = datei.read_text(encoding="utf-8")
    elif fehlt.exists():
        txt = fehlt.read_text(encoding="utf-8")
    elif not netz:
        raise CacheFehlt(des)
    else:
        q = {"format": "text", "COMMAND": f"'DES={des};CAP;NOFRAG'", "EPHEM_TYPE": "ELEMENTS",
             "CENTER": "'500@10'", "START_TIME": f"'{jahr}-07-01'", "STOP_TIME": f"'{jahr}-07-02'",
             "STEP_SIZE": "'2d'", "REF_PLANE": "ECLIPTIC", "REF_SYSTEM": "J2000", "OUT_UNITS": "'AU-D'",
             "OBJ_DATA": "NO"}
        url = API + "?" + urllib.parse.urlencode(q)
        txt = None
        for versuch in range(3):
            try:
                with urllib.request.urlopen(url, timeout=120) as r:
                    txt = r.read().decode("utf-8", "replace")
                break
            except Exception as e:  # noqa: BLE001
                print(f"{des}: Horizons-Fehler {e}", file=sys.stderr)
                time.sleep(3)
        if txt is None:
            return None
        time.sleep(0.5)                                  # die API schonen
        if "$$SOE" in txt:
            datei.write_text(txt, encoding="utf-8", newline="\n")
        elif "API VERSION" in txt or "JPL/HORIZONS" in txt or "No matches found" in txt:
            fehlt.write_text(txt, encoding="utf-8", newline="\n")   # echte Antwort ohne Elemente merken
    if "$$SOE" not in txt:
        print(f"{des}: Horizons ohne Elemente: {txt[:200]!r}", file=sys.stderr)
        return None
    blk = txt.split("$$SOE", 1)[1].split("$$EOE", 1)[0]

    def w(k):
        m = re.search(rf"\b{k}\s*=\s*([-+0-9.Ee]+)", blk)
        return float(m.group(1)) if m else None
    el = dict(e=w("EC"), q=w("QR"), i=w("IN"), node=w("OM"), w=w("W"), tp=w("Tp"))
    return el if None not in el.values() else None


def setze(z, el):
    """Zeile im MPC-Format mit neuen Elementen (Spalten wie in comets.c gelesen)"""
    z = z.rstrip("\r\n").ljust(160)
    j, m, t = jd_kalender(el["tp"])
    neu = (z[:14] + f"{j:4d} {m:02d} {t:7.4f}" + z[29:30] + f"{el['q']:9.6f}" + z[39:41] + f"{el['e']:8.6f}"
           + z[49:51] + f"{el['w']:8.4f}" + z[59:61] + f"{el['node']:8.4f}" + z[69:71] + f"{el['i']:8.4f}" + z[79:])
    return neu.rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("els")
    ap.add_argument("jahr", type=int)
    ap.add_argument("aus", nargs="?")
    ap.add_argument("quellen", nargs="?")
    ap.add_argument("--cache", default=None)
    ap.add_argument("--grenze", type=float, default=12.0)
    ap.add_argument("--holen", action="store_true", help="fehlende Horizons-Antworten aus dem Netz holen")
    a = ap.parse_args()
    if not a.holen and not (a.aus and a.quellen):
        ap.error("AUS_ELS und AUS_QUELLEN.csv fehlen (ohne --holen noetig)")
    cache = pathlib.Path(a.cache) if a.cache else pathlib.Path(a.els).resolve().parent / "horizons" / str(a.jahr)
    cache.mkdir(parents=True, exist_ok=True)
    zeilen = open(a.els, encoding="utf-8", errors="replace").read().splitlines(keepends=True)
    namen = {feld(z, 103, 158) for z in zeilen if len(z) > 103}
    mitte = a.jahr + 0.5
    aus, quellen = [], []
    gesehen_bruch = set()
    n_d = n_f = n_h = n_v = 0
    fehlen = []
    for z in zeilen:
        if len(z) < 103:
            continue
        name = feld(z, 103, 158)
        try:
            T = dezimaljahr(int(feld(z, 15, 18)), int(feld(z, 20, 21)), float(feld(z, 23, 29)))
            q, e = float(feld(z, 31, 39)), float(feld(z, 42, 49))
            H = float(feld(z, 92, 95))
            n = float(feld(z, 97, 100) or 4.0)
        except ValueError:
            continue
        if erloschen(name):
            n_d += 1
            continue
        h = hauptname(name)
        if h:
            if h in namen or h in gesehen_bruch:
                n_f += 1
                continue
            gesehen_bruch.add(h)
        if e < 1.0:
            P = (q / (1 - e)) ** 1.5
            if P < 250 and abs(mitte - T) > 0.4 * P:
                # grober Vorfilter: kann er im Jahr ueberhaupt in die Naehe der Grenze kommen?
                # (Perihel der ungestoerten Bahn bis 1,5 Jahre neben dem Jahr, Erdabstand >= |q-1|, mind. 0,05 AE)
                k = round((mitte - T) / P)
                tk = T + k * P
                mpot = H + 5 * math.log10(max(abs(q - 1), 0.05)) + 2.5 * n * math.log10(q)
                if abs(tk - mitte) > 2.0 or mpot > a.grenze + 1.5:
                    continue                             # bleibt sicher zu schwach: weglassen
                try:
                    el = horizons(bezeichnung(name), a.jahr, cache, netz=a.holen)
                except CacheFehlt as e:
                    fehlen.append(str(e))
                    continue
                if el is None:
                    n_v += 1
                    quellen.append((name, "verworfen", ""))
                    continue
                z = setze(z, el)
                j, m, t = jd_kalender(el["tp"])
                quellen.append((name, "horizons", f"{j:04d}-{m:02d}-{int(t):02d}"))
                n_h += 1
        aus.append(z if z.endswith("\n") else z + "\n")
    if fehlen:
        print(f"Horizons-Cache {cache} unvollstaendig, es fehlen {len(fehlen)}: {' '.join(fehlen[:20])}"
              f"{' ...' if len(fehlen) > 20 else ''}\nErst mit Netz holen: holen.sh {a.jahr} "
              f"oder run_year.sh {a.jahr} --holen", file=sys.stderr)
        sys.exit(3)
    if not a.aus:
        print(f"Horizons-Cache {cache}: {n_h} Bahnen, {n_v} ohne Elemente", file=sys.stderr)
        return
    pathlib.Path(a.aus).write_text("".join(aus), encoding="utf-8", newline="\n")
    pathlib.Path(a.quellen).write_text("name,quelle,perihel\n" + "".join(f"{n.replace(',', ' ')},{q},{p}\n"
                                                                       for n, q, p in quellen),
                                       encoding="utf-8", newline="\n")
    print(f"{len(aus)} Kometen; weggelassen: {n_d} erloschen, {n_f} Bruchstuecke; "
          f"Horizons-Bahn fuer {n_h}, verworfen (keine Horizons-Bahn) {n_v}", file=sys.stderr)


if __name__ == "__main__":
    main()
