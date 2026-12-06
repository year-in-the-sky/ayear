"""Ortszeit je Ort (orte.json: tz). Mit zoneinfo, wenn die Zonendaten da sind (Linux, galvatron mit tzdata);
sonst fuer europaeische Zonen die EU-Regel (Sommerzeit vom letzten Sonntag im Maerz 01:00 UTC bis zum letzten
Sonntag im Oktober 01:00 UTC), weil zoneinfo unter Windows ohne das Paket tzdata nicht geht.
Annahme fuer den Rueckfall: die EU-Regel gilt bis 2040 unveraendert."""
import datetime as dt

# Normalzeit (Stunden) und Kurznamen (Normal-, Sommerzeit) fuer den Rueckfall ohne zoneinfo
EU = {"Europe/Berlin": 1, "Europe/Copenhagen": 1, "Europe/Amsterdam": 1, "Europe/Brussels": 1, "Europe/Paris": 1,
      "Europe/Vienna": 1, "Europe/Zurich": 1, "Europe/Stockholm": 1, "Europe/Oslo": 1, "Europe/Warsaw": 1,
      "Europe/Prague": 1, "Europe/Rome": 1, "Europe/Madrid": 1, "Europe/London": 0, "Europe/Dublin": 0,
      "Europe/Lisbon": 0, "Europe/Helsinki": 2, "Europe/Athens": 2, "Europe/Riga": 2, "Europe/Tallinn": 2,
      "Europe/Vilnius": 2}
KURZ = {1: (("MEZ", "MESZ"), ("CET", "CEST")), 0: (("WEZ", "WESZ"), ("GMT", "BST")),
        2: (("OEZ", "OESZ"), ("EET", "EEST"))}

_zone = {"tz": "Europe/Berlin", "zi": None}


def setze_zone(tz):
    """Zone fuer ortszeit() festlegen; bricht ab, wenn weder zoneinfo noch der EU-Rueckfall sie kennt."""
    _zone["tz"], _zone["zi"] = tz, None
    try:
        import zoneinfo
        _zone["zi"] = zoneinfo.ZoneInfo(tz)
    except Exception:
        if tz not in EU:
            raise SystemExit(f"Zeitzone {tz}: zoneinfo-Daten fehlen (pip install tzdata) und kein EU-Rueckfall")


def _letzter_sonntag(j, m):
    x = dt.datetime(j, m, 31 if m in (3, 10) else 30, 1, tzinfo=dt.timezone.utc)
    return x - dt.timedelta(days=(x.weekday() + 1) % 7)


def sommerzeit(t_utc):
    j = t_utc.year
    return _letzter_sonntag(j, 3) <= t_utc < _letzter_sonntag(j, 10)


def ortszeit(t_utc):
    """UTC-datetime -> aware datetime in der Zone des Orts"""
    if t_utc.tzinfo is None:
        t_utc = t_utc.replace(tzinfo=dt.timezone.utc)
    tz = _zone["tz"]
    if tz in EU:                                   # eigene Regel auch mit zoneinfo: gleiche Kurznamen ueberall
        std = EU[tz]
        s = sommerzeit(t_utc)
        return t_utc.astimezone(dt.timezone(dt.timedelta(hours=std + s), KURZ[std][0][s]))
    return t_utc.astimezone(_zone["zi"])


def zonen_text(tz, lang):
    """'MEZ/MESZ', 'CET/CEST' oder bei anderen Zonen 'Ortszeit (America/Santiago)'"""
    if tz in EU:
        n, s = KURZ[EU[tz]][0 if lang == "de" else 1]
        return f"{n}/{s}"
    return ("Ortszeit" if lang == "de" else "local time") + f" ({tz})"


def utc_aus_text(s):
    """'2027-01-01T09:27:35.4' (UTC, ohne Zone) -> aware datetime, auf Sekunden gerundet"""
    s = s.strip().rstrip("Z")
    t = dt.datetime.fromisoformat(s[:19] if len(s) >= 19 else s)
    if len(s) > 20 and s[19] == ".":
        t += dt.timedelta(seconds=round(float("0" + s[19:])))
    return t.replace(tzinfo=dt.timezone.utc)
