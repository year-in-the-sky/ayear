// Himmelsjahr und heutige Nacht fuer einen beliebigen Ort. Eigenes Buendel (welt/jahr.js, window.YISJahr): die Weltseite laedt es fuer den
// Abschnitt #jahr, ort.js fuer Start- und Jahresseiten, sobald ein anderer Ort als Kiel gewaehlt ist. Braucht himmel/himmelansicht.js.
import * as A from 'astronomy-engine';
import * as astro from './astro.js';
import * as sat from './satelliten.js';
import * as wetter from './wetter.js';
import * as planetenjahr from './planetenjahr.js';
const { MIN, STD, TAG } = astro, NB = '\u00a0', D2R = Math.PI / 180;
// Kuerzel, Sonnenlaenge des Maximums (J2000), Radiant (Rektaszension, Deklination), Zenitstundenrate: IMO-Meteorstromkalender
const STROEME = [['QUA', 283.15, 230, 49, 80], ['LYR', 32.32, 271, 34, 18], ['ETA', 45.5, 338, -1, 50], ['SDA', 128, 340, -16, 25], ['PER', 140, 48, 58, 100], ['ORI', 208, 95, 16, 20], ['LEO', 235.27, 152, 22, 15], ['GEM', 262.2, 112, 33, 150], ['URS', 270.7, 217, 76, 10]];
const HELL = ['MERKUR', 'VENUS', 'MARS', 'JUPITER', 'SATURN'], KOERPER = { MARS: 'Mars', JUPITER: 'Jupiter', SATURN: 'Saturn', URANUS: 'Uranus', NEPTUN: 'Neptune', MERKUR: 'Mercury', VENUS: 'Venus' };
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])), setze = (s, w) => s.replace(/\{(\w+)\}/g, (_, k) => w[k]);
const trennung = (a, b) => Math.acos(Math.max(-1, Math.min(1, Math.sin(a[1] * D2R) * Math.sin(b[1] * D2R) + Math.cos(a[1] * D2R) * Math.cos(b[1] * D2R) * Math.cos((a[0] - b[0]) * D2R)))) / D2R;
A.SetDeltaTFunction(A.DeltaT_JplHorizons);         // das voreingestellte Polynom liegt 2027 gut 6 s zu hoch
/** Anteil der Sonnenscheibe, den der Mond zur Zeit t am Ort verdeckt */
function bedeckt(t, ob) {
  const z = new Date(t), s = A.Equator('Sun', z, ob, true, true), m = A.Equator('Moon', z, ob, true, true), R = Math.asin(695700 / (s.dist * A.KM_PER_AU)) / D2R, r = Math.asin(1737.4 / (m.dist * A.KM_PER_AU)) / D2R, d = trennung([s.ra * 15, s.dec], [m.ra * 15, m.dec]);
  if (d >= R + r) return 0; if (d <= Math.abs(R - r)) return Math.min(1, r * r / (R * R));
  const c = (a, b) => Math.acos((d * d + a * a - b * b) / (2 * d * a));
  return (r * r * c(r, R) + R * R * c(R, r) - .5 * Math.sqrt((-d + r + R) * (d + r - R) * (d - r + R) * (d + r + R))) / (Math.PI * R * R);
}
/** Abschnitt [a, b], in dem hoehe(t) ueber dem Horizont liegt (mit Strahlenbrechung), auf die Minute; dazu groesste Hoehe */
function sichtbar(a, b, hoehe) {
  let von = null, bis = null, h = -90;
  for (let t = a; ; t = Math.min(b, t + MIN)) { const x = hoehe(t); if (x > -.833) { von ??= t; bis = t; h = Math.max(h, x); } if (t >= b) break; }
  return von === null || bis - von < 10 * MIN || h < 1 ? null : { von, bis, auf: von > a, unter: bis < b };
}
const hol = u => fetch(u).then(r => r.ok ? r.json() : Promise.reject(new Error(u + ' ' + r.status)));
const pause = () => new Promise(r => setTimeout(r));

async function bereit(W, jahre) {
  astro.setzeHimmel(window.HimmelAnsicht);
  await Promise.all(jahre.map(j => astro.hatJahr(j) ? 0 : hol(`${W}himmel/bahnen_${j}.json`).then(d => astro.setzeBahnen(j, d))));
}
function formate(ort, T, L) {
  const D = o => { const d = new Intl.DateTimeFormat(T.locale, { timeZone: ort.tz, ...o }); return t => d.format(t); };
  const zahl = (x, n = 0) => new Intl.NumberFormat(T.locale, { minimumFractionDigits: n, maximumFractionDigits: n }).format(x);
  return { uhr: D({ hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }), tag: D({ weekday: 'short', day: 'numeric', month: 'short' }), kurz: D({ day: 'numeric', month: 'short' }), lang: D({ day: 'numeric', month: 'long', year: 'numeric' }), zahl,
    r: az => T.richtungen[Math.round(az / 22.5) % 16], liste: { ar: '، ', zh: '、', ja: '、' }[L] || ', ' };
}

/** Termine des Jahres am Ort: [{t, bis, art, name, text, rang}], nach Zeit; rang 1 = Hoehepunkt */
async function termine(J, ort, T, F) {
  const aus = [], ob = new A.Observer(ort.lat, ort.lon, ort.h || 0), a = A.MakeTime(new Date(Date.UTC(J, 0, 1))), ende = Date.UTC(J + 1, 0, 1), imJahr = t => +F.jahr(t) === J;
  const azalt = (n, t) => astro.azalt(n, t, ort), nachtText = d => setze(T.j_nacht, { a: F.kurz(astro.mittag(d, ort)), b: F.kurz(astro.mittag(d, ort, 1)) });
  // Finsternisse
  let fin = 0, naechste = null; const pol = Math.abs(ort.lat) > 89, hoch = (text, h) => pol ? setze(T.j_polH, { h: F.zahl(h) }) : text;      // am Pol gibt es weder Himmelsrichtung noch Tagesgang
  const grad = e => e.kind !== 'total' && e.p > .99 ? F.zahl(Math.min(99.9, e.p * 100), 1) : F.zahl(e.p * 100);      // „100 %“ nur bei totaler Finsternis
  const hms = new Intl.DateTimeFormat(T.locale, { timeZone: ort.tz, hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23' });
  for (let e = A.SearchLocalSolarEclipse(new Date(Date.UTC(J, 0, 1) - TAG), ob), i = 0; i < 8; e = A.NextLocalSolarEclipse(e.peak.time, ob), i++) {
    const w = sichtbar(+e.partial_begin.time.date, +e.partial_end.time.date, t => azalt('SONNE', t)[1]); if (!w) continue;
    const t = Math.max(w.von, Math.min(w.bis, +e.peak.time.date)); e.p = t === +e.peak.time.date ? e.obscuration : bedeckt(t, ob); if (e.p < .005) continue;
    const ganz = e.kind === 'total' && e.total_begin && +e.total_begin.time.date >= w.von && +e.total_end.time.date <= w.bis; if (!ganz && e.kind !== 'partial' && t !== +e.peak.time.date) e.kind = 'partial';
    if (t < ende && !imJahr(t)) continue;
    if (!imJahr(t)) { naechste = { d: F.lang(t), p: grad(e) }; break; }
    fin++; aus.push({ t: w.von, bis: w.bis, art: 'sofi', rang: 1, name: T['j_' + e.kind], wann: F.tag(t), text: setze(T.j_sofi, { a: F.uhr(w.von), b: F.uhr(w.bis), m: F.uhr(t), p: grad(e) }) + (w.auf ? ' ' + T.j_sAuf : '') + (w.unter ? ' ' + T.j_sUnter : '') + (ganz ? ' ' + setze(T.j_voellig, { a: hms.format(+e.total_begin.time.date), b: hms.format(+e.total_end.time.date) }) : '') });
  }
  await pause();
  const mond = t => azalt('MOND', t)[1];
  for (let l = A.SearchLunarEclipse(new Date(Date.UTC(J, 0, 1) - TAG)); +l.peak.date < ende + TAG; l = A.NextLunarEclipse(l.peak)) {
    const m = +l.peak.date, b = m - l.sd_partial * MIN, z = m + l.sd_partial * MIN; if (l.kind === 'penumbral' || !imJahr(m)) continue;
    const w = sichtbar(b, z, mond);
    // Totalitaet nur, soweit der Mond dabei ueber dem Horizont steht; sonst ist es am Ort eine partielle Finsternis
    const v = w && l.kind === 'total' ? [Math.max(w.von, m - l.sd_total * MIN), Math.min(w.bis, m + l.sd_total * MIN)] : null, voll = v && v[1] - v[0] >= MIN;
    if (w) { fin++; aus.push({ t: w.von, bis: w.bis, art: 'mofi', rang: 1, name: voll ? T.j_mtotal : T.j_mpartial, wann: F.tag(m), text: setze(T.j_mofi, { a: F.uhr(w.von), b: F.uhr(w.bis), m: F.uhr(m), h: mond(m) > 0 ? setze(T.j_mhoch, { h: F.zahl(mond(m)) }) : T.j_mteil }) + (voll ? ' ' + setze(T.j_mvoll, { a: F.uhr(v[0]), b: F.uhr(v[1]) }) : '') + (w.auf ? ' ' + T.j_mAuf : '') + (w.unter ? ' ' + T.j_mUnter : '') }); }
  }
  // Sternschnuppen: die Nacht am Ort, deren Dunkelheit dem Maximum am naechsten liegt
  for (const [k, laenge, ra, dec, zhr] of STROEME) {
    const s = A.SearchSunLongitude((laenge + .01397 * (J - 2000)) % 360, a, 370), t0 = s && +s.date; if (!t0 || !imJahr(t0)) continue;
    let best = null; const d0 = astro.abendDatum(t0, ort);
    for (const k2 of [-1, 0, 1]) { const n = astro.nacht(new Date(Date.parse(d0) + k2 * TAG).toISOString().slice(0, 10), ort); if (!n.nautisch.length) continue;
      const ab = Math.min(...n.nautisch.map(([x, y]) => t0 >= x && t0 <= y ? 0 : Math.min(Math.abs(x - t0), Math.abs(y - t0)))); if (!best || ab < best.ab) best = { ab, n }; }
    if (!best) continue;
    const H = window.HimmelAnsicht.rechne, hoehe = t => { const w = (H.gast(H.jdAusMs(t)) + ort.lon - ra) * D2R, p = ort.lat * D2R, q = dec * D2R; return Math.asin(Math.sin(p) * Math.sin(q) + Math.cos(p) * Math.cos(q) * Math.cos(w)) / D2R; };
    let h = null; for (const [x, y] of best.n.nautisch) for (let t = x; t <= y; t += 10 * MIN) { const v = hoehe(t); if (!h || v > h.v) h = { v, t }; }
    if (h.v < 8) continue;
    aus.push({ t: h.t, bis: h.t + STD, art: 'met', rang: zhr >= 50 ? 1 : 2, name: setze(T.j_met, { n: T.meteore[k] }), wann: nachtText(best.n.datum), text: hoch(setze(T.j_metT, { z: F.uhr(Math.round(h.t / (10 * MIN)) * 10 * MIN), h: F.zahl(h.v), p: F.zahl(best.n.licht.licht * 100), m: mond(h.t) < 0 ? T.j_metM : '' }), h.v) });
    await pause();
  }
  // Oppositionen und beste Zeiten von Merkur und Venus
  for (const k of ['MARS', 'JUPITER', 'SATURN', 'URANUS', 'NEPTUN']) {
    const o = +A.SearchRelativeLongitude(KOERPER[k], 0, a).date; if (!imJahr(o)) continue;
    const n = astro.nacht(astro.abendDatum(o, ort), ort); let b = null; for (let t = n.a; t < n.b; t += 10 * MIN) { const x = azalt(k, t); if (!b || x[1] > b.x[1]) b = { t, x }; }
    if (b.x[1] < 5 || azalt('SONNE', b.t)[1] > -6) continue;
    const s = k === 'URANUS' ? T.fernglas : k === 'NEPTUN' ? T.teleskop : T.j_auge;
    aus.push({ t: b.t, bis: b.t + STD, art: 'opp', rang: k === 'URANUS' || k === 'NEPTUN' ? 2 : 1, name: setze(T.j_opp, { p: T[k] }), wann: nachtText(n.datum), text: `${hoch(setze(T.j_oppT, { h: F.zahl(b.x[1]), r: F.r(b.x[0]) }), b.x[1])} (${s})` });
  }
  await pause();
  for (const k of ['MERKUR', 'VENUS']) for (let e = A.SearchMaxElongation(KOERPER[k], a), i = 0; i < 9 && +e.time.date < ende + TAG; e = A.SearchMaxElongation(KOERPER[k], e.time.AddDays(2)), i++) {
    const t0 = +e.time.date; if (!imJahr(t0)) continue;
    const abend = e.visibility === 'evening', n = astro.nacht(new Date(Date.parse(F.iso(t0)) - (abend ? 0 : TAG)).toISOString().slice(0, 10), ort), u = n.buergerlich; if (!u.length) continue;
    const t = abend ? u[0][0] : u[u.length - 1][1], x = azalt(k, t); if (x[1] < (k === 'MERKUR' ? 6 : 8)) continue;
    aus.push({ t, bis: t + STD, art: 'elo', rang: k === 'VENUS' ? 1 : 2, name: setze(abend ? T.j_abend : T.j_morgen, { p: T[k] }), wann: F.tag(t), text: hoch(setze(T.j_eloT, { z: F.uhr(t), h: F.zahl(x[1]), r: F.r(x[0]), g: F.zahl(e.elongation) }), x[1]) });
  }
  // Begegnungen: erst geozentrisch grob, dann am Ort in der Dunkelheit
  const paare = [...HELL.map(b => ['MOND', b, 6, 3 * STD]), ...HELL.flatMap((x, i) => HELL.slice(i + 1).map(y => [x, y, x === 'VENUS' && y === 'JUPITER' ? 3 : 1.5, TAG]))]          // die beiden hellsten auch bei weiterem Abstand;
  for (const [x, y, grenze, schritt] of paare) {
    const g = t => { const p = astro.geo(x, t), q = astro.geo(y, t); return p && q ? trennung([p.ra, p.dec], [q.ra, q.dec]) : 99; };
    let v2 = 99, v1 = 99;
    for (let t = Date.UTC(J, 0, 1) - TAG; t < ende + TAG; t += schritt) {
      const v = g(t), m = t - schritt;
      if (v1 < grenze && v1 <= v2 && v1 < v) {
        let b = null; const weite = x === 'MOND' ? 26 * STD : 2 * TAG;
        for (let q = m - weite; q <= m + weite; q += 10 * MIN) { if (azalt('SONNE', q)[1] > -6) continue; const p1 = azalt(x, q), p2 = azalt(y, q); if (Math.min(p1[1], p2[1]) < 5) continue; const d = trennung(p1, p2); if (!b || d < b.d) b = { q, d, p: p2 }; }
        if (b && b.d < (x === 'MOND' ? 4.5 : grenze) && imJahr(b.q)) aus.push({ t: b.q, bis: b.q + STD, art: 'beg', rang: b.d < (x === 'MOND' ? 1.5 : 1) ? 2 : 3, name: setze(T.j_beg, { a: T[x === 'MOND' ? 'mond' : x], b: T[y] }), wann: F.tag(b.q), text: hoch(setze(T.j_begT, { z: F.uhr(b.q), g: F.zahl(b.d, 1), h: F.zahl(b.p[1]), r: F.r(b.p[0]) }), b.p[1]) });
      }
      v2 = v1; v1 = v;
    }
    await pause();
  }
  // Mondphasen und Jahreszeiten
  for (const [w, k] of [[0, 'j_neu'], [180, 'j_voll']]) for (let p = A.SearchMoonPhase(w, new Date(Date.UTC(J, 0, 1) - TAG), 40); p && +p.date < ende + TAG; p = A.SearchMoonPhase(w, p.AddDays(20), 40)) if (imJahr(+p.date)) aus.push({ t: +p.date, bis: +p.date, art: 'phase', rang: 4, name: T[k], wann: F.tag(+p.date), text: F.uhr(+p.date) });
  const s = A.Seasons(J); for (const [z, k] of [[s.mar_equinox, 'j_mars1'], [s.jun_solstice, 'j_juni'], [s.sep_equinox, 'j_sept'], [s.dec_solstice, 'j_dez']]) aus.push({ t: +z.date, bis: +z.date, art: 'phase', rang: 4, name: T[k], wann: F.tag(+z.date), text: F.uhr(+z.date) });
  aus.sort((p, q) => p.t - q.t);
  return { liste: aus, fin, naechste };
}
const F_ = (ort, T, L) => { const F = formate(ort, T, L), j = new Intl.DateTimeFormat('en-u-ca-gregory-nu-latn', { timeZone: ort.tz, year: 'numeric' }), i = new Intl.DateTimeFormat('en-CA', { timeZone: ort.tz, year: 'numeric', month: '2-digit', day: '2-digit' }); F.jahr = t => j.format(t); F.iso = t => i.format(t); return F; };
const eintrag = e => `<li class="r${e.rang} a-${e.art}"><span class="wann">${esc(e.wann)}</span><span><b>${esc(e.name)}</b> <span class="was">${esc(e.text)}</span></span></li>`;
const lager = new Map();
async function hole(J, ort, T, L, W) {
  const k = [J, ort.lat, ort.lon, ort.tz, L].join();
  if (!lager.has(k)) lager.set(k, (async () => { await bereit(W, [J]); return termine(J, ort, T, F_(ort, T, L)); })().catch(e => { lager.delete(k); throw e; }));
  return lager.get(k);
}

/** Abschnitt „Himmelsjahr“: Liste aller Termine des Jahres am Ort */
async function jahr(box, { ort, J, T, L, W, name }) {
  const nr = box._lauf = (box._lauf || 0) + 1; box.innerHTML = `<p class="leise" role="status">${T.rechnet}</p>`;
  let r; try { r = await hole(J, ort, T, L, W); } catch (e) { console.error(e); if (nr === box._lauf) box.innerHTML = `<p>${T.nachtFehler}</p>`; return; }
  if (nr !== box._lauf) return;
  const jetzt = Date.now(), alt = r.liste.filter(e => e.bis < jetzt), neu = r.liste.filter(e => e.bis >= jetzt);
  box.innerHTML = `<p>${esc(setze(T.jahrI, { ort: name }))}</p>${r.fin ? '' : r.naechste ? `<p>${esc(setze(T.j_keine, { j: J, ...r.naechste }))}</p>` : ''}<ul class="yj">${neu.map(eintrag).join('')}</ul>${alt.length ? `<details><summary>${T.j_vorbei} (${alt.length})</summary><ul class="yj">${alt.map(eintrag).join('')}</ul></details>` : ''}`;
}

/** Startseite: heutige Nacht und die naechsten Termine am Ort */
async function start(box, { ort, T, L, W, name, versatz, wetterOk, weiter }) {
  const F = F_(ort, T, L), jetzt = Date.now(), J = +F.jahr(jetzt);
  await bereit(W, [J]);
  const d = astro.abendDatum(jetzt, ort); if (+d.slice(0, 4) !== J) await bereit(W, [+d.slice(0, 4)]).catch(() => 0);
  const n = astro.nacht(d, ort), sp = iv => iv.map(([a, b]) => `${F.uhr(a)}–${F.uhr(b)}`).join(F.liste), dk = n.astronomisch, voll = iv => astro.dauer(iv) > n.b - n.a - MIN;
  const z = (a, b) => `<div><dt>${a}</dt><dd>${b}</dd></div>`, kopf = setze(T.kontext, { ort: name, n: setze(T.j_nacht, { a: F.kurz(n.a), b: F.kurz(n.b) }), v: versatz });
  const pl = astro.planeten(n).filter(p => p.sichtbar && !p.schwach).map(p => `${T[p.name]} ${voll(p.fenster) ? '' : `<small>${sp(p.fenster)}</small>`}`);
  box.innerHTML = `<h2>${T.heuteNacht}: ${esc(name)}</h2><p class="leise">${esc(kopf)}</p><dl class="yk">${z(T.k_wetter, `<span class="y-wetter"><a href="${weiter}#wetter">${T.wetterLaden}</a></span>`)}${z(T.k_dunkel, voll(dk) ? T.polDunkel : dk.length ? sp(dk) : T['a_' + n.art] ? esc(setze(T['a_' + n.art], { h: F.zahl(Math.max(0, -n.min)) })) : T.k_keine)}${z(T.mond, `${F.zahl(n.licht.licht * 100)}${NB}%, ${n.licht.zunehmend ? T.zunehmend : T.abnehmend}; ${!n.mond.length ? T.mondNie : voll(n.mond) ? T.mondGanz : setze(T.mondDa, { z: sp(n.mond) })}`)}${z(T.k_planeten, pl.join(F.liste) || T.k_keine)}${z(T.k_iss, `<span class="y-sat">${T.rechnet}</span>`)}</dl><p><a class="y-mehr" href="${weiter}#nacht">${T.himmel}, ${T.wetter}, ${T.sat}</a></p><h2>${esc(setze(T.j_naechst, { ort: name }))}</h2><ul class="yj y-naechst"><li>${T.rechnet}</li></ul>`;
  const q = s => box.querySelector(s);
  if (wetterOk) wetter.abruf(ort).then(x => { const k = wetter.rechne(x, ort, Date.now()).find(w => w.datum === d); if (k && k.ampel) q('.y-wetter').innerHTML = `<a href="${weiter}#wetter">${T[k.ampel]}</a>`; }).catch(() => { q('.y-wetter').textContent = T.wetterFehler; });
  hol(W + 'sat/bahnen.json').then(async b => {
    const s = sat.lade(b, jetzt).filter(x => (jetzt - x.epoche) / TAG <= sat.MAX_ALTER_TAGE); if (!s.length) throw new Error('alt');
    const e = (await sat.nachtUeberfluege(s, n, () => false) || []).filter(x => x.ende.t > jetzt && x.mag <= 2.5).sort((a, c) => a.mag - c.mag)[0];
    q('.y-sat').innerHTML = e ? `<a href="${weiter}#sat">${esc(e.name)} ${F.uhr(e.max.t)}, ${F.zahl(e.max.alt)}° ${T.kurz[Math.round(e.max.az / 22.5) % 16]}</a>` : T.k_keine;
  }).catch(() => { q('.y-sat').textContent = T.satFehler; });
  let l = (await hole(J, ort, T, L, W)).liste.filter(e => e.bis >= jetzt && e.rang < 3);
  if (l.length < 5) l = l.concat((await hole(J + 1, ort, T, L, W).catch(() => ({ liste: [] }))).liste.filter(e => e.rang < 3));
  q('.y-naechst').innerHTML = l.slice(0, 5).map(eintrag).join('');
}
const stil = document.createElement('style');
stil.textContent = '.yj{list-style:none;padding:0;margin:.4rem 0 1rem}.yj li{display:grid;grid-template-columns:11.5rem minmax(0,1fr);gap:.1rem 1rem;padding:.55rem 0;border-bottom:1px solid var(--rand,#ccd3e4)}.yj .wann{color:var(--leise,#5b6580)}.yj .was{display:block}.yj .r1 b{font-size:1.08em}.yj .r1{border-inline-start:4px solid var(--gold,#c79a3b);padding-inline-start:.7rem}.yj .r4 .was{display:inline;color:var(--leise,#5b6580)}.yk{margin:.6rem 0}.yk>div{display:grid;grid-template-columns:9rem minmax(0,1fr);gap:.2rem 1rem;padding:.45rem 0;border-bottom:1px solid var(--rand,#ccd3e4)}.yk dt{color:var(--leise,#5b6580)}.yk dd{margin:0}.y-ort{margin:1.2rem 0}.y-ort summary,.y-kiel>summary{cursor:pointer;min-height:44px;display:flex;align-items:center;font-weight:600;color:var(--link,#1a47a0)}@media(max-width:600px){.yj li{grid-template-columns:minmax(0,1fr)}.yk>div{grid-template-columns:7rem minmax(0,1fr)}}';
stil.textContent += planetenjahr.STIL;
document.head.append(stil);
const planeten = (box, o) => planetenjahr.zeige(box, { ...o, bereit: () => bereit(o.W, [o.J]) });
window.YISJahr = { jahr, start, planeten, termine: hole, planetenRechnung: async (J, ort, W) => { await bereit(W, [J]); return planetenjahr.rechne(J, ort); } };
