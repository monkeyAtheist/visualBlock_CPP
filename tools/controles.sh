#!/bin/bash
# Contrôle un arbre de Filaire sans jouer les essais pytest :
#   - l'outil compilé avec -Wall -Wextra -Wpedantic, déposé dans <arbre>/out/filaire : aucun avertissement ;
#   - chaque source de src/ relue par g++ puis par clang++ avec -Wshadow en plus : aucune remarque ;
#   - les branches Windows des sources, compilées contre les en-têtes factices de tests/winstub : aucune remarque ;
#   - les en-têtes de la bibliothèque standard (tools/entetes.py) : aucun manque ;
#   - ESLint sur web/js (tools/eslint.config.mjs) : rien. « node --check » ne voit pas les fautes de ces modules ES ;
#   - les huit essais node (tests/*.test.mjs) ;
#   - l'outil compilé pour Windows par MinGW-w64, s'il est installé (les vrais en-têtes de Windows) : aucun message.
# Écrit <journaux>/resume.log, l'affiche, et rend 0 si tout est sans remarque. De trois à dix minutes selon la machine.
#   tools/controles.sh [<arbre>] [<journaux>]        d'office : le dépôt lui-même, et $FILAIRE_VERIF/controles
set -u
. "$(dirname "$0")/commun.sh"
A="$(cd "${1:-$RACINE}" && pwd)"
L="${2:-$VERIF/controles}"
B="$VERIF/construit-controles"
rm -rf "$L" "$B"; mkdir -p "$L"
R="$L/resume.log"
echo "début $(date +%H:%M:%S) ; arbre : $A" > "$R"
cd "$A" || exit 1

cmake -S "$A" -B "$B" -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS="-Wall -Wextra -Wpedantic" > "$L/cmake.log" 2>&1
cmake --build "$B" -j2 > "$L/build.log" 2>&1
echo "compilation : $? ; avertissements : $(grep -c 'warning' "$L/build.log") ; $(date +%H:%M:%S)" >> "$R"
mkdir -p "$A/out" && cp "$B/filaire" "$A/out/filaire" 2>> "$R"

echo "== g++ -Wall -Wextra -Wpedantic -Wshadow" >> "$R"
for f in src/*.cpp; do g++ -std=c++17 -Wall -Wextra -Wpedantic -Wshadow -fsyntax-only "$f" 2>&1; done > "$L/gxx.log"
grep -c 'warning\|error' "$L/gxx.log" >> "$R"
echo "== clang++ -Wall -Wextra -Wpedantic -Wshadow" >> "$R"
for f in src/*.cpp; do clang++ -std=c++17 -Wall -Wextra -Wpedantic -Wshadow -fsyntax-only "$f" 2>&1; done > "$L/clang.log"
grep -c 'warning\|error' "$L/clang.log" >> "$R"
echo "== branches Windows (en-têtes factices)" >> "$R"
for f in src/*.cpp; do g++ -std=c++17 -fsyntax-only -DFL_FAKE_WINDOWS -I tests/winstub "$f" 2>&1; done > "$L/windows.log"
grep -c 'warning\|error' "$L/windows.log" >> "$R"
echo "== en-têtes" >> "$R"
python3 "$A/tools/entetes.py" "$A" 2>&1 | tail -1 >> "$R"

eslint --no-config-lookup -c "$A/tools/eslint.config.mjs" web/js/*.js > "$L/eslint.log" 2>&1
echo "eslint : $? ($(wc -l < "$L/eslint.log") lignes)" >> "$R"
for t in types editeur code instruments graphes chemins elements_personnels regles; do
  timeout 600 node "tests/$t.test.mjs" > "$L/node_$t.log" 2>&1
  echo "node $t : $? : $(tail -1 "$L/node_$t.log" | cut -c1-80)" >> "$R"
done

# L'outil pour Windows, par le compilateur croisé : chaque source, -Wall -Wextra, puis l'édition de liens.
if command -v x86_64-w64-mingw32-g++ > /dev/null; then
  mkdir -p "$L/win"; : > "$L/mingw.log"; n=0
  for f in src/*.cpp; do
    x86_64-w64-mingw32-g++ -std=c++17 -O0 -Wall -Wextra -c "$f" -o "$L/win/$(basename "${f%.cpp}").o" 2>> "$L/mingw.log" || n=$((n+1))
  done
  x86_64-w64-mingw32-g++ -o "$L/win/filaire-console.exe" "$L"/win/*.o -static -lws2_32 2>> "$L/mingw.log" || n=$((n+1))
  echo "mingw : $n échecs ; $(grep -c 'warning\|error' "$L/mingw.log") lignes d'avertissement ou d'erreur" >> "$R"
else
  echo "mingw : absent (l'outil n'est pas compilé pour Windows)" >> "$R"
fi
echo "fin $(date +%H:%M:%S)" >> "$R"

# Le verdict.
ok=1
grep -q "^compilation : 0 ; avertissements : 0 ;" "$R" || ok=0
[ "$(grep -A1 '^== g++' "$R" | tail -1)" = "0" ] || ok=0
[ "$(grep -A1 '^== clang++' "$R" | tail -1)" = "0" ] || ok=0
[ "$(grep -A1 '^== branches Windows' "$R" | tail -1)" = "0" ] || ok=0
grep -q "^manques : 0$" "$R" || ok=0
grep -q "^eslint : 0 (0 lignes)$" "$R" || ok=0
for t in types editeur code instruments graphes chemins elements_personnels regles; do grep -q "^node $t : 0 :" "$R" || ok=0; done
grep -q "^mingw : 0 échecs ; 0 lignes" "$R" || grep -q "^mingw : absent" "$R" || ok=0
[ $ok = 1 ] && echo "contrôles : sans remarque" >> "$R" || echo "contrôles : À REPRENDRE" >> "$R"
cat "$R"
[ $ok = 1 ]
