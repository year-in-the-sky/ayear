// Himmelsjahr in Node: node test/jahr.mjs <Jahr> <lat> <lon> <tz> [Sprache]; Gegenprobe zu Kiel-Daten und Stadtseiten
import fs from 'node:fs';
import '../../../tools/himmel/web/himmel.js';
const K = '../../../seite/', [J, lat, lon, tz, L = 'de'] = process.argv.slice(2);
globalThis.window = globalThis; globalThis.document = { createElement: () => ({}), head: { append() {} } };
globalThis.fetch = async u => ({ ok: true, json: async () => JSON.parse(fs.readFileSync(K + u, 'utf8')) });
await import('../jahr.js'); const T = JSON.parse(fs.readFileSync('texte.json', 'utf8'))[L];
console.time('Dauer'); const r = await YISJahr.termine(+J, { lat: +lat, lon: +lon, tz, h: 0 }, T, L, ''); console.timeEnd('Dauer');
for (const e of r.liste) if (e.rang < 4) console.log(e.rang, e.wann, '|', e.name, '|', e.text);
console.log(r.fin, r.naechste, r.liste.length);
