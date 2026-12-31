// Drehbarer Globus auf Canvas (d3-geo, orthografisch). Bedienung nach dem Weltquiz: ziehen mit Schwung, zwei Finger
// zoomen, Antippen waehlt einen Punkt, Flug zum Ziel. Darunter das Satellitenbild (bild.js), darueber die Ebenen aus this.e.
import { geoOrthographic, geoPath, geoGraticule, geoCircle, geoDistance, geoInterpolate } from 'd3-geo';
import { Bild } from './bild.js';
const R2D = 180 / Math.PI, ZMIN = 1, ZMAX = 48;

export class Globus {
  constructor(canvas, opt) {
    this.c = canvas; this.x = canvas.getContext('2d'); this.o = opt;
    this.rot = [-10, -30]; this.zoom = 1; this.land = null; this.staedte = []; this.wahl = null; this.sonne = null; this.sat = null;
    this.proj = geoOrthographic().clipAngle(90).precision(0.4);
    this.pfad = geoPath(this.proj, this.x);
    this.e = { bild: true, netz: true, grenzen: true, nacht: true, iss: true, zonen: false, polar: false, ...opt.ebenen };
    this.netze = {}; this.grenzen = this.zonen = this.polar = this.gross = null; this.laender = [];
    this.bildwerk = opt.bild ? new Bild(opt.bild, opt.basis, () => this.neu()) : { gibtEs: false };
    this.hs = opt.hs || ['N', 'S', 'E', 'W']; this.rtl = opt.rtl;
    if (this.e.bild) this.bildwerk.gibtEs && this.bildwerk.lade();
    this.ruhig = matchMedia('(prefers-reduced-motion: reduce)').matches;
    this.gesten(); this.groesse();
    new ResizeObserver(() => this.groesse()).observe(canvas);
  }
  setzeLand(d) {                                   // Ringe [lon, lat, lon, lat, ...] -> MultiPolygon
    const p = d.ringe.map(r => { const a = []; for (let i = 0; i + 1 < r.length; i += 2) a.push([r[i], r[i + 1]]); return [a]; });
    // d3 erwartet aeussere Ringe im Uhrzeigersinn; ein falsch herum laufender Ring faellt durch Flaeche > Halbkugel auf
    this.land = { type: 'MultiPolygon', coordinates: p.map(([a]) => [gross(a) ? a.slice().reverse() : a]) };
    this.neu();
  }
  groesse() {
    const b = this.c.clientWidth, d = Math.min(window.devicePixelRatio || 1, 2);
    if (!b || (b === this.b && d === this.dpr)) return;
    this.b = b; this.dpr = d; this.c.width = this.c.height = Math.round(b * d); this.neu();
  }
  neu() { if (!this.bild) this.bild = requestAnimationFrame(t => { this.bild = 0; this.schritt(t); }); }
  schritt(t) {
    if (this.flug) {
      const f = this.flug, u = Math.min(1, (t - (f.t0 ??= t)) / f.dauer), e = u < .5 ? 4 * u ** 3 : 1 - (2 - 2 * u) ** 3 / 2, c = f.weg(e);
      this.rot = [-c[0], -c[1]]; this.zoom = Math.exp(Math.log(f.z0) + (Math.log(f.z1) - Math.log(f.z0)) * e);
      if (u >= 1) this.flug = null; else this.neu();
    } else if (this.schwung) {
      const v = this.schwung; v[0] *= .93; v[1] *= .93; this.drehe(v[0], v[1]);
      if (Math.hypot(...v) < .3) this.schwung = null; else this.neu();
    }
    this.zeichne();
  }
  mitte() { return [-this.rot[0], -this.rot[1]]; }
  drehe(dx, dy) {
    const k = R2D / this.proj.scale();
    this.rot = [((this.rot[0] + dx * k + 540) % 360) - 180, Math.max(-90, Math.min(90, this.rot[1] - dy * k))]; this.neu();
  }
  zoome(f) { this.zoom = Math.max(ZMIN, Math.min(ZMAX, this.zoom * f)); this.neu(); }
  fliege(lon, lat, z) {
    this.schwung = null;
    z = Math.max(ZMIN, Math.min(ZMAX, z || this.zoom));
    if (this.ruhig) { this.rot = [-lon, -lat]; this.zoom = z; return this.neu(); }
    this.flug = { weg: geoInterpolate(this.mitte(), [lon, lat]), z0: this.zoom, z1: z, dauer: 900 }; this.neu();
  }
  sichtbar(p) { return geoDistance(p, this.mitte()) < Math.PI / 2 - .02; }

  /** Ebene schalten: bild, netz, grenzen, nacht, iss, zonen, polar */
  ebene(k, an) { this.e[k] = an; if (k === 'bild' && an && this.bildwerk.gibtEs) this.bildwerk.lade(); this.neu(); }
  schritteNetz() { const w = 90 / this.zoom; return [30, 15, 10, 5, 2, 1, .5].find(s => s <= w / 2.6) || .5; }
  zeichne() {
    const { x, b, pfad, proj, e } = this, m = b / 2, r = (b / 2 - 3) * this.zoom;
    if (!b) return;
    proj.translate([m, m]).scale(r).rotate([this.rot[0], this.rot[1], 0]);
    x.setTransform(this.dpr, 0, 0, this.dpr, 0, 0); x.clearRect(0, 0, b, b); x.direction = 'ltr';
    const foto = e.bild && this.bildwerk.gibtEs && this.bildwerk.zeichne({ mitte: this.mitte(), r, b, dpr: this.dpr, sonne: e.nacht && this.sonne, umkehr: (px, py) => Math.hypot(px - m, py - m) <= r ? proj.invert([px, py]) : null });
    if (this.o.bild) this.o.bild.style.visibility = foto ? '' : 'hidden';
    const kugel = () => { x.beginPath(); pfad({ type: 'Sphere' }); };
    if (!foto) {
      const g = x.createRadialGradient(m * .7, m * .6, m * .1, m, m, m * 1.05);
      g.addColorStop(0, '#2f6fae'); g.addColorStop(1, '#143a66');
      kugel(); x.fillStyle = g; x.fill();
      if (this.land) { x.beginPath(); pfad(this.land); x.fillStyle = '#6f9a68'; x.fill(); x.lineWidth = .8; x.strokeStyle = '#dcebd0'; x.stroke(); }
      if (e.nacht && this.sonne) {                  // Nacht: Kreise um den Gegenpunkt der Sonne (Horizont, -6, -12, -18 Grad)
        const n = [((this.sonne.lon + 360) % 360) - 180, -this.sonne.lat];
        for (const w of [90, 84, 78, 72]) { x.beginPath(); pfad(geoCircle().center(n).radius(w).precision(3)()); x.fillStyle = 'rgba(4,9,28,.24)'; x.fill(); }
      }
    }
    this.belegt = [];
    if (e.polar && this.polar) this.polarZeichnen();
    if (e.netz) this.netzZeichnen();
    if (e.grenzen && this.grenzen) { x.beginPath(); pfad(this.grenzen); x.lineWidth = 1; x.strokeStyle = foto ? 'rgba(255,255,255,.55)' : 'rgba(40,60,40,.6)'; x.stroke(); }
    if (e.zonen && this.zonen) this.zonenZeichnen();
    if (this.wahl && this.sichtbar(this.wahl.p)) {  // Platz fuer Marke und Name freihalten
      const q = proj(this.wahl.p); x.font = '700 15px system-ui, sans-serif'; const w = x.measureText((this.wahl.name + (this.e.zonen && this.wahl.versatz ? ' · ' + this.wahl.versatz : ''))).width; this.belegt.push([q[0] - w / 2 - 6, q[1] - 34, w + 12, 50]);
    }
    if (e.zonen && this.zonen) this.zonenText();
    if (e.netz && !e.zonen) this.netzText();         // sonst stehen Gradzahlen neben den Stunden der Zeitzonen
    this.staedteZeichnen();
    if (this.zoom < 9 && !e.zonen) this.laenderText();
    if (e.iss && this.sat) {
      x.beginPath(); pfad({ type: 'LineString', coordinates: this.sat.spur }); x.setLineDash([5, 4]); x.lineWidth = 1.4; x.strokeStyle = 'rgba(255,224,138,.8)'; x.stroke(); x.setLineDash([]);
      const p = this.sat.punkt;
      if (this.sichtbar(p)) { const q = proj(p); this.text(this.sat.name, q[0] + 9, q[1] + 4, '#ffe08a', '700 13px'); x.beginPath(); x.arc(q[0], q[1], 5, 0, 7); x.fillStyle = '#ffe08a'; x.fill(); x.lineWidth = 1.5; x.strokeStyle = '#1b1300'; x.stroke(); }
    }
    if (this.wahl && this.sichtbar(this.wahl.p)) {
      const q = proj(this.wahl.p);
      x.beginPath(); x.arc(q[0], q[1], 11, 0, 7); x.lineWidth = 3; x.strokeStyle = '#ff6b8f'; x.stroke();
      x.beginPath(); x.arc(q[0], q[1], 4, 0, 7); x.fillStyle = '#fff'; x.fill();
      this.text((this.wahl.name + (this.e.zonen && this.wahl.versatz ? ' · ' + this.wahl.versatz : '')), q[0], q[1] - 18, '#fff', '700 15px', 'center');
    }
    kugel(); x.lineWidth = 1.5; x.strokeStyle = 'rgba(160,200,255,.5)'; x.stroke();
  }
  // ---- Gradnetz: Schrittweite nach Zoom, Aequator und Nullmeridian staerker, Wende- und Polarkreise gestrichelt
  netzZeichnen() {
    const { x, pfad } = this, s = this.schritteNetz(), n = this.netze[s] ||= geoGraticule().step([s, s]).extentMajor([[-180, -90], [180, 90]]).extentMinor([[-180, -90], [180, 90.001]])();
    x.beginPath(); pfad(n); x.lineWidth = .7; x.strokeStyle = 'rgba(255,255,255,.28)'; x.stroke();
    const kreis = b => ({ type: 'LineString', coordinates: Array.from({ length: 121 }, (_, i) => [-180 + i * 3, b]) });
    this.haupt ||= { type: 'MultiLineString', coordinates: [kreis(0).coordinates, Array.from({ length: 61 }, (_, i) => [0, -90 + i * 3])] };
    this.neben ||= { type: 'MultiLineString', coordinates: [23.44, -23.44, 66.56, -66.56].map(b => kreis(b).coordinates) };
    x.beginPath(); pfad(this.haupt); x.lineWidth = 1.3; x.strokeStyle = 'rgba(255,255,255,.6)'; x.stroke();
    x.beginPath(); pfad(this.neben); x.setLineDash([3, 5]); x.lineWidth = 1; x.strokeStyle = 'rgba(255,214,130,.6)'; x.stroke(); x.setLineDash([]);
  }
  netzText() {
    const s = this.schritteNetz(), [lo, la] = this.mitte(), n = v => +v.toFixed(1), runde = (v, k) => Math.round(v / k) * k;
    const wo = 62 / this.zoom, hoch = Math.max(-80, Math.min(80, la)), quer = Math.min(80, wo / Math.max(.25, Math.cos(hoch / R2D)));
    const lonL = runde(lo - quer * .62, s), latL = runde(Math.max(-75, Math.min(75, la - wo * .75)), s), G = '°', dz = x => this.komma ? String(x).replace('.', ',') : x, W = v => ((v + 540) % 360) - 180;
    for (let v = Math.ceil((la - wo) / s) * s; v <= la + wo; v += s) if (Math.abs(v) < 89) this.marke([W(lonL), v], `${dz(n(Math.abs(v)))}${G}${v ? ' ' + this.hs[v < 0 ? 1 : 0] : ''}`);
    for (let v = Math.ceil((lo - quer) / s) * s; v <= lo + quer; v += s) { const l = n(W(v)); this.marke([l, latL], `${dz(Math.abs(l))}${G}${l && Math.abs(l) !== 180 ? ' ' + this.hs[l < 0 ? 3 : 2] : ''}`); }
  }
  marke(p, t, farbe = 'rgba(255,255,255,.92)', schrift = '600 11px', polster = 3) {
    if (!this.sichtbar(p)) return false;
    const { x } = this, q = this.proj(p); x.font = schrift + ' system-ui, sans-serif'; const w = x.measureText(t).width;
    if (!this.frei([q[0] - w / 2 - polster, q[1] - 7, w + 2 * polster, 14])) return false;
    this.text(t, q[0], q[1] + 4, farbe, schrift, 'center'); return true;
  }
  frei(k) {                                        // Kasten [x, y, b, h] innerhalb der Scheibe und ohne Ueberlappung?
    const m = this.b / 2, rand = (a, c) => Math.hypot(a - m, c - m) > m - 5;
    if (rand(k[0], k[1]) || rand(k[0] + k[2], k[1]) || rand(k[0], k[1] + k[3]) || rand(k[0] + k[2], k[1] + k[3])) return false;
    if (this.belegt.some(o => k[0] < o[0] + o[2] && o[0] < k[0] + k[2] && k[1] < o[1] + o[3] && o[1] < k[1] + k[3])) return false;
    this.belegt.push(k); return true;
  }
  // ---- Zeitzonen: {grenze, gebiete: [{geo, text}], marken: [{p, text, gross}], wahl: geo}
  zonenZeichnen() {
    const { x, pfad } = this;
    if (this.zonen.wahl) { x.beginPath(); pfad(this.zonen.wahl); x.fillStyle = 'rgba(255,196,84,.26)'; x.fill(); }
    x.beginPath(); pfad(this.zonen.grenze); x.lineWidth = 2.6; x.strokeStyle = 'rgba(10,16,41,.55)'; x.stroke(); x.lineWidth = 1.3; x.strokeStyle = '#ffd36e'; x.stroke();
  }
  zonenText() { let n = 0; for (const k of this.zonen.marken) { if (n > 26) break; if (k.gross * this.zoom * this.zoom > .012 && this.marke(k.p, k.text, '#ffe3a1', '700 13px', 5)) n++; } }
  laenderText() { let n = 0; for (const [lo, la, rang, t] of this.laender) { if (rang > 1.6 + this.zoom * 1.1) break; if (n < 24 && this.marke([lo, la], this.rtl ? t : t.toUpperCase(), 'rgba(235,240,255,.8)', '600 10.5px', 6)) n++; } }
  // ---- Polarlicht: OVATION-Raster als Felder [lon, lat, Wert], nach Staerke in Stufen
  polarZeichnen() {
    const { x, proj } = this, st = [[5, 'rgba(90,255,150,.16)'], [15, 'rgba(90,255,150,.32)'], [35, 'rgba(150,255,140,.5)'], [60, 'rgba(255,235,120,.62)'], [85, 'rgba(255,120,120,.7)']];
    for (let i = 0; i < st.length; i++) {
      x.beginPath();
      for (const [lo, la, v] of this.polar) {
        if (v < st[i][0] || (st[i + 1] && v >= st[i + 1][0]) || !this.sichtbar([lo, la])) continue;
        const a = proj([lo - 1, la - .5]), b = proj([lo + 1, la - .5]), c = proj([lo + 1, la + .5]), d = proj([lo - 1, la + .5]);
        x.moveTo(a[0], a[1]); x.lineTo(b[0], b[1]); x.lineTo(c[0], c[1]); x.lineTo(d[0], d[1]); x.closePath();
      }
      x.fillStyle = st[i][1]; x.fill();
    }
  }
  text(t, px, py, farbe, schrift, wo) {
    const x = this.x; x.font = schrift + ' system-ui, sans-serif'; x.textAlign = wo || 'left'; x.lineJoin = 'round';
    const w = x.measureText(t).width, li = wo === 'center' ? px - w / 2 : px, v = Math.max(8 - li, Math.min(0, this.b - 8 - li - w));
    x.lineWidth = 3.5; x.strokeStyle = 'rgba(6,12,28,.85)'; x.strokeText(t, px + v, py); x.fillStyle = farbe; x.fillText(t, px + v, py);
  }
  /** staedte: [{lon, lat, name, rang}], rang 0 = immer beschriftet; gross: weltweite Ortsliste (ortsliste.js), nach Einwohnern sortiert */
  staedteZeichnen() {
    const { x, proj } = this; this.gezeigt = [];
    const punkt = (s, gross) => {
      const p = [s.lon, s.lat]; if (!this.sichtbar(p)) return false;
      const q = proj(p); if (q[0] < 0 || q[1] < 0 || q[0] > this.b || q[1] > this.b) return false;
      x.font = (gross ? '600 ' : '') + '12px system-ui, sans-serif'; const w = x.measureText(s.name).width;
      const frei = this.frei([q[0] - 4, q[1] - 8, w + 14, 16]);
      if (!frei && !gross) return false;
      x.beginPath(); x.arc(q[0], q[1], gross ? 3 : 2.3, 0, 7); x.fillStyle = '#ffd9a0'; x.fill(); x.lineWidth = 1; x.strokeStyle = 'rgba(6,12,28,.8)'; x.stroke();
      if (frei) this.text(s.name, q[0] + 7, q[1] + 4, '#f3f6ff', (gross ? '600 ' : '') + '12px');
      this.gezeigt.push(s); return true;
    };
    const namen = new Set(); let n = 0;
    for (const s of this.staedte) if (s.rang <= Math.max(0, this.zoom - 1) && n < 34 && punkt(s, !s.rang)) { namen.add(s.name); n++; }
    if (this.gross && this.zoom > 2.6) this.gross.sichtbare(this.mitte(), Math.min(1.5, 1.45 / this.zoom), Math.round(130 * this.zoom ** 2), s => { if (n >= 40) return false; if (!namen.has(s.name) && punkt(s)) n++; return true; });
    else if (!this.gross && this.zoom > 2.6 && this.o.beiNah) { const f = this.o.beiNah; this.o.beiNah = null; f(); }
  }
  stelle(e) { const k = this.c.getBoundingClientRect(); return [e.clientX - k.left, e.clientY - k.top]; }
  tippe(px, py) {
    let best = null, bd = 18;                       // beschriftete Stadt in Reichweite des Fingers, sonst der Punkt selbst
    for (const s of this.gezeigt || []) { const q = this.proj([s.lon, s.lat]), d = Math.hypot(q[0] - px, q[1] - py); if (d < bd) { bd = d; best = s; } }
    if (best) return this.o.beiStadt(best);
    if (Math.hypot(px - this.b / 2, py - this.b / 2) > this.proj.scale()) return;
    const p = this.proj.invert([px, py]);
    if (p && isFinite(p[0])) this.o.beiPunkt(p[1], p[0]);
  }
  gesten() {
    const c = this.c, z = new Map(); let tipp = null, letzte = null, pinch = null;
    const zwei = () => { const [a, b] = [...z.values()]; return { d: Math.max(10, Math.hypot(a[0] - b[0], a[1] - b[1])), x: (a[0] + b[0]) / 2, y: (a[1] + b[1]) / 2 }; };
    c.addEventListener('pointerdown', e => {
      if (e.button) return;
      c.setPointerCapture(e.pointerId); z.set(e.pointerId, this.stelle(e)); this.flug = this.schwung = null;
      if (z.size === 1) { tipp = [...this.stelle(e), e.timeStamp]; letzte = [...this.stelle(e), e.timeStamp, 0, 0]; } else { tipp = null; pinch = zwei(); }
    });
    c.addEventListener('pointermove', e => {
      if (!z.has(e.pointerId)) return;
      const p = this.stelle(e); z.set(e.pointerId, p);
      if (z.size === 1 && letzte) {
        if (tipp && Math.hypot(p[0] - tipp[0], p[1] - tipp[1]) > 8) tipp = null;
        const dx = p[0] - letzte[0], dy = p[1] - letzte[1], dt = Math.max(1, e.timeStamp - letzte[2]);
        if (!tipp) this.drehe(dx, dy);
        letzte = [...p, e.timeStamp, dx * 16 / dt, dy * 16 / dt];
      } else if (z.size > 1 && pinch) { const n = zwei(); this.zoome(n.d / pinch.d); this.drehe(n.x - pinch.x, n.y - pinch.y); pinch = n; }
    });
    const ende = e => {
      if (!z.delete(e.pointerId)) return;
      if (!z.size) {
        if (tipp && e.type === 'pointerup' && e.timeStamp - tipp[2] < 600) this.tippe(...this.stelle(e));
        else if (letzte && !this.ruhig && e.timeStamp - letzte[2] < 60 && Math.hypot(letzte[3], letzte[4]) > 1) { this.schwung = [letzte[3], letzte[4]]; this.neu(); }
        tipp = letzte = pinch = null;
      } else if (z.size === 1) { letzte = [...[...z.values()][0], e.timeStamp, 0, 0]; pinch = null; }
    };
    c.addEventListener('pointerup', ende); c.addEventListener('pointercancel', ende);
    // Mausrad erst, wenn der Globus angeklickt wurde (sonst scrollt die Seite nicht mehr)
    c.addEventListener('wheel', e => { if (document.activeElement !== c && !e.ctrlKey) return; e.preventDefault(); this.zoome(Math.exp(-e.deltaY * .0015)); }, { passive: false });
    c.addEventListener('keydown', e => {
      const s = 40, t = { ArrowLeft: [s, 0], ArrowRight: [-s, 0], ArrowUp: [0, s], ArrowDown: [0, -s] }[e.key];
      if (t) this.drehe(...t); else if (e.key === '+') this.zoome(1.3); else if (e.key === '-') this.zoome(1 / 1.3);
      else if (e.key === 'Enter') this.tippe(this.b / 2, this.b / 2); else return;
      e.preventDefault();
    });
  }
}
function gross(a) {                                // Drehsinn auf der Kugel: laeuft der Ring gegen den Uhrzeigersinn?
  let s = 0;
  for (let i = 0; i + 1 < a.length; i++) {
    let d = a[i + 1][0] - a[i][0]; if (d > 180) d -= 360; else if (d < -180) d += 360;
    s += d * (2 + Math.sin(a[i][1] / R2D) + Math.sin(a[i + 1][1] / R2D));
  }
  return s < 0;
}
