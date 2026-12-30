// help.js — l'aide de Filaire (0.44) : une fenêtre à part, ses sujets à gauche, rangés par groupe, leur contenu à droite,
// et une recherche dans tous à la fois. Les vues ne gardent pas les explications de leurs mécanismes : elles les
// laissent ici, et n'en gardent qu'un bouton « ? » (helpButton), qui ouvre l'aide au bon sujet, et le survol de leurs
// commandes. Chaque sujet : un titre, une introduction (des paragraphes, `code` entre accents graves), puis des lignes,
// un geste ou une notion et ce qu'il fait.

import { h } from './util.js';
import { S } from './store.js';

const GROUPS = ['Prise en main', 'Diagramme', 'Données', 'Communication', 'Code C/C++', 'Projet'];

const TOPICS = [
  {
    id: 'diagramme', group: 'Prise en main', title: 'Construire un diagramme',
    intro: [
      'Un VI est un diagramme : des blocs reliés par des fils. Une donnée part d\'une sortie et arrive à une ou plusieurs entrées ; un bloc s\'exécute quand tout ce qu\'il reçoit est prêt.',
      'Un fil se déplace segment par segment : tirez un tronçon vertical de côté, un tronçon horizontal vers le haut ou le bas. Un tracé choisi à la main se garde ; « Tracé automatique », dans les propriétés du fil ou son menu, le rend.',
    ],
    rows: [
      ['Glisser un bloc de la palette', 'le pose sur la feuille (ou clic sur le bloc, puis clic sur la feuille)'],
      ['Clic droit sur la feuille', 'ouvre le menu de pose : ce que l\'on y choisit vient à cet endroit'],
      ['Clic sur une broche, puis clic sur une autre', 'crée un fil ; entre les deux, le fil suit la souris, et un clic dans le vide y pose un point d\'ancrage par où il passera'],
      ['Retour arrière, Échap, clic droit', 'pendant qu\'un fil suit la souris : retire son dernier point d\'ancrage, ou l\'abandonne'],
      ['Suppr', 'pendant qu\'un fil décroché d\'une entrée suit la souris : le supprime'],
      ['Tirer d\'une broche à une autre', 'crée aussi un fil ; partir d\'une entrée câblée (clic ou tirer) décroche le fil'],
      ['Depuis une entrée, clic sur un fil', 'branche l\'entrée sur ce fil : elle en prend la source, et le nouveau fil s\'en détache à cet endroit'],
      ['Depuis une sortie, clic sur un fil', 'donne cette source au fil, à partir de cet endroit : l\'entrée où il arrive la reçoit, comme celles des fils qui passent par là'],
      ['Ctrl + clic sur un fil', 'en fait partir un nouveau fil, de ce point, avec la même source (aussi dans le menu du fil)'],
      ['Clic droit sur une broche', 'crée une constante ou une variable déjà reliée'],
      ['Constante sur une entrée qui attend certaines valeurs', 'les cas d\'une condition, même dans un sous-VI : la constante créée prend la première et ouvre leur liste ; son chevron ▾, ou un double-clic, la rouvre ; une autre valeur se saisit toujours'],
      ['Tirer un segment de fil', 'le déplace en travers de sa direction : on choisit ainsi par où passe le fil, et ce tracé suit les blocs'],
      ['Tirer le segment qui touche une broche', 'laisse un bout contre la broche et ajoute deux coudes : le fil contourne ce qui le gênait'],
      ['Alt + tirer un segment', 'ne déplace que le fil saisi, quand plusieurs fils d\'une même sortie suivent ce tronçon'],
      ['Clic droit sur un fil', '« Tracé automatique » lui rend le tracé qu\'il prend seul'],
      ['Clic sur un fil', 'ses propriétés disent ce qu\'il porte, son type, d\'où il part et où il arrive, ses autres destinations, et ce qu\'il devient dans le C++'],
      ['Double-clic sur un bloc', 'modifie une valeur, bascule un booléen, ouvre un sous-VI'],
      ['Glisser un VI de la liste des projets', 'l\'appelle comme sous-VI'],
    ],
  },
  {
    id: 'pose', group: 'Prise en main', title: 'Menu de pose',
    rows: [
      ['Saisir quelques lettres', 'cherche dans les noms, les mots-clés et les familles ; Entrée pose le premier résultat'],
      ['« Derniers posés »', 'les blocs posés le plus récemment, d\'où qu\'ils viennent : un clic les repose'],
      ['Tuile d\'une famille', 'sa plaque s\'ouvre à côté dès que le pointeur s\'y attarde, ou au clic ; ses blocs y sont rangés en sous-groupes'],
      ['Les deux boutons à droite du champ', 'présentent le menu en tuiles ou en liste repliable ; le choix se retient'],
      ['Flèches, Entrée, Échap', 'parcourent les tuiles et les blocs, ouvrent une famille ou posent le bloc, reviennent d\'un pas'],
    ],
  },
  {
    id: 'blocs', group: 'Prise en main', title: 'Blocs',
    rows: [
      ['Clic droit sur un bloc, « Remplacer par… »', 'met un autre bloc à sa place, de sa famille ou d\'une autre : ses fils suivent, et ceux qui ne le peuvent pas sont annoncés'],
      ['« Ajouter une entrée », « Retirer la dernière entrée »', 'sur Additionner, Multiplier, Max et min, Et, Ou, Concaténer, Concaténer des tableaux, Construire un tableau'],
      ['« Ajouter un indice », « Ajouter un champ »…', 'sur Indexer un tableau, Remplacer un élément, Sous-tableau, Sous-chaîne, Code d\'un caractère et les blocs de bits : chaque exemplaire a ses entrées et sa sortie ; un indice non câblé prend celui qui suit le précédent'],
      ['Poignée sous un tel bloc', 'se tire vers le bas pour ajouter des entrées, vers le haut pour en retirer'],
      ['« Placer dans », dans ce menu', 'entoure la sélection d\'une boucle, d\'une condition, d\'une séquence ou d\'une gestion d\'erreur'],
      ['Clic droit sur le bord d\'une boucle, « Remplacer par »', 'en fait une boucle While, For ou cadencée ; tunnels, registres et contenu restent'],
      ['Petit dossier à droite d\'une constante ou d\'une variable de texte', 'elle nourrit une entrée qui attend un chemin (« Lire un fichier texte », « Enregistrer une image », « Lister un dossier »…) : un clic ouvre le navigateur de fichiers, sur un fichier existant, un fichier à écrire ou un dossier selon l\'entrée, avec les sortes de fichiers qu\'elle lit ; pour une variable, c\'est sa valeur initiale'],
      ['Clic droit sur une telle entrée, « Choisir un fichier… »', 'pose la constante et y écrit le chemin choisi ; « Parcourir… », dans la fiche de la constante ou de la variable, fait de même'],
      ['« Écrire le chemin depuis le dossier du projet », dans ce navigateur', 'pour un fichier rangé dans le projet : « data\\mesures.csv » plutôt que le chemin complet, qui suit le projet d\'une machine à l\'autre ; le programme doit alors être lancé depuis le dossier du projet, comme le fait Filaire'],
    ],
  },
  {
    id: 'projets', group: 'Projet', title: 'Workspace et projets',
    rows: () => [
      ['« Nouveau projet… »', 'un projet à diagrammes, ou des fichiers C ou C++ que vous écrivez en entier'],
      ['Projet actif, en gras dans l\'arborescence', 'celui que compilent F5 et Ctrl+B, quel que soit l\'onglet affiché'],
      ['Clic droit sur un projet', 'en fait le projet actif, l\'exécute, le compile, le nettoie ; « Ajouter » lui crée un VI ou un fichier, « Options du projet… » règle ce qu\'il produit et comment ; le renomme, le duplique, ouvre son dossier, le supprime'],
      ['Clic droit sur un VI', 'l\'ouvre, en fait le VI principal, le renomme, le duplique, le supprime'],
      ['Bouton « ⋯ » du panneau Workspace', 'ajoute un exemple, importe un projet, ouvre ou crée un autre workspace'],
      ['Importer un projet, ouvrir ou créer un workspace', 'ouvrent le navigateur de fichiers : à gauche le workspace, votre dossier, le Bureau, les Documents, les Téléchargements, les dossiers récents et les lecteurs ; en haut le chemin, dont chaque dossier se clique ; un projet et un workspace portent leur marque dans la liste'],
      ['Dans le navigateur de fichiers', 'double-clic ou Entrée ouvre un dossier, Retour arrière remonte, Alt+← et Alt+→ reviennent sur vos pas ; Ctrl+L saisit ou colle un chemin ; taper le début d\'un nom y saute, « Filtrer ce dossier » n\'en garde que ce qui le contient ; les colonnes trient ; « Nouveau dossier » (Ctrl+Maj+N) ; « Éléments cachés » montre ce que le système cache'],
      ['Chevron ▸ devant un VI', 'montre ou replie les sous-VI qu\'il appelle'],
      ['Supprimer', 'déplace dans la corbeille du workspace, le dossier « .corbeille » : rien n\'est effacé'],
      S.info?.quitWithWindow
        ? ['Fermer la fenêtre de l\'éditeur', 'arrête Filaire, et le programme en cours avec lui ; une modification non enregistrée le fait demander d\'abord']
        : ['Arrêter Filaire', 'Ctrl+C dans sa console, ou la fermer'],
    ],
  },
  {
    id: 'variables', group: 'Diagramme', title: 'Variables',
    intro: [
      'Une variable porte un nom ; ses accès la lisent ou l\'écrivent, sans fil entre eux. Sa portée vaut pour tous ses accès : locale, elle n\'existe que dans ce VI ; entrée du VI, l\'appelant la fournit, et ce que le VI y écrit ne lui revient pas ; sortie du VI, elle est rendue à l\'appelant ; entrée et sortie, fournie puis rendue, modifiée : l\'appel la reçoit à gauche et la redonne à droite.',
      'Sa valeur initiale : celle d\'une locale au début de chaque exécution du VI ; celle d\'une entrée quand rien n\'est câblé sur l\'appel, ou quand l\'option n\'est pas donnée en ligne de commande ; celle d\'une sortie quand rien n\'y est écrit.',
      'Partagée entre des tâches, chaque lecture et chaque écriture passe par un verrou, et chaque lecture en prend une copie.',
    ],
    rows: [
      ['Variable', 'une valeur qui porte un nom : on l\'écrit à un endroit du diagramme, on la lit à un autre, sans fil entre les deux'],
      ['Clic sur le chevron ▾, ou double-clic', 'liste les variables : en choisir une, ou saisir un nom (un nom existant désigne la même variable)'],
      ['« Nom », dans les propriétés', 'renomme la variable pour tous ses accès ; du nom d\'une autre, elle la rejoint : ses accès, et ce que la face-avant disait d\'elle, passent à l\'autre. La vue web garde l\'ancienne, et l\'onglet « Erreurs » le montre'],
      ['Une variable que plus rien n\'utilise', 'quitte le VI avec son dernier accès. Reposée sous le même nom tant que le VI est ouvert, elle retrouve ce qui la nommait encore : un élément de la vue web, le fil d\'un VI qui appelle celui-ci. Une autre variable n\'en prend pas la place'],
      ['Clic droit sur une variable', 'la fait passer de la lecture (broche à droite) à l\'écriture (broche à gauche)'],
      ['Portée, dans les propriétés', 'locale au VI, entrée ou sortie du VI (ses broches quand un autre VI l\'appelle) ; elle vaut pour tous les accès de la variable'],
      ['« Entrée et sortie du VI »', 'le VI la reçoit, la modifie et la rend : l\'appel la reçoit à gauche et la redonne à droite, sur la même ligne ; le C++ la passe par référence'],
      ['« Variables globales », dans l\'arborescence', 'la page du projet où se déclarent les variables et les constantes communes à tous ses VI'],
      ['« Macros », dans l\'arborescence', 'la page des #define du projet, que voient tous ses VI : pour la compilation conditionnelle, et des valeurs que le bloc « Valeur d\'une macro » lit'],
      ['Clic droit sur un VI, « Macros du VI »', 'la page de ses propres macros, qui s\'enregistrent avec lui (Ctrl+S) et s\'annulent avec lui (Ctrl+Z)'],
      ['Sur une page des macros', 'macros, macros-fonctions NOM(a, b) et directives #ifdef, #ifndef, #if, #elif, #else, #endif, #undef, #error ; « ⋯ » insère dessous, entoure d\'une condition, retire ; la colonne « Compilée » dit ce qui compte'],
      ['« #ifdef », « #ifndef », « #if », parmi les structures', 'une désactivation selon une condition : son cadre Actif est compilé si la macro est définie, ou la condition vraie ; « Placer dans » y met une sélection'],
      ['« Appeler une macro », parmi les constantes', 'appelle une macro-fonction : une entrée par paramètre, autant que voulu pour « ... »'],
      ['Onglet numéroté sur un bloc', 'son rang d\'exécution dans le cadre : sans fil entre eux, les blocs s\'exécutent de gauche à droite, puis de haut en bas'],
      ['« Affichage », dans les propriétés d\'un entier', 'montre une constante ou une variable entière en décimal, en hexadécimal (0x0FFF) ou en binaire (0b0101_1010) ; un entier se saisit dans les trois'],
    ],
  },
  {
    id: 'sousvi', group: 'Diagramme', title: 'Sous-VI',
    rows: [
      ['Tirer un cadre sur le fond, clic gauche enfoncé', 'sélectionne les blocs qu\'il touche ; Maj + clic en ajoute ou en retire un'],
      ['Clic droit sur la sélection, « Créer un sous-VI à partir de la sélection… »', 'les blocs partent dans un nouveau VI, et un appel prend leur place : les fils coupés deviennent ses entrées et ses sorties'],
      ['Variable du VI que la sélection lit ou écrit', 'elle reste dans le VI : sa valeur entre dans le sous-VI, ou en sort, par un accès posé contre l\'appel'],
      ['Bloc resté dehors entre deux blocs de la sélection', 'la sélection est refusée, avec son nom : ajoutez-le, ou retirez ce qu\'il alimente'],
      ['Message orange après la création', 'ce que le sous-VI change : un ordre d\'exécution, l\'ordre des sorties du VI, l\'effet d\'une erreur ; Ctrl+Z revient en arrière'],
      ['Plusieurs VI au même nom, aux entrées différentes', 'des surcharges d\'une même fonction : l\'appel choisit la sienne (aide « Surcharge »)'],
    ],
  },
  {
    id: 'generique', group: 'Diagramme', title: 'VI génériques',
    intro: [
      'Une entrée, une sortie, une entrée et sortie d\'un VI peut être générique : « Nombre générique (T) » ou « Valeur générique (T) », en valeur simple ou en tableau. Ces bornes partagent un type T, que chaque appel déduit de ce qu\'il y câble, comme pour les blocs de base : le même diagramme sert pour tous les types.',
      'Le VI devient un modèle de fonction C++, template <typename T>. Sa vérification se fait pour chaque type que le projet emploie : une faute est dite sur l\'appel, et dans le VI avec le type en cause.',
    ],
    rows: [
      ['« Type », dans les propriétés d\'une entrée ou d\'une sortie', '« Nombre générique (T) » : un nombre réel ; « Valeur générique (T) » : toute valeur ; « Forme » : T, ou un tableau de T'],
      ['Sortie au type automatique', 'prend le type que le diagramme y écrit : T s\'il le suit, sinon le même type pour tous les appels'],
      ['Appel du VI', 'T se déduit de ce qui est câblé sur ses entrées génériques ; deux entrées qui reçoivent des types différents s\'accordent sur un type commun, sinon l\'appel le dit ; un nombre sans rien de câblé est un flottant (DBL)'],
      ['Propriétés de l\'appel', 'disent le type T de cet appel ; celles du VI, sa fonction C++ et ses instances, les types que le programme emploie'],
      ['Dans un nœud de code', 'vi_Carre(x, y) appelle le VI par son nom, avec les types que le projet emploie ; vi_Carre<float>(x, y) en ajoute l\'instance float, vérifiée comme un appel dessiné ; Ctrl+Espace propose les VI du projet'],
      ['Dans le code C++', 'template <typename T> void vi_Carre(const T& x, T& y) ; un seul corps défini dans vi_Carre.cpp, suivi de « template void vi_Carre<double>(…) » par type, ou une spécialisation par type quand le C++ change d\'un type à l\'autre'],
      ['Limites', 'un seul type T par VI ; ni le VI principal, ni un membre de classe, ni une surcharge, ni une forme variadique'],
      ['« Lieu de l\'appel », dans la famille Variables', 'où le VI est appelé : « VI « Main », bloc n7 (vi_Main.cpp, ligne 42) », puis le VI, le bloc, le fichier et la ligne'],
      ['« Texte de l\'argument »', 'ce que l\'appel câble sur une entrée choisie dans ses propriétés : « constante 2.5 », « variable « tension » » ; l\'équivalent de #x dans une macro'],
      ['Ces deux nœuds dans le C++', 'des arguments cachés, après les autres : const flrt::Appel& fl_appel, const char* fl_texte_x ; un appel depuis un nœud de code ne les donne pas, le compilateur dit seulement son fichier et sa ligne'],
    ],
  },
  {
    id: 'specialisation', group: 'Diagramme', title: 'Structure de spécialisation',
    intro: [
      'Dans un VI générique, une spécialisation a un cadre par sorte de type. Chaque appel garde le premier cadre qui accepte son type T, dans l\'ordre des cadres, à défaut le cadre par défaut. Le C++ de cette instance ne contient que ce cadre : une spécialisation de la fonction par type.',
      'Un cadre n\'est vérifié que pour les types qui le gardent : dans un cadre « entier », T est un entier, et les blocs de bits l\'acceptent. Une faute y est dite sur l\'appel et dans le VI, avec le type en cause. Un type qu\'aucun cadre n\'accepte, sans cadre par défaut, est une erreur de l\'appel.',
    ],
    rows: [
      ['« Spécialisation », dans les structures, avec #ifdef et #if', 'pose la structure : un cadre pour les entiers, et un cadre par défaut'],
      ['Propriétés de la structure', 'les sortes de type et les types précis du cadre affiché, le cadre par défaut, son rang (« Plus tôt », « Plus tard ») ; le cadre que garde chaque appel'],
      ['Sortes de type', 'entier, entier signé, entier non signé, flottant, nombre réel (entier ou flottant), complexe, booléen, chaîne, énumération, cluster, tableau, dictionnaire, image, son, matrice'],
      ['Types précis', 'f64, u8, string, f64[], un cluster ou une énumération du projet : ce type seulement ; un cadre « u8 » placé avant un cadre « entier » prend les octets à part'],
      ['Double-clic sur la légende, ou clic droit, « Types de ce cadre… »', 'les saisit d\'un coup : entier, flottant, Mesure, défaut'],
      ['Pastille de la légende', 'les types T des appels qui gardent le cadre affiché ; « aucun appel » : il n\'est pas compilé, et se montre hachuré'],
      ['Tunnel de sortie', 'se câble dans chaque cadre qu\'un appel garde ; un cadre que rien ne garde peut rester vide'],
      ['Différence avec LabVIEW', 'le cadre se choisit par ses types, pas parce qu\'il compile : une faute dans le cadre choisi est dite, pas sautée en silence'],
      ['Dans le code C++', 'template <> void vi_Formater<int32_t>(…) : une spécialisation par type, qui ne contient que le cadre qu\'il garde'],
      ['Limites', 'un seul type T, celui du VI ; la structure ne sert que dans un VI générique'],
    ],
  },
  {
    id: 'code', group: 'Diagramme', title: 'Nœud de code C++',
    rows: [
      ['« Nœud de code C++ », parmi les structures', 'un bloc dont on écrit le corps en C++ : ses entrées et ses sorties sont des variables du code'],
      ['Double-clic sur le nœud', 'ouvre son texte ; Tab indente, Ctrl+Entrée ou un clic ailleurs valide, Échap abandonne'],
      ['Ctrl+Espace, dans le texte', 'propose ce que le code peut nommer : ses broches, les macros et les macros-fonctions du projet et du VI, les VI du projet ; Entrée ou Tab insère'],
      ['vi_Mesure(x, y), dans le texte', 'appelle le VI « Mesure » par le nom de sa fonction : ses entrées, puis ses sorties ; un VI générique prend son type entre chevrons, vi_Carre<float>(x, y)'],
      ['Clic droit sur le nœud', 'ajoute une entrée ou une sortie, lui donne un titre'],
      ['Clic droit sur une de ses broches', 'change son nom (le texte suit) ou son type, la monte, la descend, la retire'],
      ['Coin bas droit', 'le redimensionne'],
      ['« return », dans le texte', 'termine le code du nœud, pas le VI ; une ligne « #include <…> » remonte en tête du fichier'],
      ['Erreur du compilateur', 'revient sur le bloc d\'où vient la ligne fautive et, pour un nœud de code, sur la ligne de son texte ; un clic sur l\'erreur l\'ouvre à cet endroit'],
    ],
  },
  {
    id: 'structures', group: 'Diagramme', title: 'Structures',
    rows: [
      ['Glisser un bloc dans une structure', 'l\'y fait entrer ; l\'en sortir de la même façon'],
      ['Tirer un fil à travers un bord', 'crée le tunnel qui fait entrer ou sortir la donnée'],
      ['Relâcher un fil sur le bord d\'une structure', 'y pose un tunnel, à la main : la valeur entre (ou sort) là, pour être reprise ensuite d\'un autre fil'],
      ['Tirer un fil d\'un bloc à un autre en passant dans une structure', 'le fil la traverse, par deux tunnels montrés avant de relâcher : ce qui le reçoit attend que la structure ait fini'],
      ['Contourner la structure, ou tenir Alt', 'le fil passe derrière elle, estompé, sans y être câblé'],
      ['Clic droit sur un fil qui croise une structure', '« Faire passer par… » l\'y câble après coup'],
      ['Clic droit sur une sélection', '« Placer dans » une boucle, une condition, une séquence ; ou « Désactiver ce code »'],
      ['Clic droit sur le bord d\'une structure', 'ses réglages : registre à décalage d\'une boucle, cas d\'une condition, cadres d\'une séquence'],
      ['Clic droit sur un tunnel de boucle', '« Remplacer par un registre à décalage » : le tunnel d\'entrée et le tunnel de sortie qui en dépend n\'en font qu\'un, fils gardés'],
      ['Registre « sur une variable »', 'la boucle lit la variable au début de chaque tour et l\'écrit à la fin, sans copie (clic droit sur le registre, ou propriétés de la boucle)'],
      ['« Retirer …, garder son contenu », dans ce menu', 'retire le cadre et laisse ses blocs sur la feuille, reliés en direct ; Suppr supprime tout'],
      ['Flèches ◂ ▸ de la légende', 'affichent le cas ou le cadre précédent, suivant'],
      ['Structure d\'événements', 'attend un geste de l\'utilisateur dans la fenêtre du programme, et exécute le cadre qui le traite : voir « Structure d\'événements »'],
      ['Coin bas droit d\'une structure', 'la redimensionne'],
    ],
  },
  {
    id: 'ordre', group: 'Diagramme', title: 'Ordre et choix d\'exécution',
    intro: [
      'Dans un cadre, un bloc attend ceux dont il reçoit un fil ; les autres s\'exécutent de gauche à droite, puis de haut en bas. Les accès à une variable dont l\'ordre compte sont toujours numérotés ; « Numéroter tous les blocs », dans les propriétés du VI (touche O), montre le rang de chacun.',
      'Une séquence à plat passe une valeur d\'un cadre au suivant par un fil, dont le passage, un carré marqué d\'un chevron, se pose sur le trait de séparation ; il ne remonte pas vers un cadre précédent. Empilée, clic droit sur la sortie qui la donne, « Passer cette valeur aux cadres suivants » : elle attend sur leur bord gauche. Un clic droit sur le bord d\'un cadre le déplace ou le supprime.',
      'Une condition sur une chaîne compare les textes exactement, majuscules et accents compris ; sur un entier, un flottant câblé est arrondi à l\'entier le plus proche. Chaque cas a son propre diagramme : un tunnel de sortie se câble dans tous.',
      'Une désactivation garde le cadre écarté sur le diagramme, hachuré : il est vérifié, mais rien n\'en est généré. « Selon Débogage », le cadre Actif s\'exécute quand « Débogage » est coché ; « selon une condition », il est compilé quand la condition est vraie, entre `#if` et `#else`.',
    ],
    rows: [
      ['Séquence', 'exécute ses cadres dans l\'ordre, côte à côte ou empilés'],
      ['Tirer un fil d\'un cadre à un cadre suivant', 'y fait passer la valeur : un passage, carré marqué d\'un chevron, se pose sur le trait de séparation'],
      ['Clic droit sur une sortie, dans une séquence', '« Passer cette valeur aux cadres suivants » : elle attend sur leur bord gauche quand la séquence est empilée'],
      ['Trait entre deux cadres', 'se tire pour élargir le cadre de gauche'],
      ['Condition', 'aiguille sur un booléen, ou sur un entier ou une chaîne : des valeurs par cas, et un cas par défaut ; sur une énumération : un cas par valeur'],
      ['Double-clic sur la légende d\'une condition', 'saisit les valeurs du cas affiché : 1, 2, 3 ou marche, "arrêt, net"'],
      ['Désactivation', 'met du code de côté, hachuré, sans le supprimer ; un clic sur son état l\'active ou la désactive'],
      ['Désactivation « selon Débogage »', 'exécute son cadre Actif quand la case Débogage est cochée, son cadre Inactif sinon'],
      ['Boucle While, « Continuer si vrai »', 'inverse le sens de sa condition (propriétés, ou clic droit sur le bord)'],
    ],
  },
  {
    id: 'temps', group: 'Diagramme', title: 'Temps et erreurs',
    intro: [
      'Une boucle cadencée commence son premier tour tout de suite, chacun des suivants à son échéance, comptée depuis le départ : la durée du contenu ne décale pas la cadence. Si un tour dure plus que la période, le suivant commence aussitôt et « en retard » le signale. Une variable câblée sur N ou sur la période permet de les changer en cours de route : la boucle les relit à chaque tour.',
      'Une gestion d\'erreur a trois cadres : « Essayer », ce qui peut échouer, interrompu là où l\'erreur est levée, même au fond d\'un sous-VI ; « En cas d\'erreur », ce qu\'on fait alors ; « Dans tous les cas », ce qu\'on fait toujours, fermer un fichier, couper une alimentation. Après eux, l\'exécution continue à la suite de la structure ; câblez Vrai sur la borne ↑ pour que l\'erreur reprenne son chemin. Un tunnel de sortie se câble dans « Essayer », et dans « En cas d\'erreur » quand ce cadre attrape l\'erreur.',
    ],
    rows: [
      ['Boucle cadencée', 'un tour par période ; ses bornes de droite se relisent à chaque tour : ms (période), N (tours), 0 (remise à zéro), ■ (arrêter)'],
      ['Bornes i, t et ! d\'une boucle cadencée', 'le numéro du tour, l\'instant prévu de son début en millisecondes, et s\'il a commencé en retard'],
      ['Gestion d\'erreur', 'trois cadres : Essayer, En cas d\'erreur, Dans tous les cas ; les flèches de la légende passent de l\'un à l\'autre'],
      ['Bornes # et ab du cadre « En cas d\'erreur »', 'le code et le message de l\'erreur attrapée ; ↑ la relance'],
      ['Cadre « En cas d\'erreur » vide', 'l\'erreur n\'est pas attrapée : elle continue après « Dans tous les cas »'],
      ['Bloc « Lever une erreur »', 'interrompt l\'exécution ; sans rien pour l\'attraper, le programme s\'arrête en l\'affichant'],
    ],
  },
  {
    id: 'evenements', group: 'Diagramme', title: 'Structure d\'événements',
    intro: [
      'Une structure d\'événements attend ce que l\'utilisateur fait dans la fenêtre du programme, au lieu de relire ses commandes à chaque tour d\'une boucle. Elle a un cadre par événement, ou par groupe d\'événements : quand l\'un arrive, elle exécute son cadre, une fois, puis le diagramme continue. Posée dans une boucle While, elle traite un événement par tour, et ne consomme rien en attendant.',
      'Quatre sortes d\'événements : la valeur d\'une commande a changé, l\'utilisateur a fait un geste sur un élément de l\'IHM — un clic, un double clic, une touche, le clavier qui y vient ou s\'en va, une case d\'un tableur, une branche d\'un arbre —, la fenêtre se ferme, le délai est écoulé. Une commande est une entrée du VI, une variable locale ou une variable globale que l\'IHM donne à régler : sur la face-avant, dans la fenêtre du programme, sur une vue web. Seuls les gestes de l\'utilisateur font un événement : une valeur que le diagramme écrit n\'en fait pas. Les événements attendent dans une file, dans l\'ordre où ils sont arrivés : aucun ne se perd pendant qu\'un cadre s\'exécute.',
    ],
    rows: [
      ['« Structure d\'événements », dans les structures', 'pose la structure, avec un cadre « fenêtre fermée » : de quoi finir la boucle qui l\'entoure'],
      ['Propriétés de la structure', 'les événements du cadre affiché : une case par commande, les gestes qu\'il attend, « Fenêtre fermée », « Délai écoulé » ; et ses cadres, à ajouter, dupliquer, supprimer'],
      ['« Attendre un geste… »', 'un clic, un double clic, une touche, le focus reçu, le focus perdu : sur un élément de l\'IHM — une commande, un voyant, un texte, un cadre, un panneau —, ou, pour les trois premiers, dans toute la fenêtre. Et ceux d\'une seule forme : une case changée, une case choisie d\'un tableur ; une branche ouverte, une branche refermée d\'un arbre'],
      ['Double-clic sur le titre de la légende, ou clic droit, « Événements de ce cadre »', 'le même choix, en menu ; un événement n\'est traité que par un cadre : coché ici, il quitte celui qui l\'avait'],
      ['Légende', 'ce que traite le cadre affiché : « marche, stop, Texte1 (clic), fenêtre fermée » ; une commande nommée seule, c\'est sa valeur qui a changé ; ses flèches passent d\'un cadre à l\'autre'],
      ['Borne ms, sur le bord gauche', 'le délai, en millisecondes : sans événement d\'ici là, le cadre « délai écoulé » s\'exécute ; non câblée, la structure attend sans fin'],
      ['Bornes ab, v, av et t d\'un cadre', 'le nom de la commande, ou l\'ID de l\'élément ; sa valeur, celle d\'avant le geste ; et l\'instant du geste en millisecondes, sur le compteur de « Compteur (ms) »'],
      ['Bornes év, x, y et ⌨', 'dans un cadre qui attend un geste : lequel, en un mot (« clic ») ; l\'endroit d\'un clic, en pixels depuis le coin haut gauche de l\'élément, ou de la fenêtre ; la touche, « A », « ? », « Entrée », « Ctrl+S », comme un menu écrit ses raccourcis'],
      ['Bornes L, C et n', 'dans un cadre qui attend une case : sa ligne et sa colonne, comptées depuis 0, et le nom de la colonne, celui du champ du cluster. « C » vaut −1 quand toute une ligne est choisie, « L » quand c\'est toute une colonne. Un cadre qui attend une branche n\'a que « n », son nom : celui qu\'elle donne à la variable de l\'arbre'],
      ['« Case changée »', 'un événement par case, après la « valeur changée » du tableau, qui, elle, ne dit pas laquelle : une saisie en fait un ; un collage, une sélection qu\'on vide, un pour chaque case qui ne vaut plus la même chose. Au-delà de mille, un seul, « L » et « C » à −1 : relisez le tableau. Ajouter une ligne, en retirer, en déplacer ne change aucune case'],
      ['« Case choisie »', 'l\'utilisateur va sur une autre case, à la souris ou au clavier, d\'une commande ou d\'un indicateur ; étendre ce qu\'il a choisi n\'en est pas une autre'],
      ['« Branche ouverte », « branche refermée »', 'au chevron, d\'un double-clic ou au clavier ; de quoi remplir une branche quand on l\'ouvre. Une branche que le programme choisit se montre sans rien annoncer'],
      ['Un geste et la valeur d\'une commande', 'un clic sur un bouton fait les deux événements : sa valeur change, puis vient son clic. Un geste ne porte pas de valeur : lisez la variable'],
      ['Ce qu\'un panneau, un cadre d\'onglets contient', 'un geste vaut pour l\'élément où il est fait, puis pour ce qui le contient, de l\'intérieur vers le dehors, puis pour la fenêtre'],
      ['La touche, le focus', 'viennent à l\'élément qui a le clavier : une commande, une liste, un graphe, un tableur, un arbre, un panneau pour ce qu\'il contient ; un texte, un voyant ne le prennent pas, et la vérification le dit. La touche de la fenêtre vient où que soit le clavier'],
      ['Valeur et valeur d\'avant', 'ont le type des commandes du cadre ; elles ne se lisent ni dans un cadre dont les commandes n\'ont pas toutes le même type, ni dans un cadre sans « valeur changée »'],
      ['« Le dernier changement seulement »', 'sous une commande cochée : si plusieurs de ses changements attendent, le cadre ne reçoit que le dernier ; pour une glissière que l\'on fait courir'],
      ['Un bouton armé', 'reste enfoncé le temps du cadre qui traite son événement, s\'y lit vrai, et retombe à la fin du cadre'],
      ['Des écrans, des onglets, une barre de menus', 'changer d\'écran ou d\'onglet est une « valeur changée » de la variable qui dit celui qu\'on montre, quand la fenêtre la règle ; choisir un article, une « valeur changée » de la variable de sa barre — le même article choisi deux fois de suite en fait deux'],
      ['« Fenêtre fermée »', 'l\'utilisateur ferme la fenêtre : le diagramme a dix secondes pour finir de lui-même, comme avec une commande d\'arrêt ; si une commande d\'arrêt est réglée, son événement « valeur changée » vient d\'abord'],
      ['Tunnel de sortie', 'un cadre qui ne le câble pas lui laisse la valeur d\'office de son type : faux, zéro, un texte vide ; ainsi le seul cadre « fenêtre fermée » câble « vrai » sur l\'arrêt de la boucle'],
      ['Une commande écoutée', 'sert au VI comme par un accès : elle y reste tant qu\'un cadre l\'écoute, et sa fiche montre la structure, au cadre qui la traite ; une structure qui écoute une variable de ce VI ne devient pas un sous-VI, où elle n\'entendrait plus cette commande : une variable globale, elle, s\'écoute de partout'],
      ['Plusieurs structures', 'chacune a sa file, et reçoit son exemplaire de chaque événement qu\'elle traite'],
      ['Dans une tâche', 'l\'arrêt demandé à la tâche coupe l\'attente : le cadre « délai écoulé » s\'exécute, s\'il y en a un'],
      ['Programme sans fenêtre', '« fenêtre fermée » arrive une fois, si un cadre la traite ; ensuite, une attente sans délai lève l\'erreur −20, qu\'une gestion d\'erreur attrape'],
      ['VI exécuté depuis sa face-avant', 'les commandes de la face-avant font leurs événements ; « Arrêter » arrête le VI sur-le-champ, sans « fenêtre fermée »'],
      ['Différence avec LabVIEW', 'pas d\'événement filtre, ni d\'événements dynamiques ou utilisateur ; une valeur écrite par le diagramme ne fait pas d\'événement'],
      ['Dans le code C++', 'flrt::EventTaken evenement(…); switch (evenement.frame()) { … } : la structure attend sous un verrou, sans tourner à vide'],
      ['Limites', 'pas dans un VI générique ; un clic est celui du bouton principal ; un élément grisé, une page web écrite à la main et l\'aperçu d\'une vue n\'annoncent aucun geste'],
    ],
  },
  {
    id: 'proprietesihm', group: 'Diagramme', title: 'Propriétés d\'un élément de l\'IHM',
    intro: [
      'Le nœud « Propriétés » lit et écrit, pendant que le programme tourne, les réglages de la fiche d\'un élément de l\'IHM : son libellé, ses bornes, son unité, sa couleur, les échelles d\'un graphe, sa place et sa taille. C\'est le nœud de propriétés d\'une commande de LabVIEW. Il a une ligne par réglage : la broche d\'une lecture est à droite, celle d\'une écriture à gauche.',
      'Il vise une variable que l\'IHM montre, et règle alors tous les éléments qui la montrent, sur la face-avant comme sur la vue web ; ou un élément de la vue web, ou un décor de la face-avant, par son ID ; ou l\'élément dont l\'ID arrive sur un fil. Un réglage écrit tient jusqu\'à la fin du programme : la fiche de l\'élément, elle, ne change pas.',
    ],
    rows: [
      ['« Propriétés d\'un élément », famille « IHM » du menu de pose', 'pose le nœud ; il vise d\'abord la première variable que l\'IHM montre, et lit son premier réglage'],
      ['Le bloc', 'son en-tête porte l\'ID de ce qu\'il vise. L\'onglet, à gauche, dit le reste : sa couleur est celle du type de la variable, ou le gris d\'un décor ; son pictogramme, deux curseurs pour une variable, un globe pour une variable globale, une fenêtre pour un élément de la vue web ; pour un décor, ce qu\'il est, un T pour un texte, un cadre, un panneau, des onglets, une barre de menus'],
      ['L\'ID d\'un élément', 'en tête de sa fiche. Un élément lié à une variable, sur une face-avant, a le nom de cette variable ; un décor, « Texte1 », « Cadre1 » ou « Panneau1 » d\'office, qu\'on change ; un élément de la vue web, celui que lui donne sa fiche'],
      ['Un élément change d\'ID', 'les nœuds qui le visent suivent. Pour un élément de la vue web, dans tous les VI du projet : ceux qui étaient fermés s\'ouvrent, modifiés ; enregistrez-les avec la vue (« Tout enregistrer », au menu « Fichier »)'],
      ['Un élément visé est supprimé', 'le nœud reste, marqué, et l\'onglet « Erreurs » le dit : donnez-lui une autre cible dans sa fiche. Ce que vous ajoutez ensuite n\'en prend pas la place, sauf sous le même ID'],
      ['Clic droit sur le nœud, « Viser »', 'sa cible : une variable de ce VI, une variable globale, un élément de la vue web, un décor de la face-avant ; les lignes dont la nouvelle cible a aussi le réglage restent, avec leurs fils'],
      ['« Viser », « Un élément reçu sur un fil »', 'le nœud prend une entrée « ID », dans son en-tête, et règle à chaque passage l\'élément dont l\'ID y arrive : un même sous-VI sert alors à plusieurs, une boucle les règle tour à tour. C\'est l\'ID de sa fiche, ou le nom d\'une variable que l\'IHM montre : ce que donne « source », dans un cadre d\'événement et dans un VI de rappel'],
      ['« Sorte », dans la fiche d\'un tel nœud', 'ce qu\'on attend sur le fil, un cadran, un bouton, un texte : le nœud n\'offre alors que ses réglages. Un élément reçu qui n\'a pas l\'un d\'eux n\'en change pas, et le rend absent'],
      ['Une constante câblée sur « ID »', 'propose les ID des IHM du projet, sur l\'appel d\'un sous-VI aussi quand c\'est lui qui vise ; elle suit un élément de la vue web qui change d\'ID. Un ID que le diagramme assemble — « Voie » et un numéro — ne le suit pas'],
      ['Un ID que rien ne porte', 'est l\'erreur −22, qu\'une gestion d\'erreur attrape ; un texte vide ne vise rien, et ne fait rien'],
      ['Clic droit sur une ligne, ou sur sa broche', '« Choisir le réglage », parmi ceux de la cible ; « Changer en écriture », « Changer en lecture » ; « Retirer cette ligne »'],
      ['Poignée sous le nœud, ou « Ajouter un réglage »', 'une ligne de plus ; le même réglage peut se lire et s\'écrire sur un même nœud'],
      ['Propriétés du nœud', 'les mêmes choix : ce qu\'il vise, puis une rangée par ligne, le réglage, son sens, et une croix qui retire cette ligne-là'],
      ['Les réglages offerts', 'ceux de la fiche de l\'élément, d\'après sa forme : un cadran a ses bornes et son repère, un bouton son texte, et chacun son apparence — ses lettres, son fond, sa bordure ; une variable montrée sous plusieurs formes offre les réglages de toutes ; puis ceux de tout élément : « Gauche », « Haut », « Largeur », « Hauteur », son rang de tabulation, « Grisé », « Invisible »'],
      ['Le type d\'une broche', 'un entier (place, taille, décimales, divisions), un nombre (bornes, pas, repère), un booléen (grisé, invisible, libellé caché, graduations), un texte (libellé, unité) ; un choix et une couleur sont des textes, ceux que le fichier enregistre : « v », « red », « #c00000 »'],
      ['Une constante câblée sur un choix ou une couleur', 'propose les valeurs que le réglage admet'],
      ['Ce qu\'on écrit', 'est ramené à ce que le réglage admet : un entier dans ses bornes ; un choix ou une couleur qui n\'existe pas retire le réglage'],
      ['Un réglage absent', 'se lit −1 pour un entier, « pas un nombre » pour un nombre, un texte vide ; l\'écrire ainsi le retire : l\'élément prend son réglage d\'office, pas celui de sa fiche'],
      ['Une lecture', 'rend le réglage de la fiche tant que le diagramme n\'a rien écrit, puis ce qu\'il a écrit'],
      ['Ordre', 'dans un nœud, les lignes s\'exécutent de haut en bas ; sans fil entre eux, deux nœuds s\'exécutent de gauche à droite'],
      ['Là où le nœud agit', 'là où l\'IHM du programme montre sa cible : une variable ou un décor du VI, sur la face-avant du VI dont part le programme ; une variable globale, un élément de la vue web, depuis n\'importe quel VI'],
      ['Ailleurs', 'un programme sans IHM, une bibliothèque, un sous-VI dont la face-avant ne se voit pas : écrire est sans effet, lire rend le réglage absent, et l\'analyse le signale'],
      ['VI exécuté depuis sa face-avant', 'les réglages écrits se voient sur la face-avant ; « Modifier » montre de nouveau la fiche, et l\'exécution suivante repart d\'elle'],
      ['Griser, cacher un élément', '« Grisé », « Invisible » s\'écrivent d\'un booléen. Ceux d\'un panneau, d\'onglets portent sur tout ce qu\'ils contiennent. Pendant qu\'on se sert de l\'élément, son geste finit là : une saisie est validée, un bouton tenu est relâché, un menu déroulé se referme ; rendu, l\'élément se règle de nouveau, sans reprendre le clavier de lui-même'],
      ['Un panneau, des onglets, une barre de menus', 'se règlent autour de ce qu\'ils contiennent, qui n\'en sait rien : leur titre, le côté de leur barre, leur place, leur apparence. L\'onglet montré n\'est pas un de ces réglages : la variable des onglets le dit, et le change'],
      ['Ce qui se lit sans s\'écrire', 'le rang de tabulation, la profondeur d\'un graphe déroulant, le panneau ou l\'onglet où est l\'élément, le bord d\'une barre de menus : ils sont fixés quand la fenêtre se dessine'],
      ['Pendant un geste', 'l\'élément dont un réglage change est redessiné : un bouton tenu est relâché, une saisie en cours est validée, et le clavier reste sur l\'élément'],
      ['Une variable visée', 'sert au VI comme par un accès : elle y reste tant qu\'un nœud la vise, et sa fiche montre le nœud ; un nœud qui vise une variable ou un décor de ce VI ne devient pas un sous-VI, où il ne réglerait plus cet élément'],
      ['Dans le code C++', 'flrt::property<double>("v1.max", …).set(…) et .get() : un emplacement de plus dans l\'état que la fenêtre lit, envoyé une fois écrit'],
      ['Exemple', '« DemoProprietes » : un voltmètre à deux calibres ; son diagramme donne au cadran sa pleine échelle, son repère et sa couleur, change le texte d\'un décor, et relit le maximum qu\'il vient d\'écrire'],
      ['Limites', 'une page web écrite à la main ne reçoit aucun réglage ; l\'aperçu d\'une vue sans compiler ne joue pas le diagramme ; ni les zones de couleur, ni « Tracer aussi », ni les menus d\'une barre ne se règlent d\'ici'],
    ],
  },
  {
    id: 'methodesihm', group: 'Diagramme', title: 'Méthodes d\'un élément de l\'IHM',
    intro: [
      'Le nœud « Méthode » fait faire quelque chose à un élément de l\'IHM pendant que le programme tourne : il lui donne le clavier, le remet à sa valeur initiale, efface un graphe, montre une ligne d\'un journal. C\'est l\'Invoke Node d\'une commande de LabVIEW ; « Propriétés », à côté, règle ce qu\'un élément est, « Méthode » dit ce qu\'il fait.',
      'Il vise ce que vise « Propriétés » : une variable que l\'IHM montre, un élément de la vue web, un décor de la face-avant, un élément dont l\'ID arrive sur un fil ; ou la fenêtre du programme, qu\'il met au premier plan ou qu\'il ferme.',
    ],
    rows: [
      ['« Méthode d\'un élément », famille « IHM » du menu de pose', 'pose le nœud ; il vise d\'abord la première variable que l\'IHM montre'],
      ['Le bloc', 'son en-tête est celui de « Propriétés » : l\'ID de ce qu\'il vise, et un onglet à la couleur de son type. Dessous, derrière une flèche, ce qu\'il lui fait faire ; puis les entrées de la méthode'],
      ['Clic droit sur le nœud', '« Viser » choisit sa cible, « Faire » sa méthode, parmi celles de cette cible ; sa fiche offre les mêmes choix'],
      ['« Donner le clavier »', 'à une commande, ou à ce qui défile : comme en y arrivant par la touche Tab, tout le texte d\'un champ choisi. Un panneau, des onglets le donnent à leur premier élément qui le prend. Sans effet sur un élément grisé, invisible, ou qu\'un autre onglet, un autre écran cache'],
      ['« Remettre à la valeur initiale »', 'la variable de l\'élément reprend la valeur de sa fiche. Un panneau, des onglets, la fenêtre : toutes les commandes qui s\'y trouvent, sans changer d\'onglet ni d\'écran'],
      ['« Effacer le graphe »', 'les courbes d\'un graphe déroulant, et ce qu\'il trace aussi : elles repartent de zéro, leurs numéros et leur temps de même'],
      ['« Montrer une ligne »', 'd\'un texte à plusieurs lignes, d\'une liste ou d\'un tableur, qui défile jusque-là. « ligne » compte à partir de 0 ; −1, sa valeur sans fil, ou un nombre trop grand, montre la dernière : la fin d\'un journal qui s\'allonge. Sur un autre onglet, un autre écran, il la montre quand on y vient'],
      ['« Mettre au premier plan »', 'la fenêtre du programme passe devant les autres, même réduite, et prend le clavier. Windows peut le laisser à la fenêtre où l\'on travaille : le bouton du programme clignote alors dans la barre des tâches. Sans effet pour un VI exécuté dans l\'éditeur'],
      ['« Fermer la fenêtre »', 'comme l\'utilisateur par sa croix, même là où la croix est absente : la commande d\'arrêt passe à vrai, une structure d\'événements reçoit « fenêtre fermée », « Exécuter l\'IHM » finit ; sans rien de tout cela, le programme s\'arrête aussitôt'],
      ['Ce que le diagramme fait n\'est pas un geste', 'ni « Remettre à la valeur initiale » ni « Montrer une ligne » n\'annoncent d\'événement, et aucun VI de rappel n\'est appelé. Le clavier donné, lui, s\'annonce comme un autre : « focus reçu », « focus perdu »'],
      ['Un champ qui a le clavier', 'montre la valeur que le diagramme y écrit, ou y remet : vidé, il est prêt pour la saisie suivante. Ce qu\'on est en train d\'y taper reste, jusqu\'à ce qu\'on le valide, qu\'on y renonce par Échap ou qu\'on quitte le champ'],
      ['Quand c\'est fait', 'le diagramme n\'attend pas : la fenêtre le fait en lisant son prochain état, après les valeurs et les réglages écrits avant. La même méthode de la même cible, rappelée avant que la fenêtre l\'ait faite, ne se fait qu\'une fois, la dernière'],
      ['Ordre', 'sans fil entre eux, deux nœuds s\'exécutent de gauche à droite'],
      ['Là où le nœud agit', 'là où l\'IHM du programme montre sa cible, comme « Propriétés » ; la fenêtre, une variable globale, un élément de la vue web se visent de n\'importe quel VI, d\'un VI de rappel aussi'],
      ['Ailleurs', 'un programme sans IHM, une bibliothèque, un sous-VI dont la face-avant ne se voit pas : le nœud est sans effet, et l\'analyse le signale'],
      ['Dans le code C++', 'flrt::method_focus("v2"), flrt::method_scroll("#Journal", -1), flrt::method_reset({"v1", "v2"})…'],
      ['Limites', 'une page web écrite à la main n\'a pas d\'élément de l\'outil : le nœud n\'y peut viser que la fenêtre ; l\'aperçu d\'une vue sans compiler ne joue pas le diagramme'],
    ],
  },
  {
    id: 'rappels', group: 'Diagramme', title: 'VI de rappel d\'un élément de l\'IHM',
    intro: [
      'Un VI de rappel est un VI du projet que l\'IHM appelle elle-même, chaque fois que l\'utilisateur règle une commande — un bouton, une glissière, un champ —, ou qu\'il fait un geste sur un élément : un clic sur une image, une touche dans un champ. C\'est la fonction de rappel d\'un contrôle de LabWindows/CVI. Il se donne dans la fiche de l\'élément, aux champs « Au changement », « Au clic »…, sur la face-avant comme dans la vue web. Un même VI sert autant d\'éléments et d\'événements qu\'on veut : il reçoit le nom de celui qui l\'appelle.',
      'Un VI de rappel n\'est appelé que pendant que le diagramme exécute l\'IHM. Le bloc « Exécuter l\'IHM » lui donne la main : il attend les gestes, appelle le VI de chacun, l\'un après l\'autre, et finit quand un « Quitter l\'IHM » est exécuté ou quand la fenêtre est fermée. Dans une boucle qui a autre chose à faire, « Traiter les événements » traite ce qui est arrivé depuis son dernier passage, sans attendre.',
    ],
    rows: [
      ['« Au changement », dans la fiche d\'une commande', 'le VI appelé chaque fois que l\'utilisateur la règle ; la flèche à côté y mène, « Nouveau VI… », dans la liste, en crée un, avec les entrées qu\'il lui faut'],
      ['« Au clic », dans la fiche de tout élément', 'un indicateur, un texte, une image, un panneau compris : le VI appelé à chaque clic. « Autres événements… » montre les champs du double clic et, pour ce qui prend le clavier, d\'une touche, du focus reçu et du focus perdu'],
      ['Ce que le VI reçoit', 'par celles de ses entrées qui portent ces noms : « source de l\'événement », ou « source », le nom de la commande, ou l\'ID de l\'élément ; « valeur » ; « valeur d\'avant », ou « avant » ; « instant (ms) », ou « instant », sur le compteur de « Compteur (ms) ». Aucune n\'est obligatoire ; ses autres entrées ont leur valeur initiale'],
      ['« À une case changée », « À une case choisie », dans la fiche d\'un tableur', 'le VI appelé pour chaque case que l\'utilisateur change — un collage en change plusieurs —, et quand il va sur une autre case ; un indicateur n\'a que le second. Dans la fiche d\'un arbre : « À une branche ouverte », « À une branche refermée »'],
      ['Ce que reçoit de plus celui d\'un geste', '« événement », un mot, « clic », « touche »… ; « x » et « y », l\'endroit d\'un clic, en pixels depuis le coin haut gauche de l\'élément ; « touche », « A », « Entrée », « Ctrl+S » ; « ligne » et « colonne », celles de la case, comptées depuis 0 ; « nom », celui de la colonne, ou « branche », celui de la branche. « valeur » est celle de la variable que l\'élément montre, s\'il en montre une'],
      ['Le type de « valeur » et de « valeur d\'avant »', 'celui de la commande, ou un type où il se convertit. Une entrée texte reçoit toute valeur, écrite comme par « Afficher » : un même VI sert alors des commandes de types différents'],
      ['Ce que le VI change', 'les variables globales du projet, que l\'IHM montre et que tous les VI lisent, et les réglages d\'un élément, par un nœud « Propriétés » : celui de l\'élément qui l\'appelle, si « source » est câblée sur l\'entrée « ID » de ce nœud. Il ne voit pas les variables du VI principal, et ses sorties ne vont nulle part'],
      ['« Exécuter l\'IHM », famille « IHM » du menu de pose', 'attend et appelle ; « code » est celui de « Quitter l\'IHM », « fenêtre fermée » dit que l\'utilisateur a fermé la fenêtre'],
      ['« Traiter les événements »', 'traite ce qui attend, puis rend la main ; câblez « quitter » sur l\'arrêt de la boucle : il est vrai après un « Quitter l\'IHM », et quand la fenêtre est fermée'],
      ['« Quitter l\'IHM »', 'se pose dans un VI de rappel, celui d\'un bouton « Quitter », ou dans une autre tâche ; la fenêtre reste ouverte : le diagramme continue après « Exécuter l\'IHM », et peut l\'exécuter de nouveau'],
      ['Seuls les gestes de l\'utilisateur', 'appellent un VI : une valeur que le diagramme écrit n\'en appelle pas'],
      ['Une commande qui a un VI de rappel', 'sert au VI comme par un accès : elle y reste sans aucun bloc sur le diagramme, le temps que sa fiche nomme ce VI. Dans une vue web de même : la lecture que « Créer une variable… » a posée dans le VI principal peut en être supprimée'],
      ['Pendant qu\'un VI de rappel s\'exécute', 'les gestes suivants attendent, dans leur ordre : aucun ne se perd, mais un VI long retarde les autres'],
      ['Un bouton armé', 'reste enfoncé le temps de son VI de rappel, s\'y lit vrai, et retombe quand le VI a fini'],
      ['Une commande que plusieurs éléments d\'une vue montrent', 'appelle le VI de chacun, dans l\'ordre des éléments ; le même VI, une seule fois'],
      ['Une barre de menus, des onglets', 'ont le même champ, sur la face-avant comme dans la vue web, dès qu\'une commande reçoit l\'article choisi, ou dit l\'onglet montré. Le VI est appelé à chaque choix ; « valeur » est le nom de l\'article, celui de l\'onglet, ou son rang si leur variable est un nombre. Cette variable n\'a pas à se voir, ni à être lue par le diagramme'],
      ['Un tableur, un arbre', 'ont le même champ. Pour un tableur, « valeur » est le tableau entier, à chaque case validée, à chaque ligne ajoutée, retirée ou déplacée — pour savoir quelle case, prenez « À une case changée » ; pour un arbre, c\'est le nom de la branche choisie'],
      ['Fenêtre fermée', '« Exécuter l\'IHM » finit, « fenêtre fermée » à vrai ; le diagramme a dix secondes pour finir de lui-même, comme avec une commande d\'arrêt'],
      ['Une erreur dans un VI de rappel', 'sort par « Exécuter l\'IHM », ou par « Traiter les événements » : une gestion d\'erreur autour du bloc l\'attrape'],
      ['Avec une structure d\'événements', 'la même commande peut avoir un VI de rappel et un cadre : chacun reçoit son exemplaire de chaque geste'],
      ['Ce qui n\'est pas un VI de rappel', 'le VI dont part le programme et ceux qui l\'appellent, un VI qui exécute l\'IHM, un membre de classe, un VI générique ou surchargé, un VI à entrée répétable, un VI qui a pour entrée une référence ou un objet : la vérification dit lequel, et pourquoi'],
      ['Aucun bloc n\'exécute l\'IHM', 'aucun VI de rappel n\'est appelé, et la vérification le dit'],
      ['VI exécuté depuis sa face-avant', 'ses commandes appellent leurs VI de rappel de la même façon, s\'il exécute l\'IHM'],
      ['Programme sans fenêtre', '« Exécuter l\'IHM » rend la main aussitôt, « fenêtre fermée » à vrai'],
      ['Arborescence du projet', 'un VI de rappel s\'y range sous le VI dont l\'IHM l\'appelle ; renommé, les commandes qui le nomment le suivent'],
      ['Dans le code C++', 'fl_rappels.cpp : une fonction par commande, qui appelle ses VI avec ce que porte l\'événement, et leur table'],
      ['Limites', 'une page web écrite à la main n\'appelle aucun VI, et l\'aperçu d\'une vue sans compiler non plus ; un clic est celui du bouton principal ; un élément grisé n\'en appelle aucun'],
    ],
  },
  {
    id: 'taches', group: 'Diagramme', title: 'Tâches',
    intro: [
      'Le contenu d\'une tâche s\'exécute dans un fil à lui, en même temps que le reste du diagramme. Elle part dès que ce qu\'elle reçoit par ses tunnels d\'entrée est prêt, avec la valeur de ce moment-là. Le diagramme l\'attend juste avant le premier bloc qui lit l\'un de ses tunnels de sortie, et au plus tard à la fin du cadre qui la contient ; une erreur levée dans la tâche reprend alors son chemin.',
      'Une variable que la tâche partage avec le reste du VI, ou avec une autre tâche, se lit et s\'écrit sous un verrou : chaque lecture en prend une copie. Une mise à jour, lire puis écrire, n\'est protégée d\'un bloc à l\'autre que dans une section exclusive.',
      'La borne ■ prend un jeton d\'arrêt (« Obtenir un jeton d\'arrêt »). « Demander l\'arrêt » sur ce jeton fait sortir ses boucles While et cadencées à la fin de leur tour, interrompt ses attentes, et « Arrêt demandé ? » le lui dit. Non câblée, la tâche a le jeton de celle qui la lance. Son nom, facultatif, se lit sur son onglet et la désigne si le programme se bloque.',
      'Une boucle For aux tours parallèles exécute ses tours en même temps, dans un ordre qui change d\'une exécution à l\'autre : un fil par cœur pour des calculs, un par tour pour des tours qui attendent. Un tunnel de sortie indexé range la valeur de chaque tour à sa place ; un tunnel ordinaire garde celle du dernier tour, N − 1. Pas de registre à décalage. Une variable écrite dans la boucle est partagée entre ses tours ; une erreur levée par un tour empêche d\'en commencer d\'autres, puis reprend son chemin.',
    ],
    rows: [
      ['Tâche', 'son contenu s\'exécute dans un fil à lui, en même temps que le reste du diagramme ; elle part dès que ce qu\'elle reçoit est prêt'],
      ['Tunnel de sortie d\'une tâche', 'ce qui le lit attend qu\'elle ait fini ; le cadre qui la contient l\'attend aussi, à sa fin'],
      ['Variable lue ou écrite par une tâche, et par autre chose', 'partagée : chaque accès passe par un verrou, et chaque lecture en prend une copie'],
      ['Erreur levée dans une tâche', 'reprend son chemin quand on l\'attend : une gestion d\'erreur autour de la tâche l\'attrape'],
      ['Nom d\'une tâche', 'dans ses propriétés : il se lit sur son onglet, et la désigne si le programme se bloque'],
      ['Boucle For, « Exécuter les tours en parallèle »', 'ses tours s\'exécutent en même temps, sur plusieurs fils (propriétés, ou clic droit sur le bord) ; elle se dessine comme une pile de feuilles'],
      ['Tunnel de sortie indexé d\'une boucle parallèle', 'range la valeur de chaque tour à sa place, quel que soit l\'ordre où ils finissent ; pas de registre à décalage'],
    ],
  },
  {
    id: 'synchro', group: 'Diagramme', title: 'Synchronisation',
    intro: [
      'Une section exclusive sans rien sur sa borne de verrou prend celui des variables partagées entre les tâches : une lecture suivie d\'une écriture, compteur = compteur + 1, y forme un tout, qu\'aucune autre tâche ne coupe. Gardez-la courte : une attente sous ce verrou bloque toutes les tâches qui lisent ou écrivent une variable partagée ; une tâche ne s\'y lance pas.',
      'Un verrou câblé sur la borne : elle n\'exclut que les sections et les blocs « Verrouiller » de ce verrou, et une tâche qui le tient déjà y entre sans attendre. Un sémaphore : elle y tient une place, et pas plus de tâches qu\'il n\'a de places ne s\'y trouvent à la fois. Un verrou lecteurs-écrivain : pour une donnée lue souvent et changée rarement ; une section de lecture s\'exécute avec d\'autres, une section d\'écriture seule, et un écrivain qui attend passe avant les lecteurs qui arrivent.',
    ],
    rows: [
      ['Fil à trait double fin', 'une référence : file d\'attente, notificateur, verrou, verrou lecteurs-écrivain, sémaphore, barrière, compteur atomique, jeton d\'arrêt ; ses copies désignent le même objet'],
      ['Clic droit sur une entrée de référence', '« Obtenir… » pose le bloc qui crée l\'objet ; avec un nom, il retrouve celui de ce nom, n\'importe où dans le programme'],
      ['File d\'attente', 'ce qu\'une tâche y dépose, une autre le retire, dans l\'ordre ; fermée et vide, « fermée ? » dit au consommateur de s\'arrêter'],
      ['Borne ■ d\'une tâche', 'un jeton d\'arrêt : « Demander l\'arrêt » fait finir leur tour à ses boucles et tourner court ses attentes'],
      ['Section exclusive', 'son contenu s\'exécute sous un verrou, rendu à la fin ; sans rien sur son cadenas, celui des variables partagées : compteur = compteur + 1 ne perd rien'],
      ['Verrou ou sémaphore sur le cadenas', 'la section n\'exclut que celles du même verrou ; un sémaphore y limite le nombre de tâches à la fois'],
      ['Verrou lecteurs-écrivain sur le cadenas', 'la section le tient pour écrire, seule, ou pour lire, avec d\'autres lecteurs : le choix est dans ses propriétés, et son onglet le dit'],
      ['Compteur atomique', 'un entier que plusieurs tâches changent sans verrou et sans rien perdre ; une tâche peut attendre qu\'il atteigne une valeur'],
      ['Erreur −9, interblocage', 'des tâches s\'attendent l\'une l\'autre, ou plus rien ne peut réveiller le programme : au lieu de rester bloqué, il dit qui attend quoi'],
    ],
  },
  {
    id: 'instruments', group: 'Communication', title: 'Instruments',
    rows: [
      ['Bouton « Instruments »', 'la bibliothèque des profils (les commandes d\'un instrument) et la console, pour essayer une commande à la main'],
      ['Fil turquoise', 'une session d\'instrument : reliez la sortie « session » de chaque bloc à la suivante, l\'ordre des échanges suit le fil'],
      ['Clic droit sur une entrée « session »', '« Ouvrir un instrument » pose le bloc qui ouvre la session'],
      ['Délai dépassé', 'erreur −7 ; la session reste ouverte, et la commande suivante attend d\'abord une réponse en retard pour la jeter'],
      ['Session dans deux tâches', 'chaque question et sa réponse se suivent, sans que l\'autre tâche s\'intercale'],
    ],
  },
  {
    id: 'liaisons', group: 'Communication', title: 'Liaisons',
    rows: [
      ['Fil bleu à trait double fin', 'une liaison : un port série, une connexion TCP, un pipe nommé, ou un programme lancé dont on tient l\'entrée et la sortie ; reliez la sortie « liaison » de chaque bloc au suivant'],
      ['Clic droit sur une entrée « liaison »', 'pose le bloc qui l\'ouvre : port série, TCP, pipe nommé, programme'],
      ['Une chaîne', 'contient les octets, tels quels ; le groupe « Octets » les découpe, les écrit en hexadécimal, en fait des nombres et des sommes de contrôle'],
      ['« délai dépassé ? »', 'le délai a passé sans que la lecture aboutisse : rien n\'est perdu, ce qui est arrivé attend la lecture suivante ; −1 attend sans fin, 0 n\'attend pas'],
      ['« fermée ? »', 'l\'autre bout a fermé, et tout a été lu : plus rien ne viendra'],
      ['« Écouter un port », « Créer un pipe nommé »', 'le côté serveur : « Attendre un client » rend la liaison de chacun'],
      ['« Recevoir dans une file »', 'la réception se fait en arrière-plan pendant que le diagramme continue ; « Retirer de la file » lit ce qui est arrivé, quand il veut'],
      ['Fil ardoise à trait double fin', 'une connexion SSH : l\'hôte, le compte, et la façon de s\'y présenter (une clé, ou un mot de passe) ; « Connexion SSH » la crée, et rien n\'est envoyé avant le bloc qui s\'en sert'],
      ['« Exécuter à distance », « Envoyer un fichier (SCP) »', 'le programme passe par le client OpenSSH du système (ssh, scp), que Windows 10 et 11 fournissent ; « SSH disponible ? » dit s\'il est là'],
      ['« Ouvrir une liaison SSH »', 'une commande distante qui dure, ou un dialogue : sa liaison se lit et s\'écrit comme les autres'],
      ['Erreur −10', 'la liaison est fermée ou rompue (câble débranché, connexion perdue), ou n\'a pas pu s\'ouvrir ; une connexion SSH a échoué (hôte muet, clé ou mot de passe refusés)'],
    ],
  },
  {
    id: 'web', group: 'Communication', title: 'Web',
    rows: [
      ['« Lire une adresse (GET) », « Envoyer des données (POST) »', 'le programme fait la requête lui-même, en HTTP ou en HTTPS, sans programme externe ; la réponse en JSON se lit par « Lire dans un texte JSON »'],
      ['Entrée « session » sans fil', 'les réglages ordinaires : certificat vérifié, redirections suivies, proxy du système'],
      ['Fil rose à trait double fin', 'une session web : une adresse de base, des en-têtes, des identifiants ou un jeton pour toutes ses requêtes, et les cookies gardés de l\'une à l\'autre'],
      ['Propriété « Une réponse 4xx ou 5xx est une erreur »', 'cochée, une réponse comme 404 lève l\'erreur −11 ; décochée, elle se lit comme une autre, et la sortie « code » dit ce qu\'il en est'],
      ['« Télécharger un fichier », « Envoyer un fichier »', 'le fichier passe à mesure, sans tenir en mémoire'],
      ['« Servir (HTTP) »', 'le programme répond aux navigateurs : « Attendre une requête » rend ce qu\'un client demande, un bloc « Répondre » lui répond ; sans réponse, il reçoit « 404 »'],
      ['Clic droit sur une entrée « session », « serveur » ou « requête »', 'pose le bloc qui la crée'],
      ['Dans une tâche priée de s\'arrêter', 'la requête en cours est abandonnée sans erreur : le bloc rend un corps vide, et le code 0'],
      ['Erreur −11', 'la requête n\'a pas eu de réponse (hôte introuvable, connexion refusée, délai, certificat refusé), ou le serveur a répondu 4xx ou 5xx'],
    ],
  },
  {
    id: 'systeme', group: 'Communication', title: 'Système',
    rows: [
      ['« Ce PC », « Mémoire », « Processeur », « Espace disque »…', 'ce que le programme sait de la machine où il tourne : son nom, le compte, le système et sa version, la mémoire, la batterie, les disques ; cela se lit sous Windows comme sous Linux'],
      ['« Windows ? »', 'vrai sous Windows, seul système où l\'écran, le clavier, la souris et les fenêtres se lisent : une condition choisit ce que fait le programme ailleurs'],
      ['Les touches', 'se nomment en clair, en français ou en anglais : « A », « F5 », « Entrée », « Échap », « Ctrl+S », « Alt+F4 » ; un caractère seul désigne la touche qui le donne'],
      ['Fil violet à trait double fin', 'une fenêtre : « Trouver une fenêtre » la cherche par son titre (en entier, son début ou un morceau), par le programme qui la tient (« notepad.exe ») ou par sa classe ; « trouvée ? » dit s\'il y en a une'],
      ['Clic droit sur une entrée « fenêtre »', 'pose le bloc qui la trouve, ou qui l\'attend'],
      ['« Attendre une fenêtre »', 'celle que va ouvrir un programme qu\'on vient de lancer ; « Fermer la fenêtre » attend qu\'elle ait disparu'],
      ['« Taper un texte », « Appuyer sur des touches », « Cliquer »', 'le clavier et la souris simulés : ils vont à la fenêtre au premier plan, que « Mettre au premier plan » choisit d\'abord'],
      ['« réussi ? » faux', 'Windows refuse parfois qu\'un programme change la fenêtre au premier plan ; le bouton de la fenêtre clignote alors dans la barre des tâches'],
      ['Un programme lancé en administrateur', 'ne reçoit pas le clavier et la souris simulés d\'un programme qui ne l\'est pas, et ne dit pas son nom'],
      ['Dans une tâche priée de s\'arrêter', 'les attentes (une touche, une fenêtre, sa fermeture, la pause entre deux caractères) tournent court'],
      ['Erreur −13', 'hors de Windows, l\'écran, le clavier, la souris, les fenêtres et la simulation ; un nom de touche inconnu ; aucune fenêtre sur le fil, ou une fenêtre fermée'],
    ],
  },
  {
    id: 'wifi', group: 'Communication', title: 'Wi-Fi',
    rows: [
      ['« Lister les réseaux Wi-Fi »', 'les points d\'accès que voit la carte, du plus fort au plus faible : nom, BSSID, RSSI, canal, bande, sécurité, âge de la mesure ; par l\'API du système (Native Wifi sous Windows, nl80211 sous Linux), sans rien à installer'],
      ['Le RSSI', 'la puissance reçue d\'un point d\'accès, en dBm : −30 tout près, −90 à la limite. 0 dBm vaut 1 mW ; 10 dB de moins, dix fois moins de puissance'],
      ['Un réseau, plusieurs BSSID', 'une box et ses répéteurs, ses bandes de 2,4, 5 et 6 GHz : autant de points d\'accès, chacun à son adresse (son BSSID). Pour localiser, désignez-les par leur BSSID'],
      ['Une interface', 'vide : la première ; sinon un numéro dans l\'ordre de « Lister les interfaces Wi-Fi », ou une partie de son nom'],
      ['« nouveau balayage ? »', 'vrai : un balayage, attendu jusqu\'à sa fin (quelques secondes) ; faux : ce que le système a vu en dernier, aussitôt. Sous Linux, un balayage demande les droits d\'administrateur ; sans eux, l\'« âge » dit de quand date chaque mesure'],
      ['Sous Windows 11', 'lister les réseaux et lire la connexion demandent la localisation : Paramètres > Confidentialité et sécurité > Localisation, « Autoriser les applications de bureau à accéder à votre emplacement »'],
      ['Lisser', 'le RSSI saute de plusieurs dB d\'une mesure à l\'autre : « Lisser le RSSI » sur un tableau de mesures, ou « pas à pas » dans une boucle, son entrée « recommencer ? » vraie au premier tour'],
      ['La distance', 'le modèle log-distance : RSSI = RSSI à 1 m − 10·n·log₁₀(d). « Calibrer le modèle » trouve le RSSI à 1 m et l\'exposant n d\'après des mesures à des distances connues ; sans calibrage, une estimation du simple au double'],
      ['« Position par trilatération »', 'la position d\'après les distances de trois points d\'accès ou plus, de positions connues et non alignés ; l\'« écart » dit à quel point les distances s\'accordent'],
      ['Erreur −18', 'aucune interface Wi-Fi, une interface éteinte ou sa radio coupée, le service WLAN arrêté, Windows qui refuse l\'accès (la localisation), un réglage hors de ses bornes, trop peu de points d\'accès, ou des points alignés'],
    ],
  },
  {
    id: 'bluetooth', group: 'Communication', title: 'Bluetooth',
    rows: [
      ['« Chercher les appareils Bluetooth »', 'les appareils vus pendant la durée, du plus fort au plus faible : nom, adresse, RSSI, type (classique, BLE, les deux), catégorie ; par le système (BlueZ sous Linux, l\'API Bluetooth et WinRT sous Windows), sans rien à installer'],
      ['Classique ou BLE', 'le Bluetooth classique (BR/EDR) relie casques, téléphones, voitures ; le BLE (Bluetooth Low Energy) sert aux balises, montres et capteurs, qui annoncent leur présence plusieurs fois par seconde'],
      ['Le RSSI', 'la puissance reçue d\'un appareil, en dBm, comme pour le Wi-Fi ; ses calculs sont ceux de la famille Wi-Fi : « Lisser le RSSI », « Distance d\'après le RSSI », « Calibrer le modèle », « Position par trilatération »'],
      ['« Mesurer le RSSI d\'un appareil »', 'toutes les mesures de la durée et leurs instants, et leur médiane ; l\'appareil désigné par son adresse ou par son nom'],
      ['Une adresse qui change', 'un téléphone ou une montre récente change d\'adresse BLE toutes les quelques minutes, pour ne pas être suivi : désignez-le par son nom ; une balise garde la sienne'],
      ['« Écouter les annonces BLE »', 'chaque annonce : l\'adresse, le nom, le RSSI, la puissance d\'émission, les données du fabricant et de service en hexadécimal, les UUID des services'],
      ['Une balise iBeacon', '« Lire un iBeacon » lit ses données du fabricant : UUID, major, minor, et sa puissance mesurée à 1 m, le « RSSI à 1 m » de « Distance d\'après le RSSI »'],
      ['Sous Windows', 'le RSSI ne se mesure que pour un appareil BLE : Windows ne le donne pas pour un appareil classique. La recherche classique dure un multiple de 1,28 s ; le BLE passe par l\'adaptateur par défaut'],
      ['Sous Linux', 'BlueZ, le service Bluetooth, par le bus système D-Bus ; il ne signale un RSSI que s\'il change, et les données d\'une annonce à chaque fois. Un adaptateur éteint s\'allume par « bluetoothctl power on »'],
      ['Erreur −19', 'aucun adaptateur, un adaptateur éteint ou bloqué, BlueZ absent ou qui refuse, Windows qui refuse l\'écoute, une durée hors de 0 à 3600 s, un appareil non désigné, des données qui ne sont pas de l\'hexadécimal'],
    ],
  },
  {
    id: 'gatt', group: 'Communication', title: 'Connexion BLE (GATT)',
    rows: [
      ['« Connecter un appareil BLE »', 'se connecte à un appareil BLE (un capteur, une montre, une carte faite main) désigné par son adresse ou par son nom, et lit ses services et ses caractéristiques ; rend un fil « appareil BLE », une référence, comme une caméra'],
      ['Le GATT', 'un appareil BLE range ses données en services (la batterie, la fréquence cardiaque…), et chacun en caractéristiques, désignées par un UUID : court pour les standards (« 2A19 », le niveau de batterie), entier pour les autres (« 6e400003-b5a3-f393-e0a9-e50e24dcca9e »)'],
      ['« Lister les caractéristiques »', 'ce que l\'appareil offre : le service, la caractéristique, son nom quand il est connu, et ce qu\'elle permet (lecture, écriture, notification…)'],
      ['Lire, écrire', 'des octets, dans une chaîne, comme ceux d\'une liaison : « Octet », « Octets en nombres » (le poids faible en tête), « Octets en hexadécimal » et « Hexadécimal en octets » s\'en servent ; un texte s\'écrit tel quel. Une lecture interroge l\'appareil, jamais un cache'],
      ['Les notifications', '« Activer les notifications » demande à l\'appareil d\'envoyer chaque nouvelle valeur ; « Attendre une notification » les prend une à une, dans l\'ordre, sans en perdre (jusqu\'à 10 000 en attente)'],
      ['Les mesures standard', '« Décoder la fréquence cardiaque » (2a37, les ceintures et les montres) et « Décoder un nombre IEEE 11073 » (les thermomètres, tensiomètres, glucomètres)'],
      ['Un port série BLE', 'beaucoup de cartes (nRF, ESP32) offrent le port série de Nordic : écrire dans 6e400002-b5a3-f393-e0a9-e50e24dcca9e, recevoir par les notifications de 6e400003-…'],
      ['L\'appairage', 'un appareil qui le demande s\'appaire d\'abord : dans Paramètres > Bluetooth et appareils sous Windows, par « bluetoothctl pair » sous Linux ; l\'erreur le dit. Un appareil BLE connecté à un téléphone ne s\'annonce souvent plus'],
      ['Déconnecter', '« Déconnecter l\'appareil BLE », ou de lui-même quand plus rien ne s\'en sert ; un appareil connecté avant (par le système, ou un autre programme) le reste'],
      ['Sous Windows', 'Windows 10 (version 1703) ou plus récent ; la connexion est maintenue entre les opérations ; les services que Windows se réserve (claviers, souris) n\'apparaissent pas'],
      ['Erreur −19', 'un appareil introuvable ou qui ne répond pas à temps, une caractéristique absente, qui ne se lit ou ne s\'écrit pas ainsi, un appairage demandé, un appareil perdu en cours de route'],
    ],
  },
  {
    id: 'bibliotheques', group: 'Communication', title: 'Bibliothèques (DLL)',
    intro: [
      'Une bibliothèque est une DLL que le programme appelle : un pilote d\'instrument, une bibliothèque d\'un fournisseur, une DLL écrite par votre équipe. Elle se déclare dans le projet, avec son en-tête .h ; chaque fonction cochée devient un bloc.',
    ],
    rows: [
      ['Menu « ⋯ » du projet, « Ajouter », « Bibliothèque (DLL)… »', 'crée sa page : le fichier de la DLL sous Windows (« ftd2xx.dll ») et sous Linux, et son en-tête'],
      ['L\'en-tête', 'celui du fournisseur, tel quel (« Importer un fichier .h… »), ou quelques déclarations : « int mesure(int voie, double* valeur); ». Filaire en lit les typedef, struct, enum, #define, #ifdef, #pragma pack, WINAPI, __declspec ; ce qu\'il ne comprend pas s\'affiche sous lui'],
      ['Une case par fonction', 'en fait un bloc de la famille « Bibliothèques », rangé sous le nom de la bibliothèque, avec une entrée par paramètre et la sortie « résultat »'],
      ['Les types du C', 'les entiers et les flottants de même taille ; BOOL et bool, un booléen ; char* et wchar_t*, une chaîne ; void*, un HANDLE, un pointeur de fonction, une adresse sur un fil U64'],
      ['Une struct, une enum', 'deviennent un cluster et une énumération du projet, sur la page des types, dans la disposition en mémoire de la DLL (#pragma pack compris) ; char nom[16] y est une chaîne'],
      ['Les réglages d\'une fonction', 'ce que la déclaration ne dit pas : un pointeur porte une valeur, un tableau ou une adresse, en entrée, en sortie ou les deux ; la taille d\'un tampon de sortie, fixe ou celle d\'un autre paramètre ; un entier calculé seul, la longueur d\'un tableau d\'entrée ; les annotations _In_, _Out_writes_(n) de Windows les règlent d\'office'],
      ['« Contrôle » du résultat', 'un résultat non nul, négatif, ou nul (comme les fonctions de Windows qui rendent FALSE) lève une erreur qui porte ce code, ou celui du système'],
      ['Où la DLL se cherche', 'à côté du programme, puis dans les dossiers de Windows et du PATH ; rangée dans le dossier dll/ du projet, elle est copiée à côté du programme à chaque compilation'],
      ['« Charger », « Décharger », « Chargée ? »', 'la bibliothèque se charge à l\'appel de sa première fonction ; « Charger » le fait plus tôt, depuis un chemin choisi pendant l\'exécution s\'il le faut'],
      ['Erreur −14', 'la DLL introuvable, ou d\'une autre architecture que le programme (une DLL 32 bits dans un programme 64 bits, une DLL x64 dans un programme ARM64), ou la fonction absente'],
      ['Pas encore', 'les fonctions de rappel (un pointeur de fonction se passe comme une adresse, 0 pour aucune), les arguments variables (« ... »), les unions'],
    ],
  },
  {
    id: 'fichiers', group: 'Code C/C++', title: 'Fichiers C/C++ d\'un diagramme',
    intro: [
      'Un projet à diagrammes peut contenir des fichiers C et C++ écrits à la main, dans son dossier code/. Ils sont compilés et liés avec le code des VI ; le diagramme appelle leurs fonctions, et ils appellent les VI. Un projet sans aucun diagramme a son sujet : « Projet C ou C++ textuel ».',
    ],
    rows: [
      ['Menu « ⋯ » du projet, « Ajouter », « Nouveau fichier C/C++… »', 'crée un fichier .cpp, .c ou .h, et l\'ouvre dans un onglet ; « Fichiers C/C++ existants… » copie ceux de votre disque'],
      ['L\'onglet du fichier', 'l\'éditeur de code (il a son sujet), avec les bibliothèques à gauche. Ctrl+S enregistre ; compiler enregistre aussi'],
      ['Une fonction devient un bloc', 'il suffit de la déclarer dans un .h : « double moyenne(const std::vector<double>& valeurs); ». Elle se glisse depuis l\'arbre du projet, ou se choisit dans la famille « Fichiers C/C++ »'],
      ['Les types', 'les entiers de 8 à 64 bits, float, double, bool, std::string, const char*, et les std::vector de ces valeurs'],
      ['Une référence non constante', '« double& x » se lit et s\'écrit : une entrée facultative et une sortie'],
      ['Appeler un VI', '#include "vi_Nom.h", puis vi_Nom(entrées, sorties) ; l\'onglet « Code C++ » montre sa déclaration exacte'],
      ['Un fichier .c', 'est compilé en C : son en-tête entoure ses déclarations de extern "C", sans quoi l\'édition de liens ne trouve pas ses fonctions'],
      ['Une erreur du compilateur', 'est rendue au fichier et à la ligne : un clic dessus l\'ouvre'],
      ['Un autre éditeur en parallèle', 'un fichier modifié ailleurs est relu au retour dans Filaire ; s\'il a changé des deux côtés, l\'enregistrement demande avant d\'écraser'],
      ['Pas encore', 'en blocs : les pointeurs autres que const char*, les struct, enum et classes de vos fichiers, les surcharges (la première compte). Le main() reste celui de l\'outil ; pour écrire le vôtre, créez un projet textuel'],
    ],
  },
  {
    id: 'projettextuel', group: 'Code C/C++', title: 'Projet C ou C++ textuel',
    intro: [
      'Un projet peut se passer de diagramme : des fichiers C ou C++, leurs dossiers et votre main(), comme dans un IDE classique. Filaire les compile tels qu\'ils sont écrits, les lie et les exécute. F5, la console, la liste des erreurs, la sortie en programme, en DLL ou en .lib sont ceux de tous les projets.',
    ],
    rows: [
      ['« Nouveau projet… », « C++ » ou « C »', 'crée le projet et sa première source ; « Ce qu\'il produit » : un programme, une DLL ou une bibliothèque statique, que « Sortie », au menu du projet, change ensuite'],
      ['Clic droit sur le projet, « Ajouter »', 'un fichier C/C++, un dossier, neufs ou existants (un dossier de l\'arbre a les mêmes) ; « Dossier existant… » copie un code que vous avez déjà, ses sous-dossiers compris, sans ce qu\'une compilation y a laissé'],
      ['« Modèle », dans « Nouveau fichier »', 'un en-tête et sa source, une classe, un main, un WinMain, un DllMain, ou l\'un de vos extraits ; un nom comme « capteurs/sonde.cpp » le range dans son dossier'],
      ['Glisser un fichier, un dossier', 'le range ailleurs ; « Renommer… » accepte aussi un chemin. Les `#include` qui le citent restent à corriger'],
      ['Les `#include` entre vos fichiers', 'un en-tête se trouve par son nom, d\'où qu\'on l\'inclue : chaque dossier qui en contient un est donné au compilateur'],
      ['« Exclure du programme »', 'garde une source ou un dossier dans le projet sans le compiler, ni y chercher un en-tête : un second main, un essai, une version pour un autre système'],
      ['Un fichier .c', 'est compilé en C, un .cpp en C++ ; les deux se mêlent, à condition que l\'en-tête d\'un .c entoure ses déclarations de `extern "C"`'],
      ['Arguments du programme', 'au-dessus de la console : ce que reçoit argv ; les guillemets gardent deux mots ensemble'],
      ['Une erreur', 'mène à sa ligne, celle du compilateur comme celle de l\'éditeur de liens : la fonction qui manque, à l\'endroit de l\'appel ; celle qui est définie deux fois, à la seconde'],
      ['Autres fichiers', 'un texte, un .csv, un .json, un .md se rangent dans le projet et s\'ouvrent aussi. Le programme lancé par Filaire part du dossier du projet : « code/mesures.csv » y mène'],
      ['Sur le disque', 'le dossier code/ du projet, tel que vous l\'écrivez : un autre éditeur, git ou un makefile y travaillent en même temps'],
    ],
  },
  {
    id: 'editeurcode', group: 'Code C/C++', title: 'Éditeur de code',
    intro: [
      'L\'onglet d\'un fichier C ou C++ : coloration, complétion, aide de signature, numéros des lignes, fautes dans la marge. Sa barre dit où l\'on est et porte les commandes courantes ; à droite, la liste de ce que le fichier définit ; à gauche, les bibliothèques et les outils.',
    ],
    rows: [
      ['Complétion', 'vient en tapant, ou par Ctrl+Espace : ce que définissent ce fichier et les autres du projet, puis les bibliothèques du C et du C++ ; celles de Windows ou de Qt, si le fichier en inclut un en-tête. Un nom choisi ajoute l\'`#include` qui lui manque'],
      ['« #include » suivi de « < » ou de « " »', 'propose les en-têtes du système, ou ceux du projet'],
      ['Ctrl+F, Ctrl+H', 'cherchent et remplacent dans le fichier ; F3 et Maj+F3 vont à la place suivante, à la précédente'],
      ['Ctrl+Maj+F', 'cherche et remplace dans tout le projet, dans le volet du bas ; « Défaire » rend chaque fichier comme il était'],
      ['F12, ou Ctrl+clic', 'va à la définition du nom où est le curseur ; de la définition, à sa déclaration ; d\'un `#include`, au fichier'],
      ['Maj+F12', 'cherche les usages de ce nom dans tout le projet'],
      ['Alt+O', 'passe de l\'en-tête à la source du même nom, et retour'],
      ['Ctrl+G', 'va à une ligne ; « 12:5 » va aussi à la colonne'],
      ['Nom de la fonction, dans la barre', 'celle où est le curseur ; un clic donne la liste des autres'],
      ['Ctrl+:', 'commente les lignes choisies, ou leur rend le jour ; Ctrl+/ aussi'],
      ['Tab, Maj+Tab', 'décalent les lignes choisies'],
      ['Alt+↑, Alt+↓', 'montent, descendent des lignes ; avec Maj, en font une copie'],
      ['Ctrl+D', 'fait une copie des lignes choisies, dessous ; Ctrl+Maj+K les supprime'],
      ['Ctrl+Entrée', 'ouvre une ligne sous celle-ci, où que soit le curseur'],
      ['« /** » puis Entrée', 'au-dessus d\'une fonction : son commentaire, avec une ligne par paramètre'],
      ['Clic droit', 'la définition, la fiche de bibliothèque, « Insérer », les usages ; Maj + clic droit garde le menu du navigateur'],
      ['Ctrl+Z', 'défait geste par geste, un remplacement entier d\'un coup ; chaque fichier a le sien'],
      ['Une faute du compilateur', 'rougit le numéro de sa ligne, qui dit le message au survol, et se lit sous le texte ; la marque suit sa ligne quand le texte bouge'],
      ['Un autre éditeur en parallèle', 'un fichier modifié ailleurs est relu au retour dans Filaire ; s\'il a changé des deux côtés, l\'enregistrement demande avant d\'écraser'],
    ],
  },
  {
    id: 'explorateur', group: 'Code C/C++', title: 'Bibliothèques et outils',
    intro: [
      'À gauche d\'un fichier de code : les fonctions du projet, des extraits de code, des convertisseurs, et 3 279 fiches du C, du C++ et de Qt. Un clic ouvre une fiche à droite : ce que fait la fonction, un champ par paramètre, le code tel qu\'il s\'écrira. Les fiches du C, du C++ et de Qt sont rédigées en anglais.',
    ],
    rows: [
      ['Rechercher une fonction', 'par son nom, son en-tête, son groupe ou un mot de sa description, dans n\'importe quel ordre ; les flèches et Entrée suffisent'],
      ['« Insérer »', 'écrit l\'appel au curseur et ajoute l\'`#include` qui manque ; Ctrl+Z défait les deux. Un double-clic insère sans passer par la fiche ; glisser une ligne la pose où vous la lâchez'],
      ['Un paramètre', 'quand il n\'admet que certaines valeurs, le chevron de son champ les donne, avec leur sens ; un chemin se choisit dans le navigateur de fichiers. Un dernier argument facultatif, vidé, quitte l\'appel'],
      ['« Affecter à »', 'la variable qui reçoit ce que l\'appel rend : « total », ou « auto total » pour la déclarer'],
      ['Maj+F1', 'la fiche du nom où est le curseur'],
      ['« Ce projet »', 'les fonctions de vos en-têtes, avec le commentaire écrit au-dessus d\'elles'],
      ['« Extraits », Ctrl+Alt+I', 'l\'en-tête d\'un fichier et ses évolutions, des titres de section, une machine à états, un port série, un client TCP… Votre nom et votre société, saisis une fois, s\'y retrouvent'],
      ['« Garder la sélection comme extrait… »', 'au clic droit, « Insérer » : elle rejoint « Mes extraits », d\'un workspace à l\'autre, et sert aussi de modèle à un fichier neuf'],
      ['Les champs d\'un extrait', '`{{port}}` se remplit dans la fiche, `{{port=COM3}}` a une valeur de départ, `{{|}}` dit où va le curseur, ou ce qui était choisi. Se remplissent seuls : `{{fichier}}`, `{{nom}}`, `{{garde}}`, `{{projet}}`, `{{date}}`, `{{annee}}`, `{{auteur}}`'],
      ['Convertisseur de couleurs', 'choisit une couleur, son opacité, et l\'écrit dans la forme voulue : #RRGGBB, 0xRRGGBB, 0xAARRGGBB, RGB() de Windows, QColor, une SDL_Color, des flottants de 0 à 1…'],
      ['Convertisseur de nombres', 'lit du décimal, de l\'hexadécimal, du binaire, de l\'octal ou un petit calcul, sur 8 à 64 bits, signé ou non ; il donne aussi ses octets, dans les deux ordres, et ses bits, qui se basculent d\'un clic'],
      ['Convertisseur de caractères', 'un texte en octets, ou l\'inverse, en UTF-8, en Windows-1252, en UTF-16 ou en points de code ; et la table des caractères'],
      ['Clic droit sur un nombre, une couleur', 'ouvre son convertisseur dessus ; « Remplacer » change ce qui est écrit à cet endroit'],
    ],
  },
  {
    id: 'tableaux', group: 'Données', title: 'Tableaux',
    rows: [
      ['Fil épais', 'porte un tableau ; un trait double, un tableau à deux dimensions'],
      ['Tunnel évidé [ ] sur une boucle', 'indexe : en entrée, un élément du tableau par itération ; en sortie, les valeurs de toutes les itérations'],
      ['Clic droit sur un tunnel', 'active ou retire l\'indexation'],
      ['Boucle For sans N', 's\'arrête au bout du plus court des tableaux indexés'],
      ['Double-clic sur une constante tableau', 'saisit ses valeurs : 1; 2,5; 4 ; une matrice, une rangée par ligne'],
      ['Tableau câblé sur un bloc numérique', 'le bloc s\'applique à chaque élément : un tableau et un nombre, ou deux tableaux, élément par élément, à la taille du plus court'],
      ['Tableaux câblés sur Et, Ou, Non', 'de même, élément par élément ; « Tous vrais ? » et « Au moins un vrai ? » résument un tableau de booléens'],
      ['Deux tableaux sur « Égal ? », « Supérieur ? »…', 'comparés en entier, dans l\'ordre du dictionnaire ; « Égal élément par élément ? » rend un tableau de booléens'],
      ['Famille « Algèbre »', 'vecteurs et matrices : produits, norme, transposée, déterminant, inverse, résolution d\'un système'],
      ['Famille « Analyse »', 'séries de mesures : dérivées, intégrales, statistiques, interpolation, ajustements ; gradient, divergence, rotationnel d\'un champ sur une grille'],
      ['Famille « Signal »', 'signaux de test et bruit, transformée de Fourier et spectre, fenêtres, filtres de Butterworth, moyenne glissante, filtre médian, convolution et corrélation'],
    ],
  },
  {
    id: 'dictionnaires', group: 'Données', title: 'Dictionnaires',
    intro: [
      'Un dictionnaire range des valeurs sous des clés, comme std::map en C++ ou une map de LabVIEW : la tension de chaque voie, le message de chaque code d\'erreur, le nombre de fois que paraît chaque mot. Sa clé est une chaîne ou un entier ; toutes ses valeurs sont d\'un même type : un nombre, un booléen, une chaîne, un tableau, un cluster, une image… Il se copie et se compare comme une valeur.',
    ],
    rows: [
      ['Fil brun, en ruban fait de paires', 'un dictionnaire : ses entrées, rangées par clé, chaque clé une fois'],
      ['« Constante dictionnaire »', 'une entrée par ligne, « U_alim = 5 » ; sa clé et ses valeurs se choisissent dans sa fiche. Une clé qui contient « = » ou des espaces au bord s\'écrit entre guillemets'],
      ['« Construire un dictionnaire »', 'à partir d\'un tableau de clés et d\'un tableau de valeurs de même longueur ; sinon, l\'erreur −5'],
      ['« Chercher dans le dictionnaire »', 'la valeur d\'une clé, et « trouvée ? » ; si la clé n\'y est pas, la valeur par défaut'],
      ['« Insérer », « Retirer », « Fusionner »', 'rendent un autre dictionnaire : celui qui entre ne change pas. Sur un registre à décalage, un dictionnaire s\'enrichit tour après tour'],
      ['« Clés et valeurs »', 'deux tableaux, dans l\'ordre des clés (celui des chaînes, ou croissant pour des entiers) : de quoi le parcourir avec une boucle For'],
      ['Une clé, une valeur d\'un autre type', 'convertie au type du dictionnaire câblé (un point sur l\'entrée) ; un flottant n\'est pas une clé : « Vers entier (I32) » en fait une'],
      ['Type d\'une variable, d\'une borne, d\'une globale, d\'un champ', '« Dictionnaire », puis sa clé, le type de ses valeurs et leur forme'],
      ['« Afficher », « Valeur en chaîne »', '{"U_alim": 5, "I_repos": 0.18}, dans l\'ordre des clés ; « Égal ? » compare deux dictionnaires'],
      ['Blocs JSON', 'un dictionnaire de clés chaînes se lit et s\'écrit comme un objet JSON, si ses valeurs sont des nombres, des booléens, des chaînes ou leurs tableaux'],
      ['Pas de tableau de dictionnaires', 'ni de dictionnaire de dictionnaires, ni de file de dictionnaires : un cluster qui contient un dictionnaire, si'],
      ['Dans le code C++', 'un std::map : un nœud de code y lit d.count(clé), d.at(clé), d.size()'],
    ],
  },
  {
    id: 'clusters', group: 'Données', title: 'Clusters',
    intro: [
      'Un cluster réunit plusieurs valeurs sous un nom, comme une struct en C++ : une mesure avec son unité et son instant, un point avec ses coordonnées. Une variable, une borne de VI ou un champ d\'un autre cluster peuvent être de ce type ; il se copie, se compare, se range dans un tableau ou une file d\'attente. Un champ est une valeur, pas une référence (une file, une liaison), et un cluster ne se contient pas lui-même.',
    ],
    rows: [
      ['Page « Types », « Ajouter un type », « Cluster »', 'déclare un cluster : un nom, et des champs qui ont chacun un nom, un type et une valeur initiale ; un champ peut être un autre cluster du projet, à toute profondeur'],
      ['Fil à l\'âme en pointillé', 'porte un cluster : plusieurs valeurs sous un nom, sur un seul fil ; plus épais, un tableau de clusters'],
      ['« Assembler »', 'compose un cluster : chaque champ montré reçoit une valeur, les autres gardent leur valeur initiale, ou celle du cluster câblé sur « à partir de »'],
      ['« Désassembler »', 'rend les champs d\'un cluster, une sortie par champ montré'],
      ['Un champ qui est lui-même un cluster', 'se montre entier, ou par ses propres champs, à toute profondeur : « limites.min » se lit ou s\'écrit sans second nœud ; clic droit sur le champ, « Choisir le champ »'],
      ['Clic droit sur une broche qui porte un cluster', 'pose « Désassembler » derrière une sortie, « Assembler » devant une entrée, déjà câblés'],
      ['Étirer l\'un ou l\'autre', 'montre un champ de plus ou de moins ; sa fiche choisit lesquels, et le type. La croix à côté d\'un champ, dans la fiche, ou « Retirer cette ligne », au clic droit sur lui, retire celui-là'],
      ['Type d\'une variable, d\'une borne, d\'une globale', 'après les types de base, ceux du projet : un cluster, un tableau de clusters, une file de clusters ; une énumération'],
      ['Égal ?, Sélectionner, les blocs des tableaux, Afficher', 'prennent un cluster comme toute autre valeur ; il n\'a pas d\'ordre : ni tri, ni « Supérieur ? »'],
      ['Renommer un type', 'enregistre les VI ouverts du projet, puis reporte le nom partout ; un champ se renomme sans rien défaire'],
      ['Dans le code C++', 'une struct de l\'espace flt, dans fl_types.h : un nœud de code lit et écrit ses membres par leur nom'],
    ],
  },
  {
    id: 'classes', group: 'Données', title: 'Classes',
    intro: [
      'Une classe réunit des attributs et les membres qui s\'en servent, comme une class en C++ : un instrument et ses commandes, un compteur et ce qui le fait avancer. Son fil porte une référence à un objet : deux fils issus du même objet désignent le même objet.',
      'Ses membres sont des diagrammes, que l\'on ouvre comme des VI : des méthodes, un constructeur, un destructeur. « Cet objet » y désigne l\'objet sur lequel ils s\'exécutent ; ses attributs, même privés, s\'y lisent et s\'y changent. Le constructeur reçoit les entrées d\'« Instancier » ; le destructeur s\'exécute par « Détruire », ou quand plus rien ne désigne l\'objet.',
    ],
    rows: [
      ['Page « Types », « Ajouter un type », « Classe »', 'déclare une classe : ses attributs, comme les champs d\'un cluster, chacun public, protégé ou privé (colonne « Portée »), puis ses membres'],
      ['Ses membres', 'des diagrammes rangés sous la classe dans l\'arbre du projet, qui s\'ouvrent comme des VI : des méthodes, publiques, protégées ou privées, un constructeur et un destructeur, facultatifs'],
      ['Fil à trait double, couleur des objets', 'porte une référence à un objet : deux fils issus du même objet désignent le même objet'],
      ['Famille « Classe » du menu de pose', 'cinq blocs, quel que soit le nombre de classes, et « Méthode parente » dans un membre d\'une classe dérivée : la classe, la méthode, les attributs se choisissent dans le nœud, par un clic droit ou sa fiche'],
      ['« Instancier »', 'crée un objet, ses attributs à leur valeur initiale, puis exécute le constructeur, dont les entrées sont les siennes'],
      ['« Méthode », comme le nœud Invoke de LabVIEW', 'prend la classe de l\'objet câblé et exécute la méthode choisie ; l\'objet ressort en tête des sorties : les appels s\'enchaînent, et ce fil seul fixe leur ordre'],
      ['« Propriétés », comme le nœud de propriétés', 'une ligne par attribut, en lecture (une sortie) ou en écriture (une entrée), exécutées dans l\'ordre ; clic droit sur une ligne : un autre attribut, « Changer en écriture », « Changer en lecture », « Retirer cette ligne », que fait aussi la croix à côté d\'elle dans sa fiche ; étirez le nœud pour en ajouter'],
      ['Getter et setter', 'sur la carte de la classe, cochez la case d\'un attribut pour créer son getter (get_gain) ou son setter (set_gain), décochez pour le supprimer ; un clic sur son nom l\'ouvre, pour le compléter (borner une valeur, compter les écritures…)'],
      ['Accesseurs écrits à la main', 'reconnus à leur nom et à leur forme : un getter get_gain, getGain ou lire_gain, sans entrée, une sortie de son type ; un setter set_gain, setGain ou écrire_gain, une entrée, pas de sortie'],
      ['Hors de la classe qui le déclare', '« Propriétés » passe par l\'accesseur d\'un attribut dès qu\'il en a un, même public ; sans accesseur, un attribut public, ou protégé dans une classe dérivée, se lit et s\'écrit directement, un autre pas du tout'],
      ['Renommer, retyper, supprimer un attribut', 'ses accesseurs suivent : renommés comme lui, leur broche retypée ; supprimés avec lui, après confirmation'],
      ['« Cet objet », dans un membre', 'l\'objet sur lequel il s\'exécute : ses attributs, même privés, et ses méthodes, même privées'],
      ['« Détruire »', 'exécute le destructeur puis libère l\'objet ; s\'en servir ensuite lève une erreur (code −12). Un objet qu\'aucun fil ni aucune variable ne désigne plus est détruit tout seul, son destructeur exécuté'],
      ['Glisser de l\'arbre sur un diagramme', 'une classe pose « Instancier » ; une méthode, « Méthode » ; le constructeur, « Instancier » ; le destructeur, « Détruire »'],
      ['Clic droit sur une broche qui porte un objet', 'propose ses méthodes, « Lire une propriété », « Écrire une propriété » et « Détruire l\'objet », déjà câblés ; devant une entrée, « Instancier »'],
      ['Avec des tâches', 'chaque lecture et chaque écriture d\'un attribut passe par le verrou des variables partagées ; une section exclusive en garde plusieurs ensemble'],
      ['Dans le code C++', 'une class de l\'espace flt, dans fl_types.h, ses membres des fonctions membres, chacun dans son fichier ; le fil, un flrt::Ref'],
    ],
  },
  {
    id: 'heritage', group: 'Données', title: 'Héritage et interfaces',
    intro: [
      'Une classe peut hériter d\'une autre, sa classe de base, sur autant de niveaux que l\'on veut : elle en reçoit les attributs et les méthodes, et ajoute les siens. Un objet de la classe dérivée va partout où un objet de sa base est attendu, sans conversion : sur l\'entrée d\'un VI ou d\'une méthode, dans une variable.',
      'Une méthode virtuelle peut être redéfinie par une classe dérivée : appelée sur un objet, c\'est la méthode de la classe de l\'objet qui s\'exécute, même par un fil qui le voit comme un objet de sa base. Une méthode virtuelle pure n\'a pas de code : sa classe est abstraite, et ne s\'instancie pas ; chaque classe dérivée la redéfinit.',
      'Une interface ne dit que des méthodes, virtuelles pures, sans attribut : ce que promettent les classes qui l\'implémentent. Une classe a une seule classe de base, et autant d\'interfaces qu\'il faut.',
    ],
    rows: [
      ['« Hérite de », sur la carte d\'une classe', 'choisit sa classe de base ; « Implémente » ajoute ou retire ses interfaces'],
      ['« Ajouter un type », « Interface »', 'déclare une interface : ses méthodes, ajoutées comme celles d\'une classe, sont toutes virtuelles pures'],
      ['Portée d\'un attribut, d\'une méthode', 'publique : partout ; protégée : dans les membres de sa classe et des classes qui en dérivent, sur un objet de leur classe ; privée : dans les seuls membres de sa classe'],
      ['Colonne « Virtuelle » d\'une méthode', '« virtuelle » : une classe dérivée peut la redéfinir ; « pure » : elle n\'a pas de code, et sa classe devient abstraite'],
      ['« Redéfinir ▾ », sur la carte d\'une classe dérivée', 'crée une méthode de même nom, aux mêmes entrées et sorties, qui exécute celle de la base par « Méthode parente » : à compléter'],
      ['Une méthode au nom d\'une méthode héritée', 'la redéfinit : celle de la base doit être virtuelle, et les entrées et les sorties les mêmes, du même type, dans le même ordre'],
      ['« Méthode parente », famille « Classe »', 'dans une méthode qui en redéfinit une, exécute celle de la base, comme Call Parent Method de LabVIEW ; dans un constructeur, celui de la base'],
      ['Constructeur d\'une classe dérivée', 'celui de sa base s\'exécute d\'abord, de lui-même ; s\'il a des entrées, le diagramme l\'appelle par « Méthode parente », une seule fois, hors de toute structure'],
      ['Classe dérivée sans constructeur', '« Instancier » exécute celui de l\'ancêtre le plus proche qui en a un, avec ses entrées'],
      ['Destructeurs', 'celui de la classe de l\'objet, puis ceux de ses ancêtres ; même par « Détruire » sur un fil qui voit l\'objet par sa base'],
      ['« Méthode », « Propriétés » sur un objet dérivé', 'proposent aussi les méthodes et les attributs hérités, ceux qui se nomment d\'ici ; un attribut hérité y garde son nom'],
      ['Classe abstraite, interface', '« Instancier » les refuse, et dit quelles méthodes virtuelles pures restent à redéfinir ; le menu « Classe » du nœud les grise'],
      ['Dans le code C++', 'class Voltmetre : public Instrument, public Etalonnable ; virtual, override, = 0 ; un objet dérivé passé à sa base devient flrt::Ref<flt::Instrument>, le même objet'],
    ],
  },
  {
    id: 'surcharge', group: 'Données', title: 'Surcharge',
    intro: [
      'Plusieurs VI peuvent porter le même nom de fonction s\'ils diffèrent par leurs entrées : leur type, leur nombre ou leur ordre. De même plusieurs méthodes d\'une classe, et plusieurs constructeurs. L\'appel choisit la surcharge qu\'il exécute ; ses broches sont les siennes.',
      'Chaque surcharge garde son fichier : « Mesure », « Mesure (2) »… L\'arbre, les onglets et la palette la montrent par le nom de sa fonction, suivi des noms de ses entrées.',
    ],
    rows: [
      ['« Ajouter une surcharge », clic droit sur un VI ou une méthode', 'crée sa copie, de même nom de fonction ; changez ensuite le type ou le nombre de ses entrées, sans quoi la vérification le signale'],
      ['« Ajouter un constructeur », ou ⊕ sur la carte d\'une classe', 'un autre constructeur ; « Instancier » choisit le sien, le premier par défaut'],
      ['« Surcharge », dans les propriétés d\'un appel', 'change la surcharge qu\'exécute l\'appel ; les fils suivent les broches de même nom, puis celles qui restent, dans l\'ordre'],
      ['« Méthode » puis « Surcharge », dans les propriétés de « Méthode »', 'la méthode, puis laquelle de ses surcharges ; « Constructeur », pour « Instancier » et pour « Méthode parente » dans un constructeur'],
      ['Deux surcharges aux mêmes entrées', 'refusées : le C++ ne saurait laquelle exécuter ; une entrée et sortie compte comme une entrée, une entrée répétable comme un tableau'],
      ['Renommer une surcharge', 'elle seule change de nom, et devient une fonction à elle ; le nom d\'une autre fonction surchargée est refusé'],
      ['Surcharge d\'une méthode héritée', 'une méthode de même nom de fonction qu\'une méthode héritée, aux entrées différentes, s\'ajoute à celles de la base ; de même nom de fichier, elle la redéfinit'],
      ['Constructeur d\'une classe dérivée', 'sans « Méthode parente », celui de la base qui n\'a pas d\'entrée s\'exécute d\'abord ; « Méthode parente » choisit l\'un des autres'],
      ['Entrée ou sortie répétable', 'une fonction surchargée les prend en tableaux : ni la liste variable du C, ni le modèle variadique'],
      ['Dans le code C++', 'de vraies surcharges : void vi_Mesure(int32_t brut, double& mesure) et void vi_Mesure(double brut, double& mesure), chacune dans son fichier ; dans une classe dérivée, « using Base::ajouter; » garde visibles celles de la base'],
    ],
  },
  {
    id: 'operateurs', group: 'Données', title: 'Opérateurs',
    intro: [
      'Une classe peut définir les opérateurs +, -, *, /, == et < pour ses objets. « Additionner », « Soustraire », « Multiplier », « Diviser », « Égal ? » et « Inférieur ? » les appliquent quand leur entrée x reçoit un objet de la classe : a + b additionne deux vecteurs, a == b compare deux mesures.',
      'Un opérateur est une méthode de la classe : x est l\'objet sur lequel elle s\'exécute, « Cet objet » ; y, sa seule entrée ; le résultat, sa seule sortie.',
    ],
    rows: [
      ['« Ajouter un opérateur ▾ », sur la carte d\'une classe', 'crée le diagramme de l\'opérateur choisi, nommé d\'après son bloc (« Additionner ») : une entrée « autre », une sortie « résultat », de la classe, ou booléenne pour == et <'],
      ['Additionner deux objets', 'un objet neuf, d\'ordinaire : l\'opérateur l\'instancie et le rend ; les deux objets ne changent pas'],
      ['« Différent ? »', 'le contraire de ==. Sans ==, « Égal ? » et « Différent ? » disent si deux fils désignent le même objet'],
      ['« Supérieur ? », « Inférieur ou égal ? », « Supérieur ou égal ? »', 'passent par < : x > y est y < x, x ≤ y est non (y < x), x ≥ y est non (x < y)'],
      ['L\'objet à gauche', 'x reçoit l\'objet ; 2 × v ne s\'écrit pas, v × 2 si la classe a * pour un nombre'],
      ['Plusieurs opérateurs + dans une classe', 'des surcharges, aux entrées différentes : v + w et v + 2. Le bloc choisit celle qui prend ce que reçoit y'],
      ['Héritage', 'une classe dérivée hérite des opérateurs de sa base, peut les redéfinir s\'ils sont virtuels, et leur ajouter des surcharges'],
      ['Un opérateur est public', 'et n\'a qu\'une entrée et une sortie, d\'un type déclaré ; il ne s\'applique pas à lui-même'],
      ['Dans le code C++', 'un vrai opérateur : flrt::Ref<Vecteur> operator+(const flrt::Ref<Vecteur>& autre), appelé (*a) + b'],
    ],
  },
  {
    id: 'statiques', group: 'Données', title: 'Membres de classe',
    intro: [
      'Un attribut, une méthode appartiennent d\'ordinaire à chaque objet. Un membre de classe appartient à la classe elle-même : un seul attribut pour tous ses objets, une méthode qui s\'exécute sans objet. C\'est le « static » du C++.',
      'La colonne « Sorte » des attributs et la colonne « Rôle » des méthodes, sur la carte de la classe, les règlent ; les cases « Finale » et « Instance unique », sous son nom, la classe elle-même.',
    ],
    rows: [
      ['Attribut de classe', 'un seul pour toute la classe : « Propriétés de la classe » le lit et l\'écrit, sans objet à câbler (dans la fiche de « Propriétés », « Sur : la classe »)'],
      ['Constante de classe', 'un attribut de classe qui ne s\'écrit pas : une valeur (nombre, texte, tableau…), pas un objet'],
      ['Méthode de classe', 's\'exécute sans objet : ni « Cet objet », ni virtuelle ; « Méthode » l\'appelle sans rien câbler, glissée de l\'arbre ou choisie dans sa fiche'],
      ['Méthode constante', 'ne change pas l\'objet : sur « Cet objet », son diagramme lit les attributs, sans les écrire, et n\'appelle que des méthodes et des opérateurs constants. Un getter créé par sa case l\'est'],
      ['Classe finale', 'aucune classe n\'en dérive : « Hérite de » ne la propose plus'],
      ['Classe à instance unique', 'un seul objet, créé à son premier usage par son constructeur, sans entrée : « Instancier » le rend à chaque fois (« Instance »), et il vit jusqu\'à la fin du programme ; « Détruire » le refuse, et aucune classe n\'en dérive'],
      ['Entre des tâches', 'un attribut de classe se lit et s\'écrit sous le verrou des variables partagées, comme un attribut ; l\'instance unique se crée une seule fois, même demandée ensemble'],
      ['Dans le code C++', 'static void convertir(…), static inline int32_t compteur_, static constexpr double pi_, void lire(…) const, class Convertisseur final, Journal::fl_instance()'],
    ],
  },
  {
    id: 'nombres', group: 'Données', title: 'Nombres',
    rows: [
      ['Type d\'une variable, d\'une borne, d\'un champ', 'I8, I16, I32, I64 : entiers signés ; U8, U16, U32, U64 : sans signe ; SGL : flottant simple (float) ; DBL : flottant double'],
      ['« Type », dans les propriétés d\'une constante', 'fait d\'une constante entière un U8, un I64… ; d\'une constante numérique un SGL ; de même pour une constante tableau : des octets (U8) pour une trame'],
      ['Deux types différents dans un calcul', 'le résultat prend le plus grand ; un entier avec un flottant donne le flottant ; un signé avec un non signé de même taille, le signé au-dessus (U32 + I32 donne I64)'],
      ['Deux valeurs de même type', 'le résultat garde ce type, et un débordement reboucle : 200 + 100 donne 44 en U8'],
      ['Point rouge sur une entrée', 'une conversion faite d\'office par le fil : un flottant vers un entier est arrondi et borné ; un entier vers un entier plus petit ne garde que ses bits de poids faible'],
      ['« Vers entier (U8) »… « Vers flottant (SGL) », famille Numérique', 'la même conversion, voulue : sans point rouge'],
      ['Famille « Bits »', 'et, ou, décalages, rotations, champs de bits : sur tout type d\'entier, dans sa largeur ; un décalage à droite d\'un entier sans signe fait entrer des zéros'],
      ['« Affichage » en hexadécimal ou en binaire', 'montre un entier dans la largeur de son type : 0xFF pour −1 en I8, 0xFFFFFFFF en I32'],
      ['Fichiers INI et JSON, « Formater »', 'travaillent en I32 et en DBL : un entier plus étroit, un flottant simple s\'y élargissent seuls ; un entier plus large se convertit d\'abord'],
    ],
  },
  {
    id: 'enumerations', group: 'Données', title: 'Énumérations',
    intro: [
      'Une énumération est une liste de noms, chacun valant un entier, comme un enum en C++ : les états d\'une machine, les voies d\'un banc, les codes d\'un protocole. Une variable de ce type ne prend que l\'une de ces valeurs, et on la lit par son nom.',
    ],
    rows: [
      ['Page « Types », « Ajouter un type », « Énumération »', 'déclare une liste de noms, chacun valant un entier : les états d\'une machine, les voies d\'un banc, les codes d\'un protocole'],
      ['Constante d\'énumération, famille « Énumération »', 'vaut l\'un de ces noms ; son chevron, ou un double-clic, en ouvre la liste'],
      ['Énumération câblée sur le sélecteur d\'une condition', 'la condition prend un cas par valeur ; « Ajouter un cas pour chaque valeur » crée ceux qui manquent, et le cas par défaut n\'est demandé que s\'il en manque'],
      ['Clic droit sur une entrée qui attend une énumération', '« Créer une constante » pose sa constante, déjà câblée, la liste ouverte'],
      ['Afficher, « Valeur en chaîne »', 'écrivent le nom de la valeur'],
      ['Énumération câblée sur une entrée numérique', 'donne son entier (un point sur l\'entrée) ; deux valeurs se comparent et se trient par leur entier'],
      ['« Vers l\'énumération »', 'le chemin inverse, depuis un entier ou un nom : « connue ? » dit si la valeur existe, « à défaut » ce qu\'il rend sinon'],
      ['Renommer une valeur, changer son entier', 'ne défait rien : les VI désignent une valeur par un identifiant'],
      ['Dans le code C++', 'un enum class de l\'espace flt, dans fl_types.h : flt::Etat::Marche'],
    ],
  },
  {
    id: 'images', group: 'Données', title: 'Images',
    rows: [
      ['Fil bleu canard, en ruban percé', 'une image : des pixels rouge, vert, bleu et transparence (RVBA), 8 bits chacun. Elle se copie comme une valeur, sans recopier ses pixels tant qu\'aucune copie ne change'],
      ['« Lire une image », « Écrire une image »', 'PNG, BMP et JPEG, lus et écrits par le programme lui-même, sans rien à installer. Le format lu se reconnaît au contenu ; celui écrit, à l\'extension'],
      ['« Capturer l\'écran », « Capturer une zone de l\'écran », « Capturer une fenêtre »', 'sous Windows, en vrais pixels ; une fenêtre se capture même cachée derrière d\'autres'],
      ['« Montrer l\'image »', 'l\'ouvre dans la visionneuse du système, sans attendre qu\'on la ferme'],
      ['Une couleur', 'un entier 0xAARRGGBB : 0xFFFF0000 est un rouge opaque ; « Couleur (RVBA) » la compose, « Composantes d\'une couleur » la décompose'],
      ['« Image en tableau de gris », « Tableau de gris en image »', 'les pixels en tableau à deux dimensions, une ligne par ligne de l\'image : pour calculer sur eux avec les blocs de tableaux, d\'analyse ou d\'algèbre'],
      ['« Comparer deux images »', 'contrôle une image contre une référence : écart moyen, plus grand écart, pixels qui diffèrent, et l\'image des écarts'],
      ['Clic droit sur une entrée « image »', 'pose le bloc qui la lit, la crée ou la capture'],
      ['Pas de tableau d\'images', 'une image ne forme pas de tableau ; elle se range dans une file d\'attente, un cluster ou un attribut de classe'],
      ['Erreur −15', 'une image vide, un format inconnu ou un fichier abîmé, une taille impossible, une zone ou un pixel hors de l\'image, une capture hors de Windows. Le fichier lui-même (introuvable, accès refusé) : l\'erreur −3, comme les autres blocs de fichiers'],
    ],
  },
  {
    id: 'video', group: 'Données', title: 'Caméra et vidéo',
    rows: [
      ['« Ouvrir une caméra »', 'ouvre une webcam ou une caméra USB et la fait tourner : sous Windows par Media Foundation, sous Linux par V4L2, sans rien à installer. Vide : la première ; sinon un numéro, ou une partie de son nom'],
      ['Largeur, hauteur, cadence à 0', 'la caméra choisit : sa plus grande taille, à sa plus haute cadence ; sinon, le format le plus proche qu\'elle offre, que « Propriétés de la caméra » dit'],
      ['« Lire l\'image de la caméra »', 'attend une image plus récente que la dernière lue : une boucle qui lit lentement prend la plus récente, et « sautées » dit combien sont passées entre-temps'],
      ['Fil orange, trait fin', 'une caméra : une référence, comme une liaison. Ses copies désignent la même ; « Fermer la caméra » la rend au système'],
      ['« Créer une vidéo », « Ajouter une image »', 'écrit un AVI en MJPEG, que lisent Windows, VLC, FFmpeg et OpenCV ; la première image fixe la taille'],
      ['« Ouvrir une vidéo », « Lire une image de la vidéo »', 'relit un AVI en MJPEG ou non compressé, partout ; sous Windows, aussi un MP4, un MOV ou un WMV'],
      ['Fil vert olive, trait fin', 'une vidéo : ouverte pour l\'écrire ou pour la lire. « Fermer la vidéo » écrit ses index ; un programme arrêté en route laisse une vidéo lisible jusqu\'à sa dernière image'],
      ['Erreur −16', 'aucune caméra, une caméra prise ou débranchée, Windows qui en refuse l\'accès (Paramètres > Confidentialité > Caméra), une vidéo abîmée ou d\'un format que ce système ne lit pas. Le fichier lui-même : l\'erreur −3'],
    ],
  },
  {
    id: 'son', group: 'Données', title: 'Son',
    rows: [
      ['Fil rouge brique, en ruban rythmé', 'un son : ses échantillons, une ou plusieurs voies, à une fréquence d\'échantillonnage. Il se copie comme une valeur, sans recopier ses échantillons, que rien ne change en place'],
      ['« Lire un son », « Écrire un son »', 'le WAV, lu et écrit par le programme lui-même : PCM de 8 à 32 bits et flottants à la lecture ; 16 bits, 24 bits ou flottants de 32 bits à l\'écriture'],
      ['« Enregistrer un son », « Jouer un son »', 'le micro et le haut-parleur, sans rien à installer : sous Windows par WASAPI, sous Linux par ALSA. Le son est converti à ce que le périphérique accepte'],
      ['« Jouer un son », « attendre la fin » faux', 'le son joue derrière pendant que le programme avance ; « Arrêter le son » l\'arrête, un autre son le remplace'],
      ['Une sortie, une entrée', 'vide : celle du système ; sinon un numéro dans l\'ordre de « Lister les périphériques audio », ou une partie de son nom'],
      ['« Générer un son »', 'sinus, carré, triangle, dents de scie, bruit blanc ou silence : de quoi faire un bip, une alarme, un signal de test'],
      ['« Son en tableau », « Tableau en son »', 'une voie en tableau de flottants, de −1 à 1, et retour : pour la mesurer et la filtrer avec la famille Signal (« Fréquence dominante », « Spectre d\'amplitude », filtres)'],
      ['« Niveau du son »', 'la valeur efficace et la crête, en valeur et en dBFS : la pleine échelle vaut 0 dBFS'],
      ['Clic droit sur une entrée « son »', 'pose le bloc qui le lit, le génère ou l\'enregistre'],
      ['Pas de tableau de sons', 'un son ne forme pas de tableau ; il se range dans une file d\'attente, un cluster ou un attribut de classe. « Mettre bout à bout » sur un registre à décalage les amasse'],
      ['Erreur −17', 'un WAV abîmé ou compressé, un réglage hors de ses bornes, aucun micro ou aucune sortie, un périphérique pris ou débranché, Windows qui refuse le micro (Paramètres > Confidentialité > Microphone). Le fichier lui-même : l\'erreur −3'],
    ],
  },
  {
    id: 'matrices', group: 'Données', title: 'Matrices et complexes',
    rows: [
      ['Fil double, brun', 'porte une matrice : une valeur à part entière, toutes ses rangées de même longueur, qui ne forme pas de tableau'],
      ['Additionner, Soustraire, Multiplier, Diviser une matrice', 'le calcul matriciel : A + B, A × B le produit, A × v, k × A, A ÷ k ; A + k ajoute k à chaque élément'],
      ['Matrice câblée sur un autre bloc numérique', 'calcule sur chacun de ses éléments : le résultat est un tableau'],
      ['Tableau à deux dimensions sur une entrée de matrice', 'converti (un point sur l\'entrée) ; une matrice sur une entrée de tableau aussi'],
      ['« Propriétés d\'une matrice », « d\'un complexe »', 'une sortie par propriété : Lignes, Colonnes, Déterminant…, Partie réelle, Module… ; choisies dans les propriétés du nœud, une de plus en l\'étirant'],
      ['« Méthode d\'une matrice », « d\'un complexe »', 'Transposer, Inverser, Résoudre, Élément…, Conjugué, Puissance : la méthode se choisit dans les propriétés du nœud'],
    ],
  },
  {
    id: 'console', group: 'Prise en main', title: 'Console et onglets',
    rows: [
      ['Champ sous la console', 'envoie au programme en cours la ligne saisie, à la touche Entrée ; il prend le clavier quand le programme pose une question'],
      ['« Fin de saisie », ou Ctrl+D dans le champ vide', 'dit au programme qu\'il n\'y a plus rien à lire'],
      ['Flèches haut et bas, dans ce champ', 'rappellent les lignes déjà envoyées'],
      ['« Arguments du programme », au-dessus', 'la ligne de commande du projet actif, retenue dans ses options ; la roue dentée y mène'],
      ['Clic droit sur un onglet', 'le ferme, ferme les autres, ceux de droite, ceux qui n\'ont pas de modification, ou tous ; l\'enregistre ; montre son VI dans l\'arborescence'],
      ['Clic du milieu sur un onglet', 'le ferme'],
    ],
  },
  {
    id: 'deplacer', group: 'Prise en main', title: 'Se déplacer',
    rows: [
      ['Molette', 'zoom autour du pointeur'],
      ['Bouton du milieu, ou Espace + glisser', 'déplace la vue'],
      ['F', 'affiche tout le diagramme'],
      ['O', 'numérote tous les blocs dans l\'ordre où ils s\'exécutent'],
    ],
  },
  {
    id: 'clavier', group: 'Prise en main', title: 'Clavier',
    rows: [
      ['F5', 'exécuter le projet actif ; il n\'est recompilé que si quelque chose a changé'],
      ['Ctrl+B', 'compiler sans exécuter ; avec Maj, recompiler même si rien n\'a changé'],
      ['Ctrl+E', 'passer du diagramme d\'un VI à sa face-avant, et retour'],
      ['Ctrl+R', 'exécuter le VI affiché seul, depuis sa face-avant'],
      ['Ctrl+S', 'enregistrer le VI'],
      ['Ctrl+Z, Ctrl+Y', 'annuler, rétablir'],
      ['Ctrl+C, Ctrl+X, Ctrl+V, Ctrl+D', 'copier, couper, coller, dupliquer'],
      ['Ctrl+A, Suppr, flèches', 'tout sélectionner, supprimer, décaler la sélection'],
      ['Ctrl+Maj+F', 'chercher et remplacer dans les fichiers C/C++ du projet'],
      ['Ctrl+F, Ctrl+H, F3, Ctrl+G, F12, Alt+O', 'dans un fichier C/C++ : chercher, remplacer, la place suivante, aller à une ligne, à une définition, à l\'en-tête ou à la source. Les autres touches sont au sujet « Éditeur de code »'],
      ['F1', 'ouvrir l\'aide'],
      ['Alt+Entrée', 'ouvrir les options du projet affiché'],
      ['Ctrl+,', 'ouvrir les paramètres'],
    ],
  },
  {
    id: 'interface', group: 'Prise en main', title: 'Fenêtre, thème et paramètres',
    intro: [
      'La fenêtre de l\'éditeur se lit de haut en bas : la barre de menus, où chaque commande a sa place et rappelle son raccourci ; la barre d\'outils, pour les commandes de tous les instants ; la feuille, entre ses trois panneaux ; la barre d\'état.',
      'L\'écran montre des noms et des valeurs. Ce qui les explique tient derrière un « ? » : celui d\'un réglage paraît quand on s\'approche de son nom, et le survol suffit souvent. Un clic l\'ouvre dans une bulle, un autre la referme.',
      'Vos préférences — le thème, la police, la grille — vous suivent d\'un workspace à l\'autre. Le compilateur, le débogage et le dessin des blocs booléens restent avec le workspace. Le thème ne change que l\'éditeur : la fenêtre d\'un programme à IHM reste claire.',
    ],
    rows: [
      ['Barre de menus', 'Fichier (le workspace, enregistrer, les onglets), Édition, Affichage, Projet (le projet actif), Exécution, Outils, Aide. Les flèches de côté passent d\'un menu au suivant, Échap referme ; ce qui ne peut pas se faire à cet instant est grisé'],
      ['Barre d\'outils', 'enregistrer, annuler, rétablir ; le projet actif, « Exécuter », compiler, arrêter ; le compilateur et le débogage ; à droite, les instruments, les paramètres, l\'aide. Le nom d\'un pictogramme se lit au survol'],
      ['Barre d\'état', 'le workspace (un clic ouvre son dossier) ; le projet actif et son état — exécutable, compilable, ou ses erreurs : un clic les montre ; le dernier message ; le compilateur (un clic en change) ; les trois panneaux ; le thème'],
      ['Ctrl+, ; la roue dentée ; « Outils › Paramètres… »', 'ouvre les paramètres : Apparence, Éditeur, Compilation, À propos. Un réglage s\'applique dès qu\'on le change, et dit où il est retenu : pour vous, pour ce workspace, ou sur ce poste'],
      ['Thème', 'clair, sombre, ou comme le système : l\'éditeur suit alors le réglage de Windows quand il change. Le bouton de la barre d\'état passe de l\'un à l\'autre'],
      ['Police de l\'interface', 'la police technique des plans, ou celle des fenêtres de Windows ; les blocs du diagramme suivent'],
      ['Grille de la feuille', 'ses points se cachent ; les blocs s\'alignent sur elle même cachée'],
      ['Panneaux', 'le workspace et la boîte à outils à gauche, les propriétés à droite, la console en bas. Le chevron de leur tête les replie ; une colonne repliée laisse à son bord une bande étroite, où le nom de ses panneaux la rouvre d\'un clic. Aussi au menu « Affichage » et dans la barre d\'état ; « La feuille seule » les replie tous. La console revient d\'elle-même quand une compilation part'],
      ['Largeur d\'une colonne', 'se tire par son bord ; un double-clic lui rend celle du départ. À gauche, un clic sur le titre « Workspace », ou sur celui de la boîte à outils, le replie et laisse la place à l\'autre'],
      ['Boîte à outils', 'sous le workspace, elle suit la page affichée : les blocs d\'un diagramme ; les variables et les éléments d\'une face-avant ou d\'une vue web, sous les mêmes familles ; les bibliothèques et les outils d\'un fichier C/C++. Le champ du haut y cherche ; un clic pose, un glissement pose où l\'on veut'],
      ['Propriétés', 'une ligne par réglage : son nom à gauche, sa valeur à droite. Les sections se replient d\'un clic sur leur titre, et le restent d\'un élément à l\'autre'],
      ['Barre d\'une page', 'à gauche, ce que la page montre ; puis ce qu\'on y fait, en groupes séparés d\'un trait ; à droite, l\'échelle, le dossier et l\'aide'],
      ['Graphes', 'en thème sombre, leur tracé est sombre et leurs courbes gardent leur teinte ; l\'image qu\'on enregistre reste sur fond blanc, pour un document'],
      ['Fenêtre étroite', 'le compilateur et le débogage quittent la barre d\'outils : ils restent dans le menu « Exécution » et dans la barre d\'état'],
      ['F1', 'ouvre l\'aide'],
    ],
  },
  {
    id: 'types', group: 'Projet', title: 'La page « Types »',
    intro: [
      'La page « Types » d\'un projet déclare ses clusters, ses énumérations, ses classes et ses interfaces ; elle s\'ouvre depuis l\'arborescence. Chaque modification est enregistrée aussitôt dans `types.json`, à la racine du projet : elle ne passe ni par « Enregistrer » ni par « Annuler ».',
      'Renommer un type enregistre d\'abord les VI ouverts du projet, puis reporte le nouveau nom partout où il sert. Un champ, un attribut ou une valeur d\'énumération se renomme sans rien défaire : les VI les désignent par un identifiant, pas par leur nom.',
      'Dans le code C++, chaque cluster est une struct de l\'espace de noms flt, chaque énumération un enum class, chaque classe une class dont les membres sont des fonctions membres : l\'onglet « Code C++ » montre `fl_types.h` et `fl_types.cpp` tels qu\'ils seront générés. Un nœud de code C++ lit et écrit les membres d\'un cluster par leur nom, et les valeurs d\'une énumération : `flt::Etat::Marche`.',
    ],
    rows: [
      ['« Ajouter un type »', 'un cluster, une énumération, une classe ou une interface ; son nom se saisit aussitôt'],
      ['Nom d\'un type', 'commence par une majuscule : lettres, chiffres, espaces et « _ - \' . » ; il donne son nom C++ au type'],
      ['Une carte par type', 'une ligne par champ, valeur ou attribut : nom, type, forme, valeur initiale, description ; ↑ ↓ déplacent, × retire'],
      ['Un champ, une valeur, un attribut retirés', 'ce qui les nommait le dit, dans l\'onglet « Erreurs ». Ce que vous ajoutez ensuite n\'en prend pas la place ; ajouté sous le même nom, tant que l\'éditeur est ouvert, il la retrouve, et l\'erreur s\'en va'],
      ['Au pied d\'une carte', 'les VI, les champs et les globales qui emploient le type ; un clic ouvre le VI'],
      ['× d\'une carte', 'retire le type s\'il ne sert plus ; une classe emmène le dossier de ses membres dans la corbeille du workspace'],
      ['Survol d\'un en-tête, d\'une case', 'dit ce que règle la colonne ; le bouton « ? » de la page ouvre ce sujet'],
    ],
  },
  {
    id: 'globales', group: 'Projet', title: 'Variables globales',
    intro: [
      'Les variables globales et les constantes du projet se déclarent sur leur page, et nulle part ailleurs ; tous les VI du projet les lisent et y écrivent. Dans un VI, posez une variable et choisissez-la dans sa liste, ou prenez-la dans la palette sous « Variables existantes ».',
      'Une variable globale est commune à tous les VI : ce qu\'un VI y écrit, les autres le lisent ; elle part de sa valeur initiale au lancement du programme. Une constante est une valeur du projet qui porte un nom, un seuil, une tolérance, un nombre d\'essais : les VI la lisent, aucun ne peut la changer.',
      'Chaque modification est enregistrée aussitôt dans `globals.json`, à la racine du projet : elle ne passe ni par « Enregistrer » ni par « Annuler ». Dans le code C++, elles sont dans l\'espace de noms flg : l\'onglet « Code C++ » montre `fl_globals.h` et `fl_globals.cpp`.',
      'Une variable globale se pose aussi sur une IHM, la face-avant d\'un VI comme la vue web : la fenêtre la règle ou la montre, et tous les VI du projet lisent ce réglage ou écrivent cette valeur. Un sous-VI montre ainsi une mesure, ou lit une consigne, sans que rien passe par le VI principal.',
    ],
    rows: [
      ['« Utilisation », sur la page', 'les VI qui lisent et écrivent la variable ; les faces-avant où elle est posée, et la vue web quand elle la lie ; les VI dont un nœud « Propriétés » la vise, pour régler les éléments qui la montrent : un clic y mène'],
      ['Sur une face-avant', 'clic droit sur la feuille, « Poser une variable globale » — en commande : la fenêtre la règle ; en indicateur : elle montre ce que les VI y écrivent. Sur la face-avant du VI principal comme sur celle d\'un VI exécuté seul ; son rôle se change dans sa fiche'],
      ['Sur une vue web', 'la palette de l\'onglet « Vue web » a sa section « Variables globales » : une globale s\'y pose et se lie comme une variable du VI principal, et la fiche de l\'élément lui donne son rôle'],
      ['Une constante sur une IHM', 'toujours un indicateur : rien ne la change'],
      ['Un bouton sur une globale', 'il commute, il ne s\'arme pas : un bouton armé revient à faux dès qu\'un VI l\'a lu, et plusieurs VI lisent une globale. Pour une impulsion, le diagramme la remet à faux'],
      ['Une globale réglée par la fenêtre et écrite par le diagramme', 'l\'onglet « Erreurs » le signale : l\'écriture du diagramme remplace le réglage. Posez-la en indicateur si seul le diagramme l\'écrit'],
      ['Supprimer une globale posée sur une IHM', 'refusé tant qu\'une face-avant ou la vue web la montre : retirez d\'abord son élément'],
      ['Les types', 'ceux qui vont sur une IHM : nombres, booléens, textes, tableaux, clusters, énumérations… Une file d\'attente, une référence ne s\'y posent pas'],
      ['Sans IHM', 'un programme console, une DLL, une bibliothèque, `--sans-ihm` : la globale reste une variable ordinaire de l\'espace flg'],
      ['Dans un nœud de code, dans un fichier de `code/`', 'une globale posée sur une IHM se lit (`double c = flg::consigne;`) et s\'affecte (`flg::tours = 12;`) comme avant. Pour le reste — `+=`, `++`, une méthode, `auto` —, prenez-en d\'abord la valeur : `flg::consigne.get()`'],
      ['Exemple', '« DemoGlobalesIHM » : un banc de mesure dont le VI principal n\'a pas une variable ; sa fenêtre règle la consigne et montre ce que deux sous-VI mesurent'],
    ],
  },
  {
    id: 'macros', group: 'Projet', title: 'Macros',
    intro: [
      'Chaque macro du projet est un `#define` que tous ses VI voient ; celles d\'un VI, sur sa propre page, sont écrites en tête de son fichier, que lui seul voit, à la suite de celles du projet, et s\'enregistrent avec lui (Ctrl+S). Un nom de macro s\'écrit en capitales : A à Z, chiffres et _.',
      'Une macro sert d\'abord à la compilation conditionnelle : une désactivation « selon une condition » retient son cadre Actif quand sa condition est vraie, `defined(SIMULATION)`, `NB_VOIES > 4`. Sur la page, `#ifdef`, `#ifndef`, `#if`, `#elif`, `#else` et `#endif` entourent les macros qu\'ils choisissent ; la colonne « Compilée » dit lesquelles comptent, sans puis avec « Débogage », qui définit FL_DEBUG. Décochez une macro pour la désactiver sans la retirer.',
      'Une macro-fonction a ses paramètres, puis son corps : `#x` fait une chaîne du paramètre x, `a##b` colle deux morceaux en un nom ; « ... » en dernier paramètre la rend variadique, `__VA_ARGS__` désigne ses arguments en plus, et `__VA_OPT__(,)` n\'écrit la virgule que s\'il y en a (C++20, la norme se choisit dans les propriétés de la page). Une instruction s\'écrit `do { … } while (0)`. Elle s\'emploie dans un nœud de code C++, ou s\'appelle par le bloc « Appeler une macro » ; une macro qui vaut un nombre, une chaîne ou un booléen se lit par le bloc « Valeur d\'une macro ».',
      'Chaque modification de la page du projet est enregistrée aussitôt dans `macros.json`, et le code les écrit dans `fl_macros.h`, que chaque VI inclut.',
    ],
    rows: [
    ],
  },
  {
    id: 'faceavant', group: 'Projet', title: 'Face-avant',
    intro: [
      'Chaque VI a deux faces : son diagramme, et sa face-avant. Sur la face-avant, chaque entrée du VI a sa commande, chaque sortie son indicateur, posés d\'office : les commandes à gauche, les indicateurs à droite. Une commande a un trait épais et un fond teinté, un indicateur un trait fin : comme, sur le diagramme, la lecture et l\'écriture d\'une variable.',
      '« Exécuter ce VI » le compile s\'il le faut et le lance seul, sous-VI compris, avec les valeurs de ses commandes : c\'est le banc d\'essai du VI. Pendant qu\'il tourne, chaque lecture d\'une commande prend sa valeur du moment (dans une boucle, elle suit ce que vous réglez), et chaque écriture d\'une sortie se voit sur son indicateur. Le programme reste un exécutable ordinaire, `build/bin/face_<VI>` ; l\'éditeur lui parle par un port de cette machine.',
      'Une référence (une liaison, une caméra, un appareil BLE, un objet) n\'a pas d\'élément : le VI la reçoit non créée. Un VI générique, un membre de classe ne s\'exécutent pas seuls. Le programme du projet (F5) n\'en est pas changé : il reste en console.',
    ],
    rows: [
      ['« Diagramme | Face-avant », sur la ligne des onglets ; Ctrl+E', 'passe d\'une face du VI à l\'autre'],
      ['Le pupitre, au bout de la ligne d\'un VI dans l\'arborescence', 'ouvre le VI sur sa face-avant'],
      ['« Exécuter ce VI », Ctrl+R', 'lance le VI seul, avec les valeurs de ses commandes ; « Arrêter » l\'interrompt'],
      ['« En continu »', 'relance le VI dès qu\'il a fini : ses sorties suivent ses commandes'],
      ['Un indicateur estompé', 'sa valeur date d\'une exécution précédente : celle-ci ne l\'a pas encore écrite'],
      ['« Valeurs initiales »', 'prendre les valeurs réglées comme valeurs initiales des entrées, ou revenir aux valeurs initiales'],
      ['« Modifier »', 'les éléments se choisissent — d\'un clic, de Maj+clic pour en ajouter un, d\'un cadre tracé sur le fond, de Ctrl+A pour tous —, se déplacent à la souris ou aux flèches, se redimensionnent par leur bord droit ; Suppr les retire ; leur fiche les règle'],
      ['« Aligner », en mode « Modifier »', 'range les éléments choisis. Sur un bord de ce qui les entoure : à gauche, à droite, en haut, en bas ; sur son axe : « Centrer en X » les met l\'un sous l\'autre, « Centrer en Y » côte à côte. « Répartir en largeur », « … en hauteur », avec trois éléments ou plus : les deux du bout restent où ils sont, les autres se rangent entre eux, le même vide entre deux voisins. « Même largeur », « Même hauteur » : la largeur du plus large, la hauteur du plus haut — la hauteur, pour ceux-là seuls dont elle se règle (un graphe, un cadran, un cadre). Dans la barre, au clic droit sur un élément, dans la fiche de plusieurs éléments et au menu « Édition »'],
      ['Un seul élément choisi', 'quand la face-avant est l\'IHM du programme, « Centrer en X dans la fenêtre » et « Centrer en Y dans la fenêtre » le placent au milieu de la zone que la fenêtre montre ; posé dans un panneau ou dans des onglets, il se centre dans leur intérieur'],
      ['Ranger fixe les places', 'tant qu\'on n\'a rien déplacé, la feuille range les éléments d\'office, en deux colonnes. Aligner, répartir ou donner une taille écrit la place de tous : aucun de ceux qu\'on n\'a pas choisis ne bouge. « Tout remettre en place », au clic droit sur la feuille, les rend à leurs colonnes'],
      ['Déplacer ce qu\'on a rangé', 'des éléments rangés le restent quand on les déplace ensemble. À la souris, celui qu\'on tire vient sur la grille, et les autres le suivent du même pas ; aux flèches, c\'est le coin de ce qui est choisi qui vient sur la grille'],
      ['Clic droit sur un élément', 'sa forme (un bouton, un bouton lumineux, un interrupteur, à bascule ou à levier, une case ; un champ, une glissière, un bouton rotatif ; un afficheur, un grand afficheur, une barre, un cadran, un réservoir, un thermomètre ; un tableur, un arbre), le montrer sur le diagramme, le retirer'],
      ['Clic droit sur la feuille', 'ajouter un texte, un cadre, un panneau, des onglets, une barre de menus ; poser une variable locale en indicateur ou en commande ; remettre un élément retiré'],
      ['Un panneau, des onglets', 'deux décors qui contiennent d\'autres éléments ; « Ajouter un panneau », « Ajouter des onglets », au clic droit sur la feuille. Un panneau est un rectangle, avec son cadre et, s\'il a un titre, sa barre de titre. Des onglets montrent un contenu à la fois : leur barre — en haut, en bas, à gauche, à droite, ou cachée — en change d\'un clic, sur la feuille comme dans la fenêtre du programme. Ce qu\'ils contiennent se déplace, se grise et se cache avec eux ; ce qui dépasse de leur intérieur est coupé, et rien n\'y défile. Un élément caché par ses onglets garde sa valeur et continue de la recevoir. Ils se dessinent derrière ce qui est posé sur la feuille, comme un cadre'],
      ['Poser dans un panneau, dans des onglets', 'en mode « Modifier », lâcher un élément dessus l\'y fait entrer — sur l\'onglet que la feuille montre —, le lâcher sur la feuille l\'en sort ; « Dans », dans sa fiche, et « Sortir de », au clic droit, font de même. Sa place se compte du coin de l\'intérieur de ce qui le contient. Un clic dans un panneau le choisit, et un cadre qu\'on y trace ne prend que ses éléments ; il se déplace par son bord, sa barre de titre ou sa barre d\'onglets. Un panneau peut en contenir un autre, des onglets aussi : huit au plus l\'un dans l\'autre'],
      ['Supprimer un panneau, des onglets', 'retire ce qu\'ils contiennent, et le dit : un décor est supprimé, une variable locale ou globale quitte la face-avant, une entrée ou une sortie en est retirée — « Remettre », au clic droit sur la feuille, la rend. Ctrl+Z rend le tout'],
      ['Les onglets, dans leur fiche', '« Onglet » choisit celui que la feuille montre, comme un clic sur sa barre ; son titre ; son nom, que dit sa variable ; « Ajouter », « Vers le début », « Vers la fin », « Supprimer » — avec ce qui est posé sur lui, et Ctrl+Z le rend. Le premier de la liste est celui qu\'on voit au départ. « Barre » : où sont les onglets. « Onglet », dans la fiche d\'un élément, ou « Mettre sur l\'onglet », au clic droit, le change d\'onglet'],
      ['La variable de l\'onglet montré', '« Variable », dans la fiche d\'onglets : une variable que la face-avant montre — un nombre, le rang de l\'onglet à partir de 0, ou un texte, son nom. Une commande : la face-avant la règle à chaque changement d\'onglet, et le diagramme change d\'onglet en l\'écrivant. Un indicateur : seul le diagramme choisit l\'onglet, et la barre ne se clique pas tant qu\'il tourne. Une valeur qui ne désigne aucun onglet les laisse où ils sont'],
      ['Une barre de menus', 'un décor de plus : « Ajouter une barre de menus », au clic droit sur la feuille. Un clic sur un titre déroule son menu, et l\'article choisi dit son nom à la variable de la barre. Un menu sans article en est un lui-même : on le clique. Un article grisé se voit et ne se choisit pas. En mode « Modifier », la barre choisie seule, la feuille déroule le menu qu\'on règle, et un clic sur un titre ou sur un article le règle : son titre, son nom, « Grisé » ; « Menu », « Article », « Séparateur » en ajoutent, et de quoi les déplacer et les supprimer est à côté. Deux cents lignes au plus par barre'],
      ['« Bord », d\'une barre de menus', 'en haut, en bas, à gauche ou à droite. Elle se colle à un bord de ce qui la tient, le suit, et déroule ses menus vers l\'intérieur : un panneau, des onglets, ou la fenêtre du programme, quand cette face-avant en est l\'IHM. Sinon la feuille n\'a pas de bord : la barre reste où on la pose. Déplacée à la main, elle n\'est plus collée ; « La recoller à son bord » l\'y remet. Plusieurs barres se partagent les bords dans l\'ordre où elles sont arrivées'],
      ['La variable de l\'article choisi', '« Variable », dans la fiche d\'une barre de menus : celle qui reçoit le nom de l\'article choisi, un texte en commande — une entrée du VI, une variable locale, une variable globale du projet. Celle qui n\'est pas sur la face-avant y vient sans se montrer ; « Remettre », au clic droit sur la feuille, la montre. Le diagramme y lit le nom, puis la vide pour attendre le choix suivant ; ou une structure d\'événements reçoit chaque choix, même deux fois de suite le même ; ou un VI de rappel, plus bas dans la même fiche, est appelé à chacun. « Créer sa variable » en fait une, locale, et pose sa lecture sur le diagramme. Des onglets qui disent la même variable montrent l\'onglet qui a le nom de l\'article'],
      ['« Poser une variable globale en indicateur », « … en commande »', 'au même clic droit : une variable globale du projet a son élément sur cette face-avant. En commande, la fenêtre la règle et tous les VI lisent ce réglage ; en indicateur, elle montre ce qu\'ils y écrivent ; une constante est toujours un indicateur. Un bouton y commute, il ne s\'arme pas. Voir « Variables globales »'],
      ['Fiche d\'un bouton, « Action mécanique »', 'comme dans LabVIEW : commutation (la valeur bascule et reste) ou armement (elle revient à faux quand le diagramme l\'a lue) ; à l\'appui, au relâchement, ou jusqu\'au relâchement'],
      ['Fiche d\'un nombre', 'minimum, maximum, pas, unité, décimales ; « Prise en compte » : pendant la saisie, ou à la validation'],
      ['Un cadran, un bouton rotatif, une barre, un réservoir, un thermomètre', 'les formes à échelle d\'un nombre. Leur fiche règle les bornes de l\'échelle (« Minimum », « Maximum » : 0 et 100 d\'office), ses « Graduations » et leur nombre (« Divisions » ; vide : au mieux, les deux bouts toujours écrits), la « Valeur en chiffres », et un « Repère » : un trait en travers de l\'échelle, pour un seuil ou une consigne. Une barre n\'est graduée que si on le demande'],
      ['« Zones de couleur »', 'dans la même fiche : chaque zone commence à sa valeur et va jusqu\'à la suivante, la dernière jusqu\'en haut de l\'échelle ; sous la première, l\'élément garde sa couleur. Un cadran, un bouton rotatif en colorent leur arc ; une barre, un réservoir, un thermomètre prennent la couleur de la zone où est la valeur. « Zone » en ajoute une, « × » la retire'],
      ['« Sens »', 'une barre, une glissière : couchées, ou debout. Un réservoir, un thermomètre sont toujours debout'],
      ['Tourner un bouton rotatif', 'à la souris, en le prenant par son cadran, ou au clavier : les flèches d\'un pas, Page précédente et Page suivante de dix, Début et Fin aux bornes. Sa valeur est prise à chaque pas, ou au relâchement (« Prise en compte »)'],
      ['« Couleur »', 'd\'un voyant, d\'un bouton lumineux, d\'une barre, d\'un cadran, d\'un grand afficheur : verte, rouge, orange ou bleue — chaque thème a les siennes —, ou « Autre… », qui s\'écrit `#c00000`. Sans elle, l\'élément a la couleur du type de sa variable ; un voyant, un bouton lumineux sont verts. Un voyant est rond ou carré (« Contour »)'],
      ['Un grand afficheur', 'la valeur en grands chiffres, son unité à côté ; « Taille des lettres », en pixels'],
      ['Un tableur', 'la forme en lignes et en colonnes d\'une valeur qui en réunit plusieurs. Un tableau de clusters : une ligne par élément, une colonne par champ ; un tableau de nombres ou de textes : une seule colonne ; un tableau à deux dimensions, une matrice : une case par valeur ; un dictionnaire : ses clés, puis leur valeur, ou les champs de leur cluster. Une commande règle ses cases, un indicateur les montre ; dans les deux, on en choisit pour les copier. Un tableau de clusters commence vide : on le remplit à la main, ou le diagramme écrit ses premières lignes dans une variable locale'],
      ['Régler une case d\'un tableur', 'double-clic, Entrée ou F2, ou se mettre à taper : ce qu\'on tape remplace alors la case. Entrée valide et descend, Tab valide et va à droite, Échap rend ce qu\'il y avait, Alt+Entrée passe à la ligne dans un texte. Une case à cocher se coche d\'un clic ou de la barre d\'espace, une énumération se choisit dans sa liste. Ce qui ne convient pas est refusé, et la case dit ce qu\'elle attend. Suppr vide les cases choisies. Un cluster dans une case se lit, et ne s\'y règle pas'],
      ['Les lignes d\'un tableur', '« + Ligne » en ajoute une au bout, comme Tab dans la dernière case ; Inser, au-dessus de celle où l\'on est. « × », au bout d\'une ligne, la retire, comme Ctrl+Suppr ; Alt+↑ et Alt+↓ la déplacent. Dans un dictionnaire, « + Clé » en ajoute une, dont on tape aussitôt le nom. Un tableau à deux dimensions a aussi des colonnes à ajouter (« + ») et à retirer (« × »). « Ajouter des lignes », dans la fiche, à « Non » : seules ses cases se règlent'],
      ['Choisir, copier, coller dans un tableur', 'plusieurs cases en tirant, de Maj+clic, ou de Maj et des flèches ; une ligne entière par son rang, une colonne par son titre ; Ctrl+A, tout. Ctrl+C, Ctrl+X et Ctrl+V échangent des cases avec un tableur du bureau. Ce qu\'on colle ajoute les lignes qu\'il lui faut ; ce qu\'une case n\'a pas pu prendre est compté au pied du tableur'],
      ['« Colonnes », dans la fiche d\'un tableur', 'celle que nomme la liste se règle dessous : « Titre », « Largeur », « Décimales » pour des nombres à virgule, « Cachée », et sa place, « Vers le début », « Vers la fin ». En mode « Modifier », un clic sur un titre du tableur choisi désigne sa colonne. Sans largeur, une colonne a celle de son type, et sa part de la place qui reste. Dans la fenêtre, on élargit une colonne en tirant le bord de son titre ; un double-clic lui rend sa largeur'],
      ['« Titres des colonnes », « Rang des lignes », « Lignes rayées », « Suivre la fin »', 'le reste de la fiche d\'un tableur : la ligne des titres, qui reste en vue ; le rang de chaque ligne, à partir de 0 ; une ligne sur deux teintée ; pour un indicateur, la dernière ligne gardée en vue quand le diagramme en ajoute, tant qu\'on ne remonte pas'],
      ['Un arbre', 'la forme d\'un texte qu\'on choisit parmi des branches rangées les unes dans les autres. Un clic en choisit une, et le diagramme reçoit son nom ; le chevron, ou un double-clic, l\'ouvre et la referme. Au clavier : ↑ et ↓ choisissent ; → ouvre, ← referme, puis remonte à la branche qui contient ; Début, Fin ; `*` ouvre toutes les voisines ; des lettres vont au titre qui commence par elles. Un indicateur montre la branche que le diagramme nomme, et s\'ouvre jusqu\'à elle'],
      ['« Branches », dans la fiche d\'un arbre', '« Dessinées ici » : « Branche » et « Sous-branche » en ajoutent, « Monter », « Descendre », « Ranger dedans », « Sortir », « Supprimer » ; chacune a son titre, son nom — ce que reçoit le diagramme, et qui ne sert qu\'une fois dans l\'arbre —, « Grisée », « Ouverte au départ ». Un clic sur une branche de l\'arbre choisi la désigne. « Tout ouvert » les montre toutes dès le départ'],
      ['Savoir quelle case, quelle branche', 'la valeur d\'un tableur est le tableau entier. « À une case changée » et « À une case choisie », dans sa fiche, appellent un VI avec la ligne et la colonne ; dans celle d\'un arbre, « À une branche ouverte » et « À une branche refermée », avec le nom de la branche. Une structure d\'événements attend les mêmes gestes'],
      ['« Origine », dans la fiche d\'un arbre', 'd\'où viennent ses branches : un tableau de textes peut donner les branches en marche : un chemin par branche, « Moteur/Vitesse » pour « Vitesse » dans « Moteur ». Le diagramme reçoit ce texte tel quel quand on la choisit. L\'arbre suit le tableau ; ce qu\'on avait ouvert le reste. « Séparateur » remplace la barre oblique'],
      ['« État » : « Grisé », « Invisible »', 'dans la fiche de tout élément, lié à une variable ou de décor. Grisé, il est pâli et ne se règle plus — ni la souris ni le clavier ne l\'atteignent —, et sa valeur reste tenue à jour. Invisible, la fenêtre du programme ne le montre pas, et sa place reste vide ; en mode « Modifier », la feuille le montre très pâle, dans un pointillé, pour qu\'on le reprenne. Un nœud « Propriétés » les écrit pendant que le programme tourne'],
      ['« Apparence »', 'sous « État » : la police des lettres, leur taille, « Gras », « Italique », leur couleur ; la couleur du fond ; la couleur de la bordure, son épaisseur, son arrondi. Chaque forme a ceux de ces réglages qui lui conviennent : un cadran n\'a pas de fond, un interrupteur n\'a pas d\'épaisseur de bordure. Ils portent sur le corps de l\'élément — la case d\'un champ, la face d\'un bouton. Son libellé prend la police, et a sa couleur à lui, « Couleur du libellé » : de quoi le lire sur un cadre dont on a réglé le fond'],
      ['« Police »', '« Sans empattements », « À empattements », « À chasse fixe », ou « Autre… » : le nom d\'une police du PC — `Segoe UI`, `Consolas` —, ou plusieurs, séparés par des virgules : la première que le PC a. Le programme n\'emporte pas de fichier de police : là où elle manque, l\'élément garde celle de la fenêtre, et la fiche le dit pour ce PC'],
      ['Une couleur des lettres, du fond, de la bordure', 'une de celles qui ont un nom, ou « Autre… », qui s\'écrit `#c00000` ou se choisit dans la palette à côté. Sur un fond qu\'on a réglé, sans couleur de lettres, les lettres prennent d\'elles-mêmes l\'encre qui s\'y lit, dans les deux thèmes : sombre sur un fond clair, claire sur un fond sombre'],
      ['Un texte, un cadre, un panneau, des onglets, une barre de menus', 'un texte règle sa taille, sa graisse, son alignement, sa couleur ; puis, comme les autres décors, son état et le reste de son apparence : police, italique, fond, bordure'],
      ['Plusieurs éléments choisis', 'leur fiche règle ensemble l\'état et l\'apparence qu\'ils ont tous. Un réglage qui n\'a pas la même valeur partout dit « (différents) », et ne change rien tant qu\'on n\'en choisit pas une. Un geste, une seule annulation'],
      ['Un graphe', 'un indicateur peut en être un : voir « Graphes »'],
      ['« ID », en tête de la fiche d\'un élément', 'ce qui le désigne sur le diagramme : un nœud « Propriétés » le vise par lui. Celui d\'une commande ou d\'un indicateur est le nom de sa variable : le changer la renomme. Un texte, un cadre, un panneau, des onglets, une barre de menus en reçoivent un d\'office, « Texte1 », « Menu1 » : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ »'],
      ['Nœud « Propriétés », sur le diagramme', 'lit et écrit les réglages d\'un élément pendant que le VI tourne : son libellé, ses bornes, sa couleur, sa place ; voir « Propriétés d\'un élément de l\'IHM »'],
      ['Petit dossier à droite d\'une commande de texte', 'elle nourrit une entrée qui attend un chemin : il le fait choisir sur le disque ; dans l\'éditeur seulement — la fenêtre d\'un programme à IHM n\'a que le champ'],
    ],
  },
  {
    id: 'graphes', group: 'Projet', title: 'Graphes',
    intro: [
      'Sur la face-avant, un indicateur peut être un graphe : c\'est une forme de l\'indicateur, comme l\'afficheur ou la barre, et ce que le graphe trace dépend du type de sa variable. Il y en a trois, comme dans LabVIEW. Le graphe déroulant trace un nombre au fil du temps : chaque écriture de sa variable lui ajoute un point, et le programme les garde toutes — aucune ne se perd entre deux rafraîchissements de la page. Le graphe trace un tableau d\'un coup : une courbe ; un tableau à deux dimensions ou une matrice, une courbe par ligne. Le graphe XY trace des points : un tableau de complexes (la partie réelle en X, l\'imaginaire en Y), ou des abscisses et des ordonnées.',
      'Un signal est un cluster du projet qui réunit des valeurs et leur pas : un tableau de nombres (Y), l\'abscisse du premier (`t0`) et l\'écart entre deux valeurs (`dt`). Son graphe a ses abscisses en vraies unités — des secondes, des hertz — sans rien régler. « Ajouter un type ▾ › Signal », sur la page des types, l\'ajoute au projet ; « Assembler » le construit sur le diagramme. Tout cluster qui a un seul tableau de nombres et un nombre nommé `dt` (ou `dx`, `pas`) se trace ainsi ; son origine, s\'il en a une, se nomme `t0` (ou `x0`, `origine`).',
      'Un graphe se lit sous le pointeur, s\'agrandit à la souris, et ses courbes se cachent par la légende. Ses valeurs se copient vers un tableur ; son image s\'enregistre.',
    ],
    rows: [
      ['Clic droit sur une sortie d\'un bloc, « Tracer sur un graphe… »', 'crée une variable locale, et son graphe sur la face-avant ; le graphe proposé est celui qui convient au type'],
      ['Menu des blocs, « Variables › Graphes »', 'pose l\'écriture d\'un graphe : on y relie ce qu\'il trace'],
      ['Clic droit sur la feuille de la face-avant, « Ajouter un graphe… »', 'ajoute le graphe, et pose son écriture sur le diagramme, sous le reste'],
      ['Fiche d\'un indicateur, « Forme »', 'tout indicateur dont le type se trace peut devenir un graphe, et le redevenir'],
      ['Graphe déroulant', 'un nombre ; « Historique » : le nombre de points gardés (1 024 d\'office) ; « Axe X » : le numéro du point, ou le temps écoulé ; il continue d\'une exécution à la suivante, ou s\'efface'],
      ['Graphe', 'un tableau de nombres (« Origine de X » et « Pas de X » règlent ses abscisses), un tableau à deux dimensions, une matrice, un signal, un tableau de signaux, un tableau de complexes (sa partie réelle et sa partie imaginaire)'],
      ['Graphe XY', 'un tableau de complexes ; un cluster de deux tableaux de nombres (X puis Y), ou un tableau de tels clusters ; un tableau de clusters de deux nombres ; un tableau à deux dimensions, dont la première ligne donne les abscisses'],
      ['« Tracer aussi », dans la fiche', 'd\'autres indicateurs de la face-avant sur le même graphe : une consigne et une mesure, deux signaux'],
      ['Axes', 'leurs noms ; minimum et maximum, vides pour une échelle automatique ; « Repère orthonormé », pour un graphe XY'],
      ['Tracé', 'une ligne, des points, ou les deux ; au-delà de huit courbes, les suivantes sont grises'],
      ['Le pointeur sur le graphe', 'un trait suit l\'abscisse, une étiquette donne la valeur de chaque courbe'],
      ['Faire glisser sur le graphe', 'agrandit le rectangle tiré ; un trait horizontal n\'agrandit que l\'axe X, un trait vertical que l\'axe Y'],
      ['Double-clic, « Échelle auto »', 'revient à l\'échelle automatique'],
      ['Un nom dans la légende', 'cache sa courbe, ou la remontre'],
      ['Clic droit sur le graphe', 'échelle automatique, effacer un graphe déroulant, copier les valeurs (des colonnes, pour un tableur), enregistrer l\'image'],
      ['Console', 'exécuté depuis sa face-avant, un VI n\'y écrit pas les sorties qu\'un graphe montre'],
    ],
  },
  {
    id: 'ihm', group: 'Projet', title: 'IHM du programme',
    intro: [
      'La face-avant du VI principal peut être l\'IHM du programme compilé : au lieu d\'une console, il ouvre une fenêtre à lui, qui montre cette face-avant. Ses commandes s\'y règlent, ses indicateurs et ses graphes y suivent le diagramme, comme dans l\'éditeur. La fenêtre est celle de Microsoft Edge ou de Google Chrome, sans onglets ni barre d\'adresse ; le programme reste un seul exécutable, qui contient sa page et la sert lui-même, sur ce PC seulement.',
      'La fenêtre ne montre pas toute la face-avant, mais la zone que vous lui donnez : un cadre posé sur la feuille. Ce qui est dans le cadre se voit dans la fenêtre ; ce qui est dehors reste pour le labo, quand le VI s\'exécute depuis sa face-avant dans l\'éditeur.',
      'Le diagramme part quand la fenêtre s\'est ouverte, et fermer la fenêtre arrête le programme. Un programme qui tourne tant qu\'on ne l\'arrête pas se fait d\'une boucle : elle relit ses commandes à chaque tour, jusqu\'à ce qu\'un bouton « Arrêter » soit vrai.',
    ],
    rows: [
      ['Face-avant du VI principal, « IHM du programme »', 'la case de sa barre, ou de sa fiche : cochée, le programme compilé a sa fenêtre ; « Exécuter » (F5) le lance ainsi'],
      ['Le cadre « Fenêtre du programme »', 'la zone que la fenêtre montre ; en mode « Modifier », son étiquette le déplace, ses poignées le redimensionnent'],
      ['Fiche, « Largeur », « Hauteur », « Gauche », « Haut »', 'la zone au pixel près ; « Ajuster aux éléments » l\'accorde à ce que la face-avant contient'],
      ['« Titre »', 'écrit dans la barre de titre ; vide : le nom du projet'],
      ['« Au démarrage »', 'la fenêtre s\'ouvre à la taille de la zone, agrandie, ou en plein écran. En plein écran, elle n\'a ni barre de titre ni croix : rien à déplacer, à réduire ou à fermer d\'un clic ; Alt+F4 la ferme, et un bouton « Arrêter » sur la face-avant est le bienvenu'],
      ['« Contenu »', 'à sa taille : la zone garde ses pixels, centrée quand la fenêtre est plus grande qu\'elle ; à l\'échelle : la zone grandit et rétrécit avec la fenêtre, ses proportions gardées — textes, commandes et graphes compris'],
      ['« À la fin »', 'quand le diagramme est fini : la fenêtre reste sur les résultats, jusqu\'à ce qu\'on la ferme, ou se ferme d\'elle-même'],
      ['« À la fermeture »', 'quand on ferme la fenêtre : le programme s\'arrête sur-le-champ ; ou bien une commande booléenne passe à vrai, comme un bouton « Arrêter », et le diagramme finit de lui-même, dix secondes au plus : de quoi fermer un fichier, éteindre une alimentation. Ce peut être une variable globale posée en commande'],
      ['Une variable globale dans la zone', 'la fenêtre du programme la règle ou la montre comme une variable du VI principal, et tous les VI du projet la lisent et l\'écrivent : voir « Variables globales »'],
      ['Structure d\'événements, sur le diagramme', 'au lieu de relire les commandes à chaque tour, le diagramme attend qu\'une commande change, que la fenêtre se ferme ou qu\'un délai passe : voir « Structure d\'événements »'],
      ['Un panneau, des onglets dans la zone', 'ils viennent dans la fenêtre avec tout ce qu\'ils contiennent, et leurs onglets s\'y cliquent ; hors de la zone, ils n\'y sont pas, ni rien de ce qu\'ils contiennent : voir « Face-avant »'],
      ['Nœud « Propriétés », sur le diagramme', 'le diagramme lit et écrit les réglages des éléments pendant que le programme tourne : un libellé, des bornes, une couleur, une place ; voir « Propriétés d\'un élément de l\'IHM »'],
      ['Une barre de menus dans la zone', 'elle se colle à un bord de la fenêtre — la zone —, et la suit quand on la règle ; « Ajuster aux éléments » lui garde sa place. Dans la fenêtre, ses menus se déroulent au-dessus de tout, à la souris comme au clavier : voir « Face-avant »'],
      ['Une erreur que rien n\'attrape', 'la fenêtre la montre, et reste ouverte tant qu\'on ne l\'a pas fermée'],
      ['« Message », « Question », « Saisir une valeur »', 'les boîtes de dialogue (famille Console) : elles s\'ouvrent dans la fenêtre, et le diagramme attend la réponse. Quand le VI s\'exécute depuis sa face-avant, dans l\'éditeur, elles s\'ouvrent sur la face-avant ; dans un programme sans IHM, elles passent par la console'],
      ['« Demander un texte », « Demander un nombre »…', 'les demandes de la console s\'ouvrent aussi dans la fenêtre : un programme à IHM n\'a pas de console'],
      ['« Afficher »', 'écrit sur la sortie standard, que personne ne lit quand le programme est lancé d\'un double-clic ; lancé par Filaire, elle va dans sa console'],
      ['Sans Edge ni Chrome', 'la page s\'ouvre dans le navigateur par défaut, dans un onglet ; sans navigateur du tout, le programme le dit et s\'arrête'],
      ['`filaire build <projet> --sans-ihm`', 'compile le programme console, quoi que dise la face-avant du VI principal'],
    ],
  },
  {
    id: 'vueweb', group: 'Projet', title: 'Vue web',
    intro: [
      'L\'IHM du programme peut être une vue web : une fenêtre que vous dessinez dans Filaire, ou une page que vous écrivez (du HTML, du CSS et du JavaScript). Le programme compilé l\'ouvre dans sa fenêtre, à la place de la face-avant du VI principal et de la même façon : une fenêtre de Microsoft Edge ou de Google Chrome sans onglets ni barre d\'adresse, une page que le programme contient et sert lui-même, sur ce PC seulement. Il reste un seul exécutable.',
      'La vue est liée aux variables du VI principal. Ses entrées sont des commandes, que la vue règle ; ses sorties, des indicateurs, qu\'elle lit ; une variable locale a le rôle qu\'on lui donne. Elle se lie aussi aux variables globales du projet, que tous ses VI lisent et écrivent. La face-avant de chaque VI, celle du VI principal comprise, reste là pour le labo.',
      'Elle se dessine dans l\'onglet « Vue web » : une palette, la fenêtre du programme où l\'on pose les éléments, et la fiche de ce qu\'on a choisi. Le dessin est gardé dans un modèle, `vue.ihm.json`, que le programme dessine avec le code de la face-avant : il n\'y a pas de page HTML à écrire, et l\'on peut y ajouter son CSS, son JavaScript et des blocs de HTML.',
      'Une vue dessinée peut aussi avoir une fenêtre de bureau : le programme la crée et la dessine lui-même, sans navigateur ni serveur local. Le dessin, les variables, les écrans, le thème et les boîtes de dialogue sont les mêmes ; « Fenêtre », dans la fiche de la vue, fait passer de l\'une à l\'autre.',
    ],
    rows: [
      ['Clic droit sur le projet, « IHM du programme »', '« Aucune » (la console), « Face avant du VI principal » ou « Vue web » ; aussi dans la boîte « Nouveau projet ». Choisie pour la première fois, la vue web est créée vide'],
      ['L\'onglet « Vue web »', 'la ligne « Vue web », sous le projet, ou « Dessiner la vue web » dans le même menu. Le cadre posé sur le fond est la fenêtre du programme, à sa taille ; la poignée de son coin la change. Il la montre dans le thème de la vue, clair ou sombre, quel que soit celui de l\'éditeur'],
      ['« Dessin », « Style », « Script », « Aperçu »', 'les sous-onglets d\'une vue dessinée, en haut de l\'onglet et dans le menu « Affichage » : le dessin de la fenêtre ; sa feuille de style, `perso.css` ; son script, `perso.js` ; la vue jouée sans compiler. Un point marque celui qui n\'est pas enregistré ; « Enregistrer » (Ctrl+S), dans la barre de l\'éditeur, écrit le dessin et les textes ensemble, et la compilation le fait d\'abord'],
      ['Poser une variable', 'la cliquer dans la palette, ou la glisser sur la fenêtre : elle arrive sous la forme qui lui convient — un champ, un voyant, un bouton, une liste, un graphe. « Poser les entrées et les sorties », à côté du titre « Variables du VI », le fait pour toutes celles que la vue ne montre pas encore'],
      ['« Créer une variable »', 'le « + » du même titre, au clic droit sur le fond et au menu « Édition » : un nom, un type, un rôle. La variable est créée dans le VI principal — une variable locale, avec son accès posé sur le diagramme, sous le reste : une écriture pour un indicateur, une lecture pour une commande — et son élément est posé sur la vue. Le VI reste à enregistrer, et cet accès à câbler : pour une écriture, l\'onglet « Erreurs » le rappelle'],
      ['« Variables globales », dans la palette', 'les variables globales et les constantes du projet dont le type se montre : elles se posent et se lient de même. Posée, une globale est un indicateur ; sa fiche en fait une commande, que la fenêtre règle et que tous les VI lisent. Une constante reste un indicateur ; un bouton y commute, il ne s\'arme pas'],
      ['Poser une forme', 'un bouton, une glissière, un cadran, un graphe… de la palette : l\'élément n\'est lié à rien, et se lie ensuite — une variable glissée dessus, ou choisie dans sa fiche. Plusieurs éléments peuvent montrer la même variable'],
      ['Un tableur, un arbre', 'deux formes de la palette : l\'une pour un tableau, une matrice, un dictionnaire, l\'autre pour un texte. Ce qu\'on y fait à la souris et au clavier, et leurs réglages, sont dans « Face-avant » ; sur le canevas, un clic sur le titre d\'une colonne, ou sur une branche, de l\'élément choisi seul la désigne dans sa fiche. Un script de la page lit et règle la valeur entière : `filaire.lire(\'devis\')` rend un tableau d\'objets, un champ par clé'],
      ['Le décor', 'un texte, un cadre, une image (copiée dans le dossier de la vue) ; un bloc de HTML, écrit à la main, à sa place dans la fenêtre'],
      ['Déplacer, redimensionner', 'à la souris, au pas de la grille ; les flèches déplacent les éléments choisis (avec Maj, d\'un pixel). Un cadre tracé sur le fond en choisit plusieurs, Maj+clic en ajoute un ; « Aligner », « Devant », « Derrière » dans la barre, au clic droit et dans le menu « Édition »'],
      ['« Aligner »', 'range les éléments choisis. Sur un bord de ce qui les entoure : à gauche, à droite, en haut, en bas ; sur son axe : « Centrer en X » les met l\'un sous l\'autre, « Centrer en Y » côte à côte. Un seul élément choisi se centre dans la fenêtre — dans son panneau ou ses onglets, s\'il y est posé. Dans la barre, au clic droit, dans la fiche de plusieurs éléments et au menu « Édition », comme « Répartir » et « Même taille »'],
      ['« Répartir en largeur », « Répartir en hauteur »', 'avec trois éléments choisis ou plus : les deux du bout restent où ils sont, les autres se rangent entre eux, le même vide entre deux voisins'],
      ['« Même largeur », « Même hauteur »', 'les éléments choisis prennent la largeur du plus large, la hauteur du plus haut ; la hauteur, ceux-là seuls dont elle se règle — un graphe, un cadran, un cadre, une image, un bloc de HTML —, pas un champ ni un bouton'],
      ['Déplacer ce qu\'on a rangé', 'des éléments rangés le restent quand on les déplace ensemble : à la souris, celui qu\'on tire vient sur la grille, et les autres le suivent du même pas'],
      ['L\'ordre de tabulation', 'dans la fenêtre du programme, la touche Tab parcourt les commandes dans l\'ordre du dessin, de celle du fond à celle du dessus, sauf si des rangs le disent autrement : celles qui en ont d\'abord, du plus petit au plus grand, puis les autres. « Ordre de tabulation », dans la barre, les donne au clic : une pastille sur chaque commande, le premier clic donne le rang 1, recliquer une commande numérotée repart d\'elle, Échap ou un clic sur le fond finit. Le même nom, au menu « Édition », numérote aussi d\'après la position — de haut en bas, de gauche à droite, un cadre après l\'autre — ou retire tous les rangs. Seuls une commande, un bloc de HTML — par ses liens, ses champs —, une barre et un bouton d\'écran ont un rang ; des onglets aussi, pour leur barre, et une barre de menus, pour ses titres. Dans une vue à plusieurs écrans, l\'ordre se règle écran par écran, sur ce que le canevas montre ; dans des onglets, onglet par onglet'],
      ['La fiche d\'un élément', 'son ID, sa variable, sa forme et ses réglages, ceux d\'une face-avant : libellé, unité, bornes, décimales, action d\'un bouton, axes et courbes d\'un graphe ; l\'échelle d\'un cadran, d\'un bouton rotatif, d\'une barre, d\'un réservoir, d\'un thermomètre — ses graduations, ses zones de couleur, son repère (voir « Face-avant ») ; pour une commande, son rang de tabulation. Puis son état — grisé, invisible — et son apparence : ses lettres, son fond, sa bordure, comme sur une face-avant ; la fiche de plusieurs éléments choisis les règle ensemble'],
      ['La fiche de la vue', 'quand rien n\'est choisi : le titre et la taille de la fenêtre, son démarrage (agrandie, plein écran), son thème, ce qu\'elle fait à la fin du diagramme et à sa fermeture ; ses écrans. « Contenu », « À l\'échelle » : les éléments grandissent et rétrécissent avec la fenêtre'],
      ['« Fenêtre », dans la fiche de la vue', '« Du navigateur » : le programme ouvre sa vue dans une fenêtre de Microsoft Edge ou de Google Chrome. « De bureau » : il crée et dessine sa fenêtre lui-même — une application de bureau, qui ne demande ni navigateur ni serveur local, démarre plus vite et prend moins de mémoire. Ce choix ne vaut que pour une vue dessinée : une page écrite à la main ne se montre que dans un navigateur, et « Reprendre la page à la main… » ne se propose pas tant que la fenêtre est de bureau'],
      ['Ce qu\'une fenêtre de bureau ne montre pas', 'ce qui ne vit que dans un navigateur : `perso.css`, `perso.js`, les blocs de HTML — un cadre vide tient leur place —, les images SVG, GIF et WebP (elle lit les PNG, les BMP et les JPEG). La fiche de la vue et l\'onglet « Erreurs » disent ce que la vue en a. Le canevas n\'applique alors plus la feuille de style, et l\'aperçu, qui reste joué dans un navigateur, ne charge ni la feuille ni le script'],
      ['Les cadrans et les interrupteurs dans une fenêtre de bureau', 'elle dessine toutes les formes du designer comme la page les dessine : le cadran, le réservoir, le thermomètre, le grand afficheur, le bouton rotatif — qu\'on tourne à la souris, ou au clavier —, les interrupteurs à bascule et à levier, le bouton lumineux ; et tous les réglages d\'une échelle : une barre ou une glissière debout, les graduations, le repère, les zones de couleur. Une forme que le designer apprendrait avant elle s\'y montrerait par la forme la plus proche, qui se règle de même : l\'onglet « Erreurs » le dirait alors, élément par élément'],
      ['Le tableur et l\'arbre dans une fenêtre de bureau', 'elle les dessine et les joue comme la page : on saisit dans une case, on y choisit dans une énumération, on ajoute, retire et déplace des lignes, on tire la largeur d\'une colonne ; on ouvre et referme les branches, à la souris ou au clavier — voir « Face-avant ». Ctrl+C, Ctrl+X et Ctrl+V échangent les mêmes cases avec un tableur du bureau. Du doigt, un appui choisit et un glissement fait défiler'],
      ['L\'état et l\'apparence dans une fenêtre de bureau', 'ce qu\'on règle à un élément sous « État » et sous « Apparence » s\'y voit comme dans la page : grisé, invisible ; la police de ses lettres, leur taille, le gras, l\'italique, leur couleur, celle du libellé ; le fond, la bordure, son épaisseur, son arrondi. Une police qu\'on nomme y est cherchée parmi celles du PC qui exécute le programme, par son nom de famille ; faute d\'italique ou de gras dans cette police, la fenêtre la penche ou l\'épaissit, comme un navigateur — sauf pendant qu\'on écrit dans un champ. La largeur d\'un texte peut s\'écarter d\'un ou deux pour cent de celle de la page'],
      ['Les panneaux, les onglets et les menus dans une fenêtre de bureau', 'elle les dessine et les joue comme la page : un panneau et ce qu\'il contient ; des onglets sur chacun des quatre côtés, et la variable de l\'onglet montré ; une barre de menus au bord que vous voulez. La barre est dessinée dans la fenêtre, ce n\'est pas le menu de Windows : ses listes ne débordent pas de la fenêtre, et défilent quand elles sont trop longues. Un menu déroulé se referme quand on passe à une autre fenêtre'],
      ['Les événements dans une fenêtre de bureau', 'ce que l\'utilisateur y règle arrive aux structures d\'événements du diagramme comme depuis la fenêtre d\'un navigateur — l\'écran qu\'il choisit aussi, par la variable de l\'écran montré ; fermer la fenêtre presse la commande d\'arrêt, et « fenêtre fermée » part de même : voir « Structure d\'événements »'],
      ['Le nœud « Propriétés » et une fenêtre de bureau', 'ce que le diagramme écrit à un élément s\'y voit comme dans la fenêtre d\'un navigateur : un libellé, des bornes, une couleur, une place. Une saisie en cours dans l\'élément qu\'il règle s\'y poursuit, là où la page la valide d\'abord : voir « Propriétés d\'un élément de l\'IHM »'],
      ['Les réglages d\'une fenêtre de bureau', 'dans la fiche de la vue, sous ceux de toute fenêtre. « Croix » : inactive tant que le diagramme tourne — prévoyez un bouton « Arrêter ». « Taille » : fixe. « Position » : fixe, la fenêtre reste où elle s\'ouvre (sous Windows). « Premier plan » : toujours devant les autres. Son icône, comme celle d\'une fenêtre du navigateur, est le fichier `favicon.ico` rangé dans le dossier de la vue'],
      ['Compiler une fenêtre de bureau', 'avec MinGW-w64 (g++ ou clang++) ; pas avec MSVC, que Filaire refuse alors d\'une phrase. Elle est dessinée avec SDL3 et Dear ImGui, deux bibliothèques libres que Filaire fournit dans son dossier `tiers`, à côté de `filaire.exe` : la première compilation les prépare pour le poste — une à deux minutes sous Windows, davantage sur un PC lent —, les suivantes vont comme d\'habitude. Le programme reste un seul exécutable, sans DLL ; leurs licences sont posées à côté de lui, dans `<programme>.licences.txt`, à joindre quand on le distribue'],
      ['Plusieurs écrans', 'la fenêtre du programme en montre un à la fois. « + Écran », au-dessus de la fenêtre du canevas, en ajoute un : ce qui était dessiné devient le premier écran, et chaque écran a son onglet. Un clic sur un onglet dessine cet écran ; le clic droit le renomme, le recopie, le range ou le retire — avec ses éléments, et Ctrl+Z le rend. Aussi dans la fiche de la vue, et au menu « Édition », « Écrans ». Le premier de la liste est celui que la fenêtre montre au départ ; retirer l\'avant-dernier rend à la vue son seul écran'],
      ['L\'écran d\'un élément', 'un élément posé arrive sur l\'écran qu\'on dessine. « Écran », dans sa fiche, ou « Mettre sur l\'écran », au clic droit, le déplace, ou le met sur « Tous les écrans » : il reste alors en place quand la fenêtre en change — un titre, un bouton « Arrêter ». Un élément caché garde sa valeur et continue de la recevoir : un graphe déroulant garde ses points, et les montre quand son écran revient'],
      ['« Barre d\'écrans », « Bouton d\'écran »', 'dans la palette, sous « Écrans », de quoi passer d\'un écran à l\'autre dans la fenêtre du programme. La barre a un onglet par écran, qui porte son titre ; elle se pose sur tous les écrans, en ligne ou en colonne. Le bouton mène à un écran, au suivant ou au précédent (« Mène à », dans sa fiche). Ils se posent où l\'on veut, comme tout élément. Ce qui ne mène nulle part — « Précédent » sur le premier écran, « Suivant » sur le dernier — est éteint, dans la fenêtre comme sur le canevas'],
      ['La variable de l\'écran montré', '« Variable », sous « Écrans », dans la fiche de la vue : une variable du VI principal, ou une variable globale — un nombre, le rang de l\'écran à partir de 0, ou un texte, son nom. Une commande : la fenêtre la règle à chaque changement d\'écran, et le diagramme change d\'écran en l\'écrivant. Un indicateur : seul le diagramme choisit l\'écran, comme pour un assistant en plusieurs étapes ; la barre et les boutons ne se cliquent pas tant qu\'il tourne. Une valeur qui ne désigne aucun écran laisse la fenêtre où elle est'],
      ['Changer d\'écran, dans la fenêtre', 'un bouton qu\'on tenait sur l\'écran qui s\'en va est relâché ; une saisie en cours y est validée, comme chaque fois qu\'un champ perd le clavier ; la touche Tab qui suit prend le premier élément de l\'écran montré'],
      ['« Panneau », « Onglets »', 'dans la palette, sous « Conteneurs » : deux éléments qui en contiennent d\'autres. Un panneau est un rectangle, avec son cadre et, s\'il a un titre, sa barre de titre. Des onglets montrent un contenu à la fois : leur barre — en haut, en bas, à gauche, à droite, ou cachée — en change d\'un clic, dans la fenêtre du programme comme sur le canevas. Ce qu\'ils contiennent se déplace, se grise et se cache avec eux ; ce qui dépasse de leur intérieur est coupé, et rien n\'y défile. Un élément caché par ses onglets garde sa valeur et continue de la recevoir'],
      ['Poser dans un panneau, dans des onglets', 'lâcher un élément dessus l\'y fait entrer — sur l\'onglet que le canevas montre —, le lâcher sur le fond l\'en sort ; « Dans », dans sa fiche, et « Sortir de », au clic droit, font de même. Sa place se compte du coin de l\'intérieur de ce qui le contient. Un clic dans un panneau le choisit, et un cadre qu\'on y trace ne prend que ses éléments ; il se déplace par son bord, sa barre de titre ou sa barre d\'onglets. Le copier, le couper, le supprimer prend ce qu\'il contient. Un panneau peut en contenir un autre, des onglets aussi : huit au plus l\'un dans l\'autre'],
      ['Les onglets d\'un élément « Onglets »', 'dans sa fiche : « Onglet » choisit celui que le canevas montre ; son titre ; son nom, que disent sa variable et une page écrite à la main ; « Ajouter », « Vers le début », « Vers la fin », « Supprimer » — avec ce qu\'il contient, et Ctrl+Z le rend. Le premier de la liste est celui que la fenêtre montre au départ. « Barre » : où sont les onglets. « Onglet », dans la fiche d\'un élément, ou « Mettre sur l\'onglet », au clic droit, le change d\'onglet'],
      ['La variable de l\'onglet montré', '« Variable », dans la fiche d\'onglets, comme celle de l\'écran montré : un nombre, le rang de l\'onglet à partir de 0, ou un texte, son nom. Une commande : la fenêtre la règle à chaque changement d\'onglet, et le diagramme change d\'onglet en l\'écrivant. Un indicateur : seul le diagramme choisit l\'onglet, et la barre ne se clique pas tant qu\'il tourne. Une valeur qui ne désigne aucun onglet les laisse où ils sont'],
      ['« Barre de menus »', 'dans la palette, sous « Décor » : une barre dont les menus se déroulent, dans la fenêtre du programme, comme ceux d\'une barre de menus ordinaire — d\'un clic, au survol une fois un menu déroulé, au clavier : les flèches, Entrée, Échap. Elle se colle à un bord de la fenêtre, ou de l\'intérieur du panneau ou des onglets où elle est posée : « Bord », dans sa fiche — en haut, en bas, à gauche, à droite. Couchée en haut ou en bas, debout sur un côté ; ses menus se déroulent vers l\'intérieur, au-dessus de tout. Collée, elle suit la taille de ce qui la tient ; déplacée ou rallongée à la main, elle garde ce qu\'on lui donne, et « La recoller à son bord » l\'y remet. Plusieurs barres collées se partagent les bords dans l\'ordre du dessin : celle de derrière prend tout son bord, les suivantes ce qui reste — une barre de côté commence sous celle du haut'],
      ['Les menus d\'une barre', 'dans sa fiche : « Entrée » choisit le menu, l\'article ou le séparateur qu\'on règle — un clic sur le canevas aussi, qui déroule son menu ; son titre ; son nom, qui ne sert qu\'une fois dans la barre ; « Grisé » ; « Menu », « Article », « Séparateur », pour en ajouter ; « Vers le début », « Vers la fin », « Supprimer ». Un menu sans article est lui-même un article : on clique son titre. Deux niveaux, sans sous-menus ; deux cents lignes au plus par barre'],
      ['La variable de l\'article choisi', '« Variable », dans la fiche d\'une barre : une variable de texte, en commande — une entrée du VI principal, ou une variable locale ou globale, que la vue lie alors en commande. Choisir un article y écrit son nom, à chaque fois, même deux fois de suite le même. Le diagramme la lit, agit, puis la vide pour attendre le choix suivant ; ou une structure d\'événements reçoit chaque choix, « valeur changée », sans rien à vider ; ou un VI de rappel, plus bas dans la même fiche, est appelé à chacun. Le script de la vue entend aussi chaque choix : l\'événement `filaire-menu`, sur la boîte de la barre (`detail` : `{ menu, article }`), remonte jusqu\'à `document`'],
      ['Un article qui mène à un écran', '« Mène à », dans la fiche d\'un article — ou d\'un menu sans article —, quand la vue a plusieurs écrans : un écran, le suivant, le précédent. Choisi, il y mène, et dit son nom comme tout article. Il suit la règle d\'un bouton d\'écran : grisé quand il ne mène nulle part — « L\'écran suivant », sur le dernier — ou tant que le diagramme choisit seul l\'écran'],
      ['« Thème », dans la fiche de la vue', '« Clair », « Sombre », ou « Comme le système » : la fenêtre du programme est alors sombre quand la machine où il tourne l\'est, et la suit si son réglage change. Le canevas montre ce thème. Ses couleurs s\'ajustent dans « Style », par les variables : `:root { --paper: #fffdf5; }` pour le thème clair, `:root[data-theme="dark"] { --paper: #101820; }` pour le sombre'],
      ['Ctrl+Z, Ctrl+Y, Ctrl+S', 'annuler, rétablir, enregistrer la vue ; elle est aussi enregistrée avant chaque compilation. Ctrl+C, Ctrl+X, Ctrl+V, Ctrl+D : copier, couper, coller, dupliquer ; Ctrl+A choisit tout, Suppr retire. Le menu « Édition » fait de même, sur les éléments de la vue'],
      ['L\'onglet « Erreurs »', 'dit ce qui ne va pas dans la vue, avant même qu\'elle soit enregistrée : un élément sans variable, une variable que le VI principal n\'a plus, une forme qui ne convient pas, une commande d\'arrêt qui n\'en est pas une ; une variable globale que la fenêtre règle et que le diagramme écrit. Un clic sur la ligne montre l\'élément'],
      ['« Ouvrir le dossier de la vue web »', 'le dossier `ihm/principale` du projet : le modèle, les images, vos fichiers. Ce que vous y rangez est servi à la page et entre dans l\'exécutable à la compilation. Les noms de fichiers s\'écrivent sans accent ni espace'],
      ['`perso.css`, `perso.js`', 'la feuille de style et le script que vous ajoutez à une vue dessinée : ils s\'écrivent dans « Style » et « Script », et sont rangés dans ce dossier. La vue les charge une fois ses éléments en place : chacun y porte son ID (`#bouton1`), et `filaire` y lit et règle les variables. Un fichier qui n\'existe pas encore est créé au premier enregistrement'],
      ['Écrire dans « Style » et « Script »', 'le texte est coloré, et ce qui cloche se lit dessous : une accolade sans sa paire, une chaîne pas fermée, une variable que la vue ne lie pas. Ctrl+Espace propose ce que la vue a : ses éléments (`#`), les propriétés, les couleurs du thème (`--`), les fonctions de `filaire`, les noms des variables. Ctrl+Z annule ce qu\'on y a écrit. Un fichier changé hors de Filaire est relu au retour dans la fenêtre, s\'il n\'est pas modifié ici ; « Relire » le reprend du disque'],
      ['Le canevas et la feuille de style', 'le canevas applique `perso.css` à mesure qu\'on l\'écrit, avec les images du dossier de la vue. Il ne joue pas la vue : aucun script n\'y tourne, un bloc de HTML y est inerte, et rien ne s\'y charge d\'ailleurs que de ce dossier — une déclaration qui nomme une autre adresse n\'y est pas appliquée, ni `@import` ni `@font-face`. `vw`, `vh` et `@media` y mesurent la fenêtre de l\'éditeur. « Aperçu » joue la vue telle qu\'elle est, sans compiler ; « Exécuter » (F5), dans son programme'],
      ['« Aperçu »', 'la vraie page de la vue, avec votre feuille de style et votre script, jouée dans l\'onglet sans compiler, telle qu\'elle est dans l\'éditeur — enregistrée ou non ; aussi au menu « Exécution ». Il n\'y a pas de programme : un programme simulé lui répond, à gauche. Ses indicateurs s\'y règlent à la main, ou varient tout seuls (« Les indicateurs varient », et « varie » sur chacun) ; ses commandes montrent ce que la page a réglé ; le journal dit ce qu\'elle a demandé, ce qui lui a été refusé, et ce qu\'elle a à redire : une erreur de script, un fichier qui ne se charge pas, `console.warn`'],
      ['« Relancer », « Finir le diagramme »', 'dans l\'aperçu : recharger la page devant un programme simulé neuf ; finir comme un diagramme arrivé au bout, pour voir ce que la page en fait. La commande d\'arrêt de la vue, réglée à vrai par la page, le finit aussi. Changer la vue — son dessin, un de ses textes, sa fiche — relance l\'aperçu de lui-même ; l\'enregistrer ne relance rien'],
      ['La fenêtre de l\'aperçu', 'à la taille que la vue donne à la sienne ; tirer son coin en essaie une autre sans changer la vue — de quoi voir ce que fait « Contenu » —, « Y revenir » la reprend. La fiche de la vue reste à droite, pour régler en regardant'],
      ['Ce que l\'aperçu ne joue pas', 'le diagramme : rien n\'y calcule, les valeurs sont celles qu\'on donne au programme simulé. Ni les boîtes de dialogue du diagramme, ni `alert`, ni une fenêtre que la page ouvrirait. Une page qui ne passe pas par `filaire.js` est montrée, sans être liée. Un texte, un cluster, une matrice ne varient pas tout seuls'],
      ['Le clavier dans l\'aperçu', 'un clic dans la page lui donne le clavier, comme dans la fenêtre du programme : Tab y parcourt ses commandes, F5 et Ctrl+R ne rechargent qu\'elle. Les raccourcis de l\'éditeur reprennent après un clic hors de la page : Ctrl+S, tapé dans la page, n\'enregistre pas, et le journal le rappelle'],
      ['Un script qui ne rend pas la main', 'une boucle sans fin, dans un script de la vue, fige la page de l\'aperçu et elle seule : le navigateur lui donne un processus à part de celui de l\'éditeur, où rien n\'est perdu. Le journal dit qu\'elle ne répond plus. Corrigez le script et revenez à l\'aperçu, ou rechargez la page par « Relancer »'],
      ['Une page écrite à la main', '« Page », dans la fiche de la vue : le programme ouvre alors `index.html`, du dossier de la vue, à la place du dessin. Une page de départ est créée, qui montre toutes les variables liées ; le dessin reste dans le modèle. Elle s\'écrit dans le sous-onglet « Page » ; les feuilles de style, les scripts et les autres textes de son dossier ont chacun le leur, et « Aperçu » la joue sans compiler'],
      ['« Reprendre la page à la main… »', 'dans la fiche d\'une vue dessinée, et au menu « Édition » : Filaire écrit `index.html` d\'après le dessin, une fois pour toutes — le décor en HTML, chaque élément lié dans une boîte à sa place —, et la vue devient une page écrite à la main, qui s\'écrit dans « Page ». Filaire ne la récrit plus. Le dessin est gardé : « Dessinée ici » y revient, sans rien reprendre de ce qu\'on a écrit dans la page'],
      ['`data-filaire`', 'dans une page qui charge `filaire/js/vue.js`, comme celle que « Reprendre la page à la main » écrit : une boîte `<div data-filaire=\'{"kind":"field","var":"tension"}\'></div>` y est dessinée et tenue à jour comme l\'élément du dessin, où qu\'elle soit dans la page. « kind » est sa forme, « var » le nom de sa variable, le reste ses réglages, ceux de sa fiche. On en ajoute, on en retire, on en remplace une par son propre HTML, que `filaire.ecouter` fait vivre. Ce qui ne s\'y lit pas est dit dans la console du navigateur, et dans le journal de l\'aperçu'],
      ['Le thème d\'une page écrite à la main', 'la page reste telle que vous l\'écrivez : c\'est `filaire.js` qui pose `data-theme="dark"` sur sa balise `<html>` quand la vue est sombre, et l\'en retire quand elle ne l\'est plus. Sa feuille de style le lit (`:root[data-theme="dark"] { … }`), un script l\'apprend par l\'événement `filaire-theme`, sur `document`. Les boîtes de dialogue du programme suivent'],
      ['`<script src="filaire.js"></script>`', 'à mettre dans une page écrite à la main, avant vos scripts : il lui donne `filaire`, la lie au programme, met la fenêtre à sa taille et à son titre, montre les boîtes de dialogue du diagramme et l\'erreur que rien n\'attrape. Une vue dessinée l\'a déjà'],
      ['`filaire.ecouter(nom, f)`', 'appelle `f(valeur)` à chaque changement de la variable, et d\'abord avec sa valeur du moment ; `filaire.lire(nom)` rend la dernière valeur connue'],
      ['`filaire.ecrire(nom, valeur)`', 'règle une commande. Le programme refuse une valeur qui ne convient pas à son type : la promesse rendue est alors rompue, avec la raison. Des réglages faits coup sur coup, sans attendre, lui arrivent dans l\'ordre'],
      ['`filaire.appuyer(nom)`', 'un bouton : la commande booléenne passe à vrai, et revient à faux dès que le diagramme l\'a lue. `filaire.tenir(nom)`, `filaire.relacher(nom)` : vraie tant qu\'on la tient. Pas sur une variable globale, que plusieurs VI lisent : `filaire.ecrire(nom, true)`, puis `false`'],
      ['`filaire.suivre(nom, f)`', 'appelle `f(valeur, instant, rang)` pour chaque écriture d\'un nombre, sans en perdre : de quoi tracer une courbe. L\'instant est en secondes, depuis le départ du diagramme'],
      ['`filaire.afficher(nom)`', 'montre un écran de la vue, comme un clic sur son onglet ; `filaire.ecran` dit celui qu\'on voit, `filaire.ecrans` les liste (`[{ nom, titre }]`), et l\'événement `filaire-ecran`, sur `document`, dit chaque changement. Dans la feuille de style, `:root[data-ecran-montre="mesures"]` nomme l\'écran montré. Dans un bloc de HTML ou une page qui garde les éléments de Filaire, `data-vers="mesures"` sur une balise y mène d\'un clic (`+1`, `-1` : le suivant, le précédent), et `data-ecran="mesures"` ne la montre que sur cet écran ; la fiche d\'une vue écrite à la main tient la liste de ses écrans — leurs noms, leurs titres, leur ordre —, et c\'est la page qui les nomme'],
      ['Un panneau, des onglets dans une page écrite à la main', 'une boîte `data-filaire` dont « kind » est « panel » ou « tabs » — pour des onglets, « pages » : `[{ "id": "mesures", "title": "Mesures" }]`, « side », la place de leur barre, et « var », la variable qui dit l\'onglet montré. `filaire/js/vue.js` dessine le panneau ou les onglets autour des balises écrites dans la boîte ; `data-onglet="mesures"`, sur l\'une d\'elles, la range sur cet onglet — sans lui, sur le premier. L\'événement `filaire-onglet`, sur la boîte, dit chaque changement (`detail` : `{ onglets, onglet }`) ; il remonte jusqu\'à `document`'],
      ['Une barre de menus dans une page écrite à la main', 'une boîte `data-filaire` dont « kind » est « menu » : « menus », ses menus et leurs articles — `[{ "id": "fichier", "title": "Fichier", "items": [{ "id": "ouvrir", "title": "Ouvrir…" }, { "sep": true }] }]` —, « dock », le bord vers lequel elle est tournée, et « var », la variable de texte qui reçoit le nom de l\'article choisi. `filaire/js/vue.js` la dessine dans la boîte, qui dit sa place et sa taille, et déroule ses menus'],
      ['`filaire.pret`, `filaire.fini`', 'deux promesses : le programme a donné ses premières valeurs ; le diagramme a fini (`{ code, erreur }`). `filaire.variables` liste les variables liées, avec leur rôle ; `globale: true` pour une variable globale du projet'],
      ['Nommer une variable', 'par son nom, tel qu\'il est écrit dans l\'éditeur. Les valeurs sont celles de JavaScript : un nombre, un booléen, un texte, un tableau ; un objet pour un cluster, le nom de sa valeur pour une énumération'],
      ['`vue.ihm.json`', 'le modèle de la vue : la fenêtre (« window » : « title », « w », « h », « start », « fit », « theme », « end », « stop », « screen » ; « kind » : « desktop » pour une fenêtre de bureau, et ses réglages, « closable », « resizable », « movable » à `false`, « top » à `true`) ; ses écrans, si elle en a plusieurs (« screens » : `[{ "id": "accueil", "title": "Accueil" }]`, dans l\'ordre) ; ses éléments (« items » : un ID, une forme, une variable, une place, des réglages, un rang de tabulation « tab », son écran « screen » — sans lui, il est sur tous —, le panneau ou les onglets qui le contiennent « in » et, dans des onglets, le sien « page » ; une barre de menus dit ses « menus » et son bord, « dock ») ou, écrite à la main, sa page (« page ») ; et, pour lier à une telle page une variable locale du VI principal ou une variable globale du projet, « vars » : `[{ "var": "seuil", "role": "control" }]` — sans rôle, la page la lit seulement'],
      ['Changer la vue', 'elle entre dans le programme à la compilation : relancez-le (F5) pour voir le changement, ou regardez-le dans « Aperçu », sans compiler'],
      ['La case « IHM du programme » de la face-avant', 'cochée, le projet revient à la face-avant du VI principal ; la vue web reste dans son dossier'],
      ['`filaire build <projet> --sans-ihm`', 'compile le programme console, sans la vue'],
      ['Nœud « Propriétés », sur le diagramme', 'lit et écrit, pendant que le programme tourne, les réglages d\'un élément de la vue, par son ID, ou de tous ceux qui montrent une variable ; une page écrite à la main n\'en reçoit aucun : voir « Propriétés d\'un élément de l\'IHM »'],
      ['Exemples', '« DemoVueDessinee », un banc de mesure dessiné dans l\'éditeur : il règle une consigne, lit une tension, trace sa courbe et arrête le programme. « DemoVueWeb » : le même banc, sa page écrite à la main. « DemoGlobalesIHM » : une vue qui ne lie que des variables globales. « DemoVueEcrans » : le banc sur trois écrans — sa barre d\'écrans, ses boutons d\'écran, et la variable par laquelle le diagramme sait l\'écran montré : il ne mesure que sur « Mesures ». « DemoVueOnglets » : le même banc, rangé dans un panneau et des onglets — « Réglages », le panneau, reste sous les yeux ; « Mesures » et « Relevés », les onglets, se partagent le reste, et une variable dit au diagramme celui qu\'on regarde. « DemoVueMenus » : un compteur que pilotent deux barres de menus — celle du haut, et celle de gauche, debout —, par une même variable de texte que le diagramme lit, puis vide. « DemoVueTableur » : un devis — un arbre, le catalogue, et trois tableurs : ses lignes et le tarif, que l\'on règle, ses montants, que le diagramme calcule ; une clé de plus au tarif est une branche de plus. « DemoTableauDeBord » : le tableau de bord d\'un moteur simulé, au thème sombre — un cadran à aiguille, de grands afficheurs, une barre à seuil, un réservoir, un bouton rotatif, un bouton lumineux. « DemoVueBureau » : le banc dans une fenêtre de bureau, avec son icône, un interrupteur et une barre'],
    ],
  },
  {
    id: 'optionsprojet', group: 'Projet', title: 'Options du projet',
    intro: [
      'Ce que le projet produit, comment il se compile, ce qu\'« Exécuter » lance. Clic droit sur le projet, « Options du projet… », ou Alt+Entrée.',
      'Un réglage s\'enregistre dans `project.json` dès que vous quittez son champ. Ce que vous ne réglez pas reste d\'office.',
    ],
    rows: [
      ['Rechercher', 'trouve un réglage par son nom ou par l\'option du compilateur : « -O2 », « include »'],
      ['Vue d\'ensemble', 'ce qui est compilé, ce qui serait lancé, et tout ce que vous avez réglé : un clic y mène, la croix le remet d\'office'],
      ['Programme cible d\'une DLL', 'dans « Exécution » : le programme qui charge la bibliothèque. F5 la compile, puis le lance avec vos arguments. Il trouve la DLL dans le PATH, où son dossier passe en tête, ou à côté de lui si vous demandez de l\'y copier'],
      ['Arguments', 'la ligne de commande, la même que dans la console. Des guillemets gardent les espaces'],
      ['`%FILAIRE_SORTIE%`', 'le fichier produit ; `%FILAIRE_BIN%`, son dossier ; `%FILAIRE_PROJET%`, celui du projet ; `%FILAIRE_MODE%`, « debug » ou « release ». Dans un argument, un chemin, une étape. Une variable d\'environnement de votre poste s\'écrit de même : `%TEMP%`, ou `${TEMP}`'],
      ['« Partout », « Débogage », « Optimisé »', 'une définition, un dossier, une bibliothèque, une option peut ne servir que dans un mode'],
      ['Définitions', 'comme un #define en tête de chaque source : `BANC`, ou `BANC=3`'],
      ['Bibliothèques', 'un nom (`user32`), que l\'éditeur de liens cherche dans ses dossiers et les vôtres, ou le chemin d\'un fichier'],
      ['Étapes', 'des commandes avant et après la compilation, dans le dossier du projet. Si l\'une échoue, la compilation s\'arrête'],
      ['« Copier dans », « Fichiers à côté »', 'le fichier produit est copié dans un dossier de votre choix ; des données, une DLL le suivent'],
      ['Icône et version', 'ce que Windows montre du fichier, dans son dossier et dans ses propriétés'],
      ['Lignes de commande', 'celles que Filaire lance, à relire ou à copier'],
      ['« Nettoyer »', 'retire de build/ ce que les compilations y ont écrit ; un fichier que vous y avez mis reste'],
    ],
  },
  {
    id: 'bibliotheque', group: 'Projet', title: 'Produire une DLL ou une .lib',
    intro: [
      'Un projet produit un programme, ou une bibliothèque que d\'autres programmes appellent, écrits en C, en C++ ou dans un langage qui sait appeler du C. Chaque VI exporté y devient une fonction C, `Projet_VI`. (Pour appeler la DLL d\'un autre depuis un diagramme : « Bibliothèques ».)',
    ],
    rows: [
      ['Clic droit sur le projet, « Sortie »', 'programme (.exe), bibliothèque (.dll) ou bibliothèque statique (.lib) ; aussi dans les propriétés du VI principal'],
      ['« Exporter ce VI »', 'dans les propriétés d\'un VI, ou son menu dans l\'arborescence, quand le projet produit une bibliothèque ; le nom de sa fonction C s\'affiche dessous'],
      ['Compiler', 'met la bibliothèque dans `build/bin`, avec son en-tête `Projet.h` : il déclare les fonctions, et dit comment s\'y lier'],
      ['Ce qui s\'exporte', 'les nombres, les booléens et les énumérations (des `int32_t`), les chaînes (en UTF-8), les tableaux à une dimension de nombres ou de booléens. Un cluster, une image, un objet, un VI générique : non, et un message le dit'],
      ['L\'ordre des paramètres', 'celui du tableau des variables du VI, les entrées puis les sorties. Le changer, renommer le VI, ajouter une entrée : le programme qui l\'appelle est à recompiler'],
      ['Les erreurs', 'une fonction rend 0, ou un code d\'erreur ; `Projet_last_error()` donne le message, `Projet_last_error_code()` le code levé par le VI'],
      ['Une chaîne, un tableau rendus', 'sont à libérer par `Projet_free`, et rien d\'autre'],
      ['.dll ou .lib', 'une .lib entre dans le programme, qui doit être compilé avec le même compilateur ; une DLL va à côté de lui, et tous les compilateurs savent l\'appeler'],
      ['Essayer un VI', 'une bibliothèque ne s\'exécute pas seule : ouvrez la face-avant du VI (Ctrl+E), puis « Exécuter ce VI »'],
      ['L\'essayer dans le programme qui la charge', 'nommez-le dans les options du projet, « Exécution », « Programme cible » : F5 compile la bibliothèque, puis lance ce programme avec vos arguments'],
      ['Exemple « DemoBibliotheque »', 'trois VI exportés, et `programme/appel.cpp`, un petit programme C++ qui les appelle'],
    ],
  },
  {
    id: 'programme', group: 'Projet', title: 'Le programme',
    intro: [
      'L\'exécutable lance le VI principal du projet. Chaque entrée de ce VI devient une option de la ligne de commande, `--nom=valeur` (`--nom=1,2,3` pour un tableau) ; chaque sortie est affichée à la fin. « Définir comme VI principal », dans les propriétés d\'un autre VI, en change.',
      'F5 exécute le projet actif, en gras dans l\'arborescence ; il n\'est recompilé que si quelque chose a changé. « Débogage » compile avec FL_DEBUG, ce que suivent les désactivations « selon Débogage ».',
    ],
    rows: [
    ],
  },
];

// Un texte de l'aide : `code` entre accents graves.
function rich(text) {
  return String(text).split('`').map((part, k) => (k % 2 ? h('code', {}, part) : part));
}

// Les lignes d'un sujet : certaines dépendent de l'état de l'éditeur, et se calculent à l'ouverture.
const rowsOf = (t) => (typeof t.rows === 'function' ? t.rows() : t.rows).filter(Boolean);

// Sans accents ni casse : ce que compare la recherche.
const plain = (text) => String(text).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

let open = null;   // la fenêtre ouverte : { select(topic), search(text), close() }

// Ouvre l'aide au sujet topic (son identifiant), ou au premier. Déjà ouverte, elle y passe.
export function showHelp(topic = null) {
  if (open) {
    open.select(topic || TOPICS[0].id);
    return;
  }
  const find = h('input', {
    type: 'search', class: 'field help-search', 'data-key': 'help-search', placeholder: 'Rechercher dans l\'aide', 'aria-label': 'Rechercher dans l\'aide',
    spellcheck: 'false', autocomplete: 'off',
  });
  const nav = h('nav', { class: 'help-nav', 'aria-label': 'Sujets de l\'aide' });
  const body = h('div', { class: 'help-body', tabindex: '-1' });
  const panel = h('div', { class: 'help-window', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Aide' },
    h('header', { class: 'help-head' },
      h('h3', {}, 'Aide'),
      find,
      h('button', { class: 'btn', type: 'button', 'data-key': 'help-close', onclick: () => close() }, 'Fermer')),
    h('div', { class: 'help-main' }, nav, body));
  const back = h('div', { class: 'backdrop help-backdrop' }, panel);
  let current = null;

  const rows = (list) => (list.length ? h('dl', { class: 'help-list' }, list.map(([k, v]) => [h('dt', {}, rich(k)), h('dd', {}, rich(v))])) : null);
  const page = (t) => [
    h('h2', { class: 'help-title' }, t.title),
    (t.intro || []).map((p) => h('p', { class: 'help-text' }, rich(p))),
    rows(rowsOf(t)),
  ];

  const renderNav = () => {
    nav.replaceChildren(...GROUPS.map((g) => h('div', { class: 'help-group' },
      h('div', { class: 'help-group-title' }, g),
      TOPICS.filter((t) => t.group === g).map((t) => h('button', {
        type: 'button', class: 'help-topic' + (t.id === current && !find.value.trim() ? ' active' : ''), 'data-topic': t.id,
        onclick: () => {
          find.value = '';
          select(t.id);
        },
      }, t.title)))));
  };

  function select(id) {
    const t = TOPICS.find((x) => x.id === id) || TOPICS[0];
    current = t.id;
    find.value = '';
    body.replaceChildren(...page(t).flat().filter(Boolean));
    body.scrollTop = 0;
    renderNav();
  }

  // La recherche : chaque mot, sans accents ni casse, dans le titre, l'introduction ou une ligne d'un sujet.
  function search(text) {
    const words = plain(text).split(/\s+/).filter(Boolean);
    if (!words.length) {
      select(current || TOPICS[0].id);
      return;
    }
    const hit = (s) => words.every((w) => plain(s).includes(w));
    const found = [];
    for (const t of TOPICS) {
      const paragraphs = (t.intro || []).filter(hit);
      const lines = rowsOf(t).filter(([k, v]) => hit(k + ' ' + v));
      if (hit(t.title) && !paragraphs.length && !lines.length) found.push({ t, paragraphs: (t.intro || []).slice(0, 1), lines: [] });
      else if (paragraphs.length || lines.length) found.push({ t, paragraphs, lines });
    }
    body.replaceChildren(
      h('h2', { class: 'help-title' }, found.length ? `Recherche : ${found.length === 1 ? '1 sujet' : found.length + ' sujets'}` : 'Rien ne correspond à cette recherche.'),
      ...found.map(({ t, paragraphs, lines }) => h('section', { class: 'help-found' },
        h('button', { type: 'button', class: 'link help-found-title', onclick: () => select(t.id) }, `${t.group} › ${t.title}`),
        paragraphs.map((p) => h('p', { class: 'help-text' }, rich(p))),
        rows(lines))));
    body.scrollTop = 0;
    renderNav();
  }

  const onKey = (e) => {
    if (e.key === 'Escape') {
      e.stopPropagation();
      close();
    }
  };
  function close() {
    back.remove();
    document.removeEventListener('keydown', onKey, true);
    open = null;
  }
  find.addEventListener('input', () => search(find.value));
  back.addEventListener('pointerdown', (e) => {
    if (e.target === back) close();
  });
  document.addEventListener('keydown', onKey, true);
  (document.getElementById('overlays') || document.body).append(back);
  open = { select, search, close };
  select(topic || TOPICS[0].id);
  find.focus();
}

// Le bouton « ? » d'une vue : il ouvre l'aide au sujet topic. label dit ce qu'il explique, au survol.
export function helpButton(topic, label) {
  return h('button', {
    type: 'button', class: 'help-q', 'data-help': topic, title: `Aide : ${label}`, 'aria-label': `Aide : ${label}`,
    onclick: (e) => {
      e.preventDefault();
      e.stopPropagation();
      showHelp(topic);
    },
  }, '?');
}
