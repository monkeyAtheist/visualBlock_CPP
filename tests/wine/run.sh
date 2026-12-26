#!/bin/sh
# Lancé par g++.exe (le substitut des essais sous Wine) : exécute le compilateur croisé ; sa sortie et ses erreurs vont dans
# deux fichiers, son code de sortie dans un troisième, écrit en dernier — Wine ne sait ni attendre un programme d'Unix lancé
# depuis Windows, ni lui donner les tubes de celui qui le lance.
status="$1"; shift
outil=x86_64-w64-mingw32-g++-posix
[ "$1" = rcs ] && outil=x86_64-w64-mingw32-ar   # ar.exe, le même substitut sous un autre nom : l'archive d'une bibliothèque statique
"$outil" "$@" > "$status.out" 2> "$status.err" < /dev/null
code=$?
echo "$code" > "$status.tmp" && mv "$status.tmp" "$status"
