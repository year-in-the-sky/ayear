// Sonnensystem-Explorer fuer Year in the Sky (/sonnensystem/). Three.js (MIT), Daten von NASA/JPL (Horizons, SBDB,
// Standish), Texturen von Solar System Scope (CC BY 4.0). Gebaut mit esbuild zu ../sonnensystem.js (siehe README.md).
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import * as B from './bahnen.js';
import { modell, LAGE } from './modelle.js';
import { json2satrec } from '../node_modules/satellite.js/dist/io.js';
import { propagate } from '../node_modules/satellite.js/dist/propagation.js';

const W = document.getElementById('ss');
const X = window.YISTX || null;                   // weitere Sprachen: {lang, locale, rtl, t: {englischer Text: Uebersetzung}}; was fehlt, erscheint englisch
const LANG = X ? X.lang : W.dataset.lang === 'en' ? 'en' : 'de', LOC = X ? X.locale : LOC;
const T = (de, en) => (LANG === 'de' ? de : X ? X.t[en] || en : en);
const TW = (de, en, w) => T(de, en).replace(/\{(\w+)\}/g, (m, k) => k in w ? w[k] : m);      // Satz mit Platzhaltern
const nam = k => (!X ? k[LANG] : k.typ === 'mission' ? k.en : k.typ === 'erdsat' ? X.t['@' + k.en] || k.en : X.t['@' + k.en] || X.t[k.en] || k.en);      // '@Moon': der Erdmond, 'Moon' ist die Objektart
const BASIS = W.dataset.basis || './';
const SAT = W.dataset.sat || '';
const SATBAHNEN = W.dataset.satbahnen || '';
const AU = B.AU_KM;
const HANDY = matchMedia('(pointer: coarse)').matches || innerWidth < 700;
const TEX2K = !HANDY && Math.min(screen.width, screen.height) * (devicePixelRatio || 1) > 1000;
const zahl = (x, n = 0) => x.toLocaleString(LOC, { maximumFractionDigits: n, minimumFractionDigits: n });

// ---------- Texte ----------
const ART = {
  stern: T('Stern', 'Star'), planet: T('Planet', 'Planet'), mond: T('Mond', 'Moon'), zwerg: T('Zwergplanet', 'Dwarf planet'),
  asteroid: T('Asteroid', 'Asteroid'), komet: T('Komet', 'Comet'), teleskop: T('Weltraumteleskop', 'Space telescope'),
  sonde: T('Raumsonde', 'Spacecraft'), erdsat: T('Erdsatellit', 'Earth satellite'),
};
const TEXT = {
  sonne: T('Unser Stern vereint 99,86 % der Masse des Sonnensystems und ist 1,39 Millionen km groß.', 'Our star holds 99.86% of the mass of the Solar System and is 1.39 million km across.'),
  merkur: T('Der kleinste Planet und der sonnennächste: Ein Merkurjahr dauert 88 Tage.', 'The smallest planet and the closest to the Sun: a year on Mercury lasts 88 days.'),
  venus: T('Fast so groß wie die Erde, unter dichten Wolken aus Schwefelsäure aber über 460 °C heiß.', 'Almost as large as Earth, but hotter than 460 °C under thick clouds of sulphuric acid.'),
  erde: T('Unsere Heimat. Auf der Nachtseite leuchten die Städte, die Wolken ziehen mit.', 'Our home. City lights glow on the night side, the clouds drift along.'),
  mars: T('Der rote Planet mit dem höchsten Vulkan des Sonnensystems, Olympus Mons.', 'The red planet with the highest volcano in the Solar System, Olympus Mons.'),
  jupiter: T('Der größte Planet, 318 Erdmassen schwer. Die Schatten seiner Monde wandern als schwarze Punkte über die Wolken.', 'The largest planet, 318 times Earth\'s mass. The shadows of its moons cross the clouds as black dots.'),
  saturn: T('Der Ringplanet: Die Ringe aus Eis sind 280 000 km breit, meist aber nur einige zehn Meter dick. Saturn wirft seinen Schatten auf die Ringe.', 'The ringed planet: its icy rings are 280,000 km wide but mostly only tens of metres thick. Saturn casts its shadow on the rings.'),
  uranus: T('Ein Eisriese, der um 98° gekippt auf der Seite um die Sonne rollt.', 'An ice giant that rolls around the Sun on its side, tilted by 98°.'),
  neptun: T('Der äußerste Planet, mit den schnellsten Winden im Sonnensystem.', 'The outermost planet, with the fastest winds in the Solar System.'),
  mond: T('Der Erdmond, im Mittel 384 400 km entfernt. Bei einer Mondfinsternis färbt der Erdschatten ihn rot.', 'Earth\'s Moon, 384,400 km away on average. During a lunar eclipse Earth\'s shadow turns it red.'),
  io: T('Der vulkanisch aktivste Körper des Sonnensystems.', 'The most volcanically active body in the Solar System.'),
  europa: T('Unter dem Eispanzer liegt ein Ozean, Ziel von Europa Clipper.', 'An ocean lies beneath its ice shell, the target of Europa Clipper.'),
  ganymed: T('Der größte Mond des Sonnensystems, größer als Merkur; Ziel von JUICE.', 'The largest moon in the Solar System, larger than Mercury; the target of JUICE.'),
  titan: T('Mit dichter Atmosphäre und Seen aus Methan.', 'With a thick atmosphere and lakes of methane.'),
  enceladus: T('Aus Spalten am Südpol schießen Fontänen aus Wasser.', 'Fountains of water shoot from cracks at its south pole.'),
  triton: T('Umläuft Neptun rückwärts, wohl ein eingefangenes Kuipergürtel-Objekt.', 'Orbits Neptune backwards, probably a captured Kuiper belt object.'),
  iss: T('Die Internationale Raumstation, seit November 2000 ständig bewohnt. Sie umrundet die Erde in gut 90 Minuten in etwa 420 km Höhe.', 'The International Space Station, continuously inhabited since November 2000. It circles Earth in just over 90 minutes at about 420 km altitude.'),
  tiangong: T('Die chinesische Raumstation, seit 2021 bewohnt, in rund 380 km Höhe.', 'China\'s space station, inhabited since 2021, at about 380 km altitude.'),
  hubble: T('Das Weltraumteleskop von NASA und ESA, seit 1990 im All, in gut 500 km Höhe.', 'The NASA/ESA space telescope, in orbit since 1990, at just over 500 km altitude.'),
  charon: T('So groß im Verhältnis zu Pluto, dass beide um einen Punkt zwischen sich kreisen.', 'So large compared to Pluto that both orbit a point between them.'),
};

const PLANETEN = [
  ['199', 'merkur', 'Merkur', 'Mercury', 2439.7, '#b8ad9e', 0],
  ['299', 'venus', 'Venus', 'Venus', 6051.8, '#e8cf9a', 0],
  ['3', 'erde', 'Erde', 'Earth', 6371.0, '#7fb2ff', 0.00335],
  ['499', 'mars', 'Mars', 'Mars', 3389.5, '#e0754a', 0.0059],
  ['599', 'jupiter', 'Jupiter', 'Jupiter', 69911, '#e3c194', 0.0649],
  ['699', 'saturn', 'Saturn', 'Saturn', 58232, '#e9d79c', 0.098],
  ['799', 'uranus', 'Uranus', 'Uranus', 25362, '#a6e1e8', 0.023],
  ['899', 'neptun', 'Neptun', 'Neptune', 24622, '#7393ff', 0.017],
];
const NAIF_PLANET = { 399: 'erde', 499: 'mars', 599: 'jupiter', 699: 'saturn', 799: 'uranus', 899: 'neptun', 999: 'pluto', 199: 'merkur', 10: 'sonne' };
const ROT_ID = { sonne: '10', merkur: '199', venus: '299', erde: '399', mond: '301', mars: '499', jupiter: '599', saturn: '699', uranus: '799', neptun: '899', pluto: '134340' };
const KLEIN_FARBE = { zwerg: '#d8c3a5', asteroid: '#b3aa9b', komet: '#8fe3ff' };
const KLEIN_R = { 134340: 1188, 136199: 1163, 136108: 816, 136472: 715, 225088: 615, 50000: 545, 90377: 500, 486958: 9, '12P': 15, 'C/2023 A3': 3, '3I': 1 };
const KLEIN_TON = { 134340: '#d9bf9c', 1: '#9a958d', 136199: '#eeeeee', 136108: '#e8e8e8', 136472: '#c99b7d', 225088: '#b9705a', 50000: '#a8705a', 90377: '#c0604a', 486958: '#c07a5e' };
const slug = s => s.toLowerCase().replace(/[^a-z0-9]/g, '');

// ---------- Oberflaeche ----------
const svg = p => `<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="currentColor">${p}</svg>`;
const ICON = {
  zurueck: svg('<path d="M11 6v12L2 12zM21 6v12l-9-6z"/>'), vor: svg('<path d="M13 6v12l9-6zM3 6v12l9-6z"/>'),
  pause: svg('<path d="M6 5h4v14H6zM14 5h4v14h-4z"/>'), play: svg('<path d="M7 5v14l12-7z"/>'),
  voll: svg('<path d="M4 4h6v2H6v4H4zM14 4h6v6h-2V6h-4zM4 14h2v4h4v2H4zM18 14h2v6h-6v-2h4z"/>'),
};
W.innerHTML = `<div class="ss-buehne">
<canvas class="ss-canvas" aria-label="${T('3D-Ansicht des Sonnensystems', '3D view of the Solar System')}"></canvas>
<div class="ss-marken" aria-label="${T('Objekte', 'Objects')}"></div>
<div class="ss-oben">
  <div class="ss-zeit"><output class="ss-datum" aria-live="off"></output><button type="button" class="ss-jetzt">${T('Jetzt', 'Now')}</button></div>
  <label class="ss-wahl"><span class="vh">${T('Objekt wählen', 'Choose object')}</span><select class="ss-objekt"></select></label>
  <div class="ss-knoepfe">
    <button type="button" class="ss-tour" aria-pressed="false">${T('Durchflug', 'Fly-through')}</button>
    <button type="button" class="ss-ebenenknopf" aria-expanded="false">${T('Ebenen', 'Layers')}</button>
    <button type="button" class="ss-voll" aria-label="${T('Vollbild', 'Full screen')}">${ICON.voll}</button>
  </div>
</div>
<div class="ss-ebenen" hidden></div>
<div class="ss-info" hidden></div>
<div class="ss-unten">
  <button type="button" class="ss-lang" aria-label="${T('langsamer / rückwärts', 'slower / backwards')}">${ICON.zurueck}</button>
  <button type="button" class="ss-play" aria-label="${T('Anhalten', 'Pause')}">${ICON.pause}</button>
  <button type="button" class="ss-schnell" aria-label="${T('schneller', 'faster')}">${ICON.vor}</button>
  <output class="ss-tempo"></output>
  <input class="ss-regler" type="range" aria-label="${T('Datum', 'Date')}">
</div>
<p class="ss-laden">${T('Lade Bahndaten und Texturen …', 'Loading orbits and textures …')}</p>
</div>`;
const $ = s => W.querySelector(s);
const canvas = $('.ss-canvas'), markenBox = $('.ss-marken'), infoBox = $('.ss-info'), ebenenBox = $('.ss-ebenen');

// ---------- Zeit ----------
const TEMPI = [[-365.25, T('−1 Jahr/s', '−1 year/s')], [-30, T('−1 Monat/s', '−1 month/s')], [-7, T('−1 Woche/s', '−1 week/s')],
  [-1, T('−1 Tag/s', '−1 day/s')], [1 / 86400, T('Echtzeit', 'Real time')], [1 / 24, T('1 Stunde/s', '1 hour/s')],
  [1, T('1 Tag/s', '1 day/s')], [7, T('1 Woche/s', '1 week/s')], [30, T('1 Monat/s', '1 month/s')], [365.25, T('1 Jahr/s', '1 year/s')]];
let tempo = 4, laeuft = true, gem = null;            // gem: laufender Geminiden-Ablauf
let d = B.dJetzt();
const D_MIN = B.datumZuD(Date.UTC(1977, 7, 21)), D_MAX = B.datumZuD(Date.UTC(2045, 0, 1));
const regler = $('.ss-regler');
regler.min = Math.ceil(D_MIN); regler.max = Math.floor(D_MAX); regler.step = 1;
const ORTZ = window.YISOrt && window.YISOrt.lies(), fmt_ = new Intl.DateTimeFormat(LOC, { dateStyle: 'medium', timeStyle: 'short', ...(ORTZ ? { timeZone: ORTZ.tz } : {}) });
const fmt = { format: d => fmt_.format(d) + (ORTZ ? ' ' + window.YISOrt.versatz(ORTZ.tz, d) : '') };      // Ortszeit des gewaehlten Orts, sonst die des Browsers
const fmtTag = new Intl.DateTimeFormat(LOC, { dateStyle: 'medium' });

function zeigeTempo() {
  $('.ss-tempo').textContent = gem && gem.zeit ? T('Geminiden', 'Geminids') : TEMPI[tempo][1];
  $('.ss-play').innerHTML = laeuft ? ICON.pause : ICON.play;
  $('.ss-play').setAttribute('aria-label', laeuft ? T('Anhalten', 'Pause') : T('Abspielen', 'Play'));
}
$('.ss-lang').onclick = () => { gemZeitAus(); tempo = Math.max(0, tempo - 1); laeuft = true; zeigeTempo(); };
$('.ss-schnell').onclick = () => { gemZeitAus(); tempo = Math.min(TEMPI.length - 1, tempo + 1); laeuft = true; zeigeTempo(); };
$('.ss-play').onclick = () => { if (gem && gem.zeit && !laeuft && d >= gem.ende - 1e-6) d = GEM.d - 10; laeuft = !laeuft; zeigeTempo(); };
$('.ss-jetzt').onclick = () => { gemStopp(); d = B.dJetzt(); tempo = 4; laeuft = true; zeigeTempo(); };
regler.oninput = () => { gemZeitAus(); d = +regler.value + (d % 1 + 1) % 1; };
zeigeTempo();

// ---------- Renderer, Szene, Kamera ----------
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: !HANDY || devicePixelRatio < 2, logarithmicDepthBuffer: true, powerPreference: 'high-performance' });
} catch (e) {
  $('.ss-laden').textContent = T('Dieser Browser kann kein WebGL. Die Tabelle unten zeigt die Positionen trotzdem.', 'This browser cannot run WebGL. The table below still shows the positions.');
  throw e;
}
renderer.setPixelRatio(Math.min(devicePixelRatio || 1, HANDY ? 1.75 : 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
const szene = new THREE.Scene();
const kamera = new THREE.PerspectiveCamera(45, 1, 1e-10, 1e5);
kamera.position.set(0, 2.2, 3.6);
const steuer = new OrbitControls(kamera, canvas);
steuer.enableDamping = true; steuer.dampingFactor = 0.08; steuer.enablePan = false;
steuer.zoomSpeed = 1.4; steuer.rotateSpeed = 0.6; steuer.minDistance = 1e-9; steuer.maxDistance = 3000;
steuer.autoRotate = true; steuer.autoRotateSpeed = 0.25;
szene.add(new THREE.AmbientLight(0xffffff, 0.12));
const licht = new THREE.PointLight(0xffffff, 2.6, 0, 0);
szene.add(licht);

const lader = new THREE.TextureLoader();
const texCache = {};
function tex(name, gross = false) {
  const n = `${name}_${gross ? 2 : 1}k.jpg`;
  if (!texCache[n]) {
    texCache[n] = lader.load(BASIS + 'tex/' + n);
    texCache[n].colorSpace = THREE.SRGBColorSpace;
    texCache[n].anisotropy = 4;
  }
  return texCache[n];
}

// ekliptikal (x, y, z) -> Szene (x, z, -y): Ekliptiknord oben
const SZ = (v, out = new THREE.Vector3()) => out.set(v[0], v[2], -v[1]);

// Sternhimmel (Milchstrasse, aequatoriale Karte): Kugel um die Kamera
{
  const g = new THREE.SphereGeometry(1, 64, 32);
  const m = new THREE.MeshBasicMaterial({ map: tex('milchstrasse', TEX2K), side: THREE.BackSide, depthWrite: false, toneMapped: false });
  m.color.setScalar(0.55);
  var himmel = new THREE.Mesh(g, m);
  himmel.renderOrder = -10;
  himmel.scale.set(-1, 1, 1).multiplyScalar(5e4);
  // Weltpol -> Szene: aequatorialer Pol in Ekliptik (0, -sin e, cos e)
  himmel.rotation.x = 0;
  const pol = SZ([0, -Math.sin(B.EPS), Math.cos(B.EPS)]).normalize();
  himmel.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), pol);
  himmel.frustumCulled = false;
  szene.add(himmel);
}

// ---------- Shader ----------
const LOG_V = '#include <common>\n#include <logdepthbuf_pars_vertex>\n';
const LOG_F = '#include <logdepthbuf_pars_fragment>\n';
const SCHATTEN_GLSL = `
uniform vec3 sonne; uniform float sonneWinkel; uniform vec4 verdeck[5]; uniform int nVerdeck;
float schattenVon(vec3 p, vec4 o){
  vec3 v = o.xyz - p; float l = length(v);
  if (dot(v, sonne) <= 0.0 || l < 1e-30) return 1.0;
  float ao = asin(min(1.0, o.w / l));
  float th = asin(min(1.0, length(cross(v / l, sonne))));
  float as_ = sonneWinkel;
  float voll = 1.0 - min(1.0, (ao * ao) / (as_ * as_));
  return mix(voll, 1.0, smoothstep(abs(ao - as_), ao + as_, th));
}
float schatten(vec3 p){ float s = 1.0; for (int k = 0; k < 5; k++){ if (k >= nVerdeck) break; s *= schattenVon(p, verdeck[k]); } return s; }
`;
function koerperMaterial(opt) {
  const u = {
    karte: { value: opt.karte || null }, farbe: { value: new THREE.Color(opt.farbe || '#888') }, mitKarte: { value: opt.karte ? 1 : 0 },
    sonne: { value: new THREE.Vector3(1, 0, 0) }, sonneWinkel: { value: 0.0047 },
    verdeck: { value: Array.from({ length: 5 }, () => new THREE.Vector4()) }, nVerdeck: { value: 0 },
    ring: { value: 0 }, ringPol: { value: new THREE.Vector3(0, 1, 0) }, ringR: { value: new THREE.Vector2(1, 2) }, ringKarte: { value: null },
    nacht: { value: 0 }, nachtKarte: { value: null }, atmo: { value: opt.atmo || 0 }, atmoFarbe: { value: new THREE.Color(opt.atmoFarbe || '#6fa8ff') },
    kamRel: { value: new THREE.Vector3() }, rot: { value: opt.rot || 0 }, wolken: { value: opt.wolken ? 1 : 0 }, hell: { value: opt.hell || 1 },
  };
  return new THREE.ShaderMaterial({
    uniforms: u, transparent: !!opt.wolken, depthWrite: !opt.wolken,
    vertexShader: LOG_V + `varying vec2 vUv; varying vec3 vN; varying vec3 vRel;
      void main(){ vUv = uv; vRel = mat3(modelMatrix) * position; vN = normalize(mat3(modelMatrix) * normal);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        #include <logdepthbuf_vertex>
      }`,
    fragmentShader: LOG_F + SCHATTEN_GLSL + `
      uniform sampler2D karte; uniform vec3 farbe; uniform float mitKarte;
      uniform float ring; uniform vec3 ringPol; uniform vec2 ringR; uniform sampler2D ringKarte;
      uniform float nacht; uniform sampler2D nachtKarte; uniform float atmo; uniform vec3 atmoFarbe; uniform vec3 kamRel;
      uniform float rot; uniform float wolken; uniform float hell;
      varying vec2 vUv; varying vec3 vN; varying vec3 vRel;
      void main(){
        vec3 N = normalize(vN);
        float ndl = dot(N, sonne);
        float s = schatten(vRel);
        if (ring > 0.5) {
          float den = dot(sonne, ringPol);
          if (abs(den) > 1e-4) {
            float lam = -dot(vRel, ringPol) / den;
            if (lam > 0.0) { float rho = length(vRel + sonne * lam);
              if (rho > ringR.x && rho < ringR.y) s *= 1.0 - 0.8 * texture2D(ringKarte, vec2((rho - ringR.x) / (ringR.y - ringR.x), 0.5)).a; }
          }
        }
        float l = smoothstep(-0.04, 0.25, ndl) * clamp(ndl * 0.6 + 0.4, 0.0, 1.0) * s;
        vec4 t = mitKarte > 0.5 ? texture2D(karte, vUv) : vec4(farbe, 1.0);
        if (wolken > 0.5) { gl_FragColor = vec4(vec3(0.02 + 1.05 * l), t.r * 0.85); }
        else {
          vec3 c = t.rgb * (0.025 + 1.1 * l * hell);
          if (nacht > 0.5) c += texture2D(nachtKarte, vUv).rgb * (1.0 - smoothstep(-0.2, 0.08, ndl)) * 1.2;
          if (rot > 0.5) c += t.rgb * vec3(0.32, 0.07, 0.02) * (1.0 - s) * smoothstep(-0.1, 0.2, ndl);
          if (atmo > 0.0) { vec3 V = normalize(kamRel - vRel); float f = pow(1.0 - max(dot(N, V), 0.0), 3.0);
            c += atmoFarbe * f * atmo * (0.15 + l); }
          gl_FragColor = vec4(c, 1.0);
        }
        #include <logdepthbuf_fragment>
        #include <colorspace_fragment>
      }`,
  });
}

function ringMaterial(karte) {
  return new THREE.ShaderMaterial({
    uniforms: { karte: { value: karte }, sonne: { value: new THREE.Vector3(1, 0, 0) }, sonneWinkel: { value: 0.0005 },
      verdeck: { value: Array.from({ length: 5 }, () => new THREE.Vector4()) }, nVerdeck: { value: 1 },
      r: { value: new THREE.Vector2(1, 2) }, pol: { value: new THREE.Vector3(0, 1, 0) }, kamRel: { value: new THREE.Vector3() } },
    transparent: true, depthWrite: false, side: THREE.DoubleSide,
    vertexShader: LOG_V + `varying vec3 vRel; varying float vRho;
      void main(){ vRel = mat3(modelMatrix) * position; vRho = length(position.xz);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        #include <logdepthbuf_vertex>
      }`,
    fragmentShader: LOG_F + SCHATTEN_GLSL + `uniform sampler2D karte; uniform vec2 r; uniform vec3 pol; uniform vec3 kamRel;
      varying vec3 vRel; varying float vRho;
      void main(){
        vec4 t = texture2D(karte, vec2((vRho - r.x) / (r.y - r.x), 0.5));
        float s = schatten(vRel);
        float seite = sign(dot(sonne, pol)) * sign(dot(kamRel - vRel, pol)) > 0.0 ? 1.0 : 0.45;
        gl_FragColor = vec4(t.rgb * (0.03 + 1.05 * s * seite), t.a * 0.95);
        #include <logdepthbuf_fragment>
        #include <colorspace_fragment>
      }`,
  });
}

function bahnMaterial(farbe, grund, hell) {
  return new THREE.ShaderMaterial({
    uniforms: { farbe: { value: new THREE.Color(farbe) }, jetzt: { value: 0 }, grund: { value: grund }, hell: { value: hell }, dimm: { value: 1 } },
    transparent: true, depthWrite: false,
    vertexShader: LOG_V + `attribute float phase; uniform float jetzt; uniform float grund; uniform float hell; varying float vA;
      void main(){ float a = phase < 0.0 ? grund + hell * 0.35 : grund + hell * pow(1.0 - fract(jetzt - phase), 5.0);
        vA = a; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        #include <logdepthbuf_vertex>
      }`,
    fragmentShader: LOG_F + `uniform vec3 farbe; uniform float dimm; varying float vA;
      void main(){ gl_FragColor = vec4(farbe, vA * dimm);
        #include <logdepthbuf_fragment>
        #include <colorspace_fragment>
      }`,
  });
}

function spurMaterial(farbe, tau) {
  return new THREE.ShaderMaterial({
    uniforms: { farbe: { value: new THREE.Color(farbe) }, jetzt: { value: 0 }, tau: { value: tau }, dimm: { value: 1 }, grund: { value: 0.05 } },
    transparent: true, depthWrite: false,
    vertexShader: LOG_V + `attribute float zeit; varying float vZ;
      void main(){ vZ = zeit; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        #include <logdepthbuf_vertex>
      }`,
    fragmentShader: LOG_F + `uniform vec3 farbe; uniform float jetzt; uniform float tau; uniform float dimm; uniform float grund; varying float vZ;
      void main(){
        float a;
        if (vZ <= jetzt) a = grund + 0.85 * exp(-(jetzt - vZ) / tau);
        else { a = 0.5 * exp(-(vZ - jetzt) / (2.0 * tau)) + grund * 0.6; if (fract(vZ / (tau * 0.06)) > 0.55) discard; }
        gl_FragColor = vec4(farbe, a * dimm);
        #include <logdepthbuf_fragment>
        #include <colorspace_fragment>
      }`,
  });
}

function wolkenMaterial(farbe, groesse) {
  return new THREE.ShaderMaterial({
    uniforms: { dt: { value: 0 }, farbe: { value: new THREE.Color(farbe) }, groesse: { value: groesse }, dimm: { value: 1 } },
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: LOG_V + `attribute vec3 el1; attribute vec3 el2; uniform float dt; uniform float groesse;
      void main(){
        float a = el1.x, e = el1.y, i = radians(el1.z), om = radians(el2.x), w = radians(el2.y);
        float M = radians(mod(el2.z + 0.9856076686 / (a * sqrt(a)) * dt, 360.0));
        float E = M + e * sin(M);
        for (int k = 0; k < 6; k++) E = E - (E - e * sin(E) - M) / (1.0 - e * cos(E));
        float xp = a * (cos(E) - e), yp = a * sqrt(1.0 - e * e) * sin(E);
        float cO = cos(om), sO = sin(om), ci = cos(i), si = sin(i), cw = cos(w), sw = sin(w);
        vec3 p = vec3((cO * cw - sO * sw * ci) * xp + (-cO * sw - sO * cw * ci) * yp,
                      (sO * cw + cO * sw * ci) * xp + (-sO * sw + cO * cw * ci) * yp,
                      (sw * si) * xp + (cw * si) * yp);
        gl_Position = projectionMatrix * modelViewMatrix * vec4(p.x, p.z, -p.y, 1.0);
        gl_PointSize = groesse;
        #include <logdepthbuf_vertex>
      }`,
    fragmentShader: LOG_F + `uniform vec3 farbe; uniform float dimm;
      void main(){ vec2 q = gl_PointCoord - 0.5; float r = dot(q, q); if (r > 0.25) discard;
        gl_FragColor = vec4(farbe * (1.0 - r * 3.0) * 0.75 * dimm, 1.0);
        #include <logdepthbuf_fragment>
        #include <colorspace_fragment>
      }`,
  });
}

function glanzTextur(innen, aussen) {
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const g = c.getContext('2d'), v = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  v.addColorStop(0, innen); v.addColorStop(0.2, innen.replace(/[\d.]+\)$/, '0.35)')); v.addColorStop(1, aussen);
  g.fillStyle = v; g.fillRect(0, 0, 128, 128);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

// ---------- Koerper ----------
const KUGEL = new THREE.SphereGeometry(1, 64, 32);
const KUGEL_K = new THREE.SphereGeometry(1, 24, 12);
const K = [];               // alle Objekte
const NACH_ID = {};
const tmpV = new THREE.Vector3(), tmpV2 = new THREE.Vector3();

function neu(k) {
  k.welt = [0, 0, 0]; k.sz = new THREE.Vector3(); k.sichtbar = true;
  k.anker = new THREE.Group(); szene.add(k.anker);
  K.push(k); NACH_ID[k.id] = k;
  return k;
}

function posBei(k, dd, out) {
  switch (k.typ) {
    case 'sonne': out[0] = out[1] = out[2] = 0; return out;
    case 'planet':
      B.planetPos(k.pl, dd, out);
      if (k.id === 'erde' && MOND) {                       // Standish gibt den Erde-Mond-Schwerpunkt
        const m = B.mondPos(MOND.m, dd, [0, 0, 0]);
        for (let j = 0; j < 3; j++) out[j] -= m[j] / 82.30056;
      }
      return out;
    case 'mond': {
      posBei(k.eltern, dd, out);
      const r = B.mondPos(k.m, dd, [0, 0, 0]);
      for (let j = 0; j < 3; j++) out[j] += r[j];
      return out;
    }
    case 'klein': return B.kleinPos(k.k, dd, out);
    case 'erdsat': {
      const r = satRel(k, dd);
      if (!r) return null;
      posBei(NACH_ID.erde, dd, out);
      for (let j = 0; j < 3; j++) out[j] += r[j];
      return out;
    }
    case 'mission': {
      const a = B.missionAbschnitt(k.m, dd);
      if (!a) return null;
      const z = NACH_ID[NAIF_PLANET[a.zentrum]];
      if (!z) return null;
      posBei(z, dd, out);
      const r = B.abschnittPos(a, dd, [0, 0, 0]);
      for (let j = 0; j < 3; j++) out[j] += r[j];
      return out;
    }
  }
  return out;
}
let MOND = null;

// Erdsatelliten: SGP4 (satellite.js) aus OMM von /sat/bahnen.json (CelesTrak); TEME ~ Aequator des Datums
function satRel(k, dd, v) {
  if (Math.abs(dd - k.epoche) > 25) return null;              // weit weg von der Epoche: zu ungenau
  const r = propagate(k.satrec, B.dZuDatum(dd));
  if (!r || !r.position || typeof r.position === 'boolean') return null;
  const p = r.position;
  if (v && r.velocity) B.aeqZuEkl(r.velocity.x, r.velocity.y, r.velocity.z, v);
  return B.aeqZuEkl(p.x / AU, p.y / AU, p.z / AU, [0, 0, 0]);
}

function ausrichten(k, dd) {
  const ax = B.achsen(ROT_ID[k.id], dd);
  if (!ax || !k.mesh) return;
  const P = SZ(ax.P), Mv = SZ(ax.M), Z = new THREE.Vector3().crossVectors(Mv, P);
  k.dreh.makeBasis(Mv, P, Z);
  k.mesh.quaternion.setFromRotationMatrix(k.dreh);
  if (k.wolken) { k.wolken.quaternion.copy(k.mesh.quaternion); k.wolken.rotateY(dd * 0.35); }
  if (k.ring) k.ring.quaternion.copy(k.mesh.quaternion);
  k.pol = P;
}

function baueKoerper(KD, MD) {
  const sonne = neu({ id: 'sonne', typ: 'sonne', de: 'Sonne', en: 'Sun', art: 'stern', radius: 695700 / AU, farbe: '#ffd27a', prio: 10 });
  sonne.mesh = new THREE.Mesh(KUGEL, new THREE.MeshBasicMaterial({ map: tex('sonne', TEX2K), toneMapped: false }));
  sonne.mesh.scale.setScalar(sonne.radius); sonne.anker.add(sonne.mesh); sonne.dreh = new THREE.Matrix4();
  sonne.glanz = new THREE.Sprite(new THREE.SpriteMaterial({ map: glanzTextur('rgba(255,236,190,1)', 'rgba(255,170,60,0)'),
    blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, toneMapped: false }));
  sonne.anker.add(sonne.glanz);

  const plIdx = {};
  for (const p of KD.planeten) plIdx[p.id] = p;
  for (const [naif, id, de, en, r, farbe, platt] of PLANETEN) {
    const k = neu({ id, typ: 'planet', pl: plIdx[naif], de, en, art: 'planet', radius: r / AU, farbe, prio: 9, platt });
    const opt = { karte: tex(id, TEX2K && ['erde', 'jupiter', 'mars', 'saturn', 'merkur'].includes(id)), farbe };
    if (id === 'erde') Object.assign(opt, { atmo: 0.9, atmoFarbe: '#5c9dff' });
    if (id === 'venus') Object.assign(opt, { atmo: 0.5, atmoFarbe: '#ffe2a8' });
    if (id === 'mars') Object.assign(opt, { atmo: 0.25, atmoFarbe: '#ff9a6a' });
    if (['uranus', 'neptun'].includes(id)) Object.assign(opt, { atmo: 0.4, atmoFarbe: farbe });
    k.mesh = new THREE.Mesh(KUGEL, koerperMaterial(opt));
    k.mesh.scale.set(k.radius, k.radius * (1 - platt), k.radius);
    k.anker.add(k.mesh); k.dreh = new THREE.Matrix4();
    if (id === 'erde') {
      k.mesh.material.uniforms.nacht.value = 1;
      k.mesh.material.uniforms.nachtKarte.value = tex('erde_nacht');
      k.wolken = new THREE.Mesh(KUGEL, koerperMaterial({ karte: tex('erde_wolken'), wolken: true }));
      k.wolken.scale.setScalar(k.radius * 1.006); k.anker.add(k.wolken);
    }
    if (id === 'saturn') {
      const r1 = 74658 / 58232, r2 = 136780 / 58232;
      const g = new THREE.RingGeometry(r1, r2, 160, 1); g.rotateX(-Math.PI / 2);
      const rt = lader.load(BASIS + 'tex/saturn_ring.png'); rt.colorSpace = THREE.SRGBColorSpace;
      k.ring = new THREE.Mesh(g, ringMaterial(rt));
      k.ring.material.uniforms.r.value.set(r1, r2);
      k.ring.scale.setScalar(k.radius); k.anker.add(k.ring);
      Object.assign(k.mesh.material.uniforms, {});
      k.mesh.material.uniforms.ring.value = 1;
      k.mesh.material.uniforms.ringKarte.value = rt;
      k.mesh.material.uniforms.ringR.value.set(r1 * k.radius, r2 * k.radius);
    }
  }

  // Kleinkoerper
  for (const s of KD.klein) {
    const id = slug(s.art === 'komet' ? s.s : s.de);
    const r = (s.radius || KLEIN_R[s.s] || (s.art === 'komet' ? 2 : 1)) / AU;
    const k = neu({ id, typ: 'klein', k: s, de: s.de, en: s.en, art: s.art, radius: r, farbe: KLEIN_FARBE[s.art],
      prio: s.art === 'zwerg' ? 6 : s.art === 'komet' ? 4 : 3, notiz: T(s.notiz_de, s.notiz_en) });
    if (s.s === '134340') { k.id = 'pluto'; NACH_ID.pluto = k; delete NACH_ID[id]; }
    let geo = KUGEL_K;
    if (s.art !== 'zwerg') {                                   // unregelmaessige Form
      geo = new THREE.IcosahedronGeometry(1, 3);
      const p = geo.attributes.position, v = new THREE.Vector3(), z = s.s.length * 7.1 + r * 1e9;
      for (let j = 0; j < p.count; j++) {
        v.fromBufferAttribute(p, j);
        const f = 1 + 0.18 * Math.sin(v.x * 3.1 + z) * Math.cos(v.y * 2.7 - z) + 0.08 * Math.sin(v.z * 7 + z * 2);
        v.multiplyScalar(f); p.setXYZ(j, v.x, v.y * 0.8, v.z * 0.9);
      }
      geo.computeVertexNormals();
    }
    k.mesh = new THREE.Mesh(geo, koerperMaterial({ farbe: s.art === 'komet' ? '#5a5048' : (KLEIN_TON[s.s] || '#9b9488') }));
    k.mesh.scale.setScalar(r); if (s.s === '136108') k.mesh.scale.set(r * 1.4, r * 0.62, r * 0.9);
    k.anker.add(k.mesh); k.dreh = new THREE.Matrix4();
    if (s.art === 'komet') baueSchweif(k);
  }

  // Monde
  const mondId = { 301: 'mond' };
  for (const m of KD.monde) {
    const eltern = NACH_ID[NAIF_PLANET[m.planet]];
    if (!eltern) continue;
    const id = mondId[m.id] || slug(m.de);
    const k = neu({ id, typ: 'mond', m, eltern, de: m.de, en: m.en, art: 'mond', radius: m.radius / AU, farbe: '#cfcfcf', prio: id === 'mond' ? 8 : 5 });
    if (id === 'mond') MOND = k;
    k.mesh = new THREE.Mesh(KUGEL, koerperMaterial(id === 'mond' ? { karte: tex('mond', TEX2K), rot: 1 } :
      { farbe: { io: '#e8d27a', europa: '#d9cdb8', ganymed: '#a39a8c', kallisto: '#6f665c', titan: '#e0a85a', triton: '#cfc4c0',
        enceladus: '#f4f6f8', iapetus: '#a89a82', charon: '#a39c96' }[id] || '#b8b2aa', hell: 1 }));
    k.mesh.scale.setScalar(k.radius); k.anker.add(k.mesh); k.dreh = new THREE.Matrix4();
    // Bahn um den Planeten
    const b = B.mondBahn(m, d);
    k.bahn = linie(b.pos, b.phase, bahnMaterial('#9fb3d9', 0.06, 0.55));
    eltern.anker.add(k.bahn); k.bahnD = d; k.bahnTyp = 'mond';
  }

  // Bahnen von Planeten und Kleinkoerpern
  for (const k of K) {
    if (k.typ === 'planet') {
      const b = B.planetBahn(k.pl, d);
      k.bahn = linie(b.pos, b.phase, bahnMaterial(k.farbe, 0.12, 0.8)); k.bahnD = d; szene.add(k.bahn);
    } else if (k.typ === 'klein') {
      const b = B.kleinBahn(k.k, k.k.e < 1 ? 512 : 256);
      k.bahn = linie(b.pos, b.phase, bahnMaterial(k.farbe, k.art === 'komet' ? 0.06 : 0.05, k.art === 'zwerg' ? 0.45 : 0.3));
      szene.add(k.bahn); k.bahnD = d;
    }
  }

  // Missionen
  for (const m of MD.missionen) {
    const k = neu({ id: m.id, typ: 'mission', m, de: m.name, en: m.name, art: m.art, radius: 0, farbe: m.farbe, prio: 7,
      notiz: T(m.de, m.en) });
    k.start = m.abschnitte[0].t[0]; k.ende = m.abschnitte[m.abschnitte.length - 1].t.slice(-1)[0];
    k.spuren = [];
    for (const a of m.abschnitte) {
      const n = a.t.length, pos = new Float32Array(3 * n), zeit = new Float32Array(n);
      for (let j = 0; j < n; j++) { pos[3 * j] = a.p[3 * j]; pos[3 * j + 1] = a.p[3 * j + 2]; pos[3 * j + 2] = -a.p[3 * j + 1]; zeit[j] = a.t[j]; }
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      g.setAttribute('zeit', new THREE.BufferAttribute(zeit, 1));
      const tau = a.zentrum === 10 ? 240 : a.zentrum === 399 ? 120 : 25;
      const l = new THREE.Line(g, spurMaterial(m.farbe, tau)); l.frustumCulled = false;
      l.userData = { tau, tauWahl: a.zentrum === 10 ? 4000 : a.zentrum === 399 ? 600 : 60,
        grund: a.zentrum === 10 ? 0.04 : 0, grundWahl: a.zentrum === 10 ? 0.3 : 0.025 };
      const z = NACH_ID[NAIF_PLANET[a.zentrum]];
      (z && z.typ !== 'sonne' ? z.anker : szene).add(l);
      k.spuren.push(l);
    }
    k.modell = modell(m.id);
    k.anker.add(k.modell);
  }
}

function satBahn(k) {
  const a = k.bahn.geometry.attributes.position.array, n = a.length / 3;
  for (let j = 0; j < n; j++) {
    const r = satRel(k, d - k.periode * (1 - j / (n - 1)));
    if (!r) continue;
    a[3 * j] = r[0]; a[3 * j + 1] = r[2]; a[3 * j + 2] = -r[1];
  }
  k.bahn.geometry.attributes.position.needsUpdate = true;
  k.bahnD = d;
}

function baueSatelliten(SB) {
  const erde = NACH_ID.erde;
  for (const s of SB.satelliten || []) {
    let satrec;
    try { satrec = json2satrec(s.omm); } catch (e) { continue; }
    const name = s.name;
    const id = slug(name), bluebird = /^BlueBird/.test(name);
    const typ = name === 'ISS' ? 'iss' : name === 'Tiangong' ? 'tiangong' : name === 'Hubble' ? 'hubble' : name.startsWith('BlueWalker') ? 'bluewalker' : 'bluebird';
    const k = neu({ id, typ: 'erdsat', satrec, de: name, en: name, art: 'erdsat', radius: 0, farbe: name === 'ISS' ? '#ffffff' : name === 'Tiangong' ? '#ffd0d0' : name === 'Hubble' ? '#cfe3ff' : '#9fb3d9',
      prio: bluebird ? 1 : 6, epoche: B.datumZuD(Date.parse(s.epoche)), periode: 1 / s.omm.MEAN_MOTION,
      notiz: TEXT[id] || T('Großer Funksatellit von AST SpaceMobile mit bis zu rund 220 m² Antennenfläche; am Nachthimmel auffällig hell.', 'Large AST SpaceMobile communications satellite with an antenna of up to about 220 m²; conspicuously bright in the night sky.') });
    const n = 121, g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(3 * n), 3));
    g.setAttribute('phase', new THREE.BufferAttribute(Float32Array.from({ length: n }, (_, j) => j / (n - 1) * 0.999), 1));
    const mat = bahnMaterial(k.farbe, 0.04, 0.75); mat.uniforms.jetzt.value = 0.9995;
    k.bahn = new THREE.Line(g, mat); k.bahn.frustumCulled = false; erde.anker.add(k.bahn); k.bahnD = 0;
    k.modell = modell(typ); k.anker.add(k.modell);
  }
}

function zuSzene(pos) {
  const n = pos.length / 3, p = new Float32Array(pos.length);
  for (let j = 0; j < n; j++) { p[3 * j] = pos[3 * j]; p[3 * j + 1] = pos[3 * j + 2]; p[3 * j + 2] = -pos[3 * j + 1]; }
  return p;
}

function linie(pos, phase, mat) {
  const p = zuSzene(pos);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(p, 3));
  g.setAttribute('phase', new THREE.BufferAttribute(phase, 1));
  const l = new THREE.Line(g, mat); l.frustumCulled = false;
  return l;
}

function baueSchweif(k) {
  const g = new THREE.ConeGeometry(1, 1, 24, 1, true);
  g.translate(0, -0.5, 0); g.rotateX(Math.PI);                // Spitze am Kern, oeffnet nach +Y
  const m = new THREE.ShaderMaterial({
    uniforms: { farbe: { value: new THREE.Color('#9fdcff') }, staerke: { value: 1 } },
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
    vertexShader: LOG_V + `varying float vY; void main(){ vY = position.y; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      #include <logdepthbuf_vertex>
      }`,
    fragmentShader: LOG_F + `uniform vec3 farbe; uniform float staerke; varying float vY;
      void main(){ gl_FragColor = vec4(farbe * pow(1.0 - clamp(vY, 0.0, 1.0), 1.6) * 0.55 * staerke, 1.0);
        #include <logdepthbuf_fragment>
        #include <colorspace_fragment>
      }`,
  });
  k.schweif = new THREE.Mesh(g, m); k.schweif.frustumCulled = false; k.anker.add(k.schweif);
  k.koma = new THREE.Sprite(new THREE.SpriteMaterial({ map: glanzTextur('rgba(200,240,255,1)', 'rgba(120,200,255,0)'),
    blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
  k.anker.add(k.koma);
}

const WOLKEN = [];
function baueWolken(KD) {
  const stil = { MBA: ['#c9b48f', 1.6], TJN: ['#9fc98f', 1.8], TNO: ['#8fb0d9', 1.8] };
  for (const w of KD.wolken) {
    const n = w.el.length / 6, e1 = new Float32Array(3 * n), e2 = new Float32Array(3 * n);
    for (let j = 0; j < n; j++) { e1.set(w.el.slice(6 * j, 6 * j + 3), 3 * j); e2.set(w.el.slice(6 * j + 3, 6 * j + 6), 3 * j); }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(3 * n), 3));
    g.setAttribute('el1', new THREE.BufferAttribute(e1, 3)); g.setAttribute('el2', new THREE.BufferAttribute(e2, 3));
    const [f, s] = stil[w.art] || ['#aaaaaa', 1.5];
    const p = new THREE.Points(g, wolkenMaterial(f, s * Math.min(devicePixelRatio || 1, 2)));
    p.frustumCulled = false; p.userData = w; szene.add(p); WOLKEN.push(p);
  }
}

// ---------- Geminiden: Meteoroidenstrom von 3200 Phaethon (schematisch) ----------
// Mittlere Strombahn nach IAU-MDC/Jenniskens (q 0,140 au, e 0,896, i 23,6°); der absteigende Knoten wird auf den Ort der
// Erde beim Maximum gelegt (Laenge und Abstand), w folgt daraus (~324,6°). Streuung: Knotenlaenge asymmetrisch
// (Aktivitaetsprofil B+ 0,39, B- 0,81 je Grad), dazu kleine Streuung in i, q, e, w. Teilchen gleichmaessig in der
// mittleren Anomalie, also wie ein dauerhafter Strom entlang der ganzen Bahn. Lage stimmt, Teilchen stark vergroessert.
const GEM_DATEN = (() => { try { return JSON.parse(W.dataset.gem || '{}'); } catch (e) { return {}; } })();
const WURZEL = W.dataset.wurzel || '../';
let GEM = null, gemWolke = null;
function gemJahr() {
  const j = B.dZuDatum(d).getUTCFullYear(), dez = B.dZuDatum(d).getUTCMonth() === 11 && B.dZuDatum(d).getUTCDate() > 25;
  return dez ? j + 1 : j;
}
function erdeLaenge(dd) { const p = posBei(NACH_ID.erde, dd, [0, 0, 0]); return (Math.atan2(p[1], p[0]) / B.RAD + 360) % 360; }
function gemMaximum(jahr) {
  const g = GEM_DATEN[jahr];
  if (g && g.utc) return { d: B.datumZuD(Date.parse(g.utc)), g };
  let lo = B.datumZuD(Date.UTC(jahr, 11, 10)), hi = lo + 8;     // Sonnenlaenge 262,2° = Erde bei 82,2°
  for (let k = 0; k < 40; k++) { const m = (lo + hi) / 2; if (erdeLaenge(m) < 82.2) lo = m; else hi = m; }
  return { d: lo, g: null };
}
function gemZufall(seed) { let s = seed >>> 0; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }
function baueGeminiden(jahr) {
  const mx = gemMaximum(jahr);
  const p = posBei(NACH_ID.erde, mx.d, [0, 0, 0]), r = Math.hypot(p[0], p[1]), lon = Math.atan2(p[1], p[0]) / B.RAD;
  const q0 = 0.140, e0 = 0.896, i0 = 23.6, om0 = (lon + 180 + 360) % 360;
  const w0 = 360 - Math.acos((1 - q0 * (1 + e0) / r) / e0) / B.RAD;
  const zuf = gemZufall(1213 + jahr), gauss = () => Math.sqrt(-2 * Math.log(zuf() + 1e-12)) * Math.cos(2 * Math.PI * zuf());
  const n = HANDY ? 26000 : 42000, e1 = new Float32Array(3 * n), e2 = new Float32Array(3 * n), hell = new Float32Array(n);
  for (let j = 0; j < n; j++) {
    let dOm = gauss() * (zuf() < 0.55 ? 0.8 : 3.2);
    dOm *= dOm < 0 ? 1.35 : 0.7;                                 // vor dem Maximum flacher Anstieg, danach steiler Abfall
    const q = q0 + gauss() * 0.003, e = Math.min(0.97, e0 + gauss() * 0.003);
    e1[3 * j] = q / (1 - e); e1[3 * j + 1] = e; e1[3 * j + 2] = i0 + gauss() * 0.7;
    e2[3 * j] = om0 + dOm; e2[3 * j + 1] = w0 + gauss() * 0.35; e2[3 * j + 2] = zuf() * 360;
    hell[j] = 0.35 + 0.65 * zuf() * zuf();
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(3 * n), 3));
  g.setAttribute('el1', new THREE.BufferAttribute(e1, 3)); g.setAttribute('el2', new THREE.BufferAttribute(e2, 3));
  g.setAttribute('hell', new THREE.BufferAttribute(hell, 1));
  if (gemWolke) { szene.remove(gemWolke); gemWolke.geometry.dispose(); gemWolke.material.dispose(); }
  gemWolke = new THREE.Points(g, stromMaterial('#ffd9a0', 1.9 * Math.min(devicePixelRatio || 1, 2)));
  gemWolke.frustumCulled = false; szene.add(gemWolke);
  // Kreuzungsstelle (Szene) und Bahnrichtung der Erde fuer die Kamera
  const pv = posBei(NACH_ID.erde, mx.d + 0.5, [0, 0, 0]), pz = posBei(NACH_ID.erde, mx.d - 0.5, [0, 0, 0]);
  const strom = (nu) => { const rr = q0 * (1 + e0) / (1 + e0 * Math.cos(nu * B.RAD));
    return B.dreheBahn(rr * Math.cos(nu * B.RAD), rr * Math.sin(nu * B.RAD), i0 * B.RAD, om0 * B.RAD, w0 * B.RAD, [0, 0, 0]); };
  GEM = { jahr, d: mx.d, g: mx.g, epoche: mx.d, ziel: SZ(p), vor: SZ([pv[0] - pz[0], pv[1] - pz[1], pv[2] - pz[2]]).normalize(),
    marke: strom(180 - w0 - 14) };
}
function stromMaterial(farbe, groesse) {
  return new THREE.ShaderMaterial({
    uniforms: { dt: { value: 0 }, farbe: { value: new THREE.Color(farbe) }, groesse: { value: groesse }, dimm: { value: 1 } },
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: LOG_V + `attribute vec3 el1; attribute vec3 el2; attribute float hell; uniform float dt; uniform float groesse; varying float vH;
      void main(){
        float a = el1.x, e = el1.y, i = radians(el1.z), om = radians(el2.x), w = radians(el2.y);
        float M = radians(mod(el2.z + 0.9856076686 / (a * sqrt(a)) * dt, 360.0));
        if (M > 3.14159265) M -= 6.28318531;
        float E = M + 0.85 * e * sign(M);
        for (int k = 0; k < 12; k++) E = E - (E - e * sin(E) - M) / (1.0 - e * cos(E));
        float xp = a * (cos(E) - e), yp = a * sqrt(1.0 - e * e) * sin(E);
        float cO = cos(om), sO = sin(om), ci = cos(i), si = sin(i), cw = cos(w), sw = sin(w);
        vec3 p = vec3((cO * cw - sO * sw * ci) * xp + (-cO * sw - sO * cw * ci) * yp,
                      (sO * cw + cO * sw * ci) * xp + (-sO * sw + cO * cw * ci) * yp,
                      (sw * si) * xp + (cw * si) * yp);
        vH = hell;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(p.x, p.z, -p.y, 1.0);
        gl_PointSize = groesse;
        #include <logdepthbuf_vertex>
      }`,
    fragmentShader: LOG_F + `uniform vec3 farbe; uniform float dimm; varying float vH;
      void main(){ vec2 q = gl_PointCoord - 0.5; float r = dot(q, q); if (r > 0.25) discard;
        gl_FragColor = vec4(farbe * (1.0 - r * 3.0) * 0.8 * vH * dimm, 1.0);
        #include <logdepthbuf_fragment>
        #include <colorspace_fragment>
      }`,
  });
}
// Zenitstundenrate nach dem Aktivitaetsprofil (Jenniskens 1994): Spitze ZHR * 10^(-B |dLaenge|) mit B+ 0,39 / B- 0,81,
// dazu ein flacher Grundanteil (ZHR 20, B 0,12 / 0,4), damit die Aktivitaet ab etwa dem 4.12. sichtbar ansteigt.
// Breite Kuppe: 0,5° vor bis 0,25° nach dem Maximum volle Rate (passt zur Ortsrate der Ereignisseite in der Nacht davor)
function gemZhr(dd) {
  const dl0 = (dd - GEM.d) * 1.02, dl = dl0 < 0 ? Math.min(0, dl0 + 0.5) : Math.max(0, dl0 - 0.25);
  const zhr = (GEM.g && GEM.g.zhr) || 150, a = Math.abs(dl);
  return (zhr - 20) * Math.pow(10, -(dl < 0 ? 0.39 : 0.81) * a) + 20 * Math.pow(10, -(dl < 0 ? 0.12 : 0.4) * a);
}

// ---------- Geminiden-Ablauf (#geminiden): Zeit vom ~4. bis ~20.12., am Maximum langsam, Kamera an der Kreuzungsstelle ----------
const gemPunkt = { id: 'geminiden', typ: 'punkt', sz: new THREE.Vector3(), radius: 2e-4 };
const gemMarke = (() => { const e = document.createElement('span'); e.className = 'ss-g ss-g-gem'; e.textContent = T('Geminiden-Strom', 'Geminid stream'); e.style.display = 'none'; markenBox.appendChild(e); return e; })();
const escH = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
function gemRate(dd) { const x = (dd - GEM.d) / 1.1; return 0.14 + 1.3 * (1 - Math.exp(-x * x)); }
function gemZeitAus() { if (gem && gem.zeit) { gem.zeit = false; zeigeTempo(); } }
function gemStart() {
  if (!NACH_ID.erde) return;
  if (!GEM || GEM.jahr !== gemJahr()) baueGeminiden(gemJahr());
  tourStopp(); gewaehlt = null; sel.value = '';
  ebenen.geminiden = true; const cb = ebenenBox.querySelector('[data-e="geminiden"]'); if (cb) cb.checked = true;
  d = GEM.d - 10; laeuft = true; gem = { zeit: true, ende: GEM.d + 6 };
  zeigeTempo(); aktualisiere();
  if (location.hash !== '#geminiden') history.replaceState(null, '', location.pathname + location.search + '#geminiden');
  zeigeGem();
  gemPunkt.sz.copy(GEM.ziel).addScaledVector(GEM.vor, -0.05);   // Mitte des Weges 4.–20.12.
  const hoch = Math.max(1, 0.85 * groesse[1] / Math.max(1, groesse[0]));
  fliege(gemPunkt, 0.5 * hoch, 4.5);
  flug.dirZu = GEM.ziel.clone().normalize().multiplyScalar(-0.55).addScaledVector(GEM.vor, -0.6).add(new THREE.Vector3(0, 0.55, 0)).normalize();
}
function gemStopp() {
  if (!gem) return;
  gem = null; zeigeTempo();
  if (!gewaehlt) infoBox.hidden = true;
  if (location.hash === '#geminiden') history.replaceState(null, '', location.pathname + location.search);
}
function zeigeGem() {
  const g = GEM.g, j = GEM.jahr;
  const seite = !X && g && g.seite ? `<a href="${WURZEL}${g.seite}">${TW('Geminiden {j} in Kiel →', 'Geminids {j} from Kiel →', { j })}</a>` : '';
  infoBox.innerHTML = `<button type="button" class="ss-zu" aria-label="${T('Schließen', 'Close')}">×</button>
    <h3 style="--f:#ffd9a0">${TW('Geminiden {j}', 'Geminids {j}', { j })}</h3>
    <p class="ss-art">${T('Die Erde zieht durch den Staubstrom von 3200 Phaethon', 'The Earth passes through the dust stream of 3200 Phaethon')}</p>
    <dl><dt>${T('Zeitpunkt', 'Time')}</dt><dd class="gem-t"></dd><dt>${T('Zenitstundenrate', 'Zenithal hourly rate')}</dt><dd class="gem-z"></dd>
    <dt>${T('Maximum', 'Peak')}</dt><dd>${fmt.format(B.dZuDatum(GEM.d))}</dd></dl>
    ${HANDY ? '' : `<p>${T('Die Körnchen treffen mit 35 km/s auf die Lufthülle und verglühen als Sternschnuppen. Sie scheinen aus dem Sternbild Zwillinge zu kommen.',
      'The grains hit the atmosphere at 35 km/s and burn up as shooting stars. They seem to come from the constellation Gemini.')}</p>`}
    ${!X && g && g.text ? `<p class="ss-klein"><b>Kiel:</b> ${escH(g.text)}</p>` : ''}
    <p class="ss-klein">${HANDY ? T('Schematisch, Teilchen stark vergrößert; Strom modelliert.', 'Schematic, particles greatly enlarged; stream modelled.') : T('Schematisch, Teilchen stark vergrößert. Strom aus der mittleren Bahn und dem Aktivitätsprofil modelliert. Phaethons heutige Bahn kreuzt die Ekliptik an dieser Stelle etwas innerhalb der Erdbahn; der ältere Staub hat sich so verteilt, dass die Erde ihn trifft.',
      'Schematic, particles greatly enlarged. Stream modelled from the mean orbit and the activity profile. Phaethon\'s present orbit crosses the ecliptic here a little inside the Earth\'s orbit; the older dust has spread out so that the Earth meets it.')}</p>
    <p class="gem-knoepfe"><button type="button" class="gem-nochmal">${T('Noch einmal', 'Play again')}</button> ${seite}</p>`;
  infoBox.hidden = false;
  infoBox.querySelector('.ss-zu').onclick = () => gemStopp();
  infoBox.querySelector('.gem-nochmal').onclick = () => gemStart();
  gemInfo();
}
function gemInfo() {
  const t = infoBox.querySelector('.gem-t'), z = infoBox.querySelector('.gem-z');
  if (!t || !z) return;
  t.textContent = fmt.format(B.dZuDatum(d));
  const n = gemZhr(d);
  z.textContent = n < 1 ? T('unter 1 je Stunde', 'below 1 per hour') : TW('etwa {n} je Stunde', 'about {n} per hour', { n: zahl(n >= 20 ? Math.round(n / 5) * 5 : Math.round(n)) });
}

// ---------- Marken (HTML) ----------
const ebenen = { koord: true, bahnen: true, namen: true, erdsat: true, mond: true, zwerg: true, asteroid: true, komet: true, mission: true, wolken: true,
  geminiden: (() => { const t = new Date(); return t.getMonth() === 11 && t.getDate() <= 20; })() };
const EBENEN_TEXT = [['koord', T('Koordinatensystem', 'Coordinate system')], ['bahnen', T('Bahnen', 'Orbits')], ['namen', T('Namen', 'Labels')], ['mission', T('Missionen', 'Missions')], ['erdsat', T('Erdsatelliten', 'Earth satellites')],
  ['mond', T('Monde', 'Moons')], ['zwerg', T('Zwergplaneten', 'Dwarf planets')], ['asteroid', T('Asteroiden', 'Asteroids')],
  ['komet', T('Kometen', 'Comets')], ['wolken', T('Asteroidengürtel, Trojaner, Kuipergürtel', 'Asteroid belt, Trojans, Kuiper belt')],
  ['geminiden', T('Geminiden-Strom (Dezember)', 'Geminid stream (December)')]];
// ---------- Solares Koordinatensystem: heliozentrisch-ekliptikal (J2000), Ringe in AE, Laenge ab Fruehlingspunkt ----------
const GITTER_R = [1, 2, 5, 10, 20, 50, 100];
const gitter = new THREE.Group(); szene.add(gitter);
const gMat = (farbe, op) => new THREE.LineBasicMaterial({ color: farbe, transparent: true, opacity: op, depthWrite: false });
const strahlMat = gMat(0x8fa6d8, 0.3), nullMat = gMat(0xffc46b, 0.7), polMat = gMat(0x9fd4ff, 0.6);
const gLinie = (pkte, mat, schleife) => {
  const g = new THREE.BufferGeometry().setFromPoints(pkte.map(p => SZ(p)));
  const l = new (schleife ? THREE.LineLoop : THREE.Line)(g, mat); l.frustumCulled = false; gitter.add(l); return l;
};
const ringMats = GITTER_R.map(r => new THREE.LineDashedMaterial({ color: 0x8fa6d8, transparent: true, opacity: 0.6, depthWrite: false, dashSize: r * 0.035, gapSize: r * 0.025 }));
GITTER_R.forEach((r, i) => gLinie(Array.from({ length: 361 }, (_, j) => [r * Math.cos(j * Math.PI / 180), r * Math.sin(j * Math.PI / 180), 0]), ringMats[i], false).computeLineDistances());
for (let l = 0; l < 360; l += 30) {
  const c = Math.cos(l * Math.PI / 180), s_ = Math.sin(l * Math.PI / 180);
  gLinie([[0.25 * c, 0.25 * s_, 0], [100 * c, 100 * s_, 0]], l === 0 ? nullMat : strahlMat);
}
const polAchse = gLinie([[0, 0, 0], [0, 0, 1]], polMat);
const GITTER_MAT = [...ringMats, strahlMat, nullMat, polMat].map(m => [m, m.opacity]);
const gMarken = [];
const gMarke = (text, cls) => { const e = document.createElement('span'); e.className = 'ss-g ' + cls; e.textContent = text; e.style.display = 'none'; markenBox.appendChild(e); gMarken.push(e); return e; };
const ringMarken = GITTER_R.map(r => gMarke(TW('{n} AE', '{n} au', { n: zahl(r) }), 'ss-g-r'));
const laengenMarken = [0, 90, 180, 270].map(l => gMarke(l === 0 ? T('0° Richtung Frühlingspunkt ♈\uFE0E', '0° toward vernal equinox ♈\uFE0E') : `${l}°`, l === 0 ? 'ss-g-0' : 'ss-g-l'));
{ const u = document.createElement('span'); u.className = 'ss-g-u'; u.textContent = T('(von der Sonne aus)', '(from the Sun)'); laengenMarken[0].appendChild(u); }   // zweizeilig, steht ueber dem Strahl
const polMarke = gMarke(T('Ekliptik-Nordpol', 'Ecliptic north pole'), 'ss-g-p');
const gV = new THREE.Vector3(), gBlick = new THREE.Vector3();
function setzeG(e, ecl, zeigen) {
  if (zeigen) {
    SZ(ecl, gV);
    const vorn = gV.clone().sub(kamera.position).dot(gBlick) > 0;
    gV.project(kamera);
    const x = (gV.x + 1) / 2 * groesse[0], y = (1 - gV.y) / 2 * groesse[1];
    zeigen = vorn && x > 4 && x < groesse[0] - 4 && y > (groesse[0] < 600 ? 150 : 58) && y < groesse[1] - 78;   // nicht unter die Bedienleisten
    if (zeigen) {
      const b = e.gB || (e.style.display = '', e.gH = e.offsetHeight, e.gB = e.offsetWidth + 6);   // Textmasse einmal messen
      const ty = e === laengenMarken[0] ? y - e.gH - 3 : y;                       // 0°-Marke ueber dem Strahl, nicht auf der Sonne
      const tx = x + b > groesse[0] - 2 ? x - b : x;                              // am rechten Rand links vom Punkt
      zeigen = tx > 2;
      if (zeigen) e.style.transform = `translate(${Math.round(tx)}px,${Math.round(ty)}px)`;
      if (zeigen && e.gL !== (tx < x)) { e.gL = tx < x; e.style.textAlign = e.gL ? 'right' : 'left'; }
    }
  }
  const d_ = zeigen ? '' : 'none';
  if (e.style.display !== d_) e.style.display = d_;
  return zeigen;
}
function gitterSchritt() {
  // beim Heranfliegen an Planeten, Monde und Sonden ausblenden; im Ueberblick voll
  const abst = kamera.position.distanceTo(steuer.target);
  const f = ebenen.koord ? Math.min(1, Math.max(0, (Math.log10(abst) - Math.log10(0.004)) / (Math.log10(0.12) - Math.log10(0.004)))) : 0;
  gitter.visible = f > 0.02;
  for (const [m, op] of GITTER_MAT) m.opacity = op * f;
  const schrift = f > 0.5 && ebenen.namen;
  kamera.getWorldDirection(gBlick);
  // Massstab: der groesste Ring, der noch gut ins Bild passt, traegt die Gradzahlen und die Polachse
  const dSonne = Math.max(kamera.position.length(), 1e-6), tanF = Math.tan(kamera.fov * Math.PI / 360);
  const rpx = r => r / (dSonne * tanF) * groesse[1] / 2;
  let rL = GITTER_R[0];
  for (const r of GITTER_R) if (rpx(r) < 0.6 * Math.max(groesse[0], groesse[1])) rL = r;
  const polL = rL * (groesse[0] < 600 ? 0.3 : 0.6);
  polAchse.scale.setScalar(polL);
  GITTER_R.forEach((r, i) => { const p = rpx(r); setzeG(ringMarken[i], [r * Math.cos(-1.25), r * Math.sin(-1.25), 0], schrift && p > 28 && p < 2 * groesse[1]); });
  // Gradzahlen am Massstabsring; liegt die Stelle ausserhalb des Bildes, rutscht sie auf dem Strahl zur Sonne hin
  [0, 90, 180, 270].forEach((l, i) => {
    for (let r = rL * 1.04; r > 0.3; r *= 0.85) {
      if (setzeG(laengenMarken[i], [r * Math.cos(l * Math.PI / 180), r * Math.sin(l * Math.PI / 180), 0], schrift) || !schrift) break;
    }
  });
  setzeG(polMarke, [0, 0, polL], schrift);
}

ebenenBox.innerHTML = EBENEN_TEXT.map(([k, t]) => `<label><input type="checkbox" data-e="${k}"${ebenen[k] ? ' checked' : ''}> ${t}</label>`).join('');
ebenenBox.onchange = e => { ebenen[e.target.dataset.e] = e.target.checked; };
$('.ss-ebenenknopf').onclick = () => { const b = $('.ss-ebenenknopf'), o = ebenenBox.hidden; ebenenBox.hidden = !o; b.setAttribute('aria-expanded', o); };
const ebene = k => k.typ === 'erdsat' ? 'erdsat' : k.typ === 'mission' ? 'mission' : k.typ === 'mond' ? 'mond' : k.typ === 'klein' ? k.art : null;

function baueMarken() {
  for (const k of K) {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'ss-m ss-' + (k.typ === 'klein' ? k.art : k.typ);
    b.style.setProperty('--f', k.farbe); b.style.display = 'none';
    b.innerHTML = `<i></i><span>${nam(k)}</span>`;
    b.onclick = () => waehle(k, true);
    markenBox.appendChild(b);
    k.marke = b; k.mx = -1e4; k.my = -1e4; k.mText = true; k.mZeigen = false;
  }
}

// ---------- Auswahl, Flug, Durchflug ----------
let fokus = null, flug = null, gewaehlt = null;
const sel = $('.ss-objekt');

function auswahlListe() {
  const gruppen = [[T('Sonne und Planeten', 'Sun and planets'), k => k.typ === 'sonne' || k.typ === 'planet'],
    [T('Missionen und Teleskope', 'Missions and telescopes'), k => k.typ === 'mission'],
    [T('Erdsatelliten', 'Earth satellites'), k => k.typ === 'erdsat'], [T('Monde', 'Moons'), k => k.typ === 'mond'],
    [T('Zwergplaneten', 'Dwarf planets'), k => k.art === 'zwerg'], [T('Asteroiden', 'Asteroids'), k => k.art === 'asteroid'],
    [T('Kometen', 'Comets'), k => k.art === 'komet']];
  sel.innerHTML = `<option value="">${T('Objekt wählen …', 'Choose object …')}</option>`
    + `<optgroup label="${T('Ereignisse', 'Events')}"><option value="#geminiden">${T('Geminiden: Erde im Staubstrom', 'Geminids: Earth in the dust stream')}</option></optgroup>` + gruppen.map(([n, f]) =>
    `<optgroup label="${n}">${K.filter(f).map(k => `<option value="${k.id}">${nam(k)}</option>`).join('')}</optgroup>`).join('');
  sel.onchange = () => { if (sel.value === '#geminiden') { gemStart(); return; } const k = NACH_ID[sel.value]; if (k) waehle(k, true); };
}

function zielAbstand(k) {
  if (k.typ === 'sonne') return 0.06;
  if (k.typ === 'mission') {
    const a = B.missionAbschnitt(k.m, d);
    return a && a.zentrum === 399 ? 0.014 : a && a.zentrum === 599 ? 0.018 : 0.025;
  }
  if (k.typ === 'erdsat') return 2.2e-5;                    // rund 3300 km
  if (k.typ === 'klein') return k.art === 'komet' ? 0.25 : k.art === 'zwerg' ? Math.max(k.radius * 8, 2e-5) : 0.004;
  const hoch = Math.max(1, 0.85 * groesse[1] / groesse[0]);   // Hochformat (Handy): weiter weg, damit Ringe ganz drauf sind
  return k.radius * (k.id === 'saturn' ? 7 : 5) * hoch;
}

function waehle(k, fliegen) {
  if (k.typ === 'erdsat' && !satRel(k, d)) { d = B.dJetzt(); aktualisiere(); }
  if (k.typ === 'mission' && !B.missionAbschnitt(k.m, d)) {      // ausserhalb der Mission: Zeit auf heute bzw. in die Mission
    d = Math.min(Math.max(B.dJetzt(), k.start + 0.01), k.ende - 0.01);
    aktualisiere();
  }
  gemStopp();
  gewaehlt = k;
  steuer.autoRotate = false; tourStopp();
  sel.value = k.id;
  if (location.hash !== '#' + k.id) history.replaceState(null, '', '#' + k.id);
  zeigeInfo();
  if (fliegen) fliege(k);
  if (TEX2K && k.mesh && ['mond', 'merkur', 'mars', 'jupiter', 'saturn', 'erde'].includes(k.id) && k.mesh.material.uniforms)
    k.mesh.material.uniforms.karte.value = tex(k.id, true);
}

function fliege(k, abstand, dauerS) {
  const ziel = k.sz.clone();
  const von = steuer.target.clone(), vonAbst = kamera.position.distanceTo(steuer.target);
  const zuAbst = abstand || zielAbstand(k);
  const dirVon = kamera.position.clone().sub(steuer.target).normalize();
  let dirZu = dirVon.clone();
  if (k.typ === 'erdsat') {                                  // von aussen ueber dem Satelliten, Erde dahinter, etwas schraeg
    const r = ziel.clone().sub(NACH_ID.erde.sz).normalize(), quer = new THREE.Vector3(0, 1, 0).cross(r).normalize();
    dirZu = r.multiplyScalar(Math.cos(0.6)).add(quer.multiplyScalar(Math.sin(0.6))).normalize();
  } else if (k.typ !== 'sonne') {                            // schraeg von der Sonnenseite, leicht von oben
    const s = ziel.clone().normalize().negate(), seite = new THREE.Vector3(0, 1, 0).cross(s).normalize();
    dirZu = s.multiplyScalar(Math.cos(0.9)).add(seite.multiplyScalar(Math.sin(0.9))).add(new THREE.Vector3(0, 0.45, 0)).normalize();
  }
  const weg = von.distanceTo(ziel);
  const dauer = dauerS || Math.min(5.5, 2.2 + 0.35 * Math.abs(Math.log(Math.max(weg, 1e-6) / Math.max(zuAbst, 1e-9))) * 0.6);
  flug = { k, von, vonAbst, zuAbst, dirVon, dirZu, t0: performance.now(), dauer: dauer * 1000, weg };
  fokus = null; steuer.enabled = false;
}

function flugSchritt() {
  const f = Math.min(1, (performance.now() - flug.t0) / flug.dauer);
  const e = f < 0.5 ? 4 * f * f * f : 1 - Math.pow(-2 * f + 2, 3) / 2;
  const ziel = flug.k.sz;
  steuer.target.lerpVectors(flug.von, ziel, e);
  const la = Math.log(flug.vonAbst), lb = Math.log(flug.zuAbst), lm = Math.log(Math.max(flug.weg * 0.7, 1e-9));
  const huegel = Math.max(0, lm - Math.max(la, lb));
  const abst = Math.exp(la + (lb - la) * e + huegel * Math.sin(Math.PI * f));
  const dir = flug.dirVon.clone().lerp(flug.dirZu, e).normalize();
  kamera.position.copy(steuer.target).addScaledVector(dir, abst);
  if (f >= 1) { fokus = flug.k; flug = null; steuer.enabled = true; fokusAlt.copy(fokus.sz); }
}
const fokusAlt = new THREE.Vector3();

const TOUR = ['sonne', 'merkur', 'venus', 'erde', 'mond', 'jwst', 'mars', 'ceres', 'jupiter', 'io', 'juno', 'saturn', 'titan', 'uranus',
  'neptun', 'pluto', 'newhorizons', 'nh', 'voyager1', '#aussen'];
let tour = null;
function tourStopp() { if (tour) { clearTimeout(tour.timer); tour = null; $('.ss-tour').setAttribute('aria-pressed', 'false'); $('.ss-tour').textContent = T('Durchflug', 'Fly-through'); } }
function tourSchritt() {
  if (!tour) return;
  let id;
  do { id = TOUR[tour.i++]; } while (id && id !== '#aussen' && !NACH_ID[id]);
  if (!id) { tourStopp(); return; }
  if (id === '#aussen') { fliegeUeberblick(160); tour.timer = setTimeout(tourStopp, 7000); return; }
  const k = NACH_ID[id];
  const keep = tour; gewaehlt = k; zeigeInfo(); sel.value = k.id;
  fliege(k, null, 4.2); tour = keep;
  steuer.autoRotate = true; steuer.autoRotateSpeed = 1.2;
  tour.timer = setTimeout(tourSchritt, 8500);
}
$('.ss-tour').onclick = () => {
  if (tour) { tourStopp(); return; }
  gemStopp();
  tour = { i: 0 }; $('.ss-tour').setAttribute('aria-pressed', 'true'); $('.ss-tour').textContent = T('Durchflug stoppen', 'Stop fly-through');
  if (TEMPI[tempo][0] < 1 / 24) { tempo = 5; laeuft = true; zeigeTempo(); }
  tourSchritt();
};
canvas.addEventListener('pointerdown', () => { steuer.autoRotate = false; if (tour) tourStopp(); });
canvas.addEventListener('wheel', () => { steuer.autoRotate = false; }, { passive: true });

function fliegeUeberblick(ab) {
  const s = NACH_ID.sonne;
  flug = { k: s, von: steuer.target.clone(), vonAbst: kamera.position.distanceTo(steuer.target), zuAbst: ab,
    dirVon: kamera.position.clone().sub(steuer.target).normalize(), dirZu: new THREE.Vector3(0.2, 0.75, 0.62).normalize(),
    t0: performance.now(), dauer: 5000, weg: 0 };
  fokus = null; steuer.enabled = false;
}

// ---------- Info ----------
function abstText(au) {
  const km = au * AU;
  if (km < 1e6) return `${zahl(km)} km`;
  if (au < 0.1) return TW('{n} Mio. km', '{n} million km', { n: zahl(km / 1e6, 2), lakh: zahl(km / 1e5, 1), wan: zahl(km / 1e4) });
  return TW('{a} AE ({n} Mrd. km)', '{a} au ({n} billion km)', { a: zahl(au, 2), n: zahl(km / 1e9, 2), yi: zahl(km / 1e8, 1), mio: zahl(km / 1e6, 0) });
}
function lichtText(au) {
  const s = au * AU / 299792.458;
  if (s < 120) return TW('{n} Lichtsekunden', '{n} light seconds', { n: zahl(s, 1) });
  if (s < 7200) return TW('{n} Lichtminuten', '{n} light minutes', { n: zahl(s / 60, 1) });
  return TW('{n} Lichtstunden', '{n} light hours', { n: zahl(s / 3600, 1) });
}
const abstand = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

function zustand(k) {
  if (k.typ === 'erdsat') {
    const v = [0, 0, 0], r = satRel(k, d, v);
    return r ? { hoehe: Math.hypot(...r) * AU - 6371, v: Math.hypot(...v) } : null;
  }
  const p = posBei(k, d, [0, 0, 0]);
  if (!p) return null;
  const q = posBei(k, d + 1 / 24, [0, 0, 0]) || p;
  const erde = posBei(NACH_ID.erde, d, [0, 0, 0]);
  return { sonne: Math.hypot(...p), erde: abstand(p, erde), v: abstand(p, q) * AU / 3600 };
}

function zeigeInfo() {
  const k = gewaehlt;
  if (!k) { infoBox.hidden = true; return; }
  const z = zustand(k);
  let zeilen = '';
  if (z && k.typ === 'erdsat') {
    zeilen += `<dt>${T('Höhe über der Erde', 'Altitude above Earth')}</dt><dd>${zahl(z.hoehe)} km</dd>`
      + `<dt>${T('Geschwindigkeit', 'Speed')}</dt><dd>${TW('{v} km/s relativ zur Erde', '{v} km/s relative to Earth', { v: zahl(z.v, 2) })}</dd>`;
  } else if (z) {
    if (k.id !== 'sonne') zeilen += `<dt>${T('Abstand zur Sonne', 'Distance from the Sun')}</dt><dd>${abstText(z.sonne)}</dd>`;
    if (k.id !== 'erde') zeilen += `<dt>${T('Abstand zur Erde', 'Distance from Earth')}</dt><dd>${abstText(z.erde)}, ${lichtText(z.erde)}</dd>`;
    if (k.id !== 'sonne') zeilen += `<dt>${T('Geschwindigkeit', 'Speed')}</dt><dd>${TW('{v} km/s relativ zur Sonne', '{v} km/s relative to the Sun', { v: zahl(z.v, 1) })}</dd>`;
  } else if (k.typ === 'mission') {
    zeilen += `<dt>${T('Bahndaten', 'Trajectory data')}</dt><dd>${fmtTag.format(B.dZuDatum(k.start))} – ${fmtTag.format(B.dZuDatum(k.ende))}</dd>`;
  }
  const art = k.typ === 'mond' ? `${ART.mond} (${nam(k.eltern)})` : ART[k.art] || '';
  const text = k.notiz || TEXT[k.id] || '';
  const modell = k.modell ? `<p class="ss-klein">${T('Modell stark vergrößert; Bahn: hell = zurückgelegt, gestrichelt = geplant.', 'Model greatly enlarged; path: bright = flown, dashed = planned.')}</p>` : '';
  infoBox.innerHTML = `<button type="button" class="ss-zu" aria-label="${T('Schließen', 'Close')}">×</button>
    <h3 style="--f:${k.farbe}">${nam(k)}</h3><p class="ss-art">${art}</p>${text ? `<p>${text}</p>` : ''}
    ${zeilen ? `<dl>${zeilen}</dl>` : ''}${modell}`;
  infoBox.hidden = false;
  infoBox.querySelector('.ss-zu').onclick = () => { gewaehlt = null; infoBox.hidden = true; history.replaceState(null, '', location.pathname + location.search); };
}

// Tabelle unter der Ansicht (Missionen, live)
function tabelle() {
  for (const tr of document.querySelectorAll('#ss-tabelle tr[data-id]')) {
    const k = NACH_ID[tr.dataset.id];
    if (!k) continue;
    const z = zustand(k);
    const e = tr.querySelector('.erde'), s = tr.querySelector('.sonne');
    if (z) { e.textContent = abstText(z.erde); s.textContent = abstText(z.sonne); }
    else { e.textContent = s.textContent = T('keine Bahndaten', 'no trajectory data'); }
  }
  const st = document.getElementById('ss-stand');
  if (st) st.textContent = fmt.format(B.dZuDatum(B.dJetzt()));
}

// ---------- Frame ----------
let uhrT = performance.now();
let infoT = 0, sichtbar = true, groesse = [0, 0];
new IntersectionObserver(es => { sichtbar = es[0].isIntersecting; }).observe(W);

let versatzAlt = '';
let obenLeiste = null;
function versatz() {
  obenLeiste = obenLeiste || [...document.querySelectorAll('.ss-buehne button, .ss-buehne select')].filter(e => !infoBox.contains(e) && !e.classList.contains('ss-m'));
  // gewaehltes Objekt in die freie Flaeche neben dem Infofeld
  let x = 0, y = 0;
  if (!infoBox.hidden) {
    const b = infoBox.getBoundingClientRect(), c = canvas.getBoundingClientRect();
    if (b.width > c.width * 0.7) {                    // Feld unten (Handy): Mitte zwischen Bedienleiste oben und Feld
      let oben = c.top;
      for (const e of obenLeiste) { const r = e.getBoundingClientRect(); if (r.height && r.top < c.top + c.height * 0.3) oben = Math.max(oben, r.bottom); }
      y = c.height / 2 - ((oben + b.top) / 2 - c.top);
    }
    else x = -(b.right - c.left) / 2;
  }
  const s = `${groesse[0]}|${groesse[1]}|${Math.round(x)}|${Math.round(y)}`;
  if (s === versatzAlt) return;
  versatzAlt = s;
  if (x || y) kamera.setViewOffset(groesse[0], groesse[1], Math.round(x), Math.round(y), groesse[0], groesse[1]);
  else kamera.clearViewOffset();
}

function passeGroesse() {
  const r = canvas.getBoundingClientRect();
  if (r.width !== groesse[0] || r.height !== groesse[1]) {
    groesse = [r.width, r.height];
    renderer.setSize(r.width, r.height, false);
    kamera.aspect = r.width / Math.max(1, r.height); kamera.updateProjectionMatrix();
  }
}

function aktualisiere() {
  // Positionen
  for (const k of K) {
    const p = posBei(k, d, k.welt);
    k.aktiv = !!p;
    if (p) SZ(p, k.sz);
    k.anker.position.copy(k.sz);
    k.anker.visible = k.aktiv;
  }
  const sonneS = NACH_ID.sonne;
  const kamS = kamera.position;
  for (const k of K) {
    if (!k.aktiv) continue;
    if (k.mesh && k.typ !== 'sonne') {
      ausrichten(k, d);
      const u = k.mesh.material.uniforms;
      if (u) {
        const dist = k.sz.length();
        u.sonne.value.copy(k.sz).negate().normalize();
        u.sonneWinkel.value = sonneS.radius / Math.max(dist, 1e-6);
        u.kamRel.value.copy(kamS).sub(k.sz);
        // Schattenwerfer: Eltern, eigene Monde
        let n = 0;
        const occ = [];
        if (k.typ === 'mond') occ.push(k.eltern);
        if (k.monde) occ.push(...k.monde);
        for (const o of occ) {
          if (n >= 5 || !o.aktiv) continue;
          u.verdeck.value[n++].set(o.sz.x - k.sz.x, o.sz.y - k.sz.y, o.sz.z - k.sz.z, o.radius);
        }
        u.nVerdeck.value = n;
        if (k.ring) u.ringPol.value.copy(k.pol);
        if (k.wolken) {
          const w = k.wolken.material.uniforms;
          w.sonne.value.copy(u.sonne.value); w.sonneWinkel.value = u.sonneWinkel.value;
          w.verdeck.value[0].copy(u.verdeck.value[0]); w.nVerdeck.value = n;
        }
        if (k.ring) {
          const r = k.ring.material.uniforms;
          r.sonne.value.copy(u.sonne.value); r.sonneWinkel.value = u.sonneWinkel.value;
          r.verdeck.value[0].set(0, 0, 0, k.radius * (1 - k.platt / 2)); r.pol.value.copy(k.pol); r.kamRel.value.copy(u.kamRel.value);
        }
      }
    }
    if (k.typ === 'sonne') ausrichtenSonne(k);
  }
  // Sonnenglanz
  const ds = kamera.position.distanceTo(sonneS.sz);
  sonneS.glanz.scale.setScalar(Math.max(sonneS.radius * 9, ds * 0.07));
  // Kometen
  for (const k of K) {
    if (!k.schweif || !k.aktiv) continue;
    const r = k.sz.length();
    const L = Math.min(0.9, 0.3 / (r * r)) * (r < 5 ? 1 : 0);
    k.schweif.visible = k.koma.visible = L > 0.002;
    if (k.schweif.visible) {
      k.schweif.scale.set(L * 0.1, L, L * 0.1);
      k.schweif.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), tmpV.copy(k.sz).normalize());
      k.koma.scale.setScalar(Math.max(L * 0.06, k.radius * 40));
    }
  }
  // Sonden- und Satellitenmodelle: Groesse fuer den Bildschirm, Ausrichtung
  for (const k of K) {
    if (!k.modell || !k.aktiv) continue;
    const dist = kamera.position.distanceTo(k.sz);
    const echt = k.modell.userData.groesse * 1e-3 / AU;
    const sat = k.typ === 'erdsat';
    k.modell.visible = dist < (sat ? 0.004 : 0.25);
    const gr = Math.max(echt, dist * (sat ? (k === gewaehlt ? 0.06 : 0.02) : 0.08));
    k.modell.scale.setScalar(gr / k.modell.userData.groesse);
    k.anzeigeR = k.modell.visible ? gr / 2 : 0;
    lage(k);
  }
  // Bahnen
  const zeigeB = ebenen.bahnen;
  for (const k of K) {
    if (k.bahn && k.typ !== 'erdsat') {
      const e = ebene(k);
      k.bahn.visible = zeigeB && (!e || ebenen[e]) && (k.typ !== 'mond' || true);
      if (Math.abs(d - k.bahnD) > (k.typ === 'mond' ? 60 : 3650) && k.typ !== 'klein') {
        const b = k.typ === 'planet' ? B.planetBahn(k.pl, d) : B.mondBahn(k.m, d);
        k.bahn.geometry.attributes.position.array.set(zuSzene(b.pos));
        k.bahn.geometry.attributes.position.needsUpdate = true;
        k.bahn.geometry.attributes.phase.array.set(b.phase); k.bahn.geometry.attributes.phase.needsUpdate = true;
        k.bahnD = d;
      }
      const u = k.bahn.material.uniforms;
      if (k.typ === 'planet') u.jetzt.value = B.phaseVon(B.planetEl(k.pl, d).M);
      else if (k.typ === 'mond') {
        const b = k.m.id === '301' ? (k.m.ma + 13.0649929 * (d - k.m.epoche)) : (k.m.ma + k.m.n * (d - k.m.epoche));
        u.jetzt.value = (((b / 360) % 1) + 1) % 1;
        // nur zeigen, wenn die Bahn auf dem Schirm gross genug ist
        const pxR = k.m.a / Math.max(kamera.position.distanceTo(k.eltern.sz), 1e-12) / Math.tan(kamera.fov * Math.PI / 360) * groesse[1] / 2;
        u.dimm.value = Math.min(1, Math.max(0, (pxR - 12) / 30));
        k.bahn.visible = k.bahn.visible && pxR > 12;
      } else if (k.typ === 'klein' && k.k.e < 1) {
        const a = k.k.q / (1 - k.k.e), n = 0.9856076686 / Math.pow(a, 1.5);
        u.jetzt.value = ((((d - k.k.tp) * n / 360) % 1) + 1) % 1;
      }
    }
    if (k.spuren) for (const s of k.spuren) {
      const u = s.material.uniforms, an = k === gewaehlt;
      s.visible = zeigeB && (ebenen.mission || an); u.jetzt.value = d;
      u.tau.value = an ? s.userData.tauWahl : s.userData.tau; u.grund.value = an ? s.userData.grundWahl : s.userData.grund;
    }
  }
  for (const k of K) {
    if (k.typ !== 'erdsat') continue;
    k.v = k.v || [0, 0, 0];
    if (k.aktiv) satRel(k, d, k.v);
    const nah = kamera.position.distanceTo(NACH_ID.erde.sz) < 0.01;
    k.bahn.visible = k.aktiv && zeigeB && ebenen.erdsat && nah;
    if (k.bahn.visible && (Math.abs(d - k.bahnD) > k.periode / 30 || !k.bahnD)) satBahn(k);
  }
  for (const w of WOLKEN) { w.visible = ebenen.wolken; w.material.uniforms.dt.value = d - w.userData.epoche; }
  if (gemWolke) { gemWolke.visible = ebenen.geminiden; gemWolke.material.uniforms.dt.value = d - GEM.epoche; }
  // Himmel um die Kamera
  himmel.position.copy(kamera.position);
}

const LAGE_M = new THREE.Matrix4(), lz = new THREE.Vector3(), ly = new THREE.Vector3(), lx = new THREE.Vector3();
function lage(k) {
  const regel = k.typ === 'erdsat' ? 'nadir' : (LAGE[k.id] || 'sonne');
  const ziel = regel === 'sonne' ? NACH_ID.sonne.sz : NACH_ID.erde.sz;
  lz.copy(ziel).sub(k.sz).normalize();
  if (regel === 'nadir' && k.v) ly.set(k.v[0], k.v[2], -k.v[1]); else ly.set(0, 1, 0);
  ly.addScaledVector(lz, -ly.dot(lz));
  if (ly.lengthSq() < 1e-12) ly.set(1, 0, 0).addScaledVector(lz, -lz.x);
  ly.normalize(); lx.crossVectors(ly, lz);
  LAGE_M.makeBasis(lx, ly, lz);
  k.modell.quaternion.setFromRotationMatrix(LAGE_M);
}

const ROT_SONNE = new THREE.Matrix4();
function ausrichtenSonne(k) {
  const ax = B.achsen('10', d);
  const P = SZ(ax.P), Mv = SZ(ax.M);
  ROT_SONNE.makeBasis(Mv, P, new THREE.Vector3().crossVectors(Mv, P));
  k.mesh.quaternion.setFromRotationMatrix(ROT_SONNE);
}

const PRIO_EXTRA = k => (k === gewaehlt ? 100 : 0);
function marken() {
  const H = groesse[1], Wd = groesse[0];
  const tanF = Math.tan(kamera.fov * Math.PI / 360);
  const blick = kamera.getWorldDirection(tmpV2);
  const liste = [];
  for (const k of K) {
    let zeigen = k.aktiv && (!ebene(k) || ebenen[ebene(k)]);
    let rpx = 0;
    k.vorn = false;
    if (zeigen || k.typ === 'planet' || k.typ === 'mond' || k.typ === 'sonne') {
      tmpV.copy(k.sz).sub(kamera.position);
      const dist = tmpV.length();
      if (tmpV.dot(blick) <= 0) zeigen = false;
      else {
        tmpV.copy(k.sz).project(kamera);
        k.px = (tmpV.x + 1) / 2 * Wd; k.py = (1 - tmpV.y) / 2 * H;
        rpx = Math.max(k.radius, k.anzeigeR || 0) / (dist * tanF) * H / 2;
        k.vorn = true; k.dist = dist; k.rKoerper = k.radius / (dist * tanF) * H / 2;
        if (k.px < -50 || k.px > Wd + 50 || k.py < -50 || k.py > H + 50) zeigen = false;
        // Mond oder Sonde dicht am Planeten: ausblenden
        const z = k.typ === 'mond' ? k.eltern : k.typ === 'erdsat' ? NACH_ID.erde : k.typ === 'mission' ? NACH_ID[NAIF_PLANET[(B.missionAbschnitt(k.m, d) || {}).zentrum]] : null;
        if (zeigen && z && z.typ !== 'sonne' && z.px !== undefined && Math.hypot(k.px - z.px, k.py - z.py) < Math.max(9, (z.rpx || 0) + 4) && k !== gewaehlt) zeigen = false;
      }
    }
    k.rpx = rpx;
    if (zeigen) liste.push(k);
    else if (k.mZeigen !== false) { k.marke.style.display = 'none'; k.mZeigen = false; }
  }
  // was hinter einer grossen Kugel (Planet, Mond, Sonne) liegt, wird verdeckt
  const kugeln = K.filter(v => v.vorn && (v.typ === 'planet' || v.typ === 'mond' || v.typ === 'sonne') && v.rKoerper > 6);
  for (let i = liste.length - 1; i >= 0; i--) {
    const k = liste[i];
    let weg = false;
    for (const v of kugeln) if (v !== k && v.dist < k.dist && Math.hypot(k.px - v.px, k.py - v.py) < v.rKoerper) { weg = true; break; }
    if (weg) liste.splice(i, 1);
    if (!weg !== k.mZeigen) { k.marke.style.display = weg ? 'none' : ''; k.mZeigen = !weg; }
  }
  liste.sort((a, b) => (b.prio + PRIO_EXTRA(b)) - (a.prio + PRIO_EXTRA(a)));
  const belegt = [];
  for (const k of liste) {
    const x = Math.round(k.px), y = Math.round(k.py);
    const punkt = k.rpx < 4;
    const off = punkt ? 7 : Math.min(k.rpx * 0.75, 400) + 4;
    const breite = nam(k).length * 7 + 8;
    const box = [x + off, y - 9, x + off + breite, y + 9];
    const amRand = y < 14 || y > H - 10 || box[2] > Wd - 4 || box[0] < 2;     // abgeschnittene Namen lieber weglassen
    let text = ebenen.namen && !(amRand && k !== gewaehlt) && (k.prio >= 9 || k === gewaehlt || !belegt.some(b => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1]));
    if (text) belegt.push(box);
    if (x !== k.mx || y !== k.my) { k.marke.style.transform = `translate(${x}px,${y}px)`; k.mx = x; k.my = y; }
    const cls = (punkt ? '' : ' gross') + (text ? '' : ' still') + (k === gewaehlt ? ' an' : '');
    if (cls !== k.mCls) { k.marke.className = `ss-m ss-${k.typ === 'klein' ? k.art : k.typ}${cls}`; k.mCls = cls; }
    if (!punkt && k.mOff !== off) { k.marke.style.setProperty('--off', off + 'px'); k.mOff = off; }
  }
}

function schritt() {
  requestAnimationFrame(schritt);
  const tJetzt = performance.now(), dt = Math.min((tJetzt - uhrT) / 1000, 0.1);
  uhrT = tJetzt;
  if (!sichtbar || document.hidden) return;
  passeGroesse();
  if (laeuft) {
    if (gem && gem.zeit) { d += gemRate(d) * dt; if (d >= gem.ende) { d = gem.ende; laeuft = false; zeigeTempo(); } }
    else d += TEMPI[tempo][0] * dt;
    if (d > D_MAX) { d = D_MAX; laeuft = false; zeigeTempo(); }
    if (d < D_MIN) { d = D_MIN; laeuft = false; zeigeTempo(); }
  }
  aktualisiere();
  if (flug) flugSchritt();
  else if (fokus) {                                          // Kamera folgt dem Objekt
    tmpV.copy(fokus.sz).sub(fokusAlt);
    kamera.position.add(tmpV); steuer.target.copy(fokus.sz); fokusAlt.copy(fokus.sz);
  }
  versatz();
  if (fokus) steuer.minDistance = Math.max(fokus.radius * 1.15, fokus.typ === 'mission' ? 3e-9 : 1e-9);
  steuer.update();
  gitterSchritt();
  if (GEM) setzeG(gemMarke, GEM.marke, ebenen.geminiden && ebenen.namen && kamera.position.distanceTo(steuer.target) < 6);
  renderer.render(szene, kamera);
  marken();
  const jetzt = performance.now();
  if (jetzt - infoT > 250) {
    infoT = jetzt;
    const echt = Math.abs(d - B.dJetzt()) < 1 / 1440;
    $('.ss-datum').textContent = fmt.format(B.dZuDatum(d)) + (echt ? T(' · jetzt', ' · now') : '');
    regler.value = Math.floor(d);
    if (gewaehlt && !infoBox.hidden) aktualisiereInfo();
    else if (gem && !infoBox.hidden) gemInfo();
  }
}
function aktualisiereInfo() {
  const dl = infoBox.querySelector('dl');
  if (!dl || !gewaehlt) return;
  const z = zustand(gewaehlt);
  if (!z) { zeigeInfo(); return; }
  const dd = dl.querySelectorAll('dd');
  if (gewaehlt.typ === 'erdsat') {
    dd[0].textContent = `${zahl(z.hoehe)} km`;
    dd[1].textContent = `${TW('{v} km/s relativ zur Erde', '{v} km/s relative to Earth', { v: zahl(z.v, 2) })}`;
    return;
  }
  let j = 0;
  if (gewaehlt.id !== 'sonne') dd[j++].textContent = abstText(z.sonne);
  if (gewaehlt.id !== 'erde' && dd[j]) dd[j++].textContent = `${abstText(z.erde)}, ${lichtText(z.erde)}`;
  if (gewaehlt.id !== 'sonne' && dd[j]) dd[j].textContent = `${TW('{v} km/s relativ zur Sonne', '{v} km/s relative to the Sun', { v: zahl(z.v, 1) })}`;
}

// Vollbild (iPhone kennt es fuer Elemente nicht: dann per CSS)
$('.ss-voll').onclick = () => {
  const b = $('.ss-buehne');
  if (document.fullscreenElement) document.exitFullscreen();
  else if (b.requestFullscreen) b.requestFullscreen().catch(() => b.classList.toggle('voll'));
  else b.classList.toggle('voll');
};

// ---------- Laden ----------
async function ladeJson(name) {
  const urls = [SAT ? SAT + name : null, BASIS + 'daten/' + name + (W.dataset.v ? '?v=' + W.dataset.v : '')].filter(Boolean);
  const r = await Promise.allSettled(urls.map(u => fetch(u).then(x => (x.ok ? x.json() : Promise.reject(x.status)))));
  const ok = r.filter(x => x.status === 'fulfilled' && x.value && x.value.v === 1).map(x => x.value);
  if (!ok.length) throw new Error(name);
  ok.sort((a, b) => (b.erzeugt || '').localeCompare(a.erzeugt || ''));
  return ok[0];
}

const satLaden = SATBAHNEN ? fetch(SATBAHNEN).then(r => (r.ok ? r.json() : null)).catch(() => null) : Promise.resolve(null);
Promise.all([ladeJson('koerper.json'), ladeJson('missionen.json'), satLaden]).then(([KD, MD, SB]) => {
  baueKoerper(KD, MD);
  if (SB) baueSatelliten(SB);
  // Monde je Planet (fuer die Schatten auf dem Planeten)
  for (const k of K) if (k.typ === 'mond') (k.eltern.monde = k.eltern.monde || []).push(k);
  for (const k of K) if (k.monde) k.monde.sort((a, b) => b.radius - a.radius).splice(5);
  NACH_ID.erde.monde = [MOND];
  baueWolken(KD);
  baueMarken();
  auswahlListe();
  const stand = document.querySelector('.ss-datenstand');
  if (stand) stand.textContent = fmtTag.format(new Date(MD.erzeugt));
  $('.ss-laden').remove();
  aktualisiere();
  kamera.position.set(0, 2.4, 3.9);
  baueGeminiden(gemJahr());
  const h = decodeURIComponent(location.hash.slice(1));
  if (h === 'geminiden' || /[?&]geminiden\b/.test(location.search)) setTimeout(() => { W.scrollIntoView({ block: 'start' }); gemStart(); }, 300);
  else if (h && NACH_ID[h]) setTimeout(() => waehle(NACH_ID[h], true), 300);
  tabelle(); setInterval(tabelle, 2000);
  requestAnimationFrame(schritt);
  if (location.search.includes('debug')) window.ss = { K, NACH_ID, kamera, steuer, szene, setD: x => { d = x; },
    // fuer die Videoaufnahme (tools/sonnensystem/pruefung/video.mjs): Geminiden-Daten und Kamera ohne Flug
    gem: () => GEM, gemZhr: x => gemZhr(x), gemRate: x => gemRate(x), gemStart, ebenen, gemPunkt,
    halt: () => { laeuft = false; flug = null; fokus = null; steuer.enabled = true; steuer.autoRotate = false; zeigeTempo(); } };
}).catch(e => {
  console.error(e);
  const l = $('.ss-laden');
  if (!l) return;
  l.textContent = T('Die Bahndaten ließen sich nicht laden. Bitte später noch einmal versuchen.', 'The orbit data could not be loaded. Please try again later.');
  console.error(e);
});

addEventListener('hashchange', () => {
  if (location.hash === '#geminiden') { gemStart(); W.scrollIntoView({ behavior: 'smooth', block: 'start' }); return; }
  gemStopp();
  const k = NACH_ID[decodeURIComponent(location.hash.slice(1))];
  if (k) { waehle(k, true); W.scrollIntoView({ behavior: 'smooth', block: 'start' }); }
});
