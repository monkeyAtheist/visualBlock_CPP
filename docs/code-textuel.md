# Filaire — les projets textuels et l'éditeur de code : ce qui a été demandé, ce qui est décidé, ce qui est fait

Tenu depuis le 30 décembre 2026, quand l'utilisateur a demandé qu'un projet C ou C++ puisse se faire sans aucun diagramme,
« IDE classique », avec les outils de son application CPM ; et depuis le 31, qu'un tel projet puisse avoir une IHM dessinée et
l'en-tête qui va avec. Ce document dit ce qu'il a demandé, avec ses mots, ce qu'il a choisi, ce qui est fait et ce qui reste à
voir avec lui. Comment c'est fait : `docs/architecture.md` § 4, « Un projet textuel » et « L'IHM d'un projet textuel », § 8,
« L'IHM d'un projet textuel », et § 9, « Un fichier de code ». La suite : `docs/feuille-de-route.md`, lot 8.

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

**31 décembre, 15 h 44** — après avoir joué les essais sur son PC, dans le chat du projet :

> Parfait j'ai pu run les tests et ça marche bien. Je penses qu'on est plutot pas mal, on pourrait essayer d'améliorer encore
> en ajoutant la possibilitée de faire une IHM dans un projet textuel avec notre ui designer et on aurait un fichier .h
> associé avec l'ID des elements, les callbacks etc... générer automatiquement comme dans Labwindows CVI et des logiciels
> similaires.

Lu ainsi :

| Ses mots | Ce qui est fait |
| --- | --- |
| « une IHM dans un projet textuel avec notre ui designer » | l'onglet « IHM » des projets à diagrammes, le même, dans un projet C ou C++ : un élément n'y est lié à aucune variable, il porte sa valeur |
| « un fichier .h associé avec l'ID des elements » | `code/ui.h`, écrit par l'outil : `UI_SETPOINT` pour l'élément « Setpoint », et une constante par choix, courbe, onglet, article de menu, écran |
| « les callbacks » | une fonction du projet par geste, choisie dans la fiche de l'élément, commencée par l'éditeur dans la source qu'on lui dit ; son prototype est dans `ui.h` |
| « etc... » | de quoi conduire l'IHM : `ui_run`, `ui_get`, `ui_set`, des minuteries, des boîtes de dialogue |
| « générer automatiquement » | à chaque enregistrement de l'IHM et avant chaque compilation ; un nom qui change suit dans les sources |
| « comme dans Labwindows CVI et des logiciels similaires » | le principe de CVI, relu dans sa documentation, et la correspondance fonction par fonction, dans l'aide |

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

**31 décembre, 15 h 57** — la carte « Choisir les noms des fonctions que donne ihm.h ». Il appuie sur « En français :
ihm_lire, ihm_ecrire », puis écrit à 15 h 58 ce qui le remplace :

> Quoi que en anglais se serait mieux mais il faudrait peut etre uniformiser le tous en anglais

**31 décembre, 16 h 29** — on lui demande si c'est « seulement le code, ou aussi l'interface » :

> non juste le code car par convention on ecrit en anglais dans le code

Les noms qui s'écrivent en code sont donc en anglais : ceux de `ui.h`, ceux que l'outil propose pour un élément neuf et pour une
fonction, ceux de l'exemple ; et, à la suite de ce lot, ceux des scripts d'une IHM (`filaire.js`), où les anciens noms restent
valables, puis ceux que l'outil donne dans le C++ d'un diagramme. L'interface, l'aide, les commentaires et ce que montre une
fenêtre restent en français.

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
- **L'IHM d'un projet textuel** (31 décembre). « Nouveau projet » la propose, le menu du projet aussi. Elle se dessine dans
  l'onglet « IHM » de tous les projets, avec ses écrans, ses onglets, ses menus, ses fenêtres et ses styles, dans la fenêtre
  d'un navigateur ou de bureau. L'outil en écrit `code/ui.h`, que les sources incluent. La fiche d'un élément dit sa constante,
  les lignes qui le lisent et le règlent, les fonctions qu'il appelle ; l'onglet « Erreurs », celles qui manquent. Un exemple,
  `DemoIHMTextuelle`, un four de laboratoire en C ; un sujet d'aide, avec la correspondance LabWindows/CVI.
- **Le code que l'outil propose, en anglais** (31 décembre, à la suite) : les modèles d'un fichier neuf, les extraits, le début d'une
  bibliothèque — `int probe_add(int a, int b)` ; les sources des exemples `DemoTextuel` et `DemoFichiers`. Leurs commentaires et
  ce qu'un programme affiche restent en français.
- **Les scripts d'une IHM en anglais** (de même). `filaire.get`, `set`, `listen`, `press`, `follow`,
  `showScreen`, `open`… ; les événements `filaire-screen`, `filaire-window`, `filaire-tab` ; `data-goto`, `data-screen`, `data-tab`
  dans une page. Une page écrite avec les noms français marche sans y toucher.
- **Le C++ écrit depuis un diagramme, en anglais** (de même) : ce que l'outil y ajoute de son cru, une variable (`pending_n1`,
  `rank_valeurs`), les fonctions cachées d'une classe (`fl_construct`, `fl_close`), un fichier (`fl_callbacks.cpp`). Les noms du
  projet — ses VI, ses variables, ses classes — sont ceux de l'utilisateur, et ne changent pas. De même les sources de l'exemple
  `DemoBlocsCpp`, le programme de `DemoBibliotheque`, et `$HERE`, l'endroit d'un bloc écrit en C++, à côté de `$ICI`.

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

Pour l'IHM d'un projet textuel, le 31 décembre :

9. **Le principe de CVI, pas ses noms.** `ui_run` au lieu de `RunUserInterface` : un programme peut inclure `ui.h` et le
   `userint.h` de CVI sans que l'un gêne l'autre. L'aide et le mode d'emploi donnent la correspondance.
10. **Une fonction par geste**, `void OnSpeed(const UiEvent *event)`, plutôt qu'une par élément qui trie les événements par un
    `switch`. La fiche nomme la fonction de chaque geste, et la même peut servir à plusieurs.
11. **Une constante sans le nom de la fenêtre**, `UI_SPEED` et non `PANEL_SPEED` : l'ID d'un élément est déjà unique dans son IHM,
    et le déplacer dans une autre fenêtre ne change rien au code.
12. **L'élément porte sa valeur**, son type et sa valeur de départ, là où un projet à diagrammes le lie à une variable. Un nombre à
    régler part entre son minimum et son maximum.
13. **Un élément réglé par le programme n'appelle pas sa fonction** : elle n'est là que pour l'utilisateur, comme chez CVI.
14. **`ui.h` est à l'outil** : il ne se modifie, ne se renomme ni ne se supprime. Un fichier que l'utilisateur aurait déjà sous
    ce nom n'est jamais touché : l'outil demande de le renommer.
15. **Les sources suivent un nom qui change**, et s'ouvrent modifiées : rien n'est écrit sur le disque avant qu'il enregistre.
16. **La fenêtre se ferme quand l'utilisateur la ferme** : sa fonction est prévenue, sans pouvoir refuser. Une IHM neuve se ferme
    avec le programme.
17. **Les sources de l'outil gardent leurs options**, C++17 et `-O1`, quelles que soient celles du projet : un projet en C89, tous
    les avertissements demandés, compile son IHM sans en recevoir un.
18. **Une bibliothèque n'a pas d'IHM**, ni une page écrite à la main : elle n'aurait pas d'éléments à donner au code.

Pour les scripts d'une IHM, le même jour :

19. **Les noms d'avant restent**, sans date de fin : `filaire.lire`, `data-vers`, `filaire-ecran` et les autres répondent toujours,
    avec leurs clés françaises. L'aide n'en dit qu'une ligne ; la complétion ne les propose plus, et un ancien nom qu'on tape mène
    au nouveau.
20. **Les mêmes mots que `ui.h` quand la chose est la même** : `get`, `set`. Les autres sont ceux qu'attend qui écrit du
    JavaScript : `listen`, `press`, `follow`, `open` ; `showScreen` rappelle `ui_show_screen`.
21. **Restent en français** : les noms des variables, des VI et des éléments, qui sont les siens ; `perso.css` et `perso.js`, des noms de
    fichiers ; `filaire-boite` et `filaire-avis`, que sa feuille de style nomme ; les messages.
22. **Rien de ce qui est déjà écrit n'est renommé** : ni ses fichiers, ni les extraits qu'il a gardés, ni un exemple déjà copié
    dans son workspace. Les textes que ses nœuds de code contiennent gardent les noms de leurs broches, qui sont ceux de ses
    variables.

Pour le C++ écrit depuis un diagramme, le même jour :

23. **Les noms d'avant ne sont pas gardés**, au contraire des scripts : ce C++ est à l'outil, qui le réécrit en entier à chaque
    compilation, et le mode d'emploi n'a jamais demandé d'en citer un. `tests/test_core.py` tient la liste des mots dont le
    générateur se sert ; un mot neuf s'y ajoute, en anglais.
24. **Restent tels quels** les mots qui sont aussi anglais (`cadence_n1`, `passage_n1`, `section_n1`), ceux de Filaire (`vi_`, `ihm`,
    `face_`), le dossier `tiers/` et l'option `FILAIRE_TIERS`, qui en porte le nom ; les commentaires, en français.
25. **Ce qu'un autre programme appelle ne change pas** : l'en-tête d'une bibliothèque exportée et ses fonctions, jusqu'au `bib` mis
    devant un nom de projet qui commence par un chiffre.
26. **Une étiquette sans lettre latine** devient `input`, `output`, `value`… là où elle devenait `entree`, `sortie`, `valeur`.
27. **`$ICI` reste valable**, à côté de `$HERE` : des blocs déjà écrits s'en servent. Une entrée que l'on aurait appelée `HERE` passe
    devant.

## Ce qui reste à voir avec lui

- Ce que CVI permet et pas encore Filaire : refuser la fermeture, griser un article de menu, changer les choix d'une liste
  pendant que le programme tourne, dessiner trait par trait dans un canevas. Un code CVI existant ne se convertit pas.
- Les deux concepteurs (tables de vérité et machines à états ; filtres numériques) et les modules de CPM.
- Traduire en français la ligne qui dit ce que fait chaque fonction, sur les fiches.
- Un débogage pas à pas de ces fichiers : la marge de l'éditeur sait porter une marque par ligne, et F8 à F11, les touches du
  débogage d'un diagramme, n'y font encore rien.
- Mettre en forme un fichier entier (l'indentation, les espaces) : rien ne le fait encore.
