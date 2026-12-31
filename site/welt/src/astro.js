// Sonne, Mond, Planeten und die Nacht an einem beliebigen Ort. Grundlage sind die SPICE-Bahntabellen
// /himmel/bahnen_<J>.json und die Routinen aus himmelansicht.js (HimmelAnsicht.rechne).
const D2R = Math.PI / 180, R2D = 180 / Math.PI;
export const MIN = 60e3, STD = 3600e3, TAG = 86400e3;
export const PLANETEN = ['MERKUR', 'VENUS', 'MARS', 'JUPITER', 'SATURN', 'URANUS', 'NEPTUN'];
const bahnen = {};
let H = null;                                     // HimmelAnsicht

export function setzeHimmel(h) { H = h; }
export function setzeBahnen(jahr, d) { bahnen[jahr] = d; }
export const hatJahr = j => !!bahnen[j];
export const jahr = ms => new Date(ms).getUTCFullYear();

/** geozentrisch scheinbar, Aequinoktium des Datums: {ra, dec, d (km), mag} */
export function geo(name, ms) {
  const jd = H.rechne.jdAusMs(ms), j = jahr(ms);
  for (const k of [j, j - 1, j + 1]) {             // Tabellen reichen ein paar Tage ueber das Jahr hinaus
    const e = bahnen[k] && bahnen[k].koerper[name], p = e && H.rechne.stelle(e, jd);
    if (p) return p;
  }
  return null;
}
/** [Azimut, Hoehe] in Grad, topozentrisch, ohne Refraktion */
export function azalt(name, ms, ort) {
  const p = geo(name, ms);
  if (!p) return [NaN, NaN];
  const lst = H.rechne.gast(H.rechne.jdAusMs(ms)) + ort.lon, t = H.rechne.topo(p, ort, lst);
  return H.rechne.azalt(t.ra, t.dec, lst, ort.lat);
}
export const refraktion = h => H.rechne.refraktion(h);

const einheit = p => [Math.cos(p.dec * D2R) * Math.cos(p.ra * D2R), Math.cos(p.dec * D2R) * Math.sin(p.ra * D2R), Math.sin(p.dec * D2R)];
/** Ortsvektor der Sonne in km (Aequatorsystem des Datums) */
export function sonneVektor(ms) { const p = geo('SONNE', ms); return einheit(p).map(x => x * p.d); }

/** beleuchteter Anteil des Monds und ob er zunimmt */
export function mondlicht(ms) {
  const k = t => {
    const s = geo('SONNE', t), m = geo('MOND', t);
    if (!s || !m) return NaN;
    const a = einheit(s), b = einheit(m), c = a[0] * b[0] + a[1] * b[1] + a[2] * b[2], el = Math.acos(c);
    return (1 + Math.cos(Math.atan2(s.d * Math.sin(el), m.d - s.d * c))) / 2;
  };
  const x = k(ms);
  return { licht: x, zunehmend: k(ms + STD) > x };
}

/** Uebergaenge einer Funktion f(ms) durch 0 und die Intervalle mit f < 0 (unter = true) bzw. f > 0 */
export function intervalle(f, a, b, unter, schritt = 5 * MIN) {
  const aus = [], innen = v => unter ? v < 0 : v > 0;
  let t = a, v = f(a), von = innen(v) ? a : null;
  while (t < b) {
    const tn = Math.min(b, t + schritt), vn = f(tn);
    if (innen(v) !== innen(vn)) {
      let lo = t, hi = tn;
      for (let i = 0; i < 14; i++) { const m = (lo + hi) / 2; if (innen(f(m)) === innen(v)) lo = m; else hi = m; }
      if (von === null) von = hi; else { aus.push([von, lo]); von = null; }
    }
    t = tn; v = vn;
  }
  if (von !== null) aus.push([von, b]);
  return aus;
}

/** Datum (YYYY-MM-DD) des Abends der laufenden oder naechsten Nacht am Ort */
export function abendDatum(ms, ort) {
  const w = H.wandzeit(ms, ort.tz), z = n => String(n).padStart(2, '0');
  let d = Date.UTC(w.j, w.m - 1, w.t);
  if (w.std < 12 && azalt('SONNE', ms, ort)[1] < -0.833) d -= TAG;     // vor Sonnenaufgang: noch die Nacht von gestern
  const e = new Date(d);
  return `${e.getUTCFullYear()}-${z(e.getUTCMonth() + 1)}-${z(e.getUTCDate())}`;
}
export function mittag(datum, ort, plusTage = 0) {
  const [j, m, t] = datum.split('-').map(Number), e = new Date(Date.UTC(j, m - 1, t + plusTage));
  return H.lokalNachUtc(e.getUTCFullYear(), e.getUTCMonth() + 1, e.getUTCDate(), 12, 0, ort.tz);
}

/** Nacht vom Ortsmittag des Datums bis zum naechsten Ortsmittag */
export function nacht(datum, ort) {
  const a = mittag(datum, ort), b = mittag(datum, ort, 1);
  const sonne = t => azalt('SONNE', t, ort)[1], mond = t => azalt('MOND', t, ort)[1];
  const unter = g => intervalle(t => sonne(t) - g, a, b, true);
  let min = 99, max = -99, tief = a;
  for (let t = a; t <= b; t += 10 * MIN) { const h = sonne(t); if (h < min) { min = h; tief = t; } if (h > max) max = h; }
  const n = { datum, a, b, ort, min, max, tief,
    unterHorizont: unter(-0.833), buergerlich: unter(-6), nautisch: unter(-12), astronomisch: unter(-18),
    mond: intervalle(t => mond(t) + 0.833, a, b, false, 10 * MIN), licht: mondlicht(tief) };
  n.art = max < -0.833 ? 'polarnacht' : min > -0.833 ? 'polartag' : min > -6 ? 'hell' : min > -12 ? 'buergerlich'
    : min > -18 ? 'nautisch' : 'dunkel';
  // Ausschnitt fuer die Zeitleiste: eine Stunde vor Sonnenuntergang bis eine Stunde nach Sonnenaufgang
  const u = n.unterHorizont;
  n.von = u.length && n.art !== 'polarnacht' ? Math.max(a, u[0][0] - STD) : a;
  n.bis = u.length && n.art !== 'polarnacht' ? Math.min(b, u[u.length - 1][1] + STD) : b;
  return n;
}
export const dauer = iv => iv.reduce((s, [a, b]) => s + b - a, 0);
export function schnitt(x, y) {
  const aus = [];
  for (const [a, b] of x) for (const [c, d] of y) { const l = Math.max(a, c), r = Math.min(b, d); if (r > l) aus.push([l, r]); }
  return aus;
}
export function ohne(x, y) {                       // x minus y
  let r = x;
  for (const [c, d] of y) r = r.flatMap(([a, b]) => d <= a || c >= b ? [[a, b]] : [[a, c], [d, b]].filter(([p, q]) => q > p));
  return r;
}

/** Planeten der Nacht: Fenster, beste Zeit, Hoehe, Richtung, Helligkeit */
export function planeten(n) {
  return PLANETEN.map(name => {
    const schwach = name === 'URANUS' || name === 'NEPTUN';
    const dunkel = schwach ? n.nautisch : n.buergerlich, hmin = schwach ? 15 : 5;
    const f = t => azalt(name, t, n.ort)[1] - hmin;
    const fenster = schnitt(dunkel, intervalle(f, n.a, n.b, false, 10 * MIN)).filter(([a, b]) => b - a >= 10 * MIN);
    const p = geo(name, n.tief), mag = p && p.mag;
    if (!fenster.length || (mag != null && !schwach && mag > 2)) return { name, mag, schwach, sichtbar: false };
    let best = null;
    for (const [a, b] of fenster) for (let t = a; t <= b; t = t < b && t + 5 * MIN > b ? b : t + 5 * MIN) {
      const [az, alt] = azalt(name, t, n.ort);
      if (!best || alt > best.alt) best = { t, az, alt };
      if (t === b) break;
    }
    return { name, mag, schwach, sichtbar: true, fenster, best };
  });
}
