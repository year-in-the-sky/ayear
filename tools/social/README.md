# Himmelsbot (Mastodon)

`himmelsbot.py` postet Ereignisse von Year in the Sky auf Mastodon:

- montags „Diese Woche am Himmel über Kiel“: bis zu 6 Ereignisse, je Art begrenzt (Jupitermonde 1, Sternbedeckungen 2, nur bis 6,5 mag), ohne Kleinplaneten-Bedeckungen
- am Vortag eines Höhepunkts ein eigener Post mit Text und Link (Höhepunkte der Seite, Rang ≥ 0,5, Finsternisse/Kometen ≥ 0,3, Meteorströme ≥ 0,35)

2027 sind das 50 Wochenposts und 16 Höhepunkte, also gut einer pro Woche.

Datenquelle ist die veröffentlichte Seite (`/<Jahr>/daten/ereignisse_kiel_<Jahr>.json`). Das Skript hat keinen Zustand. Ein `Idempotency-Key` verhindert Doppelposts, wenn ein Lauf wiederholt wird.

## Probe

```
python tools/social/himmelsbot.py --probe --von 2027-08-01 --bis 2027-08-31
python tools/social/himmelsbot.py --probe --datum 2027-08-11
```

## Betrieb

Workflow `.github/workflows/himmelsbot.yml`, täglich 06:15 UTC. Ohne die Variable `MASTODON_INSTANZ` läuft er nur als Probe. Von Hand: Actions → himmelsbot → Run workflow (Standard: Probe).

## Einrichtung (Thomas)

1. academiccloud.social erlaubt Bots nur nach Absprache: vorher an support@gwdg.de schreiben.
2. Konto als Bot kennzeichnen: Einstellungen → Profil → „Dieses Profil ist automatisiert“.
3. Zugriffstoken: Einstellungen → Entwicklung → Neue Anwendung, Name „himmelsbot“, nur Berechtigung `write:statuses`. Token kopieren.
4. GitHub, Repo year-in-the-sky/ayear → Settings → Secrets and variables → Actions:
   - Secret `MASTODON_TOKEN` = Token
   - Variable `MASTODON_INSTANZ` = `https://academiccloud.social`
5. Einmal „Run workflow“ mit Probe = an: Das Protokoll zeigt, was gepostet würde. Der erste echte Post kommt dann von selbst am nächsten Montag. Ein Test mit fremdem Datum würde einen unpassenden Post veröffentlichen.

Das Token gehört nur in das GitHub-Secret, nie in eine Datei im Repo.
