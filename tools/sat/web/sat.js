/* Year in the Sky – Satelliten über einem Ort. Liest satelliten.json (täglich vom Wyse gerechnet).
   Einbinden: <div id="sat-heute"></div> (kompakte Box „Heute Nacht“) und/oder <div id="sat-liste"></div>
   (ganze Liste mit Filtern), dann <script src="/sat/sat.js" defer></script>. Sprache aus <html lang>.
   Daten: satelliten.json neben der Seite, oder data-quelle="/sat/satelliten.json" am Element.
   <div id="sat-orte"></div> zeigt Links zu den übrigen Orten (aus /sat/orte.json). */
(function () {
  "use strict";
  var skript = document.currentScript;
  var BASIS = skript ? new URL(".", skript.src).href : "/sat/";
  var LEAFLET = BASIS + "leaflet/";       // mit der Satellitenseite ausgeliefert
  var EN = (document.documentElement.lang || "de").slice(0, 2) === "en";
  var ZONE = "Europe/Berlin", ORT = {name_de: "Kiel", name_en: "Kiel", lat: 54.3333, lon: 10.1803};
  var T = EN ? {
    heute: "Tonight over {o}", nichts: "No bright passes tonight.", stand: "Orbital data from", gerechnet: "computed",
    alt: "The data are {h} hours old; times may be off by a minute or more.",
    zualt: "The satellite data are out of date and are not shown.", laden: "Loading satellite data …",
    fehler: "The satellite data could not be loaded.", alle: "all", art: "Type", sat: "Satellite", hell: "Brightness",
    ueberflug: "Passes", transit: "Transits", begegnung: "Close approaches", kette: "Satellite trains",
    bis: "to", hoechst: "highest", von: "from", nach: "to", schatten: "fades into Earth's shadow",
    austritt: "appears out of Earth's shadow", vorl: "preliminary", vorSonne: "across the Sun", vorMond: "across the Moon",
    mitte: "centre line {d} km {r} of {o}", inkiel: "{o} is inside the path", breite: "path {b} km wide",
    dauer: "lasts {s} s", filter: "Sun transit: only with a proper solar filter!", karte: "Map", karteLaden: "Load map", karteWird: "Loading map …",
    karteHinweis: "The map loads Leaflet and tiles from OpenStreetMap.", karteFehler: "The map could not be loaded.", legende: "Orange band: the transit is visible only inside it. Red line: centre line, where it lasts longest. Blue ring: {o}.",
    kastenInfo: "Passes until tomorrow morning brighter than 1.5 mag (smaller number = brighter); times are start–end of the visible part.", nochmal: "Retry",
    transits24: "Transits in the next 24 hours", osm: "show on OpenStreetMap",
    an: "passes {a}° from {z}", kette1: "train of {n} satellites, {m} min long", kettenKeine: "Starlink trains: none visible from {o} at the moment.", kettenNie: "There was no Starlink launch in the last 30 days.", kettenStarts: "Launches of the last 30 days:", kettenStart: "{s} ({n} satellites, inclination {i}°, {g})", kettenSued: "stays too far south", kettenDunkel: "no passes in darkness", hoehe: "altitude", keine: "No events.",
    tage: "Upcoming days", quelle: "Orbital data: CelesTrak · computed with SGP4 in NASA/NAIF SPICE and JPL DE440s",
    himmel: "Sky chart", himmelLaden: "Loading sky chart …", himmelFehler: "The sky chart could not be loaded.",
    himLauf: "{s} moves from the {a} to the {b}. Visible from {v} (○) to {z}, highest at {h} ({m}).",
    himSchatten: "At ◐ the satellite vanishes into Earth's shadow; it fades during the seconds before.", himHell: "After that the sky is too bright.",
    himAustritt: "At the first mark the satellite appears out of Earth's shadow.",
    himLesen: "The chart shows the whole sky: centre = straight overhead (90°), rim = horizon (0°). Hold it so that the direction you are facing is at the bottom; that is why east is on the left. Thick line = visible part, arrow = direction of motion, thin dashed line = sunlit, but too low or the sky still too bright. Stars as at the highest point.",
    richtLang: ["north", "north-northeast", "northeast", "east-northeast", "east", "east-southeast", "southeast", "south-southeast",
      "south", "south-southwest", "southwest", "west-southwest", "west", "west-northwest", "northwest", "north-northwest"],
    impressum: "Legal notice and licences", mag: "mag", ca: "approx.", morgen: "tomorrow",
    bbZeigen: "show BlueBird passes individually", bbZusammen: "+ {n} BlueBird passes (hidden, see the checkbox above the list)", ab: "brighter than", dt: "en-GB"
  } : {
    heute: "Heute Nacht über {o}", nichts: "Heute Nacht keine hellen Überflüge.", stand: "Bahndaten vom", gerechnet: "gerechnet",
    alt: "Die Daten sind {h} Stunden alt; die Zeiten können um eine Minute oder mehr abweichen.",
    zualt: "Die Satellitendaten sind veraltet und werden nicht angezeigt.", laden: "Satellitendaten werden geladen …",
    fehler: "Die Satellitendaten konnten nicht geladen werden.", alle: "alle", art: "Art", sat: "Satellit", hell: "Helligkeit",
    ueberflug: "Überflüge", transit: "Durchgänge", begegnung: "Begegnungen", kette: "Satellitenketten",
    bis: "bis", hoechst: "höchster Punkt", von: "von", nach: "nach", schatten: "verschwindet im Erdschatten",
    austritt: "taucht aus dem Erdschatten auf", vorl: "vorläufig", vorSonne: "vor der Sonne", vorMond: "vor dem Mond",
    mitte: "Mittellinie {d} km {r} von {o}", inkiel: "{o} liegt im Streifen", breite: "Streifen {b} km breit",
    dauer: "Dauer {s} s", filter: "Sonnendurchgang: nur mit geeignetem Sonnenfilter beobachten!", karte: "Karte",
    karteLaden: "Karte laden", karteWird: "Karte wird geladen …", karteHinweis: "Die Karte lädt Leaflet und Kartenkacheln von OpenStreetMap.",
    karteFehler: "Die Karte konnte nicht geladen werden.", legende: "Oranger Streifen: nur darin ist der Durchgang zu sehen. Rote Linie: Mittellinie, dort dauert er am längsten. Blauer Ring: {o}.",
    kastenInfo: "Überflüge bis morgen früh, heller als 1,5 mag (kleinere Zahl = heller); Zeiten sind Anfang–Ende des sichtbaren Teils.", nochmal: "Nochmal", transits24: "Durchgänge in den nächsten 24 Stunden",
    osm: "auf OpenStreetMap zeigen", an: "zieht {a}° an {z} vorbei", kette1: "Kette aus {n} Satelliten, {m} min lang", kettenKeine: "Starlink-Ketten: zurzeit keine über {o} zu sehen.", kettenNie: "In den letzten 30 Tagen gab es keinen Starlink-Start.", kettenStarts: "Starts der letzten 30 Tage:", kettenStart: "{s} ({n} Satelliten, Bahnneigung {i}°, {g})", kettenSued: "bleibt zu weit südlich", kettenDunkel: "keine Überflüge im Dunkeln",
    hoehe: "Höhe", keine: "Keine Ereignisse.", tage: "Die kommenden Tage",
    quelle: "Bahndaten: CelesTrak · gerechnet mit SGP4 in NASA/NAIF SPICE und JPL DE440s",
    himmel: "Himmelskarte", himmelLaden: "Himmelskarte wird geladen …", himmelFehler: "Die Himmelskarte konnte nicht geladen werden.",
    himLauf: "{s} zieht von {a} nach {b}. Sichtbar von {v} (○) bis {z}, am höchsten um {h} ({m}).",
    himSchatten: "Bei ◐ verschwindet der Satellit im Erdschatten; schon einige Sekunden vorher wird er schwächer.", himHell: "Danach ist der Himmel zu hell.",
    himAustritt: "Bei der ersten Marke taucht der Satellit aus dem Erdschatten auf.",
    himLesen: "Die Karte zeigt den ganzen Himmel: Mitte = senkrecht über dir (90°), Rand = Horizont (0°). Halte sie so, dass die Himmelsrichtung, in die du schaust, unten ist; deshalb liegt Osten links. Dicke Linie = sichtbarer Teil, Pfeil = Flugrichtung, dünn gestrichelt = von der Sonne beschienen, aber zu tief oder der Himmel noch zu hell. Sterne zum höchsten Punkt.",
    richtLang: ["Norden", "Nordnordost", "Nordosten", "Ostnordost", "Osten", "Ostsüdost", "Südosten", "Südsüdost",
      "Süden", "Südsüdwest", "Südwesten", "Westsüdwest", "Westen", "Westnordwest", "Nordwesten", "Nordnordwest"],
    impressum: "Impressum und Lizenzen", mag: "mag", ca: "ca.", morgen: "morgen",
    bbZeigen: "BlueBird-Überflüge einzeln zeigen", bbZusammen: "+ {n} BlueBird-Überflüge (ausgeblendet, siehe Häkchen über der Liste)", ab: "heller als", dt: "de-DE"
  };
  var RICHT = EN ? ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
                 : ["N", "NNO", "NO", "ONO", "O", "OSO", "SO", "SSO", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"];
  var fUhr, fUhrKurz, fTag, fTagKurz, fDatum, fSchl, fWochentag;
  function setzeZone(z) {
    ZONE = z;
    fUhr = new Intl.DateTimeFormat(T.dt, {timeZone: ZONE, hour: "2-digit", minute: "2-digit", second: "2-digit"});
    fUhrKurz = new Intl.DateTimeFormat(T.dt, {timeZone: ZONE, hour: "2-digit", minute: "2-digit"});
    fTag = new Intl.DateTimeFormat(T.dt, {timeZone: ZONE, weekday: "long", day: "numeric", month: "long"});
    fTagKurz = new Intl.DateTimeFormat(T.dt, {timeZone: ZONE, day: "numeric", month: "short", year: "numeric",
                                                 hour: "2-digit", minute: "2-digit"});
    fDatum = new Intl.DateTimeFormat(T.dt, {timeZone: ZONE, day: "numeric", month: "short", year: "numeric"});
    fWochentag = new Intl.DateTimeFormat(T.dt, {timeZone: ZONE, weekday: "short", day: "numeric", month: "short"});
    fSchl = new Intl.DateTimeFormat("en-CA", {timeZone: ZONE, year: "numeric", month: "2-digit", day: "2-digit"});
  }
  setzeZone(ZONE);
  function ortName() { return EN ? ORT.name_en : ORT.name_de; }

  function el(tag, attr, kinder) {
    var e = document.createElement(tag);
    if (attr) for (var k in attr) { if (k === "text") e.textContent = attr[k]; else e.setAttribute(k, attr[k]); }
    (kinder || []).forEach(function (c) { if (c != null) e.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return e;
  }
  var NBSP = " ";
  function zahl(x, n) {
    var f = Math.pow(10, n), r = Math.round(x * f) / f;
    if (r === 0) r = 0;                                  // keine „−0,0“
    return r.toLocaleString(T.dt, {minimumFractionDigits: n, maximumFractionDigits: n}).replace("-", "−");
  }
  // Platzhalter einsetzen; Zahl und folgende Einheit bleiben zusammen
  function ersetze(s, w) {
    return s.replace(/\{(\w)\}/g, function (_, k) { return w[k]; }).replace(/(\d) (km|s|°|mag)\b/g, "$1" + NBSP + "$2");
  }
  function richtung(az) { return RICHT[Math.round(az / 22.5) % 16]; }
  function zeit(e) { return new Date(e.zeiten.beginn || e.zeiten.max); }
  function punkt(p) { return richtung(p.azimut) + NBSP + Math.round(p.hoehe) + "°"; }
  function mag(e) {
    if (e.mag == null) return "";
    return (e.mag_spanne ? T.ca + NBSP : "") + zahl(e.mag, 1) + NBSP + T.mag;
  }
  function istBB(e) { return /^BlueBird \d+$/.test(satName(e)); }
  function istTransit(e) { return e.art.indexOf("transit_") === 0; }
  function satName(e) { return e.sat.name; }
  // Begegnung gehört zu einem Überflug desselben Satelliten: dessen Ende und Himmelskarte gelten mit
  function verknuepfe(ereignisse) {
    ereignisse.forEach(function (b) {
      if (b.art !== "begegnung") return;
      var tm = Date.parse(b.zeiten.max);
      ereignisse.some(function (u) {
        if (u.art !== "ueberflug" || u.sat.norad !== b.sat.norad) return false;
        if (tm < Date.parse(u.zeiten.beginn) - 1000 || tm > Date.parse(u.zeiten.ende) + 1000) return false;
        b.ueberflug = u;
        return true;
      });
    });
  }
  function endeVon(e) { return Date.parse(e.ueberflug ? e.ueberflug.zeiten.ende : (e.zeiten.ende || e.zeiten.max)); }

  // Ende der kommenden Nacht: nächster Mittag am Ort, mindestens 6 h nach jetzt
  function nachtEnde(jetzt) {
    var t = new Date(jetzt.getTime() + 6 * 3600e3);
    var tag = fSchl.format(t);                       // JJJJ-MM-TT am Ort
    var mittagUtc = Date.parse(tag + "T12:00:00Z");
    var off = Date.parse(new Date(mittagUtc).toLocaleString("en-US", {timeZone: ZONE}) + " UTC") -
              Date.parse(new Date(mittagUtc).toLocaleString("en-US", {timeZone: "UTC"}) + " UTC");
    var m = mittagUtc - off;
    return m < t.getTime() ? m + 86400e3 : m;
  }

  function zeile(e, kurz, mitTag, vorWort) {
    var li = el("li", {"class": "sat-" + (istTransit(e) ? "transit" : e.art)});
    var t0 = new Date(e.zeiten.beginn || e.zeiten.max);
    var kopf = el("span", {"class": "sat-zeit"});
    var vorne = mitTag ? fWochentag.format(t0) + NBSP : (vorWort ? vorWort + NBSP : "");
    if (e.art === "ueberflug" || e.art === "kette") {
      kopf.textContent = vorne + (kurz ? fUhrKurz : fUhr).format(t0) + "–" + (kurz ? fUhrKurz : fUhr).format(new Date(e.zeiten.ende));
    } else {
      kopf.textContent = vorne + fUhr.format(new Date(e.zeiten.max));
    }
    li.appendChild(kopf);
    li.appendChild(el("strong", {"class": "sat-name", text: satName(e)}));
    var angaben = el("span", {"class": "sat-angaben"});
    li.appendChild(angaben);
    var teile = [];
    if (e.art === "ueberflug") {
      teile.push(mag(e));
      teile.push(T.von + " " + punkt(e.beginn) + ", " + T.hoechst + " " + punkt(e.max) + ", " + T.bis + " " + punkt(e.ende));
      if (e.schatten === "eintritt") teile.push(T.schatten);
      if (e.schatten === "austritt") teile.push(T.austritt);
    } else if (e.art === "kette") {
      teile.push(ersetze(T.kette1, {n: e.anzahl, m: zahl(e.spreizung_min, 0)}));
      teile.push(mag(e));
      teile.push(T.von + " " + punkt(e.beginn) + ", " + T.hoechst + " " + punkt(e.max));
    } else if (e.art === "begegnung") {
      teile.push(ersetze(T.an, {a: zahl(e.abstand_grad, 1), z: EN ? e.ziel.en : e.ziel.de}));
      teile.push(T.hoehe + " " + punkt(e.max));
      teile.push(mag(e));
    } else if (istTransit(e)) {
      teile.push((e.art === "transit_sonne" ? T.vorSonne : T.vorMond) + " (" + punkt(e.koerper) + ")");
      teile.push(e.ort_im_streifen ? ersetze(T.inkiel, {o: ortName()})
                 : ersetze(T.mitte, {d: zahl(e.abstand_ort_km, 0), r: richtung(e.richtung_vom_ort), o: ortName()}));
      teile.push(ersetze(T.breite, {b: zahl(e.breite_km, 0)}));
      teile.push(ersetze(T.dauer, {s: zahl(e.dauer_s, 1)}));
    }
    angaben.appendChild(document.createTextNode(teile.filter(Boolean).join(" · ")));
    if (e.sicherheit === "vorlaeufig") angaben.appendChild(el("span", {"class": "sat-vorl", text: T.vorl}));
    if (istTransit(e)) {
      if (e.art === "transit_sonne") li.appendChild(el("div", {"class": "sat-warn", text: T.filter}));
      if (e.karte) {
        var knopf = el("button", {type: "button", "class": "sat-knopf", "aria-expanded": "false", text: T.karte});
        var ziel = el("div", {"class": "sat-karte", hidden: ""});
        knopf.addEventListener("click", function () { zeigeKarte(e, ziel, knopf); });
        li.appendChild(el("div", {"class": "sat-aktion"}, [knopf]));
        li.appendChild(ziel);
      }
    }
    var uk = e.art === "ueberflug" ? e : (e.art === "begegnung" ? e.ueberflug : null);
    if (uk) {
      var hk = el("button", {type: "button", "class": "sat-knopf", "aria-expanded": "false", text: T.himmel});
      var hz = el("div", {"class": "sat-himmel", hidden: ""});
      hk.addEventListener("click", function () { zeigeHimmel(uk, hz, hk); });
      li.appendChild(el("div", {"class": "sat-aktion"}, [hk]));
      li.appendChild(hz);
    }
    return li;
  }

  // ---- Himmelskarte je Überflug: HimmelAnsicht von /himmel/ mit der Spur darüber, alles erst auf Klick laden
  var spurenVersprechen = null, himmelVersprechen = null, himmelDaten = {};
  function holeJson(url) {
    return fetch(url).then(function (r) { if (!r.ok) throw new Error(url + ": " + r.status); return r.json(); });
  }
  function ladeSkript(url) {
    return new Promise(function (ok, nein) {
      var s = el("script", {src: url});
      s.onload = ok; s.onerror = function () { nein(new Error(url)); };
      document.head.appendChild(s);
    });
  }
  function ladeHimmel(jahr) {
    if (!himmelVersprechen) {
      document.head.appendChild(el("link", {rel: "stylesheet", href: new URL("/himmel/himmelansicht.css", BASIS).href}));
      himmelVersprechen = window.HimmelAnsicht ? Promise.resolve() :
        ladeSkript(new URL("/himmel/himmelansicht.js", BASIS).href);
      himmelVersprechen.catch(function () { himmelVersprechen = null; });
    }
    if (!spurenVersprechen) {
      spurenVersprechen = holeJson(new URL("spuren.json", QUELLE).href);
      spurenVersprechen.catch(function () { spurenVersprechen = null; });
    }
    return Promise.all([himmelVersprechen, spurenVersprechen]).then(function (w) {
      if (!himmelDaten[jahr]) {
        himmelDaten[jahr] = HimmelAnsicht.laden({katalog: new URL("/sternkatalog.json", BASIS).href,
          bahnen: new URL("/himmel/bahnen_" + jahr + ".json", BASIS).href});
        himmelDaten[jahr].catch(function () { delete himmelDaten[jahr]; });
      }
      return himmelDaten[jahr].then(function (d) { return [d, w[1].spuren]; });
    });
  }
  function zeigeHimmel(e, ziel, knopf) {
    if (!ziel.hidden) { ziel.hidden = true; knopf.setAttribute("aria-expanded", "false"); return; }
    ziel.hidden = false; knopf.setAttribute("aria-expanded", "true");
    if (ziel.firstChild) return;
    ziel.textContent = T.himmelLaden;
    var tmax = Date.parse(e.zeiten.max);
    var jahr = +new Intl.DateTimeFormat("en", {timeZone: "UTC", year: "numeric"}).format(new Date(tmax));
    ladeHimmel(jahr).then(function (w) {
      var spur = w[1][e.id];
      if (!spur) throw new Error("keine Spur");
      ziel.textContent = "";
      var feld = el("div", {"class": "sat-himmelfeld"});
      var svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.setAttribute("role", "img");
      svg.setAttribute("aria-label", himmelText(e, spur));
      feld.appendChild(svg);
      ziel.appendChild(feld);
      ziel.appendChild(el("p", {"class": "sat-legende", text: himmelText(e, spur)}));
      var h = new HimmelAnsicht(svg, w[0], {ort: {name: ortName(), lat: ORT.lat, lon: ORT.lon, h: ORT.hoehe || 0, tz: ZONE},
                                            zeit: tmax, ansicht: "ganzhimmel", sprache: EN ? "en" : "de"});
      h.optionen.deepsky = false;               // ruhiger: keine Messier-Objekte, keine Ekliptik
      h.optionen.ekliptik = false;
      var zeichneSpur = function (hh, gruppe) { spurZeichnen(hh, gruppe, e, spur); };
      if (typeof h.punkt === "function" && "zusatz" in h.g) { h.zusatz = zeichneSpur; h.zeichne(); }
      else {                                       // ältere himmelansicht.js ohne Overlay-Haken
        var orig = h.zeichne.bind(h), eigene = null;
        h.zeichne = function () {
          orig();
          if (eigene) eigene.remove();
          eigene = document.createElementNS("http://www.w3.org/2000/svg", "g");
          svg.appendChild(eigene);
          zeichneSpur(h, eigene);
        };
        h.zeichne();
      }
    }).catch(function () {
      var nochmal = el("button", {type: "button", "class": "sat-knopf", text: T.nochmal});
      nochmal.addEventListener("click", function () { ziel.textContent = ""; ziel.hidden = true; zeigeHimmel(e, ziel, knopf); });
      ziel.textContent = "";
      ziel.appendChild(el("p", {"class": "sat-kartenfehler"}, [T.himmelFehler + " ", nochmal]));
    });
  }
  function himmelText(e, spur) {
    var w = {s: satName(e), a: richtungLang(e.beginn.azimut), b: richtungLang(e.ende.azimut),
             v: fUhr.format(new Date(e.zeiten.beginn)), z: fUhr.format(new Date(e.zeiten.ende)),
             m: richtung(e.max.azimut) + NBSP + Math.round(e.max.hoehe) + "°", h: fUhr.format(new Date(e.zeiten.max))};
    var t = ersetze(T.himLauf, w);
    if (e.ende_grund === "schatten") t += " " + ersetze(T.himSchatten, w);
    else if (e.ende_grund === "daemmerung") t += " " + ersetze(T.himHell, w);
    if (e.beginn_grund === "schatten") t += " " + ersetze(T.himAustritt, w);
    return t + " " + T.himLesen;
  }
  function richtungLang(az) { return T.richtLang[Math.round(az / 22.5) % 16]; }
  function svgEl(tag, attr, eltern) {
    var x = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (var k in attr) x.setAttribute(k, attr[k]);
    eltern.appendChild(x);
    return x;
  }
  function spurZeichnen(h, g, e, spur) {
    var refr = HimmelAnsicht.rechne.refraktion;
    var t0 = Date.parse(spur.t0);
    var tb = Date.parse(e.zeiten.beginn), te = Date.parse(e.zeiten.ende), tm = Date.parse(e.zeiten.max);
    function xy(az, alt) { return h.punkt ? h.punkt(az, alt + refr(alt)) : h._p(az, alt + refr(alt)); }
    function pfad(punkte) {
      var d = "";
      punkte.forEach(function (q, i) { if (q) d += (d && punkte[i - 1] ? "L" : "M") + q[0].toFixed(1) + " " + q[1].toFixed(1); });
      return d;
    }
    var alle = spur.p.map(function (p) { return {t: t0 + p[0] * 1000, xy: xy(p[1] / 10, p[2] / 10)}; });
    var sicht = alle.filter(function (p) { return p.t >= tb - 500 && p.t <= te + 500; });
    svgEl("path", {d: pfad(alle.map(function (p) { return p.xy; })), "class": "sat-spur-dunkel"}, g);
    svgEl("path", {d: pfad(sicht.map(function (p) { return p.xy; })), "class": "sat-spur"}, g);
    // Richtungspfeil kurz vor dem Ende des sichtbaren Teils
    var nach = sicht.filter(function (p) { return p.t >= tm; });
    if (nach.length < 3) nach = sicht;
    if (nach.length > 2) {
      var j = Math.floor(nach.length / 2);
      var a = nach[Math.max(0, j - 1)].xy, b = nach[Math.min(nach.length - 1, j + 1)].xy;
      if (a && b) {
        var wnk = Math.atan2(b[1] - a[1], b[0] - a[0]), L = 17;
        var m = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
        var spitze = [m[0] + L * Math.cos(wnk), m[1] + L * Math.sin(wnk)];
        var l = [m[0] - L * 0.6 * Math.cos(wnk - 0.5), m[1] - L * 0.6 * Math.sin(wnk - 0.5)];
        var r = [m[0] - L * 0.6 * Math.cos(wnk + 0.5), m[1] - L * 0.6 * Math.sin(wnk + 0.5)];
        svgEl("path", {d: "M" + spitze.join(" ") + "L" + l.join(" ") + "L" + r.join(" ") + "Z", "class": "sat-pfeil"}, g);
      }
    }
    function marke(p, symbol, text, unten) {
      if (!p) return;
      if (symbol === "◐") {
        svgEl("circle", {cx: p[0], cy: p[1], r: 6, "class": "sat-marke-schatten"}, g);
        svgEl("path", {d: "M" + p[0] + " " + (p[1] - 6) + "A6 6 0 0 0 " + p[0] + " " + (p[1] + 6) + "Z", "class": "sat-marke-schattenhalb"}, g);
      } else svgEl("circle", {cx: p[0], cy: p[1], r: symbol === "max" ? 4.5 : 5, "class": "sat-marke"}, g);
      // Platz suchen: rechts oben/unten, links oben/unten, dann weiter weg; nichts überlappt die anderen Zeitmarken
      var w = 7.2 * text.length + 8, x, y, ok = false;
      var lagen = unten ? [[1, 1], [1, -1], [-1, 1], [-1, -1]] : [[1, -1], [1, 1], [-1, -1], [-1, 1]];
      for (var weit = 0; weit < 4 && !ok; weit++) {
        for (var i = 0; i < lagen.length && !ok; i++) {
          x = lagen[i][0] > 0 ? p[0] + 9 : p[0] - 9 - w;
          y = p[1] + (lagen[i][1] > 0 ? 17 + weit * 20 : -9 - weit * 20);
          var box = [x - 4, y - 13, x - 4 + w, y + 5];
          ok = box[0] >= 0 && box[2] <= h.W && box[1] >= 0 && box[3] <= h.H &&
               !belegt.some(function (c) { return c[0] < box[2] && c[2] > box[0] && c[1] < box[3] && c[3] > box[1]; });
          if (ok) belegt.push(box);
        }
      }
      svgEl("rect", {x: x - 4, y: y - 13, width: w, height: 18, rx: 4, "class": "sat-zeitgrund"}, g);
      var t = svgEl("text", {x: x, y: y, "class": "sat-zeitmarke"}, g);
      t.textContent = text;
    }
    var belegt = [];
    var kurz = function (ms) { return fUhrKurz.format(new Date(ms)); };
    marke(xy(e.beginn.azimut, e.beginn.hoehe), "o", kurz(tb), false);
    marke(xy(e.max.azimut, e.max.hoehe), "max", kurz(tm) + " · " + Math.round(e.max.hoehe) + "°", true);
    // Höhenringe beschriften (30°, 60°), auf der Seite gegenüber der Spur
    var gegen = (e.max.azimut + 180) % 360;
    [30, 60].forEach(function (hh) {
      var q = xy(gegen, hh);
      if (!q) return;
      var t = svgEl("text", {x: q[0], y: q[1] + 4, "class": "sat-ring", "text-anchor": "middle"}, g);
      t.textContent = hh + "°";
      belegt.push([q[0] - 16, q[1] - 10, q[0] + 16, q[1] + 8]);
    });
    // Spur, Marken und Zeitboxen haben Vorrang: Stern-, Sternbild- und Planetennamen darunter ausblenden
    alle.forEach(function (p) { if (p.xy) belegt.push([p.xy[0] - 6, p.xy[1] - 6, p.xy[0] + 6, p.xy[1] + 6]); });
    var texte = h.svg.querySelectorAll("text");
    for (var i = 0; i < texte.length; i++) {
      var tx = texte[i];
      if (g.contains(tx) || /h-richtung/.test(tx.getAttribute("class") || "")) continue;
      var bb;
      try { bb = tx.getBBox(); } catch (err) { continue; }
      var k = [bb.x, bb.y, bb.x + bb.width, bb.y + bb.height];
      if (belegt.some(function (c) { return c[0] < k[2] && c[2] > k[0] && c[1] < k[3] && c[3] > k[1]; }))
        tx.style.display = "none";
    }
    marke(xy(e.ende.azimut, e.ende.hoehe), e.ende_grund === "schatten" ? "◐" : "o", kurz(te), false);
  }

  // ---- Karte (Leaflet erst auf Klick laden)
  var geojson = null, leafletVersprechen = null;
  function ladeLeaflet() {
    if (window.L) return Promise.resolve();
    if (leafletVersprechen) return leafletVersprechen;
    leafletVersprechen = new Promise(function (ok, nein) {
      var css = el("link", {rel: "stylesheet", href: LEAFLET + "leaflet.css"});
      document.head.appendChild(css);
      var s = el("script", {src: LEAFLET + "leaflet.js"});
      s.onload = ok;
      s.onerror = function () { leafletVersprechen = null; nein(new Error("Leaflet")); };
      document.head.appendChild(s);
    });
    return leafletVersprechen;
  }
  function osmLink(e) {
    var p = e.ort_naechst;
    return el("a", {href: "https://www.openstreetmap.org/?mlat=" + p.lat + "&mlon=" + p.lon + "#map=10/" + p.lat + "/" + p.lon,
                    rel: "noopener", text: T.osm});
  }
  function zeigeKarte(e, ziel, knopf) {
    // ein Klick genügt: der Knopf ist die Zustimmung, Hinweis auf OpenStreetMap steht unter der Karte
    if (!ziel.hidden && ziel.firstChild) { ziel.hidden = true; knopf.setAttribute("aria-expanded", "false"); return; }
    ziel.hidden = false; knopf.setAttribute("aria-expanded", "true");
    if (ziel.querySelector(".sat-kartenfeld")) return;
    ziel.textContent = T.karteWird;
    (function () {
      Promise.all([ladeLeaflet(), geojson || fetch(new URL("transits.geojson", QUELLE).href).then(function (r) { return r.json(); })])
        .then(function (w) {
          geojson = w[1];
          ziel.textContent = "";
          var box = el("div", {"class": "sat-kartenfeld"});
          ziel.appendChild(box);
          ziel.appendChild(el("p", {"class": "sat-legende", text: ersetze(T.legende, {o: ortName()})}));
          ziel.appendChild(el("p", {"class": "sat-legende"}, [T.karteHinweis + " ", osmLink(e)]));
          var karte = L.map(box);
          L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",
                      {maxZoom: 15, attribution: "© OpenStreetMap"}).addTo(karte);
          var teil = geojson.features.filter(function (f) { return f.properties.id === e.id; });
          var schicht = L.geoJSON({type: "FeatureCollection", features: teil}, {style: function (f) {
            return f.properties.teil === "streifen" ? {color: "#c97a00", weight: 1, fillOpacity: .25}
                                                    : {color: "#a8506a", weight: 2};
          }});
          karte.fitBounds(schicht.getBounds().extend([ORT.lat, ORT.lon]), {padding: [20, 20]});
          schicht.addTo(karte);
          L.circleMarker([ORT.lat, ORT.lon], {radius: 5, color: "#1747a6"}).addTo(karte).bindTooltip(ortName());
        })
        .catch(function () {
          var nochmal = el("button", {type: "button", "class": "sat-knopf", text: T.nochmal});
          nochmal.addEventListener("click", function () { ziel.textContent = ""; ziel.hidden = true; zeigeKarte(e, ziel, knopf); });
          ziel.textContent = "";
          ziel.appendChild(el("p", {"class": "sat-kartenfehler"}, [T.karteFehler + " ", nochmal, " ", osmLink(e)]));
        });
    })();
  }

  // ---- Darstellung
  function kopfzeile(daten, alterH) {
    var p = el("p", {"class": "sat-stand"});
    var bahnen = daten.bahnen.map(function (b) { return Date.parse(b.epoche); });
    var von = fDatum.format(new Date(Math.min.apply(null, bahnen))), bis = fDatum.format(new Date(Math.max.apply(null, bahnen)));
    p.textContent = T.stand + " " + (von === bis ? bis : von + " – " + bis) + ", " + T.gerechnet + " " +
                    fTagKurz.format(new Date(daten.stand)) + ".";
    if (alterH > 36) p.appendChild(el("span", {"class": "sat-alt", text: " " + ersetze(T.alt, {h: Math.round(alterH)})}));
    return p;
  }

  function heute(ziel, daten, ereignisse, jetzt) {
    var ende = nachtEnde(jetzt);
    var mh = daten.schwellen.mag_heute;
    var liste = ereignisse.filter(function (e) {
      var t = zeit(e).getTime();
      if (endeVon(e) < jetzt.getTime()) return false;
      if (istTransit(e)) return t < jetzt.getTime() + 24 * 3600e3;
      if (t > ende) return false;
      return (e.art !== "ueberflug" && e.art !== "begegnung") || e.mag <= mh;
    });
    // höchstens 8 Einträge: alle besonderen Ereignisse, dazu die hellsten Überflüge
    var MAX = 8;
    // dazu Überflüge, die gerade laufen: die stehen jetzt am Himmel und fallen nie heraus
    var besondere = liste.filter(function (e) {
      return e.art !== "ueberflug" || Date.parse(e.zeiten.beginn) <= jetzt.getTime();
    });
    var nBB = 0;
    var hell = liste.filter(function (e) { return besondere.indexOf(e) < 0; })
                    .sort(function (a, b) { return a.mag - b.mag; })
                    .filter(function (e) { return !istBB(e) || ++nBB <= 2; })   // nicht nur BlueBirds
                    .slice(0, Math.max(3, MAX - besondere.length));
    liste = besondere.concat(hell).sort(function (a, b) { return zeit(a) - zeit(b); });
    var box = el("section", {"class": "sat-heute"}, [el("h2", {text: ersetze(T.heute, {o: ortName()})}),
      el("p", {"class": "sat-stand", text: T.kastenInfo})]);
    var nacht = liste.filter(function (e) { return !istTransit(e); });
    var durch = liste.filter(istTransit);
    var ul = el("ul", {"class": "sat-liste"});
    // nach Mitternacht liegende Einträge als „morgen“ kennzeichnen, sonst liest man 07:27 als gleich
    var heuteTag = fSchl.format(jetzt);
    nacht.forEach(function (e) { ul.appendChild(zeile(e, true, false, fSchl.format(zeit(e)) !== heuteTag ? T.morgen : "")); });
    box.appendChild(nacht.length ? ul : el("p", {text: T.nichts}));
    if (durch.length) {
      // Durchgänge können tagsüber und am Folgetag liegen: mit Wochentag
      box.appendChild(el("h3", {text: T.transits24}));
      var ul2 = el("ul", {"class": "sat-liste"});
      durch.forEach(function (e) { ul2.appendChild(zeile(e, true, true)); });
      box.appendChild(ul2);
    }
    ziel.textContent = "";
    ziel.appendChild(box);
  }

  function auswahl(name, werte) {
    var s = el("select", {name: name});
    werte.forEach(function (w) { s.appendChild(el("option", {value: w[0], text: w[1]})); });
    return s;
  }

  // Warum keine Starlink-Kette in der Liste steht (zu weit südlich oder nur am Tag)
  function kettenHinweis(daten, ereignisse) {
    var stand = daten.ketten_stand;
    if (!stand || ereignisse.some(function (e) { return e.art === "kette"; })) return null;
    var t = ersetze(T.kettenKeine, {o: ortName()}) + " ";
    if (!stand.length) t += T.kettenNie;
    else t += T.kettenStarts + " " + stand.map(function (k) {
      // ab etwa 12° Breitenabstand steht ein frisch gestarteter Satellit (300–400 km) nie 10° über dem Horizont
      var sued = k.neigung_grad + 12 < Math.abs(ORT.lat);
      return ersetze(T.kettenStart, {s: k.start, n: k.anzahl, i: zahl(k.neigung_grad, 0), g: sued ? T.kettenSued : T.kettenDunkel});
    }).join("; ") + ".";
    return el("p", {"class": "sat-legende", text: t});
  }

  function vollListe(ziel, daten, ereignisse, jetzt) {
    var namen = {};
    ereignisse.forEach(function (e) { namen[satName(e).replace(/ \d+$/, "") === "BlueBird" ? "BlueBird" : satName(e)] = 1; });
    var arten = [["", T.alle], ["ueberflug", T.ueberflug], ["transit", T.transit], ["begegnung", T.begegnung]];
    if (ereignisse.some(function (e) { return e.art === "kette"; })) arten.push(["kette", T.kette]);
    var fArt = auswahl("art", arten);
    var fBB = el("input", {type: "checkbox", name: "bb"});
    var fSat = auswahl("sat", [["", T.alle]].concat(Object.keys(namen).sort().map(function (n) { return [n, n]; })));
    var fMag = auswahl("mag", [["", T.alle], ["2", T.ab + " 2"], ["1", T.ab + " 1"], ["0", T.ab + " 0"], ["-1", T.ab + " −1"]]);
    var leiste = el("form", {"class": "sat-filter"}, [
      el("label", {}, [T.art + " ", fArt]), el("label", {}, [T.sat + " ", fSat]), el("label", {}, [T.hell + " ", fMag]),
      el("label", {"class": "sat-haken"}, [fBB, " " + T.bbZeigen])]);
    var inhalt = el("div");
    ziel.textContent = "";
    ziel.appendChild(el("h2", {text: T.tage}));
    ziel.appendChild(leiste);
    var hinweis = kettenHinweis(daten, ereignisse);
    if (hinweis) ziel.appendChild(hinweis);
    ziel.appendChild(inhalt);
    function zeichne() {
      inhalt.textContent = "";
      var tag = null, ul = null, n = 0, versteckt = 0;
      ereignisse.forEach(function (e) {
        if (endeVon(e) < jetzt.getTime()) return;
        var art = istTransit(e) ? "transit" : e.art;
        if (fArt.value && fArt.value !== art) return;
        if (fSat.value && satName(e) !== fSat.value && !(fSat.value === "BlueBird" && /^BlueBird \d+$/.test(satName(e)))) return;
        if (fMag.value !== "" && (e.mag == null || e.mag > parseFloat(fMag.value))) return;
        var k = fSchl.format(zeit(e));
        if (k !== tag) {
          schliesse();
          tag = k;
          inhalt.appendChild(el("h3", {text: fTag.format(zeit(e))}));
          ul = el("ul", {"class": "sat-liste"});
          inhalt.appendChild(ul);
        }
        // BlueBird-Überflüge standardmäßig nur gezählt, sonst bestehen die Tage fast nur aus ihnen
        if (e.art === "ueberflug" && istBB(e) && !fBB.checked && fSat.value !== "BlueBird") { versteckt++; return; }
        ul.appendChild(zeile(e, false));
        n++;
      });
      schliesse();
      if (!n) inhalt.appendChild(el("p", {text: T.keine}));
      function schliesse() {
        if (ul && versteckt) ul.appendChild(el("li", {"class": "sat-zusammen", text: ersetze(T.bbZusammen, {n: versteckt})}));
        versteckt = 0;
      }
    }
    leiste.addEventListener("change", zeichne);
    zeichne();
  }

  var QUELLE = null;

  function orteLeiste(ziel) {
    fetch(BASIS + "orte.json", {cache: "no-cache"}).then(function (r) { return r.json(); }).then(function (d) {
      if (!d.orte || d.orte.length < 2) return;
      var p = el("p", {"class": "sat-orte"}, [EN ? "Other places: " : "Andere Orte: "]);
      d.orte.forEach(function (o, i) {
        var url = BASIS + (o.standard ? "" : o.id + "/") + (EN ? "en/" : "");
        if (i) p.appendChild(document.createTextNode(" · "));
        p.appendChild(el("a", {href: url, text: EN ? o.name_en : o.name_de}));
      });
      ziel.appendChild(p);
    }).catch(function () {});
  }

  function start() {
    var zHeute = document.getElementById("sat-heute"), zListe = document.getElementById("sat-liste");
    var zOrte = document.getElementById("sat-orte");
    if (zOrte) orteLeiste(zOrte);
    if (!zHeute && !zListe) return;
    QUELLE = new URL((zHeute || zListe).getAttribute("data-quelle") || "satelliten.json", document.baseURI).href;
    [zHeute, zListe].forEach(function (z) { if (z) z.textContent = T.laden; });
    fetch(QUELLE, {cache: "no-cache"})
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (daten) {
        var jetzt = new Date();
        if (daten.ort) {
          ORT = daten.ort;
          try { setzeZone(daten.ort.tz || ZONE); } catch (f) { setzeZone("Europe/Berlin"); }
        }
        var alterH = (jetzt - new Date(daten.stand)) / 3600e3;
        var ereignisse = daten.ereignisse.filter(function (e) {
          if (alterH > 240) return false;
          if (alterH > 72 && istTransit(e)) return false;
          return true;
        });
        verknuepfe(ereignisse);
        if (alterH > 240) {
          [zHeute, zListe].forEach(function (z) { if (z) z.textContent = T.zualt; });
          return;
        }
        if (zHeute) { heute(zHeute, daten, ereignisse, jetzt); zHeute.appendChild(kopfzeile(daten, alterH)); }
        if (zListe) vollListe(zListe, daten, ereignisse, jetzt);
      })
      .catch(function () { [zHeute, zListe].forEach(function (z) { if (z) z.textContent = T.fehler; }); });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start); else start();
})();
