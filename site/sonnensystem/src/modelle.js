// Einfache, selbst gebaute 3D-Modelle der Raumsonden (Groessen in Metern, ungefaehr). +Z zeigt zur Sonne bzw. Erde
// (Hitzeschild, Sonnenschild, Antenne). Keine fremden Modelldateien.
import * as THREE from 'three';

const mat = (color, metalness, roughness, extra = {}) => new THREE.MeshStandardMaterial(
  { color, metalness, roughness, emissive: new THREE.Color(color).multiplyScalar(0.12), ...extra });
const M = {
  gold: mat(0xe0b04a, 0.35, 0.35),
  folie: mat(0xd8b060, 0.3, 0.5),
  silber: mat(0xc8ccd4, 0.3, 0.4),
  weiss: mat(0xeeeeee, 0.05, 0.7),
  dunkel: mat(0x55585f, 0.2, 0.6),
  zelle: mat(0x2a46a8, 0.25, 0.35),
  schild: mat(0xc9b6e8, 0.25, 0.4, { side: THREE.DoubleSide }),
  keramik: mat(0xf1efe8, 0.0, 0.9, { side: THREE.DoubleSide }),
  schwarz: mat(0x2a2b30, 0.1, 0.8),
};

const box = (x, y, z, m) => new THREE.Mesh(new THREE.BoxGeometry(x, y, z), m);
const zyl = (r1, r2, h, m, n = 16) => new THREE.Mesh(new THREE.CylinderGeometry(r1, r2, h, n), m);
const an = (g, o, x = 0, y = 0, z = 0) => { o.position.set(x, y, z); g.add(o); return o; };

// Parabolantenne: Schuessel oeffnet nach +Z
function schuessel(r, m = M.weiss) {
  const g = new THREE.Group();
  const pts = [];
  for (let k = 0; k <= 12; k++) { const x = r * k / 12; pts.push(new THREE.Vector2(x, x * x / (4 * r * 0.9))); }
  const s = new THREE.Mesh(new THREE.LatheGeometry(pts, 32), mat(m.color.getHex(), 0.1, 0.6, { side: THREE.DoubleSide }));
  s.rotation.x = Math.PI / 2;
  g.add(s);
  return g;
}

// Solarfluegel entlang +X (Laenge l, Breite b), Zellen zeigen nach +Z
function fluegel(l, b, segmente = 1) {
  const g = new THREE.Group();
  const s = l / segmente;
  for (let k = 0; k < segmente; k++) an(g, box(s * 0.96, b, 0.05, M.zelle), s * (k + 0.5));
  an(g, box(l, 0.06, 0.06, M.silber), l / 2, 0, -0.06);
  return g;
}

function jwst() {
  const g = new THREE.Group();
  // Sonnenschild: fuenf Lagen, rautenfoermig (21 x 14 m), senkrecht zu +Z
  const form = new THREE.Shape([new THREE.Vector2(-10.5, 0), new THREE.Vector2(-5, 7), new THREE.Vector2(5, 7),
    new THREE.Vector2(10.5, 0), new THREE.Vector2(5, -7), new THREE.Vector2(-5, -7)]);
  for (let k = 0; k < 5; k++) {
    const l = new THREE.Mesh(new THREE.ShapeGeometry(form), M.schild);
    l.position.z = 0.25 * k; g.add(l);
  }
  an(g, box(3, 2, 1.2, M.dunkel), 0, 0, 1.2);                       // Bus auf der Sonnenseite
  an(g, box(5.5, 0.05, 2.4, M.zelle), 0, -1.6, 1.4).rotation.x = 0.2;
  // Spiegel: 18 goldene Sechsecke, kalte Seite (-Z), Blick seitlich
  const spiegel = new THREE.Group();
  const r = 0.66, hx = r * Math.sqrt(3);
  const zellen = [[0, 0]];
  for (const [q, s] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, -1], [-1, 1]]) zellen.push([q, s]);
  for (const [q, s] of [[2, 0], [-2, 0], [0, 2], [0, -2], [2, -2], [-2, 2], [1, 1], [-1, -1], [2, -1], [-2, 1], [1, -2], [-1, 2]])
    zellen.push([q, s]);
  zellen.slice(1).forEach(([q, s]) => {
    const h = zyl(r * 0.97, r * 0.97, 0.08, M.gold, 6);
    h.rotation.x = Math.PI / 2;
    h.position.set(hx * (q + s / 2), 1.5 * r * s, 0);
    spiegel.add(h);
  });
  spiegel.position.set(0, 3.2, -3.2);
  spiegel.rotation.x = -Math.PI / 2 + 0.15;
  g.add(spiegel);
  // Sekundaerspiegel mit drei Streben
  const sek = an(g, zyl(0.37, 0.37, 0.1, M.gold, 6), 0, 3.2 + 7.2, -3.2 + 0.4);
  sek.rotation.x = 0.15;
  for (const [x, z] of [[-1.5, -1.0], [1.5, -1.0], [0, 1.3]]) {
    const v = new THREE.Vector3(x, 3.2, -3.2 + z), w = sek.position;
    const st = zyl(0.04, 0.04, v.distanceTo(w), M.dunkel, 6);
    st.position.copy(v).add(w).multiplyScalar(0.5);
    st.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), w.clone().sub(v).normalize());
    g.add(st);
  }
  an(g, box(2, 2.5, 2, M.schwarz), 0, 1.2, -2.2);
  return g;
}

function euclid() {
  const g = new THREE.Group();
  const schild = an(g, box(3.4, 4.6, 0.15, M.zelle), 0, 0, 1.6);
  schild.material = M.zelle;
  an(g, zyl(1.3, 1.3, 2.6, M.weiss, 24), 0, 0.6, 0).rotation.x = 0;
  an(g, box(3.1, 1.3, 3.1, M.folie), 0, -1.4, 0);
  return g;
}

function soho() {
  const g = new THREE.Group();
  an(g, box(2.5, 2.5, 3.6, M.folie));
  const l = an(g, fluegel(3.6, 1.5, 2), 1.25, 0, 0.5); l.rotation.z = 0;
  const r = an(g, fluegel(3.6, 1.5, 2), -1.25, 0, 0.5); r.rotation.z = Math.PI;
  an(g, schuessel(0.6), 0, -1.6, -1.2).rotation.x = -0.6;
  return g;
}

function parker() {
  const g = new THREE.Group();
  const schild = an(g, zyl(1.15, 1.15, 0.11, M.keramik, 32), 0, 0, 1.4);
  schild.rotation.x = Math.PI / 2;
  for (const x of [-0.4, 0.4]) for (const y of [-0.4, 0.4]) {
    const s = an(g, zyl(0.03, 0.03, 1.2, M.silber, 6), x, y, 0.8); s.rotation.x = Math.PI / 2;
  }
  an(g, zyl(0.5, 0.7, 1.4, M.folie, 6), 0, 0, -0.1).rotation.x = Math.PI / 2;
  const a = an(g, fluegel(0.8, 0.5, 1), 0.6, 0, -0.5); a.rotation.y = 0.6;
  const b = an(g, fluegel(0.8, 0.5, 1), -0.6, 0, -0.5); b.rotation.set(0, -0.6, Math.PI);
  return g;
}

function solo() {
  const g = new THREE.Group();
  an(g, box(3.1, 2.4, 0.3, M.schwarz), 0, 0, 1.3);
  an(g, box(2.5, 2.2, 2.5, M.folie));
  an(g, fluegel(6, 1.2, 3), 1.25, 0, 0);
  const r = an(g, fluegel(6, 1.2, 3), -1.25, 0, 0); r.rotation.z = Math.PI;
  an(g, box(4.4, 0.06, 0.06, M.silber), 0, -1.1, -2.6).rotation.y = Math.PI / 2;
  an(g, schuessel(0.55), 0, 1.5, -0.6).rotation.x = -0.5;
  return g;
}

function bepi() {
  const g = new THREE.Group();
  an(g, zyl(1.3, 1.3, 1.0, M.folie, 8), 0, 0, 0).rotation.x = Math.PI / 2;
  an(g, box(3.6, 3.2, 1.7, M.weiss), 0, 0, -1.3);
  an(g, box(3.2, 3.2, 1.2, M.folie), 0, 0, -2.8);
  an(g, fluegel(14, 2.4, 5), 1.8, 0, -2.8);
  const r = an(g, fluegel(14, 2.4, 5), -1.8, 0, -2.8); r.rotation.z = Math.PI;
  an(g, fluegel(7.5, 1.4, 3), 1.8, 0, -1.3).rotation.x = Math.PI / 2;
  return g;
}

function juno() {
  const g = new THREE.Group();
  an(g, zyl(1.75, 1.75, 1.6, M.folie, 6), 0, 0, -0.4).rotation.x = Math.PI / 2;
  an(g, schuessel(1.25), 0, 0, 0.6);
  for (let k = 0; k < 3; k++) {
    const f = fluegel(9, 2.6, 4);
    f.position.set(0, 0, -0.4);
    f.rotation.z = k * 2 * Math.PI / 3;
    if (k === 0) { const m = an(f, box(2, 0.5, 0.5, M.silber), 9.7, 0, 0); m.material = M.silber; }
    g.add(f);
  }
  return g;
}

function clipper() {
  const g = new THREE.Group();
  an(g, zyl(0.8, 0.8, 3.0, M.weiss, 12), 0, 0, -0.5).rotation.x = Math.PI / 2;
  an(g, schuessel(1.5), 0, 0, 1.2);
  an(g, fluegel(13, 4.1, 5), 0.8, 0, -1.2);
  const r = an(g, fluegel(13, 4.1, 5), -0.8, 0, -1.2); r.rotation.z = Math.PI;
  an(g, box(8.5, 0.05, 0.05, M.silber), 0, 1.0, -1).rotation.z = Math.PI / 2;
  return g;
}

function juice() {
  const g = new THREE.Group();
  an(g, box(2.4, 2.0, 4.1, M.folie));
  an(g, schuessel(1.25), 0, 0, 2.2);
  for (const [w, sx] of [[0, 1], [Math.PI, 1]]) {
    const f = fluegel(13, 2.6, 5); f.position.set(sx * 1.2, 0, 0); f.rotation.z = w; g.add(f);
    for (const dy of [-2.7, 2.7]) { const h = fluegel(13, 2.4, 5); h.position.set(1.2, dy, 0); h.rotation.z = w; if (w) h.position.x = -1.2; g.add(h); }
  }
  an(g, box(0.05, 10.6, 0.05, M.silber), 0, 0, -2.2);
  return g;
}

function psyche() {
  const g = new THREE.Group();
  an(g, box(2.4, 2.4, 3.1, M.folie));
  an(g, schuessel(1.0), 0, 0, 1.7);
  for (const w of [0, Math.PI]) {
    const t = new THREE.Group(); t.rotation.z = w; t.position.x = w ? -1.2 : 1.2; g.add(t);
    an(t, fluegel(11, 2.3, 5));
    an(t, box(2.8, 7.2, 0.05, M.zelle), 6.5, 0, 0);
  }
  return g;
}

function lucy() {
  const g = new THREE.Group();
  an(g, box(2.0, 2.0, 2.4, M.folie));
  an(g, schuessel(1.0), 0, 0, 1.4);
  for (const s of [-1, 1]) {
    const p = an(g, zyl(3.65, 3.65, 0.08, M.zelle, 10), s * 5.3, 0, 0); p.rotation.x = Math.PI / 2;
    an(g, box(1.8, 0.1, 0.1, M.silber), s * 1.6, 0, 0);
  }
  return g;
}

function kiste(breite, fl, dish = 0.6) {
  const g = new THREE.Group();
  an(g, box(breite, breite, breite, M.folie));
  if (dish) an(g, schuessel(dish), 0, 0, breite / 2 + 0.1);
  an(g, fluegel(fl, 1.1, 2), breite / 2, 0, 0);
  const r = an(g, fluegel(fl, 1.1, 2), -breite / 2, 0, 0); r.rotation.z = Math.PI;
  return g;
}

function apex() {
  const g = kiste(2.4, 3.2, 1.0);
  an(g, box(0.05, 0.05, 3.2, M.silber), 0.8, 0.9, -2.5);
  return g;
}

function nh() {
  const g = new THREE.Group();
  const s = new THREE.Shape([new THREE.Vector2(-1.1, -0.8), new THREE.Vector2(1.1, -0.8), new THREE.Vector2(0, 1.2)]);
  const k = new THREE.Mesh(new THREE.ExtrudeGeometry(s, { depth: 0.7, bevelEnabled: false }), M.folie);
  k.position.z = -0.6; g.add(k);
  an(g, schuessel(1.05), 0, 0, 0.3);
  const rtg = an(g, zyl(0.15, 0.15, 1.1, M.dunkel, 8), 1.2, -0.9, -0.3); rtg.rotation.z = Math.PI / 2.6;
  return g;
}

function voyager() {
  const g = new THREE.Group();
  an(g, zyl(0.9, 0.9, 0.45, M.folie, 10), 0, 0, -0.3).rotation.x = Math.PI / 2;
  an(g, schuessel(1.83), 0, 0, 0.25);
  an(g, box(13, 0.04, 0.04, M.silber), -6.5, 0.4, -0.3);                      // Magnetometer-Ausleger
  const rtg = an(g, zyl(0.2, 0.2, 2.2, M.dunkel, 8), 2.2, -0.8, -0.4); rtg.rotation.z = Math.PI / 2.3;
  an(g, box(2.4, 0.05, 0.05, M.silber), -1.4, -1.4, -0.4).rotation.z = 0.7;
  an(g, box(0.6, 0.5, 0.5, M.weiss), -2.3, -2.2, -0.4);
  return g;
}

function hera() { return kiste(1.6, 5, 0.55); }

// Erdsatelliten: +Z zeigt zur Erde (Nadir), +Y in Flugrichtung
function iss() {
  const g = new THREE.Group();
  an(g, box(109, 1.2, 1.2, M.silber));                                         // Hauptgitter quer zur Flugrichtung
  const modul = an(g, zyl(2.1, 2.1, 40, M.weiss, 12), 0, 2, 2.6);                // Module in Flugrichtung
  modul.rotation.set(0, 0, 0);
  an(g, zyl(2.1, 2.1, 22, M.weiss, 12), 0, 0, 2.6).rotation.z = Math.PI / 2;    // Knoten quer
  for (const x of [-50, -36, 36, 50]) for (const s of [-1, 1]) {
    const f = an(g, box(11.6, 34, 0.15, M.gold), x, s * 18, 0);                   // acht grosse Solarfluegel
    f.material = M.gold;
  }
  for (const x of [-22, 22]) an(g, box(3, 0.2, 13, M.weiss), x, 0, -7);          // Radiatoren
  return g;
}

function tiangong() {
  const g = new THREE.Group();
  an(g, zyl(2.1, 2.1, 18, M.weiss, 12), 0, 0, 0);                                // Tianhe
  an(g, zyl(2.1, 2.1, 17, M.weiss, 12), 8.5, 9, 0).rotation.z = Math.PI / 2;      // Wentian
  an(g, zyl(2.1, 2.1, 17, M.weiss, 12), -8.5, 9, 0).rotation.z = Math.PI / 2;     // Mengtian
  for (const x of [-17, 17]) an(g, box(4.2, 55, 0.12, M.zelle), x, 9, 0);
  for (const x of [-3, 3]) an(g, box(2.2, 13, 0.12, M.zelle), x * 2.5, -4, 0).rotation.y = Math.PI / 2;
  return g;
}

function hubble() {
  const g = new THREE.Group();
  const r = an(g, zyl(2.1, 2.1, 13.2, M.silber, 20)); r.rotation.x = 0;
  an(g, zyl(2.2, 2.2, 0.4, M.dunkel, 20), 0, 6.8, 0);
  for (const s of [-1, 1]) an(g, box(2.5, 7.1, 0.06, M.gold), s * 3.6, -2, 0);
  for (const s of [-1, 1]) an(g, box(0.06, 0.06, 4, M.silber), s * 1.2, 2, 2.4);
  return g;
}

function bluebird(gross) {
  const g = new THREE.Group();
  const a = gross ? 14.9 : 8;                                                    // Kantenlaenge (223 bzw. 64 m2)
  const n = 6;
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++)
    an(g, box(a / n * 0.96, a / n * 0.96, 0.15, (i + j) % 2 ? M.zelle : M.dunkel), (i - (n - 1) / 2) * a / n, (j - (n - 1) / 2) * a / n, 0);
  an(g, box(1.2, 1.2, 1.2, M.folie), 0, 0, -0.8);
  return g;
}

const BAU = { jwst, euclid, soho, parker, solo, bepi, juno, clipper, juice, psyche, lucy, hera, apex, nh,
  voyager1: voyager, voyager2: voyager, iss, tiangong, hubble, bluebird: () => bluebird(true), bluewalker: () => bluebird(false) };
// Lage nach den Betriebsregeln der Missionen (keine gemessenen Lagedaten): [Ziel von +Z, Ziel von +Y]
//  sonne: Sonnen- bzw. Hitzeschild oder Solarzellen zur Sonne (JWST, Euclid, SOHO, Parker, Solar Orbiter, Clipper, ...)
//  erde:  Hochgewinnantenne zur Erde (Voyager, New Horizons, Juno)
//  nadir: Erdsatelliten fliegen erdorientiert, +Z zur Erde, +Y in Flugrichtung
// +Y zeigt sonst zum Ekliptiknordpol (Drehung um die Hauptachse ist nicht bekannt und frei gewaehlt).
export const LAGE = { jwst: 'sonne', euclid: 'sonne', soho: 'sonne', parker: 'sonne', solo: 'sonne', bepi: 'sonne',
  lucy: 'sonne', psyche: 'sonne', hera: 'sonne', apex: 'sonne', juice: 'sonne', clipper: 'sonne',
  juno: 'erde', nh: 'erde', voyager1: 'erde', voyager2: 'erde' };

export function modell(id) {
  const f = BAU[id] || (() => kiste(1.5, 3));
  const g = f();
  const b = new THREE.Box3().setFromObject(g);
  g.userData.groesse = b.getSize(new THREE.Vector3()).length();     // Meter (Diagonale)
  return g;
}
