#!/bin/bash
# AddressSanitizer et UBSan : l'outil compilé avec les deux depuis une copie de l'arbre figé, puis les suites qui passent par
# ses parties les plus exposées (l'IHM, la face-avant, les graphes, le serveur de la face-avant, l'API, le cœur, la console,
# les variables, le code, « Déjà compilé », la compilation par objets ; dans l'éditeur : la base, les projets, l'héritage, la
# console, la pose, les variables). Les essais de l'éditeur passent par le greffon tools/lent (attentes de 30 s : l'outil
# instrumenté est lent). Ensuite le programme de DemoIHM, généré par cet outil, compilé avec ASan et UBSan et sans -fwrapv,
# piloté comme par sa page (tools/asan_ihm.py).
#   tools/asan.sh <dossier figé> [<travail>]          d'office : $FILAIRE_VERIF/asan
# Écrit <travail>/logs/suites.log et l'affiche ; rend 0 s'il n'y a ni échec ni rapport. Une demi-heure sur deux cœurs.
set -u
. "$(dirname "$0")/commun.sh"
F="${1:?usage : tools/asan.sh <dossier figé> [<travail>]}"
B="${2:-$VERIF/asan}"
S="$B/arbre/filaire"; L="$B/logs"
rm -rf "$B"; mkdir -p "$B/arbre" "$B/obj" "$L"
cp -r "$F/filaire" "$S"
# Deux attentes de cinq secondes d'un essai de l'éditeur, portées à trente pour l'outil instrumenté.
python3 - "$S/tests/test_ui_variables.py" <<'PY'
import sys
p = sys.argv[1]
t = open(p, encoding='utf-8').read()
old = '    deadline = time.time() + 5\n    while True:\n'
assert t.count(old) == 1
t = t.replace(old, '    deadline = time.time() + 30\n    while True:\n')
old2 = '        deadline = time.time() + 5\n        while len(answered) < count and time.time() < deadline:\n'
assert t.count(old2) == 1
open(p, 'w', encoding='utf-8').write(t.replace(old2, '        deadline = time.time() + 30\n        while len(answered) < count and time.time() < deadline:\n'))
PY
echo "attente d'expect_globals : $?" > "$L/suites.log"
rm -rf "$S/out"
cd "$S" || exit 1
echo "compilation lancée $(date +%H:%M:%S)" >> "$L/suites.log"
ls src/*.cpp | xargs -P 2 -I{} sh -c 'g++ -std=c++17 -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=undefined -c {} -o "'"$B"'/obj/$(basename {} .cpp).o"' > "$L/compile.log" 2>&1
g++ -fsanitize=address,undefined -pthread -o "$B/filaire" "$B"/obj/*.o -ldl >> "$L/compile.log" 2>&1; echo "édition de liens : $?" >> "$L/compile.log"
export ASAN_OPTIONS=detect_leaks=1:abort_on_error=0:exitcode=99 UBSAN_OPTIONS=print_stacktrace=1
echo "suites lancées $(date +%H:%M:%S)" >> "$L/suites.log"
PYTHONPATH="$S/tools/lent" FILAIRE="$B/filaire" FILAIRE_DEV=0 FILAIRE_BANC_SAN=1 timeout 14400 python3 -m pytest -p lent \
  tests/test_ihm.py tests/test_ui_ihm.py tests/test_face_avant.py tests/test_ui_face_avant.py tests/test_graphes.py tests/test_ui_graphes.py \
  tests/test_panel_transport.py tests/test_api.py tests/test_core.py tests/test_console.py tests/test_variables.py tests/test_code.py \
  tests/test_deja_compile.py tests/test_compilation_par_objets.py tests/test_ui.py tests/test_ui_projets.py tests/test_ui_heritage.py \
  tests/test_ui_console.py tests/test_ui_pose.py tests/test_ui_variables.py -q -p no:cacheprovider > "$L/pytest.log" 2>&1
echo "pytest : $?" >> "$L/suites.log"
echo "suites terminées $(date +%H:%M:%S) : $(tail -1 "$L/pytest.log")" >> "$L/suites.log"
echo "rapports dans pytest.log : $(grep -c 'ERROR: AddressSanitizer\|runtime error:\|ERROR: LeakSanitizer' "$L/pytest.log")" >> "$L/suites.log"
# Le programme de DemoIHM, généré par l'outil instrumenté, compilé avec ASan et UBSan et sans -fwrapv, piloté comme par sa page.
D="$B/d_ihm"; mkdir -p "$D" && cp -r examples/DemoIHM "$D/DemoIHM"
FILAIRE_DEV=0 timeout 600 "$B/filaire" gen "$D/DemoIHM" > "$L/ihm_gen.log" 2>&1; echo "gen DemoIHM : $?" >> "$L/suites.log"
G="$D/DemoIHM/build/gen"; P="$D/DemoIHM/build/bin/ihm_asan"; mkdir -p "$(dirname "$P")"
g++ -std=c++17 -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all -Wall -Wextra -I "$G" "$G"/*.cpp -o "$P" -pthread -ldl > "$L/ihm_compile.log" 2>&1
echo "compilation DemoIHM : $? ($(grep -c warning "$L/ihm_compile.log") avertissements)" >> "$L/suites.log"
timeout 600 python3 "$S/tools/asan_ihm.py" "$P" "$S/tests" >> "$L/suites.log" 2>&1
echo "fin $(date +%H:%M:%S)" >> "$L/suites.log"

# Le verdict.
A="$L/suites.log"
ok=1
grep -q "^pytest : 0$" "$A" || ok=0
grep -q "^rapports dans pytest.log : 0$" "$A" || ok=0
grep -q "rapports [1-9]" "$A" && ok=0
grep -q "^DemoIHM sous ASan : code 0, rapports 0, fermeture True, " "$A" || ok=0
[ $ok = 1 ] && echo "ASan et UBSan : ni échec ni rapport" >> "$A" || echo "ASan et UBSan : À REPRENDRE" >> "$A"
cat "$A"
[ $ok = 1 ]
