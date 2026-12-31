# Filaire — les options d'un projet et le programme cible d'une DLL : ce qui a été demandé, ce qui est décidé, ce qui est fait

Tenu depuis le 30 décembre 2026. Ce document dit ce que l'utilisateur a demandé, avec ses mots, ce que fait son
application CPM, qu'il donne en modèle, ce qui en a été repris, ce qui a été choisi sans lui et ce qui reste ouvert.
Comment c'est fait : `docs/architecture.md` § 4 (« Options d'un projet »), § 7 (« Avec les options du projet », « Programme
cible ») et § 9 (« Options du projet »). Ce que voit l'utilisateur : `README.md`, « Options du projet ».

## Où on en est

| Lot | Version | Livré |
| --- | --- | --- |
| La page « Options du projet », le menu du projet, le programme cible d'une DLL | après la 0.62.0, sans numéro encore | 30 décembre, pull request 35 |
| Un projet en 32 ou en 64 bits | de même | 31 décembre |

## Ce qu'il a écrit

**30 décembre, 17 h 04** (temps universel) — un message du chat de son projet Claude, avec dix pièces jointes : neuf
captures et le code de CPM. Il demande beaucoup de choses à la fois ; chacune a son chantier. Les deux passages qui
concernent celui-ci :

> […] j'ai d'ailleurs de nombreux outils qui pourrait être interessant à intégrer et un menu projet qui pourrait être
> interessant d'analyser pour améliorer le notre, comme par exemple les différentes options de build d'un projet. […]

> […] Il faudrait également pouvoir définir que lorsque l'on fait un projet dll on puisse définir une programme cible avec
> des lignes commandes (comme dans CPM)

Lu ainsi :

| Ses mots | Ce qui est fait |
| --- | --- |
| « un menu projet qui pourrait être interessant d'analyser pour améliorer le notre » | le menu du projet est regroupé, et gagne « Exécuter », « Nettoyer » et « Ajouter » |
| « les différentes options de build d'un projet » | une page « Options du projet », sept rubriques, enregistrée dans `project.json` |
| « lorsque l'on fait un projet dll on puisse définir une programme cible avec des lignes commandes » | un programme cible, ses arguments, son dossier de travail, ses variables d'environnement ; « Exécuter » compile la DLL puis le lance |

**31 décembre, 0 h 16** (temps universel) — à la question « Produire aussi des DLL et des programmes 32 bits, comme CPM ? », posée
la veille, il a répondu en choisissant :

> Oui, 32 ou 64 bits, au choix du projet

Ce choix disait : « J'ajoute ce choix aux options du projet, dans une PR à part. Il faudra un second compilateur, un MinGW 32 bits :
Filaire prendra celui de CPM s'il est sur votre PC. »

## Ce que fait CPM

Lu dans le code de la version 0.2.71 et sur sa capture « C/C++ Build Settings ». CPM est une extension de VS Code : elle
range, compile et lance des projets C et C++.

- **Le menu d'un projet** y range ses commandes par groupes : le choisir comme actif ; compiler, recompiler, nettoyer,
  exécuter, « Run Options… » ; ajouter un dossier, un fichier existant, un nouveau fichier ; « Project Build Settings… ».
- **L'écran des réglages** : des rubriques à gauche, avec une recherche, et la configuration que l'on règle, une à la fois ;
  en tête, l'état du projet sur des cartes, et les boutons « Build », « Rebuild », « Clean », « Run » ; en bas, « Save
  settings » ; « Import… » et « Export… ».
- **Quatre configurations** : Debug et Release, en 32 et en 64 bits.
- **Ce qu'on y règle** : la sorte de ce qui est produit, son dossier, son icône, le compilateur, les définitions, les dossiers
  d'en-têtes et de bibliothèques, les bibliothèques, les options ajoutées, des commandes avant et après la compilation, un
  dossier où copier une DLL, les projets à compiler d'abord.
- **Une DLL** y a un programme cible (« External executable for DLL debugging ») : « Run » le lance, avec sa ligne de commande, son dossier de travail
  et ses variables d'environnement.

Repris : tout ce qui précède, sauf les projets à compiler d'abord, l'import et l'export (« Ce qui attend », plus bas). Le 32
bits est une option du projet, et non une configuration de plus ; son compilateur se trouve, il ne se règle pas. Laissé de côté,
parce que ce n'est pas le sujet de ce lot : la compilation à distance sous Linux, les paquets, les outils de communication, les
réglages de la complétion, SDL. L'explorateur de bibliothèques et l'éditeur textuel sont au chantier des projets textuels.

## Ce qui est fait

- **La page « Options du projet »** (clic droit sur le projet, menu « Projet », ou Alt+Entrée), dans un onglet : vue
  d'ensemble, sortie, exécution, compilateur, liaison, étapes, lignes de commande. Une recherche trouve un réglage par son
  nom ou par l'option du compilateur qu'on connaît (`-Wall`, `argv`). Un réglage s'enregistre dès qu'on le quitte, ou qu'on
  presse F5 ; refusé, il reste dans son champ avec la raison.
- **Partout, Débogage, Optimisé.** Une définition, une bibliothèque, une option ajoutée dit pour quel mode elle vaut.
  L'optimisation et les symboles se choisissent côte à côte pour les deux modes.
- **Le programme cible d'une DLL** : un fichier, ou un programme du PATH (`python`). « Exécuter » compile la DLL, puis le
  lance avec sa ligne de commande. Il trouve la DLL sans qu'on la copie : son dossier passe en tête du PATH ; ou on demande
  de la copier à côté de lui. `%FILAIRE_SORTIE%` est le chemin de la DLL. Un programme 32 bits qui chargerait une DLL 64
  bits, une autre DLL du même nom déjà posée à côté de lui, un script qui n'est pas un programme : cela se dit avant.
- **32 ou 64 bits** (« Architecture », rubrique « Sortie »). Une DLL ne se charge que dans un programme de la même architecture : le
  projet dit la sienne ; d'office, c'est celle du compilateur choisi. Pour l'autre, Filaire prend un second compilateur, qu'il
  trouve à côté du premier, dans le PATH, ou là où s'installent MinGW, MSYS2, TDM-GCC et les outils de Qt ; la page dit lequel,
  ou, s'il n'y en a pas, où en déplier un. Un programme cible, ou une DLL que le projet appelle, de l'autre architecture
  s'annonce, avec un bouton qui y met le projet. Les calculs donnent les mêmes nombres dans les deux.
- **La ligne de commande d'un programme**, elle aussi, est dans le projet : le champ « Arguments » de la console et celui
  de la page sont le même.
- **Des étapes** avant et après la compilation, dans le dossier du projet ; la première qui échoue arrête tout.
- **Ce qui est produit** : son nom, un dossier où le copier, des fichiers à poser à côté ; sous Windows, son icône, sa
  version, sa console affichée ou cachée.
- **Nettoyer** retire de `build` ce que les compilations y ont mis, et garde le reste en le nommant.
- **Les lignes de commande** se lisent et se copient, dans l'un et l'autre mode.
- **En ligne de commande** : `filaire build` et `filaire run` suivent ces options ; `filaire clean <projet>`.

## Ce qui a été choisi sans lui, et qu'il peut défaire

- **Pas de bouton « Enregistrer ».** CPM en a un ; ici un réglage s'enregistre dès qu'on le quitte, comme dans la fenêtre
  « Paramètres » et dans les pages des macros et des types. Elle le dit en tête : « Enregistré ».
- **Les deux modes sur la même page.** CPM règle une configuration à la fois ; ici chaque ligne dit pour quel mode elle vaut,
  et rien n'est à redire deux fois.
- **Dans `project.json`, et nulle part ailleurs.** Le projet se donne avec ses options, et `filaire build` les suit. Un
  projet qui en a passe au format 3 : une version plus ancienne de Filaire, qui les ignore, le signale. Un projet qui n'en a
  pas ne change pas d'un octet, et se compile avec les mêmes lignes de commande qu'avant.
- **Les arguments d'exécution aussi** : ils étaient dans le navigateur, sur ce poste. Ceux qui y sont encore servent tant
  qu'on n'en écrit pas d'autres.
- **Deux modes seulement**, ceux de la case « Débogage » : pas de configuration libre. L'architecture est celle du projet, dans les
  deux.
- **Le compilateur 32 bits ne se choisit pas** : le plus récent de ceux que le poste a est pris, et la page le nomme. La variable
  d'environnement `FILAIRE_GXX32` en impose un autre.
- **« Exécuter » sur une DLL sans programme cible** compile, puis dit où en donner un ; il n'ouvre pas de question.
- **Les avertissements demandés ne visent pas le code de Filaire** : `-Wconversion` ne regarde que ce que l'utilisateur a
  écrit, et le runtime recopié n'en reçoit aucun.
- **« Nettoyer » ne touche qu'à ce que Filaire a écrit** : un fichier posé là à la main reste, et son nom est dit.
- **« Norme du C++ » a quitté le menu du projet** pour la page. Le C++23 s'y ajoute ; un projet textuel descend au C++11, et
  choisit aussi sa norme du C.

## Ce qui attend

- **Des projets compilés d'abord** : une DLL dont dépend un programme du même workspace, et le programme cible pris dans un
  autre projet du workspace au lieu d'un fichier.
- **Une console à part** pour un programme cible qui dessine la sienne.
- **Donner les options d'un projet à un autre** : exporter, importer.
- **Les deux architectures d'un coup** : la même DLL en 32 et en 64 bits, d'une seule commande.

## Vérifié, et pas vérifié

- **Sous Linux** (g++ 13.3) : tout, de la page au programme cible. Les 57 exemples donnent le même code et les mêmes lignes de
  commande qu'avant, à ce que d'autres branches y ont changé près.
- **Sous Windows, par Wine et un MinGW-w64 croisé** : un programme cible et sa DLL, l'icône et la version lues dans le fichier
  produit, la console cachée, les étapes.
- **En 32 bits, le 31 décembre** : sous Linux, avec `g++-multilib` ; sous Wine, avec un MinGW-w64 croisé, puis avec les deux
  archives de WinLibs dépliées côte à côte, g++ 16.1 en 64 et en 32 bits, la version de son compilateur. Une DLL, son icône, sa
  version et le programme cible qui la charge ; une DLL de fournisseur appelée par un programme, ses fonctions `stdcall`
  comprises ; les exemples, qui donnent les mêmes nombres qu'en 64 bits.
- **Jamais essayé** : MSVC (ses lignes de commande sont écrites et relues, pas exécutées ; en 32 bits, `vcvars32.bat`), le vrai
  Windows, le PC ARM64.
