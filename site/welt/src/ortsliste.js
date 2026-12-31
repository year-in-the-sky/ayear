// Weltweite Ortsliste (daten/orte.json, GeoNames, rund 65 000 Orte ab 5000 Einwohnern): Suche, naechster Ort, Orte im Ausschnitt.
const R = Math.PI / 180;
export class Ortsliste {
  constructor(d, eigene, norm) {                    // eigene: {index: Name} in der Schrift der Seite
    this.n = d.n.split('\n'); this.l = d.l; this.p = d.p; this.z = d.zonen; this.r = d.regionen; this.e = eigene || {}; this.norm = norm;
    const N = this.n.length, v = this.v = new Float32Array(3 * N);
    for (let i = 0; i < N; i++) { const la = d.p[5 * i] / 100 * R, lo = d.p[5 * i + 1] / 100 * R, c = Math.cos(la); v[3 * i] = c * Math.cos(lo); v[3 * i + 1] = c * Math.sin(lo); v[3 * i + 2] = Math.sin(la); }
  }
  ort(i) {
    const p = this.p;
    return { id: '', nr: i, name: this.e[i] || this.n[i], name_en: this.n[i], land: this.l.substr(2 * i, 2), region: this.r[p[5 * i + 4]], lat: p[5 * i] / 100, lon: p[5 * i + 1] / 100, h: p[5 * i + 2], tz: this.z[p[5 * i + 3]] };
  }
  suche(q, n) {                                     // q schon normalisiert; Reihenfolge: genauer Name, Anfang des Namens, dann Anfang eines Worts, je nach Einwohnern
    if (!this.s) this.s = this.n.map((x, i) => ' ' + this.norm(x) + (this.e[i] ? ' ' + this.norm(this.e[i]) : ''));
    const g = [], a = [], b = [], w = ' ' + q;
    for (let i = 0; i < this.s.length; i++) {
      const k = this.s[i].indexOf(w); if (k < 0) continue;
      if (this.s[i] === w || (this.e[i] && this.norm(this.e[i]) === q)) g.push(i); else if (k === 0) a.push(i); else b.push(i);
    }
    return g.concat(a, b).slice(0, n).map(i => this.ort(i));
  }
  naechster(lat, lon) {
    const c = Math.cos(lat * R), x = c * Math.cos(lon * R), y = c * Math.sin(lon * R), z = Math.sin(lat * R), v = this.v; let b = -2, k = 0;
    for (let i = 0, j = 0; j < v.length; i++, j += 3) { const s = v[j] * x + v[j + 1] * y + v[j + 2] * z; if (s > b) { b = s; k = i; } }
    return { o: this.ort(k), km: Math.acos(Math.min(1, b)) * 6371 };
  }
  sichtbare([lon, lat], winkel, bis, f) {           // groesste zuerst; f gibt false zurueck, wenn genug
    const c = Math.cos(lat * R), x = c * Math.cos(lon * R), y = c * Math.sin(lon * R), z = Math.sin(lat * R), g = Math.cos(winkel), v = this.v, N = Math.min(bis, this.n.length);
    for (let i = 0; i < N; i++) { const j = 3 * i; if (v[j] * x + v[j + 1] * y + v[j + 2] * z > g) { const p = this.p; if (!f({ nr: i, name: this.e[i] || this.n[i], lat: p[5 * i] / 100, lon: p[5 * i + 1] / 100 })) return; } }
  }
}
