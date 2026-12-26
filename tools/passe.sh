#!/bin/bash
# Une passe complète des essais pytest sur un arbre figé, suite après suite, chacune avec son journal et une heure au plus.
#   tools/passe.sh <dossier figé> <journaux> dev|autonome [<suite de reprise>]
# <dossier figé> : celui de tools/figer.sh ; l'arbre est dans <dossier figé>/filaire, son outil dans out/filaire
#                  (tools/controles.sh l'y dépose).
# dev            : l'outil de out/, qui relit web/ et resources/ sur le disque (--dev) ;
# autonome       : l'outil que build.sh compile à la racine de l'arbre figé, avec ses ressources embarquées (FILAIRE_DEV=0) —
#                  c'est le binaire que l'utilisateur compilera.
# <suite de reprise> : reprendre après cette suite (test_xxx) ; une reprise ne recompile pas le binaire autonome.
# Écrit <journaux>/resume.log : une ligne par suite, la dernière de son journal. Deux heures et dix minutes environ sur deux
# cœurs. Ne rien lancer d'autre pendant ce temps : bien des essais mesurent des délais.
R="$1/filaire"; V="$2"; P="$3"; AFTER="${4:-}"
mkdir -p "$V"
cd "$R" || exit 1
if [ "$P" = autonome ]; then
  if [ -z "$AFTER" ]; then
    echo "== build_sh $(date +%H:%M:%S)" >> "$V/resume.log"
    ./build.sh > "$V/build_sh.log" 2>&1; echo "build.sh : fin $?" >> "$V/resume.log"
  fi
  ENV="FILAIRE=$R/filaire FILAIRE_DEV=0"
else
  ENV="FILAIRE_X=1"
fi
echo "== $P $(date +%H:%M:%S) ${AFTER:+(reprise après $AFTER)}" >> "$V/resume.log"
for f in $(ls tests/test_*.py | LC_ALL=C sort); do
  s=$(basename "$f" .py)
  if [ -n "$AFTER" ] && [[ ! "$s" > "$AFTER" ]]; then continue; fi
  env $ENV timeout 3600 python3 -m pytest "$f" -q -p no:cacheprovider > "$V/${P}_$s.log" 2>&1
  echo "$P $s : $(tail -1 "$V/${P}_$s.log")" >> "$V/resume.log"
done
echo "== fin $P $(date +%H:%M:%S)" >> "$V/resume.log"
