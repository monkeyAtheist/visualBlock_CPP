#!/bin/sh
# Compile Filaire sous Linux ou macOS : g++ ou clang++ (C++17). Produit ./filaire.
#   CXX=clang++ ./build.sh    pour choisir le compilateur
set -e
cd "$(dirname "$0")"
CXX="${CXX:-g++}"
echo "Compilation de filaire avec $CXX (une trentaine de secondes)..."
"$CXX" -std=c++17 -O2 -pthread -o filaire src/*.cpp
echo "OK : ./filaire"
echo "Lancez ./filaire : l'éditeur s'ouvre dans le navigateur."
