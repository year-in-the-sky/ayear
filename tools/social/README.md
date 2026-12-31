# Himmelsbot (Mastodon, Bluesky und X)

`himmelsbot.py` postet täglich um 15:30 Uhr höchstens einen Beitrag je Plattform, immer mit einem Screenshot der Himmelskarte. Vorrang hat ein Höhepunkt, dann der Wochenüberblick am Montag, sonst der Abendpost.

- Abendpost „Heute Nacht lohnt sich am Himmel über Kiel“: die besten Ziele und die Wolkenlage, gelesen aus der gerenderten Seite `/heute/` (headless Chrome, gleiche Rechnung wie die Seite). Bei Wolken heißt es ehrlich „Falls es aufreißt …“. Bild: das beste Ziel mit Foto im Blick durchs Dobson-Teleskop, sonst die Ganzhimmelskarte um 22 Uhr.
- An Höhepunkt-Tagen zeigt das Bild die Ganzhimmelskarte zur besten Zeit, am Montag das beste Ziel der Nacht.

- montags „Diese Woche am Himmel über Kiel“: auf Mastodon bis zu 6 Ereignisse, auf Bluesky bis zu 4 (300 Zeichen). Je Art begrenzt: Jupitermonde 1, Sternbedeckungen 2, nur bis 6,5 mag. Kleinplaneten-Bedeckungen fallen weg.
- vor dem besten Beobachtungsfenster eines Höhepunkts ein eigener Post mit Text und Link: „Heute Nacht (13./14. Dezember), am besten gegen 02:20 Uhr“, „Heute Abend, 21:00 Uhr“ oder „Morgen, … Uhr“. Grundlage ist `beste_zeit` bzw. `hoehe_zeit`. Weicht der nominelle Zeitpunkt um mehr als 45 Minuten ab, steht er in Klammern dahinter („rechnerisches Maximum: …“). Der Wochenpost nennt ebenfalls die beste Zeit und lässt weg, was vor Montag 08:00 Uhr liegt. Höhepunkte sind die Höhepunkte der Seite, alles mit Rang ≥ 0,5, Finsternisse und Kometen ab 0,3, Meteorströme ab 0,35.

Von Dezember 2026 bis Ende 2027 sind das je Plattform 72 Posts, also gut einer pro Woche.

Jeder Tagespost erscheint zweimal: erst auf Deutsch, gleich danach auf Englisch (Schlüssel mit `-en`, Sprache als `en` markiert, Text aus den englischen Feldern und `/en/heute/`, Bild aus `/en/himmel/`, englische Hashtags). `--sprache de` bzw. `--sprache en` beschränkt einen Lauf auf eine Sprache.

## Polarlicht-Alarm

`himmelsbot.py --polarlicht` liest den Kurzfristteil (`jetzt`) von `/sat/polarlicht.json` für Kiel (OVATION, nur bei Dunkelheit und erhöhtem Kp). Stufe 1 („möglich, meist nur auf Fotos“) oder 2 („mit bloßem Auge“) löst einen Post auf Deutsch und Englisch aus, ohne Bild. Je Nacht und Plattform höchstens einer, ein zweiter nur beim Sprung von Stufe 1 auf 2. Veraltete oder unvollständige Daten lösen keinen Alarm aus. Der Stand liegt in `POLAR_STAND` (JSON). Er läuft im Wyse-Container alle 10 Minuten auf X und, sobald deren Zugangsdaten in `~/himmelsbot-x/.env` stehen (`MASTODON_INSTANZ`, `MASTODON_TOKEN`, `BLUESKY_HANDLE`, `BLUESKY_APP_PASSWORT`), auch auf Mastodon und Bluesky. Probe mit anderer Quelle: `POLAR_URL=…/sat/calgary/polarlicht.json himmelsbot.py --probe --polarlicht`.

Datenquelle ist die veröffentlichte Seite (`/<Jahr>/daten/ereignisse_kiel_<Jahr>.json`). Das Skript hat keinen Zustand. Doppelposts bei einem wiederholten Lauf verhindern ein `Idempotency-Key` (Mastodon) und ein fester Record-Schlüssel (Bluesky). Auf Bluesky sind Links und Hashtags als Facetten anklickbar, dazu kommt eine Linkkarte.

## Probe

```
python tools/social/himmelsbot.py --probe --von 2027-08-01 --bis 2027-08-31
python tools/social/himmelsbot.py --probe --plattform bluesky --datum 2027-08-12 --ausgabe bilder
python tools/social/himmelsbot.py --probe --sonderpost tools/social/sonderpost/funktionen.json
```

## Betrieb

Die Tagesposts schickt der Wyse: Container `himmelsbot-x` (`wyse/x_lauf.py`), ab 15:30 Uhr Ortszeit auf Mastodon, Bluesky und X, je Plattform mit bis zu 4 Versuchen bis 22 Uhr. Es laufen nur Plattformen mit Zugangsdaten in `~/himmelsbot-x/.env`. `X_AUS=1` schaltet nur X ab, danach `docker compose up -d`. Bis 31.12.2026 lief das über einen GitHub-Zeitplan, der oft erst Stunden später startete.

Der Workflow `.github/workflows/himmelsbot.yml` läuft nur noch von Hand (braucht Chrome und Pillow, beides im Runner). Ein einmaliger Beitrag mit eigenen Bildern geht über den Input `sonderpost` (JSON wie `sonderpost/funktionen.json`). Gepostet wird nur auf Plattformen, deren Zugangsdaten gesetzt sind. Ohne jede Zugangsdaten läuft er als Probe. Von Hand: Actions → himmelsbot → Run workflow (Standard: Probe).

## Einrichtung (Thomas)

Zugangsdaten gehören nur in GitHub-Secrets, nie in eine Datei im Repo.

### Bluesky (@year-in-the-sky.github.io, bis 9.12.2026 @year-in-the-sky.bsky.social)

1. Bluesky → Einstellungen → Datenschutz und Sicherheit → App-Passwörter → neues App-Passwort „himmelsbot“ (ohne Zugriff auf Direktnachrichten).
2. In der Bio „Posts automatisch erzeugt“ ergänzen. Bluesky hat keine eigene Bot-Markierung.
3. Im Terminal, im Ordner `build`:
   ```
   gh variable set BLUESKY_HANDLE -R year-in-the-sky/ayear --body year-in-the-sky.github.io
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

### X (@yearintheskykie)

Auf X postet der Bot Text mit einem Bild (wie bei Mastodon und Bluesky, ohne Link), höchstens 280 Zeichen (Links zählen 23, Zeichen wie • und … doppelt). Sonderposts gehen auch nach X (nur das erste Bild, eigene Fassung per `x_text`); dafür auf dem Wyse im Container laufen lassen, dort liegt das X-Token. Die API kostet pro Post Guthaben (console.x.com → Credits).

X läuft nicht in GitHub Actions, sondern auf dem Wyse im Container `himmelsbot-x` (Ordner `wyse/`). Grund: Neue X-Apps haben nur OAuth 2.0. Das Zugangstoken gilt etwa 2 Stunden, und das Erneuerungstoken wird bei jeder Erneuerung ersetzt. Der Bot muss es also selbst speichern, und das geht in einer Datei auf dem Wyse einfacher als in einem GitHub-Secret.

1. Profil: Name „Year in the Sky“, Bio mit Link auf die Seite, als automatisiert kennzeichnen.
2. console.x.com: App mit Benutzer-Authentifizierung, Typ **Native app**, Callback `http://127.0.0.1:8765/callback`. Die Client-ID steht in `~/himmelsbot-x/.env` auf dem Wyse; ein Client Secret braucht der Bot nicht.
3. Auf dem Wyse in `~/himmelsbot-x`: `himmelsbot.py` und die Dateien aus `wyse/`, dazu `.env` mit `X_CLIENT_ID=…` und `X_PROBE=1` (Probe) bzw. `0`.
4. Einmalig anmelden, auf dem eigenen Rechner im Ordner `tools/social` (Browser mit dem Bot-Konto angemeldet):
   ```
   python x_anmelden.py <Client-ID> x_token.json
   scp x_token.json thomas@192.168.178.153:himmelsbot-x/daten/
   ```
   Danach `x_token.json` hier löschen. Wird das Token ungültig (zum Beispiel nach langem Ausfall), diesen Schritt wiederholen.
5. `docker compose -p himmelsbot-x up -d --build`. Der Container postet täglich ab 15:30 Uhr; `docker logs himmelsbot-x` zeigt die Läufe.

### Danach

Actions → himmelsbot → Run workflow mit Probe = an. Das Protokoll zeigt, was gepostet würde. Der erste echte Post kommt von selbst am nächsten fälligen Tag. Ein Test mit fremdem Datum würde einen unpassenden Post veröffentlichen.
