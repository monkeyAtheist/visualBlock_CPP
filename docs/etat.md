# Filaire — où en est le projet

État à la version **0.62.0**, le 26 décembre 2026. À tenir à jour à chaque version.
La suite prévue : `docs/feuille-de-route.md`. Comment travailler dans ce dépôt : `CLAUDE.md`.

## En deux mots

Filaire est un outil de programmation visuelle à la manière de LabVIEW : on y dessine des diagrammes de blocs reliés
par des fils, il en génère du C++17 lisible, le compile et produit un exécutable natif. Rien n'est interprété.
Il gère un workspace de projets, des sous-VI, et, depuis la 0.59, une face-avant par VI.

« Filaire » est un nom de travail. Le projet a commencé début décembre 2026 ; il a un seul utilisateur, son commanditaire,
qui le compile et l'essaie sous Windows, et à qui l'on s'adresse en français et au « vous ».

## Les chiffres

| | |
| --- | --- |
| Version | 0.62.0 (`src/util.cpp`, `CMakeLists.txt`) |
| Format des VI | 58 (`kViFormat`, `src/model.cpp`, qui en garde l'histoire) |
| Blocs du catalogue | 535 (`resources/core.blocks.json`) |
| Exemples | 63 (`examples/`) |
| Sujets de l'aide | 64 (`web/js/help.js`) |
| Cœur C++ | 69 fichiers, 48 000 lignes (`src/`, hors `embedded_assets.cpp`) |
| Runtime des programmes | 72 fichiers, 70 000 lignes (`resources/`) |
| Bibliothèques tierces | SDL 3.4.22 et Dear ImGui 1.93.1 (`tiers/`), pour la fenêtre de bureau d'une vue et pour elle seule ; ni l'outil ni les autres programmes n'en dépendent |
| Éditeur | 128 fichiers, 65 000 lignes (`web/js/` : 126 modules, et deux scripts ordinaires — `filaire.js`, que les programmes à vue web servent à leur page, et `previewbridge.js`, que l'aperçu d'une vue lui sert à sa place) |
| Essais | 268 suites pytest, 4 311 essais, 176 000 lignes ; huit essais node, et un neuvième qui tire ses cas au hasard (`tests/`) |

## Ce qui est fait

- **Le socle** : diagramme, typage, génération du C++, compilation (g++, clang++, MSVC détectés), exécution,
  « Déjà compilé », compilation fichier par fichier sur plusieurs cœurs ; workspace, projets, sous-VI ;
  l'éditeur dans sa fenêtre, sans console.
- **Le langage** : boucles While, For et cadencée, condition à plusieurs cas, séquences, désactivation,
  gestion d'erreur, tunnels, registres à décalage ; variables locales et globales ; tâches, boucle For parallèle
  et toute la synchronisation ; VI génériques et structure de spécialisation ; classes (attributs, méthodes,
  héritage, interfaces, surcharge, virtuel) ; macros ; nœud de code C++.
- **Le code textuel** (après la 0.62.0, pas encore dans une version livrée) : des fichiers `.c`, `.cpp` et `.h` libres dans `code/`,
  édités dans des onglets, compilés avec le projet ; les fonctions de leurs en-têtes sont des blocs (`DemoFichiers`).
  Et des projets sans aucun diagramme, en C ou en C++, avec leur propre `main` (`DemoTextuel`) ; un éditeur de code
  complet pour ces fichiers ; l'explorateur de bibliothèques et les aides à l'écriture de son application CPM.
  Essayé sous Linux et sous Wine ; ni sous un vrai Windows, ni dans Edge, ni avec MSVC.
- **L'IHM d'un projet textuel** (après la 0.62.0, pas encore dans une version livrée) : elle se dessine dans le même
  designer, dans la fenêtre d'un navigateur ou de bureau, et l'outil en écrit `ui.h`, l'en-tête par lequel le C ou le C++
  du projet la conduit : une constante par élément, le prototype des fonctions qu'elle appelle, `ui_run`, `ui_get`,
  `ui_set`… (`DemoIHMTextuelle`). C'est le principe de LabWindows/CVI. Essayée sous Linux dans Chromium et sur un écran
  virtuel, et sous Wine avec le g++ 16.1 de Windows ; ni dans Edge, ni sous un vrai Windows, ni avec MSVC.
- **Les types** : entiers de 8 à 64 bits, flottants, complexes, chaînes, tableaux, matrices, clusters, énumérations,
  dictionnaires, références (files, verrous, liaisons, objets…), image, son.
- **Les 535 blocs**, par familles : numérique, comparaison, booléen, chaînes, tableaux, algèbre, analyse, signal,
  fichiers (texte, INI, JSON), console, popups et boîtes de dialogue, temps, système, synchronisation, liaisons (série, TCP,
  UDP, pipes), web (client et serveur HTTP), SSH, instruments (SCPI, VISA), bibliothèques (DLL), image, vidéo et
  caméra, son, Wi-Fi, Bluetooth et BLE.
- **L'éditeur** : menu de pose par familles, câblage au clic, fils déplaçables, traversée des structures,
  pages Types, Variables globales, Macros, Bibliothèques ; éditeur de code avec coloration et complétion ; aide.
- **L'interface de l'éditeur** (après la 0.62.0, pas encore dans une version livrée) : un thème sombre (clair, sombre, ou
  comme le système), une barre de menus, une barre d'outils à pictogrammes, une barre d'état, des panneaux qui se replient,
  une fenêtre « Paramètres ». Sur chaque page, la même disposition : une boîte à outils à gauche — les blocs d'un
  diagramme, les éléments d'une face-avant ou d'une vue web —, une barre d'une ligne au-dessus, à droite une fiche dont les
  explications sont derrière un « ? ». Essayée sous Linux dans Chromium ; ni dans Edge, ni sous un vrai Windows.
- **Les options d'un projet** (après la 0.62.0, pas encore dans une version livrée) : une page qui règle ce qu'il produit,
  comment il se compile, en 32 ou en 64 bits, et ce qu'« Exécuter » lance ; un programme cible et sa ligne de commande pour une
  DLL. Essayées sous Linux et sous Wine ; ni dans Edge, ni sous un vrai Windows, ni avec MSVC.
- **Le débogage sur le diagramme** (après la 0.62.0, pas encore dans une version livrée) : des points d'arrêt sur un bloc, une
  structure ou un fil, le pas à pas, la valeur d'un fil sous la souris ou sous une sonde ; un programme, un VI seul, une DLL
  dans son programme cible. Essayé sous Linux, sous Wine, et, le 31 décembre, sur le PC Intel de l'utilisateur, avec son
  MinGW et dans Edge ; jamais avec MSVC.
- **La face-avant** (0.59 à 0.62) : une par VI, ses commandes et ses indicateurs ; le mode labo (un VI exécuté seul
  depuis sa face-avant) ; les graphes (déroulant, tableau, XY, signal) ; l'IHM du programme (la face-avant du VI
  principal dans la fenêtre du programme compilé) ; les boîtes de dialogue ; les réglages de la fenêtre.
- **La vue web** (après la 0.62.0, pas encore dans une version livrée) : l'IHM du programme se choisit par projet — aucune,
  la face-avant du VI principal, ou une vue web, rangée dans `ihm/`, que le programme sert à sa fenêtre et qui lit et règle
  ses variables. Elle se dessine dans l'éditeur (l'onglet « Vue web » : palette, canevas, propriétés ; `DemoVueDessinee`),
  ou s'écrit à la main, en HTML, CSS et JavaScript, avec `filaire.js` (`DemoVueWeb`). Sa feuille de style, son script et
  sa page s'écrivent dans l'onglet, le canevas applique la feuille de style, et sa fenêtre a un thème — clair, sombre,
  comme le système (troisième étape, première partie). « Aperçu » la joue sans compiler, avec son script, devant un
  programme simulé ; une vue dessinée se reprend à la main, en une page qui garde ses éléments ; une variable se crée
  depuis la palette, les éléments se répartissent, les commandes ont un ordre de tabulation (troisième étape, seconde
  partie). Une vue peut avoir plusieurs écrans dans la même fenêtre, qui en montre un à la fois : on y pose une barre
  d'écrans et des boutons d'écran, et une variable dit au diagramme l'écran montré, ou le laisse le choisir
  (`DemoVueEcrans`). Essayée sous Linux dans Chromium, et sous Wine pour l'outil et le programme — les
  écrans dans Chromium seulement ; ni dans Edge, ni sous un vrai Windows, ni avec MSVC.
- **La fenêtre de bureau d'une vue dessinée** (après la 0.62.0, pas encore dans une version livrée) : la vue dessinée
  s'ouvre, au choix, dans la fenêtre d'un navigateur ou dans une fenêtre de bureau, que le programme crée et dessine
  lui-même avec SDL3 et Dear ImGui — ni navigateur, ni page, ni serveur local. Le même designer, le même modèle, les mêmes
  variables ; quatre réglages de fenêtre de plus (croix inactive, taille fixe, fenêtre qui reste où elle s'ouvre, premier
  plan) et l'icône de la fenêtre (`DemoVueBureau`). Elle dessine tous les éléments du designer — les panneaux, les
  onglets, la barre de menus, le tableur et l'arbre compris — et l'état et l'apparence qu'on leur règle ; pas un bloc de
  HTML. Les deux bibliothèques sont dans `tiers/`, à côté de l'outil. Essayée sous Linux, sur un écran virtuel, sous Wine,
  et, le 30 décembre, sur le PC Intel de l'utilisateur, avec son MinGW ; pas sur son PC ARM64 ; MSVC est refusé.
- **Les variables globales sur une IHM** (après la 0.62.0, pas encore dans une version livrée) : une variable globale du
  projet se pose sur la face-avant d'un VI ou se lie à la vue web, en commande ou en indicateur ; la fenêtre la règle et la
  montre, tous les VI du projet la lisent et l'écrivent (`DemoGlobalesIHM`). Essayées sous Linux dans Chromium, et sous
  Wine pour le programme ; ni dans Edge, ni sous un vrai Windows, ni avec MSVC.
- **Des éléments de plus pour une IHM** (après la 0.62.0, pas encore dans une version livrée) : un cadran à aiguille, un
  bouton rotatif, un réservoir, un thermomètre, un grand afficheur, des interrupteurs à bascule et à levier, un bouton
  lumineux ; une barre et une glissière debout, un voyant carré ; des graduations, des zones de couleur, un repère, une
  couleur — sur la face-avant d'un VI comme dans une vue web (`DemoTableauDeBord`). C'est le premier lot d'une demande du
  28 décembre, qui en compte six. Essayés sous Linux dans Chromium ; ni dans Edge, ni sous un vrai Windows.
- **Ranger les éléments d'une IHM** (après la 0.62.0, pas encore dans une version livrée) : aligner les éléments choisis
  sur six repères — les quatre bords et les deux axes de ce qui les entoure —, les répartir, leur donner la même largeur
  ou la même hauteur ; un élément seul se centre dans la fenêtre. Dans une vue web comme sur la face-avant d'un VI, qui
  n'avait rien pour ranger, et qui y gagne le cadre de sélection tracé à la souris. C'est le deuxième lot de la demande
  du 28 décembre. Essayé sous Linux dans Chromium ; ni dans Edge, ni sous un vrai Windows.
- **La structure d'événements** (après la 0.62.0, pas encore dans une version livrée) : le diagramme attend ce que
  l'utilisateur fait dans la fenêtre, au lieu de relire ses commandes à chaque tour — une structure à cadres, celle de
  LabVIEW : la valeur d'une commande a changé, la fenêtre se ferme, le délai est écoulé (`DemoEvenements`). Elle vaut
  pour la face-avant d'un VI exécuté seul, pour la fenêtre du programme et pour une vue web. C'est la première des deux
  façons de recevoir les événements de l'IHM qu'il a choisies le 28 décembre. Essayée sous
  Linux dans Chromium, et sous Wine pour le programme ; ni dans Edge, ni sous un vrai Windows, ni avec MSVC.
- **Le nœud « Propriétés »** (après la 0.62.0, pas encore dans une version livrée) : le diagramme lit et écrit, pendant
  que le programme tourne, les réglages de la fiche d'un élément de l'IHM — son libellé, sa couleur, ses bornes, sa
  place… —, en visant une variable que l'IHM montre, un élément de la vue web ou un décor (`DemoProprietes`). Il vaut
  pour la face-avant d'un VI exécuté seul, pour la fenêtre du programme et pour une vue web dessinée. C'est, de sa
  demande du 28 décembre, « l'équivalent d'un noeud de propriétés ». Essayé sous Linux dans Chromium, sous Wine pour le
  programme, et par lui sous Windows le 29 décembre, avec g++ 16.1.0 : « Très bien ça fonctionne ». Repris le même jour
  sur ses retours : un ID par élément, un nœud réduit à celui de sa cible sous un onglet de couleur, une croix par
  ligne ; cela n'a encore tourné que sous Linux, dans Chromium. Jamais avec MSVC.
- **L'état et l'apparence des éléments d'une IHM** (après la 0.62.0, pas encore dans une version livrée) : griser un
  élément, le rendre invisible ; régler la police, la taille, la graisse, l'italique et la couleur de ses lettres, la
  couleur de son libellé, son fond, sa bordure — pour un élément ou pour plusieurs éléments choisis, dans une vue web
  comme sur la face-avant d'un VI. C'est le troisième lot de la demande du 28 décembre. Essayé sous Linux dans
  Chromium ; ni dans Edge, ni sous un vrai Windows, où sont les polices qu'on y nommera.
- **Un panneau, des onglets, une barre de menus** (après la 0.62.0, pas encore dans une version livrée) : deux éléments
  qui en contiennent d'autres, et une barre qui se colle en haut, en bas ou sur un côté, dont l'article choisi écrit son
  nom dans une variable — dans une vue web (`DemoVueOnglets`, `DemoVueMenus`) comme sur la face-avant d'un VI. Ce sont les
  quatrième et cinquième lots de la demande du 28 décembre. Essayés sous Linux dans Chromium ; ni dans Edge, ni sous un
  vrai Windows.
- **Un tableur et un arbre** (après la 0.62.0, pas encore dans une version livrée) : un tableau de clusters, un tableau à
  deux dimensions, une matrice, un dictionnaire montrés en lignes et en colonnes, et réglés case par case ; un texte
  choisi parmi des branches rangées les unes dans les autres — dans une vue web (`DemoVueTableur`), dans une fenêtre de
  bureau et sur la face-avant d'un VI. C'est le sixième et dernier lot de la demande du 28 décembre. Essayés sous Linux
  dans Chromium ; ni dans Edge, ni sous un vrai Windows.
- **La suite des éléments d'une IHM** (après la 0.62.0, pas encore dans une version livrée) : une barre et un réservoir
  couchés ou debout dès la palette, gradués, aux couleurs de leur remplissage, un couvercle ; une horloge, un afficheur
  7 segments, un afficheur d'image ; un petit dossier au bout d'un champ de texte, un explorateur de fichiers ; des
  traits, des formes, du relief ; une page web dans un cadre (`DemoCadreWeb`) ; cinq familles de design, au choix de
  chaque élément ; et les vôtres, un groupe d'éléments gardé pour tous vos projets. Dans une vue web, sur la face-avant
  d'un VI et dans la fenêtre de bureau, où la page d'un cadre s'ouvre dans le navigateur. Ce sont les sept premiers lots
  de deux demandes, du 30 et du 31 décembre ; le huitième, des pièces qui suivent une valeur, est à faire. Essayés sous
  Linux, et sous Wine pour les fichiers et ce qui donne les pages ; ni dans Edge, ni sous un vrai Windows, ni avec MSVC.
- **Les VI de rappel** (après la 0.62.0, pas encore dans une version livrée) : une commande de l'IHM, une barre de menus
  ou des onglets nomment un VI du projet, que le programme appelle à chaque geste de l'utilisateur ; trois blocs
  exécutent l'IHM, « Exécuter l'IHM », « Traiter les événements », « Quitter l'IHM » (`DemoRappels`). Ils valent pour la
  face-avant d'un VI exécuté seul, pour la fenêtre du programme, pour une vue web dessinée et pour sa fenêtre de bureau.
  C'est la seconde des deux façons de recevoir les événements de l'IHM qu'il a choisies le 28 décembre. Essayés sous
  Linux, et sous Wine pour le programme ; ni dans Edge, ni sous un vrai Windows, ni avec MSVC.
- **Les gestes sur un élément** (après la 0.62.0, pas encore dans une version livrée) : un clic, un double clic, une
  touche, le clavier qui vient à un élément ou s'en va, sur n'importe quel élément d'une IHM, reçus par une structure
  d'événements ou par un VI de rappel. Essayés sous Linux ; ni dans Edge, ni sous un vrai Windows, ni avec MSVC.
- **Le nœud « Méthode » de l'IHM** (après la 0.62.0, pas encore dans une version livrée) : le diagramme fait faire
  quelque chose à un élément — lui donner le clavier, le remettre à sa valeur initiale, effacer un graphe, montrer une
  ligne — ou à la fenêtre — passer au premier plan, se fermer (`DemoMethodes`). C'est l'autre moitié des « noeud de
  propriétés / invoke nodes » de sa demande du 28 décembre. Essayé sous Linux, et sous Wine pour les programmes ; ni
  dans Edge, ni sous un vrai Windows, ni avec MSVC.
- **Ce qu'un tableur et un arbre disent au diagramme** (après la 0.62.0, pas encore dans une version livrée) : une case
  changée ou choisie, avec sa ligne, sa colonne et le nom de celle-ci ; une branche ouverte ou refermée, avec son nom ;
  reçues par une structure d'événements ou par un VI de rappel, comme un clic (`DemoCases`). Essayé sous Linux, et sous
  Wine pour les programmes ; ni dans Edge, ni sous un vrai Windows, ni avec MSVC.
- **Un élément reçu sur un fil** (après la 0.62.0, pas encore dans une version livrée) : « Propriétés » et « Méthode »
  prennent l'ID de l'élément à une entrée ; une boucle, un sous-VI, un VI de rappel servent alors à plusieurs éléments
  (`DemoVoies`). Essayé sous Linux, et sous Wine pour le programme de l'exemple ; ni dans Edge, ni sous un vrai Windows,
  ni avec MSVC.
- **Plusieurs fenêtres dans une IHM** (après la 0.62.0, pas encore dans une version livrée) : à la façon des panels de
  LabWindows/CVI, des fenêtres de plus, chacune avec ses éléments, qu'un bouton, un menu ou le diagramme ouvre et
  ferme ; l'une dépend d'une autre, et s'affiche à l'intérieur d'elle, ou d'aucune, et c'est une vraie fenêtre
  (`DemoVueFenetres`). Dans une vue web, dans sa fenêtre de bureau et sur la face-avant d'un VI ; et le fond des deux
  éditeurs défile. Essayé sous Linux, et sur son PC pour les programmes, dans Edge et en fenêtres de bureau ; l'éditeur
  n'y a pas été vu dans Edge, et rien ne l'a été avec MSVC.
- **Des popups sur le diagramme** (après la 0.62.0, pas encore dans une version livrée) : six blocs qui ouvrent une popup
  dans la fenêtre du programme et rendent la réponse — informer, faire cocher, choisir, écrire un texte, donner un nombre —,
  ou une notification qui n'arrête rien. Leurs boutons, leur image, leur nature, qui a son logo et sa couleur, se règlent
  dans la fiche du bloc, et « Voir la popup » la montre sans rien compiler (`DemoPopups`). Dans la fenêtre d'une face-avant,
  dans une vue web et dans sa fenêtre de bureau ; dans la console sans IHM. Essayées sous Linux et sous Wine ; ni dans Edge, ni sous
  un vrai Windows, ni avec MSVC.
- **Le navigateur de fichiers** (après la 0.62.0, pas encore dans une version livrée) : une boîte dessinée par l'éditeur pour
  parcourir le disque — emplacements, fil d'Ariane, liste triée, clavier. Elle sert à importer un projet, à ouvrir ou créer
  un workspace, et à choisir le fichier ou le dossier qu'attend l'entrée d'un bloc : un petit dossier à droite de la constante,
  de la variable ou de la commande qui la nourrit. Essayé sous Linux dans Chromium, et sous Wine pour ce que l'outil lit du
  disque ; ni dans Edge, ni sous un vrai Windows.

Le détail, version par version, est dans `README.md` et `docs/architecture.md`.

## Après la 0.62, pas encore dans une version : la sortie en DLL et en .lib

Le but du projet, tel que l'utilisateur l'a écrit le 26 décembre 2026 : « L'application permet de build un .exe, une DLL,
un .lib etc... ». Le premier morceau du lot 7 est fait sur une branche à part, sans changer le numéro de version :
- `project.json` dit ce que le projet produit (`"type"` : `exe`, `dll` ou `lib`) et les VI qu'il exporte (`"exports"`) ;
- chaque VI exporté est une fonction C, `<Projet>_<VI>` ; l'en-tête `<Projet>.h` va dans `build/bin`, à côté de la bibliothèque ;
- l'exemple `DemoBibliotheque`, et `program/caller.cpp`, un programme C++ écrit hors de Filaire qui l'appelle.

Vérifié : sous Linux (g++ 13, clang++ 18 : un `.so`, un `.a`), et sous Wine avec MinGW-w64 croisé (GCC 13 : la `.dll`, sa
bibliothèque d'importation, son `.def`, la `.lib`, appelées par un programme compilé à part, et la DLL chargée par
`LoadLibrary`) — `tests/test_bibliotheque.py`, `tests/test_ui_bibliotheque.py`, `tests/test_windows.py`.
**Pas vérifié** : MSVC. Ses lignes de commande (`cl /LD`, `lib`) sont écrites et comparées à ce qu'on en attend, jamais
exécutées ; un vrai Windows ; un programme de Visual Studio qui appelle une DLL faite par MinGW (l'en-tête dit comment).
Ce qui reste du lot 7 : `docs/feuille-de-route.md`.

## Après la 0.62, pas encore dans une version : la vue web, première étape

Le lot 6 de la feuille de route, ouvert le 26 décembre 2026. Ce jour-là l'utilisateur a choisi, par carte, ce qui fait foi
pour une vue web — « Le modèle du designer », contre « Le HTML sur le disque » — puis, à la question « Voulez-vous que je
lance son développement ? » (celui de la première étape, « une page web liée aux variables du programme »), il a répondu :
« Oui tu peux commencer ». `docs/face-avant.md` garde les deux. Fait sans changer le numéro de version, et dans `main`
depuis le 26 décembre :
- `project.json` dit l'IHM du programme (`"ihm": {"kind": "web", "view": "principale"}`) ; sans la clé, rien ne change ;
- la vue est un dossier du projet, `ihm/principale` : son modèle (`vue.ihm.json` : la fenêtre, la page, les variables locales
  liées), sa page et ses fichiers, écrits à la main ; le programme les emporte et les sert à sa fenêtre, en un seul exe ;
- `filaire.js`, que le programme fournit à la page : lire, régler, écouter les variables du VI principal, suivre chaque écriture ;
- dans l'éditeur : « IHM du programme » dans le menu du projet et dans la boîte « Nouveau projet », une page de départ,
  les erreurs de la vue dans l'onglet « Erreurs », un sujet d'aide ;
- l'exemple `DemoVueWeb`.

Vérifié : sous Linux (g++ 13, clang++ 18), la page jouée par Chromium, et un Chromium lancé par le programme lui-même, sans
écran (`tests/test_vue_web.py`, `tests/test_ui_vue_web.py`) ; sous Wine avec MinGW-w64 croisé, l'outil de Windows qui lit la
vue et le programme qui la sert (`tests/test_windows.py`).
**Pas vérifié** : Edge ; un vrai Windows ; MSVC ; la fenêtre d'une vue sur un écran (agrandie, en plein écran : ce sont les
réglages de la 0.62, que la vue reprend sans que l'essai à l'écran ait été refait pour elle).
L'éditeur visuel : la section suivante.

## Après la 0.62, pas encore dans une version : la vue web, deuxième étape (l'éditeur visuel)

Le 26 décembre à 17 h 44 (temps universel), l'utilisateur a répondu aux trois questions qui pesaient sur l'éditeur visuel :
une seule vue par programme « pour commencer », plusieurs étant « à étudier » ; des positions en pixels mises à l'échelle
de la fenêtre, « Oui cela me convient » ; les variables globales liées, intéressantes, après une étude.
`docs/face-avant.md` garde son message. Fait sans changer le numéro de version, et dans `main` depuis le 27 décembre
(0 h 53, temps universel) :
- l'onglet « Vue web » de l'éditeur, qu'ouvre une ligne sous le projet : la palette (les variables du VI principal, les
  formes, le décor), le canevas, qui est la fenêtre du programme à sa taille, et la fiche de la fenêtre ou de l'élément
  choisi ; poser, lier, déplacer, redimensionner, aligner, copier ; annuler, enregistrer (Ctrl+S, et avant chaque
  compilation) ; les erreurs de la vue dans l'onglet « Erreurs », avant même qu'elle soit enregistrée ; les mêmes gestes
  par le menu « Édition » de la barre de menus, qui range aussi les commandes de la barre de l'onglet ;
- le modèle (`vue.ihm.json`, format 2) : ses éléments (`items`), chacun une forme de la face-avant liée à une variable, ou
  un décor — un texte, un cadre, une image, un bloc de HTML ; le cœur le lit, le vérifie et le remet en forme (`src/view.cpp`) ;
- le programme dessine le modèle lui-même (`web/vue.html`, `web/js/vue.js`, `web/js/viewsheet.js`), avec le code qui
  dessine une face-avant : aucun HTML n'est écrit ; `perso.css` et `perso.js`, rangés dans le dossier de la vue, sont
  chargés ensuite ;
- une vue neuve est dessinée ; une vue écrite à la main reste ce qu'elle était, et l'une ou l'autre se choisit dans la
  fiche de la vue ;
- l'exemple `DemoVueDessinee`, le banc de mesure de `DemoVueWeb` dessiné dans l'éditeur ; le sujet d'aide.

Vérifié : sous Linux (g++ 13.3), le cœur — le modèle lu, vérifié, généré, le programme qui sert la page de l'outil, l'API
de l'éditeur (`tests/test_vue_dessinee.py`, 25 essais) ; dans Chromium, la page du programme et l'onglet « Vue web »
(`tests/test_ui_vue_dessinee.py`, 19 essais) ; sous Wine avec MinGW-w64 croisé, l'outil de Windows et le programme d'une
vue dessinée (`tests/test_windows.py`) ; `tools/controles.sh`, sans remarque. Le travail a été reposé sur le `main` qui
venait de recevoir le navigateur de fichiers, et dix-sept suites y ont été rejouées — la vue, l'API, les projets, le
navigateur, les chemins, la mise en page, la face-avant, les onglets, l'IHM, Windows : 256 essais passent, un est sauté
(il lui faut un écran et `openbox`), aucun n'échoue.
Avant cela, vingt-huit suites voisines sur l'arbre d'avant : 424 essais sur 427, un sauté, deux échecs que ce travail ne
cause pas, et qui restent à traiter :
- `test_ui_dll.py::test_creer_une_bibliotheque_et_l_appeler` : la fonction glissée de l'arbre n'arrive pas sur le diagramme.
  Rejoué seul ce jour-là, il échoue sept fois sur neuf, et six fois sur dix avec l'éditeur du `main` d'avant ce travail
  (`7724619`). Le journal des événements de la page montre, dans les passes qui échouent, un `dragstart` sans `mousedown`
  ni `drop`, après trois redessins de l'arbre en 130 ms. Pas compris, pas corrigé ;
- `test_windows.py::test_un_fil_detache_tourne_toujours` : un programme sur cent a fini sur le code 1 sans rien écrire,
  dans deux passes de l'essai sur cinq. Revu deux fois sur 2 100 lancements, machine chargée, la sortie d'erreur gardée :
  « wine client error:0: recvmsg: Connection reset by peer ». Le programme a perdu le serveur de Wine avant d'écrire
  quoi que ce soit ; ce n'est pas un fil perdu (le banc écrirait « 200 199 » et rendrait 3). Les sources de ce banc ne
  sont pas touchées par ce travail. Pas corrigé : l'essai échoue alors à tort — deux passes sur cinq ici.

**Repris sur la nouvelle interface, dans la nuit du 26 au 27 décembre.** La barre de menus, la barre d'état et le thème
sombre sont entrés dans `main` le 26 décembre à 23 h 40 (temps universel), pendant que cette branche attendait sa
relecture ; elle a repris `main` : six conflits, où les deux côtés se gardent, et les ressources ré-embarquées. Ce qui a
été accordé à cette interface :
- `web/vue.css` ne prend plus ses couleurs que dans les deux palettes de `web/style.css` (sept règles en écrivaient une) :
  l'onglet suit le thème de l'éditeur, comme la face-avant, et la fenêtre du programme reste claire. L'onglet a été regardé
  en clair et en sombre, son menu déroulé ; un essai tient la feuille à cette règle ;
- le menu « Édition » agit sur les éléments de la vue — couper, copier, coller, dupliquer, tout sélectionner, supprimer —,
  grisé quand rien n'est choisi ou qu'il n'y a rien à coller, et les commandes de la barre de l'onglet y ont leur entrée,
  sur cet onglet seulement : « Mettre devant », « Mettre derrière », « Aligner », « Poser les entrées et les sorties » ;
- les pages des essais de la vue prennent `FENETRE` (`tests/test_ui.py`) ; la capture `docs/vue-dessinee.png` est refaite
  dans la fenêtre que donne `taille` (`tests/apercu.py`), jouée seule.
Deux essais de plus : `tests/test_vue_dessinee.py` en a 26, `tests/test_ui_vue_dessinee.py` 20.
Rejoué alors, sous Linux et sous Wine : dix-huit suites — la vue (le cœur et l'écran, les deux étapes), l'interface
(`tests/test_ui_interface.py`), l'API, les projets, le navigateur de fichiers, les chemins, la mise en page, la face-avant,
les onglets, l'éditeur, l'IHM, l'embarquement, Windows —, soit 281 essais : 279 passent, un est sauté (il lui faut un écran
et `openbox`), un échoue, `test_ui_vue_dessinee.py::test_deplacer_redimensionner_choisir`. Cet essai lisait la fiche
aussitôt après le canevas, alors qu'elle le suit de 15 à 20 ms — mesuré, et autant avec l'éditeur d'avant la fusion : la
faute est de l'essai, et date de cette branche. Rejoué seul, il échouait dix fois sur seize. Il attend maintenant ce qu'il
lit, comme les lectures de la fiche faites à l'ouverture de l'onglet et au passage d'une vue dessinée à une page écrite à
la main : douze passes sur douze, puis sa suite entière quatre fois de suite. `tools/controles.sh`, sans remarque.
Laissé ainsi, et à lui montrer : en thème sombre, le canevas montre la fenêtre aux couleurs de l'éditeur, non à celles
que le programme aura (`docs/face-avant.md`, décision 36 et « Ouvert »).

**Pas vérifié** : Edge ; un vrai Windows ; MSVC ; l'onglet « Vue web » dans la fenêtre d'Edge ou de Chrome de son PC ; la
fenêtre d'une vue sur un écran (agrandie, en plein écran). La chaîne complète (`tools/verifier.sh`) n'a pas été lancée.
Les deux études qu'il a demandées — plusieurs vues, les variables globales sur une IHM — sont dans le document de
conception de l'UI designer, hors du dépôt. Il a tranché la seconde le 27 décembre : c'est la section suivante. Et la
première le soir même — plusieurs écrans dans une même fenêtre, pour commencer : c'est la section « la vue web, plusieurs
écrans » ; `docs/face-avant.md` (« Ouvert ») dit ce qu'il en reste.
Ce qui reste du lot 6 : `docs/feuille-de-route.md`.

## Après la 0.62, pas encore dans une version : les variables globales sur une IHM

Le 27 décembre à 1 h 17 (temps universel), après avoir lu l'étude qu'il avait demandée la veille, l'utilisateur a répondu
par carte à « Lier les variables globales aux IHM : le faire, et à quel moment ? » : « Oui, avant l'étape 3 » — « Un lot à
part, pour la face-avant et la vue web, dès que l'étape 2 est relue. » `docs/face-avant.md` garde la carte, ce qui lui a été
annoncé avant de commencer, et ce que le lot a tranché (décisions 38 à 48). Fait sur une branche à part, sans changer le
numéro de version, et dans `main` depuis le 27 décembre vers 10 h 02 (temps universel) :
- sur la face-avant d'un VI, celle du VI principal comme celle d'un VI exécuté seul : le clic droit sur la feuille pose une
  globale du projet, en commande ou en indicateur ; sa fiche règle sa forme et son rôle ; le VI l'enregistre (`"global"`,
  format 45, que seuls ces VI prennent) ; la commande d'arrêt de l'IHM peut être une globale ;
- dans l'onglet « Vue web » : une section « Variables globales » dans la palette ; un élément se lie à une globale comme à
  une variable du VI principal, et sa fiche lui donne son rôle ; « vars » et la commande d'arrêt d'une vue en nomment aussi ;
- dans le programme : une globale liée est une commande ou un indicateur de l'espace `flg` (`fl_globals.h`), que tous les
  VI — sous-VI, tâches, VI génériques — lisent et écrivent sous son verrou ; la fenêtre la règle et la montre ; un graphe
  déroulant reçoit chacune de ses écritures ; `filaire.js` la donne à une page écrite à la main (`globale: true`) ;
- les règles de cette première version : les types qui vont déjà sur une IHM ; une constante est toujours un indicateur ;
  un bouton commute sur une globale, il ne s'y arme pas ; un avertissement quand le diagramme écrit une globale que la
  fenêtre règle ; sans IHM (console, DLL, bibliothèque, `--sans-ihm`), le code généré est le même à l'octet près ;
- la page « Variables globales » dit sur quelles faces-avant chaque globale est posée et si la vue web la lie, et refuse
  de supprimer une globale tant qu'elle est montrée ; un VI dont le fichier montre une globale disparue est corrigé à
  l'ouverture ;
- l'exemple `DemoGlobalesIHM` : un banc de mesure dont le VI principal n'a pas une variable ; sa fenêtre règle la consigne
  et montre ce que deux sous-VI mesurent et jugent ; l'aide (« Variables globales », « Face-avant », « IHM du programme »,
  « Vue web »).

Vérifié : sous Linux (g++ 13.3, clang++ 18.1), le cœur — le modèle et le format 45, l'analyse, le code généré avec et sans
IHM, le programme qui tourne (sous-VI, tâches, VI générique, code écrit à la main), les types, la vue web, le serveur de
l'éditeur (`tests/test_globales_ihm.py`, 17 essais) ; dans Chromium, la face-avant, l'onglet « Vue web », la page
« Variables globales », la fenêtre du programme, l'exemple, l'aide (`tests/test_ui_globales_ihm.py`, 9 essais) ; sous Wine
avec MinGW-w64 croisé, le programme de `DemoGlobalesIHM` et l'un de ses sous-VI exécuté seul (`tests/test_windows.py`,
16 essais) ; `tools/controles.sh`, sans remarque. Rejouées avec cela, 99 suites : les 74 de l'éditeur, puisque le nouvel
exemple entre dans l'arborescence de chacune, et 25 du cœur et du runtime — la face-avant, l'IHM, la vue (ses deux
étapes), les serveurs de la face-avant et de l'IHM, les variables, les tâches, l'API, le cœur, la fenêtre, les onze suites
du format à venir, l'embarquement, Windows. 995 essais passent, un est sauté (il lui faut un écran et `openbox`), aucun
n'échoue.
Quatre essais anciens ont été retouchés en chemin, et leurs suites rejouées :
- `test_vue_web.py::test_ce_qui_ne_se_lie_pas` et `test_vue_dessinee.py::test_ce_qu_un_element_ne_montre_pas` attendaient
  qu'une vue refuse une variable globale : c'était la règle d'avant. Ils disent maintenant ce qu'une vue refuse encore, et
  ce qu'elle lie ;
- `test_ui_variables.py::test_globales_dans_les_vi` cherchait son projet « Global » par un morceau de nom, que
  `DemoGlobalesIHM` contient aussi : il le cherche par son nom exact ;
- `test_ui_projets.py::test_clic_droit_dans_l_arborescence` comptait sur une arborescence qui tenait, à 3 pixels près,
  avec 43 exemples : la limite avec la palette y descend de 100 pixels de plus.
Les écrans nouveaux ont été regardés dans les deux thèmes ; la capture `docs/globales-ihm.png` vient de son bloc de
`tests/apercu.py`, joué seul. La limite du code écrit à la main a été constatée en compilant : sur une globale liée, la
lecture, l'affectation et `get()` passent ; `+=`, `++`, `auto`, l'adresse et une référence non constante sont refusés.

**Pas vérifié** : Edge ; un vrai Windows ; MSVC ; l'exemple et les deux écrans dans la fenêtre d'Edge ou de Chrome de son
PC. La chaîne complète (`tools/verifier.sh`) n'a pas été lancée.
**Limites de cette première version.** Un nœud de code ou un fichier de `code/` qui nomme `flg::x` voit, quand la globale
est liée à l'IHM, une commande ou un indicateur du runtime (`flrt::Control<T>`, `flrt::Indicator<T>`) : il la lit et lui
affecte une valeur comme avant, mais `+=`, `++`, son adresse ou une méthode de son type ne se compilent plus
(`flg::x.get()` en rend une copie). Chaque IHM lie les siennes : une globale posée sur la face-avant d'un sous-VI n'est pas
pour autant dans la fenêtre d'un programme dont l'IHM est celle du VI principal ou une vue web.
**Choisi sans lui, et modifiable** : une globale montrée ne se supprime pas, plutôt que de perdre ses éléments en silence ;
le diagramme qui écrit une globale que la fenêtre règle est averti, non refusé.
**Laissé en l'état, et vu en passant** : une variable du VI principal à la fois sur l'IHM et partagée entre des tâches se
lit et s'écrit sous le verrou de l'IHM, sans celui que les tâches se partagent — c'était déjà le cas avant ce lot, qui ne
l'a corrigé que pour les globales.

## Après la 0.62, pas encore dans une version : la vue web, troisième étape (première partie)

La carte du 27 décembre à 1 h 17 disait : « L'étape 3 (CSS et JS édités dans Filaire, thèmes) vient ensuite ». L'utilisateur
a fusionné les variables globales le même jour à 10 h 02 (temps universel), sans rien écrire : l'étape est partie de là,
annoncée en deux parties (`docs/face-avant.md` garde l'annonce). Sur les thèmes, une carte lui a été posée — « Choisir ce
que sont les thèmes d'une vue web » — et n'avait pas de réponse à la livraison de cette première partie : son premier
choix, celui qui était conseillé, est construit — et c'est celui qu'il a pris le soir même, à 18 h 03. Fait sur une
branche à part, sans changer le numéro de version, et dans `main` depuis le 27 décembre vers 18 h 03 (temps universel) :
- dans l'onglet « Vue web », trois sous-onglets pour une vue dessinée — « Dessin », « Style » (`perso.css`), « Script »
  (`perso.js`) —, aussi au menu « Affichage » ; pour une vue écrite à la main, « Vue », « Page » et les autres textes de son
  dossier. Un texte s'écrit dans l'éditeur de code, qui colore le CSS, le JavaScript et le HTML, dit ce qui cloche et
  propose ce que la vue a : ses éléments, ses variables, les fonctions de `filaire`, les couleurs du thème. Les textes sont
  enregistrés avec la vue (Ctrl+S, et avant chaque compilation) ; un fichier changé ailleurs est relu, ou n'est pas écrasé
  sans qu'on le demande ;
- le canevas applique la feuille de style de la vue à mesure qu'on l'écrit, dans un arbre à part de la page de l'éditeur :
  aucune de ses règles n'atteint l'éditeur. Il ne charge rien d'ailleurs que du dossier de la vue et n'exécute rien : un
  bloc de HTML y est refait inerte, une déclaration qui nomme une adresse d'ailleurs n'y est pas appliquée ;
- le thème de la fenêtre du programme, dans la fiche de la vue : clair, sombre, ou comme le système (`window.theme`). Le
  canevas le montre, quel que soit le thème de l'éditeur ; la fenêtre est sombre dès son premier dessin, et suit la
  machine ; la feuille de style de la vue ajuste les couleurs de chaque thème par des variables ; une page écrite à la
  main le reçoit de `filaire.js` (`data-theme`, `filaire-theme`). Une vue claire ne change pas : son programme sert la même
  page qu'avant, à l'octet près ;
- dans le cœur : `/api/view/text`, qui lit et écrit un texte du dossier de la vue ; `theme` dans le modèle, sur la première
  balise de la page et dans `vue.json` ;
- l'aide (« Vue web ») ; le format des VI et celui de la vue n'ont pas bougé.

Vérifié : sous Linux (g++ 13.3, clang++ 18.1), le cœur — `/api/view/text`, le thème dans le modèle, dans la page et dans
`vue.json` (`tests/test_vue_dessinee.py`, 28 essais) ; sous Node, les langages d'une vue (`tests/editeur.test.mjs`, par
`tests/test_editeur.py`) ; dans Chromium, l'onglet et la fenêtre de trois programmes compilés
(`tests/test_ui_vue_style.py`, 9 essais, rejoués trois fois de suite sans échec ; `tests/test_ui_vue_dessinee.py`, 20 essais) ;
`tools/controles.sh`, sans remarque. Rejouées avec cela, 93 suites : les 75 de l'éditeur, puisque le canevas de l'onglet,
la barre de menus et l'éditeur de code changent sous elles, et 18 du cœur et du runtime — la vue (ses étapes), les
globales sur une IHM, l'IHM et la face-avant avec leurs serveurs, les graphes, le serveur web, l'application, l'API, le
cœur, la fenêtre, les trois essais node de l'éditeur, l'embarquement, et Windows sous Wine avec MinGW-w64 croisé
(`tests/test_windows.py`, 16 essais). 822 essais passent, un est sauté (il lui faut un écran et `openbox`), aucun
n'échoue.
L'essai « rien ne se charge d'ailleurs » a été éprouvé à l'envers : la même feuille hostile, donnée au canevas sans son
filtre, fait partir huit demandes ; avec lui, aucune. Il a aussi montré un défaut, corrigé : une adresse remplacée par
`about:invalid` faisait écrire deux erreurs dans la console du navigateur ; la déclaration est maintenant retirée.
Deux essais anciens ont été retouchés : `test_ui_vue_dessinee.py::test_le_decor_de_la_vue`, qui attendait le bloc de HTML
dans un cadre (`iframe`) — il est refait inerte dans le canevas —, et `::test_la_vue_dessinee_ou_ecrite_a_la_main`, pour le
réglage « Thème » et le bouton « Écrire la page ».
Les écrans nouveaux ont été regardés dans les deux thèmes de l'éditeur, croisés avec les deux thèmes de la vue. Deux
captures ont été refaites, l'onglet ayant maintenant ses sous-onglets (`docs/vue-dessinee.png`, `docs/globales-ihm.png`),
et deux s'y ajoutent, `docs/vue-style.png` et `docs/vue-theme.png` : chacune vient de son bloc de `tests/apercu.py`,
joué seul.

**Pas vérifié** : Edge ; un vrai Windows ; MSVC ; Firefox. Le canevas dans son arbre à part, les feuilles qu'il adopte et
la relecture de la feuille de l'utilisateur n'ont été vus que dans Chromium ; « Comme le système », seulement par le
réglage simulé de Chromium, pas par celui de Windows. La chaîne complète (`tools/verifier.sh`) n'a pas été lancée.
**Limites de cette première partie.** Le canevas ne joue pas la vue : `perso.js` n'y tourne pas, et ce que la feuille de
style va chercher hors du dossier de la vue — une image ou une police du réseau — ne s'y voit pas ; `vw`, `vh`, `@media`
et `rem` y mesurent l'éditeur. Pas d'« Aperçu » encore. Le thème est un mot — clair, sombre, système — : pas d'autre jeu
de couleurs que les deux palettes de l'outil, ajustées par la feuille de style.
**Choisi sans lui, et modifiable** : des sous-onglets plutôt que des onglets de fichiers ; la règle « rien ne se charge
d'ailleurs » sur le canevas, pour qu'un projet reçu d'un autre s'ouvre sans risque ; la complétion et les remarques de
l'éditeur de code, qu'il n'avait pas demandées. Les thèmes ne sont plus de cette liste : construits sur le premier choix
d'une carte alors sans réponse, il les a choisis tels quels le 27 décembre à 18 h 03.

## Après la 0.62, pas encore dans une version : la vue web, troisième étape (seconde partie)

La première partie livrée, la seconde a été faite à sa suite, comme annoncé — « Aperçu » sans compiler, « Reprendre la
page à la main », créer une variable depuis la palette, répartir les éléments, l'ordre de tabulation —, sans autre message
de l'utilisateur : ni la première partie ni la carte des thèmes n'avaient de réponse. Tout ce qu'elle a tranché l'a donc
été sans lui (`docs/face-avant.md`, décisions 57 à 70). Faite sur la même branche, sans changer le numéro de version, et
dans `main` avec la première depuis le 27 décembre vers 18 h 03 (temps universel) :
- **« Aperçu »**, un sous-onglet de plus, aussi aux menus « Affichage » et « Exécution » : la page que le programme
  servirait — ses éléments, sa feuille de style, son script —, telle qu'elle est dans l'éditeur, enregistrée ou non, jouée
  dans un cadre sans rien compiler ; pour une vue dessinée comme pour une vue écrite à la main. En face d'elle, un
  programme simulé : ses indicateurs se règlent à la main ou varient tout seuls, ses commandes montrent ce que la page a
  réglé, un journal dit ce qu'elle a demandé, ce qui lui a été refusé et ses erreurs de script ; « Finir le diagramme » et
  la commande d'arrêt de la vue montrent ce qu'elle fait à la fin. Le cadre a la taille de la fenêtre du programme ; tirer
  son coin en essaie une autre, sans changer la vue. La page a son processus à elle : un script qui y tourne sans fin ne
  fige qu'elle, le journal dit qu'elle ne répond plus, et l'éditeur n'y perd rien ;
- **« Reprendre la page à la main »**, dans la fiche de la vue et au menu « Édition » : `index.html` est écrit dans le
  dossier de la vue, une fois pour toutes, et la vue devient une vue écrite à la main. Le décor y est en HTML ordinaire ;
  chaque élément lié à une variable y est une boîte d'une ligne, à sa place (`data-filaire`), que le programme habille
  comme il dessinait la vue. Le dessin est gardé, et « Dessinée ici » y revient ;
- **« Créer une variable »**, dans la palette, au menu « Édition » et au clic droit sur le fond : une variable locale du VI
  principal, son accès posé sur le diagramme, son élément posé sur la vue ; le VI s'ouvre, modifié, sans être enregistré ;
- **« Répartir en largeur », « Répartir en hauteur »**, pour trois éléments choisis au moins ; **l'ordre de tabulation**,
  un rang par commande (`tab`), donné au clic, d'après la position, ou dans la fiche ;
- dans le cœur : `POST /api/view/preview`, qui prépare ce que le programme servirait et le sert à une autre adresse de
  la boucle locale — seize, de 127.0.0.2 à 127.0.0.17, ouvertes à la première demande, une par aperçu à tour de rôle :
  un autre site que l'éditeur pour le navigateur, donc un autre processus ; une page écrite à la main qui charge
  `filaire/js/vue.js` garde les éléments du modèle et emporte les modules de l'outil (`kit`, dans `/api/view`) ;
- l'aide (« Vue web ») ; et un défaut ancien de sa fenêtre, corrigé : les lignes d'un sujet montraient les accents graves
  au lieu de mettre le code en chasse fixe — vingt-huit lignes, dans quatre sujets. Le format des VI et celui de la vue
  n'ont pas bougé : `tab` est un réglage d'élément de plus, que le cœur laisse passer.

Vérifié : sous Linux (g++ 13.3, clang++ 18.1), le cœur — ce que l'aperçu sert, ce qu'il prend de non enregistré, la page
écrite à la main, l'aperçu qui remplace le précédent, ses adresses et ce qu'elles refusent (`tests/test_vue_apercu.py`,
5 essais) ; la page à éléments, et le programme compilé qui la sert (`tests/test_vue_reprise.py`, 3 essais) ; l'outil
fermé par sa fenêtre après un aperçu (`tests/test_app.py`, 10 essais) ; sous Node, le programme simulé, la page reprise
et la géométrie d'un dessin (`tests/editeur.test.mjs`, par `tests/test_editeur.py`) ; dans Chromium, l'onglet
(`tests/test_ui_vue_apercu.py`, 10 essais ; `tests/test_ui_vue_reprise.py`, 5 essais, dont la fenêtre d'un programme
compilé qui sert la page reprise ; `tests/test_ui_vue_dessinee.py`, 23 essais) ; sous Wine avec MinGW-w64 croisé,
l'outil de Windows, qui ouvre les adresses de l'aperçu et y sert ce que sert celui de Linux (`tests/test_windows.py`,
16 essais) ; `tools/controles.sh`, sans remarque. En tout, 94 suites ont été jouées : les 77 de l'éditeur, puisque
l'onglet, la barre de menus, la fenêtre d'aide et le serveur de l'outil changent sous elles, et 17 du cœur et du
runtime — la vue (ses étapes), les globales sur une IHM, l'IHM et la face-avant avec leurs serveurs, les graphes,
l'application, l'API, le cœur, la fenêtre, les trois essais node de l'éditeur, l'embarquement, et Windows sous Wine.
699 essais passent, un est sauté (il lui faut un écran et `openbox`), aucun n'échoue.
La passe a d'abord compté cinq échecs, compris un à un avant d'être corrigés. Quatre venaient d'essais qui attendaient
l'état d'avant, et ont été retouchés : `test_ui_vue_style.py` (deux essais : la barre de l'onglet a un sous-onglet de
plus), `test_ui_vue_dessinee.py::test_deplacer_redimensionner_choisir` (le menu du fond a deux lignes de plus),
`test_vue_dessinee.py::test_la_feuille_de_la_vue_suit_les_deux_themes` (la pastille d'un rang de tabulation prend la
police de l'éditeur, `--font`, qui n'a pas de thème). Le cinquième a montré un défaut de l'éditeur, corrigé : le journal
de l'aperçu précédent restait à l'écran jusqu'à ce que le suivant soit prêt, et l'on y lisait « La page s'est présentée
au programme. » d'une page qui n'était plus là — `test_l_ordre_de_tabulation` s'y fiait, et envoyait la touche Tab à une
page pas encore chargée. Le journal part maintenant avec sa page ; le scénario, rejoué soixante fois ensuite, n'a plus
manqué. Les suites que ces corrections touchent ont été rejouées, avec l'embarquement et les contrôles ; les autres ont
tourné sur un arbre qui ne diffère de celui qui est livré que par ce journal (`web/js/preview.js`), des essais et la
documentation. Deux autres essais anciens avaient été retouchés en écrivant le lot : `test_ui_globales_ihm.py` (la note
de la palette, qui propose maintenant de créer une variable) et `test_vue_dessinee.py` (`kit`, dans `/api/view`).
Deux essais ont été éprouvés à l'envers. Sans l'attente du fil de l'aperçu à l'arrêt (`~App`), `tests/test_app.py` voit
l'outil avorter. Servi à un autre port de 127.0.0.1, l'aperçu d'une boucle sans fin fige l'éditeur — six secondes sans
réponse — ; servi à 127.0.0.2, l'éditeur répond en un dixième de seconde. Un essai s'y est ajouté à la relecture : une
boucle dès la première ligne du script, qui fige la page avant qu'elle se soit présentée.
L'aperçu et les rangs de tabulation ont été regardés dans les deux thèmes de l'éditeur, les rangs sur une vue claire et
sur une vue sombre. Une capture s'ajoute, `docs/vue-apercu.png`, refaite sur le code livré ; quatre ont été refaites,
l'onglet ayant un sous-onglet de plus (`docs/vue-dessinee.png`, `docs/vue-style.png`, `docs/vue-theme.png`,
`docs/globales-ihm.png`) : chacune vient de son bloc de `tests/apercu.py`, joué seul.

**Pas vérifié** : Edge ; un vrai Windows ; MSVC ; Firefox. L'aperçu — un cadre dans la page de l'éditeur, servi à une
autre adresse — n'a été vu que dans Chromium, sous Linux : le processus à part de la page, et l'éditeur qui survit à une
boucle sans fin, n'ont été vus que là ; sous Windows, les seize adresses de la boucle locale ne sont ouvertes que par
Wine. Que F5, dans une vraie fenêtre, ne recharge que la page de l'aperçu n'a pas été observé : l'essai envoie la touche
à la page, pas au navigateur. L'arrêt de l'outil de Windows par sa fenêtre, après un aperçu, n'est pas essayé sous Wine,
où son éditeur n'ouvre pas de fenêtre. La chaîne complète (`tools/verifier.sh`) n'a pas été lancée.
**Limites de cette seconde partie.** L'aperçu ne joue pas le diagramme : rien n'y calcule, ses boîtes de dialogue ne s'y
ouvrent pas, et un indicateur y montre ce qu'on lui donne, ou une variation de démonstration. Un seul aperçu à la fois.
Une page reprise n'est plus récrite par Filaire et ne revient pas dans le dessin ; elle tient aux modules que le programme
emporte. « Créer une variable » ne crée ni entrée, ni sortie, ni globale. L'ordre de tabulation ne vaut que pour les
commandes et les blocs de HTML.
**Choisi sans lui, et modifiable** : tout ce que cette partie a tranché. Ce qui pèse le plus : la page de l'aperçu ne
commande rien à l'éditeur — Ctrl+S, quand elle a le clavier, n'enregistre pas la vue, et le journal le dit — ; la page
reprise garde les éléments de Filaire au lieu d'être écrite tout en HTML ; la variable créée est une locale, à câbler.

## Après la 0.62, pas encore dans une version : la vue web, plusieurs écrans

Demandé le 27 décembre à 18 h 18 (temps universel) — « on peut commencer par plusieurs ecrans dans une même fenetre et je
verrais ensujite à l'usage » —, et précisé par sa carte de 18 h 36 : « Barre et boutons que vous posez ». Ses mots et la
carte sont dans `docs/face-avant.md`, avec ce qui a été tranché sans lui (décisions 73 à 83). Fait sur une branche, sans
changer le numéro de version, et dans `main` depuis le 27 décembre vers 22 h 05 (temps universel) :
- **des écrans dans une vue** : la fenêtre du programme en montre un à la fois, le premier au départ. Un élément est sur
  un écran, ou sur tous — un titre, une barre d'écrans, un bouton « Arrêter ». Ce qui est caché vit encore : un indicateur
  garde la valeur du moment, une commande son réglage, un graphe déroulant ses points. Un écran qui s'en va relâche le
  bouton qu'on y tenait, valide la saisie en cours et rend le clavier ;
- **une barre d'écrans et un bouton d'écran**, deux éléments de plus, sous « Écrans » dans la palette (« Écrans et
  fenêtres » depuis le 30 décembre) : la barre a un onglet par écran, en ligne ou en colonne ; le bouton mène à un écran
  nommé, au suivant ou au précédent. Rien n'est posé d'office : c'est son choix ;
- **la variable de l'écran montré** (`window.screen`) : un nombre — le rang de l'écran, à partir de 0 — ou un texte — son
  nom. En commande, la fenêtre la règle à chaque changement et suit ce que le diagramme y écrit ; en indicateur, seul le
  diagramme choisit l'écran, et la barre et les boutons ne se cliquent pas tant qu'il tourne. Une valeur qui ne désigne
  aucun écran laisse la fenêtre où elle est. Une entrée qui dit l'écran se règle à la ligne de commande
  (`--ecran=mesures`) ;
- **dans l'onglet « Vue web »** : les onglets des écrans au-dessus de la fenêtre du canevas, qui dessine un écran à la
  fois avec ce qui est sur tous ; « + Écran » ; renommer, dupliquer, déplacer, supprimer un écran au clic droit de son
  onglet, dans la fiche de la vue et au menu « Édition » ; « Écran », dans la fiche d'un élément, et « Mettre sur
  l'écran », au clic droit ; l'ordre de tabulation, écran par écran. Le canevas éteint ce que la fenêtre éteindra —
  « Précédent » sur le premier écran, « Suivant » sur le dernier. « Aperçu » joue les écrans ; « Reprendre la page à la
  main » les écrit dans la page (`data-ecran`, `data-vers`) ;
- **dans la feuille de style et le script de la vue** : `:root[data-ecran-montre="mesures"]`, `filaire.afficher(nom)`,
  `filaire.ecran`, `filaire.ecrans`, l'événement `filaire-ecran`, et `data-vers` sur une balise d'un bloc de HTML ;
- **dans le cœur** : le format 3 de `vue.ihm.json` (`screens`, `screen` sur un élément, `window.screen`, les éléments
  `nav` et `goto`), pour une vue qui a des écrans ou de quoi en changer, et pour elle seule — une vue à un écran reste
  au format 2, une vue écrite à la main sans écrans au format 1, et aucune vue existante n'est récrite ; `vue.json` dit
  les écrans à la page ; l'onglet « Erreurs » dit ce qui ne va pas — une variable de l'écran absente ou qui n'est ni un
  nombre ni un texte, un bouton qui mène à un écran que la vue n'a pas, un élément rangé sur un écran inconnu. Le format
  des VI n'a pas bougé (45), et le runtime ne change pas d'une ligne pour les écrans : c'est la page qui montre et cache ;
- **un exemple**, `DemoVueEcrans` — le banc de mesure sur trois écrans, « Réglages », « Mesures », « Relevés », dont le
  diagramme ne mesure que sur « Mesures » —, et l'aide (« Vue web »).

**Un défaut du runtime, plus ancien que ce lot, trouvé par ses essais et corrigé.** Une variable montrée par une IHM
(`PanelValue`, `resources/fl_panel.h`) prenait son numéro de version avant de s'inscrire auprès du serveur du programme.
Quand elle naissait pendant que la page lisait l'état — une variable locale réglable, créée par le diagramme une fois la
fenêtre ouverte —, la page pouvait avoir déjà dépassé ce numéro : la variable ne lui arrivait alors jamais, et sa
commande restait vide dans la fenêtre. Le défaut est dans la 0.62.0 telle qu'elle a été importée. Vu une fois dans
`tests/test_vue_web.py`, puis mesuré : sur 2 500 lancements du programme de l'essai, 9 fois avant la correction, aucune
après. La variable s'inscrit maintenant d'abord, et prend sa version ensuite — deux lignes échangées. Un essai provoque
le cas (`tests/banc_ihm.cpp`, `--naissances`) : l'ancien ordre y perd 71 naissances sur 72, le nouveau aucune ; et une
faute posée dans la source, qui remet l'ancien ordre, est vue par les essais.

Vérifié : sous Linux (g++ 13.3, clang++ 18.1), le cœur — le modèle lu, vérifié, récrit, ce que `vue.json` en dit, les
erreurs et les avertissements, l'exemple compilé et son programme (`tests/test_vue_ecrans.py`, 24 essais) ; le runtime
(`tests/test_ihm_transport.py`, 106 essais : 46, puis 25 d'entre eux repris sous ASan et UBSan, et 35 fautes posées dans
la source, toutes vues) ; sous Node, la page reprise d'une vue à écrans (`tests/editeur.test.mjs`) ; dans Chromium
(`tests/test_ui_vue_ecrans.py`, 17 essais) : la fenêtre de programmes compilés — un écran à la fois, ce qui est caché vit
encore, un écran qui s'en va, la variable de l'écran en commande de texte, en commande numérique et en indicateur,
l'exemple — et l'onglet — les onglets d'écrans, ajouter, renommer, dupliquer, déplacer, supprimer, l'écran d'un élément,
la variable de l'écran, le menu « Édition », l'aide, la reprise à la main, l'aperçu, l'exemple ; sous Wine avec MinGW-w64
croisé, l'outil et le runtime de Windows, correction comprise (`tests/test_windows.py`, 16 essais).
Deux passes ont tourné sur une copie figée de l'arbre. Vingt suites du cœur et du runtime — la vue (ses étapes et ses
écrans), les globales sur une IHM, l'IHM et la face-avant avec leurs serveurs, les graphes, l'application, l'API, le
cœur, la fenêtre, les trois essais node de l'éditeur, l'embarquement, et Windows sous Wine : 404 essais passent, aucun
n'échoue. Puis les 78 suites de l'éditeur, puisque l'onglet, sa palette, sa fiche, les menus, l'aide et la liste des
exemples changent sous elles : 477 essais passent, un est sauté (il lui faut un écran et `openbox`), aucun n'échoue. En
tout, 98 suites : 881 essais passent, un est sauté, aucun n'échoue. `tools/controles.sh`, sur l'arbre livré : sans
remarque — zéro avertissement avec g++ et clang++, les branches Windows contre le faux Windows, les en-têtes, ESLint,
les essais sous Node, MinGW.
Avant ces passes, les douze suites que le lot touche avaient été jouées sur l'arbre de travail : onze sans échec, et un
essai de `tests/test_vue_web.py` en échec une fois sur une passe — le défaut du runtime dit plus haut, compris avant
d'être corrigé. Écrire les essais de l'onglet a montré quatre défauts du lot, corrigés : l'accord d'un compte dans la
fiche, la touche Entrée dans le dialogue « Renommer l'écran », la fiche des écrans d'une vue écrite à la main, et la
liste de l'éditeur de script, qui ne proposait ni `filaire.afficher` ni `filaire.ecran`.
Les écrans ont été regardés dans les deux thèmes : l'onglet dans l'éditeur clair et dans l'éditeur sombre, une vue
claire et une vue sombre sur le canevas, la fenêtre du programme de l'exemple claire et sombre. Cela a montré un écart,
corrigé : le canevas dessinait « Précédent » allumé sur le premier écran, quand la fenêtre l'éteint. Les vingt suites du
cœur ont tourné avant cette correction : l'arbre livré n'en diffère que par `web/js/designer.js` et `web/js/help.js`,
l'embarquement qui les suit, deux suites de l'éditeur (`tests/test_ui_vue_ecrans.py`, et un commentaire de
`tests/test_ui_projets.py`), le script des captures, les captures et la documentation ; l'embarquement et les essais
sous Node ont été rejoués ensuite, et les suites de l'éditeur ont tourné après elle. Une capture s'ajoute, `docs/vue-ecrans.png` ; trois ont été refaites, l'onglet
montrant « + Écran » au-dessus de sa fenêtre (`docs/vue-dessinee.png`, `docs/globales-ihm.png`, `docs/vue-theme.png`) :
chacune vient de son bloc de `tests/apercu.py`, joué seul.

**Pas vérifié** : Edge ; un vrai Windows ; MSVC ; Firefox. Les écrans — la fenêtre du programme comme l'onglet — n'ont
été vus que dans Chromium, sous Linux. Le programme de l'exemple n'a pas été exécuté sous Wine : ce que Wine a joué est
`tests/test_windows.py`, dont les vues n'ont pas d'écrans. L'essai qui provoque le défaut du runtime s'appuie sur l'ordre
dans lequel Linux passe un verrou d'un fil à l'autre, et ne se joue que là : sous Windows, la correction est compilée et
tourne, mais le cas n'y est pas provoqué. La chaîne complète (`tools/verifier.sh`) n'a pas été lancée.
**Limites.** Une seule vue : des vues au choix ne sont pas faites ; plusieurs fenêtres à la fois le sont depuis le 30
décembre (« Plusieurs fenêtres dans une IHM », plus bas).
Un élément est sur un écran ou sur tous, jamais sur deux parmi trois : il se copie. Pas d'écran dans un écran, pas de
transition. Une barre d'écrans montre tous les écrans, dans leur ordre. Cent écrans au plus. Une page écrite à la main
nomme ses écrans elle-même : renommer un écran dans la fiche ne récrit pas la page. L'outil d'avant ce lot refuse une
vue à écrans, en disant que son format est plus récent.
**Choisi sans lui, et modifiable** : les décisions 73 à 83 de `docs/face-avant.md`. Ce qui pèse le plus : un élément sur
un écran ou sur tous ; la barre et les boutons qui ne se cliquent pas tant que tourne un diagramme qui choisit seul
l'écran ; une valeur sans écran qui laisse la fenêtre où elle est ; les onglets des écrans au-dessus du canevas plutôt
que dans une liste à part.

## Après la 0.62, pas encore dans une version : des éléments de plus pour une IHM (cadrans, barres, interrupteurs)

Demandé le 28 décembre à 20 h 26 (temps universel), avec deux images — « Je me disait qu'il serait bien également
d'enrichir nos IHM avec des dials, des barre graphes, des tab ou l'on a des onglets du contenus, un tableurs, des tree,
differents types de switch etc... ». Son message, bien plus large, est en entier dans `docs/face-avant.md`, avec les six
lots qui lui ont été annoncés à 20 h 34 et ce qui a été tranché sans lui (décisions 84 à 98). Ceci est le premier de ces
lots : ce que montre son image. Le deuxième, ranger, et le troisième, l'apparence et l'état, ont leur section après
celle-ci ; les trois autres — les onglets à contenu et les panneaux, la barre de menus, le tableur et l'arbre — sont dans
`docs/feuille-de-route.md` (lot 5). Fait sur une branche, sans changer le numéro de version, et dans `main` depuis le
28 décembre à 23 h 11 (temps universel) : il l'a fusionné douze minutes après l'ouverture de la pull request, sans rien
écrire :
- **huit formes de plus**, pour la face-avant d'un VI comme pour une vue web. Pour l'indicateur d'un nombre : un
  **cadran** à aiguille — un arc de 240°, ouvert vers le bas, sa valeur et son unité au centre —, un **réservoir**, un
  **thermomètre**, un **grand afficheur** — la valeur en grands chiffres, son unité à côté. Pour sa commande : un
  **bouton rotatif**, qui se tourne en le tirant autour de son centre, d'un clic sur son échelle, ou au clavier — les
  flèches d'un pas, Page précédente et Page suivante de dix, Début et Fin aux bornes. Pour la commande d'un booléen : un
  **interrupteur à bascule**, un **interrupteur à levier**, et un **bouton lumineux**, qui a les actions mécaniques d'un
  bouton et un témoin allumé quand la valeur est vraie. Elles se choisissent où les autres se choisissent : « Forme »
  dans la fiche, le clic droit, la palette d'une vue ;
- **des réglages de plus pour ce qui existait** : une barre et une glissière se dressent (« Sens : debout ») ; une barre
  se gradue, prend un repère et des zones de couleur ; un voyant est rond ou carré, et de la couleur qu'on veut ;
- **l'échelle** d'un cadran, d'un bouton rotatif, d'une barre, d'un réservoir, d'un thermomètre : ses bornes (0 et 100
  d'office), ses graduations — leur nombre choisi pour qu'elles tombent rond, et entières pour un entier tant que
  l'échelle s'y prête, les deux bouts toujours écrits, de petits traits entre les grands ; « Divisions » en impose un
  autre —, la valeur en chiffres, un **repère** — un trait en
  travers de l'échelle, pour un seuil ou une consigne — et des **zones de couleur** : chacune commence à sa valeur et va
  jusqu'à la suivante. Un cadran et un bouton rotatif en colorent leur arc ; une barre, un réservoir, un thermomètre
  prennent la couleur de la zone où est la valeur ;
- **la couleur** d'un élément (« Couleur », dans sa fiche) : verte, rouge, orange ou bleue — celles des voyants, que
  chaque thème teint à sa façon — ou écrite, « #c00000 », la même dans les deux thèmes. Sans elle, rien ne change à ce
  qui existait ;
- **une table des éléments**, `resources/ihm.elements.json` : chaque forme et chaque décor, son nom, ses réglages, ce que
  chacun vaut d'office, sa taille, les formes qui conviennent à chaque sorte de type, le format où elle est arrivée, et
  la forme qui la remplace là où on ne sait pas encore la dessiner (« fallback »). Le cœur la lit — il n'a plus de liste
  des formes écrite en C++ — et la sert à l'éditeur (`GET /api/elements`), dont les deux fiches y lisent les réglages
  d'une forme. Ce que l'éditeur écrit encore à la main pour dessiner — la page d'un programme ne demande rien à l'outil —
  est tenu d'accord avec elle par un essai. C'est par elle que les trois IHM auront les mêmes éléments : la fenêtre de
  bureau et les nœuds de propriétés, faits à part, la liront ;
- **dans le cœur** : le format 4 de `vue.ihm.json`, pour une vue qui se sert d'une forme nouvelle, et pour elle seule —
  une barre debout, un voyant carré ne le montent pas, et aucune vue existante n'est récrite. Le format des VI n'a pas
  bougé (45) : la forme d'un élément de face-avant est un mot que le cœur garde sans le lire. Le runtime ne change pas
  d'une ligne : c'est la page qui dessine. Elle charge un module de plus, `scale.js`, que le programme emporte ;
- **un exemple**, `DemoTableauDeBord`, à l'image de la sienne — un moteur simulé : son régime sur un cadran dont la fin
  de l'arc est rouge, sa vitesse et sa température en grands chiffres, une barre à seuil, un réservoir, un bouton rotatif
  pour la consigne, un bouton lumineux, un interrupteur à bascule, un voyant carré, dans une fenêtre sombre ; la
  face-avant de son VI montre les mêmes variables autrement, avec un thermomètre et un interrupteur à levier —, et l'aide
  (« Face-avant », « Vue web »).

Vérifié : sous Linux (g++ 13.3, clang++ 18.1), le cœur — la table lue et servie, ce qu'elle dit comparé à ce que
l'éditeur dessine, le format 4 écrit pour une forme nouvelle et lui seul, une forme qui ne convient pas à sa variable,
les formes nouvelles gardées sur une face-avant, l'exemple vérifié, compilé et exécuté (`tests/test_elements.py`,
8 essais) ; sous Node, le calcul des échelles (`tests/editeur.test.mjs` : les bornes, les divisions de onze échelles
et de vingt-trois échelles d'entiers,
les graduations écrites, les zones, l'angle d'une aiguille, le point désigné autour d'un centre) ; dans Chromium
(`tests/test_ui_elements.py`, 7 essais) : la fenêtre de programmes compilés — chaque forme à échelle à sa valeur, le
bouton rotatif à la souris et au clavier, les interrupteurs et le bouton lumineux avec leurs actions mécaniques,
l'exemple, de la consigne tournée à la surchauffe — et l'éditeur — la palette et la fiche d'un élément gradué dans
l'onglet « Vue web », les formes nouvelles sur une face-avant, l'aide ; sous Wine avec MinGW-w64 croisé, l'outil de
Windows, qui lit la table embarquée pour reconnaître les éléments d'une vue dessinée et génère les fichiers de celui de
Linux à l'octet près (`tests/test_windows.py`, 16 essais ; aucune de ses vues n'a de forme nouvelle).
Deux passes ont tourné sur une copie figée de l'arbre. Vingt suites du cœur — la table des éléments, la vue (dessinée,
ses écrans, sa page écrite à la main, son aperçu, sa reprise), les globales sur une IHM, l'IHM et la face-avant avec
leurs serveurs, les graphes, les trois essais node de l'éditeur, les sources, l'API, l'application, le cœur, la
fenêtre, l'embarquement, et Windows sous Wine : 273 essais passent, aucun n'échoue. À leur premier passage, deux
d'entre elles avaient échoué sur des listes que le lot devait avancer et qu'il avait oubliées — trois essais de
`tests/test_api.py` écrivent la liste des exemples en entier, un de `tests/test_vue_apercu.py` celle des modules de la
page — : les listes avancées, les deux suites ont été rejouées, 45 et 5 essais. Puis les 79 suites de l'éditeur,
puisque la palette, les fiches, l'aide et la liste des exemples changent sous elles : 484 essais passent, un est sauté
(il lui faut un écran et `openbox`), aucun n'échoue. En tout, 99 suites : 757 essais passent, un est sauté, aucun
n'échoue.
Pendant que ces passes tournaient, le code du lot a été relu contre sa documentation. Trois retouches en sont sorties,
faites hors de la copie figée. Un texte dont la couleur est un nom — ce que la table permet, et que la fiche n'écrit pas
encore : elle n'écrit qu'un code — gardait sa couleur sur le canevas et dans la fenêtre, et la perdait dans une page
reprise à la main (`web/js/viewpage.js`). L'échelle d'un entier pouvait se graduer en demis — de 0 à 3 : 0, 0.5, 1… —
(`web/js/scale.js`, `divisionsOf`). Et l'action mécanique d'office que dit la table n'était tenue par aucun essai
(`tests/test_elements.py`). L'arbre livré ne diffère de la copie figée que par ces trois fichiers, les contrôles qui
les accompagnent dans `tests/editeur.test.mjs`, un commentaire de `web/style.css`, l'embarquement qui les suit et la
documentation. Sur lui ont été rejoués, après elles : les essais sous Node, ESLint, et dix suites — l'embarquement, la
table, la page reprise (`tests/test_embedded.py`, `tests/test_elements.py`, `tests/test_vue_reprise.py`) et les sept
de l'éditeur qui lisent les éléments, leurs échelles ou la page reprise (`test_ui_elements.py`, `test_ui_face_avant.py`,
`test_ui_vue_dessinee.py`, `test_ui_vue_apercu.py`, `test_ui_vue_ecrans.py`, `test_ui_vue_reprise.py`,
`test_ui_vue_style.py`) : 96 essais passent, aucun n'échoue. Des échelles d'entiers ont été regardées à l'écran. Les
seize autres suites du cœur et les soixante-douze autres de l'éditeur n'ont pas été rejouées après ces retouches.
`tools/controles.sh`, sur l'arbre livré : sans remarque — zéro avertissement avec g++ et clang++, les branches Windows
contre le faux Windows, les en-têtes, ESLint, les essais sous Node, MinGW.
Les éléments ont été regardés dans les deux thèmes — chacun dans sa boîte, hors de l'éditeur, puis la palette, le canevas
et les fiches dans l'éditeur clair et dans l'éditeur sombre, et la fenêtre de l'exemple, sombre. L'exemple a aussi été
regardé dans « Aperçu », puis sa page reprise à la main (« Reprendre la page à la main ») : les mêmes éléments, aux
mêmes places, et ils suivent leurs variables — à la main, aucune suite ne le rejoue pour une forme nouvelle. Deux
captures s'ajoutent, `docs/tableau-de-bord.png` et `docs/elements.png` : chacune vient de son bloc de `tests/apercu.py`,
joué seul.

**Pas vérifié** : Edge ; un vrai Windows ; MSVC ; Firefox. Les éléments nouveaux n'ont été vus que dans Chromium, sous
Linux ; le programme de l'exemple n'a pas été exécuté sous Wine. Le bouton rotatif n'a été tourné qu'à la souris et au
clavier : pas au doigt, sur un écran tactile. Les suites du runtime (`tests/test_ihm_transport.py`,
`tests/test_panel_transport.py`) n'ont pas été rejouées : le runtime ne change pas. La chaîne complète
(`tools/verifier.sh`) n'a pas été lancée.
**Limites.** Un cadran a une aiguille, et son arc ne se règle pas : 240°, ouvert vers le bas. Un cadran montre, un
bouton rotatif règle : on ne tire pas l'aiguille d'un cadran. Une échelle est linéaire. L'échelle d'un entier qui ne se
partage pas en parts entières — de 0 à 23 — garde quatre divisions, et des graduations à décimales (5.75) :
« Divisions » la règle. La fiche d'un texte n'écrit sa couleur qu'en code : un nom se lit, il ne s'y choisit pas. Une
barre, un réservoir, un thermomètre prennent d'un coup la couleur de la zone où est la valeur : ils ne montrent pas de
tranches. Un nombre s'écrit avec un point — 13.8, quand son image écrit 13,8. Un réservoir et un thermomètre sont
toujours debout. Le reste de l'apparence — police, bordure, fond, grisé, invisible — est le lot 3 : ici, un élément n'a
que sa couleur. La fenêtre de bureau, faite à part, dessine ces formes depuis le 29 décembre (plus bas). L'outil d'avant
ce lot refuse une vue qui a un cadran, en disant que son format est plus récent ; sur une face-avant, il garde une forme
nouvelle telle qu'elle est écrite, et dessine à sa place la forme d'office du type — un afficheur pour un cadran, un
champ pour un bouton rotatif, un bouton pour un interrupteur à bascule.
**Choisi sans lui, et modifiable** : tout le lot — il n'a répondu ni au découpage ni à la carte qui demandait par quoi
commencer, retirée pour ne pas l'attendre. Les décisions 84 à 98 de `docs/face-avant.md` ; ce qui pèse le plus : l'ordre
des lots ; les formes retenues et leur dessin, d'après son image ; le point des nombres ; une barre qui change de
couleur d'un coup à son seuil ; une barre d'avant qui reste sans graduations tant qu'on ne les demande pas.

## Après la 0.62, pas encore dans une version : ranger les éléments d'une IHM

La fin de sa demande du 28 décembre à 20 h 26 (temps universel) — « Il faudrait également avoir différentes action pour
ranger les items sur les vues de l'IHM comme un aligner en X une selection d'item etc... » —, et le deuxième des six
lots qui lui ont été annoncés. Le lot lui a été dit à 23 h 13, sitôt le premier fusionné, avec deux choix à corriger ;
il n'y a pas répondu avant la livraison (`docs/face-avant.md`, où son message et l'annonce sont en entier, et les
décisions 137 à 146). Fait dans la nuit du 28 au 29 décembre, sans changer le numéro de version, et dans `main` depuis
le 29 à 11 h 05 (temps universel) :
- **six repères pour aligner**, où une vue web en avait quatre : les bords gauche, droit, haut et bas de ce qui entoure
  les éléments choisis, et ses deux axes — « Centrer en X » les range l'un sous l'autre, leurs centres sur une même
  verticale ; « Centrer en Y », côte à côte ;
- **« Même largeur », « Même hauteur »** : la plus grande des tailles choisies — LabVIEW offre aussi la plus petite,
  et une taille écrite ; ce lot n'a que la plus grande. La hauteur, pour ceux-là seuls dont elle se règle — un graphe,
  un cadran, un réservoir, une liste, un cadre —, un champ ou un bouton gardant la leur ;
- **un élément seul se centre dans la fenêtre** : celle de la vue web ; sur une face-avant, la zone que montre la fenêtre
  du programme, quand cette face-avant est son IHM — sinon elle n'a pas de fenêtre, et un élément seul n'a rien à quoi
  se ranger ;
- **la face-avant d'un VI range ses éléments**, ce qu'elle ne savait pas faire : aligner, répartir, donner la même
  taille, en mode « Modifier ». Elle y gagne le **cadre de sélection** tracé sur le fond de la feuille — avec Maj, il
  ajoute au choix ; un simple clic sur le fond ne choisit plus rien —, et le clic droit sur un élément le choisit.
  Ranger y fixe la place de tous les éléments que la feuille rangeait d'office, choisis ou non : sans cela ses colonnes
  se refaisaient autour des éléments rangés, et ce qu'on n'avait pas choisi bougeait (vu en l'essayant : un indicateur
  sautait de 210 pixels). « Tout remettre en place », au clic droit sur la feuille, les rend à leurs colonnes ;
- **ce qu'on a rangé le reste quand on le déplace** : à la souris, l'élément qu'on tire vient sur la grille, et les
  autres le suivent du même pas ; aux flèches, sur une face-avant, c'est le coin de ce qui est choisi qui y vient.
  Jusqu'ici un déplacement ramenait chaque élément à la grille de son côté : sans effet tant que tous y étaient, cela
  défaisait de quelques pixels un centrage, ou une répartition, que la vue web avait depuis le 27 décembre. Vu en
  relisant le lot, après sa première passe d'essais, et changé des deux côtés (`stepOnGrid`, `web/js/viewgeom.js`) ;
- **aux quatre mêmes endroits des deux côtés, sous les mêmes noms** : « Aligner… » dans la barre, « Aligner » au clic
  droit, les boutons « Ranger » de la fiche de plusieurs éléments, et « Aligner », « Répartir », « Même taille » au menu
  « Édition » — qui, sur une face-avant en « Modifier », sait aussi tout sélectionner et supprimer la sélection. Une
  ligne est grisée quand elle n'aurait rien à faire ; un geste qui ne change rien n'ajoute pas de pas à « Annuler » ;
- **un seul calcul** (`web/js/viewgeom.js` : `aligned`, `sized`, `spread`) et une seule liste des lignes de menu
  (`arrangeGroups`), pour l'éditeur d'une vue et pour la face-avant ;
- **le modèle ne change pas** : des `x`, `y`, `w`, `h`, que l'outil d'avant lit. Ni le cœur (`src/`), ni le runtime
  (`resources/`), ni le format des VI, ni celui d'une vue ne bougent ; pas d'exemple ni de suite de plus : 46 exemples,
  188 suites. L'aide (« Face-avant », « Vue web ») et le mode d'emploi (`README.md`, « Ranger les éléments ») le
  disent.

**Vérifié** (dans la nuit du 28 au 29 décembre, sous Linux, Chromium) : chaque geste a d'abord été joué à la main dans
l'éditeur, par des scripts jetables, sans erreur dans la console de la page — sur une face-avant : le cadre de
sélection, Maj, le clic sur le fond ; « Aligner… » et ses dix lignes ; aligner à droite, centrer, annuler et rétablir
d'un coup ; les boutons de la fiche ; le clic droit qui choisit ; répartir ; le menu « Édition » ; la même hauteur sur
un bouton rotatif, un cadran et un réservoir, la même largeur sur tous ; un bouton centré dans une zone de 540 × 420
posée à 20, 10 (il vient à 230, 203) ; dans une vue : un élément centré dans une fenêtre de 640 × 480 (à 260, 223),
deux annulations qui rendent l'onglet non modifié, centrer, même largeur, même hauteur sur des cadres, le modèle
enregistré. Les deux éditeurs ont été regardés dans le thème clair et dans le thème sombre.
Deux passes ont tourné sur une copie figée de l'arbre, chacune de seize suites : les essais sous Node
(`tests/test_editeur.py`) et les quinze suites de l'éditeur qui dessinent une face-avant, une vue ou leurs menus
(`test_ui_face_avant.py`, `test_ui_vue_dessinee.py`, `test_ui_vue_apercu.py`, `test_ui_vue_ecrans.py`,
`test_ui_vue_style.py`, `test_ui_vue_reprise.py`, `test_ui_vue_web.py`, `test_ui_interface.py`, `test_ui_structures.py`,
`test_ui_elements.py`, `test_ui_graphes.py`, `test_ui_globales_ihm.py`, `test_ui_chemins.py`, `test_ui_ihm.py`,
`test_ui.py`) — 189 essais.
La première, sur l'arbre de 23 h 37 : 185 essais passent, un est sauté (il lui faut un écran et `openbox`), trois
échouent. Deux écrivaient en entier le menu d'un élément seul et les entrées actives du menu « Édition », que le lot
change : ils ont été avancés. Le troisième, dans l'aperçu d'une vue, n'était pas un défaut de l'éditeur : une touche F5
de l'essai qui ne rendait pas la main, la page pourtant rechargée — rejoué en boucle jusqu'à le faire revenir, compris,
et corrigé dans l'essai (« Ce que le travail a appris », plus bas). Qu'il ait existé avant le lot n'est pas établi :
l'ancien geste, rejoué 150 fois sur `main`, n'y a pas échoué, et deux échecs en 229 lancements avec le lot contre aucun
en 150 sans lui ne tranchent pas. La page de l'aperçu ne charge aucun des modules que le lot change ; de la feuille de
style qu'elle partage avec l'éditeur, le lot n'ajoute que cinq lignes, pour la fiche et le cadre de sélection.
Le lot a été relu pendant ce temps, et un défaut en est sorti : déplacer ensemble des éléments qu'on venait de centrer
ramenait chacun à la grille, et défaisait le centrage de quelques pixels. Corrigé des deux côtés, avec ses contrôles
sous Node et dans les deux essais du lot — joués aussi sur le code d'avant la correction, où ils échouent là.
La seconde passe, sur l'arbre de 0 h 21, après cette correction : 187 essais passent, un est sauté, un échoue —
`test_graphe_deroulant`, qui lisait le nombre de points d'un graphe à deux traces une image trop tôt (49 au lieu de
60). Pour savoir si le lot y était pour quelque chose, l'instant où « Terminé » s'écrit et celui du dernier dessin du
graphe ont été mesurés seize fois sur l'arbre du lot et seize fois sur `main` : la même fenêtre des deux côtés, de 1,5
à 17 millisecondes, et la même lecture trop prompte (une fois sur seize avec le lot, deux fois sans lui). L'essai
attend maintenant ce qu'il lit, à quatre endroits : rejoué trente fois sans échec, là où il échouait trois fois sur
vingt-deux, puis sa suite en entier, 12 essais.
L'arbre livré ne diffère de la seconde copie figée que par cet essai, l'embarquement et la documentation. Sur lui :
`tests/test_embedded.py` et `tests/test_editeur.py` (5 essais) ; les deux essais du lot rejoués sur les ressources
embarquées (`FILAIRE_DEV=0`) ; `tools/controles.sh`, sans remarque — zéro avertissement avec g++ et clang++, les
branches Windows contre le faux Windows, les en-têtes, ESLint, les essais sous Node, MinGW.

**Pas vérifié** : Edge ; un vrai Windows ; Firefox. Ranger n'a été vu que dans Chromium, sous Linux, à la souris : pas
au doigt, sur un écran tactile. Les 64 autres suites de l'éditeur et celles du cœur n'ont pas été rejouées : le lot ne
touche ni au cœur, ni au runtime, ni aux exemples. La chaîne complète (`tools/verifier.sh`) n'a pas été lancée.
**Limites.** « Même largeur » et « Même hauteur » prennent la plus grande des tailles choisies : ni la plus petite, ni
une taille écrite, que LabVIEW propose aussi. Plusieurs éléments s'alignent entre eux : ils ne se centrent pas ensemble
dans la fenêtre, et ne s'alignent pas sur un de ses bords. Une place rangée est au pixel, pas à la grille de 10 : après
« Centrer en X », un élément peut être à 65 ; déplacé seul, il revient sur la grille, et déplacé avec les autres il
garde son écart. Sur une face-avant, ranger fixe la place de tous les éléments, et un élément seul ne se centre que si
la face-avant est l'IHM du programme. Pas de raccourci au clavier pour ranger. Après un bouton « Ranger » de la fiche, le
clavier est dans la fiche : Échap et les flèches ne vont à la feuille qu'après un clic sur elle — c'était déjà ainsi
pour tout bouton d'une fiche. L'ordre de tabulation, qu'une vue web règle, n'existe pas sur une face-avant : ce n'est
pas de ce lot. La fenêtre de bureau, faite à part, lit les mêmes places : il n'y a rien à y faire pour ce lot.
**Choisi sans lui, et modifiable** : les décisions 137 à 146 de `docs/face-avant.md`. Les deux qui lui ont été dites à
23 h 13 : « Même largeur » prend la plus grande ; un élément seul se centre dans la fenêtre. Et celles qu'il n'a pas
vues : la hauteur ne s'égalise que là où elle se règle ; ranger sur une face-avant fixe toutes les places ; le clic
droit choisit l'élément ; une place rangée est au pixel, et un groupe qu'on déplace suit d'un seul pas l'élément
qu'on tire — ce qui change un geste d'avant le lot.

## Après la 0.62, pas encore dans une version : la structure d'événements

Demandé le 28 décembre à 20 h 26 (temps universel), dans le message qui demande d'enrichir les IHM — « Il serait bien
également de pouvoir associer une fonction de callback (un VI) au déclenchement d'un action sur le controle et / ou
récupérer les events dans une boucle event à la façon d'un labview (à étudier). » L'étude lui a été remise le soir même,
avec une carte — « Choisir comment le diagramme reçoit les événements de l'IHM » — ; il y a choisi, à 20 h 45 : « Les
deux, la structure d'abord ». `docs/face-avant.md` garde ses mots, la carte et ce qui a été tranché
(décisions 115 à 136). Ceci est la structure : le lot 4.1 de `docs/feuille-de-route.md`. Fait sans changer le numéro de
version, et dans `main` depuis le 29 décembre à 11 h 24 (temps universel) :
- **une structure de plus**, la structure d'événements : d'un à 64 cadres, chacun traitant un ou plusieurs événements.
  Elle attend, exécute le cadre de l'événement arrivé, une fois, et le diagramme continue ; dans une boucle While, un
  événement par tour, et le programme ne consomme rien en attendant ;
- **trois événements** : la valeur d'une commande a changé — une entrée du VI, une variable locale, une variable globale
  que l'IHM donne à régler — ; la fenêtre se ferme ; le délai câblé sur la structure est écoulé. Seuls les gestes de
  l'utilisateur en font : ni ce que le diagramme écrit, ni les valeurs de départ ;
- **dans chaque cadre**, quatre bornes — le nom de la commande réglée, sa valeur, celle qu'elle avait avant le geste,
  l'instant du geste — et, par événement, « Le dernier changement seulement », pour une glissière que l'on fait courir ;
- **dans le runtime**, une file par structure (`panel_events.h`, `fl_events.h`) : le programme fabrique l'événement là
  où la fenêtre écrit une valeur. Aucune page n'a changé : la face-avant d'un VI exécuté seul, la fenêtre du programme
  et une vue web, dessinée ou écrite à la main, font leurs événements sans une ligne de plus. Un bouton armé reste
  enfoncé le temps du cadre qui traite son événement ;
- **dans le cœur** : le nœud `event` ; le format 46 des VI, pour le VI qui a une structure et pour lui seul ; ce que
  l'analyse refuse et signale ; le C++ généré — une file déclarée à côté de la fonction du VI, inscrite avant `main`, et
  un `switch` par structure. Le code généré pour les programmes sans structure n'a pas bougé d'un octet ;
- **dans l'éditeur** : la structure parmi les autres, sa légende et ses flèches, les événements d'un cadre cochés dans
  sa fiche ou choisis par un menu, les bornes et leur type, une variable écoutée comptée parmi ses accès ; le sujet
  « Structure d'événements » de l'aide, le cinquante et unième ;
- **un exemple**, `DemoEvenements` : un compteur dont le diagramme ne relit pas ses commandes — « Ajouter », une
  glissière pour le pas, « Remettre à zéro », « Quitter », et un voyant « veille » que le délai écoulé fait clignoter.

Vérifié : sous Linux (g++ 13.3, clang++ 18.1), le runtime, par un banc fait comme le code généré d'un VI, les essais
jouant la page (`tests/test_evenements_transport.py`, 44 essais) — une valeur réglée par la page fait un événement, pas
ce que le diagramme écrit lui-même, ni une valeur refusée, ni un indicateur ; l'ordre gardé, rien de perdu ; l'instant
du geste ; un bouton armé qui retombe à la fin de son cadre, ou dès qu'il y est lu, un bouton tenu qui attend d'être
relâché ; « le dernier changement seulement » ; une file pleine ; deux structures, chacune son exemplaire ; la fenêtre
fermée, avec et sans commande d'arrêt ; le délai ; un programme sans fenêtre ; une tâche priée de s'arrêter ; les gestes
venus de la face-avant de l'éditeur ; vingt fautes posées dans les sources, que ces essais voient toutes ; le tout sous
ASan et UBSan — ; le cœur (`tests/test_evenements.py`, 14 essais) — le modèle et le format 46, ce que l'analyse refuse
et signale, le code généré, puis des programmes compilés et exécutés : les gestes sur la face-avant d'un VI exécuté
seul, dans la fenêtre du programme et dans une vue web, un programme sans fenêtre, chaque type de commande, une globale
écoutée dans un sous-VI, une variable locale posée en commande, le délai et les tunnels, l'exemple — ; dans Chromium,
l'éditeur (`tests/test_ui_evenements.py`, 9 essais) — l'exemple ouvert puis exécuté depuis sa face-avant, une structure
posée et ses événements cochés, un événement qui change de cadre, le choix par un menu, les bornes d'un cadre et leur
type, une variable écoutée qui tient au VI, un cadre qui écoute ce qui n'est plus une commande, le copier-coller, une
structure qui ne devient pas un sous-VI — ; sous Wine avec MinGW-w64 croisé, le programme de l'exemple compilé pour
Windows : ses gestes, « Quitter », la fenêtre fermée pendant l'attente, et le même en programme de console
(`tests/test_windows.py`, un essai de plus : 17).
Deux passes ont tourné sur l'arbre lui-même, tenu immobile, une fois `main` repris avec les cadrans de la pull
request 13 (4354a02) et les ressources ré-embarquées. D'abord 39 suites du cœur, du runtime et de Windows — les
événements, l'IHM et la face-avant avec leurs serveurs, leurs deux transports, la fenêtre, les globales sur une IHM, la
vue (dessinée, ses écrans, sa page écrite à la main, son aperçu, sa reprise), la table des éléments, les graphes, la
console, les structures, les variables, la spécialisation, les VI génériques, les formes variadiques, le cœur,
l'application, l'API, les sources, l'éditeur sous Node, l'embarquement, Windows sous Wine, et les onze autres suites qui
écrivent un VI « au format à venir » : 721 essais passent, aucun n'est sauté, aucun n'échoue. Puis les 80 suites de
l'éditeur, puisque la liste des exemples, l'aide et les structures changent sous elles. À leur premier passage, deux
d'entre elles ont échoué sur un compte que le lot devait avancer et qu'il avait oublié : `tests/test_ui_globales_ihm.py`
et `tests/test_ui_heritage.py` comptent les sujets de l'aide, 51 avec « Structure d'événements »
(`tests/test_ui_face_avant.py`, qui les compte aussi, avait été avancé). Le compte avancé dans ces deux essais, les deux
suites ont été rejouées : 12 essais passent, aucun n'échoue. Les 80 suites de l'éditeur, avec ce second passage : 494
essais passent, aucun n'est sauté, aucun n'échoue. En tout, 119 suites : 1 215 essais passent, aucun n'est sauté, aucun
n'échoue. Rien d'autre n'a été retouché après les passes : la capture de l'exemple a été reprise entre les deux, et la
documentation posée après.
`tools/controles.sh`, sur l'arbre réuni, avant les passes : sans remarque — zéro avertissement avec g++ et clang++, les
branches Windows contre le faux Windows, les en-têtes, ESLint, les essais sous Node, MinGW. Rien de ce qu'il lit n'a
changé depuis.
Le code des autres programmes n'a pas bougé : pour les 46 exemples de `main` (4354a02, après les cadrans de la pull
request 13), générés par l'outil de `main` et par celui du lot, tels que le projet les dit puis avec `--sans-ihm`, 1 727
fichiers comparés ; seuls diffèrent des fichiers du runtime que le programme emporte — `fl_panel.h`, `panel_transport.h`
et `.cpp`, changés, et `panel_events.h`, nouveau —, dans les six programmes à fenêtre et dans les trois qui gardent le
transport sans elle ; aucun fichier généré d'après un diagramme n'a changé d'un octet.
La structure, sa fiche, ses menus et son sujet d'aide ont été regardés dans les deux thèmes, et la fenêtre de l'exemple.
Mesuré sur la machine des essais : 0,6 ms en médiane d'un réglage de la page jusqu'au cadre qui le traite. Une capture
s'ajoute, `docs/evenements.png` : elle vient de son bloc de `tests/apercu.py`, joué seul.
Le 29 décembre, `main` a été repris une seconde fois, avec « Ranger les éléments » de la pull request 14 (d961b99),
fusionnée avant celle-ci. Les deux lots se rencontraient dans trois documents (`README.md`, `docs/etat.md`,
`docs/face-avant.md`), réunis à la main en gardant les deux côtés, et dans le fichier embarqué, refait ; git a réuni
seul `web/js/face.js`, `web/js/help.js`, `tests/test_ui_face_avant.py`, `docs/architecture.md` et
`docs/feuille-de-route.md`. Sur l'arbre réuni, l'outil recompilé et les ressources ré-embarquées : ESLint, sans
remarque, et onze suites, celles que cette réunion touche — l'embarquement, l'éditeur sous Node, l'API, et dans Chromium
la face-avant, la structure d'événements, les globales sur une IHM, l'héritage, la vue dessinée, son aperçu, les graphes
et les projets : 139 essais passent, aucun n'est sauté, aucun n'échoue. Ni `tools/controles.sh` ni les autres suites
n'ont été rejoués après cette seconde réunion : elle ne change rien au cœur ni au runtime.

**Pas vérifié** : Edge ; un vrai Windows ; MSVC ; Firefox. La structure, sa fiche et la fenêtre de l'exemple n'ont été
vues que dans Chromium, sous Linux ; sous Wine, le programme de l'exemple a tourné sans navigateur, l'essai jouant sa
page par ses requêtes. La fenêtre de bureau (SDL), faite à part : ses trois appels n'étaient pas posés, et rien n'y
avait tourné — ils l'ont été le 29 décembre, quand elle a repris `main` (« la fenêtre de bureau d'une vue dessinée »,
plus bas). Les 72 suites que ni le lot ni la réunion avec `main` ne touchent n'ont pas été rejouées. La chaîne complète
(`tools/verifier.sh`) n'a pas été lancée.
**Limites.** Trois événements à ce lot ; la suite de sa demande est venue après (plus bas) : le nœud « Propriétés », les
VI de rappel, ce qu'on fait d'un élément (clic, touche, focus) ; les nœuds de méthodes sont à faire. Fermer la fenêtre
ne se refuse pas : pas d'événement « filtre ». Pas de structure d'événements dans un VI générique, ni dans un VI à forme
variadique. Une commande écoutée qui n'est sur aucune IHM du programme — une entrée d'un VI appelé comme un sous-VI, une
variable locale que la fenêtre ne montre pas — ne fait jamais d'événement, et l'outil ne le signale pas. Une file garde
4 096 événements, et efface le plus ancien au-delà, sans le dire au diagramme. La valeur et la valeur d'avant ne se
lisent que dans un cadre dont les commandes ont toutes le même type. Sur une variable globale, un bouton commute au lieu
de s'armer : son événement vient à chaque clic, la valeur tantôt vraie, tantôt fausse. Un VI appelé de deux tâches à la
fois n'a qu'une file pour sa structure : chaque événement va à l'un des deux appels. La fenêtre de bureau (SDL), faite à
part, annonce ses gestes depuis le 29 décembre, ses trois appels posés quand elle a repris `main`, la seconde des deux.
L'outil d'avant ce lot dit trop récent un VI qui a une structure d'événements, plutôt que de l'ouvrir sans elle.
**Choisi sans lui, et modifiable** : il a choisi les deux façons de recevoir les événements, et leur ordre ; tout le
reste est proposé par l'étude, qu'il n'a pas commentée — il a répondu à la carte quarante-six secondes après elle —, ou
tranché en faisant le lot : les décisions 117 à 136 de `docs/face-avant.md`. Ce qui pèse le plus : la structure faite
avant le nœud « Propriétés » ; trois événements pour commencer ; seuls les gestes font un événement, pas ce que le
diagramme écrit ; la fermeture ne se refuse pas ; un bouton armé retombe à la fin de son cadre, et non dès son événement
pris, comme le disait l'étude ; un tunnel de sortie prend la valeur d'office de son type dans un cadre qui ne le câble
pas ; sans fenêtre, « fenêtre fermée » arrive une fois.

## Après la 0.62, pas encore dans une version : la fenêtre de bureau d'une vue dessinée

Demandé le 27 décembre à 18 h 18 (temps universel) — « mes attentes sont de pouvoir faire une IHM aussi simplement et
efficacement que l'IHM web mais sans dépendre d'un webviewer et avoir une vraie application de bureau et oui j'accepte les
bibliothéques tierce » —, essayé le soir même hors du dépôt, et décidé par sa carte du 28 décembre à 17 h 59 : « Oui, faire
le lot ». Ses mots, la carte, ce qui lui a été annoncé à 18 h 06 et ce qui a été tranché sans lui sont dans
`docs/face-avant.md` (décisions 99 à 114). Fait sans changer le numéro de version, et dans `main` depuis le 29 décembre
à 12 h 33 (temps universel) :
- **un réglage de la vue dessinée** : « Fenêtre : du navigateur, ou de bureau », dans la fiche de la vue (`window.kind`). En
  « de bureau », le programme crée sa fenêtre et y dessine la vue lui-même, avec SDL3 et Dear ImGui : ni navigateur, ni
  page, ni serveur local. Le designer, le modèle, les variables et le diagramme ne changent pas ; ni le format du modèle, ni
  celui des VI (45) ne montent ;
- **ce que le designer pose** : les dix-neuf formes et décors qu'il avait quand le lot a commencé — tous, sauf le bloc de
  HTML —, aux mesures et aux couleurs de la page, dans les deux thèmes ; les écrans et la variable de l'écran montré ;
  l'ordre de tabulation et le clavier ; à sa taille ou à l'échelle de la fenêtre ; agrandie, en plein écran ; les boîtes
  de dialogue du diagramme et les demandes de la console ; la fin du diagramme et la fermeture de la fenêtre ; les
  variables globales ;
- **les huit formes arrivées dans `main` le même soir** (les cadrans et les interrupteurs, plus haut) : dessinées le
  29 décembre, avec ce qu'une barre et une glissière avaient appris en même temps (« Le 29 décembre », plus bas). Le
  premier jet montrait pour chacune la forme que la table des éléments nomme, écrite par l'outil dans `vue.json` et dite
  en avertissement ; ce mécanisme reste, pour ce que le designer apprendra avant la fenêtre ;
- **les réglages de fenêtre demandés le 25 décembre** : la croix inactive tant que le diagramme tourne, la taille fixe, la
  fenêtre qui reste où elle s'ouvre (sous Windows seulement), toujours au premier plan ; et l'icône de la fenêtre,
  `favicon.ico` du dossier de la vue ;
- **dans l'éditeur** : la fiche de la vue — le réglage, ses quatre options, une note qui nomme ce que cette vue y perd —,
  l'étiquette du canevas, les avertissements de l'onglet « Erreurs » pour ce qui ne vit que dans un navigateur (`perso.css`,
  `perso.js`, un bloc de HTML, une image d'un autre format) et l'erreur d'une page écrite à la main, « Style » et « Script »
  qui disent leur texte sans effet, « Reprendre la page à la main » qui ne se propose pas, l'aide ;
- **dans le cœur** : `src/view.cpp` lit et vérifie le réglage ; la génération écrit un `main.cpp` qui tient en un appel
  (`flrt::panel_desktop`) et emporte `desktop_transport.cpp` à la place des trois transports de la fenêtre du navigateur ;
  `src/tiers.cpp` trouve les bibliothèques, et le plan de compilation compile Dear ImGui et le runtime de la fenêtre une
  fois par poste et par compilateur, dans un cache (`%LOCALAPPDATA%\Filaire\Tiers`) ; MSVC est refusé d'une phrase ; la
  notice des deux licences est posée à côté de l'exécutable ;
- **le runtime** (`resources/desktop_transport.cpp`, 7 200 lignes) : il redéfinit ce que `panel_transport.h` déclare —
  `fl_panel.h` et le code des VI ne changent pas d'une ligne —, tient la fenêtre sur le premier fil et le diagramme dans le
  sien, dessine la vue d'après `vue.json`, et porte le pilote des essais (`FILAIRE_BUREAU_SCRIPT`) ;
- **les bibliothèques**, dans `tiers/`, à côté de l'outil et non embarquées : SDL 3.4.22, compilée pour MinGW-w64 sur x86-64
  sans la bibliothèque C (4,2 Mo ; `tools/construire-sdl.sh --mingw` la refait à l'octet près), et Dear ImGui 1.93.1 en
  sources (`tiers/LISEZ-MOI.md`, `tiers/NOTICE.txt`) ;
- **un exemple**, `DemoVueBureau` — le banc de mesure de `DemoVueDessinee` dans une fenêtre de bureau, avec son icône —, et
  l'aide (« Vue web »).

**Un défaut plus ancien que ce lot, trouvé en l'écrivant**, et corrigé depuis avec les lots 3 à 5 du designer (plus bas).
Dans un programme à fenêtre de navigateur — l'IHM de la face-avant comme la vue web —, une entrée ou une sortie du VI
principal nommée « page », « assets », « ihm » ou « pageCount » empêchait `main.cpp` de se compiler (« conflicting
declaration ») : le `main` généré déclarait ces noms pour lui (`src/codegen.cpp`), et `filaire check` ne disait rien. Le
`main` d'une fenêtre de bureau n'a aucune variable à lui, et un essai le tient
(`test_des_variables_aux_noms_du_programme`).

Vérifié, sur l'arbre repris de `main` : sous Linux (g++ 13.3, clang++ 18.1), `tests/test_vue_bureau.py` (38 essais) — le
cœur : le réglage lu, vérifié, récrit, ce que l'outil génère et ce qu'il demande au compilateur, ce qui empêche de
compiler, le cache du poste, les formes que la fenêtre ne dessine pas encore et ce que l'outil en dit ; puis la fenêtre
sur un écran virtuel (Xvfb, openbox), par son pilote et par de vrais événements (`xdotool`) : chaque élément, les
écrans, le clavier, les boîtes de dialogue, la fin et la fermeture, les réglages de la fenêtre, le thème, l'échelle,
l'icône, « Exécuter » depuis l'éditeur, l'exemple, un programme aux huit formes d'après elle — ; dans Chromium,
`tests/test_ui_vue_bureau.py` (7 essais) : la fiche de la vue, les avertissements, l'aide, l'exemple ; sous Wine avec
MinGW-w64 croisé, `tests/test_windows.py` (17 essais, dont `test_une_fenetre_de_bureau`) : l'outil de Windows compile le
programme avec les bibliothèques de `tiers/`, sa fenêtre s'ouvre, la croix inactive et « Reste où elle s'ouvre »
tiennent devant de vrais messages de Windows. `tools/controles.sh` : sans remarque. Une passe de 99 suites sur une copie
figée de cet arbre — les 80 de l'éditeur, puis celles des valeurs, des variables, de la vidéo, des vues, du web, du
Wi-Fi et de Windows — : 964 essais passent, aucun n'est sauté, un échoue, `test_creer_une_bibliotheque_et_l_appeler`
(`tests/test_ui_dll.py`), connu pour échouer parfois : rejoué douze fois sur cet arbre et douze fois sur `main` tel que
la fusion l'a pris, il échoue deux fois de chaque côté, à la même ligne — la fonction glissée de l'arbre n'arrive pas
sur le diagramme. Ce lot n'y change rien, et ne le corrige pas. Une retouche est venue après cette passe — un nombre
exactement à mi-chemin, que la fenêtre arrondit désormais comme la page (`fixedText`) — : son essai, qui échoue sans
elle, `tests/test_vue_bureau.py` en entier, `tests/test_embedded.py`, `test_une_fenetre_de_bureau` sous Wine,
`tools/controles.sh` et la compilation par le g++ 16.1 ont été joués après elle. Les 91 autres suites — le cœur, les
transports — ont été jouées ensuite sur une copie figée de l'arbre livré, cette retouche comprise : 1 462 essais
passent, aucun n'échoue, aucun n'est sauté. Avec un g++ 16.1 natif de Windows (WinLibs, UCRT) lancé sous Wine — la
version de son compilateur, pas son installation — : le runtime de la fenêtre, Dear ImGui et le programme de
`DemoVueBureau` compilés sans un avertissement (`-Wall -Wextra -Wpedantic -Wshadow`, et `-Wconversion` pour le runtime),
liés à la SDL3 livrée ; ce programme joué sous Wine sur l'écran virtuel : le nom de l'opérateur, deux relevés, l'arrêt,
le dernier message, ses sorties, le code 0. Avant la reprise de `main`, à la main : l'exemple lancé sans écran — le
message, et le code 3 — sous Linux comme sous Wine ; et une première passe, arrêtée à sa 45ᵉ suite sans un échec pour
faire place à la fusion, qui ne compte pas pour l'arbre livré.

**Le 29 décembre, dans la même pull request : les cadrans et les interrupteurs.** La fenêtre dessine les huit formes du
28 décembre — le cadran, le réservoir, le thermomètre, le grand afficheur, le bouton rotatif, les interrupteurs à
bascule et à levier, le bouton lumineux — et ce qu'une barre et une glissière avaient appris avec elles : debout, une
couleur, des graduations, un repère, des zones, une valeur qu'on n'écrit pas. La page fait foi : les mesures et les
couleurs sont recopiées de `web/js/elements.js` et de `web/style.css` ; l'échelle reprend `web/js/scale.js` en C++,
fonction pour fonction, et un essai compare quarante-trois échelles à celles que Node calcule. La fenêtre a été comparée
à la page côte à côte, dans les deux thèmes, sur `DemoTableauDeBord` et, en clair, sur une vue d'essai qui a toutes les
formes : deux écarts en sont sortis, corrigés — les grands nombres, en gras dans la page (une quatrième police :
Segoe UI Bold sous Windows) ; un nombre trop large sous un élément debout, que la page met sur deux lignes. Sans police
du système, un texte coupé finit par trois points. `kDesktopKinds` nomme toutes les formes et tous les décors sauf le
bloc de HTML, `desktopSkips` ne nomme plus rien ; la forme remplaçante reste, sans rien à remplacer. Pas d'exemple de
plus : `DemoTableauDeBord` s'ouvre dans une fenêtre de bureau en changeant un réglage
(`docs/tableau-de-bord-bureau.png`). `docs/face-avant.md`, décisions 200 à 210.

**Un défaut du premier jet, trouvé par l'essai de Windows, et corrigé.** Sous Wine, `test_une_fenetre_de_bureau` a
échoué deux fois en sept lancements : la fenêtre, tirée par sa barre de titre à la vraie souris, ne rendait plus la
main. Rejoué seul et en boucle, le geste figeait le programme une fois sur douze, et trois fois sur huit en tirant deux
secondes. Les piles des deux fils, lues par `winedbg` sur un programme figé, disent pourquoi : tant qu'on tient la
fenêtre, SDL la fait redessiner depuis ceux qui regardent ses événements, sous son verrou, et ce dessin attendait le
verrou d'une valeur ; le diagramme, qui venait d'écrire cette valeur, en tenait le verrou et attendait celui de SDL pour
réveiller la fenêtre (`SDL_PushEvent`). Le réveil ajoute désormais son événement sans le pousser (`wake`,
`SDL_PeepEvents`) : il n'attend plus ce verrou. Un essai le provoque à coup sûr sous Linux
(`test_la_fenetre_redessinee_pendant_que_le_diagramme_ecrit` : un diagramme qui écrit sans attendre, la fenêtre
redessinée quarante fois hors de sa boucle) : il échoue sur le runtime du premier jet, et passe sur le corrigé. Sous
Wine, le programme corrigé, tiré deux secondes, vingt fois de suite : jamais figé. L'exécutable d'essai donné le
29 décembre à 2 h 06 (temps universel) avait le défaut : refait. Sur le PC de l'utilisateur, le 30 décembre, une fenêtre
tenue par sa barre de titre continue de se dessiner.

Vérifié le 29 décembre, sur cet arbre : `tests/test_vue_bureau.py` en entier (48 essais passent) ;
`tests/test_ui_vue_bureau.py` et `tests/test_fenetre.py` (16 essais passent) ; `tests/test_elements.py`,
`tests/test_vue_dessinee.py` et `tests/test_embedded.py` (40 essais passent) ; `tools/controles.sh` : sans remarque ;
`test_une_fenetre_de_bureau` sous Wine, avec MinGW-w64 croisé ; le runtime compilé seul par g++ 13.3 et clang++ 18.1
avec `-Wconversion -Werror`. Par le g++ 16.1 natif de Windows, sous Wine : le runtime et les programmes de
`DemoVueBureau` et de `DemoTableauDeBord` réglé « de bureau » compilés sans un avertissement, puis joués sous Wine — le
tableau de bord jusqu'à la surchauffe, le ventilateur, le moteur coupé, le plein, l'arrêt, le code 0 ; Wine n'a aucune
police de Windows, et le nombre d'un grand afficheur, trop large dans la police de Dear ImGui, y est coupé. Ce tableau
de bord-là, tiré deux secondes par sa barre de titre à la vraie souris sous Wine, dix fois de suite : jamais figé. Ces
deux exécutables sont ceux donnés à l'utilisateur pour essayer sans compiler. Les autres suites n'ont pas été rejouées :
hors du runtime de la fenêtre et de ses essais, le lot ne change que deux listes de `src/view.cpp`, un sujet de l'aide
et l'outil des captures (`tests/apercu.py`). La chaîne complète (`tools/verifier.sh`) n'a pas été lancée.

**Le 29 décembre encore, `main` repris, et les événements branchés.** Ranger les éléments (pull request 14) et la
structure d'événements (pull request 15) sont arrivées dans `main` à 11 h 05 et à 11 h 24 (temps universel) ; cette
branche les a reprises par deux fusions, en gardant les deux côtés. Avec la seconde part le raccord des deux lots : la
fenêtre de bureau annonce aux structures d'événements ce qu'on y règle, et sa fermeture, et le programme emporte
`panel_events.h` — réunis sans cela, les deux lots cassaient la fenêtre de bureau d'un programme à structure
d'événements. `docs/face-avant.md`, décision 302 ; `docs/architecture.md` § 8 et § 12. Les lots réunis : 48 exemples,
193 suites dont 81 de l'éditeur, 51 sujets d'aide, le format 46 des VI.

Vérifié sur l'arbre réuni, ses ressources ré-embarquées, joué sur une copie figée : `tests/test_vue_bureau.py` en entier
(49 essais passent) ; les suites du cœur et du runtime que les deux lots touchent — la structure d'événements et son
transport, l'IHM du programme, la face-avant, les globales sur une IHM, la vue dessinée, ses écrans, `test_fenetre`,
`test_api` — (205 essais passent) ; celles de l'éditeur — la fenêtre de bureau, la structure d'événements, la
face-avant, les projets, l'héritage, les globales sur une IHM, la vue dessinée, ses écrans, `test_editeur` — (92 essais
passent) ; aucun n'est sauté ; sous Wine, avec MinGW-w64 croisé, `test_une_fenetre_de_bureau`, qui joue désormais aussi
une structure d'événements derrière sa fenêtre, et l'essai de la structure d'événements ; `tests/test_embedded.py` ;
`tools/controles.sh` : sans remarque ; le runtime de la fenêtre compilé seul par g++ 13.3 et clang++ 18.1 avec
`-Wconversion -Werror`. Le C++ généré pour les 47 exemples de `main` est le même, à l'octet près, par l'outil de `main`
et par celui de cette branche (911 fichiers). Après la première des deux fusions, dix suites de l'éditeur (118 essais
passent). Les autres suites n'ont pas été rejouées sur l'arbre réuni, et la chaîne complète n'a pas été lancée.

**Le 29 décembre, à la suite : l'état et l'apparence d'un élément.** Ce que le designer apprenait à régler la même
nuit — grisé, invisible ; la police, la taille, le gras, l'italique, la couleur des lettres et celle du libellé ; le
fond, la bordure, son épaisseur, son arrondi —, la fenêtre de bureau le dessine, sur chacun des trente formes et décors
qui en prennent. La page fait foi, partie par partie : le runtime suit `web/style.css` règle par règle et lit les
réglages comme `lookOf` de `web/js/scale.js` ; `kLookKeys` recopie ce que chaque forme prend, et un essai le compare à
la table des éléments. Un élément grandit avec ses lettres et sa bordure comme dans la page. Une police nommée est
cherchée par son nom de famille dans les dossiers de polices du poste, lus la première fois qu'un élément en demande
une ; faute d'italique ou de gras, la fenêtre la penche ou l'épaissit. Grisé : la couleur qu'on verrait est calculée,
exacte sur un fond uni. Ce que le diagramme écrit par un nœud « Propriétés » s'y voit de même ; griser ou cacher un
élément pendant qu'on s'en sert finit le geste, comme dans la page. Deux défauts du premier lot corrigés en passant : un
texte coupé après une lettre accentuée, qui perdait cette lettre ; un titre coupé, centré quand la page le range à
gauche. `docs/face-avant.md`, décisions 211 à 219, 300, 301 et 304.

**Dans le même lot : les panneaux, les onglets et la barre de menus.** Ce que le designer venait d'apprendre à poser, la
fenêtre de bureau le dessine et le joue : un conteneur avec ce qu'il tient, coupé à son bord, à son rang ; des onglets
sur les quatre côtés ou sans barre, et leur variable ; une barre de menus à n'importe quel bord, à la souris, au doigt,
au clavier. La page fait foi, pour les gestes comme pour les mesures. Trois choses du premier lot corrigées en passant :
un élément posé sur une liste ou sur un texte de plusieurs lignes passait dessous ; un bouton d'écran qui s'en allait
avec son écran gardait le clavier ; deux essais de points échouaient sur un poste sans carte graphique. Un paquet
manquait à la liste de ceux que `tools/construire-sdl.sh` demande sous Linux (`libxtst-dev`, sans lequel SDL ne se
configure pas) : les trois scripts qui la portent le nomment. L'outil ne refuse plus une vue de bureau qui a un panneau,
des onglets ou une barre de menus, et n'avertit plus que de ce qui ne vit que dans un navigateur. Pas d'exemple de
plus : `DemoVueOnglets` et `DemoVueMenus` s'ouvrent dans une fenêtre de bureau en changeant un réglage
(`docs/vue-bureau-menus.png`). `docs/face-avant.md`, décisions 305 à 313.

Ces deux lots ont été faits sur un arbre d'essai, puis reportés sur `main` quand les lots 3 à 5 du designer y ont été
(plus bas : « ces trois lots, réunis avec ce que `main` avait reçu »). Vérifié sur l'arbre d'essai, dans Chromium et
dans la fenêtre, sous Linux : l'apparence comparée côte à côte, dans les deux thèmes, sur sept vues (cent
soixante-dix-neuf éléments), puis les hauteurs de vingt-huit éléments ; les boîtes des conteneurs, des onglets, des
titres et des listes sur les quatre bords, avec des lettres et des bordures réglées ; les mêmes suites de gestes — cent
cinquante touches et deux cent quarante-huit gestes de souris sur les menus, vingt-huit entre écrans et menus, vingt et
un entre onglets et panneaux —, identiques à chaque pas, sauf la touche Tab au bout de la vue, que la page rend au
navigateur. Les essais de la fenêtre y ont aussi été rejoués avec le rendu logiciel de SDL, comme sur un poste sans
carte graphique, et, sous Wine, sur les programmes compilés pour Windows : 42 essais sur 44 y passent ; les deux autres
comptent sur les polices ou le gestionnaire de fenêtres de cette machine, et échouent de même avec le runtime d'avant.

Vérifié sur l'arbre livré, joué sur une copie figée : `tests/test_vue_bureau.py` en entier (76 essais passent) ; ses
trente suites voisines — l'éditeur, les vues, les éléments, la face-avant, les événements, le nœud « Propriétés » (469
essais passent, aucun échec) ; `test_une_fenetre_de_bureau` sous Wine, avec MinGW-w64 croisé et `-Werror`, qui joue
désormais aussi un panneau, des onglets, un menu et trois polices d'essai ; `tools/controles.sh` : sans remarque ; le
runtime de la fenêtre compilé seul par g++ 13.3 et clang++ 18.1 avec `-Wconversion -Werror`. Le C++ généré pour les 51
exemples est celui de `main`, à l'octet près : seul change le runtime de la fenêtre, copié dans le programme de
`DemoVueBureau`. Les autres suites n'ont pas été rejouées, et la chaîne complète (`tools/verifier.sh`) n'a pas été
lancée.

**Le même jour, une fois la PR 22 fusionnée (19 h 08, temps universel) : le tableur et l'arbre.** Ce que le designer
venait d'apprendre à poser, la fenêtre de bureau le dessine et le joue : les cases et leur saisie, les lignes et les
colonnes qu'on ajoute, retire et déplace, la largeur tirée, copier et coller ; les branches, leur chevron, les touches,
les lettres qui mènent à l'une d'elles. Les règles de la page (`web/js/table.js`, `web/js/tree.js`) y sont écrites en
C++ sous les mêmes noms, et deux essais font calculer les mêmes cas aux deux. S'y ajoutent, pour toute la fenêtre : des
bulles d'aide, le temps du double clic réglé dans Windows, le doigt qui fait défiler, le cerne du clavier à la première
touche. Trois choses des premiers lots corrigées en passant : ce qu'on collait dans un champ y perdait ses tabulations ;
un Ctrl+C tapé d'un trait — Ctrl lâché dans l'image même où C s'enfonce — se perdait ; une longue liste de menu suivait
le clavier au ras de son bord. L'outil n'avertit plus d'aucune forme, sauf du bloc de HTML. Pas d'exemple de plus :
`DemoVueTableur` s'ouvre dans une fenêtre de bureau en changeant un réglage (`docs/vue-bureau-tableur.png`).
`docs/face-avant.md`, décisions 314 à 319.

Vérifié, sous Linux. Dans Chromium et dans la fenêtre, côte à côte : deux cent cinquante gestes environ, identiques à
chaque pas ; les colonnes et vingt-cinq textes collés, calculés des deux côtés. Avant la réunion qui suit, joué sur une
copie figée : `tests/test_vue_bureau_tableur.py` (29 essais passent), puis la même suite avec le rendu logiciel de SDL,
comme sur un poste sans carte graphique — trois essais y lisaient des couleurs au ton et au point près ; ils laissent
maintenant la marge que les autres laissaient, et passent des deux façons — ; `tests/test_vue_bureau.py` (76 essais
passent : 73 d'un coup, les trois autres corrigés et rejoués, puis, le Ctrl+C d'un trait corrigé, ceux qui jouent de
vrais événements) ; quarante-cinq suites voisines, vingt-trois de l'éditeur et vingt-deux du cœur et du runtime (725
essais passent ; l'un attendait l'ancienne phrase de l'aide, et l'a suivie) ; sous Wine, avec MinGW-w64 croisé et
`-Werror`, les deux essais de la fenêtre de bureau, dont le nouveau, qui tape dans un tableur, y colle, et choisit dans
un arbre ; `tests/test_embedded.py` ; `tools/controles.sh` : sans remarque ; le runtime de la fenêtre compilé seul par
g++ 13.3, clang++ 18.1 et MinGW-w64 avec `-Wconversion -Werror`. Copier et coller essayés avec LibreOffice Calc 24.2 en
français, par le presse-papiers du système, dans les deux sens, virgules et milliers compris. Un tableau de mille lignes
et mille colonnes : onze millièmes de seconde par image, sur cette machine. Le C++ généré pour les 52 exemples est celui
de `main`, à l'octet près (1 034 fichiers) : seul change le runtime de la fenêtre, copié dans le programme de
`DemoVueBureau`.

**Réuni avec les VI de rappel**, entrés dans `main` à 20 h 52 (temps universel) pendant la dernière vérification : une
case, une ligne, une branche réglées dans la fenêtre de bureau appellent le VI de rappel de leur élément, comme dans une
page, sans une ligne de code de plus ; un trentième essai le tient, sur le projet de `tests/test_vue_tableur.py`.
Rejoués sur l'arbre réuni, figé lui aussi : `tests/test_vue_bureau_tableur.py` (30 essais passent), seize essais de
`tests/test_vue_bureau.py` — ce que l'outil génère, les événements, les réglages et les VI de rappel, de vrais
événements — ; treize suites, six de l'éditeur et sept du cœur et du runtime (245 essais passent, aucun échec) ; sous
Wine, les deux essais de la fenêtre de bureau ; `tools/controles.sh` : sans remarque. Le C++ généré pour les 53 exemples
est celui de `main`, à l'octet près (1 070 fichiers) : seul change le runtime de la fenêtre, copié dans le programme de
`DemoVueBureau`. Les autres suites n'ont pas été rejouées, et la chaîne complète (`tools/verifier.sh`) n'a pas été
lancée. Après la fusion, sur l'arbre de `main`, les 78 essais de `tests/test_vue_bureau.py` et les 30 de
`tests/test_vue_bureau_tableur.py` passent.

**Le 30 décembre, sur son PC.** Trois lots avaient fait cette fenêtre sans qu'un vrai Windows la voie. Une carte lui
demandait le droit de l'y essayer ; sa réponse, à 11 h 00 (temps universel) : « Oui, lancez l'essai maintenant ». Tout
s'est passé dans un dossier à part de son dossier temporaire, sans toucher à ses projets ni à ses réglages : le dépôt
cloné, l'outil compilé par `build.bat`, les cinq exemples qu'une fenêtre de bureau peut montrer — `DemoVueBureau`,
`DemoTableauDeBord`, `DemoVueOnglets`, `DemoVueMenus`, `DemoVueTableur` — compilés, puis joués par le pilote avec les
scénarios de leurs essais ; des cases échangées avec Excel ; la fenêtre tenue par sa barre de titre, agrandie, réduite,
fermée. Son poste : Windows 11, un Intel à 24 fils, g++ 16.1.0 (UCRT, fils posix), deux écrans, l'un de 2560 × 1600 à
150 %, l'autre de 1920 × 1080 à 100 %. Tous les gestes y passent, comme sous Linux. Mesuré : l'outil en 286 s ; le
premier programme en 87 s, les suivants en 7 à 10 ; la première image en 390 à 515 ms, par Direct3D 11.

Ce qui y clochait, corrigé le jour même (`docs/face-avant.md`, décisions 443 à 449 ; `docs/architecture.md` § 8) :
- **les nombres posés deux pixels trop haut dans leurs cases** : Dear ImGui et Windows ne lisent pas au même endroit
  d'un fichier la hauteur de sa police, et Consolas n'y dit pas deux fois la même chose. La fenêtre la lit comme une
  page la lit sur le même poste ;
- **les nombres écrits en Consolas**, quand la page, sur ce PC, les écrit en Cascadia Mono : sous Windows 11, cette
  police n'est dans aucun dossier, c'est le Terminal qui l'apporte. La fenêtre demande à Windows où elle est ;
- **la fenêtre qui gardait ses pixels d'un écran à l'autre** : venue de l'écran à 150 %, elle paraissait moitié plus
  grande sur l'autre, et ses boîtes de dialogue, elles, prenaient la bonne taille. Elle garde maintenant sa taille
  apparente, dans les deux sens ;
- un pointillé ou un point au bout de l'arc d'un cadran et d'un bouton rotatif ; deux barres de défilement pour un pixel
  perdu à l'arrondi, trouvées en vérifiant ce qui précède ;
- `build.bat` annonçait une à deux minutes : il dit cinq ; et g++ 16.1 montrait un avertissement dans
  `src/analysis.cpp` — à tort, le code était juste —, que l'écriture nouvelle ne provoque plus.

Un second passage, de 13 h 16 à 13 h 22 à son heure, sur le code corrigé des deux premiers défauts : les chiffres sont
au milieu de leurs cases, à un demi-pixel près, à 150 % comme à 100 % ; la fenêtre posée d'un écran sur l'autre y a la
taille exacte de sa vue — 1500 × 780 pixels sur le premier, 1000 × 520 sur le second —, qu'on l'étire ou non, et la
retrouve au pixel près après six allers et retours ; les cinq exemples jouent leurs gestes sur le second écran aussi ;
Edge mesure dix-huit polices de Windows comme la fenêtre les lit. `src/analysis.cpp` s'y compile sans avertissement.

Un troisième passage, à 14 h 06, sur les corrections suivantes, pendant une minute et demie où il ne se servait pas de
son PC. Agrandie, passée sur l'autre écran, puis rendue à sa taille, la fenêtre a celle de cet écran, dans les deux
sens ; le programme d'avant y était moitié trop grand. Windows + Maj + flèche l'envoie d'un écran à l'autre à la bonne
taille. Les nombres sont en Cascadia Mono, au milieu de leurs cases à un pixel près. Ce passage, et ce qu'on a essayé
ensuite sur ce PC sans y ouvrir de fenêtre, ont montré trois défauts de plus, corrigés aussi :
- **une vue dont un élément nomme Calibri, Candara, Consolas, Constantia ou Corbel s'arrêtait à l'ouverture** : la
  correction du matin descend leurs lettres dans leur ligne, et avec elles la police qui leur prête les caractères
  qu'elles n'ont pas, sans dire à Dear ImGui pour quelle taille. Ce défaut n'a jamais été dans `main` ;
- **« s⁻¹ », « ⅓ » ou une espace fine s'affichaient « � » dans les nombres et les champs** : Cascadia Mono n'a pas ces
  signes, que Consolas avait. La fenêtre prend désormais dans une autre police ce qui manque à la sienne, partout où
  elle écrit, comme une page ;
- la fenêtre tournait à vide jusqu'à un millième de seconde entre deux images, treize mille tours par seconde : SDL y
  compte ses attentes par millièmes entiers. Elle attend, maintenant.

Et un quatrième, trouvé en relisant, qui date de la première fenêtre de bureau : **un émoji tapé ou collé dans un champ
y devenait « � »**, dans la valeur même que reçoit le diagramme, et un libellé ne le dessinait pas : Dear ImGui tient
d'office un caractère sur seize bits, où un émoji n'entre pas. Il arrive entier, et se dessine d'un trait, sans ses
couleurs, si une police du poste l'a. Dear ImGui se recompile donc une fois, au premier programme. Derrière le triangle
de « ⚠️ » restait encore un « � », pour un caractère invisible qu'aucune de ces polices n'a, et d'autres — un joint, une
césure facultative — y étaient dessinés : la fenêtre suit maintenant la règle de la page, qui ne les montre pas.

Les dix-huit polices que propose la fiche y marchent, en gras et penchées aussi. Lire les dossiers de polices de ce PC
prend 75 ms, une fois, quand une vue en nomme une ; chacune en ajoute une dizaine.

Un dernier passage, à 15 h 39, une minute, avec le programme d'avant les émojis. Menée au clavier d'un écran à l'autre,
touche après touche, la fenêtre hésite entre deux tailles à la frontière — neuf changements à l'aller, un au retour — et
finit juste : **c'est Windows**, une fenêtre nue, sans SDL ni Filaire, y hésite aussi. À son premier passage sur l'autre
écran, elle reste immobile un quart de seconde ; pas au retour ; la cause n'a pas été cherchée. La boucle fait 142 tours
en dix secondes, au lieu de treize mille par seconde ; au repos, le programme prend un demi pour cent d'un cœur. La
première image vient en 180 ms, en 223 avec cinq polices nommées ; les photos sont nettes sur les deux écrans.

**Vérifié** ici, sur des copies figées : les 125 essais de la fenêtre de bureau (93 et 32), sous Linux ; ceux de
`tests/test_windows.py`, sous Wine, dont deux de plus ; `tests/test_operateurs.py`, pour la ligne récrite de
`src/analysis.cpp` ; les contrôles, sans remarque ; et, l'arbre réuni avec la PR 31, les suites de l'éditeur qu'elle a
changées, celle de cette fenêtre dans le designer, et les ressources embarquées. Sur son PC, le code final n'a tourné
que sans ouvrir de fenêtre : ni « � », ni trait, ni trou pour un caractère que la page ne montre pas ; un émoji tapé,
puis collé, qui arrive entier ; des espaces larges comme celles d'Edge, à un pixel près ; les dix-huit polices ; et rien
à dire du compilateur.

**Pas vérifié** : son PC ARM64, où MinGW tourne par émulation ; la fenêtre sous sa main à lui, à la vraie souris et au
vrai clavier de Windows ; MSVC, que l'outil refuse pour cette fenêtre ; un écran tactile ; un clavier à méthode de
saisie ; Edge, pour le côté de l'éditeur, et à côté de cette fenêtre. La chaîne complète (`tools/verifier.sh` : ASan,
la passe « autonome ») n'a pas été lancée.
**Limites.** MinGW-w64 sur x86-64 seulement. Le dossier `tiers/` doit rester à côté de l'outil. Sous Linux, SDL3 se
construit d'abord (`tools/construire-sdl.sh`). Ce qui ne vit que dans un navigateur n'y est pas : la feuille de style et
le script de la vue, les blocs de HTML, les images SVG, GIF et WebP, une page écrite à la main. Les cadrans et les
interrupteurs du 28 décembre y sont dessinés, pas au pixel de la page : leurs arcs sont lissés par Dear ImGui ; les
chiffres d'un grand nombre n'ont la même largeur que si la police les a ainsi ; une échelle couchée très serrée peut ne
pas effacer les mêmes graduations que la page. Ni le menu d'un graphe,
ni la sélection du texte d'un indicateur. Sans aucune des polices qu'elle cherche, elle prend celle de Dear ImGui, qui
n'a pas le caractère « … » : un texte coupé y finit par trois points, et un grand nombre y est vite trop large. Ce n'est
pas la page au pixel près. « Reste où elle s'ouvre » et la croix grisée ne valent que sous Windows. L'icône n'est pas
dans le fichier de l'exécutable. Pas de fenêtre sans barre de titre, de place à l'écran, de tailles limites. L'aperçu
d'une telle vue reste joué dans un navigateur. L'état et l'apparence d'un élément, les panneaux, les onglets et la barre
de menus y sont, à ceci près : la largeur d'un texte s'écarte d'un ou deux pour cent de celle de la page ; un texte
qu'on est en train d'écrire, un texte de plusieurs lignes qu'on règle ne sont ni penchés ni épaissis faute d'italique ou
de gras dans leur police ; un nombre en gras dans Cascadia Mono est épaissi, et non tiré de la police ; la liste ouverte
d'une liste déroulante garde les couleurs de la fenêtre ; un élément grisé hors d'un fond uni est pâli partie par
partie ; la liste d'un menu ne déborde pas de la fenêtre du programme. Du tableur et de l'arbre : des barres de
défilement plus fines de quatre pixels, qui laissent d'autant plus de place aux colonnes ; un texte coupé une lettre
plus tôt ou plus tard. Le reste est au § 11 de `docs/architecture.md`.
**Choisi sans lui, et modifiable** : les décisions 101 à 114 de `docs/face-avant.md` — les quatre premières lui ont été
annoncées avant d'écrire, sans réponse —, et 444 à 449, du 30 décembre. Ce qui pèse le plus : la police du poste plutôt
qu'une police emportée ; MinGW seulement ; ce qui ne vit que dans un navigateur dit par un avertissement, pas imité ; le
dossier `tiers/` à côté de l'outil ; une croix inactive seulement tant que le diagramme tourne ; l'icône hors du fichier
de l'exécutable ; Dear ImGui compilé sur son poste à la première compilation.

## Après la 0.62, pas encore dans une version : le nœud « Propriétés »

Demandé le 28 décembre à 20 h 26 (temps universel), dans le message qui demande d'enrichir les IHM — « Il faudrait
également pouvoir Récupérer / mettre à jour les paramètres des différents elements de l'IHM avec l'équivalent d'un
noeud de propriétés / invoke nodes. » Ceci est le nœud de propriétés : le lot 4.2 de `docs/feuille-de-route.md`. Il lui
a été annoncé le 29 décembre à 1 h 24, avec une carte sur l'ordre de la suite — ce nœud d'abord, ou les VI de rappel —,
retirée trente secondes plus tard pour ne pas l'attendre : il n'a répondu ni à l'une ni à l'autre. `docs/face-avant.md`
garde l'annonce, la carte et ce qui a été tranché (décisions 170 à 189). Fait sur une branche, sans changer le numéro
de version, et dans `main` depuis le 29 décembre à 13 h 08 (temps universel). Ce qui suit est le lot tel qu'il y est
entré ; ses retours du même jour l'ont changé (la section d'après) :
- **un nœud de plus**, « Propriétés » : il vise un élément de l'IHM, et lit ou écrit, pendant que le programme tourne,
  les réglages de sa fiche — une ligne par réglage, lue ou écrite, comme le nœud « Propriétés » d'un objet ;
- **quatre cibles** : une variable du VI ou une variable globale du projet — le nœud règle alors tous les éléments qui
  la montrent, sur la face-avant comme sur la vue web — ; un élément de la vue web dessinée, par son nom ; un décor de
  la face-avant du VI ;
- **les propriétés sont les réglages de la fiche**, tels que la table des éléments les dit
  (`resources/ihm.elements.json`) : le libellé, le texte, la couleur, les bornes, le pas, l'unité, les décimales, les
  échelles d'un graphe, le repère d'un cadran, la place et la taille… Un réglage que la fiche gagne devient une
  propriété sans rien écrire de plus. Le rang de tabulation et l'historique d'un graphe déroulant se lisent sans
  s'écrire ; les réglages qui sont des listes ne s'offrent pas ;
- **dans le runtime** (`fl_panel.h`) : une propriété est un emplacement de plus parmi les valeurs que la fenêtre lit,
  sous l'identifiant de sa cible et de son réglage (`v4.max`, `#titre.text`). Rien ne part tant que le diagramme n'a
  rien écrit ; écrire deux fois la même valeur ne renvoie rien ; le réglage absent part `null`. Ni route ni protocole
  de plus ;
- **dans les pages** — la face-avant de l'éditeur, la fenêtre d'un programme à face-avant, celle d'une vue dessinée — :
  l'élément visé, et lui seul, est refait par le chemin de sa naissance, sous les réglages de sa fiche et ceux que le
  diagramme a écrits ; sa boîte reste. Ce qu'on y tenait est relâché, une saisie en cours validée, le clavier rendu ;
  un élément que le diagramme déplace entre dans la zone que montre la fenêtre, ou en sort ;
- **dans le cœur** : le nœud `ihmprop` ; le format 47 des VI, pour le VI qui a un tel nœud et pour lui seul ; ce que
  l'analyse refuse — une cible que rien ne déclare, un réglage inconnu, l'écriture de ce qui ne s'écrit pas — et ce
  qu'elle signale — une cible qu'aucune IHM ne montre, un réglage que ses éléments n'ont pas — ; le C++ généré : là où
  l'IHM du programme montre la cible, une propriété du runtime, ce qu'on écrit étant ramené à ce que le réglage admet ;
  ailleurs, un code qui ne fait rien voyager. Le code généré pour les programmes sans ce nœud n'a pas bougé d'un octet ;
- **dans l'éditeur** : le nœud au menu de pose, sous une famille « IHM » ; « Viser », par son clic droit ou sa fiche ;
  ses lignes, leur sens, leur poignée ; une constante câblée sur un choix ou une couleur en propose les valeurs ; une
  variable visée comptée parmi ses accès ; une variable globale visée dite sur la page « Variables globales », d'où
  elle ne se supprime pas ; le sujet « Propriétés d'un élément de l'IHM » de l'aide, le cinquante-deuxième ;
- **un exemple**, `DemoProprietes` : un voltmètre à deux calibres — un interrupteur change la pleine échelle du cadran,
  une glissière déplace son repère, le cadran rougit au-dessus du seuil, et un texte de la face-avant le dit.

Vérifié : sous Linux (g++ 13.3, clang++ 18.1), le runtime, par un banc fait comme le code généré d'un VI, les essais
jouant la page (`tests/test_proprietes_transport.py`, 36 essais) — une propriété ne part qu'une fois écrite, et sa
première écriture part toujours ; la même valeur récrite ne renvoie rien ; le réglage absent, de chaque type ; ce qu'on
écrit ramené à ce que le réglage admet ; une page qui arrive tard ; la page, qui ne règle pas une propriété ; plusieurs
fils d'exécution sur le même emplacement ; un programme sans fenêtre ; les réglages venus de la face-avant de
l'éditeur ; vingt fautes posées dans la source, que ces essais voient toutes ; le tout sous ASan et UBSan — ; le cœur
(`tests/test_proprietes.py`, 14 essais) — le modèle et le format 47, les broches et leur type, ce que l'analyse refuse
et signale, ce qu'elle dit à l'éditeur, une variable globale visée que le serveur refuse de retirer, le code généré et
les bornes de chaque sorte de réglage, puis des programmes compilés et exécutés : la face-avant d'un VI exécuté seul,
la fenêtre du programme, une vue web, une variable globale réglée depuis un sous-VI, un VI générique, l'exemple — ;
dans Chromium (`tests/test_ui_proprietes.py`, 24 essais), les pages — l'élément visé prend le réglage, lui seul est
refait ; un réglage retiré ; un élément déplacé qui entre dans la fenêtre ou en sort ; ce qu'on tenait, la saisie, le
clavier ; une page rechargée ; les écrans d'une vue ; un VI exécuté depuis sa face-avant, la feuille qu'on dispose — et
le nœud dans l'éditeur — posé de la palette, et ce qu'il vise alors ; sa fiche, ses menus, sa poignée ; une vue web,
une variable globale, ce qu'aucune IHM ne montre ; une cible qui n'existe plus ; un fichier écrit à la main ; une
variable visée qui tient au VI, une variable globale visée qui tient au projet ; le copier-coller, le sous-VI refusé
ou permis ; l'exemple ouvert, puis exécuté depuis sa face-avant — ; sous Wine avec MinGW-w64 croisé, le programme de
l'exemple compilé pour Windows : la page change de calibre et de seuil et reçoit les réglages, et le même en programme
de console (`tests/test_windows.py`, un essai de plus : 18).
La passe complète a tourné sur une copie figée de l'arbre (`tools/figer.sh`, 764 fichiers, les ressources
ré-embarquées), l'arbre de travail ne servant pendant ce temps qu'à lire et à rédiger : les 194 suites, en mode « dev »,
l'une après l'autre, en trois parts enchaînées de 6 h 02 à 9 h 16 (temps universel) — 65, 65 et 64 suites. À leur
premier passage, une suite de l'éditeur a échoué sur un ordre que le lot devait avancer et qu'il avait oublié :
`tests/test_ui_famille_systeme.py` veut la tuile « Système » du menu de pose juste après « Console », et la famille
« IHM » s'est glissée entre les deux (`tests/test_ui_pose.py`, qui écrit l'ordre des tuiles en entier, avait été
avancé). Rien n'était cassé dans l'éditeur ; l'essai avancé, la suite a été rejouée sur la copie : 5 essais passent. Les
194 suites, avec ce second passage : 2 525 essais passent, aucun n'est sauté, aucun n'échoue. Rien d'autre n'a été
retouché après la passe : la documentation a été posée ensuite.
`tools/controles.sh`, sur la même copie, avant la passe : sans remarque — zéro avertissement avec g++ et clang++, les
branches Windows contre le faux Windows, les en-têtes, ESLint, les essais sous Node, MinGW.
Des fautes ont été posées exprès, une à la fois, hors des suites, pour savoir ce que les essais tiennent : 107 dans le
code du nœud de l'éditeur, 25 dans celui des pages, 4 dans le cœur. Neuf des 107 n'étaient d'abord vues par aucun
essai. Trois tenaient à un code qui ne servait pas — l'éditeur relisait un nœud que le serveur rend déjà tel que le
cœur l'a lu —, retiré ; les six autres ont reçu leur essai. Et un défaut est sorti de cette reprise : une variable
globale qu'un nœud visait se laissait supprimer du projet. C'est refusé depuis, par le serveur comme par l'éditeur.
Toutes sont vues à présent.
Le code des autres programmes n'a pas bougé : pour les 47 exemples d'avant le lot (70aebd2 : `main`, 4354a02, et la
structure d'événements), générés par l'outil d'avant et par celui du lot, tels que le projet les dit puis avec
`--sans-ihm`, 1 778 fichiers comparés ; seuls diffèrent, dans les sept programmes à fenêtre, `fl_panel.h` et la page
que le programme emporte (`fl_ihm_page.cpp`), que le lot a retouchés ; aucun fichier généré d'après un diagramme n'a
changé d'un octet, et rien ne diffère sans IHM.
Le nœud, sa fiche, ses menus, son sujet d'aide, le menu de pose et la page « Variables globales » ont été regardés dans
les deux thèmes. Une capture s'ajoute, `docs/proprietes-ihm.png` : elle vient de son bloc de `tests/apercu.py`, joué
seul (`docs/proprietes.png` est celle des classes, de la 0.42).
Cette passe, ces contrôles et cette comparaison datent d'avant la réunion avec `main`. Le 29 décembre, une fois la
structure d'événements fusionnée (8a9009e), le lot a été posé sur ce `main`, qui a gagné entre-temps « Ranger les
éléments » (la pull request 14). Les deux lots se rencontraient dans `README.md` et `docs/face-avant.md`, réunis à la
main en gardant les deux côtés, et dans le fichier embarqué, refait ; git a réuni seul `web/js/face.js`,
`web/js/help.js`, `tests/test_ui_face_avant.py`, `.claude/rules/editeur.md` et les trois autres documents. Sur l'arbre
réuni, l'outil recompilé et les ressources ré-embarquées : `tools/controles.sh`, sans remarque, et vingt-six suites,
celles que cette réunion touche — l'embarquement, l'éditeur sous Node, l'API, la table des éléments, le nœud dans le
cœur, et dans Chromium le nœud dans l'éditeur, la face-avant, l'IHM d'un programme, la vue web, la vue dessinée, ses
écrans, ses styles et scripts, sa reprise à la main, son aperçu, les cadrans et les interrupteurs, les graphes, les
globales sur une IHM, l'héritage, les structures, la structure d'événements, les projets, les chemins, la famille
« Système », le menu de pose, l'interface et les essais généraux de l'éditeur : 321 essais passent, aucun n'est sauté,
aucun n'échoue. Les 168 autres suites n'ont pas été rejouées après cette réunion : `main` n'y apporte rien au cœur ni au
runtime.

**Pas vérifié** : Edge ; un vrai Windows ; MSVC ; Firefox. Le nœud, sa fiche et les fenêtres n'ont été vus que dans
Chromium, sous Linux ; sous Wine, le programme de l'exemple a tourné sans navigateur, l'essai jouant sa page par ses
requêtes. (Depuis : il a ouvert l'exemple et l'a exécuté sous son Windows, avec g++ 16.1.0.) La fenêtre de bureau (SDL),
faite à part, ne lisait pas encore les propriétés, et rien n'y avait tourné :
c'est fait en réunissant les deux lots (plus bas). Sur les ressources embarquées — celles que l'outil livré emporte —,
seules les suites du nœud ont tourné, après la passe et sur la même copie : `tests/test_embedded.py`,
`tests/test_proprietes.py` et `tests/test_ui_proprietes.py`, 4, 14 et 24 essais, qui passent. La passe entière sur ces
ressources et la chaîne complète (`tools/verifier.sh`) n'ont pas été lancées.
**Limites.** Les propriétés sont les réglages des fiches — « Grisé », « Invisible » et l'apparence depuis que les lots 3
à 5 sont réunis avec ce nœud (plus bas). Les réglages qui sont des listes — les zones de couleur, « Tracer aussi », les
onglets, les menus — ne se lisent ni ne s'écrivent. Une lecture rend ce que le programme sait — le réglage de la fiche,
puis ce que le diagramme a écrit —, non ce que la fenêtre montre : la largeur d'un élément laissé à sa taille d'office
se lit −1, pas ses pixels. Un réglage écrit ne s'enregistre nulle part : le programme repart de la fiche à chaque
lancement, et « En continu » à chaque exécution. Une page web écrite à la main n'applique aucun réglage, et l'aperçu
d'une vue sans compiler ne joue pas le diagramme. Un nœud qui vise une variable ou un décor d'un VI appelé comme un
sous-VI ne règle rien dans le programme, où cette face-avant ne se voit pas : l'outil le signale à l'analyse, pas à
l'exécution. Pas de réglage de la fenêtre elle-même — son titre, sa taille. Pas de référence à un élément qu'on
passerait d'un VI à l'autre ; le nœud « Méthode » est venu ensuite (plus bas). La fenêtre de bureau (SDL) lit les
réglages écrits depuis que les deux lots sont réunis ; aucun exemple ne le montre encore. L'outil d'avant ce lot dit
trop récent un VI qui a un nœud « Propriétés », plutôt que de l'ouvrir sans lui.
**Choisi sans lui, et modifiable** : tout, au-delà de sa phrase — les décisions 170 à 189 de `docs/face-avant.md`. Ce
qui pèse le plus : ce nœud fait avant les VI de rappel ; les propriétés sont les réglages de la fiche, sans propriété
« Valeur » ; le nœud nomme sa cible, sans référence de contrôle qu'on câblerait ; viser une variable règle tous les
éléments qui la montrent ; un réglage absent se lit −1 ou « pas un nombre » ; une valeur hors bornes est ramenée sans
erreur ; un réglage écrit ne revient pas dans la fiche ; un nœud dont rien ne montre la cible est signalé, pas refusé.

**La fenêtre de bureau et le nœud « Propriétés » réunis (29 décembre).** La fenêtre de bureau est entrée dans `main` à
12 h 33 (temps universel) ; le nœud l'a reprise par une fusion qui garde les deux côtés : onze fichiers en conflit, des
documents, des comptes et l'aide ; aucun dans `src/`, hors du fichier embarqué, refait. Avec elle part leur raccord : la
fenêtre de bureau reçoit les réglages que le diagramme écrit, et l'élément visé, lui seul, les prend
(`docs/face-avant.md`, décision 303 ; `docs/architecture.md` § 8 et § 12). Les lots réunis : 49 exemples, 196 suites
dont 82 de l'éditeur, 52 sujets d'aide, le format 47 des VI.

Vérifié sur l'arbre réuni, ses ressources ré-embarquées, joué sur une copie figée : `tests/test_vue_bureau.py` en entier
(50 essais passent) ; les suites du cœur et du runtime que les deux lots touchent — le nœud « Propriétés », la structure
d'événements, leurs transports, la table des éléments, la vue dessinée, ses écrans, l'IHM d'un programme, la face-avant,
les globales sur une IHM, `test_fenetre`, `test_api`, `test_embedded` — (267 essais passent) ; celles de l'éditeur — la
fenêtre de bureau, le nœud « Propriétés », la structure d'événements, la face-avant, la vue dessinée, ses écrans, les
projets, l'héritage, les globales sur une IHM, le menu de pose, la famille « Système », `test_editeur` — (130 essais
passent) ; aucun n'est sauté ; sous Wine, avec MinGW-w64 croisé, trois essais : la fenêtre de bureau, qui montre
désormais aussi un réglage écrit par le diagramme, la structure d'événements, le nœud « Propriétés » ;
`tools/controles.sh` : sans remarque ; le runtime de la fenêtre compilé seul par g++ 13.3 et clang++ 18.1 avec
`-Wconversion -Werror`. Au premier passage, deux défauts des essais eux-mêmes sont sortis, corrigés : sur une machine
chargée, l'écran virtuel s'arrêtait parfois au démarrage — l'essai fermait le tube avant la fin de la ligne que Xvfb y
écrit (16 départs ratés sur 40 ; aucun sur 40 depuis) — ; et deux fenêtres étaient comparées jusqu'au compte des tours
de leur diagramme. Les autres suites n'ont pas été rejouées sur l'arbre réuni, et la chaîne complète n'a pas été lancée.

## Après la 0.62, pas encore dans une version : l'état et l'apparence des éléments d'une IHM

Une parenthèse de sa demande du 28 décembre à 20 h 26 (temps universel) — « Il faudrait également pouvoir parametres les
différents controles (polices, style, bordures, couleurs, dimmed, invisible etc...) » —, et le troisième des six lots
qui lui ont été annoncés. Le lot lui a été dit le 29 décembre à 1 h 23, sitôt le deuxième remis, avec trois choix à
corriger ; il n'y a pas répondu avant la livraison (`docs/face-avant.md`, où son message et l'annonce sont en entier, et
les décisions 147 à 166). Fait le 29 décembre, sans changer le numéro de version, et remis avec les deux suivants :
- **deux états** pour tout élément, lié à une variable ou de décor : « Grisé » — pâli, sans couleur, hors d'atteinte de
  la souris et du clavier, sa valeur toujours tenue à jour — et « Invisible » — la fenêtre du programme ne le montre
  pas, sa place reste vide, il reçoit toujours sa valeur ; l'éditeur le montre très pâle, dans un pointillé, pour qu'on
  le reprenne ;
- **l'apparence** : la police des lettres, leur taille, « Gras », « Italique », leur couleur ; la couleur du libellé ;
  la couleur du fond ; la couleur de la bordure, son épaisseur, l'arrondi de ses coins. Elle porte sur le corps de
  l'élément — la case d'un champ, la face d'un bouton ; le libellé prend la police, et a sa couleur à lui ;
- **chaque forme a ceux de ces réglages qui lui conviennent**, et c'est la table des éléments qui le dit
  (`resources/ihm.elements.json`) : un cadran n'a pas de fond, un interrupteur pas d'épaisseur de bordure, un bloc de
  HTML n'a que l'état. La fiche ne montre que ce que la forme prend, et un essai dessine chaque forme avec chaque
  réglage pour tenir la feuille de style d'accord avec la table ;
- **une police se nomme** : celle de la forme, trois qui ne nomment aucun fichier (sans empattements, à empattements, à
  chasse fixe), ou le nom d'une police du PC — plusieurs, séparés par des virgules. Le programme n'emporte aucun fichier
  de police : là où elle manque, l'élément garde celle de la fenêtre, et la fiche le dit pour le PC où l'on dessine ;
- **une couleur est un nom ou un code**, comme la couleur du premier lot, avec la palette du navigateur à côté du
  code. **Sur un fond réglé, sans couleur des lettres, les lettres prennent d'elles-mêmes l'encre qui s'y lit** —
  sombre sur un fond clair, claire sur un fond sombre : un élément réglé dans le thème clair reste lisible dans le
  sombre ;
- **dans les deux fiches, sous deux titres, « État » et « Apparence »** : celle d'un élément de l'onglet « Vue web » et
  celle d'un élément de face-avant en « Modifier ». **La fiche de plusieurs éléments choisis les règle ensemble** : ce
  que toutes leurs formes prennent ; « (différents) » quand ils n'ont pas la même valeur ; un geste, une annulation ;
- **le texte et le cadre d'une face-avant se règlent**, eux qui n'avaient que leur texte : un texte y prend la taille,
  la graisse, l'alignement et la couleur qu'il a dans une vue, et la couleur d'un texte se choisit maintenant par son
  nom des deux côtés ;
- **un seul chemin** : la table dit qui prend quoi ; `lookOf` (`web/js/scale.js`) en fait une classe par réglage et une
  variable ; `applyLook` (`web/js/elements.js`) les pose sur l'élément, à sa naissance puis autant qu'on veut — c'est
  par là que le nœud « Propriétés » grise ou cache un élément pendant l'exécution (« ces trois lots, réunis », plus
  bas) ; la feuille de style les dessine, sans écrire aucune couleur. Une page reprise à la main garde l'état et
  l'apparence ;
- **le modèle ne change pas de format** : dix clés de plus sur un élément, et deux qu'un texte avait déjà — la taille
  et la graisse de ses lettres —, ouvertes aux autres formes ; l'outil d'avant garde ces clés, et dessine l'élément
  sans elles. Ni le cœur (`src/`), ni le C++ du runtime, ni le format des VI, ni celui d'une vue ne bougent ; pas
  d'exemple de plus ; une suite de plus, `tests/test_ui_apparence.py` : 47 exemples, 192 suites. L'aide
  (« Face-avant », « Vue web ») et le mode d'emploi (`README.md`, « L'état et l'apparence d'un élément ») le disent ;
- **un défaut du canevas, vu en faisant ce lot, est corrigé** : dans l'onglet « Vue web », une case cochée n'avait pas
  sa coche depuis que le canevas porte les règles de style de la fenêtre (27 décembre), et un cadran y écrivait sa
  valeur en 13 pixels au lieu de 24 depuis le premier lot (« Ce que le travail a appris », plus bas). La fenêtre du
  programme ne l'a jamais eu.

**Vérifié** (le 29 décembre, sous Linux, Chromium) : le dessin a d'abord été regardé, sur les captures de scripts
jetables : une planche de toutes les formes et des décors, d'office puis réglés, en clair et en sombre ; l'onglet
« Vue web », la fiche d'un élément (en clair) puis celle de plusieurs éléments choisis (en clair et en sombre) ; une
face-avant en « Utiliser » (en clair) puis en « Modifier » (en clair et en sombre). C'est là que des libellés, clairs
sur un cadre au fond clair, ne se lisaient plus dans le thème sombre : d'où « Couleur du libellé », que l'annonce
n'avait pas.
Un essai a ensuite dessiné chaque forme et chaque décor de la table avec chaque réglage — 28 formes et décors, 12
réglages, 336 cas — et comparé ce qu'il peint à ce que la table en dit : six écarts à sa première passe, entre la
table et la feuille de style — le fond d'un voyant et celui d'un cadran, la couleur des lettres d'un grand afficheur,
la police d'un bloc de HTML, entre autres —, tous accordés. L'un d'eux, un cadran que « Gras » ne changeait pas, a mené
au défaut du canevas dit plus haut. Cet essai est devenu le premier de la suite du lot.
Les suites existantes que le lot touche ont été rejouées dans l'arbre. L'une a trouvé un défaut du lot : le bloc de
HTML d'un canevas, que l'éditeur tient inerte, ne l'était plus — `applyLook` rendait la main à un corps qu'elle n'avait
pas rendu inerte. Corrigé, avec ses vérifications dans la suite du lot. Trois essais écrivaient en entier ce que le
lot change — les champs de la fiche d'un cadran, la couleur d'un texte, la boîte d'un texte dans une page reprise — :
ils ont été avancés.
Puis une passe sur une copie figée de l'arbre de 2 h 45 (temps universel), de vingt-six suites : les essais sous Node
(`tests/test_editeur.py`), la table (`tests/test_elements.py`), la suite du lot (`tests/test_ui_apparence.py`) ; les
quinze suites de l'éditeur qui dessinent une face-avant, une vue ou leurs fiches (`test_ui_elements.py`,
`test_ui_vue_dessinee.py`, `test_ui_face_avant.py`, `test_ui_vue_reprise.py`, `test_ui_vue_apercu.py`,
`test_ui_vue_ecrans.py`, `test_ui_vue_style.py`, `test_ui_vue_web.py`, `test_ui_interface.py`, `test_ui_structures.py`,
`test_ui_graphes.py`, `test_ui_globales_ihm.py`, `test_ui_chemins.py`, `test_ui_ihm.py`, `test_ui.py`) ; et huit suites
du cœur, qui lit la table et écrit `panel.json` et `vue.json` (`test_vue_dessinee.py`, `test_face_avant.py`,
`test_vue_ecrans.py`, `test_vue_reprise.py`, `test_vue_apercu.py`, `test_vue_web.py`, `test_ihm.py`,
`test_globales_ihm.py`). 346 essais passent, un est sauté (il lui faut un écran et `openbox`), aucun n'échoue ; vingt
minutes.
L'arbre livré ne diffère de la copie figée que par la documentation, l'embarquement, et une vérification de plus dans
l'essai de la police, rejoué trois fois : une police que la machine a (JetBrains Mono), que la case nomme en premier
et avec laquelle le navigateur écrit bien. Sur lui :
`tests/test_embedded.py` et `tests/test_editeur.py` (5 essais) ; la suite du lot et celle de la table, rejouées sur
les ressources embarquées (`FILAIRE_DEV=0`, 20 essais) ; `tools/controles.sh`, sans remarque — zéro avertissement avec
g++ et clang++, les branches Windows contre le faux Windows, les en-têtes, ESLint, les essais sous Node, MinGW.

**Pas vérifié** : Edge ; un vrai Windows ; Firefox. **Aucune police de Windows** : la machine des essais n'a ni
`Segoe UI` ni `Consolas` — une police nommée y a été essayée avec une des siennes, une police absente avec un nom
inventé. La palette de couleurs du navigateur n'a pas été ouverte à la souris : l'essai lui donne sa valeur. Rien au
doigt, sur un écran tactile. Les 64 autres suites de l'éditeur et les autres suites du cœur n'ont pas été rejouées : le
lot ne touche ni au cœur ni au C++ du runtime. La chaîne complète (`tools/verifier.sh`) n'a pas été lancée.
**Limites.** Rien, sur la fiche, ne lie ces réglages à une valeur : griser un élément d'après un autre se fait dans le
diagramme, avec le nœud « Propriétés », arrivé depuis. Une police se nomme, et le programme n'en emporte pas le
fichier ; la fiche ne sait dire qu'une police manque que pour le PC où l'on dessine. Pas de souligné, pas de style de
trait pour une bordure, ni ombre ni dégradé. Le libellé n'a que la police et sa couleur : ni taille ni graisse à lui.
Un réglage resté sur un élément dont on a changé la forme, et que la forme nouvelle ne prend pas, reste dans le modèle
sans effet. L'encre prise d'office ne vaut que pour ce qui est écrit sur le fond réglé : le texte à côté d'un
interrupteur, la valeur à côté d'une barre gardent l'encre de la fenêtre. La fenêtre de bureau lit les mêmes clés, et
les dessine depuis le même jour (« la fenêtre de bureau d'une vue dessinée », plus haut).
**Choisi sans lui, et modifiable** : les décisions 147 à 166 de `docs/face-avant.md`. Les trois qui lui ont été dites
à 1 h 23 : « style » lu comme gras et italique ; une police nommée, sans fichier emporté ; des réglages qui portent sur
le corps de l'élément. Et celles qu'il n'a pas vues : le libellé a sa couleur, au-delà de l'annonce ; les lettres
choisissent leur encre sur un fond réglé ; chaque forme n'a que certains réglages ; le texte et le cadre d'une
face-avant se règlent ; la couleur d'un texte se choisit par son nom.

## Après la 0.62, pas encore dans une version : un panneau et des onglets dans une vue web

Deux phrases de sa demande du 28 décembre à 20 h 26 (temps universel) — « des tab ou l'on a des onglets du contenus »,
et « on pourrait également mettre plusieurs panels dans une vue aussi à la façon d'un labwindows/CVI » —, et le
quatrième des six lots qui lui ont été annoncés. La question qui change ce qu'on construit lui a été posée par une carte
le 29 décembre à 3 h 27 — ce qu'est un panneau : une zone fixe, une zone que l'on déplace, une fenêtre à part —, et le
lot annoncé à 3 h 28. Il n'avait répondu ni à l'une ni à l'autre quand la vue web a été faite (`docs/face-avant.md`, où
la carte et l'annonce sont en entier, et les décisions 220 à 245) ; **il a répondu à la carte à 10 h 36 : une zone
fixe**, ce qui était fait. Fait le 29 décembre, sans changer le numéro de version, **pour la vue web ; la face-avant
d'un VI a suivi le même jour** (section suivante) :
- **deux éléments qui en contiennent d'autres**, sous « Conteneurs » dans la palette : le **panneau** — un rectangle,
  son cadre, sa barre de titre s'il a un titre ; c'est la zone fixe, la réponse qu'il a choisie sur la carte — et les
  **onglets**, qui montrent un de leurs contenus à la fois, le premier au départ ;
- **on y pose à la souris** : un élément lâché sur un conteneur y entre — sur l'onglet que le canevas montre —, lâché
  sur le fond en sort ; « Dans » et « Onglet », dans sa fiche, « Sortir de… » et « Mettre sur l'onglet », au clic droit,
  font de même. Sa place se compte du coin de l'intérieur de son conteneur, qui le coupe à son bord : rien n'y défile ;
- **ce qui se fait d'un conteneur se fait de ce qu'il contient** : le déplacer, le griser, le cacher, le copier, le
  dupliquer, le supprimer, le mettre sur un écran. Un conteneur se pose dans un autre, huit au plus l'un dans l'autre ;
- **des onglets se règlent dans leur fiche** : en ajouter, les nommer, les déplacer, en supprimer un avec ce qui est
  posé dessus ; leur barre en haut, en bas, à gauche, à droite, ou cachée ;
- **une variable peut dire l'onglet montré**, comme pour l'écran montré : un nombre, son rang ; un texte, son nom ; une
  commande, que la fenêtre règle et que le diagramme écrit ; un indicateur, par lequel seul le diagramme choisit ;
- **un onglet caché vit encore** : ses éléments gardent leur valeur et la reçoivent, un graphe déroulant ses points ; un
  onglet qu'on quitte relâche ce qu'on y tenait. La touche Tab suit le dessin — la barre d'onglets, puis le contenu
  montré —, et l'ordre de tabulation se règle onglet par onglet ;
- **ranger en tient compte** : on aligne des éléments de conteneurs différents, chacun restant dans le sien ; un élément
  seul se centre dans son conteneur, et la ligne du menu le dit ;
- **l'état et l'apparence du troisième lot valent pour un conteneur** : ses lettres, son fond, sa bordure, « Grisé »,
  « Invisible » — et rien d'autre n'en passe à ce qu'il contient ;
- **« Reprendre la page à la main » et « Aperçu » connaissent les conteneurs** : dans la page écrite, un conteneur est
  une boîte qui contient celles de ses éléments ; l'aperçu change d'onglet comme le programme ;
- **le modèle** : le format 5 de `vue.ihm.json`, pour une vue qui a un conteneur et pour elle seule. Il reste une liste
  plate, où un élément dit ce qui le contient (`in`) et son onglet (`page`). **Les mesures de l'intérieur d'un conteneur
  sont écrites** (`docs/architecture.md`, § 4, « Panneau, onglets ») : elles ont été convenues avec la fenêtre de
  bureau, qui lit le même modèle ; les règles de la page le sont aussi (§ 6) ;
- **le cœur** (`src/view.cpp`) lit et contrôle ce qui contient quoi, et écarte en le disant ce qui ne tient pas — un
  conteneur inconnu, une boucle, un onglet inconnu. Ni le C++ du runtime ni le format des VI ne bougent ;
- **un exemple de plus, `DemoVueOnglets`** — le banc de mesure rangé dans un panneau et des onglets — et deux suites de
  plus, `tests/test_vue_conteneurs.py` (17 essais) et `tests/test_ui_vue_conteneurs.py` (25) : 48 exemples, 194 suites.
  L'aide (« Vue web ») et le mode d'emploi (`README.md`, « Un panneau, des onglets ») le disent, avec une capture
  (`docs/vue-onglets.png`).

**Vérifié** (le 29 décembre, sous Linux, Chromium) : le dessin a d'abord été regardé, sur les captures de scripts
jetables : une planche de panneaux et d'onglets — avec et sans titre, la barre d'onglets en haut, à gauche et en bas, un
panneau dans un onglet ; d'office puis réglés —, en clair et en sombre ; l'onglet « Vue web » pendant les gestes — des
onglets choisis, un élément tiré au-dessus d'un panneau puis lâché dedans, un cadre de sélection tracé dans le panneau —
(en clair), puis la vue et les fiches d'un panneau et d'onglets, en clair et en sombre ; l'aperçu (en sombre) ; la
fenêtre de l'exemple sur ses deux onglets (elle reste claire).
Les mesures de l'intérieur d'un conteneur, convenues avant d'être dessinées, sont lues par un essai sur quinze réglages
— le titre, la taille des lettres, la bordure, la place de la barre d'onglets — et comparées au pixel à ce qui est écrit
(`MESURES`, `tests/test_ui_vue_conteneurs.py`).
Les suites existantes que le lot touche ont été rejouées dans l'arbre, en trois passes. La première a montré ce que le
lot fait avancer ailleurs : quatre essais qui écrivent une vue au format d'après, la palette de l'onglet « Vue web »
écrite en entier, l'essai qui dessine chaque forme avec chaque réglage. La deuxième, une faute du lot : une règle de sa
feuille de style écrivait un raccourci avec `var()` puis une de ses propriétés longues, ce que le canevas perd — le
garde-fou posé avec le troisième lot l'a refusée (`test_le_canevas_a_toutes_les_regles_de_la_fenetre`) ; récrite. La
troisième — les sept suites de la vue web dans l'éditeur, 107 essais — est passée entière.
Puis une passe sur une copie figée de l'arbre de 5 h 17 (temps universel), outil ré-embarqué, de 91 suites, l'une après
l'autre : les 81 de l'éditeur (`tests/test_ui*.py`) — un exemple de plus entre dans l'arborescence de chacune —, et dix
du cœur, de la table et de l'outil (`test_api.py`, `test_embedded.py`, `test_editeur.py`, `test_elements.py`,
`test_vue_conteneurs.py`, `test_vue_dessinee.py`, `test_vue_ecrans.py`, `test_vue_web.py`, `test_vue_reprise.py`,
`test_vue_apercu.py`). 696 essais passent, un est sauté (il lui faut un écran et `openbox`), aucun n'échoue ; 45
minutes.
L'arbre livré ne diffère de la copie figée que par la documentation, l'embarquement, et une retouche faite pendant la
passe : un élément seul posé dans un conteneur s'y centrait, mais la ligne du menu disait encore « dans la fenêtre » ;
elle dit « Centrer en X dans son conteneur », l'aide et l'infobulle de « Aligner… » le disent, avec un essai sous Node
et une vérification dans la suite du lot. Sur lui : `tests/test_editeur.py` et `tests/test_embedded.py` (5 essais) ; les
essais de rangement d'une vue et d'une face-avant (4 essais) ; `tests/test_ui_vue_dessinee.py` en entier (25 essais) ;
les deux suites du lot et celle de la table, rejouées sur les ressources embarquées (`FILAIRE_DEV=0`, 54 essais) ;
`tools/controles.sh`, sans remarque — zéro avertissement avec g++ et clang++, les branches Windows contre le faux
Windows, les en-têtes, ESLint, les essais sous Node, MinGW.

**Pas vérifié** : Edge ; un vrai Windows ; Firefox ; rien au doigt, sur un écran tactile. La fenêtre de bureau les
dessine depuis le même jour (« la fenêtre de bureau d'une vue dessinée », plus haut). Les suites du cœur que le lot ne
touche pas n'ont pas été rejouées. La chaîne complète (`tools/verifier.sh`) n'a pas été lancée.
**Limites.** La face-avant d'un VI a ces éléments depuis (section suivante) ; pour une vue web : un panneau est une zone
fixe : celui qui se sert du programme ne le déplace ni ne le replie, et il ne s'ouvre pas dans sa propre fenêtre — les
deux réponses de la carte qu'il n'a pas choisies. Rien ne défile dans un conteneur. Un élément est sur un seul onglet ;
un onglet ne se grise ni ne se cache à lui seul, n'a pas d'icône, et des onglets ne se ferment, ne s'ajoutent ni ne se
réordonnent pendant l'exécution. `filaire` n'a pas de fonction qui change l'onglet : un script le fait par la variable
des onglets. Un conteneur ne prend pas de lui-même la taille de son contenu. Sur un fond réglé sombre, les libellés de
ce qu'un conteneur contient gardent l'encre de la fenêtre. Dans l'aperçu d'une page écrite à la main, la variable de
l'onglet montré varie avec les autres. Une vue qui a un conteneur ne s'ouvre pas dans l'outil d'avant.
**Choisi sans lui, et modifiable** : les décisions 220 à 245 de `docs/face-avant.md`. Celle que la carte lui demande :
le panneau est une zone fixe. Celles qui lui ont été dites à 3 h 28 : des onglets qu'on pose dans la vue, leur barre en
haut, en bas, sur un côté ou cachée, une variable qui dit l'onglet montré ; la vue web d'abord ; supprimer un panneau
supprime ce qu'il contient. Et celles qu'il n'a pas vues : un élément est sur un seul onglet ; ce qui dépasse est coupé,
et rien ne défile ; un conteneur neuf arrive derrière ce qui est dessiné ; huit conteneurs au plus l'un dans l'autre ;
l'ordre de tabulation réglé onglet par onglet ; « classeur », le nom donné à des onglets.

## Après la 0.62, pas encore dans une version : un panneau et des onglets sur la face-avant d'un VI

La seconde partie du quatrième lot. Sa demande du 28 décembre la veut — « l'idéal serait que tous cela soit sur les
differents types d'IHM » —, l'annonce du 29 décembre à 3 h 28 (temps universel) la plaçait — « La vue web d'abord, la
face-avant ensuite » —, et le message de 6 h 17 l'a dite commencée : « Je passe à la face-avant. » Il n'avait répondu ni
à la carte ni à ces messages quand elle a été faite (`docs/face-avant.md`, décisions 250 à 268). Fait le 29 décembre,
sans changer le numéro de version :
- **les deux conteneurs d'une vue, sur la face-avant** : un panneau et des onglets, au même dessin et aux mêmes mesures.
  En « Modifier », un clic droit sur la feuille les ajoute (« Ajouter un panneau », « Ajouter des onglets ») ; ils
  arrivent derrière ce qui est là, et passent derrière les éléments de la feuille, comme un cadre ;
- **on y pose à la souris, comme dans l'onglet « Vue web »** : un élément lâché sur un conteneur y entre — sur l'onglet
  qu'on voit —, lâché sur la feuille en sort ; « Dans » et « Onglet », dans sa fiche, « Sortir du panneau… » et « Mettre
  sur l'onglet », au clic droit, font de même. Tout élément s'y pose : celui d'une entrée, d'une sortie, d'une variable
  locale ou globale posée, un texte, un cadre, un autre conteneur — huit au plus l'un dans l'autre ;
- **ce qui se fait d'un conteneur se fait de ce qu'il contient** : le déplacer, le griser, le cacher, le supprimer.
  Supprimer un conteneur retire ce qu'il contient, et le dit : un décor est supprimé, une locale ou une globale quitte
  la face-avant, une entrée ou une sortie en est retirée et se remet par le menu de la feuille. Une seule annulation
  rend le tout ;
- **des onglets se règlent dans leur fiche** : en ajouter, les nommer, les déplacer, en supprimer un avec ce qui est
  posé dessus ; leur barre en haut, en bas, à gauche, à droite, ou cachée ;
- **une variable peut dire l'onglet montré** (« Variable de l'onglet montré ») : une de celles que la face-avant montre,
  un nombre — le rang, à partir de 0 — ou un texte — le nom. Une commande : un clic sur un onglet la règle, et la
  régler, à la main ou par le diagramme, change d'onglet. Un indicateur : seul le diagramme choisit, et la barre ne se
  clique pas tant qu'il tourne. Une valeur qui ne dit aucun onglet les laisse où ils sont ; une variable qui ne convient
  plus n'arrête rien, et la fiche la nomme avec sa raison ;
- **« Modifier » et « Utiliser » montrent le même onglet**, et ce que le diagramme a choisi pendant que la feuille
  n'était pas à l'écran s'y retrouve. Ce qu'un onglet cache ne se choisit pas : on ne déplace ni ne supprime ce qu'on ne
  voit pas ;
- **ranger et les flèches en tiennent compte**, comme dans une vue : chacun reste dans son conteneur, un élément seul se
  centre dans le sien ; « Remettre à sa place d'office » sort un élément de son conteneur ;
- **dans la fenêtre du programme**, quand cette face-avant est son IHM : un conteneur de la zone vient avec tout ce
  qu'il contient ; hors de la zone, ni lui ni rien de ce qu'il contient n'y est. Un onglet qu'on quitte rend le
  clavier ;
- **le modèle** : le format 48 des VI, pour un VI qui a un conteneur et pour lui seul — `in`, `page`, `pages`, `side`,
  `pageVar` (`docs/architecture.md`, § 4, « Un panneau, des onglets sur la face-avant »). Le format 46 est celui de la
  structure d'événements, le 47 celui du nœud « Propriétés ». Le cœur (`src/model.cpp`) écarte sans un mot ce qui ne
  tient pas ; le C++ du runtime ne bouge pas, et la page d'un programme n'a pas un module de plus ;
- **le dessin est commun** : ce qui dessinait les conteneurs d'une vue (`web/js/viewsheet.js`) est descendu dans
  `web/js/sheet.js`, que la face-avant et sa fenêtre ont déjà ; l'éditeur d'une vue et celui d'une face-avant ont les
  mêmes fonctions pour dire où est une boîte et quel conteneur un point vise ;
- **deux suites de plus**, `tests/test_face_conteneurs.py` (4 essais) et `tests/test_ui_face_conteneurs.py` (15) : 196
  suites. Ni exemple ni sujet d'aide de plus : l'aide (« Face-avant », « IHM du programme ») et le mode d'emploi
  (`README.md`, « Un panneau, des onglets », dans « Face-avant ») le disent, avec une capture (`docs/face-onglets.png`).

**Vérifié** (le 29 décembre, sous Linux, Chromium) : le dessin a d'abord été regardé, sur les captures de scripts
jetables : une face-avant à panneau et à onglets en « Utiliser », sur un autre onglet, puis en « Modifier » ; les gestes
— des éléments déposés dans un panneau et dans des onglets, la fiche d'onglets — ; enfin la scène de la capture du mode
d'emploi, en clair et en sombre, sans une erreur dans la console du navigateur.
Les quinze essais de l'éditeur ont été écrits et joués un par un ; la suite a passé trois fois de suite à treize essais,
puis à quinze. Les douze essais qui écrivent un VI « au format à venir » (49) ont été joués seuls : ils passent.
Puis une passe sur une copie figée de l'arbre de 7 h 17 (temps universel), outil ré-embarqué, de 100 suites, l'une après
l'autre : les 82 de l'éditeur (`tests/test_ui*.py`) et dix-huit du cœur, de la table et de l'outil
(`test_face_conteneurs.py`, `test_embedded.py`, `test_api.py`, `test_editeur.py`, `test_elements.py`,
`test_face_avant.py`, `test_ihm.py`, `test_globales_ihm.py`, `test_graphes.py`, `test_graphes_editeur.py`,
`test_variables.py`, `test_fenetre.py`, `test_vue_conteneurs.py`, `test_vue_dessinee.py`, `test_vue_ecrans.py`,
`test_vue_web.py`, `test_vue_reprise.py`, `test_vue_apercu.py`). 800 essais passent, un est sauté (il lui faut un écran
et `openbox`), trois échouent ; 53 minutes.
Les trois échecs disaient la même chose : trois essais d'avant le lot écrivent en entier le menu de la feuille
(`tests/test_ui_face_avant.py`, `tests/test_ui_globales_ihm.py`, `tests/test_ui_graphes.py`), qui a deux lignes de plus,
« Ajouter un panneau » et « Ajouter des onglets ». Avancés, et rejoués seuls dans l'arbre : ils passent.
L'arbre livré ne diffère de la copie figée que par ces trois attentes, la documentation, la capture, et sa scène dans
`tests/apercu.py` — jouée à part, par un script qui la reproduit : elle retire son projet « Atelier » et rend le projet
actif, pour que les captures qui suivent ne changent pas. Sur lui : `tools/controles.sh`, sans remarque — zéro
avertissement avec g++ et clang++, les branches Windows contre le faux Windows, les en-têtes, ESLint, les essais sous
Node, MinGW ; les deux suites du lot, celle de la table et `tests/test_embedded.py` sur les ressources embarquées
(`FILAIRE_DEV=0`, 35 essais).

**Pas vérifié** : Edge ; un vrai Windows ; Firefox ; rien au doigt, sur un écran tactile. Une face-avant ne va pas dans
une fenêtre de bureau. Les suites du cœur que le lot ne touche pas n'ont pas été rejouées. La chaîne complète
(`tools/verifier.sh`) n'a pas été lancée.
**Limites.** Celles d'une vue web, section précédente : un panneau est une zone fixe, rien ne défile dans un conteneur,
un élément est sur un seul onglet. Et, sur une face-avant : la variable de l'onglet montré se prend parmi celles que la
face-avant montre — une variable locale qui n'y est pas posée ne le dit pas — ; un conteneur passe derrière les éléments
de la feuille, qu'il ne couvre donc pas ; le clic droit dans un conteneur ouvre son menu, pas celui de la feuille : un
élément se pose sur la feuille, puis se dépose ; un conteneur ne se copie ni ne se duplique ; l'ordre de tabulation ne
se règle pas ; le nœud « Propriétés » ne lit ni n'écrit l'onglet montré : sa variable le fait. Aucun exemple ne montre
encore une face-avant à conteneurs. Un VI qui a un conteneur ne s'ouvre pas dans l'outil d'avant.
Trouvé en écrivant les essais, et laissé : dans le programme d'une IHM, une variable dont l'identifiant écrit à la main
est celui d'une locale du `main.cpp` généré (`page`) ne se compile pas ; l'éditeur, qui numérote ses identifiants (`v1`,
`v2`), n'en donne jamais de tel.
**Choisi sans lui, et modifiable** : les décisions 250 à 268 de `docs/face-avant.md`. Ce qui pèse le plus : la variable
de l'onglet montré, prise parmi celles que la face-avant montre, et nommée `pageVar` dans le fichier ; pour un
indicateur, la barre d'onglets qui ne se clique pas tant que le diagramme tourne ; supprimer un conteneur, qui retire de
la face-avant ses entrées et ses sorties au lieu de les sortir du conteneur ; un conteneur derrière les éléments de la
feuille ; pas d'exemple de plus.

## Après la 0.62, pas encore dans une version : une barre de menus dans une vue web

Une phrase de sa demande du 28 décembre à 20 h 26 (temps universel) — « il faudrait également pouvoir mettre un
menuBar(et pouvoir choisir de le mettre en haut, sur le coté etc...) » —, et le cinquième des six lots qui lui ont été
annoncés. La question qui change ce qu'on construit lui a été posée par une carte le 29 décembre à 8 h 23 — ce que fait
un article : écrire son nom dans une variable, agir comme un bouton, ou l'un ou l'autre au choix —, et le lot annoncé
dans la même minute. Il n'avait répondu ni à l'une ni à l'autre quand la vue web a été faite (`docs/face-avant.md`, où
la carte et l'annonce sont en entier, et les décisions 269 à 290) ; **il a répondu à la carte à 10 h 37, pendant qu'elle
se vérifiait : écrire son nom dans une variable**, ce qui était fait. Fait le 29 décembre, sans changer le numéro de
version, **pour la vue web ; la face-avant d'un VI a suivi** (plus bas) :
- **un élément de plus, la barre de menus**, sous « Décor » dans la palette, et au clic droit sur le fond : des menus,
  leurs articles, des séparateurs. Deux niveaux, sans sous-menus ; un menu sans article est lui-même un article ; deux
  cents lignes au plus par barre ;
- **elle se colle à un bord** (« Bord », dans sa fiche) : en haut, en bas, à gauche ou à droite de la fenêtre — ou de
  l'intérieur du panneau, des onglets où elle est posée. Couchée en haut et en bas, debout sur un côté, ses menus
  déroulés vers l'intérieur. C'est l'éditeur qui la colle et l'y garde — quand la fenêtre ou le conteneur change de
  taille, quand une autre barre arrive, quand ses lettres grandissent — ; le modèle n'en garde que la place et la
  taille. Plusieurs barres collées se partagent les bords dans l'ordre du dessin. Déplacée ou rallongée à la main, elle
  n'est plus collée : sa fiche le dit, et offre de la recoller ;
- **sa fiche règle une entrée à la fois** — un menu, un article, un séparateur : son titre, son nom, « Grisé », « Mène
  à » ; en ajouter, les déplacer, en supprimer. Le canevas déroule le menu qu'on règle, et un clic sur un titre ou sur
  une ligne, sur le canevas, le choisit ;
- **un article choisi écrit son nom dans une variable de texte**, la « variable de l'article choisi » de sa barre :
  c'est la première réponse de la carte, celle qu'il a choisie. Une commande, que le diagramme lit, puis vide pour
  attendre le choix suivant, ou que reçoit une structure d'événements ; deux barres peuvent régler la même ;
- **un article peut mener à un écran**, dans une vue qui en a plusieurs, comme un bouton d'écran : il ne se choisit pas
  quand il ne mène nulle part, et il est marqué sur l'écran qu'on voit ;
- **dans la fenêtre du programme**, un menu se déroule d'un clic, par-dessus tout ce que la fenêtre montre — la couche
  du dessus du navigateur, l'API Popover —, se retourne près d'un bord, et se parcourt au clavier : Tab s'arrête sur
  chaque titre ; les flèches, Entrée, Espace, Échap font ce qu'ils font dans une barre de menus de bureau (`menubar`,
  WAI-ARIA) ;
- **l'état et l'apparence du troisième lot valent pour une barre** : ses lettres, son fond, son trait, « Grisé »,
  « Invisible » ; ses menus déroulés les prennent avec elle ;
- **« Reprendre la page à la main » et « Aperçu » connaissent la barre** : dans la page écrite, c'est une boîte qui dit
  ses menus ; l'aperçu la joue comme le programme ; le script de la vue reçoit chaque choix (l'événement
  `filaire-menu`) ;
- **le modèle** : le format 6 de `vue.ihm.json`, pour une vue qui a une barre de menus et pour elle seule (`menus`,
  `dock`, `var`). **Les mesures de la barre et de ses menus sont écrites** (`docs/architecture.md`, § 4, « Barre de
  menus »), pour la fenêtre de bureau, qui lit le même modèle ; les règles de la page le sont aussi (§ 6) ;
- **le cœur** (`src/view.cpp`) lit les menus et écarte en le disant ce qui ne tient pas — une entrée sans nom ou mal
  nommée, un nom déjà pris dans sa barre, un sous-menu, un article qui mène à un écran inconnu. Il refuse une variable
  de l'article choisi qui n'est pas une commande de texte, et une barre de plus de deux cents lignes. Ni le C++ du
  runtime ni le format des VI ne bougent : l'article choisi arrive par le chemin d'un réglage ordinaire ;
- **un exemple de plus, `DemoVueMenus`** — un compteur que pilotent deux barres de menus, en haut et à gauche — et deux
  suites de plus, `tests/test_vue_menus.py` (21 essais) et `tests/test_ui_vue_menus.py` (20) : 49 exemples, 198 suites.
  L'aide (« Vue web ») et le mode d'emploi (`README.md`, « Une barre de menus ») le disent, avec une capture
  (`docs/vue-menus.png`) ;
- **corrigé au passage, un oubli du troisième lot** : enfoncé, un bouton dont le fond est réglé prend pour fond la
  couleur de son type, et ses lettres gardaient l'encre choisie pour son fond réglé. Elles prennent celle qui s'écrit
  sur les couleurs (`--on-color`, `web/style.css`), et un essai le tient (`tests/test_ui_apparence.py`).

**Vérifié** (le 29 décembre, sous Linux, Chromium) : le dessin a d'abord été regardé, sur les captures de scripts
jetables : la fenêtre de l'exemple, sa barre du haut puis sa barre de côté, un menu déroulé ; le canevas de l'onglet
« Vue web », la barre choisie et son menu déroulé, en clair et en sombre ; le diagramme de l'exemple ; puis la capture
du mode d'emploi, dans l'éditeur clair et dans l'éditeur sombre (le canevas y reste clair : la vue de l'exemple ne
demande pas de thème).
Les mesures de la barre et de ses menus, écrites pour la fenêtre de bureau, sont lues au pixel par la suite du lot : la
largeur d'un titre, la place et la taille d'une liste déroulée aux quatre bords, dans la fenêtre du programme et sur le
canevas (`tests/test_ui_vue_menus.py`).
En cours de route, les suites que le lot touche ont été rejouées dans l'arbre. Elles ont montré ce qu'un exemple de plus
fait avancer ailleurs — les listes d'exemples de `tests/test_api.py` et de `tests/test_ui_projets.py`, et la hauteur de
l'arborescence, dite plus bas —, et une faute du lot : un geste qui ne changeait rien récrivait pourtant la place d'une
barre collée — l'ordre de ses clés changeait dans le modèle — et comptait parmi les gestes qu'on annule ; la place n'est
plus écrite que là où elle change.
Puis une passe sur une copie figée de l'arbre de 10 h 18 (temps universel), outil ré-embarqué, de 102 suites, l'une
après l'autre : les 83 de l'éditeur (`tests/test_ui*.py`) — un exemple de plus entre dans l'arborescence de chacune —,
et dix-neuf du cœur, de la table et de l'outil (`test_vue_menus.py`, `test_embedded.py`, `test_api.py`,
`test_editeur.py`, `test_elements.py`, `test_vue_conteneurs.py`, `test_vue_dessinee.py`, `test_vue_ecrans.py`,
`test_vue_web.py`, `test_vue_reprise.py`, `test_vue_apercu.py`, `test_face_conteneurs.py`, `test_face_avant.py`,
`test_ihm.py`, `test_globales_ihm.py`, `test_graphes.py`, `test_graphes_editeur.py`, `test_variables.py`,
`test_fenetre.py`). 843 essais passent, un est sauté (il lui faut un écran et `openbox`), un échoue ; une heure.
L'échec : `test_coller_la_barre_a_un_bord`, de la suite du lot, qui passait jusque-là. Une barre collée en bas d'un
panneau, glissée là où elle est, doit se décoller ; la fiche lue juste après la disait encore collée. Rejoué en boucle,
les gestes et les dessins de la page datés : 4 échecs sur 30, et chaque fois le modèle avait bien changé — c'est l'essai
qui lisait la fiche d'avant le geste (« Ce que le travail a appris », « Une marque qui s'en va »). L'attente de l'essai
est corrigée, pas l'éditeur : aucun échec sur 30 ensuite, et les trois suites qui s'en servent, rejouées en entier dans
l'arbre, passent (`tests/test_ui_vue_menus.py`, `tests/test_ui_vue_conteneurs.py`, `tests/test_ui_vue_dessinee.py`, 70
essais).
L'arbre livré ne diffère de la copie figée que par la documentation, la capture et sa scène (`tests/apercu.py`), et
cette attente. Sur lui aussi : les deux suites du lot, celle de la table et `tests/test_embedded.py`, rejouées sur les
ressources embarquées (`FILAIRE_DEV=0`, 57 essais) ; `tools/controles.sh`, sans remarque — zéro avertissement avec g++
et clang++, les branches Windows contre le faux Windows, les en-têtes, ESLint, les essais sous Node, MinGW.

**Pas vérifié** : Edge ; un vrai Windows ; Firefox ; rien au doigt, sur un écran tactile. Un navigateur sans l'API
Popover n'a été joué qu'en retirant ses deux méthodes à Chromium (`test_sans_l_api_popover`). La fenêtre de bureau la
dessine depuis le même jour (« la fenêtre de bureau d'une vue dessinée », plus haut). Les suites du cœur que le lot ne
touche pas n'ont pas été rejouées. La chaîne complète (`tools/verifier.sh`) n'a pas été lancée.
**Limites.** La face-avant d'un VI a sa barre depuis (plus bas) ; pour une vue web : deux niveaux, sans sous-menus ;
deux cents lignes au plus par barre. Un article écrit son nom dans la variable de sa barre : il n'agit pas comme un
bouton, et n'a ni case cochée, ni icône, ni raccourci, ni lettre soulignée. Un diagramme qui relit la variable
à chaque tour la vide après l'avoir lue : un choix arrivé entre les deux — quelques microsecondes — serait perdu ; une
structure d'événements les reçoit tous. Rien ne grise, ne cache ni ne renomme un article pendant l'exécution. Une barre
couvre ce qui est sous elle, sans pousser les autres éléments ; c'est l'éditeur qui la colle à son bord : dans la
fenêtre du programme, elle garde la place que le dessin lui donne. Sur le canevas, et dans un navigateur sans l'API
Popover, le menu déroulé d'une barre posée dans un panneau ou des onglets est coupé au bord de celui-ci. Une vue qui a
une barre de menus ne s'ouvre pas dans l'outil d'avant.
**Choisi sans lui, et modifiable** : les décisions 269 à 290 de `docs/face-avant.md`, hors la 270, qui est sa réponse à
la carte. Ce qui pèse le plus : la boucle de l'exemple vide la variable de l'article choisi après l'avoir lue ; deux
barres peuvent régler la même ; la barre est un élément posé dans la fenêtre, qui couvre ce qui est sous elle, et que
l'éditeur colle à son bord ; plusieurs barres collées se partagent les bords dans l'ordre du dessin ; pas de
sous-menus ; la vue web d'abord, la face-avant d'un VI ensuite.

## Après la 0.62, pas encore dans une version : ces trois lots, réunis avec ce que `main` avait reçu

L'état et l'apparence, le panneau et les onglets, la barre de menus ont été écrits l'un sur l'autre, à partir du
deuxième lot, pendant que sa pull request attendait. Elle est dans `main` depuis le 29 décembre à 11 h 05 (temps
universel), et la structure d'événements depuis 11 h 24 : leurs quatre commits ont été reportés un par un sur ce `main`
(8a9009e), pour être remis ensemble. La fenêtre de bureau y est arrivée à 12 h 33, puis le nœud « Propriétés » à
13 h 08, pendant que l'arbre se rejouait : `main` (ae12a38) a été repris par une fusion, qui garde les deux côtés. Les
lots réunis : 51 exemples, 203 suites dont 86 de l'éditeur, 52 sujets d'aide, le format 48 des VI, le format 6 des vues.
Leur pull request (la 18) est dans `main` depuis 14 h 49.
- **Ce qui se recoupait** : les documents, les comptes et les listes d'exemples ; dans le code, les formats 46 et 48
  (`src/model.cpp`, `src/model.h`) et une ligne de l'aide, où les deux côtés restent. Le code de chaque commit a été
  comparé à celui d'avant le report : il n'y a que cela de différent ;
- **ce qui se rencontre** : un article choisi dans une barre de menus, un onglet qu'on montre règlent une variable ; une
  structure d'événements qui l'écoute les reçoit donc, un par un, sans que rien n'ait été écrit pour cela. Un essai le
  tient (`test_chaque_choix_est_un_evenement`, `tests/test_vue_menus.py`), et l'aide, la fiche d'une barre et le mode
  d'emploi le disent. `DemoVueMenus` garde sa boucle, qui relit la variable et la vide ;
- **la fenêtre de bureau ne dessinait pas ces trois lots** : elle lit le même modèle, et le designer venait d'y
  apprendre ce qu'elle ne savait pas montrer. À la fusion, une vue de bureau qui a un panneau, des onglets ou une barre
  de menus a été refusée, élément par élément — un cadre à leur place aurait montré une autre vue que celle qui est
  dessinée —, et l'état et l'apparence d'un élément ont été un avertissement, réglage par réglage. Elle dessine tout
  cela depuis le même jour, d'après les mesures que `docs/architecture.md` garde (« la fenêtre de bureau d'une vue
  dessinée », plus haut) : l'outil n'en refuse plus rien et n'en avertit plus ;
- **le nœud « Propriétés » règle ce que ces lots ajoutent à la fiche** : « Grisé », « Invisible », les lettres, le fond,
  la bordure, le titre d'un panneau, la barre des onglets sont des propriétés de plus, sans une ligne dans le nœud. Ce
  qu'il a fallu écrire est dans les pages (`web/js/sheet.js`, `web/js/viewsheet.js`) : un élément que le diagramme grise
  ou cache pendant qu'on s'en sert rend ce qu'on y tenait, et ne reprend pas le clavier ; un panneau, des onglets, une
  barre de menus sont refaits autour de ce qu'ils contiennent, qui n'en sait rien. « Dans », « Onglet » et le bord d'une
  barre de menus se lisent sans s'écrire. Et, dans une vue de bureau, un réglage écrit que sa fenêtre ne dessinerait pas
  est un avertissement sur le nœud (`docs/face-avant.md`, décisions 167 à 169) ; elle les dessine tous depuis. Sept
  essais de plus le tiennent, dans `tests/test_ui_proprietes.py` ;
- **un défaut de la 0.61, trouvé par l'essai des événements et corrigé** : un programme à IHM ne se compilait pas quand
  son VI principal avait une entrée ou une sortie nommée « page », « ihm », « assets » ou « pageCount » : `main()` se
  donne des variables de ces noms, et les déclare à côté de celles du VI. « page » est pourtant le nom qui vient pour
  l'onglet montré. `main()` prend maintenant un numéro pour les siennes quand le VI a pris le nom (`own`, dans `mainFile`,
  `src/codegen.cpp`) ; de même pour « error » et « code », qui se compilaient avec un avertissement. Un essai le tient,
  pour les trois sortes de programme (`test_des_variables_au_nom_de_celles_de_main`, `tests/test_ihm.py`).

**Vérifié** (le 29 décembre, sous Linux, Chromium). Avant la fenêtre de bureau, 117 suites rejouées sur une copie figée,
les 84 de l'éditeur et 33 du cœur et du runtime — 1 100 essais passent, un est sauté (il lui fallait `xvfb-run` et
`openbox`), aucun échec. Le C++ généré des 47 exemples de ce `main`, par son outil et par celui-ci, 911 fichiers
comparés : seule la page de la fenêtre (`fl_ihm_page.cpp`) change, dans les six programmes qui en ont une.
Puis, la fenêtre de bureau et le nœud « Propriétés » repris, une dernière passe sur une autre copie figée : 122 suites,
les 86 de l'éditeur et 36 du cœur et du runtime — 1 241 essais passent, deux échouent, dits plus bas. Les suites de ces
lots, rejouées sur les ressources embarquées : 12 suites, 181 essais, qui passent. `tools/controles.sh` : sans remarque.
Le C++ généré des 49 exemples de ce `main`, par son outil et par celui-ci, 959 fichiers comparés : seule la page de la
fenêtre change, dans les sept programmes qui en ont une.
**Pas vérifié** : ce que disent les sections qui précèdent — Edge, un vrai Windows, MSVC, Firefox. Deux essais de la
fenêtre de bureau échouent sur la machine de cette passe, sur `main` comme ici, aux mêmes valeurs :
`test_les_cadrans_et_les_niveaux` (un pixel de la colonne du thermomètre) et `test_les_grands_nombres_sont_en_gras` (le
compte des points d'un nombre en gras), dans `tests/test_vue_bureau.py`. Ces lots ne touchent pas à ce qu'ils mesurent :
ces deux essais comptent des points à l'unité près, et un poste sans carte graphique les pose un peu autrement. Leur
correction est venue avec la suite de la fenêtre de bureau (plus haut). Les autres suites n'ont pas été rejouées, et la
chaîne complète (`tools/verifier.sh`) n'a pas été lancée.

## Après la 0.62, pas encore dans une version : ses retours sur le nœud « Propriétés »

Demandé le 29 décembre à 13 h 24 (temps universel), un quart d'heure après l'entrée du nœud dans `main`, quand il l'a
exécuté sous son Windows : un ID par élément, obligatoire et donné d'office, à la place du texte affiché ; des mots plus
courts là où le nœud choisit ce qu'il vise ; une croix à côté de chaque ligne pour retirer celle-là ; un aspect propre
au nœud, différent pour une variable et pour un décor, qui dispense du mot « Propriétés ». L'aspect lui a été demandé
par une carte à trois dessins ; il a choisi « A. Un onglet à la couleur » à 13 h 32. `docs/face-avant.md` garde son
message, la carte et ce qui a été tranché (décisions 190 à 199). Fait le jour même, et dans `main` depuis 15 h 58 (la
pull request 20), sans changer le numéro de version, ni le format des fichiers :
- **un ID par élément** : un texte, un cadre, un panneau, des onglets d'une face-avant en ont un, toujours — « Texte1 »,
  « Cadre1 », « Panneau1 », « Onglets1 » d'office, qui se change en tête de leur fiche. Celui d'une commande ou d'un
  indicateur est le nom de sa variable, et le changer la renomme ; celui d'un élément d'une vue web était déjà son nom,
  et le champ s'appelle « ID » lui aussi ;
- **un ID changé n'oblige à rien reprendre** : un décor est visé par un numéro interne qui ne change pas ; quand c'est
  un élément d'une vue web, les nœuds qui le visent suivent dans tous les VI du projet, les VI fermés s'ouvrant pour
  cela, et Ctrl+Z dans la vue les ramène ;
- **le bloc** : l'ID de sa cible, et rien d'autre, derrière un onglet dont la couleur est celle du type de la variable,
  ou le gris d'un décor, et dont le pictogramme dit la sorte. Dans l'exemple `DemoProprietes`, le nœud d'une variable
  passe de 180 à 80 points de large, celui du texte de 250 à 60 ;
- **« Vise »** dit « Variable », « Variable globale », « Élément de la vue », « Décor » ;
- **une croix à côté de chaque ligne** dans la fiche, et « Retirer cette ligne » au clic droit : celle qu'on veut, où
  qu'elle soit, les autres gardant leurs fils. Tous les nœuds à lignes l'ont, pas seulement celui de l'IHM ;
- **dans le cœur** : la clé `name` d'un décor, donnée à la lecture quand elle manque, qu'elle ne convient pas ou qu'un
  autre l'a déjà ; les VI qui visent chaque élément d'une vue, dans ce que l'analyse dit à l'éditeur.

Vérifié : sous Linux, dans Chromium. Sur une copie figée, 96 suites — les 82 de l'éditeur, 14 du cœur et du runtime — :
832 essais passent, un est sauté (`xprop` manque à ce poste), trois échouaient. Les trois tenaient à l'essai : deux
écrivaient en entier un cadre et un texte sans leur ID (`tests/test_face_avant.py`, `tests/test_ihm.py`), le troisième
comptait les points des chiffres gras de la fenêtre de bureau, là où il fallait mesurer leur encre
(`tests/test_vue_bureau.py`) ; corrigés, ils passent. Puis des fautes posées exprès : 11 dans le cœur, toutes vues ; 75
dans le code neuf de l'éditeur, dont 18 ne l'étaient pas. Trois tenaient à des lignes qui ne servaient pas, retirées ;
les essais complétés voient les quinze autres. Les douze suites que ces derniers changements touchent, rejouées sur une
nouvelle copie : 134 essais, aucun échec, aucun saut. `tools/controles.sh` : sans remarque. Le code généré d'après les
diagrammes des 49 exemples, par l'outil d'avant et par celui-ci, est le même à l'octet près, sauf dans `DemoProprietes`,
où les commentaires et les messages nomment le décor par son ID ; dans les sept programmes à fenêtre, la page qu'ils
emportent a changé, et la description de la face-avant de trois d'entre eux porte les ID. Un `DemoProprietes` d'avant
ces retours, comme il en a un chez lui, ouvert par cet outil : le texte y a pris l'ID « Texte1 », le nœud qui le règle
aussi, et son fichier n'a pas changé d'un octet.

**Réuni avec les lots 3 à 5, puis avec la suite de la fenêtre de bureau**, entrés dans `main` pendant que ces retours
se vérifiaient : la pull request 18 à 14 h 49 (c0108ad), la 19 à 15 h 37 (848a413). Deux fusions, qui gardent les deux
côtés : seize fichiers avaient changé de part et d'autre, puis sept. Le raccord est avec les lots 3 à 5 : un panneau et
des onglets prennent leur ID comme un texte et un cadre ; le nœud qui les vise a leur pictogramme, et celui qui vise une
barre de menus le sien ; « Dans » et « Sortir de » nomment un conteneur par son ID ; une seule règle de nom vaut, dans
l'éditeur, pour un élément, un écran, un onglet et un article de menu (`isItemName`, `web/js/doc.js`). Les essais des
panneaux, des onglets et de l'apparence, qui écrivaient des décors sans ID, le donnent.

Rejoué après chaque fusion, sur une copie figée : 41 suites, 646 essais, puis 15 suites, 305 essais — le nœud, les
fiches, la vue web et sa fenêtre de bureau, le cœur. Tout passe, un essai étant sauté chaque fois (`xprop`), une fois
corrigés deux défauts des essais du nœud : deux constantes de même nom que celles d'un autre lot, qui les cachaient, et
une fiche lue avant d'être refaite. Dix-huit fautes posées exprès dans le raccord : trois ne se voyaient pas — un onglet
mal nommé que l'éditeur lit, ce que contient un conteneur d'une vue qui change d'ID, l'onglet que le canevas en
montrait. Deux essais de plus les voient (`tests/editeur.test.mjs`, `tests/test_ui_vue_conteneurs.py`), avec deux autres
fautes dans la règle des noms. `tools/controles.sh`, rejoué sur l'arbre réuni : sans remarque.

**Pas vérifié** : Edge ; son Windows, pour ce qui a changé ; MSVC ; Firefox. Le bloc, les fiches et les menus n'ont été
vus que dans Chromium, sous Linux, dans les deux thèmes. La passe complète des 203 suites et la chaîne complète
(`tools/verifier.sh`, cinq heures) n'ont pas été lancées sur cet état.
**Limites.** Un ID changé dans une vue web n'entraîne ni `perso.css` ni `perso.js`, qui le nomment dans leur texte. Un
modèle de vue changé hors de l'éditeur — à la main, par git — n'entraîne pas les nœuds : l'analyse signale ceux dont la
cible a disparu. Un nœud copié avant que sa cible change d'ID, puis collé après, vise l'ancien. Un ID n'admet ni accent
ni espace, sauf celui d'un élément lié à une variable, qui est le nom de cette variable. Un outil d'avant ouvre ces
fichiers sans rien dire, et n'y montre pas l'ID.
**Choisi sans lui, et modifiable** : les décisions 194 à 199 de `docs/face-avant.md`. Ce qui pèse le plus : l'ID d'un
élément lié à une variable est le nom de cette variable, plutôt qu'un second nom ; la croix, demandée pour ce nœud, vaut
pour tous les nœuds à lignes ; un VI fermé s'ouvre, modifié, quand un élément qu'il vise change d'ID ; la fiche d'une
vue web dit « ID » et non plus « Nom ».

## Après la 0.62, pas encore dans une version : une barre de menus sur la face-avant d'un VI

La seconde partie du cinquième lot. Sa demande du 28 décembre la veut — « l'idéal serait que tous cela soit sur les
differents types d'IHM » —, l'annonce du 29 décembre à 8 h 23 (temps universel) la plaçait — « La vue web et la
face-avant d'abord » —, et sa réponse de 10 h 37 vaut pour elle : un article écrit son nom dans une variable. Faite le
29 décembre, sans changer le numéro de version (`docs/face-avant.md`, décisions 291 à 299) :
- **la même barre que dans une vue** : ses menus, leurs articles, leurs séparateurs, son bord, le clavier, son état et
  son apparence, et la même fiche. En « Modifier », « Ajouter une barre de menus » est au clic droit sur la feuille ; la
  barre choisie déroule le menu qu'on règle, et un clic sur un titre ou sur une ligne le désigne. En « Utiliser », elle
  vit ;
- **l'article choisi écrit son nom dans une commande de texte de la face-avant** (« Variable de l'article choisi ») :
  une variable du VI, ou une variable globale. Cette commande n'a pas à se voir : une locale ou une globale qui n'est pas
  sur la face-avant y vient sans se montrer quand on la choisit, et s'en va avec la dernière barre qui la nomme ;
  « Remettre », au clic droit sur la feuille, la montre. « Créer sa variable » en fait une neuve, avec sa lecture sur le
  diagramme. Une variable qui n'est pas une commande de texte n'arrête rien : la fiche dit pourquoi elle ne reçoit rien ;
- **pendant que le VI tourne, chaque choix arrive au diagramme**, deux fois de suite le même aussi, et une structure
  d'événements les reçoit un par un ; quand il ne tourne pas, le choix règle la commande pour l'exécution suivante ;
- **des onglets que dit la même variable suivent l'article** : c'est ce qui tient lieu de « Mène à », une face-avant
  n'ayant pas d'écrans ;
- **elle se colle au bord de la fenêtre du programme** quand cette face-avant en est l'IHM — la zone que ses réglages lui
  donnent —, et au bord de l'intérieur d'un panneau, d'onglets. Sur la feuille d'un VI qui n'est pas l'IHM du programme,
  il n'y a pas de bord : la barre reste où on la pose, et sa fiche le dit. « Ajuster aux éléments » laisse leur place aux
  barres collées ;
- **le modèle** : le format 49 des VI, pour un VI dont la face-avant a une barre et pour lui seul — `menus`, `dock`,
  `menuVar` (`docs/architecture.md`, § 4, « Une barre de menus sur la face-avant »). Le cœur (`src/model.cpp`) écarte sans
  un mot ce qui ne tient pas ; le C++ du runtime ne bouge pas, et la page d'un programme n'a pas un module de plus ;
- **ce que les deux éditeurs font d'une barre est écrit une fois** : l'onglet « Vue web » avait ces gestes et cette
  fiche ; ils sont passés dans `web/js/menuedit.js`, dont la face-avant se sert aussi. Les suites de la vue web tiennent
  ce déplacement ;
- **son ID**, « Menu1 » d'office, comme tout décor depuis ses retours du 29 décembre (plus haut) : un nœud « Propriétés »
  la vise par lui, et règle pendant l'exécution son état et son apparence ; ses menus la font reconnaître dans la liste
  des cibles ;
- **deux suites de plus**, `tests/test_face_menus.py` (7 essais) et `tests/test_ui_face_menus.py` (13) : 205 suites. Ni
  exemple ni sujet d'aide de plus : l'aide (« Face-avant », « IHM du programme ») et le mode d'emploi (`README.md`, « Une
  barre de menus », dans « Face-avant ») le disent, avec une capture (`docs/face-menus.png`) ;
- **des défauts d'affichage d'avant ce lot, corrigés avec lui** : dans le thème sombre, les boutons de la fiche d'un
  élément d'IHM gardaient le gris du navigateur, sous une encre claire — ils sont maintenant ceux du reste de l'éditeur,
  dans les deux thèmes — ; un geste parti du centre d'un bouton rotatif, ou de son ouverture, choisissait le texte de
  ses graduations ; et, dans la page d'une vue web comme ici, un menu plus haut que la fenêtre en sortait quand la vue
  était agrandie, l'article où menait le clavier y restait hors de vue, et de très grandes lettres faisaient des
  articles plus hauts que ne le dit le format (`docs/face-avant.md`, décision 313).

**Vérifié** (le 29 décembre, sous Linux, Chromium). Réunie avec ses retours sur le nœud « Propriétés », 121 suites
jouées sur une copie figée, les 87 de l'éditeur et 34 du cœur et du runtime : 1 123 essais passent, un échoue, un essai
neuf dont la scène posait un champ sur la barre où il cliquait ; la scène corrigée, il passe. `tools/controles.sh` :
sans remarque. Les suites du lot et leurs voisines, rejouées sur les ressources embarquées : 13 suites, 173 essais, dont
un, neuf lui aussi, écoutait la page trop tard et manquait son premier réglage ; corrigé, rejoué cinq fois, il passe. Le
C++ généré des 51 exemples, 1 007 fichiers, par l'outil d'avant et par celui-ci : seule la page de la fenêtre change
(`fl_ihm_page.cpp`, dans les neuf exemples dont l'outil dessine la fenêtre). La feuille et la fiche regardées dans les
deux thèmes.

**Pas vérifié** : Edge ; un vrai Windows ; Firefox ; rien au doigt, sur un écran tactile. Une face-avant ne va pas dans
une fenêtre de bureau. Les 84 autres suites n'ont pas été rejouées, et la chaîne complète (`tools/verifier.sh`, cinq
heures) n'a pas été lancée.
**Limites.** Celles de la barre d'une vue web, dites plus haut : deux niveaux, deux cents lignes, un article qui écrit
son nom et ne fait rien d'autre, une barre qui couvre ce qui est sous elle. Et, sur une face-avant : pas de bord où se
coller sur la feuille d'un VI qui n'est pas l'IHM du programme ; une barre ne se copie ni ne se duplique ; elle vient
après les autres éléments dans l'ordre de tabulation ; pas d'exemple. Un VI qui a une barre de menus ne s'ouvre pas dans
l'outil d'avant.
**Choisi sans lui, et modifiable** : les décisions 291 à 299 de `docs/face-avant.md`. Ce qui pèse le plus : la commande
qui reçoit l'article n'a pas à se voir sur la feuille ; la barre ne se colle qu'à un bord de la fenêtre du programme ;
des onglets qui suivent l'article, à la place de « Mène à ».

## Après la 0.62, pas encore dans une version : un tableur et un arbre

Trois mots de sa demande du 28 décembre à 20 h 26 (temps universel) — « un tableurs, des tree » —, et le sixième des
six lots qui lui ont été annoncés. Annoncé le 29 décembre à 14 h 59, avec deux cartes : ce que montre et règle un
tableur, d'où viennent les branches d'un arbre. Il n'avait répondu ni aux cartes ni à l'annonce quand le lot a été
fait : il suit le choix conseillé de chacune, comme il le lui avait été dit (`docs/face-avant.md`, où les cartes sont en
entier, et les décisions 360 à 384). C'est aussi ce qu'il a choisi, le lendemain à 11 h 00. Fait le 29 décembre, sans
changer le numéro de version, dans une vue web et sur la face-avant d'un VI, et dans `main` depuis 19 h 08 (la pull
request 22) :
- **un tableur** montre une variable en lignes et en colonnes : un tableau de clusters — un élément par ligne, un champ
  par colonne —, un tableau simple, un tableau à deux dimensions, une matrice, un dictionnaire. Une commande en règle
  les cases, chacune selon son type, avec les touches d'un tableur du bureau ; elle ajoute, retire et déplace des
  lignes ; elle copie et colle des cases en échangeant du texte avec les tableurs du bureau. Un indicateur les montre,
  et l'on en choisit pour les copier ;
- **un arbre** est une forme d'un texte : la variable vaut le nom de la branche choisie. Ses branches sont dessinées dans
  la fiche, ou données en marche par un tableau de textes du diagramme, un chemin par branche. Un indicateur montre celle
  que le diagramme nomme ;
- **un geste, une valeur** : une case validée, une ligne ajoutée envoient le tableau entier, une fois, par le chemin de
  tout réglage ; une structure d'événements l'entend de même. Ce que le programme écrit pendant une saisie ne la
  dérange pas ;
- **seul ce qu'on voit est dessiné** : vingt mille lignes, vingt mille branches défilent comme vingt. Une case réglée
  renvoie pourtant toute la valeur : une seconde pour vingt mille lignes de douze colonnes, mesurée ici ;
- **la fiche** règle une colonne à la fois — son titre, sa largeur, ses décimales, cachée, sa place —, une branche à la
  fois ; un clic dans l'élément choisi, sur la feuille ou sur le canevas, désigne la colonne ou la branche, qu'elle
  cerne ;
- **l'aperçu et la page reprise à la main les connaissent** ; dans le programme simulé de l'aperçu, un tableau de
  clusters, qui n'avait pas de saisie, se règle par un tableur ;
- **le modèle** : le format 8 de `vue.ihm.json`, pour une vue qui a l'un ou l'autre et pour elle seule — le 7 est celui
  des VI de rappel. Le format des VI ne monte pas. **Leurs mesures sont écrites** (`docs/architecture.md`, § 4,
  « Tableur et arbre »), et la fenêtre de bureau les dessine d'après elles depuis le même jour (plus haut, « Le tableur
  et l'arbre ») ;
- **trois modules de plus** : `web/js/table.js` et `web/js/tree.js`, que la page d'un programme emporte ;
  `web/js/treeedit.js`, ce que les deux éditeurs font d'une branche. Le cœur (`src/view.cpp`) lit les branches, écarte en
  le disant ce qui ne tient pas, et lie la variable qui les donne. Le C++ du runtime ne bouge pas ;
- **un exemple de plus, `DemoVueTableur`** — un devis : un catalogue en arbre, trois tableurs — et trois suites de plus,
  `tests/test_vue_tableur.py` (12 essais), `tests/test_ui_vue_tableur.py` (21) et
  `tests/test_ui_vue_arbre.py` (14). L'aide (« Face-avant », « Vue web ») et le mode
  d'emploi (`README.md`, « Un tableur, un arbre ») le disent, avec deux captures (`docs/tableur.png`,
  `docs/vue-tableur.png`).

**Vérifié** (le 29 décembre, sous Linux, Chromium). 124 suites jouées sur une copie figée, les 89 de l'éditeur et 35 du
cœur et du runtime : 1 172 essais passent ; un a échoué, qui lisait dans l'aide deux phrases corrigées entre-temps : il
les suit, et passe. La fenêtre de bureau (`tests/test_vue_bureau.py`, 76 essais) avait été jouée juste avant, sur le
même C++. `tools/controles.sh` : sans remarque. Les suites du lot et leurs voisines, rejouées sur les ressources
embarquées : 15 suites, 187 essais. L'un d'eux y a lu une case avant que l'aperçu ne l'ait reçue — rejoué en boucle sous
charge, 7 fois sur 60, et la valeur arrive toujours, en moins d'un dixième de seconde — : il l'attend. Le C++ généré des
51 exemples d'avant, 1 007 fichiers, par l'outil de `main` et par celui-ci : le même, à la page embarquée près. La
fenêtre de l'exemple, le canevas et la fiche regardés dans les deux thèmes.

**Pas vérifié** : Edge ; un vrai Windows ; Firefox ; rien au doigt, sur un écran tactile ; copier et coller avec Excel
— fait depuis, le 30 décembre, sur son PC, depuis la fenêtre de bureau ; pas depuis la page.
Avec LibreOffice Calc 24.2 en français, sous Linux, cela a été essayé après la livraison, dans les deux sens et par le
vrai presse-papiers : les textes, les nombres à virgule, les milliers s'y retrouvent ; Calc remplace lui-même un saut de
ligne par une espace. Les 83 autres suites, celles du cœur et du runtime que le lot ne touche pas, n'ont pas été
rejouées ; la chaîne complète, `tools/verifier.sh`, non plus.
**Limites.** Un tableur montre une variable : ni formule, ni tri, ni filtre, ni couleur par case. Un tableau de clusters
commence vide, un VI n'en gardant pas de valeur initiale : le diagramme écrit ses premières lignes. Un cluster dans une
case s'y lit sans s'y régler ; un tableau de trois dimensions ou plus n'a pas de tableur. Rien ne s'annule dans la fenêtre
du programme. La case choisie, la branche ouverte n'arrivent au diagramme que par un geste, depuis le 30 décembre (plus
bas, « Ce qu'un tableur et un arbre disent au diagramme »). Un nœud « Propriétés » ne règle ni les colonnes ni les
branches, qui sont des listes. Une vue qui a un tableur ou un arbre ne s'ouvre pas dans l'outil d'avant.
**Choisi par lui**, le 30 décembre à 11 h 00, sur les deux cartes : un tableur montre les tableaux et les clusters du
diagramme, plutôt qu'une feuille de calcul à lui ; les branches d'un arbre viennent de sa fiche ou d'une variable.
**Choisi sans lui, et modifiable** : le reste des décisions 360 à 384 de `docs/face-avant.md`. Ce qui pèse le plus : le
diagramme reçoit le nom d'une branche, pas son titre ; les flèches choisissent aussitôt.

## Après la 0.62, pas encore dans une version : les VI de rappel

Demandé le 28 décembre à 20 h 26 (temps universel), dans le message qui demande d'enrichir les IHM — « Il serait bien
également de pouvoir associer une fonction de callback (un VI) au déclenchement d'un action sur le controle et / ou
récupérer les events dans une boucle event à la façon d'un labview » —, et choisi par lui le même jour à 20 h 45, après
la structure d'événements : « Les deux, la structure d'abord ». C'est le lot 4.3 de `docs/feuille-de-route.md`, pour
l'événement « la valeur a changé ». Annoncé le 29 décembre à 9 h 33, sans réponse. `docs/face-avant.md` garde l'annonce
et ce qui a été tranché (décisions 320 à 343). Dans `main` depuis le 29 décembre à 20 h 52 (temps universel), sans
changer le numéro de version :
- **« Au changement »**, un champ de la fiche d'une commande, sur la face-avant comme dans la vue web : il reçoit un VI
  du projet, que l'IHM appelle à chaque geste. « Nouveau VI… » en crée un, ses entrées déjà lues sur son
  diagramme. Une barre de menus, des onglets l'ont aussi : leur VI reçoit l'article choisi, l'onglet montré ;
- **ce que le VI reçoit** se dit par le nom de ses entrées : la source, la valeur, celle d'avant, l'instant ; aucune
  n'est obligatoire, et une entrée de type texte reçoit toute valeur ;
- **trois blocs**, ceux de LabWindows/CVI : « Exécuter l'IHM » attend les gestes et appelle leurs VI, « Traiter les
  événements » appelle ce qui attend et rend la main, « Quitter l'IHM » rend la main avec un code ;
- **dans le runtime** (`fl_events.h`) : la table des VI de rappel, qui a sa file parmi celles des structures
  d'événements ; un seul fil exécute l'IHM à la fois, et les VI s'y suivent dans l'ordre des gestes ; un bouton armé
  enfoncé le temps du sien ; une erreur qui remonte au diagramme ;
- **dans le cœur** : la clé `on` d'un élément, le format 50 des VI et le format 7 des vues, pour qui l'a et pour lui
  seul ; ce que l'analyse refuse et signale, chaque message menant à son élément ; un source de plus dans le programme,
  `fl_callbacks.cpp`, une fonction par commande et leur table. Le code généré pour les programmes sans VI de rappel n'a
  pas bougé d'un octet ;
- **dans l'éditeur** : une commande qui a un VI de rappel tient au VI sans aucun nœud, celle d'une vue web au VI
  principal ; l'arborescence range les VI de rappel sous le VI dont l'IHM les appelle ; un VI renommé est suivi ; le
  sujet « VI de rappel » de l'aide, le cinquante-troisième ;
- **un exemple**, `DemoRappels` : une alimentation de laboratoire dont le diagramme principal n'attend que par
  « Exécuter l'IHM ».

Vérifié : 164 suites avant de réunir ce lot avec la barre de menus d'une face-avant, 1 944 essais passés et 7 échecs,
compris un à un : un vrai défaut, corrigé (ouvrir un VI changeait le cadre affiché de sa structure d'événements), et six
qui tenaient à l'essai ou au poste ; puis les 49 suites que la réunion touche, 626 essais passés et 2 échecs, dans
l'essai tous les deux, corrigés et rejoués. De onze de ces 49 suites, qui ne parlent pas d'IHM, seul l'essai du format à
venir a été rejoué. 216 fautes ont été posées une à une, 122 dans l'éditeur et 94 dans le cœur, toutes vues une fois les
essais complétés ; 26 autres se rejouent à chaque passe des essais du runtime. Le code généré des 51 exemples d'avant
est celui de `main`, à la copie de `fl_events.h` près, dans `DemoEvenements`. `DemoRappels`, compilé par MinGW-w64,
s'exécute sous Wine. La fiche et l'exemple ont été regardés en clair et en sombre. `tools/controles.sh` ne signale rien.

**Réuni avec le tableur et l'arbre**, entrés dans `main` à 19 h 08 pendant que ce lot attendait : les deux ont leur VI
de rappel comme toute commande, sans une ligne de code de plus. Pour un tableur, la valeur est le tableau entier, à
chaque case validée ; pour un arbre, le nom de la branche. Trois essais le tiennent, dans le programme et dans les deux
éditeurs. Les 57 suites que la réunion touche, 31 de l'éditeur et 26 du cœur et du runtime, jouées sur une copie figée :
895 essais passent ; un a échoué, dans l'essai — il écrivait une vue « au format à venir » avec le format 8, celui du
tableur à présent —, corrigé et rejoué. `tools/controles.sh` : sans remarque.

**Pas vérifié** : Edge ; un vrai Windows ; MSVC ; Firefox ; une passe complète des 211 suites (`tools/verifier.sh`).
**Limites.** Un seul événement dans ce lot, la valeur changée ; le clic, la touche et le focus ont suivi (la section
d'après). La fermeture de la fenêtre n'appelle rien : elle rend la main. Rien n'est appelé tant que le diagramme
n'exécute pas l'IHM : c'est signalé. Les VI s'exécutent l'un après l'autre dans le fil qui l'exécute ; la file garde
4 096 gestes, et le plus ancien s'efface au-delà sans que rien ne le dise. Un VI de rappel ne voit pas les variables du
VI principal : il passe par une variable globale, ou par un nœud « Propriétés ». Il ne rend rien, et ne peut donc pas
refuser un geste. Le nom d'une entrée mal écrit n'est pas signalé : elle garde sa valeur initiale. Une page écrite à la
main n'appelle rien, l'aperçu d'une vue non plus. **Choisi sans lui, et modifiable** : tout, au-delà de sa phrase et de
sa carte — les décisions 320 à 343 de `docs/face-avant.md`. Ce qui pèse le plus : des entrées reconnues à leur nom ; des
VI appelés seulement quand le diagramme exécute l'IHM, un à la fois ; « Quitter l'IHM », qui ne ferme pas la fenêtre ;
pas de VI de rappel pour la fermeture.

## Après la 0.62, pas encore dans une version : les gestes sur un élément

La suite du lot 4.3 de `docs/feuille-de-route.md`, sur la même phrase du 28 décembre — « associer une fonction de
callback (un VI) au déclenchement d'un action sur le controle et / ou récupérer les events dans une boucle event » — et
dans la même annonce du 29 à 9 h 33 : « Le clic, la touche et le focus viendront après ». `docs/face-avant.md` garde ce
qui a été tranché (décisions 344 à 358). Fait le 29 décembre, sans changer le numéro de version :
- **cinq gestes** — clic, double clic, touche, focus reçu, focus perdu — sur n'importe quel élément d'une IHM : une
  commande, un tableur, un arbre, un graphe, et aussi un texte, une image, un panneau ; les trois premiers dans toute la
  fenêtre aussi ;
- **dans une structure d'événements** : un cadre les attend, à côté des valeurs changées ; il lit de quel élément il
  s'agit, le geste en un mot, l'endroit d'un clic, la touche ;
- **par un VI de rappel** : la fiche d'un élément a « Au clic », et sous « Autres événements… » « Au double clic », « À
  une touche », « Au focus reçu », « Au focus perdu » ; « Nouveau VI… », dans la liste, crée le VI avec les entrées que
  son événement remplit ;
- **dans la page** (`web/js/gestures.js`) : le programme dit ce qu'il attend, et rien d'autre ne s'annonce ; un geste
  part après ce qu'il a réglé, et vaut pour l'élément, puis pour ce qui le contient. La fenêtre de bureau
  (`desktop_transport.cpp`) fait de même, et la face-avant d'un VI exécuté dans l'éditeur ;
- **dans le cœur** : le format 51 des VI et le format 9 des vues, pour qui s'en sert et pour lui seul ; ce que l'analyse
  refuse, et le geste qui ne viendra jamais, qu'elle signale. Le code généré pour les programmes sans geste n'a pas
  bougé d'un octet ;
- **un exemple**, `DemoGestes` : un robot sur un plan ; un clic l'envoie là où l'on clique, un double clic le ramène au
  centre, les flèches du clavier le déplacent.

Vérifié : 137 fautes posées une à une — 73 dans l'éditeur et la page, 41 dans le cœur, 23 dans la fenêtre de bureau —,
toutes vues une fois les essais complétés. Puis les 91 suites de l'éditeur, 705 essais, sur une copie figée : 700
passent, et cinq ont échoué, compris un à un. Deux écrivent en entier les champs d'une fiche, mis à jour ; un mot-clé du
lot changeait l'ordre d'une recherche, retiré ; un essai lisait une borne pendant que le diagramme se redessinait,
corrigé ; le cinquième a montré un petit défaut de `main`, corrigé, et un essai le tient : l'aperçu d'une vue, ouvert
avant que sa feuille de style soit lue, se rechargeait une fois pour rien (`web/js/preview.js`). Le C++ que Filaire
écrit pour les 53 exemples d'avant est celui de `main` ; seuls changent les fichiers du runtime copiés à côté (la page,
`panel_*`, `fl_events.h`, `desktop_transport.cpp`). `DemoGestes`, compilé par MinGW-w64, s'exécute sous Wine ; de vrais
clics et de vraies touches du système (`xdotool`) ont été essayés dans la fenêtre de bureau. Les fiches et l'exemple ont
été regardés en clair et en sombre. `tools/controles.sh` : sans remarque.

**Réuni avec le tableur et l'arbre de la fenêtre de bureau**, entrés dans `main` à 21 h 25 (temps universel) : un clic,
un double clic, une touche, le clavier qui vient et s'en va s'y annoncent comme dans la page ; un essai y joue les mêmes
gestes, puis de vrais événements du système. Rejouées sur l'arbre réuni, figé : 30 suites du cœur, du runtime et de la
fenêtre de bureau, 770 essais. 768 passent ; un a échoué, dans l'essai — il écrivait une vue « au format à venir » avec
le format 9, celui de ce lot —, et un a été sauté, faute de `xprop`. L'un corrigé et l'outil installé, les deux
passent ; de même les 31 essais du tableur et de l'arbre de cette fenêtre, les 11 de l'aperçu, et l'essai du format à
venir de onze autres suites. De l'éditeur, quatre suites ont été rejouées en entier après cette réunion, qui n'y touche
que l'aide et ce que le designer dit de la fenêtre de bureau.

**Pas vérifié** : Edge ; un vrai Windows ; MSVC ; Firefox ; un écran tactile ; une passe complète des 214 suites
(`tools/verifier.sh`).
**Limites.** Ni le clic droit, ni la souris qui entre, sort ou passe, ni la molette. La fenêtre entière n'a pas de VI de
rappel : une touche frappée où que ce soit se reçoit par une structure d'événements. Un élément grisé n'annonce rien ;
une page écrite à la main, l'aperçu d'une vue non plus. L'accent en attente d'une lettre (^, ¨) ne se dit pas.
**Choisi sans lui, et modifiable** : tout, au-delà de sa phrase et de sa carte — les décisions 344 à 358 de
`docs/face-avant.md`. Ce qui pèse le plus : un geste qui vaut aussi pour ce qui contient l'élément ; les touches que le
programme prend au navigateur ; un texte qui prend la souris dès qu'on en attend un clic.

## Après la 0.62, pas encore dans une version : le nœud « Méthode » de l'IHM

La fin du lot 4.3 de `docs/feuille-de-route.md`, sur la même phrase du 28 décembre — « l'équivalent d'un noeud de
propriétés / invoke nodes » — et dans l'annonce du 29 à 9 h 33 : « puis le nœud « Méthode » ». `docs/face-avant.md`
garde ce qui a été tranché (décisions 400 à 417). Fait le 30 décembre, sans changer le numéro de version :
- **un nœud**, « Méthode d'un élément », famille « IHM » : il vise ce que vise « Propriétés », ou la fenêtre, et lui
  fait faire une chose — « Donner le clavier », « Remettre à la valeur initiale », « Effacer le graphe », « Montrer une
  ligne », « Mettre au premier plan », « Fermer la fenêtre » ;
- **dans le programme** : un ordre part avec l'état que lit la fenêtre, après les valeurs et les réglages écrits avant
  lui, une fois. La page d'une face-avant, celle d'une vue dessinée, la fenêtre de bureau et la face-avant d'un VI
  exécuté dans l'éditeur lui obéissent de même ;
- **un champ qui a le clavier suit le programme**, dans toutes les IHM, avec ou sans ce nœud : il montre la valeur que
  le diagramme y écrit, sauf ce qu'on est en train d'y taper. Il gardait jusque-là son ancien texte tant qu'il avait le
  clavier. De même, une glissière et un bouton rotatif qu'on lâche montrent la valeur que le diagramme y a mise pendant
  qu'on les tenait ;
- **la fenêtre** : le diagramme la ferme par le chemin de la croix ; sous Windows, il la remet devant les autres, même
  réduite, sans l'y épingler. Une page que le navigateur ne laisse pas se fermer ne retient pas le programme ;
- **dans le cœur** : le format 52 des VI, pour qui a ce nœud et pour lui seul ; ce que l'analyse refuse et ce qu'elle
  signale. La table des éléments (`resources/ihm.elements.json`) dit les méthodes, leurs entrées et à quoi elles
  s'adressent ;
- **un exemple**, `DemoMethodes` : une remarque tapée s'ajoute à un carnet, qui montre sa dernière ligne ; le champ se
  vide et garde le clavier ; un bouton efface le graphe, un autre remet la fenêtre devant après trois secondes, un autre
  la ferme.

Vérifié : 151 fautes posées une à une — 63 dans l'éditeur et la page, 39 dans le cœur, 37 dans la fenêtre de bureau, 12
dans ce qui ne vaut que sous Windows. Les essais en ont d'abord vu 102. Les autres ont fait compléter les essais, qui
ont montré deux défauts de la page, corrigés : une glissière ou un bouton rotatif tenus pendant que le diagramme y
écrivait gardaient, une fois lâchés, l'ancienne valeur ; « Montrer une ligne » se perdait pour un tableur d'un onglet
qu'on avait quitté. Reposées, avec quinze de plus sur le code corrigé, elles sont toutes vues, sauf quatre : deux ne
changent rien, deux font attendre un ordre une demi-seconde au plus à la fenêtre de bureau.

Sur des copies figées : les 92 suites de l'éditeur, 729 essais, avant ces deux corrections ; 726 passent. Deux des trois
autres tenaient à l'essai, corrigés ; le troisième (`tests/test_ui_dll.py`, une fonction glissée de l'arbre) échoue
parfois, dans `main` aussi. Après elles, les 24 suites de l'éditeur qu'elles touchent, avec les essais complétés, et
celle des ressources embarquées : 368 essais, tous passent. Trente suites du cœur, du runtime et de la fenêtre de
bureau, 835 essais : 829 passent ; les six autres tenaient à l'essai, et passent une fois corrigés. Le C++ que Filaire
écrit pour les 54 exemples d'avant est celui de `main` ; seuls changent les fichiers du runtime copiés à côté. Sous
Wine, avec MinGW-w64 : `DemoMethodes` joué comme par sa page, et la fenêtre du navigateur, puis celle de bureau, qui
repassent devant celle d'un autre programme. Le nœud, sa fiche et l'exemple ont été regardés en clair et en sombre.
`tools/controles.sh` : sans remarque.

**Pas vérifié** : Edge ; un vrai Windows, et le refus qu'il peut opposer à un programme qui demande le clavier, joué
seulement contre un faux ; MSVC ; Firefox ; un écran tactile ; une passe complète des 217 suites (`tools/verifier.sh`).
**Limites.** Six méthodes : ni choisir une ligne ou une branche, ni montrer un article, ni dérouler un menu, ni poser le
curseur dans un texte. Le diagramme ne sait pas quand la fenêtre a obéi. Une page écrite à la main ne se vise que comme
fenêtre ; l'aperçu d'une vue ne joue pas le diagramme. La fenêtre d'un navigateur ne se met au premier plan que sous
Windows, et pas quand sa page s'est ouverte dans le navigateur par défaut. L'outil d'avant ce lot dit trop récent un VI
qui a ce nœud.
**Choisi sans lui, et modifiable** : tout, au-delà de sa phrase — les décisions 400 à 417 de `docs/face-avant.md`. Ce
qui pèse le plus : un champ qui a le clavier et suit le programme, dans toutes les IHM ; un nœud sans sortie, qui
n'attend pas ; remettre un panneau sans changer d'onglet.

## Après la 0.62, pas encore dans une version : ce qu'un tableur et un arbre disent au diagramme

Le début du lot 4.4 de `docs/feuille-de-route.md`, annoncé le 30 décembre à 1 h 54 (temps universel) : « ce que le
tableur et l'arbre ne disent pas encore au diagramme ». `docs/face-avant.md` garde l'annonce et ce qui a été tranché
(décisions 418 à 431). Fait le même jour, sans changer le numéro de version :
- **quatre gestes de plus**, pour la structure d'événements et pour les VI de rappel : « case changée » et « case
  choisie » d'un tableur, « branche ouverte » et « branche refermée » d'un arbre ;
- **dans un cadre**, trois bornes : la ligne (`L`), la colonne (`C`) et le nom (`n`), celui de la colonne ou celui de la
  branche. La ligne et la colonne sont des rangs dans la valeur de la variable, à partir de 0, quoi que la fiche cache
  ou déplace. **Dans un VI de rappel**, trois entrées, reconnues à leur nom ;
- **un événement par case** : coller quatre cases en fait quatre, et seulement celles dont la valeur n'est plus la
  même ; au-delà de mille d'un coup, un seul. Ajouter, retirer, déplacer une ligne n'en change aucune : c'est
  « changement », comme avant ;
- **dans l'éditeur** : le menu « Attendre un geste… » les range à part, et n'y offre que les tableurs, ou que les
  arbres, de l'IHM ; la fiche d'un tableur et celle d'un arbre montrent leurs deux champs d'emblée ; la vérification
  signale celui qui ne viendra jamais ;
- **partout de même** : la fenêtre d'une face-avant, une vue web dessinée, sa fenêtre de bureau, un VI exécuté dans
  l'éditeur ;
- **dans le cœur** : le format 53 des VI et le format 10 des vues, pour qui se sert d'un de ces gestes et pour lui
  seul ;
- **un exemple**, `DemoCases` : le relevé de cinq cotes, dont une mesure tapée ne fait contrôler que sa ligne ; un arbre
  de pièces, dont les cotes ne sont lues qu'à la première ouverture.

Trois défauts trouvés en le faisant, plus anciens que lui, et corrigés. La case choisie d'un tableur se perdait quand un
nœud « Propriétés » lui écrivait un réglage : son dessin refait repartait sans elle. Dans l'éditeur, une bibliothèque
qui s'enregistrait pendant qu'on était revenu au diagramme fermait la case où l'on tapait une valeur, et lâchait le bloc
qu'on tirait ; c'est ce qui faisait échouer parfois `tests/test_ui_dll.py`. Et l'instant d'un événement, calculé au
moment où le diagramme le prend, pouvait être d'une milliseconde trop grand, et différer d'une case à l'autre d'un même
collage : il se compte maintenant depuis le départ du compteur.

Vérifié : 54 fautes posées une à une — 24 dans la page, 17 dans l'éditeur, 13 dans la fenêtre de bureau —, toutes vues,
deux d'entre elles après avoir complété les essais. Un même scénario de 84 gestes, joué dans la page et dans la fenêtre
de bureau, y donne les mêmes 112 annonces, dans le même ordre.

Sur des copies figées : les 93 suites de l'éditeur, 746 essais ; 742 passent. Deux des quatre autres tenaient à des
listes que le lot allonge ; deux échouaient au hasard, depuis plus longtemps que lui — la console lue avant que le
programme ait fini d'écrire, un fichier de projet que l'essai vidait avant de le récrire pendant que l'éditeur le
vérifiait. Corrigés, ils passent. Trente-deux suites du cœur, du runtime et de la fenêtre de bureau, et l'essai du
format de onze autres : 859 essais, 858 passent. Le dernier, une fenêtre de bureau jouée sous Wine, ne s'ouvrait pas
après certains autres essais : ce Windows gardait l'écran de la première commande qui l'avait fait démarrer, et celle-ci
n'en avait pas. L'essai le fait maintenant repartir, et passe dans l'ordre qui échouait. Le C++ que Filaire écrit pour
les 55 exemples d'avant ne change pas, à part les fichiers du runtime copiés à côté. Sous Wine, avec MinGW-w64 :
`DemoCases` joué comme par sa page. L'exemple a été regardé en clair et en sombre. L'instant des événements, corrigé
après ces passes, a son essai, mille cases collées d'un geste : il échoue cinq fois sur cinq avec l'ancien calcul. Les
suites qui se servent de ces événements, rejouées avec le nouveau, 342 essais, sous Linux, sous Wine et dans une fenêtre
de bureau : tous passent. `tools/controles.sh` : sans remarque.

**Pas vérifié** : Edge ; un vrai Windows ; MSVC ; Firefox ; un écran tactile ; une passe complète des 219 suites
(`tools/verifier.sh`).
**Limites.** Le diagramme n'apprend pas quelle ligne a été ajoutée, retirée ou déplacée ; il ne refuse pas une saisie ;
il ne lit ni ne règle la case choisie autrement que par ce geste. Taper très vite, une touche et la valeur qu'elle règle
peuvent arriver dans l'ordre inverse de la frappe, comme pour tout champ. L'outil d'avant ce lot dit trop récent un VI,
une vue qui se sert d'un de ces gestes.
**Choisi sans lui, et modifiable** : tout, au-delà de l'annonce — les décisions 418 à 431 de `docs/face-avant.md`. Ce
qui pèse le plus : un événement par case ; une ligne ajoutée qui ne change aucune case ; la case choisie annoncée à la
fin du geste.

## Après la 0.62, pas encore dans une version : un élément reçu sur un fil

La fin du lot 4.4 de `docs/feuille-de-route.md`, dans l'annonce du 30 décembre à 1 h 54 (temps universel) : « viser un
élément par son ID sur un fil, pour qu'un même sous-VI serve à plusieurs ». `docs/face-avant.md` garde ce qui a été
tranché (décisions 432 à 442). Fait le même jour, sans changer le numéro de version :
- **une cible de plus** pour « Propriétés » et pour « Méthode », « Un élément reçu sur un fil » : le nœud prend une
  entrée « ID » dans son en-tête, un texte. L'ID d'un élément de l'IHM, ou le nom d'une variable qu'elle montre : ce que
  donnent déjà `source` dans un cadre et à l'entrée d'un VI de rappel ;
- **de n'importe quel VI** : une boucle qui compose les ID, un sous-VI qui les reçoit, un seul VI de rappel pour tous.
  « Créer un sous-VI » prend un tel nœud ;
- **la sorte d'élément attendue**, facultative : le nœud n'offre alors que ce qu'elle a ;
- **un ID que rien ne porte** est une erreur (−22), qu'une gestion d'erreur reçoit ; un texte vide ne vise rien ; un
  réglage que l'élément n'a pas ne change rien ;
- **dans l'éditeur** : une constante câblée sur « ID » propose les ID des IHM du projet, et suit l'élément qu'on
  renomme ; la vérification signale celle qui ne nomme rien ;
- **partout de même** : une face-avant, une vue web dessinée, sa fenêtre de bureau, un VI exécuté dans l'éditeur. Ni la
  page ni la fenêtre n'ont changé : l'élément reçoit ce qu'il recevait d'une cible fixe ;
- **dans le cœur** : le format 54 des VI, pour qui a un tel nœud et pour lui seul ; un en-tête du runtime,
  `fl_elements.h`, et une table, `fl_elements.cpp`, dans les seuls programmes qui en ont besoin ;
- **un exemple**, `DemoVoies` : un banc de huit voies, qu'une boucle prépare, qu'un seul VI de rappel surveille, et
  qu'un autre remet à zéro.

Un défaut trouvé en relisant, et corrigé avec son essai avant de livrer : une variable globale que montre une page
écrite à la main n'a pas d'élément, et son nom, que « source » donne, arrêtait le programme sur l'erreur −22.

Vérifié : 56 fautes posées une à une — 11 dans `fl_elements.h`, 24 dans l'éditeur, 21 dans le cœur —, toutes vues, sept
d'entre elles après avoir complété les essais. Le programme de `DemoVoies` joué comme par sa page, sous Linux, puis sous
Wine avec MinGW-w64, accents compris. Une fenêtre de bureau à l'écran, au vrai clavier et à la vraie souris : deux
glissières préparées par une boucle, celle qu'on règle colorée par un VI de rappel, le clavier donné à celle dont on
tape l'ID. Le C++ que Filaire écrit pour les 56 exemples d'avant ne change pas d'un octet. L'exemple a été regardé en
clair et en sombre.

Sur des copies figées : les 94 suites de l'éditeur, 756 essais ; 753 passent, et les trois autres ont montré les deux
défauts de la section suivante ; corrigés, ils passent. Quarante-cinq suites du cœur, du runtime et de la fenêtre de
bureau, et l'essai du format de onze autres : 1 020 essais, 1 019 passent. Le dernier a montré l'arrondi de l'instant
des événements, corrigé avec les gestes du tableur et de l'arbre ; les suites qui s'en servent, rejouées avec cette
correction, 385 essais, passent. `tools/controles.sh` : sans remarque.

**Pas vérifié** : Edge ; un vrai Windows ; MSVC ; Firefox ; un écran tactile ; une passe complète des 222 suites
(`tools/verifier.sh`).
**Limites.** Le nœud ne lit ni n'écrit la valeur d'un élément reçu, et le diagramme n'a pas la liste des éléments de
l'IHM. Un ID composé ne se vérifie qu'en marche, et ne suit pas l'élément qui change d'ID ; une constante qui nomme une
variable globale, ou un élément de la face-avant d'un autre VI que le principal, ne suit pas non plus : l'avertissement
le montre. L'outil d'avant ce lot dit trop récent un VI qui a un tel nœud.
**Choisi sans lui, et modifiable** : tout, au-delà de l'annonce — les décisions 432 à 442 de `docs/face-avant.md`. Ce
qui pèse le plus : un texte, et non une référence typée ; une erreur pour un ID que rien ne porte ; rien, sans erreur,
pour un texte vide.

## Après la 0.62, pas encore dans une version : deux corrections trouvées en vérifiant ce lot

Le 30 décembre, trois essais de l'éditeur ont échoué dans une passe jouée sur une machine chargée. Rejoués sous charge
jusqu'à l'échec, et suivis pas à pas, ils ont montré deux défauts plus anciens que le lot, corrigés à part :
- **l'état du workspace se relit bien plus vite.** L'éditeur le demande après chaque enregistrement et après chaque
  réglage d'une variable globale, et l'outil charge alors tous ses projets : il relisait pour chacun le même catalogue
  de 529 blocs. Il ne le lit plus qu'une fois. Mesuré ici, sous Linux, avec les 57 projets d'exemple : 0,45 s avant,
  0,03 s après ; ce qu'il répond de ces projets n'a pas changé d'un octet ;
- **une vue web écrite par un autre programme pendant que l'éditeur la relit n'est plus manquée.** L'éditeur pouvait
  recevoir l'ancienne vue avec l'empreinte de la nouvelle : il se croyait à jour, et l'aurait écrite par-dessus au
  premier enregistrement.

Vérifié : chacun des deux a son essai, qui échoue sur l'outil d'avant et passe sur celui-ci. Neuf fautes posées une à
une dans les corrections, toutes vues, une après avoir complété l'essai. Les trois essais qui échouaient, rejoués 48
fois en tout sur une machine chargée, sans échec. Les 23 suites de l'éditeur que ces corrections touchent, 259 essais
sur une copie figée : tous passent.

## Après la 0.62, pas encore dans une version : trois défauts trouvés en relisant l'arbre

Le 30 décembre à 11 h 00 (temps universel), il répond aux deux cartes du tableur et de l'arbre : ce qui est conseillé,
et fait (`docs/face-avant.md`). L'arbre relu à cette occasion a montré un défaut de l'éditeur, la recherche de ses
voisins un second, les suites rejouées un troisième. Aucun ne vient de l'arbre, et il n'en avait signalé aucun. Corrigés
le même jour (décisions 385 à 388) :
- **une variable à qui l'on donne le nom d'une autre la rejoint partout.** Ses accès, ses événements, ses nœuds
  « Propriétés », ses VI de rappel suivaient ; pas la courbe qu'un graphe trace en plus de la sienne, ni les branches
  qu'elle donnait à un arbre, ni la commande que la fermeture de la fenêtre met à vrai — la fenêtre arrêtait alors le
  programme net. Cela se perdait sans un mot. Tout suit maintenant, et une commande d'arrêt qui ne peut pas suivre se
  dit ;
- **une variable qui quitte le VI ne cède plus sa place à la suivante.** Son identifiant était redonné à la première
  variable créée ensuite : un graphe se mettait à la tracer, un élément de la vue web à la régler, le fil d'un VI
  appelant à la recevoir, et l'erreur qui disait la perte s'effaçait. Une variable neuve en prend un qui n'a pas servi ;
  la même, reposée sous son nom tant que le VI est ouvert, retrouve le sien. De même un texte, un cadre, un panneau de
  la face-avant : un nœud « Propriétés » qui visait un texte supprimé visait, sans le dire, le cadre ajouté ensuite ;
- **ce qu'on règle dans la page arrive au programme dans l'ordre.** Deux réglages faits coup sur coup pouvaient y être
  traités à l'envers, et la commande gardait l'avant-dernier. Mesuré avec `DemoVoies`, le processeur chargé : un bouton
  rotatif descendu de dix crans au clavier laissait le programme sur un cran d'avant le dernier huit fois sur cent
  cinquante ; aucune depuis que chaque envoi attend la réponse du précédent. Le prix : une milliseconde par réglage.

Les deux premiers sont dans l'éditeur seul (`web/js/doc.js`, `inspector.js`, `store.js`) ; le troisième dans les pages
(`gestures.js`, `ihm.js`, `face.js`, `filaire.js`). Ni le cœur, ni le runtime, ni un format n'ont changé. L'aide et le
mode d'emploi le disent.

Vérifié, sous Linux (Chromium) : sept essais neufs et un complété, qui échouent sur l'éditeur et les pages d'avant et
passent sur ceux-ci ; 36 fautes posées une à une dans les corrections, toutes vues, une après avoir resserré un essai.
Sur des copies figées : les 94 suites de l'éditeur, 759 essais, tant que la règle des identifiants ne valait que pour
les variables ; puis 49 suites, avec les décors — c'est là qu'un essai sur 446 a montré le troisième défaut — ; puis,
tout corrigé, sur les ressources embarquées dans l'outil, 37 suites, celles qui montrent la page d'un programme ou
la servent, 532 essais : tous passent. `tools/controles.sh` : sans remarque.

**Pas vérifié** : Edge, qui est la fenêtre de `filaire.exe` et des programmes ; un vrai Windows ; Firefox ; une passe
complète des 222 suites (`tools/verifier.sh`).
**Limites.** Un élément de la vue web garde l'ancienne variable quand elle en rejoint une autre : l'erreur le dit, et
c'est à lui de choisir l'autre dans la fiche. Le VI fermé, l'éditeur oublie ce qui en est parti : le dernier identifiant
peut alors resservir.
Le même piège attendait les champs d'un cluster et les valeurs d'une énumération : corrigé ensuite, ci-dessous.
**Choisi sans lui, et modifiable** : tout, les décisions 385 à 388.

## Après la 0.62, pas encore dans une version : ce qu'on retire d'un type, et le premier clic après une saisie

Le 30 décembre, à la suite des trois défauts ci-dessus. L'un restait à corriger ; l'autre, plus ancien, s'est montré en
l'essayant, et il ne l'avait pas signalé :
- **ce qu'on retire d'un type ne cède plus sa place au suivant** (décisions 389 et 390). Une valeur d'une énumération
  retirée, une autre ajoutée : la constante « Marche » valait « Alarme », sans un mot, parce que la seconde prenait
  l'identifiant de la première. De même le champ d'un cluster, l'attribut d'une classe, un type. Ce qu'on ajoute en
  prend maintenant un qui n'a pas servi, et l'erreur reste pour dire ce qui manque ; ce qu'on remet sous le même nom
  retrouve le sien, et ce qui le montrait avec lui ;
- **le premier clic après une saisie fait son travail.** Un texte tapé, puis un clic ailleurs : l'appui valide le texte,
  les panneaux se redessinaient aussitôt, et le bouton que la souris tenait n'y était plus quand elle relâchait.
  « Exécuter » cliqué sur sa flèche, « Enregistrer » dans la barre d'une vue web, une ligne de l'arborescence, un
  onglet, une case de la fiche : il fallait cliquer deux fois. Une liste ouverte ainsi se refermait. Un panneau attend
  maintenant que la souris ait lâché ce qu'elle y tient (`web/js/held.js` ; `docs/architecture.md` § 9).

Tout est dans l'éditeur (`web/js/`) : ni le cœur, ni le runtime, ni un format n'ont changé. L'aide et le mode d'emploi
disent ce que devient ce qu'on retire.

Vérifié, sous Linux (Chromium) : 17 essais neufs, qui échouent sur l'éditeur d'avant et passent sur celui-ci ; l'un
appuie, sur sept écrans, sur une chose de chaque sorte qui se clique, après une saisie. 51 fautes posées une à une dans
les deux corrections : 50 vues, dont six après avoir complété quatre essais et en avoir ajouté un ; la dernière ne
change rien qu'on puisse voir. Sur une copie figée, avec les ressources embarquées dans l'outil : les 94 suites de
l'éditeur, 780 essais, un seul échec, dans un essai neuf : il demandait la place d'un bouton qui se redessinait au même
moment, et échouait douze fois sur dix-huit sur une machine chargée. Il la lit maintenant d'un coup, et passe 21 fois
sur 21. `tools/controles.sh` : sans remarque.

**Pas vérifié** : Edge, qui est la fenêtre de `filaire.exe` ; un vrai Windows ; Firefox ; un écran tactile ; une passe
complète des 222 suites (`tools/verifier.sh`).
**Limites.** L'éditeur relancé oublie ce qui est parti d'un type : le dernier identifiant peut alors resservir. Un
navigateur sans `:open` (Edge et Chrome d'avant la version 133) ne dit pas qu'une liste est ouverte : elle s'y referme
comme avant. L'aperçu d'une vue web repart après une saisie même si la souris y tient quelque chose.
**Choisi sans lui, et modifiable** : les décisions 389 et 390, et qu'un panneau attende la souris.

## Après la 0.62, pas encore dans une version : la suite des éléments d'une IHM, premier lot

Le 30 décembre au soir, l'utilisateur a demandé de compléter les éléments de l'UI designer (`docs/face-avant.md`, 17 h
04, temps universel). Cinq lots lui ont été annoncés ; celui-ci est le premier : la barre, le réservoir, et la vraie
hauteur de chaque élément. Il vaut dans une vue web, sur la face-avant d'un VI et dans la fenêtre de bureau. Aucun
format ne monte.

- **La hauteur réglée est celle du dessin.** Sa capture montrait une barre mince au milieu d'un grand cadre jaune : la
  hauteur n'était que celle du cadre. Une barre s'épaissit, un bouton et la case d'un champ remplissent la leur, un
  voyant, une case, un interrupteur, un grand afficheur, un thermomètre grandissent. Une glissière couchée, que le
  navigateur dessine, n'a plus de hauteur à régler.
- **Une barre et une glissière dans chaque sens**, dès la palette d'une vue ; la barre en vient graduée.
- **Des jeux de couleurs tout faits**, en images, dans « Zones de couleur » ; **« Remplissage »**, ce que ces zones
  peignent : la couleur de la valeur, chaque zone à sa place, un dégradé.
- **Le couvercle d'un réservoir**, plat ou en dôme ; **le texte d'état** d'un voyant, d'un interrupteur, qu'on cache.
- **Sur la face-avant, la place et la taille au pixel**, au bas de la fiche.

**Vérifié**, sous Linux. Sept essais neufs : trois dans l'éditeur, deux dans la fenêtre d'un programme compilé —
Chromium —, deux dans la fenêtre de bureau, dessinée sans carte graphique. 55 fautes posées une à une, 33 dans la page,
la fiche et les deux éditeurs, 22 dans le dessin de la fenêtre de bureau : toutes vues, dont quatre après avoir complété
trois essais. Sur des copies figées de l'arbre : 36 suites, celles qui montrent un élément d'une IHM, 488 essais ; dix y
ont échoué, qui disaient la palette, la fiche ou les poignées d'avant, corrigés et rejoués. Puis les deux suites de la
fenêtre de bureau, 127 essais : un essai d'avant y a échoué une fois, la souris de l'écran virtuel éclairait un bouton
d'une des deux fenêtres qu'il compare ; il l'écarte maintenant. `tools/controles.sh` : sans remarque.

**Pas vérifié** : Edge ; un vrai Windows, pour l'éditeur comme pour la fenêtre de bureau ; MSVC ; Firefox ; une passe
complète des 222 suites (`tools/verifier.sh`). Les hauteurs réglées se servent des mesures de conteneur de CSS (`cqh`),
que les navigateurs ont depuis 2022 ou 2023 : un navigateur plus ancien garde les dessins à leur taille d'avant.

**Limites.** Une glissière couchée et un bouton rotatif gardent leur dessin. Un voyant, une case, un interrupteur ne se
déforment pas : ils grandissent tant que la plus petite de leurs deux dimensions le permet. Les quatre jeux de couleurs
sont donnés, on n'en enregistre pas d'autre. Un cadran n'a pas de « Remplissage ».

**Choisi sans lui, et modifiable** : les décisions 391 à 399 de `docs/face-avant.md`.

## Après la 0.62, pas encore dans une version : la suite des éléments d'une IHM, deuxième lot

Trois indicateurs, demandés dans le même message : « avoir un indicateur pour les images etc... avoir un indicateur
horloge, 7segment ». Ils valent dans une vue web, sur la face-avant d'un VI et dans la fenêtre de bureau. Une vue qui a
l'un des trois passe au format 11 ; le format des VI ne monte pas.

- **L'afficheur 7 segments** : ses cases, de 1 à 16, des zéros devant, les segments éteints qu'on devine ou qu'on cache,
  les décimales, l'unité, la base d'un entier ; des tirets pour un nombre qui n'y tient pas.
- **L'horloge** : des aiguilles, l'heure en chiffres ou en 7 segments ; les secondes, la date, les chiffres du cadran.
  L'heure du poste, sans variable, dans une vue web ; ou l'instant que porte un nombre.
- **L'afficheur d'image** : ce que porte une variable de type image, dont l'IHM ne disait que les dimensions ; entière,
  coupée, étirée ou à sa taille ; ses pixels nets ou fondus. La page demande au programme l'image qu'elle montre
  (`/picture`), une fois par version ; l'éditeur, celle d'une face-avant (`/api/face/picture`). Pour une page écrite à la
  main : `filaire.image`.
- **Trouvé au passage, et corrigé** : dans une fenêtre de bureau, un entier de plus de seize chiffres tapé dans un champ
  perdait le dernier (2⁵³ + 1 devenait 2⁵³). Et, plus grave, **sous Windows, tout programme qui se sert du micro, du
  haut-parleur ou de la caméra s'arrêtait à leur premier bloc**, depuis la 0.51 et la 0.52 : g++, à l'optimisation dont
  l'outil se sert, appelait dans le vide les interfaces de Windows. Reproduit sous Wine, corrigé, et gardé par deux essais
  (`docs/architecture.md` § 12, « Les interfaces de Windows ») ; jamais essayé avec une vraie carte son ni une vraie caméra.

**Vérifié**, sous Linux. 27 essais neufs : treize dans la page d'un programme compilé, sur la face-avant et dans
l'éditeur — Chromium —, quatorze dans la fenêtre de bureau, dessinée sans carte graphique, puis avec OpenGL. Les deux
dessins ont été comparés point par point : trente éléments, dans les deux thèmes ; les différences tiennent aux bords
des traits et au dessin des lettres, et aux images agrandies quand il n'y a pas de carte graphique. 108 fautes ont été
posées une à une dans le dessin, l'éditeur et la feuille de style ; les essais, complétés pour les 35 qu'ils laissaient
passer d'abord, voient les autres, sauf trois sans effet visible — et une règle de style en trop, retirée. Les suites
voisines : 484 essais, dont cinq échecs, compris et corrigés ; puis, sur l'arbre réuni avec les pull requests 32 à 36, 540
essais, dont cinq échecs : des essais trop pressés sur une machine chargée, aucun défaut de l'outil ; corrigés, et rejoués.
Avec la pull request 37 et les deux avertissements de g++ 16.1, 139 essais sans échec. `tools/controles.sh` : sans remarque
(avertissements de g++ et de clang++, branches Windows contre un faux Windows, ESLint, node, MinGW).

**Pas vérifié** : Edge ; un vrai Windows, pour l'éditeur comme pour la fenêtre de bureau ; MSVC ; Firefox ; une vraie
caméra ; une passe complète des 239 suites (`tools/verifier.sh`).

**Limites.** Une horloge est à l'heure du poste, sans autre fuseau, sa date en français ; sur une face-avant, il lui faut
une variable. Une heure d'avant 1970 peut ne pas se montrer dans la fenêtre de bureau sous Windows. Une image ne
s'agrandit pas à la souris, et ne dit pas où l'on a cliqué ; dans un cluster, elle se lit toujours en toutes lettres ;
sans carte graphique, la fenêtre de bureau montre les pixels d'une image agrandie.

**Choisi sans lui, et modifiable** : les décisions 450 à 460 de `docs/face-avant.md`.

## Après la 0.62, pas encore dans une version : la suite des éléments d'une IHM, troisième lot

Choisir un fichier depuis une IHM, demandé dans le même message : « pouvoir poser un file browser et/ou ajouter à une
barre de texte en paramètre (petit icone folder ou autre sur le coté) ». Les deux sont faits, dans une vue web, sur la
face-avant d'un VI et dans la fenêtre de bureau. Une vue qui a un explorateur passe au format 13 ; le petit dossier d'un
champ ne change aucun format, et celui des VI ne monte pas.

- **Le petit dossier au bout d'un champ de texte** ouvre la boîte de Windows, « Ouvrir » ou « Enregistrer sous », devant
  la fenêtre du programme. Il vient de lui-même au champ dont la valeur va à une entrée qui attend un chemin ; la fiche le
  demande ailleurs, ou l'ôte.
- **L'explorateur de fichiers** : la liste d'un dossier du disque, qui se parcourt à la souris et au clavier, et se tient
  à jour. Le chemin de ce qu'on y choisit va dans la variable ; un chemin que le diagramme écrit y mène.
- **Le programme lit le disque pour sa page** : trois routes de plus (`/files`, `/places`, `/browse`), et une source de
  runtime (`disk_transport.*`), que seul emporte un programme dont l'IHM fait choisir un fichier. Un disque d'exemple dans
  le designer et dans l'aperçu.
- **Trouvé au passage, et corrigé** : dans « Aperçu », un formulaire que la page envoie était bloqué sans un mot par le
  cadre qui la montre.

**Vérifié**, sous Linux. 92 essais neufs : 59 du runtime, dont 36 fautes posées dans sa source et contre un faux
Windows ; quinze dans la page d'un programme compilé, sur la face-avant et dans l'éditeur — Chromium — ; dix-huit dans
la fenêtre de bureau, sur un écran virtuel. 104 autres fautes ont été posées une à une dans la page, l'éditeur, la
feuille de style et le dessin de la fenêtre ; les essais, complétés pour les 35 qu'ils laissaient passer d'abord, voient
les autres, sauf quatre sans effet visible ; l'une n'en a un que sous Windows, et c'est Wine qui la montre. Trouvés
ainsi, et corrigés avant la livraison : une date arrondie à la seconde d'après ; un long chemin qui montrait son début
dans une fenêtre qu'on ouvre ; la boîte de la page dans une fenêtre basse ; la place dans un dossier, perdue au retour
de « Modifier ». Les suites voisines, sur l'arbre réuni avec les fenêtres : 1 136 essais, dont neuf échecs, compris et
corrigés. `tools/controles.sh` : sans remarque. Sous Wine : la vraie boîte de Windows, ouverte, menée au clavier,
annulée, fermée avec le programme, et la liste d'un dossier et des lecteurs, par une page et par une fenêtre de bureau ;
avec le g++ 16.1 de Windows, la version de son poste, l'outil sans un avertissement, et ces mêmes essais.

**Pas vérifié** : Edge — et donc que la boîte s'ouvre bien devant sa fenêtre — ; un vrai Windows, pour l'éditeur comme
pour la fenêtre de bureau ; un lecteur du réseau, présent ou absent ; MSVC ; Firefox ; une passe complète des 246 suites
(`tools/verifier.sh`).

**Limites.** Un fichier à la fois. L'explorateur range par nom, montre cinq mille entrées au plus, et le dit ; il ne crée,
ne renomme et n'efface rien. « Aller ailleurs : Non » l'empêche de sortir du dossier de départ, pas le programme de lire
le disque. Un chemin relatif part du dossier courant du programme : celui du projet quand Filaire le lance, celui de l'exe
quand on double-clique dessus.

**Choisi sans lui, et modifiable** : les décisions 461 à 474 de `docs/face-avant.md`.

## Après la 0.62, pas encore dans une version : la suite des éléments d'une IHM, quatrième lot

De quoi dessiner autour des commandes, demandé dans le même message : « des décorations que l'on puisse poser (avec
differents styles) pour travailler notre design ». Dans une vue web, sur la face-avant d'un VI et dans la fenêtre de
bureau. Une vue qui a un trait ou une forme passe au format 14, un VI dont la face-avant en a — ou une horloge sans
variable — au format 55 ; les autres gardent le leur.

- **Des traits et des formes** : un trait couché, debout ou en diagonale, ses pointes de flèche, son épaisseur ; un
  rectangle, une ellipse, un triangle, un losange, un hexagone, une flèche. Dix dessins tout faits dans la palette, sous
  « Traits et formes » ; dans la fiche, chaque choix est une image.
- **Des styles**, pour eux comme pour un cadre : en relief, en creux, gravé ; des tirets, des points, un trait double ;
  une ombre ; un dégradé. Un cadre déjà posé garde son dessin, point par point.
- **Une horloge sans variable sur une face-avant**, comme dans une vue web ; et « Devant », « Derrière » au menu d'un
  décor de la face-avant, qui n'y étaient pas.

**Vérifié**, sous Linux. 42 essais neufs : cinq du cœur ; seize dans la page d'un programme compilé, sur la face-avant
et dans l'éditeur — Chromium — ; vingt et un dans la fenêtre de bureau, sur un écran virtuel, dont le dessin, comparé à
celui de la page dans les deux thèmes. 189 fautes ont été posées une à une dans la page, l'éditeur, la feuille de style
et le dessin de la fenêtre ; les essais, complétés pour les 70 qu'ils laissaient passer d'abord, les voient toutes, sauf
une, sans effet visible. Les suites voisines : 1 116 essais, dont quatre échecs, dans des essais qui écrivent en entier
la liste des formes, corrigés. `tools/controles.sh` : sans remarque, l'outil compilé pour Windows par MinGW-w64 compris.
Le lot a ensuite été repris sur le `main` du 31 décembre, qui réunit six autres lots (8a64f9d) : 1 327 essais y ont été
rejoués, de 71 suites, sans un échec ; les contrôles aussi, et l'outil compilé au g++ 16.1 de Windows, sans un
avertissement, avec ses essais.

**Pas vérifié** : Edge ; un vrai Windows, pour l'éditeur comme pour la fenêtre de bureau ; MSVC ; Firefox ; une passe
complète des 253 suites (`tools/verifier.sh`).

**Limites.** Une forme ne se tourne pas d'un angle quelconque, et ne porte pas de texte : un texte se pose devant elle.
Ni ligne brisée, ni arc. L'ombre est toujours la même. Dans la fenêtre de bureau, une ombre est faite de seize copies de
la forme : ses bords en sont un peu moins fondus que dans la page.

**Choisi sans lui, et modifiable** : les décisions 475 à 483 de `docs/face-avant.md`.

## Après la 0.62, pas encore dans une version : la suite des éléments d'une IHM, cinquième lot

Une page web dans un encadré, demandée le 31 décembre à 0 h 14 (temps universel) : « un cadre "webviewer" si cela est
possible, l'idée est d'afficher un contenue HTML/CSS/JS si possible dans un encadré (à voir si cela est faisable) ».
Faite dans une vue web et sur la face-avant d'un VI ; dans la fenêtre de bureau, qui ne sait pas lire du HTML, un bouton
ouvre la page dans le navigateur. Une vue qui en a une passe au format 15, un VI dont la face-avant en a une sans
variable au format 57 ; les autres gardent le leur. Le 61e exemple, `DemoCadreWeb`, en a deux.

- **Un « Cadre web »** montre une page entière, avec ses styles et ses scripts, qui défile et vit chez elle. Ce qu'il
  montre est un texte : une adresse, un fichier de la vue ou du disque, ou du HTML. Le diagramme l'écrit dans une
  variable, ou par la propriété « Page ».
- **Une page à part** : elle ne lit rien de l'IHM, et n'arrête pas la fenêtre quand elle calcule. Le programme la donne
  à une seconde adresse de la machine (`127.0.0.2`), sous une clé tirée au sort ; un programme sans cadre web n'emporte
  rien de cela (`resources/frame_transport.*`).
- **Un fichier qu'on récrit** se recharge de lui-même ; un texte que le diagramme récrit sans cesse ne clignote pas.
- **Dans l'éditeur**, le designer en montre le nom ; « Aperçu » et « Utiliser », la page.

**Vérifié**, sous Linux. 105 essais neufs : onze du cœur et de ce qu'il écrit ; soixante-cinq de ce qui donne les pages,
dont quarante-cinq fautes posées une à une dans sa source, que les autres voient toutes ; vingt et un dans la page d'un
programme compilé, sur la face-avant et dans l'éditeur — Chromium — ; six dans la fenêtre de bureau, sur un écran
virtuel ; deux dans des suites voisines. Ces suites voisines : 124 groupes d'essais joués, quatre échecs, compris et
corrigés. `tools/controles.sh` : sans remarque, l'outil compilé pour Windows par MinGW-w64 compris. Avec le g++ 16.1 de
Windows, la version de son poste : l'outil sans un avertissement, et huit essais. Sous Wine, les 43 essais de
`tests/test_windows.py` : un échec, de l'essai lui-même, qui partageait son bureau avec celui d'avant, corrigé.
Le lot a ensuite été repris sur les décorations et sur le `main` du 31 décembre (8a64f9d), avec le nom « IHM », que dit
la section suivante : 1 533 essais rejoués, de 95 suites, et quatre échecs. Trois venaient de textes que ce nom a changés.
Le dernier montrait un vrai défaut, de ceux que seul un vrai Windows fait voir : la liaison se fermait aussitôt la
réponse partie, et sur un poste comme le sien la fin d'une longue page se serait perdue (`docs/architecture.md` § 8, « La
fin d'une longue réponse »). Corrigés et rejoués ; les contrôles et le g++ 16.1 aussi, sans remarque.

**Pas vérifié** : Edge, et donc qu'il isole ces pages comme Chromium ; un vrai Windows, pour l'éditeur comme pour la
fenêtre de bureau — l'adresse `127.0.0.2` n'y a été ouverte que sous Wine — ; MSVC ; Firefox ; un site public connu, que
le réseau de la session refuse ; une passe complète des 257 suites (`tools/verifier.sh`).

**Limites.** Un site qui refuse d'être montré dans une autre page n'y laisse que le signe d'erreur du navigateur. Une
page trouve ses images et ses styles dans son dossier et dans ceux qu'il contient, pas plus haut. Un clic, une touche
dans la page ne vont pas au diagramme. Une page lue sur le disque peut lire ce que son dossier contient. Ouverte dans le
navigateur par une fenêtre de bureau, elle ne se recharge plus une fois le programme fermé.

**Choisi sans lui, et modifiable** : les décisions 484 à 495 de `docs/face-avant.md`.

## Après la 0.62, pas encore dans une version : « Vue web » s'appelle « IHM »

Demandé le 31 décembre à 9 h 38 (temps universel) : « Il faudrait également mettre à jour le nom de "Vue web" en IHM car
celle-ci peut être du compiler ming maintenant et donc non une vue web ». C'est fait partout où l'on lit : l'onglet, la
ligne sous le projet, les menus, l'aide, ce que disent l'outil et les programmes, les exemples, le mode d'emploi. Dans
« IHM du programme », le choix s'appelle « IHM du projet ». Les projets n'en sont pas changés : ni leurs fichiers, ni
leurs dossiers, ni leur format. Le code la nomme encore « vue », et les documents « vue web » là où ils racontent.

**Vérifié**, sous Linux. Un essai lit ce que disent l'éditeur, l'aide, l'outil, les exemples et le mode d'emploi, et
refuse l'ancien nom (`test_le_nom_que_lit_l_utilisateur`, `tests/test_vue_web.py`) ; les 1 533 essais dits plus haut ont
été joués avec le nouveau. Les 71 scènes du mode d'emploi rejouées : onze images refaites, où l'ancien nom se lisait.

**Pas vérifié** : Edge ; un vrai Windows.

**Choisi sans lui, et modifiable** : les décisions 640 à 642 de `docs/face-avant.md`.

## Après la 0.62, pas encore dans une version : la suite des éléments d'une IHM, sixième lot

Des familles de design, demandées dans le même message que les barres et les décorations : « plusieurs familles de design
pour les boutons / voyants etc... (que l'on choisie en paramètres de l'item) ». Dans l'IHM du projet, dans sa fenêtre de
bureau et sur la face-avant d'un VI. Aucun format ne monte : un Filaire d'avant garde le réglage, et dessine en Encre.

- **Cinq dessins** pour chaque élément, des boutons aux graphes : Encre, celui d'avant ; Moderne ; Relief ; Pupitre ;
  Néon. « Design », en tête de « Apparence », en montre cinq échantillons ; plusieurs éléments choisis en changent d'un
  geste, et le diagramme en change aussi, par la propriété du même nom.
- **Un élément neuf naît en Moderne** : son choix du 30 décembre, à 17 h 26 (temps universel), devant une image des cinq.
  Ce qui était posé garde son dessin, au pixel près. Sur une face-avant où l'on n'a rien fait, les entrées et les sorties
  sont en Moderne, et le VI n'en dit rien ; le premier geste écrit la famille de chacune.
- **Le même dessin partout** : la page et la fenêtre de bureau ont les mêmes mesures et les mêmes couleurs, écrites deux
  fois et comparées, dans les deux thèmes.
- **Des textes qui se lisent** : dans chaque famille et chaque thème, un contraste d'au moins 4,5 (3 pour de grandes
  lettres), mesuré sur l'image.

**Corrigé en passant**, pour des éléments d'avant aussi. Dans la fenêtre de bureau, à 125 % et à 150 %, des coins ronds
flous : des onglets, une barre de menus et sa liste, le cerne du clavier ; à toute échelle, de petits écarts avec la
page : la place d'un grand nombre trop long, celle des chiffres dans les polices qui ne leur donnent pas à tous la même
largeur, les boutons d'une barre d'écrans trop étroite, un titre coupé dont il ne restait que les points. Dans la page :
les lettres d'un bouton lumineux sur un fond réglé, le petit dossier d'un champ au fond sombre, le cerne noir d'un bouton
rotatif pris à la souris.

**Vérifié**, sous Linux. Quatre-vingt-quatre essais neufs : neuf sur la table et le modèle ; vingt-sept dans la page d'un
programme compilé, sur la face-avant et dans l'éditeur ; quarante-huit dans la fenêtre de bureau. Quarante-cinq de
ceux-là comparent leurs images à celles de la page : à un, deux ou quatre pixels par point, sur les deux rendus de SDL,
le logiciel et OpenGL (Mesa). 284 fautes posées exprès, une à une, dans la page, les éditeurs et la fenêtre : treize
passent encore, neuf qui ne changent rien à ce qu'on voit, quatre d'un pixel ou d'une nuance au plus. Les suites
voisines : 1 600 essais de 90 suites, quatre échecs, tous dans des essais qui lisaient ce qu'un élément neuf enregistrait
avant ce lot. Les 72 scènes du mode d'emploi rejouées, onze images refaites.

**Ce que coûte une image** de la fenêtre de bureau, pour quarante-huit éléments montrés ensemble, sur cette machine :
2 ms de calcul en Encre, 4 en Moderne, 8 en Pupitre et en Néon, 10 en Relief. Les ombres et les lueurs se gardent d'une
image à l'autre : sans cela, Relief et Néon en demandaient 25.

**Pas vérifié** : Edge ; un vrai Windows, pour l'éditeur comme pour la fenêtre de bureau ; MSVC ; Firefox ; une passe
complète des 260 suites (`tools/verifier.sh`).

**Limites.** Cinq familles, et pas d'autre à faire soi-même : « Mes éléments », le lot suivant, garde des éléments déjà
réglés, pas une famille. Un texte, un cadre, un trait, une forme, une image, un bloc de HTML n'en ont pas. Dans la fenêtre de bureau, un élément grisé posé sur
un dégradé est un peu plus pâle que dans la page ; sur un poste sans carte graphique, ces quarante-huit éléments ne se
redessinent qu'une vingtaine de fois par seconde en Relief, en Pupitre ou en Néon, au lieu de près de cinquante.

**Choisi sans lui, et modifiable** : les décisions 496 à 499 et 620 à 626 de `docs/face-avant.md`.

## Après la 0.62, pas encore dans une version : la suite des éléments d'une IHM, septième lot

« Mes éléments » : la fin de son message du 30 décembre, « créer nos propres items et de les sauvegarder pour les ajouter à
la liste des items dans une section dédiées (il faudrait du coup un designer d'item) ». Devant une image et trois façons de
le faire, il a choisi le 31, à 18 h 10 (temps universel) : « Comme l'image, en deux lots ». Voici le premier ; le second, les
pièces dont la couleur, l'angle ou la taille suivent une valeur, est juste après. Aucun format ne monte.

- **Une famille de plus dans la palette**, sur une IHM comme sur une face-avant : une tuile par élément, avec son dessin. Ils
  sont au workspace, donc à tous ses projets : un fichier chacun, images comprises, dans `.elements/`. Un clic droit les
  modifie, les renomme, les duplique, les exporte, les met à la corbeille.
- **Garder** : des éléments choisis, « Garder comme élément… », un nom. Ou « Nouvel élément », une page vide qui a la
  palette, le canevas et les fiches d'une IHM, et des valeurs à la place des variables d'un programme.
- **Poser** : sur une IHM, un élément posé est un bloc, qui se choisit, se déplace, s'étire et se copie en entier ; un second
  clic en choisit une pièce. Sa fiche lie ses valeurs aux variables, ou les crée. Sur la face-avant d'un VI, il se pose pièce
  par pièce, avec une variable locale par valeur ; dans l'IHM d'un projet textuel, chaque pièce porte sa valeur, que le code lit
  par sa constante.
- **Mettre à jour** : ce qui est posé garde son dessin quand le modèle change ; un clic droit prend le nouveau, sans perdre
  ce qu'on a réglé là.
- **Rien de plus dans le programme** : il reçoit un panneau sans fond et des éléments comme les autres. Un Filaire d'avant
  ouvre un tel projet ; il ne connaît pas ce panneau sans fond, et en dessine un derrière l'élément.

**Corrigé en passant**, quatre défauts d'avant que les passes de ces essais ont montrés :

- dans un projet textuel, un élément renommé pendant qu'une analyse du projet était en route n'était pas suivi dans les
  sources : elles gardaient l'ancien nom de sa constante, et la compilation échouait ;
- sur une face-avant, un VI arrêté sitôt parti, avant que l'éditeur ait relu où en était son exécution, disait « Le VI contient
  des erreurs » au lieu d'« Arrêté » ;
- la page d'un « Cadre web » pouvait finir de se charger avant d'avoir sa place, quand la fenêtre était occupée — à son
  ouverture, surtout — : ce qu'elle mesurait alors valait zéro, et la notice de `DemoCadreWeb` disait parfois « Pression faible »
  au départ ;
- dans l'éditeur de code, la fiche « Caractères » perdait les valeurs qu'on y tapait quand une analyse finissait à ce moment ;
  celle d'une couleur oubliait de redire ce qui ne se lit pas.

**Vérifié**, sous Linux. Quarante-sept essais neufs : trente sur ce que le workspace garde et ce que le programme reçoit ;
dix dans l'éditeur et dans la fenêtre d'un programme compilé ; trois dans l'IHM d'un projet textuel ; trois dans la fenêtre
de bureau, comparée à la page, en clair et en sombre ; un sur la page d'un cadre web qui se mesure en arrivant. Le calcul,
sous Node : quarante cas choisis, et d'autres tirés au hasard, par milliers ; vingt-neuf fautes posées exprès, une à une,
toutes vues. Les 111 suites de l'éditeur, sur ce lot réuni avec l'IHM des projets textuels, puis 45 rejouées une fois les
noms anglais arrivés : sept échecs, compris, corrigés et rejoués ; 678 essais du cœur et 284 de la fenêtre de bureau ; les
contrôles, sans remarque. Avec le g++ 16.1 de Windows, la version de son poste, l'éditeur, une IHM dessinée et la fenêtre de
bureau se compilent, et leurs essais passent sous Wine. Les captures du mode d'emploi ont toutes été refaites ; onze sont
remplacées, celles où la palette se voit.

**Pas vérifié** : Edge ; un vrai Windows, pour l'éditeur comme pour la fenêtre de bureau ; MSVC ; Firefox ; une passe
complète des 265 suites (`tools/verifier.sh`).

**Limites.** Un élément posé est une copie : corriger le modèle ne corrige pas les projets, il faut les y mettre à jour, l'un
après l'autre. Une fenêtre, un bouton d'écran, une barre d'écrans, un VI de rappel n'entrent pas dans un élément : ils
n'ont de sens que chez eux. Sur une face-avant, un élément posé n'est plus un tout, et ce qu'elle ne sait pas montrer — une
image, un bloc de HTML, deux fois la même valeur — est laissé de côté, ce que l'éditeur dit.

**Choisi sans lui, et modifiable** : les décisions 627 à 639 de `docs/face-avant.md`.

## Après la 0.62, pas encore dans une version : la suite des éléments d'une IHM, huitième lot

« Suit une valeur » : le second des deux lots de l'image qu'il a choisie le 31 décembre (« Comme l'image, en deux lots »). Une
vanne y passait du rouge au vert, et son volet tournait avec sa position. Avec lui, sa demande du 30 décembre sur les éléments
d'une IHM est faite en entier. Les vues montent au format 17, les VI au format 58, pour ceux seulement qui s'en servent.

- **Un réglage suit une variable**, sans rien câbler : dans la fiche d'un élément, « Règle » en prend un — une couleur, un
  texte, une taille, « Invisible » —, une variable, et une ligne par valeur. Selon un nombre, ce qui se mesure va tout droit
  d'une ligne à la suivante ; une couleur, un texte changent par paliers. Une place se dit d'un décalage, compté d'où l'élément
  est posé. Ce que le diagramme écrit lui-même (« Propriétés ») passe devant.
- **Tourner** : un texte, un trait, une forme, une image ont un angle, dans leur fiche ou par une poignée ronde.
- **Dans un élément personnel**, les règles suivent ses valeurs, puis les variables qu'on leur lie une fois l'élément posé.
  « Essayer », dans sa page, donne une valeur à chacune et montre l'élément comme il sera dans un programme.
- **Dans un projet textuel**, un réglage suit la valeur d'un autre élément : le code écrit la valeur, l'aspect suit.
- **Partout** : une IHM, dans un navigateur ou en fenêtre de bureau, et la face-avant d'un VI. Le calcul est écrit deux fois,
  pour la page (`web/js/rules.js`) et pour la fenêtre de bureau, et comparé sur des éléments tirés au hasard.
- Un exemple, `DemoVanne` : la roue d'une pompe tourne, une vanne s'ouvre et change de couleur, les tuyaux bleuissent.

**Corrigé en passant**, un défaut d'avant : dans la fiche d'un élément, ce qu'on tapait dans une liste — le seuil d'une zone de
couleur, le titre d'une colonne — se perdait si l'on cliquait aussitôt, sans quitter le champ, sur « + », sur une croix ou sur
une couleur de la même liste ; une branche, un onglet qu'on venait de renommer ne se déplaçait pas au premier clic.

**Vérifié**, sous Linux. Vingt-sept essais neufs : huit sur ce que le cœur lit, vérifie et donne au programme ; onze dans
l'éditeur, dans l'aperçu et dans la fenêtre d'un programme compilé ; huit dans la fenêtre de bureau, comparée à la page :
six cents éléments et leurs règles tirés au hasard, une planche de décors tournés en clair, en sombre et deux fois plus
grande, ce que la souris y atteint, un projet textuel. Le calcul, sous Node : douze essais, d'autres tirés au hasard, par
milliers ; trente-six fautes posées exprès, une à une, toutes vues. Dix-huit autres dans la fenêtre de bureau : dix-sept
vues d'emblée, la dernière par un essai complété depuis. Les 112 suites de l'éditeur, puis dix-sept rejouées après la
correction ci-dessus : onze échecs, tous dans les essais — des listes à compléter, des lectures trop promptes —, corrigés et
rejoués ; 698 essais du cœur et 292 de la fenêtre de bureau, ceux des règles et des décors sans carte graphique puis avec
OpenGL ; les contrôles, sans remarque. Avec le g++ 16.1 de Windows, la version de son poste, l'éditeur, une IHM dessinée et
la fenêtre de bureau se compilent, et leurs essais passent sous Wine. Les captures du mode d'emploi ont toutes été
refaites ; une est remplacée, celle où la fiche d'un élément posé se voit en entier, et deux sont neuves. Réuni aux noms
anglais du C++ écrit depuis un diagramme (pull request 53), l'ensemble a été recompilé, et 403 essais rejoués, ceux que les
deux lots touchent : aucun échec.

**Pas vérifié** : Edge ; un vrai Windows, pour l'éditeur comme pour la fenêtre de bureau ; MSVC ; Firefox ; une passe
complète des 268 suites (`tools/verifier.sh`).

**Limites.** Une règle suit une seule variable, un nombre, un booléen, une énumération ou un texte : ni un tableau, ni un
cluster, ni un calcul entre deux variables. Une fenêtre n'en a pas. Un champ, un bouton, un cadran, un panneau ne tournent
pas. Une page reprise à la main ne garde pas les règles.

**Choisi sans lui, et modifiable** : les décisions 643 à 649 de `docs/face-avant.md`.

## Après la 0.62, pas encore dans une version : le navigateur de fichiers

Demandé par l'utilisateur le 26 décembre 2026 (17 h 44 UTC), dans un message qui portait aussi d'autres demandes, suivies
ailleurs : « il faudrait rajouter un vrai file browser pour les projets (importer, créer etc...) car actuellement le système
me semble un peu archaique. Il faudrait également que lorsque l'on place un bloc comme lire un fichier texte et que l'on
place une variable il faudrait un petit logo sur le coté droit pour pouvoir ouvrir un file browser pour sélectionner un
fichier et il faudrait faire ça pour tous les blocs qui serait concerner par ce genre d'amélioration. »
Fait sur une branche à part, sans changer le numéro de version ni le format des VI :
- un navigateur de fichiers dessiné par l'éditeur (`web/js/filebrowser.js`), que le serveur renseigne (`/api/fs/list`,
  `/api/fs/places`, `/api/fs/mkdir`) : les emplacements (le workspace, le dossier personnel, le Bureau, les Documents et les
  Téléchargements là où le système les range, les dossiers récents, les lecteurs), le chemin en fil d'Ariane, que l'on peut
  aussi saisir ou coller, la liste avec dates et tailles, triée par ses en-têtes, « Nouveau dossier », le clavier ;
- pour les projets : « Importer un projet », « Ouvrir un autre workspace » et « Nouveau workspace » passent par lui ; un
  projet et un workspace y portent leur marque ;
- pour les blocs : 45 entrées de 42 blocs du catalogue disent qu'elles attendent un chemin (`"path"` : 20 fichiers à lire,
  8 à écrire, 5 dossiers, 12 « l'un ou l'autre » ; `"files"` : les sortes de fichiers proposées). La constante ou la variable
  câblée sur une telle entrée porte un petit dossier à sa droite ; le menu de l'entrée commence par « Choisir un fichier… » ;
  la fiche a « Parcourir… » ; sur la face-avant, la commande a le même bouton. À travers un tunnel et par un sous-VI aussi ;
- la valeur écrite est le chemin complet, ou, si on coche la case, le chemin depuis le dossier du projet.

Vérifié : sous Linux (g++ 13.3), l'éditeur joué par Chromium (`tests/test_ui_navigateur_fichiers.py`, `test_ui_chemins.py`,
`test_ui_projets.py`, `test_ui_mise_en_page.py`), le serveur (`test_api.py`), le catalogue et l'analyse (`test_chemins.py`) ;
sous Node, les chemins de Windows que l'éditeur découpe — lecteurs, partages du réseau, casse (`tests/chemins.test.mjs`) ;
contre le faux Windows, la branche qui lit le registre (`tests/banc_dossiers_windows.cpp`) ; et sous Wine, avec MinGW-w64
croisé, l'outil de Windows lui-même : ses emplacements d'après le registre, `C:\` et `Z:\`, des noms accentués, les fichiers
cachés (`tests/test_windows.py`).
**Pas vérifié** : un vrai Windows. Le poste de l'utilisateur range son Bureau dans OneDrive : c'est le cas qui a été joué,
par un faux registre puis par celui de Wine, jamais chez lui. Ni Edge, ni MSVC, ni un lecteur du réseau.
**Choisi sans lui, et modifiable** : le navigateur est dessiné par Filaire, plutôt que d'être la boîte de Windows. La question
lui a été posée par carte, sans réponse quand le travail a commencé ; l'option conseillée a été suivie. La boîte de Windows
peut s'ajouter ensuite, à côté ou à la place (`docs/architecture.md` § 12, « Notes de conception : navigateur de fichiers »).
Ce qui n'est pas fait : le même bouton dans la fenêtre d'un programme compilé, et les blocs « Choisir un fichier » — c'est
le lot 3 de `docs/feuille-de-route.md`, auquel ce navigateur peut servir ; les variables globales.

## Après la 0.62, pas encore dans une version : les projets sans diagramme et l'éditeur de code

Demandés le 30 décembre, à 17 h 04 (temps universel) : « pouvoir faire un projet C/C++ de manière purement textuel (IDE
classique) dans lequel on pourrait introduire differents outils d'aides comme un explorateur de bibliotheque C/C++ ». Sa
carte de 17 h 26 choisit, de son application CPM, « Les aides à l'écriture du code ». `docs/code-textuel.md` garde sa
demande, son choix, ce qui est fait et les huit premières décisions prises sans lui ; comment c'est fait : `docs/architecture.md`
§ 4, « Un projet textuel », § 7, et § 9, « Un fichier de code ». Fait sur une branche, sans changer le numéro de version
ni le format des VI ; `project.json` d'un projet textuel est au format 3.

- Le cœur : `src/textproject.cpp` (la sorte de projet), `src/codefiles.cpp` (les sous-dossiers, le `main` et les symboles
  cherchés dans le texte), `src/snippets.cpp` (les extraits de l'utilisateur) ; `Command::env`, les variables de plus d'un
  programme lancé.
- L'éditeur : vingt-deux modules de plus, dont onze sans DOM, essayés sous Node (`tests/code.test.mjs`), et les fiches de
  `web/bib/`, refaites par `tools/bibliotheques.py`.
- L'exemple `DemoTextuel` ; trois sujets d'aide ; huit suites d'essais.

**Vérifié le 30 décembre, sous Linux** (g++ 13.3, clang++ 18.1, Chromium) **et sous Wine** (MinGW-w64 13, croisé) :
- **les 99 suites de l'éditeur**, deux fois en entier, sur des copies figées. La première passe, 884 essais avec les suites
  du cœur que le lot touche, en a vu six échouer, compris et corrigés. La seconde, sur l'arbre réuni avec la nouvelle
  disposition des pages : 106 suites, 939 essais, un échec, dans un essai qui lisait un tableau pendant qu'il se redessinait,
  réparé. Les changements d'après, dont la dernière reprise de cette disposition, ont fait rejouer une trentaine de suites :
  aucun échec ;
- **les suites du cœur** qui compilent, lancent ou lisent un projet : une cinquantaine, 600 essais ; un échec, un essai qui
  écrivait un projet « au format à venir » au numéro devenu le nôtre ;
- **sous Wine** : `tests/test_windows.py`, 32 essais, un échec, venu de `main` (ci-dessous), réparé et rejoué ;
- **ce que l'éditeur comprend d'un texte**, comparé à ctags sur 1 213 fichiers réels (Filaire, Dear ImGui, SDL3, les en-têtes de
  Windows et ceux du C++) : la liste des fonctions, des types, des champs, et les 26 000 variables locales. Une quinzaine de
  formes n'y étaient pas, dont `extern "C" int f(void)` sur une ligne ; de Filaire, Dear ImGui et SDL3, il ne manque plus rien
  que des noms fabriqués par une macro ;
- **ce qu'il y écrit**, sur 1 198 de ces fichiers : commenter deux fois, descendre puis monter une ligne, la copier puis
  l'effacer, mettre puis ôter un retrait rendent le texte de départ, près de 6 000 fois chacun ; un commentaire de
  fonction, posé 2 900 fois, est toujours juste au-dessus de la sienne. 2 426 `#include` ajoutés : aucun dans un `#if`, une
  accolade ou une chaîne ;
- **les fiches** : chacune mesurée dans sa colonne ; ce qu'insère chacune des 3 150 fiches C et C++, passé à g++ dans une
  fonction, dans un fichier, dans une classe et comme expression ; les 223 en-têtes qu'elles nomment, et les 761 noms de
  `std::`, demandés à g++ 13. Sept inséraient un code faux (un retour à la ligne dans une chaîne, un tableau écrit avant son
  nom) : `tools/bibliotheques.py` les redresse ;
- **ce que rien ne jouait encore** : les cinq suites d'éditeur du lot jouent 95 % des 2 370 lignes de ses écrans, et celles du
  cœur, 94 % des 668 lignes neuves de C++ ; le reste dit une panne (un disque plein, un presse-papiers refusé). C'est ainsi que
  s'est vu qu'un accent composé (« ^ » puis « ê ») se défaisait en deux fois ;
- **1 745 défauts posés exprès**, un à la fois, dans les modules sans DOM : 1 417 vus. À chaque tour, ceux qui changeaient un
  résultat sans qu'aucun essai ne le voie ont donné le leur ;
- **la mémoire** : quatre suites du cœur (39 essais) jouées avec un outil compilé sous AddressSanitizer et UBSan, qui n'ont rien
  relevé ; et 921 projets faits de 23 025 fichiers réels abîmés au hasard, lus par `filaire check` : aucune faute, une
  demi-seconde pour le plus long ;
- **les projets d'avant** : le C++ généré des 57 exemples qui existaient, comparé à celui de l'outil sans ce lot, est le même,
  hors la feuille de style que la page d'une face-avant embarque et des guillemets autour de `../../code` dans un CMakeLists ;
- `tools/controles.sh`, sans remarque : g++ et clang++ avec `-Wshadow`, les branches Windows contre le faux Windows, les
  en-têtes, ESLint, les six essais node, l'outil compilé pour Windows par MinGW-w64 13 (croisé) ;
- les ressources ré-embarquées : `tests/test_embedded.py`.

**Trouvé au passage, et corrigé.** Dans la 0.62 : sans Débogage, une erreur de l'éditeur de liens de MinGW-w64 ne menait pas à
sa ligne, dans un projet textuel comme dans un projet à diagrammes ; l'environnement d'un programme lancé pouvait porter deux
fois la même variable (`tests/test_processus.py`). Dans `main` : l'essai de la fenêtre de bureau sous Wine compilait sans une
macro que la fenêtre demande depuis la PR 30. Dans le lot : un dossier laissé hors du programme lui donnait encore ses
en-têtes ; F12 sur une variable d'une déclaration à plusieurs noms, ou d'un `for`, n'y menait pas ; les gestes faits au tout
début d'un fichier dont la première ligne est vide portaient sur la deuxième ; dans « Garder un extrait », Échap fermait la
boîte, et perdait le code, quand il ne devait fermer que la complétion.

**Pas vérifié** : Edge, qui est la fenêtre de `filaire.exe` ; un vrai Windows et le g++ 16.1 de l'utilisateur ; MSVC, dont les
lignes de commande et les messages ne sont lus qu'à travers un faux ; Firefox ; un écran tactile ; les fiches de Qt, et celles
des soixante en-têtes que cette machine n'a pas (cJSON, Boost, `<windows.h>`…), que rien n'a compilées ; une passe complète des
231 suites (`tools/verifier.sh`).
**Limites.** F12, la liste des fonctions et la complétion lisent le texte, sans compiler : un nom que fabrique une macro n'y est
pas, et entre deux surcharges un menu fait choisir. Les fiches sont en anglais. Pas de pas à pas dans ces fichiers, ni de mise
en forme d'un fichier entier.
**Choisi sans lui, et modifiable** : les huit premières décisions de `docs/code-textuel.md`.

## Après la 0.62, pas encore dans une version : une IHM dans un projet textuel, et son `ui.h`

Demandée le 31 décembre, à 15 h 44 (temps universel) : « faire une IHM dans un projet textuel avec notre ui designer et on
aurait un fichier .h associé avec l'ID des elements, les callbacks etc... générer automatiquement comme dans Labwindows CVI ».
`docs/code-textuel.md` garde sa demande, ses choix — les noms du code en anglais, l'interface en français — et les décisions 9 à
18, prises sans lui ; comment c'est fait : `docs/architecture.md` § 4, § 7, § 8 et § 9, « L'IHM d'un projet textuel ». Une vue
d'un projet textuel qui s'en sert passe au format 16 ; ni le format des VI, ni celui des projets, ne change.

- **Le même designer, sans variable** : un élément porte sa valeur, son type et sa valeur de départ ; ses gestes nomment des
  fonctions du projet. La fiche dit sa constante et les lignes qui le lisent et le règlent.
- **`code/ui.h`**, écrit à chaque enregistrement de l'IHM et avant chaque compilation : une constante par élément, par choix, par
  courbe, par onglet, par article de menu, par écran ; le prototype de chaque fonction appelée ; une cinquantaine de fonctions,
  `ui_run`, `ui_get`, `ui_set`, `ui_every`, `ui_message`… En C, de C89 à C23, et en C++ depuis C++11.
- **L'éditeur écrit ce qu'on lui demande**, et rien d'autre : une fonction neuve, à la fin de la source que l'on dit ; un nom
  changé dans le dessin, suivi dans les sources, à enregistrer.
- **La fenêtre d'un navigateur ou une fenêtre de bureau**, comme pour toute vue ; le `main` du projet garde le premier fil.
- Un exemple, `DemoIHMTextuelle`, un four de laboratoire en C ; un sujet d'aide, avec la correspondance fonction par fonction.

**Corrigé en passant**, pour les programmes à diagrammes aussi : après un `setlocale` qui prend la langue du système, un nombre
du runtime s'écrivait avec une virgule, dans l'état que lit la page comme dans un fichier JSON ; un code C++ d'un projet peut
l'appeler.

**Vérifié**, sous Linux :
- **94 essais neufs.** 64 du cœur et de programmes compilés, en C et en C++ (`tests/test_ihm_textuelle.py`) : `ui.h`, compilé
  de C89 à C23 et de C++11 à C++23 par g++ et par clang++, tous leurs avertissements demandés ; chaque fonction, appelée comme il
  faut et de travers ; les gestes, les minuteries, les boîtes de dialogue, une fenêtre modale ; un programme qui finit pendant que
  sa fenêtre se montre encore. 16 dans l'éditeur, joué dans Chromium (`tests/test_ui_ihm_textuelle.py`), jusqu'au programme compilé
  de l'exemple. 9 dans une fenêtre de bureau (`tests/test_vue_bureau_textuel.py`). 2 sous Windows, par Wine : la fenêtre d'un
  navigateur, celle de bureau. 1 sur la table des éléments, 1 sur l'interface,
  1 sur « Tout remplacer » ;
- **les 263 suites en une passe**, quatre à la fois, sur une copie figée : 255 bonnes du premier coup, les huit autres une fois
  comprises et rejouées. Trois tournaient en rond dans le cache de compilation que la passe avait mis devant g++, là où leurs
  essais mettent un faux compilateur. Quatre essais lisaient l'écran avant qu'il soit redessiné, ou comptaient les dossiers d'un
  cache que deux essais se partagent : corrigés. Un autre perd parfois Wine quand la machine est chargée ; il passe seul. Le
  dernier a montré un défaut d'avant ce lot, corrigé : une recherche en attente effaçait ce que « Tout remplacer » venait de dire ;
- **les fils et la mémoire** : le banc du lot sous ThreadSanitizer, dans les deux fenêtres, et sous AddressSanitizer et UBSan dans
  celle du navigateur, ne relève rien. Il avait relevé un défaut, corrigé : un objet `static` du runtime était détruit pendant que
  la fenêtre de bureau d'un programme fini dessinait encore. Un essai lit désormais dans l'exécutable qu'il n'y en a plus aucun ;
- **le g++ 16.1 de Windows**, celui du poste de l'utilisateur, sous Wine : l'outil sans avertissement, et les essais du lot ;
- `tools/controles.sh`, sans remarque ; les ressources ré-embarquées (`tests/test_embedded.py`).

**Pas vérifié** : Edge ; un vrai Windows ; MSVC, dont seules les lignes de commande sont comparées ; un programme en 32 bits ;
Firefox.

**Limites.** La fermeture de la fenêtre se dit au programme, qui ne peut pas la refuser, et elle ne se rouvre pas. Un article de
menu ne se grise pas, les choix d'une liste déroulante ne changent pas pendant que le programme tourne. Le code ne dessine pas
trait par trait : il donne une image. Un projet CVI ne se convertit pas. Pas de pas à pas dans les sources.

**Choisi sans lui, et modifiable** : les décisions 9 à 18 de `docs/code-textuel.md`.

## Après la 0.62, pas encore dans une version : le code en anglais, dans les scripts d'une IHM et dans ce que l'outil propose

La seconde moitié de sa demande du 31 décembre, à 15 h 58 : « il faudrait peut etre uniformiser le tous en anglais », dont il a
dit à 16 h 29 qu'elle vaut pour « juste le code ». Ce qui s'écrit dans le script et dans la page d'une IHM se dit maintenant en
anglais ; ce qui est écrit en français marche comme avant. Comment : `docs/architecture.md` § 6, « Les noms d'avant ». Aucun
format ne change.

- **Dans un script** : `filaire.get`, `set`, `listen`, `press`, `hold`, `release`, `follow`, `showScreen`, `open`, `close`, `ready`,
  `finished`, `screen`, `screens`, `window`, `windows`, `project` ; les événements `filaire-screen`, `filaire-window`, `filaire-tab`.
- **Dans une page** : `data-goto`, `data-screen`, `data-tab`, et `:root[data-shown-screen]` dans la feuille de style.
- **Ce que l'outil écrit** suit : la page de départ, une page reprise à la main, la complétion du script, l'aide, deux exemples.
- **Dans du C et du C++** : les modèles d'un fichier neuf, les extraits, le début d'une bibliothèque, les sources de
  `DemoTextuel` et de `DemoFichiers`. Un fichier déjà écrit ne change pas.

**Vérifié**, sous Linux :
- **les 44 suites que le lot touche**, 794 essais, quatre à la fois sur une copie figée, dont un essai neuf : une page qui se sert des
  noms d'avant et des nouveaux, côte à côte (`tests/test_ui_vue_web.py`). Elles ont montré un défaut du lot, corrigé : l'ordre
  `close` se cherchait comme un morceau de texte, et une page qui dit `data-goto="!close"` faisait passer toutes les fenêtres pour
  des fenêtres que l'on ferme. Deux autres essais attendaient un ancien nom dans l'aide et dans une fiche ;
- **les 74 scènes des captures** rejouées ; deux images refaites, celles qui montrent `DemoTextuel` ;
- **sous Windows, par Wine** : les fichiers libres et le projet textuel, par MinGW-w64, puis par le g++ 16.1 du poste de
  l'utilisateur, qui compile l'outil sans avertissement ;
- `tools/controles.sh`, sans remarque ; les ressources ré-embarquées (`tests/test_embedded.py`).

**Pas vérifié** : Edge ; Firefox. La passe complète n'a pas été rejouée : les suites que le lot touche, et elles seules.
**Choisi sans lui, et modifiable** : les décisions 19 à 22 de `docs/code-textuel.md`.

## Après la 0.62, pas encore dans une version : le code en anglais, dans le C++ écrit depuis un diagramme

La fin de la même demande. Le C++ que l'outil écrit nommait en français une trentaine de choses de son cru ; elles se disent en
anglais. Les noms du projet et les commentaires ne changent pas, aucun format non plus, et un programme fait ce qu'il faisait.
Comment : `docs/architecture.md` § 6, « Les noms que l'outil donne ».

- **Les variables que l'outil ajoute** : `pending_n1`, une erreur mise de côté ; `turns_f1_t4`, les cases d'une boucle aux tours
  parallèles ; `rank_valeurs`, `event_E`, `target_n6`, `elapsed_n2`…
- **Les classes** : `fl_construct`, `fl_destruct`, `fl_close` ; `cls_Vecteur_operator_plus.cpp`. **Le lieu d'un appel** :
  `flrt::CallSite`, `fl_site`, `fl_text_<entrée>`.
- **Les fichiers** : `fl_callbacks.cpp`, `lib_<Projet>.cpp`. Un projet déjà compilé se recompile sans garder les anciens.
- **À côté** : les sources de `DemoBlocsCpp` (`blocs/geometry.cpp`), le programme de `DemoBibliotheque` (`program/caller.cpp`), et
  `$HERE`, l'endroit d'un bloc écrit en C++ ; `$ICI`, son nom d'avant, vaut toujours.

**Vérifié**, sous Linux :
- **le même programme, aux noms près** : le C++ des 62 exemples, écrit par l'outil d'avant et par celui-ci, comparé fichier par
  fichier ; seuls des noms diffèrent, un contre un. `DemoRappels` et `DemoBibliotheque` compilés par l'un, par l'autre dans le même
  dossier, puis de nouveau par le premier : les fichiers de l'autre s'en vont chaque fois ;
- **les 94 sources engendrées qui changent, ou dont un en-tête change**, compilées par g++ 13.3, par clang++ 18.1 et par le g++ 16.1
  de Windows, avec les avertissements de la maison : aucun ;
- **les 263 suites**, 4 237 essais, quatre à la fois sur une copie figée : 262 passent, 6 essais sautés (cinq du 32 bits, un de
  l'administrateur). Des attentes disaient encore un ancien nom ; elles disent le nouveau. Un essai neuf, `test_les_mots_du_generateur`
  (`tests/test_core.py`), lit chaque mot que le générateur ajoute ; `$HERE`, `$ICI` et une entrée qui s'appelle `HERE` se jouent dans
  `tests/test_time_errors.py` ;
- **la dernière suite**, `tests/test_ui_familles.py` : un essai instable, qui échoue autant sans ce lot (5 fois sur 12). L'essai est
  en cause ; il est compris, et corrigé avec « Mes éléments » ;
- **un essai instable de plus, compris et corrigé** : le faux Native Wifi (`tests/banc_wifi_windows.cpp`) lisait la fonction à appeler
  après avoir réveillé qui se désinscrit. La course provoquée, la faute posée se voyait 0 fois sur 20 ; elle se voit 20 fois sur 20 ;
- **les 74 scènes des captures**, rejouées avec l'outil d'avant et avec celui-ci : quatre images refaites, celles qui montrent ce C++ ;
- **sous Windows, par Wine** : toute la suite `tests/test_windows.py`, par MinGW-w64 ; puis, par le g++ 16.1 du poste de
  l'utilisateur, l'outil sans avertissement et 12 essais (bibliothèques, VI de rappel, événements, propriétés, méthodes, gestes,
  éditeur) ;
- `tools/controles.sh`, sans remarque ; les ressources ré-embarquées (`tests/test_embedded.py`).

**Pas vérifié** : MSVC ; un vrai Windows.
**Choisi sans lui, et modifiable** : les décisions 23 à 27 de `docs/code-textuel.md`.

## Après la 0.62, pas encore dans une version : l'interface de l'éditeur

Demandée le 26 décembre 2026 : « il serait bien également d'améliorer l'interface de l'application (prévoir un dark mode, un
menu de paramètres, une interface plus érgonomique, plus proche d'un vrai programme professionnel ». La direction lui a été
montrée le jour même en cinq captures, avec une carte à trois choix ; il a choisi « Continuer ainsi ». `docs/interface.md`
garde son message, la carte et sa réponse. Fait sur une branche à part, sans changer le numéro de version :
- un thème sombre, au choix (clair, sombre, comme le système), que suivent le diagramme, la face-avant et ses graphes, les
  pages, l'aide, les instruments ; le thème clair garde ses couleurs, à la valeur près ;
- une barre de menus (Fichier, Édition, Affichage, Projet, Exécution, Outils, Aide), qui range les commandes existantes avec
  leurs raccourcis ; une barre d'outils à pictogrammes ; une barre d'état ; les trois panneaux autour de la feuille, qui se replient ;
- une fenêtre « Paramètres » (Ctrl+,) ; F1 pour l'aide ; un sujet d'aide, « Fenêtre, thème et paramètres » ;
- les préférences (thème, police, grille) retenues pour la personne, d'un workspace à l'autre, dans son fichier de réglages.

**Vérifié le 26 décembre, sous Linux** (g++ 13.3, clang++ 18.1, Chromium), sur l'arbre où `main` et son navigateur de
fichiers sont repris : 83 suites — les 72 de l'éditeur (`test_ui_*`) et onze voisines (l'API, l'application, les chemins,
la fenêtre des programmes, la face-avant, les graphes, les instruments) — rejouées une à une sur une copie figée, 509 essais,
aucun échec, 1 sauté (il lui faut un écran virtuel et `openbox`, absents de la machine). Parmi elles
`tests/test_ui_interface.py`, 21 essais alors : le thème clair à ses valeurs d'avant, les contrastes du sombre, aucune couleur
écrite hors des deux palettes, les préférences retenues et refusées, les menus à la souris et au clavier, la barre d'état,
les panneaux, les paramètres, sept tailles de fenêtre. `tools/controles.sh`, sans remarque : g++ et clang++ avec `-Wshadow`,
les branches Windows contre le faux Windows, les en-têtes, ESLint, les cinq essais node d'alors, et l'outil compilé pour Windows par
MinGW-w64 13 (croisé) — compilé, non exécuté. Les ressources ré-embarquées : `tests/test_embedded.py`, et quatre suites sur
le binaire autonome (`FILAIRE_DEV=0`). Les 45 captures du mode d'emploi sont refaites ; les 40 de la 0.62 ont
été comparées aux anciennes point par point, et les quinze qui s'en écartent de plus de 0,25 % regardées une à une.
Ajouté après cette passe : un vingt-deuxième essai de `tests/test_ui_interface.py` (« Enregistrer », « Annuler » et
« Rétablir » du menu suivent leur bouton de la barre d'outils), joué avec toute sa suite, ressources du disque puis embarquées.

**Pas vérifié** : Edge, qui est la fenêtre de `filaire.exe` ; un vrai Windows ; MSVC ; l'outil compilé pour Windows par
MinGW-w64 n'a pas été exécuté, ni sous Wine ni sous Windows ; « Comme le système » ailleurs que dans un Chromium à qui l'essai
dicte le réglage ; le sombre avec la police de l'utilisateur — ni Bahnschrift ni Segoe UI ne sont sur la machine des essais, où les deux polices
de l'interface ont le même repli.

Ce que cela coûte : la barre de menus et la barre d'état prennent 48 pixels de haut à la feuille. Les essais de l'éditeur et les
captures du mode d'emploi se font depuis dans une fenêtre plus haute (`FENETRE`, `tests/test_ui.py` ; `taille`, `tests/apercu.py`).

Trouvé au passage, et corrigé : dans la barre de la face-avant d'un VI qui n'est pas le VI principal, le mot « null »
s'affichait à la place de la case « IHM du programme » (présent dans la 0.62.0).

## Après la 0.62, pas encore dans une version : déboguer sur le diagramme

Demandé le 30 décembre 2026 (17 h 04 UTC), en tête d'un message que six chantiers se partagent : « il faudrait ajouter la
possibilité de faire du debug à la façon de labview ou l'on peut poser un breakpoint sur un fil ou une structure pour faire
du debug, mettre une sonde ou passer la souris sur un fil pour analyser la variable etc... ». `docs/debogage.md` garde ses
mots, ce qui lui a été annoncé et les décisions. Fait sur une branche à part, sans changer le numéro de version ni aucun
format :
- **des points d'arrêt** sur un bloc, une structure ou un fil, au clic droit ou par F9, posés et retirés pendant que le
  programme se compile, tourne ou attend, sans recompiler ; décoché, l'un d'eux reste à sa place sans arrêter ;
- **arrêté**, le programme attend, toutes ses tâches avec lui ; le VI s'ouvre sur le bloc où il en est. Continuer (F5 ou F8),
  bloc suivant (F10), entrer (F11), sortir (Maj+F11) ; la pile des appels, chacun avec ses valeurs ; F8 met en pause ;
- **les valeurs** : la souris sur un fil dit son nom, son type, la dernière valeur passée et combien de fois, même après la
  fin du programme ; une sonde la garde affichée, sur la feuille et dans l'onglet « Débogage », en bas ;
- pour un VI exécuté seul depuis sa face-avant et pour un programme à fenêtre aussi ; une DLL, dans son programme cible : F5 la
  compile, le lance, et ses appels s'arrêtent dans les VI ; une erreur que rien n'attrape montre le bloc d'où elle part, même
  sortie d'une tâche ou d'une boucle parallèle.

Le programme compilé avec « Débogage » fait tout cela lui-même (`resources/fl_debug.h`, `debug_transport.cpp`) : ni gdb, ni
rien à installer. Son code garde ses lignes ; sans « Débogage », pas une n'est différente.

**Vérifié le 30 décembre, sous Linux** (g++ 13.3, clang++ 18.1, Chromium) : trois suites neuves
(`tests/test_debogage_transport.py`, `test_debogage.py`, `test_ui_debogage.py`, 124 essais) ; les 57 exemples et leurs VI
exécutés seuls, dont le code garde ses lignes et se compile sans avertissement ; les suites du cœur rejouées avec tous leurs
programmes mis en débogage, même comportement ; les 101 suites de l'éditeur, 917 essais, sur une copie figée où les chantiers
du jour étaient réunis. Environ deux cent vingt fautes posées exprès dans le code neuf, une à la fois : les essais les voient
toutes, dont une quarantaine depuis qu'ils ont été complétés pour cela, sauf six, qui ne changent que la vitesse, la mémoire
ou rien. **Sous Wine** : le banc du programme débogué, l'outil de Windows, d'un point d'arrêt jusqu'à « Arrêter », et une DLL
dans son programme cible (`tests/test_windows.py`). Par un script à part, sur un écran virtuel : un programme à fenêtre de
bureau, qui répond pendant l'arrêt.
Trouvé par un de ces essais, machine chargée, et corrigé : F5 pressé aussitôt après un changement du projet — la ligne de
commande, une option, une variable globale, un type, une macro — pouvait partir avec ce qu'il y avait avant.
**Essayé sur son PC le 31 décembre** (Windows 11, g++ 16.1, Edge ; « Tu peux utiliser le PC il est dispo pour 3H ») :
les trois suites du débogage y passent, 85 essais par les demandes que fait l'éditeur, 36 dans Edge sans fenêtre ; puis, dans
la vraie fenêtre d'Edge, au clavier et à la souris de Windows, les points d'arrêt, le pas à pas, la bulle, une sonde ; une
fenêtre de bureau arrêtée huit secondes, qui répond toujours. `docs/debogage.md`, « L'essai sur son PC », a le détail.
**Trouvé là, et corrigé** : un défaut de MinGW-w64, sans rapport avec le débogage — un programme à tâches ou à boucle
parallèle plantait ou se bloquait de temps en temps sous Windows, depuis la 0.33, quand un de ses fils d'exécution finissait
(`docs/architecture.md` § 6, « Ce que chaque fil a à lui ») ; un fichier qu'un autre programme tient un instant, et que l'outil
n'insistait pas pour remplacer, ou pour ôter avant l'édition de liens ; une console qui ne disait pas qu'un antivirus retenait
le programme — jusqu'à vingt-six secondes avec Norton 360, à chaque lancement —, et « Arrêter », qui ne le tuait alors qu'une
fois parti ; un programme suspendu pour toujours, quand l'outil était tué pendant ce temps ; une bulle ouverte trop tôt, qui
restait sans valeur.
**Pas vérifié** : MSVC, un PC ARM64, un autre antivirus.
**Limites** : l'intérieur d'un nœud de code C++ s'exécute d'un trait — le pas à pas dans du C++ demanderait gdb — ; une
valeur se lit, elle ne se change pas ; un projet C/C++ sans diagramme ne se débogue pas. Compilé avec
« Débogage », un programme est plus lent : trois millions de tours d'une boucle presque vide passent de 0,17 à 2 s
quand Filaire le suit (`docs/debogage.md`, « Ce que cela coûte »).
**Choisi sans lui, et modifiable** : les décisions 1 à 25 de `docs/debogage.md` ; ce qui pèse le plus : un arrêt arrête
toutes les tâches ; le premier point d'arrêt coche « Débogage » ; les touches sont celles de Visual Studio ; les points
d'arrêt restent dans `build`, hors de git.

## Après la 0.62, pas encore dans une version : une même disposition sur chaque page

Demandée le 30 décembre 2026 à 17 h 04 (temps universel), dans un long message dont `docs/interface.md` garde la part :
des bandeaux qu'on replie, une palette à gauche sur la face-avant comme sur la vue web, des fiches moins brouillonnes, des
boutons qui ne flottent plus sans lien, « quelques mots clés » et un « ? » à la place des textes. Fait sur une branche à
part, sans changer le numéro de version, ni un format, ni le C++ généré :
- **les volets** : les colonnes de gauche et de droite se replient par un chevron à leur tête, et laissent au bord une
  bande de 26 pixels, où le nom de leurs volets les rouvre ; les deux volets de gauche se replient aussi l'un sans
  l'autre ; la limite d'une colonne se tire. Tout est retenu d'une séance à l'autre, dans le navigateur ;
- **la boîte à outils** suit la page : les blocs sur un diagramme, les éléments d'une IHM sur une face-avant et dans
  l'onglet « Vue web », sous les mêmes noms, avec la même recherche. Sur une face-avant, une forme arrive avec la variable
  qu'elle montre (`docs/face-avant.md`, décisions 550 à 557) ;
- **les barres** de la vue web et de la face-avant tiennent sur une ligne, en groupes séparés d'un trait, dans le même
  ordre. « Enregistrer » n'est plus dans celle de la vue web : la barre d'outils l'a déjà ;
- **les fiches** ont une ligne par réglage et des sections qui se replient. Une explication se lit au survol ou derrière
  un « ? » ; à l'écran restent l'état des choses (« 3 onglets ; ici, 1 élément ») et ce qui ne va pas ;
- **les pages d'un projet** tiennent dans leur feuille : le tableau d'une classe et celui des macros, dont les boutons se
  cachaient à droite dans une fenêtre de 1440 pixels, se plient sur deux lignes par entrée quand la place manque ;
- **les fenêtres posées par-dessus** suivent les mêmes règles : « Paramètres » a une ligne par réglage, « Instruments » une
  barre en groupes et une console sur trois lignes ; « Ajouter un exemple », les noms à gauche sous une recherche qui lit
  aussi les descriptions, et à droite celle de l'exemple choisi. Dans l'onglet « Vue web », « Style », « Script »,
  « Aperçu » et la note d'une page écrite à la main n'ont plus que quelques mots et un « ? » ;
- **les barres de défilement** de l'éditeur sont fines, à la couleur du thème ; ce que montre un programme garde celles du
  système.

Tout est dans l'éditeur (`web/`). Du cœur, seuls deux messages de `src/view.cpp` ont changé : ils nomment un réglage par
son nom d'aujourd'hui. `docs/architecture.md` § 9, « Volets, barres et fiches », dit comment c'est fait et ce qu'un
écran de plus doit suivre.

**Vérifié le 30 décembre, sous Linux** (g++ 13.3, Chromium) :
- **les 95 suites de l'éditeur**, quatre fois en entier, sur des copies figées. La première passe, 830 essais, en a vu dix
  échouer : les uns lisaient l'ancienne disposition ; les autres montraient des défauts du lot, corrigés. Le plus sérieux :
  un clic sur le nom d'un réglage ouvrait son « ? » au lieu d'aller à sa commande, et un lecteur d'écran n'annonçait plus
  la commande par son nom. La seconde, après ces corrections, 792 essais : quatre échecs, tous dans l'essai lui-même
  (l'un lisait une ligne où un « ? » est venu, un autre comptait sur la durée d'un message, deux cliquaient au milieu d'un
  bloc de code, tombé entre deux lignes depuis que la feuille est moins large de quinze pixels) ; retouchés, ils passent.
  La troisième, après les tableaux qui se plient et les barres de défilement : 802 essais, trois échecs.
  Deux essais lisaient un style et une classe là où ils ne sont plus. Le dernier, plus ancien, trouvait puis mesurait la
  poignée d'un nœud pendant que le retour de la vérification le redessinait : 36 mesures sans réponse sur 2 492, aucune
  depuis qu'il la lit d'un coup. Retouchés, ils passent. La quatrième, après les fenêtres posées par-dessus : 805 essais,
  neuf échecs, de trois causes. Le même essai, à sept tailles de fenêtre : dans « Ajouter un exemple », le bouton de choix
  d'une ligne n'était plus qu'un pixel sous son nom ; il tient maintenant toute la ligne, sans dessin. Un essai lisait
  l'ancienne phrase d'une vue vide. Le dernier lisait en deux temps, lui aussi, le retrait d'une ligne de macros : 30
  lectures vides sur 4 265, aucune d'un coup. Les suites qui lisent ce qui a changé depuis, rejouées : 102 essais, aucun
  échec ;
- **les suites du cœur** qui lisent la page, les fiches ou leurs messages, et celles des programmes à IHM : vingt-sept,
  517 essais, aucun échec. 79 essais de la fenêtre de bureau sont sautés, faute de la SDL3 du poste, d'openbox et de
  xdotool : le programme qu'ils compilent est celui d'avant ;
- **chaque fiche, mesurée** : 534 fiches, celles de 210 sortes de blocs, de 209 éléments de faces-avant et de 115 éléments
  de vues web, dans les 57 exemples. Aucune commande écrasée, aucun choix coupé qui pouvait prendre la largeur, rien qui
  dépasse de la colonne. Chromium joue les essais sans barres de défilement : la mesure leur laisse quinze pixels, et a
  montré ainsi un nom sur trois lignes et une page qui dépassait de six pixels, corrigés ;
- **ce qui ne devait pas changer** : les styles calculés de tous les diagrammes des exemples (1 850 sortes d'éléments), des
  menus, des pages et des boîtes (530) sont ceux d'avant, au centrage du texte d'un bouton et à la hauteur d'une ligne
  près ; seul le tableau d'une classe, qui se plie, change de dessin. C'est ce qui a montré deux défauts qu'aucune suite ne
  voyait : une classe de la page effaçait le bandeau des blocs de mise en forme, une autre élargissait les menus de la
  barre ; un essai garde maintenant chacun des deux ;
- **93 défauts posés exprès**, un à la fois, dans les volets, les palettes, les barres, les fiches, les fenêtres et la
  feuille de style. Douze n'étaient vus par aucun essai : ils le sont maintenant. Un treizième a montré un critère de
  recherche qui ne servait à rien, retiré ;
- `tools/controles.sh` : sans remarque — g++ et clang++ avec `-Wshadow`, les branches Windows contre le faux Windows, les
  en-têtes, ESLint, les cinq essais node. MinGW-w64 n'est pas sur la machine : l'outil n'a pas été recompilé pour Windows ;
- les ressources ré-embarquées : `tests/test_embedded.py`, et trois suites de l'éditeur (volets, mise en page, reprise de la
  page) sur le binaire autonome (`FILAIRE_DEV=0`).

Trouvés en complétant ces essais, et corrigés : la palette des éléments s'ouvrait à mi-hauteur, là où l'on avait fait
défiler celle des blocs ; et, plus ancien que ce lot, un bloc pris d'un clic dans la palette ne se rendait pas avec Échap,
le clavier étant resté dans la colonne. La palette d'une vue ne comptait pas une variable qu'un graphe trace en plus de la
sienne, ni celle que lient des onglets, et « Poser les entrées et les sorties » leur donnait un second élément. Un essai de
la fenêtre de bureau échouait sur un poste sans SDL3, au lieu d'être sauté. Dans le menu de pose, une plaque refermée par
Échap se rouvrait si la souris venait d'arriver sur sa tuile : trouvé et corrigé par le fil des projets textuels, repris ici.
Quatre des autres lots du même jour ont repris cette disposition avant sa fusion, et en ont signalé trois défauts, corrigés :
la limite d'une colonne recouvrait trois pixels de la page, un module des fiches ne se chargeait plus sans navigateur, et
les menus élargis.

**Relu sur les captures, le 31 décembre**, une fois réunis les autres lots du même jour : les captures du mode d'emploi
(`docs/*.png`) montraient encore la disposition d'avant. Rejouées par `tests/apercu.py`, comparées aux anciennes, puis
regardées une à une : des 77, 60 sont remplacées ; les autres ne différaient que par une valeur mesurée ou quelques
pixels. `vue-bureau-menus.png` n'a pas de scène : elle est restée. Les légendes du mode d'emploi disent ce que
montrent les nouvelles. Ces images ont montré ce que les essais ne mesuraient pas, corrigé avec elles :
- une phrase à la place d'un nom : les bornes d'une structure, dans sa fiche, ont maintenant un nom et un type, et le
  reste derrière un « ? » ; l'action mécanique d'un bouton n'est plus expliquée sous elle, mais derrière le sien ;
- des noms coupés : bien des projets, dans l'arborescence, par leurs propres boutons — « + VI » et « ⋯ » viennent au survol,
  ou quand le clavier y arrive, et plus aucun nom n'est coupé dans les 59 exemples dépliés (432 lignes) ; le projet
  actif, dans une barre d'outils à moitié vide, qui passait aussi sur deux lignes à certaines largeurs de fenêtre (ses listes
  se resserrent maintenant d'elles-mêmes) ; le champ des arguments, au-dessus de la console, dont le nom s'abrège au lieu de
  se couper ; « Synchronisation », au menu de pose ;
- les champs d'un cluster et les variables globales, qui se plient comme les classes et les macros quand la page est étroite ;
- un deux-points, un point-virgule, un guillemet fermant en tête de ligne, un guillemet ouvrant en fin de ligne : 3 561 signes
  doubles dans l'aide, 1 362 dans 389 fiches, plus aucun n'est mal placé ;
- des titres coupés, des mots qui manquaient, une colonne de noms de travers dans « Programme simulé » ; la page d'une
  bibliothèque, dont la fiche parlait d'un bloc sélectionné ;
- **des bornes noires au bout d'un fil de couleur** : le tunnel, le registre à décalage, le sélecteur d'une énumération, d'un
  cluster, d'un objet, d'un U8 (`typeClass`, `docs/architecture.md` § 9). Un vrai défaut de l'éditeur, que rien ne lisait ;
- des exemples mal rangés : une sortie de `DemoSon` cachée sous un bloc, des tunnels posés sur la borne « N », des commentaires
  barrés par des fils. Vingt-deux projets rangés ; un essai parcourt maintenant les 310 cadres des 101 VI et refuse ce qui se
  gêne : 86 fautes sur les fichiers d'avant, aucune depuis. Le C++ généré est le même, hors deux instructions sans rapport dont
  l'ordre s'inverse dans `DemoSon`, et une espace insécable de plus dans le texte de deux vues.

**Vérifié le 31 décembre**, sous Linux, quatre suites à la fois, sur des copies figées de l'arbre. Les 104 suites de
l'éditeur : 1 000 essais, un échec, un essai qui cherchait dans une fiche une phrase passée derrière un « ? » ; retouché, il
passe. Après les corrections venues des images suivantes, les 62 suites qu'elles touchent, dont 54 de l'éditeur : 791 essais,
aucun échec. `tests/test_son.py` et `tests/test_video.py`, que l'absence de SciPy et d'OpenCV fait sauter en entier : 26
essais passent une fois ces modules installés. Après la barre d'outils et le dernier exemple rangé, les dix-huit suites qui
passent par eux : 255 essais, aucun échec. `tools/controles.sh` : sans remarque. Les ressources ré-embarquées
(`tests/test_embedded.py`). Le C++ des 59 exemples, engendré par le même outil avant et après leur rangement, puis comparé.
Trois essais de plus : le signe double qui suit son mot, les diagrammes des exemples, la barre d'outils à chaque largeur de
fenêtre ; les deux derniers échouent sur les fichiers d'avant.

**Pas vérifié** : Edge, qui est la fenêtre de `filaire.exe` ; un vrai Windows, dont la police (Bahnschrift) n'a pas les
largeurs de celle qui la remplace ici : les fiches et les barres sont à regarder chez lui ; Firefox ; un écran tactile, où
rien ne se survole ; une passe complète des suites (`tools/verifier.sh`).
**Limites.** La description d'un bloc reste écrite dans sa fiche, exprès : c'est elle qu'on vient y lire. Les réglages
« Oui / Non » sont encore des listes. Dans une fenêtre étroite, colonnes ouvertes, les pages d'un projet défilent encore de
côté : les variables globales et les macros à partir de 1 240 pixels, les types de 1 200.
**Choisi sans lui, et modifiable** : les décisions 550 à 557, et ce que `docs/interface.md` range sous « Ce qui a été
choisi sans lui ».

## Après la 0.62, pas encore dans une version : les options d'un projet, et le programme cible d'une DLL

Demandé le 30 décembre 2026, à 17 h 04 : « un menu projet qui pourrait être interessant d'analyser pour améliorer le notre,
comme par exemple les différentes options de build d'un projet », et « lorsque l'on fait un projet dll on puisse définir une
programme cible avec des lignes commandes (comme dans CPM) ». `docs/options-projet.md` garde ses mots, ce que fait CPM, ce qui
a été choisi sans lui. Fait sur une branche à part, sans changer le numéro de version :
- `project.json`, au format 3, porte les options du projet ; un projet qui n'en a pas ne change pas ;
- la page « Options du projet » : sept rubriques, une recherche, une vue d'ensemble, les lignes de commande ;
- le programme cible d'une bibliothèque, ses arguments, son dossier, ses variables ; « Exécuter » compile, puis le lance ;
- des étapes avant et après la compilation, la copie du résultat, l'icône et la version, « Nettoyer » ;
- le menu du projet, regroupé ; la ligne de commande de la console, gardée dans le projet ; `filaire clean` ;
- le C++23, et la norme des fichiers C.

`docs/architecture.md` § 4 (« Options d'un projet »), § 7 (« Avec les options du projet », « Programme cible ») et § 9
(« Options du projet ») dit comment c'est fait.

**Vérifié le 30 décembre, sous Linux** (g++ 13.3, clang++ 18.1, Chromium) **et sous Wine** (MinGW-w64 croisé, GCC 13), sur
l'arbre où l'interface de la pull request 33 et les projets sans diagramme sont repris :
- **les essais du lot** : `tests/test_options_projet.py` (20), `tests/test_programme_cible.py` (8), `tests/test_processus.py`
  (2), `tests/test_ui_options.py` (20), et `test_un_programme_cible_et_des_options` (`tests/test_windows.py`) : une DLL et le
  programme qui la charge, l'icône et la version relues dans le fichier produit, la console cachée, les étapes ;
- **ces essais, éprouvés** : 91 fautes posées exprès, une à une, 44 dans la page et 47 dans le cœur. 42 étaient vues ; les essais
  qui manquaient sont écrits, et toutes le sont, sauf une que rien ne peut montrer : les étapes d'après la compilation comptent
  deux fois dans ce qui est à refaire, par elles-mêmes et par le `CMakeLists.txt` qui les nomme ;
- **les exemples** : à ressources égales, le code généré et les lignes de commande des 57 que `main` a aussi, dans les deux
  modes, avec g++ et avec clang++, sont ceux de `main` ; un `CMakeLists.txt` met maintenant ses dossiers entre guillemets ;
- **les 125 suites hors de l'éditeur** : 2 257 essais passent, 5 échouent, 116 sont sautés faute d'outils. Deux des cinq
  refusaient ce qui s'accepte maintenant — un `project.json` au format 3, le C++23 —, et sont avancés ; deux mesurent des
  délais, et passent rejoués seuls ; le dernier est l'arrêt de Wine connu de `test_un_fil_detache_tourne_toujours`. Les
  essais sautés, ceux de la fenêtre de bureau, ont été joués ensuite, avec la SDL3 du poste et un écran virtuel : les trois
  suites passent (157 essais, un sauté). `test_une_fenetre_de_bureau` échouait déjà dans `main` : il compilait la fenêtre
  sans `IMGUI_USE_WCHAR32`, qu'elle exige depuis la pull request 30 ;
- **les 100 suites de l'éditeur** : 859 essais passent. Deux lisaient ce que la réunion avait changé, l'entrée « Nouveau
  fichier C/C++ » rangée sous « Ajouter » et le nom d'une barre : avancés, et rejoués ;
- **après les dernières reprises des deux autres branches**, les 29 suites qu'elles touchent (319 essais) : deux échecs, une
  liste de la page qui coupait son choix à 1280 points, et un essai des macros qui lisait une page en train de se redessiner ;
  corrigés, et rejoués. Puis, leur dernier état repris (les fenêtres posées par-dessus, les boîtes en quelques mots), 26 suites,
  318 essais : un échec, un essai qui cherchait « Nouveau fichier C/C++ » hors d'« Ajouter » ; avancé, et rejoué ;
- **sur l'arbre des trois branches réunies**, celui que `main` a depuis la pull request 35, les 111 suites hors de l'éditeur qui
  se servent de l'outil : 1 376 essais passent, un est sauté, aucun échec ;
- **au g++ 16.1 de Windows**, la version du compilateur de l'utilisateur (WinLibs, lancé sous Wine), avec le `windres.exe` et le
  `ar.exe` du même dossier : l'essai du programme cible, ceux des projets textuels et du débogage ; les 448 fichiers générés des
  58 exemples, avec et sans « Débogage », sans un avertissement. Il en donnait deux que g++ 13 et clang++ 18 ne disent pas, l'un
  dans l'outil, l'autre dans le runtime du débogage : corrigés ;
- `tools/controles.sh` : aucun avertissement de g++, de clang++, ni de MinGW, aucun en-tête oublié, rien d'ESLint, les six
  essais node ;
- les ressources ré-embarquées : `tests/test_embedded.py`.

Trouvés en vérifiant et en relisant, et corrigés :
- un dossier à copier à côté du programme, écrit avec une barre à la fin (« notices/ »), partait à la racine du disque ; une
  ancienne version de la DLL, prise avec « lib/*.dll », se livrait à la place de la neuve ; le dossier du projet, copié, y
  grossissait à chaque compilation (`test_un_dossier_a_copier`) ;
- une étape écrite `%NOM%` n'était comprise que sous Windows, `${NOM}` que sous Linux ;
- renommer un projet dont la ligne de commande n'était pas encore dans `project.json` affichait « Projet introuvable » ;
- F5 et Ctrl+B ne validaient pas le champ où l'on tape encore, ce que Ctrl+S faisait déjà : le programme partait avec
  l'ancienne option, ou l'ancienne valeur d'une constante changée dans sa fiche (présent dans la 0.62.0) ;
- un programme du Microsoft Store, Python par exemple, n'aurait pas été trouvé comme programme cible : la documentation de
  Windows le dit, un vrai Windows ne l'a pas montré ;
- « Nettoyer » laissait l'ancien programme d'un projet qui avait changé de nom, et le nommait comme un fichier de l'utilisateur, dès
  qu'une compilation avait suivi : la marque de la compilation n'en gardait que le dernier nom ;
- une carte de la vue d'ensemble débordait dans une fenêtre de 1280 points, et des listes coupaient leur choix :
  `test_rien_ne_depasse` mesure depuis chaque rubrique dans quatre tailles de fenêtre, et le compilateur à chaque pas de 1600
  à 1000 points. La page garde la place de sa barre de défilement.

**Pas vérifié** : un vrai Windows ; Edge ; MSVC, dont les lignes de commande sont écrites et comparées à ce qu'on en attend
(`tests/banc_sortie_msvc.cpp`), jamais exécutées ; une DLL chargée par un vrai logiciel, un tableur ou un banc de mesure ; un
programme cible qui a sa propre fenêtre, ou qui vient du Microsoft Store (son alias n'a été vu que d'un faux Windows,
`tests/banc_dossiers_windows.cpp`).

**Limites.** Deux modes. Pas de projets à compiler d'abord, ni de programme cible pris dans un autre projet. La console d'un
programme cible est celle de Filaire. Les options ne s'exportent pas.

## Après la 0.62, pas encore dans une version : plusieurs fenêtres dans une IHM

Demandé le 30 décembre 2026 à 17 h 04 (temps universel), dans le message que six chantiers se partagent : « pouvoir
poser plusieurs ecran distinct à la façon d'un CVI (en plus des ecran/onglets) », « un panel peut en dépendre d'un autre
ou non (panel parent) », « naviguer vers le bas sur les vue web et ui designer ». Sa réponse à une carte, à 17 h 26 :
« Dans son parent, comme CVI ». Ses mots, la carte et les décisions 500 à 521 sont dans `docs/face-avant.md`. Fait sur
une branche à part, sans changer le numéro de version ; les formats 56 des VI et 12 des vues :
- **une fenêtre de plus**, « Fenêtre » dans la palette : un titre, une taille, ses éléments. Avec une fenêtre parente,
  elle s'affiche à l'intérieur d'elle, se déplace par son titre et se ferme avec elle ; sans, c'est une vraie fenêtre.
  Ouverte ou fermée au départ, au centre ou à une place ; modale ; sans croix, fixe, toujours devant ;
- **l'ouvrir, la fermer** : un bouton ou un article de menu d'une vue, le nœud « Méthode » (« Ouvrir la fenêtre »,
  « Mettre au premier plan », « Fermer la fenêtre »), la propriété « Ouverte », `filaire.ouvrir(nom)` dans un script.
  « Fenêtre fermée » dit au diagramme ce que l'utilisateur a fermé, par une structure d'événements ou un VI de rappel ;
- **partout** : une vue dans un navigateur, sa fenêtre de bureau, son aperçu, une page reprise à la main ; la face-avant
  d'un VI, IHM du programme ou exécutée dans l'éditeur, où les fenêtres restent sur la feuille ;
- **une planche dans les deux éditeurs** : la fenêtre du programme et les autres côte à côte, un onglet chacune, et un
  fond qui défile vers le bas et vers la droite, même quand il n'y en a pas d'autre ;
- un exemple, `DemoVueFenetres`, une étuve simulée à six fenêtres ; un sujet d'aide ; deux captures
  (`docs/vue-fenetres.png`, `docs/fenetres.png`).

**Vérifié les 30 et 31 décembre, sous Linux** (g++ 13.3, clang++ 18.1, Chromium) : quatre suites neuves
(`tests/test_fenetres_ihm.py`, `test_ui_fenetres.py`, `test_vue_bureau_fenetres.py`, `test_ui_fenetres_editeur.py`, 87
essais) ; puis, sur l'arbre réuni avec les pull requests 32 à 38, les 243 suites, 3 646 essais, quatre ou cinq suites à
la fois. Trois échecs, tous dans des essais, corrigés et rejoués : un essai de l'aide attendait encore la liste des
formes d'avant l'horloge ; une faute posée dans `fl_panel.h` n'y trouvait plus son texte ; sous Wine, un essai neuf
laissait son programme en marche, et la fenêtre du suivant ne s'ouvrait pas. `tools/controles.sh` : sans remarque. À la
main, dans de vraies fenêtres d'application (`--app=`), avec un gestionnaire de fenêtres : cinq défauts que ces suites
ne voyaient pas, corrigés, chacun avec son essai — une taille fausse quand le diagramme écrit plusieurs réglages de
suite ; « Mettre au premier plan » sans effet ; la fenêtre du programme qui restait derrière celle d'où l'on y ouvrait
quelque chose ; une fenêtre qui se rouvrait plus bas de la hauteur de sa barre ; toutes agrandies quand celle du
programme l'était.
**Sous Wine** : les fenêtres de bureau du banc, à la vraie souris ; la fenêtre d'un faux navigateur, mise devant par son
titre, puis agrandie seule (`tests/test_windows.py`). **Au g++ 16.1 de Windows**, la version de son compilateur
(WinLibs, sous Wine) : une vue, une vue de bureau, une face-avant et `DemoVueFenetres` compilées en « strict », et les
cinq fichiers du runtime qu'elles prennent, sans un avertissement ; les fenêtres de bureau, jouées.
Corrigé en passant : « Dupliquer », dans la fiche d'un panneau ou d'onglets, ne recopiait pas ce qu'ils contiennent.
**Sur son PC, dans la nuit du 30 au 31 décembre**, une fois le lot dans main. Son accord, écrit le 31 à 1 h 21 (temps
universel) : « Tu peux utiliser le PC il est dispo pour 3H après quoi il se mettera en veille ». Windows 11 26H2, Edge
159, un écran de 2560 × 1600 à 150 %, g++ 16.1 ; dans un dossier à part, supprimé ensuite. `tests/natif_ihm.py` y joue
`DemoVueFenetres`, le banc des essais dans une vue et sur une face-avant, et le banc en fenêtres de bureau, avec de
vrais clics et de vraies touches : 74 contrôles, tous bons au dernier passage. Une fenêtre s'ouvre sans clic, sans barre
d'adresse, à sa place et à sa taille, devant les autres ; « Mettre au premier plan » l'y ramène, avec ou sans clic ; la
croix et Alt+F4 la ferment, et le diagramme l'apprend ; tout se ferme avec le programme.
Quatre défauts que rien n'avait montrés sous Linux, corrigés, chacun avec son essai :
- la page d'un programme restait vide une fois sur deux : la fin d'une réponse de plus de 64 Ko se perdait quand la
  connexion se fermait trop tôt (`docs/architecture.md` § 8, « La fin d'une longue réponse »), trois demandes sur
  soixante dans un programme, une sur trois cents dans l'éditeur. Avec la correction, aucune sur 3 900 ;
- à 150 %, une fenêtre grandissait d'un pixel ou deux chaque fois qu'on la rouvrait ;
- un long texte dans une petite boîte écrasait son libellé ;
- à 150 %, un tableau dont les colonnes tenaient dans sa largeur montrait quand même une barre de défilement.
**Et 221 fautes posées dans le code** de ce lot, une à une, pour voir si les essais les voient : celles qu'ils ne
voyaient pas ont leur essai — quarante de plus en tout —, sauf cinq, sans effet qu'un essai puisse voir. Cinq autres
défauts trouvés là et en préparant l'essai, corrigés : avec deux écrans, une fenêtre se rouvrait sur celui du programme
(décision 521) ; Tab quittait une fenêtre modale ; des champs redevenaient réglables quand le diagramme avait fini ; une
fenêtre rouverte donnait le clavier au bouton qui l'avait fermée ; la barre de titre montrait un instant l'adresse du
programme.
**Pas vérifié** : l'éditeur de ces fenêtres dans Edge ; MSVC ; deux écrans réglés à des échelles différentes ; dans
Edge, une fenêtre laissée sur l'autre écran — le PC n'en avait qu'un d'allumé.
**Limites.** Chaque fenêtre existe du début à la fin du programme, en un seul exemplaire : rien ne se charge ni ne se
libère. Une fenêtre dépendante ne sort pas de sa parente. Une modale ne fait pas attendre le diagramme, et il ne peut
pas refuser une fermeture. La face-avant d'un sous-VI ne s'ouvre pas quand on l'appelle. Sur une face-avant, un bouton
n'ouvre rien de lui-même : c'est au diagramme. Dans un navigateur, la croix, les bords et le premier plan d'une fenêtre
à part sont l'affaire du système ; sous Linux, elle ne passe devant qu'à la suite d'un clic ou d'une touche. L'outil
d'avant ce lot refuse une vue ou un VI à plusieurs fenêtres, en disant que son format est plus récent.
**Choisi sans lui, et modifiable** : les décisions 501 à 521 de `docs/face-avant.md`. Ce qui pèse le plus : une fenêtre
qui ne dépend d'aucune a sa place dans la barre des tâches ; « Fenêtre fermée » vient après coup ; fermée, une fenêtre
garde ses valeurs et sa place ; la taille qu'on lui donne est celle de son contenu ; « Exécuter ce VI » laisse toutes
les fenêtres sur la feuille.

## Après la 0.62, pas encore dans une version : un projet en 32 ou en 64 bits

Choisi le 31 décembre 2026, à 0 h 16, par carte : « Oui, 32 ou 64 bits, au choix du projet ». `docs/options-projet.md` garde sa
réponse, et ce qui a été choisi sans lui. Fait sur une branche à part, sans changer le numéro de version :
- « Architecture », dans la rubrique « Sortie » : celle du compilateur du workspace, 32 bits ou 64 bits (« build.bits » dans
  `project.json`) ; la barre d'état montre celle qui n'est pas d'office, et son menu la change ; `--bits 32|64` en ligne de
  commande ;
- le second compilateur se trouve : à côté du premier, dans le PATH, aux endroits habituels, ou celui que nomme `FILAIRE_GXX32` ;
  sans lui, la page et la compilation disent où en déplier un ;
- un programme 32 bits calcule par SSE2, comme en 64 bits : les mêmes nombres ;
- un programme cible, ou une DLL que le projet appelle, de l'autre architecture s'annonce, avec un bouton qui y met le projet ;
- une DLL 32 bits s'appelle depuis un diagramme : ses fonctions `__stdcall` se trouvent sous le nom que leur donne Visual Studio
  comme sous celui de MinGW, et son en-tête se lit sans `_WIN64`.

`docs/architecture.md` § 4 (« Options d'un projet »), § 7 (« 32 et 64 bits ») et § 12 dit comment c'est fait.

**Vérifié le 31 décembre, sous Linux** (g++ 13.3 avec `g++-multilib`, clang++ 18.1, Chromium) **et sous Wine** (MinGW-w64 croisé,
GCC 13, en 64 et en 32 bits), sur l'arbre où la pull request 39 est reprise :
- **les essais du lot**, dans `tests/test_options_projet.py` (25), `tests/test_programme_cible.py` (10),
  `tests/test_ui_options.py` (21), `tests/test_dll.py` (9) et `tests/test_dll_entete.py` (10) ; et, sous Wine,
  `test_une_dll_en_32_bits`, `test_une_dll_appelee`, en 64 et en 32 bits (`tests/test_windows.py`) ;
- **ces essais, éprouvés** : 53 fautes posées exprès, une à une, 39 dans le cœur et 14 dans la page. 48 étaient vues ; les essais
  qui manquaient sont écrits, et toutes le sont ;
- **les suites d'avant, rejouées en 32 bits** : 86 de celles qui compilent et lancent des programmes, 1 125 essais, avec un g++ qui
  ne fait que du 32 bits — 85 avant de reprendre la pull request 39, et la sienne ensuite. 1 107 passent. Les 18 autres fabriquent
  eux-mêmes un fichier en 64 bits, un faux système de son ou un programme qui appelle la DLL : 15 passent quand ce fichier est
  aussi en 32 bits. Des trois derniers, deux chargent une DLL dans le Python du poste, en 64 bits, et un attend `obj/release`, qui
  est là `obj/release-32` ;
- **les exemples** : le code généré et les 1 660 lignes de commande des 59, dans les deux modes, avec g++ et avec clang++, sont
  ceux de `main` ; compilés et lancés en 32 bits, ils calculent les mêmes nombres qu'en 64 ;
- **au g++ 16.1 de Windows**, la version du compilateur de l'utilisateur, avec les deux archives de WinLibs dépliées côte à côte,
  sous Wine : l'outil trouve la seconde, fait la DLL 32 bits, son icône et sa version ; son programme cible la charge. Le code
  généré des 58 exemples à diagrammes s'y compile en 32 bits sans un avertissement ; `DemoBlocsCpp`, `DemoTextuel` et `DemoDll`,
  qui appelle le `msvcrt.dll` 32 bits, y sont faits et lancés par l'outil. Sa page, servie de là, nomme le compilateur trouvé, ou
  le dossier où en déplier un ;
- **les 30 suites que le lot touche**, dont celles de l'aide, des projets et de l'interface : 450 essais passent, aucun échec ;
- `tools/controles.sh` : aucun avertissement de g++, de clang++, ni de MinGW, aucun en-tête oublié, rien d'ESLint, les six
  essais node ; les ressources ré-embarquées (`tests/test_embedded.py`).

Trouvés en vérifiant, et corrigés :
- une fonction `__stdcall` d'une DLL 32 bits faite par MinGW restait introuvable : elle y est sous « nom@8 », quand Visual Studio
  écrit « _nom@8 », le seul que le runtime cherchait ;
- le g++ 64 bits de WinLibs accepte `-m32` sans avoir les bibliothèques qu'il faut, et nomme les siennes par un autre chemin :
  l'outil le croyait capable des deux, et l'édition de liens échouait ;
- sans les instructions SSE2, g++ calculait en 32 bits sur 80 bits, et le dernier chiffre d'un résultat changeait ;
- « Nettoyer » laissait le fichier `.def` d'une DLL de Windows, en 64 bits aussi.

**Pas vérifié** : un vrai Windows ; Edge ; MSVC, dont le choix (`vcvars32.bat`) est écrit et n'a jamais été exécuté ; une DLL
32 bits chargée par un vrai logiciel, ou la vraie DLL 32 bits d'un fournisseur.

**Limites.** Une architecture à la fois. La fenêtre de bureau d'une vue n'existe qu'en 64 bits : le projet le dit. Le compilateur
32 bits ne se choisit pas dans la page.
## Après la 0.62, pas encore dans une version : des popups sur le diagramme

Demandées le 31 décembre 2026, à 1 h 03 et 1 h 05 (temps universel) : « rajouter des blocs popup avec des popup pouvant
contenir des checkbox, du texte des images, un bouton A (1) et un bouton B(0) », « forcer à ce que tous soit cocher pour
passer à la suite », « une popup prompt ou l'utilisateur saisie du texte », « diversifier les popup et leurs
parametrages » ; puis « des popup ou on affichage seulement de l'information » et « définir la nature de la popup pour
afficher un logo et un style en fonction ». Ses deux messages entiers, l'annonce et les décisions 580 à 597 sont dans
`docs/face-avant.md`. Fait sur une branche à part, sans changer le numéro de version, ni aucun format :
- **six blocs**, le groupe « Popup » de la famille IHM : « Popup », « Popup à cocher », « Popup à choix », « Popup de
  saisie », « Popup de nombre », « Notification ». Le titre, le texte, les cases s'écrivent dans la fiche du bloc ou se
  câblent. « bouton » vaut 1 pour A, 0 pour B, 2 pour C, −1 sans réponse ; « validé ? » n'est vrai que pour A ;
- **leurs réglages** : de zéro à trois boutons et leurs textes ; une nature — neutre, information, réussite,
  avertissement, erreur, question —, son logo et sa couleur ; une image ; une croix ; un délai au bout duquel elle se
  ferme seule ; trois largeurs. A qui attend une case, toutes, une réponse, un texte ; une liste, un menu ou des boutons ;
  une ligne, un mot de passe, plusieurs lignes ; des bornes, une unité, un curseur ;
- **« Message », « Question » et « Saisir une valeur »** quittent la famille Console pour ce groupe ; les diagrammes qui
  s'en servent ne changent pas ;
- **partout le même dessin** (`web/js/dialogbox.js`) : la fenêtre d'une face-avant, une vue dessinée ou écrite à la main,
  la face-avant exécutée dans l'éditeur ; la fenêtre de bureau le refait aux mêmes mesures. Sans IHM, la console ;
- **dans l'éditeur** : le bloc porte le logo de sa nature et le début de son titre ; « Voir la popup », ou un double-clic,
  la montre telle que le programme l'ouvrira ; la vérification dit qu'une popup est vide ;
- **quatre choses de plus pour tout bloc du catalogue**, ceux des projets compris : une entrée qui s'écrit dans la fiche
  (`edit`), une ligne de code selon un réglage (`when`), une remarque de la vérification (`remarks`), une image facultative ;
- un exemple, `DemoPopups`, une étuve simulée dont chaque bouton ouvre une popup ; un sujet d'aide ; deux captures
  (`docs/popups.png`, `docs/popups-fiche.png`).

**Vérifié le 31 décembre, sous Linux** (g++ 13.3, clang++ 18.1, Chromium) **et sous Wine** (MinGW-w64 croisé, GCC 13, puis le
g++ 16.1 de WinLibs) :
- **les essais du lot** : `tests/test_popups.py` (9), `tests/test_popups_transport.py` (28), `tests/test_ui_popups.py` (17),
  `tests/test_vue_bureau_popups.py` (12), et deux de `tests/test_windows.py` : des programmes de Windows, l'exemple joué popup
  par popup, les six sortes dans une console et dans la fenêtre de bureau ;
- **ces essais, éprouvés** : 121 fautes posées exprès, une à une — 53 dans la page et l'éditeur, 27 dans le cœur, 41 dans la
  fenêtre de bureau —, en plus des seize que la suite du transport pose elle-même. 107 étaient vues ; les essais qui
  manquaient sont écrits, et toutes le sont ;
- **les exemples** : le C++ et les lignes de commande des 59 que `main` a aussi, dans les deux modes, avec g++ et avec clang++,
  sont ceux de `main`, sauf la page que portent dix d'entre eux ;
- **les 247 suites** : 238 en une passe, sur une copie figée, où 3 468 essais passent et 17 échouent. Quinze attendaient l'état
  d'avant — le module de plus que porte une page, le groupe qui a quitté la famille Console — et sont avancés ; les deux
  autres sont connus, l'un de Wine, l'autre d'une machine chargée. Les neuf autres suites, à part ;
- **au g++ 16.1 de Windows**, l'outil, l'exemple et la fenêtre de bureau se compilent sans un avertissement.

**Corrigé en passant**, dans la fenêtre de bureau : à 125 % et à 150 %, le bord de presque tout ce qui a des coins ronds
était flou — ce qui en restait, des onglets, une barre de menus, l'a été avec les familles de design — ; une liste
dépliée sortait de la fenêtre quand elle n'y tenait ni dessous ni dessus. Et, dans la fenêtre d'une face-avant, l'erreur
qui arrête un programme se montre comme une popup de nature « Erreur ».
**Pas vérifié** : Edge ; un vrai Windows ; MSVC.
**Limites.** Une popup à la fois ; elle ne sort pas de la fenêtre du programme, ne se déplace pas, et une boîte de Windows
passe devant. Trois boutons au plus ; une image au plus, fixe. Le diagramme ne referme pas une popup ouverte : ni
formulaire à plusieurs champs, ni barre de progression, que l'annonce garde pour la suite. Dans la console, un mot de
passe se voit pendant qu'on le tape.
**Choisi sans lui, et modifiable** : les décisions 580 à 597 de `docs/face-avant.md`, hors ce qui y est dit être de lui.
Ce qui pèse le plus : un sixième bloc pour les nombres, quand l'annonce en disait cinq ; pas de croix d'office, il faut
répondre ; après B, le bloc rend ce qu'il y avait au départ ; les trois boîtes d'avant gardées à côté des popups.

## Après la 0.62, pas encore dans une version : ces six lots, réunis

Le 31 décembre au matin, six pull requests étaient ouvertes à la fois, de la 40 à la 45 : 32 ou 64 bits, les fichiers dans
une IHM, le débogage et les fenêtres essayés sur son PC, les captures du mode d'emploi, les popups. Chacune se fusionnait
seule, mais les quinze paires étaient en conflit : la première fusionnée bloquait les cinq autres. L'utilisateur, le 31 à
9 h 12 (temps universel), la 40 fusionnée : « J'ai merge la pr 41 mais maintenant j'ai des merge conflit pour merge le
reste ». Elles sont réunies dans la 43, avec leurs validations telles quelles ; il l'a fusionnée à 9 h 17, et GitHub a
marqué les autres comme fusionnées.

**Deux défauts que seule la réunion montrait**, corrigés, chacun avec son essai :
- une popup qui s'ouvrait pendant qu'on choisit un fichier, dans une page qui a son propre explorateur, n'avait pas le
  clavier : ce qu'on y tapait partait dans l'explorateur, dessous ;
- une fenêtre fermée puis rouverte d'un trait reprenait un instant celle qui dépend d'elle, sur une machine chargée : la page
  n'attendait la réponse du programme que pour la première.

**Vérifié le 31 décembre, sous Linux** (g++ 13.3, clang++ 18.1, Chromium) **et sous Wine** (MinGW-w64 croisé, GCC 13), sur
l'ensemble, celui que `main` a depuis :
- **les 250 suites**, quatre à la fois, sur une copie figée, et celles que touchent les deux corrections, avec elles : 3 906
  des 3 908 essais passent. Un échec, dans un essai : il comparait l'heure de trois fenêtres à la seconde même, et les a
  lues quand elle changeait ; corrigé, rejoué. Un essai sauté, un dossier interdit, que l'administrateur lit quand même :
  il passe quand un autre utilisateur le joue ;
- **en 32 bits**, ce que la 40 n'avait pas pu essayer : les popups, le choix d'un fichier et le serveur de la page
  (`tests/test_popups.py`, `test_popups_transport.py`, `test_disk_transport.py`, `test_panel_transport.py`), 137 essais ; et
  leurs sources, pour Windows, par le MinGW-w64 « i686 », sans un avertissement ;
- `tools/controles.sh` : sans remarque.

**Pas vérifié** : l'ensemble sur un vrai Windows, ni dans Edge ; MSVC. Le débogage et les fenêtres l'ont été chacun seul, sur
son PC ; les popups, les fichiers et le 32 bits, sous Wine.

## Ce qui a tourné, et où

C'est la partie à lire avant d'affirmer que quelque chose marche.

**Sous Linux, sur la machine où Filaire a été écrit** (Ubuntu 24.04, g++ 13.3, clang++ 18.1) : tout.
Chaque version passe la chaîne de `tools/verifier.sh` ; `docs/verifications.md` dit ce que chacune a donné.

**Sous Windows, chez l'utilisateur** (MinGW-w64, g++ 16.1 ; un PC sur ARM64 où ce MinGW tourne par émulation,
et un PC Intel) — ce qu'il a rapporté :
- il compile l'outil avec `build.bat` et s'en sert depuis la 0.2 ; « ça marche très bien » (0.9, 9 décembre),
  « tous marche parfaitement bien » (15 décembre), « ça fonctionne bien » (0.58, 23 décembre) ;
- la 0.60.0 : « Exécuter ce VI » échouait (« argument inconnu : --filaire-face ») ; signalé le 25 décembre à 1 h 58,
  corrigé par la 0.60.1 ; il n'a pas dit depuis ce que donne le mode labo chez lui ;
- la 0.61.0 : `DemoIHM` s'ouvre dans sa fenêtre Edge et tourne (ses captures du 25 décembre à 17 h 46) —
  le premier programme à IHM vu sous un vrai Windows ;
- la 0.62.0 : rien encore ;
- après la 0.62 : sa capture du 28 décembre montre l'onglet « Vue web » de `DemoVueEcrans` dans un éditeur clair, avec une
  police que la machine des essais n'a pas — très probablement son Windows, et ce serait alors la première fois que
  l'onglet et les écrans d'une vue y sont vus. Il ne l'a pas écrit : rien n'est tenu pour constaté là-dessus ;
- le 30 décembre, avec son accord, essayé pour lui sur son PC Intel : l'outil compilé par `build.bat`, cinq exemples
  réglés « De bureau » compilés et joués, la fenêtre de bureau menée d'un de ses écrans à l'autre (« La fenêtre de
  bureau d'une vue », plus haut) ;
- dans la nuit du 30 au 31 décembre, avec son accord encore : les fenêtres d'une IHM, dans Edge et de bureau, et les
  pages d'un programme et de l'éditeur, demandées 3 900 fois (« Plusieurs fenêtres dans une IHM », plus haut).

**Sous Wine** (depuis la 0.61 : MinGW-w64 croisé, GCC 13, et Wine 9) : l'outil compilé comme par `build.bat`,
les programmes générés, la face-avant d'un VI, un programme à IHM (`tests/test_windows.py`) ; et, depuis le 28 décembre,
un programme à fenêtre de bureau, que l'outil y compile avec les bibliothèques de `tiers/` ; depuis le 30, un projet textuel
et sa DLL, et depuis le 31 un projet textuel et son IHM, dans la fenêtre d'un navigateur et dans une fenêtre de bureau, créés, compilés et lancés par le serveur de l'outil qui y tourne ; une DLL lancée par son programme cible, avec
son icône et sa version ; et un programme que l'on débogue ; depuis le 31, la même DLL en 32 bits, avec son programme cible, et
une DLL appelée par un programme, en 64 et en 32 bits.
Wine n'est pas Windows, et ni Edge ni Chrome n'y sont. C'est là que la 0.62 a trouvé le défaut des fils de MinGW-w64 (un
fil détaché alors qu'il a déjà fini : `docs/architecture.md` § 8, « Un fil par requête ») ; rien ne dit ce qu'il donne
sous un vrai Windows. C'est là aussi que le 29 décembre a trouvé celui de la fenêtre de bureau, qui figeait le programme
quand on tirait sa fenêtre pendant que le diagramme écrivait (plus haut) : corrigé, rejoué sous Wine, puis, le 30
décembre, sur le PC de l'utilisateur, où la fenêtre tenue continue de se dessiner. Un second défaut des fils de MinGW-w64,
lui, ne s'est montré que sur ce PC, le 31 : Wine avale l'erreur (`docs/architecture.md` § 6, « Ce que chaque fil a à lui »).

**Jamais** :
- MSVC, ni pour l'outil (`build_msvc.bat`) ni pour le C++ généré ;
- Edge pour de bon ailleurs que chez l'utilisateur — et le plein écran de la 0.62 pas même là ;
- un vrai matériel : instrument, port série, caméra, carte son, réseau Wi-Fi, appareil Bluetooth ou BLE,
  serveur SSH — tout est joué par des faux (`tests/faux_*.py`, `tests/banc_*.cpp`) ;
- la fenêtre de bureau d'une vue sur un PC ARM64 ;
- les suites pytest sous Windows natif, sauf les trois du débogage (`tests/natif.py`, le 31 décembre).

`docs/architecture.md`, à la fin du § 10 (« Reste à constater sous Windows »), tient la liste de ce qui attend son œil.

## Ce que l'utilisateur a décidé, et qui tient

- Un cœur en C++ avec une interface web ; pas de dépendance ; des programmes natifs, rien d'interprété. Une exception,
  qu'il a admise le 27 décembre à 18 h 18 : des bibliothèques tierces pour l'IHM de bureau, et pour elle seule.
- Tout est en français : l'interface, l'aide, les messages, la documentation.
- Les classes se manipulent par référence (16 décembre) ; interfaces, getters et setters générés (17 décembre) ;
  héritage à plusieurs niveaux, portée protégée, objet dérivé accepté là où sa base est attendue (17 décembre).
- Les VI génériques deviennent des modèles (templates) du C++ : c'était sa question du 21 décembre, et c'est le cas.
- La face-avant : une par VI, que l'on affiche en basculant (onglet, raccourci, icône), pas une fenêtre volante ;
  elle sert d'abord de labo (23 décembre, 23 h 04).
- L'IHM d'un programme : aucune, la face-avant de son VI principal, ou une vue web — l'une ou l'autre (23 h 24).
- Pour une vue web, c'est le modèle du designer qui fait foi, non le HTML sur le disque (26 décembre, par carte).
- Une seule vue web par programme pour commencer ; des positions en pixels, mises à l'échelle de la fenêtre (26 décembre, 17 h 44).
- Les variables globales du projet se lient aux IHM, la face-avant comme la vue web, dans un lot à part fait avant l'étape 3
  de la vue web (27 décembre, par carte) ; l'étape 3 — « CSS et JS édités dans Filaire, thèmes » — « vient ensuite ».
- Le thème d'une vue web : clair, sombre, ou comme le système, réglé dans la fiche de la vue, ses couleurs ajustées dans
  `perso.css` par quelques variables (27 décembre, 18 h 03, par carte). Ni autres jeux de couleurs, ni éditeur de thème.
- Un panneau, dans une vue, à la façon de LabWindows/CVI : une zone fixe qui contient ses éléments, son titre et son
  cadre, et qui reste où on l'a dessinée pendant l'exécution (29 décembre, 10 h 36, par carte). Ni panneau que l'on
  déplace ou replie, ni panneau dans sa propre fenêtre.
- Un article d'une barre de menus écrit son nom dans la variable de texte de sa barre, que le diagramme lit (29
  décembre, 10 h 37, par carte). Ni article qui agit comme un bouton, ni choix article par article.
- Plusieurs vues : « on peut commencer par plusieurs ecrans dans une même fenetre et je verrais ensujite à l'usage »
  (27 décembre, 18 h 18). On passe d'un écran à l'autre par une barre d'écrans et des boutons d'écran que l'on pose, et
  une variable du diagramme peut dire l'écran montré (18 h 36, par carte) ; pas de barre d'onglets mise d'office.
- Des DLL et des programmes en 32 ou en 64 bits, au choix de chaque projet (31 décembre, 0 h 16, par carte).
- Une IHM de bureau SDL : il l'attend « aussi simplement et efficacement que l'IHM web mais sans dépendre d'un
  webviewer », « une vraie application de bureau », et y accepte les bibliothèques tierces (27 décembre, 18 h 18). Faite
  avec Dear ImGui sur SDL3, sur le même modèle de vue : sa carte du 28 décembre à 17 h 59, « Oui, faire le lot ».
- Les événements de l'IHM arrivent au diagramme des deux façons, « Les deux, la structure d'abord » : une structure
  d'événements à la façon de LabVIEW, puis des VI de rappel à la façon de LabWindows/CVI, sur la même file (28 décembre,
  20 h 45, par carte). Il n'a rien dit du reste : ni des premiers événements, ni de la place du nœud « Propriétés ».
- L'interface de l'éditeur : une barre de menus, une barre d'outils à pictogrammes sans leur nom, une barre d'état, un
  thème sombre, une fenêtre de paramètres (26 décembre, par carte, sur captures : `docs/interface.md`).
- Un projet C ou C++ sans diagramme, « IDE classique », et l'explorateur de bibliothèques de son application CPM (30
  décembre, 17 h 04). Du reste de CPM, « Les aides à l'écriture du code » (17 h 26, par carte) ; pas, pour l'instant, ses deux
  concepteurs (tables de vérité et machines à états ; filtres numériques) ni ses modules (UART, sockets, CAN…).
- Un projet qui produit une DLL peut nommer un programme cible et sa ligne de commande, « comme dans CPM », son extension de VS
  Code ; le menu et les options de build de CPM servent de modèle à ceux de Filaire (30 décembre, 17 h 04).
- Des popups sur le diagramme : « un bouton A (1) et un bouton B(0) », leurs textes au choix ; une popup à cases qui peut
  « forcer à ce que tous soit cocher » ; une saisie de texte ; une popup qui n'affiche que de l'information ; une nature, son
  logo et son style, « neutre (defaults) » (31 décembre, 1 h 03 et 1 h 05).
- La fenêtre de l'IHM : Edge ou Chrome en mode application (23 h 24). Une fenêtre à nous : faite le 28 décembre pour une
  vue dessinée — sa fenêtre de bureau ; pour la face-avant et une page écrite à la main, elle reste à faire.
- Les graphes : des tableaux, plus un cluster « Signal » ; pas de type « graphe » à part (23 h 24).
- La zone d'affichage de l'IHM : « la partie de la face avant qu'elle montre » (25 décembre, 1 h 23).
- Les réglages de fenêtre faits avant le passage à Claude Code ; Claude Code sur son PC et sur le web (25 décembre, 17 h 52).

## Ce qui est en suspens avec lui

- **Les options d'un projet** (30 et 31 décembre). À essayer chez lui : une DLL en 32 bits, avec l'archive « i686 » de WinLibs
  dépliée à côté de son `mingw64`. Ce qui a été choisi sans lui, à lui dire : `docs/options-projet.md` ; ce qui pèse le plus :
  un réglage s'enregistre dès qu'on le quitte, sans bouton ; la ligne de commande d'un programme est dans le projet, et non plus
  dans son navigateur ; « Exécuter » sur une DLL lance son programme cible ; « Norme du C++ » a quitté le menu du projet pour la
  page.
- **Plusieurs fenêtres dans une IHM** (30 décembre), annoncées le jour même à 17 h 12, avec une carte à laquelle il a
  répondu, et faites sans autre message de lui. À essayer chez lui, dans Edge, avec `DemoVueFenetres` : ouvrir
  « Réglages », puis « Seuil d'alarme » dans elle ; « Journal », à part, à déplacer, fermer et rouvrir ; « Quitter »,
  qui retient les autres ; puis, dans l'onglet « Vue web », poser une fenêtre, la lâcher sur une autre, défiler vers le
  bas. Ce qui a été choisi sans lui, à lui dire : `docs/face-avant.md`, décisions 501 à 520. À lui demander : si une
  fenêtre doit pouvoir exister en plusieurs exemplaires, et si la face-avant d'un sous-VI doit pouvoir s'ouvrir quand on
  l'appelle, comme sous LabVIEW.
- **Des popups sur le diagramme** (31 décembre), annoncées à 1 h 07 et faites sans autre message de lui. À essayer chez
  lui, dans Edge, avec `DemoPopups` : « Démarrer… » et ses trois cases, « Consigne… » et son curseur, « À propos… » et son
  image, « Quitter… », qui se referme seule ; puis, dans l'éditeur, un double-clic sur un de ces blocs. Ce qui a été choisi
  sans lui, à lui dire : `docs/face-avant.md`, décisions 580 à 597. À lui demander : s'il veut le formulaire à plusieurs
  champs et la popup de progression, que l'annonce gardait pour la suite, et s'il lui manque une sorte de popup.
- **L'ordre des lots à venir** (`docs/feuille-de-route.md`), proposé le 25 décembre vers 18 h 10 : pas de réponse à ce jour.
- **Déboguer sur le diagramme** (30 décembre), annoncé le jour même et fait sans autre message de lui. À essayer chez lui,
  dans Edge, avec `DemoBoucles` : un point d'arrêt au clic droit dans la boucle, F5, F10, la souris sur les fils, une sonde ;
  F11, que son navigateur prend d'habitude pour le plein écran. Ce qui a été choisi sans lui, à lui dire :
  `docs/debogage.md`, décisions 1 à 22. À lui demander : s'il veut ensuite la « lampe » de LabVIEW, les points d'arrêt à
  condition et l'historique d'une sonde, annoncés comme second lot ; et s'il veut le pas à pas dans du C++ écrit à la main —
  dans un nœud de code, un fichier de `code/` ou un projet textuel —, qui demande gdb, donc un outil de plus chez lui.
- **« Pas possible de bouger la fenêtre »** (25 décembre, 17 h 46) : pris comme un réglage qu'il demande, non comme
  un défaut qu'il constate ; il lui a été dit de corriger si la fenêtre refuse réellement de bouger chez lui.
- **La vue web** (26 décembre) : il a demandé d'étudier, avant de décider, plusieurs vues dans un programme et les variables
  globales liées à une IHM ; les deux études lui ont été remises dans le document de conception. Il a tranché pour les
  globales le 27 décembre au matin, et pour plusieurs vues le soir : plusieurs écrans dans une même fenêtre pour commencer
  — des vues au choix attendent ce qu'il en dira « à l'usage » ; plusieurs fenêtres à la fois, qu'il a demandées le 30
  décembre, sont faites. Il a dit dans le même message
  ce qu'il attend de SDL, et qu'il y accepte les bibliothèques tierces (`docs/face-avant.md`). Reste une règle changée en
  faisant la première étape, dite à sa livraison, restée sans réaction : les entrées
  et les sorties du VI principal se lient d'office, seules les locales se déclarent dans le modèle. La question née de la
  rencontre avec le thème sombre — un canevas qui suivait le thème de l'éditeur — est réglée par la troisième étape : il
  montre le thème de la vue.
- **La première partie de la troisième étape de la vue web** (27 décembre). Les thèmes sont réglés : il a choisi par
  carte, à 18 h 03, « Clair, sombre ou comme le système », qui était construit. À constater chez lui, dans Edge : le
  canevas habillé par `perso.css`, et « Comme le système » sous Windows. Une règle prise sans lui, à lui dire : le canevas
  ne charge rien d'ailleurs que du dossier de la vue.
- **La fin de la troisième étape de la vue web** (27 décembre), faite sans autre message de lui : à constater chez lui,
  dans Edge, l'aperçu — un cadre dans la page de l'éditeur, servi à une autre adresse de la machine (127.0.0.2 et les
  suivantes) —, et qu'une boucle sans fin écrite dans « Script » n'y fige que la page, pas l'éditeur. Trois règles prises
  sans lui, à lui dire : la page de l'aperçu ne commande rien à l'éditeur (Ctrl+S n'enregistre pas quand elle a le
  clavier) ; la page reprise à la main garde les éléments de Filaire, au lieu d'être tout en HTML ; « Créer une variable »
  crée une locale. Et une question : s'il veut que l'aperçu joue aussi le diagramme, ce qui est un autre travail.
- **Les écrans d'une vue web** (27 décembre), qu'il a fusionnés le soir même, à 22 h 05 (temps universel), sans rien
  écrire : à essayer chez lui avec `DemoVueEcrans`, dans Edge — la barre d'écrans, les boutons d'écran, la touche Tab
  après un changement d'écran, les onglets d'écrans au-dessus du canevas. Ce qui a été choisi sans lui, à lui dire
  (`docs/face-avant.md`, décisions 73 à 83) ; ce qui pèse le plus : un élément est sur un écran ou sur tous ; retirer un
  écran retire ses éléments ; une valeur qui ne désigne aucun écran laisse la fenêtre où elle est ; une variable locale
  qui dit l'écran est un indicateur tant que la vue ne lui donne pas le rôle d'une commande.
- **Les éléments de plus pour une IHM** (28 décembre) : sa demande est découpée en six lots, annoncés le soir même ; la
  carte qui lui demandait par quoi commencer a été retirée pour ne pas l'attendre, et le premier lot — cadrans, barres,
  interrupteurs — est fait sans sa réponse. À lui demander : si l'ordre lui va (ranger, puis l'apparence et l'état, les
  onglets à contenu et les panneaux, la barre de menus, le tableur et l'arbre). À essayer chez lui avec
  `DemoTableauDeBord`, dans Edge : le cadran, le bouton rotatif à la souris, la fenêtre sombre. Ce qui a été choisi sans
  lui, à lui dire (`docs/face-avant.md`, décisions 84 à 98) ; ce qui pèse le plus : un nombre garde son point, quand son
  image écrit une virgule ; une barre prend d'un coup la couleur de la zone où est sa valeur ; un cadran ne se règle pas,
  c'est le bouton rotatif qui règle. Les questions gardées pour les lots suivants ont toutes leur réponse : ce qu'est un
  panneau, ce que fait un article de menu, le 29 décembre ; ce que montre un tableur, d'où viennent les branches d'un
  arbre, le 30.
- **Ranger les éléments** (nuit du 28 au 29 décembre), deuxième lot de la même demande, annoncé à 23 h 13 et fait sans
  sa réponse. À essayer chez lui, dans Edge : sur une face-avant en « Modifier », le cadre de sélection et « Aligner… » ;
  dans l'onglet « Vue web », « Centrer en X », « Même largeur », un élément seul centré dans la fenêtre. Ce qui a été
  choisi sans lui, à lui dire (`docs/face-avant.md`, décisions 137 à 146) ; ce qui pèse le plus : « Même largeur » et
  « Même hauteur » prennent la plus grande taille ; sur une face-avant, ranger fixe la place de tous les éléments ;
  plusieurs éléments déplacés ensemble gardent leurs écarts, au lieu de revenir chacun à la grille.
- **Ce qu'on retire d'un type, le premier clic après une saisie** (30 décembre) : corrigés sans attendre sa réponse. À
  essayer chez lui, dans Edge : une valeur d'énumération retirée, une autre ajoutée, et la constante qui portait la
  première ; un texte tapé dans une fiche, puis « Exécuter ». Ce qui a été choisi sans lui, à lui dire
  (`docs/face-avant.md`, décisions 389 et 390) ; ce qui pèse le plus : ce qu'on remet sous le même nom retrouve sa
  place, tant que l'éditeur reste ouvert.
- **La structure d'événements** (28 décembre), faite sur son choix par carte, sans autre message de lui. À essayer chez
  lui avec `DemoEvenements`, dans Edge : « Ajouter » pressé vite plusieurs fois, la glissière, la fenêtre fermée par sa
  croix ; et la structure dans l'éditeur. À lui demander : si l'ordre de la suite lui allait — le nœud « Propriétés »,
  puis les VI de rappel, faits depuis —, et si la fermeture de la fenêtre doit pouvoir être refusée par le diagramme. Ce
  qui a été choisi sans lui, à lui dire (`docs/face-avant.md`, décisions 117 à 136) ; ce qui pèse le plus : seuls les
  gestes de l'utilisateur font un événement, pas ce que le diagramme écrit ; un bouton armé retombe à la fin de son
  cadre ; la valeur d'un événement ne se lit que dans un cadre dont les commandes ont toutes le même type ; une commande
  écoutée que le programme ne montre sur aucune IHM ne fait pas d'événement, et rien ne le signale encore.
- **La fenêtre de bureau** (28 au 30 décembre) : essayée pour lui sur son PC Intel, le 30, par le pilote (plus haut) ;
  reste ce que lui seul peut dire — ce qu'il en pense, avec `DemoVueBureau`, et avec `DemoTableauDeBord`,
  `DemoVueOnglets`, `DemoVueMenus`, `DemoVueTableur` en réglant « Fenêtre » sur « De bureau » — et ce que le pilote ne
  fait pas : la fenêtre tirée à la souris d'un de ses écrans à l'autre ; la croix inactive, la taille fixe, « Reste où
  elle s'ouvre » ; son icône dans la barre des tâches ; le bouton rotatif tourné à la souris ; un menu laissé pour une
  autre fenêtre ; le doigt, s'il a un écran tactile ; un italique, un élément grisé. Et son PC ARM64, où rien n'a
  tourné : la première compilation y sera longue.
  Quatre choix annoncés le 28 décembre à 18 h 06, restés sans réponse : la police du poste, MinGW seulement,
  `perso.css`, `perso.js` et les blocs de HTML propres à la fenêtre du navigateur, le dossier `tiers/` à côté de
  l'outil. Ce qui a été tranché sans lui : `docs/face-avant.md`, décisions 105 à 114, 200 à 210 pour les cadrans, 211 à
  219, 300 et 301 pour l'état et l'apparence, 304 à 313 pour les panneaux, les onglets et les menus — dont la barre
  dessinée par la fenêtre, et non demandée à Windows —, 314 à 319 pour le tableur et l'arbre. Depuis le 29, ce
  qu'on fait dans une fenêtre de bureau arrive aux structures d'événements (décision 302), et ce qu'un nœud
  « Propriétés » écrit s'y voit (décision 303) : aucun exemple ne le montre encore.
- **Les VI de rappel** (29 décembre), la seconde des deux façons qu'il a choisies, annoncés à 9 h 33 et faits sans sa
  réponse. À essayer chez lui avec `DemoRappels`, dans Edge : tourner « consigne », presser « Marche », « Arrêt »,
  « Quitter », fermer la fenêtre par sa croix ; et dans l'éditeur, « Au changement » et « Nouveau VI… ». Ce
  qui a été choisi sans lui, à lui dire (`docs/face-avant.md`, décisions 320 à 343) ; ce qui pèse le plus : des entrées
  reconnues à leur nom ; rien n'est appelé tant que le diagramme n'exécute pas l'IHM ; « Quitter l'IHM » ne ferme pas la
  fenêtre. À lui demander : quels événements d'un élément il veut d'abord.
- **Ses retours sur le nœud « Propriétés »** (29 décembre) : à essayer chez lui avec `DemoProprietes` — le bloc et son
  onglet, la croix d'une ligne, l'ID d'un texte changé dans sa fiche ; et avec `DemoVueDessinee`, un élément de la vue
  qui change d'ID pendant qu'un nœud le vise. Ce qui a été choisi sans lui, à lui dire (`docs/face-avant.md`, décisions
  194 à 199) ; ce qui pèse le plus : un élément lié à une variable a pour ID le nom de sa variable ; un ID n'a ni accent
  ni espace ; un VI fermé dont un nœud suit s'ouvre, à enregistrer.
- **Le nœud « Propriétés »** (29 décembre), qu'il a essayé (« Très bien ça fonctionne ») sans rien dire de la lecture
  faite de sa phrase ni de l'ordre — ce nœud avant les VI de rappel. Ce qui a été choisi sans lui, à lui dire
  (`docs/face-avant.md`, décisions 170 à 189) ; ce qui pèse le plus : les propriétés sont les réglages de la fiche, sans
  « Valeur » ; pas de référence de contrôle ; un réglage absent se lit −1 ou « pas un nombre » ; un réglage écrit ne
  revient pas dans la fiche. Depuis que les lots 3 à 5 y sont réunis, griser ou cacher un élément depuis le diagramme,
  pendant qu'on s'en sert : à essayer de même. Et ce qu'il peut demander en plus : les réglages de la fenêtre elle-même,
  les zones de couleur, un article de menu grisé pendant l'exécution, une page écrite à la main.
- **L'état et l'apparence des éléments** (29 décembre), troisième lot de la même demande, annoncé à 1 h 23 et fait sans
  sa réponse. À essayer chez lui, dans Edge : « État » et « Apparence » dans la fiche d'un élément, sur une face-avant
  en « Modifier » et dans l'onglet « Vue web » ; une police de son PC (`Segoe UI`, `Consolas`), que rien n'a pu essayer
  ici ; un élément grisé dans la fenêtre d'un programme. Ce qui a été choisi sans lui, à lui dire (`docs/face-avant.md`,
  décisions 147 à 166) ; ce qui pèse le plus : « style » lu comme gras et italique ; une police se nomme, le programme
  n'en emporte pas ; le libellé a reçu sa couleur, au-delà de ce qui lui était annoncé ; sur un fond réglé, les
  lettres choisissent leur encre.
- **Un panneau et des onglets** (29 décembre), quatrième lot de la même demande, annoncé à 3 h 28 et fait pour la vue
  web sans sa réponse. Il a répondu à la carte de 3 h 27 le même jour, à 10 h 36 : un panneau est une zone fixe, ce
  qui est fait. À essayer chez lui avec
  `DemoVueOnglets`, dans Edge : changer d'onglet, lâcher un élément dans un panneau, le sortir, régler la barre
  d'onglets sur un côté. Ce qui a été choisi sans lui, à lui dire (`docs/face-avant.md`, décisions 220 à 245) ; ce qui
  pèse le plus : un élément est sur un seul onglet ; rien ne défile dans un conteneur, ce qui dépasse est coupé ;
  supprimer un conteneur supprime ce qu'il contient. Fait aussi, le même jour, pour la face-avant d'un VI
  (décisions 250 à 268) : à essayer chez lui en posant un panneau et des onglets sur une face-avant — clic droit sur
  la feuille, en « Modifier » —, puis dans la fenêtre d'un programme dont elle est l'IHM. Ce qui y pèse le plus : la
  variable de l'onglet montré se prend parmi celles que la face-avant montre ; supprimer un conteneur retire de la
  face-avant ses entrées et ses sorties ; un conteneur passe derrière les éléments de la feuille.
- **Une barre de menus** (29 décembre), cinquième lot de la même demande, annoncé à 8 h 23 et fait pour la vue web sans
  sa réponse. Il a répondu à la carte de 8 h 23 le même jour, à 10 h 37 : un article écrit son nom dans une variable de
  texte, ce qui est fait. À essayer chez lui avec `DemoVueMenus`, dans Edge : dérouler un menu à la souris et au
  clavier, choisir un article, coller la barre à un autre bord dans l'onglet « Vue web ». Ce qui a été choisi sans lui,
  à lui dire (`docs/face-avant.md`, décisions 269 à 290) ; ce qui pèse le plus : la variable de l'article choisi, que la
  boucle de l'exemple vide après l'avoir lue ; une barre qui couvre ce qui est sous elle ; pas de sous-menus. Faite
  ensuite, le même jour, pour la face-avant d'un VI (décisions 291 à 299) : à essayer chez lui par « Ajouter une barre
  de menus », au clic droit sur la feuille en « Modifier », puis dans la fenêtre d'un programme dont cette face-avant est
  l'IHM. Ce qui y pèse le plus : la commande de texte qui reçoit l'article, et qui n'a pas à se voir ; une barre qui ne
  se colle qu'à un bord de la fenêtre du programme, d'un panneau ou d'onglets.
- **Un tableur et un arbre** (29 décembre), sixième lot de la même demande, annoncé à 14 h 59 avec deux cartes et fait
  sans sa réponse. Il a répondu aux deux le lendemain, 30 décembre, à 11 h 00 : un tableur montre ses tableaux et ses
  clusters, les branches d'un arbre viennent de la fiche ou d'une variable, ce qui est fait. À essayer chez lui avec
  `DemoVueTableur`, dans Edge : taper dans les cases, ajouter et retirer des lignes, coller des cases copiées dans son
  tableur du bureau, choisir un article dans l'arbre, en ajouter un au tarif ; et dans l'onglet « Vue web », la fiche
  des colonnes et celle des branches. Ce qui a été choisi sans lui, à lui dire (`docs/face-avant.md`, décisions 360 à
  384) ; ce qui pèse le plus : un tableau de clusters commence vide ; le diagramme reçoit le nom d'une branche ; pas
  d'annulation dans la fenêtre du programme.
- **La suite des éléments d'une IHM** (30 et 31 décembre), annoncée le 30 à 17 h 08 et faite lot après lot, sans message
  de lui sur ce qui est livré. À essayer chez lui, dans Edge puis dans une fenêtre de bureau : tirer la hauteur d'une
  barre et celle d'un réservoir ; le petit dossier d'un champ, dont la boîte doit s'ouvrir devant la fenêtre du
  programme ; l'explorateur, sur un dossier du réseau s'il en a un ; une plaque en relief, un cadre et un bouton dessus
  ; `DemoCadreWeb`, puis un cadre web sur une page à lui. Et `DemoSon`, `DemoVideo`, que le deuxième lot a corrigés sous
  Windows. Ce qui a été choisi sans lui, à lui dire : `docs/face-avant.md`, décisions 391 à 399 et 450 à 495. Dit le 31
  décembre, sans réponse : Edge dans la fenêtre de bureau, par WebView2, pour qu'un cadre web y montre sa page ; ces
  programmes dépendraient alors d'un webviewer.
- **Le premier essai de la vue web chez lui** : `DemoVueWeb`, `DemoVueDessinee` et l'onglet « Vue web », sous son Windows et
  dans Edge.
- **Les variables globales sur une IHM** (27 décembre) : à essayer chez lui avec `DemoGlobalesIHM`. Deux règles prises sans
  lui, à lui dire : une globale posée sur une face-avant ou liée par la vue ne se supprime pas tant qu'on n'a pas retiré
  son élément ; le diagramme qui écrit une globale que la fenêtre règle reçoit un avertissement, pas un refus.
- **Le navigateur de fichiers** (26 décembre) : deux questions attendent sa réponse — si « un vrai file browser pour les
  projets » voulait dire ces boîtes (importer, ouvrir, créer), comme on l'a lu, ou un panneau des fichiers du projet dans
  l'éditeur ; et s'il veut la boîte de Windows, à la place de celle de Filaire ou à côté. À constater chez lui : ses
  emplacements (son Bureau est dans OneDrive), ses lecteurs, un chemin collé depuis l'Explorateur.
- **Une même disposition sur chaque page** (30 décembre), à sa demande du même jour, faite sans autre message de lui. À
  essayer chez lui, dans Edge : replier une colonne et la rouvrir, tirer sa limite ; poser un cadran sur une face-avant
  depuis la colonne de gauche ; la fiche d'un élément et ses « ? ». Ce qui a été choisi sans lui, à lui dire
  (`docs/interface.md` ; `docs/face-avant.md`, décisions 550 à 557) ; ce qui pèse le plus : une forme posée sur une
  face-avant crée une variable locale ; « Enregistrer » n'est plus dans la barre de la vue web ; les réglages ont des noms
  plus courts.
- **L'interface de l'éditeur** (26 décembre) : il l'a choisie sur des captures prises sous Linux. À constater chez lui, dans
  la fenêtre d'Edge : le thème sombre, « Comme le système », la police technique sur fond sombre. Et une règle prise sans
  lui, à lui dire : la fenêtre d'un programme à IHM reste claire, quel que soit le thème de l'éditeur.
- **Les projets textuels et l'éditeur de code** (30 décembre) : ce qu'il en dira à l'usage. Les huit premières décisions prises sans
  lui, et ce qui lui reste à dire — les concepteurs et les modules de CPM, la traduction des fiches, le pas à pas, la mise en
  forme d'un fichier —, sont à la fin de `docs/code-textuel.md`.
- **Une IHM dans un projet textuel** (31 décembre) : à essayer chez lui, dans Edge et dans une fenêtre de bureau
  (`DemoIHMTextuelle`, puis « Nouveau projet », « C », « IHM du projet »). Les décisions 9 à 18 du même document, prises sans lui ;
  ce qui pèse le plus : une fonction par geste plutôt qu'une par élément, comme chez CVI ; une constante sans le nom de la
  fenêtre ; des sources qui suivent un nom changé dans le dessin. À lui demander à l'usage : ce que CVI permet et qui manque ici.
- **Le signal en type de base** : il a demandé avantages et inconvénients (25 décembre, 1 h 23) ; conseil donné de le
  laisser en cluster ; sa réaction n'est pas connue.
- **Le mode labo sous Windows depuis la 0.60.1**, et **la 0.62** (fenêtre agrandie, plein écran d'Edge) : à constater.
- **Le défaut des fils de MinGW-w64** (0.62), vu sous Wine seulement. Son MinGW est de ceux qui l'ont, lu sur son PC
  Intel le 30 décembre : fils posix, et une bibliothèque de fils du 15 juin 2026, d'avant le correctif d'octobre.
  Filaire ne s'y expose plus. Reste à savoir si une fenêtre d'IHM ou l'éditeur s'est déjà figé chez lui.
- Sa capture montre « Norton CyberCapture » au-dessus de la fenêtre : son antivirus examine chaque exe nouvellement
  compilé, ce qui peut retarder un premier lancement. Mesuré sur son PC Intel, le 30 décembre : 2,8 s au premier
  lancement d'un programme neuf, 0,07 à 0,15 s aux suivants. Le 31, lancé par Filaire : à chaque fois, vingt-six secondes
  pour un programme qui ne finit pas. La console le dit maintenant (`docs/debogage.md`, « L'essai sur son PC »). Exclure de
  l'analyse le dossier de son workspace devrait l'éviter : à lui d'en décider ; pas essayé.

## Ce que le travail a appris

- **Un essai attend ce qu'il lit, et le lit en une fois.** La fiche de l'éditeur est redessinée de façon différée
  (et une seconde fois quand l'analyse du VI revient) ; un graphe se dessine à l'image suivante. Les rares échecs
  isolés des suites `test_ui_*` sont souvent des lectures trop promptes — pas toujours : celui de la complétion,
  pris pour tel à la 0.61, était un vrai défaut de l'éditeur (0.62). Avant d'ajouter une attente, rejouer l'essai
  en boucle avec le journal des événements de la page, et comprendre. Et attendre *ce* qu'on lit, pas ce que la page
  disait déjà : après une exécution, `test_graphe_deroulant` attendait « deux traces », que le graphe montrait depuis
  le début, puis lisait son nombre de points — or « Terminé » s'écrit une image avant le dernier dessin du graphe, et
  il en lisait 49 au lieu de 60, trois fois sur vingt-deux (lot « ranger » ; mesuré de même sur `main` : la fenêtre va
  jusqu'à 17 millisecondes). Quand un échec de ce genre paraît venir d'un changement, mesurer la fenêtre avec et sans
  lui tranche plus vite que de compter des échecs rares.
- **Une lecture trop prompte se refait à coup sûr.** `test_lier_ses_valeurs` (`tests/test_ui_elements_personnels.py`) a
  échoué une fois, dans la passe d'un autre lot : il lisait la fiche d'un élément avant qu'elle ne soit dessinée. Plutôt
  que de le rejouer en boucle, la page de l'essai a reçu un `setTimeout` qui retarde d'un quart de seconde le dessin de
  la fiche, et lui seul (`draw`, dans `schedule`, `inspector.js`) : l'essai a échoué à chaque fois, puis, corrigé, passé
  à chaque fois. La même idée a montré un vrai défaut de l'éditeur, ce qu'on tape dans une liste de la fiche et que le
  clic suivant perdait. Il se cherche en comparant deux gestes : taper, quitter le champ, cliquer ; taper, puis cliquer
  aussitôt. Chaque champ suivi de chaque bouton doit donner la même chose (`docs/architecture.md` § 9, « Ce que la
  souris tient »).
- **Un échec vu une seule fois se fait revenir avant d'être classé.** Celui des boîtes de dialogue sous Wine (0.62) ne
  revenait pas en rejouant l'essai ; il est revenu une fois sur vingt-cinq dès que la machine a été chargée, et une copie
  instrumentée du runtime a montré un fil créé qui ne partait jamais : un défaut de la bibliothèque de fils de MinGW-w64.
  « C'est Wine » se prouve comme le reste.
- **L'ordre des essais compte, sous Wine.** Le bureau de ce Windows prend l'écran de la première commande qui l'a fait
  démarrer, et le garde tant que des programmes s'y suivent : démarré par une commande sans écran, il n'ouvre la fenêtre
  de personne (« Couldn't create window »). `tests/test_windows.py` passait dans son ordre ordinaire ; partagée en trois
  pour aller plus vite, la suite a échoué une fois, puis à chaque fois dans cet ordre-là. Un programme à qui un essai
  donne un écran part maintenant dans un Windows neuf (`windows_neuf`).
- **Un essai écrit un fichier de projet d'un coup.** Les aides des essais vidaient puis récrivaient un fichier de projet
  pendant que l'éditeur, ouvert sur lui, le vérifiait. Mesuré : 489 vérifications sur 1 623 lisaient un fichier vide, et
  une erreur « JSON invalide » s'est montrée à la fin d'un essai qui n'y était pour rien. Elles passent maintenant par
  `ecrit()` (`tests/harness.py`), qui écrit à côté puis remplace : aucune sur 1 203 ensuite.
- **Une touche qui recharge une page se tient jusqu'à son retour.** `press("F5")` dans la page de l'aperçu d'une vue
  n'a pas rendu la main, une fois, dans une passe du lot « ranger » : trente secondes, et l'essai échouait. Rejoué
  seul, il passait douze fois sur douze, et sa suite six fois sur six ; soixante fois de suite dans un même navigateur,
  il est revenu une fois — et le journal de l'aperçu montrait alors la page rechargée et présentée de nouveau : le
  geste avait fait son effet, c'est la touche de l'essai qui attendait. La page se recharge dès l'appui ; le
  relâchement part vers une page qui s'en va, et c'est très probablement sa réponse que Playwright attendait en vain —
  le journal du protocole ne l'a pas montré : avec lui, 150 rejouées sans échec. L'essai tient maintenant la touche
  (`keyboard.down`), attend la page, puis relâche : 220 rejouées sans échec (`tests/test_ui_vue_apercu.py`,
  `test_le_clavier_dans_la_page_de_l_apercu`). L'aperçu n'était pas en cause. Le lot, sans doute pas, mais ce n'est pas
  mesuré : l'ancien geste, rejoué 150 fois sur `main`, n'y a pas échoué, et deux échecs en 229 lancements d'un côté
  contre aucun en 150 de l'autre ne tranchent pas — il aurait fallu quelques centaines de lancements de plus de chaque
  côté, pour un geste d'essai qui ne sert plus.
- **Un essai qui échoue une fois peut tenir un vrai défaut.** Celui qui tient la page de l'aperçu à l'écart
  (`tests/test_ui_vue_apercu.py`) a échoué une fois dans la passe des gestes sur un élément : la page était partie sous
  lui. Rejoué seul, il passait. Machine chargée, une copie de l'éditeur qui notait chaque lancement a montré, 6 fois sur
  40, l'aperçu relancé une demi-seconde après son ouverture : la feuille de style, que le canevas fait lire en
  s'ouvrant, arrivait après lui, et son texte prenait la place de sa taille dans ce que l'aperçu compare. Rien n'avait
  changé, et qui avait déjà touché à la page perdait ses premiers réglages. L'aperçu ne compte plus cette lecture
  (`sameMade`, `preview.js`) ; un essai la retient, puis la laisse passer.
- **Deux requêtes parties ensemble de la même page n'arrivent pas toujours dans l'ordre.** Un essai sur 446 a échoué
  dans une passe de trois suites de front : un bouton rotatif descendu de dix crans au clavier restait, dans le
  programme, sur le neuvième. Chaque requête a sa liaison, et son fil là-bas : la page envoyait la suivante sans
  attendre, et le système faisait parfois passer la seconde. Ce geste seul, rejoué à côté de quatre boucles occupées,
  l'a refait 8 fois sur 150 ; au calme, aucune sur 60. Ce qui doit rester dans l'ordre attend la réponse du précédent,
  ou porte un rang quand seul le dernier mot compte (`docs/architecture.md` § 8). L'essai, lui, n'attend pas la
  chance : il retient les requêtes en route, et compte celles qui sont parties (`RETIENT`,
  `tests/test_ui_vue_web.py`).
- **Un délai dépassé se mesure avant de s'allonger.** Dans la passe du lot 4.4, quatre suites de front, deux essais de
  la page des variables globales ont attendu cinq secondes un réglage qui n'arrivait pas (`tests/test_ui_variables.py`,
  `tests/test_ui_image.py`). Rien n'était perdu : une copie de l'éditeur qui notait l'heure de chaque demande a montré
  les réglages à la file, et une demi-seconde pour chacun ; le profil de l'outil a dit pourquoi : le catalogue des
  blocs, relu pour chaque projet du workspace. Attendre plus longtemps aurait fait passer les essais, et laissé la
  lenteur à l'utilisateur.
- **Le canevas d'une vue dessine avec une copie des feuilles de style, et une copie peut perdre.** Il recopie
  `style.css` et `vue.css` règle par règle, telles que le navigateur les récrit (`sheetsOfPage`, `designer.js`). Or un
  raccourci écrit avec une variable — `font: 700 24px var(--font)` — suivi, dans la même règle, d'une de ses
  propriétés longues ne se récrit pas : la copie le perd. Une case cochée n'avait ainsi pas sa coche sur le canevas
  depuis qu'il recopie ces règles (27 décembre), et un cadran y écrivait sa valeur en 13 pixels, pour 24 dans la
  fenêtre, depuis le premier lot des éléments de plus : aucun essai ne comparait ce que le canevas peint à ce que
  peint la fenêtre. C'est l'essai du troisième lot, qui dessine chaque forme avec chaque réglage sur le canevas, qui
  l'a montré : « Gras » ne changeait rien à un cadran déjà maigre. Les deux règles sont récrites, et un essai compare
  maintenant chaque règle à sa copie (`tests/test_ui_vue_dessinee.py`,
  `test_le_canevas_a_toutes_les_regles_de_la_fenetre`). Ce qu'un essai dessine forme par forme, il le trouve aussi là
  où on ne cherchait pas.
- **`node --check` ne voit pas les fautes des modules de l'éditeur** (il a laissé passer un `let` en double) : c'est
  ESLint qui tranche (`tools/eslint.config.mjs`).
- **Les branches Windows se compilent ici contre un faux Windows** (`tests/winstub`) : cela attrape les fautes de
  syntaxe et de noms (`macros_hostiles.h` interdit `small`, `near`, `far`… ; le code de transport écrit `(std::min)`),
  pas les fautes de comportement. La 0.60.0 l'a montré.
- **Ce qui ne s'essaie pas ici se dit.** Chaque livraison distingue ce qui est vérifié de ce qui ne l'est pas ;
  l'utilisateur essaie, et son retour vaut plus que nos passes.
- **Le format d'un VI ne monte que si le VI se sert de la nouveauté** (`Vi::format()`) : un projet qui ne s'en sert
  pas reste lisible par la version d'avant. Dix-neuf suites écrivent un VI « au format à venir » (57 aujourd'hui) :
  elles sont à avancer avec `kViFormat` (`.claude/skills/format-vi/SKILL.md` les nomme).
- **La fermeture d'une fenêtre de navigateur est un sujet à part entière** : quatre défauts trouvés en rejouant
  des fermetures en boucle (0.61). `docs/architecture.md`, § 8, « Le dernier mot d'une page ».
- **Un exemple de plus entre dans l'arborescence de toutes les suites de l'éditeur.** `DemoGlobalesIHM` en a fait
  échouer deux qui ne le connaissent pas : l'une cherchait son projet par un morceau de nom, l'autre comptait sur la
  hauteur de l'arborescence. Après avoir ajouté un exemple, jouer les suites de l'éditeur (`tests/test_ui*.py`, 112
  aujourd'hui) : 47 minutes ici pour 80 d'entre elles, l'une après l'autre. `DemoTableauDeBord`, le 46e, n'en a fait
  échouer aucune ; `DemoEvenements`, `DemoVueBureau`, `DemoVueMenus` non plus ; `DemoVueOnglets` et `DemoProprietes`,
  la même, chacun sur sa branche : l'arborescence, plus haute d'une ligne, a passé la limite qu'un essai lui donnait
  (`tests/test_ui_projets.py`, de 500 à 600 px) ; `DemoVueTableur` et `DemoRappels` de même, chacun de son côté
  (700 px) ; `DemoCases`, le 56e, aussi (800 px) ; `DemoTextuel`, `DemoVueFenetres` et
  `DemoCadreWeb`, du 58e au 60e, aucune ; `DemoPopups`, le 61e, de
  nouveau (900 px) ; `DemoIHMTextuelle`, le 62e, aucune.
  Trois essais de `tests/test_api.py` et un de `tests/test_ui_projets.py` écrivent la liste des exemples en entier : ils
  sont à avancer avec elle.
- **Un bouton refait à chaque valeur reçue perd des clics.** Un programme écrit vingt fois par seconde, un clic dure
  un dixième de seconde : si l'élément que tient la souris est remplacé entre l'appui et le relâchement, le navigateur
  ne fait pas de clic. Le bouton « + Ligne » d'un tableur l'était ; trouvé en relisant, et tenu par un essai qui écrit
  entre les deux (`test_le_programme_ecrit_pendant_un_clic`, `tests/test_ui_vue_tableur.py`).
- **Git réunit sans un mot deux changements identiques.** Deux lots écrits à part font chacun passer un compte de 46 à
  47 : une fois réunis, il en faut 48, et git laisse 47 sans signaler de conflit. Au report des lots 3 à 5 sur `main`,
  des comptes d'exemples étaient faux ainsi dans deux essais et dans ce document. Après une réunion, chercher aussi les
  comptes (`grep`) : `tests/test_api.py`, `tests/test_ui_projets.py`, les chiffres de ce document, `CLAUDE.md`, et les
  essais qui écrivent le format à venir.
- **Un sujet d'aide de plus est compté par trois essais.** `tests/test_ui_face_avant.py`,
  `tests/test_ui_globales_ihm.py` et `tests/test_ui_heritage.py` écrivent le nombre de sujets de l'aide (62
  aujourd'hui). « Structure d'événements », le 51e, en a fait échouer deux que son lot avait oubliés : c'est la passe de
  l'éditeur qui les a montrés. Avant d'ajouter un sujet, chercher `help-topic` dans `tests/`.
- **Monter le format d'une vue touche des essais qui écrivent le format à venir.** Six essais écrivent une vue « au
  format d'après » pour voir l'outil la refuser (`tests/test_vue_dessinee.py`, deux fois ; `tests/test_vue_ecrans.py` ;
  `tests/test_vue_web.py` ; `tests/test_rappels.py` ; `tests/test_gestes.py`) : ils avancent avec `kViewFormat`. Quand
  deux lots se réunissent, le format à venir de l'un est celui de l'autre : le dernier de ces essais refusait une vue au
  format 8, qui se lit depuis le tableur. Un décor de plus entre aussi dans ce que d'autres suites écrivent en entier :
  la palette et le menu du fond (`tests/test_ui_vue_dessinee.py`, `tests/test_ui_globales_ihm.py`), et l'essai qui
  dessine chaque forme avec chaque réglage (`GARNI`, `tests/test_ui_apparence.py`). De même une ligne de plus au menu de
  la feuille d'une face-avant : trois essais l'écrivent en entier (`tests/test_ui_face_avant.py`,
  `tests/test_ui_globales_ihm.py`, `tests/test_ui_graphes.py`), et c'est la passe de l'éditeur qui les a montrés.
- **Dans un conteneur, une place a deux mesures.** Celle du modèle se compte du coin de l'intérieur du conteneur ; celle
  qu'on voit, du coin de la feuille. Deux fautes du lot en venaient, vues en écrivant ses essais : un conteneur qu'on
  tirait par un de ses éléments choisis, et des places attendues calculées à la main dans un essai. Sur le canevas, un
  geste lit la place vue (`placeOf`) et écrit la place du modèle (`originOf`) ; dans un essai, la place d'un élément
  caché — sur un onglet qu'on ne voit pas — est nulle : on montre son onglet avant de la lire.
- **Un geste ne règle qu'une valeur, une fois.** Un tableur qui validait une case puis ajoutait une ligne réglait sa
  variable deux fois dans le même instant. Les deux réglages reviennent du programme l'un après l'autre : le premier
  écho, déjà périmé, remettait un instant le tableau d'avant, et la saisie ouverte sur la ligne neuve s'y perdait. Ce qui
  suit un geste — la case d'après, la ligne de plus — se calcule sur la valeur neuve, et rien n'est réglé avant la fin
  (`commit`, `web/js/table.js`).
- **Ce qui se dessine à sa taille se dessine après elle.** Un tableur et un arbre ne dessinent que les lignes qu'on voit :
  ils attendent de connaître leur hauteur, qu'un `ResizeObserver` leur dit à l'image suivante. Un essai qui les lit juste
  après un redessin lit l'élément d'avant, ou rien : il attend ce qu'il lit, comme pour un graphe.
- **Un essai de pixels qui échoue à chaque fois peut dire vrai.** `test_le_bouton_rotatif` a lu 43,5 V au lieu de 44 dès
  qu'une règle de style de ce lot a déplacé le dessin d'un cinquième de pixel : une règle trop large, qui touchait les
  autres formes. Elle ne vaut plus que pour celles qui défilent. L'essai, lui, visait entre deux crans : il vise
  maintenant le milieu d'un cran. Mesurer le dessin avec et sans le lot, avant de toucher à l'un ou à l'autre.
- **Une clé de fiche se cherche avant de se prendre.** Les champs des onglets s'appelaient d'abord `vi-tab-…`, quand
  `vi-tab` est déjà le rang de tabulation : les deux se confondaient. Ils s'appellent `vi-pages-…`.
- **Un module de plus dans la page d'un programme est nommé à six endroits.** `scale.js` s'ajoute aux fichiers que le
  programme emporte pour une face-avant (`kIhmPage`, `src/codegen.cpp`) et pour une vue dessinée (`kDrawnPage`,
  `src/view.cpp`), et à quatre suites qui les énumèrent : `tests/test_ihm.py`, `tests/test_vue_dessinee.py`,
  `tests/test_vue_apercu.py` et `tests/test_ui_interface.py` ; `windows.js` de même. Celle de l'aperçu n'est pas une
  suite du lot : c'est la passe sur la copie figée qui l'a montrée. Chercher le nom d'un module voisin (`plot.js`) dans
  `src/` et dans `tests/` les donne toutes.
- **Un navigateur piloté ne montre pas ce que fait une vraie fenêtre.** Les suites de l'éditeur ouvrent les pages dans
  un Chromium sans écran : une fenêtre n'y a ni barre de titre, ni voisine qui la couvre, et prend la taille qu'on lui
  dit à l'instant. Cinq défauts de « Plusieurs fenêtres » n'ont paru qu'à la main, dans des fenêtres `--app=`, sous Xvfb
  et openbox, menées par le port de débogage (`--remote-debugging-port`, `connect_over_cdp`). Ce qu'elles ont appris est
  rejoué par un script qui imite le navigateur (`tests/test_ui_fenetres.py`, `COMME_UNE_VRAIE`, `QUI_AGIT`). Deux
  pièges : `page.evaluate` compte pour un geste de l'utilisateur, `Runtime.evaluate` avec `userGesture: false` non ; et
  une fenêtre naît sur `about:blank`, où le script d'essai passe déjà.
- **Une faute posée dans un en-tête se compile avec ses voisins.** `#include "…"` cherche d'abord à côté du fichier qui
  le porte. Un `panel_transport.h` fautif, copié seul dans un dossier à part, y côtoyait l'original, que
  `panel_events.h` prenait à côté de lui : deux fois les mêmes types, et un programme qui ne se compile plus. L'essai
  copie maintenant tous les en-têtes à côté de celui qu'il change (`test_fautes_vues`, `tests/test_panel_transport.py`).
- **Une règle qui change laisse des essais qui la tenaient.** Deux essais attendaient encore qu'une vue web refuse une
  variable globale, hors des suites du lot : avant de dire qu'une règle a changé, chercher son ancien message dans
  `tests/` (`grep`).
- **Un essai qui cherche un morceau de texte ne voit pas ce qui l'entoure.** L'aide montrait des accents graves dans
  vingt-huit lignes de quatre sujets, depuis qu'elles existaient : chaque essai y trouvait sa phrase. C'est en regardant
  la fenêtre qu'on l'a vu. Un écran nouveau se regarde, en plus de s'essayer ; et l'essai de l'aide de la vue web refuse
  maintenant un accent grave resté à l'écran.
- **Un cadre servi à un autre port de la même machine tourne sur le fil de la page qui le tient.** Une autre origine
  n'est pas un autre processus : c'est le site — le nom de la machine — qui en décide. L'aperçu, d'abord servi à un autre
  port de 127.0.0.1, laissait une boucle sans fin d'un script de vue figer l'éditeur entier ; aucun essai ne le montrait,
  puisque aucun n'écrivait de script fautif. Avant de livrer ce qui exécute le code de l'utilisateur, lui donner le pire :
  une boucle qui ne finit pas. Et une page neuve du même site est remise dans le processus de l'ancienne, même figé :
  d'où une adresse par aperçu.
- **Un fil que l'outil garde s'attend à la fin, et un essai le tient.** L'adresse de l'aperçu est écoutée par un fil de
  l'outil : sans son attente dans `~App`, l'outil avorte à la fermeture de sa fenêtre au lieu de finir. Les suites
  arrêtent presque toutes l'outil d'un signal, ce qui ne passe pas par là : `tests/test_app.py` ferme la fenêtre après un
  aperçu, et l'essai a été éprouvé à l'envers — l'attente retirée, il échoue.
- **Un essai qui attend une ligne déjà à l'écran n'attend rien.** L'essai de l'ordre de tabulation relançait l'aperçu,
  attendait « La page s'est présentée au programme. » au journal, puis envoyait la touche Tab à la page. La ligne de
  l'aperçu précédent y était encore : de temps en temps, selon la charge de la machine, la touche partait vers une page
  pas encore chargée. Rejoué en boucle avec les événements de la page, l'essai a montré un défaut de l'éditeur plutôt
  qu'une attente à ajouter — un journal qui survivait à sa page. Ce qu'un essai attend doit être dit par ce qu'il vient
  de provoquer, et par rien d'autre.
- **Une marque qui s'en va ne dit pas ce qui l'a ôtée.** Pour attendre la fiche après un geste, `fiche_refaite`
  (`tests/test_ui_vue_dessinee.py`) la marque, fait le geste, et attend que la marque parte : la fiche a été refaite.
  Dans la passe de la barre de menus, un essai a lu une fois, juste après, la fiche d'avant le geste : une barre glissée
  dans son panneau, que la fiche disait encore collée. Rejoué en boucle, les gestes et les dessins de la page datés, il
  a échoué 4 fois sur 30, et montré chaque fois la fiche refaite *pendant* le geste — par la vérification du geste
  d'avant, qui revient près de deux cents millisecondes après lui, quand un élément qu'on tire en prend cent cinquante.
  La marque partie, plus rien n'attendait la fiche de ce geste-ci, que le navigateur a refaite de 7 à 19 millisecondes
  après lui : assez pour que l'essai lise avant. Provoqué exprès — le geste arrêté à mi-chemin jusqu'au retour de la
  vérification —, la fiche a été lue périmée 8 fois sur 12 ; le modèle, lui, avait changé chaque fois : l'éditeur
  n'était pas en cause. L'attente fait maintenant suivre la marque d'un minuteur de la page, posé après le geste et sans
  délai, qui passe après celui que le geste a fait poser à la fiche : aucun échec sur 30, ni sur 12 provoqués. Une
  attente qui se fie à un signe doit savoir tout ce qui le donne.
- **L'échelle simulée d'un contexte de Playwright n'atteint pas une page d'un autre processus.** À
  `device_scale_factor=2`, la page de l'aperçu, isolée, se dessine à mi-taille dans son cadre, et un clic à ses
  coordonnées la manque : c'est l'émulation, pas l'éditeur — un navigateur lancé pour de bon à l'échelle deux
  (`--force-device-scale-factor=2`) la montre à sa taille. Le bloc de la capture de l'aperçu, dans `tests/apercu.py`,
  lance le sien ainsi ; les essais, à l'échelle un, n'en souffrent pas.
- **Un essai du cœur qui échoue une fois se rejoue par centaines avant d'être classé.** `test_vue_web.py` a eu un échec,
  une fois, dans une passe de douze suites ; rejoué seul, l'essai passait. Son programme, relancé 2 500 fois, a perdu
  9 fois une commande locale : la fenêtre ne la recevait jamais. Une copie du runtime, instrumentée hors de l'arbre, a
  montré l'ordre des faits — la version prise, un état rassemblé sans la variable, puis l'inscription —, et la correction
  tient en deux lignes échangées (`fl_panel.h`). Le défaut était dans la 0.62.0 livrée, et aucun essai ne l'avait vu :
  l'intervalle est étroit, et presque tous règlent ou écrivent la variable qu'ils attendent, ce qui la fait arriver. Le
  mécanisme connu, un essai le provoque à coup sûr — un emplacement du banc tient le verrou pendant qu'une variable naît —
  au lieu d'attendre la chance ; et une faute posée dans la source vérifie qu'il le voit.
- **Trois lots menés à la fois se rencontrent dans les listes écrites en entier, et dans les numéros.** Le 28 décembre,
  les cadrans, la fenêtre de bureau et la structure d'événements ont chacun ajouté un exemple, des suites et des
  décisions à `docs/face-avant.md`. Les numéros des décisions ont été partagés d'avance entre les trois — 84 à 98,
  99 à 114, à partir de 115 —, ce qui laisse un trou tant que les trois ne sont pas fusionnés, et aucune décision à
  renuméroter. Les listes — celle des exemples dans `tests/test_api.py` et `tests/test_ui_projets.py`, les comptes de
  `CLAUDE.md` et de ce document — sont refaites par celui qui fusionne après un autre : il reprend `main`, garde les
  deux côtés, et rejoue ce que la réunion touche.
- **Un essai qui échoue une fois sur dix dit peut-être vrai : on l'arrête sur l'échec, et on lit les piles.** L'essai de
  Windows qui tire la fenêtre de bureau a échoué une fois sur trois lancements, puis passé. Rejoué en boucle sans rien y
  changer, il a échoué de nouveau ; son geste seul, rejoué à part, figeait le programme une fois sur douze. Sur un
  programme figé, `winedbg` (`attach`, `bt all`) a donné les piles de ses fils, et la table des symboles de l'exécutable
  leurs noms : deux fils s'attendaient, chacun tenant le verrou que l'autre voulait. Une attente de plus dans l'essai
  aurait caché un programme qui se fige chez l'utilisateur dès qu'il déplace sa fenêtre. Le mécanisme connu, un essai le
  provoque à coup sûr, sous Linux, et la règle s'écrit : dans ce runtime, le fil du diagramme n'appelle rien qui prenne
  le verrou de SDL (`.claude/rules/runtime.md`).
- **Une fenêtre que le programme dessine lui-même ne se lit pas comme une page : son pilote est dans le runtime.**
  Playwright n'y voit rien, et une image ne dit pas ce qu'un champ montre. Le runtime de la fenêtre de bureau joue donc
  lui-même un scénario (`FILAIRE_BUREAU_SCRIPT`) — attendre un texte, cliquer un élément, taper, relever ce que chaque
  élément dit et où il est — et les essais lisent ces relevés, plus quelques pixels sûrs. Ce que ce pilote contourne
  s'essaie à part, avec de vrais événements du système (`xdotool` sur l'écran virtuel, la souris de Wine) : c'est ainsi
  qu'on a vu que SDL, sous Xvfb, reçoit deux fois chaque clic tant que XInput 2 n'est pas coupé (`SDL_VIDEO_X11_XINPUT2=0`).
- **Le `main` généré ne déclare rien qui puisse porter le nom d'une variable du VI.** Celui d'un programme à fenêtre de
  navigateur déclare `page`, `assets`, `ihm` et `pageCount` : une entrée du VI principal nommée ainsi ne se compile pas, et
  rien ne le dit avant le compilateur. Aucun essai ne le montrait : aucun ne nommait ses variables comme le code qui les
  entoure. Celui de la fenêtre de bureau tient en un appel, et son essai nomme exprès ses variables ainsi.
- **Une bibliothèque C livrée compilée se lie partout si elle ne demande pas la bibliothèque C.** La SDL3 de `tiers/` est
  compilée avec `SDL_LIBC=OFF` : le même fichier se lie avec un MinGW-w64 qui emploie msvcrt, avec un autre qui emploie
  UCRT, avec g++ comme avec clang++ — ce que l'essai du 27 décembre a vérifié avec trois compilateurs. Du C++ livré compilé
  n'aurait valu que pour un compilateur : Dear ImGui est donc livrée en sources, et compilée sur le poste.
- **Des fautes posées exprès dans le code neuf disent ce que ses essais ne tiennent pas.** Le nœud « Propriétés »
  avait ses essais, tous verts ; 101 fautes posées une à la fois dans son code de l'éditeur, neuf passaient sans
  qu'aucun essai échoue. Trois étaient dans un code que rien n'exécutait utilement : l'éditeur relisait le nœud, alors
  que le serveur rend le VI tel que le cœur l'a lu (`Workspace::readVi`) — du code en moins. Les six autres étaient des
  règles sans essai. Et en écrivant ces essais, un vrai défaut : une variable globale visée se supprimait. Le faire
  pour chaque lot, hors des suites, par un script jetable : un texte de la source, celui qui le remplace, l'essai qui
  doit le voir.
- **ESLint ne dit pas un nom qui n'existe pas** : `tools/eslint.config.mjs` éteint `no-undef`. Une constante retirée de
  `designer.js` y servait encore au nom d'un écran, et il n'en a rien dit. Avant de livrer un lot de l'éditeur, le
  rejouer une fois avec `--rule 'no-undef: error'` : dix lignes sur des objets du navigateur (`URLSearchParams`,
  `CSSStyleSheet`, `Element`, `Response`, `CustomEvent`) sont normales, toute autre est une faute.
- **Un refus du serveur ne s'essaie pas dans une suite de l'éditeur.** Le navigateur écrit une erreur à sa console
  pour une réponse 400, et l'éditeur des essais (`app`) fait échouer l'essai dont la console en a une. Le refus du
  serveur s'essaie dans la suite du cœur ; celle de l'éditeur tient le refus que l'éditeur prononce lui-même.
- **Le nom d'un fichier se cherche avant d'être pris.** `docs/proprietes.png` existait : c'est la capture des
  « Propriétés » d'un objet, de la 0.42. Celle du nœud est `docs/proprietes-ihm.png`.
- **Une famille de plus au menu de pose déplace ses voisines.** `tests/test_ui_pose.py` écrit l'ordre des tuiles en
  entier, et l'essai de chaque famille dit qui la précède et qui la suit (`noms.index(`, dans `tests/test_ui_*.py`).
  La famille « IHM », posée entre « Console » et « Système », a fait échouer `tests/test_ui_famille_systeme.py`, que
  seule la passe complète a joué : les suites du lot et leurs voisines passaient. La phrase du README qui liste les
  familles (« Sa famille ») avance avec elles ; six familles plus anciennes y manquaient.
- **Ce qui se dit deux fois se compare.** « Voir la popup » refait dans l'éditeur ce que le programme demande à sa
  fenêtre (`popupOf`, `web/js/popups.js` ; `PopupBox`, `resources/fl_dialog.h`). La documentation disait l'essai qui les
  tient d'accord ; il n'existait pas. Écrit, sur trente-cinq popups dont dix-sept aux réglages bizarres, il a trouvé du
  premier coup cinq écarts : un entier de −2,5 arrondi à −2 d'un côté, à −3 de l'autre ; 1e-05 écrit en toutes lettres ; un
  pas, une longueur négatifs, que le programme ramène à zéro ; un tiers au seizième chiffre. Et un défaut du programme, un
  entier de −0,4 montré « -0 ». Quand deux codes doivent dire la même chose, un essai les fait parler tous les deux,
  et c'est aux bords qu'ils se séparent.
- **Un essai qui attrape une erreur pour rendre du vide ne vérifie rien.** Celui qui lisait ce qu'un programme donne à sa
  page demandait une adresse qui n'existe pas, et finissait par `.catch(() => '')` : il cherchait des mots dans un texte
  vide, n'en trouvait pas, et passait. Il devait dire que ces mots n'y sont pas. Un essai qui attend une absence commence par
  une présence : le même texte contient bien autre chose.
- **Un tirage au hasard ne remplace pas les cas choisis.** Vingt-neuf fautes posées une à une dans le calcul des éléments
  personnels (`web/js/ownmodel.js`) : les cas choisis en voyaient vingt-huit, puis toutes, une fois ajouté celui qui manquait ;
  deux mille tirages en voient quinze. Un tirage ne vérifie que ce qui est vrai de tous les cas — rien de perdu, rien en double,
  chaque chose à sa place. L'ordre du dessin, un lien à écarter, l'épaisseur d'un trait qui ne s'étire pas se disent sur un
  exemple.

## Les documents

| Document | Ce qu'on y trouve |
| --- | --- |
| `CLAUDE.md` | comment travailler dans ce dépôt : compiler, essayer, les règles |
| `README.md` | le mode d'emploi complet, ce que fait chaque version, les limites, la feuille de route vue de l'utilisateur |
| `docs/architecture.md` | comment c'est fait, module par module ; les essais ; l'histoire et les raisons de chaque version (§ 12) |
| `docs/verifications.md` | ce que chaque version a vérifié avant d'être livrée |
| `docs/feuille-de-route.md` | les lots à venir et leur contenu |
| `docs/options-projet.md` | les options d'un projet et le programme cible d'une DLL : ce que l'utilisateur a demandé, ce que fait CPM, ce qui est décidé |
| `docs/face-avant.md` | la face-avant, la vue web et sa fenêtre de bureau : ce que l'utilisateur a demandé, mot pour mot, ce qui est décidé, le découpage |
| `docs/code-textuel.md` | les projets sans diagramme, l'éditeur de code, les outils repris de CPM : ce qu'il a demandé, choisi, et ce qui a été décidé sans lui |
| `docs/debogage.md` | déboguer sur le diagramme : ce qu'il a demandé, ce qui est décidé, ce qui est vérifié ou non |
| `tiers/LISEZ-MOI.md` | les bibliothèques tierces de la fenêtre de bureau : d'où elles viennent, leurs versions, comment les refaire |
| `docs/claude-code.md` | ouvrir ce projet dans Claude Code, sur le PC et sur le web |
| `tools/README.md` | vérifier et empaqueter une version |
| `docs/instruments*.md`, `docs/macros-dessinees.md` | les instruments et leurs profils ; l'étude des macros dessinées |
