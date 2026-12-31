// Beobachtungswetter fuer beliebige Orte: Open-Meteo direkt aus dem Browser (erst nach Zustimmung, siehe app.js).
// Formeln wie tools/sat/wetter.py; dort stehen die Begruendungen. Bei Aenderungen beide Stellen anpassen.
import { azalt, abendDatum, mittag, STD, MIN } from './astro.js';
const TAG = 86400e3, STUFEN = [850, 700, 500, 300, 250, 200], G = 9.81;
const GRENZEN = [['cloud_cover', 0, 100], ['relative_humidity', 0, 100], ['wind_speed', 0, 200], ['wind_gusts', 0, 200],
  ['wind_direction', 0, 360], ['temperature', -100, 60], ['dew_point', -100, 60], ['precipitation', 0, 500], ['geopotential_height', -1000, 40000], ['visibility', 0, 1e6],
  ['aerosol_optical_depth', 0, 10]];
const speicher = new Map();                        // nur im Arbeitsspeicher, 1 Stunde

export const raster = x => Math.round(x * 10) / 10;
async function hol(url, werte) {
  const ab = new AbortController(), uhr = setTimeout(() => ab.abort(), 10e3);
  try {
    const r = await fetch(url + '?' + new URLSearchParams(werte).toString().replace(/%2C/g, ','), { signal: ab.signal, credentials: 'omit', referrerPolicy: 'no-referrer' });
    const d = await r.json();
    if (!r.ok || d.error) throw new Error(d.reason || r.status);
    return d;
  } finally { clearTimeout(uhr); }
}
export async function abruf(ort) {
  const k = raster(ort.lat) + ',' + raster(ort.lon), alt = speicher.get(k);
  if (alt && Date.now() - alt.zeit < STD) return alt;
  const lage = { latitude: raster(ort.lat), longitude: raster(ort.lon), timezone: 'UTC', forecast_days: 6, past_days: 1 };
  const felder = ['cloud_cover_low', 'cloud_cover_mid', 'cloud_cover_high', 'relative_humidity_2m', 'wind_speed_10m', 'wind_gusts_10m', 'temperature_2m', 'dew_point_2m', 'precipitation'];
  for (const p of STUFEN) felder.push(`wind_speed_${p}hPa`, `wind_direction_${p}hPa`, `temperature_${p}hPa`, `geopotential_height_${p}hPa`);
  const [icon, mix, cams] = await Promise.all([
    hol('https://api.open-meteo.com/v1/dwd-icon', { ...lage, hourly: felder.join(','), wind_speed_unit: 'ms' }),
    hol('https://api.open-meteo.com/v1/forecast', { ...lage, hourly: 'visibility' }).catch(() => null),
    hol('https://air-quality-api.open-meteo.com/v1/air-quality', { ...lage, hourly: 'aerosol_optical_depth' }).catch(() => null)]);
  const e = { zeit: Date.now(), icon, mix, cams };
  speicher.set(k, e);
  return e;
}

export function reihe(d, feld) {                   // Map ms -> Wert, ohne fehlende und unplausible
  const m = new Map(), h = d && d.hourly;
  if (!h || !h[feld]) return m;
  const g = GRENZEN.find(x => feld.startsWith(x[0])) || ['', -Infinity, Infinity];
  h.time.forEach((t, i) => { const v = h[feld][i]; if (typeof v === 'number' && v >= g[1] && v <= g[2]) m.set(Date.parse(t + 'Z'), v); });
  return m;
}
function mitte(r, t) {
  const a = r.get(t), b = r.get(t + STD);
  return a === undefined ? (b === undefined ? null : b) : b === undefined ? a : (a + b) / 2;
}
const rund = x => { const f = Math.floor(x), r = x - f; return r === 0.5 ? (f % 2 ? f + 1 : f) : Math.round(x); };   // wie Python round()
const klemm = x => Math.max(1, Math.min(5, rund(x)));
export const bedeckung = (t, m, h) => 100 * (1 - (1 - t / 100) * (1 - m / 100) * (1 - 0.7 * h / 100));
export const klasse = b => b <= 25 ? 'klar' : b <= 60 ? 'teils' : 'zu';
export function transparenz(aod, rf, sicht) {
  let t = aod === null ? 4 : aod <= 0.08 ? 5 : aod <= 0.15 ? 4 : aod <= 0.25 ? 3 : aod <= 0.40 ? 2 : 1;
  if (rf !== null) t -= rf >= 95 ? 2 : rf >= 85 ? 1 : 0;
  if (sicht !== null) t = Math.min(t, sicht < 4 ? 1 : sicht < 10 ? 2 : sicht < 20 ? 3 : 5);
  return klemm(t);
}
export function seeing(st, wind, boeen) {           // st: [p, z, T, v, Richtung] von unten nach oben
  if (st.length < 3) return null;
  const jet = Math.max(0, ...st.filter(s => s[0] <= 300).map(s => s[3]));
  let turb = 0;
  const uv = s => { const r = s[4] * Math.PI / 180; return [-s[3] * Math.sin(r), -s[3] * Math.cos(r)]; };
  for (let i = 0; i + 1 < st.length; i++) {
    const a = st[i], b = st[i + 1], dz = b[1] - a[1];
    if (dz <= 50) continue;
    const [ua, va] = uv(a), [ub, vb] = uv(b), s2 = ((ub - ua) ** 2 + (vb - va) ** 2) / dz ** 2;
    const ta = (a[2] + 273.15) * (1000 / a[0]) ** 0.2857, tb = (b[2] + 273.15) * (1000 / b[0]) ** 0.2857;
    const ri = s2 > 1e-10 ? G / ((ta + tb) / 2) * (tb - ta) / dz / s2 : 99;
    turb += ri < 0.25 ? 1 : ri < 1 ? 0.5 : 0;
  }
  let boden = wind === null ? 0 : wind >= 8 ? 1 : wind >= 5 ? 0.5 : 0;
  if (boeen !== null && boeen >= 14) boden = Math.max(boden, 1);
  return klemm(5 - Math.max(0, Math.min(2.5, (jet - 15) / 14)) - Math.min(2, turb) - boden);
}
function laeufe(f) {
  const aus = []; let a = null;
  [...f, false].forEach((x, i) => { if (x && a === null) a = i; if (!x && a !== null) { aus.push([a, i]); a = null; } });
  return aus;
}
const laengster = l => l.reduce((m, x) => !m || x[1] - x[0] > m[1] - m[0] ? x : m, null);

/** Ampel einer Nacht: {ampel, art, von, bis, zusatz}; art ist ein Schluessel fuer den Satz in texte.js */
export function bewerte(st) {
  const fen = st.map((s, i) => s.fenster && s.w ? i : -1).filter(i => i >= 0);
  if (!fen.length) return { ampel: 'rot', art: 'leer' };
  const ok = s => s.fenster && s.w, n = fen.length;
  const beste = laengster(laeufe(st.map(s => !!(ok(s) && s.himmel === 'klar' && s.tr >= 3))));
  const lang = beste ? beste[1] - beste[0] : 0;
  const mittel = (f, [a, b]) => { const w = st.slice(a, b).map(s => s[f]).filter(x => x !== null); return w.length ? w.reduce((x, y) => x + y) / w.length : null; };
  const zeit = ([a, b]) => ({ beste: [a, b], von: st[a].t, bis: st[b - 1].t + STD });
  if (beste && (lang >= 3 || lang >= Math.max(2, Math.floor(n / 2)))) {
    const [a, b] = beste, tr = mittel('tr', beste), se = mittel('s', beste), vorn = a <= fen[0], hinten = b >= fen[n - 1] + 1;
    return { ampel: 'gruen', art: vorn && hinten ? 'ganz' : vorn ? 'bis' : hinten ? 'ab' : 'von_bis', ...zeit(beste),
      zusatz: tr !== null && tr < 3.5 ? 'dunst' : se !== null && se < 2.5 ? 'unruhig' : null };
  }
  if (fen.filter(i => st[i].sicht !== null && st[i].sicht < 1).length >= Math.max(2, Math.floor(n / 2))) return { ampel: 'rot', art: 'nebel' };
  if (beste) return { ampel: 'gelb', art: 'luecke', ...zeit(beste) };
  const kl = laengster(laeufe(st.map(s => !!(ok(s) && s.himmel === 'klar'))));
  if (kl && kl[1] - kl[0] >= 2) return { ampel: 'gelb', art: 'dunst', ...zeit(kl) };
  const br = st.map(s => !!(ok(s) && s.himmel !== 'zu'));
  if (br.filter(Boolean).length >= 3) return { ampel: 'gelb', art: 'teils', ...zeit(laengster(laeufe(br))) };
  return { ampel: 'rot', art: 'zu' };
}

/** Naechte ab jetzt. vonStd/anzahl nur fuer den Vergleich mit wetter.py (16 Uhr, 16 Stunden) */
export function rechne(d, ort, jetzt, naechte = 4, vonStd = 0, anzahl = 24) {
  const r = {}, aus = [];
  for (const f in d.icon.hourly) if (f !== 'time') r[f] = reihe(d.icon, f);
  const sicht = reihe(d.mix, 'visibility'), aod = reihe(d.cams, 'aerosol_optical_depth');
  const erstes = abendDatum(jetzt, ort);
  for (let k = 0; k < naechte; k++) {
    // volle UTC-Stunden ab dem Ortsmittag (Zonen mit halben Stunden: naechste volle davor)
    const a = Math.floor((mittag(erstes, ort, k) + vonStd * STD) / STD) * STD, st = [];
    const hoehen = Array.from({ length: anzahl }, (_, i) => azalt('SONNE', a + i * STD + 30 * MIN, ort)[1]);
    const grenze = Math.min(...hoehen) < -12 ? -12 : -8;
    let da = 0;
    hoehen.forEach((hs, i) => {
      const t = a + i * STD, w = ['low', 'mid', 'high'].map(s => mitte(r['cloud_cover_' + s] || new Map(), t)), ok = w.every(x => x !== null);
      if (ok) da++;
      const g = f => mitte(r[f] || new Map(), t), rf = g('relative_humidity_2m'), v = mitte(sicht, t);
      const stufen = [];
      for (const p of STUFEN) {
        const x = [g(`geopotential_height_${p}hPa`), g(`temperature_${p}hPa`), g(`wind_speed_${p}hPa`)], ri = (r[`wind_direction_${p}hPa`] || new Map()).get(t);
        if (x.every(y => y !== null) && ri !== undefined) stufen.push([p, ...x, ri]);
      }
      const b = ok ? bedeckung(...w) : null, wind = g('wind_speed_10m');
      st.push({ t, w: ok ? w : null, b, himmel: b === null ? null : klasse(b), s: seeing(stufen, wind, g('wind_gusts_10m')),
        tr: transparenz(mitte(aod, t), rf, v === null ? null : v / 1000), rf, sicht: v === null ? null : v / 1000, wind, temp: g('temperature_2m'), tau: g('dew_point_2m'), regen: g('precipitation'),
        sonne: hs, fenster: hs < grenze });
    });
    if (da < anzahl * 0.75) break;
    const e = bewerte(st), gew = e.beste ? st.slice(...e.beste) : st.filter(s => s.fenster);
    const med = f => { const w = gew.map(s => s[f]).filter(x => x !== null).sort((x, y) => x - y); return w.length ? w[Math.floor(w.length / 2)] : null; };
    aus.push({ a, datum: new Date(Date.parse(erstes) + k * TAG).toISOString().slice(0, 10), grenze, stunden: st, ...e, seeing: med('s'), transparenz: med('tr'), unsicher: a - jetzt > 54 * STD });
  }
  return aus;
}
