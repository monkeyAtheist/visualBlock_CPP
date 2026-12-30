# Filaire

Programmation visuelle par flot de données, à la manière de LabVIEW, qui **génère du C++ lisible et compile un exécutable**.

On dessine un diagramme : des blocs reliés par des fils typés. Filaire en déduit l'ordre d'exécution, écrit une fonction C++ par VI, appelle le compilateur et lance le programme. Le code généré est un vrai projet C++ : il se relit, se versionne et se recompile sans l'outil.

![L'éditeur : le projet d'exemple DemoSequence, après exécution](docs/apercu.png)

« Filaire » est un nom de travail. Version 0.62.0 : le prototype de bout en bout de la 0.1, les boucles et la condition de la 0.2, les tableaux de la 0.3, les variables de la 0.4, les structures qui règlent l'exécution (séquence, condition à plusieurs cas, désactivation) et la page des variables globales de la 0.5, les fils d'un cadre d'une séquence à un cadre suivant de la 0.5.1, le temps et les erreurs de la 0.6 (boucle cadencée, gestion d'erreur), le workspace et ses projets gérés depuis l'éditeur et les fils dont on choisit le tracé de la 0.7, la mise en page corrigée de la 0.7.1, le menu de pose rangé par familles, les blocs dont le nombre d'entrées se règle et le remplacement d'un bloc par un autre de la 0.8, les fils à travers les structures, la console interactive et les mathématiques de la 0.9, ses propres briques de la 0.10 (un sous-VI tiré d'une sélection, un nœud dont on écrit le code en C++, les erreurs du compilateur rendues au bloc qui les contient), les fonctions de base de la 0.11 (chaînes, fichiers texte et chemins, date et heure, arguments du programme et variables d'environnement, opérations sur les bits, entiers en hexadécimal et en binaire), le câblage au clic de la 0.12, avec ses points d'ancrage et ses branchements sur un fil, les variables à la fois entrée et sortie d'un VI et les blocs à exemplaires, l'éditeur dans sa propre fenêtre de la 0.13, sans console ni onglet de navigateur, les valeurs attendues de la 0.14 (la constante câblée sur l'entrée d'un sous-VI qui pilote une condition propose les cas de celle-ci), le calcul sur des tableaux entiers, les vecteurs et les matrices de la 0.15, les comparaisons de tableaux, en entier ou élément par élément, et les booléens sur des tableaux de la 0.16, les nombres complexes de la 0.17, les VI à entrée répétable et le code généré plus léger de la 0.18, la matrice devenue une classe, avec ses opérateurs, et les nœuds de propriétés et de méthodes de la 0.19, la fiche d'un fil et les registres à décalage qui travaillent sur une variable de la 0.20, les VI à sortie répétable de la 0.21, les formes variadiques de l'entrée et de la sortie répétables de la 0.22, les portes logiques, « Afficher » à plusieurs entrées et les structures qui n'écartent plus que ce qu'elles recouvriraient de la 0.23, les formats à la manière de `printf` et de `scanf`, avec onze blocs de chaînes de plus, de la 0.24, les macros (`#define`) du projet et des VI, avec la compilation conditionnelle (`#if`, `#ifdef`, `#ifndef`), de la 0.25, la famille « Analyse » de la 0.26 (dérivées et intégrales de mesures, champs sur une grille, statistiques, interpolation et ajustements), la famille « Signal » de la 0.27 (signaux de test, transformée de Fourier et spectre, fenêtres, filtres, convolution et corrélation), les macros-fonctions et les directives (`#ifdef`, `#if`, `#else`, `#endif`…) sur les pages des macros du projet et de chaque VI, le bloc « Appeler une macro », la norme C++20 au choix et les portes logiques par défaut de la 0.28, les tâches de la 0.29, qui exécutent une partie du diagramme en même temps que le reste, les instruments de la 0.30, un banc de mesure piloté par un port série, le réseau ou VISA, depuis une console ou depuis un VI, l'éditeur de code de la 0.31, qui colore, complète et contrôle ce qu'on écrit, sur les pages des macros comme dans le nœud de code, avec les fichiers de réglages INI, les fichiers et les textes JSON de la 0.32, la synchronisation entre tâches de la 0.33 (files d'attente, notificateurs, verrous, sémaphores, barrières, jetons d'arrêt et section exclusive), et maintenant la fin de l'exécution parallèle : la boucle For dont les tours s'exécutent en même temps, les verrous lecteurs-écrivain, les compteurs atomiques, et un programme qui, s'il se bloque, dit qui attend quoi. La 0.34.1 y ajoute une exécution qui ne recompile que ce qui a changé ; la 0.35, les liaisons : le port série, TCP, UDP, les pipes nommés et les programmes lancés, lus et écrits en attendant ou en arrière-plan, et une compilation fichier par fichier, sur plusieurs cœurs ; la 0.36, le web : des requêtes HTTP et HTTPS que le programme fait lui-même, sans programme externe, une session, et un serveur HTTP dans le diagramme ; la 0.37, SSH : une commande exécutée sur une autre machine, une liaison tenue avec elle, des fichiers envoyés et repris, par le client OpenSSH du système ; la 0.38, les clusters : des types du projet, qui réunissent plusieurs valeurs sous un nom et deviennent des `struct` dans le C++ ; la 0.39, les nombres et les énumérations : les entiers de 8 à 64 bits, signés ou non, le flottant simple, et des listes de noms qui deviennent des `enum class` ; la 0.40, le champ d'un champ : « Assembler » et « Désassembler » atteignent `limites.min` d'un seul nœud, à toute profondeur ; la 0.41, les classes : des attributs privés ou publics, des méthodes dessinées comme des VI, un constructeur et un destructeur, et un fil qui porte une référence à l'objet ; la 0.42, les nœuds « Méthode » et « Propriétés », à la manière des nœuds Invoke et Property de LabVIEW : une famille « Classe » de cinq blocs, quel que soit le nombre de classes, et les attributs privés lus et écrits par leurs accesseurs ; la 0.43, les getter et setter créés d'une case à cocher, que l'on complète, et qui suivent leur attribut ; la 0.44, l'héritage : des classes dérivées, sur autant de niveaux qu'il faut, la portée protégée, des méthodes virtuelles et virtuelles pures, des classes abstraites et des interfaces, avec des vues allégées, dont les explications ont rejoint l'aide ; la 0.45, la surcharge : plusieurs VI, plusieurs méthodes d'une classe, plusieurs constructeurs, de même nom et aux entrées différentes, que le C++ généré surcharge vraiment ; la 0.46, les opérateurs : `+`, `-`, `*`, `/`, `==` et `<` qu'une classe définit, et que les blocs de calcul et de comparaison appliquent à ses objets ; la 0.47, les membres de classe : attributs, constantes et méthodes de la classe plutôt que de l'objet, méthodes constantes, classes finales et à instance unique ; la 0.48, la famille « Système » : ce PC, son écran, son clavier et sa souris, les fenêtres de Windows, et le clavier et la souris simulés pour d'autres programmes ; la 0.49, les bibliothèques : les fonctions d'une DLL, déclarées par son en-tête `.h`, appelées comme des blocs, ses structures devenues des clusters ; la 0.50, l'image : des images PNG, BMP et JPEG lues, traitées et écrites par le programme lui-même, l'écran et les fenêtres capturés, sans rien à installer ; la 0.51, la caméra et la vidéo : une webcam lue image par image, sous Windows comme sous Linux, des films AVI écrits et relus, et sous Windows les MP4 ; la 0.52, le son : des WAV lus et écrits, le micro enregistré, le haut-parleur qui joue, sous Windows comme sous Linux, sans rien à installer ; la 0.53, le Wi-Fi : les réseaux visibles et le réseau connecté, lus par le programme lui-même sous Windows comme sous Linux, et les calculs du RSSI, de la puissance en milliwatts à la position par trilatération ; la 0.54, le Bluetooth : les appareils classiques et BLE que voit le PC, leur RSSI mesuré sur une durée, et les annonces des balises, dont l'iBeacon, lus par le programme lui-même sous Windows comme sous Linux ; la 0.55, le VI générique : un VI dessiné une fois pour plusieurs types, traduit en modèle de fonction C++, qu'un nœud de code appelle aussi par son nom, et les deux nœuds qui lui disent d'où il est appelé et ce qu'on câble sur ses entrées ; la 0.56, les dictionnaires : des valeurs rangées sous des clés, chaînes ou entières, un type de fil et une famille de neuf blocs, traduits en `std::map` ; la 0.57, la structure de spécialisation : dans un VI générique, un cadre par sorte de type, que chaque appel choisit selon son type T, et qui devient une spécialisation de la fonction C++ ; la 0.58, la connexion à un appareil BLE : un capteur, une montre, une carte faite main, connectés par le programme lui-même sous Windows comme sous Linux, leurs caractéristiques lues et écrites, leurs notifications reçues ; la 0.59, la face-avant : chaque VI a la sienne, une commande par entrée et un indicateur par sortie, et s'exécute seul depuis elle, ses valeurs réglées et lues pendant qu'il tourne ; la 0.60, les graphes de la face-avant : le graphe déroulant, qui garde chaque valeur écrite, le graphe d'un tableau, le graphe XY, et le signal, des valeurs avec leur pas, dont l'axe est en vraies unités ; la 0.61, l'IHM du programme : la face-avant du VI principal dans la fenêtre du programme compilé, sans console, avec ses boîtes de dialogue ; la 0.62, la fenêtre de ce programme : agrandie ou en plein écran dès son ouverture, et son contenu mis à l'échelle de la fenêtre.

## Ce que fait la version 0.62.0

- **La fenêtre du programme se règle.** Votre retour du 25 décembre à 17 h 46, `DemoIHM` ouvert sous votre Windows — la première fois qu'un programme à IHM de Filaire y tourne : « il faudrait pouvoir paramétrer le mode de fenêtre de l'appli », avec un plein écran où les éléments se redimensionnent d'eux-mêmes. La fiche de l'IHM a deux réglages de plus, « Au démarrage » et « Contenu de la fenêtre ». Faits ici avant le passage à Claude Code, comme vous l'avez choisi à 17 h 52.
- **« Au démarrage »** : la fenêtre s'ouvre à la taille de la zone (comme en 0.61), **agrandie**, ou en **plein écran**. Le plein écran est le mode « kiosque » d'Edge et de Chrome : la page couvre l'écran, sans barre de titre ni croix ; rien à déplacer, à réduire ou à fermer d'un clic. Alt+F4 ferme la fenêtre, et le programme s'arrête comme à toute fermeture ; un bouton « Arrêter » sur la face-avant, avec « À la fin du diagramme : La fenêtre se ferme », rend la main sans clavier.
- **« Contenu de la fenêtre »** : **à sa taille**, la zone garde ses pixels ; dans une fenêtre plus grande qu'elle, elle est maintenant au centre (elle restait en haut à gauche : votre seconde capture), et une fenêtre plus petite défile. **À l'échelle de la fenêtre**, la zone grandit et rétrécit avec la fenêtre, ses proportions gardées, au centre de ce qui reste : textes, commandes, voyants et graphes compris. Agrandir la fenêtre, l'ouvrir en plein écran, la redimensionner à la souris : le contenu suit.
- **Net à toute échelle** : textes et traits sont redessinés à la taille montrée, pas étirés ; un graphe se retrace avec autant de pixels qu'il en occupe, et son pointeur s'y lit comme à sa taille (l'étiquette du point survolé, le rectangle qui agrandit). Les boîtes de dialogue grandissent avec une zone agrandie, sans sortir de la fenêtre ; une zone réduite les laisse à leur taille, pour qu'elles restent lisibles.
- **Les deux réglages se combinent** : plein écran et à l'échelle, pour un écran d'atelier que la face-avant remplit ; agrandie et à sa taille, pour une face-avant au centre d'un grand écran ; à la taille de la zone et à l'échelle, pour une fenêtre ordinaire dont le contenu suit quand on l'agrandit — c'est le réglage de `DemoIHM`.
- **Ce que cette fenêtre ne sait pas faire** : une fenêtre de taille ordinaire sans croix, de taille fixe, ou qu'on ne déplace pas. Edge et Chrome ne le proposent pas à leurs fenêtres d'application. Il y faut une fenêtre que le programme crée lui-même, où le moteur d'Edge (WebView2) n'affiche que la page : c'est le lot suivant, à faire sur votre PC, où une fenêtre de Windows s'essaie pour de bon.
- **Le format 44** : « start » (`maximized`, `fullscreen`) et « fit » (`scale`) s'ajoutent à « ihm » ; un VI qui garde les réglages d'office reste au format 43. Dans le C++ : `ihm.start` dans `main.cpp`, et les options données au navigateur dans `ihm_transport.cpp` — `--start-maximized` ; `--kiosk`, que Chrome reçoit avec `--app`, et Edge avec l'adresse et `--edge-kiosk-type=fullscreen`, comme sa documentation l'écrit. En plein écran, une fenêtre réglée pour se fermer à la fin et qui ne le fait pas d'elle-même est fermée par le programme au bout d'une seconde, et non de trois.
- **Vérifié** : la fiche, le format, le C++ généré, les options reçues par le navigateur (un banc, et la branche Windows contre son faux Windows), trois fautes de plus posées dans la source du serveur de la fenêtre, toutes vues (trente-quatre) ; la page dans Chromium, à plusieurs tailles de fenêtre : la zone au centre, à l'échelle, les commandes réglées sous le pointeur, le graphe net et lu, les boîtes de dialogue. Et pour de bon : le programme lance un vrai Chromium sur un écran de 1 280 × 800 tenu par un gestionnaire de fenêtres ; sa fenêtre y est agrandie, ou en plein écran, et le reste ; en plein écran, de vraies touches : F11 et Échap n'en font pas sortir, Alt+F4 ferme la fenêtre et le programme finit de lui-même ; les réglages s'y suivent sur le même profil sans que l'un déteigne sur l'autre. **Pas sous Edge** : il n'y en a pas sur la machine des essais, et son plein écran se demande autrement que celui de Chrome ; ses options sont celles de la documentation de Microsoft, écrites et relues, jamais exécutées. Votre Windows sera leur premier essai : si le plein écran ne s'ouvre pas chez vous, c'est là qu'il faudra regarder.
- **Corrigé : la complétion sur une ligne longue.** Dans un champ de code (un nœud de code, une macro), la liste de complétion se fermait dès que le champ défilait : sur une ligne plus longue que le champ, où chaque lettre le fait défiler, elle disparaissait aussitôt ouverte. Elle suit maintenant le curseur, et ne se ferme que s'il sort de la vue. C'est la vérification de cette version qui l'a montré : un essai de la 0.55, qui tape un nom juste après une ligne trop longue, échouait une fois sur dix. Le défaut n'est pas de cette version : il date de la 0.31, celle de l'éditeur de code.
- **Corrigé : une demande restée sans réponse sous Windows.** Le serveur d'un programme à IHM, celui d'une face-avant qui s'exécute et celui de l'éditeur donnent un fil à chaque requête, et le détachaient aussitôt créé. Or les fils de MinGW-w64 (sa bibliothèque winpthreads, jusqu'à son correctif d'octobre 2026) ont un défaut : un fil que l'on détache alors qu'il a déjà fini peut empêcher le fil créé juste après de démarrer, ou planter le programme. La requête de ce fil restait alors sans réponse, sa liaison ouverte : de quoi figer la fenêtre d'un programme, ou laisser l'éditeur attendre. C'est la vérification de cette version qui l'a montré, sous Wine : un essai des boîtes de dialogue a échoué une fois ; rejoué des dizaines de fois, rien ; puis, la machine chargée, un lancement sur vingt-cinq. Un fil ne commence maintenant qu'une fois détaché, aux sept endroits où Filaire en détache un : sous la même charge, cinq cents lancements, aucune demande perdue. Le défaut n'est pas de cette version : il a l'âge de ces serveurs, la 0.2 au moins pour l'éditeur, la 0.59 pour la face-avant. **Observé sous Wine seulement** : je ne sais pas dire s'il se produisait sous votre Windows, ni à quelle fréquence. `g++ -v` en dit une partie : « Thread model: posix », ce sont les fils de winpthreads, et un MinGW d'avant octobre 2026 a le défaut. Si une fenêtre d'IHM ou l'éditeur s'est déjà figé chez vous sans raison, c'est un candidat.
- **Corrigé dans les essais** : celui de la fiche de l'IHM lisait la place de quatre champs en quatre fois, et la fiche, redessinée entre deux lectures, rendait parfois un champ qui n'y était plus (une fois sur six, sur la machine des essais d'aujourd'hui). Il les lit en une fois. Le défaut était dans l'essai, pas dans la fiche.
- **Pour Claude Code** : le dépôt porte maintenant ce qu'une session de Claude Code doit savoir et ce dont elle a besoin pour vérifier — `CLAUDE.md` à la racine, les outils de vérification dans `tools/`, l'état du projet et la feuille de route dans `docs/`. Voir « Travailler sur Filaire avec Claude Code », à la fin.
- **Pas encore** : la fenêtre à nous (sans croix, fixe, qu'on ne déplace pas, toujours au premier plan, avec l'icône du programme) ; le sélecteur de fichier ; les nœuds de propriété et la structure d'événements ; la vue web, que vous avez décrite le 23 décembre à 23 h 24 ; plusieurs fenêtres, plusieurs zones ; des éléments qui se réarrangent quand la fenêtre change de forme (à l'échelle, ils gardent leur disposition) ; un menu pour la fenêtre.

- **L'IHM du programme.** (0.61) Comme vous l'avez demandé le 23 décembre à 23 h 04 (« sur le VI principal on puisse choisir si, lorsque l'on build le programme, on affiche la face avant comme IHM ou non », avec ses zones d'affichage), sous la forme retenue à 23 h 24 (une fenêtre Edge ou Chrome), et comme annoncé le 25 décembre vers 1 h 30 après votre « on peut commencer » : la face-avant du VI principal peut être l'IHM du programme compilé. Une case, « IHM du programme », dans la barre de sa face-avant : cochée, le programme n'a plus de console, il ouvre une fenêtre à lui, qui montre cette face-avant. Ses commandes s'y règlent, ses indicateurs et ses graphes y suivent le diagramme, comme dans l'éditeur. C'est le troisième lot de l'étape 6.
- **La zone d'affichage** (0.61) : la fenêtre ne montre pas toute la face-avant, mais la partie que vous lui donnez, comme convenu le 25 décembre à 1 h 23 : un cadre posé sur la feuille, « Fenêtre du programme ». Ce qui est dans le cadre se voit dans la fenêtre ; ce qui est dehors reste pour le labo, quand le VI s'exécute depuis sa face-avant dans l'éditeur. En mode « Modifier », l'étiquette du cadre le déplace et ses poignées le redimensionnent, à la grille ; la fiche le règle au pixel près, et « Ajuster aux éléments » l'accorde à ce que la face-avant contient. La fenêtre s'ouvre à cette taille, avec le titre que vous lui donnez.
- **Une fenêtre, pas un navigateur** (0.61) : celle de Microsoft Edge, à défaut de Google Chrome, en mode application : ni onglets, ni barre d'adresse. Edge est sur tout Windows 10 ou 11 : rien à installer à côté de l'exe. Elle a son profil à elle (`%LOCALAPPDATA%\Filaire\IHM\<programme>`), et ne touche ni à vos onglets ni à votre session. Sans Edge ni Chrome, la page s'ouvre dans le navigateur par défaut, dans un onglet ; sans navigateur du tout, le programme le dit et s'arrête (code 3).
- **Tout est dans l'exe** (0.61) : la page de la fenêtre, ce sont les modules de l'éditeur qui dessinent une face-avant, compilés dans le programme, qui les sert lui-même à sa fenêtre, sur cette machine seulement (127.0.0.1, un port libre, un jeton tiré au hasard). Rien n'est interprété : le diagramme reste une fonction C++, celle du mode labo.
- **Le programme vit avec sa fenêtre** (0.61) : le diagramme part quand la fenêtre s'est ouverte, et fermer la fenêtre arrête le programme. Sur-le-champ ; ou bien, si vous le réglez ainsi (« À la fermeture de la fenêtre »), une commande booléenne passe à vrai, comme un bouton « Arrêter » : le diagramme finit alors de lui-même, dix secondes au plus, de quoi fermer un fichier ou couper une alimentation. Quand le diagramme a fini, la fenêtre reste sur les résultats, ou se ferme d'elle-même (« À la fin du diagramme »).
- **Une erreur que rien n'attrape** (0.61) s'affiche dans la fenêtre, qui reste ouverte tant qu'on ne l'a pas fermée : on y lit pourquoi le programme s'est arrêté, sans console.
- **Les boîtes de dialogue** (0.61) : trois blocs de la famille Console, « Message », « Question » (deux boutons, dont vous écrivez les libellés), « Saisir une valeur » (un champ, « Valider » et « Annuler »). La boîte s'ouvre dans la fenêtre du programme, et le diagramme attend la réponse. Quand le VI s'exécute depuis sa face-avant, dans l'éditeur, elle s'ouvre sur la face-avant ; dans un programme sans IHM, elle passe par la console. Le sélecteur de fichier sera du lot suivant.
- **Les demandes de la console** (0.61 ; « Demander un texte », « Demander un nombre », « Demander oui ou non », « Attendre la touche Entrée ») deviennent des boîtes dans un programme à IHM, qui n'a pas de console ; là où le programme attend un nombre, la boîte n'accepte qu'un nombre.
- **F5 et le labo** (0.61) : « Exécuter » (F5) compile le programme et le lance dans sa fenêtre ; ce qu'il écrit (« Afficher ») va dans la console de l'éditeur, et « Arrêter » l'arrête. « Exécuter ce VI », sur la face-avant, reste le mode labo : le VI dans l'éditeur, toute la face-avant, y compris ce qui est hors du cadre. `filaire build <projet> --sans-ihm` compile le programme de console, quoi que dise la face-avant.
- **Le format 43** (0.61) : les réglages de l'IHM s'enregistrent avec la face-avant du VI (« ihm », dans « panel ») ; un VI qui n'en a pas garde son format. Dans le C++ : `main.cpp` ouvre la fenêtre (`flrt::panel_window`), exécute le diagramme, et finit avec elle (`flrt::panel_close`) ; la page est dans `fl_ihm_page.cpp`, la fenêtre dans `ihm_transport.cpp`, les boîtes dans `fl_dialog.h`. Sous Windows, le programme est lié sans console (`-mwindows`).
- **Un exemple, `DemoIHM`** (0.61) : un banc de mesure dont le programme a sa fenêtre. Il demande le nom de l'opérateur, mesure une tension autour d'une consigne, dit si elle tient dans la tolérance, trace son évolution et note des relevés ; « Arrêter », ou la fenêtre fermée, finit la boucle, un message résume l'essai, et la fenêtre se ferme. Deux indicateurs, hors du cadre, ne sont là que pour le labo. Exemples : 39.
- **Corrigé** (0.61) : quand le programme d'un VI s'arrête de lui-même avant d'avoir ouvert sa face-avant, la barre dit « Terminé sur une erreur (code 2) », et non plus « Le VI contient des erreurs », qui envoyait chercher la faute dans le diagramme (votre capture du 25 décembre). Sous Windows, l'outil lancé par un autre programme, sa sortie dans un tube ou un fichier, est une ligne de commande comme une autre (il affichait « Cette commande s'utilise dans un terminal ») ; et `filaire run` y recopie la sortie du programme sans doubler ses fins de ligne.
- **Vérifié, et pour la première fois sous Windows** (0.61) : votre signalement du 25 décembre a montré ce qui manquait. Un MinGW-w64 croisé et Wine, qui exécute les programmes de Windows, sont installés sur la machine des essais : les branches Windows s'exécutent enfin. Les programmes générés : un VI et sa face-avant (la 0.60.0 y échoue comme chez vous, « argument inconnu », la 0.60.1 et la 0.61 y passent), un programme à IHM, sans console, ses boîtes de dialogue, sa fenêtre lancée par `CreateProcessW` avec son profil. Et l'outil lui-même, compilé comme le fait `build.bat` : il vérifie, génère les mêmes fichiers que sous Linux à l'octet près, compile et exécute un projet, et sert l'éditeur : F5, « Exécuter ce VI ». Les 39 exemples se compilent pour Windows contre les vrais en-têtes, sans avertissement. Wine n'est pas Windows, ce MinGW est un GCC 13 et non votre 16.1, et ni Edge ni Chrome n'y sont : la fenêtre y est un faux navigateur. Votre essai reste le vrai. Sous Linux : le serveur de la fenêtre par un banc (les pages qui arrivent, s'en vont, se rechargent, le navigateur qui s'arrête ou passe la main, la commande d'arrêt, les boîtes), trente et une fautes posées dans la source, toutes vues, le tout sous ASan et UBSan ; la page dans Chromium, et un vrai Chromium lancé par le programme lui-même.
- **Par rapport à l'annonce du 25 décembre** (0.61) : tout y est : le choix sur le VI principal, la zone, le titre et la taille, la fenêtre ouverte par le programme, sans console, dans un seul exe, la fermeture qui arrête le programme, la fenêtre qui reste à la fin, l'erreur montrée, les trois boîtes de dialogue. En plus : la commande d'arrêt, la fenêtre qui se ferme à la fin, les boîtes sur la face-avant en mode labo, les demandes de la console en boîtes, `--sans-ihm`, les corrections ci-dessus, et les essais sous Windows.
- **Pas encore** (0.61) : le sélecteur de fichier ; la vue web, que vous avez décrite le 23 décembre à 23 h 24 : une page HTML, CSS et JavaScript composée dans un éditeur visuel, que le programme prendrait pour IHM à la place de la face-avant ; plusieurs fenêtres, plusieurs zones ; une fenêtre dont le contenu suit la taille (fait en 0.62) ; une icône et un menu pour la fenêtre ; une fenêtre native, sans Edge ni Chrome.

- **Sous Windows, un VI s'exécute de nouveau depuis sa face-avant (0.60.1).** Vous l'avez signalé le 25 décembre à 1 h 58 : « Exécuter ce VI » finissait aussitôt sur « Erreur : argument inconnu : --filaire-face » (code 2), et la barre disait à tort « Le VI contient des erreurs ». Sous Windows, un programme relit sa ligne de commande entière, pour en garder les accents ; il y retrouvait l'option par laquelle l'éditeur lui donne le dossier de son exécution, que la face-avant avait déjà prise. La 0.59 et la 0.60 avaient ce défaut : aucun VI ne s'y exécutait depuis sa face-avant sous Windows, et les essais, faits sous Linux, ne passaient pas par là. Un essai rejoue désormais ce démarrage comme sous Windows. Rien d'autre ne change dans cette version : ce qui suit est la 0.60.
- **Les graphes.** (0.60) Comme vous l'avez demandé le 23 décembre à 23 h 04 (« des blocs graph un peu comme LabVIEW »), sous la forme retenue à 23 h 24 (des tableaux, et un type « signal »), et comme annoncé le 24 décembre vers 12 h 10 après votre « on peut continuer » : sur la face-avant, un indicateur peut être un graphe. C'est le deuxième lot de l'étape 6.
- **Trois graphes, comme dans LabVIEW** (0.60) : le graphe déroulant, pour un nombre : chaque écriture de sa variable lui ajoute un point ; le graphe, pour un tableau : une courbe, et une courbe par ligne pour un tableau à deux dimensions ou une matrice ; le graphe XY, pour des points : un tableau de complexes (la partie réelle en X, l'imaginaire en Y), des abscisses et des ordonnées réunies dans un cluster, un tableau de points. Ce n'est pas un type à part : c'est une forme de l'indicateur, comme l'afficheur ou la barre, que sa fiche propose quand le type de la variable se trace.
- **Le graphe déroulant ne perd aucun point** (0.60) : le programme garde lui-même chaque écriture, avec son instant, et la page les reçoit toutes, même quand une boucle écrit cent fois entre deux rafraîchissements. Son historique garde les 1 024 derniers points, ou ce que vous réglez, jusqu'à 65 536 ; son axe X compte les points, ou le temps écoulé ; il continue d'une exécution à la suivante (« En continu » ajoute un point par exécution d'un VI sans boucle), ou s'efface, au choix.
- **Le signal** (0.60) : des valeurs et leur pas. C'est un cluster du projet, « Signal », à trois champs : `Y`, un tableau de nombres ; `t0`, l'abscisse du premier ; `dt`, l'écart entre deux valeurs. Son graphe a ses abscisses en vraies unités, des secondes ou des hertz, sans rien régler ; un tableau de signaux donne plusieurs courbes, chacune avec son pas. « Ajouter un type ▾ › Signal » l'ajoute au projet, « Ajouter un graphe de signal » aussi ; « Assembler » le construit sur le diagramme. Tout cluster qui a un seul tableau de nombres et un nombre nommé `dt` se trace ainsi.
- **Plusieurs courbes sur un graphe** (0.60) : « Tracer aussi », dans sa fiche, y ajoute d'autres indicateurs de la face-avant : une consigne et une mesure, une valeur efficace et une crête. La légende les nomme, et un clic sur un nom cache sa courbe. Huit couleurs, toujours dans le même ordre, et une marque de point par courbe ; au-delà de huit, les courbes sont grises.
- **Les axes et le tracé** (0.60) : le nom de chaque axe ; ses bornes, ou une échelle automatique, aux graduations rondes ; l'origine et le pas d'un tableau, pour un axe en millisecondes sans passer par un signal ; une ligne, des points, ou les deux ; un repère orthonormé pour un graphe XY, où un cercle reste un cercle.
- **Lire et agrandir** (0.60) : sous le pointeur, un trait suit l'abscisse et une étiquette donne la valeur de chaque courbe ; un rectangle tiré à la souris agrandit ce qu'il entoure, un trait horizontal l'axe X seul, un trait vertical l'axe Y seul ; un double-clic, ou « Échelle auto », revient à tout. Le zoom et les courbes cachées tiennent d'une exécution à la suivante.
- **Copier, enregistrer** (0.60) : le clic droit sur un graphe copie ses valeurs en colonnes, pour un tableur, et enregistre son image (PNG).
- **Poser un graphe** (0.60), de trois façons : un clic droit sur une sortie du diagramme, « Tracer sur un graphe… » : la variable est créée et reliée, et le graphe est celui qui convient au type ; « Variables › Graphes », dans le menu des blocs ; un clic droit sur la feuille de la face-avant, « Ajouter un graphe… », qui pose aussi son écriture sur le diagramme. Et tout indicateur dont le type se trace devient un graphe par sa fiche, « Forme ».
- **De grands tableaux** (0.60) : cent mille points se tracent, ramenés à une colonne par pixel où le plus bas et le plus haut restent visibles ; un état lourd espace les suivants, pour que la page suive.
- **La console** (0.60) : exécuté depuis sa face-avant, un VI n'y écrit plus les sorties qu'un graphe montre ; un tableau de mille points la noyait, à chaque exécution d'un VI lancé en continu. Et une ligne de plus de 20 000 caractères n'y est montrée qu'à son début : cent mille nombres écrits d'un trait figeaient la page une demi-minute, ce que les essais des graphes ont fait voir.
- **Ni format nouveau, ni interprète** (0.60) : un graphe est un réglage de son élément (`"style": "graph"`, ses axes, son tracé), que le VI enregistre avec lui. Le format reste le 42, et une 0.59 ouvre le fichier : elle y montre une liste. Dans le C++, la fonction du VI ne change pas : un `flrt::Indicator<T>` garde ses écritures quand l'éditeur le lui demande au lancement, et les rend avec son état.
- **Un exemple, `DemoGraphes`** (0.60) : « Main », une sinusoïde dans du bruit et son spectre, deux signaux dont l'axe est en secondes et en hertz ; « Oscilloscope », qui tourne : un signal rafraîchi à chaque tour, sa valeur efficace et sa crête sur un graphe déroulant ; « Constellation », des symboles à quatre états dans du bruit, sur un graphe XY orthonormé.
- **Vérifié** (0.60) : la trace, par le banc de la face-avant : chaque écriture rendue une fois et une seule d'un état au suivant, la longueur tenue, une variable locale qui disparaît avant la fin, 60 000 écritures sans attente pendant que la page lit, sous ASan et UBSan ; six fautes de plus posées dans la source, toutes vues. Ce que l'éditeur calcule pour dessiner (ce qu'un type trace, les courbes, les échelles, l'allègement d'une longue courbe, la trace), sous Node : 149 contrôles. Le cœur : la trace dans un VI compilé, depuis l'outil, la console, l'exemple. L'éditeur, dans Chromium, par douze essais : les formes selon le type ; le tracé lu dans le canevas, là où la courbe doit passer et là où elle ne doit pas ; cent mille points ; autant de points que de tours sur un graphe déroulant ; la lecture, le zoom, la légende ; les valeurs copiées, l'image ; les trois façons de poser un graphe ; l'exemple. **Rien n'a été exécuté sous Windows.**
- **Par rapport à l'annonce du 24 décembre** (0.60) : tout y est : les trois graphes, le signal, les échelles automatiques ou fixes, la légende, la lecture sous le pointeur, le zoom, la pose depuis la face-avant et depuis le menu des blocs. En plus : « Tracer aussi », la pose depuis une sortie du diagramme, les valeurs copiées, l'image enregistrée. Une précision : le signal est un cluster du projet, non un type de base de Filaire. Il se lit et se construit donc par « Assembler » et « Désassembler », comme tout cluster ; en contrepartie, les blocs de la famille Signal (« Sinusoïde », « Spectre d'amplitude »…) prennent et rendent toujours des tableaux, et c'est à vous d'y joindre le pas.
- **Pas encore** (0.60) : la face-avant du VI principal comme IHM du programme compilé, dans une fenêtre Edge ou Chrome, et ses zones (0.61) ; une échelle logarithmique ; des curseurs posés sur le graphe, et la mesure entre deux curseurs ; deux axes Y ; un graphe d'intensité (une image), un graphe de booléens ; les blocs de la famille Signal qui prendraient et rendraient un signal ; puis les nœuds de propriété et la structure d'événements, la vue web et son éditeur visuel.

- **La face-avant.** (0.59) Comme vous l'avez demandé le 23 décembre à 23 h 04, d'après le point envoyé vers 23 h 08 et vos réponses de 23 h 24 : chaque VI, chaque sous-VI a sa face-avant, que l'on affiche à la place de son diagramme. Chaque entrée y a sa commande, chaque sortie son indicateur, posés d'office. C'est le premier lot de l'étape 6, la face-avant de chaque VI et le mode « labo » ; les graphes, puis la face-avant du programme compilé, viennent ensuite. Voir « Face-avant ».
- **Passer d'une face à l'autre** (0.59) : le commutateur « Diagramme | Face-avant » sur la ligne des onglets, Ctrl+E, le pupitre au bout de la ligne d'un VI dans l'explorateur, ou son menu. Pas de fenêtre volante : la face-avant prend la place du diagramme, l'onglet dit laquelle est montrée, et la session s'en souvient.
- **« Exécuter ce VI »** (0.59) (Ctrl+R), le mode labo : le VI est compilé et lancé seul, ses sous-VI avec lui, avec les valeurs de ses commandes. Pendant qu'il tourne, chaque lecture d'une commande prend sa valeur du moment, et chaque écriture d'une sortie se voit sur son indicateur. « Arrêter » l'interrompt ; « En continu » le relance dès qu'il a fini, pour qu'un VI sans boucle suive ses commandes.
- **Les éléments** (0.59) : pour un booléen, un bouton, un interrupteur, une case à cocher, un voyant ; pour un nombre, un champ avec ses flèches, une glissière, un afficheur, une barre ; pour une énumération, une liste ; pour un texte, un champ d'une ou de plusieurs lignes ; pour un cluster, un groupe, avec un élément par champ ; pour un tableau, une liste de ses éléments ; pour un tableau, un dictionnaire, une matrice, un complexe à régler, la même écriture que dans une constante. Un élément a la couleur de son type ; une commande a le trait épais et le fond teinté, un indicateur le trait fin.
- **L'action mécanique d'un bouton** (0.59), demandée le 23 décembre à 23 h 24 : les six de LabVIEW. Commutation à l'appui, au relâchement, jusqu'au relâchement ; armement à l'appui, au relâchement, jusqu'au relâchement, où la valeur revient à faux dès que le diagramme l'a lue. Pour un champ ou une glissière, la valeur est prise pendant la saisie ou à la validation, au choix.
- **« Modifier »** (0.59) : les éléments se choisissent, se déplacent sur une grille, à la souris ou aux flèches, se redimensionnent, se règlent dans leur fiche : forme, libellé, bornes, pas, unité, décimales, textes, couleur du voyant. Des textes et des cadres rangent la face-avant. Une variable locale du VI s'y pose, en indicateur ou en commande. Tout s'annule et se refait, comme sur le diagramme.
- **Les valeurs initiales** (0.59) : « Valeurs » prend les valeurs réglées comme valeurs initiales des entrées du VI, ou revient à celles-ci.
- **Rien n'est interprété** (0.59) : un VI exécuté seul est un vrai programme, `build/bin/face_<VI>`, compilé à côté de celui du projet, qui n'en est pas changé. Il ouvre un petit serveur sur la machine, par lequel l'éditeur lit ses indicateurs et règle ses commandes. `filaire build <projet> --face <VI>` le compile sans l'éditeur ; lancé à la main, il prend ses entrées en options et écrit ses sorties, comme un programme.
- **Le C++** (0.59) : une commande est un `flrt::Control<T>`, un indicateur un `flrt::Indicator<T>` (`fl_panel.h`) ; la variante du VI est la fonction `flp::vi_<VI>`, dans `face_<VI>.cpp`, où une lecture prend une copie de la commande et une écriture affecte l'indicateur.
- **Le format 42** (0.59) : un VI où un élément est posé, déplacé ou réglé s'écrit au format 42 (« panel », ses « items ») ; une face-avant laissée telle qu'elle se pose d'office n'enregistre rien, et le VI garde son format.
- **Ce qui ne s'exécute pas seul** (0.59), et que le bouton dit : un membre de classe (il lui faut un objet), un VI générique (son type vient de l'appel), un VI qui reçoit ses valeurs sous une forme variadique du C++. Une référence (une file d'attente, une liaison, une caméra, un appareil BLE), un objet, une session d'instrument n'ont pas d'élément : le VI les reçoit non créés.
- **Un exemple, `DemoFaceAvant`** (0.59) : « Banc », un banc de mesure simulé qui tourne jusqu'à « Arrêter » : un interrupteur d'alimentation, une glissière de consigne, la liste de l'unité, le bouton « Relever » qui note la tension, un voyant au-dessus de 9 V, la liste des relevés ; « Convertir », un sous-VI que l'on essaie seul depuis sa face-avant ; et le programme du projet, qui écrit 1,5 V dans trois unités et finit.
- **Vérifié** (0.59) : le serveur du programme par un banc (`tests/banc_panel.cpp`) : chaque type aller et retour, ce qui est refusé, l'armement, la fin, des requêtes mal formées et 1 800 réglages tirés au hasard contre un modèle, sous ASan et UBSan, et sept fautes posées dans la source, toutes vues. Le cœur de bout en bout : chaque type dans un VI généré, les variables locales, un registre, une référence, les refus, l'outil. L'éditeur dans un navigateur : le commutateur, l'exécution, les valeurs en direct, les six actions mécaniques sur un VI qui tourne, « Modifier », les décors, « En continu ». Chaque VI de chaque exemple a été généré seul : 53 se compilent, 42 sont refusés avec leur raison (des membres de classe et des VI génériques). **Rien n'a été exécuté sous Windows** : le serveur du programme repose sur les liaisons TCP de la 0.35, dont la branche Windows n'est que compilée ici contre des en-têtes factices.
- **Par rapport au point envoyé** (0.59) : tout le premier lot y est. En plus : « En continu », les textes et les cadres, les valeurs initiales, la barre et la liste. En moins : on ne crée pas une variable depuis la face-avant (elle vit par ses nœuds du diagramme : on la crée là, elle arrive ici).
- **Pas encore** (0.59) : les graphes et le type « signal » (le lot suivant, 0.60) ; la face-avant du VI principal comme IHM du programme compilé, dans une fenêtre Edge ou Chrome, et ses zones (0.61) ; les nœuds de propriété et la structure d'événements ; la vue web et son éditeur visuel, que vous avez demandés le 23 décembre à 23 h 24 comme l'autre choix d'IHM ; une image montrée ou un son tracé sur la face-avant (seules leurs dimensions et sa durée le sont) ; un tableau réglé case par case.

- **La connexion à un appareil BLE.** (0.58) Comme vous l'avez demandé le 22 décembre à 11 h 01, d'après le plan envoyé le 23 décembre vers 12 h 35 : le programme se connecte à un appareil BLE (un capteur, une montre, un cardiofréquencemètre, une carte faite main), lit et écrit ses caractéristiques et reçoit ses notifications, par lui-même, sans rien à installer, sous Windows comme sous Linux. Deux groupes de plus dans la famille Bluetooth : « Connexion GATT » et « Mesures standard ». Voir « Connexion à un appareil BLE (GATT) ».
- **Un type de fil, « appareil BLE »** (0.58) : une référence, comme une caméra ou une liaison. « Connecter un appareil BLE » le rend ; les autres blocs le prennent et le rendent, de quoi les enchaîner. Son fil est bleu et fin. C'est aussi le type d'une variable, d'une globale, d'une broche de nœud de code ; il n'a pas de constante, ne forme pas de tableau et ne va pas dans une file d'attente.
- **Se connecter** (0.58) : par l'adresse de l'appareil (celle que donne « Chercher les appareils Bluetooth ») ou par son nom ; un appareil que le système ne connaît pas encore est d'abord cherché, le temps du délai. Ses services et ses caractéristiques sont lus à la connexion : « Lister les caractéristiques » les donne, avec leur nom en clair pour les standards (« Niveau de batterie », « Mesure de fréquence cardiaque ») et ce qu'elles permettent.
- **Lire, écrire, recevoir** (0.58) : « Lire une caractéristique » interroge l'appareil, jamais un cache du système ; « Écrire une caractéristique », avec ou sans réponse ; « Activer les notifications » (ou les indications), puis « Attendre une notification », qui rend les valeurs une à une, dans l'ordre, sans en perdre (jusqu'à 10 000 en attente par caractéristique), avec un délai, sans fin ou sans attendre. Une caractéristique se désigne par son UUID, court (« 2A19 ») ou entier.
- **Les mesures standard** (0.58) : « Décoder la fréquence cardiaque » (la caractéristique 2a37 des ceintures et des montres : les battements par minute, le contact avec la peau, l'énergie dépensée, les intervalles RR) et « Décoder un nombre IEEE 11073 » (le nombre des thermomètres, tensiomètres et glucomètres, sur 32 ou 16 bits).
- **Se déconnecter** (0.58) : « Déconnecter l'appareil BLE », pour toutes les copies du fil ; une attente dans une autre tâche tourne court. Sinon, l'appareil se déconnecte de lui-même quand plus rien ne s'en sert, à la fin du programme au plus tard. Un appareil déjà connecté avant (par le système, ou par un autre programme) le reste.
- **Sous Linux** (0.58), par BlueZ, à travers le bus système D-Bus, avec le protocole de la 0.54, écrit dans le programme ; **sous Windows**, par WinRT (Windows 10 version 1703 ou plus récent), cherché à la demande dans `combase.dll`. Rien de plus à lier.
- **L'erreur −19** (0.58) : un appareil introuvable ou qui ne répond pas à temps ; une caractéristique absente, ou qui ne se lit, ne s'écrit ou ne notifie pas ainsi ; un appareil qui demande un appairage (à faire d'abord dans les paramètres Bluetooth de Windows, ou par `bluetoothctl` sous Linux) ou qui refuse, avec son code d'erreur ATT ; un appareil perdu en cours de route. Une gestion d'erreur l'attrape.
- **Le C++** (0.58) : `flrt::BleDevice`, et un appel par bloc, `flrt::bt_connect(…)`, `flrt::bt_read(…)`, dans `fl_bluetooth.h` ; `bluetooth_calc.cpp` gagne les noms des caractéristiques et les décodages, `bluetooth_transport.cpp` la connexion, avec BlueZ et avec WinRT.
- **Le format 41** (0.58) : un VI dont une variable, ou une broche d'un nœud de code, est un appareil BLE s'écrit au format 41 ; les autres gardent le leur, et les blocs ne changent pas le format. Les trente-cinq exemples de la 0.57 génèrent le même C++, au numéro de version près ; seuls les fichiers du Bluetooth que `DemoBluetooth` emporte gagnent la connexion.
- **Un exemple, `DemoGatt`** (0.58) : un cardiofréquencemètre, connecté par son nom (« Cardio », à remplacer par celui du vôtre) : ses caractéristiques comptées, son nom et sa batterie lus, dix mesures reçues par notification et décodées, puis la déconnexion. Sans Bluetooth ou sans l'appareil, la gestion d'erreur le dit.
- **Vérifié contre des faux** (0.58) : la branche Linux contre le faux BlueZ de la 0.54, étendu au GATT, sur un vrai bus D-Bus : des connexions refusées ou lentes, des services jamais lus, des appareils qui apparaissent pendant la recherche ou qui se perdent, des lectures et des écritures refusées avec leur code ATT, des rafales de notifications. La branche Windows contre un faux WinRT, écrit d'après la documentation et les IDL de Windows : des opérations qui finissent tard ou sont annulées, des évènements reçus sur un autre fil, et chaque référence COM rendue. Les faux vérifient aussi que le programme ne laisse rien derrière lui : pas de notification jamais arrêtée, pas d'appareil laissé connecté. Les décodages sont comparés, sur 8 000 tirages au hasard, à des modèles écrits à part, en Python ; et des appareils tirés au hasard (leurs services, leurs caractéristiques, leurs refus, leurs notifications), avec des opérations au hasard, passent contre les deux faux, chaque réponse prédite par un modèle écrit à part.
- **Par rapport au plan annoncé** (0.58) : les valeurs lues, écrites et reçues sont des octets dans une chaîne, et non un tableau d'U8 : ce sont ceux des liaisons de la 0.35, que « Octet », « Octets en nombres », « Octets en hexadécimal » et « Hexadécimal en octets » savent déjà lire et faire, et un texte (le nom d'un appareil) s'y lit tel quel. Le reste suit le plan.
- **Une correction** (0.58) : le « ? » d'un bloc du Wi-Fi ou du Bluetooth ouvrait l'aide sur les blocs en général ; il ouvre maintenant le sujet de sa famille.
- **Pas encore** (0.58) : appairer un appareil depuis le programme ; les descripteurs, hors celui des notifications ; faire du PC un appareil BLE (un serveur GATT, une balise qui annonce) ; le port série du Bluetooth classique (RFCOMM). **Rien n'a été exécuté avec un vrai appareil BLE, ni sous Windows** : votre essai de `DemoGatt` avec un cardiofréquencemètre, ou d'un VI qui parle à votre carte, dira le reste. Voir « Limites ».

- **La structure de spécialisation.** (0.57) Comme vous l'avez demandé le 22 décembre à 11 h 01, d'après le plan envoyé le 23 décembre vers 3 h : dans un VI générique, une structure à plusieurs cadres, un par sorte de type. Chaque appel garde le premier cadre qui accepte son type T, dans l'ordre des cadres, à défaut le cadre par défaut. C'est la structure de spécialisation de type de LabVIEW, et en C++ une spécialisation de la fonction par type.
- **Ce qu'un cadre accepte** (0.57) : des sortes de type (entier, entier signé, entier non signé, flottant, nombre réel, complexe, booléen, chaîne, énumération, cluster, tableau, dictionnaire, image, son, matrice), des types précis (`f64`, `u8`, `f64[]`, `dict<string,f64>`, un cluster ou une énumération du projet), plusieurs à la fois, et « défaut ». Un cadre « u8 » placé avant un cadre « entier » prend les octets à part.
- **Dans un cadre, T est connu plus précisément** (0.57) : un cadre est vérifié pour les types qui le gardent, et pour eux seuls. Dans un cadre « entier », les blocs de bits acceptent T ; dans un cadre « chaîne », « Majuscules ». Une faute dans le cadre choisi est dite sur l'appel et dans le VI, avec le type et l'appel en cause, comme toute faute d'un VI générique.
- **La différence avec LabVIEW** (0.57), annoncée avec le plan : LabVIEW garde le premier cadre qui compile, et une faute y fait passer au suivant sans rien dire ; ici le cadre se choisit par ses types, et sa faute est dite. Un type qu'aucun cadre n'accepte, sans cadre par défaut, est une erreur de l'appel ; un cadre sans type, deux cadres par défaut, un type inconnu, la structure hors d'un VI générique, un tunnel de sortie que le cadre choisi ne câble pas aussi.
- **Dans l'éditeur** (0.57) : « Spécialisation », parmi les structures, avec #ifdef et #if, et dans « Placer dans » ; posée, elle a un cadre pour les entiers et un cadre par défaut. Ses propriétés cochent les sortes de type du cadre affiché, saisissent ses types précis, en font le cadre par défaut, le font essayer plus tôt ou plus tard, et disent le cadre que garde chaque appel. Un double-clic sur la légende saisit les types d'un coup : « entier, flottant, défaut ». La pastille de la légende donne les types des appels qui gardent le cadre affiché ; un cadre qu'aucun appel ne garde n'est pas compilé, et se montre hachuré. Son bord est en tirets et points, cousin de la désactivation.
- **Le C++** (0.57) : une spécialisation par type, `template <> void vi_Formater<int32_t>(…)`, qui ne contient que le cadre que garde ce type, repéré par un commentaire, `// Structure de spécialisation [sp] : cadre « entier »` ; un seul modèle si tous les types gardent le même cadre. Le choix se fait à la compilation : le programme ne teste rien pendant l'exécution.
- **Le format 40** (0.57) : un VI qui a une structure de spécialisation s'écrit au format 40 ; les autres gardent le leur. Les trente-quatre exemples de la 0.56 génèrent le même C++, au numéro de version près.
- **Un exemple, `DemoSpecialisation`** (0.57) : « Formater » met une mesure en une ligne de texte selon son type : un entier en hexadécimal, un flottant avec trois décimales, un booléen OK ou KO, une chaîne entre guillemets, et un tableau par le cadre par défaut.
- **Par rapport au plan annoncé** (0.57) : tout y est ; en plus, un cadre ajouté prend la première sorte de type qu'aucun autre n'accepte, et un cadre qu'aucun appel ne garde se montre hachuré.
- **Une correction** (0.57) : après « Créer un sous-VI à partir de la sélection », le message qui dit que l'ordre d'exécution a changé pouvait manquer quand la vérification du projet était lente, l'éditeur lisant alors l'analyse d'avant ; il lit désormais celle de l'état qu'il vient de créer.
- **Pas encore** (0.57) : plusieurs types (T et U) ; la structure hors d'un VI générique. Rien n'a été exécuté sous Windows : le C++ généré est compilé ici par g++ et clang++, sans avertissement. Voir « Limites ».

- **Les dictionnaires.** (0.56) Comme vous l'avez demandé le 22 décembre à 11 h 01 : un type de fil, « dictionnaire », des valeurs rangées sous des clés, une chaîne ou un entier, toutes les valeurs d'un même type (un nombre, un booléen, une chaîne, un tableau, un cluster, une énumération, une image, un son…), comme un `std::map` en C++ ou une map de LabVIEW. Chaque clé y est une fois, ses entrées se rangent par clé ; il se copie et se compare comme une valeur. Voir « Dictionnaires ».
- **Une famille à elle, « Dictionnaire »** (0.56), après Tableau, en trois groupes : « Créer » (« Construire un dictionnaire », d'un tableau de clés et d'un tableau de valeurs, et « Constante dictionnaire ») ; « Lire » (« Chercher dans le dictionnaire », avec « trouvée ? » et une valeur par défaut, « Contient la clé ? », « Taille du dictionnaire », « Clés et valeurs », deux tableaux pour une boucle For) ; « Modifier » (« Insérer », avec « remplacée ? », « Retirer », qui rend la valeur retirée, « Fusionner »).
- **La clé et les valeurs se déduisent** (0.56) de ce qu'on câble : un dictionnaire câblé les fixe, et une clé ou une valeur d'un autre type s'y convertit, avec le point des conversions ; sans dictionnaire, la clé et la valeur reçues font le sien, et « Insérer » sans dictionnaire en crée un. Une clé flottante, deux dictionnaires de types différents à fusionner sont refusés, et l'erreur dit quoi faire.
- **La constante dictionnaire** (0.56) : ses entrées, une par ligne, « U_alim = 5 », saisies d'un double-clic ou dans sa fiche, où se choisissent sa clé et ses valeurs (des nombres, des booléens, des chaînes). Le nœud les montre dans l'ordre du dictionnaire, celui où le programme les range.
- **Partout où va une valeur** (0.56) : le type « Dictionnaire » d'une variable, d'une entrée ou d'une sortie de VI, d'une globale ou d'une constante du projet, d'un champ de cluster, d'un attribut de classe, d'une broche de nœud de code, avec sa clé, le type de ses valeurs et leur forme ; sur un registre à décalage, comme T d'un VI générique, et dans les blocs JSON, qui l'écrivent et le relisent comme un objet.
- **Ce qui ne se fait pas** (0.56), et que la vérification dit : un tableau, une file d'attente de dictionnaires, un dictionnaire de dictionnaires ; un cluster qui contient un dictionnaire, lui, va partout.
- **Le C++** (0.56) : un `std::map<std::string, double>`, et les fonctions des blocs (`flrt::dict_get`, `flrt::dict_with`…) dans `fl_runtime.h`, qui ne les inclut, avec `<map>`, que pour un projet qui a des dictionnaires (`FLRT_DICT`, comme `FLRT_COMPLEX`) ; « Afficher » écrit `{"I_repos": 0.18, "U_alim": 5}`. Une variable ou une broche de nœud de code qui est un dictionnaire fait un VI au format 39, un champ un `types.json` au format 6. Les trente-trois exemples de la 0.55 génèrent le même C++, au numéro de version près ; seuls `fl_runtime.h` et `fl_json.h` changent, de ce que `FLRT_DICT` seul compile.
- **Un exemple, `DemoDictionnaire`** (0.56) : des mesures corrigées par le gain de leur voie, le message d'un code d'erreur, les mots d'un texte comptés par un sous-VI sur un registre à décalage, des réglages fusionnés, changés, réduits et écrits en JSON.
- **Par rapport au plan annoncé** (0.56) : tout y est ; en plus, « Retirer du dictionnaire » rend la valeur retirée, et les entrées d'une variable ou d'une globale de dictionnaire se saisissent comme celles d'une constante.
- **Pas encore** (0.56) : une clé flottante ou d'énumération ; un tableau, une file d'attente de dictionnaires, un dictionnaire de dictionnaires ; les entrées initiales d'un dictionnaire de clusters, de tableaux ou de complexes, qui part vide. Rien de cela n'a été exécuté sous Windows : le C++ généré est compilé ici par g++ et clang++, sans avertissement. Voir « Limites ».

- **Le VI générique.** (0.55) Comme vous l'avez validé le 21 décembre à 20 h 47 : une entrée, une sortie, une entrée et sortie d'un VI peut être « Nombre générique (T) » ou « Valeur générique (T) », en valeur simple ou en tableau. Le VI, dessiné une fois, sert pour plusieurs types, comme un VI malléable de LabVIEW ; chaque appel déduit T de ce qu'il câble, par la règle des blocs de base. Voir « VI génériques ».
- **Vérifié pour chaque type employé** (0.55) : une faute du diagramme avec un type est signalée sur l'appel et dans le VI, avec le type et l'appel en cause. Dans le diagramme du VI, ce qui dépend de T reste générique, en gris. La fiche d'un appel dit son type T ; celle du VI, son modèle de fonction et ses instances.
- **Un modèle de fonction C++** (0.55) : `template <typename T> void vi_Borner(const T& x, …)`, que chaque appel nomme avec son type, `vi_Borner<double>(…)`. Quand le corps est le même pour tous les types, il n'y a qu'un modèle, défini dans le `.cpp`, suivi d'une instanciation par type ; quand le C++ change d'un type à l'autre (une conversion, un littéral), une spécialisation par type. Chaque instance est le code que la vérification a vu.
- **Depuis un nœud de code** (0.55), un VI du projet s'appelle par le nom de sa fonction, générique ou non, et la complétion le propose ; écrire `vi_Borner<float>(…)` ajoute l'instance `float`, vérifiée comme un appel dessiné.
- **« Lieu de l'appel » et « Texte de l'argument »** (0.55), dans la famille Variables : le premier donne le VI et le bloc appelants, le fichier et la ligne du C++ de l'appel ; le second ce que l'appel câble sur une entrée, en mots (« constante 2.5 », « variable « tension » »). Le générateur les passe en arguments cachés, pour tout VI.
- **Le format 38** (0.55) : un VI générique, ou qui a l'un des deux nœuds, s'écrit au format 38 ; les autres gardent le leur. Les trente-deux exemples de la 0.54 génèrent le même C++, au numéro de version près ; seul `fl_runtime.h` change : il gagne le lieu d'un appel et les fonctions qui le mettent en mots.
- **Un exemple, `DemoGenerique`** (0.55) : « Borner » pour des flottants, des entiers et, depuis un nœud de code, des flottants simples, un seul modèle ; « Verifier », qui l'appelle, écrit hors des limites ce qui a été câblé et d'où vient l'appel ; « Inverser l'ordre » retourne un tableau de chaînes.
- **Par rapport au plan annoncé** (0.55) : tout y est, avec en plus le tableau de nombres génériques ; les deux types s'appellent « Nombre générique (T) » et « Valeur générique (T) ».
- **Pas encore** (0.55) : plusieurs types dans un même VI (T et U) ; la structure de spécialisation, un cadre par type ; un T qui serait une référence ou un objet. Rien de cela n'a été exécuté sous Windows : le C++ généré est compilé ici par g++ et clang++, sans avertissement. Voir « Limites ».

- **La famille « Bluetooth ».** (0.54) Comme vous l'avez validé le 21 décembre à 12 h 36 : les appareils Bluetooth que voit le PC, classiques et BLE, leur RSSI, et les annonces des balises, par le programme lui-même, sans rien à installer. Une famille à elle dans le menu de pose, après Wi-Fi, en deux groupes : « Appareils » et « Annonces BLE ». Pas de nouveau type de fil : des chaînes, des nombres, des tableaux. Voir « Bluetooth ».
- **Les appareils** (0.54), sous Windows par l'API Bluetooth (les appareils classiques) et WinRT (le BLE), sous Linux par BlueZ, le service Bluetooth, à travers le bus système D-Bus, dont le protocole est écrit dans le programme (ni libdbus, ni bluetoothctl) : « Lister les adaptateurs Bluetooth » ; « Chercher les appareils Bluetooth » pendant une durée, du plus fort au plus faible, avec leur nom, leur adresse, leur RSSI en dBm, leur type (classique, BLE, les deux) et leur catégorie (téléphone, ordinateur portable, casque, montre, clavier…, d'après leur classe ou leur apparence) ; « Mesurer le RSSI d'un appareil », désigné par son adresse ou par son nom : chaque mesure de la durée, son instant, et leur médiane.
- **Les annonces BLE** (0.54) : « Écouter les annonces BLE », une par élément, avec l'adresse et le nom de l'appareil, le RSSI, la puissance d'émission, les données du fabricant et de service en hexadécimal, et les UUID des services annoncés ; « Lire un iBeacon » en tire l'UUID, le major, le minor et la puissance mesurée à 1 m d'une balise.
- **Les calculs du RSSI** (0.54) sont ceux de la famille Wi-Fi, tels quels : « Lisser le RSSI », « Distance d'après le RSSI », où la puissance à 1 m d'un iBeacon sert de RSSI à 1 m, « Calibrer le modèle », « Position par trilatération ».
- **Ce que le système fait** (0.54) : sous Windows, le RSSI ne se mesure que pour un appareil BLE (Windows ne le donne pas pour un appareil classique, et le bloc le dit) ; sous Linux, BlueZ ne signale un RSSI que s'il change, et les données d'une annonce à chaque fois. Un téléphone change régulièrement d'adresse BLE : son nom le désigne mieux.
- **Des messages abîmés au hasard** (0.54) : les messages D-Bus que le programme lit, valides puis abîmés de toutes les façons, dans les deux boutismes, et les annonces BLE et les données d'iBeacon, 2,4 millions de chaque, se lisent sous ASan et UBSan sans rien lire hors de leurs tampons : refusés en disant pourquoi, ou relus, et alors réécrits à l'identique.
- **L'erreur −19** (0.54) : aucun adaptateur, un adaptateur éteint ou bloqué (le mode avion), pas de bus système D-Bus ou pas de BlueZ, BlueZ ou Windows qui refuse la recherche ou l'écoute, une durée hors de 0 à 3600 s, un appareil à mesurer non désigné, des données qui ne sont pas de l'hexadécimal. Une gestion d'erreur l'attrape.
- **Le C++** (0.54) : `fl_bluetooth.h`, `bluetooth_calc.cpp` (les adresses, les annonces, l'iBeacon, les catégories et le protocole D-Bus, en C++17) et `bluetooth_transport.cpp` (le système) rejoignent le code généré d'un projet qui s'en sert. L'API Bluetooth et WinRT (`BluetoothApis.dll`, `combase.dll`) sont cherchées à la demande, dans le dossier du système : rien de plus à lier, sous Windows comme sous Linux. Aucun format ne change : les trente et un exemples de la 0.53 génèrent le même C++, au numéro de version près.
- **Un exemple, `DemoBluetooth`** (0.54) : une balise iBeacon lue dans les données d'une de ses annonces ; la médiane de mesures enregistrées de son RSSI, dont une aberrante, sa distance par le modèle de la famille Wi-Fi et sa proximité ; puis, s'il y a du Bluetooth, les adaptateurs, les appareils vus et le plus fort, deux secondes d'annonces BLE et les iBeacon parmi elles. Sans Bluetooth, la gestion d'erreur le dit, et le reste a marché.
- **Par rapport au programme annoncé** (0.54) : tout y est ; en plus, la médiane des mesures et « trouvé ? », le type de recherche (tous, classiques, BLE) et l'écoute d'un seul appareil.
- **Pas encore** (0.54) : se connecter à un appareil, lire ou écrire ses caractéristiques (GATT) ; l'appairage ; faire du PC une balise qui annonce. **Rien n'a été exécuté avec un vrai adaptateur Bluetooth, ni sous Windows** : la branche Linux l'est ici contre un faux BlueZ, sur un vrai bus D-Bus, la branche Windows contre une fausse API Bluetooth et un faux WinRT ; votre essai de `DemoBluetooth`, avec un adaptateur, dira le reste. Voir « Limites ».

- **La famille « Wi-Fi ».** (0.53) Comme vous l'avez validé le 20 décembre à 23 h 17 : les réseaux que voit le PC, et les calculs qu'on fait de leur RSSI, par le programme lui-même, sans rien à installer. Une famille à elle dans le menu de pose, après Son, en trois groupes : « Réseaux », « Puissance et lissage », « Distance et position ». Pas de nouveau type de fil : des chaînes, des nombres, des tableaux. Voir « Wi-Fi ».
- **Les réseaux** (0.53), sous Windows par Native Wifi, sous Linux par nl80211 (l'interface du noyau, par une socket netlink, sans libnl ni iw) : « Lister les interfaces Wi-Fi » ; « Lister les réseaux Wi-Fi », du plus fort au plus faible, avec leur nom, leur BSSID, leur RSSI en dBm, leur canal, leur bande (2,4, 5, 6 GHz), leur sécurité (de « ouvert » à « WPA3-Entreprise 192 bits ») et l'âge de chaque mesure, après un nouveau balayage attendu jusqu'à sa fin, ou tels que le système les a vus en dernier ; « Réseau Wi-Fi connecté », avec son signal et son débit ; « Mesurer le RSSI » d'un point d'accès désigné par son BSSID, ou d'un réseau par son nom.
- **Les calculs du RSSI** (0.53) : « dBm en mW » et « mW en dBm » ; « Lisser le RSSI » (moyenne glissante, médiane glissante qui ignore une mesure aberrante, moyenne exponentielle), sur un tableau de mesures, ou pas à pas dans une boucle ; « Distance d'après le RSSI » et « RSSI attendu à une distance », par le modèle log-distance ; « Calibrer le modèle », qui en tire le RSSI à 1 m et l'exposant d'après vos mesures à des distances connues ; « Position par trilatération », d'après les distances de trois points d'accès ou plus. Les conversions et le modèle valent aussi, élément par élément, sur des tableaux.
- **Ce que le système demande** (0.53) : sous Windows 11 (24H2), lister les réseaux et lire la connexion demandent l'accès à la localisation (Paramètres > Confidentialité et sécurité > Localisation), et le bloc le dit ; sous Linux, un nouveau balayage demande les droits d'administrateur, sans quoi le bloc rend les réseaux que le système a vus récemment, dont l'âge dit de quand date la mesure.
- **Des trames abîmées au hasard** (0.53) : les éléments d'information des trames, qui viennent des ondes et de n'importe quel point d'accès, et les messages du noyau, 4,8 millions de toutes les sortes, se lisent sous ASan et UBSan sans rien lire hors de leurs tampons ; les listes de réseaux que rend Windows aussi.
- **L'erreur −18** (0.53) : aucune interface Wi-Fi, une interface éteinte ou sa radio coupée, le service WLAN arrêté, Windows qui refuse l'accès (la localisation), un réglage hors de ses bornes (une fenêtre, un exposant, une distance), trop peu de points d'accès, ou des points alignés. Une gestion d'erreur l'attrape.
- **Le C++** (0.53) : `fl_wifi.h`, `wifi_calc.cpp` (les trames et les calculs, en C++17) et `wifi_transport.cpp` (le système) rejoignent le code généré d'un projet qui s'en sert. Native Wifi (`wlanapi.dll`) est cherché à la demande : rien de plus à lier, sous Windows comme sous Linux. Aucun format ne change : les trente exemples de la 0.52 génèrent le même C++, au numéro de version près.
- **Un exemple, `DemoWifi`** (0.53) : le modèle de propagation calibré sur des mesures enregistrées ; une série de mesures lissée, dont une aberrante, par la médiane, puis pas à pas dans une boucle ; la distance de trois points d'accès et la position par trilatération ; puis, s'il y a du Wi-Fi, les interfaces, le réseau le plus fort et le réseau connecté. Sans Wi-Fi, la gestion d'erreur le dit, et le reste a marché.
- **Par rapport au programme annoncé** (0.53) : tout y est ; en plus, l'âge de chaque mesure, « Mesurer le RSSI » d'un réseau désigné, le calibrage du modèle et le RSSI attendu à une distance.
- **Pas encore** (0.53) : se connecter à un réseau ou s'en déconnecter ; le Wi-Fi à 60 GHz et le 802.11ah ne sont que nommés ; la position en trois dimensions ; un balayage en continu, derrière le programme. **Rien n'a été exécuté avec une vraie carte Wi-Fi, ni sous Windows** : la branche Windows l'est ici contre un faux Native Wifi, la branche Linux contre un faux noyau ; votre essai de `DemoWifi`, avec une carte Wi-Fi, dira le reste. Voir « Limites ».

- **La famille « Son ».** (0.52) Comme vous l'avez validé le 20 décembre à 16 h 25 : des sons lus, écrits, enregistrés, joués et transformés par le programme lui-même, sans rien à installer. Une famille à elle dans le menu de pose, après Vidéo, en quatre groupes : « Fichier », « Micro et haut-parleur », « Créer et mesurer », « Transformer ». Voir « Son ».
- **Un nouveau type de fil, « son »** (0.52) : des échantillons, sur une ou plusieurs voies, à une fréquence d'échantillonnage. Une valeur, comme l'image : il se copie (sans recopier ses échantillons, que rien ne change en place), se compare, se range dans une variable, une file d'attente, le champ d'un cluster ou l'attribut d'une classe, passe par une borne à un sous-VI. Un son jamais produit est « son vide ».
- **Le WAV** (0.52) : « Lire un son » lit le PCM de 8, 16, 24 et 32 bits et les flottants de 32 et 64 bits, de 1 à 32 voies, à en-tête simple ou étendu (WAVE_FORMAT_EXTENSIBLE), le RF64, et le WAV d'une écriture interrompue ; « Écrire un son » écrit du PCM 16 ou 24 bits, ou des flottants de 32 bits sans perte ; au-delà de deux voies, l'en-tête étendu, les voies placées comme celles d'un 5.1 ou d'un 7.1. Ses WAV sont relus par scipy, le module `wave` de Python et FFmpeg ; ceux de FFmpeg et de scipy, par le programme, à l'identique.
- **Le micro et le haut-parleur** (0.52), sous Windows par WASAPI, sous Linux par ALSA : « Lister les périphériques audio » ; « Enregistrer un son », pendant une durée, à la fréquence et aux voies voulues, quoi que le micro envoie ; « Jouer un son », en attendant la fin, ou tout de suite, le son continuant derrière pendant que le programme avance ; « Arrêter le son ». Une entrée ou une sortie se désigne vide (celle du système), par son numéro, ou par une partie de son nom.
- **Créer, mesurer, transformer** (0.52) : « Générer un son » (sinus, carré, triangle, dents de scie, bruit blanc, silence) ; « Niveau du son » (la valeur efficace et la crête, en valeur et en dBFS) ; « Propriétés du son » ; « Extraire une partie » ; « Mettre bout à bout », où un son vide laisse l'autre, pour qu'un registre à décalage amasse les sons d'une boucle ; « Changer le volume », en décibels ; « Rééchantillonner », par un filtre de qualité (à −100 dB près), et changer les voies ; « Réunir en stéréo ».
- **Les tableaux** (0.52) : une voie du son en tableau de flottants, ou la moyenne de ses voies, et un tableau en son : de quoi passer par la famille Signal, « Fréquence dominante », le spectre, les filtres.
- **Des WAV abîmés au hasard** (0.52), 800 000 de toutes les sortes, se lisent sous ASan et UBSan sans rien lire ni écrire hors de leurs tampons : chacun se lit (et se réécrit à l'identique), ou se refuse en disant ce qui ne va pas.
- **L'erreur −17** (0.52) : un WAV abîmé ou compressé, un réglage hors de ses bornes, aucun micro ou aucune sortie, un périphérique pris par un autre programme ou débranché, Windows qui refuse le micro (Paramètres > Confidentialité > Microphone), un utilisateur de Linux hors du groupe « audio ». Le fichier lui-même (introuvable, dossier absent) lève l'erreur −3. Une gestion d'erreur l'attrape.
- **Le C++** (0.52) : `fl_sound.h`, `sound_codecs.cpp` (le WAV et les traitements, en C++17 sans dépendance) et `sound_transport.cpp` (le micro et la sortie) rejoignent le code généré d'un projet qui s'en sert ; un son y est un `flrt::Sound`. WASAPI passe par COM, chargé à la demande, et ALSA (`libasound.so.2`) de même : rien de plus à lier.
- **Deux formats de plus.** (0.52) Une variable de son (ou d'une file de sons), ou la broche d'un nœud de code qui en est un, fait un VI au format 37 ; les blocs de la famille seuls ne changent pas le format. Un champ ou un attribut de son fait un fichier des types au format 5. Le C++ des projets sans son ne change pas : les vingt-neuf exemples de la 0.51 génèrent le même, au numéro de version près.
- **Un exemple, `DemoSon`** (0.52) : un la de 440 Hz généré, écrit en WAV dans `sorties/la440.wav` et relu à l'identique ; son niveau, et sa fréquence, mesurée par la famille Signal ; une mélodie de deux notes en stéréo, écrite dans `sorties/melodie.wav` ; puis, s'il y a une carte son, la mélodie jouée et le micro enregistré dans `sorties/micro.wav`. Sans carte son, la gestion d'erreur le dit, et le reste a marché.
- **Par rapport au programme annoncé** (0.52) : tout y est ; en plus, le RF64, et « vide ? » dans « Propriétés du son ».
- **Pas encore** (0.52) : le MP3 et les autres formats compressés ; un enregistrement en continu, sans trou entre ses morceaux ; plusieurs sons joués en même temps (un son joué remplace le précédent) ; le volume du système. **Rien n'a été exécuté avec une vraie carte son, ni sous Windows** : la branche Windows l'est ici contre un faux WASAPI, la branche Linux contre un faux ALSA et le périphérique « null » du vrai ; votre essai de `DemoSon`, avec un haut-parleur et un micro, dira le reste. Voir « Limites ».

- **La famille « Vidéo ».** (0.51) Comme vous l'avez validé le 20 décembre à 3 h 42 : une caméra lue image par image, des vidéos écrites et relues, par le programme lui-même, sans rien à installer. Une famille à elle dans le menu de pose, après Image, en deux groupes : « Caméra », « Fichier vidéo ». Voir « Caméra et vidéo ».
- **Deux nouveaux types de fil, « caméra » et « vidéo »** (0.51), des références, comme une liaison : leurs copies désignent la même caméra, la même vidéo. Elles se rangent dans une variable et passent par une borne à un sous-VI ; jamais ouvertes, elles sont « caméra fermée » et « vidéo fermée ».
- **La caméra** (0.51), sous Windows par Media Foundation, sous Linux par V4L2 : « Lister les caméras », leurs noms et ce qui les désigne ; « Ouvrir une caméra », la première, un numéro ou une partie de son nom, à la taille et à la cadence demandées, ou aux plus grandes qu'elle offre ; « Lire l'image de la caméra », qui attend une image plus récente que la dernière lue : une boucle plus lente que la caméra prend toujours la plus récente, et dit combien d'images sont passées entre-temps ; « Propriétés de la caméra » ; « Fermer la caméra ». Les webcams USB (UVC), en MJPEG, YUY2, NV12 ou RVB.
- **La vidéo** (0.51) : « Créer une vidéo » et « Ajouter une image » écrivent un AVI en MJPEG, que lisent Windows, VLC, FFmpeg et OpenCV, à la cadence et à la qualité données (29,97 et 59,94 comprises, celles de la télévision), sans limite de taille : au-delà d'un gigaoctet, l'extension OpenDML. « Ouvrir une vidéo » et « Lire une image de la vidéo » la relisent, image par image ou au rang voulu ; « Propriétés de la vidéo » dit sa taille, sa cadence, ses images, sa durée et son codec ; « Fermer la vidéo » rend son chemin, pour la rouvrir une fois écrite. Sous Windows, un MP4, un MOV ou un WMV se lit aussi, par Media Foundation.
- **Une écriture interrompue** (0.51 ; le programme arrêté en route) laisse une vidéo lisible jusqu'à ses dernières images : l'en-tête dit la piste dès la première.
- **Des AVI abîmés au hasard** (0.51), 800 000 de toutes les sortes, se lisent sous ASan et UBSan sans rien lire ni écrire hors de leurs tampons : chacun se lit, ou se refuse en disant ce qui ne va pas. Ce passage a fait corriger trois défauts avant la livraison : une hauteur de −2³¹ dans l'en-tête, une image de 903 octets qui annonçait 64 861 × 2 472 pixels et se décodait en huit secondes, une vidéo qui ne disait pas sa cadence (25 images par seconde désormais, comme chez FFmpeg).
- **L'erreur −16** (0.51) : aucune caméra, une caméra prise par un autre programme ou débranchée, Windows qui en refuse l'accès (Paramètres > Confidentialité > Caméra), une vidéo abîmée ou d'un format que ce système ne lit pas, une image d'une autre taille que les précédentes. Le fichier lui-même (introuvable, dossier absent) lève l'erreur −3. Une gestion d'erreur l'attrape.
- **Le C++** (0.51) : `fl_video.h`, `video_transport.cpp` (la caméra, et Media Foundation pour les vidéos qu'il lit) et `video_avi.cpp` (l'AVI) rejoignent le code généré d'un projet qui s'en sert, avec les codecs de l'image ; une caméra y est un `flrt::Camera`, une vidéo un `flrt::Video`. Media Foundation est cherché à la demande : rien de plus à lier.
- **Un format de plus.** (0.51) Une variable de caméra ou de vidéo, ou la broche d'un nœud de code qui en est une, fait un VI au format 36 ; les blocs de la famille seuls ne changent pas le format. Le C++ des projets sans la famille ne change pas.
- **Un exemple, `DemoVideo`** (0.51) : le sous-VI « Image » dessine l'image k d'un petit film, un carré qui traverse une mire ; « Main » en écrit 50 dans `sorties/film.avi`, rouvre le film, mesure ce qui bouge d'une image à l'autre par « Comparer deux images », écrit l'image du milieu en PNG ; puis, s'il y a une caméra, en filme deux secondes dans `sorties/camera.avi`. Sans caméra, la gestion d'erreur le dit, et le reste a marché.
- **En passant** (0.51) : « Lire une image » lit aussi les JPEG des caméras MJPEG, qui omettent leurs tables de Huffman (celles de la norme sont alors sous-entendues). Un JPEG dont l'en-tête annonce plus de pixels que ses données n'en peuvent couvrir (un en-tête abîmé) est refusé d'emblée, plutôt que décodé de longues secondes en gris.
- **Par rapport au programme annoncé** (0.51) : tout y est ; en plus, le chemin rendu par « Fermer la vidéo », et une vidéo interrompue qui reste lisible.
- **Pas encore** (0.51) : le son (fait en 0.52) ; écrire un MP4 (H.264) ; régler l'exposition, la mise au point ou la balance des blancs d'une caméra ; plusieurs caméras synchronisées. **Rien n'a été exécuté avec une vraie caméra** : la branche Windows l'est ici contre un faux Media Foundation, la branche Linux contre de fausses caméras V4L2, et votre essai de `DemoVideo` avec une webcam dira le reste. Voir « Limites ».

- **La famille « Image ».** (0.50) Comme vous l'avez validé le 19 décembre à 21 h 58 : des images lues, traitées, écrites et capturées par le programme lui-même, sans rien à installer. Une famille à elle dans le menu de pose, après les Fichiers, en cinq groupes : « Fichiers et capture », « Créer et mesurer », « Transformer », « Retoucher », « Tableaux ». Voir « Image ».
- **Un nouveau type de fil, « image »** (0.50) : des pixels rouge, vert, bleu et transparence, 8 bits chacun. Une valeur, comme un tableau : elle se copie (sans recopier ses pixels tant qu'aucune copie ne change), se compare, se range dans une variable, une file d'attente, le champ d'un cluster ou l'attribut d'une classe, passe par une borne à un sous-VI. Une image jamais produite est « image vide ».
- **Les fichiers** (0.50) : « Lire une image » reconnaît le PNG, le BMP et le JPEG à leur contenu, quelle que soit l'extension ; « Écrire une image » choisit le format par l'extension, avec la qualité d'un JPEG. Tout le PNG (palettes, gris, 16 bits, transparence, entrelacé), le BMP de 1 à 32 bits, compressé ou non, le JPEG classique et progressif, une photo prise de côté redressée selon son orientation EXIF.
- **La capture** (0.50), sous Windows : l'écran principal ou le bureau entier, une zone de l'écran, une fenêtre trouvée par la famille Système, même cachée derrière d'autres ; en vrais pixels, quelle que soit l'échelle réglée dans Windows.
- **Les traitements** (0.50) : nouvelle image, taille, recadrer, redimensionner (lissé ou au plus proche ; une taille à 0 garde les proportions), pivoter d'un quart de tour, retourner, coller une image dans une autre selon sa transparence, niveaux de gris, seuil (choisi d'après l'image s'il le faut), luminosité et contraste, flou gaussien, contours, négatif, histogramme, comparer deux images (écart moyen, plus grand écart, pixels qui diffèrent, image des écarts), lire et écrire un pixel ; et, pour marquer une zone, dessiner un rectangle ou une ligne.
- **Les couleurs** (0.50) : un entier U32, 0xAARRGGBB, qu'une constante montre en hexadécimal ; « Couleur (RVBA) » la compose, « Composantes d'une couleur » la décompose.
- **Les tableaux** (0.50) : l'image en tableau à deux dimensions de gris (U8) ou de couleurs (U32), une ligne par ligne de l'image, et retour : les pixels se calculent avec les blocs de tableaux, d'analyse ou d'algèbre.
- **« Montrer l'image »** (0.50) l'ouvre dans la visionneuse de Windows (Photos), sans attendre qu'on la ferme.
- **L'erreur −15** (0.50) : une image vide, un format inconnu ou un fichier abîmé, une taille impossible, une zone ou un pixel hors de l'image, la capture hors de Windows. Le fichier lui-même (introuvable, accès refusé) lève l'erreur −3, comme les autres blocs de fichiers. Une gestion d'erreur l'attrape.
- **Le C++** (0.50) : `fl_image.h`, `image_codecs.cpp` (les formats et les traitements, en C++17 sans dépendance) et `image_transport.cpp` (la capture et la visionneuse) rejoignent le code généré d'un projet qui s'en sert, et gdi32, user32 et shell32 ses bibliothèques, sous Windows ; une image y est un `flrt::Image`.
- **Deux formats de plus.** (0.50) Une variable d'image (ou d'une file d'images), ou la broche d'un nœud de code qui en est une, fait un VI au format 35 ; les blocs de la famille seuls ne changent pas le format. Un champ ou un attribut d'image fait un fichier des types au format 4. Le C++ des projets sans image ne change pas.
- **Un exemple, `DemoImage`** (0.50) : le sous-VI « Mire » dessine une mire (des bandes de couleur et une échelle de gris, par une boucle dont le registre porte l'image, un cadre et ses diagonales) ; « Main » l'écrit en PNG, en BMP et en JPEG dans le dossier « sorties » du projet, la relit et la compare ; en tire les contours, et une composition où une miniature est collée dans un coin ; sous Windows, capture l'écran.
- **Par rapport au programme annoncé** (0.50) : tout y est ; en plus, « Négatif », « Dessiner un rectangle », « Dessiner une ligne », « Couleur (RVBA) » et « Composantes d'une couleur », et l'image dans un cluster ou un attribut de classe.
- **Deux défauts de l'éditeur corrigés** (0.50), trouvés en refaisant les captures de ce README : un double clic sur un VI de l'arborescence l'ouvrait dans deux onglets, deux copies du même VI dont l'une, enregistrée, effaçait les modifications de l'autre ; et un VI lent à venir (un gros VI, un dossier sur OneDrive) prenait, en arrivant, la place de la page affichée entre-temps. Un VI ne s'ouvre plus qu'une fois, et le dernier onglet demandé l'emporte.
- **Pas encore** (0.50) : la caméra, la vidéo et le son (les versions suivantes) ; le GIF, le TIFF et le WebP ; du texte écrit sur une image ; les tableaux d'images. **Rien n'a été exécuté sous Windows** : la capture et la visionneuse le sont ici contre un faux Windows, et votre essai de `DemoImage` dira le reste. Voir « Limites ».

- **Les bibliothèques (DLL).** (0.49) Comme vous l'avez validé le 19 décembre à 11 h 11 : un programme appelle les fonctions d'une DLL comme des blocs, celle d'un pilote d'instrument, d'un fournisseur ou de votre équipe. Elle se déclare dans le projet, par le menu « ⋯ » de celui-ci, « Ajouter une bibliothèque (DLL)… », avec son en-tête `.h`. Voir « Bibliothèques (DLL) ».
- **Sa page** (0.49) : le fichier de la DLL sous Windows (« ftd2xx.dll ») et sous Linux, la convention d'appel par défaut, le codage des chaînes `char*`, les macros à définir avant de lire l'en-tête ; puis l'en-tête, collé ou importé tel quel ; puis ses fonctions, une case chacune. Chaque modification s'enregistre aussitôt dans le dossier `dll/` du projet : `<nom>.json`, la définition, et `<nom>.h`, l'en-tête.
- **L'en-tête d'un fournisseur se lit tel quel** (0.49) : `typedef`, `struct`, `enum`, `#define`, `#if`, `#ifdef` et `#else`, `#include` d'un autre en-tête du dossier `dll/`, `#pragma pack`, `extern "C"`, `WINAPI`, `__stdcall`, `__declspec(dllimport)`, les annotations `_In_` et `_Out_writes_(n)` de Windows, les types de `windows.h` (`DWORD`, `HANDLE`, `LPCSTR`…) et de `stdint.h`. Ce que la lecture ne comprend pas se dit sous l'en-tête, ligne par ligne, et le reste se lit quand même. Essayé sur des extraits des en-têtes de FTDI (D2XX), de PEAK (PCAN-Basic) et de NI-DAQmx.
- **Une case par fonction** (0.49) : cochée, la fonction devient un bloc de la famille « Bibliothèques », rangé sous le nom de sa bibliothèque dans le menu de pose et dans l'arbre du projet, d'où il se glisse sur un diagramme. Une entrée par paramètre que la fonction lit, une sortie par paramètre qu'elle écrit, et son « résultat ». Le commentaire de l'en-tête devient sa description.
- **Les types du C deviennent des fils** (0.49) : les entiers et les flottants de la 0.39, de même taille ; `BOOL`, `BOOLEAN` et `bool`, un booléen ; `char*` et `wchar_t*`, une chaîne ; un `double*` qu'elle lit ou remplit, un tableau ; `void*`, un `HANDLE`, un pointeur de fonction, une adresse, sur un fil U64, comme dans LabVIEW.
- **Une `struct` devient un cluster, une `enum` une énumération** (0.49), créés d'office d'après l'en-tête, dans la disposition en mémoire de la DLL (`#pragma pack` compris) ; un `char nom[16]` y est une chaîne, un `unsigned char data[4]` un tableau. Ils se lisent sur la page des types, sans s'y modifier : ils suivent l'en-tête.
- **Ce que la déclaration ne dit pas, les réglages le disent** (0.49) : un pointeur porte une valeur, un tableau ou une adresse, en entrée, en sortie ou les deux ; un tampon de sortie a une taille fixe, celle que donne un autre paramètre, ou la longueur d'une entrée ; un entier se calcule seul, la longueur d'un tableau d'entrée ou la taille d'un tampon ; une chaîne a son codage, UTF-8 ou ANSI. Les choix d'office suivent les annotations de Windows et les noms des paramètres : `bufferSize` est la taille de `buffer`, `count` qui suit un tableau en est la longueur.
- **Le résultat se contrôle** (0.49) : non nul, négatif, nul, ou une adresse nulle, au choix, lèvent une erreur, qui porte le résultat, ou le code d'erreur du système (`GetLastError`, `errno`) avec son texte.
- **Charger, décharger.** (0.49) La bibliothèque se charge au premier appel de l'une de ses fonctions : à côté du programme d'abord, puis là où le système cherche. Trois blocs de plus par bibliothèque : « Charger », depuis un chemin choisi pendant l'exécution s'il le faut, qui rend le chemin de la DLL chargée ; « Décharger » ; « chargée ? ». La DLL rangée dans le dossier `dll/` du projet est copiée à côté du programme à chaque compilation.
- **L'erreur −14** (0.49) : une DLL introuvable (le message dit où elle a été cherchée), d'une autre architecture que le programme (une DLL 32 bits dans un programme 64 bits, une DLL x64 dans un programme ARM64), dont une dépendance manque, ou sans la fonction ; une taille de tampon impossible. Une gestion d'erreur l'attrape.
- **Le C++** (0.49) : un en-tête par bibliothèque, `fl_dll_<nom>.h`, ses `struct` dans la disposition de la DLL et une fonction par fonction cochée, qui convertit, appelle, et rend les sorties ; `fl_dll.h` et `dll_transport.cpp` (LoadLibraryW et GetProcAddress sous Windows, dlopen ailleurs) rejoignent le code généré. Le `CMakeLists.txt` généré copie aussi la DLL.
- **Pas de format de plus.** (0.49) Les blocs d'une bibliothèque ne changent pas le format d'un VI ; le dossier `dll/` est nouveau, et une version antérieure l'ignore (les blocs de ses fonctions y seraient inconnus). Le C++ des projets sans bibliothèque ne change pas.
- **Un exemple, `DemoDll`** (0.49) : la bibliothèque C du système, `msvcrt.dll` sous Windows, `libc.so.6` et `libm.so.6` sous Linux, rien à installer. `strlen`, `div` et son `div_t` devenu un cluster, `strncpy` et son tampon de sortie, `getenv`, `wcslen` et sa chaîne de caractères larges, `atoi`, `pow`, `sqrt`, `frexp` et sa sortie par pointeur ; la bibliothèque chargée, puis déchargée ; une bibliothèque absente, dont l'erreur −14 s'attrape.
- **Par rapport au programme annoncé** (0.49) : tout y est ; en plus, un filtre des fonctions sur la page, quand l'en-tête en a beaucoup.
- **Pas encore** (0.49) : les fonctions de rappel (un pointeur de fonction se passe comme une adresse, 0 pour aucune), les arguments variables (`...`), les unions, les champs de bits, et un tableau à deux dimensions dans une `struct`. **Rien n'a été exécuté sous Windows** : la branche Windows du chargement est exécutée ici contre un faux Windows, et votre essai de `DemoDll` dira le reste. Voir « Limites ».

- **La famille « Système ».** (0.48) Comme vous l'avez demandée le 15 décembre, et validée le 19 décembre à 1 h 23 : ce PC, son écran, son clavier et sa souris, les fenêtres de Windows, et le clavier et la souris simulés pour d'autres programmes. Une famille à elle dans le menu de pose, après la Console, en quatre groupes : « Ce PC », « Clavier et souris », « Fenêtres », « Simulation ». Voir « Système ».
- **Ce PC se lit partout** (0.48), sous Windows comme sous Linux : son nom sur le réseau et le compte qui exécute le programme, le système et sa version (« Windows 11 Pro 23H2 (build 22631) »), la mémoire, le processeur, ses cœurs et l'architecture du PC (x64, ARM64), l'espace d'un disque, la batterie, le temps depuis le démarrage. « Windows ? » dit si le reste se lit.
- **L'écran, le clavier, la souris** (0.48) : la taille de l'écran principal en vrais pixels, le nombre d'écrans et l'échelle réglée dans Windows ; une touche est-elle enfoncée, lesquelles le sont, attendre une touche, dans n'importe quelle fenêtre ; la position de la souris et ses boutons. Les touches se nomment en clair, en français ou en anglais : « A », « F5 », « Entrée », « Échap », « Ctrl+S ».
- **Les fenêtres de Windows** (0.48) : « Fenêtres » les liste, titres et programmes ; « Trouver une fenêtre » en prend une par son titre (en entier, son début ou un morceau), par le programme qui la tient (« notepad.exe ») ou par sa classe, et par son rang si plusieurs répondent ; « Attendre une fenêtre » attend celle d'un programme qu'on vient de lancer. Sur une fenêtre : son titre, son programme et sa classe, sa place et sa taille, son état ; la déplacer, la redimensionner, la réduire, l'agrandir, la cacher, la montrer, la renommer, la mettre au premier plan, la fermer.
- **Un nouveau type de fil, « fenêtre »** (0.48), une référence comme une liaison : il se range dans une variable, passe par une borne à un sous-VI. Une fenêtre jamais trouvée est « aucune fenêtre » ; une fenêtre fermée, les blocs le disent.
- **Le clavier et la souris simulés** (0.48), pour d'autres programmes, vers la fenêtre au premier plan : taper un texte, caractère par caractère, accents compris, quelle que soit la disposition du clavier ; appuyer sur une touche ou un raccourci, ou seulement l'enfoncer, puis la relâcher ; déplacer la souris, cliquer, double-cliquer, glisser, tourner la molette.
- **Deux limites de Windows, que les blocs disent** (0.48) : Windows refuse parfois qu'un programme change la fenêtre au premier plan, « Mettre au premier plan » rend alors « réussi ? » faux ; un programme lancé en administrateur ne reçoit pas le clavier et la souris simulés d'un programme qui ne l'est pas.
- **L'erreur −13** (0.48) : hors de Windows, l'écran, le clavier, la souris, les fenêtres et la simulation ; un nom de touche inconnu ; aucune fenêtre sur le fil, ou une fenêtre fermée. Une gestion d'erreur l'attrape.
- **Le C++** (0.48) : `fl_system.h` et `system_transport.cpp` rejoignent le code généré d'un projet qui s'en sert, et user32 et advapi32 ses bibliothèques, sous Windows ; une fenêtre y est un `flrt::Window`.
- **Un format de plus.** (0.48) Une variable de type fenêtre, ou la broche d'un nœud de code qui en est une, fait un VI au format 34 ; les blocs de la famille seuls ne changent pas le format. Les autres fichiers gardent le leur, et le C++ des projets sans la famille ne change pas.
- **Un exemple, `DemoSysteme`** (0.48) : ce PC en clair ; sous Windows, l'écran, les fenêtres ouvertes, celle du premier plan ; et, si vous cochez son entrée « simuler », le Bloc-notes ouvert, attendu, placé, et un texte tapé dedans. Rien n'est simulé sans votre accord.
- **Par rapport au programme annoncé** (0.48) : quatre groupes au lieu de six, l'écran ayant rejoint « Ce PC », et le clavier la souris ; en plus, « Espace disque », « Renommer la fenêtre », et la recherche d'une fenêtre par sa classe, que prévoyait la feuille de route. Le groupe de la Console qui lance des commandes et lit l'environnement s'appelle désormais « Commandes et environnement ».
- **Pas encore** (0.48) : rien n'a été exécuté sous Windows ; la branche Windows est exécutée ici contre un faux Windows, écrit d'après la documentation de ses fonctions, et votre essai de `DemoSysteme` dira le reste. Pas de capture d'écran ou de fenêtre (ce sera l'image, après les DLL), ni de presse-papiers ; l'écran, le clavier, la souris et les fenêtres ne se lisent pas sous Linux. Voir « Limites ».

- **Les membres de classe.** (0.47) Comme vous l'avez validé le 18 décembre, un attribut ou une méthode peut appartenir à la classe plutôt qu'à chaque objet : c'est le « static » du C++. Sur la carte d'une classe, la colonne « Sorte » dit d'un attribut qu'il est « de l'objet », « de classe » ou « constante » ; la colonne « Rôle » d'une méthode, qu'elle est une « méthode », une « méthode constante » ou une « méthode de classe ». Voir « Membres de classe ».
- **« Propriétés de la classe »** (0.47) lit et écrit les attributs de classe, et lit les constantes de classe, sans objet à câbler : un seul attribut pour toute la classe, comme `créées`, qui compte les mesures créées. Dans la fiche de « Propriétés », « Sur : la classe » ; ou de la palette, quand la classe en a.
- **Les constantes de classe** (0.47) : un attribut de classe qui ne s'écrit pas, une valeur (un nombre, un texte, un tableau…) ; `static constexpr double zero_absolu_ = -273.15;` en C++.
- **Les méthodes de classe** (0.47) s'exécutent sans objet : « Méthode » les appelle sans rien câbler, ni rendre d'objet. Elles n'ont ni « Cet objet », ni « Méthode parente », et ne sont pas virtuelles. Glissée de l'arbre, une méthode de classe pose son appel.
- **Les méthodes constantes** (0.47) ne changent pas l'objet : sur « Cet objet », leur diagramme lit les attributs sans les écrire, et n'appelle que des méthodes et des opérateurs constants. Un getter créé par la case de la carte l'est d'office, et une redéfinition garde la constance de ce qu'elle redéfinit.
- **Les classes finales** (0.47) : la case « Finale », sous le nom de la classe. Aucune classe n'en dérive : « Hérite de » ne la propose plus.
- **Les classes à instance unique** (0.47 ; le singleton, rappelé par vous le 17 décembre au soir) : la case « Instance unique ». « Instancier » rend toujours le même objet, « Instance Journal », que son constructeur, sans entrée, crée à son premier usage ; il vit jusqu'à la fin du programme, où son destructeur s'exécute. « Détruire » le refuse, et aucune classe n'en dérive. Des tâches qui le demandent ensemble obtiennent le même.
- **Ce que la vérification refuse** (0.47) : une méthode de classe virtuelle, constante, d'une interface, ou qui se sert de « Cet objet » ; un attribut de classe sur « Propriétés » d'un objet, et l'inverse ; l'écriture d'une constante, et une constante qui serait un objet ; une méthode constante qui écrit cet objet, ou y appelle une méthode qui ne l'est pas ; une classe qui dérive d'une classe finale ou à instance unique ; une classe à instance unique dont le constructeur a des entrées, ou que l'on détruit.
- **Le C++** (0.47) : `static void vers_kelvin(double celsius, double& kelvin);`, `static inline int32_t creees_ = 0;`, `static constexpr double zero_absolu_ = -273.15;`, `void kelvin(double& kelvin_out) const;`, `class Journal final`, et `Journal::fl_instance()`, qui crée l'instance unique à son premier appel ; un VI les appelle `flt::Convertisseur::vers_kelvin(…)`, `flt::Mesure::creees_`.
- **Deux formats de plus.** (0.47) Une méthode de classe ou constante, ou un VI qui a « Propriétés de la classe », passe au format 33 ; `types.json`, au format 3 dès qu'il a un attribut ou une constante de classe, une classe finale ou à instance unique. Les autres fichiers gardent le leur, et le C++ des projets sans membre de classe ne change pas.
- **Un exemple, `DemoStatiques`** (0.47) : un convertisseur, classe finale faite d'une constante, d'un attribut et d'une méthode de classe ; des mesures qui se comptent par un attribut de classe, et se convertissent par une méthode constante ; un journal à instance unique, que tout le programme partage.
- **En passant** (0.47) : la carte d'une classe gagne la colonne « Sorte » ; un attribut de classe n'a pas d'accesseur, sa case le dit.
- **Pas encore** (0.47) : une méthode finale, l'instance unique créée au démarrage du programme ou dont le constructeur reçoit des entrées. Les classes s'arrêtent là pour l'instant : la suite est la famille « Système ». Voir « Feuille de route ».

- **Les opérateurs des classes.** (0.46) Comme vous l'avez validé le 18 décembre, une classe peut définir `+`, `-`, `*`, `/`, `==` et `<` pour ses objets. « Additionner », « Soustraire », « Multiplier », « Diviser », « Égal ? » et « Inférieur ? » les appliquent quand leur entrée x reçoit un objet de la classe : `a + b` additionne deux vecteurs, `a == b` compare deux mesures. Voir « Opérateurs ».
- **« Ajouter un opérateur ▾ »** (0.46), sur la carte d'une classe : l'opérateur choisi, une méthode nommée d'après son bloc (« Additionner »), avec une entrée « autre » et une sortie « résultat » de la classe, booléenne pour `==` et `<` ; son diagramme s'ouvre sur « Cet objet », ce qui est à gauche de l'opérateur, et « autre », ce qui est à droite. L'arbre et la carte le montrent par son symbole, « opérateur + » ; glissé de l'arbre sur un diagramme, il pose le bloc qui l'applique.
- **Les comparaisons qui en découlent.** (0.46) « Différent ? » est le contraire de `==` ; « Supérieur ? », « Inférieur ou égal ? » et « Supérieur ou égal ? » passent par `<` : x > y est y < x. Sans `==`, « Égal ? » et « Différent ? » disent toujours si deux fils désignent le même objet.
- **Plusieurs opérateurs de même symbole** (0.46), des surcharges : `v × 2,5` multiplie par un nombre, `v × w` rend le produit scalaire ; le bloc choisit celle qui prend ce que reçoit son entrée y, et ⊕ sur la ligne d'un opérateur en ajoute une. Une classe dérivée hérite des opérateurs de sa base, peut les redéfinir s'ils sont virtuels (« Méthode parente » y exécute celui de la base), et leur ajouter des surcharges ; une interface peut en déclarer.
- **La fiche** (0.46) d'un bloc qui applique un opérateur le nomme, et l'ouvre d'un clic ; celle de l'opérateur dit quel bloc l'applique, et sa fonction C++.
- **Ce que la vérification refuse** (0.46) : un opérateur qui n'est pas public, qui a plus d'une entrée ou d'une sortie, une sortie « automatique », ou une comparaison qui ne rend pas un booléen ; un objet sur l'entrée de droite seulement ; une valeur qu'aucune surcharge ne prend, ou que plusieurs prennent ; un opérateur qui s'applique à lui-même. « Méthode » ne les propose pas.
- **De vrais opérateurs en C++** (0.46) : `flrt::Ref<flt::Vecteur> operator+(const flrt::Ref<flt::Vecteur>& autre);` dans la classe, qui rend son résultat, et `(*flrt::use(a, "…")) + b` dans le VI qui l'applique.
- **Un format de plus.** (0.46) Une méthode qui définit un opérateur (`"operator": "+"`) passe au format 32 ; les autres fichiers gardent le leur, et le C++ des projets sans opérateur ne change pas.
- **Un exemple, `DemoOperateurs`** (0.46) : une classe « Vecteur » et ses opérateurs `+`, `-`, `*` (par un nombre, et par un vecteur : le produit scalaire), `==` et `<` ; « Supérieur ? » passe par `<`.
- **En passant** (0.46) : « Inférieur ? » et les comparaisons ordonnées sur deux objets donnaient un C++ qui ne se compilait pas ; la vérification le dit maintenant, et propose d'ajouter l'opérateur `<`.
- **Pas encore** (0.46) : les membres statiques et la classe à instance unique (singleton), qui seront la 0.47, avec, si vous les retenez, la classe finale, la méthode constante et les constantes de classe. Voir « Feuille de route ».

- **La surcharge des VI.** (0.45) Comme vous le demandiez le 17 décembre au matin, plusieurs VI peuvent porter le même nom de fonction s'ils diffèrent par leurs entrées : leur type, leur nombre ou leur ordre. Un appel choisit la surcharge qu'il exécute, et prend ses broches. C'est la surcharge des fonctions du C++, et, côté LabVIEW, ce que fait un VI polymorphe, sans le VI qui les réunit. Voir « Surcharge ».
- **« Ajouter une surcharge »** (0.45), au clic droit sur un VI de l'arbre, ou dans la fiche d'un VI qui en a déjà : une copie du VI, de même nom de fonction, s'ouvre aussitôt ; vous changez le type ou le nombre de ses entrées. Chaque surcharge garde son fichier, « Moyenne », « Moyenne (2) »… ; l'arbre, les onglets et la palette la montrent par le nom de sa fonction, suivi des noms de ses entrées, « Moyenne (a, b) », ou de leurs types quand les noms ne suffisent pas, « Moyenne ([I32]) ».
- **« Surcharge », dans la fiche d'un appel** (0.45), ou au clic droit du nœud : la surcharge qu'il exécute. Les fils suivent les broches de même nom, puis, dans l'ordre, celles qui restent.
- **La surcharge des méthodes.** (0.45) De même pour les méthodes d'une classe : ⊕ sur la ligne d'une méthode de la carte, ou « Ajouter une surcharge » dans l'arbre. La fiche de « Méthode » choisit la méthode, puis, quand elle en a plusieurs, sa surcharge. Une classe dérivée peut ajouter sa surcharge à celles qu'elle hérite : un objet de cette classe les a toutes.
- **Plusieurs constructeurs.** (0.45) « Ajouter un constructeur » n'est plus grisé : une classe a autant de constructeurs qu'il faut, aux entrées différentes. « Constructeur », dans la fiche d'« Instancier », choisit le sien, le premier par défaut ; de même pour « Méthode parente » dans le constructeur d'une classe dérivée. Sans « Méthode parente », c'est le constructeur de la base qui n'a pas d'entrée qui s'exécute d'abord.
- **Ce que la vérification refuse** (0.45) : deux surcharges aux mêmes entrées, que le C++ ne saurait départager ; une surcharge qui prendrait la liste variable du C ou le modèle variadique ; le nom d'une fonction surchargée donné à un autre VI, que « Ajouter une surcharge » crée. Renommée, une surcharge devient une fonction à elle.
- **Un vrai C++ surchargé** (0.45) : `void vi_Moyenne(const std::vector<double>& valeurs, double& moyenne);` et `void vi_Moyenne(double a, double b, double& moyenne);`, chacune dans ses fichiers ; deux `void fl_construire(…)` dans la classe ; et, dans une classe dérivée qui ajoute la sienne, `using Journal::ecrire;`, qui garde visibles celles de la base. Un appel donne à une fonction surchargée des arguments du type exact de ses entrées : le C++ choisit la même que le diagramme.
- **Un format de plus.** (0.45) Un VI ou une méthode qui porte un nom de fonction (`"overload"`), ou dont un « Instancier » ou un « Méthode parente » choisit son constructeur, passe au format 31 ; les autres fichiers gardent le leur, et le C++ des projets sans surcharge ne change pas.
- **Un exemple, `DemoSurcharge`** (0.45) : trois « Moyenne », d'un tableau de réels, de deux nombres, d'un tableau d'entiers ; un journal qui écrit un message, un nombre, un code ; un journal de mesures, qui redéfinit l'écriture d'un message et ajoute celle d'une série ; deux constructeurs.
- **En passant** (0.45) : une classe qui reprenait parmi ses interfaces une interface que sa base implémente déjà ne se compilait pas ; la vérification le dit maintenant, et la carte ne la propose plus.
- **Pas encore** (0.45) : la surcharge des opérateurs, `+` ou `==` dessinés comme une méthode, qui sera la 0.46 ; puis les membres statiques et la classe à instance unique (singleton), la 0.47. Voir « Feuille de route ».

- **L'héritage.** (0.44) Comme vous le demandiez le 17 décembre au matin, une classe peut hériter d'une autre, sa classe de base, sur autant de niveaux qu'il faut : c'est le premier des trois choix que vous avez validés le soir. Sur la carte de la classe, « Hérite de » la choisit ; la classe en reçoit les attributs et les méthodes, que la carte rappelle (« Attributs hérités », « Méthodes héritées »), et ajoute les siens. Voir « Héritage et interfaces ».
- **Un objet dérivé va là où sa base est attendue, sans marque** (0.44, troisième choix validé). Un voltmètre se câble sur l'entrée « Instrument » d'un sous-VI, se range dans une variable « Instrument », passe par « Sélectionner » avec un thermocouple : aucun point de conversion, c'est le même objet. L'inverse est refusé.
- **La portée protégée** (0.44, deuxième choix validé), pour les attributs comme pour les méthodes : un membre protégé se nomme dans les membres de sa classe et dans ceux des classes qui en dérivent, sur un objet de leur classe ; ailleurs, comme un privé. La case « Public » d'un attribut devient une liste « Portée » : publique, protégée, privée.
- **Les méthodes virtuelles et virtuelles pures.** (0.44) La colonne « Virtuelle » de la carte, ou la fiche de la méthode : virtuelle, une classe dérivée peut la redéfinir, et l'appel exécute la méthode de la classe de l'objet, même par un fil qui le voit comme un objet de sa base ; pure, elle n'a pas de code, et sa classe devient **abstraite** : « Instancier » la refuse, la carte porte l'étiquette « abstraite ».
- **Redéfinir d'un clic.** (0.44) « Redéfinir ▾ », sur la carte d'une classe dérivée, liste les méthodes héritées qu'elle peut redéfinir : en choisir une crée la méthode de même nom, aux mêmes entrées et sorties, qui exécute d'abord celle de la base, à compléter. Renommer une méthode virtuelle renomme ses redéfinitions.
- **« Méthode parente »** (0.44), comme le nœud Call Parent Method de LabVIEW : dans une redéfinition, il exécute la méthode telle que la classe de base la définit ; dans un constructeur, le constructeur de la base, avec ses entrées. Les destructeurs s'enchaînent seuls, de la classe de l'objet à la racine.
- **Les interfaces** (0.44), confirmées le 17 décembre à 13 h 52 : « Ajouter un type ▾ », « Interface ». Des méthodes sans code, sans attribut ; une classe en implémente autant qu'il faut (« Implémente », sur sa carte), et un objet de cette classe va partout où l'interface est attendue.
- **Des vues allégées** (0.44), comme vous le demandiez le 17 décembre au soir. Les paragraphes qui expliquaient le fonctionnement, sur la page « Types », celles des variables globales et des macros, et dans les fiches des blocs, ont rejoint l'aide. Chaque page et chaque fiche a un « ? » qui ouvre l'aide au sujet qui la concerne ; les précisions d'un réglage s'affichent au survol de son nom, souligné en pointillé ; une description longue se replie, « Plus » la déplie. L'aide devient une fenêtre à sujets, rangés en cinq groupes, avec une recherche.
- **Un seul bouton pour ajouter un type** (0.44) : « Ajouter un type ▾ » propose un cluster, une énumération, une classe ou une interface. Le menu de la ligne des types, dans l'arbre, aussi.
- **Dans le C++** (0.44), `class Voltmetre : public Instrument, public Etalonnable`, des méthodes `virtual`, `override` et `= 0`, une partie `protected`, et un constructeur qui appelle `flt::Instrument::fl_construire(nom);`.
- **Deux formats de plus.** (0.44) Un membre protégé, virtuel ou virtuel pur, ou qui a un nœud « Méthode parente », passe au format 30 ; `types.json` passe au format 2 dès qu'une classe hérite d'une autre, implémente une interface, en est une, ou a un attribut protégé. Les autres fichiers gardent le leur. Le C++ des projets sans héritage ne change que par l'enchaînement des destructeurs, `fl_fermer`.
- **Un exemple, `DemoHeritage`** (0.44) : un voltmètre et un thermocouple, deux classes dérivées d'« Instrument », abstraite, passent par le même VI « Relever » et mesurent chacun à sa façon ; le voltmètre implémente l'interface « Étalonnable », que « Régler » attend.
- **Pas encore** (0.44) : la surcharge des fonctions et des opérateurs, plusieurs constructeurs compris, qui sera la 0.45 ; puis les membres statiques et la classe à instance unique (singleton), que vous avez rappelée le 17 décembre au soir, avec la classe finale, la méthode constante et les constantes de classe. Voir « Feuille de route ».

- **Getter et setter d'une case à cocher.** (0.43) Comme vous le demandiez le 17 décembre, la carte d'une classe a une colonne « Getter et setter » : deux cases par attribut. Cocher la première crée le getter, `get_gain`, une méthode publique dont le diagramme lit l'attribut sur « Cet objet » et le rend ; cocher la seconde crée le setter, `set_gain`, qui reçoit la valeur et l'écrit. Décocher supprime l'accesseur, après confirmation : son fichier va dans la corbeille du workspace. Décochée, la case montre le nom qu'aura l'accesseur. Voir « Accesseurs ».
- **Des accesseurs que l'on complète.** (0.43) Sur la carte, le nom d'un accesseur ouvre son diagramme : vous y ajoutez ce qu'il faut, borner la valeur reçue, la convertir, compter les écritures. Il reste l'accesseur de l'attribut tant qu'il garde son nom et ses broches.
- **L'accesseur d'abord, même pour un attribut public.** (0.43) Hors de la classe, « Propriétés » passe par le getter ou le setter d'un attribut dès qu'il en a un, comme le nœud de propriétés de LabVIEW passe par les VI d'accès d'une classe : un setter que vous avez complété n'est jamais contourné. Sans accesseur, un attribut public se lit et s'écrit directement, comme en 0.42 ; dans un membre de la classe, « Propriétés » prend l'attribut lui-même.
- **Les accesseurs suivent leur attribut.** (0.43) Renommé, l'attribut renomme ses accesseurs (`get_gain` devient `get_pente`, `getGain` devient `getPente`), et les nœuds « Méthode » qui les appellent suivent ; changé de type, il change celui de leur broche ; supprimé, il propose de les supprimer avec lui. Un accesseur dont le nom ne finit pas par celui de l'attribut (`get_etiquette` pour « étiquette ») ne peut pas suivre : un message le dit.
- **Rien ne change dans les fichiers** (0.43) : un accesseur créé est une méthode comme une autre, au format 29 de « Propriétés » ; `types.json` garde son format. Le C++ des projets sans accesseur d'un attribut public est celui de la 0.42.
- **En passant** (0.43) : la carte d'une classe gagne une colonne ; dans une fenêtre étroite, la page défile de côté.
- **Pas encore** (0.43) : l'héritage, la portée protégée, les méthodes virtuelles et virtuelles pures, les classes abstraites et les interfaces, qui seront la 0.44 ; la surcharge des fonctions et des opérateurs, la 0.45 ; puis les membres statiques. Voir « Feuille de route ».

- **Cinq blocs pour les classes, quel que soit leur nombre.** (0.42) Comme vous le proposiez le 17 décembre au matin, la famille « Classe » du menu de pose ne liste plus un bloc par classe et par méthode, qui l'auraient vite encombrée : elle a cinq blocs fixes, « Instancier », « Méthode », « Propriétés », « Détruire », et dans un membre « Cet objet ». La classe et la méthode se choisissent dans le bloc. Voir « Classes ».
- **« Méthode », comme le nœud Invoke de LabVIEW.** (0.42) Câblé à un objet, il en prend la classe ; la méthode se choisit par son clic droit ou dans sa fiche. L'objet ressort en tête, pour enchaîner les appels.
- **« Propriétés », comme le nœud de propriétés de LabVIEW.** (0.42) Une ligne par attribut, chacune en lecture (une sortie) ou en écriture (une entrée), exécutées de haut en bas ; l'objet ressort en tête. Un clic droit sur une ligne change son attribut, ou la passe en écriture ; sur le nœud, « Tout changer en lecture » et « Tout changer en écriture » ; la poignée ajoute des lignes. Voir « Propriétés ».
- **Les attributs privés, par leurs accesseurs, reconnus seuls.** (0.42) Hors de sa classe, un attribut public se lit et s'écrit directement (par son accesseur s'il en a un, depuis la 0.43) ; un attribut privé se lit par son getter et s'écrit par son setter, quand la classe en a. Un getter est une méthode publique nommée `get_gain`, `getGain` ou `lire_gain`, sans entrée, qui rend l'attribut sur sa seule sortie ; un setter, `set_gain`, `setGain` ou `écrire_gain`, qui le reçoit sur sa seule entrée et ne rend rien. Sur la page « Types », la carte de la classe montre les accesseurs reconnus de chaque attribut privé. Voir « Accesseurs ».
- **Une classe glissée de l'arbre** (0.42) sur un diagramme pose son « Instancier » ; un membre glissé, comme en 0.41, le nœud qui l'exécute.
- **Le clic droit sur une broche qui porte un objet** (0.42) pose ces blocs déjà câblés : derrière une sortie, « Appeler une méthode » (ses méthodes, en sous-menu), « Lire une propriété », « Écrire une propriété », « Détruire l'objet » ; devant une entrée, « Instancier » et, dans un membre, « Cet objet ».
- **Dans le C++** (0.42), la ligne qui lit un attribut public donne `const int32_t lectures_u1 = objet_u1->lectures_;` ; celle d'un attribut privé passe par son getter : `objet_u1->lire_gain(gain_u1);`. Le commentaire d'un nœud « Méthode » est son titre, `// Capteur : mesurer [i1]`.
- **« Désassembler » et « Assembler » marchent toujours sur un objet** (0.42) : les VI de la 0.41 s'ouvrent et s'exécutent sans changement.
- **Un format de plus.** (0.42) Un VI qui a un nœud « Propriétés » passe au format 29 ; les autres gardent le leur.
- **L'exemple `DemoClasses` s'en sert** (0.42) : son constructeur range ses trois entrées d'un seul « Propriétés » en écriture ; `mesurer` lit « lectures » sur un nœud et l'écrit sur un autre ; le VI principal lit « lectures », public, et « gain », privé, par son getter `lire_gain`.
- **Pas encore** (0.42) : la portée protégée, l'héritage, les méthodes virtuelles et virtuelles pures, les classes abstraites, qui seront la 0.44, avec les interfaces ; la surcharge des fonctions et des opérateurs, la 0.45 ; puis les membres statiques. Voir « Feuille de route ».

- **Des classes.** (0.41) La troisième sorte de types du projet, après les clusters et les énumérations : des données, ses **attributs**, et les diagrammes qui travaillent dessus, ses **membres**. Elles se déclarent sur la page « Types », par « Ajouter une classe ». Voir « Classes ».
- **Le fil d'une classe porte une référence** (0.41), comme vous l'avez choisi le 16 décembre au soir : deux fils issus du même objet désignent le même objet, et ce qu'une méthode y change, tous le voient. C'est la `class` du C++ ; les classes de LabVIEW, elles, se copient avec le fil.
- **Des attributs privés, sauf ceux que l'on coche « Public ».** (0.41) Un attribut se déclare comme le champ d'un cluster : une valeur, ou un objet d'une classe du projet, la sienne comprise. Hors des membres de sa classe, « Désassembler » et « Assembler » ne voient que les attributs publics.
- **Des membres dessinés comme des VI** (0.41), rangés sous leur classe dans l'arbre du projet : des méthodes, publiques ou privées, un constructeur et un destructeur, facultatifs. Chacun s'ouvre dans un onglet, a ses entrées et ses sorties, ses structures, ses sous-VI. Un fichier par membre, dans le dossier `classes/<Classe>/` du projet.
- **Une famille « Classe » dans le menu de pose.** (0.41) « Instancier » crée l'objet et exécute le constructeur, dont il prend les entrées ; « Appeler », « Méthode » depuis la 0.42, exécute une méthode sur l'objet câblé, qui ressort en tête pour enchaîner les appels ; « Désassembler » et « Assembler » lisent et changent les attributs, dans l'objet même ; « Détruire » exécute le destructeur, puis libère l'objet. Dans un membre, « Cet objet » désigne l'objet sur lequel il s'exécute.
- **Un objet que plus rien ne désigne est détruit seul** (0.41), son destructeur exécuté, comme un objet C++ qui sort de sa portée. Se servir d'un objet détruit, ou d'un fil où rien n'a été instancié, lève une erreur de code −12.
- **Un objet va partout où va une référence** (0.41) : variables, globales, entrées et sorties des VI, tunnels et registres à décalage, tâches, broches d'un nœud de code. « Afficher » écrit sa classe et son numéro, `Capteur n° 2` ; « Égal ? » dit si deux fils désignent le même objet.
- **Dans le C++, une vraie `class`** (0.41) de l'espace de noms `flt`, dans `fl_types.h`, qui hérite de `flrt::Object`. Chaque membre devient une fonction membre, dans son propre fichier (`cls_Capteur_mesurer.cpp`) ; le constructeur s'appelle `fl_construire`, le destructeur `fl_detruire`, et `~Capteur()` l'exécute quand l'objet disparaît seul. Le fil est un `flrt::Ref<flt::Capteur>`, une référence comptée, de `fl_object.h`.
- **Un format de plus.** (0.41) Un VI qui instancie, appelle ou détruit un objet, ou qui est lui-même un membre d'une classe, passe au format 28 ; les autres gardent le leur.
- **Un exemple, `DemoClasses`** (0.41) : deux capteurs étalonnés mesurent les mêmes valeurs brutes et comptent leurs lectures. Leur méthode `mesurer` appelle `corriger`, privée, sur « Cet objet » ; le premier capteur est détruit par « Détruire », le second tout seul, à la fin du VI.
- **Pas encore** (0.41) : plusieurs constructeurs et la surcharge ; l'héritage ; les membres statiques et la classe à instance unique. Ce sont les lots suivants. Pas de tableau d'objets, ni d'objet dans un cluster ou une file d'attente. Voir « Limites ».

- **Le champ d'un champ, d'un seul nœud.** (0.40) Quand un champ est lui-même un cluster (`limites`, dans une `Mesure`), « Désassembler » peut en montrer directement les champs : `limites.min`, `limites.max`, et ainsi de suite à toute profondeur. Il n'y a plus à enchaîner deux « Désassembler » pour atteindre une valeur. Voir « Clusters ».
- **« Assembler » aussi** (0.40) : il écrit `limites.max` seul, le reste du cluster venant de « à partir de », ou des valeurs initiales du type. Il ne montre pas à la fois un champ et l'un de ses sous-champs, qu'il écrirait deux fois ; « Désassembler » peut montrer les deux.
- **Pour les choisir, un clic droit sur un champ montré** (0.40) : « Choisir le champ » liste les champs du type ; un champ qui est un cluster y ouvre un sous-menu, avec le cluster entier puis ses propres champs. Un champ déjà montré sur le nœud est grisé. La fiche du nœud propose les mêmes chemins dans la liste de chaque champ, et la poignée ajoute d'abord les champs du type, puis leurs sous-champs.
- **Un cluster dans un cluster** (0.40) se déclare depuis la 0.38, à toute profondeur et autant qu'il en faut : sur la page « Types », la liste « Type » d'un champ propose, après les types de base, les autres clusters du projet. Seul un type qui se contiendrait lui-même, directement ou non, est écarté.
- **Dans le C++** (0.40), le chemin des membres : `const double limites_min_u1 = mesure.limites.min_;`, et pour « Assembler » `bundle_b1.limites.max_ = …;`.
- **Un format de plus.** (0.40) Un VI dont un « Assembler » ou un « Désassembler » montre le champ d'un champ passe au format 27 ; les autres gardent le leur.
- **L'exemple `DemoClusters`** (0.40) s'en sert : son sous-VI `Verifier` lit la valeur et les deux bornes d'une mesure d'un seul « Désassembler ».
- **Pas encore** (0.40) : le champ d'un élément de tableau (`mesures[2].valeur`), le tableau s'indexe d'abord ; « Désassembler » appliqué d'un coup à un tableau de clusters. Voir « Limites ».

- **Des entiers de 8 à 64 bits, et le flottant simple.** (0.39) `I8`, `I16`, `I64`, signés ; `U8`, `U16`, `U32`, `U64`, sans signe ; `SGL`, le `float` du C++. Ils s'ajoutent à `I32` et à `DBL` partout où un type se choisit : variables, globales, entrées et sorties des VI, champs d'un cluster, éléments d'un tableau ou d'une file d'attente, broches d'un nœud de code. Un octet reste un octet d'un bout à l'autre du diagramme, et dans le C++ : `uint8_t`, `std::vector<uint8_t>`. Voir « Nombres ».
- **Une constante dit son type.** (0.39) La constante entière, la constante numérique et leurs tableaux ont un choix « Type » dans leurs propriétés : une trame s'écrit `0x02 0xC8 0x64` dans une « Constante tableau d'entiers » passée en `U8`. La valeur se saisit et se montre dans ce type, en décimal, en hexadécimal ou en binaire, dans sa largeur : `0xFF` pour −1 en `I8`.
- **Deux types dans un calcul : le résultat prend le plus grand.** (0.39) Un entier avec un flottant donne le flottant ; deux entiers, celui qui a le plus de bits ; un signé avec un non signé de même taille, le signé de la taille au-dessus (`U32` + `I32` donne `I64`), pour que −1 reste −1. Le C et LabVIEW rendraient ici un `U32`.
- **Dans un même type, un débordement reboucle** (0.39) : `200 + 100` donne `44` en `U8`, `127 + 1` donne `−128` en `I8`. C'est ce qu'attendent une somme de contrôle, un numéro de trame. Le C++ généré le garantit aussi pour les entiers signés, par l'option `-fwrapv` de g++ et de clang++.
- **Des conversions** (0.39), d'office par un fil, avec un point sur la broche, ou voulues, par huit blocs de plus : « Vers entier (U8) »… « Vers flottant (SGL) ». Un flottant vers un entier est arrondi et borné ; un entier vers un entier plus petit ne garde que ses bits de poids faible, comme un cast du C.
- **Les blocs de bits prennent tous les entiers** (0.39), dans leur largeur : un masque sur 16 bits, un décalage sur 64, le bit de signe d'un octet.
- **Des énumérations** (0.39) : la seconde sorte de types du projet, à côté des clusters. Une liste de noms, chacun valant un entier : les états d'une machine, les commandes d'un protocole, les voies d'un banc. Elles se déclarent sur la page « Types », par « Ajouter une énumération ». Voir « Énumérations ».
- **Une constante en propose les noms, une condition a un cas par valeur, l'affichage écrit le nom.** (0.39) Câbler une énumération sur le sélecteur d'une condition en fait une condition sur cette énumération ; « Ajouter un cas pour chaque valeur » crée les cas qui manquent, et le cas par défaut n'est demandé que s'il en manque. Une boucle, un registre à décalage et cette condition font une machine à états.
- **« Vers l'énumération »** (0.39) fait d'un entier, ou d'un nom, une valeur de l'énumération, et dit s'il la connaît ; dans l'autre sens, une énumération câblée sur une entrée numérique donne son entier. **« Valeur en chaîne »**, un bloc de plus de la famille Chaîne, rend le texte de n'importe quelle valeur, tel qu'« Afficher » l'écrirait.
- **Sur la ligne de commande** (0.39) : `--voie=0xFF`, `--etat=Marche`. Une entrée du VI principal se lit dans son type ; une énumération, par le nom de sa valeur.
- **Dans le C++** (0.39) : `int8_t`… `uint64_t` et `float` ; pour chaque énumération, un `enum class` de l'espace de noms `flt`, dans `fl_types.h`, avec son texte et sa recherche : `flt::Etat::Marche`.
- **Un format de plus.** (0.39) Un VI qui emploie l'un de ces nombres, une constante qui dit son type ou une énumération dans son diagramme passe au format 26 ; les autres gardent le leur.
- **Un exemple, `DemoTrames`** (0.39) : une trame de cinq octets contrôlée par une machine à états. La somme de ses octets reboucle sur 8 bits, la commande est décodée en énumération, la donnée réunie en un mot de 16 bits.
- **Les règles des nombres** de la 0.39 (deux types dans un calcul, le débordement, les conversions) sont celles du message du 16 décembre au matin, que vous avez acceptées l'après-midi. Les autres choix de la 0.39 sont dans `docs/architecture.md`, « Ce que la 0.39 a tranché ».
- **Pas encore** (0.39) : un complexe en simple précision ; les fonctions (racine, sinus, logarithme) en simple précision, elles calculent en double ; les fichiers INI et JSON et les formats, qui restent en `I32` et en `DBL` ; un intervalle (`1..5`) dans un cas de condition ; une énumération qui en étend une autre. Voir « Limites ».

- **Des clusters** (0.38) : des types du projet, qui réunissent plusieurs valeurs sous un nom, chacune dans un champ. Une mesure avec sa voie, son unité et ses limites voyage sur un seul fil, se range dans une seule variable, passe par une seule borne de sous-VI. C'est le cluster de LabVIEW, et la `struct` du C++. Voir « Clusters ».
- **Une page « Types »** (0.38) par projet, sous « Variables globales » dans l'arborescence. Un type y reçoit un nom et ses champs ; chaque champ, un nom, un type, une forme et une valeur initiale. Un champ est une valeur : un nombre, un booléen, une chaîne, un complexe, une matrice, un tableau, ou un autre cluster du projet. Tout part aussitôt vers `types.json`.
- **« Assembler » et « Désassembler »** (0.38), dans une famille « Cluster » du menu de pose, entre Tableau et Algèbre : une paire par type du projet. Leurs broches sont les champs du type, et ils s'étirent pour en montrer plus ou moins. « Assembler » part des valeurs initiales du type, ou du cluster câblé sur « à partir de », et ne change que les champs qu'il montre.
- **Un cluster est une valeur comme une autre.** (0.38) Variable, globale, constante du projet, entrée ou sortie d'un VI, tableau, file d'attente, notificateur ; « Égal ? », « Sélectionner », les blocs des tableaux et « Afficher » le prennent comme ils prennent un nombre. Son fil a une âme en pointillé, plus épais pour un tableau de clusters.
- **Dans le C++, une `struct`** (0.38) de l'espace de noms `flt`, dans `fl_types.h` : `flt::Mesure m{}; m.valeur = 2.5;`. Le code généré lit et écrit ses membres comme on le ferait à la main, et un nœud de code C++ reçoit et rend des clusters.
- **Renommer un type** (0.38) le renomme partout : variables, globales, champs des autres types, nœuds, dans tous les VI du projet. Un champ, lui, se renomme sans rien défaire : les fils tiennent à son identifiant, pas à son nom.
- **Un format de plus.** (0.38) Un VI qui emploie un type du projet passe au format 25 ; les autres gardent le leur.
- **Un exemple, `DemoClusters`** (0.38) : trois relevés d'un banc, chacun dans un cluster qui en contient un autre, vérifiés par un sous-VI.
- **Pas encore** (0.38) : la constante cluster (un « Assembler » en tient lieu), une valeur initiale propre à chaque variable (elle prend celles du type), un cluster lu sur la ligne de commande, ou lu et écrit d'un coup dans un fichier JSON. Voir « Limites ».

- **Un groupe « SSH »** (0.37) de six blocs, dans la famille Liaisons : le programme exécute une commande sur une autre machine (un Raspberry Pi, un PC de banc, un serveur), tient un dialogue avec elle, lui envoie des fichiers et en reprend. Voir « SSH ».
- **Par le client OpenSSH du système** (0.37) : `ssh` et `scp`, que Windows 10 et 11 fournissent (« Client OpenSSH », parmi les fonctionnalités facultatives), comme Linux et macOS. Le programme les lance sans interpréteur de commandes : l'hôte, le compte, la clé sont des arguments que rien n'interprète. Ce que vous avez réglé pour ssh vaut ici : vos clés, votre agent, vos hôtes connus, votre fichier `~/.ssh/config`. C'est le choix du 15 décembre.
- **« Connexion SSH »** (0.37) dit l'hôte, le compte et la façon de s'y présenter, sans rien ouvrir. Un fil ardoise à trait double fin la porte aux blocs qui s'en servent ; chacun se connecte pour son travail, puis la rend au suivant.
- **Par clé, ou par mot de passe.** (0.37) Sans mot de passe, ssh se présente avec une clé et ne pose aucune question. Avec un mot de passe, ssh le demande au programme lui-même, qu'il relance pour cela : le mot de passe ne passe par aucune ligne de commande ni par aucun fichier. Il demande OpenSSH 8.4, ou 8.6 sous Windows.
- **« Exécuter à distance »** (0.37) rend la sortie de la commande, sa sortie d'erreur et son code. **« Ouvrir une liaison SSH »** rend une liaison comme les autres, pour une commande qui dure ou pour un dialogue. **« Envoyer un fichier (SCP) »** et **« Récupérer un fichier (SCP) »** copient un fichier, ou un dossier entier.
- **Des erreurs de code −10** (0.37) qui disent ce que l'on faisait, ce qui s'est passé, puis ce qu'en dit ssh : « impossible d'exécuter « hostname » sur pi@192.168.1.20 : connexion refusée par 192.168.1.20 : rien n'y écoute, le serveur SSH n'y est peut-être pas lancé (ssh: connect to host 192.168.1.20 port 22: Connection refused) ».
- **Dans une tâche priée de s'arrêter** (0.37), une commande ou une copie en cours est abandonnée sans erreur, comme toute attente.
- **Un type de plus** (0.37), la connexion SSH, pour les variables, les globales, les entrées et les sorties des VI. Un VI dont une variable est de ce type passe au format 24.
- **Dans le C++** (0.37) : `flrt::Ssh` (`fl_link.h`) et `fl_ssh.h`, qu'un projet n'emporte que s'il s'en sert. Son `main` commence alors par répondre à ssh, quand celui-ci le relance pour lui demander le mot de passe.
- **Un exemple, `DemoSsh`** (0.37) : une commande exécutée sur l'hôte donné en argument (`--hote=pi@192.168.1.20`).
- **Vérifié ici contre un faux client seulement** (0.37) : la machine où Filaire est écrit n'a ni client ni serveur OpenSSH. Avec un vrai ssh, sous Windows, l'essai est le vôtre : fait le 15 décembre, sans défaut rapporté ; le mode par mot de passe reste à confirmer. Voir « Limites ».

- **Une famille « Web »** (0.36) de vingt-trois blocs, en six groupes, entre Liaisons et Temps dans le menu de pose : le programme interroge une API, lit une page, télécharge et dépose des fichiers, en **HTTP** et en **HTTPS**, et peut **servir** des pages et des données à un navigateur. Voir « Web ».
- **Embarqué dans le programme, sans programme externe** (0.36). Le programme généré fait ses requêtes lui-même. Sous Windows, il passe par WinHTTP, la bibliothèque HTTP de Windows : elle est sur toutes les machines, et apporte le chiffrement, les certificats et le proxy du système. Sous Linux et macOS, par la libcurl du système. Ni `curl.exe` à lancer, ni DLL à livrer avec l'exécutable : c'est le choix du 15 décembre.
- **Lire, envoyer, demander** (0.36) : « Lire une adresse (GET) », « Envoyer des données (POST) » (du JSON, du texte, un formulaire, du XML), « Requête web » pour les autres méthodes et pour les en-têtes de la réponse. Une réponse en JSON se lit par « Lire dans un texte JSON » ; un texte arrive en UTF-8, quel que soit l'encodage du serveur.
- **Une réponse 4xx ou 5xx est une erreur** (0.36), par défaut : le diagramme n'a pas à tester un code après chaque requête. Une propriété du bloc la rend comme une autre réponse, et la sortie « code » dit alors ce qu'il en est.
- **Des fichiers** (0.36) : « Télécharger un fichier » écrit la réponse sur le disque à mesure qu'elle arrive, sans la tenir en mémoire, et le fichier n'apparaît sous son nom qu'une fois entier ; « Envoyer un fichier » lit le sien à mesure, en PUT, en POST, ou en formulaire comme le fait une page web.
- **Une session, quand il en faut une** (0.36). L'entrée « session » d'une requête se laisse sans fil : les réglages ordinaires s'appliquent. « Session web » porte une adresse de base, des en-têtes, des identifiants ou un jeton, garde les cookies, et règle le certificat, les redirections et le proxy.
- **Un serveur HTTP dans le diagramme** (0.36) : « Servir (HTTP) », « Attendre une requête », « Répondre » par une page, du JSON, du texte, un fichier ou un dossier entier. De quoi montrer l'état d'un banc dans un navigateur, ou recevoir les consignes d'un autre programme. Pour la machine même par défaut ; pour le réseau local si on le demande.
- **Des erreurs de code −11** (0.36) qui disent la requête et ce qui s'est passé : « requête GET http://192.168.1.50/mesure : connexion impossible à 192.168.1.50 : rien n'y écoute, ou un pare-feu la refuse », « le serveur a répondu 404 (Not Found) », « le certificat de 192.168.1.50 n'est pas reconnu ». Ce qui suit le « ? » d'une adresse, où l'on met souvent une clé, n'est jamais dans un message.
- **Dans une tâche priée de s'arrêter** (0.36), une requête tourne court comme toute attente : sans erreur, un corps vide et le code 0.
- **« Lancer avec des arguments »** (0.36), un bloc de plus dans la famille Liaisons : un programme lancé sans l'interpréteur de commandes, qui reçoit chaque argument tel quel, espaces, guillemets et « & » compris. Le SSH de la 0.37 lance `ssh` de cette façon.
- **Trois types de plus** (0.36) pour les variables, les globales, les entrées et les sorties des VI : session web, serveur HTTP, requête reçue. Un VI dont une variable est de l'un de ces types passe au format 23.
- **Une entrée facultative se dit telle** (0.36), au survol de sa broche et dans les propriétés du bloc. Pour vos propres blocs : `"optional": true` sur une entrée qui est une référence.
- **Dans le C++** (0.36) : `flrt::WebSession` (`fl_web.h`), `flrt::WebServer` et `flrt::WebRequest` (`fl_serve.h`), `fl_http.h` pour les adresses, et `web_transport.cpp`, seule source qui parle à WinHTTP ou à libcurl. Un projet sans requête n'en garde rien.
- **Un exemple, `DemoWeb`** (0.36) : le programme sert trois requêtes dans une tâche et s'interroge lui-même : une mesure lue en JSON, une consigne envoyée, une adresse que le serveur ne traite pas. Rien ne sort de la machine.

- **Une famille « Liaisons »** (0.35) de quarante-six blocs, en neuf groupes, pour parler à ce qui n'est pas un instrument de mesure : un **port série** (l'UART générique : un Arduino, un ESP32, un module, un adaptateur USB-série), une connexion **TCP**, comme client ou comme serveur, des datagrammes **UDP** (envoi, réception, diffusion, groupes), un **pipe nommé**, comme client ou comme serveur, et un **programme lancé** dont le VI tient l'entrée et la sortie (ses pipes anonymes). Voir « Liaisons ».
- **Une liaison, les mêmes blocs** (0.35). Le port série, la connexion TCP, le pipe nommé et le programme lancé sont une « liaison », au fil bleu à trait double fin : « Écrire », « Écrire une ligne », « Lire », « Lire une ligne », « Lire des octets », « Lire jusqu'à » et « Demander » s'en servent de la même façon, et seul change le bloc qui l'ouvre. Deux autres types : l'**écoute** d'un serveur, où « Attendre un client » rend la liaison de chacun, et le **socket UDP**.
- **Synchrone** (0.35) : un bloc qui lit attend ce qu'il lit, au plus son délai, en millisecondes (−1, sans fin ; 0, sans attendre). Un délai dépassé n'est pas une erreur et ne perd rien : la sortie « délai dépassé ? » le dit, et ce qui est arrivé attend la lecture suivante. « fermée ? » dit que l'autre bout a fermé et que tout a été lu.
- **Asynchrone** (0.35) : « Recevoir dans une file » lance la réception et rend la main. Ce qui arrive est déposé dans une file d'attente, ligne par ligne, par blocs ou comme cela arrive, pendant que le diagramme continue ; « Retirer de la file » le lit quand il veut. « Recevoir dans un notificateur » ne garde que la dernière valeur ; « Émettre depuis une file » écrit en arrière-plan ce qu'on y dépose ; « Attendre l'arrière-plan » et « Arrêter l'arrière-plan » les suivent.
- **Plusieurs tâches, une liaison** (0.35) : une question et sa réponse (« Demander ») se suivent sans qu'une autre tâche s'intercale, deux écritures ne se mêlent pas, une attente tourne court dans une tâche priée de s'arrêter, et fermer une liaison fait tourner court ce qui l'attendait ailleurs.
- **Des erreurs de code −10** (0.35) qui disent ce qui s'est passé : « connexion refusée par 192.168.1.20:5025 (rien n'écoute sur ce port) », « le port « COM7 » n'existe pas (appareil branché ?) », « le programme « sort » ne lit plus son entrée ; la liaison est fermée ».
- **Les octets** (0.35) : une chaîne les porte tels quels. Sept blocs les découpent, les écrivent en hexadécimal et les relisent, en font des nombres et inversement (i8 à u32, f32, f64, dans l'un ou l'autre ordre), et calculent leur somme de contrôle : somme, ou exclusif, LRC, CRC-8, CRC-16 (Modbus, CCITT, XMODEM), CRC-32. « Octets en nombres » y a rejoint les autres, depuis la famille Instruments.
- **Trois types** (0.35) pour les variables, les globales, les entrées et les sorties des VI : liaison, écoute, socket UDP. Un VI dont une variable est de l'un de ces types passe au format 22.
- **Compilation fichier par fichier, sur plusieurs cœurs** (0.35) : avec g++ et clang++, chaque source du projet (le code de chaque VI, les blocs C++, le runtime compilé à part) donne un fichier objet, gardé dans `build/obj`. Les sources se compilent à plusieurs à la fois, autant que la machine a de cœurs, et seuls ceux qui ont changé sont recompilés : un VI modifié ne fait recompiler que lui, et ceux qui l'appellent si ses entrées ou ses sorties ont changé. Voir « Ne recompiler que ce qui a changé ».
- **Dans le C++** (0.35) : `flrt::Link`, `flrt::Listener`, `flrt::Udp` (`fl_link.h`), et `link_transport.cpp`, seule source qui parle au système (termios et sockets sous Linux et macOS ; Winsock, ports COM, pipes nommés et entrées-sorties « overlapped » sous Windows). Un projet sans liaison n'en garde rien. `fl_bytes.h` pour les octets.
- **Un exemple, `DemoLiaisons`** (0.35) : un programme lancé, « sort », à qui le VI écrit trois lignes et qui les rend triées ; un appareil simulé, dans une tâche, qui envoie trois mesures par TCP, reçues dans une file d'attente.
- **Des messages retouchés** (0.35) : une liaison rompue n'est plus nommée deux fois dans son erreur, et un hexadécimal illisible dit quel caractère gêne, et le combientième.

- **« Exécuter » ne recompile que si quelque chose a changé** (0.34.1). Après une compilation réussie, Filaire garde l'empreinte de tout ce qu'elle a lu : le code généré, les blocs C++ du projet, le compilateur, ses options. Tant que rien de cela ne change, F5 lance l'exécutable tel qu'il est, sans repasser par le compilateur : la console dit « Déjà compilé, rien n'a changé depuis », et le programme démarre aussitôt. Un bloc déplacé sans rien changer au programme ne fait rien recompiler non plus. Dès qu'une chose change (le diagramme, un bloc C++, le mode Débogage, le compilateur), la compilation se fait comme avant.
- **Lié au compilateur et à sa cible** (0.34.1). L'empreinte compte le compilateur, sa version et le processeur pour lequel il compile. Un dossier de projet partagé entre deux machines, un PC ARM et un PC Intel par exemple, est recompilé sur chacune : l'exécutable de l'une n'est pas lancé sur l'autre. « filaire toolchains » dit la cible de chaque compilateur.
- **Recompiler quand même** (0.34.1) : « Compiler » en tenant Maj, ou Ctrl+Maj+B ; `--rebuild` en ligne de commande. Utile quand un bloc C++ dépend d'un fichier rangé hors du projet, que l'empreinte ne voit pas.
- **Les avertissements restent** (0.34.1) : ce que le compilateur avait signalé sur un bloc y est signalé de même quand on ne recompile pas.
- **« Débogage » vaut tout de suite** (0.34.1) : cocher la case puis lancer aussitôt compile dans ce mode, sans attendre.

- **Une boucle For aux tours parallèles** (0.34) : dans ses propriétés, ou par un clic droit sur son bord, « Exécuter les tours en parallèle ». Ses tours s'exécutent en même temps, sur plusieurs fils d'exécution : autant que le processeur a de cœurs, un par tour (pour des tours qui attendent : huit voies mesurées ensemble), ou un nombre choisi. Un tunnel de sortie indexé range la valeur de chaque tour à sa place, quel que soit l'ordre où ils finissent ; un tunnel ordinaire garde celle du dernier tour. Elle se dessine comme une pile de feuilles, et son onglet le dit.
- **Ce que les tours se partagent** (0.34) : une variable écrite dans la boucle est partagée entre ses tours, et l'analyse prévient quand ce qu'ils y écrivent peut se mêler ; une section exclusive, ou un compteur atomique, fait un cumul sans rien perdre. Pas de registre à décalage : un tour n'attend pas le précédent, et l'analyse le dit. Une erreur levée par un tour empêche d'en commencer d'autres, puis reprend son chemin.
- **Des verrous lecteurs-écrivain** (0.34) : plusieurs tâches le tiennent ensemble pour lire, une seule pour écrire. Câblé sur une section exclusive, il en fait une **section de lecture** ou **d'écriture**, au choix dans ses propriétés, et son onglet le dit. Un écrivain qui attend passe avant les lecteurs qui arrivent ; un lecteur qui demande l'écriture reçoit une erreur, au lieu de s'attendre lui-même. Pour une donnée lue souvent et changée rarement : une configuration, une table d'étalonnage.
- **Des compteurs atomiques** (0.34) : un entier que plusieurs tâches changent sans verrou et sans rien perdre. Ajouter, lire, écrire, « Remplacer si égal » (une seule tâche réussit : de quoi n'agir qu'une fois), garder le plus grand ou le plus petit ; et **attendre** qu'il atteigne une valeur, ou qu'il y retombe : « quatre tâches prêtes », « plus rien en cours ».
- **Un programme qui se bloque le dit** (0.34), au lieu d'attendre pour toujours. Deux tâches qui s'attendent l'une l'autre par leurs verrous, c'est un interblocage ; quand plus aucun fil d'exécution ne peut en réveiller un autre (une file que personne ne ferme, une barrière où il manque un participant), c'est un blocage complet. Les attentes en cause lèvent une erreur de code −9 qui dit qui attend quoi, et où : « la tâche « Traitement » attend un élément de la file d'attente « mesures » (VI « Main », bloc c3) ». Une gestion d'erreur l'attrape, ce qui laisse fermer un instrument ou couper une alimentation.
- **Des tâches qui portent un nom** (0.34) : dans ses propriétés, une tâche reçoit un nom, qui se lit sur son onglet et la désigne dans ces messages.
- **Treize blocs de plus** (0.34) dans la famille Synchronisation, qui en compte trente-sept, en huit groupes ; deux types de plus pour les variables, les globales, les entrées et les sorties des sous-VI. Sur le cadenas d'une section, le clic droit propose d'obtenir un verrou, un verrou lecteurs-écrivain ou un sémaphore.
- **Dans le C++** (0.34) : `flrt::parallel_for(n, fils, nom, [&](const int32_t i) { … })`, `flrt::Slots<T>` pour les cases d'un tunnel indexé, `flrt::RwLock`, `flrt::Counter` (un `std::atomic<int32_t>`), et une tâche nommée, `flrt::Task t("la tâche « Acquisition »", [&] { … })`. Le verrou des variables partagées et les verrous de `fl_sync.h` savent désormais qui les tient et qui les attend.
- **Un exemple, `DemoParallele`** (0.34) : une mesure par voie, toutes les voies en même temps. Huit mesures de 150 ms durent 150 ms ; le tunnel indexé les rend dans l'ordre des voies, un compteur atomique compte celles qui sortent de la tolérance.

- **Une famille « Synchronisation »** (0.33), entre Temps et Erreurs dans le menu de pose : vingt-quatre blocs, en six groupes (files d'attente, notificateurs, verrous, sémaphores, barrières, arrêt des tâches), pour que des tâches se passent des valeurs, s'attendent, se partagent une ressource et s'arrêtent proprement. Leurs objets se relient par un fil à trait double fin, de la couleur de leur type.
- **Des files d'attente** (0.33) : « Obtenir une file d'attente », dont les éléments ont le type de la valeur qu'on lui câble (un flottant, une chaîne, un tableau…), avec une taille maximale ou sans limite ; déposer, à la fin ou en tête ; retirer ou consulter, avec un délai ; l'état, vider, fermer. Une file fermée ne prend plus rien, et dit « fermée ? » une fois vide : le consommateur sait qu'il peut s'arrêter. C'est le producteur et le consommateur de LabVIEW.
- **Des notificateurs** (0.33) : la dernière valeur envoyée, que reçoivent toutes les tâches qui l'attendent, chacune une fois ; « Dernière notification » la relit sans attendre.
- **Des verrous** (mutex), **des sémaphores** et **des barrières** (0.33). Un verrou est tenu par une seule tâche, qui peut le reprendre, et que seule elle peut rendre ; une tâche qui finit en le tenant le rend d'elle-même. Un sémaphore compte des places, que n'importe quelle tâche peut rendre : il limite l'accès à une ressource, ou sert de signal. Une barrière fait s'attendre N tâches, qui repartent ensemble ; « dernier arrivé ? » désigne celle qui fait ce qui est commun.
- **L'arrêt d'une tâche** (0.33) : une tâche a désormais une borne ■, où se câble un jeton d'arrêt. « Demander l'arrêt » fait finir leur tour aux boucles While et cadencées de la tâche, sous-VI compris, et tourner court ses attentes (« Attendre », une file, un notificateur, un verrou, une barrière) ; « Arrêt demandé ? » le dit à une boucle For. Une tâche lancée par une tâche prend son jeton. Un projet sans jeton d'arrêt n'en paie rien.
- **La section exclusive** (0.33), une structure de plus (Structures, groupe Exécution, et « Placer dans ») : son contenu s'exécute sous un verrou, rendu à sa fin même sur une erreur. Sans rien sur sa borne de verrou, c'est celui des variables partagées : `compteur = compteur + 1`, entre deux tâches, ne perd plus rien, et l'analyse ne le signale plus. Un verrou câblé n'exclut que les sections de ce verrou ; un sémaphore limite le nombre de tâches à la fois. L'analyse refuse une tâche lancée depuis une section, et signale une attente sous le verrou commun.
- **Des objets nommés** (0.33) : chaque « Obtenir » a une entrée « nom », facultative. Avec un nom, il rend l'objet de ce nom s'il existe, n'importe où dans le programme, et le crée sinon ; l'objet vit jusqu'à la fin du programme. Un sous-VI peut créer la file « mesures », un autre la retrouver sans fil. Le nom figure dans les messages d'erreur (code −8), avec le VI et le bloc.
- **Des références comme les autres valeurs** (0.33) : une file, un verrou, un jeton vont dans une variable, une globale, une entrée ou une sortie de sous-VI, et toutes leurs copies désignent le même objet. Un clic droit sur une broche qui en attend une propose le bloc « Obtenir » qui la crée ; les éléments d'une file se choisissent dans les propriétés d'une variable et sur la page des globales. Une référence ne va ni sur un bloc générique, ni dans un tableau.
- **Sans tâche aussi** (0.33) : une file ou un sémaphore servent dans un programme d'un seul fil d'exécution ; une attente sans fin qui ne pourrait jamais aboutir y lève une erreur au lieu de bloquer le programme.
- **Dans le C++** (0.33), `fl_sync.h` : `flrt::Queue<T>`, `flrt::Notifier<T>`, `flrt::Mutex`, `flrt::Semaphore`, `flrt::Barrier` et `flrt::StopToken`, des poignées que l'on copie à peu de frais ; une section exclusive est un bloc `{ … }` qui tient un `flrt::Guard` ou un `flrt::Hold` ; une tâche à jeton s'écrit `flrt::Task t(jeton, [&] { … })`.
- **Un exemple, `DemoSynchro`** (0.33) : une acquisition, un traitement et un affichage, chacun dans sa tâche. Une file porte les mesures ; un jeton arrête l'acquisition et l'affichage au bout de la durée choisie ; l'acquisition ferme alors la file, que le traitement vide avant de s'arrêter ; une section exclusive garde ensemble la somme et le nombre des mesures.

- **Des fichiers JSON** (0.32), dans la famille Fichiers, groupe « Fichiers JSON » : « Lire une valeur JSON », du type de la valeur par défaut qu'on lui câble (une chaîne, un flottant, un entier, un booléen, ou un tableau d'une ou deux dimensions de l'un d'eux), qui dit si la valeur a été trouvée ; « Écrire une valeur JSON », qui crée ce qui manque sur le chemin ; « Clés JSON », « Examiner une valeur JSON » (sa nature et sa taille) et « Supprimer une valeur JSON ». Comme les blocs INI, chacun prend le chemin du fichier, sans référence à ouvrir ni à fermer.
- **Un emplacement désigne une valeur** (0.32) : `banc.voies[2].gain`, des noms séparés par des points et des indices entre crochets, comptés depuis 0, ou la forme normalisée JSON Pointer, `/banc/voies/2/gain`.
- **Un fichier changé sans être remis en forme** (0.32) : seule la valeur écrite change. L'indentation, l'ordre des membres, l'écriture des autres nombres (`2.50` reste `2.50`), les fins de ligne et l'encodage restent ceux du fichier ; un membre ou un élément ajouté s'écrit comme ses voisins.
- **Des textes JSON** (0.32), groupe « Texte JSON » : les mêmes opérations sur un texte, celui d'une réponse reçue ou d'un message que l'on compose valeur par valeur, et « Mettre en forme un JSON », sur une ligne ou une valeur par ligne. Les requêtes web de la 0.36 en liront les réponses.
- **Un exemple, `DemoJson`** (0.32) : les réglages d'un banc lus dans un fichier JSON, un compteur de lancements tenu dans le même fichier, des mesures écrites dans un autre, et une réponse reçue lue en texte JSON.
- **Pour vos propres blocs** (0.32), la clé `plain` : des broches génériques qui prennent une valeur simple ou un tableau d'une ou deux dimensions, et refusent le reste avec un message clair.
- **Les décisions du 14 décembre sur les macros dessinées** (0.32), ajoutées à l'étude (`docs/macros-dessinees.md`) : un VI générique, pour plusieurs types et qui sait d'où il est appelé, sans structure par type dans une première version, après les communications.

- **Un éditeur de code** (0.31), pour le corps des macros et pour le nœud de code C++. Le texte est coloré : les mots du langage, les types, les nombres, les chaînes, les commentaires, les directives, et ce que le texte nomme, chacun de sa couleur (les paramètres d'une macro-fonction et les broches d'un nœud de code, les macros du projet et du VI, la bibliothèque standard). La parenthèse, le crochet ou l'accolade qui répondent à celle du curseur s'éclairent. Entrée garde le retrait de la ligne, et l'augmente après une parenthèse ou une accolade ouvrantes ; Ctrl+] et Ctrl+[ décalent les lignes choisies.
- **Une complétion qui s'ouvre d'elle-même** (0.31), dès la deuxième lettre d'un nom ou après `std::` ; Ctrl+Espace l'ouvre partout. Elle propose d'abord les paramètres ou les broches, puis les macros du projet et du VI, celles que le compilateur et Filaire définissent (`FL_DEBUG`, `__LINE__`…), les mots du C++ et les fonctions courantes de sa bibliothèque, chacun avec ce qu'il est. Entrée ou Tab insère : une macro-fonction ou une fonction vient avec ses parenthèses, et « ) » passe sur celle qui a été posée. Entre les parenthèses d'un appel, une bulle rappelle ses paramètres, celui qu'on écrit en gras.
- **Le texte contrôlé à mesure qu'on l'écrit** (0.31). Sous le champ s'affichent les fautes (une parenthèse sans sa jumelle, une chaîne qui n'est pas fermée, une macro appelée avec trop ou trop peu d'arguments), les pièges (un paramètre ou un corps sans parenthèses, avec ce que donnerait l'appel : « CARRE(a + 1) donnerait a + 1 * a + 1 » ; un « ; » au bout d'une valeur ; un `break` hors d'une boucle ; un nom qui ressemble à celui d'une macro) et les remarques (un argument évalué deux fois). Le texte est souligné à l'endroit dit ; un clic sur la remarque y mène.
- **L'essai d'une macro-fonction** (0.31), sous son corps : un appel à écrire, et ce qu'il devient, à mesure qu'on écrit l'appel ou le corps, avec les macros que le préprocesseur voit à cet endroit. « Débogage » les lit comme en mode Débogage, pour toute la page. Une macro simple qui en nomme d'autres montre sa valeur dépliée : `DOUBLE_SEUIL`, qui vaut `SEUIL * 2`, se déplie en `4 * 2`.
- **Le nœud de code coloré** (0.31) sur le diagramme, et le même éditeur quand on l'ouvre, ses fautes sous le nœud. L'onglet « Code C++ » colore de même le code généré.
- **Des fichiers INI** (0.31), dans la famille Fichiers, groupe « Fichiers INI » : « Lire une clé INI », du type de la valeur par défaut qu'on lui câble (une chaîne, un flottant, un entier, un booléen), qui dit si la clé a été trouvée ; « Écrire une clé INI », qui ne change que la ligne de la clé et garde les commentaires, l'ordre des lignes, les fins de ligne et l'encodage du fichier ; « Lister les sections INI » et « Lister les clés INI » ; « Supprimer une clé INI » et « Supprimer une section INI ». C'est ce que font les « Configuration File VIs » de LabVIEW, sans référence à ouvrir ni à fermer : chaque bloc prend le chemin du fichier.
- **Un exemple, `DemoReglages`** (0.31) : les réglages d'un banc lus dans un fichier INI rangé avec le projet, chacun avec sa valeur par défaut, et un compteur de lancements tenu dans le même fichier.
- **Une étude des macros dessinées** (0.31), `docs/macros-dessinees.md` : ce qu'une macro apporte, ce que LabVIEW fait à la place (VI malléables, VI en ligne), trois façons de le faire dans Filaire, ce que je recommande, et quatre questions avant de commencer.

- **Des instruments** (0.30), par le bouton « Instruments » de la barre d'outils : une fenêtre à deux onglets, la bibliothèque des profils et la console. Elle reprend, retravaillée, la version de la bibliothèque et de la console faite avec ChatGPT à partir de la 0.27 : ses profils, sa console, ses blocs et ses essais. Un VI fait avec elle s'ouvre tel quel (les blocs gardent leurs identifiants et leurs broches).
- **La bibliothèque** (0.30) : un profil par instrument, la liste de ses commandes, rangées par catégorie, avec leurs paramètres, la réponse attendue, la source et ce qu'on en sait (générique, documentée par le constructeur, à vérifier, essayée sur l'instrument). Quatre profils intégrés : un catalogue SCPI générique, le générateur FeelTech FY6900, le multimètre OWON XDM2041, l'oscilloscope Metrix DOX2040 (relu sur son manuel de commande à distance). On cherche une commande, on règle ses paramètres, et on la pose dans le VI affiché (le bloc qui l'envoie, une constante, ou un « Formater » dont les entrées sont les paramètres), on la copie (en C++ aussi), ou on l'essaie dans la console. Les profils personnels se créent, se dupliquent, s'importent et s'exportent en JSON ; ils sont rangés dans le workspace, `.instruments.json`.
- **La console** (0.30) : une session ouverte depuis l'éditeur, sur un port série (COM3, /dev/ttyUSB0), une adresse TCP (une IP ou un nom, le port 5025 des instruments SCPI) ou une ressource VISA, que « Chercher » liste. On interroge, écrit, lit, attend un acquittement, demande un bloc binaire, vide l'entrée ; le journal montre ce qui part et ce qui revient, en texte et en hexadécimal, et ↑ rappelle les commandes déjà envoyées. La session reste ouverte quand la fenêtre se ferme, jusqu'à « Déconnecter ».
- **Une famille « Instruments »** (0.30) de douze blocs, dans le menu de pose : ouvrir et fermer une session, savoir si elle est ouverte, vider l'entrée ; écrire, interroger, lire, attendre un acquittement, interroger avec une réponse binaire ; lister les ports série et les ressources VISA. (« Octets en nombres », son treizième bloc, est depuis la 0.35 dans la famille Liaisons, groupe « Octets ».) Les blocs se relient par un fil turquoise, la session d'instrument ; un bloc qui envoie une commande la montre sous son titre. Une session va dans une variable, une globale, une entrée ou une sortie de sous-VI ; elle ne va pas sur un bloc générique.
- **Les liaisons** (0.30) : le port série et ses réglages (débit jusqu'à 4 Mbauds, bits, parité, stop, contrôle de flux matériel ou logiciel, lignes DTR et RTS), le TCP (nom d'hôte compris, sans attendre d'autres commandes pour envoyer), VISA chargé à la demande, s'il est installé, et ses ports série (ASRL) réglés comme les autres. Un programme qui ne parle à aucun instrument n'en garde rien.
- **Des erreurs qui gardent la session quand elles le peuvent** (0.30, code −7, l'instrument et la commande dans le message) : un délai dépassé la laisse ouverte, et la commande suivante attend d'abord, au plus le délai de la session, une réponse en retard pour la jeter : elle ne passera pas pour la sienne. Une liaison rompue (câble débranché, connexion fermée par l'instrument) ferme la session, et les opérations suivantes le rappellent.
- **Les blocs binaires** (0.30) de la norme IEEE 488.2 (`#42048…`, et `#0`) : une trace d'oscilloscope se lit d'un bloc, même si ses octets contiennent des fins de ligne, et « Octets en nombres » en fait des valeurs (i8 à u32, f32, f64, dans l'un ou l'autre ordre des octets).
- **Une session dans plusieurs tâches** (0.30) : une question et sa réponse se suivent toujours, sans que l'autre tâche s'intercale.
- **Des propriétés plus lisibles** (0.30) : les propriétés d'un bloc peuvent offrir une liste de choix (la liaison, la parité, les terminaisons, le format des octets), et ne se montrer que quand elles servent (le port TCP pour une liaison TCP, le débit pour un port série).
- **Dans le C++** (0.30), une session est un `flrt::InstrumentSession` (`fl_instrument_session.h`) ; les blocs appellent `fl_instrument.h`. Un projet qui parle à un instrument reçoit `instrument_transport.cpp`, la même source que la console de l'éditeur, qui se compile avec lui : `-lws2_32` avec MinGW (MSVC demande ses bibliothèques lui-même), `-ldl` ailleurs, et le `CMakeLists.txt` le dit aussi.
- **Un exemple, `DemoInstruments`** (0.30), et un instrument simulé pour l'essayer sans matériel : `python docs/simulateur_instrument.py`, un multimètre SCPI sur 127.0.0.1:5025 (ou sur un port série virtuel sous Linux, `--serie`).

- **Des tâches** (0.29) : une structure de plus, « Tâche », dans la famille Structures (groupe Exécution) et dans « Placer dans ». Son contenu s'exécute dans un fil à lui, en même temps que le reste du diagramme ; deux traits à gauche la distinguent. Elle part dès que ce qu'elle reçoit est prêt, avant tout autre bloc prêt au même moment, quelle que soit sa place sur la feuille. Ce qui entre par un tunnel y est pris au départ.
- **On l'attend pour lire ce qu'elle rend** (0.29) : ce qui lit l'un de ses tunnels de sortie attend qu'elle ait fini, et le cadre qui la contient l'attend aussi, à sa fin (celle du VI, d'un tour de boucle, d'un cas). Une erreur levée dans la tâche reprend alors son chemin : une gestion d'erreur autour d'elle l'attrape, comme celle d'un bloc ordinaire.
- **Des variables partagées** (0.29) : une variable qu'une tâche lit ou écrit, et autre chose aussi (le reste du VI, une autre tâche), passe par un verrou, et chaque lecture en prend une copie : une chaîne ou un tableau ne se lit jamais à moitié écrit. Une globale l'est dès qu'une tâche y touche, par un sous-VI compris, et que le projet l'écrit quelque part. Les propriétés de la variable le disent.
- **Ce que l'analyse signale** (0.29) : deux tâches qui écrivent une variable que l'une lit puis écrit, `compteur = compteur + 1`, où une écriture peut se perdre. Elle refuse un registre qui travaillerait sur une variable partagée, et les nœuds d'arguments dans une tâche.
- **Une console qui ne mêle pas les lignes** (0.29) : quand le projet a des tâches, l'affichage, la saisie au clavier, l'environnement, l'heure locale et le hasard sont gardés de même. Deux tâches qui affichent écrivent chacune des lignes entières ; une demande et sa réponse vont ensemble. Un projet sans tâche n'en paie rien.
- **Dans le C++** (0.29), une tâche est un `flrt::Task`, dont le corps est une fonction sans nom, `[&] { … }`, et qu'on attend par `join()` ; une variable partagée se lit par `flrt::shared_get(x)` et s'écrit par `flrt::shared_set(x, valeur)`. Le projet se compile avec `-pthread`, et son `CMakeLists.txt` lie `Threads::Threads`.
- **Un exemple, `DemoTaches`** (0.29) : deux voies d'un banc relevées en même temps, chacune dans sa tâche. Chaque voie fait ses mesures, une par période, et rend leur moyenne : le programme dure le temps d'une voie, pas de deux.

- **Une page des macros pour chaque VI** (0.28) : clic droit sur un VI dans l'arborescence, « Macros du VI », ou ses propriétés (un clic sur le fond du diagramme), « Ouvrir les macros du VI ». C'est la page des macros du projet, à côté de l'onglet du VI : ses macros s'enregistrent avec lui (Ctrl+S, depuis la page même) et s'annulent avec lui (Ctrl+Z), et l'onglet « Code C++ » y montre le fichier du VI, ses macros en tête.
- **Des directives sur les pages des macros** (0.28) : `#ifdef`, `#ifndef`, `#if`, `#elif`, `#else`, `#endif`, `#undef` et `#error`, par « Ajouter une directive ▾ » ou le menu « ⋯ » d'une ligne, qui insère dessous, entoure la ligne d'une condition, monte, descend, retire une condition avec ou sans son contenu. Ce qu'entoure une condition est décalé et relié par un filet ; la colonne « Compilée » dit, d'après la vérification, si chaque ligne compte toujours, jamais, ou selon le mode Débogage (`FL_DEBUG` est défini avant la première ligne). Une macro vaut ainsi 4 sur le banc simulé et 16 sur le banc réel, et un `#error` arrête la compilation d'une configuration interdite.
- **Des macros-fonctions** (0.28) : `CARRE(x)`, `PLUS_GRAND(a, b)`, leurs paramètres et leur corps, sur une ou plusieurs lignes (Filaire écrit lui-même les `\` de fin de ligne). `#x` fait une chaîne du paramètre x, `a##b` colle deux morceaux en un nom. Une case en fait une instruction, écrite `do { … } while (0)`, qui se suit d'un point-virgule comme une autre. `...` en dernier paramètre la rend variadique : `__VA_ARGS__` y désigne les arguments en plus, et `__VA_OPT__(,)` n'écrit la virgule que s'il y en a (C++20). Elles servent d'abord dans un nœud de code C++.
- **« Appeler une macro »** (0.28), dans la famille Constantes : une macro-fonction vue comme un bloc, une entrée par paramètre, de 0 à 16 pour « ... » (sa poignée, son menu, ses propriétés). Il rend une valeur du type de sa première entrée, ou du type que la page des macros lui donne (« Son appel rend »), ou rien pour une instruction : `const int32_t plus_grand_n3 = PLUS_GRAND(a, b);`, `TRACER(titre, x);`. Le chevron de son titre choisit une autre macro.
- **#ifdef, #ifndef et #if dans le menu de pose** (0.28), parmi les structures (le groupe « Compilation conditionnelle »), et dans « Placer dans » : la désactivation selon une condition de la 0.25, posée avec sa directive. La macro testée, ou la condition, se saisit aussitôt.
- **Ctrl+Espace dans un nœud de code C++** (0.28) propose ce que le code peut nommer : ses broches, les macros et les macros-fonctions du projet et du VI, `FL_DEBUG`. La liste suit ce que l'on tape ; Entrée ou Tab insère, une macro-fonction avec ses parenthèses, le curseur entre elles.
- **La norme du C++ d'un projet** (0.28) : C++17, comme avant, ou C++20, dans le menu du projet (« Norme du C++ ») ou dans les propriétés de sa page des macros. Elle passe au compilateur (`-std=c++20`, `/std:c++20`) et au `CMakeLists.txt` ; MSVC reçoit son préprocesseur conforme (`/Zc:preprocessor`) dès qu'une macro est variadique.
- **Des macros vérifiées ligne par ligne** (0.28) : un paramètre en double ou mal placé, un `#` qui ne précède pas un paramètre, un `##` au bord du corps, `__VA_ARGS__` hors d'une macro variadique, `__VA_OPT__` en C++17, un `//` qui emporterait la suite d'un corps de plusieurs lignes, un `#else` sans `#if`, un `#if` sans `#endif`, une condition qui ne se lit pas, une macro définie deux fois sur un même chemin de compilation. Chaque faute est attachée à sa ligne, marquée sur la page ; un clic dans l'onglet Erreurs y mène.
- **Les blocs booléens dessinés en portes logiques, par défaut** (0.28) : Et, Ou, Non… ont désormais la forme de leur porte dès la première ouverture. « Dessiner les blocs booléens avec leur symbole », dans le menu d'un bloc booléen ou du workspace, les rend à leurs pastilles ; un workspace qui l'avait choisi les garde.

- **Une famille « Signal »** (0.27), après Analyse dans le menu de pose : vingt blocs de traitement du signal, en C++ sans dépendance (`fl_signal.h`), dont les résultats sont comparés à ceux de numpy et de scipy.
- **Signaux de test** (0.27) : Sinusoïde, Signal carré (son rapport cyclique), Signal triangulaire et Dents de scie, pris à une fréquence d'échantillonnage fe, la phase en degrés ; Bruit blanc gaussien et Bruit blanc uniforme, dont une graine redonne toujours la même suite, quel que soit le compilateur.
- **Fourier et spectre** (0.27) : la Transformée de Fourier et son inverse, rapides pour toutes les tailles ; Fenêtrer (Hann, Hamming, Blackman, Flat top, Rectangulaire, le gain corrigé), dont l'entrée « fenêtre » propose les cinq fenêtres à la constante qu'on y crée ; le Spectre d'amplitude d'un signal réel ; la Fréquence dominante, qui mesure la fréquence et l'amplitude d'une sinusoïde au millième de raie près, même entre deux raies.
- **Filtres** (0.27) : passe-bas, passe-haut, passe-bande et coupe-bande de Butterworth, de l'ordre 1 à 10, causaux comme une chaîne d'acquisition ou sans déphasage, appliqués dans les deux sens ; Moyenne glissante, Filtre médian (contre les pics isolés), Retirer la tendance.
- **Convolution et corrélation** (0.27) : la Convolution complète, un filtre à réponse impulsionnelle finie par exemple, et la Corrélation croisée, avec le décalage de son plus haut pic : le retard d'un signal sur un autre. Les grandes suites passent par la transformée de Fourier.
- **Des erreurs qui disent quoi** (0.27) : une fréquence d'échantillonnage qui n'est pas positive, une coupure hors de 0 à fe / 2, un ordre hors de 1 à 10, une fenêtre inconnue, une largeur de filtre médian paire lèvent une erreur de code −4, dont le message cite le bloc et la valeur en cause.
- **Un R² juste pour des ordonnées constantes** (0.27) : l'ajustement polynomial de valeurs toutes égales rendait en 0.26 un R² de 0, ses résidus n'étant nuls qu'à l'arrondi près ; il rend 1, comme l'ajustement linéaire.

- **Une famille « Analyse »** (0.26), après Algèbre dans le menu de pose : vingt-quatre blocs pour calculer sur des mesures, en C++ sans dépendance (`fl_analysis.h`), dont les résultats sont comparés à ceux de numpy et de scipy.
- **Dérivées et intégrales d'une série** (0.26) : Dérivée à pas constant (différences centrées, comme `numpy.gradient`), Dérivée selon des abscisses (des mesures prises à des instants quelconques), Intégrale par les trapèzes, Intégrale selon des abscisses, Intégrale de Simpson, Intégrale cumulée (d'une vitesse, la position ; d'un courant, la charge), Écarts successifs et Somme cumulée.
- **Champs sur une grille** (0.26) : Gradient, Divergence, Rotationnel et Laplacien d'un champ échantillonné sur une grille régulière, un tableau à deux dimensions ou une matrice : la rangée i est à l'ordonnée i · dy, la colonne j à l'abscisse j · dx.
- **Statistiques** (0.26) : Écart type et variance (sur un échantillon ou sur une population), Médiane, Centile (les quartiles, un seuil à 95 %), Valeur efficace, Histogramme (effectifs et centres des classes), Covariance et corrélation.
- **Interpolation et ajustement** (0.26) : Interpoler (une table d'étalonnage), Interpoler par une spline cubique, Ajustement linéaire (pente, ordonnée à l'origine, R²), Ajustement polynomial (ses coefficients et le R²), Évaluer un polynôme, Ajustement exponentiel (y = a · e^(b · x), une charge ou une décharge).
- **Un tableau de x** (0.26) : « Interpoler », « Interpoler par une spline » et « Évaluer un polynôme » acceptent aussi un tableau sur leur entrée x, et rendent le tableau des y ; la courbe ou les coefficients passent entiers. Un bloc du projet `"map": true` y a droit aussi : une entrée déclarée tableau passe telle quelle, la même pour chaque élément.
- **Des erreurs qui disent quoi** (0.26) : un pas nul, des abscisses en désordre (code −4), deux séries de tailles différentes, un champ aux rangées inégales (−5), une droite par des points de même abscisse (−6) lèvent une erreur dont le message cite le calcul et les valeurs en cause ; une gestion d'erreur l'attrape.

- **Une page « Macros » par projet** (0.25), sous « Variables globales » dans l'arborescence : une ligne par `#define`, son nom en capitales, sa valeur (vide pour une macro seulement définie, comme `SIMULATION`), à quoi elle sert, et une case pour la désactiver sans la retirer. Chaque modification part aussitôt dans `macros.json` ; le code les écrit dans `fl_macros.h`, que chaque VI du projet inclut. L'onglet « Code C++ » le montre tel qu'il sera généré.
- **Des macros propres à un VI** (0.25), dans ses propriétés (un clic sur le fond du diagramme), sur leur page depuis la 0.28. Elles sont définies en tête de son fichier, après ses inclusions : lui seul les voit. Elles s'enregistrent avec le VI et se défont par « Annuler ».
- **La compilation conditionnelle** (0.25) : une structure de désactivation peut suivre une **condition** sur les macros, comme elle suit le mode Débogage. `defined(SIMULATION)` devient `#ifdef SIMULATION`, `!defined(TRACE)` `#ifndef TRACE`, et `NB_VOIES > 4 && defined(BANC_B)` un `#if` : le cadre Actif est compilé quand elle est vraie, le cadre Inactif sinon, et les deux restent dans le code, entre `#if` et `#else`. Menu de la structure, « Activer selon une condition (#if)… », ou l'état « Selon une condition » dans ses propriétés. La pastille de la légende montre la directive, et le cadre que la condition écarte est hachuré, d'après les macros du moment. `FL_DEBUG` y est une macro comme une autre : `defined(FL_DEBUG) || defined(BAVARD)`.
- **Valeur d'une macro** (0.25), dans la famille Constantes : un nœud qui lit la valeur d'une macro, un nombre, une chaîne entre guillemets ou un booléen, avec le type de cette valeur. Changer la macro sur sa page change la valeur partout où elle est lue.
- **Des macros vérifiées** (0.25) : un nom mal formé, en double, réservé (`FL_…`, `NAN`…), une valeur sur deux lignes, une condition qui ne se lit pas, une macro qui se cite elle-même, un calcul qui déborde, une variable ou une globale qui s'écrirait comme une macro en C++ : chacun est une erreur, dite là où elle est.

- **Formater**, à la manière de `sprintf` (0.24) : un nœud dont le format mêle du texte et des conversions, `Tension : %.2f V (%s)`. Chaque conversion devient une entrée de son type, et le bloc rend la chaîne. Le format s'écrit sur le bloc même, d'un double-clic sur sa bande, ou dans ses propriétés, qui listent les conversions : `%d`, `%5d`, `%05d`, `%-5d`, `%+d`, `%u`, `%x`, `%X`, `%#x`, `%o`, `%f`, `%.2f`, `%8.3f`, `%e`, `%g`, `%s`, `%-10s`, `%.3s`, `%c`, `%%`, et `\n` ou `\t` dans le texte. Sa description les donne aussi.
- **Afficher selon un format** (0.24), à la manière de `printf`, dans la famille Console : la même chose, écrite sur la sortie standard, sans retour à la ligne ajouté (`\n` dans le format).
- **Lire selon un format** (0.24), à la manière de `sscanf` : chaque conversion du format devient une sortie de son type. Elle reconnaît `%d`, `%i` (qui lit aussi `0x…`), `%x`, `%o`, `%f`, `%s` (un mot), `%c` et `%3c`, `%[a-z]` et `%[^,]` (des jeux de caractères), `%*d` (lire sans ranger) et la largeur (`%5s`). La sortie « lus » dit combien de valeurs ont été lues, et « reste » ce qui suit : `T=%f;H=%d` lit `T=21.5;H=40`.
- **Des formats sûrs** (0.24) : chaque format est vérifié dès qu'on l'écrit. Ce que le C laisse indéfini (`%n`, `%p`, une largeur `*`, `%#d`…) est refusé, chaque conversion reçoit une valeur de son type, et une lecture ne déborde jamais d'une chaîne. Le C++ reste celui qu'on écrirait : `flrt::format("Tension : %.2f V", u)`, `flrt::scan(ligne, "%d;%f", reste, n, x)`.
- **Onze blocs de chaînes de plus** (0.24) : Répéter (une ligne de tirets), Compléter (aligner des nombres en colonne), Insérer, Retirer, Inverser la chaîne, Rechercher depuis la fin, Compter, Égales sans la casse ?, Est un nombre ?, Supprimer les espaces au début, et à la fin.

- **Agrandir une structure n'écarte plus que ce qu'elle recouvrirait** (0.23) : un bloc sur son chemin glisse juste assez pour garder un pas de grille d'écart, et pousse de même ce qui se trouve sur le sien ; le reste ne bouge plus. Jusqu'ici, tout ce qui se trouvait à droite ou au-dessous s'écartait d'autant, même au loin : agrandir une désactivation faisait descendre les blocs de la même colonne. Il en va de même quand une structure grandit d'elle-même (un cadre ajouté à une séquence, un bloc posé près de son bord).
- **« Placer dans › Une désactivation »** (0.23) rejoint les autres structures du menu d'une sélection, à côté de « Désactiver ce code », qui fait de même.
- **Non-et, Non-ou, Non-ou exclusif** (0.23) : trois blocs booléens de plus. Les deux premiers ont, comme « Et » et « Ou », autant d'entrées que l'on veut ; tous s'appliquent aussi à des tableaux de booléens, élément par élément.
- **Les blocs booléens en portes logiques** (0.23, par défaut depuis la 0.28) : Et, Ou, Ou exclusif, Non et les trois nouveaux ont la forme de leur porte (formes ANSI), avec une bulle au bout pour ceux qui nient. Clic droit sur l'un d'eux, ou menu du workspace (⋯), « Dessiner les blocs booléens avec leur symbole » les rend à leur pastille. Le réglage vaut pour tout le workspace et ne change que le dessin.
- **« Afficher » s'étire** (0.23) : sa poignée, son menu ou ses propriétés lui donnent d'autres entrées, chacune de son type. Ses valeurs s'écrivent sur la même ligne, séparées d'une espace : « Tension : », 3.3 et « V » donnent `Tension : 3.3 V`. « Afficher sans retour à la ligne » de même. Avec une seule entrée, le C++ reste celui d'avant.
- **Blocs du projet** (0.23) : `"own": true` donne à une entrée générique son propre type, au lieu du type commun des broches génériques du bloc (chaque exemplaire d'une entrée répétable a le sien) ; `"gate"` donne à un bloc de style opérateur la forme d'une porte logique.

- **Une fonction variadique, au choix** (0.22) : sous la case « Entrée répétable », le champ « Fonction C++ » choisit ce que devient la fonction du VI. « Tableau (std::vector) », la forme des versions précédentes, reste celle par défaut. « Liste variable du C (...) » fait une fonction à la manière de `printf` : `void vi_Somme(double& total, int32_t nombre_valeurs, ...)`, que le VI parcourt avec `va_arg`. « Modèle variadique du C++ (template) » fait un modèle défini dans son en-tête : `template <typename... T> void vi_Somme(double& total, const T&... liste_valeurs)`, dont la liste se déplie une fois en tête du VI et dont le nombre est `sizeof...`. Le diagramme reste le même : c'est l'aide au codage textuel qui change.
- **Trois nœuds d'arguments** (0.22), dans la famille Variables de la palette : « Nombre d'arguments » donne le nombre de valeurs reçues, « Argument suivant » la valeur suivante, une à chaque exécution, et « Écrire l'argument suivant » écrit la sortie répétable suivante. Dans une boucle For dont « Nombre d'arguments » donne le nombre de tours, ils font la boucle d'une fonction variadique écrite à la main. Ils marchent sous les trois formes.
- **Des sorties à la manière de `scanf`** (0.22) : une sortie répétable seule peut, elle aussi, prendre la liste du C (`void vi_Lire(int32_t nombre_resultats, ...)`, appelée `vi_Lire(3, &a, &b, &c)`) ou le modèle (une référence par sortie). Le VI connaît alors le nombre de sorties de l'appel.
- **Correction** (0.22) : un VI à entrée répétable rouvert dans l'éditeur perdait sa case « Entrée répétable », et l'enregistrer la retirait (depuis la 0.18). Elle reste désormais, avec sa forme.

- **VI à sortie répétable** (0.21) : dans les propriétés d'une sortie du VI, la case « Sortie répétable » en fait un tableau dont chaque élément sort par sa propre sortie sur l'appel (« carrés », « carrés 2 », « carrés 3 »…). Avec une entrée répétable, l'appel a une sortie en face de chaque entrée, comme les indices et les éléments d'« Indexer un tableau » : un VI « Carrés » reçoit trois valeurs et rend trois carrés, chacun en face de sa valeur. Seule, elle se règle comme une entrée répétable : la poignée sous le bloc, son menu (« Ajouter une sortie « résultats » ») ou le compteur de ses propriétés, de 1 à 16, deux sur un appel tout juste posé. Au-delà de la taille du tableau que rend le VI, une sortie donne la valeur nulle du type.
- **Dans le C++** (0.21), le VI rend un `std::vector`, et chaque sortie de l'appel en prend l'élément de son rang, sur sa ligne : `const double Carres_s_carres_2 = flrt::at(Carres_s_carres, 1);`. Une sortie d'où ne part aucun fil ne s'écrit pas.

- **La fiche d'un fil** (0.20) : un clic sur un fil montre, dans les propriétés, ce qu'il porte. Son type ; la donnée, c'est-à-dire la sortie ou la variable d'où elle vient, en remontant les tunnels et les registres ; d'où il part et où il arrive ; la conversion qu'il subit à l'arrivée ; les autres destinations de sa source ; et ce qu'il devient dans le C++ généré : le nom de la variable qui porte la valeur, ou l'expression écrite là où elle sert.
- **Un tunnel devient un registre à décalage** (0.20) : clic droit sur un tunnel de boucle, « Remplacer par un registre à décalage ». Les fils restent : ce qui entrait par le tunnel devient la valeur initiale du registre, ce qui sortait lit sa valeur finale. Un tunnel d'entrée et le tunnel de sortie dont la valeur en dépend ne font qu'un registre ; seul, un tunnel d'entrée donne un registre qui reporte sa valeur telle quelle d'un tour à l'autre, jusqu'à ce qu'on câble autre chose à sa droite.
- **Un registre qui travaille sur une variable** (0.20) : plutôt que sur une copie, la boucle lit la variable au début de chaque tour et l'écrit à la fin. Une lecture et une écriture de la variable dans la boucle n'ont plus lieu d'être : le registre les résume, et l'ordre ne dépend plus de leur place. Quand une variable entre dans la boucle par un tunnel, le menu de celui-ci propose « Remplacer par un registre sur « total » » ; un registre se règle aussi par son menu (« Travailler sur « total » elle-même », « Travailler sur une copie », « Travailler sur une variable… ») ou dans les propriétés de la boucle. Dans le C++, c'est la variable elle-même : `total = add_n5;` à la fin du tour, sans copie.

- **La matrice, une classe** (0.19) : « matrice (DBL) » est un type à part entière, `flrt::Matrix` dans le code généré, distinct du tableau à deux dimensions ; son fil est double et brun. « Additionner », « Soustraire », « Multiplier », « Diviser » et « Opposé » calculent sur des matrices comme on l'écrit à la main : `A + B`, `A - B`, `A * B` (le produit matriciel), `A * v` (un vecteur), `k * A`, `A / k`, et `A + k` ajoute k à chaque élément, comme dans MATLAB. Les blocs de la famille Algèbre prennent et rendent des matrices : `A.transposed()`, `A.det()`, `A.inverse()`, `A.solve(b)`.
- **Tableaux et matrices se convertissent** (0.19) : un tableau à deux dimensions câblé sur une entrée de matrice y devient une matrice, une matrice câblée sur une entrée de tableau un tableau, avec le point de conversion habituel ; « Tableau en matrice » et « Matrice en tableau » le font explicitement. Un bloc numérique qui ne fait pas de calcul matriciel (« Sinus », « Racine carrée ») s'applique à chaque élément d'une matrice et rend un tableau. Les diagrammes de la 0.15 à la 0.18 restent bons.
- **Nœuds de propriétés et de méthodes** (0.19) : « Propriétés d'une matrice » a une sortie par propriété choisie (Lignes, Colonnes, Carrée ?, Trace, Déterminant), et s'étire pour en lire davantage ; « Méthode d'une matrice » appelle Transposer, Inverser, Résoudre, Élément, Ligne, Colonne ou En tableau. De même pour un complexe : Partie réelle, Partie imaginaire, Module, Argument ; Conjugué, Puissance. Le code les écrit `m.rows()`, `m.inverse()`, `z.real()`.
- **Variables de type matrice** (0.19), entrées et sorties de VI comprises : la valeur initiale se saisit une rangée par ligne.
- **Correction de la console** (0.19) : deux lignes validées coup sur coup dans le champ de saisie arrivent au programme dans l'ordre. Elles pouvaient s'inverser, et le programme lisait alors la seconde avant la première.

- **VI à entrée répétable** (0.18) : dans les propriétés d'une entrée du VI, la case « Entrée répétable » en fait un tableau dont chaque valeur arrive par sa propre entrée sur l'appel. L'appel s'étire alors comme « Additionner » : la poignée sous le bloc, son menu (« Ajouter une entrée « valeurs » ») ou le compteur de ses propriétés, de 1 à 16 entrées, deux sur un appel tout juste posé. Le VI lit les valeurs reçues dans le tableau. En C++, il reçoit un `std::vector`, et l'appel s'écrit `vi_Somme({a, b, c})`.
- **Un code généré plus léger** (0.18) : un complexe s'écrit `flrt::Complex`, le `std::complex<double>` de la bibliothèque standard sous un nom court ; une constante tableau n'écrit son type qu'une fois, `const std::vector<double> t{1.0, 2.0};`, et des chaînes s'y écrivent sans `std::string` ; une constante matrice s'écrit, depuis la 0.19, `const flrt::Matrix matrix_n3{{1.0, 0.0}, {0.0, 1.0}};`.

- **Nombres complexes** : un type de plus, « Complexe (CDB) », dont le fil est violet. La « Constante complexe » se saisit comme on l'écrit (`1+2i`, `-0,5i`, `3`) ; « i (unité imaginaire) » est dans la famille Constantes. Les blocs numériques qui ont un sens pour un complexe le calculent : Additionner, Soustraire, Multiplier, Diviser, Opposé, Carré, Inverse, Racine carrée, Puissance, Exponentielle, les logarithmes népérien, décimal et en base N, la trigonométrie et les fonctions hyperboliques (Arc tangente (y, x) et Hypoténuse mises à part), Somme des éléments et Moyenne. Un entier ou un flottant câblé avec un complexe en devient un.
- **Le groupe « Complexes »** de la famille Numérique : Re/Im en complexe, Polaire en complexe, Partie réelle, Partie imaginaire, Module, Argument, Conjugué. Sur des tableaux aussi, élément par élément : Re/Im en complexe fait un tableau de complexes de deux tableaux de flottants.
- **Ce qui n'a pas de sens pour un complexe le dit** : « Inférieur ? », « Supérieur ? » et les autres comparaisons d'ordre, « Trier » (les complexes n'ont pas d'ordre), les arrondis, Valeur absolue (c'est « Module »), un indice. Un complexe ne devient pas un réel sans le dire : on prend sa partie réelle ou son module.
- Variables, globales, constantes du projet, entrées et sorties d'un VI peuvent être complexes, et les tableaux aussi ; le programme les écrit `1+2i`, `[1+2i, 3-4i]`. Un projet sans complexe n'en paie rien à la compilation.

- **Comparer deux tableaux en entier** : « Égal ? », « Différent ? », « Inférieur ? », « Inférieur ou égal ? », « Supérieur ? » et « Supérieur ou égal ? » rendent un booléen. Les tableaux se rangent comme les mots du dictionnaire : élément par élément jusqu'au premier qui diffère, et un tableau qui commence comme l'autre est le plus petit. C'est l'ordre de `std::vector` en C++ et le mode « comparer des ensembles » de LabVIEW ; il est maintenant écrit et éprouvé.
- **Égal élément par élément ?** : un nouveau bloc de la famille Comparaison. Deux tableaux, ou un tableau et une valeur, donnent un tableau de booléens, vrai là où les éléments sont égaux, à la taille du plus court. Nombres (entiers et flottants mêlés), chaînes et booléens, matrices comprises.
- **Booléens sur des tableaux** : « Et », « Ou », « Ou exclusif » et « Non » s'appliquent à des tableaux de booléens, élément par élément, comme les blocs numériques depuis la 0.15. Deux nouveaux blocs les résument : « Tous vrais ? » et « Au moins un vrai ? ».
- **Blocs du projet** : `"map": true` admet maintenant des entrées booléennes, des chaînes et des entrées génériques (`any`).
- **Feuille de route** : les fichiers de macros, dessinées avec leurs propres outils, et l'équivalent de `__FILE__`, `__LINE__`, `__FUNCTION__`, `__DATE__` et `__TIME__` pour la gestion d'erreur y sont inscrits (étape 9).

- **Calcul sur des tableaux entiers** : les blocs numériques s'appliquent aussi à un tableau, élément par élément. « Additionner » un tableau et un nombre ajoute le nombre à chaque élément ; deux tableaux s'additionnent élément par élément, à la taille du plus court, comme dans LabVIEW ; une matrice aussi, rangée par rangée. « Sinus », « Racine carrée », « Arrondir » et les autres font de même. La sortie est un tableau de même forme, et son fil s'épaissit.
- **Vecteurs et matrices** : une nouvelle famille, « Algèbre ». Pour les vecteurs : produit scalaire, produit vectoriel, norme, vecteur unitaire, angle entre deux vecteurs. Pour les matrices : constante matrice, produit de matrices, matrice fois vecteur, transposée, matrice identité, dimensions, trace, déterminant, matrice inverse et résolution d'un système A · x = b. Des dimensions qui ne s'accordent pas lèvent une erreur (code −5), une matrice singulière ou un vecteur nul aussi (code −6).

- **Valeurs attendues** : une entrée qui attend certaines valeurs les propose à la constante qu'on y câble. Le sélecteur d'une condition attend les valeurs de ses cas ; l'entrée d'un sous-VI, celles des conditions qu'elle pilote dans ce sous-VI, même par un tunnel ou à travers un autre sous-VI ; l'entrée d'un bloc écrit en C++, celles que sa définition déclare. « Créer une constante » sur une telle entrée pose la constante avec la première valeur et ouvre leur liste ; son chevron ▾, ou un double-clic, la rouvre. Une autre valeur se saisit toujours : la condition l'envoie à son cas par défaut.

- **L'éditeur dans sa fenêtre, sans console** : sous Windows, `filaire.exe` est une application. Lancé d'un double-clic, il ouvre l'éditeur dans une fenêtre à lui, sans onglets ni barre d'adresse, et rien d'autre n'apparaît : ni console, ni onglet de navigateur. La fenêtre est celle de Microsoft Edge, présent sur tout Windows (ou de Chrome), lancé en mode application avec un profil propre à Filaire. Fermer la fenêtre arrête Filaire, et le programme en cours avec lui ; une modification non enregistrée, ou un programme qui tourne, fait d'abord demander confirmation.
- **`filaire-console.exe`** : le même outil, avec sa console, comme jusqu'ici. Il ouvre l'éditeur dans un onglet du navigateur et s'arrête par Ctrl+C ; c'est lui qui sert en ligne de commande (`filaire-console check …`). `build.bat` et `build_msvc.bat` produisent les deux exécutables.
- **Un seul Filaire par workspace** : relancer `filaire.exe` pendant qu'il tourne ouvre une fenêtre de plus sur le même éditeur, au lieu d'un second serveur qui écrirait les mêmes fichiers.
- **Au choix** : `--app` ouvre la fenêtre d'application depuis la console, et sous Linux ou macOS avec Chrome, Chromium ou Edge ; `--navigateur` ouvre un onglet du navigateur par défaut.

- **Câbler au clic** : un clic sur une broche, et le fil suit la souris ; un clic sur l'autre broche le pose. Entre les deux, chaque clic dans le vide pose un **point d'ancrage** par où le fil passera, en y tournant : son tracé se choisit pendant qu'on le tire. Retour arrière retire le dernier point, Échap ou le clic droit abandonnent le fil. Le glisser d'une broche à l'autre reste possible.
- **Se brancher sur un fil** : depuis une entrée, un clic sur un fil existant y branche l'entrée, qui prend la source de ce fil ; le nouveau fil s'en détache à l'endroit cliqué, d'un point de dérivation. Un Ctrl+clic sur un fil (ou « Brancher un fil ici », dans son menu) en fait partir un nouveau. Depuis une sortie, un clic sur un fil lui donne cette source, à partir du point cliqué (0.12.1).
- **Entrée et sortie d'un VI** : une portée de plus pour une variable du VI. Le VI la reçoit, la modifie et la rend : l'appel a une broche de chaque côté, sur la même ligne, et la fonction C++ la reçoit par référence (`std::vector<double>& points`). Des appels mis à la suite se relient par des fils droits. Quand un VI écrit dans une simple entrée, ce que l'appelant ne voit pas, ses propriétés le disent et proposent d'en faire une entrée et sortie. Un sous-VI tiré d'une sélection qui lit et écrit une variable reçoit une entrée et sortie, au lieu d'une entrée et d'une sortie « (sortie) ».
- **Blocs à exemplaires** : « Indexer un tableau » prend plusieurs indices, chacun avec sa sortie en face de lui, et un indice non câblé prend celui qui suit le précédent ; de même « Sous-tableau » et « Sous-chaîne », dont un début non câblé reprend où le morceau précédent s'arrête, « Code d'un caractère », « Tester un bit » et « Extraire un champ », qui découpe un registre en champs accolés, et « Rechercher un élément », qui cherche plusieurs éléments. « Remplacer un élément », « Changer un bit », « Inverser un bit » et « Insérer un champ » font plusieurs remplacements à la suite, « Ajouter un élément » plusieurs ajouts. Le nombre se règle comme celui des entrées d'Additionner : menu, propriétés, poignée.
- **Corrections** : le cadre de sélection ne se dessinait plus pendant qu'on le tirait, même s'il sélectionnait toujours (0.12.0). Un entier affiché en hexadécimal ou en binaire repassait en décimal quand on rouvrait son VI dans l'éditeur, et l'enregistrement le perdait (0.11.0). Un simple clic sur une entrée câblée supprimait son fil sans rien dire : il le décroche maintenant, et le fil suit la souris ; Échap le remet en place, Suppr le supprime.


- **Chaînes** : sous-chaîne, recherche, remplacement, découpage et jonction (une ligne de CSV en un geste), espaces retirés, majuscules et minuscules accents compris, nombre écrit avec ses décimales et la virgule décimale, entier en hexadécimal ou dans une autre base et l'inverse, codes des caractères, fin de ligne et tabulation. « Longueur de chaîne » compte maintenant des caractères, et non plus des octets.
- **Fichiers et chemins** : dossier du projet, de l'exécutable, courant, temporaire, personnel ; construire et découper un chemin, changer l'extension ; lire et écrire un fichier texte ou ses lignes, ajouter une ligne à un journal ; existence, taille, liste d'un dossier selon un motif (`*.csv`), création d'un dossier, copie, déplacement, suppression. Les fichiers d'Excel se lisent tels quels, en UTF-8 comme en Windows-1252, et s'écrivent avec le BOM qu'il attend.
- **Date et heure** : l'horodatage du moment, à la milliseconde ; écrit au format voulu (`%d/%m/%Y %H:%M:%S.%L`, noms des jours et des mois en français) ; décomposé en année, mois, jour… et recomposé.
- **Système** : les arguments donnés au programme, et ses variables d'environnement, lues et modifiées. Sous Windows, arguments et options arrivent en UTF-8, accents compris.
- **Bits** : et, ou, ou exclusif, non, décalages, rotation ; tester, changer ou inverser un bit, extraire ou insérer un champ, compter les bits à 1 ; assembler et découper des octets.
- **Hexadécimal et binaire** : une constante, une variable ou une globale entière s'affiche en `0x0FFF` ou en `0b0101_1010`, sur le diagramme, dans le C++ généré et à la fin du programme ; un entier se saisit ainsi partout, dans l'éditeur, en option du programme et au clavier.
- **Exemple `DemoJournal`** : un journal de mesures en CSV, horodaté, relu à la fin.

- **Sous-VI à partir d'une sélection** : on sélectionne des blocs, clic droit, « Créer un sous-VI à partir de la sélection… ». Ils partent dans un nouveau VI et un appel prend leur place ; les fils coupés deviennent ses entrées et ses sorties, les variables qu'ils lisent ou écrivent le suivent. Ce que l'opération changerait au programme est refusé ou annoncé, jamais passé sous silence.
- **Nœud de code C++** : un bloc dont on écrit le corps sur le diagramme. Ses broches, que l'on ajoute, nomme et type à la main, sont les variables du code : il lit ses entrées, il range ce qu'il rend dans ses sorties.
- **Erreurs du compilateur rendues aux blocs** : quand g++, clang++ ou MSVC refuse une ligne, l'erreur s'affiche sur le bloc d'où vient cette ligne, dans la liste des erreurs, et, pour un nœud de code, sur la ligne de son texte.
- **Fils et structures** : un fil relâché sur le bord d'une structure y pose un tunnel ; un fil tiré d'un bloc à un autre en passant dans une structure la traverse, et ce qui le reçoit attend qu'elle ait fini ; celui qui la contourne passe derrière elle, estompé. La valeur qui traverse une boucle se prend à son entrée : elle en sort même si la boucle ne fait aucun tour.
- **Console interactive** : des blocs demandent un texte, un nombre, un entier, oui ou non ; d'autres lancent une commande du système et rendent ce qu'elle écrit. Sous la console de l'éditeur, un champ envoie au programme en cours ce que l'on y saisit.
- **Mathématiques** : arc sinus, arc cosinus, arc tangente, fonctions hyperboliques et leurs inverses, logarithme en base N et en base 2, racine cubique et n-ième, hypoténuse, degrés et radians, signe, limiter, « pas un nombre ? ».
- **Menu des onglets** : clic droit sur un onglet pour le fermer, fermer les autres, ceux de droite, tous ; enregistrer ; retrouver son VI dans l'arborescence.
- **Menu de pose par familles** : un clic droit sur la feuille montre une tuile par famille de blocs ; la plaque de la famille s'ouvre à côté et range ses blocs en sous-groupes. La recherche reste en tête, les derniers blocs posés sont à un clic, et le menu se présente aussi en liste repliable.
- **Nombre d'entrées réglable** sur Additionner, Multiplier, Max et min, Et, Ou, Concaténer, Concaténer des tableaux et le nouveau bloc Construire un tableau : par le menu du bloc, ses propriétés, ou une poignée que l'on tire sous le bloc.
- **Remplacer un bloc** par un autre, de sa famille ou non, sans le recâbler ; convertir une boucle While, For ou cadencée en une autre.
- **Workspace et projets gérés depuis l'éditeur** : créer, renommer, dupliquer ou supprimer un projet ou un VI, ajouter un des exemples, importer un projet rangé ailleurs, ouvrir un autre workspace ou en créer un. Chaque ligne de l'arborescence a son menu au clic droit. Rien de ce qui est supprimé n'est effacé : cela part dans la corbeille du workspace.
- Un **projet actif**, en gras dans l'arborescence : c'est lui que compilent et exécutent F5 et Ctrl+B, quel que soit l'onglet affiché. Les sous-VI se rangent sous les VI qui les appellent.
- **Fils déplaçables** : on tire un segment de fil pour choisir par où il passe. Le tracé choisi s'enregistre avec le VI et suit les blocs que l'on déplace.

- Éditeur de diagrammes : palette de blocs, fils colorés selon le type, sélection, annulation, copier-coller, zoom.
- **Variables** : un seul bloc, que l'on met en lecture ou en écriture. Une valeur écrite à un endroit du diagramme se lit à un autre sans tirer de fil ; deux variables de même nom n'en font qu'une. Une variable est locale au VI, entrée ou sortie du VI, ou globale au projet.
- **Variables globales et constantes du projet**, déclarées sur une page à part, dans un fichier à elles : nom, type, valeur initiale, description, et si c'est une constante. Tous les VI du projet s'en servent comme d'une variable locale.
- Boucle While, boucle For, imbriquées librement. Un fil tiré à travers un bord crée son tunnel ; un registre à décalage reporte une valeur d'une itération à la suivante. Une structure se retire en laissant son contenu sur la feuille.
- **Séquence**, à plat ou empilée, qui exécute ses cadres dans l'ordre : un fil tiré d'un cadre vers un cadre suivant y fait passer sa valeur ; **condition** sur un booléen, un entier ou une chaîne, avec autant de cas qu'il en faut et un cas par défaut ; **structure de désactivation**, qui met du code de côté sans le supprimer ou le réserve au mode Débogage.
- **Boucle cadencée** : un tour par période, N tours ou sans fin, avec remise à zéro. La période et N se relisent à chaque tour : une variable les change en cours de route.
- **Erreurs** : le bloc « Lever une erreur » interrompt ce qui s'exécute ; la **gestion d'erreur** l'attrape, avec ses trois cadres « Essayer », « En cas d'erreur » et « Dans tous les cas ». Une erreur que rien n'attrape arrête le programme en l'affichant.
- **Tableaux**, à une ou plusieurs dimensions : fil épais, tunnels indexés qui parcourent un tableau ou en construisent un au fil d'une boucle, une vingtaine de blocs (taille, indexer, trier, somme, moyenne, max et min…).
- Types `DBL` (orange), `I32` (bleu), booléen (vert), chaîne (magenta), et les tableaux de chacun ; conversions numériques automatiques, signalées par un point rouge.
- Vérification en continu : erreurs listées et localisées sur le diagramme, flèche d'exécution brisée tant que le projet n'est pas exécutable.
- Sous-VI : tout VI du projet s'utilise comme un bloc, dont les broches sont ses variables d'entrée et de sortie.
- Blocs personnalisés écrits en C/C++, décrits par un petit fichier JSON.
- Sur le disque, rien de caché : le workspace est un dossier, chaque projet un sous-dossier, chaque VI un fichier JSON.
- Génération d'un `.h` et d'un `.cpp` par VI, d'un `main.cpp` et d'un `CMakeLists.txt` ; compilation avec g++, clang++ ou MSVC ; exécution avec sortie dans la console de l'éditeur.
- Ligne de commande pour vérifier, générer, compiler et exécuter sans interface.

Ce qui n'y est pas encore est listé à la fin, avec la feuille de route.

## Compiler l'outil

Filaire est écrit en C++17, **sans aucune dépendance** : le compilateur dont il a de toute façon besoin pour produire vos exécutables suffit à le construire.

| Système | Commande | Résultat |
| --- | --- | --- |
| Windows, MinGW-w64 (g++ 10 ou plus dans le PATH) | `build.bat` | `filaire.exe`, l'application, et `filaire-console.exe` |
| Windows, Visual Studio | `build_msvc.bat` depuis « x64 Native Tools Command Prompt for VS » | `filaire.exe` et `filaire-console.exe` |
| Linux, macOS | `./build.sh` | `./filaire` |
| Partout, avec CMake | `cmake -S . -B out` puis `cmake --build out` | `out/filaire` (et sous Windows `out/filaire-console`) |

Pour obtenir g++ sous Windows : WinLibs, MSYS2 ou w64devkit conviennent ; la page <https://www.mingw-w64.org/downloads/> les recense. WinLibs et w64devkit se décompressent dans un dossier, sans installation.

**Le dossier `tiers/`.** Il porte SDL3 et Dear ImGui, deux bibliothèques libres dont se sert la fenêtre de bureau d'une vue (« Une fenêtre de bureau, sans navigateur », plus bas) — et elle seule : l'outil n'en dépend pas, ne les embarque pas, et se compile sans elles. Laissez ce dossier à côté de `filaire.exe` : c'est là que la compilation d'un programme à fenêtre de bureau les prend (`FILAIRE_TIERS=<dossier>` en nomme un autre). `tiers/LISEZ-MOI.md` dit d'où elles viennent, leurs versions, et comment refaire ce qui y est compilé.

**GCC et les espaces dans les chemins.** Installez MinGW dans un dossier dont le chemin ne contient pas d'espace : `C:\mingw64` plutôt que `C:\Program Files\mingw64`. Sinon l'édition de liens de GCC échoue avec `ld.exe: cannot find C:/Program` ; c'est un défaut connu de GCC (bogue driver/98175), qui touche n'importe quel programme et pas seulement Filaire. `build.bat` et Filaire le contournent quand Windows fournit un nom court pour le dossier (`C:\PROGRA~1`), en appelant g++ par ce nom court avec `-no-canonical-prefixes` ; un dossier sans espace reste le plus sûr.

**D'une machine à l'autre.** Rien dans Filaire n'est propre à un processeur : c'est du C++17 portable, et son éditeur une page web. Mais un exécutable n'est fait que pour le processeur que vise le compilateur qui l'a produit : `filaire.exe` compilé sur un PC ARM ne démarre pas sur un PC Intel ou AMD (l'inverse fonctionne, par émulation, plus lentement). Sur chaque machine, relancez donc `build.bat` une fois ; il en va de même des exécutables de vos projets, que Filaire recompile de lui-même quand le compilateur ou sa cible ont changé (0.34.1). La carte graphique ne sert pas. Les cœurs du processeur servent deux fois : à compiler vos projets, plusieurs fichiers à la fois (0.35), et aux programmes dont une boucle For exécute ses tours en parallèle.

**État des plateformes.** Tout est compilé et testé sous Linux, sur des processeurs x86-64 (g++ 13 et clang++ 18) et ARM 64 bits (g++ 11). Sous Windows, les versions 0.2, 0.3, 0.6 puis 0.9.0 ont été compilées avec g++ (MinGW-w64) et utilisées avec succès : édition, boucles, tableaux, génération, compilation et exécution, fils à travers les structures, bloc « Exécuter une commande ». La 0.11.0 et la 0.12.0 y ont été compilées de même, sous Windows sur ARM. La 0.13 l'est moins : son application fenêtrée (sous-système Windows, recherche d'Edge dans le registre, fenêtre d'application, journal, boîte d'erreur) n'a été vérifiée ici que par le contrôle de syntaxe des branches Windows, et sa fenêtre avec Chromium sous Linux. Ce que la 0.10 a de propre à un compilateur : la lecture de ses messages d'erreur. Celle de g++ et de clang++ est vérifiée sur leurs vrais messages, sous Linux ; celle de MSVC ne l'est que sur des messages écrits à la main dans son format. Si une erreur de compilation n'arrive pas sur son bloc, la console la montre toujours telle quelle : signalez alors la ligne exacte. Restent à constater sous Windows : la liste des lecteurs dans le choix d'un dossier et l'ouverture d'un dossier dans l'Explorateur, relues mais dont rien ne dit qu'elles ont servi ; la précision d'une boucle cadencée mesurée de l'intérieur du programme (voir les limites) ; qu'un programme qui boucle sans fin disparaît bien quand on ferme Filaire ; et la voie MSVC (`build_msvc.bat`, compilation des projets avec `cl`), jamais essayée.

## Premier lancement

Sous Windows, double-cliquez sur `filaire.exe`. Ailleurs, lancez `./filaire`, ou `./filaire --app` pour une fenêtre d'application.

Filaire crée un dossier `workspace` à l'endroit où il est lancé, y dépose les projets d'exemple, puis ouvre l'éditeur. `filaire.exe` l'ouvre dans sa propre fenêtre, sans console : fermer cette fenêtre arrête Filaire, et le programme en cours d'exécution avec lui. `filaire-console.exe`, et `filaire` hors de Windows, l'ouvrent dans le navigateur (`http://127.0.0.1:8377/`) : la fenêtre de console doit alors rester ouverte, c'est elle qui fait tourner l'outil, et la fermer, ou Ctrl+C, l'arrête. Sans console, ce que Filaire y aurait écrit va dans un journal, `%LOCALAPPDATA%\Filaire\filaire.log`, réécrit à chaque lancement, et une erreur au démarrage s'affiche dans une boîte de dialogue.

Pour travailler dans un autre dossier : le menu « ⋯ » du panneau Workspace (« Ouvrir un autre workspace… », « Nouveau workspace… »), ou `filaire D:\mes_projets` au lancement.

Dans l'éditeur, appuyez sur **F5** : le projet actif, `Demo` au premier lancement, est généré, compilé puis exécuté, et la sortie s'affiche dans la console du bas. Un second F5 le lance sans le recompiler : rien n'a changé (voir « Ne recompiler que ce qui a changé »). **F1**, le « ? » au bout de la barre d'outils ou le menu « Aide » ouvrent l'aide : ses sujets, rangés en cinq groupes, et une recherche. Le « ? » d'une page ou d'une fiche l'ouvre au sujet qui la concerne (0.44) ; les précisions d'un réglage s'affichent au survol de son nom, souligné en pointillé.

![La fenêtre d'aide, ouverte par le « ? » de la page « Types » de DemoHeritage, sur le sujet « Héritage et interfaces » : les sujets rangés par groupes à gauche, la recherche en haut](docs/aide.png)

Chaque VI ouvert a son **onglet**. Un clic droit sur un onglet, qu'il soit affiché ou non, ouvre son menu : « Fermer » (le clic du milieu le fait aussi), « Fermer les autres », « Fermer les onglets à droite », « Fermer les onglets sans modification », « Tout fermer » ; « Enregistrer » ; « Montrer dans l'arborescence », qui déplie le projet et fait clignoter la ligne du VI ; « Ouvrir le dossier du projet ». Les onglets modifiés que l'on s'apprête à fermer demandent une seule confirmation, pour tous : refusée, ils restent ouverts et les autres se ferment.

| Projet d'exemple | Ce qu'il montre |
| --- | --- |
| `Demo` | Un VI principal, un sous-VI, des entrées et des sorties |
| `DemoBlocsCpp` | Des blocs écrits en C++ dans le dossier `blocs` du projet |
| `DemoBoucles` | La charge d'un circuit RC : boucle For, boucle While, condition, registres à décalage, sous-VI appelé dans une boucle |
| `DemoTableaux` | Le contrôle d'une série de mesures : tableau parcouru par une boucle, tableaux construits en sortie, moyenne, sous-VI qui reçoit un tableau |
| `DemoVariables` | Le contrôle d'un lot : une variable relue et réécrite à chaque tour de boucle, deux limites constantes et un compteur de défauts global, partagés avec un sous-VI |
| `DemoSequence` | La séquence de test d'une alimentation : quatre cadres exécutés dans l'ordre, un fil qui passe d'un cadre au suivant, une condition sur une chaîne, une boucle While qui continue tant que sa condition est vraie, une trace réservée au mode Débogage |
| `DemoCadence` | Le relevé d'une tension à intervalles réguliers : une boucle cadencée, une erreur levée quand la tension sort des limites, une gestion d'erreur qui la signale et coupe l'alimentation dans tous les cas |
| `DemoCode` | La moyenne et l'écart type d'une série de mesures, écrits en C++ dans un nœud de code ; un second nœud en tire un verdict |
| `DemoJournal` | Un journal de mesures en CSV : chaque mesure ajoute une ligne horodatée, faite par un sous-VI, puis le programme relit le fichier |
| `DemoTaches` | Deux voies d'un banc relevées en même temps, chacune dans sa tâche : le programme dure le temps d'une voie, pas de deux |
| `DemoInstruments` | Un multimètre SCPI interrogé par TCP, avec l'instrument simulé de `docs/simulateur_instrument.py` |
| `DemoReglages` | Les réglages d'un banc dans un fichier INI, chacun avec sa valeur par défaut, et un compteur de lancements tenu dans le même fichier |
| `DemoJson` | Les mêmes réglages dans un fichier JSON, des mesures écrites dans un autre, et une réponse reçue lue en texte JSON |
| `DemoSynchro` | Une acquisition, un traitement et un affichage, chacun dans sa tâche : une file d'attente entre les deux premiers, un jeton d'arrêt, une section exclusive |
| `DemoParallele` | Une mesure par voie, toutes les voies en même temps : une boucle For aux tours parallèles, un compteur atomique |
| `DemoLiaisons` | Un programme lancé, à qui l'on écrit et que l'on lit ; un appareil simulé qui envoie ses mesures par TCP, reçues dans une file d'attente |
| `DemoWeb` | Un serveur HTTP et son client dans le même programme : une mesure lue en JSON, une consigne envoyée, une adresse inconnue |
| `DemoSsh` | Une commande exécutée sur une autre machine par SSH, l'hôte étant donné en argument : `--hote=pi@192.168.1.20` |
| `DemoClusters` | Les relevés d'un banc, chacun dans un cluster (voie, valeur, unité, limites, verdict), vérifiés par un sous-VI et réunis en un tableau |
| `DemoTrames` | Une trame d'octets contrôlée par une machine à états : une énumération dans un registre, une condition qui a un cas par valeur, une somme sur 8 bits qui reboucle, une commande décodée, un mot de 16 bits |
| `DemoClasses` | Deux capteurs étalonnés mesurent les mêmes valeurs brutes : une classe, son constructeur et son destructeur, une méthode privée, un getter, « Propriétés » |
| `DemoHeritage` | Un voltmètre et un thermocouple relevés par le même VI : une classe de base abstraite, deux classes dérivées, une méthode virtuelle pure redéfinie, « Méthode parente », une interface |
| `DemoSurcharge` | Trois VI « Moyenne » aux entrées différentes, un journal qui écrit un message, un nombre ou un code, un journal de mesures qui ajoute sa surcharge à celles de sa base, deux constructeurs |
| `DemoOperateurs` | Une classe « Vecteur » et ses opérateurs `+`, `-`, `*` (par un nombre, et le produit scalaire), `==` et `<`, appliqués par les blocs de calcul et de comparaison |
| `DemoStatiques` | Un convertisseur fait de membres de classe, des mesures qui se comptent par un attribut de classe, une méthode constante, un journal à instance unique |
| `DemoSysteme` | Ce PC en clair ; sous Windows, l'écran, les fenêtres ouvertes et celle du premier plan ; avec `--simuler=true`, le Bloc-notes où le clavier simulé tape un texte |
| `DemoDll` | La bibliothèque C du système appelée comme des blocs (`msvcrt.dll` sous Windows, `libc.so.6` et `libm.so.6` sous Linux) : une `struct` devenue un cluster, un tampon de sortie, une sortie par pointeur, une chaîne de caractères larges ; la bibliothèque chargée puis déchargée ; une bibliothèque absente, dont l'erreur −14 s'attrape |
| `DemoFichiers` | Un diagramme et des fichiers écrits à la main dans le dossier `code/` : `mesures.cpp`, en C++, dont les fonctions se posent comme des blocs et qui appelle lui-même un VI ; `controle.c`, en C |
| `DemoImage` | Une mire dessinée par un sous-VI, écrite en PNG, en BMP et en JPEG, relue et comparée ; ses contours, une miniature collée dans un coin ; sous Windows, une capture de l'écran |
| `DemoVideo` | Un petit film écrit en AVI, image par image, rouvert, son mouvement mesuré d'une image à l'autre ; s'il y a une caméra, deux secondes filmées |
| `DemoSon` | Un la de 440 Hz écrit en WAV, relu et mesuré (son niveau, sa fréquence) ; une mélodie de deux notes en stéréo ; s'il y a une carte son, la mélodie jouée et le micro enregistré |
| `DemoWifi` | Le modèle de propagation calibré sur des mesures ; une série de mesures lissée ; la distance de trois points d'accès et la position par trilatération ; s'il y a du Wi-Fi, les réseaux visibles et le réseau connecté |
| `DemoBluetooth` | Une balise iBeacon lue dans les données d'une annonce ; la médiane de mesures de son RSSI, sa distance et sa proximité ; s'il y a du Bluetooth, les adaptateurs, les appareils vus, les annonces BLE et les iBeacon parmi elles |
| `DemoGenerique` | Trois VI génériques : « Borner » pour des flottants, des entiers et des flottants simples (depuis un nœud de code), « Verifier » qui dit d'où il est appelé et ce qu'on lui a câblé, « Inverser l'ordre » pour un tableau de chaînes |
| `DemoDictionnaire` | Les dictionnaires sur un banc de test : des mesures corrigées par le gain de leur voie, le message d'un code d'erreur, les mots d'un texte comptés par un sous-VI, des réglages fusionnés, changés, réduits et écrits en JSON |
| `DemoSpecialisation` | Un VI générique, « Formater », qui met une mesure en texte selon son type : une structure de spécialisation, un cadre pour les entiers, les flottants, les booléens, les chaînes, et un cadre par défaut |
| `DemoGatt` | Un cardiofréquencemètre BLE connecté par son nom : ses caractéristiques, son nom et sa batterie lus, dix mesures reçues par notification et décodées, puis la déconnexion |
| `DemoFaceAvant` | La face-avant : « Banc », un banc de mesure simulé qui se pilote pendant qu'il tourne (interrupteur, glissière, liste, boutons armés, voyant, relevés) ; « Convertir », un sous-VI que l'on exécute seul ; le programme du projet, lui, écrit 1,5 V dans trois unités et finit |
| `DemoGraphes` | Les graphes de la face-avant : « Main », une sinusoïde dans du bruit et son spectre, deux signaux (leurs valeurs et leur pas) ; « Oscilloscope », un signal rafraîchi à chaque tour, sa valeur efficace et sa crête sur un graphe déroulant ; « Constellation », un graphe XY orthonormé |
| `DemoVueWeb` | Une vue web : un banc de mesure dont l'IHM est une page écrite à la main (`ihm/principale/index.html`, sa feuille de style, son script), que le programme ouvre dans sa fenêtre à la place de la face-avant ; elle règle la consigne et la tolérance, montre la tension et son voyant, trace la courbe dans un canevas et arrête le programme, par `filaire.js` |
| `DemoVueDessinee` | Une vue web dessinée : le même banc de mesure, dont l'IHM est dessinée dans l'onglet « Vue web » de l'éditeur (`ihm/principale/vue.ihm.json`) — une glissière, des champs, deux boutons, un voyant, un graphe déroulant, une liste, deux cadres — et que le programme dessine lui-même dans sa fenêtre ; `perso.css` et `perso.js` y ajoutent un habillage |
| `DemoGlobalesIHM` | Des variables globales sur une IHM : un banc de mesure dont le VI principal n'a pas une variable. La consigne, la tolérance, la tension, le voyant, le compte des mesures et l'arrêt sont six globales du projet : la vue web les règle et les montre, les sous-VI « Mesurer » et « Juger » les lisent et les écrivent sans que rien passe par leurs broches, et la face-avant de chacun des trois VI les montre quand on l'exécute seul |
| `DemoVueEcrans` | Une vue web à plusieurs écrans : le banc de mesure sur trois écrans — « Réglages », « Mesures », « Relevés » —, que la fenêtre du programme montre un à la fois ; une barre d'écrans, des boutons d'écran (« Précédent », « Suivant », « Commencer les mesures »), et l'entrée « écran », par laquelle le diagramme sait l'écran montré : il ne mesure que sur « Mesures » |
| `DemoTableauDeBord` | Des cadrans, des barres, des interrupteurs : le tableau de bord d'un moteur simulé, dans une fenêtre sombre dessinée dans l'onglet « Vue web » — son régime sur un cadran à aiguille dont la fin de l'arc est rouge, sa vitesse et sa température en grands chiffres, une barre à seuil, un réservoir, un bouton rotatif pour la consigne, un bouton lumineux, un interrupteur à bascule, un voyant carré ; la face-avant de son VI montre les mêmes variables autrement, avec un thermomètre et un interrupteur à levier |
| `DemoEvenements` | La structure d'événements : un compteur dont le diagramme ne relit pas ses commandes, mais attend les gestes. Sa face-avant est l'IHM du programme : « Ajouter » avance le total d'un pas, la glissière règle le pas et son cadre lit la valeur d'avant, « Remettre à zéro », une seconde sans geste fait clignoter « veille », « Quitter » ou la fenêtre fermée finissent la boucle |
| `DemoVueBureau` | Une vue dessinée dans une fenêtre de bureau : le banc de mesure de `DemoVueDessinee`, avec un interrupteur « perturbation » et une barre de plus, que le programme dessine lui-même dans une fenêtre à lui, sans navigateur ni serveur local (SDL3 et Dear ImGui) ; l'icône de la fenêtre est le `favicon.ico` du dossier de la vue. Se compile avec MinGW-w64 ; sous Linux, après `tools/construire-sdl.sh` |
| `DemoVueOnglets` | Un panneau et des onglets dans une vue web : le banc de mesure, rangé — « Réglages », un panneau, garde la consigne et la tolérance sous les yeux ; « Mesures » et « Relevés », deux onglets, se partagent le reste de la fenêtre ; l'entrée « onglet » dit au diagramme celui qu'on regarde : il ne mesure que sur « Mesures » |
| `DemoVueMenus` | Une barre de menus dans une vue web : un compteur que pilotent deux barres — « Fichier », « Compteur », « Aide » en haut ; « Ajouter 1 », « Retirer 1 », « Autres » à gauche, debout. Chaque article choisi écrit son nom dans la variable locale « choix » ; le diagramme le lit, ajoute, retire ou remet à zéro, montre le dernier choix et les compte, puis vide « choix » pour attendre le suivant ; « Quitter » finit le programme |
| `DemoProprietes` | Le nœud « Propriétés » : un voltmètre à deux calibres, dont le diagramme règle lui-même le cadran. Sa face-avant est l'IHM du programme : l'interrupteur « calibre 100 V » fait passer la pleine échelle du cadran de 10 V à 100 V, la glissière « seuil (%) » déplace son repère, le cadran rougit et un texte de la face-avant le dit quand la tension passe le seuil ; un autre nœud relit la pleine échelle, « Quitter » ou la fenêtre fermée finissent la boucle |
| `DemoVueTableur` | Un tableur et un arbre dans une vue web : un devis. L'arbre range le catalogue, dont les branches sont les articles d'un tarif ; « Ajouter au devis » y met celui qu'on a choisi. Trois tableurs : les lignes du devis, un tableau de clusters, et le tarif, un dictionnaire, se règlent case par case ; les montants, que le diagramme calcule, se lisent. Le total est en grands chiffres |
| `DemoRappels` | Les VI de rappel : une alimentation de laboratoire dont aucune commande n'est relue par le diagramme. Sa face-avant est l'IHM du programme : régler « consigne » ou « charge » appelle « Régler », « Marche » et « Arrêt » appellent tous deux « Commuter », « Quitter » appelle « Quitter », qui rend la main à « Exécuter l'IHM », seul bloc d'attente du diagramme principal. Les cadrans, la puissance et le dernier geste sont des variables globales, que ces VI écrivent |
| `DemoGestes` | Des gestes sur un élément : un robot sur un plan. Un clic l'envoie là où l'on clique, un double clic le ramène au centre, les flèches du clavier le déplacent ; le diagramme les attend par une structure d'événements, et un nœud « Propriétés » fait avancer le robot, un pas toutes les trente millisecondes. Sa face-avant est l'IHM du programme, et montre ce que le diagramme a reçu : le dernier geste, la touche, l'endroit visé |
| `DemoMethodes` | Le nœud « Méthode » : un essai et son carnet. Une remarque tapée s'ajoute au carnet, qui montre toujours sa dernière ligne, et le champ se vide en gardant le clavier ; « Nouvel essai » efface le graphe et remet l'amplitude à sa valeur initiale ; « Revenir devant dans 3 s » remet la fenêtre devant les autres, et « Quitter » la ferme. Sa face-avant est l'IHM du programme |
| `DemoCases` | Une case d'un tableur, une branche d'un arbre, que le diagramme attend par une structure d'événements : un contrôle de cotes, dans une vue web. Une mesure tapée dans le relevé ne fait contrôler de nouveau que sa ligne, et la dernière colonne des verdicts le montre ; la case choisie s'écrit en bas ; une pièce de l'arbre n'est lue qu'à sa première ouverture |
| `DemoVoies` | Un nœud « Propriétés », un nœud « Méthode » dont l'élément arrive sur un fil : un banc d'alimentation à huit voies. Une boucle prépare les huit boutons rotatifs, leur nom, leur maximum et le repère de leur tension nominale ; un seul VI de rappel colore celui qu'on tourne, vert près de son repère, rouge ailleurs ; un autre les remet tous à zéro |

Les exemples ne sont déposés d'office que dans le workspace du premier lancement. Ils s'ajoutent ensuite un par un, sous le nom de votre choix : menu « ⋯ » du panneau Workspace, « Ajouter un exemple… ». C'est la façon d'obtenir `DemoCode` dans un workspace créé avant la 0.10, ou une copie neuve d'un exemple que vous avez modifié.

## La fenêtre de l'éditeur : menus, thème, paramètres

*Fait après la 0.62, pas encore dans une version numérotée. Joué dans Chromium, sous Linux ; jamais dans Edge, qui est la fenêtre de `filaire.exe`, ni sous un vrai Windows.*

Votre demande du 26 décembre : « il serait bien également d'améliorer l'interface de l'application (prévoir un dark mode, un menu de paramètres, une interface plus érgonomique, plus proche d'un vrai programme professionnel ». Sur cinq captures de la direction proposée, vous avez choisi « Continuer ainsi ». La fenêtre se lit maintenant de haut en bas : la barre de menus, la barre d'outils, la feuille entre ses trois panneaux, la barre d'état.

![L'éditeur en thème sombre, DemoSequence exécuté. En haut, la barre de menus : le menu « Affichage » est déroulé, ses entrées en vigueur cochées, et son sous-menu « Thème » ouvert sur « Sombre ». Dessous, la barre d'outils à pictogrammes. Sur la feuille, le dernier cadre de la séquence, à 64 %, et le cartouche ; la console ; à droite, la fiche du VI. En bas, la barre d'état : le workspace, le projet actif « exécutable », « Programme terminé », le compilateur, les trois boutons des panneaux, le thème, la version](docs/interface.png)

**La barre de menus** range toutes les commandes, chacune à côté de son raccourci. Aucune n'est nouvelle : ce sont celles des boutons, des clics droits et des touches, qui restent tous. Un menu grise ce qui ne peut pas se faire à cet instant et coche ce qui est en vigueur ; les flèches de côté passent d'un menu au suivant, Échap referme.

| Menu | Ce qu'il range |
| --- | --- |
| Fichier | « Nouveau projet… », « Ajouter un exemple… », « Importer un projet… » ; ouvrir ou créer un workspace, les workspaces récents, le dossier du workspace, la corbeille ; « Enregistrer » (Ctrl+S), « Tout enregistrer » ; fermer l'onglet, tous les onglets ; « Paramètres… » (Ctrl+,) |
| Édition | annuler et rétablir (Ctrl+Z, Ctrl+Y) ; couper, copier, coller, dupliquer ; tout sélectionner, supprimer la sélection — sur le diagramme, ou sur les éléments de la vue quand l'onglet « Vue web » est affiché : s'y ajoutent alors « Mettre devant », « Mettre derrière », « Aligner », « Répartir », « Même taille », « Ordre de tabulation », « Écrans », « Poser les entrées et les sorties », « Créer une variable… » et « Reprendre la page à la main… ». Sur la face-avant d'un VI en mode « Modifier » : tout sélectionner, supprimer la sélection, « Aligner », « Répartir », « Même taille » |
| Affichage | le diagramme ou la face-avant (Ctrl+E), ou les sous-onglets de l'onglet « Vue web » quand il est affiché ; tout le diagramme (F), la taille réelle, agrandir, réduire ; numéroter les blocs (O) ; les trois panneaux, et « La feuille seule » ; le thème ; les blocs booléens en portes logiques ; les VI en liste simple dans l'arborescence |
| Projet | le projet actif, à choisir dans sa liste, puis ce que propose son clic droit dans l'arborescence |
| Exécution | « Exécuter » (F5), « Compiler sans exécuter » (Ctrl+B), « Tout recompiler » (Ctrl+Maj+B), « Arrêter » ; « Exécuter ce VI seul » (Ctrl+R) ; « Aperçu de la vue web, sans compiler » ; le compilateur ; « Débogage » |
| Outils | « Instruments… », « Paramètres… » |
| Aide | l'aide (F1), les raccourcis du clavier, le sujet d'aide de cette fenêtre, « À propos de Filaire » |

**La barre d'outils** garde les commandes de tous les instants, en pictogrammes : enregistrer, annuler, rétablir ; le projet actif, « Exécuter » — le seul bouton à garder son nom —, compiler sans exécuter, arrêter ; le compilateur et la case « Débogage » ; à droite, les instruments, les paramètres (la roue dentée) et l'aide (« ? »). Le nom d'un pictogramme se lit au survol.

**La barre d'état**, en bas, dit où l'on en est : le workspace (un clic ouvre son dossier) ; le projet actif et son état — « exécutable », « compilable » pour une bibliothèque, ou le nombre de ses erreurs, qu'un clic montre ; le dernier message ; le compilateur et son mode, « Optimisé » ou « Débogage » (un clic en change) ; trois boutons qui replient les panneaux ; le thème, qu'un clic fait passer au suivant ; la version.

**Le thème** : clair, sombre, ou « Comme le système » — l'éditeur suit alors le réglage de Windows, et change avec lui sans qu'on le relance. Il se choisit dans « Affichage › Thème », dans les paramètres, ou d'un clic sur son bouton de la barre d'état. Tout l'éditeur le prend : le diagramme, la face-avant et ses graphes, les pages, l'éditeur de code, l'aide, les instruments. Le thème clair est celui d'avant, à la couleur près. **Le thème ne change que l'éditeur** : la fenêtre d'un programme à IHM reste claire, quel que soit le thème dans lequel vous l'avez dessinée — une vue web a le sien, que sa fiche règle (« Une vue web à la place de la face-avant », « Le thème ») —, et l'image qu'on enregistre d'un graphe reste sur fond blanc, pour un document.

**Les panneaux** — les projets et les blocs à gauche, les propriétés à droite, la console en bas — se replient un à un, par le menu « Affichage » ou par la barre d'état ; « La feuille seule » les replie tous, pour un grand diagramme sur un petit écran. La console revient d'elle-même quand une compilation part, ou qu'elle est refusée.

**Les paramètres** (Ctrl+, ; la roue dentée ; « Outils › Paramètres… ») tiennent en quatre rubriques. Un réglage s'applique dès qu'on le change, et dit où il est retenu : « pour vous », « pour ce workspace », ou « sur ce poste ».

![La fenêtre « Paramètres », en thème clair, sur sa rubrique « Apparence » : les trois vignettes du thème, « Clair » choisie ; la police de l'interface ; la grille de la feuille ; les panneaux. Sous le nom de chaque réglage, l'endroit où il est retenu : « pour vous »](docs/parametres.png)

| Rubrique | Réglages | Retenus |
| --- | --- | --- |
| Apparence | le thème ; la police de l'interface, celle des plans (Bahnschrift) ou celle des fenêtres de Windows (Segoe UI) ; la grille de la feuille, qui se cache — les blocs s'alignent sur elle même cachée | pour vous, d'un workspace à l'autre |
| Apparence | les panneaux affichés | sur ce poste |
| Éditeur | les blocs booléens, en portes logiques ou avec leur symbole | pour ce workspace |
| Éditeur | l'arborescence des projets, les sous-VI sous leurs appelants ou en liste simple | sur ce poste |
| Compilation | le compilateur, parmi ceux trouvés sur le poste, et « Rechercher à nouveau » ; le débogage | pour ce workspace |
| À propos | la version, le système, le workspace, le fichier de vos préférences | |

Vos préférences vont dans le fichier que Filaire tenait déjà pour retrouver le dernier workspace : `%APPDATA%\Filaire\filaire.json` sous Windows, `~/.config/filaire/filaire.json` ailleurs. Il se retouche à la main ; une valeur que Filaire ne connaît pas y vaut le réglage d'office. Le compilateur, le débogage et le dessin des blocs booléens restent dans le dossier du workspace, comme avant : ils le suivent d'un poste à l'autre.

**Ce que cela coûte** : la barre de menus et la barre d'état prennent 48 pixels de haut à la feuille. Un diagramme qui y tenait tout juste à 100 % s'ouvre un peu réduit ; « La feuille seule » rend bien davantage.

## Poser, régler et remplacer des blocs

### Le menu de pose

Un clic droit sur un endroit libre de la feuille ouvre le menu de pose ; ce que l'on y choisit vient à cet endroit. Trois chemins mènent à un bloc, du plus court au plus long.

- **Son nom.** Le curseur est déjà dans le champ : quelques lettres, puis Entrée, posent le premier résultat. La recherche regarde le nom d'abord (son début, puis le début d'un mot, puis le reste), ensuite les mots-clés du bloc, le nom de sa famille et celui de son sous-groupe : « timer » trouve la boucle cadencée, « trigo » les fonctions trigonométriques. Les accents ne comptent pas.
- **Les derniers posés.** Sous le champ, les six blocs posés le plus récemment, que ce soit par ce menu ou depuis la palette de gauche.
- **Sa famille.** Une tuile par famille : Variables, Structures, Constantes, Numérique, Comparaison, Booléen, Bits, Chaîne, Tableau, Dictionnaire, Cluster, Énumération, Classe, Algèbre, Analyse, Signal, Console, IHM, Système, Fichiers, Image, Vidéo, Son, Wi-Fi, Bluetooth, Instruments, Liaisons, Web, Temps, Synchronisation, Erreurs, Sous-VI, puis une tuile par catégorie des bibliothèques de blocs du projet. La plaque de la famille s'ouvre à côté des tuiles dès que le pointeur s'attarde sur l'une d'elles, ou au clic ; ses blocs y sont rangés en sous-groupes, et la ligne du bas dit ce que fait le bloc survolé. Un clic sur un bloc le pose.

Les deux boutons à droite du champ choisissent la présentation : **tuiles**, ou **liste repliable**, une section par famille. Le choix, et les sections dépliées, se retiennent d'une fois sur l'autre.

Tout se fait aussi au clavier : les flèches déplacent un repère sur les tuiles et les blocs, Entrée ouvre une famille ou pose le bloc, Échap revient d'un pas (la plaque, puis le texte cherché, puis le menu).

![Le menu de pose : les tuiles des familles et la plaque « Numérique »](docs/menu.png)

La palette de la colonne de gauche range les blocs de la même façon ; on y prend un bloc en le glissant sur la feuille.

### Nombre d'entrées d'un bloc

Ces blocs acceptent autant d'entrées qu'on leur en donne, de 2 à 17 (de 1 à 16 pour Construire un tableau, Afficher et Afficher sans retour à la ligne) : **Additionner**, **Multiplier**, **Max et min**, **Et**, **Ou**, **Non-et**, **Non-ou**, **Concaténer**, **Concaténer des tableaux**, **Construire un tableau**, **Construire un chemin**, **Afficher** et **Afficher sans retour à la ligne**. Plus besoin d'en mettre plusieurs en cascade. Les entrées d'« Afficher » ont chacune leur type : une chaîne, puis un nombre, puis un tableau (0.23). Trois façons de régler ce nombre :

- le menu du bloc (clic droit) : « Ajouter une entrée », « Retirer la dernière entrée » ;
- ses propriétés : le compteur « Nombre d'entrées » ;
- la **poignée** au milieu de son bord du bas, visible quand le pointeur est sur le bloc : on la tire vers le bas pour ajouter des entrées, vers le haut pour en retirer.

Les entrées s'ajoutent et se retirent par le bas. Retirer une entrée câblée emporte son fil, et l'éditeur le dit ; Annuler rend l'un et l'autre. Chaque entrée doit être câblée, comme sur tout bloc.

En C++, le bloc reste une seule ligne : `const double add_n4 = a + b + c + d;`, `std::max<double>({a, b, c})`, `std::vector<int32_t>{a, b, c}`, `flrt::print(titre, mesure, unite);`.

### Blocs à exemplaires

D'autres blocs se répètent par **exemplaires** : un exemplaire, ce sont quelques entrées et, le cas échéant, leur sortie, qui se rangent sur le bloc les unes sous les autres. Le nombre se règle de la même façon, par le menu (« Ajouter un indice », « Retirer le dernier champ »…), le compteur des propriétés ou la poignée, qui ajoute un exemplaire toutes les 20 px par entrée qu'il compte.

| Bloc | Un exemplaire | Non câblé, à partir du deuxième |
| --- | --- | --- |
| Indexer un tableau | un indice et son élément, en face | l'indice qui suit le précédent |
| Sous-tableau, Sous-chaîne | un début, une longueur et le morceau | le début reprend où le morceau précédent s'arrête |
| Code d'un caractère | une position et son code | la position qui suit |
| Tester un bit | une position et son bit | la position qui suit |
| Extraire un champ | une position, une largeur et le champ | la position reprend où le champ précédent finit |
| Rechercher un élément | un élément et son indice | (l'élément doit être câblé) |
| Remplacer un élément | un indice et sa valeur ; une seule sortie | l'indice qui suit |
| Ajouter un élément | un élément ; une seule sortie | (l'élément doit être câblé) |
| Changer un bit, Inverser un bit | une position (et sa valeur) ; une seule sortie | la position qui suit |
| Insérer un champ | une valeur, une position et une largeur ; une seule sortie | la position reprend où le champ précédent finit |

Sans rien câbler, « Indexer un tableau » à trois indices donne donc les trois premiers éléments, et « Extraire un champ » à quatre exemplaires, de largeur 8 par défaut, les quatre octets d'un registre. Une longueur négative va jusqu'au bout : c'est le défaut de « Sous-chaîne », dont la dernière sous-chaîne prend ainsi le reste ; une sous-chaîne qui en suit une autre de longueur négative commence au-delà, et elle est vide. Les blocs à une seule sortie appliquent leurs exemplaires l'un après l'autre, comme autant de blocs à la suite : remplacer deux fois le même indice garde la seconde valeur.

En C++, une sortie par exemplaire, chacune sur sa ligne (`const double index_n2_out2 = flrt::at(mesures, 3);`), ou une seule expression pour les blocs à une sortie (`flrt::replaced(flrt::replaced(t, 0, 1.5), 1, 2.0)`). Un indice qui suit un indice connu seulement à l'exécution se calcule par `flrt::after(i, 1)`, qui reste dans les limites d'un entier 32 bits ; un début qui suit une longueur connue seulement à l'exécution, par `flrt::after(debut, flrt::extent(longueur))`. Un VI dont un de ces blocs a plus d'un exemplaire est au format 12.

### Remplacer un bloc

Clic droit sur un bloc ou sur un appel de sous-VI, « **Remplacer par…** » : le menu de pose s'ouvre sur la famille du bloc. Le bloc choisi prend sa place. Une broche garde ses fils quand le nouveau bloc a une broche de même identifiant ; les autres fils passent, dans l'ordre, aux broches qui restent. Un bloc au nombre d'entrées réglable en prend autant qu'il en faut pour toutes les recevoir. Les fils qui n'ont plus de broche sont retirés, et l'éditeur dit combien. Si les types ne s'accordent plus, l'erreur s'affiche comme pour tout fil mal assorti : rien n'est converti en silence.

Clic droit sur le bord d'une **boucle**, « Remplacer par » : elle devient une boucle While, For ou cadencée. Son contenu, ses tunnels et ses registres à décalage restent ; les fils des bornes que la nouvelle boucle n'a pas (N, la condition d'arrêt, la période) tombent, et l'éditeur le dit.

Dans le menu d'un bloc ou d'une sélection, « **Placer dans** » ouvre un sous-menu : une boucle While, For ou cadencée, une condition, une séquence, une gestion d'erreur.

### Choisir un fichier ou un dossier

*Fait après la 0.62, pas encore dans une version numérotée. Vérifié sous Linux, joué dans Chromium ; jamais dans Edge ni sous un vrai Windows.*

Votre demande du 26 décembre : « lorsque l'on place un bloc comme lire un fichier texte et que l'on place une variable il faudrait un petit logo sur le coté droit pour pouvoir ouvrir un file browser pour sélectionner un fichier et il faudrait faire ça pour tous les blocs qui serait concerner par ce genre d'amélioration ». Une constante de texte, ou la lecture d'une variable de texte, câblée sur une entrée qui attend un chemin porte un **petit dossier** à sa droite. Un clic dessus ouvre le navigateur de fichiers (« Workspace et projets »), réglé pour l'entrée : il dit pour quelle entrée de quel bloc vous choisissez, propose les sortes de fichiers que le bloc lit, et part du fichier déjà écrit, à défaut du dossier du projet. Le chemin choisi devient la valeur de la constante, ou la valeur initiale de la variable.

![Un diagramme dont les blocs attendent des chemins : « Lire un fichier texte », « Écrire un fichier texte » et « Lister un dossier ». Les deux constantes et l'entrée du VI qui les nourrissent portent un petit dossier à leur droite ; la constante « *.csv », câblée sur le motif, n'en a pas. À droite, la fiche de la constante choisie, son bouton « Parcourir… » et ce que l'entrée attend : un fichier existant](docs/chemins.png)

| L'entrée attend | La boîte fait choisir | Blocs |
| --- | --- | --- |
| un fichier à lire (20 entrées) | un fichier qui existe | Lire un fichier texte, Lire les lignes, Taille d'un fichier, la source de Copier un fichier ; Lire une clé INI, Lister les sections et les clés INI, Supprimer une clé ou une section INI ; Lire, Examiner et Supprimer une valeur JSON, Clés JSON ; Lire une image, Ouvrir une vidéo, Lire un son ; le programme de Lancer avec des arguments, la clé de Connexion SSH, Envoyer un fichier, Répondre par un fichier |
| un fichier à écrire (8) | un nom dans un dossier : le fichier n'a pas à exister | Écrire un fichier texte, Écrire les lignes, Ajouter au fichier, Écrire une clé INI, Écrire une valeur JSON, Écrire une image, Créer une vidéo, Écrire un son |
| un dossier (5) | un dossier | Lister un dossier, Espace disque, le dossier de Lancer un programme et de Lancer avec des arguments, Répondre depuis un dossier |
| l'un ou l'autre (12) | un fichier ou un dossier, qu'il existe ou non | Chemin absolu, Découper un chemin, Changer l'extension, Existe ?, Créer un dossier, Supprimer un fichier, la source et la destination de Renommer ou déplacer, la destination de Copier un fichier ; Envoyer un fichier (SCP), Récupérer un fichier (SCP), Télécharger un fichier |

![Le navigateur de fichiers ouvert par le petit dossier de la constante : « Choisir un fichier », pour l'entrée « chemin » de « Lire un fichier texte ». À gauche, les emplacements : le projet, le workspace, le dossier personnel, le Bureau, les Documents, les Téléchargements, la racine du disque. En haut, le chemin dossier par dossier. Dans la liste, le fichier déjà écrit dans la constante est sélectionné. En bas, son nom, les sortes de fichiers que le bloc lit, et la case « Écrire le chemin depuis le dossier du projet », cochée : « Sera écrit : donnees/mesures.csv »](docs/chemins-navigateur.png)

- **Sans constante encore** : clic droit sur l'entrée, « Choisir un fichier… » (ou « Choisir un fichier à écrire… », « Choisir un dossier… », « Choisir un fichier ou un dossier… ») pose la constante et y écrit le chemin choisi. Le menu de la constante ou de la variable commence par la même entrée, et leur fiche a un bouton « Parcourir… ».
- **À travers une structure et un sous-VI** : la valeur se suit par le tunnel d'entrée d'une boucle ou d'une condition, et par l'entrée d'un sous-VI qui la mène à un tel bloc. Une valeur qu'un bloc a transformée (« Construire un chemin ») n'a pas de petit dossier.
- **Une valeur pour deux entrées** : la boîte convient aux deux. Un fichier lu ici et écrit là se choisit comme un fichier à écrire.
- **La fin du chemin** : d'un chemin trop long pour sa constante, c'est la fin qui se lit, là où est le nom du fichier (`"…ments\mesures.csv"`) ; le chemin entier est dans l'infobulle et dans la fiche. La constante s'allonge par la gauche : son fil ne bouge pas.
- **Le chemin écrit** est le chemin complet. La case « Écrire le chemin depuis le dossier du projet », en bas de la boîte, écrit `data\mesures.csv` pour un fichier rangé dans le projet : le projet se déplace alors avec ses fichiers. Filaire lance le programme dans le dossier du projet, où ce chemin se lit ; lancé d'ailleurs — d'un double-clic sur l'exe, par exemple —, le programme le chercherait depuis le dossier d'où il part. « Dossier du projet » suivi de « Construire un chemin » (« Fichiers et chemins ») reste la façon d'écrire un chemin qui suit le projet d'où qu'on lance le programme.
- **Sur la face-avant** : la commande d'une telle variable a le même petit dossier, à droite de son champ. Dans l'éditeur seulement : la fenêtre d'un programme compilé n'a que le champ.
- **Pas encore** : une variable globale, qui se règle sur sa page, sans ce bouton ; le bouton dans la fenêtre d'un programme ; les blocs qui ouvriraient cette boîte pendant l'exécution (« Choisir un fichier », « Enregistrer sous », « Choisir un dossier »).
- **Vos blocs** : une entrée de type chaîne d'un bloc écrit en C++ le demande par `"path"` (voir « Écrire ses propres blocs en C++ »).

Ce n'est qu'une aide à la saisie : la valeur reste une chaîne, et le programme généré est le même qu'avant.

## Les notions

**Workspace.** Un dossier qui contient un sous-dossier par projet.

**Projet.** Un dossier avec un manifeste `project.json`, ses VI, ses variables globales dans `globals.json` s'il en a, ses types dans `types.json`, les membres de ses classes dans un dossier `classes` (0.41), et éventuellement un dossier `blocs`. Un projet produit un exécutable qui porte son nom.

**VI.** Un diagramme, enregistré dans `Nom.vi.json`. Un VI devient une fonction C++ `vi_Nom`.

**Variable.** Une valeur qui porte un nom. Sur le diagramme, chaque bloc « Variable » est un accès à l'une d'elles : en lecture il fournit sa valeur, en écriture il la change. Les entrées et les sorties d'un VI sont des variables : voir « Variables » ci-dessous.

**Sous-VI.** Un VI posé sur le diagramme d'un autre VI du même projet : glissez-le depuis la liste des projets ou prenez-le dans la palette. Ses broches sont ses entrées à gauche et ses sorties à droite, rangées de haut en bas dans l'ordre où ces variables apparaissent sur le diagramme du sous-VI. Une entrée non câblée prend la valeur initiale de la variable. Un VI ne peut pas s'appeler lui-même, même indirectement.

**Ordre d'exécution.** Il découle des fils : un bloc s'exécute quand toutes ses entrées sont prêtes. À égalité, les blocs s'exécutent de gauche à droite, puis de haut en bas. Un fil ne peut pas reboucler sur lui-même. Quand l'ordre doit être dit sans fil, une **séquence** le fixe : voir « Séquence » plus bas.

## Workspace et projets

Le panneau **Workspace**, en haut à gauche, montre le dossier ouvert et ce qu'il contient : ses projets et, sous chacun, sa page « Variables globales » puis ses VI.

![Le panneau Workspace : le projet actif, ses sous-VI, le menu d'un projet](docs/projets.png)

**Projet actif.** Un projet du workspace est le projet actif : son nom est en gras, suivi de la marque « actif ». C'est lui que compilent et exécutent **F5** et **Ctrl+B**, quel que soit le VI affiché ; on peut donc relire un VI d'un projet pendant qu'on en met un autre au point. Il se choisit par le clic droit sur un projet, « Définir comme projet actif », ou dans la liste « Projet » de la barre d'outils, à côté du bouton Exécuter. Un projet qui arrive dans le workspace (créé, pris dans les exemples, importé ou dupliqué) devient le projet actif. Chaque projet garde ses propres arguments de programme, saisis à droite des onglets Console, Erreurs et Code C++. La liste d'erreurs est celle du projet affiché ; quand le projet actif en est un autre et qu'il contient des erreurs, elles suivent sous son nom.

**Sous-VI.** Les VI se rangent selon leurs appels : le VI principal d'abord, et sous chaque VI les sous-VI qu'il appelle. Un sous-VI appelé de deux endroits figure sous chacun ; un VI que personne n'appelle reste au premier niveau. L'arborescence suit le diagramme ouvert sans attendre son enregistrement. Le menu « ⋯ » du panneau propose aussi une liste simple, par ordre de nom.

**Menus.** Chaque ligne a le sien, au clic droit ou par son bouton « ⋯ » :

| Sur | Actions |
| --- | --- |
| le workspace (bouton « ⋯ », ou clic droit hors d'une ligne) | Nouveau projet, Ajouter un exemple, Importer un projet ; Ouvrir un autre workspace, Nouveau workspace, workspaces récents ; Ouvrir le dossier du workspace, Ouvrir la corbeille |
| un projet | Définir comme projet actif ; Nouveau VI, Variables globales ; Nouveau fichier C/C++, Ajouter des fichiers C/C++ ; IHM du programme (Aucune, Face avant du VI principal, Vue web ; Dessiner la vue web, Ouvrir le dossier de la vue web) ; Renommer, Dupliquer, Ouvrir le dossier du projet ; Supprimer |
| Vue web (sous un projet qui a choisi la sienne) | Ouvrir, Ouvrir le dossier de la vue web |
| Variables globales | Ouvrir, Ajouter une variable globale |
| un VI | Ouvrir, Définir comme VI principal ; Renommer, Dupliquer ; Supprimer |
| un fichier C ou C++ (dossier `code/`) | Ouvrir, Nouveau fichier C/C++, Ouvrir le dossier code ; Renommer, Supprimer. Sous un en-tête, chacune de ses fonctions se glisse sur un diagramme |
| une classe (0.41) | Au clic, la page « Types » ; au clic droit, les actions sur les types, dont « Ajouter une classe » et « Ajouter une interface » (0.44). Glissée sur un diagramme, elle pose son « Instancier » (0.42) ; une interface ne se glisse pas |
| un membre d'une classe (0.41) | Ouvrir, Page des types ; Renommer, Dupliquer (une méthode) ; Supprimer |

Renommer un projet renomme son dossier et son exécutable ; les VI ouverts suivent, modifications en cours comprises. Dupliquer un projet enregistre d'abord ses VI ouverts, puis copie son dossier sans le dossier `build`.

**Corbeille.** Supprimer un projet ou un VI ne l'efface pas : il est déplacé dans le dossier `.corbeille` du workspace, sous un nom qui porte la date et l'heure, par exemple `Banc (2026-12-08 18.45.12)` ou `Banc - Mesure (2026-12-08 18.45.12).vi.json`. Pour le récupérer, ressortez-le à la main et rendez-lui son nom. Filaire ne vide jamais ce dossier : il se supprime depuis l'explorateur de fichiers quand vous n'en avez plus besoin.

**Importer un projet.** « Importer un projet… » copie dans le workspace un dossier de projet rangé ailleurs : celui qui contient son `project.json`. Le navigateur de fichiers (plus bas) le fait choisir, et marque les projets dans sa liste. L'original reste où il est, et son dossier `build` n'est pas copié.

**Changer de workspace.** « Ouvrir un autre workspace… » le fait choisir sur le disque, dans le navigateur de fichiers, où les workspaces portent leur marque : le dossier pris est celui que vous sélectionnez, ou, sans sélection, celui que la boîte montre. « Nouveau workspace… » crée un dossier, vide, dans le dossier montré : donnez-lui son nom, puis ajoutez-y un projet ou un exemple. Les modifications en cours sont d'abord proposées à l'enregistrement. Filaire retient le workspace quitté et celui où l'on arrive : les précédents sont proposés dans le menu, et l'outil relancé sans dossier reprend le dernier. Ce petit réglage est le seul fichier que Filaire écrit hors du workspace : `%APPDATA%\Filaire\filaire.json` sous Windows, `~/.config/filaire/filaire.json` ailleurs, ou le fichier que désigne la variable d'environnement `FILAIRE_CONFIG`.

**Le navigateur de fichiers.** *Fait après la 0.62, pas encore dans une version numérotée. Vérifié sous Linux, joué dans Chromium, et sous Wine avec MinGW-w64 pour ce que l'outil lit du disque ; jamais dans Edge ni sous un vrai Windows.* Votre demande du 26 décembre : « il faudrait rajouter un vrai file browser pour les projets (importer, créer etc...) car actuellement le système me semble un peu archaique. » C'est une boîte qui se tient comme l'explorateur de Windows. À gauche, les emplacements : le workspace ouvert, votre dossier, le Bureau, les Documents et les Téléchargements là où Windows les range (dans OneDrive s'il les sauvegarde), les dossiers où vous avez choisi récemment, les lecteurs. En haut, le chemin, dont chaque dossier se clique ; le crayon, Ctrl+L ou un clic sur le dossier montré en font un champ, où un chemin se saisit ou se colle, guillemets compris (« D: » y vaut la racine du lecteur) ; à côté, précédent, suivant, remonter, actualiser, et un champ qui filtre le dossier montré. Au centre, les dossiers puis les fichiers, avec leur date, leur sorte et leur taille ; un clic sur un en-tête trie. En bas : « Nouveau dossier », « Éléments cachés » pour voir ce que le système cache, et une phrase qui dit ce que le bouton fera de votre choix. Au clavier : les flèches, Entrée pour ouvrir un dossier ou prendre un fichier, Retour arrière pour remonter, Alt+← et Alt+→ pour revenir sur vos pas, les premières lettres d'un nom pour y sauter, F5 pour relire le dossier, Échap pour refermer. La boîte retient, pour chaque usage, le dossier de votre dernier choix. Elle est dessinée par Filaire, et n'est pas la boîte de Windows : une page de navigateur ne reçoit pas le chemin d'un fichier choisi dans celle-ci. Ce choix a été fait sans attendre votre réponse, et il reste modifiable : la boîte de Windows peut s'ajouter, à côté ou à la place. La même boîte fait choisir le fichier ou le dossier qu'attend un bloc : « Choisir un fichier ou un dossier », plus haut.

![Le navigateur de fichiers pour « Importer un projet » : dans le dossier montré, deux projets et un workspace portent leur marque, les fichiers sont estompés. Le projet « Banc thermique » est sélectionné : la boîte dit qu'il sera copié dans le workspace, et son bouton, « Importer ce projet »](docs/navigateur.png)

## Câbler

Deux façons de poser un fil entre deux broches :

- **au clic** : un clic sur une broche, et le fil suit la souris ; un clic sur l'autre broche le pose. On part indifféremment de la sortie ou de l'entrée.
- **en tirant** : appuyer sur une broche, tirer jusqu'à l'autre, relâcher.

Pendant qu'un fil suit la souris :

- **un clic dans le vide pose un point d'ancrage** : le fil y passe, en tournant. Il le rejoint par un coude, d'abord dans la direction où il va, puis à angle droit, et en repart à angle droit : un clic à la hauteur où va le fil marque l'endroit où il tourne. Les points se placent sur la grille des blocs ; un fil en porte douze au plus. Le tracé ainsi choisi s'enregistre avec le fil, comme celui que l'on reprend segment par segment (voir plus bas) ;
- **Retour arrière** retire le dernier point d'ancrage ; **Échap**, le **clic droit**, ou un clic sur la broche de départ abandonnent le fil ; un clic hors de la feuille aussi ;
- un clic sur une autre broche du même sens fait repartir le fil de celle-ci ;
- un clic sur le **bord d'une structure** y pose un tunnel, comme quand on y relâche un fil tiré.

**Se brancher sur un fil.** Le fil que l'on tire depuis une entrée peut finir sur un fil existant : l'entrée prend alors la source de ce fil. Le nouveau fil suit l'autre depuis la source et s'en détache à l'endroit cliqué, d'un point de dérivation. Dans l'autre sens, **Ctrl+clic sur un fil** (ou « Brancher un fil ici », dans son menu) en fait partir un nouveau fil, de ce point, avec la même source : un clic sur une entrée le termine.

**Poser une source sur un fil.** Le fil que l'on tire depuis une sortie peut, lui aussi, finir sur un fil existant : ce fil reçoit la nouvelle source, à partir du point cliqué. L'entrée où il arrive la reçoit, comme si l'on avait câblé jusqu'à elle, et l'ancien fil s'en va ; les autres fils de la même sortie qui passent par ce point la reçoivent aussi, puisqu'ils vont du même pas jusque-là. Le nouveau fil suit le tracé choisi jusqu'au point cliqué, puis celui de l'ancien. Pour ne reprendre qu'un fil d'un faisceau, visez-le après l'endroit où il se sépare des autres. Un fil décroché d'une entrée, ou parti d'un fil par Ctrl+clic, porte une source et se pose de même. Un clic sur un fil de la même source que le fil en cours y pose un point d'ancrage.

**Un fil déjà posé** se décroche de son entrée : un clic (ou un appui suivi d'un glisser) sur l'entrée, et le fil suit la souris depuis sa source. Un clic sur une autre entrée l'y rebranche ; Échap le remet en place ; Suppr le supprime, comme le relâcher dans le vide après l'avoir tiré.

Un fil dont on a choisi le tracé par des points d'ancrage, ou qui se branche sur un autre, ne traverse pas les structures qu'il croise : il passe là où on l'a mené. Le geste qui fait traverser une structure (voir « Faire traverser une structure à un fil ») vaut pour un fil sans point d'ancrage.

## Tracé des fils

Un fil se trace seul : il quitte sa source à l'horizontale, descend ou monte par un tronçon vertical placé à mi-chemin, et rejoint sa destination à l'horizontale. Les fils d'une même sortie partent ensemble et partagent ce tronçon ; un point marque chaque endroit où l'un d'eux s'en sépare.

Ce tracé se reprend à la main, segment par segment :

- **Tirer un segment** le déplace en travers de sa direction, par pas de 5 : un tronçon vertical de gauche à droite, un tronçon horizontal de haut en bas. Le pointeur montre le sens dès qu'il survole le fil.
- **Le segment qui touche une broche** ne peut pas la quitter. Tiré, il laisse un petit bout contre elle et le tracé gagne deux coudes : c'est la façon de faire contourner un bloc à un fil, par le dessus ou par le dessous. Ramenés bout à bout, deux segments n'en font plus qu'un et les coudes disparaissent.
- **Un tronçon que plusieurs fils partagent** se déplace d'un bloc, et les points de dérivation suivent. Avec **Alt**, seul le fil saisi se déplace : il quitte le faisceau.
- **Clic droit sur un fil**, « Tracé automatique » : le fil, ou tous les fils sélectionnés, reprennent le tracé qu'ils prennent seuls.

Le tracé choisi suit les blocs. Ses cotes sont comptées depuis les broches du fil, celles du début depuis la source et celles de la fin depuis la destination : déplacer un bloc emporte les coudes qui sont de son côté, déplacer les deux ensemble emporte tout. Une copie des blocs garde le tracé de leurs fils. Si la destination passe à gauche de la source, un tracé à un seul tronçon vertical ne tient plus : le fil se trace seul tant que c'est le cas, et retrouve son tracé ensuite. Recâbler un fil, c'est en poser un autre, qui se trace seul.

**Fiche d'un fil** (0.20). Un clic sur un fil le sélectionne, et ses propriétés disent ce qu'il porte :

- son **type**, à la couleur du fil ;
- la **donnée** : la sortie qui la produit (« « x + 1 » (Incrémenter) »), la variable lue ou celle d'un registre, une constante, ou le numéro d'itération d'une boucle, en remontant les tunnels et les registres jusqu'à ce qui la produit ; « un élément de… » pour un tunnel indexé ;
- d'où il **part** et où il **arrive** : le bloc et sa broche, ou la borne de la structure (« tunnel d'entrée de la boucle For ») ;
- la **conversion** qu'il subit à l'arrivée, quand un point la signale sur la broche ;
- les **autres destinations** de la même source ;
- ce qu'il devient **dans le C++** : le nom de la variable qui porte la valeur (`add_n5`, `i_n2`, `total`), ou l'expression écrite là où la valeur sert. Le code n'existe que pour un VI sans erreur ; un fil d'un cadre qui n'est pas généré (désactivé) n'y figure pas.

Le tracé s'enregistre dans le VI (`"route"` sur le fil). C'est du dessin : il ne change rien au code généré. Un VI qui en porte un passe au format 8, que les versions d'avant la 0.7 refusent d'ouvrir plutôt que d'en perdre le tracé ; un VI sans tracé choisi garde le format qu'il avait.

## Variables

Le bloc « Variable » montre le nom de la variable dans un cartouche à la couleur de son type.

| Accès | Aspect | Effet |
| --- | --- | --- |
| **Lecture** | trait épais, fond teinté, broche à droite | fournit la valeur que la variable a **au moment où ce bloc s'exécute** |
| **Écriture** | trait fin, fond blanc, broche à gauche | ce qui arrive sur la broche devient la valeur de la variable |

Un clic droit sur le bloc le fait passer de l'un à l'autre. On peut poser autant d'accès que l'on veut à la même variable, dans n'importe quel cadre.

**Un nom, une variable.** Le chevron ▾ du bloc, ou un double-clic, ouvre la liste des variables déjà posées, celles du VI puis les globales du projet. Choisissez-en une, ou saisissez un nom :

- le nom d'une variable existante : le bloc devient un accès à cette variable ;
- un nom nouveau : la variable est renommée si ce bloc est son seul accès ; si elle en a d'autres, la liste propose de créer une nouvelle variable pour ce bloc, ou de renommer la variable pour tous. Sur un accès à une globale, seule la nouvelle variable est proposée : une globale se renomme sur la page du projet, à laquelle mène la dernière ligne de la liste.

Dans les propriétés, le champ « Nom » renomme la variable pour tous ses accès. Lui donner le nom d'une autre variable, du VI ou globale, les réunit : tous ses accès rejoignent l'autre (Ctrl+Z pour revenir en arrière). Ce que la face-avant disait d'elle ailleurs que sur son élément suit de même (après la 0.62) : la courbe qu'un graphe traçait avec la sienne, les branches qu'elle donnait à un arbre, la commande que la fermeture de la fenêtre met à vrai. Si l'autre ne peut pas être cette commande, un indicateur par exemple, le message le dit. Un élément de la vue web, lui, garde l'ancienne, et l'onglet « Erreurs » le montre : choisissez-lui l'autre dans sa fiche.

**Une variable que plus rien n'utilise quitte le VI**, avec son dernier accès. Ce qui la nommait encore ailleurs — un élément de la vue web, le fil d'un VI qui appelle celui-ci — le dit par une erreur, dans l'onglet « Erreurs ». La variable que vous créez ensuite ne prend pas sa place (après la 0.62 ; elle la prenait, sans rien dire). Reposée sous le même nom, tant que le VI est ouvert, la variable retrouve la sienne, et l'erreur s'en va.

La liste s'ouvre d'elle-même quand une variable vient d'être posée ou créée depuis une broche (clic droit sur une broche : « Créer une variable »). Les variables existantes sont aussi dans la palette, sous « Variables existantes ».

**Portée.** Elle se règle dans les propriétés, et vaut pour tous les accès à la variable. Un petit signe la rappelle devant le nom.

| Portée | Signe | Ce que c'est |
| --- | --- | --- |
| Locale | aucun | N'existe que dans le VI. Elle repart de sa valeur initiale à chaque exécution du VI. |
| Entrée du VI | flèche vers une barre | Fournie par le VI appelant : une broche à gauche du sous-VI. Dans le VI principal, une option `--nom=valeur` de l'exécutable (`--nom=1,2,3` pour un tableau). |
| Sortie du VI | flèche partant d'une barre | Rendue au VI appelant : une broche à droite du sous-VI. Dans le VI principal, elle est affichée à la fin. |
| Entrée et sortie du VI | flèche qui traverse une barre | Les deux : fournie par l'appelant, modifiée par le VI, et rendue à la fin. Une broche de chaque côté du sous-VI, sur la même ligne. Dans le VI principal, une option `--nom=valeur`, et elle est affichée à la fin. |
| Globale | globe | Appartient au projet : tous les VI lisent et écrivent la même. Elle part de sa valeur initiale au lancement du programme. |
| Constante du projet | cercle marqué d'un signe égal | Une globale en lecture seule : elle garde la valeur déclarée sur la page du projet. |

**Entrée répétable** (0.18). Une entrée du VI peut recevoir un nombre de valeurs choisi à chaque appel, comme « Additionner » : dans ses propriétés, cochez « Entrée répétable ». La variable devient un tableau ; sur l'appel, chacune de ses valeurs a sa propre entrée (« valeurs », « valeurs 2 », « valeurs 3 »…), de 1 à 16, deux sur un appel tout juste posé, et leur nombre se règle par la poignée sous le bloc, son menu ou le compteur de ses propriétés. Le VI lit dans le tableau les valeurs reçues, dans l'ordre des entrées. Une entrée non câblée prend l'élément de même rang de la valeur initiale, ou zéro. L'entrée répétable vient toujours la dernière sur l'appel ; un VI n'en a qu'une. Dans le VI principal, elle se donne comme un tableau : `--valeurs=1,2,3`. En C++, le VI reçoit un `const std::vector<double>&`, et l'appel écrit ses valeurs entre accolades : `vi_Somme(2.0, {a, b, 3.0}, total)`.

**Sortie répétable** (0.21). Une sortie du VI peut, de même, rendre un nombre de valeurs choisi à chaque appel : dans ses propriétés, cochez « Sortie répétable ». La variable devient un tableau ; sur l'appel, chacun de ses éléments a sa propre sortie (« carrés », « carrés 2 »…), dans l'ordre du tableau. Si le VI a aussi une entrée répétable, les deux vont par paires, comme dans « Indexer un tableau » : l'appel a autant de sorties que d'entrées, chacune en face de la sienne, et le VI rend en général un tableau de la taille de celui qu'il reçoit. Sinon, l'appel règle le nombre de ses sorties comme celui d'une entrée répétable, de 1 à 16, deux sur un appel tout juste posé ; le VI n'en sait rien : il rend un tableau, dont l'appel montre les premiers éléments. Au-delà de la taille du tableau rendu, une sortie donne la valeur nulle du type (0, faux, chaîne vide). La sortie répétable vient toujours la dernière sur l'appel ; un VI n'en a qu'une. En C++, la fonction reçoit le tableau par référence, `void vi_Carres(const std::vector<double>& valeurs, std::vector<double>& carres)`, et l'appel lit chaque élément sur sa ligne : `const double Carres_s_carres_2 = flrt::at(Carres_s_carres, 1);`.

**Fonction C++ d'une entrée ou d'une sortie répétable** (0.22). Sous la case « Entrée répétable », le champ « Fonction C++ » choisit la forme de la fonction du VI, pour l'aide au codage textuel : le diagramme ne change pas, l'appel non plus.

- « Tableau (std::vector) », la forme par défaut : le VI reçoit un `const std::vector<double>&`, et l'appel écrit ses valeurs entre accolades.
- « Liste variable du C (...) » : la fonction reçoit le nombre de valeurs, puis les valeurs, comme `printf` : `void vi_Somme(double& total, int32_t nombre_valeurs, ...)`, appelée `vi_Somme(total, 3, 1.5, 2.0, 0.0)`. Le VI n'y voit pas de tableau : il prend ses valeurs une à une avec « Argument suivant », qui s'écrit `va_arg`, et leur nombre avec « Nombre d'arguments ». Une lecture câblée de la variable est une erreur. La liste du C ne transmet que des entiers, des flottants et des booléens.
- « Modèle variadique du C++ (template) » : la fonction est un modèle, défini dans l'en-tête du VI, `template <typename... T> void vi_Somme(double& total, const T&... liste_valeurs)`. La liste se déplie une fois en tête du VI, qui la lit comme un tableau, et « Nombre d'arguments » s'écrit `sizeof...(liste_valeurs)`.

Une sortie répétable suit la forme de l'entrée répétable : sous la liste du C, l'appel donne après les valeurs l'adresse de chaque sortie, que « Écrire l'argument suivant » remplit ; sous le modèle, elle reste un tableau. Seule, elle a son propre champ : sous la liste du C, la fonction reçoit le nombre de sorties et leurs adresses, comme `scanf` (`vi_Lire(3, &a, &b, &c)`) ; sous le modèle, une référence par sortie (`T&... liste_resultats`), que le VI remplit à la fin de ce qu'il a écrit. Dans les deux cas, il connaît le nombre de sorties de l'appel. Le VI principal garde la forme tableau : il reçoit ses valeurs de la ligne de commande.

**Nœuds d'arguments** (0.22), dans la famille Variables de la palette, sous « Arguments » : « Nombre d'arguments » (le nombre de valeurs de l'entrée répétable, ou de sorties répétables si le VI n'a qu'elles), « Argument suivant » (la valeur suivante de l'entrée répétable, une à chaque exécution du nœud ; au-delà de leur nombre, la valeur nulle du type) et « Écrire l'argument suivant » (la sortie répétable suivante). Ils marchent sous les trois formes ; leur ordre est numéroté sur le diagramme quand il y en a plusieurs. Ils ne passent pas dans un sous-VI tiré d'une sélection, qui ne recevrait pas ce que l'appel donne à ce VI.

Une entrée peut être écrite (le VI travaille alors sur sa copie, l'appelant ne voit rien) et une sortie peut être lue : ce sont des variables comme les autres. Les propriétés d'une écriture dans une entrée le rappellent, et proposent d'en faire une **entrée et sortie** : c'est elle qu'il faut pour un sous-VI qui modifie ce qu'on lui donne, un tableau auquel il ajoute des éléments par exemple. L'appelant câble la broche de droite là où il veut la valeur modifiée, sur un autre appel ou sur l'écriture de sa propre variable : un fil porte une valeur, et rien ne change dans le VI appelant sans un fil ou une écriture qui le dise. En C++, la fonction reçoit la variable par référence, `void vi_Ajout(std::vector<double>& points, double x)`. La portée d'une variable du VI se choisit entre locale, entrée, sortie, et entrée et sortie ; une globale ne se crée pas depuis un VI. Une variable n'a qu'une portée, que tous ses accès partagent : la changer sur un accès la change pour tous.

**Type.** « Automatique » par défaut : la variable prend le type de ce qu'on y écrit, flottant si un entier et un flottant s'y côtoient. Une entrée, une entrée et sortie et une globale ont toujours un type déclaré. Une variable peut être un tableau : son nom est alors entre crochets. La liste des types a d'abord ceux d'avant la 0.39, puis les autres nombres (0.39) : le flottant simple et les entiers de 8 à 64 bits, voir « Nombres ». Elle propose ensuite les types du projet : ses clusters (0.38) et ses énumérations (0.39), voir « Clusters » et « Énumérations ».

**Dans quel ordre.** C'est la question que posent les variables, puisqu'elles relient deux endroits du diagramme sans fil. La règle est celle de tout le diagramme : dans un cadre, un bloc attend ceux dont il reçoit un fil ; les autres s'exécutent **de gauche à droite, puis de haut en bas**. Donc :

- une lecture placée à gauche d'une écriture lit l'ancienne valeur ; placée à droite, la nouvelle ;
- une structure compte pour un bloc, à la place de son coin haut gauche : une lecture placée à droite d'une boucle voit ce que la boucle a écrit ;
- dans une boucle, chaque tour relit la variable : on y retrouve ce que le tour précédent a écrit, comme avec un registre à décalage. Un registre qui travaille sur la variable (0.20, voir « Structures ») fait la même chose en un seul endroit : il la lit au début de chaque tour et l'écrit à la fin ;
- le fil qui part d'une lecture garde la valeur lue, même si la variable change avant qu'on s'en serve.

Filaire **numérote les blocs dont l'ordre compte** : dès que plusieurs blocs d'un même cadre touchent à une variable et que l'un d'eux y écrit, chacun porte un petit repère avec son rang d'exécution dans le cadre. Cela vaut pour les structures qui contiennent un accès, et pour les appels de sous-VI qui touchent à une globale. La touche **O** numérote tous les blocs. Quand l'ordre voulu n'est pas celui de la disposition, une **séquence** le fixe sans rien déplacer (voir « Séquence » plus bas) ; un fil l'impose aussi.

**Les VI des versions précédentes** s'ouvrent tels quels : chaque commande devient une entrée lue, chaque indicateur une sortie écrite, et les appels de sous-VI restent câblés. Le fichier est réécrit au nouveau format au premier enregistrement. Si une commande et un indicateur portaient le même libellé, l'indicateur prend le nom « libellé (sortie) » : un nom, une variable.

**Types.** Quatre types de valeurs, flottant `DBL`, entier `I32`, booléen et chaîne, et les tableaux de chacun. Un bloc numérique travaille en entier si toutes ses entrées sont entières, en flottant sinon. « Diviser » rend toujours un flottant ; « Quotient et reste » fait la division entière. La conversion d'un flottant en entier arrondit au plus proche et sature.

### Variables globales et constantes du projet

Elles se déclarent à un seul endroit : la page **« Variables globales »** du projet, première ligne du projet dans l'arborescence. Elle s'ouvre dans un onglet, comme un VI.

| Colonne | Ce qu'on y règle |
| --- | --- |
| Nom | Unique dans le projet. Renommer une globale vaut pour tous les VI : ils la désignent par un identifiant, pas par son nom. |
| Type, Forme | Flottant, entier, booléen ou chaîne ; valeur simple ou tableau. La valeur initiale est convertie quand le type change. |
| Valeur initiale | Celle que la variable a au lancement du programme ; pour une constante, sa valeur tout court. |
| Constante | Cochée, la variable ne s'écrit plus : un VI qui y écrit est en erreur, et son bloc ne propose plus l'écriture. |
| Description | À quoi elle sert. Elle est reprise en commentaire dans le C++ généré, à côté du nom que la variable y porte. |
| Utilisation | Les VI qui la lisent et ceux qui y écrivent ; un clic ouvre le VI sur son premier accès. Et les IHM qui la montrent : « sur la face-avant de » tel VI, « dans la vue web » ; un clic y mène de même. Et les VI qui visent les éléments qui la montrent, par un nœud « Propriétés » ou par un geste qu'attend une structure d'événements : « visée dans » tel VI ; un clic l'ouvre sur ce qui la vise. |

Dans un VI, une globale s'emploie comme une variable locale : posez une variable et choisissez-la dans sa liste (les globales y suivent celles du VI), ou prenez-la dans la palette sous « Variables existantes ». Les propriétés d'un accès à une globale montrent son type, sa valeur et sa description, et un bouton mène à la page.

Chaque modification de la page est enregistrée aussitôt dans `globals.json`, à la racine du projet : elle ne passe ni par « Enregistrer » ni par « Annuler ». Une globale encore utilisée par un VI — lue, écrite, écoutée ou visée par une structure d'événements, visée par un nœud « Propriétés » —, ou posée sur une IHM, ne se supprime pas ; la colonne « Utilisation » dit où la chercher.

Un projet de la version 0.4, dont les globales étaient dans `project.json`, s'ouvre tel quel ; elles passent dans `globals.json` à leur première modification.

### Une variable globale sur une IHM

*Fait après la 0.62, pas encore dans une version numérotée. Vérifié sous Linux, l'éditeur et la fenêtre du programme joués dans Chromium, et sous Wine avec MinGW-w64 pour le programme ; jamais dans Edge, ni sous un vrai Windows, ni avec MSVC.*

Votre message du 26 décembre : « Je penses que ça pourrait être interessant de pouvoir lié des variables globales (il faudrait étudier les conséquences, avantages, incovénients / risque, plus value etc...) ». L'étude faite, vous avez choisi le 27 décembre, sur la carte « Lier les variables globales aux IHM : le faire, et à quel moment ? » : « Oui, avant l'étape 3 ».

Une variable globale se pose sur une IHM comme une variable d'un VI : sur la face-avant d'un VI — celle du VI principal comme celle d'un VI que l'on exécute seul — et dans la vue web. La fenêtre la règle, ou la montre ; et comme tous les VI du projet la lisent et l'écrivent, un sous-VI montre une mesure, ou lit une consigne, sans que rien passe par les broches du VI principal. Jusque-là, une IHM ne voyait que les variables du VI qu'elle montre.

| | |
| --- | --- |
| Sur une face-avant | Clic droit sur la feuille : « Poser une variable globale en indicateur », « Poser une variable globale en commande », puis son nom. Sa fiche change son rôle ; « Ouvrir les variables globales », à son clic droit, mène à la page |
| Dans la vue web | La palette de l'onglet « Vue web » a une section « Variables globales » : une globale s'y clique ou s'y glisse comme une variable du VI principal. Posée, elle est un indicateur ; la fiche de son élément en fait une commande. Une page écrite à la main la nomme dans `vars` |
| En commande | La fenêtre la règle, et tous les VI du projet lisent ce réglage. Elle part de sa valeur initiale, celle de la page « Variables globales » |
| En indicateur | La fenêtre montre ce que les VI y écrivent. Sur un graphe déroulant, chaque écriture est un point, quel que soit le VI qui l'a faite |
| Une constante du projet | Toujours un indicateur : rien ne la change |
| Un bouton | Il commute, il ne s'arme pas. Un bouton armé revient à faux dès qu'un diagramme l'a lu ; or plusieurs VI lisent une globale, et le premier le désarmerait pour les autres. Pour une impulsion, le diagramme remet la globale à faux quand il l'a prise en compte |
| Les types | Ceux qui vont déjà sur une IHM : nombres, booléens, textes, tableaux, clusters, énumérations. Une file d'attente, un verrou, une référence, un objet ne s'y posent pas |
| L'arrêt du programme | « À la fermeture de la fenêtre » peut mettre à vrai une globale booléenne posée en commande : la boucle qui la lit peut alors être dans n'importe quel VI |

**Ce que Filaire en dit**, dans l'onglet « Erreurs ». Une globale que la fenêtre règle et que le diagramme écrit aussi : un avertissement — l'écriture du diagramme remplace le réglage, et c'est rarement voulu ; posez-la en indicateur si seul le diagramme l'écrit. Un bouton dont le réglage demande un armement sur une globale — un fichier écrit à la main, un élément réglé avant d'être lié à elle — : un avertissement, et il commute. Sur une face-avant, l'élément d'une globale qui n'existe plus, ou dont le type ne se montre pas : un avertissement, et l'élément est ignoré. Dans la vue web, un élément lié à une variable que ni le VI principal ni les globales du projet n'ont : une erreur, comme pour une variable du VI. Une globale posée sur une IHM ne se supprime pas de sa page : retirez d'abord son élément.

**Dans le programme.** Une globale liée à l'IHM devient, dans le C++ généré, une commande ou un indicateur de l'espace `flg` — `flrt::Control<T>`, `flrt::Indicator<T>`, les mêmes que ceux d'une face-avant (« Dans le code C++ », plus bas) — au lieu d'une variable ordinaire : chaque lecture en prend la valeur du moment sous son verrou, chaque écriture la remplace, et la fenêtre la voit. Les diagrammes n'ont rien à changer.

```cpp
namespace flg {

inline constexpr double tolerance = 0.2;          // une constante reste une constante ; la fenêtre la montre
extern flrt::Control<double> consigne;            // la fenêtre la règle, tous les VI la lisent
extern flrt::Indicator<double> tension;           // un VI l'écrit, la fenêtre la montre

}  // namespace flg
```

Un nœud de code C++, ou un fichier du dossier `code/`, qui nomme une globale liée la lit (`double c = flg::consigne;`) et lui affecte une valeur (`flg::tension = 4.2;`) comme avant. Ce qui s'applique à la valeur elle-même — `+=`, `++`, une méthode (`flg::nom.size()`), `auto` — ne se compile plus sur elle : prenez-en d'abord une copie, `flg::consigne.get()`, et affectez le résultat.

**Sans IHM**, rien ne change : pour un programme de console, `--sans-ihm`, une DLL ou une bibliothèque statique, le code généré est le même à l'octet près, que la globale soit posée sur une IHM ou non. Quand un VI s'exécute seul, depuis sa face-avant, seules les globales posées sur cette face-avant sont liées ; les autres restent des variables ordinaires.

**L'exemple, `DemoGlobalesIHM`.** Un banc de mesure dont le VI principal n'a pas une variable : il appelle « Mesurer » dix fois par seconde, jusqu'à ce que la globale « arrêter » soit vraie. « Mesurer » lit la consigne, écrit la tension et compte les mesures ; « Juger », qu'il appelle, compare l'écart à la tolérance et écrit le voyant. La vue web règle la consigne (une glissière et un champ pour la même globale) et l'arrêt, et montre la tolérance, la tension, sa courbe, le voyant et le compte. Chacun des trois VI a aussi ces globales sur sa face-avant : exécuté seul (Ctrl+R), « Mesurer » se règle et se lit sans le VI principal.

![L'onglet « Vue web » de l'exemple DemoGlobalesIHM. À gauche du canevas, la palette : le VI principal n'a ni entrée, ni sortie, ni variable locale à montrer ; dessous, la section « Variables globales » et ses six globales — consigne, tolérance, tension, dans la tolérance, mesures, arrêter —, chacune avec le nombre d'éléments qui la montrent ; puis les commandes. Au centre, la fenêtre du programme telle qu'elle s'ouvrira, « Banc de mesure », 760 × 440, à l'échelle : le cadre « Commandes » (la glissière de la consigne, son champ au clavier, la tolérance, le bouton « Arrêter ») et le cadre « Mesures » (la tension, le voyant « dans la tolérance », le compte des mesures, la courbe de la tension). La glissière « consigne » est choisie : à droite, sa fiche — « Une variable globale du projet : la fenêtre la règle, et tous les VI du projet lisent ce qu'elle a réglé », son ID, la variable liée (« consigne — DBL, globale »), sa forme, « Glissière », et son rôle, « Commande ».](docs/globales-ihm.png)

**Le format 45.** Un VI dont la face-avant montre une globale s'écrit au format 45 : l'élément porte `"global"`, l'identifiant de la globale, à la place de `"var"`, et `"role": "control"` s'il est une commande. Les autres VI gardent leur format. Le modèle d'une vue reste au format 2 : une globale s'y nomme comme une variable, par son identifiant (`g1`) ou par son nom.

## Face-avant

Chaque VI a deux faces : son diagramme, et sa face-avant. Le diagramme dit ce que le VI fait ; la face-avant montre ses entrées et ses sorties comme les boutons et les afficheurs d'un appareil, et sert à l'essayer : on règle ses commandes, on l'exécute seul, on lit ses indicateurs. C'est le banc d'essai d'un VI, à la manière de LabVIEW.

La 0.59 est le premier lot de la face-avant : celle de chaque VI, et l'exécution d'un VI seul. La 0.60 est le deuxième : les graphes. La 0.61, le troisième : la face-avant du VI principal peut être l'IHM du programme compilé, dans une fenêtre à lui (voir « L'IHM du programme », plus bas) ; sans cela, le programme du projet (F5) reste un programme de console. La 0.62 règle cette fenêtre : agrandie ou en plein écran à son ouverture, son contenu à l'échelle.

![La face-avant de « Banc », de l'exemple DemoFaceAvant, pendant qu'il tourne. À gauche, le cadre « Commandes » : l'interrupteur « alimentation », en marche ; la glissière « consigne », à 9,40 V ; la liste « unité », sur mV ; les boutons « Relever » et « Arrêter ». À droite, le cadre « Mesures » : la tension, 9,421 V ; son écriture, 9421 mV ; le voyant « au-dessus de 9 V », allumé en rouge ; le compte des tours ; la liste des quatre relevés. Au-dessus, la barre : « Exécuter ce VI », « En continu », « Arrêter », l'état « En cours… », « Valeurs », « Utiliser » et « Modifier ». Sur la ligne des onglets, le commutateur « Diagramme | Face-avant ».](docs/face-avant.png)

### Afficher la face-avant

Elle prend la place du diagramme, dans le même onglet :

| Geste | Effet |
|---|---|
| « Diagramme \| Face-avant », au bout de la ligne des onglets | passe d'une face à l'autre |
| Ctrl+E | de même |
| Le pupitre, au bout de la ligne d'un VI dans l'explorateur | ouvre le VI sur sa face-avant |
| Clic droit sur un VI de l'explorateur, « Ouvrir sa face-avant » | de même |

L'onglet porte la mention « face-avant » quand c'est elle qui est montrée. Chaque onglet garde sa face, et la session s'en souvient à la réouverture.

### Commandes et indicateurs

Rien n'est à poser : chaque entrée du VI a sa commande, chaque sortie son indicateur, placés d'office, les commandes à gauche et les indicateurs à droite, dans l'ordre des variables. Une entrée et sortie a une commande, que le diagramme écrit aussi.

Une commande a le trait épais et le fond teinté ; un indicateur a le trait fin et le fond blanc. La couleur est celle du type, la même que celle des fils. Ajouter une entrée au VI ajoute sa commande ; la retirer du diagramme la retire d'ici.

| Type | Commande | Indicateur |
|---|---|---|
| Booléen | bouton, interrupteur, case à cocher, interrupteur à bascule, interrupteur à levier, bouton lumineux | voyant, rond ou carré ; case |
| Entier, flottant | champ avec ses flèches, glissière, bouton rotatif | afficheur, barre, cadran, réservoir, thermomètre, grand afficheur, graphe déroulant |
| Énumération | liste déroulante | afficheur |
| Chaîne | champ d'une ligne, ou de plusieurs ; arbre | afficheur, d'une ligne ou de plusieurs ; arbre |
| Cluster | groupe : un élément par champ | groupe ; graphe pour un signal, graphe XY pour des abscisses et des ordonnées |
| Tableau à une dimension | saisie, comme une constante ; tableur | liste de ses éléments (un cluster par le nom de ses champs), ou texte ; tableur ; graphe pour des nombres ou des signaux, graphe XY pour des complexes ou des points |
| Autre tableau, dictionnaire, matrice, complexe | saisie, comme une constante ; tableur pour un tableau à deux dimensions, une matrice, un dictionnaire | texte ; tableur, de même ; graphe ou graphe XY pour un tableau de nombres à deux dimensions ou une matrice |
| Image, son | — | ses dimensions, sa durée |

La première forme de chaque case est celle d'office ; les graphes (0.60) ont leur partie, plus bas, les cadrans, les barres et les interrupteurs la leur (après la 0.62), le tableur et l'arbre aussi. Un champ numérique reste dans les bornes de son type : une saisie au-delà y est ramenée. Une saisie qui ne se lit pas est signalée en rouge, et la commande garde sa valeur ; Échap rend au champ sa valeur.

Une référence (une file d'attente, un verrou, une liaison, une caméra, un appareil BLE), un objet et une session d'instrument n'ont pas d'élément : la fiche de la face-avant les nomme, et le VI exécuté seul les reçoit non créés.

### Exécuter le VI seul

« Exécuter ce VI » (Ctrl+R) compile le VI s'il le faut et le lance seul, ses sous-VI avec lui, avec les valeurs de ses commandes. La console montre sa compilation et ce qu'il écrit ; la barre dit où il en est : « Compilation… », « En cours… », « Terminé », « Terminé sur une erreur (code N) », « Arrêté ».

Pendant qu'il tourne :

- chaque lecture d'une commande par le diagramme prend sa valeur du moment : dans une boucle, le VI suit ce que vous réglez ;
- chaque écriture d'une sortie se voit sur son indicateur, au plus trente fois par seconde ;
- un réglage fait pendant la compilation part dès que le programme répond ;
- « Arrêter » interrompt le programme : ce que ses indicateurs montraient reste.

Un VI sans boucle fait son calcul et finit : ses indicateurs montrent ce qu'il a écrit. « En continu » le relance dès qu'il a fini, tant que la case est cochée : ses sorties suivent ses commandes, trois fois par seconde environ. Une erreur ou « Arrêter » décoche la case.

Un indicateur que la dernière exécution n'a pas écrit garde sa valeur d'avant, estompée. Les valeurs réglées restent d'une exécution à l'autre ; elles ne sont pas enregistrées dans le VI, sauf à le demander (« Valeurs », plus bas).

Une entrée et sortie que le diagramme réécrit à chaque tour ne se règle pas utilement pendant que le VI tourne : sa prochaine écriture recouvre ce que vous y mettez. Sa valeur de départ, elle, vient bien de la face-avant.

### Action mécanique d'un bouton

La fiche d'une commande booléenne dit quand sa valeur change, et si elle revient d'elle-même. Ce sont les six actions de LabVIEW :

| Action | Ce qu'elle fait |
|---|---|
| Commutation à l'appui | bascule quand on appuie, et reste : un interrupteur |
| Commutation au relâchement | bascule quand on relâche, si le pointeur est encore sur le bouton |
| Commutation jusqu'au relâchement | vraie tant qu'on appuie, fausse dès qu'on relâche |
| Armement à l'appui | vraie dès qu'on appuie ; revient à faux quand le diagramme l'a lue une fois |
| Armement au relâchement | vraie quand on relâche ; revient à faux quand le diagramme l'a lue une fois |
| Armement jusqu'au relâchement | vraie dès qu'on appuie ; revient à faux une fois lue et relâchée |

Un bouton arme au relâchement, d'office : un clic, une lecture. C'est ce qu'il faut à un « Arrêter » ou à un « Relever » lus dans une boucle. Un interrupteur et une case à cocher commutent à l'appui. Au clavier, Espace et Entrée appuient, et leur relâchement relâche.

Un armement se lit dans une boucle : la valeur reste vraie jusqu'à sa lecture, quel que soit le temps que le diagramme met à y venir, et un clic n'est jamais perdu. Une écriture de la variable par le diagramme défait l'armement.

Pour un champ, une glissière ou un texte, « Prise en compte » choisit quand le programme reçoit la valeur : pendant la saisie (à chaque frappe, à chaque pas du glissement) ou à la validation (Entrée, la sortie du champ, le relâchement). D'office : pendant le glissement pour une glissière, à la validation pour un champ.

### Modifier : disposer et régler

La barre de la face-avant a deux modes. « Utiliser » : les commandes se règlent. « Modifier » : un clic choisit un élément au lieu de le régler.

| Geste, en mode « Modifier » | Effet |
|---|---|
| Clic sur un élément ; Maj+clic | le choisit ; l'ajoute au choix |
| Un cadre tracé sur le fond de la feuille ; avec Maj | choisit les éléments qu'il touche ; les ajoute au choix |
| Glisser | déplace les éléments choisis, sur une grille de 10 |
| Les flèches | les déplacent d'un pas |
| La poignée du bord droit | redimensionne |
| Suppr | retire les éléments choisis |
| Ctrl+A ; Échap, ou un clic sur le fond | tout choisir ; ne rien choisir |
| « Aligner… », dans la barre | range les éléments choisis — les aligne, les répartit, leur donne la même taille : « Ranger les éléments », plus bas |
| Ctrl+Z, Ctrl+Y | annuler, refaire |
| Clic droit sur un élément | le choisit ; sa forme, « Aligner », le montrer sur le diagramme, le remettre à sa place d'office, le retirer |
| Clic droit sur la feuille | ajouter un texte, un cadre ; poser une variable locale ; remettre un élément retiré ; tout remettre en place |

La fiche d'un élément choisi porte son ID, puis le règle : sa forme ; son libellé (vide : le nom de la variable) ; pour un nombre, son minimum, son maximum, son pas, son unité, écrite après la valeur, et ses décimales ; pour un booléen, son action mécanique, le texte du bouton, les textes « à vrai » et « à faux », la couleur du voyant ; pour une chaîne, une ligne ou plusieurs. Un cadran, un bouton rotatif, une barre, un réservoir, un thermomètre y règlent aussi leur échelle — ses graduations, ses zones de couleur, son repère : voir « Cadrans, barres, interrupteurs », plus bas. Tout élément y règle enfin son état — grisé, invisible — et son apparence — ses lettres, son fond, sa bordure : voir « L'état et l'apparence d'un élément », plus bas.

**L'ID d'un élément** (après la 0.62) le désigne, dans le nœud « Propriétés » par exemple (« Régler un élément depuis le diagramme », plus bas). Un texte, un cadre, un panneau, des onglets, une barre de menus en ont un d'office — « Texte1 », « Cadre1 », « Panneau1 », « Onglets1 », « Menu1 », le premier numéro libre — ; le champ « ID » le change : une lettre, puis des lettres sans accent, des chiffres, « - » ou « _ », quarante caractères au plus, et pas l'ID d'un autre de la même face-avant. Un élément lié à une variable a le nom de sa variable : le champ renomme la variable, partout où elle sert. Celui d'une variable globale se lit seulement.

![La même face-avant en mode « Modifier », le bouton « Relever » choisi, sa poignée au bord droit. À droite, sa fiche : « Commande — booléen », son ID, la forme « Bouton », le libellé, l'action mécanique « Armement au relâchement » et ce qu'elle fait, le texte du bouton ; puis son état — « Grisé », « Invisible » — et son apparence — « Police », « Taille des lettres », « Gras »…](docs/face-avant-fiche.png)

Retirer une entrée ou une sortie ne la retire pas du VI : son élément n'est plus montré, et le menu de la feuille le remet. Le VI exécuté seul la garde, avec sa valeur initiale.

Un texte et un cadre sont des décors : ils rangent et nomment, sans rien régler. Leur fiche règle leur allure : la taille, la graisse, l'alignement et la couleur d'un texte ; l'état et l'apparence de l'un comme de l'autre.

### Variables locales

Une variable locale du VI n'a pas d'élément d'office. Le menu de la feuille la pose : en indicateur, qui montre ce que le diagramme y écrit, ou en commande, que le diagramme lit et que vous réglez pendant qu'il tourne. Sa fiche change son rôle. C'est la sonde du pauvre : poser en indicateur une variable où l'on écrit une valeur intermédiaire la donne à voir pendant l'exécution.

Une **variable globale** du projet se pose de même, depuis le même menu (après la 0.62) : « Poser une variable globale en indicateur », « … en commande ». Tous les VI la lisent et l'écrivent : voir « Une variable globale sur une IHM », plus haut.

On ne crée pas de variable depuis la face-avant : une variable vit par ses nœuds du diagramme. Créez-la là ; son élément arrive ici. Seule exception, depuis la 0.60 : « Ajouter un graphe… », qui crée la variable du graphe et pose son écriture sur le diagramme.

### Graphes

Un graphe est une forme d'indicateur (0.60). Ce qu'il trace dépend du type de sa variable ; sa fiche, « Forme », le propose quand ce type se trace.

![La face-avant d'« Oscilloscope », de l'exemple DemoGraphes, pendant qu'il tourne. À gauche, le cadre « Réglages » : trois glissières, la fréquence à 50 Hz, l'amplitude à 1,80 V, le bruit à 0,05 V ; la crête, près de 1,9 V ; les tours, 83 ; le bouton « Arrêter ». À droite, en haut, le graphe « signal » : deux périodes d'une sinusoïde un peu bruitée, de −1,8 à 1,8 V, sur un axe « temps (s) » qui va de 0 à 0,04. En bas, le graphe déroulant « valeur efficace », avec sa légende : la valeur efficace en bleu et la crête en orange, deux courbes qui montent d'une marche au tour 45, là où l'amplitude a été réglée.](docs/graphes.png)

| Graphe | Ce qu'il trace | Types |
|---|---|---|
| Graphe déroulant | un nombre au fil du temps : chaque écriture de la variable ajoute un point | entier, flottant |
| Graphe | un tableau d'un coup : une courbe ; plusieurs, une par ligne | tableau de nombres ; tableau à deux dimensions, matrice ; signal, tableau de signaux ; tableau de complexes (sa partie réelle et sa partie imaginaire) |
| Graphe XY | des points, par leurs deux coordonnées | tableau de complexes (réel en X, imaginaire en Y) ; cluster de deux tableaux de nombres (X puis Y), ou tableau de tels clusters ; tableau de clusters de deux nombres ; tableau à deux dimensions ou matrice, dont la première ligne donne les abscisses |

**Le graphe déroulant.** Le programme garde lui-même chaque écriture de la variable, avec son instant : la page les reçoit toutes, quel que soit le rythme de la boucle. Sa fiche règle :

- « Historique » : le nombre de points gardés, 1 024 d'office, 65 536 au plus. Les plus anciens s'effacent ;
- « Axe X » : le numéro du point, ou le temps écoulé depuis le lancement, en secondes ;
- « À chaque exécution » : le graphe continue, ou s'efface. S'il continue, « En continu » lui ajoute un point à chaque exécution d'un VI sans boucle ; « Effacer le graphe », dans son menu, le vide.

Une boucle sans attente qui écrit plus de points que l'historique entre deux rafraîchissements n'en montre que les derniers.

**Le signal.** Un tableau n'a pas d'unité sur son axe X : ses points sont numérotés. Deux façons de lui donner des abscisses. Dans la fiche du graphe, « Origine de X » et « Pas de X » : `0.001` pour un point par milliseconde. Ou par un signal, quand le pas vient du diagramme : un cluster du projet qui réunit les valeurs et leur pas.

| Champ | Type | Rôle |
|---|---|---|
| `Y` | tableau de nombres | les valeurs |
| `t0` | nombre | l'abscisse de la première ; facultatif |
| `dt` | nombre | l'écart entre deux valeurs |

« Ajouter un type ▾ › Signal », sur la page des types, l'ajoute au projet ; « Ajouter un graphe de signal », sur la face-avant, aussi. « Assembler » le construit : on y relie le tableau et son pas. Un tableau de signaux donne plusieurs courbes, chacune avec son pas.

Le graphe reconnaît un signal à ses champs, non à son nom : tout cluster qui a un seul tableau de nombres et un nombre nommé `dt` (ou `dx`, `pas`) ; son origine, s'il en a une, se nomme `t0` (ou `x0`, `origine`). Vos propres clusters de mesure se tracent donc ainsi, avec leurs autres champs.

Le signal n'est pas un type de base de Filaire : les blocs de la famille Signal prennent et rendent des tableaux. On assemble le signal à la sortie.

![La face-avant de « Main », de DemoGraphes, exécuté. À gauche, deux glissières, la fréquence à 120 Hz et le bruit à 0,30 V, et la fréquence mesurée : 119,9 Hz. À droite, deux graphes de signaux. En haut « signal », une sinusoïde bruitée sur un axe « temps (s) » de 0 à 0,5. En bas « spectre », sur un axe « fréquence (Hz) » de 0 à 500 : une raie seule, à 120 Hz ; le pointeur est dessus, et l'étiquette dit « fréquence (Hz) = 120 », « 1.00315 spectre ».](docs/graphes-signal.png)

**Plusieurs courbes.** Un tableau à deux dimensions, une matrice, un tableau de signaux en donnent une par ligne. Pour réunir des variables distinctes, « Tracer aussi », dans la fiche : les autres indicateurs de la face-avant qui se tracent de la même façon y ont leur case. Une sortie du VI tracée ainsi peut être retirée de la face-avant (son menu, « Retirer de la face-avant ») : elle reste sur le graphe. Une variable locale, elle, doit y rester posée.

La légende paraît dès deux courbes. « Noms des courbes » les renomme, un nom par ligne. Les couleurs vont dans un ordre fixe (bleu, orange, turquoise, jaune…), huit au plus : les courbes suivantes sont grises. En points, chaque courbe a aussi sa marque.

**Les axes et le tracé**, dans la fiche :

| Réglage | Effet |
|---|---|
| Nom de l'axe X, de l'axe Y | écrit le long de l'axe ; l'unité de l'indicateur, à défaut, nomme l'axe Y |
| Y minimum, Y maximum ; X minimum, X maximum | une borne réglée tient ; vide, elle est automatique : une échelle ronde autour des courbes en Y, du premier au dernier point en X |
| Origine de X, Pas de X | les abscisses d'un tableau |
| Tracé | une ligne, des points, ou les deux ; des complexes sur un graphe XY sont des points d'office |
| Repère (graphe XY) | orthonormé : une unité a la même longueur sur les deux axes |

![La face-avant de « Constellation », de DemoGraphes, exécuté : 400 symboles, un bruit de 0,12. Le graphe XY « points », sur un repère orthonormé de −2 à 2, « en phase (I) » en X et « en quadrature (Q) » en Y : quatre nuages de points, autour de 1 + i, −1 + i, −1 − i et 1 − i.](docs/graphes-xy.png)

**Lire et agrandir**, en mode « Utiliser » :

| Geste | Effet |
|---|---|
| Le pointeur sur le graphe | un trait suit l'abscisse du point le plus proche ; une étiquette donne la valeur de chaque courbe. Sur un graphe XY : le point le plus proche, ses deux coordonnées |
| Faire glisser | agrandit le rectangle tiré ; un trait presque horizontal, l'axe X seul ; presque vertical, l'axe Y seul |
| Double-clic, « Échelle auto » | revient à l'échelle de la fiche |
| Clic sur un nom de la légende | cache la courbe, ou la remontre |
| Clic droit | « Échelle automatique », « Effacer le graphe » (déroulant), « Copier les valeurs », « Enregistrer l'image… » |

Le zoom et les courbes cachées tiennent d'une exécution à la suivante ; ils ne s'enregistrent pas avec le VI. « Copier les valeurs » met les courbes montrées dans le presse-papiers, en colonnes séparées par des tabulations : une colonne d'abscisses commune quand elles ont les mêmes, une par courbe sinon.

**Poser un graphe.**

| Depuis | Geste | Effet |
|---|---|---|
| Le diagramme | clic droit sur une sortie, « Tracer sur un graphe… » | une variable locale, reliée, dont l'indicateur est le graphe qui convient au type |
| Le menu des blocs | « Variables › Graphes » | l'écriture d'un graphe, à relier : la variable prend le type de ce qu'on y relie |
| La face-avant | clic droit sur la feuille, « Ajouter un graphe… » | le graphe, là où l'on a cliqué, et son écriture sur le diagramme, sous le reste |
| Un indicateur | sa fiche, « Forme » | l'indicateur devient un graphe, ou redevient une liste |

**De grands tableaux.** Une courbe plus longue que le graphe n'est large est ramenée à une colonne par pixel, où son plus bas et son plus haut restent : cent mille points se tracent, et un pic ne disparaît pas. Un tableau est envoyé en entier à chaque changement : un état lourd espace les suivants (50 ms de plus par mégaoctet, une demi-seconde au plus). Un nuage de plus de 20 000 points n'est dessiné qu'en partie.

**La console.** Exécuté depuis sa face-avant, un VI écrit ses sorties à la fin, sauf celles qu'un graphe montre. Une ligne de plus de 20 000 caractères, d'où qu'elle vienne, n'y est montrée qu'à son début, avec la mention « ligne trop longue » : le programme l'a écrite entière, c'est la page qui ne la montre pas.

### Cadrans, barres, interrupteurs

*Fait après la 0.62, pas encore dans une version numérotée : c'est le premier lot de votre demande du 28 décembre. Vérifié sous Linux, l'éditeur et la fenêtre du programme joués dans Chromium ; jamais dans Edge ni sous un vrai Windows.*

Un nombre et un booléen ont huit formes de plus, sur la face-avant d'un VI comme dans une vue web. Elles se choisissent où les autres se choisissent : « Forme », dans la fiche d'un élément ; le clic droit sur l'élément ; la palette de l'onglet « Vue web ».

![La fenêtre du programme de l'exemple DemoTableauDeBord, sombre, pendant qu'il tourne : « Tableau de bord ». En haut, quatre cadres. « Régime moteur » : un cadran à aiguille de 0 à 55, gradué à 13.8, 27.5 et 41.3, quatre petits traits entre deux graduations, son arc vert puis rouge à partir de 45 ; l'aiguille est à 45, au bord du rouge, « 45.0 » en grands chiffres au centre, « RPS » dessous. « Vitesse » : « 21.5 » en très grands chiffres bleus, « m/s » à côté. « Température » : « 84.9 °C » en grands chiffres orange, et dessous une barre de 0 à 120, orange, remplie à plus des deux tiers, un repère rouge à 95. « Réservoir » : une cuve bleue graduée de 0 à 100, presque pleine, « 95 % » dessous. En bas, le cadre « Commandes » : un bouton rotatif gradué comme le cadran, tourné à « 45.0 RPS » ; le bouton lumineux « Marche », son témoin allumé ; le bouton « Faire le plein » ; l'interrupteur à bascule « ventilateur », sur « O », « à l'arrêt » ; le voyant carré « surchauffe », éteint, « non » ; le bouton « Arrêter ».](docs/tableau-de-bord.png)

| Forme | Pour | Ce qu'elle montre |
|---|---|---|
| Cadran | l'indicateur d'un nombre | une aiguille sur un arc gradué de 240°, ouvert vers le bas ; la valeur en grands chiffres au centre, son unité dessous |
| Réservoir | l'indicateur d'un nombre | une cuve qui se remplit, son échelle à gauche, la valeur dessous |
| Thermomètre | l'indicateur d'un nombre | une colonne sur son bulbe, son échelle à gauche, la valeur dessous |
| Grand afficheur | l'indicateur d'un nombre | la valeur en grands chiffres, son unité à côté ; « Taille des lettres », en pixels : 40 d'office |
| Bouton rotatif | la commande d'un nombre | un bouton que l'on tourne, son échelle autour de lui, la valeur dessous |
| Interrupteur à bascule | la commande d'un booléen | deux touches, « O » et « I » : celle de l'état est marquée |
| Interrupteur à levier | la commande d'un booléen | un levier, en haut à vrai, en bas à faux |
| Bouton lumineux | la commande d'un booléen | un bouton dont le témoin s'allume quand la valeur est vraie |

Ce qui existait a des réglages de plus : une barre et une glissière se dressent (« Sens : debout » ; un réservoir et un thermomètre sont toujours debout), une barre se gradue, et un voyant est rond ou carré (« Contour »).

**L'échelle.** Un cadran, un bouton rotatif, une barre, un réservoir et un thermomètre ont une échelle, que règle leur fiche. « Minimum » et « Maximum » sont ses deux bouts : 0 et 100 d'office. « Graduations » la trace. Ses deux bouts sont toujours écrits, et Filaire choisit le nombre de divisions pour que les autres tombent rond : de 0 à 100, on lit 0, 20, 40, 60, 80 et 100 ; de 0 à 120, de 20 en 20 ; de -50 à 50, de 25 en 25 ; et quatre divisions à défaut — de 0 à 55 : 0, 13.8, 27.5, 41.3 et 55. L'échelle d'un entier a des graduations entières tant qu'elle s'y prête : de 0 à 3, on lit 0, 1, 2 et 3 ; de 0 à 255, de 51 en 51. « Divisions » en impose un autre, de 1 à 50 ; vide, Filaire choisit. De petits traits partagent chaque division. « Valeur en chiffres » écrit la valeur : au centre d'un cadran, sous un réservoir, à côté d'une barre. « Repère » pose un trait en travers de l'échelle, à la valeur que vous dites : un seuil, une consigne. Une barre garde l'allure qu'elle avait : sans graduations, tant que vous ne les demandez pas.

**Les zones de couleur.** « + Zone » en ajoute une, « × » la retire. Chaque zone commence à sa valeur (« À partir de ») et va jusqu'à la suivante, la dernière jusqu'en haut de l'échelle ; sous la première, l'élément garde sa couleur. Un cadran et un bouton rotatif en colorent leur arc. Une barre, un réservoir et un thermomètre prennent tout entiers la couleur de la zone où est la valeur : une barre qui passe son seuil devient rouge d'un coup.

**La couleur.** « Couleur » remplace la couleur du type pour ce que l'élément dessine — l'arc d'un cadran, ce que remplit une barre, les chiffres d'un grand afficheur, le témoin d'un bouton lumineux, un voyant allumé : verte, rouge, orange ou bleue, que chaque thème teint à sa façon, ou « Autre… », qui s'écrit `#c00000` et reste la même dans les deux thèmes. Sans elle, un élément a la couleur du type de sa variable ; un voyant et un bouton lumineux sont verts.

**Tourner un bouton rotatif.** À la souris, en le tirant autour de son centre, ou d'un clic sur son échelle ; au clavier, les flèches d'un pas, Page précédente et Page suivante de dix, Début et Fin aux bornes. Par l'ouverture du bas, on ne saute pas d'un bout de l'échelle à l'autre. « Pas » dit ce qu'ajoute un cran : 1 d'office, ou le deux-centième de l'échelle pour un flottant. Sa valeur part à chaque pas, comme celle d'une glissière ; avec « Prise en compte : à la validation », au relâchement.

**Les interrupteurs et le bouton lumineux.** Un interrupteur à bascule et un interrupteur à levier se règlent comme un interrupteur : son action mécanique, ses textes « à vrai » et « à faux ». Un bouton lumineux a les six actions mécaniques d'un bouton ; d'office il commute à l'appui, et son témoin reste allumé tant que la valeur est vraie.

![L'onglet « Vue web » de l'exemple DemoTableauDeBord, le cadran du régime choisi. À gauche, la palette, sur ses commandes — bouton, bouton lumineux, interrupteur, interrupteur à bascule, interrupteur à levier, case à cocher, champ, glissière, bouton rotatif, champ de texte — et ses indicateurs — voyant, afficheur, grand afficheur, barre, cadran, réservoir, thermomètre… Au centre, la fenêtre du programme, sombre, 1000 × 520, telle qu'elle s'ouvrira : le cadran, les deux grands afficheurs, la barre et son repère, le réservoir, le bouton rotatif, le bouton lumineux, l'interrupteur à bascule, le voyant carré. À droite, la fin de la fiche du cadran : son minimum (0) et son maximum (55), son unité (RPS), ses décimales, sa couleur (« Vert »), « Valeur en chiffres » et « Graduations » sur « Oui », « Divisions » et « Repère » vides, puis « Zones de couleur » — une zone, à partir de 45, « Rouge », et le bouton « + Zone » — ; enfin sa place et sa taille.](docs/elements.png)

**Dans une vue web.** La palette de l'onglet « Vue web » a ces formes sous « Commandes » et « Indicateurs », et la fiche d'un élément les mêmes réglages. Une vue qui se sert d'une des huit formes nouvelles est écrite au format 4 de `vue.ihm.json` : un Filaire d'avant refuse de l'ouvrir, et le dit. Une barre debout, un voyant carré, une couleur ne changent pas le format ; le format des VI ne change pas non plus, et sur une face-avant, un Filaire d'avant dessine à la place d'une forme nouvelle la forme d'office du type — un afficheur pour un cadran, un champ pour un bouton rotatif, un bouton pour un interrupteur à bascule —, sans toucher à ce qui est écrit.

**L'exemple.** `DemoTableauDeBord` est le tableau de bord d'un moteur simulé, à l'image de celle que vous avez envoyée. Tant que « Marche » est allumé et qu'il reste du carburant, le régime rejoint la consigne, que règle le bouton rotatif ; passé 45 RPS, l'aiguille du cadran est dans le rouge. La température monte avec le régime, moins haut quand le ventilateur tourne ; passé 95 °C, la barre devient rouge et le voyant « surchauffe » s'allume. Le réservoir se vide d'autant plus vite que le moteur tourne, et « Faire le plein » le remplit. La fenêtre est celle d'une vue web, au thème sombre ; la face-avant du VI (Ctrl+E) montre les mêmes variables avec un thermomètre et un interrupteur à levier.

**Ce qui n'y est pas encore.** Un cadran n'a qu'une aiguille, et son arc ne se règle pas ; on ne tire pas son aiguille : c'est le bouton rotatif qui règle. Une échelle est linéaire. Les nombres s'écrivent avec un point. Les cinq autres lots des éléments de votre demande du 28 décembre sont faits depuis : ranger les éléments ; régler leur apparence et leur état — police, bordure, fond, grisé, invisible — ; poser un panneau, des onglets et une barre de menus, dans une vue web comme sur une face-avant ; un tableur, un arbre (« Ranger les éléments », « L'état et l'apparence d'un élément », « Un panneau, des onglets », « Une barre de menus », « Un tableur, un arbre », ci-dessous ; pour une vue, « Un panneau, des onglets » et « Une barre de menus », dans « Une vue web à la place de la face-avant »). La fenêtre de bureau d'une vue dessine ces formes depuis le 29 décembre (« Une fenêtre de bureau, sans navigateur », plus bas).

### Ranger les éléments

*Fait après la 0.62, pas encore dans une version numérotée : c'est le deuxième lot de votre demande du 28 décembre. Vérifié sous Linux, l'éditeur joué dans Chromium ; jamais dans Edge ni sous un vrai Windows.*

Plusieurs éléments choisis se rangent d'un geste, sur la face-avant d'un VI en mode « Modifier » comme dans l'onglet « Vue web ». Les gestes sont aux quatre mêmes endroits, sous les mêmes noms : « Aligner… », dans la barre ; « Aligner », au clic droit sur un des éléments choisis ; les boutons « Ranger », dans la fiche de plusieurs éléments ; « Aligner », « Répartir » et « Même taille », au menu « Édition ». Une ligne est grisée quand elle n'aurait rien à faire.

| Geste | Effet |
|---|---|
| « À gauche », « À droite », « En haut », « En bas » | Les éléments choisis viennent sur ce bord de ce qui les entoure : à gauche, celui qui était le plus à gauche ne bouge pas |
| « Centrer en X » | Ils se rangent l'un sous l'autre, leurs centres sur une même verticale : l'axe de ce qui les entoure |
| « Centrer en Y » | Ils se rangent côte à côte, leurs centres sur une même horizontale |
| « Répartir en largeur », « Répartir en hauteur » | Avec trois éléments ou plus : les deux du bout restent où ils sont, les autres se rangent entre eux, le même vide entre deux voisins |
| « Même largeur » | Ils prennent la largeur du plus large |
| « Même hauteur » | Ils prennent la hauteur du plus haut — ceux-là seuls dont la hauteur se règle : un graphe, un cadran, un réservoir, une liste, un tableur, un arbre, un cadre. Un champ, un bouton gardent la leur |
| Un seul élément choisi : « Centrer en X dans la fenêtre », « Centrer en Y dans la fenêtre » | Il vient au milieu de la fenêtre du programme. Dans une vue web, toujours ; sur une face-avant, quand elle est l'IHM du programme : la fenêtre est alors la zone « Fenêtre du programme ». Posé dans un panneau ou dans des onglets d'une vue web, il vient au milieu de leur intérieur, et la ligne le dit : « Centrer en X dans son conteneur » |

Chaque geste s'annule d'un coup (Ctrl+Z). Une place rangée est au pixel : centrer des éléments de largeurs différentes ne tombe pas sur la grille. Ce qu'on a rangé le reste quand on le déplace : à la souris, l'élément qu'on tire vient sur la grille, et les autres le suivent du même pas, au lieu d'y revenir chacun de son côté ; aux flèches, sur une face-avant, c'est le coin de ce qui est choisi qui vient sur la grille.

**Sur une face-avant.** Tant que rien n'a été déplacé, la feuille range les éléments d'office : les commandes à gauche, les indicateurs à droite. Ranger fixe la place de tous — aucun de ceux que vous n'avez pas choisis ne bouge. « Tout remettre en place », au clic droit sur la feuille, les rend à leurs colonnes.

### L'état et l'apparence d'un élément

*Fait après la 0.62, pas encore dans une version numérotée : c'est le troisième lot de votre demande du 28 décembre. Vérifié sous Linux, l'éditeur et la fenêtre du programme joués dans Chromium ; jamais dans Edge ni sous un vrai Windows — où sont les polices que vous nommerez.*

La fiche d'un élément a deux titres de plus, « État » et « Apparence », sur la face-avant d'un VI en mode « Modifier » comme dans l'onglet « Vue web » : pour un élément lié à une variable, et pour un texte, un cadre, un autre décor. Tant que vous n'y touchez pas, l'élément garde l'allure de sa forme.

| Réglage | Effet |
|---|---|
| « Grisé » | L'élément est pâli, sans couleur, et ne se règle plus : ni la souris ni le clavier ne l'atteignent, la touche Tab le saute. Sa valeur reste tenue à jour |
| « Invisible » | La fenêtre du programme ne le montre pas, et sa place reste vide ; il reçoit toujours sa valeur. Dans l'éditeur il se voit, très pâle, dans un pointillé : il se choisit et se règle encore |
| « Police » | Celle de la forme ; « Sans empattements » (celle de la fenêtre), « À empattements », « À chasse fixe » ; ou « Autre… » : le nom d'une police du PC. Le libellé de l'élément la prend aussi |
| « Taille des lettres » | En pixels, de 6 à 400. Une case, un bouton grandissent avec leurs lettres |
| « Gras », « Italique » | « Oui » ou « Non ». Un bouton, un texte, le titre d'un cadre, les chiffres d'un grand afficheur et d'un cadran sont gras d'office, et se rendent maigres |
| « Couleur des lettres » | Les lettres du corps de l'élément, et ce qui est tracé avec elles : les graduations d'une échelle, ce qu'un graphe écrit |
| « Couleur du libellé » | Le nom écrit au-dessus de l'élément : de quoi le lire sur un cadre dont vous avez réglé le fond |
| « Couleur du fond » | La case d'un champ, la face d'un bouton, l'intérieur d'un cadre, le fond d'un graphe |
| « Couleur de la bordure », « Épaisseur de la bordure », « Arrondi » | Le trait qui entoure le corps de l'élément : sa couleur ; son épaisseur en pixels, de 0 à 20 (0 : sans bordure) ; le rayon de ses coins, de 0 à 100 |

Ces réglages portent sur le corps de l'élément — la case d'un champ, la face d'un bouton. Son libellé n'en prend que la police, et a sa couleur à lui.

**Ce que chaque forme prend.** La fiche ne montre que les réglages qui conviennent à la forme. Un bouton, un champ, une liste, un tableur, un arbre, un groupe, une barre, un cadre les ont tous. Un interrupteur, une case à cocher n'ont pas d'épaisseur de bordure : leur dessin en dépend. Un voyant, une glissière n'ont que les lettres ; un cadran aussi, sans leur taille, qui suit la sienne ; un bouton rotatif de même, avec la couleur de son fond et de sa bordure. Un réservoir, un thermomètre ne prennent du fond et de la bordure que la couleur. Un graphe a la police et la couleur de ce qu'il écrit, son fond, sa bordure. Un grand afficheur n'a pas d'autre couleur des lettres que sa « Couleur ». Une image n'a que la bordure et l'arrondi ; un bloc de HTML, que l'état : son apparence est dans son HTML.

**Les couleurs.** Une couleur est une de celles qui ont un nom — verte, rouge, orange, bleue, que chaque thème teint à sa façon —, ou « Autre… » : un code (`#c00000`), le même dans les deux thèmes, écrit dans le champ ou choisi dans la palette à côté. La première ligne de la liste (« Celle de la fenêtre », « Celui de la forme ») retire le réglage. Sur un fond que vous avez réglé, sans couleur des lettres, les lettres prennent d'elles-mêmes l'encre qui s'y lit : sombre sur un fond clair, claire sur un fond sombre — un champ au fond jaune reste lisible dans une fenêtre sombre.

**Les polices.** Le programme n'emporte pas de fichier de police : une police se nomme, et c'est le PC où le programme tourne qui doit l'avoir. « Autre… » ouvre un champ où écrire son nom — `Segoe UI`, `Consolas` ; il propose celles de Windows —, ou plusieurs, séparés par des virgules : la première que le PC a est prise. Là où aucune n'est installée, l'élément garde la police de la fenêtre. La fiche vous prévient quand le PC où vous dessinez n'a pas celle que vous avez écrite ; elle ne sait rien de celui où le programme tournera.

**Plusieurs éléments à la fois.** La fiche de plusieurs éléments choisis a les deux mêmes titres, sous ses boutons « Ranger » : elle règle ensemble leur état, et ce que toutes leurs formes prennent de l'apparence. Un réglage qui n'a pas la même valeur partout dit « (différents) », et rien ne change tant que vous n'en choisissez pas une. Un geste s'annule d'un coup (Ctrl+Z).

**Un texte, un cadre.** Sur une face-avant, un texte règle maintenant sa taille, sa graisse, son alignement et sa couleur, comme dans une vue web ; un texte et un cadre y ont leur état et leur apparence. La couleur d'un texte se choisit dans la même liste que les autres couleurs.

**Dans les fichiers.** Ce sont des réglages de plus sur l'élément — `dimmed`, `invisible`, `font`, `size`, `bold`, `italic`, `ink`, `labelInk`, `fill`, `border`, `borderWidth`, `radius` —, absents tant qu'ils valent ce que vaut la forme. Ni le format des VI ni celui de `vue.ihm.json` ne changent : un Filaire d'avant garde ces réglages, et dessine l'élément sans eux. Une page reprise à la main les garde aussi.

**Depuis le diagramme.** Un nœud « Propriétés » lit et écrit ces réglages pendant que le programme tourne : griser une commande tant qu'elle n'a pas de sens, cacher un élément, colorer un fond (« Régler un élément depuis le diagramme : le nœud « Propriétés » », plus bas).

**Ce qui n'y est pas encore.** Pas de souligné, pas de style de trait pour une bordure, ni ombre ni dégradé. Le libellé n'a ni taille ni graisse à lui. Une fenêtre de bureau montre tous ceux qui y sont (« Une fenêtre de bureau, sans navigateur », plus bas).

### Un panneau, des onglets

*Fait après la 0.62, pas encore dans une version numérotée : c'est le quatrième lot de votre demande du 28 décembre, pour la face-avant d'un VI — « l'idéal serait que tous cela soit sur les differents types d'IHM ». Vérifié sous Linux, l'éditeur et la fenêtre du programme joués dans Chromium ; jamais dans Edge ni sous un vrai Windows.*

La face-avant d'un VI a les deux conteneurs d'une vue web, dessinés de la même façon : un **panneau** — un rectangle et son cadre, avec une barre de titre s'il a un titre — et des **onglets** — plusieurs contenus à la même place, dont la feuille montre un à la fois. Ce qu'on y pose — une commande, un indicateur, un graphe, un texte, un autre conteneur — se déplace, se grise et se cache avec eux.

![La face-avant du VI « Main » d'un projet « Atelier », en mode « Modifier », après une exécution. À gauche, le panneau « Réglages », sous sa barre de titre : la glissière de la consigne, à 8,00 V ; le gain ; la commande de texte « onglet », qui vaut « mesures » ; le bouton « Arrêter ». À droite, des onglets, choisis : leur barre a trois onglets, « Mesures », marqué, « Journal » et « Aide », et leur contenu montre celui de « Mesures » — le graphe déroulant « tension au fil des tours », dont la courbe monte d'une marche de 5 à 8 V. Dans la fiche : « 3 onglets. Celui-ci a 1 élément » ; « Onglet montré », « 1. Mesures » ; « Titre de l'onglet », « Mesures » ; « Nom de l'onglet », « mesures » ; les boutons « Ajouter », « Vers le début », « Vers la fin », « Supprimer » ; « Barre d'onglets », « En haut » ; « Variable de l'onglet montré », « onglet — chaîne, commande » ; « Dans », « La feuille » ; puis l'état et l'apparence.](docs/face-onglets.png)

| Geste, en mode « Modifier » | Effet |
| --- | --- |
| Clic droit sur la feuille, « Ajouter un panneau », « Ajouter des onglets » | Le conteneur arrive là où l'on a cliqué, choisi, derrière ce qui est déjà posé : un panneau titré « Panneau », des onglets avec « Onglet 1 » et « Onglet 2 » |
| Lâcher un élément sur un panneau, sur des onglets | Il y entre — dans des onglets, sur celui qu'on voit — ; lâché sur la feuille, il en sort. Le conteneur visé s'entoure d'un pointillé pendant le geste, et c'est celui du dessus, sous la souris, qui reçoit |
| « Dans » et « Onglet », dans la fiche d'un élément ; « Sortir de… » et « Mettre sur l'onglet », au clic droit | Les mêmes gestes sans la souris. Le panneau, les onglets s'y disent par leur ID, « Panneau1 » ; « La feuille », dans « Dans », en sort l'élément |
| Un clic sur un onglet | Montre son contenu, en « Modifier » comme en « Utiliser » ; en « Modifier », il choisit aussi les onglets, dont la fiche règle cet onglet-là (« Onglet montré ») |
| « Ajouter », « Vers le début », « Vers la fin », « Supprimer », dans la fiche d'onglets | Un onglet de plus ; sa place dans la barre ; le retirer, avec ce qui est posé dessus — il en reste toujours un. « Titre de l'onglet » est ce qu'écrit la barre ; « Nom de l'onglet », ce que dit une variable de texte. « Barre d'onglets » la met en haut, en bas, à gauche, à droite, ou la cache |
| Un clic dans l'intérieur d'un conteneur ; un geste qui y commence | Le choisit ; trace un cadre de sélection, qui ne prend que ses éléments. Un conteneur se déplace par son bord, sa barre de titre ou sa barre d'onglets |
| Suppr sur un conteneur | Retire ce qu'il contient, et le dit : un décor est supprimé, une variable locale ou globale quitte la face-avant, une entrée ou une sortie en est retirée — « Remettre », au clic droit sur la feuille, la rend. Ctrl+Z rend le tout |

La place d'un élément contenu se compte **du coin de l'intérieur** de son conteneur — sous la barre de titre d'un panneau, à côté de la barre d'onglets. Ce qui dépasse de l'intérieur est coupé, et rien n'y défile. Un conteneur se pose dans un autre, jusqu'à huit l'un dans l'autre ; un élément est sur **un seul onglet**. Les conteneurs se dessinent **derrière** ce qui est posé sur la feuille, comme un cadre. Ce qu'un onglet cache ne se choisit pas : on ne déplace ni ne supprime ce qu'on ne voit pas. « Aligner… » compare les places telles qu'on les voit, et un élément seul, posé dans un conteneur, s'y centre ; les flèches avancent sur la grille de l'intérieur. « Remettre à sa place d'office » sort un élément de son conteneur. L'état et l'apparence d'un conteneur — ses lettres, son fond, sa bordure, « Grisé », « Invisible » — sont ceux de tout élément (« L'état et l'apparence d'un élément », ci-dessus).

**La variable de l'onglet montré**, dans la fiche d'onglets, lie le diagramme à l'onglet qu'on voit : une variable que la face-avant montre — une entrée, une sortie, une variable locale ou globale qu'on y a posée —, qui est un **nombre**, le rang de l'onglet à partir de 0, ou un **texte**, son nom.

| Sa variable est | Ce qui se passe |
| --- | --- |
| une commande | Un clic sur un onglet la règle, et le diagramme lit l'onglet montré ; la régler — à la main, ou par le diagramme — change d'onglet. Au départ, une commande de texte vide reçoit le nom de l'onglet montré |
| un indicateur | Seul le diagramme choisit l'onglet, en l'écrivant : tant que le VI tourne, la barre ne se clique pas. Avant « Exécuter ce VI » et après sa fin, elle se clique |

Une valeur qui ne désigne aucun onglet — un rang hors de la liste, un nom inconnu — les laisse où ils sont. Une variable qui ne convient plus — ni un nombre ni un texte, ou que la face-avant ne montre pas — n'empêche pas le VI de s'exécuter : la fiche la nomme et dit pourquoi, et les onglets vont au clic.

**Dans la fenêtre du programme**, quand la face-avant du VI principal est son IHM (« L'IHM du programme », ci-dessous) : un conteneur qui est dans la zone vient avec tout ce qu'il contient ; hors de la zone, ni lui ni rien de ce qu'il contient n'y est. Les onglets s'y cliquent et suivent leur variable comme dans l'éditeur ; l'onglet qu'on quitte rend le clavier, et la touche Tab reprend au premier élément de la fenêtre.

**Le format 48.** Un VI dont la face-avant a un panneau ou des onglets s'écrit au format 48 ; les autres gardent le leur. Le décor porte `"kind": "panel"` (son titre : `"text"`) ou `"kind": "tabs"` — `"pages"`, ses onglets dans l'ordre (`[{"id": "mesures", "title": "Mesures"}]`) ; `"side"`, la place de sa barre (`bottom`, `left`, `right`, `none` ; en haut sans le dire) ; `"pageVar"`, l'identifiant de la variable qui dit l'onglet montré. Un élément posé dedans dit `"in"`, l'identifiant du décor, et, dans des onglets, `"page"`, le nom du sien ; ses `"x"` et `"y"` se comptent de l'intérieur. À la lecture, ce qui ne tient pas est écarté sans erreur : un élément qui se dit dans ce qui ne contient rien revient sur la feuille, un onglet inconnu vaut le premier. Le format 46 est celui de la structure d'événements, le 47 celui du nœud « Propriétés ». Dans le C++, rien ne change : le programme porte la face-avant à sa page telle qu'elle est écrite (`panel.json`).

**Ce qui n'y est pas encore.** Ce qui manque aussi à une vue web : un panneau que l'on déplace, que l'on replie ou qui s'ouvre dans sa fenêtre pendant l'exécution ; un contenu qui défile ; un élément sur plusieurs onglets. Et, sur une face-avant : ajouter un élément droit dans un conteneur depuis un menu — il se pose sur la feuille, puis s'y dépose — ; copier ou dupliquer un conteneur ; régler l'ordre de tabulation. Le nœud « Propriétés » règle un conteneur sans toucher à ce qu'il contient ; il ne lit ni n'écrit l'onglet montré : sa variable le fait. Aucun exemple ne montre encore un panneau sur une face-avant : `DemoVueOnglets` les montre dans une vue web.

### Une barre de menus

*Fait après la 0.62, pas encore dans une version numérotée : la fin du cinquième lot de votre demande du 28 décembre — « il faudrait également pouvoir mettre un menuBar(et pouvoir choisir de le mettre en haut, sur le coté etc...) » —, pour la face-avant d'un VI. Vérifié sous Linux, l'éditeur et la fenêtre du programme joués dans Chromium ; jamais dans Edge ni sous un vrai Windows.*

La face-avant d'un VI a la barre de menus d'une vue web, dessinée et réglée de la même façon : des **menus**, leurs **articles** et des séparateurs, en haut, en bas ou debout sur un côté. Un clic sur un titre déroule son menu, par-dessus tout ce que la fenêtre montre ; choisir un article dit son **nom** au diagramme.

![La face-avant du VI « Main » d'un projet « Atelier », qui est l'IHM du programme, en mode « Modifier », après une exécution. La barre de menus, choisie, est collée en haut de la fenêtre du programme : « Fichier », « Affichage », marqué, dont le menu est déroulé — « Courbe », « Compteur », un séparateur, « Effacer la courbe » —, et « Aide ». Sous elle, le bouton rotatif de la consigne, à 5 V, et des onglets que règle la même variable, « Courbe », marqué, et « Compteur » : le graphe déroulant « tension au fil des tours » y trace une sinusoïde. Dans la fiche : l'ID de la barre, « Menu1 » ; « 3 menus, 5 articles » ; l'entrée réglée, « 2. Affichage », son titre, son nom, « Grisé » ; « + Menu », « + Article », « + Séparateur » ; « Vers le début », « Vers la fin », « Supprimer » ; « Bord », « En haut » ; « Variable de l'article choisi », « commande — chaîne, locale » ; « Dans », « La feuille »](docs/face-menus.png)

| Geste, en mode « Modifier » | Effet |
| --- | --- |
| Clic droit sur la feuille, « Ajouter une barre de menus » | La barre arrive avec un menu et un article, choisie : collée en haut de la fenêtre du programme si cette face-avant en est l'IHM, sinon là où l'on a cliqué |
| Un clic sur un titre, sur un article de la barre choisie | Sa fiche le règle — « Titre », « Nom », « Grisé » —, et la feuille déroule son menu. « Entrée », dans la fiche, fait de même |
| « + Menu », « + Article », « + Séparateur », « Vers le début », « Vers la fin », « Supprimer », dans la fiche ; « Ajouter un menu », « Ajouter un article », au clic droit sur la barre | Un menu, après celui qu'on règle ; un article ou un trait, dans ce menu ; leur place ; les retirer. Un menu sans article est lui-même un article : on clique son titre. Deux niveaux, deux cents lignes au plus par barre |
| « Bord », dans la fiche | « En haut », « En bas », « À gauche », « À droite » : la barre s'y colle, en prend toute la longueur, et déroule ses menus vers l'intérieur |
| « Variable de l'article choisi », dans la fiche | La variable de texte qui reçoit le nom de l'article qu'on choisit ; « Créer sa variable » en fait une, locale, et pose sa lecture sur le diagramme |

**Où elle se colle.** Au bord de ce qui la tient : l'intérieur d'un panneau ou d'onglets, où on l'a lâchée ; sinon la **fenêtre du programme**, quand cette face-avant en est l'IHM (« L'IHM du programme », ci-dessous) — le cadre que la feuille montre. Elle suit ce bord quand la zone, le panneau changent de taille ou de place, et « Ajuster aux éléments » lui garde sa place au-dessus d'eux. Sur une face-avant qui n'est pas l'IHM du programme, la feuille n'a pas de bord : la barre reste où vous la posez, et « Bord » n'y dit que le sens où elle se couche ou se dresse. Déplacée à la main, elle n'est plus collée ; sa fiche le dit, et la recolle. Plusieurs barres se partagent les bords, dans l'ordre où elles sont arrivées.

**La variable de l'article choisi** est un **texte**, en **commande** : une entrée du VI, une variable locale, ou une variable globale du projet. Celle qui n'est pas sur la face-avant y vient quand vous la choisissez, **sans se montrer** — c'est la barre qui la règle — ; « Remettre », au clic droit sur la feuille, la montre, et elle s'en va avec la dernière barre qui la nomme. Le diagramme la lit, agit selon le nom, puis la vide pour attendre le choix suivant ; ou une **structure d'événements** reçoit chaque choix, même deux fois de suite le même (« Attendre ce que fait l'utilisateur ») ; ou un **VI de rappel** est appelé à chacun, et le diagramme n'a rien à lire (« Appeler un VI à chaque geste »). Avant « Exécuter ce VI », l'article choisi attend, comme la valeur de toute commande : le diagramme le trouve à son départ.

**Une barre et des onglets.** Une face-avant n'a pas d'écrans où un article mènerait : des onglets en tiennent lieu. Des onglets dont la variable est celle de la barre montrent l'onglet qui a le nom de l'article choisi — l'article `reglages` montre l'onglet `reglages` —, et un clic sur un onglet dit son nom à la même variable. Un article qui n'est le nom d'aucun onglet les laisse où ils sont.

**Le format 49.** Un VI dont la face-avant a une barre de menus s'écrit au format 49 ; les autres gardent le leur. Le décor porte `"kind": "menu"`, et `"menus"`, ses menus dans l'ordre, écrits comme ceux d'une vue web : un nom (`id`), un titre (`title`), `"dimmed": true` s'il est grisé, et ses lignes (`items`) — des articles, de même, et des séparateurs (`{"sep": true}`). `"dock"` est son bord (`bottom`, `left`, `right` ; en haut sans le dire), `"menuVar"` l'identifiant de la variable qui reçoit l'article choisi. À la lecture, ce qui ne tient pas est écarté sans erreur : un nom mal fait ou qui sert déjà dans la barre, une ligne au-delà de deux cents. Dans le C++, rien ne change.

**Ce qui n'y est pas encore.** Ce qui manque aussi à une vue web : un article coché, une icône, un raccourci ; un article que le diagramme grise, cache ou renomme pendant l'exécution ; un sous-menu. Une barre couvre ce qui est sous elle : elle ne pousse pas les autres éléments.

### Un tableur, un arbre

*Fait après la 0.62, pas encore dans une version numérotée : le sixième lot de votre demande du 28 décembre — « un tableurs, des tree » —, fait le 29, dans une vue web, dans une fenêtre de bureau et sur la face-avant d'un VI. Vérifié sous Linux, l'éditeur et la fenêtre du programme joués dans Chromium, la fenêtre de bureau aussi sous Wine, et le copier-coller avec LibreOffice Calc en français ; jamais dans Edge, sous un vrai Windows, ni avec un autre tableur du bureau.*

Deux formes de plus, sur la face-avant d'un VI comme dans une vue web. Un **tableur** montre en lignes et en colonnes une valeur qui en réunit plusieurs, et en règle les cases une à une. Un **arbre** fait choisir un nom parmi des branches rangées les unes dans les autres, et le dit au diagramme. Elles se choisissent où les autres se choisissent : « Forme », dans la fiche d'un élément ; le clic droit sur l'élément ; la palette de l'onglet « Vue web ».

![La fenêtre du programme DemoVueTableur, « Devis », pendant qu'il tourne. À gauche, le catalogue, un arbre : « Main-d'œuvre » ; « Visserie » et ses trois articles ; « Électricité », « Câble » et « Relais », choisi ; dessous, « Ajouter au devis ». Au milieu, le devis, un tableur de trois lignes — l'article, la quantité, le prix —, la quantité de la deuxième ouverte à la saisie et, au bout, la croix qui retire la ligne ; puis les montants, un tableur qu'on lit : 12.00, 90.00, 32.00. À droite, le tarif, un dictionnaire de six articles et de leur prix ; le total, 134.00 € ; « Arrêter »](docs/tableur.png)

**Ce qu'un tableur montre** est une variable du diagramme : il n'a pas de feuille de calcul à lui. Une commande en règle les cases, un indicateur les montre ; dans les deux, on en choisit pour les copier.

| Type | Ce que montre le tableur |
|---|---|
| Tableau de clusters | Une ligne par élément, une colonne par champ, sous son nom. Un champ ajouté au cluster y vient de lui-même |
| Tableau de nombres, de textes, de booléens, d'une énumération | Une seule colonne, « Valeur » |
| Tableau à deux dimensions, matrice | Une case par valeur, les colonnes numérotées à partir de 0, autant qu'en a la plus longue rangée |
| Dictionnaire | Ses clés, puis leur valeur, ou les champs de leur cluster ; dans l'ordre où le programme les range |

Un tableau de trois dimensions ou plus garde son texte. Un tableau de clusters **commence vide** : un VI n'en garde pas de valeur initiale. On le remplit à la main, ou le diagramme écrit ses premières lignes dans une variable locale que l'IHM montre en commande — l'exemple fait ainsi.

**Régler ses cases** se fait avec les touches d'un tableur du bureau.

| Geste | Effet |
| --- | --- |
| Se mettre à taper sur une case | Ce qu'on tape remplace ce qu'elle disait. Entrée, F2 ou un double-clic l'ouvrent sur ce qu'elle dit |
| Entrée, Tab, Échap, pendant la saisie | Valide et descend ; valide et va à droite ; rend ce qu'il y avait. Alt+Entrée passe à la ligne dans un texte |
| Un clic sur une case à cocher, ou la barre d'espace | La coche, la décoche. Une énumération se choisit dans sa liste |
| Les flèches, Page précédente et suivante, Début, Fin | D'une case à l'autre ; avec Ctrl, au bout ; avec Maj, étendent ce qu'on choisit. À la souris : tirer, ou Maj+clic ; le rang d'une ligne, le titre d'une colonne pour l'avoir entière ; Ctrl+A, tout |
| « + Ligne », ou Tab dans la dernière case ; Inser | Une ligne de plus à la fin ; au-dessus de celle où l'on est |
| « × », au bout d'une ligne, ou Ctrl+Suppr ; Alt+↑, Alt+↓ | La retire ; la déplace |
| Suppr | Vide les cases choisies : 0 pour un nombre, un texte vide, une case décochée, la première valeur d'une énumération |
| Ctrl+C, Ctrl+X, Ctrl+V | Échangent des cases avec un tableur du bureau : une tabulation entre deux cases, une fin de ligne entre deux rangées. Ce qu'on colle ajoute les lignes qu'il lui faut ; une case qui ne prend pas ce qu'on y colle garde sa valeur, et le pied du tableur les compte |
| Tirer le bord d'un titre | Change la largeur de la colonne, jusqu'à la fermeture de la fenêtre ; un double-clic lui rend la sienne |

Une saisie qui ne convient pas — un mot pour un nombre, une clé qui sert déjà — n'est pas prise : la case reste ouverte, marquée, et dit ce qu'elle attend. La virgule y vaut le point. Un cluster dans une case se lit, sur une ligne, et ne s'y règle pas. Un dictionnaire a « + Clé », dont on tape aussitôt le nom ; un tableau à deux dimensions a aussi des colonnes à ajouter (« + ») et à retirer (« × »). Hors d'une saisie, la touche Tab passe à l'élément suivant, comme partout dans la fenêtre.

À chaque case validée, à chaque ligne ajoutée, le diagramme reçoit **le tableau entier, une fois** ; une structure d'événements aussi (« Attendre ce que fait l'utilisateur »), de même que le VI de rappel du tableur (« Appeler un VI à chaque geste »). **Quelle case** a changé, quelle case on a choisie, il l'apprend aussi, s'il l'attend (« Quelle case, quelle branche », dans « Structures »). Ce que le diagramme écrit pendant qu'on saisit se montre autour de la case ; validée, elle ne change qu'elle-même, dans le tableau du moment. Seules les lignes qu'on voit sont dessinées : vingt mille défilent comme vingt. Mais une case réglée renvoie tout le tableau : avec vingt mille lignes de douze colonnes, cela prend une seconde.

![L'onglet « Vue web » du même exemple. Dans la palette, parmi les commandes puis les indicateurs, « Arbre » et « Tableur ». Sur le canevas, la fenêtre du programme : le catalogue, sans branche tant que rien ne tourne ; le devis et les montants, vides ; le tarif, choisi, le titre de sa colonne « Prix (€) » cerné. Dans la fiche : « Commande — dictionnaire chaîne → flottant (DBL) » ; sous « Colonnes », la colonne réglée, « 2. Prix (€) (Valeur) », son titre, sa largeur, 80, ses décimales, 2, « Cachée », « Vers le début », « Vers la fin » ; sous « Tableur », « Décimales », « Titres des colonnes »](docs/vue-tableur.png)

| Dans la fiche d'un tableur | |
| --- | --- |
| « Colonne » | Celle que règlent les champs qui suivent. Un clic sur un titre du tableur choisi, sur la feuille ou sur le canevas, la désigne aussi : elle s'y voit cernée |
| « Titre », « Largeur », « Décimales », « Cachée » | Ce qu'écrit son titre, à la place du nom du champ ; sa largeur, en pixels — sans elle, celle de son type, et sa part de la place qui reste — ; les décimales, pour un nombre à virgule ; ne pas la montrer |
| « Vers le début », « Vers la fin » | Sa place. Les colonnes d'un tableau à deux dimensions gardent la leur ; « + Colonne » en montre une de plus, même vide |
| « Titres des colonnes », « Rang des lignes », « Lignes rayées » | La ligne des titres, qui reste en vue ; le rang de chaque ligne, à partir de 0, comme sur le diagramme ; une ligne sur deux teintée |
| « Ajouter des lignes », pour une commande | À « Non », seules ses cases se règlent : ni ligne ni colonne ajoutée, retirée ou déplacée |
| « Suivre la fin », pour un indicateur | La dernière ligne reste en vue quand le diagramme en ajoute, tant qu'on n'a pas remonté |

**Un arbre** est une forme d'un **texte**. Un clic sur une branche la choisit, et la variable vaut son **nom**, que le diagramme lit et compare, comme l'article d'une barre de menus. Le chevron, ou un double-clic, ouvre une branche et la referme : ouvrir n'est pas choisir. Une branche qui en contient d'autres se choisit comme une autre ; une branche grisée se voit, et ne se choisit pas. Au clavier, ↑ et ↓ choisissent ; → ouvre, ← referme, puis remonte à la branche qui contient ; Début et Fin vont aux bouts ; des lettres vont au titre qui commence par elles ; `*` ouvre toutes les voisines. Un **indicateur** montre la branche que le diagramme nomme, et s'ouvre jusqu'à elle. Le diagramme peut attendre qu'on ouvre une branche, ou qu'on la referme (« Quelle case, quelle branche »).

Ses branches viennent de sa fiche ou du diagramme (« D'où elles viennent ») :

| | |
| --- | --- |
| « Dessinées ici » | La fiche règle une branche à la fois, celle que nomme la liste ou qu'on a cliquée dans l'arbre choisi : son titre ; son nom, ce que reçoit le diagramme — sans accent ni espace, une fois dans l'arbre — ; « Grisée » ; « Ouverte au départ ». « + Branche », « + Sous-branche », « Monter », « Descendre », « Ranger dedans », « Sortir », « Supprimer » les rangent. Cinq cents au plus, sur huit étages |
| Un tableau de textes | Le diagramme les donne en marche, un chemin par texte : « Moteur/Vitesse » est la branche « Vitesse » de « Moteur ». Choisie, elle rend ce texte tel quel. L'arbre suit le tableau, et ce qu'on avait ouvert le reste. « Séparateur » remplace la barre oblique — « \ » pour des dossiers de Windows. Autant qu'on veut : seules celles qu'on voit sont dessinées |

« Tout ouvert » montre toutes les branches dès le départ. L'état et l'apparence d'un tableur et d'un arbre sont ceux de tout élément (« L'état et l'apparence d'un élément », plus haut) ; la hauteur de leurs lignes suit la taille de leurs lettres.

**Dans une vue web.** Une vue qui a un tableur ou un arbre est écrite au format 8 de `vue.ihm.json` : un Filaire d'avant refuse de l'ouvrir, et le dit. Le format des VI ne change pas ; sur une face-avant, un Filaire d'avant dessine à leur place la forme d'office du type — un champ, un texte —, sans toucher à ce qui est écrit. Une fenêtre de bureau les dessine aussi, sans navigateur (« Une fenêtre de bureau, sans navigateur », plus bas).

**L'exemple.** `DemoVueTableur` est un devis. Le tarif est un dictionnaire, une clé par article — « Visserie/Vis M4 » —, et son prix ; le diagramme en tire les clés, que l'arbre range : une clé de plus dans le tableur du tarif est une branche de plus au catalogue. On choisit un article dans l'arbre ; « Ajouter au devis » en fait une ligne, au prix du tarif, dans une variable locale que le diagramme écrit et que le tableur règle : la quantité, le prix s'y changent, une ligne s'y retire. Le diagramme multiplie, et montre les montants dans un troisième tableur, qui se lit, et leur total en grands chiffres.

**Ce qui n'y est pas encore.** Ni formule, ni tri, ni filtre ; pas d'annulation dans la fenêtre du programme — une ligne retirée l'est — ; pas de variable qui reçoive la ligne ou la case choisie ; pas de couleur par case ; pas d'image ni de case à cocher devant une branche, et le diagramme ne sait pas lesquelles sont ouvertes.

### L'IHM du programme

La face-avant du VI principal peut être l'IHM du programme compilé (0.61) : au lieu d'une console, il ouvre une fenêtre à lui, qui montre cette face-avant. Ses commandes s'y règlent, ses indicateurs et ses graphes y suivent le diagramme, comme dans l'éditeur.

![La fenêtre du programme de l'exemple DemoIHM, pendant qu'il tourne : 790 sur 420 pixels, sans barre d'outils ni grille. À gauche, le cadre « Commandes » : l'opérateur, « Zoé » ; la glissière « consigne », à 5,00 V ; la tolérance, 0,1 V ; les boutons « Relever » et « Arrêter ». À droite, le cadre « Mesures » : la tension, le voyant « dans la tolérance », allumé en vert ; le graphe déroulant « tension au fil des mesures », qui oscille autour de 5 V ; la liste des trois relevés.](docs/ihm-fenetre.png)

**La choisir.** Sur la face-avant du VI principal, cochez « IHM du programme », dans la barre ou dans la fiche (aucun élément choisi) ; ou bien, d'un clic droit sur le projet, « IHM du programme », « Face avant du VI principal ». Un sous-VI n'a pas cette case : seule l'IHM du VI principal du projet compte. Décochée, le programme redevient un programme de console ; ses réglages restent pour la prochaine fois.

![La face-avant du VI principal de DemoIHM, en mode « Modifier ». Dans la barre, la case « IHM du programme », cochée. Sur la feuille, un cadre en tirets entoure les cadres « Commandes » et « Mesures » : son étiquette dit « Fenêtre du programme, 790 × 420 », et il a trois poignées. Sous le cadre, un texte, « Hors du cadre : pour le labo », et deux indicateurs, « écart » et « tours ». À droite, la fiche : « Cette face-avant est l'IHM du programme », cochée ; le titre de la fenêtre, « Banc de mesure » ; la largeur, la hauteur, la gauche et le haut de la zone ; « Ajuster aux éléments » ; « Au démarrage : Fenêtre à la taille de la zone » ; « Contenu de la fenêtre : À l'échelle de la fenêtre » ; « À la fin du diagramme : La fenêtre se ferme » ; « À la fermeture de la fenêtre : « arrêter » passe à vrai ».](docs/ihm.png)

**La zone.** La fenêtre ne montre pas toute la face-avant, mais la zone que vous lui donnez : le cadre « Fenêtre du programme », posé sur la feuille. La première fois, il entoure les éléments. Ce qui est dans le cadre se voit dans la fenêtre ; un élément tout entier dehors n'y est pas : il reste pour le labo, quand le VI s'exécute depuis sa face-avant dans l'éditeur (des valeurs de mise au point, par exemple). En mode « Modifier », l'étiquette du cadre le déplace et ses poignées le redimensionnent, à la grille ; la fiche le règle au pixel près (« Largeur », « Hauteur », « Gauche », « Haut »), et « Ajuster aux éléments » l'accorde à ce que la face-avant contient. Une zone mesure de 80 à 10 000 pixels de côté.

**La fenêtre.** Elle s'ouvre à la taille de la zone, sous le « Titre de la fenêtre » (le nom du projet, s'il est vide). C'est une fenêtre de Microsoft Edge, à défaut de Google Chrome, en mode application : ni onglets, ni barre d'adresse. Le programme les cherche là où ils s'installent (le registre de Windows, puis `Program Files` et `%LOCALAPPDATA%` ; sous Linux : `google-chrome`, `chromium`, `microsoft-edge`, `brave-browser` dans le PATH). La fenêtre a son profil à elle, `%LOCALAPPDATA%\Filaire\IHM\<programme>` (`~/.cache/filaire/ihm/<programme>` sous Linux) : elle ne touche ni à vos onglets, ni à votre session, ni à vos favoris. Sans Edge ni Chrome, la page s'ouvre dans le navigateur par défaut, dans un onglet ordinaire, qui garde sa taille. Sans navigateur du tout, ou si la page ne s'est pas présentée au bout d'une minute, le programme le dit (dans une boîte de message, sous Windows) et s'arrête, code 3.

**Au démarrage** (0.62). La fiche de l'IHM dit comment la fenêtre s'ouvre :

| « Au démarrage » | La fenêtre |
| --- | --- |
| **Fenêtre à la taille de la zone** | Une fenêtre ordinaire, à la taille de la zone, que l'on déplace, agrandit et ferme comme une autre. Le réglage d'office. |
| **Fenêtre agrandie** | La même, agrandie dès son ouverture : elle occupe l'écran, barre de titre comprise. |
| **Plein écran** | La page couvre tout l'écran, sans barre de titre ni croix : rien à déplacer, à réduire ou à fermer d'un clic. C'est le mode « kiosque » d'Edge et de Chrome. |

En plein écran, F11 et Échap ne font rien ; **Alt+F4** ferme la fenêtre — et le programme s'arrête, ou sa commande d'arrêt passe à vrai, comme à toute fermeture. Prévoyez sur la face-avant un bouton « Arrêter » qui finit le diagramme, et réglez « À la fin du diagramme » sur « La fenêtre se ferme » : l'opérateur rend la main sans clavier. Sans Edge ni Chrome, l'onglet du navigateur par défaut ne s'agrandit pas et ne passe pas en plein écran de lui-même.

Une fenêtre de taille ordinaire **sans croix**, de **taille fixe**, ou **qu'on ne déplace pas** n'est pas au menu : Edge et Chrome ne le proposent pas à leurs fenêtres d'application. C'est l'objet d'un lot à venir : une fenêtre que le programme crée lui-même.

**Le contenu de la fenêtre** (0.62). Quand la fenêtre n'a pas la taille de la zone — agrandie, en plein écran, ou redimensionnée à la souris :

| « Contenu de la fenêtre » | La zone |
| --- | --- |
| **À sa taille** | Garde ses pixels. Dans une fenêtre plus grande qu'elle, elle est au centre ; dans une fenêtre plus petite, en haut à gauche, et la fenêtre défile. Le réglage d'office. |
| **À l'échelle de la fenêtre** | Grandit et rétrécit avec la fenêtre, ses proportions gardées, au centre de ce qui reste. Rien ne défile. |

À l'échelle, tout suit : les textes, les commandes, les voyants, les graphes, la disposition. Rien n'est étiré : les textes et les traits sont redessinés à la taille montrée, et un graphe se retrace avec autant de pixels qu'il en occupe. Les boîtes de dialogue grandissent avec une zone agrandie, tant qu'elles tiennent dans la fenêtre ; une zone réduite les laisse à leur taille. Une face-avant dessinée pour 800 × 450 remplit ainsi un écran de 1 920 × 1 080 à l'échelle 2,4 ; sur un écran d'une autre forme, il reste des marges, à gauche et à droite ou en haut et en bas.

![La fenêtre de DemoIHM agrandie à 1 264 sur 672 pixels : la même face-avant qu'à 790 sur 420, à l'échelle 1,6. Les cadres « Commandes » et « Mesures », la glissière, les boutons, le voyant, le graphe déroulant et la liste des relevés ont grandi d'autant ; textes et courbe sont nets.](docs/ihm-echelle.png)

**Le programme et sa fenêtre.** Le diagramme part quand la fenêtre s'est ouverte : il n'a rien fait avant. Ensuite :

- **fermer la fenêtre arrête le programme**, sur-le-champ : le diagramme est interrompu là où il en est. C'est le réglage d'office de « À la fermeture de la fenêtre » ;
- ou bien **une commande booléenne passe à vrai**, celle que vous choisissez dans cette liste — d'ordinaire le bouton « Arrêter » qui finit la boucle du diagramme ; ce peut être une variable globale posée en commande sur la face-avant (après la 0.62). Le diagramme finit alors de lui-même : il a dix secondes pour fermer un fichier, couper une alimentation, écrire un rapport ; passé ce délai, le programme s'arrête quand même ;
- **quand le diagramme a fini**, la fenêtre reste sur les résultats, dit « Programme terminé », et ses commandes ne se règlent plus ; le programme finit quand on la ferme. Ou bien elle se ferme d'elle-même : « À la fin du diagramme », « La fenêtre se ferme » ;
- **une erreur que rien n'attrape** arrête le diagramme : la fenêtre la montre et reste ouverte, quel que soit ce réglage. On peut y voir la face-avant telle que l'erreur l'a laissée.

Un programme qui doit tourner tant qu'on ne l'arrête pas se fait donc d'une boucle While, qui relit ses commandes à chaque tour jusqu'à ce que « Arrêter » soit vrai : un diagramme sans boucle s'exécute une fois, et la fenêtre montre son résultat.

Recharger la page (F5 dans la fenêtre) ne ferme rien : le programme continue, et la page retrouve ses valeurs. Si le navigateur est arrêté d'un coup, sans que la page ait pu le dire, le programme s'en aperçoit et finit de même, une douzaine de secondes plus tard.

**Les boîtes de dialogue.** Trois blocs de la famille Console, groupe « Boîtes de dialogue » :

| Bloc | Ce qu'il fait |
| --- | --- |
| **Message** | Montre un message, avec un titre facultatif, et attend qu'on l'ait lu (« OK »). |
| **Question** | Pose une question, avec deux boutons dont les libellés se règlent (« Oui » et « Non » d'office) ; rend vrai pour le premier, que choisit aussi la touche Entrée. |
| **Saisir une valeur** | Demande un texte : un champ, prérempli de la valeur de départ, « Valider » et « Annuler ». Rend le texte, et « validé ? » : faux si la boîte a été refermée sans valider (« Annuler », Échap), le texte rendu étant alors la valeur de départ. |

![La fenêtre de DemoIHM à son ouverture : par-dessus la face-avant grisée, une boîte, « Banc de mesure », demande « Nom de l'opérateur » ; son champ contient « Zoé » ; deux boutons, « Annuler » et « Valider ».](docs/ihm-boite.png)

La boîte s'ouvre dans la fenêtre du programme, par-dessus la face-avant, qui ne se règle plus tant qu'on n'a pas répondu ; le diagramme attend. Une boîte à la fois : une tâche qui en demande une seconde attend son tour. Si la fenêtre se ferme devant une boîte, « Question » rend faux et « Saisir une valeur » sa valeur de départ, non validée.

Ces blocs servent aussi hors d'une IHM. Quand le VI s'exécute depuis sa face-avant, dans l'éditeur, la boîte s'ouvre sur la face-avant : la barre reste à portée, pour arrêter le VI. Dans un programme sans IHM, elle passe par la console : le message s'y écrit, précédé de son titre (`Banc : Prêt ?`) ; la question s'y pose (`Continuer ? (o/n) `) ; la saisie aussi (`Votre nom [anonyme] `), où une ligne vide garde la valeur de départ, et où la fin de la saisie vaut « Annuler ».

**Les demandes de la console.** Un programme à IHM n'a pas de console : « Demander un texte », « Demander un nombre », « Demander un entier », « Demander oui ou non » et « Attendre la touche Entrée » y deviennent des boîtes de sa fenêtre. Là où le programme attend un nombre, la boîte n'accepte qu'un nombre, et dit ce qu'elle attend. « Afficher » écrit sur la sortie standard, que personne ne lit quand le programme est lancé d'un double-clic ; lancé par Filaire, elle va dans la console de l'éditeur.

**Exécuter.** « Exécuter » (F5) compile le programme et le lance : il ouvre sa fenêtre, et l'éditeur attend qu'il finisse ; « Arrêter », dans la barre d'outils, l'arrête. « Exécuter ce VI » (Ctrl+R), sur la face-avant, reste le mode labo : le VI seul, dans l'éditeur, avec toute sa face-avant. Les entrées du VI principal restent des options de la ligne de commande (`Banc.exe --consigne=7.5`) : la commande part de cette valeur.

**Sans console.** Sous Windows, un programme à IHM est une application fenêtrée : lancé d'un double-clic, il n'ouvre pas de console noire. Il n'en reste pas moins un exe ordinaire, qui tient en un fichier : la page de sa fenêtre est compilée dedans. Il lui faut Edge ou Chrome sur la machine où il tourne — Edge est sur tout Windows 10 ou 11.

**Ce que la fenêtre ne fait pas.** Ses éléments gardent leur place et leur taille : agrandir la fenêtre n'agrandit pas la face-avant. Une seule fenêtre, une seule zone. Deux exemplaires du même programme, lancés en même temps, partagent le profil de leur fenêtre : chacun a la sienne, et fermer l'une n'arrête que le sien. La page ne parle qu'à cette machine : l'IHM ne s'ouvre pas depuis un autre poste.

### Une vue web à la place de la face-avant

*Fait après la 0.62, pas encore dans une version numérotée. Vérifié sous Linux, l'éditeur et la fenêtre du programme joués dans Chromium, et sous Wine avec MinGW-w64 pour l'outil et le programme ; jamais dans Edge ni sous un vrai Windows. Trois étapes sont faites : la page écrite à la main ; la vue dessinée dans l'éditeur ; puis ce que l'on y ajoute à la main, écrit dans Filaire, l'aperçu sans compiler et la page reprise à la main. Les variables globales du projet s'y lient depuis le 27 décembre. Les écrans d'une vue, faits le 27 décembre au soir, n'ont été joués que dans Chromium ; de même les cadrans, les barres et les interrupteurs, faits le 28 (« Cadrans, barres, interrupteurs », plus haut), ce qui range les éléments, fait dans la nuit du 28 au 29 (« Ranger les éléments », plus haut), leur état et leur apparence, faits le 29 (« L'état et l'apparence d'un élément », plus haut), le panneau et les onglets, faits le 29 aussi (« Un panneau, des onglets », plus bas), la barre de menus, faite le 29 encore (« Une barre de menus », plus bas), et le tableur et l'arbre, faits ce jour-là aussi (« Un tableur, un arbre », plus haut). La fenêtre de bureau d'une vue dessinée, faite le 28 décembre, et les cadrans qu'elle dessine depuis le 29, ont été joués sous Linux, sur un écran virtuel, et sous Wine ; jamais sous un vrai Windows, ni avec votre MinGW.*

L'IHM du programme peut être une **vue web** au lieu de la face-avant du VI principal : une fenêtre que vous **dessinez dans Filaire**, ou une **page que vous écrivez** — du HTML, du CSS, du JavaScript. Le programme l'ouvre de la même façon : une fenêtre d'Edge ou de Chrome sans onglets ni barre d'adresse, une page compilée dans l'exécutable et servie par lui, sur ce PC seulement. Une vue dessinée peut aussi s'ouvrir dans une **fenêtre de bureau**, que le programme crée et dessine lui-même, sans navigateur (« Une fenêtre de bureau, sans navigateur », plus bas). C'est l'une ou l'autre : aucune IHM, la face-avant, ou la vue web. La face-avant de chaque VI, celle du VI principal comprise, reste là pour le labo.

![L'onglet « Vue web » de l'exemple DemoVueDessinee. En haut, ses sous-onglets — « Dessin », « Style », « Script », « Aperçu » — et les commandes du dessin, dont « Tabulation ». À gauche du canevas, la palette : les variables du VI principal, chacune avec le nombre d'éléments qui la montrent, et « + Créer une variable… » ; puis les commandes (bouton, bouton lumineux, interrupteurs…). Au centre, sous « + Écran », qui donnerait à la vue un second écran, la fenêtre du programme telle qu'elle s'ouvrira, « Banc de mesure », 820 × 500, à l'échelle : le cadre « Commandes » (l'opérateur, la glissière « consigne », la tolérance, les boutons « Relever » et « Arrêter ») et le cadre « Mesures » (la tension, le voyant, le graphe déroulant, la liste des relevés). La glissière « consigne » est choisie : à droite, sa fiche — son ID, sa variable, sa forme, son libellé, ses bornes, son unité, ses décimales, son sens, sa prise en compte, puis ses VI de rappel.](docs/vue-dessinee.png)

**La choisir.** Clic droit sur le projet, « IHM du programme » : « Aucune » (un programme de console), « Face avant du VI principal » ou « Vue web ». Le même choix est dans la boîte « Nouveau projet ». La première fois, « Vue web » crée le dossier `ihm/principale` du projet, avec une vue vide, et ouvre son onglet. Une ligne « Vue web » apparaît sous le projet : elle rouvre l'onglet, comme « Dessiner la vue web » dans le menu ; « Ouvrir le dossier de la vue web » mène à son dossier. Revenir à « Face avant du VI principal » ou à « Aucune » ne supprime rien : la vue reste dans son dossier, et se reprend telle quelle. Sur la face-avant du VI principal, la case « IHM du programme » n'est plus cochée tant que le projet a sa vue web ; la cocher, c'est revenir à la face-avant.

**La dessiner.** L'onglet « Vue web » s'ouvre sur son dessin, à trois volets. En haut, quatre sous-onglets : « Dessin » ; « Style » et « Script », la feuille de style et le script que vous ajoutez à la vue ; « Aperçu », la vue jouée sans compiler (plus bas).

| | |
| --- | --- |
| À gauche, la palette | Les variables du VI principal — ses entrées, ses sorties, ses variables locales —, les variables globales du projet, puis ce que l'on peut poser : les commandes, les indicateurs, le décor — où est la barre de menus —, les conteneurs — un panneau, des onglets —, et de quoi changer d'écran |
| Au milieu, le canevas | La fenêtre du programme, à sa taille : le cadre posé sur le fond. Ce que vous y voyez est ce que la fenêtre montrera, aux valeurs près : ses éléments, habillés par votre feuille de style, dans le thème de la vue — clair ou sombre, quel que soit celui de l'éditeur |
| À droite, la fiche | Celle de la vue et de sa fenêtre quand rien n'est choisi ; celle de l'élément choisi sinon |

| Geste | Effet |
| --- | --- |
| Cliquer une variable de la palette, ou la glisser sur la fenêtre | Elle arrive sous la forme qui lui convient : un champ pour un nombre, un bouton ou un voyant pour un booléen, une liste pour un tableau, un graphe… « Forme », dans sa fiche, en propose d'autres : un cadran, un tableur, un arbre. Lâchée sur un élément qui n'a pas de variable, elle s'y lie |
| « Poser les entrées et les sorties » | Un élément pour chaque entrée et chaque sortie du VI principal que la vue ne montre pas encore |
| « + Créer une variable… », sous les variables de la palette | Un nom, un type, un rôle : la variable est créée dans le VI principal, et son élément posé sur la vue (plus bas) |
| Cliquer une forme de la palette, ou la glisser | Un bouton, une glissière, un cadran, un tableur, un graphe… posé sans variable : il se lie ensuite, par une variable glissée dessus ou par sa fiche |
| Le décor | Un texte, un cadre, une image (copiée dans le dossier de la vue), un bloc de HTML écrit à la main, à sa place dans la fenêtre ; une barre de menus (« Une barre de menus », plus bas) |
| Glisser un élément, tirer ses poignées | Le déplacer, le redimensionner, au pas de la grille. Les flèches déplacent ce qui est choisi ; avec Maj, d'un pixel |
| Un cadre tracé sur le fond, Maj+clic, Ctrl+A | Choisir plusieurs éléments ; « Aligner… », « Devant », « Derrière » dans la barre, au clic droit et dans le menu « Édition » |
| « Aligner… » | Ranger les éléments choisis sur un bord de ce qui les entoure, ou sur son axe (« Centrer en X », « Centrer en Y ») ; un seul élément se centre dans la fenêtre — dans son panneau ou ses onglets, s'il y est posé. Aussi dans la fiche de plusieurs éléments choisis : « Ranger les éléments », plus haut |
| « Répartir en largeur », « Répartir en hauteur », dans « Aligner… » | Avec trois éléments choisis ou plus : les deux du bout restent où ils sont, les autres se rangent entre eux, le même vide entre deux voisins |
| « Même largeur », « Même hauteur », dans « Aligner… » | La largeur du plus large, la hauteur du plus haut ; la hauteur, pour ceux-là seuls dont elle se règle — un graphe, un cadran, un cadre, une image, pas un champ ni un bouton |
| « Tabulation », dans la barre | Régler l'ordre où la touche Tab parcourt les commandes dans la fenêtre du programme : un clic par commande, dans l'ordre voulu (plus bas) |
| Ctrl+C, Ctrl+X, Ctrl+V, Ctrl+D, Suppr | Copier, couper, coller, dupliquer, retirer ; le menu « Édition » fait de même |
| Ctrl+Z, Ctrl+Y, Ctrl+S | Annuler, rétablir, enregistrer. La vue est aussi enregistrée avant chaque compilation |
| La poignée au coin de la fenêtre | Changer la taille de la fenêtre du programme. « Zoom », dans la barre, ne change que le dessin |

**Les variables.** Comme sur une face-avant : chaque entrée du VI principal est une **commande**, que la vue règle et que le diagramme lit ; chaque sortie, un **indicateur**, que le diagramme écrit et que la vue montre. Une variable locale a le rôle que vous lui donnez dans la fiche de son élément, commande ou indicateur. Plusieurs éléments peuvent montrer la même variable — une glissière et un champ pour la même consigne. Une **variable globale** du projet se lie de même, depuis la section « Variables globales » de la palette : elle a le rôle que lui donne la fiche de son élément, indicateur d'office, le même dans toute la vue ; une constante est toujours un indicateur, et un bouton y commute au lieu de s'armer (« Une variable globale sur une IHM », plus haut). Une référence ou un objet ne se lient pas.

**Créer une variable sans quitter la vue.** « + Créer une variable… », sous les variables de la palette — aussi au clic droit sur le fond, et dans le menu « Édition » —, demande un nom, un type et un rôle. La variable est créée dans le VI principal : une variable locale, avec son accès posé sur le diagramme, sous le reste — une écriture pour un indicateur, une lecture pour une commande. Son élément est posé sur la vue, et choisi. Le VI principal s'ouvre dans un onglet sans que vous quittiez la vue, et reste à enregistrer ; il vous reste à câbler cet accès — tant que rien n'entre dans l'écriture d'un indicateur, l'onglet « Erreurs » le rappelle. Une entrée ou une sortie du VI se crée toujours sur son diagramme.

**La fiche d'un élément** porte son ID, sa variable, sa forme, sa place et ses réglages, ceux d'un élément de face-avant : libellé, unité, bornes, décimales, action mécanique d'un bouton, axes et courbes d'un graphe — un graphe déroulant peut tracer d'autres indicateurs avec le sien ; pour une commande, son rang de tabulation ; puis son état et son apparence, que la fiche de plusieurs éléments choisis règle aussi (« L'état et l'apparence d'un élément », plus haut). Son ID (`consigne`, `bouton1`), donné d'office et que l'on change, est le nom sous lequel votre feuille de style et votre script le retrouvent, et celui que vise un nœud « Propriétés ». Changé, les nœuds suivent ; `perso.css` et `perso.js`, non : ils sont à vous.

**L'ordre de tabulation.** Dans la fenêtre du programme, la touche Tab passe d'une commande à l'autre dans l'ordre du dessin — de l'élément du fond à celui du dessus —, qui suit rarement leur place. Des rangs le règlent : Tab parcourt d'abord les commandes qui en ont un, du plus petit au plus grand, puis les autres. « Tabulation », dans la barre, les donne au clic : chaque commande montre sa pastille, le premier clic donne le rang 1, le suivant le 2 ; recliquer une commande déjà numérotée repart d'elle ; Échap, ou un clic sur le fond, finit. « Édition › Ordre de tabulation » numérote aussi d'un coup, d'après la position des commandes — de haut en bas, de gauche à droite, un cadre après l'autre —, ou retire tous les rangs. Le rang d'une commande est aussi dans sa fiche. Seuls une commande, un bloc de HTML — par ses liens, ses champs —, une barre et un bouton d'écran en ont un ; des onglets aussi, pour leur barre, et une barre de menus, pour ses titres. Dans une vue à plusieurs écrans, l'ordre se règle écran par écran, sur ce que le canevas montre ; dans des onglets, onglet par onglet.

**La fiche de la vue** règle la fenêtre du programme : ce qu'elle est — « Fenêtre » : du navigateur, ou de bureau (plus bas) —, son titre, sa taille, son démarrage (à cette taille, agrandie, en plein écran), son contenu — « À sa taille », ou « À l'échelle de la fenêtre » : les éléments grandissent et rétrécissent avec elle, leurs proportions gardées, et c'est le réglage d'une vue neuve —, son thème et ses écrans (plus bas), ce qu'elle fait à la fin du diagramme (elle reste, ou se ferme) et ce que fait sa fermeture (le programme s'arrête, ou une commande booléenne passe à vrai).

**Plusieurs écrans dans la même fenêtre.** Une vue peut avoir plusieurs écrans — des réglages, des mesures, des relevés : la fenêtre du programme en montre **un à la fois**, le premier au départ. « + Écran », au-dessus de la fenêtre du canevas, en ajoute un : ce qui était dessiné devient l'« Écran 1 », et vous dessinez le second. Chaque écran a alors son onglet au-dessus de la fenêtre ; un clic sur un onglet dessine cet écran, avec ce qui est sur tous.

![L'onglet « Vue web » de l'exemple DemoVueEcrans. Au-dessus de la fenêtre du canevas, les onglets de ses trois écrans — « Réglages », « Mesures », marqué : c'est celui qu'on dessine, et « Relevés » — puis « + », qui en ajoute un. Dans la fenêtre, « Banc de mesure », 820 × 500 : le titre et la barre d'écrans, dont l'onglet « Mesures » est marqué ; ce qui n'est que sur cet écran — la tension, le voyant « dans la tolérance », le bouton « Relever », la courbe de la tension — ; et, en bas, ce qui est sur tous : « Précédent », « Suivant », le voyant « mesure en cours », le compte des tours, « Arrêter ». À gauche, la palette, descendue à sa section « Écrans » : « Barre d'écrans », « Bouton d'écran ». À droite, la fiche de la vue : « Écrans » — « 3 écrans. Celui-ci a 4 éléments à lui, et les 7 éléments de tous les écrans. » —, l'écran dessiné (« 2. Mesures »), son titre, son nom, les boutons « Ajouter », « Dupliquer », « Vers le début », « Vers la fin », « Supprimer », et la variable de l'écran montré : « écran — abc, entrée ».](docs/vue-ecrans.png)

| Geste | Effet |
| --- | --- |
| « + », après les onglets des écrans | Un écran de plus, vide, à la suite des autres |
| Clic droit sur un onglet ; « Édition › Écrans » ; « Écrans », dans la fiche de la vue | Renommer l'écran — son titre, ce qu'écrit son onglet, et son nom, que le modèle, la feuille de style et le script emploient —, le dupliquer avec ses éléments, le déplacer vers le début ou vers la fin de la liste, le supprimer. Le premier de la liste est celui que la fenêtre montre au départ |
| Supprimer un écran | Ses éléments partent avec lui, et Ctrl+Z les rend. Quand il n'en reste qu'un, la vue redevient une vue à un seul écran |
| « Écran », dans la fiche d'un élément ; « Mettre sur l'écran », au clic droit | L'élément passe sur un autre écran, ou sur « Tous les écrans » : il reste alors en place quand la fenêtre en change — un titre, un bouton « Arrêter ». Un élément est sur un écran ou sur tous |
| Poser un élément, coller | Il arrive sur l'écran que vous dessinez ; la copie d'un élément de tous les écrans y reste |

**Passer d'un écran à l'autre**, dans la fenêtre du programme, se fait par ce que vous y posez : rien n'y est mis d'office. La palette a une section « Écrans ».

| | |
| --- | --- |
| « Barre d'écrans » | Un onglet par écran, à son titre ; celui qu'on voit est marqué. Elle arrive sur tous les écrans, en ligne ou en colonne (« Sens », dans sa fiche) |
| « Bouton d'écran » | Il mène à un écran, au suivant ou au précédent (« Mène à », dans sa fiche) : au dernier écran, « Suivant » ne se clique pas, et le canevas l'y dessine éteint, comme la fenêtre. Sans texte à lui, il porte le titre de l'écran où il mène, « Suivant » ou « Précédent » |

Ce qui est sur un écran qu'on ne voit pas **vit encore** : un indicateur a la valeur du moment, une commande garde ce que vous y avez réglé, et un graphe déroulant continue de recevoir ses points — il les montre tous quand son écran revient. Changer d'écran ne remet rien à zéro. Un bouton que l'on tenait sur l'écran qui s'en va est relâché, une saisie en cours y est validée, et la touche Tab qui suit prend le premier élément de l'écran montré.

**Le diagramme et l'écran montré.** « Variable de l'écran montré », dans la fiche de la vue, lie l'écran à une variable du VI principal ou à une variable globale : un **nombre** — le rang de l'écran, à partir de 0 — ou un **texte** — son nom.

| | |
| --- | --- |
| Une commande : une entrée du VI ; une variable locale ou globale à qui la fiche donne ce rôle (« Son rôle ») | La fenêtre y écrit l'écran à chaque changement : le diagramme sait toujours ce qui se voit. Et s'il l'écrit lui-même, la fenêtre change d'écran |
| Un indicateur : une sortie du VI ; une variable locale ou globale, d'office | Seul le diagramme choisit l'écran, comme pour un assistant en plusieurs étapes : la barre et les boutons d'écran ne se cliquent pas tant qu'il tourne, et se libèrent à sa fin. Le canevas dessine alors éteint ce qui mène à un autre écran |

Une valeur qui ne désigne aucun écran — un rang hors de la liste, un nom inconnu — laisse la fenêtre où elle est. Une entrée qui dit l'écran se règle comme toute entrée à la ligne de commande : lancé avec `--ecran=mesures`, un programme dont l'entrée « écran » dit l'écran montré ouvre sa fenêtre sur « Mesures ».

Dans la feuille de style et le script de la vue, l'écran montré se nomme : `:root[data-ecran-montre="mesures"] #titre { … }` ; `filaire.afficher('mesures')` y mène, `filaire.ecran` le dit, et l'événement `filaire-ecran`, sur `document`, annonce chaque changement. Dans un bloc de HTML, `data-vers="mesures"` sur une balise y mène d'un clic (`+1`, `-1` : le suivant, le précédent). « Aperçu » joue les écrans comme le programme ; une variable de l'écran qui est un indicateur n'y varie pas toute seule — elle s'y règle à la main, et sa case « varie » fait défiler les écrans.

**Un panneau, des onglets.** Deux éléments **en contiennent d'autres** ; la palette les range sous « Conteneurs ». C'est le quatrième lot de votre demande du 28 décembre — « des tab ou l'on a des onglets du contenus », « plusieurs panels dans une vue aussi à la façon d'un labwindows/CVI » —, fait le 29 pour la vue web, puis pour la face-avant d'un VI (« Un panneau, des onglets », dans « Face-avant »).

| | |
| --- | --- |
| « Panneau » | Un rectangle et son cadre, avec une barre de titre s'il a un titre (« Titre », dans sa fiche). Ce qu'on y pose se déplace, se grise et se cache avec lui. Pendant que le programme tourne, il reste où vous l'avez dessiné |
| « Onglets » | Plusieurs contenus à la même place : la fenêtre en montre **un à la fois**, le premier au départ, et un clic sur un onglet de leur barre montre le sien. « Barre d'onglets », dans leur fiche, la met en haut, en bas, à gauche, à droite, ou la cache |

![L'onglet « Vue web » de l'exemple DemoVueOnglets. Dans la fenêtre du canevas, « Banc de mesure », 820 × 500 : à gauche, le panneau « Réglages », sous sa barre de titre — la glissière de la consigne, le champ de la tolérance, un texte ; à droite, des onglets, choisis : leur barre a deux onglets, « Mesures », marqué, et « Relevés », et leur contenu montre celui de « Mesures » — la tension, le voyant « dans la tolérance », le bouton « Relever », le graphe « tension au fil des mesures ». Sous eux, posés sur la fenêtre : le voyant « mesure en cours », le compte des tours, « Arrêter ». À gauche, la palette, descendue à sa fin : le décor, puis « Conteneurs » — « Panneau », « Onglets » — et « Écrans ». À droite, la fiche des onglets : leur ID, « classeur » ; « Dans » : « La fenêtre » ; « 2 onglets. Celui-ci a 4 éléments » ; l'onglet dessiné (« 1. Mesures »), son titre, son nom, les boutons « Ajouter », « Vers le début », « Vers la fin », « Supprimer » ; « Barre d'onglets » : « En haut » ; la variable de l'onglet montré : « onglet — abc, entrée » ; puis leur état et leur apparence.](docs/vue-onglets.png)

| Geste | Effet |
| --- | --- |
| Lâcher un élément sur un panneau, sur des onglets | Il y entre — dans des onglets, sur celui que le canevas montre — ; lâché sur le fond de la fenêtre, il en sort. Le conteneur survolé se montre pendant le geste, et c'est celui du dessus, sous la souris, qui reçoit. Une variable ou une forme glissée de la palette y entre de même |
| « Dans » et « Onglet », dans la fiche d'un élément ; « Sortir de… » et « Mettre sur l'onglet », au clic droit | Les mêmes gestes sans la souris. « La fenêtre », dans « Dans », l'en sort |
| Un clic sur un onglet, sur le canevas | Dessine le contenu de cet onglet, et choisit les onglets : leur fiche règle cet onglet-là (« Onglet dessiné ») |
| « Ajouter », « Vers le début », « Vers la fin », « Supprimer », dans la fiche d'onglets | Un onglet de plus ; sa place dans la barre ; le retirer, avec ce qui est posé dessus — il en reste toujours un. « Titre de l'onglet » est ce qu'écrit la barre ; « Nom de l'onglet », ce que disent le modèle, une variable de texte et votre script |
| Un clic dans l'intérieur d'un conteneur ; un geste qui y commence | Le choisit ; trace un cadre de sélection, qui ne prend que ses éléments. Un conteneur se déplace par son bord, sa barre de titre ou sa barre d'onglets |
| Copier, couper, dupliquer, supprimer un conteneur | Avec ce qu'il contient ; Ctrl+Z le rend. La copie d'un élément contenu reste dans le conteneur de son modèle |

La place d'un élément contenu se compte **du coin de l'intérieur** de son conteneur — sous la barre de titre d'un panneau, à côté de la barre d'onglets — : il le suit quand on le déplace. Ce qui dépasse de l'intérieur est coupé, et rien n'y défile : un conteneur qu'on rétrécit cache ce qui n'y tient plus, sans le perdre. Un conteneur se pose dans un autre — un panneau dans un onglet, des onglets dans un panneau —, jusqu'à huit l'un dans l'autre. Un élément est sur **un seul onglet** : ce qui doit rester sous les yeux se pose à côté des onglets, ou dans un panneau. Un conteneur neuf arrive derrière ce qui est déjà dessiné, pour ne rien couvrir ; « Devant » et « Derrière » le rangent ensuite. Dans une vue à plusieurs écrans, un conteneur est sur un écran avec tout ce qu'il contient.

L'apparence d'un conteneur est celle de tout élément (« L'état et l'apparence d'un élément », plus haut) : ses lettres — celles de son titre, de ses onglets —, son fond, sa bordure, « Grisé », « Invisible ». Griser ou cacher un conteneur grise ou cache ce qu'il contient, et chacun y garde ses propres réglages. Rien d'autre ne passe d'un conteneur à ses éléments : sur un fond que vous réglez sombre, la « Couleur du libellé » de ce qui est posé dedans est à régler avec.

Un onglet qu'on quitte fait ce que fait un écran qu'on quitte : ce qui est posé dessus **vit encore** — un indicateur a la valeur du moment, un graphe déroulant continue de recevoir ses points —, un bouton qu'on y tenait est relâché, une saisie en cours y est validée. La touche Tab passe par la barre d'onglets, puis par ce que montre leur contenu.

**Le diagramme et l'onglet montré.** « Variable de l'onglet montré », dans la fiche d'onglets, lie l'onglet à une variable du VI principal ou à une variable globale, comme « Variable de l'écran montré » lie l'écran : un nombre est le rang de l'onglet, à partir de 0 ; un texte, son nom. Une commande : la fenêtre y écrit l'onglet à chaque changement — et au départ, si elle n'en désigne aucun —, et le diagramme change d'onglet en l'écrivant. Un indicateur : seul le diagramme choisit, et la barre d'onglets ne se clique pas tant qu'il tourne. Une valeur qui ne désigne aucun onglet les laisse où ils sont. Chaque élément « Onglets » a sa variable, ou aucune. Dans le script de la vue, l'événement `filaire-onglet`, sur la boîte des onglets — il remonte jusqu'à `document` —, annonce chaque changement : `event.detail.onglets` est le nom des onglets, `event.detail.onglet` celui de l'onglet montré. « Aperçu » joue les onglets comme le programme ; une variable de l'onglet qui est un indicateur n'y varie pas toute seule.

**Une barre de menus.** « Barre de menus », dans la palette, sous « Décor » — et « Ajouter une barre de menus », au clic droit sur le fond. C'est le cinquième lot de votre demande du 28 décembre — « il faudrait également pouvoir mettre un menuBar(et pouvoir choisir de le mettre en haut, sur le coté etc...) » —, fait le 29 ; la face-avant d'un VI a la même (« Une barre de menus », plus haut). Une barre arrive **collée en haut de la fenêtre**, avec un menu et un article. Dans la fenêtre du programme, ses menus se déroulent d'un clic, **par-dessus tout** ce que la fenêtre montre, et se parcourent au clavier ; choisir un article dit son nom au diagramme.

![L'onglet « Vue web » de l'exemple DemoVueMenus. Dans la fenêtre du canevas, 600 × 360 : en haut, la barre de menus, choisie — « Fichier », « Compteur », « Aide » ; le titre « Compteur » est marqué et cerné, et son menu est déroulé sous lui : « Ajouter 1 », « Retirer 1 », un séparateur, « Remettre à zéro ». À gauche, sous elle, une seconde barre, debout : « Ajouter 1 », « Retirer 1 », « Autres » ; le menu déroulé passe devant elle. Dans le reste de la fenêtre : le compteur en grands chiffres, « dernier choix », « choix reçus », une note, « Arrêter ». À gauche, la palette, descendue au décor : « Texte », « Cadre », « Image », « Bloc HTML », « Barre de menus », puis les conteneurs et les écrans. À droite, la fiche de la barre : son ID, « menus » ; « 3 menus, 5 articles » ; « Entrée » : « 2. Compteur » ; son titre, son nom, « Grisé » ; les boutons « + Menu », « + Article », « + Séparateur », « Vers le début », « Vers la fin », « Supprimer » ; « Bord » : « En haut » ; « Variable de l'article choisi » : « choix — abc, locale ».](docs/vue-menus.png)

| Dans la fiche d'une barre | |
| --- | --- |
| « Entrée » | Le menu, l'article ou le séparateur que règlent les champs qui suivent. Le canevas **déroule ce menu** et cerne l'entrée ; un clic sur un titre ou sur une ligne de la barre, sur le canevas, la choisit aussi |
| « Titre », « Nom » | Le titre est ce qui s'écrit, dans la barre ou dans le menu ; le nom, ce que reçoit le diagramme — une lettre sans accent, puis des lettres, des chiffres, « - », « _ ». Un nom ne sert qu'une fois dans une barre, parmi ses menus et leurs articles ; le titre change sans toucher au diagramme |
| « Grisé » | Un article grisé se voit, et ne se choisit pas ; un menu grisé ne se déroule pas |
| « Mène à », dans une vue à plusieurs écrans | L'article mène en plus à un écran — par son nom, « L'écran suivant », « L'écran précédent » —, comme un bouton d'écran : il ne se choisit pas quand il ne mène nulle part, et il est marqué sur l'écran qu'on voit |
| « + Menu », « + Article », « + Séparateur » | Un menu, après celui qu'on règle ; un article, ou un trait, dans ce menu. Un menu **sans article** est lui-même un article : on clique son titre. Deux niveaux, sans sous-menus ; deux cents lignes au plus par barre |
| « Vers le début », « Vers la fin », « Supprimer » | Déplacent l'entrée d'un rang — un menu parmi les menus, une ligne dans son menu — ; la retirent — un menu, avec ses articles |
| « Bord » | « En haut », « En bas », « À gauche », « À droite » : la barre s'y colle, et en prend toute la longueur — couchée en haut et en bas, debout sur un côté, ses titres l'un sous l'autre. Ses menus se déroulent vers l'intérieur de la fenêtre |
| « Variable de l'article choisi » | La variable de texte qui reçoit le nom de l'article qu'on choisit (« Le diagramme et l'article choisi », plus bas) |

**Collée à son bord**, une barre suit ce qui la tient : la fenêtre de la vue quand vous changez sa taille — ou, posée dans un panneau ou des onglets, leur intérieur. Son épaisseur se règle sans la décoller, et suit la taille de ses lettres tant que vous n'y touchez pas. Déplacée ou rallongée à la main, elle n'est plus collée : sa fiche le dit, et « La recoller à son bord » l'y remet ; une barre dupliquée arrive décalée, à coller où vous voulez par « Bord ». Plusieurs barres collées **se partagent les bords dans l'ordre du dessin** : celle de derrière prend tout son bord, les suivantes ce qui reste — posée après celle du haut, une barre de côté commence sous elle ; « Derrière » et « Devant » changent cet ordre. Une barre **couvre** ce qui est sous elle : elle ne pousse pas les autres éléments, à vous de leur laisser sa place. Dans une vue à plusieurs écrans, elle arrive sur tous, comme une barre d'écrans ; « Écran », dans sa fiche, la range sur un seul.

Dans la fenêtre du programme, un clic sur un titre déroule son menu, un second le referme ; une fois un menu déroulé, passer sur un autre titre déroule le sien. Un article choisi, un clic ailleurs, Échap le referment. Au clavier, la touche Tab s'arrête sur chaque titre ; les flèches passent d'un titre à l'autre ; celle qui pointe vers l'intérieur — Bas, pour une barre du haut —, Entrée ou Espace déroulent le menu ; Haut et Bas parcourent ses articles, Entrée ou Espace choisit, Échap referme. Le menu déroulé passe devant les autres éléments, et sort du panneau où sa barre est posée ; près d'un bord de la fenêtre, il se retourne pour y rester. L'apparence d'une barre est celle de tout élément (« L'état et l'apparence d'un élément », plus haut) — ses lettres, son fond, son trait —, et ses menus la prennent avec elle ; grisée, rien ne s'y déroule.

**Le diagramme et l'article choisi.** « Variable de l'article choisi », dans la fiche de la barre, la lie à une variable de **texte**, en **commande** : une entrée du VI principal, ou une variable locale ou globale — la vue la lie alors en commande, et la fiche le fait pour vous. Choisir un article y écrit son **nom**, à chaque fois, même deux fois de suite le même. Le diagramme la lit, agit selon le nom, puis **la vide**, pour attendre le choix suivant : `DemoVueMenus` le fait dans sa boucle — lire « choix » ; s'il vaut « plus », ajouter 1 au compteur ; « moins », retirer 1 ; « zero », le remettre à zéro ; et, s'il n'est pas vide, y écrire le texte vide. Une **structure d'événements** le reçoit aussi bien (« Attendre ce que fait l'utilisateur ») : le cadre qui traite la « valeur changée » de cette variable s'exécute à chaque choix, sa borne `v` donne le nom de l'article, et il n'y a rien à vider. Un **VI de rappel**, « Au changement » dans la même fiche, est appelé à chaque choix, sans rien sur le diagramme que « Exécuter l'IHM » (« Appeler un VI à chaque geste »). Une seule variable sert à toute la barre, et deux barres peuvent régler la même : celles de l'exemple offrent « Ajouter 1 » en deux endroits. C'est ce que vous avez choisi le 29 décembre, sur la carte qui vous le demandait : « Écrire son nom dans une variable ». Sans variable, une barre ne dit rien au diagramme : ses articles mènent à des écrans, ou parlent au script de la vue.

Dans ce script, l'événement `filaire-menu`, sur la boîte de la barre — il remonte jusqu'à `document` —, annonce chaque choix : `event.detail.menu` est le nom de la barre, `event.detail.article` celui de l'article. « Aperçu » joue la barre comme le programme : l'article choisi y arrive à la variable, et le journal le note.

```js
document.addEventListener('filaire-menu', (e) => {
  if (e.detail.article === 'aide') document.getElementById('note').hidden = false;
});
```

**Sa feuille de style et son script.** « Style » et « Script », en haut de l'onglet et dans le menu « Affichage », ouvrent `perso.css` et `perso.js` dans l'éditeur de code. Le texte y est coloré, ses lignes numérotées, et ce qui cloche se lit dessous : une accolade sans sa paire, une chaîne pas fermée, une variable que la vue ne lie pas. Ctrl+Espace propose ce que la vue a — ses éléments (`#consigne`), les propriétés, les couleurs du thème (`--paper`, `--ink`…), les fonctions de `filaire`, les noms de ses variables. Un point marque le sous-onglet qui n'est pas enregistré ; Ctrl+S écrit ensemble le dessin et les textes, et crée le fichier qui n'existait pas encore. La vue les charge une fois ses éléments en place : chacun y porte son ID, et `filaire` y lit et règle les variables (« `filaire.js` », plus bas). Un fichier changé hors de Filaire est relu au retour dans la fenêtre, s'il n'est pas modifié ici ; « Relire » le reprend du disque.

Le canevas applique la feuille de style à mesure que vous l'écrivez, avec les images du dossier de la vue. Il ne joue pas la vue pour autant : aucun script n'y tourne — « Aperçu » montre `perso.js` à l'œuvre, sans compiler —, un bloc de HTML y est inerte, et rien ne s'y charge d'ailleurs que de ce dossier : une déclaration qui nomme une autre adresse n'y est pas appliquée, ni `@import` ni `@font-face`. Un projet reçu d'un autre s'ouvre ainsi sans que la feuille de style ni les blocs de HTML de sa vue atteignent l'éditeur, ni n'aillent rien chercher ailleurs. `vw`, `vh` et `@media` y mesurent la fenêtre de l'éditeur, non celle du programme.

![Le sous-onglet « Style » de l'onglet « Vue web », pour l'exemple DemoVueDessinee. En haut, « Dessin », « Style » — marqué d'un point : le texte n'est pas enregistré — et « Script ». Dessous, le chemin du fichier, ihm/principale/perso.css, ce qu'il est (« La page charge cette feuille une fois ses éléments dessinés. Le canevas l'applique dès qu'elle est écrite. ») et le bouton « Relire ». Le texte est coloré, ses lignes numérotées : les deux règles de l'exemple — le titre souligné d'un trait, la tension qui passe au rouge hors de la tolérance — et une troisième en cours d'écriture, « #courbe { --plot-bg: var(--p » : la liste propose les couleurs du thème qui commencent ainsi, --panel, --paper, --plot-bg, --plot-grid, et dit de la première ce qu'elle colore, « le fond d'une liste, d'un en-tête ». À droite, la fiche de la vue, et son réglage « Thème ».](docs/vue-style.png)

**Le thème.** « Thème », dans la fiche de la vue : « Clair », « Sombre », ou « Comme le système » — la fenêtre du programme est alors sombre quand la machine où il tourne l'est, et la suit si son réglage change. Le canevas montre ce thème. Ses couleurs sont des variables, que votre feuille de style ajuste, thème par thème :

```css
:root { --paper: #fffdf5; --hi: #0a6; }                       /* le thème clair */
:root[data-theme="dark"] { --paper: #101820; --hi: #4dd; }    /* le thème sombre */
```

« Style » propose ces variables, avec ce que chacune colore : le fond de la fenêtre (`--paper`), le texte (`--ink`), les bordures (`--line`), ce qui est mis en avant (`--hi`), le fond et la grille d'un graphe (`--plot-bg`, `--plot-grid`)… Une vue claire — le réglage d'office — n'a rien de changé : son programme sert la même page qu'avant, à l'octet près.

![L'onglet « Vue web » de DemoVueDessinee, la vue réglée sur le thème « Sombre » dans sa fiche, à droite. Le canevas montre la fenêtre du programme sombre — son fond, ses cadres, ses champs, son graphe, ses boutons — dans l'éditeur resté clair : la palette, la barre de l'onglet et la fiche gardent le thème de l'éditeur. Le point de l'onglet et celui du sous-onglet « Dessin » disent que ce réglage n'est pas encore enregistré.](docs/vue-theme.png)

**L'aperçu.** « Aperçu », en haut de l'onglet — et « Aperçu de la vue web, sans compiler », au menu « Exécution » —, joue la vraie page de la vue dans l'onglet, sans compiler le programme : ses éléments, votre feuille de style, votre script, tels qu'ils sont dans l'éditeur, enregistrés ou non. Il n'y a pas de programme : un **programme simulé** répond à la page, dans le volet de gauche.

| | |
| --- | --- |
| « Indicateurs : le programme les écrit » | Chaque indicateur de la vue, avec sa valeur, qui se règle là : la page la montre aussitôt. « varie » le fait bouger tout seul — un nombre oscille entre ses bornes, un booléen bascule, un tableau de nombres ondule, de quoi voir un graphe tracer ; « Les indicateurs varient », en haut, le dit pour tous |
| « Commandes : la page les règle » | Chaque commande, avec ce que la page y a écrit : la glissière qu'on tire, le bouton qu'on presse |
| « Journal de la page » | Ce que la page a demandé au programme, ce qui lui a été refusé — une valeur qui ne convient pas au type —, et ce qu'elle a à redire : une erreur de script et sa ligne, un fichier qui ne se charge pas, ce qu'elle écrit par `console.warn` et `console.error` |
| « Relancer » | Recharge la page devant un programme simulé neuf |
| « Finir le diagramme » | Le programme simulé finit, comme un diagramme arrivé au bout : la page le montre, ses commandes ne sont plus lues. La commande d'arrêt de la vue, mise à vrai par la page, le finit de même |

La page est dans un cadre à la taille que la vue donne à sa fenêtre ; tirer son coin en essaie une autre sans rien changer à la vue — de quoi voir ce que fait « À l'échelle de la fenêtre » —, et « Y revenir » la reprend. La fiche de la vue reste à droite : un réglage changé, un texte retouché dans « Style » ou « Script », un élément déplacé dans « Dessin », et l'aperçu repart de lui-même ; enregistrer ne le relance pas. Une vue écrite à la main a le même aperçu.

![Le sous-onglet « Aperçu » de l'onglet « Vue web », pour l'exemple DemoVueDessinee. À droite, la page de la vue dans un cadre de 820 × 500, comme dans la fenêtre du programme : « Banc de mesure », le cadre « Commandes » — la glissière de la consigne, tirée à 6,65 V, la tolérance, les boutons « Relever » et « Arrêter » — et le cadre « Mesures » — la tension, le voyant vert, la courbe, la liste des relevés. Dessous : « 820 × 500 : la taille que la vue donne à sa fenêtre. Tirez le coin pour en essayer une autre. » À gauche, le volet « Programme simulé » : « Relancer », « Finir le diagramme », la case « Les indicateurs varient », cochée ; les indicateurs — tension, dans la tolérance, relevés, opérateur, évolution, écart, tours —, chacun avec sa valeur et sa case « varie » ; le début des commandes ; et le journal de la page : « La page s'est présentée au programme. », « « consigne » ← 6.65 », « « relever » : appuyé ». À droite, la fiche de la vue.](docs/vue-apercu.png)

Ce que l'aperçu ne joue pas : le diagramme — rien n'y calcule, les valeurs sont celles que vous donnez au programme simulé, ou qu'il fait varier — ; ses boîtes de dialogue ; `alert`, `confirm`, et une fenêtre que la page ouvrirait, que son cadre refuse. Une page qui ne charge pas `filaire.js` est montrée, sans être liée. Un texte, un cluster, une matrice ne varient pas tout seuls. Un clic dans la page lui donne le clavier, comme dans la fenêtre du programme : Tab y parcourt ses commandes, F5 et Ctrl+R ne rechargent qu'elle ; les raccourcis de l'éditeur reprennent après un clic hors de la page — Ctrl+S, tapé dans la page, n'enregistre pas, et le journal le rappelle. La page ne commande rien à l'éditeur : ce peut être celle d'un projet reçu d'un autre.

Un script qui ne rend pas la main — une boucle sans fin, la faute la plus ordinaire d'un script qu'on essaie — fige la page de l'aperçu, et elle seule : l'outil la sert à une autre adresse de la machine que l'éditeur (`127.0.0.2` et les suivantes), et le navigateur lui donne un processus à elle. L'éditeur répond toujours, rien n'y est perdu, et le journal dit que la page ne répond plus. Corrigez le script dans « Script » et revenez à l'aperçu, ou rechargez la page par « Relancer ».

**Une fenêtre de bureau, sans navigateur.** « Fenêtre », dans la fiche de la vue : « Du navigateur », ou « De bureau ». En « De bureau », le programme crée sa fenêtre et y dessine la vue lui-même : ni Edge, ni Chrome, ni page, ni serveur local — une application de bureau ordinaire, en un seul exécutable. C'est ce que vous avez demandé le 27 décembre à 18 h 18 (« sans dépendre d'un webviewer et avoir une vraie application de bureau ») et choisi le 28 à 17 h 59. Rien d'autre ne change : le même onglet « Vue web », le même dessin, les mêmes variables, le même diagramme. On dessine, puis on choisit la fenêtre, et l'on en change quand on veut ; le canevas le dit sous son cadre (« …, de bureau »). Une structure d'événements y reçoit ce qu'on fait dans la fenêtre comme elle le reçoit d'une page (« Attendre ce que fait l'utilisateur : la structure d'événements », plus bas) : les deux travaux, menés à part, se sont rejoints le 29 décembre. Un nœud « Propriétés » y règle les éléments de même (« Régler un élément depuis le diagramme : le nœud « Propriétés » », plus bas).

![La fenêtre de bureau du programme de l'exemple DemoVueBureau pendant qu'il tourne, dessinée par le programme lui-même, sans navigateur : « Banc de mesure ». À gauche, le cadre « Commandes » : l'opérateur « Zoé », la glissière de la consigne à 5.00 V, la tolérance, l'interrupteur « perturbation » sur « forte », les boutons « Relever » et « Arrêter ». À droite, le cadre « Mesures » : la tension, le voyant « dans la tolérance » éteint, la courbe de la tension, qui s'élargit depuis la perturbation, la barre de l'écart absolu et trois relevés. En bas, l'écart et le nombre de tours](docs/vue-bureau.png)

Elle dessine le bouton et le bouton lumineux, l'interrupteur, ceux à bascule et à levier, la case à cocher, le voyant — rond ou carré, de la couleur qu'on veut —, le champ, la glissière, le bouton rotatif, la barre, le réservoir, le thermomètre, le cadran, le grand afficheur, la liste de choix, le champ de texte, la liste, le tableur, l'arbre, le groupe, les trois graphes, le texte, le cadre, l'image, la barre et le bouton d'écran, le panneau, les onglets et la barre de menus, aux mesures et aux couleurs de la page, dans le thème de la vue ; ses écrans et la variable de l'écran montré ; l'ordre de tabulation et le clavier ; « Au démarrage » et « Contenu de la fenêtre » ; la fin du diagramme et la fermeture de la fenêtre ; les boîtes de dialogue du diagramme, dessinées dans la fenêtre. Son texte est écrit dans la police du poste (Segoe UI sous Windows) : ce n'est pas la page au pixel près.

**Les cadrans, les barres et les interrupteurs du 28 décembre y sont dessinés depuis le 29** (« Cadrans, barres, interrupteurs », plus haut), comme dans la page : le cadran et son aiguille, ses zones de couleur ; le bouton rotatif, que l'on tire autour de son centre ou que l'on règle au clavier ; le réservoir et le thermomètre ; le grand afficheur ; les interrupteurs à bascule et à levier ; le bouton lumineux et son témoin ; une barre et une glissière debout ; la couleur d'une barre, ses graduations, son repère, ses zones de couleur, sa valeur qu'on n'écrit pas. Une échelle y est calculée comme dans la page, au chiffre près : un essai compare les deux. Voici `DemoTableauDeBord` (« Cadrans, barres, interrupteurs », plus haut), dont on a seulement réglé « Fenêtre » sur « De bureau » :

![Le tableau de bord de l'exemple DemoTableauDeBord dans une fenêtre de bureau, que le programme dessine lui-même, sans navigateur : la même vue sombre que plus haut, la consigne tournée de même à 45. En haut, quatre cadres. « Régime moteur » : le cadran de 0 à 55, son arc vert puis rouge à partir de 45, l'aiguille à 45, « 45.0 » en grands chiffres gras, « RPS » dessous. « Vitesse » : « 21.5 » en très grands chiffres bleus, « m/s » à côté. « Température » : « 88.1 °C » en grands chiffres orange, et dessous la barre de 0 à 120, orange, un repère rouge à 95. « Réservoir » : la cuve bleue graduée de 0 à 100, « 92 % » dessous. En bas, le cadre « Commandes » : le bouton rotatif tourné à « 45.0 RPS » ; le bouton lumineux « Marche », son témoin allumé ; le bouton « Faire le plein » ; l'interrupteur à bascule « ventilateur », sur « O », « à l'arrêt » ; le voyant carré « surchauffe », éteint, « non » ; le bouton « Arrêter ».](docs/tableau-de-bord-bureau.png)

Ce n'est toujours pas la page au pixel près : la police est celle du poste, les arcs sont lissés par une autre bibliothèque. Quand le designer apprend une forme avant cette fenêtre, elle montre la forme la plus proche ; la fiche de la vue et celle de l'élément le disent, et l'onglet « Erreurs », en avertissement. Ce n'est le cas d'aucune aujourd'hui : elle dessine toutes les formes que le designer sait poser, sauf le bloc de HTML.

**L'état et l'apparence d'un élément y sont dessinés aussi** (« L'état et l'apparence d'un élément », plus haut) : grisé, invisible ; la police, la taille, le gras, l'italique et la couleur de ses lettres, la couleur de son libellé ; son fond, sa bordure, l'épaisseur et l'arrondi de celle-ci. Une case, un bouton grandissent avec leurs lettres, comme dans la page. Une police que vous nommez est cherchée parmi celles du PC qui exécute le programme — celles de Windows et celles que vous avez installées pour vous —, par son nom de famille ; faute d'italique ou de gras dans cette police, la fenêtre la penche ou l'épaissit, comme un navigateur. Ce qui s'écarte de la page : la largeur d'un texte, d'un ou deux pour cent ; un texte qu'on est en train d'écrire dans un champ, et un texte de plusieurs lignes qu'on règle, qui ne sont ni penchés ni épaissis faute de mieux ; la liste ouverte d'une liste déroulante, aux couleurs de la fenêtre ; un élément grisé posé ailleurs que sur un fond uni — sur une image —, pâli partie par partie.

**Les panneaux, les onglets et la barre de menus y sont dessinés aussi** (« Un panneau, des onglets », « Une barre de menus », plus haut), comme dans la page : un panneau, son titre et ce qu'il contient ; des onglets en haut, en bas, sur un côté, ou sans leur barre, et la variable de l'onglet montré ; une barre de menus au bord que vous voulez, à la souris, au doigt ou au clavier. La fenêtre dessine ses menus elle-même, au lieu de les demander à Windows : c'est pourquoi la barre se pose en haut, en bas ou sur un côté, et prend les lettres et les couleurs que vous lui réglez. Ses listes restent dans la fenêtre, et défilent quand elles sont trop longues ; un menu déroulé se referme quand vous passez à une autre fenêtre. Voici `DemoVueOnglets` et `DemoVueMenus`, dont on a seulement réglé « Fenêtre » sur « De bureau » :

![Deux fenêtres de bureau, que leurs programmes dessinent eux-mêmes, sans navigateur. À gauche, l'exemple DemoVueOnglets, « Banc de mesure » : le panneau « Réglages », avec la glissière de la consigne à 5.00 V, la tolérance à 0.1 V et un texte qui se replie à son bord ; à côté, les onglets « Mesures », montré, et « Relevés » ; dans « Mesures », la tension, le voyant « dans la tolérance » allumé, le bouton « Relever » et la courbe de la tension au fil des mesures ; dessous, le voyant « mesure en cours », le nombre de tours et le bouton « Arrêter ». À droite, l'exemple DemoVueMenus : la barre de menus « Fichier », « Compteur », « Aide » en haut, « Compteur » déroulé sur « Ajouter 1 », que le clavier tient, « Retirer 1 » et, sous un trait, « Remettre à zéro » ; une seconde barre debout à gauche ; le compteur à 3, le dernier choix, « plus », et trois choix reçus](docs/vue-bureau-menus.png)

**Le tableur et l'arbre y sont dessinés aussi** (« Un tableur, un arbre », plus haut), à la souris, au doigt et au clavier, comme dans la page : on choisit des cases et on y tape ; on ajoute, on retire, on déplace des lignes ; on tire la largeur d'une colonne ; on ouvre et on ferme des branches, on en choisit une. Copier et coller passent par le presse-papiers de l'ordinateur : des cases vont vers votre tableur du bureau et en reviennent, leurs nombres écrits avec la virgule, ou le point, que Windows est réglé pour écrire. Ce que vous tapez dans une case est pris dès que vous passez à autre chose, et abandonné si le diagramme finit. Laissez la souris une demi-seconde sur un texte coupé, sur une croix ou sur une saisie qui ne convient pas : une bulle dit ce qu'il en est. Voici `DemoVueTableur`, dont on a seulement réglé « Fenêtre » sur « De bureau » :

![Une fenêtre de bureau, que son programme dessine lui-même, sans navigateur : l'exemple DemoVueTableur, un devis. À gauche, le catalogue, un arbre aux branches ouvertes : « Main-d'œuvre », « Visserie » et ses trois articles, « Électricité » et ses deux articles, dont « Relais », choisi ; dessous, le bouton « Ajouter au devis ». Au milieu, le tableur du devis, trois lignes d'un article, d'une quantité et d'un prix ; la quantité de « Main-d'œuvre » se règle dans sa case, et une croix, au bout, retire la ligne ; dessous, un second tableur dit le montant de chacune. À droite, le tarif, un prix par article, et le total en grands chiffres, 134.00 €](docs/vue-bureau-tableur.png)

Quatre réglages de plus apparaissent dans la fiche de la vue, que la fenêtre d'un navigateur ne sait pas tenir — votre demande du 25 décembre :

| Réglage | Effet |
| --- | --- |
| « Croix de la fenêtre » : « Inactive tant que le diagramme tourne » | Fermer la fenêtre — sa croix, Alt+F4 — ne fait rien tant que le diagramme tourne : prévoyez un bouton « Arrêter ». Une fois le diagramme fini, la croix ferme la fenêtre |
| « Taille de la fenêtre » : « Fixe » | Ni son bord ni sa case d'agrandissement ne changent sa taille. « Au démarrage » vaut toujours : elle peut s'ouvrir agrandie ou en plein écran |
| « Déplacement » : « Reste où elle s'ouvre » | Au milieu de l'écran, sans qu'on puisse la tirer par sa barre de titre. Sous Windows seulement |
| « Premier plan » : « Toujours devant les autres » | La fenêtre reste visible quand on en clique une autre |

L'**icône** de la fenêtre est le fichier `favicon.ico` du dossier de la vue : celle de sa barre de titre et de la barre des tâches. Le fichier de l'exécutable, dans l'Explorateur, garde l'icône ordinaire.

**Ce qui ne vit que dans un navigateur n'y est pas** : `perso.css` et `perso.js`, un bloc de HTML, une image qui n'est ni PNG, ni BMP, ni JPEG — un cadre vide tient la place du bloc ou de l'image. La fiche de la vue le dit, en nommant ce que cette vue y perd ; l'onglet « Erreurs » en fait un avertissement, qui n'empêche pas de compiler ; « Style » et « Script » disent leur texte sans effet. La vue reste bonne pour la fenêtre du navigateur, où tout revient. Une page écrite à la main n'a pas de fenêtre de bureau : c'est une erreur, et « Reprendre la page à la main… » ne se propose pas. « Aperçu » joue toujours la vue dans une page, devant le programme simulé : les mêmes éléments, sans la feuille de style ni le script ; « Exécuter » ouvre la vraie fenêtre.

**Pour la compiler**, il faut MinGW-w64 pour x86-64 — g++ ou clang++ ; pas encore MSVC, que Filaire refuse d'une phrase — et le dossier `tiers/` à côté de `filaire.exe` (« Compiler l'outil », plus haut). La première compilation d'un programme à fenêtre de bureau prépare Dear ImGui pour votre poste et le garde (`%LOCALAPPDATA%\Filaire\Tiers`) : une quinzaine de secondes de plus sur la machine des essais, sans doute davantage sur un PC qui émule son compilateur ; les suivantes, et celles de vos autres projets, vont comme d'habitude. Le programme tient en un exe, sans DLL à côté de lui. Filaire pose près de lui `<programme>.licences.txt`, la notice des deux bibliothèques (zlib pour SDL3, MIT pour Dear ImGui) : joignez-la au programme quand vous le donnez à quelqu'un. Sous Linux, SDL3 n'est pas livrée compilée : `tools/construire-sdl.sh` la construit, une fois.

Si la fenêtre ne peut pas s'ouvrir — une machine sans écran —, le programme le dit et s'arrête, code 3 ; `--sans-ihm` compile le programme de console.

**Le dossier de la vue.**

| Fichier | Ce qu'il est |
| --- | --- |
| `vue.ihm.json` | Le modèle de la vue : la fenêtre, ses écrans si elle en a plusieurs, et ses éléments, ceux qui en contiennent d'autres compris. C'est lui que l'onglet « Vue web » enregistre ; il se lit, et s'écrit aussi à la main |
| `perso.css`, `perso.js` | Facultatifs : votre feuille de style et votre script, que les sous-onglets « Style » et « Script » écrivent, chargés une fois la vue dessinée. Chaque élément y porte son ID (`#consigne`), et `filaire` y lit et règle les variables |
| les images, et le reste | Ce que la vue montre et ce que vos fichiers demandent, dans des sous-dossiers au besoin. « Importer une image… », dans la fiche de la vue, copie l'image dans ce dossier, sous un nom sans accent ni espace |
| `index.html` | La page d'une vue écrite à la main (plus bas), de bout en bout ou reprise du dessin ; une vue dessinée n'en a pas |

Tout ce que contient ce dossier entre dans l'exécutable à la compilation : huit mégaoctets au plus, et des noms sans accent ni espace (des lettres, des chiffres, « - », « _ », « . »), que la page écrit tels qu'ils sont, majuscules comprises. La vue ne change donc, dans le programme, qu'en le relançant (F5) : il se recompile. Dans l'éditeur, le canevas applique `perso.css`, et « Aperçu » joue la vue entière, `perso.js` compris, sans compiler.

```json
{
  "format": 2,
  "window": {"title": "Banc de mesure", "w": 820, "h": 500, "fit": "scale", "end": "close", "stop": "v4"},
  "items": [
    {"id": "titre", "kind": "label", "x": 20, "y": 14, "text": "Banc de mesure", "size": 20},
    {"id": "consigne", "kind": "slider", "var": "v1", "x": 40, "y": 160, "w": 210, "min": 0, "max": 10, "unit": "V", "digits": 2},
    {"id": "arreter", "kind": "button", "var": "v4", "x": 40, "y": 360, "w": 210, "text": "Arrêter"},
    {"id": "courbe", "kind": "chart", "var": "v9", "x": 310, "y": 160, "w": 320, "h": 240, "history": 300}
  ]
}
```

`window` porte les réglages de la fiche de la vue : `title` (le nom du projet, s'il manque), `w` et `h` (la taille de la fenêtre, en pixels), `start` (`maximized`, la fenêtre agrandie ; `fullscreen`, le plein écran), `fit` (`scale` : à l'échelle de la fenêtre), `theme` (`dark` : la fenêtre sombre ; `system` : comme le système de la machine), `end` (`close` : la fenêtre se ferme à la fin du diagramme), `stop` (la commande booléenne que la fermeture de la fenêtre met à vrai), `kind` (`desktop` : la fenêtre de bureau) et, pour elle, `closable`, `resizable`, `movable` (`false` : la croix inactive tant que le diagramme tourne, la taille fixe, la fenêtre qui reste où elle s'ouvre) et `top` (`true` : toujours devant les autres). Chaque ligne de `items` est un élément : son ID (`id`), sa forme (`kind`), sa variable (`var`), sa place (`x`, `y`, et `w`, `h` s'il en a), puis ses réglages, et son rang de tabulation s'il en a un (`tab`, à partir de 1). L'éditeur nomme la variable par son identifiant dans le VI (`v1`), ou dans les globales du projet (`g1`) : la renommer ne casse rien. À la main, elle peut s'écrire par son nom, qu'il faut alors suivre. Une globale liée en commande le dit : `"role": "control"`.

Une vue à plusieurs écrans est au format 3. `screens` liste ses écrans, dans l'ordre ; un élément dit le sien (`"screen": "reglages"`), et sans cette clé il est sur tous ; `window.screen` nomme la variable de l'écran montré. La barre et le bouton d'écran sont deux sortes d'éléments : `nav` (`"dir": "v"` : en colonne) et `goto` (`to` : le nom d'un écran, `"+1"` ou `"-1"` ; `text`, s'il a un texte à lui). Une vue à un seul écran reste au format 2, qu'une version d'avant lit ; devant une vue à écrans, une version d'avant refuse de l'ouvrir, et le dit. De même, une vue qui se sert d'un cadran, d'un réservoir, d'un thermomètre, d'un grand afficheur, d'un bouton rotatif, d'un interrupteur à bascule ou à levier, ou d'un bouton lumineux (`gauge`, `tank`, `thermo`, `big`, `knob`, `rocker`, `toggle`, `lit`) est au format 4. Les réglages d'une échelle s'écrivent sur la ligne de l'élément : `min`, `max`, `scale` (ses graduations), `ticks` (ses divisions), `readout` (la valeur en chiffres), `mark` (le repère), `zones` (`[{"from": 45, "color": "red"}]`) ; `color` est un nom — `green`, `red`, `amber`, `blue` — ou `#c00000` ; `"dir": "v"` dresse une barre ou une glissière, `"shape": "square"` fait un voyant carré.

```json
{
  "format": 3,
  "window": {"title": "Banc de mesure", "w": 820, "h": 500, "fit": "scale", "end": "close", "stop": "v4", "screen": "v5"},
  "screens": [
    {"id": "reglages", "title": "Réglages"},
    {"id": "mesures", "title": "Mesures"},
    {"id": "releves", "title": "Relevés"}
  ],
  "items": [
    {"id": "barre", "kind": "nav", "x": 20, "y": 56, "w": 780, "h": 34},
    {"id": "consigne", "kind": "slider", "screen": "reglages", "var": "v1", "x": 40, "y": 150, "w": 300, "min": 0, "max": 10, "unit": "V", "digits": 2},
    {"id": "commencer", "kind": "goto", "screen": "reglages", "x": 40, "y": 340, "w": 220, "to": "mesures", "text": "Commencer les mesures"},
    {"id": "apres", "kind": "goto", "x": 160, "y": 446, "w": 130, "to": "+1"}
  ]
}
```

Une vue qui a un panneau ou des onglets est au format 5. Un panneau est un élément de sorte `panel` (`text` : son titre) ; des onglets, de sorte `tabs` : `pages` liste leurs onglets, dans l'ordre — un nom (`id`), un titre (`title`) —, `side` dit où est leur barre (`bottom`, `left`, `right` ; `none` : cachée ; sans la clé, en haut), `var` nomme la variable de l'onglet montré. Un élément dit ce qui le contient (`"in": "classeur"`) et, dans des onglets, le sien (`"page": "releves"` ; sans la clé, le premier) : ses `x` et `y` se comptent alors du coin de l'intérieur de son conteneur. Il ne dit pas d'écran : il est sur celui de son conteneur. Un conteneur est un élément comme un autre, sur sa ligne : rien n'est emboîté dans le fichier.

```json
{
  "format": 5,
  "window": {"title": "Banc de mesure", "w": 820, "h": 500, "fit": "scale", "end": "close", "stop": "v4"},
  "items": [
    {"id": "reglages", "kind": "panel", "x": 20, "y": 60, "w": 250, "h": 370, "text": "Réglages"},
    {"id": "consigne", "kind": "slider", "in": "reglages", "var": "v1", "x": 14, "y": 14, "w": 220, "min": 0, "max": 10, "unit": "V", "digits": 2},
    {"id": "classeur", "kind": "tabs", "var": "v5", "x": 290, "y": 60, "w": 510, "h": 370, "pages": [{"id": "mesures", "title": "Mesures"}, {"id": "releves", "title": "Relevés"}]},
    {"id": "tension", "kind": "field", "in": "classeur", "page": "mesures", "var": "v6", "x": 16, "y": 14, "unit": "V", "digits": 3},
    {"id": "liste", "kind": "list", "in": "classeur", "page": "releves", "var": "v8", "x": 16, "y": 14, "w": 220, "h": 310, "digits": 3}
  ]
}
```

Une vue qui a une barre de menus est au format 6. La barre est un élément de sorte `menu` : `menus` liste ses menus, dans l'ordre — un nom (`id`), un titre (`title`), et ses lignes (`items`) : des articles, écrits de même, et des séparateurs (`{"sep": true}`). `"dimmed": true` grise un menu ou un article ; `to` nomme l'écran où un article mène (`"+1"` : le suivant, `"-1"` : le précédent). `dock` dit le bord vers lequel la barre est tournée — `bottom`, `left`, `right` ; absent : en haut —, et `var` la variable de l'article choisi. Sa place et sa taille sont celles que l'éditeur lui a données en la collant ; une variable locale qui reçoit l'article est liée en commande dans `vars` :

```json
{
  "format": 6,
  "window": {"title": "Compteur à menus", "w": 600, "h": 360, "end": "close", "stop": "v4"},
  "items": [
    {"id": "menus", "kind": "menu", "var": "v1", "x": 0, "y": 0, "w": 600, "h": 30, "menus": [{"id": "fichier", "title": "Fichier", "items": [{"id": "enregistrer", "title": "Enregistrer…", "dimmed": true}, {"sep": true}, {"id": "quitter", "title": "Quitter"}]}, {"id": "aide", "title": "Aide"}]},
    {"id": "cote", "kind": "menu", "var": "v1", "x": 0, "y": 30, "w": 160, "h": 330, "dock": "left", "menus": [{"id": "plus", "title": "Ajouter 1"}, {"id": "moins", "title": "Retirer 1"}]},
    {"id": "valeur", "kind": "big", "var": "v2", "x": 200, "y": 56, "w": 200, "size": 56}
  ],
  "vars": [
    {"var": "v1", "role": "control"}
  ]
}
```

Une vue qui a un tableur ou un arbre est au format 8. Un tableur est un élément de sorte `table` : `cols` règle ses colonnes, dans l'ordre où il les montre — l'identifiant du champ (`id` ; dans un tableau à deux dimensions, son rang ; `"@"` pour les clés d'un dictionnaire, `"0"` pour une valeur simple), `title`, `w`, `digits`, `"hidden": true` ; une colonne qu'on ne nomme pas vient après, à son réglage d'office —, puis `"head": false` (sans titres), `"rowNums": false` (sans rangs), `stripes`, `"addRows": false` et `follow`. Un arbre est de sorte `tree` : `nodes` porte ses branches — un nom (`id`), un titre (`title`), `"dimmed": true`, `"open": true`, et les siennes (`items`) — ; ou `more` nomme le tableau de textes qui les donne, et `sep` ce qui en sépare les morceaux ; `"unfolded": true` les ouvre toutes :

```json
{
  "format": 8,
  "window": {"title": "Devis", "w": 960, "h": 540, "fit": "scale", "end": "close", "stop": "v8"},
  "items": [
    {"id": "catalogue", "kind": "tree", "var": "v3", "x": 20, "y": 56, "w": 220, "h": 380, "more": ["v2"], "unfolded": true},
    {"id": "ecran", "kind": "tree", "var": "v9", "x": 20, "y": 450, "w": 220, "h": 80, "nodes": [{"id": "saisie", "title": "Saisie", "open": true, "items": [{"id": "lignes", "title": "Lignes"}]}, {"id": "aide", "title": "Aide", "dimmed": true}]},
    {"id": "devis", "kind": "table", "var": "v5", "role": "control", "x": 260, "y": 56, "w": 400, "h": 220, "cols": [{"id": "f1", "title": "Article", "w": 170}, {"id": "f3", "title": "Prix (€)", "digits": 2}]},
    {"id": "montants", "kind": "table", "var": "v6", "x": 260, "y": 296, "w": 400, "h": 200, "stripes": true, "follow": true}
  ]
}
```

**Ce qui ne va pas** se lit dans l'onglet « Erreurs », avant même que la vue soit enregistrée ; un clic sur la ligne montre l'élément. Une erreur empêche de construire le programme : une variable que ni le VI principal ni les globales du projet n'ont, un rôle qui contredit la variable, une commande d'arrêt qui n'est pas une commande booléenne, une variable de l'écran montré, ou de l'onglet montré, qui n'est ni un nombre ni un texte, une variable de l'article choisi qui n'est pas un texte, ou que la fenêtre ne règle pas — une sortie, une variable liée en indicateur —, une barre de menus de plus de deux cents lignes, un arbre de plus de cinq cents branches, une variable de ses branches que le VI n'a pas, un fichier au nom accentué, un modèle illisible ; pour une page écrite à la main, une page absente, ou une fenêtre de bureau, qui ne montre qu'une vue dessinée. Un avertissement ne l'empêche pas : un élément lié à rien, qui est dessiné et ne fait rien ; une forme qui ne convient pas à sa variable — l'élément prend la forme qui convient, et sa fiche propose de la garder ; une variable globale que la vue règle et que le diagramme écrit ; un élément rangé sur un écran que la vue n'a pas — il est montré sur tous — ; un bouton d'écran qui ne mène nulle part ; un élément qui se dit dans ce qui n'est ni un panneau ni des onglets, ou dans ce qui est déjà dans lui — il est posé dans la fenêtre — ; un élément sur un onglet que ses onglets n'ont pas — il est montré sur le premier — ; un menu ou un article sans nom, mal nommé, ou dont le nom sert déjà dans sa barre — il est ignoré — ; un article qui mène à un écran que la vue n'a pas — il est grisé — ; une branche sans nom, mal nommée, ou dont le nom sert déjà dans son arbre — elle est ignorée, avec celles qu'elle contient — ; un arbre dont les branches viendraient d'une variable qui n'est pas un tableau de textes ; pour une fenêtre de bureau, ce qu'elle ne montrera pas — la feuille de style et le script de la vue, un bloc de HTML, une image d'un format qu'elle ne lit pas.

**Une page écrite à la main.** Dans la fiche de la vue, « Page » : « Écrite à la main ». Le programme ouvre alors `index.html`, du dossier de la vue, à la place du dessin ; la première fois, Filaire y crée une page de départ, qui montre toutes les variables liées. Le dessin reste dans le modèle, et « Dessinée ici » le retrouve. La page s'écrit dans Filaire, dans le sous-onglet « Page », colorée comme une page ; les feuilles de style, les scripts et les autres textes de son dossier ont chacun le leur. Une variable locale du VI principal, ou une variable globale du projet, se lie à une telle page en la nommant dans le modèle :

```json
{
  "format": 1,
  "window": {"title": "Banc de mesure", "w": 820, "h": 500, "end": "close", "stop": "arrêter"},
  "page": "index.html",
  "vars": [{"var": "écart"}, {"var": "seuil", "role": "control"}]
}
```

Dans `vars`, une variable locale ou une globale sans `role` est un indicateur ; `"role": "control"` en fait une commande. Les entrées et les sorties du VI principal n'ont pas à y figurer. Le reste du dossier est ce que la page demande : feuilles de style, scripts, images, polices. « Aperçu » joue cette page comme une vue dessinée, sans compiler.

**Reprendre la page à la main.** Une vue dessinée devient une page écrite à la main sans repartir de rien : « Reprendre la page à la main… », dans la fiche de la vue et dans le menu « Édition ». Filaire écrit alors `index.html` d'après le dessin, **une fois pour toutes** : le décor — textes, cadres, images, blocs de HTML — en HTML ordinaire, et chaque élément lié à une variable dans une boîte, à sa place, qui dit ce qu'elle montre :

```html
<div id="consigne" class="face-item vue-item" style="left: 40px; top: 160px; width: 210px"
     data-filaire='{"kind":"slider","var":"consigne","min":0,"max":10,"unit":"V","digits":2}'></div>
```

`filaire/js/vue.js`, que la page charge et que le programme fournit, dessine dans chaque boîte l'élément de Filaire et le fait vivre : la page reprise se comporte comme la vue dessinée, et l'aperçu les montre pareilles. Elle est ensuite à vous, dans le sous-onglet « Page ». Une boîte se déplace, change de taille, se range ailleurs dans la page ; on en ajoute de la même façon — `kind` est sa forme, `var` le nom de sa variable, le reste ses réglages, ceux de sa fiche ; on en remplace une par son propre HTML, que `filaire.ecouter` et `filaire.ecrire` font vivre. Ce qu'une boîte dit de travers — un JSON qui ne se lit pas, une forme inconnue, une variable que la vue ne lie pas — s'écrit dans la console du navigateur, et dans le journal de l'aperçu.

Filaire ne récrit plus cette page : ce que vous changez ensuite au dessin ne s'y voit pas. Le dessin reste dans le modèle, et « Dessinée ici », dans la fiche, y revient — sans rien reprendre de ce que vous avez écrit dans la page ; la reprendre une seconde fois remplace `index.html`, après vous l'avoir dit. Les variables locales et globales que le dessin montrait sont inscrites dans `vars`, puisqu'une page écrite à la main ne lie que celles-là. `perso.css` et `perso.js` sont chargés comme pour une vue dessinée, une fois les éléments en place. Le script d'un bloc de HTML n'est pas repris — il ne s'exécutait pas dans la fenêtre —, et un élément posé hors de la fenêtre reste dans la page, caché (`hidden`). La zone `#filaire-zone` de la page prend la taille de la fenêtre et suit son réglage « Contenu de la fenêtre » ; une boîte posée hors de cette zone, ou dans une page qui n'en a pas, est habillée de même, là où vous l'avez mise. Pour une vue à plusieurs écrans, chaque boîte dit le sien (`data-ecran="mesures"`), chaque onglet de la barre et chaque bouton d'écran dit où il mène (`data-vers`), et l'en-tête de la page le rappelle : `filaire/js/vue.js` montre un écran à la fois, comme pour la vue dessinée. Ces deux attributs valent pour n'importe quelle balise de la page — de quoi ranger sur un écran ce que vous écrivez, ou faire d'un lien un bouton d'écran. La fiche de la vue garde la liste des écrans, leurs noms, leurs titres, leur ordre ; y renommer un écran ne récrit pas la page. Un panneau, des onglets y sont une boîte qui dit ce qu'elle est (`"kind": "panel"` ; `"kind": "tabs"`, avec ses `pages`), et les boîtes de ce qu'ils contiennent sont écrites dans la leur, à leur place comptée du coin de son intérieur ; dans des onglets, chacune dit le sien (`data-onglet="releves"`). `filaire/js/vue.js` dessine le panneau ou les onglets autour d'elles, et ce que vous écrivez d'autre dans la boîte d'un conteneur y reste, sur l'onglet que dit son `data-onglet`. Une barre de menus y est aussi une boîte qui dit ce qu'elle est (`"kind": "menu"`, avec ses `menus`, son `dock` et `var`, le nom de sa variable) : `filaire/js/vue.js` la dessine et déroule ses menus, là où son `style` la pose ; l'en-tête de la page le rappelle. Un tableur, un arbre sont des boîtes comme les autres : leurs réglages y sont écrits, colonnes et branches comprises, et la variable qui donne les branches (`more`) y est par son nom.

![La fenêtre du programme de l'exemple DemoVueWeb, pendant qu'il tourne. En haut, « Banc de mesure » et l'opérateur, « Zoé ». À gauche, les commandes : la glissière de la consigne, à 6,50 V ; le champ de la tolérance, 0,10 ; les boutons « Relever » et « Arrêter ». À droite, les mesures : la tension en grands chiffres, 6,529 V ; le voyant vert, « dans la tolérance » ; la courbe de la tension au fil des mesures, qui monte d'une marche, de 5 à 6,5 V, là où la consigne a été réglée, et la consigne en pointillé ; trois relevés. En bas, l'écart à la consigne, +0,029 V, et « 82 mesures ».](docs/vue-web.png)

**`filaire.js`.** Le programme fournit ce script. Une page écrite à la main le charge avant les siens ; une vue dessinée l'a déjà, et `perso.js` y trouve `filaire` de la même façon. Il n'est pas dans le dossier de la vue, et n'a pas à y être.

```html
<script src="filaire.js"></script>
<script>
  filaire.ecouter('tension', (v) => { afficheur.textContent = v.toFixed(2); });
  glissiere.oninput = () => filaire.ecrire('consigne', Number(glissiere.value));
  bouton.onclick = () => filaire.appuyer('relever');
</script>
```

| | |
| --- | --- |
| `filaire.ecouter(nom, f)` | Appelle `f(valeur)` à chaque changement de la variable, et d'abord avec sa valeur du moment. Rend une fonction qui arrête l'écoute |
| `filaire.lire(nom)` | La dernière valeur connue |
| `filaire.ecrire(nom, valeur)` | Règle une commande. Rend une promesse, rompue avec la raison si le programme refuse la valeur — un texte pour un nombre, un entier hors des bornes de son type : la commande garde alors la valeur qu'elle avait. Des réglages faits coup sur coup, sans attendre, lui arrivent dans l'ordre |
| `filaire.appuyer(nom)` | Un bouton : la commande booléenne passe à vrai, et revient à faux dès que le diagramme l'a lue. `filaire.tenir(nom)` et `filaire.relacher(nom)` : vraie tant qu'on la tient. Pas sur une variable globale, que plusieurs VI lisent : la promesse est rompue, et la page écrit `filaire.ecrire(nom, true)`, puis `false` |
| `filaire.suivre(nom, f)` | Appelle `f(valeur, instant, rang)` pour chaque écriture d'un nombre, sans en perdre, là où `ecouter` ne donne que la dernière : de quoi tracer une courbe. L'instant est en secondes, depuis le départ du diagramme |
| `filaire.pret`, `filaire.fini` | Deux promesses : le programme a donné ses premières valeurs ; le diagramme a fini (`{ code, erreur }`) |
| `filaire.variables` | Les variables liées : leur nom, leur rôle (`commande`, `indicateur`), leur type ; `globale: true` pour une variable globale du projet |
| `filaire.afficher(nom)`, `filaire.ecran`, `filaire.ecrans` | Pour une vue à plusieurs écrans, dessinée ou reprise à la main : montrer un écran, comme un clic sur son onglet — refusé pour un nom que la vue n'a pas, ou quand c'est le diagramme qui choisit l'écran — ; le nom de l'écran montré ; la liste des écrans (`[{ nom, titre }]`). L'événement `filaire-ecran`, sur `document`, dit chaque changement (`event.detail.ecran`) |

Une variable se nomme par son nom, tel qu'il est écrit dans l'éditeur, accents compris. Les valeurs sont celles de JavaScript : un nombre, un booléen, un texte, un tableau ; un objet pour un cluster, un champ par nom ; le nom de sa valeur pour une énumération ; `{ re, im }` pour un complexe ; un `BigInt` pour un entier de 64 bits qui ne tient pas dans un nombre.

La page n'a rien d'autre à faire. `filaire.js` dit au programme qu'elle est là et quand elle s'en va, met la fenêtre à sa taille et à son titre, et montre ce que le diagramme demande : les boîtes de dialogue (« Message », « Question », « Saisir une valeur »), les demandes de la console, l'erreur que rien n'attrape. Ce que dit « Le programme et sa fenêtre », plus haut, vaut pour une vue : le diagramme part quand la page s'est présentée ; fermer la fenêtre arrête le programme, ou met sa commande d'arrêt à vrai ; à la fin du diagramme la fenêtre reste, ou se ferme. Une vue peut avoir plusieurs pages, reliées par des liens ordinaires : chacune charge `filaire.js`. Si la vue demande un thème (« Thème », dans sa fiche), `filaire.js` pose `data-theme="dark"` sur la balise `<html>` de la page quand elle doit être sombre — sa feuille de style le lit, `:root[data-theme="dark"] { … }` —, prévient ses scripts par l'événement `filaire-theme`, sur `document`, et ses boîtes de dialogue sont sombres ; la page elle-même reste telle que vous l'avez écrite.

**En ligne de commande.** `filaire build <projet>` compile le programme avec sa vue ; `--sans-ihm` compile le programme de console, sans elle. `--face <VI>` reste le VI seul, avec sa face-avant.

**Les exemples.** `DemoVueDessinee` est un banc de mesure dessiné dans l'éditeur : son programme demande le nom de l'opérateur, règle une consigne et une tolérance, montre la tension et un voyant, trace la courbe, garde les relevés et s'arrête par un bouton ; sa feuille de style et son script (`perso.css`, `perso.js`) soulignent le titre et passent la tension en rouge hors de la tolérance. `DemoVueWeb` est le même banc, sa page écrite à la main, la courbe tracée dans un canevas. `DemoGlobalesIHM` est un banc dont la vue ne lie que des variables globales : son VI principal n'a pas une variable. `DemoVueEcrans` est le banc sur trois écrans — « Réglages », « Mesures », « Relevés » — : sa barre d'écrans, ses boutons d'écran, et l'entrée « écran », par laquelle le diagramme sait l'écran montré ; il ne mesure que sur « Mesures ». `DemoTableauDeBord` est un tableau de bord : un cadran, de grands afficheurs, une barre à seuil, un réservoir, un bouton rotatif, dans une fenêtre sombre (« Cadrans, barres, interrupteurs », plus haut). `DemoVueBureau` est le banc dans une fenêtre de bureau : le dessin de `DemoVueDessinee`, sans feuille de style ni script, avec un interrupteur qui rend la mesure plus bruyante, une barre qui montre l'écart, et l'icône de sa fenêtre. `DemoVueOnglets` est le banc rangé dans un panneau et des onglets : « Réglages », le panneau, reste sous les yeux ; « Mesures » et « Relevés », les onglets, se partagent le reste de la fenêtre, et l'entrée « onglet » dit au diagramme celui qu'on regarde. `DemoVueMenus` est un compteur que pilotent deux barres de menus — celle du haut, et celle de gauche, debout — par une même variable de texte, « choix », que le diagramme lit, puis vide.

**Ce qui n'y est pas encore.** Plusieurs jeux de couleurs pour une vue, ou un éditeur de thème — elle a un thème clair et un thème sombre, que sa feuille de style ajuste ; un aperçu qui jouerait aussi le diagramme et ses boîtes de dialogue — il joue la page, devant un programme simulé ; le retour d'une page reprise à la main vers le dessin, avec ce qu'on y a écrit ; créer une entrée ou une sortie du VI, ou une variable globale, depuis la palette — elle crée une variable locale ; un programme lancé que l'on verrait changer sans le recompiler ; plusieurs fenêtres à la fois, ou plusieurs vues dans un projet — une vue a plusieurs écrans, dans une seule fenêtre — ; un élément sur quelques écrans seulement — il est sur un écran, ou sur tous ; une transition d'un écran à l'autre, sinon celle que votre feuille de style se donne ; un panneau que celui qui se sert du programme déplace ou replie, ou qui s'ouvre dans sa propre fenêtre — il est une zone fixe, comme vous l'avez choisi le 29 décembre — ; un conteneur dont le contenu défile ; un élément sur plusieurs onglets ; un onglet grisé ou caché à lui seul ; des sous-menus ; un article de menu qui agit comme un bouton, avec sa propre variable — il écrit son nom dans celle de sa barre, comme vous l'avez choisi le 29 décembre — ; une case cochée, une icône, un raccourci ou une lettre soulignée dans un menu ; un article que le diagramme grise ou renomme pendant l'exécution ; une barre de menus qui pousse les autres éléments au lieu de les couvrir ; une barre de menus sur la face-avant d'un VI, qui suit ; une vue pour un VI exécuté seul. Pour la fenêtre de bureau : MSVC ; l'icône dans le fichier de l'exécutable ; une fenêtre sans barre de titre, sa place à l'écran, ses tailles limites ; le menu d'un graphe (copier ses valeurs, exporter son image) ; ce que `perso.css` et `perso.js` font dans une page.

### Régler un élément depuis le diagramme : le nœud « Propriétés »

*Fait après la 0.62, pas encore dans une version numérotée. Vérifié sous Linux, l'éditeur et les fenêtres joués dans Chromium, et sous Wine avec MinGW-w64 pour le programme de l'exemple. Vous avez essayé le nœud sous Windows le 29 décembre, avec g++ 16.1.0, avant qu'il ne prenne l'aspect décrit ici ; cet aspect, les ID et la croix de chaque ligne n'y ont pas encore été essayés. Jamais avec MSVC.*

Votre message du 28 décembre : « Il faudrait également pouvoir Récupérer / mettre à jour les paramètres des différents elements de l'IHM avec l'équivalent d'un noeud de propriétés / invoke nodes. » Voici le nœud de propriétés ; le nœud de méthodes (« invoke node ») est fait depuis (« Faire agir un élément depuis le diagramme : le nœud « Méthode » »). **L'ordre de ces deux lots n'est pas le vôtre** : une carte vous le demandait le 29 décembre, elle a été retirée trente secondes plus tard pour ne pas vous attendre, et le nœud « Propriétés » est passé d'abord. Les VI de rappel sont faits depuis (« Appeler un VI à chaque geste : les VI de rappel »).

Votre message du 29 décembre, une fois le nœud essayé : « Il faudrait mettre en place un ID par element (obligatoire mais un ID par défaut, par exemple Texte1). » Un texte était alors désigné par ce qu'il affiche. Chaque texte, chaque cadre, chaque panneau d'une face-avant a maintenant son ID, et le nœud ne porte plus que celui de sa cible, sous un onglet de couleur : l'aspect A des trois que montrait la carte, que vous avez choisi. Une croix, à côté de chaque ligne, retire celle-là.

Jusque-là, les réglages d'un élément — les bornes d'un cadran, son unité, sa couleur, le texte d'un bouton, sa place sur la feuille — se fixaient dans sa fiche, une fois pour toutes. Le nœud **« Propriétés »** les lit et les écrit depuis le diagramme, pendant que le programme tourne : un voltmètre change de calibre, un seuil déplace un repère, un cadran rougit, un texte dit où l'on en est. C'est le nœud de propriétés d'une commande de LabVIEW.

![L'exemple DemoProprietes dans l'éditeur. Dans une boucle While, trois nœuds « Propriétés », réduits chacun à un onglet, à l'ID de ce qu'ils visent et à leurs lignes. Deux visent la variable « tension » : leur trait et leur onglet, qui montre des curseurs, ont l'orange d'un flottant. Le premier, choisi, a trois lignes dont les broches sont à gauche — « Maximum », « Repère », « Couleur » : il les écrit ; l'autre, à sa droite, lit « Maximum », sa broche à droite, câblée sur « pleine échelle lue ». Le troisième, gris, un T dans son onglet, vise le texte « etat » de la face-avant et en écrit « Texte ». La fiche du nœud choisi : « Vise », « Variable » ; « ID », « tension » ; une rangée par ligne, le réglage, son sens, « Écriture », et une croix ; « Nombre de réglages », 3.](docs/proprietes-ihm.png)

| | |
| --- | --- |
| Une cible | Ce que le nœud vise, par son ID. **Une variable** de ce VI, ou **une variable globale** du projet : il règle alors tous les éléments qui la montrent, sur la face-avant comme sur la vue web. **Un élément de la vue** web. **Un décor** de la face-avant de ce VI : un texte, un cadre, un panneau, des onglets, une barre de menus. Ou **un élément reçu sur un fil**, que le diagramme désigne en marche (« Un nœud pour plusieurs éléments ») |
| Un ID | En tête de la fiche de chaque élément. Un décor en reçoit un d'office — « Texte1 », « Cadre1 », « Panneau1 », le premier numéro libre —, que l'on change ; un élément lié à une variable a, sur une face-avant, le nom de cette variable |
| Une ligne par réglage | Chaque ligne lit ou écrit un réglage : la broche d'une lecture est à droite, celle d'une écriture à gauche. Un même nœud peut lire et écrire le même réglage, sur deux lignes |
| Les réglages | Ceux de la fiche de l'élément, d'après sa forme : un cadran a ses bornes, son unité, ses graduations et son repère, un bouton son texte, un graphe ses échelles. Son apparence en est : ses lettres, son fond, sa bordure. Puis ceux de tout élément : « Gauche », « Haut », « Largeur », « Hauteur », « Grisé », « Invisible », et ce qui se lit seulement — son rang de tabulation, ce qui le contient. Une variable montrée sous plusieurs formes offre les réglages de toutes |
| Un réglage écrit | tient jusqu'à la fin du programme. La fiche de l'élément, elle, ne change pas : le programme repart d'elle à chaque lancement |

- **Poser le nœud** : « Propriétés d'un élément », famille « IHM » du menu de pose. Il vise d'abord la première variable du VI que l'IHM montre — à défaut une variable globale montrée, un élément de la vue web, une variable, un décor —, et lit son premier réglage.
- **Reconnaître le nœud** : son en-tête porte l'ID de sa cible, et rien d'autre. L'onglet, à gauche, dit le reste. Sa couleur, qui est aussi celle du trait, est celle du type de la variable ; gris, le nœud vise un décor. Son pictogramme : des curseurs pour une variable, un globe pour une variable globale, une fenêtre pour un élément de la vue web qui montre une variable ; pour un décor, ce qu'il est — un T pour un texte, un cadre, un panneau, des onglets, une barre de menus, une image. La souris dessus, une bulle le dit : « Propriétés de « tension » ». Sans cible, ou quand elle n'existe plus, son trait est rouge, en tirets.
- **Viser** : clic droit sur le nœud, « Viser », puis la sorte de cible — « Variable », « Variable globale », « Élément de la vue », « Décor » — et la cible ; celle du moment est cochée. Un décor y est nommé par son ID, suivi de ce qu'il affiche : « Texte1 : Dans la plage ». Une variable que l'IHM ne montre pas y est dite « (pas sur l'IHM) ». Les lignes dont la nouvelle cible a aussi le réglage restent, avec leurs fils ; les autres partent, et un message dit combien de fils n'ont pas pu suivre.
- **Changer l'ID d'un élément** : le champ « ID », en tête de sa fiche. Les nœuds qui le visent suivent. Un ID de décor commence par une lettre, puis des lettres sans accent, des chiffres, « - » et « _ » ; deux décors d'une même face-avant n'ont pas le même. Sur l'élément d'une variable, ce champ renomme la variable ; celui d'une variable globale est grisé, elle se renomme sur sa page. Pour un élément de la vue web, les nœuds qui le visent peuvent être dans d'autres VI : ceux qui étaient fermés s'ouvrent, leurs nœuds déjà changés, et un message les nomme ; « Tout enregistrer », au menu « Fichier », les écrit avec la vue. Annuler le changement, ou fermer la vue sans l'enregistrer, rend l'ancien ID aux nœuds.
- **Les lignes** : clic droit sur une ligne, ou sur sa broche, « Choisir le réglage », parmi ceux de la cible, « Changer en écriture » ou « Changer en lecture », et « Retirer cette ligne », qui part avec ses fils. La poignée sous le nœud, ou « Ajouter un réglage », donne une ligne de plus ; « Retirer le dernier réglage » ôte la dernière.
- **Dans les propriétés du nœud**, les mêmes choix : ce qu'il vise, l'ID de sa cible, puis une rangée par ligne — le réglage, son sens, « Lecture » ou « Écriture », et une croix qui retire cette ligne-là —, et le nombre de réglages. Un nœud garde une ligne au moins : quand il n'en a qu'une, sa croix est grisée.
- **Le type d'une broche** suit le réglage : un entier (la place, la taille, les décimales, les divisions), un nombre (les bornes, le pas, le repère), un booléen (« Libellé caché », « Valeur en chiffres », « Graduations »), un texte (le libellé, l'unité, le texte d'un bouton ou d'un décor). Un choix et une couleur sont des textes, ceux que le fichier du VI enregistre : `v` pour une barre debout, `points` pour le tracé d'un graphe, `red` ou `#c00000` pour une couleur.
- **Une constante câblée sur un choix ou une couleur** propose les valeurs que le réglage admet : « Créer une constante », sur la broche, ouvre leur liste. Le 11 décembre, vous demandiez de prévoir pour les nœuds de propriétés pilotés par une entrée ce mécanisme, fait alors pour les cas d'une condition.
- **Ce qu'on écrit est ramené à ce que le réglage admet** : un entier dans ses bornes, un nombre fini ; un choix ou une couleur qui n'existe pas retire le réglage.
- **Un réglage absent** — un cadran sans repère, un élément sans unité — se lit −1 pour un entier, « pas un nombre » (NaN) pour un nombre, un texte vide pour un texte. L'écrire ainsi le retire : l'élément prend alors son réglage d'office, pas celui de sa fiche.
- **Une lecture** rend le réglage de la fiche tant que le diagramme n'a rien écrit, puis ce qu'il a écrit. Elle ne lit pas la fenêtre : ce que l'utilisateur y fait ne change aucun réglage.
- **L'ordre** : dans un nœud, les lignes s'exécutent de haut en bas ; sans fil entre eux, deux nœuds s'exécutent de gauche à droite. Le nœud n'a pas de broche d'ordre. Écrire deux fois la même valeur ne coûte rien : la seconde écriture ne part pas.
- **Là où le nœud agit** : là où l'IHM du programme montre sa cible. Une variable ou un décor du VI : sur la face-avant du VI dont part le programme — le VI principal, ou celui qu'on exécute seul — et, pour une variable du VI principal, sur la vue web qui la montre. Une variable globale, un élément de la vue web : depuis n'importe quel VI.
- **Ailleurs** — un programme sans IHM, une bibliothèque, un sous-VI, dont la face-avant ne se voit pas — écrire est sans effet, lire rend le réglage absent, et la vérification le signale.
- **Depuis la face-avant** (« Exécuter ce VI »), les réglages écrits se voient sur la face-avant. « Modifier » y montre de nouveau ceux de la fiche, que l'on dispose ; l'exécution suivante repart d'eux.
- **Griser et cacher** : « Grisé » et « Invisible » s'écrivent d'un booléen ; un élément que rien n'autorise encore reste sous les yeux, pâli, et revient quand le diagramme le veut. Ceux d'un panneau, d'onglets portent sur tout ce qu'ils contiennent. Un élément que le diagramme grise ou cache pendant qu'on s'en sert finit le geste comme s'il perdait le clavier : une saisie en cours est validée, un bouton tenu est relâché. Rendu, il se règle de nouveau, sans reprendre le clavier de lui-même.
- **Un panneau, des onglets** se règlent autour de ce qu'ils contiennent, qui n'en sait rien : leur titre, le côté de leur barre, leur place, leur apparence. L'onglet montré n'est pas un de ces réglages : c'est la variable des onglets qui le dit, et qui le change (« Un panneau, des onglets »).
- **Ce qui se lit sans s'écrire** : le rang de tabulation, la profondeur d'un graphe déroulant, le panneau ou l'onglet où est l'élément, le bord d'une barre de menus. Ils sont fixés quand la fenêtre se dessine.
- **Pendant un geste**, l'élément dont un réglage change est redessiné : un bouton tenu est relâché, une saisie en cours est validée, et le clavier reste sur l'élément. Un élément que le diagramme pousse hors de la zone que montre la fenêtre du programme en disparaît ; ramené dans la zone, il y revient, à son rang.
- **Une variable visée sert au VI** comme par un accès : elle y reste tant qu'un nœud la vise, même sans bloc qui la lise, et sa fiche compte le nœud parmi ses accès — un clic le montre. Un nœud qui vise une variable ou un décor de ce VI ne devient pas un sous-VI, où il ne réglerait plus cet élément ; une variable globale, un élément de la vue web, un élément reçu sur un fil se visent de partout.
- **Une variable globale visée sert au projet** : sur la page « Variables globales », sa colonne « Utilisation » dit « visée dans » tel VI, et un clic ouvre ce VI sur le nœud ; elle ne se supprime pas tant qu'un nœud la vise.
- **Ce que la vérification dit.** Une erreur : un nœud sans cible, ou dont la cible n'existe plus — la variable, le décor ou l'élément de la vue, supprimé ; ce que l'on ajoute ensuite n'en prend pas la place, sauf sous le même ID — ; un nœud sans ligne ; un réglage lu deux fois, ou écrit deux fois, par le même nœud ; l'écriture d'un réglage qui ne fait que se lire ; un réglage que les éléments d'une IHM n'ont pas, ou qui ne se lit pas depuis un diagramme (les zones de couleur, « Tracer aussi ») ; une écriture dont l'entrée n'est pas câblée. Un avertissement : une cible qu'aucune IHM du programme ne montre — le nœud ne change rien, et ses lectures rendent le réglage absent — ; un réglage que la cible n'a pas, comme le repère d'un bouton.
- **La différence avec LabVIEW** : pas de propriété « Valeur » — la valeur se lit et s'écrit par la variable, comme partout dans Filaire — ; pas de référence de contrôle non plus : le nœud nomme sa cible, ou reçoit son ID, un texte, sur un fil (« Un nœud pour plusieurs éléments »). Les propriétés sont les réglages de la fiche, ni plus ni moins.

**Dans le programme.** Chaque ligne est un appel : le réglage a un identifiant — la variable ou l'élément, un point, la clé du réglage —, un nom pour les messages, et sa valeur de départ, celle de la fiche. Une écriture passe d'abord par ce que le réglage admet :

```cpp
// Propriétés de « tension » [P1]
flrt::property<double>("v4.max", "Maximum de « tension »", 10.0).set(flrt::property_number(select_max));
flrt::property<double>("v4.mark", "Repère de « tension »", std::numeric_limits<double>::quiet_NaN()).set(flrt::property_number(div_sv));
flrt::property<std::string>("v4.color", "Couleur de « tension »", "green").set(flrt::property_color(select_coul, {"green", "red", "amber", "blue"}));
// Propriétés du décor « etat » [P2]
flrt::property<std::string>("#d3.text", "Texte du décor « etat »", "Dans la plage").set(select_txt);
// Propriétés de « tension » [P3]
const double max_P3 = flrt::property<double>("v4.max", "Maximum de « tension »", 10.0).get();
```

C'est le code de l'exemple. Le cadran n'a pas de repère dans sa fiche : la valeur de départ de ce réglage est « pas un nombre », le réglage absent.

Un réglage écrit est un emplacement de plus dans l'état que la fenêtre lit, à côté des valeurs des variables : il part quand le diagramme l'a écrit, pas avant, et la page redessine le seul élément visé, par le chemin de sa naissance. Un programme dont aucun diagramme n'a ce nœud garde son code, à l'octet près. Là où l'IHM du programme ne montre pas la cible, la ligne n'appelle rien : l'écriture évalue son entrée et l'oublie, la lecture rend le réglage absent.

**L'exemple, `DemoProprietes`.** Un voltmètre à deux calibres. La face-avant de son VI principal est l'IHM du programme : l'interrupteur « calibre 100 V » fait passer le cadran de 10 V à 100 V de pleine échelle ; la glissière « seuil (%) » déplace son repère ; l'aiguille suit une tension qui monte et descend, et le cadran rougit quand elle passe le seuil, pendant qu'un texte de la face-avant dit « Dans la plage » ou « Au-dessus du seuil ». Un second nœud relit la pleine échelle et l'affiche. « Quitter », ou la fenêtre fermée, finit la boucle.

**Le format 47.** Un VI qui a un nœud « Propriétés » s'écrit au format 47 : un nœud `"ihmprop"`, qui dit sa cible sous une clé parmi quatre — `"var"`, `"global"`, `"element"`, `"decor"` — et ses lignes sous `"items"` : `"max"` se lit, `"=max"` s'écrit. Les autres VI gardent leur format. Dans la table des éléments (`resources/ihm.elements.json`), une clé marquée `"live": false` se lit depuis le diagramme sans s'écrire. Une version antérieure dit le fichier trop récent, plutôt que de l'ouvrir sans son nœud.

**Limites.** Une page web écrite à la main ne reçoit aucun réglage : seules la face-avant et la vue dessinée redessinent leurs éléments. L'aperçu d'une vue sans compiler ne joue pas le diagramme, donc pas ses nœuds. Les zones de couleur d'un cadran, « Tracer aussi » d'un graphe, les onglets et les menus d'une barre, qui sont des listes, ne se règlent pas d'ici. Exécuté « en continu » depuis sa face-avant, un VI repart des réglages de la fiche à chaque exécution. Dans une fenêtre de bureau, les réglages écrits se voient de même ; une saisie en cours dans l'élément réglé s'y poursuit, là où la page la valide d'abord. L'état et l'apparence d'un élément, un panneau, des onglets, une barre de menus s'y règlent aussi ; ce que le diagramme grise ou cache pendant un geste le finit comme s'il perdait le clavier.

### Faire agir un élément depuis le diagramme : le nœud « Méthode »

*Fait après la 0.62, pas encore dans une version numérotée. Vérifié sous Linux, l'éditeur et les fenêtres joués dans Chromium, la fenêtre de bureau à l'écran, et sous Wine avec MinGW-w64 pour les programmes ; jamais dans Edge, ni sous un vrai Windows, ni avec MSVC.*

C'est l'autre moitié de votre demande du 28 décembre : « l'équivalent d'un noeud de propriétés / invoke nodes ». « Propriétés » règle ce qu'un élément est ; le nœud **« Méthode »** lui fait faire quelque chose, une fois, quand le diagramme y passe : prendre le clavier, reprendre sa valeur initiale, effacer ses courbes, montrer une ligne. C'est l'Invoke Node d'une commande de LabVIEW ; dans LabWindows/CVI, `SetActiveCtrl`, `DefaultCtrl`, `DefaultPanel` ou `ClearStripChart`.

![L'exemple DemoMethodes dans l'éditeur. Dans une boucle While, la structure d'événements montre son cadre « remarque ». La remarque s'ajoute au carnet, par un bloc « Concaténer », puis trois nœuds « Méthode » se suivent de gauche à droite. Chacun porte, sous son onglet de couleur, l'ID de ce qu'il vise et, derrière une flèche, ce qu'il fait : « remarque », « Remettre à la valeur initiale » ; « carnet », « Montrer une ligne », avec une broche « ligne » que rien ne câble ; « remarque », « Donner le clavier ». Le nœud « carnet » est choisi ; sa fiche, à droite : « Vise », « Variable » ; « ID », « carnet » ; « Fait », « Montrer une ligne » ; l'entrée « ligne », −1.](docs/methodes-ihm.png)

| Méthode | Ce qu'elle fait | De quoi |
| --- | --- | --- |
| **Donner le clavier** | L'élément reçoit le clavier, comme en y arrivant par la touche Tab : tout le texte d'un champ est choisi, et la frappe le remplace. Un panneau, des onglets le donnent au premier de leurs éléments qui le prend | Ce qui prend le clavier : une commande qui se règle, une liste, un tableur, un arbre, un graphe, un panneau, des onglets, une barre de menus |
| **Remettre à la valeur initiale** | La variable de l'élément reprend la valeur de sa fiche. D'un panneau, d'onglets : toutes les commandes qui s'y trouvent, à toute profondeur ; de la fenêtre : toutes celles qu'elle montre. L'onglet et l'écran montrés restent les mêmes | Ce qui montre une variable ; un panneau, des onglets ; la fenêtre |
| **Effacer le graphe** | Les courbes d'un graphe déroulant s'effacent et repartent de zéro, leurs numéros et leur temps aussi ; de même pour ce que « Tracer aussi » y ajoute | Un graphe déroulant |
| **Montrer une ligne** | L'élément défile jusqu'à la ligne demandée, qui vient en haut. « ligne » compte à partir de 0 ; −1, sa valeur sans fil, ou un nombre trop grand, montre la dernière : la fin d'un journal qui s'allonge. Sur un autre onglet, un autre écran, il la montre quand on y vient | Un texte à plusieurs lignes, une liste, un tableur |
| **Mettre au premier plan** | La fenêtre du programme passe devant les autres, même réduite, et prend le clavier si Windows le permet | La fenêtre |
| **Fermer la fenêtre** | Comme l'utilisateur par la croix, même là où elle est absente ou inactive : la commande d'arrêt passe à vrai, une structure d'événements reçoit « fenêtre fermée », « Exécuter l'IHM » finit. Sans rien de tout cela, le programme s'arrête aussitôt | La fenêtre |

- **Poser le nœud** : « Méthode d'un élément », famille « IHM » du menu de pose. Il vise d'abord la première variable du VI que l'IHM montre, comme « Propriétés », et prend la première de ses méthodes.
- **Reconnaître le nœud** : son en-tête est celui de « Propriétés » — l'ID de sa cible, un onglet à la couleur de son type, le même pictogramme —, et une seule ligne dessous, derrière une flèche : ce qu'il fait. La fenêtre a son signe, et le gris d'un décor.
- **Viser, et choisir ce qu'il fait** : clic droit sur le nœud, « Viser », puis la cible — la fenêtre en est une —, et « Faire », les méthodes de cette cible ; celle du moment est cochée. Sa fiche offre les mêmes choix. Une autre cible garde la méthode si elle l'a ; sinon le nœud prend celle qui n'est faite que pour elle — « Effacer le graphe », pour un graphe déroulant —, ou la première.
- **Ses entrées** sont celles de sa méthode : « Montrer une ligne » en a une. Il n'a ni sortie, ni broche d'ordre : sans fil entre eux, deux nœuds s'exécutent de gauche à droite.
- **Quand c'est fait** : le diagramme n'attend pas. L'ordre part avec le prochain état que lit la fenêtre, après les valeurs et les réglages écrits avant lui : montrer un élément caché, puis lui donner le clavier, se fait dans cet ordre. Il part une fois : une page rechargée ne le refait pas. La même méthode de la même cible, rappelée avant que la fenêtre l'ait lue, remplace la précédente ; donnée avant que la fenêtre soit là, elle l'attend.
- **Ce n'est pas un geste** : remettre une commande à sa valeur initiale, montrer une ligne n'annoncent aucun événement, et aucun VI de rappel n'est appelé. Le clavier donné, lui, s'annonce comme celui que l'utilisateur donne : « focus reçu », « focus perdu ».
- **Donner le clavier est sans effet** sur un élément grisé, invisible, ou qu'un autre onglet, un autre écran cache : le clavier reste où il est. Une boîte de dialogue ouverte le garde aussi : l'élément le reçoit quand elle est fermée.
- **Un champ qui a le clavier suit le programme.** Il montre la valeur que le diagramme y écrit, ou y remet ; si tout son texte était choisi, le nouveau l'est aussi. Ce qu'on est en train d'y taper reste, lui, jusqu'à ce qu'on le valide, qu'on y renonce par Échap ou qu'on quitte le champ. De même, une glissière ou un bouton rotatif ne bougent pas sous la main qui les tient ; lâchés, ils montrent la valeur du programme. C'est vrai de toute IHM, avec ou sans ce nœud : jusque-là, un champ gardait son ancien texte tant qu'il avait le clavier. L'exemple le montre : le champ se vide et attend la remarque suivante, sans qu'on touche la souris.
- **Mettre au premier plan, sous Windows** : la fenêtre se rouvre si elle était réduite, et passe devant les autres. Le clavier est à Windows, qui peut le laisser à la fenêtre où l'on travaille : le bouton du programme clignote alors dans la barre des tâches. La fenêtre reste ordinaire : une autre peut passer devant à son tour.
- **Fermer la fenêtre d'un navigateur** : la page s'en va. Si le navigateur ne la laisse pas se fermer — l'adresse du programme ouverte à la main dans un onglet —, elle le dit, et le programme finit cinq secondes plus tard.
- **Là où le nœud agit** : là où l'IHM du programme montre sa cible, comme « Propriétés ». La fenêtre, une variable globale, un élément de la vue web se visent de n'importe quel VI, d'un VI de rappel aussi. Ailleurs — un programme sans IHM, une bibliothèque, un sous-VI dont la face-avant ne se voit pas —, le nœud est sans effet, et la vérification le signale.
- **Depuis la face-avant** (« Exécuter ce VI »), les éléments obéissent de même. « Fermer la fenêtre » finit le VI ; « Mettre au premier plan » n'y fait rien, l'éditeur n'ayant pas de fenêtre pour lui. Le clavier ne quitte pas l'endroit de l'éditeur où vous écrivez, ni la feuille que vous disposez.
- **Ce que la vérification dit.** Une erreur : un nœud sans cible, ou dont la cible n'existe plus ; un nœud sans méthode ; la méthode d'un élément pour la fenêtre, ou l'inverse. Un avertissement : une cible qu'aucune IHM du programme ne montre ; une méthode que la cible n'a pas, comme « Effacer le graphe » d'un cadran ; « Montrer une ligne » d'un texte d'une seule ligne.
- **Un ID qui change** : les nœuds suivent, dans tous les VI du projet, comme ceux de « Propriétés ». Une variable, une variable globale visées servent au VI et au projet de la même façon.

**Dans le programme.** Chaque nœud est un appel. Ceux de l'exemple, à deux près :

```cpp
// Méthode « Remettre à la valeur initiale » de « remarque » [M2]
flrt::method_reset({"v1"});
// Méthode « Montrer une ligne » de « carnet » [M1]
flrt::method_scroll("v7", -1);
// Méthode « Donner le clavier » de « remarque » [M3]
flrt::method_focus("v1");
// Méthode « Effacer le graphe » de « mesure » [M4]
flrt::method_clear("v6", {"v6"});
// Méthode « Fermer la fenêtre » de la fenêtre [M6]
flrt::method_close();
```

Un programme dont aucun diagramme n'a ce nœud garde son code, à l'octet près. Là où l'IHM du programme ne montre pas la cible, l'appel est remplacé par un commentaire ; ce qui est câblé sur ses entrées est évalué quand même.

**L'exemple, `DemoMethodes`.** Un essai et son carnet. La face-avant de son VI principal est l'IHM du programme. À gauche, un graphe déroulant trace une mesure vingt fois par seconde, d'une amplitude que règle une glissière ; « Nouvel essai » efface le graphe et remet l'amplitude à sa valeur initiale. À droite, une remarque tapée, puis Entrée, s'ajoute au carnet, qui montre toujours sa dernière ligne ; le champ se vide et garde le clavier, prêt pour la suivante. « Revenir devant dans 3 s » laisse le temps de couvrir la fenêtre, ou de la réduire : elle revient. « Quitter » la ferme, comme sa croix : le même cadre, « fenêtre fermée », finit la boucle.

**Le format 52.** Un VI qui a un nœud « Méthode » s'écrit au format 52 : un nœud `"ihmcall"`, qui dit sa cible sous `"var"`, `"global"`, `"element"` ou `"decor"`, ou `"window": true` pour la fenêtre, et ce qu'il fait sous `"method"` — `"focus"`, `"reset"`, `"clear"`, `"scroll"`, `"front"`, `"close"`. Les autres VI gardent leur format. Dans la table des éléments (`resources/ihm.elements.json`), `"methods"` dit le nom de chaque méthode, à quoi elle s'adresse et ses entrées. Une version antérieure dit le fichier trop récent, plutôt que de l'ouvrir sans son nœud.

**Limites.** Une page web écrite à la main n'a pas d'élément que l'outil connaisse : le nœud n'y peut viser que la fenêtre, pour la mettre devant, la fermer, ou remettre à leur valeur initiale toutes les commandes liées. L'aperçu d'une vue sans compiler ne joue pas le diagramme. « Mettre au premier plan » demande Windows, ou une fenêtre de bureau : sous Linux, la fenêtre d'un navigateur reste où elle est ; et une page qui s'est ouverte dans le navigateur par défaut, faute d'Edge ou de Chrome, ne revient pas devant. « Effacer le graphe » est au graphe déroulant : un graphe, un graphe XY montrent un tableau, que le diagramme écrit vide pour les vider.

### Appeler un VI à chaque geste : les VI de rappel

*Fait après la 0.62, pas encore dans une version numérotée. Vérifié sous Linux, l'éditeur et les fenêtres joués dans Chromium, la fenêtre de bureau à l'écran, et sous Wine avec MinGW-w64 pour les programmes ; jamais dans Edge, ni sous un vrai Windows, ni avec MSVC.*

Votre message du 28 décembre : « Il serait bien également de pouvoir associer une fonction de callback (un VI) au déclenchement d'un action sur le controle et / ou récupérer les events dans une boucle event à la façon d'un labview (à étudier). » Vous avez choisi les deux, la structure d'abord (« Attendre ce que fait l'utilisateur : la structure d'événements », dans « Structures »). Voici les VI de rappel, sur la même file d'événements.

Un **VI de rappel** est un VI du projet que l'IHM appelle elle-même, à chaque fois que l'utilisateur règle une commande : un bouton, une glissière, un champ. C'est la fonction de rappel d'un contrôle de LabWindows/CVI. Il se donne dans la fiche de la commande ; sur le diagramme du VI principal, un seul bloc suffit, « Exécuter l'IHM », qui attend les gestes et appelle le VI de chacun. Pas de boucle, pas de fil entre la commande et ce qu'elle déclenche.

![L'exemple DemoRappels dans l'éditeur : la face-avant de « Main », en « Modifier ». Un cadre « Réglages » — le bouton rotatif « consigne », la glissière « charge », les boutons « Marche », choisi, « Arrêt » et « Quitter » — et un cadre « Sortie de l'alimentation » — deux cadrans, « tension » et « courant », un grand afficheur, « puissance », un voyant, « sortie », et un texte, « dernier geste ». À droite, la fiche de « marche » : sous « VI de rappel », le champ « Au changement », réglé sur « Commuter », et son bouton « Ouvrir » ; le champ « Au clic », sur « (aucun) » ; le bouton « Autres événements… ». Dans l'arborescence, « Commuter », « Quitter » et « Régler » sont rangés sous « Main ».](docs/rappels.png)

- **Donner un VI à une commande** : dans sa fiche — sur la face-avant en « Modifier », ou dans l'onglet « Vue web » —, sous « VI de rappel », le champ **« Au changement »**. Il liste les VI du projet que l'IHM peut appeler ; « (aucun) » retire celui de la commande. « Ouvrir » y mène, un clic droit sur l'élément aussi (« Ouvrir son VI de rappel »).
- **En créer un** : « Nouveau VI… », à la fin de la liste. Le VI naît avec les entrées que son événement remplit, chacune lue sur son diagramme, et il s'ouvre : il reste à écrire ce qu'il fait.
- **Au clic, à une touche…** : tout élément, un voyant, un texte, une image, un panneau compris, a de plus le champ **« Au clic »**. « Autres événements… » montre « Au double clic » et, pour ce qui prend le clavier, « À une touche », « Au focus reçu » et « Au focus perdu » ; un champ qui sert reste montré. Ce sont les gestes d'une structure d'événements, avec les mêmes règles (« Attendre ce que fait l'utilisateur ») : un clic sur ce que contient un panneau est aussi pour lui, et vient après la valeur qu'il a changée.
- **Un même VI sert plusieurs commandes** : il reçoit le nom de celle que l'utilisateur a réglée. Dans l'exemple, « Marche » et « Arrêt » ont le même.
- **Une barre de menus, des onglets** en ont un aussi, sur la face-avant comme dans une vue web, par leur variable (« Variable de l'article choisi », « Variable de l'onglet montré ») : le VI est appelé à chaque article choisi, le même deux fois de suite compris, et à chaque onglet montré par l'utilisateur ; sa `valeur` est le nom de l'article, ou de l'onglet — son rang, si la variable est un nombre. Sans variable, il ne serait jamais appelé, et la fiche le dit. Cette variable n'a pas à se voir, ni à être lue par le diagramme.
- **Un tableur, un arbre** en ont un comme toute commande : pour un tableur, `valeur` est le tableau entier, à chaque case validée, à chaque ligne ajoutée, retirée ou déplacée, et `valeur d'avant` celui d'avant ; pour un arbre, c'est le nom de la branche choisie. Leur fiche a deux champs de plus : **« À une case changée »** — pour une commande — et **« À une case choisie »** ; **« À une branche ouverte »** et **« À une branche refermée »**. Le VI est appelé une fois par case, avec sa ligne et sa colonne, une fois par branche, avec son nom (« Quelle case, quelle branche », dans « Structures »).

**Ce que le VI reçoit** se dit par le nom de ses entrées, sans égard aux majuscules. Aucune n'est obligatoire ; ses autres entrées ont leur valeur initiale, et ses sorties ne vont nulle part :

| Entrée du VI | Ce qu'elle reçoit |
| --- | --- |
| `source de l'événement`, ou `source` | Le nom de la commande : un texte |
| `valeur` | Ce que la commande vaut depuis le geste. Du type de la commande, ou d'un type où il se convertit |
| `valeur d'avant`, ou `avant` | Ce qu'elle valait juste avant. De même |
| `instant (ms)`, ou `instant` | L'instant du geste, en millisecondes, sur le compteur de « Compteur (ms) » : un nombre |
| `événement` | Ce qui est arrivé, en un mot : « changement », « clic », « double clic », « touche », « focus reçu », « focus perdu », « case changée », « case choisie », « branche ouverte », « branche refermée » |
| `x`, `y` | Pour un clic, un double clic : l'endroit, en pixels, depuis le coin haut gauche de l'élément : des nombres |
| `touche` | Pour une touche : « A », « ? », « Entrée », « Ctrl+S », comme un menu écrit ses raccourcis |
| `ligne`, `colonne` | Pour une case : ses rangs, à partir de 0, −1 pour une colonne ou une ligne choisies en entier : des nombres |
| `nom de la colonne`, `branche`, ou `nom` | Pour une case, le nom de sa colonne ; pour une branche, le sien : un texte |

Pour un geste, `source` est l'ID de l'élément, et `valeur` ce que vaut la variable qu'il montre, s'il en montre une ; `valeur d'avant` est la même. Ce qu'un événement n'apprend pas — l'endroit, pour une touche — laisse à l'entrée sa valeur initiale. Une entrée `valeur` ou `valeur d'avant` de type texte reçoit toute valeur, écrite comme par « Afficher » : un même VI peut ainsi noter les gestes faits sur des commandes de types différents.

**Trois blocs** font tourner l'ensemble, dans la famille « IHM » du menu de pose, sous « VI de rappel ». Ce sont ceux de LabWindows/CVI :

| Bloc | Ce qu'il fait | Dans CVI |
| --- | --- | --- |
| **Exécuter l'IHM** | Attend les gestes et appelle leurs VI, sans rien consommer entre deux. Il rend la main quand un « Quitter l'IHM » est exécuté — `code` est celui qu'on lui a donné — ou quand la fenêtre est fermée — `fenêtre fermée` est alors vraie | `RunUserInterface` |
| **Traiter les événements** | Appelle les VI des gestes faits depuis son dernier passage, sans attendre, puis rend la main : pour une boucle qui a autre chose à faire. `quitter` se câble sur l'arrêt de la boucle ; il est vrai après un « Quitter l'IHM », et quand la fenêtre est fermée | `ProcessSystemEvents` |
| **Quitter l'IHM** | Demande à « Exécuter l'IHM » de rendre la main, avec un code. Se pose dans le VI de rappel d'un bouton « Quitter », ou dans une autre tâche | `QuitUserInterface` |

- **L'un après l'autre, dans l'ordre des gestes.** Un VI de rappel s'exécute dans le fil du diagramme qui exécute l'IHM, jamais deux à la fois. Les gestes que l'utilisateur fait pendant ce temps attendent dans la file : aucun ne se perd, mais un VI qui dure retarde les suivants. La fenêtre, elle, répond toujours, et la commande réglée prend sa valeur aussitôt.
- **Seuls les gestes de l'utilisateur** appellent un VI : ni ce qu'un diagramme écrit, ni les valeurs de départ. Un réglage qui redonne la même valeur en est un tout de même : l'utilisateur a agi.
- **Montrer quelque chose depuis un VI de rappel** : il ne voit pas les variables du VI principal. Il écrit dans une variable globale que l'IHM montre (« Une variable globale sur une IHM »), ou règle un élément par un nœud « Propriétés » ; celui qui l'a appelé, en câblant sa `source` sur l'entrée « ID » du nœud (« Un nœud pour plusieurs éléments »). C'est pourquoi les indicateurs de l'exemple sont des variables globales.
- **Un bouton armé** reste enfoncé le temps de son VI de rappel, s'y lit vrai, et retombe quand ce VI a fini, sans que le diagramme l'ait lu.
- **« Quitter l'IHM » ne ferme pas la fenêtre** : le diagramme continue après « Exécuter l'IHM », et peut l'exécuter de nouveau. Quand il finit, la fenêtre fait ce que dit son réglage (« L'IHM du programme »). Demandé quand personne n'exécute l'IHM, il vaut pour le prochain qui l'exécutera.
- **Fermer la fenêtre** : le VI de rappel en cours finit, puis « Exécuter l'IHM » rend la main, `fenêtre fermée` à vrai. Le diagramme a dix secondes pour finir de lui-même, comme avec une commande d'arrêt.
- **Une erreur** que rien n'attrape dans un VI de rappel sort par « Exécuter l'IHM », ou par « Traiter les événements » : une gestion d'erreur autour du bloc l'attrape. Exécuter l'IHM dans un VI de rappel est une erreur aussi, la −21 : c'est elle qui l'appelle.
- **Sur toutes les IHM** : la face-avant du VI principal, une vue web dessinée, que sa fenêtre soit celle d'un navigateur ou une fenêtre de bureau. Une commande que plusieurs éléments d'une vue montrent appelle le VI de chacun, dans l'ordre des éléments, un VI nommé deux fois n'étant appelé qu'une.
- **Depuis la face-avant** (« Exécuter ce VI »), les commandes appellent leurs VI de la même façon, si le VI exécute l'IHM. **Sans fenêtre** — un programme de console, `--sans-ihm` —, « Exécuter l'IHM » rend la main aussitôt, `fenêtre fermée` à vrai.
- **Avec une structure d'événements** : la même commande peut avoir un VI de rappel et un cadre. Chacun reçoit son exemplaire de chaque geste, dans son fil.
- **Une commande qui a un VI de rappel sert au VI** comme par un accès : un bouton « Quitter » n'a rien à faire sur le diagramme. Sur la face-avant, si vous retirez son VI de rappel et que plus rien ne se sert d'elle, elle quitte le VI, et un message le dit (Ctrl+Z la reprend). Une commande de la vue web sert de même au VI principal : la lecture que « Créer une variable… » a posée sur son diagramme peut en être supprimée. Son VI de rappel retiré à son tour, et si plus rien ne se sert d'elle, elle quitte le VI principal dès que vous y changez quelque chose. Il en va de même de la variable d'une barre de menus ou d'onglets.
- **Dans l'arborescence**, un VI de rappel se range sous le VI dont l'IHM l'appelle, comme un sous-VI. Renommé, les commandes qui le nomment le suivent, dans les faces-avant et dans la vue web ; supprimé, l'onglet « Erreurs » dit lesquelles le nomment encore, et un clic y montre la commande, sur la face-avant ou dans la vue web.
- **Ce que la vérification dit.** Une erreur : un VI de rappel qui n'est plus dans le projet ; un VI que l'IHM ne peut pas appeler — celui d'où part le programme, un VI qui l'appelle, un VI qui exécute l'IHM, un membre de classe, un VI générique, surchargé ou à entrée répétable, un VI qui lit le lieu de son appel, un VI qui a pour entrée ou pour sortie une référence ou un objet — ; une entrée `valeur` qui ne peut pas recevoir celle de la commande. Un avertissement : aucun VI du programme n'exécute l'IHM, et rien ne serait donc appelé ; un VI de rappel donné à un indicateur, à une barre de menus ou à des onglets sans variable qui dise l'article ou l'onglet, ou à un élément d'une page écrite à la main ; celui d'une case, d'une branche, gardé par un élément qui n'est plus un tableur, un arbre ; « Traiter les événements » dans un VI de rappel, où il ne traite rien.
- **La différence avec LabWindows/CVI** : un VI par événement, et non une fonction qui les reçoit tous ; donnez le même à plusieurs champs, et lisez `événement`. « Au changement » tient lieu de `EVENT_VAL_CHANGED` et de `EVENT_COMMIT`, « Au clic » de `EVENT_LEFT_CLICK`, « Au double clic » de `EVENT_LEFT_DOUBLE_CLICK`, « À une touche » de `EVENT_KEYPRESS`, « Au focus reçu » et « Au focus perdu » de `EVENT_GOT_FOCUS` et `EVENT_LOST_FOCUS`. Dans un tableur, « À une case changée » tient lieu de `EVENT_COMMIT`, une fois par case, et « À une case choisie » de `EVENT_ACTIVE_CELL_CHANGE` ; dans un arbre, « À une branche ouverte » et « À une branche refermée » de `EVENT_EXPAND` et de `EVENT_COLLAPSE`. Le VI ne rend pas de valeur à l'IHM : il ne peut pas refuser le geste.

**Dans le programme.** Un fichier de plus, `fl_rappels.cpp` : une fonction par commande, qui appelle son VI avec ce que porte l'événement, et leur table, inscrite avant `main`. Dans l'exemple :

```cpp
// « consigne », une variable globale : valeur changée. VI de rappel : « Régler ».
void rappel_1(const flrt::EventTaken& evenement)
{
    const double valeur = flrt::event_value<double>(evenement.value());
    const double avant = flrt::event_value<double>(evenement.before());
    vi_Regler(evenement.source(), avant, valeur, evenement.time());
}

// « marche » : valeur changée. VI de rappel : « Commuter ».
void rappel_3(const flrt::EventTaken& evenement)
{
    vi_Commuter(evenement.source());
}

// La table des VI de rappel : une ligne par commande. Inscrite avant main, elle reçoit ce que fait l'utilisateur dès
// que la fenêtre est ouverte ; rien n'est appelé tant que le diagramme n'exécute pas l'IHM.
flrt::Callbacks rappels({
    {"g1", rappel_1},   // « consigne », une variable globale
    {"g2", rappel_2},   // « charge », une variable globale
    {"v1", rappel_3},   // « marche »
    {"v2", rappel_4},   // « arrêt »
    {"v3", rappel_5}    // « quitter »
}, true);   // et « fenêtre fermée », qui finit « Exécuter l'IHM »
```

et, dans le diagramme du VI principal, `code = flrt::run_ui(fenetre_fermee, …)`. Un programme dont aucune commande n'a de VI de rappel, et dont aucun VI n'a l'un de ces trois blocs, garde son code, à l'octet près.

**L'exemple, `DemoRappels`.** Une alimentation de laboratoire. La face-avant de son VI principal est l'IHM du programme : tourner « consigne » ou tirer « charge » appelle « Régler », qui recalcule la tension, le courant et la puissance, et écrit le geste en clair ; « Marche » et « Arrêt » appellent tous deux « Commuter », qui lit laquelle ; « Quitter » appelle « Quitter », qui rend la main avec le code 1. Le diagramme principal n'a que trois blocs utiles : le premier calcul, « Exécuter l'IHM », et la sortie coupée à la fin.

**Les formats.** L'élément enregistre son VI de rappel sous la clé `"on"` : `{"var": "v1", …, "on": "Commuter"}` ; ceux des gestes, sous `"onClick"`, `"onDouble"`, `"onKey"`, `"onFocus"` et `"onBlur"` ; ceux d'un tableur et d'un arbre, sous `"onCell"`, `"onPick"`, `"onOpen"` et `"onFold"`. Un VI dont une commande en a un s'écrit au format 50, et une vue web au format 7 ; avec un geste, au format 51, comme un VI dont une structure d'événements en attend un, et une vue web au format 9 ; avec celui d'une case ou d'une branche, aux formats 53 et 10 ; les autres gardent le leur. Une version antérieure dit le fichier trop récent, plutôt que de l'ouvrir sans ses VI de rappel.

**Limites.** Une page web écrite à la main n'appelle aucun VI, et l'aperçu d'une vue sans compiler non plus : il ne joue pas le diagramme. Une vue dessinée dont on reprend la page à la main n'appelle plus les siens, et la question le dit avant. La file garde 4 096 gestes : au-delà, le plus ancien s'efface.

### Un nœud pour plusieurs éléments : l'élément reçu sur un fil

*Fait après la 0.62, pas encore dans une version numérotée. Vérifié sous Linux, l'éditeur et les fenêtres joués dans Chromium, la fenêtre de bureau à l'écran, et sous Wine avec MinGW-w64 pour le programme de l'exemple ; jamais dans Edge, ni sous un vrai Windows, ni avec MSVC.*

Un nœud « Propriétés » ou « Méthode » nomme l'élément qu'il vise : huit voies à régler demandaient huit nœuds, et un sous-VI ne pouvait pas régler l'élément de celui qui l'appelle. Le nœud peut maintenant **recevoir son élément sur un fil**. Dans une boucle, il les règle tour à tour ; dans un sous-VI, dans un VI de rappel, il sert à tous ceux qu'on lui donne. C'est la référence de commande qu'un sous-VI de LabVIEW reçoit ; dans LabWindows/CVI, le numéro de contrôle que prend `SetCtrlAttribute`.

![La fenêtre du programme DemoVoies, « Banc à huit voies » : huit boutons rotatifs sur deux rangées, dans un cadre « Les voies ». Chacun a son nom, son échelle et, tout en haut, un trait rouge à sa tension nominale : « cœur » va de 0 à 2,4 V, « télécom » de 0 à 96 V. « cœur », « mémoire » et « relais », à leur tension nominale, sont verts ; « bus », à 7 V, et « moteur », à 48 V, sont rouges ; les trois autres, à zéro, ont gardé leur couleur d'origine. En bas, « dernier réglage » dit « bus : 7.00 V, hors tolérance » ; à côté, les boutons « Tout remettre à zéro » et « Quitter »](docs/voies.png)

| | |
| --- | --- |
| Le viser | Clic droit sur le nœud, « Viser », **« Un élément reçu sur un fil »** ; ou « Vise », dans sa fiche. Le nœud prend une entrée « ID » dans son en-tête, à gauche. Elle doit être câblée |
| Ce qu'elle prend | Un texte : **l'ID d'un élément**, celui de sa fiche — « Cadran1 », « Texte2 » —, ou **le nom d'une variable** que l'IHM montre, et tous les éléments de cette variable sont visés |
| D'où il vient | De `source`, dans un cadre d'une structure d'événements ou à l'entrée d'un VI de rappel : l'élément dont l'utilisateur vient de se servir. D'un texte composé dans une boucle : « Voie » et un numéro. D'une constante, d'un tableau de textes, de l'entrée d'un sous-VI |
| La sorte attendue | « Sorte », dans la fiche, facultative : la forme de l'élément qu'on attend. Le nœud en prend le nom, et n'offre que ce qu'un tel élément a. Sans elle, il offre les réglages et les méthodes de tout ce que montrent les IHM du projet |

![L'exemple DemoVoies dans l'éditeur, son sous-VI « Préparer une voie ». Trois entrées à gauche : « élément », « nom », « nominale ». La première est câblée dans l'en-tête d'un nœud « Propriétés », contre son onglet ; l'en-tête dit « Bouton rotatif ». Dessous, ses trois lignes : « Libellé » reçoit le nom, « Maximum » le double de la tension nominale, « Repère » cette tension. Le nœud est choisi ; sa fiche, à droite : « Vise », « Élément reçu sur un fil » ; « Sorte », « Bouton rotatif » ; les trois lignes, en écriture ; et, première des entrées, « ID », une chaîne](docs/element-recu.png)

- **Dans un sous-VI, dans un VI de rappel**, c'est le nœud qu'il faut : celui qui vise une variable ou un décor n'agit que dans le VI dont la fenêtre montre la face-avant. Pour tirer ce sous-VI d'un diagramme écrit pour un seul élément : visez « Un élément reçu sur un fil », câblez-y son ID, choisissez les blocs, puis « Créer un sous-VI ». L'ID en devient une entrée.
- **Reconnaître le nœud** : son en-tête dit « Élément reçu », ou la sorte attendue. Son onglet a la couleur d'un texte, et son pictogramme est un fil qui entre dans un élément.
- **Une constante câblée sur « ID »** propose les ID des IHM du projet, à l'entrée d'un sous-VI qui les attend aussi.
- **Un ID qui change** y est suivi : un élément de la vue web, dans les constantes de tous les VI, comme par les nœuds qui le visent ; un décor, une variable de la face-avant du VI principal, dans celles de ce VI. Un ID composé, un tableau de textes, eux, ne suivent pas : de « Voie1 » à « Canal1 », c'est à vous de changer le texte de la boucle.
- **Deux qui portent le même nom** : un élément de la vue web passe d'abord, puis un décor de la face-avant, puis une variable.
- **Un ID que rien ne porte** est une erreur, de code −22, qui dit l'ID reçu et le nœud. Une faute de frappe se voit donc au premier passage ; « Intercepter les erreurs » la reçoit.
- **Un texte vide ne vise rien**, sans erreur : c'est ce que vaut `source` quand le délai est écoulé, quand la fenêtre se ferme.
- **Un réglage, une méthode que l'élément n'a pas** : la ligne ne change rien, sa lecture rend le réglage absent. Une même boucle grise un bouton, un cadran et un texte, et ne donne un maximum qu'au cadran.
- **Là où le nœud agit** : sur ce que montre l'IHM du programme, une face-avant, une vue web, une fenêtre de bureau. Un élément du projet que ce programme ne montre pas est laissé, sans erreur, comme une variable qui n'a pas d'élément : celles d'une page écrite à la main, celle qui reçoit l'article d'un menu. Sans IHM, le nœud ne fait rien. La face-avant est celle du VI dont part le programme : le VI principal, ou celui que vous exécutez seul.
- **Ce que la vérification dit.** Une erreur : l'entrée « ID » sans fil. Un avertissement : une constante qui donne un ID que rien ne porte dans le projet ; un réglage ou une méthode que la sorte attendue n'a pas. Un ID composé, un ID pris dans un tableau ou lu dans un fichier ne se vérifient qu'en marche.
- **La différence avec LabVIEW** : l'ID est un texte, et non une référence typée. Il se compose, se compare, se range dans un tableau, et se lit sur le fil. La valeur de l'élément n'est pas un de ses réglages : elle passe par sa variable, ou arrive au VI de rappel par `valeur`.

**Dans le programme.** Le nœud cherche d'abord ce que désigne l'ID, puis chaque ligne passe par ce qu'il a trouvé. Dans l'exemple :

```cpp
    // Propriétés de l'élément reçu [n6]
    const flrt::Aimed& vise_n6 = flrt::aimed(element, "VI « Préparer une voie », bloc n6");
    flrt::aimed_set<std::string>(vise_n6, "label", "Libellé", nom);
    flrt::aimed_set<double>(vise_n6, "max", "Maximum", flrt::property_number(mul_n5));
    flrt::aimed_set<double>(vise_n6, "mark", "Repère", flrt::property_number(nominale));
```

Un fichier de plus, `fl_elements.cpp`, tient la table de ce que l'IHM montre : pour chaque nom, sa cible, et ceux de ses réglages et de ses méthodes dont ces nœuds se servent, avec ce que dit la fiche. Un programme dont aucun nœud ne reçoit son élément garde son code, à l'octet près.

**L'exemple, `DemoVoies`.** Un banc d'alimentation à huit voies, huit boutons rotatifs sur la face-avant de son VI principal, qui est l'IHM du programme. Une boucle les prépare : pour chacun, elle compose l'ID, « Voie1 », « Voie2 »…, et « Préparer une voie » donne au bouton son nom, son maximum et un repère à sa tension nominale. Les huit ont le même VI de rappel, « Surveiller », qui lit le nom et le repère de celui qu'on tourne, et le colore : vert à moins de 5 % de sa tension nominale, rouge ailleurs. « Tout remettre à zéro » les parcourt de nouveau, avec un nœud « Méthode ». Une neuvième voie demanderait un bouton de plus sur la face-avant, un nom et une tension dans les deux tableaux, et le compte de la boucle qui remet à zéro.

**Le format 54.** Un VI qui a un tel nœud s'écrit au format 54 : `"wired": true` à la place de la cible, et la sorte attendue sous `"kind"`. Les autres VI gardent leur format, et celui d'une vue web ne change pas. Une version antérieure dit le fichier trop récent, plutôt que de l'ouvrir sans la cible du nœud.

**Limites.** Le nœud ne lit ni n'écrit la valeur d'un élément reçu, et le diagramme n'a pas la liste des éléments de l'IHM : les ID viennent de vous, ou de `source`. Une page web écrite à la main n'a pas d'élément que l'outil connaisse : le nœud n'y règle rien.

### Valeurs initiales

Une commande part de la valeur initiale de son entrée, celle de la fiche de la variable. « Valeurs », dans la barre :

- « Prendre les valeurs actuelles comme valeurs initiales » écrit dans le VI ce que les commandes montrent : c'est une modification du VI, qui s'annule et s'enregistre ;
- « Revenir aux valeurs initiales » oublie ce qu'on a réglé.

La valeur d'un cluster ne s'enregistre pas ainsi : ses champs ont leur valeur initiale dans la page des types.

### Ce qui ne s'exécute pas seul

Le bouton « Exécuter ce VI » est alors grisé, et dit pourquoi :

- un membre de classe : il lui faut un objet ;
- un VI générique : son type T vient de chaque appel ;
- un VI qui reçoit ses valeurs sous une forme variadique du C++ (liste variable du C, modèle variadique). Une entrée répétable en tableau, elle, a sa commande.

Ces VI ont tout de même leur face-avant, que l'on dispose pour la suite. Un VI en erreur ne part pas : la console dit ce qu'il faut corriger.

### En ligne de commande

```
filaire build <projet> --face <VI>
filaire run   <projet> --face <VI> [-- arguments du programme]
filaire build <projet> --sans-ihm
```

Les deux premières compilent, et exécutent, le programme du VI seul : `build/bin/face_<VI>`. La troisième (0.61) compile le programme du projet sans son IHM, quoi que dise la face-avant du VI principal : un programme de console, pour un script ou un essai automatique ; `gen` et `run` la prennent aussi. Sans elle, `filaire run` d'un projet à IHM ouvre sa fenêtre, et attend qu'on la ferme.

Le programme du VI seul : Lancé ainsi, sans éditeur, il se conduit comme le programme d'un projet dont ce VI serait le principal : ses entrées sont des options (`--gain=2.5`), ses sorties s'écrivent à la fin. Il se compile à côté du programme du projet, dans le même dossier `build`, et chacun des deux reste à jour. Avec g++ et clang++, les sous-VI qu'ils partagent ne sont compilés qu'une fois ; MSVC, qui compile tout d'une commande, les recompile pour chacun.

### Dans le code C++

Le VI exécuté seul a sa variante, dans `face_<VI>.h` et `face_<VI>.cpp` : la même fonction, dans l'espace `flp`, dont les variables de la face-avant sont des commandes et des indicateurs.

```cpp
namespace flp {

void vi_Banc(flrt::Control<bool>& alimentation, flrt::Control<double>& consigne, /* … */
             flrt::Indicator<double>& tension, flrt::Indicator<int32_t>& tours)
{
    for (int32_t i_n1 = 0;; i_n1 = flrt::next_index(i_n1)) {
        // Lecture de la commande « consigne » [b6]
        const double consigne_b6 = consigne;      // sa valeur de cet instant, sous son verrou

        // …

        // Écriture de l'indicateur « tension » [b11]
        tension = select_b10;                     // la face-avant la verra
    }
}

}  // namespace flp
```

`flrt::Control<T>` et `flrt::Indicator<T>` (`fl_panel.h`) gardent une valeur sous un verrou : une lecture en prend une copie, une écriture la remplace et note qu'elle a changé. Une variable locale posée sur la face-avant est déclarée dans la fonction, de la même façon ; une variable globale posée sur la face-avant l'est dans l'espace `flg` (`fl_globals.h`), où tous les VI la trouvent. Un indicateur que la page trace sur un graphe déroulant (0.60) garde en plus chacune de ses écritures, avec sa version et son instant, dans un anneau de la longueur demandée : l'éditeur le dit au lancement (`traced`, dans `init.json`), et le code généré n'en sait rien. Le point d'entrée, `face_<VI>_main.cpp`, crée les commandes avec leur valeur initiale, ouvre le serveur, appelle la fonction, puis dit à la face-avant que le VI a fini :

```cpp
flrt::panel_open(argc, argv);                // l'option --filaire-face=<dossier>, que l'éditeur donne
flrt::Control<double> consigne("v2", "consigne", args.get_f64("consigne", 5.0));
flrt::Indicator<double> tension("v6", "tension", 0.0);
flrt::panel_start();                         // le serveur local : 127.0.0.1, un port libre
try {
    flp::vi_Banc(alimentation, consigne, /* … */ tension, tours);
} catch (...) {
    const int code = flrt::uncaught_error();
    flrt::panel_finish(code);
    return code;
}
flrt::panel_finish(0);
```

Le serveur (`panel_transport.cpp`, bâti sur les liaisons TCP de la 0.35) ne s'ouvre que si l'éditeur a lancé le programme : il lui donne un dossier, `build/face/face_<VI>`, où `init.json` porte un jeton tiré au hasard et les valeurs des commandes. Le programme y écrit son port, puis répond à deux requêtes : `GET /state?since=N`, qui attend qu'une valeur ait changé depuis l'état N et ne rend que ce qui a changé ; `POST /set`, qui règle une commande. Les valeurs voyagent en JSON : un nombre, un texte, un tableau ; une énumération par son entier, un cluster par l'identifiant de ses champs, un entier de 64 bits au-delà de 2^53 en chaîne de chiffres, un flottant non fini par son nom. À la fin, le programme laisse son dernier état dans `final.json` : un VI qui finit avant qu'on l'ait interrogé y est lu.

Les types du projet ont leur lecture et leur écriture en JSON dans `fl_panel_types.h`, généré quand le projet a des énumérations ou des clusters.

### Ce qui vient ensuite

Dans l'ordre du point du 25 décembre (`docs/feuille-de-route.md` le détaille), après les graphes de la 0.60, l'IHM du programme de la 0.61 et les réglages de sa fenêtre de la 0.62 : la fenêtre que le programme crée lui-même (sans croix, de taille fixe, qu'on ne déplace pas, toujours au premier plan, avec son icône) ; les sélecteurs de fichier et de dossier, dernières boîtes de dialogue ; puis, l'IHM se pilotant maintenant depuis le diagramme — la structure d'événements, que vous avez choisie d'abord le 28 décembre (« Attendre ce que fait l'utilisateur : la structure d'événements »), le nœud « Propriétés » (« Régler un élément depuis le diagramme »), les VI de rappel (« Appeler un VI à chaque geste »), le clic, la touche et le focus d'un élément, le nœud « Méthode » (« Faire agir un élément depuis le diagramme »), et l'élément que ces deux nœuds reçoivent sur un fil (« Un nœud pour plusieurs éléments ») —, les éléments avancés (images ; échelle logarithmique, curseurs et deux axes Y pour les graphes) — la jauge est faite : les cadrans, les barres et les interrupteurs sont le premier des six lots de votre demande du 28 décembre (« Cadrans, barres, interrupteurs »), ranger les éléments le deuxième (« Ranger les éléments »), leur apparence et leur état le troisième (« L'état et l'apparence d'un élément »), le panneau et les onglets le quatrième (« Un panneau, des onglets »), la barre de menus le cinquième (« Une barre de menus »), le tableur et l'arbre le sixième (« Un tableur, un arbre ») —, et la suite de la vue web, que le programme prend pour IHM à la place de la face-avant du VI principal : elle se dessine dans l'éditeur, qui en écrit aussi la feuille de style, le script et la page, et la joue sans compiler (« Une vue web à la place de la face-avant ») ; elle a plusieurs écrans dans une même fenêtre depuis le 27 décembre, ce que vous avez demandé pour commencer ; plusieurs fenêtres et des vues au choix attendent ce que vous en direz à l'usage.

## Structures

Une structure est un cadre posé sur le diagramme : ce qui se trouve dedans lui appartient. Les structures s'imbriquent sans limite pratique.

| Structure | Comportement | Bornes |
| --- | --- | --- |
| **Boucle While** | Répète son contenu jusqu'à ce que la condition d'arrêt soit vraie ou, réglée sur « Continuer si vrai », tant qu'elle l'est. Le contenu s'exécute au moins une fois. | `i` : numéro de l'itération, à partir de 0. Carré rouge : condition d'arrêt, à câbler. |
| **Boucle For** | Répète son contenu N fois ; aucune fois si N est nul ou négatif. | `N` : nombre d'itérations, à câbler de l'extérieur et lisible de l'intérieur. `i` : de 0 à N − 1. |
| **Condition** | Exécute un seul de ses cas, choisi par le sélecteur : Vrai ou Faux pour un booléen, des valeurs par cas pour un entier ou une chaîne. Chaque cas a son propre diagramme. | `?` : sélecteur, à câbler. |
| **Séquence** | Exécute ses cadres l'un après l'autre, dans l'ordre. | Aucune. Un fil mené d'un cadre à un cadre suivant pose son passage, carré marqué d'un chevron. |
| **Désactivation** | Exécute l'un de ses deux cadres, Actif ou Inactif, selon son état ; l'autre reste sur le diagramme sans rien générer. | Aucune. |
| **Boucle cadencée** | Répète son contenu à intervalles réguliers, un tour par période. Le contenu s'exécute au moins une fois. | À gauche, données à chaque tour : `i`, `t` (temps écoulé), `!` (en retard). À droite, relues à chaque tour : `ms` (période, à câbler), `N`, `0` (remise à zéro), carré rouge (arrêter). |
| **Gestion d'erreur** | Exécute son cadre « Essayer » ; si une erreur y est levée, son cadre « En cas d'erreur » ; puis, toujours, son cadre « Dans tous les cas ». | Dans « En cas d'erreur » : `#` (code de l'erreur), `ab` (son message), `↑` (relancer). |
| **Tâche** (0.29) | Exécute son contenu dans un fil à lui, en même temps que le reste du diagramme. Elle part dès que ce qu'elle reçoit est prêt ; on l'attend pour lire ses tunnels de sortie, et à la fin du cadre qui la contient. Voir « Tâches » plus bas. | Aucune. |
| **Spécialisation** (0.57) | Dans un VI générique : un cadre par sorte de type ; chaque appel garde le premier qui accepte son type T, à défaut le cadre par défaut. Voir « VI génériques » plus bas. | Aucune. |
| **Structure d'événements** (après la 0.62) | Attend ce que l'utilisateur fait dans la fenêtre du programme, puis exécute le cadre qui traite cet événement : la valeur d'une commande a changé, la fenêtre se ferme, le délai est écoulé. Voir « Attendre ce que fait l'utilisateur » plus bas. | À gauche : `ms` (le délai, facultatif). Dans chaque cadre : `ab` (la commande réglée), `v` (sa valeur), `av` (celle d'avant), `t` (l'instant du geste) ; d'autres selon le geste qu'il attend. |

Une structure qui a plusieurs diagrammes n'en montre qu'un à la fois : son nom est dans la légende, entre deux flèches ◂ ▸ qui passent au précédent et au suivant. La séquence à plat fait exception, elle les montre tous.

**Tunnels.** Un fil ne traverse pas un bord : il y passe par un tunnel, le petit carré posé sur le bord. Vous n'avez pas à le créer : tirez le fil d'une broche à l'autre, de part et d'autre du bord, et le tunnel apparaît ; il est réutilisé si la même source entre une seconde fois. Les données entrent par le bord gauche et sortent par le bord droit.

- Un tunnel d'entrée (carré plein) donne la même valeur à chaque itération d'une boucle, à chaque cas d'une condition, à chaque cadre d'une séquence.
- Un tunnel de sortie d'une boucle (carré plein) donne la valeur de la dernière itération. Si une boucle For ne s'exécute pas, il donne 0, faux, une chaîne vide ou un tableau vide. Exception : la valeur qui ne fait que traverser la boucle (voir ci-dessous) en sort telle qu'elle y est entrée.
- Un tunnel de sortie d'une condition doit être câblé dans tous ses cas ; celui d'une séquence, dans un seul de ses cadres ; celui d'une désactivation, dans le cadre qui s'exécute ; celui d'une gestion d'erreur, dans « Essayer », et dans « En cas d'erreur » quand ce cadre attrape l'erreur ; celui d'une spécialisation, dans chaque cadre qu'un appel garde ; celui d'une structure d'événements, dans un de ses cadres au moins — un cadre qui ne le câble pas lui laisse faux, 0 ou un texte vide.
- Sur une boucle, un tunnel peut aussi **indexer** un tableau (carré évidé, entre crochets) : voir « Tableaux » ci-dessous.
- Dans une séquence, un fil va aussi d'un cadre à un cadre suivant : il franchit le trait qui les sépare par un **passage** (carré évidé, marqué d'un chevron). Voir « Séquence » ci-dessous.

**Registre à décalage.** C'est la mémoire d'une boucle, pour un cumul, un maximum ou un état : la valeur câblée sur la borne de droite pendant une itération ressort par la borne de gauche à l'itération suivante. À gauche et dehors se câble la valeur initiale ; sans elle, le registre part de 0, faux ou chaîne vide à chaque exécution de la boucle. À droite et dehors se lit la valeur finale. Un registre s'ajoute par un clic droit sur le bord de la boucle. Son type est celui de la valeur initiale, élargi en flottant si la valeur renvoyée est flottante.

**Remplacer un tunnel par un registre.** Clic droit sur un tunnel de boucle, ni indexé ni registre, « Remplacer par un registre à décalage ». Les fils sont gardés : ce qui entrait par le tunnel devient la valeur initiale du registre, et ce que donnait un tunnel de sortie, sa valeur finale. Un tunnel d'entrée et le seul tunnel de sortie dont la valeur en dépend, directement ou à travers des blocs, deviennent un seul registre, à la hauteur du premier ; depuis un tunnel de sortie, c'est le seul tunnel d'entrée dont il dépend. Un tunnel d'entrée sans tunnel de sortie qui lui réponde donne un registre relié à lui-même : il reporte sa valeur telle quelle, jusqu'à ce qu'on câble autre chose à sa droite.

**Registre sur une variable** (0.20). Un registre travaille d'ordinaire sur une copie : il part de sa valeur initiale, et la variable qui la donnait ne change pas pendant la boucle. Il peut aussi travailler sur la variable elle-même : la boucle la lit au début de chaque tour, ce que donne la borne de gauche, et y écrit à la fin la valeur câblée à droite. Ce qu'un sous-VI lit d'une globale, ou une lecture de la variable placée dans la boucle, change donc à chaque tour ; après la boucle, la variable a sa valeur finale, que la borne de droite donne aussi dehors. Le registre n'a pas de valeur initiale à câbler : le nom de la variable se lit à sa place, devant la borne de gauche, et ses bornes sont pleines.

- **Pour l'obtenir** : sur le tunnel d'entrée d'une variable lue, « Remplacer par un registre sur « total » » ; sur un registre alimenté par une lecture de variable, « Travailler sur « total » elle-même » ; sur n'importe quel registre, « Travailler sur une variable… », qui ouvre la liste des variables et permet d'en créer une ; ou, dans les propriétés de la boucle, « Le registre travaille sur ». La lecture qui alimentait le registre s'en va si elle ne servait qu'à cela.
- **Pour revenir à une copie** : « Travailler sur une copie de « total » ». Une lecture de la variable vient se poser à gauche de la boucle, sur la valeur initiale du registre : il part de la même valeur, mais ne change plus la variable.
- **Ordre.** Le registre lit au début du tour, avant tout ce que contient la boucle, et écrit à la fin, après tout le reste. Une écriture de la variable dans la boucle est donc remplacée, en fin de tour, par ce que le registre y écrit ; relié à lui-même, le registre n'écrit rien, et la variable garde ce que le tour y a mis. Dans le cadre qui contient la boucle, celle-ci compte comme une lecture et une écriture de la variable : les repères d'ordre la numérotent avec les autres accès.
- **Ce qui est refusé** : une constante du projet (le registre y écrirait), une valeur initiale câblée quand même (un fichier écrit à la main), un registre sans rien à sa droite, une valeur dont le type ne convient pas à la variable. Une variable automatique prend aussi le type de ce que le registre y écrit.
- **Retirer la boucle** en gardant son contenu laisse les accès que le registre résumait : une lecture au début, une écriture à la fin, et une lecture après la boucle pour ce qu'il donnait dehors. **En faire un sous-VI** emporte la variable si seul le registre s'en servait ; sinon elle devient une entrée et sortie du sous-VI.

En C++, la boucle lit et écrit la variable elle-même. Elle n'en prend une copie au début du tour que si son contenu peut aussi y écrire (une écriture, ou un sous-VI pour une globale), puisque le registre donne la valeur du début du tour :

```cpp
    // Boucle For [n2]
    // Registre sur « total » : la boucle la lit au début de chaque tour, et l'écrit à la fin
    for (int32_t i_n2 = 0; i_n2 < N; ++i_n2) {
        // Incrémenter [n4]
        const int32_t inc_n4 = i_n2 + 1;

        // Additionner [n5]
        const int32_t add_n5 = total + inc_n4;

        total = add_n5;
    }
```

**Dans l'éditeur.**

- Glisser un bloc dans un cadre l'y fait entrer, le glisser dehors l'en sort ; ses fils sont refaits à travers les bords. Le cadre visé est mis en évidence pendant le déplacement.
- Poser ou déplacer une structure sur des blocs fait entrer ceux qu'elle recouvre.
- Clic droit sur une sélection : « Placer dans une boucle », « dans une condition », « dans une séquence », « dans une boucle cadencée », « dans une gestion d'erreur », « dans une désactivation », « dans une tâche », « dans une spécialisation », ou « Désactiver ce code ».
- Clic droit sur le bord d'une structure : ce qui lui est propre, registre à décalage d'une boucle, cas d'une condition, cadres d'une séquence, état d'une désactivation. Le clic droit à l'intérieur d'un cadre, lui, cherche un bloc à y poser.
- Le même menu sépare deux suppressions. « Supprimer avec son contenu » (touche Suppr) retire tout. « Retirer la boucle, garder son contenu » ne retire que le cadre : les blocs restent à leur place sur la feuille, et les fils qui passaient par un tunnel, un registre à décalage ou un passage sont refaits en direct. Une boucle et une séquence gardent tout leur contenu (une séquence empilée est d'abord mise à plat, pour que ses cadres ne se recouvrent pas) ; une condition, une désactivation et une gestion d'erreur gardent le cadre affiché, et l'éditeur prévient avant de supprimer les autres s'ils ne sont pas vides. Les fils reliés aux bornes propres à la structure (`i`, `N`, condition d'arrêt, sélecteur) n'ont plus d'objet : l'éditeur dit combien il en a retiré. Un tunnel indexé reliait un tableau à un élément : son fil est gardé, et la liste d'erreurs dira si les types s'accordent encore.
- Une structure se déplace par son bord ou sa légende et se redimensionne par son coin bas droit. Elle s'agrandit d'elle-même quand son contenu approche du bord. Qu'on l'agrandisse ou qu'elle grandisse, elle n'écarte que ce qu'elle recouvrirait (0.23) : un bloc sur son chemin glisse juste assez pour garder un pas de grille d'écart, et pousse de même ce qui se trouve sur le sien ; le reste ne bouge pas. Pendant le geste, réduire la structure ramène chacun à sa place.
- Clic droit sur un tunnel, un passage ou un registre pour le supprimer avec ses fils. Un tunnel que plus aucun fil ne touche disparaît tout seul. Les tunnels se placent d'eux-mêmes à l'écart des bornes `i` et d'arrêt.
- Une variable se lit et s'écrit dans n'importe quelle structure, à n'importe quelle profondeur, sans tunnel. Une sortie du VI écrite dans une boucle garde la dernière valeur écrite.

Un programme peut boucler sans fin. Le bouton **Arrêter** le tue ; fermer Filaire aussi.

### Faire traverser une structure à un fil

Deux blocs sans fil entre eux s'exécutent de gauche à droite : c'est la place qui décide, et déplacer un bloc peut changer l'ordre. Un fil, lui, impose l'ordre quoi qu'on déplace. Pour dire « ceci après la boucle », faites passer par la boucle le fil qui y mène : ce qui le reçoit attend qu'elle ait fini.

![Trois boucles : un fil qui la traverse, un fil qui passe derrière elle, un fil en cours de tirage](docs/traversee.png)

- **D'un seul geste.** Tirez le fil de la source à la destination **en passant dans la structure**. Elle s'allume, et les deux tunnels se montrent là où ils seront posés ; relâchez sur la broche. Le fil entre par un tunnel, traverse, ressort par un autre. Plusieurs structures placées sur le chemin sont traversées l'une après l'autre.
- **Sans la traverser.** Contournez la structure, par le dessus ou le dessous, ou tenez **Alt** en relâchant : le fil passe **derrière** elle. Il s'y voit estompé, sans tunnel : la différence se lit d'un coup d'œil.
- **Après coup.** Clic droit sur un fil qui croise une structure : « Faire passer par la boucle For ».
- **À la main.** Relâchez un fil **sur le bord** d'une structure : un tunnel s'y pose, à cette hauteur, et le fil s'y arrête. Il reste là même si rien ne le prolonge : on repart ensuite de sa face intérieure, vers un bloc, ou vers le bord d'en face pour traverser. De l'intérieur, un fil relâché sur le bord pose de même un tunnel de sortie.

Un fil tiré depuis la face intérieure d'un tunnel d'entrée vers un bloc du dehors ressort lui aussi par un tunnel de sortie : il est posé tel qu'il est tiré. (Jusqu'à la 0.8, il était rebranché d'office sur la source d'origine, sans passer par la structure.)

Traverser ne change pas la valeur, seulement l'ordre. L'éditeur câble pour cela ce qu'il faut : dans chacun des cas d'une condition, dans les deux cadres d'une désactivation, dans le dernier cadre d'une séquence, et dans le cadre « Essayer » d'une gestion d'erreur (dans « En cas d'erreur » aussi s'il attrape déjà quelque chose ; vide, il le reste, sans quoi il se mettrait à attraper les erreurs). Dans une boucle, la valeur qui va tout droit d'un tunnel d'entrée à un tunnel de sortie est prise **à l'entrée de la boucle**, une fois : elle en sort donc aussi quand une boucle For ne fait aucun tour, là où LabVIEW rendrait 0, et un tableau n'est pas recopié à chaque tour. Sur une boucle For, ce tunnel de sortie ne réunit pas les valeurs en tableau.

Le geste ne concerne que les structures posées dans le même cadre que les deux broches, entre elles : la source à gauche de leur bord gauche, la destination à droite de leur bord droit. Rien ne se recâble tout seul ensuite : déplacer un bloc ou une structure ne fait ni entrer ni sortir un fil.

En C++ :

```cpp
    const double tunnel_n1_t2 = Entree;   // traverse la boucle
    for (int32_t i_n1 = 0; i_n1 < N; ++i_n1) {
        …
    }
    Sortie = tunnel_n1_t2;
```

### Séquence

Sans fil entre eux, deux blocs s'exécutent dans l'ordre de leur disposition. Une séquence remplace cette convention par un ordre écrit : ses cadres s'exécutent l'un après l'autre, du premier au dernier, et tout ce que contient un cadre est terminé avant que le suivant commence. C'est l'outil pour ordonner des écritures et des lectures de variables, des affichages, des attentes.

- **À plat**, les cadres sont côte à côte et s'exécutent de gauche à droite ; leur rang est rappelé dans leur coin. Le trait qui sépare deux cadres se tire pour élargir ou resserrer celui de gauche.
- **Empilée**, la séquence ne montre qu'un cadre à la fois, « 2 / 4 » dans sa légende. Elle prend moins de place sur le diagramme.
- On passe d'une présentation à l'autre dans ses propriétés, ou par un clic droit sur son bord. Ce menu ajoute un cadre avant ou après celui dont on a cliqué le bord, le déplace d'un rang, le supprime.
- Un tunnel d'entrée sert à tous les cadres. Un tunnel de sortie se câble dans un seul cadre, celui qui lui donne sa valeur.

**D'un cadre à un cadre suivant, un fil.** Tirez le fil de la sortie d'un bloc vers l'entrée d'un bloc placé dans un cadre qui vient après, comme entre deux blocs voisins. Un **passage** se pose sur le trait qui sépare les deux cadres : un carré évidé, marqué d'un chevron tourné vers la suite. Quand des cadres se trouvent entre les deux, le fil les traverse, et le passage choisit sa hauteur pour ne pas passer derrière leurs blocs.

- La valeur qui passe est celle que portait le fil quand son cadre s'est exécuté : ce qui arrive ensuite aux variables dont elle vient n'y change rien.
- Elle se lit dans tous les cadres suivants, autant de fois qu'il le faut : tirez un autre fil depuis la même sortie, ou depuis la borne du passage, qui se saisit comme une sortie. Le passage s'allonge jusqu'au dernier cadre qui le lit.
- **Jamais vers un cadre précédent.** Le cadre 3 s'exécute après le cadre 1 : un fil tiré du cadre 3 vers le cadre 1 ne se pose pas, et l'éditeur dit pourquoi. Pour qu'une valeur serve au tour suivant d'une boucle, il faut une variable ou un registre à décalage.
- **Empilée**, la séquence ne montre qu'un cadre : pas de fil à tirer de l'un à l'autre. Clic droit sur la sortie qui donne la valeur, « Passer cette valeur aux cadres suivants » : le passage apparaît sur le bord droit du cadre, et attend sur le bord gauche de chacun des cadres suivants, d'où le fil se tire. Le même menu existe à plat.
- Un bloc glissé dans un autre cadre garde les fils qui vont encore d'un cadre à un cadre suivant, par un passage au besoin. Ceux qui remonteraient vers un cadre précédent sont retirés, et l'éditeur le signale.
- Échanger deux cadres peut placer celui qui lit avant celui qui écrit : l'erreur le dit, et les bornes du passage passent au rouge. Clic droit sur une borne pour supprimer le passage avec ses fils.
- Une variable reste le bon outil pour une valeur lue loin de l'endroit où elle est écrite, par beaucoup de blocs, ou d'un tour de boucle au suivant : l'écriture du cadre 1 précède toujours la lecture du cadre 2.

Le projet d'exemple `DemoSequence` enchaîne quatre cadres : préparer, régler, mesurer, conclure. Le nombre de points de mesure y passe du cadre 2 au cadre 3 par un fil ; le relevé, écrit dans le cadre 1 et lu à deux endroits du cadre 4, y est une variable.

### Condition à plusieurs cas

Câblez un entier, une chaîne ou une énumération sur le sélecteur d'une condition : elle devient un aiguillage. Le cas Vrai devient le cas `1` ; le cas Faux, le cas `0` et le cas par défaut (`"Vrai"` et `"Faux"` pour une chaîne). Le réglage « Sélecteur » des propriétés fait la même chose à la main.

- Chaque cas porte une **liste de valeurs** : `1, 2, 3` pour un entier ; `marche, "arrêt, net"` pour une chaîne, les guillemets servant à un texte qui contient une virgule, ou à la chaîne vide `""`. Elles se saisissent dans les propriétés, ou par un double-clic sur la légende de la condition.
- Un cas, et un seul, est le **cas par défaut** : il reçoit toutes les valeurs que les autres ne citent pas. Il peut n'avoir aucune valeur à lui.
- Une valeur ne mène qu'à un cas : la donner à un cas la retire de celui qui l'avait, et l'éditeur le signale.
- Clic droit sur le bord : ajouter un cas, dupliquer le cas affiché avec son contenu, le supprimer, en faire le cas par défaut.
- Un flottant câblé sur un sélecteur entier est arrondi au plus proche. Les chaînes se comparent exactement, majuscules et accents compris.
- **Sur une énumération** (0.39), les valeurs d'un cas sont ses noms : `Arrêt, Marche`. La condition prend d'abord un cas pour chacune des deux premières valeurs, le second étant le cas par défaut s'il en reste d'autres ; « Ajouter un cas pour chaque valeur » (clic droit sur le bord, ou « Un cas par valeur » dans les propriétés) crée ceux qui manquent, et un cas ajouté prend la première valeur encore libre. Le cas par défaut n'est plus obligé quand chaque valeur a le sien : il se décoche. Voir « Énumérations ».
- Un entier de n'importe quel type arrive sur un sélecteur entier ; il y est ramené à 32 bits. 
- Câbler un autre type sur le sélecteur d'une condition déjà remplie ne la convertit que si rien ne s'y perd. Sinon l'erreur de type le signale, et le choix reste dans les propriétés ; revenir à un booléen ne garde que les deux premiers cas, et le demande avant d'en supprimer qui contiennent des blocs.

### Valeurs attendues

Les valeurs des cas d'une condition sont celles qu'attend son sélecteur. Filaire les propose à la constante qu'on y câble, et plus loin : à la constante câblée sur l'appel d'un sous-VI dont une entrée pilote la condition. Un sous-VI `Choix` dont l'entrée `mode` aiguille entre les cas `"marche"`, `"arrêt"` et `"pause"` attend ces trois valeurs, et la constante posée sur son appel les propose.

- **Créer la constante** : clic droit sur l'entrée, « Créer une constante ». Elle prend la première valeur attendue, et leur liste s'ouvre sous elle : un clic, ou les flèches et Entrée, en choisit une autre. Sur une entrée qui attend une énumération (0.39), c'est la constante de cette énumération, et la liste est celle de ses noms.
- **Changer de valeur** : la constante porte un chevron ▾, comme une variable ; un clic dessus, ou un double-clic sur la constante, rouvre la liste.
- **Une autre valeur** se saisit toujours, dans le champ en tête de la liste : la saisie filtre les valeurs, et la dernière ligne, « Utiliser « … » », prend ce qui est écrit. La condition envoie une valeur qu'aucun cas ne cite à son cas par défaut.
- **Jusqu'où** : l'entrée peut atteindre le sélecteur par un tunnel d'entrée, dans une boucle ou une autre structure, ou par l'entrée d'un autre sous-VI qui l'attend lui-même ; elle attend alors les valeurs de toutes les conditions qu'elle pilote, dans l'ordre où elles se présentent. Une valeur transformée en chemin (par « Majuscules », par exemple) n'est plus la même : elle n'est plus suivie.
- **Blocs écrits en C++** : leur définition peut déclarer les valeurs qu'attend une entrée (`values`, voir « Écrire ses propres blocs en C++ »). Un sous-VI dont une entrée y est câblée les attend aussi.

Ce n'est qu'une aide à la saisie : le programme généré est le même qu'avant.

### Désactivation

Elle met une partie du diagramme de côté, comme on met du code en commentaire. Sélectionnez des blocs, clic droit, « Désactiver ce code » ou « Placer dans › Une désactivation » : ils se retrouvent dans le cadre **Actif** d'une structure désactivée, hachurés. Ils restent sur le diagramme et restent vérifiés, mais rien n'en est généré ; une erreur qui s'y trouve devient un avertissement, précédé de « Code désactivé », et n'empêche plus de compiler.

| État | Ce qui s'exécute |
| --- | --- |
| Désactivée | Le cadre Inactif : vide le plus souvent, ou ce qui doit remplacer le code mis de côté. |
| Activée | Le cadre Actif. |
| Selon le mode Débogage | Le cadre Actif quand la case « Débogage » de la barre d'outils est cochée (`--debug` en ligne de commande), le cadre Inactif sinon. |
| Selon une condition (0.25) | Le cadre Actif quand la condition, sur les macros du projet et du VI, est vraie à la compilation ; le cadre Inactif sinon. Voir « Macros et compilation conditionnelle ». |

Un clic sur l'état, dans la légende, active ou désactive la structure ; les quatre états sont dans ses propriétés et dans le menu de son bord. Le cadre qui ne s'exécute pas est hachuré : en état « selon Débogage », le hachurage suit la case de la barre d'outils ; selon une condition, il suit la valeur de la condition, et un clic sur la pastille rouvre celle-ci.

Un tunnel de sortie se câble dans le cadre qui s'exécute, et dans les deux quand l'état suit le mode Débogage ou une condition. Les deux cadres ne se relient pas par un fil.

### Boucle While : arrêter ou continuer

La boucle While s'arrête quand sa condition est vraie. « Continuer si vrai », dans ses propriétés ou dans le menu de son bord, en inverse le sens : la borne devient une flèche verte qui reboucle, et la boucle tourne tant que la condition est vraie.

### Attendre ce que fait l'utilisateur : la structure d'événements

*Fait après la 0.62, pas encore dans une version numérotée. Vérifié sous Linux, l'éditeur et la fenêtre du programme joués dans Chromium, et sous Wine avec MinGW-w64 pour le programme ; jamais dans Edge, ni sous un vrai Windows, ni avec MSVC.*

Votre message du 28 décembre : « Il serait bien également de pouvoir associer une fonction de callback (un VI) au déclenchement d'un action sur le controle et / ou récupérer les events dans une boucle event à la façon d'un labview (à étudier). » L'étude faite, vous avez choisi le même jour, sur la carte « Choisir comment le diagramme reçoit les événements de l'IHM » : « Les deux, la structure d'abord ». Voici la structure ; les VI de rappel, sur la même file d'événements, sont faits eux aussi (« Appeler un VI à chaque geste : les VI de rappel », dans « Face-avant »).

Jusque-là, un diagramme relisait ses commandes à chaque tour d'une boucle, qu'on les ait touchées ou non. La **structure d'événements** attend ce que l'utilisateur fait dans la fenêtre du programme. Elle a un cadre par événement, ou par groupe d'événements : quand l'un arrive, elle exécute son cadre, une fois, puis le diagramme continue. Posée dans une boucle While, elle traite un événement par tour, et le programme ne consomme rien en attendant. C'est la structure d'événements de LabVIEW.

![L'exemple DemoEvenements dans l'éditeur. Dans une boucle While, la structure d'événements, choisie : sa légende, « Événements », et le nom du cadre affiché entre deux flèches, « ajouter » ; une constante 1000 câblée sur sa borne « ms », le délai ; dans le cadre, « total » et « pas » additionnés et récrits dans « total », la borne « ab » câblée sur « dernier geste », la borne « t » sur « instant du geste », et les bornes « v » et « av » libres ; à droite, son tunnel de sortie va à la condition d'arrêt de la boucle. La fiche de la structure : « Cadre affiché », « 1 : ajouter : valeur changée » ; sous « Ce cadre traite la valeur changée de », « ajouter » cochée et, dessous, « Le dernier changement seulement », puis « pas (cadre 3) », « remettre à zéro (cadre 2) », « quitter (cadre 4) » ; sous « Un geste de l'utilisateur », le bouton « Attendre un geste… » ; sous « Et aussi », « Fenêtre fermée (cadre 4) » et « Délai écoulé (cadre 5) » ; les boutons « Ajouter un cadre », « Dupliquer », « Supprimer ce cadre » ; puis la légende des bornes du cadre.](docs/evenements.png)

| | |
| --- | --- |
| Quatre sortes d'événements | **Valeur changée** : l'utilisateur a réglé une commande dans la fenêtre. **Un geste** sur un élément, qui n'y règle rien : un clic, une touche… **Fenêtre fermée** : il ferme la fenêtre. **Délai écoulé** : rien n'est venu dans le délai câblé sur la structure |
| Une commande | Une entrée du VI, une variable locale ou une variable globale que l'IHM donne à régler : sur la face-avant, dans la fenêtre du programme, dans une vue web. Une sortie du VI est un indicateur, une constante du projet ne se règle pas : ni l'une ni l'autre ne s'écoute |
| Un geste | **Clic**, **double clic**, **touche**, **focus reçu** — le clavier vient à l'élément —, **focus perdu**, sur n'importe quel élément de l'IHM : une commande, un voyant, un texte, une image, un panneau. Le clic, le double clic et la touche s'attendent aussi dans toute la fenêtre. Un tableur et un arbre en ont deux autres chacun : une case, une branche (« Quelle case, quelle branche », plus bas) |
| Seuls les gestes de l'utilisateur | font un événement : ni ce que le diagramme écrit lui-même dans une variable, ni les valeurs de départ. Un réglage qui redonne la même valeur est un événement tout de même : l'utilisateur a agi |
| La file | Les événements attendent, dans l'ordre où ils sont arrivés : aucun ne se perd pendant qu'un cadre s'exécute. Chaque structure a sa file, et reçoit son exemplaire de chaque événement qu'elle traite |

- **Poser la structure** : « Structure d'événements », parmi les structures. Elle naît avec un cadre, « fenêtre fermée » : de quoi finir la boucle qui l'entoure.
- **Les événements d'un cadre** se cochent dans les propriétés de la structure : une case par commande du VI et par variable globale du projet, puis « Fenêtre fermée » et « Délai écoulé ». « Attendre un geste… » ouvre un menu : le geste, puis l'élément, ou « La fenêtre ». Un double-clic sur le titre de la légende, ou clic droit, « Événements de ce cadre », ouvre le même choix en menu. Un événement n'est traité que par un cadre : coché ici, il quitte celui qui l'avait, et un message le dit.
- **La légende** dit ce que traite le cadre affiché — « marche, stop, Texte1 (clic), fenêtre fermée » : une commande nommée seule, c'est sa valeur qui a changé — et ses flèches passent d'un cadre à l'autre. « Ajouter un cadre », « Dupliquer », « Supprimer ce cadre » : dans les propriétés, ou au clic droit. Un cadre dupliqué garde ses blocs, pas ses événements.
- **Le délai**, la borne `ms` du bord gauche : des millisecondes. Sans événement d'ici là, le cadre « délai écoulé » s'exécute, s'il y en a un, et le diagramme continue ; non câblée, la structure attend sans fin.
- **Dans chaque cadre**, quatre bornes : `ab`, le nom de la commande réglée (vide pour « fenêtre fermée » et « délai écoulé ») ; `v`, sa valeur ; `av`, celle qu'elle avait juste avant le geste ; `t`, l'instant du geste en millisecondes, sur le compteur de « Compteur (ms) ». La valeur et la valeur d'avant ont le type des commandes du cadre : elles ne se lisent ni dans un cadre dont les commandes n'ont pas toutes le même type, ni dans un cadre sans « valeur changée » — donnez un cadre à chaque type, ou lisez les commandes elles-mêmes.
- **Dans un cadre qui attend un geste**, `ab` est l'ID de l'élément — le nom de sa variable s'il en montre une ; rien pour la fenêtre —, et des bornes s'ajoutent, selon ce qu'il attend : `év`, le geste en un mot, « clic » ; `x` et `y`, l'endroit d'un clic, en pixels depuis le coin haut gauche de l'élément, ou de la fenêtre ; `⌨`, la touche, comme un menu écrit ses raccourcis — « A », « ? », « Entrée », « Ctrl+S ». Un geste ne porte pas de valeur : lisez la variable. Un clic sur un bouton fait donc deux événements : sa valeur change, puis vient son clic.
- **Un geste vaut pour l'élément où il est fait, puis pour ce qui le contient**, de l'intérieur vers le dehors, puis pour la fenêtre : un clic sur un voyant posé dans un panneau est aussi un clic du panneau. Une case, une branche, elles, ne regardent que leur tableur, leur arbre. Le clavier ne quitte pas un panneau tant qu'il passe d'un de ses éléments à l'autre. La touche et le focus viennent à ce qui prend le clavier — une commande, une liste, un graphe, un tableur, un arbre —, et à ce qui le contient ; un texte, un voyant ne le prennent pas, et la vérification le dit. Un texte, un cadre laissent d'ordinaire passer la souris à ce qu'ils couvrent : dès qu'un clic y est attendu, ils le prennent, et la flèche de la souris y devient une main.
- **« Le dernier changement seulement »**, sous une commande cochée : si plusieurs de ses changements attendent, le cadre ne reçoit que le dernier, avec la valeur d'avant le premier. Pour une glissière que l'on fait courir.
- **Un bouton armé** reste enfoncé le temps du cadre qui traite son événement, et retombe à la fin du cadre, que le diagramme l'ait lu ou non ; lu dans son cadre, il s'y lit vrai, une fois, et retombe aussitôt. Un bouton armé « jusqu'au relâchement » ne retombe que relâché. Sur une variable globale, un bouton ne s'arme pas, il commute (« Une variable globale sur une IHM ») : son événement vient à chaque clic, la valeur tantôt vraie, tantôt fausse.
- **Des écrans, des onglets, une barre de menus** (« Plusieurs écrans dans la même fenêtre », « Un panneau, des onglets », « Une barre de menus ») : changer d'écran ou d'onglet est une « valeur changée » de la variable qui dit celui qu'on montre, quand la fenêtre la règle ; choisir un article, une « valeur changée » de la variable de sa barre, et le même article choisi deux fois de suite en fait deux.
- **« Fenêtre fermée »** : le diagramme a dix secondes pour finir de lui-même, comme avec une commande d'arrêt (« L'IHM du programme »). Si une commande d'arrêt est réglée, son événement « valeur changée » vient d'abord. Le diagramme ne peut pas refuser la fermeture. Sans cadre « fenêtre fermée » ni commande d'arrêt, fermer la fenêtre arrête le programme sur-le-champ, comme avant.
- **Un tunnel de sortie** se câble dans un cadre au moins ; un cadre qui ne le câble pas lui laisse la valeur d'office de son type — faux, zéro, un texte vide. Ainsi le seul cadre « fenêtre fermée » câble « vrai » sur l'arrêt de la boucle, et les autres cadres n'ont rien à y câbler.
- **Sans fenêtre** — un programme de console, `--sans-ihm` — « fenêtre fermée » arrive une fois, si un cadre la traite ; ensuite, une attente sans délai lève l'erreur −20, qu'une gestion d'erreur attrape, plutôt que d'attendre pour toujours. **Depuis la face-avant** (« Exécuter ce VI »), les commandes font leurs événements ; « Arrêter » arrête le VI sur-le-champ, sans « fenêtre fermée ». **Dans une tâche**, l'arrêt demandé coupe l'attente : le cadre « délai écoulé » s'exécute, s'il y en a un.
- **Une commande écoutée sert au VI** comme par un accès : elle y reste tant qu'un cadre l'écoute, même sans bloc qui la lise, et sa fiche compte la structure parmi ses accès — un clic la montre, au cadre qui la traite. Une structure qui écoute une variable de ce VI, ou un geste sur un décor de sa face-avant, ne devient pas un sous-VI, où elle ne les entendrait plus ; une variable globale, un élément de la vue web, eux, s'écoutent de partout. Copiée dans un autre VI, elle y mène les variables qu'elle écoute, et attend les gestes du décor qui a là-bas le même ID.
- **Ce que la vérification dit.** Une erreur : une structure dont aucun cadre ne traite d'événement ; un événement traité par deux cadres (un fichier écrit à la main) ; une variable qui n'existe plus ; une sortie du VI, une constante du projet ou une variable qui ne se montre pas sur une IHM ; la valeur lue dans un cadre où elle n'a pas de type ; la structure dans un VI générique. De même un geste attendu d'un élément que la vue web n'a plus, ou la touche lue dans un cadre qui n'en attend aucune. Un avertissement : un cadre sans événement, qui ne s'exécutera jamais ; « délai écoulé » sans délai câblé ; un geste qui ne viendra jamais, d'un élément qu'aucune IHM ne montre, d'un élément qui ne prend pas le clavier, d'une case de ce qui n'est pas un tableur, ou d'une case changée dans un indicateur.
- **La différence avec LabVIEW** : pas d'événement filtre — la fermeture ne se refuse pas —, ni d'événements dynamiques ou utilisateur ; une valeur écrite par le diagramme ne fait pas d'événement, là non plus. Un clic est celui du bouton principal de la souris, ou du doigt : ni le clic droit, ni la souris qui passe sur un élément ne s'attendent. Un élément grisé n'annonce rien, une page web écrite à la main et l'aperçu d'une vue non plus.

**Quelle case, quelle branche.** Un tableur ne disait au diagramme que « le tableau a changé » ; un arbre, que la branche choisie n'est plus la même. Quatre gestes de plus, faits le 30 décembre, disent quelle case et quelle branche. Ils sont avec les autres, dans le menu « Attendre un geste… », qui n'offre pour eux que les tableurs de l'IHM, ou que ses arbres :

| Geste | Quand il vient |
| --- | --- |
| **Case changée** | L'utilisateur donne une autre valeur à une case d'un tableur qu'il règle : une saisie validée, une case cochée, vidée, collée. Un événement par case, dans l'ordre où elles se lisent, après la « valeur changée » du tableau. Plus de mille d'un coup n'en font qu'un, sans case : il reste à relire le tableau |
| **Case choisie** | Il va sur une autre case, une ligne ou une colonne entières, à la souris ou au clavier. Une fois par geste, là où il s'arrête. D'un tableur qu'on règle comme d'un tableur qu'on ne fait que lire |
| **Branche ouverte**, **branche refermée** | Il ouvre une branche d'un arbre, ou la referme : au chevron, d'un double clic, aux flèches. `*` ouvre toutes les voisines, et les annonce une à une |

- **Dans leur cadre**, des bornes de plus : `L` et `C`, la ligne et la colonne de la case, comptées à partir de 0 ; `n`, le nom de la colonne. Pour une branche, `n` seul : son nom, tel que l'arbre le donne à sa variable.
- **La colonne est celle de la valeur**, pas du dessin : son rang parmi les champs du cluster, et le nom du champ, quoi que la fiche cache, déplace ou titre autrement. Dans un dictionnaire, la colonne 0 est la clé, « Clé ». Une ligne choisie en entier a −1 pour colonne ; une colonne choisie en entier, −1 pour ligne.
- **Une ligne ajoutée, retirée ou déplacée** ne change aucune case : c'est une « valeur changée » du tableau. Une case qui garde sa valeur n'a pas changé non plus — « 07 » tapé sur 7. Une clé de dictionnaire renommée est une case changée, à son nouveau rang.
- **Ce que le programme fait lui-même** ne s'annonce pas : une case qu'il écrit, une branche qu'il montre.
- **À quoi cela sert** : ne recalculer que la ligne réglée, montrer le détail de la ligne choisie, ne lire une branche qu'à son ouverture. Une branche vide n'a pas de chevron : donnez-lui d'abord une branche provisoire, que le diagramme remplace par les vraies.

**Dans le programme.** La file de la structure est déclarée une fois, à côté de la fonction du VI, avec ce que chaque cadre attend : inscrite avant `main`, elle reçoit ce que fait l'utilisateur même entre deux passages. À chaque passage, la structure y prend l'événement suivant — elle attend sous un verrou, sans tourner à vide — et une branche par cadre le traite :

```cpp
namespace {

// La file de la structure d'événements [E] : ce que ses cadres attendent. Inscrite avant main, elle reçoit ce que
// fait l'utilisateur même entre deux passages.
flrt::EventPort evenements_E({
    {0, flrt::kEventValue, "v1", false},   // « ajouter » : valeur changée
    {1, flrt::kEventValue, "v3", false},   // « remettre à zéro » : valeur changée
    {2, flrt::kEventValue, "v2", true},    // « pas » : valeur changée, le dernier seulement
    {3, flrt::kEventValue, "v4", false},   // « quitter » : valeur changée
    {3, flrt::kEventClosed, "", false}     // fenêtre fermée
});

}  // namespace
```

```cpp
    // Boucle While [L]
    for (;;) {
        // Structure d'événements [E]
        bool tunnel_E_t1{};   // tunnel de sortie
        {
            const flrt::EventTaken evenement_E(evenements_E, 1000, 4, "VI « Main », bloc E");
            switch (evenement_E.frame()) {
                case 2: {   // « pas » : valeur changée
                    const double avant_E = flrt::event_value<double>(evenement_E.before());

                    // Écriture de l'indicateur « dernier geste » [p2]
                    dernier_geste = evenement_E.source();

                    // Écriture de l'indicateur « pas d'avant » [p1]
                    pas_d_avant = avant_E;

                    // Écriture de l'indicateur « instant du geste » [p3]
                    instant_du_geste = evenement_E.time();
                    break;
                }
                case 3: {   // « quitter » : valeur changée ; fenêtre fermée
                    tunnel_E_t1 = true;
                    break;
                }
                // … les cadres 0, 1 et 4
                default: break;
            }
        }

        if (tunnel_E_t1) break;
    }
```

Le délai écoulé n'est pas dans la file : c'est l'attente qui le rend, avec le rang de son cadre (4, ici). Une commande qui n'en est pas une dans ce programme — une variable que son IHM ne montre pas, une entrée d'un VI appelé comme un sous-VI — n'est pas inscrite : son cadre reste là, et ne s'exécute pas.

**L'exemple, `DemoEvenements`.** Un compteur dont le diagramme ne relit pas ses commandes. La face-avant de son VI principal est l'IHM du programme : « Ajouter » avance le total d'un pas — un appui, un pas, le bouton armé retombant à la fin de son cadre — ; la glissière règle le pas, et son cadre, qui n'en garde que le dernier changement, note la valeur d'avant ; « Remettre à zéro » ; une seconde sans geste, et le cadre « délai écoulé » fait clignoter « veille » ; « Quitter », ou la fenêtre fermée, finit la boucle. Chaque cadre écrit aussi le nom de la commande réglée et l'instant du geste. En programme de console (`--sans-ihm`), il finit aussitôt : « fenêtre fermée » lui arrive à sa première attente.

**Un autre exemple, `DemoGestes`.** Un robot sur un plan, qu'aucune commande ne règle : un panneau, « Plan », et un texte posé dedans, « Robot ». Un clic sur le plan envoie le robot là où l'on clique — les bornes `x` et `y` du cadre, comptées depuis le coin du plan, sont la cible — ; un double clic le ramène au centre, après les deux clics qui le font ; une touche frappée où que ce soit dans la fenêtre passe par une condition, dont les cas sont « Gauche », « Droite », « Haut » et « Bas ». Trente millisecondes sans geste, et le cadre « délai écoulé » fait avancer le robot vers sa cible, d'un pas que calcule un sous-VI, « Avancer », et qu'un nœud « Propriétés » écrit dans la gauche et le haut du texte.

![L'exemple DemoGestes dans l'éditeur. Dans une boucle While, la structure d'événements, choisie, montre son cadre « Plan (clic) » : une constante 30 câblée sur sa borne « ms », le délai ; dans le cadre, la borne « x » câblée sur « cible x », « y » sur « cible y », « év » sur « dernier geste », et les bornes « ab » et « t » libres ; « v » et « av » sont grises. La fiche de la structure : « Cadre affiché », « 1 : Plan : clic » ; sous « Ce cadre traite la valeur changée de », « quitter (cadre 4) », « x » et « y », décochées ; sous « Un geste de l'utilisateur », « Plan : clic », cochée, et le bouton « Attendre un geste… » ; puis la légende des bornes, qui finit par « Ce cadre ne traite aucune « valeur changée » : la valeur et la valeur d'avant ne s'y lisent pas ».](docs/gestes.png)

**Une case, une branche : `DemoCases`.** Un contrôle de cotes, dans une vue web. Le relevé, un tableur, se règle case par case ; à droite, les verdicts, un tableur qu'on lit. Une mesure tapée, et son cadre ne contrôle de nouveau que la ligne `L` : la dernière colonne compte les contrôles de chaque ligne, et seule celle-là avance. La case choisie s'écrit en bas, « case choisie : mesurée, ligne 2 ». Dans l'arbre des pièces, « Carter » n'a d'abord que la branche provisoire « … » : l'ouvrir appelle « Lire une pièce », qui met ses cotes à la place, une fois.

![La fenêtre du programme DemoCases, « Contrôle de cotes ». À gauche, le relevé, un tableur de cinq cotes : la cote, sa valeur visée, sa tolérance, sa mesure ; la mesure de l'épaisseur est la case choisie. Au milieu, les verdicts : l'écart, « bonne » ou « à reprendre », et le nombre de contrôles, 2 pour l'entraxe dont on vient de taper la mesure, 1 pour les autres. À droite, l'arbre des pièces : « Carter », ouvert, montre ses trois cotes ; « Arbre » et « Bride » sont refermés. En bas, « dernier geste » : « branche ouverte : Carter » ; et le bouton « Quitter »](docs/cases.png)

**Le format 46.** Un VI qui a une structure d'événements s'écrit au format 46 : un nœud `"event"`, dont chaque cadre dit ses événements sous `"values"` — `{"event": "value", "var": "v1"}` pour la valeur changée d'une commande, avec `"last": true` pour n'en garder que le dernier ; `{"event": "closed"}` ; `{"event": "timeout"}`. Un geste s'y écrit `{"event": "click", "var": "v3"}` (ou `double`, `key`, `focus`, `blur`), sa cible sous `"var"`, `"decor"` ou `"element"`, et sans cible pour la fenêtre ; le VI prend alors le format 51, et le format 53 pour une case ou une branche (`cell`, `pick`, `open`, `fold`). Les autres VI gardent leur format. Une version antérieure dit le fichier trop récent, plutôt que de l'ouvrir sans sa structure.

## Macros et compilation conditionnelle

Une macro est un `#define` (0.25). Elle sert d'abord à choisir, à la compilation, entre deux versions d'une partie du programme : le banc réel ou sa simulation, une trace ou non, quatre voies ou huit. Elle peut aussi porter une valeur que les VI lisent, ou, macro-fonction (0.28), un bout de code que les nœuds de code et le bloc « Appeler une macro » emploient.

**Les macros du projet** se déclarent sur sa page **« Macros »**, sous « Variables globales » dans l'arborescence (ou menu du projet, « Macros »). Une ligne par entrée, dans l'ordre où le préprocesseur les lit :

| Colonne | Ce qu'on y règle |
| --- | --- |
| Active | Décochée, la macro reste sur la page, mais n'est plus définie : elle s'écrit en commentaire dans `fl_macros.h`. C'est la façon de basculer une compilation conditionnelle sans rien perdre. Un `#undef` et un `#error` se décochent de même. |
| Macro ou directive | Le nom d'une macro, en capitales, chiffres et `_`, sans chiffre au début : `SIMULATION`, `NB_VOIES`. `FL_` est réservé à Filaire, comme les noms que le C++ définit déjà (`NAN`, `EOF`…) et `T`, que le code généré emploie. Pour une macro-fonction, ses paramètres entre parenthèses ; pour une directive, son mot, `#ifdef`. |
| Valeur, corps ou condition | La valeur d'une macro : vide pour une macro seulement définie, qui se teste par `defined(…)` ; sinon une ligne, `8`, `0x10`, `2.5`, `"banc B"`, `true`, `(NB_VOIES * 2)`. Le corps d'une macro-fonction, sur une ou plusieurs lignes. Ce que teste une directive : la macro de `#ifdef`, la condition de `#if`, le message de `#error`. |
| À quoi elle sert | Reprise en commentaire au-dessus du `#define`. |
| Compilée | D'après la dernière vérification : « toujours », « jamais » (la ligne est alors grisée), « en Débogage » ou « hors Débogage ». |

« Ajouter une macro », « Ajouter une macro-fonction » et « Ajouter une directive ▾ » ajoutent à la fin ; le menu « ⋯ » d'une ligne insère dessous, entoure la ligne d'une condition (ou toute la condition qu'elle ouvre), la change en macro-fonction ou en macro simple, la monte, la descend ou la retire. Une condition se retire avec son contenu, ou seule, son contenu restant en place. Chaque modification est enregistrée aussitôt dans `macros.json`, à la racine du projet, sans passer par « Enregistrer » ni par « Annuler ». Le code les écrit dans `fl_macros.h`, que chaque VI du projet inclut après la bibliothèque d'exécution ; l'onglet « Code C++ » de la page le montre.

**Les macros d'un VI** (0.25) ont leur propre page depuis la 0.28 : clic droit sur le VI dans l'arborescence, « Macros du VI », ou ses propriétés, « Ouvrir les macros du VI ». Elles sont définies en tête de son fichier, après ses inclusions, à la suite de celles du projet : lui seul les voit, et les en-têtes qu'il inclut ne les voient pas. Elles font partie du VI : sa page modifie le VI, qui s'enregistre (Ctrl+S, depuis la page même) et s'annule (Ctrl+Z) comme pour un changement du diagramme ; fermer le VI ferme la page. Une macro du VI ne reprend pas le nom d'une macro du projet, que son `#define` redéfinirait, et un VI ne retire (`#undef`) que ses propres macros.

### Directives

Une page des macros se lit dans l'ordre, comme le préprocesseur lit `fl_macros.h` (0.28) :

| Directive | Ce qu'elle fait |
| --- | --- |
| `#ifdef SIMULATION` | les lignes qui suivent comptent si la macro est définie, jusqu'au `#else`, au `#elif` ou au `#endif` qui lui répond |
| `#ifndef SIMULATION` | de même, si elle ne l'est pas |
| `#if NB_VOIES > 4` | de même, si la condition est vraie |
| `#elif NB_VOIES > 2` | sinon, si cette condition-ci est vraie |
| `#else` | sinon |
| `#endif` | fin de la condition |
| `#undef TRACE` | la macro n'est plus définie à partir d'ici |
| `#error trop de voies` | la compilation s'arrête là, avec ce message |

Les conditions s'emboîtent (32 au plus) ; leur contenu est décalé sur la page, et dans le code (`#  define`). `#ifdef` et `#ifndef` testent aussi une macro du compilateur ou du système : `_WIN32`, `__linux__`, `__APPLE__`, et `__cplusplus` vaut 201703 ou 202002 selon la norme du projet. `FL_DEBUG` est définie avant la première ligne quand « Débogage » est coché : l'analyse lit donc la liste deux fois, sans puis avec elle, et la colonne « Compilée » dit ce qu'il en est. Un `#error` atteint dans les deux modes est une erreur ; dans un seul, un avertissement, puisque l'autre compile. Une macro définie deux fois sur un même chemin est une erreur, sauf dans deux branches d'une condition, ou après un `#undef`.

```
// banc simulé
#define SIMULATION
#ifdef SIMULATION
#  define NB_VOIES 4
#else
#  define NB_VOIES 16
#endif
#if NB_VOIES > 8
#  error trop de voies pour ce banc
#endif
```

### Macros-fonctions

Une macro-fonction (0.28) a des paramètres : `#define CARRE(x) ((x) * (x))`. Sur sa page, ses paramètres se saisissent entre ses parenthèses, séparés par des virgules ; son corps, sur une ou plusieurs lignes, Filaire écrivant les `\` de fin de ligne. Dans le corps :

- `#x` fait une chaîne du paramètre x (`TEXTE(bonjour)` donne `"bonjour"`), `a##b` colle deux morceaux en un nom (`COLLER(va, leur)` donne `valeur`) ;
- `...` en dernier paramètre rend la macro variadique : `__VA_ARGS__` désigne les arguments en plus, et `__VA_OPT__(,)` n'écrit ce qu'il entoure que s'il y en a, ce qui demande le C++20 ;
- « Instruction : do { … } while (0) » enveloppe le corps, pour que la macro s'emploie comme une instruction, suivie d'un point-virgule, même dans un `if` sans accolades ;
- un commentaire `/* … */` va partout, mais `//` n'a pas sa place dans un corps de plusieurs lignes : il emporterait tout ce qui le suit, le corps n'étant qu'une ligne une fois écrit.

```
#define ECHANGER(a, b) \
    do { \
        auto t_ = a; \
        a = b; \
        b = t_; \
    } while (0)
#define TRACER(titre, ...) do { flrt::print(titre __VA_OPT__(,) __VA_ARGS__); } while (0)
```

Elle s'emploie dans un nœud de code C++, où la complétion la propose, ou par le bloc **« Appeler une macro »**, dans la famille Constantes. Celui-ci a une entrée par paramètre (a1, a2… dans le VI enregistré) et, pour `...`, de 0 à 16 entrées (v, v2…), que règlent sa poignée, son menu ou ses propriétés. Chaque entrée reçoit ce qu'on lui câble, de tout type. Ce que rend l'appel se choisit sur la page des macros (« Son appel rend ») : par défaut, une valeur du type de la première entrée, `const int32_t plus_grand_n3 = PLUS_GRAND(a, b);` ; un type donné, flottant, entier, booléen ou chaîne ; rien, et le bloc est une instruction, `TRACER(titre, x);`. Une instruction ne rend jamais rien. Un argument dont une virgule n'est pas entre parenthèses (`std::array<int32_t, 2>{3, 8}`) est mis entre parenthèses, pour rester un seul argument.

**La norme du C++** d'un projet (0.28) se choisit dans son menu (« Norme du C++ ») ou dans les propriétés de sa page des macros : C++17, par défaut, ou C++20. `project.json` ne la nomme que pour le C++20 (`"standard": "c++20"`). Elle passe au compilateur (`-std=c++20`, `/std:c++20`) et au `CMakeLists.txt` ; MSVC reçoit son préprocesseur conforme (`/Zc:preprocessor`) dès qu'une macro est variadique, comme pour le C++20, pour que `__VA_ARGS__` y suive la norme.

### Écrire une macro

Depuis la 0.31, la valeur d'une macro, le corps d'une macro-fonction et la condition ou le nom que teste une directive s'écrivent dans l'éditeur de code, celui du nœud de code C++ :

- **Couleurs.** Les paramètres de la macro sont en violet, en italique ; les autres macros du projet et du VI en vert, en gras ; ce que définissent le compilateur et Filaire (`FL_DEBUG`, `__LINE__`, `_WIN32`…) en orange, comme les directives. Les mots du langage, les types, les nombres, les chaînes et les commentaires ont la couleur qu'ils ont dans l'onglet « Code C++ ».
- **Complétion.** Elle s'ouvre dès la deuxième lettre d'un nom, ou par Ctrl+Espace : les paramètres d'abord, puis les macros du projet et du VI (avec leur valeur ou leurs paramètres), celles du compilateur et de Filaire, les mots du C++ et les fonctions de sa bibliothèque. Une macro-fonction vient avec ses parenthèses, le curseur entre elles ; une bulle rappelle alors ses paramètres.
- **Contrôles.** Sous le champ, à mesure qu'on écrit : les fautes, qui empêcheraient la compilation (une parenthèse ou un crochet sans leur jumeau, une chaîne ou un commentaire qui ne se ferment pas, `__VA_ARGS__` hors d'une macro variadique, un `##` au bord du corps, une macro appelée avec trop ou trop peu d'arguments) ; les pièges, qui compilent mais calculent autre chose que ce qu'on croit, chacun avec l'exemple qui le montre (« entourez x de parenthèses, (x) : CARRE(a + 1) donnerait a + 1 * a + 1 », « entourez le corps de parenthèses : 2 * DOUBLE(x) donnerait 2 * x + x », un « ; » au bout d'une valeur, un `break` ou un `continue` hors d'une boucle, un `return` dans une instruction, un paramètre qui ne sert pas) ; les remarques (un paramètre évalué deux fois, qu'un argument comme `i++` ferait deux fois ; un nom en capitales qui ressemble à celui d'une macro : « vouliez-vous dire NB_VOIES ? »). Une condition de `#if` ne prend que des entiers et des opérateurs de comparaison et de logique ; un nom qu'aucune macro ne définit y vaut 0, ce qui est dit aussi. Un clic sur une remarque sélectionne l'endroit du texte.
- **Essai.** Sous le corps d'une macro-fonction, un appel à écrire (par défaut, ses paramètres eux-mêmes : `CARRE(x)`), et ce qu'il devient. L'expansion suit les règles du préprocesseur : les macros que nomme le corps se déplient à leur tour, `#x` et `a##b` aussi, `__VA_ARGS__` et `__VA_OPT__`, et chaque macro voit les définitions écrites avant elle, sur la page du projet puis sur celle du VI, selon les directives qui l'entourent. « Débogage » lit les macros comme en mode Débogage, `FL_DEBUG` défini : `TRACE(m)`, vide hors Débogage, y devient `std::puts(m)`. Un appel faux dit pourquoi : « CARRE attend 1 argument, et en reçoit 2 ».
- **Valeur dépliée.** Une macro simple qui en nomme d'autres montre, sous sa valeur, ce qu'elle devient une fois dépliée : `SEUIL * 2` se lit « Dépliée : 4 * 2 ».

Ces contrôles conseillent : ce qui est écrit s'enregistre, faute ou non. Ce qui empêche de compiler reste signalé dans l'onglet Erreurs par la vérification du projet, comme en 0.28, et le compilateur a le dernier mot.

### Compilation conditionnelle dans un VI

**La compilation conditionnelle** d'un diagramme passe par la structure de désactivation : son état « Selon une condition » retient le cadre Actif quand la condition est vraie, le cadre Inactif sinon. Les deux cadres sont générés, entre `#if` et `#else` ; un cadre vide n'écrit rien.

| Condition | Directive générée |
| --- | --- |
| `defined(SIMULATION)`, ou `defined SIMULATION` | `#ifdef SIMULATION` |
| `!defined(TRACE)` | `#ifndef TRACE` |
| `NB_VOIES > 4 && defined(BANC_B)` | `#if NB_VOIES > 4 && defined(BANC_B)` |
| la même, quand seul le cadre Inactif a du code | `#if !(NB_VOIES > 4 && defined(BANC_B))` |

Une condition se lit comme le préprocesseur la lit : `defined`, `!`, `&&`, `||`, les comparaisons, `+ - * / %`, des parenthèses, des entiers en décimal, en hexadécimal (`0x…`), en binaire (`0b…`) ou en octal (`017`), `true` et `false`. Une macro y vaut sa valeur, développée si elle en cite d'autres ; une macro qui n'est pas définie vaut 0 ; une macro-fonction n'y a pas de valeur, mais `defined(CARRE)` se teste. `FL_DEBUG` est définie quand « Débogage » est coché : `defined(FL_DEBUG) || defined(BAVARD)` est une condition comme une autre. Elle se lit au bout des macros du projet et du VI, dans les deux modes.

Pour la poser (0.28) : « #ifdef », « #ifndef » ou « #if » dans le menu de pose, parmi les structures, ou « Placer dans › #ifdef… » sur une sélection ; pour #ifdef et #ifndef, la boîte ne demande que la macro testée. Ou, comme en 0.25, menu de la structure, « Activer selon une condition (#if)… », ou l'état « Selon une condition » dans ses propriétés. La pastille de la légende montre ensuite la directive (`#ifdef SIMULATION`) ; un clic dessus rouvre la condition, que les propriétés montrent aussi, avec ce qu'elle vaut en ce moment. Le cadre qu'elle écarte est hachuré, d'après les macros du projet et du VI et la case « Débogage » : décocher une macro sur sa page change le hachurage du VI.

**Valeur d'une macro**, dans la famille Constantes, lit la valeur d'une macro dans le diagramme : un entier (ou une expression entière, `(NB_VOIES * 2)`), un flottant, une chaîne entre guillemets ou un booléen. Sa sortie a le type de cette valeur. Le chevron du nœud, son double-clic ou ses propriétés choisissent la macro ; le C++ l'écrit telle quelle, `(NB_VOIES)`, ou `std::string(NOM)` pour une chaîne. Depuis la 0.28, sa valeur peut changer avec le mode Débogage, pas son type ; et elle doit être définie dans les deux modes.

Ce que l'analyse refuse, chaque fois avec un message : un nom mal formé, une valeur sur deux lignes ou finie par `\`, une macro définie deux fois sur un même chemin, une condition vide ou qui ne se lit pas, une macro sans valeur dans un calcul (`SIMULATION > 1`), une macro-fonction dans une condition, une macro qui se cite elle-même, un calcul qui dépasse les entiers de 64 bits, une division par zéro, une « Valeur d'une macro » sans macro, d'une macro inconnue, désactivée, définie dans un seul mode ou dans une branche jamais compilée, sans valeur, ou dont la valeur n'est ni un nombre, ni une chaîne, ni un booléen. Pour une macro-fonction : un paramètre sans nom, en double, réservé (`__x`, `_X`), `...` ailleurs qu'en dernier, un `#` qui ne précède pas un paramètre, un `##` au bord du corps, `__VA_ARGS__` ou `__VA_OPT__` hors d'une macro variadique, `__VA_OPT__` en C++17, un `//` dans un corps de plusieurs lignes, une ligne finie par `\`, une instruction dont le corps ne finit pas par `;`. Pour les directives : un `#else`, un `#elif` ou un `#endif` sans `#if`, un `#elif` après `#else`, un `#if` sans son `#endif`, un `#ifdef` sans nom. Une variable ou une globale qui s'écrirait en C++ comme une macro (de quelque branche que ce soit) est aussi une erreur : le `#define` la remplacerait dans le code. Dans l'onglet Erreurs, un clic sur une faute d'une ligne ouvre sa page et l'éclaire.

## Temps et erreurs

![Le projet d'exemple DemoCadence : une boucle cadencée dans le cadre « Essayer » d'une gestion d'erreur](docs/cadence.png)

### Boucle cadencée

Elle exécute son contenu, attend la fin de la période, et recommence : un relevé toutes les 100 ms, un voyant qui clignote, une consigne rafraîchie chaque seconde. Dans la palette, elle se trouve sous « Structures » ; sur le diagramme, son cadre arrondi est doublé d'un filet.

Toutes ses bornes sont à l'intérieur, en deux colonnes.

| Borne | Côté | Rôle |
| --- | --- | --- |
| `ms` | droite | **Période**, en millisecondes. La seule borne obligatoire. Un entier y est converti. |
| `N` | droite | **Nombre de tours.** Non câblée : la boucle tourne sans fin. |
| `0` | droite | **Remise à zéro** (booléen). Vraie à la fin d'un tour : le tour suivant redevient le tour 0, le temps écoulé repart de zéro, et il reste de nouveau N tours à faire. La cadence, elle, ne bouge pas. |
| carré rouge | droite | **Arrêter** (booléen). Vraie à la fin d'un tour : la boucle s'arrête sans attendre. |
| `i` | gauche | Numéro du tour, à partir de 0. |
| `t` | gauche | Instant prévu du début du tour, en millisecondes depuis le tour 0 : 0, 100, 200… pour une période de 100 ms. |
| `!` | gauche | **En retard** : vrai quand le tour précédent a duré plus que la période. |

- **Les bornes de droite se relisent à la fin de chaque tour.** Une constante y donne une valeur fixe ; une variable, lue dans la boucle, permet de changer N ou la période en cours de route : il suffit d'écrire dans la variable, de la boucle elle-même ou d'ailleurs. Un fil venu de l'extérieur y entre par un tunnel, et garde donc la valeur qu'il avait à l'entrée de la boucle.
- **Le premier tour commence tout de suite.** Chacun des suivants commence à son échéance, comptée depuis le départ et non depuis la fin du tour précédent : la durée du contenu ne décale pas la cadence, et rien ne dérive. Un tour ne commence jamais en avance.
- **Le contenu s'exécute au moins une fois**, comme celui d'une boucle While : N est lu à la fin du tour. Avec N = 3 et une période de 100 ms, les tours commencent à 0, 100 et 200 ms ; la boucle se termine à la fin du troisième, sans attendre une période de plus.
- **Si un tour dure plus que la période**, le suivant commence aussitôt, sa borne `!` est vraie, et la cadence repart de cet instant : les tours manqués ne sont pas rattrapés en rafale.
- Une période nulle ou négative : la boucle n'attend pas.
- C'est une boucle : elle accepte les registres à décalage et les tunnels indexés, comme une boucle While.

### Erreurs

Une erreur signale qu'on ne peut pas continuer comme prévu : un instrument ne répond pas, une mesure sort des limites. Elle porte un **code**, un entier au choix, et un **message**.

Deux blocs, dans la catégorie « Erreurs » de la palette, en lèvent une :

- **Lever une erreur** (code, message), toujours ;
- **Lever une erreur si** (condition, code, message), quand la condition est vraie.

Le message est obligatoire ; le code vaut 1 s'il n'est pas câblé. Une erreur **interrompt** ce qui s'exécutait, là où elle est levée : la suite du diagramme, de la boucle ou du sous-VI n'a pas lieu. Ce qui a été écrit dans une variable ou affiché avant elle le reste. Elle remonte alors, de structure en structure et de VI en VI, jusqu'à la première gestion d'erreur qui l'attrape.

Si aucune ne l'attrape, le programme s'arrête en l'affichant, avec l'endroit d'où elle vient, et rend le code de sortie 1 ; les sorties du VI principal ne sont pas affichées :

```
Erreur 2 : tension hors limites (VI « Main », bloc n16)
```

Les blocs de base lèvent leurs propres erreurs, avec des codes négatifs : −1 pour une exception C++ (d'un bloc du projet ou d'un nœud de code), −2 quand il n'y a plus rien à lire au clavier, −3 pour un fichier ou un dossier, −4 pour une valeur hors limites (une date, un nom de variable d'environnement), −5 pour des dimensions de vecteurs ou de matrices qui ne s'accordent pas, −6 pour une matrice singulière ou un vecteur nul. Les codes positifs restent les vôtres.

### Gestion d'erreur

Une structure à trois cadres, dont un seul est visible à la fois ; les flèches ◂ ▸ de sa légende passent de l'un à l'autre. Son trait de gauche est épais.

| Cadre | Quand il s'exécute |
| --- | --- |
| **Essayer** | Toujours, en premier. C'est là que se trouve ce qui peut échouer. |
| **En cas d'erreur** | Si une erreur est levée dans « Essayer », y compris au fond d'une boucle ou d'un sous-VI. Ses bornes `#` et `ab` donnent le code et le message de l'erreur. |
| **Dans tous les cas** | Toujours, en dernier, erreur ou non : fermer un fichier, couper une alimentation, afficher un bilan. |

- **L'erreur attrapée s'arrête là.** Après « En cas d'erreur » puis « Dans tous les cas », l'exécution continue à la suite de la structure, comme si rien ne s'était passé.
- **Un cadre « En cas d'erreur » vide n'attrape rien.** « Dans tous les cas » s'exécute, puis l'erreur reprend son chemin vers la gestion d'erreur qui entoure celle-ci, à défaut vers la fin du programme. C'est ce qu'il faut pour seulement remettre les choses en ordre, sans traiter l'erreur ici. Un commentaire ne compte pas comme un contenu.
- **Relancer.** La borne `↑`, en bas à droite du cadre « En cas d'erreur » : vraie à la fin du cadre, l'erreur reprend son chemin de la même façon, après « Dans tous les cas ». Câblez-y une comparaison sur le code pour ne garder que les erreurs que vous savez traiter. Câblez-y Faux pour attraper une erreur sans rien en faire.
- Une erreur levée dans « En cas d'erreur » ou dans « Dans tous les cas » remplace la première : c'est elle qui continue.
- **Tunnels.** Un tunnel d'entrée se lit des trois cadres. Un tunnel de sortie reçoit sa valeur de « Essayer » quand tout se passe bien, de « En cas d'erreur » quand une erreur est attrapée : il se câble dans les deux, et « Dans tous les cas » n'y touche pas. Les trois cadres ne se relient pas entre eux par un fil : ce qu'ils partagent passe par un tunnel d'entrée, ou par une variable.
- Les bornes `#`, `ab` et `↑` n'existent que dans le cadre « En cas d'erreur ».

Le projet d'exemple `DemoCadence` relève une tension à chaque période, dans une boucle cadencée placée dans le cadre « Essayer ». La tension simulée monte de 50 mV par tour ; passé la limite, « Lever une erreur si » interrompt la série. « En cas d'erreur » affiche le message, « Dans tous les cas » coupe l'alimentation :

```
DemoCadence                          DemoCadence --limite_V=6 --mesures=3
5                                    5
5.05                                 5.05
5.1                                  5.1
5.15                                 Alimentation coupée
5.2                                  mesures conformes = 3
5.25
Arrêt : tension hors limites
Alimentation coupée
mesures conformes = 5
```

## Tâches : exécuter en même temps

Une **tâche** (0.29) est une structure à un seul cadre, dans la famille Structures du menu de pose (groupe Exécution) ; deux traits à gauche la distinguent sur le diagramme. Son contenu s'exécute dans un fil d'exécution à lui, en même temps que le reste du diagramme : deux voies d'un banc relevées ensemble, une acquisition pendant que le VI affiche, un calcul long sur un autre cœur, une surveillance qui tourne jusqu'à ce qu'un drapeau l'arrête. Elle se pose depuis le menu de pose, ou autour d'une sélection : clic droit, « Placer dans › Une tâche ».

- **Elle part dès que ce qu'elle reçoit est prêt**, avant tout autre bloc prêt au même moment : sa place sur la feuille ne la retarde pas. Ce qui entre par un tunnel d'entrée y est pris à ce moment-là : le VI peut écrire ensuite la variable d'où venait la valeur, la tâche garde celle de son départ.
- **On l'attend pour lire ce qu'elle rend.** Un tunnel de sortie se câble à l'intérieur ; ce qui le lit dehors attend que la tâche ait fini, juste avant de s'exécuter. Le reste du diagramme n'attend pas.
- **On l'attend aussi à la fin du cadre qui la contient** : à la fin du VI, d'un tour de boucle, d'un cas, d'un cadre de séquence. Une tâche ne survit pas à son cadre : posée dans une boucle, elle part à chaque tour, et chaque tour l'attend. Pour qu'une tâche tourne pendant toute une boucle, posez-la à côté de la boucle, pas dedans.
- **Une erreur levée dans une tâche** l'arrête, et reprend son chemin quand on l'attend : une gestion d'erreur autour de la tâche l'attrape, comme si elle venait d'un bloc ordinaire. Si le cadre qui contient la tâche est lui-même interrompu par une erreur, il attend quand même la tâche avant de laisser l'erreur continuer : une tâche n'est jamais abandonnée en cours de route. Pour l'interrompre de l'extérieur, câblez un jeton d'arrêt sur sa borne ■ (0.33, voir « Synchronisation ») ; sans lui, une tâche qui attend un drapeau que personne ne lèvera fait attendre le programme (le bouton Arrêter de l'éditeur l'arrête tout entier).
- **Les variables partagées.** Une variable lue ou écrite par une tâche, et par autre chose qui peut s'exécuter en même temps (le reste du VI, une autre tâche), dont l'un des deux l'écrit, est *partagée* : chaque lecture en prend une copie et chaque écriture la remplace, sous un verrou. Une valeur, une chaîne ou un tableau ne se lit donc jamais à moitié écrit, et une tâche qui attend qu'un drapeau change le voit changer. Une globale est partagée dès qu'une tâche y touche, elle-même ou par un sous-VI qu'elle appelle, de près ou de loin, et que le projet l'écrit quelque part ; partout où elle est lue ou écrite, alors, c'est sous le verrou. Les propriétés de la variable le disent.
- **Ce que le verrou ne protège pas** : lire puis écrire, `compteur = compteur + 1`, font deux accès. Une autre tâche peut écrire entre les deux, et son écriture se perd. L'analyse le signale quand deux tâches écrivent une même variable et que l'une d'elles la lit puis l'écrit. Une section exclusive (0.33) garde la lecture et l'écriture ensemble ; une file d'attente fait passer des valeurs d'une tâche à l'autre sans les perdre.
- **Ce qui est refusé** : un registre qui travaille sur une variable partagée, qui la lirait et l'écrirait sans passer par son verrou (un registre ordinaire, que la lecture de la variable initialise, fait l'affaire) ; les nœuds d'arguments d'un VI variadique dans une tâche (lisez les arguments avant, et faites-les entrer par un tunnel) ; un tunnel indexé ou un registre à décalage sur une tâche, qui n'est pas une boucle.
- **La console**, la saisie au clavier, l'environnement, l'heure locale et le hasard sont gardés de même : deux tâches qui affichent écrivent chacune des lignes entières, et une demande garde la saisie jusqu'à sa réponse, si bien que deux tâches qui demandent en même temps ne se prennent pas leurs réponses.
- **Son nom** (0.34) se saisit dans ses propriétés. Il se lit sur son onglet, « Tâche Acquisition », et la désigne si le programme se bloque (voir « Quand le programme se bloque ») ; sans nom, c'est son repère sur le diagramme qui la désigne.

Le projet d'exemple `DemoTaches` relève deux voies d'un banc en même temps, chacune dans sa tâche : N mesures, une par période, réunies dans un tableau dont la tâche rend la moyenne. Le VI affiche un message pendant le relevé, puis écrit chaque moyenne quand sa tâche a fini. Avec cinq mesures toutes les 40 ms, le programme dure un peu plus de 200 ms, et non 400 :

```
DemoTaches                           DemoTaches --mesures=10 --periode_ms=10
Relevé des deux voies en cours…      Relevé des deux voies en cours…
tension moyenne (V) = 5.02           tension moyenne (V) = 5.045
courant moyen (A) = 0.124            courant moyen (A) = 0.129
```

### Boucle For aux tours parallèles

Une boucle For (0.34) peut exécuter ses tours **en même temps** : dans ses propriétés, la case « En parallèle », ou un clic droit sur son bord, « Exécuter les tours en parallèle ». Elle se dessine alors comme une pile de feuilles, deux bords de plus en bas et à droite, et son onglet dit « Boucle For, tours parallèles ». Là où une tâche exécute une partie du diagramme à côté du reste, la boucle parallèle exécute la même chose plusieurs fois à la fois : une mesure sur chacune des huit voies d'un banc, un calcul lourd sur chaque élément d'un tableau.

- **Les fils d'exécution** se règlent dans ses propriétés. « Autant que de cœurs du processeur » convient à des calculs ; « Un par tour », à des tours qui attendent (un instrument, une durée), qui se font alors tous ensemble ; « Un nombre choisi » borne le nombre de tours à la fois, de 1 à 64 : avec 2, huit tours de 100 ms durent 400 ms. Jamais plus de 64 fils à la fois. Le fil qui exécute la boucle prend sa part des tours ; chaque fil prend le premier tour qui n'est pas commencé.
- **Les tunnels.** Un tunnel d'entrée, indexé ou non, se lit comme d'habitude : les tours le lisent, aucun ne l'écrit. Un tunnel de sortie **indexé** range la valeur de chaque tour à la place de ce tour : le tableau est dans l'ordre des tours, quel que soit l'ordre où ils finissent. Un tunnel de sortie ordinaire garde la valeur du **dernier tour**, N − 1, comme une boucle ordinaire. N libre, la boucle fait autant de tours que le plus court des tableaux indexés.
- **Pas de registre à décalage** : un tour n'attend pas la fin du précédent, et l'analyse refuse le registre. Une somme se fait après la boucle, sur le tableau d'un tunnel indexé (« Somme des éléments », « Maximum »…), ou dans la boucle par un compteur atomique.
- **Une variable écrite dans la boucle est partagée entre ses tours** : chaque lecture et chaque écriture passent par le verrou des variables partagées, comme entre des tâches. L'analyse prévient, parce que les tours l'écrivent dans un ordre qui change d'une exécution à l'autre ; elle ne dit rien quand la lecture et l'écriture sont dans une même section exclusive, où `total = total + x` forme un tout. Pour une valeur propre à chaque tour, un fil suffit : rien n'est partagé.
- **L'ordre.** Les tours s'exécutent dans un ordre qui change : huit « Afficher » écrivent huit lignes entières, dans le désordre. Ce qui doit se suivre se fait après la boucle.
- **Une erreur levée par un tour** empêche d'en commencer d'autres ; la boucle attend ceux qui sont en cours, puis l'erreur reprend son chemin (celle du tour de plus petit numéro, si plusieurs en ont levé une). Une gestion d'erreur autour de la boucle l'attrape.
- **Dans une tâche à jeton d'arrêt**, les fils de la boucle ont ce jeton : leurs attentes tournent court, leurs boucles While et cadencées s'arrêtent. La boucle For elle-même fait tous ses tours : « Arrêt demandé ? » permet à un tour de ne rien faire.
- **Une boucle parallèle dans une boucle parallèle** : réglée sur « autant que de cœurs », la boucle intérieure fait ses tours l'un après l'autre, dans le fil du tour qui l'exécute (les cœurs sont déjà pris) ; avec « un par tour » ou un nombre, elle a ses propres fils.
- **Ce qui est refusé** : la boucle dans une section exclusive (la section attendrait ses tours en tenant un verrou qu'ils peuvent attendre) ; les nœuds d'arguments d'un VI variadique dans la boucle.
- Pour des tours très courts (quelques additions), lancer des fils coûte plus que le calcul : la boucle ordinaire va plus vite. La boucle parallèle sert quand un tour dure : au moins quelques dizaines de microsecondes de calcul, ou une attente.

Le projet d'exemple `DemoParallele` mesure huit voies en même temps, un fil par tour. Chaque mesure dure 150 ms ; le tunnel indexé rend les mesures dans l'ordre des voies, et un compteur atomique compte celles qui sortent de la tolérance :

```
DemoParallele
mesures = [0, 1.28843537447538, 1.97089945997692, 1.72641873329775, 0.66997630031181, -0.70156645537924, -1.74315154482718, -1.96490522524867]
hors tolérance = 4
durée totale (ms) = 150
```

Huit mesures de 150 ms : 150 ms, et non 1,2 s. `DemoParallele --voies=16 --duree_d_une_mesure_ms=50` en fait seize en 50 ms.

## Synchronisation : files d'attente, verrous, arrêt

Les tâches de la 0.29 s'exécutent en même temps ; la famille **Synchronisation** (0.33) les fait travailler ensemble : se passer des valeurs, s'attendre, se partager une ressource, s'arrêter. Ses objets sont des *références* : on les obtient une fois, et le fil qui en sort, ses branches, la variable où on le range, l'entrée d'un sous-VI qui le reçoit désignent tous le même objet. Leur fil est un trait double fin, de la couleur de son type : vert sombre pour une file d'attente, ocre pour un notificateur, brun pour un verrou, olive pour un verrou lecteurs-écrivain, bleu ardoise pour un sémaphore, violet pour une barrière, prune pour un compteur atomique, rouge pour un jeton d'arrêt.

- **Obtenir.** Chaque objet se crée par un bloc « Obtenir » : une file d'attente, un notificateur, un verrou, un verrou lecteurs-écrivain, un sémaphore, une barrière, un compteur atomique, un jeton d'arrêt. Son entrée « nom » est facultative. Sans nom, « Obtenir » crée un objet nouveau, qui passe par un fil ou une variable ; avec un nom, il rend l'objet de ce nom s'il existe, n'importe où dans le programme, et le crée sinon. Un objet nommé vit jusqu'à la fin du programme : un sous-VI d'initialisation peut créer la file « mesures », un autre la retrouver plus tard, sans fil. Un clic droit sur une broche qui attend une référence propose le bloc « Obtenir » qui la crée, posé et câblé.
- **Chaque bloc rend sa référence** par une sortie qui la recopie : enchaîner les blocs d'un même objet par ce fil fixe l'ordre de leurs opérations, comme le fil d'erreur de LabVIEW.
- **Les délais.** Les blocs qui attendent ont une entrée « délai (ms) » : −1 par défaut, sans fin ; 0, sans attendre ; et une sortie « délai dépassé ? ». Dans une tâche priée de s'arrêter, l'attente tourne court et rend « délai dépassé ».
- **Les erreurs** de synchronisation ont le code −8, et nomment l'objet, le VI et le bloc : un objet qui n'a pas été obtenu, une file fermée où l'on dépose, un verrou rendu par qui ne le tient pas, un sémaphore libéré au-delà de ses places, un nom déjà pris par une file d'un autre type. Un programme qui se bloque lève une erreur de code −9 (0.34, voir « Quand le programme se bloque »).
- **Une référence ne va que là où on l'attend** : sur les blocs de la famille, dans une variable, une globale (qui ne peut pas être une constante), une entrée ou une sortie de sous-VI, par un tunnel. Ni « Afficher », ni « Sélectionner », ni un tableau : l'analyse le dit.

### Files d'attente

« Obtenir une file d'attente » prend sur « élément (type) » une valeur dont seule la nature compte : une constante 0 pour une file de flottants, une chaîne vide pour une file de chaînes, un tableau pour une file de tableaux. « taille maximale » borne le nombre d'éléments (0, sans limite) : une file pleine fait attendre qui dépose. « Déposer dans la file » ajoute à la fin, « Déposer en tête de la file » devant tout le reste, pour un message urgent. « Retirer de la file » rend l'élément de tête, en attendant qu'il y en ait un ; « Consulter la file » le rend sans le retirer. « État de la file » dit le nombre d'éléments et si elle est fermée ; « Vider la file » rend d'un coup tout ce qu'elle contient. « Fermer la file » : on n'y dépose plus rien, ce qui y reste se retire encore, puis « Retirer » rend « fermée ? » vrai, sans attendre. C'est ainsi que le consommateur apprend qu'il peut s'arrêter :

```
Producteur (une tâche)                    Consommateur (une autre tâche)
  boucle : mesurer, Déposer dans la file    boucle While : Retirer de la file
  après la boucle : Fermer la file            « fermée ? » sur la condition d'arrêt
```

### Notificateurs

Un notificateur garde la dernière valeur envoyée et réveille toutes les tâches qui l'attendent : c'est une diffusion, quand une file donne chaque élément à un seul consommateur. « Attendre une notification » rend tout de suite une notification arrivée depuis la dernière que cette tâche a reçue, sinon attend la suivante ; « ignorer la précédente ? » vrai ne compte que celles qui arrivent pendant l'attente. Chaque tâche reçoit une notification une fois : une seconde envoyée avant qu'elle l'ait lue la remplace. « Dernière notification » la lit sans attendre, et dit si une notification a déjà été envoyée.

### Verrous, sémaphores, barrières

- **Un verrou** (mutex) n'est tenu que par une tâche à la fois : « Verrouiller » attend qu'il soit libre, au plus le délai ; « Déverrouiller » le rend. Il est récursif : la tâche qui le tient peut le reprendre, et le rend autant de fois. Seule elle peut le rendre ; une tâche qui finit en le tenant le rend d'elle-même, ce qui évite qu'un oubli bloque les autres pour toujours. Plutôt que Verrouiller et Déverrouiller, une section exclusive à laquelle on câble le verrou le prend et le rend toujours, même sur une erreur.
- **Un sémaphore** compte des places : « Acquérir une place » en prend une, en attendant qu'il y en ait une de libre ; « Libérer une place » en rend une. Deux alimentations pour quatre tâches : un sémaphore de deux places. Il n'a pas de propriétaire : n'importe quelle tâche peut libérer une place, ce qui en fait aussi un signal d'une tâche à l'autre (zéro place libre au départ, « libres au départ » à 0). Libérer au-delà de ses places est une erreur.
- **Une barrière** réunit un nombre de participants : chacun attend à « Attendre à la barrière » que tous y soient, puis tous repartent ensemble, et la barrière sert au passage suivant. « dernier arrivé ? » est vrai pour un seul, celui qui fait repartir les autres : de quoi faire une fois ce qui est commun. Pour lancer au même instant les mesures de plusieurs tâches.

### Verrous lecteurs-écrivain

Un verrou ordinaire ne laisse entrer qu'une tâche, même quand toutes ne font que lire. Un **verrou lecteurs-écrivain** (0.34) distingue : plusieurs tâches le tiennent en même temps **pour lire**, une seule **pour écrire**, et alors sans aucun lecteur. Pour une donnée lue souvent et changée rarement : les réglages d'un banc, une table d'étalonnage que dix tâches consultent et qu'une seule met à jour.

- **Sur une section exclusive**, c'est la façon recommandée : câblé sur son cadenas, il en fait une section d'écriture ; ses propriétés ont alors un réglage « Accès », pour écrire ou pour lire, et son onglet dit « Section de lecture » ou « Section d'écriture ». La section le prend et le rend d'elle-même, même sur une erreur.
- **Par les blocs** : « Verrou lecteurs-écrivain » le crée ; « Verrouiller pour lire », « Verrouiller pour écrire », avec un délai, et « Rendre la lecture ou l'écriture », une fois par prise.
- **Un écrivain qui attend passe avant les lecteurs qui arrivent** : une suite ininterrompue de lectures ne le fait pas attendre sans fin. Les lecteurs déjà entrés finissent.
- **Il se reprend** : qui le tient pour écrire peut le reprendre pour écrire ou pour lire ; qui le tient pour lire, pour lire encore. Une tâche qui finit en le tenant le rend d'elle-même.
- **Un lecteur ne devient pas écrivain.** Demander l'écriture en tenant la lecture lève une erreur (code −8) tout de suite : deux lecteurs qui le feraient s'attendraient l'un l'autre pour toujours. Rendez la lecture, puis demandez l'écriture ; ce qui a été lu peut avoir changé entre-temps, relisez-le.
- **Dans une section de lecture, n'écrivez pas** ce que le verrou protège : d'autres tâches y sont en même temps. L'analyse signale une écriture de variable posée dans une section de lecture.

### Compteurs atomiques

Un **compteur atomique** (0.34) est un entier que plusieurs tâches changent sans verrou et sans rien perdre : chaque opération se fait d'un seul tenant, là où `compteur = compteur + 1` sur une variable partagée demande une section exclusive. « Obtenir un compteur » le crée, avec sa valeur initiale et, s'il en a un, son nom.

- **Ajouter au compteur** : le pas, 1 par défaut, négatif pour retrancher. Rend la valeur après l'ajout et celle d'avant : de quoi numéroter, chaque tâche recevant une valeur d'avant différente.
- **Valeur du compteur** et **Écrire le compteur**, qui rend la valeur d'avant : écrire 0 relève un compte sans rien en perdre.
- **Remplacer si égal** : écrit la nouvelle valeur si le compteur vaut la valeur attendue, et dit s'il l'a fait. Entre plusieurs tâches, une seule réussit : de quoi n'agir qu'une fois (0 devient 1 pour la première seulement), ou ne changer un état que s'il n'a pas bougé depuis qu'on l'a lu.
- **Garder le plus grand**, **Garder le plus petit** : le compteur prend la valeur si elle le dépasse. Le pic d'une mesure relevée par plusieurs tâches.
- **Attendre le compteur (au moins)** attend qu'il vaille au moins le seuil, **Attendre le compteur (au plus)** qu'il y retombe, avec un délai : le diagramme attend que quatre tâches se soient dites prêtes, ou que plus rien ne soit en cours (chaque tâche ajoute 1 en commençant, retranche 1 en finissant). Dans une tâche priée de s'arrêter, l'attente tourne court.
- Il déborde comme un entier : après 2147483647 vient −2147483648. Sans tâche, c'est un entier ordinaire, et une attente que rien ne peut satisfaire dure son délai, ou lève une erreur si elle est sans fin.

### Arrêter une tâche

Une tâche a une borne ■ en haut à gauche, facultative, où se câble un jeton d'arrêt (« Obtenir un jeton d'arrêt »). « Demander l'arrêt » sur ce jeton arrête proprement toutes les tâches qui l'ont reçu :

- leurs boucles While et cadencées finissent le tour en cours, puis s'arrêtent, même celles d'un sous-VI qu'elles appellent ; une boucle cadencée n'attend pas la fin de sa période ;
- leurs attentes tournent court : « Attendre », une file, un notificateur, un verrou, un sémaphore, une barrière ;
- le reste de leur cadre s'exécute : ce qui suit la boucle ferme ce qui doit l'être (une file, un instrument) ;
- « Arrêt demandé ? » le dit, pour arrêter une boucle For ou une attente faite à la main.

Non câblée, la borne donne à la tâche le jeton de celle qui la lance : une tâche lancée depuis une tâche s'arrête avec elle. Hors de toute tâche, « Arrêt demandé ? » est toujours faux. Un même jeton se câble sur plusieurs tâches ; avec un nom, il se retrouve aussi dans un sous-VI. Un projet qui n'emploie pas de jeton d'arrêt n'en paie rien : ses boucles se génèrent comme avant.

### Section exclusive

Une section exclusive (dans la famille Structures, groupe Exécution, ou autour d'une sélection : « Placer dans › Une section exclusive ») exécute son contenu sous un verrou : deux sections sous le même verrou ne s'exécutent jamais en même temps. Un second bord la distingue, et un cadenas marque sa borne de verrou. Le verrou est rendu à la fin de la section, même quand une erreur l'interrompt.

- **Sans rien sur sa borne**, c'est le verrou des variables partagées : aucune autre tâche ne lit ni n'écrit une variable partagée pendant la section. `compteur = compteur + 1` y forme un tout, que rien ne coupe, et l'analyse ne signale plus de mise à jour perdue quand toutes les mises à jour de la variable sont dans de telles sections. Deux variables écrites ensemble y restent cohérentes pour qui les lit ensemble, dans une autre section.
- **Avec un verrou câblé**, la section n'exclut que les sections et les « Verrouiller » de ce verrou : deux ressources différentes, deux verrous, et deux tâches qui ne s'attendent pas pour rien.
- **Avec un sémaphore câblé**, elle y tient une place le temps de s'exécuter : pas plus de tâches qu'il n'a de places à la fois dans les sections de ce sémaphore.
- **Avec un verrou lecteurs-écrivain câblé** (0.34), elle le tient pour écrire, seule, ou pour lire, avec d'autres sections de lecture : le réglage « Accès » de ses propriétés. Son onglet devient « Section d'écriture » ou « Section de lecture ».
- **Sur son cadenas**, un clic droit propose d'obtenir un verrou, un verrou lecteurs-écrivain ou un sémaphore : le bloc se pose, câblé.
- **Gardez-la courte.** Sous le verrou commun, une attente bloque toutes les tâches qui touchent à une variable partagée : l'analyse signale un bloc qui peut attendre longtemps (« Attendre », une file, une demande au clavier…) dans une telle section. Une tâche ne se lance pas depuis une section exclusive : la section l'attendrait à sa fin, en tenant un verrou que la tâche peut attendre elle aussi ; une boucle For aux tours parallèles non plus.
- La section attend son verrou sans délai, et ne tourne pas court sur une demande d'arrêt : elle s'exécute entière, ou ne commence pas.

Dans le C++, une section est un bloc qui tient son verrou du début à la fin :

```cpp
// Section exclusive [b4]
{
    const flrt::Guard section_b4(flrt::Lock::Shared, "VI « Main », section exclusive b4");   // les variables partagées attendent la fin de la section
    const double somme_b4r1 = flrt::shared_get(somme);
    ...
    flrt::shared_set(somme, add_b4a);
}
```

Le projet d'exemple `DemoSynchro` réunit tout cela. Trois tâches : l'acquisition dépose une mesure par période dans la file « mesures » ; le traitement les en retire et met à jour, dans une section exclusive, la somme et le nombre des mesures ; l'affichage lit les deux, dans une autre section, toutes les 200 ms. Au bout de la durée choisie, le VI demande l'arrêt : l'acquisition et l'affichage finissent leur tour, l'acquisition ferme la file, le traitement retire ce qui y reste, puis s'arrête. Aucune mesure ne se perd :

```
DemoSynchro
0 mesures traitées, somme 0.00
10 mesures traitées, somme 13.20
20 mesures traitées, somme 17.24
31 mesures traitées, somme 0.12
mesures traitées = 31
moyenne = 0.00379203523345856
```

Le nombre de lignes et de mesures dépend du moment où chaque tâche part : la moyenne, elle, est toujours celle des mesures déposées.

### Quand le programme se bloque

Des tâches qui s'attendent peuvent s'attendre pour toujours. Depuis la 0.34, un programme qui se bloque **le dit**, au lieu de rester là sans rien écrire : les attentes en cause lèvent une erreur de **code −9**, dont le message dit qui attend quoi, et où. Deux cas.

**L'interblocage.** Deux tâches prennent deux verrous dans des ordres contraires : la première tient A et demande B, la seconde tient B et demande A. Au moment où la seconde demande ferme le cercle, les deux reçoivent l'erreur :

```
Erreur -9 : interblocage : la tâche « une » attend le verrou « B » (VI « Main », section exclusive T1s2), que tient la tâche « deux » ;
la tâche « deux » attend le verrou « A » (VI « Main », section exclusive T2s2), que tient la tâche « une »
```

Le cercle peut passer par un verrou, un verrou lecteurs-écrivain, le verrou des variables partagées (une section exclusive sans rien sur son cadenas, la lecture d'une variable partagée), et par l'attente de la fin d'une tâche : un sous-VI appelé depuis une section, qui lance une tâche qui demande le verrou de la section, attend sa tâche qui l'attend. C'est alors la tâche qui reçoit l'erreur. Le remède est connu : prendre les verrous dans le même ordre partout, ou n'en tenir qu'un à la fois.

**Le blocage complet.** Plus aucun fil d'exécution du programme ne peut en réveiller un autre : tous attendent, sans délai. Le cas le plus courant est une file que personne ne ferme : le consommateur attend un élément qui ne viendra pas, et le diagramme attend sa tâche.

```
Erreur -9 : le programme est bloqué, plus rien ne peut réveiller ses fils d'exécution : le diagramme principal attend la fin de la
tâche « Traitement » ; la tâche « Traitement » attend un élément de la file d'attente « mesures » (VI « Main », bloc c3)
```

De même une barrière où il manque un participant, un sémaphore que personne ne libère, un compteur qui n'atteindra pas son seuil, une notification que personne n'enverra. Toutes les attentes de ce genre reçoivent l'erreur ; le diagramme, qui attend ses tâches, les voit alors finir.

- **L'erreur s'attrape** comme une autre : une gestion d'erreur autour de ce qui attend l'attrape, et son cadre « Dans tous les cas » ferme un instrument, coupe une alimentation. Les sections exclusives ont rendu leurs verrous en chemin. Sans rien pour l'attraper, la tâche finit, l'erreur reprend son chemin quand on l'attend, et le programme s'arrête en l'affichant.
- **Seules les attentes sans délai sont en cause** (« délai (ms) » à −1) : une attente bornée finit d'elle-même, et rend « délai dépassé ? ». Un programme où une tâche dort (« Attendre »), attend une saisie au clavier, un instrument ou une commande n'est pas bloqué : quelque chose peut encore arriver. Il en va de même d'une boucle qui relit un drapeau.
- **Nommez vos tâches et vos objets** : le message les désigne par leur nom, « la tâche « Traitement » », « la file d'attente « mesures » » ; sans nom, par leur repère sur le diagramme.
- **Si votre code C++ crée ses propres fils d'exécution** (un nœud de code, un bloc du projet) et compte sur eux pour réveiller le diagramme, le blocage complet ne les connaît pas : le programme semblerait bloqué pendant qu'ils travaillent. Appelez une fois `flrt::stall_check(false);` : seul l'interblocage reste alors cherché.
- Dans un programme sans tâche, une attente sans fin qui ne peut pas aboutir lève une erreur de code −8, comme depuis la 0.33.

## Instruments : parler à un banc de mesure

Un instrument se joint de trois façons : par un **port série** (COM3 sous Windows, /dev/ttyUSB0 ailleurs, l'USB-série compris), par le **réseau** (une connexion TCP : le port 5025 des instruments SCPI, ou celui d'un module), ou par **VISA**, s'il est installé (NI-VISA, Keysight IO Libraries, R&S VISA) : USB, GPIB, réseau. Le bouton « Instruments » de la barre d'outils ouvre une fenêtre à deux onglets.

- **La bibliothèque** range les commandes des instruments par profil : un catalogue SCPI générique, et trois instruments (le générateur FeelTech FY6900, le multimètre OWON XDM2041, l'oscilloscope Metrix DOX2040). Chaque commande dit ce qu'on en sait : générique, documentée par le constructeur, à vérifier, essayée sur l'instrument. On en règle les paramètres, puis on la pose dans le VI (le bloc qui l'envoie, une constante, un « Formater » dont les entrées sont les paramètres, pour une commande calculée à l'exécution), on la copie, ou on l'essaie dans la console. Une commande générique ou à vérifier ne se pose pas d'un clic en bloc : elle peut ne pas exister sur votre instrument. « Poser « Ouvrir l'instrument » » pose le bloc qui ouvre la session, réglé d'après le profil.
- **Vos profils** se créent, se dupliquent (d'un profil intégré, qui ne se modifie pas), s'importent et s'exportent en JSON ; « Reprendre les réglages de la console » y recopie le port, le débit et les terminaisons qui ont marché. Ils sont rangés dans le workspace, `.instruments.json`. Leur format : [docs/instruments-profils.md](docs/instruments-profils.md).
- **La console** ouvre une session depuis l'éditeur : on règle la liaison, on se connecte, on envoie des commandes et on lit le journal, en texte et en hexadécimal. Elle reste ouverte quand la fenêtre se ferme ; fermez-la avant d'exécuter un VI qui parle au même instrument par le même port. Voir [docs/instrument-console.md](docs/instrument-console.md).

Dans un VI, la famille **Instruments** du menu de pose :

| Bloc | Ce qu'il fait |
|---|---|
| Ouvrir l'instrument | Ouvre une session : liaison, ressource et réglages dans les propriétés ; une ressource câblée remplace celle des propriétés. |
| Ouvrir (réglages câblés) | La même, chaque réglage sur une entrée. |
| Fermer l'instrument | Ferme la session et toutes ses copies. |
| Session ouverte ? | Ni fermée ni rompue. |
| Vider l'entrée | Jette ce qui attend d'être lu ; avec VISA, efface l'appareil. |
| Écrire une commande | Envoie, sans attendre de réponse. |
| Interroger l'instrument | Envoie une question, rend la réponse sans sa terminaison. |
| Écrire et lire l'acquittement | Envoie, puis lit la ligne d'acquittement, même vide (le FY6900). |
| Lire une réponse | Lit la réponse suivante, sans rien envoyer. |
| Interroger (réponse binaire) | Lit un bloc binaire IEEE 488.2 : une trace d'oscilloscope. |
| Octets en nombres (famille Liaisons, groupe « Octets ») | Fait des valeurs des octets d'un bloc : i8 à u32, f32, f64. |
| Ports série, Ressources VISA | Ce que le système et VISA voient. |

Les blocs se suivent par le fil turquoise de la session : chaque bloc la rend telle qu'il l'a reçue, et l'ordre des échanges suit le fil. Une commande vient des propriétés du bloc (elle s'affiche sous son titre) ou d'un fil, qui la remplace s'il n'est pas vide ; la terminaison des commandes s'y ajoute, si elle n'y est pas déjà.

Une opération qui échoue lève une erreur de code −7 qui nomme l'instrument et la commande ; une gestion d'erreur l'attrape. Un délai dépassé laisse la session ouverte : la commande suivante attend d'abord, au plus le délai de la session, une réponse en retard, et la jette, pour qu'elle ne passe pas pour la sienne. Une liaison rompue ferme la session. Deux tâches peuvent se servir de la même session : chaque question et sa réponse se suivent. Le détail : [docs/instrument-vi.md](docs/instrument-vi.md).

Pour essayer sans matériel, le simulateur d'un multimètre SCPI, en Python, sans rien à installer : `python docs/simulateur_instrument.py` depuis le dossier de Filaire, puis le projet d'exemple **DemoInstruments**, qui l'interroge à 127.0.0.1:5025 :

```
FILAIRE,SIMULATEUR,0001,0.30
tension moyenne (V) = 3.300283
dernière erreur = 0,"No error"
points de la trace = 1000
```

## Liaisons : port série, TCP, UDP, pipes, programmes lancés

La famille **Liaisons** (0.35) parle à tout ce qui n'est pas un instrument de mesure à profil : une carte à microcontrôleur sur un port série, un appareil ou un autre programme en TCP ou en UDP, un programme de la même machine par un pipe nommé, un programme que le VI lance lui-même. Pour un instrument SCPI, la famille Instruments fait davantage (profils, acquittements, réponses en retard jetées) ; les deux se complètent.

**Une liaison.** Le port série, la connexion TCP, le pipe nommé et le programme lancé sont le même objet pour le diagramme : une **liaison**, que porte un fil bleu à trait double fin. Un bloc l'ouvre ; les blocs qui lisent et écrivent la reçoivent à gauche et la rendent à droite, et l'ordre des échanges suit ce fil ; « Fermer la liaison » la ferme. C'est une référence : copiée par un fil ou par une variable, c'est la même liaison, et la fermer ferme toutes ses copies. Elle se ferme d'elle-même quand plus rien ne s'en sert. Un clic droit sur une entrée « liaison » propose les blocs qui en ouvrent une.

| Pour parler à | Bloc qui ouvre la liaison | Ce qu'il lui faut |
|---|---|---|
| un port série (UART, USB-série) | Ouvrir un port série ; Port série (réglages câblés) | COM3, /dev/ttyUSB0 ; débit, bits, parité, stop, contrôle de flux |
| un serveur TCP | Se connecter (TCP) | une adresse (IPv4, IPv6 ou un nom) et un port |
| un pipe nommé qu'un serveur a créé | Ouvrir un pipe nommé | son nom |
| un programme | Lancer un programme | sa ligne de commande |
| un programme, sans interpréteur de commandes | Lancer avec des arguments (0.36) | le programme, et ses arguments dans un tableau de chaînes |
| une commande sur une autre machine | Connexion SSH, puis Ouvrir une liaison SSH (0.37) | l'hôte, le compte, une clé ou un mot de passe : voir « SSH » |
| des clients, côté serveur | Écouter un port (TCP) ou Créer un pipe nommé, puis Attendre un client | un port (0 : un port libre) ; un nom |

Les blocs qui s'en servent sont les mêmes pour toutes :

| Bloc | Ce qu'il fait |
|---|---|
| Écrire | Écrit les octets d'une chaîne, tels quels. |
| Écrire une ligne | Écrit le texte, suivi de la fin de ligne de ses propriétés : LF, CR LF ou CR. |
| Lire | Rend ce qui est arrivé, au plus tant d'octets, en attendant le premier. |
| Lire des octets | Rend exactement ce nombre d'octets : l'en-tête d'une trame, un bloc de taille connue. |
| Lire une ligne | Rend la ligne suivante, sans sa fin de ligne ; avec LF, un CR qui la précède part avec elle. |
| Lire jusqu'à | Rend ce qui arrive jusqu'à une marque : l'invite d'un appareil, le caractère de fin d'une trame. |
| Demander | Écrit une question, puis rend la ligne de la réponse. |
| Octets en attente, Vider l'entrée | Le nombre d'octets arrivés que rien n'a lus ; les jeter. |
| Finir l'émission | Dit à l'autre bout que plus rien ne viendra, sans fermer : un programme lancé lit la fin de son entrée. |
| Liaison ouverte ?, À propos de la liaison | Ni fermée ni rompue ; son nom, sa nature et, en TCP, ses deux bouts. |
| Fermer la liaison | Rend le port, la connexion ou les pipes au système. |

**Synchrone : le bloc attend, avec un délai.** Chaque bloc qui lit ou qui attend a une entrée « délai (ms) » : −1, sans fin, la valeur par défaut des lectures ; 0, sans attendre ; sinon, tant de millisecondes au plus. Un délai dépassé **n'est pas une erreur** : la sortie « délai dépassé ? » passe à vrai, rien n'est rendu, et rien n'est perdu, ce qui est arrivé attend la lecture suivante. La sortie « fermée ? » passe à vrai quand l'autre bout a fermé et que tout a été lu : le programme lancé a fini, le client s'est déconnecté. Une liaison ne découpe pas les messages : un port série, TCP et un pipe portent des octets à la suite, et un message peut arriver en plusieurs morceaux, ou deux d'un coup. « Lire une ligne », « Lire des octets » et « Lire jusqu'à » rendent des messages entiers ; « Lire » rend ce qui est là.

**Asynchrone : l'échange se fait pendant que le diagramme continue.** « Recevoir dans une file » lance la réception en arrière-plan et rend la main aussitôt. Ce qui arrive sur la liaison est déposé dans une file d'attente de chaînes (voir « Files d'attente »), ligne par ligne, par blocs d'une taille, ou comme cela arrive ; « Retirer de la file » le lit quand il veut, avec ou sans délai, dans le diagramme ou dans une autre tâche. Câblez-le sur la sortie « file d'attente » du bloc : il s'exécute alors après le lancement de la réception, où qu'il soit posé. Quand l'autre bout ferme, la réception finit et ferme la file : qui la lit voit « fermée ? ».

- « Recevoir dans un notificateur » ne garde que le dernier morceau reçu : pour un appareil qui parle sans cesse, et dont seule la dernière valeur compte.
- « Émettre depuis une file » fait l'inverse : ce qu'on dépose dans la file part en arrière-plan, dans l'ordre, et qui dépose n'attend pas la liaison.
- « Attendre l'arrière-plan » attend que la réception ou l'émission ait fini, et dit ce qui l'a arrêtée ; « Arrêter l'arrière-plan » l'arrête.
- Tant qu'une réception en arrière-plan dure, les blocs « Lire » de la liaison sont refusés : ils se partageraient ce qui arrive. Les blocs « Écrire » restent permis pendant une émission.
- À la fin du programme, ce qui se fait encore en arrière-plan est arrêté.

**Port série.** Le port (COM3 sous Windows ; /dev/ttyUSB0 ou /dev/ttyACM0 sous Linux) et ses réglages sont dans les propriétés d'« Ouvrir un port série » : 115200 bauds, 8 bits, sans parité, 1 bit de stop par défaut. Un port câblé remplace celui des propriétés ; « Ports série » en donne la liste. Le port est au programme seul jusqu'à sa fermeture. « Régler DTR et RTS » lève ou baisse ces lignes (la remise à zéro d'un Arduino ou d'un ESP32, le sens d'un adaptateur RS-485) ; « Lignes du port série » lit CTS, DSR, DCD et RI ; « Envoyer un break » tient la ligne d'émission à zéro. Un port série n'a pas de « fin » : l'adaptateur débranché est une erreur, pas une fermeture.

**TCP.** « Se connecter (TCP) » pour un client. Pour un serveur, « Écouter un port (TCP) » rend une **écoute** (fil indigo), et « Attendre un client » la liaison de chaque client : dans une boucle pour les servir tour à tour, ou confiée à une tâche pour en servir plusieurs à la fois. Port 0 : un port libre, que la sortie « port » rend. Adresse locale 127.0.0.1, la valeur par défaut : seuls les programmes de la machine s'y connectent ; vide : toutes les interfaces, pour être joint depuis le réseau, et le pare-feu de Windows demande alors l'autorisation. Ethernet ou Wi-Fi, c'est le système qui choisit le chemin.

**UDP.** Un **socket UDP** (fil vert) envoie et reçoit des datagrammes, sans connexion ni garantie d'arrivée : un datagramme arrive entier, ou n'arrive pas. « Envoyer un datagramme » à une adresse et un port ; « Recevoir un datagramme » le rend avec l'adresse et le port de qui l'a envoyé. Les propriétés du socket permettent la diffusion (255.255.255.255, 192.168.1.255) et le partage du port ; « Rejoindre un groupe » l'abonne à un groupe de diffusion (multicast, 239.x.x.x). IPv4 seulement.

**Pipes nommés.** Un canal local entre deux programmes de la machine, dans les deux sens. « Créer un pipe nommé » côté serveur, puis « Attendre un client » ; « Ouvrir un pipe nommé » côté client, qui attend au plus son délai que le pipe existe. Le nom « mesures » désigne `\\.\pipe\mesures` sous Windows et `/tmp/mesures` ailleurs ; un chemin complet se donne tel quel. Sous Linux et macOS, c'est une socket locale, et non une FIFO : comme le pipe nommé de Windows, elle va dans les deux sens et donne à chaque client sa conversation, ce qu'une FIFO ne fait pas.

**Programmes lancés.** « Lancer un programme » lance une commande par l'interpréteur du système (cmd.exe sous Windows, /bin/sh ailleurs) et tient son entrée et sa sortie standard, par ses pipes anonymes : « Écrire » lui parle, « Lire » l'écoute, pendant qu'il tourne. « Finir l'émission » ferme son entrée ; « Attendre la fin du programme » rend son code de sortie ; « Arrêter le programme » l'arrête. Fermer la liaison ferme ses pipes sans l'arrêter. Sa sortie d'erreur va à la console, ou rejoint sa sortie si la propriété le demande. Deux choses à savoir : bien des programmes retiennent ce qu'ils écrivent quand leur sortie est un pipe, et il faut leur donner l'option qui l'écrit aussitôt (`python -u`) ; et un programme lancé qui tourne encore quand le vôtre finit retient la console de l'éditeur jusqu'à sa propre fin : arrêtez-le, ou attendez-le.

« Lancer avec des arguments » (0.36) lance le programme **sans** l'interpréteur : il prend le programme (un chemin, ou un nom que le système cherche comme il cherche une commande) et un tableau de chaînes, dont chaque élément est un argument que le programme reçoit tel quel, quoi qu'il contienne : des espaces, des guillemets, un « & », un chemin accentué. Rien n'y est interprété, ni « > », ni « | », ni `%VARIABLE%` : c'est le bloc à prendre quand un argument vient d'une saisie ou d'un fichier. Un fichier `.bat` ou `.cmd` ne se lance pas ainsi, puisqu'il lui faut l'interpréteur.

**Octets.** Une chaîne porte des octets quelconques : c'est ce que « Lire » rend et ce qu'« Écrire » envoie. Le groupe « Octets » en fait des trames :

| Bloc | Ce qu'il fait |
|---|---|
| Extraire des octets, Octet | Un champ d'une trame ; la valeur d'un octet, de 0 à 255. |
| Octets en hexadécimal, Hexadécimal en octets | « 01 A2 FF », dans les deux sens : afficher une trame, en écrire une dans une constante. |
| Octets en nombres, Nombres en octets | i8 à u32, f32, f64, de poids faible ou de poids fort en tête. |
| Somme de contrôle | Somme ou « ou exclusif » sur 8 bits, LRC, CRC-8, CRC-8 Maxim, CRC-16 Modbus, CCITT ou XMODEM, CRC-32 : sa valeur, et ses octets prêts à suivre ceux de la trame. |

Une trame Modbus : « Hexadécimal en octets » de « 01 03 00 00 00 0A », « Somme de contrôle » (CRC-16 Modbus), « Concaténer » des deux, puis « Écrire » : il part 01 03 00 00 00 0A C5 CD. « Taille en octets », de la famille Chaîne, dit combien d'octets une chaîne contient.

**Erreurs.** Une opération qui échoue lève une erreur de code −10, qu'une gestion d'erreur attrape, et dont le message dit ce qui s'est passé :

```
Erreur -10 : connexion impossible : connexion refusée par 127.0.0.1:1 (rien n'écoute sur ce port) (VI « Main », bloc n3)
Erreur -10 : ouverture du port série impossible : le port « COM7 » n'existe pas (appareil branché ?) (VI « Main », bloc n1)
Erreur -10 : le programme « sort » ne lit plus son entrée ; la liaison est fermée (VI « Main », bloc n5)
Erreur -10 : liaison jamais ouverte : câblez la sortie d'un bloc qui en ouvre une (« Ouvrir un port série », « Se connecter »…) (VI « Main », bloc n2)
```

Une liaison rompue (le câble débranché, la connexion perdue, l'autre bout parti pendant qu'on lui écrit) se ferme : « Liaison ouverte ? » le dit. Une valeur refusée (un hexadécimal illisible, un break de 0 ms) a le code −4.

**Plusieurs tâches.** Une liaison peut servir à plusieurs tâches : lire et écrire ne se gênent pas, deux écritures passent l'une après l'autre, chacune entière, et « Demander » tient la liaison de la question à la réponse. Dans une tâche priée de s'arrêter, une attente tourne court. Fermer une liaison fait tourner court ce qui l'attendait dans une autre tâche.

**Sous Windows et ailleurs.** Les blocs sont les mêmes ; ce qui diffère tient au système :

| | Windows | Linux, macOS |
|---|---|---|
| Port série | COM3, COM12 | /dev/ttyUSB0, /dev/ttyACM0, /dev/serial/by-id/… |
| Pipe nommé « mesures » | `\\.\pipe\mesures` | `/tmp/mesures`, une socket locale |
| Programme lancé | par cmd.exe, en UTF-8 (chcp 65001) | par /bin/sh |
| « Arrêter le programme » | arrête aussi ce qu'il a lancé | SIGTERM, puis SIGKILL au second appel |
| « Finir l'émission » | sans objet sur un port série et sur un pipe nommé | sans objet sur un port série |

Le projet d'exemple **DemoLiaisons** montre les deux façons. En haut, synchrone : il lance « sort », lui écrit trois lignes, ferme son entrée, et lit les lignes triées. En bas, asynchrone : un appareil simulé, dans une tâche, écoute un port TCP libre de la machine et envoie trois mesures au client ; elles arrivent dans une file d'attente pendant que le diagramme continue.

```
triées = ["abricot", "poire", "pomme"]
code de sortie = 0
mesures = ["12.1 V", "12.4 V", "12.2 V"]
```

`DemoLiaisons --commande="sort /R"` sous Windows, `--commande="sort -r"` ailleurs, trie à l'envers.

## SSH : commandes à distance, liaison, fichiers

Le groupe **SSH** de la famille Liaisons (0.37) fait travailler le programme sur une autre machine : un Raspberry Pi, un PC de banc sous Linux, un serveur, un Windows dont le serveur OpenSSH est activé. Il y exécute une commande, y tient un dialogue, y dépose des fichiers et en reprend.

**Par le client du système.** Le programme ne parle pas le protocole SSH lui-même : il lance `ssh` et `scp`, le client OpenSSH. Windows 10 et 11 le fournissent (Paramètres, Système, Fonctionnalités facultatives : « Client OpenSSH »), Linux et macOS aussi. « SSH disponible ? » dit s'il est là, et sa version. Il est lancé sans interpréteur de commandes : l'hôte, le compte et la clé sont des arguments, que rien n'interprète. Ce que vous avez réglé pour ssh vaut donc ici : vos clés (le dossier `.ssh` de votre compte), votre agent, vos hôtes connus, et votre fichier `~/.ssh/config`, dont un alias (`Host banc`) se donne comme hôte.

| Bloc | Ce qu'il fait |
|---|---|
| Connexion SSH | Désigne l'hôte, le compte et la façon de s'y présenter. N'ouvre rien. |
| Exécuter à distance | Exécute une commande, attend sa fin, rend sa sortie, sa sortie d'erreur et son code de sortie. |
| Ouvrir une liaison SSH | Lance une commande, ou l'interpréteur du compte, et rend une liaison vers elle. |
| Envoyer un fichier (SCP) | Copie un fichier, ou un dossier, de cette machine vers l'hôte. |
| Récupérer un fichier (SCP) | Copie un fichier, ou un dossier, de l'hôte vers cette machine. |
| SSH disponible ? | Dit si le client OpenSSH est installé, et sa version. |

**La connexion.** « Connexion SSH » reçoit l'hôte (`192.168.1.20`, un nom, ou `pi@192.168.1.20`), l'utilisateur, et au besoin un mot de passe ou le fichier d'une clé. Elle rend une **connexion**, que porte un fil ardoise à trait double fin. Ce n'est pas un tuyau ouvert : c'est la description de l'hôte. Chaque bloc qui la reçoit se connecte, fait son travail, se déconnecte, et la rend à droite pour le bloc suivant ; rien n'est donc à fermer. Ses propriétés : le port, le délai de connexion (10 s), et la conduite à tenir devant la clé de l'hôte. Le port 22 et un utilisateur vide laissent à ssh ce que votre `~/.ssh/config` prévoit pour cet hôte.

**S'authentifier.**

- *Par clé*, sans mot de passe : ssh présente la clé du fichier donné en « clé » (la clé privée, sans `.pub`), sinon celles qu'il trouve seul. Il ne pose aucune question : si l'hôte n'en accepte aucune, c'est une erreur. C'est la façon à préférer. Pour la mettre en place une fois : `ssh-keygen -t ed25519` sur cette machine, puis la clé publique ajoutée au fichier `~/.ssh/authorized_keys` du compte distant.
- *Par mot de passe* : ssh ne prend un mot de passe ni sur sa ligne de commande ni sur son entrée, mais il sait le demander à un programme. Ce programme, c'est le vôtre : ssh le relance pour l'occasion, il lui rend le mot de passe et s'arrête là. Le mot de passe passe par l'environnement du seul processus ssh : il n'est écrit sur aucune ligne de commande ni dans aucun fichier. Il faut OpenSSH 8.4, ou 8.6 sous Windows : « SSH disponible ? » donne la version du vôtre, et avec un client plus ancien le bloc le dit avant de rien lancer.
- *Une clé protégée par une phrase secrète* : donnez la clé et, comme mot de passe, sa phrase.

Un mot de passe écrit en constante dans le diagramme se lit dans le fichier du VI. Préférez une clé ; à défaut, lisez le mot de passe d'un fichier, d'une variable d'environnement ou du clavier (« Demander un texte »).

**La clé de l'hôte.** À la première connexion, ssh retient la clé de l'hôte ; ensuite il refuse un hôte dont la clé a changé, ce qui protège d'une machine qui se ferait passer pour lui. C'est le réglage par défaut, « Accepter un hôte inconnu, refuser un hôte changé ». « Exiger un hôte déjà connu » refuse aussi le premier contact : connectez-vous d'abord une fois à la main. « Ne rien vérifier » sert pour une carte que l'on réinstalle souvent, sur un réseau de confiance.

**Exécuter à distance.** La commande est confiée à l'interpréteur du compte distant, qui la lit comme vous la taperiez : `ls -l /var/log`, `cat mesures.csv | wc -l`. Le bloc rend ce qu'elle a écrit, sans les fins de ligne de la fin, ce qu'elle a écrit sur sa sortie d'erreur, et son code de sortie. Le texte câblé sur « entrée » lui est donné à lire. Le délai (30 s ; −1 : sans limite) couvre le tout : passé ce délai, ssh est arrêté, et c'est une erreur. Si la propriété le dit, un code de sortie autre que 0 est une erreur aussi.

**Une liaison.** « Ouvrir une liaison SSH » rend une liaison comme celle de « Lancer un programme » : « Écrire une ligne », « Lire une ligne », « Demander », « Recevoir dans une file », « Attendre la fin du programme », « Arrêter le programme », « Fermer la liaison ». Pour une commande qui dure et dont on suit la sortie (`tail -f`, un programme de mesure), ou pour un dialogue. Sans commande, c'est l'interpréteur du compte : chaque ligne écrite est une commande, et ses réponses se lisent ligne après ligne. Une connexion qui échoue ne lève pas d'erreur à l'ouverture : la liaison se ferme sans rien donner, et le code de sortie est 255.

**Les fichiers.** « Envoyer un fichier (SCP) » et « Récupérer un fichier (SCP) » copient un fichier, ou un dossier avec son contenu si la propriété le dit. Un chemin distant relatif part du dossier du compte. « Récupérer » rend le chemin du fichier écrit : un dossier donné en destination le reçoit sous son nom.

**Les erreurs** ont le code −10, celui des liaisons. Le message dit ce que l'on faisait, ce qui s'est passé, puis ce qu'en dit ssh, entre parenthèses :

```
impossible d'exécuter « hostname » sur pi@192.168.1.20 : connexion refusée par 192.168.1.20 : rien n'y écoute, le serveur SSH n'y est peut-être pas lancé (ssh: connect to host 192.168.1.20 port 22: Connection refused)
impossible d'exécuter « hostname » sur pi@192.168.1.20 : 192.168.1.20 n'accepte aucune des clés présentées : la clé publique doit figurer dans le fichier ~/.ssh/authorized_keys du compte (pi@192.168.1.20: Permission denied (publickey,password).)
impossible d'exécuter « sleep 60 » sur pi@192.168.1.20 : pas fini dans le délai (30 s), et arrêté
```

Une valeur refusée avant tout envoi (un hôte vide, un port qui n'existe pas, une commande qui commence par un tiret) lève l'erreur −4 ; un fichier qui manque sur cette machine, −3. Le code de sortie 255 est celui de ssh quand la connexion échoue.

**Dans une tâche.** Une commande ou une copie en cours dans une tâche priée de s'arrêter est abandonnée sans erreur : la sortie est vide, et le code vaut −1. Une commande demandée ensuite ne part pas. Plusieurs tâches peuvent se servir de la même connexion : chacune lance son propre ssh.

Le projet d'exemple **DemoSsh** exécute une commande sur l'hôte donné en argument. Dans l'éditeur, les arguments s'écrivent dans le champ « Arguments du programme », à droite des onglets de la console :

```
--hote=pi@192.168.1.20                                              par clé, celle que ssh trouve seul
--hote=pi@192.168.1.20 --cle=C:\Users\moi\.ssh\id_banc --commande=uptime
```

```
client SSH présent = true
version du client = OpenSSH_for_Windows_9.5p1, LibreSSL 3.8.2
sortie = raspberrypi
code de sortie = 0
```

Sans hôte, il dit seulement si le client OpenSSH est là, et comment donner l'hôte. Ces lignes de sortie sont celles que l'on attend : aucun essai n'a encore été fait avec un vrai ssh (voir « Limites »).

## Web : requêtes HTTP et HTTPS, serveur HTTP

La famille **Web** (0.36) fait parler le programme en HTTP : il interroge une API, lit une page, télécharge ou dépose un fichier, et peut lui-même répondre à un navigateur. Le programme fait ses requêtes **lui-même** : il ne lance ni `curl` ni aucun autre programme, et son exécutable n'a besoin d'aucun fichier à côté de lui. Sous Windows, il passe par WinHTTP, la bibliothèque HTTP du système, présente sur toutes les machines : elle apporte le chiffrement, les certificats et le proxy de Windows. Sous Linux et macOS, il passe par la libcurl du système, chargée à la première requête.

**Une requête.** Cinq blocs, selon ce qu'il y a à faire :

| Bloc | Ce qu'il fait |
|---|---|
| Lire une adresse (GET) | Demande une adresse `http://` ou `https://` ; rend le corps de la réponse, en texte, et son code. |
| Envoyer des données (POST) | Envoie un corps : du JSON, du texte, un formulaire ou du XML, au choix dans ses propriétés ; rend la réponse. |
| Requête web | La méthode au choix : GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS. Rend aussi les en-têtes de la réponse, en JSON. |
| Télécharger un fichier | Écrit la réponse dans un fichier, à mesure qu'elle arrive, sans la tenir en mémoire. |
| Envoyer un fichier | Envoie le contenu d'un fichier, lu à mesure : par PUT, par POST, ou dans un formulaire comme le fait une page web. |

Une réponse en JSON se lit ensuite par « Lire dans un texte JSON » (famille Fichiers) : `mesure`, `voies[2].gain`. Le texte d'une réponse est rendu en UTF-8, quel que soit l'encodage annoncé par le serveur ; une réponse compressée est décompressée ; les redirections sont suivies, dix au plus. Une réponse lue en mémoire ne dépasse pas 64 Mo : au-delà, « Télécharger un fichier ».

**La réponse et son code.** La sortie « code » rend le statut de la réponse : 200, 201, 204… Une réponse 4xx ou 5xx **lève une erreur** tant que la propriété « Une réponse 4xx ou 5xx est une erreur » est cochée, ce qu'elle est par défaut : le diagramme n'a pas à tester un code après chaque requête, et une gestion d'erreur attrape le refus avec ce que le serveur en dit. Décochée, la réponse se lit comme une autre, et « code » dit ce qu'il en est.

**Le délai**, une propriété en millisecondes, couvre l'échange entier : 30 secondes par défaut. −1 ne fixe pas de limite d'ensemble, pour un gros fichier : la requête n'échoue alors que si le serveur reste deux minutes sans rien envoyer. C'est la valeur par défaut des deux blocs de fichiers.

**La session.** L'entrée « session » des blocs de requête peut rester **sans fil** : la requête se fait avec les réglages ordinaires, c'est-à-dire le certificat du serveur vérifié, les redirections suivies, le proxy du système, et aucun cookie gardé. « Session web » en ouvre une, que porte un fil rose à trait double fin, pour :

- une **adresse de base** (« https://api.exemple.fr/v1 »), les requêtes n'en donnant plus que la suite (« mesures/42 ») ; une adresse complète l'emporte ;
- des **en-têtes** pour toutes ses requêtes (« Ajouter un en-tête » : `Accept`, `X-Api-Key`), des **identifiants** (« Identifiants » : un nom et un mot de passe, l'authentification « Basic ») ou un **jeton** (« Jeton » : `Authorization: Bearer …`) ;
- les **cookies**, gardés d'une requête à l'autre : une connexion par mot de passe, puis des requêtes ;
- ses propriétés : ne pas vérifier le certificat (pour un appareil au certificat auto-signé, jamais sur Internet), ne pas suivre les redirections, passer par un proxy donné, ou par aucun (« aucun » : pour un appareil du réseau local que le proxy de l'entreprise ne sait pas joindre). Une adresse de la machine même ne passe jamais par un proxy.

C'est une référence : ses copies désignent la même session, et l'en-tête ajouté par l'un de ses fils vaut pour tous. « Fermer la session » rend ses connexions au système, qui restent sinon ouvertes d'une requête à l'autre.

**Adresses.** « Paramètres d'adresse » ajoute à une adresse des couples nom et valeur, comme il faut les écrire : « https://exemple.fr/mesures », « voie » et « A 1 » donnent `https://exemple.fr/mesures?voie=A%201`. Avec une adresse vide, il rend les couples seuls : le corps d'un formulaire. « Encoder pour une adresse » et « Décoder d'une adresse » font ce travail sur un morceau de texte. Dans l'adresse d'une requête, une espace ou une lettre accentuée sont encodées d'office.

**Servir.** « Servir (HTTP) » fait du programme un serveur : un navigateur, ou un autre programme, lui demande des pages ou des données. « Attendre une requête » rend ce qu'un client demande, une condition sur le chemin choisit quoi répondre, et « Répondre » envoie la réponse.

| Bloc | Ce qu'il fait |
|---|---|
| Servir (HTTP) | Écoute un port (0 : un port libre, que rend la sortie « port »), pour cette machine seule ou pour tout le réseau. |
| Attendre une requête | Rend la requête suivante, en l'attendant au plus son délai : sa méthode, son chemin, son corps. |
| Paramètre de la requête, En-tête de la requête, À propos de la requête | Ce que le client a envoyé : `?voie=A`, un champ de formulaire, un en-tête, sa propre adresse. |
| Répondre | Un corps et un code. Le type se déduit du corps (une page HTML, du JSON, du texte) ou se choisit. |
| En-tête de la réponse | Un en-tête de plus, avant de répondre : `Location`, `Access-Control-Allow-Origin`, `Set-Cookie`. |
| Répondre par un fichier, Répondre depuis un dossier | Le contenu d'un fichier ; un site rangé dans un dossier, d'où rien ne sort. |
| Arrêter de servir | Rend le port au système. |

Une requête à laquelle aucun bloc ne répond reçoit « 404 » d'elle-même, quand plus rien ne la désigne. Plusieurs clients peuvent être connectés à la fois, et aucun ne fait attendre la lecture des autres ; « Attendre une requête » les rend une à une, et un long traitement se confie donc à une tâche. Le serveur se joint depuis la machine même, à l'adresse `http://127.0.0.1:port`, tant que sa propriété « Joignable depuis » ne dit pas « tout le réseau » ; le pare-feu de Windows demande alors l'autorisation. C'est du HTTP en clair, sans mot de passe : pour la machine et le réseau local. Limites : 64 connexions à la fois, 64 Ko d'en-têtes et 16 Mo de corps par requête.

**Erreurs.** Une requête qui n'aboutit pas lève une erreur de code −11, qu'une gestion d'erreur attrape, et dont le message dit la requête et ce qui s'est passé :

```
Erreur -11 : requête GET http://192.168.1.50/mesure : connexion impossible à 192.168.1.50 : rien n'y écoute, ou un pare-feu la refuse (WinHTTP, erreur 12029) (VI « Main », bloc n3)
Erreur -11 : requête GET https://api.exemple.fr/v1/mesures?… : le serveur a répondu 404 (Not Found) : « aucune mesure de ce nom » (VI « Main », bloc n5)
Erreur -11 : requête GET http://192.168.1.50/etat : pas de réponse complète de 192.168.1.50 dans le délai (30 s) (WinHTTP, erreur 12002) (VI « Main », bloc n4)
Erreur -11 : le serveur HTTP ne s'ouvre pas : le port 8080 est déjà pris par un autre programme (VI « Main », bloc n1)
```

L'adresse y est montrée sans ce qui suit son « ? » : on y met souvent une clé, qui n'a rien à faire dans un journal. Entre parenthèses, le code que donne le système (WinHTTP sous Windows, libcurl ailleurs), utile pour chercher plus loin. Une valeur refusée (une adresse sans `http://`, une méthode inconnue, un en-tête mal formé) a le code −4 ; un fichier que l'on ne peut pas lire ou écrire, le code −3.

**Dans une tâche.** Une session peut servir à plusieurs tâches. Dans une tâche priée de s'arrêter, une requête tourne court comme toute attente : elle est abandonnée **sans erreur**, le bloc rend un corps vide et le code 0, et la suite de la tâche s'exécute ; « Attendre une requête » rend « délai dépassé ? ».

**Sous Windows et ailleurs.** Les blocs sont les mêmes ; ce qui diffère tient au système :

| | Windows | Linux, macOS |
|---|---|---|
| Qui fait les requêtes | WinHTTP, qui fait partie de Windows | la libcurl du système (`libcurl.so.4`, `libcurl.4.dylib`) |
| Certificats | ceux du magasin de Windows | ceux du système |
| Proxy du système | les réglages de Windows, script de configuration compris | les variables `http_proxy`, `https_proxy`, `no_proxy` |
| Requête en cours dans une tâche priée de s'arrêter | abandonnée quand le serveur donne signe de vie, ou à son délai | abandonnée en une seconde environ |
| Édition des liens du projet | `-lwinhttp` avec MinGW, `winhttp.lib` avec MSVC | `-ldl` |

Sous Linux, une machine sans libcurl le dit à la première requête, et nomme le paquet à installer.

Le projet d'exemple **DemoWeb** sert et s'interroge lui-même, sans rien demander à une autre machine. En haut, une tâche sert trois requêtes selon leur chemin : « /mesure » répond un JSON, « /consigne » lit une valeur dans le JSON reçu, et tout autre chemin reste sans réponse. En bas, le client : une session sur l'adresse du serveur, puis une lecture, un envoi, et une adresse que le serveur ne traite pas, dont la propriété « Une réponse 4xx ou 5xx est une erreur » est décochée.

```
tension lue = 12.4
réponse à la consigne = consigne reçue : 3.3 V
code d'une adresse inconnue = 404
```

Avec le port 8080 au lieu de 0 sur « Servir (HTTP) », et une boucle While à la place de la boucle For, c'est un petit serveur de mesures, qu'un navigateur interroge : `http://127.0.0.1:8080/mesure`.

## Console : afficher, demander, lancer des commandes

La famille **Console** range ses blocs en quatre groupes : « Afficher », « Demander », « Boîtes de dialogue » (0.61 : « Message », « Question », « Saisir une valeur », décrits avec l'IHM du programme, dans « Face-avant »), et « Commandes et environnement », qui s'appelait « Système » avant que ce nom ne soit celui d'une famille (0.48).

| Bloc | Ce qu'il fait |
| --- | --- |
| **Afficher** | Écrit une valeur, suivie d'un retour à la ligne. Étiré (0.23), il écrit ses valeurs, chacune de son type, sur la même ligne, séparées d'une espace. |
| **Afficher sans retour à la ligne** | Écrit une valeur et reste sur la ligne : le prochain affichage vient à la suite. Étiré, il écrit ses valeurs séparées d'une espace. |
| **Afficher selon un format** | Écrit un texte mis en forme à la manière de `printf` : `Voie %d : %.2f V\n` (0.24, voir « Formats » dans « Chaînes »). |
| **Demander un texte** | Écrit l'invite, attend une ligne saisie au clavier, la rend. |
| **Demander un nombre** | De même, et rend un flottant. La virgule décimale est admise comme le point (`3,5`), ainsi que `1e3`. |
| **Demander un entier** | De même, et rend un entier de 32 bits, écrit en décimal, en hexadécimal (`0x1F`) ou en binaire (`0b101`). |
| **Demander oui ou non** | Rend vrai pour `o`, `oui`, `y`, `yes`, `1`, `v`, `vrai`, `true` ; faux pour `n`, `non`, `no`, `0`, `f`, `faux`, `false`. Majuscules et minuscules se valent. |
| **Attendre la touche Entrée** | Écrit l'invite (« Appuyez sur Entrée pour continuer… » si rien n'y est câblé) et attend. |
| **Exécuter une commande** | Confie une commande au système et attend sa fin. Rend ce qu'elle a écrit sur sa sortie standard, sans les retours à la ligne de la fin, et son code de sortie. |
| **Lancer une commande** | De même, mais ce que la commande écrit s'affiche dans la console, au fur et à mesure. Rend son code de sortie. |
| **Arguments du programme** | Les arguments donnés au programme sur sa ligne de commande, sans son nom : un tableau de chaînes. |
| **Variable d'environnement** | La valeur d'une variable d'environnement (`PATH`, `USERNAME`, ou une variable propre au banc), et si elle existe. |
| **Modifier l'environnement** | Donne une valeur à une variable d'environnement ; une valeur vide la supprime. |

L'entrée « invite » des blocs de saisie est facultative : sans elle, rien n'est écrit avant d'attendre.

**Dans un programme à IHM** (0.61), qui n'a pas de console, ces demandes s'ouvrent dans sa fenêtre : un champ et « Valider », « Oui » et « Non », « Continuer ». Voir « L'IHM du programme ».

**Une réponse qui ne convient pas est redemandée**, avec un mot d'explication : « Un nombre est attendu, par exemple 12 ou 3,5. »

**S'il n'y a plus rien à lire**, une demande lève une erreur, de code −2 : « plus rien à lire au clavier : la saisie est terminée ». Rien ne l'attrape : le programme s'arrête en l'affichant. Une gestion d'erreur l'attrape comme une autre, et le programme continue. « Attendre la touche Entrée », elle, continue sans attendre. C'est ce qui évite qu'un programme qui redemande « tant que la réponse est vide » tourne sans fin quand personne n'est là pour répondre.

**Ordre.** Ces blocs n'ont souvent aucun fil entre eux : ils s'exécutent alors de gauche à droite, puis de haut en bas, comme tous les autres. Deux demandes placées l'une sous l'autre, à gauche de leurs affichages, sont donc posées toutes les deux avant le premier affichage. Pour un dialogue pas à pas, alignez les blocs de gauche à droite, rangez-les dans les cadres d'une séquence, ou faites passer un fil de l'un à l'autre. La touche O montre le rang de chacun.

**Dans l'éditeur.** Sous la console, un champ reçoit la saisie destinée au programme en cours : Entrée, ou « Envoyer », la lui transmet. Ce que vous avez saisi s'inscrit dans la console à la suite de l'invite, en gras. Quand le programme écrit une invite et attend, le champ se met en évidence et prend le clavier, sauf si vous êtes en train d'écrire ailleurs. Flèche haut et flèche bas rappellent les lignes déjà envoyées. « Fin de saisie » (ou Ctrl+D dans le champ vide) dit au programme qu'il n'y a plus rien à lire. Le champ est inactif tant qu'aucun programme ne s'exécute.

**En ligne de commande.** Sous Linux et macOS, `filaire run <projet>` donne son entrée au programme : ce que vous tapez dans le terminal, ou un fichier (`filaire run Banc < reponses.txt`). Sous Windows, `filaire run` lance le programme sans console et son entrée reste vide : pour un programme qui pose des questions, passez par l'éditeur, ou lancez l'exécutable lui-même, `<projet>\build\bin\<projet>.exe`, dans une fenêtre de commandes.

**Commandes.** La commande est confiée à `cmd.exe` sous Windows, à `/bin/sh` ailleurs : elle s'écrit comme dans une fenêtre de commandes (`dir /b *.csv`, `ping -n 1 192.168.0.10`, `python mesure.py --voie 2`). Le programme attend qu'elle ait fini. Son code de sortie vaut 0, d'ordinaire, quand tout s'est bien passé ; −1 si elle n'a pas pu être lancée. « Exécuter une commande » ne rend que la sortie standard : ajoutez `2>&1` à la fin de la commande pour y joindre les messages d'erreur. Une commande lancée hérite de l'entrée du programme : si elle lit le clavier, c'est elle qui reçoit ce que vous saisissez.

**Arguments.** Sans le bloc « Arguments du programme », l'exécutable n'accepte en options que les entrées du VI principal (`--nom=valeur`), et refuse le reste. Avec lui, le programme lit ses arguments lui-même : rien n'est refusé, `--help` lui revient, et les entrées du VI principal se règlent toujours par `--nom=valeur`. Dans l'éditeur, ils se saisissent dans le champ « Arguments du programme », au-dessus de la console.

**Environnement.** Une variable modifiée l'est pour le programme et pour les commandes qu'il lance ensuite, pas pour la fenêtre d'où il a été lancé. Un nom vide, ou qui contient « = », lève une erreur de code −4.

En C++ : `flrt::ask_f64(invite, "VI « Main », bloc n5")`, `flrt::capture_command(commande, sortie)`, `flrt::run_command(commande)`, `flrt::program_arguments()`, `flrt::environment_variable(nom, valeur)`.

## Système : ce PC, le clavier, la souris, les fenêtres

La famille **Système** (0.48) dit ce qu'est la machine où tourne le programme, lit le clavier et la souris dans n'importe quelle fenêtre, trouve les fenêtres des autres programmes et agit sur elles, et simule pour eux le clavier et la souris. Ce PC se lit partout ; l'écran, le clavier, la souris, les fenêtres et la simulation, sous Windows seulement : ailleurs, ces blocs lèvent l'erreur −13, et « Windows ? », sortie de « Ce PC », choisit dans une condition ce que fait le programme.

![L'exemple DemoSysteme exécuté : ce PC dans la console ; sur le diagramme, « Ce PC », « Processeur », « Mémoire », « Espace disque » et leurs « Formater » ; le menu de pose ouvert sur la famille Système et ses quatre groupes](docs/systeme.png)

### Ce PC

| Bloc | Ce qu'il rend |
| --- | --- |
| **Ce PC** | Le nom du PC sur le réseau, le compte qui exécute le programme, le système et sa version (« Windows 11 Pro 23H2 (build 22631) », « Ubuntu 24.04.1 LTS »), et « Windows ? ». |
| **Mémoire** | La mémoire vive en Mo : toute, ce qui en est disponible, et la part utilisée en pourcentage. |
| **Processeur** | Son nom, le nombre de processeurs logiques, et l'architecture du PC : x64, ARM64, x86 ou ARM, celle du PC même pour un programme émulé. |
| **Espace disque** | La taille du disque d'un chemin (« C:\\ », « D:\\Mesures »), en Go, et ce que le programme peut encore y écrire ; un chemin vide, le dossier courant. |
| **Batterie** | « présente ? », sa charge en pourcentage (−1 sans batterie), « sur secteur ? ». |
| **Temps depuis le démarrage** | En secondes. |
| **Écran** | Sous Windows : la taille de l'écran principal en vrais pixels, quelle que soit l'échelle, le nombre d'écrans, et l'échelle réglée (100, 125, 150 %). |

### Clavier et souris

| Bloc | Ce qu'il fait |
| --- | --- |
| **Touche enfoncée ?** | Vrai si la touche est enfoncée à cet instant, quelle que soit la fenêtre au premier plan : de quoi arrêter une boucle par Échap. |
| **Touches enfoncées** | Les noms des touches enfoncées à cet instant. |
| **Attendre une touche** | La première touche enfoncée après le début de l'attente, et son nom ; une touche déjà enfoncée ne compte qu'une fois relâchée puis enfoncée de nouveau. |
| **Souris** | Sa position, en pixels depuis le coin en haut à gauche de l'écran principal (un écran à sa gauche a des x négatifs), et ses boutons ; le gauche est le bouton principal, même permuté pour un gaucher. |

**Les noms des touches.** Une lettre ou un chiffre (« A », « 7 ») ; F1 à F24 ; « Entrée », « Échap », « Espace », « Tab », « Retour arrière », « Suppr », « Inser », « Début », « Fin », « Page préc. », « Page suiv. », « Haut », « Bas », « Gauche », « Droite », « Ctrl », « Maj », « Alt », « AltGr », « Win », « Menu », « Verr. maj. », « Pavé 0 » à « Pavé 9 », « Pavé + »… et leurs noms anglais (« Enter », « Esc », « Shift », « PgUp »), sans souci des majuscules ni des accents. Un caractère seul (« , », « ? », « é ») désigne la touche qui le donne dans la disposition du clavier, avec Maj ou AltGr s'il le faut. Un raccourci joint ses touches par « + » : « Ctrl+S », « Ctrl+Maj+Échap » ; « Ctrl++ » est Ctrl et la touche « + ». « Touches enfoncées » rend ces mêmes noms. Un nom inconnu lève l'erreur −13, et la dit avec les noms admis.

### Fenêtres

| Bloc | Ce qu'il fait |
| --- | --- |
| **Fenêtres** | Les titres des fenêtres ouvertes, de la plus en avant à la plus en arrière, et les programmes qui les tiennent (« notepad.exe »), dans le même ordre. |
| **Trouver une fenêtre** | Une fenêtre par son titre, son programme ou sa classe, et « trouvée ? ». |
| **Attendre une fenêtre** | De même, en attendant qu'elle apparaisse, au plus le délai : celle d'un programme qu'on vient de lancer. |
| **Fenêtre au premier plan** | Celle qui reçoit le clavier. |
| **Titre de la fenêtre** | Son titre, son programme et sa classe. |
| **Place de la fenêtre** | Son coin en haut à gauche, sa largeur et sa hauteur, en pixels, bords compris. |
| **État de la fenêtre** | « existe ? », visible, réduite, agrandie, au premier plan ; sans erreur pour une fenêtre fermée. |
| **Déplacer la fenêtre**, **Redimensionner la fenêtre** | Une fenêtre réduite ou agrandie retrouve d'abord sa taille normale ; le bloc attend, une seconde au plus, que ce soit fait. |
| **Réduire ou agrandir la fenêtre** | Réduire, agrandir, taille normale, cacher, montrer : l'action se choisit dans ses propriétés, et se lit sur le bloc. |
| **Mettre au premier plan** | Elle reçoit alors le clavier ; « réussi ? » dit si Windows l'a permis. |
| **Renommer la fenêtre** | Change son titre, que son programme peut changer de nouveau. |
| **Fermer la fenêtre** | Le lui demande, comme sa croix, puis attend qu'elle ait disparu ; « fermée ? » faux si son programme pose une question (« Enregistrer les modifications ? »). |

**Une fenêtre** est un fil à part, violet à trait double fin : une référence, comme une liaison. Elle se range dans une variable, passe par une borne à un sous-VI ; un clic droit sur une entrée « fenêtre » pose le bloc qui la trouve. Elle ne forme pas de tableau, n'entre pas dans un cluster, et ne passe pas par un bloc générique : « Afficher » ne la prend pas, une sortie du VI principal l'écrit (« fenêtre « Sans titre - Bloc-notes » »).

**Trouver une fenêtre.** Dans ses propriétés, ce que l'on cherche : un morceau du titre (« Bloc-notes »), le titre exact ou son début ; le programme qui la tient (« notepad.exe ») ; sa classe, le nom que lui donne son programme (« Notepad »). Sans souci des majuscules, accents compris. Si plusieurs répondent, la plus en avant, ou celle du rang donné (0 la première). Rien qui réponde n'est pas une erreur : « trouvée ? » est faux, et la fenêtre rendue, vide ; un bloc qui en demande une lève alors l'erreur −13.

**Ce que voit « Fenêtres ».** Celles de la barre des tâches et les boîtes de dialogue, visibles et qui ont un titre ; ni le bureau, ni les palettes d'outils, ni les applications du Store suspendues. La propriété « Fenêtres cachées comprises » y ajoute les autres. Le programme d'une fenêtre lancée en administrateur ne se lit pas : son nom est vide.

**Les attentes** (une touche, une fenêtre, sa fermeture, la pause entre deux caractères) regardent toutes les 10 ms (les touches) ou toutes les 50 ms (les fenêtres) ; un délai de −1 attend sans fin, et « délai dépassé ? » dit qu'il a passé. Dans une tâche priée de s'arrêter, elles tournent court.

### Simulation

| Bloc | Ce qu'il fait |
| --- | --- |
| **Taper un texte** | Chaque caractère, accents et symboles compris, quelle que soit la disposition du clavier ; un retour à la ligne est la touche Entrée, une tabulation la touche Tab. Une pause, en millisecondes, peut séparer les caractères. |
| **Appuyer sur des touches** | Une touche ou un raccourci : « Entrée », « F5 », « Ctrl+S », « Alt+F4 ». Appuyer (enfoncer puis relâcher), enfoncer seulement, ou relâcher. |
| **Déplacer la souris** | La place en x, y. |
| **Cliquer** | Là où est la souris : clic gauche, double-clic, clic droit, clic du milieu ; ou un bouton enfoncé, puis relâché plus loin, pour glisser. |
| **Tourner la molette** | D'autant de crans : négatif vers le bas. |

**Vers la fenêtre au premier plan.** Ce qui se simule va à la fenêtre qui reçoit le clavier, comme si l'utilisateur le faisait. Mettez d'abord la bonne au premier plan, et laissez-lui un instant (`DemoSysteme` attend 500 ms) ; des blocs sans fil entre eux s'exécutent de gauche à droite. Windows ne laisse changer le premier plan qu'au programme qui a reçu la dernière saisie de l'utilisateur : « Mettre au premier plan » s'y essaie, par une touche Alt simulée puis en partageant un instant la file de saisie de la fenêtre au premier plan, et « réussi ? » dit s'il y est parvenu.

**Un programme lancé en administrateur** ne reçoit pas la saisie simulée d'un programme qui ne l'est pas : c'est une protection de Windows. Lancez alors le vôtre en administrateur aussi. Le bureau verrouillé refuse de même la saisie : l'erreur −13 le dit.

**En C++** : `flrt::system_window_find(texte, rang, "title", "contains", false, fenetre, "VI « Main », bloc n4")`, `flrt::system_type(texte, 0, …)`, `flrt::system_press("Ctrl+S", "Appuyer", …)`. Le transport, `system_transport.cpp`, appelle user32 (`EnumWindows`, `SendInput`, `SetForegroundWindow`…), advapi32 pour le registre ; le programme se déclare attentif à l'échelle de chaque écran, pour lire de vrais pixels.

## Produire une DLL ou une bibliothèque statique

*Fait après la 0.62, pas encore dans une version numérotée. Vérifié sous Linux, et sous Wine avec MinGW-w64 ; jamais avec MSVC ni sous un vrai Windows.*

Un projet produit un programme, ou une **bibliothèque** que d'autres programmes appellent : une DLL, ou une bibliothèque statique (`.lib`). Chaque VI **exporté** y devient une fonction C, que savent appeler le C, le C++ et tout langage qui appelle du C. (Le sens inverse, appeler la DLL d'un autre depuis un diagramme, est le chapitre suivant.)

**Choisir.** Clic droit sur le projet, « Sortie » : programme (.exe), bibliothèque (.dll), bibliothèque statique (.lib) ; le même choix est dans les propriétés du VI principal. Puis, dans les propriétés de chaque VI à offrir (ou son menu dans l'arborescence) : « Exporter ce VI ». La fiche montre le nom de sa fonction, `Projet_VI`, ou dit pourquoi il ne s'exporte pas. Une bibliothèque n'a pas besoin de VI principal.

**Compiler.** « Compiler » (ou F5, qui n'exécute rien ici) met dans `build/bin` la bibliothèque et son en-tête, `Projet.h`. Avec MinGW : `Projet.dll`, `libProjet.dll.a` (pour s'y lier avec MinGW) et `Projet.def` (dont Visual Studio tire sa bibliothèque d'importation : la commande est dans l'en-tête) ; ou `Projet.lib`. La DLL se suffit : aucune DLL de MinGW n'est à livrer avec elle. En ligne de commande : `filaire build <projet> --sortie dll`.

**Ce qui s'exporte.** Les nombres ; les booléens et les énumérations, des `int32_t` ; les chaînes, des `char*` en UTF-8 ; les tableaux à une dimension de nombres ou de booléens, un pointeur et un nombre d'éléments. Une sortie est un pointeur, et peut être `NULL` si l'on n'en veut pas. Un cluster, une matrice, une image, un objet, un tableau de chaînes, un VI générique : pas encore, et la vérification le dit. Les paramètres suivent le tableau des variables du VI, les entrées puis les sorties.

**Erreurs et mémoire.** Une fonction rend `PROJET_OK` (0), `PROJET_ERROR` (le VI a levé une erreur : `Projet_last_error()` donne son message, `Projet_last_error_code()` son code) ou `PROJET_ARGUMENT` (un argument ne convient pas). Une chaîne ou un tableau rendu est à libérer par `Projet_free`, et par rien d'autre.

**.dll ou .lib ?** Une DLL va à côté du programme, et tous les compilateurs savent l'appeler. Une `.lib` entre dans le programme, qui doit alors être compilé par le même compilateur C++ : celle de MinGW ne va pas avec Visual Studio.

**Essayer un VI.** Une bibliothèque ne s'exécute pas seule : ouvrez la face-avant du VI (Ctrl+E), « Exécuter ce VI ».

**L'exemple `DemoBibliotheque`** exporte trois VI ; `programme/appel.cpp` est un petit programme C++ qui les appelle, avec en tête la commande qui le compile.

```cpp
double moyenne = 0, maximum = 0;
if (DemoBibliotheque_Statistiques(mesures, 4, &moyenne, nullptr, &maximum) != DEMOBIBLIOTHEQUE_OK)
    std::printf("erreur : %s\n", DemoBibliotheque_last_error());
```

## Bibliothèques (DLL)

Une **bibliothèque** (0.49) est une DLL que le programme appelle : le pilote d'un instrument, la bibliothèque d'un fournisseur, une DLL écrite par votre équipe, ou celle du système. Elle se déclare dans le projet avec son en-tête `.h`, celui que le fournisseur livre avec elle ; chaque fonction cochée sur sa page devient un bloc. Le programme la charge pendant l'exécution, comme le nœud « Appeler une fonction de bibliothèque » de LabVIEW, mais sans configurer chaque fonction à la main : l'en-tête dit presque tout.

![La page de la bibliothèque « crt » de l'exemple DemoDll : son fichier sous Windows et sous Linux, la fin de son en-tête, ses fonctions cochées, et les réglages de « strncpy » dépliés ; dans l'arbre, ses bibliothèques et leurs fonctions](docs/bibliotheques.png)

### Déclarer une bibliothèque

Menu « ⋯ » du projet, **« Ajouter une bibliothèque (DLL)… »** : son nom (celui de la DLL sans « .dll », des lettres sans accent, des chiffres, « _ » ou « - »). Sa page s'ouvre, et la bibliothèque prend sa ligne dans l'arbre du projet, ses fonctions dessous. Sur la page :

| Réglage | Ce qu'il dit |
| --- | --- |
| **Windows**, **Linux** | Le fichier de la DLL sur chaque système : un nom seul (« ftd2xx.dll »), un chemin relatif au programme (« pilotes\\ftd2xx.dll ») ou absolu. |
| **Convention d'appel** | Celle d'une fonction que l'en-tête ne précise pas : C (`__cdecl`) ou `stdcall` (`WINAPI`). Elle ne compte que dans un programme 32 bits : en 64 bits, Windows n'en a qu'une. |
| **Chaînes char\*** | Le codage qu'attend la DLL dans une chaîne `char*` : UTF-8, celui de Filaire, ou la page de codes de Windows (ANSI), pour une DLL ancienne. Un paramètre peut avoir le sien. |
| **Macros définies** | Des macros définies avant de lire l'en-tête : « UNICODE », « NOM=1 », pour choisir une variante de l'en-tête. |
| **Copier la DLL…** | La DLL rangée dans le dossier `dll/` du projet est copiée à côté du programme à chaque compilation ; la page dit si elle l'y trouve. |

Tout s'enregistre aussitôt, dans le dossier `dll/` du projet : `<nom>.json`, la définition, et `<nom>.h`, l'en-tête. La DLL elle-même peut s'y ranger aussi (« Ouvrir le dossier dll »), ou rester là où le système la trouve.

### L'en-tête

Collé, saisi, ou **« Importer un fichier .h… »**, qui reprend le fichier tel quel. Filaire le lit comme le ferait un compilateur C : `typedef`, `struct`, `union`, `enum` et leurs valeurs, `#define` et les macros à paramètres, `#if`, `#ifdef`, `#ifndef`, `#elif` et `#else`, `#include "autre.h"` (un en-tête du dossier `dll/`), `#pragma pack`, `extern "C"`, les conventions (`WINAPI`, `__stdcall`, `CALLBACK`…), `__declspec(dllimport)`, `__attribute__`, les annotations SAL de Windows (`_In_`, `_Out_`, `_Inout_`, `_Out_writes_(n)`, `_In_reads_bytes_(n)`…). Les types de `windows.h` (`DWORD`, `HANDLE`, `LPCSTR`, `LPVOID`, `BOOL`…) et de `stdint.h` y sont connus d'office ; `_WIN32` et `_WIN64` sont définis, comme pour un programme Windows 64 bits. Le commentaire qui précède une fonction, ou qui suit sa déclaration sur la même ligne, devient la description de son bloc.

Ce que la lecture ne comprend pas se dit sous l'en-tête, avec sa ligne : une faute de syntaxe, un nom inconnu, lu comme une macro sans effet, une construction du C++ (une classe, un modèle) passée. Le reste se lit quand même : un en-tête de fournisseur n'a pas à être retouché.

### Les fonctions et leurs blocs

La section « Fonctions » en a une ligne chacune, avec une case. **Cochée**, la fonction devient un bloc de la famille **« Bibliothèques »** : dans le menu de pose, un groupe par bibliothèque ; dans la palette, que l'on cherche par son nom ou par celui de la bibliothèque ; dans l'arbre du projet, d'où elle se glisse sur un diagramme. Une entrée par paramètre que la fonction lit, une sortie par paramètre qu'elle écrit, et son **résultat**, s'il en a un. Décochée, ses blocs le disent, et disent quoi faire. Une fonction que Filaire ne sait pas appeler le dit sur sa ligne, et la case n'en fait pas un bloc (voir « Limites »).

**Les types du C** deviennent des fils :

| En C | Sur le bloc |
| --- | --- |
| `int`, `unsigned short`, `int64_t`, `DWORD`, `size_t`… | l'entier de même taille et de même signe (0.39) |
| `float`, `double` | `SGL`, `DBL` |
| `bool`, `BOOL`, `BOOLEAN` | un booléen |
| une `enum` | une énumération du projet, créée d'après l'en-tête |
| une `struct` | un cluster du projet, créé d'après l'en-tête |
| `const char*`, `const wchar_t*` | une chaîne d'entrée |
| `char*`, `wchar_t*` | une chaîne de sortie, dans un tampon de la taille d'un paramètre voisin (« bufferSize »), sinon de 256 caractères |
| `const double*`, `int valeurs[]` | un tableau d'entrée ; sans `const`, un tableau de sortie |
| `int*`, `double*`, `Mode*` | une valeur de sortie |
| `Point*` | un cluster d'entrée et de sortie ; `const Point*`, d'entrée |
| `HANDLE*`, `void**` | une adresse de sortie |
| `void*`, `HANDLE`, un pointeur de fonction, une `struct` opaque | une adresse, sur un fil U64, comme dans LabVIEW |
| `const void*` | des octets d'entrée (U8[]) |

Une `struct` devient un cluster dans la disposition en mémoire de la DLL (`#pragma pack` compris) : un champ `char nom[16]` y est une chaîne, coupée s'il le faut entre deux caractères ; un `unsigned char data[4]`, un tableau ; un pointeur, une adresse ; une `struct` imbriquée, un cluster. Ses types, et les énumérations, se lisent sur la page des types, sans s'y modifier : ils suivent l'en-tête. Un type du projet qui porte déjà le nom (« Point ») l'emporte, et la fonction le dit.

### Les réglages d'une fonction

**« Réglages »**, sur la ligne d'une fonction, montre sa déclaration, puis un tableau de ses paramètres : leur type C, ce qu'ils deviennent sur le bloc, et ce qui se règle, pour ce que la déclaration ne dit pas.

| Réglage | Ce qu'il dit |
| --- | --- |
| **Forme** | Ce que porte un pointeur : une valeur, un tableau, une chaîne, une adresse ; un entier, lu comme un nombre ou un booléen. |
| **Sens** | Entrée, sortie, ou entrée et sortie : la DLL lit-elle ce qu'on lui passe, l'écrit-elle, ou les deux. |
| **Taille** | Le nombre d'éléments d'un tampon de sortie : un nombre (« 64 »), le nom d'un paramètre entier (sa valeur), ou « len:p », la longueur de l'entrée `p`. |
| **Valeur** | Un entier calculé seul, au lieu d'une broche : la longueur d'un tableau d'entrée, ou la taille d'un tampon de sortie. |
| **Codage** | Celui d'une chaîne : UTF-8 ou ANSI. |
| **Contrôle** du résultat | Aucun ; non nul, négatif : une erreur qui porte le résultat ; nul, adresse nulle : une erreur qui porte le code du système. |

Les choix d'office suivent les annotations de Windows, puis les noms : `_Out_writes_(cchName)` dit la taille d'un tampon, `bufferSize` est la taille de `buffer` qui le précède, et un entier nommé `count`, `len` ou `nSamples` qui suit un tableau d'entrée en est la longueur, calculée seule. `strncpy(char* dest, const char* source, size_t count)` a ainsi une entrée « source », une entrée « count », et une sortie « dest » de `count` caractères.

### Le résultat et les erreurs

Les erreurs d'une bibliothèque ont le code **−14** : la DLL introuvable (le message dit où elle a été cherchée : à côté du programme, puis dans les dossiers de Windows et du PATH, ou ceux des bibliothèques du système) ; d'une autre architecture que le programme (une DLL 32 bits dans un programme 64 bits, une DLL x64 dans un programme ARM64, et inversement) ; dont une DLL qu'elle demande manque ; sans la fonction ; une taille de tampon négative, ou de plus de 2²⁸ éléments. Une gestion d'erreur l'attrape, et son message se lit sur ses bornes.

Le **contrôle** du résultat fait d'un échec que la fonction rend une erreur : non nul (les fonctions qui rendent un code d'état, `FT_STATUS`), négatif (un nombre d'octets, ou −1), nul (les fonctions de Windows qui rendent `FALSE`) ou une adresse nulle (`CreateFile` qui rend `NULL`). Les deux derniers lisent le code d'erreur du système, `GetLastError` ou `errno`, juste après l'appel : l'erreur le porte, avec son texte (« Accès refusé (erreur 5) »).

### Charger et décharger

La bibliothèque se charge au premier appel de l'une de ses fonctions, et chaque fonction se cherche dans la DLL à son premier appel. Un nom seul se cherche **à côté du programme**, puis là où le système cherche : sous Windows, ses dossiers et le PATH ; ailleurs, `LD_LIBRARY_PATH` et les dossiers des bibliothèques. Un chemin relatif se lit depuis le dossier du programme, puis depuis le dossier courant ; un chemin absolu, tel quel. Sous Windows, les DLL dont elle dépend se cherchent d'abord à côté d'elle, et aucune boîte de dialogue ne s'ouvre en cas d'échec : l'erreur revient au programme.

Chaque bibliothèque a trois blocs de plus, dans son groupe :

| Bloc | Ce qu'il fait |
| --- | --- |
| **Charger « nom »** | La charge sans attendre le premier appel, et rend le chemin de la DLL chargée. Un chemin donné en entrée remplace son fichier, jusqu'à ce qu'elle soit déchargée : une DLL choisie pendant l'exécution. Déjà chargée, rien ne change. |
| **Décharger « nom »** | La décharge, et rend vrai si elle était chargée. L'appel suivant de l'une de ses fonctions la recharge. À ne faire que lorsque plus rien ne s'en sert : ni une autre tâche, ni une adresse qu'elle a rendue. |
| **« nom » chargée ?** | Vrai si elle l'est. |

Avec des tâches, le chargement, le déchargement et la recherche d'une fonction sont protégés : plusieurs tâches peuvent appeler la même DLL, si la DLL elle-même le permet.

### Dans le code C++

Chaque bibliothèque a son en-tête généré, `fl_dll_<nom>.h` : ses `struct` C, dans la disposition de la DLL, et leurs conversions vers les clusters du projet ; l'objet de la bibliothèque, son nom et son fichier pour ce système ; une fonction par fonction cochée, qui convertit les entrées, appelle la fonction de la DLL par son adresse, et rend les sorties. `strncpy` de `DemoDll` donne :

```cpp
// char* strncpy(char* dest, const char* source, size_t count);
inline std::string call_strncpy(const std::string& in_source, const uint64_t& in_count, std::string& out_dest, const char* where)
{
    using fn_t = char* (*)(char*, const char*, size_t);
    static flrt::dll::Function<fn_t> fn(library(), "strncpy", flrt::dll::stack_bytes<char*, const char*, size_t>(), false);
    const std::size_t n_dest = flrt::dll::count(in_count, "count", where);
    std::vector<char> c_dest(n_dest + 1, char(0));
    std::string s_source = flrt::dll::encode(in_source, false);
    const auto r = fn.get(where)(c_dest.data(), s_source.c_str(), static_cast<size_t>(in_count));
    out_dest = flrt::dll::decode(c_dest.data(), n_dest, false);
    return flrt::dll::decode(r, false);
}
```

et son bloc, dans le VI : `strncpy_s3_result = fldll_crt::call_strncpy(std::string("Filaire"), static_cast<uint64_t>(4), strncpy_s3_dest_out, "VI « Main », bloc s3");`. `fl_dll.h` (la bibliothèque et ses fonctions, les tailles, les chaînes, les échecs) et `dll_transport.cpp` (`LoadLibraryW`, `LoadLibraryExW`, `GetProcAddress` et `FreeLibrary` sous Windows, `dlopen`, `dlsym` et `dlclose` ailleurs) rejoignent le code généré ; hors de Windows, le programme se lie à `libdl`. Une fonction `__stdcall` d'une DLL 32 bits se trouve aussi sous son nom décoré (`_FT_Open@8`).

## Image

La famille **Image** (0.50), après les Fichiers dans le menu de pose, lit, traite, écrit et capture des images. Rien à installer : les formats et les traitements sont écrits en C++17, sans dépendance, dans `image_codecs.cpp`, qui rejoint le code généré d'un projet qui s'en sert ; la capture et la visionneuse passent par Windows lui-même.

![Le sous-VI « Mire » de l'exemple DemoImage : une image blanche, puis une boucle For dont le registre porte l'image, qui y dessine une bande de couleur et un gris par tour ; un cadre et ses diagonales. Le fil d'une image est un ruban bleu canard](docs/image.png)

### Le fil « image »

Une **image** est une valeur : des pixels rouge, vert, bleu et transparence (RVBA), 8 bits chacun, rangés ligne par ligne depuis le haut. Le pixel (x, y) a x de 0 à gauche et y de 0 en haut. Comme un tableau, une image se copie, et ses copies ne partagent rien ; mais ses pixels ne sont recopiés que lorsqu'une copie change alors qu'une autre les voit encore : passer une image de bloc en bloc, de fil en fil, à un sous-VI ou d'un tour de boucle au suivant ne coûte rien.

- Elle se range dans une variable, locale ou globale, une file d'attente ou un notificateur (pour passer les images d'une tâche qui capture à une tâche qui traite), le champ d'un cluster, l'attribut d'une classe. Elle se compare (« Égal ? » : même taille, mêmes pixels), s'affiche (« image 640 × 480 »), passe par « Sélectionner ».
- Elle n'a pas de valeur à écrire : pas de constante d'image, et une variable, un champ, un attribut partent de l'image vide. « Taille de l'image » le dit (« vide ? »).
- Elle ne forme pas de tableau, comme une matrice : « Construire un tableau », un tunnel indexé, « Vider la file » le refusent. Elle n'a pas d'ordre : « Supérieur ? » et les blocs qui trient le refusent aussi.
- Une **couleur** est un entier U32, `0xAARRGGBB` : l'alpha (la transparence, 255 opaque, 0 transparent), puis le rouge, le vert et le bleu. `0xFFFF0000` est un rouge opaque, `0x80FFFFFF` un blanc à moitié transparent. « Couleur (RVBA) » la compose de ses composantes, de 0 à 255, « Composantes d'une couleur » la décompose. Une constante U32 la montre en hexadécimal si on le lui demande.

### Fichiers

- **« Lire une image »** reconnaît le format au contenu du fichier, quelle que soit son extension : le PNG sous toutes ses formes (gris de 1 à 16 bits, couleurs, palette, transparence, entrelacé), le BMP de 1 à 32 bits (palettes, 16 bits à masques, compressé RLE, de haut en bas), le JPEG classique et progressif (gris, couleurs, CMJN d'Adobe). Une photo prise de côté, que son orientation EXIF dit tournée, se lit droite. Un chemin relatif part du dossier courant.
- **« Écrire une image »** choisit le format par l'extension : `.png`, sans perte, transparence comprise (en gris si l'image est grise, sans transparence si elle est opaque) ; `.bmp`, sans perte (24 bits, ou 32 bits avec la transparence) ; `.jpg` ou `.jpeg`, avec perte et sans transparence, de la qualité donnée, de 1 à 100 (90 par défaut ; en gris si l'image est grise). Il remplace un fichier qui existe, et rend le chemin, pour enchaîner.
- Un GIF, un TIFF, un WebP se reconnaissent, et l'erreur le dit : ils ne se lisent pas encore.

### Capture

Sous Windows seulement ; ailleurs, l'erreur −15. Une capture est opaque, en vrais pixels, quelle que soit l'échelle réglée dans Windows (125 %, 150 %) : ce sont ceux des positions de la souris et des fenêtres de la famille Système.

- **« Capturer l'écran »** : l'écran principal, ou, cochée dans les propriétés, tous les écrans ensemble, le bureau entier tel que Windows les place.
- **« Capturer une zone de l'écran »** : un rectangle, son coin en haut à gauche (x, y) depuis celui de l'écran principal. Ce qui sort des écrans est noir.
- **« Capturer une fenêtre »** : une fenêtre que « Trouver une fenêtre » ou « Attendre une fenêtre » a trouvée, même cachée derrière d'autres, car elle se dessine elle-même ; son cadre visible, sans les bordures invisibles de Windows 10 et 11. Une fenêtre réduite dans la barre des tâches n'a rien à montrer : l'erreur le dit, et « Réduire ou agrandir la fenêtre » la rend à l'écran.

### Créer et mesurer, transformer, retoucher

- **« Nouvelle image »** : une taille et une couleur de fond ; 0 × 0, l'image vide. **« Taille de l'image »**, **« Lire un pixel »** (sa couleur et ses composantes), **« Écrire un pixel »** (remplacé tel quel, sans mélange).
- **« Histogramme »** : combien de pixels ont chaque valeur, de 0 à 255, de la luminance ou d'une composante au choix ; un tableau de 256 entiers.
- **« Comparer deux images »** de même taille : « identiques ? », l'écart moyen et le plus grand écart des composantes (de 0 à 255), le nombre de pixels qui diffèrent, et l'image des écarts, noire là où elles sont égales. Pour contrôler une image contre une référence, avec une tolérance.
- **« Recadrer »** : la partie dans un rectangle ; ce qui déborde de l'image est coupé. **« Redimensionner »** : à une taille, une largeur ou une hauteur à 0 gardant les proportions ; « Lissé », la moyenne des pixels couverts en réduisant, un mélange des voisins en agrandissant ; « Au plus proche », des pixels francs, pour agrandir une petite image sans flou. **« Pivoter »** d'un quart de tour à droite, d'un demi-tour, d'un quart de tour à gauche ; **« Retourner »** en miroir, horizontal ou vertical.
- **« Coller une image »** sur un fond, à (x, y), selon sa transparence : un pixel opaque recouvre le fond, un pixel à moitié transparent s'y mélange. Le fond garde sa taille.
- **« Niveaux de gris »** : la luminance de chaque pixel (0,299 rouge + 0,587 vert + 0,114 bleu). **« Seuil »** : blanc à partir du seuil, noir en dessous ; un seuil négatif est choisi d'après l'image, pour séparer au mieux le clair du sombre (la méthode d'Otsu), et « seuil employé » le dit. **« Luminosité et contraste »**, de −100 à 100 chacun. **« Flou »** gaussien, le rayon étant son écart type, en pixels, comme dans la plupart des logiciels de dessin. **« Contours »** : là où la luminance change vite, en clair sur fond noir (le filtre de Sobel). **« Négatif »**.
- **« Dessiner un rectangle »** (son contour, d'une épaisseur, ou plein) et **« Dessiner une ligne »**, d'une couleur que sa transparence mélange au fond : pour marquer une zone trouvée.

La transparence est gardée par les traitements qui ne la concernent pas, et comptée par ceux qui mélangent (redimensionner, flouter, coller, dessiner) : un pixel transparent ne teinte pas ses voisins.

### Tableaux

**« Image en tableau de gris »** rend la luminance de chaque pixel, de 0 (noir) à 255 (blanc), en tableau à deux dimensions d'entiers U8 ; **« Image en tableau de couleurs »**, la couleur de chacun, en U32. Une ligne du tableau par ligne de l'image, de haut en bas : `tableau[y][x]`. Les pixels se calculent alors avec les blocs de tableaux, d'analyse ou d'algèbre, et **« Tableau de gris en image »** ou **« Tableau de couleurs en image »** en refont une image ; un tableau d'un autre type de nombres y est converti en entrant. Les lignes doivent avoir toutes la même longueur : une image est un rectangle.

### Montrer l'image

**« Montrer l'image »** écrit l'image en PNG dans le dossier temporaire, sous un nom neuf à chaque fois qui commence par le titre donné, puis l'ouvre dans la visionneuse du système, Photos sous Windows, sans attendre qu'on la ferme. Il rend le chemin du fichier. Sous Linux, par `xdg-open` ; sans bureau, l'erreur le dit, et dit où est l'image.

### Erreurs

L'erreur **−15** : une image vide là où il en faut une, un format inconnu ou un fichier abîmé (le message dit lequel et ce qui ne va pas), une taille impossible (de 1 à 65 535 pixels de côté, 268 millions de pixels au plus), une zone ou un pixel hors de l'image, une valeur hors de ses bornes, la capture hors de Windows, une fenêtre fermée ou réduite. Le fichier lui-même, introuvable ou interdit, lève l'erreur **−3**, comme les autres blocs de fichiers. Une gestion d'erreur les attrape.

### Dans le code C++

Une image est un `flrt::Image` (`fl_image.h`) : une valeur, que ses copies ne partagent qu'en lecture. Chaque bloc est un appel :

```cpp
const flrt::Image gray_t1 = flrt::image_gray(Mire_sv_mire, "VI « Main », bloc t1");
const flrt::Image resize_t6 = flrt::image_resize(Mire_sv_mire, 80, 0, std::string("smooth"), "VI « Main », bloc t6");
flrt::image_write(Mire_sv_mire, join_j0, 90, "VI « Main », bloc e0");
```

`image_codecs.cpp` et `image_transport.cpp` (l'espace `fl::img`, dont `image_transport.h` déclare l'API) rejoignent les sources du programme, et gdi32, user32 et shell32 ses bibliothèques sous Windows ; le `CMakeLists.txt` généré les nomme aussi. `fl::img::Raster` y est une image nue (sa largeur, sa hauteur, ses octets RVBA) : un nœud de code peut s'en servir, par `image.raster()`, et en faire une image, `flrt::Image(raster)`.

## Caméra et vidéo

La famille **Vidéo** (0.51), après Image dans le menu de pose, lit une caméra et écrit et relit des vidéos. Rien à installer : la caméra passe par le système lui-même, Media Foundation sous Windows, V4L2 sous Linux ; l'AVI est écrit et lu en C++17 dans `video_avi.cpp`, qui rejoint le code généré d'un projet qui s'en sert, avec les codecs JPEG de l'image.

![Le VI principal de l'exemple DemoVideo : « Créer une vidéo », puis une boucle For dont le registre porte la vidéo, qui y ajoute l'image k du sous-VI « Image » ; « Fermer la vidéo », dont le chemin rouvre le film ; une seconde boucle qui compare chaque image à la précédente. Le fil d'une vidéo est vert olive, fin](docs/video.png)

### Les fils « caméra » et « vidéo »

Une **caméra** et une **vidéo** sont des références, comme une liaison : un fil, et toutes ses copies, désignent la même caméra ou la même vidéo. Un bloc qui en reçoit une la rend aussi, sur sa sortie du même nom, pour ordonner ce qui suit : « Ajouter une image » après « Ajouter une image », « Fermer la vidéo » après la dernière.

- Elles se rangent dans une variable, locale ou globale, et passent par une borne à un sous-VI. Elles n'ont pas de valeur à écrire : pas de constante, et une variable part fermée, « caméra fermée », « vidéo fermée ».
- Elles ne forment pas de tableau, et ne se rangent ni dans une file d'attente, ni dans un cluster, ni encore dans l'attribut d'une classe. Un bloc qui n'est pas de la famille les refuse.
- Elles se ferment par leur bloc, pour toutes leurs copies ; sinon d'elles-mêmes, quand plus rien ne s'en sert.

### La caméra

- **« Lister les caméras »** : les noms que leur donne le système (« Integrated Webcam », « HD Pro Webcam C920 ») et ce qui les désigne sans ambiguïté (un lien de Windows, `/dev/video0` sous Linux). Une liste vide s'il n'y en a pas.
- **« Ouvrir une caméra »** : vide, la première ; un numéro, depuis 0 ; sinon son identifiant, ou une partie de son nom. La largeur, la hauteur et la cadence demandées choisissent le format le plus proche qu'elle offre, la taille d'abord, puis la cadence, puis les formats non compressés ; à 0, ses plus grandes. La caméra tourne dès lors, sur un fil d'exécution à elle, et garde sa dernière image.
- **« Lire l'image de la caméra »** attend une image plus récente que la dernière lue, au plus le délai donné (5 secondes par défaut ; « délai dépassé ? » le dit, et l'image est vide). Une boucle plus lente que la caméra prend toujours la plus récente : « sautées » dit combien sont passées entre-temps, « numéro » compte les images reçues depuis l'ouverture, « instant » le temps écoulé depuis. Une boucle cadencée la lit à son rythme.
- **« Propriétés de la caméra »** : son nom, la taille et la cadence obtenues, son format (« MJPG », « YUY2 », « NV12 »…), les images reçues. **« Fermer la caméra »** la rend au système : une lecture qui l'attendait dans une autre tâche l'apprend aussitôt.
- Sous Windows, la caméra doit être permise aux applications de bureau (Paramètres > Confidentialité > Caméra) ; sous Linux, l'utilisateur doit pouvoir ouvrir `/dev/video*` (le groupe « video »). Les deux refus se disent.

### Écrire une vidéo

- **« Créer une vidéo »** ouvre un AVI en MJPEG, à une cadence (25 images par seconde par défaut ; 29,97 et 59,94 s'écrivent exactement, 30000/1001 et 60000/1001) et une qualité JPEG (85 par défaut) ; un fichier qui existe est remplacé. **« Ajouter une image »** y ajoute une image, et rend le nombre d'images écrites ; la première fixe la taille, que les suivantes doivent avoir (« Redimensionner » de la famille Image, sinon).
- **« Fermer la vidéo »** écrit ses index et ses tailles, et rend son chemin : câblé à « Ouvrir une vidéo », il la rouvre une fois écrite. Au-delà d'un gigaoctet, la vidéo continue en segments OpenDML, que Windows, VLC, FFmpeg et OpenCV lisent d'un seul tenant.
- Un programme arrêté en route laisse une vidéo lisible jusqu'à ses dernières images : son en-tête dit la piste dès la première, et les lecteurs, Filaire compris, parcourent alors ses données.

### Lire une vidéo

- **« Ouvrir une vidéo »** : un AVI en MJPEG (le sien, celui d'une caméra, de FFmpeg ou d'OpenCV) ou non compressé, partout ; sous Windows, aussi un MP4, un MOV, un WMV ou un AVI d'un autre codec, par Media Foundation.
- **« Lire une image de la vidéo »** : l'image de ce rang, depuis 0 ; −1, la suivante. Après la dernière, l'image vide et « fin ? » vrai. Dans un AVI en MJPEG, chaque image se lit directement ; dans un MP4, une image lointaine repart de l'image clé d'avant.
- **« Propriétés de la vidéo »** : la largeur et la hauteur, la cadence, le nombre d'images, la durée et le codec ; pour une vidéo qu'on écrit, ce qui est écrit jusque-là. Une vidéo qui ne dit pas sa cadence en a 25 par seconde, comme chez FFmpeg.

### Erreurs

L'erreur **−16** : aucune caméra branchée, un numéro ou un nom qui n'en désigne aucune (le message les nomme), une caméra prise par un autre programme, débranchée en route, qui refuse ses formats, ou que Windows refuse ; une vidéo fermée, lue alors qu'on l'écrit ou écrite alors qu'on la lit, abîmée, d'un codec que ce système ne lit pas (hors de Windows, autre chose que l'AVI en MJPEG ou non compressé), une image d'une autre taille que la première, une cadence ou une qualité hors de leurs bornes. Le fichier lui-même, introuvable ou impossible à créer, lève l'erreur −3 ; une image vide, l'erreur −15 de la famille Image. Une gestion d'erreur les attrape.

### Dans le code C++

Une caméra est un `flrt::Camera`, une vidéo un `flrt::Video` (`fl_video.h`) : des références, que leurs copies partagent. Chaque bloc est un appel :

```cpp
const flrt::Video create_f2 = flrt::video_create(join_f1, 25.0, 85, "VI « Main », bloc f2");
write_i2_count = flrt::video_write(reg_l1_t1, Image_i1_image, "VI « Main », bloc i2");
close_f3_path = flrt::video_close(reg_l1_t1, "VI « Main », bloc f3");
camera_read_m2_image = flrt::camera_read(reg_l3_t1, 2000, camera_read_m2_number, camera_read_m2_seconds, camera_read_m2_skipped, camera_read_m2_timedout, "VI « Main », bloc m2");
```

`video_transport.cpp` et `video_avi.cpp` (l'espace `fl::vid`, dont `video_transport.h` déclare l'API) rejoignent les sources du programme, avec `image_codecs.cpp` ; le `CMakeLists.txt` généré les nomme aussi, et lie les fils d'exécution. Media Foundation est chargé à la demande, par le chemin du système : rien de plus à lier sous Windows, et un Windows sans lui (une édition N sans le « Media Feature Pack ») le dit.

## Son

La famille **Son** (0.52), après Vidéo dans le menu de pose, lit et écrit des fichiers WAV, enregistre le micro, joue sur le haut-parleur, et crée, mesure et transforme des sons. Rien à installer : le WAV et les traitements sont écrits en C++17 dans `sound_codecs.cpp`, qui rejoint le code généré d'un projet qui s'en sert ; le micro et la sortie passent par le système lui-même, WASAPI sous Windows, ALSA sous Linux.

![Le VI principal de l'exemple DemoSon : « Générer un son » fait un la de 440 Hz, écrit en WAV, relu et comparé ; « Niveau du son » et « Son en tableau », suivi de « Fréquence dominante » ; deux notes mises bout à bout, réunies en stéréo et écrites ; une gestion d'erreur qui joue la mélodie et enregistre le micro. Le fil d'un son est un ruban rouge brique, son âme rythmée](docs/son.png)

### Le fil « son »

Un **son** est une valeur, comme une image : des échantillons, en flottants, sur une ou plusieurs voies (1 : mono ; 2 : stéréo, la gauche puis la droite ; jusqu'à 32), pris à une fréquence d'échantillonnage, un nombre entier de hertz (44 100 pour un CD, 48 000 pour une vidéo). La pleine échelle va de −1 à 1 : 0 dBFS.

- Il se copie comme un tableau, sans recopier ses échantillons : chaque bloc en produit de nouveaux, et rien ne les change en place. Il se compare (« Égal ? »), se range dans une variable, une file d'attente, le champ d'un cluster ou l'attribut d'une classe, et passe par une borne à un sous-VI.
- Il n'a pas de valeur à écrire : pas de constante, et une variable part vide, « son vide ». « Afficher » le résume : « son de 1 s, 44100 Hz, mono ».
- Il ne forme pas de tableau, et n'a pas d'ordre. Pour en amasser plusieurs, « Mettre bout à bout » sur un registre à décalage, qui part d'un son vide.
- Un son tient au plus 268 millions d'échantillons, toutes voies comprises (un gigaoctet) : 50 minutes de stéréo à 44,1 kHz. Une valeur au-delà de ±1 est gardée telle quelle, et écrêtée seulement quand elle part vers un WAV en entiers ou vers une sortie.

### Fichier

- **« Lire un son »** : un WAV, quelle que soit son extension. Le PCM de 8, 16, 24 et 32 bits, et les flottants de 32 et 64 bits, de 1 à 32 voies ; l'en-tête simple ou étendu (WAVE_FORMAT_EXTENSIBLE), des bits utiles dans un contenant plus grand (12 bits dans 16) ; le RF64, le WAV de plus de 4 Go ; les blocs que Filaire ne lit pas (LIST, les métadonnées) sont sautés ; un WAV dont l'écriture a été interrompue, et dont l'en-tête ne dit pas la taille, se lit jusqu'au bout du fichier. Le A-law, le µ-law, l'ADPCM et le MP3 dans un WAV se refusent, en le disant.
- **« Écrire un son »** : au choix, PCM 16 bits (celui d'un CD), 24 bits, ou flottants de 32 bits, sans perte. Au-delà de deux voies, l'en-tête étendu, les voies placées comme celles d'un 5.1 (six voies) ou d'un 7.1 (huit). Rend le chemin, pour enchaîner : « Lire un son » câblé derrière relit ce qui vient d'être écrit.

### Micro et haut-parleur

- **« Lister les périphériques audio »** : les entrées (micros, entrées ligne) et les sorties (haut-parleurs, casques, écrans HDMI), par leur nom : sous Windows, ceux des réglages du son (« Microphone (Realtek Audio) ») ; sous Linux, les noms ALSA (« default », « hw:CARD=PCH,DEV=0 »).
- **Une entrée, une sortie** se désigne vide (celle du système), par son numéro dans cette liste, depuis 0, par son nom, ou par une partie de son nom, sans la casse des lettres sans accent ; sous Linux, aussi par un nom ALSA que la liste ne donne pas (« hw:1,0 », « plughw:CARD=USB »).
- **« Enregistrer un son »** : le micro pendant une durée (jusqu'à une heure), rendu quand c'est fini, à la fréquence et aux voies demandées, quoi que le micro envoie. Sous Windows, le son du micro arrive au format du mélange de Windows, et Filaire le convertit ; sous Linux, ALSA le convertit.
- **« Jouer un son »** : en attendant la fin (le bloc rend la main quand le son est fini) ou tout de suite, le son continuant derrière, sur un fil d'exécution à lui, pendant que le programme avance. Un autre son joué remplace celui-là ; **« Arrêter le son »** l'arrête, et dit s'il jouait encore ; la fin du programme l'arrête aussi. Le bloc rend le son joué, pour ordonner la suite : un bloc câblé à sa sortie s'exécute après lui.
- Sous Windows, le micro doit être permis aux applications de bureau (Paramètres > Confidentialité > Microphone) ; sous Linux, l'utilisateur doit être du groupe « audio » quand le système le demande. Un périphérique pris par un autre programme (en mode exclusif, sous Windows), débranché en route ou qui ne répond plus, se dit ; un son joué sans attendre dont la sortie lâche le dit au son suivant, ou à « Arrêter le son ».

### Créer et mesurer

- **« Générer un son »** : un son de test, la même forme sur chaque voie, comme les signaux de la famille Signal : sinus, carré (à 50 %), triangle, dents de scie, bruit blanc (uniforme entre −amplitude et amplitude) ou silence. De quoi faire un bip, une alarme, un signal de mesure.
- **« Niveau du son »** : la valeur efficace (RMS) et la crête, sur toutes ses voies, en valeur et en dBFS : un sinus qui atteint la pleine échelle a une crête de 0 dBFS et une valeur efficace de −3,01 dBFS ; le silence, −∞.
- **« Propriétés du son »** : la fréquence d'échantillonnage, le nombre de voies, le nombre d'échantillons de chaque voie, la durée ; 0 partout pour le son vide, que « vide ? » signale.
- **« Son en tableau »** : les valeurs d'une voie (0 : la première, la gauche d'un son stéréo ; −1 : la moyenne des voies), en flottants de −1 à 1, et la fréquence d'échantillonnage : de quoi passer le son aux familles Signal et Analyse, « Fréquence dominante », « Spectre d'amplitude », les filtres, les statistiques. **« Tableau en son »** fait le chemin inverse : un son mono, que « Réunir en stéréo » peut associer à un autre.

### Transformer

- **« Extraire une partie »** : depuis un début, pendant une durée, en secondes, arrondies à l'échantillon ; une durée négative va jusqu'au bout.
- **« Mettre bout à bout »** : le second son après le premier, de même fréquence et de mêmes voies. Un son vide laisse l'autre tel quel.
- **« Changer le volume »** : un gain en décibels ; −6 dB divise à peu près l'amplitude par deux, −∞ donne le silence.
- **« Rééchantillonner »** : à une autre fréquence (0 : la même), par un filtre en sinus cardinal fenêtré, qui retire ce que la nouvelle fréquence ne peut pas porter (le repli est à −100 dB et plus bas) ; et à un autre nombre de voies (0 : le même) : d'une voie à plusieurs, la même sur chacune ; de plusieurs à une, leur moyenne ; sinon les premières, et du silence pour celles qui s'ajoutent. « Mettre bout à bout » et « Réunir en stéréo » demandent deux sons accordés : ce bloc les accorde.
- **« Réunir en stéréo »** : la gauche et la droite, la première voie de chacun de deux sons de même fréquence, le plus court complété de silence.

### Erreurs

L'erreur **−17** : un son vide là où il en faut un, un WAV abîmé, compressé ou trop long (le message dit lequel et ce qui ne va pas), un format, une forme ou une voie inconnus, une fréquence d'échantillonnage qui n'est pas un nombre entier de hertz de 1 à 1 000 000, plus de 32 voies, deux sons qui ne s'accordent pas ; aucun micro ou aucune sortie, un numéro ou un nom qui n'en désigne aucune (le message nomme ceux qui existent), un périphérique pris par un autre programme, débranché, bloqué, ou que Windows refuse. Le fichier lui-même, introuvable ou impossible à écrire, lève l'erreur −3. Une gestion d'erreur les attrape.

### Dans le code C++

Un son est un `flrt::Sound` (`fl_sound.h`) : une valeur, dont les copies partagent les échantillons, que rien ne change. Chaque bloc est un appel :

```cpp
const flrt::Sound generate_g1 = flrt::sound_generate(std::string("sinus"), 440.0, 0.5, 1.0, 44100.0, 1, "VI « Main », bloc g1");
const std::string write_w1 = flrt::sound_write(generate_g1, join_f1, std::string("32 bits flottants"), "VI « Main », bloc w1");
flrt::sound_to_array(generate_g1, 0, to_array_a1_values, to_array_a1_rate, "VI « Main », bloc a1");
flrt::sound_play(stereo_m1, std::string(""), true, "VI « Main », bloc e4");
```

`sound_codecs.cpp` et `sound_transport.cpp` (l'espace `fl::snd`, dont `sound_transport.h` déclare l'API) rejoignent les sources du programme ; le `CMakeLists.txt` généré les nomme aussi, et lie les fils d'exécution (celui du son joué sans attendre). WASAPI est appelé par COM, `ole32.dll` chargée à la demande depuis le dossier du système ; ALSA, `libasound.so.2`, de même : un Linux sans elle (un serveur sans son) le dit, et le reste du programme marche. `fl::snd::Clip` y est un son nu (sa fréquence, ses voies, ses échantillons entrelacés) : un nœud de code peut s'en servir, par `son.clip()`, et en faire un son, `flrt::Sound(clip)`.

## Wi-Fi

La famille **Wi-Fi** (0.53), après Son dans le menu de pose, lit les réseaux que voit le PC et fait les calculs de leur RSSI, la puissance reçue d'un point d'accès. Rien à installer : les réseaux se lisent par l'API du système, Native Wifi sous Windows (`wlanapi.dll`, cherché à la demande), nl80211 sous Linux (une socket netlink, sans libnl ni iw) ; les calculs et la lecture des trames sont écrits en C++17 dans `wifi_calc.cpp`, qui rejoint le code généré. Aucun nouveau type de fil : les blocs rendent des chaînes, des nombres et des tableaux.

![Le VI principal de l'exemple DemoWifi : « Calibrer le modèle » sur des mesures enregistrées ; « Lisser le RSSI » par la médiane glissante, puis « Lisser le RSSI pas à pas » dans une boucle For, sur un registre à décalage ; « Distance d'après le RSSI », « dBm en mW » et « Position par trilatération » pour trois points d'accès ; puis, dans une gestion d'erreur, les interfaces, les réseaux visibles et le réseau connecté.](docs/wifi.png)

### Réseaux

- **« Lister les interfaces Wi-Fi »** : leurs noms, sous Windows ceux du gestionnaire de périphériques (« Intel(R) Wi-Fi 6 AX201 160MHz »), sous Linux ceux du noyau (« wlan0 », « wlp2s0 »). Un tableau vide s'il n'y en a aucune. Les autres blocs désignent une interface vide (la première), par son numéro dans cette liste, depuis 0, par son nom ou par une partie de son nom.
- **« Lister les réseaux Wi-Fi »** : les points d'accès que voit l'interface, du plus fort au plus faible, en tableaux de même longueur : leur nom (le SSID ; vide pour un réseau caché ; un octet qui n'est pas de l'UTF-8 s'écrit `\xNN`), leur BSSID, leur RSSI en dBm, leur canal, leur bande, leur sécurité et l'âge de la mesure, en secondes. Un même réseau a souvent plusieurs points d'accès, chacun à son BSSID : une box et ses répéteurs, ses bandes de 2,4 et 5 GHz.
- **« nouveau balayage ? »** vrai : un balayage, attendu jusqu'à sa fin (quelques secondes ; 10 au plus) ; faux : les réseaux tels que le système les a vus en dernier, aussitôt. Sous Linux, un balayage demande les droits d'administrateur : sans eux, le bloc lit ce que le système a vu récemment (NetworkManager balaie de lui-même), et l'âge dit de quand date chaque mesure.
- **La sécurité** se lit dans les éléments RSN et WPA des trames : « ouvert », « WEP », « WPA », « WPA2 », « WPA3 », leurs mélanges (« WPA2/WPA3 », le mode de transition), leurs versions « Entreprise » (802.1X), « WPA3-Entreprise 192 bits », « OWE » (le réseau ouvert chiffré).
- **« Réseau Wi-Fi connecté »** : le nom, le BSSID, le RSSI, le canal, la bande et la sécurité du point d'accès auquel l'interface est associée, et le débit de la liaison en Mbit/s ; « connecté ? » faux, le reste vide et le RSSI NaN, si elle ne l'est à aucun.
- **« Mesurer le RSSI »** : celui d'un point d'accès désigné par son BSSID (« 3c:a6:2f:12:34:56 », ou « 3C-A6-2F-12-34-56 »), ou d'un réseau désigné par son nom, son point d'accès le plus fort ; NaN, et « trouvé ? » faux, si le balayage ne l'a pas vu.
- Sous **Windows 11** (24H2 et après), lister les réseaux et lire la connexion demandent l'accès à la localisation : Paramètres > Confidentialité et sécurité > Localisation, « Services de localisation », puis « Autoriser les applications de bureau à accéder à votre emplacement ». Sans lui, le bloc lève l'erreur −18 et le dit.

### Puissance et lissage

- **« dBm en mW »**, **« mW en dBm »** : 0 dBm vaut 1 mW, −30 dBm 0,001 mW ; 10 dB de moins, dix fois moins de puissance. Sur un nombre ou, élément par élément, sur un tableau.
- **« Lisser le RSSI »** : une série de mesures, mesure par mesure, sur une fenêtre de N : la moyenne glissante des N dernières, leur médiane (qui ignore une mesure aberrante : une porte qui se ferme, quelqu'un qui passe), ou la moyenne exponentielle (α = 2/(N + 1)). La moyenne se fait en dBm, comme le modèle de propagation l'attend. Une mesure NaN, un balayage qui n'a pas vu le réseau, est sautée.
- **« Lisser le RSSI pas à pas »** : un pas de la moyenne exponentielle, pour une boucle : le lissé précédent sur un registre à décalage, la nouvelle mesure, et « recommencer ? » vrai au premier tour (i = 0).

### Distance et position

- **Le modèle log-distance** : RSSI = RSSI à 1 m − 10·n·log₁₀(d), d en mètres. Le RSSI à 1 m vaut −40 dBm environ pour une box ; l'exposant n, 2 en espace libre, de 2,5 à 4 dans un bâtiment. **« Distance d'après le RSSI »** l'applique dans un sens, **« RSSI attendu à une distance »** dans l'autre ; sur un nombre ou sur un tableau.
- **« Calibrer le modèle »** : mesurez le RSSI à des distances connues (1, 2, 4, 8 m, plusieurs fois chacune) ; le bloc ajuste le modèle à ces mesures, par les moindres carrés, et rend le RSSI à 1 m, l'exposant et l'écart type des mesures autour du modèle, en dB. Sans calibrage, une distance estimée peut varier du simple au double d'une pièce à l'autre.
- **« Position par trilatération »** : les positions de trois points d'accès ou plus (X et Y, en mètres, sur un plan) et leurs distances donnent la position qui s'accorde le mieux à toutes, aux moindres carrés ; « écart » dit à quel point les distances s'accordent. Les points d'accès ne doivent pas être alignés : la position aurait alors deux solutions, de part et d'autre de leur droite.

### Erreurs

L'erreur **−18** : aucune interface Wi-Fi (le message dit pourquoi : pas de carte, pas de pilote, le service « Configuration automatique WLAN » arrêté), une interface éteinte ou sa radio coupée (mode avion), Windows qui refuse l'accès aux réseaux (la localisation), une fenêtre de lissage hors de 1 à 1 000 000, un exposant qui n'est pas positif, une distance qui ne l'est pas, des tableaux de longueurs différentes, moins de deux distances différentes pour calibrer, moins de trois points d'accès ou des points alignés pour une position. « Lister les interfaces Wi-Fi » ne lève d'erreur que si le système ne répond pas.

### Dans le code C++

Chaque bloc est un appel ; les conversions et le modèle, sur un tableau, passent par `flrt::map_n` :

```cpp
flrt::wifi_scan(std::string(""), true, scan_e3_names, scan_e3_bssids, scan_e3_rssi, scan_e3_channels, scan_e3_bands, scan_e3_security, scan_e3_ages, "VI « Main », bloc e3");
flrt::wifi_calibrate(f64_array_k1, f64_array_k2, calibrate_b1_at1m, calibrate_b1_n, calibrate_b1_sigma, "VI « Main », bloc b1");
const double smooth_step_i3 = flrt::wifi_smooth_step(reg_l1_t2, elem_l1_t1, eq_i1, 5, "VI « Main », bloc i3");
flrt::wifi_trilaterate(f64_array_k6, f64_array_k7, distance_b3, trilaterate_b4_px, trilaterate_b4_py, trilaterate_b4_residual, "VI « Main », bloc b4");
```

`wifi_calc.cpp` et `wifi_transport.cpp` (l'espace `fl::wifi`, dont `wifi_transport.h` déclare l'API) rejoignent les sources du programme ; le `CMakeLists.txt` généré les nomme aussi, sans rien lier de plus.

## Bluetooth

La famille **Bluetooth** (0.54), après Wi-Fi dans le menu de pose, cherche les appareils Bluetooth que voit le PC, mesure leur RSSI et écoute les annonces des appareils BLE. Rien à installer : sous Windows, l'API Bluetooth (`BluetoothApis.dll`) pour les appareils classiques et WinRT (`combase.dll`) pour le BLE, cherchées à la demande dans le dossier du système ; sous Linux, BlueZ, le service Bluetooth, à travers le bus système D-Bus, dont le protocole est écrit en C++17 dans `bluetooth_calc.cpp`, sans libdbus ni bluetoothctl. Aucun nouveau type de fil pour ces blocs-là : ils rendent des chaînes, des nombres et des tableaux ; la connexion à un appareil (0.58), dans la même famille, a le sien (voir « Connexion à un appareil BLE (GATT) »).

![Le VI principal de l'exemple DemoBluetooth : « Lire un iBeacon » sur les données du fabricant d'une annonce ; « Médiane » de mesures enregistrées du RSSI, « Distance d'après le RSSI » avec la puissance à 1 m de la balise, puis la proximité par deux comparaisons ; et, dans une gestion d'erreur, « Lister les adaptateurs Bluetooth », « Chercher les appareils Bluetooth » et le plus fort mis en texte, « Écouter les annonces BLE » et une boucle For qui compte les iBeacon parmi elles.](docs/bluetooth.png)

### Classique ou BLE

Le Bluetooth **classique** (BR/EDR) relie les casques, les téléphones, les autoradios : il répond quand on le cherche. Le **BLE** (Bluetooth Low Energy) sert aux balises, aux montres et aux capteurs : ils annoncent leur présence plusieurs fois par seconde, sans qu'on le leur demande, et leurs annonces portent des données. Un téléphone fait les deux.

### Appareils

- **« Lister les adaptateurs Bluetooth »** : leurs noms (sous Linux, ceux du noyau : « hci0 » ; sous Windows, celui de la radio, souvent le nom du PC) et leurs adresses. Les autres blocs désignent un adaptateur par son numéro dans cette liste, depuis 0, par son nom ou par son adresse ; vide : le premier. Sous Windows, le BLE passe par l'adaptateur par défaut.
- **« Chercher les appareils Bluetooth »** : les appareils vus pendant la durée, du plus fort au plus faible, en tableaux de même longueur : leur nom (vide s'il ne l'a pas dit), leur adresse (« C0:FF:EE:00:00:01 »), leur RSSI en dBm, leur type (« classique », « BLE », « classique et BLE ») et leur catégorie, tirée de la classe d'un appareil classique ou de l'apparence d'un appareil BLE : « téléphone », « ordinateur portable », « casque micro », « écouteurs », « montre », « clavier », « souris », « balise »… ; vide si l'appareil ne la dit pas. Un appareil connecté compte, même s'il ne répond pas à la recherche ; son RSSI est alors NaN. Le type de recherche : « tous », « classiques » ou « BLE ». Sous Windows, la recherche classique dure un multiple de 1,28 s.
- **« Mesurer le RSSI d'un appareil »** : celui d'un appareil désigné par son adresse (« C0:FF:EE:00:00:01 », « c0-ff-ee-00-00-01 » ou « c0ffee000001 ») ou par son nom, sans tenir compte de la casse, mesuré pendant la durée : chaque mesure et son instant, en secondes depuis le début, et leur médiane, qui ignore une mesure aberrante ; « trouvé ? » faux, la médiane NaN et les tableaux vides s'il n'a pas été vu. Un appareil ne dit souvent son nom qu'au bout d'un moment : les mesures d'avant comptent.
- **Une adresse qui change** : un téléphone ou une montre récente change d'adresse BLE toutes les quelques minutes, pour ne pas être suivi ; désignez-le par son nom. Une balise garde la sienne.
- Sous **Windows**, le RSSI ne se mesure que pour un appareil BLE : Windows ne le donne pas pour un appareil classique, et « Mesurer le RSSI d'un appareil » le dit par une erreur. Sous **Linux**, BlueZ ne signale un RSSI que s'il change : deux mesures égales de suite n'en font qu'une, sauf pour un appareil qui annonce des données, que BlueZ signale à chaque annonce.

### Annonces BLE

- **« Écouter les annonces BLE »** : les annonces reçues pendant la durée, une par élément, dans l'ordre où elles arrivent : leur instant, l'adresse et le nom de l'appareil (le dernier qu'il a dit), le RSSI, la puissance d'émission annoncée (NaN si l'annonce ne la dit pas), les données du fabricant en hexadécimal (l'identifiant du fabricant, le poids faible d'abord : « 4c00… » pour Apple, puis ses données), les données de service (« UUID=hexadécimal ») et les UUID des services annoncés ; plusieurs séparés par « ; ». « appareil » vide : tous ; sinon l'adresse ou le nom de l'un d'eux.
- **« Lire un iBeacon »** : ce que disent les données du fabricant d'une balise iBeacon, le format d'Apple que suivent la plupart des balises : son UUID (celui d'un lieu ou d'une entreprise), son major et son minor (un bâtiment, une salle…) et sa puissance mesurée à 1 m, en dBm ; « iBeacon ? » faux si les données n'en sont pas. Les données avec l'identifiant d'Apple (« 4c000215… ») ou sans lui (« 0215… »).
- **Le RSSI d'une balise** se lisse par « Lisser le RSSI » et se change en distance par « Distance d'après le RSSI », de la famille Wi-Fi, la puissance à 1 m de la balise servant de RSSI à 1 m : les calculs sont ceux du Wi-Fi, tels quels.

### Erreurs

L'erreur **−19** : aucun adaptateur (pas de clé ni de carte Bluetooth, ou pas de pilote), un adaptateur éteint (« bluetoothctl power on » l'allume, sous Linux) ou bloqué (le mode avion), pas de bus système D-Bus ou pas de BlueZ (« sudo systemctl start bluetooth »), BlueZ qui refuse l'accès ou la recherche, Windows qui refuse l'écoute (le Bluetooth désactivé, une stratégie, votre accord demandé), une durée hors de 0 à 3600 s, un appareil à mesurer non désigné, des données qui ne sont pas de l'hexadécimal. « Lister les adaptateurs Bluetooth » ne lève d'erreur que si le système ne répond pas.

### Dans le code C++

Chaque bloc est un appel :

```cpp
flrt::bt_scan(std::string(""), 4.0, std::string("tous"), scan_e4_names, scan_e4_addresses, scan_e4_rssi, scan_e4_kinds, scan_e4_categories, "VI « Main », bloc e4");
rssi_b4_rssi = flrt::bt_rssi(std::string(""), std::string("Balise"), 3.0, rssi_b4_samples, rssi_b4_times, rssi_b4_found, rssi_b4_name, rssi_b4_address, "VI « Main », bloc b4");
flrt::bt_listen(std::string(""), 2.0, std::string(""), listen_e19_times, listen_e19_addresses, listen_e19_names, listen_e19_rssi, listen_e19_tx, listen_e19_manufacturer, listen_e19_service, listen_e19_uuids, "VI « Main », bloc e19");
flrt::bt_ibeacon(elem_l1_t1, ibeacon_i1_valid, ibeacon_i1_uuid, ibeacon_i1_major, ibeacon_i1_minor, ibeacon_i1_power, "VI « Main », bloc i1");
```

`bluetooth_calc.cpp` et `bluetooth_transport.cpp` (l'espace `fl::bt`, dont `bluetooth_transport.h` déclare l'API) rejoignent les sources du programme ; le `CMakeLists.txt` généré les nomme aussi, sans rien lier de plus. Sous Linux, le programme parle au bus système par une socket Unix, comme `busctl`, et s'y présente sous son identité (EXTERNAL) : ce que la règle de BlueZ permet à l'utilisateur, il le peut.

## Connexion à un appareil BLE (GATT)

Les groupes **Connexion GATT** et **Mesures standard** (0.58) de la famille Bluetooth se connectent à un appareil BLE, lisent et écrivent ses caractéristiques et reçoivent ses notifications. Rien à installer : sous Linux, BlueZ, à travers le bus système D-Bus, comme les blocs de la 0.54 ; sous Windows, WinRT, cherché à la demande dans `combase.dll` (Windows 10 version 1703 ou plus récent).

![Le VI principal de l'exemple DemoGatt : dans une gestion d'erreur, « Connecter un appareil BLE » sur le nom « Cardio », puis, au fil bleu de l'appareil, « Lister les caractéristiques », deux « Lire une caractéristique » (le nom, 2a00 ; la batterie, 2a19, dont « Octet » prend la valeur), « Activer les notifications » sur 2a37, une boucle For de dix tours où « Attendre une notification » et « Décoder la fréquence cardiaque » donnent les battements par minute, et « Déconnecter l'appareil BLE ».](docs/gatt.png)

### Le GATT

Un appareil BLE range ce qu'il sait en **services** (la batterie, la fréquence cardiaque, les informations sur l'appareil…), et chaque service en **caractéristiques** : une valeur, que l'on lit, que l'on écrit, ou que l'appareil envoie quand elle change (une notification). Chacune se désigne par un UUID : court pour celles que le Bluetooth normalise (« 2A19 », le niveau de batterie ; « 2A37 », la mesure de fréquence cardiaque), entier pour les autres (« 6e400003-b5a3-f393-e0a9-e50e24dcca9e »). La casse et la forme ne comptent pas : « 2A19 », « 0x2a19 » et « 00002a19-0000-1000-8000-00805f9b34fb » désignent la même.

### Le fil « appareil BLE »

- « Connecter un appareil BLE » le rend ; les autres blocs du groupe le prennent et le rendent tel quel, de quoi les enchaîner dans l'ordre voulu. Bleu, fin : une référence, comme une caméra ; ses copies désignent la même connexion.
- Une variable, une globale, une broche de nœud de code peuvent être un appareil BLE : il part non connecté, n'a pas de constante, ne forme pas de tableau et ne va pas dans une file d'attente. Il se passe à une tâche : les blocs de deux tâches sur le même appareil passent l'un après l'autre, et une attente de notification n'empêche pas l'autre tâche de lire ou d'écrire.

### Se connecter

- **« Connecter un appareil BLE »** : l'appareil, désigné par son adresse (« C0:FF:EE:00:00:01 », « c0-ff-ee-00-00-01 » ou « c0ffee000001 ») ou par son nom (exact, ou sans tenir compte de la casse) ; l'adaptateur, comme pour les blocs de la 0.54 (vide : le premier). Un appareil que le système ne connaît pas encore est d'abord cherché, le temps du délai, en millisecondes (10 s par défaut ; −1 : une heure). Rend aussi le nom et l'adresse de l'appareil.
- Un appareil BLE connecté à un téléphone ne s'annonce souvent plus, et ne se trouve donc pas : déconnectez-le d'abord de son application.
- **« Lister les caractéristiques »** : les caractéristiques de l'appareil, en tableaux de même longueur, dans l'ordre de l'appareil : l'UUID de leur service et le leur, leur nom quand il est connu (« Niveau de batterie », « Nom de l'appareil », « Émission du port série (notifications) »…) et ce qu'elles permettent (« lecture, notification », « écriture sans réponse »…). Elles sont lues à la connexion : ce bloc ne demande rien à l'appareil. Sous Windows, les services que Windows se réserve (claviers, souris) n'y sont pas.

### Lire et écrire

- **« Lire une caractéristique »** : sa valeur, lue sur l'appareil, jamais dans un cache du système. **« Écrire une caractéristique »** : ces octets ; « avec réponse ? » vrai, l'appareil confirme, et une écriture qu'il refuse le dit ; faux, plus rapide et sans confirmation, ce qu'il faut à une caractéristique qui n'offre que l'écriture sans réponse. Chacune attend la réponse au plus 30 s.
- **Des octets dans une chaîne**, comme ceux des liaisons (0.35) : « Octet » en prend un, « Octets en nombres » les lit en nombres (le GATT met le poids faible en tête), « Octets en hexadécimal » les montre ; « Hexadécimal en octets » et « Nombres en octets » en font pour une écriture. Un texte (le nom de l'appareil, 2a00 ; son fabricant, 2a29) se lit et s'écrit tel quel.
- « service », facultatif, départage deux caractéristiques du même UUID dans deux services ; vide : le premier service qui l'a.
- **Un port série BLE** : beaucoup de cartes (nRF, ESP32) offrent celui de Nordic : on écrit dans 6e400002-b5a3-f393-e0a9-e50e24dcca9e et l'on reçoit par les notifications de 6e400003-…, un texte qui se lit tel quel.

### Notifications

- **« Activer les notifications »** demande à l'appareil d'envoyer chaque nouvelle valeur de la caractéristique : ses notifications, ou ses indications si elle n'a que celles-ci. « activer ? » faux les arrête ; celles qui attendent restent.
- **« Attendre une notification »** prend la plus ancienne valeur reçue et pas encore prise, attendue au plus le délai, en millisecondes (−1 : sans fin ; 0 : sans attendre). Une boucle qui l'appelle reçoit chaque valeur, dans l'ordre, sans en perdre : elles attendent pendant que le diagramme fait autre chose, jusqu'à 10 000 par caractéristique (au-delà, la plus ancienne se perd). Faute de valeur à temps : une valeur vide et « reçue ? » faux. Dans une tâche priée de s'arrêter, l'attente tourne court.

### Mesures standard

- **« Décoder la fréquence cardiaque »** : une mesure de la caractéristique 2a37 (service 180d), celle des ceintures et des montres : les battements par minute, sur 8 ou 16 bits ; le contact avec la peau, quand le capteur le mesure ; l'énergie dépensée depuis la remise à zéro, en kJ (−1 si la mesure ne la dit pas) ; les intervalles RR, d'un battement au suivant, en secondes.
- **« Décoder un nombre IEEE 11073 »** : le nombre des appareils de santé et de sport (la température d'un thermomètre, 2a1c, à la position 1, après ses drapeaux ; une tension artérielle, 2a35 ; une glycémie, 2a18), sur 32 bits (FLOAT) ou 16 bits (SFLOAT) : une mantisse et une puissance de 10. NaN pour « pas un nombre » et les valeurs réservées, ±∞ pour l'infini.

### Se déconnecter

« Déconnecter l'appareil BLE » arrête les notifications et déconnecte l'appareil, pour toutes ses copies : une attente dans une autre tâche tourne court, et lève une erreur. Sans lui, l'appareil se déconnecte de lui-même quand plus rien ne s'en sert, à la fin du programme au plus tard. Un appareil déjà connecté avant « Connecter un appareil BLE » (par le système, ou par un autre programme) le reste : seul ce programme le lâche.

### Erreurs

L'erreur **−19**, comme pour les blocs de la 0.54 : un appareil qui n'est pas vu, ou qui ne répond pas à temps ; pas d'adaptateur, ou un adaptateur éteint ; une caractéristique que l'appareil n'a pas, ou qui ne se lit, ne s'écrit ou ne notifie pas de cette façon ; un appareil qui demande un appairage (appairez-le d'abord : dans Paramètres > Bluetooth et appareils sous Windows, par `bluetoothctl pair` sous Linux) ou qui refuse, le message disant son code d'erreur ATT ; un appareil qui s'est déconnecté en cours de route ; « Attendre une notification » sans « Activer les notifications » ; une mesure trop courte pour ce que ses drapeaux annoncent.

### Dans le code C++

Chaque bloc est un appel ; le bloc rend le même appareil qu'il a reçu :

```cpp
connect_e2_out = flrt::bt_connect(std::string(""), std::string("Cardio"), 10000, connect_e2_name, connect_e2_address, "VI « Main », bloc e2");
read_e12_value = flrt::bt_read(read_e9_out, std::string("2a19"), std::string(""), "VI « Main », bloc e12");
flrt::bt_notify(read_e12_out, std::string("2a37"), true, std::string(""), "VI « Main », bloc e16");
wait_i1_value = flrt::bt_wait(reg_l1_t1, std::string("2a37"), 5000, std::string(""), wait_i1_received, "VI « Main », bloc i1");
flrt::bt_disconnect(reg_l1_t1);
```

`flrt::BleDevice` partage la connexion entre ses copies, comme `std::shared_ptr` ; la dernière qui disparaît déconnecte l'appareil. Sous Linux, la connexion passe par les objets de BlueZ (`org.bluez.Device1`, `org.bluez.GattCharacteristic1`) ; sous Windows, par `Windows.Devices.Bluetooth.GenericAttributeProfile`, appelé depuis un fil à lui (dans l'appartement multithread de COM), quel que soit celui du programme.

## Nombres

Un nombre a un type : ce qu'il peut valoir, et la place qu'il prend. Filaire en a dix depuis la 0.39, ceux du C++ et de LabVIEW.

| Type | Dans le C++ | Ce qu'il porte |
| --- | --- | --- |
| `I8`, `I16`, `I32`, `I64` | `int8_t`, `int16_t`, `int32_t`, `int64_t` | Un entier signé de 8, 16, 32 ou 64 bits : de −128 à 127 pour un `I8`, de −32 768 à 32 767 pour un `I16` |
| `U8`, `U16`, `U32`, `U64` | `uint8_t`, `uint16_t`, `uint32_t`, `uint64_t` | Un entier sans signe : de 0 à 255 pour un `U8`, l'octet ; de 0 à 65 535 pour un `U16` ; de 0 à 4 294 967 295 pour un `U32` |
| `SGL` | `float` | Un flottant simple précision : 32 bits, 7 chiffres |
| `DBL` | `double` | Un flottant double précision : 64 bits, 15 chiffres |

`I32` et `DBL` restent les types de départ : une constante entière neuve est un `I32`, une constante numérique un `DBL`, et un programme qui ne demande rien d'autre n'a pas changé. Les autres servent là où la taille compte : les octets d'une trame, un registre de 16 bits, un compteur qui dépasse deux milliards, un grand tableau de mesures en simple précision.

**Où un type se choisit.** Dans la liste « Type » d'une variable, d'une globale, d'une entrée ou d'une sortie de VI, d'un champ de cluster, des éléments d'une file d'attente, d'une broche de nœud de code : après les types d'avant viennent « Flottant simple (SGL) », puis les entiers, par taille. Une **constante** a le même choix dans ses propriétés, « Type » :

| Constante | Au départ | Peut devenir |
| --- | --- | --- |
| Constante entière | `I32` | `I8`, `U8`, `I16`, `U16`, `U32`, `I64`, `U64` |
| Constante numérique | `DBL` | `SGL` |
| Constante tableau d'entiers | tableau d'`I32` | un tableau de l'un de ces entiers : des octets (`U8`) pour une trame, `0x02 0xC8 0x64` |
| Constante tableau | tableau de `DBL` | tableau de `SGL` |

Un clic droit sur une entrée, « Créer une constante », lui donne d'office le type de l'entrée. La valeur d'une constante se saisit dans son type : ce qui dépasse est ramené à la borne (300 donne 255 dans un `U8`), et changer de type la convertit de même. Un entier de 64 bits se saisit en entier, jusqu'à 18 446 744 073 709 551 615.

Les fils gardent deux couleurs : bleu pour tous les entiers, orange pour les deux flottants. Le type exact se lit au survol d'une broche ou d'un fil, et sur la fiche du fil.

### Deux types dans un calcul

Un bloc qui calcule ou qui compare reçoit souvent deux nombres de types différents. Le résultat prend alors **le plus grand des deux** :

- un `DBL` avec quoi que ce soit donne un `DBL` ; sinon, un `SGL` avec un entier donne un `SGL` ;
- deux entiers de même signe : celui qui a le plus de bits (`U8` et `U16` donnent `U16`) ;
- un signé et un non signé : le signé, s'il est plus large (`I32` et `U8` donnent `I32`) ; sinon le signé de la taille au-dessus (`I8` et `U8` donnent `I16`, `I32` et `U32` donnent `I64`). Aucune des deux valeurs ne change ainsi : −1 reste −1 ;
- avec un `U64`, il n'y a pas de taille au-dessus : un `I64` et un `U64` donnent un `U64`, où −1 devient 18 446 744 073 709 551 615.

Le C et LabVIEW font un autre choix pour un signé et un non signé de même taille : ils rendent le non signé, et −1 y devient 4 294 967 295. Pour retrouver ce comportement, convertissez vous-même avant le calcul, par « Vers entier (U32) ».

L'entrée qui n'avait pas le type du résultat porte le point d'une conversion.

Gardent ainsi le type de ce qu'ils reçoivent : Additionner, Soustraire, Multiplier, Quotient et reste, Incrémenter, Décrémenter, Opposé, Valeur absolue, Max et min, Signe, Limiter et Carré. « Diviser », les racines, les puissances, les logarithmes, la trigonométrie et les arrondis calculent en double précision : un entier ou un flottant simple y est élargi, et leur résultat est un `DBL`. La division entière est « Quotient et reste ».

### Dans un même type, le débordement reboucle

Deux nombres de même type donnent un résultat de ce type, même s'il n'y tient pas : il **reboucle**, comme un compteur kilométrique.

| Calcul | Type | Résultat |
| --- | --- | --- |
| 200 + 100 | `U8` | 44 (300 − 256) |
| 127 + 1 | `I8` | −128 |
| 0 − 1 | `U8` | 255 |
| 4 000 000 000 × 3 | `U32` | 3 410 065 408 ; en `U64`, 12 000 000 000 |

C'est ce qu'attendent une somme de contrôle, un numéro de trame, un compteur de tics. Pour un calcul qui ne doit pas déborder, convertissez d'abord vers un type plus large. L'opposé d'un entier sans signe reboucle aussi (celui de 1 est 255 en `U8`), et sa valeur absolue est lui-même. Un flottant ne reboucle pas : il devient infini.

Le C++ généré fait de même. Un entier de 8 ou de 16 bits est ramené à son type après chaque opération, `static_cast<uint8_t>(a + b)`, car le C++ calcule ces petits entiers en `int`. Et l'option `-fwrapv`, que Filaire donne à g++ et à clang++ et qu'il écrit dans le `CMakeLists.txt` du projet, garantit qu'un entier signé reboucle lui aussi, là où la norme du C++ laisse le résultat indéfini. MSVC n'a pas cette option : le résultat y est celui du processeur, qui reboucle, sans que le compilateur le garantisse.

### Conversions

Une conversion se fait d'office quand un fil relie deux types différents : un point rouge marque alors la broche. Elle se fait aussi par un bloc, sans point : « Vers entier (I8) », « (U8) », « (I16) », « (U16) », « (I32) », « (U32) », « (I64) », « (U64) », « Vers flottant (SGL) » et « (DBL) », dans le groupe « Arrondis et conversions » de la famille Numérique. Les deux font le même calcul.

| De | Vers | Ce qui se passe |
| --- | --- | --- |
| Un flottant | un entier | Arrondi au plus proche, une moitié allant vers l'entier pair (2,5 donne 2 ; 3,5 donne 4), puis borné au type : 300,7 donne 255 en `U8`, −3 donne 0. « Pas un nombre » donne 0 |
| Un entier | un entier plus large, un flottant | La même valeur. Au-delà de 2⁵³, un entier de 64 bits perd ses derniers chiffres en `DBL` ; au-delà de 2²⁴, un entier en perd en `SGL` |
| Un entier | un entier plus petit, ou de même taille et de l'autre signe | Ses bits de poids faible, comme un cast du C : 300 donne 44 en `U8`, −1 donne 255, et 200 en `U8` donne −56 en `I8` |
| Un `DBL` | un `SGL` | Le flottant simple le plus proche |

Un flottant est borné parce qu'il mesure quelque chose : 300 °C ne doit pas devenir 44. Un entier ne l'est pas parce qu'on en découpe souvent un pour en garder les octets. Pour borner un entier, « Limiter », puis la conversion.

### Là où un nombre reste sur 32 bits ou en double

- **Fichiers INI et JSON** : ils lisent et écrivent des `I32` et des `DBL`. Un entier plus étroit, un flottant simple y passent seuls ; un `U32`, un `I64` ou un `U64` y est refusé, avec le remède : le convertir d'abord, par « Vers entier (I32) » ou « Vers flottant (DBL) ».
- **Formats** (« Formater », « Afficher selon un format », « Lire selon un format ») : `%d`, `%x` et les autres conversions d'entier travaillent sur 32 bits, `%f` et `%g` en double. Un entier plus large y est converti, avec son point. « Afficher », « Valeur en chaîne » et les sorties du VI principal écrivent, eux, tout nombre en entier.
- **Indices, tailles, compteurs** : l'indice d'un tableau, le N d'une boucle For, le numéro d'un tour restent des `I32`. Un octet câblé sur N y est élargi.
- **Complexes, matrices, algèbre, analyse, signal** : en double précision.

### Sur la ligne de commande

Une entrée du VI principal se lit dans son type : `--voie=0xFF` pour un `U8`, `--compteur=18446744073709551615` pour un `U64`, `--gain=0.1` pour un `SGL`, `--trame=0x02,200,0b1111` pour un tableau d'octets. Ce qui ne tient pas dans le type est refusé : `--voie=256 : entier 8 bits sans signe attendu`. Une sortie entière s'affiche dans sa base, dans la largeur de son type : `somme = 0x3E`.

## Mathématiques

La famille **Numérique** compte 60 blocs, en six groupes.

| Groupe | Blocs |
| --- | --- |
| Opérations | Additionner, Soustraire, Multiplier, Diviser, Quotient et reste, Incrémenter, Décrémenter, Opposé, Valeur absolue, Max et min, **Signe**, **Limiter**, **Inverse**, Nombre aléatoire |
| Puissances et logarithmes | **Carré**, Racine carrée, **Racine cubique**, **Racine n-ième**, Puissance, Exponentielle, Logarithme népérien, Logarithme décimal, **Logarithme binaire**, **Logarithme en base N** |
| Trigonométrie | Sinus, Cosinus, Tangente, **Arc sinus**, **Arc cosinus**, **Arc tangente**, Arc tangente (y, x), **Hypoténuse**, **Degrés en radians**, **Radians en degrés** |
| Hyperboliques | **Sinus**, **Cosinus** et **Tangente hyperboliques**, et leurs inverses : **Argument sinus**, **cosinus** et **tangente hyperbolique** |
| Arrondis et conversions | Arrondir, Arrondir vers −∞, Arrondir vers +∞, Vers entier (I32), Vers flottant (DBL) ; et, depuis la 0.39, Vers entier (I8), (U8), (I16), (U16), (U32), (I64), (U64), Vers flottant (SGL) |
| Complexes | Re/Im en complexe, Polaire en complexe, Partie réelle, Partie imaginaire, Module, Argument, Conjugué (0.17) |

En gras, ceux de la 0.9. S'y ajoutent la constante **e** (famille Constantes) et, dans la famille Comparaison, **Pas un nombre ?** et **Nombre fini ?**.

- Les angles sont en radians ; les deux blocs de conversion font le pont avec les degrés.
- Signe, Carré et Limiter gardent le type de ce qu'ils reçoivent : un entier reste un entier, un octet un octet (voir « Nombres »).
- « Limiter » ramène une valeur entre deux limites ; données à l'envers, elles sont remises dans l'ordre.
- « Logarithme en base N » prend la base 10 si rien n'y est câblé ; « Racine n-ième » la racine carrée. La racine n-ième d'un nombre négatif existe quand n est un entier impair : celle de −8, pour n = 3, vaut −2.
- **Hors de son domaine, une fonction ne lève pas d'erreur** : elle rend « pas un nombre » (arc sinus de 2, logarithme de −1, racine carrée de −8), ou l'infini (inverse de 0). « Pas un nombre ? » et « Nombre fini ? » permettent de le tester, et « Lever une erreur si » d'en faire une erreur.
- Dans le menu de pose et la palette, les noms d'usage mènent aux blocs : « arcsin », « asin », « sh », « argth », « log base », « clamp ».

**Sur des tableaux.** Ces blocs s'appliquent aussi à des tableaux de nombres, élément par élément (0.15) : voir « Calcul sur des tableaux entiers », plus bas. Seuls Quotient et reste, Max et min et Nombre aléatoire ne le font pas.

Les vecteurs et les matrices ont leur famille, « Algèbre ».

### Booléens et portes logiques

La famille **Booléen** compte Et, Ou, Ou exclusif, Non, et depuis la 0.23 **Non-et**, **Non-ou** et **Non-ou exclusif** (vrai quand ses deux entrées sont égales), plus « Tous vrais ? » et « Au moins un vrai ? » pour un tableau. Et, Ou, Non-et et Non-ou ont autant d'entrées que l'on veut ; tous s'appliquent aussi à des tableaux de booléens, élément par élément. En C++ : `!(a && b && c)`, `a == b`.

**Dessinés en portes logiques** (0.23, par défaut depuis la 0.28). Les sept blocs ont la forme de leur porte (formes ANSI) : le D du « et », le bouclier du « ou », sa double courbe pour le « ou exclusif », le triangle du « non », et une bulle au bout de ceux qui nient. Clic droit sur un bloc booléen, ou menu du workspace (⋯) : « Dessiner les blocs booléens avec leur symbole » revient aux pastilles ET, OU, NON-ET…, et « Dessiner les blocs booléens en portes logiques » aux portes. Le réglage vaut pour tout le workspace (`filaire.workspace.json` : `"gates": false` pour les pastilles ; absent, ce sont les portes), se retrouve au prochain lancement, et ne change que le dessin : le VI et son code restent les mêmes. Un workspace de la 0.23 à la 0.27 qui n'avait jamais choisi passe donc aux portes ; celui qui était revenu aux pastilles (`"gates": false`) les garde.

### Nombres complexes

Un complexe est un nombre de plus (0.17), « Complexe (CDB) » comme dans LabVIEW : `flrt::Complex` dans le code généré, autre nom de `std::complex<double>` (0.18). Son fil est violet, épais pour un tableau de complexes.

| Câblé | Rendu |
| --- | --- |
| « Multiplier » `1+2i` et « i » | `-2+1i` |
| « Racine carrée » `-4+0i` | `0+2i` ; d'un flottant −4, « pas un nombre » |
| « Additionner » `1+2i` et l'entier `3` | `4+2i` : l'entier devient un complexe |
| « Module » `3-4i` | `5` |
| « Re/Im en complexe » `[1; 2]` et `[0,5; -1]` | `[1+0.5i, 2-1i]` |
| « Exponentielle » d'un tableau de complexes | un tableau de complexes, élément par élément |

- **D'où vient un complexe.** De la « Constante complexe » (double-clic pour la saisir : `1+2i`, `3-0,5i`, `2i`, `-i`, `4` ; `j` vaut `i`, la virgule décimale est acceptée), de « i (unité imaginaire) », de « Re/Im en complexe » (des parties réelle et imaginaire) et de « Polaire en complexe » (d'un module et d'un argument en radians), ou d'une variable de type « Complexe (CDB) ». Un tableau de complexes se saisit dans la valeur initiale d'une variable : `1+2i; 3-4i`, sans espace dans un complexe.
- **Les blocs qui calculent en complexes** : Additionner, Soustraire, Multiplier, Diviser, Opposé, Carré, Inverse, Racine carrée, Puissance, Exponentielle, Logarithme népérien, décimal et en base N, Sinus, Cosinus, Tangente et leurs inverses, les six fonctions hyperboliques, Somme des éléments et Moyenne. Ils le font dès qu'un complexe arrive sur l'une de leurs entrées ; leurs autres entrées numériques et leur sortie deviennent complexes. Racine carrée, logarithmes et fonctions inverses prennent la détermination principale, comme le C++ et Python : la racine de −4 vaut 2i.
- **« Égal ? »**, « Différent ? », « Égal élément par élément ? », « Sélectionner », les blocs de tableau qui ne rangent pas (Construire, Indexer, Rechercher…) et « Afficher » acceptent des complexes.
- **Ce qui les refuse, avec un message** : les comparaisons d'ordre et « Trier » (les complexes n'ont pas d'ordre), les arrondis, Valeur absolue (prendre « Module »), Signe, Limiter, Max et min, Arc tangente (y, x), Hypoténuse, les bits, un indice, une variable flottante. Un complexe ne devient jamais un réel sans le dire : « Partie réelle » ou « Module ».
- Le programme écrit un complexe `1+2i`, `0.5-3i`, `-1+0i`, chaque partie comme un flottant.


## Tableaux

Un tableau est une suite de valeurs de même type. Son fil est **épais**, de la couleur de ses éléments ; un tableau de tableaux, donc à deux dimensions, se dessine d'un **trait double**. Une variable de type tableau porte son nom entre crochets, doublés à deux dimensions. Les indices partent de 0.

**D'où vient un tableau.** D'une « Constante tableau » (double-clic pour saisir ses valeurs), d'une variable dont la forme est « Tableau » dans ses propriétés, des blocs « Rampe » et « Initialiser un tableau », ou du tunnel de sortie indexé d'une boucle.

**Tunnels indexés.** Sur le bord d'une boucle, un tunnel indexé se reconnaît à son carré évidé marqué de crochets.

- En entrée, il reçoit un tableau et en donne **un élément par itération** : le premier au tour 0, le suivant au tour 1, et ainsi de suite.
- En sortie, il **réunit en un tableau** la valeur produite à chaque itération.
- Une boucle For s'arrête au bout du tableau qu'elle indexe : **N peut rester libre**. S'il y a plusieurs tableaux indexés, ou si N est câblé en plus, c'est le plus petit qui décide. Lue de l'intérieur, la borne N donne ce nombre de tours.
- Une boucle While ne s'arrête que sur sa condition : passé la fin du tableau, le tunnel donne 0, faux ou une chaîne vide.
- Deux boucles emboîtées et deux tunnels de sortie indexés donnent un tableau à deux dimensions. Dans l'autre sens, deux tunnels d'entrée indexés le parcourent rangée par rangée, puis élément par élément.

**Qui décide qu'un tunnel indexe.** Quand vous tirez un fil à travers le bord d'une boucle, Filaire choisit d'après ce que la destination attend :

- un tableau câblé sur une entrée qui attend une valeur simple est indexé ; câblé sur une entrée qui attend un tableau (« Somme des éléments »), il entre entier ;
- une valeur qui sort d'une boucle vers une entrée qui attend une valeur simple n'est pas réunie en tableau ;
- quand la destination accepte les deux (une variable de type automatique, « Afficher »), les habitudes de LabVIEW s'appliquent : une boucle For indexe les tableaux qui entrent et réunit ses sorties en tableau, une boucle While n'indexe rien ;
- un bloc que l'on déplace dans une boucle, ou hors d'une boucle, garde le type de ses fils : les tunnels créés au passage n'indexent pas.

Clic droit sur un tunnel pour changer d'avis : « Indexer le tableau » ou « Passer le tableau entier » en entrée, « Réunir les valeurs en tableau » ou « Garder la dernière valeur » en sortie. Les propriétés de la boucle offrent la même case, tunnel par tunnel.

**Blocs.** Catégorie « Tableau » de la palette.

| Pour | Blocs |
| --- | --- |
| Créer | Constante tableau (flottants, entiers, booléens, chaînes), Initialiser un tableau, Rampe |
| Lire | Taille du tableau, Indexer un tableau, Sous-tableau, Rechercher un élément |
| Transformer | Remplacer un élément, Ajouter un élément, Concaténer des tableaux, Trier, Inverser |
| Calculer | Somme des éléments, Moyenne, Max et min du tableau (avec leurs indices) |
| Afficher | Tableau en chaîne ; « Afficher » et les sorties du VI principal écrivent `[1, 2.5, 4]` |

Ces blocs s'adaptent au type des éléments : « Indexer un tableau » rend un flottant pour un tableau de flottants, une rangée pour un tableau à deux dimensions. « Sélectionner » accepte aussi des tableaux, et les comparaisons les comparent, en entier ou élément par élément (voir « Comparer des tableaux »).

« Indexer un tableau », « Sous-tableau », « Rechercher un élément », « Remplacer un élément » et « Ajouter un élément » se répètent par exemplaires : plusieurs éléments, plusieurs morceaux, plusieurs recherches, remplacements ou ajouts pour un seul bloc (voir « Blocs à exemplaires »).

**À savoir.**

- Aucun accès ne sort d'un tableau : lire en dehors donne 0, faux ou une chaîne vide ; remplacer en dehors ne change rien. Somme et moyenne d'un tableau vide valent 0.
- Un tableau d'entiers se convertit en tableau de flottants, et inversement, élément par élément ; la conversion est signalée comme les autres.
- Les blocs numériques (« Additionner », « Multiplier », « Sinus »…) s'appliquent à un tableau élément par élément : voir la section suivante.
- Un registre à décalage peut porter un tableau. Pour accumuler des valeurs, préférez pourtant le tunnel de sortie indexé : « Ajouter un élément » recopie le tableau à chaque tour.
- Saisie dans l'éditeur : les valeurs se séparent par un espace ou un point-virgule, la virgule décimale est acceptée (`1; 2,5; 4`) ; booléens `V` et `F` ; une chaîne par ligne ; pour deux dimensions, une rangée par ligne.
- Ligne de commande : `--mesures=1,2.5,4`, et `--mesures=` pour un tableau vide. Un tableau à deux dimensions garde sa valeur initiale.

### Calcul sur des tableaux entiers

Un bloc numérique qui reçoit un tableau de nombres là où il attend un nombre s'applique à chacun de ses éléments, et rend un tableau de même forme (0.15). Sans boucle :

| Câblé | Rendu |
| --- | --- |
| « Multiplier » `[1; 2; 3]` et `2` | `[2, 4, 6]` : le nombre vaut pour chaque élément |
| « Additionner » `[1; 2; 3; 4]` et `[10; 20; 30]` | `[11, 22, 33]` : élément par élément, à la taille du plus court |
| « Sinus » `[0; 1,5707963267949]` | `[0, 1]` |
| « Additionner » un tableau à deux dimensions et `0,5` | le tableau, chaque élément augmenté de 0,5 |

- Tous les blocs de la famille Numérique le font, sauf Quotient et reste, Max et min et Nombre aléatoire ; de même « Pas un nombre ? » et « Nombre fini ? », qui rendent un tableau de booléens, et, depuis la 0.16, « Et », « Ou », « Ou exclusif », « Non » et « Égal élément par élément ? ». Les autres comparaisons (« Égal ? », « Supérieur ? »…) comparent deux tableaux en entier : voir la section suivante.
- Les tableaux câblés sur un même bloc ont le même nombre de dimensions : un tableau à une dimension et un tableau à deux lèvent une erreur de type. Leurs tailles peuvent différer : le résultat a celle du plus court, rangée par rangée pour un tableau à deux dimensions, comme dans LabVIEW.
- Une matrice (0.19) n'est pas un tableau : « Additionner », « Multiplier » et les autres opérations y font le calcul matriciel (voir Algèbre) ; les autres blocs numériques s'appliquent à chacun de ses éléments, comme à un tableau à deux dimensions, et rendent un tableau.
- Les types suivent les mêmes règles qu'avec des nombres : des entiers donnent des entiers, un entier et un flottant donnent des flottants ; « Diviser » et « Racine carrée » rendent toujours des flottants.
- Le C++ généré applique l'expression du bloc à chaque élément, par `flrt::map_n`, sans boucle visible ni copie de plus : `flrt::map_n([](double e0, double e1) -> double { return e0 + e1; }, mesures, 0.5)`.

### Comparer des tableaux

Deux façons, comme dans LabVIEW (0.16) : en entier, ou élément par élément.

| Câblé | Rendu |
| --- | --- |
| « Égal ? » `[1; 2; 3]` et `[1; 2; 3]` | `true` : les deux tableaux en entier |
| « Inférieur ? » `[1; 2; 3]` et `[1; 2,5]` | `true` : le premier élément qui diffère décide, 2 < 2,5 |
| « Inférieur ? » `[1; 2]` et `[1; 2; 0]` | `true` : un tableau qui commence comme l'autre est le plus petit |
| « Égal élément par élément ? » `[1; 2; 3]` et `[1; 5; 3; 9]` | `[true, false, true]`, à la taille du plus court |
| « Égal élément par élément ? » `["ok"; "ko"; "ok"]` et `"ok"` | `[true, false, true]` |
| « Tous vrais ? » `[true, false, true]` | `false` |

- **En entier** : « Égal ? », « Différent ? », « Inférieur ? », « Inférieur ou égal ? », « Supérieur ? » et « Supérieur ou égal ? » rendent un booléen. Les tableaux se rangent comme les mots du dictionnaire : élément par élément jusqu'au premier qui diffère ; si l'un s'arrête avant, il est le plus petit. C'est l'ordre de `std::vector` en C++, et le mode « comparer des ensembles » de LabVIEW. Les deux tableaux ont le même nombre de dimensions et des éléments de même nature : des nombres (entiers et flottants mêlés), des chaînes (dans l'ordre de leurs octets UTF-8, qui est celui des caractères), des booléens (faux avant vrai). Un tableau et une valeur simple lèvent une erreur de type.
- **Élément par élément** : « Égal élément par élément ? » rend un tableau de booléens, de la forme des tableaux et de la taille du plus court, comme les blocs numériques ; une valeur simple vaut pour chaque élément. Deux valeurs simples donnent un booléen, comme « Égal ? ». « Non » de son résultat donne « différent », élément par élément.
- **Booléens** : « Et », « Ou », « Ou exclusif » et « Non » s'appliquent à des tableaux de booléens, élément par élément : « Et » de deux résultats d'« Égal élément par élément ? » dit où les deux égalités tiennent à la fois. « Tous vrais ? » (vrai pour un tableau vide) et « Au moins un vrai ? » (faux pour un tableau vide) résument un tableau de booléens.
- Un « pas un nombre » n'est égal à rien, pas même à lui-même : élément par élément, il donne faux, et deux tableaux qui en contiennent un sont différents. Pour « Inférieur ? » et les autres, il ne départage pas les deux tableaux : la comparaison passe à l'élément suivant, comme en C++.

## Dictionnaires

Un dictionnaire range des valeurs sous des clés (0.56) : la tension de chaque voie, le message de chaque code d'erreur, le nombre de fois que paraît chaque mot. Sa clé est une chaîne ou un entier, de 8 à 64 bits, signé ou non ; toutes ses valeurs sont d'un même type. Chaque clé y est une fois, et ses entrées se rangent par clé : les entiers dans l'ordre croissant, les chaînes dans l'ordre de leurs caractères. C'est le `std::map` du C++, et la map de LabVIEW.

![Le VI principal de DemoDictionnaire : les mesures de quatre voies multipliées, dans une boucle For, par le gain que « Chercher dans le dictionnaire » trouve dans une constante dictionnaire ; les messages des codes d'erreur dans un dictionnaire construit à partir de deux tableaux ; les mots comptés par « Compter les mots », sa taille et ses clés ; des réglages fusionnés, changés, réduits et écrits en JSON. Les fils des dictionnaires sont des rubans bruns, leur âme faite de paires.](docs/dictionnaires.png)

### Le fil « dictionnaire »

Un ruban brun, son âme faite de paires : une clé et sa valeur. Son type se lit « dictionnaire chaîne → flottant (DBL) ». Un dictionnaire est une valeur : il se copie, et sa copie ne change pas quand l'autre change ; « Égal ? » compare deux dictionnaires, entrée par entrée, quel que soit l'ordre où leurs entrées ont été écrites ; « Sélectionner » en choisit un. Il n'a pas d'ordre : ni « Supérieur ? », ni tri.

Ses valeurs peuvent être des nombres de tous les types, des booléens, des chaînes, des complexes, des matrices, des tableaux à une ou plusieurs dimensions, des clusters, des énumérations, des images, des sons ; pas un autre dictionnaire, ni une référence, ni un objet.

### Créer

| Bloc | Ce qu'il fait |
| --- | --- |
| Constante dictionnaire | ses entrées, écrites une par ligne : `U_alim = 5`. Un double-clic les saisit ; sa fiche choisit sa clé (une chaîne, un entier) et ses valeurs (des nombres, des booléens, des chaînes) |
| Construire un dictionnaire | la clé de rang k y reçoit la valeur de rang k : autant de clés que de valeurs, sinon l'erreur −5 ; une clé répétée garde la dernière de ses valeurs |

Les entrées se saisissent comme celles d'un tableau, une par ligne, `clé = valeur` : la virgule décimale est acceptée, un entier aussi en hexadécimal ou en binaire (`0x10 = 3`), un booléen en V et F. Une clé chaîne qui contient « = », qui commence par un guillemet ou qui a des espaces au bord s'écrit entre guillemets, comme en JSON (`"a = b" = 2`) ; de même une valeur chaîne qui a des espaces au bord. Le nœud montre ses entrées dans l'ordre du dictionnaire : `{I_repos = 0.18; U_alim = 5}`.

### Lire

| Bloc | Ce qu'il rend |
| --- | --- |
| Chercher dans le dictionnaire | la valeur de la clé, et « trouvée ? » vrai ; si la clé n'y est pas, la valeur « par défaut » (sans fil : zéro, faux, une chaîne ou un tableau vides), et « trouvée ? » faux |
| Contient la clé ? | vrai si le dictionnaire a cette clé |
| Taille du dictionnaire | son nombre d'entrées |
| Clés et valeurs | deux tableaux, dans l'ordre des clés, la valeur de rang k étant celle de la clé de rang k : de quoi parcourir le dictionnaire avec une boucle For et deux tunnels indexés |

### Modifier

| Bloc | Ce qu'il rend |
| --- | --- |
| Insérer dans le dictionnaire | le dictionnaire où la clé a cette valeur : ajoutée, ou remplacée (« remplacée ? » vrai). Sans dictionnaire câblé, il en crée un, du type de la clé et de la valeur |
| Retirer du dictionnaire | le dictionnaire sans la clé, la valeur qu'elle avait et « retirée ? » vrai ; si elle n'y était pas, le même dictionnaire, la valeur du type et « retirée ? » faux |
| Fusionner des dictionnaires | les entrées de tous ; pour une clé que plusieurs ont, la valeur du dernier. Le nombre de ses entrées se règle |

Comme un tableau, le dictionnaire qui entre ne change pas : celui qui sort est un autre. Sur un registre à décalage, un dictionnaire s'enrichit tour après tour : c'est ainsi que `DemoDictionnaire` compte les mots d'un texte.

### La clé et les valeurs d'un bloc

Les blocs de la famille déduisent la clé et les valeurs de ce qu'on leur câble :

- un dictionnaire câblé les fixe : une clé ou une valeur d'un autre type s'y convertit, un entier en flottant, un I32 en I64, avec le point des conversions ; une chaîne sur une clé entière, deux dictionnaires de types différents à fusionner sont refusés ;
- sans dictionnaire câblé, la clé vient de l'entrée « clé » (ou du tableau de clés de « Construire un dictionnaire »), les valeurs de l'entrée « valeur » (ou du tableau de valeurs) ;
- une clé est une chaîne ou un entier : un flottant ou une énumération ne le sont pas, et l'erreur propose « Vers entier (I32) ».

Clic droit sur l'entrée « dictionnaire » d'un bloc : « Créer une constante » pose une constante dictionnaire, déjà câblée ; sur une entrée « clé », une constante chaîne.

### Le type d'une variable

Dans la fiche d'une variable, d'une entrée ou d'une sortie de VI, sur la page des globales et sur celle des types (un champ de cluster, un attribut de classe), le type « Dictionnaire » se règle en trois listes : sa clé, le type de ses valeurs, et leur forme. Ses entrées initiales se saisissent une par ligne quand ses valeurs sont des nombres, des booléens ou des chaînes ; un dictionnaire d'autres valeurs part vide. Une broche de nœud de code peut aussi être un dictionnaire, et un VI générique le prendre pour T.

### JSON

Les blocs JSON, ceux d'un fichier comme ceux d'un texte, lisent et écrivent un dictionnaire de clés chaînes comme un objet, `{"gain": 2.5, "moyenne": 64}`, si ses valeurs sont des chaînes, des flottants, des entiers (I32), des booléens, ou leurs tableaux d'une ou deux dimensions. Câblé sur « par défaut », il fait lire un objet entier ; un objet dont un membre n'est pas du type lève l'erreur −4. Les blocs des fichiers INI, eux, ne prennent pas de dictionnaire.

### Ce qui ne se fait pas

Un tableau de dictionnaires (« Construire un tableau », un tunnel de sortie indexé), un dictionnaire de dictionnaires, une file d'attente ou un notificateur de dictionnaires : la vérification le refuse, et dit de placer le dictionnaire dans un cluster, qui, lui, va partout.

### Dans le code C++

Un dictionnaire est un `std::map` : `std::map<std::string, double>`, `std::map<int32_t, flt::Mesure>`. Les blocs appellent des fonctions de `fl_runtime.h` ; une constante est écrite telle quelle :

```cpp
const std::map<std::string, double> dict_k3{{"V1", 1.002}, {"V2", 0.998}, {"V3", 1.015}};
get_g_value = flrt::dict_get(dict_k3, elem_l1_t1, 1.0, get_g_found);
set_s_out = flrt::dict_with(reg_l_t2, elem_l_t1, inc_n, set_s_replaced);
```

`fl_runtime.h` n'inclut `<map>` et ces fonctions que pour un projet qui a des dictionnaires : chaque fichier généré définit alors `FLRT_DICT`, comme `FLRT_COMPLEX` pour les complexes. « Afficher » écrit un dictionnaire `{"I_repos": 0.18, "U_alim": 5}`, dans l'ordre de ses clés. Dans un nœud de code, `d.count(cle)`, `d.at(cle)`, `d.size()` et `for (const auto& [cle, valeur] : d)` s'en servent ; une entrée y arrive par référence constante.

## Clusters

Un cluster réunit plusieurs valeurs sous un nom : une mesure avec sa voie, sa valeur, son unité et ses limites ; un point avec ses coordonnées. Elles voyagent ensemble sur un seul fil, se rangent dans une seule variable, passent par une seule borne de sous-VI. C'est le cluster de LabVIEW, et la `struct` du C++ : c'est ce qu'il devient dans le code généré.

### Déclarer un type

Chaque projet a une page **« Types »**, sous « Variables globales » dans l'arborescence. Elle s'ouvre dans un onglet, comme un VI. « Ajouter un type ▾ », « Cluster », crée un cluster, avec un premier champ (« Ajouter un type », jusqu'à la 0.43).

![La page « Types » de l'exemple DemoClusters : deux clusters, dont l'un est un champ de l'autre, et le fichier C++ qui en sera généré](docs/types.png)

| Sur la page | Ce qu'on y règle |
| --- | --- |
| Le nom du type | Il commence par une majuscule : « Mesure », « Point 2D ». Les mots en minuscules restent aux types de base (`f64`, `string`). Lettres, chiffres, espaces et `_ - ' .` |
| Sa description | Reprise en commentaire devant la `struct` |
| Un champ : son nom | Libre, comme celui d'une variable : « unité », « limite haute (V) ». Deux champs d'un type n'ont pas le même |
| Son type, sa forme | Une valeur : un nombre de l'un des dix types (0.39), un booléen, une chaîne, un complexe, une matrice, un autre cluster du projet, ou une énumération (0.39) ; valeur simple ou tableau |
| Sa valeur initiale | Celle que prend le champ tant que rien n'y est rangé. Un champ qui est un cluster prend les valeurs initiales de son type |
| ↑ ↓ × | L'ordre des champs, qui est celui des membres de la `struct` et de l'affichage ; le retrait d'un champ. Un cluster garde au moins un champ |

Un champ n'est pas une référence : ni file d'attente, ni verrou, ni liaison. Et un cluster ne se contient pas lui-même, même par un autre : la liste des types d'un champ ne propose pas ceux qui le feraient. Pour le reste, la profondeur n'a pas de limite : un cluster peut en contenir plusieurs, qui en contiennent d'autres.

Chaque modification est enregistrée aussitôt dans `types.json`, à la racine du projet ; elle ne passe ni par « Enregistrer » ni par « Annuler ». La page dit, pour chaque type, où il est employé, et son nom dans le C++ ; son onglet « Code C++ » montre `fl_types.h` et `fl_types.cpp` tels qu'ils seront générés.

### Assembler, Désassembler

La famille **« Cluster »** du menu de pose (et de la palette) propose une paire de nœuds par type du projet.

- **« Désassembler »** reçoit un cluster et rend ses champs, une sortie par champ montré.
- **« Assembler »** rend un cluster. Il part des valeurs initiales du type et y range ce que reçoit chaque champ montré ; les champs qu'il ne montre pas gardent leur valeur initiale. Si un cluster est câblé sur l'entrée **« à partir de »**, c'est de lui qu'il part : seuls les champs montrés changent. C'est la façon de modifier un champ d'un cluster existant.

Un clic droit sur une broche qui porte un cluster les pose aussi, déjà câblés : « Désassembler » derrière une sortie, « Assembler » devant une entrée.

Les deux se posent avec tous les champs du type. Ils s'étirent par la poignée sous le nœud, comme un nœud de propriétés : un champ de plus ou de moins. Leur fiche choisit quels champs sont montrés, dans quel ordre, et le type ; la croix à côté d'un champ le retire, comme « Retirer cette ligne », au clic droit sur lui (après la 0.62). Un champ montré par « Assembler » doit être câblé : pour le laisser à sa valeur, ne le montrez pas.

### Le champ d'un champ

Quand un champ est lui-même un cluster, le nœud peut montrer ses champs à lui plutôt que le cluster entier (0.40) : `limites.min`, `limites.max`, et ainsi de suite à toute profondeur. « Désassembler » lit le sous-champ d'un coup ; « Assembler » n'écrit que lui, le reste du cluster venant de « à partir de », ou des valeurs initiales.

- **Un clic droit sur un champ montré** (sa broche, ou son nom sur le nœud) ouvre « Choisir le champ » : les champs du type ; un champ qui est un cluster y ouvre un sous-menu, avec le cluster entier en tête, puis ses propres champs. Le champ actuel est coché ; un champ déjà montré ailleurs sur le nœud est grisé.
- **La fiche** propose les mêmes chemins dans la liste de chaque champ : `limites`, `limites.min`, `limites.max`.
- **La poignée** ajoute d'abord les champs du type, puis ceux de leurs sous-champs.

![Le sous-VI Verifier de DemoClusters : un seul « Désassembler » lit la valeur et les deux bornes ; le menu « Choisir le champ » est ouvert sur le sous-cluster « limites »](docs/champs.png)

« Assembler » ne montre pas à la fois un champ et l'un de ses sous-champs (`limites` et `limites.min`) : il écrirait deux fois le second. « Désassembler » peut montrer les deux. Un chemin ne traverse que des clusters : pas un tableau de clusters, dont il faut d'abord un élément (« Indexer »), ni une énumération. La broche porte le chemin des identifiants des champs (`f4.f1`) : renommer un champ, ou le sous-champ, ne défait aucun fil.

Le fil d'un cluster a une **âme en pointillé** ; il est plus épais pour un tableau de clusters.

### Ce qu'un cluster sait faire

Un cluster est une valeur : il se copie.

| Usage | Comment |
| --- | --- |
| Variable, globale, constante du projet | Son type se choisit dans la liste, après les types de base. Elle part des valeurs initiales du type |
| Entrée, sortie d'un VI | De même ; dans le C++, une entrée passe par référence constante |
| Tableau de clusters | Forme « Tableau » de la variable, tunnel de sortie indexé d'une boucle, « Construire un tableau ». Les blocs de tableau qui prennent n'importe quelle valeur le prennent : Initialiser, Taille, Indexer, Remplacer, Ajouter, Concaténer, Sous-tableau, Inverser, Rechercher, Tableau en chaîne ; pas « Trier », ni les blocs de nombres (Somme, Moyenne) |
| File d'attente, notificateur | Leurs éléments peuvent être des clusters |
| Comparer | « Égal ? » et « Différent ? » comparent champ par champ. Un cluster n'a pas d'ordre : ni « Supérieur ? », ni tri |
| Choisir | « Sélectionner », une condition : un cluster par chaque cas |
| Afficher | « Afficher », une sortie du VI principal : `{voie: "U_alim", valeur: 5.02, limites: {min: 4.75, max: 5.25}}` |
| Entre des tâches | Une variable partagée : chaque lecture en prend une copie, sous le verrou des variables partagées |

Deux clusters de types différents ne se mélangent pas, même s'ils ont les mêmes champs : c'est le nom du type qui compte. Un cluster n'entre pas dans un calcul, ni dans un fichier INI ou JSON : désassemblez-le, et rangez ses champs.

### Renommer, retirer

**Renommer un type** enregistre d'abord les VI ouverts du projet, puis reporte le nouveau nom partout où il sert : variables, globales, champs des autres types, nœuds, broches des nœuds de code. **Renommer un champ** ne défait rien : les nœuds et les fils le désignent par un identifiant, que le nom ne change pas.

Un type encore employé ne se retire pas : la page dit par quoi. Un champ se retire toujours ; un nœud qui le montrait le signale, et le « − » de sa fiche (ou sa poignée) retire d'abord ce champ-là. De même pour un sous-champ montré (`limites.min`) dont le champ disparaît, ou cesse d'être un cluster.

### Dans le code C++

`fl_types.h` porte une `struct` par cluster, dans l'espace de noms `flt`, un type après ceux qu'il contient. Pour l'exemple `DemoClusters` :

```cpp
namespace flt {

// Limites : ce qu'une voie doit respecter
struct Limites {
    double min_ = 0.0;   // « min »
    double max_ = 0.0;   // « max »
};

// Mesure : un relevé du banc, avec ce que l'on en attend
struct Mesure {
    std::string voie;
    double valeur = 0.0;
    std::string unite = "V";   // « unité »
    flt::Limites limites{};
    bool conforme = false;   // « conforme » : la valeur est dans ses limites
};

}  // namespace flt
```

Un membre porte le nom de son champ, sans accent ni espace ; un nom que le C++ ou un en-tête courant se réserve reçoit un `_` (`min`, `max`, `class`). La page des types montre ce nom à côté du champ quand il diffère. La `struct` n'a ni constructeur ni méthode : `flt::Mesure m{};` la met à ses valeurs initiales. `fl_types.cpp` lui donne `==`, `!=` et `to_string`, dont « Afficher » se sert.

Le sous-VI « Verifier » de l'exemple, qui rend la mesure reçue avec son verdict ; un seul « Désassembler » y lit la valeur et les deux bornes (0.40) :

```cpp
void vi_Verifier(const flt::Mesure& mesure, flt::Mesure& verifiee)
{
    // Désassembler Mesure [u1]
    const double valeur_u1 = mesure.valeur;
    const double limites_min_u1 = mesure.limites.min_;
    const double limites_max_u1 = mesure.limites.max_;

    // Supérieur ou égal ? [g1]
    const bool ge_g1 = valeur_u1 >= limites_min_u1;

    // Inférieur ou égal ? [g2]
    const bool le_g2 = valeur_u1 <= limites_max_u1;

    // Et [e1]
    const bool and_e1 = ge_g1 && le_g2;

    // Assembler Mesure [b1]
    flt::Mesure bundle_b1 = mesure;
    bundle_b1.conforme = and_e1;

    // Écriture de « vérifiée » [w1]
    verifiee = bundle_b1;
}
```

Un **nœud de code C++** peut avoir des broches d'un type du projet : il reçoit `const flt::Mesure&`, rend `flt::Mesure&`, et lit ou écrit les membres par leur nom (`r = e; r.valeur = e.valeur * 2.0;`).

## Énumérations

Une énumération est une liste de noms, chacun valant un entier : les états d'une machine (« Arrêt », « Marche », « Défaut »), les commandes d'un protocole, les voies d'un banc. Une valeur de ce type ne peut être que l'un de ces noms, et on la lit par son nom : sur le diagramme, dans la console, dans le code. C'est l'énumération de LabVIEW, et l'`enum class` du C++ : c'est ce qu'elle devient dans le code généré (0.39).

### Déclarer une énumération

Sur la page **« Types »** du projet, à côté des clusters : « Ajouter un type ▾ », « Énumération », en crée une, avec deux valeurs.

| Sur sa carte | Ce qu'on y règle |
| --- | --- |
| Le nom de l'énumération | Comme celui d'un cluster : une majuscule d'abord, « État », « Commande » |
| Sa description | Reprise en commentaire devant l'`enum class` |
| Une valeur : son nom | Libre : « Remise à zéro », « En marche ». Deux valeurs d'une énumération n'ont pas le même |
| Son entier | Ce que vaut la valeur : un entier de 32 bits, en décimal ou en hexadécimal (`0x7F`), qui n'est celui d'aucune autre. Une valeur ajoutée prend celui de la dernière, plus un |
| Sa description | Reprise en commentaire à côté de la valeur, et rappelée sur la fiche de la constante |
| ↑ ↓ × | L'ordre des valeurs, qui est celui des listes ; le retrait d'une valeur. Une énumération garde au moins une valeur |

La première valeur est celle que prend une variable de ce type tant que rien n'y est écrit.

![La page « Types » de l'exemple DemoTrames : ses deux énumérations, et le fichier C++ qui en sera généré](docs/enumerations.png)

### Dans un VI

La famille **« Énumération »** du menu de pose, entre Cluster et Algèbre, a une paire de blocs par énumération du projet.

- **La constante** (« Constante État ») montre le nom de sa valeur. Son chevron ▾, ou un double-clic, ouvre la liste des noms ; ses propriétés disent ce que vaut la valeur choisie. Un clic droit sur une entrée qui attend une énumération, « Créer une constante », la pose câblée, la liste ouverte.
- **Une condition** prend un cas par valeur dès qu'une énumération arrive sur son sélecteur (voir « Condition à plusieurs cas »). Ses cas se lisent par leur nom, et l'analyse dit quelles valeurs n'ont pas encore le leur.
- **« Vers État »** convertit un entier, de n'importe quel type, ou une chaîne : il rend la valeur qui vaut cet entier, ou qui porte ce nom, exactement. Sa sortie « connue ? » dit si elle existe ; sinon il rend ce que reçoit « à défaut », la première valeur de l'énumération si rien n'y est câblé. C'est le bloc qui lit un octet de commande, ou un réglage écrit en toutes lettres dans un fichier.
- **Dans l'autre sens**, une énumération câblée sur une entrée numérique donne son entier, avec le point d'une conversion ; « Valeur en chaîne » (famille Chaîne) donne son nom.

Une boucle While, un registre à décalage de ce type et une condition font une **machine à états** : le registre porte l'état, chaque cas rend l'état suivant. C'est ce que fait l'exemple `DemoTrames`.

![L'exemple DemoTrames après exécution : une machine à états, dont le registre du haut porte l'énumération « Étape » et la condition a un cas par valeur](docs/trames.png)

### Ce qu'une énumération sait faire

| Usage | Comment |
| --- | --- |
| Variable, globale, constante du projet, champ d'un cluster | Son type se choisit dans la liste, avec les clusters. Sa valeur initiale est l'un des noms, dans une liste |
| Entrée, sortie d'un VI | De même ; une entrée du VI principal se donne sur la ligne de commande par le nom de sa valeur, `--etat=Marche`, ou par son entier, et `--help` dit les valeurs possibles |
| Tableau, file d'attente, notificateur | Leurs éléments peuvent être d'une énumération ; un tableau se saisit par ses noms, séparés par un point-virgule |
| Comparer, trier | « Égal ? », « Supérieur ? », « Trier un tableau », « Rechercher » : par l'entier que vaut chaque valeur |
| Choisir | « Sélectionner », une condition |
| Afficher | « Afficher », une sortie du VI principal, un champ d'un cluster affiché : le nom, `{voie: 3, état: Marche}` |
| Calculer | Sur une entrée numérique ou sur un bloc de bits, elle vaut son entier (`I32`) |

Deux énumérations différentes ne se mélangent pas, même si elles ont les mêmes noms ; et une énumération ne se compare pas à un nombre sans passer par l'un des deux blocs de conversion : l'analyse le refuse, et dit pourquoi. Une énumération n'entre pas telle quelle dans un fichier INI ou JSON : écrivez son nom (« Valeur en chaîne ») ou son entier, et relisez-le par « Vers l'énumération ».

### Renommer, retirer

**Renommer une énumération** la renomme partout, comme un cluster. **Renommer une valeur, changer son entier, changer leur ordre** ne défait rien : les constantes, les cas des conditions et les valeurs initiales désignent une valeur par un identifiant, que rien de cela ne change. **Retirer une valeur** est signalé là où elle servait : la constante qui la portait la montre par « ? », un cas de condition demande qu'on la lui retire.

### Dans le code C++

`fl_types.h` porte un `enum class` par énumération, dans l'espace de noms `flt`, avant les clusters qui l'emploient. Pour l'exemple `DemoTrames` :

```cpp
namespace flt {

// Étape : où en est le contrôle de la trame
enum class Etape : int32_t {
    Lecture = 0,   // « Lecture » : ajoute un octet à la somme
    Controle = 1,   // « Contrôle » : compare la somme à celle que la trame annonce
    Fin = 2,
};
std::string to_string(Etape v);
Etape from_value(int64_t value, Etape fallback, bool& found);
Etape from_value(const std::string& name, Etape fallback, bool& found);

}  // namespace flt
```

Une valeur porte son nom, sans accent ni espace (`Remise_a_zero`) ; la page des types le montre quand il diffère. `to_string` rend le nom tel qu'il est écrit sur la page, accents compris : « Afficher » s'en sert. `from_value` est ce qu'appelle « Vers l'énumération ». La boucle de l'exemple, sa machine à états :

```cpp
    flt::Etape reg_L1_s1 = flt::Etape::Lecture;   // registre à décalage
    int32_t reg_L1_s2 = 0;   // registre à décalage
    uint8_t reg_L1_s3 = uint8_t{0};   // registre à décalage
    for (;;) {
        // Afficher [p1]
        flrt::print(reg_L1_s1);

        // Condition [C1]
        flt::Etape tunnel_C1_b1{};   // tunnel de sortie
        int32_t tunnel_C1_b2{};   // tunnel de sortie
        uint8_t tunnel_C1_b3{};   // tunnel de sortie
        bool tunnel_C1_b4{};   // tunnel de sortie
        switch (reg_L1_s1) {
            case flt::Etape::Lecture: {
                // Indexer un tableau [x1]
                const uint8_t index_x1 = flrt::at(i32_array_T, reg_L1_s2);

                // Incrémenter [x3]
                const int32_t inc_x3 = reg_L1_s2 + 1;

                // Additionner [x2]
                const uint8_t add_x2 = static_cast<uint8_t>(reg_L1_s3 + index_x1);
```

Un **nœud de code C++** peut avoir des broches d'une énumération : son texte la lit, l'écrit, et nomme ses valeurs, `flt::Etape::Fin`.

## Classes

Une classe réunit des données, ses **attributs**, et les diagrammes qui travaillent dessus, ses **membres** (0.41) : un capteur avec son nom, son étalonnage et le compte de ses lectures, et la méthode qui convertit une valeur brute en mesure. C'est la `class` du C++ : c'est ce qu'elle devient dans le code généré.

Un cluster est une valeur, qui se copie d'un fil à l'autre. **Le fil d'une classe porte une référence à un objet** : deux fils issus du même objet désignent le même objet, et ce qu'une méthode y change, tous le voient. On crée l'objet (« Instancier »), on s'en sert, puis on le détruit (« Détruire »), ou on le laisse disparaître quand plus rien ne le désigne. C'est le choix du 16 décembre au soir ; les classes de LabVIEW, elles, se copient avec le fil.

### Déclarer une classe

Sur la page **« Types »** du projet, « Ajouter un type ▾ », « Classe », crée une classe. Sa carte a deux tableaux : ses attributs, puis ses membres.

![La page « Types » de l'exemple DemoClasses : la classe Capteur, ses quatre attributs, dont deux publics, leurs cases « Getter et setter », celle du getter « lire_gain » cochée, ses cinq membres, et la classe C++ qui en sera générée](docs/classes.png)

| Sur la carte | Ce qu'on y règle |
| --- | --- |
| Le nom de la classe, sa description | Comme pour un cluster : « Capteur ». Le nom est aussi celui du dossier de ses membres : un nom que Windows refuse pour un dossier (« Con », « Aux ») ne se prend pas |
| Un attribut : nom, type, forme, valeur initiale | Comme le champ d'un cluster : une valeur (nombre, booléen, chaîne, complexe, matrice, cluster, énumération, tableau), ou un objet d'une classe du projet, la sienne comprise : le maillon suivant d'une chaîne. Un attribut objet part sans objet |
| Portée | Privée, d'office : seuls les membres de la classe le lisent et l'écrivent, et ailleurs ses accesseurs s'il en a (0.42). Publique, il se lit et s'écrit partout : par ses accesseurs s'il en a (0.43), directement sinon ; « Désassembler » et « Assembler » le lisent et l'écrivent directement. Protégée (0.44), il se nomme aussi dans les membres des classes qui en dérivent : voir « Héritage et interfaces ». Jusqu'à la 0.43, une case « Public » |
| Getter et setter (0.43) | Deux cases par attribut. Cochée, l'accesseur existe, et son nom ouvre son diagramme ; décochée, la case dit le nom qu'aura celui qu'elle crée (`get_gain`, `set_gain`). Cocher crée l'accesseur ; décocher le supprime, après confirmation. Un accesseur écrit à la main et reconnu (`lire_gain`) coche la case lui aussi. Voir « Accesseurs » |
| « Ajouter une méthode », « Ajouter un constructeur », « Ajouter un destructeur » | Les membres de la classe : autant de méthodes et, depuis la 0.45, de constructeurs qu'il en faut, aux entrées différentes ; un destructeur au plus |
| ⊕, sur la ligne d'un membre (0.45) | Une surcharge de la méthode, ou un autre constructeur : sa copie, dont on change ensuite les entrées. Voir « Surcharge » |
| « Ajouter un opérateur ▾ » (0.46) | L'un des opérateurs `+`, `-`, `*`, `/`, `==` et `<`, que les blocs de calcul et de comparaison appliquent aux objets de la classe. Voir « Opérateurs » |
| La sorte d'un attribut (0.47) | De l'objet, d'office : chaque objet a le sien. De classe : un seul pour toute la classe. Constante : de classe, et elle ne s'écrit pas. Voir « Membres de classe » |
| Le rôle d'une méthode (0.47) | Méthode ; méthode constante, qui ne change pas l'objet ; méthode de classe, qui s'exécute sans objet. Un opérateur peut être constant |
| « Finale », « Instance unique » (0.47) | Aucune classe ne dérive d'une classe finale. Une classe à instance unique n'a qu'un objet, que rend « Instancier » |
| La portée d'une méthode | Publique ; protégée (0.44), et seuls les membres de la classe et des classes qui en dérivent l'appellent ; ou privée, et seuls les membres de la classe l'appellent. Elle se règle aussi dans la fiche de la méthode. Le constructeur et le destructeur sont publics |
| Virtuelle (0.44) | « virtuelle » : une classe dérivée peut la redéfinir ; « pure » : elle n'a pas de code, et la classe devient abstraite. Voir « Héritage et interfaces » |
| Hérite de, Implémente (0.44) | La classe de base, et les interfaces que la classe implémente. Voir « Héritage et interfaces » |

Comme pour les autres types, chaque modification part aussitôt vers `types.json`.

### Ses membres

Un membre est un diagramme, comme un VI : il s'ouvre dans un onglet, qui porte aussi le nom de sa classe ; il a ses entrées et ses sorties, ses structures, ses sous-VI. Dans l'arbre du projet, chaque classe a sa ligne, après les pages des types et des macros, et ses membres dessous ; une méthode privée y porte la mention « privée », une méthode protégée « protégée », une méthode virtuelle « virtuelle » ou « pure » (0.44). Le clic droit sur un membre l'ouvre, le renomme, le duplique (une méthode) ou le supprime.

| Membre | Ce qu'il est |
| --- | --- |
| Méthode | Ses entrées et ses sorties sont celles du nœud « Méthode », après l'objet. Elle s'exécute sur l'objet câblé |
| Constructeur | Ses entrées sont celles d'« Instancier » ; il ne rend rien. Il s'exécute sur l'objet neuf, ses attributs déjà à leur valeur initiale. Une classe en a autant qu'il faut (0.45) : « Instancier » choisit le sien |
| Destructeur | Ni entrée ni sortie. Il s'exécute quand l'objet est détruit : par « Détruire », ou quand plus rien ne le désigne |

Un membre ne se pose pas comme un sous-VI, et ne sert pas de VI principal : ce sont les nœuds de sa classe qui l'exécutent. Il n'a pas d'entrée ni de sortie répétable. Glisser un membre de l'arbre sur un diagramme pose le nœud qui l'exécute : « Méthode » pour une méthode, « Instancier » pour le constructeur, « Détruire » pour le destructeur ; glisser la classe elle-même pose « Instancier » (0.42).

Chaque membre est un fichier du projet, `classes/<Classe>/<membre>.vi.json`. Renommer une méthode renomme aussi les nœuds « Méthode » qui l'exécutent ; renommer la classe renomme son dossier et tous les nœuds qui la nomment ; retirer la classe met son dossier dans la corbeille du workspace.

### Dans un VI

La famille **« Classe »** du menu de pose (et de la palette) a cinq blocs, quel que soit le nombre de classes du projet et de leurs méthodes (0.42) :

- **« Instancier »** crée un objet, ses attributs à leur valeur initiale, puis exécute le constructeur s'il y en a un. Ses entrées sont celles du constructeur ; sa sortie, l'objet. Une classe qui en a plusieurs (0.45) : « Constructeur », dans sa fiche ou à son clic droit, choisit le sien, le premier par défaut. Sa classe se choisit par son clic droit (« Classe ») ou dans sa fiche ; glisser une classe de l'arbre du projet sur le diagramme pose son « Instancier ».
- **« Méthode »** exécute une méthode sur l'objet câblé, comme le nœud Invoke de LabVIEW. Câblé à un objet, il prend sa classe ; la méthode se choisit par son clic droit (« Méthode ») ou dans sa fiche. L'objet ressort en tête des sorties, avant celles de la méthode : les appels s'enchaînent par ce fil, et lui seul fixe leur ordre.
- **« Propriétés »** lit et écrit des attributs de l'objet câblé, comme le nœud de propriétés de LabVIEW : une ligne par attribut. Voir « Propriétés », plus bas.
- **« Détruire »** exécute le destructeur, puis libère l'objet : tous les fils qui le désignent le voient détruit.
- **« Cet objet »**, dans un membre seulement, est l'objet sur lequel il s'exécute. Avec lui, le membre lit et change les attributs privés, et appelle les méthodes privées.
- **« Méthode parente »** (0.44), dans un membre d'une classe dérivée seulement, exécute ce membre tel que la classe de base le définit. Voir « Héritage et interfaces ».

Posé depuis le menu, un bloc prend la classe du membre où il est posé, sinon la première classe du projet ; câbler un objet sur « Méthode », « Propriétés » ou « Détruire » lui donne la classe de cet objet, et à « Méthode » l'une de ses méthodes. Un clic droit sur une broche qui porte un objet pose ces blocs déjà câblés : derrière une sortie, « Appeler une méthode » (ses méthodes, en sous-menu), « Lire une propriété », « Écrire une propriété », « Détruire l'objet » ; devant une entrée, « Instancier » et, dans un membre, « Cet objet ».

« Désassembler » et « Assembler », de la famille « Cluster », marchent aussi sur un objet, comme en 0.41 : ils lisent et changent ses attributs publics (tous, dans un membre de sa classe), dans l'objet même, et le rendent en tête. « Propriétés » fait la même chose, et passe par les accesseurs.

![Le VI principal de DemoClasses après exécution : deux capteurs instanciés, mesurés à chaque tour de la boucle ; « Propriétés » lit « lectures » et « gain » du premier, qui est ensuite détruit ; la console montre les deux destructeurs](docs/objets.png)

Le fil d'un objet a la couleur des classes, un indigo, et le trait double des références. La méthode `mesurer` de l'exemple travaille sur « Cet objet » :

![La méthode « mesurer » de DemoClasses : « Cet objet » passe par l'appel de la méthode privée « corriger », puis par deux « Propriétés », l'un qui lit « lectures », l'autre qui y range un de plus](docs/membre.png)

### Propriétés

Un nœud « Propriétés » a une ligne par attribut, sous celle de l'objet (0.42). Une ligne **lue** a une sortie, à droite ; une ligne **écrite**, une entrée, à gauche. Les lignes s'exécutent de haut en bas : une ligne lue après une ligne écrite rend la valeur qui vient d'être écrite. L'objet ressort en tête, pour enchaîner.

![Le nœud « Propriétés » du VI principal de DemoClasses, sa fiche à droite, et le menu de sa ligne « gain » : « Choisir l'attribut » propose les attributs lisibles d'ici, « gain » par son getter ; « Changer en écriture » est grisé, faute de setter ; dessous, « Retirer cette ligne »](docs/proprietes.png)

| Pour | Comment |
| --- | --- |
| Changer l'attribut d'une ligne | Clic droit sur la ligne, « Choisir l'attribut » ; ou la liste de la ligne, dans la fiche du nœud. Un attribut qu'un accesseur lit ou écrit y est suivi de son nom : « gain (par lire_gain) » |
| Retirer une ligne, celle que l'on veut | Clic droit sur la ligne, « Retirer cette ligne » ; ou la croix à côté d'elle, dans la fiche du nœud (après la 0.62) |
| Passer une ligne en écriture, ou en lecture | Clic droit sur la ligne, « Changer en écriture » ; ou, dans la fiche, la liste « Lecture » ou « Écriture » de la ligne |
| Tout lire, tout écrire | Clic droit sur le nœud, « Tout changer en lecture », « Tout changer en écriture » : les lignes qui le peuvent changent |
| Ajouter, retirer une ligne | La poignée sous le nœud, son menu (« Ajouter une propriété »), ou le compteur de la fiche. Une ligne ajoutée lit d'abord un attribut qui n'est pas encore lu, puis écrit un attribut qui n'est pas encore écrit |

Un même attribut peut être lu sur une ligne et écrit sur une autre, mais pas lu, ni écrit, deux fois. Dans un membre de sa classe, « Propriétés » lit et écrit tous les attributs directement : c'est ainsi que le getter lui-même lit le sien.

### Accesseurs

Hors des membres de sa classe, « Propriétés » lit un attribut par son **getter** et l'écrit par son **setter** dès qu'il en a un, qu'il soit public ou privé (0.43) ; sans accesseur, un attribut **public** se lit et s'écrit directement, un attribut **privé** pas du tout (0.42). Dans un membre de la classe, « Propriétés » lit et écrit tous les attributs directement : c'est ainsi que le getter lui-même lit le sien.

**Les créer d'une case** (0.43). Sur la carte de la classe, la colonne « Getter et setter » a deux cases par attribut. Cocher la première crée le getter, `get_gain` : une méthode publique, sans entrée, dont la seule sortie, `gain`, reçoit l'attribut lu sur « Cet objet » par un nœud « Propriétés ». Cocher la seconde crée le setter, `set_gain`, qui reçoit `gain` sur sa seule entrée et l'écrit de même. Les espaces du nom de l'attribut deviennent des `_` : « gain max » donne `get_gain_max`. Décocher supprime l'accesseur, après confirmation ; son fichier va dans la corbeille du workspace (le dossier « .corbeille »). Le nom d'un accesseur ouvre son diagramme.

**Les compléter.** Un accesseur créé est une méthode comme une autre : vous pouvez y borner la valeur reçue, la convertir, compter les écritures, prévenir un instrument. Il reste l'accesseur de l'attribut tant qu'il garde son nom et ses broches, et « Propriétés » passe par lui.

**Les écrire à la main** (0.42). Une méthode publique est reconnue comme accesseur à son nom et à ses broches :

| Accesseur | Son nom, pour l'attribut « gain » | Ses broches |
| --- | --- | --- |
| Getter | `get_gain`, `getGain`, `lire_gain`, `obtenir_gain` ou `read_gain` ; pour un booléen « actif », aussi `is_actif` ou `est_actif` | Aucune entrée, une seule sortie, du type de l'attribut |
| Setter | `set_gain`, `setGain`, `écrire_gain`, `définir_gain`, `régler_gain` ou `write_gain` | Une seule entrée, du type de l'attribut, aucune sortie |

Les noms se comparent sans les accents, les majuscules ni les tirets bas : `LireGain` vaut `lire_gain`. Si deux méthodes conviennent, la première dans l'ordre des noms l'emporte. Reconnu, un accesseur coche sa case sur la carte de la classe ; dans « Propriétés », la liste des attributs le nomme aussi : « gain (par lire_gain) ».

**Ils suivent leur attribut** (0.43). Renommer un attribut renomme ses accesseurs : la fin de leur nom, celui de l'attribut tel qu'il y est écrit, change (`get_gain` devient `get_pente`, `getGain` devient `getPente`), les nœuds « Méthode » qui les appellent suivent, et la broche qui portait le nom de l'attribut prend le nouveau. Changer son type change celui de cette broche. Supprimer l'attribut propose de supprimer ses accesseurs avec lui. Un accesseur dont le nom ne finit pas par celui de l'attribut, écrit autrement (`get_etiquette` pour « étiquette »), ne peut pas suivre : un message le dit, et il n'est plus l'accesseur de l'attribut renommé tant que vous ne le renommez pas vous-même. Un nouveau nom déjà pris par un autre membre de la classe refuse le renommage, qui ne se fait pas.

Un attribut privé sans getter ne se lit pas hors de sa classe, ni sans setter ne s'y écrit : les menus ne le proposent pas, et une ligne qui le demande quand même est en erreur, avec le nom de l'accesseur à ajouter : `« décalage » est un attribut privé de la classe « Capteur » : hors de ses membres, il se lit par son getter, une méthode publique comme « get_decalage »…`. Un accesseur dont la broche n'a pas le type de l'attribut est refusé de même, même pour un attribut public.

Dans le C++, un accesseur est une fonction membre comme une autre : `lire_gain` lit `gain_` par un « Propriétés » sur « Cet objet », et le VI principal l'appelle.

### La vie d'un objet

- Un objet vit tant qu'un fil, une variable ou l'attribut d'un autre objet le désigne. Quand plus rien ne le désigne, il est **détruit seul**, et son destructeur s'exécute : à la fin du VI qui l'a créé, s'il n'en sort pas. C'est ce qui arrive au second capteur de l'exemple.
- **« Détruire »** le détruit tout de suite. S'en servir ensuite lève une erreur de code −12 : `objet « Capteur » n° 1 détruit : « Détruire » l'a libéré`. De même pour un fil où rien n'a été instancié, ou une variable objet avant qu'on y range un objet : `aucun objet : rien n'a été instancié sur ce fil`.
- Une erreur levée par le **constructeur** sort d'« Instancier », et l'objet est perdu sans que son destructeur s'exécute, comme en C++. Une erreur du **destructeur** sort de « Détruire », l'objet étant détruit quand même. Quand l'objet disparaît seul, elle n'a personne à qui remonter : elle est écrite sur la sortie d'erreur, `Erreur 5 dans le destructeur d'un objet « Capteur », ignorée : …`, et le programme continue.
- Deux objets qui se désignent l'un l'autre par leurs attributs ne disparaissent jamais seuls : « Détruire » rompt le cercle.
- Chaque objet a un numéro dans sa classe, à partir de 1 : « Afficher » écrit `Capteur n° 2`, `Capteur n° 2 (détruit)` ou `aucun objet`.

### Ce qu'un objet sait faire

| Usage | Comment |
| --- | --- |
| Variable, globale | Son type se choisit dans la liste, après les types de base. Elle part sans objet ; une globale objet n'est pas une constante |
| Entrée, sortie d'un VI | La référence passe : le sous-VI travaille sur le même objet |
| Structures | Tunnels et registres à décalage portent la référence. Un objet sort d'une boucle For par un tunnel si elle a fait au moins un tour ; un registre à décalage le rend dans tous les cas |
| Comparer, choisir | « Égal ? » et « Différent ? » disent si deux fils désignent le même objet ; « Sélectionner » choisit entre deux objets |
| Afficher | « Afficher », une sortie du VI principal : `Capteur n° 1` |
| Entre des tâches | Un objet passe à une tâche comme une file d'attente. Chaque lecture et chaque écriture d'un attribut se fait sous le verrou des variables partagées ; une section exclusive en garde plusieurs ensemble. Une méthode s'exécute dans la tâche qui l'appelle |
| Nœud de code C++ | Une broche peut être un objet : le texte reçoit un `flrt::Ref<flt::Capteur>`, et s'en sert par `flrt::use(capteur, "")->lectures_` |

Un objet n'entre pas dans un tableau, dans un cluster, ni dans une file d'attente ou un notificateur ; il ne se lit ni sur la ligne de commande, ni dans un fichier.

### Dans le code C++

`fl_types.h` porte une `class` par classe, dans l'espace de noms `flt` ; elle hérite de `flrt::Object`, de `fl_object.h`, ou de sa classe de base (0.44). Ses attributs et ses méthodes privés sont dans sa partie `private`, les protégés dans sa partie `protected`. Pour l'exemple `DemoClasses` :

```cpp
namespace flt {

class Capteur;

// Capteur : Un capteur étalonné : il convertit une valeur brute en mesure, et compte ses lectures
class Capteur : public flrt::Object {
public:
    static constexpr const char* fl_name = "Capteur";
    ~Capteur() override;
    void fl_fermer() override;
    void fl_construire(const std::string& nom, double gain, double decalage);   // « Constructeur » : constructeur ; …
    void fl_detruire();   // « Destructeur » : destructeur ; …
    void lire_gain(double& gain);   // « lire_gain » : Rend le gain, privé : hors de la classe, « Propriétés » le lit par cette méthode, son getter.
    void mesurer(double brut, double& valeur);   // « mesurer » : Convertit une valeur brute en mesure, et compte une lecture de plus.
    std::string nom_;   // « nom »
    int32_t lectures_ = 0;   // « lectures » : nombre de mesures faites

private:
    void corriger(double brut, double& valeur);   // « corriger » : Applique l'étalonnage : gain × brut + décalage. …
    double gain_ = 1.0;   // « gain » : pente de l'étalonnage
    double decalage_ = 0.0;   // « décalage » : ordonnée à l'origine de l'étalonnage
};

}  // namespace flt
```

Un attribut y garde son nom, sans accent ni espace, suivi d'un `_` : `lectures_`, `decalage_`. Chaque membre devient une fonction membre, dans son propre fichier : `cls_Capteur_mesurer.cpp`. Le constructeur s'appelle `fl_construire`, le destructeur `fl_detruire` ; le fichier de ce dernier définit aussi `fl_fermer()`, qui l'exécute, puis exécute ceux des classes de base (0.44), et `~Capteur()`, qui appelle `fl_fermer()` quand l'objet disparaît sans « Détruire ». Sur « Cet objet », un attribut se lit et une méthode s'appelle sans rien devant, comme on l'écrirait à la main :

```cpp
// Membre « mesurer » de la classe « Capteur »
void flt::Capteur::mesurer(double brut, double& valeur)
{
    // Capteur : corriger [i1]
    double corriger_i1_valeur{};
    corriger(brut, corriger_i1_valeur);

    // Propriétés Capteur [u1]
    const int32_t lectures_u1 = lectures_;

    // Écriture de « valeur » [o1]
    valeur = corriger_i1_valeur;

    // Incrémenter [p1]
    const int32_t inc_p1 = lectures_u1 + 1;

    // Propriétés Capteur [b1]
    lectures_ = inc_p1;
}
```

Le fil est un `flrt::Ref<flt::Capteur>`, une référence comptée : « Instancier », « Méthode » et « Détruire » deviennent `flrt::make`, `flrt::use` et `flrt::destroy`, chacun avec le lieu qu'une erreur citera. « Propriétés » prend l'objet une fois par `flrt::use`, puis lit ou écrit chaque ligne dans l'ordre : l'attribut lui-même, ou son accesseur. Dans le VI principal de l'exemple :

```cpp
    // Instancier Capteur [n1]
    const flrt::Ref<flt::Capteur> capteur_n1 = flrt::make<flt::Capteur>([&](flt::Capteur& neuf_n1) { neuf_n1.fl_construire(std::string("T1"), 2.0, 0.5); }, "VI « Main », bloc n1");
    …
        // Capteur : mesurer [i1]
        double mesurer_i1_valeur{};
        flrt::use(capteur_n1, "VI « Main », bloc i1")->mesurer(elem_f1_t3, mesurer_i1_valeur);
    …
    // Propriétés Capteur [u1]
    const auto objet_u1 = flrt::use(tunnel_f1_t6, "VI « Main », bloc u1");
    const int32_t lectures_u1 = objet_u1->lectures_;
    double gain_u1{};
    objet_u1->lire_gain(gain_u1);
    …
    // Détruire Capteur [d1]
    flrt::destroy(tunnel_f1_t6, "VI « Main », bloc d1");
```

Le second capteur, `capteur_n2`, disparaît à la fin de `vi_Main` : son destructeur s'exécute là. `fl_object.h` n'est copié dans le dossier généré que pour un projet qui a une classe.

## Héritage et interfaces

Une classe peut **hériter** d'une autre, sa **classe de base** (0.44) : elle en reçoit les attributs et les méthodes, et ajoute les siens. Un voltmètre et un thermocouple sont deux sortes d'instrument : chacun a le nom et le compte des relevés d'« Instrument », et sa façon de mesurer. L'héritage se poursuit sur autant de niveaux qu'il faut. C'est l'héritage public du C++, et celui des classes de LabVIEW.

### Une classe dérivée

Sur la carte d'une classe, la ligne **« Hérite de »** choisit sa classe de base, parmi les autres classes du projet : ni elle-même, ni une classe qui en dérive déjà, ni une interface. Sous ses tableaux, la carte rappelle ce qu'elle reçoit : « Attributs hérités », « Méthodes héritées », chacun avec, au survol, la classe qui le déclare. Dans l'arbre du projet, l'infobulle d'une classe nomme sa base.

![La page « Types » de l'exemple DemoHeritage : la classe Voltmètre, qui hérite d'Instrument et implémente Étalonnable, ses attributs privés, ceux qu'elle hérite, ses membres avec leur portée et la méthode qu'ils redéfinissent, et la classe C++ qui en est générée](docs/heritage.png)

**Un objet d'une classe dérivée va partout où un objet de sa base est attendu**, sans point de conversion : c'est le même objet, vu par sa base. Un voltmètre se câble sur l'entrée « Instrument » d'un sous-VI, se range dans une variable « Instrument », et « Sélectionner » entre un voltmètre et un thermocouple rend un instrument. L'inverse est refusé : un instrument n'est pas forcément un voltmètre.

Sur un objet de la classe dérivée, « Méthode » propose ses méthodes, puis celles qu'elle hérite ; « Propriétés » ses attributs, puis ceux de ses ancêtres qui se nomment d'ici. « Instancier » exécute son constructeur, ou, si elle n'en a pas, celui de l'ancêtre le plus proche qui en a un, avec ses entrées ; s'il y en a plusieurs, celui qu'il choisit (0.45).

Un attribut ne porte pas le nom d'un attribut hérité, qu'il masquerait ; une classe ne peut pas être l'un de ses propres ancêtres. La vérification du projet le dit.

### Portée : publique, protégée, privée

La **portée** d'un attribut, et celle d'une méthode, se choisit dans la colonne « Portée » de la carte, ou, pour une méthode, dans sa fiche :

| Portée | Où il se nomme |
| --- | --- |
| Publique | Partout |
| Protégée | Dans les membres de sa classe, et dans ceux des classes qui en dérivent, sur un objet de leur propre classe (ou d'une classe qui en dérive) |
| Privée | Dans les seuls membres de sa classe. C'est la portée d'un attribut qu'on vient d'ajouter |

Hors de là, un attribut se lit et s'écrit par ses accesseurs, comme un attribut privé (voir « Accesseurs ») ; une méthode ne s'appelle pas. Dans l'arbre, une méthode protégée porte la mention « protégée ».

### Méthodes virtuelles

La colonne **« Virtuelle »** de la carte, ou la fiche de la méthode, a trois choix :

| Choix | Ce qu'il fait |
| --- | --- |
| — | Une méthode ordinaire. Une classe dérivée ne peut pas en déclarer une de même nom : elle la masquerait |
| virtuelle | Une classe dérivée peut la **redéfinir** : appelée sur un objet, c'est la méthode de la classe de l'objet qui s'exécute, même par un fil, une variable ou une entrée de sous-VI qui le voit comme un objet de sa base |
| pure | Elle n'a pas de code : seules ses entrées et ses sorties comptent, son diagramme ne s'exécute pas. Sa classe devient **abstraite** |

Une méthode qui porte le nom d'une méthode virtuelle d'un ancêtre la redéfinit : elle est virtuelle d'office, et la carte dit « redéfinit Instrument ». Elle doit avoir les mêmes entrées et les mêmes sorties, du même type et dans le même ordre ; sa portée peut changer.

**« Redéfinir ▾ »**, en bas de la carte d'une classe dérivée, liste les méthodes héritées qu'elle peut redéfinir et qu'elle n'a pas encore. En choisir une crée la méthode de même nom, de même portée, aux mêmes entrées et aux mêmes sorties, et l'ouvre. Son diagramme lit les entrées, les passe à « Méthode parente », et écrit ce qu'il rend dans les sorties : elle fait d'abord ce que fait la base, à vous de la compléter, ou de remplacer « Méthode parente ». Pour une méthode pure, il n'y a rien à reprendre : le diagramme est vide.

Renommer une méthode virtuelle renomme ses redéfinitions dans les classes dérivées, et les nœuds « Méthode » qui les appellent.

### Classes abstraites et interfaces

Une classe est **abstraite** quand une méthode virtuelle pure, la sienne ou celle d'un ancêtre, n'est redéfinie ni par elle, ni par un ancêtre plus proche. Sa carte porte l'étiquette « abstraite », qui dit au survol quelles méthodes restent pures, et « Instancier » la refuse. Elle sert de base : ses classes dérivées, qui redéfinissent ces méthodes, s'instancient.

Une **interface** se crée par « Ajouter un type ▾ », « Interface ». Elle n'a que des méthodes, toutes publiques et virtuelles pures, sans attribut, sans constructeur ni destructeur : c'est ce que promettent les classes qui l'implémentent. Sur la carte d'une classe, la ligne **« Implémente »** ajoute une interface (le bouton +) ou la retire (la croix de son étiquette). Une classe a une seule classe de base, et autant d'interfaces qu'il faut ; celles de ses ancêtres sont aussi les siennes.

Un objet d'une classe qui implémente une interface va partout où l'interface est attendue : une entrée de sous-VI, une variable, une broche. « Méthode » sur une interface appelle l'une de ses méthodes : c'est celle de la classe de l'objet qui s'exécute. « Détruire » sur une interface exécute les destructeurs de la classe de l'objet. Une interface ne s'instancie pas, et dans l'arbre du projet elle a un losange creux, ◇.

### Méthode parente

**« Méthode parente »**, de la famille « Classe », s'offre dans les membres d'une classe dérivée ; c'est le nœud Call Parent Method de LabVIEW. Il n'a pas d'objet à câbler : c'est celui sur lequel le membre s'exécute.

- Dans une méthode qui en redéfinit une, il exécute la méthode **telle que la classe de base la définit**, avec ses entrées et ses sorties : `décrire` du voltmètre y prend le texte d'« Instrument », et le complète.
- Dans un **constructeur**, il exécute le constructeur de l'ancêtre le plus proche qui en a un, avec ses entrées : le constructeur de « Voltmètre » passe le nom à celui d'« Instrument », puis range son gain. Si cet ancêtre en a plusieurs (0.45), « Constructeur », dans la fiche du nœud, choisit le sien. Sans « Méthode parente », le constructeur de la base qui n'a pas d'entrée s'exécute de lui-même avant le diagramme ; s'ils en ont tous, la vérification demande de poser le nœud et de câbler celles du constructeur choisi. Il s'y pose une seule fois, hors de toute structure.
- Il n'a pas sa place dans un **destructeur** : les destructeurs s'enchaînent seuls, celui de la classe de l'objet d'abord, puis ceux de ses ancêtres, jusqu'à la racine. Une erreur levée par l'un n'empêche pas les suivants ; la première continue son chemin.

Une méthode pure de la base, ou une méthode d'interface, n'a pas de code : « Méthode parente » n'a rien à y exécuter, la vérification le dit.

### Dans le code C++

Une classe dérivée hérite de sa base, et de ses interfaces : `class Voltmetre : public Instrument, public Etalonnable`. Une interface est une classe sans attribut, dont toutes les méthodes sont virtuelles pures ; une classe sans base hérite toujours de `flrt::Object`. Pour l'exemple `DemoHeritage` :

```cpp
// Étalonnable : Ce qui se règle sur le banc : un instrument qui accepte un décalage
class Etalonnable {
public:
    virtual ~Etalonnable() = default;
    virtual void etalonner(double decalage) = 0;   // « étalonner » : …
};

// Instrument : Un instrument du banc : un nom, et le nombre de relevés faits. Abstraite : …
class Instrument : public flrt::Object {
public:
    static constexpr const char* fl_name = "Instrument";
    ~Instrument() override;
    void fl_fermer() override;
    void fl_construire(const std::string& nom);   // « Constructeur » : constructeur ; …
    void fl_detruire();   // « Destructeur » : destructeur ; …
    virtual void decrire(std::string& texte);   // « décrire » : …
    void relever(double brut, double& mesure);   // « relever » : …
    int32_t releves_ = 0;   // « relevés » : nombre de relevés faits

protected:
    virtual void mesurer(double brut, double& mesure) = 0;   // « mesurer » : …
    std::string nom_;   // « nom »
};

// Voltmètre : Un voltmètre : la tension brute, corrigée par un gain et un décalage
class Voltmetre : public Instrument, public Etalonnable {
public:
    static constexpr const char* fl_name = "Voltmètre";
    void fl_construire(const std::string& nom, double gain);   // « Constructeur » : constructeur ; …
    void decrire(std::string& texte) override;   // « décrire » : …
    void etalonner(double decalage) override;   // « étalonner » : …

protected:
    void mesurer(double brut, double& mesure) override;   // « mesurer » : …

private:
    double gain_ = 1.0;   // « gain »
    double decalage_ = 0.0;   // « décalage »
};
```

Une méthode pure n'a pas de fichier `.cpp`. « Méthode parente » appelle la fonction de la base par son nom qualifié, `flt::Instrument::decrire(decrire_p1_texte);` ; dans un constructeur, `flt::Instrument::fl_construire(nom);`. Le fil d'un objet dérivé passé là où sa base est attendue devient une référence à la base, `flrt::Ref<flt::Instrument>(voltmetre_n1)`, qui désigne le même objet. Les destructeurs s'enchaînent par `fl_fermer`, virtuelle : celle d'une classe qui a un destructeur exécute son diagramme, puis celle de la base qui en a un ; « Détruire » et la disparition de l'objet l'appellent.

## Surcharge

Plusieurs VI peuvent porter **le même nom de fonction**, s'ils diffèrent par leurs **entrées** : leur type, leur nombre ou leur ordre (0.45). Ce sont les **surcharges** d'une fonction : « Moyenne » d'un tableau de réels, de deux nombres, d'un tableau d'entiers. Chaque appel choisit celle qu'il exécute, et prend ses broches. De même pour les méthodes d'une classe, et pour ses constructeurs. C'est la surcharge des fonctions du C++, et ce que LabVIEW fait avec un VI polymorphe, sans le VI qui réunit ses instances : ici, le nom suffit.

![L'exemple DemoSurcharge : dans l'arbre, les trois « Moyenne » et les surcharges de « écrire », chacune suivie de ses entrées ; sur le diagramme, leurs appels ; dans la fiche de l'appel choisi, la liste « Surcharge »](docs/surcharge.png)

### Créer une surcharge

**« Ajouter une surcharge »**, au clic droit sur un VI de l'arbre, ou dans la fiche d'une surcharge, crée sa copie, de même nom de fonction, et l'ouvre : changez ensuite le type ou le nombre de ses entrées, et son diagramme. Pour une méthode, de même au clic droit dans l'arbre, ou par ⊕ sur sa ligne de la carte de la classe ; pour un constructeur, « Ajouter un constructeur ».

Chaque surcharge garde son propre fichier : « Moyenne », « Moyenne (2) », « Moyenne (3) ». L'arbre, les onglets et la palette la montrent par le nom de sa fonction, suivi des noms de ses entrées, « Moyenne (a, b) » ; quand deux surcharges ont des entrées de mêmes noms, leurs types plutôt, « Moyenne ([DBL]) », « Moyenne ([I32]) ». Sa fiche dit qu'elle est une surcharge, nomme son fichier, et ouvre les autres d'un clic.

| Règle | Pourquoi |
| --- | --- |
| Deux surcharges ont des entrées différentes : un type, leur nombre ou leur ordre | Le C++ choisit une surcharge d'après le type des arguments : avec les mêmes entrées, il ne saurait laquelle prendre. Une entrée et sortie compte comme une entrée ; une entrée répétable, comme un tableau |
| Pas d'entrée ni de sortie qui donnerait, en C++, les mêmes paramètres à deux surcharges | Une sortie est aussi un paramètre : (a → moyenne) et (a, entrée et sortie moyenne) s'écrivent tous deux `(double a, double& moyenne)` |
| Une surcharge ne prend ni la liste variable du C, ni le modèle variadique | Sous ces formes, le nombre d'arguments ne dit plus quelle surcharge appeler : elle prend les tableaux |
| Le nom d'une fonction surchargée ne se donne pas à un autre VI | « Ajouter une surcharge » sur l'une des siennes en crée une autre ; un nouveau VI, une copie, un renommage, sous ce nom, sont refusés |
| Renommée, une surcharge devient une fonction à elle | Sauf sous le nom de sa propre fonction. Les appels la suivent ; ses redéfinitions aussi, pour une méthode |
| Dupliquée, elle aussi | « Dupliquer » fait une fonction nouvelle, du nom de la copie |

### Choisir la surcharge qu'exécute un appel

Dans la fiche d'un appel de sous-VI, **« Surcharge »** liste les fonctions de ce nom ; de même au clic droit du nœud. En changer garde les fils : chacun suit la broche de même nom, puis, dans l'ordre, celles qui restent ; ceux qui ne trouvent plus de broche tombent, et un message le dit. Le titre du nœud est le nom de la fonction ; ses broches disent la surcharge.

La fiche de **« Méthode »** choisit d'abord la méthode, par le nom de sa fonction, puis, quand elle en a plusieurs, sa surcharge. **« Instancier »**, d'une classe qui a plusieurs constructeurs, a la liste « Constructeur » ; « Méthode parente », dans le constructeur d'une classe dérivée, aussi : il exécute celui de la base qu'elle choisit. Glisser un constructeur de l'arbre pose un « Instancier » qui l'a choisi.

### Surcharges héritées

Une classe dérivée peut **ajouter sa surcharge** à celles d'une méthode qu'elle hérite : « JournalMesures » écrit aussi une série de mesures, en plus d'un message, d'un nombre ou d'un code. Sur un objet de cette classe, « Méthode » propose les quatre. Ses entrées diffèrent de celles des surcharges héritées. Une méthode qui porte le **nom de fichier** d'une méthode héritée la **redéfinit**, comme en 0.44 : « Redéfinir ▾ » crée la redéfinition d'une surcharge sous son nom de fichier, et lui garde son nom de fonction.

### Dans le code C++

Une vraie surcharge : un seul nom de fonction, une déclaration par surcharge, chacune dans ses fichiers, nommés d'après celui du VI.

```cpp
// vi_Moyenne.h      (VI « Moyenne »)
void vi_Moyenne(const std::vector<double>& valeurs, double& moyenne);
// vi_Moyenne_2.h    (VI « Moyenne (2) », une surcharge de « Moyenne »)
void vi_Moyenne(double a, double b, double& moyenne);

// fl_types.h
class Journal : public flrt::Object {
public:
    void fl_construire();                          // « Constructeur »
    void fl_construire(const std::string& nom);   // « Constructeur (2) »
    virtual void ecrire(const std::string& message);
    void ecrire(double valeur);                    // « écrire (2) »
    void ecrire(int32_t code);                     // « écrire (3) »
    …
};

class JournalMesures : public Journal {
public:
    using Journal::ecrire;   // les surcharges de « écrire » héritées de « Journal »
    void ecrire(const std::string& message) override;
    void ecrire(const std::vector<double>& serie);   // « écrire (4) »
};
```

En C++, une fonction membre d'une classe dérivée masque toutes celles de même nom de sa base : le `using` les garde visibles. Une surcharge privée de la base l'empêche, et la vérification le dit. L'appel d'une fonction surchargée lui donne des arguments du type exact de ses entrées, une constante typée ou une conversion écrite (`static_cast<uint8_t>(…)`) : le C++ choisit ainsi la même surcharge que le diagramme. Un projet sans surcharge garde exactement le code de la 0.44.

## Opérateurs

Une classe peut définir les **opérateurs** `+`, `-`, `*`, `/`, `==` et `<` pour ses objets (0.46). Les blocs qui portent leur nom, « Additionner », « Soustraire », « Multiplier », « Diviser », « Égal ? » et « Inférieur ? », les appliquent quand leur entrée x reçoit un objet de la classe : `a + b` additionne deux vecteurs, `a == b` compare deux mesures, `a < b` les range. C'est la surcharge des opérateurs du C++ ; LabVIEW n'en a pas, ses classes passent par des méthodes.

![L'exemple DemoOperateurs : dans l'arbre, les opérateurs de « Vecteur », chacun avec son symbole ; sur le diagramme, « Additionner », « Soustraire », « Multiplier », « Égal ? », « Inférieur ? » et « Supérieur ? » sur des vecteurs ; dans la fiche d'« Additionner », l'opérateur qu'il applique](docs/operateurs.png)

### Définir un opérateur

**« Ajouter un opérateur ▾ »**, sur la carte de la classe, propose les six. L'opérateur est une méthode de la classe, nommée d'après le bloc qui l'applique, « Additionner », et son diagramme s'ouvre :

| Ce qu'il a | Pourquoi |
| --- | --- |
| « Cet objet » | x, l'objet à gauche de l'opérateur, sur lequel il s'exécute |
| Une seule entrée, « autre » | y, ce qui est à droite : un objet de la classe, d'abord ; changez son type pour multiplier par un nombre |
| Une seule sortie, « résultat » | Ce que rend l'opérateur : un objet de la classe pour `+`, `-`, `*` et `/`, d'ordinaire un objet neuf, qu'il instancie ; un booléen pour `==` et `<` |
| Public | Les blocs qui l'appliquent servent partout où passe un objet de la classe |

L'arbre et la carte le montrent par son symbole, « opérateur + » ; glissé de l'arbre sur un diagramme, il pose le bloc qui l'applique. Il peut être virtuel, et une classe dérivée le redéfinir (« Redéfinir ▾ » ; « Méthode parente » y exécute celui de la base) ; une interface peut en déclarer un, virtuel pur.

### L'appliquer

Un bloc applique l'opérateur de la classe de l'objet que reçoit son entrée x. Sa fiche le nomme, et « Ouvrir l'opérateur » l'ouvre.

| Bloc | Sur deux objets |
| --- | --- |
| « Additionner », « Soustraire », « Multiplier », « Diviser » | x + y, x − y, x × y, x ÷ y ; « Additionner » et « Multiplier » à plusieurs entrées, de proche en proche : (x + y) + y2 |
| « Égal ? » | x == y ; sans opérateur `==`, il dit si les deux fils désignent le même objet, comme depuis la 0.41 |
| « Différent ? » | le contraire de x == y |
| « Inférieur ? » | x < y |
| « Supérieur ? », « Inférieur ou égal ? », « Supérieur ou égal ? » | par `<` : y < x, non (y < x), non (x < y) |

Plusieurs opérateurs de même symbole sont des **surcharges** (voir « Surcharge ») : `v × 2,5` et `v × w` dans DemoOperateurs, l'un par un nombre, l'autre, le produit scalaire, par un vecteur. Le bloc prend celle dont l'entrée est du type de ce que reçoit y, sinon la seule qui l'accepte ; ⊕, sur la ligne d'un opérateur, en ajoute une.

| Ce que la vérification refuse | Pourquoi |
| --- | --- |
| Un objet sur l'entrée y seulement : 2 × v | L'opérateur est celui de l'objet de gauche ; écrivez v × 2 |
| Une valeur qu'aucune surcharge ne prend, ou que plusieurs prennent | Le C++ ne saurait laquelle appeler : convertissez la valeur |
| « Inférieur ? » sur une classe sans opérateur `<` | Deux objets n'ont pas d'ordre d'eux-mêmes |
| Un opérateur qui s'applique à lui-même, directement ou non | Il ne finirait pas |
| « Méthode » sur un opérateur | Son bloc l'applique |

### Dans le code C++

De vrais opérateurs, membres de la classe, qui rendent leur résultat ; le VI les appelle sur l'objet de gauche, que l'appel tient le temps du calcul.

```cpp
// fl_types.h
class Vecteur : public flrt::Object {
public:
    …
    flrt::Ref<flt::Vecteur> operator+(const flrt::Ref<flt::Vecteur>& autre);   // « Additionner » : La somme de deux vecteurs.
    …
    flrt::Ref<flt::Vecteur> operator*(double k);   // « Multiplier » : Le vecteur multiplié par un nombre.
    double operator*(const flrt::Ref<flt::Vecteur>& autre);   // « Multiplier (2) » : Le produit scalaire de deux vecteurs.
    …
    bool operator==(const flrt::Ref<flt::Vecteur>& autre);   // « Égal » : Vrai si les deux vecteurs ont les mêmes coordonnées.
    …
};

// vi_Main.cpp
const flrt::Ref<flt::Vecteur> add_a1 = (*flrt::use(vecteur_n1, "VI « Main », bloc a1")) + vecteur_n2;
const double mul_m1 = (*flrt::use(vecteur_n1, "VI « Main », bloc m1")) * vecteur_n2;
const bool gt_c4 = (*flrt::use(vecteur_n2, "VI « Main », bloc c4")) < vecteur_n1;   // « Supérieur ? » : y < x
```

Le fichier d'un opérateur se nomme d'après lui, `cls_Vecteur_operateur_plus.cpp`. Un fil vide, ou un objet détruit, à gauche de l'opérateur lève l'erreur −12, comme pour une méthode. Un projet sans opérateur garde exactement le code de la 0.45.

## Membres de classe

Un attribut, une méthode appartiennent d'ordinaire à chaque objet : chaque mesure a sa valeur, et sa méthode s'exécute sur elle. Un **membre de classe** appartient à la classe elle-même (0.47) : un seul attribut pour tous ses objets, une méthode qui s'exécute sans objet. C'est le « static » du C++ ; LabVIEW en tient lieu par des VI qui ne prennent pas l'objet, et par des variables globales fonctionnelles.

![L'exemple DemoStatiques : dans l'arbre, la classe finale « Convertisseur » et sa méthode de classe, la méthode constante de « Mesure », le journal à instance unique ; sur le diagramme, « Instance Journal », l'appel de la méthode de classe sans objet, « Propriétés de la classe » ; dans la fiche de celui-ci, « Sur : la classe »](docs/statiques.png)

### Sur la carte de la classe

| Réglage | Ce qu'il fait |
| --- | --- |
| « Sorte » d'un attribut : de l'objet | chaque objet a le sien ; « Propriétés » sur un objet le lit et l'écrit, comme avant |
| « Sorte » : de classe | un seul pour toute la classe, à sa valeur initiale au démarrage du programme. Sans accesseur : « Propriétés de la classe » le lit et l'écrit, selon sa portée |
| « Sorte » : constante | de classe, et elle ne s'écrit pas : une valeur (nombre, texte, tableau, cluster…), pas un objet |
| « Rôle » d'une méthode : méthode de classe | elle s'exécute sans objet : son diagramme n'a ni « Cet objet » ni « Méthode parente » ; elle n'est pas virtuelle |
| « Rôle » : méthode constante | elle ne change pas l'objet. Sur « Cet objet », son diagramme lit les attributs sans les écrire, et n'appelle que des méthodes et des opérateurs constants ; il peut écrire un autre objet, ou un attribut de classe. Un getter créé par la case « Getter et setter » l'est d'office |
| « Finale » | aucune classe n'en dérive : « Hérite de » ne la propose plus |
| « Instance unique » | un seul objet, que son constructeur, sans entrée, crée à son premier usage, et qui vit jusqu'à la fin du programme. Aucune classe n'en dérive |

### S'en servir

| Bloc | Membre de classe |
| --- | --- |
| « Propriétés », « Sur : la classe » (sa fiche), ou « Propriétés de la classe » (palette) | lit et écrit les attributs de classe, lit les constantes ; pas d'objet à câbler, ni à rendre |
| « Méthode » sur une méthode de classe | l'appelle sans objet : ses entrées et ses sorties seules. Glissée de l'arbre, une méthode de classe pose son appel |
| « Instancier » une classe à instance unique | « Instance Journal » : rend son objet, le même à chaque fois. Glissée de l'arbre, la classe le pose |
| « Détruire » une instance unique | refusé : elle vit jusqu'à la fin du programme, où son destructeur s'exécute. Par sa classe de base, le refus vient à l'exécution, l'erreur −12 |

Entre des tâches, un attribut de classe se lit et s'écrit sous le verrou des variables partagées, comme un attribut ; une constante, qui ne change pas, sans lui ; l'instance unique se crée une seule fois, même demandée ensemble. Comme pour une variable globale, deux tâches qui ajoutent 1 au même attribut de classe le font dans une section exclusive.

| Ce que la vérification refuse | Pourquoi |
| --- | --- |
| « Cet objet » dans une méthode de classe | elle n'a pas d'objet |
| Une méthode de classe virtuelle, constante, ou d'une interface | sans objet, il n'y a rien à redéfinir ni à garder constant |
| Un attribut de classe sur « Propriétés » d'un objet, un attribut de l'objet sur « Propriétés de la classe » | l'un n'est pas dans l'objet, l'autre n'existe que dans un objet |
| Écrire une constante ; une constante qui serait un objet | une constante ne change pas, et un objet change |
| Une méthode constante qui écrit un attribut de cet objet, ou y appelle une méthode, ou y applique un opérateur, qui ne l'est pas | le C++ le refuserait |
| Une classe qui dérive d'une classe finale, ou à instance unique | aucune n'en dérive |
| Une classe à instance unique dont le constructeur a des entrées, ou qui en a plusieurs ; abstraite | son objet se crée de lui-même, sans rien recevoir |

### Dans le code C++

```cpp
// fl_types.h
class Convertisseur final : public flrt::Object {
public:
    …
    static void vers_kelvin(double celsius, double& kelvin);   // « vers_kelvin » : …
    static constexpr double zero_absolu_ = -273.15;   // « zéro absolu » : En degrés Celsius
    static inline int32_t conversions_ = 0;   // « conversions » : Le nombre de conversions faites
};

class Mesure : public flrt::Object {
public:
    …
    void kelvin(double& kelvin_out) const;   // « kelvin » : La mesure en kelvins.
    static inline int32_t creees_ = 0;   // « créées » : Le nombre de mesures créées
    …
};

class Journal final : public flrt::Object {
public:
    …
    static flrt::Ref<flt::Journal> fl_instance();   // son instance unique, créée au premier appel
    …
};

inline flrt::Ref<Journal> Journal::fl_instance()
{
    static const flrt::Ref<Journal> unique = flrt::make_single<Journal>([](Journal& objet) { objet.fl_construire(); }, "instance unique de « Journal »");
    return unique;
}

// vi_Main.cpp
const flrt::Ref<flt::Journal> journal_j1 = flt::Journal::fl_instance();
flt::Convertisseur::vers_kelvin(-40.0, vers_kelvin_m3_kelvin);
const int32_t creees_p1 = flt::Mesure::creees_;
```

Le C++ garantit que `fl_instance` crée l'objet une seule fois, même si des tâches l'appellent ensemble. Un projet sans membre de classe garde exactement le code de la 0.46.

## Algèbre

La famille **Algèbre** (0.15) traite les tableaux de flottants comme des vecteurs, à une dimension, et, depuis la 0.19, les matrices comme une classe : « matrice (DBL) » est un type à part entière, `flrt::Matrix` dans le code généré, distinct du tableau à deux dimensions. Son fil est double et brun.

| Groupe | Blocs |
| --- | --- |
| Vecteurs | Produit scalaire, Produit vectoriel (en trois dimensions), Norme, Vecteur unitaire, Angle entre deux vecteurs (en radians) |
| Matrices | Constante matrice, Produit de matrices, Matrice fois vecteur, Transposée, Matrice identité, Dimensions d'une matrice, Trace, Déterminant, Matrice inverse, Résoudre un système, Tableau en matrice, Matrice en tableau ; Propriétés d'une matrice, Méthode d'une matrice |

- **Constante matrice** : un double-clic la saisit, une rangée par ligne, ses valeurs séparées par un espace ou un point-virgule (`4 7`, puis `2; 6`) ; toutes les rangées ont la même longueur. Une variable peut aussi être une matrice : le type « Matrice (DBL) », sans forme à choisir.
- **Le calcul matriciel, par les blocs de la famille Numérique** : quand une matrice arrive sur « Additionner », « Soustraire », « Multiplier », « Diviser » ou « Opposé », le bloc fait le calcul matriciel, que le code écrit comme on l'écrirait à la main.

| Câblé | Rendu | Code généré |
| --- | --- | --- |
| « Additionner » A et B | la somme, de mêmes dimensions | `A + B` |
| « Multiplier » A et B | le produit matriciel | `A * B` |
| « Multiplier » A et un tableau v | le vecteur A · v | `A * v` |
| « Multiplier » `2` et A, « Diviser » A et `2` | chaque élément multiplié, divisé | `2.0 * A`, `A / 2.0` |
| « Additionner » A et `0,5` | chaque élément augmenté de 0,5, comme dans MATLAB | `A + 0.5` |
| « Opposé » de A | chaque élément changé de signe | `-A` |

- « Multiplier » à plusieurs entrées calcule de gauche à droite : `A * B * 2.0`. Un vecteur ne se multiplie qu'à droite d'une matrice ; on ne divise une matrice que par un nombre ; un complexe ne s'y combine pas (il n'y a pas de matrice de complexes) : l'analyse le dit avant de compiler.
- **Conversions** : un tableau à deux dimensions (de flottants ou d'entiers) câblé sur une entrée qui attend une matrice y est converti, et une matrice câblée sur une entrée de tableau aussi : « Indexer un tableau » en rend une rangée, « Taille d'un tableau » le nombre de rangées. Un point sur l'entrée le signale, comme toute conversion. « Tableau en matrice » et « Matrice en tableau » le font explicitement. Un autre bloc numérique (« Sinus », « Racine carrée »…) s'applique à chaque élément d'une matrice et rend un tableau. Une matrice ne forme pas de tableau : pas de tableau de matrices, ni de tunnel indexé sur une matrice.
- **Dimensions** : des dimensions qui ne s'accordent pas lèvent une erreur de **code −5**, dont le message dit le calcul et les dimensions reçues : « produit de matrices : 2 × 3 par 2 × 2 (la première doit avoir autant de colonnes que la seconde a de rangées) ». Contrairement à un indice hors d'un tableau, il n'y a pas là de résultat raisonnable à rendre en silence. Un tableau aux rangées de longueurs différentes ne devient pas une matrice : erreur −5 aussi.
- **Calcul impossible** : l'inverse d'une matrice singulière, la solution d'un système qui n'en a pas d'unique, la direction d'un vecteur nul lèvent une erreur de **code −6**. Le déterminant d'une matrice singulière vaut simplement 0.
- **D'où vient l'erreur** : un bloc qui appelle une méthode dit d'où vient son erreur (« VI « Main », bloc n7 ») ; un opérateur (`A + B`) ne le peut pas : son message dit l'opération et les dimensions.
- **Méthode** : élimination de Gauss avec recherche partielle du pivot, pour le déterminant, l'inverse (Gauss-Jordan) et la résolution. Une matrice est tenue pour singulière quand un pivot ne dépasse pas n · ε fois son plus grand coefficient.
- Une gestion d'erreur attrape ces erreurs comme les autres : son cadre « En cas d'erreur » lit le code et le message.
- La classe est dans `fl_algebra.h`, copié dans `build/gen` avec le reste du runtime : un bloc écrit en C++ peut s'en servir (`flrt::Matrix`, `m.rows()`, `m(i, j)`, `m.det()`, `m.solve(b)`, `flrt::Matrix::identity(3)`…).

### Propriétés et méthodes

Un nœud de propriétés lit ce qu'une valeur a ; un nœud de méthode lui applique une opération (0.19). Ils se trouvent dans la famille de leur type de valeur : « Propriétés d'une matrice » et « Méthode d'une matrice » dans Algèbre, « Propriétés d'un complexe » et « Méthode d'un complexe » dans Numérique, groupe Complexes. Leur bandeau est jaune pâle, comme dans LabVIEW.

| Type de valeur | Propriétés | Méthodes |
| --- | --- | --- |
| Matrice | Lignes, Colonnes, Carrée ?, Trace, Déterminant | Transposer, Inverser, Résoudre (b), Élément (ligne, colonne), Ligne (indice), Colonne (indice), En tableau |
| Complexe | Partie réelle, Partie imaginaire, Module, Argument | Conjugué, Puissance (exposant) |

- **Un nœud de propriétés** a une sortie par propriété, deux quand il vient d'être posé. Chacune se choisit dans les propriétés du nœud ; on en ajoute en l'étirant par la poignée sous le bloc, par son menu (« Ajouter une propriété ») ou par le compteur. La croix à côté d'une propriété, dans la fiche, ou « Retirer cette ligne », au clic droit sur elle, retire celle-là (après la 0.62). Une propriété ne figure qu'une fois sur un nœud.
- **Un nœud de méthode** a l'entrée de la valeur, puis celles de la méthode, et ses sorties ; la méthode se choisit dans les propriétés du nœud. Les fils des broches qui disparaissent tombent, en le disant.
- Le type de valeur d'un nœud se change aussi dans ses propriétés. Un tableau à deux dimensions câblé sur le nœud d'une matrice y est converti ; une autre valeur est refusée.
- Le code les écrit comme on les écrirait à la main : `const int32_t rows_n5 = matrix_n3.rows();`, `matrix_n3.inverse(…)`, `std::abs(z)`. Ces nœuds sont pensés pour servir tels quels aux classes de la feuille de route (étape 7).

## Analyse

La famille **Analyse** (0.26) calcule sur des mesures : des séries, c'est-à-dire des tableaux de flottants, et des champs, des tableaux à deux dimensions. Un tableau d'entiers y est converti. Ses vingt-quatre blocs suivent les résultats de numpy et de scipy, auxquels ils sont comparés.

| Groupe | Blocs |
| --- | --- |
| Dérivées et intégrales | Écarts successifs, Somme cumulée, Dérivée, Dérivée selon des abscisses, Intégrale, Intégrale selon des abscisses, Intégrale de Simpson, Intégrale cumulée |
| Champs sur une grille | Gradient d'un champ, Divergence d'un champ, Rotationnel d'un champ, Laplacien d'un champ |
| Statistiques | Écart type et variance, Médiane, Centile, Valeur efficace, Histogramme, Covariance et corrélation |
| Interpolation et ajustement | Interpoler, Interpoler par une spline, Ajustement linéaire, Ajustement polynomial, Évaluer un polynôme, Ajustement exponentiel |

- **Une série à pas constant** : les blocs qui ont une entrée « pas » (1 par défaut) supposent des mesures régulières, une toutes les « pas » secondes, par exemple. La **dérivée** prend des différences centrées, `(y[k+1] − y[k−1]) / (2 · pas)`, et d'un seul côté aux deux bouts : elle a la taille de la série. L'**intégrale** suit les trapèzes, ou les paraboles de **Simpson**, exactes pour un polynôme de degré 3 ; pour un nombre pair de valeurs, le dernier intervalle suit la parabole des trois dernières. L'**intégrale cumulée** commence à 0.
- **Une série prise à des instants quelconques** : « Dérivée selon des abscisses » et « Intégrale selon des abscisses » reçoivent les instants avec les mesures. Pour dériver, ils doivent croître, ou décroître, strictement.
- **Un champ sur une grille** : un tableau à deux dimensions, ou une matrice, dont toutes les rangées ont la même longueur. La rangée i est à l'ordonnée `i · dy`, la colonne j à l'abscisse `j · dx`, comme les pixels d'une image. Le **gradient** rend ∂f/∂x, calculé le long des rangées, et ∂f/∂y, le long des colonnes ; la **divergence** d'un champ de vecteurs (Fx, Fy), ∂Fx/∂x + ∂Fy/∂y ; le **rotationnel** d'un champ plan, sa composante selon z, ∂Fy/∂x − ∂Fx/∂y ; le **laplacien**, ∂²f/∂x² + ∂²f/∂y², qui demande trois points par axe.
- **Statistiques** : l'écart type d'un échantillon divise par n − 1 (l'entrée « échantillon », vraie par défaut), celui d'une population entière par n. Le centile interpole entre les deux valeurs qui l'encadrent : 50 donne la médiane, 25 et 75 les quartiles. L'histogramme répartit les valeurs en classes égales, du minimum au maximum, le maximum comptant dans la dernière ; les valeurs qui ne sont pas des nombres finis n'y comptent pas. Une série vide donne 0 ; une série qui contient un « pas un nombre » donne une médiane et des centiles qui n'en sont pas.
- **Interpoler** : une courbe donnée par ses points, des abscisses qui croissent strictement, et un x. Entre deux points, la droite qui les joint, ou la spline cubique naturelle, une courbe lisse qui passe par chaque point ; hors de la courbe, la valeur du bout le plus proche. x peut être un tableau, et même un tableau à deux dimensions : chacun de ses éléments est interpolé.
- **Ajuster** : la droite, le polynôme ou l'exponentielle les plus proches des points, au sens des moindres carrés, avec leur coefficient de détermination R², 1 pour un ajustement exact ; pour des ordonnées toutes égales, où il n'est pas défini, 1 si l'ajustement les suit (à l'arrondi près), 0 sinon. Les coefficients d'un polynôme vont du terme constant au plus haut degré, `c0 + c1 x + c2 x² + …` : « Évaluer un polynôme » les reprend. L'exponentielle s'ajuste sur ln y : ses ordonnées doivent être positives ; pour une décroissance, b est négatif, et la constante de temps vaut −1/b.
- **Erreurs** : un pas nul, des abscisses en désordre, un nombre de classes ou un degré hors de leurs bornes lèvent une erreur de code −4 ; deux séries de tailles différentes, une courbe vide, un champ aux rangées inégales, deux composantes de dimensions différentes, une erreur de code −5, comme en algèbre ; une droite ou un polynôme que les points ne suffisent pas à fixer, une erreur de code −6. Le message dit le calcul et les valeurs en cause : « dérivée : le pas doit être un nombre non nul (0 reçu) ».
- Les fonctions sont dans `fl_analysis.h`, copié dans `build/gen` avec le reste du runtime : un bloc écrit en C++ peut s'en servir (`flrt::derivative(y, h)`, `flrt::linear_fit(x, y, pente, origine, r2)`…).

## Signal

La famille **Signal** (0.27) traite des signaux : des tableaux de flottants échantillonnés à une fréquence fe, en hertz, et leurs spectres, des tableaux de complexes. Un tableau d'entiers y est converti, et un signal réel entre tel quel dans la transformée de Fourier. Ses vingt blocs suivent numpy et scipy, auxquels ils sont comparés.

| Groupe | Blocs |
| --- | --- |
| Signaux de test | Sinusoïde, Signal carré, Signal triangulaire, Dents de scie, Bruit blanc gaussien, Bruit blanc uniforme |
| Fourier et spectre | Transformée de Fourier, Transformée de Fourier inverse, Fenêtrer, Spectre d'amplitude, Fréquence dominante |
| Filtres | Filtre passe-bas, Filtre passe-haut, Filtre passe-bande, Filtre coupe-bande, Moyenne glissante, Filtre médian, Retirer la tendance |
| Convolution et corrélation | Convolution, Corrélation croisée |

- **Signaux de test** : n échantillons pris à la fréquence fe, l'échantillon k à l'instant k / fe. La fréquence est en hertz, la phase en degrés. Le signal triangulaire et les dents de scie partent de 0 en montant, comme la sinusoïde ; le signal carré vaut +A pendant la première part de chaque période, son rapport cyclique, −A ensuite. Le bruit gaussien a une moyenne nulle et l'écart type donné, le bruit uniforme reste entre −A et A. Une graine non nulle redonne la même suite à chaque exécution, sous tous les compilateurs ; 0 en tire une nouvelle à chaque appel.
- **La transformée de Fourier** suit `numpy.fft.fft` : la raie k est à la fréquence k · fe / N, et celles qui suivent N / 2 sont les fréquences négatives. Toutes les tailles sont rapides : une puissance de 2 par l'algorithme de Cooley-Tukey, une autre par celui de Bluestein. L'inverse divise par N ; « Partie réelle » en tire un signal réel.
- **Le spectre d'amplitude** d'un signal réel n'a qu'un côté : N / 2 + 1 raies, de 0 à fe / 2, espacées de fe / N. Une sinusoïde d'amplitude A qui tombe sur une raie y donne A ; entre deux raies, son énergie fuit sur les voisines et le pic baisse, jusqu'à 36 %. **Fenêtrer** d'abord réduit cette fuite : Hann pour l'usage courant, Blackman pour voir une raie faible près d'une forte, Flat top pour mesurer une amplitude, à 0,2 % près. Le gain est corrigé par défaut : divisé par la moyenne de la fenêtre, le signal garde l'amplitude de ses sinusoïdes. L'entrée « fenêtre » propose les cinq fenêtres à la constante qu'on y crée, comme le sélecteur d'une condition propose ses cas.
- **La fréquence dominante** mesure la sinusoïde la plus forte : la moyenne retirée et le signal fenêtré par Hann, la raie la plus haute et la plus haute de ses voisines donnent la position du pic entre elles. Fréquence et amplitude sont justes au millième de raie près, même entre deux raies, sur un signal qu'il ne faut pas fenêtrer avant.
- **Les filtres de Butterworth** suivent `scipy.signal.butter`, en cellules du second ordre : un gain plat dans la bande passante, −3 dB à la coupure, puis 20 dB par décade et par ordre. L'ordre va de 1 à 10 ; il double pour un passe-bande ou un coupe-bande, comme dans scipy. Causal, le filtre agit comme une chaîne d'acquisition et retarde le signal. **Sans déphasage**, il passe dans un sens puis dans l'autre, comme `scipy.signal.sosfiltfilt`, le signal prolongé à chaque bout : aucun retard, mais un gain élevé au carré, −6 dB à la coupure. Un coupe-bande de 49 à 51 Hz retire le 50 Hz du secteur.
- **Moyenne glissante, filtre médian, tendance** : la moyenne glissante, causale, porte sur les dernières valeurs ; le filtre médian, sur des valeurs centrées, efface un pic isolé sans adoucir un front. Aux deux bouts, leurs fenêtres sont tronquées. « Retirer la tendance » soustrait la droite des moindres carrés, comme `scipy.signal.detrend`.
- **Convolution et corrélation** : la convolution complète a n + m − 1 valeurs, comme `numpy.convolve`. La corrélation croisée suit `numpy.correlate` en mode « full » : la valeur d'indice m − 1 est celle du décalage 0, et le décalage rendu, celui du plus haut pic, est le retard de x sur y, en échantillons. Au-delà de quelques centaines de milliers d'opérations, les deux passent par la transformée de Fourier.
- **Erreurs** : une fréquence d'échantillonnage qui n'est pas positive, une coupure hors de 0 à fe / 2, un ordre hors de 1 à 10, un rapport cyclique hors de 0 à 100 %, un nom de fenêtre inconnu, une largeur nulle ou, pour le filtre médian, paire, lèvent une erreur de code −4. Le message dit le bloc et la valeur : « filtre passe-bas : la fréquence de coupure doit être strictement entre 0 et fe / 2 = 500 Hz (600 reçue) ».
- Les fonctions sont dans `fl_signal.h`, copié dans `build/gen` avec le reste du runtime : un bloc écrit en C++ peut s'en servir (`flrt::lowpass(x, fe, fc, ordre, false)`, `flrt::fourier(x)`…).

## Chaînes

Une chaîne est du texte en UTF-8. **Positions et longueurs se comptent en caractères** : « é » est un caractère, bien qu'il occupe deux octets, et la première position est 0. « Taille en octets » donne, elle, la place du texte en mémoire ou dans un fichier.

| Groupe | Blocs |
| --- | --- |
| Assembler et découper | Concaténer, **Joindre**, **Découper**, **Sous-chaîne**, **Répéter**, **Fin de ligne**, **Tabulation** |
| Mesurer et rechercher | Longueur de chaîne, **Taille en octets**, **Rechercher**, **Contient ?**, **Commence par ?**, **Finit par ?**, **Rechercher depuis la fin**, **Compter**, **Égales sans la casse ?** |
| Modifier | **Remplacer**, **Supprimer les espaces**, **au début**, **à la fin**, **Majuscules**, **Minuscules**, **Compléter**, **Insérer**, **Retirer**, **Inverser la chaîne** |
| Convertir | Nombre en chaîne, Chaîne en nombre, **Est un nombre ?**, **Entier en chaîne**, **Chaîne en entier**, **Code d'un caractère**, **Caractère d'un code**, **Formater un nombre**, Valeur en chaîne (0.39) |
| Formats | **Formater**, **Lire selon un format** ; et dans la famille Console, **Afficher selon un format** (voir plus bas) |

- « Joindre » met bout à bout les éléments d'un tableau, séparés par « ; » si rien d'autre n'est câblé ; un tableau de nombres ou de booléens s'écrit comme par « Afficher » : `[1.5, 2]` donne `1.5;2`. « Découper » fait l'inverse : deux séparateurs de suite encadrent un morceau vide, comme dans un fichier CSV ; avec un séparateur vide, la chaîne se coupe aux espaces, tabulations et fins de ligne, sans morceau vide.
- « Sous-chaîne » prend une longueur à partir d'une position, jusqu'au bout si la longueur est négative. Avec plusieurs exemplaires, elle découpe des champs de largeur fixe : un début non câblé reprend où la sous-chaîne précédente s'arrête (câblez alors les longueurs). « Rechercher » rend la position de la première occurrence à partir d'un départ, −1 si la chaîne ne la contient pas. « Remplacer » remplace toutes les occurrences, et rend leur nombre.
- « Formater un nombre » arrondit au nombre de décimales demandé, de 0 à 17 ; « virgule décimale » écrit `3,14`, ce qu'attend Excel en français.
- « Valeur en chaîne » (0.39) rend le texte de n'importe quelle valeur, tel qu'« Afficher » l'écrirait : un nombre de l'un des dix types, en entier ; une énumération, par son nom ; un tableau, un cluster, entre leurs crochets et leurs accolades. « Nombre en chaîne » et « Entier en chaîne » restent en `DBL` et en `I32`.
- « Entier en chaîne » écrit dans une base de 2 à 36 (16 si rien n'est câblé), en au moins autant de chiffres que demandé, précédé de `0x`, `0b` ou `0o` si on le veut. Hors de la base 10, c'est le motif de 32 bits qui s'écrit : −1 donne `FFFFFFFF` en base 16. « Chaîne en entier » lit le décimal, ou `0x…` et `0b…` en base 0 ; elle rend aussi si la lecture est valide (sinon, l'entier vaut 0).
- Majuscules et minuscules suivent les alphabets latin (accents, œ, ÿ…), grec et cyrillique, caractère pour caractère.
- « Fin de ligne » et « Tabulation » fournissent les deux caractères qu'une constante chaîne ne permet pas de saisir.
- « Compléter » allonge une chaîne jusqu'à une largeur, en caractères, par un caractère de remplissage : à droite, ou à gauche pour aligner à droite. « 42 », 6, « 0 », à gauche, donne `000042`. « Répéter » écrit une chaîne n fois : « - » et 40, un trait. « Insérer » glisse un motif avant une position ; « Retirer » enlève des caractères à partir d'une position, jusqu'au bout pour une longueur négative. « Compter » rend le nombre d'occurrences d'un motif, comme « Remplacer » les trouve ; « Rechercher depuis la fin », la position de la dernière. « Est un nombre ? » dit si une saisie se lit comme « Chaîne en nombre » la lirait (0.24).
- Aucun de ces blocs ne lève d'erreur : une position hors de la chaîne donne une sous-chaîne vide, −1, ou rien.

### Formats, à la manière de printf et de scanf

Trois nœuds ont un **format**, une propriété qui mêle du texte et des conversions (0.24). Chaque conversion y devient une broche de son type, dans l'ordre : une entrée pour **Formater** (la chaîne mise en forme, comme `sprintf`) et pour **Afficher selon un format** (la même, écrite sur la sortie standard, comme `printf`), une sortie pour **Lire selon un format** (des valeurs lues dans une chaîne, comme `sscanf`). Le format se lit sur le bloc, dans une bande sous le titre : un double-clic l'y modifie, ou ses propriétés, qui listent les conversions et disent ce qui ne va pas. Les broches suivent le format ; une broche qui disparaît emporte son fil, et l'éditeur le dit.

| Écrire | Ce que fait la conversion |
| --- | --- |
| `%d`, `%5d`, `%05d`, `%-5d`, `%+d` | un entier ; sur 5 caractères au moins ; complété de zéros ; calé à gauche ; avec son signe |
| `%u`, `%x`, `%X`, `%#x`, `%o` | un entier sans signe, en hexadécimal, avec `0x` devant, en octal |
| `%f`, `%.2f`, `%8.3f`, `%e`, `%g` | un flottant ; avec 2 décimales ; sur 8 caractères dont 3 décimales ; en notation scientifique ; la plus courte des deux |
| `%s`, `%-10s`, `%.3s` | une chaîne ; calée à gauche sur 10 ; ses 3 premiers octets |
| `%c` | un caractère, d'après son code (233 donne é) |
| `%%`, `\n`, `\t`, `\\`, `\"` | le signe %, un retour à la ligne, une tabulation, une barre, un guillemet |

| Lire | Ce que lit la conversion |
| --- | --- |
| `%d`, `%i`, `%x`, `%o`, `%u` | un entier ; `%i` reconnaît aussi `0x…` et `0…` ; en hexadécimal ; en octal |
| `%f` (`%e`, `%g`, `%lf`) | un flottant, écrit avec un point |
| `%s`, `%5s` | un mot, jusqu'à la prochaine espace ; de 5 caractères au plus |
| `%c`, `%3c` | un caractère ; trois |
| `%[a-z0-9_]`, `%[^,]` | les caractères du jeu ; tous sauf la virgule |
| `%*d` | une valeur lue sans être rangée, et sans sortie |
| une espace, un autre caractère | toutes les espaces du texte, ou aucune ; ce même caractère |

« Lire selon un format » a aussi deux sorties : **lus**, le nombre de valeurs lues, et **reste**, ce qui suit dans le texte. La lecture s'arrête à la première conversion qui échoue, ou au premier caractère du format qui manque : `T=%f;P=%d` sur `T=21.5;H=40` lit 21.5, puis s'arrête sur le `H` ; lus vaut 1, reste `H=40`, et la seconde valeur reste à 0.

Les modificateurs de longueur du C (`%ld`, `%lf`, `%hhd`…) sont admis et sans effet : un entier est un `int32_t`, un flottant un `double`. Ce que le C laisse indéfini est refusé : `%n`, `%p`, une largeur ou une précision `*` (écrivez-la dans le format), `#` sur `%d`, `0` sur `%s`, une précision sur `%c`. En C++, `flrt::format("Tension : %.2f V", u)` appelle `snprintf` avec les valeurs de leur type (`%c` passe par `flrt::char_of`, `%x` reçoit un `uint32_t`) ; `flrt::scan(texte, "%d;%f", reste, n, x)` remplit les variables du programme, une chaîne pour `%s`, `%c` et `%[…]`, sans dépassement possible.

**Changement de comportement.** « Longueur de chaîne » comptait des octets jusqu'à la 0.10 ; elle compte maintenant des caractères. Un programme qui s'en servait pour mesurer la place d'un texte passe à « Taille en octets ».

## Bits, hexadécimal et binaire

La famille **Bits** travaille sur un entier vu comme son motif, en complément à deux : le bit 0 est celui de poids faible, le dernier celui du signe d'un entier signé. Depuis la 0.39, cet entier est de n'importe lequel des huit types : le bloc travaille dans sa largeur, 8 bits pour un `U8`, 64 pour un `I64`, et rend un entier du même type. Deux entiers de types différents sur un même bloc suivent la règle des calculs (voir « Nombres »). Un flottant câblé sur un bloc de bits y devient un `I32`.

| Groupe | Blocs |
| --- | --- |
| Opérations | **Et**, **Ou** et **Ou exclusif bit à bit**, dont le nombre d'entrées se règle ; **Non bit à bit**, **Décaler à gauche**, **Décaler à droite**, **Rotation** |
| Bits et champs | **Tester un bit**, **Changer un bit**, **Inverser un bit**, **Compter les bits à 1**, **Extraire un champ**, **Insérer un champ** |
| Octets | **Octets en entier**, **Entier en octets** : de l'octet 3, de poids fort, à l'octet 0 |

- Un décalage d'autant de rangs que le type a de bits, ou plus, ne laisse rien ; un décalage négatif se fait dans l'autre sens. Ce qui sort d'un octet décalé à gauche est perdu : pour réunir deux octets en un mot, convertissez le premier en `U16` avant de le décaler de 8 rangs. « Décaler à droite » fait entrer des zéros, ou, si « garder le signe », des copies du bit de signe : −8 donne alors −4.
- Un champ se désigne par la position de son bit de poids faible et par sa largeur : le champ de 4 bits en position 4 de `0xA5` vaut `0xA`.
- « Tester un bit », « Changer un bit », « Inverser un bit », « Extraire un champ » et « Insérer un champ » se répètent par exemplaires : un registre se décode en un seul bloc, une position non câblée suivant la précédente (voir « Blocs à exemplaires »).
- Une position hors de la largeur du type (de 0 à 31 pour un `I32`, de 0 à 7 pour un `U8`) ne change rien, et un bit qui n'existe pas n'est pas à 1.
- « Octets en entier » et « Entier en octets » restent sur 32 bits, pour un `I32`.

**Afficher un entier en hexadécimal ou en binaire.** Dans ses propriétés, une constante entière, une variable entière d'un VI ou une variable globale entière a un choix **Affichage** : décimal, hexadécimal, binaire. La constante se montre alors `0x0FFF` ou `0b0101_1010` sur le diagramme ; la variable, sa valeur initiale ; une sortie du VI principal s'affiche ainsi à la fin du programme (`masque = 0x0FFF`), et le C++ généré écrit la valeur de même (`0x0FFF`, `0b0101'1010`). Un entier négatif se montre par son motif, dans la largeur de son type : `0xFFFFFFF0` pour −16 en `I32`, `0xF0` en `I8`. La valeur enregistrée reste un nombre ; « Afficher » écrit toujours en décimal, « Entier en chaîne » dans la base voulue.

**Saisir un entier en hexadécimal ou en binaire**, quel que soit l'affichage : `0x1F`, `0b0101_1010` (le `_` sépare des groupes, entre deux chiffres), `-0x10`. C'est vrai dans l'éditeur, pour une option du programme (`--masque=0xFF`) et pour « Demander un entier ». Écrit sans signe, `0xFFFFFFFF` est le motif de −1 pour un `I32`, comme `0xFF` pour un `I8` ; un nombre qui ne tient pas dans le type est refusé.

## Fichiers et chemins

La famille **Fichiers** range ses blocs en six groupes.

| Groupe | Blocs |
| --- | --- |
| Chemins | **Dossier du projet**, **Dossier de l'exécutable**, **Dossier courant**, **Dossier temporaire**, **Dossier personnel**, **Chemin absolu**, **Construire un chemin**, **Découper un chemin**, **Changer l'extension** |
| Lire et écrire | **Lire un fichier texte**, **Lire les lignes**, **Écrire un fichier texte**, **Écrire les lignes**, **Ajouter au fichier** |
| Dossiers et fichiers | **Existe ?**, **Taille d'un fichier**, **Lister un dossier**, **Créer un dossier**, **Copier un fichier**, **Renommer ou déplacer**, **Supprimer un fichier** |
| Fichiers INI (0.31) | **Lire une clé INI**, **Écrire une clé INI**, **Lister les sections INI**, **Lister les clés INI**, **Supprimer une clé INI**, **Supprimer une section INI** |
| Fichiers JSON (0.32) | **Lire une valeur JSON**, **Écrire une valeur JSON**, **Clés JSON**, **Examiner une valeur JSON**, **Supprimer une valeur JSON** |
| Texte JSON (0.32) | **Lire dans un texte JSON**, **Écrire dans un texte JSON**, **Clés d'un texte JSON**, **Examiner un texte JSON**, **Retirer d'un texte JSON**, **Mettre en forme un JSON** |

- **Chemins.** Un chemin est une chaîne, accents compris. « Dossier du projet » est celui du projet quand l'exécutable est à sa place, dans `build/bin` : c'est là que ranger les fichiers qui vont avec le projet. « Construire un chemin » réunit ses morceaux par le séparateur du système (`\` sous Windows) ; un morceau vide est sauté, un chemin absolu repart de lui-même. Un chemin relatif part du dossier courant.
- **Lire.** Un fichier se lit en entier. Il est lu en UTF-8, ou en UTF-16 s'il commence par l'indiquer, comme ceux qu'écrit PowerShell ; un fichier qui n'est pas de l'UTF-8 valide est lu comme du Windows-1252, l'encodage des « CSV (séparateur : point-virgule) » d'Excel et de l'ancien Bloc-notes. « Lire les lignes » rend un tableau, sans les fins de ligne (`\n` ou `\r\n`).
- **Écrire.** « Écrire un fichier texte » crée le fichier ou remplace son contenu, avec le texte tel quel ; « Écrire les lignes » y met une ligne par élément d'un tableau, de chaînes ou de nombres ; « Ajouter au fichier » écrit à la fin, créant le fichier s'il le faut, et passe à la ligne si « à la ligne », vrai si rien n'y est câblé : c'est le bloc d'un journal. Les fins de ligne écrites sont des `\n`, que lisent le Bloc-notes, Excel et LabVIEW. « BOM » fait précéder le texte de l'indicateur qu'Excel attend pour lire les accents d'un `.csv` en UTF-8.
- **Ordre.** Les blocs qui écrivent, ainsi que « Créer un dossier », rendent le chemin reçu : un fil tiré de là vers le bloc suivant fixe l'ordre des opérations. « Copier un fichier » rend le chemin de la copie, « Renommer ou déplacer » le nouveau chemin.
- **Dossiers.** « Lister un dossier » rend les noms des fichiers et des sous-dossiers qui suivent le motif, triés : `*` pour une suite de caractères, `?` pour un caractère, plusieurs motifs séparés par des points-virgules (`*.csv;*.txt`), majuscules et minuscules confondues. « Créer un dossier » crée aussi ceux qui le contiennent, et ne fait rien s'il existe. « Copier un fichier » et « Renommer ou déplacer » acceptent pour destination un dossier existant, où l'élément garde son nom ; une copie ne remplace un fichier existant que si « remplacer », un déplacement jamais. « Supprimer un fichier » supprime un fichier ou un dossier vide, et rend faux s'il n'y avait rien à supprimer.
- **Erreurs.** Une opération qui échoue lève une erreur de code −3, dont le message dit quoi, où et pourquoi : « impossible de lire le fichier « C:\essais\mesures.csv » : introuvable ». Une gestion d'erreur l'attrape comme une autre.

### Fichiers INI

Un fichier INI range des réglages en sections, comme ceux de Windows, de LabVIEW ou de TestStand :

```ini
; Réglages du banc 3
[Mesure]
gain = 2,5
voies = 8
adresse = 0x1F

[Capteur]
nom = "  PT100 "
actif = oui
```

Chaque bloc reçoit le chemin du fichier, comme les autres blocs de la famille : il le lit, et l'écrit s'il le change. Rien ne reste ouvert entre deux blocs, si bien qu'un autre programme peut modifier le fichier entre-temps (les « Configuration File VIs » de LabVIEW passent, eux, par une référence qu'on ouvre et qu'on ferme).

- **Lire une clé INI** rend la valeur de la clé dans la section, du type de la valeur **par défaut** que vous câblez : une chaîne, un flottant, un entier ou un booléen. Une constante entière en fait un entier, une constante numérique un flottant. Si la clé n'y est pas, il rend la valeur par défaut, et « trouvée ? » faux : c'est ainsi qu'un réglage absent prend sa valeur d'usine. Une valeur qui n'est pas du type attendu (« douze » pour un entier) lève une erreur de code −4, qui cite la clé, la section, le fichier et la valeur ; un fichier qui n'existe pas lève −3.
- **Ce qui se lit.** Une section et une clé se reconnaissent sans distinguer majuscules et minuscules, et sans leurs blancs. Une valeur se lit sans les blancs ni la paire de guillemets, doubles ou simples, qui l'entourent, comme le fait Windows : `"  PT100 "` garde les deux blancs de devant et celui de derrière. Un flottant s'écrit `2.5`, `-1e-3`, ou `2,5` avec une virgule s'il n'a pas de point ; un entier en décimal, en hexadécimal (`0x1F`) ou en binaire (`0b101`), comme « Chaîne en entier » ; un booléen `true` ou `false`, `vrai` ou `faux`, `oui` ou `non`, `yes` ou `no`, `on` ou `off`, `1` ou `0`, en majuscules ou en minuscules. Un commentaire commence par `;` ou `#` en début de ligne ; une ligne sans `=` est ignorée. La section vide (« ») désigne les clés écrites avant la première section. Quand une section revient plus loin dans le fichier, ses parties n'en font qu'une, et la première ligne d'une clé est la sienne.
- **Écrire une clé INI** donne à la clé la valeur câblée. Seule sa ligne change : le nom de la clé et l'espacement autour du « = » restent ceux du fichier. Une clé nouvelle se place après la dernière de sa section ; une section nouvelle, à la fin du fichier ; le fichier est créé s'il n'existe pas. Les commentaires, l'ordre des lignes, les fins de ligne (`\r\n` ou `\n`) et l'encodage restent tels quels : UTF-8 avec ou sans BOM, UTF-16, ou Windows-1252, celui des fichiers qu'écrivent LabVIEW et les anciens programmes Windows (un caractère que Windows-1252 n'a pas y devient « ? »). Un fichier nouveau est en UTF-8, avec les fins de ligne du système. Un flottant s'écrit avec un point et autant de chiffres qu'il en faut pour se relire à l'identique (`0.1`, `2.5`) ; un booléen, `true` ou `false` ; une chaîne telle quelle, entre guillemets si elle commence ou finit par un blanc ou par une paire de guillemets, pour se relire de même. Une chaîne de plusieurs lignes, une clé vide ou qui contient « = », une section qui contient « ] » lèvent −4. Le bloc rend le chemin, pour enchaîner : un fil tiré de là fixe l'ordre de ce qui suit.
- **Lister les sections INI** rend les noms des sections, dans l'ordre du fichier, chacun une fois, tels qu'ils y sont écrits ; la section vide vient en tête quand des clés précèdent la première section. **Lister les clés INI** rend les clés d'une section et leurs valeurs en texte, deux tableaux de même taille, vides si la section n'y est pas : de quoi parcourir tous les réglages dans une boucle.
- **Supprimer une clé INI** retire la ligne de la clé ; **Supprimer une section INI** retire l'en-tête de la section, les commentaires écrits juste au-dessus, et ses lignes jusqu'à la section suivante, dont les commentaires restent. Tous deux rendent faux s'il n'y avait rien à supprimer, fichier absent compris.

Le projet d'exemple `DemoReglages` lit les réglages d'un banc dans `reglages.ini`, à côté du projet, chacun avec sa valeur par défaut, et tient dans le même fichier le compte de ses lancements.

### Fichiers JSON

Un fichier JSON range des valeurs dans des objets, dont les membres ont un nom, et dans des tableaux, les uns dans les autres :

```json
{
    "banc": {
        "nom": "Banc 3",
        "voies": [1, 2, 4, 8],
        "gain": 2.50,
        "étalonnage": [[0, 0.012], [10, 10.031]]
    },
    "historique": {
        "lancements": 12
    }
}
```

Les blocs du groupe « Fichiers JSON » reçoivent le chemin du fichier, comme ceux des fichiers INI : chacun le lit, et l'écrit s'il le change. Ceux du groupe « Texte JSON » font de même sur un texte.

- **Un emplacement** désigne une valeur du document : des noms séparés par des points et des indices entre crochets, comptés depuis 0. `banc.voies[2]` vaut 4, `banc.étalonnage[1][0]` vaut 10. La forme normalisée JSON Pointer s'écrit aussi : `/banc/voies/2`, où `~1` tient lieu de « / » et `~0` de « ~ ». Un nom qui contient un point ou un crochet s'écrit entre crochets et guillemets : `mesures["U.1"]`. L'emplacement vide désigne le document entier.
- **Lire une valeur JSON** rend la valeur à l'emplacement, du type de la valeur **par défaut** que vous câblez : une chaîne, un flottant, un entier, un booléen, ou un tableau d'une ou deux dimensions de l'un d'eux. `banc.voies` se lit avec un tableau d'entiers par défaut, `banc.étalonnage` avec un tableau de flottants à deux dimensions. Si l'emplacement n'existe pas, ou vaut `null`, le bloc rend la valeur par défaut, et « trouvée ? » faux. Un entier est un nombre sans partie décimale, sur 32 bits : `2.0` en est un, `2.5` non. Une chaîne lit aussi le texte JSON de ce qui n'est pas une chaîne, tel qu'il est écrit : un objet entier, à passer plus loin, ou `2.50`. Une valeur d'un autre type lève une erreur de code −4, qui cite l'emplacement, le fichier et le début de la valeur ; un texte qui n'est pas du JSON lève −4 avec sa ligne et sa colonne ; un fichier qui n'existe pas, −3.
- **Écrire une valeur JSON** donne à l'emplacement la valeur câblée. Seul le texte de la valeur change : l'indentation, l'ordre des membres, l'écriture des autres nombres, les fins de ligne et l'encodage du fichier restent tels quels. Ce qui manque sur le chemin est créé : un objet par nom, un tableau par `[0]`. Un membre nouveau se place à la fin de son objet ; un élément s'ajoute à la fin de son tableau, par l'indice qui suit le dernier (`banc.voies[4]` quand il y en a quatre). L'un et l'autre s'écrivent comme leurs voisins, sur la même ligne ou sur la leur, avec le même retrait. Un fichier qui n'existe pas est créé, indenté de deux espaces, avec les fins de ligne du système. Un flottant s'écrit avec autant de chiffres qu'il en faut pour se relire à l'identique, un tableau sur une ligne. Un flottant infini ou NaN, que JSON n'a pas, lève −4, comme un emplacement qui ne peut pas être créé : un nom sous un nombre, ou un indice au-delà de la fin d'un tableau. Le bloc rend le chemin, pour enchaîner.
- **Clés JSON** rend les noms des membres d'un objet, dans l'ordre du fichier, chacun une fois. **Examiner une valeur JSON** dit ce qu'est la valeur (objet, tableau, chaîne, nombre, booléen ou null, ou une chaîne vide si elle n'y est pas) et donne sa taille, le nombre de membres ou d'éléments : de quoi parcourir un tableau d'objets dans une boucle For, l'emplacement de chaque tour écrit par « Formater » (`mesures[%d].tension`). **Supprimer une valeur JSON** retire un membre ou un élément, avec sa virgule, et rend faux s'il n'y avait rien à retirer, fichier absent compris.
- **Texte JSON.** Les mêmes opérations se font sur un texte, celui d'une réponse reçue (d'un instrument, d'un serveur web à partir de la 0.36) ou d'un message à envoyer. « Lire dans un texte JSON » rend la valeur par défaut d'un texte vide. « Écrire dans un texte JSON » rend le texte changé ; un texte vide devient un document neuf : on compose ainsi un message, valeur par valeur. Viennent aussi « Clés d'un texte JSON », « Examiner un texte JSON » et « Retirer d'un texte JSON ». « Mettre en forme un JSON » récrit un texte avec une valeur par ligne et l'indentation voulue, ou sur une seule ligne pour une indentation de 0.
- **Ce qui se lit.** Le JSON de la norme (RFC 8259) : ni commentaire, ni virgule finale, ni guillemets simples. Les échappements des chaînes sont lus, `\n`, `\u00e9` et les paires de l'UTF-16 comprises. Un objet qui nomme deux fois un membre garde le dernier, comme JavaScript et Python ; « Supprimer » les retire tous. Les encodages sont ceux des autres fichiers : UTF-8 avec ou sans BOM, UTF-16, Windows-1252, et un fichier se récrit dans le sien.
- Les fonctions sont dans `fl_json.h`, copié dans `build/gen` avec le reste du runtime : un bloc écrit en C++ qui l'inclut (`"includes": ["\"fl_json.h\""]`) peut s'en servir, `flrt::json_read<double>($t, $at, 0.0, $found, $ICI)` comme le fait « Lire dans un texte JSON ».

Le projet d'exemple `DemoJson` lit les réglages d'un banc dans `banc.json`, à côté du projet, chacun avec sa valeur par défaut, et tient dans le même fichier le compte de ses lancements, sans rien changer d'autre au fichier, ni son retrait de quatre espaces, ni le `2.50` du gain. Il écrit des mesures dans `resultats.json`, qu'il crée, et lit une réponse reçue en texte JSON.

## Date et heure

Dans la famille **Temps**, le groupe **Date et heure** compte quatre blocs. Un instant y est un **horodatage** : un flottant, en secondes depuis le 1er janvier 1970 à 0 h UTC, millisecondes comprises. Deux horodatages se soustraient pour donner une durée.

| Bloc | Ce qu'il fait |
| --- | --- |
| **Horodatage** | L'instant présent. |
| **Date et heure en texte** | L'instant écrit à l'heure locale, selon un format : `%Y-%m-%d %H:%M:%S` si rien n'est câblé. |
| **Décomposer une date** | Année, mois, jour, heure, minute, seconde avec ses millisecondes, et jour de la semaine (1 lundi … 7 dimanche), à l'heure locale. |
| **Composer une date** | L'horodatage d'une date et d'une heure locales. Une valeur hors de sa plage déborde sur la suivante : le mois 13 est le janvier suivant, la minute 90 une heure et demie. |

Les codes du format :

| Code | Donne | Code | Donne |
| --- | --- | --- | --- |
| `%Y` | année, `2026` | `%y` | année sur deux chiffres, `26` |
| `%m` | mois, `01` à `12` | `%d` | jour, `01` à `31` |
| `%H` | heure, `00` à `23` | `%M` | minute, `00` à `59` |
| `%S` | seconde, `00` à `59` | `%L` | milliseconde, `000` à `999` |
| `%A` | nom du jour, `jeudi` | `%B` | nom du mois, `décembre` |
| `%j` | jour de l'année, `001` à `366` | `%u` | jour de la semaine, `1` (lundi) à `7` |
| `%F` | `%Y-%m-%d` | `%T` | `%H:%M:%S` |
| `%%` | `%` | | |

Un autre code est recopié tel quel. Une date que le système ne sait pas convertir (avant 1970 sous Windows, au-delà de l'an 3000…) lève une erreur de code −4.

Le projet d'exemple **`DemoJournal`** réunit ces familles. Chaque mesure ajoute une ligne horodatée à `mesures/journal.csv`, dans le dossier du projet ; la ligne est faite par un sous-VI, avec la tension à virgule décimale et le registre d'état en hexadécimal. Le programme relit ensuite le journal, et retrouve la dernière tension en découpant la dernière ligne :

```
horodatage;voie;tension (V);état
2026-12-10 16:02:56.917;1;3,25;0x81
2026-12-10 16:02:57.017;2;3,27;0x82
…
journal = …/DemoJournal/mesures/journal.csv
lignes lues = 6
dernière tension (V) = 3.33
```

## Faire un sous-VI d'une sélection

Un diagramme qui grossit se découpe : on en prend un morceau et on en fait un VI.

1. Sélectionnez les blocs : tirez un cadre sur le fond, clic gauche enfoncé (il prend ce qu'il touche), ou cliquez-les un à un avec Maj. Une structure se sélectionne par son bord, avec tout son contenu.
2. Clic droit sur la sélection, « **Créer un sous-VI à partir de la sélection…** », et donnez son nom.

Les blocs partent dans le nouveau VI, et un appel à ce VI prend leur place. Un double-clic sur l'appel l'ouvre.

| Ce qui reliait la sélection au reste | Ce que cela devient |
| --- | --- |
| Un fil qui y entrait | Une entrée du sous-VI : une seule par source, même si elle alimentait plusieurs blocs |
| Un fil qui en sortait | Une sortie : une seule par source, même lue par plusieurs blocs |
| Une borne de la structure qui contient la sélection (`i`, un tunnel, un registre) | Elle reste dehors : c'est l'autre bout du fil |
| Une variable du VI que la sélection lit | Une entrée, alimentée par une lecture posée devant l'appel |
| Une variable du VI qu'elle écrit à coup sûr, sans la lire | Une sortie, reçue par une écriture posée derrière l'appel |
| Une variable qu'elle lit et écrit | Les deux : une entrée, et une sortie nommée « … (sortie) » |
| Une variable locale que seule la sélection emploie | Elle part avec elle (sauf dans une boucle, où sa valeur doit survivre d'un tour à l'autre) |
| Une variable globale | Rien : elle est au projet, le sous-VI y accède comme avant |

Le programme doit faire la même chose avant et après. Trois choses tiennent à la place des blocs sur la feuille, et la sélection peut les déranger ; l'éditeur s'en occupe :

- **Un bloc resté dehors entre deux blocs de la sélection** (il reçoit une valeur de l'un et en rend une à l'autre) : réduite à un appel, la sélection ferait une boucle de câblage. Elle est refusée, et le message nomme le bloc : ajoutez-le à la sélection, ou retirez-en ce qu'il alimente.
- **L'ordre d'exécution.** L'appel se pose à la place du bloc de la sélection qui s'exécutait le premier, ce qui garde l'ordre de tout le reste dans la plupart des cas. Sinon, l'éditeur compare l'ordre d'avant et celui d'après pour les blocs dont l'ordre compte (deux affichages, une écriture et une lecture de la même variable…) : s'il a changé, un message orange dit lesquels, et les repères d'ordre s'affichent. Le message passe au bout d'un moment ; la console le garde.
- **L'ordre des entrées et des sorties du VI**, qui suit la hauteur de leurs accès : les accès posés autour de l'appel reprennent celle des accès qu'ils remplacent quand il le faut. Si l'ordre change malgré cela, le message le dit.

Un dernier cas est annoncé de la même façon : une sélection qui écrit une variable puis peut lever une erreur, sous une gestion d'erreur. Une sortie de sous-VI n'est rendue qu'à la fin de l'appel : si l'erreur l'interrompt, ce qu'il avait déjà écrit ne ressort pas.

Ctrl+Z défait le remplacement. Le VI créé, lui, reste dans le projet : supprimez-le depuis l'arborescence si vous n'en voulez plus.

## VI génériques

Un VI peut être **générique** (0.55) : dessiné une fois, il sert pour plusieurs types, comme les blocs de base. C'est le VI malléable de LabVIEW, et en C++ un modèle de fonction, `template <typename T>`.

![DemoGenerique exécuté, son VI générique « Verifier » ouvert : ses entrées « valeur », « bas » et « haut », de type T, aux fils gris, passent à « Borner », un autre VI générique ; hors des limites, une condition met en forme « Texte de « valeur » », les trois nombres et le lieu de l'appel, puis l'affiche. À droite, sa fiche : son modèle de fonction C++ et ses deux instances, T = double et T = int32_t ; dans la console, ce qu'il a écrit pour « essais ».](docs/generique.png)

### Une entrée générique

- Dans les propriétés d'une entrée, d'une sortie, ou d'une entrée et sortie, « Type » : **« Nombre générique (T) »**, un nombre réel (un entier ou un flottant, de 8 à 64 bits), ou **« Valeur générique (T) »**, toute valeur (un nombre, un booléen, une chaîne, un complexe, une matrice, une image, un son, un cluster, une énumération, un tableau) ; « Forme » : T, ou un tableau de T. Le VI devient générique dès qu'il en a une.
- Ses bornes génériques partagent **un même type T**. Une sortie au type automatique prend le type que le diagramme y écrit : T (ou un tableau de T) si elle le suit, sinon un même type pour tous les appels ; sinon le C++ ne saurait pas l'écrire, et la vérification le dit.
- Un nombre générique peut avoir une valeur initiale, un nombre, convertie dans le type T de l'appel quand l'entrée n'est pas câblée ; une valeur générique n'en a pas.
- Dans le diagramme du VI, ce qui dépend de T reste générique : ses fils sont gris, et la vérification de ce qui dépend de T attend les appels.

### L'appeler

- **T se déduit de ce que l'appel câble sur les entrées génériques**, par la règle des blocs de base : chacune donne T, moins ses dimensions (un tableau câblé sur « tableau de T » donne son élément) ; plusieurs s'accordent sur un type commun (un entier et un flottant donnent le flottant, l'entier étant converti) ; un nombre générique sans rien de câblé est un flottant (DBL). Une valeur générique que rien ne câble ne dit rien de T : l'appel le signale.
- **Le VI est vérifié pour chaque type employé.** Une faute de son diagramme avec ce type (multiplier des chaînes) est signalée sur l'appel, « Le VI générique « Carre » ne s'applique pas ici, avec T = chaîne : … », et dans le VI, avec le type et l'appel en cause.
- La fiche d'un appel dit son type T ; celle du VI, son modèle de fonction et ses **instances** : un type par ligne, avec les appels qui l'emploient.
- Un appel dans le cadre écarté d'une désactivation ne compte pas : son type n'a pas d'instance, et ses fautes ne sont que des avertissements.

### Depuis un nœud de code

- Un nœud de code appelle un VI du projet **par le nom de sa fonction**, générique ou non : `vi_Mesure(tension, mesure);`, ses entrées puis ses sorties. Son en-tête est inclus, et le VI compilé avec le programme. Ctrl+Espace propose les VI du projet, et une bulle rappelle leurs paramètres.
- Un VI générique se nomme avec son type : `vi_Borner<float>(v, 0.0f, 1.0f, borne, hors);` ajoute l'instance `float`, vérifiée comme un appel dessiné. Sans chevrons, le C++ déduit T de ce qu'on lui passe, parmi les types que le projet emploie déjà ; un autre type ne trouve pas sa définition quand le programme se lie.
- Le type s'écrit comme dans le code généré : `double`, `int32_t`, `float`, `bool`, `std::string`, `std::vector<double>`, `flt::Mesure` ; `int`, `long long` et `unsigned` aussi.

### Le lieu de l'appel et le texte de l'argument

Deux nœuds de la famille Variables, groupe « Appel », disent au VI ce qu'une macro du C saurait de son appel :

- **« Lieu de l'appel »** : « VI « Main », bloc s3 (vi_Main.cpp, ligne 64) », puis le VI, le bloc, le fichier et la ligne, chacun sur sa sortie ; l'équivalent de `__FILE__` et `__LINE__`.
- **« Texte de l'argument »**, pour l'entrée choisie dans ses propriétés : ce que l'appel y câble, en mots, « constante 2.5 », « variable « tension » », « sortie « y » du VI « Moitie » », « « Racine carrée » », « élément de constante [7, 8] », « entrée non câblée (valeur initiale 0) » ; l'équivalent de `#x`. Son titre dit l'entrée : « Texte de « tension » ».
- Ils valent pour tout VI, générique ou non. Le VI principal est appelé par `main.cpp` : son lieu est « main.cpp, ligne » suivi du numéro, le texte de ses entrées « ligne de commande (tension) ». Appelé depuis un nœud de code, le VI n'apprend que le fichier et la ligne de l'appel, que donne le compilateur (g++, clang++, MSVC à partir de Visual Studio 2019 16.10) ; son texte est alors « (argument d'un appel écrit en C++) ».
- Ils ne vont ni dans un membre de classe, ni dans un VI de forme variadique (liste du C, modèle variadique) ; « Texte de l'argument » ne lit pas une entrée répétable.

### Un cadre par sorte de type : la structure de spécialisation

Le même diagramme ne convient pas toujours à tous les types : un entier s'écrit en hexadécimal, un flottant avec trois décimales. La **structure de spécialisation** (0.57) a un cadre par sorte de type ; chaque appel garde le premier cadre qui accepte son type T, dans l'ordre des cadres, à défaut le cadre par défaut. C'est la structure de spécialisation de type de LabVIEW.

![DemoSpecialisation exécuté, son VI générique « Formater » ouvert : la structure de spécialisation montre son cadre « flottant », dont la pastille dit qu'un appel le garde, T = DBL ; un « Formater » y écrit la valeur avec trois décimales. À droite, la fiche de la structure : les sortes de type du cadre, « flottant » cochée, et le cadre que garde chaque appel ; dans la console, les cinq lignes écrites.](docs/specialisation.png)

- **Poser la structure** : « Spécialisation », parmi les structures, avec #ifdef et #if ; ou clic droit sur une sélection, « Placer dans », « Une spécialisation ». Elle naît avec un cadre pour les entiers et un cadre par défaut.
- **Ce qu'un cadre accepte** se règle dans ses propriétés : des **sortes de type**, cochées (entier, entier signé, entier non signé, flottant, nombre réel, c'est-à-dire un entier ou un flottant, complexe, booléen, chaîne, énumération, cluster, tableau, dictionnaire, image, son, matrice), des **types précis**, saisis (`f64`, `u8`, `f64[]`, `dict<string,f64>`, un cluster ou une énumération du projet : ce type seulement), et la case « Cadre par défaut ». Un double-clic sur la légende, ou clic droit, « Types de ce cadre… », les saisit d'un coup : « entier, flottant, Mesure, défaut ».
- **L'ordre des cadres compte** : un cadre « u8 » placé avant un cadre « entier » prend les octets, et le second les autres entiers. « Plus tôt » et « Plus tard », dans les propriétés, ou « Essayer ce cadre plus tôt », au clic droit, le changent. Un cadre ajouté prend la première sorte de type qu'aucun autre n'accepte.
- **Le cadre de chaque appel** : la fiche de la structure dit, pour chaque type T que le projet emploie, le cadre qu'il garde ; la pastille de la légende, les types qui gardent le cadre affiché. Un cadre qu'aucun appel ne garde n'est pas compilé : il se montre hachuré, « aucun appel », comme le cadre écarté d'une désactivation.
- **Un cadre n'est vérifié que pour les types qui le gardent**, et pour eux T est connu plus précisément : dans un cadre « entier », les blocs de bits l'acceptent. Une faute y est dite sur l'appel et dans le VI, avec le type et l'appel en cause. Un cadre qu'aucun appel ne garde n'est pas vérifié, comme un modèle C++ qui n'est pas instancié.
- **La différence avec LabVIEW** : LabVIEW garde le premier cadre qui compile, et une faute y fait passer au suivant sans rien dire. Ici le cadre se choisit par ses types : une faute dans le cadre choisi est dite, pas sautée.
- **Ce que la vérification refuse** : un type qu'aucun cadre n'accepte, sans cadre par défaut (une erreur de l'appel) ; un cadre sans type qui n'est pas le cadre par défaut ; deux cadres par défaut ; un type que le projet ne connaît pas ; la structure dans un VI qui n'est pas générique ; un tunnel de sortie que le cadre choisi ne câble pas.

```cpp
// vi_Formater.cpp : une spécialisation par type, qui ne contient que son cadre.
template <>
void vi_Formater<uint16_t>(const std::string& nom, const uint16_t& valeur, std::string& ligne)
{
    // Structure de spécialisation [sp] : cadre « entier »
    std::string tunnel_sp_to{};   // tunnel de sortie
    {   // spécialisation
        // Formater [f1]
        const std::string format_f1 = flrt::format("0x%04X", static_cast<uint32_t>(static_cast<int32_t>(valeur)));

        tunnel_sp_to = format_f1;
    }
    …
}

template <>
void vi_Formater<double>(const std::string& nom, const double& valeur, std::string& ligne)
{
    // Structure de spécialisation [sp] : cadre « flottant »
    …
        const std::string format_f2 = flrt::format("%.3f", valeur);
    …
}
```

Le choix du cadre se fait à la compilation : le programme ne teste pas le type pendant l'exécution. Dès que deux types gardent des cadres différents, le C++ du VI change d'un type à l'autre, d'où une spécialisation par type ; si tous gardent le même cadre, un seul modèle suffit, comme pour un VI générique sans structure.

### Ce que la vérification refuse

Un VI générique n'est ni le VI principal, qu'aucun appel ne lui donne son type, ni un membre de classe, ni une surcharge, ni de forme variadique ; il a au moins une entrée générique. Une variable locale n'est pas générique. T est une valeur : ni une référence (file d'attente, liaison…), ni une session d'instrument, ni un objet.

### Dans le code C++

```cpp
// vi_Borner.h
template <typename T>
void vi_Borner(const T& x, const T& bas, const T& haut, T& x_borne, bool& hors_limites);

// Ses instances, définies dans vi_Borner.cpp : une par type que le programme emploie.
extern template void vi_Borner<double>(const double&, const double&, const double&, double&, bool&);
extern template void vi_Borner<int32_t>(const int32_t&, const int32_t&, const int32_t&, int32_t&, bool&);
extern template void vi_Borner<float>(const float&, const float&, const float&, float&, bool&);

// vi_Borner.cpp
template <typename T>
void vi_Borner(const T& x, const T& bas, const T& haut, T& x_borne, bool& hors_limites)
{
    // Limiter [b1]
    const T clamp_b1 = flrt::clamped<T>(x, bas, haut);
    …
}

template void vi_Borner<double>(const double&, const double&, const double&, double&, bool&);
template void vi_Borner<int32_t>(const int32_t&, const int32_t&, const int32_t&, int32_t&, bool&);
template void vi_Borner<float>(const float&, const float&, const float&, float&, bool&);

// vi_Main.cpp
vi_Borner<int32_t>(essais, 0, 10, Borner_s2_x_borne, Borner_s2_hors_limites);
vi_Verifier<double>(tension, 4.75, 5.25, Verifier_s3_conforme, flrt::Appel{"Main", "s3", __FILE__, __LINE__}, "variable « tension »");
```

- Une entrée générique passe par référence constante, ou par copie si le VI y écrit ; une sortie, une entrée et sortie, par référence.
- Chaque appel nomme son type, `vi_Borner<int32_t>(…)` ; dans un modèle commun, un VI générique qui en appelle un autre avec son propre type écrit `vi_Borner<T>(…)`.
- **Un seul corps, ou une spécialisation par type.** Filaire écrit le corps de chaque instance, T écrit « T » là où l'instance a son type. Le même texte pour toutes : un seul modèle, suivi d'une instanciation par type. Sinon, quand une conversion ou un littéral change d'un type à l'autre (`x / 2.0` pour un flottant, `static_cast<double>(x) / 2.0` pour un entier), une spécialisation par type, `template <> void vi_Moitie<int32_t>(…)`, chacune avec son corps. Dans les deux cas, chaque instance est le code que la vérification a vu.
- Les arguments cachés viennent après les autres : `const flrt::Appel& fl_appel = flrt::ici()` et `const char* fl_texte_valeur = nullptr`. Leur valeur par défaut est celle d'un appel depuis un nœud de code ; `flrt::ici()` prend le fichier et la ligne de cet appel.

## Nœud de code C++

Quand un calcul s'écrit plus vite qu'il ne se câble, ou qu'il vous faut une fonction de la bibliothèque standard, écrivez-le : le **nœud de code C++**, rangé avec les structures, est un bloc dont le corps est du texte.

![L'exemple DemoCode : une faute de frappe dans le texte d'un nœud, et l'erreur du compilateur revenue sur sa ligne](docs/code.png)

- **Ses broches sont les variables du code.** Les entrées sont à gauche, les sorties à droite, et leur nom se lit dans la marge : le texte lit `x`, il écrit dans `y`. Une sortie vaut 0, faux, une chaîne ou un tableau vide tant que le texte n'y a rien rangé.
- **Écrire** : un double-clic sur le nœud ouvre son texte, coloré (0.31). La complétion s'ouvre dès la deuxième lettre d'un nom, ou par Ctrl+Espace : les broches, les macros du projet et du VI, les VI du projet (0.55), les mots du C++ et les fonctions de sa bibliothèque ; une bulle rappelle les paramètres de l'appel qu'on écrit ; les fautes (une parenthèse sans sa jumelle, une macro appelée avec trop d'arguments, une macro-fonction nommée sans ses parenthèses) s'écrivent sous le nœud à mesure qu'on tape. Tab indente, Maj+Tab désindente, Ctrl+] et Ctrl+[ aussi ; Entrée garde le retrait de la ligne, et l'augmente après une accolade. Ctrl+Entrée ou un clic ailleurs valide, Échap ferme la liste ou la bulle, puis abandonne. F5, depuis le texte, le valide puis lance le programme. Sur le diagramme, le texte du nœud garde ses couleurs.
- **Ajouter une broche** : clic droit sur le nœud, « Ajouter une entrée… » ou « Ajouter une sortie… » ; ou les boutons de ses propriétés. On choisit son nom et son type (flottant, entier, booléen, chaîne ; valeur simple ou tableau).
- **Changer une broche** : clic droit dessus, « Nom et type de la broche… ». Si son nom change, le texte suit, là où c'est du code : un commentaire ou une chaîne gardent leurs mots. « Monter » et « Descendre » changent son rang sur le bord ; « Retirer cette broche » emporte son fil.
- **Le redimensionner** : par son coin bas droit. Ce qui ne tient pas dans le cadre est annoncé en bas (« + 5 lignes ») ; le texte, lui, est entier.

Le nom d'une broche est un nom de variable C++ : des lettres sans accent, des chiffres ou `_`, sans chiffre en tête, et pas un mot du langage (`for`, `double`…) ni un nom que des en-têtes courants redéfinissent (`min`, `max`, `near`…). L'éditeur le refuse à la saisie, avec la raison.

Ce que le texte peut contenir :

| Dans le texte | Effet |
| --- | --- |
| Tout ce qui s'écrit dans le corps d'une fonction C++17 | Variables, boucles, conditions, lambdas, appels à la bibliothèque standard |
| `return;` | Termine le code du nœud, pas le VI : ce qui suit le nœud s'exécute |
| `#include <cmath>`, `#include "mon_api.h"` | La ligne remonte en tête du fichier généré ; les en-têtes du dossier `blocs` du projet sont trouvés |
| `throw flrt::Error(12, "pas de réponse");` | Lève une erreur, qu'une gestion d'erreur attrape comme celle du bloc « Lever une erreur » |
| `static int appels = 0;` | Une variable qui garde sa valeur d'une exécution du nœud à la suivante |
| `break;` hors d'une boucle du texte | Refusé par le compilateur : le texte ne peut pas interrompre une boucle du diagramme |

Le texte ne voit que ses broches : ni les autres blocs, ni les variables du VI. Pour lire une variable, câblez-la sur une entrée. Il appelle les VI du projet par le nom de leur fonction, `vi_Mesure(x, y);` (0.55, voir « VI génériques »). Les types des broches sont ceux du code généré : `double`, `int32_t`, `bool`, `std::string`, `std::vector<…>` pour un tableau, `flt::Mesure` pour un cluster du projet (0.38), dont le texte lit et écrit les membres ; depuis la 0.39, `float`, `int8_t`… `uint64_t` pour les autres nombres, et `flt::Etat` pour une énumération, dont le texte nomme les valeurs (`flt::Etat::Marche`). Une entrée simple est une copie, que le texte peut modifier ; une chaîne ou un tableau en entrée ne se modifient pas.

L'analyse refuse, avec la ligne, ce qui déferait le code autour du nœud : une accolade, une parenthèse ou un crochet dépareillés, un commentaire `/*` resté ouvert. Tout le reste est l'affaire du compilateur.

Le nœud de code est fait pour quelques lignes. Une fonction que plusieurs VI emploient a sa place dans un fichier du projet (voir « Fichiers C et C++ du projet »), ou dans un bloc écrit en C++ (voir « Écrire ses propres blocs en C++ ») : elle se pose alors comme n'importe quel bloc.

### Les erreurs du compilateur

L'analyse de Filaire vérifie le diagramme, pas le C++ que vous écrivez : c'est le compilateur qui le lit. Quand il refuse une ligne, Filaire retrouve le bloc d'où elle vient :

- l'erreur est dans l'onglet **Erreurs**, précédée de « Compilation » ; un clic dessus montre le bloc ;
- le bloc est marqué comme pour une erreur du diagramme, et son message se lit au survol et dans ses propriétés ;
- pour un nœud de code, l'erreur dit la **ligne de son texte**, qui est surlignée ; un clic sur l'erreur ouvre le texte, cette ligne sélectionnée ;
- la console garde la sortie complète du compilateur, telle qu'il l'a écrite.

Cela vaut pour tous les blocs, et d'abord pour les vôtres : une erreur dans le gabarit d'un bloc du projet arrive sur le bloc posé ; une erreur dans un de ses en-têtes aussi, quand le compilateur dit d'où elle vient, et le message garde alors le fichier et la ligne. Ce qui n'appartient à aucun bloc (un fichier `.cpp` du dossier `blocs`, une fonction déclarée mais jamais définie) reste une erreur du projet.

Ces erreurs décrivent le diagramme tel qu'il a été compilé : celles d'un VI s'effacent dès que vous le modifiez, les autres à la compilation suivante. Les avertissements du compilateur suivent le même chemin.

## Fichiers C et C++ du projet

Au-delà de quelques lignes, votre code a sa place dans un vrai fichier. Un projet peut contenir des fichiers `.c`, `.cpp` et `.h` écrits à la main, dans son dossier `code/` : Filaire les ouvre, les édite, les compile et les lie avec le code des VI. L'exemple `DemoFichiers` en mêle trois sortes à un diagramme.

- **En créer, en ajouter** : clic droit sur le projet, « Nouveau fichier C/C++… » ou « Ajouter des fichiers C/C++… », qui copie ceux que vous choisissez. Un fichier rangé dans `code/` par un autre programme apparaît aussi.
- **Écrire** : un clic sur le fichier l'ouvre dans un onglet, avec l'éditeur du nœud de code : coloration, complétion, bulle des paramètres, numéros des lignes. Ctrl+S l'enregistre ; F5 et Ctrl+B enregistrent d'abord tous les fichiers modifiés du projet.
- **Appeler une fonction depuis un diagramme** : déclarez-la dans un en-tête du dossier. Elle devient un bloc, rangé sous l'en-tête dans l'arborescence et dans la famille « Fichiers C/C++ » du menu de pose ; le commentaire qui la précède devient l'aide du bloc.
- **Appeler un VI depuis un fichier** : `#include "vi_Carre.h"`, puis `vi_Carre(x, y);`. L'onglet « Code C++ » du VI montre sa déclaration exacte.
- **Les erreurs du compilateur** sont rendues au fichier et à la ligne ; un clic dessus y mène.
- **Un autre éditeur en parallèle** : un fichier changé ailleurs est relu quand vous revenez dans Filaire. S'il a changé des deux côtés, l'enregistrement demande avant d'écraser.

| Dans la déclaration | Sur le bloc |
| --- | --- |
| `double`, `float`, `bool`, les entiers de 8 à 64 bits, `std::string`, `const char*`, et les `std::vector` de ces valeurs | Une entrée ; en retour, la sortie « résultat » |
| `const std::vector<double>& valeurs` | Une entrée |
| `double& total` | Une entrée facultative et une sortie : la fonction lit la valeur et peut la changer |
| `double maximum = 1.0` | Une entrée facultative |
| Un autre pointeur, une `struct`, une `enum` ou une classe à vous, un modèle, `...` | Pas de bloc : l'onglet de l'en-tête dit pourquoi, sous le texte |

Un fichier `.c` est compilé en C. Pour que le C++ trouve ses fonctions, son en-tête entoure ses déclarations de `extern "C"`, sous `#ifdef __cplusplus` : le fichier `.c` que Filaire crée le rappelle, et `controle.h`, de l'exemple, aussi.

## Ce qui est généré

Pour le projet `Demo`, dans `Demo/build` :

```
gen/main.cpp           point d'entrée : lit les options, appelle vi_Main, affiche les sorties
gen/vi_Main.h .cpp     une paire de fichiers par VI nécessaire au VI principal
gen/vi_Moyenne.h .cpp
gen/fl_globals.h .cpp  les variables globales et les constantes du projet, s'il en a
gen/fl_types.h .cpp    les types du projet, s'il en a : une struct par cluster (0.38), un enum class par énumération (0.39),
                       une class par classe (0.41)
gen/cls_*.cpp          un fichier par membre d'une classe (0.41) : cls_Capteur_mesurer.cpp
gen/fl_macros.h        les macros du projet, s'il en a (0.25)
gen/fl_runtime.h       petite bibliothèque d'exécution, en-tête seul
gen/fl_text.h          ses fonctions de chaînes, incluses par les VI qui s'en servent
gen/fl_files.h         ses chemins et ses fichiers, de même
gen/fl_json.h          ses fichiers et ses textes JSON, de même (0.32)
gen/fl_algebra.h       ses vecteurs et ses matrices, de même
gen/fl_analysis.h      son calcul sur des mesures, de même (0.26)
gen/fl_signal.h        son traitement du signal, de même (0.27)
gen/fl_sync.h          ses files d'attente, verrous, compteurs et autres objets de synchronisation, de même (0.33, 0.34)
gen/fl_instrument.h    les instruments (0.30), avec fl_instrument_session.h et instrument_transport.h .cpp,
                       seulement dans un projet qui parle à un instrument
gen/fl_bytes.h         ses octets : hexadécimal, nombres, sommes de contrôle (0.35)
gen/fl_link.h          les liaisons (0.35), avec link_transport.h .cpp,
                       seulement dans un projet qui a une liaison, un serveur HTTP ou SSH
gen/fl_http.h          ses adresses : encoder, décoder, paramètres (0.36)
gen/fl_web.h           les requêtes web (0.36), avec web_transport.h .cpp,
                       seulement dans un projet qui fait une requête
gen/fl_serve.h         le serveur HTTP (0.36), seulement dans un projet qui sert
gen/fl_ssh.h           SSH (0.37), seulement dans un projet qui s'en sert
gen/fl_object.h        les objets des classes, leur référence comptée (0.41), seulement dans un projet qui a une classe
gen/fl_system.h        la famille Système (0.48), avec system_transport.h .cpp, seulement dans un projet qui s'en sert
gen/fl_dll.h           les bibliothèques (0.49), avec dll_transport.h .cpp et un fl_dll_<nom>.h par bibliothèque appelée,
                       seulement dans un projet qui en appelle une
gen/fl_image.h         l'image (0.50), avec image_transport.h, image_codecs.cpp et image_transport.cpp,
                       seulement dans un projet qui s'en sert
gen/CMakeLists.txt     pour recompiler le code généré sans l'outil
obj/release/*.o        un fichier objet par source, et sa marque (0.35) ; obj/debug en mode Débogage
bin/Demo(.exe)         l'exécutable
bin/*.dll              les DLL du dossier dll/ du projet, copiées à côté de lui (0.49)
```

Le sous-VI `Moyenne` de l'exemple donne :

```cpp
void vi_Moyenne(double a, double b, double& moyenne)
{
    // Additionner [n3]
    const double add_n3 = a + b;

    // Diviser [n5]
    const double div_n5 = add_n3 / 2.0;

    // Écriture de « moyenne » [n6]
    moyenne = div_n5;
}
```

Le repère entre crochets est l'identifiant du bloc : il est rappelé dans le panneau des propriétés. L'onglet **Code C++** de l'éditeur montre ce code en direct, avant même d'enregistrer.

Une boucle devient un `for`, une condition sur un booléen un `if` / `else`. Un registre à décalage ou un tunnel de sortie est une variable déclarée juste avant la structure ; un tunnel d'entrée ne coûte rien, le cadre lit directement la valeur extérieure. La boucle While de `DemoBoucles` donne :

```cpp
    // Boucle While [n20]
    double reg_n20_v = 0.0;   // registre à décalage
    int32_t tunnel_n20_t5{};   // tunnel de sortie
    for (int32_t i_n20 = 0;; i_n20 = flrt::next_index(i_n20)) {
        // Sous-VI « Pas RC » [n21]
        double Pas_RC_n21_v_suivant{};
        vi_Pas_RC(reg_n20_v, E_V, pas_ms, tau_ms, Pas_RC_n21_v_suivant);

        // Supérieur ou égal ? [n22]
        const bool ge_n22 = Pas_RC_n21_v_suivant >= mul_n8;

        tunnel_n20_t5 = i_n20;
        reg_n20_v = Pas_RC_n21_v_suivant;
        if (ge_n22) break;
    }
```

`flrt::next_index` ajoute 1 au compteur sans jamais le faire déborder : une boucle qui tourne des jours reste définie.

Un tableau est un `std::vector`. Un tunnel d'entrée indexé lit son élément en tête d'itération ; un tunnel de sortie indexé est un vecteur déclaré avant la boucle, complété à chaque tour. La boucle For de `DemoTableaux`, dont N n'est pas câblé, donne :

```cpp
    // Boucle For [n10]
    const int32_t n_n10 = flrt::size(mesures_V);
    int32_t reg_n10_hors = 0;   // registre à décalage
    std::vector<double> tunnel_n10_t4;   // tunnel de sortie indexé : une valeur par itération
    std::vector<bool> tunnel_n10_t5;   // tunnel de sortie indexé : une valeur par itération
    for (int32_t i_n10 = 0; i_n10 < n_n10; ++i_n10) {
        const double elem_n10_t1 = flrt::at(mesures_V, i_n10);

        // Soustraire [n11]
        const double sub_n11 = elem_n10_t1 - nominal_V;
        …
        tunnel_n10_t4.push_back(abs_n12);
        tunnel_n10_t5.push_back(le_n13);
        reg_n10_hors = select_n15;
    }
```

Les fonctions `flrt::` des tableaux (`at`, `size`, `sum`, `sorted`…) vérifient leurs indices : aucune ne lit ni n'écrit hors d'un vecteur.

Le texte d'un nœud de code C++ devient le corps d'une fonction du fichier, écrite avant celle du VI : une broche, un paramètre. Le nœud lui-même devient une variable par sortie, puis l'appel. Le second nœud de `DemoCode` donne :

```cpp
namespace {

// Code C++ « Verdict » [n6] : le texte du nœud
void code_n6(double ecart_type, double limite, std::string& texte)
{
    if (ecart_type <= limite) texte = "Série régulière";
    else texte = "Série dispersée";
}

}  // namespace

void vi_Main(const std::vector<double>& mesures_V, double& moyenne_V, double& ecart_type_V)
{
    …
    // Code C++ « Verdict » [n6]
    std::string texte_n6{};
    code_n6(ecart_type_n2, 0.1, texte_n6);
```

Le texte est recopié tel quel, avec quatre espaces devant chaque ligne (aucune s'il contient une chaîne brute `R"(…)"`, que des espaces changeraient). C'est une vraie fonction : `return` n'en sort qu'elle, et son nom se retrouve dans un débogueur comme dans les messages du compilateur.

Une entrée du VI est un paramètre de la fonction, une sortie un paramètre par référence, une entrée et sortie un paramètre par référence parmi les entrées, une variable locale une variable déclarée en tête de fonction, une globale une variable de l'espace de noms `flg`. L'appel d'un sous-VI qui a une entrée et sortie lui donne une variable qui part de ce que reçoit la broche de gauche ; la broche de droite la donne après l'appel :

```cpp
    // Sous-VI « Ajout » [n3]
    std::vector<double> Ajout_n3_Xtab = points;
    vi_Ajout(Ajout_n3_Xtab, 2.0);
```

L'appel d'un sous-VI à sortie répétable (0.21) reçoit le tableau, puis lit sur sa ligne l'élément de chaque sortie câblée, la valeur nulle du type au-delà de la taille :

```cpp
    // Sous-VI « Carres » [s]
    std::vector<double> Carres_s_carres{};
    vi_Carres({1.5, static_cast<double>(2), 5.0}, Carres_s_carres);
    const double Carres_s_carres_1 = flrt::at(Carres_s_carres, 0);
    const double Carres_s_carres_2 = flrt::at(Carres_s_carres, 1);
```

Sous la liste variable du C (0.22), le VI « Somme » qui ajoute les valeurs reçues, dans une boucle For que « Nombre d'arguments » règle et où « Argument suivant » donne chaque valeur :

```cpp
void vi_Somme(double& total, int32_t& nombre, int32_t nombre_valeurs, ...)
{
    // Liste variable du C : les valeurs reçues, l'une après l'autre (va_arg)
    va_list valeurs;
    va_start(valeurs, nombre_valeurs);
    flrt::VaEnd fin_valeurs(valeurs);   // va_end à la sortie du VI, même sur une erreur
    int32_t rang_valeurs = 0;   // rang de la prochaine valeur de « valeurs »

    // Boucle For [n2]
    double reg_n2_t1 = 0.0;   // registre à décalage
    for (int32_t i_n2 = 0; i_n2 < nombre_valeurs; ++i_n2) {
        // Argument suivant [nx]
        const double suivant_nx = rang_valeurs++ < nombre_valeurs ? va_arg(valeurs, double) : 0.0;
        …
```

Et sous le modèle variadique, dans `vi_Somme.h` :

```cpp
template <typename... T>
void vi_Somme(double& total, int32_t& nombre, const T&... liste_valeurs)
{
    // Modèle variadique : la liste reçue, dépliée une fois ; le VI la lit comme un tableau
    const std::vector<double> valeurs{static_cast<double>(liste_valeurs)...};
    …
    nombre = static_cast<int32_t>(sizeof...(liste_valeurs));
}
```

 Une écriture est une affectation ; une lecture désigne la variable elle-même, et n'en prend une copie que si une écriture peut survenir avant le dernier usage de la valeur lue. Le VI principal de `DemoVariables` donne :

```cpp
void vi_Main(const std::vector<double>& mesures_V, int32_t& defauts_releves, double& maximum_V)
{
    // Valeur initiale des sorties
    maximum_V = 0.0;

    // Boucle For [n2]
    const int32_t n_n2 = flrt::size(mesures_V);
    for (int32_t i_n2 = 0; i_n2 < n_n2; ++i_n2) {
        const double elem_n2_t1 = flrt::at(mesures_V, i_n2);

        // Sous-VI « Limites » [n3]
        bool Limites_n3_conforme{};
        vi_Limites(elem_n2_t1, Limites_n3_conforme);
        …
        // Écriture de « maximum (V) » [n6]
        maximum_V = minmax_n5_max;
    }

    // Écriture de « défauts relevés » [n8]
    defauts_releves = flg::defauts;
```

et `fl_globals.h` déclare la globale et les deux constantes du projet dans `namespace flg`, chacune avec sa description :

```cpp
// Constantes du projet.
inline constexpr double limite_basse_V = 4.8;   // « limite basse (V) » : en dessous, la mesure compte comme un défaut
inline constexpr double limite_haute_V = 5.2;   // « limite haute (V) » : au-dessus, la mesure compte comme un défaut

// Variables globales : leur valeur initiale est donnée dans fl_globals.cpp.
extern int32_t defauts;   // « défauts » : mesures hors limites relevées depuis le lancement
```

Une séquence devient une suite de blocs `{ }`, un par cadre ; un passage d'un cadre aux suivants, une variable déclarée devant le premier bloc. Une condition sur un entier devient un `switch`, sur une chaîne une suite de `if` / `else if`. Une désactivation ne laisse que le cadre retenu ; quand elle suit le mode Débogage, ses deux cadres sont écrits de part et d'autre d'un `#if defined(FL_DEBUG)`. Le projet `DemoSequence` donne :

```cpp
    // Séquence [n1]
    int32_t passage_n1_t1{};   // passage vers les cadres suivants
    {   // cadre 1
        // Écriture de « relevé » [n5]
        releve = tension;
        …
    }
    {   // cadre 2
        // Condition [n7]
        int32_t tunnel_n7_t1{};   // tunnel de sortie
        if (mode == "rapide") {
            tunnel_n7_t1 = 1;
        } else if (mode == "complet" || mode == "long") {
            tunnel_n7_t1 = 5;
        } else {
            tunnel_n7_t1 = 3;
        }

        passage_n1_t1 = tunnel_n7_t1;
    }
    {   // cadre 3
        // Boucle While [n9]
        for (int32_t i_n9 = 0;; i_n9 = flrt::next_index(i_n9)) {
            …
            // Inférieur ? [n21]
            const bool lt_n21 = inc_n10 < passage_n1_t1;

            if (!lt_n21) break;
        }
    }
    {   // cadre 4
        // Structure de désactivation [n30] : cadre Actif en mode Débogage (FL_DEBUG), cadre Inactif sinon
        (void)releve;   // utilisé selon le mode : jamais signalé comme inutilisé
#if defined(FL_DEBUG)
        {   // actif
            …
            flrt::print(concat_n34);
        }
#endif
```

`FL_DEBUG` est défini quand le projet est compilé en mode Débogage : la case de la barre d'outils, `--debug` en ligne de commande, la configuration `Debug` du `CMakeLists.txt` généré.

Une boucle cadencée est une boucle dont la cadence est tenue par un petit objet du runtime ; une gestion d'erreur, un `try` / `catch`. C++ n'a pas de « finally » : l'erreur qui doit poursuivre son chemin est mise de côté le temps d'exécuter le cadre « Dans tous les cas ». Dans `DemoCadence` :

```cpp
    // Gestion d'erreur [n1]
    std::exception_ptr suite_n1;   // l'erreur qui reprendra son chemin après « dans tous les cas »
    try {
        try {   // essayer
            // Boucle cadencée [n2]
            flrt::Pacer cadence_n2;
            for (;;) {
                const int32_t i_n2 = cadence_n2.turn();
                …
                // Supérieur ? [n15]
                const bool gt_n15 = add_n13 > limite_V;

                // Lever une erreur si [n16]
                if (gt_n15) throw flrt::Error(2, std::string("tension hors limites"), "VI « Main », bloc n16");

                // Écriture de « mesures conformes » [n20]
                mesures_conformes = inc_n19;

                if (cadence_n2.done(mesures)) break;
                cadence_n2.wait(periode_ms);
            }
        } catch (...) {   // en cas d'erreur
            const flrt::Error erreur_n1 = flrt::current_error();

            // Concaténer [n41]
            const std::string concat_n41 = std::string("Arrêt : ") + erreur_n1.message;

            // Afficher [n42]
            flrt::print(concat_n41);
        }
    } catch (...) {
        suite_n1 = std::current_exception();
    }
    {   // dans tous les cas
        // Afficher [n51]
        flrt::print(std::string("Alimentation coupée"));
    }
    if (suite_n1) std::rethrow_exception(suite_n1);
```

Sans rien dans « Dans tous les cas », il reste un simple `try { … } catch (...) { … }`. `main.cpp` entoure l'appel du VI principal du même `try` : une erreur que rien n'a attrapée y est affichée, et le programme rend le code de sortie 1 (0 quand tout va bien, 2 pour une option invalide).

Une tâche (0.29) est un objet `flrt::Task` dont le corps est une fonction sans nom, `[&] { … }` : elle voit les valeurs et les variables du VI par référence. Elle part à sa création. Son premier argument est son nom (0.34), qui la désigne si le programme se bloque. Un tunnel de sortie est une variable déclarée avant elle, qu'elle remplit ; `join()` attend sa fin et relance l'erreur qui l'aurait arrêtée, juste avant le premier bloc qui lit le tunnel, et au plus tard à la fin du bloc `{ }` qui la contient. Dans `DemoTaches` :

```cpp
void vi_Main(int32_t mesures, int32_t periode_ms, double& tension_moyenne_V, double& courant_moyen_A)
{
    // Tâche [n4]
    double tunnel_n4_t3{};   // tunnel de sortie
    flrt::Task tache_n4("la tâche n4 du VI « Main »", [&] {
        // Boucle For [n4f]
        std::vector<double> tunnel_n4f_t2;   // tunnel de sortie indexé : une valeur par itération
        for (int32_t i_n4f = 0; i_n4f < mesures; ++i_n4f) {
            // Attendre (ms) [n4fw]
            flrt::wait_ms(periode_ms);
            …
            tunnel_n4f_t2.push_back(add_n4fa);
        }

        // Moyenne [n4q]
        const double mean_n4q = flrt::mean(tunnel_n4f_t2);

        tunnel_n4_t3 = mean_n4q;
    });

    // Tâche [n5]
    …

    // Afficher [n9]
    flrt::print(std::string("Relevé des deux voies en cours…"));

    tache_n4.join();   // attend la fin de la tâche [n4], et relance son erreur

    // Écriture de « tension moyenne (V) » [n6]
    tension_moyenne_V = tunnel_n4_t3;

    tache_n5.join();   // attend la fin de la tâche [n5], et relance son erreur
    …
}
```

Une valeur qui entre par un tunnel est prise au départ de la tâche : une variable intermédiaire ne change plus d'ici à ce qu'on l'attende, ni une variable que rien n'écrit ; une variable que le VI écrit est copiée (`const int32_t entree_n2_t1 = compteur;   // pris au départ de la tâche`). Une variable partagée se lit et s'écrit par deux fonctions du runtime, qui prennent le verrou des variables partagées :

```cpp
            // Lecture de « arrêt », partagée entre des tâches [n3]
            const bool arret_n3 = flrt::shared_get(arret);
    …
    // Écriture de « arrêt », partagée entre des tâches [n9]
    flrt::shared_set(arret, true);
```

Une boucle For aux tours parallèles (0.34) est un appel de `flrt::parallel_for` : le nombre de tours, le nombre de fils d'exécution (0, autant que de cœurs ; −1, un par tour), le nom de ses fils, et le corps d'un tour, une fonction sans nom qui reçoit son numéro. Un tunnel de sortie indexé a une case par tour, `flrt::Slots<T>`, que chaque tour remplit sans gêner les autres, et dont on tire le tableau après la boucle ; un tunnel ordinaire n'est écrit que par le dernier tour. Dans `DemoParallele` :

```cpp
    // Boucle For aux tours parallèles [f1]
    flrt::Slots<double> tours_f1_t4(voies);   // tunnel de sortie indexé : une case par tour
    const flrt::Counter tunnel_f1_t5 = counter_obtain_n5;   // traverse la boucle
    flrt::parallel_for(voies, -1, "un tour de la boucle For f1 du VI « Main »", [&](const int32_t i_f1) {
        // Attendre (ms) [m1]
        flrt::wait_ms(duree_d_une_mesure_ms);
        …
        tours_f1_t4.put(i_f1, mul_m7);
    });
    const std::vector<double> tunnel_f1_t4 = tours_f1_t4.take();
```

Un projet qui a des tâches, ou une boucle For aux tours parallèles, définit `FLRT_TASKS` dans chaque fichier généré, comme `FLRT_COMPLEX` pour les complexes : `fl_runtime.h` y inclut `<thread>` et `<mutex>`, et garde par des verrous la console, la saisie, l'environnement, l'heure locale et le hasard. Il se compile avec `-pthread` (sauf sous Windows, où MinGW lie ce qu'il faut de lui-même), et son `CMakeLists.txt` lie `Threads::Threads`. Un projet sans tâche n'inclut ni l'un ni l'autre : sous MinGW, ils dépendent du modèle de fils avec lequel le compilateur a été construit. De même, un projet qui a des dictionnaires (0.56) définit `FLRT_DICT`, qui fait inclure `<map>` et les fonctions des dictionnaires par `fl_runtime.h`, et lire et écrire un dictionnaire en JSON par `fl_json.h`.

L'exécutable accepte les entrées du VI principal en options :

```
Demo --x=20 --y=30
DemoTableaux --mesures_V=5.1,4.9,5.3 --tolerance_V=0.2
Demo --help
```

Un entier s'y donne aussi en hexadécimal ou en binaire (`--masque=0xFF`, `--masque=0b1010_0000`). Un programme qui se sert du bloc « Arguments du programme » lit lui-même ses arguments : il n'en refuse aucun, et `--help` lui revient.

Sous Windows avec MinGW, l'exécutable est lié statiquement : il ne dépend d'aucune DLL de MinGW.

## Écrire ses propres blocs en C++

Créez un dossier `blocs` dans le projet. Tout fichier `*.blocks.json` qui s'y trouve ajoute des blocs à la palette ; les `.h` y sont trouvés par `#include`, et les `.cpp` sont compilés avec le programme. Le projet d'exemple `DemoBlocsCpp` montre le principe.

```json
{
  "format": 1,
  "library": "geometrie",
  "blocks": [
    {
      "id": "geo.hypot", "name": "Hypoténuse", "category": "Géométrie",
      "inputs":  [{"id": "a", "name": "côté a", "type": "f64"}, {"id": "b", "name": "côté b", "type": "f64"}],
      "outputs": [{"id": "c", "name": "hypoténuse", "type": "f64"}],
      "expr": "geometrie::hypotenuse($a, $b)",
      "includes": ["\"geometrie.h\""]
    }
  ]
}
```

| Champ | Rôle |
| --- | --- |
| `id` | Identifiant unique, enregistré dans les VI. Ne le changez plus une fois le bloc utilisé. |
| `name`, `category`, `description` | Ce que montrent la palette et le menu de pose. `category` est la famille du bloc : une catégorie nouvelle y gagne sa tuile. |
| `group` | Facultatif : le sous-groupe du bloc dans sa famille (« Trigonométrie »). Les sous-groupes se suivent dans l'ordre où le fichier les cite. |
| `keywords` | Facultatif : d'autres mots sous lesquels la recherche de la palette trouve le bloc. |
| `style` | `block` (par défaut), `operator` (petit bloc avec un `symbol`) ou `const`. Un opérateur peut porter `chip`, une forme plus courte du symbole pour la pastille de la palette (`"¬ET"` pour `"NON-ET"`), et `gate`, la porte logique dont il prend la forme quand le workspace les dessine (0.23). |
| `inputs`, `outputs` | Broches : `id`, `name`, `type`. Une entrée avec `default` est facultative. Une entrée qui est une référence (une session web, une liaison, un verrou) le devient par `"optional": true` (0.36) : sans fil, le bloc reçoit une référence non créée, et c'est à son code de dire ce qu'elle vaut. Une entrée avec `values` (`["DC", "AC"]`, des valeurs de son type) les propose à la constante qu'on y câble, sans interdire d'en saisir une autre. Une entrée de type chaîne avec `path` attend un chemin du disque (après la 0.62) — `"open"`, un fichier qui existe ; `"save"`, un fichier à écrire ; `"folder"`, un dossier ; `"any"`, l'un ou l'autre — et la constante qu'on y câble reçoit le petit dossier qui le fait choisir ; `files` (`"Mesures|*.csv;*.txt"`, ou un tableau de telles sortes) dit quels fichiers la boîte propose. Les dernières entrées peuvent être répétables, et une sortie se répéter avec elles : voir ci-dessous. |
| `repeatName` | Facultatif, pour une entrée répétable ou un groupe répété : le nom d'un exemplaire, `{"one": "un indice", "many": "indices"}`, que reprennent le menu, les propriétés et les messages (« Ajouter un indice », « Nombre d'indices »). Sans lui, un bloc dont seule la dernière entrée se répète parle de ses entrées (« Nombre d'entrées », en comptant les autres), et un groupe, d'exemplaires. |
| `fold` | Facultatif, pour un groupe répété : l'entrée qui reçoit le résultat de l'exemplaire précédent (voir ci-dessous). |
| `complex` | Facultatif : `true` pour un bloc qui calcule aussi sur des nombres complexes (0.17). Quand un complexe arrive sur l'une de ses entrées `f64` ou `num`, ces entrées et ses sorties `f64` ou `num` deviennent complexes ; son expression doit donc valoir pour `std::complex<double>`. Sans lui, un complexe y est refusé. |
| `ordered` | Facultatif : `true` pour un bloc qui range ses valeurs (« Inférieur ? », « Trier ») : ses entrées `any` refusent alors les complexes, qui n'ont pas d'ordre (0.17). |
| `scalar` | Facultatif : `true` pour un bloc dont les broches `any` ne prennent qu'une valeur simple, une chaîne, un flottant, un entier ou un booléen (0.31), comme « Lire une clé INI » : un tableau, un complexe ou une matrice y sont refusés, avec un message clair, plutôt qu'à la compilation. |
| `narrow` | Facultatif (0.39) : `true` pour un bloc générique défini par `expr` dont le résultat doit revenir au type des broches quand c'est un entier de 8 ou de 16 bits, que le C++ calcule en `int` : l'expression est alors enveloppée d'un `static_cast<$T>(…)`, et un débordement reboucle. Additionner, Multiplier et « Et bit à bit » le déclarent. |
| `exprUnsigned` | Facultatif (0.39), avec `expr` : l'expression à employer quand les broches génériques sont d'un entier sans signe, si elle diffère. « Opposé » écrit `0 - $x`, « Valeur absolue » `$x`. |
| `represents` | Facultatif (0.39), pour une constante (`style` : `const`) : la liste des types que sa sortie peut prendre, des nombres ou des tableaux de nombres à une dimension, le premier étant celui du bloc. Le nœud dit le sien dans sa propriété `type`, que l'éditeur propose (« Type »), et la valeur s'écrit dans ce type. |
| `plain` | Facultatif : comme `scalar`, mais les broches `any` prennent aussi un tableau d'une ou deux dimensions de ces valeurs (0.32), comme « Lire une valeur JSON ». Un complexe, une matrice ou un tableau à trois dimensions y sont refusés. |
| `matrix` | Facultatif : `true` pour un bloc qui fait le calcul matriciel quand une matrice arrive sur l'une de ses entrées (0.19), comme « Additionner » et « Multiplier » : son expression (`$x + $*y{ + }`) s'écrit alors avec les opérateurs de `flrt::Matrix`, et l'analyse suit les règles de ces opérateurs. |
| `map` | Facultatif : `true` pour un bloc à une seule sortie, défini par `expr`, dont les entrées sont des valeurs simples (`i32`, `f64`, `num`, et depuis la 0.16 `bool`, `string`, `any`). Il s'applique alors aussi à des tableaux, élément par élément, comme les blocs de la famille Numérique : `"map": true, "expr": "$g * $x"` multiplie chaque élément d'un tableau par le gain. Un tableau n'est reçu ainsi que si son élément convient à l'entrée : des nombres pour une entrée numérique, des booléens ou des chaînes pour la leur, toute valeur simple pour `any`. |
| `params` | Valeurs réglées dans les propriétés du bloc plutôt que câblées. |
| `expr` | Expression C++ d'un bloc à une seule sortie. |
| `code` | À la place de `expr` : liste d'instructions C++, pour plusieurs sorties ou aucune. |
| `expr` d'une sortie | À la place des deux : chaque sortie a son expression (0.19), `{"id": "rows", "type": "i32", "expr": "$a.rows()"}`, et le code la déclare comme une constante. |
| `includes` | En-têtes nécessaires, écrits `<ainsi>` ou `"ainsi"`. |

Types : `bool`, `i32`, `f64`, `string`, `c64` (un complexe, depuis la 0.17), `mat` (une matrice, depuis la 0.19, qui ne forme pas de tableau), et depuis la 0.39 les autres nombres, `i8`, `u8`, `i16`, `u16`, `u32`, `i64`, `u64` et `f32` ; suivis de `[]` pour un tableau (`f64[]`, `u8[]`, `i32[][]`) ; et trois types génériques. Avec `num`, les broches concernées prennent le type numérique commun des entrées câblées, l'un des dix depuis la 0.39 ; avec `int` (0.39), le type commun des entiers câblés, un flottant y devenant un `i32`, comme sur les blocs de bits ; avec `any`, elles acceptent n'importe quel type, le même pour toutes. `any[]` désigne un tableau dont l'élément est ce type commun, `num[]` un tableau de nombres : « Ajouter un élément » déclare ainsi `any[]` pour son tableau et `any` pour son élément.

Dans `expr` et `code`, `$nom` désigne une broche ou un paramètre, `$*nom` la liste des exemplaires d'une entrée répétable, `$T` le type C++ retenu pour les broches génériques (celui de l'élément pour une broche `any[]`), `$ICI` une chaîne qui dit où se trouve le bloc (« VI « Mesure », bloc n7 »), et `$$` un `$`. Les entrées arrivent déjà converties au type de la broche ; les sorties sont des variables locales déjà déclarées. Un tableau est un `std::vector<T>` ; une entrée tableau se lit, elle ne se modifie pas.

**Nombre d'entrées réglable.** La dernière entrée d'un bloc peut être déclarée répétable : `"repeat": true` (16 exemplaires au plus), `"repeat": 8` (un autre maximum, de 2 à 32), ou `"repeat": {"max": 8, "default": 3}` pour qu'un bloc tout juste posé en ait trois. L'utilisateur règle alors leur nombre sur chaque bloc. Le premier exemplaire garde l'identifiant de la broche, les suivants y ajoutent leur rang (`v`, `v2`, `v3`…) ; un nom qui finit par un nombre le voit augmenter (« valeur 1 », « valeur 2 »). Dans le gabarit, la broche répétable s'écrit `$*v`, la liste de ses exemplaires séparés par des virgules, ou `$*v{ + }` pour les séparer par ce qui est entre accolades :

```json
{
  "id": "banc.moyenne", "name": "Moyenne de", "category": "Banc",
  "inputs":  [{"id": "v", "name": "valeur 1", "type": "f64", "repeat": {"max": 8, "default": 3}}],
  "outputs": [{"id": "out", "name": "moyenne", "type": "f64"}],
  "expr": "banc::moyenne({$*v})",
  "includes": ["\"banc.h\""]
}
```

Avec trois entrées câblées à `a`, `b` et `c`, l'expression devient `banc::moyenne({a, b, c})`, que reçoit par exemple une fonction `double moyenne(std::initializer_list<double>)`. Les exemplaires partagent le type de la broche ; sur une broche générique, ils s'accordent sur un type commun comme le font deux entrées `num`. Une entrée générique qui porte `"own": true` (0.23) a au contraire son propre type, celui qu'elle reçoit, et chacun de ses exemplaires le sien : c'est ce qui permet à « Afficher » de recevoir une chaîne puis un nombre, avec un gabarit qui les accepte tous (`flrt::print($*x)`, une fonction variadique). `own` ne vaut que pour une entrée `any` ou `num`.

**Forme de porte logique** (0.23). Un bloc de style `operator` peut porter `"gate"` : `and`, `or`, `xor`, `not`, `nand`, `nor` ou `xnor`. Quand le workspace dessine les blocs booléens en portes logiques, il prend la forme de cette porte au lieu de sa pastille. `repeat` est réservé : ni une broche ni un paramètre ne peuvent porter ce nom.

**Groupe répété.** Plusieurs entrées, les dernières, peuvent porter `repeat` : elles forment un groupe, qui se répète d'un bloc. La première dit le nombre d'exemplaires (`"repeat": 8`) ; les autres écrivent `"repeat": true`. Sur le bloc, les exemplaires se suivent : `voie`, `gain`, `voie2`, `gain2`… Une sortie qui porte `"repeat": true` se répète avec le groupe, en face de la première entrée de son exemplaire ; le bloc s'écrit alors avec `expr`, calculée pour chaque exemplaire, où `$voie` désigne l'exemplaire de même rang. Une entrée entière du groupe peut porter `"next"` : non câblée, à partir du deuxième exemplaire, elle vaut l'exemplaire précédent plus un pas, un nombre (`"next": 1`, des indices qui se suivent) ou l'exemplaire précédent d'une autre entrée entière du groupe (`"next": "largeur"`, des champs accolés). Ce second pas est une longueur : négative, elle va jusqu'au bout, et l'exemplaire suivant commence au-delà, à la plus grande valeur d'un entier (2147483647).

```json
{
  "id": "banc.mesure", "name": "Mesure", "category": "Banc",
  "inputs": [{"id": "base", "name": "base", "type": "f64"},
             {"id": "voie", "name": "voie", "type": "i32", "default": 0, "repeat": 8, "next": 1},
             {"id": "gain", "name": "gain", "type": "f64", "default": 1, "repeat": true}],
  "outputs": [{"id": "out", "name": "valeur", "type": "f64", "repeat": true}],
  "repeatName": {"one": "une voie", "many": "voies"},
  "expr": "$base + $voie * $gain"
}
```

Un bloc à une seule sortie qui ne se répète pas peut aussi **replier** son expression sur le groupe : `"fold": "x"` désigne une entrée hors du groupe, qui reçoit au premier exemplaire ce qui est câblé, puis le résultat de l'exemplaire précédent. « Remplacer un élément » s'écrit ainsi `"expr": "flrt::replaced($a, $i, $x)", "fold": "a"`, et ses exemplaires s'appliquent l'un après l'autre. La sortie a le type de cette entrée.

**Lever une erreur depuis un bloc C++.** Un bloc signale un échec comme le fait le diagramme, en lançant une `flrt::Error` : un code, un message, et l'endroit d'où elle vient, que `$ICI` fournit.

```cpp
// Dans banc.blocks.json :  "code": ["$out = banc::lire_tension($voie, $ICI);"], "includes": ["\"banc.h\""]
// Dans banc.h :
#include <string>
#include "fl_runtime.h"

namespace banc {
inline double lire_tension(int voie, const std::string& ici)
{
    if (!alimentation_repond()) throw flrt::Error(12, "pas de réponse de l'alimentation", ici);
    …
}
}
```

Une gestion d'erreur du diagramme l'attrape, et lit ce code et ce message. Toute autre exception C++ (`std::runtime_error`, `std::out_of_range`…) est attrapée de même, avec le code -1 et son propre message.

**Blocs qui incluent `<windows.h>`.** Un bloc peut déclarer `<windows.h>` dans ses `includes`, pour une liaison série ou une carte d'acquisition. Cet en-tête fait des macros de mots ordinaires : `min`, `max`, `far`, `near`, `small`… Le runtime et le code généré sont écrits pour y résister, et une variable du diagramme qui porte l'un de ces noms reçoit en C++ un identifiant qui n'en est pas un (`far_`). Dans votre propre code, écrivez `(std::min)(a, b)`, ou définissez `NOMINMAX` avant l'inclusion.

Les blocs de base sont décrits de la même façon, dans `resources/core.blocks.json`. Un bloc mal décrit est ignoré, et la raison apparaît dans l'onglet Erreurs.

## Ligne de commande

```
filaire [serve] [<workspace>] [--port N] [--app | --navigateur | --no-browser]
filaire check  <projet>
filaire gen    <projet> [--face <VI>]
filaire build  <projet> [--toolchain gcc|clang|msvc] [--debug] [--rebuild] [--face <VI>]
filaire run    <projet> [--toolchain ...] [--debug] [--rebuild] [--face <VI>] [-- arguments du programme]
filaire diagnose <projet> <fichier>
filaire toolchains
```

Sous Windows, la ligne de commande passe par `filaire-console.exe`. `filaire.exe`, application fenêtrée, n'a pas de console à lui : lancé d'un terminal, il y écrit, mais le terminal ne l'attend pas et rend la main aussitôt.

`--app` ouvre l'éditeur dans une fenêtre d'application (le navigateur installé, Edge, Chrome ou Chromium, en mode application) et arrête Filaire quand elle se ferme ; `--navigateur` l'ouvre dans un onglet du navigateur par défaut ; `--no-browser`, nulle part. Sans option, `filaire.exe` ouvre une fenêtre d'application, `filaire-console.exe` et `filaire` un onglet. Sans `<workspace>`, l'éditeur reprend le dernier workspace ouvert depuis son menu, s'il existe encore ; sinon `./workspace`. `<projet>` est le dossier du projet. `check` renvoie un code de sortie non nul s'il trouve une erreur : il s'intègre tel quel dans un script ou une intégration continue. `run` rend le code de sortie du programme : 1 quand il s'est arrêté sur une erreur que rien n'a attrapée. `--debug` compile sans optimisation, avec les symboles, et définit `FL_DEBUG` : les structures de désactivation réglées « selon le mode Débogage » exécutent alors leur cadre Actif.

`--face <VI>` (0.59) génère, compile ou exécute le programme d'un VI exécuté seul, comme depuis sa face-avant : `build/bin/face_<VI>`, à côté du programme du projet. Voir « Face-avant ».

Quand la compilation échoue, `build` et `run` font suivre la sortie du compilateur d'une ligne par erreur, rendue au bloc d'où elle vient :

```
erreur de compilation [Main / n2, ligne 13] : ‘ecrat’ was not declared in this scope
```

`Main` est le VI, `n2` le repère du bloc, et la ligne celle du texte d'un nœud de code. `diagnose` fait la même lecture sur une sortie de compilateur enregistrée dans un fichier (g++, clang++ ou MSVC), sans rien compiler ni rien écrire : c'est ce qu'il faut quand le code généré est compilé ailleurs, dans un IDE ou sur une autre machine.

Le compilateur est cherché dans le PATH puis, sous Windows, aux emplacements habituels de MinGW ; Visual Studio est repéré par `vswhere`. Les variables d'environnement `FILAIRE_GXX` et `FILAIRE_CLANGXX` imposent un compilateur précis. `filaire toolchains` les liste, avec ce pour quoi chacun compile (« Cible : x86_64-w64-mingw32 »).

### Ne recompiler que ce qui a changé

Depuis la 0.34.1, `build`, `run`, « Compiler » et « Exécuter » ne repassent par le compilateur que si la compilation donnerait autre chose que l'exécutable déjà là. Après une compilation réussie, Filaire écrit une marque, `build/compilation.json` : l'empreinte de ce que la compilation a consommé.

- **Ce que l'empreinte compte** : le compilateur (son chemin, sa version, sa cible), la ligne de commande entière (les options, le mode Débogage, la norme du C++, les sources), le contenu de chaque fichier généré dans `build/gen`, runtime compris, et celui de chaque fichier du dossier `blocs` du projet, sous-dossiers compris. Elle compare des contenus, pas des dates : un VI réenregistré tel quel, ou dont on a seulement déplacé des blocs, ne fait rien recompiler.
- **Ce qui fait recompiler** : une empreinte différente ; un exécutable absent, ou qui n'est plus celui que la compilation avait produit ; une marque absente ou illisible. Une compilation qui échoue, ou qu'on arrête, retire la marque : rien ne passe pour à jour tant qu'une compilation n'a pas réussi de nouveau.
- **Ce que l'empreinte ne voit pas** : un en-tête ou une bibliothèque qu'un bloc C++ irait chercher hors du projet, et une mise à jour du compilateur qui garderait son chemin et son numéro de version. « Compiler » en tenant Maj, Ctrl+Maj+B ou `--rebuild` recompilent alors quand même.
- **Deux machines, un dossier.** Un projet rangé dans un dossier synchronisé (OneDrive…) et ouvert sur deux PC est recompilé sur chacun quand leurs compilateurs ne visent pas le même processeur, ou ne sont pas les mêmes : l'exécutable de l'un n'est jamais lancé sur l'autre.
- Les avertissements que le compilateur avait donnés sont gardés dans la marque, et rendus aux blocs de la même façon quand on ne recompile pas.

```
> filaire run Demo
Déjà compilé avec g++ 13.3.0 : rien n'a changé depuis.
Exécutable : …/Demo/build/bin/Demo
Moyenne = 9.75
```

**Fichier par fichier, à plusieurs** (0.35). Quand il faut compiler, tout ne l'est plus. Avec g++ et clang++, chaque source du projet donne un fichier objet dans `build/obj/release`, ou `build/obj/debug` en mode Débogage : `main.o`, `vi_<nom>.o` pour chaque VI, `blocs_<nom>.o` pour chaque bloc C++ du projet, et un objet pour chaque source du runtime compilée à part (`link_transport.o`). Chaque objet a sa marque, `<objet>.filaire` : l'empreinte du compilateur, de sa ligne de commande, du source, et des fichiers du projet qu'il inclut, de proche en proche.

- **Un objet dont l'empreinte n'a pas changé est repris tel quel**, avec ce que le compilateur en avait dit : ses avertissements restent sur leurs blocs. Changer le calcul d'un VI ne recompile que lui ; changer ses entrées ou ses sorties recompile aussi les VI qui l'appellent ; toucher à l'en-tête d'un bloc C++ recompile ce qui l'inclut.
- **Les autres se compilent à plusieurs à la fois** : autant que la machine a de cœurs, seize au plus. La variable d'environnement `FILAIRE_JOBS` en fixe le nombre (`FILAIRE_JOBS=1` : un seul à la fois). Ce que les compilateurs écrivent sort dans l'ordre des sources, quel que soit celui où ils finissent.
- **Une erreur arrête là** : l'édition de liens n'est pas tentée, et le source fautif, une fois corrigé, est le seul recompilé.
- **« Arrêter »** pendant la compilation arrête les compilateurs en cours et n'en lance pas d'autres.
- **Avec MSVC**, les sources passent ensemble par `cl /MP`, qui les compile à plusieurs ; il n'y a pas d'objets gardés d'une fois sur l'autre.
- `--rebuild`, « Compiler » en tenant Maj et Ctrl+Maj+B refont tout, objets compris.

```
> filaire run Demo
Compilation avec g++ 13.3.0
  1 fichier à compiler sur 3 : les autres n'ont pas changé.
  g++ -std=c++17 -fwrapv -O2 -I gen -c gen/vi_Moyenne.cpp -o obj/release/vi_Moyenne.o
  g++ -o bin/Demo obj/release/main.o obj/release/vi_Moyenne.o obj/release/vi_Main.o
Exécutable : …/Demo/build/bin/Demo
Moyenne = 6.5
```

## Sécurité du serveur local

L'éditeur dialogue avec `filaire` par HTTP, sur la machine seulement :

- le serveur n'écoute que sur `127.0.0.1` ;
- il refuse toute requête dont l'en-tête `Host` n'est pas `127.0.0.1` ou `localhost` ;
- l'API exige un jeton aléatoire, renouvelé à chaque lancement, que seule la page servie par l'outil connaît ;
- les noms de projets et de VI sont validés : aucun chemin ne sort du workspace ;
- hors du workspace, l'API ne fait que quatre choses, toutes à votre demande : lister le contenu d'un dossier pour le navigateur de fichiers — des noms, des tailles, des dates, jamais le contenu d'un fichier —, y créer un dossier (« Nouveau dossier », ou un nouveau workspace), copier dans le workspace un dossier de projet que vous désignez, et écrire le petit fichier qui retient le dernier workspace ouvert ;
- rien n'est effacé : ce que l'éditeur supprime est déplacé dans le dossier `.corbeille` du workspace.

Le programme d'un VI exécuté depuis sa face-avant (0.59) ouvre lui aussi un serveur, le temps de son exécution, avec les mêmes précautions : il n'écoute que sur `127.0.0.1`, sur un port que le système choisit ; il refuse toute requête dont l'en-tête `Host` n'est pas le sien ; il exige un jeton tiré au hasard à chaque exécution, que l'outil écrit dans le dossier de l'exécution et qu'il est seul à connaître. La page ne lui parle jamais directement : elle passe par l'outil, qui relaie. Ce serveur ne fait que deux choses : rendre les valeurs de la face-avant, et régler une commande. Lancé sans l'éditeur, le programme n'ouvre rien.

Filaire compile et exécute du code sur votre machine, comme n'importe quel environnement de développement : n'ouvrez que des workspaces auxquels vous faites confiance, les blocs personnalisés et les nœuds de code étant du C++ libre : un simple fichier de VI peut en contenir, qui s'exécutera à la première compilation.

## Développer Filaire

```
src/         cœur C++ : JSON, modèle, analyse, génération, compilateurs, processus, serveur
web/         éditeur : HTML, CSS, modules JavaScript, sans bibliothèque ni étape de build
resources/   blocs de base (core.blocks.json), runtime du code généré (fl_runtime.h, fl_text.h, fl_files.h, fl_json.h, fl_algebra.h, fl_analysis.h, fl_signal.h, fl_sync.h,
             fl_instrument.h et la liaison instrument_transport.cpp, que la console de l'éditeur compile aussi, fl_link.h et link_transport.cpp pour
             les liaisons, fl_ssh.h pour SSH, fl_web.h, fl_serve.h, fl_http.h et web_transport.cpp pour le web, fl_object.h pour les
             objets des classes, fl_system.h et system_transport.cpp pour la famille Système, fl_dll.h et dll_transport.cpp pour les
             bibliothèques) et profils d'instruments (instruments/)
examples/    projets déposés dans un workspace neuf
tiers/       SDL3 (compilée pour MinGW-w64) et Dear ImGui (en sources), pour la fenêtre de bureau d'une vue ; non embarqué
tests/       tests du cœur, de l'API et de l'éditeur
docs/        architecture et feuille de route, guides des instruments, simulateur d'instrument, étude des macros dessinées
```

L'éditeur, les blocs, le runtime et les exemples sont embarqués dans l'exécutable par `src/embedded_assets.cpp` ; `tiers/` ne l'est pas, et reste à côté de lui. Pendant le développement, `--dev` les relit sur disque à chaque accès ; il suffit alors de recharger la page :

```
filaire serve mon_workspace --dev .
```

Après une modification de `web/`, `resources/` ou `examples/`, régénérez le fichier embarqué puis recompilez :

```
filaire embed . src/embedded_assets.cpp
```

Les tests demandent Python 3, pytest et, pour l'éditeur, Playwright avec Chromium :

```
python3 -m pytest tests
```

`docs/architecture.md` décrit les modules, les formats de fichiers, les règles d'analyse et de génération, et l'API locale.

**Compatibilité des fichiers.** Un VI est écrit dans le plus ancien format qui sait le représenter : 1 sans structure, 2 avec des structures, 3 dès qu'il a un tunnel indexé, 4 dès qu'il a une variable, donc une entrée ou une sortie, 5 dès qu'il emploie une séquence, une désactivation, une condition sur un entier ou une chaîne, ou une boucle While « continuer si vrai », 6 dès qu'un fil y passe d'un cadre d'une séquence à un autre, 7 dès qu'il contient une boucle cadencée ou une gestion d'erreur, 8 dès qu'un de ses fils suit un tracé choisi à la main, 9 dès qu'un bloc y porte un nombre d'entrées réglé, 10 dès qu'il contient un nœud de code C++, 11 dès qu'une de ses variables entières s'affiche en hexadécimal ou en binaire, 12 dès qu'une de ses variables est entrée et sortie, ou qu'un bloc à exemplaires de la 0.12 (Indexer un tableau, Sous-tableau, Rechercher, Remplacer ou Ajouter un élément, Sous-chaîne, Code d'un caractère, et les blocs de bits) y a plus d'un exemplaire, 13 dès qu'un registre à décalage y travaille sur une variable, 14 dès qu'une de ses sorties est répétable, 15 dès qu'une entrée ou une sortie répétable y prend la liste variable du C ou le modèle variadique, ou qu'un nœud d'arguments y est posé, 16 dès qu'il contient un nœud de format (Formater, Afficher ou Lire selon un format), 17 dès qu'il a ses propres macros, une désactivation selon une condition ou un nœud « Valeur d'une macro », 18 dès qu'une de ses macros est une macro-fonction ou une directive, ou qu'il contient un nœud « Appeler une macro », 19 dès qu'il contient une tâche, 20 dès qu'il contient une section exclusive, un jeton d'arrêt câblé sur une tâche ou une variable de référence (une file d'attente, un verrou…), 21 dès qu'il contient une boucle For aux tours parallèles, une section réglée « pour lire », ou une variable qui est un verrou lecteurs-écrivain ou un compteur atomique (le nom d'une tâche ne change pas le format : une version antérieure l'ignore), 22 dès qu'une de ses variables est une liaison, une écoute ou un socket UDP, 23 dès qu'une de ses variables est une session web, un serveur HTTP ou une requête reçue, 24 dès qu'une de ses variables est une connexion SSH (les blocs des familles Liaisons et Web ne changent pas le format : une version antérieure les montre comme des blocs inconnus), 25 dès qu'une de ses variables, ou une broche d'un de ses nœuds de code, est d'un type du projet, ou qu'il a un « Assembler » ou un « Désassembler » (0.38), 26 dès qu'il emploie un entier de 8, 16 ou 64 bits, un entier sans signe ou le flottant simple, une constante qui dit son type, une constante d'énumération, « Vers l'énumération » ou une condition sur une énumération (0.39), 27 dès qu'un « Assembler » ou un « Désassembler » y montre le champ d'un champ (0.40), 28 dès qu'il instancie, appelle ou détruit un objet, qu'il emploie « Cet objet », ou qu'il est lui-même un membre d'une classe (0.41), 29 dès qu'il a un nœud « Propriétés » (0.42), 30 dès qu'il est une méthode protégée, virtuelle ou virtuelle pure, ou qu'il a un nœud « Méthode parente » (0.44), 31 dès qu'il porte un nom de fonction (`"overload"`, une surcharge), ou qu'un « Instancier » ou un « Méthode parente » y choisit son constructeur (0.45), 32 dès qu'il est une méthode qui définit un opérateur (`"operator"`, 0.46), 33 dès qu'il est une méthode de classe ou constante (`"static"`, `"const"`), ou qu'il a un nœud « Propriétés de la classe » (0.47), 34 dès qu'une de ses variables, ou une broche d'un de ses nœuds de code, est une fenêtre (0.48 ; les blocs de la famille Système ne changent pas le format : une version antérieure les montre comme des blocs inconnus), 35 dès qu'une de ses variables, ou une broche d'un de ses nœuds de code, est une image, ou une file ou un notificateur d'images (0.50 ; les blocs de la famille Image ne changent pas le format, de même), 36 dès qu'une de ses variables, ou une broche d'un de ses nœuds de code, est une caméra ou une vidéo (0.51), 37 dès qu'elle est un son, ou une file ou un notificateur de sons (0.52), 38 dès qu'une de ses entrées ou de ses sorties est générique, ou qu'il a un nœud « Lieu de l'appel » ou « Texte de l'argument » (0.55), 39 dès qu'une de ses variables, ou une broche d'un de ses nœuds de code, est un dictionnaire (0.56 ; les blocs des familles Vidéo, Son et Dictionnaire ne changent pas le format, de même), 40 dès qu'il contient une structure de spécialisation (0.57), 41 dès qu'une de ses variables, ou une broche d'un de ses nœuds de code, est un appareil BLE (0.58 ; les blocs de la famille Bluetooth ne changent pas le format, de même), 42 dès qu'un élément de sa face-avant est posé, déplacé ou réglé (0.59), 43 dès que sa face-avant porte les réglages de l'IHM du programme (0.61), 44 dès que ces réglages disent comment la fenêtre s'ouvre ou que son contenu se met à son échelle (0.62), 45 dès que sa face-avant montre une variable globale du projet (après la 0.62), 46 dès qu'il contient une structure d'événements (après la 0.62), 47 dès qu'il a un nœud « Propriétés » d'un élément de l'IHM (après la 0.62), 48 dès que sa face-avant a un panneau ou des onglets (après la 0.62), 49 dès qu'elle a une barre de menus (après la 0.62), 50 dès qu'une commande de sa face-avant a un VI de rappel (après la 0.62 ; les blocs qui exécutent l'IHM ne changent pas le format). L'ID d'un texte, d'un cadre, d'un panneau, d'onglets ou d'une barre de menus de la face-avant (`"name"`, après la 0.62) ne change pas le format : il est donné d'office au fichier qui n'en a pas, à l'ouverture, et écrit quand vous enregistrez le VI ; une version antérieure ne le montre pas, et le laisse où il est. Les bibliothèques (0.49) ne changent pas non plus le format d'un VI : leurs blocs sont ceux du projet, et une version antérieure, qui ignore le dossier `dll/`, les montre comme des blocs inconnus ; leurs définitions (`dll/<nom>.json`) sont au format 1. `types.json` passe au format 2 dès qu'une classe hérite d'une autre, implémente une interface, en est une, ou a un attribut protégé (0.44) : la 0.43 le lit en le disant trop récent, sans l'héritage, et réécrirait les types sans lui. Il passe au format 3 dès qu'un attribut est de classe ou constant, ou qu'une classe est finale ou à instance unique (0.47) : la 0.46 le lit de même en le disant trop récent, sans eux, et réécrirait les types sans eux. Il passe au format 4 dès qu'un champ ou un attribut est une image (0.50) : la 0.49 le dit trop récent, et refuse ce champ, d'un type qu'elle ne connaît pas. De même au format 5 pour un son (0.52), et au format 6 pour un dictionnaire (0.56). Une version plus ancienne de Filaire signale comme trop récent un VI qu'elle ne connaît pas et ne le compile pas ; ne l'enregistrez pas avec elle. Une version antérieure à la 0.41 écarte une classe de `types.json`, en le disant, et ne lit pas le dossier `classes` : n'y modifiez pas les types d'un projet qui a des classes, elle réécrirait `types.json` sans elles. Les VI des versions 0.4 et 0.5 s'ouvrent et s'enregistrent sans changer de format tant qu'ils n'emploient rien de nouveau : seul un VI où l'on tire un fil d'un cadre à l'autre n'est plus lisible par la 0.5.0, seul un VI qui contient une boucle cadencée ou une gestion d'erreur ne l'est plus par la 0.5.1, seul un VI dont on a déplacé un fil ne l'est plus par la 0.6, et seul un VI où l'on a changé le nombre d'entrées d'un bloc ne l'est plus par la 0.7. Le bloc « Construire un tableau » est nouveau : une version antérieure le signale comme un bloc qu'elle ne connaît pas. La 0.9 n'ajoute aucun format : un VI garde le sien, et les blocs qu'elle apporte (saisie, commandes, fonctions mathématiques) sont signalés de même par une version antérieure, qui lit sans difficulté un fil passé par des tunnels. Seule différence de comportement : une valeur qui traverse une boucle For par un fil tiré tout droit d'un tunnel d'entrée à un tunnel de sortie valait 0 quand la boucle ne faisait aucun tour ; elle garde maintenant sa valeur. La 0.10 ajoute le format 10, pour les seuls VI qui contiennent un nœud de code : la 0.9 les signale comme trop récents. Un sous-VI tiré d'une sélection est un VI comme un autre, lisible par les versions qui lisent ce qu'il contient. La 0.11 ajoute le format 11, pour les seuls VI dont une variable entière a une base d'affichage, et le format 2 de `globals.json`, quand une globale en a une : la 0.10 signale les premiers comme trop récents, et ne lit pas les globales du second. Une constante entière affichée en hexadécimal reste lisible par la 0.10, qui la montre en décimal ; les blocs de la 0.11 y sont signalés comme des blocs qu'elle ne connaît pas. Un seul bloc change de comportement : « Longueur de chaîne » compte des caractères, et non plus des octets (voir « Chaînes »). La 0.12 ajoute le format 12 : la 0.11 signale comme trop récents les VI qui ont une entrée et sortie ou un bloc à plusieurs exemplaires, qu'elle ne saurait pas représenter. Les autres gardent leur format ; seule la sortie des blocs à exemplaires y descend d'une ligne, en face de son indice. La 0.20 ajoute le format 13 : la 0.19 signale comme trop récents les VI dont un registre travaille sur une variable, qu'elle prendrait pour un registre sans valeur initiale. La 0.21 ajoute le format 14 : la 0.20 signale comme trop récents les VI dont une sortie est répétable ; une entrée répétable seule ne change pas le format, comme en 0.18. La 0.22 ajoute le format 15 : la 0.21 signale comme trop récents les VI qui ont une forme variadique ou un nœud d'arguments. La 0.23 n'ajoute aucun format : ses blocs (Non-et, Non-ou, Non-ou exclusif) sont, pour une version antérieure, des blocs qu'elle ne connaît pas, et les fils vers les entrées en plus d'un « Afficher » étiré y sont des erreurs. La 0.24 ajoute le format 16 : la 0.23 signale comme trop récents les VI qui contiennent un nœud de format ; ses blocs de chaînes y sont inconnus. La 0.25 ajoute le format 17 : la 0.24 signale comme trop récents les VI qui ont des macros, une désactivation selon une condition ou un nœud « Valeur d'une macro ». Elle ignore `macros.json`, dont les macros manqueraient au code qu'elle génère. La 0.26 n'ajoute pas de format : un VI qui emploie un bloc de la famille Analyse, ouvert par la 0.25, y montre un bloc inconnu. La 0.27 non plus : ouvert par la 0.26, un VI qui emploie un bloc de la famille Signal y montre un bloc inconnu. La 0.28 ajoute le format 18, et le format 2 de `macros.json` quand une macro du projet est une macro-fonction ou une directive : la 0.27 signale les premiers comme trop récents, et ignore le second, dont les macros manqueraient au code qu'elle génère. Un projet en C++20 garde sa clé `"standard"` dans `project.json`, que la 0.27 ignore : elle le compile en C++17. Le dessin en portes logiques devient celui par défaut : un `filaire.workspace.json` sans la clé `"gates"` les montre, et seul `"gates": false` garde les pastilles. Les projets des versions 0.1 à 0.3 s'ouvrent tels quels : leurs commandes et indicateurs sont convertis en variables à la lecture, et le fichier passe au format 4 au premier enregistrement. Après cela, une version antérieure à la 0.4 ne le lit plus : gardez une copie du projet si vous devez y revenir.

Les variables globales d'un projet 0.4 sont lues dans son `project.json` ; à leur première modification, elles sont écrites dans `globals.json` et retirées du manifeste. La version 0.4 ne lit pas `globals.json` : elle verrait alors le projet sans ses globales.

## Limites de la version 0.62.0

- Cadrans, barres, interrupteurs (après la 0.62) : l'éditeur et la fenêtre du programme joués dans Chromium, sous Linux ; **jamais dans Edge, ni sous un vrai Windows, ni avec MSVC**, et le bouton rotatif jamais au doigt, sur un écran tactile. Un cadran a une aiguille, et un arc de 240° qui ne se règle pas ; il montre, c'est le bouton rotatif qui règle. Une échelle est linéaire. Une barre, un réservoir, un thermomètre prennent d'un coup la couleur de la zone où est la valeur : pas de tranches le long de la barre. Un nombre s'écrit avec un point. De l'apparence d'un élément, seule sa couleur se règle. Une vue qui a une forme nouvelle est au format 4 : un Filaire d'avant la refuse, en disant que son format est plus récent ; sur une face-avant, il dessine à sa place la forme d'office du type. La fenêtre de bureau d'une vue dessine ces formes depuis le 29 décembre (ses limites : plus bas).
- Ranger les éléments (après la 0.62) : l'éditeur joué dans Chromium, sous Linux ; **jamais dans Edge, ni sous un vrai Windows**. « Même largeur » et « Même hauteur » prennent la plus grande des tailles choisies : ni la plus petite, ni une taille écrite. Plusieurs éléments s'alignent entre eux : ils ne se centrent pas ensemble dans la fenêtre, et ne s'alignent pas sur un de ses bords. Une place rangée est au pixel, pas à la grille. Sur une face-avant, ranger fixe la place de tous les éléments, et un élément seul ne se centre que si la face-avant est l'IHM du programme. Pas de raccourci au clavier pour ranger ; pas d'ordre de tabulation sur une face-avant.
- L'état et l'apparence d'un élément (après la 0.62) : l'éditeur et la fenêtre du programme joués dans Chromium, sous Linux ; **jamais dans Edge, ni sous un vrai Windows**, et aucune police de Windows n'a pu être essayée. Rien, sur la fiche, ne les lie à une valeur : griser un élément d'après un autre se fait dans le diagramme, avec le nœud « Propriétés ». Une police se nomme, le programme n'en emporte pas le fichier : là où elle manque, l'élément garde celle de la fenêtre. Pas de souligné, pas de style de trait pour une bordure, ni ombre ni dégradé ; le libellé n'a que la police et sa couleur. Chaque forme n'a que les réglages qui lui conviennent : un cadran n'a pas de fond, un interrupteur pas d'épaisseur de bordure.
- Un panneau, des onglets (après la 0.62) : l'éditeur et la fenêtre du programme joués dans Chromium, sous Linux ; **jamais dans Edge, ni sous un vrai Windows**. Dans une vue web, dans la fenêtre du navigateur ou dans une fenêtre de bureau (ses limites : plus bas), et sur la face-avant d'un VI. Sur une face-avant, un conteneur ne se copie ni ne se duplique, un élément s'y dépose depuis la feuille et non depuis un menu, et aucun exemple ne les montre. Un panneau est une zone fixe : celui qui se sert du programme ne le déplace pas, ne le replie pas, et il ne s'ouvre pas dans sa propre fenêtre. Rien ne défile dans un conteneur : ce qui dépasse de son intérieur est coupé. Un élément est sur un seul onglet ; un onglet ne se grise ni ne se cache à lui seul ; des onglets ne se ferment, ne s'ajoutent ni ne se réordonnent pendant l'exécution. Huit conteneurs au plus l'un dans l'autre, cent onglets au plus. Un script change l'onglet par sa variable (`filaire.ecrire`) : `filaire` n'a pas de fonction pour cela. Dans l'aperçu d'une page écrite à la main, la variable de l'onglet montré varie avec les autres.
- Une barre de menus (après la 0.62) : l'éditeur et la fenêtre du programme joués dans Chromium, sous Linux ; **jamais dans Edge, ni sous un vrai Windows**. Dans une vue web, dans la fenêtre du navigateur ou dans une fenêtre de bureau (ses limites : plus bas), et sur la face-avant d'un VI. Deux niveaux, sans sous-menus ; deux cents lignes au plus par barre. Un article écrit son nom dans la variable de sa barre : il n'agit pas comme un bouton, et n'a ni case cochée, ni icône, ni raccourci, ni lettre soulignée. Un diagramme qui relit la variable à chaque tour la vide après l'avoir lue, et un choix arrivé entre les deux — quelques microsecondes — serait perdu ; une structure d'événements les reçoit tous. Rien ne grise, ne cache ni ne renomme un article pendant l'exécution. Une barre couvre ce qui est sous elle, et c'est l'éditeur qui la colle à son bord : dans la fenêtre du programme, elle garde la place que le dessin lui donne. Sur le canevas, le menu déroulé d'une barre posée dans un panneau ou des onglets est coupé au bord de celui-ci ; dans la fenêtre du programme, il passe devant tout, avec un Edge ou un Chrome de 2023 ou d'après.
- Un tableur, un arbre (après la 0.62), dans une vue web, dans une fenêtre de bureau et sur la face-avant d'un VI : l'éditeur et la fenêtre du programme joués dans Chromium, sous Linux, la fenêtre de bureau aussi sous Wine ; **jamais dans Edge, ni sous un vrai Windows, ni sur un écran tactile**. Copier-coller essayé dans les deux sens avec LibreOffice Calc 24.2 en français, sous Linux ; avec aucun autre tableur du bureau : le texte échangé suit la forme qu'ils lui donnent. Un tableur montre une variable : ni formule, ni tri, ni filtre, ni couleur par case ; un tableau de trois dimensions ou plus n'en a pas, et un cluster dans une case s'y lit sans s'y régler. Un tableau de clusters commence vide, un VI n'en gardant pas de valeur initiale. Rien ne s'annule dans la fenêtre du programme : une ligne retirée l'est. Le diagramme ne sait ni la ligne ni la case choisies, ni quelles branches d'un arbre sont ouvertes. Une case réglée renvoie tout le tableau : une seconde pour vingt mille lignes de douze colonnes, mesurée dans Chromium. Une largeur tirée à la souris vaut jusqu'à la fermeture de la fenêtre. Un nœud « Propriétés » ne règle ni les colonnes ni les branches, qui sont des listes. Un arbre dessiné dans la fiche a cinq cents branches au plus, sur huit étages.
- Interface de l'éditeur (après la 0.62) : le thème sombre, les menus, la barre d'état et les paramètres joués dans Chromium, sous Linux ; **jamais dans Edge, qui est la fenêtre de `filaire.exe`, ni sous un vrai Windows.** Ni Bahnschrift ni Segoe UI ne sont sur la machine des essais : le thème sombre n'a pas été vu avec la police que vous avez sous les yeux, et les captures de ce mode d'emploi montrent une police de repli. « Comme le système » n'a suivi qu'un réglage dicté par l'essai, pas celui d'un Windows. Le thème ne vaut que pour l'éditeur : la fenêtre d'un programme à IHM reste claire, une vue web a les couleurs de sa page. Pas de raccourcis à redéfinir, pas d'Alt+lettre pour ouvrir un menu, pas de réglage de la taille de l'interface. La feuille a perdu 48 pixels de haut sous les deux barres ajoutées.
- Navigateur de fichiers (après la 0.62) : joué dans Chromium, sous Linux. Ce que l'outil lit du disque sous Windows — le registre qui dit où sont le Bureau et les Documents, les lecteurs, les attributs « caché » et « système » — ne l'a été que contre un faux Windows et sous Wine ; **jamais dans Edge ni sous un vrai Windows.** C'est la boîte de Filaire, pas celle de Windows : ni l'accès rapide ni les favoris de l'Explorateur ; un lecteur du réseau y figure s'il a sa lettre, et un partage (`\\serveur\dossier`) se saisit dans le champ du chemin. Un dossier de plus de cinq mille entrées n'en montre que cinq mille, et le dit. Le petit dossier d'un chemin ne suit pas une valeur qu'un bloc a transformée (« Construire un chemin »), ni une variable globale ; la fenêtre d'un programme compilé ne l'a pas.
- Vue web (trois étapes, après la 0.62) : l'éditeur et la fenêtre du programme joués dans Chromium, sous Linux, et l'outil et le programme compilés pour Windows exécutés sous Wine ; **jamais dans Edge, ni sous un vrai Windows, ni avec MSVC.** La vue est compilée dans le programme, qu'il faut relancer pour la voir changer ; huit mégaoctets au plus ; des noms de fichiers sans accent ni espace. Une seule vue par projet, dans une seule fenêtre ; ses écrans (27 décembre) n'ont été vus que dans Chromium : un élément y est sur un écran ou sur tous, pas sur quelques-uns ; les écrans que nomme une page écrite à la main ne sont vérifiés que dans le navigateur, et renommer un écran ne récrit ni cette page, ni la feuille de style, ni le script qui le nomment. Une vue dessinée : le canevas applique `perso.css` mais ne joue pas la vue — aucun script n'y tourne, un bloc de HTML y est inerte, rien ne s'y charge d'ailleurs que du dossier de la vue (ni image du réseau, ni police déclarée par `@font-face`, ni feuille importée), et `vw`, `vh`, `@media` y mesurent la fenêtre de l'éditeur ; ce canevas, un arbre à part dans la page de l'éditeur, n'a été vu que dans Chromium ; l'aperçu joue la page de la vue devant un programme simulé — ni le diagramme, ni ses boîtes de dialogue, ni `alert` ; les valeurs sont celles qu'on lui donne, ou qu'il fait varier —, dans un cadre de la page de l'éditeur, servi par l'outil à une autre adresse de la machine (`127.0.0.2` et les suivantes) pour avoir son processus à lui, et n'a été vu, lui aussi, que dans Chromium — c'est là seulement qu'on a vu l'éditeur survivre à un script qui tourne sans fin ; le thème d'une vue est clair, sombre ou comme le système, sans autre jeu de couleurs ; des positions en pixels, que « À l'échelle de la fenêtre » agrandit ou réduit d'un seul facteur — pas de mise en page qui se réarrange ; « Créer une variable » ne crée qu'une variable locale du VI principal, dont l'accès reste à câbler. Une page écrite à la main : `filaire.js` ne la met pas à l'échelle de la fenêtre, c'est l'affaire de sa feuille de style — sauf la zone `#filaire-zone` d'une page reprise du dessin, que `filaire/js/vue.js` tient à l'échelle ; et elle ne revient pas dans l'éditeur visuel : « Dessinée ici » retrouve le dessin d'avant, sans ce qu'on a écrit dans la page.
- Fenêtre de bureau d'une vue dessinée (après la 0.62) : jouée sous Linux, sur un écran virtuel, et sous Wine pour Windows ; **jamais sous un vrai Windows — ni votre PC ARM64, ni votre PC Intel —, ni avec votre MinGW, ni avec MSVC**, que Filaire refuse pour elle. Un g++ 16.1 natif de Windows, la version du vôtre, lancé sous Wine, a compilé les exemples `DemoVueBureau` et `DemoTableauDeBord` (réglé « De bureau ») sans un avertissement, et les deux programmes y ont tourné : c'est ce qui s'en approche le plus ici. Pas vue non plus avec Direct3D 11, que Wine n'ouvre pas ici (SDL y prend Direct3D 9 ou le rendu logiciel), sur un vrai écran à 125 ou 150 %, avec les polices de Windows (Segoe UI, Cascadia Mono), ni avec un clavier à méthode de saisie. MinGW-w64 sur x86-64 seulement : pas un MinGW pour ARM64. Le dossier `tiers/` doit rester à côté de `filaire.exe`, et un chemin qui n'est pas en ASCII jusqu'à lui n'a pas été essayé avec le g++ de MinGW. Sous Linux, SDL3 n'est pas livrée compilée : `tools/construire-sdl.sh` la construit. Ce qui ne vit que dans un navigateur n'y est pas : `perso.css`, `perso.js`, les blocs de HTML, les images SVG, GIF et WebP, une page écrite à la main. Les cadrans et les interrupteurs du 28 décembre y sont dessinés depuis le 29 : joués sous Linux et sous Wine, le bouton rotatif jamais avec une vraie souris ; leurs grands nombres sont en gras si le poste a la police (Segoe UI Bold sous Windows : pas vu) ; la ligne du nombre écrit sous un réservoir a la hauteur que Cascadia Mono lui donne dans une page, calculée, pas vue ; une échelle couchée très serrée peut ne pas effacer les mêmes graduations que la page. L'état et l'apparence d'un élément y sont dessinés depuis le 29 aussi, comparés à la page dans Chromium, sous Linux, avec Inter et DejaVu : **jamais avec les polices de Windows, ni devant Edge** ; une police nommée y est cherchée dans les dossiers de polices de Windows — joué sous Wine avec des polices d'essai, pas avec les vôtres, et le temps de lire ces dossiers sur un vrai PC n'est pas mesuré ; la largeur d'un texte s'écarte d'un ou deux pour cent de celle de la page ; un nombre en gras dans Cascadia Mono est épaissi par la fenêtre, quand une page tire le gras de la police ; un texte qu'on écrit dans un champ n'est ni penché ni épaissi faute d'italique ou de gras dans sa police ; la liste ouverte d'une liste déroulante garde les couleurs de la fenêtre ; un élément grisé posé ailleurs que sur un fond uni est pâli partie par partie. Les panneaux, les onglets et la barre de menus y sont dessinés depuis le 29 aussi, et se jouent geste pour geste comme dans la page, dans Chromium : joués sous Linux et sous Wine, **jamais sous un vrai Windows, ni avec un vrai écran tactile** ; une liste de menu reste dans la fenêtre du programme, qu'elle ne déborde pas ; la largeur d'un titre ou d'un article suit celle de ses lettres, à quelques pixels de la page. Le tableur et l'arbre y sont dessinés depuis le 29 aussi, comparés à la page geste pour geste, dans Chromium : joués sous Linux et sous Wine, **jamais sous un vrai Windows, ni avec un vrai écran tactile** ; leurs barres de défilement, plus fines que celles de la page de quatre pixels, laissent d'autant plus de place aux colonnes ; un texte coupé peut l'être une lettre plus tôt ou plus tard ; au dernier arrêt de la vue, la touche Tab revient au premier, quand un navigateur passe à ses propres boutons. Ce qu'on colle dans un champ y garde ses tabulations, et un Ctrl+C tapé d'un trait n'y est plus perdu : deux défauts de la première fenêtre de bureau, corrigés le 29 décembre. Tirer la fenêtre par sa barre de titre pendant que le diagramme écrivait pouvait figer le programme : corrigé le 29 décembre, rejoué vingt fois sous Wine, jamais sous un vrai Windows. Ce que la page fait et pas elle : le menu d'un graphe, sélectionner le texte d'un indicateur. Ce n'est pas la page au pixel près : son texte est dessiné par une autre bibliothèque, dans la police du poste, dont un caractère absent ne se dessine pas. « Reste où elle s'ouvre » ne vaut que sous Windows, et n'écarte pas les raccourcis du système qui rangent une fenêtre (Windows et une flèche) ; la croix n'est grisée que sous Windows. L'icône est dans la barre de titre et la barre des tâches, pas dans le fichier de l'exécutable. Pas de fenêtre sans barre de titre, de place à l'écran, de taille minimale ni maximale. L'aperçu d'une telle vue est joué dans un navigateur. Deux premières compilations lancées ensemble sur un poste neuf écrivent les mêmes objets gardés, sans verrou entre elles : non essayé.
- Variables globales sur une IHM (après la 0.62) : l'éditeur et la fenêtre du programme joués dans Chromium, sous Linux, et le programme de l'exemple compilé pour Windows exécuté sous Wine ; **jamais dans Edge, ni sous un vrai Windows, ni avec MSVC.** Pas de bouton armé sur une globale : il commute, et une impulsion se fait dans le diagramme. Une globale n'a qu'un rôle dans une vue, et un par face-avant. Une globale que la fenêtre règle et que le diagramme écrit n'est qu'un avertissement : la dernière écriture l'emporte. Dans un nœud de code ou un fichier de `code/`, une globale liée se lit et s'affecte, rien de plus (`flg::x.get()` pour le reste) : un code qui lui appliquait `+=` ou une méthode ne se compile plus le jour où elle est posée sur une IHM. La fenêtre du programme montre la face-avant du VI principal, ou la vue : une globale posée sur la face-avant d'un sous-VI ne s'y voit que quand ce sous-VI s'exécute seul. Une globale ne se règle toujours pas en ligne de commande.
- Structure d'événements (après la 0.62) : l'éditeur et la fenêtre du programme joués dans Chromium, sous Linux, et le programme de l'exemple compilé pour Windows exécuté sous Wine ; **jamais dans Edge, ni sous un vrai Windows, ni avec MSVC.** Cinq gestes sur un élément — clic, double clic, touche, focus reçu, focus perdu — : ni le clic droit, ni la souris qui passe, ni la molette. La fermeture de la fenêtre ne se refuse pas. Pas de structure d'événements dans un VI générique, ni dans un VI dont l'entrée ou la sortie répétable prend la forme d'un modèle variadique. Une commande écoutée qui n'est sur aucune IHM du programme — une entrée d'un VI appelé comme un sous-VI, une variable locale que la fenêtre ne montre pas — ne fait jamais d'événement, et l'outil ne le signale pas encore : une structure qui n'attendrait qu'elle, sans délai, attend jusqu'à la fermeture de la fenêtre. La valeur et la valeur d'avant ne se lisent que dans un cadre dont les commandes ont toutes le même type. Une file garde 4 096 événements : au-delà, le plus ancien s'efface. Un VI appelé de deux tâches à la fois n'a qu'une file pour sa structure : chaque événement va à l'un des deux appels. Deux appuis très rapprochés sur un bouton armé : la fin du premier cadre relâche le bouton que le second appui venait d'armer — son événement arrive quand même, avec sa valeur. Dans une fenêtre de bureau (SDL), les gestes sont des événements depuis le 29 décembre, quand les deux travaux se sont rejoints : joué sous Linux, sur un écran virtuel, et sous Wine ; jamais sous un vrai Windows, et aucun exemple ne le montre encore.
- Nœud « Propriétés » d'un élément de l'IHM (après la 0.62) : l'éditeur et les fenêtres joués dans Chromium, sous Linux, et le programme de l'exemple compilé pour Windows exécuté sous Wine. Vous l'avez essayé sous Windows le 29 décembre, avec g++ 16.1.0 ; **son aspect d'aujourd'hui, les ID et la croix de chaque ligne n'y ont pas encore tourné, et rien n'a été essayé avec MSVC.** L'ID d'un élément de la vue web changé dans son dessin est suivi par les nœuds, pas par votre feuille de style ni votre script ; changé à la main dans `vue.ihm.json`, il n'est suivi par rien, et la vérification dit les nœuds qui visent l'ancien. Les propriétés sont les réglages de la fiche d'un élément, ni plus ni moins : pas de propriété « Valeur » — la valeur se lit et s'écrit par la variable —, pas de référence de contrôle, mais l'ID d'un élément, qu'un fil peut apporter ; ce qu'un élément fait est au nœud « Méthode ». Ne se règlent pas d'ici : les réglages qui sont des listes (les zones de couleur d'un cadran, « Tracer aussi » d'un graphe, les onglets, les menus d'une barre, les colonnes d'un tableur, les branches d'un arbre) ; le rang de tabulation, la profondeur d'un graphe déroulant, le panneau ou l'onglet où est un élément, le bord d'une barre de menus, qui se lisent seulement ; la fenêtre elle-même, son titre, sa taille. Une page web écrite à la main ne reçoit aucun réglage, et l'aperçu d'une vue sans compiler ne joue pas le diagramme. Le nœud n'agit que là où l'IHM du programme montre sa cible : dans un sous-VI dont il vise la variable ou le décor, dans une bibliothèque, dans un programme sans IHM, écrire est sans effet et lire rend le réglage absent — la vérification le signale. Un réglage écrit ne revient pas dans la fiche : le programme repart d'elle à chaque lancement, et un VI exécuté « en continu » depuis sa face-avant à chaque exécution. Dans une fenêtre de bureau (SDL), les réglages écrits se voient depuis le 29 décembre, l'état et l'apparence d'un élément compris : joué sous Linux, sur un écran virtuel, et sous Wine ; jamais sous un vrai Windows, et aucun exemple ne le montre encore. L'outil d'avant ce lot dit trop récent un VI qui a ce nœud, plutôt que de l'ouvrir sans lui.
- Nœud « Méthode » d'un élément de l'IHM (après la 0.62) : l'éditeur et les fenêtres joués dans Chromium, la fenêtre de bureau à l'écran, sous Linux ; l'exemple, la fenêtre d'un faux navigateur et une fenêtre de bureau sous Wine. **Jamais dans Edge, ni sous un vrai Windows, ni avec MSVC.** Windows peut garder le clavier à la fenêtre où l'on travaille quand le programme se met au premier plan : ce refus n'a été joué que contre un faux Windows. Six méthodes, pas davantage : ni choisir une ligne d'une liste ou d'un arbre, ni dérouler un menu, ni montrer un article, ni jouer un son. « Montrer une ligne » n'est ni à un arbre, ni à un graphe. Le nœud ne rend rien : le diagramme ne sait pas quand la fenêtre a obéi. Une fenêtre de navigateur ne se met au premier plan que sous Windows, et pas quand sa page s'est ouverte dans le navigateur par défaut ; un VI exécuté dans l'éditeur n'en a pas. Une page web écrite à la main ne se vise que comme fenêtre, et l'aperçu d'une vue sans compiler ne joue pas le diagramme.
- Un élément reçu sur un fil (après la 0.62) : l'éditeur et les fenêtres joués dans Chromium, la fenêtre de bureau à l'écran, sous Linux ; l'exemple compilé pour Windows exécuté sous Wine. **Jamais dans Edge, ni sous un vrai Windows, ni avec MSVC.** Le nœud ne lit ni n'écrit la valeur de l'élément, et le diagramme n'a pas la liste des éléments de l'IHM. Un ID composé, ou lu ailleurs, ne se vérifie qu'en marche, et ne suit pas un élément qui change d'ID ; une constante le suit, sauf si elle nomme une variable globale ou un élément de la face-avant d'un autre VI que le principal, et la vérification dit alors qu'elle ne nomme plus rien. L'outil d'avant ce lot dit trop récent un VI qui a un tel nœud, plutôt que de l'ouvrir sans sa cible.
- VI de rappel d'un élément (après la 0.62) : l'éditeur et les fenêtres joués dans Chromium, sous Linux, la fenêtre de bureau à l'écran, et deux programmes compilés pour Windows exécutés sous Wine ; **jamais dans Edge, ni sous un vrai Windows, ni avec MSVC.** Un VI par événement et par élément ; la fenêtre entière n'en a pas : la touche frappée où que ce soit se reçoit par une structure d'événements. Un VI de rappel n'est appelé que pendant que le diagramme exécute l'IHM (« Exécuter l'IHM », « Traiter les événements ») : la vérification dit quand rien ne le fait. Les VI s'exécutent l'un après l'autre, dans le fil qui exécute l'IHM : un VI long retarde les gestes suivants, dont la file garde 4 096. Il ne voit pas les variables du VI principal : il écrit dans des variables globales, ou règle un élément par un nœud « Propriétés ». Une page web écrite à la main n'appelle aucun VI, et l'aperçu d'une vue sans compiler non plus. L'IHM n'appelle ni un membre de classe, ni un VI générique, surchargé ou à entrée répétable. L'outil d'avant ce lot dit trop récents un VI et une vue web dont une commande a un VI de rappel, plutôt que de les ouvrir sans lui.
- Fichiers C et C++ du projet : compilés et exécutés sous Linux, et sous Wine par l'outil compilé pour Windows ; **jamais sous un vrai Windows, ni avec MSVC.** Pas encore : les pointeurs autres que `const char*`, les `struct`, `enum` et classes de vos fichiers, les surcharges (la première déclarée est le bloc), les sous-dossiers de `code/`, un `main.cpp` écrit à la main. Filaire lit les déclarations lui-même, sans développer vos macros : une fonction déclarée par une macro ne devient pas un bloc.
- Fils détachés (0.62) : **le défaut des fils de MinGW-w64 n'a été vu que sous Wine**, avec le MinGW-w64 11 (GCC 13) de la machine des essais ; ce qu'il donne sous Windows, avec votre g++ 16.1, n'est pas connu. Filaire ne s'y expose plus pour ses propres fils. Un nœud de code C++ qui détache lui-même un fil (`std::thread(f).detach()`) y reste exposé avec un MinGW d'avant le correctif d'octobre 2026 : y préférer une tâche de Filaire, ou `join()`. Le serveur de la face-avant donne toujours un fil à chaque requête ; une réserve de fils n'a pas été faite.
- Fenêtre de l'IHM (0.62) : **la fenêtre agrandie et le plein écran n'ont été exécutés qu'avec Chromium, sous Linux.** Edge se fait demander le plein écran autrement que Chrome (`--kiosk <adresse> --edge-kiosk-type=fullscreen`) : ces options sont celles de sa documentation, jamais exécutées ici. Si Edge les refusait, la fenêtre s'ouvrirait autrement qu'annoncé, ou pas du tout — le programme le dit alors au bout d'une minute, et s'arrête, code 3. Dans le plein écran d'Edge, la page n'a peut-être pas le droit de fermer sa fenêtre : à la fin du diagramme, le programme la ferme lui-même au bout d'une seconde. Le plein écran occupe l'écran où le navigateur ouvre sa fenêtre : on ne le choisit pas. Hors du plein écran, pas de fenêtre sans croix, de taille fixe, ou qu'on ne déplace pas. À l'échelle, la disposition ne change pas : les éléments ne se réarrangent pas pour une fenêtre d'une autre forme, il reste des marges. Le menu du clic droit d'un graphe et le bandeau d'état (« Programme terminé ») gardent leur taille. Sans Edge ni Chrome, l'onglet du navigateur par défaut ne s'agrandit pas et ne passe pas en plein écran.
- IHM du programme (0.61) : **vue sous Windows une fois, chez vous.** Vos captures du 25 décembre à 17 h 46 montrent `DemoIHM` dans sa fenêtre Edge, qui tourne : c'est le seul essai sous un vrai Windows, et il ne dit rien de ce que vous n'y avez pas fait. Ici, le programme à IHM, compilé pour Windows par un MinGW-w64 croisé, s'exécute sous Wine : son serveur, sa page, ses boîtes de dialogue, sa fenêtre lancée par `CreateProcessW` avec son profil. Mais Wine n'est pas Windows, ni Edge ni Chrome n'y sont (la fenêtre y est un faux navigateur), et ce MinGW est un GCC 13. La recherche d'Edge et de Chrome dans le registre n'est exécutée que contre un faux Windows. Rien n'est compilé avec MSVC : `/SUBSYSTEM:WINDOWS /ENTRY:mainCRTStartup`, que `main.cpp` demande, n'y est pas essayé. La fenêtre est celle d'un navigateur : son icône et son nom dans la barre des tâches sont les siens ; son profil occupe quelques mégaoctets sous `%LOCALAPPDATA%\Filaire\IHM`. Une seule fenêtre, une seule zone. Fermer la fenêtre sans commande d'arrêt interrompt le diagramme là où il en est : un fichier ouvert n'est pas fermé proprement. Quand le navigateur est arrêté d'un coup, ou qu'en se fermant avec sa fenêtre il n'envoie pas l'au revoir de sa page (rare), le programme ne finit qu'une douzaine de secondes plus tard. Les boîtes de dialogue n'ont que du texte ; pas encore de sélecteur de fichier. Une page réduite dans la barre des tâches peut être mise en sommeil par le navigateur : ses valeurs reprennent quand on la rouvre, et le graphe déroulant garde ce que le programme a tracé entre-temps, dans la limite de son historique.

- Graphes (0.60) : **rien n'a été exécuté sous Windows**, pas plus que la face-avant de la 0.59. Le signal est un cluster du projet : les blocs de la famille Signal ne le prennent ni ne le rendent, on l'assemble. Un graphe déroulant trace un nombre : ni un tableau par écriture, ni un cluster ; plusieurs courbes viennent de plusieurs indicateurs. Il garde, entre deux rafraîchissements, autant d'écritures que son historique : une boucle sans attente qui en fait davantage n'en montre que les dernières. Un instant est celui de l'horloge du programme, en secondes depuis son lancement : pas une date. Pas d'échelle logarithmique ; un seul axe Y ; pas de curseurs posés, ni de mesure entre deux curseurs ; pas de graphe d'intensité, ni de graphe de booléens. Au-delà de huit courbes, les suivantes sont grises ; un nuage de plus de 20 000 points n'est dessiné qu'en partie. Le zoom et les courbes cachées ne s'enregistrent pas avec le VI. Les valeurs copiées ont le point pour séparateur décimal. Une commande n'a pas de graphe. La console ne montre que les 20 000 premiers caractères d'une ligne du programme.

- Face-avant (0.59) : **rien n'a été exécuté sous Windows.** Le serveur local du programme passe par les liaisons TCP de la 0.35, et l'outil le joint par un petit client HTTP ; ces deux branches Windows ne sont que compilées ici, contre des en-têtes factices. Avec MSVC, le programme d'un VI exécuté seul recompile tout ce qu'il lui faut, ses sous-VI compris. Le programme du projet n'a pas encore de face-avant (0.61) ; ni nœud de propriété, ni événement ; une image et un son n'y montrent que leurs dimensions et sa durée. Un seul VI s'exécute à la fois, et pas pendant que le programme du projet tourne. On ne crée pas de variable depuis la face-avant, hors celle d'un graphe. Un tableau, un dictionnaire, une matrice se règlent par leur écriture, non case par case ; un tableau de clusters ne se règle pas, et la valeur d'un cluster ne se garde pas comme valeur initiale. Une entrée et sortie que le diagramme réécrit à chaque tour ne se règle pas pendant l'exécution : son écriture suivante recouvre le réglage. Les bornes et le pas d'un élément valent pour sa saisie sur la face-avant, non pour le programme : la ligne de commande, ou le diagramme, peuvent donner une valeur au-delà. Chaque changement d'un tableau l'envoie en entier : écrit à chaque tour avec des dizaines de milliers d'éléments, il ralentit la face-avant. Un VI exécuté seul reçoit ses références non créées : un VI qui attend une liaison ou une caméra ouverte par son appelant s'arrête sur l'erreur que cela lève.

- Connexion BLE (0.58) : **rien n'a été exécuté avec un vrai appareil BLE, ni sous Windows.** La branche Linux est exécutée ici contre le faux BlueZ de la 0.54, étendu au GATT, sur un vrai bus D-Bus : des connexions refusées, lentes, déjà établies, des services jamais lus, des appareils trouvés pendant la recherche ou perdus en cours de route, des lectures et des écritures refusées avec un code ATT, des notifications par rafales jusqu'à remplir la file ; la branche Windows l'est contre un faux WinRT, écrit d'après la documentation de `Windows.Devices.Bluetooth.GenericAttributeProfile`, les IDL de Wine et les définitions de windows-rs (les identifiants des interfaces, et ceux des délégués paramétrés, calculés comme Windows les calcule). L'appairage se fait hors du programme, par le système ; seul le descripteur des notifications est écrit, aucun autre n'est lu ; le PC n'est jamais l'appareil (ni serveur GATT, ni balise). Sous Windows, le BLE passe par l'adaptateur par défaut, et les services que Windows se réserve (claviers, souris) ne paraissent pas. Le C++ généré est compilé ici par g++ et clang++, sans avertissement ; rien n'a été compilé avec MSVC.

- Structure de spécialisation (0.57) : un seul type T, celui du VI ; elle ne sert que dans un VI générique. Un cadre qu'aucun appel ne garde n'est pas vérifié : une faute n'y paraît que lorsqu'un appel le choisit. Rien n'a été compilé avec MSVC : les spécialisations explicites sont du C++17 standard, compilé ici par g++ et clang++ sans avertissement.

- Dictionnaires (0.56) : une clé est une chaîne ou un entier, ni un flottant, ni une énumération, ni un cluster. Pas de tableau ni de file d'attente de dictionnaires, pas de dictionnaire de dictionnaires : un cluster qui contient un dictionnaire en tient lieu. Seul un dictionnaire de nombres, de booléens ou de chaînes a des entrées à saisir ; les autres partent vides, et « Insérer » les remplit. Comme un tableau, le dictionnaire est recopié par le bloc qui le change : « Insérer » sur un registre à décalage recopie à chaque tour le dictionnaire entier, ce qui ne compte pas pour quelques milliers d'entrées, mais compterait pour des millions. L'ordre des clés chaînes est celui de leurs octets (UTF-8), non celui d'un dictionnaire de la langue : « Z » vient avant « a », et « é » après « z ». Les blocs JSON n'écrivent pas un dictionnaire de clés entières, et ne lisent qu'un objet dont tous les membres sont du type de ses valeurs. Rien n'a été exécuté sous Windows : le C++ généré est compilé ici par g++ et clang++, sans avertissement.

- VI génériques (0.55) : un seul type T par VI ; un calcul qui diffère selon le type passe par la structure de spécialisation (0.57). T est une valeur : ni une référence, ni une session, ni un objet. Un VI générique n'est ni le VI principal, ni un membre de classe, ni une surcharge, ni de forme variadique. Un nœud de code qui appelle un VI générique sans chevrons ne peut employer qu'un type que le projet emploie déjà : sinon, c'est l'édition des liens qui échoue, et son erreur ne revient pas sur le nœud. « Lieu de l'appel » ne connaît le fichier et la ligne d'un appel écrit en C++ qu'avec g++, clang++ et MSVC à partir de Visual Studio 2019 16.10 ; ni lui ni « Texte de l'argument » ne vont dans un membre de classe ou un VI de forme variadique. Rien de cela n'a été exécuté sous Windows : le code généré est compilé ici par g++ et clang++, sans avertissement.

- Bluetooth (0.54) : **rien n'a été exécuté avec un vrai adaptateur Bluetooth, ni sous Windows.** La branche Linux est exécutée ici contre un faux BlueZ, sur un vrai bus D-Bus (un dbus-daemon privé, qui vérifie tout ce qu'il transmet) : des adaptateurs absents, éteints, bloqués, des recherches refusées ou déjà en cours, un BlueZ ancien, des appareils qui apparaissent, des RSSI et des données qui changent ; son protocole D-Bus est comparé à `busctl` et à `dbus-monitor`. La branche Windows l'est contre une fausse API Bluetooth et un faux WinRT, écrits d'après leur documentation (les annonces sur un fil de Windows, encore après la désinscription, chaque erreur de BluetoothError, COM et ses références comptées). Le PC n'appaire pas d'appareil et n'annonce rien ; la connexion à un appareil BLE (GATT) vient avec la 0.58 (ci-dessus).

- Wi-Fi (0.53) : **rien n'a été exécuté avec une vraie carte Wi-Fi, ni sous Windows.** La branche Linux est exécutée ici contre un faux noyau, qui répond aux sockets netlink comme nl80211 (familles, interfaces, balayages déclenchés, refusés, déjà en cours, interrompus, stations), et contre le vrai noyau de la machine, qui n'a pas nl80211 ; la branche Windows, contre un faux Native Wifi écrit d'après sa documentation (les notifications de fin de balayage sur un autre fil, la localisation refusée, la radio coupée, des listes abîmées). La position par trilatération ne se fait qu'en deux dimensions. Le Wi-Fi ne se connecte ni ne se déconnecte : il se lit.

- Son (0.52) : **rien n'a été exécuté avec une vraie carte son, ni sous Windows.** Le micro et la sortie sont exécutés ici contre un faux WASAPI, écrit d'après sa documentation (les formats du mélange de Windows, flottants, 16 bits, 24 bits dans 32 sur six voies ; les paquets silencieux ; une sortie débranchée en route ; les refus, et COM, ses références comptées et sa mémoire), contre un faux ALSA (les deux formats, un débordement rattrapé, une sortie débranchée, les refus), et contre le périphérique « null » du vrai ALSA. Le WAV est relu par scipy, le module `wave` de Python et FFmpeg, et ceux qu'ils écrivent le sont par Filaire ; 800 000 WAV abîmés au hasard se lisent sous ASan et UBSan sans rien lire ni écrire hors de leurs tampons. Reste à constater chez vous que `DemoSon` joue sa mélodie et enregistre votre micro, que Windows en demande l'accès la première fois, et ce que donnent un casque Bluetooth ou une sortie HDMI. Pas de MP3 ni d'autre format compressé ; pas d'enregistrement en continu, sans trou entre ses morceaux (« Enregistrer un son » rend la main à la fin de chaque durée) ; un seul son joué à la fois ; ni le volume du système, ni la latence réglable. Le son joué sans attendre passe par un fil d'exécution : un programme qui finit l'arrête.

- Caméra et vidéo (0.51) : **rien n'a été exécuté avec une vraie caméra, ni sous Windows.** La caméra est exécutée ici contre de fausses caméras V4L2 (des nœuds de métadonnées, un pilote ancien, des tailles discrètes ou pas à pas, les neuf formats lus, comparés à OpenCV, une caméra débranchée en route) et contre un faux Media Foundation, écrit d'après sa documentation (les types natifs, la conversion en RGB32, les tampons 2D et contigus, de haut en bas ou de bas en haut, une caméra qui se tait, préemptée ou qui change de taille ; COM et ses références comptées). L'AVI est relu par FFmpeg et OpenCV, et ceux qu'ils écrivent le sont par Filaire ; 800 000 AVI abîmés au hasard se lisent sous ASan et UBSan sans rien lire ni écrire hors de leurs tampons. Reste à constater chez vous que `DemoVideo` filme votre webcam, que Windows en demande l'accès la première fois, et qu'un MP4 se lit. Pas d'écriture en MP4 (H.264) ; ni l'exposition, ni la mise au point, ni la balance des blancs d'une caméra ; pas de caméras synchronisées. Hors de Windows, seul l'AVI en MJPEG ou non compressé se lit. Une caméra sous Linux doit offrir le flux (streaming) : celles qui ne se lisent que par `read()` ne sont pas listées. Les noms de caméras se cherchent sans la casse des seules lettres sans accent.

- Image (0.50) : **rien n'a été exécuté sous Windows.** Les formats et les traitements, eux, ne dépendent pas du système : ils sont comparés ici à zlib, à PIL (et donc à libpng et à libjpeg) et à numpy, sur des milliers d'images de toutes les sortes, et des fichiers abîmés au hasard se décodent sous ASan et UBSan sans rien lire ni écrire hors de leurs tampons. La capture et la visionneuse sont compilées par g++ et clang++ sans avertissement contre des en-têtes factices, et exécutées contre un faux Windows écrit d'après la documentation de GDI, de `PrintWindow`, de `DwmGetWindowAttribute` et de `ShellExecuteEx`. Reste à constater chez vous que `DemoImage` s'y compile, que la capture montre bien l'écran (deux écrans, une échelle de 125 % ou 150 %), et que Photos s'ouvre. Ni GIF, ni TIFF, ni WebP (la caméra et la vidéo sont venues en 0.51, le son en 0.52) ; pas de texte écrit sur une image, pas de tableau d'images. Un JPEG en codage arithmétique, sans perte ou hiérarchique, ou de 12 bits par composante, ne se lit pas ; un PNG garde 8 bits par composante (un PNG de 16 bits est réduit à 8). Une fenêtre que dessine la carte graphique (un navigateur, une application du Store) ne se capture que depuis Windows 8.1 ; sous Windows 7, elle reste noire. Une image d'un milliard d'octets au plus (268 millions de pixels).
- Bibliothèques (0.49) : **rien n'a été exécuté sous Windows.** Le chargement est exécuté ici contre le chargeur de Linux (`dlopen`), avec une bibliothèque d'essai compilée pour l'occasion et avec la bibliothèque C du système ; sa branche Windows, compilée par g++ et clang++ sans avertissement contre des en-têtes factices, l'est contre un faux Windows écrit d'après la documentation de `LoadLibraryW`, `LoadLibraryExW` et `GetProcAddress` (l'ordre de recherche, les codes d'erreur, leurs textes en français, les pages de codes). Reste à constater chez vous que `DemoDll` s'y compile et que `msvcrt.dll` y répond. Pas de fonction de rappel : un pointeur de fonction se passe comme une adresse, 0 pour aucune ; pas d'arguments variables (`printf`), pas de `union`, de champ de bits, de tableau à deux dimensions dans une `struct` (une fonction qui en passe une par adresse la reçoit comme une adresse), pas de convention `vectorcall` ni `thiscall` (les méthodes d'une classe C++). Une fonction qui rend une chaîne qu'elle a allouée ne la libère pas : la DLL a sa fonction pour cela, que l'adresse (« Forme » du résultat) permet d'appeler. Un tampon de sortie a la taille réglée : une chaîne plus longue est coupée par la DLL. Dans l'en-tête, `sizeof` ne s'évalue pas dans un `#if`, et un `#include` ne lit que les en-têtes du dossier `dll/` (`<windows.h>` et les en-têtes du C sont connus autrement). Une convention d'appel ne compte qu'en 32 bits, jamais essayé. Sous macOS, le fichier de la DLL ne se donne pas encore sur la page.
- Système (0.48) : **rien n'a été exécuté sous Windows.** La branche Windows est compilée par g++ et clang++, sans avertissement, contre des en-têtes factices, et exécutée contre un faux Windows écrit d'après la documentation de ses fonctions : le registre, les noms des touches dans une disposition AZERTY, la saisie simulée et son ordre, les fenêtres, ce que Windows fait « un peu plus tard », le premier plan et ses refus. Reste à constater chez vous : que `DemoSysteme` s'y compile, que les fenêtres listées sont bien celles de la barre des tâches, et que le Bloc-notes reçoit le texte. L'écran, le clavier, la souris et les fenêtres ne se lisent que sous Windows : ni X11 ni Wayland sous Linux. L'écran est le principal : pas la place de chaque écran. Un caractère qu'aucune touche ne donne (« ☃ ») ne s'appuie pas, il se tape. « Taper un texte » envoie des caractères, que certains jeux et bureaux à distance ne lisent pas. La place d'une fenêtre comprend ses bords, invisibles sous Windows 10 et 11. Une fenêtre se désigne par la poignée que lui donne Windows, qui peut resservir, longtemps après sa fermeture, à une autre fenêtre. Pas de presse-papiers (la capture de l'écran et des fenêtres est venue avec la famille Image, en 0.50) ; pas d'action sur un contrôle d'une fenêtre, un bouton d'une boîte de dialogue : un clic à sa place en tient lieu.
- Classes (0.41) : les accesseurs (0.42) se reconnaissent à leur nom, dans les deux langues prévues : un getter nommé autrement (`valeurDuGain`) n'en est pas un, et une méthode qui en a le nom et les broches en est un, quoi qu'elle fasse. Une ligne de « Propriétés » n'atteint pas le champ d'un attribut cluster (`bornes.min`), comme le fait « Désassembler » ; « Désassembler » et « Assembler » ne passent pas par les accesseurs. Les cases de la carte (0.43) créent des accesseurs nommés `get_` et `set_` ; un accesseur écrit autrement les coche, mais ne suit un renommage que si son nom finit par celui de l'attribut. Un objet n'entre ni dans un tableau, ni dans un cluster, ni dans une file d'attente ; un attribut n'est pas une référence de la famille Synchronisation, ni une liaison. Un membre n'a pas d'entrée ni de sortie répétable ; une méthode ne s'appelle pas elle-même, directement ou non, comme un sous-VI. Avec des tâches, les attributs de tous les objets partagent le verrou des variables partagées, et un appel de méthode n'est pas protégé de bout en bout : une section exclusive le fait. Une erreur du destructeur, quand l'objet disparaît seul, n'est qu'écrite sur la sortie d'erreur. Deux objets qui se désignent l'un l'autre restent en mémoire jusqu'à « Détruire ». Rien de cela n'a été exécuté sous Windows : le code généré est compilé ici par g++ et clang++, sans avertissement.
- Héritage et interfaces (0.44) : une classe a une seule classe de base ; une interface n'hérite pas d'une autre interface, et n'a ni attribut ni constructeur. Pas d'héritage privé ou protégé. Une redéfinition garde les entrées et les sorties de la méthode de la base, du même type ; une méthode virtuelle n'a pas la forme « modèle » d'une entrée répétable. « Méthode parente » exécute le membre de même nom de l'ancêtre le plus proche qui en a un, pas celui d'un ancêtre choisi. Un objet ne se convertit pas vers une classe dérivée, ni d'une interface vers une autre : pour savoir ce qu'est un objet, une méthode virtuelle le dit. Le constructeur d'une base qui a des entrées s'exécute par « Méthode parente », posé une fois, hors de toute structure. Une classe ne reprend pas parmi ses interfaces une interface que sa base implémente déjà (0.45). Rien de cela n'a été exécuté sous Windows : le code généré est compilé ici par g++ et clang++, sans avertissement.
- Surcharge (0.45) : deux surcharges diffèrent par leurs entrées, non par leurs seules sorties ; aucune ne prend la liste variable du C ni le modèle variadique. Le C++ généré n'a pas de paramètre par défaut : un appel passe toutes les entrées de sa surcharge, câblées ou non. Le nom d'une fonction surchargée se change surcharge par surcharge. Une classe dérivée qui ajoute la surcharge d'une méthode dont la base a une surcharge privée est refusée : le C++ ne rend pas visibles les unes sans les autres. Rien de cela n'a été exécuté sous Windows : le code généré est compilé ici par g++ et clang++, sans avertissement.
- Membres de classe (0.47) : une classe à instance unique crée son objet à son premier usage, jamais au démarrage du programme, et son constructeur ne reçoit rien ; une méthode ne peut pas être finale ; un attribut de classe n'a pas d'accesseur, ni de case « Getter et setter ». Avec des tâches, un attribut de classe se protège comme une globale : chaque lecture et chaque écriture sous le verrou des variables partagées, et une section exclusive pour un calcul qui le lit puis l'écrit. L'instance unique est détruite à la fin du programme, après la sortie du VI principal, comme les objets que désignent des variables globales. Rien de cela n'a été exécuté sous Windows : le code généré est compilé ici par g++ et clang++, sans avertissement.
- Opérateurs (0.46) : `+`, `-`, `*`, `/`, `==` et `<` seulement : ni `%`, ni les opérateurs de bits, ni l'indexation, ni `<<` vers « Afficher », qui écrit d'un objet « Vecteur n° 3 » (la méthode « texte » de DemoOperateurs en tient lieu). L'objet est à gauche : `2 × v` ne s'écrit pas. Un opérateur rend une valeur ou un objet neuf : pas de `+=` qui changerait l'objet en place. Un objet n'entre pas dans un tableau : « Max et min », un tri, ne passent pas par `<`. Rien de cela n'a été exécuté sous Windows : le code généré est compilé ici par g++ et clang++, sans avertissement.
- Le champ d'un champ (0.40) : un chemin ne traverse que des clusters ; le champ d'un élément de tableau (`mesures[2].valeur`) ne se désigne pas, le tableau s'indexe d'abord. « Assembler » ne montre pas à la fois un champ et l'un de ses sous-champs. Rien de cela n'a été exécuté sous Windows : le code généré est compilé ici par g++ et clang++, sans avertissement.
- Nombres (0.39) : pas de complexe ni de matrice en simple précision ; « Diviser », les racines, les logarithmes, la trigonométrie et les arrondis calculent en double, et rendent un `DBL` ; les fichiers INI et JSON et les formats restent en `I32` et en `DBL`, un entier plus large s'y convertit d'abord, à la main ou avec son point ; « Octets en entier », « Entier en octets », « Entier en chaîne » et « Chaîne en entier » restent sur 32 bits. Avec un `U64`, un entier signé perd son signe, faute de type plus large. Un entier de 64 bits au-delà de 2⁵³ s'écrit en chaîne de chiffres dans les fichiers du projet, ce qu'un outil tiers qui les lirait doit savoir. L'option `-fwrapv` n'existe pas chez MSVC : un entier signé qui déborde y donne ce que donne le processeur, sans garantie du compilateur. La règle des deux types (un signé avec un non signé de même taille donne le signé au-dessus) n'est pas celle du C ni de LabVIEW : un diagramme recopié d'eux peut différer là où un calcul comptait sur le non signé.
- Énumérations (0.39) : une valeur est un entier de 32 bits signé, et l'énumération n'a pas d'autre taille ; pas d'énumération qui en étend une autre, ni de valeurs combinées en drapeaux (les blocs de bits prennent son entier, pas l'énumération) ; un cas de condition ne se donne pas par intervalle. Une énumération ne se lit ni ne s'écrit telle quelle dans un fichier INI ou JSON. Le nom d'une valeur se compare exactement, majuscules et accents compris, par « Vers l'énumération » comme sur la ligne de commande. La liste d'une constante est celle du projet affiché : un VI recopié dans un projet qui n'a pas l'énumération la montre par « ? ».
- Clusters (0.38) : pas de constante cluster, un « Assembler » en tient lieu ; une variable, une globale ou une entrée de type cluster n'a pas de valeur initiale à elle, elle prend celles des champs du type, et un tableau de clusters part vide ; une entrée cluster du VI principal ne se lit pas sur la ligne de commande. Un champ est une valeur, pas une référence (file d'attente, verrou, liaison, session). Un cluster ne se lit ni ne s'écrit d'un coup dans un fichier INI ou JSON, et n'entre pas dans un calcul : il se désassemble. Il n'a pas d'ordre : ni tri, ni « Supérieur ? ». Un bloc écrit en C++ (dossier `blocs`) ne peut pas déclarer une broche d'un type du projet ; un nœud de code C++ le peut. « Désassembler » ne s'applique pas d'un coup à un tableau de clusters : une boucle au tunnel indexé le parcourt. Rien de cela n'a été exécuté sous Windows : le code généré est compilé ici par g++ et clang++, sans avertissement.
- SSH (0.37) : **rien n'a été exécuté ici avec un vrai ssh.** Sous Windows, l'essai est le vôtre (15 décembre) : sans défaut rapporté, le mode par mot de passe restant à confirmer. La machine où Filaire est écrit n'a ni client ni serveur OpenSSH. Les blocs sont vérifiés contre un faux client, écrit d'après la documentation d'OpenSSH : il lit sa ligne de commande comme `ssh` et `scp`, demande le mot de passe comme eux, et exécute la commande sur place ; les branches propres à Windows le sont contre des doublures. Reste à constater chez vous : que `ssh.exe` accepte ces options, que le mot de passe lui parvient (il reçoit le chemin de l'exécutable, qui peut contenir des espaces), et que ses messages d'erreur sont reconnus. Si un bloc échoue, son message contient ce que ssh a répondu : c'est ce qu'il faut rapporter. Le mot de passe demande OpenSSH 8.4, ou 8.6 sous Windows, et ne suffit pas à un compte à double authentification. Une connexion par bloc : rien n'est tenu ouvert d'un bloc au suivant, ce qui coûte une poignée de main à chaque fois. Passé son délai, ou dans une tâche arrêtée, c'est ssh qui est arrêté : la commande peut continuer sur l'hôte tant qu'elle n'écrit rien. Une commande qui rend elle-même le code 255 passe pour une connexion qui a échoué. Pas de pseudo-terminal : `sudo` ne peut pas demander son mot de passe, et un programme distant peut retenir ce qu'il écrit. Ni redirection de port, ni blocs SFTP (lister un dossier distant se fait par une commande). Avec un `scp` antérieur à OpenSSH 9.0, un chemin distant ne contient pas d'espace. Le mot de passe d'une connexion vit en clair dans la mémoire du programme, et dans l'environnement du processus ssh le temps de la connexion : votre compte peut le lire, pas les autres.
- Web (0.36) : **rien n'a été exécuté sous Windows.** La branche WinHTTP est compilée, et exécutée contre un faux WinHTTP écrit d'après sa documentation, qui fait de vraies requêtes à un serveur d'essai ; les en-têtes de Windows eux-mêmes n'ont pas pu servir : une erreur de compilation du premier projet web, sous Windows, est possible, et se signale. Sous Linux, tout est vérifié avec la libcurl du système, en HTTP et en HTTPS, contre un serveur d'essai sur l'interface locale ; rien contre un serveur d'Internet, ni à travers un proxy d'entreprise. Sous Windows, une requête en attente dans une tâche priée de s'arrêter n'est abandonnée que lorsque le serveur donne signe de vie, ou à son délai : donnez un délai court aux requêtes d'une tâche que l'on veut arrêter vite. Les identifiants sont ceux de l'authentification « Basic » (ni Digest, ni NTLM) ; pas de certificat client ; pas de WebSocket ni de flux d'événements ; une réponse lue en mémoire ne dépasse pas 64 Mo. Le serveur parle HTTP en clair, sans HTTPS ni mot de passe, et rend les requêtes une à une au diagramme. Une session, un serveur ou une requête ne passent pas par un bloc générique (pas de tableau de sessions).
- « Lancer avec des arguments » (0.36) : sa branche Windows (la ligne de commande recomposée d'après les règles de la bibliothèque C de Microsoft, `CreateProcessW` sans interpréteur) est exécutée contre des doublures, jamais sous Windows ; un fichier `.bat` ou `.cmd` y est refusé.
- Liaisons (0.35) : sous Windows, l'exemple DemoLiaisons s'exécute correctement (essai du 15 décembre : un programme lancé, et TCP entre une tâche et le diagramme) ; le port série, les pipes nommés et l'UDP n'y ont pas été essayés, et rien ne l'a été sur un vrai port série. Sous Linux, tout est vérifié contre le système lui-même (TCP et UDP sur l'interface locale, pipes nommés, programmes lancés, port série par un pseudo-terminal). La branche Windows du port série, des pipes nommés et des programmes lancés est compilée et exécutée contre des doublures des fonctions de Windows, écrites d'après leur documentation ; celle des sockets n'y est que compilée. UDP : IPv4 seulement. Pas de chiffrement sur une liaison : HTTPS passe par la famille Web (0.36), et SSH par son groupe (0.37). Pas de pseudo-terminal : un programme lancé voit un pipe, pas une console, et peut retenir ce qu'il écrit. Un pipe nommé sous Linux et macOS est une socket locale, pas une FIFO : une FIFO créée par un autre programme ne s'ouvre pas par « Ouvrir un pipe nommé ». Les débits d'un port série sont ceux que le système connaît (sous Linux, les débits non standard ne sont pas offerts). Une liaison ne passe pas par un bloc générique (pas de tableau de liaisons).
- Compilation fichier par fichier (0.35) : les inclusions suivies sont celles des fichiers du projet (`#include "…"`) ; un en-tête rangé hors du projet, ou une mise à jour du compilateur qui garderait son chemin et son numéro de version, ne font rien recompiler (`--rebuild`). Le premier source d'un projet neuf n'est pas plus rapide à compiler : le gain vient des cœurs, puis de ce qui n'est pas refait. Avec MSVC, pas d'objets gardés ; cette voie (`cl /MP`) n'a jamais été exécutée.
- Instruments (0.30) : rien n'a encore été essayé sur un vrai instrument, ni sous Windows, ni avec un vrai VISA ; la liaison est vérifiée ici contre un instrument simulé en TCP, un pseudo-terminal pour le port série, des doublures des fonctions de Windows et une bibliothèque VISA factice. Les profils intégrés sont relus sur la documentation des constructeurs, pas sur les instruments ; le format de la fréquence du FY6900 dépend de son micrologiciel (deux variantes, à vérifier). VISA doit être de la même architecture que le programme : un Filaire ou un programme compilés pour Windows ARM64 ne chargent pas un VISA x64. Une réponse plus en retard que deux fois le délai de la session peut encore passer pour celle de la question suivante : allongez le délai, ou « Vider l'entrée » avant de reprendre. Pas encore d'écriture de bloc binaire (une forme d'onde à charger dans un générateur), ni d'événements (SRQ), de lecture d'octet d'état ou de déclenchement GPIB, ni d'USBTMC sans VISA. La console tient une session à la fois.

- Calcul sur des tableaux : les blocs de la famille Numérique, « Pas un nombre ? », « Nombre fini ? », les blocs booléens et « Égal élément par élément ? » ; pas les bits, et pas encore de « Supérieur ? » élément par élément (les comparaisons d'ordre comparent les tableaux en entier). Les tableaux câblés sur un même bloc ont le même nombre de dimensions ; leurs tailles peuvent différer, le résultat prend celle du plus court, sans le signaler.
- Entrée et sortie répétables : une de chaque par VI, toujours les dernières de l'appel, de 1 à 16 exemplaires, tous du même type ; ensemble, elles ont le même nombre d'exemplaires. Sous la forme tableau, un VI qui n'a qu'une sortie répétable ne sait pas combien de sorties l'appel montre. La liste variable du C ne transmet que des entiers, des flottants et des booléens ; le VI principal garde la forme tableau ; sous le modèle variadique, une sortie répétable qui va avec l'entrée reste un tableau.
- Registre sur une variable : sur une variable du VI ou une globale qui n'est pas une constante ; il n'a pas de valeur initiale. La fiche d'un fil ne montre pas encore la valeur qu'il porte pendant l'exécution (les sondes sont à l'étape 12), et son C++ demande un VI sans erreur.
- Nombres complexes : en double précision seulement (pas de complexe en simple précision) ; pas de constante tableau de complexes (une variable ou « Construire un tableau » en tiennent lieu) ; une entrée complexe du VI principal garde sa valeur initiale, elle ne se donne pas sur la ligne de commande ; ni l'algèbre, ni les bits, ni la saisie au clavier ne connaissent les complexes. Les fonctions prennent la détermination principale, et une valeur posée sur une coupure (un réel négatif pour la racine carrée) suit le signe de sa partie imaginaire, comme le C++.
- Algèbre : des flottants seulement (un tableau d'entiers est converti) ; pas de matrice de complexes ni d'entiers, pas de tableau de matrices ; une matrice se recopie d'un bloc à l'autre comme un tableau ; la résolution d'un système demande une matrice carrée (pas de moindres carrés) ; ni valeurs propres, ni décompositions. Une erreur levée par un opérateur (`A + B`) ne dit pas de quel bloc elle vient, seulement l'opération et les dimensions. Une entrée matrice du VI principal garde sa valeur initiale : elle ne se donne pas sur la ligne de commande.
- Propriétés et méthodes : pour les matrices et les complexes seulement ; pas encore pour les chaînes ni les tableaux. Une propriété se lit, elle ne s'écrit pas. Une classe du projet a ses propres nœuds, « Méthode » et « Propriétés » (0.42), dont les lignes s'écrivent aussi.
- Valeurs attendues : elles se suivent par les fils et les tunnels d'entrée, pas à travers une variable, un registre à décalage, un passage de séquence ni un bloc qui transforme la valeur. Seules les constantes simples (chaîne, entier, flottant) et celle d'une énumération (0.39) ont une liste ; le panneau des propriétés ne la montre pas. Une chaîne de plusieurs lignes se modifie dans son champ habituel.
- Application : la fenêtre est celle d'Edge ou de Chrome en mode application ; leurs raccourcis y restent actifs (Ctrl+W la ferme, Ctrl+N ouvre une fenêtre du navigateur), et le profil propre à Filaire, `%LOCALAPPDATA%\Filaire\Fenetre`, retient la taille et la place de la fenêtre. Filaire s'arrête quand la dernière page de l'éditeur se ferme : ouvert aussi dans un onglet, il faut fermer les deux. Un navigateur arrêté de force, sans pouvoir prévenir, arrête Filaire une quarantaine de secondes plus tard, et une page muette pendant cinq minutes compte pour fermée. Sans Edge ni Chrome, l'éditeur s'ouvre dans le navigateur par défaut, et Filaire s'arrête de même quand son onglet se ferme. Hors de Windows, `filaire` garde sa console sauf avec `--app`.
- Câbler au clic : les points d'ancrage valent pour un fil qui va d'une broche à l'autre dans un même cadre ; un fil qui franchit le bord d'une structure (et y gagne des tunnels) se trace seul, tronçon par tronçon. Un fil ancré ne traverse pas les structures d'un geste. Un fil qui se branche sur un autre suit son tracé du moment depuis la source : si l'autre fil change de tracé ensuite, les deux se séparent. Une source posée sur un fil reprend tous les fils de la même sortie qui passent par le point cliqué : pour n'en reprendre qu'un, visez-le après l'endroit où il se sépare des autres.
- Entrée et sortie d'un VI : l'appel donne au sous-VI une copie de ce que reçoit la broche de gauche, qu'il modifie sur place ; un tableau est donc recopié à chaque appel, comme d'un bloc à l'autre. La valeur ne revient à une variable de l'appelant que par un fil, de la broche de droite à une écriture.
- Blocs à exemplaires : leurs exemplaires s'ajoutent et se retirent par le bas, comme les entrées d'Additionner. Un exemplaire non câblé suit le précédent d'un pas fixe ou d'une longueur : pas d'autre règle. Un bloc à plusieurs sorties, comme « Remplacer » d'une chaîne, qui rend aussi le nombre de remplacements, n'a pas d'exemplaires. La sortie d'« Indexer un tableau », de « Sous-tableau », de « Rechercher un élément », de « Sous-chaîne », de « Code d'un caractère », de « Tester un bit » et d'« Extraire un champ » se range désormais en face de son indice, de son élément ou de sa position : dans un diagramme existant, elle descend d'une ligne, et ses fils suivent.
- Chaînes : positions et longueurs comptent les caractères Unicode, pas ce que l'œil voit : un « é » écrit en deux temps (un e suivi de l'accent combinant, ce que font certains systèmes) en compte deux. Majuscules et minuscules suivent une correspondance simple, caractère pour caractère, des alphabets latin, grec et cyrillique : « ß » reste « ß », « Σ » devient toujours « σ ». Pas encore d'expressions régulières ; « Remplacer » remplace toutes les occurrences.
- Fichiers INI (0.31) : une valeur tient sur une ligne, sans suite par `\` ; un `;` ou un `#` après une valeur en fait partie, comme sous Windows (un commentaire n'occupe que sa ligne). Pas de tableau : une liste se lit en texte, puis se découpe (« Découper une chaîne »). Chaque bloc relit le fichier et l'écriture le réécrit en entier : deux programmes, ou deux tâches, qui écrivent le même fichier en même temps peuvent perdre une écriture. Majuscules et minuscules se confondent comme dans « Minuscules » (latin, grec, cyrillique). Un fichier en ASCII pur est tenu pour de l'UTF-8 : un accent qu'on y écrit l'est en UTF-8, ce que lit mal un programme qui attend du Windows-1252.
- Fichiers JSON (0.32) : le JSON de la norme seulement : un fichier qui a des commentaires ou des virgules finales, comme ceux de VS Code, est refusé, avec la ligne et la colonne de la faute. Une valeur se lit dans un des quatre types de base ou dans un tableau d'une ou deux dimensions : un objet se lit membre par membre, ou en texte JSON, en attendant les clusters (étape 4). Un nombre se lit en double précision (un entier au-delà de 2⁵³ perd ses derniers chiffres), un entier sur 32 bits. 512 niveaux d'imbrication au plus. À l'écriture, un caractère hors de l'ASCII reste tel quel, en UTF-8, sans échappement `\u` ; un fichier en ASCII pur est tenu pour de l'UTF-8. « Mettre en forme » écrit une espace après chaque « : » et garde l'ordre des membres. Comme pour les fichiers INI, chaque bloc relit le fichier et l'écriture le récrit en entier : deux programmes, ou deux tâches, qui écrivent le même fichier en même temps peuvent perdre une écriture.
- Fichiers : un fichier se lit et s'écrit d'un coup, en entier ; pas encore de fichier ouvert que l'on lit ou complète morceau par morceau, ni de fichier binaire. Un fichier qui n'est pas de l'UTF-8 valide est lu tout entier comme du Windows-1252, y compris un fichier UTF-8 abîmé d'un seul octet. Les fins de ligne écrites sont des `\n`. « Lister un dossier » ne descend pas dans les sous-dossiers, et trie dans l'ordre alphabétique simple (`mesure10` avant `mesure2`). Une copie ne garde ni la date ni les attributs du fichier. Sous Windows, les chemins passent par `_wfopen` et `GetModuleFileNameW`, vérifiés ici contre des doublures de ces fonctions, pas encore sous Windows.
- Date et heure : l'heure locale est celle de la machine, sans fuseau au choix ni date écrite en UTC ; sous Windows, rien avant 1970.
- Bits : sur les huit types d'entiers depuis la 0.39, sauf « Octets en entier » et « Entier en octets », sur 32 bits. Un fil ne porte pas la base d'affichage d'un entier : « Afficher » écrit en décimal, « Entier en chaîne » dans la base voulue.
- Sous-VI à partir d'une sélection : les blocs doivent être dans le même cadre (le diagramme du VI, ou un cadre d'une structure). Le sous-VI reçoit et rend des valeurs : ce qu'il écrit dans une variable du VI n'y arrive qu'à la fin de l'appel, ce que l'éditeur annonce quand une erreur pourrait l'interrompre. Annuler remet les blocs en place, mais ne supprime pas le VI créé. Les messages qui suivent la création passent au bout de quelques dizaines de secondes : les repères d'ordre restent, eux, affichés.
- Nœud de code C++ : l'éditeur (0.31) colore et contrôle le texte sans le compiler. La complétion ne connaît pas les variables que le texte déclare, ni les membres d'un objet (`v.size()`), ni d'autres fonctions de la bibliothèque standard que les plus courantes (mathématiques, algorithmes, chaînes, entrées et sorties du C) ; ses contrôles ne connaissent pas les types : une faute de type se voit à la compilation, sur sa ligne. Le texte n'a pas d'annulation propre une fois validé, c'est celle du diagramme qui le rend. Ses broches ont les quatre types de base et leurs tableaux. Une entrée ne peut pas rester libre. Le texte ne voit pas les variables du VI ni celles du projet : câblez-les. Une directive du préprocesseur autre que `#include` suspend la vérification des accolades.
- Erreurs du compilateur : la ligne du texte est donnée pour un nœud de code ; pour un autre bloc, c'est le bloc entier. Une erreur que le compilateur signale sans emplacement (une option refusée, un fichier introuvable) ne se lit que dans la console. Les messages sont ceux du compilateur, dans sa langue. La lecture de ceux de MSVC n'a pas été éprouvée sur un vrai MSVC.
- Un fil ne traverse d'un geste que les structures posées dans le même cadre que ses deux broches : celles qui se trouvent à l'intérieur d'une structure traversée sont croisées sans être câblées, et le menu du fil les ajoute une à une. Le geste demande une source à gauche de la structure et une destination à sa droite. Rien ne fait ressortir d'un coup un fil d'une structure qu'il traverse : supprimez ses trois tronçons, ou annulez. Dans une séquence à plat, le fil qui traverse passe sur les blocs des cadres qu'il survole.
- Saisie au clavier : une demande lit une ligne entière ; il n'y a ni saisie d'une touche sans Entrée, ni mot de passe masqué, ni délai d'attente. Sous Windows, `filaire run` ne transmet pas la saisie (l'éditeur et l'exécutable lancé à la main le font). Dans une vraie fenêtre de commandes, la saisie est lue en UTF-8 : les accents saisis sont bien lus dans le Terminal Windows, celui que Windows 11 ouvre par défaut ; dans l'ancienne console de Windows, ils peuvent être perdus, les lettres sans accent et les chiffres ne l'étant jamais.
- Commandes du système : le programme attend la fin de la commande, sans délai maximal ni moyen de l'interrompre autrement qu'en arrêtant le programme. « Exécuter une commande » garde toute la sortie en mémoire. Sous Windows, ces deux blocs passent par `_wpopen` et `_wsystem`, précédés de `chcp 65001` pour que les accents de la sortie soient lus tels quels. « Exécuter une commande » y a été compilé et exécuté avec MinGW-w64 ; les accents de sa sortie et « Lancer une commande » restent à constater, et ne sont vérifiés ici que contre des doublures de ces fonctions.
- La console de l'éditeur ne s'efface pas depuis le programme, et n'interprète pas les couleurs ni les déplacements de curseur.
- Mathématiques : les opérations gardent le type de leurs entrées (0.39) ; les fonctions calculent en `DBL`, et les complexes sont des `CDB`.
- Le menu de pose montre les sous-groupes d'une famille d'un seul tenant : pas de sous-menus emboîtés, ni de blocs favoris à épingler. Les derniers blocs posés et le choix de la présentation sont retenus par le navigateur, pas par le workspace : ils ne suivent pas d'un poste à l'autre. Sous 890 px de large environ, la plaque d'une grande famille recouvre les tuiles au lieu de s'ouvrir à côté, et ne s'ouvre qu'au clic.
- Les entrées d'un bloc s'ajoutent et se retirent par le bas : on n'en insère pas une au milieu. « Ou exclusif », « Non-ou exclusif » et les comparaisons gardent leurs entrées fixes. « Afficher » étiré sépare ses valeurs d'une espace, sans autre choix ; le bloc « Formater » (0.24) composera une ligne à la manière de `printf`.
- Le dessin en portes logiques vaut pour tout le workspace : il ne se règle pas bloc par bloc, et la palette garde les pastilles.
- Formats : le format est une propriété du nœud, pas une entrée ; il ne se calcule donc pas pendant l'exécution (« Formater un nombre » prend, lui, ses décimales sur une entrée). `%s` attend une chaîne : un nombre s'écrit par `%d`, `%f` ou `%g`, un booléen par « Afficher ». La largeur et la précision de `%s` comptent des octets, comme en C, et non des caractères (« Compléter » compte, lui, des caractères). « Lire selon un format » lit les nombres avec un point, et son jeu `%[…]` compare des octets : un caractère accentué ne s'y écrit pas.
- Macros : une condition calcule sur des entiers, comme le préprocesseur ; une macro qui vaut un flottant ou une chaîne ne s'y emploie pas, et les opérateurs de bits (`&`, `|`, `<<`…) et `?:` n'y sont pas encore. Une macro du VI n'est vue que de lui : un sous-VI ne voit que celles du projet. Les macros ne se donnent pas encore sur la ligne de commande ni par projet de build (`-DNOM`) : pour changer de configuration, on coche ou décoche une macro sur sa page. Une désactivation selon une condition se vérifie dans ses deux cadres, quelle que soit la condition ; le code de son cadre écarté est compilé par le compilateur seulement quand la condition le retient. Un sous-VI tiré d'une sélection ne reprend pas les macros du VI d'où il vient.
- Macros-fonctions et directives (0.28) : les pages des macros n'ont ni `#include`, ni `#pragma`, ni `#line`, ni `#warning`. L'analyse ne connaît pas les macros d'un compilateur (`__GNUC__`, `_MSC_VER`, `__clang__`) : une condition qui les teste les voit non définies, pour le hachurage et la colonne « Compilée » ; le compilateur, lui, les connaît. `_WIN32`, `__linux__` et `__APPLE__` sont ceux du système où tourne Filaire. La vérification du projet ne lit, dans le corps d'une macro-fonction, que `#`, `##`, `__VA_ARGS__` et `__VA_OPT__` ; l'éditeur (0.31) y signale aussi, sans bloquer, les parenthèses et les pièges, mais une autre faute ne se voit qu'à la compilation de son emploi, sur le nœud de code ou le bloc qui l'appelle. L'essai d'une macro-fonction suit les directives telles que la dernière vérification du projet les a lues : une directive qu'on vient d'ajouter compte dès la vérification suivante. « Appeler une macro » passe des valeurs : une macro qui écrit dans son argument (`ECHANGER(a, b)`) ne s'emploie que dans un nœud de code. L'éditeur dessine ses broches d'après la dernière définition écrite de la macro ; l'analyse, qui lit les directives, dit si les deux modes ne s'accordent pas.
- Analyse : les champs sont à deux dimensions ; le gradient, la divergence et le rotationnel d'un champ à trois dimensions viendront à la demande. Les blocs calculent sur des mesures, pas sur des formules : dériver ou intégrer une fonction, ou en chercher un zéro, demande de passer un VI en paramètre, ce qui viendra avec les références (étape 3). Hors de sa courbe, « Interpoler » rend la valeur du bout, sans prolonger. L'ajustement exponentiel se fait sur ln y, ce qui donne plus de poids aux petites valeurs ; un ajustement non linéaire quelconque (Levenberg-Marquardt) n'y est pas.
- Signal : un signal est un tableau, sa fréquence d'échantillonnage une entrée de chaque bloc ; pas encore de type « forme d'onde » qui porte l'instant du premier échantillon et le pas avec les valeurs, ni de graphe pour le voir (étape 6). Les filtres sont ceux de Butterworth, sans Tchebychev, Bessel ni filtre elliptique, et ils partent du repos à chaque appel : un signal découpé en blocs successifs, dans une boucle, ne se filtre pas d'un bloc au suivant sans discontinuité. La fréquence dominante mesure une seule sinusoïde, sans sa phase ni les harmoniques d'une distorsion. Pas de spectre de puissance, de densité spectrale ni de spectrogramme ; la transformée de Fourier n'a pas de forme réservée aux signaux réels, qui irait deux fois plus vite.
- « Remplacer par… » suit les identifiants des broches, puis leur ordre : il ne cherche pas quelle broche du nouveau bloc aurait le bon type. Une variable, une structure autre qu'une boucle, un commentaire ne se remplacent pas ainsi.

Fenêtre étroite : la barre d'outils reste sur une ligne (après la 0.62) — ses listes se resserrent, puis, sous 780 px de large, le compilateur et la case « Débogage » la quittent : ils restent dans le menu « Exécution » et dans la barre d'état. Sous 860 px le panneau des propriétés est masqué, et sous 600 px la colonne des projets, le message et la version de la barre d'état. Rien d'autre ne disparaît : ce qui ne tient pas se coupe par des points de suspension et se lit au survol, ou défile (onglets, fichiers du code généré, à la molette).

- La corbeille du workspace ne se consulte ni ne se vide depuis l'éditeur : elle s'ouvre dans l'explorateur de fichiers, où l'on ressort à la main ce que l'on veut récupérer.
- Un projet vit dans le dossier du workspace : un workspace ne référence pas de projet rangé ailleurs, il en importe une copie. Les VI d'un projet ne se rangent pas dans des dossiers, et un VI ne se déplace pas d'un projet à un autre depuis l'éditeur.
- Le choix d'un dossier parcourt le disque avec les droits de Filaire ; les dossiers dont le nom commence par un point ne sont pas listés, mais leur chemin peut être saisi.
- Renommer ou supprimer un projet déplace son dossier : sous Windows, cela échoue tant qu'un de ses fichiers est ouvert dans un autre programme, et l'éditeur le dit.

- Sous Linux, une boucle cadencée commence ses tours à moins d'un dixième de milliseconde de leur échéance en moyenne ; un à-coup du système peut en retarder un de quelques millisecondes. Sous Windows, un programme endormi ne se réveille que sur un battement de l'horloge du système, toutes les 15,6 ms en général. Pour commencer chaque tour à l'heure, la boucle dort tant qu'il reste plus d'un battement, puis attend activement : elle occupe alors un cœur du processeur, une dizaine de millisecondes par tour en moyenne, soit 10 % du temps pour une période de 100 ms et 1 % pour une période d'une seconde. Une période de moins de 18 ms l'occupe en permanence. Cette attente est vérifiée sur une horloge simulée (`tests/test_cadence.py`), pas encore sous Windows ; une minuterie de haute résolution, qui se passerait d'attente active, attend que la version y ait tourné.
- Le contenu d'une boucle cadencée s'exécute au moins une fois, même si N vaut 0. Elle n'a pas de « continuer si vrai ».
- Une gestion d'erreur ne montre qu'un de ses trois cadres à la fois. Un cadre « En cas d'erreur » attrape toutes les erreurs : pour n'en traiter que certaines, comparez le code et relancez les autres.
- Les erreurs du runtime restent silencieuses, comme avant : lire hors d'un tableau donne 0, une division entière par zéro donne 0. Elles ne lèvent pas d'erreur.
- Ce qui suit un bloc « Lever une erreur » dans le même cadre ne s'exécute jamais ; l'éditeur ne le signale pas.
- Pas de sortie anticipée d'un VI ni d'une boucle For autrement que par une erreur.

- Le passage d'une séquence se place seul, en face de sa source, et ne se déplace pas le long du trait : si un bloc posé plus tard se retrouve sur son trajet à travers un cadre, c'est le bloc qu'il faut déplacer. En séquence empilée, il se crée par le menu de la sortie, faute de pouvoir tirer un fil entre deux cadres qu'on ne voit pas ensemble.
- Une condition à plusieurs cas aiguille sur un entier, une chaîne ou une énumération (0.39), valeur par valeur : pas encore d'intervalle (`1..5`). Sur un entier, le sélecteur est un `I32`.
- Une structure de désactivation n'a que deux cadres, et son état se règle à l'édition : il ne dépend pas d'une valeur calculée à l'exécution (c'est le rôle d'une condition).
- Une variable globale ne se règle pas en ligne de commande, et n'est pas affichée à la fin du programme : passez par une entrée ou une sortie du VI principal. Une variable d'un VI ne devient pas globale d'un clic : déclarez la globale sur la page du projet, puis choisissez-la sur chaque accès.
- La page des variables globales n'a pas d'annulation : une suppression s'y confirme, et se refait à la main.
- Tâches (0.29) : sans jeton d'arrêt (0.33), une tâche ne s'arrête pas de l'extérieur. Les variables partagées ont un verrou commun : deux tâches qui travaillent sur des variables différentes s'attendent un instant l'une l'autre à chaque accès. Lire puis écrire une variable partagée n'est protégé d'un bloc à l'autre que dans une section exclusive ; l'analyse le signale entre deux tâches, pas entre une tâche et le VI qui l'a lancée. Un nœud de code C++ ou un bloc du projet qui touche lui-même à une globale le fait sans verrou, et « Lancer une commande » et « Exécuter une commande » lisent l'environnement sans le sien. Le rang d'exécution affiché (touche O) est celui du départ d'une tâche : ce qui suit s'exécute en même temps qu'elle, jusqu'à ce qu'on l'attende. Sous Windows, les tâches n'ont pas encore été compilées : un MinGW-w64 aux fils POSIX, ou un GCC 13 et plus, a `std::thread` ; un MinGW plus ancien aux fils « win32 » ne l'a pas, et le dit à la compilation d'un projet qui a des tâches.
- Exécution parallèle (0.34) : une boucle For aux tours parallèles lance ses fils d'exécution à chaque fois qu'elle s'exécute, ce qui coûte quelques dizaines de microsecondes par fil : elle ne sert que si un tour dure. Pas de registre à décalage, donc pas de cumul d'un tour à l'autre sans section ni compteur ; pas d'arrêt de la boucle avant son dernier tour, sauf par une erreur. Le nombre de fils est un réglage de la boucle, pas une valeur câblée. L'avertissement d'une variable écrite par les tours ne suit pas les sous-VI que la boucle appelle : une globale qu'ils écrivent est partagée, mais rien n'est signalé. Un compteur atomique est un entier : pas de compteur flottant. Un verrou lecteurs-écrivain n'a pas de passage de la lecture à l'écriture. Le blocage d'un programme n'est reconnu que pour ses attentes sans délai, et ne connaît que ses propres fils d'exécution (`flrt::stall_check(false)` pour un code C++ qui a les siens) ; un sémaphore n'a pas de propriétaire, si bien que deux tâches qui s'attendent par des sémaphores ne sont dites bloquées que lorsque tout le programme l'est. Les verrous suivis coûtent un peu plus : une lecture de variable partagée, environ 25 ns au lieu de 6.
- Synchronisation (0.33) : une référence ne passe que par les blocs de la famille, les variables, les entrées et sorties des VI et les tunnels : on ne choisit pas entre deux files par « Sélectionner », on ne compare pas deux verrous, et il n'y a pas de tableau de files. Un objet nommé vit jusqu'à la fin du programme : pas encore de bloc pour le libérer, si bien qu'un nom fabriqué dans une boucle (« voie 1 », « voie 2 »…) en garde un par nom. L'analyse signale une attente dans une section sous le verrou commun quand le bloc qui attend y est posé, pas quand il est dans un sous-VI appelé depuis la section.
- Arrêt d'une tâche (0.33) : le jeton fait finir leur tour aux boucles While et cadencées, et tourner court « Attendre » et les attentes de la famille Synchronisation ; une boucle For, une demande au clavier, une commande du système, un échange avec un instrument vont à leur terme (dans une boucle For, « Arrêt demandé ? » l'arrête). Une attente, dans une tâche à jeton, se fait par tranches de 20 ms : l'arrêt est vu au plus 20 ms après sa demande. Une erreur levée hors d'une tâche attend, comme en 0.29, la fin des tâches lancées dans son cadre : une tâche sans fin la fait attendre, à moins qu'un jeton l'arrête. Hors de toute tâche, les attentes d'un notificateur se font toutes sur le même fil d'exécution : chacune voit ce que la précédente a reçu. Sous Windows, comme les tâches, la synchronisation n'a pas encore été compilée.
- Les tableaux sont recopiés d'un bloc à l'autre ; c'est sans importance pour des séries de mesures, à garder en tête pour de très gros volumes.
- Une constante tableau n'a qu'une dimension ; une variable peut en avoir deux, et la constante matrice de la famille « Algèbre » donne une matrice. En ligne de commande, seuls les tableaux à une dimension se donnent, et une chaîne d'un tableau ne peut pas contenir de virgule.
- Les tunnels entrent à gauche et sortent à droite, et ne se déplacent pas le long du bord : supprimez le fil et retirez-le si l'emplacement ne convient plus.
- Pas de face-avant graphique : les programmes sont en console.
- Avec MSVC, tous les fichiers sont recompilés quand quelque chose a changé ; g++ et clang++ ne recompilent que les sources touchées (0.35).
- Les blocs personnalisés se décrivent en éditant le JSON à la main ; après une modification, rechargez la page de l'éditeur pour qu'il relise la bibliothèque.
- Un fil qui se trace seul n'évite pas les blocs : écartez à la main le segment qui gêne. Un coude ne s'ajoute pas au milieu d'un segment ; les coudes naissent des segments qui touchent une broche. Les fils voisins ne se poussent pas entre eux quand on en déplace un.

## Feuille de route

Fait : chaîne complète du diagramme à l'exécutable (0.1), structures While, For et Condition avec tunnels et registres à décalage (0.2), tableaux et tunnels indexés (0.3), variables locales et globales, entrées et sorties des VI (0.4), séquence, condition à plusieurs cas, structure de désactivation, boucle While « continuer si vrai », page des variables globales et constantes du projet (0.5), fils d'un cadre d'une séquence à un cadre suivant (0.5.1), boucle cadencée, gestion d'erreur et blocs « Lever une erreur » (0.6), gestion du workspace et des projets depuis l'éditeur, projet actif, retrait d'une structure sans son contenu, fils déplaçables (0.7), mise en page qui tient dans toute fenêtre (0.7.1), menu de pose par familles, blocs à nombre d'entrées réglable, remplacement d'un bloc et conversion d'une boucle (0.8), fils à travers les structures et tunnels posés à la main, saisie au clavier et commandes du système, fonctions mathématiques, menu des onglets (0.9), sous-VI à partir d'une sélection, nœud de code C++, erreurs du compilateur rendues aux blocs (0.10), chaînes, fichiers texte et chemins, date et heure, arguments et environnement, opérations sur les bits, entiers en hexadécimal et en binaire (0.11), câblage au clic et points d'ancrage, branchement sur un fil, entrées et sorties des VI, blocs à exemplaires (0.12), l'éditeur dans sa propre fenêtre, sans console (0.13), valeurs attendues proposées à une constante (0.14), calcul sur des tableaux entiers, vecteurs et matrices (0.15), comparaisons de tableaux en entier ou élément par élément, booléens sur des tableaux (0.16), nombres complexes (0.17), VI à entrée répétable et code généré allégé (0.18), la matrice en classe, avec ses opérateurs, et les nœuds de propriétés et de méthodes (0.19, à la demande du 11 décembre), la fiche d'un fil, le tunnel remplacé par un registre et le registre qui travaille sur une variable (0.20, à la demande du 12 décembre), les VI à sortie répétable, seule ou en face de l'entrée répétable (0.21, même demande), les formes variadiques de l'entrée et de la sortie répétables, liste du C et modèle du C++, et les nœuds d'arguments (0.22, même demande), une structure qui n'écarte que ce qu'elle recouvrirait, « Placer dans › Une désactivation », Non-et, Non-ou et Non-ou exclusif, les blocs booléens dessinés en portes logiques et « Afficher » à plusieurs entrées (0.23, demande du 12 décembre au soir), les nœuds de format, à la manière de `printf` et de `scanf`, et onze blocs de chaînes (0.24, même demande), la page des macros du projet, les macros d'un VI, la désactivation selon une condition (`#if`, `#ifdef`, `#ifndef`) et la valeur d'une macro (0.25, même demande), la famille Analyse : dérivées et intégrales d'une série, champs sur une grille, statistiques, interpolation et ajustements (0.26, première moitié de l'étape 2), la famille Signal : signaux de test, transformée de Fourier, fenêtres, spectre, filtres de Butterworth, convolution et corrélation (0.27, fin de l'étape 2), les pages des macros d'un VI, les directives et les macros-fonctions, variadiques ou instructions, le bloc « Appeler une macro », #ifdef, #ifndef et #if dans le menu de pose, la complétion d'un nœud de code, la norme C++20 et les portes logiques par défaut (0.28, demande du 13 décembre), les tâches et leurs variables partagées, la console gardée, l'exemple `DemoTaches` (0.29, début de l'étape 3), les instruments : la bibliothèque des profils, la console, la famille Instruments, les blocs binaires, l'exemple `DemoInstruments` (0.30, demande du 13 décembre au soir, d'après la version faite avec ChatGPT), l'éditeur de code des macros et du nœud de code, coloré, qui complète, contrôle et essaie ce qu'on écrit, les fichiers INI, l'exemple `DemoReglages` et l'étude des macros dessinées (0.31, même demande et celles du 14 décembre), les fichiers et les textes JSON, l'exemple `DemoJson` (0.32, demande du 14 décembre), la synchronisation entre tâches : files d'attente, notificateurs, verrous, sémaphores, barrières, jetons d'arrêt, section exclusive, objets nommés, l'exemple `DemoSynchro` (0.33, suite de l'étape 3, demande du 14 décembre), la boucle For aux tours parallèles, les verrous lecteurs-écrivain, les compteurs atomiques, les tâches nommées, l'erreur d'un programme qui se bloque, l'exemple `DemoParallele` (0.34, fin de l'étape 3), l'exécution qui ne recompile que ce qui a changé (0.34.1, demande du 15 décembre), les liaisons : port série, TCP, UDP, pipes nommés, programmes lancés, en attendant ou en arrière-plan, la compilation fichier par fichier, l'exemple `DemoLiaisons` (0.35, demande du 14 décembre), le web : requêtes HTTP et HTTPS faites par le programme lui-même, session, serveur HTTP, l'exemple `DemoWeb` (0.36, même demande, et celle du 15 décembre d'embarquer le web plutôt que de lancer un programme), SSH : une commande à distance, une liaison, les fichiers par SCP, par le client OpenSSH du système, l'exemple `DemoSsh` (0.37, même demande), les clusters : la page des types du projet, « Assembler » et « Désassembler », une `struct` par type dans le C++, l'exemple `DemoClusters` (0.38, demande du 15 décembre au soir de faire passer les types d'abord).

Les demandes du 12 décembre après-midi sont faites : la fiche d'un fil et les registres sur une variable (0.20), les sorties répétables (0.21), les formes variadiques (0.22). Celles du soir : la 0.23 (agrandissement des structures, désactivation dans « Placer dans », portes logiques, « Afficher » étiré), la 0.24 (blocs de chaînes, dont « Formater », « Afficher selon un format » et « Lire selon un format », à la manière de `sprintf`, `printf` et `sscanf`, les formats dans leur description), la 0.25 (les `#define` dans une page du projet et dans un VI, la compilation conditionnelle par la désactivation selon une condition). Toutes sont faites. L'étape 2 est faite : la 0.26 en a fait le calcul sur des mesures, la 0.27 le signal (transformée de Fourier, fenêtres, filtres). Les demandes du 13 décembre sont faites par la 0.28 : les portes logiques par défaut, une page des macros pour chaque VI, les `#ifdef` et `#ifndef` visibles (sur les pages des macros comme dans le menu de pose), les macros-fonctions avec leur encapsulation `do { … } while (0)`, variadiques (`__VA_ARGS__`, `__VA_OPT__`), `#` et `##`, utiles aussi au codage textuel. La 0.29 commence l'étape 3, que le même message accepte : les tâches, avec leurs variables partagées. La 0.33 la poursuit, plus loin que LabVIEW comme le demandait le message du 14 décembre à 16 h 48 (« exploiter en profondeur ce thème […] le principe de sémaphore, mutex ») : files d'attente, notificateurs, verrous, sémaphores, barrières, arrêt d'une tâche, section exclusive et objets nommés. La 0.34 la finit : la boucle For aux tours parallèles, les verrous lecteurs-écrivain, les compteurs atomiques, et la détection des interblocages, étendue au blocage complet du programme.

L'ordre ci-dessous a été revu le 9 décembre 2026, avec les demandes de ce jour-là et la boîte à idées du projet. Les bases d'abord : ce qui sert dans tous les programmes passe avant ce qui ouvre un domaine.

1. **Nombres complexes, vecteurs, matrices** : fait. Les opérations numériques sur des tableaux entiers, les vecteurs (produit scalaire, produit vectoriel, norme, angle) et les matrices (produit, transposée, déterminant, inverse, résolution d'un système) en 0.15 ; le type complexe, avec sa couleur de fil, que les blocs numériques acceptent, et le groupe « Complexes » (module, argument, conjugué, parties réelle et imaginaire, forme polaire) en 0.17 ; la matrice devenue une classe, ses opérateurs, et les nœuds de propriétés et de méthodes en 0.19.
2. **Calcul numérique et signal.** Dérivée et intégrale d'une série de mesures ; gradient, divergence, rotationnel sur une grille ; statistiques, interpolation, ajustement : faits en 0.26, la famille Analyse. Transformée de Fourier, spectre, fenêtres, filtres, convolution et corrélation : faits en 0.27, la famille Signal. Des blocs sur des tableaux, sans rien de nouveau dans le langage.
3. **Exécution parallèle.** Les tâches et les variables partagées protégées : faites en 0.29. Les files d'attente, les notificateurs, les verrous, les sémaphores, les barrières, l'arrêt propre d'une tâche et la section exclusive : faits en 0.33. Les boucles For dont les tours s'exécutent en même temps, les verrous lecteurs-écrivain, les compteurs atomiques, et la détection des interblocages pendant l'exécution (qui attend quoi, et où) : faits en 0.34. L'étape est finie.
4. **Clusters, dictionnaires, autres types numériques** (dont les entiers non signés de 8 à 64 bits), énumérations, et avec elles la condition sur une énumération et sur des intervalles. Les dictionnaires associent une valeur à une clé (une chaîne ou un entier) : créer, ranger une valeur sous une clé, la lire en sachant si la clé existe, retirer, lister les clés et les valeurs, parcourir dans une boucle ; et avec eux les ensembles, des clés sans valeur (demandés le 10 décembre). Une énumération proposera ses valeurs à la constante qu'on lui câble, comme le font depuis la 0.14 les cas d'une condition. Les clusters sont faits en 0.38 ; les énumérations, la condition sur une énumération et les autres types numériques, en 0.39 ; les dictionnaires, en 0.56. Restent les ensembles et la condition sur des intervalles.
5. **Build avancé et bibliothèques.** Un menu de build : configuration (Release, Debug), cible 32 ou 64 bits selon les compilateurs installés, type de sortie (exécutable, DLL, bibliothèque statique). Des blocs qui se lient à une DLL ou à une `.lib` existante : le chargement d'une DLL pendant l'exécution est avancé, à la demande du 15 décembre : il vient après les types et la famille « Système » (voir plus bas). Les instruments (port série, TCP, VISA) sont faits en 0.30 ; les communications suivent (voir plus bas).
6. **Face-avant** : commencée en 0.59 (la face-avant de chaque VI, ses commandes et ses indicateurs, l'exécution d'un VI seul), poursuivie en 0.60 (les graphes), en 0.61 (la face-avant du VI principal comme IHM du programme compilé, et les boîtes de dialogue) et en 0.62 (la fenêtre de cette IHM : agrandie ou en plein écran, son contenu à l'échelle). Une « vue labo » à la manière de LabVIEW : boutons, indicateurs, graphes, que l'on pose et que l'on relie aux variables, aux entrées et aux sorties d'un VI, avec leurs propriétés et leurs événements ; on agit dessus pendant que le programme tourne. Un nœud de propriété piloté par une entrée proposera les valeurs que prend la propriété, comme les cas d'une condition depuis la 0.14 (demandé le 11 décembre). Elle est faite de HTML, de CSS et de JavaScript, comme l'éditeur : un éditeur visuel pour la composer, et la main sur le code pour qui veut aller plus loin. Un programme sans face-avant reste l'exécutable console d'aujourd'hui. **Fait après la 0.62** : le choix de l'IHM du programme par projet, et une vue web liée aux variables du VI principal (« Une vue web à la place de la face-avant »), écrite à la main, puis dessinée dans son éditeur visuel, l'onglet « Vue web » ; les variables globales du projet liées aux IHM, la face-avant comme la vue web (« Une variable globale sur une IHM ») ; la feuille de style et le script d'une vue écrits dans Filaire et appliqués au canevas, et le thème de sa fenêtre (« Sa feuille de style et son script », « Le thème ») ; l'aperçu de la vue sans compiler, la page reprise à la main, et ce qui manquait au dessin — créer une variable depuis la palette, répartir des éléments, régler l'ordre de tabulation (« L'aperçu », « Reprendre la page à la main », « L'ordre de tabulation ») ; plusieurs écrans dans une même fenêtre, avec la barre d'écrans, les boutons d'écran et la variable de l'écran montré (« Plusieurs écrans dans la même fenêtre » ; le 27 décembre) ; des cadrans, des barres et des interrupteurs — un cadran à aiguille, un bouton rotatif, un réservoir, un thermomètre, un grand afficheur, des interrupteurs à bascule et à levier, un bouton lumineux, avec leurs graduations, leurs zones de couleur et leur repère —, premier des six lots de votre demande du 28 décembre (« Cadrans, barres, interrupteurs ») ; de quoi ranger les éléments — les aligner sur six repères, les répartir, leur donner la même taille, dans une vue web comme sur une face-avant —, le deuxième (« Ranger les éléments » ; dans la nuit du 28 au 29 décembre) ; de quoi régler leur état et leur apparence — grisé, invisible ; la police, la taille, la graisse et la couleur des lettres ; le fond ; la bordure —, pour un élément ou pour plusieurs éléments choisis, le troisième (« L'état et l'apparence d'un élément » ; le 29 décembre) ; un panneau et des onglets, où l'on pose d'autres éléments, dans une vue web et sur une face-avant, le quatrième (« Un panneau, des onglets » ; le 29 décembre) ; une barre de menus, collée au bord qu'on choisit, dans une vue web, le cinquième (« Une barre de menus » ; le 29 décembre) ; la structure d'événements, par laquelle le diagramme attend ce que l'utilisateur fait dans la fenêtre au lieu de relire ses commandes (« Attendre ce que fait l'utilisateur : la structure d'événements » ; le 28 décembre) ; et le nœud « Propriétés », par lequel le diagramme lit et écrit les réglages d'un élément pendant que le programme tourne — « Grisé » et « Invisible » en sont —, une constante câblée sur un choix ou une couleur proposant les valeurs que le réglage admet, puis, sur votre retour du même jour, un ID pour chaque élément, un nœud réduit à celui de sa cible sous un onglet de couleur, et une croix par ligne (« Régler un élément depuis le diagramme : le nœud « Propriétés » » ; le 29 décembre).
7. **Classes** (avancées le 15 décembre). La classe simple est faite en 0.41 : une carte par classe sur la page « Types » (nom, attributs et leur portée) ; dans l'arbre du projet, son constructeur, son destructeur et ses méthodes, chacun avec son diagramme ; les nœuds Instancier, Appeler, Désassembler, Assembler, Détruire et Cet objet ; un fil qui porte une référence. La 0.42 ramène la famille à cinq blocs fixes, avec « Méthode » et « Propriétés », et les accesseurs ; la 0.43 crée les getter et setter d'une case à cocher ; la 0.44 fait l'héritage, la portée protégée, les méthodes virtuelles et virtuelles pures, les classes abstraites et les interfaces ; la 0.45, plusieurs constructeurs et la surcharge des méthodes et des fonctions ; la 0.46, celle des opérateurs ; la 0.47, les membres de classe, les méthodes constantes, les classes finales et à instance unique. L'étape est faite.
8. **Code textuel.** Après le nœud de code C++, **fait** : des fichiers C et C++ libres ouverts dans des onglets et compilés avec le projet, qui appellent les VI et que les VI appellent, un bloc par fonction déclarée. Restent les `struct` et les pointeurs de ces fonctions, et un projet dont le point d'entrée est un `main.cpp` écrit à la main.
9. **Macros** (demandées le 11 décembre). Un fichier de macros dans le projet, dont chaque macro se dessine avec ses propres outils : paramètres, paramètres variadiques (`...` et `__VA_ARGS__`), encapsulation dans `do { … } while (0)`, passage en chaîne (`#x`) et collage (`a ## b`), compilation conditionnelle. Le fichier devient un en-tête de `#define`, que les VI appellent par un bloc, et qui peut servir hors de Filaire. Avec elles, l'équivalent de `__FILE__`, `__LINE__`, `__FUNCTION__`, `__DATE__` et `__TIME__` pour la gestion d'erreur : le VI et le bloc où l'on se trouve, la date et l'heure de la compilation ; dans une macro, ceux de l'endroit où elle est appelée. Ces blocs d'emplacement peuvent venir avant les macros, seuls : ils servent dès « Lever une erreur ». L'étude des macros dessinées (0.31, `docs/macros-dessinees.md`) recommande pour cela un VI générique, à la manière des VI malléables de LabVIEW, qui devient un modèle de fonction C++, et deux nœuds, le lieu de l'appel et le texte de l'argument. Les `#define` simples, dans une page du projet ou dans un VI, et une désactivation conditionnelle (`#if`, `#ifdef`, `#ifndef`, à la manière de la Conditional Disable de LabVIEW) sont faits en 0.25 (demandés le 12 décembre), avec le nœud « Valeur d'une macro ».
10. **Une application sans navigateur.** L'éditeur dans sa propre fenêtre, sans console ni onglet de navigateur : d'abord par le navigateur déjà installé, lancé en mode application (fait en 0.13, à la demande du 10 décembre), puis par la vue web du système. Écrire notre propre moteur HTML, CSS et JavaScript reviendrait à écrire un navigateur : ce n'est pas retenu. La question d'une application de bureau « native » a été reposée le 15 décembre, à propos du web embarqué. Les deux ne se touchent pas : les requêtes sont l'affaire des programmes générés, pas de l'éditeur. Réécrire l'éditeur avec une bibliothèque d'interface reviendrait à refaire ses 17 700 lignes et les 43 suites qui le vérifient, et ferait entrer une dépendance : ce n'est pas retenu non plus, tant que rien de précis ne gêne dans la fenêtre actuelle. Pour vos programmes, c'est autre chose, et c'est fait depuis le 28 décembre : la fenêtre de bureau d'une vue dessinée, avec deux bibliothèques tierces que vous avez admises pour elle le 27 décembre à 18 h 18 (« oui j'accepte les bibliothéques tierce »).
11. **Image et son** (précisés le 15 décembre : capture vidéo, caméra, traitement d'image, capture du son ; après « Système » et les DLL). L'image est faite en 0.50, sans OpenCV : ses formats et ses traitements sont écrits en C++17 dans le code généré. La caméra et la vidéo le sont en 0.51, par les interfaces du système (Media Foundation, V4L2) et un AVI écrit en C++17 ; le son en 0.52, par WASAPI et ALSA, et un WAV écrit en C++17. L'étape est faite.
12. **Confort de l'éditeur**, au fil de l'eau : dans le menu de pose, blocs favoris et sous-menus pour les grandes familles ; insertion d'un bloc sur un fil ; apparence des blocs VI (couleur, titre, dessin, forme) ; sondes sur les fils ; alignement ; tunnels et passages déplaçables ; comparateurs annotés (`x`, `y`, la question « x > y ? » écrite dans le bloc). Fait le 26 décembre, après la 0.62 : le thème sombre, la barre de menus, la barre d'outils à pictogrammes, la barre d'état, les panneaux qui se replient, la fenêtre « Paramètres » (« La fenêtre de l'éditeur »).
13. Build incrémental : fait pour g++ et clang++, par l'empreinte du projet (0.34.1) puis un fichier objet par source (0.35) ; reste MSVC.

Hors numérotation, proposée et à confirmer : la **valeur de retour** d'un VI. Marquer une de ses sorties « valeur de retour », pour que la fonction générée la rende (`double vi_Moyenne(double a, double b)`) au lieu de la recevoir par référence ; pour le VI principal, un entier retourné deviendrait le code de sortie du programme.

Les demandes du 13 décembre au soir et du 14 décembre, dans l'ordre retenu le 14 :

- **0.30**, fait : les instruments.
- **0.31**, fait : l'éditeur du corps des macros, avec coloration, complétion et contrôle, donné aussi au nœud de code ; l'étude des macros dessinées (`docs/macros-dessinees.md`), dont les questions décident de la suite ; les blocs des fichiers INI.
- **0.32**, fait : le JSON (demandé le 14 décembre à 10 h 26), dans la famille Fichiers, sur le modèle des blocs INI : une valeur désignée par un emplacement (`banc.voies[2].gain`, ou `/banc/voies/2/gain`, la forme normalisée JSON Pointer), lue du type de la valeur par défaut, tableaux compris, avec « trouvée ? », écrite sans toucher au reste du fichier, ce qui manque sur le chemin étant créé ; les clés d'un objet, la nature et la taille d'une valeur, la suppression ; les mêmes opérations sur un texte JSON, pour les réponses des requêtes web, et sa mise en forme.
- **0.33**, fait : la suite de l'étape 3, dont les échanges avec un appareil auront besoin, poussée plus loin que LabVIEW à la demande du 14 décembre à 16 h 48 : files d'attente, notificateurs, verrous, sémaphores, barrières, jetons d'arrêt, section exclusive, objets nommés.
- **0.34**, fait : la fin de l'étape 3. La boucle For dont les tours s'exécutent en même temps, les verrous lecteurs-écrivain, les compteurs atomiques, et la détection des interblocages pendant l'exécution, étendue au programme qui se bloque tout entier : une erreur de code −9 dit qui attend quoi.
- **0.35**, fait : les liaisons de base. L'UART générique ; le TCP, client et serveur ; l'UDP (envoi, réception, diffusion, multicast) ; les pipes anonymes (lancer un programme et lui parler par son entrée et sa sortie) et nommés (`\\.\pipe\…` sous Windows ; ailleurs une socket locale plutôt qu'une FIFO, qui n'aurait eu ni les deux sens ni une conversation par client). Chaque liaison en synchrone, le bloc attendant la donnée, avec un délai, et en asynchrone, l'échange lancé pendant que le programme continue, ce qui est arrivé se lisant plus tard dans une file ou un notificateur de la 0.33. Avec elle, la compilation des projets fichier par fichier, sur plusieurs cœurs, promise le 15 décembre.
- **0.36**, fait : le web. Des requêtes HTTP et HTTPS (GET, POST, les autres méthodes, les en-têtes, les fichiers), une session, et un serveur HTTP dans le diagramme ; les réponses se lisent par les blocs JSON de la 0.32. La façon d'avoir le chiffrement sans dépendance a été choisie le 15 décembre : d'abord `curl.exe`, que Windows fournit, puis, à votre demande, rien d'externe du tout : WinHTTP, dans le programme lui-même.
- **0.37**, fait : SSH. Une commande à distance, une liaison tenue avec l'hôte, la copie de fichiers, par le `ssh.exe` et le `scp.exe` de Windows 10 et 11 (OpenSSH ailleurs), avec une clé ou un mot de passe. Essayé par vous sous Windows le 15 décembre ; le mode par mot de passe reste à confirmer.

L'ordre a changé le 15 décembre au soir, à votre demande : avant d'ajouter des familles de blocs, vérifier qu'il est pertinent de le faire sans les clusters, les énumérations et les classes. Il ne l'était pas. Les fonctions d'une DLL prennent des structures et des entiers de 8 à 64 bits ; une image, des octets non signés, des points et des rectangles ; les fenêtres, des identifiants de 64 bits. Écrits avant ces types, ces blocs auraient été à refaire. Les types passent donc d'abord :

- **0.38**, fait : les clusters, des types nommés du projet, avec « Assembler » et « Désassembler ». C'était le début de l'étape 4.
- **0.39**, fait : les énumérations, et avec elles la condition sur une énumération ; les entiers de 8 à 64 bits, signés ou non, et le flottant simple précision (`float`). Les règles (type commun, débordement, conversions) ont été annoncées le 16 décembre au matin, avant d'être écrites, et acceptées l'après-midi.
- **0.40**, fait : le champ d'un champ dans « Assembler » et « Désassembler », à toute profondeur, demandé le 16 décembre au soir. Un cluster dans un cluster se déclarait déjà ; il fallait deux « Désassembler » pour en atteindre une valeur.
- **0.41**, fait : les classes, leur premier lot, la classe simple (l'étape 7, avancée) : attributs publics ou privés, méthodes dessinées comme des VI, publiques ou privées, un constructeur, un destructeur. Le fil porte une référence, comme vous l'avez choisi le 16 décembre au soir : « Instancier » crée l'objet, « Détruire » le libère, et un objet que plus rien ne désigne est détruit seul. Les lots suivants des classes (plusieurs constructeurs et la surcharge, puis l'héritage, puis les membres statiques et la classe à instance unique) restent à placer dans l'ordre ci-dessous, avec vous.
- **0.42**, fait : les nœuds « Méthode » et « Propriétés », proposés par vous le 17 décembre au matin après l'essai de la 0.41 : la famille « Classe » passe à cinq blocs fixes, la classe et la méthode se choisissant dans le bloc, comme le nœud Invoke de LabVIEW ; « Propriétés », comme son nœud de propriétés, lit et écrit des attributs, une ligne chacun, les privés par leurs getters et setters, reconnus d'eux-mêmes.
- **0.43**, fait : les getter et setter d'une case à cocher, demandés par vous le 17 décembre à 13 h 52, avec de quoi les compléter : ils se créent et se suppriment depuis la carte de la classe, s'ouvrent d'un clic, suivent leur attribut renommé ou retypé ; « Propriétés » passe par eux dès qu'ils existent, même pour un attribut public.
- **0.44**, fait : les classes, deuxième lot, demandé le même matin, les interfaces confirmées à 13 h 52 : l'héritage, la portée protégée, les méthodes virtuelles et virtuelles pures, et donc les classes abstraites, les interfaces ; un objet d'une classe dérivée passe là où sa classe de base est attendue. Les trois choix proposés l'après-midi ont été validés le soir : plusieurs niveaux d'héritage, la portée protégée pour les attributs comme pour les méthodes, l'objet dérivé accepté sans point de conversion. Avec elle, les vues allégées demandées le même soir : les explications ont rejoint l'aide, que le « ? » de chaque page et de chaque fiche ouvre au bon sujet.
- **0.45**, fait : les classes, troisième lot, demandé le 17 décembre au matin : la surcharge des VI et des méthodes, plusieurs constructeurs, et un vrai C++ surchargé. Pour que ce lot soit bien vérifié, les opérateurs ont été repoussés à la 0.46, ce qui vous a été dit le 18 décembre au matin.
- **0.46**, fait : les classes, quatrième lot : les opérateurs `+`, `-`, `*`, `/`, `==` et `<`, dessinés comme une méthode et appliqués par les blocs existants ; « Différent ? » et les comparaisons ordonnées qui en découlent ; validé le 18 décembre.
- **0.47**, fait : les classes, cinquième lot : les membres de classe, attributs, constantes et méthodes de la classe plutôt que de l'objet, et avec eux la classe à instance unique (singleton), que vous avez rappelée le 17 décembre au soir : « Instancier » rend toujours le même objet, créé la première fois ; la classe finale et la méthode constante, retenues par vous le 18 décembre au soir.
- **0.48**, fait : la famille « Système », demandée le 15 décembre à 15 h 50, et validée le 19 décembre à 1 h 23. Les touches du clavier (une touche est-elle enfoncée, lesquelles, attendre une touche, sans passer par la console), la souris (sa position, ses boutons), l'écran (sa taille, le nombre d'écrans, l'échelle), ce PC (son nom et celui de l'utilisateur, le processeur et ses cœurs, la mémoire, le système et sa version, les disques, la batterie, le temps depuis le démarrage), et les fenêtres de Windows : en trouver une par son titre, son programme ou sa classe, les lister, attendre celle d'un programme lancé, lire et changer son titre, sa place et sa taille, la réduire, l'agrandir, la cacher, la mettre au premier plan, la fermer. Pour Windows, par son API ; ailleurs, ce PC, et l'erreur −13 pour le reste. À votre demande du soir, le clavier et la souris se **simulent** aussi pour d'autres applications : taper un texte, appuyer sur un raccourci, déplacer la souris, cliquer, tourner la molette, vers la fenêtre au premier plan. Quatre groupes au lieu des six annoncés ; « Espace disque », « Renommer la fenêtre » et la recherche par la classe en plus.
- **0.49**, fait : les DLL (une partie de l'étape 5), validées le 19 décembre à 11 h 11 : une bibliothèque déclarée dans le projet avec son en-tête `.h`, lu tel quel ; ses fonctions cochées deviennent des blocs ; ses `struct` des clusters, ses `enum` des énumérations ; les pointeurs réglés en entrée, en sortie ou les deux, avec la taille de leurs tampons ; le chargement au premier appel, ou par « Charger », et le déchargement ; l'erreur −14, et le contrôle du résultat.
- **0.50**, fait : l'image (le début de l'étape 11), validée le 19 décembre à 21 h 58 : le type « image » ; le PNG, le BMP et le JPEG lus et écrits par le programme lui-même ; la capture de l'écran, d'une zone ou d'une fenêtre ; les traitements, les tableaux de pixels et la visionneuse ; l'erreur −15. Sans OpenCV : rien à installer, et le code généré reste lisible.
- **0.51**, fait : la caméra et la vidéo (la suite de l'étape 11, demandées le 15 décembre au soir), validées le 20 décembre à 3 h 42 : les types « caméra » et « vidéo » ; la caméra par Media Foundation sous Windows et par V4L2 sous Linux, sa dernière image et les images sautées ; l'AVI en MJPEG écrit et relu partout, OpenDML compris, et sous Windows les MP4 lus ; l'erreur −16.
- **0.52**, fait : le son (la fin de l'étape 11), validé le 20 décembre à 16 h 25 : le type « son » ; le WAV lu et écrit par le programme lui-même ; le micro et la sortie par WASAPI sous Windows et par ALSA sous Linux, un son joué en attendant sa fin ou derrière le programme ; les sons générés, mesurés, transformés, rééchantillonnés, et passés en tableau à la famille Signal ; l'erreur −17.

- **0.53**, fait : le Wi-Fi, validé le 20 décembre à 23 h 17 : les interfaces, les réseaux visibles et le réseau connecté, par Native Wifi sous Windows et par nl80211 sous Linux ; les calculs du RSSI : dBm et mW, lissage, distance par le modèle log-distance et son calibrage, position par trilatération ; l'erreur −18.
- **0.54**, fait : le Bluetooth, validé le 21 décembre à 12 h 36 : les adaptateurs, les appareils classiques et BLE vus par une recherche, leur RSSI mesuré sur une durée, les annonces BLE et l'iBeacon, par l'API Bluetooth et WinRT sous Windows et par BlueZ sous Linux ; l'erreur −19.
- **0.55**, fait : les macros dessinées, décidées le 14 décembre d'après l'étude (`docs/macros-dessinees.md`), validées le 21 décembre à 20 h 47 : le VI générique, à la manière des VI malléables de LabVIEW, dessiné une fois pour plusieurs types et traduit en modèle de fonction C++, qu'un nœud de code appelle aussi par son nom ; avec lui, les deux nœuds du lieu de l'appel et du texte d'un argument, pour les traces et les vérifications. Sans structure de spécialisation de type dans cette première version.
- **0.56**, fait : les dictionnaires, le reste de l'étape 4, demandés le 22 décembre à 11 h 01 : un type de fil, des clés chaînes ou entières, des valeurs de tout type de valeur, une famille de neuf blocs, la constante dictionnaire, et partout où va une valeur, jusqu'aux blocs JSON ; un `std::map` dans le C++ généré.
- **0.57**, fait : la structure de spécialisation, demandée le 22 décembre à 11 h 01, d'après le plan envoyé le 23 décembre vers 3 h : dans un VI générique, un cadre par sorte de type ou par type précis, que chaque appel choisit selon T, vérifié pour les seuls types qui le gardent, et une spécialisation de la fonction C++ par type.
- **0.58**, fait : la connexion à un appareil BLE, demandée le 22 décembre à 11 h 01, d'après le plan envoyé le 23 décembre vers 12 h 35 : le type « appareil BLE » ; la connexion par l'adresse ou par le nom ; les caractéristiques listées, lues et écrites, en octets ; les notifications reçues une à une ; la fréquence cardiaque et les nombres IEEE 11073 décodés ; par BlueZ sous Linux et WinRT sous Windows ; l'erreur −19.
- **0.59**, fait : le premier lot de la face-avant (l'étape 6), demandé le 23 décembre à 23 h 04, d'après le point envoyé vers 23 h 08 : la face-avant de chaque VI, affichée à la place de son diagramme ; une commande par entrée, un indicateur par sortie, posés d'office, que l'on dispose et que l'on règle ; les six actions mécaniques d'un bouton ; « Exécuter ce VI », seul, ses valeurs réglées et lues pendant qu'il tourne, par un petit serveur local dans son programme ; « En continu ».
- **0.60**, fait : les graphes, le deuxième lot de la face-avant, demandés le 23 décembre à 23 h 04 et annoncés le 24 décembre vers 12 h 10 : le graphe déroulant, dont le programme garde chaque écriture ; le graphe d'un tableau, d'un tableau à deux dimensions, d'une matrice ; le graphe XY ; le signal, un cluster du projet qui réunit des valeurs et leur pas, que vous avez retenu à 23 h 24 ; plusieurs courbes, les axes, la lecture sous le pointeur, le zoom ; trois façons de poser un graphe.
- **0.60.1**, fait : sous Windows, un VI s'exécute de nouveau depuis sa face-avant (« argument inconnu : --filaire-face »), signalé par vous le 25 décembre à 1 h 58.
- **0.61**, fait : l'IHM du programme, le troisième lot de la face-avant, demandée le 23 décembre à 23 h 04 et annoncée le 25 décembre vers 1 h 30 : la face-avant du VI principal dans la fenêtre du programme compilé (Edge ou Chrome en mode application, retenue le 23 à 23 h 24), la zone qu'elle montre, son titre ; le programme sans console, qui vit avec sa fenêtre ; la commande d'arrêt ; les boîtes de dialogue « Message », « Question » et « Saisir une valeur ». Et, depuis cette version, des essais sous Windows : les programmes générés et l'outil lui-même, compilés par un MinGW-w64 croisé et exécutés par Wine.
- **0.62**, fait : les réglages de la fenêtre de l'IHM, demandés le 25 décembre à 17 h 46 après le premier essai de `DemoIHM` sous votre Windows : la fenêtre à la taille de la zone, agrandie ou en plein écran (le mode kiosque d'Edge et de Chrome, sans barre de titre ni croix) ; son contenu à sa taille, au centre, ou à l'échelle de la fenêtre, graphes et boîtes de dialogue compris. Et le nécessaire pour continuer dans Claude Code : `CLAUDE.md`, `tools/`, `docs/etat.md`, `docs/feuille-de-route.md`.
- **Ensuite**, dans l'ordre du point du 25 décembre, que `docs/feuille-de-route.md` détaille lot par lot : la fenêtre que le programme crée lui-même — faite le 28 décembre pour une vue dessinée, par sa fenêtre de bureau (SDL3 et Dear ImGui, votre choix de ce jour-là à 17 h 59 : la croix inactive, la taille fixe, la fenêtre qu'on ne déplace pas, toujours au premier plan, avec son icône) ; reste celle d'un navigateur, pour la face-avant et pour une page écrite à la main (WebView2) ; les sélecteurs de fichier et de dossier, auxquels servira le navigateur de fichiers fait pour l'éditeur après la 0.62 ; les événements propres à un élément et le nœud de méthode, faits le 29 décembre, comme la structure d'événements, le nœud de propriétés et les VI de rappel de votre demande du 28 ; les éléments avancés et les graphes — les cadrans, les barres et les interrupteurs sont faits depuis le 28 décembre, premier des six lots de votre demande de ce jour-là ; ranger les éléments, puis leur apparence et leur état (police, bordure, couleurs, grisé, invisible), le sont aussi, dans la nuit du 28 au 29 et le 29 ; le panneau et les onglets le sont le 29, pour la vue web puis pour la face-avant d'un VI ; la barre de menus l'est le 29, de même, et le tableur et l'arbre aussi, le dernier des six lots ; suivent l'image, l'échelle logarithmique, les curseurs, deux axes Y, le graphe d'intensité — ; la suite de la vue web, l'autre choix d'IHM, demandé le 23 décembre à 23 h 24 — elle se dessine dans l'éditeur depuis le 26 décembre, et il en écrit la feuille de style, le script et la page, et la joue sans compiler, depuis le 27 ; elle a plusieurs écrans dans une même fenêtre, ce que vous avez demandé le 27 à 18 h 18 pour commencer, et plusieurs fenêtres ou des vues au choix attendent ce que vous en direz à l'usage ; le build avancé ; le code textuel ; le confort de l'éditeur ; les restes (ensembles, condition sur des intervalles, valeur de retour d'un VI, MSVC).

`docs/architecture.md` donne, pour chaque étape, la façon dont elle s'insère dans l'existant, et ce qui a été retenu ou écarté de la boîte à idées, avec les raisons.

## Travailler sur Filaire avec Claude Code

Depuis la 0.62, le dépôt porte ce qu'il faut pour continuer le développement dans Claude Code, sur le PC comme sur le web. `docs/claude-code.md` dit comment ouvrir le projet dans l'un et dans l'autre, ce qui s'y fait bien et ce qui ne s'y fait pas ; il a été écrit d'après la documentation de Claude Code, sans avoir pu y être essayé.

| Fichier | Rôle |
| --- | --- |
| `CLAUDE.md` | lu au début de chaque session : ce qu'est Filaire, compiler, essayer, les règles de la maison |
| `.claude/rules/` | des règles par dossier (`src/`, `resources/`, `web/`, `tests/`), lues quand on y travaille |
| `.claude/skills/` | trois marches à suivre : `/verifier`, `/livrer`, et celle du format des VI |
| `tools/` | les outils de vérification d'une version, jusque-là hors du dépôt : `tools/README.md` |
| `docs/etat.md` | où en est le projet, ce qui a vraiment tourné et où, ce qui est en suspens |
| `docs/feuille-de-route.md` | les lots à venir, dans l'ordre proposé, et leur contenu |
| `docs/face-avant.md` | les demandes pour la face-avant, mot pour mot, et ce qui est décidé |
| `docs/interface.md` | la demande pour l'interface de l'éditeur, mot pour mot, ce qui a été montré et choisi |
| `docs/verifications.md` | ce que chaque version a vérifié avant d'être livrée |

Les essais (`tests/`) sont écrits pour Linux : sous Windows, ils se jouent dans WSL ou dans une session cloud. Le PC sert à ce qui ne s'essaie que là — votre compilateur, Edge, et la fenêtre que le programme créera lui-même.
