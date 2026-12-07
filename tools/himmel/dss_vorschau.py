"""Vorschaubilder der Messier-Objekte aus dem Digitized Sky Survey (DSS2 Farbe) holen.

Quelle: CDS hips2fits (https://alasky.cds.unistra.fr/hips-image-services/hips2fits), HiPS CDS/P/DSS2/color.
Bildrechte: Digitized Sky Survey - STScI/NASA, farbig und HiPS: CDS (Strasbourg).

Aufruf:  python dss_vorschau.py <sternkatalog.json> <zielordner>
Ergebnis: <zielordner>/M001.jpg ... und <zielordner>/dss.json {quelle, objekte: {m: {fov, b, h}}}
Ausschnitt: Norden oben, Osten links (wie am Himmel), Feld = 1,8 x groesste Ausdehnung, 0,2 bis 3 Grad.
Nur Standardbibliothek; vorhandene Bilder werden nicht neu geholt.
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

URL = "https://alasky.cds.unistra.fr/hips-image-services/hips2fits"
B, H = 480, 360
QUELLE = "Digitized Sky Survey – STScI/NASA; DSS2-Farbe und hips2fits: CDS Strasbourg"
# DSS2-Farbe zeigt hier orangenes Plattenrauschen (Sichtpruefung 7.12.2026): andere Durchmusterung nehmen
ERSATZ = {24: "CDS/P/PanSTARRS/DR1/color-z-zg-g", 25: "CDS/P/PanSTARRS/DR1/color-z-zg-g",
          26: "CDS/P/PanSTARRS/DR1/color-z-zg-g", 62: "CDS/P/DSS2/red"}
ERSATZ_QUELLE = {"CDS/P/PanSTARRS/DR1/color-z-zg-g": "Pan-STARRS1 DR1 (STScI/MAST), HiPS: CDS",
                 "CDS/P/DSS2/red": "Digitized Sky Survey (rot) – STScI/NASA, HiPS: CDS"}


def feld(maj, mi):
    groesse = max(maj or 0, mi or 0) / 60.0
    return round(min(3.0, max(0.2, 1.8 * groesse if groesse else 0.3)), 3)


def hole(ra, dec, fov, hips="CDS/P/DSS2/color"):
    q = urllib.parse.urlencode({"hips": hips, "width": B, "height": H, "fov": fov, "projection": "TAN",
                                "coordsys": "icrs", "ra": ra, "dec": dec, "format": "jpg"})
    req = urllib.request.Request(URL + "?" + q, headers={"User-Agent": "year-in-the-sky dss_vorschau"})
    with urllib.request.urlopen(req, timeout=60) as r:
        daten = r.read()
    if not daten.startswith(b"\xff\xd8"):
        raise RuntimeError("keine JPG-Antwort")
    return daten


def main():
    katalog = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    ziel = Path(sys.argv[2])
    ziel.mkdir(parents=True, exist_ok=True)
    objekte, fehler = {}, []
    for o in katalog["deepsky"]:
        m, ra, dec, maj, mi = o[0], o[2], o[3], o[5], o[6]
        fov = feld(maj, mi)
        datei = ziel / f"M{m:03d}.jpg"
        if not datei.exists():
            for versuch in range(3):
                try:
                    datei.write_bytes(hole(ra, dec, fov, ERSATZ.get(m, "CDS/P/DSS2/color")))
                    break
                except Exception as e:  # Netzfehler: kurz warten, dann erneut
                    if versuch == 2:
                        fehler.append(f"M{m}: {e}")
                    time.sleep(3)
            time.sleep(0.5)                 # den Dienst nicht draengen
        if datei.exists():
            objekte[str(m)] = {"fov": fov, "b": B, "h": H}
            if m in ERSATZ:
                objekte[str(m)]["quelle"] = ERSATZ_QUELLE[ERSATZ[m]]
            print(f"M{m:3d}  {fov:5.2f} Grad  {datei.stat().st_size // 1024} KB", flush=True)
    (ziel / "dss.json").write_text(json.dumps({"quelle": QUELLE, "objekte": objekte}, ensure_ascii=False, indent=0),
                                   encoding="utf-8", newline="\n")
    print(f"fertig: {len(objekte)} Bilder, {len(fehler)} Fehler", *fehler, sep="\n")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
