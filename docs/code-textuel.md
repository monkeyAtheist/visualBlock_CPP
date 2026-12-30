# Filaire — les projets textuels et l'éditeur de code : ce qui a été demandé, ce qui est décidé, ce qui est fait

Tenu depuis le 30 décembre 2026, quand l'utilisateur a demandé qu'un projet C ou C++ puisse se faire sans aucun diagramme,
« IDE classique », avec les outils de son application CPM. Ce document dit ce qu'il a demandé, avec ses mots, ce qu'il a
choisi, ce qui est fait et ce qui reste à voir avec lui. Comment c'est fait : `docs/architecture.md` § 4, « Un projet
textuel », et § 9, « L'éditeur de code ». La suite : `docs/feuille-de-route.md`, lot 8.

## Ce qu'il a écrit

**30 décembre, 17 h 04** (temps universel) — un long message du chat de son projet Claude, avec des captures et le zip de
son application CPM, une extension de VS Code (« C/C++ Project Manager and Build », 0.2.71). Il y demande aussi le débogage,
les options de projet, une interface plus professionnelle, plusieurs fenêtres à la façon de CVI et des éléments d'IHM de
plus, menés à part. Ce qui touche à ce document :

> Il faudrait également mettre en place l'éditeur textuel, l'idée étant également de pouvoir faire un projet C/C++ de
> manière purement textuel (IDE classique) dans lequel on pourrait introduire differents outils d'aides comme un
> explorateur de bibliotheque C/C++ (j'ai un modèle qui existe dans mon app CPM) j'ai d'ailleurs de nombreux outils qui
> pourrait être interessant à intégrer et un menu projet qui pourrait être interessant d'analyser pour améliorer le notre,
> comme par exemple les différentes options de build d'un projet.

Lu ainsi :

| Ses mots | Ce qui est fait |
| --- | --- |
| « un projet C/C++ de manière purement textuel (IDE classique) » | une sorte de projet de plus, sans VI : ses fichiers, leurs dossiers, son `main` |
| « l'éditeur textuel » | une vraie feuille de code pour les fichiers C et C++, dans un projet textuel comme dans un projet à diagrammes |
| « un explorateur de bibliotheque C/C++ (j'ai un modèle qui existe dans mon app CPM) » | les fiches de « JC Lib », à gauche d'un fichier de code |
| « j'ai d'ailleurs de nombreux outils qui pourrait être interessant à intégrer » | relevés, puis proposés sur une carte (dessous) |
| « un menu projet […] les différentes options de build d'un projet » | un lot à part, « Les options d'un projet » |

## Ce qu'il a choisi

**30 décembre, 17 h 26** — la carte « Choisissez les autres outils de CPM à reprendre dans Filaire ». Il a choisi la
première proposition, qui était celle que l'on recommandait :

| Proposé | Ce que c'était |
| --- | --- |
| **« Les aides à l'écriture du code »** (choisi) | Extraits de code, en-têtes et sections de commentaires, squelettes .h et .cpp, couleurs, convertisseurs de nombres et de caractères |
| « Ces aides et les deux concepteurs » | En plus : tables de vérité et machines à états, filtres numériques. Tous deux écrivent le code C |
| « Tout, modules compris » | En plus : ses modèles de fichiers et ses modules UART, sockets, CAN, I2C, SPI, Python et Lua |
| « Seulement l'explorateur » | Rien d'autre de CPM pour l'instant |

Les concepteurs et les modules restent donc de côté, jusqu'à ce qu'il les demande.

## Ce qui est fait

Sur une branche, sans changer le numéro de version.

- **Un projet textuel.** « Nouveau projet » propose un diagramme, du C++ ou du C. Le projet n'a ni VI, ni types, ni
  macros : des fichiers dans `code/`, rangés dans des dossiers, et leur `main`. Il produit un programme, une DLL ou une
  bibliothèque statique. F5, la console, ses arguments, les erreurs à leur ligne — celles du compilateur et celles de
  l'éditeur de liens — sont ceux des autres projets. Un fichier, un dossier se laisse hors du programme ; un code existant
  s'importe avec ses dossiers.
- **L'éditeur de code.** Chercher et remplacer dans le fichier et dans tout le projet, aller à une ligne, à une définition,
  aux usages, de l'en-tête à la source ; la liste de ce que le fichier définit ; les fautes dans la marge ; commenter,
  monter, dupliquer, décaler des lignes ; une annulation à lui. Vingt mille lignes s'y écrivent comme vingt.
- **Les bibliothèques.** 3 279 fiches du C, du C++ et de Qt, tirées de « JC Lib » par `tools/bibliotheques.py` : un arbre et
  une recherche à gauche, une fiche à droite avec un champ par paramètre et ses valeurs possibles, l'appel écrit au curseur
  avec l'`#include` qui manque. La complétion, l'aide de signature et F12 les connaissent aussi. Les fonctions des en-têtes
  du projet y sont, avec leur commentaire.
- **Les aides à l'écriture.** L'en-tête de fichier et ses évolutions, les sections, les grandes lettres, le commentaire
  d'une fonction (« /** » puis Entrée) ; quinze extraits ; les siens, gardés d'un workspace à l'autre ; les convertisseurs
  de couleurs, de nombres, de caractères ; les modèles d'un fichier neuf.
- **Un exemple**, `DemoTextuel` : du C++ et du C, qui lisent un fichier CSV et en dessinent l'histogramme.

## Ce qui a été décidé sans lui

Dit à la livraison ; chacun de ces choix se change.

1. **Un projet textuel n'a aucun diagramme.** Un projet à diagrammes garde ses fichiers C et C++, dont les fonctions sont des
   blocs, et le `main` de l'outil. Passer de l'un à l'autre n'est pas proposé.
2. **Rien ne s'ajoute à ses sources.** Pas d'en-tête de l'outil, pas de `main` caché. Une seule source de Filaire,
   `fl_console.cpp`, s'ajoute à un programme : elle fait partir sa sortie aussitôt quand c'est Filaire qui le lance, et ne
   fait rien ailleurs.
3. **Chaque dossier qui a un en-tête est donné au compilateur** : `#include "sonde.h"` marche de partout, comme
   `#include "capteurs/sonde.h"`.
4. **L'absence de `main`, ou un second, est un avertissement** : l'éditeur de liens tranche.
5. **Les textes des fiches restent en anglais**, tels qu'il les a écrits ; les groupes de l'arbre, eux, sont en français.
6. **Les fiches de SDL, d'OpenCV et de Windows** que cite CPM n'étaient pas dans le zip : il peut les envoyer.
7. **Ses extraits, son nom et sa société** sont dans son dossier de réglages, pas dans le workspace : ils ne partent pas avec
   un projet qu'il donne.
8. **Les fichiers sont en UTF-8.** Un fichier importé en Windows-1252 est converti, et l'éditeur le dit.

## Ce qui reste à voir avec lui

- Les deux concepteurs (tables de vérité et machines à états ; filtres numériques) et les modules de CPM.
- Traduire en français la ligne qui dit ce que fait chaque fonction, sur les fiches.
- Un débogage pas à pas de ces fichiers : la marge de l'éditeur sait porter une marque par ligne, et F8 à F11, les touches du
  débogage d'un diagramme, n'y font encore rien.
- Mettre en forme un fichier entier (l'indentation, les espaces) : rien ne le fait encore.
