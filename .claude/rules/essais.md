---
paths:
  - "tests/**"
---

# Écrire et retoucher les essais

- Un essai porte un nom français qui dit ce qu'il vérifie (`test_fermer_la_fenetre`), et une docstring qui le raconte.
- Les projets d'essai se construisent avec les aides de `tests/test_variables.py`, `test_structures.py`,
  `test_face_avant.py` (`node`, `wire`, `var`, `rd`, `wr`, `projet`, `boucle`) : ne pas écrire le JSON d'un VI à la main.
- L'outil se trouve par `FILAIRE` (d'office `out/filaire`) ; `tests/harness.py` donne `Server` et `ROOT`,
  `tests/test_core.py` donne `cli` (une sous-commande de l'outil, son code et sa sortie).
- **Éditeur (Playwright)** : attendre ce qu'on lit (`expect(...)`), jamais un délai fixe pour « laisser le temps ».
  Lire en une fois ce qui va ensemble (`page.evaluate` qui rend toutes les valeurs) : la fiche de droite est
  reconstruite de façon différée, puis une seconde fois quand l'analyse du VI revient ; un élément lu entre-temps
  n'est plus dans la page. Cette seconde fois peut tomber pendant le geste suivant : « la fiche a été refaite » ne dit
  pas qu'elle l'a été d'après lui (`fiche_refaite`, `tests/test_ui_vue_dessinee.py`, s'en garde). Un graphe se dessine
  à l'image suivante : attendre ses attributs `data-*`.
- **La fenêtre des essais de l'éditeur** est `FENETRE` (`tests/test_ui.py`, 1440 × 954) : les gestes sont écrits en pixels
  d'écran, pour une feuille de 588 pixels de haut. Une suite qui ouvre sa propre page la prend. Une barre de plus dans
  l'éditeur, et c'est `FENETRE` qui grandit, pas les gestes qui changent (`tests/apercu.py` fait de même : `taille`).
- **Un diagramme d'exemple se lit sans rien déplacer** : `test_les_diagrammes_des_exemples_se_lisent`
  (`test_ui_mise_en_page.py`, une demi-minute) affiche chaque cadre de chaque VI et refuse ce qui se recouvre, ce qui dépasse de
  son cadre, un commentaire ou un titre barré par un fil. Un exemple ajouté ou retouché s'y joue d'abord. Et déplacer un bloc peut
  changer le code : sans fil entre eux, les blocs s'exécutent de gauche à droite ; comparer ce que rend `filaire gen`.
- **Une page d'une autre adresse, dans un cadre web** : l'échelle qu'émule Playwright (`device_scale_factor`) s'y trompe
  de taille, la page y tient dans la moitié du cadre. Pour une capture à deux pixels par point, ou un essai à 150 %,
  lancer un navigateur à cette échelle : `--force-device-scale-factor`, et `no_viewport=True`
  (`tests/test_ui_cadre_web.py`, `tests/apercu.py`).
- **Délais** : un essai qui mesure une durée donne une fourchette large, et dit pourquoi ; les délais du programme
  se règlent par l'environnement (`FILAIRE_IHM_GRACE_MS`…), pas en attendant plus longtemps.
- **Windows** : ce qui ne s'exécute que sous Windows se compile contre `tests/winstub/` (un faux `windows.h`, un faux
  registre, de faux processus) par un banc `tests/banc_*_windows.cpp` qui écrit ce qu'il fait ligne par ligne ;
  l'essai compare ces lignes. Un symbole de Windows qui manque au faux s'y ajoute.
- **Fautes posées** (`FAUTES`) : chaque entrée change un texte de la source, qui doit s'y trouver exactement une fois,
  et nomme la vérification qui doit le voir. Quand la source change, l'ancre change avec elle.
- **Le format à venir** : vingt suites écrivent un VI au format `kViFormat + 1` pour vérifier qu'il est refusé ;
  elles avancent avec `kViFormat`.
- Rien n'ouvre de vraie fenêtre : `FILAIRE_IHM_BROWSER=aucun`, et l'essai joue la page. Les deux exceptions lancent
  Chromium sans écran, ou sur un écran virtuel (`xvfb-run`, `openbox`, `xdotool` pour le clavier ; sautée s'ils manquent).
- Un essai qui a besoin d'un outil absent se saute en le disant (`pytest.mark.skipif`, `importorskip`) ; il n'échoue pas.
