"""Fasst index.html, 2027.html und modul.html zu einer eigenstaendigen Datei mock_seite.html zusammen
(CSS, JS, Daten und Hintergrund eingebettet; Seitenwechsel ueber den Anker). So laeuft der Mock auch als
einzelne Datei ohne Server."""
import base64, pathlib, re

H = pathlib.Path(__file__).parent
lies = lambda n: (H / n).read_text(encoding="utf-8")


def rumpf(n, suffix, erste):
    s = lies(n)
    b = s[s.index("<body>") + 6:s.index('<script src="mockdaten.js">')].strip()
    if not erste:
        b = re.sub(r'<a class="sprung".*?</a>', "", b, count=1)
        b = re.sub(r'<div class="mockleiste".*?</div>', "", b, count=1, flags=re.S)
    b = b.replace('id="inhalt"', f'id="inhalt-{suffix}"').replace('href="#inhalt"', f'href="#inhalt-{suffix}"')
    return b


seiten = [("start", "index.html"), ("jahr", "2027.html"), ("modul", "modul.html")]
teile = []
for i, (k, n) in enumerate(seiten):
    b = rumpf(n, k, i == 0)
    if i == 0:                      # Mock-Leiste ueber allen Seiten
        m = re.search(r'<div class="mockleiste".*?</div>', b, flags=re.S)
        leiste, b = m.group(0), b.replace(m.group(0), "")
        sprung = re.search(r'<a class="sprung".*?</a>', b).group(0)
        b = b.replace(sprung, "")
    teile.append(f'<div id="s-{k}" data-seite{"" if i == 0 else " hidden"}>{b}</div>')
html = "\n".join(teile)
# Links zwischen den Seiten auf Anker umstellen
html = (html.replace('href="index.html#jahre"', 'href="#jahre"').replace('href="index.html"', 'href="#start"')
        .replace('href="2027.html#', 'href="#').replace('href="2027.html"', 'href="#jahr"')
        .replace('href="modul.html?', 'href="#modul?'))
svg = base64.b64encode((H / "hintergrund.svg").read_bytes()).decode()
css = lies("mock.css").replace("url(hintergrund.svg)", f"url(data:image/svg+xml;base64,{svg})")
s0 = lies("index.html")
vorschau = re.search(r"<script>(const VORSCHAU=.*?);startseite\(\);</script>", s0, flags=re.S).group(1)
js = lies("mock.js").replace("new URLSearchParams(location.search)",
                             "new URLSearchParams(location.hash.split('?')[1] || '')").replace(
    "location.search || '(keine)'", "(location.hash.split('?')[1] || '(keine)')")
router = """
function zeige() {
  const h = decodeURIComponent(location.hash.slice(1));
  let s = 's-start';
  if (h.startsWith('modul')) s = 's-modul';
  else if (h === 'jahr') s = 's-jahr';
  else if (h && h !== 'start') { const el = document.getElementById(h); if (el) s = el.closest('[data-seite]').id; }
  document.querySelectorAll('[data-seite]').forEach(d => d.hidden = d.id !== s);
  if (s === 's-modul') modulseite();
  if (h === 'jahr' || h === 'start' || h.startsWith('modul') || !h) scrollTo(0, 0);
  else { const el = document.getElementById(h); if (el) el.scrollIntoView(); }
}
window.addEventListener('hashchange', zeige);
startseite(); jahresseite(); zeige();
"""
seite = f"""<!DOCTYPE html>
<html lang="de">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Year in the Sky – Mock Seitenkonzept</title>
<style>{css}</style>
<script>document.documentElement.className='js'</script></head>
<body>
{sprung.replace('href="#inhalt"', 'href="#inhalt-start"')}
{leiste}
{html}
<script>{lies("mockdaten.js")}</script>
<script>{js}
{vorschau};
{router}</script>
</body>
</html>
"""
(H / "mock_seite.html").write_text(seite, encoding="utf-8", newline="\n")
print("mock_seite.html", len(seite) // 1024, "kB")
