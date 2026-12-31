# Filaire

Outil de programmation visuelle à la manière de LabVIEW : on dessine des diagrammes de blocs reliés par des fils,
Filaire en génère du C++17, le compile et produit un exécutable natif. Rien n'est interprété.
Un seul utilisateur, qui compile et essaie sous Windows (MinGW-w64, g++ 16.1 ; un PC ARM64 et un PC Intel).

**Tout est en français** : l'interface, l'aide, les messages, la documentation, les commentaires, les noms des essais.
On s'adresse à l'utilisateur au « vous ». Il lit souvent sur son téléphone : réponses courtes, la conclusion d'abord.

Avant un travail de fond, lire `docs/etat.md` (où en est le projet, ce qui a tourné et où) et
`docs/feuille-de-route.md` (les lots à venir, leur contenu, ce qui reste à lui demander).

## Le dépôt

| Dossier | Contenu |
| --- | --- |
| `src/` | le cœur, C++17 sans dépendance : modèle, analyse, génération du C++, compilation, serveur local |
| `web/` | l'éditeur : JavaScript en modules, SVG, sans framework ni étape de build ; et deux scripts ordinaires, `web/js/filaire.js`, que les programmes à vue web servent à leur page, et `web/js/previewbridge.js`, que l'aperçu d'une vue lui sert à sa place |
| `resources/` | le runtime copié dans chaque programme généré (`fl_*.h`, `*_transport.cpp`), le catalogue des blocs et la table des éléments d'une IHM (`ihm.elements.json`) |
| `examples/` | 62 projets d'exemple, copiés dans tout workspace neuf |
| `tests/` | 263 suites pytest, leurs bancs C++ (`banc_*.cpp`), leurs faux (`faux_*.py`, `winstub/`) |
| `tiers/` | SDL3 (compilée pour MinGW-w64) et Dear ImGui (en sources) : la fenêtre de bureau d'une vue dessinée, et elle seule ; livré à côté de l'outil (`tiers/LISEZ-MOI.md`) |
| `tools/` | vérifier et empaqueter une version (`tools/README.md`) |
| `docs/` | l'architecture, l'état, la feuille de route, les vérifications, les captures du README |
| `workspace/` | **les projets de l'utilisateur : n'y rien écraser, n'y rien supprimer** |
| `out/` | l'outil compilé pour les essais (`out/filaire`) ; n'est pas versionné |

`src/embedded_assets.cpp` est généré : il embarque `web/`, `resources/` et `examples/` dans l'outil ; pas `tiers/`.

## Compiler, lancer

- Windows : `build.bat` (MinGW-w64) donne `filaire.exe` et `filaire-console.exe` ; `build_msvc.bat` existe, jamais essayé.
- Linux : `./build.sh` donne `./filaire` ; pour les essais, `tools/construire.sh` donne `out/filaire` (CMake, incrémental).
- `filaire` ouvre l'éditeur. Sous-commandes : `check`, `gen`, `build`, `run`, `clean`, `diagnose`, `toolchains`, `embed`, `serve`,
  `--help`, `--version`. Options de `gen`, `build`, `run` : `--face <VI>` (un VI exécuté seul), `--sans-ihm`,
  `--sortie exe|dll|lib` (un programme, une DLL, une bibliothèque statique) et `--bits 32|64`, à la place de ce que dit le projet.
- **Pendant le travail, lancer avec `--dev <racine>`** juste après la sous-commande (`filaire serve --dev . …`) :
  l'outil relit `web/` et `resources/` sur le disque, sans recompiler.
- **Avant de livrer** : `filaire embed . src/embedded_assets.cpp` puis recompiler (`tools/construire.sh --embarquer`) ;
  `tests/test_embedded.py` vérifie que c'est fait.

## Essayer

Les essais sont écrits pour Linux : sous Windows, passer par WSL ou par une session cloud. Seuls ceux du débogage ont été
joués sur un vrai Windows, par `tests/natif.py`. `tools/installer-dependances.sh --verifier` dit ce que la machine a.

```
python3 -m pytest tests/test_ihm.py -q          # une suite : de 1 s à 6 min
tools/controles.sh                              # avertissements, contrôles statiques, ESLint, node, MinGW : quelques minutes
tools/verifier.sh                               # la chaîne complète : 5 h sur deux cœurs, à lancer détaché
```

- Les essais prennent `out/filaire` (ou `FILAIRE=<exécutable>`) et le lancent avec `--dev` (`FILAIRE_DEV=0` : ressources
  embarquées). Sans Chromium de Playwright : `FILAIRE_CHROMIUM=<chrome>`.
- Jouer les suites de ce qu'on touche, pas tout : une passe complète dure plus de deux heures.
- La fenêtre de bureau d'une vue (`tests/test_vue_bureau.py`) : ce qui compile demande la SDL3 du poste
  (`bash tools/construire-sdl.sh`, une fois, deux minutes) ; ce qui s'affiche, `Xvfb`, `openbox` et `xdotool`. Sans eux,
  ces essais sont sautés, et le disent.
- **Ne rien lancer d'autre pendant une passe, et ne pas modifier un arbre pendant qu'une suite y tourne** :
  bien des essais mesurent des délais. La chaîne travaille sur une copie figée pour cette raison.
- `node --check` ne voit pas les fautes des modules de l'éditeur : c'est ESLint qui tranche
  (`eslint --no-config-lookup -c tools/eslint.config.mjs web/js/*.js`).
- Un échec isolé d'une suite `test_ui_*` : le rejouer en boucle et comprendre avant d'y ajouter une attente.
  Souvent l'essai lit trop tôt ; parfois c'est un vrai défaut (la complétion, 0.62 : `docs/architecture.md` § 12).

## Les règles de la maison

- **Les fichiers de l'utilisateur.** `workspace/`, `Boite_a_idee.txt` et `Améliorations.txt` sont à lui : ne pas les
  modifier. Rien de `Boite_a_idee.txt` n'entre dans la feuille de route sans qu'il le demande.
- **Git est à lui.** Ne valider (commit), ne pousser, ne changer de branche que s'il le demande.
- **Dire ce qui est vérifié et ce qui ne l'est pas.** Rien n'est « fait » sans avoir été exécuté. Ce qui ne peut pas
  s'essayer ici (Edge, MSVC, un vrai matériel, Windows quand on est sous Linux) se dit tel quel à la livraison.
- **Avant un lot** : dire en quelques lignes ce qu'on a compris et ce qu'on va faire ; poser les questions qui
  changent ce qu'on construit. Il répond vite, et corrige volontiers.
- **Ses messages se citent mot pour mot**, avec leur date, dans `docs/` : c'est ainsi que se garde ce qu'il a demandé.
- **Aucune dépendance** : ni bibliothèque C++ tierce, ni paquet npm dans l'éditeur. Le programme généré tient en un exe.
  Une exception, que l'utilisateur a admise le 27 décembre : SDL3 et Dear ImGui (`tiers/`), pour la fenêtre de bureau d'une
  vue dessinée et pour elle seule — ni l'outil, ni un autre programme généré n'en dépendent.
- **C++17** partout ; g++, clang++ et MSVC doivent tous compiler le code généré. Zéro avertissement
  (`-Wall -Wextra -Wpedantic -Wshadow`).
- **Chaque branche Windows a son essai**, contre un faux Windows (`tests/winstub`) à défaut d'un vrai.
- **Pas de logo de marque** dans l'interface, les exemples ou les captures.

## Modifier sans casser

- **`resources/core.blocks.json`** (535 blocs) : remplacements exacts, jamais de `json.dump` — sa mise en page est faite
  à la main. De même pour les gros documents : `tools/patchlib.py` (un ancien texte présent exactement une fois).
- **Le format des VI** (`kViFormat`, `src/model.cpp`, aujourd'hui 57) : un VI ne prend un format récent que s'il se sert
  de la nouveauté (`Vi::format()`). Le monter : la procédure est dans `.claude/skills/format-vi/SKILL.md`.
- **`README.md` et `docs/architecture.md`** ont un paragraphe par ligne, parfois de plusieurs milliers de caractères :
  y chercher avec `grep -n`, et lire un passage avec `fold -s -w 200 <fichier> | sed -n 'A,Bp'` ou `cut -c`.
  Les outils qui lisent ligne à ligne coupent les lignes longues.
- **Le C++ du runtime** (`resources/`) est compilé chez l'utilisateur avec ses macros Windows : écrire `(std::min)` et
  `(std::max)`, éviter les noms que `tests/winstub/macros_hostiles.h` interdit (`small`, `near`, `far`…).
- **Un fil ne se détache que derrière sa porte** : `fl::ihm::launchDetached` (runtime), `flrt::link_detail::launch_detached`
  (`fl_link.h`), `fl::launchDetached` (outil) — jamais `std::thread(f).detach()`, que les fils de MinGW-w64 font payer
  (`docs/architecture.md` § 8, « Un fil par requête »). `tests/test_fenetre.py` le refuse.
- **Ce que chaque fil d'exécution a à lui passe par `flrt::per_thread<T>()`** (`resources/fl_runtime.h`), jamais par un
  `thread_local` dont le type a un destructeur : MinGW-w64 rend sa mémoire, puis le détruit, et le programme plante ou se
  bloque (`docs/architecture.md` § 6, « Ce que chaque fil a à lui »). `tests/test_fenetre.py` le refuse aussi.
- **Une interface de Windows (COM) se déclare hors de tout espace de noms anonyme** : dedans, g++ -O2 voit que rien ne la
  réalise et appelle dans le vide (`docs/architecture.md` § 12, « Les interfaces de Windows »). `tests/test_fenetre.py`
  compile chaque source du runtime et compte les appels perdus.
- **Une fonction du runtime d'une IHM ne garde aucun objet `static` qui ait un destructeur** : la fenêtre d'un projet textuel se
  montre encore quand `main` a fini et que le programme les détruit. Une table simple, ou `static auto& x = *new T`
  (`docs/architecture.md` § 8, « Ce que le programme détruit en finissant »). `tests/test_ihm_textuelle.py` et
  `tests/test_vue_bureau_textuel.py` le lisent dans l'exécutable.
- **Les couleurs de l'éditeur** : `web/style.css` a deux palettes, `:root` (clair) et `:root[data-theme="dark"]` (sombre).
  Une règle prend une variable, jamais une couleur écrite ; une variable nouvelle a sa valeur dans les deux. Pas de
  `@media (prefers-color-scheme)` : la fenêtre d'un programme charge la même feuille et reste claire, sauf celle d'une
  vue web qui demande un thème.
  `tests/test_ui_interface.py` le refuse (`tests/test_vue_dessinee.py` pour `web/vue.css`) ; un écran nouveau se regarde
  dans les deux thèmes.
- **La fenêtre de bureau d'une vue** (`resources/desktop_transport.cpp`) redessine ce que dessine la page d'une vue
  (`web/js/viewsheet.js`, `web/vue.css`) : une forme, une clé ou une couleur de plus se dit des deux côtés, et dans
  `kDesktopKinds` (`src/view.cpp`) quand la fenêtre la dessine ; `tests/test_vue_bureau.py` tient les listes et la palette
  d'accord. D'ici là elle montre la forme que la table nomme (`fallback`, `resources/ihm.elements.json`), et l'outil
  avertit ; un réglage qu'elle ne dessine pas encore sur une forme qu'elle dessine se dit dans `desktopSkips`.
  La marche à suivre : `docs/architecture.md` § 8, « Apprendre une forme à la fenêtre de bureau ».
- **Les essais de l'éditeur** (Playwright) : attendre ce qu'on lit (`expect(...)`), et lire en une fois ce qui va
  ensemble (`page.evaluate`) — la fiche est redessinée de façon différée, un graphe se dessine à l'image suivante.
- **Les essais de fautes** (`FAUTES`, dans `tests/test_*_transport.py`) changent un texte de la source et attendent
  qu'un essai le voie : l'ancre doit s'y trouver exactement une fois. Les retoucher avec la source.

## Livrer une version

Le détail est dans `.claude/skills/livrer/SKILL.md`. En bref : le numéro (`src/util.cpp`, `CMakeLists.txt`) ;
`README.md` (« Ce que fait la version », « Limites », feuille de route) ; `docs/architecture.md` (ce qui change,
les lignes des essais au § 10, « Ce que la version a tranché » au § 12) ; `docs/etat.md` ; ré-embarquer ;
`tools/verifier.sh` ; le paragraphe de `docs/verifications.md` ; `tools/paquet.py`.

## Où lire

| Question | Document |
| --- | --- |
| Où en est-on, qu'est-ce qui a vraiment tourné ? | `docs/etat.md` |
| Que fait-on ensuite ? | `docs/feuille-de-route.md` |
| Comment est fait tel module ? | `docs/architecture.md` (§ 3 le cœur, § 4 les formats, § 6 la génération, § 9 l'éditeur) |
| Pourquoi tel choix ? | `docs/architecture.md` § 12, « Ce que la 0.xx a tranché » |
| Qu'a demandé l'utilisateur pour la face-avant, pour la vue web, pour la fenêtre de bureau ? | `docs/face-avant.md` |
| Déboguer sur le diagramme : ce qu'il a demandé, ce qui est décidé, ce qui ne se débogue pas ? | `docs/debogage.md` |
| Comment est faite la fenêtre de bureau d'une vue, d'où viennent ses bibliothèques ? | `docs/architecture.md` § 7 et § 8, « La fenêtre de bureau » ; `tiers/LISEZ-MOI.md` |
| Qu'a-t-il demandé et choisi pour les projets sans diagramme, l'éditeur de code, les bibliothèques ? | `docs/code-textuel.md` |
| Qu'a-t-il demandé et choisi pour l'interface de l'éditeur (thème, menus, paramètres) ? | `docs/interface.md` |
| Qu'a-t-il demandé pour les options d'un projet et le programme cible d'une DLL ? | `docs/options-projet.md` |
| Que voit l'utilisateur ? | `README.md`, le mode d'emploi |
| Comment vérifier, empaqueter ? | `tools/README.md` |
