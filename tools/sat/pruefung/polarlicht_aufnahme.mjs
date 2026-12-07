// Aufnahmen der Polarlicht-Teile fuer die visuelle Pruefung (Headless-Chrome ueber das DevTools-Protokoll).
// Aufruf: node polarlicht_aufnahme.mjs <ausgabeordner> [basis-url der /sat/-Seite]
// Startseite (Heute-Kasten), /sat/ Beobachtungsnaechte aufgeklappt, Glossar Polarlicht, /himmel/ mit Leuchtband
// Je Sprache (de, en), Geraet (desktop 1280x900, handy 390x844) und Farbschema (hell, dunkel):
//   <seite>_<sprache>_<geraet>_<schema>.png        ganze Seite
//   karte_<sprache>_<geraet>_<schema>.png          erste Transit-Karte geoeffnet und geladen
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";

const aus = process.argv[2];
const basis = process.argv[3] || "https://year-in-the-sky.github.io/sat/";
if (!aus) { console.error("Aufruf: node aufnahme.mjs <ausgabeordner> [basis-url]"); process.exit(2); }
mkdirSync(aus, { recursive: true });

const CHROME = process.env.CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe";
const PORT = 9334;
const profil = join(tmpdir(), "pl-aufnahme-" + process.pid);
const chrome = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${profil}`,
  "--no-first-run", "--hide-scrollbars", "--lang=de-DE", "about:blank"], { stdio: "ignore" });

const warte = (ms) => new Promise((r) => setTimeout(r, ms));
async function ziel() {
  for (let i = 0; i < 50; i++) {
    try {
      const l = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
      const p = l.find((t) => t.type === "page");
      if (p) return p.webSocketDebuggerUrl;
    } catch { /* Chrome startet noch */ }
    await warte(200);
  }
  throw new Error("Chrome antwortet nicht");
}

const ws = new WebSocket(await ziel());
await new Promise((r) => ws.addEventListener("open", r, { once: true }));
let nr = 0; const offen = new Map(); const fehler = [];
ws.addEventListener("message", (m) => {
  const d = JSON.parse(m.data);
  if (d.id && offen.has(d.id)) { offen.get(d.id)(d); offen.delete(d.id); }
  if (d.method === "Runtime.exceptionThrown") fehler.push(d.params.exceptionDetails.text);
  if (d.method === "Log.entryAdded" && d.params.entry.level === "error") fehler.push(d.params.entry.text + " " + (d.params.entry.url || ""));
  if (d.method === "Runtime.consoleAPICalled" && ["error", "warning"].includes(d.params.type))
    fehler.push(d.params.type + ": " + d.params.args.map((a) => a.value ?? a.description).join(" "));
});
function cdp(method, params = {}) {
  const id = ++nr;
  ws.send(JSON.stringify({ id, method, params }));
  return new Promise((r) => offen.set(id, (d) => r(d.result || d)));
}
await cdp("Page.enable"); await cdp("Runtime.enable"); await cdp("Log.enable");

const GERAETE = { desktop: [1280, 900, 1, false], handy: [390, 844, 3, true] };
async function lade(url, geraet, schema) {
  const [w, h, f, mobil] = GERAETE[geraet];
  dpr = f > 1 ? 2 : 1;
  await cdp("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: f > 1 ? 2 : 1, mobile: mobil });
  await cdp("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: schema === "dunkel" ? "dark" : "light" }] });
  await cdp("Network.enable"); await cdp("Network.setCacheDisabled", { cacheDisabled: true });
  await cdp("Page.navigate", { url: url + "?t=" + Date.now() });
  await warte(3500);
}
// Ganze Seiten in Abschnitten: Chrome wiederholt Inhalte jenseits von 16384 Geraetepixeln
let dpr = 1;
async function foto(datei, ganz = true) {
  if (!ganz) {
    const r = await cdp("Page.captureScreenshot", { format: "png" });
    writeFileSync(join(aus, datei), Buffer.from(r.data, "base64"));
    console.log(datei);
    return;
  }
  const m = await cdp("Page.getLayoutMetrics");
  const { width, height } = m.cssContentSize || m.contentSize;
  const stueck = Math.floor(16000 / dpr);
  const n = Math.ceil(height / stueck);
  for (let i = 0; i < n; i++) {
    const y = i * stueck, h = Math.min(stueck, height - y);
    const r = await cdp("Page.captureScreenshot", { format: "png", captureBeyondViewport: true,
      clip: { x: 0, y, width, height: h, scale: 1 } });
    const name = n > 1 ? datei.replace(/\.png$/, `_teil${i + 1}.png`) : datei;
    writeFileSync(join(aus, name), Buffer.from(r.data, "base64"));
    console.log(name);
  }
}
async function js(ausdruck) {
  const r = await cdp("Runtime.evaluate", { expression: ausdruck, awaitPromise: true, returnByValue: true });
  return r.result && r.result.value;
}

// Ein Element ganz (auch ueber den sichtbaren Bereich hinaus)
async function fotoEl(sel, datei) {
  const r = await js(`(() => { const e = document.querySelector(${JSON.stringify(sel)}); if (!e || e.hidden) return null;
    const b = e.getBoundingClientRect(); return [b.left + scrollX, b.top + scrollY, b.width, b.height]; })()`);
  if (!r) { console.log(datei + ": " + sel + " fehlt"); return false; }
  const shot = await cdp("Page.captureScreenshot", { format: "png", captureBeyondViewport: true,
    clip: { x: Math.max(0, r[0] - 8), y: Math.max(0, r[1] - 8), width: r[2] + 16, height: r[3] + 16, scale: 1 } });
  writeFileSync(join(aus, datei), Buffer.from(shot.data, "base64"));
  console.log(datei);
  return true;
}


// Bereich vom ersten bis zum letzten Element (Glossar: dt#polarlicht bis drei dd weiter)
async function fotoBereich(sel, n, datei) {
  const r = await js(`(() => { const a = document.querySelector(${JSON.stringify(sel)}); if (!a) return null;
    let e = a; for (let i = 0; i < ${n} && e.nextElementSibling; i++) e = e.nextElementSibling;
    const b1 = a.getBoundingClientRect(), b2 = e.getBoundingClientRect();
    return [Math.min(b1.left, b2.left) + scrollX, b1.top + scrollY, Math.max(b1.right, b2.right) - Math.min(b1.left, b2.left), b2.bottom - b1.top]; })()`);
  if (!r) { console.log(datei + ": fehlt"); return false; }
  const shot = await cdp("Page.captureScreenshot", { format: "png", captureBeyondViewport: true,
    clip: { x: Math.max(0, r[0] - 8), y: Math.max(0, r[1] - 8), width: r[2] + 16, height: r[3] + 16, scale: 1 } });
  writeFileSync(join(aus, datei), Buffer.from(shot.data, "base64"));
  console.log(datei);
  return true;
}
const bericht = [];
const wurzel = basis.replace(/sat\/$/, "");
for (const sprache of ["de", "en"]) {
  for (const geraet of ["desktop", "handy"]) {
    for (const schema of ["hell", "dunkel"]) {
      const k = `${sprache}_${geraet}_${schema}`;
      fehler.length = 0;
      await lade(wurzel + (sprache === "en" ? "en/" : ""), geraet, schema);
      await fotoEl("#heute", `start_${k}.png`);
      await lade(basis + (sprache === "en" ? "en/" : ""), geraet, schema);
      await js(`document.querySelectorAll('#sat-wetter details').forEach(d => d.open = true)`);
      await warte(300);
      await fotoEl("#sat-wetter", `wetter_${k}.png`);
      await fotoBereich("#polarlicht", 5, `glossar_${k}.png`);
      // Himmelsansicht ueber den Link der ersten Nacht, dann dieselbe Zeit als ganzer Himmel
      const link = await js(`(document.querySelector('.w-pl a[href*="himmel"]') || {}).href || null`);
      let hm = "kein Himmelslink";
      if (link) {
        await lade(link.replace(/[?].*$/, ""), geraet, schema);   // lade() haengt ?t= an; Suchteil gleich danach setzen
        await cdp("Page.navigate", { url: link });
        await warte(4500);
        await fotoEl("#himmel-box", `himmel_hor_${k}.png`);
        await cdp("Page.navigate", { url: link.replace("ansicht=horizont", "ansicht=ganzhimmel").replace(/&az=\d+&alt=\d+/, "") });
        await warte(4500);
        await js(`document.querySelectorAll('details').forEach(d => d.open = true)`);
        await warte(300);
        await fotoEl("#himmel-box", `himmel_ganz_${k}.png`);
        await fotoEl("#steuerung", `himmel_steuerung_${k}.png`);
        await fotoEl(".himmel-legende", `himmel_legende_${k}.png`);
        hm = await js(`document.querySelectorAll('.h-polar').length + ' Polarlicht-Flaechen'`);
      }
      bericht.push(`${k}: ${hm}; Konsole: ${fehler.length ? fehler.join(" | ") : "keine Fehler"}`);
    }
  }
}
writeFileSync(join(aus, "bericht.txt"), bericht.join("\n") + "\n");
console.log(bericht.join("\n"));
ws.close(); chrome.kill();
