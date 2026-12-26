#!/bin/bash
# La vérification d'une version, de bout en bout. S'arrête au premier maillon qui a quelque chose à dire, et le dit.
#   1. tools/figer.sh      l'arbre est copié dans $FILAIRE_VERIF/fige : c'est cette copie qui est vérifiée, puis empaquetée ;
#   2. tools/controles.sh  compilation sans avertissement, contrôles statiques, ESLint, essais node, outil pour Windows ;
#   3. tools/asan.sh       ASan et UBSan sur les suites les plus exposées, et sur le programme de DemoIHM ;
#   4. tools/passe.sh      toutes les suites, avec l'outil de out/ (« dev »), puis avec celui de build.sh (« autonome »).
# Cinq heures environ sur deux cœurs (dix minutes, une demi-heure, deux fois deux heures dix). À lancer détaché, et ne rien
# lancer d'autre sur la machine tant qu'il tourne — bien des essais mesurent des délais :
#   nohup tools/verifier.sh > /dev/null 2>&1 &
# Suivre : $FILAIRE_VERIF/chaine.log (les maillons), $FILAIRE_VERIF/passes/resume.log (une ligne par suite).
# Avant de lancer : tools/construire.sh --embarquer (src/embedded_assets.cpp doit être à jour : tests/test_embedded.py).
# Le verdict d'une passe : aucune ligne de resume.log ne doit dire « failed » ni « error », et toutes doivent finir par
# « passed » (ou « skipped » pour ce que la machine n'a pas) ; tools/bilan.py les compte.
set -u
. "$(dirname "$0")/commun.sh"
mkdir -p "$VERIF"
O="$VERIF/chaine.log"
echo "début $(date +%H:%M:%S)" > "$O"
F="$VERIF/fige"
bash "$TOOLS/figer.sh" "$F" > "$VERIF/figer.log" 2>&1 || { echo "figer : échec ($(date +%H:%M:%S))" >> "$O"; exit 1; }
echo "figé : $(tail -1 "$VERIF/figer.log") fichiers, $(date +%H:%M:%S)" >> "$O"
# Les maillons suivants sont ceux de la copie figée : l'arbre de travail peut changer sans rien fausser.
T="$F/filaire/tools"
if ! bash "$T/controles.sh" "$F/filaire" "$VERIF/controles" > /dev/null 2>&1; then
  echo "contrôles de l'arbre figé : arrêt ($(date +%H:%M:%S)), voir $VERIF/controles/resume.log" >> "$O"; exit 1
fi
echo "figé et contrôlé $(date +%H:%M:%S) ; ASan lancé" >> "$O"
if ! bash "$T/asan.sh" "$F" "$VERIF/asan" > /dev/null 2>&1; then
  echo "ASan : arrêt ($(date +%H:%M:%S)), voir $VERIF/asan/logs/suites.log" >> "$O"; exit 1
fi
echo "ASan sans échec ni rapport $(date +%H:%M:%S) ; passes lancées" >> "$O"
rm -rf "$VERIF/passes"
bash "$T/passe.sh" "$F" "$VERIF/passes" dev
bash "$T/passe.sh" "$F" "$VERIF/passes" autonome
echo "passes finies $(date +%H:%M:%S)" >> "$O"
python3 "$T/bilan.py" "$VERIF/passes/resume.log" >> "$O" 2>&1
