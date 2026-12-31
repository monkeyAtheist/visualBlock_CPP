---
description: Vérifie l'arbre de Filaire — contrôles rapides, suites d'un domaine, ou chaîne complète avant une livraison. À utiliser quand on demande de vérifier ou d'essayer un changement, et avant de dire qu'un changement est fait.
argument-hint: "[rapide | <domaine> | complet]"
---

# Vérifier Filaire

Demande : $ARGUMENTS (rien : « rapide »).

Les essais sont écrits pour Linux. Sous Windows natif, seuls ceux du débogage ont été joués (`tests/natif.py`) : le dire,
et proposer WSL ou une session cloud. `tools/installer-dependances.sh --verifier` dit ce que la machine a.

## rapide — après un changement

1. `tools/construire.sh` : l'outil dans `out/filaire`. Une erreur de compilation s'arrête là.
2. Si `web/js` a changé : `eslint --no-config-lookup -c tools/eslint.config.mjs web/js/*.js` (rien attendu),
   et `node tests/<types|editeur|instruments|graphes|chemins|code>.test.mjs` pour le module touché.
3. Les suites de ce qui a changé (`git status`, `git diff --stat` pour le savoir), une par une :
   `python3 -m pytest tests/test_xxx.py -q -p no:cacheprovider`.
4. Si `src/` ou `resources/` ont changé : `tools/controles.sh` (avertissements, branches Windows, en-têtes ; quelques minutes).

## un domaine — les suites qui vont ensemble

| Domaine | Suites |
| --- | --- |
| ihm | `test_ihm`, `test_ihm_transport`, `test_fenetre`, `test_ui_ihm` |
| face-avant | `test_face_avant`, `test_panel_transport`, `test_ui_face_avant` |
| graphes | `test_graphes`, `test_ui_graphes` |
| cœur | `test_core`, `test_api`, `test_variables`, `test_structures`, `test_arrays`, `test_execution` |
| classes | `test_classes`, `test_ui_classes`, `test_ui_heritage` |
| types | `test_clusters`, `test_nombres`, `test_dictionnaires`, `test_ui_clusters` |
| windows | `test_windows` (MinGW-w64 et Wine ; sautée sans eux), `test_fenetre` |
| bureau | `test_vue_bureau` (la SDL3 du poste : `tools/construire-sdl.sh` ; `Xvfb`, `openbox`, `xdotool` ; sautée en partie sans eux), `test_ui_vue_bureau`, `test_windows` |
| embarqué | `test_embedded`, puis une suite quelconque avec `FILAIRE_DEV=0` |

Pour un autre domaine : `ls tests/test_*<mot>*.py`. Les suites `test_ui_*` pilotent l'éditeur dans Chromium.

## complet — avant une livraison

1. `tools/construire.sh --embarquer`, puis `python3 -m pytest tests/test_embedded.py -q`.
2. `nohup tools/verifier.sh > /dev/null 2>&1 &` — cinq heures environ sur deux cœurs.
3. **Ne rien lancer d'autre sur la machine, et ne plus toucher à l'arbre**, tant que la chaîne tourne.
   Suivre sans la gêner : `cat /tmp/filaire-verif/chaine.log`, `tail -3 /tmp/filaire-verif/passes/resume.log`,
   à de longs intervalles.
4. À la fin : `python3 tools/bilan.py /tmp/filaire-verif/passes/resume.log`.
5. Un échec : lire le journal de la suite (`/tmp/filaire-verif/passes/<passe>_<suite>.log`), puis rejouer l'essai en
   boucle (trente, quarante fois) en notant ce qui se passe dans la page. Un essai qui lit trop tôt : le corriger, le
   rejouer contre chaque binaire, et le dire. Un défaut de l'outil, même rare : le corriger, ajouter l'essai qui le
   montre à tout coup, puis rejouer ce que le correctif touche — au moins la passe du binaire autonome.
   Ne pas ajouter une attente à un essai sans avoir compris pourquoi il échoue.
6. Un échec qui ne revient pas en boucle : le rejouer sur une machine chargée (deux compilations en boucle sur ses
   deux cœurs), puis instrumenter une copie du code plutôt que le relire. À la 0.62, une demande sans réponse sous
   Wine, vue une fois, est revenue ainsi une fois sur vingt-cinq : un défaut des fils de MinGW-w64, pas « Wine ».

## Rendre compte

Dire ce qui a été exécuté et ce que cela a donné, avec les nombres (suites, essais, échecs) ; ce qui a échoué, avec
la raison trouvée ; et ce qui n'a **pas** été exécuté. Ne pas écrire « vérifié » pour ce qui ne l'a pas été :
Edge, MSVC, un vrai matériel et Windows natif ne s'essaient pas ici.
