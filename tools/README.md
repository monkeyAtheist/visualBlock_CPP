# Les outils de vérification de Filaire

Ce dossier porte ce qui sert à vérifier une version avant de la livrer.
Jusqu'à la 0.61, ces scripts vivaient hors du dépôt, sur la machine où Filaire a été écrit ;
la 0.62 les y a rangés, et c'est avec eux qu'elle a été vérifiée.

Tout est écrit pour Linux (Ubuntu 24.04 : g++ 13, clang++ 18).
Sous Windows : WSL, ou une session cloud de Claude Code.
Sous un vrai Windows, seuls les essais du débogage ont été joués, par `tests/natif.py` : un greffon de pytest qui traduit
ce que Windows ne comprend pas, et de quoi lancer des suites en morceaux, dans l'Edge du poste. D'autres suites peuvent y
passer ; aucune autre n'a été essayée. `tests/natif_fenetre.py` y ouvre la vraie fenêtre de l'éditeur et s'en sert au clavier et
à la souris de Windows : seulement quand personne n'est au poste.

## Au quotidien

| Commande | Ce qu'elle fait | Durée |
| --- | --- | --- |
| `tools/installer-dependances.sh --verifier` | dit ce que la machine a, et ce qui lui manque | 2 s |
| `tools/installer-dependances.sh` | installe le nécessaire (Ubuntu, Debian ; en administrateur) | minutes |
| `tools/construire.sh` | compile l'outil dans `out/filaire`, où les essais le cherchent | 1 à 6 min |
| `tools/construire.sh --embarquer` | régénère d'abord `src/embedded_assets.cpp` | + 1 min |
| `tools/construire-sdl.sh` | compile SDL3 pour ce poste, dans son cache : les essais de la fenêtre de bureau (`tests/test_vue_bureau.py`) lient cette bibliothèque | 2 min, une fois |
| `python3 -m pytest tests/test_xxx.py -q` | joue une suite | 1 s à 6 min |
| `tools/controles.sh` | compilation sans avertissement, contrôles statiques, ESLint, node, MinGW | 3 à 10 min |
| `tools/avec-ecran.sh <commande>` | lance une commande sur un écran virtuel avec gestionnaire de fenêtres (`xvfb`, `openbox`) | — |

Pendant qu'on travaille, l'outil se lance avec `--dev <racine>` :
il relit alors `web/` et `resources/` sur le disque, et il n'y a rien à ré-embarquer.
Les essais le font d'eux-mêmes (`FILAIRE_DEV=0` pour essayer les ressources embarquées,
`FILAIRE=<exécutable>` pour essayer un autre binaire).

## Vérifier une version

`tools/verifier.sh` enchaîne tout, et s'arrête au premier maillon qui a quelque chose à dire :

1. `figer.sh` — copie propre de l'arbre dans `$FILAIRE_VERIF/fige` (`/tmp/filaire-verif` d'office).
   C'est cette copie qui est vérifiée, puis empaquetée.
2. `controles.sh` — l'outil compilé avec `-Wall -Wextra -Wpedantic` ; chaque source relue par g++ et clang++
   avec `-Wshadow` ; les branches Windows contre les en-têtes factices de `tests/winstub` ;
   `entetes.py` (chaque `std::` a son en-tête) ; ESLint ; les sept essais node ;
   l'outil compilé pour Windows par MinGW-w64. Zéro remarque attendu partout.
3. `asan.sh` — l'outil compilé avec ASan et UBSan, vingt suites jouées avec lui (attentes de 30 s : `lent/`),
   puis le programme de `DemoIHM` compilé de même et piloté comme par sa page (`asan_ihm.py`).
   Ni échec ni rapport attendus. Une demi-heure.
4. `passe.sh … dev` puis `passe.sh … autonome` — toutes les suites de `tests/`, une à une,
   avec l'outil de `out/` puis avec celui que `build.sh` compile (ressources embarquées).
   Deux heures dix chacune. `bilan.py` compte suites et essais et nomme ce qui n'a pas tout passé.

Cinq heures en tout sur deux cœurs. Trois règles, apprises à l'usage :

- **Ne rien lancer d'autre pendant une passe.** Bien des essais mesurent des délais ; une machine occupée les fait mentir.
- **Ne pas modifier un arbre pendant qu'une suite y tourne.** D'où la copie figée.
- **Un échec isolé d'une suite `test_ui_*` se comprend avant de se corriger.**
  La fiche de l'éditeur est redessinée de façon différée, un graphe se dessine à l'image suivante :
  un essai qui lit trop tôt, ou en plusieurs fois, échoue une fois sur dix sur une machine rapide.
  Mais ce n'est pas toujours l'essai : à la 0.62, l'échec rare de la complétion était un vrai défaut de l'éditeur,
  qu'une attente ajoutée à la 0.61 avait seulement rendu plus rare. Rejouer l'essai en boucle (trente, quarante fois)
  avec le journal des événements de la page, et lire ce qui s'est passé.

Lancement détaché, et suivi :

```
tools/construire.sh --embarquer          # src/embedded_assets.cpp à jour (tests/test_embedded.py le vérifie)
nohup tools/verifier.sh > /dev/null 2>&1 &
cat /tmp/filaire-verif/chaine.log        # les maillons
tail /tmp/filaire-verif/passes/resume.log   # une ligne par suite
```

Après les passes, il ne reste à écrire que le paragraphe de vérification de la version (`docs/verifications.md`) :
tout autre changement demande de rejouer ce qu'il touche.

## Empaqueter

```
python3 tools/paquet.py /tmp/filaire-verif/fige <sortie>/filaire-X.Y.Z.zip [<arbre de la version précédente>]
```

L'archive contient les fichiers de l'arbre figé et rien d'autre ; elle est relue avant que le script rende la main.
Il affiche sa taille, son SHA-256, l'empreinte de l'arbre, et ce qui est nouveau, modifié ou disparu.

## Le reste

| Fichier | Rôle |
| --- | --- |
| `cmpgen.py` | le C++ généré par deux versions pour les mêmes projets : identique, au numéro près, ou autre |
| `windows/comparer.sh` | les exemples compilés pour Windows (MinGW), exécutés sous Wine, comparés à Linux |
| `windows/wincross.py`, `survey.py`, `compare.py` | ses trois étapes |
| `construire-sdl.sh --mingw` | refait la SDL3 livrée dans `tiers/sdl3/mingw-x86_64`, à l'octet près (`tiers/LISEZ-MOI.md`) |
| `icone_exemple.py` | dessine l'icône de l'exemple `DemoVueBureau` (`favicon.ico`) ; un essai la compare à ce que le dépôt porte |
| `patchlib.py` | remplacements exacts et comptés dans les fichiers du projet (voir son en-tête) |
| `entetes.py` | chaque `std::` des sources de l'outil a-t-il son en-tête ? (`manques : 0` attendu) |
| `bilan.py` | compte les suites et les essais d'une passe, nomme celles qui n'ont pas tout passé |
| `asan_ihm.py`, `lent/` | le pilote de `DemoIHM` sous ASan ; le greffon pytest des attentes de 30 s |
| `eslint.config.mjs` | la configuration d'ESLint pour `web/js` |
| `commun.sh` | la racine du dépôt et le dossier de travail, pour les scripts |
| `cloud-setup.sh` | le script de préparation d'un environnement cloud de Claude Code (`docs/claude-code.md`) |
| `gitignore.exemple` | une proposition de `.gitignore` ; rien ne le lit |

## Ce que ces outils ne disent pas

- Rien n'y tourne sous un vrai Windows. Wine n'est pas Windows, le MinGW croisé est un GCC 13,
  et ni Edge ni Chrome ne sont sous Wine. MSVC n'a jamais été essayé.
- La fenêtre d'un programme à IHM est essayée avec Chromium, pas avec Edge.
- La fenêtre de bureau d'un programme est essayée sur un écran virtuel, sans carte graphique (le rendu logiciel de SDL),
  et sous Wine : ni Direct3D 11, ni les polices de Windows, ni un écran à haute densité n'y sont.
- Aucun matériel : instruments, ports série, caméra, carte son, Wi-Fi et Bluetooth sont joués par des faux
  (`tests/faux_*.py`, les bancs `tests/banc_*.cpp`).
