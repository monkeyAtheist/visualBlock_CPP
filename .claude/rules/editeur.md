---
paths:
  - "web/**"
---

# L'éditeur

- Des modules ES sans framework ni étape de build : le navigateur charge `web/js/main.js`. Pas de paquet npm.
- `h(tag, attrs, …enfants)` (`util.js`) construit le DOM ; `doc.js` porte le modèle d'un VI ouvert, et toute
  modification passe par `doc.change(() => …)`, qui la rend annulable.
- Les textes de l'interface sont en français, avec ses guillemets (« ») et ses espaces insécables là où il en faut.
  Chaque nouveauté a sa ligne dans l'aide (`help.js`).
- `sheet.js`, `elements.js`, `graph.js`, `plot.js`, `scale.js`, `dialogbox.js`, `types.js`, `util.js` sont aussi **la page
  d'un programme à IHM** (`ihm.html`, `ihm.js`), compilée dans l'exe : ils ne doivent rien importer du reste de
  l'éditeur. Un module de plus dans cette page se nomme dans les deux listes du cœur (`kIhmPage`, `src/codegen.cpp` ;
  `kDrawnPage`, `src/view.cpp`) et dans les suites qui les énumèrent (`tests/test_ihm.py`, `tests/test_vue_dessinee.py`,
  `tests/test_vue_apercu.py`, `tests/test_ui_interface.py`).
- `filaire.js` n'est pas un module de l'éditeur : c'est le script que le programme d'un projet à vue web sert à sa page
  (un script ordinaire, sans `import` ni `export`). Ses fonctions (`lire`, `ecouter`, `ecrire`, `appuyer`, `suivre`…) sont
  ce qu'appellent les pages des utilisateurs : on en ajoute, on n'en renomme pas. Ses essais : `tests/test_ui_vue_web.py`.
- `viewsheet.js` et `vue.js` sont **la page d'un programme à vue web dessinée** (`vue.html`, `vue.css`), avec les modules
  d'une face-avant cités plus haut : même règle, rien du reste de l'éditeur. `viewsheet.js` dessine aussi le canevas de
  l'onglet « Vue web » (`designer.js`) : ce que l'éditeur montre est ce que le programme montrera. Les formes qui
  conviennent à une variable se disent deux fois — `stylesFor` (`elements.js`) et la table des éléments (« fits »,
  `resources/ihm.elements.json`, que lit `viewForms`, `src/view.cpp`) — et `tests/test_vue_dessinee.py` et
  `tests/test_elements.py` les tiennent d'accord. Les essais à l'écran : `tests/test_ui_vue_dessinee.py`.
  `vue.css` suit la règle des deux thèmes (aucune couleur écrite : `tests/test_vue_dessinee.py` le refuse). Une commande de
  l'onglet a son entrée au menu « Édition » par `designerEdit` (`designer.js`), que `menubar.js` appelle.
- **Les éléments d'une IHM et leur table** (`resources/ihm.elements.json` ; `docs/architecture.md` § 4, « La table des
  éléments d'une IHM ») : chaque forme et chaque décor y dit son nom, ses réglages (« keys »), ce qu'ils valent d'office,
  sa taille, les types auxquels elle convient (« fits »), le format de `vue.ihm.json` où elle est arrivée (« since ») et
  la forme qui la remplace là où on ne sait pas la dessiner (« fallback »). Le cœur la lit, et la sert à l'éditeur
  (`GET /api/elements`) ; la fenêtre de bureau et les nœuds de propriétés la lisent aussi : on n'y renomme pas une clé.
  **La page d'un programme ne la lit pas** : ce qu'elle doit savoir d'une forme est écrit dans `elements.js`
  (`stylesFor`, `defaultSize`, `hasScale`, `isTinted`, `actionOf`) et dans `viewsheet.js` (`FORMS`, `DECORS`), et
  `tests/test_elements.py` refuse que les deux diffèrent. Une forme de plus se dit donc dans la table, dans `elements.js`
  (et son dessin), dans `viewsheet.js`, dans la palette (`designer.js`), dans `style.css` et dans l'aide. La fiche d'un élément prend ses réglages de plus dans la table (`elementfields.js` :
  `formHas`, `extraFields`), pour la face-avant (`face.js`) comme pour une vue (`designer.js`). `scale.js` calcule une
  échelle sans le DOM — bornes, graduations, zones de couleur, angle d'une aiguille — : il n'importe rien, et
  `tests/editeur.test.mjs` l'essaie sous Node. La couleur d'un élément est un nom de `COLORS` (`scale.js`), que les
  variables de chaque thème teignent, ou un code écrit par l'utilisateur (`#c00000`), posé en style sur l'élément : la
  feuille, elle, n'écrit toujours aucune couleur. Les essais à l'écran : `tests/test_ui_elements.py`.
- **Le nœud « Propriétés » d'un élément** (`ihmprops.js` ; format 47 des VI ; `docs/architecture.md` § 9) : ses lignes
  sont les réglages de la table. Un réglage de plus y devient une propriété sans rien écrire : lui donner
  `"live": false` s'il est fixé quand la fenêtre se dessine, et un type que `WIRE` (`ihmprops.js`) et `ihmKey`
  (`src/view.cpp`) savent mettre sur un fil. L'éditeur offre, le cœur tranche. Une page applique un réglage écrit en
  refaisant l'élément par le chemin de sa naissance, sa boîte gardée (`redress`, `sheet.js` ; `redressView`,
  `viewsheet.js`) : ce qui habille un élément à sa naissance vaut ainsi après un réglage, sans second rendu à tenir.
  Une variable visée par un nœud est un usage, pour le VI comme pour une globale du projet (`usesOf`, `doc.js`). Les
  essais : `tests/test_ui_proprietes.py`.
- **L'ID d'un élément d'une IHM** est ce que l'utilisateur en voit et en change ; la règle est `idProblem` (`doc.js`),
  la même que `isItemName` (`src/view.cpp`). Un décor de face-avant a deux noms : `id`, interne et fixe, que visent les
  nœuds, et `name`, son ID, que le cœur donne à qui n'en a pas (`nameDecors`, `src/model.cpp`) : une sorte de décor de
  plus a son début de nom des deux côtés (`decorStem`, `DECOR_STEMS`). Un élément de vue web n'a que son `id` : le
  changer passe par `changeView` (`store.js`), qui fait suivre les nœuds de tous les VI du projet (`followNames`). Une
  sorte de décor de plus a aussi son pictogramme dans l'onglet du nœud (`IHM_SIGNS`, `DECOR_SIGNS`, `ihmprops.js`).
- **Une variable globale sur une IHM** : sur une face-avant, son élément a la clé `g:<id>` (`itemKey`, `sheet.js` ;
  `"global"` dans le VI) ; dans une vue, elle se nomme comme une variable du VI principal, qui l'emporte à nom égal
  (`variableOf`, `viewsheet.js`). `spec.global` dit à `elements.js` qu'un bouton y commute (`actionOf`, `actionsFor`) :
  jamais d'armement sur une globale, que plusieurs VI lisent. Une constante est toujours un indicateur.
  Les essais : `tests/test_ui_globales_ihm.py`.
- **Les textes d'une vue web et son canevas** (troisième étape) : `weblang.js` découpe et colore le CSS, le JavaScript et
  le HTML pour l'éditeur de code (`editor.js`, `opts.language`), dit ce qui cloche et ce que la liste propose ; il
  n'importe rien, et `tests/editeur.test.mjs` l'essaie sous Node. Le canevas de l'onglet « Vue web » est un arbre à part
  (shadow DOM, hôte `.vd-page`) qui reprend la page du programme : la feuille de style de la vue s'y applique sans toucher
  à l'éditeur. Tout ce qui y entre de l'utilisateur passe par `tamed`, `loadsElsewhere` et `blockHtml` (`designer.js`) :
  rien ne s'y charge d'ailleurs que du dossier de la vue, rien ne s'y exécute, rien n'atteint l'hôte de l'arbre. Le thème
  d'une vue (`window.theme`) est celui de la fenêtre du programme et du canevas, pas celui de l'éditeur. Un sous-onglet
  nouveau entre au menu « Affichage » par `designerPanes`. Les essais : `tests/test_ui_vue_style.py` ; un essai lit le
  canevas par `ARBRE` (`tests/test_ui_vue_dessinee.py`), et écrit `page.locator(":root")` — `"html"` et `"body"` trouvent
  aussi ceux de l'arbre.
- **L'aperçu d'une vue web** (`preview.js`) joue la vraie page — celle que le programme servirait, que l'outil sert à une
  autre adresse de la boucle locale (`POST /api/view/preview` ; 127.0.0.2 et les suivantes, une par aperçu) — dans un
  cadre fermé, devant un programme simulé (`simulation.js`). Cette adresse est un autre *site* que l'éditeur, donc un
  autre processus du navigateur : un script de vue qui tourne sans fin ne fige que sa page. Ne jamais la ramener à un
  autre port de 127.0.0.1 ; `tests/test_ui_vue_apercu.py` joue la boucle sans fin. `previewbridge.js` est un script
  ordinaire, comme `filaire.js`, que l'outil met devant lui dans la page de l'aperçu : il porte à l'éditeur ce que la
  page demande au programme, ses erreurs, un signe de vie chaque seconde, et rien d'autre. **La page de l'aperçu ne
  commande rien à l'éditeur** — ni enregistrer, ni exécuter, ni ouvrir : elle peut venir du projet d'un autre. Un message
  qu'elle envoie se vérifie — sa source, son adresse, sa clé — avant d'être lu. Ce qui lui est refusé se dit dans le
  journal du volet, pas dans une boîte. Les essais : `tests/test_ui_vue_apercu.py`, `tests/test_vue_apercu.py`.
- **Une page reprise à la main** (`viewpage.js`) garde les éléments de l'outil : une boîte par élément, que `vue.js`
  habille (`data-filaire`). Ce que `viewpage.js` écrit et ce que `vue.js` lit vont ensemble : une clé de plus se dit des
  deux côtés, et le cœur reconnaît la page au module qu'elle charge (`kKitModule`, `src/view.cpp`). Les essais :
  `tests/test_ui_vue_reprise.py`, `tests/test_vue_reprise.py`.
- **Les écrans d'une vue** (`screens`, `screen` ; `docs/architecture.md` § 4, « Vue à écrans », et § 6, « Les écrans d'une
  vue ») : `viewsheet.js` dessine tout et ne cache rien — il écrit sur chaque boîte son écran (`data-ecran`) et, sur une
  barre ou un bouton d'écran, où il mène (`data-vers`). C'est qui l'appelle qui montre et cache : `startScreens` (`vue.js`)
  dans la page du programme, `shownItems` (`designer.js`) sur le canevas, qui ne dessine que l'écran courant et ce qui est
  sur tous, et où `dimScreenLinks` éteint ce que la page éteindra. Un geste de l'onglet porte sur `shownItems`, jamais
  sur tous les éléments du modèle. Les règles de la page — ce qui est caché vit encore, un écran qui s'en va, une valeur
  qui ne désigne aucun écran — sont écrites au § 6 : un autre dessin de la même vue les suit, et on ne les change pas
  sans le dire. Une clé d'écran de plus se dit dans le cœur (`src/view.cpp`), dans `viewsheet.js`, dans `viewpage.js` et
  dans l'aide. Les essais : `tests/test_ui_vue_ecrans.py`, `tests/test_vue_ecrans.py`.
- **La fenêtre de bureau d'une vue** (`window.kind` ; `desktop(page)`, `designer.js` ; `docs/architecture.md` § 9) est un
  réglage de la fiche de la vue, pas un autre onglet : le même canevas, la même palette. Ce qu'elle ne montre pas —
  `perso.css`, `perso.js`, un bloc de HTML, certaines images — se dit dans la fiche (`desktopNote`) et dans « Style » et
  « Script », et le canevas ne l'applique pas ; l'outil le redit en avertissements (`checkDesktop`, `src/view.cpp`). Ce
  qui change le dessin du canevas entre dans sa signature, et ce qu'une vue de bureau ne peut pas faire s'éteint aussi
  au menu (`designerEdit`). Les essais : `tests/test_ui_vue_bureau.py`.
- Ranger les éléments choisis — les aligner, les répartir, leur donner la même taille — se calcule dans `viewgeom.js`,
  pour l'éditeur d'une vue (`designer.js`) comme pour la face-avant d'un VI (`face.js`). `arrangeGroups` y fait aussi les
  lignes des menus : la barre, le clic droit, la fiche (`arrangeButtons`, `fields.js`) et le menu « Édition »
  (`arrangeMenus`, `menubar.js`) viennent d'elles, sous les mêmes noms — un geste de plus s'y ajoute une fois. Sur une
  face-avant, `arrange` écrit avec le geste la place de tous les éléments que la feuille rangeait d'office (`.auto`),
  choisis ou non : sans cela `fillSheet` refait ses colonnes autour d'eux, et ce qu'on n'a pas choisi bouge. Une place
  rangée est au pixel : un geste qui déplace plusieurs éléments leur donne à tous le même pas (`stepOnGrid`), et ne
  ramène pas chacun à la grille, ce qui déferait un centrage. Les essais : `tests/editeur.test.mjs`,
  `tests/test_ui_face_avant.py`, `tests/test_ui_vue_dessinee.py`.
- `simulation.js`, `viewgeom.js` (aligner, répartir, la même taille, l'ordre de lecture) et `scale.js` (l'échelle d'un
  élément gradué) n'importent rien ; `viewpage.js` ne prend à `scale.js` que la couleur d'un texte ; aucun ne touche à
  la page : `tests/editeur.test.mjs` les essaie sous Node. Ce qui se calcule sans le DOM va dans un module de ce genre.
- Dans l'aide, une ligne (`rows`, `help.js`) passe par `rich`, comme un paragraphe : ce qui s'écrit tel quel — un nom de
  fichier, une clé, une ligne de code — se met entre accents graves.
- `node --check` ne suffit pas : `eslint --no-config-lookup -c tools/eslint.config.mjs web/js/*.js` doit ne rien dire.
- La fiche de droite (`inspector.js`) est reconstruite de façon différée à chaque changement : ne rien garder d'un
  élément de la fiche d'un tour à l'autre.
- **Deux thèmes** (`theme.js`, `docs/architecture.md` § 9, « Thème, barres et paramètres ») : `style.css` a deux palettes,
  `:root` et `:root[data-theme="dark"]`. Une règle prend une variable, jamais une couleur écrite ; une variable nouvelle a sa
  valeur dans les deux. Jamais de `@media (prefers-color-scheme)` : `ihm.html` charge la même feuille, et la fenêtre d'un
  programme reste claire — sauf celle d'une vue web qui demande un thème (`vue.html`, `filaire.js`). Ce qui se dessine
  sur un canevas lit ses couleurs dans les variables, là où il est dessiné, et écoute `filaire-theme` (`graph.js`). Tout
  écran nouveau se regarde dans les deux thèmes.
- Une commande nouvelle a son entrée dans la barre de menus (`menubar.js`), avec son raccourci ; un bouton qui n'a qu'un
  pictogramme (`icons.js`) porte son nom en `aria-label` et en `title`.
- `replaceChildren(a, cond ? b : null)` écrit « null » dans la page : `h()` ignore un enfant nul, pas `replaceChildren`.
- Pendant le travail, l'outil lancé avec `--dev <racine>` sert ces fichiers depuis le disque : recharger la page suffit.
