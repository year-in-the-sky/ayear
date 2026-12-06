#!/usr/bin/env python3
"""bundeln.py <seite.html> <ziel.html> - Stylesheets und Skripte (lokale Dateien) in eine einzige HTML-Datei einbetten,
damit die Seite ohne Server per Doppelklick laeuft (file://)."""
import pathlib
import re
import sys


def main():
    quelle, ziel = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    ordner = quelle.parent
    s = quelle.read_text(encoding="utf-8")

    def css(m):
        return "<style>\n" + (ordner / m.group(1)).read_text(encoding="utf-8") + "\n</style>"

    def js(m):
        code = (ordner / m.group(1)).read_text(encoding="utf-8").replace("</script", "<\\/script")
        return "<script>\n" + code + "\n</script>"

    s = re.sub(r'<link rel="stylesheet" href="([^":]+)">', css, s)
    s = re.sub(r'<script src="([^":]+)"></script>', js, s)
    ziel.write_text(s, encoding="utf-8", newline="\n")
    print(f"{ziel}: {ziel.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
