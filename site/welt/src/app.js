// Weltseite: Globus, Ortswahl und alles, was fuer den gewaehlten Ort gerechnet wird. Texte und Ortsnamen der Sprache stehen in window.WELT (make_welt.py).
import * as astro from './astro.js';
import * as sat from './satelliten.js';
import * as wetter from './wetter.js';
import { Globus } from './globus.js';
import { GROSS, name } from './orte.js';
import { Ortsliste } from './ortsliste.js';
import { zeitzonen, sonnenwind, polarlicht, grenzen } from './ebenen.js';
import SPRACHZONEN from './sprachzonen.json';

const CFG = window.WELT, L = CFG.sprache, T = CFG.texte, W = CFG.wurzel, EN = L === 'de' ? '' : L + '/';
const { MIN, STD, TAG } = astro, NB = '\u00a0', $ = s => document.querySelector(s);
const ortsname = o => name(o, L, CFG.namen);
const LISTE = { ar: '، ', zh: '、', ja: '、' }[L] || ', ', KOMMA = L === 'zh' ? '，' : LISTE, PUNKT = { zh: '。', ja: '。', hi: '। ' }[L] || '. ';
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const setze = (s, w) => s.replace(/\{(\w+)\}/g, (_, k) => w[k]);
const hol = u => fetch(W + u).then(r => r.ok ? r.json() : Promise.reject(new Error(u + ' ' + r.status)));
const zahl = (x, n = 0) => new Intl.NumberFormat(T.locale, { minimumFractionDigits: n, maximumFractionDigits: n }).format(Math.abs(x) < .5 / 10 ** n ? 0 : x).replace(/^[\u200e\u200f\u061c]?-/, L === 'ar' ? '\u200e−' : '−');
const GEMERKT = 'yits-welt-ort', HEL_SAT = 2.5;

const Y = window.YISOrt, DATEN = W + 'welt/daten/';
const S = { ort: null, datum: null, nacht: null, orte: [], bahn: null, sats: null, lauf: 0, wahl: 0, bereit: false, wetterOk: false, alleSat: false, karte: null };
let globus;

// ---------------------------------------------------------------- Formate
const fmt = {};
function f(art, ms) {
  const o = { uhr: { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }, tag: { weekday: 'short', day: 'numeric', month: 'short' },
    lang: { weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' }, stand: { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' } }[art];
  const k = art + S.ort.tz;
  return (fmt[k] ||= new Intl.DateTimeFormat(T.locale, { timeZone: S.ort.tz, ...o })).format(ms);
}
const uhr = ms => f('uhr', ms);
const spanne = ([a, b]) => b - a > 23 * STD ? `24${NB}h` : `${uhr(a)}–${uhr(b)}${versatz(S.ort.tz, a) !== versatz(S.ort.tz, b) ? ` (${versatz(S.ort.tz, a)} → ${versatz(S.ort.tz, b)})` : ''}`;
const spannen = iv => iv.map(spanne).join(LISTE);
const dauer = ms => { const m = Math.round(ms / MIN); return setze(T.std, { h: Math.floor(m / 60), m: String(m % 60).padStart(2, '0') }).replace(/ /g, NB); };
const richtung = az => T.kurz[Math.round(az / 22.5) % 16], richtungLang = az => T.richtungen[Math.round(az / 22.5) % 16];
const versatz = (tz, ms) => Y.versatz(tz, new Date(ms ?? Date.now()));
const koord = o => `${zahl(Math.abs(o.lat), 2)}°${NB}${T.hs[o.lat < 0 ? 1 : 0]}${KOMMA}${zahl(Math.abs(o.lon), 2)}°${NB}${T.hs[o.lon < 0 ? 3 : 2]}`;
const abstand = (a, b) => { const r = Math.PI / 180, c = Math.sin(a.lat * r) * Math.sin(b.lat * r) + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.cos((a.lon - b.lon) * r); return Math.acos(Math.max(-1, Math.min(1, c))) * 6371; };
function naechste(p) { if (S.liste) { const n = S.liste.naechster(p.lat, p.lon); return { name: n.o.name, km: n.km, land: n.o.land }; } let best = null; for (const o of S.orte) { const km = abstand(p, o); if (!best || km < best.km) best = { o, km }; } return { name: ortsname(best.o), km: best.km, land: best.o.land }; }
let listeLaedt = null;
function listeLaden() {                             // 65 000 Orte: erst bei Suche, Zoom oder Punktwahl
  return listeLaedt ||= Promise.all([hol('welt/daten/orte.json'), ['ru', 'zh', 'ja', 'hi', 'ar'].includes(L) ? hol(`welt/daten/orte_${L}.json`).catch(() => null) : null])
    .then(([d, e]) => { S.liste = new Ortsliste(d, e, norm); globus.gross = S.liste; globus.neu(); return S.liste; }).catch(() => { listeLaedt = null; return null; });
}

// ---------------------------------------------------------------- Ort
const stadt = o => ({ id: o.id, name: ortsname(o), name_de: o.name_de, name_en: o.name_en, land: o.land, lat: o.lat, lon: o.lon, h: o.hoehe || 0, tz: o.tz });
const zoneGueltig = z => { try { new Intl.DateTimeFormat('en', { timeZone: z }); return true; } catch (e) { return false; } };
const kanon = z => new Intl.DateTimeFormat('en', { timeZone: z }).resolvedOptions().timeZone;
async function punkt(lat, lon, tz, name, h) {
  lat = Math.max(-90, Math.min(90, lat)); lon = ((lon + 180) % 360 + 360) % 360 - 180;
  const o = { id: '', name: name || '', lat, lon, h: h || 0, tz: 'UTC', zonenArt: '', land: '' };
  if (tz && zoneGueltig(tz)) o.tz = tz;
  else if (Math.abs(lat) > 85) o.zonenArt = 'pol';
  else {
    const z = await HimmelAnsicht.zoneFuer(lat, lon).catch(() => null), k = Math.round(lon / 15);
    if (z) { o.tz = z.tz; o.zonenArt = z.see ? 'see' : 'vorschlag'; }
    else { o.tz = k ? `Etc/GMT${k > 0 ? '-' : '+'}${Math.abs(k)}` : 'UTC'; o.zonenArt = 'fehler'; }     // Etc/GMT-8 heisst UTC+8
  }
  return o;
}
function adresse() {
  const q = new URLSearchParams(), o = S.ort;
  if (o.id) q.set('ort', o.id);
  else { q.set('lat', +o.lat.toFixed(3)); q.set('lon', +o.lon.toFixed(3)); q.set('tz', o.tz); if (o.name) q.set('name', o.name); }
  if (S.datum !== astro.abendDatum(Date.now(), o)) q.set('nacht', S.datum);
  return '?' + q;
}
function fremd(seite, extra) {                      // Link auf /himmel/ und /heute/ mit demselben Ort
  const q = new URLSearchParams(), o = S.ort;
  if (o.id) q.set('ort', o.id); else { q.set('lat', +o.lat.toFixed(3)); q.set('lon', +o.lon.toFixed(3)); q.set('tz', o.tz); q.set('name', o.name || koord(o)); }
  for (const k in extra) q.set(k, extra[k]);
  return `${W}${EN}${seite}/?${q}`;
}
const wand = ms => new Date(Math.round(ms / MIN) * MIN).toISOString().slice(0, 16) + 'Z';      // UTC: eindeutig auch bei der Zeitumstellung

function waehle(o, opt = {}) {
  const vorher = S.ort, vorherDatum = S.datum;
  S.ort = o; S.vermutet = !!opt.vermutet; S.lauf++; S.wahl++; S.alleSat = false; S.ueberflug = null;
  S.datum = opt.datum || (S.datumFest && S.datum) || astro.abendDatum(Date.now(), o);
  if (!opt.vermutet) Y.setze({ id: o.id, name: o.name, spr: L, name_de: o.name_de, name_en: o.name_en, lat: o.lat, lon: o.lon, h: o.h, tz: o.tz, land: o.land });
  if (opt.vonHand) {                                // bewusste Wahl: Sprache passend zum Ort, eigener Eintrag im Verlauf, Rueckmeldung
    if (!opt.ohneSprache && sprachWechsel(o)) { if (vorher) { S.ort = vorher; S.datum = vorherDatum; } return; }      // die Seite wird verlassen: bis dahin (und beim Zurueckblaettern) passen Uhr und Inhalt zusammen
    history.pushState({ welt: 1 }, '', adresse()); melden(o, vorher);
  } else if (!opt.still) history.replaceState(null, '', adresse());
  globus.wahl = { p: [o.lon, o.lat], name: o.name || koord(o), versatz: versatz(o.tz) }; zoneWaehlen(); swZeigen();
  if (opt.fliege !== false) globus.fliege(o.lon, o.lat, opt.zoom); else globus.neu();
  ortZeigen(); alles();
}
const nimmPunkt = async (lat, lon, sprache = true) => {
  if (!S.bereit) return;
  const nr = ++S.wahl, [o] = await Promise.all([punkt(lat, lon), listeLaden()]);
  if (nr !== S.wahl) return;
  const n = naechste(o); if (n && n.km < 60) { o.name = n.km < 3 ? n.name : setze(T.naehe2, { ort: n.name }); }
  o.land = n && n.km < 60 ? n.land : ''; waehle(o, { vonHand: true, ohneSprache: !sprache });
};
function melden(o, vorher, text = T.gewechselt) {
  const m = $('#w-toast'); clearTimeout(S.toast);
  m.innerHTML = `<p><b>${esc(setze(text, { ort: o.name || koord(o) }))}</b><br>${T.ortszeit}: ${uhr(Date.now())}, ${versatz(o.tz)}</p>${vorher ? `<button type="button">${T.rueckgaengig}</button>` : ''}`;
  m.hidden = false; const k = m.querySelector('button'); if (k) k.onclick = () => { m.hidden = true; history.back(); };
  S.toast = setTimeout(() => { m.hidden = true; }, 9000);
}

// ---------------------------------------------------------------- Sprache folgt dem Ort
const FR_CA = o => o.tz === 'America/Toronto' && (o.lon > -74.4 || (o.lat > 47 && o.lon > -79.5)), EIGEN = { montreal: 'fr', genf: 'fr', genève: 'fr', geneva: 'fr' };
/** Sprache zum Ort: Land, sonst Zeitzone; null auf See, an den Polen und ohne passende Sprache */
function spracheFuer(o) {
  if (Math.abs(o.lat) > 85) return null;
  if (EIGEN[String(o.id || o.name_en || o.name).toLowerCase()] || FR_CA(o)) return 'fr';
  return o.land ? SPRACHZONEN.land[o.land] || 'heim' : /^Etc|^UTC/.test(o.tz) || o.zonenArt === 'see' ? null : SPRACHZONEN.zone[o.tz] || 'heim';
}
function sprachWechsel(o) {
  const z = Y.sprache(); if (z.fest) return false;
  let ziel = spracheFuer(o); if (ziel === 'heim') ziel = z.heim || L; if (!ziel || ziel === L || !Y.WELT[ziel]) return false;
  const heim = z.heim || L; Y.setzeSprache({ ...z, heim, akt: ziel, gewechselt: ziel !== heim, wetter: S.wetterOk });
  location.href = W + Y.WELT[ziel] + adresse() + '#ort'; return true;
}
function spracheEinrichten() {
  const z = Y.sprache(), k = $('#w-sprachfolge'); k.checked = !z.fest;
  k.onchange = () => { const y = Y.sprache(); if (k.checked) { delete y.fest; Y.setzeSprache({ ...y, akt: L }); if (S.ort) sprachWechsel(S.ort); } else Y.setzeSprache({ ...y, fest: true, akt: L }); };
  Y.setzeSprache({ ...z, heim: z.heim || L, akt: L, gewechselt: false });
  if (z.wetter) S.wetterOk = true;
  document.querySelectorAll('[data-sprache]').forEach(a => a.addEventListener('click', () => { Y.setzeSprache({ heim: a.lang, akt: a.lang, fest: true, wetter: S.wetterOk }); a.href = a.href.split('?')[0] + adresse(); }));
  if (z.heim && z.heim !== L && !z.fest) {          // zweisprachig: neue Sprache und Rueckweg in der eigenen
    const m = $('#w-sprachinfo'), h = CFG.heim[z.heim]; m.hidden = false;
    m.innerHTML = `<p>${T.spNeu} <span lang="${z.heim}" dir="${z.heim === 'ar' ? 'rtl' : 'ltr'}">${h[0]}</span></p><button type="button" lang="${z.heim}">${h[1]}</button>`;
    m.querySelector('button').onclick = () => { Y.setzeSprache({ heim: z.heim, akt: z.heim, fest: true, wetter: S.wetterOk }); location.href = W + Y.WELT[z.heim] + adresse(); };
  }
}
function gemerkt() {
  try { const g = JSON.parse(localStorage.getItem(GEMERKT)); if (!g || !(Date.now() < g.bis) || !g.ort) return null;
    const o = g.ort, st = S.orte.find(x => x.id === o.id);
    if (st) return { ort: stadt(st) };
    if (!(Math.abs(o.lat) <= 90 && Math.abs(o.lon) <= 180) || typeof o.tz !== 'string' || !zoneGueltig(o.tz)) return null;
    return { ort: { id: '', name: typeof o.name === 'string' ? o.name.slice(0, 60) : '', lat: +o.lat, lon: +o.lon, h: +o.h || 0, tz: o.tz, zonenArt: '' } }; } catch (e) { return null; }
}
function ortZeigen() {
  const o = S.ort, n = !o.id && !o.name && naechste(o), g = gemerkt(), region = o.region && o.region !== o.name ? o.region : '';
  const zonen = o.id || o.nr !== undefined ? [] : Intl.supportedValuesOf ? Intl.supportedValuesOf('timeZone') : [];
  if (!zonen.includes('UTC')) zonen.push('UTC');
  if (!zonen.includes(o.tz)) zonen.push(o.tz);
  $('#w-ort').innerHTML = `<h2 id="ort" tabindex="-1">${esc(o.name || T.punkt)}</h2>
    <p class="w-koord">${[region, landName(o.land)].filter(Boolean).map(esc).join(LISTE)}${region || o.land ? ' · ' : ''}${koord(o)}${n ? `<br>${esc(setze(T.naehe, { km: zahl(n.km), ort: n.name }))}` : ''}</p>
    <p class="w-uhr"><span>${T.ortszeit}</span> <b id="w-uhr"></b> <span class="leise" id="w-versatz"></span></p>
    ${S.vermutet ? `<p class="w-vermutet">${T.vermutet}</p>` : ''}
    <dl class="w-kurz" id="w-kurz"></dl>
    ${o.zonenArt ? `<details class="w-zonenwahl"><summary>${T.zone}: ${versatz(o.tz)}</summary><p class="leise">${{ see: T.zoneSee, pol: T.zonePol, fehler: T.zoneFehler }[o.zonenArt] || T.zoneVorschlag}</p><label class="w-zone">${T.zone}<select id="w-zone">${zonen.map(z => `<option${z === o.tz ? ' selected' : ''}>${esc(z)}</option>`).join('')}</select></label></details>` : ''}
    <p class="w-knoepfe"><button type="button" id="w-teilen">${T.teilen}</button><button type="button" id="w-merken">${g ? T.vergessen : T.merken}</button></p>
    <p class="leise" id="w-merkinfo" role="status"></p>`;
  uhrStellen();
  const zw = $('#w-zone');
  if (zw) zw.onchange = () => waehle({ ...S.ort, tz: zw.value, zonenArt: '' }, { fliege: false });
  $('#w-teilen').onclick = async () => { try { await navigator.clipboard.writeText(location.origin + location.pathname + adresse()); $('#w-merkinfo').textContent = T.kopiert; } catch (e) { $('#w-merkinfo').textContent = location.href; } };
  $('#w-merken').onclick = () => {
    try {
      if (gemerkt()) { localStorage.removeItem(GEMERKT); $('#w-merken').textContent = T.merken; $('#w-merkinfo').textContent = ''; }
      else { localStorage.setItem(GEMERKT, JSON.stringify({ bis: Date.now() + 30 * TAG, ort: S.ort })); $('#w-merken').textContent = T.vergessen; $('#w-merkinfo').textContent = T.gemerkt; }
    } catch (e) { /* Speicher gesperrt */ }
  };
}
const landName = (() => { try { const d = new Intl.DisplayNames([T.locale], { type: 'region' }); return c => c ? d.of(c) : ''; } catch (x) { return c => c || ''; } })();
function uhrStellen() { const u = $('#w-uhr'), v = $('#w-versatz'); if (v) v.textContent = versatz(S.ort.tz); if (u) u.textContent = `${uhr(Date.now())}${KOMMA}${f('tag', Date.now())}`; }

// ---------------------------------------------------------------- Suche
const norm = s => String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/ß/g, 'ss').replace(/[^\p{L}\p{M}\p{N}]+/gu, ' ').trim();
function sucheEinrichten() {
  const e = $('#w-suche'), l = $('#w-treffer'); let tr = [], akt = -1;
  const land = landName;
  e.addEventListener('focus', () => { if (!S.liste) listeLaden().then(d => { if (d && e.value) e.dispatchEvent(new Event('input')); }); });
  const zu = () => { l.hidden = true; e.setAttribute('aria-expanded', 'false'); e.removeAttribute('aria-activedescendant'); akt = -1; };
  const nimm = i => { const t = tr[i]; if (!t) return; zu(); e.value = ''; e.blur(); if (t.o) waehle(t.o.nr !== undefined ? { ...t.o, zonenArt: '' } : stadt(t.o), { zoom: Math.max(globus.zoom, 5), vonHand: true }); else nimmPunkt(t.lat, t.lon); };
  const male = () => { [...l.children].forEach((x, i) => x.setAttribute('aria-selected', i === akt)); if (akt >= 0) { e.setAttribute('aria-activedescendant', 'w-t' + akt); l.children[akt].scrollIntoView({ block: 'nearest' }); } };
  e.addEventListener('input', () => {
    const q = norm(e.value), k = /^\s*(-?\d{1,2}(?:[.,]\d+)?)\s*°?\s*[;,\s]\s*(-?\d{1,3}(?:[.,]\d+)?)\s*°?\s*$/.exec(e.value.replace(/−/g, '-'));
    akt = -1; e.removeAttribute('aria-activedescendant');
    if (k) { const lat = +k[1].replace(',', '.'), lon = +k[2].replace(',', '.'); tr = Math.abs(lat) <= 90 && Math.abs(lon) <= 360 ? [{ lat, lon }] : []; }
    else if (!q) return zu();
    else tr = S.orte.map(o => { const n = [ortsname(o), o.name_en, o.name_de].map(norm), p = Math.min(...n.map(x => x.startsWith(q) ? 0 : (' ' + x).includes(' ' + q) ? 1 : 9)); return { o, p: p < 9 ? p : norm(land(o.land)).startsWith(q) ? 2 : 9 }; })
      .filter(x => x.p < 9).sort((a, b) => a.p - b.p || (GROSS.includes(b.o.id) - GROSS.includes(a.o.id)) || ortsname(a.o).localeCompare(ortsname(b.o))).slice(0, 8);
    if (!k && q && S.liste) {                       // dann die grosse Liste, ohne die schon genannten; genaue Treffer nach vorn
      const mehr = S.liste.suche(q, 24).filter(o => !tr.some(t => abstand(t.o, o) < 12)), voll = o => norm(o.name) === q || norm(o.name_en) === q;
      tr = [...tr.map(t => ({ ...t, r: voll({ name: ortsname(t.o), name_en: t.o.name_en }) ? 0 : t.p ? 3 : /^[ (,]/.test(norm(ortsname(t.o)).slice(q.length)) ? .5 : 2 })), ...mehr.map(o => ({ o, r: voll(o) ? 1 : 2.5 }))].sort((a, b) => a.r - b.r).slice(0, 9);
    }
    l.innerHTML = tr.length ? tr.map((t, i) => `<li role="option" id="w-t${i}" aria-selected="false">${t.o ? `<b>${esc(t.o.nr !== undefined ? t.o.name : ortsname(t.o))}</b> <span>${esc([t.o.region, land(t.o.land)].filter(Boolean).join(LISTE))}</span>` : esc(koord(t))}</li>`).join('') : `<li class="leer">${esc(T.nichts)}</li>`;
    if (!k && q.length > 2 && (!tr.length || tr.every(t => norm(t.o.nr !== undefined ? t.o.name : ortsname(t.o)) !== q))) { const m = document.createElement('li'); m.className = 'mehr'; m.innerHTML = `<button type="button">${esc(T.mehrOrte)}</button>`; m.firstChild.onclick = () => mehrSuchen(e.value, m); l.append(m); }
    l.hidden = false; e.setAttribute('aria-expanded', 'true');
  });
  const mehrSuchen = async (text, li) => {          // Orte unter 5000 Einwohnern: nur auf Knopfdruck
    li.textContent = T.rechnet;
    try {
      const r = await fetch(`https://geocoding-api.open-meteo.com/v1/search?count=8&language=${L}&name=${encodeURIComponent(text.trim())}`); if (!r.ok) throw new Error(r.status);
      if (e.value !== text) return;
      tr = ((await r.json()).results || []).filter(o => o.timezone && zoneGueltig(o.timezone)).map(o => ({ o: { nr: -1, id: '', name: o.name, region: o.admin1 || '', land: o.country_code || '', lat: o.latitude, lon: o.longitude, h: o.elevation || 0, tz: o.timezone } }));
      l.innerHTML = tr.length ? tr.map((t, i) => `<li role="option" id="w-t${i}" aria-selected="false"><b>${esc(t.o.name)}</b> <span>${esc([t.o.region, land(t.o.land)].filter(Boolean).join(LISTE))}</span></li>`).join('') : `<li class="leer">${esc(T.nichts)}</li>`; akt = -1; l.hidden = false;
    } catch (x) { li.textContent = T.nichts; }
  };
  e.addEventListener('keydown', x => {
    if (x.key === 'ArrowDown' || x.key === 'ArrowUp') { if (tr.length && !l.hidden) { akt = (akt + (x.key === 'ArrowDown' ? 1 : tr.length - (akt < 0 ? 0 : 1))) % tr.length; male(); } x.preventDefault(); }
    else if (x.key === 'Enter') { nimm(akt < 0 ? 0 : akt); x.preventDefault(); } else if (x.key === 'Escape') zu();
  });
  l.addEventListener('pointerdown', x => x.preventDefault());
  l.addEventListener('click', x => { const li = x.target.closest('li[role]'); if (li) nimm([...l.children].indexOf(li)); });
  e.addEventListener('blur', () => setTimeout(zu, 150));
  $('#w-meiner').onclick = () => {
    const nein = () => { $('#w-meldung').textContent = T.meinerFehler; };
    $('#w-meldung').textContent = '';
    if (!navigator.geolocation) return nein();
    const nr = ++S.wahl;
    navigator.geolocation.getCurrentPosition(p => nr === S.wahl && nimmPunkt(+p.coords.latitude.toFixed(2), +p.coords.longitude.toFixed(2)), nein, { timeout: 15e3, maximumAge: 6e5 });
  };
}

// ---------------------------------------------------------------- Nacht und Planeten
const jahre = { min: CFG.jahre[0], max: CFG.jahre[CFG.jahre.length - 1] };
async function jahrLaden(j) { j = Math.max(jahre.min, Math.min(jahre.max, j)); if (!astro.hatJahr(j)) astro.setzeBahnen(j, await hol(`himmel/bahnen_${j}.json`)); }
const verschiebe = (d, n) => new Date(Date.parse(d) + n * TAG).toISOString().slice(0, 10);
async function datumSetzen(d) {
  if (!/^\d{4}-\d\d-\d\d$/.test(d) || +d.slice(0, 4) < jahre.min || +d.slice(0, 4) > jahre.max) return;
  S.datum = d; S.datumFest = d !== astro.abendDatum(Date.now(), S.ort); S.lauf++; S.alleSat = false;
  $('#w-datum').value = d;
  history.replaceState(null, '', adresse()); alles();
}
async function alles() {
  const nr = S.lauf;
  $('#w-kurz').innerHTML = `<div><dd>${T.rechnet}</dd></div>`; $('#w-nacht').innerHTML = $('#w-sat').innerHTML = `<p class="leise">${T.rechnet}</p>`;
  try { await jahrLaden(+S.datum.slice(0, 4)); } catch (e) {
    if (nr !== S.lauf) return;
    $('#w-nachtkopf').textContent = S.datum; $('#w-sat').innerHTML = ''; $('#w-kurz').innerHTML = '';
    $('#w-nacht').innerHTML = `<p>${T.nachtFehler}</p><p><button type="button" id="w-nnoch">${T.nochmal}</button></p>`;
    $('#w-nnoch').onclick = alles; return;
  }
  if (nr !== S.lauf) return;
  S.nacht = astro.nacht(S.datum, S.ort);
  $('#w-tag').textContent = S.datum === astro.abendDatum(Date.now(), S.ort) ? T.heuteNacht : T.nacht;
  const kt = `<b>${esc(setze(T.kontext, { ort: S.ort.name || koord(S.ort), n: setze(T.j_nacht, { a: new Intl.DateTimeFormat(T.locale, { timeZone: S.ort.tz, day: 'numeric', month: 'short' }).format(S.nacht.a), b: new Intl.DateTimeFormat(T.locale, { timeZone: S.ort.tz, day: 'numeric', month: 'short', year: 'numeric' }).format(S.nacht.b) }), v: versatz(S.ort.tz, S.nacht.tief) }))}</b>`;
  document.querySelectorAll('.w-kontext').forEach(p => { p.innerHTML = kt; });
  jahrStellen(); kurz(); nachtZeigen(); wetterZeigen(); karteStellen(); satZeigen();
}
function leiste(n, inhalt, klasse = '') { return `<div class="w-leiste ${klasse}" aria-hidden="true">${inhalt}</div>`; }
function nachtZeigen() {
  const n = S.nacht, L0 = n.von, D = n.bis - n.von, pz = t => ((Math.max(L0, Math.min(n.bis, t)) - L0) / D * 100).toFixed(2);
  const st = (iv, k) => iv.map(([a, b]) => +pz(b) > +pz(a) ? `<i class="${k}" style="left:${pz(a)}%;width:${(pz(b) - pz(a)).toFixed(2)}%"></i>` : '').join('');
  const jetzt = Date.now(), jz = jetzt > L0 && jetzt < n.bis ? `<em style="left:${pz(jetzt)}%"></em>` : '';
  const grund = st(n.unterHorizont, 'd1') + st(n.buergerlich, 'd2') + st(n.nautisch, 'd3') + st(n.astronomisch, 'd4');
  const schritt = D > 15 * STD ? 4 : D > 9 * STD ? 3 : 2; let achse = '';
  for (let t = Math.ceil(L0 / STD) * STD; t <= n.bis; t += STD) { const w = HimmelAnsicht.wandzeit(t, S.ort.tz); const tt = t - w.min * MIN; if (w.std % schritt === 0 && tt >= L0 && +pz(tt) > 2 && +pz(tt) < 97) achse += `<span style="left:${pz(tt)}%">${uhr(tt)}</span>`; }
  const u = n.unterHorizont, dk = n.astronomisch, om = astro.dauer(astro.ohne(dk, n.mond)), sonne = [];
  // nur echte Durchgaenge durch den Horizont, nicht die Raender des Fensters (Ortsmittag)
  const wege = u.flatMap(([a, b]) => [a > n.a && setze(T.untergang, { z: uhr(a) }), b < n.b && setze(T.aufgang, { z: uhr(b) })]).filter(Boolean);
  if (wege.length) sonne.push(wege.join(LISTE));
  if (dk.length) sonne.push(setze(T.dunkel, { z: spannen(dk), d: dauer(astro.dauer(dk)) }) + (n.mond.length && om < astro.dauer(dk) - 5 * MIN ? KOMMA + setze(T.davonOhneMond, { d: dauer(om) }) : ''));
  const satz = T['a_' + n.art] ? setze(T['a_' + n.art], { h: zahl(Math.max(0, -n.min)) }) : '';
  const imBild = n.mond.filter(([a, b]) => b > n.von && a < n.bis);
  const mondT = setze(T.mondText, { p: zahl(n.licht.licht * 100), r: n.licht.zunehmend ? T.zunehmend : T.abnehmend }) + KOMMA + (!imBild.length ? T.mondNie : astro.dauer(n.mond) > n.b - n.a - MIN ? T.mondGanz : setze(T.mondDa, { z: spannen(imBild) }));
  const zeile = (name, text, bild, k = '') => `<li class="${k}"><b>${name}</b><span>${text}</span>${bild}</li>`;
  const pl = astro.planeten(n), da = pl.filter(p => p.sichtbar), weg = pl.filter(p => !p.sichtbar && !p.schwach);
  const plz = da.map(p => zeile(T[p.name], `${setze(p.fenster.some(w => Math.abs(p.best.t - w[0]) < 6 * MIN || Math.abs(p.best.t - w[1]) < 6 * MIN) ? T.plText2 : T.plText, { z: spannen(p.fenster), t: uhr(p.best.t), h: zahl(p.best.alt), r: richtungLang(p.best.az) })}${p.mag != null ? ` <small>${zahl(p.mag, 1)}${NB}${T.mag}${p.schwach ? KOMMA + (p.name === 'URANUS' ? T.fernglas : T.teleskop) : ''}</small>` : ''}`,
    leiste(n, grund + st(p.fenster, 'p') + `<u style="left:${pz(p.best.t)}%"></u>` + jz), p.schwach ? 'schwach' : ''));
  const tag2 = Date.parse(verschiebe(S.datum, 1)) + TAG / 2, ft = new Intl.DateTimeFormat(T.locale, { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'long' }), fj = new Intl.DateTimeFormat(T.locale, { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' });
  $('#w-nachtkopf').textContent = setze(T.nachtVom, { a: ft.format(Date.parse(S.datum) + TAG / 2), b: fj.format(tag2) });
  $('#w-datum').value = S.datum;
  $('#w-nacht').innerHTML = `${satz ? `<p class="hinweis">${satz}</p>` : ''}
    <ul class="w-zeilen"><li class="achse"><b></b><span></span><div class="w-achse" aria-hidden="true">${achse}</div></li>
    ${zeile(T.sonne, sonne.join(PUNKT) || '–', leiste(n, grund + jz))}${zeile(T.mond, mondT, leiste(n, grund + st(n.mond, 'm') + jz))}</ul>
    ${n.art === 'polartag' || n.art === 'hell' ? '' : da.some(p => !p.schwach) ? '' : `<p>${T.keinePlaneten}</p>`}
    <ul class="w-zeilen">${plz.join('')}</ul>${weg.length ? `<p class="leise">${weg.map(p => T[p.name]).join(LISTE)}: ${T.plNicht}${PUNKT.trim()}</p>` : ''}
    <p class="leise">${T.magErkl}</p>
    <p class="w-legende" aria-hidden="true"><span><i class="t"></i>${T.l_tag}</span><span><i class="d2"></i>${T.l_daemmerung}</span><span><i class="d4"></i>${T.l_dunkel}</span><span><i class="mo"></i>${T.l_mond}</span><span><i class="pl"></i>${T.l_planet}</span><span><i class="b"></i>${T.l_best}</span>${jz ? `<span><i class="j"></i>${T.l_jetzt}</span>` : ''}</p>`;
}

/** Kurzfassung neben dem Globus; hell = hellster Ueberflug (undefined: noch nicht gerechnet) */
function kurz(hell) {
  const n = S.nacht, dk = n.astronomisch, k = $('#w-kurz');
  if (!k) return;
  const z = (a, b, c) => `<div><dt>${a}</dt><dd><a href="#${c}">${b}</a></dd></div>`, voll = dk.length && astro.dauer(dk) > n.b - n.a - MIN;
  const plz = astro.planeten(n).filter(p => p.sichtbar && !p.schwach).map(p => `${T[p.name]} <small>${spannen(p.fenster)}</small>`);
  if (hell !== undefined) S.hell = { lauf: S.lauf, x: hell };
  const h = S.hell && S.hell.lauf === S.lauf ? S.hell.x : undefined, w = S.wetterKurz && S.wetterKurz.lauf === S.lauf ? S.wetterKurz.html : null;
  k.innerHTML = z(T.k_wetter, w || (S.wetterOk ? T.wetterLaedt : T.wetterLaden), 'wetter') + z(T.k_dunkel, voll ? T.polDunkel : dk.length ? spannen(dk) : T.k_keine, 'planeten') + z(T.k_planeten, plz.join('<br>') || T.k_keine, 'planeten')
    + z(T.k_iss, h === undefined ? T.rechnet : h ? `${esc(h.name)} ${uhr(h.max.t)}${KOMMA}${zahl(h.max.alt)}° ${richtung(h.max.az)}` : T.k_keine, 'sat');
  const wl = k.querySelector('a[href="#wetter"]'); if (wl && !S.wetterOk) wl.onclick = () => { S.wetterOk = true; wetterZeigen(); kurz(); };
}

// ---------------------------------------------------------------- Himmelsjahr
const gesehen = { 'w-jahr': false, 'w-pj': false }; let jahrBuendel = null;
function jahrStellen() {
  const J = Math.min(jahre.max, S.jahrFest || new Date(Date.parse(S.datum) + 14 * TAG).getUTCFullYear()), name = S.ort.name || koord(S.ort);
  $('#w-jahrwahl').value = $('#w-pjwahl').value = J; $('#w-jahrtitel').textContent = setze(T.jahrT, { j: J, ort: name }); $('#w-pjtitel').textContent = setze(T.pjT, { j: J, ort: name });
  const da = Object.keys(gesehen).filter(k => gesehen[k]); if (!da.length) return;
  jahrBuendel ||= new Promise((ja, nein) => { const s = document.createElement('script'); s.src = CFG.jahrjs; s.onload = ja; s.onerror = nein; document.head.append(s); });
  // im Planetenjahr gewaehlte Nacht: ganze Seite darauf stellen, das Jahr im Diagramm bleibt
  const waehle = async d => { S.jahrFest = J; await datumSetzen(d); $('#planeten').scrollIntoView({ behavior: globus.ruhig ? 'auto' : 'smooth' }); };
  jahrBuendel.then(() => da.map(k => k === 'w-jahr' ? window.YISJahr.jahr($('#w-jahr'), { ort: S.ort, J, T, L, W, name }) : window.YISJahr.planeten($('#w-pj'), { ort: S.ort, J, T, L, W, name, datum: S.datum, waehle })))
    .catch(() => { jahrBuendel = null; da.forEach(k => { $('#' + k).innerHTML = `<p>${T.nachtFehler}</p>`; }); });
}
function jahrEinrichten() {
  ['#w-jahrwahl', '#w-pjwahl'].forEach(w => { $(w).onchange = e => { S.jahrFest = +e.target.value; jahrStellen(); }; });
  for (const k in gesehen) new IntersectionObserver((e, b) => { if (e.some(x => x.isIntersecting)) { b.disconnect(); gesehen[k] = true; if (S.nacht) jahrStellen(); } }, { rootMargin: '400px' }).observe($('#' + k));
}

// ---------------------------------------------------------------- Satelliten
async function satZeigen() {
  const box = $('#w-sat'), nr = S.lauf, n = S.nacht, jetzt = Date.now();
  if (!S.bahn) { kurz(null); box.innerHTML = `<p>${T.satFehler}</p>`; return; }
  if (!S.sats) S.sats = sat.lade(S.bahn, jetzt);
  S.sats = S.sats.filter(s => (jetzt - s.epoche) / TAG <= sat.MAX_ALTER_TAGE);
  box.setAttribute('aria-busy', 'true');
  if (!S.sats.length) { kurz(null); box.removeAttribute('aria-busy'); box.innerHTML = `<p>${T.satFehler}</p>`; return; }
  const neu = Math.max(...S.sats.map(s => s.epoche)), ende = neu + 6 * TAG;
  if (n.b < jetzt) { kurz(null); box.removeAttribute('aria-busy'); box.innerHTML = `<p>${T.satVorbei}</p>`; return; }
  if (n.a > ende) { kurz(null); box.removeAttribute('aria-busy'); box.innerHTML = `<p>${setze(T.satFern, { d: f('tag', ende) })}</p>`; return; }
  const e = await sat.nachtUeberfluege(S.sats, n, () => nr !== S.lauf);
  if (!e || nr !== S.lauf) return;
  box.removeAttribute('aria-busy');
  kurz(e.filter(x => x.ende.t > jetzt && x.mag <= HEL_SAT).sort((a, b) => a.mag - b.mag)[0] || null);
  // Standard: was noch kommt und hell ist, hoechstens die acht hellsten; auf Knopfdruck alle
  const hell = e.filter(x => x.mag <= HEL_SAT && x.ende.t > jetzt).sort((a, b) => a.mag - b.mag).slice(0, 3).sort((a, b) => a.beginn.t - b.beginn.t), liste = S.alleSat ? e : hell;
  const pkt = p => setze(T.satHoch, { h: zahl(p.alt), r: richtung(p.az) }).replace(' ', NB);
  const zeile = x => { const vorbei = x.ende.t < jetzt; return `<tr${vorbei ? ' class="vorbei"' : ''}><td><b>${uhr(x.beginn.t)}</b><small>${uhr(x.ende.t)}</small></td><td><b translate="no" class="notranslate">${esc(x.name)}</b><span class="weg">${setze(T.satWeg, { a: pkt(x.beginn), m: pkt(x.max), e: pkt(x.ende) })}</span>${x.schatten ? `<small>${x.schatten === 'ein' ? T.satEin : T.satAus}</small>` : ''}${vorbei ? `<small>${T.satVorbeiZeile}</small>` : ''}</td>
    <td class="mag">${zahl(x.mag, 1)}${NB}${T.mag}</td><td><button type="button" data-flug="${liste.indexOf(x)}" aria-label="${esc(T.flugbahn + ': ' + x.name + ' ' + uhr(x.max.t))}">${T.flugbahn}</button></td></tr>`; };
  const spa = Math.max(...liste.map(x => x.spanne), 0.5), aelteste = Math.min(neu, ...liste.map(x => x.epoche)), alter = (jetzt - aelteste) / TAG;
  box.innerHTML = `${alter > sat.WARN_ALTER_TAGE ? `<p class="hinweis">${setze(T.satAlt, { n: zahl(alter) })}</p>` : ''}
    ${liste.length ? `<table class="w-sat"><thead><tr><th scope="col">${T.satK1}</th><th scope="col">${T.satK2}</th><th scope="col">${T.satK3}</th><th></th></tr></thead><tbody>${liste.map(zeile).join('')}</tbody></table>` : `<p>${n.buergerlich.length ? (e.length ? T.satNichts : T.satLeer) : T.satLeer}</p>`}
    ${e.length > hell.length ? `<p><button type="button" id="w-alle">${S.alleSat ? T.satWeniger : setze(T.satAlle, { n: e.length })}</button></p>` : ''}
    <p class="leise">${setze(T.satLeicht, { s: zahl(spa, 1) })} ${setze(T.satStand, { z: f('stand', aelteste) })}</p>`;
  box.querySelectorAll('[data-flug]').forEach(b => { b.onclick = () => flugbahn(liste[+b.dataset.flug]); });
  const k = $('#w-alle'); if (k) k.onclick = () => { S.alleSat = !S.alleSat; satZeigen(); };
}
function issStellen() {
  if (!S.bahn) return;
  if (!S.iss) { const l = sat.lade({ satelliten: (S.bahn.satelliten || []).filter(s => s.norad === 25544) }, Date.now()); if (!l.length) return; S.iss = l[0]; }
  const t = Date.now(), p = sat.unterPunkt(S.iss.rec, t);
  if (!p) return;
  if (!S.issSpur || t - S.issSpur.t > 6e4) { const s = []; for (let k = -10; k <= 80; k += 2) { const q = sat.unterPunkt(S.iss.rec, t + k * MIN); if (q) s.push([q.lon, q.lat]); } S.issSpur = { t, s }; }
  globus.sat = { name: 'ISS', punkt: [p.lon, p.lat], spur: S.issSpur.s };
  globus.sonne = astro.geo('SONNE', t) && (() => { const g = astro.geo('SONNE', t); return { lat: g.dec, lon: ((g.ra - HimmelAnsicht.rechne.gast(t / TAG + 2440587.5) + 540) % 360 + 360) % 360 - 180 }; })();
  globus.neu();
  $('#w-iss').textContent = setze(T.issJetzt, { p: koord(p), h: zahl(p.h) });
}

// ---------------------------------------------------------------- Wetter
async function wetterZeigen() {
  const box = $('#w-wetter'), nr = S.lauf;
  Y.setzeSprache({ ...Y.sprache(), wetter: S.wetterOk });
  if (!S.wetterOk) {
    if ($('#w-wladen')) return;
    box.innerHTML = `<p>${T.wetterFrage}</p><p><button type="button" class="haupt" id="w-wladen">${T.wetterLaden}</button></p>`;
    $('#w-wladen').onclick = () => { S.wetterOk = true; wetterZeigen(); kurz(); };
    return;
  }
  box.innerHTML = `<p role="status">${T.wetterLaedt}</p>`;
  let d;
  try { d = await wetter.abruf(S.ort); } catch (e) {
    if (nr !== S.lauf) return;
    S.wetterKurz = { lauf: S.lauf, html: T.wetterFehler }; kurz(); box.innerHTML = `<p>${T.wetterFehler}</p><p><button type="button" id="w-wnoch">${T.nochmal}</button></p>`; $('#w-wnoch').onclick = wetterZeigen; return;
  }
  if (nr !== S.lauf) return;
  const N = wetter.rechne(d, S.ort, Date.now()), heute = N.find(n => n.datum === S.datum) || (S.datumFest ? null : N[0]);
  S.wetterKurz = null;
  const sym = { gruen: '✓', gelb: '~', rot: '×' };
  const std = ms => uhr(ms), punkte = x => x === null ? '–' : `<span class="noten" role="img" aria-label="${x}/5">${[1, 2, 3, 4, 5].map(i => `<i${i <= x ? ' class="an"' : ''}></i>`).join('')}</span>`;
  const satzVon = (n, fen) => {
    const wolkenlos = n.von && n.art !== 'ganz' && fen.every(s => s.himmel === 'klar');     // nur die Durchsicht schwankt
    return setze(wolkenlos ? T.w_wolkenlos : T['w_' + n.art], { a: n.von ? std(n.von) : '', b: n.bis ? std(n.bis) : '' }) + (n.zusatz ? KOMMA + T['z_' + n.zusatz] : '');
  };
  // Himmel je Stunde: Kachel nachtblau, Wolken decken sie von oben nach Anteil zu
  const kachel = (s, zahlen) => `<i class="w-himmel${s.b === null ? ' leer' : s.b < 15 ? ' frei' : ''}" style="--b:${s.b === null ? 0 : Math.round(s.b)}%"${zahlen ? '' : ` title="${uhr(s.t)}: ${s.b === null ? '–' : zahl(s.b) + NB + '%'}"`}></i>`;
  const kurzname = n => f('tag', n.a + 6 * STD), ampel = n => `<span class="w-ampel ${n.ampel}"><span aria-hidden="true">${sym[n.ampel]}</span> ${T[n.ampel]}</span>`;
  const karte = n => {                              // weitere Naechte: kleine Karte
    const fen = n.stunden.filter(s => s.fenster); if (!fen.length) return `<div class="w-wn"><h3>${kurzname(n)}</h3><p>${T.wetterHell}</p></div>`;
    return `<div class="w-wn"><h3>${kurzname(n)} ${ampel(n)}</h3><p class="satz">${satzVon(n, fen)}${n.unsicher ? ` <small>(${T.unsicher})</small>` : ''}</p>
      <div class="w-streifen" role="img" aria-label="${esc(T.wolken + ': ' + fen.map(s => `${uhr(s.t)} ${s.b === null ? '–' : zahl(s.b) + ' %'}`).join(LISTE))}">${fen.map(s => kachel(s)).join('')}</div>
      <p class="w-von"><span>${uhr(fen[0].t)}</span><span>${uhr(fen[fen.length - 1].t + STD)}</span></p>
      <p class="w-noten"><span>${T.seeing}</span>${punkte(n.seeing)}<span>${T.transparenz}</span>${punkte(n.transparenz)}</p></div>`;
  };
  const gross = n => {                              // gewaehlte Nacht: Urteil, Kennwerte, Stunde fuer Stunde
    const fen = n.stunden.filter(s => s.fenster); if (!fen.length) return `<div class="w-wg"><p>${T.wetterHell}</p></div>`;
    const da = k => fen.map(s => s[k]).filter(x => x !== null), t = da('temp'), w = da('wind'), feucht = fen.some(s => s.temp !== null && s.tau !== null && s.temp - s.tau < 2), regen = da('regen').some(x => x >= .1);
    const zeile = (name, wert, k = '') => `<tr class="${k}"><th scope="row">${name}</th>${fen.map(s => `<td>${wert(s)}</td>`).join('')}</tr>`, oder = (x, g) => x === null ? '–' : g(x);
    const wert = (name, x) => `<div><dt>${name}</dt><dd>${x}</dd></div>`;
    return `<div class="w-wg"><div class="w-urteil">${ampel(n)}<p class="satz">${satzVon(n, fen)}${n.unsicher ? ` <small>(${T.unsicher})</small>` : ''}</p></div>
      <dl class="w-werte">${wert(T.seeing, punkte(n.seeing))}${wert(T.transparenz, punkte(n.transparenz))}${t.length ? wert(T.wt_temp, `<bdi dir="ltr">${[...new Set([zahl(Math.min(...t)), zahl(Math.max(...t))])].join(' … ')}${NB}°C</bdi>`) : ''}${w.length ? wert(T.wt_wind, `${zahl(Math.max(...w) * 3.6)}${NB}${T.wt_kmh}`) : ''}</dl>
      ${feucht ? `<p class="w-tau">💧 ${T.wt_tauW}</p>` : ''}
      <div class="w-stunden" tabindex="0" role="region" aria-label="${esc(T.wolken)}"><table><thead><tr><th scope="col">${T.wt_std}</th>${fen.map(s => `<th scope="col">${uhr(s.t)}</th>`).join('')}</tr></thead><tbody>
      ${zeile(T.wt_wolken, s => kachel(s, true) + `<b>${oder(s.b, x => zahl(x) + NB + '%')}</b>`, 'wolken')}${regen ? zeile(`${T.wt_regen} <small>mm</small>`, s => oder(s.regen, x => zahl(x, 1))) : ''}${t.length ? zeile(`${T.wt_temp} <small>°C</small>`, s => oder(s.temp, x => zahl(x))) + zeile(`${T.wt_tau} <small>°C</small>`, s => oder(s.tau, x => zahl(x))) : ''}${zeile(`${T.wt_wind} <small>${T.wt_kmh}</small>`, s => oder(s.wind, x => zahl(x * 3.6)))}</tbody></table></div></div>`;
  };
  const rest = N.filter(n => n !== heute);
  if (heute) { const fen = heute.stunden.filter(s => s.fenster); S.wetterKurz = { lauf: S.lauf, html: fen.length ? `${sym[heute.ampel]} ${T[heute.ampel]} · ${satzVon(heute, fen)}` : T.wetterHell }; }
  else S.wetterKurz = { lauf: S.lauf, html: T.k_wFern };
  kurz();
  box.innerHTML = `${heute ? gross(heute) : `<p>${T.wetterFern}</p>`}${rest.length ? `<h3 class="w-weitere">${T.weitereNaechte}</h3><div class="w-wetter">${rest.map(karte).join('')}</div>` : ''}
    <p class="leise"><a href="https://open-meteo.com/">${T.wetterQuelle}</a> (<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>). ${T.wetterModell}</p>`;
}

// ---------------------------------------------------------------- Himmelskarte (laedt erst, wenn sie in Sicht kommt)
let sicht = false, katalog = null, kartenJahr = 0, kartenLauf = 0, kartenPaket = null;
function karteStellen() {
  const n = S.nacht, r = $('#w-zeit'), a = n.von, b = n.bis; $('#w-fluginfo').textContent = '';
  $('#w-gross').href = fremd('himmel', {}); $('#w-heute').href = fremd('heute', { datum: S.datum });
  r.min = Math.ceil(a / (10 * MIN)); r.max = Math.floor(b / (10 * MIN));
  const jetzt = Date.now(), start = jetzt > a && jetzt < b && astro.azalt('SONNE', jetzt, S.ort)[1] < -6 ? jetzt : (n.nautisch[0] || n.buergerlich[0] || [n.tief])[0] + (n.nautisch.length ? 30 * MIN : 0);
  r.value = Math.round(start / (10 * MIN)); zeitText();
  if (sicht) karteZeichnen();
}
function zeitText(genau) { const t = genau || $('#w-zeit').value * 10 * MIN; $('#w-zeittext').textContent = `${uhr(t)}${KOMMA}${f('tag', t)} (${versatz(S.ort.tz, t)})`; $('#w-zeit').setAttribute('aria-valuetext', $('#w-zeittext').textContent); $('#w-gross').href = fremd('himmel', { t: wand(t), ansicht: 'ganzhimmel' }); return t; }
async function karteZeichnen(genau) {
  const nr = ++kartenLauf, j = +S.datum.slice(0, 4), zeit = () => genau || $('#w-zeit').value * 10 * MIN;
  try {
    if (!S.karte || kartenJahr !== j) {
      katalog ||= await hol('sternkatalog.json');
      const [bd, paket] = await Promise.all([hol(`himmel/bahnen_${j}.json`), L === 'de' || L === 'en' ? null : (kartenPaket ||= hol(`welt/himmel_${L}.json?v=${CFG.kartenV}`).catch(() => { kartenPaket = null; return {}; }))]);
      if (nr !== kartenLauf) return;
      if (paket) HimmelAnsicht.sprachpaket(L, paket);
      const alt = $('#w-karte'), svg = alt.cloneNode(false); alt.replaceWith(svg);   // frische Ansicht je Jahr
      const d = HimmelAnsicht.datenAus(katalog, bd); d._bahnenUrl = `${W}himmel/bahnen_${j}.json`;
      S.karte = new HimmelAnsicht(svg, d, { ort: { ...S.ort, name: S.ort.name || koord(S.ort) }, zeit: zeit(), ansicht: 'ganzhimmel', sprache: L });
      S.karte.optionen.deepsky = false; S.karte.zusatz = bahnZeichnen;
      kartenJahr = j; $('#w-klaedt').hidden = true; svg.style.visibility = '';
    }
    S.karte.optionen.namen = !S.ueberflug;                 // Flugbahn: Zeitmarken haben Vorrang vor Sternnamen
    S.karte.setzeOrt({ ...S.ort, name: S.ort.name || koord(S.ort) }); S.karte.setzeZeit(zeit());
  } catch (e) { if (nr !== kartenLauf) return; console.error(e); $('#w-klaedt').hidden = false; $('#w-klaedt').textContent = T.karteFehler; }
}

/** Ueberflug in der Himmelskarte: Bahn, Pfeil, Beginn, hoechster Punkt und Ende mit Ortszeit */
function flugbahn(x) {
  const s = S.sats.find(q => q.name === x.name), B = sat.beobachter(S.ort), w = [];
  for (let t = x.beginn.t; t <= x.ende.t + 1; t += Math.max(4000, (x.ende.t - x.beginn.t) / 40)) { const p = sat.ort(s.rec, t, B); if (p) w.push([p.az, p.alt]); }
  S.ueberflug = { x, w }; $('#w-zeit').value = Math.round(x.max.t / (10 * MIN)); zeitText(x.max.t); sicht = true;
  $('#w-fluginfo').textContent = `${x.name}: ${uhr(x.beginn.t)} ${richtungLang(x.beginn.az)} → ${uhr(x.max.t)} ${zahl(x.max.alt)}° ${richtungLang(x.max.az)} → ${uhr(x.ende.t)} ${richtungLang(x.ende.az)} (${versatz(S.ort.tz, x.max.t)})`;
  karteZeichnen(x.max.t); $('#himmel').scrollIntoView({ behavior: globus.ruhig ? 'auto' : 'smooth' });
}
function bahnZeichnen(h, g) {
  g.replaceChildren(); const f = S.ueberflug; if (!f) return;
  const e = (n, a, t) => { const q = document.createElementNS('http://www.w3.org/2000/svg', n); for (const k in a) q.setAttribute(k, a[k]); if (t) q.textContent = t; g.append(q); return q; };
  const p = f.w.map(([az, alt]) => h.punkt(az, alt)).filter(Boolean); if (p.length < 2) return;
  const d = 'M' + p.map(q => q.map(v => v.toFixed(1)).join(' ')).join('L'); e('path', { d, fill: 'none', stroke: '#0a1029', 'stroke-width': 7, 'stroke-linecap': 'round' }); e('path', { d, fill: 'none', stroke: '#ffd36e', 'stroke-width': 3.5, 'stroke-linecap': 'round' });
  const z = p[p.length - 1], v = p[p.length - 2], w = Math.atan2(z[1] - v[1], z[0] - v[0]), sp = a => `${(z[0] + 13 * Math.cos(w + a)).toFixed(1)},${(z[1] + 13 * Math.sin(w + a)).toFixed(1)}`;
  e('polygon', { points: `${sp(0)} ${sp(2.3)} ${sp(-2.3)}`, fill: '#ffd36e' });
  for (const [q, t, dy] of [[f.x.beginn, uhr(f.x.beginn.t), 16], [f.x.max, `${f.x.name} ${uhr(f.x.max.t)}`, -10], [f.x.ende, uhr(f.x.ende.t), 24]]) { const k = h.punkt(q.az, q.alt); if (!k) continue; e('circle', { cx: k[0], cy: k[1], r: 4, fill: '#fff' }); e('text', { x: k[0], y: k[1] + dy, 'text-anchor': 'middle', fill: '#ffe9b8', stroke: '#0a1029', 'stroke-width': 4, 'paint-order': 'stroke', 'font-size': 14, 'font-weight': 700 }, t); }
}

// ---------------------------------------------------------------- Ebenen des Globus
const EB = [['bild', 'e_bild'], ['netz', 'e_netz'], ['grenzen', 'e_grenzen'], ['nacht', 'e_nacht'], ['zonen', 'e_zonen'], ['iss', 'e_iss'], ['polar', 'e_polar']];
function zoneWaehlen() {
  if (S.ort) $('#w-zonehier').textContent = setze(T.zoneHier, { z: /^Etc|^UTC/.test(S.ort.tz) ? '–' : S.ort.tz.replace(/_/g, ' '), v: versatz(S.ort.tz) });
  if (!globus.zonen || !S.ort) return;
  const v = versatz(S.ort.tz); globus.zonen.wahl = { type: 'GeometryCollection', geometries: globus.zonen.gebiete.filter(g => versatz(g.tz) === v).map(g => g.geo.geometry) }; globus.neu();
}
async function ebeneLaden(k) {
  if (k === 'grenzen' && !globus.grenzen) { const g = await grenzen(DATEN, L).catch(() => null); if (g) { globus.grenzen = g.linien; globus.laender = g.laender; } }
  if (k === 'zonen' && !globus.zonen) { globus.zonen = await zeitzonen(DATEN, versatz).catch(() => null); zoneWaehlen(); }
  if (k === 'polar') {
    if (!S.sw) { $('#w-sw').hidden = false; $('#w-sw').textContent = T.rechnet; }
    const [w, o] = await Promise.allSettled([sonnenwind(W), polarlicht()]);
    if (o.value) globus.polar = o.value.feld;
    S.sw = { w, o, zeit: Date.now() }; swZeigen();
  }
  globus.neu();
}
function swZeigen() {
  if (!S.sw || !globus.e.polar || !S.ort) return;
  const p = $('#w-sw'), { w, o } = S.sw, std = t => `${f('tag', t)} ${uhr(t)} ${versatz(S.ort.tz, t)}`; p.hidden = false;
    p.innerHTML = (w.value ? `<b>${setze(T.sw, { v: zahl(w.value.v), b: zahl(w.value.bz, 1), k: w.value.kp === null ? '–' : zahl(w.value.kp, 1), z: std(w.value.t) })}</b>` : T.swFehler) + '<br>' + (o.value ? setze(T.swErkl, { z: setze(T.swVorh, { z: std(o.value.t) }) }) : T.swFehler) + `<br><small>${T.swQuelle}</small>`;
}
function ebenenEinrichten() {
  const box = $('#w-ebenen');
  try { const m = JSON.parse(sessionStorage.getItem('yits-ebenen')) || {}; for (const [k] of EB) if (typeof m[k] === 'boolean') globus.ebene(k, m[k]); } catch { /* ohne Speicher */ }      // Ebenen bleiben beim Sprachwechsel an
  box.innerHTML = EB.map(([k, t]) => `<label><input type="checkbox" data-e="${k}"${globus.e[k] ? ' checked' : ''}><span>${T[t]}</span></label>`).join('');
  const zeig = () => { $('#w-zonenerkl').hidden = $('#w-zonehier').hidden = !globus.e.zonen; $('#w-iss').hidden = !globus.e.iss; if (!globus.e.polar) $('#w-sw').hidden = true; };
  box.onchange = e => { const k = e.target.dataset.e; globus.ebene(k, e.target.checked); if (e.target.checked) ebeneLaden(k); zeig(); try { sessionStorage.setItem('yits-ebenen', JSON.stringify(globus.e)); } catch { /* ohne Speicher */ } };
  zeig(); ebeneLaden('grenzen'); for (const k of ['zonen', 'polar']) if (globus.e[k]) ebeneLaden(k);
}

// ---------------------------------------------------------------- Start
async function start() {
  const H = window.HimmelAnsicht; H.zonenUrl = W + 'himmel/zonenpunkte.json'; astro.setzeHimmel(H);
  globus = new Globus($('#w-globus'), { bild: $('#w-bild'), basis: W + 'welt/karte/', hs: T.hs, rtl: L === 'ar', beiPunkt: (a, b) => nimmPunkt(a, b), beiNah: listeLaden,
    beiStadt: s => waehle(s.o ? stadt(s.o) : { ...S.liste.ort(s.nr), zonenArt: '' }, { vonHand: true }) });
  globus.komma = zahl(1.5, 1).includes(',');
  spracheEinrichten(); ebenenEinrichten(); jahrEinrichten();
  hol('land110.json').then(d => globus.setzeLand(d));
  $('#w-plus').onclick = () => globus.zoome(1.5); $('#w-minus').onclick = () => globus.zoome(1 / 1.5);
  $('#w-zumort').onclick = () => S.ort && globus.fliege(S.ort.lon, S.ort.lat, Math.max(globus.zoom, 5)); $('#w-erde').onclick = () => globus.fliege(...globus.mitte(), 1);
  const j = new Date().getUTCFullYear(), q = new URLSearchParams(location.search), nq = q.get('nacht');
  const datum = nq && /^\d{4}-\d\d-\d\d$/.test(nq) && isFinite(Date.parse(nq)) && +nq.slice(0, 4) >= jahre.min && +nq.slice(0, 4) <= jahre.max ? nq : null;
  const [o0, w] = await Promise.all([hol('himmel/orte.json'), hol('himmel/weltorte.json'), jahrLaden(j), datum && jahrLaden(+datum.slice(0, 4)),
    hol('sat/bahnen.json').then(d => { S.bahn = d; }).catch(() => {})]);
  S.orte = H.orteZusammen(o0, w).orte; S.bereit = true;
  globus.staedte = S.orte.map(o => ({ o, lon: o.lon, lat: o.lat, name: ortsname(o), rang: GROSS.includes(o.id) ? 0 : o.gruppe === 'de' ? 5 : o.gruppe === 'stw' ? 6 : 2 }));
  sucheEinrichten();
  $('#w-datum').onchange = e => datumSetzen(e.target.value);
  $('#w-vor').onclick = () => datumSetzen(verschiebe(S.datum, 1)); $('#w-zurueck').onclick = () => datumSetzen(verschiebe(S.datum, -1));
  $('#w-heutek').onclick = () => datumSetzen(astro.abendDatum(Date.now(), S.ort));
  $('#w-zeit').addEventListener('input', () => { S.ueberflug = null; $('#w-fluginfo').textContent = ''; zeitText(); if (S.karte) karteZeichnen(); });
  const g = gemerkt(), opt = { datum, still: true, zoom: location.hash === '#ort' ? 5 : 1.6 };
  S.datumFest = !!datum;
  // Ort aus der Adresse (auch beim Zurueckblaettern)
  const ausAdresse = async (q, opt) => {
    const lat = parseFloat(q.get('lat')), lon = parseFloat(q.get('lon')), id = q.get('ort'), st = id && S.orte.find(o => o.id === id.toLowerCase());
    if (st) { waehle(stadt(st), opt); return true; }
    if (!isFinite(lat) || !isFinite(lon)) return false;
    const nr = S.wahl, o = await punkt(lat, lon, q.get('tz'), (q.get('name') || '').slice(0, 60), parseFloat(q.get('h'))), a = Y.lies();
    if (a && Math.abs(a.lat - lat) < .01 && Math.abs(a.lon - lon) < .01) o.land = a.land;
    if (nr === S.wahl) waehle(o, opt);
    return true;
  };
  const ausVerlauf = () => { const q = new URLSearchParams(location.search), d = q.get('nacht'); S.datumFest = !!d; $('#w-toast').hidden = true; ausAdresse(q, { still: true, datum: /^\d{4}-\d\d-\d\d$/.test(d || '') ? d : null }).then(ok => { if (ok) melden(S.ort, null, T.wieder); }); };
  addEventListener('popstate', () => { if ((location.hash && !location.search) || (S.ort && location.search === adresse())) return; ausVerlauf(); });
  addEventListener('pageshow', e => { if (!e.persisted) return; Y.setzeSprache({ ...Y.sprache(), akt: L, gewechselt: false }); $('#w-sprachfolge').checked = !Y.sprache().fest; if (location.search) ausVerlauf(); });      // Seite aus dem Browserspeicher: Ort aus der Adresse gilt wieder ueberall
  document.addEventListener('click', e => document.querySelectorAll('.w-menue[open]').forEach(m => { if (!m.contains(e.target)) m.open = false; }));
  const y = Y.lies(), yst = y && y.id && S.orte.find(o => o.id === y.id);
  if (await ausAdresse(q, opt)) { /* Ort aus dem Link */ }
  else if (yst) waehle(stadt(yst), { ...opt, still: false });
  else if (y) waehle({ zonenArt: '', id: '', ...y }, { ...opt, still: false });
  else if (g) waehle(g.ort, opt);
  else {
    const z = Intl.DateTimeFormat().resolvedOptions().timeZone, k = z && kanon(z), l = S.orte.filter(o => k && kanon(o.tz) === k && o.gruppe !== 'stw');
    const o = l.find(x => x.id === 'kiel') || l.find(x => GROSS.includes(x.id)) || l[0] || S.orte.find(x => x.id === { de: 'kiel', en: 'london', es: 'madrid', fr: 'paris', pt: 'sao-paulo', ru: 'moskau', zh: 'peking', ja: 'tokio', hi: 'neu-delhi', ar: 'kairo' }[L]);
    waehle(stadt(o), { ...opt, vermutet: true });
  }
  if (!location.search) history.replaceState(null, '', adresse() + location.hash);
  if (location.hash === '#ort') { const h = $('#ort'); if (h) h.focus({ preventScroll: true }); }
  issStellen(); setInterval(() => { if (document.hidden) return; issStellen(); uhrStellen(); if (globus.e.polar && S.sw && Date.now() - S.sw.zeit > 10 * MIN) { S.sw.zeit = Date.now(); ebeneLaden('polar'); } }, 5000);
  new IntersectionObserver((e, b) => { if (e.some(x => x.isIntersecting)) { b.disconnect(); sicht = true; if (S.nacht) karteZeichnen(); } }, { rootMargin: '300px' }).observe($('#w-karte-box'));
}
start().catch(e => { console.error(e); $('#w-meldung').textContent = String(e.message || e); });
