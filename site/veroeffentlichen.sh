#!/bin/bash
# ayear: gebaute Seite als neuen Git-Verlauf (ein einziger Commit) nach year-in-the-sky.github.io veroeffentlichen
#
# Aufruf: veroeffentlichen.sh <SEITE> <KLON> [--trocken]
#   SEITE     Ordner aus baue_alles.py
#   KLON      lokaler Klon von github.com/year-in-the-sky/year-in-the-sky.github.io (sauber, auf main)
#   --trocken zeigt alles (Dateizahl, Groesse, Commit, Befehle) und aendert nichts: keine Refs, kein Push;
#             die Git-Objekte landen in einem Wegwerfordner, der Klon bleibt unberuehrt
#
# Ablauf:
#   1. origin holen; der alte Stand origin/main wird lokal Tag "archiv-vor-neubau" (NICHT gepusht: ein Tag auf
#      origin hielte den alten Verlauf auf GitHub fest, das Repo schrumpfte nicht). Der ganze alte Verlauf geht als
#      Bundle nach <ayear>/archiv/year-in-the-sky.github.io_vor-neubau.bundle (ausserhalb des Klons), mit git bundle
#      verify; ohne verifiziertes Bundle bricht das Skript vor dem Push ab. Trockenlauf: Bundle nur angekuendigt.
#   2. Commit ohne Eltern (Orphan) aus SEITE; README.md, LICENSE.md, CNAME und google*.html aus dem alten
#      Stand kommen mit, wenn die Seite sie nicht selbst hat. Autor/Committer "Year in the Sky".
#      Der Commit wird lokal Branch "neubau"; das Arbeitsverzeichnis des Klons wird nicht angefasst.
#   3. Force-Push auf main mit --force-with-lease gegen den alten Stand (schlaegt fehl, wenn sich main
#      inzwischen bewegt hat)
# Danach im Klon: git checkout -f neubau && git branch -f main neubau && git checkout main (oder neu klonen).
set -euo pipefail

SEITE=${1:?SEITE}; KLON=${2:?KLON}; TROCKEN=0
[ "${3:-}" = "--trocken" ] && TROCKEN=1
SEITE=$(cd "$SEITE" && pwd); KLON=$(cd "$KLON" && pwd)
TAG=archiv-vor-neubau
HIER=$(cd "$(dirname "$0")" && pwd)
ARCHIV=${ARCHIV:-$(cd "$HIER/../.." && pwd)/archiv}
BUNDLE="$ARCHIV/year-in-the-sky.github.io_vor-neubau.bundle"
BRANCH=neubau
NAME="Year in the Sky"; MAIL="year-in-the-sky@users.noreply.github.com"
TRAILER="Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
g() { git -C "$KLON" -c core.autocrlf=false -c core.safecrlf=false "$@"; }
zeige() { echo "  \$ $*"; }

url=$(g remote get-url origin)
case "$url" in *year-in-the-sky/year-in-the-sky.github.io*) ;; *) echo "origin ist $url, nicht das Pages-Repo" >&2; exit 1 ;; esac
[ -f "$SEITE/.nojekyll" ] && [ -f "$SEITE/index.html" ] || { echo "$SEITE ist keine gebaute Seite" >&2; exit 1; }
[ -e "$SEITE/.git" ] && { echo "$SEITE enthaelt .git" >&2; exit 1; }

echo "== 1. Alten Stand sichern"
zeige git fetch origin --tags
g fetch -q origin --tags
alt=$(g rev-parse origin/main)
echo "  origin/main = $alt ($(g log -1 --format='%s, %ci' "$alt"), $(g ls-tree -r "$alt" | wc -l) Dateien)"
if t=$(g rev-parse -q --verify "refs/tags/$TAG^{commit}"); then
    [ "$t" = "$alt" ] || { echo "Tag $TAG zeigt schon auf $t, nicht auf origin/main" >&2; exit 1; }
    echo "  Tag $TAG gibt es schon (auf origin/main)"
else
    zeige git tag -a $TAG $alt -m "Stand vor dem Neubau"
    [ $TROCKEN = 1 ] || GIT_COMMITTER_NAME="$NAME" GIT_COMMITTER_EMAIL="$MAIL" g tag -a "$TAG" "$alt" -m "Stand vor dem Neubau"
fi
echo "  (Tag nur lokal, wird nicht gepusht)"
zeige git bundle create "$BUNDLE" --all
zeige git bundle verify "$BUNDLE"
if [ $TROCKEN = 1 ]; then
    echo "  Bundle angekuendigt: $BUNDLE (alle Refs des Klons, $(du -sh "$(g rev-parse --absolute-git-dir)" | cut -f1) .git)"
else
    [ -e "$BUNDLE" ] && { echo "$BUNDLE gibt es schon; nicht ueberschrieben" >&2; exit 1; }
    mkdir -p "$ARCHIV"
    g bundle create "$BUNDLE" --all
    g bundle verify "$BUNDLE" >/dev/null || { echo "Bundle nicht verifiziert, Abbruch vor dem Push" >&2; exit 1; }
    g bundle list-heads "$BUNDLE" | grep -q "^$alt " || { echo "Bundle enthaelt $alt nicht, Abbruch" >&2; exit 1; }
    echo "  Bundle verifiziert: $BUNDLE, $(du -h "$BUNDLE" | cut -f1)"
fi

echo "== 2. Neuer Verlauf: ein Commit aus $SEITE"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
export GIT_INDEX_FILE="$tmp/index"
if [ $TROCKEN = 1 ]; then                          # Objekte nur im Wegwerfordner, Klon unveraendert
    alt_obj=$(g rev-parse --path-format=absolute --git-path objects)
    export GIT_ALTERNATE_OBJECT_DIRECTORIES="$alt_obj"
    export GIT_OBJECT_DIRECTORY="$tmp/objekte"
    mkdir -p "$GIT_OBJECT_DIRECTORY"
fi
git --git-dir="$(g rev-parse --absolute-git-dir)" --work-tree="$SEITE" -C "$SEITE" \
    -c core.autocrlf=false -c core.safecrlf=false add -A
uebernommen=()
for f in $(g ls-tree --name-only "$alt"); do        # bleibende Dateien des alten Stands
    case "$f" in README.md|LICENSE.md|CNAME|google*.html) ;; *) continue ;; esac
    if [ -z "$(g ls-files -- "$f")" ]; then
        g update-index --add --cacheinfo "$(g ls-tree "$alt" -- "$f" | awk '{print $1","$3}')","$f"
        uebernommen+=("$f")
    fi
done
baum=$(g write-tree)
anzahl=$(g ls-files | wc -l)
groesse=$(g ls-tree -r -l "$baum" | awk '{s+=$4} END {printf "%.1f MB", s/1e6}')
echo "  aus dem alten Stand uebernommen: ${uebernommen[*]:-nichts}"
echo "  Baum $baum: $anzahl Dateien, $groesse"
nachricht="Year in the Sky: Neubau der Seite

Neuer Verlauf ab hier; der alte Stand liegt als Bundle im Archiv (Tag $TAG).

$TRAILER"
commit=$(GIT_AUTHOR_NAME="$NAME" GIT_AUTHOR_EMAIL="$MAIL" GIT_COMMITTER_NAME="$NAME" GIT_COMMITTER_EMAIL="$MAIL" \
         g commit-tree "$baum" -m "$nachricht")
zeige "git commit-tree $baum   (ohne Eltern, Autor $NAME <$MAIL>)  -> $commit"
g log -1 --format='%n%w(0,4,4)%B' "$commit" | sed '/^ *$/d'
zeige git update-ref refs/heads/$BRANCH $commit
[ $TROCKEN = 1 ] || g update-ref "refs/heads/$BRANCH" "$commit"
echo "  Unterschied zum alten Stand (Dateien): $(g diff --name-status "$alt" "$commit" | cut -f1 | sort | uniq -c | tr '\n' ' ')"
weg=$(g diff --name-only --diff-filter=D "$alt" "$commit" | cut -d/ -f1 | sort | uniq -c | sort -rn | head -20 | awk '{printf "%s(%s) ", $2, $1}')
echo "  entfallen (oberste Ebene, Anzahl): ${weg:-nichts}"

echo "== 3. Force-Push auf main"
zeige git push --force-with-lease=main:$alt origin $BRANCH:main
if [ $TROCKEN = 1 ]; then
    echo "Trockenlauf: nichts getaggt, kein Bundle, kein Branch, nichts gepusht."
else
    g push --force-with-lease="main:$alt" origin "$BRANCH:main"
    echo "Veroeffentlicht: main = $commit. Klon nachziehen: git checkout -f $BRANCH && git branch -f main $BRANCH && git checkout main"
fi
