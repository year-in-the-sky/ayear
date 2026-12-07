"""Textbausteine DE/EN je Ereignistyp. Nominalstil, keine Beugung; jeder Typ muss in beiden Sprachen da sein,
sonst bricht titel_text mit KeyError ab (gewollt: der Bau soll fehlende Uebersetzungen nicht verschlucken)."""
import datetime as dt
import re

from zeit import ortszeit

PL = {"de": {"MOND": "Mond", "MERKUR": "Merkur", "VENUS": "Venus", "MARS": "Mars", "JUPITER": "Jupiter",
             "SATURN": "Saturn", "URANUS": "Uranus", "NEPTUN": "Neptun", "PLUTO": "Pluto", "MERCURY": "Merkur",
             "NEPTUNE": "Neptun"},
      "en": {"MOND": "Moon", "MERKUR": "Mercury", "VENUS": "Venus", "MARS": "Mars", "JUPITER": "Jupiter",
             "SATURN": "Saturn", "URANUS": "Uranus", "NEPTUN": "Neptune", "PLUTO": "Pluto", "MERCURY": "Mercury",
             "NEPTUNE": "Neptune"}}

RAND = {"hell": "hellen", "dunkel": "dunklen"}
ORT = {"de": "Kiel", "en": "Kiel"}          # Name des Orts aus orte.json; setzt ereignisse.py
RICHT = {"de": ["N", "NO", "O", "SO", "S", "SW", "W", "NW"], "en": ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]}
MON = {"de": ["Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.", "Sept.", "Okt.", "Nov.", "Dez."],
       "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]}
AUSR = {"de": {"auge": "mit bloßem Auge", "fernglas": "im Fernglas", "teleskop": "nur im Teleskop"},
        "en": {"auge": "with the naked eye", "fernglas": "in binoculars", "teleskop": "only in a telescope"}}


def richtung(az, lang):
    return RICHT[lang][int((az + 22.5) % 360 // 45)]


def zahl(x, nk=1, lang="de"):
    s = f"{x:.{nk}f}"
    return s.replace(".", ",").replace("-", "−") if lang == "de" else s.replace("-", "−")


def pl(n, lang):
    return PL[lang].get(n.upper(), n)


def hm(s):
    """UTC-Text -> Ortszeit HH:MM"""
    t = dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    return ortszeit(t).strftime("%H:%M")


def prozent(x, lang):
    return zahl(x * 100, 0, lang) + " %"


def dauer(minuten, lang):
    h, m = divmod(int(round(minuten)), 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"


def nacht_text(abend_iso, lang):
    """'12./13. Aug.' bzw. '12/13 Aug'; ueber das Monatsende '31. Juli/1. Aug.'"""
    a = dt.date.fromisoformat(abend_iso)
    b = a + dt.timedelta(days=1)
    if lang == "de":
        return (f"{a.day}./{b.day}. {MON['de'][a.month - 1]}" if a.month == b.month else
                f"{a.day}. {MON['de'][a.month - 1]}/{b.day}. {MON['de'][b.month - 1]}")
    return (f"{a.day}/{b.day} {MON['en'][a.month - 1]}" if a.month == b.month else
            f"{a.day} {MON['en'][a.month - 1]}/{b.day} {MON['en'][b.month - 1]}")


def uhr_etwa(s, lang):
    """Ortszeit auf volle Stunde: 'etwa 3 Uhr' / 'around 3:00', 0 Uhr = Mitternacht"""
    t = ortszeit(dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc))
    h = (t + dt.timedelta(minutes=30)).hour
    if h == 0:
        return "gegen Mitternacht" if lang == "de" else "around midnight"
    return f"etwa {h} Uhr" if lang == "de" else f"around {h}:00"


def katalogname(o):
    """Stern ohne Eigennamen (z. B. 'h02 Sgr', 'A Leo', '26 Tau', 'HIP 1199')?"""
    teile = o.split()
    if teile and teile[0][:1] in "αβγδεζηθικλμνξοπρστυφχψω":   # Bayer-Buchstabe: gelaeufig, keine Erklaerung
        return False
    vorn = teile[:-1] if len(teile) > 1 else teile          # letzter Teil: Sternbild-Kuerzel
    return not any(re.fullmatch(r"[A-Za-zÄÖÜäöüß'-]{3,}", w) and w not in ("HIP", "TYC", "SAO", "ZC")
                   for w in vorn)


# Sternbilder (IAU-Kuerzel) fuer Katalognamen: deutsch mit Praeposition, englisch
STERNBILD = {
    "Ari": ("im Widder", "Aries"), "Tau": ("im Stier", "Taurus"), "Gem": ("in den Zwillingen", "Gemini"),
    "Cnc": ("im Krebs", "Cancer"), "Leo": ("im Löwen", "Leo"), "Vir": ("in der Jungfrau", "Virgo"),
    "Lib": ("in der Waage", "Libra"), "Sco": ("im Skorpion", "Scorpius"), "Oph": ("im Schlangenträger", "Ophiuchus"),
    "Sgr": ("im Schützen", "Sagittarius"), "Cap": ("im Steinbock", "Capricornus"),
    "Aqr": ("im Wassermann", "Aquarius"), "Psc": ("in den Fischen", "Pisces"), "Cet": ("im Walfisch", "Cetus"),
    "Ori": ("im Orion", "Orion"), "Aur": ("im Fuhrmann", "Auriga"), "Sex": ("im Sextanten", "Sextans"),
    "Crv": ("im Raben", "Corvus"), "Crt": ("im Becher", "Crater"), "Hya": ("in der Wasserschlange", "Hydra"),
    "Ser": ("in der Schlange", "Serpens"), "Sct": ("im Schild", "Scutum"), "CMi": ("im Kleinen Hund", "Canis Minor"),
    "Mon": ("im Einhorn", "Monoceros"), "Aql": ("im Adler", "Aquila"), "Peg": ("im Pegasus", "Pegasus"),
    "Lyn": ("im Luchs", "Lynx"), "Eri": ("im Eridanus", "Eridanus"), "Per": ("im Perseus", "Perseus"),
    "Lup": ("im Wolf", "Lupus"), "Cen": ("im Zentaur", "Centaurus"), "PsA": ("im Südlichen Fisch", "Piscis Austrinus"),
    "Equ": ("im Füllen", "Equuleus"), "Del": ("im Delphin", "Delphinus"), "LMi": ("im Kleinen Löwen", "Leo Minor"),
}


def stern_de(o):
    """'Der Stern A im Löwen (Katalogname)' fuer Katalognamen, sonst 'Der Stern Regulus α Leo'"""
    if not katalogname(o):
        return f"Der Stern {o}"
    t = o.split()
    if len(t) == 2 and t[1] in STERNBILD:
        return f"Der Stern {t[0]} {STERNBILD[t[1]][0]} (Katalogname {o})"
    return f"Der Stern {o} (Katalognummer)" if o[:3] in ("HIP", "TYC", "SAO") else f"Der Stern {o} (Katalogname)"


def stern_en(o):
    if not katalogname(o):
        return f"The star {o}"
    t = o.split()
    if len(t) == 2 and t[1] in STERNBILD:
        return f"The star {t[0]} in {STERNBILD[t[1]][1]} (catalogue designation {o})"
    return f"The star {o} (catalogue number)" if o[:3] in ("HIP", "TYC", "SAO") else \
        f"The star {o} (catalogue designation)"


def titel_text(e, lang):
    de = lang == "de"
    o_ = ORT[lang]
    a, t = e["art"], e["typ"]
    g = e.get("groesse")
    if t == "fin":
        art = a.split("_", 1)[1]
        if a.startswith("sofi"):
            n = {"partiell": ("Partielle Sonnenfinsternis", "Partial solar eclipse"),
                 "ringfoermig": ("Ringförmige Sonnenfinsternis", "Annular solar eclipse"),
                 "hybrid": ("Hybride Sonnenfinsternis", "Hybrid solar eclipse"),
                 "total": ("Totale Sonnenfinsternis", "Total solar eclipse")}[art][0 if de else 1]
            hz = e.get("horizont")
            if e["sicht"] == "ja":
                tt = n + (f", in {o_} partiell" if de else f", partial from {o_}") if art != "partiell" else n
                bd = e.get("bedeckung")
                if de:
                    tx = (f"In {o_} bedeckt der Mond bis zu {prozent(g, lang)} des Sonnendurchmessers"
                          + (f" ({prozent(bd, lang)} der Sonnenfläche)" if bd is not None else "")
                          + f", am meisten um {hm(e['utc'])}.")
                    if hz == "untergang":
                        tx += (" Die Sonne geht während der Finsternis unter"
                               + ("; die größte sichtbare Phase ist bei Sonnenuntergang." if e["utc"] == e.get("ende")
                                  else "."))
                    elif hz == "aufgang":
                        tx += (" Die Sonne geht schon verfinstert auf"
                               + ("; die größte sichtbare Phase ist bei Sonnenaufgang." if e["utc"] == e.get("beginn")
                                  else "."))
                    tx += " Nur mit zertifiziertem Sonnenfilter beobachten."
                else:
                    tx = (f"From {o_} the Moon covers up to {prozent(g, lang)} of the Sun's diameter"
                          + (f" ({prozent(bd, lang)} of its area)" if bd is not None else "")
                          + f", most at {hm(e['utc'])}.")
                    if hz == "untergang":
                        tx += (" The Sun sets during the eclipse"
                               + ("; the greatest visible phase is at sunset." if e["utc"] == e.get("ende") else "."))
                    elif hz == "aufgang":
                        tx += (" The Sun rises already eclipsed"
                               + ("; the greatest visible phase is at sunrise." if e["utc"] == e.get("beginn")
                                  else "."))
                    tx += " Observe only with a certified solar filter."
            else:
                tt = n
                gw = e.get("groesse_welt")
                if de:
                    tx = f"Von {o_} aus nicht zu sehen."
                    if hz:
                        tx = (f"In {o_} nur unmittelbar am Horizont bei Sonnen{'untergang' if hz == 'untergang' else 'aufgang'}"
                              ", praktisch nicht zu sehen.")
                    if gw is not None:
                        tx += f" Größte Finsternis weltweit: Größe {zahl(gw, 2)}."
                    if e.get("karte"):
                        tx += " Verlauf und Sichtbarkeitszone auf der Karte."
                else:
                    tx = f"Not visible from {o_}."
                    if hz:
                        tx = (f"From {o_} only right at the horizon at sun{'set' if hz == 'untergang' else 'rise'}"
                              ", practically not visible.")
                    if gw is not None:
                        tx += f" Greatest eclipse worldwide: magnitude {zahl(gw, 2, 'en')}."
                    if e.get("karte"):
                        tx += " See the map for the path and visibility zone."
            return tt, tx
        n = {"total": ("Totale Mondfinsternis", "Total lunar eclipse"),
             "partiell": ("Partielle Mondfinsternis", "Partial lunar eclipse"),
             "penumbral": ("Halbschatten-Mondfinsternis", "Penumbral lunar eclipse")}[art][0 if de else 1]
        if e["sicht"] != "ja":
            gr = {"horizont": ("der Mond steht dabei unter dem Horizont", "the Moon is below the horizon"),
                  "hell": ("der Himmel ist dabei zu hell", "the sky is too bright at the time"),
                  "tief": ("der Mond steht dabei zu tief", "the Moon is too low at the time"),
                  "kurz": ("der Mond steht nur wenige Minuten hoch genug am dunklen Himmel",
                           "the Moon is high enough in a dark sky for only a few minutes")}.get(
                e.get("grund"), ("der Mond steht dabei unter dem Horizont oder am hellen Himmel",
                                 "the Moon is below the horizon or in a bright sky"))
            return n, (f"Von {o_} aus nicht zu sehen: {gr[0]}." if de else f"Not visible from {o_}: {gr[1]}.")
        if art == "penumbral":
            if g >= 0.9:
                tx = (f"Größe {zahl(g, 2)}: leichte Abdunklung am Mondrand, im Fernglas oder mit bloßem Auge zum "
                      "Maximum gerade zu bemerken." if de else
                      f"Magnitude {zahl(g, 2, 'en')}: slight dimming at the lunar limb, just noticeable around "
                      "maximum in binoculars or with the naked eye.")
            else:
                tx = (f"Größe {zahl(g, 2)}: die leichte Abdunklung ist kaum wahrnehmbar." if de else
                      f"Magnitude {zahl(g, 2, 'en')}: the slight dimming is hardly perceptible.")
        else:
            if g < 0.15:
                tx = (f"Größe {zahl(g, 2)}: nur ein schmaler Rand des Mondes tritt in den Kernschatten, mit bloßem "
                      "Auge als kleine dunkle Delle zu sehen." if de else
                      f"Magnitude {zahl(g, 2, 'en')}: only a thin edge of the Moon enters the umbra, visible to the "
                      "naked eye as a small dark notch.")
            else:
                tx = (f"Größe {zahl(g, 2)} (Anteil des Monddurchmessers im Kernschatten); mit bloßem Auge zu sehen."
                      if de else f"Magnitude {zahl(g, 2, 'en')} (fraction of the Moon's diameter in the umbra); "
                      "visible to the naked eye.")
            if e.get("total_beginn"):
                tx += (f" Totalität {hm(e['total_beginn'])}–{hm(e['total_ende'])}" if de else
                       f" Totality {hm(e['total_beginn'])}–{hm(e['total_ende'])}")
                if e.get("sicht_von") and (e["total_beginn"] > e["sicht_bis"] or e["total_ende"] < e["sicht_von"]):
                    tx += f" (in {o_} nicht zu sehen)." if de else f" (not visible from {o_})."
                else:
                    tx += "."
        if e.get("teilweise"):
            tx += (f" In {o_} zu sehen von {hm(e['sicht_von'])} bis {hm(e['sicht_bis'])}." if de else
                   f" Visible from {o_} from {hm(e['sicht_von'])} to {hm(e['sicht_bis'])}.")
        if e.get("hoehe_max") is not None and e["hoehe_max"] < 10:
            tx += (f" Der Mond steht dabei tief (höchstens {zahl(e['hoehe_max'], 0)}°), freie Sicht zum Horizont "
                   "nötig." if de else f" The Moon is low (at most {zahl(e['hoehe_max'], 0, 'en')}°); a clear "
                   "horizon is needed.")
        if e.get("daemmerung"):
            tx += " Nur in der Dämmerung." if de else " In twilight only."
        return n, tx
    if t == "bed":
        k, o = pl(e["koerper"], lang), pl(e["objekt"], lang)
        if a == "planet_welt":
            return ((f"{k} bedeckt {o} (nicht in {o_})", f"Irgendwo auf der Erde sichtbar, in {o_} nicht; Zone auf "
                     "der Karte.") if de else (f"{k} occults {o} (not from {o_})",
                                                f"Visible somewhere on Earth, not from {o_}; zone on the map."))
        m = e.get("mag")
        mt = f" ({zahl(m, 1, lang)} mag)" if m is not None else ""
        nur = e.get("nur")
        kd, ke = ("dem Mond", "the Moon") if e["koerper"] == "MOND" else (k, k)
        r_ein, r_aus = e.get("rand_ein"), e.get("rand_aus")
        ze, za = e.get("beginn"), e.get("ende")
        if de:
            sub = stern_de(o) if m is not None else f"Der Planet {o}"
            r1 = f" am {RAND[r_ein]} Rand" if r_ein else ""
            r2 = f" am {RAND[r_aus]} Rand" if r_aus else ""
            if nur == "aus":
                tx = f"{sub} taucht um {hm(za)}{r2} hinter {kd} wieder auf; der Eintritt ist nicht zu sehen."
            elif nur == "ein":
                tx = f"{sub} verschwindet um {hm(ze)}{r1} hinter {kd}; der Austritt ist nicht zu sehen."
            else:
                tx = f"{sub} verschwindet um {hm(ze)}{r1} hinter {kd} und taucht um {hm(za)}{r2} wieder auf."
            return f"{k} bedeckt {o}{mt}", tx
        lim = {"hell": "bright", "dunkel": "dark"}
        sub = stern_en(o) if m is not None else f"The planet {o}"
        r1 = f" at the {lim[r_ein]} limb" if r_ein else ""
        r2 = f" at the {lim[r_aus]} limb" if r_aus else ""
        if nur == "aus":
            tx = f"{sub} reappears{r2} from behind {ke} at {hm(za)}; the disappearance is not visible."
        elif nur == "ein":
            tx = f"{sub} disappears{r1} behind {ke} at {hm(ze)}; the reappearance is not visible."
        else:
            tx = f"{sub} disappears{r1} behind {ke} at {hm(ze)} and reappears{r2} at {hm(za)}."
        return f"{k} occults {o}{mt}", tx
    if t == "beg":
        k, o = pl(e["koerper"], lang), pl(e["objekt"], lang)
        ab = e["abstand"]
        w = f"{zahl(ab, 1, lang)}°"
        return ((f"{k} nahe {o}", f"Kleinster sichtbarer Abstand {w}.") if de else
                (f"{k} near {o}", f"Closest visible separation {w}."))
    if t == "pla":
        o = pl(e["objekt"], lang)
        if a == "opposition":
            au = e.get("ausr")
            wie = (" " + AUSR[lang][au]) if au and au != "auge" else ""
            return ((f"{o} in Opposition ({zahl(e['mag'], 1)} mag)",
                     f"{o} steht der Sonne gegenüber, ist die ganze Nacht{wie} zu sehen und am hellsten.") if de else
                    (f"{o} at opposition ({zahl(e['mag'], 1, 'en')} mag)",
                     f"{o} is opposite the Sun, visible all night{wie} and at its brightest."))
        abends = e.get("tageszeit") == "abend"
        zeit = (" (abends)", " (evening)") if abends else (" (morgens)", " (morning)")
        ab = e.get("abstand_sonne_min")
        h = e.get("hoehe") or 0
        s = -e.get("sonne", -7)
        if de:
            tx = (f"{o} steht abends nach Sonnenuntergang noch {dauer(ab, lang)} am Himmel. " if abends else
                  f"{o} geht morgens {dauer(ab, lang)} vor der Sonne auf. ") if ab else ""
            if e["sicht"] == "ja":
                tx += (f"Gute Zeit: gegen {hm(e['beste_zeit'])}, wenn die Sonne {zahl(s, 0)}° unter dem Horizont "
                       f"steht; {o} dann {zahl(h, 0)}° hoch.")
            else:
                tx += f"In {o_} bleibt {o} aber in der hellen Dämmerung zu tief ({zahl(max(h, 0), 0)}°)."
            return f"{o} am besten zu sehen{zeit[0]}", tx
        tx = (f"In the evening {o} stays in the sky for {dauer(ab, lang)} after sunset. " if abends else
              f"In the morning {o} rises {dauer(ab, lang)} before the Sun. ") if ab else ""
        if e["sicht"] == "ja":
            tx += (f"Good time: around {hm(e['beste_zeit'])}, with the Sun {zahl(s, 0, 'en')}° below the horizon; "
                   f"{o} is then {zahl(h, 0, 'en')}° high.")
        else:
            tx += f"From {o_}, however, {o} stays too low in the bright twilight ({zahl(max(h, 0), 0, 'en')}°)."
        return f"{o} best seen{zeit[1]}", tx
    if t == "mond":
        n = {"neumond": ("Neumond", "New Moon"), "erstes_viertel": ("Erstes Viertel", "First quarter"),
             "vollmond": ("Vollmond", "Full Moon"), "letztes_viertel": ("Letztes Viertel", "Last quarter")}
        b = a.replace("_super", "").replace("_mini", "")
        tt = n[b][0 if de else 1]
        if a.endswith("_super"):
            tt += " (größter des Jahres)" if de else " (largest of the year)"
        if a.endswith("_mini"):
            tt += " (kleinster des Jahres)" if de else " (smallest of the year)"
        tx = ("Um Neumond sind die Nächte mondlos, gut für Astrofotografie." if de else
              "Around New Moon the nights are moonless, good for astrophotography.") if b == "neumond" else ""
        return tt, tx
    if t == "trab":
        return trabant_text(e, lang)
    if t == "kom":
        o, m = e["objekt"], e["mag"]
        if e.get("von"):
            v, b = e["von"], e["bis"]
            vd, bd = f"{int(v[8:])}.{int(v[5:7])}.", f"{int(b[8:])}.{int(b[5:7])}."
            ve, be = f"{int(v[5:7])}/{int(v[8:])}", f"{int(b[5:7])}/{int(b[8:])}"
            titel = ((f"Komet {o} sichtbar {vd}–{bd}, bis {zahl(m, 1)} mag") if de else
                     (f"Comet {o} visible {ve}–{be}, up to {zahl(m, 1, 'en')} mag"))
        else:
            titel = (f"Komet {o} am hellsten ({zahl(m, 1)} mag)" if de else
                     f"Comet {o} at its brightest ({zahl(m, 1, 'en')} mag)")
        return ((titel,
                 "Vorausrechnung mit heutigen Bahnelementen. Helligkeit unsicher (± 2 mag); ein Komet wirkt flächig "
                 "und daher schwächer, als die Zahl sagt.") if de else
                (titel,
                 "Predicted with current orbital elements. Brightness uncertain (± 2 mag); a comet is spread out "
                 "and therefore looks fainter than the number suggests."))
    if t == "klp":
        o = e["objekt"]
        if a == "hell":
            return ((f"Kleinplanet {o} am hellsten ({zahl(e['mag'], 1)} mag)", "Hellste Nacht des Jahres.")
                    if de else (f"Asteroid {o} at its brightest ({zahl(e['mag'], 1, 'en')} mag)",
                                "Brightest night of the year."))
        ab, ra = e.get("abstand"), e.get("radius")
        lage_de = (f"{o_} liegt im vorhergesagten Schattenpfad" if e["sicht"] == "ja"
                   else f"Schattenpfad {zahl(ab, 0)} km von {o_}")
        lage_en = (f"{o_} lies in the predicted shadow path" if e["sicht"] == "ja"
                   else f"shadow path {zahl(ab, 0, 'en')} km from {o_}")
        d = e.get("dauer") or 0
        return ((f"{o} bedeckt {e['stern']} ({zahl(e['mag'], 1)} mag)",
                 f"{lage_de}" + (f", bis {zahl(d, 1)} s" if d else "") + ". Kandidat: der Pfad ist auf ±100 km unsicher.")
                if de else (f"{o} occults {e['stern']} ({zahl(e['mag'], 1, 'en')} mag)",
                            lage_en[0].upper() + lage_en[1:] + (f", up to {zahl(d, 1, 'en')} s" if d else "")
                            + ". Candidate: the path is uncertain by ±100 km."))
    if t == "met":
        n = e["name_de"] if de else e["name_en"]
        mo = round(e["mond"] * 100)
        if a.startswith("ausbruch"):
            z = e.get("zhr")
            h = e["hoehe"]
            st_de = f"Zenitstundenrate bis etwa {z:.0f}" if z else "Stärke nicht vorhergesagt"
            st_en = f"zenithal hourly rate up to about {z:.0f}" if z else "strength not predicted"
            if e.get("zeiten"):                   # mehrere vorhergesagte Zeitpunkte, zu einem Eintrag zusammengefasst
                st_de += "; Zeitpunkte " + ", ".join(f"{u} Uhr (bis {q:.0f})" for u, q in e["zeiten"])
                st_en += "; times " + ", ".join(f"{u} (up to {q:.0f})" for u, q in e["zeiten"])
            if a == "ausbruch":
                if not e["dunkel"]:
                    lage_de, lage_en = f"In {o_} ist es dann nicht dunkel.", f"It is not dark in {o_} at that time."
                elif h < 10:
                    lage_de, lage_en = (f"Der Radiant steht in {o_} zu tief ({zahl(h, 0)}°).",
                                        f"The radiant is too low in {o_} ({zahl(h, 0, 'en')}°).")
                else:
                    lage_de, lage_en = (f"Radiant in {o_} {zahl(h, 0)}° hoch.", f"Radiant {zahl(h, 0, 'en')}° high in {o_}.")
            else:
                zeit_de, zeit_en = "Zeitpunkt nur ungefähr bekannt; ", "time known only roughly; "
                lage_de = zeit_de + (f"Radiant in {o_} in der Nacht bis {zahl(h, 0)}° hoch." if e["dunkel"] else
                                     f"in {o_} keine Dunkelheit.")
                lage_en = zeit_en + (f"radiant up to {zahl(h, 0, 'en')}° high in {o_} that night." if e["dunkel"] else
                                     f"no darkness in {o_}.")
            return ((f"{n}: möglicher Ausbruch", f"Möglich, Vorhersage der IMO: {e['hinweis_de']}, {st_de}. "
                     f"{lage_de} Mond {mo} % beleuchtet.") if de else
                    (f"{n}: possible outburst", f"Possible, predicted by the IMO: {e['hinweis_en']}, {st_en}. "
                     f"{lage_en} Moon {mo} % illuminated."))
        h = e.get("hoehe")
        if h is None or h < 10:
            return ((f"{n}: Maximum", f"Radiant in {o_} bei Dunkelheit zu tief. Mond {mo} % beleuchtet.") if de else
                    (f"{n}: maximum", f"Radiant too low in darkness from {o_}. Moon {mo} % illuminated."))
        bz = (f"Beste Zeit: Nacht {nacht_text(e['nacht'], 'de')}, {uhr_etwa(e['beste_zeit'], 'de')}, Radiant "
              f"{zahl(h, 0)}° hoch. " if de else
              f"Best time: night of {nacht_text(e['nacht'], 'en')}, {uhr_etwa(e['beste_zeit'], 'en')}, radiant "
              f"{zahl(h, 0, 'en')}° high. ") if e.get("nacht") and e.get("beste_zeit") else ""
        return ((f"{n}: Maximum", bz + f"Zenitstundenrate {e['zhr']:.0f}; unter dunklem Himmel dann höchstens etwa "
                 f"{e['rate_ort']} je Stunde. Mond {mo} % beleuchtet.") if de else
                (f"{n}: maximum", bz + f"Zenithal hourly rate {e['zhr']:.0f}; under a dark sky then at most about "
                 f"{e['rate_ort']} per hour. Moon {mo} % illuminated."))
    raise KeyError(f"kein Textbaustein fuer {t}/{a}")


# ---------------------------------------------------------------- Planetenmonde (typ trab)
MONDNAME = {"de": {"IO": "Io", "EUROPA": "Europa", "GANYMEDE": "Ganymed", "CALLISTO": "Kallisto", "TITAN": "Titan",
                   "IAPETUS": "Iapetus", "PHOBOS": "Phobos", "DEIMOS": "Deimos", "RHEA": "Rhea", "TETHYS": "Tethys",
                   "DIONE": "Dione"},
            "en": {"IO": "Io", "EUROPA": "Europa", "GANYMEDE": "Ganymede", "CALLISTO": "Callisto", "TITAN": "Titan",
                   "IAPETUS": "Iapetus", "PHOBOS": "Phobos", "DEIMOS": "Deimos", "RHEA": "Rhea", "TETHYS": "Tethys",
                   "DIONE": "Dione"}}
# Erklaerung der Helligkeitsangabe am Ende der Mondtexte
MAG_DE = ("Die Angabe mag ist die Helligkeit in Größenklassen: je kleiner die Zahl, desto heller; das bloße Auge reicht unter "
          "dunklem Himmel bis etwa 6 mag, ein kleines Teleskop bis 11 bis 12 mag.")
MAG_EN = ("The unit mag is brightness in magnitudes: the smaller the number, the brighter; the naked eye reaches about 6 mag "
          "under a dark sky, a small telescope 11 to 12 mag.")
# Rangfolge fuer den Titel: das Auffaelligste zuerst
TRAB_VORRANG = ["dsh_i", "mut_ecl", "mut_occ", "sha_i", "sha_e", "tra_i", "tra_e", "ecl_d", "ecl_r", "occ_d", "occ_r"]


def _lokal(u):
    """UTC-Text -> Ortszeit (datetime)"""
    return ortszeit(dt.datetime.strptime(u, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc))


def _mn(m, lang):
    return MONDNAME[lang].get(m, m.title())


def _gross(x, lang):
    """grosse Zahl auf zwei Stellen gerundet, mit Tausenderpunkt (de) bzw. -komma (en)"""
    n = int(float(f"{x:.2g}"))
    s = f"{n:,}"
    return s.replace(",", ".") if lang == "de" else s


def trab_kurz(x, P, lang):
    c, m = x[1], _mn(x[2], lang)
    de = lang == "de"
    if c == "dsh_i":
        return f"zwei Schatten auf {P}" if de else f"two shadows on {P}"
    if c.startswith("mut"):
        a = _mn(x[3], lang)
        return ((f"{a} bedeckt {m}" if c == "mut_occ" else f"{a} verfinstert {m}") if de else
                (f"{a} occults {m}" if c == "mut_occ" else f"{a} eclipses {m}"))
    return {"sha": (f"Schatten von {m} auf {P}", f"{m}'s shadow on {P}"),
            "tra": (f"{m} vor {P}", f"{m} in front of {P}"),
            "ecl": (f"{m} im {P}schatten", f"{m} in {P}'s shadow"),
            "occ": (f"{m} hinter {P}", f"{m} behind {P}")}[c[:3]][0 if de else 1]


def trab_lang(x, P, lang):
    c, m = x[1], _mn(x[2], lang)
    de = lang == "de"
    if c == "dsh_i":
        m2 = _mn(x[3], lang)
        return (f"Schatten von {m} und {m2} gleichzeitig auf der Scheibe, bis {hm(x[4])}" if de else
                f"shadows of {m} and {m2} on the disk together until {hm(x[4])}")
    if c.startswith("mut"):
        a, v, d = _mn(x[3], lang), prozent(x[4], lang), x[5]
        if de:
            return (f"Mitte: {a} {'bedeckt' if c == 'mut_occ' else 'verfinstert mit seinem Schatten'} {m}, "
                    f"{m} wird um {v} dunkler, Dauer {d} min")
        return (f"mid-event: {a} {'occults' if c == 'mut_occ' else 'eclipses'} {m}, {m} dims by {v}, "
                f"lasting {d} min")
    return {"tra_i": (f"{m} tritt vor die Scheibe", f"{m} begins its transit across the disk"),
            "tra_e": (f"{m} verlässt die Scheibe", f"{m} leaves the disk"),
            "sha_i": (f"Schatten von {m} erscheint auf der Scheibe", f"{m}'s shadow appears on the disk"),
            "sha_e": (f"Schatten von {m} verlässt die Scheibe", f"{m}'s shadow leaves the disk"),
            "occ_d": (f"{m} verschwindet hinter {P}", f"{m} disappears behind {P}"),
            "occ_r": (f"{m} taucht hinter {P} wieder auf", f"{m} reappears from behind {P}"),
            "ecl_d": (f"{m} verschwindet im {P}schatten", f"{m} vanishes into {P}'s shadow"),
            "ecl_r": (f"{m} leuchtet aus dem {P}schatten wieder auf", f"{m} reappears out of {P}'s shadow")
            }[c][0 if de else 1]


def trabant_text(e, lang):
    de = lang == "de"
    a, o_ = e["art"], ORT[lang]
    if a in ("jupiter", "titan"):
        P = pl(e["objekt"], lang)
        xs = e["liste"]
        top = min(xs, key=lambda x: TRAB_VORRANG.index(x[1]))
        n = len(xs) - 1
        mehr = ((f" und 1 weiteres Ereignis" if n == 1 else f" und {n} weitere Ereignisse") if de else
                (" + 1 more event" if n == 1 else f" + {n} more events"))
        kurz = trab_kurz(top, P, lang)
        if a == "jupiter":
            titel = ("Jupitermonde: " if de else "Jupiter's moons: ") + kurz
        else:                                    # Titan steht schon im Kurztext ("Titan vor Saturn")
            titel = kurz[0].upper() + kurz[1:]
        titel += mehr if n else ""
        # Zeiten nach Mitternacht mit Datum, damit klar ist, dass sie schon zum naechsten Tag gehoeren
        tag0 = _lokal(xs[0][0]).date()

        def zeit(u):
            t = _lokal(u)
            if t.date() == tag0:
                return hm(u)
            return (f"{t.day}.{t.month}. {hm(u)}" if de else f"{t:%b} {t.day}, {hm(u)}")
        tx = "; ".join(f"{zeit(x[0])} {trab_lang(x, P, lang)}" for x in xs) + ". "
        if de:
            tx += ("Zeiten für die Mitte des Mondes am Rand der Scheibe bzw. des Schattens. Schatten auf der Scheibe "
                   "sieht man schon im kleinen Teleskop (ab etwa 80 mm) als schwarzen Punkt; einen Mond vor der "
                   "Scheibe zu erkennen ist schwerer.")
            if any(x[1].startswith("mut") for x in xs):
                tx += (" Gegenseitige Bedeckungen und Verfinsterungen der Monde gibt es nur alle sechs Jahre, wenn "
                       "Erde und Sonne in der Bahnebene der Monde stehen; den Helligkeitsabfall erkennt man am "
                       "besten im Vergleich mit den anderen Monden.")
            if a == "titan":
                tx = tx.replace("ab etwa 80 mm", "ab etwa 100 mm") + (
                    " Titan zieht nur um die Zeit der Kantenstellung der Saturnringe vor der Scheibe vorbei.")
        else:
            tx += ("Times refer to the centre of the moon at the edge of the disk or of the shadow. A shadow on the "
                   "disk shows as a black dot even in a small telescope (from about 80 mm); a moon in front of the "
                   "disk is harder to make out.")
            if any(x[1].startswith("mut") for x in xs):
                tx += (" Mutual occultations and eclipses of the moons only happen every six years, when Earth and "
                       "Sun lie in the moons' orbital plane; the dimming is best judged against the other moons.")
            if a == "titan":
                tx = tx.replace("from about 80 mm", "from about 100 mm") + (
                    " Titan only crosses the disk around the time Saturn's rings are seen edge-on.")
        return titel, tx
    if a.startswith("iapetus"):
        west = a == "iapetus_w"
        w = zahl(e["abstand_bogensek"] / 60, 1, lang)
        mg = zahl(e["mag"], 1, lang)
        if de:
            titel = f"Iapetus in größter {'westlicher' if west else 'östlicher'} Elongation ({mg} mag)"
            tx = (f"Saturns Mond Iapetus steht {w}′ {'westlich' if west else 'östlich'} von Saturn, so weit wie auf "
                  "seiner ganzen Bahn (größte Elongation); dann ist er am leichtesten zu finden. " +
                  ("Jetzt zeigt er der Erde seine helle Seite und ist mit etwa 10 mag am hellsten; an der östlichen "
                   "Elongation ist er fünfmal schwächer. Teleskop ab etwa 80 mm." if west else
                   "Jetzt zeigt er der Erde seine dunkle Seite und ist mit knapp 12 mag am schwächsten, fünfmal "
                   "schwächer als an der westlichen Elongation. Teleskop ab etwa 150 mm.") +
                  " Iapetus ist auf einer Hälfte hell wie Schnee und auf der anderen dunkel wie Kohle. " + MAG_DE)
            if e["sicht"] == "nein":
                tx += f" In {o_} steht Saturn in diesen Nächten nicht hoch genug am dunklen Himmel."
        else:
            titel = f"Iapetus at greatest {'western' if west else 'eastern'} elongation ({mg} mag)"
            tx = (f"Saturn's moon Iapetus is {w}′ {'west' if west else 'east'} of Saturn, as far as anywhere in its "
                  "orbit (greatest elongation), which makes it easiest to find. " +
                  ("It now turns its bright side to Earth and is at its brightest, about 10 mag; at eastern "
                   "elongation it is five times fainter. Telescope from about 80 mm." if west else
                   "It now turns its dark side to Earth and is at its faintest, almost 12 mag, five times fainter "
                   "than at western elongation. Telescope from about 150 mm.") +
                  " One half of Iapetus is bright as snow, the other dark as coal. " + MAG_EN)
            if e["sicht"] == "nein":
                tx += f" From {o_}, Saturn is not high enough in a dark sky on these nights."
        return titel, tx
    if a == "mars":
        (pw, pm), (dw, dm), r, mm = e["phobos"], e["deimos"], e["mars_radius"], e["mag_mars"]
        f = 10 ** (0.4 * (pm - mm))
        if de:
            titel = "Marsmonde Phobos und Deimos zur Opposition"
            tx = (f"Phobos ({zahl(pm, 1)} mag) entfernt sich höchstens {zahl(pw, 0)}″ vom Marsmittelpunkt, also nur "
                  f"{zahl(pw - r, 0)}″ vom Rand der Marsscheibe; Deimos ({zahl(dm, 1)} mag) bis {zahl(dw, 0)}″. "
                  f"Mars ist rund {_gross(f, lang)}-mal heller als Phobos und überstrahlt beide. Ehrlich gesagt: "
                  "sehr schwierig. Nötig sind ein Teleskop ab etwa 20 cm Öffnung, ruhige Luft und am besten eine "
                  "Blende im Okular, die Mars abdeckt; am ehesten gelingt Deimos zur Zeit seines größten Abstands. "
                  + MAG_DE)
        else:
            titel = "Martian moons Phobos and Deimos at opposition"
            tx = (f"Phobos ({zahl(pm, 1, lang)} mag) gets at most {zahl(pw, 0, lang)}″ from the centre of Mars, "
                  f"only {zahl(pw - r, 0, lang)}″ from the edge of its disk; Deimos ({zahl(dm, 1, lang)} mag) up to "
                  f"{zahl(dw, 0, lang)}″. Mars is about {_gross(f, lang)} times brighter than Phobos and drowns both "
                  "in its glare. To be honest: very difficult. You need a telescope of about 20 cm aperture or more, "
                  "steady air and ideally an occulting bar in the eyepiece that hides Mars; Deimos is the better "
                  "target, at its greatest distance from Mars. " + MAG_EN)
        return titel, tx
    raise KeyError(a)
