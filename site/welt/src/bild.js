// Satellitenbild auf der Kugel (WebGL): Grundbild und nachgeladene Kacheln aus karte/ (karte_bauen.py), Nachtseite mit Lichtern.
// Ohne WebGL liefert Bild.gibtEs false, dann zeichnet globus.js die einfache Karte.
const S = 512, N = 24, R = Math.PI / 180;
const VS = `attribute vec2 p;uniform vec4 k;uniform vec4 m;uniform vec2 s;varying vec2 t;varying float z;varying vec3 e;
void main(){float lo=mix(k.x,k.z,p.x),la=mix(k.y,k.w,p.y),c=cos(la),d=lo-m.x;
float y=m.w*sin(la)-m.z*c*cos(d);z=m.z*sin(la)+m.w*c*cos(d);e=vec3(c*cos(lo),c*sin(lo),sin(la));t=p;
gl_Position=vec4(c*sin(d)*s.x,y*s.x,0.,1.);}`;
const FS = `precision highp float;varying vec2 t;varying float z;varying vec3 e;uniform sampler2D b,l;uniform vec3 o;uniform float n;uniform float h;uniform vec4 k;
void main(){if(z<0.)discard;vec3 c=texture2D(b,t).rgb;c=pow(c,vec3(.8))*1.12;
if(n>0.){float s=dot(normalize(e),o);float f=smoothstep(-.31,.02,s);
vec2 u=vec2((k.x+(k.z-k.x)*t.x)/6.2831853+.5,.5-(k.y+(k.w-k.y)*t.y)/3.1415927);if(h>.5)u=t;
vec3 q=texture2D(l,u).rgb;vec3 w=c*vec3(.2,.24,.38)+pow(max(q-vec3(.12,.12,.15),0.),vec3(.62))*vec3(1.35,1.1,.7)*n;c=mix(w,c,max(f,1.-n));}
c*=.72+.28*smoothstep(0.,.35,z);gl_FragColor=vec4(c,1.);}`;

export class Bild {
  constructor(canvas, basis, neu) {
    this.c = canvas; this.basis = basis; this.neu = neu; this.k = new Map(); this.lauf = 0; this.offen = 0;
    const g = this.g = canvas.getContext('webgl', { antialias: true, alpha: true, premultipliedAlpha: false });
    if (!g || g.getParameter(g.MAX_TEXTURE_SIZE) < 2048 || !(g.getShaderPrecisionFormat(g.FRAGMENT_SHADER, g.HIGH_FLOAT) || {}).precision) { this.gibtEs = false; return; }
    this.gibtEs = this.einrichten();
    canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); this.verloren = true; });
    canvas.addEventListener('webglcontextrestored', () => { this.verloren = false; this.k.clear(); this.grund = this.nacht = null; this.einrichten(); this.lade(); neu(); });
  }
  einrichten() {
    const g = this.g, p = g.createProgram();
    for (const [a, q] of [[g.VERTEX_SHADER, VS], [g.FRAGMENT_SHADER, FS]]) { const s = g.createShader(a); g.shaderSource(s, q); g.compileShader(s); if (!g.getShaderParameter(s, g.COMPILE_STATUS)) { console.warn(g.getShaderInfoLog(s)); return false; } g.attachShader(p, s); }
    g.linkProgram(p); if (!g.getProgramParameter(p, g.LINK_STATUS)) return false;
    g.useProgram(p); this.u = Object.fromEntries(['k', 'm', 's', 'b', 'l', 'o', 'n', 'h'].map(x => [x, g.getUniformLocation(p, x)]));
    const gitter = n => { const v = [], i = []; for (let y = 0; y <= n; y++) for (let x = 0; x <= n; x++) v.push(x / n, y / n); for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const a = y * (n + 1) + x; i.push(a, a + 1, a + n + 1, a + 1, a + n + 2, a + n + 1); }
      const vb = g.createBuffer(), ib = g.createBuffer(); g.bindBuffer(g.ARRAY_BUFFER, vb); g.bufferData(g.ARRAY_BUFFER, new Float32Array(v), g.STATIC_DRAW); g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, ib); g.bufferData(g.ELEMENT_ARRAY_BUFFER, new Uint16Array(i), g.STATIC_DRAW); return { vb, ib, n: i.length }; };
    this.fein = gitter(N); this.kugel = gitter(120); g.enableVertexAttribArray(0); g.bindAttribLocation(p, 0, 'p'); g.linkProgram(p); g.useProgram(p);
    this.u = Object.fromEntries(['k', 'm', 's', 'b', 'l', 'o', 'n', 'h'].map(x => [x, g.getUniformLocation(p, x)]));
    this.leer = this.textur(null); return true;
  }
  textur(bild) {
    const g = this.g, t = g.createTexture(); g.bindTexture(g.TEXTURE_2D, t); g.pixelStorei(g.UNPACK_FLIP_Y_WEBGL, false);
    if (bild) g.texImage2D(g.TEXTURE_2D, 0, g.RGB, g.RGB, g.UNSIGNED_BYTE, bild); else g.texImage2D(g.TEXTURE_2D, 0, g.RGB, 1, 1, 0, g.RGB, g.UNSIGNED_BYTE, new Uint8Array([10, 30, 60]));
    for (const [a, b] of [[g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE], [g.TEXTURE_MAG_FILTER, g.LINEAR]]) g.texParameteri(g.TEXTURE_2D, a, b);
    const pot = bild && !(bild.width & (bild.width - 1)) && !(bild.height & (bild.height - 1));
    if (pot) g.generateMipmap(g.TEXTURE_2D); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, pot ? g.LINEAR_MIPMAP_LINEAR : g.LINEAR); return t;
  }
  hol(u) { return new Promise((ok, nein) => { const b = new Image(); b.decoding = 'async'; b.onload = () => ok(b); b.onerror = nein; b.src = this.basis + u; }); }
  async lade() {
    if (!this.gibtEs || this.geladen) return; this.geladen = true;
    try { this.grund = this.textur(await this.hol('grund_klein.webp')); this.neu(); } catch (e) { this.geladen = false; return; }
    fetch(this.basis + 'index.json').then(r => r.json()).then(d => { this.index = d.stufe6; this.licht = d.licht; this.neu(); }).catch(() => {});
    this.hol('nacht.webp').then(b => { this.nacht = this.textur(b); this.neu(); }).catch(() => {});
    if (this.g.getParameter(this.g.MAX_TEXTURE_SIZE) >= 4096) this.hol('grund.webp').then(b => { this.g.deleteTexture(this.grund); this.grund = this.textur(b); this.neu(); }).catch(() => {});
  }
  /** Kacheln im Ausschnitt; umkehr(x, y) -> [lon, lat] oder null */
  auswahl(z, r, b, umkehr) {
    const sp = 288 / 2 ** z, br = 360 / sp, ho = 180 / sp, m = new Map(), T = 14;
    for (let i = 0; i <= T; i++) for (let j = 0; j <= T; j++) {
      const p = umkehr(b * i / T, b * j / T); if (!p) continue;
      const c = Math.min(br - 1, Math.max(0, Math.floor((p[0] + 180) / sp))), q = Math.min(ho - 1, Math.max(0, Math.floor((90 - p[1]) / sp)));
      if (z === 6 && !(this.index && this.index[q] && this.index[q][c] === '1')) continue;
      m.set(`${z}/${q}/${c}`, [z, q, c]);
    }
    return [...m.values()];
  }
  zeichne({ mitte, r, b, dpr, sonne, umkehr }) {
    if (!this.gibtEs || this.verloren || !this.grund) return false;
    const g = this.g, w = Math.round(b * dpr); if (this.c.width !== w) this.c.width = this.c.height = w;
    g.viewport(0, 0, w, w); g.clearColor(0, 0, 0, 0); g.clear(g.COLOR_BUFFER_BIT); this.lauf++;
    const la = mitte[1] * R; g.uniform4f(this.u.m, mitte[0] * R, 0, Math.sin(la), Math.cos(la)); g.uniform2f(this.u.s, 2 * r / b, 0);
    const an = sonne && this.nacht; g.uniform1f(this.u.n, an ? Math.max(.7, Math.min(1, 1 - (2 * r / b - 3) / 25)) : 0); g.uniform1i(this.u.b, 0); g.uniform1i(this.u.l, 1);
    if (an) { const c = Math.cos(sonne.lat * R); g.uniform3f(this.u.o, c * Math.cos(sonne.lon * R), c * Math.sin(sonne.lon * R), Math.sin(sonne.lat * R)); }
    g.activeTexture(g.TEXTURE1); g.bindTexture(g.TEXTURE_2D, this.nacht || this.leer); g.activeTexture(g.TEXTURE0);
    this.teil(this.kugel, this.grund, -180, 90, 180, -90);
    const bedarf = r * dpr * R; let z = 0;                       // Bildpunkte je Grad; Stufe z hat 512 / (288 / 2^z)
    for (const k of [3, 4, 5, 6]) if (bedarf > 512 / (288 / 2 ** k) * .62 || (k === 3 && bedarf > 11.5)) z = k;
    if (z) for (let k = Math.max(4, z - 1); k <= z; k++) for (const [s, q, c] of this.auswahl(k, r, b, umkehr)) {
      const t = this.kachel(s, q, c), sp = 288 / 2 ** s, l = an && this.licht && this.licht[s] && this.licht[s][q][c] === '1' ? this.kachel('n' + s, q, c) : null; if (t) this.teil(this.fein, t, -180 + c * sp, 90 - q * sp, -180 + (c + 1) * sp, 90 - (q + 1) * sp, l);
    }
    return true;
  }
  teil(m, t, w, n, o, s, licht) {                     // licht: eigene Lichterkachel, sonst das Weltbild der Nacht
    const g = this.g; g.uniform1f(this.u.h, licht ? 1 : 0); g.activeTexture(g.TEXTURE1); g.bindTexture(g.TEXTURE_2D, licht || this.nacht || this.leer); g.activeTexture(g.TEXTURE0); g.bindBuffer(g.ARRAY_BUFFER, m.vb); g.vertexAttribPointer(0, 2, g.FLOAT, false, 0, 0); g.bindBuffer(g.ELEMENT_ARRAY_BUFFER, m.ib);
    g.bindTexture(g.TEXTURE_2D, t); g.uniform4f(this.u.k, w * R, n * R, o * R, s * R); g.drawElements(g.TRIANGLES, m.n, g.UNSIGNED_SHORT, 0);
  }
  kachel(z, q, c) {
    const n = `${z}/${q}/${c}`; let e = this.k.get(n);
    if (e) { e.l = this.lauf; return e.t; }
    if (this.offen >= 10) { this.spaeter ||= setTimeout(() => { this.spaeter = 0; this.neu(); }, 120); return null; }
    e = { l: this.lauf, t: null }; this.k.set(n, e); this.offen++;
    this.hol(n + '.webp').then(b => { e.t = this.textur(b); this.raeumen(); }).catch(() => {}).finally(() => { this.offen--; this.neu(); });
    return null;
  }
  raeumen() {
    if (this.k.size < 150) return;
    for (const [n, e] of [...this.k].sort((a, b) => a[1].l - b[1].l).slice(0, 30)) if (e.l < this.lauf - 1) { if (e.t) this.g.deleteTexture(e.t); this.k.delete(n); }
  }
}
