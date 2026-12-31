// Drehbarer Globus auf Canvas (d3-geo, orthografisch). Bedienung nach dem Weltquiz: ziehen mit Schwung, zwei Finger
// zoomen, Antippen waehlt einen Punkt, Flug zum Ziel. Land: land110.json (Natural Earth, gemeinfrei).
import { geoOrthographic, geoPath, geoGraticule10, geoCircle, geoDistance, geoInterpolate } from 'd3-geo';
const R2D = 180 / Math.PI, ZMIN = 1, ZMAX = 14;

export class Globus {
  constructor(canvas, opt) {
    this.c = canvas; this.x = canvas.getContext('2d'); this.o = opt;
    this.rot = [-10, -30]; this.zoom = 1; this.land = null; this.staedte = []; this.wahl = null; this.sonne = null; this.sat = null;
    this.proj = geoOrthographic().clipAngle(90).precision(0.4);
    this.pfad = geoPath(this.proj, this.x);
    this.netz = geoGraticule10();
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

  zeichne() {
    const { x, b, pfad, proj } = this, m = b / 2, r = (b / 2 - 3) * this.zoom;
    if (!b) return;
    proj.translate([m, m]).scale(r).rotate([this.rot[0], this.rot[1], 0]);
    x.setTransform(this.dpr, 0, 0, this.dpr, 0, 0); x.clearRect(0, 0, b, b);
    const g = x.createRadialGradient(m * .7, m * .6, m * .1, m, m, m * 1.05);
    g.addColorStop(0, '#2f6fae'); g.addColorStop(1, '#143a66');
    const kugel = () => { x.beginPath(); pfad({ type: 'Sphere' }); };
    kugel(); x.fillStyle = g; x.fill();
    if (this.land) { x.beginPath(); pfad(this.land); x.fillStyle = '#6f9a68'; x.fill(); x.lineWidth = .8; x.strokeStyle = '#dcebd0'; x.stroke(); }
    x.beginPath(); pfad(this.netz); x.lineWidth = .6; x.strokeStyle = 'rgba(255,255,255,.17)'; x.stroke();
    if (this.sonne) {                               // Nacht: Kreise um den Gegenpunkt der Sonne (Horizont, -6, -12, -18 Grad)
      const n = [((this.sonne.lon + 360) % 360) - 180, -this.sonne.lat];
      for (const w of [90, 84, 78, 72]) { x.beginPath(); pfad(geoCircle().center(n).radius(w).precision(3)()); x.fillStyle = 'rgba(4,9,28,.24)'; x.fill(); }
    }
    this.staedteZeichnen();
    if (this.sat) {
      x.beginPath(); pfad({ type: 'LineString', coordinates: this.sat.spur }); x.setLineDash([5, 4]); x.lineWidth = 1.4; x.strokeStyle = 'rgba(255,224,138,.8)'; x.stroke(); x.setLineDash([]);
      const p = this.sat.punkt;
      if (this.sichtbar(p)) { const q = proj(p); this.text(this.sat.name, q[0] + 9, q[1] + 4, '#ffe08a', '700 13px'); x.beginPath(); x.arc(q[0], q[1], 5, 0, 7); x.fillStyle = '#ffe08a'; x.fill(); x.lineWidth = 1.5; x.strokeStyle = '#1b1300'; x.stroke(); }
    }
    if (this.wahl && this.sichtbar(this.wahl.p)) {
      const q = proj(this.wahl.p);
      x.beginPath(); x.arc(q[0], q[1], 11, 0, 7); x.lineWidth = 3; x.strokeStyle = '#ff6b8f'; x.stroke();
      x.beginPath(); x.arc(q[0], q[1], 4, 0, 7); x.fillStyle = '#fff'; x.fill();
      this.text(this.wahl.name, q[0], q[1] - 18, '#fff', '700 15px', 'center');
    }
    kugel(); x.lineWidth = 1.5; x.strokeStyle = 'rgba(160,200,255,.5)'; x.stroke();
  }
  text(t, px, py, farbe, schrift, wo) {
    const x = this.x; x.font = schrift + ' system-ui, sans-serif'; x.textAlign = wo || 'left'; x.lineJoin = 'round';
    const w = x.measureText(t).width, li = wo === 'center' ? px - w / 2 : px, v = Math.max(8 - li, Math.min(0, this.b - 8 - li - w));
    x.lineWidth = 3.5; x.strokeStyle = 'rgba(6,12,28,.85)'; x.strokeText(t, px + v, py); x.fillStyle = farbe; x.fillText(t, px + v, py);
    return [li + v, py - 12, w, 16];
  }
  staedteZeichnen() {                              // staedte: [{lon, lat, name, rang}], rang 0 = immer beschriftet
    const { x, proj } = this, belegt = [];
    if (this.wahl && this.sichtbar(this.wahl.p)) { const q = proj(this.wahl.p); belegt.push([q[0] - 60, q[1] - 34, 120, 48]); }
    for (const s of this.staedte) {
      if (s.rang > 1 + this.zoom) continue;
      const p = [s.lon, s.lat];
      if (!this.sichtbar(p)) continue;
      const q = proj(p);
      if (q[0] < 0 || q[1] < 0 || q[0] > this.b || q[1] > this.b) continue;
      x.beginPath(); x.arc(q[0], q[1], s.rang ? 1.8 : 2.8, 0, 7); x.fillStyle = '#ffd9a0'; x.fill();
      if (s.rang > this.zoom - 1 && s.rang) continue;
      x.font = '12px system-ui, sans-serif';
      const k = [q[0] + 6, q[1] - 8, x.measureText(s.name).width + 4, 15];
      const m = this.b / 2, rand = a => Math.hypot(a - m, q[1] - m) > m - 6;       // Schrift nicht am runden Rand abschneiden
      if (rand(k[0]) || rand(k[0] + k[2]) || belegt.some(o => k[0] < o[0] + o[2] && o[0] < k[0] + k[2] && k[1] < o[1] + o[3] && o[1] < k[1] + k[3])) continue;
      belegt.push(k); this.text(s.name, q[0] + 6, q[1] + 4, '#f3f6ff', '12px');
    }
  }
  stelle(e) { const k = this.c.getBoundingClientRect(); return [e.clientX - k.left, e.clientY - k.top]; }
  tippe(px, py) {
    let best = null, bd = 16;                       // Stadt in Reichweite des Fingers, sonst der Punkt selbst
    for (const s of this.staedte) {
      if (s.rang > 1 + this.zoom || !this.sichtbar([s.lon, s.lat])) continue;
      const q = this.proj([s.lon, s.lat]), d = Math.hypot(q[0] - px, q[1] - py) + s.rang;
      if (d < bd) { bd = d; best = s; }
    }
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
