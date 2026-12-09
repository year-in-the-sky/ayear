#!/usr/bin/env python3
"""Himmelsbot fuer X auf dem Wyse: wartet taeglich bis 15:30 Uhr (Europe/Berlin) und postet dann
den Tagespost (himmelsbot.py --plattform x). Ein Versuch je Tag; der Tag des letzten Laufs steht in
/daten/x_letzter_tag, damit ein Neustart des Containers nicht doppelt postet.
X_PROBE=1: nur anzeigen, nichts posten."""
import datetime as dt, os, subprocess, sys, time
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Berlin")
VON, BIS = dt.time(15, 30), dt.time(22, 0)
MERK = "/daten/x_letzter_tag"


def letzter():
    try:
        with open(MERK, encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        return ""


def main():
    print("x_lauf bereit", "(Probe)" if os.environ.get("X_PROBE") == "1" else "", flush=True)
    while True:
        jetzt = dt.datetime.now(TZ)
        heute = jetzt.date().isoformat()
        if VON <= jetzt.time() < BIS and letzter() != heute:
            with open(MERK, "w", encoding="utf-8") as f:   # vorher merken: lieber ein Post zu wenig als doppelt
                f.write(heute)
            args = [sys.executable, "/app/himmelsbot.py", "--plattform", "x", "--ausgabe", "/tmp"]
            if os.environ.get("X_PROBE") == "1":
                args.append("--probe")
            r = subprocess.run(args)
            print(f"{jetzt:%Y-%m-%d %H:%M} himmelsbot beendet mit {r.returncode}", flush=True)
        time.sleep(300)


if __name__ == "__main__":
    main()
