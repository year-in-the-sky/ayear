// Planetenjahr gegen die Kieler SPICE-Daten: node test/planetenjahr.mjs [Jahr]; dazu Zeitbedarf und Plausibilitaet an Grenzorten
import fs from 'node:fs';
import '../../../tools/himmel/web/himmel.js';
const K = '../../../seite/', J = +(process.argv[2] || 2027);
globalThis.window = globalThis; globalThis.document = { createElement: () => ({}), head: { append() {} } };
globalThis.fetch = async u => ({ ok: true, json: async () => JSON.parse(fs.readFileSync(K + u, 'utf8')) });
await import('../jahr.js');
const S = JSON.parse(fs.readFileSync(`${K}${J}/daten/WEB_KIELSTW_${J}.json`)), o = S.ort, T0 = Date.UTC(J, 0, 1);
console.time('Kiel'); const D = await YISJahr.planetenRechnung(J, { lat: o.lat, lon: o.lon, tz: o.tz, h: 0 }, ''); console.timeEnd('Kiel');
const N = { MERKUR: 'MERCURY', VENUS: 'VENUS', MARS: 'MARS', JUPITER: 'JUPITER', SATURN: 'SATURN', URANUS: 'URANUS', NEPTUN: 'NEPTUNE' };
let schlecht = 0;
const vergleich = (name, mein, soll, grenze = 1.5) => {      // mein: ms; soll: Minuten seit Jahresbeginn
  const a = mein.map(t => (t - T0) / 6e4).sort((x, y) => x - y), lo = a[0] - 5, hi = a[a.length - 1] + 5, s = soll.filter(t => t >= lo && t <= hi); let max = 0, fehlt = 0;
  for (const t of s) { const d = Math.min(...a.map(x => Math.abs(x - t))); if (d > 30) fehlt++; else max = Math.max(max, d); }
  const ok = max <= grenze && !fehlt && Math.abs(a.length - s.length) <= 1; if (!ok) schlecht++;
  console.log(ok ? 'ok    ' : 'FEHLER', name.padEnd(22), 'Anzahl', a.length, s.length, 'groesste Abweichung', max.toFixed(2), 'min, fehlend', fehlt);
};
const sammle = f => D.naechte.flatMap((q, n) => f(q).map(y => D.zeit(n, y)));
for (const [k, e] of Object.entries(N)) for (const r of ['auf', 'ab']) vergleich(`${k} ${r}`, sammle(q => q.p[k][r]), S.planeten[e][r]);
['h0', 'hm6', 'hm12', 'hm18'].forEach((h, i) => { vergleich(`SONNE ${h} ab`, sammle(q => q.sonne[i].map(v => v[0])), S.sonne[h].ab, i === 3 ? 4 : 1.5); vergleich(`SONNE ${h} auf`, sammle(q => q.sonne[i].map(v => v[1])), S.sonne[h].auf, i === 3 ? 4 : 1.5); });
vergleich('MOND auf', sammle(q => q.mond.auf), S.mond.auf); vergleich('MOND unter', sammle(q => q.mond.ab), S.mond.unter);
for (const k of ['MARS', 'JUPITER', 'SATURN']) { const ist = D.naechte.reduce((s, q) => s + q.p[k].fenster.reduce((z, [a, b]) => z + b - a, 0), 0) / 60, soll = S.planeten[N[k]].fenster.filter(f => f[1] > 720 && f[1] < D.N * 1440 + 720).reduce((s, f) => s + f[2] - f[1], 0) / 60; console.log('Fenster', k, ist.toFixed(1), 'h, Kiel', soll.toFixed(1), 'h; beste Nacht', D.beste[k].join(), 'Kiel', S.planeten[N[k]].beste.map(b => b[0]).join()); }
for (const [n, lat, lon, tz] of [['Quito', -.18, -78.47, 'America/Guayaquil'], ['Sydney', -33.87, 151.21, 'Australia/Sydney'], ['Tromsoe', 69.65, 18.96, 'Europe/Oslo'], ['Suedpol', -90, 0, 'UTC'], ['Kashgar', 39.47, 75.99, 'Asia/Shanghai'], ['Kiritimati', 1.87, -157.4, 'Pacific/Kiritimati'], ['Lord Howe', -31.55, 159.08, 'Australia/Lord_Howe'], ['Dublin', 53.35, -6.26, 'Europe/Dublin'], ['Kathmandu', 27.7, 85.3, 'Asia/Kathmandu']]) {
  const t = performance.now(), R = await YISJahr.planetenRechnung(J, { lat, lon, tz, h: 0 }, ''), h = v => `${Math.floor(v / 60)}:${String(Math.round(v % 60)).padStart(2, '0')}`;
  console.log(n.padEnd(11), Math.round(performance.now() - t) + ' ms', 'std', R.std, 'som', R.som, 'Ausschnitt', h(R.von), h(R.bis), 'Zeitsprung ok', R.naechte.every(q => q.sonne[0].every(([a, b]) => b > a)), 'beste', Object.entries(R.beste).map(([k, b]) => k.slice(0, 3) + ':' + b.join('/')).join(' '));
}
console.log(schlecht ? `${schlecht} FEHLER` : 'alles ok'); process.exitCode = schlecht ? 1 : 0;
