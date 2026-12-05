"""
sprache.py - gemeinsame Sprachschicht fuer alle Plot- und KML-Skripte von ayear (Deutsch/Englisch)

Sprache: Umgebungsvariable AYEAR_LANG (de|en, Standard de) oder setze(sprache) aus --lang.
Verwendung:
    import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
    import sprache as S
    S.T("Sonne", "Sun")            -> Text in der aktiven Sprache
    S.zahl(3.14, 1)                -> "3,1" (de) bzw. "3.1" (en)
    S.zone_name("MESZ")            -> "MESZ" bzw. "CEST"
    S.monat(8), S.monat_kurz(8), S.wochentag(dt)  -> Namen in der aktiven Sprache
    S.endung(pfad)                 -> "X.pdf" bzw. "X_EN.pdf" (Dateiname der englischen Fassung)
Die deutsche Ausgabe bleibt unveraendert, wenn nichts gesetzt ist.
"""
import os
import pathlib

SPRACHE = os.environ.get("AYEAR_LANG", "de").lower()

_MONATE = {"de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
                  "November", "Dezember"],
           "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                  "November", "December"]}
_MONATE_KURZ = {"de": ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"],
                "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]}
_TAGE = {"de": ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]}
_ZONEN = {"MEZ": "CET", "MESZ": "CEST"}
_HIMMEL = {"N": "N", "NO": "NE", "O": "E", "SO": "SE", "S": "S", "SW": "SW", "W": "W", "NW": "NW",
           "NNO": "NNE", "ONO": "ENE", "OSO": "ESE", "SSO": "SSE", "SSW": "SSW", "WSW": "WSW", "WNW": "WNW",
           "NNW": "NNW"}
_PLANETEN = {"MOND": ("Mond", "Moon"), "MERKUR": ("Merkur", "Mercury"), "VENUS": ("Venus", "Venus"),
             "MARS": ("Mars", "Mars"), "JUPITER": ("Jupiter", "Jupiter"), "SATURN": ("Saturn", "Saturn"),
             "URANUS": ("Uranus", "Uranus"), "NEPTUN": ("Neptun", "Neptune"), "PLUTO": ("Pluto", "Pluto"),
             "SONNE": ("Sonne", "Sun"), "ERDE": ("Erde", "Earth")}


def setze(sprache):
    """Sprache setzen (z. B. aus --lang); None laesst die Umgebung gelten"""
    global SPRACHE
    if sprache:
        SPRACHE = sprache.lower()


def en():
    return SPRACHE == "en"


def T(de, en_text):
    return en_text if SPRACHE == "en" else de


def zahl(v, n=1):
    s = f"{v:.{n}f}"
    return s if SPRACHE == "en" else s.replace(".", ",")


def zone_name(z):
    return _ZONEN.get(z, z) if SPRACHE == "en" else z


def ortszeit(t):
    """UTC-Zeitpunkt (aware oder naiv als UTC) -> (gesetzliche Zeit naiv, Zonenkuerzel MEZ/MESZ bzw. CET/CEST).
    EU-Regel: Sommerzeit vom letzten Sonntag im Maerz bis zum letzten Sonntag im Oktober, jeweils 01:00 UTC."""
    import datetime as dt
    if t.tzinfo is not None:
        t = t.astimezone(dt.timezone.utc).replace(tzinfo=None)

    def letzter_sonntag(m):
        d = dt.date(t.year, m, 31)
        return dt.datetime.combine(d - dt.timedelta(days=(d.weekday() + 1) % 7), dt.time(1))
    if letzter_sonntag(3) <= t < letzter_sonntag(10):
        return t + dt.timedelta(hours=2), zone_name("MESZ")
    return t + dt.timedelta(hours=1), zone_name("MEZ")


def monat(m):
    return _MONATE[SPRACHE if SPRACHE in _MONATE else "de"][m - 1]


def monat_kurz(m):
    return _MONATE_KURZ[SPRACHE if SPRACHE in _MONATE_KURZ else "de"][m - 1]


def wochentag(d):
    return _TAGE[SPRACHE if SPRACHE in _TAGE else "de"][d.weekday()]


def richtung(r):
    """Himmelsrichtung aus deutscher Abkuerzung (NO, OSO ...)"""
    return _HIMMEL.get(r, r) if SPRACHE == "en" else r


def koerper(name):
    """Koerpername aus der CSV (MOND, MERKUR ...) in der aktiven Sprache"""
    p = _PLANETEN.get(name.upper())
    return (p[1] if SPRACHE == "en" else p[0]) if p else name


def datum(d, jahr=True):
    """Datum: 02.08.2027 (de) bzw. 2 Aug 2027 (en)"""
    if SPRACHE == "en":
        return f"{d.day} {monat_kurz(d.month)}" + (f" {d.year}" if jahr else "")
    return f"{d:%d.%m.}" + (f"{d.year}" if jahr else "")


def datum_lang(d):
    """2. August 2027 bzw. 2 August 2027"""
    return f"{d.day} {monat(d.month)} {d.year}" if SPRACHE == "en" else f"{d.day}. {monat(d.month)} {d.year}"


def endung(pfad):
    """Dateiname der Ausgabe: unveraendert (de) bzw. mit _EN vor der Endung (en)"""
    if SPRACHE != "en":
        return str(pfad)
    p = pathlib.Path(pfad)
    return str(p.with_name(p.stem + "_EN" + p.suffix))


def vorbehalt(jahr, art):
    """Hinweis fuer Vorausrechnungen: Jahre nach dem naechsten (Stand heute) bekommen bei Kometen und
    Kleinplaneten einen deutlichen Vorbehalt; sonst ""."""
    import datetime as dt
    heute = dt.date.today()
    try:
        jahr = int(jahr)
    except (TypeError, ValueError):
        return ""
    if jahr <= heute.year + 1:
        return ""
    stand = heute.isoformat()
    if art == "kometen":
        return T(f"Vorausrechnung für {jahr} (Bahnelemente Stand {stand}): enthält nur heute bekannte Kometen; "
                 "später entdeckte fehlen, Helligkeiten sind sehr unsicher. Im Vorjahr neu rechnen.",
                 f"Advance calculation for {jahr} (orbital elements as of {stand}): only comets known today are "
                 "included; later discoveries are missing and brightness is very uncertain. Recompute the year before.")
    return T(f"Vorausrechnung für {jahr} (Bahnen Stand {stand}): Bahnen von Kleinplaneten werden über Jahre "
             "ungenauer; Schattenpfade sind nur Kandidaten und können um viele Kilometer danebenliegen. "
             "Kurz vor dem Ereignis aktuelle Vorhersagen prüfen.",
             f"Advance calculation for {jahr} (orbits as of {stand}): asteroid orbits become less accurate over "
             "the years; shadow paths are only candidates and may be off by many kilometres. "
             "Check current predictions shortly before the event.")


class MitVorbehalt:
    """Huelle um PdfPages: schreibt den Vorbehalt rot an den oberen Rand jeder Seite"""
    def __init__(self, pdf, text):
        self.pdf, self.text = pdf, text

    def savefig(self, fig, *a, **k):
        if self.text:
            import textwrap
            zeilen = textwrap.wrap(self.text, int(fig.get_figwidth() * 15))
            # oben einen Streifen freimachen: alle Achsen und Figurentexte nach unten zusammenschieben
            h = (len(zeilen) * 7.5 * 1.35 + 8) / 72 / fig.get_figheight()
            f = 1 - h
            for ax in fig.axes:
                p = ax.get_position()
                ax.set_position([p.x0, p.y0 * f, p.width, p.height * f])
            for t in fig.texts + ([fig._suptitle] if getattr(fig, "_suptitle", None) else []):
                x, y = t.get_position()
                t.set_position((x, y * f))
            fig.text(0.5, 0.995, "\n".join(zeilen), ha="center", va="top", fontsize=7.5, color="#b00000")
        return self.pdf.savefig(fig, *a, **k)
