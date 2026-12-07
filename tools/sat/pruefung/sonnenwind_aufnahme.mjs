// Aufnahmen des Kastens "Sonnenwind jetzt" (/sat/) fuer die visuelle Pruefung (Headless-Chrome, DevTools-Protokoll).
// Aufruf: node sonnenwind_aufnahme.mjs <ausgabeordner> [basis-url der /sat/-Seite]
// Faelle: live (echte NOAA-Daten), guenstig (Bz -8..-12 nT, 650 km/s, kuenstlich), alt (letzte Messung vor 40 min,
// Ausweichquellen fehlen), fehler (kein Abruf gelingt). Je Sprache, Geraet und Farbschema:
//   sw_<fall>_<sprache>_<geraet>_<schema>.png, dazu glossar_sw_<sprache>_<geraet>_<schema>.png
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";

const aus = process.argv[2];
const basis = process.argv[3] || "https://year-in-the-sky.github.io/sat/";
if (!aus) { console.error("Aufruf: node aufnahme.mjs <ausgabeordner> [basis-url]"); process.exit(2); }
mkdirSync(aus, { recursive: true });

const CHROME = process.env.CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe";
const PORT = 9335;
const profil = join(tmpdir(), "sw-aufnahme-" + process.pid);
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
// fetch im Browser ersetzen, bevor die Seitenskripte laufen
function attrappe(fall) {
  if (fall === "live") return "";
  return `(() => {
    const echt = window.fetch.bind(window), fall = ${JSON.stringify(fall)};
    function prop(versatz, bz, v) {
      const k = ["time_tag","speed","density","temperature","bx","by","bz","bt","vx","vy","vz","propagated_time_tag"], z = [k];
      const ende = Math.floor((Date.now() - versatz * 60e3 - 4 * 60e3) / 60e3) * 60e3;
      for (let i = 58; i >= 0; i--) {
        const t = ende - i * 60e3, b = bz(i);
        z.push([new Date(t).toISOString().slice(0, 19) + "Z", v, 6.5, 1e5, 1, 2, b, Math.abs(b) + 3, -v, 0, 0,
                new Date(t + 1.5e9 / v).toISOString().slice(0, 19) + "Z"]);
      }
      return new Response(JSON.stringify(z), {status: 200, headers: {"Content-Type": "application/json"}});
    }
    window.fetch = function (u, o) {
      u = String(u);
      if (fall === "fehler" && (u.includes("swpc.noaa.gov") || u.includes("weltraum.json"))) return Promise.reject(new TypeError("Test: kein Netz"));
      if (fall === "alt") {
        if (u.includes("propagated")) return Promise.resolve(prop(40, (i) => 2 * Math.sin(i / 7), 420));
        if (u.includes("rtsw") || u.includes("weltraum.json")) return Promise.reject(new TypeError("Test: kein Netz"));
      }
      if (fall === "guenstig" && u.includes("propagated"))
        return Promise.resolve(prop(0, (i) => i > 35 ? 3 * Math.sin(i / 5) : -8 - 4 * Math.abs(Math.sin(i / 4)), 650));
      return echt(u, o);
    };
  })();`;
}
const bericht = [];
let skriptId = null;
for (const sprache of ["de", "en"]) {
  for (const geraet of ["desktop", "handy"]) {
    for (const schema of ["hell", "dunkel"]) {
      for (const fall of ["live", "guenstig", "alt", "fehler"]) {
        const k = `${fall}_${sprache}_${geraet}_${schema}`;
        fehler.length = 0;
        if (skriptId) await cdp("Page.removeScriptToEvaluateOnNewDocument", { identifier: skriptId });
        const a = attrappe(fall);
        skriptId = a ? (await cdp("Page.addScriptToEvaluateOnNewDocument", { source: a })).identifier : null;
        await lade(basis + (sprache === "en" ? "en/" : ""), geraet, schema);
        await fotoEl("#sonnenwind-jetzt", `sw_${k}.png`);
        const text = await js(`(document.getElementById('sonnenwind-jetzt') || {}).innerText || 'kein Kasten'`);
        if (fall === "live") await fotoBereich("#sonnenwind", 3, `glossar_sw_${sprache}_${geraet}_${schema}.png`);
        bericht.push(`${k}: ${text.replace(/\n+/g, " / ")}\n   Konsole: ${fehler.length ? fehler.join(" | ") : "keine Fehler"}`);
      }
    }
  }
}
writeFileSync(join(aus, "bericht.txt"), bericht.join("\n") + "\n");
console.log(bericht.join("\n"));
ws.close(); chrome.kill();
