#!/bin/bash
# Les exemples compilés pour Windows (MinGW-w64 croisé), puis exécutés sous Wine et comparés à ce qu'ils donnent sous Linux.
#   tools/windows/comparer.sh [<arbre>] [<travail>]     d'office : le dépôt (son outil dans out/filaire), $FILAIRE_VERIF/windows
# Écrit <travail>/survey.json (qui se compile, avec quels avertissements) et <travail>/compare.json (quelles sorties
# diffèrent). Il faut g++-mingw-w64-x86-64-posix et wine64 ; le serveur de Wine de Debian et d'Ubuntu demande que
# /run/user/<uid> existe : ce script le crée. Un quart d'heure environ.
set -u
. "$(dirname "$0")/../commun.sh"
A="$(cd "${1:-$RACINE}" && pwd)"
W="${2:-$VERIF/windows}"
mkdir -p "$W"
export WINEPREFIX="${WINEPREFIX:-$VERIF/wine-prefix}" WINEDEBUG=-all WINEDLLOVERRIDES="mscoree,mshtml="
unset DISPLAY
mkdir -p "/run/user/$(id -u)" 2> /dev/null
python3 "$TOOLS/windows/survey.py" "$A/out/filaire" "$A/examples" "$W/exemples" "$W/survey.json" --dev "$A" > "$W/survey.log" 2>&1
tail -1 "$W/survey.log"
SERVEUR="$(command -v wineserver || echo /usr/lib/wine/wineserver)"
WINE="$(command -v wine64 || echo /usr/lib/wine/wine64)"
"$SERVEUR" -p < /dev/null > /dev/null 2>&1
"$WINE" cmd /c exit < /dev/null > /dev/null 2>&1
python3 "$TOOLS/windows/compare.py" "$A/out/filaire" "$W/exemples" "$W/compare.json" --dev "$A" > "$W/compare.log" 2>&1
"$SERVEUR" -k < /dev/null > /dev/null 2>&1
tail -1 "$W/compare.log"
python3 - "$W/survey.json" "$W/compare.json" <<'PY'
import json, sys
s = json.load(open(sys.argv[1], encoding='utf-8'))
c = json.load(open(sys.argv[2], encoding='utf-8'))
print('compilés pour Windows :', sum(1 for v in s.values() if v['ok']), '/', len(s), '; avec avertissements :', sorted(k for k, v in s.items() if v.get('avertissements')))
print('sorties différentes sous Wine :', sorted(k for k, v in c.items() if not v.get('pareil')))
PY
