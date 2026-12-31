"""Baut ../jahr2027.json (Sonderpost fuer himmelsbot.py) aus den Texten hier."""
import json, os
DE, EN = "https://year-in-the-sky.github.io/himmelsjahr-2027/", "https://year-in-the-sky.github.io/en/himmelsjahr-2027/"
T = {
 "de": ("Alles Gute für 2027 und viele klare Nächte! ✨\n\nAm Himmel über Kiel:\n🪐 Jupiter und Mars im Februar, Saturn im Oktober\n🌘 2. August: Sonnenfinsternis, in Kiel zu 41 %\n🌠 12./13. August: Perseiden, Ausbruch möglich\n\nAlle Termine:\n" + DE,
        "#Astronomie #Sternenhimmel #Kiel #Himmelsjahr2027", "#Astronomie #Kiel"),
 "en": ("Happy New Year and clear skies for 2027! ✨\n\nIn the sky over Kiel, Germany:\n🪐 Jupiter and Mars in February, Saturn in October\n🌘 2 August: solar eclipse, 41% in Kiel\n🌠 12/13 August: Perseids, outburst possible\n\nAll dates:\n" + EN,
        "#Astronomy #Stargazing #Astrodon #Kiel", "#Astronomy #Kiel"),
 "ja": ("あけましておめでとうございます！✨\n2027年が、素敵な星空に出会える一年になりますように。\n\nドイツ北部・キールで見られる主な天文現象：\n🪐 2月 木星と火星が衝、10月 土星が衝\n🌘 8月2日 部分日食（最大41%）\n🌠 8月12～13日 ペルセウス座流星群、突発出現の可能性\n\n日時はすべてキールの現地時間です。\n詳細（英語ページ、日本語の画像あり）：\n" + EN + "#ja",
        "#天文 #星空 #日食", "#天文 #星空"),
 "ru": ("С Новым годом! Ясного неба в 2027 году! ✨\n\nНебо над Килем (Северная Германия):\n🪐 противостояния: Юпитер и Марс в феврале, Сатурн в октябре\n🌘 2 августа: частное солнечное затмение (41 %)\n🌠 12/13 августа: Персеиды, возможен всплеск\n\nВремя указано для Киля. Все даты (картинки на русском):\n" + EN + "#ru",
        "#астрономия #звёздноенебо #затмение", None),
}
KURZ = {"ru": "С Новым годом! Ясного неба в 2027 году! ✨\n\nНебо над Килем (Германия):\n🪐 Юпитер и Марс в феврале, Сатурн в октябре\n🌘 2 августа: частное солнечное затмение (41 %)\n🌠 12/13 августа: Персеиды\n\nВремя для Киля, картинки на русском:\n" + EN + "#ru"}
ALT = {
 "de": ["Neujahrsgruß „Alles Gute für 2027“ vor dem berechneten Sternenhimmel über Kiel zum Jahreswechsel, Blick nach Südosten: Jupiter und Mars beim Löwen, dazu Zwillinge, Orion und Sirius. Unten gezeichnete Förde mit Segelboot, Leuchtturm und Feuerwerk.",
        "Höhepunkte 2027 für Kiel. Sonnenfinsternis am 2. August, partiell von 10:18 bis 12:05 Uhr, Maximum 11:10 Uhr mit 41 % des Durchmessers; Karte mit der Zone der Totalität über Südspanien und Nordafrika. Nur mit Sonnenfilter beobachten. Weitere: Quadrantiden 3./4. Januar, Jupiter 10./11. und Mars 19./20. Februar in Opposition, Halbschatten-Mondfinsternis 21. Februar, Perseiden 12./13. August mit möglichem Ausbruch, Mond bedeckt Alcyone 25. August, Saturn in Opposition 17./18. Oktober, Geminiden 14./15. Dezember.",
        "Tabelle der Himmelsereignisse über Kiel von Januar bis Juni 2027 mit Datum und Uhrzeit, dazu Neu- und Vollmond. Mit Stern markiert: Quadrantiden, Mond nahe Elnath, ringförmige Sonnenfinsternis am 6. Februar (nicht in Kiel), Jupiter und Mars in Opposition, Halbschatten-Mondfinsternis und Mars nahe η Leonis.",
        "Tabelle der Himmelsereignisse über Kiel von Juli bis Dezember 2027 mit Datum und Uhrzeit, dazu Neu- und Vollmond. Mit Stern markiert: Südliche Delta-Aquariiden, Sonnenfinsternis am 2. August, Perseiden, Mond bedeckt Alcyone, Komet 45P, Saturn in Opposition, Orioniden, Andromediden und Geminiden."],
 "en": ["“Happy New Year 2027” above the computed night sky over Kiel at New Year, looking south-east: Jupiter and Mars near Leo, with Gemini, Orion and Sirius. Below, a drawn fjord with a sailing boat, a lighthouse and fireworks.",
        "Highlights of 2027 for Kiel. Solar eclipse on 2 August, partial from 10:18 to 12:05, maximum at 11:10 with 41% of the diameter covered; map of the path of totality across southern Spain and North Africa. Use a certified solar filter. Also: Quadrantids 3/4 January, Jupiter 10/11 and Mars 19/20 February at opposition, penumbral lunar eclipse 21 February, Perseids 12/13 August with a possible outburst, Moon occults Alcyone 25 August, Saturn at opposition 17/18 October, Geminids 14/15 December.",
        "Table of sky events over Kiel from January to June 2027 with dates and times, plus new and full Moons. Starred: Quadrantids, Moon near Elnath, annular solar eclipse on 6 February (not in Kiel), Jupiter and Mars at opposition, penumbral lunar eclipse and Mars near η Leonis.",
        "Table of sky events over Kiel from July to December 2027 with dates and times, plus new and full Moons. Starred: Southern Delta Aquariids, solar eclipse on 2 August, Perseids, Moon occults Alcyone, Comet 45P, Saturn at opposition, Orionids, Andromedids and Geminids."],
 "ja": ["「素敵な星空に出会える一年に 2027」の文字と、年明け0時にキールから見た南東の星空（計算による）。しし座の近くに木星と火星、ほかにふたご座、オリオン座、シリウス。下には帆船、灯台、花火のある入り江のイラスト。",
        "2027年にキールで見られる注目現象。8月2日の日食はキールでは部分日食で、10:18から12:05まで、最大は11:10で、太陽の直径の41%が欠ける。スペイン南部と北アフリカを通る皆既帯の地図。観察には専用の日食グラスが必要。ほかに、しぶんぎ座流星群（1月3～4日）、木星の衝（2月10～11日）、火星の衝（2月19～20日）、半影月食（2月21日）、ペルセウス座流星群（8月12～13日、突発出現の可能性）、月がアルキオネを隠す現象（8月25日）、土星の衝（10月17～18日）、ふたご座流星群（12月14～15日）。",
        "2027年1月から6月にキールで見られる天文現象の一覧表。日付、現地時刻、新月と満月を掲載。注目は、しぶんぎ座流星群、月とエルナトの接近、2月6日の金環日食（キールでは見えない）、木星と火星の衝、半影月食、火星としし座η星の接近。",
        "2027年7月から12月にキールで見られる天文現象の一覧表。日付、現地時刻、新月と満月を掲載。注目は、みずがめ座δ南流星群、8月2日の日食、ペルセウス座流星群、月がアルキオネを隠す現象、45P彗星、土星の衝、オリオン座流星群、アンドロメダ座流星群、ふたご座流星群。"],
 "ru": ["Надпись «С Новым годом! 2027» на фоне рассчитанного звёздного неба над Килем в новогоднюю полночь, вид на юго-восток: Юпитер и Марс рядом со Львом, Близнецы, Орион и Сириус. Внизу нарисован залив с парусником, маяком и фейерверком.",
        "Главные события 2027 года для Киля. Солнечное затмение 2 августа, частное с 10:18 до 12:05, максимум в 11:10, закрыт 41 % диаметра Солнца; карта полосы полной фазы через юг Испании и Северную Африку. Наблюдать только через солнечный фильтр. Также: Квадрантиды 3/4 января, противостояния Юпитера 10/11 и Марса 19/20 февраля, полутеневое лунное затмение 21 февраля, Персеиды 12/13 августа (возможен всплеск), покрытие Альционы Луной 25 августа, противостояние Сатурна 17/18 октября, Геминиды 14/15 декабря.",
        "Таблица небесных событий над Килем с января по июнь 2027 года: даты, местное время, новолуния и полнолуния. Звёздочкой отмечены Квадрантиды, Луна рядом с Эльнатом, кольцеобразное солнечное затмение 6 февраля (не видно в Киле), противостояния Юпитера и Марса, полутеневое лунное затмение и Марс рядом с η Льва.",
        "Таблица небесных событий над Килем с июля по декабрь 2027 года: даты, местное время, новолуния и полнолуния. Звёздочкой отмечены Южные дельта-Аквариды, солнечное затмение 2 августа, Персеиды, покрытие Альционы Луной, комета 45P, противостояние Сатурна, Ориониды, Андромедиды и Геминиды."],
}
posts = []
for spr, (text, mt, bt) in T.items():
    p = {"sprache": spr, "text": text, "mastodon_tags": mt}
    if bt:
        p["bluesky_tags"] = bt
    if spr in KURZ:
        p["bluesky_text"] = KURZ[spr]
    p["bilder"] = [{"datei": f"jahr2027/{n}_{spr}.png", "alt": a} for n, a in zip(("1_titel", "2_hoehepunkte", "3_jan-jun", "4_jul-dez"), ALT[spr])]
    posts.append(p)
z = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "jahr2027.json")
with open(z, "w", encoding="utf-8", newline="\n") as f:
    json.dump({"schluessel": "sonder-2027-01-01-jahr2027", "posts": posts}, f, ensure_ascii=False, indent=1)
    f.write("\n")
