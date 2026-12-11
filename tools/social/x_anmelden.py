#!/usr/bin/env python3
"""Einmalige Anmeldung des Himmelsbots bei X (OAuth 2.0 mit PKCE), danach erneuert der Bot selbst.

Aufruf auf dem eigenen Rechner (Browser mit dem X-Konto des Bots angemeldet):
  python x_anmelden.py <Client-ID> x_token.json
Oeffnet die Freigabeseite von X; nach „Authorize app“ kommt X auf http://127.0.0.1:8765/callback zurueck
(diese Adresse muss in der App als Callback eingetragen sein). Die Tokens landen in x_token.json und
werden nie angezeigt. Die Datei danach auf den Wyse kopieren und hier loeschen.
"""
import base64, hashlib, http.server, json, os, secrets, sys, time, urllib.parse, urllib.request, webbrowser

RUECK = "http://127.0.0.1:8765/callback"
BEREICH = "tweet.read tweet.write users.read media.write offline.access"


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    client_id, ziel = sys.argv[1], sys.argv[2]
    pruefer = secrets.token_urlsafe(64)
    zustand = secrets.token_urlsafe(16)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(pruefer.encode()).digest()).rstrip(b"=").decode()
    url = "https://x.com/i/oauth2/authorize?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": client_id, "redirect_uri": RUECK, "scope": BEREICH,
        "state": zustand, "code_challenge": challenge, "code_challenge_method": "S256"})
    antwort = {}

    class Rueckruf(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            antwort.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Fertig, dieses Fenster kann zu.".encode())

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 8765), Rueckruf)
    print("Browser oeffnet die Freigabe bei X. Falls nicht, diese Adresse oeffnen:\n" + url)
    webbrowser.open(url)
    while not antwort:
        server.handle_request()
    if antwort.get("state") != zustand or "code" not in antwort:
        sys.exit(f"Anmeldung abgebrochen: {antwort.get('error', 'unerwartete Antwort')}")
    daten = urllib.parse.urlencode({"grant_type": "authorization_code", "code": antwort["code"],
                                    "client_id": client_id, "redirect_uri": RUECK,
                                    "code_verifier": pruefer}).encode()
    req = urllib.request.Request("https://api.x.com/2/oauth2/token", data=daten, method="POST", headers={
        "Content-Type": "application/x-www-form-urlencoded", "User-Agent": "year-in-the-sky-himmelsbot"})
    with urllib.request.urlopen(req, timeout=30) as r:
        t = json.load(r)
    if "refresh_token" not in t:
        sys.exit("kein Erneuerungstoken erhalten (Bereich offline.access fehlt?)")
    with open(ziel, "w", encoding="utf-8") as f:
        json.dump({"access_token": t["access_token"], "refresh_token": t["refresh_token"],
                   "expires_at": int(time.time()) + int(t.get("expires_in", 7200))}, f)
    req = urllib.request.Request("https://api.x.com/2/users/me", headers={
        "Authorization": f"Bearer {t['access_token']}", "User-Agent": "year-in-the-sky-himmelsbot"})
    with urllib.request.urlopen(req, timeout=30) as r:
        print("angemeldet als @" + json.load(r)["data"]["username"])
    print(f"Tokens gespeichert in {os.path.abspath(ziel)}")


if __name__ == "__main__":
    main()
