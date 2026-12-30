# Filaire — déboguer sur le diagramme : ce qui a été demandé, ce qui est décidé, ce qui est fait

Tenu depuis le 30 décembre 2026, quand l'utilisateur a demandé « du debug à la façon de labview ».
Ce document dit ce qu'il a demandé, avec ses mots, ce qui lui a été annoncé, ce qui est décidé et pourquoi, comment c'est
fait, ce qui est vérifié, et ce qui reste. Le mode d'emploi est dans `README.md`, « Déboguer sur le diagramme », et dans
l'aide de l'éditeur, « Débogage ».

## Où on en est

| Lot | Version | Livré |
| --- | --- | --- |
| Points d'arrêt, pas à pas, sondes, valeur au survol, onglet « Débogage » ; une DLL dans son programme cible | après la 0.62.0, sans numéro encore | 30 décembre, pull request 34 |
| La lampe, les points d'arrêt à condition, l'historique d'une sonde, la pause sur une erreur | — | annoncé, pas commencé |
| Le pas à pas dans du C++ écrit à la main (gdb) | — | à lui demander |

## Ce qu'il a écrit

**30 décembre, 17 h 04** (temps universel) — le début d'un long message, que six chantiers se partagent. Ce qui touche au
débogage, mot pour mot :

> Ok très bien on a bien avancé, maintenant il serait bien de faire un point sur ce qui ils restent à faire et améliorer.
> Déja il faudrait ajouter la possibilité de faire du debug à la façon de labview ou l'on peut poser un breakpoint sur un
> fil ou une structure pour faire du debug, mettre une sonde ou passer la souris sur un fil pour analyser la variable etc...

Le même message demande, pour toute l'interface, moins de texte à l'écran (« simplifier avec quelques mots clés si nécéssaire
et rajouter un "?" d'aide ») et des boutons rangés avec ceux qui leur ressemblent. L'onglet et la barre du débogage suivent.

Lu ainsi :

| Ses mots | Ce qui est fait |
| --- | --- |
| « poser un breakpoint sur un fil ou une structure » | un point d'arrêt sur un fil, une structure, ou n'importe quel bloc : clic droit, ou F9 |
| « mettre une sonde » | « Poser une sonde », au clic droit sur un fil : sa dernière valeur reste affichée, sur la feuille et dans l'onglet « Débogage » |
| « passer la souris sur un fil pour analyser la variable » | une bulle : le nom, le type, la dernière valeur du fil |
| « à la façon de labview », « etc... » | le bloc où l'on est est montré ; pause, continuer, bloc suivant, entrer dans un sous-VI, en sortir ; la pile des appels ; les dernières valeurs restent quand le programme a fini |

## Ce qui lui a été annoncé

Le même jour, avant de commencer : un programme compilé avec « Débogage » s'arrête et dit ses valeurs lui-même, sans autre
outil à installer ; les points d'arrêt se posent et se retirent pendant qu'il tourne, sans recompiler ; cela vaut aussi pour
un VI exécuté seul depuis sa face-avant, et pour un programme à fenêtre. Un second lot : la « lampe » de LabVIEW, les points
d'arrêt à condition, l'historique d'une sonde. Le pas à pas dans du C++ écrit à la main demande gdb : un lot à part.

## Ce qui est décidé, et pourquoi

Ces numéros sont propres à ce document.

1. **Le programme se débogue lui-même ; ni gdb, ni symboles.** « Débogage » fait écrire au générateur, devant chaque bloc et
   chaque fil, un appel à `resources/fl_debug.h`. Un débogueur de C++ montrerait des lignes et des variables, pas des blocs
   et des fils ; il faudrait l'installer, et il n'est pas le même avec g++, clang++ et MSVC. Ici, rien à installer, et la
   même chose partout où le code généré se compile.
2. **Le code garde ses lignes.** Ce qui est ajouté s'écrit au début d'une ligne qui existe, jamais sur une ligne à lui :
   l'onglet « Code C++ », une erreur du compilateur, un autre débogueur montrent la même ligne avec et sans « Débogage ».
3. **Sans « Débogage », rien ne change** : ni un appel, ni un fichier de plus. Compilé avec, et lancé hors de Filaire, le
   programme n'ouvre pas de serveur et n'écrit rien ; il est seulement plus lent (voir « Ce que cela coûte »).
4. **L'outil parle au programme par un serveur local**, sur 127.0.0.1, un port choisi par le système et un jeton neuf à chaque
   lancement, comme pour la face-avant d'un VI. Le dossier de l'exécution, donné par la variable `FILAIRE_DEBUG`, porte le
   jeton et les points d'arrêt à l'aller, le port et les dernières valeurs au retour. La variable est retirée de
   l'environnement dès qu'elle est lue : un programme que celui-ci lance n'est pas débogué à sa place.
5. **Un arrêt arrête tout.** Les autres tâches s'arrêtent à leur prochain bloc : ce qu'on lit ne change pas pendant qu'on le
   lit. Une tâche qui attend dans un bloc (un délai, une réponse) finit ce bloc d'abord ; l'onglet la dit « dans un bloc ».
   Un pas conduit la tâche où l'on est ; les autres tournent le temps de ce pas.
6. **Avant un bloc, après un fil.** Sur un bloc, l'arrêt vient avant qu'il s'exécute : ses entrées se lisent. Sur un fil,
   dès qu'une valeur y passe : elle se lit. Sur une structure, avant d'y entrer.
7. **Un pas est un bloc qui fait quelque chose.** Une constante, la lecture d'une variable n'en sont pas : le pas à pas passe
   dessus. Un point d'arrêt sur une lecture de variable arrête quand même ; une constante, un commentaire n'en prennent pas.
8. **Un fil se nomme par la broche d'où il part.** Tous les fils partis d'une même broche portent la même valeur : ils
   partagent leur point d'arrêt et leur sonde, et l'arrêt les montre tous.
9. **La valeur gardée est une copie bornée**, prise au passage : 256 éléments d'un tableau, 1 000 sous une sonde, avec la
   taille entière. Un tableau modifié ensuite sur place garde ici la valeur qu'il avait dans ce fil. Un grand tableau qui
   passe à chaque tour ne ralentit pas le programme au-delà de cette copie.
10. **Une valeur d'avant se dit.** Arrêté dans un tour d'une boucle, un fil qui n'a encore rien reçu dans ce tour montre celle
    d'un tour précédent, en pâle, et la bulle le dit ; de même pour l'appel précédent d'un sous-VI. **Chaque tour d'une boucle
    parallèle, chaque tâche a ses valeurs** : on lit celles de ce qu'on a choisi dans l'onglet, sous la souris comme sous une
    sonde. Après la boucle restent celles du dernier tour.
11. **Les points d'arrêt sont à la personne, pas au projet.** Ils sont dans `build/debug/reperes.json`, que git ne suit pas ;
    un VI renommé garde les siens, un bloc supprimé perd les siens quand le VI s'enregistre (jusque-là, annuler les rend).
    Posé pendant que le programme se compile, ou juste avant F5, un point d'arrêt vaut pour ce programme-là.
12. **Le premier point d'arrêt coche « Débogage »**, et un avis le dit : sans cela, le geste n'aurait pas d'effet.
13. **Une erreur que rien n'attrape montre d'où elle part** : à la fin du programme, le VI s'ouvre sur le bloc, en rouge. Sortie
    d'une tâche ou d'une boucle parallèle, relancée par une gestion d'erreur ou après « Dans tous les cas », elle a traversé
    d'autres blocs, qui l'attendaient : c'est toujours le premier qui est montré.
14. **Les touches sont celles de Visual Studio et de VS Code** : F9, F10, F11, Maj+F11 ; F5 continue. F8 met en pause ou
    continue ; tant qu'une pause demandée n'est pas arrivée, dans un bloc qui dure, F8 y renonce.
15. **Aucun format ne change** : ni celui des VI, ni celui des projets.
16. **Les dernières valeurs survivent au programme**, même s'il finit mal : arrêté par « Arrêter », sa fenêtre fermée pendant
    une pause, tué. Les valeurs gardées sont alors celles de cet arrêt. Un plantage en pleine course n'en laisse pas.
17. **La page rechargée retrouve le programme arrêté.** Sans cela, il attendrait sans que rien puisse le faire continuer.
18. **Une DLL se débogue dans son programme cible**, celui que nomment les options du projet : F5 la compile, puis le lance, et
    ses appels s'arrêtent dans les VI. Il peut travailler longtemps avant le premier : l'onglet dit qu'il n'en a appelé aucun.
19. **On ne suit que le projet que l'on débogue.** Un programme cible fait lui aussi avec Filaire et compilé avec « Débogage » ne
    s'arrête pas dans ses propres VI, et ne prend pas la place de la DLL. De plusieurs programmes qui la chargent — un lanceur et ce
    qu'il lance —, le premier à l'appeler est suivi ; les autres vont jusqu'au bout.
20. **Les options de compilation du projet valent pour le code du débogage.** Il se compile une fois pour tous les projets du
    poste, ce qui évite de l'attendre ; mais une option peut changer la forme des objets que ce code et celui des VI se
    passent (`-D_GLIBCXX_DEBUG`). Un projet qui en a à lui le compile donc avec les siennes.
21. **« Nettoyer » garde les points d'arrêt et les sondes**, et retire ce que les programmes débogués ont laissé à côté.
22. **Un projet sans diagramme n'a pas l'onglet « Débogage »**, et ses commandes sont grisées : rien n'y arrêterait le programme.

## Ce que cela coûte

Une boucle de trois millions de tours, qui appelle un sous-VI à chaque tour (g++ 13.3, Linux, le 30 décembre) :

| Compilé | Lancé | Durée |
| --- | --- | --- |
| sans « Débogage », -O2 | à la main | 0,005 s |
| avec « Débogage » | à la main | 0,17 s |
| avec « Débogage » | par Filaire, qui le suit | 2,0 s |

C'est le pire cas : des blocs qui ne font presque rien, et un appel de sous-VI par tour, soit moins d'une microseconde par
tour. Un programme qui mesure, attend ou affiche ne s'en ressent pas. Pour mesurer une vitesse, décocher « Débogage ».

## Ce qui ne se débogue pas

- L'intérieur d'un nœud de code C++, d'un bloc écrit en C++, d'une bibliothèque : ils s'exécutent d'un bloc. Leurs sorties se
  lisent sur leurs fils.
- Un programme compilé sans « Débogage » : l'éditeur le dit quand on y pose un point d'arrêt.
- La valeur d'une référence (un fichier, une liaison, un objet) : la bulle dit ce qu'elle désigne, pas ce qu'il y a derrière.
- Un projet C/C++ sans diagramme, et le programme cible d'une DLL hors des VI qu'il en appelle : il faudrait gdb. L'éditeur de
  code sait déjà porter une marque par ligne dans sa marge (`onMark`, `web/js/codeview.js`).
- Une valeur ne se change pas pendant un arrêt.
- Le temps ne s'arrête pas avec le programme : un délai, l'échéance d'une réponse courent toujours.

## Comment c'est fait

Le détail est dans `docs/architecture.md` : § 6, « Le débogage sur le diagramme », pour le code généré et le runtime ; § 8 pour
les routes de l'outil ; § 9 pour l'éditeur. En bref :

| Où | Quoi |
| --- | --- |
| `src/codegen.cpp` | pose les appels, à côté du code, sans changer une ligne |
| `resources/fl_debug.h` | ce que le code généré appelle : un VI, ses appels, ses tours de boucle, ses valeurs |
| `resources/debug_transport.cpp` | l'arrêt, le pas à pas, la lecture des valeurs, le serveur local |
| `src/debugrun.*`, `src/server.cpp` | les repères d'un projet, le dossier d'une exécution, les routes `/api/debug/…` |
| `web/js/debug.js` | l'état : les repères, le programme, l'appel que l'on regarde |
| `web/js/debugsheet.js` | la feuille : les points d'arrêt, les sondes, le bloc en cours, la bulle |
| `web/js/debugpanel.js` | l'onglet, les boutons, les touches, le menu « Exécution » |
| `web/js/debugvalue.js` | une valeur, écrite pour être lue |

## Ce qui est vérifié, et ce qui ne l'est pas

**Vérifié sous Linux** (g++ 13.3, clang++ 18.1, Chromium), le 30 décembre :

- le programme, au plus près : `tests/test_debogage_transport.py`, 49 essais sur des VI écrits à la main — s'arrêter, avancer,
  lire, plusieurs tâches, d'où part une erreur, quatre fils sous TSan ;
- le code généré : les 57 exemples qui ont un diagramme et chacun de leurs VI exécuté seul gardent leurs lignes, et se compilent sans
  avertissement ; chacun des 1 937 fils de leurs diagrammes est suivi ; les suites du cœur rejouées avec tous leurs
  programmes mis en débogage se comportent de même ;
- l'outil : `tests/test_debogage.py`, 40 essais, par les demandes que fait l'éditeur ; un VI seul, un programme à fenêtre, une
  DLL dans son programme cible — un programme en C++, un autre fait avec Filaire —, une bibliothèque statique ; huit chemins
  par où une erreur sort d'un VI ;
- l'éditeur : `tests/test_ui_debogage.py`, 35 essais ; les deux thèmes, regardés ;
- une fenêtre de bureau (SDL3), sur un écran virtuel, par un script à part : elle répond pendant l'arrêt, et fermée alors, les
  valeurs restent ;
- les touches, de même, dans une vraie fenêtre de Chromium en mode application : F11 entre dans le bloc, la fenêtre ne passe
  pas en plein écran.

**Vérifié sous Wine** (MinGW-w64 croisé, GCC 13) : le banc du programme débogué, sauf TSan ; l'outil de Windows, d'un point
d'arrêt posé dans un workspace au nom accentué jusqu'à « Arrêter » ; une DLL dans son programme cible, lancé deux fois.

**Pas vérifié** : un vrai Windows ; Edge, touche F11 comprise ; MSVC ; un antivirus qui retiendrait la liaison locale entre
l'outil et le programme (c'est celle de la face-avant d'un VI, qui marche déjà ainsi).
