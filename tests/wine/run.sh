#!/bin/sh
# Lancé par g++.exe (le substitut des essais sous Wine) : exécute le compilateur croisé ; sa sortie et ses erreurs vont dans
# deux fichiers, son code de sortie dans un troisième, écrit en dernier — Wine ne sait ni attendre un programme d'Unix lancé
# depuis Windows, ni lui donner les tubes de celui qui le lance.
status="$1"; shift
# Sous le nom de run32.sh, c'est le compilateur 32 bits.
cible=x86_64-w64-mingw32
case "$0" in *32.sh) cible=i686-w64-mingw32;; esac
outil=$cible-g++-posix
# ar.exe et windres.exe, le même substitut sous d'autres noms : l'archive d'une bibliothèque statique ; l'icône et la version.
[ "$1" = rcs ] && outil=$cible-ar
[ "$1" = --include-dir ] && outil=$cible-windres
"$outil" "$@" > "$status.out" 2> "$status.err" < /dev/null
code=$?
echo "$code" > "$status.tmp" && mv "$status.tmp" "$status"
