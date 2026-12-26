#!/bin/bash
# Compile l'outil dans out/filaire, là où les essais le cherchent (CMake, Release ; seul ce qui a changé est recompilé).
#   tools/construire.sh               compile
#   tools/construire.sh --embarquer   régénère d'abord src/embedded_assets.cpp depuis web/ et resources/, puis recompile :
#                                     à faire avant de livrer, et pour essayer un binaire autonome (FILAIRE_DEV=0)
# Le dossier de compilation : FILAIRE_BUILD (/tmp/filaire-build d'office). Tant qu'on travaille avec « --dev <racine> »,
# l'outil relit web/ et resources/ sur le disque : inutile de ré-embarquer à chaque changement.
set -u
. "$(dirname "$0")/commun.sh"
B="${FILAIRE_BUILD:-/tmp/filaire-build}"
cd "$RACINE" || exit 1
compile() {
  mkdir -p "$B"
  if ! cmake -S "$RACINE" -B "$B" -DCMAKE_BUILD_TYPE=Release > "$B/cmake.log" 2>&1; then
    cat "$B/cmake.log"; echo "CMake : échec" >&2; exit 1
  fi
  if ! cmake --build "$B" -j"$(nproc 2>/dev/null || echo 2)" > "$B/build.log" 2>&1; then
    grep -E "error|Error" -A3 "$B/build.log" | head -60; echo "compilation : échec (journal : $B/build.log)" >&2; exit 1
  fi
  grep -E "warning" "$B/build.log" | head -20
  mkdir -p "$RACINE/out" && cp "$B/filaire" "$RACINE/out/filaire"
}
compile
if [ "${1:-}" = "--embarquer" ]; then
  "$RACINE/out/filaire" embed . src/embedded_assets.cpp || exit 1
  compile
fi
"$RACINE/out/filaire" --version
