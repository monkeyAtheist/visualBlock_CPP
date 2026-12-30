---
description: Prépare et livre une version de Filaire — numéro, documents, vérification complète, archive.
argument-hint: "<numéro de version, par exemple 0.63.0>"
disable-model-invocation: true
---

# Livrer la version $ARGUMENTS

Une version n'est livrée que vérifiée par la chaîne complète. Dans l'ordre :

## 1. Le numéro et les documents

- `src/util.cpp` (`kVersion`) et `CMakeLists.txt` (`project(filaire VERSION …)`).
- `README.md` : la première phrase (« Version X : … ; la X, … ») ; « Ce que fait la version X » — les puces de la
  version précédente passent dessous, marquées de leur numéro ; « Limites de la version X » ; la feuille de route
  (« - **X**, fait : … »). Y dire ce qui est vérifié et ce qui ne l'est pas, et ce qui n'est pas encore fait.
- `docs/architecture.md` : ce qui change dans les sections concernées (§ 4 formats, § 6 génération, § 8 serveur,
  § 9 éditeur) ; les lignes des essais au § 10 ; les limites au § 11 ; « Ce que la X a tranché, et ce qu'elle laisse
  ouvert » au § 12, avec les messages de l'utilisateur cités mot pour mot et datés.
- `docs/etat.md` (les chiffres, ce qui a tourné où, ce qui est en suspens) ; `docs/feuille-de-route.md` (le lot fait).
- L'aide de l'éditeur (`web/js/help.js`) pour toute nouveauté visible.
- Les captures du README, si l'écran a changé : `python3 tests/apercu.py` (ne garder que celles qui changent vraiment).

Ces deux gros documents ont un paragraphe par ligne : les modifier par remplacements exacts (`tools/patchlib.py`).

## 2. Geler ce qui doit l'être

- `tools/construire.sh --embarquer` ; `python3 -m pytest tests/test_embedded.py -q`.
- Si le format des VI a monté : la procédure de `/format-vi` est faite, les dix-sept suites du « format à venir »
  avancées.

## 3. Vérifier

`/verifier complet`. Rien d'autre sur la machine pendant ce temps. Zéro remarque aux contrôles, ni échec ni rapport
sous ASan, aucune suite en échec dans les deux passes.

En plus, selon ce que la version touche :
- le C++ généré a-t-il changé pour les projets qui ne se servent pas de la nouveauté ?
  `python3 tools/cmpgen.py <arbre de la version précédente> /tmp/filaire-verif/fige/filaire /tmp/filaire-verif/cmpgen`
- les branches Windows : `tools/windows/comparer.sh /tmp/filaire-verif/fige/filaire` (MinGW-w64 et Wine).

## 4. Écrire ce qui a été vérifié

Une section `## X` en tête de `docs/verifications.md`, une phrase par ligne : ce qui a été contrôlé, les nombres,
ce que les passes ont trouvé et ce qui en a été fait, et ce qui n'a pas pu être vérifié. C'est le seul changement
permis après les passes ; il se fait dans l'arbre de travail **et** dans la copie figée
(`PATCH_ROOT=/tmp/filaire-verif/fige/filaire/`), qui doivent rester identiques (`diff -r`).

## 5. Empaqueter

`python3 tools/paquet.py /tmp/filaire-verif/fige <sortie>/filaire-X.zip <arbre de la version précédente>` :
l'archive relue, sa taille, son SHA-256, l'empreinte de l'arbre, ce qui est nouveau, modifié, disparu.

## 6. Dire

À l'utilisateur, en peu de mots : ce que fait la version ; ce qui est vérifié, ce qui ne l'est pas ; ce qu'on lui
demande d'essayer. Git est à lui : ne valider ni pousser que s'il le demande.
