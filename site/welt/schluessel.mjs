// Sammelt die englischen Texte der Skripte heute.js, sonne.js und sonnensystem/src/app.js (samt Namen und Notizen aus den Bahndaten)
// nach welt/seiten/schluessel.json. Nach jeder Textaenderung: node --expose-internals welt/schluessel.mjs (im Ordner site)
import { createRequire } from 'node:module';
import fs from 'node:fs';
const require = createRequire(import.meta.url), A = require('internal/deps/acorn/acorn/dist/acorn'), W = require('internal/deps/acorn/acorn-walk/dist/walk');
const lies = (f, typ) => A.parse(fs.readFileSync(f, 'utf8'), { ecmaVersion: 'latest', sourceType: typ });
const aus = {}, text = n => n && n.type === 'Literal' && typeof n.value === 'string' ? n.value : null;
const ruf = (menge, baum, namen, nr) => W.full(baum, n => { if (n.type === 'CallExpression' && namen.includes(n.callee.name)) {
  const s = text(n.arguments[nr]); if (s !== null) menge.add(s); else if (n.arguments[nr] && !['Identifier', 'MemberExpression', 'LogicalExpression'].includes(n.arguments[nr].type)) throw new Error('kein fester Text: Zeichen ' + n.start); } });
const werte = (menge, o) => o.properties.forEach(p => { const s = text(p.value); if (s !== null) menge.add(s); });
const eig = (o, k) => o.properties.find(p => (p.key.name ?? String(p.key.value)) === k);
function variablen(baum) { const v = {}; W.full(baum, n => { if (n.type === 'VariableDeclarator' && n.init && n.id.name && !(n.id.name in v)) v[n.id.name] = n.init; }); return v; }
{ // heute.js
  const b = lies('heute.js', 'script'), v = variablen(b), m = new Set();
  werte(m, eig(v.TX, 'en').value); eig(v.RICHTUNG, 'en').value.elements.forEach(e => m.add(e.value));
  for (const p of v.GERAETE.properties) m.add(text(eig(p.value, 'en').value));
  for (const e of v.DOPPEL.elements) m.add(text(e.elements[3]));
  for (const k of ['BESONDERS', 'DOPPEL_FARBE']) for (const p of v[k].properties) m.add(text(p.value.elements[1]));
  ruf(m, b, ['LT'], 2); ruf(m, b, ['t'], 1); ruf(m, b, ['tx'], 0);
  ['Mercury', 'Venus', 'Mars', 'Jupiter', 'Saturn', 'Uranus', 'Neptune', 'Io', 'Europa', 'Ganymede', 'Callisto'].forEach(s => m.add(s));
  aus.heute = [...m];
}
{ // sonne.js: ueb(de ? {…} : {…})
  const m = new Set(); W.full(lies('sonne.js', 'script'), n => { if (n.type === 'CallExpression' && n.callee.name === 'ueb') werte(m, n.arguments[0].alternate); }); aus.sonne = [...m];
}
{ // Sonnensystem
  const b = lies('sonnensystem/src/app.js', 'module'), m = new Set(); ruf(m, b, ['T', 'TW'], 1);
  W.full(b, n => { if (n.type === 'ObjectExpression') { const e = n.properties.find(p => p.key && p.key.name === 'en'); if (e && text(e.value)) m.add(text(e.value)); } });
  const D = ['../../data/sonnensystem/', '../../seite/sonnensystem/daten/'].find(d => fs.existsSync(d + 'koerper.json')), K = JSON.parse(fs.readFileSync(D + 'koerper.json')), M = JSON.parse(fs.readFileSync(D + 'missionen.json'));
  for (const x of [...K.monde, ...K.klein]) for (const k of ['en', 'notiz_en']) if (x[k]) m.add(x[k]);
  for (const x of M.missionen) m.add(x.en);
  ['Mercury', 'Venus', 'Earth', 'Mars', 'Jupiter', 'Saturn', 'Uranus', 'Neptune'].forEach(s => m.add(s));
  aus.sonnensystem = [...m];
}
{ // himmel.js: Bedienfeld (steuer) und Texte der Ansicht, die himmeltexte.json noch nicht hat; Schluessel bleiben die Kurznamen
  const b = lies('../tools/himmel/web/himmel.js', 'script'), h = {}, paar = o => Object.fromEntries(o.properties.filter(p => text(p.value) !== null).map(p => [p.key.name ?? p.key.value, text(p.value)]));
  W.full(b, n => { if (n.type === 'VariableDeclarator' && n.init && n.init.type === 'ObjectExpression') {
    if (n.id.name === 'T' && eig(n.init, 'en') && eig(eig(n.init, 'en').value, 'osuche')) h.steuer = paar(eig(n.init, 'en').value);
    if (n.id.name === 'HTXT') h.htxt = paar(eig(n.init, 'en').value); if (n.id.name === 'TXT') h.txt = paar(eig(n.init, 'en').value); } });
  const nur = (o, l) => Object.fromEntries(l.split(' ').map(k => { if (!o[k]) throw new Error('himmel.js ' + k); return [k, o[k]]; }));
  aus.steuer = h.steuer;
  aus.htxt = nur(h.htxt, 'netzA hor karte ziel huegel polar polarText fov auswahl massstab feldOk feldKam drehAz drehPar durchOben oZenit oNord biG durchUnten durch westl oestl');
  aus.txt = nur(h.txt, 'fotoQ foto');
  const o = lies('ort.js', 'script'); W.full(o, n => { if (n.type === 'VariableDeclarator' && n.id.name === 'T' && n.init.type === 'ConditionalExpression') aus.ort = paar(n.init.alternate.consequent); });
}
fs.writeFileSync('welt/seiten/schluessel.json', JSON.stringify(aus, null, 1) + '\n');
for (const k in aus) console.log(k, Object.keys(aus[k]).length);
