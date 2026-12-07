/* Year in the Sky – Beobachtungsnächte (/sat/). Liest wetter.json, polarlicht.json und weltraum.json vom eigenen Server;
   nur der Sonnenwind kommt live und direkt von NOAA SWPC (services.swpc.noaa.gov, alle 60 s).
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
    plJetztSt: ["not above the horizon at the moment", "possible, mostly in photos", "worth a look"], plJetztBew: "possible, but cloudy",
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
    plJetztSt: ["zurzeit nicht über dem Horizont", "möglich, eher auf Fotos", "lohnt sich"], plJetztBew: "möglich, aber bewölkt",
    plQuelle: "Kurzfristvorhersage von NOAA (OVATION) für {z}, gilt etwa eine Stunde.",
    plWind: "Sonnenwind: Magnetfeld Bz {b} nT ({r}), Geschwindigkeit {v} km/s.", plSued: "zeigt nach Süden, begünstigt Polarlicht", plNord: "zeigt nach Norden, eher ungünstig",
    plWolken: "Für diese Stunde sind tiefe oder mittlere Wolken vorhergesagt.", plFehler: "Richtung etwa ±10°, Höhe ±5–⁠10°.",
    plErkl: "Was bedeuten Kp und die Polarlicht-Zeile?", plSchaetz: "Schätzung", plWolkenArt: "Für Polarlicht zählen nur tiefe und mittlere Wolken; dünne hohe Schleier lassen es meist durch."
  };
  var NBSP = " ";
  var fUhr, fTag, fStand, fStunde, fSek;
  function setzeZone(z) {
    fUhr = new Intl.DateTimeFormat(T.uhr, {timeZone: z, hour: "2-digit", minute: "2-digit"});
    fStunde = new Intl.DateTimeFormat("de-DE", {timeZone: z, hour: "numeric"});
    fSek = new Intl.DateTimeFormat(T.uhr, {timeZone: z, hour: "2-digit", minute: "2-digit", second: "2-digit"});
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
    // tiefe/mittlere Wolken der laufenden Stunde aus wetter.json: dann rot wie in der Nachtzeile, nicht gruen
    var jetzt = Date.now(), bew = false;
    (w.naechte || []).forEach(function (n) { (n.stunden || []).forEach(function (s) {
      var t = Date.parse(s.t);
      if (t <= jetzt && jetzt < t + 3600e3 && s.w && (1 - s.w[0] / 100) * (1 - s.w[1] / 100) < 0.5) bew = true; }); });
    var rot = bew && st > 0;
    var kopf = el("h3", {"class": "w-kopf"}, [el("span", {"class": "w-tag"}, [T.plJetzt]), " ",
      el("span", {"class": "w-ampel w-" + (rot ? "rot" : kl)}, [el("span", {"class": "w-punkt", "aria-hidden": "true"}, [rot ? "✕" : ["–", "~", "✓"][st]]),
        (rot ? T.plJetztBew : T.plJetztSt[st]) + (j.geometrie && st ? ": " + (EN ? j.text_en : j.text_de) : "")])]);
    var zeilen = [ersetze(T.plQuelle, {z: uhr(j.vorhersage)})];
    if (j.kp != null) zeilen.push(kpText(j.kp, j.kp_art) + ".");
    // Sonnenwind steht live im Kasten darunter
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
    if (!d.gueltig_bis || Date.parse(d.gueltig_bis) < Date.now()) { ziel.appendChild(el("p", {}, [T.alt])); if (SW.box) ziel.appendChild(SW.box); return; }
    ziel.appendChild(el("p", {"class": "sat-stand"}, [ersetze(T.stand, {z: fStand.format(new Date(d.erzeugt))})]));
    var jetzt = Date.now();
    var naechte = (d.naechte || []).filter(function (n) { return Date.parse(n.ende) > jetzt; });
    if (!naechte.length) { ziel.appendChild(el("p", {}, [T.keine])); if (SW.box) ziel.appendChild(SW.box); return; }
    if (pl && pl.jetzt && Date.parse(pl.jetzt.gueltig_bis) > jetzt) ziel.appendChild(plJetzt(pl.jetzt, d));
    if (SW.box) ziel.appendChild(SW.box);
    var liste = el("ol", {"class": "w-naechte"});
    naechte.forEach(function (n, i) { liste.appendChild(nachtKarte(n, i, i === 0)); });
    ziel.appendChild(liste);
    // eine gemeinsame Legende fuer alle Stundentabellen
    ziel.appendChild(el("h3", {"class": "w-legtitel"}, [T.legendeTitel]));
    ziel.appendChild(el("ul", {"class": "sat-legende w-legende"}, T.legende.map(function (z) { return el("li", {}, [z]); })));
    if (naechte.some(function (n) { return n.polarlicht; }))
      ziel.appendChild(el("p", {"class": "sat-legende"}, [el("a", {href: "#polarlicht"}, [T.plErkl])]));
  }
  // ------------------------------------------------------------------ Sonnenwind live (direkt von NOAA, alle 60 s)
  // Hauptquelle: an die Erde propagierter Sonnenwind der letzten Stunde (mit Ankunftszeit); Ausweichquelle: RTSW-Minutenwerte
  // (nur die aktive Sonde); zuletzt der Stand des eigenen Servers (weltraum.json, alle 30 min). Ohne Daten bleibt die Seite heil.
  var S = EN ? {
    titel: "Solar wind now (live from NOAA)", guenstig: "favourable for aurora", ruhig: "quiet", keine: "no current data",
    unklar: "cannot be rated yet", unklarText: "Too few measurements in the last 20 minutes for a rating.",
    getrennt: "Bz measured {b}, speed {v}.",
    ohneBz: "The magnetic field (Bz) is missing in the current data, so there is no rating.",
    ohneV: "The speed is missing in the current data, so there is no rating.",
    messung: "Measured {m} near the Sun–Earth point L1, reaches Earth about {a}.",
    messungOhne: "Measured {m} near the Sun–Earth point L1.",
    werte: "Bz {b}\u00a0nT ({r}), Bt {t}\u00a0nT, speed {v}\u00a0km/s, density {n}\u00a0/cm³.",
    sued: "south", nord: "north",
    verlauf: "Bz over the last hour, from {a} (left) to {b} (right). Solid line 0\u00a0nT, dashed −5\u00a0nT; lower = further south. Gaps mean missing data.", spanne: "Speed in the last hour {a}{b}\u00a0km/s.",
    erkl: "“Favourable” means: for about 20 minutes Bz has been below −5\u00a0nT and the speed above 500\u00a0km/s. This can strengthen the aurora over the next half hour to hour, but it is not a forecast of what you will see. Over northern Germany a strong storm is needed as well; whether the aurora may be visible here is shown in the aurora line further down.",
    abruf: "Checked {u}, updated every 60\u00a0s.", quelleProp: "Source: NOAA SWPC, solar wind propagated to Earth.",
    quelleRtsw: "Source: NOAA SWPC real-time solar wind (arrival estimated from the speed).",
    quelleServer: "Source: copy on our own server of {u} (the direct request failed).",
    alt: "Caution: the latest complete measurement is from {m}, more than 15 minutes ago. The values are not current, so there is no rating.",
    fehler: "The solar wind could not be loaded right now. A new attempt follows in 60\u00a0s.",
    hp: "Hp30 (GFZ Potsdam, half-hourly, provisional): {w} for {a}–{b}; highest value in the last 3 hours {x}. As of {u}.",
    hpAlt: "Hp30 (GFZ Potsdam): no current value (last one for {a}).",
    hpErkl: "What is Hp30?"
  } : {
    titel: "Sonnenwind jetzt (live von NOAA)", guenstig: "günstig für Polarlicht", ruhig: "ruhig", keine: "keine aktuellen Daten",
    unklar: "nicht beurteilbar", unklarText: "Für eine Einstufung gibt es in den letzten 20 Minuten zu wenige Messwerte.",
    getrennt: "Bz gemessen {b}, Geschwindigkeit {v}.",
    ohneBz: "In den aktuellen Daten fehlt das Magnetfeld (Bz), deshalb gibt es keine Einstufung.",
    ohneV: "In den aktuellen Daten fehlt die Geschwindigkeit, deshalb gibt es keine Einstufung.",
    messung: "Gemessen {m} nahe dem Punkt L1 zwischen Sonne und Erde, erreicht die Erde etwa {a}.",
    messungOhne: "Gemessen {m} nahe dem Punkt L1 zwischen Sonne und Erde.",
    werte: "Bz {b}\u00a0nT ({r}), Bt {t}\u00a0nT, Geschwindigkeit {v}\u00a0km/s, Dichte {n}\u00a0/cm³.",
    sued: "Süd", nord: "Nord",
    verlauf: "Bz in der letzten Stunde, von {a} (links) bis {b} (rechts). Durchgezogen 0\u00a0nT, gestrichelt −5\u00a0nT; je tiefer, desto südlicher. Lücken: keine Messwerte.", spanne: "Geschwindigkeit in der letzten Stunde {a}{b}\u00a0km/s.",
    erkl: "„Günstig“ heißt: Seit etwa 20 Minuten liegt Bz unter −5\u00a0nT und die Geschwindigkeit über 500\u00a0km/s. Das kann das Polarlicht in der folgenden halben bis ganzen Stunde verstärken, ist aber keine Vorhersage, ob man es sieht. Über Norddeutschland braucht es außerdem einen starken Sturm; ob Polarlicht hier sichtbar sein kann, zeigt die Polarlicht-Zeile weiter unten.",
    abruf: "Abgefragt {u}, alle 60\u00a0s neu.", quelleProp: "Quelle: NOAA SWPC, zur Erde propagierter Sonnenwind.",
    quelleRtsw: "Quelle: NOAA SWPC, Echtzeit-Sonnenwind (Ankunft aus der Geschwindigkeit geschätzt).",
    quelleServer: "Quelle: Kopie auf unserem Server von {u} (der direkte Abruf klappte nicht).",
    alt: "Achtung: Die letzte vollständige Messung ist von {m}, also älter als 15 Minuten. Die Werte sind nicht aktuell, deshalb gibt es keine Einstufung.",
    fehler: "Der Sonnenwind ließ sich gerade nicht laden. Neuer Versuch in 60\u00a0s.",
    hp: "Hp30 (GFZ Potsdam, halbstündlich, vorläufig): {w} für {a}–{b}; höchster Wert der letzten 3 Stunden {x}. Stand {u}.",
    hpAlt: "Hp30 (GFZ Potsdam): kein aktueller Wert (letzter für {a}).",
    hpErkl: "Was ist Hp30?"
  };
  var SW_PROP = "https://services.swpc.noaa.gov/products/geospace/propagated-solar-wind-1-hour.json";
  var SW_MAG = "https://services.swpc.noaa.gov/json/rtsw/rtsw_mag_1m.json";
  var SW_WIND = "https://services.swpc.noaa.gov/json/rtsw/rtsw_wind_1m.json";
  var SKRIPT = document.currentScript ? document.currentScript.src : document.baseURI;
  var SW = {box: null, daten: null, quelle: null, fehler: false, abruf: null, abrufe: 0, server: null, serverZeit: 0, uhr: null, laeuft: false};
  var fZahl1 = new Intl.NumberFormat(T.uhr, {maximumFractionDigits: 1, minimumFractionDigits: 1});
  function utc(s) { return s ? Date.parse(/Z$|[+-]\d\d:?\d\d$/.test(s) ? s : s + "Z") : NaN; }
  function zahl(x) { return x == null || x === "" || isNaN(+x) ? null : +x; }
  function minus(s) { return String(s).replace("-", "−"); }
  function holeJson(url, cache, ms) {
    // haengt ein Abruf, bricht er nach ms ab (Standard 20 s), damit nichts Altes als aktuell stehen bleibt
    var ab = typeof AbortController === "function" ? new AbortController() : null;
    var zeit = setTimeout(function () { if (ab) ab.abort(); }, ms || 20e3);
    return Promise.race([
      fetch(url, {cache: cache || "no-cache", signal: ab ? ab.signal : undefined})
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }),
      new Promise(function (_, nein) { setTimeout(function () { nein(new Error("Zeitlimit")); }, (ms || 20e3) + 500); })
    ]).then(function (x) { clearTimeout(zeit); return x; }, function (e) { clearTimeout(zeit); throw e; });
  }
  // Zeilen mit Zeitstempel in der Zukunft (mehr als 2 min) sind Fehler und fallen weg
  function plausibel(r) { var g = Date.now() + 2 * 60e3; return r.filter(function (z) { return z.t <= g; }); }
  // je Minute {t, a (Ankunft oder null), bz, bt, v, n}, aufsteigend, nur Zeilen mit Bz oder Geschwindigkeit
  function ausProp(roh) {
    var k = roh[0], i = {};
    ["time_tag", "propagated_time_tag", "bz", "bt", "speed", "density"].forEach(function (n) { i[n] = k.indexOf(n); });
    return roh.slice(1).map(function (z) {
      return {t: utc(z[i.time_tag]), a: utc(z[i.propagated_time_tag]), bz: zahl(z[i.bz]), bt: zahl(z[i.bt]),
              v: zahl(z[i.speed]), n: zahl(z[i.density])};
    }).filter(function (z) { return !isNaN(z.t) && (z.bz != null || z.v != null); }).sort(function (a, b) { return a.t - b.t; });
  }
  function ausRtsw(mag, wind) {
    var m = {}, grenze = Date.now() - 2 * 3600e3;
    mag.forEach(function (z) { var t = utc(z.time_tag); if (z.active && t > grenze) m[t] = {t: t, a: null, bz: zahl(z.bz_gsm), bt: zahl(z.bt), v: null, n: null}; });
    wind.forEach(function (z) {
      var t = utc(z.time_tag); if (!z.active || !(t > grenze)) return;
      var e = m[t] || (m[t] = {t: t, a: null, bz: null, bt: null, v: null, n: null});
      e.v = zahl(z.proton_speed); e.n = zahl(z.proton_density);
    });
    var r = Object.keys(m).map(function (t) { return m[t]; }).filter(function (z) { return z.bz != null || z.v != null; })
      .sort(function (a, b) { return a.t - b.t; });
    // Ankunft grob: 1,5 Mio. km mit der Geschwindigkeit (letzter bekannter Wert)
    var v = null;
    r.forEach(function (z) { if (z.v) v = z.v; if (v) z.a = z.t + 1.5e9 / v; });
    return r;
  }
  function ausServer(w) {
    var s = w && w.sonnenwind;
    if (!s || !s.reihe) return [];
    return s.reihe.map(function (z) { return {t: utc(z[0]), a: z[1] ? utc(z[1]) : null, bz: zahl(z[2]), bt: zahl(z[3]), v: zahl(z[4]), n: zahl(z[5])}; })
      .filter(function (z) { return !isNaN(z.t); });
  }
  function letzte(r) { return r && r.length ? r[r.length - 1].t : 0; }
  // Stand der Daten: die aeltere der beiden letzten Messungen von Bz und Geschwindigkeit
  function stand(r) {
    var b = letzterWert(r || [], "bz"), v = letzterWert(r || [], "v");
    return b && v ? Math.min(b.t, v.t) : 0;
  }
  function letzterWert(r, k) { for (var i = r.length - 1; i >= 0; i--) if (r[i][k] != null) return r[i]; return null; }
  // Einstufung: in den letzten 20 Minuten mindestens 10 Bz-Werte, davon 80 % unter −5 nT, Mittel unter −5 nT, Mittel v > 500 km/s
  // Die Werte muessen die 20 Minuten abdecken: ein Wert in den ersten und einer in den letzten 5 Minuten, keine Luecke ueber 5 min
  function deckt(t, ende, n) {
    if (t.length < n || t[0] > ende - 15 * 60e3 || t[t.length - 1] < ende - 5 * 60e3) return false;
    for (var i = 1; i < t.length; i++) if (t[i] - t[i - 1] > 5 * 60e3) return false;
    return true;
  }
  function einstufung(r) {
    var ende = stand(r), bz = [], v = [], tb = [], tv = [];
    r.forEach(function (z) { if (z.t > ende - 20 * 60e3 && z.t <= ende + 60e3) {
      if (z.bz != null) { bz.push(z.bz); tb.push(z.t); } if (z.v != null) { v.push(z.v); tv.push(z.t); } } });
    if (!deckt(tb, ende, 10) || !deckt(tv, ende, 3)) return "unklar";
    var mbz = bz.reduce(function (s, x) { return s + x; }, 0) / bz.length, mv = v.reduce(function (s, x) { return s + x; }, 0) / v.length;
    var unter = bz.filter(function (x) { return x < -5; }).length / bz.length;
    return mbz < -5 && unter >= 0.8 && mv > 500 ? "guenstig" : "ruhig";
  }
  function verlauf(r) {
    var ende = letzte(r), anf = ende - 60 * 60e3, B = 600, H = 64;
    var p = r.filter(function (z) { return z.t >= anf && z.bz != null; });
    if (p.length < 2) return null;
    var m = Math.max(10, Math.ceil(Math.max.apply(null, p.map(function (z) { return Math.abs(z.bz); }))));
    function y(b) { return (H / 2 - b / m * (H / 2 - 3)).toFixed(1); }
    var ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 " + B + " " + H); svg.setAttribute("preserveAspectRatio", "none");
    svg.setAttribute("class", "w-sw-kurve"); svg.setAttribute("role", "img");
    var mn = Math.min.apply(null, p.map(function (z) { return z.bz; })), mx = Math.max.apply(null, p.map(function (z) { return z.bz; }));
    svg.setAttribute("aria-label", ersetze(S.verlauf, {a: uhr(new Date(anf).toISOString()), b: uhr(new Date(ende).toISOString())})
      + " " + minus(Math.round(mn)) + " … " + minus(Math.round(mx)) + " nT");
    function linie(y0, kl) { var l = document.createElementNS(ns, "line"); l.setAttribute("x1", 0); l.setAttribute("x2", B);
      l.setAttribute("y1", y0); l.setAttribute("y2", y0); l.setAttribute("class", kl); svg.appendChild(l); }
    linie(y(0), "w-sw-null"); linie(y(-5), "w-sw-grenze");
    // Luecken ueber 3 Minuten unterbrechen die Linie
    var stuecke = [[]];
    p.forEach(function (z, i) { if (i && z.t - p[i - 1].t > 3 * 60e3) stuecke.push([]); stuecke[stuecke.length - 1].push(z); });
    stuecke.forEach(function (st) {
      var pl = document.createElementNS(ns, st.length > 1 ? "polyline" : "circle");
      var pk = st.map(function (z) { return [((z.t - anf) / 3600e3 * B).toFixed(1), y(z.bz)]; });
      if (st.length > 1) { pl.setAttribute("points", pk.map(function (q) { return q.join(","); }).join(" ")); pl.setAttribute("vector-effect", "non-scaling-stroke"); }
      else { pl.setAttribute("cx", pk[0][0]); pl.setAttribute("cy", pk[0][1]); pl.setAttribute("r", 2); }
      pl.setAttribute("class", "w-sw-linie"); svg.appendChild(pl);
    });
    return svg;
  }
  function hpZeile(w) {
    var h = w && w.hp30;
    if (!h || !h.length) return null;
    var z = h[h.length - 1], a = utc(z[0]), jetzt = Date.now();
    var link = el("a", {href: "#hp30"}, [S.hpErkl]);
    if (jetzt - a > 90 * 60e3) return el("p", {"class": "w-info w-sw-alt"}, [ersetze(S.hpAlt, {a: fStand.format(new Date(a))}) + " ", link]);
    var x = Math.max.apply(null, h.filter(function (q) { return utc(q[0]) > jetzt - 3 * 3600e3; }).map(function (q) { return q[1]; }));
    return el("p", {"class": "w-info"}, [ersetze(S.hp, {w: fZahl1.format(z[1]), a: uhr(new Date(a).toISOString()),
      b: uhr(new Date(a + 1800e3).toISOString()), x: fZahl1.format(x), u: uhr(w.hp30_geholt || w.erzeugt)}) + " ", link]);
  }
  function zeichneSw() {
    var box = SW.box; if (!box) return;
    box.textContent = "";
    var r = SW.daten || [], jetzt = Date.now(), t = stand(r) || letzte(r);
    var frisch = !!stand(r) && jetzt - stand(r) <= 15 * 60e3;
    var st = !r.length ? "keine" : !frisch ? "keine" : einstufung(r);
    var kl = {guenstig: "gruen", ruhig: "keins", keine: "rot", unklar: "keins"}[st];
    box.className = "w-sw" + (frisch ? "" : " w-sw-veraltet");
    box.setAttribute("data-stand", r.length ? new Date(t).toISOString() : "");
    box.setAttribute("data-abrufe", String(SW.abrufe));
    box.appendChild(el("h3", {"class": "w-kopf"}, [el("span", {"class": "w-tag"}, [S.titel]), " ",
      el("span", {"class": "w-ampel w-klein w-" + kl}, [el("span", {"class": "w-punkt", "aria-hidden": "true"},
        [{guenstig: "✓", ruhig: "–", keine: "!", unklar: "?"}[st]]), S[st]])]));
    if (r.length) {
      var b = letzterWert(r, "bz") || {}, v = letzterWert(r, "v") || {};
      var lz = b.t && v.t ? (b.t <= v.t ? b : v) : r[r.length - 1];
      var zeilen = [lz.a ? ersetze(S.messung, {m: uhr(new Date(t).toISOString()), a: uhr(new Date(lz.a).toISOString())})
                         : ersetze(S.messungOhne, {m: uhr(new Date(t).toISOString())})];
      if (b.t && v.t && Math.abs(b.t - v.t) > 5 * 60e3)
        zeilen.push(ersetze(S.getrennt, {b: uhr(new Date(b.t).toISOString()), v: uhr(new Date(v.t).toISOString())}));
      zeilen.push(ersetze(S.werte, {b: b.bz == null ? "–" : minus(fZahl1.format(b.bz)), r: b.bz == null || Math.abs(b.bz) < 0.05 ? "–" : b.bz < 0 ? S.sued : S.nord,
        t: b.bt == null ? "–" : fZahl1.format(b.bt), v: v.v == null ? "–" : Math.round(v.v), n: v.n == null ? "–" : fZahl1.format(v.n)}));
      box.appendChild(el("p", {"class": "w-info w-sw-werte"}, [zeilen.join(" ")]));
      var k = verlauf(r);
      if (k) box.appendChild(el("figure", {"class": "w-sw-fig"}, [k, el("figcaption", {}, [ersetze(S.verlauf,
        {a: uhr(new Date(letzte(r) - 3600e3).toISOString()), b: uhr(new Date(letzte(r)).toISOString())})])]));
      var vs = r.filter(function (z) { return z.t > t - 3600e3 && z.v != null; }).map(function (z) { return z.v; });
      var va = Math.round(Math.min.apply(null, vs)), vb = Math.round(Math.max.apply(null, vs));
      if (vs.length > 1) box.appendChild(el("p", {"class": "w-info"}, [ersetze(S.spanne, {a: va === vb ? "" : va + "–⁠", b: vb})]));
      if (!b.t || !v.t) box.appendChild(el("p", {"class": "w-info w-sw-warnung", role: "status"}, [!b.t ? S.ohneBz : S.ohneV]));
      else if (!frisch) box.appendChild(el("p", {"class": "w-info w-sw-warnung", role: "status"}, [ersetze(S.alt, {m: fStand.format(new Date(t))})]));
      if (st === "guenstig") box.appendChild(el("p", {"class": "w-info"}, [S.erkl]));
      if (st === "unklar") box.appendChild(el("p", {"class": "w-info"}, [S.unklarText]));
    }
    if (SW.fehler)
      box.appendChild(el("p", {"class": "w-info w-sw-warnung", role: "status"}, [S.fehler]));
    var hp = hpZeile(SW.server); if (hp) box.appendChild(hp);
    var q = SW.quelle === "prop" ? S.quelleProp : SW.quelle === "rtsw" ? S.quelleRtsw
          : SW.quelle === "server" ? ersetze(S.quelleServer, {u: fStand.format(new Date(utc(SW.server.sonnenwind_geholt || SW.server.erzeugt)))}) : "";
    box.appendChild(el("p", {"class": "w-info w-sw-fuss"}, [(q ? q + " " : "") + (SW.abruf ? ersetze(S.abruf, {u: fSek.format(SW.abruf)}) : ""), " ", el("a", {href: "#sonnenwind"}, [EN ? "What do Bz and Bt mean?" : "Was bedeuten Bz und Bt?"])]));
  }
  function serverStand() {
    // weltraum.json liegt in der Wurzel von /sat/ (neben wetter.js); hoechstens alle 5 Minuten neu
    if (SW.server && Date.now() - SW.serverZeit < 5 * 60e3) return Promise.resolve(SW.server);
    return holeJson(new URL("weltraum.json", SKRIPT).href).then(function (w) { SW.server = w; SW.serverZeit = Date.now(); return w; })
      .catch(function () { return SW.server; });
  }
  // Kopie vom Server nur, wenn sie neuer ist als das, was schon da ist
  function nimmServer() {
    var s = plausibel(ausServer(SW.server));
    if (stand(s) && stand(s) > stand(SW.daten)) { SW.daten = s; SW.quelle = "server"; }
  }
  function frischGenug(r) { return !!stand(r) && Date.now() - stand(r) <= 15 * 60e3; }
  function swAbruf() {
    if (SW.laeuft) { zeichneSw(); return; }        // der vorige Abruf haengt noch (hoechstens 20 s je Quelle)
    SW.laeuft = true;
    SW.abrufe++;
    serverStand().then(function () { if (!SW.laeuft) { nimmServer(); zeichneSw(); } });   // spaet angekommene Kopie nachtragen
    holeJson(SW_PROP).then(function (x) { return plausibel(ausProp(x)); }).catch(function () { return null; }).then(function (r) {
      if (frischGenug(r)) return {r: r, q: "prop"};
      // Ausweichquelle nur, wenn die Hauptquelle fehlt oder veraltet ist (die RTSW-Dateien sind 1,5–2 MB gross)
      return Promise.all([holeJson(SW_MAG), holeJson(SW_WIND)]).then(function (mw) { return {r: plausibel(ausRtsw(mw[0], mw[1])), q: "rtsw"}; })
        .catch(function () { return null; }).then(function (x) {
          var beste = [r ? {r: r, q: "prop"} : null, x].filter(function (y) { return y && y.r.length; })
            .sort(function (a, b) { return letzte(b.r) - letzte(a.r); })[0];
          return beste || null;
        });
    }).then(function (x) {
      SW.fehler = !x;                                  // kein direkter Abruf gelungen
      // ohne neue Daten bleiben die alten stehen; zeichneSw markiert sie nach 15 Minuten als veraltet
      if (x && (!SW.daten || stand(x.r) >= stand(SW.daten))) { SW.daten = x.r; SW.quelle = x.q; }
      nimmServer();
      SW.abruf = new Date();
      SW.laeuft = false;
      zeichneSw();
    }).catch(function () { SW.laeuft = false; SW.fehler = true; zeichneSw(); });
  }
  function swStart() {
    SW.box = el("section", {"class": "w-sw", id: "sonnenwind-jetzt", "aria-live": "off"}, [el("p", {"class": "w-info"}, [S.titel + " …"])]);
    swAbruf();
    SW.uhr = setInterval(function () { if (!document.hidden) swAbruf(); else zeichneSw(); }, 60e3);
    document.addEventListener("visibilitychange", function () {
      if (document.hidden) return;
      zeichneSw();                                     // Alter sofort neu pruefen
      if (SW.abruf && Date.now() - SW.abruf > 55e3) swAbruf();
    });
  }
  function start() {
    var ziel = document.getElementById("sat-wetter");
    if (!ziel) return;
    var quelle = new URL(ziel.getAttribute("data-quelle") || "wetter.json", document.baseURI).href;
    ziel.textContent = T.laden;
    swStart();
    // Polarlicht (Band und Kurzfristteil) liegt daneben; fehlt die Datei, bleibt es bei der Zeile aus wetter.json
    var plQuelle = quelle.replace(/wetter\.json(\?.*)?$/, "polarlicht.json");
    var pl = fetch(plQuelle, {cache: "no-cache"}).then(function (r) { return r.ok ? r.json() : null; }).catch(function () { return null; });
    fetch(quelle, {cache: "no-cache"})
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) { return pl.then(function (p) { zeige(ziel, d, p); }); })
      .catch(function () { ziel.textContent = T.fehler; if (SW.box) ziel.appendChild(SW.box); });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
