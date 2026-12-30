# Bibliothèques tierces

Filaire n'a pas de dépendance, à une exception près : la **fenêtre de bureau** d'une vue dessinée (`docs/architecture.md` § 8, « La fenêtre de bureau »). Un programme qui la choisit ouvre sa propre fenêtre, sans navigateur : elle est ouverte par SDL3 et dessinée avec Dear ImGui, que ce dossier donne à l'outil. Ni l'outil lui-même, ni un programme sans fenêtre de bureau (console, face-avant, vue web dans la fenêtre du navigateur) n'en dépendent. L'utilisateur a accepté ces bibliothèques le 27 décembre 2026 (`docs/face-avant.md`).

Ce dossier doit rester **à côté de l'outil** (`filaire.exe`, ou `out/filaire` un cran plus bas) : il n'est pas embarqué dans l'exécutable comme `web/` et `resources/` — dix mégaoctets, qui en feraient quarante de plus dans `src/embedded_assets.cpp`. La variable d'environnement `FILAIRE_TIERS` nomme un autre dossier.

## Ce qu'il contient

| Dossier | Contenu | Version | Licence |
| --- | --- | --- | --- |
| `imgui/` | Dear ImGui en sources : le cœur, et ses deux liaisons avec SDL3 (`backends/imgui_impl_sdl3`, `backends/imgui_impl_sdlrenderer3`) | 1.93.1 | MIT (`imgui/LICENSE.txt`) |
| `sdl3/include/SDL3/` | les en-têtes de SDL3 | 3.4.22 | zlib (`sdl3/LICENSE.txt`) |
| `sdl3/mingw-x86_64/libSDL3.a` | SDL3 déjà compilée pour MinGW-w64 (64 bits), en bibliothèque statique : 4,2 Mo | 3.4.22 | zlib |
| `NOTICE.txt` | les noms, les versions et les licences des deux bibliothèques : l'outil la copie à côté de chaque programme à fenêtre de bureau, sous le nom `<programme>.licences.txt` | | |

Les fichiers de Dear ImGui sont ceux de l'étiquette `v1.93.1` de <https://github.com/ocornut/imgui>, sans retouche (vérifié à l'octet le 28 décembre 2026) ; quinze fichiers sur les deux cents du dépôt : ni exemples, ni autres liaisons. `imconfig.h` est celui d'origine : ce que Filaire retire de Dear ImGui, et les caractères de 32 bits qu'il lui demande, sont dits au compilateur (`src/tiers.cpp`, `kDefines`).

SDL3 est compilée à partir de l'archive `SDL3-3.4.22.tar.gz` de <https://github.com/libsdl-org/SDL/releases>, réduite à ce qu'une IHM demande : la fenêtre, les événements, le rendu 2D (Direct3D 11, Direct3D 9, logiciel), le presse-papiers. Ni son, ni manettes, ni capteurs, ni caméra, ni GPU. Elle est compilée sans la bibliothèque C (`SDL_LIBC=OFF`) : la même bibliothèque se lie avec un MinGW-w64 qui emploie msvcrt comme avec un autre qui emploie UCRT, avec g++ comme avec clang++. `tools/construire-sdl.sh --mingw` la refait, à l'octet près, et remet ses en-têtes.

## Ce que l'outil en fait

À la compilation d'un programme à fenêtre de bureau (`src/tiers.cpp`, `src/compile.cpp`) :

- les six sources de Dear ImGui et `resources/desktop_transport.cpp`, le runtime de la fenêtre, sont compilés **une fois par poste et par compilateur**, puis gardés dans le cache du poste : `%LOCALAPPDATA%\Filaire\Tiers` sous Windows, `~/.cache/filaire/tiers` ailleurs (`FILAIRE_CACHE_TIERS` le déplace). La première compilation prend une quinzaine de secondes de plus sur une machine de quatre cœurs sous Linux, un peu plus d'une minute sur le PC Intel de l'utilisateur, sous Windows (87 s pour le premier programme, 7 à 10 pour les suivants) ; les suivantes, rien. Une autre version de Filaire refait d'elle-même ce qui a changé ;
- l'édition de liens prend `sdl3/<cible>/libSDL3.a` : dans ce dossier, sinon dans le cache du poste (`FILAIRE_SDL` nomme une autre bibliothèque) ;
- `NOTICE.txt` est copiée à côté de l'exécutable.

Le programme tient toujours en un exe : rien de ce dossier n'est à livrer avec lui, sauf sa notice, que les deux licences demandent de joindre quand on le donne à quelqu'un.

## Les autres cibles

- **Linux** (les essais, WSL) : SDL3 n'est pas livrée compilée. `tools/construire-sdl.sh` la construit dans le cache du poste, en deux minutes (il faut `cmake` et les en-têtes de X11 : `tools/installer-dependances.sh`). Sans elle, la compilation d'un programme à fenêtre de bureau le dit, et ses essais sont sautés.
- **MSVC** : la fenêtre de bureau ne s'y compile pas encore, et l'outil le dit. La bibliothèque livrée ne sert qu'à MinGW-w64.
- **Windows sur ARM** : la bibliothèque livrée est pour x86-64 ; un programme compilé avec elle s'exécute sur un PC ARM64 par l'émulation de Windows, comme `filaire.exe` lui-même.

## Changer de version

SDL3 : le numéro et l'empreinte de l'archive dans `tools/construire-sdl.sh`, puis `tools/construire-sdl.sh --mingw` (la bibliothèque et les en-têtes) et `tools/construire-sdl.sh` (celle du poste). Dear ImGui : remplacer les quinze fichiers par ceux de la nouvelle étiquette. Dans les deux cas : les versions de `NOTICE.txt` et de ce fichier, puis `python3 -m pytest tests/test_vue_bureau.py tests/test_windows.py`. Dear ImGui change ses interfaces d'une version à l'autre : `resources/desktop_transport.cpp` est écrit pour la 1.93.
