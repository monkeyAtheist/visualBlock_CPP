# Filaire — l'interface de l'éditeur : ce qui a été demandé, ce qui est décidé, ce qui est fait

Tenu depuis le 26 décembre 2026, quand l'utilisateur a demandé un thème sombre, un menu de paramètres et une interface
« plus proche d'un vrai programme professionnel ».
Ce document dit ce qu'il a demandé, avec ses mots, ce qui lui a été montré, ce qu'il a choisi, ce qui est fait et ce
qui reste à voir avec lui. Comment c'est fait : `docs/architecture.md` § 9, « Thème, barres et paramètres ». La suite :
`docs/feuille-de-route.md`, lot 9.

## Où on en est

| Lot | Version | Livré |
| --- | --- | --- |
| Thème sombre, barre de menus, barre d'outils à pictogrammes, barre d'état, panneaux repliables, fenêtre « Paramètres » | après la 0.62.0, sans numéro encore | 26 décembre, sur une branche |
| Le premier clic après une saisie, qui se perdait | après la 0.62.0, sans numéro encore | 30 décembre |
| Une même disposition sur chaque page : volets repliables, boîte à outils, barres en groupes, fiches d'une ligne par réglage, « ? » à la place des textes | après la 0.62.0, sans numéro encore | 30 décembre |

## Ce qu'il a écrit

**26 décembre, 17 h 44** (temps universel) — un message du chat de son projet Claude. Il répond d'abord aux trois
questions de la vue web (`docs/face-avant.md`), puis demande autre chose. Le message entier :

> Parfait ça marche. 1) pour commencer c'est suffisent mais il pourrais être intéressant d'en avoir plusieurs ( à étudier).
> 2) Oui cela me convient. 3) Je penses que ça pourrait être interessant de pouvoir lié des variables globales (il faudrait
> étudier les conséquences, avantages, incovénients / risque, plus value etc...). il serait bien également d'améliorer
> l'interface de l'application (prévoir un dark mode, un menu de paramètres, une interface plus érgonomique, plus proche
> d'un vrai programme professionnel, il faudrait rajouter un vrai file browser pour les projets (importer, créer etc...)
> car actuellement le système me semble un peu archaique. Il faudrait également que lorsque l'on place un bloc comme lire
> un fichier texte et que l'on place une variable il faudrait un petit logo sur le coté droit pour pouvoir ouvrir un file
> browser pour sélectionner un fichier et il faudrait faire ça pour tous les blocs qui serait concerner par ce genre
> d'amélioration.

Trois chantiers en sortent, menés à part, chacun sur sa branche :

- les points 1 à 3 : la vue web et son éditeur visuel (`docs/face-avant.md`) ;
- « un vrai file browser pour les projets », et le « petit logo » qui ouvre un sélecteur de fichier à côté d'un bloc :
  le navigateur de fichiers — **pas dans ce document** ;
- « prévoir un dark mode, un menu de paramètres, une interface plus érgonomique, plus proche d'un vrai programme
  professionnel » : ce document.

Lu ainsi :

| Ses mots | Ce qui est fait |
| --- | --- |
| « un dark mode » | un thème sombre, au choix : clair, sombre, ou comme le système |
| « un menu de paramètres » | une fenêtre « Paramètres » (Ctrl+,) : apparence, éditeur, compilation, à propos |
| « une interface plus érgonomique, plus proche d'un vrai programme professionnel » | une barre de menus, une barre d'outils à pictogrammes, une barre d'état, des panneaux qui se replient |

La troisième ligne est une lecture, non une demande précise : « plus ergonomique » laisse de la place à son goût.
C'est pourquoi la direction lui a été montrée avant d'être finie.

**30 décembre, 17 h 04** (temps universel) — un long message du chat de son projet Claude, avec huit captures de son
éditeur et son application CPM en modèle. Il y demande aussi le débogage, l'éditeur textuel, des options de projet,
plusieurs fenêtres à la façon de CVI et des éléments d'IHM de plus, menés à part. Ce qui touche à ce document :

> Il faudrait également améliorer l'ergonomie de notre app, rendre l'interface plus proche d'un logiciel professionnel,
> pouvoir par exemple replier les bandeau à gauche et à droite (workspace / blocs / description VI). Améliorer par
> exemple le design des face-avant car contrairement à la vue web on a pas de bandeau à gauche pour déposer des items
> (il faudrait uniformiser les vues de design dans la mesure du possible). […] Il faudrait également améliorer les
> bandeau des paramètres et autres similaires car ils sont actuellement assez brouillon, enfaite beaucoup d'elements de
> l'interface font assez amateurs et penser sur le tas, par exemple les boutons qui n'on pas forcément de lien entre eux
> qui flotte dans le bandeau d'une fenetre comme la vue web par exemple avec Dessein - Style - Script Apercu -
> Enregistrer - Poser les E/S etc... On a également encore beaucoup d'endroit charger en texte ou l'on pourrait
> fortement simplifier avec quelques mots clés si nécéssaire et rajouter un "?" d'aide.

Lu ainsi :

| Ses mots | Ce qui est fait |
| --- | --- |
| « replier les bandeau à gauche et à droite » | un chevron à la tête de chaque volet ; une bande étroite reste au bord, et le rouvre |
| « on a pas de bandeau à gauche pour déposer des items » | la palette d'éléments de la vue web, au même endroit, sur la face-avant |
| « uniformiser les vues de design » | mêmes familles, mêmes noms, mêmes gestes, même barre, mêmes fiches |
| « les bandeau des paramètres […] assez brouillon » | une ligne par réglage, des sections qui se replient, des noms courts |
| « les boutons […] qui flotte dans le bandeau » | une barre d'une ligne, en groupes séparés d'un trait, dans le même ordre partout |
| « charger en texte […] quelques mots clés […] un "?" d'aide » | plus une phrase d'explication à l'écran : elle est derrière un « ? » |

## Ce qui lui a été montré, et ce qu'il a choisi

Le 26 décembre à 18 h 16 (temps universel), cinq captures de l'éditeur qui tourne — celui d'aujourd'hui, la proposition
en clair, en sombre, la fenêtre des paramètres, un menu déroulé — et une carte.

La question : « Choisir la direction de la nouvelle interface, d'après les captures jointes ». Ses trois choix :

- « Continuer ainsi » (recommandé) : « Je termine sur cette base : barre de menus, barre d'outils à pictogrammes, barre
  d'état, thème sombre, fenêtre de paramètres. »
- « Pictogrammes avec leur texte » : « Même disposition, mais chaque bouton de la barre d'outils garde son nom à côté du
  pictogramme. »
- « Garder la barre d'aujourd'hui » : « Seuls le thème sombre et la fenêtre de paramètres s'ajoutent ; la barre d'outils
  reste comme aujourd'hui. »

**À 18 h 59, il a choisi : « Continuer ainsi ».** C'est ce que fait la branche. Il a choisi sur des captures prises
ici, sous Linux, dans Chromium : il n'avait pas l'éditeur sous les yeux, et pas sous son Windows. Les deux autres choix
restent faisables sans rien défaire s'il change d'avis à l'usage : les noms des boutons sont dans la page (`aria-label`),
et la barre de menus comme la barre d'état sont des modules à part.

## Ce qui est fait

- **Le thème** : clair, sombre, ou comme le système. Le thème clair garde ses couleurs d'avant, à la valeur près. Tout
  suit en sombre : le diagramme et ses fils, la face-avant et ses graphes, les pages (types, variables globales, macros,
  fichiers de code), l'aide, les instruments, les boîtes, le menu de pose.
- **La barre de menus** : Fichier, Édition, Affichage, Projet, Exécution, Outils, Aide. Elle n'invente aucune commande :
  ce sont celles de la barre d'outils, des menus de l'arborescence et du clavier, rangées, chacune avec son raccourci.
  « Enregistrer », « Annuler » et « Rétablir » y suivent leur bouton de la barre d'outils : ce que la barre sait faire dans
  un onglet, le menu le fait aussi (c'est ce qui l'a branché, sans retouche, sur l'onglet de la vue dessinée ; « Édition »
  y agit depuis sur les éléments de la vue, et y range les commandes de la barre de l'onglet : plus bas, « Ouvert »).
- **La barre d'outils** : les commandes de tous les instants, en pictogrammes dessinés pour Filaire ; leur nom se lit
  au survol. La flèche « Exécuter » garde son nom, la liste des projets et celle des compilateurs aussi.
- **La barre d'état**, en bas : le workspace, le projet actif et ce que l'analyse en dit (« exécutable », « 2 erreurs »),
  le dernier message, le compilateur et son mode, les panneaux affichés, le thème, la version. Chaque élément se clique.
- **Les panneaux** — projets et blocs, propriétés, console — se replient ; la feuille prend la place.
- **La fenêtre « Paramètres »** réunit des réglages qui existent aussi là où l'on s'en sert. Un réglage s'applique dès
  qu'on le change, et dit où il est retenu : « pour vous », « pour ce workspace », « sur ce poste ».
- **Les préférences le suivent** d'un workspace à l'autre : le thème, la police de l'interface et la grille sont dans son
  fichier de réglages (`%APPDATA%\Filaire\filaire.json`), à côté du dernier workspace ouvert.
- Deux raccourcis : **Ctrl+,** pour les paramètres, **F1** pour l'aide. Un sujet d'aide : « Fenêtre, thème et paramètres ».
- **Les captures du mode d'emploi** : les quarante de la 0.62 montraient la barre d'outils d'avant. Elles ont été refaites
  le soir même, après son choix, dans une fenêtre plus haute de ce que prennent les deux barres : leurs cadrages sont
  gardés (`tests/apercu.py`). Deux s'y ajoutent : `docs/interface.png`, l'éditeur en sombre et un menu déroulé, et
  `docs/parametres.png`. Les trois du navigateur de fichiers, fusionné dans `main` le même soir et repris par la branche,
  ont été refaites de même ; ses écrans, regardés en sombre, n'ont demandé aucune retouche.
  Les quarante ont été comparées aux anciennes point par point, sous les nouvelles barres : vingt-cinq en diffèrent par moins
  de 0,25 % de leurs points (une durée de compilation, une ligne de l'arbre des projets) ; les quinze autres ont été regardées
  une à une, l'ancienne à côté (des mesures qui vivent, un exemple de plus dans l'arbre, une fiche qui a gagné une ligne).
  Une était à refaire, `generique.png` : son cartouche était resté sur un coin du diagramme. Le script le cachait par son
  attribut `hidden`, que le diagramme remet à chaque redessin ; il le retire depuis par une règle de style (`sans_cartouche`),
  et ses huit captures sans cartouche ont été rejouées : six au point près, une à sa durée de compilation près, et celle-là.
- **Le premier clic après une saisie** (30 décembre) fait son travail. Un défaut qu'il n'avait pas signalé, trouvé en
  essayant autre chose. Un texte tapé dans une fiche ou sur une page se valide quand la souris appuie ailleurs ; les
  panneaux se redessinaient aussitôt, le bouton qu'elle tenait n'y était plus quand elle relâchait, et il fallait cliquer
  une seconde fois. Une liste qu'on ouvrait ainsi se refermait. Mesuré ici, dans Chromium, un clic d'un dixième de
  seconde : il se perdait dans la fiche, dans l'arborescence, sur les onglets, dans les pages du projet, dans les barres
  du designer et de la face-avant — « Enregistrer », juste après un texte, compris —, et sur la flèche d'« Exécuter ».
  Un panneau attend maintenant, pour se redessiner, que la souris ait lâché ce qu'elle y tient ; les autres n'attendent
  pas. Rien ne change au clavier.
- **Une même disposition sur chaque page** (30 décembre). Ce qui se pose est à gauche, ce qui se règle à droite, et une
  barre d'une ligne surmonte la page. Le détail : `docs/architecture.md` § 9, « Volets, barres et fiches ».
  - *Les volets.* Un chevron replie une colonne ; il en reste une bande de 26 pixels, où le nom de ses volets la rouvre.
    Les deux volets de gauche se replient aussi l'un sans l'autre, sous leur titre. La largeur d'une colonne se tire. Tout
    est retenu d'une séance à l'autre.
  - *La boîte à outils* suit la page : les blocs, ou les éléments d'une IHM. Sur une face-avant, une forme qu'on y prend
    arrive avec la variable qu'elle montre ; un seul Ctrl+Z retire le tout.
  - *Les barres.* « Enregistrer » a quitté celle de la vue web : la barre d'outils l'a déjà. « Poser les E/S » et
    « Créer une variable » sont dans la palette, à côté du titre « Variables du VI », puisqu'elles posent.
  - *Les fiches.* Les phrases d'explication ont quitté l'écran pour l'infobulle et la bulle d'un « ? ». Plus de vingt
    réglages ont un nom plus court (« Contenu de la fenêtre » : « Contenu » ; « À la fermeture de la fenêtre » : « À la fermeture » ;
    « D'où elles viennent » : « Origine »), et « D'office » dit partout ce qu'on a sans rien choisir. Un réglage a son nom à
    gauche ; une liste aux choix longs (« Armement au relâchement ») prend toute la largeur, son nom au-dessus. La colonne
    de droite a dix pixels de plus. Chaque fiche des exemples a été mesurée : rien n'y est écrasé, rien n'en dépasse.
  - *Les pages du projet.* Le tableau d'une classe et celui des macros étaient plus larges que leur page dans une fenêtre
    de 1440 pixels : les boutons de chaque ligne se cachaient à droite. Ils se plient maintenant, une entrée sur deux
    lignes. Les phrases de la page d'une bibliothèque sont passées derrière un « ? ».
  - *Les fenêtres posées par-dessus.* « Paramètres » a une ligne par réglage : ce qu'il fait est derrière son « ? ».
    « Instruments » : les huit boutons d'un profil, sur deux rangées, sont devenus une barre en groupes, et les réglages
    de la console tiennent sur trois lignes au lieu de cinq. « Ajouter un exemple » écrivait cinquante-sept descriptions
    l'une sous l'autre : les noms sont à gauche, avec une recherche, et la description de celui qu'on choisit à droite.
  - *L'onglet « Vue web »* : au-dessus d'une feuille de style ou d'un script, la phrase d'explication est derrière un « ? » ;
    il ne reste que ce qui compte tout de suite (« Pas encore créé », « Sans effet dans une fenêtre de bureau »). De même
    pour l'aperçu et pour une page écrite à la main.
  - *Les barres de défilement* de l'éditeur sont fines et de la couleur du thème ; ce que montre un programme garde celles
    de Windows. Les essais, eux, se jouent sans barres : les fiches et les pages y sont mesurées avec la place qu'elles
    prennent.
  - *Un défaut trouvé en chemin* : une forme posée d'un clic de la palette ne répondait plus aux flèches ni à Suppr, la
    palette ayant quitté la page pour la colonne de gauche. Corrigé avant d'être livré, avec son essai.
  - *Relue sur les captures du mode d'emploi* (31 décembre), refaites en une fois quand les autres lots du même jour ont été
    réunis. Dans l'arborescence, « + VI » et « ⋯ » viennent au survol d'une ligne, ou quand le clavier y arrive : ils
    coupaient le nom de bien des projets, et plus aucun ne l'est dans les 59 exemples. La borne d'une structure se lit par son
    nom et son type, comme celle d'un bloc ; la phrase qui en tenait lieu est derrière un « ? ». L'action mécanique d'un
    bouton n'écrit plus sous elle ce qu'elle fait : son « ? » le dit. Les champs d'un cluster et les variables globales se
    plient à leur tour dans une page étroite. Un deux-points, un point-virgule, un guillemet fermant ne commencent plus une
    ligne, dans l'aide comme dans les fiches. La page d'une bibliothèque a sa fiche, à droite, comme les autres pages.
    Dans la barre d'outils, le nom du projet n'est plus coupé quand la place y est, et la barre ne passe plus sur deux lignes
    à certaines largeurs de fenêtre : ses listes se resserrent d'elles-mêmes.
  - *Sur les diagrammes* (31 décembre) : les tunnels, les registres à décalage et le sélecteur d'une condition ont la couleur
    de leur fil, y compris pour une énumération, un cluster, un objet ou un U8, qui les laissaient en noir. Vingt-deux exemples
    ont été rangés : plus rien n'y est posé sur autre chose, ne dépasse de son cadre, ni n'est barré par un fil.
- **Ce que cela coûte** : la barre de menus et la barre d'état prennent 48 pixels de haut à la feuille — elle en avait 588
  dans une fenêtre de 1440 × 900. « La feuille seule », au menu « Affichage », replie les trois panneaux d'un coup.

## Ce qui a été choisi sans lui, et qu'il peut défaire

- **La fenêtre d'un programme à IHM reste claire.** Le thème est celui de l'éditeur, pas celui des programmes qu'il
  compile : un programme livré à quelqu'un d'autre ne doit pas changer d'allure selon le réglage de son auteur. Dans
  l'éditeur, la face-avant suit le thème de l'éditeur. Un thème pour la fenêtre du programme serait un réglage de son
  IHM, à lui demander. *Depuis le 27 décembre, une vue web a ce réglage (« Thème », dans sa fiche : `docs/face-avant.md`,
  décisions 52 à 55) ; la fenêtre d'une face-avant reste claire.*
- **L'image exportée d'un graphe reste sur fond blanc**, quel que soit le thème : elle part dans un rapport.
- **Les préférences sont par personne, les réglages de compilation par workspace** (le compilateur, le débogage, le
  dessin des blocs booléens n'ont pas bougé de place).
- **La console reste ouverte au lancement**, et les colonnes aussi : rien n'est replié tant qu'il ne l'a pas demandé.
- **Une forme posée sur une face-avant crée une variable locale**, jamais une entrée ni une sortie : la signature d'un VI
  se change sur son diagramme, où l'on voit ses appelants. Sur une vue web, une forme arrive sans variable, comme avant.
- **Les noms courts ne sont que dans les fiches** : le nœud « Propriétés » garde les siens (« Couleur des lettres »), que des
  diagrammes montrent déjà ; l'explication d'un réglage commence par ce nom-là.
- **Une section repliée l'est pour tous les éléments** qui l'ont : replier « Apparence » une fois suffit.
- **Pas de raccourcis nouveaux** au-delà de Ctrl+, et de F1 : ni Alt+lettre pour ouvrir un menu, ni raccourcis à
  redéfinir. Pas de réglage de la taille de l'interface.
- **Sous 780 pixels de large, le compilateur et la case « Débogage » quittent la barre d'outils** : ils restent dans le
  menu « Exécution » et dans la barre d'état. La barre tient ainsi sur une ligne, et la feuille garde sa hauteur.

## Ouvert

- **La disposition du 30 décembre**, à lui montrer sous son Windows et dans Edge : elle n'a été vue que dans Chromium, ici.
  Ce qui viendrait ensuite, s'il le veut : des cases à cocher à la place des listes « Oui / Non » ; des groupes de couleur
  plutôt que des listes.
- **Ce qu'il en voit sous Windows** : rien n'y a été essayé, ni dans la fenêtre d'Edge qui est celle de `filaire.exe`.
  À regarder en premier : la police technique (Bahnschrift) sur fond sombre, et « Comme le système ».
- **Un thème pour la fenêtre des programmes**, s'il le souhaite : voir plus haut. Fait pour une vue web le 27 décembre,
  et choisi par lui le même jour (carte, 18 h 03 : « Clair, sombre ou comme le système ») ; pas pour la face-avant du VI
  principal.
- **La rencontre avec l'éditeur visuel de la vue web** (la PR 6, ouverte le même soir sur les mêmes fichiers ; celle des deux
  qui serait fusionnée en second reprenait `main`). Les deux branches avaient été réunies à part le 26 décembre (celle-ci et
  `fc561be`), compilées et jouées : six conflits où les deux côtés se gardent (`web/js/main.js`, `tests/apercu.py`,
  `CLAUDE.md`, `docs/architecture.md`, `docs/etat.md`), `src/embedded_assets.cpp` à régénérer ; le menu enregistre, annule
  et rétablit dans l'onglet « Vue web » sans retouche, puisqu'il suit la barre d'outils.
  **Faite dans la nuit du 26 au 27 décembre** : cette branche-ci est entrée dans `main` la première (23 h 40, temps
  universel), et la PR 6 a repris `main`. Dans `web/vue.css`, sept règles écrivaient une couleur — dont les trois fonds
  blancs de `.vd-var`, `.vd-sym` et `.vd-hand`, sans lesquels les symboles de sa palette ne se lisent pas en sombre : toutes
  prennent une variable, et `tests/test_vue_dessinee.py` y tient la feuille, que `test_ui_interface.py` ne lit pas. Le menu
  « Édition » agit sur les éléments de la vue par les gestes de son clavier (`designerEdit`, `designer.js`), et les
  commandes de la barre de l'onglet — « Mettre devant », « Mettre derrière », « Aligner », « Poser les entrées et les
  sorties » — y ont leur entrée, sur cet onglet seulement. Les pages des essais de la vue prennent `FENETRE`, et sa capture
  est refaite avec `taille`. Ce qui a été rejoué : `docs/etat.md`.
- **Le canevas de la vue web en thème sombre.** L'onglet « Vue web » suit le thème de l'éditeur, comme la face-avant, et
  la fenêtre du programme reste claire : en sombre, le canevas montre les éléments à leur place et à leur taille, pas dans
  les couleurs que la fenêtre aura. Un canevas toujours clair demanderait aux graphes de lire leurs couleurs là où ils
  sont dessinés, et non dans le thème de la page (`graph.js`). À lui montrer (`docs/face-avant.md`, « Ouvert »).
  **Réglé le 27 décembre, avec la troisième étape de la vue web** : le canevas montre le thème de la vue, clair ou
  sombre, quel que soit celui de l'éditeur, et les graphes lisent leurs couleurs là où ils sont dessinés.
- **Ce que la fin de la troisième étape de la vue web met aux menus** (27 décembre), toujours sur son onglet seulement :
  à « Édition », « Répartir », « Ordre de tabulation », « Créer une variable… » et « Reprendre la page à la main… » ; à
  « Affichage », le sous-onglet « Aperçu » avec les autres ; à « Exécution », « Aperçu de la vue web, sans compiler ».
  Dans la fenêtre d'aide, une ligne met en chasse fixe ce qui est entre accents graves, comme le faisait déjà un
  paragraphe : vingt-huit lignes, dans quatre sujets, montraient l'accent lui-même.
- **Ce que « ranger les éléments » met aux menus** (nuit du 28 au 29 décembre ; le deuxième lot de sa demande du
  28 décembre : `docs/face-avant.md`, décisions 137 à 146). À « Édition », sur l'onglet « Vue web » : « Même taille »,
  après « Aligner » et « Répartir », et « Aligner » s'y ouvre dès qu'un élément est choisi — seul, il se centre dans la
  fenêtre. Et, pour la première fois, le menu agit sur la face-avant d'un VI qu'on dispose (« Modifier ») : « Tout
  sélectionner » et « Supprimer la sélection », que ses touches faisaient déjà, et « Aligner », « Répartir », « Même
  taille », au bas du menu (`faceEdit`, `face.js`). Un sous-menu est grisé quand aucune de ses lignes n'aurait rien à
  faire. Pas de raccourci au clavier pour ranger. Choisi sans lui.
