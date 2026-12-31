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
- **Un panneau qui remplace ce qu'il montre demande d'abord à la souris** (`held.js`) : la fonction qui le dessine
  commence par `if (heldIn(racine, dessine)) return;`, où `dessine` est elle-même, toujours la même fonction. Une saisie
  se valide quand la souris appuie ailleurs : redessiné avant qu'elle relâche, le bouton qu'elle tient perd son clic.
  Un bouton gardé dont seul le dessin change laisse la souris traverser ce dessin (`pointer-events: none`).
  `test_rien_n_est_remplace_sous_la_souris` (`tests/test_ui_interface.py`) trouve l'oubli sur les écrans qu'il
  parcourt ; un écran neuf s'y ajoute.
- **La même disposition sur chaque page** (`docs/architecture.md` § 9, « Volets, barres et fiches ») : ce qui se pose à
  gauche, ce qui se règle à droite, une barre d'une ligne au-dessus de la page. Un écran de plus s'y range :
  - ce qu'on y prend va dans la colonne de gauche, par `addToolbox` (`toolbox.js`), jamais dans la page ; un onglet du
    volet du bas, par `addDockTab` (`dock.js`) ;
  - sa barre, par `fillBar`, `barGroup`, `barButton`, `barCheck`, `barModes` (`bar.js`), dans cet ordre : modes, actions,
    `barGap()`, affichage, « ? ». Un bouton est un pictogramme d'`icons.js` ; il garde son nom écrit (`text: true`) si
    son dessin ne se devine pas. Rien n'y répète la barre d'outils (enregistrer, annuler, exécuter) ;
  - sa fiche, par `section` (`sections.js`), `field(nom, contrôle, explication)`, `fieldGroup` (plusieurs commandes sous un
    nom), `remark(clé, quelques mots, pourquoi)`, `listTools` (`fields.js`) : pas de ligne faite à la main.
    **Pas de phrase d'explication à l'écran** : elle va dans l'explication, que montrent l'infobulle et le « ? »
    (`ask.js`). Un nom de réglage tient sur sa ligne ; « D'office » dit ce qu'on a sans rien choisir ; ce qui a besoin de
    place porte la classe « broad ». `test_chaque_fiche_tient_dans_sa_colonne` ouvre chaque fiche des exemples et refuse
    ce qui s'y écrase ou s'y coupe ;
  - une borne fixe d'une structure s'écrit « Nom : explication » (`FIXED`, `structures.js` ; `geometry.js`) : la fiche montre
    le nom, et met le reste derrière le « ? » de la liste ;
  - un paragraphe se construit par `h('p', …)` (de même `dt`, `dd`) : un signe double y suit son mot sans espace insécable, dans
    un `<span class="tied">` (`util.js`). Un essai lit donc le texte du paragraphe entier, pas son premier nœud ;
  - la couleur d'un type se demande à `typeClass(type)` (`types.js`), partout : `t-${base}` écrit à la main n'en a une que pour les
    types les plus anciens, et laisse en noir une énumération, un cluster, un objet, un U8 ;
  - une ligne de l'arborescence met ses boutons dans `rowTools` (`sidebar.js`) : ils viennent au survol, et ne prennent pas de
    place au repos. Un essai survole la ligne (`.hover()`) avant d'y cliquer « + VI » ou « ⋯ » ;
  - **chaque commande d'une fiche a sa clé** (`data-key`), un petit bouton comme un champ : une fiche redessinée rend la main
    à celle qui l'avait par cette clé (`rebuild`, `fields.js`) ; sans elle, la main est perdue au milieu d'un geste ;
  - ce qu'on pose depuis la colonne de gauche prend le clavier (`toSheet`, `designer.js` ; `posing`, `face.js`) ;
  - un tableau plus large que sa page (`#page`) se plie (`@container page`, `style.css`) au lieu de la faire défiler de côté ;
  - une fenêtre posée par-dessus suit les mêmes règles, et laisse Échap au menu ou à la bulle qui la couvre
    (`overlayOpen()`, `dialogs.js`).
  **Playwright cache les barres de défilement**, qui prennent dix à quinze pixels à l'écran : une mesure de fiche ou de page
  leur laisse leur place (`AVEC_LES_BARRES`, `tests/test_ui_volets.py`).
  Un essai lit une explication par `aide_de` (`tests/test_ui_vue_ecrans.py`) ou `pourquoi`, les familles d'une palette par
  `familles` (`tests/test_ui_vue_dessinee.py`). Les essais : `tests/test_ui_volets.py`.
- **L'identifiant de ce qui part ne se redonne pas** : un autre fichier le nomme peut-être encore, et prendrait le
  nouveau venu pour le disparu. `GivenIds` (`doc.js`) les retient ; `Doc.ownId` en donne aux variables et aux décors
  d'un VI, `typeIds` (`store.js`) aux types, à leurs champs, à leurs valeurs. Pas de « premier libre » dans une liste
  que d'autres fichiers nomment.
- `sheet.js`, `elements.js`, `table.js`, `tree.js`, `graph.js`, `plot.js`, `scale.js`, `windows.js`, `dialogbox.js`,
  `types.js`, `util.js` sont aussi **la page d'un programme à IHM** (`ihm.html`, `ihm.js`), compilée dans l'exe : ils ne doivent
  rien importer du reste de l'éditeur. Un module de plus dans cette page se nomme dans les deux listes du cœur
  (`kIhmPage`, `src/codegen.cpp` ; `kDrawnPage`, `src/view.cpp`) et dans les suites qui les énumèrent
  (`tests/test_ihm.py`, `tests/test_vue_dessinee.py`, `tests/test_vue_apercu.py`, `tests/test_ui_interface.py`).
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
  (et son dessin), dans `viewsheet.js` — dont `SAMPLES`, le type de la variable que cette forme crée sur une face-avant —, dans la
  palette (`elementpalette.js`), dans `style.css` et dans l'aide. La fiche d'un élément prend ses réglages de plus dans la table (`elementfields.js` :
  `formHas`, `extraFields`), pour la face-avant (`face.js`) comme pour une vue (`designer.js`). `scale.js` calcule une
  échelle sans le DOM — bornes, graduations, zones de couleur, angle d'une aiguille — : il n'importe rien, et
  `tests/editeur.test.mjs` l'essaie sous Node. La couleur d'un élément est un nom de `COLORS` (`scale.js`), que les
  variables de chaque thème teignent, ou un code écrit par l'utilisateur (`#c00000`), posé en style sur l'élément : la
  feuille, elle, n'écrit toujours aucune couleur. Les essais à l'écran : `tests/test_ui_elements.py`.
- **L'état et l'apparence d'un élément** (`dimmed`, `invisible` ; `font`, `size`, `bold`, `italic`, `ink`, `labelInk`,
  `fill`, `border`, `borderWidth`, `radius` ; `docs/architecture.md` § 4 et § 9, « L'état et l'apparence d'un élément ») :
  la table dit quelle forme prend quel réglage ; `lookOf` (`scale.js`) en fait une classe par réglage (`fl-…`) et une
  variable (`--fl-…`) ; `applyLook` (`elements.js`) les pose sur la boîte de l'élément et retire ce qui n'est plus dit ;
  `style.css` les dessine (« L'apparence et l'état réglés d'un élément ») ; `lookFields` (`elementfields.js`) les règle
  dans les deux fiches et dans celle de plusieurs éléments choisis. **`applyLook` se rappelle** : à la naissance de
  l'élément, puis avec ses réglages du moment — on ne pose pas l'apparence d'une autre façon, et on ne rend pas la main
  à un corps qu'un autre a rendu inerte (le bloc de HTML d'un canevas). Un réglage de plus, ou une forme de plus qui en
  prend : la table, `lookOf`, la feuille de style, la fiche, l'aide — et `tests/test_ui_apparence.py`, qui dessine
  chaque forme avec chaque réglage, refuse que la feuille de style et la table diffèrent.
- **Le canevas d'une vue recopie `style.css` et `vue.css` règle par règle**, telles que le navigateur les récrit
  (`sheetsOfPage`, `designer.js`). Dans une règle que le canevas dessine, **un raccourci écrit avec une variable
  (`font: 700 24px var(--font)`, `border: solid var(--tc)`) ne se fait pas suivre d'une de ses propriétés longues**
  (`font-variant-numeric`, `border-width`) : le navigateur ne sait pas récrire ce mélange, et le canevas perd le
  raccourci. Écrire les propriétés longues, ou mettre la suite dans une seconde règle.
  `tests/test_ui_vue_dessinee.py` le refuse (`test_le_canevas_a_toutes_les_regles_de_la_fenetre`).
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
- **Les VI de rappel d'un élément** (`callbacks.js` ; ses clés `on`, `onClick`, `onKey`…) : un champ par événement, les
  mêmes dans les deux fiches (`face.js`, `designer.js`). « Au changement » est à ce que l'utilisateur règle : une
  commande, des onglets, une barre de menus, dont la variable est la commande (`choiceBound`). Les gestes sont à tout
  élément, ceux du clavier à ce qui le prend : une commande, et la forme ou le décor que la table dit (« focus »,
  `resources/ihm.elements.json`). Une variable dont un élément en nomme un sert au VI sans nœud (`callbacksOn`,
  `usesOf`, `doc.js`) : tout ce qui compte les usages d'une variable le compte. Les essais :
  `tests/test_ui_rappels.py`, `tests/test_ui_gestes.py`.
- **Ce qu'une page annonce des gestes** (`gestures.js`) : une seule écoute pour toute la feuille, sur les boîtes qui
  portent leur clé (`data-key`) ; une forme de plus n'a rien à y faire. Réglages et gestes partent l'un après l'autre
  (`postsInTurn` ; `envoyer`, `filaire.js`), et un geste après les réglages en route : deux requêtes parties ensemble
  ont chacune leur fil dans le programme, et la seconde peut y passer devant. Ce qui règle une valeur passe donc par
  l'envoi de la page, jamais par une requête à lui.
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
- **Un cadre web** (`webframe.js`) montre une page que donne un serveur à part (`resources/frame_transport.cpp`), sous
  une clé, à une autre adresse de la boucle locale que l'IHM : 127.0.0.2 pour un programme, 127.0.0.18 pour l'outil.
  C'est la raison de l'aperçu : un autre site, donc un autre processus, et rien à lire de l'IHM. Dans l'attribut
  `sandbox`, `allow-same-origin` n'est donné ni à un texte ni à l'adresse du programme ; `allow-top-navigation`, à
  personne. La page neuve se charge derrière l'ancienne (`.coming`) : un essai vise `.fe-web-page:not(.coming)`. Les
  essais : `tests/test_ui_cadre_web.py`, `tests/test_frame_transport.py`.
- **Une page reprise à la main** (`viewpage.js`) garde les éléments de l'outil : une boîte par élément, que `vue.js`
  habille (`data-filaire`). La boîte d'un décor y porte son état et son apparence, écrits comme `applyLook` les pose.
  Ce que `viewpage.js` écrit et ce que `vue.js` lit vont ensemble : une clé de plus se dit des deux côtés, et le cœur reconnaît la page au module qu'elle charge (`kKitModule`, `src/view.cpp`). Les essais :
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
- **Un panneau, des onglets** (`panel`, `tabs` ; `in`, `page`, `pages`, `side` ; `docs/architecture.md` § 4, « Panneau,
  onglets », et § 6, « Un panneau, des onglets ») : le modèle reste une liste plate, où chaque élément dit ce qui le
  contient. `holdersOf` (`sheet.js`, réexporté) dit ce qui contient quoi, sous les règles du cœur (`readHolders`,
  `src/view.cpp`) : on ne relit pas `in` à la main. La boîte d'un élément contenu est dans l'intérieur de son conteneur
  (`.fd-hold`), et sa place dans le modèle se compte du coin de cet intérieur : sur le canevas, `placeOf` donne sa place
  sur la feuille et `originOf` le coin d'où elle se compte — un geste qui compare des places passe par eux, pas par
  `rectOf` seul. Ce qui se fait d'un conteneur se fait de ce qu'il contient (`withContents`, `outermost`) : déplacer,
  copier, supprimer, changer d'écran. Un conteneur change sans que son contenu soit redessiné : `dressHolder`, jamais un
  `replaceChildren` sur sa boîte. Dans une page reprise, un conteneur est une boîte qui contient celles de ses éléments,
  chacune avec son `data-onglet` (`boxHtml`, `viewpage.js` ; `dressView`). **Les mesures de l'intérieur sont un accord
  avec la fenêtre de bureau** : on ne les change pas sans le dire, et `tests/test_ui_vue_conteneurs.py` les mesure. Les
  règles de la page — un contenu à la fois, ce qui est caché vit encore, la variable de l'onglet — sont écrites au § 6.
  Un conteneur de plus : la table (`decors`), `holds`, `holderNode` et `holdFor` (`sheet.js`), la feuille de style,
  `holdsItems` dans le cœur, `viewpage.js`, l'aide. Les essais : `tests/test_ui_vue_conteneurs.py`,
  `tests/test_vue_conteneurs.py`.
  **Sur une face-avant** (format 48 des VI ; § 4 et § 6, « Un panneau, des onglets sur la face-avant ») : le même
  dessin, descendu dans `sheet.js` pour que la page d'un programme n'ait pas un module de plus. `in` y est
  l'identifiant du décor, et la variable de l'onglet montré s'appelle `pageVar` — `var` y fait d'un élément celui d'une
  variable. `faceHolders` dit ce qui contient quoi par les clés de la feuille ; la géométrie est celle du designer
  (`placeOn`, `originOn`, `innerOn`, `holderUnder`, `withHeld`, `outermostOf`, dans `sheet.js`). Ce qu'un onglet cache
  ne se choisit pas (`unseen`, `face.js`). Trois lectures disent la même chose et changent ensemble :
  `settlePanelHolders` (`src/model.cpp`), `settleHolders` (`doc.js`), `holdersOf`. Le menu de la feuille est écrit en
  entier dans trois essais (`tests/test_ui_face_avant.py`, `tests/test_ui_globales_ihm.py`,
  `tests/test_ui_graphes.py`) : une ligne de plus les fait avancer. Les essais : `tests/test_ui_face_conteneurs.py`,
  `tests/test_face_conteneurs.py`.
- **Une barre de menus** (`menu` ; `menus`, `dock`, `var` ; `docs/architecture.md` § 4, « Barre de menus », et § 6,
  « Une barre de menus ») : un élément comme un autre, dont le modèle garde la place et la taille ; **c'est le designer
  qui la colle à son bord**. Tout geste du designer change le modèle par `changeView` (`designer.js`), jamais par celui
  de `store.js`, importé sous le nom de `changeModel` : c'est là qu'une barre collée est remise à son bord après chaque
  geste — sauf celle que le geste a lui-même déplacée ou rallongée, qui est décollée. Un geste de plus n'a donc rien à
  faire pour elle ; et un geste qui ne change rien n'écrit rien : la place n'est écrite que là où elle change. La
  géométrie du collage est dans `sheet.js` (`dockedRect`, `isDocked`, `eachBarRoom`, `roomBeside`, `menuThickness`),
  sans rien de la page : plusieurs barres collées au même endroit se partagent les bords dans l'ordre du dessin. Une
  entrée se désigne par son rang (« 1 », « 1.0 » ; `page.menus`), et la fiche en règle une à la fois. Le canevas déroule
  ce menu dans la boîte de la barre (`unfoldIn`) ; dans la fenêtre du programme, `wireMenu` le déroule dans la couche du
  dessus (l'API Popover). **Tant qu'une barre est seule choisie, sa liste déroulée est devant ce qu'elle couvre** : un
  essai clique un autre élément ailleurs que sous elle. L'article choisi arrive par un réglage ordinaire (`startMenus`,
  `vue.js`) : chaque choix en est un, même deux fois le même — rien ne les filtre. Un nom ne sert qu'une fois dans une
  barre : `readMenus` (`src/view.cpp`) et la fiche disent la même règle. **Les mesures de la barre et de ses listes sont
  un accord avec la fenêtre de bureau** : on ne les change pas sans le dire, et `tests/test_ui_vue_menus.py` les mesure.
  La fenêtre de bureau rejoue ses gestes un à un (`resources/desktop_transport.cpp` : `unroll`, `menuKeys`, `pickLine`,
  `closeMenu`, d'après `wireMenu`) : qui en change un change l'autre, et rejoue `tests/test_vue_bureau.py`. Les essais :
  `tests/test_ui_vue_menus.py`, `tests/test_vue_menus.py`.
  **Sur une face-avant** (format 49 des VI ; § 4 et § 6, « Une barre de menus sur la face-avant ») : la même barre. Ce
  que les deux éditeurs en font est dans `menuedit.js`, à qui `designer.js` et `face.js` disent ce qui leur est propre
  (`menuHost`) : un réglage de plus s'y ajoute une fois. Tout geste de la face-avant passe par `changeFace` (`face.js`),
  jamais par `doc.change` : une barre collée y est remise à son bord, et la variable qu'aucune barre, qu'aucun onglet ne
  nomme plus s'en va si elle n'était là que pour eux. La variable de l'article s'appelle `menuVar`, une commande de
  texte, montrée ou non (`articleTeller`, `sheet.js`). Une pièce peut n'être rien : la feuille d'un VI qui n'est pas
  l'IHM du programme n'a pas de bord. Deux lectures disent la même règle et changent ensemble : `panelMenus`
  (`src/model.cpp`), `settledMenus` (`doc.js`). Les essais : `tests/test_ui_face_menus.py`, `tests/test_face_menus.py`.
- **Une autre fenêtre de l'IHM** (`popup` ; `parent`, `at`, `shown`, `modal` ; `docs/architecture.md` § 4, § 6 et § 9,
  « Plusieurs fenêtres ») : un conteneur que rien ne contient. `x` et `y` sont sa place sur la planche de l'éditeur,
  `at` celle où elle s'ouvre ; `w` et `h`, la taille de son contenu, dont `popupFrame` (`sheet.js`) tire toutes ses
  mesures : on ne lit pas l'une pour l'autre. Deux lectures disent de quoi elle dépend et changent ensemble :
  `settlePopups` (`src/model.cpp`) et `parentsOf` (`sheet.js`), dont se sert aussi `settlePopups` (`doc.js`). Ce que les
  deux éditeurs en font est dans `popupedit.js`, qui n'importe ni l'un ni l'autre ; ce qu'on pose va dans la fenêtre
  courante (`page.front`, `doc.faceFront`). Dans un programme, `windows.js` seul ouvre, ferme et met devant ; la page
  principale seule parle au programme, et les autres passent par elle (`BOOK`). **Un Chromium piloté ne montre pas ce
  que fait une vraie fenêtre** : ce qui touche à sa taille, à sa place ou au premier plan s'essaie aussi à la main,
  lancé en `--app=`, sous un gestionnaire de fenêtres (`docs/etat.md`, « Ce que le travail a appris »). La fenêtre de
  bureau suit les mêmes règles (§ 8, « Les autres fenêtres ») : qui en change une change l'autre. Les essais :
  `tests/test_ui_fenetres.py`, `tests/test_ui_fenetres_editeur.py`, `tests/test_vue_bureau_fenetres.py`,
  `tests/test_fenetres_ihm.py`.
- **Un tableur, un arbre** (`table`, `tree` ; `docs/architecture.md` § 4, « Tableur et arbre », § 6, « Le tableur et
  l'arbre », et § 9) : deux modules de la page d'un programme, chacun en deux moitiés. La première ne touche pas à la
  page — les colonnes, les lignes, la même valeur une case changée, ce qui se copie et ce qui se colle ; les branches,
  les lignes qu'on en voit —, et `tests/editeur.test.mjs` l'essaie sous Node : une règle de plus y va, pas dans le
  dessin. La seconde ne dessine que ce qu'on voit, une fois sa hauteur connue (`ResizeObserver`) : un essai qui lit
  juste après un redessin attend l'image suivante. **Un geste règle la valeur entière, une fois** (`commit`,
  `table.js`) : deux réglages du même instant reviennent l'un après l'autre, et le premier écho défait le second. Une
  valeur n'est jamais changée en place. **Ce que la souris peut tenir n'est pas refait quand une valeur arrive** — une
  ligne, sa croix, « + Ligne » — : le programme peut écrire entre l'appui et le relâchement, et le clic se perdrait. Une
  colonne se nomme par l'identifiant de son champ — `@` pour les clés d'un dictionnaire, `0` pour des valeurs simples,
  son rang dans un tableau à deux dimensions — ; une branche, par un nom qui ne sert qu'une fois dans l'arbre :
  `readTrees` (`src/view.cpp`), `branchesOf` (`tree.js`) et la fiche disent la même règle. La fiche règle une colonne,
  une branche à la fois (`columnFields`, `treeFields`, `elementfields.js` ; les gestes d'une branche dans
  `treeedit.js`) ; un clic dans l'élément seul choisi la désigne (`partAt`), et la feuille la cerne (`markParts`). La
  variable qui donne les branches (`more`) se lie avec l'arbre : `viewLinks` (`src/view.cpp`), `moreOf` (`sheet.js`).
  **Les mesures et les règles sont un accord avec la fenêtre de bureau**, qui les a en C++ sous les mêmes noms
  (`resources/desktop_transport.cpp`) : qui change les unes change les autres, et `tests/test_vue_bureau_tableur.py`
  compare. Les essais : `tests/test_ui_vue_tableur.py`, `tests/test_ui_vue_arbre.py`, `tests/test_vue_tableur.py`.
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
  élément gradué ; ce que posent l'état et l'apparence d'un élément) n'importent rien ; `viewpage.js` ne prend à
  `scale.js` que la couleur d'un texte et l'apparence d'un décor (`colorOf`, `lookOf`) ; aucun ne touche à la page : `tests/editeur.test.mjs` les essaie sous Node. Ce qui se calcule sans le DOM va dans un module de ce genre.
- Dans l'aide, une ligne (`rows`, `help.js`) passe par `rich`, comme un paragraphe : ce qui s'écrit tel quel — un nom de
  fichier, une clé, une ligne de code — se met entre accents graves.
- Un fichier de code (`docs/architecture.md` § 9, « Un fichier de code ») : sa feuille est `codeview.js`, son calcul est dans
  des modules sans DOM (`editkeys.js`, `edithistory.js`, `search.js`, `outline.js`, `locals.js`, `libcall.js`, `snippets.js`,
  `converters.js`), que `tests/code.test.mjs` essaie sous Node. Un texte y change par `code.edit`, `code.edits` ou `code.replaceText`,
  jamais par `input.value` : l'annulation, les marques et le calque en vivent. Une fiche de bibliothèque ne se corrige pas dans
  `web/bib/` : elle se refait par `tools/bibliotheques.py`. Un extrait de plus (`snippets.js`) est compilé par
  `tests/test_extraits.py`.
- `node --check` ne suffit pas : `eslint --no-config-lookup -c tools/eslint.config.mjs web/js/*.js` doit ne rien dire.
- La fiche de droite (`inspector.js`) est reconstruite de façon différée à chaque changement : ne rien garder d'un
  élément de la fiche d'un tour à l'autre.
- **Deux thèmes** (`theme.js`, `docs/architecture.md` § 9, « Thème, barres et paramètres ») : `style.css` a deux palettes,
  `:root` et `:root[data-theme="dark"]`. Une règle prend une variable, jamais une couleur écrite ; une variable nouvelle a sa
  valeur dans les deux. Jamais de `@media (prefers-color-scheme)` : `ihm.html` charge la même feuille, et la fenêtre d'un
  programme reste claire — sauf celle d'une vue web qui demande un thème (`vue.html`, `filaire.js`). Ce qui se dessine
  sur un canevas lit ses couleurs dans les variables, là où il est dessiné, et écoute `filaire-theme` (`graph.js`). Tout
  écran nouveau se regarde dans les deux thèmes.
- **Une classe neuve de `style.css` ne reprend pas un nom déjà pris** : la feuille est la même pour les pages, les menus et
  les diagrammes, dont les blocs ont des classes courtes (`strip`, `bubble`, `body`). Le chercher d'abord dans `web/`
  (`grep -rnw`), et préférer un nom composé (`page-bar`, `side-strip`). `test_chaque_fiche_tient_dans_sa_colonne` refuse un
  morceau de bloc que la feuille cache.
- Une commande nouvelle a son entrée dans la barre de menus (`menubar.js`), avec son raccourci ; un bouton qui n'a qu'un
  pictogramme (`icons.js`) porte son nom en `aria-label` et en `title`.
- `replaceChildren(a, cond ? b : null)` écrit « null » dans la page : `h()` ignore un enfant nul, pas `replaceChildren`.
- Pendant le travail, l'outil lancé avec `--dev <racine>` sert ces fichiers depuis le disque : recharger la page suffit.
