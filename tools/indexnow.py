#!/usr/bin/env python3
"""Meldet alle Adressen aus sitemap.xml per IndexNow an Bing und die anderen IndexNow-Suchmaschinen.

Der Schluessel liegt oeffentlich als /<key>.txt auf der Seite (make_site.py, INDEXNOW_KEY).
Aufruf: python tools/indexnow.py [--probe]   (nach einem Seiten-Deploy; nicht oefter als noetig)
Nur Standardbibliothek."""
import json, re, sys, urllib.request

SEITE = "https://year-in-the-sky.github.io"
KEY = "2baab12fbafea303a9f59be36390d8a6"


def main():
    with urllib.request.urlopen(f"{SEITE}/sitemap.xml", timeout=30) as r:
        urls = re.findall(r"<loc>(.*?)</loc>", r.read().decode("utf-8"))
    with urllib.request.urlopen(f"{SEITE}/{KEY}.txt", timeout=30) as r:   # ohne erreichbaren Schluessel lehnt IndexNow ab
        if r.read().decode().strip() != KEY:
            sys.exit("Schluesseldatei passt nicht")
    print(len(urls), "Adressen")
    if "--probe" in sys.argv:
        return
    for i in range(0, len(urls), 10000):
        daten = json.dumps({"host": "year-in-the-sky.github.io", "key": KEY,
                            "keyLocation": f"{SEITE}/{KEY}.txt", "urlList": urls[i:i + 10000]}).encode()
        req = urllib.request.Request("https://api.indexnow.org/indexnow", data=daten,
                                     headers={"Content-Type": "application/json; charset=utf-8",
                                              "User-Agent": "year-in-the-sky-indexnow"})
        with urllib.request.urlopen(req, timeout=60) as r:
            print("IndexNow:", r.status)   # 200/202 = angenommen


if __name__ == "__main__":
    main()
