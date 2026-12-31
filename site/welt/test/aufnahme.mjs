// Aufnahmen fuer die Sichtpruefung: node test/aufnahme.mjs <ausgabe> <basis> <name>=<pfad>[@handy|@dunkel] ...
// Laedt auch das Wetter (Knopf) und klappt alles auf; Konsolenfehler und Querscrollen stehen am Ende.
import { spawn } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
const [aus, basis, ...liste] = process.argv.slice(2), PORT = +process.env.PORT || 9341, warte = ms => new Promise(r => setTimeout(r, ms));
mkdirSync(aus, { recursive: true });
const chrome = spawn(process.env.CHROME || 'C:/Program Files/Google/Chrome/Application/chrome.exe', ['--headless=new', `--remote-debugging-port=${PORT}`,
  `--user-data-dir=${tmpdir()}/welt-aufnahme-${process.pid}`, '--no-first-run', '--hide-scrollbars', '--lang=de-DE', 'about:blank'], { stdio: 'ignore' });
let url; for (let i = 0; i < 60 && !url; i++) { try { url = (await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json()).find(t => t.type === 'page')?.webSocketDebuggerUrl; } catch { /* startet */ } await warte(200); }
const ws = new WebSocket(url); await new Promise(r => ws.addEventListener('open', r, { once: true }));
let nr = 0, hier = ''; const offen = new Map(), fehler = [];
ws.addEventListener('message', e => { const d = JSON.parse(e.data); if (d.id) { offen.get(d.id)?.(d.result || d); offen.delete(d.id); }
  if (d.method === 'Runtime.exceptionThrown') fehler.push(hier + ': ' + (d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text));
  if (d.method === 'Runtime.consoleAPICalled' && d.params.type === 'error') fehler.push(hier + ': ' + d.params.args.map(a => a.value || a.description).join(' '));
  if (d.method === 'Log.entryAdded' && d.params.entry.level === 'error') fehler.push(hier + ': ' + d.params.entry.text + ' ' + (d.params.entry.url || '')); });
const cdp = (method, params = {}) => new Promise(r => { offen.set(++nr, r); ws.send(JSON.stringify({ id: nr, method, params })); });
const js = async x => (await cdp('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true })).result?.value;
for (const m of ['Page', 'Runtime', 'Log', 'Network']) await cdp(m + '.enable');
for (const x of liste) {
  const [name, rest] = [x.slice(0, x.indexOf('=')), x.slice(x.indexOf('=') + 1)], [pfad, art = ''] = rest.split('@'), handy = art.includes('handy'), b = handy ? 390 : 1280, h = handy ? 844 : 900;
  hier = name;
  await cdp('Emulation.setDeviceMetricsOverride', { width: b, height: h, deviceScaleFactor: handy ? 2 : 1, mobile: handy });
  await cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: art.includes('dunkel') ? 'dark' : 'light' }] });
  await cdp('Page.navigate', { url: basis + pfad }); await warte(3500);
  await js(`document.querySelector('#w-wladen')?.click(); document.querySelectorAll('details').forEach(d=>d.open=true); document.querySelector('#w-karte-box')?.scrollIntoView()`); await warte(3000);
  await js('scrollTo(0,0)');
  const hoehe = await js('document.documentElement.scrollHeight'), breit = await js('document.documentElement.scrollWidth');
  if (breit > b) fehler.push(`${name}: Seite ${breit} px breit statt ${b}: ` + await js(`[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>${b + 1}).slice(0,4).map(e=>e.tagName+'#'+e.id+'.'+e.className).join(', ')`));
  await cdp('Emulation.setDeviceMetricsOverride', { width: b, height: h, deviceScaleFactor: 1, mobile: handy });
  const s = await cdp('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { x: 0, y: 0, width: b, height: Math.min(hoehe, 9000), scale: 1 } });
  writeFileSync(`${aus}/${name}.png`, Buffer.from(s.data, 'base64')); console.log(name, b + 'x' + hoehe);
}
console.log(fehler.length ? 'FEHLER\n' + fehler.join('\n') : 'keine Konsolenfehler'); ws.close(); chrome.kill();
