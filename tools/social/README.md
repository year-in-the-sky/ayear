# Himmelsbot (Mastodon und Bluesky)

`himmelsbot.py` postet Ereignisse von Year in the Sky:

- montags „Diese Woche am Himmel über Kiel“: auf Mastodon bis zu 6 Ereignisse, auf Bluesky bis zu 4 (300 Zeichen). Je Art begrenzt: Jupitermonde 1, Sternbedeckungen 2, nur bis 6,5 mag. Kleinplaneten-Bedeckungen fallen weg.
- morgens vor dem besten Beobachtungsfenster eines Höhepunkts ein eigener Post mit Text und Link: „Heute Nacht (13./14. Dezember), am besten gegen 02:20 Uhr“, „Heute Abend, 21:00 Uhr“ oder „Morgen, … Uhr“. Grundlage ist `beste_zeit` bzw. `hoehe_zeit`. Weicht der nominelle Zeitpunkt um mehr als 45 Minuten ab, steht er in Klammern dahinter („rechnerisches Maximum: …“). Der Wochenpost nennt ebenfalls die beste Zeit und lässt weg, was vor Montag 08:00 Uhr liegt. Höhepunkte sind die Höhepunkte der Seite, alles mit Rang ≥ 0,5, Finsternisse und Kometen ab 0,3, Meteorströme ab 0,35.

Von Dezember 2026 bis Ende 2027 sind das je Plattform 72 Posts, also gut einer pro Woche.

Datenquelle ist die veröffentlichte Seite (`/<Jahr>/daten/ereignisse_kiel_<Jahr>.json`). Das Skript hat keinen Zustand. Doppelposts bei einem wiederholten Lauf verhindern ein `Idempotency-Key` (Mastodon) und ein fester Record-Schlüssel (Bluesky). Auf Bluesky sind Links und Hashtags als Facetten anklickbar, dazu kommt eine Linkkarte.

## Probe

```
python tools/social/himmelsbot.py --probe --von 2027-08-01 --bis 2027-08-31
python tools/social/himmelsbot.py --probe --plattform bluesky --datum 2027-08-12
```

## Betrieb

Workflow `.github/workflows/himmelsbot.yml`, täglich 06:15 UTC. Gepostet wird nur auf Plattformen, deren Zugangsdaten gesetzt sind. Ohne jede Zugangsdaten läuft er als Probe. Von Hand: Actions → himmelsbot → Run workflow (Standard: Probe).

## Einrichtung (Thomas)

Zugangsdaten gehören nur in GitHub-Secrets, nie in eine Datei im Repo.

### Bluesky (@year-in-the-sky.bsky.social)

1. Bluesky → Einstellungen → Datenschutz und Sicherheit → App-Passwörter → neues App-Passwort „himmelsbot“ (ohne Zugriff auf Direktnachrichten).
2. In der Bio „Posts automatisch erzeugt“ ergänzen. Bluesky hat keine eigene Bot-Markierung.
3. Im Terminal, im Ordner `build`:
   ```
   gh variable set BLUESKY_HANDLE -R year-in-the-sky/ayear --body year-in-the-sky.bsky.social
   gh secret set BLUESKY_APP_PASSWORT -R year-in-the-sky/ayear
   ```
   Der zweite Befehl fragt das App-Passwort ab.

### Mastodon (academiccloud.social)

1. academiccloud.social erlaubt Bots nur nach Absprache. Vorher an support@gwdg.de schreiben.
2. Konto als Bot kennzeichnen: Einstellungen → Profil → „Dieses Profil ist automatisiert“.
3. Einstellungen → Entwicklung → Neue Anwendung „himmelsbot“, nur Berechtigung `write:statuses`. Den Zugriffstoken kopieren.
4. ```
   gh variable set MASTODON_INSTANZ -R year-in-the-sky/ayear --body https://academiccloud.social
   gh secret set MASTODON_TOKEN -R year-in-the-sky/ayear
   ```

### Danach

Actions → himmelsbot → Run workflow mit Probe = an. Das Protokoll zeigt, was gepostet würde. Der erste echte Post kommt von selbst am nächsten fälligen Tag. Ein Test mit fremdem Datum würde einen unpassenden Post veröffentlichen.
