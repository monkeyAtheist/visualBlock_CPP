# Filaire — la face-avant : ce qui a été demandé, ce qui est décidé, le découpage

Tenu depuis le 23 décembre 2026, quand la face-avant a commencé ; à jour de la 0.62.0 (26 décembre), des deux premières
étapes de la vue web, faites le même jour et toutes deux dans `main`, des variables globales sur une IHM (27 décembre,
dans `main`), de la troisième étape de la vue web, en deux parties (27 décembre, dans `main` le soir même), des écrans
d'une vue web (27 décembre au soir, dans `main` vers 22 h 05, temps universel), des deux premiers lots des éléments de
plus pour une IHM — cadrans, barres, interrupteurs (28 décembre, dans `main` à 23 h 11, temps universel) ; ranger les
éléments (nuit du 28 au 29 décembre, dans `main` le 29 à 11 h 05) —, et de la fenêtre de bureau d'une vue dessinée
(28 décembre, dans `main` le 29 à 12 h 33, temps universel).
Pour tout ce qui touche à la face-avant et à l'IHM des programmes, ce document dit ce que l'utilisateur a demandé,
avec ses mots, et ce qui a été convenu avec lui. La suite : `docs/feuille-de-route.md`, lots 2 à 6.
Depuis le 28 décembre, il dit aussi ce qu'il a demandé et choisi pour que le diagramme reçoive ce que l'utilisateur fait
dans une fenêtre : la structure d'événements, faite ce jour-là et dans `main` le 29 à 11 h 24 (temps universel), puis
les VI de rappel et les nœuds de propriétés et de méthodes, qui la suivent. Le nœud « Propriétés » est fait depuis
le 29 décembre, et dans `main` ce jour-là à 13 h 08 ; il l'a essayé aussitôt, et ses retours en ont changé l'aspect.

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
| Des éléments de plus pour une IHM, deuxième lot : ranger — aligner sur six repères, répartir, donner la même taille, dans une vue web et sur la face-avant ; le cadre de sélection de la face-avant | après la 0.62.0, sans numéro encore | nuit du 28 au 29 décembre ; dans `main` le 29 à 11 h 05 (temps universel) |
| La structure d'événements : le diagramme attend ce que l'utilisateur fait dans la fenêtre — la valeur d'une commande a changé, la fenêtre se ferme, le délai est écoulé | après la 0.62.0, sans numéro encore | 28 décembre ; dans `main` le 29 à 11 h 24 (temps universel) |
| La fenêtre de bureau d'une vue dessinée : le programme la dessine lui-même (Dear ImGui sur SDL3), sans navigateur ; ses options — croix inactive, taille fixe, non déplaçable, premier plan — et son icône | après la 0.62.0, sans numéro encore | 28 décembre ; dans `main` le 29 à 12 h 33 (temps universel) |
| La fenêtre de bureau : les cadrans, les barres et les interrupteurs du 28 décembre, dessinés comme dans la page | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` le même jour, avec elle |
| La fenêtre de bureau : ce qu'on y fait est un événement pour le diagramme, comme dans une page | après la 0.62.0, sans numéro encore | 29 décembre, en reprenant `main` après la structure d'événements ; dans `main` le même jour, avec elle |
| La fenêtre de bureau : un réglage que le diagramme écrit (le nœud « Propriétés ») s'y voit, comme dans une page | après la 0.62.0, sans numéro encore | 29 décembre, en réunissant les deux lots ; dans `main` le même jour à 13 h 08 (temps universel) |
| Le nœud « Propriétés » : le diagramme lit et écrit, pendant que le programme tourne, les réglages de la fiche d'un élément — sur la face-avant et dans une vue web dessinée | après la 0.62.0, sans numéro encore | 29 décembre ; dans `main` le même jour à 13 h 08 (temps universel) |
| Un ID par élément, le nœud « Propriétés » réduit à celui de sa cible sous un onglet de couleur, une croix par ligne : ses retours sur ce nœud | après la 0.62.0, sans numéro encore | 29 décembre, sur une branche ; pas encore dans `main` |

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
  et le nœud « Méthode » ;
- D, « la suite » : les propriétés et les événements des nouveaux contrôles (onglets, tableur, arbre, menus) à mesure
  qu'ils arrivent, la fenêtre de bureau à parité, les références d'éléments.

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

**29 décembre, 11 h 06 (temps universel)** — « J'ai un merge conflit pour merge le PR15 », écrit dans la discussion du
projet. Il venait de fusionner « Ranger les éléments » (la pull request 14), à 11 h 05, et la structure d'événements
(la 15) touchait les mêmes pages de documentation. `main` a été repris dans la branche de la 15 en gardant les deux
côtés, poussé à 11 h 21, et il lui a été répondu : « La pull request 15 se fusionne maintenant : GitHub n'y voit plus de
conflit. » Il l'a fusionnée à 11 h 24, sans rien écrire d'autre. Le nœud « Propriétés », qui attendait cette fusion, a
été posé sur ce `main`.

**29 décembre, 12 h 33 (temps universel)** — il fusionne la fenêtre de bureau (la pull request 16), sans rien écrire. Il
lui avait été dit, à 12 h 12, que le nœud « Propriétés » (la 17), qui touche les mêmes documents, repasserait alors en
conflit : il a repris ce `main` en gardant les deux côtés.

**29 décembre, 13 h 08 (temps universel)** — il fusionne le nœud « Propriétés » (la pull request 17), sans rien écrire,
et l'essaie sous son Windows, avec g++ 16.1.0.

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
  couleur et son pictogramme s'il vise une variable ou un décor. Sur une branche ; pas encore dans `main`.

**Ce qu'il a demandé, et qui reste**
- Une fenêtre qu'on ne déplace pas, qu'on n'agrandit pas, qu'on ne ferme pas par sa croix, hors du plein écran (lot 2) :
  fait le 28 décembre pour la fenêtre de bureau d'une vue dessinée ; reste pour la fenêtre du navigateur — celle d'une
  face-avant, d'une vue web —, qui ne le permet pas.
- Plusieurs vues dans un programme, au-delà des écrans d'une même fenêtre — plusieurs fenêtres à la fois, des vues au
  choix : il verra « à l'usage » (27 décembre, 18 h 18). Rien n'en est écrit.
- De la fenêtre de bureau, ce que le lot du 28 décembre laisse : la compiler avec MSVC ; ce qui ne vit que dans un
  navigateur (la feuille de style et le script de la vue, les blocs de HTML) ; l'icône dans le fichier de l'exécutable.
  Et ce que son message du 28 décembre, à 20 h 26, demande pour « les differents types d'IHM » : les contrôles, les
  apparences, les panneaux et les menus que d'autres lots ajoutent au modèle, à dessiner dans la fenêtre de bureau aussi
  — d'abord les huit formes du premier de ces lots, cadrans et interrupteurs, et les réglages d'une barre graduée,
  qu'elle montre aujourd'hui par leurs remplaçantes (décision 113).
- De sa demande du 28 décembre : régler l'apparence et l'état de chaque élément (police, style, bordure, couleurs, grisé,
  invisible) ; des onglets à contenu, et plusieurs panneaux dans une vue à la façon de LabWindows/CVI ; une barre de
  menus, en haut ou sur un côté ; un tableur et un arbre. Ce sont les lots 3 à 6 annoncés ce jour-là, dans un ordre qui
  n'est pas le sien.
  Et, de la même demande : les VI de rappel au déclenchement d'une action, seconde façon de recevoir les événements,
  qu'il a choisie avec la première (sa carte de 20 h 45) ; les événements propres à un élément ; le nœud de méthodes
  (« invoke nodes ») pour les éléments d'une IHM — le nœud de propriétés est fait.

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
    choix ne sont pas faites : il verra « à l'usage ».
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
    leur ordre — et dit que c'est la page qui les nomme : renommer un écran dans la fiche ne récrit pas la page.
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
    longue — une quinzaine de secondes de plus sur la machine des essais, sans doute davantage sur un PC qui émule son
    compilateur —, les suivantes non. Le programme tient toujours en un exe, sans DLL à côté de lui ;
    l'outil pose près de lui la notice des deux licences (`<programme>.licences.txt`), qu'elles demandent de joindre
    quand on le donne à quelqu'un.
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
     deux des éléments choisis en ont une.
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

Le nœud « Propriétés », le 29 décembre. Les décisions 147 à 169 sont celles d'un lot mené à part — l'apparence et
l'état des éléments — : elles arrivent avec lui. Rien n'est tranché avec lui dans ce lot : sa demande dit quoi, pas
comment, et il n'a répondu ni à la carte ni à l'annonce. Tranché en le faisant, sans lui, et dit à la livraison :

170. **Le nœud « Propriétés » avant les VI de rappel.** La carte qui le lui demandait a été retirée avant qu'il y
    réponde : le nœud est plus court, il sert dès que la fiche d'un élément gagne un réglage, et les VI de rappel
    reprennent ensuite la file d'événements déjà faite. L'ordre se change sans rien défaire.
171. **Une propriété est un réglage de la fiche**, ni plus ni moins : les clés que la table des éléments
    (`resources/ihm.elements.json`, décision 86) donne à chaque forme, et les cinq de tout élément — gauche, haut,
    largeur, hauteur, rang de tabulation. Un réglage que la fiche gagne devient une propriété sans une ligne de plus :
    « grisé » et « invisible » arriveront ainsi. Pas de propriété « Valeur » : la valeur se lit et s'écrit par la
    variable.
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
    d'un graphe déroulant, fixés quand la fenêtre se dessine.
183. **Depuis la face-avant d'un VI exécuté seul**, les réglages écrits se voient ; « Modifier » y montre de nouveau
    ceux de la fiche, et l'exécution suivante repart d'eux.
184. **Une variable visée sert au VI** comme par un accès : elle n'en est pas retirée tant qu'un nœud la vise, et sa
    fiche montre le nœud. De même **une variable globale visée sert au projet** : la page « Variables globales » dit
    quels VI la visent, et elle ne se supprime pas tant qu'un nœud la vise. Un nœud qui vise une variable ou un décor du
    VI ne devient pas un sous-VI, où il ne réglerait plus cet élément.
185. **Un décor de face-avant**, texte ou cadre, a pour réglages son texte, sa place et sa taille. À reprendre quand
    l'apparence des éléments donnera au texte ses propres réglages.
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

190. **Chaque élément d'une IHM a un ID, toujours, et c'est lui qui le désigne** — non plus le texte affiché. Un texte
    ou un cadre d'une face-avant en reçoit un d'office, le nom de sa sorte et le premier numéro libre : « Texte1 »,
    « Cadre1 ». Il est en tête de la fiche de l'élément, qui le change. Dans une vue web, il existait déjà sous
    « Nom » : le champ s'appelle « ID » lui aussi.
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
    couleur de la variable qu'il montre ; pour un décor de la vue, ce qu'il est. Sans cible, ou quand elle n'existe
    plus, le trait est rouge, en tirets. Les nœuds « Propriétés » d'un objet, d'une matrice et d'une classe gardent leur
    jaune : il ne parlait que de celui de l'IHM.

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
    la piste lui laisse ses lignes — vu de même, avec un nombre à quinze décimales. Une ligne de ce nombre a 16 px dans
    la fenêtre : ce que Cascadia Mono, la police à chasse fixe de Windows 11, lui donne dans une page d'après ses
    mesures publiées — calculé, pas vu sous Windows. Sous Linux, avec DejaVu Sans Mono, Chromium lui en donne 15 : la
    piste d'un élément debout y est plus longue d'un pixel par ligne que dans la fenêtre.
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

La fenêtre de bureau et la structure d'événements, réunies le 29 décembre : la première a repris `main` après la
seconde, et le raccord des deux est parti avec cette fusion. Tranché en le faisant, sans lui, d'après ce que fait la
fenêtre d'un navigateur. Les numéros 211 à 301 sont ceux de travaux qui ne sont pas encore dans `main` : personne ne
renumérote.

302. **Dans une fenêtre de bureau, tout ce que l'utilisateur règle est un événement, comme dans la page** — l'écran
    qu'il choisit aussi, par la variable de l'écran montré —, et fermer la fenêtre presse la commande d'arrêt, dont
    l'événement part de même. Sans commande d'arrêt, une structure qui attend « fenêtre fermée » donne au diagramme ses
    dix secondes pour finir.

La fenêtre de bureau et le nœud « Propriétés », le même jour. Les deux pull requests, la 16 et la 17, étaient ouvertes
sur le même `main` ; la 16 y est entrée la première, et le raccord part avec la 17. Tranché en le faisant, sans lui :

303. **Un réglage que le diagramme écrit refait l'élément dans la fenêtre de bureau sans rien valider ni relâcher** :
    une saisie en cours s'y poursuit, là où la page la valide avant de refaire l'élément. Un réglage retiré rend à
    l'élément son réglage d'office, comme dans la page, et non celui de sa fiche.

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
  (décision 179). Ce que le lot ne fait pas, et qu'il peut demander : « grisé » et « invisible », qui arrivent avec
  l'apparence des éléments ; les zones de couleur et « Tracer aussi » ; les réglages d'une page écrite à la main ; ceux
  de la fenêtre elle-même — son titre, sa taille.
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
- La suite de ce travail, chaque lot annoncé avant d'être écrit, avec ses questions : les VI de rappel — l'étude propose
  un champ « Au changement » dans la fiche d'un élément, des entrées reconnues à leur nom, et les blocs « Exécuter
  l'IHM », « Traiter les événements », « Quitter l'IHM » ; rien n'en est tranché avec lui au-delà de « les deux » — ; le
  nœud « Méthode ». Les raccords de la fenêtre de bureau aux événements et au nœud « Propriétés » sont faits (décisions
  302 et 303).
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
- La suite de sa demande du 28 décembre : les lots 3 à 6, chacun annoncé avant d'être écrit. Pour le tableur et l'arbre,
  lui demander d'abord quelles données ils montrent — un tableau de clusters, un tableau à deux dimensions.
- Les écrans d'une vue (décisions 71 à 83), à lui montrer sous son Windows et dans Edge : la fenêtre de `DemoVueEcrans`,
  les onglets d'écrans de l'onglet « Vue web », qui n'ont été vus que dans Chromium. Ce qu'il dira « à l'usage » :
  plusieurs fenêtres à la fois, des vues au choix. Et ce qui a été choisi sans lui, qu'il peut vouloir autrement : un
  élément sur un écran ou sur tous, jamais sur deux parmi trois (décision 73) ; la barre et les boutons qui ne se
  cliquent pas quand la variable de l'écran est un indicateur (décision 76) ; une valeur sans écran qui ne fait rien,
  plutôt qu'un retour au premier (décision 77) ; l'écran retiré avec ses éléments (décision 79).
- La fenêtre de bureau (décisions 99 à 114), qui n'a jamais tourné sur un vrai Windows : à lui montrer sur ses deux PC
  avec `DemoVueBureau` — la première compilation, avec son MinGW ; la fenêtre, son icône, sa police ; un écran à 125 ou
  150 % ; les quatre réglages de la fiche, « Reste où elle s'ouvre » surtout, que seul Wine a joué. Ce qui lui a été
  annoncé avant d'écrire et qu'il n'a pas commenté : la police du système, MinGW seulement, la feuille de style, le
  script et les blocs de HTML propres au web, le dossier `tiers/` à côté de l'outil (décisions 101 à 104). Ce qui a été
  choisi sans lui et qu'il peut vouloir autrement : la croix qui redevient active quand le diagramme a fini
  (décision 107) ; l'icône qui n'est pas dans le fichier de l'exécutable (décision 109) ; l'aperçu, joué dans un
  navigateur (décision 114). Et ce que le lot laisse : MSVC ; une fenêtre sans barre de titre, sa position à l'écran,
  ses tailles minimale et maximale, que la feuille de route rangeait avec ces réglages et qu'il n'a pas demandées.
- Les cadrans et les interrupteurs dans la fenêtre de bureau (décisions 200 à 210), à lui montrer sur ses deux PC avec
  `DemoTableauDeBord`, « Fenêtre » réglée « De bureau » : le bouton rotatif tourné à la souris, la police grasse des
  grands nombres (Segoe UI Bold), la ligne du nombre sous un réservoir, que seul un calcul donne pour Windows (décision
  209). Ce qui a été choisi sans lui : pas d'exemple de plus (décision 207).
- Sa demande du 28 décembre à 20 h 26, pour la fenêtre de bureau : les contrôles, l'apparence, les panneaux et la barre
  de menus que d'autres lots ajoutent au modèle de la vue y sont à dessiner. Les huit premières formes le sont depuis le
  29 décembre (décisions 200 à 210). Viennent ensuite, à mesure que ces lots arrivent dans `main` : l'apparence et
  l'état d'un élément — grisé, invisible, police, couleurs, bordure —, puis les panneaux et les onglets à contenu, dont
  le format est convenu avec leur lot ; une forme ou un réglage que la fenêtre ne dessine pas encore est dit par l'outil
  (décisions 113 et 206). Les événements et les nœuds de propriétés y seront à brancher.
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
