---
paths:
  - "resources/**"
---

# Le runtime des programmes générés

Ces fichiers sont copiés dans `build/gen` de chaque projet et compilés par le compilateur de l'utilisateur :
g++ 13 à 16, clang++, MSVC. Ils doivent passer partout, sans avertissement.

- C++17 de la bibliothèque standard, et l'API du système derrière `#if defined(_WIN32)`. Aucune dépendance — sauf
  `desktop_transport.cpp`, la fenêtre de bureau d'une vue, qui inclut SDL3 et Dear ImGui (`tiers/`) et ne se compile
  qu'avec g++ ou clang++ : l'outil refuse MSVC pour elle.
- `fl_*.h` : ce que le code généré appelle (`flrt::`), en en-têtes ; `*_transport.cpp` : ce qui parle au système
  (`fl::link`, `fl::panel`, `fl::ihm`…), compilé à part et seulement dans les projets qui s'en servent.
- Les macros de `<windows.h>` : écrire `(std::min)`, `(std::max)` ; pas d'identifiant nommé `small`, `near`, `far`,
  `min`, `max`, `interface`… (`tests/winstub/macros_hostiles.h` les définit exprès pour le voir).
- Sous Windows, les chemins et les lignes de commande passent en UTF-16 (`widen`, `CreateProcessW`, `GetCommandLineW`).
- Un fil détaché se lance par `fl::ihm::launchDetached` (ou `flrt::link_detail::launch_detached`, dans `fl_link.h`), qui ne
  le laisse commencer qu'une fois détaché ; jamais `std::thread(f).detach()` : avec les fils de MinGW-w64 d'avant
  octobre 2026, le fil créé ensuite peut ne jamais tourner (`docs/architecture.md` § 8, « Un fil par requête »).
  Un fil que l'on joint n'est pas concerné.
- Ce que chaque fil d'exécution a à lui se prend par `flrt::per_thread<T>()` (`fl_runtime.h`). Un `thread_local` n'est permis
  que sans destructeur, un nombre ou un pointeur : à la fin d'un fil, MinGW-w64 rend la mémoire de ces objets, puis les
  détruit (`docs/architecture.md` § 6, « Ce que chaque fil a à lui »).
- Une variable d'IHM qui naît (`PanelValue`, `fl_panel.h`) **s'inscrit d'abord et prend sa version ensuite**, jamais
  l'inverse : une version prise avant l'inscription peut être celle d'un état déjà rassemblé sans elle, et la page, qui ne
  redemande que ce qui a changé depuis l'état qu'elle tient, ne la reçoit plus (`docs/architecture.md` § 8 ;
  `tests/test_ihm_transport.py`, par l'option `--naissances` de son banc). De même pour tout ce qui entrerait en route
  dans la liste.
- **La fenêtre de bureau** (`desktop_transport.cpp`, `fl_desktop.h` ; `docs/architecture.md` § 8) définit ce que
  `panel_transport.h` déclare, à la place de `panel_transport.cpp` : une fonction de plus dans cet en-tête se définit dans
  les deux. Elle dessine la vue d'après `vue.json`, aux mesures et aux couleurs de la page, recopiées (`web/vue.css`,
  `web/style.css` ; `kLight`, `kDark`) : une forme, une clé ou une couleur de plus se dit des deux côtés, et
  `tests/test_vue_bureau.py` compare. La fenêtre vit sur le premier fil, le diagramme dans un fil que l'on joint. Le
  pilote de ses essais (`FILAIRE_BUREAU_SCRIPT`) est dans ce fichier : un geste nouveau y a son verbe. Ce qu'une forme
  prend de l'apparence d'un élément (`font`, `fill`, `border`…) se dit aussi dans `kLookKeys`, d'après ses `keys` de la
  table ; elle dessine par `fillOf`, `edgeOf`, `edgeWidth`, `roundOf`, `sizedOr` et `lettered`, passe chaque couleur par
  `col` — c'est `col` qui grise un élément et tait un élément invisible — et écrit par `text` ou `write`, jamais par
  `AddText` : `write` penche ou épaissit une police faute d'italique ou de gras. Une ligne a la hauteur que donne
  `normalLine`, et une lettre se pose par `footing`, jamais par l'ascendante de Dear ImGui : Windows et elle ne lisent pas
  au même endroit la hauteur d'une police (`faceMetrics`). L'échelle de l'écran est celle du `Site` de la fenêtre
  (`w.site.scale`), à lire chaque fois : elle change quand la fenêtre change d'écran, et deux fenêtres d'un programme peuvent
  avoir chacune la leur. Ce qui vaut pour une fenêtre se range dans `State`, ce qui vaut pour toutes celles du programme
  dans `Common` ; rien ne garde d'une image à l'autre une variable `static` qui ne vaudrait que pour une fenêtre. Un décor qui contient d'autres éléments
  se dit dans `holdsItems`, un décor que la souris ne traverse pas dans `coversItems`. Les gestes d'une barre de menus
  sont ceux de `wireMenu` (`web/js/sheet.js`), ceux des onglets ceux des écrans, ceux d'un tableur et d'un arbre ceux de
  `table.js` et de `tree.js`, dont les calculs sont ici sous les mêmes noms : qui change l'un change l'autre, et le
  rejoue. Une forme qui prend des lettres sans avoir de champ les demande par `wantLetters` ; une bulle d'aide se montre
  par `hint`.
- **Dans ce runtime, le fil du diagramme ne pousse jamais d'événement** (`SDL_PushEvent`) : il l'ajoute (`wake`,
  `SDL_PeepEvents`). Pousser appelle, sous le verrou de SDL, ceux qui regardent les événements — la fenêtre redessine
  depuis là quand on la tire, en lisant chaque valeur sous son verrou —, et qui réveille tient déjà le verrou d'une
  valeur : le programme se figeait (`docs/architecture.md` § 8, « La boucle »).
- Une propriété d'élément (`flrt::Property<T>`, `fl_panel.h` ; le nœud « Propriétés », format 47 des VI) est un
  emplacement de plus du registre de l'IHM, sous l'identifiant `<variable>.<clé>` ou `#<élément>.<clé>`, créé par le
  premier nœud qui la nomme. Elle ne part qu'une fois écrite par le diagramme — avant, la fenêtre garde le réglage de
  sa fiche —, `null` quand le réglage est absent, et ne se règle pas depuis la fenêtre. Ce qui lit l'état — une page,
  la fenêtre de bureau — ne prend pas ces identifiants pour des variables (`propName`, dans `web/js/sheet.js` et dans
  `desktop_transport.cpp`). `tests/test_proprietes_transport.py`.
- Les VI de rappel (`flrt::Callbacks`, au bas de `fl_events.h`) : un seul fil a le tour (`UiTurn`). « Exécuter l'IHM »
  le garde jusqu'à ce qu'il rende la main ; « Traiter les événements » le prend pour un événement à la fois, et le
  laisse à qui l'attend. Leur verrou n'est jamais tenu pendant une attente, ni pendant un VI de rappel. Une fenêtre n'a
  rien à faire de plus que les trois appels de `panel_events.h`. `tests/test_rappels_transport.py`, dont une reprise
  sous TSan.
- Les gestes sur un élément (`panel_events.h` : `listened`, `userGesture`) : une fenêtre n'annonce que ce que le
  programme attend, une fois dit ce que le geste a réglé, pour l'élément puis pour ce qui le contient, de l'intérieur
  vers le dehors, puis pour la fenêtre. Dans la fenêtre de bureau, `tellGestures` le lit à la fin de l'image : une
  forme de plus n'a rien à y faire, si la clé de ce qui y prend le clavier commence par l'ID de l'élément
  (« <ID>/saisie »). `tests/test_vue_bureau.py`.
- Un programme ne lève rien de lui-même hors des erreurs du diagramme (`flrt::Error`) ; une erreur que rien n'attrape
  finit le programme avec son code et son message.
- `core.blocks.json` : un bloc par ligne ou presque, mis en page à la main. Y ajouter ou y changer un bloc par un
  remplacement exact (`tools/patchlib.py`), jamais en relisant et réécrivant le JSON.
- Après un changement ici : les suites `tests/test_*_transport.py` concernées, puis ré-embarquer avant de livrer.
