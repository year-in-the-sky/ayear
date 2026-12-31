// Zusatzebenen des Globus: Zeitzonen (OpenStreetMap, ODbL), Laendergrenzen (Natural Earth), Sonnenwind (/sat/weltraum.json), Polarlicht (NOAA OVATION)
import { feature, mesh } from 'topojson-client';
import { geoArea, geoCentroid, geoContains } from 'd3-geo';
const hol = u => fetch(u).then(r => r.ok ? r.json() : Promise.reject(new Error(u + ' ' + r.status)));

export async function grenzen(basis, sprache) {
  const [g, l] = await Promise.all([hol(basis + 'grenzen.json'), hol(basis + `laender_${sprache}.json`)]);
  return { linien: mesh(g, Object.values(g.objects)[0]), laender: l };
}
/** versatz(tz) -> "UTC+9"; Grenzen nur zwischen Gebieten, deren Uhren heute verschieden gehen */
export async function zeitzonen(basis, versatz) {
  const d = await hol(basis + 'zeitzonen.json'), o = Object.values(d.objects)[0], v = new Map();
  for (const g of o.geometries) v.set(g, versatz(g.properties.tzid));
  const marken = [], gebiete = [];
  for (const g of o.geometries) {
    const f = feature(d, g), text = v.get(g).replace(/UTC(\+0$)?/, '') || '0'; gebiete.push({ tz: g.properties.tzid, geo: f });
    for (const p of f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates) {
      const q = { type: 'Polygon', coordinates: p }, a = geoArea(q); if (a > 6) continue;           // verkehrt herum laufender Ring
      if (a > .0000005) { let m = geoCentroid(q); if (!geoContains(q, m)) m = p[0][Math.floor(p[0].length / 2)]; marken.push({ p: m, text, gross: a }); }
    }
  }
  marken.sort((a, b) => b.gross - a.gross);
  return { grenze: mesh(d, o, (a, b) => a !== b && v.get(a) !== v.get(b)), marken, gebiete, wahl: null };
}
export async function sonnenwind(wurzel) {           // letzter Messwert {t, v, bz, n} und Kp der laufenden drei Stunden
  const d = await hol(wurzel + 'sat/weltraum.json'), r = ((d.sonnenwind || {}).reihe || []).filter(x => isFinite(x[4]) && isFinite(x[2])).pop(), jetzt = Date.now();
  if (!r) throw new Error('kein Sonnenwind');
  const kp = (d.kp || []).filter(k => Date.parse(k[0]) <= jetzt).pop();
  return { t: Date.parse(r[0]), v: r[4], bz: r[2], kp: kp ? kp[1] : null };
}
export async function polarlicht() {                 // [[lon, lat, Prozent], ...] auf 2 Grad Laenge, nur Werte ab 5
  const d = await hol('https://services.swpc.noaa.gov/json/ovation_aurora_latest.json');
  return { t: Date.parse(d['Forecast Time']), feld: d.coordinates.filter(c => c[2] >= 5 && c[0] % 2 === 0 && Math.abs(c[1]) > 35).map(c => [c[0] > 180 ? c[0] - 360 : c[0], c[1], c[2]]) };
}
