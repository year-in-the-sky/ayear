// Bahnmechanik fuer den Sonnensystem-Explorer: Keplerbahnen (elliptisch, parabolisch, hyperbolisch),
// Planeten nach Standish (JPL, 1800-2050), Monde aus oskulierenden Elementen, Missionen aus Horizons-Stuetzpunkten.
// Zeiten: d = Tage seit J2000 (JD 2451545.0). Koordinaten: ekliptikal J2000, au.

export const J2000 = 2451545.0;
export const RAD = Math.PI / 180;
export const AU_KM = 149597870.7;
export const EPS = 23.4392911 * RAD;
const K2 = 0.01720209895 * 0.01720209895;          // GM Sonne in au^3/d^2

export const dJetzt = () => Date.now() / 86400000 + 2440587.5 - J2000;
export const dZuDatum = d => new Date((d + J2000 - 2440587.5) * 86400000);
export const datumZuD = t => t / 86400000 + 2440587.5 - J2000;

function kepE(M, e) {
  M = ((M % (2 * Math.PI)) + 3 * Math.PI) % (2 * Math.PI) - Math.PI;
  let E = e < 0.8 ? M : Math.PI * Math.sign(M || 1);
  for (let k = 0; k < 40; k++) {
    const d = (E - e * Math.sin(E) - M) / (1 - e * Math.cos(E));
    E -= d;
    if (Math.abs(d) < 1e-12) break;
  }
  return E;
}

function kepH(M, e) {
  let H = Math.asinh(M / e);
  for (let k = 0; k < 60; k++) {
    const d = (e * Math.sinh(H) - H - M) / (e * Math.cosh(H) - 1);
    H -= d;
    if (Math.abs(d) < 1e-12) break;
  }
  return H;
}

// Bahnebene -> Ekliptik (Winkel in rad)
export function dreheBahn(xp, yp, i, om, w, out) {
  const cO = Math.cos(om), sO = Math.sin(om), ci = Math.cos(i), si = Math.sin(i), cw = Math.cos(w), sw = Math.sin(w);
  out[0] = (cO * cw - sO * sw * ci) * xp + (-cO * sw - sO * cw * ci) * yp;
  out[1] = (sO * cw + cO * sw * ci) * xp + (-sO * sw + cO * cw * ci) * yp;
  out[2] = (sw * si) * xp + (cw * si) * yp;
  return out;
}

// Kleinkoerper aus SBDB: {e, q, i, om, w, tp} (Grad, tp in d seit J2000)
export function kleinPos(k, d, out) {
  const e = k.e, q = k.q, dt = d - k.tp;
  let xp, yp;
  if (Math.abs(e - 1) < 1e-7) {                     // parabolisch (Barker)
    const W = 3 * Math.sqrt(K2 / (2 * q * q * q)) * dt;
    const Y = Math.cbrt(W / 2 + Math.sqrt(W * W / 4 + 1));
    const s = Y - 1 / Y;
    xp = q * (1 - s * s); yp = 2 * q * s;
  } else if (e < 1) {
    const a = q / (1 - e), n = Math.sqrt(K2 / (a * a * a));
    const E = kepE(n * dt, e);
    xp = a * (Math.cos(E) - e); yp = a * Math.sqrt(1 - e * e) * Math.sin(E);
  } else {
    const a = q / (e - 1), n = Math.sqrt(K2 / (a * a * a));
    const H = kepH(n * dt, e);
    xp = a * (e - Math.cosh(H)); yp = a * Math.sqrt(e * e - 1) * Math.sinh(H);
  }
  return dreheBahn(xp, yp, k.i * RAD, k.om * RAD, k.w * RAD, out);
}

// Punkte einer Bahn fuer die Linie: {pos: Float32Array (ekliptikal), phase: Float32Array (0..1 Umlauf)}
export function kleinBahn(k, n = 512, rMax = 80) {
  const e = k.e, q = k.q, pos = [], ph = [];
  const p = [0, 0, 0];
  if (e < 1) {
    const a = q / (1 - e), b = a * Math.sqrt(1 - e * e);
    // nur der Teil innerhalb rMax (sehr langgestreckte Bahnen, z. B. Sedna, Halley bleibt ganz)
    const eMax = a * (1 + e) > rMax ? Math.acos(Math.max(-1, Math.min(1, (1 - rMax / a) / e))) : Math.PI;
    const ganz = eMax >= Math.PI - 1e-9;
    for (let j = 0; j <= n; j++) {
      const E = -eMax + 2 * eMax * j / n;
      dreheBahn(a * (Math.cos(E) - e), b * Math.sin(E), k.i * RAD, k.om * RAD, k.w * RAD, p);
      pos.push(p[0], p[1], p[2]);
      const M = E - e * Math.sin(E);
      ph.push(ganz ? ((M / (2 * Math.PI)) % 1 + 1) % 1 : -1);
    }
  } else {
    const nuMax = Math.min(Math.acos(-1 / e) - 0.02, Math.acos(Math.max(-1, Math.min(1, (q * (1 + e) / rMax - 1) / e))));
    for (let j = 0; j <= n; j++) {
      const nu = -nuMax + 2 * nuMax * j / n, r = q * (1 + e) / (1 + e * Math.cos(nu));
      dreheBahn(r * Math.cos(nu), r * Math.sin(nu), k.i * RAD, k.om * RAD, k.w * RAD, p);
      pos.push(p[0], p[1], p[2]);
      ph.push(-1);
    }
  }
  return { pos: new Float32Array(pos), phase: new Float32Array(ph) };
}

// Planeten nach Standish: el [a, e, I, L, varpi, Omega], rate je Jahrhundert
export function planetEl(pl, d) {
  const T = d / 36525, el = pl.el.map((v, j) => v + pl.rate[j] * T);
  return { a: el[0], e: el[1], i: el[2] * RAD, om: el[5] * RAD, w: (el[4] - el[5]) * RAD, M: (el[3] - el[4]) * RAD };
}

export function planetPos(pl, d, out) {
  const b = planetEl(pl, d);
  const E = kepE(b.M, b.e);
  return dreheBahn(b.a * (Math.cos(E) - b.e), b.a * Math.sqrt(1 - b.e * b.e) * Math.sin(E), b.i, b.om, b.w, out);
}

export function planetBahn(pl, d, n = 360) {
  const b = planetEl(pl, d), pos = [], ph = [], p = [0, 0, 0], bb = b.a * Math.sqrt(1 - b.e * b.e);
  for (let j = 0; j <= n; j++) {
    const E = 2 * Math.PI * j / n;
    dreheBahn(b.a * (Math.cos(E) - b.e), bb * Math.sin(E), b.i, b.om, b.w, p);
    pos.push(p[0], p[1], p[2]);
    ph.push(((E - b.e * Math.sin(E)) / (2 * Math.PI)) % 1);
  }
  return { pos: new Float32Array(pos), phase: new Float32Array(ph), M: b.M };
}

// Monde: {a, e, i, om, w, n (Grad/d), ma, epoche}; der Erdmond mit mittlerer Bewegung und Praezession
function mondEl(m, d) {
  const dt = d - m.epoche;
  if (m.id === '301')
    return { a: m.a, e: m.e, i: m.i * RAD, om: (m.om - 0.0529539 * dt) * RAD, w: (m.w + 0.1643580 * dt) * RAD,
             M: (m.ma + 13.0649929 * dt) * RAD };
  return { a: m.a, e: m.e, i: m.i * RAD, om: m.om * RAD, w: m.w * RAD, M: (m.ma + m.n * dt) * RAD };
}

export function mondPos(m, d, out) {
  const b = mondEl(m, d), E = kepE(b.M, b.e);
  return dreheBahn(b.a * (Math.cos(E) - b.e), b.a * Math.sqrt(1 - b.e * b.e) * Math.sin(E), b.i, b.om, b.w, out);
}

export function mondBahn(m, d, n = 180) {
  const b = mondEl(m, d), pos = [], ph = [], p = [0, 0, 0], bb = b.a * Math.sqrt(1 - b.e * b.e);
  for (let j = 0; j <= n; j++) {
    const E = 2 * Math.PI * j / n;
    dreheBahn(b.a * (Math.cos(E) - b.e), bb * Math.sin(E), b.i, b.om, b.w, p);
    pos.push(p[0], p[1], p[2]);
    ph.push(((E - b.e * Math.sin(E)) / (2 * Math.PI)) % 1);
  }
  return { pos: new Float32Array(pos), phase: new Float32Array(ph), M: b.M };
}

export const phaseVon = M => (((M / (2 * Math.PI)) % 1) + 1) % 1;

// Missionen: Abschnitte {zentrum, t: [d], p: [x, y, z, ...]}; gibt den Abschnitt zurueck oder null
export function missionAbschnitt(m, d) {
  for (const a of m.abschnitte)
    if (d >= a.t[0] && d <= a.t[a.t.length - 1]) return a;
  return null;
}

export function abschnittPos(a, d, out) {
  const t = a.t;
  let lo = 0, hi = t.length - 1;
  while (hi - lo > 1) {
    const mi = (lo + hi) >> 1;
    if (t[mi] <= d) lo = mi; else hi = mi;
  }
  const f = t[hi] === t[lo] ? 0 : (d - t[lo]) / (t[hi] - t[lo]);
  for (let k = 0; k < 3; k++) out[k] = a.p[3 * lo + k] + f * (a.p[3 * hi + k] - a.p[3 * lo + k]);
  return out;
}

// Rotation nach IAU/WGCCRE: Pol (Rektaszension, Deklination) und Nullmeridian W = W0 + Wd * d
export const ROTATION = {
  '10': [286.13, 63.87, 84.176, 14.1844],
  '199': [281.0103, 61.4155, 329.5988, 6.1385108],
  '299': [272.76, 67.16, 160.20, -1.4813688],
  '399': [0.0, 90.0, 190.147, 360.9856235],
  '301': [269.9949, 66.5392, 38.3213, 13.17635815],
  '499': [317.269, 54.432, 176.049, 350.891983],
  '599': [268.056595, 64.495303, 284.95, 870.536],
  '699': [40.589, 83.537, 38.90, 810.7939024],
  '799': [257.311, -15.175, 203.81, -501.1600928],
  '899': [299.36, 43.46, 249.978, 541.1397757],
  '134340': [132.993, -6.163, 302.695, 56.3625225],
};

// aequatorial -> ekliptikal
export function aeqZuEkl(x, y, z, out) {
  out[0] = x;
  out[1] = Math.cos(EPS) * y + Math.sin(EPS) * z;
  out[2] = -Math.sin(EPS) * y + Math.cos(EPS) * z;
  return out;
}

// Pol und Nullmeridian (ekliptikal) eines Koerpers zur Zeit d
export function achsen(id, d) {
  const r = ROTATION[id];
  if (!r) return null;
  const a = r[0] * RAD, dd = r[1] * RAD, W = (r[2] + r[3] * d) * RAD;
  const P = aeqZuEkl(Math.cos(dd) * Math.cos(a), Math.cos(dd) * Math.sin(a), Math.sin(dd), [0, 0, 0]);
  const Q = aeqZuEkl(Math.cos(a + Math.PI / 2), Math.sin(a + Math.PI / 2), 0, [0, 0, 0]);
  const PxQ = [P[1] * Q[2] - P[2] * Q[1], P[2] * Q[0] - P[0] * Q[2], P[0] * Q[1] - P[1] * Q[0]];
  const c = Math.cos(W), s = Math.sin(W);
  const M = [Q[0] * c + PxQ[0] * s, Q[1] * c + PxQ[1] * s, Q[2] * c + PxQ[2] * s];
  return { P, M };
}
