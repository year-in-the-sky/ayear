// Weltseite: Globus, Ortswahl und alles, was fuer den gewaehlten Ort gerechnet wird. Texte und Ortsnamen der Sprache stehen in window.WELT (make_welt.py).
import * as astro from './astro.js';
import * as sat from './satelliten.js';
import * as wetter from './wetter.js';
import { Globus } from './globus.js';
import { GROSS, name } from './orte.js';

const CFG = window.WELT, L = CFG.sprache, T = CFG.texte, W = CFG.wurzel, EN = L === 'de' ? '' : 'en/';
const { MIN, STD, TAG } = astro, NB = '\u00a0', $ = s => document.querySelector(s);
const ortsname = o => name(o, L, CFG.namen);
const LISTE = { ar: '، ', zh: '、', ja: '、' }[L] || ', ', KOMMA = L === 'zh' ? '，' : LISTE, PUNKT = { zh: '。', ja: '。', hi: '। ' }[L] || '. ';
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const setze = (s, w) => s.replace(/\{(\w+)\}/g, (_, k) => w[k]);
const hol = u => fetch(W + u).then(r => r.ok ? r.json() : Promise.reject(new Error(u + ' ' + r.status)));
const zahl = (x, n = 0) => new Intl.NumberFormat(T.locale, { minimumFractionDigits: n, maximumFractionDigits: n }).format(Math.abs(x) < .5 / 10 ** n ? 0 : x).replace(/^[\u200e\u200f\u061c]?-/, L === 'ar' ? '\u200e−' : '−');
const GEMERKT = 'yits-welt-ort', HEL_SAT = 2.5;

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
const spanne = ([a, b]) => `${uhr(a)}–${uhr(b)}`;
const spannen = iv => iv.map(spanne).join(LISTE);
const dauer = ms => { const m = Math.round(ms / MIN); return setze(T.std, { h: Math.floor(m / 60), m: String(m % 60).padStart(2, '0') }).replace(/ /g, NB); };
const richtung = az => T.kurz[Math.round(az / 22.5) % 16], richtungLang = az => T.richtungen[Math.round(az / 22.5) % 16];
const koord = o => `${zahl(Math.abs(o.lat), 2)}°${NB}${T.hs[o.lat < 0 ? 1 : 0]}${KOMMA}${zahl(Math.abs(o.lon), 2)}°${NB}${T.hs[o.lon < 0 ? 3 : 2]}`;
const abstand = (a, b) => { const r = Math.PI / 180, c = Math.sin(a.lat * r) * Math.sin(b.lat * r) + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.cos((a.lon - b.lon) * r); return Math.acos(Math.max(-1, Math.min(1, c))) * 6371; };
function naechste(p) { let best = null; for (const o of S.orte) { const km = abstand(p, o); if (!best || km < best.km) best = { o, km }; } return best; }

// ---------------------------------------------------------------- Ort
const stadt = o => ({ id: o.id, name: ortsname(o), lat: o.lat, lon: o.lon, h: o.hoehe || 0, tz: o.tz });
const zoneGueltig = z => { try { new Intl.DateTimeFormat('en', { timeZone: z }); return true; } catch (e) { return false; } };
const kanon = z => new Intl.DateTimeFormat('en', { timeZone: z }).resolvedOptions().timeZone;
async function punkt(lat, lon, tz, name, h) {
  lat = Math.max(-90, Math.min(90, lat)); lon = ((lon + 180) % 360 + 360) % 360 - 180;
  const o = { id: '', name: name || '', lat, lon, h: h || 0, tz: 'UTC', zonenArt: '' };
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
  S.ort = o; S.vermutet = !!opt.vermutet; S.lauf++; S.wahl++;
  S.datum = opt.datum || (S.datumFest && S.datum) || astro.abendDatum(Date.now(), o);
  globus.wahl = { p: [o.lon, o.lat], name: o.name || koord(o) };
  if (opt.fliege !== false) globus.fliege(o.lon, o.lat, opt.zoom); else globus.neu();
  if (!opt.still) history.replaceState(null, '', adresse());
  ortZeigen(); alles();
}
const nimmPunkt = async (lat, lon) => { if (!S.bereit) return; const nr = ++S.wahl; const o = await punkt(lat, lon); if (nr === S.wahl) waehle(o); };
function gemerkt() {
  try { const g = JSON.parse(localStorage.getItem(GEMERKT)); if (!g || !(Date.now() < g.bis) || !g.ort) return null;
    const o = g.ort, st = S.orte.find(x => x.id === o.id);
    if (st) return { ort: stadt(st) };
    if (!(Math.abs(o.lat) <= 90 && Math.abs(o.lon) <= 180) || typeof o.tz !== 'string' || !zoneGueltig(o.tz)) return null;
    return { ort: { id: '', name: typeof o.name === 'string' ? o.name.slice(0, 60) : '', lat: +o.lat, lon: +o.lon, h: +o.h || 0, tz: o.tz, zonenArt: '' } }; } catch (e) { return null; }
}
function ortZeigen() {
  const o = S.ort, n = !o.id && naechste(o), zonen = Intl.supportedValuesOf ? Intl.supportedValuesOf('timeZone') : [], g = gemerkt();
  if (!zonen.includes('UTC')) zonen.push('UTC');
  if (!zonen.includes(o.tz)) zonen.push(o.tz);
  $('#w-ort').innerHTML = `<h2>${esc(o.name || T.punkt)}</h2>
    <p class="w-koord">${koord(o)}${n ? `<br>${esc(setze(T.naehe, { km: zahl(n.km), ort: ortsname(n.o) }))}` : ''}</p>
    <p class="w-uhr"><span>${T.ortszeit}</span> <b id="w-uhr"></b></p>
    ${S.vermutet ? `<p class="w-vermutet">${T.vermutet}</p>` : ''}
    ${o.id ? '' : `<label class="w-zone">${T.zone}<select id="w-zone">${zonen.map(z => `<option${z === o.tz ? ' selected' : ''}>${esc(z)}</option>`).join('')}</select></label>${o.zonenArt ? `<p class="leise">${{ see: T.zoneSee, pol: T.zonePol, fehler: T.zoneFehler }[o.zonenArt] || T.zoneVorschlag}</p>` : ''}`}
    <p class="w-knoepfe"><button type="button" id="w-teilen">${T.teilen}</button><button type="button" id="w-merken">${g ? T.vergessen : T.merken}</button></p>
    <p class="leise" id="w-merkinfo" role="status"></p><dl class="w-kurz" id="w-kurz"></dl>`;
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
function uhrStellen() { const u = $('#w-uhr'); if (u) u.textContent = `${uhr(Date.now())}${KOMMA}${f('tag', Date.now())}`; }

// ---------------------------------------------------------------- Suche
const norm = s => String(s).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/ß/g, 'ss').replace(/[^\p{L}\p{M}\p{N}]+/gu, ' ').trim();
function sucheEinrichten() {
  const e = $('#w-suche'), l = $('#w-treffer'); let tr = [], akt = -1;
  const land = (() => { try { const d = new Intl.DisplayNames([T.locale], { type: 'region' }); return c => c ? d.of(c) : ''; } catch (x) { return c => c || ''; } })();
  const zu = () => { l.hidden = true; e.setAttribute('aria-expanded', 'false'); e.removeAttribute('aria-activedescendant'); akt = -1; };
  const nimm = i => { const t = tr[i]; if (!t) return; zu(); e.value = ''; e.blur(); if (t.o) waehle(stadt(t.o), { zoom: Math.max(globus.zoom, 2.2) }); else nimmPunkt(t.lat, t.lon); };
  const male = () => { [...l.children].forEach((x, i) => x.setAttribute('aria-selected', i === akt)); if (akt >= 0) { e.setAttribute('aria-activedescendant', 'w-t' + akt); l.children[akt].scrollIntoView({ block: 'nearest' }); } };
  e.addEventListener('input', () => {
    const q = norm(e.value), k = /^\s*(-?\d{1,2}(?:[.,]\d+)?)\s*°?\s*[;,\s]\s*(-?\d{1,3}(?:[.,]\d+)?)\s*°?\s*$/.exec(e.value.replace(/−/g, '-'));
    akt = -1; e.removeAttribute('aria-activedescendant');
    if (k) { const lat = +k[1].replace(',', '.'), lon = +k[2].replace(',', '.'); tr = Math.abs(lat) <= 90 && Math.abs(lon) <= 360 ? [{ lat, lon }] : []; }
    else if (!q) return zu();
    else tr = S.orte.map(o => { const n = [ortsname(o), o.name_en, o.name_de].map(norm), p = Math.min(...n.map(x => x.startsWith(q) ? 0 : (' ' + x).includes(' ' + q) ? 1 : 9)); return { o, p: p < 9 ? p : norm(land(o.land)).startsWith(q) ? 2 : 9 }; })
      .filter(x => x.p < 9).sort((a, b) => a.p - b.p || (GROSS.includes(b.o.id) - GROSS.includes(a.o.id)) || ortsname(a.o).localeCompare(ortsname(b.o))).slice(0, 8);
    l.innerHTML = tr.length ? tr.map((t, i) => `<li role="option" id="w-t${i}" aria-selected="false">${t.o ? `<b>${esc(ortsname(t.o))}</b> <span>${esc(land(t.o.land))}</span>` : esc(koord(t))}</li>`).join('') : `<li class="leer">${esc(T.nichts)}</li>`;
    l.hidden = false; e.setAttribute('aria-expanded', 'true');
  });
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
  try { await jahrLaden(+S.datum.slice(0, 4)); } catch (e) {
    if (nr !== S.lauf) return;
    $('#w-nachtkopf').textContent = S.datum; $('#w-sat').innerHTML = ''; $('#w-kurz').innerHTML = '';
    $('#w-nacht').innerHTML = `<p>${T.nachtFehler}</p><p><button type="button" id="w-nnoch">${T.nochmal}</button></p>`;
    $('#w-nnoch').onclick = alles; return;
  }
  if (nr !== S.lauf) return;
  S.nacht = astro.nacht(S.datum, S.ort);
  kurz(); nachtZeigen(); wetterZeigen(); karteStellen(); satZeigen();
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
  const plz = da.map(p => zeile(T[p.name], `${setze(T.plText, { z: spannen(p.fenster), t: uhr(p.best.t), h: zahl(p.best.alt), r: richtungLang(p.best.az) })}${p.mag != null ? ` <small>${zahl(p.mag, 1)}${NB}${T.mag}${p.schwach ? KOMMA + (p.name === 'URANUS' ? T.fernglas : T.teleskop) : ''}</small>` : ''}`,
    leiste(n, grund + st(p.fenster, 'p') + `<u style="left:${pz(p.best.t)}%"></u>` + jz), p.schwach ? 'schwach' : ''));
  const tag2 = Date.parse(verschiebe(S.datum, 1)) + TAG / 2, ft = new Intl.DateTimeFormat(T.locale, { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'long' }), fj = new Intl.DateTimeFormat(T.locale, { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' });
  $('#w-nachtkopf').textContent = setze(T.nachtVom, { a: ft.format(Date.parse(S.datum) + TAG / 2), b: fj.format(tag2) });
  $('#w-datum').value = S.datum;
  $('#w-nacht').innerHTML = `${satz ? `<p class="hinweis">${satz}</p>` : ''}
    <ul class="w-zeilen"><li class="achse"><b></b><span></span><div class="w-achse" aria-hidden="true">${achse}</div></li>
    ${zeile(T.sonne, sonne.join(PUNKT) || '–', leiste(n, grund + jz))}${zeile(T.mond, mondT, leiste(n, grund + st(n.mond, 'm') + jz))}</ul>
    <h3>${T.planeten}</h3>${n.art === 'polartag' || n.art === 'hell' ? '' : da.some(p => !p.schwach) ? '' : `<p>${T.keinePlaneten}</p>`}
    <ul class="w-zeilen">${plz.join('')}</ul>${weg.length ? `<p class="leise">${weg.map(p => T[p.name]).join(LISTE)}: ${T.plNicht}${PUNKT.trim()}</p>` : ''}
    <p class="w-legende" aria-hidden="true"><span><i class="t"></i>${T.l_tag}</span><span><i class="d2"></i>${T.l_daemmerung}</span><span><i class="d4"></i>${T.l_dunkel}</span><span><i class="mo"></i>${T.l_mond}</span><span><i class="pl"></i>${T.l_planet}</span><span><i class="b"></i>${T.l_best}</span>${jz ? `<span><i class="j"></i>${T.l_jetzt}</span>` : ''}</p>`;
}

/** Kurzfassung neben dem Globus; hell = hellster Ueberflug (undefined: noch nicht gerechnet) */
function kurz(hell) {
  const n = S.nacht, dk = n.astronomisch, pl = astro.planeten(n).filter(p => p.sichtbar && !p.schwach).map(p => T[p.name]), k = $('#w-kurz');
  if (!k) return;
  const z = (a, b, c) => `<div><dt>${a}</dt><dd><a href="#${c}">${b}</a></dd></div>`;
  k.innerHTML = z(T.k_dunkel, dk.length ? `${spannen(dk)}` : T.k_keine, 'nacht') + z(T.k_planeten, pl.join(LISTE) || T.k_keine, 'nacht')
    + (hell === undefined ? '' : z(T.k_iss, hell ? `${esc(hell.name)} ${uhr(hell.max.t)}${KOMMA}${zahl(hell.max.alt)}° ${richtung(hell.max.az)}` : T.k_keine, 'sat'));
}

// ---------------------------------------------------------------- Satelliten
async function satZeigen() {
  const box = $('#w-sat'), nr = S.lauf, n = S.nacht, jetzt = Date.now();
  if (!S.bahn) { box.innerHTML = `<p>${T.satFehler}</p>`; return; }
  if (!S.sats) S.sats = sat.lade(S.bahn, jetzt);
  S.sats = S.sats.filter(s => (jetzt - s.epoche) / TAG <= sat.MAX_ALTER_TAGE);
  box.setAttribute('aria-busy', 'true');
  if (!S.sats.length) { box.removeAttribute('aria-busy'); box.innerHTML = `<p>${T.satFehler}</p>`; return; }
  const neu = Math.max(...S.sats.map(s => s.epoche)), ende = neu + 6 * TAG;
  if (n.b < jetzt) { box.removeAttribute('aria-busy'); box.innerHTML = `<p>${T.satVorbei}</p>`; return; }
  if (n.a > ende) { box.removeAttribute('aria-busy'); box.innerHTML = `<p>${setze(T.satFern, { d: f('tag', ende) })}</p>`; return; }
  const e = await sat.nachtUeberfluege(S.sats, n, () => nr !== S.lauf);
  if (!e || nr !== S.lauf) return;
  box.removeAttribute('aria-busy');
  kurz(e.filter(x => x.ende.t > jetzt && x.mag <= HEL_SAT).sort((a, b) => a.mag - b.mag)[0] || null);
  // Standard: was noch kommt und hell ist, hoechstens die acht hellsten; auf Knopfdruck alle
  const hell = e.filter(x => x.mag <= HEL_SAT && x.ende.t > jetzt).sort((a, b) => a.mag - b.mag).slice(0, 8).sort((a, b) => a.beginn.t - b.beginn.t), liste = S.alleSat ? e : hell;
  const pkt = p => setze(T.satHoch, { h: zahl(p.alt), r: richtung(p.az) }).replace(' ', NB);
  const zeile = x => { const vorbei = x.ende.t < jetzt; return `<tr${vorbei ? ' class="vorbei"' : ''}><td><b>${uhr(x.beginn.t)}</b><small>${uhr(x.ende.t)}</small></td><td><b>${esc(x.name)}</b><span class="weg">${setze(T.satWeg, { a: pkt(x.beginn), m: pkt(x.max), e: pkt(x.ende) })}</span>${x.schatten ? `<small>${x.schatten === 'ein' ? T.satEin : T.satAus}</small>` : ''}${vorbei ? `<small>${T.satVorbeiZeile}</small>` : ''}</td>
    <td class="mag">${zahl(x.mag, 1)}${NB}${T.mag}</td><td><a href="${esc(fremd('himmel', { t: wand(x.max.t), az: Math.round(x.max.az), alt: Math.round(Math.min(60, x.max.alt)), ansicht: 'horizont' }))}" aria-label="${esc(T.karte + ' ' + x.name + ' ' + uhr(x.max.t))}">${T.karte}</a></td></tr>`; };
  const spa = Math.max(...liste.map(x => x.spanne), 0.5), aelteste = Math.min(neu, ...liste.map(x => x.epoche)), alter = (jetzt - aelteste) / TAG;
  box.innerHTML = `${alter > sat.WARN_ALTER_TAGE ? `<p class="hinweis">${setze(T.satAlt, { n: zahl(alter) })}</p>` : ''}
    ${liste.length ? `<table class="w-sat"><thead><tr><th scope="col">${T.satK1}</th><th scope="col">${T.satK2}</th><th scope="col">${T.satK3}</th><th></th></tr></thead><tbody>${liste.map(zeile).join('')}</tbody></table>` : `<p>${n.buergerlich.length ? (e.length ? T.satNichts : T.satLeer) : T.satLeer}</p>`}
    ${e.length > hell.length ? `<p><button type="button" id="w-alle">${S.alleSat ? T.satWeniger : setze(T.satAlle, { n: e.length })}</button></p>` : ''}
    <p class="leise">${setze(T.satLeicht, { s: zahl(spa, 1) })} ${setze(T.satStand, { z: f('stand', aelteste) })}</p>`;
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
  if (!S.wetterOk) {
    if ($('#w-wladen')) return;
    box.innerHTML = `<p>${T.wetterFrage}</p><p><button type="button" class="haupt" id="w-wladen">${T.wetterLaden}</button></p>`;
    $('#w-wladen').onclick = () => { S.wetterOk = true; wetterZeigen(); };
    return;
  }
  box.innerHTML = `<p role="status">${T.wetterLaedt}</p>`;
  let d;
  try { d = await wetter.abruf(S.ort); } catch (e) {
    if (nr !== S.lauf) return;
    box.innerHTML = `<p>${T.wetterFehler}</p><p><button type="button" id="w-wnoch">${T.nochmal}</button></p>`; $('#w-wnoch').onclick = wetterZeigen; return;
  }
  if (nr !== S.lauf) return;
  const N = wetter.rechne(d, S.ort, Date.now()), sym = { gruen: '✓', gelb: '~', rot: '×' };
  const std = ms => uhr(ms), noten = x => x === null ? '–' : `${x}/5`;
  const karte = n => {
    const fen = n.stunden.filter(s => s.fenster), kopf = `<h3>${f('tag', n.a + 6 * STD)}</h3>`;
    if (!fen.length) return `<div class="w-wn">${kopf}<p>${T.wetterHell}</p></div>`;
    const wolkenlos = n.von && n.art !== 'ganz' && fen.every(s => s.himmel === 'klar');     // nur die Durchsicht schwankt
    const satz = setze(wolkenlos ? T.w_wolkenlos : T['w_' + n.art], { a: n.von ? std(n.von) : '', b: n.bis ? std(n.bis) : '' }) + (n.zusatz ? KOMMA + T['z_' + n.zusatz] : '');
    return `<div class="w-wn">${kopf}<p class="ampel ${n.ampel}"><span class="punkt" aria-hidden="true">${sym[n.ampel]}</span>${T[n.ampel]}</p><p class="satz">${satz}${n.unsicher ? ` <small>(${T.unsicher})</small>` : ''}</p>
      <div class="w-wolken" role="img" aria-label="${esc(T.wolken + ': ' + fen.map(s => `${uhr(s.t)} ${s.b === null ? '–' : zahl(s.b) + ' %'}`).join(LISTE))}">${fen.map(s => `<i class="${s.himmel || 'leer'}" title="${uhr(s.t)}: ${s.b === null ? '–' : zahl(s.b) + NB + '%'}"></i>`).join('')}</div>
      <p class="w-von"><span>${uhr(fen[0].t)}</span><span>${uhr(fen[fen.length - 1].t + STD)}</span></p>
      <p class="leise">${T.seeing} ${noten(n.seeing)} · ${T.transparenz} ${noten(n.transparenz)}</p></div>`;
  };
  box.innerHTML = `<div class="w-wetter">${N.map(karte).join('')}</div>
    <p class="w-legende" aria-hidden="true"><span><i class="klar"></i>${T.klar}</span><span><i class="teils"></i>${T.teils}</span><span><i class="zu"></i>${T.zu}</span></p>
    <p class="leise"><a href="https://open-meteo.com/">${T.wetterQuelle}</a> (<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>). ${T.wetterModell}</p>`;
}

// ---------------------------------------------------------------- Himmelskarte (laedt erst, wenn sie in Sicht kommt)
let sicht = false, katalog = null, kartenJahr = 0, kartenLauf = 0;
function karteStellen() {
  const n = S.nacht, r = $('#w-zeit'), a = n.von, b = n.bis;
  $('#w-gross').href = fremd('himmel', {}); $('#w-heute').href = fremd('heute', { datum: S.datum });
  r.min = Math.ceil(a / (10 * MIN)); r.max = Math.floor(b / (10 * MIN));
  const jetzt = Date.now(), start = jetzt > a && jetzt < b && astro.azalt('SONNE', jetzt, S.ort)[1] < -6 ? jetzt : (n.nautisch[0] || n.buergerlich[0] || [n.tief])[0] + (n.nautisch.length ? 30 * MIN : 0);
  r.value = Math.round(start / (10 * MIN)); zeitText();
  if (sicht) karteZeichnen();
}
function zeitText() { const t = $('#w-zeit').value * 10 * MIN; $('#w-zeittext').textContent = `${uhr(t)}${KOMMA}${f('tag', t)}`; $('#w-zeit').setAttribute('aria-valuetext', $('#w-zeittext').textContent); $('#w-gross').href = fremd('himmel', { t: wand(t), ansicht: 'ganzhimmel' }); return t; }
async function karteZeichnen() {
  const nr = ++kartenLauf, j = +S.datum.slice(0, 4), zeit = () => $('#w-zeit').value * 10 * MIN;
  try {
    if (!S.karte || kartenJahr !== j) {
      katalog ||= await hol('sternkatalog.json');
      const bd = await hol(`himmel/bahnen_${j}.json`);
      if (nr !== kartenLauf) return;
      const alt = $('#w-karte'), svg = alt.cloneNode(false); alt.replaceWith(svg);   // frische Ansicht je Jahr
      const d = HimmelAnsicht.datenAus(katalog, bd); d._bahnenUrl = `${W}himmel/bahnen_${j}.json`;
      S.karte = new HimmelAnsicht(svg, d, { ort: { ...S.ort, name: S.ort.name || koord(S.ort) }, zeit: zeit(), ansicht: 'ganzhimmel', sprache: L === 'de' ? 'de' : 'en' });
      kartenJahr = j; $('#w-klaedt').hidden = true; svg.style.visibility = '';
    }
    S.karte.setzeOrt({ ...S.ort, name: S.ort.name || koord(S.ort) }); S.karte.setzeZeit(zeit());
  } catch (e) { if (nr !== kartenLauf) return; console.error(e); $('#w-klaedt').hidden = false; $('#w-klaedt').textContent = T.karteFehler; }
}

// ---------------------------------------------------------------- Start
async function start() {
  const H = window.HimmelAnsicht; H.zonenUrl = W + 'himmel/zonenpunkte.json'; astro.setzeHimmel(H);
  globus = new Globus($('#w-globus'), { beiStadt: s => waehle(stadt(s.o)), beiPunkt: nimmPunkt });
  hol('land110.json').then(d => globus.setzeLand(d));
  $('#w-plus').onclick = () => globus.zoome(1.5); $('#w-minus').onclick = () => globus.zoome(1 / 1.5);
  const j = new Date().getUTCFullYear(), q = new URLSearchParams(location.search), nq = q.get('nacht');
  const datum = nq && /^\d{4}-\d\d-\d\d$/.test(nq) && isFinite(Date.parse(nq)) && +nq.slice(0, 4) >= jahre.min && +nq.slice(0, 4) <= jahre.max ? nq : null;
  const [o0, w] = await Promise.all([hol('himmel/orte.json'), hol('himmel/weltorte.json'), jahrLaden(j), datum && jahrLaden(+datum.slice(0, 4)),
    hol('sat/bahnen.json').then(d => { S.bahn = d; }).catch(() => {})]);
  S.orte = H.orteZusammen(o0, w).orte; S.bereit = true;
  globus.staedte = S.orte.map(o => ({ o, lon: o.lon, lat: o.lat, name: ortsname(o), rang: GROSS.includes(o.id) ? 0 : o.gruppe === 'de' ? 5 : o.gruppe === 'stw' ? 4 : 2 }));
  sucheEinrichten();
  $('#w-datum').onchange = e => datumSetzen(e.target.value);
  $('#w-vor').onclick = () => datumSetzen(verschiebe(S.datum, 1)); $('#w-zurueck').onclick = () => datumSetzen(verschiebe(S.datum, -1));
  $('#w-heutek').onclick = () => datumSetzen(astro.abendDatum(Date.now(), S.ort));
  $('#w-zeit').addEventListener('input', () => { zeitText(); if (S.karte) karteZeichnen(); });
  // Sprachlinks behalten Ort und Nacht
  document.querySelectorAll('[data-sprache]').forEach(a => a.addEventListener('click', () => { a.href = a.href.split('?')[0] + adresse(); }));
  const lat = parseFloat(q.get('lat')), lon = parseFloat(q.get('lon')), id = q.get('ort'), g = gemerkt(), opt = { datum, still: true, zoom: 1.6 };
  S.datumFest = !!datum;
  const st = id && S.orte.find(o => o.id === id.toLowerCase());
  if (st) waehle(stadt(st), opt);
  else if (isFinite(lat) && isFinite(lon)) {
    const nr = S.wahl, o = await punkt(lat, lon, q.get('tz'), (q.get('name') || '').slice(0, 60), parseFloat(q.get('h')));
    if (nr === S.wahl) waehle(o, opt);
  }
  else if (g) waehle(g.ort, opt);
  else {
    const z = Intl.DateTimeFormat().resolvedOptions().timeZone, k = z && kanon(z), l = S.orte.filter(o => k && kanon(o.tz) === k && o.gruppe !== 'stw');
    const o = l.find(x => x.id === 'kiel') || l.find(x => GROSS.includes(x.id)) || l[0] || S.orte.find(x => x.id === { de: 'kiel', en: 'london', es: 'madrid', fr: 'paris', pt: 'sao-paulo', ru: 'moskau', zh: 'peking', ja: 'tokio', hi: 'neu-delhi', ar: 'kairo' }[L]);
    waehle(stadt(o), { ...opt, vermutet: true });
  }
  issStellen(); setInterval(() => { if (!document.hidden) { issStellen(); uhrStellen(); } }, 5000);
  new IntersectionObserver((e, b) => { if (e.some(x => x.isIntersecting)) { b.disconnect(); sicht = true; if (S.nacht) karteZeichnen(); } }, { rootMargin: '300px' }).observe($('#w-karte-box'));
}
start().catch(e => { console.error(e); $('#w-meldung').textContent = String(e.message || e); });
