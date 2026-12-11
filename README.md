# Filaire

Programmation visuelle par flot de données, à la manière de LabVIEW, qui **génère du C++ lisible et compile un exécutable**.

On dessine un diagramme : des blocs reliés par des fils typés. Filaire en déduit l'ordre d'exécution, écrit une fonction C++ par VI, appelle le compilateur et lance le programme. Le code généré est un vrai projet C++ : il se relit, se versionne et se recompile sans l'outil.

![L'éditeur : le projet d'exemple DemoSequence, après exécution](docs/apercu.png)

« Filaire » est un nom de travail. Version 0.15.0 : le prototype de bout en bout de la 0.1, les boucles et la condition de la 0.2, les tableaux de la 0.3, les variables de la 0.4, les structures qui règlent l'exécution (séquence, condition à plusieurs cas, désactivation) et la page des variables globales de la 0.5, les fils d'un cadre d'une séquence à un cadre suivant de la 0.5.1, le temps et les erreurs de la 0.6 (boucle cadencée, gestion d'erreur), le workspace et ses projets gérés depuis l'éditeur et les fils dont on choisit le tracé de la 0.7, la mise en page corrigée de la 0.7.1, le menu de pose rangé par familles, les blocs dont le nombre d'entrées se règle et le remplacement d'un bloc par un autre de la 0.8, les fils à travers les structures, la console interactive et les mathématiques de la 0.9, ses propres briques de la 0.10 (un sous-VI tiré d'une sélection, un nœud dont on écrit le code en C++, les erreurs du compilateur rendues au bloc qui les contient), les fonctions de base de la 0.11 (chaînes, fichiers texte et chemins, date et heure, arguments du programme et variables d'environnement, opérations sur les bits, entiers en hexadécimal et en binaire), le câblage au clic de la 0.12, avec ses points d'ancrage et ses branchements sur un fil, les variables à la fois entrée et sortie d'un VI et les blocs à exemplaires, l'éditeur dans sa propre fenêtre de la 0.13, sans console ni onglet de navigateur, les valeurs attendues de la 0.14 (la constante câblée sur l'entrée d'un sous-VI qui pilote une condition propose les cas de celle-ci), et maintenant le calcul sur des tableaux entiers, les vecteurs et les matrices.

## Ce que fait la version 0.15.0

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

**GCC et les espaces dans les chemins.** Installez MinGW dans un dossier dont le chemin ne contient pas d'espace : `C:\mingw64` plutôt que `C:\Program Files\mingw64`. Sinon l'édition de liens de GCC échoue avec `ld.exe: cannot find C:/Program` ; c'est un défaut connu de GCC (bogue driver/98175), qui touche n'importe quel programme et pas seulement Filaire. `build.bat` et Filaire le contournent quand Windows fournit un nom court pour le dossier (`C:\PROGRA~1`), en appelant g++ par ce nom court avec `-no-canonical-prefixes` ; un dossier sans espace reste le plus sûr.

**État des plateformes.** Tout est compilé et testé sous Linux, avec g++ 13 et clang++ 18. Sous Windows, les versions 0.2, 0.3, 0.6 puis 0.9.0 ont été compilées avec g++ (MinGW-w64) et utilisées avec succès : édition, boucles, tableaux, génération, compilation et exécution, fils à travers les structures, bloc « Exécuter une commande ». La 0.11.0 et la 0.12.0 y ont été compilées de même, sous Windows sur ARM. La 0.13 l'est moins : son application fenêtrée (sous-système Windows, recherche d'Edge dans le registre, fenêtre d'application, journal, boîte d'erreur) n'a été vérifiée ici que par le contrôle de syntaxe des branches Windows, et sa fenêtre avec Chromium sous Linux. Ce que la 0.10 a de propre à un compilateur : la lecture de ses messages d'erreur. Celle de g++ et de clang++ est vérifiée sur leurs vrais messages, sous Linux ; celle de MSVC ne l'est que sur des messages écrits à la main dans son format. Si une erreur de compilation n'arrive pas sur son bloc, la console la montre toujours telle quelle : signalez alors la ligne exacte. Restent à constater sous Windows : la liste des lecteurs dans le choix d'un dossier et l'ouverture d'un dossier dans l'Explorateur, relues mais dont rien ne dit qu'elles ont servi ; la précision d'une boucle cadencée mesurée de l'intérieur du programme (voir les limites) ; qu'un programme qui boucle sans fin disparaît bien quand on ferme Filaire ; et la voie MSVC (`build_msvc.bat`, compilation des projets avec `cl`), jamais essayée.

## Premier lancement

Sous Windows, double-cliquez sur `filaire.exe`. Ailleurs, lancez `./filaire`, ou `./filaire --app` pour une fenêtre d'application.

Filaire crée un dossier `workspace` à l'endroit où il est lancé, y dépose les projets d'exemple, puis ouvre l'éditeur. `filaire.exe` l'ouvre dans sa propre fenêtre, sans console : fermer cette fenêtre arrête Filaire, et le programme en cours d'exécution avec lui. `filaire-console.exe`, et `filaire` hors de Windows, l'ouvrent dans le navigateur (`http://127.0.0.1:8377/`) : la fenêtre de console doit alors rester ouverte, c'est elle qui fait tourner l'outil, et la fermer, ou Ctrl+C, l'arrête. Sans console, ce que Filaire y aurait écrit va dans un journal, `%LOCALAPPDATA%\Filaire\filaire.log`, réécrit à chaque lancement, et une erreur au démarrage s'affiche dans une boîte de dialogue.

Pour travailler dans un autre dossier : le menu « ⋯ » du panneau Workspace (« Ouvrir un autre workspace… », « Nouveau workspace… »), ou `filaire D:\mes_projets` au lancement.

Dans l'éditeur, appuyez sur **F5** : le projet actif, `Demo` au premier lancement, est généré, compilé puis exécuté, et la sortie s'affiche dans la console du bas. Le bouton **Aide** résume les gestes et les raccourcis.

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

Les exemples ne sont déposés d'office que dans le workspace du premier lancement. Ils s'ajoutent ensuite un par un, sous le nom de votre choix : menu « ⋯ » du panneau Workspace, « Ajouter un exemple… ». C'est la façon d'obtenir `DemoCode` dans un workspace créé avant la 0.10, ou une copie neuve d'un exemple que vous avez modifié.

## Poser, régler et remplacer des blocs

### Le menu de pose

Un clic droit sur un endroit libre de la feuille ouvre le menu de pose ; ce que l'on y choisit vient à cet endroit. Trois chemins mènent à un bloc, du plus court au plus long.

- **Son nom.** Le curseur est déjà dans le champ : quelques lettres, puis Entrée, posent le premier résultat. La recherche regarde le nom d'abord (son début, puis le début d'un mot, puis le reste), ensuite les mots-clés du bloc, le nom de sa famille et celui de son sous-groupe : « timer » trouve la boucle cadencée, « trigo » les fonctions trigonométriques. Les accents ne comptent pas.
- **Les derniers posés.** Sous le champ, les six blocs posés le plus récemment, que ce soit par ce menu ou depuis la palette de gauche.
- **Sa famille.** Une tuile par famille : Variables, Structures, Constantes, Numérique, Comparaison, Booléen, Chaîne, Tableau, Console, Temps, Erreurs, Sous-VI, puis une tuile par catégorie des bibliothèques de blocs du projet. La plaque de la famille s'ouvre à côté des tuiles dès que le pointeur s'attarde sur l'une d'elles, ou au clic ; ses blocs y sont rangés en sous-groupes, et la ligne du bas dit ce que fait le bloc survolé. Un clic sur un bloc le pose.

Les deux boutons à droite du champ choisissent la présentation : **tuiles**, ou **liste repliable**, une section par famille. Le choix, et les sections dépliées, se retiennent d'une fois sur l'autre.

Tout se fait aussi au clavier : les flèches déplacent un repère sur les tuiles et les blocs, Entrée ouvre une famille ou pose le bloc, Échap revient d'un pas (la plaque, puis le texte cherché, puis le menu).

![Le menu de pose : les tuiles des familles et la plaque « Numérique »](docs/menu.png)

La palette de la colonne de gauche range les blocs de la même façon ; on y prend un bloc en le glissant sur la feuille.

### Nombre d'entrées d'un bloc

Huit blocs acceptent autant d'entrées qu'on leur en donne, de 2 à 17 (de 1 à 16 pour Construire un tableau) : **Additionner**, **Multiplier**, **Max et min**, **Et**, **Ou**, **Concaténer**, **Concaténer des tableaux** et **Construire un tableau**. Plus besoin d'en mettre plusieurs en cascade. Trois façons de régler ce nombre :

- le menu du bloc (clic droit) : « Ajouter une entrée », « Retirer la dernière entrée » ;
- ses propriétés : le compteur « Nombre d'entrées » ;
- la **poignée** au milieu de son bord du bas, visible quand le pointeur est sur le bloc : on la tire vers le bas pour ajouter des entrées, vers le haut pour en retirer.

Les entrées s'ajoutent et se retirent par le bas. Retirer une entrée câblée emporte son fil, et l'éditeur le dit ; Annuler rend l'un et l'autre. Chaque entrée doit être câblée, comme sur tout bloc.

En C++, le bloc reste une seule ligne : `const double add_n4 = a + b + c + d;`, `std::max<double>({a, b, c})`, `std::vector<int32_t>{a, b, c}`.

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

## Les notions

**Workspace.** Un dossier qui contient un sous-dossier par projet.

**Projet.** Un dossier avec un manifeste `project.json`, ses VI, ses variables globales dans `globals.json` s'il en a, et éventuellement un dossier `blocs`. Un projet produit un exécutable qui porte son nom.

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
| un projet | Définir comme projet actif ; Nouveau VI, Variables globales ; Renommer, Dupliquer, Ouvrir le dossier du projet ; Supprimer |
| Variables globales | Ouvrir, Ajouter une variable globale |
| un VI | Ouvrir, Définir comme VI principal ; Renommer, Dupliquer ; Supprimer |

Renommer un projet renomme son dossier et son exécutable ; les VI ouverts suivent, modifications en cours comprises. Dupliquer un projet enregistre d'abord ses VI ouverts, puis copie son dossier sans le dossier `build`.

**Corbeille.** Supprimer un projet ou un VI ne l'efface pas : il est déplacé dans le dossier `.corbeille` du workspace, sous un nom qui porte la date et l'heure, par exemple `Banc (2026-12-08 18.45.12)` ou `Banc - Mesure (2026-12-08 18.45.12).vi.json`. Pour le récupérer, ressortez-le à la main et rendez-lui son nom. Filaire ne vide jamais ce dossier : il se supprime depuis l'explorateur de fichiers quand vous n'en avez plus besoin.

**Importer un projet.** « Importer un projet… » copie dans le workspace un dossier de projet rangé ailleurs : celui qui contient son `project.json`. L'original reste où il est, et son dossier `build` n'est pas copié.

**Changer de workspace.** « Ouvrir un autre workspace… » parcourt le disque : le dossier affiché est le dossier choisi, et un chemin peut être collé dans le champ du haut. « Nouveau workspace… » crée un dossier, vide : ajoutez-y un projet ou un exemple. Les modifications en cours sont d'abord proposées à l'enregistrement. Filaire retient le workspace quitté et celui où l'on arrive : les précédents sont proposés dans le menu, et l'outil relancé sans dossier reprend le dernier. Ce petit réglage est le seul fichier que Filaire écrit hors du workspace : `%APPDATA%\Filaire\filaire.json` sous Windows, `~/.config/filaire/filaire.json` ailleurs, ou le fichier que désigne la variable d'environnement `FILAIRE_CONFIG`.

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

Dans les propriétés, le champ « Nom » renomme la variable pour tous ses accès. Lui donner le nom d'une autre variable, du VI ou globale, les réunit : tous ses accès rejoignent l'autre (Ctrl+Z pour revenir en arrière).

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

Une entrée peut être écrite (le VI travaille alors sur sa copie, l'appelant ne voit rien) et une sortie peut être lue : ce sont des variables comme les autres. Les propriétés d'une écriture dans une entrée le rappellent, et proposent d'en faire une **entrée et sortie** : c'est elle qu'il faut pour un sous-VI qui modifie ce qu'on lui donne, un tableau auquel il ajoute des éléments par exemple. L'appelant câble la broche de droite là où il veut la valeur modifiée, sur un autre appel ou sur l'écriture de sa propre variable : un fil porte une valeur, et rien ne change dans le VI appelant sans un fil ou une écriture qui le dise. En C++, la fonction reçoit la variable par référence, `void vi_Ajout(std::vector<double>& points, double x)`. La portée d'une variable du VI se choisit entre locale, entrée, sortie, et entrée et sortie ; une globale ne se crée pas depuis un VI. Une variable n'a qu'une portée, que tous ses accès partagent : la changer sur un accès la change pour tous.

**Type.** « Automatique » par défaut : la variable prend le type de ce qu'on y écrit, flottant si un entier et un flottant s'y côtoient. Une entrée, une entrée et sortie et une globale ont toujours un type déclaré. Une variable peut être un tableau : son nom est alors entre crochets.

**Dans quel ordre.** C'est la question que posent les variables, puisqu'elles relient deux endroits du diagramme sans fil. La règle est celle de tout le diagramme : dans un cadre, un bloc attend ceux dont il reçoit un fil ; les autres s'exécutent **de gauche à droite, puis de haut en bas**. Donc :

- une lecture placée à gauche d'une écriture lit l'ancienne valeur ; placée à droite, la nouvelle ;
- une structure compte pour un bloc, à la place de son coin haut gauche : une lecture placée à droite d'une boucle voit ce que la boucle a écrit ;
- dans une boucle, chaque tour relit la variable : on y retrouve ce que le tour précédent a écrit, comme avec un registre à décalage ;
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
| Utilisation | Les VI qui la lisent et ceux qui y écrivent ; un clic ouvre le VI sur son premier accès. |

Dans un VI, une globale s'emploie comme une variable locale : posez une variable et choisissez-la dans sa liste (les globales y suivent celles du VI), ou prenez-la dans la palette sous « Variables existantes ». Les propriétés d'un accès à une globale montrent son type, sa valeur et sa description, et un bouton mène à la page.

Chaque modification de la page est enregistrée aussitôt dans `globals.json`, à la racine du projet : elle ne passe ni par « Enregistrer » ni par « Annuler ». Une globale encore utilisée par un VI ne se supprime pas ; la colonne « Utilisation » dit où la chercher.

Un projet de la version 0.4, dont les globales étaient dans `project.json`, s'ouvre tel quel ; elles passent dans `globals.json` à leur première modification.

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

Une structure qui a plusieurs diagrammes n'en montre qu'un à la fois : son nom est dans la légende, entre deux flèches ◂ ▸ qui passent au précédent et au suivant. La séquence à plat fait exception, elle les montre tous.

**Tunnels.** Un fil ne traverse pas un bord : il y passe par un tunnel, le petit carré posé sur le bord. Vous n'avez pas à le créer : tirez le fil d'une broche à l'autre, de part et d'autre du bord, et le tunnel apparaît ; il est réutilisé si la même source entre une seconde fois. Les données entrent par le bord gauche et sortent par le bord droit.

- Un tunnel d'entrée (carré plein) donne la même valeur à chaque itération d'une boucle, à chaque cas d'une condition, à chaque cadre d'une séquence.
- Un tunnel de sortie d'une boucle (carré plein) donne la valeur de la dernière itération. Si une boucle For ne s'exécute pas, il donne 0, faux, une chaîne vide ou un tableau vide. Exception : la valeur qui ne fait que traverser la boucle (voir ci-dessous) en sort telle qu'elle y est entrée.
- Un tunnel de sortie d'une condition doit être câblé dans tous ses cas ; celui d'une séquence, dans un seul de ses cadres ; celui d'une désactivation, dans le cadre qui s'exécute ; celui d'une gestion d'erreur, dans « Essayer », et dans « En cas d'erreur » quand ce cadre attrape l'erreur.
- Sur une boucle, un tunnel peut aussi **indexer** un tableau (carré évidé, entre crochets) : voir « Tableaux » ci-dessous.
- Dans une séquence, un fil va aussi d'un cadre à un cadre suivant : il franchit le trait qui les sépare par un **passage** (carré évidé, marqué d'un chevron). Voir « Séquence » ci-dessous.

**Registre à décalage.** C'est la mémoire d'une boucle, pour un cumul, un maximum ou un état : la valeur câblée sur la borne de droite pendant une itération ressort par la borne de gauche à l'itération suivante. À gauche et dehors se câble la valeur initiale ; sans elle, le registre part de 0, faux ou chaîne vide à chaque exécution de la boucle. À droite et dehors se lit la valeur finale. Un registre s'ajoute par un clic droit sur le bord de la boucle. Son type est celui de la valeur initiale, élargi en flottant si la valeur renvoyée est flottante.

**Dans l'éditeur.**

- Glisser un bloc dans un cadre l'y fait entrer, le glisser dehors l'en sort ; ses fils sont refaits à travers les bords. Le cadre visé est mis en évidence pendant le déplacement.
- Poser ou déplacer une structure sur des blocs fait entrer ceux qu'elle recouvre.
- Clic droit sur une sélection : « Placer dans une boucle », « dans une condition », « dans une séquence », « dans une boucle cadencée », « dans une gestion d'erreur », ou « Désactiver ce code ».
- Clic droit sur le bord d'une structure : ce qui lui est propre, registre à décalage d'une boucle, cas d'une condition, cadres d'une séquence, état d'une désactivation. Le clic droit à l'intérieur d'un cadre, lui, cherche un bloc à y poser.
- Le même menu sépare deux suppressions. « Supprimer avec son contenu » (touche Suppr) retire tout. « Retirer la boucle, garder son contenu » ne retire que le cadre : les blocs restent à leur place sur la feuille, et les fils qui passaient par un tunnel, un registre à décalage ou un passage sont refaits en direct. Une boucle et une séquence gardent tout leur contenu (une séquence empilée est d'abord mise à plat, pour que ses cadres ne se recouvrent pas) ; une condition, une désactivation et une gestion d'erreur gardent le cadre affiché, et l'éditeur prévient avant de supprimer les autres s'ils ne sont pas vides. Les fils reliés aux bornes propres à la structure (`i`, `N`, condition d'arrêt, sélecteur) n'ont plus d'objet : l'éditeur dit combien il en a retiré. Un tunnel indexé reliait un tableau à un élément : son fil est gardé, et la liste d'erreurs dira si les types s'accordent encore.
- Une structure se déplace par son bord ou sa légende et se redimensionne par son coin bas droit. Elle s'agrandit d'elle-même quand son contenu approche du bord, en écartant ses voisins.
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

Câblez un entier ou une chaîne sur le sélecteur d'une condition : elle devient un aiguillage. Le cas Vrai devient le cas `1` ; le cas Faux, le cas `0` et le cas par défaut (`"Vrai"` et `"Faux"` pour une chaîne). Le réglage « Sélecteur » des propriétés fait la même chose à la main.

- Chaque cas porte une **liste de valeurs** : `1, 2, 3` pour un entier ; `marche, "arrêt, net"` pour une chaîne, les guillemets servant à un texte qui contient une virgule, ou à la chaîne vide `""`. Elles se saisissent dans les propriétés, ou par un double-clic sur la légende de la condition.
- Un cas, et un seul, est le **cas par défaut** : il reçoit toutes les valeurs que les autres ne citent pas. Il peut n'avoir aucune valeur à lui.
- Une valeur ne mène qu'à un cas : la donner à un cas la retire de celui qui l'avait, et l'éditeur le signale.
- Clic droit sur le bord : ajouter un cas, dupliquer le cas affiché avec son contenu, le supprimer, en faire le cas par défaut.
- Un flottant câblé sur un sélecteur entier est arrondi au plus proche. Les chaînes se comparent exactement, majuscules et accents compris.
- Câbler un autre type sur le sélecteur d'une condition déjà remplie ne la convertit que si rien ne s'y perd. Sinon l'erreur de type le signale, et le choix reste dans les propriétés ; revenir à un booléen ne garde que les deux premiers cas, et le demande avant d'en supprimer qui contiennent des blocs.

### Valeurs attendues

Les valeurs des cas d'une condition sont celles qu'attend son sélecteur. Filaire les propose à la constante qu'on y câble, et plus loin : à la constante câblée sur l'appel d'un sous-VI dont une entrée pilote la condition. Un sous-VI `Choix` dont l'entrée `mode` aiguille entre les cas `"marche"`, `"arrêt"` et `"pause"` attend ces trois valeurs, et la constante posée sur son appel les propose.

- **Créer la constante** : clic droit sur l'entrée, « Créer une constante ». Elle prend la première valeur attendue, et leur liste s'ouvre sous elle : un clic, ou les flèches et Entrée, en choisit une autre.
- **Changer de valeur** : la constante porte un chevron ▾, comme une variable ; un clic dessus, ou un double-clic sur la constante, rouvre la liste.
- **Une autre valeur** se saisit toujours, dans le champ en tête de la liste : la saisie filtre les valeurs, et la dernière ligne, « Utiliser « … » », prend ce qui est écrit. La condition envoie une valeur qu'aucun cas ne cite à son cas par défaut.
- **Jusqu'où** : l'entrée peut atteindre le sélecteur par un tunnel d'entrée, dans une boucle ou une autre structure, ou par l'entrée d'un autre sous-VI qui l'attend lui-même ; elle attend alors les valeurs de toutes les conditions qu'elle pilote, dans l'ordre où elles se présentent. Une valeur transformée en chemin (par « Majuscules », par exemple) n'est plus la même : elle n'est plus suivie.
- **Blocs écrits en C++** : leur définition peut déclarer les valeurs qu'attend une entrée (`values`, voir « Écrire ses propres blocs en C++ »). Un sous-VI dont une entrée y est câblée les attend aussi.

Ce n'est qu'une aide à la saisie : le programme généré est le même qu'avant.

### Désactivation

Elle met une partie du diagramme de côté, comme on met du code en commentaire. Sélectionnez des blocs, clic droit, « Désactiver ce code » : ils se retrouvent dans le cadre **Actif** d'une structure désactivée, hachurés. Ils restent sur le diagramme et restent vérifiés, mais rien n'en est généré ; une erreur qui s'y trouve devient un avertissement, précédé de « Code désactivé », et n'empêche plus de compiler.

| État | Ce qui s'exécute |
| --- | --- |
| Désactivée | Le cadre Inactif : vide le plus souvent, ou ce qui doit remplacer le code mis de côté. |
| Activée | Le cadre Actif. |
| Selon le mode Débogage | Le cadre Actif quand la case « Débogage » de la barre d'outils est cochée (`--debug` en ligne de commande), le cadre Inactif sinon. |

Un clic sur l'état, dans la légende, active ou désactive la structure ; les trois états sont dans ses propriétés et dans le menu de son bord. Le cadre qui ne s'exécute pas est hachuré : en état « selon Débogage », le hachurage suit la case de la barre d'outils.

Un tunnel de sortie se câble dans le cadre qui s'exécute, et dans les deux quand l'état suit le mode Débogage. Les deux cadres ne se relient pas par un fil.

### Boucle While : arrêter ou continuer

La boucle While s'arrête quand sa condition est vraie. « Continuer si vrai », dans ses propriétés ou dans le menu de son bord, en inverse le sens : la borne devient une flèche verte qui reboucle, et la boucle tourne tant que la condition est vraie.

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

## Console : afficher, demander, lancer des commandes

La famille **Console** range ses blocs en trois groupes.

| Bloc | Ce qu'il fait |
| --- | --- |
| **Afficher** | Écrit une valeur, suivie d'un retour à la ligne. |
| **Afficher sans retour à la ligne** | Écrit une valeur et reste sur la ligne : le prochain affichage vient à la suite. |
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

**Une réponse qui ne convient pas est redemandée**, avec un mot d'explication : « Un nombre est attendu, par exemple 12 ou 3,5. »

**S'il n'y a plus rien à lire**, une demande lève une erreur, de code −2 : « plus rien à lire au clavier : la saisie est terminée ». Rien ne l'attrape : le programme s'arrête en l'affichant. Une gestion d'erreur l'attrape comme une autre, et le programme continue. « Attendre la touche Entrée », elle, continue sans attendre. C'est ce qui évite qu'un programme qui redemande « tant que la réponse est vide » tourne sans fin quand personne n'est là pour répondre.

**Ordre.** Ces blocs n'ont souvent aucun fil entre eux : ils s'exécutent alors de gauche à droite, puis de haut en bas, comme tous les autres. Deux demandes placées l'une sous l'autre, à gauche de leurs affichages, sont donc posées toutes les deux avant le premier affichage. Pour un dialogue pas à pas, alignez les blocs de gauche à droite, rangez-les dans les cadres d'une séquence, ou faites passer un fil de l'un à l'autre. La touche O montre le rang de chacun.

**Dans l'éditeur.** Sous la console, un champ reçoit la saisie destinée au programme en cours : Entrée, ou « Envoyer », la lui transmet. Ce que vous avez saisi s'inscrit dans la console à la suite de l'invite, en gras. Quand le programme écrit une invite et attend, le champ se met en évidence et prend le clavier, sauf si vous êtes en train d'écrire ailleurs. Flèche haut et flèche bas rappellent les lignes déjà envoyées. « Fin de saisie » (ou Ctrl+D dans le champ vide) dit au programme qu'il n'y a plus rien à lire. Le champ est inactif tant qu'aucun programme ne s'exécute.

**En ligne de commande.** Sous Linux et macOS, `filaire run <projet>` donne son entrée au programme : ce que vous tapez dans le terminal, ou un fichier (`filaire run Banc < reponses.txt`). Sous Windows, `filaire run` lance le programme sans console et son entrée reste vide : pour un programme qui pose des questions, passez par l'éditeur, ou lancez l'exécutable lui-même, `<projet>\build\bin\<projet>.exe`, dans une fenêtre de commandes.

**Commandes.** La commande est confiée à `cmd.exe` sous Windows, à `/bin/sh` ailleurs : elle s'écrit comme dans une fenêtre de commandes (`dir /b *.csv`, `ping -n 1 192.168.0.10`, `python mesure.py --voie 2`). Le programme attend qu'elle ait fini. Son code de sortie vaut 0, d'ordinaire, quand tout s'est bien passé ; −1 si elle n'a pas pu être lancée. « Exécuter une commande » ne rend que la sortie standard : ajoutez `2>&1` à la fin de la commande pour y joindre les messages d'erreur. Une commande lancée hérite de l'entrée du programme : si elle lit le clavier, c'est elle qui reçoit ce que vous saisissez.

**Arguments.** Sans le bloc « Arguments du programme », l'exécutable n'accepte en options que les entrées du VI principal (`--nom=valeur`), et refuse le reste. Avec lui, le programme lit ses arguments lui-même : rien n'est refusé, `--help` lui revient, et les entrées du VI principal se règlent toujours par `--nom=valeur`. Dans l'éditeur, ils se saisissent dans le champ « Arguments du programme », au-dessus de la console.

**Environnement.** Une variable modifiée l'est pour le programme et pour les commandes qu'il lance ensuite, pas pour la fenêtre d'où il a été lancé. Un nom vide, ou qui contient « = », lève une erreur de code −4.

En C++ : `flrt::ask_f64(invite, "VI « Main », bloc n5")`, `flrt::capture_command(commande, sortie)`, `flrt::run_command(commande)`, `flrt::program_arguments()`, `flrt::environment_variable(nom, valeur)`.

## Mathématiques

La famille **Numérique** compte 45 blocs, en cinq groupes.

| Groupe | Blocs |
| --- | --- |
| Opérations | Additionner, Soustraire, Multiplier, Diviser, Quotient et reste, Incrémenter, Décrémenter, Opposé, Valeur absolue, Max et min, **Signe**, **Limiter**, **Inverse**, Nombre aléatoire |
| Puissances et logarithmes | **Carré**, Racine carrée, **Racine cubique**, **Racine n-ième**, Puissance, Exponentielle, Logarithme népérien, Logarithme décimal, **Logarithme binaire**, **Logarithme en base N** |
| Trigonométrie | Sinus, Cosinus, Tangente, **Arc sinus**, **Arc cosinus**, **Arc tangente**, Arc tangente (y, x), **Hypoténuse**, **Degrés en radians**, **Radians en degrés** |
| Hyperboliques | **Sinus**, **Cosinus** et **Tangente hyperboliques**, et leurs inverses : **Argument sinus**, **cosinus** et **tangente hyperbolique** |
| Arrondis et conversions | Arrondir, Arrondir vers −∞, Arrondir vers +∞, Vers entier (I32), Vers flottant (DBL) |

En gras, ceux de la 0.9. S'y ajoutent la constante **e** (famille Constantes) et, dans la famille Comparaison, **Pas un nombre ?** et **Nombre fini ?**.

- Les angles sont en radians ; les deux blocs de conversion font le pont avec les degrés.
- Signe, Carré et Limiter gardent le type de ce qu'ils reçoivent : un entier reste un entier.
- « Limiter » ramène une valeur entre deux limites ; données à l'envers, elles sont remises dans l'ordre.
- « Logarithme en base N » prend la base 10 si rien n'y est câblé ; « Racine n-ième » la racine carrée. La racine n-ième d'un nombre négatif existe quand n est un entier impair : celle de −8, pour n = 3, vaut −2.
- **Hors de son domaine, une fonction ne lève pas d'erreur** : elle rend « pas un nombre » (arc sinus de 2, logarithme de −1, racine carrée de −8), ou l'infini (inverse de 0). « Pas un nombre ? » et « Nombre fini ? » permettent de le tester, et « Lever une erreur si » d'en faire une erreur.
- Dans le menu de pose et la palette, les noms d'usage mènent aux blocs : « arcsin », « asin », « sh », « argth », « log base », « clamp ».

**Sur des tableaux.** Ces blocs s'appliquent aussi à des tableaux de nombres, élément par élément (0.15) : voir « Calcul sur des tableaux entiers », plus bas. Seuls Quotient et reste, Max et min et Nombre aléatoire ne le font pas.

Les nombres complexes sont à la feuille de route ; les vecteurs et les matrices ont leur famille, « Algèbre ».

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

Ces blocs s'adaptent au type des éléments : « Indexer un tableau » rend un flottant pour un tableau de flottants, une rangée pour un tableau à deux dimensions. « Égal ? », « Différent ? » et « Sélectionner » acceptent aussi des tableaux.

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
| « Additionner » une matrice et `0,5` | la matrice, chaque élément augmenté de 0,5 |

- Tous les blocs de la famille Numérique le font, sauf Quotient et reste, Max et min et Nombre aléatoire ; de même « Pas un nombre ? » et « Nombre fini ? », qui rendent un tableau de booléens. Les comparaisons (« Supérieur ? »…) et les blocs booléens ne le font pas : « Égal ? » compare deux tableaux en entier.
- Les tableaux câblés sur un même bloc ont le même nombre de dimensions : un vecteur et une matrice lèvent une erreur de type. Leurs tailles peuvent différer : le résultat a celle du plus court, rangée par rangée pour une matrice, comme dans LabVIEW.
- Les types suivent les mêmes règles qu'avec des nombres : des entiers donnent des entiers, un entier et un flottant donnent des flottants ; « Diviser » et « Racine carrée » rendent toujours des flottants.
- Le C++ généré applique l'expression du bloc à chaque élément, par `flrt::map_n`, sans boucle visible ni copie de plus : `flrt::map_n([](double e0, double e1) -> double { return e0 + e1; }, mesures, 0.5)`.

## Algèbre

La famille **Algèbre** (0.15) traite les tableaux de flottants comme des vecteurs, à une dimension, et comme des matrices, à deux dimensions, rangée par rangée.

| Groupe | Blocs |
| --- | --- |
| Vecteurs | Produit scalaire, Produit vectoriel (en trois dimensions), Norme, Vecteur unitaire, Angle entre deux vecteurs (en radians) |
| Matrices | Constante matrice, Produit de matrices, Matrice fois vecteur, Transposée, Matrice identité, Dimensions d'une matrice, Trace, Déterminant, Matrice inverse, Résoudre un système |

- **Constante matrice** : un double-clic la saisit, une rangée par ligne, ses valeurs séparées par un espace ou un point-virgule (`4 7`, puis `2; 6`). Une matrice peut aussi venir d'une variable de type « tableau à deux dimensions ».
- **Dimensions** : une matrice a des rangées de même longueur. Des dimensions qui ne s'accordent pas lèvent une erreur de **code −5**, dont le message dit le calcul et les dimensions reçues : « produit de matrices : 2 × 3 par 2 × 2 (la première doit avoir autant de colonnes que la seconde a de rangées) ». Contrairement à un indice hors d'un tableau, il n'y a pas là de résultat raisonnable à rendre en silence.
- **Calcul impossible** : l'inverse d'une matrice singulière, la solution d'un système qui n'en a pas d'unique, la direction d'un vecteur nul lèvent une erreur de **code −6**. Le déterminant d'une matrice singulière vaut simplement 0.
- **Méthode** : élimination de Gauss avec recherche partielle du pivot, pour le déterminant, l'inverse (Gauss-Jordan) et la résolution. Une matrice est tenue pour singulière quand un pivot ne dépasse pas n · ε fois son plus grand coefficient.
- Une gestion d'erreur attrape ces erreurs comme les autres : son cadre « En cas d'erreur » lit le code et le message.
- Les fonctions sont dans `fl_algebra.h`, copié dans `build/gen` avec le reste du runtime : un bloc écrit en C++ peut s'en servir (`flrt::solve_system`, `flrt::determinant`…).

## Chaînes

Une chaîne est du texte en UTF-8. **Positions et longueurs se comptent en caractères** : « é » est un caractère, bien qu'il occupe deux octets, et la première position est 0. « Taille en octets » donne, elle, la place du texte en mémoire ou dans un fichier.

| Groupe | Blocs |
| --- | --- |
| Assembler et découper | Concaténer, **Joindre**, **Découper**, **Sous-chaîne**, **Fin de ligne**, **Tabulation** |
| Mesurer et rechercher | Longueur de chaîne, **Taille en octets**, **Rechercher**, **Contient ?**, **Commence par ?**, **Finit par ?** |
| Modifier | **Remplacer**, **Supprimer les espaces**, **Majuscules**, **Minuscules** |
| Convertir | Nombre en chaîne, Chaîne en nombre, **Entier en chaîne**, **Chaîne en entier**, **Code d'un caractère**, **Caractère d'un code**, **Formater un nombre** |

- « Joindre » met bout à bout les éléments d'un tableau, séparés par « ; » si rien d'autre n'est câblé ; un tableau de nombres ou de booléens s'écrit comme par « Afficher » : `[1.5, 2]` donne `1.5;2`. « Découper » fait l'inverse : deux séparateurs de suite encadrent un morceau vide, comme dans un fichier CSV ; avec un séparateur vide, la chaîne se coupe aux espaces, tabulations et fins de ligne, sans morceau vide.
- « Sous-chaîne » prend une longueur à partir d'une position, jusqu'au bout si la longueur est négative. Avec plusieurs exemplaires, elle découpe des champs de largeur fixe : un début non câblé reprend où la sous-chaîne précédente s'arrête (câblez alors les longueurs). « Rechercher » rend la position de la première occurrence à partir d'un départ, −1 si la chaîne ne la contient pas. « Remplacer » remplace toutes les occurrences, et rend leur nombre.
- « Formater un nombre » arrondit au nombre de décimales demandé, de 0 à 17 ; « virgule décimale » écrit `3,14`, ce qu'attend Excel en français.
- « Entier en chaîne » écrit dans une base de 2 à 36 (16 si rien n'est câblé), en au moins autant de chiffres que demandé, précédé de `0x`, `0b` ou `0o` si on le veut. Hors de la base 10, c'est le motif de 32 bits qui s'écrit : −1 donne `FFFFFFFF` en base 16. « Chaîne en entier » lit le décimal, ou `0x…` et `0b…` en base 0 ; elle rend aussi si la lecture est valide (sinon, l'entier vaut 0).
- Majuscules et minuscules suivent les alphabets latin (accents, œ, ÿ…), grec et cyrillique, caractère pour caractère.
- « Fin de ligne » et « Tabulation » fournissent les deux caractères qu'une constante chaîne ne permet pas de saisir.
- Aucun de ces blocs ne lève d'erreur : une position hors de la chaîne donne une sous-chaîne vide, −1, ou rien.

**Changement de comportement.** « Longueur de chaîne » comptait des octets jusqu'à la 0.10 ; elle compte maintenant des caractères. Un programme qui s'en servait pour mesurer la place d'un texte passe à « Taille en octets ».

## Bits, hexadécimal et binaire

La famille **Bits** travaille sur l'entier 32 bits vu comme son motif, en complément à deux : le bit 0 est celui de poids faible, le bit 31 celui du signe.

| Groupe | Blocs |
| --- | --- |
| Opérations | **Et**, **Ou** et **Ou exclusif bit à bit**, dont le nombre d'entrées se règle ; **Non bit à bit**, **Décaler à gauche**, **Décaler à droite**, **Rotation** |
| Bits et champs | **Tester un bit**, **Changer un bit**, **Inverser un bit**, **Compter les bits à 1**, **Extraire un champ**, **Insérer un champ** |
| Octets | **Octets en entier**, **Entier en octets** : de l'octet 3, de poids fort, à l'octet 0 |

- Un décalage de 32 rangs ou plus ne laisse rien ; un décalage négatif se fait dans l'autre sens. « Décaler à droite » fait entrer des zéros, ou, si « garder le signe », des copies du bit de signe : −8 donne alors −4.
- Un champ se désigne par la position de son bit de poids faible et par sa largeur : le champ de 4 bits en position 4 de `0xA5` vaut `0xA`.
- « Tester un bit », « Changer un bit », « Inverser un bit », « Extraire un champ » et « Insérer un champ » se répètent par exemplaires : un registre se décode en un seul bloc, une position non câblée suivant la précédente (voir « Blocs à exemplaires »).
- Une position hors de 0 à 31 ne change rien, et un bit qui n'existe pas n'est pas à 1.

**Afficher un entier en hexadécimal ou en binaire.** Dans ses propriétés, une constante entière, une variable entière d'un VI ou une variable globale entière a un choix **Affichage** : décimal, hexadécimal, binaire. La constante se montre alors `0x0FFF` ou `0b0101_1010` sur le diagramme ; la variable, sa valeur initiale ; une sortie du VI principal s'affiche ainsi à la fin du programme (`masque = 0x0FFF`), et le C++ généré écrit la valeur de même (`0x0FFF`, `0b0101'1010`). Un entier négatif se montre par son motif : `0xFFFFFFF0` pour −16. La valeur enregistrée reste un nombre ; « Afficher » écrit toujours en décimal, « Entier en chaîne » dans la base voulue.

**Saisir un entier en hexadécimal ou en binaire**, quel que soit l'affichage : `0x1F`, `0b0101_1010` (le `_` sépare des groupes, entre deux chiffres), `-0x10`. C'est vrai dans l'éditeur, pour une option du programme (`--masque=0xFF`) et pour « Demander un entier ». Écrit sans signe, `0xFFFFFFFF` est le motif de −1 ; un nombre qui ne tient pas sur 32 bits est refusé.

## Fichiers et chemins

La famille **Fichiers** range ses blocs en trois groupes.

| Groupe | Blocs |
| --- | --- |
| Chemins | **Dossier du projet**, **Dossier de l'exécutable**, **Dossier courant**, **Dossier temporaire**, **Dossier personnel**, **Chemin absolu**, **Construire un chemin**, **Découper un chemin**, **Changer l'extension** |
| Lire et écrire | **Lire un fichier texte**, **Lire les lignes**, **Écrire un fichier texte**, **Écrire les lignes**, **Ajouter au fichier** |
| Dossiers et fichiers | **Existe ?**, **Taille d'un fichier**, **Lister un dossier**, **Créer un dossier**, **Copier un fichier**, **Renommer ou déplacer**, **Supprimer un fichier** |

- **Chemins.** Un chemin est une chaîne, accents compris. « Dossier du projet » est celui du projet quand l'exécutable est à sa place, dans `build/bin` : c'est là que ranger les fichiers qui vont avec le projet. « Construire un chemin » réunit ses morceaux par le séparateur du système (`\` sous Windows) ; un morceau vide est sauté, un chemin absolu repart de lui-même. Un chemin relatif part du dossier courant.
- **Lire.** Un fichier se lit en entier. Il est lu en UTF-8, ou en UTF-16 s'il commence par l'indiquer, comme ceux qu'écrit PowerShell ; un fichier qui n'est pas de l'UTF-8 valide est lu comme du Windows-1252, l'encodage des « CSV (séparateur : point-virgule) » d'Excel et de l'ancien Bloc-notes. « Lire les lignes » rend un tableau, sans les fins de ligne (`\n` ou `\r\n`).
- **Écrire.** « Écrire un fichier texte » crée le fichier ou remplace son contenu, avec le texte tel quel ; « Écrire les lignes » y met une ligne par élément d'un tableau, de chaînes ou de nombres ; « Ajouter au fichier » écrit à la fin, créant le fichier s'il le faut, et passe à la ligne si « à la ligne », vrai si rien n'y est câblé : c'est le bloc d'un journal. Les fins de ligne écrites sont des `\n`, que lisent le Bloc-notes, Excel et LabVIEW. « BOM » fait précéder le texte de l'indicateur qu'Excel attend pour lire les accents d'un `.csv` en UTF-8.
- **Ordre.** Les blocs qui écrivent, ainsi que « Créer un dossier », rendent le chemin reçu : un fil tiré de là vers le bloc suivant fixe l'ordre des opérations. « Copier un fichier » rend le chemin de la copie, « Renommer ou déplacer » le nouveau chemin.
- **Dossiers.** « Lister un dossier » rend les noms des fichiers et des sous-dossiers qui suivent le motif, triés : `*` pour une suite de caractères, `?` pour un caractère, plusieurs motifs séparés par des points-virgules (`*.csv;*.txt`), majuscules et minuscules confondues. « Créer un dossier » crée aussi ceux qui le contiennent, et ne fait rien s'il existe. « Copier un fichier » et « Renommer ou déplacer » acceptent pour destination un dossier existant, où l'élément garde son nom ; une copie ne remplace un fichier existant que si « remplacer », un déplacement jamais. « Supprimer un fichier » supprime un fichier ou un dossier vide, et rend faux s'il n'y avait rien à supprimer.
- **Erreurs.** Une opération qui échoue lève une erreur de code −3, dont le message dit quoi, où et pourquoi : « impossible de lire le fichier « C:\essais\mesures.csv » : introuvable ». Une gestion d'erreur l'attrape comme une autre.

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

## Nœud de code C++

Quand un calcul s'écrit plus vite qu'il ne se câble, ou qu'il vous faut une fonction de la bibliothèque standard, écrivez-le : le **nœud de code C++**, rangé avec les structures, est un bloc dont le corps est du texte.

![L'exemple DemoCode : une faute de frappe dans le texte d'un nœud, et l'erreur du compilateur revenue sur sa ligne](docs/code.png)

- **Ses broches sont les variables du code.** Les entrées sont à gauche, les sorties à droite, et leur nom se lit dans la marge : le texte lit `x`, il écrit dans `y`. Une sortie vaut 0, faux, une chaîne ou un tableau vide tant que le texte n'y a rien rangé.
- **Écrire** : un double-clic sur le nœud ouvre son texte. Tab indente, Maj+Tab désindente, Entrée garde le retrait de la ligne. Ctrl+Entrée ou un clic ailleurs valide, Échap abandonne. F5, depuis le texte, le valide puis lance le programme.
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

Le texte ne voit que ses broches : ni les autres blocs, ni les variables du VI. Pour lire une variable, câblez-la sur une entrée. Les types des broches sont ceux du code généré : `double`, `int32_t`, `bool`, `std::string`, `std::vector<…>` pour un tableau. Une entrée simple est une copie, que le texte peut modifier ; une chaîne ou un tableau en entrée ne se modifient pas.

L'analyse refuse, avec la ligne, ce qui déferait le code autour du nœud : une accolade, une parenthèse ou un crochet dépareillés, un commentaire `/*` resté ouvert. Tout le reste est l'affaire du compilateur.

Le nœud de code est fait pour quelques lignes. Une fonction que plusieurs VI emploient a sa place dans un bloc écrit en C++ (voir « Écrire ses propres blocs en C++ ») : elle se pose alors comme n'importe quel bloc.

### Les erreurs du compilateur

L'analyse de Filaire vérifie le diagramme, pas le C++ que vous écrivez : c'est le compilateur qui le lit. Quand il refuse une ligne, Filaire retrouve le bloc d'où elle vient :

- l'erreur est dans l'onglet **Erreurs**, précédée de « Compilation » ; un clic dessus montre le bloc ;
- le bloc est marqué comme pour une erreur du diagramme, et son message se lit au survol et dans ses propriétés ;
- pour un nœud de code, l'erreur dit la **ligne de son texte**, qui est surlignée ; un clic sur l'erreur ouvre le texte, cette ligne sélectionnée ;
- la console garde la sortie complète du compilateur, telle qu'il l'a écrite.

Cela vaut pour tous les blocs, et d'abord pour les vôtres : une erreur dans le gabarit d'un bloc du projet arrive sur le bloc posé ; une erreur dans un de ses en-têtes aussi, quand le compilateur dit d'où elle vient, et le message garde alors le fichier et la ligne. Ce qui n'appartient à aucun bloc (un fichier `.cpp` du dossier `blocs`, une fonction déclarée mais jamais définie) reste une erreur du projet.

Ces erreurs décrivent le diagramme tel qu'il a été compilé : celles d'un VI s'effacent dès que vous le modifiez, les autres à la compilation suivante. Les avertissements du compilateur suivent le même chemin.

## Ce qui est généré

Pour le projet `Demo`, dans `Demo/build` :

```
gen/main.cpp           point d'entrée : lit les options, appelle vi_Main, affiche les sorties
gen/vi_Main.h .cpp     une paire de fichiers par VI nécessaire au VI principal
gen/vi_Moyenne.h .cpp
gen/fl_globals.h .cpp  les variables globales et les constantes du projet, s'il en a
gen/fl_runtime.h       petite bibliothèque d'exécution, en-tête seul
gen/fl_text.h          ses fonctions de chaînes, incluses par les VI qui s'en servent
gen/fl_files.h         ses chemins et ses fichiers, de même
gen/CMakeLists.txt     pour recompiler le code généré sans l'outil
bin/Demo(.exe)         l'exécutable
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
| `style` | `block` (par défaut), `operator` (petit bloc avec un `symbol`) ou `const`. |
| `inputs`, `outputs` | Broches : `id`, `name`, `type`. Une entrée avec `default` est facultative. Une entrée avec `values` (`["DC", "AC"]`, des valeurs de son type) les propose à la constante qu'on y câble, sans interdire d'en saisir une autre. Les dernières entrées peuvent être répétables, et une sortie se répéter avec elles : voir ci-dessous. |
| `repeatName` | Facultatif, pour une entrée répétable ou un groupe répété : le nom d'un exemplaire, `{"one": "un indice", "many": "indices"}`, que reprennent le menu, les propriétés et les messages (« Ajouter un indice », « Nombre d'indices »). Sans lui, un bloc dont seule la dernière entrée se répète parle de ses entrées (« Nombre d'entrées », en comptant les autres), et un groupe, d'exemplaires. |
| `fold` | Facultatif, pour un groupe répété : l'entrée qui reçoit le résultat de l'exemplaire précédent (voir ci-dessous). |
| `map` | Facultatif : `true` pour un bloc à une seule sortie, défini par `expr`, dont les entrées sont des nombres simples (`i32`, `f64`, `num`). Il s'applique alors aussi à des tableaux, élément par élément, comme les blocs de la famille Numérique : `"map": true, "expr": "$g * $x"` multiplie chaque élément d'un tableau par le gain. |
| `params` | Valeurs réglées dans les propriétés du bloc plutôt que câblées. |
| `expr` | Expression C++ d'un bloc à une seule sortie. |
| `code` | À la place de `expr` : liste d'instructions C++, pour plusieurs sorties ou aucune. |
| `includes` | En-têtes nécessaires, écrits `<ainsi>` ou `"ainsi"`. |

Types : `bool`, `i32`, `f64`, `string`, suivis de `[]` pour un tableau (`f64[]`, `i32[][]`), et deux types génériques. Avec `num`, les broches concernées prennent le type numérique commun des entrées câblées ; avec `any`, elles acceptent n'importe quel type, le même pour toutes. `any[]` désigne un tableau dont l'élément est ce type commun, `num[]` un tableau de nombres : « Ajouter un élément » déclare ainsi `any[]` pour son tableau et `any` pour son élément.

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

Avec trois entrées câblées à `a`, `b` et `c`, l'expression devient `banc::moyenne({a, b, c})`, que reçoit par exemple une fonction `double moyenne(std::initializer_list<double>)`. Les exemplaires partagent le type de la broche ; sur une broche générique, ils s'accordent sur un type commun comme le font deux entrées `num`. `repeat` est réservé : ni une broche ni un paramètre ne peuvent porter ce nom.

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
filaire gen    <projet>
filaire build  <projet> [--toolchain gcc|clang|msvc] [--debug]
filaire run    <projet> [--toolchain ...] [--debug] [-- arguments du programme]
filaire diagnose <projet> <fichier>
filaire toolchains
```

Sous Windows, la ligne de commande passe par `filaire-console.exe`. `filaire.exe`, application fenêtrée, n'a pas de console à lui : lancé d'un terminal, il y écrit, mais le terminal ne l'attend pas et rend la main aussitôt.

`--app` ouvre l'éditeur dans une fenêtre d'application (le navigateur installé, Edge, Chrome ou Chromium, en mode application) et arrête Filaire quand elle se ferme ; `--navigateur` l'ouvre dans un onglet du navigateur par défaut ; `--no-browser`, nulle part. Sans option, `filaire.exe` ouvre une fenêtre d'application, `filaire-console.exe` et `filaire` un onglet. Sans `<workspace>`, l'éditeur reprend le dernier workspace ouvert depuis son menu, s'il existe encore ; sinon `./workspace`. `<projet>` est le dossier du projet. `check` renvoie un code de sortie non nul s'il trouve une erreur : il s'intègre tel quel dans un script ou une intégration continue. `run` rend le code de sortie du programme : 1 quand il s'est arrêté sur une erreur que rien n'a attrapée. `--debug` compile sans optimisation, avec les symboles, et définit `FL_DEBUG` : les structures de désactivation réglées « selon le mode Débogage » exécutent alors leur cadre Actif.

Quand la compilation échoue, `build` et `run` font suivre la sortie du compilateur d'une ligne par erreur, rendue au bloc d'où elle vient :

```
erreur de compilation [Main / n2, ligne 13] : ‘ecrat’ was not declared in this scope
```

`Main` est le VI, `n2` le repère du bloc, et la ligne celle du texte d'un nœud de code. `diagnose` fait la même lecture sur une sortie de compilateur enregistrée dans un fichier (g++, clang++ ou MSVC), sans rien compiler ni rien écrire : c'est ce qu'il faut quand le code généré est compilé ailleurs, dans un IDE ou sur une autre machine.

Le compilateur est cherché dans le PATH puis, sous Windows, aux emplacements habituels de MinGW ; Visual Studio est repéré par `vswhere`. Les variables d'environnement `FILAIRE_GXX` et `FILAIRE_CLANGXX` imposent un compilateur précis.

## Sécurité du serveur local

L'éditeur dialogue avec `filaire` par HTTP, sur la machine seulement :

- le serveur n'écoute que sur `127.0.0.1` ;
- il refuse toute requête dont l'en-tête `Host` n'est pas `127.0.0.1` ou `localhost` ;
- l'API exige un jeton aléatoire, renouvelé à chaque lancement, que seule la page servie par l'outil connaît ;
- les noms de projets et de VI sont validés : aucun chemin ne sort du workspace ;
- hors du workspace, l'API ne fait que trois choses, toutes à votre demande : lister les noms des sous-dossiers d'un dossier (pour choisir un workspace ou un projet à importer), copier dans le workspace un dossier de projet que vous désignez, et écrire le petit fichier qui retient le dernier workspace ouvert ;
- rien n'est effacé : ce que l'éditeur supprime est déplacé dans le dossier `.corbeille` du workspace.

Filaire compile et exécute du code sur votre machine, comme n'importe quel environnement de développement : n'ouvrez que des workspaces auxquels vous faites confiance, les blocs personnalisés et les nœuds de code étant du C++ libre : un simple fichier de VI peut en contenir, qui s'exécutera à la première compilation.

## Développer Filaire

```
src/         cœur C++ : JSON, modèle, analyse, génération, compilateurs, processus, serveur
web/         éditeur : HTML, CSS, modules JavaScript, sans bibliothèque ni étape de build
resources/   blocs de base (core.blocks.json) et runtime du code généré (fl_runtime.h, fl_text.h, fl_files.h)
examples/    projets déposés dans un workspace neuf
tests/       tests du cœur, de l'API et de l'éditeur
docs/        architecture et feuille de route
```

L'éditeur, les blocs, le runtime et les exemples sont embarqués dans l'exécutable par `src/embedded_assets.cpp`. Pendant le développement, `--dev` les relit sur disque à chaque accès ; il suffit alors de recharger la page :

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

**Compatibilité des fichiers.** Un VI est écrit dans le plus ancien format qui sait le représenter : 1 sans structure, 2 avec des structures, 3 dès qu'il a un tunnel indexé, 4 dès qu'il a une variable, donc une entrée ou une sortie, 5 dès qu'il emploie une séquence, une désactivation, une condition sur un entier ou une chaîne, ou une boucle While « continuer si vrai », 6 dès qu'un fil y passe d'un cadre d'une séquence à un autre, 7 dès qu'il contient une boucle cadencée ou une gestion d'erreur, 8 dès qu'un de ses fils suit un tracé choisi à la main, 9 dès qu'un bloc y porte un nombre d'entrées réglé, 10 dès qu'il contient un nœud de code C++, 11 dès qu'une de ses variables entières s'affiche en hexadécimal ou en binaire, 12 dès qu'une de ses variables est entrée et sortie, ou qu'un bloc à exemplaires de la 0.12 (Indexer un tableau, Sous-tableau, Rechercher, Remplacer ou Ajouter un élément, Sous-chaîne, Code d'un caractère, et les blocs de bits) y a plus d'un exemplaire. Une version plus ancienne de Filaire signale comme trop récent un VI qu'elle ne connaît pas et ne le compile pas ; ne l'enregistrez pas avec elle. Les VI des versions 0.4 et 0.5 s'ouvrent et s'enregistrent sans changer de format tant qu'ils n'emploient rien de nouveau : seul un VI où l'on tire un fil d'un cadre à l'autre n'est plus lisible par la 0.5.0, seul un VI qui contient une boucle cadencée ou une gestion d'erreur ne l'est plus par la 0.5.1, seul un VI dont on a déplacé un fil ne l'est plus par la 0.6, et seul un VI où l'on a changé le nombre d'entrées d'un bloc ne l'est plus par la 0.7. Le bloc « Construire un tableau » est nouveau : une version antérieure le signale comme un bloc qu'elle ne connaît pas. La 0.9 n'ajoute aucun format : un VI garde le sien, et les blocs qu'elle apporte (saisie, commandes, fonctions mathématiques) sont signalés de même par une version antérieure, qui lit sans difficulté un fil passé par des tunnels. Seule différence de comportement : une valeur qui traverse une boucle For par un fil tiré tout droit d'un tunnel d'entrée à un tunnel de sortie valait 0 quand la boucle ne faisait aucun tour ; elle garde maintenant sa valeur. La 0.10 ajoute le format 10, pour les seuls VI qui contiennent un nœud de code : la 0.9 les signale comme trop récents. Un sous-VI tiré d'une sélection est un VI comme un autre, lisible par les versions qui lisent ce qu'il contient. La 0.11 ajoute le format 11, pour les seuls VI dont une variable entière a une base d'affichage, et le format 2 de `globals.json`, quand une globale en a une : la 0.10 signale les premiers comme trop récents, et ne lit pas les globales du second. Une constante entière affichée en hexadécimal reste lisible par la 0.10, qui la montre en décimal ; les blocs de la 0.11 y sont signalés comme des blocs qu'elle ne connaît pas. Un seul bloc change de comportement : « Longueur de chaîne » compte des caractères, et non plus des octets (voir « Chaînes »). La 0.12 ajoute le format 12 : la 0.11 signale comme trop récents les VI qui ont une entrée et sortie ou un bloc à plusieurs exemplaires, qu'elle ne saurait pas représenter. Les autres gardent leur format ; seule la sortie des blocs à exemplaires y descend d'une ligne, en face de son indice. Les projets des versions 0.1 à 0.3 s'ouvrent tels quels : leurs commandes et indicateurs sont convertis en variables à la lecture, et le fichier passe au format 4 au premier enregistrement. Après cela, une version antérieure à la 0.4 ne le lit plus : gardez une copie du projet si vous devez y revenir.

Les variables globales d'un projet 0.4 sont lues dans son `project.json` ; à leur première modification, elles sont écrites dans `globals.json` et retirées du manifeste. La version 0.4 ne lit pas `globals.json` : elle verrait alors le projet sans ses globales.

## Limites de la version 0.15.0

- Calcul sur des tableaux : les blocs de la famille Numérique (et « Pas un nombre ? », « Nombre fini ? ») seulement ; ni les comparaisons, ni les blocs booléens, ni les bits. Les tableaux câblés sur un même bloc ont le même nombre de dimensions ; leurs tailles peuvent différer, le résultat prend celle du plus court, sans le signaler.
- Algèbre : des flottants seulement (un tableau d'entiers est converti) ; une matrice est un tableau de tableaux, recopié d'un bloc à l'autre comme les autres tableaux ; la résolution d'un système demande une matrice carrée (pas de moindres carrés) ; ni valeurs propres, ni décompositions. Les nombres complexes restent à venir.
- Valeurs attendues : elles se suivent par les fils et les tunnels d'entrée, pas à travers une variable, un registre à décalage, un passage de séquence ni un bloc qui transforme la valeur. Seules les constantes simples (chaîne, entier, flottant) ont une liste ; le panneau des propriétés ne la montre pas. Une chaîne de plusieurs lignes se modifie dans son champ habituel.
- Application : la fenêtre est celle d'Edge ou de Chrome en mode application ; leurs raccourcis y restent actifs (Ctrl+W la ferme, Ctrl+N ouvre une fenêtre du navigateur), et le profil propre à Filaire, `%LOCALAPPDATA%\Filaire\Fenetre`, retient la taille et la place de la fenêtre. Filaire s'arrête quand la dernière page de l'éditeur se ferme : ouvert aussi dans un onglet, il faut fermer les deux. Un navigateur arrêté de force, sans pouvoir prévenir, arrête Filaire une quarantaine de secondes plus tard, et une page muette pendant cinq minutes compte pour fermée. Sans Edge ni Chrome, l'éditeur s'ouvre dans le navigateur par défaut, et Filaire s'arrête de même quand son onglet se ferme. Hors de Windows, `filaire` garde sa console sauf avec `--app`.
- Câbler au clic : les points d'ancrage valent pour un fil qui va d'une broche à l'autre dans un même cadre ; un fil qui franchit le bord d'une structure (et y gagne des tunnels) se trace seul, tronçon par tronçon. Un fil ancré ne traverse pas les structures d'un geste. Un fil qui se branche sur un autre suit son tracé du moment depuis la source : si l'autre fil change de tracé ensuite, les deux se séparent. Une source posée sur un fil reprend tous les fils de la même sortie qui passent par le point cliqué : pour n'en reprendre qu'un, visez-le après l'endroit où il se sépare des autres.
- Entrée et sortie d'un VI : l'appel donne au sous-VI une copie de ce que reçoit la broche de gauche, qu'il modifie sur place ; un tableau est donc recopié à chaque appel, comme d'un bloc à l'autre. La valeur ne revient à une variable de l'appelant que par un fil, de la broche de droite à une écriture.
- Blocs à exemplaires : leurs exemplaires s'ajoutent et se retirent par le bas, comme les entrées d'Additionner. Un exemplaire non câblé suit le précédent d'un pas fixe ou d'une longueur : pas d'autre règle. Un bloc à plusieurs sorties, comme « Remplacer » d'une chaîne, qui rend aussi le nombre de remplacements, n'a pas d'exemplaires. La sortie d'« Indexer un tableau », de « Sous-tableau », de « Rechercher un élément », de « Sous-chaîne », de « Code d'un caractère », de « Tester un bit » et d'« Extraire un champ » se range désormais en face de son indice, de son élément ou de sa position : dans un diagramme existant, elle descend d'une ligne, et ses fils suivent.
- Chaînes : positions et longueurs comptent les caractères Unicode, pas ce que l'œil voit : un « é » écrit en deux temps (un e suivi de l'accent combinant, ce que font certains systèmes) en compte deux. Majuscules et minuscules suivent une correspondance simple, caractère pour caractère, des alphabets latin, grec et cyrillique : « ß » reste « ß », « Σ » devient toujours « σ ». Pas encore d'expressions régulières ; « Remplacer » remplace toutes les occurrences.
- Fichiers : un fichier se lit et s'écrit d'un coup, en entier ; pas encore de fichier ouvert que l'on lit ou complète morceau par morceau, ni de fichier binaire. Un fichier qui n'est pas de l'UTF-8 valide est lu tout entier comme du Windows-1252, y compris un fichier UTF-8 abîmé d'un seul octet. Les fins de ligne écrites sont des `\n`. « Lister un dossier » ne descend pas dans les sous-dossiers, et trie dans l'ordre alphabétique simple (`mesure10` avant `mesure2`). Une copie ne garde ni la date ni les attributs du fichier. Sous Windows, les chemins passent par `_wfopen` et `GetModuleFileNameW`, vérifiés ici contre des doublures de ces fonctions, pas encore sous Windows.
- Date et heure : l'heure locale est celle de la machine, sans fuseau au choix ni date écrite en UTC ; sous Windows, rien avant 1970.
- Bits : sur l'entier 32 bits signé seulement ; les autres largeurs viendront avec les autres types numériques. Un fil ne porte pas la base d'affichage d'un entier : « Afficher » écrit en décimal, « Entier en chaîne » dans la base voulue.
- Sous-VI à partir d'une sélection : les blocs doivent être dans le même cadre (le diagramme du VI, ou un cadre d'une structure). Le sous-VI reçoit et rend des valeurs : ce qu'il écrit dans une variable du VI n'y arrive qu'à la fin de l'appel, ce que l'éditeur annonce quand une erreur pourrait l'interrompre. Annuler remet les blocs en place, mais ne supprime pas le VI créé. Les messages qui suivent la création passent au bout de quelques dizaines de secondes : les repères d'ordre restent, eux, affichés.
- Nœud de code C++ : le texte s'écrit dans un champ simple, sans coloration ni complétion ; il n'a pas d'annulation propre une fois validé, c'est celle du diagramme qui le rend. Ses broches ont les quatre types de base et leurs tableaux. Une entrée ne peut pas rester libre. Le texte ne voit pas les variables du VI ni celles du projet : câblez-les. Une directive du préprocesseur autre que `#include` suspend la vérification des accolades.
- Erreurs du compilateur : la ligne du texte est donnée pour un nœud de code ; pour un autre bloc, c'est le bloc entier. Une erreur que le compilateur signale sans emplacement (une option refusée, un fichier introuvable) ne se lit que dans la console. Les messages sont ceux du compilateur, dans sa langue. La lecture de ceux de MSVC n'a pas été éprouvée sur un vrai MSVC.
- Un fil ne traverse d'un geste que les structures posées dans le même cadre que ses deux broches : celles qui se trouvent à l'intérieur d'une structure traversée sont croisées sans être câblées, et le menu du fil les ajoute une à une. Le geste demande une source à gauche de la structure et une destination à sa droite. Rien ne fait ressortir d'un coup un fil d'une structure qu'il traverse : supprimez ses trois tronçons, ou annulez. Dans une séquence à plat, le fil qui traverse passe sur les blocs des cadres qu'il survole.
- Saisie au clavier : une demande lit une ligne entière ; il n'y a ni saisie d'une touche sans Entrée, ni mot de passe masqué, ni délai d'attente. Sous Windows, `filaire run` ne transmet pas la saisie (l'éditeur et l'exécutable lancé à la main le font). Dans une vraie fenêtre de commandes, la saisie est lue en UTF-8 : les accents saisis sont bien lus dans le Terminal Windows, celui que Windows 11 ouvre par défaut ; dans l'ancienne console de Windows, ils peuvent être perdus, les lettres sans accent et les chiffres ne l'étant jamais.
- Commandes du système : le programme attend la fin de la commande, sans délai maximal ni moyen de l'interrompre autrement qu'en arrêtant le programme. « Exécuter une commande » garde toute la sortie en mémoire. Sous Windows, ces deux blocs passent par `_wpopen` et `_wsystem`, précédés de `chcp 65001` pour que les accents de la sortie soient lus tels quels. « Exécuter une commande » y a été compilé et exécuté avec MinGW-w64 ; les accents de sa sortie et « Lancer une commande » restent à constater, et ne sont vérifiés ici que contre des doublures de ces fonctions.
- La console de l'éditeur ne s'efface pas depuis le programme, et n'interprète pas les couleurs ni les déplacements de curseur.
- Mathématiques : pas encore de nombres complexes, de vecteurs ni de matrices. Les fonctions s'appliquent à un nombre, pas à un tableau entier.
- Le menu de pose montre les sous-groupes d'une famille d'un seul tenant : pas de sous-menus emboîtés, ni de blocs favoris à épingler. Les derniers blocs posés et le choix de la présentation sont retenus par le navigateur, pas par le workspace : ils ne suivent pas d'un poste à l'autre. Sous 890 px de large environ, la plaque d'une grande famille recouvre les tuiles au lieu de s'ouvrir à côté, et ne s'ouvre qu'au clic.
- Les entrées d'un bloc s'ajoutent et se retirent par le bas : on n'en insère pas une au milieu. « Ou exclusif », les comparaisons et « Afficher » gardent leurs entrées fixes.
- « Remplacer par… » suit les identifiants des broches, puis leur ordre : il ne cherche pas quelle broche du nouveau bloc aurait le bon type. Une variable, une structure autre qu'une boucle, un commentaire ne se remplacent pas ainsi.

Fenêtre étroite : la barre d'outils passe sur deux lignes sous 1280 px de large ; sous 860 px le panneau des propriétés est masqué, et sous 600 px la colonne des projets. Rien d'autre ne disparaît : ce qui ne tient pas se coupe par des points de suspension et se lit au survol, ou défile (onglets, fichiers du code généré, à la molette).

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
- Une condition à plusieurs cas aiguille sur un entier ou une chaîne, valeur par valeur : pas encore d'intervalle (`1..5`) ni d'énumération.
- Une structure de désactivation n'a que deux cadres, et son état se règle à l'édition : il ne dépend pas d'une valeur calculée à l'exécution (c'est le rôle d'une condition).
- Une variable globale ne se règle pas en ligne de commande, et n'est pas affichée à la fin du programme : passez par une entrée ou une sortie du VI principal. Une variable d'un VI ne devient pas globale d'un clic : déclarez la globale sur la page du projet, puis choisissez-la sur chaque accès.
- La page des variables globales n'a pas d'annulation : une suppression s'y confirme, et se refait à la main.
- Le programme généré s'exécute sur un seul fil d'exécution : les variables globales ne sont pas protégées contre des accès simultanés, qui n'existent pas encore.
- Pas encore de clusters ni d'autres types numériques. Les blocs numériques ne s'appliquent pas à un tableau entier : il faut une boucle.
- Les tableaux sont recopiés d'un bloc à l'autre ; c'est sans importance pour des séries de mesures, à garder en tête pour de très gros volumes.
- Une constante tableau n'a qu'une dimension, hormis la constante matrice de la famille « Algèbre », qui en a deux ; une variable peut en avoir deux. En ligne de commande, seuls les tableaux à une dimension se donnent, et une chaîne d'un tableau ne peut pas contenir de virgule.
- Les tunnels entrent à gauche et sortent à droite, et ne se déplacent pas le long du bord : supprimez le fil et retirez-le si l'emplacement ne convient plus.
- Pas de face-avant graphique : les programmes sont en console.
- Tous les fichiers sont recompilés à chaque build.
- Les blocs personnalisés se décrivent en éditant le JSON à la main ; après une modification, rechargez la page de l'éditeur pour qu'il relise la bibliothèque.
- Un fil qui se trace seul n'évite pas les blocs : écartez à la main le segment qui gêne. Un coude ne s'ajoute pas au milieu d'un segment ; les coudes naissent des segments qui touchent une broche. Les fils voisins ne se poussent pas entre eux quand on en déplace un.

## Feuille de route

Fait : chaîne complète du diagramme à l'exécutable (0.1), structures While, For et Condition avec tunnels et registres à décalage (0.2), tableaux et tunnels indexés (0.3), variables locales et globales, entrées et sorties des VI (0.4), séquence, condition à plusieurs cas, structure de désactivation, boucle While « continuer si vrai », page des variables globales et constantes du projet (0.5), fils d'un cadre d'une séquence à un cadre suivant (0.5.1), boucle cadencée, gestion d'erreur et blocs « Lever une erreur » (0.6), gestion du workspace et des projets depuis l'éditeur, projet actif, retrait d'une structure sans son contenu, fils déplaçables (0.7), mise en page qui tient dans toute fenêtre (0.7.1), menu de pose par familles, blocs à nombre d'entrées réglable, remplacement d'un bloc et conversion d'une boucle (0.8), fils à travers les structures et tunnels posés à la main, saisie au clavier et commandes du système, fonctions mathématiques, menu des onglets (0.9), sous-VI à partir d'une sélection, nœud de code C++, erreurs du compilateur rendues aux blocs (0.10), chaînes, fichiers texte et chemins, date et heure, arguments et environnement, opérations sur les bits, entiers en hexadécimal et en binaire (0.11), câblage au clic et points d'ancrage, branchement sur un fil, entrées et sorties des VI, blocs à exemplaires (0.12), l'éditeur dans sa propre fenêtre, sans console (0.13), valeurs attendues proposées à une constante (0.14), calcul sur des tableaux entiers, vecteurs et matrices (0.15).

L'ordre ci-dessous a été revu le 9 décembre 2026, avec les demandes de ce jour-là et la boîte à idées du projet. Les bases d'abord : ce qui sert dans tous les programmes passe avant ce qui ouvre un domaine.

1. **Nombres complexes, vecteurs, matrices.** Les opérations numériques sur des tableaux entiers, les vecteurs (produit scalaire, produit vectoriel, norme, angle) et les matrices (produit, transposée, déterminant, inverse, résolution d'un système) sont faits en 0.15. Reste un type complexe, avec sa couleur de fil, que les blocs numériques existants acceptent (module, argument, conjugué, parties réelle et imaginaire, forme polaire).
2. **Calcul numérique et signal.** Dérivée et intégrale d'une série de mesures ; gradient, divergence, rotationnel sur une grille ; statistiques, interpolation, ajustement ; transformée de Fourier, filtres, fenêtres. Des blocs sur des tableaux, sans rien de nouveau dans le langage.
3. **Exécution parallèle.** Tâches et boucles parallèles, variables partagées protégées, files d'attente et notifications entre tâches, arrêt propre d'une tâche.
4. **Clusters, dictionnaires, autres types numériques** (dont les entiers non signés de 8 à 64 bits), énumérations, et avec elles la condition sur une énumération et sur des intervalles. Les dictionnaires associent une valeur à une clé (une chaîne ou un entier) : créer, ranger une valeur sous une clé, la lire en sachant si la clé existe, retirer, lister les clés et les valeurs, parcourir dans une boucle ; et avec eux les ensembles, des clés sans valeur (demandés le 10 décembre). Une énumération proposera ses valeurs à la constante qu'on lui câble, comme le font depuis la 0.14 les cas d'une condition.
5. **Build avancé et bibliothèques.** Un menu de build : configuration (Release, Debug), cible 32 ou 64 bits selon les compilateurs installés, type de sortie (exécutable, DLL, bibliothèque statique). Des blocs qui se lient à une DLL ou à une `.lib` existante. Liaisons série et instruments.
6. **Face-avant.** Une « vue labo » à la manière de LabVIEW : boutons, indicateurs, graphes, que l'on pose et que l'on relie aux variables, aux entrées et aux sorties d'un VI, avec leurs propriétés et leurs événements ; on agit dessus pendant que le programme tourne. Un nœud de propriété piloté par une entrée proposera les valeurs que prend la propriété, comme les cas d'une condition depuis la 0.14 (demandé le 11 décembre). Elle est faite de HTML, de CSS et de JavaScript, comme l'éditeur : un éditeur visuel pour la composer, et la main sur le code pour qui veut aller plus loin. Un programme sans face-avant reste l'exécutable console d'aujourd'hui.
7. **Classes.** Une page par classe (nom, attributs et leur portée, classe de base) ; dans l'arbre du projet, ses constructeurs, son destructeur et ses méthodes, chacun avec son diagramme ; blocs Instancier, Appeler une méthode, Propriété et Détruire ; surcharge des méthodes et des opérateurs ; héritage, méthodes virtuelles pures et interfaces ; classe à instance unique.
8. **Code textuel.** Après le nœud de code C++ : les fichiers C et C++ d'un projet ouverts dans des onglets de l'éditeur ; des fichiers C++ libres compilés avec le projet, qui appellent les VI et que les VI appellent ; un bloc créé à partir du prototype d'une fonction ; enfin un projet dont le point d'entrée est un `main.cpp` écrit à la main.
9. **Une application sans navigateur.** L'éditeur dans sa propre fenêtre, sans console ni onglet de navigateur : d'abord par le navigateur déjà installé, lancé en mode application (fait en 0.13, à la demande du 10 décembre), puis par la vue web du système. Écrire notre propre moteur HTML, CSS et JavaScript reviendrait à écrire un navigateur : ce n'est pas retenu.
10. **Image et son.** Acquisition et traitement du son par les interfaces du système ; de l'image par OpenCV, liée comme une bibliothèque externe (étape 5).
11. **Confort de l'éditeur**, au fil de l'eau : dans le menu de pose, blocs favoris et sous-menus pour les grandes familles ; insertion d'un bloc sur un fil ; apparence des blocs VI (couleur, titre, dessin, forme) ; sondes sur les fils ; alignement ; tunnels et passages déplaçables ; comparateurs annotés (`x`, `y`, la question « x > y ? » écrite dans le bloc).
12. Build incrémental.

Hors numérotation, proposée et à confirmer : la **valeur de retour** d'un VI. Marquer une de ses sorties « valeur de retour », pour que la fonction générée la rende (`double vi_Moyenne(double a, double b)`) au lieu de la recevoir par référence ; pour le VI principal, un entier retourné deviendrait le code de sortie du programme.

`docs/architecture.md` donne, pour chaque étape, la façon dont elle s'insère dans l'existant, et ce qui a été retenu ou écarté de la boîte à idées, avec les raisons.
