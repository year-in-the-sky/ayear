#!/usr/bin/env python3
"""weltorte_bauen.py - Ortsliste und Zeitzonenpunkte fuer /himmel/ aus GeoNames bauen.

Aufruf: weltorte_bauen.py <cities15000.txt> <countryInfo.txt> <AUSORDNER>

Quelle: GeoNames (https://www.geonames.org/, CC BY 4.0), Dateien
  https://download.geonames.org/export/dump/cities15000.zip und countryInfo.txt.
Ergebnis in AUSORDNER:
  weltorte.json     etwa 280 Orte zur Auswahl auf /himmel/: Landeshauptstaedte und Grossstaedte in Deutschland,
                    Hauptstaedte (Staaten ab 3 Mio. Einwohner, in Europa alle), einige Weltstaedte, dazu Sternwarten
                    und Dark-Sky-Orte (Koordinaten unten von Hand, aus den Angaben der Sternwarten bzw. Parks).
                    {"v":1, "quelle":..., "orte":[{"id","name_de","name_en","land","gruppe","lat","lon","hoehe","tz"}]}
                    gruppe: "de" (Deutschland), "stw" (Sternwarten und Dark-Sky-Orte), sonst der Kontinent aus
                    countryInfo ("eu", "as", "af", "na", "sa", "oc").
                    Ländernamen setzt die Seite aus dem ISO-Code (Intl.DisplayNames).
  zonenpunkte.json  Staedte ab 15 000 Einwohnern, je Zelle von 0,5 Grad die groesste, mit ihrer IANA-Zone:
                    {"v":1, "zonen":[...], "p":[lat*10, lon*10, zonenindex, ...]}. Damit leitet die Seite bei freien
                    Koordinaten die Zone ueber die naechste Stadt ab (weit draussen auf See: Etc/GMT nach der Laenge).

/himmel/orte.json (data/orte.json) bleibt davon getrennt: diese Liste liest auch der Satelliten-Container.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

# Deutschland: alle Staedte ab GROSS_DE Einwohnern, dazu diese (Landeshauptstaedte, Norden)
GROSS_DE = 150000
EXTRA_DE = ["Kiel", "Schwerin", "Potsdam", "Magdeburg", "Mainz", "Wiesbaden", "Saarbrücken", "Erfurt", "Flensburg",
            "Neumünster", "Lübeck", "Husum", "Stralsund", "Universitäts- und Hansestadt Greifswald", "Cuxhaven", "Bremerhaven", "Oldenburg",
            "Osnabrück", "Göttingen", "Rostock", "Wilhelmshaven", "Emden", "Lüneburg", "Heide", "Wismar",
            "Neubrandenburg", "Jena", "Regensburg", "Würzburg", "Trier", "Konstanz", "Passau", "Freiburg", "Ulm",
            "Cottbus", "Görlitz", "Kassel", "Rendsburg", "Schleswig", "Itzehoe"]
GRUPPEN = ["de", "stw", "eu", "as", "af", "na", "sa", "oc", "an"]
MIO = 3000000                      # Hauptstaedte ausserhalb Europas nur von Staaten ab 3 Mio. Einwohnern
# weitere Staedte der Welt (Land, Name in GeoNames)
WELT = [("US", "New York City"), ("US", "Los Angeles"), ("US", "Chicago"), ("US", "Houston"), ("US", "Denver"),
        ("US", "Phoenix"), ("US", "San Francisco"), ("US", "Seattle"), ("US", "Miami"), ("US", "Anchorage"),
        ("US", "Honolulu"), ("CA", "Toronto"), ("CA", "Vancouver"), ("CA", "Montréal"), ("BR", "Rio de Janeiro"),
        ("BR", "São Paulo"), ("AU", "Sydney"), ("AU", "Melbourne"), ("AU", "Perth"), ("AU", "Brisbane"),
        ("NZ", "Auckland"), ("NZ", "Christchurch"), ("ZA", "Cape Town"), ("ZA", "Johannesburg"), ("CN", "Shanghai"),
        ("HK", "Hong Kong"), ("IN", "Mumbai"), ("JP", "Osaka"), ("TR", "Istanbul"), ("AE", "Dubai"),
        ("ES", "Barcelona"), ("IT", "Milan"), ("NO", "Tromsø"), ("SE", "Kiruna"), ("FI", "Rovaniemi"),
        ("ES", "Santa Cruz de Tenerife"), ("ES", "Las Palmas de Gran Canaria"), ("CL", "Antofagasta"),
        ("CL", "La Serena"), ("AR", "Ushuaia"), ("RU", "Saint Petersburg"), ("RU", "Novosibirsk"),
        ("RU", "Vladivostok"), ("IS", "Akureyri"), ("GL", "Nuuk"), ("CH", "Zürich"), ("AT", "Innsbruck"),
        ("AT", "Graz"), ("FR", "Marseille"), ("GB", "Edinburgh"), ("PT", "Porto"), ("NA", "Windhoek"), ("BO", "La Paz")]

# Sternwarten und Dark-Sky-Orte: id, de, en, Land, lat, lon, Hoehe m, Zone
STW = [
    ("roque-de-los-muchachos", "La Palma, Roque de los Muchachos", "La Palma, Roque de los Muchachos", "ES",
     28.7594, -17.8919, 2396, "Atlantic/Canary"),
    ("teide", "Teneriffa, Observatorium Teide", "Tenerife, Teide Observatory", "ES", 28.3003, -16.5097, 2390,
     "Atlantic/Canary"),
    ("calar-alto", "Calar Alto (Almería)", "Calar Alto (Almería)", "ES", 37.2236, -2.5461, 2168, "Europe/Madrid"),
    ("pic-du-midi", "Pic du Midi", "Pic du Midi", "FR", 42.9364, 0.1425, 2877, "Europe/Paris"),
    ("paranal", "Paranal (ESO, Atacama)", "Paranal (ESO, Atacama)", "CL", -24.6272, -70.4042, 2635, "America/Santiago"),
    ("la-silla", "La Silla (ESO)", "La Silla (ESO)", "CL", -29.2611, -70.7314, 2400, "America/Santiago"),
    ("chajnantor", "Chajnantor (ALMA, Atacama)", "Chajnantor (ALMA, Atacama)", "CL", -23.0229, -67.7552, 5058,
     "America/Santiago"),
    ("san-pedro-de-atacama", "San Pedro de Atacama", "San Pedro de Atacama", "CL", -22.9087, -68.1997, 2408,
     "America/Santiago"),
    ("cerro-pachon", "Cerro Pachón (Rubin-Observatorium)", "Cerro Pachón (Rubin Observatory)", "CL", -30.2446, -70.7494,
     2663, "America/Santiago"),
    ("cerro-tololo", "Cerro Tololo", "Cerro Tololo", "CL", -30.1691, -70.8063, 2207, "America/Santiago"),
    ("mauna-kea", "Mauna Kea (Hawaii)", "Mauna Kea (Hawaii)", "US", 19.8207, -155.4681, 4205, "Pacific/Honolulu"),
    ("haleakala", "Haleakalā (Maui)", "Haleakalā (Maui)", "US", 20.7083, -156.2567, 3055, "Pacific/Honolulu"),
    ("kitt-peak", "Kitt Peak (Arizona)", "Kitt Peak (Arizona)", "US", 31.9633, -111.6000, 2096, "America/Phoenix"),
    ("palomar", "Palomar (Kalifornien)", "Palomar (California)", "US", 33.3564, -116.8650, 1712, "America/Los_Angeles"),
    ("mcdonald", "McDonald-Observatorium (Texas)", "McDonald Observatory (Texas)", "US", 30.6797, -104.0247, 2070,
     "America/Chicago"),
    ("jasper", "Jasper (Dark-Sky-Park)", "Jasper (dark-sky preserve)", "CA", 52.8737, -118.0814, 1060,
     "America/Edmonton"),
    ("siding-spring", "Siding Spring (Australien)", "Siding Spring (Australia)", "AU", -31.2733, 149.0617, 1165,
     "Australia/Sydney"),
    ("tekapo", "Tekapo, Mount John (Aoraki Mackenzie)", "Tekapo, Mount John (Aoraki Mackenzie)", "NZ", -43.9853,
     170.4650, 1029, "Pacific/Auckland"),
    ("sutherland", "Sutherland (SALT, Südafrika)", "Sutherland (SALT, South Africa)", "ZA", -32.3760, 20.8107, 1798,
     "Africa/Johannesburg"),
    ("gamsberg", "Namibia, Gamsberg (H.E.S.S.)", "Namibia, Gamsberg (H.E.S.S.)", "NA", -23.2717, 16.5033, 1800,
     "Africa/Windhoek"),
    ("namibrand", "Namibia, NamibRand", "Namibia, NamibRand", "NA", -24.9500, 16.0500, 1000, "Africa/Windhoek"),
    ("abisko", "Abisko (Polarlicht)", "Abisko (aurora)", "SE", 68.3495, 18.8312, 380, "Europe/Stockholm"),
    ("galloway", "Galloway Forest (Dark-Sky-Park)", "Galloway Forest (dark-sky park)", "GB", 55.1100, -4.4900, 200,
     "Europe/London"),
    ("zselic", "Zselic (Sternenpark)", "Zselic (starry sky park)", "HU", 46.2400, 17.7700, 300, "Europe/Budapest"),
    ("westhavelland", "Sternenpark Westhavelland (Gülpe)", "Westhavelland dark-sky reserve (Gülpe)", "DE", 52.7339,
     12.2286, 30, "Europe/Berlin"),
    ("rhoen", "Sternenpark Rhön (Wasserkuppe)", "Rhön dark-sky reserve (Wasserkuppe)", "DE", 50.4983, 9.9375, 950,
     "Europe/Berlin"),
    ("eifel", "Sternenpark Nationalpark Eifel", "Eifel National Park dark-sky park", "DE", 50.5800, 6.4300, 500,
     "Europe/Berlin"),
    ("winklmoosalm", "Sternenpark Winklmoosalm", "Winklmoosalm dark-sky park", "DE", 47.6667, 12.5333, 1160,
     "Europe/Berlin"),
    ("spiekeroog", "Sterneninsel Spiekeroog", "Spiekeroog dark-sky island", "DE", 53.7722, 7.6986, 5, "Europe/Berlin"),
    ("pellworm", "Sterneninsel Pellworm", "Pellworm dark-sky island", "DE", 54.5300, 8.6500, 1, "Europe/Berlin"),
    ("wendelstein", "Wendelstein-Observatorium", "Wendelstein Observatory", "DE", 47.7036, 12.0122, 1838,
     "Europe/Berlin"),
    ("sonneberg", "Sternwarte Sonneberg", "Sonneberg Observatory", "DE", 50.3786, 11.1897, 640, "Europe/Berlin"),
    ("tautenburg", "Karl-Schwarzschild-Observatorium Tautenburg", "Karl Schwarzschild Observatory Tautenburg", "DE",
     50.9806, 11.7111, 341, "Europe/Berlin"),
]

# Deutsche und englische Namen, wo GeoNames (name) anders schreibt; (de, en)
NAMEN = {
    "Munich": ("München", "Munich"), "Nuremberg": ("Nürnberg", "Nuremberg"), "Köln": ("Köln", "Cologne"),
    "Hannover": ("Hannover", "Hanover"), "Freiburg": ("Freiburg im Breisgau", "Freiburg"),
    "Halle (Saale)": ("Halle (Saale)", "Halle"), "Frankfurt am Main": ("Frankfurt am Main", "Frankfurt"),
    "Ludwigshafen am Rhein": ("Ludwigshafen", "Ludwigshafen"), "Mülheim": ("Mülheim an der Ruhr", "Mülheim"),
    "Vienna": ("Wien", "Vienna"), "Prague": ("Prag", "Prague"), "Warsaw": ("Warschau", "Warsaw"),
    "Moscow": ("Moskau", "Moscow"), "Rome": ("Rom", "Rome"), "Lisbon": ("Lissabon", "Lisbon"),
    "Copenhagen": ("Kopenhagen", "Copenhagen"), "Brussels": ("Brüssel", "Brussels"), "Athens": ("Athen", "Athens"),
    "Bucharest": ("Bukarest", "Bucharest"), "Belgrade": ("Belgrad", "Belgrade"), "Kyiv": ("Kiew", "Kyiv"),
    "Kiev": ("Kiew", "Kyiv"), "Beijing": ("Peking", "Beijing"), "New Delhi": ("Neu-Delhi", "New Delhi"),
    "Cairo": ("Kairo", "Cairo"), "Mexico City": ("Mexiko-Stadt", "Mexico City"), "Tokyo": ("Tokio", "Tokyo"),
    "Washington": ("Washington, D.C.", "Washington, D.C."), "Luxembourg": ("Luxemburg", "Luxembourg"),
    "Reykjavík": ("Reykjavík", "Reykjavík"), "Nicosia": ("Nikosia", "Nicosia"), "Valletta": ("Valletta", "Valletta"),
    "Chisinau": ("Chișinău", "Chișinău"), "Tirana": ("Tirana", "Tirana"), "Skopje": ("Skopje", "Skopje"),
    "Sofia": ("Sofia", "Sofia"), "Vilnius": ("Wilna (Vilnius)", "Vilnius"), "Tallinn": ("Tallinn", "Tallinn"),
    "Riga": ("Riga", "Riga"), "Minsk": ("Minsk", "Minsk"), "Bern": ("Bern", "Bern"), "Vaduz": ("Vaduz", "Vaduz"),
    "Monaco": ("Monaco", "Monaco"), "San Marino": ("San Marino", "San Marino"), "Vatican City": ("Vatikanstadt", "Vatican City"),
    "Andorra la Vella": ("Andorra la Vella", "Andorra la Vella"), "Podgorica": ("Podgorica", "Podgorica"),
    "Sarajevo": ("Sarajevo", "Sarajevo"), "Zagreb": ("Zagreb", "Zagreb"), "Ljubljana": ("Ljubljana", "Ljubljana"),
    "Bratislava": ("Bratislava (Pressburg)", "Bratislava"), "Budapest": ("Budapest", "Budapest"),
    "The Hague": ("Den Haag", "The Hague"), "Amsterdam": ("Amsterdam", "Amsterdam"), "Paris": ("Paris", "Paris"),
    "London": ("London", "London"), "Dublin": ("Dublin", "Dublin"), "Madrid": ("Madrid", "Madrid"),
    "Oslo": ("Oslo", "Oslo"), "Stockholm": ("Stockholm", "Stockholm"), "Helsinki": ("Helsinki", "Helsinki"),
    "Pristina": ("Pristina", "Pristina"), "Tbilisi": ("Tiflis", "Tbilisi"), "Yerevan": ("Jerewan", "Yerevan"),
    "Baku": ("Baku", "Baku"), "Ankara": ("Ankara", "Ankara"), "Istanbul": ("Istanbul", "Istanbul"),
    "Milan": ("Mailand", "Milan"), "Saint Petersburg": ("Sankt Petersburg", "Saint Petersburg"),
    "New York City": ("New York", "New York"), "Montréal": ("Montreal", "Montreal"), "Cape Town": ("Kapstadt", "Cape Town"),
    "Tromsø": ("Tromsø", "Tromsø"), "Zürich": ("Zürich", "Zurich"), "Marseille": ("Marseille", "Marseille"),
    "Hong Kong": ("Hongkong", "Hong Kong"), "Singapore": ("Singapur", "Singapore"), "Seoul": ("Seoul", "Seoul"),
    "Taipei": ("Taipeh", "Taipei"), "Hanoi": ("Hanoi", "Hanoi"), "Bangkok": ("Bangkok", "Bangkok"),
    "Kuwait City": ("Kuwait-Stadt", "Kuwait City"), "Riyadh": ("Riad", "Riyadh"), "Tehran": ("Teheran", "Tehran"),
    "Baghdad": ("Bagdad", "Baghdad"), "Damascus": ("Damaskus", "Damascus"), "Jerusalem": ("Jerusalem", "Jerusalem"),
    "Beirut": ("Beirut", "Beirut"), "Amman": ("Amman", "Amman"), "Kabul": ("Kabul", "Kabul"),
    "Algiers": ("Algier", "Algiers"), "Tunis": ("Tunis", "Tunis"), "Tripoli": ("Tripolis", "Tripoli"),
    "Khartoum": ("Khartum", "Khartoum"), "Addis Ababa": ("Addis Abeba", "Addis Ababa"),
    "Mogadishu": ("Mogadischu", "Mogadishu"), "Dakar": ("Dakar", "Dakar"), "Havana": ("Havanna", "Havana"),
    "Panamá": ("Panama-Stadt", "Panama City"), "Panama City": ("Panama-Stadt", "Panama City"),
    "Bogotá": ("Bogotá", "Bogotá"), "Brasília": ("Brasília", "Brasília"), "Asunción": ("Asunción", "Asunción"),
    "Santiago": ("Santiago de Chile", "Santiago de Chile"), "Buenos Aires": ("Buenos Aires", "Buenos Aires"),
    "Lima": ("Lima", "Lima"), "Quito": ("Quito", "Quito"), "Caracas": ("Caracas", "Caracas"),
    "Montevideo": ("Montevideo", "Montevideo"), "La Paz": ("La Paz", "La Paz"), "Sucre": ("Sucre", "Sucre"),
    "Ulan Bator": ("Ulaanbaatar", "Ulaanbaatar"), "Ulaanbaatar": ("Ulaanbaatar", "Ulaanbaatar"),
    "Kathmandu": ("Kathmandu", "Kathmandu"), "Dhaka": ("Dhaka", "Dhaka"), "Manila": ("Manila", "Manila"),
    "Jakarta": ("Jakarta", "Jakarta"), "Kuala Lumpur": ("Kuala Lumpur", "Kuala Lumpur"),
    "Phnom Penh": ("Phnom Penh", "Phnom Penh"), "Vientiane": ("Vientiane", "Vientiane"),
    "Nay Pyi Taw": ("Naypyidaw", "Naypyidaw"), "Canberra": ("Canberra", "Canberra"), "Wellington": ("Wellington", "Wellington"),
    "Ottawa": ("Ottawa", "Ottawa"), "Mexico": ("Mexiko-Stadt", "Mexico City"), "Nairobi": ("Nairobi", "Nairobi"),
    "Pretoria": ("Pretoria", "Pretoria"), "Windhoek": ("Windhuk", "Windhoek"), "Antananarivo": ("Antananarivo", "Antananarivo"),
    "Abu Dhabi": ("Abu Dhabi", "Abu Dhabi"), "Doha": ("Doha", "Doha"), "Muscat": ("Maskat", "Muscat"),
    "Sanaa": ("Sanaa", "Sanaa"), "Islamabad": ("Islamabad", "Islamabad"), "Tashkent": ("Taschkent", "Tashkent"),
    "Astana": ("Astana", "Astana"), "Bishkek": ("Bischkek", "Bishkek"), "Dushanbe": ("Duschanbe", "Dushanbe"),
    "Ashgabat": ("Aşgabat", "Ashgabat"), "Pyongyang": ("Pjöngjang", "Pyongyang"), "Colombo": ("Colombo", "Colombo"),
    "Sri Jayewardenepura Kotte": ("Sri Jayewardenepura Kotte", "Sri Jayawardenepura Kotte"),
    "Rabat": ("Rabat", "Rabat"), "Accra": ("Accra", "Accra"), "Abuja": ("Abuja", "Abuja"), "Luanda": ("Luanda", "Luanda"),
    "Kinshasa": ("Kinshasa", "Kinshasa"), "Lusaka": ("Lusaka", "Lusaka"), "Harare": ("Harare", "Harare"),
    "Maputo": ("Maputo", "Maputo"), "Kampala": ("Kampala", "Kampala"), "Kigali": ("Kigali", "Kigali"),
    "Dodoma": ("Dodoma", "Dodoma"), "Djibouti": ("Dschibuti", "Djibouti"), "Asmara": ("Asmara", "Asmara"),
    "Juba": ("Juba", "Juba"), "N'Djamena": ("N’Djamena", "N’Djamena"), "Niamey": ("Niamey", "Niamey"),
    "Bamako": ("Bamako", "Bamako"), "Ouagadougou": ("Ouagadougou", "Ouagadougou"), "Conakry": ("Conakry", "Conakry"),
    "Freetown": ("Freetown", "Freetown"), "Monrovia": ("Monrovia", "Monrovia"), "Lomé": ("Lomé", "Lomé"),
    "Porto-Novo": ("Porto-Novo", "Porto-Novo"), "Yaoundé": ("Jaunde", "Yaoundé"), "Libreville": ("Libreville", "Libreville"),
    "Brazzaville": ("Brazzaville", "Brazzaville"), "Bangui": ("Bangui", "Bangui"), "Nouakchott": ("Nouakchott", "Nouakchott"),
    "Gaborone": ("Gaborone", "Gaborone"), "Maseru": ("Maseru", "Maseru"), "Mbabane": ("Mbabane", "Mbabane"),
    "Lilongwe": ("Lilongwe", "Lilongwe"), "Port Louis": ("Port Louis", "Port Louis"), "Gitega": ("Gitega", "Gitega"),
    "Port Moresby": ("Port Moresby", "Port Moresby"), "Kingston": ("Kingston", "Kingston"),
    "Port-au-Prince": ("Port-au-Prince", "Port-au-Prince"), "Santo Domingo": ("Santo Domingo", "Santo Domingo"),
    "San Juan": ("San Juan", "San Juan"), "Guatemala City": ("Guatemala-Stadt", "Guatemala City"),
    "Tegucigalpa": ("Tegucigalpa", "Tegucigalpa"), "San Salvador": ("San Salvador", "San Salvador"),
    "Managua": ("Managua", "Managua"), "San José": ("San José", "San José"), "Port of Spain": ("Port of Spain", "Port of Spain"),
    "Paramaribo": ("Paramaribo", "Paramaribo"), "Georgetown": ("Georgetown", "Georgetown"),
    "Dili": ("Dili", "Dili"), "Thimphu": ("Thimphu", "Thimphu"), "Manama": ("Manama", "Manama"),
    "Male": ("Malé", "Malé"), "Suva": ("Suva", "Suva"), "Ho Chi Minh City": ("Ho-Chi-Minh-Stadt", "Ho Chi Minh City"),
    "Nuuk": ("Nuuk", "Nuuk"), "Akureyri": ("Akureyri", "Akureyri"), "Kiruna": ("Kiruna", "Kiruna"),
    "Santa Cruz de Tenerife": ("Santa Cruz de Tenerife", "Santa Cruz de Tenerife"),
    "Universitäts- und Hansestadt Greifswald": ("Greifswald", "Greifswald"),
    "Las Palmas de Gran Canaria": ("Las Palmas (Gran Canaria)", "Las Palmas (Gran Canaria)"),
}


def slug(s):
    s = s.replace("ß", "ss").replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("Ä", "ae") \
        .replace("Ö", "oe").replace("Ü", "ue")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def lies(pfad):
    z = []
    for l in Path(pfad).read_text(encoding="utf-8").splitlines():
        x = l.split("\t")
        z.append({"gid": int(x[0]), "name": x[1], "ascii": x[2], "lat": float(x[4]), "lon": float(x[5]), "fc": x[7],
                  "cc": x[8], "pop": int(x[14] or 0), "ele": x[15], "dem": x[16], "tz": x[17]})
    return z


def laender(pfad):
    d = {}
    for l in Path(pfad).read_text(encoding="utf-8").splitlines():
        if l.startswith("#") or not l.strip():
            continue
        x = l.split("\t")
        d[x[0]] = {"name": x[4], "pop": int(x[7] or 0), "kont": x[8]}
    return d


def hoehe(c):
    for k in ("ele", "dem"):
        try:
            v = int(c[k])
            if v > -500:
                return v
        except ValueError:
            pass
    return 0


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    staedte = [c for c in lies(sys.argv[1]) if c["fc"] != "PPLX"]
    land = laender(sys.argv[2])
    aus = Path(sys.argv[3])

    def finde(cc, name):
        k = [c for c in staedte if c["cc"] == cc and (c["name"] == name or c["ascii"] == name)]
        if not k:
            sys.exit(f"nicht gefunden: {cc} {name}")
        return max(k, key=lambda c: c["pop"])

    gewaehlt = {}                                  # gid -> (gruppe, stadt)
    for c in staedte:
        if c["cc"] == "DE" and c["pop"] >= GROSS_DE:
            gewaehlt[c["gid"]] = ("de", c)
    for n in EXTRA_DE:
        c = finde("DE", n)
        gewaehlt[c["gid"]] = ("de", c)
    for c in staedte:
        if c["fc"] != "PPLC" or c["cc"] not in land or c["cc"] == "DE" and c["gid"] in gewaehlt:
            continue
        l = land[c["cc"]]
        if c["cc"] == "DE":
            gewaehlt[c["gid"]] = ("de", c)
        elif l["kont"] == "EU" or l["pop"] >= MIO:
            gewaehlt[c["gid"]] = (l["kont"].lower(), c)
    for cc, n in WELT:
        c = finde(cc, n)
        gewaehlt.setdefault(c["gid"], (land[cc]["kont"].lower(), c))

    orte, ids = [], set()

    def neu(oid, de, en, cc, gruppe, lat, lon, h, tz):
        oid = oid or slug(de)
        if oid in ids:                             # gleiche Namen (z. B. zwei "Santiago") unterscheiden
            oid = f"{oid}-{cc.lower()}"
        assert oid not in ids, oid
        ids.add(oid)
        orte.append({"id": oid, "name_de": de, "name_en": en, "land": cc, "gruppe": gruppe,
                     "lat": round(lat, 4), "lon": round(lon, 4), "hoehe": int(h), "tz": tz})

    for gruppe, c in sorted(gewaehlt.values(), key=lambda gc: (gc[1]["cc"], -gc[1]["pop"])):
        de, en = NAMEN.get(c["name"], (c["name"], c["name"]))
        neu(None, de, en, c["cc"], gruppe, c["lat"], c["lon"], hoehe(c), c["tz"])
    for oid, de, en, cc, lat, lon, h, tz in STW:
        neu(oid, de, en, cc, "stw", lat, lon, h, tz)
    orte.sort(key=lambda o: (GRUPPEN.index(o["gruppe"]), o["land"], o["name_de"]))
    # Kiel steht schon in orte.json (Sternwarte der HAW, Standardort); die Seite legt beide Listen zusammen
    orte = [o for o in orte if o["id"] != "kiel"]
    quelle = "GeoNames (geonames.org, CC BY 4.0); Sternwarten und Dark-Sky-Orte von Hand"
    (aus / "weltorte.json").write_text(
        '{"v": 1, "quelle": ' + json.dumps(quelle, ensure_ascii=False) + ', "orte": [\n'
        + ",\n".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in orte) + "\n]}\n",
        encoding="utf-8", newline="\n")

    # Zonenpunkte: je Zelle 0,5 Grad die groesste Stadt
    zelle = {}
    for c in staedte:
        k = (int((c["lat"] + 90) * 2), int((c["lon"] + 180) * 2))
        if k not in zelle or c["pop"] > zelle[k]["pop"]:
            zelle[k] = c
    zonen = sorted({c["tz"] for c in zelle.values() if c["tz"]})
    zi = {z: i for i, z in enumerate(zonen)}
    p = []
    for c in sorted(zelle.values(), key=lambda c: (c["lat"], c["lon"])):
        if c["tz"]:
            p += [round(c["lat"] * 10), round(c["lon"] * 10), zi[c["tz"]]]
    for o in orte:                                 # Sternwarten mit ihrer Zone dazu (oft weit ab von Staedten)
        if o["gruppe"] == "stw":
            if o["tz"] not in zi:
                zi[o["tz"]] = len(zonen)
                zonen.append(o["tz"])
            p += [round(o["lat"] * 10), round(o["lon"] * 10), zi[o["tz"]]]
    (aus / "zonenpunkte.json").write_text(json.dumps({"v": 1, "quelle": "GeoNames (geonames.org, CC BY 4.0)",
                                                      "zonen": zonen, "p": p}, separators=(",", ":")) + "\n",
                                          encoding="utf-8", newline="\n")
    from collections import Counter
    print(len(orte), "Orte", dict(Counter(o["gruppe"] for o in orte)), "|", len(p) // 3, "Zonenpunkte,", len(zonen), "Zonen")


if __name__ == "__main__":
    main()
