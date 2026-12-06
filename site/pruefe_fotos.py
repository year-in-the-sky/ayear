#!/usr/bin/env python3
"""
pruefe_fotos.py <SEITE> [--jahr J ...] [--aus build/pruefung/seite/<datum-zeit>] [--sat URL]

Bildschirmfotos (PNG) der gebauten Seite fuer die visuelle Pruefung (Codex): Startseite, Jahresseite (oben, Liste mit
aufgeklappten Eintraegen, Filter benutzt, Karten mit Vorschau), /himmel/, interaktiv und /sat/ (live, eigenes Repo), je DE und EN,
Desktop 1280x900 und Handy 390x844, hell und dunkel. Rendert mit headless Chrome; die Seite wird dazu in einen
Wegwerfordner kopiert und dort lokal ausgeliefert. Zustaende nach Interaktion entstehen als Varianten der HTML-Datei
mit einem kleinen Skript am Ende (Filter setzen, Eintraege aufklappen). Alle <details> werden aufgeklappt fotografiert. Nur Standardbibliothek.
"""
import argparse
import datetime as dt
import functools
import http.server
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading

from PIL import Image

CHROME = [r"C:\Program Files\Google\Chrome\Application\chrome.exe", "/usr/bin/google-chrome", "/usr/bin/chromium"]
GROESSEN = {"desktop": (1280, 900), "handy": (390, 844)}

LISTE = """<script>addEventListener('load', () => setTimeout(() => {
  const l = [...document.querySelectorAll('li[id^="e-"] details')].filter(d => d.offsetParent).slice(0, 3);
  l.forEach(d => d.open = true);
  // statt zu scrollen (headless malt danach nichts): alles vor dem ersten Eintrag ausblenden
  let x = l[0] && l[0].closest('li');
  while (x && x.parentElement && x.parentElement !== document.body) {
    for (const v of x.parentElement.children) { if (v === x) break; if (v.tagName !== 'H3') v.style.display = 'none'; }
    x = x.parentElement;
  }
  scrollTo(0, 0);}, 300));</script>"""
FILTER = """<script>addEventListener('load', () => setTimeout(() => {
  const f = document.getElementById('filter'); if (!f) return;
  const a = f.querySelector('#art'); if (a && a.options.length > 2) a.selectedIndex = 2;
  const m = f.querySelector('#mag'); if (m) m.value = 3;
  const t = f.querySelector('input[value="teleskop"]'); if (t) t.checked = true;
  const n = f.querySelector('#nurort'); if (n) n.checked = true;
  f.dispatchEvent(new Event('change', {bubbles: true}));
  // headless Chrome malt nach dem Scrollen auf langen Seiten nichts: Inhalt vor dem Filter ausblenden statt scrollen
  let x = f.closest('details');
  while (x && x.parentElement && x.parentElement !== document.body) {
    for (const v of x.parentElement.children) { if (v === x) break; v.style.display = 'none'; }
    x = x.parentElement;
  }
  scrollTo(0, 0);}, 300));</script>"""

# Details immer aufgeklappt fotografieren (ausser in der Ereignisliste, dort oeffnet LISTE die ersten drei)
# mehrmals, weil manche Seiten (himmel.js) ihre Details erst nach dem Laden anlegen
OFFEN = """<script>{const auf = () => document.querySelectorAll('details').forEach(d => {
  if (!d.closest('li[id^="e-"]')) d.open = true;});
  addEventListener('load', () => { auf(); setTimeout(auf, 600); setTimeout(auf, 2500); });}</script>"""
KARTEN = """<script>addEventListener('load', () => setTimeout(() => {
  const k = document.getElementById('karten'); if (!k) return;
  k.querySelectorAll('details').forEach(d => d.open = true);
  let x = k;
  while (x && x.parentElement && x.parentElement !== document.body) {
    for (const v of x.parentElement.children) { if (v === x) break; v.style.display = 'none'; }
    x = x.parentElement;
  }
  scrollTo(0, 0);}, 300));</script>"""


class Leise(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *x):
        pass


# headless Chrome macht Fenster nicht schmaler als ~500 px: das Handy-Bild entsteht in einem 390 px breiten iframe,
# danach wird auf 390 x 844 zugeschnitten
RAHMEN = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:#888}
iframe{border:0;width:%dpx;height:%dpx;display:block}</style></head><body><iframe src="%s"></iframe></body></html>"""


def variante(ordner, rel, name, skript):
    q = ordner / rel / "index.html"
    z = ordner / rel / name
    z.write_text(q.read_text(encoding="utf-8").replace("</body>", skript + OFFEN + "</body>"), encoding="utf-8")
    return f"{rel}/{name}".lstrip("/")


def offen(ordner, url):
    """Variante einer Seite mit aufgeklappten Details; url relativ zur Wurzel, mit oder ohne ?Abfrage"""
    pfad, _, abfrage = url.partition("?")
    return variante(ordner, pfad.rstrip("/"), "foto.html", "") + ("?" + abfrage if abfrage else "")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("seite")
    ap.add_argument("--jahr", nargs="*", default=None, help="Jahre (Standard: das erste); Bilder heissen dann jahr-oben-<J> usw.")
    ap.add_argument("--aus", default=None)
    ap.add_argument("--sat", default="https://year-in-the-sky.github.io/sat/")
    ap.add_argument("--nur", default=None, help="nur Seiten, deren Name dies enthaelt")
    a = ap.parse_args()
    chrome = next((c for c in CHROME if pathlib.Path(c).exists()), None) or sys.exit("Chrome fehlt")
    hier = pathlib.Path(__file__).resolve().parent
    aus = pathlib.Path(a.aus).resolve() if a.aus else hier.parent / "pruefung" / "seite" / dt.datetime.now().strftime("%Y%m%d-%H%M")
    aus.mkdir(parents=True, exist_ok=True)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="ayear_foto_"))
    seite = tmp / "s"
    shutil.copytree(a.seite, seite)
    jahre = a.jahr or [sorted(p.name for p in seite.iterdir() if p.name.isdigit())[0]]
    mehr = len(jahre) > 1
    seiten = []   # (name, pfad de, pfad en)
    seiten.append(("start", offen(seite, ""), offen(seite, "en/")))
    for j in jahre:
        x = f"-{j}" if mehr else ""
        seiten.append((f"jahr-oben{x}", offen(seite, f"{j}/"), offen(seite, f"{j}/en/")))
        seiten.append((f"jahr-liste{x}", variante(seite, j, "liste.html", LISTE), variante(seite, f"{j}/en", "liste.html", LISTE)))
        seiten.append((f"jahr-filter{x}", variante(seite, j, "filter.html", FILTER), variante(seite, f"{j}/en", "filter.html", FILTER)))
        if (seite / j / "karten").exists():
            seiten.append((f"jahr-karten{x}", variante(seite, j, "karten.html", KARTEN),
                           variante(seite, f"{j}/en", "karten.html", KARTEN)))
        if (seite / j / "interaktiv").exists():
            seiten.append((f"interaktiv{x}", offen(seite, f"{j}/interaktiv/"), offen(seite, f"{j}/en/interaktiv/")))
    seiten.append(("impressum", offen(seite, "impressum/"), offen(seite, "en/impressum/")))
    seiten.append(("himmel", offen(seite, "himmel/?t=2027-08-13T01:46&az=45&alt=30"),
                   offen(seite, "en/himmel/?t=2027-08-13T01:46&az=45&alt=30")))
    handler = functools.partial(Leise, directory=str(seite))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    basis = f"http://127.0.0.1:{srv.server_address[1]}/"
    n = 0
    try:
        for name, de, en in seiten + [("sat", None, None)]:
            if a.nur and a.nur not in name:
                continue
            for lang, pfad in (("de", de), ("en", en)):
                url = (a.sat + ("en/" if lang == "en" else "")) if name == "sat" else basis + pfad
                for g, (b, h) in GROESSEN.items():
                    for schema in ("hell", "dunkel"):
                        datei = aus / f"{name}_{lang}_{g}_{schema}.png"
                        ziel_url, fenster = url, (b, h)
                        if b < 600:
                            r = seite / f"_rahmen_{n}.html"
                            r.write_text(RAHMEN % (b, h, url), encoding="utf-8")
                            ziel_url, fenster = basis + r.name, (600, h)
                        args = [chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                                f"--user-data-dir={tmp / 'profil'}", f"--window-size={fenster[0]},{fenster[1]}",
                                f"--virtual-time-budget={20000 if name == 'sat' else 8000}", f"--screenshot={datei}", ziel_url]
                        if schema == "dunkel":
                            args.insert(2, "--force-dark-mode")
                        if g == "handy":
                            args.insert(2, "--user-agent=Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 "
                                           "(KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36")
                        subprocess.run(args, capture_output=True, timeout=120)
                        if datei.exists() and fenster != (b, h):
                            Image.open(datei).crop((0, 0, b, h)).save(datei)
                        n += datei.exists()
                        print(("ok  " if datei.exists() else "FEHLT ") + datei.name, flush=True)
    finally:
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{n} Bilder in {aus}")


if __name__ == "__main__":
    main()
