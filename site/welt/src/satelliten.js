// Sichtbare Ueberfluege heller Satelliten an einem beliebigen Ort: SGP4 (satellite.js) mit den OMM-Bahnelementen aus
// /sat/bahnen.json. Kriterien wie tools/sat/sat.py: Satellit im Sonnenlicht, Sonne unter -6 Grad, Hoehe ab 10 Grad.
import { json2satrec } from '../node_modules/satellite.js/dist/io.js';
import { propagate, gstime } from '../node_modules/satellite.js/dist/propagation.js';
import { sonneVektor, azalt, schnitt } from './astro.js';
const D2R = Math.PI / 180, R2D = 180 / Math.PI;
const A = 6378.137, F = 1 / 298.257223563, E2 = F * (2 - F), R_SCHATTEN = 6378.1366;
export const MIN_HOEHE = 10, MAX_ALTER_TAGE = 10, WARN_ALTER_TAGE = 3;

export function lade(d, jetzt) {                   // bahnen.json -> Satelliten mit Satrec; zu alte fallen weg
  const aus = [];
  for (const s of d.satelliten || []) {
    try {
      const ep = Date.parse(s.epoche), alter = (jetzt - ep) / 864e5;
      if (!(Math.abs(alter) <= MAX_ALTER_TAGE)) continue;
      const rec = json2satrec(s.omm);
      if (rec.error) continue;
      aus.push({ name: s.name, norad: s.norad, mag: s.std_mag, spanne: s.spanne, epoche: ep, alter, rec });
    } catch (e) { /* einzelner Satellit unbrauchbar */ }
  }
  return aus;
}
export function beobachter(ort) {
  const p = ort.lat * D2R, l = ort.lon * D2R, h = (ort.h || 0) / 1000, n = A / Math.sqrt(1 - E2 * Math.sin(p) ** 2);
  return { r: [(n + h) * Math.cos(p) * Math.cos(l), (n + h) * Math.cos(p) * Math.sin(l), (n * (1 - E2) + h) * Math.sin(p)],
    o: [-Math.sin(l), Math.cos(l), 0], n: [-Math.sin(p) * Math.cos(l), -Math.sin(p) * Math.sin(l), Math.cos(p)],
    z: [Math.cos(p) * Math.cos(l), Math.cos(p) * Math.sin(l), Math.sin(p)] };
}
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const dreh = (v, g) => [v[0] * Math.cos(g) + v[1] * Math.sin(g), -v[0] * Math.sin(g) + v[1] * Math.cos(g), v[2]];

function teme(rec, ms) {
  const p = propagate(rec, new Date(ms));
  return p && p.position && isFinite(p.position.x) ? [p.position.x, p.position.y, p.position.z] : null;
}
/** geografischer Punkt unter dem Satelliten */
export function unterPunkt(rec, ms) {
  const r = teme(rec, ms);
  if (!r) return null;
  const e = dreh(r, gstime(new Date(ms))), q = Math.hypot(e[0], e[1]);
  let lat = Math.atan2(e[2], q);
  for (let i = 0; i < 3; i++) { const n = A / Math.sqrt(1 - E2 * Math.sin(lat) ** 2); lat = Math.atan2(e[2] + E2 * n * Math.sin(lat), q); }
  const n = A / Math.sqrt(1 - E2 * Math.sin(lat) ** 2), h = Math.abs(lat) < 1.3 ? q / Math.cos(lat) - n : e[2] / Math.sin(lat) - n * (1 - E2);     // Hoehe ueber dem WGS84-Ellipsoid
  return { lat: lat * R2D, lon: Math.atan2(e[1], e[0]) * R2D, h };
}
export function ort(rec, ms, B) {                  // {alt, az, d (km), r (TEME)}
  const r = teme(rec, ms);
  if (!r) return null;
  const e = dreh(r, gstime(new Date(ms))), v = [e[0] - B.r[0], e[1] - B.r[1], e[2] - B.r[2]], d = Math.hypot(...v);
  return { alt: Math.asin(dot(v, B.z) / d) * R2D, az: (Math.atan2(dot(v, B.o), dot(v, B.n)) * R2D + 360) % 360, d, r };
}
export function imLicht(r, s) {                    // Zylinderschatten der Erdkugel, Sonne als Punkt (wie sat.py)
  const u = [s[0] - r[0], s[1] - r[1], s[2] - r[2]], l = Math.hypot(...u), d = u.map(x => x / l), t = -dot(r, d);
  return !(t > 0 && Math.hypot(r[0] + t * d[0], r[1] + t * d[1], r[2] + t * d[2]) < R_SCHATTEN);
}
function helligkeit(std, km, phase) {              // diffuse Kugel; std gilt fuer 1000 km, halb beleuchtet
  const f = Math.sin(phase) + (Math.PI - phase) * Math.cos(phase);
  return f > 1e-6 ? std + 5 * Math.log10(km / 1000) - 2.5 * Math.log10(f) : NaN;
}

/** Ueberfluege eines Satelliten in den Zeitabschnitten iv (dort steht die Sonne unter -6 Grad) */
export function ueberfluege(s, ortG, iv) {
  const B = beobachter(ortG), aus = [];
  for (const [ta, tb] of iv) {
    let von = null;
    for (let t = ta; t <= tb + 30e3; t += 30e3) {
      const p = t <= tb ? ort(s.rec, t, B) : null, oben = !!p && p.alt > MIN_HOEHE - 3;
      if (oben && von === null) von = t;
      if (!oben && von !== null) {
        const e = fein(s, ortG, B, Math.max(ta, von - 30e3), Math.min(tb, t));
        if (e) aus.push(e);
        von = null;
      }
    }
  }
  return aus;
}
function fein(s, ortG, B, a, b) {
  let sonne = sonneVektor((a + b) / 2), p = [], licht = null, mag = Infinity, best = null, vorher = null, davor = null, danach = null;
  const beob = t => { const g = -gstime(new Date(t)); return dreh(B.r, g); };
  for (let t = a; t <= b; t += 2e3) {
    const q = ort(s.rec, t, B);
    if (!q) return null;
    const l = imLicht(q.r, sonne), hoch = q.alt >= MIN_HOEHE;
    if (hoch && l) {
      const o = beob(t), zs = [0, 1, 2].map(i => sonne[i] - q.r[i]), zo = [0, 1, 2].map(i => o[i] - q.r[i]);
      const ph = Math.acos(Math.max(-1, Math.min(1, dot(zs, zo) / Math.hypot(...zs) / Math.hypot(...zo))));
      const m = helligkeit(s.mag, q.d, ph);
      if (m < mag) mag = m;
      if (!p.length) davor = vorher;
      p.push({ t, az: q.az, alt: q.alt }); danach = null;
      if (!best || q.alt > best.alt) best = { t, az: q.az, alt: q.alt, km: q.d };
    } else if (p.length && !danach) danach = { hoch, l };
    vorher = { hoch, l };
  }
  if (!best || !isFinite(mag) || p.length < 5) return null;
  return { name: s.name, norad: s.norad, mag, spanne: s.spanne, epoche: s.epoche, beginn: p[0], max: best, ende: p[p.length - 1],
    schatten: danach && danach.hoch && !danach.l ? 'ein' : davor && davor.hoch && !davor.l ? 'aus' : null };
}
/** alle Satelliten der Nacht n; gibt zwischendurch die Bedienung frei */
export async function nachtUeberfluege(sats, n, abbruch) {
  const aus = [];
  for (const s of sats) {
    aus.push(...ueberfluege(s, n.ort, n.buergerlich));
    await new Promise(r => setTimeout(r));
    if (abbruch && abbruch()) return null;
  }
  return aus.sort((x, y) => x.beginn.t - y.beginn.t);
}
