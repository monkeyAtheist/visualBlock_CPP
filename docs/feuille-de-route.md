# Filaire — la feuille de route

Le point du 25 décembre 2026, fait avec la 0.62.0 (livrée le 26).
L'ordre des lots ci-dessous a été proposé à l'utilisateur ce jour-là, vers 18 h 10 ;
il n'avait pas répondu quand la 0.62 a été préparée : **cet ordre est une proposition, pas une décision.**
Ce qui est décidé est dit comme tel, avec sa date.

Voir aussi : `docs/etat.md` (où en est le projet), `docs/architecture.md` § 12 (l'histoire de chaque version,
ce qu'elle a tranché, les notes de conception), `README.md` (« Feuille de route », « Limites »).

## Les treize étapes du 9 décembre

L'ordre général a été revu avec l'utilisateur le 9 décembre 2026. Deux principes : les bases avant les domaines,
et ce qui prépare la suite avant ce qui en dépend.

| # | Étape | État | Ce qui reste |
| --- | --- | --- | --- |
| 1 | Nombres complexes, vecteurs, matrices | faite (0.15, 0.17, 0.19) | — |
| 2 | Calcul numérique et signal | faite (0.26, 0.27) | — |
| 3 | Exécution parallèle | faite (0.29, 0.33, 0.34) | — |
| 4 | Clusters, dictionnaires, types numériques, énumérations | presque (0.38 à 0.40, 0.56) | ensembles ; condition sur des intervalles |
| 5 | Build avancé et bibliothèques | commencée (0.30, 0.35 à 0.37, 0.49, 0.53, 0.54, 0.58) | le build avancé lui-même : lot 7 |
| 6 | Face-avant | en cours (0.59 à 0.62 ; vue web écrite à la main, dessinée, puis ses textes, son aperçu et sa page reprise ; variables globales sur une IHM ; écrans d'une vue ; cadrans, barres et interrupteurs ; structure d'événements ; fenêtre de bureau d'une vue dessinée ; plusieurs fenêtres dans une IHM) | lots 2 à 6 |
| 7 | Classes | faite (0.41 à 0.47) | — |
| 8 | Code textuel | presque (0.10, 0.31, fichiers libres, puis projets sans diagramme, éditeur de code et bibliothèques, IHM et son `ui.h`) | lot 8 |
| 9 | Macros | faite (0.28, 0.31) | les macros dessinées : étude seulement (`docs/macros-dessinees.md`) |
| 10 | Application sans navigateur | faite pour l'éditeur (0.13) ; pour un programme à vue dessinée, par sa fenêtre de bureau (28 décembre : lot 6) | la vue web du système, pour la face-avant et une page écrite à la main : voir lot 2 |
| 11 | Image et son | faite (0.50 à 0.52) | — |
| 12 | Confort de l'éditeur | au fil de l'eau | lot 9 |
| 13 | Build incrémental | fait pour g++ et clang++ (0.34.1, 0.35) | MSVC |

Hors numérotation, ajoutés en route à la demande de l'utilisateur et faits : la famille « Système » (0.48),
les VI génériques (0.55), la structure de spécialisation (0.57), le Wi-Fi et le Bluetooth (0.53, 0.54, 0.58).

## Les lots à venir, dans l'ordre proposé

Chaque lot donne une version, parfois deux ou trois. Pour chacun : ce qu'il contient, où il s'accroche dans le code,
comment il se vérifie, et ce qu'il faut demander à l'utilisateur avant d'écrire.

### Lot 1 — les réglages de la fenêtre de l'IHM : fait, 0.62

La fenêtre à la taille de la zone, agrandie ou en plein écran ; son contenu à sa taille ou à l'échelle.
Voir `README.md`, « Ce que fait la version 0.62.0 ».

### Lot 2 — la fenêtre que le programme crée lui-même

**Fait le 28 décembre pour une vue dessinée, par un autre chemin.** Sa carte du 28 décembre à 17 h 59 a retenu une fenêtre
de bureau faite avec SDL3 et Dear ImGui (lot 6, point 5) : pour une vue dessinée, le programme crée sa fenêtre lui-même,
et les réglages demandés le 25 décembre y sont — la croix inactive tant que le diagramme tourne, la taille fixe, la
fenêtre qui reste où elle s'ouvre, toujours au premier plan, l'icône de la fenêtre —, avec une fermeture que le programme
connaît aussitôt. Ce lot-ci reste entier pour ce qui passe par un navigateur : l'IHM de la face-avant et la page écrite à
la main. De sa liste, la fenêtre de bureau ne fait pas encore : une fenêtre sans barre de titre, sa position à l'écran,
ses tailles limites, l'icône dans le fichier de l'exécutable. À lui demander avant d'écrire ce qui suit : si la fenêtre de
bureau lui suffit — le lot se réduit alors à ces restes —, ou s'il veut aussi ces réglages pour la face-avant.

**Pourquoi.** L'utilisateur a demandé le 25 décembre une fenêtre qu'on ne peut ni déplacer, ni agrandir,
ni fermer par sa croix. Une fenêtre d'Edge ou de Chrome ne le permet qu'en plein écran (lot 1).
Pour une fenêtre de taille ordinaire, il faut une fenêtre à nous.

**Contenu.**
- Sous Windows, une fenêtre Win32 créée par le programme, dans laquelle WebView2 (le moteur d'Edge) affiche la page
  que le programme sert déjà. Rien ne change côté page ni côté serveur.
- Les réglages que cela ouvre, dans la fiche de l'IHM : sans croix (ou croix inactive) ; taille fixe ; non déplaçable ;
  toujours au premier plan ; sans barre de titre ; position à l'écran ; taille minimale et maximale.
- L'icône du programme (dans l'exe, la barre de titre et la barre des tâches) et son nom dans la barre des tâches,
  qui sont aujourd'hui ceux du navigateur.
- La fermeture devient certaine : le programme sait quand sa fenêtre se ferme, sans attendre l'au revoir d'une page
  (les douze secondes de la limite actuelle disparaissent).
- Repli : sans WebView2 sur le poste, la fenêtre d'Edge ou de Chrome de la 0.61.

**Où.** `resources/ihm_transport.cpp` (`openWindow`, `closeWindow`) est le seul fichier qui sait ce qu'est une fenêtre ;
`resources/panel_transport.cpp` (`openIhm`, `windowClosed`) en tire ce qui dit que la fenêtre est fermée.
Le modèle : `ihm` de `panel` (`src/model.cpp`), la fiche (`web/js/face.js`, `ihmSheet`).

**Questions techniques à régler d'abord.**
- Le chargeur de WebView2 : `WebView2Loader.dll` à côté de l'exe (ce n'est plus « un seul exe »), la bibliothèque
  statique de Microsoft (au format de MSVC : MinGW ne la lie pas), ou notre propre chargeur
  (trouver le runtime par le registre et appeler son point d'entrée, comme le font d'autres projets).
- Les en-têtes de WebView2 avec MinGW-w64 (g++ 16.1 chez l'utilisateur) et avec MSVC.
- Le poste de l'utilisateur : un PC Windows sur ARM64, où MinGW 64 bits tourne par émulation, et un PC Intel.
  Le programme x64 émulé doit trouver un runtime WebView2 qu'il peut charger : à constater.
- D'après Microsoft, le runtime WebView2 est préinstallé sous Windows 11 et a été poussé sur Windows 10 ;
  un poste d'atelier coupé de Windows Update peut ne pas l'avoir.
- Sous Linux : garder la fenêtre de Chromium (il n'y a pas de WebView2), ou WebKitGTK plus tard.

**Vérification.** Wine n'a pas WebView2 : ce lot ne s'essaie pour de bon que sous un vrai Windows.
C'est la raison de le faire dans Claude Code, sur le PC de l'utilisateur.
Ici : la branche compilée contre un faux Windows (`tests/winstub`), comme `tests/test_fenetre.py` le fait déjà.

**À lui demander.** La fenêtre à nous d'office sous Windows, ou au choix dans la fiche ? Quels réglages d'abord ?

*Note.* La 0.61 avait écarté WebView2 (« une DLL de plus à côté de l'exe, et rien sous Linux ») tant que la fenêtre
d'Edge suffisait ; la demande du 25 décembre change la donne, pas ces deux objections, qui restent à lever.

### Lot 3 — les sélecteurs de fichier et de dossier

**Contenu.** Trois blocs de plus dans la famille IHM, groupe « Popup », où sont les boîtes de dialogue depuis le 31
décembre : « Choisir un fichier »
(ouvrir, avec des filtres), « Enregistrer sous », « Choisir un dossier ». Ils rendent un chemin et « validé ? »,
comme « Saisir une valeur ». Promis à l'utilisateur dès l'annonce de la 0.61.

**La question de fond.** Une page de navigateur ne donne pas le chemin d'un fichier choisi : c'est le programme
qui doit ouvrir la boîte. Deux voies :
- un explorateur dessiné par la page, que le programme renseigne (il liste les dossiers) : le même partout,
  dans la fenêtre du programme comme en mode labo dans l'éditeur, et il se vérifie ici ;
- la boîte du système (`IFileOpenDialog` sous Windows, `zenity` ou `kdialog` sous Linux) : familière, mais une branche
  par système, non vérifiable ici pour Windows, et hors de la fenêtre du programme.

Dans un programme sans IHM : le chemin se demande à la console, comme les autres boîtes.

**Ce qui existe depuis le 26 décembre** (après la 0.62, sans numéro de version encore). L'explorateur dessiné existe, pour
l'éditeur : `web/js/filebrowser.js`. Il ne connaît ni l'éditeur ni le serveur : on lui donne trois fonctions qui lisent le
disque — lister un dossier, donner les emplacements, créer un dossier. La première voie tient donc en ceci : que le
programme réponde à ces trois demandes (ce que fait l'outil est dans `src/server.cpp` — `listFolder`, `listPlaces`,
`makeFolder` — et `src/util.cpp`, `userFolders`), et que sa page ouvre la boîte. La fenêtre du programme y gagnerait aussi
le petit dossier d'une commande de chemin, que la face-avant a déjà dans l'éditeur (`spec.path`, `env.browse` dans
`web/js/elements.js`). La seconde voie reste ouverte : pour l'éditeur, la boîte dessinée a été prise sans que l'utilisateur
ait tranché (`docs/etat.md`).

**Et depuis le 30 décembre** (lot 5.9). Le programme sait faire l'une et l'autre : lister un dossier, donner les
emplacements, ouvrir la boîte de Windows devant sa fenêtre (`resources/disk_transport.h` : `fl::disk::list`, `places`,
`tools().pick`) ; et sa fenêtre a le petit dossier d'une commande de chemin. Restent les trois blocs, qui ouvriraient
cette boîte depuis le diagramme : les mêmes fonctions, appelées par son fil, et la boîte dessinée là où le système n'en a
pas.

**Où.** `resources/fl_dialog.h`, `resources/panel_transport.cpp` (les boîtes passent par l'état : `dialog`, `/answer`),
`web/js/dialogbox.js`, `resources/core.blocks.json`.

### Lot 4 — les événements de l'IHM, les nœuds de propriétés et de méthodes

**Demandé le 28 décembre à 20 h 26 (temps universel)**, dans le message qui demande d'enrichir les IHM (lot 5) : « Il
serait bien également de pouvoir associer une fonction de callback (un VI) au déclenchement d'un action sur le controle
et / ou récupérer les events dans une boucle event à la façon d'un labview (à étudier). Il faudrait également pouvoir
Récupérer / mettre à jour les paramètres des différents elements de l'IHM avec l'équivalent d'un noeud de propriétés /
invoke nodes. » — le tout « sur les differents types d'IHM ». L'étude lui a été remise le soir même, avec une carte ; il
y a choisi, à 20 h 45 : **« Les deux, la structure d'abord »** — la structure d'événements à la façon de LabVIEW, puis
les VI de rappel à la façon de LabWindows/CVI, sur la même file d'événements. `docs/face-avant.md` garde ses mots, la
carte et ses quatre réponses. **Il n'a choisi que cela** : la place du nœud « Propriétés » entre les deux, et le reste
de l'ordre, sont une proposition. Le 29 décembre, une carte lui demandait lequel faire d'abord, du nœud « Propriétés »
ou des VI de rappel ; elle a été retirée avant sa réponse, et le nœud est passé le premier.

| | Lot | État |
| --- | --- | --- |
| 4.1 | La structure d'événements (le « lot B » de l'étude) : la file d'événements du programme, et trois événements — la valeur d'une commande a changé, la fenêtre se ferme, le délai est écoulé —, pour la face-avant d'un VI exécuté seul, la fenêtre du programme et une vue web | **fait le 28 décembre, dans `main` depuis le 29, sans numéro de version encore** (`DemoEvenements`) |
| 4.2 | Le nœud « Propriétés » (« lot A ») : lire et écrire, pendant que le programme tourne, les réglages d'un élément de la face-avant ou d'une vue dessinée ; puis, sur ses retours du même jour, un ID pour chaque élément, un nœud réduit à celui de sa cible, une croix par ligne | **fait le 29 décembre, dans `main` le même jour, sans numéro de version encore** (`DemoProprietes`) ; ses retours, **faits et dans `main` le même jour** |
| 4.3 | Les VI de rappel (« lot C ») : un VI du projet appelé quand l'utilisateur règle une commande | **fait le 29 décembre, dans `main` le même jour, sans numéro de version encore** (`DemoRappels`) |
| | La suite du « lot C » : les gestes sur un élément — clic, double clic, touche, focus —, pour la structure d'événements comme pour les VI de rappel | **fait le 29 décembre, dans `main` le même jour, sans numéro de version encore** (`DemoGestes`) |
| | La fin du « lot C » : le nœud « Méthode » — donner le clavier à un élément, le remettre à sa valeur initiale, effacer un graphe, montrer une ligne, mettre la fenêtre au premier plan, la fermer | **fait le 30 décembre, sans numéro de version encore** (`DemoMethodes`) |
| 4.4 | La suite (« lot D ») : ce qu'un tableur et un arbre disent au diagramme — une case changée ou choisie, une branche ouverte ou refermée —, pour la structure d'événements et pour les VI de rappel, la fenêtre de bureau comprise | **fait le 30 décembre, sans numéro de version encore** (`DemoCases`) |
| | La fin du « lot D » : viser un élément par son ID sur un fil, avec les nœuds « Propriétés » et « Méthode », pour qu'un même sous-VI serve à plusieurs | **fait le 30 décembre, sans numéro de version encore** (`DemoVoies`) |

**Contenu.**
- 4.1, fait : le mode d'emploi est dans `README.md` (« Attendre ce que fait l'utilisateur : la structure
  d'événements »), la façon dans `docs/architecture.md` (§ 4, § 5, § 6, § 8 « Les événements de l'IHM », § 9), ce qui a
  été tranché dans `docs/face-avant.md` (décisions 115 à 136). Le raccord de la fenêtre de bureau (SDL), faite à part —
  trois appels, `windowOpen()`, `userAssign()` et `windowClosing()`, avec leur essai —, a été posé le 29 décembre, quand
  elle a repris `main` (décision 302). Il en reste : un avertissement pour une commande écoutée que le programme ne
  montre sur aucune IHM.
- 4.2, fait : le mode d'emploi est dans `README.md` (« Régler un élément depuis le diagramme : le nœud
  « Propriétés » »), la façon dans `docs/architecture.md` (§ 4, § 5, § 6, § 8 « Les réglages qu'écrit le diagramme »,
  § 9), ce qui a été tranché dans `docs/face-avant.md` (décisions 170 à 189). Le nœud vise une variable que l'IHM
  montre, un élément de la vue dessinée ou un décor de la face-avant, par son ID, et lit ou écrit les réglages de sa
  fiche, de haut en bas, comme dans LabVIEW. Il l'a essayé le 29 décembre (« Très bien ça fonctionne ») et a demandé, à
  13 h 24, un ID par élément, des libellés courts, une croix par ligne et un bloc plus petit, dont l'aspect dise s'il
  vise une variable ou un décor : fait (décisions 190 à 199). Une propriété est la clé d'un réglage dans la table des
  éléments (`resources/ihm.elements.json`, lot 5.1) : un réglage nouveau du designer devient une propriété sans travail
  de plus. Une constante câblée sur un choix ou une couleur propose ses valeurs (demande du 11 décembre). Depuis que
  les lots 5.3 à 5.5 y sont réunis (29 décembre, décisions 167 à 169), « Grisé », « Invisible » et toute l'apparence
  s'écrivent de même, un panneau, des onglets et une barre de menus aussi, sans toucher à ce qu'ils contiennent. La
  fenêtre de bureau (SDL) lit les réglages écrits, l'état et l'apparence compris (décisions 303 et 304). Il en reste,
  s'il les demande : les réglages de la fenêtre elle-même (son titre, sa taille), ceux qui sont des listes (les zones de
  couleur, les menus d'une barre), une page écrite à la main.
- 4.3, les VI de rappel, fait pour la valeur d'une commande : le mode d'emploi est dans `README.md` (« Appeler un VI à
  chaque geste : les VI de rappel »), la façon dans `docs/architecture.md` (§ 4, § 5, § 6, § 8 « Exécuter l'IHM », § 9),
  ce qui a été tranché dans `docs/face-avant.md` (décisions 320 à 343). Dans la fiche d'une commande, d'une barre de
  menus, d'onglets, un champ « Au changement » reçoit un VI du projet (la clé `on` du modèle) ; ce VI reçoit la source,
  la valeur, celle d'avant et l'instant par des entrées reconnues à leur nom. Trois blocs font tourner l'ensemble,
  d'après ceux de CVI : « Exécuter l'IHM » (`RunUserInterface`), « Traiter les événements » (`ProcessSystemEvents`),
  « Quitter l'IHM » (`QuitUserInterface`). Les VI de rappel s'exécutent dans le fil du diagramme qui exécute l'IHM, l'un
  après l'autre : pas de concurrence nouvelle.
- 4.3, les gestes sur un élément, faits : le mode d'emploi est dans `README.md`, aux mêmes endroits que la structure
  d'événements et les VI de rappel, la façon dans `docs/architecture.md` (§ 4, § 5, § 6, § 8 « Les gestes, dans la
  page », § 9), ce qui a été tranché dans `docs/face-avant.md` (décisions 344 à 358). Il en reste, s'il les demande : le
  clic droit, avec un menu à dérouler ; la souris qui entre, qui sort, qui passe ; la molette ; un VI de rappel pour
  toute la fenêtre.
- 4.3, le nœud « Méthode », fait : le mode d'emploi est dans `README.md` (« Faire agir un élément depuis le
  diagramme »), la façon dans `docs/architecture.md` (§ 4, § 5, § 6, § 8 « Les méthodes de l'IHM », § 9), ce qui a été
  tranché dans `docs/face-avant.md` (décisions 400 à 417). Six méthodes, dans la table des éléments ; les ordres partent
  avec l'état que lit la fenêtre, une fois chacun. Avec lui, un champ qui a le clavier montre ce que le programme y
  écrit, dans toutes les IHM. Il en reste, s'il les demande : choisir une ligne ou une branche, montrer un article,
  dérouler un menu, poser le curseur dans un texte ; une sortie qui dise que c'est fait.
- 4.4, ce qu'un tableur et un arbre disent au diagramme, fait : le mode d'emploi est dans `README.md`, aux mêmes
  endroits que les gestes sur un élément, la façon dans `docs/architecture.md` (§ 4, § 5, § 8 « Les gestes, dans la
  page », § 9), ce qui a été tranché dans `docs/face-avant.md` (décisions 418 à 431). Tous les contrôles du lot 5 disent
  ainsi ce qu'on y fait, dans la fenêtre de bureau aussi : l'onglet changé, l'article et la branche choisis, la valeur
  d'un tableur, par leur variable ; la case changée ou choisie, la branche ouverte ou refermée, par un geste. Il en
  reste, s'il les demande : dire quelle ligne a été ajoutée ou retirée, refuser une saisie, déplacer une branche.
- 4.4, un élément reçu sur un fil, fait : le mode d'emploi est dans `README.md` (« Un nœud pour plusieurs éléments »),
  la façon dans `docs/architecture.md` (§ 4, § 5, § 6, § 8 « Un élément reçu sur un fil », § 9), ce qui a été tranché
  dans `docs/face-avant.md` (décisions 432 à 442). Les nœuds « Propriétés » et « Méthode » prennent une entrée « ID »,
  un texte : celui de la fiche d'un élément, ou le nom d'une variable, que donnent déjà la borne « source » d'un cadre
  et l'entrée « source » d'un VI de rappel. Un même sous-VI, une boucle, un VI de rappel servent ainsi à plusieurs
  éléments. Il en reste, s'il les demande : lire et écrire la valeur d'un élément reçu, donner la liste des éléments de
  l'IHM.

**Où.** Fait pour 4.1 : le runtime (`resources/panel_events.h`, `fl_events.h` ; `panel_transport.cpp`, où `/set` passe
par `userAssign`), le nœud `event` du cœur (`src/model.cpp`, `analysis.cpp`, `codegen.cpp`), `web/js/structures.js`, le
format 46 des VI. Fait pour 4.2 : le runtime (`resources/fl_panel.h` : `flrt::property`, `flrt::property_int` et les
siennes), le nœud `ihmprop` du cœur (`src/model.cpp` ; `view.cpp`, où `ihmKey` lit la table et `checkIhmProps` dit ce
qu'aucune IHM ne montre ; `analysis.cpp` ; `codegen.cpp`), `web/js/ihmprops.js` pour le nœud dans l'éditeur, et pour les
pages `sheet.js`, `viewsheet.js`, `ihm.js`, `vue.js`, `face.js` ; le format 47 des VI. Fait pour 4.3 : le runtime
(`flrt::Callbacks`, au bas de `resources/fl_events.h`), le cœur (`ihmCallbacks`, `src/view.cpp` ; `callbacksFile`,
`src/codegen.cpp`), `web/js/callbacks.js` pour les deux fiches ; le format 50 des VI et le format 7 des vues ; et, pour
les gestes, `resources/panel_events.h` (`userGesture`, `listened`), `web/js/gestures.js` pour les pages, `tellGestures`
(`resources/desktop_transport.cpp`) pour la fenêtre de bureau ; le format 51 des VI et le format 9 des vues ; et, pour
le nœud « Méthode », les fonctions `flrt::method_…` de `resources/fl_panel.h`, les ordres de `panel_transport.h`, le
nœud `ihmcall` du cœur (`ihmDoes`, `src/view.cpp` ; `emitIhmCall`, `src/codegen.cpp`), `web/js/ihmcalls.js` pour
l'éditeur, `obey` pour les pages et pour la fenêtre de bureau ; le format 52 des VI ; et, pour les cases et les
branches, `changedCells` (`web/js/table.js`, et son double dans `desktop_transport.cpp`), `userGestures`
(`resources/panel_events.h`), la forme d'un geste (`IhmGesture::form`, `src/model.cpp`) ; le format 53 des VI et le
format 10 des vues ; et, pour l'élément reçu sur un fil, `resources/fl_elements.h` et la table du programme
(`elementsFile`, `src/codegen.cpp` ; `ihmNames`, `src/view.cpp`), les constantes qui suivent un ID (`renameElements`,
`followName`, `web/js/doc.js`) ; le format 54 des VI.

**À lui demander.** Ce qu'il dit de la structure d'événements, une fois `DemoEvenements` essayé chez lui, et du nœud
« Propriétés » dans son nouvel aspect. Si l'ordre lui allait — le nœud « Propriétés » avant les VI de rappel : il ne l'a
pas choisi. Pour le nœud « Propriétés » : s'il lui faut des propriétés qui ne sont pas des réglages de la fiche — la
valeur écrite avec son événement, le focus, le titre ou la taille de la fenêtre — et si une valeur hors bornes doit être
une erreur plutôt qu'une valeur ramenée. Ce qu'il dit des VI de rappel, une fois `DemoRappels` essayé chez lui, des
gestes, une fois `DemoGestes` essayé, et du nœud « Méthode », une fois `DemoMethodes` essayé ; s'il lui faut aussi le
clic droit, la souris qui passe, la molette. Ce qu'il dit des cases et des branches, une fois `DemoCases` essayé, et
d'un élément reçu sur un fil, une fois `DemoVoies` essayé. Si la fermeture de la fenêtre doit pouvoir être refusée par
le diagramme : une fenêtre de navigateur ne le permet pas, une fenêtre de bureau le pourrait. Et ce que les lots 4.1 et
4.2 ont choisi sans lui (`docs/face-avant.md`, décisions 117 à 136, 170 à 189, 194 à 199), et 4.3 après eux (320 à 358,
400 à 417), puis 4.4 (418 à 442).

### Lot 5 — les éléments avancés et les graphes

**Demandé le 28 décembre à 20 h 26 (temps universel)** : « enrichir nos IHM avec des dials, des barre graphes, des tab ou
l'on a des onglets du contenus, un tableurs, des tree, differents types de switch », régler chaque contrôle (« polices,
style, bordures, couleurs, dimmed, invisible »), « plusieurs panels dans une vue » à la façon de LabWindows/CVI, un
« menuBar » en haut ou sur un côté, des actions pour ranger les éléments — le tout « sur les differents types d'IHM ». Son
message est cité en entier dans `docs/face-avant.md`. Six lots lui ont été annoncés le même jour, à 20 h 34. **Leur ordre
est une proposition : il ne l'a pas choisi**, la carte qui le lui demandait ayant été retirée pour ne pas l'attendre.

| | Lot | État |
| --- | --- | --- |
| 5.1 | Cadrans, barres, interrupteurs : le cadran à aiguille, le bouton rotatif, la barre graduée ou debout, le réservoir, le thermomètre, le grand afficheur, les interrupteurs à bascule et à levier, le bouton lumineux, le voyant carré ; les zones de couleur et le repère d'une échelle | **fait le 28 décembre, dans `main` le soir même, sans numéro de version encore** (`DemoTableauDeBord`) |
| 5.2 | Ranger : aligner sur six repères — les quatre bords, « Centrer en X », « Centrer en Y » —, répartir, donner la même largeur ou la même hauteur, dans une vue web et sur la face-avant ; un élément seul centré dans la fenêtre ; le cadre de sélection de la face-avant | **fait dans la nuit du 28 au 29 décembre, dans `main` depuis le 29, sans numéro de version encore** |
| 5.3 | L'apparence et l'état de chaque élément : grisé, invisible ; la police, la taille, la graisse, l'italique et la couleur des lettres, la couleur du libellé ; le fond ; la couleur, l'épaisseur et l'arrondi de la bordure — pour un élément ou pour plusieurs éléments choisis, dans une vue web et sur la face-avant | **fait le 29 décembre, dans `main` le même jour, sans numéro de version encore** ; une fenêtre de bureau les dessine depuis le même jour |
| 5.4 | Un panneau et des onglets, qui contiennent d'autres éléments : un élément s'y pose à la souris, s'y déplace, en sort ; la barre d'onglets en haut, en bas, sur un côté ou cachée ; une variable qui dit l'onglet montré ; copier et supprimer avec le contenu ; huit conteneurs au plus l'un dans l'autre | **fait le 29 décembre, pour la vue web (`DemoVueOnglets`) puis pour la face-avant d'un VI (format 48 des VI), dans `main` le même jour, sans numéro de version encore** ; une fenêtre de bureau les dessine depuis le même jour |
| 5.5 | Une barre de menus, qui se colle en haut, en bas ou sur un côté de la fenêtre, d'un panneau ou d'onglets : des menus, des articles, des séparateurs, sur deux niveaux ; un article choisi écrit son nom dans une variable de texte, et peut mener à un écran ; les menus se déroulent par-dessus tout, et se parcourent au clavier | **fait le 29 décembre, pour la vue web (`DemoVueMenus`, format 6 de `vue.ihm.json`), dans `main` le même jour, puis pour la face-avant d'un VI (format 49 des VI), sans numéro de version encore** ; une fenêtre de bureau la dessine depuis le même jour |
| 5.6 | Un tableur, qui montre et règle case par case un tableau de clusters, un tableau à une ou deux dimensions, une matrice, un dictionnaire ; un arbre, dont la branche choisie écrit son nom dans une variable de texte, et dont les branches sont dessinées ou données par un tableau de textes | **fait le 29 décembre, pour la vue web (`DemoVueTableur`, format 8 de `vue.ihm.json`) et pour la face-avant d'un VI, dans `main` le même jour, sans numéro de version encore**, sur le choix conseillé de deux cartes, qui est aussi celui qu'il a fait le lendemain ; une fenêtre de bureau les dessine depuis le même jour |
| 5.7 | Compléter les formes : une barre et un réservoir dont la hauteur réglée est celle du dessin, couchés ou debout dès la palette, des jeux de couleurs selon le remplissage, un couvercle ; la vraie hauteur de chaque élément | **fait le 30 décembre, sans numéro de version encore** |
| 5.8 | Des indicateurs : l'afficheur 7 segments, l'horloge, l'afficheur d'image | **fait le 30 décembre (format 11 de `vue.ihm.json`), sans numéro de version encore** |
| 5.9 | Des fichiers : un petit dossier au bout d'un champ de texte, qui ouvre la boîte « Ouvrir » de Windows ; un explorateur à poser | **fait le 30 décembre (format 13 de `vue.ihm.json`), sans numéro de version encore** |
| 5.10 | Des décorations de plusieurs styles : des traits, des flèches, des formes, des plaques en relief ou en creux, leurs ombres et leurs dégradés ; un cadre en prend le relief | **fait le 31 décembre (formats 14 de `vue.ihm.json` et 55 des VI), sans numéro de version encore** |
| 5.11 | Un cadre web : une page entière, avec son CSS et son JavaScript, dans un encadré — un fichier du projet, une adresse, ou du HTML qu'écrit le diagramme (demandé le 31 décembre, 0 h 14) ; dans la fenêtre de bureau, un bouton qui l'ouvre dans le navigateur | **fait le 31 décembre (`DemoCadreWeb`, formats 15 de `vue.ihm.json` et 57 des VI), sans numéro de version encore** |
| 5.12 | Cinq familles de design pour toutes les formes, au choix dans la fiche ; un élément neuf naît en « Moderne », ce qui est déjà dessiné garde son allure (sa réponse du 30 décembre) | **fait le 31 décembre, sans numéro de version encore** |
| 5.13 | Ses éléments à lui, premier lot : garder un groupe d'éléments dans son workspace, le reposer depuis la famille « Mes éléments » de la palette, lier ses valeurs aux variables de chaque IHM, le composer dans sa page, mettre à jour ceux qui sont posés (son choix du 31 décembre, 18 h 10 : « Comme l'image, en deux lots ») | **fait le 31 décembre, sans numéro de version encore** |
| 5.14 | Ses éléments à lui, second lot : des pièces dont la couleur, l'angle, la taille suivent une valeur, dans toute IHM — la vanne et la pompe de l'image du 31 décembre — ; essayer un élément dans sa page | **fait le 31 décembre (`DemoVanne`, formats 17 de `vue.ihm.json` et 58 des VI), sans numéro de version encore** |

Chacun vaut pour la face-avant d'un VI, pour la vue web et pour la fenêtre de bureau : les trois ont les éléments que
dit une même table, `resources/ihm.elements.json` (`docs/architecture.md` § 4, « La table des éléments d'une IHM »). Les
derniers viennent de ses messages du 30 décembre, 17 h 04, et du 31, 0 h 14 (temps universel), cités dans
`docs/face-avant.md`. Il y demande aussi de quoi dessiner ses propres éléments et les ranger dans la palette, « à la fin
sauf si tu estimes que l'on doit le faire en priorités » : ce sont les lots 5.13 et 5.14, et le second est ce qui reste.
Menés à part de ce lot : le VI de rappel, la boucle d'événements, les nœuds de propriétés et de méthodes (lot 4), et la
fenêtre de bureau (SDL).

**Contenu.**
- Éléments : le cadran, le réservoir et le thermomètre sont faits (lot 5.1) ; le panneau, les onglets et la barre de
  menus aussi, dans une vue web et sur la face-avant (lots 5.4 et 5.5, le 29 décembre), et le tableur et l'arbre (lot
  5.6, le même jour) ; l'image, l'horloge et l'afficheur 7 segments (lot 5.8), de quoi choisir un fichier (lot 5.9), des
  décorations (lot 5.10), une page web dans un cadre (lot 5.11), des familles de design (lot 5.12), ses propres
  éléments (lot 5.13). Restent des pièces qui suivent une valeur (lot 5.14) ; le son ; l'ordre de tabulation sur la
  face-avant (la vue web l'a depuis le 27 décembre : lot 6, étape 3 ; l'alignement et la répartition, eux, y sont depuis
  le lot 5.2). Notés en faisant le lot 5.1, et qu'il n'a pas demandés : des formes pour une énumération (des boutons
  radio, un sélecteur à crans), un interrupteur debout, des graduations le long d'une glissière, une échelle
  logarithmique, deux aiguilles sur un cadran, la virgule pour écrire les nombres. Et en faisant
  le lot 5.2 : la plus petite largeur ou hauteur, une taille écrite pour tous les éléments choisis ; centrer un groupe
  dans la fenêtre, aligner sur un bord de la fenêtre ; un vide choisi entre voisins ; des raccourcis au clavier pour
  ranger. Et en faisant le lot 5.3 : une police emportée par le programme (un fichier dans le dossier de la vue) ; le
  souligné ; le style du trait d'une bordure ; une taille et une graisse pour le libellé ; une apparence par état (une
  couleur à vrai, une autre à faux) ; un jeu d'apparences qu'on applique d'un coup à plusieurs éléments. Et en faisant
  le lot 5.4 : un panneau que celui qui se sert du programme déplace ou replie, un panneau dans sa propre fenêtre — les
  deux réponses de la carte du 29 décembre qu'il n'a pas choisies — ; un conteneur dont le contenu défile ; un élément
  sur plusieurs onglets ; un onglet grisé ou caché à lui seul ; une icône sur un onglet ; des onglets qu'on ferme, qu'on
  ajoute ou qu'on réordonne pendant l'exécution ; une fonction de `filaire` qui change l'onglet ; un conteneur à la
  taille de son contenu. Et, pour la face-avant : un élément ajouté droit dans un conteneur depuis le menu de la
  feuille ; copier ou dupliquer un conteneur ; une variable locale qui dit l'onglet sans être posée ; un exemple qui
  montre une face-avant à conteneurs. Et en faisant le lot 5.5 : un article qui agit comme un bouton, avec sa propre
  variable, pour tous ou au choix de chacun — les deux réponses de la carte du 29 décembre, 8 h 23, qu'il n'a pas
  choisies — ; des sous-menus ; une case cochée, une icône, un raccourci, une lettre soulignée dans un menu ; un menu au
  clic droit sur un élément ; un article que le diagramme grise, cache ou renomme pendant l'exécution ; une barre de
  menus qui pousse les autres éléments au lieu de les couvrir, et qui suit la fenêtre du programme quand on l'agrandit ;
  une fonction de `filaire` qui choisit un article. Et, pour la face-avant : un exemple qui montre une face-avant à
  barre de menus ; copier ou dupliquer une barre ; son rang dans l'ordre de tabulation. Et en faisant le lot 5.6 : des
  formules, un vrai tableur — une des réponses de la carte du 29 décembre, 14 h 59, qui attend la sienne — ; trier d'un
  clic sur un titre, filtrer ; une variable qui reçoive la ligne ou la case choisie, une autre les branches ouvertes ;
  annuler dans la fenêtre du programme ; une couleur par case ou par ligne ; un cluster réglé dans sa case ; une valeur
  initiale pour un tableau de clusters, que le VI garderait ; un tableau réglé sans renvoyer toute sa valeur ; une
  image, une case à cocher devant une branche ; des branches qu'on déplace à la souris.
- Graphes : échelle logarithmique ; curseurs posés et mesure entre deux curseurs ; deux axes Y ; graphe d'intensité ;
  graphe de booléens ; le zoom et les courbes cachées enregistrés avec le VI.
- Les variables globales du projet sur une face-avant : **fait le 27 décembre, dans `main` le même jour, sans numéro de
  version encore**, avec celles de la vue web (lot 6, « Le lot à part des variables globales »).

**Où.** `web/js/elements.js`, `sheet.js`, `graph.js`, `plot.js`, `scale.js` (partagés entre l'éditeur et la page du
programme) ; `resources/fl_panel.h` pour ce qui passe de nouveau entre programme et page. Une forme de plus se déclare
d'abord dans la table (`resources/ihm.elements.json` : son nom, ses réglages, les types auxquels elle convient, le format
de `vue.ihm.json` où elle arrive), puis se dessine dans `web/js/elements.js` ; ses réglages de plus vont dans
`web/js/elementfields.js`, qui sert les deux fiches ; `tests/test_elements.py` tient la table et le dessin d'accord.
Ranger : les calculs et les lignes des menus sont dans `web/js/viewgeom.js`, que l'éditeur d'une vue (`designer.js`) et
la face-avant (`face.js`) appellent ; un geste de plus s'y ajoute une fois, et paraît aux quatre endroits des deux.
L'apparence et l'état : un réglage de plus se déclare dans la table (sa clé, et les formes qui le prennent), se calcule
dans `web/js/scale.js` (`lookOf` : une classe, une variable), se dessine dans `web/style.css` (« L'apparence et l'état
réglés d'un élément ») et se règle dans `web/js/elementfields.js` (`lookFields`, pour les deux fiches et pour celle de
plusieurs éléments) ; `tests/test_ui_apparence.py` dessine chaque forme avec chaque réglage et compare à la table.
`applyLook` (`web/js/elements.js`) pose le tout sur un élément et se rappelle : c'est ce que le lot 4 appellera pour
changer un réglage depuis le diagramme.
Un conteneur : ses deux décors et ses clés sont dans la table (`panel`, `tabs` ; `in`, `page`, `pages`, `side`) ; il se
dessine dans `web/js/sheet.js` (`holderNode`, `holdFor`, `dressHolder`, que `web/js/viewsheet.js` réexporte ; `drawView`
pour une vue, `fillSheet` pour une face-avant) et `web/style.css` (« Un panneau, des onglets ») ; il vit dans
`web/js/vue.js` (`startTabs`) pour une vue, dans `web/js/sheet.js` (`wireTabs`, `holdTabs`) pour une face-avant ; il se
lit dans `src/view.cpp` (`readHolders`) et, pour une face-avant, dans `src/model.cpp` (`settlePanelHolders` : le format
48 des VI) ; ses gestes sont dans `web/js/designer.js` et dans `web/js/face.js`. Quatre suites le tiennent, mesures de
l'intérieur comprises (`docs/architecture.md` § 4, « Panneau, onglets ») : `tests/test_vue_conteneurs.py`,
`tests/test_ui_vue_conteneurs.py`, `tests/test_face_conteneurs.py`, `tests/test_ui_face_conteneurs.py`. Sur une
face-avant, la variable de l'onglet montré est `pageVar`, et non `var` (§ 4, « Un panneau, des onglets sur la
face-avant »).
Une barre de menus, dans une vue web : son décor et ses clés sont dans la table (`menu` ; `menus`, `dock`) ; elle se
dessine dans `web/js/sheet.js` (`menuNode`, `unfoldIn` ; `wireMenu` la fait vivre : dérouler, le clavier, l'article
choisi) et `web/style.css` (« Une barre de menus ») ; `web/js/vue.js` (`startMenus`) règle sa variable et mène aux
écrans. La géométrie du collage est là aussi (`dockedRect`, `isDocked`, `eachBarRoom`, `menuThickness`), sans rien de la
page ; c'est `web/js/designer.js` qui colle : tout geste y passe par `changeView`, qui remet à son bord chaque barre
collée que le geste n'a pas lui-même déplacée. Elle se lit dans `src/view.cpp` (`readMenus` ; `viewLinks` pour sa
variable). Deux suites la tiennent, mesures comprises (`docs/architecture.md` § 4, « Barre de menus ») :
`tests/test_vue_menus.py`, `tests/test_ui_vue_menus.py`.
La même barre sur la face-avant d'un VI : `web/js/sheet.js` (`wireBar`, `articleTeller`) la fait vivre ;
`web/js/face.js` la pose, la lie et la colle — tout geste y passe par `changeFace` — ; `src/model.cpp`
(`settlePanelHolders`, `panelMenus`) et `web/js/doc.js` (`settledMenus`) la lisent de même : le format 49 des VI. Ce que
les deux éditeurs font d'une barre — la garder collée, ses menus, leur part de la fiche — est dans
`web/js/menuedit.js`, à qui chacun dit ce qui lui est propre (`host`). Sa variable s'y appelle `menuVar`. Deux suites :
`tests/test_face_menus.py`, `tests/test_ui_face_menus.py`.
Un tableur, un arbre : deux formes de la table (`table`, `tree` ; `cols`, `head`, `rowNums`, `stripes`, `addRows`,
`follow` ; `nodes`, `more`, `sep`, `unfolded`), qu'offre `"tables": true` aux tableaux, et qu'un texte a parmi les
siennes. Chacune a son module, en deux moitiés — ce qui se calcule sans la page, que l'essai sous Node tient, puis le
dessin — : `web/js/table.js`, `web/js/tree.js`. Leur fiche est dans `web/js/elementfields.js` (`columnFields`,
`treeFields`) et `web/js/treeedit.js`. Le cœur lit les branches (`readTrees`, `src/view.cpp`) et lie la variable qui les
donne (`viewLinks`). Trois suites : `tests/test_vue_tableur.py`, `tests/test_ui_vue_tableur.py`,
`tests/test_ui_vue_arbre.py`.

**À lui demander.** Les quatre cartes du 29 décembre ont leur réponse, et c'est ce qui était fait. Le même jour, à
10 h 36 et 10 h 37 : un panneau est une zone fixe, un article de menu écrit son nom dans une variable de texte. Le 30, à
11 h 00 : un tableur montre et règle ses tableaux et ses clusters, les branches d'un arbre viennent de la fiche ou d'une
variable. Reste ce que chaque lot a choisi sans lui. Pour le lot 5.6 (décisions 360 à 384) : un tableau de clusters qui
commence vide, les flèches du clavier qui choisissent aussitôt une branche, pas d'annulation dans la fenêtre du
programme. Et ce que les lots 5.1 et 5.2 ont choisi
sans lui (`docs/face-avant.md`, décisions 84 à 98 et 137 à 146) : pour le second, la plus grande largeur quand on donne
la même, et l'élément seul qui se centre dans la fenêtre. Et ce que le lot 5.3 a choisi (décisions 147 à 166) : « style »
lu comme gras et italique ; une police nommée, sans fichier emporté ; le libellé, qui a reçu sa couleur en plus de ce
qui lui était annoncé. Et ce que le lot 5.4 a choisi (décisions 220 à 245) : un élément sur un seul onglet ; rien ne
défile dans un conteneur, et ce qui dépasse est coupé ; un conteneur neuf arrive derrière ce qui est dessiné ; l'ordre
de tabulation réglé onglet par onglet ; « classeur », le nom donné à des onglets. Et, pour la face-avant (décisions 250
à 268) : la variable de l'onglet montré se prend parmi celles que la face-avant montre ; supprimer un conteneur retire
de la face-avant ses entrées et ses sorties, qui se remettent par le menu ; un conteneur passe derrière les éléments
de la feuille.
Et ce que le lot 5.5 a choisi (décisions 269 à 290, hors la 270, qui est sa réponse) : la variable de l'article choisi,
que la boucle de l'exemple vide après l'avoir lue ; une barre qui couvre ce qui est sous elle, et que l'éditeur colle à
son bord ; plusieurs barres collées qui se partagent les bords dans l'ordre du dessin ; pas de sous-menus ; la vue web
d'abord, la face-avant ensuite.

### Lot 6 — la vue web

**Décidé le 23 décembre à 23 h 24.** L'IHM d'un programme est au choix : aucune, la face-avant de son VI principal,
ou une vue web — « soit l'un soit l'autre ». La vue web a son éditeur visuel (« UI designer ») et son code HTML, CSS
et JavaScript, modifiable à la main.

**Décidé le 26 décembre, par carte.** Pour une vue web, c'est le modèle du designer qui fait foi (`vue.ihm.json`), non le
HTML sur le disque : le designer enregistre un fichier neutre, auquel on ajoute du CSS, du JavaScript et des blocs de HTML.
Une page reprise à la main ne revient pas dans le designer ; une IHM SDL reste possible à partir du même modèle.
Le même jour, à « Voulez-vous que je lance son développement ? » (la première étape) : « Oui tu peux commencer ».

**Décidé le 26 décembre à 17 h 44 (temps universel)**, par sa réponse à trois questions, que `docs/face-avant.md` cite en
entier. Une seule vue par programme pour commencer — plusieurs, « à étudier ». Des positions en pixels, mises à l'échelle de
la fenêtre : « Oui cela me convient ». Les variables globales liées à une vue : intéressant, après une étude des
conséquences, des avantages, des inconvénients, des risques et de la plus-value. Les deux études sont dans le document de
conception de l'UI designer (« Deux études demandées le 26 décembre »), hors du dépôt.

**Décidé le 27 décembre à 1 h 17 (temps universel), par carte.** À « Lier les variables globales aux IHM : le faire, et à
quel moment ? » : « Oui, avant l'étape 3 » — « Un lot à part, pour la face-avant et la vue web, dès que l'étape 2 est
relue. L'étape 3 (CSS et JS édités dans Filaire, thèmes) vient ensuite. »

**Décidé le 27 décembre à 18 h 18 et à 18 h 36 (temps universel).** Sur « plusieurs » vues, par message : « on peut
commencer par plusieurs ecrans dans une même fenetre et je verrais ensujite à l'usage ». Puis par carte, à « Choisir
comment on passe d'un écran à l'autre dans la fenêtre du programme » : « Barre et boutons que vous posez » — « Vous posez
où vous voulez une barre d'onglets et des boutons « aller à tel écran » ; une variable du diagramme peut aussi dire
l'écran montré. » `docs/face-avant.md` cite le message et la carte en entier. Dans le même message, SDL : une IHM « aussi
simplement et efficacement que l'IHM web mais sans dépendre d'un webviewer », « une vraie application de bureau », et
« oui j'accepte les bibliothéques tierce » ; ce travail-là, mené à part, est fait depuis le 28 décembre (point 5).

**Décidé le 28 décembre à 17 h 59 (temps universel), par carte.** À « Faire les IHM de bureau avec Dear ImGui sur SDL3,
comme dans l'essai ? » : « Oui, faire le lot » — « Filaire propose une fenêtre de bureau pour une vue dessinée, avec le
même designer et les mêmes variables ; je le livre dans une pull request. » `docs/face-avant.md` cite la carte en entier,
avec ce qui lui a été annoncé à 18 h 06.

**Contenu, en deux ou trois versions.**
1. **Fait le 26 décembre, dans `main`, sans numéro de version encore** (`src/view.cpp`, `web/js/filaire.js`, l'exemple
   `DemoVueWeb`). Le projet choisit son IHM (`"ihm"` dans `project.json` ; le menu du projet, la boîte « Nouveau projet ») ;
   le programme sert une page écrite à la main, rangée dans `ihm/<vue>/`, à la place de la face-avant ; `filaire.js` lit,
   règle et écoute les variables du VI principal ; les erreurs de la vue sont dans l'onglet « Erreurs ».
2. **Fait le 26 décembre, dans `main` depuis le 27, sans numéro de version encore** (`web/js/designer.js`, `web/js/viewsheet.js`,
   `web/js/vue.js`, `src/view.cpp`, l'exemple `DemoVueDessinee`). L'éditeur visuel (« UI designer ») : l'onglet « Vue web »,
   à trois volets — la palette (les variables du VI principal, les formes, le décor), le canevas (la fenêtre du programme,
   où l'on pose, déplace, redimensionne et aligne) et la fiche de la fenêtre ou de l'élément choisi. Il pose des éléments
   (`items` : ceux de la face-avant, plus le texte, le cadre, l'image et le bloc de HTML) dans le modèle de la vue et les
   lie aux variables ; la page du programme dessine le modèle, comme `ihm.js` dessine une face-avant. Il n'écrit pas de
   HTML : c'est la décision du 26 décembre. Une ligne « Vue web », sous le projet, l'ouvre. Une vue neuve est dessinée ;
   `perso.css` et `perso.js`, rangés dans son dossier, sont chargés par le programme une fois la vue dessinée.
   Accordé dans la nuit du 26 au 27 décembre à la nouvelle interface de l'éditeur, entrée dans `main` entre-temps : l'onglet
   prend les deux palettes, et le menu « Édition » agit sur ses éléments et range les commandes de sa barre.
3. Ce que l'on ajoute à la main à une vue dessinée, dans Filaire, en deux parties.
   **Première partie faite le 27 décembre, dans `main` le soir même, sans numéro de version encore** (`web/js/weblang.js`,
   `web/js/designer.js`, `src/view.cpp`) : la feuille de style et le script de la vue (`perso.css`, `perso.js`) écrits dans
   les sous-onglets « Style » et « Script » de l'onglet « Vue web », dans l'éditeur de code, qui colore le CSS, le
   JavaScript et le HTML et propose ce que la vue a ; la page et les fichiers d'une vue écrite à la main, dans les leurs ; le
   canevas, qui applique la feuille de style sans rien charger d'ailleurs que du dossier de la vue ; et le thème de la
   fenêtre du programme — clair, sombre, ou comme le système —, que la feuille de style ajuste par des variables.
   **Les thèmes sont ceux qu'il a choisis** par carte le 27 décembre à 18 h 03 (`docs/face-avant.md`) : « Clair, sombre ou
   comme le système », le premier des quatre choix, qui était construit.
   **Seconde partie faite le 27 décembre, dans `main` le soir même, sans numéro de version encore** (`web/js/preview.js`,
   `web/js/simulation.js`, `web/js/previewbridge.js`, `web/js/viewpage.js`, `web/js/viewgeom.js`, `web/js/designer.js`,
   `src/view.cpp`, `src/server.cpp`) : « Aperçu », un sous-onglet qui joue la vraie page de la vue sans compiler, avec sa
   feuille de style et son script, devant un programme simulé dont on règle les indicateurs et dont on lit les commandes ;
   « Reprendre la page à la main », qui écrit `index.html` d'après le dessin une fois pour toutes — le décor en HTML,
   chaque élément lié dans une boîte que `filaire/js/vue.js` habille ; « Créer une variable » depuis la palette (une
   variable locale du VI principal, avec son accès sur le diagramme) ; « Répartir en largeur » et « en hauteur » ; l'ordre
   de tabulation des commandes (un rang par élément, donné au clic ou d'après la position).
   L'aperçu ne joue ni le diagramme ni ses boîtes de dialogue : ce serait un autre travail, à lui proposer s'il le veut.
   L'aller-retour d'une page reprise à la main vers le designer n'est plus au programme.
4. **Plusieurs écrans dans une même fenêtre : fait le 27 décembre, dans `main` le soir même, sans numéro de version encore**
   (`src/view.cpp`, `web/js/vue.js`, `web/js/viewsheet.js`, `web/js/designer.js`, `web/js/viewpage.js`, l'exemple
   `DemoVueEcrans`). Une vue a des écrans (`screens` ; le format 3 de `vue.ihm.json`) ; chaque élément est sur un écran,
   ou sur tous ; la fenêtre du programme en montre un à la fois, sans rien détruire de ce qu'elle cache. On en change par
   une barre d'écrans (`nav`) et des boutons d'écran (`goto`) que l'on pose, ou par la variable que la vue lie à l'écran
   montré (`window.screen`) : une commande, que la fenêtre règle et que le diagramme peut écrire, ou un indicateur, par
   lequel seul le diagramme change l'écran. Dans l'éditeur : les onglets des écrans au-dessus du canevas, « Écrans » dans
   la fiche de la vue, dans la palette et au menu « Édition » ; la page reprise à la main et l'aperçu les connaissent.
   `docs/face-avant.md`, décisions 71 à 83.
5. **La fenêtre de bureau d'une vue dessinée : faite le 28 décembre, dans `main` depuis le 29, sans numéro de version
   encore** (`src/view.cpp`, `src/tiers.cpp`, `src/toolchain.cpp`, `src/codegen.cpp`, `resources/desktop_transport.cpp`,
   `web/js/designer.js`, le dossier `tiers/`, l'exemple `DemoVueBureau`). « Fenêtre : du navigateur, ou de bureau »,
   dans la fiche de la vue (`window.kind`) : en « de bureau », le programme crée sa fenêtre avec SDL3 et y dessine la
   vue avec Dear ImGui, sans navigateur ni serveur local — le même designer, le même modèle, les mêmes variables, sans
   format nouveau. Tous les éléments du designer, les écrans, le clavier, les boîtes de dialogue ; quatre réglages de
   fenêtre (`closable`, `resizable`, `movable`, `top`) et son icône (`favicon.ico`). Les deux bibliothèques sont dans
   `tiers/`, à côté de l'outil ; Dear ImGui et le runtime de la fenêtre sont compilés une fois par poste. MinGW-w64
   seulement. `docs/face-avant.md`, décisions 99 à 114. Depuis le 29 décembre, dans la même pull request : les cadrans,
   les barres et les interrupteurs du lot 5.1 y sont dessinés comme dans la page, et un défaut du premier jet est
   corrigé — tirer la fenêtre pendant que le diagramme écrivait pouvait figer le programme (décisions 200 à 210).
6. **Plusieurs fenêtres, à la façon des panels de LabWindows/CVI : fait le 30 décembre, sans numéro de version encore**
   (`src/model.cpp`, `src/view.cpp`, `web/js/windows.js`, `web/js/popupedit.js`, `resources/desktop_transport.cpp`,
   l'exemple `DemoVueFenetres`). C'est sa demande du jour : « pouvoir poser plusieurs ecran distinct à la façon d'un CVI
   (en plus des ecran/onglets) ». Une vue, ou la face-avant d'un VI, a d'autres fenêtres que celle du programme
   (`popup` ; les formats 12 des vues et 56 des VI), chacune avec ses éléments, qu'un bouton, un menu ou le diagramme
   ouvre et ferme. Celle qui dépend d'une autre s'affiche à l'intérieur d'elle, d'après sa carte (« Dans son parent,
   comme CVI ») ; celle qui ne dépend d'aucune est une vraie fenêtre. Dans l'éditeur, une planche qui défile les montre
   toutes. `docs/face-avant.md`, décisions 500 à 520.
7. **Des popups sur le diagramme : faites le 31 décembre, sans numéro de version encore** (`resources/core.blocks.json`,
   `resources/fl_dialog.h`, `resources/panel_transport.cpp`, `resources/desktop_transport.cpp`, `web/js/dialogbox.js`,
   `web/js/popups.js`, `web/js/blockfields.js`, l'exemple `DemoPopups`). C'est sa demande de la nuit : des blocs qui
   ouvrent une popup — du texte, une image, des cases, un choix, une saisie, un nombre —, dont on choisit les boutons, 1
   pour A et 0 pour B, et la nature, son logo et sa couleur ; et une notification, qui n'arrête rien. Dans les trois IHM,
   et dans la console sans elles. `docs/face-avant.md`, décisions 580 à 597. Ce que l'annonce gardait pour la suite : un
   formulaire, plusieurs champs dans une même popup ; une popup de progression, que le diagramme fait avancer et referme.

**Le lot à part des variables globales : fait le 27 décembre, dans `main` le même jour, sans numéro de version encore**
(`src/codegen.cpp`, `src/view.cpp`, `src/analysis.cpp`, `resources/fl_panel.h`, `web/js/face.js`, `web/js/designer.js`,
l'exemple `DemoGlobalesIHM`). Une variable globale du projet se pose sur la face-avant d'un VI (le clic droit sur la
feuille ; format 45 des VI) ou se lie à la vue web (la section « Variables globales » de la palette), en commande ou en
indicateur ; dans le programme, tous les VI la lisent et l'écrivent sous le verrou de l'IHM. Les règles de cette première
version sont celles de l'étude : les types qui vont déjà sur une IHM ; une constante est toujours un indicateur ; un bouton
commute, il ne s'arme pas ; un avertissement quand le diagramme écrit une globale que la fenêtre règle ; sans IHM, le code
généré ne change pas. `docs/face-avant.md`, décisions 38 à 48.
Ce que ce lot laisse, s'il le demande : un bouton armé sur une globale (il faudrait dire quel VI le désarme) ; une globale
d'un type qui ne se montre pas encore ; dans le code écrit à la main, `+=`, `++` et les méthodes d'une globale liée, qui
demandent aujourd'hui une copie (`flg::x.get()`) ; plusieurs éléments pour une même globale sur une face-avant.

**Ce que les trois étapes laissent.** Un programme lancé que l'on verrait changer sans le recompiler (la vue est compilée
dedans ; « Aperçu » la joue sans compiler, mais devant un programme simulé) ; un aperçu qui jouerait aussi le diagramme et
ses boîtes de dialogue ; des vues au choix — le dernier sens de « plusieurs vues », qu'il jugera « à l'usage », les écrans
et les fenêtres étant faits — ; un élément sur quelques écrans d'une vue, et non sur un seul ou sur tous ; une vue pour un
VI exécuté seul ; d'autres jeux de couleurs ou un éditeur de thème, qu'il n'a pas retenus sur sa carte du 27 décembre ; « Créer une
variable »
pour une entrée, une sortie ou une variable globale (elle crée une variable locale) ; « Importer une image… », qui passe
par la boîte du navigateur web et non par le navigateur de fichiers de Filaire, arrivé dans `main` pendant la deuxième
étape (`browse`, `web/js/workspace.js`). Réglés par la troisième étape : les fichiers de la vue écrits dans l'éditeur (des
sous-onglets de l'onglet « Vue web ») ; le canevas, qui montre le thème de la vue et non celui de l'éditeur.

**Ce que la fenêtre de bureau laisse.** MSVC (une seconde SDL3 à livrer, et un plan de compilation pour `cl`) ; l'icône
dans le fichier de l'exécutable (`windres`) ; une fenêtre sans barre de titre, sa position à l'écran, ses tailles
limites ; le menu d'un graphe ; SDL3 livrée compilée pour Linux et pour un MinGW sur ARM64. Et ce qu'il a demandé le
28 décembre à 20 h 26 pour toutes les IHM — « l'idéal serait que tous cela soit sur les differents types d'IHM » — : ce
que d'autres lots ajoutent au modèle est à dessiner dans cette fenêtre à mesure qu'il arrive (`docs/architecture.md`
§ 8, « Apprendre une forme à la fenêtre de bureau »). **Fait le 29 décembre : les huit formes du lot 5.1** — cadran,
réservoir, thermomètre, grand afficheur, bouton rotatif, interrupteurs à bascule et à levier, bouton lumineux — et les
réglages d'une barre et d'une glissière (debout, couleur, graduations, repère, zones). **Fait le même jour, en reprenant
`main` après la structure d'événements : le raccord des événements du diagramme** (lot 4.1) — ce qu'on règle dans la
fenêtre, et sa fermeture, arrivent aux structures qui les attendent ; **et le raccord du nœud « Propriétés »**
(lot 4.2) — un réglage que le diagramme écrit à un élément s'y voit. **Fait le même jour, à la suite des lots 5.3 à
5.5 : l'état et l'apparence d'un élément** — grisé, invisible, police, taille, gras, italique, couleurs, fond, bordure,
arrondi — (décisions 211 à 219, 300, 301 et 304), **puis les panneaux, les onglets et la barre de menus** (décisions 305
à 313), **puis le tableur et l'arbre** (lot 5.6 ; décisions 314 à 319). Les VI de rappel (lot 4.3) y sont appelés comme
depuis la page ; il y reste les événements d'un élément. Une forme que le designer apprendrait avant elle y est montrée
par celle que la table des éléments nomme pour la remplacer, et l'outil le dit.

**Où.** Le serveur du programme sert des fichiers (`fl_ihm_page.cpp`, `serveAsset`) et un état (`/state`, `/set`) : aucune
des deux étapes n'y a rien changé. `src/view.cpp` lit la vue, la vérifie et écrit ses fichiers dans le programme ;
`web/js/filaire.js` est ce que la page appelle ; `web/js/viewsheet.js` dessine les éléments d'une vue, pour l'éditeur
(`web/js/designer.js`) comme pour le programme (`web/vue.html`, `web/js/vue.js`). L'éditeur de code de la 0.31
(`web/js/editor.js`) écrit le CSS, le JavaScript et le HTML d'une vue (`web/js/weblang.js`). Pour l'aperçu, `src/server.cpp`
sert à une autre adresse de la boucle locale ce que le programme servirait (`viewAssets`, `src/view.cpp`), et `web/js/preview.js` et
`web/js/simulation.js` tiennent la place du programme. Les écrans ne changent rien au serveur du programme : c'est la
page qui en montre un à la fois (`web/js/vue.js`), et la variable de l'écran montré est une variable liée comme une autre.

**À lui demander.** Pour les écrans d'une vue, faits le 27 décembre : ce qu'il en dit « à l'usage », et s'il veut
ensuite des vues au choix ; si les règles prises sans lui lui conviennent
(`docs/face-avant.md`, « Ouvert »). Pour les variables globales, faites
le 27 décembre : si les deux règles prises sans lui lui conviennent — une globale montrée ne se supprime pas, le diagramme
qui écrit une globale que la fenêtre règle est averti et non refusé. Pour la fenêtre de bureau, faite le 28 décembre :
ce qu'elle donne sur ses deux PC, avec son MinGW — ses cadrans du 29 compris : le bouton rotatif à la souris, les grands
nombres en gras, la fenêtre tirée pendant que le programme tourne —, les polices de Windows qu'un élément nomme, les
menus et les onglets, au doigt s'il a un écran tactile ; si les choix annoncés sans réponse lui conviennent — la police
du poste, MinGW seulement, ce qui reste propre à la fenêtre du navigateur, le dossier `tiers/` — ; s'il veut MSVC,
l'icône dans l'exécutable, une fenêtre sans barre de titre.

### Lot 7 — le build avancé

Voir « Notes de conception : build avancé et bibliothèques », `docs/architecture.md` § 12.
- **Les options d'un projet, et le programme cible d'une DLL : faits le 30 décembre, pull request 35, sans numéro de version
  encore** (`docs/options-projet.md`), sur sa demande du jour et le modèle de son application CPM : ce qui est produit, les
  options du compilateur et de l'éditeur de liens pour les deux modes, les bibliothèques et leurs dossiers, des étapes avant et
  après, l'icône et la version, ce qu'« Exécuter » lance. Restent, si l'usage les demande : des projets à compiler d'abord, un
  programme cible pris dans un autre projet, une console à part, l'export des options, des configurations nommées.
- **32 ou 64 bits, au choix du projet : fait le 31 décembre**, sur sa réponse du jour (`docs/options-projet.md`) : une option du
  projet, et un second compilateur que Filaire trouve sur le poste. Restent, si l'usage les demande : les deux d'une seule
  commande ; la fenêtre de bureau d'une vue en 32 bits, qui veut une seconde SDL3 dans `tiers/`.
- La sortie : exécutable, DLL (les VI marqués, exportés en C, avec leur en-tête), bibliothèque statique.
  **Fait le 26 décembre, sur une branche, sans numéro de version encore** (`src/library.cpp`, `resources/fl_export.h`,
  l'exemple `DemoBibliotheque`). S'exportent : les nombres, les booléens, les énumérations, les chaînes, les tableaux à une
  dimension de nombres ou de booléens. Restent : les clusters (en `struct` du C), les tableaux de chaînes, les matrices ;
  un rappel (callback) ; un numéro de version dans la DLL. À lui demander : s'il veut les clusters d'abord.
- La liaison à une `.lib` ou à une DLL à l'édition de liens (par là passeront OpenCV et les pilotes d'instruments).
- MSVC : jamais essayé ; `build_msvc.bat` et le C++ généré sont à compiler avec lui. Les lignes de commande d'une DLL
  (`cl /LD`, `/IMPLIB`) et d'une bibliothèque statique (`cl /c /MD`, puis `lib`) sont écrites, et jamais exécutées.

### Lot 8 — le code textuel

Voir « Notes de conception : code textuel », même endroit. L'utilisateur l'a dit dès le début :
la vue graphique doit pouvoir servir d'aide au codage textuel.
- **Fait** (26 décembre, après la 0.62.0) : des fichiers `.c`, `.cpp` et `.h` libres dans le dossier `code/`, ouverts dans des
  onglets, compilés avec le projet ; ils appellent les VI, et chaque fonction déclarée dans un en-tête est un bloc
  (`src/codefiles.cpp`, `web/js/filepage.js`, exemple `DemoFichiers`).
- **Fait** (30 décembre, après la 0.62.0), à sa demande de 17 h 04 et sur sa carte de 17 h 26 (`docs/code-textuel.md`) : un
  projet sans diagramme, dont le point d'entrée est un `main` écrit à la main ; les sous-dossiers de `code/` ; un éditeur de
  code complet pour ces fichiers ; de son extension VS Code « CPM », l'explorateur de bibliothèques et les aides à l'écriture.
- **Fait** (31 décembre, après la 0.62.0), à sa demande de 15 h 44 (`docs/code-textuel.md`) : une IHM dans un projet textuel, dessinée
  dans le designer, et `ui.h`, l'en-tête que l'outil en écrit — constantes, prototypes, fonctions —, à la manière de LabWindows/CVI.
- **Fait** (31 décembre, après la 0.62.0), la seconde moitié de sa demande de 15 h 58, « uniformiser le tous en anglais » : les noms
  anglais dans les scripts d'une IHM (`filaire.get` à côté de `filaire.lire`), les noms français y restant valables ; puis dans le
  C++ écrit depuis un diagramme (`pending_n1`, `fl_callbacks.cpp`), et `$HERE` à côté de `$ICI` dans un bloc écrit à la main.
- Reste, si l'usage le demande :
  - pour une IHM en code, ce que CVI permet encore : refuser la fermeture, griser un article de menu, changer les choix d'une liste
    pendant que le programme tourne, dessiner trait par trait ;
  - la suite des blocs d'un en-tête : les `struct` et `enum` de l'utilisateur (comme ceux des DLL), les pointeurs, les
    surcharges ; les fichiers du dossier `blocs/` ouverts eux aussi dans des onglets ;
  - le pas à pas et les points d'arrêt dans un fichier : la marge sait porter une marque par ligne et dire celle qu'on clique
    (`onMark`, `web/js/codeview.js`) ; il manque un débogueur derrière — `gdb`, qui vient avec MinGW-w64, est le candidat ;
  - mettre en forme un fichier entier ; les fautes pendant la frappe, par le compilateur (`-fsyntax-only`) ;
  - de CPM : les deux concepteurs (tables de vérité et machines à états ; filtres numériques) et les modules, qu'il a laissés de
    côté ; les fiches de SDL, d'OpenCV et de Windows, qui n'étaient pas dans son zip.
- À lui demander : si les textes des fiches, en anglais, doivent passer en français.

### Lot 9 — le confort de l'éditeur

L'alignement ; les blocs favoris du menu de pose ; l'apparence des blocs VI (couleur, titre, dessin, forme) ;
un bloc inséré sur un fil ; une entrée ajoutée au milieu d'un bloc ; les comparateurs annotés.
Fait en 0.62 : la liste de complétion d'un champ de code suit le champ quand il défile (elle se fermait, et ne tenait
pas sur une ligne plus longue que le champ). Fait après la 0.62, à sa demande du 26 décembre : le navigateur de fichiers
(importer un projet, ouvrir ou créer un workspace, choisir le chemin qu'attend l'entrée d'un bloc). Il en reste, s'il le
demande : un panneau des fichiers du projet, le petit dossier d'une variable globale, la boîte de Windows. À regarder au passage : l'aide de signature, qui ne se replace pas
quand le champ défile sans qu'on tape (`web/js/editor.js`, `onScroll`).

**Fait le 30 décembre, pull request 34, sans numéro de version encore** — à sa demande du jour, « du debug à la façon de
labview » (`docs/debogage.md`) : les points d'arrêt sur un bloc, une structure, un fil ; le pas à pas ; les sondes ; la
valeur d'un fil sous la souris ; une DLL suivie dans son programme cible. **Annoncé comme second lot, pas commencé** : la
« lampe » (chaque bloc s'allume, chaque valeur se voit passer, au ralenti), les points d'arrêt à condition, l'historique
d'une sonde, la pause sur une erreur. **À lui demander** : le pas à pas dans du C++ écrit à la main — un nœud de code, un
projet textuel — demande gdb, à trouver ou à installer sur son poste.

**Fait le 30 décembre, sur une branche, sans numéro de version encore** — à sa demande du jour (`docs/interface.md`) : les
colonnes et leurs volets qui se replient, la même palette d'éléments à gauche sur la face-avant et dans la vue web, les
barres en groupes, les fiches d'une ligne par réglage, un « ? » à la place des explications, des tableaux qui tiennent dans
leur page. Il en reste, dans le même esprit : les listes « Oui / Non », à mettre en cases à cocher.

**Fait le 26 décembre, sur une branche, sans numéro de version encore** — à sa demande du jour (`docs/interface.md`) : le
thème sombre, la barre de menus, la barre d'outils à pictogrammes, la barre d'état, les panneaux qui se replient, la fenêtre
« Paramètres ». **Décidé le 26 décembre, par carte** : cette direction, « Continuer ainsi », contre des pictogrammes avec
leur nom ou la barre d'avant. Ce qui reste de ce côté : regarder le thème sombre sous son Windows, dans la fenêtre d'Edge.
L'éditeur visuel de la vue web, mené sur une autre branche, a pris les deux palettes et sa place dans le menu « Édition »
en reprenant `main`, dans la nuit du 26 au 27 décembre (le navigateur de fichiers, fusionné le même soir, les prenait
déjà). À lui demander avant de l'entreprendre, car rien de cela n'est demandé : un thème pour la fenêtre des
programmes à IHM, qui reste claire ; des raccourcis à redéfinir ; l'échelle de l'interface.

### Lot 10 — les restes

Les ensembles (des clés sans valeur) ; la condition sur des intervalles ; la valeur de retour d'un VI
(proposée, à confirmer : « Notes de conception pour la valeur de retour d'un VI ») ; le signal en type de base
s'il le demande (conseillé le 25 décembre : le laisser en cluster ; sa réaction n'est pas connue) ;
la face-avant vue depuis un autre poste du réseau ; un VI générique ou une méthode de classe exécutés seuls ;
une réserve de fils pour le serveur de la face-avant, qui en crée un par requête (`docs/architecture.md` § 8).

## Ce qui n'entre pas dans la feuille de route sans lui

`Boite_a_idee.txt`, à la racine de son dossier, est son carnet d'idées : on ne le modifie pas, et rien n'en passe
dans cette feuille de route qu'il n'ait demandé. Les limites de chaque version (`README.md`, « Limites ») ne sont pas
des promesses : elles disent ce qui manque, pas ce qui sera fait.
