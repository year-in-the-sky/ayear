// Mock Year in the Sky: wenig Vanilla-JS. Alles Wichtige steht ohne JS im HTML.
const MON = ['Jan.', 'Feb.', 'März', 'Apr.', 'Mai', 'Juni', 'Juli', 'Aug.', 'Sep.', 'Okt.', 'Nov.', 'Dez.'];
const fmt = iso => { const d = new Date(iso); return d.getDate() + '. ' + MON[d.getMonth()]; };

// Vorführdatum (nur im Mock): echte Seite nimmt das heutige Datum
let MOCKDATUM = '2027-07-25';
try { MOCKDATUM = localStorage.getItem('mockdatum') || MOCKDATUM; } catch (e) { /* data:-Adresse: kein Speicher */ }
function heute() {
  const f = document.getElementById('vorfuehr');
  if (f && !f.value) f.value = MOCKDATUM;
  return MOCKDATUM;
}
document.addEventListener('change', ev => {
  if (ev.target.id !== 'vorfuehr' || !ev.target.value) return;
  MOCKDATUM = ev.target.value;
  try { localStorage.setItem('mockdatum', MOCKDATUM); } catch (e) { /* egal */ }
  if (document.getElementById('naechste-liste')) startseite();
});

function startseite() {
  const d = heute();
  const ol = document.getElementById('naechste-liste');
  ol.innerHTML = '';
  document.querySelectorAll('.jahre a.jetzt').forEach(a => { a.classList.remove('jetzt'); a.removeAttribute('aria-current'); });
  VORSCHAU.filter(x => x.t.slice(0, 10) >= d).slice(0, 3).forEach(x => {
    const li = document.createElement('li');
    li.innerHTML = `<time datetime="${x.t}">${fmt(x.t)}${x.t.endsWith('00:00') ? '' : ', ' + x.t.slice(11)}</time>` +
      `<a href="2027.html#e-${x.id}">${x.titel}</a> <span class="leise">· ${x.kiel}</span>`;
    ol.append(li);
  });
  if (!ol.children.length) ol.innerHTML = '<li>Keine weiteren Ereignisse 2027 im Mock.</li>';
  const n = MOCK.naechte.find(x => x.datum === d);
  const h = document.getElementById('heute');
  if (n) {
    const morgen = new Date(d); morgen.setDate(morgen.getDate() + 1);
    const pct = n.mond == null ? '' : Math.round(n.mond * 100) + ' % beleuchtet';
    const dunkel = n.beg ? `astronomisch dunkel ${n.beg}–${n.end}, ohne Mond ${String(n.dunkel).replace('.', ',')} h`
                         : 'keine astronomische Dunkelheit (Sonne bleibt über −18°)';
    const mond = [pct, n.mauf ? 'Mond auf ' + n.mauf : '', n.munter ? 'unter ' + n.munter : ''].filter(Boolean).join(', ');
    h.innerHTML = `<b>Heute Nacht</b> (${fmt(d).replace(/\.? .*/, '')}./${fmt(morgen.toISOString())}, Kiel): ${dunkel}. Mond ${mond}.`;
  }
  const j = document.querySelector(`.jahre a[data-jahr="${d.slice(0, 4)}"]`);
  if (j) { j.classList.add('jetzt'); j.setAttribute('aria-current', 'date'); }
}

function jahresseite() {
  heute();
  const form = document.getElementById('filter');
  const lis = [...document.querySelectorAll('.ereignisse > li')];
  const anwenden = () => {
    const typen = new Set([...form.querySelectorAll('[name=typ]:checked')].map(c => c.value));
    const nurKiel = document.getElementById('nurkiel').checked;
    let n = 0;
    lis.forEach(li => { const an = typen.has(li.dataset.typ) && (!nurKiel || li.dataset.kiel === '1'); li.hidden = !an; n += an; });
    document.querySelectorAll('.monat').forEach(s => s.hidden = !s.querySelector(':scope > ul > li:not([hidden])'));
    document.getElementById('treffer').textContent = n + ' von ' + lis.length + ' Ereignissen';
  };
  form.addEventListener('change', anwenden);
  form.addEventListener('reset', () => setTimeout(anwenden));
  anwenden();
  // Anker auf einen Eintrag: Filter lockern, Eintrag aufklappen
  const ziel = () => {
    const li = location.hash.startsWith('#e-') && document.querySelector(location.hash);
    if (!li) return;
    if (li.hidden) { form.reset(); setTimeout(anwenden); }
    li.querySelector('details').open = true;
  };
  window.addEventListener('hashchange', ziel); ziel();
  // Kalendereintrag aus den data-Attributen (UTC), ohne Server
  document.addEventListener('click', ev => {
    const b = ev.target.closest('[data-ics]');
    if (b) {
      const li = b.closest('li[data-t]');
      const t = new Date(li.dataset.t).toISOString().replace(/[-:]/g, '').slice(0, 15) + 'Z';
      const ics = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Year in the Sky//DE', 'BEGIN:VEVENT',
        'UID:' + li.id + '@year-in-the-sky.github.io', 'DTSTAMP:' + t, 'DTSTART:' + t, 'SUMMARY:' + li.dataset.titel,
        'URL:https://year-in-the-sky.github.io/2027/#' + li.id, 'END:VEVENT', 'END:VCALENDAR'].join('\r\n');
      const a = Object.assign(document.createElement('a'),
        {href: URL.createObjectURL(new Blob([ics], {type: 'text/calendar'})), download: li.id + '.ics'});
      a.click();
    }
    const k = ev.target.closest('[data-karte]');
    if (k) k.parentElement.innerHTML = 'Hier lädt die echte Seite Leaflet und die Karte (im Mock nicht).';
  });
}

function modulseite() {
  heute();
  const p = new URLSearchParams(location.search);
  const m = p.get('m');
  const txt = {
    himmel: ['Himmelsansicht', 'Modul der Session „Himmelskarten“: Himmel für Zeit und Ort aus der Adresse, Kiel vorbelegt, Standort frei wählbar, Rotlicht-Schalter. Seite /himmel/.'],
    interaktiv: ['Planeten und Mond 2027 interaktiv', 'Modul der Session „Planeten- und Mond-Diagramme“ (Prototyp steht): Sichtbarkeit der Planeten, Mond und Dämmerung je Nacht, Daten aus WEB_KIELSTW_2027.json (328 KB, gzip ~130 KB). Seite /2027/interaktiv/.'],
  }[m] || ['Modul', ''];
  (document.getElementById('modtext').closest('[data-seite]') || document).querySelector('h1').textContent = txt[0];
  document.getElementById('modtext').textContent = txt[1];
  document.getElementById('param').textContent = location.search || '(keine)';
}
