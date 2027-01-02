# Filaire — la face-avant : ce qui a été demandé, ce qui est décidé, le découpage

Tenu depuis le 23 décembre 2026, quand la face-avant a commencé ; à jour de la 0.62.0 (26 décembre), des deux premières
étapes de la vue web, faites le même jour et toutes deux dans `main`, des variables globales sur une IHM (27 décembre,
dans `main`), de la troisième étape de la vue web, en deux parties (27 décembre, dans `main` le soir même), des écrans
d'une vue web (27 décembre au soir, dans `main` vers 22 h 05, temps universel), des trois premiers lots des éléments de
plus pour une IHM — cadrans, barres, interrupteurs (28 décembre, dans `main` à 23 h 11, temps universel) ; ranger les
éléments (nuit du 28 au 29 décembre, dans `main` le 29 à 11 h 05) ; leur apparence et leur état (29 décembre) — ; du
quatrième : un panneau, des onglets, dans une vue web puis sur la face-avant d'un VI (29 décembre) ; du cinquième pour
la vue web : une barre de menus (29 décembre) — ces trois derniers sont dans `main` depuis le 29 à 14 h 49 —, puis pour
la face-avant d'un VI (29 décembre, dans `main` à 17 h 35) ; du sixième : un tableur et un arbre (29 décembre, dans
`main` à 19 h 08) ; et de la fenêtre de bureau d'une vue dessinée (28 décembre, dans `main` le 29 à 12 h 33).
Pour tout ce qui touche à la face-avant et à l'IHM des programmes, ce document dit ce que l'utilisateur a demandé,
avec ses mots, et ce qui a été convenu avec lui. La suite : `docs/feuille-de-route.md`, lots 2 à 6.
Depuis le 28 décembre, il dit aussi ce qu'il a demandé et choisi pour que le diagramme reçoive ce que l'utilisateur fait
dans une fenêtre : la structure d'événements, faite ce jour-là et dans `main` le 29 à 11 h 24 (temps universel), puis
les VI de rappel et les nœuds de propriétés et de méthodes, qui la suivent. Le nœud « Propriétés » est fait depuis
le 29 décembre, et dans `main` ce jour-là à 13 h 08 ; il l'a essayé aussitôt, et ses retours en ont changé l'aspect,
dans `main` à 15 h 58. Les VI de rappel sont faits depuis le même jour, et dans `main` à 20 h 52 ; les gestes sur un
élément — clic, double clic, touche, focus — les suivent, le soir même.
Le 30 décembre au soir, il a demandé une suite aux éléments d'une IHM, en cinq lots : le premier — la barre, le réservoir,
la vraie hauteur de chaque élément — est fait ce soir-là. Et plusieurs fenêtres dans une même IHM, à la façon des panels de
LabWindows/CVI : faites ce soir-là aussi.
Dans la nuit du 30 au 31 décembre, il a demandé des popups : des blocs qui informent, font cocher, choisir, écrire, et
attendent la réponse. Elles sont faites cette nuit-là.
Le 31 décembre au matin, il a demandé que la « vue web » s'appelle « IHM » : c'est son nom partout où l'on lit, « l'IHM du
projet » dans une phrase (décisions 640 à 642). Ce document dit encore « vue web » : le code aussi la nomme « vue ».
Le même jour à 18 h 10 (temps universel), il a choisi ce que sont ses éléments à lui, la fin de sa demande du 30 : le
premier des deux lots est fait le soir même (décisions 627 à 639).

## Où on en est

| Lot | Version | Livré |
| --- | --- | --- |
| La face-avant de chaque VI et le mode labo | 0.59.0 | 24 décembre, vers 9 h 47 |
| Les graphes | 0.60.0 | 24 décembre, vers 22 h 50 |
| Correctif : un VI s'exécute de nouveau depuis sa face-avant sous Windows | 0.60.1 | 25 décembre, vers 2 h 33 |
| L'IHM du programme construit, les boîtes de dialogue | 0.61.0 | 25 décembre, vers 17 h 15 |
| Les réglages de la fenêtre de l'IHM | 0.62.0 | 26 décembre, dans la matinée |
| La vue web, première étape : une page écrite à la main, liée aux variables | après la 0.62.0, sans numéro encore | 26 décembre, dans `main` vers 17 h 17 (temps universel) |
| La vue web, deuxième étape : l'éditeur visuel (« UI designer ») et la vue dessinée | après la 0.62.0, sans numéro encore | 26 décembre ; accordée à la nouvelle interface de l'éditeur dans la nuit du 26 au 27 ; dans `main` le 27 décembre vers 0 h 53 (temps universel) |
| Les variables globales du projet sur une IHM : la face-avant et la vue web | après la 0.62.0, sans numéro encore | 27 décembre ; dans `main` le même jour vers 10 h 02 (temps universel) |
| La vue web, troisième étape, première partie : ses textes écrits dans Filaire, son canevas habillé, le thème de sa fenêtre | après la 0.62.0, sans numéro encore | 27 décembre ; dans `main` le même jour vers 18 h 03 (temps universel) |
| La vue web, troisième étape, seconde partie : l'aperçu sans compiler, la page reprise à la main, créer une variable, répartir, l'ordre de tabulation | après la 0.62.0, sans numéro encore | 27 décembre, à la suite de la première ; dans `main` avec elle vers 18 h 03 (temps universel) |
| La vue web : plusieurs écrans dans une même fenêtre, la barre d'écrans et les boutons d'écran, la variable qui dit l'écran montré | après la 0.62.0, sans numéro encore | 27 décembre au soir ; dans `main` le même soir vers 22 h 05 (temps universel) |
| Des éléments de plus pour une IHM, premier lot : le cadran, le bouton rotatif, la barre graduée ou debout, le réservoir, le thermomètre, le grand afficheur, les interrupteurs à bascule et à levier, le bouton lumineux | après la 0.62.0, sans numéro encore | 28 décembre ; dans `main` le même soir à 23 h 11 (temps universel) |
| Des éléments de plus pour une IHM, deuxième lot : ranger — aligner sur six repères, répartir, donner la même taille, dans une vue web et sur la face-avant ; le cadre de sélection de la face-avant | après la 0.62.0, sans numéro encore | nuit du 28 au 29 décembre, dans `main` le 29 à 11 h 05 (temps universel) |
| La structure d'événements : le diagramme attend ce que l'utilisateur fait dans la fenêtre — la valeur d'une commande a changé, la fenêtre se ferme, le délai est écoulé | après la 0.62.0, sans numéro encore | 28 décembre, dans `main` le 29 à 11 h 24 (temps universel) |
| La fenêtre de bureau d'une vue dessinée : le programme la dessine lui-même (Dear ImGui sur SDL3), sans navigateur ; ses options — croix inactive, taille fixe, non déplaçable, premier plan — et son icône | après la 0.62.0, sans numéro encore | 28 décembre ; dans `main` le 29 à 12 h 33 (temps universel) |
| La fenêtre de bureau : les cadrans, les barres et les interrupteurs du 28 décembre, dessinés comme dans la page | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` à 12 h 33 |
| La fenêtre de bureau : ce qu'on y fait est un événement pour le diagramme, comme dans une page | après la 0.62.0, sans numéro encore | 29 décembre, en reprenant `main` après la structure d'événements ; dans `main` à 12 h 33 |
| La fenêtre de bureau : un réglage que le diagramme écrit (le nœud « Propriétés ») s'y voit, comme dans une page | après la 0.62.0, sans numéro encore | 29 décembre, en réunissant les deux lots ; dans `main` à 13 h 08 (temps universel) |
| Le nœud « Propriétés » : le diagramme lit et écrit, pendant que le programme tourne, les réglages de la fiche d'un élément — sur la face-avant et dans une vue web dessinée | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` à 13 h 08 (temps universel) |
| Des éléments de plus pour une IHM, troisième lot : leur état — grisé, invisible — et leur apparence — la police, la taille, la graisse, l'italique et la couleur des lettres, la couleur du libellé, le fond, la bordure —, dans une vue web et sur la face-avant, pour un élément ou pour plusieurs éléments choisis | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` à 14 h 49 (temps universel), avec les deux lots suivants |
| Des éléments de plus pour une IHM, quatrième lot, dans une vue web : un panneau et des onglets, où l'on pose d'autres éléments — ils s'y placent, s'y grisent et s'y cachent avec eux — ; la barre d'onglets en haut, en bas, sur un côté ou cachée ; la variable qui dit l'onglet montré | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` à 14 h 49, avec les lots 3 et 5 |
| Des éléments de plus pour une IHM, quatrième lot, sur la face-avant d'un VI : le même panneau et les mêmes onglets, ajoutés au clic droit sur la feuille ; un élément s'y dépose à la souris ; une variable que la face-avant montre dit l'onglet montré ; la fenêtre du programme les montre avec ce qu'ils contiennent. Le format 48 des VI | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` à 14 h 49, avec les lots 3 et 5 |
| Des éléments de plus pour une IHM, cinquième lot, dans une vue web : une barre de menus, collée à un bord de la fenêtre — en haut, en bas, à gauche, à droite — ; ses menus, leurs articles, leurs séparateurs ; un article grisé, un article qui mène à un écran ; la variable de texte qui reçoit le nom de l'article choisi. Le format 6 des vues | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` à 14 h 49, avec les lots 3 et 4 |
| La fenêtre de bureau : l'état et l'apparence qu'on règle à un élément — grisé, invisible, police, taille, gras, italique, couleurs, fond, bordure, arrondi —, dessinés comme dans la page, que la fiche les dise ou que le diagramme les écrive | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` à 15 h 37 (temps universel), avec la ligne suivante |
| La fenêtre de bureau : les panneaux, les onglets et la barre de menus, à la souris, au doigt et au clavier, comme dans la page | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` à 15 h 37 |
| Un ID par élément, le nœud « Propriétés » réduit à celui de sa cible sous un onglet de couleur, une croix par ligne : ses retours sur ce nœud | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` à 15 h 58 (temps universel) |
| Des éléments de plus pour une IHM, cinquième lot, sur la face-avant d'un VI : la même barre de menus, ajoutée au clic droit sur la feuille ; collée au bord de la fenêtre du programme, d'un panneau ou d'onglets ; l'article choisi écrit son nom dans une commande de texte, que la feuille montre ou non. Le format 49 des VI | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` à 17 h 35 (temps universel) |
| Des éléments de plus pour une IHM, sixième lot, dans une vue web et sur la face-avant d'un VI : un tableur, dont on lit et règle les cases — un tableau, un tableau de clusters, un tableau à deux dimensions, une matrice, un dictionnaire — ; un arbre, dont on ouvre les branches et choisit l'une, dessinées dans la fiche ou données par un tableau de textes. Le format 8 des vues | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` à 19 h 08 (temps universel) |
| Les VI de rappel : une commande de l'IHM nomme un VI du projet, que le programme appelle à chaque geste — sur la face-avant, dans une vue web dessinée et dans sa fenêtre de bureau | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` à 20 h 52 (temps universel) |
| La fenêtre de bureau : le même tableur et le même arbre, à la souris, au doigt et au clavier, comme dans la page ; copier et coller avec les autres programmes du poste ; les bulles d'aide | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` à 21 h 25 (temps universel) |
| Les gestes sur un élément : un clic, un double clic, une touche, le clavier qui y vient ou qui s'en va, reçus par une structure d'événements ou par un VI de rappel, sur la face-avant, dans une vue web dessinée et dans sa fenêtre de bureau | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` à 22 h 46 (temps universel) |
| Le nœud « Méthode » : le diagramme fait faire quelque chose à un élément ou à la fenêtre — donner le clavier, remettre à la valeur initiale, effacer un graphe, montrer une ligne, passer au premier plan, se fermer —, sur la face-avant, dans une vue web dessinée et dans sa fenêtre de bureau ; et un champ qui a le clavier montre ce que le programme y écrit | après la 0.62.0, sans numéro encore | 30 décembre |
| Ce qu'un tableur et un arbre disent au diagramme : une case changée, une case choisie, une branche ouverte, une branche refermée, reçues par une structure d'événements ou par un VI de rappel, sur la face-avant, dans une vue web dessinée et dans sa fenêtre de bureau | après la 0.62.0, sans numéro encore | 30 décembre |
| La fenêtre de bureau, essayée sur le PC Intel de l'utilisateur : les nombres au milieu de leurs cases et dans la police de la page ; la fenêtre qui garde sa taille apparente d'un écran à l'autre | après la 0.62.0, sans numéro encore | 30 décembre |
| La suite des éléments d'une IHM, premier lot : la hauteur qu'on règle est celle du dessin ; une barre et une glissière dans chaque sens dès la palette, la barre déjà graduée ; des jeux de couleurs tout faits, qui peignent ce qui est rempli selon la valeur, zone par zone ou en dégradé ; le couvercle d'un réservoir ; le texte d'état qu'on cache ; la place et la taille au pixel sur la face-avant. Dans une vue web, sur la face-avant d'un VI et dans la fenêtre de bureau | après la 0.62.0, sans numéro encore | 30 décembre |
| La suite des éléments d'une IHM, deuxième lot : une horloge, à aiguilles, en chiffres ou en 7 segments, qui montre l'heure du PC ou un instant du programme ; un afficheur 7 segments ; un afficheur d'image, qui montre l'image qu'écrit le diagramme. Dans une vue web, sur la face-avant d'un VI et dans la fenêtre de bureau. Le format 11 des vues | après la 0.62.0, sans numéro encore | 30 décembre |
| La suite des éléments d'une IHM, troisième lot : un petit dossier au bout d'un champ de texte, qui ouvre la boîte de Windows où choisir un fichier ou un dossier ; un explorateur de fichiers à poser ; dans une vue web, sur une face-avant et dans la fenêtre de bureau | après la 0.62.0, sans numéro encore | 30 décembre |
| La suite des éléments d'une IHM, quatrième lot : des décorations — des traits, des flèches, des rectangles, des ellipses et d'autres formes, des plaques en relief ou en creux, leurs ombres et leurs dégradés ; un cadre en prend le relief — ; une horloge sans variable sur une face-avant. Dans une vue web, sur la face-avant d'un VI et dans la fenêtre de bureau. Les formats 14 des vues et 55 des VI | après la 0.62.0, sans numéro encore | 31 décembre |
| La suite des éléments d'une IHM, cinquième lot : un cadre web — une page HTML entière, avec ses styles et ses scripts, dans un encadré : un fichier de la vue ou du disque, un site, ou du HTML qu'écrit le diagramme —, dans une vue web et sur la face-avant d'un VI, avec ou sans variable ; dans la fenêtre de bureau, un bouton qui ouvre la page dans le navigateur (`DemoCadreWeb`). Les formats 15 des vues et 57 des VI | après la 0.62.0, sans numéro encore | 31 décembre |
| La suite des éléments d'une IHM, sixième lot : cinq familles de design — Encre, Moderne, Relief, Pupitre, Néon —, au choix dans la fiche de chaque élément ; un élément neuf naît en Moderne, ce qui était posé garde son dessin. Dans une vue web, sur la face-avant d'un VI et dans la fenêtre de bureau. Aucun format de plus | après la 0.62.0, sans numéro encore | 31 décembre |
| La suite des éléments d'une IHM, septième lot : ses éléments à lui — un groupe d'éléments gardé dans le workspace, avec ses images, et reposé d'un geste depuis la famille « Mes éléments » de la palette ; ses valeurs, liées aux variables de l'IHM où il est posé ; sa page, où on le compose ; la mise à jour de ceux qui sont posés. Dans une vue web, dans la fenêtre de bureau et, pièce par pièce, sur la face-avant d'un VI. Aucun format de plus | après la 0.62.0, sans numéro encore | 31 décembre |
| La suite des éléments d'une IHM, huitième lot : un réglage qui suit une valeur — la couleur, l'angle, la taille, la place, le texte d'un élément selon ce que vaut une variable — ; un texte, un trait, une forme, une image qui se tournent ; « Essayer », dans la page d'un élément à lui (`DemoVanne`). Dans l'IHM d'un projet, dans la fenêtre de bureau et sur la face-avant d'un VI. Les formats 17 des vues et 58 des VI | après la 0.62.0, sans numéro encore | 31 décembre |
| La même palette d'éléments à gauche, la même barre, les mêmes fiches sur la face-avant et dans l'onglet « Vue web » | après la 0.62.0, sans numéro encore | 30 décembre |
| Plusieurs fenêtres dans une IHM, à la façon des panels de LabWindows/CVI : chacune a ses éléments, s'ouvre et se ferme d'un bouton, d'un menu ou depuis le diagramme ; elle dépend d'une autre, où elle s'affiche, ou d'aucune, et c'est une vraie fenêtre. Dans une vue web, dans sa fenêtre de bureau et sur la face-avant d'un VI ; le fond de l'éditeur qui défile vers le bas. Les formats 12 des vues et 56 des VI | après la 0.62.0, sans numéro encore | 30 décembre |
| Des popups, sur le diagramme : informer, faire cocher, choisir, écrire un texte, donner un nombre, et une notification qui n'arrête rien ; leurs boutons, leur image, leur nature, qui a son logo et sa couleur ; « Voir la popup », sans compiler. Sur la face-avant d'un VI, dans une vue web et dans sa fenêtre de bureau ; dans la console sans IHM. Aucun format nouveau | après la 0.62.0, sans numéro encore | 31 décembre |

## Ce qu'il a écrit

**23 décembre, 23 h 04** — le message qui ouvre la face-avant :

> Parfait ça fonctionne bien, Ok on va pouvoir commencer la face avant, avant de commencer on peut en effet se faire
> un point, j'en profite pour te re transmettre mes idées actuelles que l'on pourra comparer avec ma feuille de route
> que nous avons établie car j'oublie peut être des elements. L'idéal serait de donner la possibilitée d'avoir un front
> panel par VI / SubVi, par contre à la différence de labview ou on a une fenetre volante par vue il faudrait plutot
> switcher de face à l'aide d'un onglet, d'un raccourci ou d'une icone dans l'explorateur. La face avant sert avant tous
> en mode "labo", par exemple je peux run un vi ou sub vi et modifier les valeurs des entrée depuis la face avant,
> visualiser des resultats etc..., il faut également que sur le vi principal on puisse choisir si lorsque l'on build le
> programme on affiche la face avant comme IHM ou non, et il faudrait du coup pouvoir parametrer les zones d'affichage
> etc... (il risque d'avoir beaucoup de travail sur la partie face avant), il faudrait d'ailleurs mettre en place des
> blocs graph un peut comme labview pour qu'on puisse en afficher sur la face avant (depuis un tableau, un type graphe
> à part entiere ou autre à voir).

**23 décembre, vers 23 h 24** — en réponse au point :

> […] concernant les boutons et autres controles, il faudrait pouvoir modifier leurs comportements "mécanique" par
> exemple status change au relachement, à l'appuye etc... pour l'interface de type web, enfaite le but serait de pouvoir
> choisir entre la page face avant du VI main ou la vue web si l'on souhaite faire une app avec une IHM (donc soit l'un
> soit l'autre), il faudra faire un UI designer pour la vue web (avec la possiblitée de modifier manuellement le code
> HTML / CSS / Javascript si necessaire)

**25 décembre, 1 h 23** — sur la zone d'affichage et sur le signal :

> 1: oui je penses à la partie de la face avant qu'elle montre. 2. Un type signal de base peut etre intéressant mais je
> ne sais pas si c'est très pertinent, quelle serait réellement les avantages et inconvénients ? Sinon on peut commencer ?

**25 décembre, 1 h 58** — la 0.60.0 sous Windows, capture à l'appui :

> Par contre j'essaye d'executer une face avant et j'ai une erreur

(« Erreur : argument inconnu : --filaire-face », code 2 : corrigé par la 0.60.1.)

**25 décembre, 17 h 46** — `DemoIHM` de la 0.61.0 ouvert sous son Windows, deux captures :

> Le rendu est pas mal, par contre il faudrait pouvoir parametre le mode de fenetre de l'appli, par exemple impossible
> de mettre en pleine ecran, pas possible de bouger la fenetre, pas possible de fermer avec la croix de la fenetre),
> mode de plein ecran (resize les items automatiquement). J'aimerais également que l'on fasse un point sur tous ce qui
> a été accompli et sur le planning des futurs étapes et leurs contenu. au passage j'aimerais bien passer dans claude
> code donc il faudrait que je puisse importer ce projet dans celui-ci, pourrait tu me faire le necessaire pour passer
> dans claude code de manière efficace ?

Lu ainsi, et dit à l'utilisateur : des réglages à offrir (une fenêtre verrouillée ; un plein écran où le contenu
se redimensionne), non des défauts constatés. La 0.62 fait ce que la fenêtre d'un navigateur permet ;
la fenêtre verrouillée de taille ordinaire est le lot 2 de la feuille de route.

**26 décembre** — la vue web et son éditeur visuel. Un document de conception de l'« UI designer » lui a été remis ce
jour-là (« Filaire : conception de l'UI designer », un document de son projet Claude, hors du dépôt). Il y a répondu trois
fois ; les heures sont en temps universel.

À 13 h 05, par carte. La question : « Choisir ce qui fait foi pour une vue web : le modèle ou le HTML ? ». Son choix :
« Le modèle du designer », que la carte décrivait ainsi : « Le designer enregistre un fichier neutre ; vous ajoutez du CSS,
du JS et des blocs HTML. SDL reste possible. » L'autre choix était « Le HTML sur le disque ».

À 13 h 09, à la question « Votre choix est inscrit dans le document de l'UI designer. Les cinq questions restantes ne
bloquent pas la première étape, une page web liée aux variables du programme. Voulez-vous que je lance son développement ? » :

> Oui tu peux commencer

À 17 h 44, la première étape faite, à trois questions posées avec son annonce — « 1. Une seule vue par programme suffit-elle
pour commencer ? 2. Des positions en pixels, mises à l'échelle avec la fenêtre, vous conviennent-elles ? 3. Faut-il pouvoir
lier aussi les variables globales, en plus de celles du VI principal ? » :

> Parfait ça marche. 1) pour commencer c'est suffisent mais il pourrais être intéressant d'en avoir plusieurs ( à étudier).
> 2) Oui cela me convient. 3) Je penses que ça pourrait être interessant de pouvoir lié des variables globales (il faudrait
> étudier les conséquences, avantages, incovénients / risque, plus value etc...). il serait bien également d'améliorer
> l'interface de l'application (prévoir un dark mode, un menu de paramètres, une interface plus érgonomique, plus proche
> d'un vrai programme professionnel, il faudrait rajouter un vrai file browser pour les projets (importer, créer etc...)
> car actuellement le système me semble un peu archaique. Il faudrait également que lorsque l'on place un bloc comme lire
> un fichier texte et que l'on place une variable il faudrait un petit logo sur le coté droit pour pouvoir ouvrir un file
> browser pour sélectionner un fichier et il faudrait faire ça pour tous les blocs qui serait concerner par ce genre
> d'amélioration.

Lu ainsi. Ses trois réponses lancent l'éditeur visuel : une seule vue, des positions en pixels à l'échelle de la fenêtre.
Plusieurs vues et les variables globales sont à étudier avant qu'il décide : les deux études sont dans le document de
conception (« Deux études demandées le 26 décembre »), et rien n'en est développé. La suite du message — l'interface de
l'application (thème sombre, paramètres, ergonomie), un explorateur de fichiers pour les projets, un bouton de choix de
fichier sur les blocs — est une autre demande, menée à part : elle ne touche pas à l'IHM des programmes.

Le but de son projet, tel que la mémoire du projet le résume ce jour-là (ce ne sont pas ses mots) : une IHM facultative, au
choix — la face-avant façon LabVIEW, une IHM web en application de bureau avec son UI designer, ou une IHM SDL avec son UI
designer, celle-ci à l'étude.

**27 décembre, 1 h 17 (temps universel)** — les variables globales sur une IHM, par carte. L'étude qu'il avait demandée le
26 décembre lui avait été remise dans le document de conception, et il venait de fusionner la deuxième étape de la vue web.
La question : « Lier les variables globales aux IHM : le faire, et à quel moment ? ». Son choix : « Oui, avant l'étape 3 »,
que la carte décrivait ainsi : « Un lot à part, pour la face-avant et la vue web, dès que l'étape 2 est relue. L'étape 3
(CSS et JS édités dans Filaire, thèmes) vient ensuite. » Les deux autres choix étaient « Oui, après l'étape 3 » et « Non,
pas pour l'instant ».

Ce qui lui a été annoncé avant de commencer, comme avant chaque lot, et qu'il n'a pas commenté : une variable globale se
pose sur une IHM, la face-avant comme la vue web, pour qu'un sous-VI montre une valeur ou lise un réglage sans passer par
le VI principal ; la palette de l'onglet « Vue web » gagne une section « Variables globales » ; le clic droit de la
face-avant propose de poser une globale, en commande ou en indicateur ; dans le programme, la globale liée se lit et
s'écrit sous son verrou dans tous les VI ; les règles de l'étude pour commencer (décisions 39 à 44 ci-dessous) ; rien sur
plusieurs vues ni sur SDL.

**27 décembre, 10 h 02 (temps universel)** — il fusionne le lot des variables globales, sans rien écrire. La troisième étape
de la vue web commence alors : sa carte du même jour disait « L'étape 3 (CSS et JS édités dans Filaire, thèmes) vient
ensuite », et il lui avait été répondu, dans le fil du projet, que l'étape suivante viendrait après cette fusion.

Ce qui lui a été annoncé avant de commencer, et qu'il n'a pas commenté :

> La pull request 8 est fusionnée : les globales sur une IHM sont dans `main`.
> Je commence l'étape 3 de la vue web, en deux pull requests.
> - **La première** : `perso.css` et `perso.js` s'écrivent dans Filaire, dans deux sous-onglets colorés, « Style » et
>   « Script ». Le canevas applique la feuille de style. Les thèmes suivent votre réponse à la carte.
> - **La seconde** : « Aperçu » sans compiler, « Reprendre la page à la main », créer une variable depuis la palette,
>   répartir les éléments, l'ordre de tabulation.

La carte posée avec cette annonce, sans réponse quand la première partie a été livrée, **et à laquelle il a répondu le
soir même, à 18 h 03** (plus bas). La question : « Choisir ce que
sont les thèmes d'une vue web ». Ses quatre choix :
- « Clair, sombre ou comme le système » (conseillé) : « La fiche de la vue choisit l'aspect de la fenêtre du programme. Vous
  ajustez ensuite les couleurs dans perso.css, par quelques variables. »
- « Plusieurs jeux de couleurs » ;
- « Un éditeur de thème » ;
- « Pas de thème pour l'instant » : « La fenêtre du programme reste claire. L'étape 3 se limite au CSS et au JS édités
  dans Filaire, et le reste suit. »

En attendant sa réponse, c'est le premier choix qui est construit (décisions 53 à 55) : les deux suivants se bâtiraient
dessus, et le dernier se fait en retirant le réglage « Thème » de la fiche.

**27 décembre, dans l'après-midi (temps universel)** — la première partie livrée, la seconde est faite à sa suite, comme
annoncé, sans autre message de lui : ni la première partie ni la carte des thèmes n'avaient de réponse. Ce qui lui a été
dit en livrant la première : « Je commence la seconde partie, qui s'ouvrira une fois celle-ci fusionnée. » Tout ce que
la seconde partie a tranché l'a donc été sans lui (décisions 57 à 70), et lui est dit à la livraison.

**27 décembre, 18 h 03 (temps universel)** — les thèmes d'une vue web, par carte, peu après la livraison de la seconde
partie. La question : « Choisir ce que sont les thèmes d'une vue web ». Son choix : « Clair, sombre ou comme le système »,
que la carte décrivait ainsi : « La fiche de la vue choisit l'aspect de la fenêtre du programme. Vous ajustez ensuite les
couleurs dans perso.css, par quelques variables. » Les trois autres choix étaient « Plusieurs jeux de couleurs » (« En plus
du clair et du sombre, la fiche propose quelques palettes toutes faites, par exemple ardoise ou contraste élevé. »), « Un
éditeur de thème » (« Vous réglez vous-même le fond, le texte et la couleur d'accent dans la fiche, et le thème se reprend
d'un projet à l'autre. C'est le plus long à faire. ») et « Pas de thème pour l'instant ».
C'est ce qui était construit (décisions 53 à 55) : rien ne change dans le code. Plusieurs jeux de couleurs et un éditeur de
thème ne sont donc pas demandés ; ils se bâtiraient sur ce qui est là.

Dans la même minute, il fusionne la troisième étape — ses deux parties, réunies dans une seule pull request —, sans rien
écrire. Ce qui lui avait été demandé en la livrant, et qui attend son essai : dans Edge, écrire `while (true) {}` à la
première ligne de « Script », ouvrir « Aperçu », et voir si l'éditeur continue de répondre.

**27 décembre, 18 h 18 (temps universel)** — plusieurs vues, et SDL : sa réponse aux questions que l'étude du 26 décembre
laissait ouvertes, et que ce document rangeait sous « Ouvert » — ce qu'il entend par « plusieurs » vues ; ce qu'il
attend de SDL ; s'il admet une bibliothèque tierce dans ces programmes-là.

> Pour la question plusieurs vues, on peut commencer par plusieurs ecrans dans une même fenetre et je verrais ensujite à
> l'usage. Pour la partie SDL, pour la partie SDL, mes attentes sont de pouvoir faire une IHM aussi simplement et
> efficacement que l'IHM web mais sans dépendre d'un webviewer et avoir une vraie application de bureau et oui j'accepte
> les bibliothéques tierce

Lu ainsi. Plusieurs vues : des écrans dans une même fenêtre, d'abord — le premier des trois sens que l'étude proposait.
Plusieurs fenêtres à la fois, des vues au choix : il verra « à l'usage », et rien n'en est fait. SDL : une IHM de bureau
aussi simple à faire que la vue web, sans navigateur ni « webviewer », et une bibliothèque tierce y est admise. C'est un
autre travail, mené à part de celui-ci ; il lit le même modèle de vue (`vue.ihm.json`), et ce document n'en dit pas plus.

**27 décembre, 18 h 36 (temps universel)** — comment on passe d'un écran à l'autre, par carte. Avant de commencer, il lui
a été dit ce qui allait être construit — des écrans nommés dans le modèle de la vue, chaque élément sur un écran ou sur
tous, la fenêtre du programme qui en montre un à la fois — et une seule question lui a été posée, celle qui changeait
le résultat : « Choisir comment on passe d'un écran à l'autre dans la fenêtre du programme ». Son choix : « Barre et
boutons que vous posez », que la carte décrivait ainsi : « Vous posez où vous voulez une barre d'onglets et des boutons
« aller à tel écran » ; une variable du diagramme peut aussi dire l'écran montré. » Les deux autres choix étaient « Barre
d'onglets automatique » (« La fenêtre montre d'office une barre d'onglets en haut, sans rien poser ; elle prend de la
place et se règle moins. ») et « Le diagramme seulement » (« Aucun élément de navigation : une variable du diagramme dit
quel écran la fenêtre montre, comme pour un assistant en plusieurs étapes. »).
C'est ce qui est construit (décisions 71 à 83). Le troisième choix n'est pas perdu pour autant : une vue sans barre ni
bouton, dont la variable de l'écran est un indicateur, est cet assistant (décision 76).

**27 décembre, 22 h 05 (temps universel)** — il fusionne les écrans d'une vue web, moins de trois minutes après
l'ouverture de leur pull request, sans rien écrire. Ce qui lui était demandé en les livrant, et qui attend son essai :
dans Edge et sous son Windows, l'exemple `DemoVueEcrans` — les onglets des écrans au-dessus du canevas, la barre
d'écrans et le bouton « Suivant » de la fenêtre du programme, la courbe qui garde ses points quand on revient à son
écran — ; puis, dans une vue à lui, « + Écran », une barre d'écrans posée depuis la palette, et la variable de l'écran
montré liée à une entrée du VI principal. Ce que le lot a tranché sans lui (décisions 73 à 83) lui a été dit dans cette
pull request, qu'il n'a pas commentée.

**28 décembre, 17 h 59 (temps universel)** — la fenêtre de bureau, par carte. Sa réponse du 27 décembre à 18 h 18 disait
ce qu'il attend de SDL. Un essai a suivi le soir même, hors du dépôt : la vue de `DemoVueDessinee` dans une fenêtre
ouverte par SDL3 et dessinée avec Dear ImGui, sans navigateur ni serveur. La carte lui a été posée à 20 h 07, avec
l'exécutable de l'essai à lancer sur ses PC et ces mots : « la vue de DemoVueDessinee tourne sans navigateur, dans une
vraie fenêtre, avec le même modèle du designer ; seul ce qui s'écrit à la main (`perso.css`, `perso.js`) reste propre au
web. Il n'a jamais tourné sur un vrai Windows ».
La question : « Faire les IHM de bureau avec Dear ImGui sur SDL3, comme dans l'essai ? » Son choix, le lendemain : « Oui,
faire le lot », que la carte décrivait ainsi : « Filaire propose une fenêtre de bureau pour une vue dessinée, avec le même
designer et les mêmes variables ; je le livre dans une pull request. » Les trois autres choix étaient « J'essaie d'abord
l'exe » (« Rien n'est commencé : vous lancez l'exe joint sur vos PC, et le lot se décide sur ce que vous y voyez. »),
« Comparer une autre bibliothèque » (« Je refais l'essai avec une seconde bibliothèque, par exemple LVGL, avant de
choisir ; le lot attend. ») et « Pas de SDL pour l'instant » (« L'essai reste rangé avec ses mesures dans les fichiers du
projet, et la vue web reste la seule IHM dessinée. »). La carte recommandait le premier, pour cette raison : « L'essai
tient vos trois attentes et un g++ 16.1 de Windows le compile ; ce que votre PC montrera se corrige dans le lot. »
Il n'a pas dit s'il avait lancé l'exécutable de l'essai. Le lot que la carte nommait lui avait été décrit en cinq points,
dans le document de conception de l'UI designer, hors du dépôt : un réglage — « la fenêtre d'une vue dessinée est « web »
ou « bureau ». Le designer, le modèle et les variables ne changent pas. » — ; le runtime de l'essai, « complété pour tous
les éléments du designer et pour plusieurs écrans » ; « SDL livrée avec Filaire, déjà compilée pour MinGW-w64 (4,2 Mo).
Dear ImGui livrée en sources, compilée une fois sur votre poste, puis gardée. » ; « Les options de fenêtre du 25
décembre. » ; et « Un avertissement de l'éditeur quand une vue « bureau » a du style, du script ou un bloc HTML, qui ne
s'appliqueront pas. » C'est ce qui est construit (décisions 99 à 114).

**28 décembre, 18 h 06 (temps universel)** — avant d'écrire, ce qui allait être construit lui a été dit : « Dans la fiche
de la vue, un réglage « Fenêtre : du navigateur, ou de bureau ». En « bureau », le programme ouvre sa propre fenêtre (SDL3
et Dear ImGui), sans Edge ni Chrome : tous les éléments du designer, les écrans, et vos options du 25 décembre (croix
inactive, taille fixe, fenêtre non déplaçable, premier plan, icône). » Avec trois choix pris pour lui, « à corriger si vous
voulez autre chose » : « la police est celle du système (Segoe UI sous Windows) » ; « MinGW seulement pour l'instant, pas
MSVC » ; « `perso.css`, `perso.js` et les blocs HTML restent propres au web : l'éditeur le dira ». Et où vont les
bibliothèques : « SDL et Dear ImGui iront dans un dossier `tiers/` du dépôt, à côté de `filaire.exe`. » Il n'a pas répondu ;
le lot a été fait ainsi (décisions 101 à 104), et le reste de ce qui a été tranché sans lui (décisions 105 à 114) lui est dit
à la livraison.

**28 décembre, 20 h 26 (temps universel)** — enrichir les IHM. Son message, avec deux images. La première est un tableau
de bord sombre, de trois cartes. « Régime moteur » : un cadran à aiguille — un arc épais, ouvert vers le bas, vert d'eau
puis rouge sur sa fin, des graduations chiffrées (0 ; 13,8 ; 27,5 ; 41,3 ; 55) et quatre petits traits entre deux, la
valeur en grands chiffres sous l'axe de l'aiguille, et son unité, « RPS ». « Vitesse » : un nombre en très grands
chiffres, son unité à côté. « Température » : un autre, et sous lui une barre couchée de 0 à 120, chiffrée à ses deux
bouts, un repère vers 95. La seconde est son éditeur : l'onglet « Vue web », ouvert sur `DemoVueEcrans`.

> Je me disait qu'il serait bien également d'enrichir nos IHM avec des dials, des barre graphes, des tab ou l'on a des
> onglets du contenus, un tableurs, des tree, differents types de switch etc... Il faudrait également pouvoir parametres
> les différents controles (polices, style, bordures, couleurs, dimmed, invisible etc...)pour ce qui est des fenetres sur
> une page on a un système qui est interessant pour faire plusieurs pages mais je me disait que l'on pourrait également
> mettre plusieurs panels dans une vue aussi à la façon d'un labwindows/CVI et il faudrait également pouvoir mettre un
> menuBar(et pouvoir choisir de le mettre en haut, sur le coté etc...). l'idéal serait que tous cela soit sur les
> differents types d'IHM. Il serait bien également de pouvoir associer une fonction de callback (un VI) au déclenchement
> d'un action sur le controle et / ou récupérer les events dans une boucle event à la façon d'un labview (à étudier). Il
> faudrait également pouvoir Récupérer / mettre à jour les paramètres des différents elements de l'IHM avec l'équivalent
> d'un noeud de propriétés / invoke nodes. Il faudrait également avoir différentes action pour ranger les items sur les
> vues de l'IHM comme un aligner en X une selection d'item etc...

Lu ainsi. Huit demandes, menées en trois travaux. Ce document suit le premier : **des contrôles de plus** — cadrans,
barres, onglets à contenu, tableur, arbre, sortes d'interrupteurs — ; **leur apparence et leur état**, réglés un par un —
police, style, bordure, couleurs, grisé, invisible — ; **plusieurs panneaux dans une vue**, à la façon de LabWindows/CVI ;
**une barre de menus**, en haut ou sur un côté ; **des actions pour ranger** les éléments. Le deuxième travail a le VI de
rappel au déclenchement d'une action, la boucle d'événements, et les nœuds de propriétés et de méthodes pour les éléments
d'une IHM ; le troisième, la fenêtre de bureau (SDL), qu'il a décidée le même jour. « Sur les différents types d'IHM » :
la face-avant d'un VI, la vue web et la fenêtre de bureau ont les mêmes éléments et les mêmes réglages — c'est ce que
tient la table des éléments (décision 86).
Sa première image est lue comme ce qu'il vise pour les cadrans et les barres : l'exemple du lot la refait (décision 98).
La seconde montre l'éditeur en thème clair, avec une police que la machine des essais n'a pas : c'est très probablement
son Windows, et ce serait alors la première fois que l'onglet « Vue web » et les écrans d'une vue y sont vus. Il ne l'a
pas écrit : rien n'est tenu pour vérifié là-dessus.

Ce qui lui a été annoncé, à 20 h 34 : six lots, dans cet ordre.
1. Cadrans, barres, interrupteurs : « cadran à aiguille avec zones de couleur, bouton rotatif, barre horizontale ou
   verticale avec repère, réservoir, thermomètre, grand afficheur, interrupteurs à bascule et à levier, bouton lumineux,
   voyant carré ».
2. Ranger : l'onglet « Vue web » aligne déjà sur les quatre bords et répartit ; s'y ajoutent centrer en X et en Y, même
   largeur, même hauteur, et le tout sur la face-avant, qui n'en a rien.
3. Apparence et état : police, couleurs, bordure, grisé, invisible, dans la fiche de chaque élément.
4. Onglets à contenu et panneaux, à la façon de CVI.
5. Barre de menus, en haut ou sur un côté.
6. Tableur et arbre.

Chacun pour la face-avant, la vue web et la fenêtre de bureau. Une carte lui demandait par quoi commencer — « Choisir par
quoi commencer pour enrichir les IHM » : « Cadrans, barres, interrupteurs », conseillé (« C'est ce que montre votre image,
et ces éléments servent aussitôt aux trois IHM sans changer la structure du modèle. ») ; « Apparence et état des
contrôles » ; « Onglets à contenu et panneaux » ; « Tableur et arbre ». Elle a été retirée avant qu'il y réponde, pour ne
pas l'attendre : l'ordre se change sans rien défaire, et le premier lot est parti sur le choix conseillé. **L'ordre n'est
donc pas le sien** : s'il en demande un autre, on le suit.

Pour la fenêtre de bureau, dont le lot se faisait quand ce message est arrivé : « l'idéal serait que tous cela soit sur les
differents types d'IHM » veut dire que ce que les lots de cette demande ajoutent au modèle de la vue devra s'y dessiner
aussi. Le premier de ces lots est arrivé dans `main` avant elle : elle montre ses huit formes par celles qui les
remplacent, et l'outil le dit (décision 113) ; les dessiner est sa suite. `docs/architecture.md` § 8, « La fenêtre de
bureau », dit comment lui apprendre une forme.

**28 décembre, 20 h 45 (temps universel)** — comment le diagramme reçoit les événements de l'IHM, par carte. Le deuxième
travail né de son message de 20 h 26 tient à deux de ses phrases : « Il serait bien également de pouvoir associer une
fonction de callback (un VI) au déclenchement d'un action sur le controle et / ou récupérer les events dans une boucle
event à la façon d'un labview (à étudier). » et « Il faudrait également pouvoir Récupérer / mettre à jour les paramètres
des différents elements de l'IHM avec l'équivalent d'un noeud de propriétés / invoke nodes. » — avec, pour le tout,
« l'idéal serait que tous cela soit sur les differents types d'IHM ».

Lu ainsi. « (à étudier) » : une étude d'abord, et c'est lui qui tranche. « Une fonction de callback (un VI) » : la façon
de LabWindows/CVI, qu'il cite dans le même message pour les panneaux — un VI du projet, appelé quand l'utilisateur agit
sur un contrôle. « Une boucle event à la façon d'un labview » : la structure d'événements de LabVIEW, posée dans une
boucle While. « Et / ou » : l'une, l'autre, ou les deux — la question à lui poser. « Un noeud de propriétés / invoke
nodes » : lire et écrire, pendant que le programme tourne, les réglages d'un élément de l'IHM (le nœud de propriétés),
et lui faire faire quelque chose (le nœud de méthode, « Invoke Node » dans LabVIEW).

L'étude lui a été remise à 20 h 44, dans un document tenu hors du dépôt, « Filaire : piloter l'IHM depuis le
diagramme » : les deux façons de recevoir les événements comparées, les nœuds « Propriétés » et « Méthode », et quatre
lots. Au même instant, une carte : « Choisir comment le diagramme reçoit les événements de l'IHM ». Ses quatre réponses,
chacune avec ce qu'elle entraîne :
- « Les deux, la structure d'abord », conseillée (« La structure garde les données sur des fils et figurait déjà sur la
  feuille de route ; les VI de rappel viennent ensuite à moindres frais, sur la même file. ») : « Je fais la structure
  d'événements façon LabVIEW au lot B, puis les VI de rappel façon LabWindows/CVI au lot C, sur la même file. » ;
- « Les deux, les VI de rappel d'abord » : « Je fais les VI de rappel et le bloc « Exécuter l'IHM » au lot B, puis la
  structure d'événements au lot C. » ;
- « La structure d'événements seule » : « Je ne fais que la structure d'événements ; les VI de rappel ne sont pas
  construits, et pourront l'être plus tard. » ;
- « Les VI de rappel seuls » : « Je ne fais que les VI de rappel ; la structure d'événements n'est pas construite, et
  pourra l'être plus tard. »

Il a choisi **« Les deux, la structure d'abord »**, quarante-six secondes après la carte, et n'a rien écrit d'autre. Ce
qu'il a tranché tient donc dans la carte : les deux façons, et leur ordre. L'étude propose davantage : sous « Ce que je
choisis sans vous, sauf avis contraire », les trois premiers événements, les VI de rappel exécutés dans le fil du
diagramme, un élément désigné par son nom dans le nœud ; puis ses règles pour les événements, et un découpage en quatre
lots. Rien de cela n'est tenu pour lu : à lui redire à chaque livraison. Il lui a été répondu, à 20 h 47 : « Noté : les
deux façons, la structure d'événements d'abord. Je commence par elle, parce qu'elle ne dépend d'aucun autre fil. Le nœud
« Propriétés » suivra, sur la table des réglages que prépare le fil de l'UI designer. » **L'ordre entre la structure et
le nœud « Propriétés » n'est donc pas le sien**, et l'étude, reprise après son choix, le lui dit : « L'ordre de A et de
B peut encore s'inverser si les propriétés vous pressent plus que les événements. »

Les quatre lots de l'étude, tels qu'elle les nomme :
- A, « le nœud « Propriétés » » : sur la face-avant et la vue web dessinée — lire et écrire, pendant que le programme
  tourne, les réglages d'un élément. **Fait** le 29 décembre, dans `main` à 13 h 08 (décisions 170 à 189), repris le
  même jour sur ses retours (décisions 190 à 199) ;
- B, « les événements, première façon » : la file d'événements dans le programme, les trois premiers événements, et la
  structure d'événements. **Fait** le 28 décembre, dans `main` le 29 à 11 h 24 (décisions 115 à 136) ;
- C, « la seconde façon » — les VI de rappel —, avec les événements d'élément (clic, double clic, touche, focus, souris)
  et le nœud « Méthode ». **Fait** : les VI de rappel (décisions 320 à 343) et les gestes sur un élément (décisions 344
  à 358) le 29 décembre, le nœud « Méthode » le 30 (décisions 400 à 417) ;
- D, « la suite » : les propriétés et les événements des nouveaux contrôles (onglets, tableur, arbre, menus) à mesure
  qu'ils arrivent, la fenêtre de bureau à parité, les références d'éléments. **Commencé** le 30 décembre par ce que
  disent un tableur et un arbre (décisions 418 à 431) ; restent les références d'éléments.

**28 décembre, 23 h 11 (temps universel)** — il fusionne la pull request du premier lot, douze minutes après son
ouverture, sans la commenter. Le deuxième lui est annoncé à 23 h 13 :

> La PR 13 est fusionnée, merci. Je commence le lot 2, ranger les éléments, sur la vue web comme sur la face-avant :
>
> - centrer en X et en Y, en plus des quatre bords ;
> - même largeur, même hauteur ;
> - sur la face-avant, tout le rangement (aligner, répartir, même taille) et le cadre de sélection tracé à la souris,
>   qu'elle n'a pas.
>
> Deux choix, à corriger si vous voulez autre chose : « même largeur » prend la plus grande des largeurs choisies, comme
> LabVIEW ; avec un seul élément choisi, « centrer » le place au centre de la fenêtre.

Il n'y a pas répondu avant la livraison du lot : ces deux choix, comme les autres, sont faits sans lui (décisions 137 à
146).

**29 décembre, 1 h 23 (temps universel)** — le deuxième lot lui a été remis six minutes plus tôt ; sa pull request
attend qu'il la fusionne. Le troisième lui est annoncé :

> Je commence le lot 3 : l'apparence et l'état des éléments, sur la face-avant comme sur la vue web.
>
> - **État** : « Grisé » (pâli, refuse la saisie, valeur tenue à jour) et « Invisible » (absent de la fenêtre ; pâle
>   dans l'éditeur, pour rester réglable).
> - **Lettres** : police, taille, gras, italique, couleur.
> - **Fond et bordure** : couleur du fond ; couleur, épaisseur, arrondi de la bordure.
> - Le tout se règle aussi sur plusieurs éléments choisis à la fois.
>
> Trois choix, à corriger si vous voulez autre chose :
>
> 1. Par « style », je comprends celui des lettres : gras, italique.
> 2. Une police se choisit par son nom parmi celles du PC (Segoe UI, Consolas…) : le programme n'emporte pas de fichier
>    de police.
> 3. Ces réglages portent sur le corps de l'élément (la case d'un champ, la face d'un bouton). Son libellé ne prend que
>    la police.
>
> Sa PR s'ouvrira après la fusion de la 14.

Il n'y a pas répondu avant la livraison du lot : ces trois choix, comme les autres, sont faits sans lui (décisions 147 à
166). Le troisième a été dépassé en faisant le lot : le libellé a aussi sa couleur (décision 152).

**29 décembre, 1 h 24 (temps universel)** — le nœud « Propriétés », annoncé ; l'ordre des lots, qu'il n'a pas choisi.
Aucun message de lui à cette heure : il n'a rien écrit depuis sa carte du 28 à 20 h 45. La structure d'événements
livrée (une pull request ouverte à 1 h 13), il restait de sa demande les VI de rappel d'une part, le
nœud de propriétés et le nœud de méthodes de l'autre. Une carte le lui a demandé, à 1 h 24 : « Faire d'abord le nœud de
propriétés, ou les VI de rappel ? » Ses deux réponses, chacune avec ce qu'elle entraîne :
- « Le nœud de propriétés d'abord », conseillée (« Il est plus court, et il servira dès que le designer apportera
  « estompé » et « invisible ». Les VI de rappel reprennent ensuite la file d'événements déjà faite. ») : « Je fais
  maintenant le nœud qui lit et écrit les réglages d'un élément pendant que le programme tourne, puis les VI de
  rappel. » ;
- « Les VI de rappel d'abord » : « Je fais maintenant les VI appelés quand vous agissez sur un élément, avec le clic, la
  touche et le focus, puis le nœud de propriétés. »

Avec la carte, l'annonce du lot : « Le lot suivant, tel que je le comprends : sur le diagramme, un nœud « Propriétés »
vise une variable de l'IHM, ou un élément par son nom, et lit ou écrit les réglages de sa fiche pendant que le programme
tourne (libellé, texte, couleur, bornes, unité, échelles d'un graphe, place et taille). Il vaudra pour la face-avant et
la vue web dessinée. « Estompé » et « invisible » arrivent avec le prochain lot du designer. Je le commence sans
attendre votre réponse. »

**La carte a été retirée trente secondes plus tard, sans réponse de lui**, pour ne pas l'attendre : l'ordre des deux
lots se change sans rien défaire, et le travail est parti sur le choix conseillé. **L'ordre n'est donc pas le sien** —
ni entre la structure d'événements et le nœud « Propriétés » (décision 117), ni entre ce nœud et les VI de rappel
(décision 170). S'il demande l'inverse pour la suite, on le suit. L'annonce, elle, est restée sans réponse : ce que le
lot a compris de sa phrase — « Récupérer / mettre à jour les paramètres des différents elements de l'IHM avec
l'équivalent d'un noeud de propriétés » — n'a pas été confirmé par lui, et lui est redit à la livraison.

**29 décembre, 3 h 27 (temps universel)** — le troisième lot est fait, et attend derrière le deuxième, dont la pull
request n'est pas encore fusionnée. Le quatrième commence par la question qui change ce qu'on construit — ce qu'est un
« panel » à la façon de LabWindows/CVI. Une carte la lui pose, « Choisir ce qu'est un panneau dans une vue, à la façon
de CVI », avec trois réponses :

- « Zone fixe qui contient », conseillée : « Un rectangle avec ses éléments, son titre et son cadre : il se place, se
  grise et se cache d'un bloc, et reste où on l'a dessiné pendant l'exécution. »
- « Zone que l'utilisateur déplace » : « Le même, et celui qui se sert du programme peut le déplacer par son titre et le
  replier pendant l'exécution. »
- « Fenêtre à part » : « Chaque panneau s'ouvre dans sa propre fenêtre, à côté de la fenêtre principale du programme. »

Le conseil était motivé ainsi : « C'est la base des deux autres, et la fenêtre de bureau peut le dessiner de même.
Déplacer ou détacher un panneau peut venir ensuite. » Le lot lui est annoncé une minute plus tard, à 3 h 28 :

> Le lot 4, en attendant votre choix sur la carte, je le prépare ainsi :
> - **Onglets** : un élément qu'on pose dans la vue. Chaque onglet a ses éléments, qu'on y dépose à la souris. La barre
>   d'onglets va en haut, en bas, sur un côté, ou se cache. Une variable peut dire l'onglet montré, comme pour les
>   écrans.
> - **Panneau** : la première option de la carte, sauf autre choix.
> - La vue web d'abord, la face-avant ensuite. Supprimer un panneau supprime ce qu'il contient.

Il n'a répondu ni à la carte ni à l'annonce avant que le lot soit fait : le panneau est la zone fixe conseillée, et les
autres choix du lot sont faits sans lui (décisions 220 à 245). **Il a répondu à la carte le même jour, à 10 h 36** (plus
bas) : « Zone fixe qui contient ».

**29 décembre, 6 h 17 (temps universel)** — la vue web du quatrième lot est faite, et le lui dit :

> La partie « vue web » du lot 4 est faite : un panneau et des onglets à contenu, où l'on dépose les éléments à la
> souris. L'exemple « DemoVueOnglets » le montre. Vérifié sous Linux, dans Chromium : 91 suites, 696 essais, aucun
> échec. Pas vérifié : Edge, un vrai Windows. Elle attend derrière la PR 14 et le lot 3. Sans réponse à la carte, le
> panneau est une zone fixe. Je passe à la face-avant.

La face-avant suit donc sans autre annonce : ce sont les mêmes éléments, les mêmes gestes et les mêmes règles que dans
la vue web, que l'annonce de 3 h 28 décrivait. Il n'a répondu ni à la carte ni à ces messages avant qu'elle soit faite :
ce qui lui est propre est tranché sans lui (décisions 250 à 268).

**29 décembre, 8 h 23 (temps universel)** — le quatrième lot est fait, et attend avec le troisième derrière le deuxième,
dont la pull request n'est pas encore fusionnée. Le cinquième, la barre de menus, commence lui aussi par la question qui
change ce qu'on construit — ce que fait un article quand on le choisit. Une carte la lui pose, « Choisir ce que fait un
article de la barre de menus », avec trois réponses :

- « Écrire son nom dans une variable », conseillée : « La barre a une variable de texte : chaque choix y écrit le nom de
  l'article, que le diagramme lit ou reçoit dans la structure d'événements, comme dans LabVIEW. »
- « Agir comme un bouton » : « Chaque article est lié à sa propre variable booléenne, comme un bouton : simple à lire,
  mais il faut une variable par article. »
- « Les deux, au choix par article » : « Chaque article fait l'un ou l'autre : plus souple, mais plus de réglages dans
  la fiche et un lot plus long. »

Le conseil était motivé ainsi : « Une seule variable pour toute la barre, et la structure d'événements, en cours
ailleurs, reçoit chaque choix avec le nom de l'article. » Le lot lui est annoncé dans la même minute :

> Le lot 5, la barre de menus, je le prépare ainsi, sauf autre choix sur la carte :
> - **Une barre de menus qu'on pose dans la fenêtre**, comme la barre d'écrans, et qu'on colle au bord choisi : en haut,
>   en bas, à gauche ou à droite.
> - **Des menus et leurs articles**, avec des séparateurs. Un article peut être grisé ; dans une vue à écrans, il peut
>   aussi aller à un écran. Pas de sous-menus pour commencer.
> - La vue web et la face-avant d'abord ; la fenêtre de bureau suivra dans son fil.
>
> _Modifié : la barre se pose dans la fenêtre comme un élément, elle ne s'ajoute pas autour._

La dernière ligne est de 8 h 24 : l'annonce a été reprise une minute après son envoi, et c'est ainsi qu'elle se lit. Il
n'a répondu ni à la carte ni à l'annonce avant que la vue web du lot soit faite : un article écrit son nom dans une
variable, la réponse conseillée, et les autres choix du lot sont faits sans lui (décisions 269 à 290). **Il a répondu à
la carte à 10 h 37** (ci-dessous) : « Écrire son nom dans une variable ».

**29 décembre, 9 h 33 (temps universel)** — les VI de rappel, annoncés, quand les pull requests 14 et 15 n'étaient pas
encore fusionnées : « Les VI de rappel, tels que je les comprends. Dans la fiche d'une commande, un champ « Au
changement » reçoit un VI du projet. Ce VI est appelé à chaque geste, avec le nom de la commande, sa valeur, celle
d'avant et l'instant. Trois blocs font tourner l'ensemble : « Exécuter l'IHM », « Traiter les événements », « Quitter
l'IHM ». Un même VI peut servir plusieurs commandes. Le clic, la touche et le focus viendront après, puis le nœud
« Méthode ». Je commence sans attendre. » Il n'y a pas répondu : ce qui suit de ce lot est fait sans lui (décisions
320 à 343).

**29 décembre, 10 h 36 et 10 h 37 (temps universel)** — ses réponses aux deux cartes, à onze secondes l'une de l'autre,
pendant que la vue web du cinquième lot se vérifie. Sur la carte de 3 h 27, « Choisir ce qu'est un panneau dans une vue,
à la façon de CVI », son choix : « Zone fixe qui contient », que la carte décrivait ainsi : « Un rectangle avec ses
éléments, son titre et son cadre : il se place, se grise et se cache d'un bloc, et reste où on l'a dessiné pendant
l'exécution. » Sur la carte de 8 h 23, « Choisir ce que fait un article de la barre de menus », son choix : « Écrire son
nom dans une variable », que la carte décrivait ainsi : « La barre a une variable de texte : chaque choix y écrit le nom
de l'article, que le diagramme lit ou reçoit dans la structure d'événements, comme dans LabVIEW. »
C'est ce qui était construit (décisions 221 et 270) : rien ne change dans le code. Le panneau que l'on déplace ou que
l'on replie, le panneau dans sa propre fenêtre, l'article qui agit comme un bouton et le choix article par article ne
sont donc pas demandés ; ils se bâtiraient sur ce qui est là. Il n'a rien écrit avec ces deux choix, et la pull request
du deuxième lot n'est pas fusionnée à cette heure.

**29 décembre, 11 h 06 (temps universel)** — « J'ai un merge conflit pour merge le PR15 », écrit dans la discussion du
projet. Il venait de fusionner « Ranger les éléments » (la pull request 14), à 11 h 05, et la structure d'événements
(la 15) touchait les mêmes pages de documentation. `main` a été repris dans la branche de la 15 en gardant les deux
côtés, poussé à 11 h 21, et il lui a été répondu : « La pull request 15 se fusionne maintenant : GitHub n'y voit plus de
conflit. » Il l'a fusionnée à 11 h 24, sans rien écrire d'autre. Le nœud « Propriétés », qui attendait cette fusion, a
été posé sur ce `main`.

**29 décembre, 11 h 05 et 11 h 24 (temps universel)** — il fusionne la pull request du deuxième lot, sans la commenter,
puis celle de la structure d'événements. À 11 h 45, il lui a été dit que la barre de menus d'une vue web est faite, avec
sa capture. Les lots 3, 4 et 5, qui attendaient derrière le deuxième, sont reportés sur `main` et lui sont remis dans
une même pull request. Ils y rencontrent la structure d'événements : un article choisi, un onglet montré arrivent au
cadre qui écoute leur variable (décision 271).

**29 décembre, 12 h 33 (temps universel)** — il fusionne la fenêtre de bureau (la pull request 16), sans rien écrire. Il
lui avait été dit, à 12 h 12, que le nœud « Propriétés » (la 17), qui touche les mêmes documents, repasserait alors en
conflit : il a repris ce `main` en gardant les deux côtés.

**29 décembre, 13 h 08 (temps universel)** — il fusionne le nœud « Propriétés » (la pull request 17), sans rien écrire,
et l'essaie sous son Windows, avec g++ 16.1.0. Les lots 3, 4 et 5, qui venaient d'être accordés avec la fenêtre de
bureau, le sont aussi avec ce nœud avant de lui être remis (décisions 167 à 169).

**29 décembre, 13 h 24 (temps universel)** — ses retours, écrits dans la discussion du projet, avec quatre captures de
`DemoProprietes` ouvert puis exécuté chez lui :

> Très bien ça fonctionne, par contre j'ai quelques améliorations à proposer, aujourd'hui pour lié un noeud de
> propriétés à un objet par exemple un texte c'est le texte afficher qui fait office de ID pour la liaison, par exemple
> pour lié le texte "Dans la plage" on a le bloc de propriété "Dans la plage". Il faudrait mettre en place un ID par
> element (obligatoire mais un ID par défaut, par exemple Texte1). Il faudrait également essayer de raccourcir le texte
> des noeud de propriété comme pour la partie "Vise" Il faudrait également pouvoir supprimer la ligne que l'on veut
> enlever avec une croix à coter pour supprimer celle que l'on souhaite spécifiquement. Il faudrait également données un
> aspect particulier au bloc propriétés pour qu'il renvoie visuellement à son fonctionnement (avec un visuel different
> selon si c'est pour une variable ou un element du decor) Et comme ça on peut enlever le mot propriété et propriété du
> décor du bloc pour le rendre plus petit.

Il lui a été répondu, à 13 h 27, ce qui serait fait, dans une pull request à part, avant les VI de rappel : « **Un ID
par élément.** Chaque texte ou cadre reçoit un ID visible et modifiable, « Texte1 », « Cadre1 » d'office. Un élément lié
à une variable garde pour ID le nom de sa variable. Dans la vue web, le champ « Nom » devient « ID ». » ; des libellés
courts dans « Vise », « Variable », « Décor »… ; « **Une croix à côté de chaque ligne**, dans la fiche, et la même
action au clic droit sur la ligne du bloc. » ; « **Un bloc réduit à l'ID et à un pictogramme**, différent pour une
variable et pour un décor. »

Puis, à 13 h 30, trois aspects du bloc, dessinés côte à côte avec celui d'alors, et une carte : « Choisir l'aspect du
bloc « Propriétés » : A, B ou C ? »
- « A. Un onglet à la couleur », conseillée (« C'est le plus lisible de loin : même en petit, on voit si le bloc vise
  une variable ou un décor. ») : « Le trait et l'onglet prennent la couleur du type de la variable ; un décor est gris,
  avec un T ou un cadre dans l'onglet. » ;
- « B. Le jaune gardé » : « Le jaune des nœuds de propriétés de LabVIEW reste ; seuls le pictogramme et un filet
  changent de couleur. » ;
- « C. Une fiche au coin plié » : « Comme A, sans onglet plein, avec un coin plié qui rappelle une fiche de réglages. »

Il a choisi **« A. Un onglet à la couleur »**, à 13 h 32, et n'a rien écrit d'autre : ce qui lui avait été annoncé à
13 h 27 est resté sans commentaire. Rien non plus, dans son message, sur l'ordre des lots ni sur la lecture faite de sa
demande du 28 (décision 170).

**29 décembre, 14 h 49 (temps universel)** — il fusionne les lots 3, 4 et 5 (la pull request 18), six minutes après son
ouverture, sans rien écrire. Ses retours sur le nœud « Propriétés », faits sur le `main` d'avant, reprennent celui-ci en
gardant les deux côtés : le panneau et les onglets d'une face-avant y prennent leur ID, comme un texte et un cadre
(décision 190).

**29 décembre, 15 h 37 (temps universel)** — il fusionne la suite de la fenêtre de bureau (la pull request 19), sans
rien écrire. Ses retours reprennent ce `main` de même.

**29 décembre, 15 h 58 (temps universel)** — il fusionne ses retours sur le nœud « Propriétés » (la pull request 20),
douze minutes après son ouverture, sans rien écrire. Les VI de rappel partent de ce `main`.

**29 décembre, 14 h 59 (temps universel)** — le sixième lot, le dernier des six annoncés, commence comme les deux d'avant
par ce qui change ce qu'on construit : d'où viennent les données d'un tableur, et celles d'un arbre. Deux cartes le lui
demandent. « Choisir ce que montre et règle un tableur », avec trois réponses :

- « Vos tableaux et clusters », conseillée : « Une ligne par élément, une colonne par champ d'un cluster ; aussi les
  tableaux 2D et les dictionnaires. En commande, on y règle les cases et on y ajoute des lignes. »
- « Un tableau 2D seulement » : « Comme la table de LabVIEW : des cases d'un même type, avec les titres écrits dans la
  fiche. Plus tôt fait. »
- « Un vrai tableur, avec des formules » : « Des cases libres et des formules, à la façon d'Excel : bien plus long, et
  vos diagrammes n'en liraient que les résultats. »

Le conseil était motivé ainsi : « Vos diagrammes produisent déjà ces données : il n'y a qu'à les poser sur la vue. »
Puis « Choisir d'où viennent les branches d'un arbre » :

- « De la fiche ou d'une variable », conseillée : « Vous dessinez les branches dans l'éditeur, ou un tableau de textes
  les donne en marche (« Moteur/Vitesse »). »
- « De la fiche seulement » : « Les branches sont fixes, dessinées dans l'éditeur, comme les articles d'une barre de
  menus. »
- « D'une variable seulement » : « Le diagramme donne toutes les branches pendant que le programme tourne ; rien à
  dessiner. »

Avec cette raison : « Un menu de réglages se dessine une fois ; une liste de fichiers ou d'appareils ne se connaît qu'en
marche. » Et le lot lui est annoncé dans la même minute :

> Le lot 6, tel que je le comprends : un **tableur**, dont on lit et règle les cases, et un **arbre**, dont on ouvre les
> branches et choisit l'une, son nom arrivant au diagramme. Les deux sur une face-avant et dans une vue web ; la fenêtre
> de bureau suivra. Les deux cartes ci-dessus décident de ce qu'ils montrent. Sans réponse, je pars sur les choix
> conseillés.

Il n'a répondu ni aux cartes ni à l'annonce avant que le lot soit fait : ce sont les réponses conseillées, et le reste
est choisi sans lui (décisions 360 à 384).

**30 décembre, 11 h 00 (temps universel)** — ses réponses à ces deux cartes, à sept secondes l'une de l'autre, le
lendemain de la fusion du lot. Sur « Choisir ce que montre et règle un tableur », son choix : « Vos tableaux et
clusters ». Sur « Choisir d'où viennent les branches d'un arbre », son choix : « De la fiche ou d'une variable ».
C'est ce qui était construit (décisions 360 et 372) : rien ne change au tableur ni à l'arbre. La table à deux dimensions
seulement, la feuille de calcul et ses formules, l'arbre tout dessiné ou tout donné par le diagramme ne sont donc pas
demandés. Il n'a rien écrit avec ces deux choix. L'arbre relu à cette occasion a montré un défaut de l'éditeur, plus
ancien que le lot, et ses voisins : les décisions 385 à 387, puis 389 et 390.

**30 décembre, 11 h 00 (temps universel)** — la fenêtre de bureau, essayée sur son PC, par carte. Posée le 29 :
« Essayer moi-même la fenêtre de bureau sur votre PC Windows ? » Il a choisi **« Oui, lancez l'essai maintenant »**, qui
disait : « Je compile avec votre MinGW, dans un dossier à part. Des fenêtres s'ouvrent et se ferment seules, le
presse-papiers peut servir. Vos projets ne changent pas. » Fait de 11 h 06 à 11 h 30, et dit aussitôt : « **La fenêtre
de bureau marche sur votre PC.** », avec les deux défauts à corriger. À 11 h 46, pendant qu'ils l'étaient :

> juste à titre d'information pour tes essais, j'ai 2 ecrans en mode etendre donc il se peut que tu te retrouve sur l'un
> ou l'autre des ecrans qui ne font pas les memes dimensions.

C'est en passant de l'un à l'autre que le second de ces défauts était sorti. Le second passage, le même jour, a posé la
fenêtre de l'un sur l'autre, dans les deux sens (décisions 443 à 449).

**30 décembre, 17 h 04 (temps universel)** — le soir, une longue demande, avec neuf captures. Ce qu'elle dit des éléments
d'une IHM — le reste, qui touche le débogage, les projets tout en texte, l'interface de l'éditeur, plusieurs fenêtres et
les options d'un projet, se lit avec ce qui en est fait :

> […] Il faudrait également essayer de compléter la liste des items de notre ui designer, par exemple la bar devrait
> pouvoir être poser horizontal ou vertical (comme le réservoir), mettre une graduation, choisir un jeu de couleur en
> fonction du remplissage, faire un couvercle fermer au reservoir, pouvoir changer la hauteur d'une barre (actuellement
> ça ne change que son carré invisible), pouvoir poser un file browser et/ou ajouter à une barre de texte en paramètre
> (petit icone folder ou autre sur le coté), avoir un indicateur pour les images etc... avoir un indicateur horloge,
> 7segment, Il faudrait égaleme,nt avoir des décorations que l'on puisse poser (avec differents styles) pour travailler
> notre design , Il faudrait également avoir plusieurs familles de design pour les boutons / voyants etc... (que l'on
> choisie en paramètres de l'item). […] Je me disait qu'il serait bien également d'avoir la possiblité de créer nos
> propres items et de les sauvegarder pour les ajouter à la liste des items dans une section dédiées (il faudrait du coup
> un designer d'item) cela peut être un peu lourd donc on pourrait voir à la fin sauf si tu estimes que l'on doit le faire
> en priorités. […]

Une de ses captures montre une barre choisie, son cadre jaune bien plus haut qu'elle ; une autre, la même barre posée sur
un tableur, mince au milieu de son cadre. L'annonce, à 17 h 08 :

> Je prends les éléments de l'UI designer. Je les livre en cinq fois, chaque fois sur la vue web, la face-avant et la
> fenêtre de bureau :
>
> 1. **Barre et réservoir** : la hauteur réglée change vraiment la barre, couleurs toutes faites selon le remplissage,
>    couvercle fermé. Le sens et les graduations existent déjà dans la fiche (« Sens », « Graduations »), mais on ne les
>    voit pas : la palette proposera une barre couchée et une barre debout.
> 2. **Indicateurs** : horloge, 7 segments, image.
> 3. **Fichiers** : le petit dossier au bout d'un champ de texte, qui ouvrira la boîte « Ouvrir » de Windows, et un
>    explorateur à poser sur la vue.
> 4. **Décorations** : traits, formes, cadres en relief.
> 5. **Familles de design** des boutons, voyants, interrupteurs et cadrans. Je vous montrerai des dessins avant de les
>    construire.
>
> Je commence par la barre. Si vous préférez un autre ordre, dites-le-moi.

Les dessins lui sont montrés à 17 h 13 : cinq familles — « Encre », celle d'aujourd'hui, et quatre brouillons, « Moderne »,
« Relief », « Pupitre », « Néon » —, chacune sur un bouton, un bouton lumineux, un interrupteur, des voyants, une
glissière, une barre, un réservoir, un cadran, un bouton rotatif, un champ. Avec eux, une carte, « Choisir la famille de
design d'un élément neuf, d'après l'image jointe » :

- « Moderne », conseillée : « Un élément neuf naît en Moderne. Vos vues et faces-avant déjà faites gardent leur dessin. »
- « Encre, comme aujourd'hui » : « Rien ne change d'office. Les autres familles se choisissent dans les paramètres. »
- « Relief » : « Un élément neuf naît en Relief, métal clair et volumes. Ce qui est déjà fait garde son dessin. »

Avec cette raison : « Elle va à tous les programmes. Dans tous les cas, chaque élément garde le choix des cinq familles
dans ses paramètres. » **Son choix, à 17 h 26 : « Moderne ».** Il vaut depuis le dernier de ces lots, les familles de
design (décisions 496 à 499 et 620 à 626) ; les éléments des autres étaient jusque-là dessinés comme avant.

Du même message, sur les vues de design ; `docs/interface.md` garde ce qui touche au reste de l'éditeur :

> Améliorer par exemple le design des face-avant car contrairement à la vue web on a pas de bandeau à gauche pour déposer
> des items (il faudrait uniformiser les vues de design dans la mesure du possible).

C'est fait, sans autre question (décisions 550 à 557).

**30 décembre, 17 h 04 (temps universel)** — dans le même message, plusieurs fenêtres :

> Il faudrait également pouvoir poser plusieurs ecran distinct à la façon d'un CVI (en plus des ecran/onglets), chaque
> ecran indépendant peut etre appeler et il faudrait gérer la possiblité de gérer des dépendance, par exemple un panel
> peut en dépendre d'un autre ou non (panel parent). pour mettre ça en place il faudra aussi pouvoir naviguer vers le
> bas sur les vue web et ui designer).

Une de ses captures montre l'onglet « Vue web » de `DemoVueTableur` : un panneau y est tombé sous la fenêtre du
programme, coupé par le bas de l'onglet, et rien ne permet de descendre jusqu'à lui. À 17 h 11, une carte, « Choisir où
s'affiche une fenêtre qui dépend d'une fenêtre parente » :

- « Dans son parent, comme CVI », conseillée : « Elle s'affiche à l'intérieur de la fenêtre parente, se déplace par son
  titre et se ferme avec elle. Sans parent, c'est une vraie fenêtre à part. »
- « À part, devant son parent » : « Chaque fenêtre est une vraie fenêtre du bureau et se ferme avec son parent. Sous
  Edge ou Chrome, rien ne garantit qu'elle reste devant lui. »
- « Au choix, fenêtre par fenêtre » : « Un réglage par fenêtre dit si elle s'affiche dans son parent ou à part. C'est le
  plus complet, et le plus long à faire. »

Avec cette raison : « C'est ce que fait un panel enfant de LabWindows/CVI, et le résultat est le même en vue web, en
fenêtre de bureau et en face-avant. » Et l'annonce, aussitôt après :

> Voici ce que je construis pour vos panels, en suivant le premier choix de la carte en attendant votre réponse.
>
> - **Plusieurs fenêtres dans une vue**, en plus des écrans et des onglets. Chacune a son titre, sa taille, ses éléments
>   et, si vous voulez, une fenêtre parente.
> - **Appelables** : le diagramme les affiche et les masque avec le nœud « Méthode ». Un bouton ou un menu peut aussi
>   les ouvrir.
> - **Une planche qui défile vers le bas et vers la droite** dans l'UI designer : le panneau de votre capture, posé sous
>   la fenêtre, redevient accessible.
>
> Je commence par la vue web et la fenêtre de bureau, la face-avant d'un VI vient ensuite.

**Son choix, à 17 h 26 : « Dans son parent, comme CVI ».** Le reste est choisi sans lui (décisions 500 à 520).

**31 décembre, 0 h 14 (temps universel)** — un élément de plus :

> Ah oui et parmis les elements à ajouter au UI designer j'ai oublié de mentionné un cadre "webviewer" si cela est
> possible, l'idée est d'afficher un contenue HTML/CSS/JS si possible dans un encadré (à voir si cela est faisable)

Répondu à 0 h 16 :

> Oui, c'est faisable, et je l'ajoute : un « Cadre web » à poser comme les autres éléments. Il montrera une page
> entière, avec son CSS et son JavaScript : un fichier du projet, une adresse, ou du HTML que votre diagramme écrit dans
> une variable.
>
> - **Vue web et face-avant** : oui, la page vit dans son cadre. Seule limite : certains sites publics interdisent qu'on
>   les affiche ainsi, et le cadre resterait vide.
> - **Fenêtre de bureau SDL** : pas directement, elle ne sait pas lire du HTML. J'y mettrai un bouton qui ouvre la page
>   dans votre navigateur. On pourrait aussi y intégrer Edge, sous Windows, par son composant WebView2 ; mais ces
>   programmes-là dépendraient d'un webviewer, ce que vous vouliez éviter. Dites-moi si vous le souhaitez quand même.
>
> […]
>
> Je le fais juste après les décorations, avant les familles de design.

**31 décembre, 1 h 03 (temps universel)** — dans la nuit, des popups :

> Ah oui et dans les blocs de code de la section IHM il serait bien de rajouter des blocs popup avec des popup pouvant
> contenir des checkbox, du texte des images, un bouton A (1) et un bouton B(0) (Au choix si 2 boutons etc...) dont on
> choisie le texte avec la possibilitée par exemple pour l'appel d'une popup checkbox de forcer à ce que tous soit cocher
> pour passer à la suite etc..., il faudrait aussi une popup prompt ou l'utilisateur saisie du texte etc... Il serait bien
> de diversifier les popup et leurs parametrages.

Une minute et demie plus tard, à 1 h 05 :

> Il faudrait également des popup ou on affichage seulement de l'information, d'ailleurs il faudrait pouvoir définir la
> nature de la popup pour afficher un logo et un style en fonction (neutre (defaults), Informations, warnings, erreurs
> etc...)

L'annonce, à 1 h 07 :

> Je m'y mets. La section IHM aura un groupe « Popup » avec cinq blocs :
>
> - **Popup** : un texte, une image si vous en câblez une, et aucun, un, deux ou trois boutons. C'est elle qui sert à
>   afficher seulement de l'information.
> - **Popup à cocher** : une liste de cases. Au choix : rien d'obligatoire, au moins une case, ou toutes cochées pour que
>   le bouton A s'active.
> - **Popup de saisie** : un texte, un nombre, un mot de passe ou plusieurs lignes, obligatoire ou non.
> - **Popup à choix** : une réponse parmi plusieurs.
> - **Notification** : une information dans un coin de la fenêtre pendant quelques secondes, sans arrêter le diagramme.
>
> Chacune aura une nature qui donne son logo et sa couleur : neutre (d'office), information, réussite, avertissement,
> erreur ou question. Vous choisirez le texte des boutons, et le bloc rendra 1 pour A et 0 pour B. Une popup pourra aussi
> se fermer seule après un délai.
>
> Elles s'ouvriront sur la face-avant, dans une vue web et dans la fenêtre de bureau. Les trois boîtes qui existent déjà
> dans la section Console (« Message », « Question », « Saisir une valeur ») passeront dans ce groupe, sans rien changer à
> vos diagrammes.
>
> Je garde pour la suite un formulaire à plusieurs champs et une barre de progression. S'il vous manque un type de popup,
> dites-le, je l'ajoute à ce lot.

Rien n'est revenu de lui pendant que le lot se faisait : ce que l'annonce ne disait pas est choisi sans lui (décisions 580
à 597).

**31 décembre, 9 h 38 (temps universel)** — un nom :

> Il faudrait également mettre à jour le nom de "Vue web" en IHM car celle-ci peut être du compiler ming maintenant et
> donc non une vue web

Répondu à 9 h 39 :

> Compris : « Vue web » devient « IHM » dans tout Filaire, puisque la même IHM s'ouvre dans le navigateur ou se compile
> en fenêtre de bureau.
>
> - L'onglet et la ligne sous le projet s'appelleront « IHM ».
> - Dans « IHM du programme », les choix seront « Aucune », « Face avant du VI principal » et « IHM du projet ».
> - Les menus, l'aide, les messages et le mode d'emploi suivront. Le mot « web » ne restera que là où l'on parle du
>   navigateur.
> - Vos projets s'ouvriront comme avant, rien ne change dans leurs fichiers.

**31 décembre, 17 h 16 (temps universel)** — ses éléments à lui, ce qui reste de sa demande du 30 décembre. Une image lui
est montrée avant de rien construire, en trois temps : « Vous le composez dans sa page » — une vanne, et « Le volet suit
une valeur », sa couleur selon « ouverte », son angle selon « position » — ; « Il entre dans votre palette », où « Mes
éléments » a une vanne, une pompe, une voie de mesure et « Nouvel élément » ; « Vous le posez : il suit vos variables »,
une pompe et deux vannes sur une conduite, la même voie de mesure posée deux fois, « Température » et « Pression ». Avec
elle, une carte, « Choisir ce que seront vos éléments personnels, d'après l'image jointe » :

- « Comme l'image, en deux lots », conseillée : « D'abord garder un groupe d'éléments et le reposer d'un geste ; puis des
  pièces dont la couleur, l'angle, la taille suivent une valeur. »
- « Un groupe enregistré, sans plus » : « Vous gardez ce que vous avez composé et le reposez d'un geste. Aucune pièce ne
  change avec une valeur. Un seul lot. »
- « D'abord les pièces animées » : « La vanne et la pompe de l'image d'abord, dans toute IHM ; « Mes éléments » vient
  après. »

Avec cette raison : « Le premier lot vous sert tout de suite, et sa page et sa palette servent au second. » Il lui est dit
aussi que ce qui est déjà posé garde son dessin quand le modèle change, et qu'un clic droit le met à jour. **Son choix, à
18 h 10 : « Comme l'image, en deux lots ».** Les deux sont faits le soir même ; ce que l'image ne montrait pas est choisi
sans lui (décisions 627 à 639 pour le premier, 643 à 649 pour le second).

## Ses idées et la feuille de route

**Ce qu'il a demandé, et qui est fait**
- Une face-avant par VI et par sous-VI : chaque entrée y est une commande, chaque sortie un indicateur (0.59).
- Basculer plutôt qu'une fenêtre volante : un onglet, un raccourci (Ctrl+E), une icône dans l'explorateur (0.59).
- Exécuter un VI ou un sous-VI seul depuis sa face-avant : le mode labo (0.59).
- L'action mécanique des boutons, les six de LabVIEW (0.59).
- Des graphes : déroulant, d'un tableau, XY, et le signal (0.60).
- Sur le VI principal, le choix d'afficher sa face-avant comme IHM du programme, et la zone d'affichage (0.61).
- Le mode de la fenêtre : agrandie, plein écran ; le contenu qui se redimensionne (0.62).
- Le choix de l'IHM d'un programme — aucune, la face-avant, une vue web — et une vue web écrite à la main, en HTML, CSS et
  JavaScript, liée aux variables (première étape du lot 6, après la 0.62).
- L'éditeur visuel de la vue web (« UI designer ») : un onglet « Vue web » où la fenêtre du programme se dessine — une
  palette, un canevas, des propriétés —, chaque élément lié à une variable du VI principal (deuxième étape du lot 6).
- Les variables globales du projet sur une IHM, la face-avant d'un VI comme la vue web (27 décembre, après son étude) :
  la fenêtre les règle et les montre, tous les VI du projet les lisent et les écrivent.
- Ce que l'on ajoute à la main à une vue, édité dans Filaire (lot 6, étape 3, première partie, 27 décembre) : sa feuille de
  style et son script, dans les sous-onglets « Style » et « Script » de l'onglet « Vue web », que le canevas applique ; la
  page et les fichiers d'une vue écrite à la main, dans les leurs. Et un thème pour la fenêtre d'une vue — clair, sombre,
  comme le système —, qu'il a choisi par carte le même jour, à 18 h 03.
- La fin de l'étape 3 du lot 6 (seconde partie, 27 décembre) : « Aperçu », la vue jouée sans compiler, avec son script,
  devant un programme simulé ; « Reprendre la page à la main », qui écrit le HTML de la vue une fois pour toutes ; créer
  une variable depuis la palette ; répartir les éléments ; l'ordre de tabulation.
- Plusieurs écrans dans une même fenêtre (27 décembre, sa réponse sur « plusieurs vues », à 18 h 18) : une vue a des
  écrans, la fenêtre du programme en montre un à la fois ; on en change par une barre d'écrans et des boutons d'écran que
  l'on pose où l'on veut, ou par une variable du diagramme — son choix par carte, à 18 h 36.
- Des éléments de plus pour une IHM, premier lot (28 décembre, sa demande de 20 h 26) : un cadran à aiguille, un bouton
  rotatif, une barre graduée, couchée ou debout, avec son repère et ses zones de couleur, un réservoir, un thermomètre, un
  grand afficheur, des interrupteurs à bascule et à levier, un bouton lumineux, un voyant carré — sur la face-avant d'un
  VI et dans une vue web. Dans `main` le 28 décembre à 23 h 11.
- Des éléments de plus pour une IHM, deuxième lot (la fin de sa demande du 28 décembre : « différentes action pour ranger
  les items sur les vues de l'IHM comme un aligner en X une selection d'item ») : aligner les éléments choisis sur six
  repères — les bords et les axes de ce qui les entoure —, les répartir, leur donner la même largeur ou la même hauteur,
  dans une vue web et sur la face-avant d'un VI ; centrer un élément seul dans la fenêtre ; le cadre de sélection de la
  face-avant. Dans `main` le 29 décembre à 11 h 05.
- Recevoir dans le diagramme ce que l'utilisateur fait dans une fenêtre, première des deux façons qu'il a choisies
  (28 décembre, sa demande de 20 h 26 et sa carte de 20 h 45) : la structure d'événements, « à la façon d'un labview » —
  la valeur d'une commande a changé, la fenêtre se ferme, le délai est écoulé —, pour la face-avant d'un VI exécuté
  seul, la fenêtre du programme et une vue web. Dans `main` le 29 décembre à 11 h 24.
- Une IHM de bureau, sans navigateur (27 décembre, 18 h 18 ; sa carte du 28 décembre, à 17 h 59) : la fenêtre d'une vue
  dessinée est celle du navigateur ou une fenêtre de bureau, que le programme ouvre et dessine lui-même, avec Dear ImGui
  sur SDL3. Le designer, le modèle et les variables sont les mêmes ; on passe de l'une à l'autre par un réglage de la
  fiche de la vue. Fait le 28 décembre ; dans `main` le 29 à 12 h 33.
- Pour cette fenêtre de bureau, ce que son message du 25 décembre demandait hors du plein écran : une fenêtre qu'on
  n'agrandit pas, qu'on ne ferme pas par sa croix tant que le diagramme tourne, qu'on ne déplace pas (sous Windows), qui
  reste au premier plan ; et son icône, dans la barre de titre et la barre des tâches.
- Dans cette fenêtre de bureau, ce qu'on fait arrive au diagramme comme depuis une page : ses gestes sont des événements
  pour les structures d'événements. Fait le 29 décembre, en réunissant les deux travaux dans la même pull request
  (décision 302) ; et ce que le diagramme écrit à un élément s'y voit (décision 303).
- Lire et écrire depuis le diagramme les réglages des éléments d'une IHM (28 décembre, sa demande de 20 h 26 : « l'équivalent
  d'un noeud de propriétés ») : le nœud « Propriétés », pour la face-avant et la vue web dessinée — une variable que
  l'IHM montre, un élément de la vue, un décor, et les réglages de sa fiche, lus ou écrits pendant que le programme
  tourne. Une constante câblée sur un choix ou une couleur en propose les valeurs, ce qu'il demandait le 11 décembre.
  Dans `main` le 29 décembre à 13 h 08 ; essayé chez lui le même jour.
- Ses retours sur ce nœud (29 décembre, 13 h 24) : un ID pour chaque élément d'une IHM, donné d'office et modifiable ;
  des libellés courts ; une croix à côté de chaque ligne ; un bloc réduit à l'ID de sa cible, dont l'onglet dit par sa
  couleur et son pictogramme s'il vise une variable ou un décor. Dans `main` le 29 décembre à 15 h 58.
- Des éléments de plus pour une IHM, troisième lot (« pouvoir parametres les différents controles (polices, style,
  bordures, couleurs, dimmed, invisible etc...) ») : l'état de chaque élément — grisé, invisible — et son apparence —
  ses lettres, son fond, sa bordure —, dans une vue web et sur la face-avant d'un VI, pour un élément ou pour plusieurs
  éléments choisis. Dans `main` le 29 décembre à 14 h 49, comme les deux qui suivent.
- Des éléments de plus pour une IHM, quatrième lot, pour la vue web (« des tab ou l'on a des onglets du contenus »,
  « plusieurs panels dans une vue aussi à la façon d'un labwindows/CVI ») : un panneau et des onglets, où l'on pose
  d'autres éléments ; la barre d'onglets en haut, en bas, sur un côté ou cachée ; une variable du diagramme qui dit
  l'onglet montré (29 décembre).
- Le même quatrième lot sur la face-avant d'un VI (« l'idéal serait que tous cela soit sur les differents types
  d'IHM ») : un panneau et des onglets au clic droit sur la feuille, où l'on dépose les commandes, les indicateurs et
  les décors ; une variable que la face-avant montre dit l'onglet montré ; la fenêtre du programme, quand la face-avant
  est son IHM, les montre avec ce qu'ils contiennent (29 décembre).
- Des éléments de plus pour une IHM, cinquième lot, pour la vue web (« il faudrait également pouvoir mettre un
  menuBar(et pouvoir choisir de le mettre en haut, sur le coté etc...) ») : une barre de menus que l'on colle à un bord
  de la fenêtre — en haut, en bas, à gauche, à droite —, ses menus, leurs articles et leurs séparateurs, et une variable
  de texte du diagramme qui reçoit le nom de l'article choisi (29 décembre).
- La même barre de menus sur la face-avant d'un VI, collée au bord de la fenêtre du programme quand cette face-avant est
  son IHM, ou au bord d'un panneau, d'onglets (29 décembre).
- Des éléments de plus pour une IHM, sixième lot (« un tableurs, des tree ») : un tableur pour les tableaux, les
  matrices et les dictionnaires du diagramme, dont on règle les cases et les lignes ; un arbre pour choisir un nom parmi
  des branches, dessinées dans l'éditeur ou données en marche. Dans une vue web et sur la face-avant d'un VI
  (29 décembre).
- Recevoir dans le diagramme ce que l'utilisateur fait dans une fenêtre, seconde des deux façons qu'il a choisies (28
  décembre, sa demande de 20 h 26 : « associer une fonction de callback (un VI) au déclenchement d'un action sur le
  controle ») : les VI de rappel, comme les fonctions de rappel de LabWindows/CVI, pour l'événement « la valeur a
  changé », sur la face-avant et dans une vue web dessinée, sa fenêtre de bureau comprise. Dans `main` le 29 décembre à
  20 h 52. Puis, pour les deux façons, les gestes sur un élément : un clic, un double clic, une touche, le clavier qui y
  vient ou s'en va (29 décembre).
- La suite des éléments d'une IHM, premier lot (30 décembre, sa demande de 17 h 04) : une barre et une glissière « horizontal
  ou vertical » dès la palette, la barre déjà graduée ; « choisir un jeu de couleur en fonction du remplissage » ; « un
  couvercle fermer au reservoir » ; « changer la hauteur d'une barre », et de tout élément, pour de bon.
- Plusieurs fenêtres dans une IHM (30 décembre, le même message) : « plusieurs ecran distinct à la façon d'un CVI (en
  plus des ecran/onglets) », chacun « indépendant » et qui « peut etre appeler », un panel qui « peut en dépendre d'un
  autre ou non (panel parent) » ; et « naviguer vers le bas sur les vue web et ui designer ».
- La suite des éléments d'une IHM, deuxième lot (30 décembre, la même demande) : « un indicateur pour les images », « un
  indicateur horloge, 7segment », dans une vue web, sur la face-avant d'un VI et dans la fenêtre de bureau.
- La suite des éléments d'une IHM, troisième lot (30 décembre, la même demande) : « pouvoir poser un file browser et/ou
  ajouter à une barre de texte en paramètre (petit icone folder ou autre sur le coté) » — les deux, aux mêmes endroits.
- Des popups sur le diagramme (31 décembre, ses messages de 1 h 03 et 1 h 05) : « des popup pouvant contenir des checkbox, du
  texte des images, un bouton A (1) et un bouton B(0) », « forcer à ce que tous soit cocher pour passer à la suite », « une
  popup prompt ou l'utilisateur saisie du texte », « des popup ou on affichage seulement de l'information », et leur nature,
  « pour afficher un logo et un style en fonction ».
- La suite des éléments d'une IHM, quatrième lot (31 décembre, la même demande) : « des décorations que l'on puisse
  poser (avec differents styles) pour travailler notre design », dans une vue web, sur la face-avant d'un VI et dans la
  fenêtre de bureau.
- La suite des éléments d'une IHM, cinquième lot (31 décembre, son message de 0 h 14) : « un cadre "webviewer" si cela
  est possible », dans une vue web et sur la face-avant d'un VI ; dans la fenêtre de bureau, un bouton qui ouvre la page
  dans le navigateur. Y mettre Edge lui a été proposé, avec ce que cela coûte ; il n'en a rien dit.
- La suite des éléments d'une IHM, sixième lot (31 décembre, la même demande) : « plusieurs familles de design pour les
  boutons / voyants etc... (que l'on choisie en paramètres de l'item) », aux mêmes endroits ; un élément neuf naît en «
  Moderne », son choix du 30 décembre.
- La suite des éléments d'une IHM, septième lot (31 décembre, la même demande, et son choix de 18 h 10) : « créer nos
  propres items et de les sauvegarder pour les ajouter à la liste des items dans une section dédiées (il faudrait du coup
  un designer d'item) ». Le premier de deux lots : garder un groupe, le reposer, le composer dans sa page.
- « Vue web » s'appelle « IHM » (31 décembre, son message de 9 h 38), partout où l'on lit.

**Ce qu'il a demandé, et qui reste**
- Une fenêtre qu'on ne déplace pas, qu'on n'agrandit pas, qu'on ne ferme pas par sa croix, hors du plein écran (lot 2) :
  fait le 28 décembre pour la fenêtre de bureau d'une vue dessinée ; reste pour la fenêtre du navigateur — celle d'une
  face-avant, d'une vue web —, qui ne le permet pas.
- Des vues au choix, dans un même programme : il verra « à l'usage » (27 décembre, 18 h 18). Rien n'en est écrit.
  Plusieurs fenêtres à la fois, qu'il laissait alors pour plus tard, sont faites depuis le 30 décembre.
- De la fenêtre de bureau, ce que le lot du 28 décembre laisse : la compiler avec MSVC ; ce qui ne vit que dans un
  navigateur (la feuille de style et le script de la vue, les blocs de HTML) ; l'icône dans le fichier de l'exécutable.
  Et ce que son message du 28 décembre, à 20 h 26, demande pour « les differents types d'IHM » : les huit formes du
  premier lot y sont dessinées, puis l'état et l'apparence d'un élément, les panneaux, les onglets, la barre de menus,
  le tableur et l'arbre (29 décembre) ; ce que les lots suivants ajouteront au modèle reste à y dessiner à mesure.
- De sa demande du 30 décembre, 17 h 04, et de son choix du 31 à 18 h 10 : le second lot de ses éléments à lui, « des
  pièces dont la couleur, l'angle, la taille suivent une valeur » (décision 639).
- De sa demande du 28 décembre, les six lots d'éléments annoncés ce jour-là, dans un ordre qui n'est pas le sien, sont
  faits dans la vue web, dans la fenêtre de bureau et, pour ce qui la concerne, sur la face-avant. Le panneau que l'on
  déplace ou que l'on détache pendant l'exécution, et l'article de menu qui agit comme un bouton, ne sont pas demandés :
  ses réponses du 29 décembre, 10 h 36 et 10 h 37, ont choisi la zone fixe et le nom écrit dans une variable.
  Et, de la même demande, les nœuds de propriétés et de méthodes (« invoke nodes »), les VI de rappel et la boucle
  d'événements sont faits, pour ce qu'un élément règle comme pour ce qu'on y fait — le clic, la touche, le focus.

**Ce que la feuille de route du 9 décembre contenait, et que ses messages ne reprenaient pas**
- Les nœuds de propriété, avec les valeurs proposées à la constante câblée (demande du 11 décembre) ; la structure
  d'événements (lot 4). Son message du 28 décembre reprend l'un et l'autre, et les deux sont faits.
- Les variables globales du projet sur une face-avant (faites le 27 décembre, avec celles de la vue web) ; les sondes sur
  les fils ; l'apparence des blocs VI.

**Ce qui n'était dans aucun des deux, et s'est imposé en faisant**
- Les valeurs par défaut, les bornes de saisie, le format et l'unité d'un nombre (0.59).
- Pour une IHM, qui n'a plus de console : les boîtes de dialogue, ce que fait la fermeture de la fenêtre,
  où se dit l'erreur que rien n'attrape (0.61) ; le choix d'un fichier (lot 3).

## Ce qui est décidé

Par carte, le 23 décembre vers 23 h 24 :

1. **La fenêtre de l'IHM : Edge ou Chrome en mode application**, comme la fenêtre de Filaire (0.13). Le programme
   sert lui-même sa page sur un port local ; même rendu que dans l'éditeur.
2. **Les graphes : des tableaux, plus un type « signal ».** Pas de type « graphe » à part.
3. **L'IHM d'un programme est au choix** : aucune, la face-avant de son VI principal, ou une vue web.

Tranché en faisant la 0.60, et dit à la livraison :

4. **Un graphe est une forme d'indicateur**, comme l'afficheur ou la liste. Aucun format nouveau.
5. **Le signal est un cluster du projet** (« Signal » : `Y`, `t0`, `dt`), que le graphe reconnaît à ses champs ;
   ce n'est pas un type de base. Les blocs de la famille Signal prennent et rendent toujours des tableaux.
   Conseil donné le 25 décembre : le laisser ainsi ; y gagner, le pas qui voyage avec les valeurs (dix des vingt blocs
   `sig.*` ont une entrée `fe` à câbler à part) ; y perdre, un lot entier et un type figé. Sa réaction n'est pas connue.
6. **La trace d'un graphe déroulant est dans le programme** : chaque écriture y est gardée et rendue avec l'état.
7. **L'éditeur dessine lui-même** ses graphes (un canevas, sans bibliothèque) : le même dessin sert dans la fenêtre
   du programme.

Tranché en faisant la 0.61, et dit à la livraison :

8. **La zone est un seul cadre** posé sur la face-avant : ce qui est dedans se voit dans la fenêtre, ce qui est
   tout entier dehors reste pour le labo.
9. **Fermer la fenêtre arrête le programme**, d'office ; au choix, une commande booléenne passe à vrai et le diagramme
   a dix secondes pour finir.
10. **À la fin du diagramme, la fenêtre reste** sur les résultats, d'office ; au choix, elle se ferme.
    Sur une erreur que rien n'attrape, elle reste toujours, et montre l'erreur.
11. **Les boîtes de dialogue sont des blocs** : dans la fenêtre d'un programme à IHM, sur la face-avant de l'éditeur
    en mode labo, dans la console sinon. Dans un programme à IHM, les demandes de la console deviennent des boîtes.
12. **Le programme à IHM est un seul exe** : la page est dans l'exécutable ; il lui faut Edge ou Chrome sur le poste.
13. **Comment le programme sait que sa fenêtre est fermée** : l'au revoir de sa page, ou l'arrêt du navigateur
    qu'il a lancé suivi de douze secondes sans nouvelles. Une page qui se tait n'est pas une page partie.

Tranché en faisant la 0.62, et dit à la livraison :

14. **Le plein écran est le mode kiosque du navigateur** : c'est lui qui retire la barre de titre et la croix.
15. **À l'échelle : la zone entière est agrandie ou réduite, ses proportions gardées.** Les éléments ne se réarrangent
    pas ; une mise en page qui s'adapte à la forme de la fenêtre serait un autre réglage, à voir avec la vue web.
16. **À sa taille, la zone est au centre** d'une fenêtre plus grande qu'elle.

Par carte, le 26 décembre :

17. **Pour une vue web, c'est le modèle du designer qui fait foi**, non le HTML sur le disque. Le designer enregistre un
    fichier neutre (`vue.ihm.json`) ; on y ajoute du CSS, du JavaScript et des blocs de HTML. Une page reprise à la main ne
    revient pas dans le designer ; une IHM SDL reste possible à partir du même modèle.

Tranché en faisant la première étape de la vue web, et dit à la livraison :

18. **Le choix de l'IHM est dans le projet** (`"ihm"` de `project.json`), et se fait par le menu du projet ou à sa création.
    Sans la clé, rien ne change : la case « IHM du programme » de la face-avant du VI principal fait foi, comme depuis la
    0.61 ; la cocher dans un projet à vue web, c'est revenir à la face-avant. Changer d'IHM ne supprime jamais rien.
19. **Les liaisons d'une vue sont celles d'une face-avant** : les entrées du VI principal sont des commandes, ses sorties des
    indicateurs, d'office ; seule une variable locale se déclare dans le modèle (`vars`), avec son rôle. Le document de
    conception voulait que le modèle nomme toutes les variables que la page lit et règle : le programme n'en a pas besoin
    pour les entrées et les sorties, que la variante du VI prend déjà toutes en commandes et en indicateurs, et cela aurait
    fait deux listes à tenir d'accord.
20. **La vue est dans l'exécutable** : ses fichiers y sont compilés, huit mégaoctets au plus. Changer la page demande de
    recompiler.
21. **`filaire.js` vient du programme**, non du dossier de la vue : la page ne le copie pas, et il suit la version de l'outil.
    Ses fonctions ont des noms français sans accent (`lire`, `ecrire`, `ecouter`) ; une variable se nomme par son nom.
22. **Ce que le diagramme demande se montre sans que la page ait rien à écrire** : les boîtes de dialogue, les demandes de
    la console, l'erreur que rien n'attrape — par `filaire.js`, avec un habillage que la feuille de style de la page ne
    déforme pas.

Par sa réponse du 26 décembre, 17 h 44 :

23. **Une seule vue par programme, pour commencer.** Plusieurs : « à étudier ».
24. **Des positions en pixels, mises à l'échelle de la fenêtre** : « Oui cela me convient ». C'est le réglage « À l'échelle de
    la fenêtre » de la 0.62 (décision 15), que la vue dessinée reprend ; une vue neuve le porte d'office.

Tranché en faisant la deuxième étape de la vue web, et dit à la livraison :

25. **Une vue neuve est dessinée.** « Vue web » crée un modèle vide, que l'onglet « Vue web » remplit ; il n'y a plus de page
    de départ à écrire. Une vue qui a déjà sa page écrite à la main la garde : rien n'est converti.
26. **Dessinée ou écrite à la main, c'est le modèle qui le dit** : sans `page`, le programme dessine ses éléments ; avec
    `page`, il sert cette page, et les éléments restent dans le modèle, pour y revenir. Le choix est dans la fiche de la vue.
27. **Le programme dessine le modèle lui-même**, avec le code qui dessine une face-avant : aucun HTML n'est écrit dans le
    dossier de la vue. Ce que l'outil ajoute pour cela est servi sous `filaire/`, un nom réservé.
28. **Ce que l'on ajoute à la main s'accroche aux noms des éléments** : chacun porte le sien (`#consigne`), et `perso.css`
    puis `perso.js`, rangés dans le dossier de la vue, sont chargés une fois la vue dessinée.
29. **Ce qui ne va pas, et à quel point.** Une variable que le VI principal n'a plus : une erreur, le programme ne se
    construit pas. Un élément lié à rien : un avertissement, il est dessiné et ne fait rien. Une forme qui ne convient pas au
    type de sa variable : un avertissement, l'élément prend la forme d'office, que sa fiche propose de garder.
30. **Plusieurs éléments peuvent montrer la même variable** — une glissière et un champ pour la même consigne —, tous dans
    le même rôle.
31. **Une variable glissée sur un élément ne le lie que s'il n'a pas encore la sienne** ; ailleurs, elle pose un élément de
    plus. Changer la variable d'un élément se fait dans sa fiche.
32. **Le canevas montre la vue telle que le programme la dessinera, aux valeurs près** — mais sans `perso.css` ni `perso.js`,
    et un bloc de HTML y est inerte (ni script, ni fichier chargé) : le canevas est une page de l'éditeur.
    *Changé le 27 décembre : le canevas applique `perso.css` (décisions 50 et 51).*
33. **Un cadre reste derrière** les éléments qu'il entoure, où qu'il soit dans la liste.
34. **Une vue à l'échelle ne défile jamais** : elle tient dans sa fenêtre, quelle qu'en soit la forme.
35. **À la fin du diagramme, la vue le dit** (« Programme terminé ») et ses commandes ne répondent plus, comme sur une
    face-avant ; sauf si la fenêtre se ferme, ou si elle montre l'erreur du programme.

Tranché en reprenant la nouvelle interface de l'éditeur — la barre de menus, le thème sombre (`docs/interface.md`) —,
dans la nuit du 26 au 27 décembre, et dit à la livraison :

36. **Dans l'éditeur, l'onglet « Vue web » suit le thème**, comme la face-avant ; la fenêtre du programme reste claire,
    c'est la règle de l'interface. En thème sombre, le canevas montre donc les éléments à leur place et à leur taille,
    mais pas dans les couleurs que la fenêtre aura.
    *Changé le 27 décembre : l'onglet suit toujours le thème de l'éditeur, mais le canevas montre celui de la vue
    (décision 52).*
37. **Le menu « Édition » agit sur ce que l'onglet montre.** Sur la vue, il coupe, copie, colle, duplique, choisit tout et
    supprime ses éléments, et il range les commandes de la barre de l'onglet — « Mettre devant », « Mettre derrière »,
    « Aligner », « Poser les entrées et les sorties » —, qui ne sont au menu que là.

Par carte, le 27 décembre à 1 h 17 (temps universel) :

38. **Les variables globales du projet se lient aux IHM, avant l'étape 3 de la vue web** : « Un lot à part, pour la
    face-avant et la vue web ».

Tranché en faisant ce lot, d'après l'étude qu'il avait lue, et dit à la livraison :

39. **Sur une IHM, une globale est une commande ou un indicateur pour tout le projet.** En commande, la fenêtre la règle et
    tous les VI lisent ce réglage ; en indicateur, elle montre ce que les VI y écrivent. Chaque lecture et chaque écriture
    passe sous le verrou de l'IHM, dans le VI principal comme dans un sous-VI ou une tâche ; un graphe déroulant reçoit
    chacune de ses écritures.
40. **Son rôle se choisit là où on la pose**, comme celui d'une variable locale : par le clic droit de la face-avant, puis
    dans la fiche de l'élément ; dans la fiche de l'élément d'une vue. Une face-avant a un élément par globale ; une vue
    peut en avoir plusieurs, tous dans le même rôle. **Une constante est toujours un indicateur.**
41. **Pas de bouton armé sur une globale : il commute.** Un bouton armé revient à faux dès que le diagramme l'a lu, et
    plusieurs VI lisent une globale : le premier désarmerait le bouton pour les autres. La fiche ne propose que les
    commutations ; un élément réglé pour s'armer commute, et l'analyse le signale ; le programme refuse l'armement.
42. **Une globale que la fenêtre règle et que le diagramme écrit est signalée**, par un avertissement : l'écriture du
    diagramme remplace le réglage. Rien n'est refusé : un diagramme peut remettre une commande à zéro.
43. **Les types sont ceux qui vont déjà sur une IHM.** Une file d'attente, une référence ne s'y posent pas.
44. **Sans IHM, rien ne change** : un programme console, une DLL, une bibliothèque statique, `--sans-ihm` gardent des
    globales ordinaires, et leur code généré est le même à l'octet près.
45. **Sur une face-avant, ce qui ne va pas est un avertissement du VI**, et l'élément est ignoré : une globale que le projet
    n'a plus, un type qui ne se montre pas. Le VI reste exécutable. **Dans une vue, c'est une erreur**, comme pour une
    variable du VI principal : la vue est le programme lui-même.
46. **Une globale montrée ne se supprime pas** : la page « Variables globales » le refuse tant qu'une face-avant ou la vue
    web la montre, et dit où. Un VI venu d'ailleurs, qui montre une globale que le projet n'a pas, est corrigé à
    l'ouverture, et reste à enregistrer. Choisi sans lui : l'autre voie était de retirer l'élément en silence.
47. **Une vue nomme une globale comme une variable du VI principal** — par un élément, par ce qu'un graphe trace en plus,
    par « vars », par sa commande d'arrêt. À nom égal, la variable du VI principal l'emporte.
48. **Le format des VI passe à 45** pour ceux dont la face-avant montre une globale, et pour eux seuls ; le modèle d'une vue
    reste au format 2.

Tranché en faisant la première partie de l'étape 3, le 27 décembre, et dit à la livraison :

49. **La feuille de style et le script d'une vue s'écrivent dans son onglet**, dans deux sous-onglets, « Style »
    (`perso.css`) et « Script » (`perso.js`), à côté de « Dessin » ; une vue écrite à la main y a « Page » et les autres
    textes de son dossier. Ils sont enregistrés avec la vue, d'un seul Ctrl+S, et avant chaque compilation.
50. **Le canevas applique la feuille de style de la vue**, à mesure qu'on l'écrit, dans un arbre à part de la page de
    l'éditeur : elle habille la vue comme dans le programme, et aucune de ses règles n'atteint l'éditeur. Il ne joue pas la
    vue : aucun script n'y tourne — c'est l'affaire d'« Aperçu », dans la seconde partie. Trois approximations, dites dans
    l'aide : `vw`, `vh` et `@media` y mesurent la fenêtre de l'éditeur ; `rem`, sa police ; une police déclarée par
    `@font-face` n'y est pas chargée.
51. **Le canevas ne charge rien d'ailleurs que du dossier de la vue, et un bloc de HTML y reste inerte.** Un projet se
    reçoit d'un autre : ouvrir sa vue ne doit rien pouvoir faire de l'éditeur. Une déclaration qui nomme une adresse
    d'ailleurs — une image sur le réseau — n'est pas appliquée sur le canevas ; la fenêtre du programme, elle, la montre.
    Choisi sans lui.
52. **Le canevas montre le thème de la vue**, non celui de l'éditeur : une vue sombre se dessine sombre dans un éditeur
    clair, et l'inverse. Le reste de l'onglet — la palette, la barre, la fiche — suit l'éditeur.
53. **Le thème d'une vue : clair, sombre, ou comme le système** de la machine où le programme tourne — le premier choix de
    la carte, construit en attendant sa réponse, et qu'il a pris le 27 décembre à 18 h 03. Il se règle dans la fiche de la
    vue (`window.theme` : rien, `dark`, `system`). Une vue claire ne change en rien : son programme sert la même page
    qu'avant, à l'octet près.
54. **Les couleurs d'un thème s'ajustent dans la feuille de style de la vue, par des variables** — sous `:root` celles du
    thème clair, sous `:root[data-theme="dark"]` celles du sombre. Ce sont les variables de l'éditeur, dont la vue prend
    les deux palettes ; « Style » en propose quinze, avec ce que chacune colore.
55. **Une page écrite à la main reste telle qu'elle est écrite** : c'est `filaire.js` qui lui donne le thème, en posant
    `data-theme="dark"` sur sa balise `<html>` et en l'en prévenant (`filaire-theme`) ; les boîtes de dialogue du
    programme suivent. Sa feuille de style en fait ce qu'elle veut.
56. **L'éditeur de code d'un texte de vue connaît la vue** : il propose ses éléments, ses variables, les fonctions de
    `filaire`, et signale une variable que la vue ne lie pas. Ajouté sans qu'il le demande.

Tranché en faisant la seconde partie de l'étape 3, le 27 décembre, sans lui, et dit à la livraison :

57. **« Aperçu » joue la vraie page de la vue, devant un programme simulé.** Un sous-onglet de plus, à côté de « Dessin »,
    « Style » et « Script » : la page que le programme servirait — ses éléments, sa feuille de style, son script —, telle
    qu'elle est dans l'éditeur, enregistrée ou non, sans rien compiler. Une vue écrite à la main a le même aperçu.
58. **Le programme simulé se règle à la main, ou varie tout seul.** À gauche de la page : les indicateurs, qu'on règle
    comme sur une face-avant ou qu'on laisse varier pour voir la page vivre ; les commandes, où se lit ce que la page a
    réglé ; un journal de ce que la page a demandé, de ce qui lui a été refusé et de ses erreurs de script. « Finir le
    diagramme », et la commande d'arrêt de la vue, montrent ce que la page fait à la fin.
59. **L'aperçu ne joue pas le diagramme**, ni ses boîtes de dialogue : rien n'y calcule. C'est la page qu'on essaie, pas
    le programme ; « Exécuter » reste là pour le tout.
60. **La page de l'aperçu ne peut rien de l'éditeur.** Elle est servie à une autre adresse de la machine, dans un cadre
    qui ne lui laisse ouvrir ni fenêtre ni boîte du navigateur, et elle ne commande rien à l'éditeur : quand elle a le
    clavier, Ctrl+S n'enregistre pas la vue — le journal le dit — et F5 ne recharge qu'elle. Un projet se reçoit d'un autre.
    Elle ne peut pas non plus le figer : le navigateur lui donne un processus à elle, et un script qui y tourne sans fin
    ne fige qu'elle. Le journal dit alors qu'elle ne répond plus ; l'éditeur, lui, répond, et rien n'y est perdu.
61. **Changer la vue relance l'aperçu, l'enregistrer ne le relance pas.**
62. **« Reprendre la page à la main » écrit une page qui garde les éléments de Filaire.** Le décor — textes, cadres,
    images, blocs de HTML — y est en HTML ordinaire ; chaque élément lié à une variable y est une boîte d'une ligne, à sa
    place, qui dit ce qu'elle montre (`data-filaire`), et que le programme habille comme il dessinait la vue. La page
    tient sur un écran, et se retouche : une boîte se déplace, se copie, se retire, se remplace par son propre HTML. Tout
    écrire en HTML et en JavaScript — chaque champ, chaque graphe — aurait donné une page que personne ne retouche.
63. **La page est écrite une fois pour toutes, et aussitôt** : une boîte dit d'abord ce qui va l'être, puis `index.html`
    est dans le dossier de la vue. Filaire ne la récrit plus. Le dessin est gardé, « Dessinée ici » y revient sans rien
    reprendre de la page — une page reprise ne revient pas dans le designer (décision 17) —, et reprendre la page une
    seconde fois remplace le fichier, après l'avoir dit.
64. **Ce que la reprise laisse de côté, et le dit** : le script d'un bloc de HTML, qui ne s'exécutait pas dans la
    fenêtre ; un élément posé hors de la fenêtre reste dans la page, caché.
65. **Une page écrite à la main, de bout en bout, peut poser des éléments de Filaire** de la même façon : il lui suffit de
    charger `filaire/js/vue.js`. Ce qu'une boîte dit de travers se lit dans la console, et dans le journal de l'aperçu.
66. **« Créer une variable », dans la palette, crée une variable locale du VI principal**, avec son accès posé sur le
    diagramme — une écriture pour un indicateur, une lecture pour une commande —, et pose son élément. Ni une entrée ni
    une sortie, qui changeraient ce que le VI attend de ses appelants ; ni une globale, qui se déclare dans sa page.
67. **Le VI principal n'est pas enregistré par cette commande** : il s'ouvre, modifié, et l'accès reste à câbler.
68. **« Répartir en largeur », « Répartir en hauteur »** : trois éléments choisis au moins ; les deux du bout restent, les
    autres se rangent entre eux, le même vide entre deux voisins.
69. **L'ordre de tabulation est un rang par commande**, donné au clic (« Tabulation », dans la barre : une pastille par
    commande), d'après la position, ou dans la fiche. Sans rang, la touche Tab suit l'ordre du dessin, comme avant ; les
    commandes qui ont un rang passent d'abord. Seuls une commande et un bloc de HTML en ont un.
70. **« D'après la position » lit comme on lit** : par rangées, de gauche à droite, un cadre après l'autre.

Les écrans d'une vue web, le 27 décembre. Tranché avec lui :

71. **Plusieurs vues : d'abord plusieurs écrans dans une même fenêtre** (son message de 18 h 18). Une vue a des écrans ;
    la fenêtre du programme en montre un à la fois, le premier au départ. Plusieurs fenêtres à la fois et des vues au
    choix ne sont pas faites : il verra « à l'usage ». (Plusieurs fenêtres le sont depuis le 30 décembre : décision 500.)
72. **On passe d'un écran à l'autre par ce que l'on pose** (sa carte de 18 h 36) : une barre d'écrans — un onglet par
    écran, en ligne ou en colonne — et des boutons d'écran — vers un écran nommé, vers le suivant, vers le précédent — ;
    et une variable du diagramme peut dire l'écran montré. Rien n'est posé d'office : une vue à écrans sans barre ni
    bouton ne change d'écran que par sa variable, ou par son script.

Tranché en les faisant, sans lui, et dit à la livraison :

73. **Un élément est sur un écran, ou sur tous.** « Tous les écrans » est ce qu'il faut à un titre, à une barre d'écrans,
    à un bouton d'arrêt. Il n'y a pas d'élément sur deux écrans parmi trois : il se copie.
74. **Un écran a un nom et un titre.** Le nom est celui que le modèle, la feuille de style et le script emploient
    (`reglages`), sous la règle des noms d'éléments ; le titre est ce qu'une barre d'écrans en écrit (« Réglages »), et
    le nom à défaut. L'ordre de la liste est celui des onglets ; le premier écran est celui du départ. Cent écrans au plus.
75. **Ce qui est caché vit encore.** Un élément d'un écran qu'on ne voit pas garde sa valeur et continue de la recevoir ;
    un graphe déroulant garde ses points, et les dessine tous quand son écran revient. Changer d'écran ne remet rien à
    zéro, et ne coûte rien au programme : il ne sait pas ce qui se voit, sauf par la variable de l'écran.
76. **La variable de l'écran montré : un nombre ou un texte, une commande ou un indicateur.** Un nombre est le rang de
    l'écran à partir de 0 ; un texte, son nom. En commande, la fenêtre la règle à chaque changement d'écran et suit ce
    que le diagramme y écrit : le diagramme sait toujours ce qui se voit, et peut en changer. En indicateur, seul le
    diagramme change l'écran : la barre et les boutons ne se cliquent pas tant qu'il tourne, et se libèrent à sa fin —
    c'est l'assistant en étapes du troisième choix de la carte, sans en faire un mode à part.
77. **Une valeur qui ne désigne aucun écran laisse la fenêtre où elle est** — un rang hors de la liste, un nom inconnu —,
    et la console de la page le dit. Au départ, une commande qui désigne un écran ouvre la fenêtre sur lui
    (`--ecran=mesures`) ; une commande qui n'en désigne aucun reçoit l'écran que la fenêtre montre.
78. **Un écran qui s'en va** : un bouton qu'on y tenait est relâché ; ce qui y avait le clavier le perd, sa saisie en
    cours validée ; le clavier n'est alors donné à rien, et la touche Tab qui suit prend le premier élément de l'écran
    montré dans l'ordre de tabulation.
79. **Dans l'éditeur, les onglets des écrans sont au-dessus du canevas**, qui montre un écran à la fois, avec ce qui est
    sur tous. Le premier « + Écran » fait de ce qui est dessiné l'« Écran 1 » — sauf une barre d'écrans, qui reste sur
    tous — et ouvre le second. Renommer, dupliquer, avancer ou reculer d'un rang dans la liste, retirer : au clic
    droit d'un onglet, dans la fiche de la vue, au menu « Édition ». Retirer un écran retire ses éléments, et Ctrl+Z
    les rend ; quand il n'en reste qu'un, la vue redevient une vue à un écran. Le canevas éteint ce que la fenêtre
    éteindra : « Précédent » sur le premier écran, « Suivant » sur le dernier, et, quand seul le diagramme choisit
    l'écran, tout ce qui mène à un autre.
80. **Le format 3 de `vue.ihm.json`**, pour une vue qui a des écrans ou de quoi en changer, et pour elle seule : une vue
    à un écran reste au format 2, que l'outil d'avant lit. Devant une vue à écrans, l'outil d'avant refuse en disant
    pourquoi, plutôt que d'en superposer tous les éléments dans une seule fenêtre.
81. **Une page écrite à la main nomme ses écrans elle-même** : `data-ecran` sur une balise la range sur un écran,
    `data-vers` sur une autre y mène, `filaire.afficher(nom)` en change par script, `filaire-ecran` le lui dit. « Reprendre
    la page à la main » écrit la page ainsi. La fiche de la vue garde la liste des écrans — leurs noms, leurs titres,
    leur ordre — et dit que c'est la page qui les nomme : renommer un écran dans la fiche ne récrit pas la page. Depuis
    le 31 décembre, ces noms sont en anglais — `data-screen`, `data-goto`, `filaire.showScreen(name)`, `filaire-screen` —,
    et ceux d'avant toujours lus (`docs/code-textuel.md`, décisions 19 à 21).
82. **L'aperçu joue les écrans** : la page y change d'écran comme dans le programme. Une variable de l'écran qui est un
    indicateur n'y varie pas d'office — la fenêtre changerait d'écran sans cesse — ; elle s'y règle à la main, et sa
    case « varie » fait défiler les écrans.
83. **Un exemple, `DemoVueEcrans`** : le banc de mesure sur trois écrans — « Réglages », « Mesures », « Relevés » —,
    avec sa barre d'écrans, ses boutons « Précédent » et « Suivant », et un diagramme qui ne mesure que sur « Mesures ».

Des éléments de plus pour une IHM, premier lot, le 28 décembre. Rien n'y est tranché avec lui : sa demande dit quoi
faire, et la carte sur l'ordre a été retirée. Tranché en le faisant, sans lui, et dit à la livraison :

84. **L'ordre des lots** : cadrans, barres et interrupteurs d'abord — ce que montre son image, et ce qui sert aussitôt
    aux trois IHM sans changer la structure du modèle — ; puis ranger, l'apparence et l'état, les onglets à contenu et
    les panneaux, la barre de menus, le tableur et l'arbre. Chaque lot est annoncé avant d'être écrit, avec ses
    questions.
85. **Huit formes de plus, et pas de sorte d'élément à part** : un cadran, un réservoir, un thermomètre et un grand
    afficheur sont des formes de l'indicateur d'un nombre, comme l'afficheur et la barre ; un bouton rotatif, une forme
    de sa commande, comme le champ et la glissière ; un interrupteur à bascule, un interrupteur à levier et un bouton
    lumineux, des formes de la commande d'un booléen. Elles se choisissent là où les autres se choisissent — « Forme »,
    dans la fiche ; le clic droit ; la palette d'une vue —, sur la face-avant d'un VI comme dans une vue web. Une barre
    et une glissière se dressent (« Sens : debout ») ; un voyant est rond ou carré.
86. **Une seule table dit les éléments** : `resources/ihm.elements.json` — chaque forme et chaque décor, son nom, les
    réglages qu'il a, ce que chacun vaut d'office, les formes qui conviennent à chaque sorte de type. Le cœur la lit,
    l'éditeur la reçoit de lui, et un essai la tient d'accord avec ce que l'éditeur dessine. C'est par elle que « les
    différents types d'IHM » ont les mêmes éléments : la fenêtre de bureau et les nœuds de propriétés, faits à part, la
    liront.
87. **Une échelle se gradue seule** : ses deux bouts sont toujours écrits, et le nombre de divisions est le premier,
    parmi cinq, quatre, six, trois et deux, qui donne des graduations rondes — de 0 à 100, cinq ; de 0 à 120, six ;
    de -50 à 50, quatre —, quatre à défaut : de 0 à 55, on lit 0, 13.8, 27.5, 41.3 et 55, comme sur son image.
    L'échelle d'un entier a des graduations entières tant qu'elle s'y prête : de 0 à 3, on lit 0, 1, 2 et 3, et non des
    demis qu'un entier ne prend jamais ; de 0 à 255, de 51 en 51. Celle qui ne se partage pas — de 0 à 23 — garde ses
    quatre divisions, et leurs décimales : « Divisions » y remédie.
    « Divisions » en impose un autre, de 1 à 50. De petits traits partagent chaque division en cinq, en quatre ou en
    deux ; entre des entiers, jamais moins d'une unité. De deux nombres qui se chevaucheraient le long d'une barre, le
    second s'efface, sauf aux deux bouts.
88. **Un nombre garde son point** : 13.8, et non 13,8 comme sur son image. Les éléments de Filaire écrivent tous leurs
    nombres ainsi — un champ, un afficheur, les axes d'un graphe —, et un cadran qui ferait autrement serait seul à le
    faire. La virgule, si elle vient, sera un réglage de tout l'affichage.
89. **Une zone de couleur commence à une valeur** et va jusqu'à la suivante, la dernière jusqu'en haut de l'échelle ;
    sous la première, l'élément garde sa couleur. Un cadran et un bouton rotatif en colorent leur arc. Une barre, un
    réservoir et un thermomètre en colorent ce qu'ils remplissent, tout entier, de la couleur de la zone où est la
    valeur : une barre qui passe son seuil devient rouge d'un coup, plutôt que de montrer des tranches.
90. **Le repère** est un trait en travers de l'échelle, à une valeur : un seuil, une consigne. Il ne colore rien :
    c'est une zone qui colore.
91. **Une couleur est un nom ou un code** : vert, rouge, orange, bleu — ceux des voyants, que chaque thème teint à sa
    façon — ou « #c00000 », qui reste la même dans les deux thèmes. « Couleur », dans la fiche, remplace la couleur du
    type pour ce que l'élément dessine ; sans elle, rien ne change à ce qui existait. Un voyant prend maintenant
    n'importe quelle couleur. Le reste de l'apparence — police, bordure, fond — est le lot 3.
92. **Une barre reste ce qu'elle était** : couchée, sans graduations tant qu'on ne les demande pas, sa valeur à côté
    d'elle. Les formes nouvelles sont graduées d'office. Aucune face-avant, aucune vue existante ne change d'aspect.
93. **Un bouton rotatif se tourne** en le tirant autour de son centre, d'un clic sur son échelle, ou au clavier : les
    flèches d'un pas, Page précédente et Page suivante de dix, Début et Fin aux bornes. Par l'ouverture du bas, on ne
    saute pas d'un bout de l'échelle à l'autre. Sa valeur part à chaque pas, comme celle d'une glissière ; réglé « à la
    validation », au relâchement.
94. **Un cadran montre, un bouton rotatif règle** : pas de cadran dont on tirerait l'aiguille. Une aiguille par cadran ;
    l'arc tourne de 240°, ouvert vers le bas, et ne se règle pas.
95. **Le format 4 de `vue.ihm.json`**, pour une vue qui se sert d'une forme nouvelle, et pour elle seule : l'outil
    d'avant la refuse en disant pourquoi, plutôt que d'en écarter les cadrans. Un réglage nouveau sur une forme
    ancienne — une barre debout, un voyant carré — ne monte pas le format : l'outil d'avant garde le réglage, et
    dessine la barre couchée.
96. **Le format des VI ne bouge pas** (45) : la forme d'un élément de face-avant est un mot que le cœur garde sans le
    lire. L'outil d'avant garde une forme nouvelle d'une face-avant telle qu'elle est écrite, et dessine à sa place la
    forme d'office du type : un afficheur pour un cadran, un champ pour un bouton rotatif, un bouton pour un interrupteur
    à bascule.
97. **Chaque forme nouvelle dit par quoi la remplacer** (« fallback », dans la table) : un cadran par une barre, un
    bouton rotatif par une glissière, une bascule par un interrupteur. C'est pour une IHM qui ne sait pas encore la
    dessiner — la fenêtre de bureau, à ses débuts.
98. **Un exemple, `DemoTableauDeBord`**, à l'image de la sienne : un moteur simulé, son régime sur un cadran dont la fin
    de l'arc est rouge, sa vitesse et sa température en grands chiffres, une barre à seuil, un réservoir, un bouton
    rotatif pour la consigne, un bouton lumineux, un interrupteur à bascule, un voyant carré ; sa fenêtre est sombre. La
    face-avant de son VI montre les mêmes variables autrement : un thermomètre, un interrupteur à levier.

La fenêtre de bureau d'une vue dessinée, le 28 décembre. Tranché avec lui :

99. **Une IHM de bureau, sans navigateur : Dear ImGui sur SDL3** (sa carte de 17 h 59). Le programme ouvre sa fenêtre et
    y dessine la vue lui-même : ni Edge, ni Chrome, ni serveur local. Ce sont les deux seules bibliothèques tierces de
    Filaire, qu'il a admises le 27 décembre à 18 h 18 pour ces programmes-là ; ni l'outil, ni un programme sans fenêtre de
    bureau n'en dépendent, et rien d'elles n'entre dans leur code.
100. **Le même designer, le même modèle, les mêmes variables** (sa carte). La fenêtre de bureau n'est pas une troisième
    IHM à côté de la face-avant et de la vue web : c'est un réglage de la vue dessinée — « Fenêtre : du navigateur, de
    bureau », dans la fiche de la vue (`window.kind`). On en change sans rien redessiner, et le format du modèle ne monte
    pas : une vue d'avant s'ouvre telle quelle ; l'outil d'avant lit une vue de bureau comme une vue web, et oublie le
    réglage s'il l'enregistre.

Annoncé le 28 décembre à 18 h 06, avant d'écrire, et resté sans réponse :

101. **La police est celle du système** : Segoe UI sous Windows, sa demi-grasse pour les libellés, Cascadia Mono ou
    Consolas pour les nombres. Le programme n'emporte pas de police : il reste petit, et sa fenêtre ressemble aux autres
    fenêtres du poste. Un caractère que la police du poste n'a pas ne s'y dessine pas.
102. **MinGW-w64 seulement, pas MSVC** : la SDL3 que Filaire livre est compilée pour MinGW-w64 (x86-64), g++ comme
    clang++. Devant MSVC, la compilation refuse d'une phrase qui dit quoi faire ; le code, lui, est généré.
103. **Ce qui ne vit que dans un navigateur reste propre à la fenêtre du navigateur** : la feuille de style et le script
    de la vue (`perso.css`, `perso.js`), un bloc de HTML, une image SVG, GIF ou WebP — la fenêtre de bureau lit le PNG,
    le BMP et le JPEG. L'éditeur le dit là où on le lit : une note dans la fiche de la vue, qui nomme ce que cette vue
    perd ; un avertissement dans l'onglet « Erreurs », qui n'empêche pas de compiler ; les sous-onglets « Style » et
    « Script », qui disent leur texte sans effet. Un cadre vide tient la place d'un bloc ou d'une image. Une vue dont
    la page est écrite à la main ne peut pas avoir de fenêtre de bureau : c'est une erreur, qui dit quoi choisir.
104. **Les bibliothèques sont dans un dossier `tiers/` du dépôt, à côté de l'outil** : SDL3 déjà compilée (4,2 Mo), Dear
    ImGui en sources. Elles ne sont pas embarquées dans `filaire.exe` comme ses autres ressources : le dossier doit le
    suivre. Sans lui, un programme à fenêtre de bureau ne se compile pas, et la compilation dit pourquoi ; tout le reste
    marche comme avant.

Tranché en le faisant, sans lui, et dit à la livraison :

105. **La fenêtre de bureau montre la vue comme la page la montre** : chaque élément à sa place et à sa taille, aux
    couleurs de l'éditeur, dans le thème que la vue demande ; les mêmes gestes, à la souris et au clavier ; le même ordre
    de tabulation ; les mêmes écrans (décisions 71 à 78) ; les mêmes boîtes de dialogue, dans la fenêtre ; la même
    fin — « Programme terminé », l'erreur en rouge ; les mêmes nombres, jusque dans l'arrondi de leurs décimales
    (2,5 sans décimale se lit « 3 » des deux côtés). Ce n'est pas la même image au pixel près : le texte est dessiné
    par une autre bibliothèque, dans une autre police. Ce qu'elle ne fait pas, et que la page fait : le menu d'un
    graphe (copier ses valeurs, exporter son image), sélectionner le texte d'un indicateur.
106. **Quatre réglages de plus dans la fiche de la vue, pour une fenêtre de bureau** — sa demande du 25 décembre :
    « Croix de la fenêtre » (inactive tant que le diagramme tourne), « Taille de la fenêtre » (fixe), « Déplacement »
    (reste où elle s'ouvre), « Premier plan » (toujours devant les autres). Le modèle ne garde un réglage que s'il
    s'écarte de l'ordinaire, et les garde tous quand on revient à la fenêtre du navigateur : on retrouve la fenêtre de
    bureau sans les refaire. « Au démarrage » vaut toujours : une fenêtre de taille fixe peut s'ouvrir agrandie ou en
    plein écran.
107. **La croix inactive ne l'est que tant que le diagramme tourne** : une fois qu'il a fini, elle ferme la fenêtre, quoi
    que la vue ait réglé — personne ne reste devant une fenêtre qui ne se ferme pas. Alt+F4 demande la même chose que la
    croix, et suit la même règle. Ce que le système demande au programme lui-même, et non à sa fenêtre, l'arrête
    toujours ; « Arrêter », dans l'éditeur, aussi.
108. **« Reste où elle s'ouvre » ne vaut que sous Windows**, et la fiche le dit : la fenêtre s'ouvre au milieu de
    l'écran, et sa barre de titre ne la tire plus. Ailleurs, c'est le gestionnaire de fenêtres qui déplace, sans rien
    demander au programme.
109. **L'icône de la fenêtre est `favicon.ico`, dans le dossier de la vue** — le fichier que la fenêtre du navigateur
    prend déjà. Elle est dans la barre de titre et dans la barre des tâches ; pas dans le fichier de l'exécutable, que
    l'explorateur de Windows montre donc sans elle : il y faudrait `windres`, que tout MinGW n'a pas.
110. **Fermer la fenêtre fait ce que fait la fenêtre du navigateur** : la commande d'arrêt de la vue passe à vrai, le
    diagramme a dix secondes pour finir et écrire ses sorties ; sans commande d'arrêt, ou passé ce délai, le programme
    s'arrête là. Ici le programme sait aussitôt que sa fenêtre se ferme : il n'attend plus l'au revoir d'une page.
111. **Une fenêtre qui ne peut pas s'ouvrir** — pas d'écran, pas de pilote — : le programme le dit, sur sa sortie d'erreur
    ou dans une boîte du système, et rend 3. Il ne tourne pas sans sa fenêtre : `--sans-ihm` donne le programme de
    console.
112. **Dear ImGui et le runtime de la fenêtre sont compilés une fois par poste et par compilateur**, puis gardés hors des
    projets (`%LOCALAPPDATA%\Filaire\Tiers`) : la première compilation d'un programme à fenêtre de bureau est plus
    longue — une quinzaine de secondes de plus sur la machine des essais, un peu plus d'une minute sur son PC Intel,
    sans doute davantage sur un PC qui émule son compilateur —, les suivantes non. Le programme tient toujours en un exe,
    sans DLL à côté de lui ; l'outil pose près de lui la notice des deux licences (`<programme>.licences.txt`), qu'elles
    demandent de joindre quand on le donne à quelqu'un.
113. **Une forme que la fenêtre de bureau ne dessine pas encore est montrée par celle qui la remplace** — convenu le
    28 décembre avec le lot qui ajoute des contrôles au designer, pour sa demande de 20 h 26 (décision 97). Ses huit
    premières formes sont arrivées dans `main` le soir même, avant cette fenêtre : elle montre une barre pour un cadran,
    un réservoir, un thermomètre ; un afficheur pour un grand afficheur ; une glissière pour un bouton rotatif ; un
    interrupteur pour un interrupteur à bascule ou à levier ; un bouton pour un bouton lumineux. La remplaçante se règle
    comme la forme remplacée : un bouton lumineux y commute à l'appui, il ne s'arme pas. Une barre et une glissière y
    restent couchées, une barre sans couleur à elle, graduations, repère ni zones ; un voyant carré, sa couleur écrite
    et la couleur d'un texte y sont dessinés. L'outil dit tout cela en avertissements, élément par élément, tant que le
    runtime ne dessine pas la forme ou le réglage ; le canevas et l'aperçu montrent la vue comme un navigateur. Un essai
    tient d'accord la table des éléments, ce que l'outil dit que la fenêtre dessine, et ce qu'elle dessine. **Dessiner
    ces huit formes et ces réglages dans la fenêtre de bureau est la suite de ce lot**, pas ce lot — faite le
    29 décembre : décisions 200 à 210.
114. **L'aperçu d'une vue à fenêtre de bureau reste joué dans un navigateur**, devant le programme simulé : il montre les
    mêmes éléments aux mêmes mesures, sans la feuille de style ni le script de la vue, que la fenêtre de bureau n'aura
    pas ; le canevas non plus ne les applique pas. « Exécuter » ouvre la vraie fenêtre. « Reprendre la page à la main »
    ne se propose pas : une page écrite à la main n'a pas de fenêtre de bureau. Et **un exemple, `DemoVueBureau`** : le
    banc de mesure de `DemoVueDessinee` dans une fenêtre de bureau, avec son icône, un interrupteur « Perturbation » et
    une barre qui montre l'écart.

La structure d'événements, le 28 décembre. Tranché avec lui, par sa carte de 20 h 45 :

115. **Le diagramme reçoit les événements de l'IHM des deux façons** : par une structure d'événements, à la façon de
    LabVIEW, et par des VI de rappel, à la façon de LabWindows/CVI. Les deux lisent la même file d'événements du
    programme.
116. **La structure d'événements d'abord**, les VI de rappel ensuite.

Tranché en la faisant, sans lui — proposé par l'étude, qu'il n'a pas commentée, ou décidé en écrivant le lot —, et dit à
la livraison :

117. **La structure avant le nœud « Propriétés ».** L'étude nomme « lot A » le nœud « Propriétés » et « lot B » les
    événements ; le lot B est parti le premier, parce qu'il ne dépend d'aucun autre travail — le nœud lit la table des
    éléments (décision 86), qui s'écrivait encore. Les VI de rappel (lot C) viennent après le nœud.
118. **Trois événements pour commencer** : « valeur changée » — l'utilisateur a réglé une commande —, « fenêtre
    fermée », « délai écoulé ». Ceux d'un élément — clic, double clic, touche, focus, souris — viendront avec les VI de
    rappel : ils demanderont aux pages de les annoncer, quand ces trois-là ne leur demandent rien.
119. **Seuls les gestes de l'utilisateur font un événement** : ni ce que le diagramme écrit dans une variable, ni les
    valeurs de départ. C'est la règle de LabVIEW, et elle évite qu'un cadre qui écrit sa propre commande se réveille
    lui-même. Un réglage qui redonne la même valeur est un événement tout de même : l'utilisateur a agi. Une valeur que
    le programme refuse n'en est pas un.
120. **Le programme fabrique l'événement là où la fenêtre écrit une valeur** (`userAssign`, dans le runtime) : aucune
    page n'a changé. La face-avant d'un VI exécuté seul, la fenêtre du programme, une vue web dessinée ou écrite à la
    main font leurs événements sans une ligne de plus ; la fenêtre de bureau n'aura que trois appels à faire.
121. **Une commande, c'est ce que l'IHM donne à régler** : une entrée du VI, une variable locale, une variable globale
    du projet. Une sortie du VI est un indicateur, une constante du projet ne se règle pas : ni l'une ni l'autre ne
    s'écoute, et l'analyse le refuse.
122. **Chaque structure a sa file, pour tout le programme** : inscrite avant `main`, elle retient un geste même quand la
    structure n'est pas en train d'attendre — entre deux tours de sa boucle, pendant un cadre long. Chaque structure
    reçoit son exemplaire de ce qu'elle traite ; ce que personne ne traite n'est gardé nulle part. Une file garde 4 096
    événements, et efface le plus ancien au-delà.
123. **Un événement n'a qu'un cadre dans une structure, et il n'y a pas de cadre par défaut** : un événement que la
    structure ne traite pas ne lui arrive pas. Coché dans un cadre, il quitte celui qui l'avait, et l'éditeur le dit ;
    l'analyse refuse un fichier écrit à la main qui le met dans deux. Une structure a d'un à 64 cadres.
124. **Dans un cadre, quatre données** : le nom de la commande réglée, sa valeur, celle qu'elle avait juste avant le
    geste, l'instant du geste — des millisecondes, sur le compteur du bloc « Compteur (ms) ». La valeur et la valeur
    d'avant ont le type des commandes du cadre : elles ne se lisent que dans un cadre dont les commandes ont toutes le
    même type. Filaire n'a pas de type qui porterait n'importe quelle valeur, et un cadre par type se lit mieux.
125. **« Le dernier changement seulement »** est un réglage par événement : si plusieurs changements d'une commande
    attendent, le cadre ne reçoit que le dernier, avec la valeur d'avant le premier. Pour une glissière que l'on fait
    courir ; d'office, chaque changement fait son événement.
126. **Un bouton armé reste enfoncé le temps de son cadre**, et retombe à la fin du cadre, que le diagramme l'ait lu ou
    non ; lu dans son cadre, il s'y lit vrai, une fois, et retombe aussitôt. Jusque-là, c'est la lecture qui le
    relâchait, et un diagramme qui attend l'événement ne le lit plus. L'étude le faisait retomber dès son événement pris
    (« cela vaut lecture ») : le cadre qui le lit l'aurait alors trouvé faux. Un bouton armé « jusqu'au relâchement » ne
    retombe que relâché. Sur une variable globale, un bouton commute toujours (décision 41) : son événement vient à
    chaque clic.
127. **Fermer la fenêtre ne se refuse pas** : la page d'un navigateur ne peut pas retenir sa fenêtre. Pas d'événement
    « filtre », comme en a LabVIEW. Le diagramme garde ses dix secondes pour finir (0.61) ; si une commande d'arrêt est
    réglée, son événement « valeur changée » vient d'abord, puis « fenêtre fermée ». Sans cadre « fenêtre fermée » ni
    commande d'arrêt, fermer la fenêtre arrête le programme sur-le-champ, comme avant.
128. **Un tunnel de sortie se câble dans un cadre au moins**, et prend la valeur d'office de son type — faux, zéro, un
    texte vide — dans un cadre qui ne le câble pas, comme le permet LabVIEW. C'est ce qui laisse le seul cadre « fenêtre
    fermée » finir la boucle, sans constante « faux » dans chacun des autres.
129. **Le délai est une borne de la structure**, en millisecondes : rien n'est venu d'ici là, le cadre « délai écoulé »
    s'exécute, s'il y en a un, et le diagramme continue. Non câblée, la structure attend sans fin.
130. **Sans fenêtre, « fenêtre fermée » arrive une fois** — un programme de console, `--sans-ihm` — : un diagramme écrit
    pour sa fenêtre finit de lui-même. Ensuite, une attente sans délai lève une erreur (−20), qu'une gestion d'erreur
    attrape, plutôt que d'attendre pour toujours. Depuis la face-avant d'un VI (« Exécuter ce VI »), « Arrêter » arrête
    le VI sur-le-champ, sans « fenêtre fermée ». Dans une tâche, l'arrêt demandé coupe l'attente.
131. **Une commande écoutée est un usage de la variable** : elle reste au VI tant qu'un cadre l'écoute, même sans accès
    qui la lise ; sa fiche compte la structure parmi ses accès ; une globale écoutée ne se supprime pas. Une structure
    qui écoute une variable de son VI ne devient pas un sous-VI, où elle n'entendrait plus cette commande.
132. **Pas de structure d'événements dans un VI générique, ni dans un VI à forme variadique** : leur code est un modèle
    du C++, écrit dans un en-tête, où une file inscrite avant `main` n'a pas sa place. L'analyse le refuse, en le
    disant.
133. **Une commande écoutée qui n'est sur aucune IHM du programme ne fait jamais d'événement, et rien ne le signale** :
    une entrée d'un VI appelé comme un sous-VI, une variable locale que la fenêtre ne montre pas, tout le programme
    construit `--sans-ihm`. Son cadre est généré, et ne s'exécute pas. C'est une limite de ce lot : l'analyse d'un VI ne
    sait pas seule où il sera appelé.
134. **Le format 46 des VI**, pour un VI qui a une structure d'événements, et pour lui seul : l'outil d'avant le dit
    trop récent, plutôt que de l'ouvrir sans sa structure. Le runtime gagne deux fichiers (`panel_events.h`,
    `fl_events.h`) ; le code généré pour un VI sans structure ne change pas d'un octet.
135. **Les mots** : « structure d'événements » ; « cadre », comme pour une condition ou une séquence ; « valeur
    changée », « fenêtre fermée », « délai écoulé ». Sur le diagramme, les bornes `ms` (le délai), `ab` (la commande
    réglée), `v` (sa valeur), `av` (celle d'avant), `t` (l'instant).
136. **Un exemple, `DemoEvenements`** : un compteur dont le diagramme ne relit pas ses commandes. La face-avant de son
    VI principal est l'IHM du programme : « Ajouter », une glissière pour le pas, « Remettre à zéro », « Quitter », et
    un voyant « veille » que le délai écoulé fait clignoter.

Des éléments de plus pour une IHM, deuxième lot : ranger, dans la nuit du 28 au 29 décembre. Sa demande tient en une
phrase — « différentes action pour ranger les items sur les vues de l'IHM comme un aligner en X une selection d'item
etc... ». Le lot lui a été annoncé à 23 h 13, avec deux choix à corriger ; il n'a pas répondu. Tranché en le faisant,
sans lui, et dit à la livraison (les numéros 99 à 136 sont pris par deux travaux menés à part, la fenêtre de bureau et
les événements) :

137. **Six repères pour aligner** : les quatre bords du rectangle qui entoure les éléments choisis, et ses deux axes.
     « Aligner en X » est lu comme donner aux éléments un même repère en X : leur bord gauche (« À gauche »), leur axe
     (« Centrer en X » : ils se rangent l'un sous l'autre, leurs centres sur une même verticale) ou leur bord droit
     (« À droite ») ; de même en Y — « En haut », « Centrer en Y », « En bas ». Une vue web avait les quatre bords ; les
     deux axes sont nouveaux. C'est entre eux que les éléments s'alignent : celui qui est déjà sur le repère ne bouge
     pas.
138. **La même taille est la plus grande** : « Même largeur » donne aux éléments choisis la largeur du plus large, « Même
     hauteur » la hauteur du plus haut. LabVIEW offre les deux sens, le plus grand et le plus petit, et une taille
     écrite (« Resize Objects ») ; ce lot n'a que le plus grand, celui qui ne coupe aucun libellé. Annoncé à 23 h 13.
139. **« Même hauteur » ne touche que les éléments dont la hauteur se règle** — ceux qui ont une poignée de coin : un
     graphe, un cadran, un bouton rotatif, un réservoir, une liste, un cadre ; dans une vue, tout décor. Un champ, un
     bouton, une glissière couchée gardent la hauteur que leur donne leur dessin. La ligne est grisée quand moins de
     deux des éléments choisis en ont une. Depuis le 30 décembre, tous en ont une, sauf la glissière couchée (décision
     393).
140. **Un seul élément se centre dans la fenêtre** : « Centrer en X dans la fenêtre », « Centrer en Y dans la fenêtre ».
     Dans une vue web, c'est la fenêtre de la vue ; sur une face-avant, la zone que montre la fenêtre du programme, quand
     cette face-avant est son IHM — sans cela la feuille n'a pas de bord, et un élément seul n'a rien à ranger. Il ne
     s'aligne pas sur un bord de la fenêtre. Plusieurs éléments s'alignent entre eux : ils ne se centrent pas ensemble
     dans la fenêtre. Annoncé à 23 h 13.
141. **Une place rangée est au pixel, pas à la grille** : centrer trois éléments de largeurs différentes ne tombe pas sur
     un pas de dix, et ramener chacun à la grille déferait l'alignement. **Et ce qu'on a rangé le reste quand on le
     déplace** : à la souris, l'élément qu'on tire vient sur la grille, et les autres le suivent du même pas ; aux
     flèches, sur une face-avant, c'est le coin de ce qui est choisi qui y vient. Avant ce lot, un déplacement ramenait
     chaque élément à la grille de son côté : c'était sans effet tant que tous y étaient, et cela défaisait de quelques
     pixels un centrage — ou une répartition, que la vue web avait depuis le 27 décembre. Vu en relisant le lot, et
     changé pour la vue web comme pour la face-avant. Un élément déplacé seul revient sur la grille, comme avant.
142. **Sur une face-avant, ranger fixe la place de tous les éléments** que la feuille rangeait d'office, choisis ou non.
     Tant qu'on n'a rien déplacé, elle les met en deux colonnes, et refait ces colonnes autour de ce qui a une place :
     sans cette règle, aligner trois éléments en déplaçait un quatrième, qu'on n'avait pas choisi. « Tout remettre en
     place », au clic droit sur la feuille, les rend à leurs colonnes. Le VI enregistré garde alors la place de chacun.
143. **La face-avant a son cadre de sélection** : tracé sur le fond de la feuille, en « Modifier », il choisit ce qu'il
     touche ; avec Maj ou Ctrl, en plus de ce qui l'était ; un clic sur le fond ne choisit plus rien. C'est celui d'une
     vue web et du diagramme. Un clic droit sur un élément qui n'était pas choisi le choisit : « Aligner » range ce
     que l'on voit choisi.
144. **Les gestes sont aux quatre mêmes endroits**, dans une vue web et sur une face-avant : « Aligner… » dans la barre
     (sur une face-avant, en « Modifier » seulement), « Aligner » au clic droit d'un élément, les boutons « Ranger » de
     la fiche de plusieurs éléments choisis, et le menu « Édition » — « Aligner », « Répartir », « Même taille ». Sous
     les mêmes noms ; une ligne est grisée quand elle n'aurait rien à faire. Sur une face-avant en « Modifier », le menu
     « Édition » sait aussi « Tout sélectionner » et « Supprimer la sélection », que ses touches faisaient déjà.
145. **Le modèle ne change pas** : ranger écrit des places et des tailles — `x`, `y`, `w`, `h` —, ce que la souris
     écrivait déjà. Ni le format des VI (45) ni celui de `vue.ihm.json` ne bougent, ni le cœur, ni le runtime ; la
     fenêtre de bureau, faite à part, dessine le même modèle et n'a rien à apprendre. Les calculs sont dans un seul
     module, pour les deux éditeurs (`web/js/viewgeom.js`).
146. **L'ordre de tabulation sur une face-avant n'est pas de ce lot** : la feuille de route le rangeait à côté de
     l'alignement, mais il ne lui a pas été annoncé avec lui, et c'est un réglage de la fenêtre du programme plus
     qu'un rangement. Il reste à faire.

Des éléments de plus pour une IHM, troisième lot : leur apparence et leur état, le 29 décembre. Sa demande tient en une
parenthèse — « Il faudrait également pouvoir parametres les différents controles (polices, style, bordures, couleurs,
dimmed, invisible etc...) ». Le lot lui a été annoncé à 1 h 23, avec trois choix à corriger ; il n'a pas répondu. Tranché
en le faisant, sans lui, et dit à la livraison :

147. **Deux états, « Grisé » et « Invisible »** — ses mots : « dimmed, invisible ». Tout élément les a, lié à une
     variable ou de décor, sur une face-avant comme dans une vue ; faux d'office. Ce sont ceux qu'on règle sur un
     contrôle de LabWindows/CVI (« dimmed », « visible ») et de LabVIEW (« Disabled and Grayed Out », « Visible »).
148. **Grisé : pâli, sans couleur, et hors d'atteinte** — ni la souris ni le clavier ne l'atteignent, la touche Tab le
     saute. **Sa valeur reste tenue à jour** : un indicateur grisé suit le programme, une commande grisée suit ce que
     règle une autre commande de la même variable. Annoncé à 1 h 23.
149. **Invisible : la fenêtre ne le montre pas, et sa place reste vide.** Il reçoit toujours sa valeur. Dans l'éditeur —
     le canevas d'une vue, une face-avant en « Modifier » — il se voit, très pâle, dans un pointillé : on le choisit,
     on le règle, on le rend visible. Ce n'est pas « Retirer de la face-avant », qui ôte l'élément de la feuille : un
     élément invisible y reste, avec sa place et ses réglages. Annoncé à 1 h 23.
150. **« Style » est lu comme celui des lettres** : gras, italique. Le style du trait d'une bordure — pointillé,
     double — et un jeu d'apparences qu'on appliquerait d'un coup ne sont pas de ce lot. Annoncé à 1 h 23, comme un
     choix à corriger.
151. **Une police se choisit par son nom, et le programme n'emporte aucun fichier de police.** « Police » offre celle
     de la forme, trois polices qui ne nomment aucun fichier — sans empattements (celle de la fenêtre), à empattements,
     à chasse fixe —, et « Autre… » : le nom d'une police du PC (`Segoe UI`, `Consolas`), ou plusieurs, séparés par des
     virgules : la première que le PC a. Là où elle manque, l'élément garde la police de la fenêtre ; la fiche le dit
     pour le PC où l'on dessine, pas pour celui où le programme tournera. Annoncé à 1 h 23.
152. **Les réglages portent sur le corps de l'élément** — la case d'un champ, la face d'un bouton, l'intérieur d'un
     cadre. **Son libellé prend la police, et a sa couleur à lui**, « Couleur du libellé » (`labelInk`). L'annonce
     disait « Son libellé ne prend que la police » : en regardant le lot dans le thème sombre, les libellés posés sur un
     cadre dont on avait réglé le fond ne s'y lisaient plus — clairs sur un fond clair. LabWindows/CVI a de même une
     couleur du libellé. C'est le seul point où le lot dépasse ce qui lui a été annoncé.
153. **Les lettres** : leur police (`font`), leur taille en pixels (`size`, de 6 à 400), « Gras » (`bold`),
     « Italique » (`italic`), leur couleur (`ink`). Une case, un bouton grandissent avec leurs lettres. « Gras » est la
     graisse des lettres d'un bouton (600). Ce qui est gras d'office — un bouton, un texte, le titre d'un cadre, les
     chiffres d'un grand afficheur et d'un cadran — dit « Oui », et se rend maigre ; la fiche n'écrit dans le modèle
     que ce qui s'écarte de la forme.
154. **Le fond et la bordure** : la couleur du fond (`fill`) ; la couleur de la bordure (`border`), son épaisseur en
     pixels (`borderWidth`, de 0 à 20 ; 0 : sans bordure), l'arrondi de ses coins (`radius`, de 0 à 100). Un texte, une
     image, un grand afficheur n'ont de bordure que si on leur en règle une.
155. **Une couleur se choisit comme celle du premier lot** (décision 91) : un des quatre noms que chaque thème teint à
     sa façon — vert, rouge, orange, bleu —, ou « Autre… », un code (`#c00000`) qui reste le même dans les deux thèmes.
     À côté du code, la palette du navigateur, pour qui ne veut pas l'écrire ; elle vaut aussi pour la « Couleur » du
     premier lot.
156. **Sur un fond réglé, les lettres prennent d'elles-mêmes l'encre qui s'y lit**, quand on n'a pas réglé leur
     couleur : sombre sur un fond clair, claire sur un fond sombre, et sur une couleur nommée celle qui s'écrit sur les
     couleurs. Sans cela, un fond clair réglé dans le thème clair rendait l'élément illisible dans le thème sombre, où
     les lettres sont claires. Une couleur des lettres réglée l'emporte.
157. **Chaque forme a ceux de ces réglages qui lui conviennent**, et c'est la table des éléments qui dit lesquels
     (décision 86). Un bouton, un champ, une liste, un groupe, une barre, un cadre les ont tous. Un interrupteur, une
     case à cocher n'ont pas d'épaisseur de bordure : leur dessin en dépend. Un voyant, une glissière n'ont que les
     lettres ; un cadran aussi, sans leur taille, qui suit la sienne ; un bouton rotatif de même, avec la couleur de
     son fond et de sa bordure. Un réservoir, un thermomètre ont leur dessin, et ne prennent du fond et de la bordure
     que la couleur. Un graphe a la police et la couleur de ce qu'il écrit, son fond, sa bordure — ni taille, ni gras,
     ni italique. Un grand afficheur n'a pas d'autre couleur des lettres que sa « Couleur ». Une image n'a que la
     bordure et l'arrondi ; un bloc de HTML, que l'état : son apparence est dans son HTML. La fiche ne montre que ce
     que la forme prend ; un essai dessine chaque forme avec chaque réglage et compare à la table — ce qu'elle donne se
     voit, ce qu'elle ne donne pas ne change rien.
158. **« État » et « Apparence », deux titres de plus dans la fiche** de tout élément, dans l'onglet « Vue web » et sur
     une face-avant. **La fiche de plusieurs éléments choisis les règle ensemble** : elle montre ce que toutes leurs
     formes prennent ; un réglage qui n'a pas la même valeur partout dit « (différents) », et rien ne change tant qu'on
     n'en choisit pas une ; un geste, une seule annulation. Annoncé à 1 h 23.
159. **Le texte et le cadre d'une face-avant se règlent** : jusque-là ils n'avaient que leur texte. Un texte y prend la
     taille, la graisse, l'alignement et la couleur qu'il a dans une vue ; tous deux, l'état et l'apparence.
160. **La couleur d'un texte se choisit dans la même liste** : dans une vue, elle ne s'écrivait qu'en code ; elle est
     maintenant une des couleurs qui ont un nom, ou « Autre… ». Un code déjà écrit reste ce qu'il est.
161. **Le modèle garde son format** : ces réglages sont des clés de plus sur un élément, et un réglage nouveau sur une
     forme ancienne ne monte pas le format (décisions 95 et 96). Ni celui des VI (45) ni celui de `vue.ihm.json` ne
     bougent ; l'outil d'avant garde les clés, et dessine l'élément sans elles. La table des éléments les porte :
     `dimmed` et `invisible` pour tous, les dix autres forme par forme.
162. **Une seule fonction pose l'état et l'apparence, et se rappelle** (`applyLook`, `web/js/elements.js`) : à la
     naissance de l'élément, puis autant qu'on veut, avec ses réglages du moment — ce qu'il fallait au diagramme pour en
     changer un pendant l'exécution (décision 167). Chaque réglage est une classe sur la boîte de l'élément, et sa
     valeur une variable que la feuille de style lit : la feuille n'écrit toujours aucune couleur.
163. **Une page reprise à la main garde l'état et l'apparence** : la boîte d'un décor porte ses classes et ses
     variables ; un élément lié les dit avec ses autres réglages (`data-filaire`), et le module de l'outil les pose en
     le dessinant.
164. **La fenêtre de bureau** lit les mêmes clés dans le même modèle : à elle de les dessiner, ou d'avertir de celles
     qu'elle laisse. Depuis qu'elle et ce lot sont réunis (29 décembre), elle montre l'élément sans ces réglages, et
     l'onglet « Erreurs » les nomme en avertissement, élément par élément ; les y dessiner est une suite — faite le même
     jour (décisions 211 à 219, 300 et 301) : l'outil n'en avertit plus.
165. **Un défaut du canevas, vu en faisant ce lot, est corrigé** : dans l'onglet « Vue web », une case cochée n'avait
     pas sa coche depuis que le canevas porte les règles de style de la fenêtre (27 décembre), et un cadran y écrivait
     sa valeur en petit (13 pixels au lieu de 24) depuis le premier lot. Le canevas recopie ces règles telles que le
     navigateur les récrit, et celui-ci perd un raccourci écrit avec une variable quand la même règle en redit un
     morceau. Les deux règles sont récrites, et un essai refuse maintenant qu'une règle dessinée par le canevas perde
     quoi que ce soit à la copie. La fenêtre du programme n'a jamais eu ce défaut : elle charge les feuilles
     elles-mêmes.
166. **Ce que le lot ne fait pas** : pas de fichier de police emporté par le programme ; pas de souligné ; pas de style
     de trait pour une bordure ; ni ombre ni dégradé ; le libellé n'a ni taille ni graisse à lui ; pas d'apparence par
     état — une couleur à vrai, une autre à faux — au-delà de ce que les formes ont déjà ; rien pour la fenêtre
     elle-même, que son thème habille.

Les lots 3 à 5 et le nœud « Propriétés », réunis le 29 décembre. Le nœud, fait en même temps sur une autre branche
(décisions 170 à 189, qui suivent), est entré dans `main` le premier. Comme une propriété est un réglage de la fiche
(décision 171), tout ce que ces lots ajoutent à la fiche — l'état, l'apparence, le titre d'un panneau, la barre des
onglets — se lit et s'écrit depuis le diagramme sans une ligne de plus dans le nœud. Ce qui a été tranché pour qu'ils
vivent ensemble, sans lui, et dit à la livraison :

167. **Griser ou cacher un élément pendant qu'on s'en sert finit le geste**, comme si l'élément perdait le clavier : un
     bouton tenu est relâché, une saisie en cours validée, un menu déroulé refermé sans rien choisir. Le clavier ne lui
     est pas rendu ; dans la fenêtre d'un programme, la touche Tab qui suit prend le premier élément qu'elle montre,
     comme après un changement d'écran (décision 78). Tout autre réglage écrit laisse le clavier à l'élément
     (décision 181). Dégrisé, montré de nouveau, l'élément revient avec sa valeur, tenue à jour entre-temps
     (décisions 148 et 149).
168. **Un panneau, des onglets, une barre de menus se règlent sans défaire ce qu'ils contiennent** : leur titre, leur
     barre, leur place, leur apparence sont refaits autour. Une saisie y continue, un graphe y garde ses points, l'onglet
     montré le reste ; grisés ou cachés, ils grisent ou cachent leur contenu avec eux (décision 224), et ce qu'on y
     tenait est rendu. **Où est un élément se lit et ne s'écrit pas** — « Dans », « Onglet », le bord d'une barre de
     menus — : le changer redisposerait la feuille. L'onglet montré n'est pas un réglage : sa variable le lit et
     l'écrit (décision 228).
169. **Dans une fenêtre de bureau, un réglage écrit qu'elle ne dessine pas encore est un avertissement sur le nœud** —
     « Grisé », « Invisible », les lettres, le fond, la bordure (décision 164) — : sans lui, le diagramme grisait un
     bouton que la fenêtre laissait se presser, et rien ne le disait. L'avertissement tombe de lui-même avec le dessin :
     c'est fait, le même jour (décision 211).

Le nœud « Propriétés », le 29 décembre. Les décisions 147 à 169 sont celles d'un autre lot — l'apparence et l'état des
éléments — et de leur réunion. Rien n'est tranché avec lui dans ce lot : sa demande dit quoi, pas comment, et il n'a
répondu ni à la carte ni à l'annonce. Tranché en le faisant, sans lui, et dit à la livraison :

170. **Le nœud « Propriétés » avant les VI de rappel.** La carte qui le lui demandait a été retirée avant qu'il y
    réponde : le nœud est plus court, il sert dès que la fiche d'un élément gagne un réglage, et les VI de rappel
    reprennent ensuite la file d'événements déjà faite. L'ordre se change sans rien défaire.
171. **Une propriété est un réglage de la fiche**, ni plus ni moins : les clés que la table des éléments
    (`resources/ihm.elements.json`, décision 86) donne à chaque forme, et les cinq de tout élément — gauche, haut,
    largeur, hauteur, rang de tabulation. Un réglage que la fiche gagne devient une propriété sans une ligne de plus :
    « grisé » et « invisible » sont arrivés ainsi, avec toute l'apparence (décision 167). Pas de propriété « Valeur » :
    la valeur se lit et s'écrit par la variable.
172. **Quatre cibles** : une variable du VI, une variable globale du projet — le nœud règle alors tous les éléments qui
    la montrent, sur la face-avant comme sur la vue web, comme le nœud de propriétés lié à une commande dans LabVIEW —,
    un élément de la vue web dessinée désigné par son nom, un décor de la face-avant du VI. Pas de référence de
    contrôle : le nœud nomme sa cible, et ne se câble pas sur une autre.
173. **Une ligne par réglage, lue ou écrite**, sur le modèle du nœud « Propriétés » d'un objet (0.42) : la broche d'une
    lecture à droite, celle d'une écriture à gauche. Pas de broche d'ordre : dans un nœud, les lignes s'exécutent de
    haut en bas ; sans fil entre eux, deux nœuds s'exécutent de gauche à droite, comme deux blocs.
174. **Sur un fil**, un réglage est un entier, un nombre, un booléen ou un texte. Un choix et une couleur sont des
    textes, ceux que le fichier enregistre (`v`, `red`, `#c00000`), et la constante qu'on y câble propose les valeurs
    que le réglage admet — sa demande du 11 décembre. Les réglages qui sont des listes (les zones de couleur, « Tracer
    aussi ») ne s'offrent pas.
175. **Un réglage absent** se lit −1 pour un entier, « pas un nombre » pour un nombre, un texte vide, faux. L'écrire
    ainsi le retire : l'élément prend son réglage d'office, pas celui de sa fiche.
176. **Ce qu'on écrit est ramené à ce que le réglage admet**, sans erreur à l'exécution : un entier dans ses bornes, un
    nombre fini ; un choix ou une couleur qui n'existe pas retire le réglage.
177. **Une lecture rend le réglage de la fiche, puis ce que le diagramme a écrit.** Elle ne lit pas la fenêtre : rien de
    ce que l'utilisateur y fait ne change un réglage. Quand une variable est montrée par plusieurs éléments, la fiche
    lue est celle du premier qui a ce réglage.
178. **Un réglage écrit tient jusqu'à la fin du programme**, et la fiche ne change pas : le programme repart d'elle à
    chaque lancement.
179. **Le nœud agit là où l'IHM du programme montre sa cible.** Une variable ou un décor du VI : sur la face-avant du VI
    dont part le programme, et, pour une variable du VI principal, sur la vue web qui la montre ; une variable globale,
    un élément de la vue : depuis n'importe quel VI. Ailleurs — sans IHM, dans une bibliothèque, dans un sous-VI —,
    écrire est sans effet et lire rend le réglage absent. C'est un avertissement, pas une erreur : le même VI sert de
    programme et de sous-VI.
180. **Les réglages voyagent par le chemin des valeurs** : un emplacement de plus dans l'état que la fenêtre lit, nommé
    par la variable ou l'élément, un point, la clé du réglage (`v4.max`, `#titre.text`). Il part quand le diagramme l'a
    écrit, pas avant ; écrire deux fois la même valeur ne fait rien partir. Pas de protocole nouveau.
181. **La page redessine le seul élément visé, par le chemin de sa naissance**, et sa boîte reste : il n'y a pas de
    second rendu à tenir d'accord avec le premier. Un bouton tenu est relâché, une saisie en cours validée, le clavier
    rendu à l'élément redessiné ; un élément déplacé entre dans la zone que montre la fenêtre, ou en sort.
182. **Ce qui se lit sans s'écrire** est marqué dans la table (`"live": false`) : le rang de tabulation, la profondeur
    d'un graphe déroulant, fixés quand la fenêtre se dessine ; et ce qui dit où est un élément (décision 168).
183. **Depuis la face-avant d'un VI exécuté seul**, les réglages écrits se voient ; « Modifier » y montre de nouveau
    ceux de la fiche, et l'exécution suivante repart d'eux.
184. **Une variable visée sert au VI** comme par un accès : elle n'en est pas retirée tant qu'un nœud la vise, et sa
    fiche montre le nœud. De même **une variable globale visée sert au projet** : la page « Variables globales » dit
    quels VI la visent, et elle ne se supprime pas tant qu'un nœud la vise. Un nœud qui vise une variable ou un décor du
    VI ne devient pas un sous-VI, où il ne réglerait plus cet élément.
185. **Un décor de face-avant** — un texte, un cadre, un panneau, des onglets — a les réglages que la table donne à sa
    forme : son texte, sa place et sa taille, et, depuis la réunion avec les lots 3 à 5, son état et son apparence.
186. **Une page web écrite à la main ne reçoit aucun réglage** : seules la face-avant et la vue dessinée savent
    redessiner un élément. L'aperçu d'une vue sans compiler ne joue pas le diagramme, donc pas ses nœuds.
187. **Le format 47 des VI**, pour un VI qui a un nœud « Propriétés », et pour lui seul : l'outil d'avant le dit trop
    récent, plutôt que de l'ouvrir sans son nœud. Le code généré pour un VI sans ce nœud ne change pas d'un octet.
188. **Les mots** : « Propriétés d'un élément » dans le menu de pose, sous une famille « IHM » dont la tuile vient
    entre « Console » et « Système » ; « Propriétés de « tension » » sur le nœud ; « Viser » pour choisir sa cible ;
    « réglage » pour chaque ligne, le mot de la fiche ; « Lecture », « Écriture ».
189. **Un exemple, `DemoProprietes`** : un voltmètre à deux calibres. La face-avant de son VI principal est l'IHM du
    programme : un interrupteur change la pleine échelle du cadran, une glissière déplace son repère, le cadran rougit
    au-dessus du seuil, et un texte de la face-avant le dit.

Ses retours sur le nœud « Propriétés », le 29 décembre. Tranché avec lui, par son message de 13 h 24 et sa carte de
13 h 32 :

190. **Chaque élément d'une IHM a un ID, toujours, et c'est lui qui le désigne** — non plus le texte affiché. Un texte,
    un cadre, un panneau, des onglets d'une face-avant en reçoivent un d'office, le nom de leur sorte et le premier
    numéro libre : « Texte1 », « Cadre1 », « Panneau1 », « Onglets1 ». Il est en tête de la fiche de l'élément, qui le
    change. Dans une vue web, il existait déjà sous « Nom » : le champ s'appelle « ID » lui aussi. « Dans » et « Sortir
    de », pour un élément posé dans un panneau ou dans des onglets, disent l'ID de ce qui le contient.
191. **Des mots courts** : le nœud n'écrit que l'ID de sa cible, sans « Propriétés de » ni « Propriétés du décor » ;
    « Vise » dit « Variable », « Variable globale », « Élément de la vue », « Décor ». La phrase entière reste dans la
    bulle du nœud, les messages et le code C++, où il n'y a pas d'image pour la dire.
192. **L'aspect A, « un onglet à la couleur »** : un onglet plein à gauche de l'en-tête, de la couleur du type de la
    variable, comme le trait ; gris pour un décor. Un pictogramme dedans : des curseurs pour une variable, un T pour un
    texte, un cadre pour un cadre.
193. **Une croix à côté de chaque ligne**, dans la fiche, retire celle-là.

Tranché en le faisant, sans lui — les deux premiers lui ont été annoncés à 13 h 27, sans commentaire de sa part —, et
dit à la livraison :

194. **L'ID d'un élément lié à une variable est le nom de sa variable**, sur une face-avant : un second nom serait à
    tenir d'accord avec le premier. Le champ « ID » de sa fiche renomme la variable ; il refuse le nom d'une autre, là
    où le champ « Nom » du diagramme réunit les deux. Celui d'une variable globale se lit seulement : elle se nomme sur
    sa page.
195. **« Retirer cette ligne » est aussi au clic droit**, sur la ligne ou sur sa broche ; et la croix comme le menu
    valent pour tous les nœuds à lignes — « Propriétés » d'un objet, d'une matrice, d'une classe, « Assembler »,
    « Désassembler » —, pour ne pas avoir deux gestes. Les autres lignes gardent leurs fils. La dernière ligne d'un nœud
    ne se retire pas : sa croix est grisée. La poignée et le compteur retirent toujours la dernière.
196. **L'ID d'un décor est une clé de plus dans le fichier** (`name`) ; son numéro interne (`d1`) reste, et c'est lui
    que le nœud vise : changer l'ID d'un décor ne casse rien. Un fichier d'avant reçoit les siens à la lecture, toujours
    les mêmes, et ne les écrit qu'à son enregistrement. Le format des VI ne monte pas : une version antérieure ne montre
    pas cette clé, et la laisse où elle est.
197. **La règle d'un ID est celle des noms d'éléments d'une vue web** : une lettre, puis des lettres sans accent, des
    chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire » ; un seul élément par ID, parmi les
    décors d'une face-avant ou parmi les éléments d'une vue. Un nom de variable garde ses accents et ses espaces.
198. **Un élément d'une vue web qui change d'ID entraîne les nœuds qui le visent**, dans tous les VI du projet. Ceux qui
    sont fermés s'ouvrent derrière l'onglet affiché, modifiés ; rien ne s'écrit avant qu'on enregistre, et un message
    nomme les VI. Ctrl+Z dans la vue rend l'ancien ID aux nœuds, comme la vue fermée sans être enregistrée. `perso.css`
    et `perso.js` ne suivent pas : ce sont ses textes.
199. **Le reste de l'onglet** : un globe pour une variable globale ; une fenêtre pour un élément de la vue web, de la
    couleur de la variable qu'il montre ; pour un panneau, pour des onglets, pour un décor de la vue, ce qu'il est. Sans
    cible, ou quand elle n'existe plus, le trait est rouge, en tirets. Les nœuds « Propriétés » d'un objet, d'une
    matrice et d'une classe gardent leur jaune : il ne parlait que de celui de l'IHM.

Les cadrans et les interrupteurs dans la fenêtre de bureau, le 29 décembre — la suite que la décision 113 annonçait, et
sa demande du 28 décembre à 20 h 26 pour cette fenêtre : « l'idéal serait que tous cela soit sur les differents types
d'IHM ». Tranché en le faisant, sans lui, et dit à la livraison. Les numéros 115 à 199 sont ceux d'autres lots, menés à
part : personne ne renumérote.

200. **La fenêtre de bureau dessine les huit formes du 28 décembre** — le cadran, le réservoir, le thermomètre, le grand
    afficheur, le bouton rotatif, l'interrupteur à bascule, l'interrupteur à levier, le bouton lumineux — **et ce qu'une
    barre et une glissière ont appris avec elles** : debout, une couleur, des graduations, un repère, des zones de
    couleur, la valeur en chiffres qu'on retire. L'outil n'avertit plus pour elles, et n'écrit plus de remplaçante dans
    `vue.json`.
201. **La page fait foi, mesure pour mesure** : les tailles d'office, les mesures de chaque dessin — un cadran de
    200 × 152, un bouton rotatif de 150 × 132, à la plus grande échelle qui tient dans l'élément —, les épaisseurs et
    les couleurs sont celles de `web/js/elements.js` et de `web/style.css`, reprises dans le runtime. La fenêtre a été
    comparée à la page côte à côte, dans les deux thèmes, sur `DemoTableauDeBord` et sur une vue d'essai qui a toutes
    ces formes. Ce n'est toujours pas la même image au pixel près (décision 105) : les arcs, les traits obliques et le
    texte y sont lissés par une autre bibliothèque.
202. **Une échelle se calcule comme dans la page, au chiffre près** (décisions 87 à 90) : ses bornes, le nombre de ses
    divisions, ses petits traits, ce que chaque graduation écrit, ses zones, son repère. Le runtime reprend
    `web/js/scale.js` en C++, arrondis de JavaScript compris, et un essai compare les deux sur quarante-trois échelles :
    la fenêtre dit ce qu'elle a calculé, Node ce que `scale.js` calcule. Qui change l'un change l'autre.
203. **De deux graduations écrites qui se chevaucheraient, la seconde s'efface**, comme dans la page. Debout, une
    graduation a la hauteur de ses chiffres, la même des deux côtés : les mêmes s'effacent. Couchée, la fenêtre mesure
    ses nombres dans sa police : sur une échelle serrée, elle peut ne pas effacer exactement les mêmes.
204. **Les mêmes gestes** : un bouton rotatif se tourne en le tirant autour de son centre, d'un clic sur son échelle, au
    clavier (décision 93) ; une bascule, un levier et un bouton lumineux commutent d'un clic, d'Espace ou d'Entrée. Une
    glissière debout se règle au clavier comme celle d'un navigateur — mesuré dans Chromium 159 — : les flèches vers le
    haut et vers la droite l'augmentent d'un pas, celles vers le bas et vers la gauche la diminuent, Page préc. et Page
    suiv. d'un dixième de son étendue, Début et Fin la mènent à ses bornes ; comme couchée.
205. **Sans police du système, un texte coupé finit par trois points** : la police incluse de Dear ImGui, que la fenêtre
    prend sur un poste qui n'a aucune de celles qu'elle cherche — Wine, ici —, n'a pas le caractère « … », qui s'y
    dessinait « ? ». La fenêtre demande à sa police si elle l'a.
206. **Le mécanisme de la remplaçante reste, sans rien à remplacer aujourd'hui** (décisions 97 et 113) : une forme que
    le designer apprendra avant la fenêtre s'y montrera par celle que la table nomme, et l'outil le dira ; un essai le
    joue avec une table des éléments modifiée. De même pour un réglage de plus sur une forme qu'elle dessine.
207. **Pas d'exemple de plus** : `DemoTableauDeBord` reste une vue web, et s'ouvre dans une fenêtre de bureau en y
    changeant ce seul réglage — un essai le joue ainsi, et une capture le montre à côté de celle de sa page
    (`docs/tableau-de-bord-bureau.png`).
208. **Les grands nombres sont en gras, comme dans la page** : le nombre d'un grand afficheur et celui d'un cadran y
    sont en gras (`font-weight: 700`), les libellés et les boutons en demi-gras (600) — vu en comparant les deux images.
    La fenêtre charge donc une quatrième police, la grasse du poste (Segoe UI Bold sous Windows) ; sans elle, la
    demi-grasse en tient lieu. Ce que la page fait et pas elle : donner la même largeur à tous les chiffres
    (`tabular-nums`) dans une police qui ne les a pas ainsi d'office. Segoe UI les a ; Inter, sous Linux, non : un grand
    nombre y est un peu plus étroit que dans la page.
209. **Sous un élément debout, un nombre plus large que lui passe à la ligne avant son unité**, comme dans la page, et
    la piste lui laisse ses lignes — vu de même, avec un nombre à quinze décimales. Une ligne de ce nombre a la hauteur
    normale de sa police : 15 px (décision 444 ; elle en avait 16 jusqu'au 30 décembre, d'après un calcul que son PC a
    démenti).
210. **Tirer la fenêtre pendant que le diagramme écrit ne fige plus le programme** — un défaut du premier lot, trouvé en
    vérifiant celui-ci. Sous Wine, l'essai qui tire la fenêtre par sa barre de titre, à la vraie souris, échouait une
    fois sur dix : rejoué en boucle, puis arrêté sur l'échec pour lire les piles des deux fils. Tant qu'on tient une
    fenêtre par sa barre de titre, Windows garde la main, et SDL la fait redessiner toutes les dix millisecondes, sous
    son verrou — de même, d'après ses sources, quand on tire son bord ou que son menu est ouvert ; ce dessin lit chaque
    valeur sous le verrou de la valeur. Le diagramme, lui, réveillait la fenêtre en tenant le verrou de la valeur qu'il
    venait d'écrire, par un appel qui attendait celui de SDL : les deux fils s'attendaient, et le programme restait
    figé, fenêtre comprise. Le réveil n'attend plus ce verrou. Un essai le provoque à coup sûr, sous Linux, avec un
    diagramme qui écrit sans rien attendre : il échoue sur le runtime du premier lot, passe sur le corrigé. Sous Wine,
    la fenêtre tirée deux secondes se figeait trois fois sur huit ; corrigée, vingt fois de suite sans se figer.
    L'exécutable d'essai donné le 29 décembre à 2 h 06 (temps universel) avait le défaut : refait.

L'état et l'apparence d'un élément dans la fenêtre de bureau, le 29 décembre — la suite que la pull request de cette
fenêtre annonçait, et la même demande du 28 décembre à 20 h 26 : « l'idéal serait que tous cela soit sur les differents
types d'IHM ». Ce que le designer apprenait à régler cette nuit-là (décisions 147 à 166), la fenêtre de bureau le
dessine. Annoncé le 29 décembre à 6 h 22 (temps universel) : « Je prépare la suite pour la fenêtre de bureau : elle
dessinera, comme la page, les réglages d'apparence que le designer vient de construire (police, taille, gras, italique,
couleurs, fond, bordure, arrondi, grisé, invisible). Une police nommée sera cherchée parmi celles du PC ; absente, la
fenêtre prend celle de la forme. Rien n'est poussé : la PR 16 ne bouge pas, ce lot attendra derrière elle. Dites-le-moi
si vous voulez un autre ordre. » Pas de réponse avant la fin du lot. Tranché en le faisant, sans lui, et dit à la
livraison. Les numéros 220 à 299 sont ceux d'autres lots : la suite de celui-ci reprend à 300.

211. **La fenêtre de bureau dessine l'état et l'apparence qu'on règle à un élément** : grisé, invisible ; la police de
    ses lettres, leur taille, le gras, l'italique, leur couleur, celle de son libellé ; son fond, sa bordure,
    l'épaisseur et l'arrondi de celle-ci — sur chacun des trente formes et décors qui en prennent, pour ce que la table
    des éléments dit que chacun prend. L'outil n'avertit de rien et `desktopSkips` ne nomme rien : aucun de ces réglages
    n'est laissé à la page seule.
212. **La page fait foi, partie par partie.** La feuille de style ne donne pas un réglage à l'élément entier : le fond
    d'un champ est celui de sa case, celui d'un graphe celui de son tracé aussi, la bordure d'un bouton rotatif le trait
    de son bouton ; un réservoir ne prend d'une bordure que la couleur ; le libellé ne prend que la police, et sa
    couleur à lui. Le runtime suit `web/style.css` (« L'apparence et l'état réglés d'un élément ») règle par règle, et
    lit les réglages comme `lookOf` de `web/js/scale.js` : les mêmes bornes, les mêmes noms de couleurs, et ce qui est
    mal écrit sans effet. Ce que chaque forme prend est recopié de la table (`kLookKeys`) ; un essai tient les deux
    d'accord, avec les bornes, l'opacité d'un élément grisé et le seuil de l'encre. La fenêtre a été comparée à la page
    côte à côte, dans les deux thèmes, sur sept vues d'essai qui règlent chaque forme de plusieurs façons : cent
    soixante-dix-neuf éléments.
213. **Un élément grandit avec ses lettres et sa bordure, comme dans la page.** Sans taille ni épaisseur réglée, rien ne
    change : une case de 28 px, un bouton de 32. Avec l'une ou l'autre, la case est haute de max(28, 1,3 × taille + 6 +
    deux fois sa bordure) — 1 px d'office pour un indicateur, 2 pour une commande —, un bouton de max(32, 1,8 × taille +
    deux fois sa bordure), un bouton d'écran et un onglet de la barre d'écrans de max(30, 1,4 × taille + deux fois leur
    bordure) ; une liste déroulante, la ligne d'une liste et celle d'une légende suivent la ligne normale de leur
    police, que la fenêtre lit dans le fichier de la police. Ces hauteurs ont été mesurées dans Chromium sur vingt-huit
    éléments sans hauteur réglée, puis dans la fenêtre : les mêmes, à moins d'un dixième de pixel ; un essai en garde
    vingt-trois. La largeur d'un bouton d'écran ou d'un texte suit celle de ses lettres, que chaque moteur mesure à sa
    façon (décision 219).
214. **Sur un fond qu'on règle, les lettres prennent l'encre qui s'y lit**, comme dans la page : sur une couleur nommée,
    celle qui s'écrit sur les couleurs ; sinon sombre si la luminance relative du fond dépasse 0,19, claire sinon — dans
    les deux thèmes ; une couleur de lettres réglée l'emporte. La page redéfinit son encre sur la case, le bouton, la
    liste, le corps d'un groupe, un texte, un bouton d'écran, un onglet de la barre d'écrans : ce qui y est tracé à
    l'encre la suit — la bordure d'office d'un texte ou d'un bouton d'écran, la grille d'un graphe. La fenêtre fait de
    même. Un oubli de la page, vu en comparant : un bouton enfoncé dont le fond est réglé y écrivait son nom dans cette
    encre-là, sur la couleur de son type. Le lot du designer, prévenu, l'a corrigé : enfoncé, un bouton écrit son nom
    dans la couleur qui s'écrit sur les couleurs, comme sans fond réglé, dans la page et dans la fenêtre.
215. **Grisé : pâli, sans couleur, hors d'atteinte, sa valeur tenue à jour.** La page met l'élément entier à 45 %
    d'opacité et sans couleur (`opacity: 0.45 ; filter: grayscale(1)`). Dear ImGui n'a pas de calque : la fenêtre
    calcule la couleur qu'on verrait — chaque couleur passée en gris, puis mêlée à 45 % au fond qui est dessous. C'est
    exact quand ce fond est uni : le papier de la fenêtre, l'intérieur d'un cadre ou d'un texte à fond réglé. Ailleurs —
    sur une image, à cheval sur deux fonds — elle pâlit partie par partie, et deux parties qui se recouvrent laissent
    voir celle du dessous. Une image grisée est redessinée sans couleur, depuis une copie faite une fois. Ni la souris
    ni Tab n'atteignent un élément grisé.
216. **Invisible : rien n'est dessiné, la place reste** — ni l'élément ni son libellé. Sa variable est lue quand même :
    un graphe déroulant garde ses points, et l'élément que le diagramme rend visible montre la valeur du moment. Ni la
    souris ni Tab ne l'atteignent.
217. **Une police qu'on nomme est cherchée parmi celles du PC, par son nom de famille.** Une page laisse le navigateur
    la trouver ; la fenêtre, qui lit ses polices dans leurs fichiers, fait l'index de celles du poste la première fois
    qu'un élément demande une face qu'elle n'a pas chargée — une police nommée, un italique, un gras à chasse fixe. Pas
    avant : une vue qui ne règle rien de cela démarre comme avant. Sous Windows, deux dossiers : `%WINDIR%\Fonts`, et
    `%LOCALAPPDATA%\Microsoft\Windows\Fonts`, où vont les polices qu'on installe pour soi. Chaque fichier — `.ttf`,
    `.otf`, et les collections `.ttc`, `.otc` — dit sa famille, sa graisse et sa pente dans ses tables ; la face est
    choisie comme une page la choisit : la largeur normale, puis la pente, puis la graisse la plus proche. « À
    empattements » vaut Georgia, puis Times New Roman, comme dans la page. Les caractères qu'une police n'a pas viennent
    de celle de la fenêtre. Une police que le PC n'a pas : la suivante de la liste, et pour finir celle de la fenêtre —
    ce que le message annonçait. Le programme n'emporte toujours aucune police (décision 101).
218. **Faute d'italique ou de gras dans une police, la fenêtre la penche ou l'épaissit**, comme un navigateur : penchée
    de 0,2 px par pixel de hauteur, épaissie par une seconde écriture décalée de 4,5 % du corps, d'un pixel au moins. Le
    relevé du pilote dit la face prise, et si elle est « (penchée) », « (épaissie) ». Deux cas où elle ne l'est pas :
    pendant qu'on écrit dans un champ, et dans un champ de texte de plusieurs lignes qu'on règle — la saisie est celle
    de Dear ImGui, qui écrit une police telle qu'est son fichier. Hors de la saisie, la fenêtre écrit elle-même le texte
    d'un champ d'une ligne, à la même place au pixel près : trouvé en relisant le lot, un champ en italique y restait
    droit. Une police variable — Cascadia Mono, celle des nombres sous Windows 11 : lu dans son fichier, sur son PC, le
    30 décembre — n'a qu'un fichier pour toutes ses graisses : la page en tire le vrai gras, la fenêtre l'épaissit.
219. **Ce qui s'écarte encore de la page, et qui se voit** : la largeur d'un texte, d'un ou deux pour cent — Dear ImGui
    arrondit le corps d'une police au pixel entier, une page non —, et avec elle celle d'un bouton d'écran, qui suit son
    titre ; la liste ouverte d'une liste déroulante, qui garde les couleurs de la fenêtre ; une image aux coins arrondis
    qui ne remplit pas tout à fait sa boîte, dont la page rogne ce qui dépasse de l'arrondi et la fenêtre non ; les
    barres de défilement d'une liste ou d'un texte, que la fenêtre montre dès que le contenu dépasse ; un élément grisé
    hors d'un fond uni (décision 215) ; un texte en cours de saisie (décision 218).
300. **Deux défauts du premier lot, trouvés en comparant, et corrigés** : un texte coupé juste après une lettre
    accentuée perdait cette lettre aussi — « Boolée » s'y coupait « Bool… » où la page écrit « Boolé… » ; un titre
    coupé, dans la barre d'écrans ou sur un bouton d'écran, était centré quand la page le range à gauche.
301. **Les dossiers de polices de Windows sont joués sous Wine, pas ses polices.** L'essai de Windows pose trois polices
    d'essai — dans `C:\windows\Fonts`, dans le dossier des polices de l'utilisateur, dans un dossier au nom accentué que
    nomme `FILAIRE_BUREAU_POLICES` — et lit dans le relevé du pilote que la fenêtre a pris chacune, penchée et épaissie
    quand il le faut. Les chemins passent par SDL, en UTF-8. Ce que cela ne dit pas : Segoe UI, Georgia, Consolas, leurs
    mesures, et le temps de lire les dossiers de polices d'un vrai PC.

Des éléments de plus pour une IHM, quatrième lot : un panneau et des onglets, dans une vue web, le 29 décembre. Ses
mots : « des tab ou l'on a des onglets du contenus », et « pour ce qui est des fenetres sur une page on a un système qui
est interessant pour faire plusieurs pages mais je me disait que l'on pourrait également mettre plusieurs panels dans
une vue aussi à la façon d'un labwindows/CVI ». Le lot lui a été annoncé à 3 h 28, une carte posée une minute avant ; il
n'a répondu ni à l'une ni à l'autre. Tranché en le faisant, sans lui, et dit à la livraison (les numéros 200 à 219 sont
pris par la fenêtre de bureau, menée à part ; 246 à 249 restent libres) :

220. **Deux éléments qui en contiennent d'autres : le panneau et les onglets.** Ils se posent comme tout élément, depuis
     la palette, sous « Conteneurs », et se règlent dans leur fiche. Ce sont deux décors de plus dans la table des
     éléments (`panel`, `tabs` ; décision 86). Annoncé à 3 h 28.
221. **Un panneau est une zone fixe qui contient** : la première réponse de la carte, conseillée, suivie sans attendre
     la sienne — **et c'est celle qu'il a choisie, le 29 décembre à 10 h 36**. Un rectangle, son cadre et, s'il a un
     titre, sa barre de titre ; il reste où on l'a dessiné pendant l'exécution. Le panneau que celui qui se sert du
     programme déplace et replie, et le panneau dans sa propre fenêtre, ne sont pas faits, et il ne les a pas demandés :
     ils se bâtiraient sur celui-ci.
222. **Des onglets montrent un contenu à la fois.** Ils ont une liste d'onglets, chacun avec un nom et un titre — le nom
     est celui que disent le modèle, une variable et une page écrite à la main ; le titre est ce qu'on lit sur la barre,
     à défaut le nom. Le premier de la liste est montré au départ. Leur barre se met en haut, en bas, à gauche, à
     droite, ou se cache (`side`) : cachée, seule une variable change l'onglet. Annoncé à 3 h 28. Cent onglets au plus.
223. **Un élément dit ce qui le contient** (`in`) **et, dans des onglets, le sien** (`page`). Le modèle reste une liste
     d'éléments, un par ligne : un conteneur y est un élément comme un autre, et rien n'est emboîté dans le fichier. La
     place d'un élément contenu se compte du coin de l'intérieur de son conteneur. Il est sur un seul onglet — pas de
     « tous les onglets », à la différence des écrans (décision 73) : ce qui doit rester sous les yeux se pose à côté
     des onglets. Sans onglet dit, ou avec un nom que les onglets n'ont pas, il est sur le premier. Les noms des
     éléments restent uniques dans toute la vue.
224. **Ce qui est contenu suit son conteneur** : il se déplace avec lui, se grise et se cache avec lui — en gardant ses
     propres réglages « Grisé » et « Invisible » —, est sur son écran, et se dessine avec lui, à son rang dans le
     dessin. Ce qui dépasse de l'intérieur est coupé, et rien n'y défile. Un élément que son conteneur, rétréci, ne
     montre plus du tout reste dans la page, coupé : la touche Tab y passe encore, et agrandir le conteneur le retrouve.
225. **L'intérieur a des mesures écrites**, pour que les trois IHM posent un élément au même endroit. Avec une bordure
     de b pixels (1 d'office) : la barre de titre d'un panneau est haute de 28 pixels, ou de la taille de ses lettres
     plus 14 si elle est plus grande, et n'existe que s'il a un titre ; la barre d'onglets est épaisse de 30 pixels en
     haut ou en bas (la taille des lettres plus 16), large de 120 sur un côté. L'intérieur est ce qui reste, dans la
     bordure. Un panneau neuf fait 240 × 160, des onglets 320 × 200. Le détail est dans `docs/architecture.md`, § 4 ; un
     essai mesure l'intérieur pour chaque réglage.
226. **Huit conteneurs au plus l'un dans l'autre**, et jamais l'un dans lui-même. Un panneau peut être dans un onglet,
     des onglets dans un panneau ou dans un onglet. L'éditeur refuse le neuvième, avec un message ; le cœur, qui lirait
     un modèle écrit à la main, pose dans la fenêtre ce qui dépasse, et le dit.
227. **La barre d'onglets** : chaque onglet a la largeur de son titre, depuis le début de la barre ; ils rétrécissent
     ensemble s'ils n'y tiennent pas. Sur un côté, ils sont l'un sous l'autre. L'onglet montré est marqué par ses
     couleurs — l'encre en fond. Des onglets sans aucun onglet valide montrent un seul contenu, sans barre.
228. **La variable de l'onglet montré** se choisit dans la fiche des onglets, comme celle de l'écran montré dans la
     fiche de la vue (décisions 76 et 77), et se comporte de même : un nombre est le rang de l'onglet à partir de 0, un
     texte son nom ; une commande, la fenêtre la règle à chaque changement — et, au départ, lui dit l'onglet qu'elle
     montre si elle n'en désigne aucun —, et le diagramme change d'onglet en l'écrivant ; un indicateur, seul le
     diagramme choisit, et la barre ne se clique pas tant qu'il tourne ; une valeur qui ne désigne aucun onglet les
     laisse où ils sont. Une variable du VI principal ou une variable globale. Chaque élément « Onglets » a la sienne,
     ou aucune. Annoncé à 3 h 28.
229. **Un onglet qui s'en va** fait ce que fait un écran qui s'en va (décisions 75 et 78) : un bouton qu'on y tenait est
     relâché, une saisie en cours est validée, ce qui y avait le clavier le rend ; ce qui est caché garde sa valeur et
     continue de la recevoir — un graphe déroulant garde ses points, et les montre au retour.
230. **La touche Tab suit le dessin** : la barre d'onglets, puis ce que montre leur contenu, à la place des onglets dans
     l'ordre de la vue. Des onglets ont un rang de tabulation, celui de leur barre. Dans l'éditeur, l'ordre se règle
     onglet par onglet, sur ce que le canevas montre, comme il se règle écran par écran.
231. **On pose à la souris** : un élément lâché sur un conteneur y entre — sur l'onglet que le canevas montre —, lâché
     sur le fond en sort ; c'est le conteneur du dessus, sous la souris, qui reçoit. Ce qu'on tire vient sur la grille
     de ce qui le reçoit, et plusieurs éléments tirés ensemble suivent celui qu'on tient. « Dans » et « Onglet », dans
     la fiche, « Sortir de » et « Mettre sur l'onglet », au clic droit, font de même sans la souris. Annoncé à 3 h 28
     (« qu'on y dépose à la souris »).
232. **L'intérieur d'un conteneur est un fond** : un clic le choisit, et un geste y trace un cadre de sélection, qui ne
     prend que ses éléments. Il se déplace par son bord — huit pixels —, sa barre de titre ou sa barre d'onglets. Sur le
     canevas, un clic sur un onglet montre son contenu et choisit les onglets.
233. **Supprimer un conteneur supprime ce qu'il contient** — annoncé à 3 h 28 —, et Ctrl+Z le rend. Le copier, le
     couper, le dupliquer prend de même son contenu. Supprimer un onglet supprime ce qui est posé dessus ; le dernier ne
     se supprime pas. La copie d'un élément contenu reste dans le conteneur de son modèle.
234. **Un conteneur neuf arrive derrière** ce qui est déjà dessiné, pour ne pas couvrir ce qu'on veut y poser ;
     « Devant » et « Derrière » le rangent ensuite comme tout élément.
235. **Les noms** : « Panneau » et « Onglets » dans la palette et les fiches. Un panneau neuf s'appelle `panneau1`, des
     onglets `classeur1` — `onglets1` est déjà le nom que reçoit une barre d'écrans —, et leurs onglets `onglet1`,
     `onglet2`.
236. **L'apparence d'un conteneur** est celle du troisième lot — ses lettres, son fond, sa bordure, « Grisé »,
     « Invisible » —, et rien n'en passe à ce qu'il contient, sinon d'être grisé ou caché avec lui. Un fond réglé teint
     aussi la barre de titre, un peu plus sombre, et les onglets qui ne sont pas montrés. Sur un fond sombre réglé à la
     main, les libellés des éléments posés dedans gardent l'encre de la fenêtre : leur « Couleur du libellé » (décision
     152) est à régler avec.
237. **Le format 5 de `vue.ihm.json`**, pour une vue qui a un panneau ou des onglets, et pour elle seule : un outil
     d'avant écarterait le conteneur en gardant ses éléments, à une place qui n'est plus la leur. Dans le fichier,
     « in » et « page » suivent le nom et la sorte de l'élément, avant sa variable : où il est se lit d'abord. Le format
     des VI ne bouge pas : la face-avant n'a pas encore ces éléments.
238. **Le cœur dit ce qu'il écarte** : un élément qui se dit dans ce qui n'est ni un panneau ni des onglets, ou dans ce
     qui est déjà dans lui, est posé dans la fenêtre, avec une remarque ; un onglet inconnu vaut le premier ; un onglet
     mal nommé ou en double est ignoré. Une variable qui ne peut pas dire un onglet — un booléen, une variable que le VI
     n'a pas — est une erreur, et le programme ne se construit pas, comme pour l'écran montré.
239. **Une page reprise à la main garde ses conteneurs** : « Reprendre la page à la main » y écrit un panneau, des
     onglets comme une boîte qui dit ce qu'elle est (`data-filaire`, « kind » : « panel » ou « tabs »), et les boîtes de
     ce qu'ils contiennent dans la leur ; dans des onglets, chacune dit le sien (`data-onglet`). Le module de l'outil
     dessine le conteneur autour d'elles. La page apprend un changement d'onglet par l'événement `filaire-onglet`, sur
     la boîte des onglets. Depuis le 31 décembre : `data-tab`, `filaire-tab`, les noms d'avant toujours lus.
240. **L'aperçu joue les conteneurs** : la page y change d'onglet comme dans le programme. Une variable de l'onglet
     montré qui est un indicateur n'y varie pas toute seule, comme celle de l'écran (décision 82) : les onglets
     changeraient sans cesse. Pour une page écrite à la main, l'aperçu ne sait pas quelle variable dit l'onglet : elle
     varie avec les autres, et sa case « varie » l'arrête.
241. **Ranger tient compte des conteneurs** (deuxième lot) : aligner, répartir et donner la même taille comparent les
     places telles qu'on les voit dans la fenêtre, même entre des éléments de conteneurs différents, et chacun reste
     dans le sien ; un élément seul, posé dans un conteneur, se centre dans celui-ci et non dans la fenêtre (décision
     140) — la ligne du menu le dit : « Centrer en X dans son conteneur ».
242. **Un conteneur est sur un écran avec ce qu'il contient** : un élément contenu n'a pas d'écran à lui. Mettre un
     conteneur sur un autre écran, dupliquer ou supprimer son écran, emporte son contenu.
243. **La fenêtre de bureau** lit le même modèle : le format et les mesures ont été convenus avec ce travail avant
     d'écrire le lot. Tant qu'elle ne dessine pas un panneau ou des onglets, une vue de bureau qui en a ne se compile
     pas, plutôt que d'être montrée fausse : c'est posé depuis que les deux travaux sont réunis (29 décembre), et la
     fiche de la vue le dit dès que l'on choisit « De bureau ». De même pour une barre de menus (cinquième lot). Elle
     les dessine depuis, le même jour (décision 305) : rien n'est plus refusé.
244. **La face-avant d'un VI vient ensuite** — annoncé à 3 h 28 : « La vue web d'abord, la face-avant ensuite ». Elle a
     son propre éditeur et son propre modèle, dans le fichier du VI, dont le format montera.
245. **Ce que le lot ne fait pas** : le panneau qu'on déplace ou qu'on replie pendant l'exécution, et le panneau dans sa
     propre fenêtre — les deux réponses de la carte qu'il n'a pas choisies — ; un conteneur dont le contenu défile ; un
     élément sur plusieurs onglets ; des onglets que l'on ferme, que l'on réordonne ou que l'on ajoute pendant
     l'exécution ; une icône sur un onglet ; un onglet grisé ou caché à lui seul ; une fonction de `filaire`, pour un
     script, qui change l'onglet — sa variable le fait — ; un conteneur qui prend de lui-même la taille de son contenu ;
     et la face-avant, qui attend.

Des éléments de plus pour une IHM, quatrième lot, suite : le panneau et les onglets sur la face-avant d'un VI, le
29 décembre. Ses mots, à la fin de sa demande du 28 : « l'idéal serait que tous cela soit sur les differents types
d'IHM ». Annoncé avec la vue web (« La vue web d'abord, la face-avant ensuite »), et commencé à 6 h 17 sans autre
question : rien n'y change ce qu'on construit. Tranché en le faisant, sans lui, et dit à la livraison (les numéros 246 à
249 restent libres) :

250. **La face-avant a les conteneurs de la vue web** : un panneau, des onglets — deux décors de plus, avec le texte et
     le cadre. Ils se dessinent par le même code que dans une vue, ont les mêmes mesures (décision 225), la même barre
     d'onglets (décision 227), les mêmes limites — huit l'un dans l'autre, cent onglets —, le même état et la même
     apparence (décision 236). Ce qu'on a appris dans l'une sert dans l'autre.
251. **Ils s'ajoutent au clic droit sur la feuille**, comme un texte ou un cadre : « Ajouter un panneau », « Ajouter des
     onglets » — et, depuis le 30 décembre, de la palette (décision 550). Un panneau arrive titré « Panneau », 240 × 160 ; des onglets, avec
     « Onglet 1 » et « Onglet 2 », 320 × 200.
252. **Le fichier du VI dit ce qui contient quoi** comme le fait une vue (décision 223) : un élément de `panel.items` —
     celui d'une variable, d'une variable globale, un décor — nomme son conteneur par « in », l'identifiant du décor
     (`d3`), et, dans des onglets, le sien par « page ». Sa place se compte du coin de l'intérieur.
253. **La variable de l'onglet montré s'écrit « pageVar »**, et non « var » comme dans une vue : sur une face-avant,
     « var » fait d'un élément celui d'une variable. Elle nomme une variable du VI, ou une variable globale posée sur
     cette face-avant.
254. **Seule une variable que la face-avant montre peut dire l'onglet** : une entrée, une sortie — même retirée de la
     feuille, elle vit —, une variable locale ou globale qu'on y a posée. C'est par son élément que la valeur va et
     vient entre la feuille et le diagramme ; une locale qui n'y est pas posée n'a pas ce chemin. Un nombre dit le rang
     de l'onglet à partir de 0, un texte son nom, comme dans une vue (décision 228).
255. **Commande ou indicateur, c'est le rôle de son élément** : une commande — un clic sur un onglet la règle, et la
     régler change d'onglet — ; un indicateur — seul le diagramme choisit, et la barre ne se clique pas tant qu'il
     tourne. Dans l'éditeur, un VI ne tourne pas toujours : avant « Exécuter ce VI » et après sa fin, la barre se
     clique, pour qu'on voie chaque onglet. Une valeur qui ne désigne aucun onglet les laisse où ils sont ; au départ,
     une commande de texte vide reçoit l'onglet montré.
256. **L'onglet qu'on voit se garde** : « Modifier » montre l'onglet que « Utiliser » montrait, et l'inverse ; un
     changement du modèle, une annulation ne ramènent pas au premier. Ce que le diagramme a choisi pendant qu'on
     regardait le diagramme se retrouve en revenant à la face-avant.
257. **Une variable d'onglet qui ne convient pas n'arrête rien**, à la différence d'une vue (décision 238) : la
     face-avant est un banc d'essai, et son VI doit s'exécuter même quand elle est en chantier. Une variable qui n'est
     ni un nombre ni un texte, ou que la face-avant ne montre pas, reste écrite ; la fiche la nomme et dit pourquoi, et
     les onglets vont au clic. Une variable que le VI n'a pas est oubliée.
258. **Le cœur écarte ce qui ne tient pas, sans rien dire** : un élément qui se dit dans ce qui n'est ni un panneau ni
     des onglets, dans lui-même, ou sous plus de huit conteneurs, est posé sur la feuille ; un onglet inconnu vaut le
     premier ; un onglet mal nommé ou en double est ignoré ; un côté inconnu vaut « en haut ». L'éditeur fait de même en
     ouvrant le VI.
259. **Le format 48 des VI**, pour un VI dont la face-avant a un panneau ou des onglets, et pour lui seul : un outil
     d'avant écarterait le conteneur en gardant ses éléments, à une place qui n'est plus la leur. Le format 46 est celui
     de la structure d'événements, le 47 celui du nœud « Propriétés », faits en même temps : le numéro a été convenu
     d'avance.
260. **Les conteneurs sont derrière ce qui est posé sur la feuille**, comme un cadre : un élément qu'on tire par-dessus
     reste visible, et se laisse reprendre. Un conteneur neuf arrive derrière les autres (décision 234).
261. **Les gestes sont ceux de l'onglet « Vue web »** (décisions 231 et 232) : lâcher un élément sur un conteneur l'y
     fait entrer, sur l'onglet qu'on voit ; le lâcher sur la feuille l'en sort ; le conteneur visé s'entoure pendant
     qu'on tire. Un clic dans l'intérieur choisit le conteneur, un cadre qu'on y trace ne prend que ses éléments, son
     bord et ses barres le déplacent. « Dans » et « Onglet », dans la fiche ; « Sortir de… » et « Mettre sur l'onglet »,
     au clic droit. En « Modifier », un clic sur un onglet montre son contenu.
262. **Supprimer un conteneur retire ce qu'il contient**, et le dit, comme annoncé pour la vue. Sur une face-avant, tout
     ne se supprime pas : un décor est supprimé ; une variable locale ou globale quitte la face-avant ; une entrée, une
     sortie en sont retirées, et se remettent par le clic droit sur la feuille, à leur place d'office. Ctrl+Z rend le
     tout. Retirée seule, une entrée garde sa place dans son conteneur : « Remettre » la lui rend.
263. **Ce qu'un onglet cache ne se choisit pas** : on ne déplace ni ne supprime ce qu'on ne voit pas. Changer d'onglet
     retire de la sélection ce qui n'est plus montré ; « Tout sélectionner » prend les voisins de ce qui est choisi.
264. **« Remettre à sa place d'office » sort un élément de son conteneur**, et « Tout remettre en place » chacun de ceux
     des variables : la place d'office est sur la feuille. Un décor reste où on l'a mis.
265. **Ranger et les flèches** suivent la décision 241 : les places se comparent telles qu'on les voit sur la feuille ;
     un élément seul, posé dans un conteneur, s'y centre ; les flèches avancent d'un pas sur la grille de l'intérieur.
266. **La fenêtre du programme prend un conteneur avec tout ce qu'il contient** : s'il est dans la zone, chaque élément
     posé dedans vient avec lui ; s'il n'y est pas, aucun. Un élément contenu ne se juge pas à sa propre place, comptée
     de l'intérieur. L'onglet qu'on quitte y rend le clavier, comme dans une vue (décision 229).
267. **Ni exemple ni sujet d'aide de plus** : l'aide de la face-avant et celle de l'IHM du programme ont leurs lignes ;
     `DemoVueOnglets` montre les mêmes conteneurs dans une vue.
268. **Ce que le lot ne fait pas** : ce que la décision 245 écarte pour la vue ; ajouter un élément droit dans un
     conteneur depuis un menu — il se pose sur la feuille, puis s'y dépose — ; copier ou dupliquer un conteneur, que la
     face-avant ne sait faire d'aucun élément ; un ordre de tabulation réglé (décision 146).

Des éléments de plus pour une IHM, cinquième lot : une barre de menus, dans une vue web, le 29 décembre. Ses mots : « il
faudrait également pouvoir mettre un menuBar(et pouvoir choisir de le mettre en haut, sur le coté etc...) ». Le lot lui
a été annoncé à 8 h 23, une carte posée au même moment ; il n'a répondu ni à l'une ni à l'autre. Tranché en le faisant,
sans lui, et dit à la livraison (les numéros 291 à 299 sont ceux de la face-avant d'un VI, plus bas ; 300 à 319 sont
pris par la fenêtre de bureau, menée à part) :

269. **Une barre de menus est un élément qu'on pose dans la fenêtre**, comme la barre d'écrans — annoncé à 8 h 23, et
     précisé une minute après : elle ne s'ajoute pas autour de la fenêtre. C'est un décor de plus dans la table des
     éléments (`menu` ; décision 86) : elle se pose depuis la palette, sous « Décor », ou au clic droit sur le fond ;
     elle a un nom, une place, une taille, et se déplace, se copie, se supprime comme tout élément. Elle couvre ce qui
     est sous elle, sans rien pousser. Une vue peut en avoir plusieurs.
270. **Un article choisi écrit son nom dans une variable de texte** : la première réponse de la carte, conseillée,
     suivie sans attendre la sienne — **et c'est celle qu'il a choisie, le 29 décembre à 10 h 37**. La barre a une
     variable (« Variable de l'article choisi », `var`), une seule pour tous ses articles ; chaque choix y écrit le nom
     de l'article, par le chemin d'un réglage ordinaire — et chaque choix est un réglage, même celui du même article
     deux fois de suite. « Agir comme un bouton », une variable booléenne par article, et « Les deux, au choix par
     article » ne sont pas faits, et il ne les a pas demandés : ils s'ajouteraient à ceci, article par article.
271. **Le diagramme lit la variable, agit, puis la vide** pour attendre le choix suivant : dans une boucle qui la relit
     à chaque tour, c'est ainsi qu'il voit chaque choix, et le même article choisi deux fois. Un choix arrivé entre la
     lecture et l'écriture du texte vide serait perdu : quelques microsecondes, que l'exemple accepte. `DemoVueMenus` le
     montre : un compteur que pilotent deux barres, celle du haut et celle de gauche, par une même variable locale.
     **Ou une structure d'événements le reçoit** : la fenêtre envoie chaque choix, et chaque envoi est une « valeur
     changée » de cette variable, sans rien à vider ni à relire. Elle est arrivée dans `main` pendant que la barre se
     vérifiait, et l'exemple garde sa boucle.
272. **La variable est une commande de texte** : une entrée du VI principal, ou une variable locale ou globale que la
     vue lie en commande — en la choisissant, l'onglet « Vue web » l'écrit de lui-même (`vars`) quand rien ne dit encore
     son rôle. Une sortie, une variable qu'un élément montre en indicateur, une variable qui n'est pas un texte ne
     conviennent pas : le projet ne se construit pas, et la fiche le dit d'abord. Sans variable, la barre se déroule,
     mène aux écrans, et ne dit rien au diagramme.
273. **Deux niveaux : des menus, leurs articles, des séparateurs** — annoncé : « Pas de sous-menus pour commencer ». Le
     titre d'un menu s'écrit dans la barre ; celui d'un article, dans la liste que son menu déroule ; un séparateur est
     un trait entre deux articles. Un menu sans article est lui-même un article : on clique son titre. Deux cents lignes
     au plus par barre, menus, articles et séparateurs comptés ensemble.
274. **Un menu, un article ont un nom et un titre**, comme un onglet (décision 222) : le nom est ce que la variable
     reçoit, et le titre change sans toucher au diagramme. Un nom ne sert qu'une fois dans une barre, menus et articles
     confondus. D'une barre à l'autre, il peut resservir : deux barres qui règlent la même variable offrent le même
     article à deux endroits. Un menu neuf s'appelle `menu1`, un article `article1`.
275. **Un article grisé se voit et ne se choisit pas** — annoncé ; un menu grisé ne se déroule pas. C'est un réglage du
     modèle (« Grisé », `dimmed`) : rien ne le change pendant l'exécution.
276. **Un article peut mener à un écran** (« Mène à », `to`) — annoncé : « dans une vue à écrans, il peut aussi aller à
     un écran ». Un écran par son nom, le suivant, le précédent. Il suit la règle d'un bouton d'écran (décision 76) :
     grisé quand il ne mène nulle part — le suivant, sur le dernier écran — ou tant que le diagramme choisit seul
     l'écran ; marqué sur l'écran qu'on voit. Il dit aussi son nom à la variable de la barre, comme tout article.
     Renommer un écran renomme ce qui y mène ; le supprimer laisse l'article sans but, et la fiche comme la vérification
     le disent.
277. **Elle se colle à un bord** (« Bord », `dock`) : en haut — d'office —, en bas, à gauche, à droite — annoncé ; ses
     mots : « pouvoir choisir de le mettre en haut, sur le coté etc... ». Le bord dit où l'onglet « Vue web » la colle,
     son sens — couchée en haut et en bas ; debout sur un côté, ses titres l'un sous l'autre — et le sens où ses menus
     se déroulent : vers l'intérieur.
278. **C'est l'onglet « Vue web » qui la colle ; le modèle garde sa place et sa taille**, comme pour tout élément : ni
     la fenêtre du programme, ni une page reprise à la main, ni la fenêtre de bureau n'ont à calculer où elle est.
     Collée, elle prend toute la longueur de son bord, et suit ce qui la tient quand sa taille change. Son épaisseur se
     règle sans la décoller ; tant qu'on ne l'a pas réglée, elle suit la taille des lettres. Déplacée ou rallongée à la
     main, elle est décollée : elle garde ce qu'on lui a donné, la fiche le dit, et « La recoller à son bord » l'y
     remet. Une barre dupliquée arrive décalée, donc décollée.
279. **Plusieurs barres collées se partagent les bords dans l'ordre du dessin** : celle de derrière prend tout son bord,
     chacune des suivantes ce qui reste — dessinée après celle du haut, une barre de côté commence sous elle ; dessinée
     avant, c'est celle du haut qui s'arrête à elle. « Derrière » et « Devant » changent cet ordre. Deux barres ne
     comptent l'une pour l'autre que si on les voit ensemble : sur le même écran, ou l'une des deux sur tous. Une barre
     décollée ne prend rien aux autres.
280. **Dans un panneau ou des onglets, elle se colle au bord de leur intérieur** (décision 225), sur son onglet, et le
     suit quand le conteneur change de taille, de titre ou de bordure. Mise dans un conteneur, changée d'onglet ou
     sortie sur la fenêtre, une barre collée se colle au même bord de là où elle arrive.
281. **Un menu déroulé passe devant tout**, dans la fenêtre du programme : ni un élément dessiné après la barre, ni le
     bord d'un conteneur ne le coupent — il est dans la couche du dessus du navigateur (l'API Popover, qu'Edge et Chrome
     ont depuis 2023). Il se pose contre son titre, vers l'intérieur ; s'il sortait de la fenêtre, il se retourne, puis
     se ramène à son bord. Un seul menu est déroulé à la fois ; un article choisi, un clic ailleurs, Échap, la fenêtre
     qui change de taille ou qui perd la main le referment. Sans cette couche — un navigateur plus ancien, et le canevas
     de l'onglet « Vue web » —, la liste se déroule dans la boîte de la barre : celle d'une barre posée dans un
     conteneur y est coupée au bord de celui-ci.
282. **Le clavier est celui d'une barre de menus** (le modèle « menubar » de WAI-ARIA) : Tab s'arrête sur chaque titre ;
     Entrée, Espace ou la flèche qui pointe vers l'intérieur déroulent ; les flèches passent d'un titre à l'autre, d'un
     article à l'autre et, sur une barre couchée, d'un menu déroulé à son voisin ; Début et Fin vont au premier et au
     dernier ; Échap referme, et rend le clavier au titre ; Tab referme, et passe à ce qui suit. À la souris, une fois
     un menu déroulé, survoler un autre titre déroule le sien. Le rang de tabulation d'une barre est celui de ses titres
     (décision 69).
283. **Les mesures sont écrites, comme celles des conteneurs** (décision 225), pour que la fenêtre de bureau, menée à
     part, dessine la même barre : couchée, elle est haute de 30 pixels, ou de la taille de ses lettres plus 16, son
     trait compris ; debout, large de 160, ses titres hauts de même ; un titre couché a la largeur de son texte, plus 12
     de chaque côté ; un article est haut de 28, ou de cette taille plus 14 ; un séparateur prend 9 ; une liste est
     large de 160 au moins, de 360 au plus. Une barre neuve arrive collée en haut de ce qui reste de la fenêtre.
284. **Son état et son apparence sont ceux d'un élément** (troisième lot) : grisée, elle pâlit et rien ne s'y déroule ;
     invisible, sa place reste vide. La police, la taille, la graisse, l'italique et la couleur de ses lettres, son
     fond, son trait — celui qui la sépare de la fenêtre —, l'arrondi : ses listes les prennent avec elle. D'office,
     elle a le fond d'une barre de titre, ses listes celui d'une surface, un trait de 1 pixel à l'encre, des lettres
     maigres de 13 pixels.
285. **Dans l'onglet « Vue web », la fiche règle une entrée à la fois** : « Entrée » choisit le menu, l'article ou le
     séparateur ; « Titre », « Nom », « Grisé », « Mène à » le règlent ; « + Menu », « + Article », « + Séparateur »,
     « Vers le début », « Vers la fin », « Supprimer » changent la liste. Le canevas déroule le menu qu'on règle et
     cerne l'entrée réglée ; un clic sur un titre ou sur une ligne de la barre la désigne. Supprimer un menu retire ses
     articles.
286. **Le format 6 de `vue.ihm.json`**, pour une vue qui a une barre de menus, et pour elle seule : un outil d'avant
     l'écarterait comme une sorte inconnue, et la fenêtre perdrait ses menus sans le dire. Le format des VI ne change
     pas pour une vue. Le numéro a été convenu d'avance avec ce qui est mené à part : 7 est gardé aux VI de rappel.
287. **Le cœur dit ce qu'il écarte** : un menu ou un article sans nom, au nom qui ne convient pas ou déjà pris dans la
     barre ; les articles d'un article, qui seraient un sous-menu ; une barre sans aucun menu ; un article qui mène à un
     écran que la vue n'a pas. Ce sont des avertissements, et la barre garde le reste. Plus de deux cents lignes : la
     vue est refusée. Un bord inconnu vaut « en haut ».
288. **Une page reprise à la main garde ses barres de menus** : « Reprendre la page à la main » écrit chacune comme une
     boîte qui dit ce qu'elle est (`data-filaire`, « kind » : « menu ») — ses menus, son bord, sa variable par son
     nom —, et le module de l'outil la dessine et déroule ses menus. La page apprend chaque choix par l'événement
     `filaire-menu`, sur la boîte de la barre ; le script d'une vue dessinée aussi.
289. **L'aperçu joue la barre** : ses menus s'y déroulent, l'article choisi arrive à la variable du programme simulé —
     le journal le note à chaque choix —, et un article qui mène à un écran y mène.
290. **Ce que le lot ne fait pas** : des sous-menus ; un article qui agit comme un bouton, avec sa propre variable — les
     deux réponses de la carte qu'il n'a pas choisies — ; une case cochée ou un choix parmi plusieurs dans un menu ; une
     icône ; un raccourci écrit à droite d'un article, et qui le déclenche ; une lettre soulignée, qu'Alt appelle ; un
     menu au clic droit ; griser, cacher ou renommer un article depuis le diagramme, pendant l'exécution ; une barre qui
     pousse les autres éléments au lieu de les couvrir ; une liste qui passe devant le bord de son conteneur sur le
     canevas ; une fonction de `filaire`, pour un script, qui choisit un article ; et la face-avant d'un VI, qui vient
     ensuite — annoncé : « La vue web et la face-avant d'abord ».

Le même lot sur la face-avant d'un VI, le 29 décembre. Annoncé à 8 h 23 avec la vue web, et ses réponses de 10 h 36 et
de 10 h 37 valent pour lui : un article écrit son nom dans une variable. Le reste est tranché en le faisant, sans lui,
et dit à la livraison :

291. **La même barre que dans une vue web** : les menus, leurs articles, leurs séparateurs, le bord, le clavier, l'état
     et l'apparence, et la même fiche. « Ajouter une barre de menus » est au clic droit sur la feuille, avec les autres
     décors. Sur une feuille que l'on dispose, la barre choisie déroule le menu qu'on règle ; sur une feuille qui sert,
     elle vit. Comme tout décor, elle a un ID, « Menu1 » d'office, par lequel la vise un nœud « Propriétés » (décision
     190). Ce que les deux éditeurs font d'une barre est écrit une seule fois (`web/js/menuedit.js`).
292. **L'article choisi écrit son nom dans une commande de texte de la face-avant**, une variable du VI ou une variable
     globale (`menuVar`), et cette commande n'a pas à se voir. Une variable locale ou globale qui n'est pas sur la
     face-avant y vient sans se montrer quand on la choisit, et s'en va avec la dernière barre qui la nomme ;
     « Remettre », au menu de la feuille, la montre. La retirer de la feuille ne la délie pas de la barre. Une variable
     qui n'est pas une commande, ou pas un texte, ne reçoit rien : la fiche dit pourquoi.
293. **« Créer sa variable »** : un bouton de la fiche crée une variable locale de texte, la lie à la barre et pose sa
     lecture sur le diagramme, sous le reste. Un VI neuf n'a pas de variable de texte à offrir.
294. **La barre se colle au bord de la fenêtre du programme quand cette face-avant en est l'IHM** : la zone que ses
     réglages lui donnent. Dans un panneau, dans des onglets, au bord de leur intérieur. Sur la feuille d'un VI qui
     n'est pas l'IHM du programme, il n'y a pas de bord : la barre reste où on la pose, et sa fiche le dit.
295. **« Ajuster aux éléments » laisse leur place aux barres collées** : la zone entoure les autres éléments, avec sa
     marge, et les barres vont au-delà.
296. **Pas de « Mène à »** : une face-avant n'a pas d'écrans. Des onglets que dit la même variable montrent l'onglet qui
     porte le nom de l'article : c'est ainsi qu'un menu y change de page.
297. **Quand le VI ne tourne pas, un article choisi règle sa commande**, comme la main sur un champ : l'exécution
     suivante part avec ce nom. Pendant qu'il tourne, chaque choix arrive au diagramme, deux fois de suite le même
     aussi ; le diagramme vide la variable après l'avoir lue, ou une structure d'événements reçoit chaque choix.
298. **Le format 49 des VI**, pour un VI dont la face-avant a une barre de menus, et pour lui seul : un outil d'avant la
     garderait sans la dessiner, et rien ne choisirait plus ses articles. Le numéro a été convenu d'avance avec ce qui
     était mené à part : 47 est celui du nœud « Propriétés », 50 est gardé aux VI de rappel.
299. **Ce que le lot ne fait pas** : ce que ne fait pas la barre d'une vue web (décision 290) ; un exemple qui montre
     une face-avant à barre de menus ; copier ou dupliquer une barre ; choisir son rang dans l'ordre de tabulation — les
     barres y viennent après les autres éléments — ; une barre collée au bord d'une feuille sans fenêtre.

La fenêtre de bureau et la structure d'événements, réunies le 29 décembre : la première a repris `main` après la
seconde, et le raccord des deux est parti avec cette fusion. Tranché en le faisant, sans lui, d'après ce que fait la
fenêtre d'un navigateur. Les numéros 211 à 219, 300 et 301 sont plus haut, avec les cadrans de cette fenêtre :
personne ne renumérote.

302. **Dans une fenêtre de bureau, tout ce que l'utilisateur règle est un événement, comme dans la page** — l'écran
    qu'il choisit aussi, par la variable de l'écran montré —, et fermer la fenêtre presse la commande d'arrêt, dont
    l'événement part de même. Sans commande d'arrêt, une structure qui attend « fenêtre fermée » donne au diagramme ses
    dix secondes pour finir.

La fenêtre de bureau et le nœud « Propriétés », le même jour. Les deux pull requests, la 16 et la 17, étaient ouvertes
sur le même `main` ; la 16 y est entrée la première, et le raccord part avec la 17. Tranché en le faisant, sans lui :

303. **Un réglage que le diagramme écrit refait l'élément dans la fenêtre de bureau sans rien valider ni relâcher** :
    une saisie en cours s'y poursuit, là où la page la valide avant de refaire l'élément. Un réglage retiré rend à
    l'élément son réglage d'office, comme dans la page, et non celui de sa fiche.
304. **Un élément que le diagramme grise ou cache pendant un geste le finit comme s'il perdait le clavier** : la saisie
    en cours d'un champ est prise, ce qu'on tenait est relâché, une liste dépliée se replie sans rien choisir, un menu
    déroulé se referme. Le grisé levé ne lui rend pas le clavier. Un panneau, des onglets font de même pour tout ce
    qu'ils tiennent ; déplacés par le diagramme, ils emportent leur contenu.

Les panneaux, les onglets et la barre de menus dans la fenêtre de bureau, le 29 décembre — la même demande du
28 décembre à 20 h 26 : « l'on pourrait également mettre plusieurs panels dans une vue aussi à la façon d'un
labwindows/CVI et il faudrait également pouvoir mettre un menuBar(et pouvoir choisir de le mettre en haut, sur le coté
etc...). l'idéal serait que tous cela soit sur les differents types d'IHM ». Ce que le designer a appris à poser
(décisions 220 à 245, et 269 à 290), la fenêtre de bureau le dessine. Annoncé le 29 décembre à 12 h 46 (temps
universel) : « Je continue avec les panneaux et les onglets dans cette fenêtre. » Tranché en le faisant, sans lui, et
dit à la livraison.

305. **La fenêtre de bureau dessine les panneaux, les onglets et la barre de menus**, avec le même designer, le même
    format et les mêmes variables que la page. Il ne reste à la fenêtre du navigateur que ce qui ne vit que dans un
    navigateur (décision 103), et l'outil n'avertit plus que de cela.
306. **La page fait foi, pour les gestes comme pour les mesures.** Les boîtes — un conteneur, son intérieur, chaque
    onglet, chaque titre, chaque liste — ont été relevées dans Chromium et dans la fenêtre, sur les quatre bords, avec
    des lettres et des bordures réglées, dans les deux thèmes, fenêtre agrandie ou réduite. Puis les mêmes suites de
    gestes ont été jouées des deux côtés : cent cinquante touches et deux cent quarante-huit gestes de souris sur les
    menus, vingt-huit entre écrans et menus, vingt et un entre onglets et panneaux. À chaque pas, ce qui est ouvert, ce
    qui a le clavier et ce que la variable a reçu sont les mêmes, sauf ce que dit la décision 313.
307. **Un conteneur se dessine avec ce qu'il tient, à son rang, et coupe ce qui en dépasse.** Ce qu'il couvre ne
    s'atteint pas à travers lui, ni d'un clic, ni de la molette ; une barre de menus de même. Grisés ou invisibles, ils
    laissent tout passer, comme dans la page.
308. **Une liste, un texte de plusieurs lignes passent sous ce qui les couvre.** Dear ImGui les dessine après tout le
    reste : un élément posé sur eux passait dessous, une limite dite au premier lot. La fenêtre reprend leur dessin à
    leur rang.
309. **Changer d'onglet, c'est changer d'écran** : ce qu'on écrivait est pris, ce qu'on tenait est relâché, le clavier
    n'est plus à rien. Un défaut du premier lot, trouvé en comparant et corrigé : un bouton d'écran qui s'en allait avec
    son écran gardait le clavier, et l'avait encore au retour.
310. **La barre de menus est dessinée par la fenêtre, pas demandée à Windows.** Un menu de Windows ne se pose qu'en
    haut, hors de la vue, sans les lettres ni les couleurs qu'on règle ; la barre du designer se colle à n'importe quel
    bord, à plusieurs, ou se pose dans un panneau. Ses listes restent dans la fenêtre du programme : trop longue, une
    liste défile.
311. **Un menu se referme de lui-même** quand la fenêtre perd la main ou change de taille, quand la vue défile, quand
    une boîte de dialogue s'ouvre, quand la barre se grise, se cache ou s'en va avec son écran. Le clavier qui était à
    l'un de ses articles n'est plus à rien, et Tab repart de la barre : ce qu'un navigateur fait d'un élément qui
    disparaît.
312. **Un doigt ne survole rien.** À la souris, un menu déroulé, passer sur un autre titre déroule le sien ; au doigt,
    c'est l'appui qui le fait. Joué par le pilote des essais, pas sur un écran tactile.
313. **Ce qui s'écarte encore de la page** : la largeur d'un titre, d'un article, d'un onglet, qui suit celle de ses
    lettres (décision 219) — six pixels au plus, sur un long article ; au dernier arrêt de la vue, Tab revient au
    premier, quand une page passe la main au navigateur. Trois autres écarts, vus en comparant, étaient des défauts de
    la page, corrigés le même jour : une liste trop longue sortait de la fenêtre dans une vue agrandie de plus d'un
    dixième ; dans une telle liste, l'article où passe le clavier restait hors de vue ; avec des lettres de plus de
    35 px, un article prenait plus que la hauteur écrite plus haut (la taille plus 14).

Les VI de rappel, le 29 décembre : la seconde des deux façons qu'il a choisies par carte le 28 à 20 h 45. Tranché en le
faisant, sans lui, et dit à la livraison ; les trois premières lui ont été annoncées à 9 h 33, sans réponse. Les numéros
314 à 319 restent à la fenêtre de bureau : personne ne renumérote.

320. **Un champ, « Au changement », dans la fiche d'une commande**, sur la face-avant et dans la vue web : un VI du
     projet, que l'IHM appelle chaque fois que l'utilisateur règle cette commande. C'est la fonction de rappel d'un
     contrôle de LabWindows/CVI, pour un seul événement d'abord : la valeur a changé.
321. **Le VI reçoit l'événement par le nom de ses entrées** — « source de l'événement », « valeur », « valeur d'avant »,
     « instant (ms) », ou « source », « avant », « instant » —, ceux des bornes d'un cadre de la structure d'événements.
     Aucune n'est obligatoire ; une autre entrée garde sa valeur initiale. Une entrée « valeur » de type texte reçoit
     toute valeur, écrite : un même VI sert des commandes de types différents.
322. **Trois blocs, ceux de LabWindows/CVI** : « Exécuter l'IHM », qui attend et appelle ; « Traiter les événements »,
     qui appelle ce qui attend et rend la main, pour une boucle ; « Quitter l'IHM ».
323. **Rien n'est appelé tant que le diagramme n'exécute pas l'IHM.** L'autre voie était que la fenêtre appelle les VI
     d'elle-même : deux diagrammes auraient tourné à la fois sur les mêmes variables, sans que le dessin le montre.
     Oublier « Exécuter l'IHM » est signalé.
324. **Un seul VI de rappel à la fois, dans l'ordre des gestes**, dans la tâche qui exécute l'IHM. Un VI qui dure
     retarde les suivants, qui attendent ; la fenêtre répond toujours.
325. **« Quitter l'IHM » rend la main, avec un code, sans fermer la fenêtre** : le diagramme continue après « Exécuter
     l'IHM », et peut l'exécuter de nouveau. Demandé avant que rien ne l'exécute, il attend le prochain.
326. **La fenêtre fermée rend la main aussi**, « fenêtre fermée » à vrai : pas de VI de rappel pour la fermeture. Sans
     fenêtre, « Exécuter l'IHM » rend la main aussitôt, de même.
327. **Dans un VI de rappel, « Exécuter l'IHM » est une erreur** — à la vérification, ou à l'exécution, de code −21 — et
     « Traiter les événements » ne traite rien : c'est l'IHM qui appelle ce VI.
328. **Un bouton armé reste enfoncé le temps de son VI de rappel**, et s'y lit vrai, comme le temps d'un cadre de la
     structure d'événements (décision 126).
329. **Une erreur que rien n'attrape dans un VI de rappel sort par le bloc qui exécute l'IHM** : une gestion d'erreur
     autour de lui l'attrape, comme pour un sous-VI.
330. **Ce qui ne peut pas être un VI de rappel est refusé** à la vérification, et la liste ne l'offre pas quand elle le
     sait : un membre de classe, un VI générique ou surchargé, une entrée répétable, le VI d'où part le programme ou un
     VI qui l'appelle. Une référence, un objet ne passent pas non plus.
331. **Une commande qui a un VI de rappel sert au VI**, sans aucun nœud : un bouton « Quitter » n'a rien à faire sur le
     diagramme. Son VI de rappel retiré, si plus rien ne se sert d'elle, elle quitte le VI, et un message le dit. Une
     commande de la vue web sert de même au VI principal ; elle le quitte, elle, à la modification suivante de ce VI.
332. **Un élément passé en indicateur garde son VI de rappel**, que rien n'appelle : la fiche et la vérification le
     disent. Redevenu commande, il l'a encore.
333. **Dans une vue, plusieurs éléments peuvent régler la même commande** : leurs VI sont appelés à chaque geste, fait
     sur l'un ou sur l'autre, dans l'ordre des éléments, un VI nommé deux fois une seule.
334. **Une page écrite à la main n'appelle aucun VI** : rien n'y dit quelle commande est quel élément. « Reprendre la
     page à la main » le dit avant de le faire.
335. **« Nouveau VI de rappel… » crée le VI**, ses quatre entrées déjà lues sur son diagramme, le donne à la commande,
     et l'ouvre. Nom proposé : « Au changement de consigne ». (Depuis la décision 356, « Nouveau VI… », dans la liste.)
336. **Dans l'arborescence, un VI de rappel se range sous le VI dont l'IHM l'appelle**, comme un sous-VI.
337. **Un VI de rappel renommé est suivi** par les commandes qui le nomment, dans les faces-avant et dans la vue ;
     **supprimé, il est signalé**, et rien ne se récrit.
338. **Un message qui parle d'un élément y mène** : la face-avant s'ouvre, l'élément choisi. Une commande n'a pas
     forcément de nœud à montrer sur le diagramme.
339. **Deux variables qui n'en font plus qu'une** : le VI de rappel de l'une passe à l'autre, si elle n'en a pas ; sinon
     il se perd, et un message le dit. Une barre de menus, des onglets de la face-avant suivent la variable, avec le
     leur.
340. **Les deux façons vivent ensemble** : la même commande peut avoir un VI de rappel et un cadre de structure
     d'événements ; chacun reçoit son exemplaire de chaque geste.
341. **Le format 50 des VI et le format 7 de la vue web**, pour qui a un VI de rappel et pour lui seul.
342. **Un exemple, `DemoRappels`** : une alimentation de laboratoire dont le diagramme principal n'a que « Exécuter
     l'IHM » à attendre. Ses indicateurs sont des variables globales, puisqu'un VI de rappel ne voit pas les variables
     du VI principal.
343. **Une barre de menus, des onglets ont le même champ**, dans une vue web et sur une face-avant : le VI est appelé à
     chaque article choisi, à chaque onglet montré par l'utilisateur, et reçoit le nom de l'un ou de l'autre. Il suit
     leur variable, comme pour une commande : sans elle, ou quand elle est un indicateur, il ne serait jamais appelé, et
     l'outil le dit. Un VI par barre, pas un par article. Cette variable, la feuille n'a pas à la montrer, ni le
     diagramme à la lire : le VI de rappel suffit à la garder dans le VI.

Les gestes sur un élément, le 29 décembre : la suite des deux façons, dans la même annonce de 9 h 33 — « Le clic, la
touche et le focus viendront après » —, restée sans réponse. Tranché en le faisant, sans lui, et dit à la livraison.

344. **Cinq gestes de plus, sur n'importe quel élément** : le clic, le double clic, la touche, le focus reçu, le focus
     perdu. Un texte, une image, un voyant, un panneau en ont comme une commande : cliquer un titre est aussi « un
     action sur le controle ».
345. **Les deux façons les reçoivent**, avec les mêmes règles : un cadre de la structure d'événements en attend, à côté
     des valeurs changées ; et la fiche d'un élément nomme un VI de rappel pour chacun — « Au clic », « Au double
     clic », « À une touche », « Au focus reçu », « Au focus perdu ».
346. **Dans une structure, un geste se choisit par l'élément** : par la variable qu'il montre, s'il en montre une — tous
     les éléments qui la montrent y répondent —, sinon par son ID. Le clic, le double clic et la touche s'attendent
     aussi dans toute la fenêtre.
347. **Un geste ne porte pas de valeur.** Le cadre lit ce qu'il attendait — la variable par son nom, l'élément par son
     ID —, le geste en un mot, l'endroit d'un clic, la touche ; la valeur se lit par la variable. Un VI de rappel, qui
     ne voit pas les variables du VI principal, reçoit, lui, ce que vaut celle que montre l'élément.
348. **Le clic vient après ce qu'il règle** : un bouton cliqué change de valeur, puis dit son clic. Un programme qui
     attend les deux reçoit deux événements, toujours dans cet ordre.
349. **Un geste vaut pour l'élément où il est fait, puis pour ce qui le contient**, de l'intérieur vers le dehors, puis
     pour la fenêtre : cliquer un voyant posé dans un panneau, c'est aussi cliquer le panneau. Le clavier ne quitte pas
     un panneau tant qu'il passe d'un de ses éléments à l'autre.
350. **Un clic est celui du bouton principal, ou du doigt**, sans avoir glissé de plus de quatre pixels. Ni le clic
     droit, ni la souris qui passe, ni la molette : ils demanderaient un menu à dérouler, ou feraient des centaines
     d'événements par seconde.
351. **Une touche se dit comme un menu écrit ses raccourcis** : « A », « Entrée », « Ctrl+S », « Maj+Tab » ; un autre
     caractère, tel qu'il s'écrit. Ce sont les noms de « Touche enfoncée ? » et d'« Appuyer sur des touches ».
352. **Une touche que le programme attend est à lui** : F5 ne recharge plus la page, Ctrl+S n'ouvre plus rien. Ce qui
     sert à écrire dans un champ — copier, coller, tout sélectionner, annuler — reste au champ. Dans l'éditeur, une
     touche n'est au VI qui tourne que sur sa face-avant, et les raccourcis de l'éditeur lui restent tous.
353. **La touche et le focus viennent à ce qui prend le clavier** : une commande, une liste, un graphe, un tableur, un
     arbre, et ce qui les contient. La fiche d'un texte, d'un voyant n'offre pas ces champs, et la vérification signale
     un geste qui ne viendra jamais — celui-là, ou celui d'un élément qu'aucune IHM ne montre.
354. **Un texte, un cadre dont on attend un clic prennent la souris**, et la flèche y devient une main. Sans cela ils la
     laissent, comme avant, à ce qu'ils couvrent.
355. **Un élément grisé n'annonce rien** ; une page écrite à la main et l'aperçu d'une vue non plus. La fenêtre
     n'annonce que ce que le programme attend : elle l'apprend de lui en s'ouvrant.
356. **La fiche reste courte** : « Au clic » s'y voit toujours, les autres sous « Autres événements… », et un champ qui
     sert reste montré. « Nouveau VI… » passe à la fin de la liste, à la place du bouton de la décision 335 : il y en
     aurait eu un par champ.
357. **Le format 51 des VI et le format 9 de la vue web**, pour qui se sert d'un geste, et pour lui seul ; le 8 est
     celui du tableur et de l'arbre.
358. **Copiés dans un autre VI, un cadre et un nœud « Propriétés » y visent le décor du même ID**, ou disent qu'il n'y
     en a pas. Le nœud visait jusque-là, sans rien dire, le décor que le fichier de cet autre VI numérote pareil.

Le nœud « Méthode », le 30 décembre : la fin du même lot — « l'équivalent d'un noeud de propriétés / invoke nodes »,
dans sa demande du 28 décembre à 20 h 26 —, annoncée le 29 à 9 h 33 : « puis le nœud « Méthode » ». Tranché en le
faisant, sans lui, et dit à la livraison.

400. **Un nœud à part, « Méthode », à côté de « Propriétés »** : un réglage dit ce qu'un élément est, et se relit ; une
     méthode lui fait faire quelque chose, une fois. C'est l'Invoke Node de LabVIEW, que sa demande nomme, et les
     fonctions `SetActiveCtrl`, `DefaultCtrl`, `DefaultPanel` et `ClearStripChart` de LabWindows/CVI.
401. **Six méthodes** : « Donner le clavier », « Remettre à la valeur initiale », « Effacer le graphe », « Montrer une
     ligne », « Mettre au premier plan », « Fermer la fenêtre ». Les quatre premières s'adressent à un élément — la
     remise, à la fenêtre aussi —, les deux dernières à la fenêtre.
402. **L'aspect du nœud « Propriétés »** qu'il a choisi (décision 192) : l'onglet à la couleur, le pictogramme et l'ID
     de la cible. Une seule rangée dessous dit ce que le nœud fait, derrière une flèche ; la fenêtre a son pictogramme,
     et le gris d'un décor.
403. **Les cibles de « Propriétés », et la fenêtre.** Une variable vaut pour tous les éléments qui la montrent. La
     fenêtre, une variable globale, un élément de la vue web se visent de n'importe quel VI ; une variable du VI, un
     décor de sa face-avant, de ce VI seulement.
404. **Le nœud n'a ni sortie ni broche d'ordre** : sans fil entre eux, deux nœuds s'exécutent de gauche à droite, comme
     deux nœuds « Propriétés ». Le diagramme n'attend pas que la fenêtre ait obéi, et ne l'apprend pas : une fenêtre
     peut dormir, réduite.
405. **Ce qu'il fait faire se fait une fois**, après les valeurs et les réglages que le diagramme a écrits avant. La
     même méthode de la même cible remplace celle que la fenêtre n'a pas encore lue ; donnée avant que la fenêtre
     s'ouvre, elle l'attend ; une page rechargée ne la refait pas.
406. **Remettre à la valeur initiale n'est pas un geste** : la variable reprend la valeur de sa fiche, comme si le
     diagramme l'écrivait. Ni événement, ni VI de rappel (décision 119).
407. **D'un panneau, d'onglets, de la fenêtre, on remet toutes les commandes qui s'y trouvent**, à toute profondeur.
     L'onglet et l'écran montrés, l'article choisi d'une barre de menus restent ce qu'ils sont, à moins qu'un élément
     montre leur variable. Une commande que le diagramme ne lit pas se remet comme les autres.
408. **Donner le clavier à un élément, c'est y arriver par la touche Tab** : tout le texte d'un champ est choisi, la
     frappe le remplace. D'un panneau, d'onglets, il va au premier élément qui le prend. Un élément grisé, caché, sur un
     autre onglet ou un autre écran ne le prend pas, et le clavier reste où il est ; une boîte de dialogue le garde
     jusqu'à sa réponse.
409. **Un champ qui a le clavier montre ce que le programme y écrit**, sauf ce qu'on est en train d'y taper, jusqu'à ce
     que ce soit validé, abandonné ou quitté. De même une glissière, un bouton rotatif ne sautent pas sous la main qui
     les tient ; lâchés, ils montrent la valeur du programme. C'est la règle de toutes les IHM, avec ou sans ce nœud,
     dans la page et dans la fenêtre de bureau. Un champ gardait jusque-là son ancien texte tant qu'il avait le
     clavier : le champ que le diagramme vide et à qui il rend le clavier ne se serait pas vidé.
410. **Effacer un graphe déroulant efface tout ce qu'il trace**, « Tracer aussi » compris : ses numéros et son temps
     repartent de zéro. Un graphe, un graphe XY montrent un tableau : le diagramme l'écrit vide.
411. **« Montrer une ligne » la met en haut**, d'un texte à plusieurs lignes, d'une liste ou d'un tableur. La première
     est la ligne 0 ; −1, ce que vaut l'entrée sans fil, ou un nombre trop grand montre la dernière. Sur un autre onglet
     ou un autre écran, l'élément la montre quand on y vient. L'utilisateur garde ensuite la main : rien ne le ramène à
     cette ligne.
412. **Fermer la fenêtre passe par le chemin de la croix**, même là où elle est absente ou inactive : la commande
     d'arrêt, « fenêtre fermée », puis dix secondes au diagramme pour finir. Une page que le navigateur ne laisse pas se
     fermer le dit, et le programme finit quand même, cinq secondes après.
413. **Mettre au premier plan passe la fenêtre devant les autres, même réduite, sans l'y épingler.** Windows peut
     laisser le clavier à la fenêtre où l'on travaille : le bouton du programme clignote alors dans la barre des tâches.
     Pour la fenêtre d'un navigateur, sous Windows seulement ; un VI exécuté dans l'éditeur n'a pas de fenêtre à lui.
414. **Une cible qui change garde la méthode si elle l'a** ; sinon le nœud prend celle qui n'est faite que pour elle, ou
     la première. Dans la vérification, une méthode que la cible n'a pas, une cible que rien ne montre sont des
     avertissements : le nœud ne fait rien. Ce qui ne peut pas avoir de sens est une erreur : pas de cible, pas de
     méthode, la méthode d'un élément pour la fenêtre.
415. **Le format 52 des VI**, pour qui a ce nœud et pour lui seul. Le format d'une vue ne change pas : une méthode est
     au diagramme.
416. **Un exemple, `DemoMethodes`** : un essai et son carnet. Une remarque tapée s'ajoute au carnet, qui montre toujours
     sa dernière ligne, et le champ se vide en gardant le clavier ; « Nouvel essai » efface le graphe et remet
     l'amplitude ; « Revenir devant dans 3 s » laisse le temps de couvrir la fenêtre ; « Quitter » la ferme.
417. **Ce que le lot ne fait pas** : choisir une ligne, une case ou une branche ; montrer un article ; dérouler un
     menu ; poser le curseur dans un texte ; montrer une branche d'un arbre ; dire au diagramme que c'est fait.

Ce qu'un tableur et un arbre disent au diagramme, le 30 décembre : le début du lot D. Annoncé à 1 h 54 (temps
universel) : « Le lot suivant, tel que je le comprends : ce que le tableur et l'arbre ne disent pas encore au diagramme.
Quatre gestes de plus, pour la structure d'événements et pour les VI de rappel : une case changée et une case choisie,
avec leur ligne et leur colonne ; une branche ouverte et une branche refermée, avec leur nom. Ensuite, viser un élément
par son ID sur un fil, pour qu'un même sous-VI serve à plusieurs. Je commence sans attendre. » Fait sans réponse, au
milieu de la nuit pour lui : ce qui suit est tranché sans lui, et dit à la livraison.

418. **Quatre gestes de plus, chacun à une seule forme** : « case changée » et « case choisie » sont à un tableur,
     « branche ouverte » et « branche refermée » à un arbre. Une structure d'événements et un VI de rappel les
     reçoivent, sur la face-avant, dans une vue web dessinée et dans sa fenêtre de bureau. LabWindows/CVI les a :
     `EVENT_COMMIT` et `EVENT_ACTIVE_CELL_CHANGE` pour une table, `EVENT_EXPAND` et `EVENT_COLLAPSE` pour un arbre.
419. **Seul l'élément les entend** : ni le panneau qui le contient, ni la fenêtre, à la différence d'un clic (décision
     349). Une ligne et une colonne ne veulent rien dire sans leur tableur.
420. **Une case se dit par sa ligne, sa colonne et le nom de cette colonne.** La ligne et la colonne sont des rangs dans
     la valeur de la variable, à partir de 0 : le diagramme s'en sert tels quels pour lire la case, même quand la fiche
     cache une colonne ou la déplace. Le nom est celui du champ du cluster, et non le titre écrit dans la fiche.
421. **« Case changée » vient case par case** : une fois pour chaque case que le geste a réglée et dont la valeur n'est
     plus la même, dans l'ordre où on les lit. Coller quatre cases en fait quatre. Au-delà de mille cases d'un seul
     geste, un seul événement le dit, sans ligne ni colonne (−1, −1) : le diagramme relit tout.
422. **Ajouter, retirer, déplacer une ligne ou une colonne ne change aucune case** : la valeur a changé, et c'est cet
     événement-là qui le dit, comme avant. Renommer une clé d'un dictionnaire change sa case.
423. **« Case choisie » vient une fois par geste**, à sa fin, et si la case n'est plus celle que l'utilisateur avait
     choisie : tirer la souris sur une plage ne fait pas un événement par case traversée. Une ligne entière, prise par
     son numéro, a −1 pour colonne ; une colonne entière, prise par son titre, −1 pour ligne.
424. **Une branche se dit par son nom**, celui que reçoit la variable de l'arbre. Le chevron, le double clic, les
     flèches du clavier l'ouvrent et la referment ; « * », qui ouvre tout ce qui est dessous, annonce chaque branche
     qu'il ouvre. Celle que le programme fait voir en choisissant une de ses feuilles s'ouvre sans rien annoncer : seul
     un geste fait un événement (décision 119).
425. **Un indicateur dit la case qu'on y choisit, la branche qu'on y ouvre**, et jamais une case changée, puisqu'on n'y
     règle rien. Sa fiche n'offre donc pas « À une case changée », et la vérification signale un cadre qui l'attendrait.
426. **Le même ordre partout** : la valeur changée, la touche ou le clic qui l'a fait, les cases changées, la case
     choisie. Un même scénario de 84 gestes se joue dans la page et dans la fenêtre de bureau, et doit y donner les
     mêmes annonces.
427. **Trois bornes de plus dans un cadre**, « L », « C » et « n », et trois entrées de plus pour un VI de rappel :
     « ligne », « colonne », et « nom de la colonne » ou « branche ». Elles ne sont là que pour un geste qui les
     remplit.
428. **La fiche montre ces champs d'emblée**, à côté d'« Au clic » (décision 356) : c'est ce qu'on attend d'abord d'un
     tableur, d'un arbre. Le menu « Attendre un geste… » les range à part, et dit où trouver la forme quand l'IHM ne l'a
     pas.
429. **Le format 53 des VI et le format 10 de la vue web**, pour qui se sert d'un de ces quatre gestes, et pour lui
     seul.
430. **Un exemple, `DemoCases`** : le relevé de cinq cotes et son contrôle. Une mesure tapée ne fait contrôler que sa
     ligne, ce que compte la dernière colonne ; les cotes d'une pièce ne sont lues qu'à la première ouverture de sa
     branche.
431. **Ce que le lot ne fait pas** : dire quelle ligne a été ajoutée, retirée ou déplacée ; annoncer la largeur d'une
     colonne ; refuser une saisie ; déplacer une branche.

Viser un élément reçu sur un fil, le 30 décembre : la fin du lot D, dans la même annonce de 1 h 54 — « viser un élément
par son ID sur un fil, pour qu'un même sous-VI serve à plusieurs ». Tranché en le faisant, sans lui, et dit à la
livraison.

432. **« Propriétés » et « Méthode » ont une cible de plus : « Un élément reçu sur un fil ».** Le nœud prend une entrée
     « ID », un texte, dans son en-tête ; ses lignes, sa méthode restent ce qu'elles sont. C'est la référence de
     commande de LabVIEW, par un nom : un texte se compose dans une boucle, se compare, se range dans un tableau, se lit
     sur un fil.
433. **L'ID est celui que l'on connaît déjà** : celui de la fiche d'un élément, ou le nom d'une variable, et tous les
     éléments qui la montrent y répondent. C'est ce que donnent la borne « source » d'un cadre et l'entrée « source »
     d'un VI de rappel, qui se câblent droit sur le nœud.
434. **De deux qui portent le même nom, l'élément de la vue passe d'abord**, puis le décor de la face-avant, puis la
     variable. La face-avant est celle d'où part le programme : le VI principal, ou le VI qu'on exécute seul dans
     l'éditeur.
435. **Un tel nœud va dans n'importe quel VI**, un sous-VI, un VI de rappel, et « Créer un sous-VI » le prend, ce que
     refuse un nœud qui vise une variable de son VI ou un décor de sa face-avant : c'est fait pour cela.
436. **La sorte d'élément qu'on attend se dit, ou non.** Dite, le nœud porte son nom et n'offre que ce qu'elle a ; tue,
     il offre les réglages et les méthodes de tout ce que montrent les IHM du projet.
437. **Un ID que rien ne porte est une erreur**, qui dit l'ID et qu'« Intercepter les erreurs » reçoit (code −22) : une
     faute de frappe se voit. Un texte vide ne vise rien, sans erreur, comme l'élément d'une face-avant que ce programme
     ne montre pas, et comme une variable qui change sans qu'un élément la montre, celle d'une page écrite à la main.
     Le réglage, la méthode que l'élément reçu n'a pas ne font rien ; la lecture rend le réglage absent.
438. **Une constante câblée sur « ID » propose les ID des IHM du projet**, à l'entrée d'un sous-VI qui y mène aussi ;
     l'outil avertit quand elle en donne un que rien ne porte.
439. **Cette constante suit l'élément qui change d'ID**, comme un nœud qui le vise (décision 198) : un élément de la vue
     web, dans tous les VI ; un décor, une variable de la face-avant du VI principal, dans ce VI. Un ID composé,
     « Voie » et un numéro, un tableau de textes ne suivent pas.
440. **Le format 54 des VI**, pour qui a un tel nœud, et pour lui seul. Le format d'une vue ne change pas.
441. **Un exemple, `DemoVoies`** : un banc de huit voies. Une boucle prépare huit boutons rotatifs — leur nom, leur
     maximum, un repère à la tension nominale —, un seul VI de rappel les surveille, et un autre les remet à zéro.
442. **Ce que le lot ne fait pas** : lire ou écrire la valeur d'un élément reçu ; donner au diagramme la liste des
     éléments de l'IHM ; créer ou retirer un élément pendant que le programme tourne.

Les éléments d'une IHM, sixième lot : un tableur et un arbre, le 29 décembre — « un tableurs, des tree », dans sa demande
du 28 décembre à 20 h 26. Les deux cartes posées à 14 h 59 étaient sans réponse : les décisions 360 et 372 suivent ce
qu'elles conseillaient, et qu'il a choisi le lendemain, 30 décembre, à 11 h 00. Le reste est tranché en le faisant, sans
lui, et lui est dit à la livraison.

360. **Un tableur montre une variable du diagramme**, et non une feuille de calcul à lui. C'est une forme de plus
     (`table`, « Tableur »), que l'on choisit dans la fiche comme un cadran ou une liste. Elle convient à un tableau de
     clusters — une ligne par élément, une colonne par champ —, à un tableau de valeurs simples — une seule colonne,
     « Valeur » —, à un tableau à deux dimensions et à une matrice — une case par valeur —, à un dictionnaire — ses
     clés, puis leur valeur, ou les champs de leur cluster. Un tableau de trois dimensions et plus garde son texte.
361. **Ses colonnes viennent du type** : leurs titres sont les noms des champs, et un champ ajouté au cluster s'y montre
     de lui-même, après les autres. « Colonnes », dans la fiche, en règle une à la fois : son titre, sa largeur, ses
     décimales, si on la voit, et sa place. Le modèle garde l'identifiant du champ : le renommer ne défait rien. Un
     tableau à deux dimensions a autant de colonnes que sa plus longue rangée, numérotées à partir de 0 ; la fiche peut
     en nommer davantage, qui se montrent même vides, et ne les déplace pas.
362. **Une case se règle selon son type** : un nombre, un texte se tapent ; un booléen se coche d'un clic ; une
     énumération se choisit dans sa liste. Un cluster dans une case se lit, sur une ligne, et ne s'y règle pas. Une
     saisie qui ne convient pas reste ouverte, marquée, et dit ce que la case attend ; cliquer ailleurs l'abandonne.
363. **Les touches sont celles d'un tableur du bureau.** Taper remplace ce que dit la case ; Entrée, F2 ou un
     double-clic l'ouvrent ; Entrée valide et descend, Tab valide et va à droite, Échap rend ce qu'il y avait. Les
     flèches, Page précédente et suivante, Début et Fin mènent d'une case à l'autre, Ctrl au bout, et Maj étend ce
     qu'on choisit. Hors d'une saisie, Tab passe à l'élément suivant, comme partout dans la fenêtre.
364. **Un geste, une valeur.** À chaque case validée, à chaque ligne ajoutée, le diagramme reçoit le tableau entier, une
     fois ; il ne voit pas un geste à moitié fait. Ce que le programme écrit pendant une saisie se montre autour
     d'elle ; validée, elle ne change que sa case, dans le tableau du moment, et si sa ligne n'est plus là, elle est
     abandonnée.
365. **Une commande ajoute, retire et déplace ses lignes** : « + Ligne », Inser, « × », Ctrl+Suppr, Alt et une flèche.
     Un dictionnaire a « + Clé », dont on tape aussitôt le nom, et range ses clés lui-même ; un tableau à deux dimensions
     a aussi des colonnes à ajouter et à retirer. « Ajouter des lignes », à « Non » : seules ses cases se règlent.
366. **Copier et coller échangent du texte avec les tableurs du bureau** : une tabulation entre deux cases, une fin de
     ligne entre deux rangées, les nombres avec toutes leurs décimales, à la virgule ou au point selon la langue du
     navigateur. Coller ajoute les lignes qui manquent ; une case qui ne prend pas ce qu'on y colle garde sa valeur, et
     le pied du tableur les compte, le temps qu'on le lise.
367. **Seul ce qu'on voit est dessiné** : vingt mille lignes de douze colonnes défilent comme vingt. Une case réglée y
     renvoie pourtant tout le tableau, et prend alors une seconde (mesuré ici, dans Chromium).
368. **Une largeur tirée à la souris vaut jusqu'à la fermeture de la fenêtre**, comme le zoom d'un graphe : celle qui
     dure est celle de la fiche. Un double-clic sur le bord du titre la rend à la colonne.
369. **Le reste de la fiche d'un tableur** : la ligne des titres, qui reste en vue ; le rang des lignes, à partir de 0
     comme sur le diagramme ; une ligne sur deux teintée ; pour un indicateur, « Suivre la fin », qui garde en vue la
     dernière ligne que le diagramme ajoute, tant qu'on n'a pas remonté.
370. **Un tableau de clusters commence vide** : un VI n'en garde pas de valeur initiale. Pour des lignes au départ, le
     diagramme les écrit dans une variable locale que la vue montre en commande ; l'exemple le fait.
371. **Un arbre choisit un nom parmi des branches rangées les unes dans les autres** : c'est une forme (`tree`,
     « Arbre ») d'un texte. Un clic sur une branche, et la commande vaut son nom, que le diagramme lit et compare — comme
     l'article d'une barre de menus (sa réponse du 29 décembre, 10 h 37).
372. **Ses branches sont dessinées dans la fiche, ou données en marche** par un tableau de textes du diagramme, commande
     ou indicateur : un chemin par texte, « Moteur/Vitesse ». Ce qui sépare deux branches se règle : « / » d'office,
     « \ » pour des dossiers de Windows.
373. **Le diagramme reçoit un nom, pas un titre.** Celui d'une branche dessinée suit la règle des autres noms — sans
     accent ni espace, une fois dans l'arbre — ; celui d'une branche donnée est le texte du tableau, tel qu'il l'écrit.
374. **Ouvrir n'est pas choisir** : le chevron, ou un double-clic, ouvre et referme. Une branche qui en contient d'autres
     se choisit comme une autre. Le diagramme ne sait pas lesquelles sont ouvertes ; depuis le 30 décembre, il peut
     attendre le geste qui en ouvre ou en referme une (décisions 418 à 431).
375. **Un indicateur suit le diagramme** : la branche qu'il nomme est marquée, et l'arbre s'ouvre jusqu'à elle, une fois
     par valeur — on peut la refermer ensuite. Un nom qu'aucune branche ne porte n'en marque aucune.
376. **Au clavier, les flèches choisissent aussitôt**, comme dans une liste déroulante ; une branche grisée se traverse
     sans se choisir. → ouvre, ← referme puis remonte, une lettre va au titre qui commence par elle.
377. **Cinq cents branches dessinées au plus, sur huit étages.** Celles que donne un tableau ne se comptent pas, et
     seules celles qu'on voit sont dessinées.
378. **Les branches se règlent une à une dans la fiche**, comme les articles d'une barre de menus : un titre, un nom,
     grisée, ouverte au départ ; des boutons pour en ajouter, les monter, les descendre, les ranger l'une dans l'autre.
     L'arbre qu'on vient de poser en a deux, pour qu'on voie ce qu'il fait.
379. **Un clic dans l'élément choisi désigne ce que sa fiche règle** : le titre d'une colonne, une branche. La feuille le
     cerne.
380. **Le format 8 de `vue.ihm.json`**, pour une vue qui a un tableur ou un arbre, et pour elle seule ; le 7 est celui
     des VI de rappel. Le format des VI ne monte pas : comme pour un cadran (décision 96), la forme est un mot que le
     cœur garde, et l'outil d'avant dessine à sa place la forme d'office du type.
381. **Le nœud « Propriétés » lit et écrit leurs réglages simples** — les titres, le rang, les rayures, l'ajout de
     lignes, le suivi, les décimales, « Tout ouvert », le séparateur, l'apparence —, pas les colonnes ni les branches,
     qui sont des listes, comme les zones d'un cadran.
382. **La fenêtre de bureau montre un champ de texte à leur place**, jusqu'à ce qu'elle les dessine — depuis le même
     jour : décision 314 — ; la fiche de la vue, celle de l'élément et l'onglet « Erreurs » le disaient.
383. **Un exemple, `DemoVueTableur`** : un devis. Un arbre range le catalogue, dont les branches sont les articles d'un
     tarif ; « Ajouter au devis » y met celui qu'on a choisi. Trois tableurs : les lignes du devis et le tarif, qui se
     règlent, et les montants, que le diagramme calcule ; un grand afficheur donne le total.
384. **Ce que le lot ne fait pas** : ni formule, ni tri, ni filtre ; pas d'annulation dans la fenêtre du programme — une
     ligne retirée l'est — ; pas de variable qui reçoive la ligne ou la case choisie — un événement les donne depuis le
     30 décembre (décisions 420 et 423) — ; pas de couleur par case ; pas d'image, ni de case à cocher, devant une
     branche.

Le tableur et l'arbre dans la fenêtre de bureau, le 29 décembre — la même demande du 28 décembre à 20 h 26 : « un
tableurs, des tree […] l'idéal serait que tous cela soit sur les differents types d'IHM ». Ce que le designer a appris à
poser (décisions 360 à 384), la fenêtre de bureau le dessine. Annoncé le 29 décembre à 15 h 38 (temps universel) : « La
suite dans ce fil : y dessiner le tableur et l'arbre, dès que le designer les aura apportés à la vue web. » Tranché en
le faisant, sans lui, et dit à la livraison.

314. **La fenêtre de bureau dessine le tableur et l'arbre**, avec le même designer, le même format et les mêmes
     variables que la page, qui fait foi pour les mesures, les couleurs et les gestes (décision 306). Deux cent
     cinquante gestes environ ont été joués dans Chromium et dans la fenêtre ; à chaque pas, ce qui est choisi, ce qui
     est écrit, ce qui a le clavier et ce que la variable a reçu sont les mêmes. Elle dessine donc toutes les formes que
     le designer sait poser, sauf le bloc de HTML.
315. **Copier et coller passent par le presse-papiers du système**, comme dans la page, et les nombres y prennent la
     virgule, ou le point, que Windows est réglé pour écrire — la page prend ceux de la langue du navigateur. Ce qu'on
     colle dans un champ de saisie y garde ses tabulations, partout dans la fenêtre : elle les retirait, un défaut du
     premier lot, trouvé en comparant et corrigé.
316. **Une saisie commencée dans une case est prise dès qu'on passe à autre chose** : un clic ailleurs, un autre écran,
     un autre onglet, une boîte de dialogue, le tableur que le diagramme grise ou cache. Ce que la case ne peut pas
     prendre est alors abandonné, et la fin du diagramme abandonne la saisie : plus rien ne la lirait.
317. **Le cerne du clavier se montre à la première touche**, pour tous les éléments, et suit l'arrondi réglé à
     l'élément : un clic donne le clavier sans rien montrer, et la frappe qui suit dit où elle va. C'est la règle d'une
     page ; la fenêtre ne le montrait jusque-là qu'à la touche Tab.
318. **La fenêtre suit les réglages de l'ordinateur et la main qu'on y pose.** Un double clic a le temps que Windows est
     réglé pour lui laisser. Du doigt, un appui choisit et un glissement fait défiler ; les croix des lignes, que la
     souris montre au passage, se voient alors toutes. Joué par le pilote des essais, pas sur un écran tactile.
319. **Des bulles d'aide**, une demi-seconde après que la souris s'est posée : le texte entier d'une case, d'un titre ou
     d'une branche coupés, ce que retire une croix, pourquoi une saisie ne convient pas. **Ce qui s'écarte encore de la
     page** : ses barres de défilement sont plus fines, de quatre pixels, et laissent d'autant plus de place aux
     colonnes ; un texte coupé peut l'être une lettre plus tôt ou plus tard (décision 219) ; au dernier arrêt de la vue,
     Tab revient au premier (décision 313).

Une variable que l'on renomme, une variable qui s'en va, le 30 décembre. Deux défauts de l'éditeur, trouvés en relisant
l'arbre après ses réponses de 11 h 00, et corrigés sans qu'il les ait signalés. Ce qui suit est tranché en le faisant,
sans lui, et lui est dit à la livraison.

385. **Une variable à qui l'on donne le nom d'une autre la rejoint partout où elle était nommée** : dans ses accès, ses
     registres, ses événements, ses nœuds « Propriétés » et ses VI de rappel, comme avant ; et maintenant aussi dans la
     courbe qu'un graphe trace en plus de la sienne, dans l'arbre dont elle donnait les branches, et comme commande que
     la fermeture de la fenêtre met à vrai. Tout cela se perdait sans un mot. Si l'autre ne peut pas être cette
     commande, le message le dit.
386. **Une variable qui quitte le VI ne cède pas sa place à une autre.** Une variable porte, sous son nom, un
     identifiant que nomment aussi la vue web et les VI qui appellent celui-ci. Il était redonné à la première variable
     créée ensuite : un graphe se mettait à la tracer, un élément de la vue web à la montrer, le fil d'un VI appelant à
     la recevoir, sans que rien ne le dise. Une variable nouvelle prend maintenant un identifiant qui n'a pas servi ;
     ce qui nommait la disparue reste en erreur, et le dit. De même un texte, un cadre, un panneau, des onglets, une
     barre de menus de la face-avant : un nœud « Propriétés » qui visait un texte supprimé visait le cadre ajouté
     ensuite.
387. **La même variable, elle, retrouve sa place** : supprimée puis reposée sous le même nom, tant que le VI reste
     ouvert, elle reprend son identifiant, et ce qui la nommait se rétablit de lui-même. De même un texte, un cadre
     ajouté sous l'ID d'un autre, supprimé. Le VI fermé, l'éditeur ne sait plus ce qui en est parti : seul le dernier
     identifiant du VI peut alors être redonné.

Un troisième, trouvé le même jour : un essai a échoué pendant qu'on rejouait les suites pour ces corrections, et il avait
raison. Plus ancien qu'elles, et corrigé de même.

388. **Ce qu'on règle dans la page arrive au programme dans l'ordre où on l'a réglé.** Chaque réglage partait sans
     attendre, sur sa propre liaison ; de deux faits coup sur coup, le second pouvait être traité le premier. Un bouton
     rotatif tourné vite laissait alors, quand le processeur était chargé, le programme sur un cran d'avant le dernier.
     Un réglage part maintenant quand le précédent a sa réponse, et l'annonce d'un clic ou d'une touche de même. Aucun
     n'est sauté : une glissière fait toujours un événement par pas. Cela vaut pour la fenêtre d'une face-avant, pour une
     vue web et pour un VI exécuté dans l'éditeur ; la fenêtre de bureau règle dans le programme même, et n'a pas ce
     défaut.

Les types du projet avaient le même défaut que les variables (décision 386), et n'ont pas été corrigés avec elles :
essayé le même jour, corrigé ensuite, à part.

389. **Un champ, un attribut, une valeur que l'on retire d'un type ne cède pas sa place au suivant.** Un nœud, une
     constante, le cas d'une condition, une colonne d'un tableur, la valeur initiale d'un autre champ les désignent par
     un identifiant. Il était redonné au premier que l'on ajoutait : une constante « Marche » valait « Alarme »,
     « Désassembler » montrait « masse » à la place de « y », et l'erreur qui disait la perte s'effaçait. Une classe
     supprimée cédait de même ses attributs à la suivante, pour qui en héritait. Ce que l'on ajoute prend maintenant un
     identifiant qui n'a pas servi.
390. **Ajouté sous le nom d'un disparu, c'est le même qui revient**, comme une variable (décision 387) : la constante,
     le cas, le nœud et ses fils le retrouvent. Cela vaut pour ce qu'on vient d'ajouter et que rien n'a encore pu
     désigner ; un champ déjà là que l'on renomme reste lui-même, quel que soit son nouveau nom. Un type supprimé, puis
     un autre du même nom : ce n'est pas le même, puisque ses champs ne reviennent pas avec lui. L'éditeur s'en
     souvient tant qu'il est ouvert ; relancé, il ne peut plus redonner que le dernier identifiant du type.

La fenêtre de bureau sur son PC, le 30 décembre : ce que l'essai qu'il a permis à 11 h 00 (temps universel) a montré, et
ce qui en est corrigé. Son poste : un PC Intel sous Windows 11, g++ 16.1.0, deux écrans, l'un de 2560 × 1600 à 150 %,
l'autre de 1920 × 1080 à 100 %.

443. **Elle y marche.** Son MinGW compile l'outil, puis les cinq exemples qu'une fenêtre de bureau peut montrer — le
     premier en une minute et demie, les suivants en moins de dix secondes ; les gestes de leurs essais y passent, sur
     chacun des deux écrans ; Direct3D 11 la dessine, la première image en moins d'une demi-seconde le plus souvent ;
     des cases vont vers Excel et en reviennent, virgule comprise ; tenue par sa barre de titre, elle continue de se
     dessiner, et sa croix la ferme.
444. **Les lettres se posent comme Windows mesure leur police.** Un fichier de police dit sa hauteur à plusieurs
     endroits, et Windows, une page d'Edge avec lui, ne lit pas celui que lit Dear ImGui. Segoe UI y dit la même chose
     partout ; Consolas, non : les nombres se posaient deux pixels trop haut dans leurs cases, et les lignes d'une liste
     étaient trop serrées. La fenêtre lit désormais ces mesures comme une page les lit sur le même poste — vérifié
     contre Edge, sur le sien, pour dix-huit polices de Windows. La ligne d'un nombre y a donc 15 px, comme dans la
     page, et non les 16 calculés (décision 209).
445. **Les nombres sont écrits dans la police de la page, Cascadia Mono**, quand le poste l'a. C'était voulu dès la
     décision 101, et la fenêtre ne la trouvait pas : sous Windows 11, elle n'est dans aucun dossier de polices, c'est
     le Terminal qui l'apporte. La fenêtre demande maintenant à Windows où elle est, comme le fait une page ; de même
     pour toute police qu'une application apporte et qu'un élément nomme. Sans elle, Consolas. Un signe qu'elle n'a pas —
     le « ⁻ » de « s⁻¹ » — se prend dans Consolas, puis dans Segoe UI et ses symboles, comme une page le fait : sinon il
     s'affichait « � ». Une espace fine y a la largeur que la page lui donne ; un caractère qu'une page ne montre pas,
     comme celui qui suit le triangle de « ⚠️ », ne s'y voit pas non plus.
446. **D'un écran à l'autre, la fenêtre garde sa taille apparente**, comme ses autres programmes : ses pixels suivent
     l'échelle de l'écran où elle arrive, et ce qu'elle montre suit. Elle gardait ses pixels : venue de son écran à
     150 %, elle paraissait moitié plus grande sur l'autre, avec des boîtes de dialogue à la bonne taille devant une vue
     qui ne l'était pas. Une fenêtre de taille fixe suit aussi. Agrandie ou en plein écran, elle a la taille de son
     écran ; rendue ensuite à la sienne sur un autre, elle l'a à l'échelle de celui-ci.
447. **Un pixel ou deux perdus à l'arrondi ne font pas défiler une vue à sa taille** : à 125 %, une fenêtre de 416
     pixels pour une vue qui en demande 417 montrait deux barres de défilement.
448. **Les bouts d'un arc sont nets** : celui d'un cadran finissait par un pointillé, celui d'un bouton rotatif par un
     point, là où deux dessins se touchent.
449. **Ce qui reste comme il est** : à 150 %, un trait d'un pixel et demi est de deux pixels francs dans la fenêtre,
     d'un pixel franc et d'un pixel pâle dans la page ; un nombre en gras est épaissi, et non tiré du vrai gras de
     Cascadia Mono (décision 218).

La suite des éléments d'une IHM, premier lot, le 30 décembre au soir : la barre, le réservoir, et la vraie hauteur de chacun.
Ce qui suit est choisi sans lui, hors ce que son message dit. Tout vaut dans une vue web, sur la face-avant d'un VI et
dans la fenêtre de bureau, et rien ne monte un format : une vue, un VI déjà faits s'ouvrent et se dessinent comme avant, à
ceci près que ce qui avait une hauteur réglée la prend enfin.

391. **La hauteur qu'on règle est celle du dessin.** Elle n'était, pour la plupart des éléments, que celle d'un cadre
     invisible, où le dessin restait petit : c'est ce que montrait sa capture. Une barre s'épaissit ; un bouton, un bouton
     lumineux, la case d'un champ, d'une liste déroulante la remplissent. Un voyant, une case à cocher, un interrupteur
     grandissent en gardant leurs proportions, tant que la largeur le permet : un voyant ovale n'aurait plus l'air d'un
     voyant. Un grand afficheur a des chiffres plus hauts, tant que sept chiffres et l'unité tiennent dans sa largeur ;
     dès qu'on règle « Taille du texte », c'est elle qui compte. Debout, une barre et un thermomètre prennent leur
     épaisseur de ce qu'on ajoute à leur largeur d'office.
392. **Une glissière couchée garde son dessin** : c'est le navigateur qui la dessine, et l'étirer la déformerait. Elle n'a
     donc plus de hauteur à régler, ni de poignée de coin — un cadre invisible de moins. Le cinquième lot, qui la
     dessinera lui-même, y reviendra.
393. **La poignée du coin est offerte à tout ce qui a une hauteur.** Tirée en travers seulement, elle ne règle que la
     largeur : un champ garde alors la hauteur de son contenu. « Même hauteur » vaut de même pour tous.
394. **Une barre et une glissière ont une ligne par sens dans la palette**, et la barre en vient graduée. Les deux
     réglages existaient, mais il fallait les trouver dans la fiche. Dans celle-ci, « Sens » dit « Horizontal »,
     « Vertical », ses mots, et non plus « Couchée », « Debout » ; dressée, une barre garde la longueur et l'épaisseur
     qu'on lui avait données. Une barre déjà posée ne change pas.
395. **Un jeu de couleurs est un raccourci, pas un réglage de plus** : d'un clic, il écrit des zones de couleur, à
     l'échelle de l'élément, que l'on retouche ensuite une à une. Quatre jeux : « Vert, orange, rouge » pour ce qui monte
     trop, « Rouge, orange, vert » pour ce qui se vide, « Bleu, vert, rouge » pour une température, « Rouge, vert, rouge »
     pour ce qui doit rester au milieu. Changer « Minimum » ou « Maximum » les répartit de nouveau, tant qu'on n'en a
     retouché aucune.
396. **« Remplissage » dit ce que les zones peignent** : la couleur de la zone où est la valeur, d'un bout à l'autre, comme
     avant ; chaque zone à sa place, comme un vumètre ; ou un dégradé de l'une à l'autre. Pour une barre, un réservoir, un
     thermomètre — un cadran montre déjà ses zones sur son arc.
397. **Le couvercle d'un réservoir** est plat, avec sa poignée, ou en dôme. Il se pose au-dessus de la cuve, dont l'échelle
     commence dessous : la valeur la plus haute reste le haut de ce qui se remplit. Un réservoir naît ouvert.
398. **« Texte d'état : Non »** ne laisse d'un voyant, d'une case, d'un interrupteur que son dessin. Un voyant qu'on agrandit
     n'a souvent que faire de son « vrai » ; les deux textes écrits reviennent avec lui.
399. **Sur la face-avant, la fiche finit par la place et la taille au pixel**, comme dans une vue web : la hauteur ne s'y
     réglait qu'à la souris, et pour quelques formes. Écrire l'une fixe la place de ce que la feuille rangeait d'office,
     sans rien bouger. Dans les deux fiches, le réglage d'un champ de texte qui s'appelait aussi « Hauteur » — une ligne
     ou plusieurs — s'appelle « Lignes ».

La suite des éléments d'une IHM, deuxième lot, le 30 décembre au soir : l'horloge, l'afficheur 7 segments, l'image. Tout
est choisi sans lui, hors les trois mots de sa demande, et vaut dans une vue web, sur la face-avant d'un VI et dans la
fenêtre de bureau.

450. **Une horloge montre l'heure du PC, ou celle que dit le programme.** Posée seule sur une vue, elle n'attend pas de
     variable : c'est le seul élément dans ce cas. Liée à un nombre, elle montre l'instant qu'il dit, en secondes depuis
     1970 — ce que rend le bloc « Horodatage » — : l'heure d'une mesure, d'un arrêt.
451. **Sur une face-avant, elle arrive avec sa variable**, comme toute forme (décision 551), et dit « --:-- » tant que
     le diagramme n'y a rien écrit. Depuis le quatrième lot, elle y arrive sans variable (décision 481).
452. **Elle est à aiguilles, en chiffres ou en 7 segments.** L'aiguille des secondes d'office ; la date et les chiffres
     du cadran, sur demande. La date est en français ; l'heure, dans le fuseau du PC.
453. **Un afficheur 7 segments ne montre jamais une partie d'un nombre.** Ce qui ne tient pas dans ses cases, et ce qui
     n'est pas un nombre, est un tiret dans chacune, comme sur un appareil de mesure hors de sa plage. Sans nombre de
     chiffres réglé, il a autant de cases que la valeur en demande.
454. **Les segments éteints se devinent**, comme sur un vrai afficheur ; « Segments éteints : Non » les retire. L'écran
     n'est pas noir d'office : il a la surface des autres éléments, et prend le fond et la couleur qu'on lui règle.
455. **Une image se montre entière, sans se déformer.** « Ajustement » la fait remplir son cadre, l'étire, ou la garde à
     sa taille ; « Pixels nets » montre ses pixels quand on l'agrandit, pour une image de mesure.
456. **Une face-avant déjà faite ne change pas.** L'image d'une variable s'y lisait en toutes lettres — « image 640 ×
     480 » —, et s'y lit encore ; sa fiche propose « Afficheur d'image ». Une image qu'on pose maintenant arrive
     montrée.
457. **La dernière image reste** quand le VI a fini, et pendant qu'on le relance, comme la dernière valeur d'un
     indicateur.
458. **Dans « Aperçu », une mire tient lieu d'image** : huit bandes de couleur, un dégradé de gris. Une variable que
     montre une horloge y reçoit l'heure qu'il est.
459. **Le format 11 des vues**, pour qui pose un de ces trois éléments, et pour lui seul. Sur une face-avant, ce sont
     des styles : le VI garde son format.
460. **Ce qui n'y est pas**, et qu'il peut demander : agrandir une image à la molette, y lire un point sous la souris, y
     dessiner ; une horloge d'un autre fuseau ; un chronomètre.

La suite des éléments d'une IHM, troisième lot, dans la nuit du 30 au 31 décembre : choisir un fichier. Ses mots :
« pouvoir poser un file browser et/ou ajouter à une barre de texte en paramètre (petit icone folder ou autre sur le
coté) ». Le reste est choisi sans lui, et vaut dans une vue web, sur la face-avant d'un VI et dans la fenêtre de bureau.

461. **Les deux, et non l'un ou l'autre.** Un petit dossier au bout d'un champ de texte, qui ouvre une boîte ; un
     explorateur de fichiers qu'on pose, et qui reste là. L'un et l'autre règlent un texte : la variable reçoit le
     chemin complet.
462. **Le petit dossier vient de lui-même** au champ dont la valeur va à une entrée qui attend un chemin — celle de
     « Lire un fichier texte », de « Lire une image » —, comme il vient déjà, dans l'éditeur, au bout d'une constante, et
     avec les mêmes sortes de fichiers. Une IHM déjà faite le gagne donc à sa prochaine construction. « Parcourir », dans
     la fiche, le demande ailleurs, dit ce qu'on y choisit — un fichier à lire, un fichier à écrire, un dossier —, ou
     l'ôte.
463. **C'est la vraie boîte de Windows**, « Ouvrir » ou « Enregistrer sous », devant la fenêtre du programme : ses
     emplacements, ses lecteurs du réseau, ses habitudes. Là où le système n'en a pas, la page montre celle de Filaire.
     Une boîte à la fois ; l'IHM continue de vivre pendant qu'elle est ouverte.
464. **Dans l'éditeur, le petit dossier d'une face-avant ouvre la boîte de Filaire**, celle des blocs, qui sait écrire un
     chemin depuis le dossier du projet.
465. **Dans l'explorateur, un clic choisit, un double clic ouvre.** Un clic sur un fichier donne son chemin au diagramme ;
     sur un dossier, il ne fait que le désigner — sauf quand « On y choisit » dit « Un dossier ». Tout s'y fait aussi au
     clavier.
466. **Il part du dossier du programme**, ou de celui qu'on lui règle, et l'on peut en sortir. « Aller ailleurs : Non »
     l'y garde : une aide à qui s'en sert, pas une protection.
467. **Il se tient à jour** : un fichier que le programme vient d'écrire y paraît tout seul, dans les deux secondes, sans
     rien bouger de ce qu'on regardait. Un dossier effacé reste tel qu'on l'a vu.
468. **Le diagramme peut l'y mener** : écrire un chemin dans sa variable ouvre le dossier, et montre le fichier choisi. Un
     chemin qui ne mène nulle part ne bouge rien.
469. **C'est une commande, jamais un indicateur** : un texte que le programme montre reste un afficheur.
470. **Il range par nom**, les dossiers d'abord, comme l'explorateur de Windows, la date et la taille à droite quand la
     largeur le permet. Ce que Windows cache n'y est pas.
471. **Un disque d'exemple dans le designer et dans « Aperçu »** (`C:\Mesures`) : une page qu'on essaie n'a pas à lire son
     PC. La face-avant d'un VI exécuté seul montre le vrai, depuis le dossier du projet.
472. **« Champ de fichier » a sa ligne dans la palette**, à côté de « Champ de texte » : la même forme, son petit dossier
     déjà demandé.
473. **Le format 13 des vues**, pour qui pose un explorateur, et pour lui seul ; un petit dossier ne monte rien. Sur une
     face-avant, c'est un style : le VI garde son format.
474. **Ce qui n'y est pas**, et qu'il peut demander : choisir plusieurs fichiers à la fois ; en créer, en renommer, en
     effacer ; ranger par date ou par taille ; un aperçu des images ; glisser un fichier de Windows sur la fenêtre.

La suite des éléments d'une IHM, quatrième lot, dans la nuit du 30 au 31 décembre : les décorations. Ses mots : « des
décorations que l'on puisse poser (avec differents styles) pour travailler notre design ». Tout le reste est choisi sans
lui, et vaut dans une vue web, sur la face-avant d'un VI et dans la fenêtre de bureau.

475. **Dix dessins tout faits dans la palette**, sous « Traits et formes » : trois traits, quatre formes, une plaque en
     relief, une plaque en creux, un cadre gravé. Derrière eux, deux sortes d'éléments seulement, un trait et une
     forme : la fiche change chacun en un autre, et chaque choix y est une image, pas un mot.
476. **Le relief a trois styles** — en relief, en creux, gravé —, et vaut pour un trait, une forme et un cadre. La
     lumière vient d'en haut à gauche ; c'est l'épaisseur de la bordure qui fait celle du relief, et il prend la couleur
     de ce qui le porte. Une flèche reste à plat ; ce qui est en relief est toujours plein.
477. **Un cadre déjà posé ne change pas d'un pixel.** Il gagne les mêmes réglages — relief, ombre, style du trait,
     dégradé —, et ne se dessine autrement que si l'on en demande un, ou s'il est posé sur une forme : son titre y
     interrompt son trait, au lieu d'avoir derrière lui un morceau du fond de la fenêtre.
478. **La souris passe au travers**, comme d'un texte et d'un cadre : un bouton posé sur une plaque, et même sous elle,
     reçoit son clic. Si le programme attend un clic sur une forme, elle le prend.
479. **Une forme posée ne cache rien** : elle arrive sous les boutons et les champs, et sur les autres fonds. Un cadre
     qu'on pose sur une plaque se voit devant elle. Sur une face-avant, où les commandes et les indicateurs sont
     toujours devant, « Devant » et « Derrière » rangent les décors entre eux ; ils n'y étaient pas.
480. **Un trait n'a que sa longueur.** Couché ou debout, sa boîte a son épaisseur et rien de plus : il s'aligne sur ce
     qui l'entoure, et n'a qu'une poignée, à son bout. On le prend aussi juste à côté. Tourné, il garde sa longueur.
481. **Une horloge vit sans variable sur une face-avant aussi** : c'est ainsi qu'elle y arrive, de la palette. Celle
     qu'on donne à une variable numérique montre toujours l'instant que dit le diagramme.
482. **Le format 14 des vues, le 55 des VI**, pour qui pose un trait, une forme ou cette horloge, et pour lui seul ; le
     relief d'un cadre ne monte rien.
483. **Ce qui n'y est pas**, et qu'il peut demander : tourner une forme d'un angle quelconque ; une ligne brisée, un
     arc ; un texte dans une forme ; des dessins tout faits d'un métier — une pompe, une vanne, une cuve — ; régler la
     place et le flou d'une ombre.

La suite des éléments d'une IHM, cinquième lot, le 31 décembre : le cadre web. Ses mots, dans la nuit : « un cadre
"webviewer" si cela est possible, l'idée est d'afficher un contenue HTML/CSS/JS si possible dans un encadré (à voir si
cela est faisable) ». Ce qui lui a été répondu est cité plus haut ; le reste est choisi sans lui. Cela vaut dans une vue
web et sur la face-avant d'un VI ; une fenêtre de bureau en a ce que dit la décision 493.

484. **Une page à part, et non un morceau de la vue.** Elle a ses styles, ses scripts, sa barre de défilement, et rien
     de ce qu'elle fait ne touche au reste ; un script qui n'y finit pas ne fige pas la fenêtre. Le bloc de HTML, qui
     existait, reste ce qu'il est : un morceau mêlé à la vue, dont il prend le style.
485. **Un seul texte dit ce qu'il montre** : une adresse, un fichier ou du HTML, reconnu à son début. Pas de réglage de
     plus pour dire lequel : le diagramme passe de l'un à l'autre en écrivant la même variable.
486. **« Page », dans la fiche, se montre tant que la variable est vide** : de quoi accueillir, ou expliquer, avant le
     premier résultat.
487. **Un simple morceau de HTML prend les lettres, les couleurs et le fond de l'élément**, thème compris : trois
     balises écrites par un diagramme se lisent comme le reste de la fenêtre. Une page entière garde les siens.
488. **La page ne peut rien sur l'IHM** : elle n'en lit ni les valeurs ni les réglages, et ne l'emmène pas ailleurs. Le
     programme la donne à une seconde adresse de la machine, sous une clé tirée au sort ; elle n'y trouve que son
     dossier et ce qu'il contient.
489. **Un fichier est suivi** : récrit, il se recharge en deux secondes ; absent, le cadre le nomme, et le montre dès
     qu'il arrive. La page neuve se dessine derrière l'ancienne, qui ne s'en va qu'ensuite : rien ne clignote.
490. **Ce qu'on fait dans la page est à elle** : le diagramme n'en reçoit que « Au focus reçu » et « Au focus perdu ».
     Elle a un rang de Tab : le clavier y entre à son tour, passe par ses champs et ses liens, et en sort.
491. **Sur une face-avant, avec ou sans variable** : la forme d'un indicateur de texte, ou seul, comme un décor, avec un
     ID — « Page1 » — et la propriété « Page », que le diagramme écrit.
492. **Dans l'éditeur, le nom de la page ; la page, quand on s'en sert.** Le designer et « Modifier » n'en montrent
     qu'une carte, qui se choisit et se déplace ; « Utiliser », « Aperçu » et le programme montrent la page. L'aperçu se
     borne à celles de la vue et du projet, et le dit des autres.
493. **Dans une fenêtre de bureau, une carte et un bouton**, « Ouvrir dans le navigateur » : cette fenêtre ne sait pas
     lire du HTML. Y mettre Edge, par son composant WebView2, ferait dépendre le programme d'un webviewer, ce qu'il a
     écarté le 27 décembre ; cela lui a été dit, et ne se fera que s'il le demande.
494. **Le format 15 des vues, le 57 des VI**, celui-ci pour un cadre web posé sans variable sur une face-avant, et pour
     lui seul : comme forme d'une variable, il n'y monte rien.
495. **Ce qui n'y est pas**, et qu'il peut demander : une page qui parle au diagramme ; une barre d'adresse, « Précédent
     » ; la page elle-même dans une fenêtre de bureau. Un site qui refuse d'être montré dans une autre page n'y laisse
     que le signe d'erreur du navigateur : aucun réglage n'y peut rien.

La suite des éléments d'une IHM, sixième lot, le 31 décembre : les familles de design. Ses mots : « avoir plusieurs
familles de design pour les boutons / voyants etc... (que l'on choisie en paramètres de l'item) ». Il en avait vu cinq
brouillons le 30 décembre, et choisi « Moderne » pour un élément neuf (plus haut, sous son message). Tout le reste est
choisi sans lui, et vaut dans une vue web, sur la face-avant d'un VI et dans la fenêtre de bureau.

496. **Cinq familles, un seul réglage**, « Design », en tête de « Apparence » : Encre, le dessin au trait d'avant ;
     Moderne, des aplats doux et des coins ronds ; Relief, du métal clair, des touches bombées, des écrans à cristaux
     liquides ; Pupitre, des collerettes noires, des voyants et des chiffres à diodes ; Néon, des traits qui brillent
     sur un fond sombre. On la choisit sur un échantillon, pas sur un nom ; pour plusieurs éléments choisis, d'un geste.
497. **Toutes les formes l'ont**, des boutons aux graphes, et ce qui a des boutons ou un titre : barre et boutons
     d'écran, panneau, onglets, barre de menus, fenêtre. Un texte, un cadre, un trait, une forme, une image, un bloc de
     HTML n'en ont pas : ce qu'on leur règle est déjà tout leur dessin.
498. **Ce qu'on règle à un élément passe devant** : sa couleur, son fond, sa bordure, ses lettres se voient dans chaque
     famille, chacune à sa façon. Une touche bombée à qui l'on règle un fond rouge est une touche rouge, bombée.
499. **Ce qui est déjà posé ne change pas d'un point.** Un élément qui ne dit pas sa famille est en Encre, et
     l'enregistrer n'y ajoute rien ; une copie a la famille de son modèle. Aucun format ne monte : un Filaire d'avant
     ouvre le fichier, et dessine tout en Encre.
620. **Une face-avant où l'on n'a rien fait est neuve** : ses entrées et ses sorties, qui s'y montrent d'elles-mêmes, y
     sont en Moderne, sans que le VI en dise rien. Le premier geste — déplacer, régler, en faire l'IHM du projet — écrit
     la famille de chacune : aucune ne change de dessin sous sa main. Sur une face-avant déjà faite, ce qui était là
     reste en Encre, et l'entrée qu'on ajoute au diagramme arrive en Moderne.
621. **Chaque famille a ses deux thèmes**, clair et sombre. Le métal du Relief et du Pupitre, l'écran d'un afficheur, la
     nuit du Néon gardent leur matière dans les deux ; ce qui est écrit à côté — un libellé, un état — suit la fenêtre.
622. **Tout ce qui est écrit s'y lit** : le contraste que demandent les règles d'accessibilité du web, mesuré sur
     l'image, dans chaque famille et dans les deux thèmes. Des couleurs du brouillon en ont été foncées, ou éclaircies.
     Vrai se distingue de faux sans la couleur, et ce qui a le clavier se voit.
623. **L'heure en chiffres et le grand afficheur ont un écran** en Relief, en Pupitre et en Néon, comme un afficheur 7
     segments ; en Encre et en Moderne, ils s'écrivent sur la fenêtre, comme avant.
624. **Le diagramme peut en changer** : « Design » est une ligne du nœud « Propriétés », et un voyant peut passer au
     Néon quand une alarme se déclare. Un nom que personne ne connaît rend Encre.
625. **La fenêtre de bureau les dessine toutes**, elle aussi à la main, et ses images sont comparées à celles de la
     page. Un élément grisé posé sur un dégradé y est un peu plus pâle que dans la page.
626. **Ce qui n'y est pas**, et qu'il peut demander : une famille à lui, avec ses couleurs — ses éléments à lui
     (décisions 627 à 639) se dessinent avec les cinq — ; choisir celle des éléments neufs, ou celle de toute une vue ;
     reprendre les couleurs de Windows.

La suite des éléments d'une IHM, septième lot, le 31 décembre au soir : ses éléments à lui. Ses mots : « avoir la
possiblité de créer nos propres items et de les sauvegarder pour les ajouter à la liste des items dans une section
dédiées (il faudrait du coup un designer d'item) ». Il a choisi l'image, et les deux lots (plus haut, à cette date) ;
voici le premier. Ce que l'image ne disait pas est choisi sans lui.

627. **Un élément à lui est un fichier de son workspace**, dans `.elements`, avec ses images : tous ses projets le
     proposent ; il s'exporte et s'importe, d'un workspace ou d'un PC à l'autre. Un projet n'en dépend pas : ce qui est
     posé y est tout entier.
628. **« Mes éléments », dans la palette**, juste sous les variables : une tuile par élément, avec son dessin, et une en
     tirets pour en faire un neuf. La même famille sur la face-avant d'un VI.
629. **Deux façons d'en faire un.** « Garder comme élément… » prend ce qu'on a choisi, sans changer l'IHM où on l'a
     pris. « Nouvel élément » et « Modifier » ouvrent sa page : le designer lui-même, sa palette, sa grille et ses
     fiches, moins ce qui est propre à une IHM — les écrans, la fenêtre, la feuille de style, l'aperçu.
630. **Il a des valeurs, pas des variables** : une pour chaque donnée que montrent ou règlent ses pièces, avec un nom, un
     type, un rôle. Une fois posé, on les lie dans sa fiche, ou en lâchant une variable sur une de ses pièces ; « Créer
     ses variables » fait celles qui manquent, à son nom (« vanne1 ouverte »). Dans l'IHM d'un projet textuel, il n'y a
     rien à lier : chaque pièce porte sa valeur, que le code lit par sa constante (`UI_VANNE1_VOYANT1`).
631. **Posé, il se prend entier**, comme un groupe dans un logiciel de dessin : un clic le choisit, un second au même
     endroit choisit la pièce, Échap revient. Il se déplace, s'étire, se copie, s'aligne et se grise d'un coup.
632. **Ce qui est posé ne bouge pas quand son modèle change** : une IHM finie ne se redessine pas toute seule. Sa fiche
     dit « Il a changé », et « Mettre à jour » — là, au clic droit, ou sur la tuile pour tous ceux de l'IHM — reprend le
     modèle sans toucher à ses variables, à sa place, à sa taille, ni à ce qu'on a réglé ici.
633. **Il reste ouvert** : chaque pièce se règle, s'ôte, une autre s'y ajoute, pour cet exemplaire-là. « Séparer ses
     pièces » en fait des éléments comme les autres. On peut en poser un dans un autre : gardé, il n'a plus que des
     pièces.
634. **Le programme n'en sait rien** : il ne reçoit que des éléments ordinaires, la page comme la fenêtre de bureau.
     Aucun format ne monte ; un Filaire d'avant ouvre la vue et la compile, en peignant un fond derrière un élément de
     plusieurs pièces.
635. **Un panneau peut n'avoir pas de fond** : le réglage « Sans fond », qu'avaient déjà les formes. C'est ce qui tient
     ensemble les pièces d'un élément posé, et la souris passe au travers ; il est offert à tous les panneaux.
636. **Sur la face-avant d'un VI, il se pose pièce par pièce**, avec une variable locale par valeur et ses accès sur le
     diagramme, en un seul Ctrl+Z : rien n'y tient des pièces ensemble, et un élément n'y existe pas sans variable
     (décision 551). Ce qu'elle ne sait pas montrer — une image, un bloc de HTML, deux pièces d'une même valeur — est
     laissé de côté, et dit.
637. **Ce qui ne vaut que dans son IHM n'y entre pas** : un bouton ou un article de menu qui mène à un écran ou à une
     fenêtre ; de chaque pièce, son écran, son rang de Tab, son VI de rappel.
638. **Rien ne se perd** : un élément supprimé va dans la corbeille du workspace, et ceux qui sont posés restent ; deux
     fenêtres de Filaire qui changent le même le disent avant d'écraser ; un fichier abîmé est nommé, et laissé tel quel.
639. **Ce qui n'y est pas** : des pièces dont la couleur, l'angle ou la taille suivent une valeur, et de quoi essayer un
     élément dans sa page ; c'est le second lot. Et, qu'il peut demander : des éléments communs à plusieurs workspaces ;
     la mise à jour d'office de ce qui est posé ; des réglages à choisir en posant, comme une couleur.

Le second lot, de la même image : « Le volet suit une valeur », sa couleur selon « ouverte », son angle selon « position »,
et « Essayer », où les deux se règlent. Ce qu'elle ne disait pas est choisi sans lui.

643. **Tout élément d'une IHM peut suivre une valeur**, pas seulement les pièces d'un élément à lui : dans sa fiche,
     « Suit une valeur », un réglage, une variable, des lignes. Rien n'est à câbler : le diagramme écrit sa variable
     comme toujours. Les réglages offerts sont ceux qu'un nœud « Propriétés » écrirait. Sur la face-avant d'un VI aussi.
     Dans l'IHM d'un projet textuel, qui n'a pas de variable, un réglage suit la valeur d'un élément, que désigne son ID.
644. **Ce que disent les lignes** : d'un booléen, d'une énumération, une par valeur, déjà nommée. D'un nombre, un angle,
     une taille, une place vont tout droit d'une ligne à la suivante ; une couleur, un texte est celui de la dernière
     ligne atteinte, comme les zones d'une barre. Ailleurs, l'élément garde ce que dit sa fiche.
645. **Une place se dit d'un décalage** : de combien l'élément s'écarte de là où il est posé. Le déplacer, ou poser deux
     fois la même vanne, n'y change rien.
646. **Le diagramme garde le dernier mot** : ce qu'il écrit lui-même à un réglage passe devant une règle. De deux règles
     d'un même réglage, la dernière qui en dit quelque chose compte : vert quand elle est ouverte, mais rouge en alarme.
647. **Un texte, un trait, une forme, une image se tournent**, ce que demandait le volet de l'image : un angle en degrés,
     dans le sens d'une montre, autour de leur centre ; une poignée ronde, de quinze en quinze degrés, au degré près avec
     Maj. Un bouton, un champ, un cadran restent droits.
648. **« Essayer » est dans la page d'un élément à lui**, comme sur l'image : une valeur s'y règle, le canevas montre ce
     que montrerait la fenêtre d'un programme, et le premier clic sur le dessin y revient. Rien n'en est gardé. Pour une
     IHM, c'est son aperçu qui le montre.
649. **Ce qui n'y est pas**, et qu'il peut demander : une règle sur deux variables à la fois, ou sur un calcul — le
     diagramme le fait, et en écrit une — ; un passage en douceur d'une valeur à l'autre ; faire clignoter ; faire tourner
     ce qui se règle.

Le nom de l'IHM d'un projet, le 31 décembre au matin : « mettre à jour le nom de "Vue web" en IHM ». Sa raison est la
bonne : la même IHM s'ouvre dans un navigateur, ou se compile en fenêtre de bureau. Ce qui lui a été répondu est cité plus
haut.

640. **« IHM » là où l'on choisit et où l'on ouvre** : l'onglet, la ligne sous le projet, « Dessiner l'IHM », « Ouvrir le
     dossier de l'IHM », « Aperçu de l'IHM », le sujet d'aide. Dans « IHM du programme », le choix s'appelle « IHM du
     projet », et c'est son nom dans les phrases : la face-avant d'un VI est aussi une IHM. Le dessin lui-même reste « la
     vue ».
641. **« Web » reste au navigateur** : le « Cadre web », et ce qui ne vaut que dans une fenêtre d'Edge ou de Chrome. Le
     réglage « Fenêtre » — « Du navigateur » ou « De bureau » — n'a pas changé.
642. **Rien ne change dans les fichiers** : `"kind": "web"` dans `project.json`, `ihm/<vue>/vue.ihm.json`, les noms des
     exemples. L'ancien nom se tape encore dans les recherches — la palette des blocs, les options —, et les récits de
     `docs/` gardent leurs mots. Un essai (`tests/test_vue_web.py`) refuse qu'un texte montré le reprenne.

La même disposition sur la face-avant et dans l'onglet « Vue web », le 30 décembre. Il a demandé la palette à gauche et
des vues de design uniformes ; le reste est choisi sans lui.

550. **La palette de la vue web est aussi celle de la face-avant.** Même place — la colonne de gauche, où le diagramme a
     ses blocs —, mêmes familles, mêmes noms, même recherche, mêmes gestes : un clic pose, un glissé pose où l'on lâche,
     dans un panneau ou un onglet compris. La face-avant y a ce qu'y a la vue web, sauf les décors propres à une vue :
     une image de son dossier, un bloc de HTML, les écrans. Le clic droit sur la feuille garde ses lignes.
551. **Une forme posée sur une face-avant arrive avec sa variable** : locale, au nom de la forme (« Bouton rotatif » :
     `bouton rotatif`), du type qu'elle montre d'habitude. Son accès est posé sur le diagramme, sous le reste : une
     lecture pour une commande, une écriture pour un indicateur. Sur une face-avant, un élément sans variable n'existe
     pas ; et une entrée ou une sortie de plus changerait la signature du VI (décision 66). Un seul Ctrl+Z retire
     l'élément, l'accès et la variable.
552. **Dans la vue web, une forme arrive toujours sans variable**, qu'on lui choisit dans sa fiche : la vue est au
     projet, et poser un cadran n'y change pas un VI.
553. **Une variable n'a qu'un élément sur une face-avant.** Sa ligne, grisée, le choisit d'un clic, et l'amène où on la
     lâche. Une vue peut la montrer plusieurs fois : la ligne y compte ses éléments.
554. **Ce que devient une variable qu'on pose** : une entrée se règle, une sortie se montre ; une variable locale se règle
     quand le diagramme ne fait que la lire, se montre sinon ; une globale se montre. La fiche change ce rôle.
555. **Un clic pose à une place libre** de ce qu'on voit — dans la zone de la fenêtre du programme, quand la face-avant
     en est l'IHM. Poser passe la face-avant en « Modifier » ; tant que le VI tourne, rien ne se pose.
556. **Le clavier suit ce qu'on vient de poser** : les flèches le déplacent, Suppr le retire, sans cliquer d'abord sur la
     feuille.
557. **Des noms plus courts dans les fiches.** Le nœud « Propriétés » garde les siens, et l'explication d'un réglage
     d'« Apparence » commence par ce nom-là. Les décisions d'avant citent les anciens ; voici ce qui a changé :
     « Titre de la fenêtre » est « Titre » ; « Contenu de la fenêtre », « Contenu » (« À sa taille », « À l'échelle ») ;
     « À la fin du diagramme », « À la fin » ; « À la fermeture de la fenêtre », « À la fermeture » ; « Déplacement »,
     « Position » ; « Variable de l'écran montré », « de l'onglet montré », « de l'article choisi », « Variable » ;
     « Écran dessiné », « Écran » ; « Son rôle », « Rôle » ; « D'où elles viennent », « Origine » ; « Rang de
     tabulation », « Rang de Tab » ; « Celle de la forme », « Celle de la fenêtre », « D'office ».

Plusieurs fenêtres dans une IHM, à la façon des panels de LabWindows/CVI, le 30 décembre au soir. La première décision
est la sienne ; les autres sont choisies sans lui. Tout vaut dans une vue web, dans sa fenêtre de bureau et sur la
face-avant d'un VI, sauf ce qui dit le contraire.

500. **Une fenêtre qui dépend d'une autre s'affiche à l'intérieur d'elle** : c'est son choix, sur la carte. Elle s'y
     déplace par son titre, n'en sort pas, et se ferme avec elle, comme un panel enfant de CVI. Celle qui ne dépend
     d'aucune est une vraie fenêtre, avec sa place dans la barre des tâches. Une fenêtre peut dépendre d'une fenêtre qui
     dépend elle-même d'une autre : huit au plus, comme des panneaux l'un dans l'autre.
501. **Le mot est « Fenêtre »**, et non « panel » : « Panneau » est déjà la zone fixe qu'il a choisie le 29 décembre.
     Dans les fichiers, c'est « popup » : « window » y est la fenêtre du programme.
502. **Une fenêtre est un élément de plus du dessin**, qui en contient d'autres comme un panneau. Elle a donc d'emblée
     un ID, une fiche, une apparence, la copie, l'annulation ; et la face-avant d'un VI l'a comme une vue. Mais elle
     n'est posée dans rien : ni dans un panneau, ni sur un onglet, ni sur un écran.
503. **Sa place sur le fond n'est que pour l'éditeur**, où l'on veut les voir toutes à la fois. Celle où elle s'ouvre
     est un réglage, « Place » : au centre, d'office, ou là où on le dit. Lâcher une fenêtre sur une autre règle les
     deux d'un geste : elle en dépend, et s'y ouvrira à cet endroit.
504. **Sa taille est celle de son contenu**, sans sa barre de titre ni son bord : ce qu'on dessine à 300 × 190 a cette
     taille partout, que Windows ou Filaire en dessine la barre.
505. **« Ouverte » est une propriété comme une autre**, qui se lit et s'écrit ; et trois méthodes : « Ouvrir la
     fenêtre », « Fermer la fenêtre », « Mettre au premier plan ». Les deux dernières étaient celles de la fenêtre du
     programme ; elles valent pour toutes. Dans une vue, un bouton, un article de menu en font autant, sans diagramme.
     Ouvrir une fenêtre ouverte la passe devant.
506. **Fermée, une fenêtre garde ce qu'elle a** : ses valeurs, qui continuent d'arriver ; la place et la taille que
     l'utilisateur lui a données, où elle se rouvre. Rien ne se charge ni ne se libère, au contraire de CVI
     (`LoadPanel`, `DiscardPanel`) : chaque fenêtre existe du début à la fin, en un seul exemplaire.
507. **« Fenêtre fermée » dit ce que fait l'utilisateur**, comme tout événement (décision 119) : sa croix, ou un bouton
     qui la ferme. Pas ce que le diagramme ferme, ni ce qui se ferme avec sa parente — CVI n'envoie de même
     `EVENT_CLOSE` qu'au panel dont on clique la croix. Elle est déjà fermée quand le diagramme l'apprend : il peut la
     rouvrir, pas refuser (décision 127).
508. **Modale, elle retient les autres fenêtres, pas le diagramme.** Il continue, et c'est par un événement qu'il
     apprend la réponse ; la boîte « Question », elle, le fait attendre. Une fois le diagramme fini, une modale ne
     retient plus rien : on peut toujours fermer le programme.
509. **Le clavier va à la fenêtre qui s'ouvre**, à sa première commande ; Tab y tourne sans en sortir ; refermée, elle
     le rend à ce qui l'avait. Au départ, il reste à la fenêtre du programme — sauf dans un navigateur, où une fenêtre à
     part ouverte d'emblée le prend, comme toute fenêtre neuve.
510. **Dans un navigateur, une fenêtre à part est une vraie fenêtre d'Edge ou de Chrome**, que la page du programme
     ouvre. Filaire lance pour cela le navigateur avec une option de plus (`--disable-popup-blocking`), sans laquelle il
     refuse une fenêtre que le diagramme ouvre sans clic. S'il refuse quand même, et quand le programme est en plein
     écran, elle s'affiche à l'intérieur de celle du programme : elle n'est jamais perdue. Sa croix, sa taille, sa
     place, le premier plan sont l'affaire du navigateur, comme pour la fenêtre du programme : sa fiche ne les propose
     pas. « Mettre au premier plan » n'y vaut qu'à la suite d'un clic ou d'une touche ; sinon le programme s'en charge,
     sous Windows. « Agrandie » ne vaut que pour la fenêtre du programme, les autres gardent leur taille.
511. **Un programme de bureau crée autant de fenêtres qu'il en faut**, chacune à l'échelle de l'écran où elle est, et
     tous les réglages y valent.
512. **Les écrans restent ceux de la fenêtre du programme** : une autre fenêtre se voit quel que soit l'écran montré, et
     « Suivant », posé sur elle, change celui de la fenêtre du programme.
513. **Le fond de l'onglet est une planche** : la fenêtre du programme à son coin, les autres à côté ou dessous, et
     toujours de la place plus bas. Il défile à la molette, par ses barres, et de lui-même quand on tire quelque chose
     jusqu'à son bord. Le panneau de sa capture s'y voit et s'y reprend. La feuille d'une face-avant fait de même.
514. **Au-dessus, un onglet par fenêtre**, après ceux des écrans : il y mène, et n'en cache aucune. La fenêtre où l'on a
     cliqué est la fenêtre courante : ce qu'on clique dans la palette, ce qu'on colle y arrive.
515. **Une fenêtre prise d'un clic ne dépend d'aucune**, et va à une place libre du fond ; on dit ensuite dont elle
     dépend, dans sa fiche, ou on la lâche d'emblée sur l'autre.
516. **Supprimer une fenêtre supprime ce qu'elle contient**, comme un panneau. Celles qui en dépendaient restent, et
     dépendent de ce dont elle dépendait. Ctrl+Z rend le tout.
517. **Sur une face-avant, c'est le diagramme qui ouvre.** Un bouton y est toujours une variable (décision 551) : le
     « Bouton de fenêtre » d'une vue, qui n'en a pas, n'y est pas. Le cadre d'événement d'un bouton, ou son VI de
     rappel, ouvre la fenêtre par le nœud « Méthode ».
518. **« Exécuter ce VI » ne déplace rien** : les fenêtres restent à leur place sur la feuille. Celles qui sont fermées
     y sont pâles, et leur onglet pointillé ; une croix ferme la sienne, et le diagramme l'apprend. On voit d'un coup ce
     que le diagramme a ouvert, et l'on règle encore ce que contient une fenêtre fermée. Une modale n'y retient rien.
519. **« Aperçu » les montre toutes dans la page**, avec une case chacune, à gauche, pour les ouvrir et les fermer comme
     le ferait le diagramme.
520. **Une page écrite à la main garde ses fenêtres**, dans la page : une balise, un script les ouvrent. Le diagramme
     n'en sait rien, comme de tout ce qu'elle contient d'autre que ses variables.
521. **Une fenêtre laissée sur l'autre écran s'y rouvre.** Un navigateur ne laisse une page placer ses fenêtres que sur
     l'écran où elle est, à moins que l'utilisateur ne l'y autorise. Le programme se donne cette permission lui-même, dans
     le profil de navigateur qui n'est qu'à lui, pour sa seule adresse, et seulement s'il a de telles fenêtres : aucune
     question à l'écran, et rien ne change dans le navigateur de l'utilisateur. S'il a déjà répondu, dans un sens ou dans
     l'autre, sa réponse reste. (31 décembre : trouvé en préparant l'essai sur son PC, qui a deux écrans.)

Des popups sur le diagramme, le 31 décembre. Le 1 et le 0 des boutons, leurs textes au choix, « forcer à ce que tous soit
cocher », la nature et son logo sont de lui ; les autres décisions sont prises sans lui. Tout vaut dans la fenêtre d'un
programme — celle d'une face-avant, d'une vue web, de bureau — et sur la face-avant d'un VI exécuté dans l'éditeur.

580. **Un bloc par sorte de popup**, et non un seul bloc à tout régler : informer, cocher, choisir, écrire, donner un
     nombre, prévenir sans arrêter. Chacun n'a que ses réglages, et ses sorties sont du type de sa réponse. L'annonce en
     disait cinq : le nombre a pris le sien, parce qu'il sort en nombre, et qu'il a des bornes, une unité, un curseur.
581. **« bouton » vaut 1 pour A et 0 pour B** : ce sont ses mots. C vaut 2 ; −1 dit que personne n'a choisi : la croix,
     Échap, le délai, la fenêtre du programme fermée. « validé ? » n'est vrai que pour A : c'est lui qu'on câble sur une
     condition, sans rien comparer.
582. **Après B, ou sans réponse, le bloc rend ce qu'il y avait au départ** — les cases, le choix, le texte, le nombre —,
     comme « Saisir une valeur » depuis la 0.61. Annuler ne change rien, et le diagramme n'a rien à tester.
583. **« Pour continuer » dit ce que le bouton A attend** : rien, une case au moins, toutes les cases. Tant qu'il manque
     quelque chose, A est grisé et la popup dit quoi ; B, C et la croix restent. De même quand une réponse, un texte sont
     obligatoires. Un nombre hors de ses bornes ne grise rien : il est refusé quand on valide, avec la raison — « 1 » est
     trop petit tant qu'on n'a pas fini d'écrire « 120 ».
584. **Six natures** : les quatre qu'il nomme — neutre, d'office ; information ; avertissement ; erreur — et deux de plus,
     réussite et question. Elle colore le filet du haut, le logo et le bouton A ; une popup neutre garde les couleurs
     ordinaires, sans logo. Le logo est une forme autant qu'une couleur, un rond, un triangle, un octogone : il se
     reconnaît sans distinguer les couleurs. Le bloc porte le même sur le diagramme.
585. **Le titre, le texte, les cases s'écrivent dans la fiche du bloc, ou se câblent.** Une popup ne demande pas six
     constantes autour d'elle. Le fil l'emporte, et la fiche le dit. « Message », « Question » et « Saisir une valeur »
     s'écrivent désormais ainsi, elles aussi.
586. **« Voir la popup » la montre sans rien compiler**, par-dessus l'éditeur, avec ce qu'on en sait : une constante
     câblée donne sa valeur, un autre fil son nom entre chevrons, l'image un rectangle gris.
587. **D'office, elle n'a pas de croix** : il faut répondre. « Croix » lui en donne une, et la touche Échap avec. Une
     popup sans bouton en a toujours une, sauf si elle se ferme seule.
588. **Celle qui se ferme seule montre son compte à rebours**, sur le bouton par lequel elle se fermera. Elle ne valide
     pas ce qu'on n'a pas rempli : « Comme par A », quand il manque une case, elle se ferme sans réponse.
589. **L'image est une entrée du bloc**, pas un fichier à nommer : celle d'un fichier, d'une caméra, ou que le diagramme a
     dessinée. Trop grande, elle est réduite ; elle n'est jamais agrandie.
590. **Trois largeurs, et une hauteur qui suit ce qu'elle contient.** Dans une petite fenêtre, la popup défile, et le
     texte d'un long bouton passe à la ligne : on peut toujours répondre.
591. **Une notification n'arrête pas le diagramme** : c'est ce qui la sépare d'une popup sans bouton. Cinq au plus à la
     fois, chacune dans le coin qu'on lui donne ; elle ne s'en va pas sous la souris de qui la lit.
592. **Une popup est dessinée dans la fenêtre du programme**, celle qui a le clavier, et non par Windows : elle a le thème
     de la vue, le même aspect partout, et l'on ne la perd pas derrière une autre fenêtre. Une seule à la fois.
593. **Sans IHM, elle passe par la console**, comme les boîtes d'avant : ses boutons, ses cases, ses réponses s'y
     choisissent par leur numéro. Le même diagramme sert aux deux.
594. **Un seul dessin pour toutes les pages** : la fenêtre d'une face-avant, une vue dessinée ou écrite à la main, la
     face-avant de l'éditeur, « Voir la popup ». La fenêtre de bureau le refait sans navigateur, aux mêmes mesures. L'erreur
     qui arrête un programme se montre désormais, dans la fenêtre d'une face-avant, comme une popup de nature « Erreur ».
595. **Les trois boîtes de la 0.61 changent de place, pas de nom** : elles quittent la famille Console pour le groupe
     « Popup », comme annoncé. Leur identifiant et le C++ qu'elles donnent restent les mêmes. Elles demeurent : des
     diagrammes s'en servent, et « Question » se pose plus vite qu'une popup à deux boutons.
596. **Aucun format ne monte** : une popup est un bloc du catalogue, avec ses réglages. Un Filaire d'avant dit ne pas
     connaître le bloc, et garde le fichier tel quel.
597. **Un appareil qui dort ne retient pas le diagramme.** Une page réduite dans la barre des tâches peut ne plus compter
     le temps : le programme referme lui-même une popup qui a un délai, une seconde et demie après.

## Le principe

- **Le programme reste un exécutable natif** ; Filaire n'interprète rien. Un VI exécuté seul est un programme à lui
  (`build/bin/face_<VI>`), qui sert ses valeurs par un petit serveur HTTP local du runtime ; l'éditeur s'y branche
  par l'outil. L'IHM est la même feuille, servie par le programme lui-même dans une fenêtre.
- **Les commandes se lisent en direct** pendant l'exécution ; **les indicateurs suivent chaque écriture**.
- **Sans interface** : un programme construit sans IHM reste l'exécutable console.
- Le poste qui exécute un programme à IHM doit avoir Edge ou Chrome. Les options de la ligne de commande d'Edge
  (dont `--app=` et `--kiosk`) ne sont pas un engagement de Microsoft ; Filaire se sert de `--app=` depuis la 0.13.
- **Sauf un programme à fenêtre de bureau** (28 décembre) : il dessine sa vue lui-même, dans le même processus, sans
  serveur ni navigateur, et ne demande au poste que Windows. Les commandes et les indicateurs y sont les mêmes
  variables, lues et réglées sous le même verrou.

## Ouvert

- Ses éléments à lui (décisions 627 à 639), à lui montrer sous son Windows et dans Edge : trois éléments choisis sur une
  IHM, « Garder comme élément… », la tuile posée deux fois, ses valeurs liées, le modèle changé puis « Mettre à jour » ;
  la même IHM en fenêtre de bureau. Rien de cela n'a été vu ailleurs que dans Chromium et sur un écran virtuel. Ce qui a
  été choisi sans lui, et qu'il peut vouloir autrement : une mise à jour qu'on demande (décision 632) ; l'élément entier
  au premier clic (décision 631) ; sur une face-avant, ses pièces posées sans lien entre elles (décision 636).
- Les popups (décisions 580 à 597), à lui montrer sous son Windows et dans Edge avec `DemoPopups` : « Démarrer… » et ses trois
  cases, « Consigne… », « À propos… » et son image, « Quitter… » qui se referme seule. Puis, dans l'éditeur, un double-clic sur
  un des blocs. Rien de cela n'a été vu ailleurs que dans Chromium, sur un écran virtuel et sous Wine. Ce qui a été choisi sans
  lui, et qu'il peut vouloir autrement : un sixième bloc pour les nombres (décision 580) ; pas de croix d'office (décision 587) ;
  les trois boîtes de la 0.61 gardées à côté des popups (décision 595). Ce que l'annonce garde pour la suite : un formulaire à
  plusieurs champs ; une barre de progression, et avec elle une popup que le diagramme referme lui-même.
- Plusieurs fenêtres dans une IHM (décisions 500 à 521), à lui montrer sous son Windows et dans Edge avec
  `DemoVueFenetres` : « Réglages », puis « Alarme… » dedans ; la consigne au plus haut, et « Alarme » et « Journal » qui
  s'ouvrent seules ; « Quitter ». Puis le même exemple, sa fiche réglée « De bureau ». Et dans l'éditeur, une fenêtre
  lâchée sur une autre, et le fond qui défile. Les fenêtres des programmes ont été essayées pour lui sur son PC, dans la
  nuit du 30 au 31 décembre, dans Edge et de bureau (`docs/etat.md`) ; il n'en a encore rien dit. Leur éditeur n'a
  été vu que dans Chromium. Pas essayé : deux écrans de densités différentes. Ce qui a été choisi sans lui, et
  qu'il peut vouloir autrement : le mot « Fenêtre » (décision 501) ; une modale qui ne fait pas attendre le diagramme
  (décision 508) ; pas de « Bouton de fenêtre » sur une face-avant (décision 517) ; les fenêtres qui restent sur la
  feuille pendant « Exécuter ce VI » (décision 518). Ce que le lot ne fait pas, et qu'il peut demander : une fenêtre
  dépendante qui sorte de sa parente, l'autre choix de la carte ; plusieurs exemplaires d'une même fenêtre ; la
  face-avant d'un sous-VI qui s'ouvre d'elle-même quand on l'appelle, comme dans LabVIEW.
- La palette de la face-avant (décisions 550 à 557), à lui montrer sous son Windows et dans Edge : un cadran pris dans la
  colonne de gauche, sa variable sur le diagramme, Ctrl+Z ; une ligne déjà posée, qui choisit son élément. Rien de cela
  n'a été vu ailleurs que dans Chromium. Ce qui a été choisi sans lui, et qu'il peut vouloir autrement : la variable
  locale créée avec la forme (décision 551), quand la vue web n'en crée pas (décision 552) ; les noms courts (décision
  557).
- Les fichiers (décisions 461 à 474), à lui montrer sous son Windows, dans Edge et dans une fenêtre de bureau : le petit
  dossier d'un champ, et surtout la boîte de Windows, qui doit s'ouvrir devant la fenêtre du programme ; un explorateur
  sur un vrai dossier, avec ses lecteurs. La boîte n'a été vue que sous Wine. Ce qui a été choisi sans lui, et qu'il peut
  vouloir autrement : le petit dossier qui vient de lui-même (décision 462) ; un clic qui choisit et un double clic qui
  ouvre (décision 465).
- L'horloge, les 7 segments, l'image (décisions 450 à 460), à lui montrer sous son Windows et dans Edge, puis dans une
  fenêtre de bureau : les trois à la fois, une image qui change à chaque tour. Rien de cela n'a été vu ailleurs que dans
  Chromium et sur un écran virtuel. Ce qui a été choisi sans lui, et qu'il peut vouloir autrement : l'écran d'un
  afficheur, clair comme le reste (décision 454) ; la date en français (décision 452).
- Ses retours sur le nœud « Propriétés » (décisions 190 à 199), à lui montrer sous son Windows : le bloc et son onglet,
  l'ID dans les fiches, la croix ; rien de cela n'a été vu ailleurs que dans Chromium. Ce qui a été choisi sans lui, et
  qu'il peut vouloir autrement : l'ID d'un élément lié à une variable, qui est le nom de sa variable (décision 194) ; un
  ID sans accent ni espace (décision 197) ; les VI fermés qui s'ouvrent quand un élément de la vue web change d'ID
  (décision 198) ; les autres nœuds « Propriétés », restés jaunes et avec leur titre (décision 199).
- Le nœud « Propriétés » (décisions 170 à 189), essayé sous son Windows le 29 décembre avec `DemoProprietes` : « Très
  bien ça fonctionne ». Ce qu'il n'a pas commenté : la lecture faite de sa phrase du 28, et l'ordre des lots (décision
  170). Ce qui a été choisi sans lui, et qu'il peut vouloir autrement : les propriétés qui sont les réglages de la
  fiche, sans « Valeur » (décision 171) ; pas de référence de contrôle (décision 172) ; le réglage absent, −1 ou « pas
  un nombre » (décision 175) ; une valeur hors bornes ramenée sans erreur (décision 176) ; un réglage écrit qui ne
  revient pas dans la fiche (décision 178) ; l'avertissement, et non le refus, pour un nœud dont rien ne montre la cible
  (décision 179) ; et, depuis la réunion avec les lots 3 à 5, le clavier qui n'est pas rendu à un élément qu'on grise ou
  qu'on cache (décision 167), l'onglet et le conteneur d'un élément, le bord d'une barre de menus, qui se lisent sans
  s'écrire (décision 168). Ce que le lot ne fait pas, et qu'il peut demander : les zones de couleur et « Tracer
  aussi » ; les menus d'une barre — un article grisé depuis le diagramme — ; les réglages d'une page écrite à la main ;
  ceux de la fenêtre elle-même — son titre, sa taille.
- La structure d'événements (décisions 115 à 136), à lui montrer sous son Windows et dans Edge : `DemoEvenements` — sa
  fenêtre, « Ajouter » pressé vite plusieurs fois, la glissière tirée, la fenêtre fermée par sa croix —, et la structure
  dans l'éditeur ; rien de cela n'a été vu ailleurs que dans Chromium, et sous Wine pour le programme. Ce qui a été
  choisi sans lui, et qu'il peut vouloir autrement : seuls les gestes font un événement, pas ce que le diagramme écrit
  (décision 119) ; la valeur lue seulement dans un cadre d'un seul type (décision 124) ; le bouton armé qui retombe à la
  fin de son cadre (décision 126) ; la fermeture qui ne se refuse pas (décision 127) ; le tunnel de sortie qui prend la
  valeur d'office de son type (décision 128) ; les noms des bornes — `ab`, `v`, `av`, `t` (décision 135). Ce que le lot
  ne fait pas, et qu'il peut demander : un avertissement pour une commande écoutée que le programme ne montre sur aucune
  IHM (décision 133) ; un événement quand le diagramme écrit une valeur — LabVIEW a pour cela une propriété à part,
  « Value (Signaling) » — ; des événements que le diagramme fabrique lui-même.
- Les VI de rappel (décisions 320 à 343), à lui montrer sous son Windows et dans Edge avec `DemoRappels` : tourner
  « consigne », presser « Marche », « Arrêt », puis « Quitter » ; fermer la fenêtre par sa croix ; et dans l'éditeur, le
  champ « Au changement » et « Nouveau VI… » ; rien de cela n'a été vu ailleurs que dans Chromium, et sous
  Wine pour le programme. Ce qui a été choisi sans lui, et qu'il peut vouloir autrement : les entrées reconnues à leur
  nom (décision 321) ; un VI appelé seulement quand le diagramme exécute l'IHM (décision 323), un à la fois (décision
  324) ; « Quitter l'IHM », qui ne ferme pas la fenêtre (décision 325) ; pas de VI de rappel pour la fermeture (décision
  326). Ce que le lot ne fait pas, et qu'il peut demander : un VI de rappel qui refuse le geste, ou qui refuse la
  fermeture ; un VI pour toutes les commandes à la fois, posé une fois.
- Les gestes sur un élément (décisions 344 à 358), à lui montrer sous son Windows et dans Edge : un clic sur un texte,
  un double clic, une touche, dans une structure d'événements et par un VI de rappel, dans la fenêtre du navigateur et
  dans celle de bureau. Ce qui a été choisi sans lui, et qu'il peut vouloir autrement : un geste qui vaut aussi pour ce
  qui contient l'élément (décision 349) ; les touches que le programme prend au navigateur (décision 352) ; un texte qui
  prend la souris dès qu'on en attend un clic (décision 354). Ce que le lot ne fait pas, et qu'il peut demander : le
  clic droit, avec un menu à dérouler ; la souris qui entre, qui sort, qui passe ; la molette ; un VI de rappel pour
  toute la fenêtre.
- Le nœud « Méthode » (décisions 400 à 417), à lui montrer sous son Windows et dans Edge avec `DemoMethodes` : une
  remarque tapée puis Entrée, plusieurs fois de suite sans toucher la souris ; « Nouvel essai » ; « Revenir devant dans
  3 s », une autre fenêtre posée devant, puis la fenêtre réduite ; « Quitter ». Rien de cela n'a été vu ailleurs que
  dans Chromium, sur un écran virtuel et sous Wine. Ce qui a été choisi sans lui, et qu'il peut vouloir autrement : un
  champ qui a le clavier et suit le programme, dans toutes les IHM (décision 409) ; pas de sortie qui dise que c'est
  fait (décision 404) ; remettre un panneau ne change pas d'onglet (décision 407) ; le diagramme ferme une fenêtre dont
  la croix est inactive (décision 412). Ce que le lot ne fait pas, et qu'il peut demander : choisir une ligne ou une
  branche, montrer un article, dérouler un menu, poser le curseur dans un texte.
- Les gestes d'un tableur et d'un arbre (décisions 418 à 431), à lui montrer sous son Windows et dans Edge avec
  `DemoCases` : une mesure tapée puis Entrée, dont la dernière colonne dit que sa ligne seule est contrôlée de nouveau ;
  plusieurs cases copiées, puis collées ; une pièce ouverte par son chevron, refermée, ouverte de nouveau ; puis le même
  exemple dans une fenêtre de bureau. Rien de cela n'a été vu ailleurs que dans Chromium, sur un écran virtuel et sous
  Wine. Ce qui a été choisi sans lui, et qu'il peut vouloir autrement : un événement par case quand on en colle
  plusieurs (décision 421) ; une ligne ajoutée ne change aucune case (décision 422) ; la case choisie annoncée à la fin
  du geste (décision 423) ; les noms des bornes, « L », « C » et « n » (décision 427). Ce que le lot ne fait pas, et
  qu'il peut demander : dire quelle ligne a été ajoutée ou retirée, refuser une saisie, déplacer une branche.
- Viser un élément reçu sur un fil (décisions 432 à 442), à lui montrer sous son Windows et dans Edge avec `DemoVoies` :
  tourner une voie jusqu'à son repère, une autre au-delà ; « Tout remettre à zéro » ; et, dans l'éditeur, « Viser »,
  « Un élément reçu sur un fil », puis « Créer une constante » sur l'entrée « ID ». Ce qui a été choisi sans lui, et
  qu'il peut vouloir autrement : un texte, et non une référence d'un type à elle, comme LabVIEW (décision 432) ;
  l'élément de la vue qui passe devant la variable du même nom (décision 434) ; l'erreur pour un ID que rien ne porte,
  et rien pour un texte vide (décision 437) ; un ID composé, qui ne suit pas l'élément renommé (décision 439). Ce que le
  lot ne fait pas, et qu'il peut demander : lire et écrire la valeur d'un élément reçu, donner la liste des éléments de
  l'IHM.
- Les éléments de plus pour une IHM (décisions 84 à 98), à lui montrer sous son Windows et dans Edge : la fenêtre de
  `DemoTableauDeBord` — le bouton rotatif tiré à la souris surtout —, la palette et la fiche de l'onglet « Vue web », la
  face-avant de son VI ; rien de cela n'a été vu ailleurs que dans Chromium. Ce qui a été choisi sans lui, et qu'il peut
  vouloir autrement : l'ordre des lots (décision 84) ; le point des nombres, là où son image a une virgule
  (décision 88) ; une barre qui change de couleur tout entière en entrant dans une zone, plutôt que par tranches
  (décision 89) ; l'arc de 240°, qui ne se règle pas, et le cadran qu'on ne règle pas à la main (décision 94) ; les noms
  des formes — « cadran », « bouton rotatif », « réservoir », « interrupteur à bascule », « interrupteur à levier ». Ce
  que le lot ne fait pas, et qu'il peut demander : des formes pour une énumération (des boutons radio, un sélecteur à
  crans) ; un interrupteur debout ; des graduations le long d'une glissière ; une échelle logarithmique ; deux aiguilles
  sur un cadran.
- Ranger (décisions 137 à 146), à lui montrer sous son Windows et dans Edge : « Aligner… » dans l'onglet « Vue web » et
  sur une face-avant en « Modifier », le cadre de sélection de la face-avant ; rien de cela n'a été vu ailleurs que dans
  Chromium. Les deux choix qui lui ont été annoncés le 28 décembre à 23 h 13, et qu'il n'a pas commentés : la plus
  grande largeur (décision 138), l'élément seul centré dans la fenêtre (décision 140). Ce que le lot ne fait pas, et
  qu'il peut demander : la plus petite largeur ou hauteur, une taille écrite pour tous ; centrer un groupe dans la
  fenêtre, aligner sur un bord de la fenêtre ; un vide choisi entre voisins, plutôt qu'égalisé ; des raccourcis au
  clavier ; l'ordre de tabulation sur une face-avant (décision 146).
- L'apparence et l'état (décisions 147 à 166), à lui montrer sous son Windows et dans Edge : « État » et « Apparence »
  dans la fiche d'un élément de l'onglet « Vue web » et d'une face-avant en « Modifier », la fiche de plusieurs éléments
  choisis, une fenêtre de programme avec des éléments grisés ; rien de cela n'a été vu ailleurs que dans Chromium, et
  les polices de son PC — `Segoe UI`, `Consolas` — n'ont pas pu y être essayées. Les trois choix qui lui ont été
  annoncés le 29 décembre à 1 h 23, et qu'il n'a pas commentés : « style » lu comme gras et italique (décision 150), la
  police par son nom, sans fichier emporté (décision 151), les réglages sur le corps de l'élément (décision 152) — où
  le libellé a reçu, en plus, sa couleur. Ce qui a été choisi sans lui, et qu'il peut vouloir autrement : l'encre que
  les lettres prennent d'elles-mêmes sur un fond réglé (décision 156) ; les réglages que chaque forme prend
  (décision 157). Ce que le lot ne fait pas, et qu'il peut demander : la décision 166.
- Le panneau et les onglets (décisions 220 à 245), à lui montrer sous son Windows et dans Edge : la fenêtre de
  `DemoVueOnglets`, la section « Conteneurs » de la palette, un élément lâché dans un panneau, la fiche des onglets ;
  rien de cela n'a été vu ailleurs que dans Chromium. Il a répondu à la carte de 3 h 27 le même jour, à 10 h 36 : le
  panneau est une zone fixe (décision 221), ce qui est fait. Ce qui a été choisi sans lui, et qu'il peut vouloir
  autrement : un élément sur
  un seul onglet, jamais sur tous (décision 223) ; ce qui dépasse coupé, sans défilement, et l'élément posé hors de
  l'intérieur qui reste dans la page (décision 224) ; les mesures de l'intérieur (décision 225) ; la barre qui ne se
  clique pas quand la variable de l'onglet est un indicateur (décision 228) ; l'ordre de tabulation réglé onglet par
  onglet (décision 230) ; le conteneur neuf qui arrive derrière (décision 234) ; le nom `classeur1` (décision 235) ; les
  libellés qui gardent l'encre de la fenêtre sur un fond réglé (décision 236). Ce que le lot ne fait pas, et qu'il peut
  demander : la décision 245.
- Le panneau et les onglets sur la face-avant (décisions 250 à 268), à lui montrer sous son Windows et dans Edge : le
  clic droit sur la feuille, un élément lâché dans un panneau, la fiche des onglets, un VI qui tourne et change
  d'onglet, la fenêtre d'un programme dont la face-avant en a ; rien de cela n'a été vu ailleurs que dans Chromium. Ce
  qui a été choisi sans lui, et qu'il peut vouloir autrement : la variable de l'onglet prise parmi celles que la
  face-avant montre (décision 254) ; une variable qui ne convient pas tolérée, là où une vue la refuse (décision 257) ;
  les conteneurs derrière le reste (décision 260) ; l'entrée ou la sortie retirée, et non supprimée, avec son conteneur
  (décision 262). Ce que le lot ne fait pas, et qu'il peut demander : la décision 268.
- La barre de menus (décisions 269 à 290), à lui montrer sous son Windows et dans Edge : la fenêtre de `DemoVueMenus` —
  un menu déroulé par-dessus tout, à la souris et au clavier, la barre debout et ses menus qui s'ouvrent sur le côté —,
  « Barre de menus » dans la palette, la fiche de ses menus, deux barres collées ; rien de cela n'a été vu ailleurs que
  dans Chromium. Il a répondu à la carte de 8 h 23 le même jour, à 10 h 37 : un article écrit son nom dans une
  variable (décision 270), ce qui est fait. Ce
  qui a été choisi sans lui, et qu'il peut vouloir autrement : la barre posée dans la fenêtre, qui couvre ce qui est
  sous elle au lieu de le pousser (décision 269) ; l'exemple dont la boucle lit la variable puis la vide, plutôt que de
  recevoir une structure d'événements (décision 271) ; un menu sans article qui se clique (décision 273) ; les noms
  `menu1`, `article1`, et le même nom permis dans deux barres (décision 274) ; l'article d'écran qui suit la règle d'un
  bouton d'écran (décision 276) ; l'éditeur qui colle, et non la fenêtre (décision 278) ; les bords partagés dans
  l'ordre du dessin (décision 279) ; les mesures (décision 283). Ce que le lot ne fait pas, et qu'il peut demander : la
  décision 290.
- La même barre sur la face-avant d'un VI (décisions 291 à 299), à lui montrer de même : « Ajouter une barre de menus »
  au clic droit sur la feuille, « Créer sa variable », et la fenêtre Edge d'un programme dont la zone en a une. Ce qui a
  été choisi sans lui : la commande qui n'a pas à se voir (décision 292) ; la barre sans bord où se coller sur la
  feuille d'un VI qui n'est pas l'IHM (décision 294) ; des onglets qui suivent l'article, à la place de « Mène à »
  (décision 296) ; pas d'exemple (décision 299).
- Le tableur et l'arbre (décisions 360 à 384), à lui montrer sous son Windows et dans Edge : la fenêtre de
  `DemoVueTableur` — taper dans les cases, ajouter et retirer des lignes, coller des cases venues de son tableur du
  bureau, qui n'a pas pu s'essayer ici —, la fiche des colonnes et celle des branches ; rien de cela n'a été vu ailleurs
  que dans Chromium. Ses deux questions ont leur réponse depuis le 30 décembre, celle qui était conseillée. Ce qui a
  été choisi sans lui, et qu'il peut vouloir autrement : un tableau de clusters qui commence vide (décision 370) ; le
  nom d'une branche plutôt que son titre (décision 373) ; les flèches qui choisissent aussitôt (décision 376). Ce que le
  lot ne fait pas, et qu'il peut demander : trier d'un clic sur un titre, annuler dans la fenêtre (décision 384).
- Les écrans d'une vue (décisions 71 à 83), à lui montrer sous son Windows et dans Edge : la fenêtre de `DemoVueEcrans`,
  les onglets d'écrans de l'onglet « Vue web », qui n'ont été vus que dans Chromium. Ce qu'il dira « à l'usage » :
  des vues au choix. Et ce qui a été choisi sans lui, qu'il peut vouloir autrement : un
  élément sur un écran ou sur tous, jamais sur deux parmi trois (décision 73) ; la barre et les boutons qui ne se
  cliquent pas quand la variable de l'écran est un indicateur (décision 76) ; une valeur sans écran qui ne fait rien,
  plutôt qu'un retour au premier (décision 77) ; l'écran retiré avec ses éléments (décision 79).
- La fenêtre de bureau (décisions 99 à 114 et 443 à 449), essayée sur son PC Intel le 30 décembre, par le pilote : à lui
  montrer là avec `DemoVueBureau`, sous sa main à lui, et sur son PC ARM64, où rien n'a tourné — la première
  compilation, son icône dans la barre des tâches, la fenêtre tirée d'un écran à l'autre à la souris ; les quatre
  réglages de la fiche, « Reste où elle s'ouvre » surtout, que seul Wine a joué. Ce qui lui a été
  annoncé avant d'écrire et qu'il n'a pas commenté : la police du système, MinGW seulement, la feuille de style, le
  script et les blocs de HTML propres au web, le dossier `tiers/` à côté de l'outil (décisions 101 à 104). Ce qui a été
  choisi sans lui et qu'il peut vouloir autrement : la croix qui redevient active quand le diagramme a fini
  (décision 107) ; l'icône qui n'est pas dans le fichier de l'exécutable (décision 109) ; l'aperçu, joué dans un
  navigateur (décision 114). Et ce que le lot laisse : MSVC ; une fenêtre sans barre de titre, sa position à l'écran,
  ses tailles minimale et maximale, que la feuille de route rangeait avec ces réglages et qu'il n'a pas demandées.
- Les cadrans et les interrupteurs dans la fenêtre de bureau (décisions 200 à 210), à lui montrer sur ses deux PC avec
  `DemoTableauDeBord`, « Fenêtre » réglée « De bureau » : le bouton rotatif tourné à la souris. Ce qui a été choisi sans
  lui : pas d'exemple de plus (décision 207).
- L'état et l'apparence d'un élément dans la fenêtre de bureau (décisions 211 à 219, 300 et 301), à lui montrer sur ses
  deux PC : une vue où des éléments nomment une police de Windows — Georgia, Consolas, une police qu'il a installée pour
  lui —, règlent un italique, un gras, une taille ; un élément grisé, sur le fond de la fenêtre et sur une image ; la
  même vue dans Edge, à côté. Rien de cela n'a été vu avec les polices de Windows. Ce qui a été choisi sans lui : la
  police cherchée par son nom de famille dans les dossiers de polices de Windows, penchée ou épaissie faute de mieux
  (décisions 217 et 218) ; ce qui s'écarte encore de la page, et qu'il peut vouloir autrement (décision 219).
- Les panneaux, les onglets et la barre de menus dans la fenêtre de bureau (décisions 305 à 313), à lui montrer sur ses
  deux PC : `DemoVueOnglets` et `DemoVueMenus`, « Fenêtre » réglée sur « De bureau » ; un menu déroulé qu'on laisse pour
  une autre fenêtre ; une barre à gauche, à droite, en bas. S'il a un écran tactile, les menus au doigt. Ce qui a été
  choisi sans lui : la barre dessinée par la fenêtre et non par Windows (décision 310).
- Le tableur et l'arbre dans la fenêtre de bureau (décisions 314 à 319), à lui montrer sur ses deux PC :
  `DemoVueTableur`, « Fenêtre » réglée sur « De bureau » ; taper dans les cases, copier des cases vers son tableur du
  bureau et en rapporter, avec la virgule de son Windows ; s'il a un écran tactile, faire défiler du doigt. Ses deux
  réponses attendues sur le tableur et l'arbre d'une vue web valent pour cette fenêtre aussi. Ce qui a été choisi sans
  lui : une saisie prise dès qu'on passe à autre chose, abandonnée à la fin du diagramme (décision 316).
- Sa demande du 28 décembre à 20 h 26, pour la fenêtre de bureau : les contrôles, l'apparence, les panneaux et la barre
  de menus, le tableur et l'arbre que d'autres lots ajoutent au modèle de la vue y sont dessinés depuis le 29 décembre
  (décisions 200 à 219, 300, 301 et 305 à 319) ; les événements et le nœud « Propriétés » y sont branchés (décisions 302
  à 304). Une forme ou un réglage que le designer apprendrait avant elle est dit par l'outil (décisions 113 et 206).
  Les VI de rappel y sont appelés comme depuis la page (décisions 320 à 343). Viendra à mesure ce que les lots suivants
  ajoutent : les événements d'un élément.
- Les variables globales sur une IHM, à lui montrer et à reprendre s'il le demande : la suppression refusée d'une globale
  montrée (décision 46) ; l'avertissement, et non le refus, quand le diagramme écrit une globale que la fenêtre règle
  (décision 42). Une limite de cette première version : un nœud de code ou un fichier de `code/` qui nomme `flg::x` voit,
  quand la globale est liée à l'IHM, une commande ou un indicateur du runtime (`flrt::Control<T>`, `flrt::Indicator<T>`),
  et non plus la variable nue. Il la lit et lui affecte une valeur comme avant ; `+=`, `++`, son adresse ou une méthode de
  son type ne se compilent plus : `flg::x.get()` en rend une copie.
- Le premier essai, sous son Windows et dans Edge, de `DemoVueWeb`, de `DemoVueDessinee`, de `DemoGlobalesIHM` et de
  l'onglet « Vue web ».
- Le thème d'une vue web, qu'il a choisi le 27 décembre à 18 h 03 (« Clair, sombre ou comme le système ») : à constater
  chez lui, « Comme le système » sous Windows, qui n'a suivi ici qu'un réglage simulé.
- Le canevas de la vue (décisions 50 à 52), à lui montrer dans Edge : il est dans un arbre à part de la page de l'éditeur,
  ce qui n'a été vu que dans Chromium. Et la règle « rien ne se charge d'ailleurs » (décision 51), qu'il peut vouloir
  moins stricte pour ses propres projets.
- L'aperçu (décisions 57 à 61), à lui montrer dans Edge : un cadre dans la page de l'éditeur, servi à une autre adresse
  de la machine (127.0.0.2 et les suivantes), ce qui n'a été vu que dans Chromium — F5 dans la page de l'aperçu compris,
  et l'éditeur qui survit à un script sans fin : à essayer chez lui, avec une boucle dans « Script ». S'il veut que l'aperçu joue
  aussi le diagramme, ou ses boîtes de dialogue, c'est un autre travail, à lui chiffrer. S'il préfère que Ctrl+S
  enregistre la vue même quand la page de l'aperçu a le clavier, c'est un choix à refaire avec lui (décision 60).
- La page reprise à la main (décisions 62 à 65) : elle garde les éléments de Filaire, et dépend donc des modules que le
  programme emporte. S'il attendait une page sans rien de l'outil, tout en HTML, c'est à lui de le dire.
- « Créer une variable » (décisions 66 et 67) : s'il veut y créer aussi une entrée, une sortie ou une globale.
- Le premier essai, sous son Windows, du mode labo depuis la 0.60.1, et de la 0.62 (fenêtre agrandie, plein écran).
- Le défaut des fils de MinGW-w64 que la 0.62 contourne (`docs/architecture.md` § 8, « Un fil par requête »), vu sous
  Wine seulement : savoir si une fenêtre d'IHM, ou l'éditeur, s'est déjà figé chez lui, et quel MinGW il a (`g++ -v`).
- Le signal : cluster (fait, conseillé) ou type de base (s'il le demande).
- L'IHM vue depuis un autre poste (possible, la page étant servie par le programme ; fermé d'office : 127.0.0.1).
- Un VI générique, une méthode de classe ou un VI à entrée de référence exécutés seuls depuis leur face-avant.
