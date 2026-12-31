// Vergleich mit unabhaengigen Rechnungen: node test/vergleich.mjs
//  Sonne/Mond/Planeten gegen astronomy-engine (VSOP87/NOVAS), Satelliten gegen /sat/ (tools/sat/sat.py, SPICE)
import '../../../tools/himmel/web/himmel.js';
import * as A from 'astronomy-engine';
import fs from 'node:fs';
import * as astro from '../src/astro.js';
import * as sat from '../src/satelliten.js';
const K = process.argv[2] || '../../../seite';
astro.setzeHimmel(globalThis.HimmelAnsicht);
for (const j of [2026, 2027]) astro.setzeBahnen(j, JSON.parse(fs.readFileSync(`${K}/himmel/bahnen_${j}.json`)));
const ORTE = { Kiel: [54.3333, 10.1803, 20, 'Europe/Berlin'], Tokio: [35.6895, 139.6917, 44, 'Asia/Tokyo'], Sydney: [-33.8678, 151.2073, 58, 'Australia/Sydney'],
  Reykjavik: [64.1355, -21.8954, 37, 'Atlantic/Reykjavik'], Quito: [-0.2299, -78.525, 2850, 'America/Guayaquil'], Suedpol: [-89.99, 0, 2835, 'UTC'],
  Datumsgrenze: [-16.8, 179.98, 5, 'Pacific/Fiji'], Tromsoe: [69.6489, 18.9551, 10, 'Europe/Oslo'], Kaschgar: [39.47, 75.99, 1289, 'Asia/Shanghai'] };
const NAMEN = { SONNE: 'Sun', MOND: 'Moon', MERKUR: 'Mercury', VENUS: 'Venus', MARS: 'Mars', JUPITER: 'Jupiter', SATURN: 'Saturn', URANUS: 'Uranus', NEPTUN: 'Neptune' };
const t0 = Date.UTC(2026, 11, 31, 18), hhmm = t => t ? new Date(t).toISOString().slice(5, 16) : '-';
let schlimm = {}, magm = {};
for (const [n, [lat, lon, h, tz]] of Object.entries(ORTE)) {
  const o = { lat, lon, h, tz }, ob = new A.Observer(lat, lon, h);
  let mx = 0;
  for (let k = 0; k < 200; k++) { const t = t0 + k * 43.7 * 3600e3;
    for (const [a, b] of Object.entries(NAMEN)) {
      const [az, alt] = astro.azalt(a, t, o), e = A.Equator(b, new Date(t), ob, true, true), hz = A.Horizon(new Date(t), ob, e.ra, e.dec);
      const d = Math.hypot(alt - hz.altitude, ((az - hz.azimuth + 540) % 360 - 180) * Math.cos(alt * Math.PI / 180)) * 60;
      mx = Math.max(mx, d); schlimm[a] = Math.max(schlimm[a] || 0, d);
      if (b !== 'Sun' && b !== 'Moon') magm[a] = Math.max(magm[a] || 0, Math.abs(astro.geo(a, t).mag - A.Illumination(b, new Date(t)).mag));
    } }
  const N = astro.nacht(astro.abendDatum(t0, o), o);
  const su = A.SearchRiseSet('Sun', ob, -1, new Date(N.a), 1), sa = A.SearchAltitude('Sun', ob, -1, new Date(N.a), 1, -18);
  console.log(n.padEnd(13), 'max', mx.toFixed(2) + "'", N.datum, N.art, 'Untergang', hhmm(N.unterHorizont[0]?.[0]), hhmm(su?.date), 'dunkel ab', hhmm(N.astronomisch[0]?.[0]), hhmm(sa?.date),
    'Mondlicht', N.licht.licht.toFixed(3), A.Illumination('Moon', new Date(N.tief)).phase_fraction.toFixed(3));
}
console.log('Abweichung je Koerper (Bogenminuten)', Object.fromEntries(Object.entries(schlimm).map(([k, v]) => [k, +v.toFixed(2)])), 'mag', Object.fromEntries(Object.entries(magm).map(([k, v]) => [k, +v.toFixed(2)])));
const REF = '../../../referenz/', hol = u => JSON.parse(fs.readFileSync(REF + u));     // per curl von /sat/ geholt
const bahn = hol('bahnen.json'), konf = { kiel: '', reykjavik: 'reykjavik/', calgary: 'calgary/' };
for (const [id, pf] of Object.entries(konf)) {
  const d = hol(`sat_${id}.json`), oo = d.ort, o = { lat: oo.lat, lon: oo.lon, h: oo.hoehe ?? oo.h ?? { kiel: 20, reykjavik: 37, calgary: 1045 }[id], tz: oo.tz };
  const erz = Date.parse(d.stand), S = sat.lade(bahn, erz), t1 = performance.now();
  const mein = [];
  for (let k = 0; k < 5; k++) { const N = astro.nacht(new Date(erz + k * 864e5).toISOString().slice(0, 10), o); for (const s of S) mein.push(...sat.ueberfluege(s, o, N.buergerlich)); }
  const ms = performance.now() - t1, a = erz + 6 * 3600e3, b = erz + 4 * 864e5;
  const ref = d.ereignisse.filter(e => e.art === 'ueberflug' && Date.parse(e.zeiten.max) > a && Date.parse(e.zeiten.max) < b);
  let fehlt = 0, dt = 0, dh = 0, dm = 0, dda = 0;
  for (const e of ref) { const m = mein.find(x => x.norad === e.sat.norad && Math.abs(x.max.t - Date.parse(e.zeiten.max)) < 60e3);
    if (!m) { fehlt++; console.log('fehlt', e.sat.name, e.zeiten, e.max, e.mag); continue; }
    dt = Math.max(dt, Math.abs(m.beginn.t - Date.parse(e.zeiten.beginn)) / 1e3, Math.abs(m.ende.t - Date.parse(e.zeiten.ende)) / 1e3);
    dh = Math.max(dh, Math.abs(m.max.alt - e.max.hoehe)); dda = Math.max(dda, Math.abs((m.max.az - e.max.azimut + 540) % 360 - 180) * Math.cos(m.max.alt * Math.PI / 180)); dm = Math.max(dm, Math.abs(m.mag - e.mag)); }
  const zuviel = mein.filter(m => m.max.t > a && m.max.t < b && !ref.some(e => m.norad === e.sat.norad && Math.abs(m.max.t - Date.parse(e.zeiten.max)) < 60e3));
  console.log(id, 'Referenz', ref.length, 'fehlt', fehlt, 'zusaetzlich', zuviel.length, zuviel.slice(0, 4).map(x => `${x.name} ${x.mag.toFixed(1)} ${x.max.alt.toFixed(0)}° ${((x.ende.t - x.beginn.t) / 1e3)}s`), 'max. Abw.: Zeit', dt.toFixed(1), 's, Hoehe', dh.toFixed(2), '°, Azimut', dda.toFixed(2), '°, mag', dm.toFixed(2), '|', ms.toFixed(0), 'ms');
}
