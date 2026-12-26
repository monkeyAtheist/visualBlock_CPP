#!/bin/bash
# Copie propre de l'arbre dans <dossier>/filaire : les sources, sans binaires, caches, projets de l'utilisateur (workspace/),
# dépôt git ni fichiers à lui (Boite_a_idee.txt, Améliorations.txt). Écrit la liste des fichiers copiés dans
# <dossier>/files.txt et affiche leur nombre. C'est sur cette copie que se vérifie et s'empaquette une version : l'arbre de
# travail peut alors bouger sans rien fausser.
#   tools/figer.sh <dossier>
set -e
. "$(dirname "$0")/commun.sh"
D="${1:-}"
[ -n "$D" ] || { echo "usage : tools/figer.sh <dossier>" >&2; exit 2; }
rm -rf "$D" && mkdir -p "$D/filaire"
cd "$RACINE"
find . -type f \
  -not -path './out/*' -not -path './build/*' -not -path './workspace/*' -not -path './.git/*' -not -path './node_modules/*' \
  -not -path '*/__pycache__/*' -not -path '*/.pytest_cache/*' -not -name '*.pyc' \
  -not -path './filaire' -not -path './filaire.exe' -not -path './filaire-console.exe' -not -path './*.zip' \
  -not -path './Boite_a_idee.txt' -not -path './Améliorations.txt' -not -path './.claude/settings.local.json' \
  | LC_ALL=C sort > "$D/files.txt"
tar cf - -T "$D/files.txt" | (cd "$D/filaire" && tar xf -)
cd "$D/filaire" && find . -type f | wc -l
