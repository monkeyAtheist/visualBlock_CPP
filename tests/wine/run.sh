#!/bin/sh
# Lancé par g++.exe (le substitut des essais sous Wine) : exécute le compilateur croisé ; sa sortie et ses erreurs vont dans
# deux fichiers, son code de sortie dans un troisième, écrit en dernier — Wine ne sait ni attendre un programme d'Unix lancé
# depuis Windows, ni lui donner les tubes de celui qui le lance.
status="$1"; shift
outil=x86_64-w64-mingw32-g++-posix
# ar.exe et windres.exe, le même substitut sous d'autres noms : l'archive d'une bibliothèque statique ; l'icône et la version.
[ "$1" = rcs ] && outil=x86_64-w64-mingw32-ar
[ "$1" = --include-dir ] && outil=x86_64-w64-mingw32-windres
"$outil" "$@" > "$status.out" 2> "$status.err" < /dev/null
code=$?
echo "$code" > "$status.tmp" && mv "$status.tmp" "$status"
