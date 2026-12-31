---
description: La marche à suivre pour ajouter une donnée aux fichiers de VI de Filaire et monter leur format (kViFormat). À utiliser dès qu'un changement touche à ce qu'un fichier .vi.json enregistre.
---

# Monter le format des VI

Le format d'un VI (`"format"` en tête de son `.vi.json`) dit la plus ancienne version capable de le lire.
Deux règles : **un VI s'écrit au plus petit format qui le décrit**, et **ce que le cœur ne connaît pas est écarté à
la lecture**. Un projet qui ne se sert pas de la nouveauté reste ainsi lisible par la version d'avant.

Dans l'ordre :

1. `src/model.cpp`
   - `const int kViFormat = N;` — le format que cette version sait lire au plus ;
   - le commentaire d'histoire juste dessous : une ligne « N : ce qui arrive, et dans quelle version » ;
   - des numéros sont-ils réservés à des lots menés à part ? Si l'un d'eux précède N et n'est pas encore dans l'arbre,
     `Vi::fromJson` refuse un fichier à ce format, plutôt que d'en écarter le contenu sans rien dire ; le lot qui
     l'apporte retire ce refus ;
   - la lecture : normaliser la nouvelle donnée (bornes, valeurs permises), écarter le reste ;
   - `Vi::format()` : une ligne en tête, `if (<le VI se sert de la nouveauté>) return N;` ;
   - l'écriture : n'écrire la donnée que si elle dit quelque chose.
2. `web/js/doc.js` : la même normalisation côté éditeur, à la lecture et à l'enregistrement — sans quoi l'éditeur
   efface la donnée au premier enregistrement. Un nœud nouveau dont les `props` passent telles quelles n'a rien à y
   ajouter : `normalizeNode` ne retouche que les sortes qu'il connaît, et le serveur rend le VI tel que le cœur l'a lu
   (les nœuds `ihmprop`, format 47, et `ihmcall`, format 52).
3. Les vingt suites qui écrivent un VI « au format à venir » pour vérifier qu'il est refusé : `test_classes`,
   `test_clusters`, `test_element_recu`, `test_evenements`, `test_famille_systeme`, `test_fenetres_ihm`, `test_gestes`,
   `test_gestes_cases`, `test_globales_ihm`, `test_image`, `test_liaisons`, `test_methodes`, `test_nombres`,
   `test_parallele`, `test_proprietes`, `test_rappels`, `test_son`, `test_ssh`, `test_video`, `test_web` — chercher
   `json.dump({"format": ` ; le nombre passe à N + 1, et son commentaire dit ce qu'est N.
4. Un essai du format dans la suite de la nouveauté : le VI qui s'en sert s'écrit au format N ; celui qui ne s'en sert
   pas garde le sien ; une valeur inconnue est écartée ; le texte écrit est celui attendu, clé par clé.
5. Les exemples qui se servent de la nouveauté : leur `"format"` et leur donnée, par remplacement exact
   (la mise en page d'un `.vi.json` est celle de l'outil : ne pas le réécrire par `json.dump`).
6. Les documents : `docs/architecture.md` § 4 (la donnée, ses valeurs, son format) ; `README.md` (« Le format N ») ;
   `docs/etat.md` (le tableau des chiffres) ; `CLAUDE.md` et `.claude/rules/essais.md` s'ils citent le nombre.

Vérifier : la suite de la nouveauté, les vingt suites du point 3, `tests/test_api.py`, et une suite `test_ui_*` qui
enregistre un VI depuis l'éditeur.
