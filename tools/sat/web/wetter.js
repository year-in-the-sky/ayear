/* Year in the Sky – Beobachtungsnächte (/sat/). Liest wetter.json vom eigenen Server, ruft keine fremden Dienste auf.
   <div id="sat-wetter" data-quelle="wetter.json"></div> */
(function () {
  "use strict";
  var EN = (document.documentElement.lang || "de").slice(0, 2) === "en";
  var T = EN ? {
    titel: "Observing nights over {o}", stand: "Forecast of {z}, updated every 3 hours", laden: "Loading the forecast …",
    fehler: "The forecast could not be loaded.", alt: "The forecast is out of date and is not shown.",
    keine: "No forecast available at the moment.", unsicher: "uncertain", unsicherTitel: "More than two days ahead: the forecast may still change considerably.",
    dunkel: "Astronomically dark {a}–{b}", keinDunkel: "No astronomical darkness; darkest from {a} to {b}",
    keinDunkel2: "No astronomical darkness", seeing: "seeing {s}/5 (estimate)", transp: "transparency {t}/5",
    mittelIn: "Typical {a}–{b}: ", mittelNacht: "Typical for the night: ",
    mond: "Moon {p} %", mondNeu: "New Moon", zu: "waxing", ab: "waning", mondGanz: "up all night", mondNie: "not up",
    mondAuf: "rises {a}", mondUnter: "sets {u}", mondVonBis: "up {a}–{u}", stunden: "Hour by hour",
    zeilen: {dunkel: "Darkness", mond: "Moon", hoch: "High clouds", mittel: "Mid clouds", tief: "Low clouds",
      gesamt: "Sky clear?", seeing: "Seeing", transp: "Transparency"},
    kurz: {dunkel: "Dark", mond: "Moon", hoch: "☁ high", mittel: "☁ mid", tief: "☁ low", gesamt: "Clear?", seeing: "Seeing", transp: "Transp."},
    hell: "light (day or bright twilight)", daemm: "twilight", fast: "nautical twilight", nacht: "astronomically dark",
    klar: "clear", teils: "partly cloudy", bewoelkt: "cloudy", zuHell: "still too bright",
    wolken: "{n} % covered", hoehe: "{h}° above the horizon", unterH: "below the horizon",
    legendeTitel: "How to read the hour-by-hour tables",
    legende: ["Read from left (4 pm) to right (8 am); each column is one hour, “22” means 22:00–23:00.",
      "Darkness: yellow light (day or bright twilight), blue twilight, dark blue astronomically dark.",
      "Moon: bar height = altitude above the horizon; empty = the Moon is below the horizon.",
      "Clouds (☁): bar height = share of the sky covered in that layer, not the height of the clouds. High clouds are often thin veils.",
      "Sky clear?: clouds only. Green ✓ clear, yellow ~ broken clouds, red ✕ cloudy; dashed = still too bright to observe.",
      "Seeing (steadiness of the air, for Moon and planets) and transparency (clarity, for faint objects): 5 very good … 1 poor. They only help where the sky is clear. Hours that are still too bright have a neutral background without colour."],
    ampel: {gruen: "good", gelb: "fair", rot: "poor"}, uhr: "en-GB", heute: "Tonight", nacht2: "Night",
    pl: "Aurora", plAmpel: {gruen: "worth a look", gelb: "possible", rot: "clouded out", keins: "not expected"},
    plKp: "Kp {k} ({a})", kpArt: {gemessen: "measured", geschaetzt: "estimated", vorhergesagt: "forecast"},
    plHimmel: "show in the sky view", plJetzt: "Aurora right now (estimate)",
    plJetztSt: ["not above the horizon at the moment", "possible, mostly in photos", "worth a look"],
    plQuelle: "NOAA short-term forecast (OVATION) for {z}, valid for about an hour.",
    plWind: "Solar wind: magnetic field Bz {b} nT ({r}), speed {v} km/s.", plSued: "points south, favours aurora", plNord: "points north, rather unfavourable",
    plWolken: "Low or mid-level clouds are forecast for this hour.", plFehler: "Direction about ±10°, height ±5–⁠10°.",
    plErkl: "What do Kp and the aurora line mean?", plSchaetz: "estimate", plWolkenArt: "For aurora only low and mid-level clouds count; thin high veils usually let it through."
  } : {
    titel: "Beobachtungsnächte in {o}", stand: "Vorhersage vom {z}, alle 3 Stunden neu", laden: "Vorhersage wird geladen …",
    fehler: "Die Vorhersage konnte nicht geladen werden.", alt: "Die Vorhersage ist veraltet und wird nicht angezeigt.",
    keine: "Zurzeit keine Vorhersage.", unsicher: "unsicher", unsicherTitel: "Mehr als zwei Tage voraus: Die Vorhersage kann sich noch deutlich ändern.",
    dunkel: "Astronomisch dunkel {a}–{b}", keinDunkel: "Keine astronomische Dunkelheit; am dunkelsten {a}–{b}",
    keinDunkel2: "Keine astronomische Dunkelheit", seeing: "Seeing {s}/5 (Schätzung)", transp: "Transparenz {t}/5",
    mittelIn: "Typisch {a}–{b}: ", mittelNacht: "Typisch für die Nacht: ",
    mond: "Mond {p} %", mondNeu: "Neumond", zu: "zunehmend", ab: "abnehmend", mondGanz: "die ganze Nacht am Himmel",
    mondNie: "nicht am Himmel", mondAuf: "geht {a} auf", mondUnter: "geht {u} unter", mondVonBis: "am Himmel {a}–{u}",
    stunden: "Stunde für Stunde",
    zeilen: {dunkel: "Dunkelheit", mond: "Mond", hoch: "Hohe Wolken", mittel: "Mittlere Wolken", tief: "Tiefe Wolken",
      gesamt: "Himmel frei?", seeing: "Seeing", transp: "Transparenz"},
    kurz: {dunkel: "Dunkel", mond: "Mond", hoch: "☁ hoch", mittel: "☁ mittel", tief: "☁ tief", gesamt: "Frei?", seeing: "Seeing", transp: "Transp."},
    hell: "hell (Tag oder helle Dämmerung)", daemm: "Dämmerung", fast: "nautische Dämmerung", nacht: "astronomisch dunkel",
    klar: "klar", teils: "Wolkenlücken", bewoelkt: "bewölkt", zuHell: "noch zu hell",
    wolken: "{n} % bedeckt", hoehe: "{h}° über dem Horizont", unterH: "unter dem Horizont",
    legendeTitel: "So liest man die Stundentabellen",
    legende: ["Von links (16 Uhr) nach rechts (8 Uhr) lesen; jede Spalte ist eine Stunde, „22“ heißt 22 bis 23 Uhr.",
      "Dunkelheit: gelb hell (Tag oder helle Dämmerung), blau Dämmerung, dunkelblau astronomisch dunkel.",
      "Mond: Balkenhöhe = Höhe über dem Horizont; leer = der Mond steht unter dem Horizont.",
      "Wolken (☁): Balkenhöhe = bedeckter Anteil des Himmels in dieser Schicht, nicht die Höhe der Wolken. Hohe Wolken sind oft dünne Schleier.",
      "Himmel frei?: nur die Wolken. Grün ✓ klar, gelb ~ Lücken, rot ✕ bewölkt; gestrichelt = noch zu hell zum Beobachten.",
      "Seeing (Ruhe der Luft, für Mond und Planeten) und Transparenz (Klarheit, für lichtschwache Objekte): 5 sehr gut … 1 schlecht. Sie helfen nur, wo der Himmel frei ist. Stunden, die noch zu hell sind, haben einen neutralen Hintergrund ohne Farbe."],
    ampel: {gruen: "gut", gelb: "mäßig", rot: "schlecht"}, uhr: "de-DE", heute: "Heute Nacht", nacht2: "Nacht",
    pl: "Polarlicht", plAmpel: {gruen: "lohnt sich", gelb: "möglich", rot: "verdeckt", keins: "nicht zu erwarten"},
    plKp: "Kp {k} ({a})", kpArt: {gemessen: "gemessen", geschaetzt: "geschätzt", vorhergesagt: "Vorhersage"},
    plHimmel: "in der Himmelsansicht zeigen", plJetzt: "Polarlicht jetzt (Schätzung)",
    plJetztSt: ["zurzeit nicht über dem Horizont", "möglich, eher auf Fotos", "lohnt sich"],
    plQuelle: "Kurzfristvorhersage von NOAA (OVATION) für {z}, gilt etwa eine Stunde.",
    plWind: "Sonnenwind: Magnetfeld Bz {b} nT ({r}), Geschwindigkeit {v} km/s.", plSued: "zeigt nach Süden, begünstigt Polarlicht", plNord: "zeigt nach Norden, eher ungünstig",
    plWolken: "Für diese Stunde sind tiefe oder mittlere Wolken vorhergesagt.", plFehler: "Richtung etwa ±10°, Höhe ±5–⁠10°.",
    plErkl: "Was bedeuten Kp und die Polarlicht-Zeile?", plSchaetz: "Schätzung", plWolkenArt: "Für Polarlicht zählen nur tiefe und mittlere Wolken; dünne hohe Schleier lassen es meist durch."
  };
  var NBSP = " ";
  var fUhr, fTag, fStand, fStunde;
  function setzeZone(z) {
    fUhr = new Intl.DateTimeFormat(T.uhr, {timeZone: z, hour: "2-digit", minute: "2-digit"});
    fStunde = new Intl.DateTimeFormat("de-DE", {timeZone: z, hour: "numeric"});
    fTag = new Intl.DateTimeFormat(T.uhr, {timeZone: z, weekday: "short", day: "numeric", month: "short"});
    fStand = new Intl.DateTimeFormat(T.uhr, {timeZone: z, day: "numeric", month: "short", hour: "2-digit", minute: "2-digit"});
  }
  setzeZone("Europe/Berlin");
  function el(tag, attr, kinder) {
    var e = document.createElement(tag);
    Object.keys(attr || {}).forEach(function (k) { if (attr[k] != null) e.setAttribute(k, attr[k]); });
    (kinder || []).forEach(function (c) { if (c != null) e.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return e;
  }
  function ersetze(s, w) { return s.replace(/\{(\w)\}/g, function (_, k) { return w[k]; }); }
  function uhr(iso) { return fUhr.format(new Date(iso)); }
  function stunde(iso) { return +fStunde.format(new Date(iso)).replace(/\D/g, ""); }

  function dunkelText(n) {
    if (n.dunkel && n.dunkel.ab && n.dunkel.bis) return ersetze(T.dunkel, {a: uhr(n.dunkel.ab), b: uhr(n.dunkel.bis)});
    if (n.nautisch && n.nautisch.ab && n.nautisch.bis) return ersetze(T.keinDunkel, {a: uhr(n.nautisch.ab), b: uhr(n.nautisch.bis)});
    return T.keinDunkel2;
  }
  function mondText(n) {
    var m = n.mond, p = Math.round(m.licht * 100);
    var kopf = p < 3 ? T.mondNeu : ersetze(T.mond, {p: p}) + " (" + (m.zunehmend ? T.zu : T.ab) + ")";
    var hoch = n.stunden.map(function (s) { return s.mond > 0; });
    var w;
    if (!m.auf && !m.unter) w = hoch[0] ? T.mondGanz : T.mondNie;
    else if (m.auf && m.unter && m.auf < m.unter) w = ersetze(T.mondVonBis, {a: uhr(m.auf), u: uhr(m.unter)});
    else if (m.auf && m.unter) w = ersetze(T.mondUnter, {u: uhr(m.unter)}) + ", " + ersetze(T.mondAuf, {a: uhr(m.auf)});
    else if (m.auf) w = ersetze(T.mondAuf, {a: uhr(m.auf)});
    else w = ersetze(T.mondUnter, {u: uhr(m.unter)});
    return kopf + ", " + w;
  }
  function dunkelKlasse(h) {
    return h >= -6 ? ["w-hell", T.hell] : h >= -12 ? ["w-daemm", T.daemm] : h >= -18 ? ["w-fast", T.fast] : ["w-astro", T.nacht];
  }
  function balken(anteil, klasse, titel) {
    var td = el("td", {title: titel});
    var b = el("span", {"class": "w-balken " + klasse});
    b.style.height = Math.max(0, Math.min(100, anteil)) + "%";
    td.appendChild(b);
    td.appendChild(el("span", {"class": "w-sr"}, [titel]));
    return td;
  }
  function tabelle(n) {
    var t = el("table", {"class": "w-tabelle"});
    var kopf = el("tr", {}, [el("th", {scope: "col"}, [el("span", {"class": "w-sr"}, [EN ? "Hour" : "Stunde"])])]);
    n.stunden.forEach(function (s, i) {
      var h = stunde(s.t);
      kopf.appendChild(el("th", {scope: "col", "class": i % 2 ? "w-ungerade" : null}, [String(h)]));
    });
    t.appendChild(el("thead", {}, [kopf]));
    var body = el("tbody");
    function zeile(schl, zellen) {
      var th = el("th", {scope: "row"}, [el("span", {"class": "w-lang"}, [T.zeilen[schl]]), el("span", {"class": "w-kurz", "aria-hidden": "true"}, [T.kurz[schl]])]);
      body.appendChild(el("tr", {"class": "w-z-" + schl}, [th].concat(zellen)));
    }
    zeile("dunkel", n.stunden.map(function (s) {
      var k = dunkelKlasse(s.sonne);
      return el("td", {"class": k[0], title: k[1]}, [el("span", {"class": "w-sr"}, [k[1]])]);
    }));
    zeile("mond", n.stunden.map(function (s) {
      return balken(s.mond > 0 ? Math.max(8, s.mond / 60 * 100) : 0, "w-mond",
        s.mond > 0 ? ersetze(T.hoehe, {h: Math.round(s.mond)}) : T.unterH);
    }));
    [["hoch", 2], ["mittel", 1], ["tief", 0]].forEach(function (z) {
      zeile(z[0], n.stunden.map(function (s) {
        var v = s.w ? s.w[z[1]] : null;
        return v == null ? el("td", {}, ["–"]) : balken(v, "w-wolke", ersetze(T.wolken, {n: v}));
      }));
    });
    zeile("gesamt", n.stunden.map(function (s) {
      if (!s.fenster) return el("td", {"class": "w-leer", title: T.zuHell}, [el("span", {"class": "w-sr"}, [T.zuHell])]);
      var k = s.himmel === "klar" ? ["w-klar", T.klar, "✓"] : s.himmel === "teils" ? ["w-teils", T.teils, "~"] : ["w-zu", T.bewoelkt, "✕"];
      return el("td", {"class": k[0], title: k[1]}, [el("span", {"aria-hidden": "true"}, [k[2]]), el("span", {"class": "w-sr"}, [k[1]])]);
    }));
    // noch zu helle Stunden: Zahl in voller Schrift, aber ohne Farbe (zaehlt nicht fuer die Bewertung)
    zeile("seeing", n.stunden.map(function (s) {
      return el("td", {"class": "w-note " + (s.fenster ? "w-n" + (s.s || 0) : "w-hellzeit")}, [s.s == null ? "–" : String(s.s)]);
    }));
    zeile("transp", n.stunden.map(function (s) {
      return el("td", {"class": "w-note " + (s.fenster ? "w-n" + (s.tr || 0) : "w-hellzeit")}, [s.tr == null ? "–" : String(s.tr)]);
    }));
    t.appendChild(body);
    return t;
  }
  // Polarlicht: Link in die Himmelsansicht (Horizont, Blick zur Mitte des Bandes, Zeit der besten Stunde)
  var ORT_ID = "kiel";
  function himmelLink(zeit, g) {
    var q = "?ort=" + encodeURIComponent(ORT_ID) + "&t=" + encodeURIComponent(zeit) + "&ansicht=horizont&az=" +
      Math.round(g.zenit || g.breite >= 300 ? 0 : g.az_mitte) + "&alt=15&polarlicht=1";
    return el("a", {href: (EN ? "/en/himmel/" : "/himmel/") + q}, [T.plHimmel]);
  }
  function kpText(k, art) {
    return ersetze(T.plKp, {k: (Math.round(k * 3) / 3).toFixed(1).replace(".0", "").replace(".", EN ? "." : ","), a: T.kpArt[art] || art});
  }
  function plZeile(p, wetterAmpel) {
    if (!p) return null;
    var zeichen = {gruen: "✓", gelb: "~", rot: "✕", keins: "–"}[p.ampel] || "";
    var satz = EN ? p.satz_en : p.satz_de;
    var kinder = [el("span", {"class": "w-pl-titel"}, [T.pl + " (", el("a", {href: "#polarlicht"}, [T.plSchaetz]), "): "])];
    if (p.ampel === "keins") {
      kinder.push(satz);
      return el("p", {"class": "w-info w-pl w-pl-keins"}, kinder);
    }
    kinder.push(el("span", {"class": "w-ampel w-klein w-" + p.ampel, title: T.plAmpel[p.ampel]},
      [el("span", {"class": "w-punkt", "aria-hidden": "true"}, [zeichen]), el("span", {"class": "w-sr"}, [T.plAmpel[p.ampel] + ": "]), satz]));
    var rest = [];
    if (p.kp != null) rest.push(kpText(p.kp, p.kp_art));
    // Kp und Link als eigener Block: bricht als Ganzes um, ohne Trennpunkt am Zeilenanfang
    var zusatz = el("span", {"class": "w-pl-zusatz"}, [rest.join(" · ")]);
    if (p.geometrie && p.zeit && p.ampel !== "rot") {
      if (rest.length) zusatz.appendChild(document.createTextNode(" · "));
      zusatz.appendChild(himmelLink(p.zeit, p.geometrie));
    }
    kinder.push(zusatz);
    // Wetter-Ampel schlechter als die Polarlicht-Ampel: liegt fast immer an hohen Schleiern
    if (wetterAmpel !== "gruen" && (p.ampel === "gruen" || p.ampel === "gelb"))
      kinder.push(el("span", {"class": "w-pl-zusatz w-pl-hinweis"}, [T.plWolkenArt]));
    return el("p", {"class": "w-info w-pl"}, kinder);
  }
  function plJetzt(j, w) {
    var st = j.stufe || 0, kl = ["keins", "gelb", "gruen"][st];
    var kopf = el("h3", {"class": "w-kopf"}, [el("span", {"class": "w-tag"}, [T.plJetzt]), " ",
      el("span", {"class": "w-ampel w-" + kl}, [el("span", {"class": "w-punkt", "aria-hidden": "true"}, [["–", "~", "✓"][st]]),
        T.plJetztSt[st] + (j.geometrie && st ? ": " + (EN ? j.text_en : j.text_de) : "")])]);
    var zeilen = [ersetze(T.plQuelle, {z: uhr(j.vorhersage)})];
    if (j.kp != null) zeilen.push(kpText(j.kp, j.kp_art) + ".");
    var sw = j.sonnenwind || {};
    if (sw.bz != null && sw.v != null)
      zeilen.push(ersetze(T.plWind, {b: String(Math.round(sw.bz)).replace("-", "−"), r: sw.bz < 0 ? T.plSued : T.plNord, v: Math.round(sw.v)}));
    // tiefe/mittlere Wolken der laufenden Stunde aus wetter.json
    var jetzt = Date.now(), bew = false;
    (w.naechte || []).forEach(function (n) { (n.stunden || []).forEach(function (s) {
      var t = Date.parse(s.t);
      if (t <= jetzt && jetzt < t + 3600e3 && s.w && (1 - s.w[0] / 100) * (1 - s.w[1] / 100) < 0.5) bew = true; }); });
    if (bew) zeilen.push(T.plWolken);
    if (st) zeilen.push(T.plFehler);
    var info = el("p", {"class": "w-info"}, [zeilen.join(" ") + " "]);
    if (j.geometrie && st) info.appendChild(himmelLink(new Date().toISOString().slice(0, 16) + "Z", j.geometrie));
    return el("div", {"class": "w-pl-jetzt"}, [kopf, info]);
  }
  function nachtKarte(n, i, offen) {
    var beginn = new Date(n.beginn), ende = new Date(new Date(n.ende) - 3600e3);
    var tag = fTag.format(beginn) + " → " + fTag.format(ende);
    var zeichen = {gruen: "✓", gelb: "~", rot: "✕"}[n.ampel] || "";
    var ampel = el("span", {"class": "w-ampel w-" + n.ampel, title: (EN ? "Rating: " : "Einschätzung: ") + T.ampel[n.ampel]},
      [el("span", {"class": "w-punkt", "aria-hidden": "true"}, [zeichen]),
       el("span", {"class": "w-sr"}, [T.ampel[n.ampel] + ": "]), EN ? n.satz_en : n.satz_de]);
    var kopf = el("h3", {"class": "w-kopf"}, [el("span", {"class": "w-tag"}, [(i === 0 ? T.heute + " · " : "") + tag]), " ", ampel]);
    if (n.unsicher) kopf.appendChild(el("span", {"class": "sat-vorl", title: T.unsicherTitel}, [T.unsicher]));
    var info = el("p", {"class": "w-info"}, [dunkelText(n) + " · " + mondText(n)]);
    // Seeing und Transparenz: Median im besten Abschnitt (aus wetter.py), sonst ueber die dunklen Stunden
    var werte = [];
    if (n.seeing != null) werte.push(ersetze(T.seeing, {s: n.seeing}));
    if (n.transparenz != null) werte.push(ersetze(T.transp, {t: n.transparenz}));
    var info2 = werte.length ? el("p", {"class": "w-info"}, [(n.beste ? ersetze(T.mittelIn, {a: uhr(n.beste.von), b: uhr(n.beste.bis)})
      : T.mittelNacht) + werte.join(", ")]) : null;
    var det = el("details", offen ? {open: ""} : {}, [el("summary", {}, [T.stunden]), el("div", {"class": "w-rollen"}, [tabelle(n)])]);
    return el("li", {"class": "w-nacht"}, [kopf, info, info2, plZeile(n.polarlicht, n.ampel), det]);
  }
  function zeige(ziel, d, pl) {
    ziel.textContent = "";
    var o = d.ort || {};
    try { setzeZone(o.tz || "Europe/Berlin"); } catch (f) { setzeZone("Europe/Berlin"); }
    if (o.id) ORT_ID = o.id;
    ziel.appendChild(el("h2", {}, [ersetze(T.titel, {o: EN ? o.name_en : o.name_de})]));
    if (!d.gueltig_bis || Date.parse(d.gueltig_bis) < Date.now()) { ziel.appendChild(el("p", {}, [T.alt])); return; }
    ziel.appendChild(el("p", {"class": "sat-stand"}, [ersetze(T.stand, {z: fStand.format(new Date(d.erzeugt))})]));
    var jetzt = Date.now();
    var naechte = (d.naechte || []).filter(function (n) { return Date.parse(n.ende) > jetzt; });
    if (!naechte.length) { ziel.appendChild(el("p", {}, [T.keine])); return; }
    if (pl && pl.jetzt && Date.parse(pl.jetzt.gueltig_bis) > jetzt) ziel.appendChild(plJetzt(pl.jetzt, d));
    var liste = el("ol", {"class": "w-naechte"});
    naechte.forEach(function (n, i) { liste.appendChild(nachtKarte(n, i, i === 0)); });
    ziel.appendChild(liste);
    // eine gemeinsame Legende fuer alle Stundentabellen
    ziel.appendChild(el("h3", {"class": "w-legtitel"}, [T.legendeTitel]));
    ziel.appendChild(el("ul", {"class": "sat-legende w-legende"}, T.legende.map(function (z) { return el("li", {}, [z]); })));
    if (naechte.some(function (n) { return n.polarlicht; }))
      ziel.appendChild(el("p", {"class": "sat-legende"}, [el("a", {href: "#polarlicht"}, [T.plErkl])]));
  }
  function start() {
    var ziel = document.getElementById("sat-wetter");
    if (!ziel) return;
    var quelle = new URL(ziel.getAttribute("data-quelle") || "wetter.json", document.baseURI).href;
    ziel.textContent = T.laden;
    // Polarlicht (Band und Kurzfristteil) liegt daneben; fehlt die Datei, bleibt es bei der Zeile aus wetter.json
    var plQuelle = quelle.replace(/wetter\.json(\?.*)?$/, "polarlicht.json");
    var pl = fetch(plQuelle, {cache: "no-cache"}).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; });
    fetch(quelle, {cache: "no-cache"})
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) { return pl.then(function (p) { zeige(ziel, d, p); }); })
      .catch(function () { ziel.textContent = T.fehler; });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
