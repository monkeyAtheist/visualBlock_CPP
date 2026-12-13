// main.js — démarrage de l'éditeur : barre d'outils, onglets, raccourcis clavier.

import { h, s, wheelSideways } from './util.js';
import {
  S, on, emit, proj, activeDoc, activeTab, activePage, activeProject, isDoc, loadState, restoreSession, setActive, closeTab, closeTabs, saveDoc,
  build, stopJob, saveSettings, scheduleCheck, setActiveProject, reportError, reveal, editedDoc,
} from './store.js';
import { api } from './api.js';
import { startPresence } from './presence.js';
import { DiagramView } from './diagram.js';
import { initSidebar, showInTree } from './sidebar.js';
import { initInspector } from './inspector.js';
import { initDock, showDockTab } from './dock.js';
import { initGlobalsPage } from './globals.js';
import { initMacrosPage } from './macros.js';
import { showInfo, showMenu } from './dialogs.js';

const $ = (id) => document.getElementById(id);

const view = new DiagramView($('canvas-wrap'));
initSidebar(view);
initInspector(view);
initDock(view);
initGlobalsPage(view);
initMacrosPage();

// ---------------------------------------------------------------------------------------------
// Onglets
// ---------------------------------------------------------------------------------------------

function renderTabs() {
  const root = $('tabs');
  root.replaceChildren();
  const severalProjects = new Set(S.tabs.map((d) => d.project)).size > 1;
  S.tabs.forEach((d, i) => {
    const page = !isDoc(d);   // page du projet : son nom ne dit rien sans celui du projet
    root.append(h('div', {
      class: 'tab' + (i === S.active ? ' active' : '') + (page ? ' page' : ''),
      role: 'tab',
      'aria-selected': String(i === S.active),
      title: `${d.project} / ${d.name}`,
      onclick: () => setActive(i),
      onauxclick: (e) => {
        if (e.button === 1) closeTab(i);
      },
      oncontextmenu: (e) => {
        e.preventDefault();
        tabMenu(d, e.clientX, e.clientY);
      },
    },
    h('span', { class: 'tab-name' }, d.name),
    severalProjects || page ? h('span', { class: 'tab-proj' }, d.project) : null,
    d.dirty ? h('span', { class: 'dot-dirty', title: 'Modifications non enregistrées' }) : null,
    h('button', {
      class: 'tab-close',
      title: 'Fermer',
      'aria-label': `Fermer ${d.name}`,
      onclick: (e) => {
        e.stopPropagation();
        closeTab(i);
      },
    }, '×')));
  });
  // Plus d'onglets que de place : la barre défile, et l'onglet affiché reste en vue.
  root.querySelector('.tab.active')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
}

wheelSideways($('tabs'));

// Menu d'un onglet, au clic droit : le fermer, fermer les autres, ceux de droite, tous ; enregistrer ;
// retrouver son VI dans l'arborescence. L'onglet visé n'a pas besoin d'être celui qui est affiché.
function tabMenu(tab, x, y) {
  const at = S.tabs.indexOf(tab);
  const others = S.tabs.filter((d) => d !== tab);
  const right = S.tabs.slice(at + 1);
  const saved = S.tabs.filter((d) => !d.dirty);
  const vi = isDoc(tab);
  showMenu(x, y, [
    { label: 'Fermer', hint: 'clic milieu', action: () => closeTab(S.tabs.indexOf(tab)) },
    { label: 'Fermer les autres', disabled: !others.length, action: () => closeTabs(others) },
    { label: 'Fermer les onglets à droite', disabled: !right.length, action: () => closeTabs(right) },
    { label: 'Fermer les onglets sans modification', disabled: !saved.length || saved.length === S.tabs.length, action: () => closeTabs(saved) },
    { label: 'Tout fermer', action: () => closeTabs([...S.tabs]) },
    '-',
    vi ? {
      label: 'Enregistrer',
      hint: 'Ctrl+S',
      disabled: !tab.dirty,
      action: () => saveDoc(tab).then(() => setStatus('Enregistré', 'good')).catch(reportError),
    } : null,
    { label: 'Montrer dans l\'arborescence', action: () => showInTree(tab.project, vi ? tab.name : null, vi ? undefined : tab.kind) },
    { label: 'Ouvrir le dossier du projet', action: () => reveal('project', tab.project).catch(reportError) },
  ]);
}

// ---------------------------------------------------------------------------------------------
// Barre d'outils
// ---------------------------------------------------------------------------------------------

let statusTimer = 0;

function setStatus(text, kind = '') {
  const el = $('status');
  el.textContent = text;
  el.title = text;          // coupé dans une fenêtre étroite, il se lit au survol
  el.className = kind;
  clearTimeout(statusTimer);
  if (text && kind !== 'busy') statusTimer = setTimeout(() => setStatus(''), 4000);
}

// Flèche d'exécution : entière quand le projet est exécutable, brisée quand il contient des erreurs.
function drawRunArrow(broken) {
  const arrow = $('run-arrow');
  arrow.replaceChildren(broken
    ? s('g', {}, s('path', { d: 'M1 5h6l-2.5 4H1z' }), s('path', { d: 'M9.5 5H11V1l8 6-8 6V9H7z' }))
    : s('path', { d: 'M1 5h10V1l8 6-8 6V9H1z' }));
}

function updateToolbar() {
  const doc = activeDoc();
  const running = S.job.running;
  $('btn-save').disabled = !doc || !doc.dirty;
  $('btn-undo').disabled = !doc || !doc.undoStack.length;
  $('btn-redo').disabled = !doc || !doc.redoStack.length;
  const project = activeProject();
  $('btn-run').disabled = !project || running;
  $('btn-build').disabled = !project || running;
  $('btn-stop').disabled = !running;

  const analysis = project ? proj(project).analysis : null;
  const errors = analysis ? analysis.diagnostics.filter((d) => d.severity === 'error').length : 0;
  drawRunArrow(errors > 0);
  $('btn-run').classList.toggle('broken', errors > 0);
  $('btn-run').title = !project ? 'Ce workspace ne contient aucun projet'
    : errors > 0 ? `Le projet actif, « ${project} », contient des erreurs : voir l'onglet Erreurs`
      : `Compiler puis exécuter le projet actif, « ${project} » (F5)`;
  $('btn-build').title = project ? `Compiler « ${project} » sans l'exécuter (Ctrl+B)` : 'Compiler sans exécuter (Ctrl+B)';
  $('run-label').textContent = !running ? RUN_LABELS[0] : S.job.phase === 'run' ? RUN_LABELS[2] : RUN_LABELS[1];
}

// Le bouton d'exécution change de libellé pendant qu'il travaille. Sa largeur, elle, ne change pas :
// c'est celle du plus long des trois, mesurée une fois. Sans cela la barre d'outils, qui passe à la
// ligne quand elle manque de place, gagnait une ligne le temps d'une compilation à certaines largeurs
// de fenêtre, et toute la page sautait.
const RUN_LABELS = ['Exécuter', 'Compilation…', 'Exécution…'];

function settleRunLabel() {
  const label = $('run-label');
  let widest = 0;
  for (const text of RUN_LABELS) {
    label.textContent = text;
    widest = Math.max(widest, label.getBoundingClientRect().width);
  }
  label.textContent = RUN_LABELS[0];
  label.style.minWidth = Math.ceil(widest) + 'px';
}

// Le projet actif se choisit aussi dans la barre d'outils, à côté du bouton qui le lance.
function renderProjects() {
  const sel = $('sel-project');
  const list = S.info?.projects || [];
  sel.replaceChildren();
  if (!list.length) sel.append(h('option', { value: '' }, 'Aucun projet'));
  for (const p of list) sel.append(h('option', { value: p.name }, p.name));
  sel.value = activeProject() || '';
  sel.disabled = !list.length || S.job.running;
}

function renderToolchains() {
  const sel = $('sel-toolchain');
  const list = S.info?.toolchains || [];
  sel.replaceChildren();
  if (!list.length) sel.append(h('option', { value: '' }, 'Aucun compilateur trouvé'));
  for (const t of list) sel.append(h('option', { value: t.id, title: t.path }, t.name));
  sel.append(h('option', { value: '__refresh' }, 'Rechercher à nouveau…'));
  const wanted = S.info?.settings?.toolchain;
  sel.value = list.some((t) => t.id === wanted) ? wanted : (list[0]?.id ?? '');
  $('chk-debug').checked = !!S.info?.settings?.debug;
}

async function save() {
  const doc = editedDoc();   // le VI de l'onglet, ou celui dont la page montre les macros (0.28)
  if (!doc || !doc.dirty) return;
  try {
    await saveDoc(doc);
    setStatus('Enregistré', 'good');
  } catch (err) {
    reportError(err);
  }
}

// Aide-mémoire des gestes : ce que l'on fait à la souris, puis au clavier.
function showHelp() {
  const rows = (list) => h('dl', { class: 'help-list' }, list.map(([k, v]) => [h('dt', {}, k), h('dd', {}, v)]));
  showInfo('Gestes et raccourcis', h('div', { class: 'help' },
    h('h4', {}, 'Construire un diagramme'),
    rows([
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
    ]),
    h('h4', {}, 'Menu de pose (clic droit sur la feuille)'),
    rows([
      ['Saisir quelques lettres', 'cherche dans les noms, les mots-clés et les familles ; Entrée pose le premier résultat'],
      ['« Derniers posés »', 'les blocs posés le plus récemment, d\'où qu\'ils viennent : un clic les repose'],
      ['Tuile d\'une famille', 'sa plaque s\'ouvre à côté dès que le pointeur s\'y attarde, ou au clic ; ses blocs y sont rangés en sous-groupes'],
      ['Les deux boutons à droite du champ', 'présentent le menu en tuiles ou en liste repliable ; le choix se retient'],
      ['Flèches, Entrée, Échap', 'parcourent les tuiles et les blocs, ouvrent une famille ou posent le bloc, reviennent d\'un pas'],
    ]),
    h('h4', {}, 'Blocs'),
    rows([
      ['Clic droit sur un bloc, « Remplacer par… »', 'met un autre bloc à sa place, de sa famille ou d\'une autre : ses fils suivent, et ceux qui ne le peuvent pas sont annoncés'],
      ['« Ajouter une entrée », « Retirer la dernière entrée »', 'sur Additionner, Multiplier, Max et min, Et, Ou, Concaténer, Concaténer des tableaux, Construire un tableau'],
      ['« Ajouter un indice », « Ajouter un champ »…', 'sur Indexer un tableau, Remplacer un élément, Sous-tableau, Sous-chaîne, Code d\'un caractère et les blocs de bits : chaque exemplaire a ses entrées et sa sortie ; un indice non câblé prend celui qui suit le précédent'],
      ['Poignée sous un tel bloc', 'se tire vers le bas pour ajouter des entrées, vers le haut pour en retirer'],
      ['« Placer dans », dans ce menu', 'entoure la sélection d\'une boucle, d\'une condition, d\'une séquence ou d\'une gestion d\'erreur'],
      ['Clic droit sur le bord d\'une boucle, « Remplacer par »', 'en fait une boucle While, For ou cadencée ; tunnels, registres et contenu restent'],
    ]),
    h('h4', {}, 'Workspace et projets'),
    rows([
      ['Projet actif, en gras dans l\'arborescence', 'celui que compilent F5 et Ctrl+B, quel que soit l\'onglet affiché'],
      ['Clic droit sur un projet', 'en fait le projet actif, le renomme, le duplique, ouvre son dossier, le supprime'],
      ['Clic droit sur un VI', 'l\'ouvre, en fait le VI principal, le renomme, le duplique, le supprime'],
      ['Bouton « ⋯ » du panneau Workspace', 'ajoute un exemple, importe un projet, ouvre ou crée un autre workspace'],
      ['Chevron ▸ devant un VI', 'montre ou replie les sous-VI qu\'il appelle'],
      ['Supprimer', 'déplace dans la corbeille du workspace, le dossier « .corbeille » : rien n\'est effacé'],
      S.info?.quitWithWindow
        ? ['Fermer la fenêtre de l\'éditeur', 'arrête Filaire, et le programme en cours avec lui ; une modification non enregistrée le fait demander d\'abord']
        : ['Arrêter Filaire', 'Ctrl+C dans sa console, ou la fermer'],
    ]),
    h('h4', {}, 'Variables'),
    rows([
      ['Variable', 'une valeur qui porte un nom : on l\'écrit à un endroit du diagramme, on la lit à un autre, sans fil entre les deux'],
      ['Clic sur le chevron ▾, ou double-clic', 'liste les variables : en choisir une, ou saisir un nom (un nom existant désigne la même variable)'],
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
    ]),
    h('h4', {}, 'Sous-VI'),
    rows([
      ['Tirer un cadre sur le fond, clic gauche enfoncé', 'sélectionne les blocs qu\'il touche ; Maj + clic en ajoute ou en retire un'],
      ['Clic droit sur la sélection, « Créer un sous-VI à partir de la sélection… »', 'les blocs partent dans un nouveau VI, et un appel prend leur place : les fils coupés deviennent ses entrées et ses sorties'],
      ['Variable du VI que la sélection lit ou écrit', 'elle reste dans le VI : sa valeur entre dans le sous-VI, ou en sort, par un accès posé contre l\'appel'],
      ['Bloc resté dehors entre deux blocs de la sélection', 'la sélection est refusée, avec son nom : ajoutez-le, ou retirez ce qu\'il alimente'],
      ['Message orange après la création', 'ce que le sous-VI change : un ordre d\'exécution, l\'ordre des sorties du VI, l\'effet d\'une erreur ; Ctrl+Z revient en arrière'],
    ]),
    h('h4', {}, 'Nœud de code C++'),
    rows([
      ['« Nœud de code C++ », parmi les structures', 'un bloc dont on écrit le corps en C++ : ses entrées et ses sorties sont des variables du code'],
      ['Double-clic sur le nœud', 'ouvre son texte ; Tab indente, Ctrl+Entrée ou un clic ailleurs valide, Échap abandonne'],
      ['Ctrl+Espace, dans le texte', 'propose ce que le code peut nommer : ses broches, les macros et les macros-fonctions du projet et du VI ; Entrée ou Tab insère'],
      ['Clic droit sur le nœud', 'ajoute une entrée ou une sortie, lui donne un titre'],
      ['Clic droit sur une de ses broches', 'change son nom (le texte suit) ou son type, la monte, la descend, la retire'],
      ['Coin bas droit', 'le redimensionne'],
      ['« return », dans le texte', 'termine le code du nœud, pas le VI ; une ligne « #include <…> » remonte en tête du fichier'],
      ['Erreur du compilateur', 'revient sur le bloc d\'où vient la ligne fautive et, pour un nœud de code, sur la ligne de son texte ; un clic sur l\'erreur l\'ouvre à cet endroit'],
    ]),
    h('h4', {}, 'Structures'),
    rows([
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
      ['Coin bas droit d\'une structure', 'la redimensionne'],
    ]),
    h('h4', {}, 'Ordre et choix d\'exécution'),
    rows([
      ['Séquence', 'exécute ses cadres dans l\'ordre, côte à côte ou empilés'],
      ['Tirer un fil d\'un cadre à un cadre suivant', 'y fait passer la valeur : un passage, carré marqué d\'un chevron, se pose sur le trait de séparation'],
      ['Clic droit sur une sortie, dans une séquence', '« Passer cette valeur aux cadres suivants » : elle attend sur leur bord gauche quand la séquence est empilée'],
      ['Trait entre deux cadres', 'se tire pour élargir le cadre de gauche'],
      ['Condition', 'aiguille sur un booléen, ou sur un entier ou une chaîne : des valeurs par cas, et un cas par défaut'],
      ['Double-clic sur la légende d\'une condition', 'saisit les valeurs du cas affiché : 1, 2, 3 ou marche, "arrêt, net"'],
      ['Désactivation', 'met du code de côté, hachuré, sans le supprimer ; un clic sur son état l\'active ou la désactive'],
      ['Désactivation « selon Débogage »', 'exécute son cadre Actif quand la case Débogage est cochée, son cadre Inactif sinon'],
      ['Boucle While, « Continuer si vrai »', 'inverse le sens de sa condition (propriétés, ou clic droit sur le bord)'],
    ]),
    h('h4', {}, 'Temps et erreurs'),
    rows([
      ['Boucle cadencée', 'un tour par période ; ses bornes de droite se relisent à chaque tour : ms (période), N (tours), 0 (remise à zéro), ■ (arrêter)'],
      ['Bornes i, t et ! d\'une boucle cadencée', 'le numéro du tour, l\'instant prévu de son début en millisecondes, et s\'il a commencé en retard'],
      ['Gestion d\'erreur', 'trois cadres : Essayer, En cas d\'erreur, Dans tous les cas ; les flèches de la légende passent de l\'un à l\'autre'],
      ['Bornes # et ab du cadre « En cas d\'erreur »', 'le code et le message de l\'erreur attrapée ; ↑ la relance'],
      ['Cadre « En cas d\'erreur » vide', 'l\'erreur n\'est pas attrapée : elle continue après « Dans tous les cas »'],
      ['Bloc « Lever une erreur »', 'interrompt l\'exécution ; sans rien pour l\'attraper, le programme s\'arrête en l\'affichant'],
    ]),
    h('h4', {}, 'Tableaux'),
    rows([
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
    ]),
    h('h4', {}, 'Matrices, propriétés et méthodes'),
    rows([
      ['Fil double, brun', 'porte une matrice : une valeur à part entière, toutes ses rangées de même longueur, qui ne forme pas de tableau'],
      ['Additionner, Soustraire, Multiplier, Diviser une matrice', 'le calcul matriciel : A + B, A × B le produit, A × v, k × A, A ÷ k ; A + k ajoute k à chaque élément'],
      ['Matrice câblée sur un autre bloc numérique', 'calcule sur chacun de ses éléments : le résultat est un tableau'],
      ['Tableau à deux dimensions sur une entrée de matrice', 'converti (un point sur l\'entrée) ; une matrice sur une entrée de tableau aussi'],
      ['« Propriétés d\'une matrice », « d\'un complexe »', 'une sortie par propriété : Lignes, Colonnes, Déterminant…, Partie réelle, Module… ; choisies dans les propriétés du nœud, une de plus en l\'étirant'],
      ['« Méthode d\'une matrice », « d\'un complexe »', 'Transposer, Inverser, Résoudre, Élément…, Conjugué, Puissance : la méthode se choisit dans les propriétés du nœud'],
    ]),
    h('h4', {}, 'Console et onglets'),
    rows([
      ['Champ sous la console', 'envoie au programme en cours la ligne saisie, à la touche Entrée ; il prend le clavier quand le programme pose une question'],
      ['« Fin de saisie », ou Ctrl+D dans le champ vide', 'dit au programme qu\'il n\'y a plus rien à lire'],
      ['Flèches haut et bas, dans ce champ', 'rappellent les lignes déjà envoyées'],
      ['Clic droit sur un onglet', 'le ferme, ferme les autres, ceux de droite, ceux qui n\'ont pas de modification, ou tous ; l\'enregistre ; montre son VI dans l\'arborescence'],
      ['Clic du milieu sur un onglet', 'le ferme'],
    ]),
    h('h4', {}, 'Se déplacer'),
    rows([
      ['Molette', 'zoom autour du pointeur'],
      ['Bouton du milieu, ou Espace + glisser', 'déplace la vue'],
      ['F', 'affiche tout le diagramme'],
      ['O', 'numérote tous les blocs dans l\'ordre où ils s\'exécutent'],
    ]),
    h('h4', {}, 'Clavier'),
    rows([
      ['F5', 'compiler puis exécuter le projet actif'],
      ['Ctrl+B', 'compiler sans exécuter'],
      ['Ctrl+S', 'enregistrer le VI'],
      ['Ctrl+Z, Ctrl+Y', 'annuler, rétablir'],
      ['Ctrl+C, Ctrl+X, Ctrl+V, Ctrl+D', 'copier, couper, coller, dupliquer'],
      ['Ctrl+A, Suppr, flèches', 'tout sélectionner, supprimer, décaler la sélection'],
    ])));
}

$('btn-help').addEventListener('click', showHelp);
$('btn-save').addEventListener('click', save);
$('btn-undo').addEventListener('click', () => activeDoc()?.undo());
$('btn-redo').addEventListener('click', () => activeDoc()?.redo());
$('btn-run').addEventListener('click', () => build(true));
$('btn-build').addEventListener('click', () => build(false));
$('btn-stop').addEventListener('click', () => stopJob());
$('chk-debug').addEventListener('change', (e) => saveSettings({ debug: e.target.checked }).catch(reportError));
$('sel-project').addEventListener('change', (e) => setActiveProject(e.target.value).catch((err) => {
  reportError(err);
  renderProjects();   // le choix refusé ne reste pas affiché
}));
$('sel-toolchain').addEventListener('change', async (e) => {
  try {
    if (e.target.value === '__refresh') {
      await api.refreshToolchains();
      await loadState();
      setStatus(S.info.toolchains.length ? 'Compilateurs mis à jour' : 'Aucun compilateur trouvé', S.info.toolchains.length ? 'good' : 'bad');
    } else {
      await saveSettings({ toolchain: e.target.value });
    }
  } catch (err) {
    reportError(err);
  }
});

// ---------------------------------------------------------------------------------------------
// Événements de l'état
// ---------------------------------------------------------------------------------------------

on('state', () => {
  renderToolchains();
  renderProjects();
  renderTabs();
  updateToolbar();
  if (activeDoc()) view.render();   // les variables globales du projet ont pu changer
});

on('active', () => {
  const doc = activeDoc();
  const tab = activeTab();
  // Une page de projet prend la place de la feuille.
  $('canvas-wrap').hidden = !!activePage();
  $('page').hidden = !activePage();
  view.setDoc(doc);
  renderTabs();
  updateToolbar();
  document.title = tab ? `${tab.name} — ${tab.project} — Filaire` : 'Filaire';
});

on('doc', (doc) => {
  if (doc === activeDoc()) view.render();
  renderTabs();
  updateToolbar();
  scheduleCheck(doc.project);
});

on('doc-saved', () => {
  renderTabs();
  updateToolbar();
});

on('analysis', (project) => {
  if (activeDoc()?.project === project) view.render();
  updateToolbar();
});

// La page d'un projet peut rester ouverte alors que le projet a disparu du workspace.
on('state', () => {
  const page = activePage();
  if (page && !S.info.projects.some((p) => p.name === page.project)) closeTab(S.active);
});

on('job', () => {
  updateToolbar();
  renderProjects();
  if (S.job.running) setStatus(S.job.phase === 'run' ? 'Exécution en cours' : 'Compilation en cours', 'busy');
  else setStatus(S.job.ok ? (S.job.run ? 'Programme terminé' : 'Compilation réussie') : 'Terminé avec une erreur', S.job.ok ? 'good' : 'bad');
});

on('build-refused', () => setStatus('Le projet contient des erreurs', 'bad'));

// ---------------------------------------------------------------------------------------------
// Clavier
// ---------------------------------------------------------------------------------------------

document.addEventListener('keydown', (e) => {
  const t = e.target;
  const editing = t.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName);
  const mod = e.ctrlKey || e.metaKey;
  const key = e.key.toLowerCase();

  // Raccourcis valables partout, même pendant une saisie.
  if (mod && key === 's') {
    e.preventDefault();
    if (editing) t.blur();   // valide le champ en cours avant d'enregistrer
    setTimeout(save, 0);
    return;
  }
  if (e.key === 'F5') {
    e.preventDefault();
    build(true);
    return;
  }
  if (mod && key === 'b') {
    e.preventDefault();
    build(false);
    return;
  }

  if (editing || document.querySelector('.backdrop, .menu')) return;
  // La page des macros d'un VI (0.28) : Ctrl+Z et Ctrl+Y y annulent et rétablissent dans le VI.
  const page = !activeDoc() ? editedDoc() : null;
  if (page && mod && (key === 'z' || key === 'y')) {
    e.preventDefault();
    if (key === 'z' && !e.shiftKey) page.undo();
    else page.redo();
    return;
  }
  const doc = activeDoc();
  if (!doc) return;

  // Un fil câblé au clic : Échap l'abandonne, Retour arrière retire son dernier point d'ancrage, Suppr
  // supprime le fil qu'on a décroché d'une entrée. Un raccourci qui changerait le diagramme
  // l'abandonne d'abord.
  if (view.wiring) {
    if (e.key === 'Escape') {
      e.preventDefault();
      view.cancelWiring();
      return;
    }
    if (e.key === 'Backspace') {
      e.preventDefault();
      view.dropAnchor();
      return;
    }
    if (e.key === 'Delete') {
      e.preventDefault();
      view.deleteWiring();
      return;
    }
    if (mod || e.key.startsWith('Arrow')) view.cancelWiring();
  }

  if (mod && key === 'z' && !e.shiftKey) {
    e.preventDefault();
    doc.undo();
    return;
  }
  if (mod && (key === 'y' || (key === 'z' && e.shiftKey))) {
    e.preventDefault();
    doc.redo();
    return;
  }

  // Les raccourcis du diagramme ne s'appliquent pas quand le clavier est dans un panneau.
  if (t.closest?.('#dock, #right, #left')) return;

  if (mod && key === 'a') {
    e.preventDefault();
    view.selectAll();
  } else if (mod && key === 'c') {
    if (!String(window.getSelection())) view.copy();
  } else if (mod && key === 'x') {
    e.preventDefault();
    view.cut();
  } else if (mod && key === 'v') {
    e.preventDefault();
    view.paste();
  } else if (mod && key === 'd') {
    e.preventDefault();
    view.duplicate();
  } else if (e.key === 'Delete' || e.key === 'Backspace') {
    e.preventDefault();
    view.deleteSelection();
  } else if (e.key === 'Escape') {
    view.disarm();
    view.cancelDrag();
  } else if (key === 'f' && !mod) {
    view.fit();
  } else if (key === 'o' && !mod) {
    view.setShowOrder(!view.showOrder);
  } else if (e.key === 'ArrowLeft' || e.key === 'ArrowRight' || e.key === 'ArrowUp' || e.key === 'ArrowDown') {
    e.preventDefault();
    const step = 10;
    view.nudge(e.key === 'ArrowLeft' ? -step : e.key === 'ArrowRight' ? step : 0, e.key === 'ArrowUp' ? -step : e.key === 'ArrowDown' ? step : 0);
  } else if (e.key === ' ') {
    e.preventDefault();
    view.spaceDown = true;   // Espace maintenu + glisser : déplace la vue
  }
});

document.addEventListener('keyup', (e) => {
  if (e.key === ' ') view.spaceDown = false;
});

window.addEventListener('blur', () => {
  view.spaceDown = false;
});

// Fermer la fenêtre avec des modifications en cours, ou pendant qu'un programme tourne (il s'arrêterait
// avec Filaire, quand l'outil s'arrête avec sa fenêtre), demande confirmation.
window.addEventListener('beforeunload', (e) => {
  if (S.tabs.some((d) => d.dirty) || S.job?.running) {
    e.preventDefault();
    e.returnValue = '';
  }
});

// ---------------------------------------------------------------------------------------------
// Démarrage
// ---------------------------------------------------------------------------------------------

settleRunLabel();
startPresence();

(async () => {
  try {
    await loadState();
    await restoreSession();
    if (!S.tabs.length) emit('active');
    for (const t of S.info.toolchains) {
      if (t.hint) emit('console', { k: 'err', t: t.hint });
    }
    if (!S.info.toolchains.length) {
      showDockTab('console');
      emit('console', {
        k: 'err',
        t: 'Aucun compilateur C++ trouvé. Installez MinGW-w64 (g++), LLVM (clang++) ou Visual Studio, ajoutez-le au PATH, '
          + 'puis choisissez « Rechercher à nouveau… » dans la liste Compilateur.',
      });
    }
  } catch (err) {
    reportError(err);
  }
})();
