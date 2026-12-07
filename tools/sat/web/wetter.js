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
    keinDunkel2: "No astronomical darkness", seeing: "Seeing {s}/5 (estimate)", transp: "Transparency {t}/5",
    mond: "Moon {p} %", mondNeu: "New Moon", zu: "waxing", ab: "waning", mondGanz: "up all night", mondNie: "not up",
    mondAuf: "rises {a}", mondUnter: "sets {u}", mondVonBis: "up {a}–{u}", stunden: "Hour by hour",
    zeilen: {dunkel: "Darkness", mond: "Moon", hoch: "High clouds", mittel: "Mid clouds", tief: "Low clouds",
      gesamt: "Overall", seeing: "Seeing", transp: "Transparency"},
    kurz: {dunkel: "Dark", mond: "Moon", hoch: "High", mittel: "Mid", tief: "Low", gesamt: "Overall", seeing: "Seeing", transp: "Transp."},
    hell: "daylight", daemm: "twilight", fast: "nautical twilight", nacht: "astronomically dark",
    klar: "clear", teils: "partly cloudy", bewoelkt: "cloudy", zuHell: "still too bright",
    wolken: "{n} % covered", hoehe: "{h}° above the horizon", unterH: "below the horizon",
    legende: "Read from left (4 pm) to right (8 am). Darkness: yellow daylight or bright twilight, blue twilight, dark blue astronomically dark. Moon: bar height = altitude above the horizon. Clouds: bar height = share of the sky covered in that layer (high clouds are often thin veils). Overall: green clear, yellow broken clouds, grey cloudy; empty = still too bright to observe. Seeing (steadiness of the air) and transparency (clarity): 5 very good … 1 poor.",
    ampel: {gruen: "good", gelb: "fair", rot: "poor"}, uhr: "en-GB", heute: "Tonight", nacht2: "Night"
  } : {
    titel: "Beobachtungsnächte in {o}", stand: "Vorhersage vom {z}, alle 3 Stunden neu", laden: "Vorhersage wird geladen …",
    fehler: "Die Vorhersage konnte nicht geladen werden.", alt: "Die Vorhersage ist veraltet und wird nicht angezeigt.",
    keine: "Zurzeit keine Vorhersage.", unsicher: "unsicher", unsicherTitel: "Mehr als zwei Tage voraus: Die Vorhersage kann sich noch deutlich ändern.",
    dunkel: "Astronomisch dunkel {a}–{b}", keinDunkel: "Keine astronomische Dunkelheit; am dunkelsten {a}–{b}",
    keinDunkel2: "Keine astronomische Dunkelheit", seeing: "Seeing {s}/5 (Schätzung)", transp: "Transparenz {t}/5",
    mond: "Mond {p} %", mondNeu: "Neumond", zu: "zunehmend", ab: "abnehmend", mondGanz: "die ganze Nacht am Himmel",
    mondNie: "nicht am Himmel", mondAuf: "geht {a} auf", mondUnter: "geht {u} unter", mondVonBis: "am Himmel {a}–{u}",
    stunden: "Stunde für Stunde",
    zeilen: {dunkel: "Dunkelheit", mond: "Mond", hoch: "Hohe Wolken", mittel: "Mittlere Wolken", tief: "Tiefe Wolken",
      gesamt: "Gesamt", seeing: "Seeing", transp: "Transparenz"},
    kurz: {dunkel: "Dunkel", mond: "Mond", hoch: "Hoch", mittel: "Mittel", tief: "Tief", gesamt: "Gesamt", seeing: "Seeing", transp: "Transp."},
    hell: "Tag", daemm: "Dämmerung", fast: "nautische Dämmerung", nacht: "astronomisch dunkel",
    klar: "klar", teils: "Wolkenlücken", bewoelkt: "bewölkt", zuHell: "noch zu hell",
    wolken: "{n} % bedeckt", hoehe: "{h}° über dem Horizont", unterH: "unter dem Horizont",
    legende: "Von links (16 Uhr) nach rechts (8 Uhr) lesen. Dunkelheit: gelb Tag oder helle Dämmerung, blau Dämmerung, dunkelblau astronomisch dunkel. Mond: Balkenhöhe = Höhe über dem Horizont. Wolken: Balkenhöhe = bedeckter Anteil des Himmels in dieser Schicht (hohe Wolken sind oft dünne Schleier). Gesamt: grün klar, gelb Lücken, grau bewölkt; leer = noch zu hell zum Beobachten. Seeing (Ruhe der Luft) und Transparenz (Klarheit): 5 sehr gut … 1 schlecht.",
    ampel: {gruen: "gut", gelb: "mäßig", rot: "schlecht"}, uhr: "de-DE", heute: "Heute Nacht", nacht2: "Nacht"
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
    zeile("seeing", n.stunden.map(function (s) {
      return el("td", {"class": "w-note w-n" + (s.s || 0) + (s.fenster ? "" : " w-hellzeit")}, [s.s == null ? "–" : String(s.s)]);
    }));
    zeile("transp", n.stunden.map(function (s) {
      return el("td", {"class": "w-note w-n" + (s.tr || 0) + (s.fenster ? "" : " w-hellzeit")}, [s.tr == null ? "–" : String(s.tr)]);
    }));
    t.appendChild(body);
    return t;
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
    var teile = [dunkelText(n), mondText(n)];
    if (n.seeing != null) teile.push(ersetze(T.seeing, {s: n.seeing}));
    if (n.transparenz != null) teile.push(ersetze(T.transp, {t: n.transparenz}));
    var info = el("p", {"class": "w-info"}, [teile.join(" · ")]);
    var det = el("details", offen ? {open: ""} : {}, [el("summary", {}, [T.stunden]), el("div", {"class": "w-rollen"}, [tabelle(n)]),
      el("p", {"class": "sat-legende"}, [T.legende])]);
    return el("li", {"class": "w-nacht"}, [kopf, info, det]);
  }
  function zeige(ziel, d) {
    ziel.textContent = "";
    var o = d.ort || {};
    try { setzeZone(o.tz || "Europe/Berlin"); } catch (f) { setzeZone("Europe/Berlin"); }
    ziel.appendChild(el("h2", {}, [ersetze(T.titel, {o: EN ? o.name_en : o.name_de})]));
    if (!d.gueltig_bis || Date.parse(d.gueltig_bis) < Date.now()) { ziel.appendChild(el("p", {}, [T.alt])); return; }
    ziel.appendChild(el("p", {"class": "sat-stand"}, [ersetze(T.stand, {z: fStand.format(new Date(d.erzeugt))})]));
    var jetzt = Date.now();
    var naechte = (d.naechte || []).filter(function (n) { return Date.parse(n.ende) > jetzt; });
    if (!naechte.length) { ziel.appendChild(el("p", {}, [T.keine])); return; }
    var liste = el("ol", {"class": "w-naechte"});
    naechte.forEach(function (n, i) { liste.appendChild(nachtKarte(n, i, i === 0)); });
    ziel.appendChild(liste);
  }
  function start() {
    var ziel = document.getElementById("sat-wetter");
    if (!ziel) return;
    var quelle = new URL(ziel.getAttribute("data-quelle") || "wetter.json", document.baseURI).href;
    ziel.textContent = T.laden;
    fetch(quelle, {cache: "no-cache"})
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) { zeige(ziel, d); })
      .catch(function () { ziel.textContent = T.fehler; });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
