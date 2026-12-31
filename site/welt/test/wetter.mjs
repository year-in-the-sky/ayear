// wetter.js gegen tools/sat/wetter.py mit denselben Antworten (python wetter.py --roh-speichern ../referenz/roh --aus ../referenz/wpy)
import '../../../tools/himmel/web/himmel.js';
import fs from 'node:fs';
import * as astro from '../src/astro.js';
import { rechne } from '../src/wetter.js';
const R = '../../../referenz/', lies = f => JSON.parse(fs.readFileSync(f));
astro.setzeHimmel(globalThis.HimmelAnsicht);
for (const j of [2026, 2027]) astro.setzeBahnen(j, lies(`../../../seite/himmel/bahnen_${j}.json`));
let gleich = 0, anders = 0;
for (const o of lies(R + 'orte.json').orte) {
  const p = lies(`${R}wpy/${o.id}/wetter.json`), d = { icon: lies(`${R}roh/${o.id}_icon.json`), mix: lies(`${R}roh/${o.id}_mix.json`), cams: lies(`${R}roh/${o.id}_cams.json`) };
  const w = rechne(d, { ...o, h: o.hoehe }, Date.parse(p.erzeugt), 5, 4, 16), voll = rechne(d, { ...o, h: o.hoehe }, Date.parse(p.erzeugt), 4);
  p.naechte.forEach((n, i) => {
    const m = w[i]; if (!m) { console.log(o.id, n.datum, 'fehlt'); anders++; return; }
    n.stunden.forEach((s, k) => { const x = m.stunden[k], ok = Date.parse(s.t) === x.t && Math.abs(x.b - s.b) <= 0.501 && x.himmel === s.himmel && x.s === s.s && x.tr === s.tr && !!x.fenster === !!s.fenster && Math.abs(x.sonne - s.sonne) < 0.11;
      if (ok) gleich++; else { anders++; if (anders < 8) console.log(o.id, s.t, s, x); } });
    const a = m.ampel === n.ampel && m.seeing === n.seeing && m.transparenz === n.transparenz;
    if (!a) { anders++; console.log('NACHT', o.id, n.datum, n.ampel, n.satz_de, n.seeing, n.transparenz, '|', m.ampel, m.art, m.seeing, m.transparenz); }
    if (voll[i] && voll[i].ampel !== n.ampel) console.log('24h-Fenster anders:', o.id, n.datum, n.ampel, voll[i].ampel);
  });
}
console.log('gleich', gleich, 'anders', anders);
