// Planetenjahr: wann stehen die Planeten an einem beliebigen Ort am Nachthimmel? Waagrecht die Naechte des Jahres, senkrecht die Uhrzeit
// (unten Abend, oben Morgen), wie das Kieler Diagramm (site/diagramme.js), aber vollstaendig im Browser gerechnet.
// Jede Nacht reicht von Sonnenhoechststand zu Sonnenhoechststand (mittlere Ortszeit), damit sie auch weit von der Zonenmitte in der Mitte liegt.
import * as astro from './astro.js';
const { MIN, TAG, PLANETEN } = astro;
export const FARBE = { MERKUR: '#b48cff', VENUS: '#ffd23c', MARS: '#ff5a3c', JUPITER: '#ff9f43', SATURN: '#d2c08a', URANUS: '#3fd8cf', NEPTUN: '#7ba2ff' };
const STUFEN = [[-0.833, '#b9c6de'], [-6, '#7d8fb5'], [-12, '#44557f'], [-18, '#1c2645']], SCHRITT = 15, K = 1440 / SCHRITT;
const AUF_PLANET = -0.567, AUF_MOND = -0.833;      // Refraktion am Horizont; Mond fuer den oberen Rand
const pause = () => new Promise(r => setTimeout(r));
const mod = (a, b) => ((a % b) + b) % b;

/** Zonenversatz in Minuten */
function versatz(ms, tz) { const w = window.HimmelAnsicht.wandzeit(ms, tz); return Math.round((Date.UTC(w.j, w.m - 1, w.t, w.std, w.min) - Math.floor(ms / MIN) * MIN) / MIN); }

/** Rechnet das Jahr. Zeiten in Minuten ab 0 Uhr Normalzeit des Abendtags; naechte[n] = {sonne: [Intervalle je Stufe], auf, ab, fenster, mag je Planet, mond} */
export async function rechne(J, ort, weiter = () => true) {
  const d0 = Date.UTC(J, 0, 1), N = Math.round((Date.UTC(J + 1, 0, 1) - d0) / TAG), vers = [];
  for (let n = 0; n < N; n++) vers.push(versatz(d0 + n * TAG + TAG / 2 - ort.lon * 4 * MIN + TAG / 2, ort.tz));         // gilt um Mitternacht am Ort
  const std = Math.min(...vers), som = Math.max(...vers);
  const mitte = 1440 + Math.round((mod(std - ort.lon * 4 + 720, 1440) - 720) / SCHRITT) * SCHRITT, a0 = mitte - 720, b0 = mitte + 720;
  const naechte = [];
  for (let n = 0; n < N; n++) {
    const null0 = d0 + n * TAG - std * MIN, zeit = y => null0 + y * MIN;
    const hoehe = (k, y) => astro.azalt(k, zeit(y), ort)[1];
    const reihe = k => { const r = new Float64Array(K + 1); for (let i = 0; i <= K; i++) r[i] = hoehe(k, a0 + i * SCHRITT); return r; };
    /** Durchgaenge durch die Hoehe g: [[y, steigend]]; linear geschaetzt und zweimal nachgerechnet */
    const durch = (k, r, g) => {
      const aus = [], pkt = [];
      for (let i = 0; i <= K; i++) {
        pkt.push([a0 + i * SCHRITT, r[i] - g]);
        // Scheitel zwischen den Stuetzstellen: erreicht er die Hoehe nur kurz (z. B. 10 Minuten Nacht am Ende des Polartags), zusaetzlicher Punkt
        if (!i || i === K || (r[i] - r[i - 1]) * (r[i + 1] - r[i]) > 0) continue;
        const kr = r[i - 1] - 2 * r[i] + r[i + 1], q = kr ? (r[i - 1] - r[i + 1]) / (2 * kr) : 0, v = r[i] - g;
        if (!q || Math.abs(q) > 1 || v > 0 === v - kr * q * q / 2 > 0) continue;
        const y = a0 + (i + q) * SCHRITT, p = [y, hoehe(k, y) - g]; if (q < 0) pkt.splice(-1, 0, p); else pkt.push(p);
      }
      for (let i = 0; i < pkt.length - 1; i++) {
        let [ya, va] = pkt[i], [yb, vb] = pkt[i + 1], y = ya; if (va > 0 === vb > 0) continue;
        const steigt = vb > 0;
        for (let j = 0; j < 3; j++) { y = ya + (yb - ya) * va / (va - vb); if (j === 2) break; const v = hoehe(k, y) - g; if (v > 0 === va > 0) { ya = y; va = v; } else { yb = y; vb = v; } if (va === vb) break; }
        aus.push([y, steigt]);
      }
      return aus;
    };
    const spannen = (r, kreuz, unter) => {           // Intervalle unter bzw. ueber der Hoehe
      const aus = []; let von = (r > 0) !== unter ? a0 : null;
      for (const [y, steigt] of kreuz) if (steigt === unter) { if (von !== null) aus.push([von, y]); von = null; } else von = y;
      if (von !== null) aus.push([von, b0]);
      return aus;
    };
    const s = reihe('SONNE'), sonne = STUFEN.map(([g]) => spannen(s[0] - g, durch('SONNE', s, g), true));
    const p = {};
    for (const k of PLANETEN) {
      const r = reihe(k), schwach = k === 'URANUS' || k === 'NEPTUN', hmin = schwach ? 15 : 5, x = astro.geo(k, zeit(mitte)), mag = x && x.mag;
      const kreuz = durch(k, r, AUF_PLANET), hell = mag == null || schwach || mag <= 2;
      // gleiche Regel wie astro.planeten(): mindestens 5° hoch und Sonne unter -6°, Uranus und Neptun 15° und -12°
      const fenster = hell ? astro.schnitt(sonne[schwach ? 2 : 1], spannen(r[0] - hmin, durch(k, r, hmin), false)).filter(([a, b]) => b - a >= 10) : [];
      p[k] = { auf: kreuz.filter(q => q[1]).map(q => q[0]), ab: kreuz.filter(q => !q[1]).map(q => q[0]), fenster, mag };
    }
    const m = durch('MOND', reihe('MOND'), AUF_MOND);
    naechte.push({ sonne, p, mond: { auf: m.filter(q => q[1]).map(q => q[0]), ab: m.filter(q => !q[1]).map(q => q[0]) } });
    if (n % 12 === 11) { await pause(); if (!weiter()) return null; }
  }
  // gezeigter Ausschnitt: fruehester Sonnenuntergang bis spaetester Sonnenaufgang; bei Polarnacht der ganze Tag
  let von = b0, bis = a0;
  for (const { sonne: [u] } of naechte) for (const [a, b] of u) { von = Math.min(von, a); bis = Math.max(bis, b); }
  if (von >= bis) { von = a0; bis = b0; }
  von = Math.max(a0, Math.floor((von - 20) / 30) * 30); bis = Math.min(b0, Math.ceil((bis + 20) / 30) * 30);
  const beste = {};
  for (const k of PLANETEN) beste[k] = besteNaechte(naechte.map(n => n.p[k].fenster.reduce((q, [a, b]) => q + b - a, 0)));
  return { J, N, std, som: som > std ? som : null, vers, a0, b0, von, bis, naechte, beste, zeit: (n, y) => d0 + n * TAG - std * MIN + y * MIN };
}
/** laengstes Fenster je Sichtbarkeitsperiode; Perioden, deren Bestes am Jahresrand liegt, gehoeren zum Nachbarjahr */
export function besteNaechte(laenge) {
  const aus = []; let von = null, letzte = -9;
  const zu = () => { if (von === null || letzte - von < 7) return; let b = von; for (let n = von; n <= letzte; n++) if (laenge[n] > laenge[b] + .01) b = n; if (b > 1 && b < laenge.length - 2) aus.push(b); };
  laenge.forEach((l, n) => { if (!l) return; if (von === null || n - letzte > 4) { zu(); von = n; } letzte = n; });
  zu(); return aus;
}

// ---------------------------------------------------------------- Zeichnen
const VW = 1000, VH = 540, ML = 52, MR = 52, MT = 24, MB = 30, PW = VW - ML - MR, PH = VH - MT - MB;
const uhr = m => { m = mod(Math.round(m), 1440); return String(Math.floor(m / 60)).padStart(2, '0') + ':' + String(m % 60).padStart(2, '0'); };
const utc = v => 'UTC' + (v < 0 ? '−' : '+') + Math.floor(Math.abs(v) / 60) + (v % 60 ? ':' + String(Math.abs(v) % 60).padStart(2, '0') : '');

function zeichner(D) {
  const x = n => +(ML + n / D.N * PW).toFixed(1), y = m => +(MT + PH - (m - D.von) / (D.bis - D.von) * PH).toFixed(1);
  const kl = m => Math.max(D.von, Math.min(D.bis, m));
  /** Flaeche aus Intervallen je Nacht; ueberlappende Intervalle benachbarter Naechte werden verbunden */
  const flaeche = je => {
    let d = ''; const vier = (x1, a, b, x2, c, e) => { d += `M${x1},${y(a)}L${x2},${y(c)}L${x2},${y(e)}L${x1},${y(b)}Z`; };
    for (let n = 0; n < D.N; n++) {
      const hier = je(n).map(([a, b]) => [kl(a), kl(b)]).filter(([a, b]) => b > a), davor = n ? je(n - 1).map(([a, b]) => [kl(a), kl(b)]) : [], danach = n < D.N - 1 ? je(n + 1).map(([a, b]) => [kl(a), kl(b)]) : [];
      const passt = (p, q) => p[1] > p[0] && Math.min(p[1], q[1]) > Math.max(p[0], q[0]);
      for (const h of hier) {
        if (!davor.some(p => passt(p, h))) vier(x(n), ...h, x(n + .5), ...h);
        const f = danach.filter(q => passt(q, h));
        if (f.length) f.forEach(q => vier(x(n + .5), ...h, x(n + 1.5), ...q)); else vier(x(n + .5), ...h, x(n + 1), ...h);
      }
    }
    return d;
  };
  /** Umriss: obere und untere Kante der Fenster als Linien */
  const kurve = (je, sprung = 60) => {                // je(n) -> Zeiten; Linie von Nacht zu Nacht zur naechstgelegenen Zeit
    let d = '', offen = [];
    for (let n = 0; n < D.N; n++) {
      const neu = [];
      for (const m of je(n)) {
        if (m < D.von || m > D.bis) continue;
        const v = offen.filter(o => Math.abs(o.m - m) < sprung).sort((p, q) => Math.abs(p.m - m) - Math.abs(q.m - m))[0], s = v || { t: [] };
        if (v) offen.splice(offen.indexOf(v), 1); s.m = m; s.t.push(`${x(n + .5)},${y(m)}`); neu.push(s);
      }
      offen.forEach(o => { if (o.t.length > 1) d += 'M' + o.t.join('L'); }); offen = neu;
    }
    offen.forEach(o => { if (o.t.length > 1) d += 'M' + o.t.join('L'); });
    return d;
  };
  return { x, y, kl, flaeche, kurve };
}

function bild(D, an, fokus, mond, T) {
  const Z = zeichner(D), { x, y } = Z, je = f => n => f(D.naechte[n]);
  let g = `<rect x="${ML}" y="${MT}" width="${PW}" height="${PH}" fill="#e9edf5"/>`;
  STUFEN.forEach(([, farbe], i) => { g += `<path d="${Z.flaeche(je(q => q.sonne[i]))}" fill="${farbe}"/>`; });
  const innen = D.von > D.a0 || D.bis < D.b0 ? 0 : 1, rand = m => !(innen && (m <= D.a0 + 1 || m >= D.b0 - 1));       // Raender des Zeitfensters sind keine Ereignisse
  g += `<path d="${Z.kurve(je(q => q.sonne[0].flat().filter(rand)))}" fill="none" stroke="#e0a800" stroke-width="1.3" stroke-dasharray="6 3 1.5 3"/>`;
  const reihenfolge = PLANETEN.filter(k => an.has(k) && k !== fokus).concat(an.has(fokus) ? [fokus] : []);
  for (const k of reihenfolge) {
    const f = je(q => q.p[k].fenster);
    if (k === fokus) g += `<path d="${Z.flaeche(f)}" fill="${FARBE[k]}" opacity=".34"/>`;
    g += `<path d="${Z.kurve(je(q => q.p[k].fenster.flat()))}" fill="none" stroke="${FARBE[k]}" stroke-width="1.5"${k === fokus ? '' : ' stroke-dasharray="2 2.5"'}/>`;
  }
  if (mond) g += `<path d="${Z.kurve(je(q => q.mond.auf), 150)}${Z.kurve(je(q => q.mond.ab), 150)}" fill="none" stroke="#26304f" stroke-opacity=".55" stroke-width="2.6"/>`
    + `<path d="${Z.kurve(je(q => q.mond.auf), 150)}" fill="none" stroke="#f2f2f2"/><path d="${Z.kurve(je(q => q.mond.ab), 150)}" fill="none" stroke="#f2f2f2" stroke-dasharray="4 2.5"/>`;
  for (const k of reihenfolge) {
    const stark = k === fokus;
    for (const r of ['auf', 'ab']) {
      const d = Z.kurve(je(q => q.p[k][r]), 40);
      g += `<path d="${d}" fill="none" stroke="#000" stroke-opacity="${stark ? .35 : .28}" stroke-width="${stark ? 3.2 : 2.6}"/>`;
      g += `<path d="${d}" fill="none" stroke="${FARBE[k]}" stroke-width="${stark ? 1.9 : 1.2}" stroke-opacity="${stark ? 1 : .85}"${r === 'ab' ? ' stroke-dasharray="5 3"' : ''}/>`;
    }
    for (const n of D.beste[k]) {
      const f = D.naechte[n].p[k].fenster.reduce((p, q) => q[1] - q[0] > p[1] - p[0] ? q : p), a = Z.kl(f[0]), b = Z.kl(f[1]), X = x(n + .5);
      g += `<path d="M${X},${y(a)}V${y(b)}" stroke="${FARBE[k]}" stroke-width="3"/><circle cx="${X}" cy="${y((a + b) / 2)}" r="4.5" fill="${FARBE[k]}" stroke="#000"/>`;
    }
  }
  // Achsen: links Normalzeit, rechts (falls es sie gibt) Sommerzeit; der Balken unten zeigt, wann sie gilt
  let r = `<rect x="${ML}" y="${MT}" width="${PW}" height="${PH}" fill="none" class="pj-strich"/>`;
  const takt = D.bis - D.von > 1080 ? 120 : 60;
  for (let m = Math.ceil(D.von / takt) * takt; m <= D.bis; m += takt) {
    const Y = y(m);
    r += `<path d="M${ML},${Y}H${ML + PW}" stroke="#fff" stroke-opacity=".13"/><text x="${ML - 6}" y="${Y + 4}" text-anchor="end">${uhr(m)}</text>`;
    if (D.som !== null) r += `<text x="${ML + PW + 6}" y="${Y + 4}">${uhr(m + D.som - D.std)}</text>`;
  }
  r += `<text x="${ML - 6}" y="${MT - 9}" text-anchor="end" class="pj-zone">${utc(D.std)}</text>`;
  if (D.som !== null) {
    r += `<text x="${ML + PW + 6}" y="${MT - 9}" class="pj-zone">${utc(D.som)}</text>`;
    for (let n = 0, v = null; n <= D.N; n++) {
      const s = n < D.N && D.vers[n] > D.std; if (s && v === null) v = n;
      if (!s && v !== null) { r += `<rect x="${x(v)}" y="${MT + PH - 5}" width="${(x(n) - x(v)).toFixed(1)}" height="5" fill="#5b6580" stroke="#fff" stroke-width=".7"/>`; v = null; }
    }
  }
  const mf = new Intl.DateTimeFormat(T.locale, { month: 'short', timeZone: 'UTC' });
  for (let m = 0; m < 12; m++) {
    const a = (Date.UTC(D.J, m, 1) - Date.UTC(D.J, 0, 1)) / TAG, b = (Date.UTC(D.J, m + 1, 1) - Date.UTC(D.J, 0, 1)) / TAG;
    r += `<path d="M${x(a)},${MT + PH}v6" class="pj-strich"/><text x="${x((a + b) / 2)}" y="${MT + PH + 20}" text-anchor="middle">${mf.format(Date.UTC(D.J, m, 15))}</text>`;
  }
  return g + r + `<rect class="pj-wahl" y="${MT}" height="${PH}" fill="#22c55e" fill-opacity=".25" stroke="#22c55e" stroke-width="1.5"/>`;
}

const lager = new Map();
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])), setze = (s, w) => s.replace(/\{(\w+)\}/g, (_, k) => w[k]);

/** Abschnitt „Planetenjahr“; datum = gewaehlte Nacht (YYYY-MM-DD), waehle(datum) stellt die Seite auf eine Nacht */
export async function zeige(box, { ort, J, T, name, datum, waehle, bereit }) {
  const key = [J, ort.lat, ort.lon, ort.tz].join();
  if (box._key === key && box._D) { box._waehle = waehle; box._stelle(datum); return; }
  const nr = box._lauf = (box._lauf || 0) + 1, gilt = () => nr === box._lauf; box._key = key; box._D = null;
  box.innerHTML = `<p class="leise" role="status">${T.rechnet}</p>`;
  let D = lager.get(key);
  if (!D) {
    try { await bereit(); D = await rechne(J, ort, gilt); } catch (e) { console.error(e); if (gilt()) { box._key = null; box.innerHTML = `<p>${T.nachtFehler}</p>`; } return; }
    if (!D) return;
    lager.set(key, D); if (lager.size > 4) lager.delete(lager.keys().next().value);
  }
  if (!gilt()) return;
  box._D = D; box._waehle = waehle;
  const summe = k => D.naechte.reduce((s, n) => s + n.p[k].fenster.reduce((q, [a, b]) => q + b - a, 0), 0), helle = PLANETEN.slice(0, 5);
  const an = box._an ||= new Set(helle); let mond = box._mond || false, fokus = box._fokus && an.has(box._fokus) ? box._fokus : helle.reduce((a, k) => summe(k) > summe(a) ? k : a, 'JUPITER'), nacht = 0;
  const titel = setze(T.pjT, { j: J, ort: name });
  box.innerHTML = `<p>${T.pjI}</p><div class="pj-chips" role="group" aria-label="${esc(T.planeten)}">${PLANETEN.map(k => `<label data-k="${k}"><input type="checkbox"${an.has(k) ? ' checked' : ''}><i style="background:${FARBE[k]}"></i>${esc(T[k])}</label>`).join('')}<label data-k="MOND"><input type="checkbox"${mond ? ' checked' : ''}><i style="background:#f2f2f2"></i>${esc(T.mond)}</label></div>
    <div class="pj-breit"><svg viewBox="0 0 ${VW} ${VH}" direction="ltr" tabindex="0" role="slider" aria-label="${esc(titel)}" aria-valuemin="1" aria-valuemax="${D.N}"></svg></div>
    <div class="pj-info"></div><details class="w-text"><summary>${esc(T.pjL)}</summary><p>${T.pjE}</p>${D.som !== null ? `<p>${setze(T.pjS, { a: utc(D.std), b: utc(D.som) })}</p>` : ''}</details>`;
  const svg = box.querySelector('svg'), info = box.querySelector('.pj-info');
  const nf = (x, k) => new Intl.NumberFormat(T.locale, { minimumFractionDigits: k, maximumFractionDigits: k }).format(x).replace(/[\u200e\u200f\u061c]/g, '').replace('-', '−');
  const df = new Intl.DateTimeFormat(T.locale, { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short' }), dj = new Intl.DateTimeFormat(T.locale, { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' });
  const zf = new Intl.DateTimeFormat(T.locale, { timeZone: ort.tz, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
  const iso = n => new Date(Date.UTC(J, 0, 1 + n)).toISOString().slice(0, 10), rand = m => m > D.a0 + 1 && m < D.b0 - 1;
  const markiere = n => {
    const m = svg.querySelector('.pj-wahl'), b = Math.max(PW / D.N, 3); m.setAttribute('x', ML + (n + .5) / D.N * PW - b / 2); m.setAttribute('width', b);
  };
  const melde = n => {                                // Angaben zur Nacht n unter dem Diagramm
    const q = D.naechte[n], z = m => zf.format(D.zeit(n, m)), t0 = Date.UTC(J, 0, 1 + n), kopf = setze(T.nachtVom, { a: df.format(t0), b: dj.format(t0 + TAG) });
    const s = q.sonne[0], wege = s.flatMap(([a, b]) => [rand(a) && setze(T.untergang, { z: z(a) }), rand(b) && setze(T.aufgang, { z: z(b) })]).filter(Boolean);
    const zeile = k => { const p = q.p[k], f = p.fenster, w = ['auf', 'ab'].flatMap(r => p[r].map(m => [m, r])).sort((a, b) => a[0] - b[0]).map(([m, r]) => `<span>${r === 'auf' ? '↑' : '↓'} ${z(m)}</span>`).join(' ');
      return `<tr><th scope="row"><i style="background:${FARBE[k]}"></i>${esc(T[k])}</th><td>${f.length ? f.map(([a, b]) => `<bdi dir="ltr">${z(a)}–${z(b)}</bdi>`).join('<br>') : T.k_keine}</td><td>${w || T.k_keine}</td><td>${p.mag == null ? '' : `<bdi dir="ltr">${nf(p.mag, 1)}</bdi> ${T.mag}`}</td></tr>`; };
    const da = PLANETEN.filter(k => an.has(k));
    info.innerHTML = `<p><b>${esc(kopf)}</b>${wege.length ? `<br>${T.sonne}: ${wege.join(' · ')}` : ''}</p>${da.length ? `<table><thead><tr><th scope="col">${T.planeten}</th><th scope="col">${T.pjF}</th><th scope="col">${T.pjA}</th><th scope="col">${T.satK3}</th></tr></thead><tbody>${da.map(zeile).join('')}</tbody></table>` : ''}<p><button type="button">${esc(T.pjN)}</button></p>`;
    info.querySelector('button').onclick = () => box._waehle(iso(n));
    svg.setAttribute('aria-valuenow', n + 1); svg.setAttribute('aria-valuetext', kopf); markiere(n);
  };
  const male = () => { svg.innerHTML = bild(D, an, fokus, mond, T); box.querySelectorAll('.pj-chips label').forEach(l => l.classList.toggle('fokus', l.dataset.k === fokus && an.has(fokus))); melde(nacht); };
  const breit = box.querySelector('.pj-breit'), rolle = () => { breit.scrollLeft = (ML + nacht / D.N * PW) / VW * breit.scrollWidth - breit.clientWidth / 2; };       // gewaehlte Nacht am Handy in die Mitte
  const setzeFokus = k => { fokus = box._fokus = k; male(); };
  box._stelle = d => { const n = Math.round((Date.parse(d) - Date.UTC(J, 0, 1)) / TAG); if (n >= 0 && n < D.N && n !== nacht) { nacht = n; melde(n); } };
  box.querySelectorAll('.pj-chips label').forEach(l => {
    const k = l.dataset.k, c = l.querySelector('input');
    c.onchange = () => { if (k === 'MOND') { mond = box._mond = c.checked; return male(); } if (c.checked) { an.add(k); return setzeFokus(k); } an.delete(k); if (k === fokus) fokus = box._fokus = [...an].reduce((a, b) => a && summe(a) >= summe(b) ? a : b, null); male(); };
    if (k !== 'MOND') l.onpointerenter = e => { if (e.pointerType === 'mouse' && an.has(k) && fokus !== k) setzeFokus(k); };
  });
  const bei = e => { const r = svg.getBoundingClientRect(), n = Math.floor(((e.clientX - r.left) / r.width * VW - ML) / PW * D.N); return n >= 0 && n < D.N ? n : null; };
  svg.onpointermove = e => { if (e.pointerType !== 'mouse') return; const n = bei(e); if (n !== null) melde(n); };
  svg.onpointerleave = e => { if (e.pointerType === 'mouse') melde(nacht); };
  svg.onclick = e => { const n = bei(e); if (n !== null) { nacht = n; melde(n); } };
  svg.onkeydown = e => { const w = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -30, PageUp: 30, Home: -999, End: 999 }[e.key]; if (!w) return; e.preventDefault(); nacht = Math.max(0, Math.min(D.N - 1, nacht + w)); melde(nacht); rolle(); };
  nacht = Math.max(0, Math.min(D.N - 1, Math.round((Date.parse(datum) - Date.UTC(J, 0, 1)) / TAG)));
  male();
  rolle();
}
export const STIL = `.pj-chips{display:flex;flex-wrap:wrap;gap:.4rem;margin:.6rem 0}.pj-chips label{display:inline-flex;align-items:center;gap:.4rem;min-height:44px;padding:0 .8rem;border:1px solid var(--rand,#ccd3e4);border-radius:99px;background:var(--flaeche,#fff);cursor:pointer}.pj-chips label.fokus{outline:2px solid var(--link,#1a47a0);outline-offset:-1px}.pj-chips input{width:1.1rem;height:1.1rem;accent-color:var(--link,#1a47a0)}.pj-chips i,.pj-info i{display:inline-block;width:.8rem;height:.8rem;border-radius:50%;border:1px solid rgba(0,0,0,.45);flex:none}.pj-info i{margin-inline-end:.45rem;vertical-align:-1px}.pj-breit{overflow-x:auto;direction:ltr;background:var(--flaeche,#fff);border:1px solid var(--rand,#ccd3e4);border-radius:8px}.pj-breit svg{display:block;width:100%;min-width:760px;cursor:crosshair;font-size:13px}.pj-breit svg:focus{outline:none}.pj-breit svg:focus-visible{outline:3px solid var(--link,#1a47a0);outline-offset:-3px}.pj-breit text{fill:var(--text,#1a2340)}.pj-breit .pj-zone{fill:var(--leise,#5b6580);font-size:12px}.pj-strich{stroke:var(--leise,#5b6580)}.pj-wahl{pointer-events:none}.pj-info{min-height:17rem;margin-top:.8rem}.pj-info table{border-collapse:collapse;width:100%;max-width:46rem;font-variant-numeric:tabular-nums}.pj-info th,.pj-info td{text-align:start;vertical-align:top;padding:.35rem .9rem .35rem 0;border:0;border-bottom:1px solid var(--rand,#ccd3e4);background:none;font-weight:400}[dir=rtl] .pj-info th,[dir=rtl] .pj-info td{padding:.35rem 0 .35rem .9rem}.pj-info thead th{color:var(--leise,#5b6580);font-size:.88rem}.pj-info td span,.pj-info bdi{white-space:nowrap}@media(max-width:600px){.pj-info th,.pj-info td{padding-inline-end:.5rem;font-size:.92rem}}`;
