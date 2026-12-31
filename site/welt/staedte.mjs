// Gerechnete Angaben der Stadtseiten: node staedte.mjs <Jahr> [Pages-Klon] -> staedte_<Jahr>.json
// Naechte und Planeten mit denselben Tabellen wie die Weltseite (JPL DE442), Finsternisse mit astronomy-engine,
// Meteorstroeme aus <Jahr>/daten/ereignisse_kiel_<Jahr>.json (Zeitpunkt, ZHR) und sternkatalog.json (Radiant).
// Alle Uhrzeiten stehen fertig in Ortszeit in der Datei; Texte und Sprachen kommen aus staedte_texte.json.
import '../../tools/himmel/web/himmel.js';
import * as A from 'astronomy-engine';
import fs from 'node:fs';
import * as astro from './src/astro.js';
import { name as ortsname } from './src/orte.js';

const J = +process.argv[2], K = process.argv[3] || '../../../seite', H = globalThis.HimmelAnsicht, { MIN, STD, TAG } = astro;
if (!J) throw new Error('Jahr fehlt');
export const IDS = ['new-york', 'london', 'tokio', 'sydney', 'kapstadt', 'reykjavik', 'madrid', 'mexiko-stadt', 'santiago-de-chile', 'buenos-aires', 'paris', 'montreal'];
const NAMEN = JSON.parse(fs.readFileSync('namen.json', 'utf8'));
const lies = p => JSON.parse(fs.readFileSync(`${K}/${p}`, 'utf8'));
astro.setzeHimmel(H);
for (const j of [J - 1, J, J + 1]) if (fs.existsSync(`${K}/himmel/bahnen_${j}.json`)) astro.setzeBahnen(j, lies(`himmel/bahnen_${j}.json`));
const wo = lies('himmel/weltorte.json'), ORTE = wo.orte || wo, KAT = lies('sternkatalog.json');
const EREIG = lies(`${J}/daten/ereignisse_kiel_${J}.json`).ereignisse;
const rund = (x, n = 0) => +x.toFixed(n), zz = n => String(n).padStart(2, '0');
const datumPlus = (d, n) => new Date(Date.parse(d) + n * TAG).toISOString().slice(0, 10);
const tageIm = m => new Date(Date.UTC(J, m, 0)).getUTCDate();

// helle Sterne fuer „geht nie unter / nie auf / steht im Zenit“ (IAU-Namen, in allen Sprachen gleich)
const STERNE = ['Sirius', 'Canopus', 'Arcturus', 'Rigil Kentaurus', 'Vega', 'Capella', 'Rigel', 'Procyon', 'Achernar', 'Betelgeuse', 'Hadar', 'Altair',
  'Acrux', 'Aldebaran', 'Antares', 'Spica', 'Pollux', 'Fomalhaut', 'Deneb', 'Mimosa', 'Regulus', 'Polaris'];
const stern = new Map();
for (let i = 0; i < KAT.sterne.d.length; i += KAT.sterne.felder.length) {
  const [, dec, , , hip] = KAT.sterne.d.slice(i, i + 5), n = KAT.namen[hip];
  if (hip === 71683) stern.set('Rigil Kentaurus', dec);
  if (n) for (const x of [n[0], n[1]]) if (STERNE.includes(x)) stern.set(x, dec);
}
const fehlt = STERNE.filter(x => !stern.has(x)); if (fehlt.length) throw new Error('Sterne fehlen: ' + fehlt);

function radiant(kurz, ms) {                       // Ort des Radianten am Tag, linear zwischen den Stuetzstellen
  const m = KAT.meteore.find(x => x[0] === kurz); if (!m) return null;
  const p = m[6].filter(x => x[0]), t = x => { let w = Date.parse(`${J}-${x}`); if (w - ms > 183 * TAG) w -= 365 * TAG; if (ms - w > 183 * TAG) w += 365 * TAG; return w; };
  const s = p.map(x => [t(x[0]), x[1], x[2]]).sort((a, b) => a[0] - b[0]);
  if (ms <= s[0][0]) return s[0].slice(1); if (ms >= s[s.length - 1][0]) return s[s.length - 1].slice(1);
  const i = s.findIndex(x => x[0] > ms), [a, b] = [s[i - 1], s[i]], f = (ms - a[0]) / (b[0] - a[0]);
  return [a[1] + f * (((b[1] - a[1] + 540) % 360) - 180), a[2] + f * (b[2] - a[2])];
}

function stadt(id) {
  const o = ORTE.find(x => x.id === id), ort = { lat: o.lat, lon: o.lon, h: o.hoehe || 0, tz: o.tz }, ob = new A.Observer(o.lat, o.lon, o.hoehe || 0);
  const w = t => H.wandzeit(t, o.tz);
  const uhr = t => { const x = w(Math.round(t / MIN) * MIN); return `${zz(x.std)}:${zz(x.min)}`; };
  const tag = t => { const x = w(Math.round(t / MIN) * MIN); return `${x.j}-${zz(x.m)}-${zz(x.t)}`; };
  const punkt = t => ({ d: tag(t), z: uhr(t) });
  const zone = d => { const t = Date.parse(d + 'T12:00Z'), x = w(t); return Math.round((Date.UTC(x.j, x.m - 1, x.t, x.std, x.min) - t) / MIN); };   // Minuten vor UTC
  // --- Naechte
  const naechte = [];
  for (let d = `${J}-01-01`; d.startsWith(J); d = datumPlus(d, 1)) naechte.push(astro.nacht(d, ort));
  const monate = [];
  for (let m = 1; m <= 12; m++) {
    const N = naechte.filter(n => +n.datum.slice(5, 7) === m), n = N[14], u = n.unterHorizont, dk = n.astronomisch;
    const hoch = Math.max(...Array.from({ length: 145 }, (_, i) => astro.azalt('SONNE', n.a - 12 * STD + i * 10 * MIN, ort)[1]));
    const vor = astro.nacht(datumPlus(n.datum, -1), ort).unterHorizont, auf = vor[vor.length - 1], unter = u[0];
    monate.push({ m, datum: n.datum, aufgang: auf ? uhr(auf[1]) : null, untergang: unter ? uhr(unter[0]) : null,
      dunkelAb: dk.length ? uhr(dk[0][0]) : null, dunkelBis: dk.length ? uhr(dk[dk.length - 1][1]) : null,
      dunkelStd: rund(astro.dauer(dk) / STD, 1), taglaenge: auf && unter ? Math.round((unter[0] - auf[1]) / MIN) : null, mittag: rund(hoch),
      monatDunkel: rund(N.reduce((s, x) => s + astro.dauer(x.astronomisch), 0) / STD), monatOhneMond: rund(N.reduce((s, x) => s + astro.dauer(astro.ohne(x.astronomisch, x.mond)), 0) / STD),
      planeten: Object.fromEntries(astro.planeten(n).filter(p => !p.schwach).map(p => [p.name, p.sichtbar
        ? { von: uhr(p.fenster[0][0]), bis: uhr(p.fenster[p.fenster.length - 1][1]), hoch: rund(p.best.alt), mag: rund(p.mag, 1) } : null])) });
  }
  // Zeitraum ohne astronomische Dunkelheit (ein zusammenhaengender Abschnitt; auf der Suedhalbkugel hier keiner)
  const ohne = naechte.filter(n => !n.astronomisch.length).map(n => n.datum), ohneNautisch = naechte.filter(n => !n.nautisch.length).map(n => n.datum);
  // --- Sonne im Zenit (nur zwischen den Wendekreisen): Tage, an denen die Mittagshoehe ihr Maximum durchlaeuft
  const zenit = [];
  if (Math.abs(o.lat) < 23.4) {
    const dek = d => astro.geo('SONNE', Date.parse(d + 'T12:00Z') - o.lon / 15 * STD).dec;
    for (let d = `${J}-01-02`; d.startsWith(J); d = datumPlus(d, 1)) { const a = dek(datumPlus(d, -1)) - o.lat, b = dek(d) - o.lat; if (a * b <= 0) zenit.push(Math.abs(a) < Math.abs(b) ? datumPlus(d, -1) : d); }
  }
  // --- Finsternisse
  const sofi = []; let e = A.SearchLocalSolarEclipse(new Date(Date.UTC(J, 0, 1)), ob);
  while (sofi.length < 4 && e.peak.time.date.getUTCFullYear() <= J + 9) {
    const p = x => x && { ...punkt(+x.time.date), h: rund(x.altitude), oben: x.altitude > 0 };
    if (Math.max(e.partial_begin.altitude, e.peak.altitude, e.partial_end.altitude) > 0)
      sofi.push({ art: e.kind, bedeckt: rund(e.obscuration * 100), beginn: p(e.partial_begin), max: p(e.peak), ende: p(e.partial_end),
        ...(e.total_begin ? { zentralVon: p(e.total_begin), zentralSek: Math.round((e.total_end.time.date - e.total_begin.time.date) / 1000) } : {}) });
    e = A.NextLocalSolarEclipse(e.peak.time, ob);
  }
  const mofi = []; let l = A.SearchLunarEclipse(new Date(Date.UTC(J, 0, 1)));
  while (mofi.length < 4 && l.peak.date.getUTCFullYear() <= J + 9) {
    if (l.kind !== 'penumbral') {
      const mh = t => { const q = A.Equator('Moon', new Date(t), ob, true, true); return A.Horizon(new Date(t), ob, q.ra, q.dec, 'normal').altitude; };
      const m = +l.peak.date, p = t => ({ ...punkt(t), h: rund(mh(t)), oben: mh(t) > 0 }), b = m - l.sd_partial * MIN, z = m + l.sd_partial * MIN;
      let da = false; for (let t = b; t <= z; t += 5 * MIN) if (mh(t) > 0) da = true;
      if (da) mofi.push({ art: l.kind, bedeckt: rund(l.obscuration * 100), beginn: p(b), max: p(m), ende: p(z), ...(l.sd_total ? { totalVon: p(m - l.sd_total * MIN), totalBis: p(m + l.sd_total * MIN) } : {}) });
    }
    l = A.NextLunarEclipse(l.peak);
  }
  // --- Meteorstroeme: die Nacht am Ort, deren Dunkelheit dem Maximum am naechsten liegt
  const meteore = [];
  for (const x of EREIG.filter(q => q.typ === 'met' && q.art === 'maximum' && q.zhr >= 15)) {
    const t0 = Date.parse(x.utc), [ra, dec] = radiant(x.objekt, t0), d0 = tag(t0); let best = null;
    for (const d of [datumPlus(d0, -1), d0]) {
      const n = astro.nacht(d, ort); if (!n.nautisch.length) continue;
      const ab = Math.min(...n.nautisch.map(([a, b]) => t0 >= a && t0 <= b ? 0 : Math.min(Math.abs(a - t0), Math.abs(b - t0))));
      if (!best || ab < best.ab) best = { ab, n };
    }
    const m = { name: x.objekt, de: x.name_de, en: x.name_en, zhr: x.zhr, max: punkt(t0) };
    if (best) {
      const hoehe = t => { const lst = (H.rechne.gast(t / TAG + 2440587.5) + o.lon - ra) * Math.PI / 180, p = o.lat * Math.PI / 180, q = dec * Math.PI / 180;
        return Math.asin(Math.sin(p) * Math.sin(q) + Math.cos(p) * Math.cos(q) * Math.cos(lst)) * 180 / Math.PI; };
      let hoch = null; for (const [a, b] of best.n.nautisch) for (let t = a; t <= b; t += 5 * MIN) { const h = hoehe(t); if (!hoch || h > hoch.h) hoch = { h, t }; }
      Object.assign(m, { nacht: best.n.datum, hoch: rund(hoch.h), um: uhr(hoch.t), rate: hoch.h > 0 ? Math.round(x.zhr * Math.sin(hoch.h * Math.PI / 180)) : 0,
        mondlicht: rund(best.n.licht.licht * 100), mondDa: astro.azalt('MOND', hoch.t, ort)[1] > 0 });
    }
    meteore.push(m);
  }
  const nie = [], immer = [], oben = [];
  for (const n of STERNE) { const d = stern.get(n), unten = -90 + Math.abs(o.lat + d), kulm = 90 - Math.abs(o.lat - d);
    if (unten > 1) immer.push(n); else if (kulm < 0) nie.push(n); if (kulm > 83) oben.push(n); }
  return { id, lat: o.lat, lon: o.lon, hoehe: o.hoehe, tz: o.tz, land: o.land, namen: { en: o.name_en, es: ortsname(o, 'es', NAMEN.es), fr: ortsname(o, 'fr', NAMEN.fr) },
    utc: [zone(`${J}-01-15`), zone(`${J}-07-15`)], pol: rund(Math.abs(o.lat)), monate, ohneDunkel: ohne.length ? [ohne[0], ohne[ohne.length - 1], ohne.length] : null,
    ohneNautisch: ohneNautisch.length ? [ohneNautisch[0], ohneNautisch[ohneNautisch.length - 1], ohneNautisch.length] : null,
    zenit, sofi, mofi, meteore, sterne: { immer, nie, oben } };
}
const aus = { jahr: J, quelle: 'JPL DE442, astronomy-engine, IMO', staedte: IDS.map(stadt) };
fs.writeFileSync(`staedte_${J}.json`, JSON.stringify(aus, null, 1) + '\n');
console.log(`staedte_${J}.json: ${aus.staedte.length} Staedte`);
