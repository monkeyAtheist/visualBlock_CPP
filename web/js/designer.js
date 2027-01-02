// designer.js — l'éditeur de la vue web d'un projet (« UI designer ») : son canevas, et la fiche de ce qu'on y choisit.
//
// L'onglet « IHM » montre le modèle de la vue (ihm/<vue>/vue.ihm.json) : dans la boîte à outils de l'éditeur, à gauche
// (toolbox.js, elementpalette.js), les variables du VI principal, les variables globales du projet et les éléments qu'on
// peut poser ; au milieu, la fenêtre du programme, où ils se posent, se déplacent et se
// redimensionnent ; à droite (inspector.js), la fiche de la fenêtre ou de l'élément choisi. Le canevas est dessiné par le
// code qui dessine la vue dans le programme (viewsheet.js) : ce qu'on voit ici est ce que la fenêtre montrera, aux valeurs
// près. Comme un VI, le modèle se modifie, s'annule (Ctrl+Z) et s'enregistre (Ctrl+S, et avant chaque compilation) ;
// l'onglet « Erreurs » en parle avant même qu'il soit enregistré.
//
// Sous sa barre, l'onglet a des sous-onglets : « Dessin », le canevas ; « Style » et « Script », la feuille de style et le
// script que la page charge une fois la vue dessinée (perso.css, perso.js), écrits dans l'éditeur de code (editor.js,
// weblang.js). Le canevas applique la feuille de style telle qu'elle est écrite, enregistrée ou non. Une vue dont la page
// est écrite à la main a les siens : sa page, et les autres textes de son dossier. Ils s'enregistrent avec le modèle.
//
// Une vue peut avoir plusieurs écrans : la fenêtre du programme en montre un à la fois. Le canevas en dessine un, avec
// ce qui est sur tous ; leurs onglets sont au-dessus du canevas, et « + » en ajoute un (« Les écrans », plus bas).
//
// Le programme peut avoir plusieurs fenêtres, comme les panels de LabWindows/CVI. Le canevas est leur planche : celle du
// programme est à son coin, les autres là où on les pose, à côté ou dessous, et il défile jusqu'à elles (« Les fenêtres »).
//
// Un panneau, des onglets contiennent d'autres éléments : on les y dépose, et ils se déplacent, se copient et se
// suppriment avec eux. D'onglets, le canevas montre le contenu d'un seul : celui qu'on clique (« Les conteneurs »).
//
// Un élément à soi (« Mes éléments ») s'y pose comme un autre, et ses pièces le suivent : un clic le choisit entier, un second
// ce qu'on vise dedans (ownmodel.js, ownsheet.js). Il se compose ici aussi, dans une page à lui (ownpage.js) : un canevas sans
// fenêtre ni écrans, où les valeurs de l'élément tiennent lieu de variables.
//
// Une barre de menus se colle à un bord de la fenêtre, ou de l'intérieur du conteneur qui la tient, et y reste quand
// leur taille change. Sa fiche règle ses menus et leurs articles, un à la fois ; le canevas déroule le menu qu'on règle
// (« Les barres de menus »).
//
// Ce que la page garde d'un onglet à l'autre est dans son objet (store.js, ViewPage) : son modèle, ses éléments choisis,
// son zoom, le sous-onglet montré, l'écran dessiné, la fenêtre courante, jusqu'où le canevas est défilé, l'onglet montré de
// chacun de ses éléments « onglets », l'entrée réglée de chacune de ses barres de menus, ses textes.

import { h, put, snap, clamp, clone } from './util.js';
import { heldIn } from './held.js';
import {
  S, on, emit, proj, docs, activePage, projectInfo, projectType, reportError, reveal, viewLoaded, reloadView, changeView as changeModel, undoView, closeTabs,
  viewText, reloadViewText, viewTextEdited, viewTextWritten, openVi, isTextProject, codeOf,
} from './store.js';
import { api } from './api.js';
import { field, fieldGroup, textInput, select, remark, listTools, arrangeButtons } from './fields.js';
import { showMenu, toast, askConfirm, askForm } from './dialogs.js';
import { viewBar, fillBar, barModes, barGroup, barButton, barGap } from './bar.js';
import { ask } from './ask.js';
import { addToolbox, renderToolbox } from './toolbox.js';
import { DRAG, CONTROLS, INDICATORS, elementFamilies, variableRow, drawPalette, droppedOn, comesWith, freeSpot, dropSpot, askVariable, askValue, placeAccess } from './elementpalette.js';
import { attachEditor, renderProblems, closeEditorPopups } from './editor.js';
import { webLanguage, cssRehomed, cssLoads } from './weblang.js';
import { helpButton } from './help.js';
import { GRID, rectOf, extentOf, initialOf, placeOn, originOn, innerOn, holderUnder, withHeld, outermostOf, holdChain } from './sheet.js';
import { TREE_ROOT, pageTree } from './pagetree.js';
import { WHENS, isPlot, isKey, hasScale, defaultPlot, onPanel, actionOf, actionsFor, actionHelp } from './elements.js';
import {
  globalRemark, tabTools, placeFields, extraFields, formHas, bornWith, drawnFields, lookFields, labelFields, stateFields, partAt, showPart, keepPart, markParts, withZones,
} from './elementfields.js';
import { callbackFields, callbackItems, callbackOf, choiceBound } from './callbacks.js';
import { ruleFields } from './ruleedit.js';
import { CODE_STEMS, codeItems, codeForm, codeStem, freeCode, bothRoles, valueTypes, valueType, typeName, firstChoices, recast, reranked, ownToCode, codeToOwn } from './codeui.js';
import { inCode, partLine, valueFields, partsFields, functionFields, functionItems, articleFunction, headerFields } from './codesheet.js';
import { idProblem, isItemName } from './doc.js';
import { firstBranches, formStart } from './treeedit.js';
import { keepDocked, shownEntryOf, showEntry, entryAt, addMenu, addArticle, firstMenus, saysArticle, editEntry, entryFields, dockFields } from './menuedit.js';
import {
  popupsOf, popupSaid, popupFields, popupLeads, leadToFirst, lostLead, popupCaptions, popupTabs, markFront, parentChoices, leavePopups, renamePopup, shiftPopups, eachLead, boardSpot, placePopup,
  saysHeld, contentOf, scrollAtEdges,
} from './popupedit.js';
import {
  isBlock, isWrapper, addValue, valuesShown, keepRoles, settled, newBlock, valueNames, valueAt, clickedIn, deeperIn, blocksAround, copyNames, newNames, followNames, blocksOf, tidyBlocks, resizeBlock,
} from './ownmodel.js';
import { initOwn, ownElements, ownFamily } from './ownelements.js';
import { openOwn, ownPageFields, ownValueFields } from './ownpage.js';
import { trialFields, trialView } from './trial.js';
import { poseOwn, linkOwn, dropOnOwn, ownTitle, ownFields, pieceFields, waitingSaid, blocksSaid, ownEntries, ownButtons, tileEntries } from './ownsheet.js';
import { isSignal } from './plot.js';
import { isDark } from './theme.js';
import { splitType, isIntBase, isFloatBase, isEnum, isCluster, isDict, typeLabel, typeAbbr, defaultValue } from './types.js';
import {
  FORMS, DECORS, isDecor, viewItems, drawView, roleIn, roleChosen, namesGlobal, variableOf, formsFor, nameOf, moreChoices, moreOf, sizeOf, boxSize, tabRank, movesScreen, screensOf,
  screenTo, holds, holdersOf, paintOrder, pagesOf, pageIn, sideOf, HOLD_DEPTH, onEveryScreen, decorBinds, menusOf, dockedRect, isDocked, eachBarRoom,
  innerRoom, unfoldIn, isPopup, POPUP_MAIN, POPUP_CLOSE, opensPopup, movesPopup, parentsOf, windowsOf, popupTitle, popupFrame, placeBox, LEADS, leadSaid,
} from './viewsheet.js';
import { pathOfVariable } from './files.js';
import { isDrawn, canTurn, angleOf } from './decor.js';
import { seenAt, seenFrom, leastOf, withinEdges, pullStep, keepCorner, turnFrom } from './turning.js';
import { followed } from './rules.js';
import { pickPath, pickPage } from './pathpick.js';
import { buildPreview, showPreview, hidePreview, restartPreview } from './preview.js';
import { KIT_MODULE, saidOf, pageOf } from './viewpage.js';
import { aligned, axisOf, sized, spread, stepOnGrid, readingOrder, arrangeGroups, arrangeItems } from './viewgeom.js';

let root = null;        // #page
let ui = null;          // ce qui est construit une fois : la barre, le canevas
let shown = null;       // la page montrée
let els = new Map();    // nom de l'élément -> { it, box, handle }
let drawn = '';         // ce qui était dessiné : rien n'est refait si rien n'a changé
let clip = [];          // ce que Ctrl+C a copié
let clipCoded = false;  // … de l'IHM d'un projet textuel
let barred = '';        // ce que la barre montrait
let styled = '';        // ce que la feuille de style du canevas contenait
const images = new Map();   // « projet, fichier, taille » -> la promesse de l'adresse de l'image, lue par l'API
const urls = new Map();     // … -> cette adresse, une fois l'image lue

const ZOOMS = [['0.5', '50 %'], ['0.75', '75 %'], ['1', '100 %'], ['1.5', '150 %'], ['2', '200 %']];
// Le début du nom d'un élément neuf : « bouton1 », « graphe2 »… C'est aussi son identifiant dans la page (« #bouton1 »).
// Des onglets sont un « classeur » : « onglets » est déjà le nom d'une barre d'écrans.
const NAMES = {
  button: 'bouton', switch: 'interrupteur', check: 'case', led: 'voyant', field: 'champ', slider: 'glissiere', bar: 'barre', select: 'choix', text: 'texte',
  list: 'liste', group: 'groupe', chart: 'graphe', graph: 'graphe', xy: 'graphe', label: 'libelle', frame: 'cadre', image: 'image', html: 'bloc',
  nav: 'onglets', goto: 'aller', rocker: 'bascule', toggle: 'levier', lit: 'bouton', knob: 'rotatif', gauge: 'cadran', tank: 'reservoir', thermo: 'thermometre',
  big: 'afficheur', seven: 'afficheur', clock: 'horloge', picture: 'image', web: 'page', panel: 'panneau', tabs: 'classeur', menu: 'menus', table: 'tableur', tree: 'arbre',
  files: 'explorateur', line: 'trait', shape: 'forme', popup: 'fenetre',
};
// … et de ce qui s'ajoute à un élément, ou à la vue. Dans un projet textuel, tous ces noms servent au code : ils sont en anglais.
const STEMS = { screen: 'ecran', tab: 'onglet', menu: 'menu', article: 'article', branch: 'branche' };
const stemsOf = (page) => (coded(page) ? CODE_STEMS : STEMS);
// Ce que montre un élément qui n'attend pas de variable, tant qu'il n'en a pas (viewItems, « alone ») : ce que sa fiche en dit, sous
// son titre ; puis une remarque, et son « ? ».
const ALONE_SAYS = {
  clock: ['l\'heure du PC', 'Montre l\'heure du PC', 'Liée à un nombre, une horloge montre l\'instant qu\'il dit, en secondes : ce que rend le bloc « Horodatage ».'],
  web: ['une page', 'Montre la page de sa fiche',
    'Lié à un texte que le diagramme écrit, un cadre web montre ce qu\'il dit : l\'adresse d\'un site, le chemin d\'une page, du HTML. Tant que ce texte est vide, il montre la page de sa fiche.'],
};
const IMAGES = /\.(png|jpe?g|gif|svg|webp|bmp|ico)$/i;
// La feuille de style et le script d'une vue dessinée : la page du programme les charge, s'ils sont dans son dossier.
const OWN_STYLE = 'perso.css';
const OWN_SCRIPT = 'perso.js';
// L'icône de la fenêtre du programme, dans le dossier de la vue.
const ICON = 'favicon.ico';
// Les textes du dossier d'une vue écrite à la main que l'onglet ouvre.
const TEXTS = /\.(css|js|mjs|html?|json)$/i;
// Au-delà, un texte n'est plus recoloré à chaque frappe : il s'édite tel quel.
const COLOR_MAX = 200000;
// Le sous-onglet qui joue la page de la vue sans compiler (preview.js) : sa clé n'est le nom d'aucun fichier.
const PREVIEW = 'preview';

const mine = () => (activePage()?.kind === 'view' && activePage().loaded ? activePage() : null);
const fieldsOf = (page) => (name) => projectType(page.project, name)?.fields || [];
const zoomOf = (page) => (ZOOMS.some(([z]) => Number(z) === page.zoom) ? page.zoom : 1);
const itemsOf = (page) => (Array.isArray(page.model.items) ? page.model.items : []);
// L'IHM d'un projet textuel : ses éléments ne se lient à aucune variable, chacun porte sa valeur, que le code lit et écrit par son nom
// (codeui.js) ; ses gestes appellent des fonctions (codesheet.js).
const coded = (page) => isTextProject(page.project);
// Des éléments du modèle, prêts à dessiner : liés à leur variable, ou à leur propre valeur. vars : celles que la vue peut montrer.
const readied = (page, items, vars, names) => (coded(page) ? codeItems(items) : viewItems(items, vars, fieldsOf(page), names));
// La page de la vue est écrite à la main : le modèle la nomme, et le canevas n'a rien à dessiner.
const handWritten = (page) => !!page.model.page;
// Sa fenêtre est-elle une fenêtre de bureau — le programme la dessine lui-même, sans navigateur ? Sa feuille de style, son
// script et ses blocs de HTML ne s'y appliquent pas : le canevas ne les montre pas à l'œuvre non plus.
const desktop = (page) => page.model.window?.kind === 'desktop';
// Les images qu'une fenêtre de bureau sait lire, d'après leur nom (kDesktopImages, src/view.cpp).
const DESKTOP_IMAGES = /\.(png|bmp|jpe?g)$/i;
// Cette page garde-t-elle les éléments de l'outil — elle charge le module qui les dessine ? D'après son texte, s'il est lu
// ici ; sinon d'après ce que le serveur en a dit en lisant la vue.
const keepsElements = (page) => {
  const entry = page.texts.get(String(page.model.page));
  return entry?.loaded ? entry.text.includes(KIT_MODULE) : !!page.kit;
};
// La page d'un élément à soi : elle n'est l'IHM d'aucun projet.
const isOwn = (page) => page.own !== undefined;
const windowOf = (page) => {
  if (isOwn(page)) return page.room;
  const w = page.model.window || {};
  return { ...w, w: w.w > 0 ? w.w : 640, h: w.h > 0 ? w.h : 480 };
};
// L'écran que le canevas dessine, pour une vue qui en a plusieurs : le premier, tant qu'on n'en a pas choisi un autre.
// Rien : la vue n'a pas d'écrans — sa fenêtre n'en a qu'un, qui ne se nomme pas.
const screenOf = (page) => {
  const screens = screensOf(page.model);
  return screens.some((x) => x.id === page.screen) ? page.screen : screens[0]?.id || '';
};

// ------------------------------------------------------------------------------------------------------------------
// Les conteneurs
// ------------------------------------------------------------------------------------------------------------------

// Un panneau et des onglets contiennent d'autres éléments (viewsheet.js) : un élément dit ce qui le contient (« in ») et,
// dans des onglets, son onglet (« page ») ; sa place se compte depuis le coin de leur intérieur. Ce qui se fait d'un
// conteneur se fait de ce qu'il contient : le déplacer, le copier, le supprimer, le mettre sur un écran.

// Les éléments d'un modèle par leur nom (le premier, si deux portaient le même).
function namedItems(model) {
  const byId = new Map();
  for (const it of Array.isArray(model?.items) ? model.items : []) {
    if (it && typeof it.id === 'string' && !byId.has(it.id)) byId.set(it.id, it);
  }
  return byId;
}
// Ce qui contient quoi dans un modèle : nom d'un élément -> nom de son conteneur, selon les règles du cœur (holdersOf).
const insideOf = (model) => holdersOf(Array.isArray(model?.items) ? model.items : []);
// Chaque élément qui dit son conteneur y est-il ? Non, quand l'y mettre fermerait une boucle, ou lui donnerait plus de
// conteneurs autour de lui que le cœur n'en admet : le modèle garde alors ce qu'il était.
function holdsAll(model) {
  const byId = namedItems(model);
  return [...byId.values()].filter((it) => typeof it.in === 'string' && holds(byId.get(it.in)?.kind)).length === insideOf(model).size;
}

// Ces éléments, et tout ce qu'ils contiennent, à toute profondeur.
const withContents = (model, keys) => withHeld(insideOf(model), keys);
// Parmi ces éléments, ceux qu'aucun autre de la liste ne contient : ce qui est posé dans un conteneur choisi le suit.
const outermost = (model, keys) => outermostOf(insideOf(model), keys);

// L'onglet dont le canevas montre le contenu, pour des onglets : celui qu'on a cliqué, tant qu'ils l'ont ; sinon le premier.
function shownPageOf(page, holder) {
  const ids = pagesOf(holder).map((p) => p.id);
  const said = page.pages.get(holder.id);
  return ids.includes(said) ? said : ids[0] || '';
}

// Amène un élément sur le canevas : l'onglet de chaque « onglets » qui le contient, et l'écran de ce qui est tout en haut.
function bringUp(page, id) {
  const inside = insideOf(page.model);
  const byId = namedItems(page.model);
  let at = byId.get(id);
  if (!at) return;
  for (let k = inside.get(at.id); k !== undefined; k = inside.get(at.id)) {
    const holder = byId.get(k);
    if (holder.kind === 'tabs') page.pages.set(holder.id, pageIn(at, holder));
    at = holder;
  }
  if (at.screen && at.screen !== screenOf(page) && screensOf(page.model).some((x) => x.id === at.screen)) page.screen = at.screen;
}

// Sur le canevas, ce que la feuille sait dire de ses boîtes (sheet.js, que la face-avant d'un VI partage) : la place
// d'une balise sur la feuille, en pixels du modèle, où qu'elle soit posée ; le coin d'où se compte la place d'une boîte —
// celui de la fenêtre, ou celui de l'intérieur de son conteneur — ; l'intérieur qu'un conteneur montre ({ key, page, hold,
// x, y, w, h }) ; et le conteneur que vise un point de la fenêtre du navigateur — hors ceux qu'on écarte (skip).
const placeOf = (node) => placeOn(ui.sheet, node);
const originOf = (box) => originOn(ui.sheet, box);
const innerOf = (box) => innerOn(ui.sheet, els, box);
// Le panneau qui réunit les pièces d'un élément à soi ne se voit pas : il ne retient que les siennes. own : ceux où est ce qu'on
// déplace.
const holderAt = (clientX, clientY, skip = () => false, own = []) => holderUnder(ui.sheet, els, clientX, clientY,
  (box) => skip(box) || (isWrapper(els.get(box.dataset.key)?.it.item) && !own.includes(box.dataset.key)));

// Ce que le canevas montre : les éléments de cet écran, et ceux qui sont sur tous — ceux qui ne disent pas le leur, ou
// qui en nomment un que la vue n'a pas (le cœur les montre partout, et le dit). Ce qui est posé dans un panneau ou dans
// des onglets est sur l'écran de ce qui le contient ; d'onglets, le canevas ne montre que le contenu d'un seul.
function shownItems(page) {
  const items = itemsOf(page);
  const screens = screensOf(page.model);
  const screen = screenOf(page);
  const inside = insideOf(page.model);
  if (!screen && !inside.size) return items;
  const byId = namedItems(page.model);
  const onScreen = (it) => !screen || !it.screen || it.screen === screen || !screens.some((x) => x.id === it.screen);
  return items.filter((it) => {
    let at = it;
    for (let k = inside.get(at.id); k !== undefined; k = inside.get(at.id)) {
      const holder = byId.get(k);
      if (holder.kind === 'tabs' && pageIn(at, holder) !== shownPageOf(page, holder)) return false;
      at = holder;
    }
    return onScreen(at);
  });
}

// ------------------------------------------------------------------------------------------------------------------
// Les variables du VI principal, et les variables globales du projet
// ------------------------------------------------------------------------------------------------------------------

// Ce que le diagramme attend d'une variable dont il fait un chemin du disque (files.js), d'après l'analyse.
const pathIn = (said) => (said?.path ? { path: said.path, files: said.files } : {});

// Celles que la vue peut montrer : les entrées, les sorties et les variables locales du VI principal, dans l'ordre où il
// les déclare, puis les variables globales du projet (« scope: 'global' »), dans le leur.
// Le document du VI fait foi s'il est ouvert, enregistré ou non ; sinon, son fichier. Leur type est celui que l'analyse
// a résolu ; leur rôle, celui que la vue leur donne (roleIn). Une globale dont l'identifiant est aussi celui d'une variable
// du VI principal n'y est pas : la fenêtre ne les distinguerait pas, et le cœur refuse de la lier.
// Dans la page d'un élément à soi : ses valeurs.
function variablesOf(page) {
  if (isOwn(page)) return valuesShown(page.model.values);
  if (coded(page)) return codeOf(page).variables;   // celles de ses éléments
  const main = projectInfo(page.project)?.main;
  const doc = docs().find((d) => d.project === page.project && !d.cls && d.name === main);
  const analysed = proj(page.project).analysis?.vis?.[main]?.vars || {};
  const declared = doc ? doc.variables : page.declared;
  const list = [];
  for (const v of declared) {
    if (!['in', 'out', 'inout', 'local'].includes(v.scope)) continue;
    const type = analysed[v.id]?.type || v.type;
    if (!onPanel(type)) continue;
    const item = { id: v.id, name: v.name, scope: v.scope, type, default: v.default, base: v.base, ...pathIn(analysed[v.id]) };
    item.role = roleIn(page.model, item);
    list.push(item);
  }
  for (const g of projectInfo(page.project)?.globals || []) {
    if (!onPanel(g.type) || declared.some((v) => v.id === g.id)) continue;
    const item = { id: g.id, name: g.name, scope: 'global', type: g.type, default: g.default, base: g.base, ...pathIn(proj(page.project).analysis?.globals?.[g.id]) };
    if (g.const) item.const = true;
    item.role = roleIn(page.model, item);
    list.push(item);
  }
  return list;
}

const isGlobal = (v) => v.scope === 'global';
// Le projet a des variables globales : ce que l'éditeur dit d'une variable introuvable parle alors d'elles aussi.
const hasGlobals = (page) => (projectInfo(page.project)?.globals || []).length > 0;
// Ce qu'est une variable, en un mot, dans la liste d'une fiche ; et ce qu'on y lit d'elle.
const scopeWord = (v) => (isGlobal(v) ? (v.const ? 'constante du projet' : 'globale') : v.scope === 'local' ? 'locale' : v.scope === 'out' ? 'sortie' : 'entrée');
// Dans un projet textuel, ce qu'un réglage peut suivre (« rules ») : la valeur d'un élément, que désigne son ID.
const codeValues = (page) => {
  const ids = new Set(itemsOf(page).map((it) => it.id));
  return variablesOf(page).filter((v) => ids.has(v.id));
};
const saidOfVariable = (page, v) => `${v.name} — ${typeAbbr(v.type)}${isOwn(page) ? '' : `, ${scopeWord(v)}`}`;

// ------------------------------------------------------------------------------------------------------------------
// Modifier le modèle
// ------------------------------------------------------------------------------------------------------------------

// Les barres de menus du modèle, dans l'ordre du dessin, chacune avec sa pièce (eachBarRoom, sheet.js) : la fenêtre, ou
// l'intérieur du conteneur qui la tient, moins les barres collées d'avant elle. Deux barres se voient ensemble dans le
// même conteneur — sur le même onglet —, ou sur la fenêtre, sur le même écran ou l'une des deux sur tous. visit(barre,
// pièce, où) la range s'il y a lieu, et dit si elle y est collée ; où : son conteneur et son onglet, en un texte.
function barRooms(model, visit) {
  const inside = insideOf(model);
  const byId = namedItems(model);
  const win = model.window || {};
  const holderOf = (bar) => byId.get(inside.get(bar.id));
  const whole = (bar) => {
    const holder = holderOf(bar);
    return holder ? innerRoom(holder) : { w: win.w > 0 ? win.w : 640, h: win.h > 0 ? win.h : 480 };
  };
  const together = (a, b) => {
    const holder = holderOf(a);
    if (holder !== holderOf(b)) return false;
    if (holder) return holder.kind !== 'tabs' || pageIn(a, holder) === pageIn(b, holder);
    return !a.screen || !b.screen || a.screen === b.screen;
  };
  eachBarRoom((Array.isArray(model.items) ? model.items : []).filter((it) => it?.kind === 'menu' && typeof it.id === 'string'), whole, together,
    (bar, room) => visit(bar, room, `${inside.get(bar.id) || ''}\n${bar.page || ''}`));
}

// La pièce d'une barre de menus, d'après le modèle tel qu'il est : { x, y, w, h }, comptée du coin de ce qui la tient.
function roomOf(model, item) {
  let found = { x: 0, y: 0, w: 0, h: 0 };
  barRooms(model, (bar, room) => {
    if (bar === item) found = room;
    return isDocked(bar, room);
  });
  return found;
}

// Modifie le modèle de la vue : fn le change en place, et le geste s'annule (store.js). Tout geste du designer passe par
// ici : une barre de menus collée à son bord y reste (keepDocked, menuedit.js), et ce qu'on a sorti d'un élément à soi, ou recopié à
// côté de lui, n'en est plus une pièce (tidyBlocks, ownmodel.js).
function changeView(page, fn) {
  return changeModel(page, (m) => keepDocked((visit) => barRooms(m, visit), () => {
    const was = blocksOf(m.items || []);
    fn(m);
    tidyBlocks(m.items || [], was);
    if (isOwn(page)) keepRoles(m.values, m.items);
  }));
}

// La vue choisit-elle encore le rôle de cette variable : locale ou globale, rien ne la montre et rien ne le dit ? but : les éléments
// qui ne comptent pas.
const roleOpen = (m, v, but = () => false) => roleChosen(v) && !(m.items || []).some((x) => !but(x) && !isDecor(x.kind) && variableOf([v], x.var))
  && !(Array.isArray(m.vars) ? m.vars : []).some((x) => variableOf([v], x.var));
// Une barre de menus, des onglets ne disent pas le rôle de leur variable : si rien d'autre ne le dit, elle devient une commande.
function commandOf(m, v) {
  if (v.role !== 'control' && roleOpen(m, v)) m.vars = [...(Array.isArray(m.vars) ? m.vars : []), { var: v.id, role: 'control' }];
}

// Donne sa taille à un élément. Les pièces d'un élément à soi s'étirent avec lui.
function sizeItem(items, key, size) {
  const item = items.find((x) => x.id === key);
  if (isBlock(item)) resizeBlock(items, key, size);
  else if (item) Object.assign(item, size);
}

function freeName(page, model, kind, control) {
  const taken = new Set((model.items || []).map((it) => it.id));
  if (coded(page)) return freeCode(codeStem(kind), taken);
  const stem = kind === 'field' && !control ? 'afficheur' : NAMES[kind] || 'element';
  for (let k = 1; ; k++) {
    if (!taken.has(stem + k)) return stem + k;
  }
}

// Ce que le canevas montre d'un rectangle de la planche, en pixels du modèle : tout, tant qu'il n'est pas à l'écran.
function seenOf(page, r) {
  if (!ui || !ui.sheet.isConnected) return r;
  const zoom = zoomOf(page);
  const sheet = ui.sheet.getBoundingClientRect();
  const view = ui.scroll.getBoundingClientRect();
  const cut = (v, low, size) => clamp(v / zoom, low, low + size);
  const x = cut(view.left - sheet.left, r.x, r.w);
  const y = cut(view.top - sheet.top, r.y, r.h);
  return { x, y, w: cut(view.right - sheet.left, r.x, r.w) - x, h: cut(view.bottom - sheet.top, r.y, r.h) - y };
}
const mainRect = (page) => {
  const win = windowOf(page);
  return { x: 0, y: 0, w: win.w, h: win.h };
};

// Une place libre pour un élément de cette taille, de haut en bas puis de gauche à droite, dans la fenêtre du programme ou
// dans l'intérieur d'une autre (home : innerOf) : d'abord dans ce que le canevas en montre, pour que l'élément posé se
// voie ; à défaut ailleurs ; à défaut, en cascade.
function freePlace(page, size, home = null) {
  const room = home || mainRect(page);
  const taken = [...els.values()].filter((e) => e.box.parentNode === (home ? home.hold : ui.sheet)).map((e) => rectOf(e.box));
  const k = itemsOf(page).length % 12;
  const seen = seenOf(page, room);
  return freeSpot(size, taken, [{ ...seen, x: seen.x - room.x, y: seen.y - room.y }, { x: 0, y: 0, w: room.w, h: room.h }])
    || { x: Math.min(2 + k, Math.max(0, Math.floor(room.w / GRID) - 4)) * GRID, y: Math.min(2 + k, Math.max(0, Math.floor(room.h / GRID) - 4)) * GRID };
}

// Où arrive une forme dans l'ordre du dessin : sous les éléments de son écran et de son conteneur, qu'elle ne cache pas, mais
// devant ce qui sert de fond — une plaque posée sur une autre se voit.
const GROUNDS = ['shape', 'frame', 'image', 'panel', 'tabs'];
function underItems(items, item) {
  const beside = (x) => (x.in || '') === (item.in || '') && (x.page || '') === (item.page || '') && (!x.screen || !item.screen || x.screen === item.screen);
  const k = items.findIndex((x) => beside(x) && !GROUNDS.includes(x.kind));
  return k < 0 ? items.length : k;
}

// Pose un élément : une forme de la palette ({ kind, role }), une variable ({ var }), qui arrive sous la forme qui lui
// convient, ou un élément à soi ({ element, images }), avec ses pièces (newBlock, ownmodel.js). at : où, sur la feuille ; à
// défaut, à une place libre de la fenêtre courante. into : le conteneur où il arrive (innerOf), s'il est lâché sur un panneau,
// sur des onglets, dans une autre fenêtre. L'élément posé est choisi.
function addItem(page, spec, at = null, into = null) {
  if (handWritten(page)) return;
  if (isPopup(spec.kind)) {
    addPopup(page);
    return;
  }
  const fields = fieldsOf(page);
  const home = at ? null : homeOf(page);
  let refused = false;
  changeView(page, (m) => {
    if (!Array.isArray(m.items)) m.items = [];
    let item;
    let probe;
    let held = [];   // les pièces d'un élément à soi
    if (spec.element) {
      [item, ...held] = newBlock(spec.element, { taken: m.items.map((x) => x.id), images: spec.images });
    } else if (spec.var) {
      const v = variablesOf(page).find((x) => x.id === spec.var);
      if (!v) return;
      // Une variable locale ou globale que rien ne montre encore prend le rôle demandé (une variable qu'on vient de créer).
      const fresh = roleOpen(m, v);
      const control = fresh && spec.role ? spec.role === 'control' : v.role === 'control';
      const kind = formsFor(v.type, control, fields)[0][0];
      item = { id: freeName(page, m, kind, control), kind, var: v.id, ...bornWith(kind) };
      if (roleChosen(v) && control) item.role = 'control';
      probe = { type: v.type, control, style: kind, props: item };
    } else {
      if (!(spec.kind in FORMS) && !isDecor(spec.kind)) return;
      const control = spec.role === 'control';
      const stems = stemsOf(page);
      item = { id: freeName(page, m, spec.kind, control), kind: spec.kind };
      if (coded(page) ? control && bothRoles(item) : !isDecor(spec.kind)) item.role = control ? 'control' : 'indicator';
      Object.assign(item, comesWith(spec));   // une barre debout, avec ses graduations ; une plaque en relief
      if (spec.kind === 'tree') item.nodes = firstBranches(stems.branch);
      if (spec.kind === 'select' && coded(page)) item.choices = firstChoices();
      if (spec.kind === 'label') item.text = 'Texte';
      if (spec.kind === 'html') item.html = '<p>Bloc de <b>HTML</b></p>';
      if (spec.kind === 'panel') item.text = 'Panneau';
      if (spec.kind === 'tabs') item.pages = [1, 2].map((k) => ({ id: stems.tab + k, title: `Onglet ${k}` }));
      if (spec.kind === 'menu') item.menus = firstMenus(stems);
      if (spec.kind === 'goto') {
        // « Suivant », d'office ; sur le dernier écran, où il ne mènerait nulle part, « Précédent ». Un bouton de fenêtre en
        // ouvre une ; dans une fenêtre, il la ferme.
        const list = screensOf(m);
        const within = at ? into && windowOfHolder(m, into.key) : home;
        if (spec.opens) item.to = (!within && leadToFirst(m.items)) || POPUP_CLOSE;
        else item.to = list.length > 1 && list[list.length - 1].id === screenOf(page) ? '-1' : '+1';
      }
      probe = readied(page, [{ ...item, x: 0, y: 0 }], [])[0];
      // Dans la page d'un élément à soi, ce qu'on pose apporte sa valeur.
      if (isOwn(page) && probe.loose && !probe.alone) item.var = addValue(m.values, probe.v.name, probe.type, control).id;
    }
    // Dans le conteneur visé, sur l'onglet qu'on y voit ; dans la fenêtre courante ; sinon sur l'écran qu'on dessine — une
    // barre d'écrans et une barre de menus, elles, sont d'office sur tous.
    const screen = screenOf(page);
    if (into && at) {
      item.in = into.key;
      if (into.page) item.page = into.page;
    } else if (home) item.in = home.key;
    else if (screen && !onEveryScreen(item.kind)) item.screen = screen;
    const size = probe ? sizeOf(probe) : spec.element ? { w: item.from.w, h: item.from.h } : { w: 150, h: 0 };
    const place = at ? dropSpot(at, size, into || undefined) : freePlace(page, size, home);
    item.x = place.x;
    item.y = place.y;
    // Un conteneur arrive derrière ce qui est déjà là : il ne cache rien, et on y dépose ensuite ce qu'il doit contenir.
    if (holds(item.kind) && !isWrapper(item)) m.items.unshift(item, ...held);
    else if (item.kind === 'shape') m.items.splice(underItems(m.items, item), 0, item, ...held);
    else m.items.push(item, ...held);
    if (!holdsAll(m)) {
      m.items = m.items.filter((x) => x !== item && !held.includes(x));
      refused = true;
      return;
    }
    // Une barre de menus arrive collée au bord haut de ce qui la tient : la fenêtre, ou l'intérieur de son conteneur.
    if (item.kind === 'menu') Object.assign(item, dockedRect(item, roomOf(m, item)));
    page.goto = item.id;   // choisi, et amené à l'écran s'il n'y est pas
  });
  if (refused) toast(TOO_DEEP, 'error');
}

// Ce que dit un geste refusé parce qu'il mettrait un conteneur trop profond.
const TOO_DEEP = `Un élément a ${HOLD_DEPTH} conteneurs au plus autour de lui, l'un dans l'autre : rien n'a changé.`;

// Lie un élément à une variable : il prend, s'il le faut, la forme qui lui convient.
function bindItem(page, key, varId) {
  const fields = fieldsOf(page);
  changeView(page, (m) => {
    const item = (m.items || []).find((x) => x.id === key);
    if (!item || isDecor(item.kind)) return;
    if (!varId) {
      delete item.var;
      return;
    }
    const v = variablesOf(page).find((x) => x.id === varId);
    if (!v) return;
    // Une variable locale, une variable globale que rien ne montre encore prend le rôle de l'élément ; une autre garde le sien.
    const fresh = roleOpen(m, v, (x) => x === item);
    const control = fresh ? item.role === 'control' : v.role === 'control';
    item.var = v.id;
    if (roleChosen(v)) item.role = control ? 'control' : 'indicator';
    else delete item.role;
    const forms = formsFor(v.type, control, fields).map(([id]) => id);
    if (!forms.includes(item.kind)) {
      item.kind = forms[0];
      delete item.w;
      delete item.h;
    }
  });
}

// Délie un élément de sa variable ; d'une pièce d'un élément à soi, c'est la valeur qu'elle montre qui n'en a plus.
function unbind(page, key) {
  const aim = valueAt(itemsOf(page), key);
  if (aim) linkOwn(ownHost(page), aim.key, { [aim.value.id]: '' });
  else bindItem(page, key, '');
}

const patchItem = (page, key, patch) => patchItems(page, [[key, patch]]);

// Règle plusieurs éléments d'un seul geste, qui s'annule d'un coup. patches : [[nom de l'élément, retouche]] ; dans une
// retouche, une valeur vide retire le réglage.
function patchItems(page, patches) {
  return changeView(page, (m) => {
    for (const [key, patch] of patches) {
      const item = (m.items || []).find((x) => x.id === key);
      if (!item) continue;
      const { w, h: tall, ...rest } = patch;
      // La taille d'un élément à soi est aussi celle de ses pièces — sauf quand il change de forme : il prend celle de la nouvelle.
      const whole = isBlock(item) && !('kind' in patch);
      if (whole && ('w' in patch || 'h' in patch)) resizeBlock(m.items, key, { ...('w' in patch ? { w } : {}), ...('h' in patch ? { h: tall } : {}) });
      for (const [k, v] of Object.entries(whole ? rest : patch)) {
        if (v === null || v === undefined || v === '') delete item[k];
        else item[k] = v;
      }
    }
  });
}

// Retire des éléments, et ce qu'ils contiennent : supprimer un panneau supprime ce qui est posé dedans, et le dit — sauf d'un élément à
// soi, qui part avec ses pièces. Une fenêtre qui dépendait d'une fenêtre retirée dépend de celle d'au-dessus.
function removeItems(page, keys) {
  const asked = new Set(keys);
  let more = 0;
  const done = changeView(page, (m) => {
    const gone = withContents(m, keys);
    const byId = namedItems(m);
    const inside = insideOf(m);
    const follows = (id) => byId.get(id).piece && holdChain(inside, id).some((k) => gone.has(k) && isBlock(byId.get(k)));
    more = [...gone].filter((id) => !asked.has(id) && !follows(id)).length;
    leavePopups(m.items, gone);
    m.items = (m.items || []).filter((it) => !gone.has(it.id));
    page.sel = new Set([...page.sel].filter((k) => !gone.has(k)));
  });
  if (done && more) toast(`${more > 1 ? `Les ${more} éléments posés dedans sont retirés` : 'L\'élément posé dedans est retiré'} aussi. Ctrl+Z rend le tout.`, 'info', 6000);
}

// Recopie des éléments sous des noms libres. Une copie posée dans un conteneur recopié avec elle le suit, sous son
// nouveau nom ; les autres (tops) disent encore ce que disait leur modèle. Rend { items, tops } : les copies, dans
// l'ordre, et celles qui ne sont dans aucune autre.
function copiesOf(page, m, sources, vars) {
  const names = copyNames(sources, (m.items || []).map((it) => it.id));   // d'un élément à soi et de ses pièces : le nom de son modèle
  const items = [];
  for (const src of sources) {
    const item = clone(src);
    // Son nom dit ce qu'il est : un champ qui se règle est un « champ », celui qui se lit un « afficheur ».
    const v = isDecor(item.kind) ? null : variableOf(vars, item.var);
    item.id = names.get(src.id) || freeName(page, { items: [...(m.items || []), ...items] }, item.kind, v ? v.role === 'control' : item.role === 'control');
    names.set(src.id, item.id);
    items.push(item);
  }
  const tops = [];
  for (const item of items) {
    if (names.has(item.in)) item.in = names.get(item.in);
    else tops.push(item);
    if (isPopup(item.kind) && names.has(item.parent)) item.parent = names.get(item.parent);
  }
  // Un bouton recopié avec la fenêtre qu'il ouvre ouvre sa copie.
  eachLead(items, (lead) => {
    if (opensPopup(lead.to) && names.has(lead.to.slice(1))) lead.to = '#' + names.get(lead.to.slice(1));
  });
  if (coded(page)) followNames(items, names);   // un réglage y suit la valeur d'un élément : celle de sa copie, s'il est du lot
  return { items, tops };
}

// Recopie des éléments, décalés, sous des noms libres ; les copies sont choisies. items : eux, et ce qu'ils
// contiennent (copied). Une copie reste dans le conteneur de son modèle s'il est sur le canevas, sur l'onglet qu'on y
// voit ; sinon elle arrive sur la fenêtre, sur l'écran qu'on dessine — sauf celle d'un élément qui est sur tous les
// écrans, qui le reste. Collée (apart), elle arrive dans la fenêtre courante quand ce n'est pas celle de son modèle, à la
// même place. La copie d'une fenêtre arrive à une place libre de la planche.
function pasteItems(page, items, { shift = 2 * GRID, apart = false } = {}) {
  if (!items.length || handWritten(page)) return;
  const vars = variablesOf(page);
  const screen = screenOf(page);
  const front = frontOf(page);
  let refused = false;
  changeView(page, (m) => {
    if (!Array.isArray(m.items)) m.items = [];
    const byId = namedItems(m);
    const board = boardRects(page);
    const { items: made, tops } = copiesOf(page, m, items, vars);
    for (const item of made) {
      if (!tops.includes(item)) {
        delete item.screen;   // dans une autre copie : il la suit
        continue;
      }
      if (isPopup(item.kind)) {
        const size = popupFrame(item);
        Object.assign(item, boardSpot(size, board, boardRoom(page)), { text: `${popupTitle(item)} (copie)` });
        board.push({ x: item.x, y: item.y, w: size.wide, h: size.tall });
        if (Array.isArray(item.at)) item.at = item.at.map((v) => (Number(v) || 0) + shift);
        if (item.parent !== POPUP_MAIN && !byId.has(item.parent) && !made.some((x) => x.id === item.parent)) delete item.parent;
        continue;
      }
      const was = typeof item.in === 'string';
      if (apart && (was ? windowOfHolder(m, item.in) : '') !== front) {
        const room = front ? innerRoom(byId.get(front)) : mainRect(page);
        for (const k of ['in', 'page', 'screen']) delete item[k];
        if (front) item.in = front;
        else if (screen && !onEveryScreen(item.kind)) item.screen = screen;
        item.x = clamp(Number(item.x) || 0, 0, Math.max(0, room.w - 4 * GRID));
        item.y = clamp(Number(item.y) || 0, 0, Math.max(0, room.h - 4 * GRID));
        continue;
      }
      const holder = was && els.has(item.in) ? byId.get(item.in) : null;
      if (holder && holds(holder.kind)) {
        delete item.screen;
        if (holder.kind === 'tabs' && pagesOf(holder).length) item.page = shownPageOf(page, holder);
        else delete item.page;
      } else {
        delete item.in;
        delete item.page;
        if (!screen) delete item.screen;
        else if (item.screen || (was && !onEveryScreen(item.kind))) item.screen = screen;
      }
      item.x = (Number(item.x) || 0) + shift;
      item.y = (Number(item.y) || 0) + shift;
    }
    const kept = m.items;
    m.items = [...kept, ...made];
    if (!holdsAll(m)) {
      m.items = kept;
      refused = true;
      return;
    }
    page.sel = new Set(tops.map((item) => item.id));
  });
  if (refused) toast(TOO_DEEP, 'error');
  // Une fenêtre recopiée peut arriver loin de ce qu'on regardait : le canevas y va.
  const made = [...page.sel].map((key) => els.get(key)).find((e) => isPopup(e?.it.decor));
  if (made && !refused) made.box.scrollIntoView({ block: 'nearest', inline: 'nearest' });
}

const chosenItems = (page) => itemsOf(page).filter((it) => page.sel.has(it.id));
// Ce qu'on copie : les éléments choisis, et ce qu'ils contiennent — sur tous leurs onglets.
function copied(page) {
  const all = withContents(page.model, [...page.sel]);
  return itemsOf(page).filter((it) => all.has(it.id));
}
function copyChosen(page) {
  clip = clone(copied(page));
  clipCoded = coded(page);
}
// Colle ce qu'on a copié. D'un projet à diagrammes à un projet textuel, et l'inverse, un élément garde son dessin : pas ce qui le liait
// au programme de l'autre.
const pasteClip = (page) => pasteItems(page, clipCoded === coded(page) ? clip : recast(clone(clip), coded(page), ownElements()), { apart: true });

// Pose des éléments ailleurs, d'un seul geste. moves : [{ key, x, y, into, page }] — la place de chacun, comptée d'où il
// est posé ; into : le conteneur où il va (page : son onglet), '' pour la fenêtre, rien s'il reste où il est. Un élément
// mis sur la fenêtre arrive sur l'écran qu'on dessine. Refusé, et rien ne change, si l'un d'eux aurait alors trop de
// conteneurs autour de lui.
function rehome(page, moves) {
  if (!moves.length) return false;
  const screen = screenOf(page);
  let refused = false;
  const done = changeView(page, (m) => {
    const kept = clone(m.items || []);
    for (const move of moves) {
      const item = (m.items || []).find((x) => x.id === move.key);
      if (!item) continue;
      Object.assign(item, withinEdges(els.get(move.key), move.x, move.y));
      if (move.into === undefined) continue;
      delete item.in;
      delete item.page;
      delete item.screen;
      if (move.into) {
        item.in = move.into;
        if (move.page) item.page = move.page;
      } else if (screen && !onEveryScreen(item.kind)) {
        item.screen = screen;
      }
    }
    if (!holdsAll(m)) {
      m.items = kept;
      refused = true;
    }
  });
  if (refused) toast(TOO_DEEP, 'error');
  return done;
}

// Met un élément dans un conteneur, ou sur la fenêtre (target vide), depuis sa fiche : à la même place sur le canevas si
// le conteneur s'y voit et qu'elle tombe dans son intérieur ; sinon près de son coin. Le canevas le suit où il va.
function moveInto(page, key, target) {
  const el = els.get(key);
  const to = target ? els.get(target) : null;
  const holder = namedItems(page.model).get(target);
  const inner = to ? innerOf(to.box) : null;
  let place = { x: 2 * GRID, y: 2 * GRID };
  if (el && (inner || !target)) {
    const at = placeOf(el.box);
    const win = windowOf(page);
    const r = inner || { x: 0, y: 0, w: win.w, h: win.h };
    if (at.x >= r.x && at.y >= r.y && at.x < r.x + r.w - GRID && at.y < r.y + r.h - GRID) place = { x: at.x - r.x, y: at.y - r.y };
  }
  const tab = inner ? inner.page : holder?.kind === 'tabs' ? shownPageOf(page, holder) : '';
  page.goto = key;
  if (!rehome(page, [{ key, into: target, page: tab, ...place }])) {
    page.goto = null;
    emit('selection');   // refusé, ou déjà là : la liste de la fiche redit où il est
  }
}

// Sort des éléments de leur conteneur : chacun va là où son conteneur est posé — dans le conteneur d'au-dessus, ou sur la
// fenêtre —, sans bouger sur le canevas.
function moveOut(page, keys) {
  const inside = insideOf(page.model);
  const byId = namedItems(page.model);
  rehome(page, outermost(page.model, keys).filter((k) => inside.has(k) && els.has(k) && els.has(inside.get(k))).map((k) => {
    const holder = byId.get(inside.get(k));
    const up = inside.get(holder.id) || '';
    const at = placeOf(els.get(k).box);
    const base = originOf(els.get(holder.id).box);
    return { key: k, into: up, page: up && byId.get(up).kind === 'tabs' ? pageIn(holder, byId.get(up)) : '', x: at.x - base.x, y: at.y - base.y };
  }));
}

// Devant (au-dessus des autres) ou derrière : le modèle se dessine dans l'ordre, le dernier dessus.
function reorder(page, keys, front) {
  const moved = new Set(keys);
  changeView(page, (m) => {
    const picked = (m.items || []).filter((it) => moved.has(it.id));
    const rest = (m.items || []).filter((it) => !moved.has(it.id));
    m.items = front ? [...rest, ...picked] : [...picked, ...rest];
  });
}

// Ranger les éléments choisis (viewgeom.js, que la face-avant d'un VI partage) : chaque geste écrit dans le modèle ce que
// le calcul rend, et rien quand il n'y a rien à bouger — pas de pas de plus dans « Annuler ».
// La hauteur d'un élément se règle quand il a sa poignée de coin (viewsheet.js) : tous, sauf une glissière couchée, que
// « Même hauteur » laisse comme elle est.
// Ce qu'on range est ce qui est choisi, hors ce qu'un conteneur choisi contient déjà : cela le suit. Les places se
// comparent sur la feuille, où que chacun soit posé — on aligne un élément d'un panneau sur un autre de la fenêtre —, et
// s'écrivent comptées du coin de ce qui le contient. D'un élément tourné, c'est ce qu'on en voit qui s'aligne et se répartit
// (turning.js) ; sa taille est celle de sa boîte droite.
const takesHeight = (e) => !!e.box.querySelector(':scope > .face-grip:is(.corner, .foot)');
const takesWidth = (e) => !e.box.querySelector(':scope > .face-grip.foot');   // tous, sauf un trait debout
const chosenEls = (page) => outermost(page.model, [...page.sel]).map((k) => els.get(k)).filter(Boolean);
const chosenRects = (page) => chosenEls(page).map((e) => ({ key: e.it.key, ...seenAt(e.it, placeOf(e.box)) }));
// Ce qui est choisi, pour les menus : combien, combien dont la hauteur se règle, et la fenêtre où en centrer un seul.
const chosenCount = (page) => {
  const chosen = chosenEls(page);
  // Un seul élément se centre : dans la fenêtre, ou dans le panneau, les onglets où il est posé (align) ; pas une fenêtre, sur
  // la planche.
  const alone = chosen.length === 1 ? chosen[0] : null;
  return { count: chosen.length, tall: chosen.filter(takesHeight).length, framed: !isPopup(alone?.it.decor), held: !!alone && alone.box.parentNode !== ui.sheet };
};

function arrange(page, changes, write) {
  if (!changes.length) return;
  const origins = new Map(chosenEls(page).map((e) => [e.it.key, seenFrom(e.it, placeOf(e.box), originOf(e.box))]));
  changeView(page, (m) => {
    for (const [key, value] of changes) {
      const item = m.items.find((x) => x.id === key);
      if (item) write(item, value, origins.get(key) || { x: 0, y: 0 }, m.items);
    }
  });
}

// Une place, sur cet axe, qui reste dans ce qui tient l'élément.
const edged = (item, axis, place) => withinEdges(els.get(item.id), axis === 'x' ? place : 0, axis === 'y' ? place : 0)[axis];

// Aligne les éléments choisis sur un repère : un bord ou l'axe de ce qui les entoure. Un seul se centre dans ce qui le
// contient : la fenêtre, ou l'intérieur de son conteneur.
function align(page, side) {
  const alone = chosenEls(page).length === 1 ? chosenEls(page)[0].box.parentNode : null;
  const frame = alone && alone !== ui.sheet ? placeOf(alone) : mainRect(page);
  arrange(page, aligned(chosenRects(page), side, frame), (item, place, from) => { item[axisOf(side)] = edged(item, axisOf(side), place - from[axisOf(side)]); });
}

// Répartit les éléments choisis, trois au moins : les deux du bout restent où ils sont, les autres se rangent entre eux,
// le même vide entre deux voisins.
function distribute(page, way) {
  const axis = way === 'v' ? 'y' : 'x';
  arrange(page, spread(chosenRects(page), way), (item, place, from) => { item[axis] = edged(item, axis, place - from[axis]); });
}

// Donne aux éléments choisis, deux au moins, la largeur du plus large, ou la hauteur du plus haut — à ceux dont la
// hauteur se règle. Une fenêtre garde la taille de son contenu : sans son bord, ni sa barre de titre.
function resize(page, dim) {
  const able = chosenEls(page).filter(dim === 'h' ? takesHeight : takesWidth);
  arrange(page, sized(able.map((e) => ({ key: e.it.key, ...placeOf(e.box) })), dim), (item, size, from, items) => {
    const frame = isPopup(item.kind) ? popupFrame(item) : null;
    sizeItem(items, item.id, { [dim]: !frame ? size : dim === 'w' ? size - (frame.wide - frame.w) : size - (frame.tall - frame.h) });
  });
}

// Ce que les menus font de ces gestes.
const arranging = (page) => ({ align: (side) => align(page, side), spread: (way) => distribute(page, way), size: (dim) => resize(page, dim) });

// ------------------------------------------------------------------------------------------------------------------
// Les écrans
// ------------------------------------------------------------------------------------------------------------------

// Une vue a un écran, celui de sa fenêtre, tant qu'on n'en ajoute pas : son modèle ne dit alors rien d'eux. Avec
// plusieurs (« screens », dans l'ordre : le premier est celui que la fenêtre montre au départ), chaque élément dit le
// sien (« screen »), ou n'en dit aucun : il est sur tous. Un écran a un nom, comme un élément — c'est par lui qu'un
// bouton d'écran y mène, que la feuille de style le nomme, qu'une variable de texte le dit au diagramme —, et un titre,
// écrit sur son onglet dans une barre d'écrans.

// Au plus, comme le cœur (kMaxViewScreens, src/view.cpp).
const SCREENS_MAX = 100;

// Le nom d'un écran neuf : « ecran3 » pour le troisième, ou le premier nom libre après lui.
function freeScreen(page, model) {
  const { screen } = stemsOf(page);
  const taken = new Set(screensOf(model).map((x) => x.id));
  for (let k = taken.size + 1; ; k++) {
    if (!taken.has(screen + k)) return screen + k;
  }
}

// Une vue écrite à la main n'a d'écrans que si sa page garde les éléments de l'outil, qui les montrent et les cachent.
const screensAllowed = (page) => !handWritten(page) || keepsElements(page);

// Passe le canevas à cet écran ; ce qui était choisi et n'y est pas ne l'est plus (render).
function showScreen(page, id) {
  if (!screensOf(page.model).some((x) => x.id === id) || screenOf(page) === id) return;
  page.screen = id;
  page.tabbing = null;
  render();
  emit('selection');
}

// Ajoute un écran, après les autres, et y passe. Le premier ajouté fait de ce qui était dessiné le premier écran : la
// vue en a alors deux. Une barre d'écrans, une barre de menus, elles, restent sur tous.
function addScreen(page) {
  if (!screensAllowed(page)) return;
  if (screensOf(page.model).length >= SCREENS_MAX) {
    toast(`Une vue a ${SCREENS_MAX} écrans au plus.`, 'error');
    return;
  }
  const { screen } = stemsOf(page);
  changeView(page, (m) => {
    let list = screensOf(m);
    if (!list.length) {
      list = [{ id: screen + 1, title: 'Écran 1' }];
      // Ce qui est posé dans un conteneur ne dit pas d'écran : il est sur celui de son conteneur.
      const inside = insideOf(m);
      for (const item of Array.isArray(m.items) ? m.items : []) {
        if (item && typeof item === 'object' && !onEveryScreen(item.kind) && !inside.has(item.id)) item.screen = screen + 1;
      }
    }
    m.screens = list;
    const id = freeScreen(page, m);
    list.push({ id, title: `Écran ${id.slice(screen.length)}` });
    page.screen = id;
    page.sel = new Set();
    page.tabbing = null;
  });
}

// Ce qui ne va pas dans le nom qu'on veut donner à un écran ; rien s'il convient. Le cœur admet ceux d'un élément
// (src/view.cpp, isItemName).
function screenNameProblem(page, id, name) {
  if (!isItemName(name)) return 'Un nom d\'écran : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire ».';
  return name !== id && screensOf(page.model).some((x) => x.id === name) ? `Un autre écran porte déjà le nom « ${name} ».` : '';
}

// Change le nom d'un écran, son titre, ou les deux ({ id, title }) : ce qui le nommait le suit — ses éléments, les
// boutons d'écran et les articles de menu qui y mènent. Un nom qui ne convient pas est refusé, et dit pourquoi.
function editScreen(page, id, patch) {
  const name = 'id' in patch ? String(patch.id).trim() : id;
  const problem = screenNameProblem(page, id, name);
  if (problem) {
    toast(problem, 'error');
    emit('selection');   // le champ reprend le nom de l'écran
    return;
  }
  const current = screenOf(page) === id;
  changeView(page, (m) => {
    const screen = screensOf(m).find((x) => x.id === id);
    if (!screen) return;
    if ('title' in patch) {
      if (String(patch.title).trim()) screen.title = String(patch.title).trim();
      else delete screen.title;
    }
    if (name === id) return;
    screen.id = name;
    for (const item of Array.isArray(m.items) ? m.items : []) {
      if (item && typeof item === 'object' && item.screen === id) item.screen = name;
    }
    eachLead(m.items, (lead) => {
      if (lead.to === id) lead.to = name;
    });
    if (current) page.screen = name;
  });
}

// La boîte « Renommer l'écran » : son titre et son nom, changés d'un seul geste.
async function askScreen(page, id) {
  const screen = screensOf(page.model).find((x) => x.id === id);
  if (!screen) return;
  const state = { title: screen.title || '', id };
  const message = h('div', { class: 'field-error', role: 'alert' });
  const read = (key, held) => (document.querySelector(`.dialog [data-key="${key}"]`)?.value ?? held).trim();
  // Entrée, dans un champ, renomme : un champ de fiche (textInput) ne ferait que rendre le clavier.
  const entered = (el) => {
    el.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') el.form?.requestSubmit();
    });
    return el;
  };
  const made = await askForm({
    title: 'Renommer l\'écran',
    okLabel: 'Renommer',
    build: () => [
      field('Titre', entered(textInput('sc-title', state.title, (value) => {
        state.title = value.trim();
      })), 'Écrit sur son onglet, dans une barre d\'écrans ; vide : son nom.'),
      field('Nom', entered(textInput('sc-id', state.id, (value) => {
        state.id = value.trim();
      })), 'Sans accent ni espace. Un bouton d\'écran y mène par ce nom, la feuille de style et le script de la vue le nomment, et '
        + (coded(page) ? 'sa constante, dans le code, en vient.' : 'une variable de texte le dit au diagramme.')),
      message,
    ],
    submit: () => {
      const name = read('sc-id', state.id);
      const problem = screenNameProblem(page, id, name);
      if (problem) {
        message.textContent = problem;
        return undefined;
      }
      return { id: name, title: read('sc-title', state.title) };
    },
  });
  if (made && S.tabs.includes(page)) editScreen(page, id, made);
}

// Avance ou recule un écran dans la liste : le premier est celui que la fenêtre montre au départ, et le rang d'un écran
// est ce qu'une variable numérique en dit.
function moveScreen(page, id, by) {
  changeView(page, (m) => {
    const list = screensOf(m);
    const k = list.findIndex((x) => x.id === id);
    if (k < 0 || k + by < 0 || k + by >= list.length) return;
    list.splice(k + by, 0, ...list.splice(k, 1));
    m.screens = list;
  });
}

// Recopie un écran, juste après lui, avec ses éléments sous des noms libres — et ce qu'ils contiennent —, et y passe. Ce
// qui est sur tous les écrans y est déjà.
function duplicateScreen(page, id) {
  if (screensOf(page.model).length >= SCREENS_MAX) {
    toast(`Une vue a ${SCREENS_MAX} écrans au plus.`, 'error');
    return;
  }
  const vars = variablesOf(page);
  changeView(page, (m) => {
    const list = screensOf(m);
    const k = list.findIndex((x) => x.id === id);
    if (k < 0) return;
    m.screens = list;
    const copy = { id: freeScreen(page, m), title: `${list[k].title || list[k].id} (copie)` };
    list.splice(k + 1, 0, copy);
    if (!Array.isArray(m.items)) m.items = [];
    const sources = withContents(m, m.items.filter((it) => it && it.screen === id).map((it) => it.id));
    const made = copiesOf(page, m, m.items.filter((it) => it && sources.has(it.id)), vars);
    for (const item of made.tops) item.screen = copy.id;
    m.items.push(...made.items);
    page.screen = copy.id;
    page.sel = new Set();
    page.tabbing = null;
  });
}

// Retire un écran, et ses éléments avec lui. S'il n'en reste qu'un, la vue n'a plus d'écrans : ce qui y était est
// simplement dans la fenêtre, et plus rien ne dit au diagramme l'écran montré. Le dernier écran d'une vue se retire de
// même, sans rien emporter. Le geste s'annule.
function removeScreen(page, id) {
  let gone = 0;
  const done = changeView(page, (m) => {
    const list = screensOf(m);
    const k = list.findIndex((x) => x.id === id);
    if (k < 0) return;
    const rest = list.filter((x) => x.id !== id);
    const items = Array.isArray(m.items) ? m.items : [];
    if (rest.length) {
      const out = withContents(m, items.filter((it) => it && it.screen === id).map((it) => it.id));
      gone = out.size;
      m.items = items.filter((it) => !it || !out.has(it.id));
    }
    if (rest.length <= 1) {
      delete m.screens;
      for (const item of m.items || []) if (item && typeof item === 'object') delete item.screen;
      if (m.window) delete m.window.screen;
      page.screen = '';
    } else {
      m.screens = rest;
      page.screen = rest[Math.min(k, rest.length - 1)].id;
    }
    const left = new Set((m.items || []).map((it) => it?.id));
    page.sel = new Set([...page.sel].filter((key) => left.has(key)));
    page.tabbing = null;
  });
  if (done && gone) toast(`L'écran est retiré, avec ${gone > 1 ? `ses ${gone} éléments` : 'son élément'}. Ctrl+Z le rend.`, 'info', 6000);
}

// Met des éléments sur un écran, ou sur tous (screen vide). Ce qui est posé dans un conteneur est sur le sien : c'est le
// conteneur qu'on change d'écran. Une fenêtre n'est sur aucun.
function moveToScreen(page, keys, screen) {
  const moved = new Set(keys);
  changeView(page, (m) => {
    const inside = insideOf(m);
    for (const item of m.items || []) {
      if (!moved.has(item.id) || inside.has(item.id) || isPopup(item.kind)) continue;
      if (screen) item.screen = screen;
      else delete item.screen;
    }
  });
}

// Ce que les menus proposent pour les écrans : ceux de la vue, pour y passer (list) ; de quoi en ajouter ; et de quoi
// renommer, recopier, ranger ou retirer l'un d'eux — celui qu'on dessine, ou celui dont c'est l'onglet (id).
function screenMenu(page, id = screenOf(page), list = true) {
  const screens = screensOf(page.model);
  const k = screens.findIndex((x) => x.id === id);
  const none = k < 0;
  return [
    ...(list && screens.length ? [...screens.map((x) => ({ label: x.title || x.id, checked: x.id === screenOf(page), action: () => showScreen(page, x.id) })), '-'] : []),
    { key: 'm-view-screen-add', label: 'Ajouter un écran', disabled: !screensAllowed(page), action: () => addScreen(page) },
    { key: 'm-view-screen-rename', label: 'Renommer l\'écran…', disabled: none, action: () => askScreen(page, id) },
    { key: 'm-view-screen-dup', label: 'Dupliquer l\'écran', disabled: none, action: () => duplicateScreen(page, id) },
    { key: 'm-view-screen-first', label: 'Déplacer vers le début', disabled: none || k === 0, action: () => moveScreen(page, id, -1) },
    { key: 'm-view-screen-last', label: 'Déplacer vers la fin', disabled: none || k === screens.length - 1, action: () => moveScreen(page, id, 1) },
    '-',
    { key: 'm-view-screen-del', label: 'Supprimer l\'écran', danger: true, disabled: none, action: () => removeScreen(page, id) },
  ];
}

// Les variables qui peuvent dire l'écran montré : un nombre, son rang à partir de 0, ou un texte, son nom (comme le
// cœur : viewLinks, src/view.cpp).
function saysScreen(v) {
  const { base, rank } = splitType(v.type);
  return rank === 0 && (v.type === 'string' || isIntBase(base) || isFloatBase(base));
}

// Le rôle de la variable qui dit l'écran montré, quand la vue le choisit (une variable locale, une globale). Ce qui la
// montre déjà le suit ; sinon c'est « vars » qui le dit — une commande s'y déclare, un indicateur n'a rien à déclarer.
function setScreenRole(page, v, role) {
  const named = (said) => said === v.id || said === v.name;
  const told = itemsOf(page).some((it) => !isDecor(it.kind) && named(it.var)) || (Array.isArray(page.model.vars) ? page.model.vars : []).some((x) => x && named(x.var));
  if (told) {
    setRole(page, { v, type: v.type }, role);
    return;
  }
  if (role !== 'control') return;
  changeView(page, (m) => {
    m.vars = [...(Array.isArray(m.vars) ? m.vars : []), { var: v.id, role: 'control' }];
  });
}

// ------------------------------------------------------------------------------------------------------------------
// Les fenêtres
// ------------------------------------------------------------------------------------------------------------------

// Le programme en a une, la sienne, et autant d'autres qu'on en pose : des éléments (« popup ») qui en contiennent, et qui
// s'ouvrent et se ferment pendant qu'il tourne (popupedit.js). Elles ne sont sur aucun écran : ceux-ci sont dans la fenêtre du
// programme. Le canevas les montre toutes sur sa planche. L'une d'elles est la fenêtre courante (page.front ; '' : celle du
// programme) : celle où l'on a cliqué, où arrivent un clic dans la palette et ce qu'on colle.

const popupOf = (page, id) => popupsOf(itemsOf(page)).find((x) => x.id === id) || null;
const frontOf = (page) => (popupOf(page, page.front) ? page.front : '');

// La fenêtre où est un conteneur, par leur nom — lui-même, s'il en est une ; '' : celle du programme.
function windowOfHolder(model, key) {
  if (isPopup(namedItems(model).get(key)?.kind)) return key;
  return windowsOf(model.items, insideOf(model)).get(key) || '';
}

// La fenêtre courante suit ce qu'on choisit : celle où tout cela est posé, ou celle qu'on a choisie.
function followFront(page) {
  if (!page.sel.size) return;
  const within = windowsOf(itemsOf(page), insideOf(page.model));
  const all = new Set([...page.sel].map((key) => els.get(key)).filter(Boolean).map((e) => (isPopup(e.it.decor) ? e.it.key : within.get(e.it.key) || '')));
  if (all.size === 1) page.front = [...all][0];
}

// Ce qui est sur la planche, en rectangles : la fenêtre du programme, les autres, et ce qu'on a laissé hors d'elle.
function boardRects(page) {
  const main = mainRect(page);
  const loose = [...els.values()].filter((e) => e.box.parentNode === ui?.sheet && !isPopup(e.it.decor)).map((e) => rectOf(e.box));
  return [main, ...popupsOf(itemsOf(page)).map((item) => {
    const { wide, tall } = popupFrame(item);
    return { x: Number(item.x) || 0, y: Number(item.y) || 0, w: wide, h: tall };
  }), ...loose.filter((r) => r.x + r.w > main.w || r.y + r.h > main.h)];
}
// Où une fenêtre de plus se cherche une place : dessous, sans dépasser la largeur de celle du programme.
const boardRoom = (page) => ({ across: Math.max(640, windowOf(page).w) });

// L'intérieur de la fenêtre où arrive ce qu'on pose d'un clic, quand ce n'est pas celle du programme : la fenêtre courante,
// ou celle dont le canevas montre le plus, s'il ne montre plus rien de celle-ci.
function homeOf(page) {
  if (!ui || !ui.sheet.isConnected) return null;
  const places = new Map([['', mainRect(page)], ...popupsOf(itemsOf(page)).filter((x) => els.has(x.id)).map((x) => [x.id, placeOf(els.get(x.id).box)])]);
  const seen = (id) => {
    const r = seenOf(page, places.get(id));
    return r.w * r.h;
  };
  let id = places.has(frontOf(page)) ? frontOf(page) : '';
  if (!seen(id)) id = [...places.keys()].reduce((best, k) => (seen(k) > seen(best) ? k : best), id);
  return id ? innerOf(els.get(id).box) : null;
}

// La fenêtre que vise un point de celle du navigateur : { key, x, y, w, h }, son nom et son intérieur sur la planche ; rien :
// la planche elle-même.
function windowAt(page, e) {
  for (const node of ui.sheet.getRootNode().elementsFromPoint(e.clientX, e.clientY)) {
    const box = node.closest?.('.decor-popup');
    if (box && ui.sheet.contains(box)) return innerOf(box);
  }
  const at = sheetPoint(e);
  const main = mainRect(page);
  return at.x >= 0 && at.y >= 0 && at.x < main.w && at.y < main.h ? { ...main, key: POPUP_MAIN } : null;
}

// Ajoute une fenêtre, et la choisit. D'un clic, elle est à part, à une place libre de la planche. Lâchée (at : où, sur la
// feuille), elle reste où elle tombe ; lâchée sur une fenêtre (over : windowAt), elle en dépend, et s'y ouvrira là : la
// planche, elle, la montre à côté, pour qu'on dispose l'une et l'autre.
function addPopup(page, at = null, over = null) {
  if (handWritten(page)) return;
  let item = null;
  changeView(page, (m) => {
    if (!Array.isArray(m.items)) m.items = [];
    const id = freeName(page, m, 'popup');
    item = { id, kind: 'popup', text: `Fenêtre ${/\d+$/.exec(id)[0]}`, ...bornWith('popup') };
    placePopup(item, { drop: at && ((size) => dropSpot(at, size)), over, taken: boardRects(page), room: boardRoom(page) });
    m.items.push(item);
    page.goto = id;
  });
  if (over) toast(saysHeld(item, over, itemsOf(page)), 'info', 7000);
}

// Passe à une fenêtre ('' : celle du programme) : elle est choisie, et le canevas défile jusqu'à elle.
function showPopup(page, id) {
  if (paneOf(page) !== 'draw') showPane(page, 'draw');
  toggleTabbing(page, false);
  page.front = id;
  choose(page, id ? [id] : []);
  if (id) els.get(id)?.box.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  else ui.scroll.scrollTo(0, 0);
}

const duplicatePopup = (page, id) => pasteItems(page, itemsOf(page).filter((it) => withContents(page.model, [id]).has(it.id)));

// Ce que les menus proposent pour les fenêtres : celles de la vue, pour y passer (list) ; de quoi en ajouter ; et de quoi
// recopier ou retirer l'une d'elles — la fenêtre courante, ou celle dont c'est l'onglet (id).
function popupMenu(page, id = frontOf(page), list = true) {
  const popups = popupsOf(itemsOf(page));
  return [
    ...(list && popups.length ? [{ label: 'La fenêtre du programme', checked: !frontOf(page), action: () => showPopup(page, '') },
      ...popups.map((x) => ({ label: popupSaid(x, popups), checked: x.id === frontOf(page), action: () => showPopup(page, x.id) })), '-'] : []),
    { key: 'm-view-popup-add', label: 'Ajouter une fenêtre', action: () => addPopup(page) },
    { key: 'm-view-popup-dup', label: 'Dupliquer la fenêtre', disabled: !id, action: () => duplicatePopup(page, id) },
    '-',
    { key: 'm-view-popup-del', label: 'Supprimer la fenêtre', danger: true, disabled: !id, action: () => removeItems(page, [id]) },
  ];
}

// Les fenêtres de la vue, au-dessus du canevas, après ses écrans : celle du programme et les autres, un onglet chacune — la
// fenêtre courante est marquée (paintSelection) —, puis de quoi en ajouter une.
function renderPopups() {
  const page = shown;
  if (!page || heldIn(ui.popups, renderPopups)) return;
  ui.popups.replaceChildren(...popupTabs(popupsOf(itemsOf(page)), { front: frontOf(page), go: (id) => showPopup(page, id), add: () => addPopup(page) }));
}

// Ce qu'on lit sous chaque fenêtre de la planche. size : la taille de celle qu'on tire, par son nom.
function drawCaptions(page, size = {}) {
  ui.captions.replaceChildren(...popupCaptions(itemsOf(page), { boxOf: (item) => els.get(item.id)?.box, front: frontOf(page), zoom: zoomOf(page), size }));
}

// La planche couvre la fenêtre du programme et tout ce qui dépasse d'elle ; et il lui reste toujours de quoi poser plus bas.
// main : la taille de cette fenêtre, quand on la tire. Pendant un geste (grow), la planche ne fait que grandir : si elle se
// resserrait sous ce qu'on remonte, elle défilerait, et l'emporterait plus haut encore.
const BOARD_BELOW = 320;
function fitBoard(page, { main = mainRect(page), grow = false } = {}) {
  const zoom = zoomOf(page);
  const reach = extentOf(new Map([...els].filter(([, e]) => e.box.parentNode === ui.sheet)));
  const right = reach.right > main.w + 2 * GRID ? reach.right + 4 * GRID : main.w;
  const size = { width: right * zoom, height: Math.max(main.h, reach.bottom) * zoom + BOARD_BELOW };
  for (const [k, v] of Object.entries(size)) ui.board.style[k] = (grow ? Math.max(v, parseFloat(ui.board.style[k]) || 0) : v) + 'px';
}

// ------------------------------------------------------------------------------------------------------------------
// L'ordre de tabulation
// ------------------------------------------------------------------------------------------------------------------

// Ce qui prend le clavier dans la fenêtre : une commande, un bloc de HTML, un cadre web (leurs liens, leurs champs), une barre ou un
// bouton d'écran, des onglets qui montrent leur barre, une barre de menus qui en a — son rang est celui de ses
// titres. C'est à eux qu'un rang se donne (« tab ») ; la touche Tab passe
// par les rangs, du plus petit au plus grand, puis par le reste, dans l'ordre du dessin (viewsheet.js, rankBox). Le rang
// d'onglets est celui des boutons de leur barre ; ce qu'ils contiennent a le sien.
// Dans une vue à plusieurs écrans, l'ordre se règle écran par écran, sur ce que le canevas montre : la fenêtre ne
// parcourt que ce qu'elle montre, et ce qui est sur tous les écrans a partout le même rang.
const stripped = (it) => it.decor === 'tabs' && sideOf(it.item) !== 'none' && pagesOf(it.item).length > 0;
const menued = (it) => it.decor === 'menu' && menusOf(it.item).length > 0;
const takesKeyboard = (it) => (it.decor ? it.decor === 'html' || movesScreen(it.decor) || stripped(it) || menued(it) : !!it.control || it.style === 'web');
const ranked = (page) => shownItems(page).some((item) => tabRank(item));

// Donne leurs rangs à des éléments : ranks, nom -> rang (0 : plus de rang). others : ce que deviennent les autres, parmi
// ceux que le canevas montre — 'keep', ils gardent le leur ; 'clear', ils le perdent.
function setRanks(page, ranks, others = 'keep') {
  const seen = new Set(shownItems(page).map((item) => item.id));
  return changeView(page, (m) => {
    for (const item of m.items || []) {
      if (ranks.has(item.id)) {
        if (ranks.get(item.id)) item.tab = ranks.get(item.id);
        else delete item.tab;
      } else if (others === 'clear' && seen.has(item.id)) {
        delete item.tab;
      }
    }
  });
}

// Numérote les commandes d'après leur place : de haut en bas, de gauche à droite, un cadre après l'autre (viewgeom.js).
// Une barre et un bouton d'écran y ont leur rang, comme une commande, et une barre de menus ; des onglets aussi, à la
// place de leur barre. Un panneau et des onglets réunissent ce qu'ils contiennent, comme un cadre ce qu'il entoure.
function rankByPlace(page) {
  const drawnEls = [...els.values()];
  const strip = (e) => e.box.querySelector(':scope > .fd-tabs > .fd-tabs-strip');
  const controls = drawnEls.filter((e) => (e.it.decor ? movesScreen(e.it.decor) || stripped(e.it) || menued(e.it) : e.it.control))
    .map((e) => ({ key: e.it.key, ...placeOf(stripped(e.it) ? strip(e) : e.box) }));
  const frames = drawnEls.filter((e) => e.it.decor === 'frame' || holds(e.it.decor)).map((e) => ({ key: e.it.key, ...placeOf(e.box) }));
  if (!controls.length) {
    toast('La vue n\'a pas de commande à numéroter : la touche Tab ne s\'arrête que sur ce qui se règle.', 'info');
    return;
  }
  setRanks(page, new Map(readingOrder(controls, frames).map((key, k) => [key, k + 1])), 'clear');
}

// Numéroter au clic : tant que ce mode dure, un clic sur une commande lui donne le rang suivant. Le premier clic repart
// de 1 et efface les rangs d'avant ; recliquer une commande déjà numérotée repart d'elle.
function toggleTabbing(page, on = !page.tabbing) {
  if (!!page.tabbing === on) return;
  page.tabbing = on ? { next: 1 } : null;
  if (on) {
    choose(page, []);
    toast('Ordre de tabulation : cliquez les commandes dans l\'ordre où la touche Tab doit les parcourir dans la fenêtre. Échap, ou un clic sur le fond, pour finir.', 'info', 7000);
  }
  render(true);
}

function tabClick(page, it) {
  if (!takesKeyboard(it)) return;
  const session = page.tabbing;
  const had = tabRank(it.item);
  if (session.next === 1) {
    setRanks(page, new Map([[it.key, 1]]), 'clear');
    session.next = 2;
  } else if (had && had < session.next) {
    // Déjà numérotée : la suite repart d'elle, et ce qui venait après perd son rang.
    setRanks(page, new Map(shownItems(page).filter((item) => tabRank(item) > had).map((item) => [item.id, 0])));
    session.next = had + 1;
  } else {
    setRanks(page, new Map([[it.key, session.next]]));
    session.next++;
  }
  render(true);
}

// ------------------------------------------------------------------------------------------------------------------
// Créer une variable
// ------------------------------------------------------------------------------------------------------------------

// Une variable locale de plus dans le VI principal, créée d'ici et posée sur la vue : on dessine une fenêtre sans
// retourner au diagramme pour chaque valeur qu'elle doit montrer. Une variable n'existe dans un VI que par ce qui s'en
// sert (doc.js, usesOf) : un accès est posé sur le diagramme, sous ce qui s'y trouve — une écriture pour un indicateur,
// une lecture pour une commande —, comme le fait la face-avant pour un graphe. Le VI, ouvert s'il ne l'était pas, reste
// à enregistrer.
async function newVariable(page) {
  if (handWritten(page)) return;
  try {
    const doc = await mainDoc(page);
    if (!doc) return;
    const made = await askVariable(doc, `du VI principal, « ${doc.name} ».`);
    if (!made || !S.tabs.includes(doc) || !S.tabs.includes(page) || handWritten(page)) return;
    const [created] = declareIn(doc, [made]);
    addItem(page, { var: created, role: made.role });
    const control = made.role === 'control';
    toast(`« ${made.name} » est créée dans le VI principal, « ${doc.name} », qui reste à enregistrer. ${control ? 'Sa lecture' : 'Son écriture'} est posée sur son diagramme, sous le reste : `
      + (control ? 'reliez-la à ce qui s\'en sert.' : 'reliez-y ce qu\'elle doit montrer.'), 'info', 9000);
  } catch (err) {
    reportError(err);
  }
}

// Le VI principal du projet, ouvert s'il ne l'était pas.
async function mainDoc(page) {
  const main = projectInfo(page.project)?.main;
  if (!main) throw new Error('Le projet n\'a pas de VI principal où créer une variable.');
  await openVi(page.project, main, false);
  return docs().find((x) => x.project === page.project && !x.cls && x.name === main) || null;
}

// Crée ces variables locales dans un VI, d'un geste : [{ name, type, role }]. Rend leurs identifiants.
function declareIn(doc, wanted) {
  let made = [];
  doc.change(() => {
    made = wanted.map(({ name, type, role }) => {
      const v = doc.addVariable({ name: doc.uniqueVariableName(name), type, scope: 'local', default: defaultValue(type) });
      placeAccess(doc, v, role === 'control' ? 'read' : 'write');
      return v.id;
    });
  });
  return made;
}

// La variable qu'une règle suivra (ruleedit.js), qui n'existe pas encore : une variable locale du VI principal ; dans la page d'un élément à
// soi, une valeur de plus. write(identifiant, type) : ce qu'elle change à l'élément.
async function followNew(page, key, read, write) {
  const alive = () => S.tabs.includes(page) && !handWritten(page) && itemsOf(page).some((it) => it.id === key);
  try {
    if (isOwn(page)) {
      const made = await askValue(page.model.values.map((v) => v.name), read);
      if (!made || !alive()) return;
      changeView(page, (m) => {
        const value = addValue(m.values, made.name, made.type, false);
        Object.assign(m.items.find((it) => it.id === key), write(value.id, value.type));
      });
      return;
    }
    const doc = await mainDoc(page);
    const made = doc && await askVariable(doc, `du VI principal, « ${doc.name} ».`, read);
    if (!made || !S.tabs.includes(doc) || !alive()) return;
    patchItem(page, key, write(declareIn(doc, [made])[0], made.type));
    toast(`« ${made.name} » est créée dans le VI principal, « ${doc.name} », qui reste à enregistrer. Son écriture est posée sur son diagramme, sous le reste : reliez-y ce qu'elle doit dire.`, 'info', 9000);
  } catch (err) {
    reportError(err);
  }
}

// Les variables que demande un élément à soi pour ses valeurs. alive() : l'attend-il encore, une fois le VI principal ouvert ?
async function createWanted(page, wanted, alive) {
  const doc = await mainDoc(page);
  if (!doc || !S.tabs.includes(page) || handWritten(page) || !alive()) return null;
  const made = declareIn(doc, wanted);
  const names = made.map((id) => `« ${doc.variables.find((v) => v.id === id).name} »`);
  toast(`${names.join(', ')} : ${names.length > 1 ? 'créées' : 'créée'} dans le VI principal, « ${doc.name} », qui reste à enregistrer. ${names.length > 1 ? 'Leurs accès sont posés' : 'Son accès est posé'} sur son diagramme, sous le reste.`, 'info', 9000);
  return made;
}

// La place de chaque élément dessiné, sur la feuille.
const boxesShown = () => new Map([...els].map(([key, e]) => [key, placeOf(e.box)]));

// Ce que « Mes éléments » fait de cette vue (ownsheet.js).
const ownHost = (page) => ({
  project: page.project, fields: fieldsOf(page),
  items: () => itemsOf(page), vars: () => (coded(page) ? codeValues(page) : variablesOf(page)), said: (v) => (coded(page) ? v.name : saidOfVariable(page, v)),
  chosen: () => [...page.sel], choose: (keys) => choose(page, keys), boxes: boxesShown,
  change: (fn) => changeView(page, fn), add: (spec, at, into) => addItem(page, spec, at, into),
  open: (v, but) => coded(page) || roleOpen(page.model, v, but), command: coded(page) ? () => {} : commandOf,
  create: projectInfo(page.project)?.main ? (wanted, alive) => createWanted(page, wanted, alive) : null,
  has: (name) => page.files.some((x) => x.path === name), reread: () => reloadView(page, true), alive: () => S.tabs.includes(page) && !handWritten(page),
  edit: (name) => openOwn(name),
  ...(coded(page) ? { fit: ownToCode, given: () => codeToOwn(itemsOf(page)) } : {}),
});

// Un élément pour chaque entrée et chaque sortie du VI principal que rien ne montre encore, sur aucun écran : les
// commandes à gauche, les indicateurs à droite, comme sur une face-avant. Ils arrivent sur l'écran qu'on dessine.
function addAll(page) {
  if (handWritten(page)) return;
  const fields = fieldsOf(page);
  const vars = variablesOf(page);
  const win = windowOf(page);
  const screen = screenOf(page);
  changeView(page, (m) => {
    if (!Array.isArray(m.items)) m.items = [];
    const seen = new Set(m.items.flatMap((it) => variablesIn(vars, it).map((v) => v.id)));
    const bottom = (control) => Math.max(0, ...[...els.values()].filter((e) => e.box.parentNode === ui.sheet && !isPopup(e.it.decor)).map((e) => rectOf(e.box))
      .filter((r) => (r.x < win.w / 2) === control).map((r) => r.y + r.h));
    const next = { true: snap(bottom(true) + 2 * GRID, GRID), false: snap(bottom(false) + 2 * GRID, GRID) };
    const made = [];
    for (const v of vars) {
      if (v.scope === 'local' || isGlobal(v) || seen.has(v.id)) continue;
      const control = v.role === 'control';
      const kind = formsFor(v.type, control, fields)[0][0];
      const item = { id: freeName(page, m, kind, control), kind, var: v.id, ...bornWith(kind) };
      if (screen) item.screen = screen;
      const size = sizeOf({ type: v.type, control, style: kind, props: item });
      item.x = control ? 40 : Math.max(40, snap(win.w / 2 + 20, GRID));
      item.y = next[String(control)];
      next[String(control)] = snap(item.y + (size.h || 52) + 2 * GRID, GRID);
      m.items.push(item);
      made.push(item.id);
    }
    if (made.length) page.sel = new Set(made);
    else {
      toast(vars.some((v) => v.scope !== 'local' && !isGlobal(v)) ? 'Chaque entrée et chaque sortie du VI principal a déjà son élément dans la vue.'
        : 'Le VI principal n\'a ni entrée ni sortie : donnez-lui des variables sur son diagramme, elles viendront dans la palette.', 'info', 6000);
    }
  });
}

// Un élément prend un autre ID. Les nœuds « Propriétés » qui le visent suivent (store.js, followNames).
function renameItem(page, key, wanted) {
  const name = wanted.trim();
  const problem = name === key ? '' : idProblem(name, itemsOf(page).map((it) => it.id));
  if (problem) toast(problem, 'error');
  if (problem || name === key) {
    emit('selection');   // le champ reprend l'ID de l'élément
    return;
  }
  changeView(page, (m) => {
    // Les pièces d'un élément à soi, nommées derrière lui, le suivent.
    const names = newNames(m.items || [], key, name);
    if (coded(page)) followNames(m.items || [], names);
    for (const [was, now] of names) {
      const item = (m.items || []).find((x) => x.id === was);
      if (!item) return;
      item.id = now;
      // Ce qui est posé dedans le nomme (« in ») ; le canevas garde l'onglet qu'il en montrait.
      for (const other of m.items) {
        if (other.in === was) other.in = now;
      }
      if (isPopup(item.kind)) renamePopup(m.items, was, now);
      if (page.pages.has(was)) page.pages.set(now, page.pages.get(was));
      page.pages.delete(was);
      if (page.menus.has(was)) page.menus.set(now, page.menus.get(was));
      page.menus.delete(was);
      keepPart('vi', was, now);
      page.sel = new Set([...page.sel].map((k) => (k === was ? now : k)));
    }
  });
}

// ------------------------------------------------------------------------------------------------------------------
// Les onglets d'un élément « onglets »
// ------------------------------------------------------------------------------------------------------------------

// Des onglets disent leur liste (« pages » : un nom et un titre chacun), dans l'ordre : le premier est celui que la
// fenêtre montre au départ. Chaque élément posé dedans dit le sien (« page ») ; sans le dire, il est sur le premier. Le
// nom d'un onglet est celui qu'une variable de texte dit au diagramme.

// Au plus, comme le cœur (kMaxViewPages, src/view.cpp).
const PAGES_MAX = 100;

// Le nom d'un onglet neuf : « onglet3 » pour le troisième, ou le premier nom libre après lui.
function freeTab(item, stem) {
  const taken = new Set(pagesOf(item).map((p) => p.id));
  for (let k = taken.size + 1; ; k++) {
    if (!taken.has(stem + k)) return stem + k;
  }
}

// Montre le contenu d'un onglet sur le canevas ; ce qui était choisi et n'y est pas ne l'est plus (render).
function showTab(page, key, id) {
  const holder = namedItems(page.model).get(key);
  if (!holder || !pagesOf(holder).some((p) => p.id === id) || shownPageOf(page, holder) === id) return;
  page.pages.set(key, id);
  render();
  emit('selection');
}

// Ajoute un onglet, après les autres, et le montre.
function addTab(page, key) {
  const now = namedItems(page.model).get(key);
  if (now?.kind !== 'tabs') return;
  if (pagesOf(now).length >= PAGES_MAX) {
    toast(`Des onglets en ont ${PAGES_MAX} au plus.`, 'error');
    return;
  }
  changeView(page, (m) => {
    const item = m.items.find((x) => x.id === key);
    const list = pagesOf(item);
    const { tab } = stemsOf(page);
    const id = freeTab(item, tab);
    if (list.length) stayFirst(m, key, id, list[0].id);
    list.push({ id, title: `Onglet ${id.slice(tab.length)}` });
    item.pages = list;
    page.pages.set(key, id);
  });
}

// Un élément qui nommait un onglet que ses onglets n'avaient pas était sur le premier : quand un onglet prend ce nom, il
// dit le premier, pour y rester.
function stayFirst(m, key, name, first) {
  for (const other of m.items) {
    if (other.in === key && other.page === name) other.page = first;
  }
}

// Change le titre d'un onglet, ou son nom ({ id, title }) : ce qui est posé sur lui le suit. Un nom qui ne convient pas
// est refusé, et dit pourquoi (le cœur admet ceux d'un élément : src/view.cpp, isItemName).
function editTab(page, key, id, patch) {
  const now = namedItems(page.model).get(key);
  const pages = now?.kind === 'tabs' ? pagesOf(now) : [];
  if (!pages.some((p) => p.id === id)) return id;
  const name = 'id' in patch ? String(patch.id).trim() : id;
  const problem = !isItemName(name) ? 'Un nom d\'onglet : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire ».'
    : name !== id && pages.some((p) => p.id === name) ? `Un autre onglet porte déjà le nom « ${name} ».` : '';
  if (problem) {
    toast(problem, 'error');
    emit('selection');   // le champ reprend le nom de l'onglet
    return id;
  }
  changeView(page, (m) => {
    const item = m.items.find((x) => x.id === key);
    const list = pagesOf(item);
    const p = list.find((x) => x.id === id);
    if ('title' in patch) {
      if (String(patch.title).trim()) p.title = String(patch.title).trim();
      else delete p.title;
    }
    if (name !== id) {
      stayFirst(m, key, name, list[0].id);
      p.id = name;
      for (const other of m.items) {
        if (other.in === key && other.page === id) other.page = name;
      }
      if (page.pages.get(key) === id) page.pages.set(key, name);
    }
    item.pages = list;
  });
  return name;
}

// Déplace un onglet dans la liste. Ce qui ne disait pas son onglet était sur le premier : il le dit, pour y rester quand
// le premier change.
function moveTab(page, key, id, by) {
  changeView(page, (m) => {
    const item = m.items.find((x) => x.id === key);
    const list = item?.kind === 'tabs' ? pagesOf(item) : [];
    const k = list.findIndex((p) => p.id === id);
    if (k < 0 || k + by < 0 || k + by >= list.length) return;
    for (const other of m.items) {
      if (other.in === key && !list.some((p) => p.id === other.page)) other.page = list[0].id;
    }
    list.splice(k + by, 0, ...list.splice(k, 1));
    item.pages = list;
  });
}

// Retire un onglet, et ce qui est posé sur lui. Le dernier ne se retire pas : des onglets en ont au moins un. Le geste
// s'annule.
function removeTab(page, key, id) {
  let gone = 0;
  const done = changeView(page, (m) => {
    const item = m.items.find((x) => x.id === key);
    const list = item?.kind === 'tabs' ? pagesOf(item) : [];
    const k = list.findIndex((p) => p.id === id);
    if (k < 0 || list.length < 2) return;
    const inside = insideOf(m);
    const out = withContents(m, m.items.filter((x) => inside.get(x.id) === key && pageIn(x, item) === id).map((x) => x.id));
    gone = out.size;
    m.items = m.items.filter((x) => !out.has(x.id));
    item.pages = list.filter((p) => p.id !== id);
    page.pages.set(key, item.pages[Math.min(k, item.pages.length - 1)].id);
    page.sel = new Set([...page.sel].filter((chosen) => !out.has(chosen)));
  });
  if (done && gone) toast(`L'onglet est retiré, avec ${gone > 1 ? `ses ${gone} éléments` : 'son élément'}. Ctrl+Z le rend.`, 'info', 6000);
}

// ------------------------------------------------------------------------------------------------------------------
// Les barres de menus
// ------------------------------------------------------------------------------------------------------------------

// Ce que le designer dit d'une barre de menus à l'éditeur de ses menus (menuedit.js) : l'entrée que sa fiche règle — un
// menu, un article, un séparateur — est retenue par la page (page.menus) ; tant que la barre est seule choisie, le
// canevas déroule le menu de cette entrée, et un clic y en choisit une autre.
const menuHost = (page) => ({
  prefix: 'vi',
  picked: page.menus,
  item: (key) => {
    const item = namedItems(page.model).get(key);
    return item?.kind === 'menu' ? item : null;
  },
  change: (fn) => changeView(page, fn),
  room: (item) => roomOf(page.model, item),
  again: showChosen,
  stems: stemsOf(page),
});

// Lie une barre de menus à la variable qui recevra le nom de l'article choisi. Il la faut en commande : une variable
// locale ou globale dont rien ne dit encore le rôle dans la vue le devient (« vars ») ; celle qu'un élément montre déjà
// en indicateur garde son rôle, et la fiche le dit.
function bindMenu(page, key, varId) {
  changeView(page, (m) => {
    const item = (m.items || []).find((x) => x.id === key);
    if (item?.kind !== 'menu') return;
    if (!varId) {
      delete item.var;
      return;
    }
    item.var = varId;
    const v = variablesOf(page).find((x) => x.id === varId);
    if (v) commandOf(m, v);
  });
}

// Règle la fenêtre du programme ; les autres gardent leur distance quand sa taille change.
function setWindow(page, patch) {
  if (isOwn(page)) {   // la feuille où l'on compose : elle n'est pas de l'élément
    page.room = { ...page.room, ...patch };
    render(true);
    return;
  }
  const was = mainRect(page);
  changeView(page, (m) => {
    const w = { ...(m.window || {}) };
    for (const [k, v] of Object.entries(patch)) {
      if (v === null || v === undefined || v === '') delete w[k];
      else w[k] = v;
    }
    m.window = w;
    const now = mainRect({ model: m });
    if (now.w !== was.w || now.h !== was.h) shiftPopups(m.items, was, now);
  });
}

// ------------------------------------------------------------------------------------------------------------------
// Les fichiers de la vue
// ------------------------------------------------------------------------------------------------------------------

// Un nom de fichier que la vue admet : sans accent ni espace (le programme sert ses fichiers par leur nom exact).
function plainName(name) {
  const dot = name.lastIndexOf('.');
  const clean = (text) => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^A-Za-z0-9_-]+/g, '-').replace(/^-+|-+$/g, '');
  return (clean(dot > 0 ? name.slice(0, dot) : name) || 'image') + (dot > 0 ? '.' + clean(name.slice(dot + 1)).toLowerCase() : '');
}

// Demande une image, la range dans le dossier de la vue, et rend son nom ; rien si l'on renonce.
function pickImage(page) {
  return new Promise((done) => {
    const input = h('input', { type: 'file', accept: 'image/png,image/jpeg,image/gif,image/svg+xml,image/webp,image/bmp,image/x-icon,.ico', dataset: { key: 'vd-file' }, hidden: true });
    input.addEventListener('change', async () => {
      const file = input.files?.[0];
      input.remove();
      if (!file) {
        done(null);
        return;
      }
      try {
        const name = await page.addFile(plainName(file.name), await file.arrayBuffer());
        await reloadView(page, true);
        done(name);
      } catch (err) {
        reportError(err);
        done(null);
      }
    });
    input.addEventListener('cancel', () => {
      input.remove();
      done(null);
    });
    document.body.append(input);
    input.click();
  });
}

async function importImage(page, key = null, at = null, into = null) {
  const name = await pickImage(page);
  if (!name) return;
  if (key) {
    patchItem(page, key, { src: name });
    return;
  }
  changeView(page, (m) => {
    if (!Array.isArray(m.items)) m.items = [];
    const item = { id: freeName(page, m, 'image'), kind: 'image', src: name };
    const home = into || (at ? null : homeOf(page));
    const base = into || { x: 0, y: 0 };
    const place = at ? { x: Math.max(0, snap(at.x - base.x, GRID)), y: Math.max(0, snap(at.y - base.y, GRID)) } : freePlace(page, { w: 120, h: 80 }, home);
    if (home) item.in = home.key;
    item.x = place.x;
    item.y = place.y;
    m.items.push(item);
    page.sel = new Set([item.id]);
  });
}

// ------------------------------------------------------------------------------------------------------------------
// Le canevas : un arbre à part, fait comme la page du programme
// ------------------------------------------------------------------------------------------------------------------

// La fenêtre du programme est dessinée dans un arbre à part (shadow DOM), fait comme la page que le programme sert
// (vue.html) : <html>, <body class="filaire-vue">, #filaire-zone, #filaire-feuille. Il a les feuilles de style de cette
// page — style.css et vue.css, recopiées de celles que l'éditeur a chargées —, puis celle de l'utilisateur, perso.css,
// telle qu'elle est écrite dans l'onglet, enregistrée ou non : elle s'applique au canevas comme elle s'appliquera à la
// fenêtre, et à rien d'autre de l'éditeur. L'arbre a son thème, celui de la vue, quel que soit celui de l'éditeur.
//
// Ce que le canevas ne rend pas comme la fenêtre : « vw », « vh » et les règles @media y mesurent la fenêtre de l'éditeur,
// « rem » la taille de sa police ; une police déclarée par @font-face n'y est pas chargée ; rien ne s'y charge d'ailleurs
// que du dossier de la vue ; aucun script n'y tourne. « Exécuter » (F5) montre la vue telle qu'elle est.

// Vrai si ce texte de CSS — la valeur d'une déclaration, une règle — chargerait quelque chose d'ailleurs que du dossier
// de la vue : une adresse (cssLoads, weblang.js, dit ce qui en est une) qui n'est ni un fichier de la vue déjà lu
// (blob:), ni une image écrite dans le texte (data:image/), ni un renvoi dans la page (#…). L'adresse est jugée comme le
// navigateur la lira : sans les blancs qui l'entourent, sans tabulation ni fin de ligne. « about:invalid », que
// cssRehomed écrit à la place d'une adresse qui ne mène nulle part, n'en est pas : le navigateur tente de la lire, et
// s'en plaint dans sa console.
const LOCAL_ADDRESS = /^(?:blob:|data:image\/|#)/i;
const loadsElsewhere = (text) => cssLoads(text, (address) => LOCAL_ADDRESS.test(address.replace(/^[\0- ]+|[\0- ]+$/g, '').replace(/[\t\n\r]/g, '')));

// Une feuille que l'utilisateur écrit, pour l'arbre du canevas : « :root » y désigne sa racine ; elle n'atteint pas
// l'hôte de l'arbre, qui est à l'éditeur (une règle « :host » en est retirée, et un « @scope » qui partirait de lui) ;
// elle ne garde que les sortes de règles connues pour ne rien charger (ni « @font-face » ni « @import », qui ne valent
// d'ailleurs pas dans un arbre à part, ni une règle que cette liste ne connaît pas encore) ; et aucune de ses
// déclarations ne charge quoi que ce soit d'ailleurs que du dossier de la vue. cssRehomed (weblang.js) a déjà mené ses
// adresses aux fichiers de la vue : ici, c'est la feuille telle que le navigateur l'a comprise qui est relue, quelle que
// soit la façon dont elle est écrite.
const RULES_KEPT = new Set(['CSSStyleRule', 'CSSMediaRule', 'CSSSupportsRule', 'CSSKeyframesRule', 'CSSKeyframeRule', 'CSSLayerBlockRule', 'CSSLayerStatementRule',
  'CSSContainerRule', 'CSSScopeRule', 'CSSStartingStyleRule', 'CSSNestedDeclarations', 'CSSPropertyRule', 'CSSCounterStyleRule', 'CSSNamespaceRule']);

function tamed(sheet) {
  const walk = (rules, owner) => {
    for (let k = rules.length - 1; k >= 0; k--) {
      const rule = rules[k];
      const sort = rule.constructor?.name || '';
      const selector = typeof rule.selectorText === 'string' ? rule.selectorText : '';
      // Un « @scope » sans départ part de l'hôte de l'arbre, et « :scope » le désigne alors.
      const reach = sort === 'CSSScopeRule' ? (rule.start ? `${rule.start} ${rule.end || ''}` : ':host') : selector;
      // Une règle sans déclarations ni règles à elle (« @property », « @counter-style ») se juge sur son texte ; un
      // « @namespace » ne nomme qu'un vocabulaire, et ne se retire pas d'une feuille qui a des règles.
      const bare = !rule.style && !rule.cssRules && sort !== 'CSSNamespaceRule';
      if (!RULES_KEPT.has(sort) || /:host\b/i.test(reach) || (bare && loadsElsewhere(rule.cssText))) {
        owner.deleteRule(k);
        continue;
      }
      if (selector.includes(':root')) rule.selectorText = selector.replaceAll(':root', TREE_ROOT);
      if (rule.style) {
        for (const p of [...rule.style]) {
          if (loadsElsewhere(rule.style.getPropertyValue(p))) rule.style.removeProperty(p);
        }
      }
      if (rule.cssRules?.length) walk(rule.cssRules, rule);
    }
  };
  walk(sheet.cssRules, sheet);
  return sheet;
}

// Le thème que la vue donne à la fenêtre du programme, tel qu'il se verrait sur cette machine.
const themeOf = (page) => {
  if (isOwn(page)) return isDark() ? 'dark' : 'light';   // celui de l'éditeur : l'élément prendra celui de chaque IHM
  const said = page.model.window?.theme;
  return said === 'dark' || (said === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light';
};

// Un fichier du dossier de la vue, pour le canevas : l'API ne se lit qu'avec le jeton de la page, qu'une balise <img> ou
// une feuille de style ne savent pas donner. Chacun est lu une fois, et gardé tant qu'il ne change pas de taille.
// Rend { key, ready (la promesse de son adresse) } ; rien si le dossier ne l'a pas.
function fileOf(page, name) {
  const size = page.files.find((f) => f.path === name)?.size;
  if (size === undefined) return null;
  const key = JSON.stringify([page.project, page.own, page.model.key, name, size]);
  if (!images.has(key)) {
    images.set(key, page.readFile(name).then((url) => {
      urls.set(key, url);
      return url;
    }).catch(() => ''));
  }
  return { key, ready: images.get(key) };
}

// Les images du canevas : celles de ses éléments, et celles de ses blocs de HTML.
function loadImages(page) {
  for (const img of ui.sheet.querySelectorAll('img[data-file]')) {
    const name = img.dataset.file;
    const file = fileOf(page, name);
    if (!file) {
      if (img.classList.contains('fd-image')) img.alt = `${name} : absent du dossier de la vue`;
      continue;
    }
    file.ready.then((url) => {
      if (url && img.isConnected) img.src = url;
    });
  }
}

// Une feuille de style, pour le canevas : ses adresses mènent aux fichiers du dossier de la vue, que l'API donne ; les
// autres ne mènent nulle part — le canevas ne charge rien d'ailleurs, et la déclaration qui en nomme une est retirée
// ensuite (tamed, loadsElsewhere) —, et ses « @import » sont retirés. Une image pas encore lue arrive ensuite : la
// feuille est alors refaite.
function homed(page, text) {
  return cssRehomed(text, (address) => {
    const said = address.trim();
    if (/^data:image\//i.test(said) || said.startsWith('#')) return said;
    const file = fileOf(page, said.replace(/^\.\//, '').split(/[?#]/)[0]);
    if (!file) return '';
    if (!urls.has(file.key)) {
      file.ready.then((url) => {
        if (!url || shown !== page) return;
        styled = '';
        drawn = '';
        render();
      });
    }
    return urls.get(file.key) || '';
  });
}

// L'arbre prend le thème de la vue et sa feuille de style ; il suit la grille de l'éditeur, qui n'est qu'à lui. Rend vrai
// si la feuille a changé : ce qui lit ses couleurs une fois (un graphe) est alors à redessiner.
function styleCanvas(page) {
  if (themeOf(page) === 'dark') ui.top.dataset.theme = 'dark';
  else delete ui.top.dataset.theme;
  if (document.documentElement.dataset.grid === 'off') ui.top.dataset.grid = 'off';
  else delete ui.top.dataset.grid;
  const own = handWritten(page) || desktop(page) ? null : page.texts.get(OWN_STYLE);
  const text = own?.loaded ? own.text : '';
  const signature = JSON.stringify([page.project, text, page.files]);
  if (signature === styled) return false;
  styled = signature;
  try {
    ui.own.replaceSync(homed(page, text));
    tamed(ui.own);
  } catch {
    ui.own.replaceSync('');   // une feuille que le navigateur ne laisse pas relire : le canevas s'en passe
  }
  return true;
}

// Un bloc de HTML, sur le canevas : recopié élément par élément, sans rien de ce qui s'exécute ou se charge. Dans le
// programme, c'est la page qui le porte (innerHTML) : la feuille de style de la vue l'atteint là-bas, et donc ici. Ici,
// il ne doit rien pouvoir faire de l'éditeur : il est lu dans un document à part, où rien ne tourne, puis refait par le
// DOM — jamais réécrit en texte. N'y entrent ni script ni cadre ni ce qui charge un autre document, ni gestionnaire
// « on… », ni adresse (un lien garde son aspect, pas sa cible ; une image, seulement si elle est du dossier de la vue ou
// écrite dans le texte) ; et le bloc entier est inerte : rien ne s'y clique, rien n'y prend le clavier.
const SVG_NS = 'http://www.w3.org/2000/svg';
const HTML_NS = 'http://www.w3.org/1999/xhtml';
const BLOCK_DROPPED = new Set(['script', 'iframe', 'frame', 'frameset', 'object', 'embed', 'applet', 'link', 'meta', 'base', 'audio', 'video', 'source', 'track',
  'template', 'noscript', 'slot', 'portal', 'fencedframe', 'bgsound', 'title', 'head', 'html', 'body']);
const BLOCK_SVG = new Set(['svg', 'g', 'path', 'rect', 'circle', 'ellipse', 'line', 'polyline', 'polygon', 'text', 'tspan', 'defs', 'lineargradient', 'radialgradient',
  'stop', 'title', 'desc', 'clippath', 'mask', 'pattern', 'marker', 'symbol', 'use']);
const BLOCK_ADDRESSES = new Set(['href', 'xlink:href', 'src', 'srcset', 'action', 'formaction', 'poster', 'background', 'ping', 'data', 'srcdoc', 'manifest', 'codebase',
  'archive', 'classid', 'usemap', 'longdesc', 'lowsrc', 'dynsrc', 'imagesrcset', 'imagesizes', 'attributionsrc', 'cite', 'profile', 'icon', 'from', 'to', 'values',
  'target', 'formtarget', 'download']);

function blockHtml(page, node, text) {
  const copy = (from, into) => {
    for (const child of from.childNodes) {
      if (child.nodeType === Node.TEXT_NODE) {
        into.append(child.data);
        continue;
      }
      if (child.nodeType !== Node.ELEMENT_NODE) continue;
      const name = child.localName;
      const svg = child.namespaceURI === SVG_NS;
      if (!svg && child.namespaceURI !== HTML_NS) continue;
      if (svg ? !BLOCK_SVG.has(name.toLowerCase()) : BLOCK_DROPPED.has(name) || !/^[a-z][a-z0-9]*$/.test(name)) continue;
      if (!svg && name === 'style') {
        try {
          const sheet = new CSSStyleSheet();
          sheet.replaceSync(homed(page, child.textContent));
          into.append(h('style', {}, [...tamed(sheet).cssRules].map((rule) => rule.cssText).join('\n')));
        } catch { /* une feuille que le navigateur ne laisse pas relire : le bloc s'en passe */ }
        continue;
      }
      const el = svg ? document.createElementNS(SVG_NS, name) : document.createElement(name);
      for (const a of child.attributes) {
        const an = a.name.toLowerCase();
        const value = a.value.trim();
        if (an.startsWith('on') || an === 'autofocus' || an === 'is' || an === 'contenteditable' || an === 'style') continue;
        if (svg && loadsElsewhere(value)) continue;   // un remplissage, un filtre, un masque pris dans un autre document
        if (!svg && name === 'img' && an === 'src') {
          if (/^data:image\//i.test(value)) el.setAttribute('src', value);
          else el.dataset.file = value.replace(/^\.\//, '').split(/[?#]/)[0];
          continue;
        }
        if (BLOCK_ADDRESSES.has(an)) {
          if (an === 'href' && (name === 'a' || name === 'area' || value.startsWith('#'))) el.setAttribute('href', value.startsWith('#') && svg ? value : '#');
          continue;
        }
        try {
          el.setAttribute(a.name, a.value);
        } catch { /* un nom que le DOM refuse */ }
      }
      // Son style, sans ce qui chargerait quelque chose d'ailleurs.
      if (child.hasAttribute('style')) {
        el.style.cssText = homed(page, child.getAttribute('style'));
        for (const p of [...el.style]) {
          if (loadsElsewhere(el.style.getPropertyValue(p))) el.style.removeProperty(p);
        }
      }
      copy(child, el);
      into.append(el);
    }
  };
  copy(new DOMParser().parseFromString(String(text), 'text/html').body, node);
  node.inert = true;
}

// ------------------------------------------------------------------------------------------------------------------
// Le dessin
// ------------------------------------------------------------------------------------------------------------------

export function initDesigner() {
  root = document.getElementById('page');
  // Tant que la vue se lit, le volet a sa place et reste vide. Une vue écrite à la main, ses textes, son aperçu n'ont rien à
  // y prendre.
  addToolbox({
    id: 'vue', title: 'Éléments', search: 'Rechercher un élément',
    when: () => {
      const page = activePage();
      return page?.kind === 'view' && !page.error && (!page.loaded || (!handWritten(page) && paneOf(page) === 'draw'));
    },
    draw: (el, query) => {
      const page = mine();
      if (page) {
        drawPalette(el, query, paletteFamilies(page), { page: page.project, pose: (spec) => {
          if (!shown) return;
          if (spec.own) poseOwn(ownHost(shown), spec.own);
          else addItem(shown, spec);
          toSheet();
        } });
      } else el.replaceChildren();
    },
  });
  initOwn();
  on('own', () => shown && emit('selection'));   // la fiche d'un élément à soi dit ce qu'est devenu son modèle
  for (const evt of ['active', 'analysis', 'state', 'doc']) on(evt, () => render());
  on('view', (page) => {
    if (page !== activePage()) return;
    render();
    emit('selection');   // la fiche suit le modèle
  });
  // Le VI principal vient d'être enregistré : ce que son fichier déclare a pu changer.
  on('doc-saved', (doc) => {
    for (const page of S.tabs) {
      if (page.kind === 'view' && page.loaded && page.project === doc?.project && projectInfo(page.project)?.main === doc.name) reloadView(page, true);
    }
  });
  // Le projet n'a plus de vue web (son IHM a changé) : l'onglet n'a plus rien à modifier.
  on('state', () => {
    const gone = S.tabs.filter((t) => t.kind === 'view' && projectInfo(t.project) && projectInfo(t.project).ihm !== 'web');
    if (gone.length) closeTabs(gone);
  });
  // Un fichier ajouté au dossier de la vue, un modèle ou un texte changé par un autre programme : relus au retour dans la
  // fenêtre (reloadView relit aussi les textes que l'onglet a ouverts, s'ils n'y sont pas modifiés).
  window.addEventListener('focus', () => {
    for (const page of S.tabs) if (page.kind === 'view' && page.loaded) reloadView(page, true);
  });
  // Un texte de la vue vient d'être lu, ou relu : sa zone le montre, et le canevas reprend la feuille de style.
  on('view-text', ({ page, entry }) => {
    if (entry.view && entry.view.input.value !== entry.text) {
      entry.view.input.value = entry.text;
      entry.view.refresh();
    }
    if (page === activePage()) render();
  });
  // La grille de l'éditeur vient d'être montrée ou cachée : le canevas la suit.
  on('prefs', () => shown && ui && styleCanvas(shown));
  // Une frappe dans un texte : la barre dit ce qui reste à enregistrer.
  on('view-text-edited', ({ page }) => page === shown && ui && renderBar());
  // Le système passe au sombre, ou en revient : une vue qui le suit change d'aspect.
  window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
    drawn = '';
    render();
  });
}

// ------------------------------------------------------------------------------------------------------------------
// Les sous-onglets
// ------------------------------------------------------------------------------------------------------------------

// Ce que l'onglet peut montrer : [clé, nom, infobulle]. « draw » est le canevas ; la clé d'un texte est son nom dans le
// dossier de la vue. Une vue dessinée a sa feuille de style et son script, que la page charge après l'avoir dessinée ;
// une vue écrite à la main, sa page et ce que son dossier a d'autres textes de page.
function panesOf(page) {
  if (!handWritten(page)) {
    const desk = desktop(page);
    return [
      ['draw', 'Dessin', 'La fenêtre du programme : ses éléments, posés et réglés à la souris'],
      [OWN_STYLE, 'Style', `${OWN_STYLE} : la feuille de style de la vue, ` + (desk ? 'sans effet dans une fenêtre de bureau' : 'que la page charge une fois ses éléments dessinés')],
      [OWN_SCRIPT, 'Script', `${OWN_SCRIPT} : le script de la vue, ` + (desk ? 'sans effet dans une fenêtre de bureau' : 'que la page charge après sa feuille de style')],
      [PREVIEW, 'Aperçu', desk ? 'La vue, jouée ici sans compiler, dans un navigateur : la fenêtre de bureau la dessine aux mêmes mesures ; un programme simulé lui répond'
        : 'La page de la vue, jouée ici sans compiler : un programme simulé lui répond'],
    ];
  }
  const main = String(page.model.page);
  const others = page.files.map((x) => x.path).filter((p) => TEXTS.test(p) && p !== main).slice(0, 8);
  return [
    ['draw', 'Vue', 'Ce qu\'est cette vue ; les réglages de sa fenêtre sont dans la fiche'],
    [main, 'Page', `${main} : la page que le programme ouvre dans sa fenêtre`],
    ...others.map((p) => [p, p, `${p}, dans le dossier de la vue`]),
    [PREVIEW, 'Aperçu', 'La page de la vue, jouée ici sans compiler : un programme simulé lui répond'],
  ];
}

// Celui qui est montré : un texte que la vue n'a plus (elle est passée du dessin à la main, un fichier a disparu) rend
// la place au premier.
const paneOf = (page) => (panesOf(page).some(([key]) => key === page.pane) ? page.pane : 'draw');
// La vue dont on regarde le dessin : c'est sur lui qu'agissent le menu « Édition » et les raccourcis de l'onglet.
const drawing = () => (mine() && paneOf(mine()) === 'draw' ? mine() : null);
// Pour la barre d'outils (main.js) : « Annuler » et « Rétablir » défont ce dessin ; un texte a l'annulation de sa zone.
export const designerPage = drawing;

// Pour le menu « Affichage » (menubar.js) : les sous-onglets de la vue montrée, celui qui l'est, et de quoi y passer.
export function designerPanes() {
  const page = mine();
  if (!page || isOwn(page)) return [];
  const on = paneOf(page);
  return panesOf(page).map(([key, label]) => ({ label, checked: key === on, show: () => showPane(page, key) }));
}

// Pour le menu « Exécution » (menubar.js) : l'aperçu de la vue montrée — on y passe, ou il repart si on y est déjà.
// Rien, si l'onglet montré n'est pas celui d'une vue.
export function designerPreview() {
  const page = mine();
  if (!page || isOwn(page)) return null;
  return () => {
    if (paneOf(page) === PREVIEW) restartPreview();
    else showPane(page, PREVIEW);
  };
}

function showPane(page, key) {
  if (paneOf(page) === key) return;
  closeEditorPopups();
  page.tabbing = null;
  page.pane = key;
  page.awaited = key === 'draw' || key === PREVIEW ? null : key;   // le texte qu'on vient d'appeler prend le clavier, dès qu'il est lu
  render();
  emit('tabs');        // « Annuler » et « Rétablir », dans la barre d'outils, ne valent que pour le dessin
  emit('selection');
}

// Ce qu'un texte de la vue peut nommer, pour la complétion et les avertissements de son éditeur : les éléments de la
// vue, les variables qu'elle lie — les entrées et les sorties du VI principal, d'office ; une variable locale ou globale,
// si la vue la nomme (comme le cœur : viewNames, src/view.cpp) —, les propriétés que le navigateur connaît, les
// couleurs du thème.
function textContext(page) {
  const vars = variablesOf(page);
  const own = vars.filter((v) => !isGlobal(v));
  // Dans un projet textuel, celles des éléments, chacune sous leur nom ; « ~ » et « filaire- » en marquent que l'outil ajoute.
  const bound = vars.filter((v) => (coded(page) ? v.id === v.name && !/~|^filaire/.test(v.id)
    : (v.scope !== 'local' && !isGlobal(v)) || namesGlobal(page.model, v, isGlobal(v) ? own : [])));
  return {
    elements: handWritten(page) ? [] : readied(page, itemsOf(page), vars).map((it) => ({
      id: it.key,
      what: it.decor ? DECORS[it.decor] : it.alone || coded(page) ? nameOf(it.style, it.control) : it.loose ? 'élément sans variable' : `${nameOf(it.style, it.control)} de « ${it.v.name} »`,
    })),
    screens: screensOf(page.model).map((x) => ({ id: x.id, what: `écran « ${x.title || x.id} »` })),
    windows: handWritten(page) ? [] : popupsOf(itemsOf(page)).map((x) => ({ id: x.id, what: `fenêtre « ${popupTitle(x)} »` })),
    variables: bound.map((v) => ({ name: v.name, id: v.id, role: v.role, what: `${v.role === 'control' ? 'commande' : 'indicateur'}, ${typeLabel(v.type)}` })),
    properties: cssProperties(),
    theme: THEME,
  };
}

// Les couleurs et les polices du thème, que la feuille de style de la vue peut changer d'un mot (« :root { --paper: … } »).
const THEME = [
  ['--paper', 'le fond de la fenêtre'], ['--ink', 'le texte et les traits forts'], ['--ink-2', 'le texte en second plan'], ['--slate', 'les légendes, les unités'],
  ['--surface', 'le fond d\'un bouton, d\'un champ'], ['--panel', 'le fond d\'une liste, d\'un en-tête'], ['--line', 'les bordures, les traits fins'],
  ['--hi', 'ce qui est mis en avant'], ['--ok', 'le vert d\'un état'], ['--warn', 'l\'orange d\'un état'], ['--err', 'le rouge d\'une erreur'],
  ['--plot-bg', 'le fond d\'un graphe'], ['--plot-grid', 'la grille d\'un graphe'], ['--font', 'la police des textes'], ['--mono', 'la police des nombres alignés'],
].map(([name, what]) => ({ name, what }));

// Les propriétés que ce navigateur connaît, une fois pour toutes : « background-color », « -webkit-… ».
let properties = null;
function cssProperties() {
  if (properties) return properties;
  const seen = new Set();
  for (const key in document.documentElement.style) {
    const name = key.replace(/[A-Z]/g, (c) => '-' + c.toLowerCase()).replace(/^webkit-/, '-webkit-');
    if (/^-?[a-z][a-z-]*$/.test(name) && CSS.supports(name, 'initial')) seen.add(name);
  }
  properties = [...seen].sort();
  return properties;
}

// La zone d'un texte de la vue : l'éditeur de code sur toute la place, le numéro des lignes, ce qu'il y a vu. Elle vit
// aussi longtemps que l'onglet : passer d'un sous-onglet à l'autre garde son curseur, son défilement et ce que Ctrl+Z
// sait défaire.
function buildText(page, entry) {
  const language = webLanguage(entry.name);
  const hint = entry.name === OWN_STYLE ? '/* La feuille de style de la vue. Chaque élément y porte son nom :\n   #titre { color: var(--err); }                       Ctrl+Espace les propose */'
    : entry.name === OWN_SCRIPT ? `// Le script de la vue. « filaire » y lit, règle et écoute ${coded(page) ? 'les éléments' : 'les variables'} :\n// filaire.listen('nom', (value) => { … });          Ctrl+Espace les propose` : '';
  const input = h('textarea', { class: 'field mono', dataset: { key: 'vd-text' }, wrap: 'off', 'aria-label': `Texte de ${entry.name}`, placeholder: hint || null });
  input.value = entry.text;
  const pre = h('pre', { class: 'field mono cf-hl', 'aria-hidden': 'true' });
  const gutter = h('pre', { class: 'fp-gutter mono', 'aria-hidden': 'true' });
  const notes = h('ul', { class: 'cf-problems vd-problems', hidden: true });
  const head = h('div', { class: 'fp-head' });
  const view = { root: h('div', { class: 'fp vd-text' }, head, h('div', { class: 'cf multi fp-edit' }, gutter, h('div', { class: 'cf-box' }, pre, input)), notes),
    input, head, lines: 0, top: 0, left: 0, editor: null };
  const number = () => {
    const n = input.value.split('\n').length;
    if (n === view.lines) return;
    view.lines = n;
    gutter.textContent = Array.from({ length: n }, (_, k) => k + 1).join('\n') + '\n';
  };
  const changed = () => {
    number();
    viewTextEdited(page, entry, input.value);
  };
  if (language && input.value.length <= COLOR_MAX) {
    view.editor = attachEditor(input, pre, {
      language: language.name, multiline: true, tabIndents: true, context: () => textContext(page), onInput: changed,
      onProblems: (found) => renderProblems(notes, found, input, 6),
    });
  } else {
    view.root.classList.add('plain');
    input.setAttribute('spellcheck', 'false');
    input.addEventListener('input', changed);
  }
  input.addEventListener('scroll', () => {
    if (!input.isConnected) return;
    view.top = input.scrollTop;
    view.left = input.scrollLeft;
    gutter.scrollTop = input.scrollTop;
  });
  // Le texte a été relu du disque : ses lignes, ses couleurs.
  view.refresh = () => {
    number();
    view.editor?.recheck();
  };
  number();
  return view;
}

// Le texte montré, au-dessus de lui : son chemin, ce qu'il est derrière un « ? », et ce qu'il faut en savoir tout de suite —
// il n'est pas encore dans le dossier, ou la fenêtre de la vue ne s'en sert pas.
function textHead(page, entry) {
  const style = entry.name === OWN_STYLE;
  const idle = (style || entry.name === OWN_SCRIPT) && desktop(page) && !handWritten(page);
  const what = idle ? `La vue a une fenêtre de bureau, sans navigateur : ${style ? 'cette feuille de style ne s\'y applique pas, et le canevas ne l\'applique plus. Elle' : 'ce script ne s\'y exécute pas. Il'} resservira si la vue reprend la fenêtre du navigateur.`
    : style ? 'La page charge cette feuille une fois ses éléments dessinés. Le canevas l\'applique dès qu\'elle est écrite.'
      : entry.name === OWN_SCRIPT ? 'La page charge ce script après sa feuille de style. Il ne tourne pas dans l\'éditeur : « Exécuter » (F5) le montre à l\'œuvre.'
        : entry.name === page.model.page ? 'La page que le programme ouvre dans sa fenêtre.' : 'Un fichier du dossier de la vue, que le programme sert à sa page.';
  const why = (entry.present ? '' : 'L\'enregistrer crée le fichier, dans le dossier de la vue. ') + what;
  const said = [entry.present ? '' : 'Pas encore créé', idle ? 'Sans effet dans une fenêtre de bureau' : ''].filter(Boolean).join(' · ');
  return [
    h('h1', {}, `${page.dir}/${entry.name}`), ask(why, { label: entry.name }),
    h('span', { class: 'fp-kind' + (idle ? ' warn' : ''), dataset: { key: 'vd-text-kind' }, title: why }, said),
    h('button', {
      type: 'button', class: 'btn', dataset: { key: 'vd-reload' }, title: 'Reprendre le texte du fichier sur le disque',
      onclick: async () => {
        if (entry.text !== entry.saved && !(await askConfirm({
          title: 'Relire le fichier ?', message: `Vos modifications non enregistrées de « ${entry.name} » seront perdues.`, okLabel: 'Relire', danger: true,
        }))) return;
        reloadViewText(page, entry.name);
      },
    }, 'Relire'),
  ];
}

function renderText(page, key) {
  const entry = viewText(page, key);
  if (!entry.loaded) {
    ui.code.replaceChildren(h('p', { class: 'page-empty' }, entry.error || 'Lecture du fichier…'));
    return;
  }
  entry.view ||= buildText(page, entry);
  const view = entry.view;
  view.head.replaceChildren(...textHead(page, entry));
  if (ui.code.firstChild !== view.root || ui.code.childNodes.length !== 1) {
    ui.code.replaceChildren(view.root);
    view.input.scrollTop = view.top;    // le navigateur l'oublie quand la zone quitte la page
    view.input.scrollLeft = view.left;
  }
  if (page.awaited === key) {
    page.awaited = null;
    view.input.focus({ preventScroll: true });
  }
  // Les éléments et les variables ont pu changer depuis : ce que le texte en dit est revu.
  const known = JSON.stringify([itemsOf(page).map((it) => it.id), variablesOf(page).map((v) => [v.id, v.name, v.role])]);
  if (view.known !== known) {
    view.known = known;
    view.editor?.recheck();
  }
}

function build() {
  const bar = viewBar('L\'IHM du projet');
  bar.classList.add('vd-bar');
  // La fenêtre du programme, dans son arbre à part : la page de vue.html, et sa feuille, où les éléments se posent.
  const sheet = h('div', { class: 'face-sheet editing vd-sheet', id: 'filaire-feuille', tabindex: '0' });
  const { host, top, own } = pageTree(sheet);
  const grip = h('span', { class: 'face-zone-grip se vd-grip', title: 'Faire glisser pour changer la taille de la fenêtre' });
  const tag = h('div', { class: 'vd-tag' });
  const captions = h('div', { class: 'vd-captions' });
  const win = h('div', { class: 'vd-window' }, host, grip);
  const note = h('div', { class: 'vd-hand' });
  // Les écrans de la vue, puis ses fenêtres : leurs onglets, au-dessus du canevas, où ils restent quand il défile.
  const screens = h('div', { class: 'vd-screens', role: 'tablist', 'aria-label': 'Les écrans de la vue' });
  const popups = h('div', { class: 'vd-screens vd-popups', role: 'tablist', 'aria-label': 'Les fenêtres du programme' });
  const strip = h('div', { class: 'vd-strip' }, screens, popups);
  strip.addEventListener('contextmenu', onContext);
  // La planche : la fenêtre du programme à son coin ; elle couvre ce qu'on a posé à côté et dessous (fitBoard).
  const stage = h('div', { class: 'vd-stage' }, tag, captions, win);
  const board = h('div', { class: 'vd-board' }, stage);
  const scroll = h('div', { class: 'vd-scroll' }, board, note);
  scroll.addEventListener('scroll', () => {
    if (shown && !ui.scroll.hidden) shown.seen = [scroll.scrollLeft, scroll.scrollTop];
  });
  const code = h('div', { class: 'vd-code', hidden: true });
  // L'aperçu : ce qu'il lui faut savoir d'une vue lui est donné d'ici.
  const preview = buildPreview({ variables: variablesOf, fields: fieldsOf, ranges: rangesOf, coded });
  scroll.addEventListener('pointerdown', onDown);
  scroll.addEventListener('contextmenu', onContext);
  scroll.addEventListener('dragover', (e) => {
    if (shown && !handWritten(shown) && e.dataTransfer.types.includes(DRAG)) {
      e.preventDefault();
      e.dataTransfer.dropEffect = 'copy';
    }
  });
  scroll.addEventListener('drop', onDrop);
  grip.addEventListener('pointerdown', dragWindow);
  return { root: h('div', { class: 'vd' }, bar, strip, scroll, code, preview), bar, strip, scroll, board, stage, win, page: host, tried: null, sheet, tag, captions, note, code, preview, top, own, screens, popups };
}

// « Essayer » (trial.js) : l'élément qu'on compose, tel que ses valeurs d'essai le montrent, devant son dessin.
function showTrial(page) {
  const host = isOwn(page) && page.trial.on ? trialView(page, { html: (node, text) => blockHtml(page, node, text) }) : null;
  if (ui.tried !== host) {
    ui.tried?.remove();
    if (host) ui.page.after(host);
    ui.tried = host;
  }
  ui.root.classList.toggle('trying', !!host);
  if (isOwn(page)) ui.tag.textContent = (page.own ? `Votre élément « ${page.own} »` : 'Un élément à vous') + (host ? ' : essai' : '');
}
function endTrial(page) {
  if (!isOwn(page) || !page.trial.on) return;
  page.trial.on = false;
  showTrial(page);
  emit('selection');
}
const trying = (page) => ({ changed: () => showTrial(page), back: () => endTrial(page) });

// Entre quoi varie un nombre que la vue montre, pour l'aperçu : les bornes du premier élément qui le montre et qui en a
// (une glissière, une barre ; l'axe d'un graphe). identifiant de la variable -> [bas, haut] ; ou 'clock', ce que montre une
// horloge : l'heure qu'il est.
function rangesOf(page) {
  const ranges = new Map();
  if (handWritten(page)) return ranges;
  for (const it of readied(page, itemsOf(page), variablesOf(page))) {
    if (it.decor || it.loose || ranges.has(it.v.id)) continue;
    if (it.style === 'clock') ranges.set(it.v.id, 'clock');
    const bounds = isPlot(it.style) ? [it.props.yMin, it.props.yMax] : [it.props.min, it.props.max];
    if (bounds.some((x) => x === undefined || x === null || x === '')) continue;
    const [lo, hi] = bounds.map(Number);
    if (Number.isFinite(lo) && Number.isFinite(hi) && hi > lo) ranges.set(it.v.id, [lo, hi]);
  }
  return ranges;
}

// Ce que vise un geste. Dans l'arbre du canevas, l'événement arrive à l'éditeur au nom de son hôte : sa vraie cible est
// la première de son chemin.
const aimed = (e) => {
  const first = e.composedPath?.()[0];
  return first instanceof Element ? first : e.target;
};

function render(force = false) {
  const page = activePage();
  const here = page?.kind === 'view';
  root.classList.toggle('view', here);
  if (!here) {
    shown = null;
    drawn = '';
    barred = '';
    if (ui) hidePreview();
    return;
  }
  if (!page.loaded) {
    shown = null;
    if (ui) hidePreview();
    root.replaceChildren(h('p', { class: 'page-empty' }, page.error || 'Lecture de la vue…'));
    if (!page.error) viewLoaded(page);
    return;
  }
  if (!ui) ui = build();
  root.hidden = false;   // main.js la montre juste après : ce qu'on dessine se mesure dès à présent
  // Le canevas revient à l'écran, ou change de vue : il reprend où il était défilé.
  const back = shown !== page || !ui.root.isConnected || ui.scroll.hidden;
  if (root.firstChild !== ui.root || root.childNodes.length !== 1) {
    root.replaceChildren(ui.root);
    drawn = '';
    barred = '';
  }
  if (shown !== page) {
    drawn = '';
    barred = '';
  }
  shown = page;
  // La feuille de style d'une vue dessinée : lue avec elle, pour que le canevas l'applique.
  if (!handWritten(page) && !isOwn(page)) viewText(page, OWN_STYLE);
  const pane = paneOf(page);
  renderToolbox();
  ui.strip.hidden = pane !== 'draw' || handWritten(page) || isOwn(page);
  ui.scroll.hidden = pane !== 'draw';
  ui.code.hidden = pane === 'draw' || pane === PREVIEW;
  ui.preview.hidden = pane !== PREVIEW;
  if (pane === PREVIEW) {
    // La page de la vue, jouée : elle repart chaque fois qu'on y revient.
    ui.code.replaceChildren();
    renderBar();
    showPreview(page);
    return;
  }
  hidePreview();
  if (pane !== 'draw') {
    renderBar();
    renderText(page, pane);
    return;
  }
  ui.code.replaceChildren();
  // L'élément que nomme une erreur : il est choisi, et montré.
  let target = null;
  if (page.goto) {
    const aim = itemsOf(page).find((it) => it.id === page.goto);
    if (aim) {
      // Il est sur un autre écran que celui qu'on dessine, ou sur un onglet qu'on ne voit pas : le canevas y passe.
      bringUp(page, aim.id);
      page.sel = new Set([page.goto]);
      target = page.goto;
    }
    page.goto = null;
  }
  // Ce qui est choisi se voit : un élément resté sur un autre écran ne l'est plus.
  const seen = new Set(shownItems(page).map((it) => it.id));
  if ([...page.sel].some((key) => !seen.has(key))) page.sel = new Set([...page.sel].filter((key) => seen.has(key)));
  renderBar();
  const seenAt = page.seen;
  renderCanvas(force);
  if (back) ui.scroll.scrollTo(...seenAt);
  if (target) {
    els.get(target)?.box.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    emit('selection');
  }
}

function renderBar() {
  const page = shown;
  if (!page || heldIn(ui.bar, renderBar)) return;
  const hand = handWritten(page);
  const count = page.sel.size;
  const pane = paneOf(page);
  const panes = panesOf(page);
  const unsaved = (key) => {
    const entry = page.texts.get(key);
    return key === 'draw' ? page.unsaved : !!entry?.loaded && entry.text !== entry.saved;
  };
  // Elle n'est refaite que si ce qu'elle montre a changé : une frappe dans un texte ne la touche pas.
  const signature = JSON.stringify([page.project, page.own, hand, pane, panes, panes.map(([key]) => unsaved(key)), count, zoomOf(page), page.dir, !!page.tabbing]);
  if (signature === barred) return;
  barred = signature;
  const drawn = pane === 'draw' && !hand;   // une page écrite à la main n'a rien à ranger ici
  // Les sous-onglets d'abord : ils disent ce que tout le reste de l'onglet montre. Enregistrer, annuler, exécuter sont dans la
  // barre de l'éditeur ; poser, dans la palette.
  const own = isOwn(page);
  fillBar(ui.bar,
    own ? null : barModes('vd-tab', 'Ce que l\'onglet montre de la vue',
      panes.map(([key, label, title]) => [key, label, title, unsaved(key) ? h('span', { class: 'dot-dirty', title: 'Modifications non enregistrées' }) : null]), pane, (key) => showPane(page, key), 'vd-tabs'),
    drawn ? barGroup('Ranger',
      barButton('vd-align', 'Aligner', {
        icon: 'align-left', menu: true, off: !count, onclick: (e) => alignMenu(page, e.currentTarget),
        title: 'les éléments choisis (deux au moins), les répartir (trois au moins), leur donner la même taille ; un seul se centre dans la fenêtre, ou dans ce qui le contient',
      }),
      barButton('vd-front', 'Devant', { icon: 'front', off: !count, title: 'mettre les éléments choisis devant les autres', onclick: () => reorder(page, [...page.sel], true) }),
      barButton('vd-back', 'Derrière', { icon: 'back', off: !count, title: 'mettre les éléments choisis derrière les autres', onclick: () => reorder(page, [...page.sel], false) })) : null,
    drawn && !own ? barGroup('Clavier', barButton('vd-tab-order', 'Ordre de tabulation', {
      icon: 'tab-order', on: !!page.tabbing, onclick: () => toggleTabbing(page),
      title: 'cliquez les commandes dans l\'ordre où la touche Tab doit les parcourir dans la fenêtre ; Échap, ou ce bouton, pour finir',
    })) : null,
    barGap(),
    drawn ? barGroup('Affichage', zoomSelect(page)) : null,
    own ? barGroup('L\'élément',
      barButton('vd-own-folder', 'Dossier de vos éléments', { icon: 'folder', title: 'dans votre workspace : un fichier par élément', onclick: () => reveal('own').catch(reportError) }),
      helpButton('mes-elements', 'vos éléments')) : barGroup('La vue',
      barButton('vd-folder', 'Dossier de la vue', { icon: 'folder', title: `${page.dir} : ses images, sa feuille de style (perso.css), son script (perso.js)`, onclick: () => reveal('view', page.project).catch(reportError) }),
      coded(page) ? helpButton('ihmtextuelle', 'l\'IHM d\'un projet textuel, et ui.h') : helpButton('vueweb', 'l\'IHM du projet et son éditeur')));
}

function zoomSelect(page) {
  const list = select('vd-zoom', String(zoomOf(page)), ZOOMS, (v) => {
    page.zoom = Number(v);
    render(true);
  });
  list.title = 'L\'échelle du canevas ; celle de la fenêtre du programme n\'en dépend pas';
  list.setAttribute('aria-label', 'Échelle du canevas');
  return list;
}

function alignMenu(page, anchor) {
  const r = anchor.getBoundingClientRect();
  showMenu(r.left, r.bottom + 2, arrangeItems(chosenCount(page), arranging(page), 'vd'));
}

// Les formes qu'un élément peut prendre en gardant ce qu'il montre : [forme, nom]. Celles qui conviennent à sa variable ; dans un projet
// textuel, à la valeur qu'il porte.
function formsOf(page, it) {
  if (it.decor || it.loose) return [];
  const forms = formsFor(it.type, it.control, fieldsOf(page));
  return coded(page) ? forms.filter(([id]) => id === it.style || valueTypes(id).includes(valueType(it.item))) : forms;
}
// Ce que règle le choix de l'une d'elles.
const toForm = (page, it, kind) => ({ ...(coded(page) ? codeForm(it.item, kind) : { kind, w: null, h: null }), ...formStart(kind, it.item, stemsOf(page).branch) });

// Ce que les menus proposent pour l'ordre de tabulation.
const tabMenu = (page) => [
  { key: 'm-view-tab-click', label: 'Numéroter au clic', checked: !!page.tabbing, action: () => toggleTabbing(page) },
  { key: 'm-view-tab-place', label: 'D\'après la position des commandes', action: () => rankByPlace(page) },
  { key: 'm-view-tab-none', label: 'Comme le dessin (aucun rang)', disabled: !ranked(page), action: () => setRanks(page, new Map(), 'clear') },
];

// Les variables dont un élément se sert : la sienne — des onglets et une barre de menus en lient une aussi —, et celles
// qu'il montre avec elle : ce qu'un graphe trace en plus, les branches d'un arbre.
const variablesIn = (vars, it) => [...new Set((isDecor(it.kind) && !decorBinds(it.kind) ? [] : [it.var, ...(Array.isArray(it.more) ? it.more : [])])
  .map((said) => variableOf(vars, said)).filter(Boolean))];

// Une valeur de plus à l'élément qu'on compose : sa fiche la règle.
const newValue = (page) => {
  choose(page, []);
  changeView(page, (m) => { page.value = addValue(m.values, 'Valeur', 'f64', false).id; });
};

// La boîte à outils de la vue : les variables qu'elle peut montrer, et combien d'éléments s'en servent, puis les éléments, à commencer
// par ceux de l'utilisateur.
function paletteFamilies(page) {
  const family = () => ownFamily({ create: () => openOwn(''), edit: openOwn, more: (element) => (shown ? tileEntries(ownHost(shown), element) : []) });
  if (coded(page)) return [family(), ...elementFamilies(Object.keys(DECORS), true)];
  const vars = variablesOf(page);
  const uses = new Map();
  for (const it of itemsOf(page)) {
    for (const v of new Set([...variablesIn(vars, it), ...followed(it).map((said) => variableOf(vars, said)).filter(Boolean)])) uses.set(v.id, (uses.get(v.id) || 0) + 1);
  }
  const row = (v) => variableRow(v, {
    role: v.role === 'control' ? 'une commande' : 'un indicateur', does: 'Cliquez pour la montrer, ou glissez-la sur la fenêtre', used: uses.has(v.id), count: uses.get(v.id) || 0,
  });
  if (isOwn(page)) {
    return [
      {
        key: 'vars', title: 'Ses valeurs', rows: vars.map(row), topic: 'mes-elements',
        why: 'Ce que montrent les pièces de l\'élément : une fois posé, chacune se lie à une variable. Cliquée, une valeur arrive dans une pièce de plus qui la montre.',
        tools: () => [barButton('vd-new-value', 'Ajouter une valeur', { icon: 'add', onclick: () => shown && newValue(shown) })],
      },
      ...elementFamilies(Object.keys(DECORS).filter((kind) => !movesScreen(kind) && !isPopup(kind))).filter((family) => family.key !== 'screens'),
    ];
  }
  return [
    {
      key: 'vars', title: 'Variables du VI', rows: vars.filter((v) => !isGlobal(v)).map(row),
      why: 'Les entrées, les sorties et les variables locales du VI principal : une entrée se règle dans la fenêtre, une sortie s\'y lit. Cliquée, une variable arrive dans un élément qui lui convient ; lâchée sur un élément sans variable, elle s\'y lie.',
      tools: () => [
        barButton('vd-all', 'Poser les entrées et les sorties', { icon: 'pose-all', title: 'un élément pour chacune de celles du VI principal que la vue ne montre pas encore', onclick: () => shown && addAll(shown) }),
        barButton('vd-new-var', 'Créer une variable', { icon: 'add', title: 'locale au VI principal, et posée sur la vue', onclick: () => shown && newVariable(shown) }),
      ],
    },
    // Les globales du projet : un sous-VI montre une valeur, ou lit un réglage, sans passer par le VI principal.
    {
      key: 'globals', title: 'Variables globales', rows: vars.filter(isGlobal).map(row),
      why: 'Tous les VI du projet les lisent et les écrivent : la fenêtre les règle ou les montre, selon le rôle choisi dans la fiche.', topic: 'globales',
    },
    family(),
    ...elementFamilies(),
  ];
}

// Ce que porte un élément que rien ne lie : le nom de la valeur qu'il attend, pour une pièce d'un élément à soi. Dans la page de
// celui-ci, une valeur d'un type que seul son projet connaît se lit de même.
function namesShown(page) {
  if (!isOwn(page)) return valueNames(itemsOf(page));
  const names = new Map(page.model.values.filter((v) => !v.type).map((v) => [v.id, v.name]));
  return new Map(itemsOf(page).filter((it) => names.has(it.var)).map((it) => [it.id, names.get(it.var)]));
}

function renderCanvas(force) {
  const page = shown;
  const hand = handWritten(page);
  const win = windowOf(page);
  const zoom = zoomOf(page);
  const vars = variablesOf(page);
  const fields = fieldsOf(page);
  // Ce dont dépend le dessin : les éléments, les variables et leurs types, la fenêtre, les types du projet, les fichiers.
  const screens = screensOf(page.model);
  const screen = screenOf(page);
  const popups = popupsOf(itemsOf(page));
  const types = coded(page) ? codeOf(page).types : projectInfo(page.project)?.types;
  const signature = JSON.stringify([page.project, page.own, page.model.values, hand ? [page.model.page, keepsElements(page)] : itemsOf(page), win.w, win.h, win.fit, zoom, vars, types,
    page.files, themeOf(page), !!page.tabbing, screens, screen, page.model.window?.screen, [...page.pages], desktop(page)]);
  const restyled = styleCanvas(page);
  if (!force && !restyled && signature === drawn) {
    paintSelection();
    return;
  }
  drawn = signature;
  ui.root.classList.toggle('hand', hand);
  ui.note.hidden = !hand;
  ui.stage.hidden = hand;
  if (hand) {
    els = new Map();
    ui.sheet.replaceChildren();
    ui.note.replaceChildren(
      h('div', { class: 'vd-hand-head' }, h('strong', {}, 'Page écrite à la main'),
        ask('Le programme ouvre cette page dans sa fenêtre ; elle lit et règle les variables par filaire.js. Ses feuilles de style et ses scripts ont leur sous-onglet. '
          + 'Pour dessiner la vue à sa place, choisissez « Dessinée ici » dans la fiche : le fichier de la page reste dans son dossier.', { label: 'Page écrite à la main' })),
      h('p', { class: 'vd-hand-file' }, `${page.dir}/${page.model.page}`),
      ...(keepsElements(page) ? [remark('vd-kit', 'Garde les éléments de Filaire',
        `Chaque boîte qui porte data-filaire — sa forme, sa variable, ses réglages — est dessinée par ${KIT_MODULE}, que le programme fournit, et vit comme dans une vue dessinée.`)] : []),
      h('div', { class: 'insp-actions' },
        h('button', { type: 'button', dataset: { key: 'vd-write-page' }, onclick: () => showPane(page, String(page.model.page)) }, 'Écrire la page'),
        h('button', { type: 'button', dataset: { key: 'vd-open-folder' }, onclick: () => reveal('view', page.project).catch(reportError) }, 'Ouvrir le dossier')));
    return;
  }
  Object.assign(ui.stage.style, { width: win.w * zoom + 'px', height: win.h * zoom + 'px' });
  Object.assign(ui.win.style, { width: win.w + 'px', height: win.h + 'px', transform: zoom === 1 ? '' : `scale(${zoom})` });
  ui.root.classList.toggle('own', isOwn(page));
  ui.tag.textContent = page.tabbing ? 'Ordre de tabulation : cliquez les commandes dans l\'ordre où la touche Tab doit les parcourir. Échap pour finir.'
    : `Fenêtre du programme, ${win.w} × ${win.h}` + (win.fit === 'scale' ? ', à l\'échelle' : '') + (desktop(page) ? ', de bureau' : '');
  ui.sheet.classList.toggle('tabbing', !!page.tabbing);
  renderScreens();
  renderPopups();
  // L'écran qu'on dessine, comme la page du programme le dit, sous ses deux noms : la feuille de style de la vue peut le nommer.
  for (const name of ['shownScreen', 'ecranMontre']) {
    if (screen) ui.top.dataset[name] = screen;
    else delete ui.top.dataset[name];
  }
  const list = readied(page, shownItems(page), vars, namesShown(page));
  // Chaque boîte porte le nom de son élément, comme dans la page du programme : la feuille de style de la vue le nomme.
  els = drawView(ui.sheet, list, {
    fields, variables: vars, editing: true, ids: true, screens, screen, popups,
    page: (key) => page.pages.get(key),
    value: (it) => initialOf(it.v, it.type, fields),
    image: () => '',
    html: (node, text) => blockHtml(page, node, text),
    browse: async () => null,   // le petit dossier d'un champ s'y voit, et n'y ouvre rien
    frames: desktop(page) ? APART : null,
  });
  const blocks = blocksSaid(itemsOf(page), vars);
  for (const e of els.values()) {
    const it = e.it;
    // Ce que l'onglet « Erreurs » dit de l'élément se voit aussi ici ; d'une pièce d'un élément à soi, sinon, ce que cet élément montre.
    e.box.classList.toggle('missing', !!it.missing && !isOwn(page));
    e.box.classList.toggle('unfit', !!it.unfit);
    e.box.classList.toggle('vd-block', isWrapper(it.item));
    const wrong = it.decor || isOwn(page) ? '' : it.missing ? `« ${it.item.var} » : ${hasGlobals(page) ? 'ni le VI principal ni les variables globales du projet n\'ont' : 'le VI principal n\'a pas'} cette variable, ou son type ne se montre pas.`
      : it.loose && !it.alone ? waitingSaid(itemsOf(page), it.key) || 'Cet élément n\'est lié à aucune variable : glissez-en une dessus, ou choisissez-la dans sa fiche.'
        : it.unfit ? `La forme « ${FORMS[it.item.kind]} » ne convient pas à « ${it.v.name} » : l'élément prend la forme « ${nameOf(it.style, it.control)} ».` : '';
    e.box.title = wrong || blocks.get(it.key) || '';
    // L'ordre de tabulation, tant qu'on le règle : le rang de ce qui prend le clavier, ou un point s'il n'en a pas.
    if (page.tabbing && takesKeyboard(it)) {
      const rank = tabRank(it.item);
      e.box.append(h('span', { class: 'vd-rank' + (rank ? '' : ' none'), dataset: { rank: String(rank) }, title: rank ? `Rang de tabulation : ${rank}` : 'Sans rang : après ceux qui en ont un' }, rank ? String(rank) : '·'));
    }
  }
  dimLinks(page, screens, screen, vars, popups);
  // Ce que sa fenêtre contient : le reste est dans les autres.
  const apart = windowsOf(itemsOf(page), insideOf(page.model));
  if (isOwn(page) && !list.length) {
    ui.sheet.append(h('div', { class: 'face-empty vd-empty' }, h('p', {}, 'L\'élément est vide.'), h('p', {}, 'Cliquez un élément de la palette, ou glissez-le ici.')));
  } else if (!list.some((it) => !isPopup(it.decor) && !apart.has(it.key))) {
    const some = !coded(page) && vars.some((v) => v.scope !== 'local');
    ui.sheet.append(h('div', { class: 'face-empty vd-empty' },
      h('p', {}, screen ? 'Cet écran est vide.' : popups.length ? 'La fenêtre du programme est vide.' : 'La vue est vide.'),
      h('p', {}, `Cliquez ${coded(page) ? '' : 'une variable ou '}un élément de la palette, ou glissez-le ici.`),
      some ? h('div', { class: 'insp-actions' }, h('button', { type: 'button', dataset: { key: 'vd-all-empty' }, onclick: () => addAll(page) }, 'Poser les entrées et les sorties du VI principal')) : null));
  }
  drawCaptions(page);
  fitBoard(page);
  loadImages(page);
  paintSelection();
  if (isOwn(page)) page.boxes = boxesShown();   // de quoi compter sa taille en l'enregistrant, même d'un autre onglet
  showTrial(page);
}

// Ce qui mène d'un écran à l'autre est éteint sur le canevas quand la fenêtre du programme l'éteindra (startScreens,
// vue.js) : ce qui ne mène nulle part depuis l'écran dessiné — « Précédent » sur le premier écran, « Suivant » sur le
// dernier, un écran que la vue n'a pas — ; et, quand la variable de l'écran montré est un indicateur, tout ce qui mène à
// un autre écran, puisque seul le diagramme choisit. De même ce qui ouvre une fenêtre que la vue n'a pas. Une balise d'un
// bloc de HTML qui dit où elle mène (data-goto) suit la même règle. Rien ne s'y clique de toute façon : c'est ce que la
// fenêtre montrera.
function dimLinks(page, screens, screen, vars, popups) {
  const said = typeof page.model.window?.screen === 'string' ? page.model.window.screen : '';
  const bound = said ? variableOf(vars.filter(saysScreen), said) : null;
  const free = !bound || bound.role === 'control';
  for (const node of ui.sheet.querySelectorAll(LEADS)) {
    if (!('disabled' in node)) continue;
    const to = leadSaid(node);
    if (movesPopup(to)) node.disabled = opensPopup(to) && !popups.some((x) => '#' + x.id === to);
    else if (screens.length) {
      const target = screenTo(screens, screen, to);
      node.disabled = !target || (!free && target !== screen);
    }
  }
}

// Les écrans de la vue, au-dessus de la fenêtre : un onglet chacun, dans l'ordre — celui qu'on dessine est marqué —,
// puis de quoi en ajouter un. Un clic y passe ; le clic droit le renomme, le recopie, le range, le retire.
function renderScreens() {
  const page = shown;
  if (!page || heldIn(ui.screens, renderScreens)) return;
  const screens = screensOf(page.model);
  const current = screenOf(page);
  ui.screens.replaceChildren(
    ...(screens.length ? [h('span', { class: 'vd-strip-name' }, 'Écrans')] : []),
    ...screens.map((x, k) => h('button', {
      type: 'button', class: 'vd-screen' + (x.id === current ? ' on' : ''), role: 'tab', 'aria-selected': x.id === current ? 'true' : 'false',
      dataset: { key: 'vd-screen', screen: x.id },
      title: `L'écran « ${x.id} »${k ? '' : ', que la fenêtre montre au départ'} : un clic le dessine ; le clic droit le renomme, le recopie, le range, le retire`,
      onclick: () => showScreen(page, x.id),
    }, x.title || x.id)),
    h('button', {
      type: 'button', class: 'vd-screen vd-screen-add', dataset: { key: 'vd-screen-add' }, 'aria-label': 'Ajouter un écran',
      title: screens.length ? 'Ajouter un écran' : 'Ajouter un écran : la fenêtre en montre alors un à la fois, et ce qui est dessiné ici devient le premier',
      onclick: () => addScreen(page),
    }, screens.length ? '+' : '+ Écran'));
}

function paintSelection() {
  if (!shown) return;
  // D'une pièce choisie, l'élément à soi où elle est se voit aussi.
  const around = blocksAround(itemsOf(shown), shown.sel);
  for (const [key, e] of els) {
    e.box.classList.toggle('selected', shown.sel.has(key));
    e.box.classList.toggle('vd-within', around.has(key));
  }
  // La fenêtre où est ce qu'on a choisi est la fenêtre courante : son onglet le dit, et ce qu'on lit dessous.
  followFront(shown);
  markFront([...ui.popups.querySelectorAll('[data-popup]'), ...ui.captions.children], frontOf(shown));
  // D'une barre de menus choisie seule, le canevas déroule le menu qu'on règle dans sa fiche, et y cerne ce qu'on règle.
  for (const [key, e] of els) {
    if (e.it.decor !== 'menu') continue;
    const now = shown.sel.size === 1 && shown.sel.has(key) && !shown.tabbing ? shownEntryOf(shown.menus, key, e.it.item) : null;
    unfoldIn(e.box, e.it.item, now ? now.menu : -1, now ? now.line : -1);
  }
  // De même la colonne, la branche qu'on règle, d'un tableur ou d'un arbre choisi seul.
  markParts('vi', els, shown.sel.size === 1 && !shown.tabbing ? [...shown.sel][0] : '');
  // La barre dit ce qui s'applique aux éléments choisis : il en faut un — seul, il se centre encore dans la fenêtre.
  for (const key of ['vd-front', 'vd-back', 'vd-align']) {
    const b = ui.bar.querySelector(`[data-key="${key}"]`);
    if (b) b.disabled = handWritten(shown) || !shown.sel.size;
  }
  const save = ui.bar.querySelector('[data-key="vd-save"]');
  if (save) save.disabled = !shown.dirty;
}

// Redessine ce qui marque les éléments choisis, et leur fiche.
function showChosen() {
  paintSelection();
  emit('selection');
}

function choose(page, keys) {
  page.sel = new Set(keys);
  showChosen();
}

// ------------------------------------------------------------------------------------------------------------------
// La souris, le clavier
// ------------------------------------------------------------------------------------------------------------------

// Un point de la fenêtre du navigateur, sur la feuille : en pixels du modèle.
function sheetPoint(e) {
  const r = ui.sheet.getBoundingClientRect();
  const zoom = zoomOf(shown);
  return { x: (e.clientX - r.left) / zoom, y: (e.clientY - r.top) / zoom };
}

// Un clic sur une barre de défilement du canevas n'en est pas un sur la planche.
function onBars(e) {
  const r = ui.scroll.getBoundingClientRect();
  return e.clientX >= r.left + ui.scroll.clientWidth || e.clientY >= r.top + ui.scroll.clientHeight;
}

function onDown(e) {
  const page = shown;
  const target = aimed(e);
  if (!page || handWritten(page) || e.button !== 0 || onBars(e) || target.closest('.vd-grip, .vd-empty button')) return;
  const box = target.closest('.face-item');
  ui.sheet.focus({ preventScroll: true });
  endTrial(page);   // un geste sur le canevas est fait au dessin, et doit se voir
  if (page.tabbing) {
    // On règle l'ordre de tabulation : un clic sur une commande lui donne son rang ; un clic sur le fond finit.
    e.preventDefault();
    const el = box ? els.get(box.dataset.key) : null;
    if (el) tabClick(page, el.it);
    else toggleTabbing(page, false);
    return;
  }
  // Ce qu'on choisit : l'élément pressé, ou l'élément à soi dont il est une pièce, tant qu'on n'a rien choisi dedans.
  const inside = insideOf(page.model);
  const byId = namedItems(page.model);
  const key = box ? clickedIn(itemsOf(page), box.dataset.key, page.sel) : '';
  const whole = isBlock(byId.get(key)) && ![...page.sel].some((k) => holdChain(inside, k).includes(key));
  // Le fond de la fenêtre, et l'intérieur d'un conteneur, qui en est un aussi : on y trace un cadre de sélection. Un
  // conteneur se déplace par son bord, sa barre de titre ou sa barre d'onglets, comme tout élément ; un élément à soi, par
  // n'importe où.
  const inner = box && !whole && !target.closest('.face-grip, .fd-tab') ? innerAt(box, sheetPoint(e)) : null;
  if (!box || inner) {
    bandSelect(e, page, inner);
    return;
  }
  e.preventDefault();
  const again = page.sel.size === 1 && page.sel.has(key);
  const grip = target.closest('.face-grip')?.dataset.grip;
  if (!grip && (e.shiftKey || e.ctrlKey || e.metaKey)) {
    const next = new Set(page.sel);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    choose(page, next);
  } else if (!page.sel.has(key)) {
    choose(page, [key]);
  }
  // L'onglet pressé, dans une barre d'onglets : relâché sans avoir bougé, le canevas montre son contenu.
  const tab = grip ? null : target.closest('.fd-tab[data-onglet]');
  // L'entrée pressée, dans une barre de menus : relâchée sans avoir bougé, sa fiche la règle, et le canevas déroule
  // son menu. De même le titre d'une colonne dans un tableur, une branche dans un arbre. D'un élément à soi déjà choisi, le
  // second clic choisit ce qu'on vise dedans.
  const plain = !grip && !e.shiftKey && !e.ctrlKey && !e.metaKey;
  const itself = plain && key === box.dataset.key;
  const entry = itself ? entryAt(box, e.clientX, e.clientY) : '';
  const part = itself ? partAt(box, e.clientX, e.clientY) : '';
  const deeper = plain && again && !itself ? deeperIn(itemsOf(page), box.dataset.key, key) : '';
  // Ce qu'on déplace : ce qui est choisi, hors ce qu'un conteneur choisi contient déjà — cela le suit. Chacun avec sa
  // place sur la feuille, le coin d'où sa place se compte, et ce qui le contient.
  const moved = grip ? [] : outermost(page.model, [...page.sel]).map((k) => els.get(k)).filter(Boolean).map((el) => {
    const holder = byId.get(inside.get(el.it.key));
    const place = placeOf(el.box);
    return { el, ...place, least: leastOf(el.it, place), origin: originOf(el.box), from: holder ? holder.id : '', page: holder?.kind === 'tabs' ? pageIn(el.it.item, holder) : '' };
  });
  // Celui qu'on tient : l'élément pressé, ou le conteneur choisi qui le contient.
  const held = moved.find((m) => m.el.box.contains(box));
  const skip = (b) => moved.some((m) => m.el.box.contains(b));
  const own = held ? holdChain(inside, held.el.it.key) : [];
  // Une fenêtre se déplace sur la planche, sans jamais entrer dans une autre : c'est sa fiche qui dit de laquelle elle dépend.
  const popup = isPopup(held?.el.it.decor);
  const framed = grip && isPopup(byId.get(key)?.kind) ? byId.get(key) : null;   // celle dont on tire le bord
  const from = sheetPoint(e);
  // Ce qui vient sur la grille : ce qu'on tient — pris par un de ses éléments, un conteneur choisi est ce qui bouge.
  const was = { ...rectOf(held ? held.el.box : box) };
  const { it } = els.get(box.dataset.key);
  const turning = grip === 'turn' ? turnFrom(box, it, placeOf(box), from) : null;   // on le tourne
  const before = angleOf(it);
  let angle = before;
  let corner = {};                                                                  // où va un élément tourné dont on tire un bord
  let changed = false;
  // Le coin règle aussi la hauteur ; celle qui suivait le contenu de l'élément ne s'écrit que si on la change. Au pied d'un
  // trait debout, elle seule se règle.
  const wide = grip !== 's';
  const deep = grip === 'se' || grip === 's';
  let tall = deep && box.classList.contains('sized');
  let aim = null;   // le conteneur visé, pendant qu'on déplace
  const aimAt = (inner2) => {
    if (aim?.key === inner2?.key) return;
    if (aim) els.get(aim.key)?.box.classList.remove('vd-into');
    aim = inner2;
    if (aim) els.get(aim.key)?.box.classList.add('vd-into');
  };
  // La taille où l'on a tiré le bord : au pas de la grille ; d'une fenêtre, celle de son contenu.
  const pulled = () => {
    const r = rectOf(box);
    const { w, h: height } = framed ? contentOf(framed, r) : { w: snap(r.w, GRID), h: snap(r.h, GRID) };
    return { ...(wide ? { w } : {}), ...(tall ? { h: height } : {}) };
  };
  const edges = scrollAtEdges(ui.scroll, (ev) => move(ev));
  const move = (ev) => {
    const at = sheetPoint(ev);
    if (turning) {
      angle = turning(at, ev.shiftKey);
      changed = changed || angle !== before;
      sayAngle(angle);
      return;
    }
    const [dx, dy] = (grip ? pullStep(it, at.x - from.x, at.y - from.y) : [at.x - from.x, at.y - from.y]).map((d) => snap(d, GRID));
    if (!dx && !dy && !changed) return;
    edges.note(ev);
    if (grip) {
      changed = true;
      tall = deep && (tall || dy !== 0);
      const size = framed ? popupFrame({ ...framed, ...contentOf(framed, { w: was.w + dx, h: was.h + (tall ? dy : 0) }) }) : null;
      if (wide) box.style.width = (size ? size.wide : Math.max(2 * GRID, was.w + dx)) + 'px';
      if (tall) {
        box.style.height = (size ? size.tall : Math.max(2 * GRID, was.h + dy)) + 'px';
        box.classList.add('sized');
      }
      corner = keepCorner(box, it, was);
      if (isBlock(byId.get(key))) stretchPieces(page, key, pulled());
      if (size) drawCaptions(page, { [key]: size });
      fitBoard(page, { grow: true });
      return;
    }
    if (!changed) {
      // Ce qu'on déplace quitte son conteneur le temps du geste : il se voit partout sur la planche, d'où qu'il vienne.
      for (const m of moved) {
        ui.sheet.append(m.el.box);
        m.el.box.classList.add('vd-moved');
      }
    }
    changed = true;
    // L'élément qu'on tire vient sur la grille ; les autres le suivent du même pas, sans y revenir chacun de son côté :
    // ce qu'on a rangé au pixel — centré, réparti — reste rangé quand on le déplace.
    const [sx, sy] = stepOnGrid(was, dx, dy, GRID);
    for (const m of moved) {
      m.el.box.style.left = Math.max(m.least.x, m.x + sx) + 'px';
      m.el.box.style.top = Math.max(m.least.y, m.y + sy) + 'px';
    }
    if (popup) drawCaptions(page);
    else aimAt(holderAt(ev.clientX, ev.clientY, skip, own));
    fitBoard(page, { grow: true });
  };
  const up = (ev) => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    edges.stop();
    if (!changed) {
      if (deeper) choose(page, [deeper]);
      if (tab) showTab(page, box.dataset.key, tab.dataset.onglet);
      else if (entry) showEntry(menuHost(page), key, entry);
      else if (part) {
        showPart('vi', key, part);
        showChosen();
      }
      return;
    }
    if (turning) {
      patchItem(page, key, { angle: angle || null });
    } else if (grip) {
      changeView(page, (m) => {
        sizeItem(m.items || [], key, pulled());
        Object.assign((m.items || []).find((x) => x.id === key), corner);
      });
    } else {
      // Où l'on lâche : sur un panneau, sur des onglets, sur une fenêtre — ce qu'on tient y entre —, ou sur celle du
      // programme — il en sort. Tout ce qu'on déplace avec lui le suit ; s'il reste où il était posé, chacun reste où il
      // l'était. Lâché hors de toute fenêtre, ce qui était dans l'une d'elles y reste, à son bord (kept).
      const into = popup ? null : holderAt(ev.clientX, ev.clientY, skip, own);
      aimAt(null);
      const kept = held && !popup && !into && windowOfHolder(page.model, held.from) && !windowAt(page, ev) ? innerOf(els.get(held.from).box) : null;
      const to = into ? into.key : '';
      const rehomed = !!held && !popup && !kept && (to !== held.from || (into ? into.page : '') !== held.page);
      const base = kept || into || { x: 0, y: 0 };
      // Dans son nouveau conteneur, ce qu'on tient vient sur la grille ; le reste garde sa place par rapport à lui.
      const at = held ? rectOf(held.el.box) : null;
      const near = (k, side) => clamp(snap(at[k] - base[k], GRID), kept ? 0 : -Infinity, kept ? Math.max(0, Math.floor((kept[side] - at[side]) / GRID) * GRID) : Infinity) - (at[k] - base[k]);
      const fix = rehomed || kept ? { x: near('x', 'w'), y: near('y', 'h') } : { x: 0, y: 0 };
      rehome(page, moved.map((m) => {
        const r = rectOf(m.el.box);   // sur la feuille : la boîte y est posée le temps du geste
        if (isPopup(m.el.it.decor)) return { key: m.el.it.key, x: r.x, y: r.y };
        return rehomed ? { key: m.el.it.key, into: to, page: into ? into.page : '', x: r.x - base.x + fix.x, y: r.y - base.y + fix.y }
          : { key: m.el.it.key, x: r.x - m.origin.x + fix.x, y: r.y - m.origin.y + fix.y };
      }));
    }
    drawn = '';   // ce que le geste a laissé sur les boîtes est redessiné d'après le modèle
    render();
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up);
}

// Pendant qu'on tourne un élément, sa fiche dit son angle.
const sayAngle = (angle) => { const input = document.querySelector('#inspector [data-key="vi-angle"]'); if (input) input.value = angle ? String(angle) : ''; };

// Pendant qu'on tire le bord d'un élément à soi : ses pièces s'étirent avec lui.
function stretchPieces(page, key, size) {
  const items = clone(itemsOf(page));
  resizeBlock(items, key, size);
  for (const item of items) {
    const e = els.get(item.id);
    if (e && item.id !== key) placeBox(e.box, { ...e.it, item, props: item });
  }
}

// À cette distance du bord de son intérieur, en pixels du modèle, un conteneur se prend encore par son bord.
const EDGE = 8;
// L'intérieur d'un conteneur, si ce point de la feuille y est, loin de son bord : là, un geste trace un cadre de
// sélection ; ailleurs sur le conteneur, il le déplace.
function innerAt(box, at) {
  const inner = innerOf(box);
  return inner && at.x >= inner.x + EDGE && at.x <= inner.x + inner.w - EDGE && at.y >= inner.y + EDGE && at.y <= inner.y + inner.h - EDGE ? inner : null;
}

// Un cadre de sélection, tracé sur le fond de la fenêtre ou dans l'intérieur d'un conteneur (within) : il prend ce qu'il
// touche parmi ce qui y est posé — un conteneur se prend d'un bloc, avec ce qu'il contient, un élément à soi dès qu'il touche
// une de ses pièces ; et, parti de la fenêtre du programme (main), il ne prend pas les autres fenêtres qu'il touche. Un simple
// clic ne choisit plus rien sur le fond ; dans un conteneur, il le choisit.
function bandSelect(e, page, within) {
  const parent = within ? within.hold : ui.sheet;
  const main = !within && windowAt(page, e)?.key === POPUP_MAIN;
  const from = sheetPoint(e);
  const band = h('div', { class: 'vd-band' });
  let drawnBand = false;
  const reach = (ev) => {
    const to = sheetPoint(ev);
    return { x: Math.min(from.x, to.x), y: Math.min(from.y, to.y), w: Math.abs(to.x - from.x), h: Math.abs(to.y - from.y) };
  };
  const edges = scrollAtEdges(ui.scroll, (ev) => move(ev));
  const move = (ev) => {
    const r = reach(ev);
    if (!drawnBand && r.w < 4 && r.h < 4) return;
    if (!drawnBand) ui.sheet.append(band);
    drawnBand = true;
    edges.note(ev);
    Object.assign(band.style, { left: r.x + 'px', top: r.y + 'px', width: r.w + 'px', height: r.h + 'px' });
  };
  const up = (ev) => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    edges.stop();
    band.remove();
    const more = e.shiftKey || e.ctrlKey || e.metaKey;
    if (main) page.front = '';
    if (!drawnBand) {
      if (!within) {
        if (page.sel.size) choose(page, []);
        else paintSelection();
      } else if (more) {
        const next = new Set(page.sel);
        if (next.has(within.key)) next.delete(within.key);
        else next.add(within.key);
        choose(page, next);
      } else {
        choose(page, [within.key]);
      }
      return;
    }
    const r = reach(ev);
    const touched = (box) => {
      const b = seenAt(els.get(box.dataset.key).it, placeOf(box));
      return b.x < r.x + r.w && b.x + b.w > r.x && b.y < r.y + r.h && b.y + b.h > r.y;
    };
    const hit = [...els].filter(([, el]) => {
      if (el.box.parentNode !== parent || (main && isPopup(el.it.decor))) return false;
      return isWrapper(el.it.item) ? [...el.box.querySelectorAll('.face-item')].some(touched) : touched(el.box);
    }).map(([key]) => key);
    choose(page, e.shiftKey ? [...new Set([...page.sel, ...hit])] : hit);
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up);
  e.preventDefault();
}

// La poignée de la fenêtre : sa taille, au pas de la grille.
function dragWindow(e) {
  const page = shown;
  if (!page || e.button !== 0) return;
  e.preventDefault();
  e.stopPropagation();
  const zoom = zoomOf(page);
  const own = windowOf(page);
  const from = sheetPoint(e);
  const size = (ev) => {
    const at = sheetPoint(ev);
    return { w: clamp(snap(own.w + at.x - from.x, GRID), 80, 10000), h: clamp(snap(own.h + at.y - from.y, GRID), 80, 10000) };
  };
  const edges = scrollAtEdges(ui.scroll, (ev) => move(ev));
  const move = (ev) => {
    const now = size(ev);
    if (now.w !== own.w || now.h !== own.h) edges.note(ev);
    Object.assign(ui.win.style, { width: now.w + 'px', height: now.h + 'px' });
    Object.assign(ui.stage.style, { width: now.w * zoom + 'px', height: now.h * zoom + 'px' });
    fitBoard(page, { main: now, grow: true });
    if (!isOwn(page)) ui.tag.textContent = `Fenêtre du programme, ${now.w} × ${now.h}`;
  };
  const up = (ev) => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    edges.stop();
    const now = size(ev);
    if (now.w !== own.w || now.h !== own.h) setWindow(page, now);
    else render(true);
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up);
}

// Ce qu'on vient de poser depuis la palette a le clavier : les flèches le déplacent, Suppr le retire.
const toSheet = () => ui.sheet.focus({ preventScroll: true });

function onDrop(e) {
  const page = shown;
  const spec = page && !handWritten(page) ? droppedOn(e) : null;
  if (!spec) return;
  toSheet();
  if (isPopup(spec.kind)) {
    addPopup(page, sheetPoint(e), windowAt(page, e));
    return;
  }
  if (spec.own) {
    poseOwn(ownHost(page), spec.own, sheetPoint(e), holderAt(e.clientX, e.clientY));
    return;
  }
  // Une variable lâchée sur un élément qui n'en a pas s'y lie ; sur un élément à soi, à l'une de ses valeurs ; ailleurs, elle
  // arrive avec le sien — un élément déjà lié ne change pas de variable sur un geste qui a pu le viser sans le vouloir : sa
  // fiche le fait.
  const box = aimed(e).closest?.('.face-item');
  const over = box ? els.get(box.dataset.key) : null;
  const block = spec.var && over ? dropOnOwn(ownHost(page), over.it.key, spec.var) : '';
  if (block) {
    choose(page, [block]);
    return;
  }
  if (spec.var && over && !over.it.decor && over.it.loose) {
    bindItem(page, over.it.key, spec.var);
    choose(page, [over.it.key]);
    return;
  }
  // Lâché sur un panneau, sur des onglets ou dans une fenêtre, il y entre.
  addItem(page, spec, sheetPoint(e), holderAt(e.clientX, e.clientY));
}

function onContext(e) {
  const page = shown;
  if (!page || handWritten(page)) return;
  e.preventDefault();
  // L'onglet d'un écran, celui d'une fenêtre : ce qui se fait d'eux.
  if (aimed(e).closest('.vd-strip')) {
    const { screen, popup } = aimed(e).closest('.vd-screen')?.dataset || {};
    if (screen) showMenu(e.clientX, e.clientY, screenMenu(page, screen, false));
    else if (popup !== undefined) showMenu(e.clientX, e.clientY, popupMenu(page, popup, false));
    return;
  }
  const at = sheetPoint(e);
  const box = aimed(e).closest('.face-item');
  // Le fond de la fenêtre du programme, ou l'intérieur d'une autre (room) : ce qui se pose là. Celle qu'on vise devient la
  // fenêtre courante.
  const room = box && isPopup(els.get(box.dataset.key)?.it.decor) ? innerAt(box, at) : null;
  if (!box || room) {
    const over = windowAt(page, e);
    if (room) choose(page, [room.key]);
    else if (over) page.front = '';
    const pose = (label, spec) => ({ label, action: () => addItem(page, spec, at, room) });
    const here = allKeys(page, room ? room.hold : ui.sheet);
    const own = isOwn(page);   // un élément qu'on compose n'a ni fenêtre, ni ordre de tabulation, et des valeurs pour variables
    showMenu(e.clientX, e.clientY, [
      pose('Ajouter un texte', { kind: 'label' }),
      pose('Ajouter un cadre', { kind: 'frame' }),
      pose('Ajouter un panneau', { kind: 'panel' }),
      pose('Ajouter des onglets', { kind: 'tabs' }),
      pose('Ajouter une barre de menus', { kind: 'menu' }),
      { label: 'Ajouter une image…', action: () => importImage(page, null, at, room) },
      pose('Ajouter un bloc de HTML', { kind: 'html' }),
      // À part, à une place libre de la planche — là où l'on a cliqué, hors de toute fenêtre — ; ou dans celle-ci.
      own ? null : { label: 'Ajouter une fenêtre', action: () => addPopup(page, over ? null : at) },
      over && !own ? { label: 'Ajouter une fenêtre dedans', action: () => addPopup(page, at, over) } : null,
      '-',
      { label: 'Coller', hint: 'Ctrl+V', disabled: !clip.length, action: () => pasteClip(page) },
      { label: 'Tout choisir', hint: 'Ctrl+A', disabled: !here.length, action: () => choose(page, here) },
      room || own || coded(page) ? null : { label: 'Poser les entrées et les sorties du VI principal', action: () => addAll(page) },
      own ? { label: 'Ajouter une valeur', action: () => newValue(page) } : coded(page) ? null : { label: 'Créer une variable…', action: () => newVariable(page) },
      ...(own ? [] : ['-', { label: 'Ordre de tabulation', items: tabMenu(page) }]),
      ...(room ? ['-', { label: 'Dupliquer la fenêtre', action: () => duplicatePopup(page, room.key) },
        { label: 'Supprimer la fenêtre', danger: true, action: () => removeItems(page, [room.key]) }] : []),
    ]);
    return;
  }
  const el = els.get(clickedIn(itemsOf(page), box.dataset.key, page.sel));
  if (!el) return;
  const it = el.it;
  if (!page.sel.has(it.key)) choose(page, [it.key]);
  const keys = [...page.sel];
  const forms = formsOf(page, it);
  // L'écran des éléments choisis, s'ils sont tous sur le même : '' pour « tous », rien s'ils diffèrent. Ce qui est posé
  // dans un conteneur est sur le sien, et ne se met pas ailleurs sans lui ; une fenêtre n'est sur aucun.
  const screens = screensOf(page.model);
  const inside = insideOf(page.model);
  const byId = namedItems(page.model);
  const free = chosenItems(page).filter((item) => !inside.has(item.id) && !isPopup(item.kind));
  const places = new Set(free.map((item) => (screens.some((x) => x.id === item.screen) ? item.screen : '')));
  const on = places.size === 1 ? [...places][0] : null;
  // Ce qui est choisi dans un panneau ou des onglets : de quoi l'en sortir ; et, dans des onglets, le mettre sur un autre.
  const held = outermost(page.model, keys).filter((k) => inside.has(k) && !isPopup(byId.get(inside.get(k)).kind));
  const holders = new Set(held.map((k) => inside.get(k)));
  const holder = holders.size === 1 ? byId.get([...holders][0]) : null;
  const tabs = holder?.kind === 'tabs' ? pagesOf(holder) : [];
  const own = isOwn(page) ? [] : ownEntries(ownHost(page), 'vc');
  showMenu(e.clientX, e.clientY, [
    ...(forms.length > 1 && keys.length === 1 ? [...forms.map(([id, name]) => ({
      label: name, checked: it.style === id, action: () => patchItem(page, it.key, toForm(page, it, id)),
    })), '-'] : []),
    { label: 'Dupliquer', hint: 'Ctrl+D', action: () => pasteItems(page, copied(page)) },
    { label: 'Copier', hint: 'Ctrl+C', action: () => copyChosen(page) },
    { label: 'Mettre devant', action: () => reorder(page, keys, true) },
    { label: 'Mettre derrière', action: () => reorder(page, keys, false) },
    { label: 'Aligner', items: arrangeItems(chosenCount(page), arranging(page), 'vc') },
    ...(keys.length !== 1 || isOwn(page) ? [] : coded(page) ? functionItems(page.project, it.item) : callbackItems(page.project, it.item)),
    !it.decor && !it.loose && keys.length === 1 && !isOwn(page) && !coded(page) ? { label: 'Délier de sa variable', action: () => unbind(page, it.key) } : null,
    isPopup(it.decor) && keys.length === 1 ? {
      key: 'vc-popup-parent', label: 'Dépend de',
      items: parentChoices(it.item, itemsOf(page)).map(([id, label]) => ({ label, checked: id === (parentsOf(itemsOf(page)).get(it.key) || ''), action: () => patchItem(page, it.key, { parent: id }) })),
    } : null,
    it.decor === 'tabs' && keys.length === 1 ? { key: 'vc-tab-add', label: 'Ajouter un onglet', action: () => addTab(page, it.key) } : null,
    it.decor === 'menu' && keys.length === 1 ? { key: 'vc-menu-add', label: 'Ajouter un menu', action: () => addMenu(menuHost(page), it.key) } : null,
    it.decor === 'menu' && keys.length === 1 && menusOf(it.item).length ? { key: 'vc-menu-article', label: 'Ajouter un article', action: () => addArticle(menuHost(page), it.key) } : null,
    held.length ? { key: 'vc-out', label: holder ? `Sortir de « ${holder.id} »` : 'Sortir de leur conteneur', action: () => moveOut(page, keys) } : null,
    tabs.length > 1 ? {
      label: 'Mettre sur l\'onglet',
      items: tabs.map((p) => ({
        label: p.title || p.id, checked: held.every((k) => pageIn(byId.get(k), holder) === p.id),
        action: () => {
          page.pages.set(holder.id, p.id);   // le canevas les suit sur leur onglet : ils restent choisis
          if (!patchItems(page, held.map((k) => [k, { page: p.id }]))) {
            render();
            emit('selection');
          }
        },
      })),
    } : null,
    screens.length && free.length ? {
      label: 'Mettre sur l\'écran',
      items: [{ label: 'Tous les écrans', checked: on === '', action: () => moveToScreen(page, keys, '') }, '-',
        ...screens.map((x) => ({ label: x.title || x.id, checked: on === x.id, action: () => moveToScreen(page, keys, x.id) }))],
    } : null,
    ...(own.length ? ['-', ...own] : []),
    '-',
    { label: keys.length > 1 ? `Supprimer ces ${keys.length} éléments` : 'Supprimer', hint: 'Suppr', danger: true, action: () => removeItems(page, keys) },
  ]);
}

// Ce que le menu « Édition » fait d'une vue dessinée, par les gestes du clavier (designerKey) et par les commandes de la
// barre de l'onglet : rien si l'onglet affiché n'est pas le sien, ou si sa page est écrite à la main. « some » : des éléments
// sont choisis, « several » : deux au moins ; « full » : il y a de quoi coller ; « any » : la vue a des éléments ;
// « desktop » : sa fenêtre est une fenêtre de bureau, qui n'a pas de page à reprendre à la main ; « alone » : c'est la page d'un élément
// à soi, qui n'a rien de ce qui est à une fenêtre ; « coded » : c'est celle d'un projet textuel.
export function designerEdit() {
  const page = drawing();
  if (!page || handWritten(page)) return null;
  return {
    some: page.sel.size > 0,
    full: clip.length > 0,
    any: els.size > 0,
    desktop: desktop(page),
    alone: isOwn(page),
    newValue: () => newValue(page),
    arrange: arrangeGroups(chosenCount(page), arranging(page), 'm-view'),
    own: ownEntries(ownHost(page), 'm-view'),
    front: () => reorder(page, [...page.sel], true),
    back: () => reorder(page, [...page.sel], false),
    tabOrder: tabMenu(page),
    screens: screenMenu(page),
    windows: popupMenu(page),
    // Un projet textuel n'a pas de variables à poser, et sa page est celle de l'outil.
    coded: coded(page),
    addAll: () => addAll(page),
    newVariable: () => newVariable(page),
    takeOver: () => takeOver(page),
    copy: () => copyChosen(page),
    cut: () => {
      copyChosen(page);
      if (page.sel.size) removeItems(page, [...page.sel]);
    },
    paste: () => pasteClip(page),
    duplicate: () => pasteItems(page, copied(page)),
    selectAll: () => {
      const all = allKeys(page);
      if (all.length) choose(page, all);
    },
    remove: () => {
      if (page.sel.size) removeItems(page, [...page.sel]);
    },
  };
}

// « Tout choisir » : ce qui est posé au même endroit que ce qui est choisi — dans le même conteneur, sur l'onglet qu'on
// y voit ; d'une fenêtre choisie, ce qu'elle contient — ; sans cela, ce qui est posé sur la fenêtre courante. Ce qu'un
// conteneur contient le suit sans être choisi avec lui. parent : où, quand on le sait.
function allKeys(page, parent = null) {
  const holdOf = (el) => (isPopup(el.it.decor) ? innerOf(el.box)?.hold : el.box.parentNode);
  const parents = new Set([...page.sel].map((k) => els.get(k)).filter(Boolean).map(holdOf));
  const front = els.get(frontOf(page));
  const at = parent || (parents.size === 1 ? [...parents][0] : front ? holdOf(front) : ui.sheet);
  return [...els].filter(([, el]) => el.box.parentNode === at && !isPopup(el.it.decor)).map(([key]) => key);
}

// Les raccourcis de l'onglet : annuler et rétablir partout ; le reste, quand le clavier n'est pas dans un panneau.
export function designerKey(e) {
  const page = drawing();   // un texte de la vue a le clavier de sa zone de saisie, et son annulation
  if (!page) return false;
  const mod = e.ctrlKey || e.metaKey;
  const key = e.key.toLowerCase();
  if (mod && key === 'z' && !e.shiftKey) {
    undoView(page);
    return true;
  }
  if (mod && (key === 'y' || (key === 'z' && e.shiftKey))) {
    undoView(page, true);
    return true;
  }
  if (e.target.closest?.('#dock, #right, #left') || handWritten(page)) return false;
  const edit = designerEdit();
  if (e.key === 'Delete' || e.key === 'Backspace') {
    edit.remove();
    return true;
  }
  if (e.key === 'Escape') {
    if (page.tabbing) toggleTabbing(page, false);
    else choose(page, [...blocksAround(itemsOf(page), page.sel)]);   // d'une pièce, à l'élément à soi où elle est
    return true;
  }
  if (mod && key === 'a') {
    edit.selectAll();
    return true;
  }
  if (mod && key === 'd') {
    edit.duplicate();
    return true;
  }
  if (mod && (key === 'c' || key === 'x')) {
    if (String(window.getSelection())) return false;   // un texte choisi dans la page se copie comme ailleurs
    if (key === 'x') edit.cut();
    else edit.copy();
    return true;
  }
  if (mod && key === 'v') {
    edit.paste();
    return true;
  }
  if (e.key.startsWith('Arrow') && page.sel.size) {
    // Une flèche : un pas de la grille ; avec Maj, un pixel.
    const step = e.shiftKey ? 1 : GRID;
    const dx = e.key === 'ArrowLeft' ? -step : e.key === 'ArrowRight' ? step : 0;
    const dy = e.key === 'ArrowUp' ? -step : e.key === 'ArrowDown' ? step : 0;
    // Ce qu'un conteneur choisi contient le suit : il ne fait pas le pas une seconde fois.
    const stepped = new Set(outermost(page.model, [...page.sel]));
    changeView(page, (m) => {
      for (const item of m.items || []) {
        if (!stepped.has(item.id)) continue;
        Object.assign(item, withinEdges(els.get(item.id), (Number(item.x) || 0) + dx, (Number(item.y) || 0) + dy));
      }
    });
    return true;
  }
  return false;
}

// ------------------------------------------------------------------------------------------------------------------
// La fiche : la vue et sa fenêtre, ou l'élément choisi
// ------------------------------------------------------------------------------------------------------------------

export function renderViewInspector(rootEl, page, titleLine) {
  if (!page.loaded) {
    put(rootEl, h('div', { class: 'insp-empty' }, page.error || 'Lecture de la vue…'));
    return;
  }
  const vars = variablesOf(page);
  const list = handWritten(page) ? [] : readied(page, itemsOf(page), vars);
  const code = coded(page);
  // Ce qui est choisi est sur le canevas : sur l'écran qu'on dessine, ou sur tous.
  const seen = new Set(shownItems(page).map((it) => it.id));
  const chosen = list.filter((it) => page.sel.has(it.key) && seen.has(it.key));
  if (chosen.length === 1) {
    itemSheet(rootEl, page, chosen[0], vars, titleLine);
    return;
  }
  const bound = list.filter((it) => !it.decor && !it.loose).length;
  const loose = list.filter((it) => !it.decor && it.loose && !it.alone).length;
  if (isOwn(page)) {
    put(rootEl, titleLine(page.name, 'mes-elements', 'vos éléments'), h('p', { class: 'insp-kind' }, 'Votre élément'));
    if (!chosen.length) {
      put(rootEl, ownPageFields(page, { change: (fn) => changeView(page, fn), again: () => emit('selection'), size: list.length ? settled(page.model, boxesShown()) : null, trial: trying(page) }));
      return;
    }
  } else {
    put(rootEl,
      titleLine('IHM', 'vueweb', 'l\'IHM du projet et son éditeur'),
      h('p', { class: 'insp-kind' }, `Projet « ${page.project} »`));
  }
  if (chosen.length > 1) {
    put(rootEl,
      remark('vw-count', `${chosen.length} éléments choisis`, 'Les flèches les déplacent (avec Maj, d\'un pixel), Suppr les retire.'),
      screenField(page, chosen.map((it) => it.item), 'vw-screen-of'),
      ...arrangeButtons(arrangeGroups(chosenCount(page), arranging(page), 'vw')),
      isOwn(page) ? null : ownButtons(ownHost(page), 'vw'),
      // Leur état et leur apparence, réglés ensemble : ce que toutes leurs formes ont en commun (elementfields.js).
      [drawnFields, lookFields].flatMap((of) => of(chosen, { write: (patches) => patchItems(page, patches), prefix: 'vw', again: () => emit('selection') })),
      h('div', { class: 'insp-actions insp-end' }, h('button', { type: 'button', class: 'danger', 'data-key': 'vw-remove', onclick: () => removeItems(page, [...page.sel]) }, 'Supprimer')));
    return;
  }
  const hand = handWritten(page);
  const kit = hand && keepsElements(page);
  const win = windowOf(page);
  const side = (k, label, hint) => field(label, textInput('vw-' + k, String(win[k]), (v) => {
    const n = Number(String(v).replace(',', '.'));
    if (v.trim() !== '' && Number.isFinite(n)) setWindow(page, { [k]: clamp(Math.round(n), 80, 10000) });
    else emit('selection');   // pas un nombre : le champ reprend la taille de la fenêtre
  }), hint);
  // La commande d'arrêt : une commande booléenne que la vue lie.
  const stops = vars.filter((v) => v.type === 'bool' && v.role === 'control'
    && (!roleChosen(v) || itemsOf(page).some((it) => !isDecor(it.kind) && variableOf([v], it.var)) || (page.model.vars || []).some((x) => variableOf([v], x.var))));
  const stop = variableOf(stops, page.model.window?.stop);
  const stopChoices = [['', 'Tout s\'arrête'], ...stops.map((v) => [v.id, `« ${v.name} » à vrai`])];
  if (page.model.window?.stop && !stop) stopChoices.push([page.model.window.stop, `« ${page.model.window.stop} » (pas une commande booléenne de la vue)`]);
  const pageName = page.model.page || 'index.html';
  const desk = desktop(page);
  // Un réglage de la fenêtre de bureau : il se dit seulement quand il s'écarte de l'ordinaire, et le modèle ne le garde qu'alors.
  const deskField = (label, key, on, choices, hint) => field(label, select('vw-' + key, win[key] === on ? 'x' : '', [['', choices[0]], ['x', choices[1]]],
    (v) => setWindow(page, { [key]: v ? on : '' })), hint);
  const count = list.filter((it) => !isWrapper(it.item)).length;   // le panneau qui réunit les pièces d'un élément à soi ne se voit pas
  put(rootEl,
    hand ? null : remark('vw-count', `${count} élément${count > 1 ? 's' : ''}` + (code ? '' : (count ? `, ${bound} lié${bound > 1 ? 's' : ''}` : '') + (loose ? `, ${loose} à lier` : '')),
      !code && loose ? 'Un élément sans variable est dessiné, et ne fait rien : liez-le dans sa fiche, ou lâchez une variable de la palette dessus.' : ''),
    code ? null : field('Page', select('vw-mode', hand ? 'hand' : '', [['', 'Dessinée ici'], ['hand', `Écrite à la main (${pageName})`]], (v) => setMode(page, v === 'hand')),
      'Dessinée ici : le programme dessine les éléments posés sur le canevas. Écrite à la main : il ouvre un fichier HTML du dossier de la vue, qui lit et règle les variables par filaire.js.'),
    h('div', { class: 'insp-sub' }, 'Fenêtre du programme'),
    field('Fenêtre', select('vw-kind', desk ? 'desktop' : '', [['', 'Du navigateur'], ['desktop', 'De bureau']], (v) => setWindow(page, { kind: v })),
      'Du navigateur : le programme ouvre sa vue dans une fenêtre d\'Edge ou de Chrome, sans barre d\'adresse. De bureau : il dessine sa fenêtre lui-même, sans navigateur ni serveur local '
      + '— une application de bureau, compilée avec MinGW-w64 (SDL3 et Dear ImGui, que Filaire fournit).'),
    desk ? desktopNote(page, list) : null,
    field('Titre', textInput('vw-title', win.title ?? '', (v) => setWindow(page, { title: v.trim() })), 'Écrit dans la barre de titre de la fenêtre ; vide : le nom du projet.'),
    h('div', { class: 'insp-sides' }, side('w', 'Largeur', 'La largeur de la fenêtre, en pixels : celle du canevas.'), side('h', 'Hauteur', 'Sa hauteur.')),
    field('Au démarrage', select('vw-start', win.start ?? '', [['', 'À cette taille'], ['maximized', 'Agrandie'], ['fullscreen', 'Plein écran']],
      (v) => setWindow(page, { start: v })), 'En plein écran, la fenêtre n\'a ni barre de titre ni croix : Alt+F4 la ferme ; prévoyez un bouton « Arrêter ».'),
    hand && !kit ? null : field('Contenu', select('vw-fit', win.fit === 'scale' ? 'scale' : '', [['', 'À sa taille'], ['scale', 'À l\'échelle']],
      (v) => setWindow(page, { fit: v })), (kit ? 'Pour la zone que la page a gardée (#filaire-zone). ' : '')
      + 'Le contenu de la fenêtre. À sa taille : les éléments gardent leurs pixels, centrés dans une fenêtre plus grande. À l\'échelle : ils grandissent et rétrécissent avec elle, '
      + 'leurs proportions gardées.'),
    field('Thème', select('vw-theme', win.theme === 'dark' || win.theme === 'system' ? win.theme : '', [['', 'Clair'], ['dark', 'Sombre'], ['system', 'Comme le système']],
      (v) => setWindow(page, { theme: v })), hand
      ? 'Sombre : la balise <html> de la page porte data-theme="dark", que sa feuille de style lit, et les boîtes de dialogue du programme sont sombres. Comme le système : quand la machine où il tourne l\'est.'
      : 'L\'aspect de la fenêtre du programme, que le canevas montre. Comme le système : sombre quand la machine où il tourne l\'est.'
        + (desk ? '' : ' Ses couleurs s\'ajustent dans « Style », par les variables « --… » : sous « :root » pour le thème clair, sous « :root[data-theme="dark"] » pour le sombre.')),
    field('À la fin', select('vw-end', win.end === 'close' ? 'close' : '', [['', 'Reste ouverte'], ['close', 'Se ferme']],
      (v) => setWindow(page, { end: v })), code ? 'Quand le programme se termine : la fenêtre reste sur les résultats jusqu\'à ce qu\'on la ferme, et le programme l\'attend ; ou elle se ferme avec lui.'
      : 'Quand le diagramme est fini : la fenêtre reste sur les résultats jusqu\'à ce qu\'on la ferme, ou se ferme d\'elle-même. Sur une erreur, elle reste toujours.'),
    code ? null : field('À la fermeture', select('vw-stop', stop ? stop.id : page.model.window?.stop || '', stopChoices, (v) => setWindow(page, { stop: v })),
      'Fermer la fenêtre arrête le programme sur-le-champ. Ou bien une commande booléenne passe à vrai, comme un bouton « Arrêter » : le diagramme finit alors de lui-même (dix secondes au plus).'),
    desk && !hand ? [
      deskField('Croix', 'closable', false, ['Ferme la fenêtre', 'Inactive en marche'],
        code ? 'Inactive : fermer la fenêtre ne fait rien tant que le programme tourne. Prévoyez un bouton dont la fonction appelle ui_quit.'
          : 'Inactive : fermer la fenêtre ne fait rien tant que le diagramme tourne — prévoyez un bouton « Arrêter ». Une fois le diagramme fini, la croix ferme la fenêtre.'),
      deskField('Taille', 'resizable', false, ['Réglable', 'Fixe'],
        'Réglable : en tirant le bord de la fenêtre. Fixe : ni son bord ni sa case d\'agrandissement ne changent sa taille. « Au démarrage » vaut toujours : elle peut s\'ouvrir agrandie ou en plein écran.'),
      deskField('Position', 'movable', false, ['Libre', 'Fixe'],
        'Libre : la fenêtre se déplace par sa barre de titre. Fixe : elle reste où elle s\'ouvre, au milieu de l\'écran. Sous Windows seulement.'),
      deskField('Premier plan', 'top', true, ['Comme les autres', 'Toujours devant'],
        'Toujours devant : la fenêtre reste visible quand on en clique une autre.'),
    ] : null,
    code ? headerFields(page.project, 'vw') : null,
    code ? functionFields({ project: page.project, item: page.model.window || {}, kind: 'window', prefix: 'vw', set: (patch) => setWindow(page, patch), again: () => emit('selection') }) : null,
    screenFields(page, vars),
    popupCount(page),
    h('div', { class: 'insp-sub' }, 'Dossier de la vue', hand || desk ? null : ask(
      'perso.css et perso.js, rangés dans ce dossier, sont chargés par la page une fois la vue dessinée : chaque élément y porte son nom (« #bouton1 »), et « filaire » y lit et règle '
      + `${code ? 'leur valeur' : 'les variables'}. `
      + 'Ils s\'écrivent dans les sous-onglets « Style » et « Script ».', { label: 'Dossier de la vue' })),
    h('p', { class: 'insp-hint', 'data-key': 'vw-files' }, filesText(page)),
    page.files.some((f) => f.path === ICON) ? remark('vw-icon', `Icône de la fenêtre : ${ICON}`)
      : remark('vw-icon', 'Icône de la fenêtre : aucune', `Rangez dans ce dossier un fichier nommé ${ICON}.`),
    kit ? remark('vw-kit', 'La page garde les éléments de Filaire',
      `Elle charge ${KIT_MODULE}, qui dessine chaque boîte portant data-filaire. perso.css et perso.js, rangés dans ce dossier, sont chargés une fois ces éléments dessinés.`) : null,
    h('div', { class: 'insp-actions' },
      h('button', { type: 'button', 'data-key': 'vw-folder', onclick: () => reveal('view', page.project).catch(reportError) }, 'Ouvrir le dossier'),
      hand ? null : h('button', { type: 'button', 'data-key': 'vw-image', onclick: () => importImage(page) }, 'Importer une image…'),
      hand || desk || code ? null : h('button', {
        type: 'button', 'data-key': 'vw-take', onclick: () => takeOver(page),
        title: `Écrit ${TAKEN_PAGE} d'après ce dessin, une fois pour toutes : la page est ensuite à vous, à écrire dans le sous-onglet « Page ». Le dessin est gardé.`,
      }, 'Reprendre la page à la main…')));
}

// Les formes que la fenêtre de bureau ne dessine pas encore, l'envers de la liste du cœur (kDesktopKinds, src/view.cpp) :
// un champ de texte tient leur place. Aucune aujourd'hui ; une forme nouvelle s'y dit par son nom ({ table: 'tableur' })
// jusqu'à ce que cette fenêtre l'apprenne.
const DESKTOP_LATER = {};
const APART = { apart: true };   // un cadre web s'y dessine avec son bouton (webframe.js)

// Ce qu'une fenêtre de bureau ne montre pas de cette vue : ce qui ne vit que dans un navigateur, et ces formes. La
// vérification du projet le dit aussi (checkDesktop, src/view.cpp).
function desktopNote(page, list) {
  if (handWritten(page)) {
    return remark('vw-desktop', `Elle ne montre pas ${page.model.page}`,
      'Une fenêtre de bureau dessine les éléments de la vue : la page écrite à la main ne s\'y montre pas, et le projet ne se compile pas ainsi. Choisissez la fenêtre du navigateur, ou « Dessinée ici ».', { warn: true });
  }
  const has = (name) => page.files.some((f) => f.path === name);
  const blocks = list.filter((it) => it.decor === 'html').length;
  const images = list.filter((it) => it.decor === 'image' && typeof it.props.src === 'string' && it.props.src && has(it.props.src) && !DESKTOP_IMAGES.test(it.props.src)).map((it) => it.props.src);
  const lost = [
    has(OWN_STYLE) ? OWN_STYLE : null,
    has(OWN_SCRIPT) ? OWN_SCRIPT : null,
    blocks ? (blocks > 1 ? `${blocks} blocs HTML` : 'un bloc HTML') : null,
    ...new Set(images),
  ].filter(Boolean);
  const later = Object.entries(DESKTOP_LATER).map(([kind, name]) => [list.filter((it) => it.style === kind).length, name]).filter(([n]) => n)
    .map(([n, name]) => (n > 1 ? `${n} ${name}s` : `un ${name}`));
  const webs = list.filter((it) => it.style === 'web').length;
  return remark('vw-desktop', [lost.length ? `Sans ${lost.join(', ')}` : '', later.length ? `Un champ de texte pour ${later.join(', ')}` : '',
    webs ? `Un bouton pour ${webs > 1 ? `${webs} cadres web` : 'un cadre web'}` : ''].filter(Boolean).join('. ') || 'Elle montre toute la vue',
  'Elle dessine les éléments de la vue aux mêmes mesures et aux mêmes couleurs. Ce qui ne vit que dans un navigateur n\'y est pas : la feuille de style et le script de la vue, '
    + 'les blocs HTML, les images qui ne sont ni PNG, ni BMP, ni JPEG.'
    + (later.length ? ' Un champ de texte y remplace ce qu\'elle ne dessine pas encore.' : '')
    + (webs ? ' Un cadre web y nomme sa page, et un bouton l\'ouvre dans le navigateur du poste.' : ''), { warn: lost.length + later.length + webs > 0 });
}

// L'écran d'un élément, ou de plusieurs, dans leur fiche : rien, tant que la vue n'a pas d'écrans. Ce qui est posé dans un
// conteneur est sur le sien : c'est dans la fiche du conteneur qu'il se choisit.
function screenField(page, chosen, key) {
  const screens = screensOf(page.model);
  const inside = insideOf(page.model);
  const items = chosen.filter((item) => !inside.has(item.id) && !isPopup(item.kind));
  if (!screens.length || !items.length) return null;
  const places = new Set(items.map((item) => (screens.some((x) => x.id === item.screen) ? item.screen : '')));
  const mixed = places.size > 1;
  return field('Écran', select(key, mixed ? '?' : [...places][0] ?? '', [...(mixed ? [['?', '(plusieurs)']] : []), ['', 'Tous les écrans'], ...screens.map((x) => [x.id, x.title || x.id])],
    (v) => v !== '?' && moveToScreen(page, items.map((item) => item.id), v)),
  'L\'écran où il se voit. Sur tous les écrans, il reste en place quand la fenêtre en change : un titre, une barre d\'écrans, un bouton « Arrêter ».');
}

// Les écrans, dans la fiche de la vue : celui qu'on dessine — son titre, son nom, sa place dans la liste —, de quoi en
// ajouter et en retirer ; et la variable qui dit l'écran montré, par laquelle le diagramme le sait ou le choisit.
function screenFields(page, vars) {
  if (!screensAllowed(page)) return null;
  const screens = screensOf(page.model);
  // Une page écrite à la main nomme elle-même ses écrans : la vue n'en tient que la liste.
  const hand = handWritten(page);
  const head = h('div', { class: 'insp-sub', 'data-key': 'vw-screens' }, 'Écrans');
  if (!screens.length) {
    return [head,
      remark('vw-one-screen', 'Un seul écran', 'Avec plusieurs, la fenêtre en montre un à la fois : '
        + (hand ? 'dans la page, une balise dit son écran (data-screen) et ce qui y mène dit où (data-goto) ; une variable du diagramme peut aussi dire l\'écran montré.'
          : `on passe de l'un à l'autre par une barre d'écrans ou des boutons posés sur la vue, ou par ${coded(page) ? 'le programme (ui_show_screen)' : 'une variable du diagramme'}.`)),
      listTools(barGroup('Ajouter', barButton('vw-screen-add', 'Ajouter un écran', { icon: 'add', text: true, onclick: () => addScreen(page) })))];
  }
  const current = screenOf(page);
  const k = screens.findIndex((x) => x.id === current);
  // Ce qui est posé dans un conteneur compte avec lui ; les autres fenêtres ne sont sur aucun écran.
  const inside = insideOf(page.model);
  const own = withContents(page.model, itemsOf(page).filter((it) => it.screen === current).map((it) => it.id)).size;
  const everywhere = withContents(page.model, itemsOf(page).filter((it) => !inside.has(it.id) && !isPopup(it.kind) && !screens.some((x) => x.id === it.screen)).map((it) => it.id)).size;
  // La variable qui dit l'écran montré : un nombre ou un texte, parmi celles que la vue peut lier.
  const fit = vars.filter(saysScreen);
  const said = typeof page.model.window?.screen === 'string' ? page.model.window.screen : '';
  const bound = variableOf(fit, said);
  const choices = [['', '(aucune)'], ...fit.map((v) => [v.id, saidOfVariable(page, v)])];
  if (said && !bound) choices.push([said, `« ${said} » (${variableOf(vars, said) ? 'ni un nombre ni un texte' : 'absente du VI principal' + (hasGlobals(page) ? ' et des variables globales' : '')})`]);
  const told = !bound ? 'Une variable du VI principal ou une variable globale : un nombre — le rang de l\'écran, à partir de 0 — ou un texte — son nom. '
    + 'Une commande : la fenêtre la règle à chaque changement d\'écran, et le diagramme change d\'écran en l\'écrivant. Un indicateur : seul le diagramme choisit l\'écran.'
    : (bound.type === 'string' ? `Elle vaut le nom de l'écran montré : « ${current} » pour celui-ci. ` : `Elle vaut le rang de l'écran montré, à partir de 0 : ${k} pour celui-ci. `)
      + (bound.role === 'control' ? 'Une commande : la fenêtre la règle à chaque changement d\'écran, et le diagramme change d\'écran en l\'écrivant.'
        : 'Un indicateur : seul le diagramme choisit l\'écran. Tant qu\'il tourne, la barre et les boutons d\'écran ne se cliquent pas.')
      + ' Une valeur qui ne désigne aucun écran laisse la fenêtre où elle est.';
  return [head,
    hand ? remark('vw-screen-count', `${screens.length} écran${screens.length > 1 ? 's' : ''}, que la page nomme`,
      'Une balise qui porte data-screen n\'est montrée que sur le sien, et ce qui porte data-goto y mène d\'un clic. Cette liste dit leurs noms, leurs titres et leur ordre ; '
      + 'la page, elle, ne change que dans le sous-onglet « Page ».')
      : remark('vw-screen-count', `${screens.length} écran${screens.length > 1 ? 's' : ''} ; ici, ${own} élément${own > 1 ? 's' : ''}` + (everywhere ? ` et ${everywhere} commun${everywhere > 1 ? 's' : ''}` : ''),
        everywhere ? 'Un élément commun est sur tous les écrans : il reste en place quand la fenêtre en change.' : ''),
    field('Écran', select('vw-screen', current, screens.map((x, n) => [x.id, `${n + 1}. ${x.title || x.id}`]), (v) => showScreen(page, v)),
      (hand ? 'Celui dont on règle ici le titre, le nom et la place dans la liste. ' : 'Celui que le canevas montre, comme ses onglets au-dessus de la fenêtre. ')
      + 'Le premier de la liste est celui que la fenêtre du programme montre au départ.'),
    field('Titre', textInput('vw-screen-title', screens[k].title ?? '', (v) => editScreen(page, current, { title: v })),
      hand ? 'Ce que « filaire.screens » en dit au script de la page ; vide : son nom. Les onglets écrits dans la page gardent leur texte.' : 'Écrit sur son onglet, dans une barre d\'écrans ; vide : son nom.'),
    field('Nom', textInput('vw-screen-id', current, (v) => editScreen(page, current, { id: v })),
      hand ? `La page le nomme : data-screen="${current}" sur ses balises, data-goto="${current}" sur ce qui y mène. Le changer ici ne change pas la page : changez-le aussi dans le sous-onglet « Page ».`
        : (coded(page) ? 'Sa constante, dans le code, en vient. ' : '') + `Un bouton d'écran y mène par ce nom ; la feuille de style le nomme, « :root[data-shown-screen="${current}"] », et le script aussi, « filaire.showScreen('${current}') ».`),
    coded(page) ? partLine(page.project, '', current, 'vw-screen-constant') : null,
    listTools(
      barGroup('Ajouter',
        barButton('vw-screen-add', 'Ajouter un écran', { icon: 'add', onclick: () => addScreen(page) }),
        hand ? null : barButton('vw-screen-dup', 'Dupliquer cet écran', { icon: 'copy', title: 'avec ses éléments', onclick: () => duplicateScreen(page, current) })),
      barGroup('Déplacer',
        barButton('vw-screen-first', 'Vers le début', { icon: 'up', off: k === 0, title: 'cet écran, d\'un rang', onclick: () => moveScreen(page, current, -1) }),
        barButton('vw-screen-last', 'Vers la fin', { icon: 'down', off: k === screens.length - 1, title: 'cet écran, d\'un rang', onclick: () => moveScreen(page, current, 1) })),
      barGroup('Retirer', barButton('vw-screen-del', 'Supprimer', {
        icon: 'trash', danger: true, onclick: () => removeScreen(page, current),
        title: hand ? 'cet écran de la liste, et ses éléments du dessin gardé. Ce que la page range sur lui (data-screen) ne serait plus montré : retirez-le aussi de la page.'
          : 'cet écran, et ses éléments avec lui',
      }))),
    coded(page) ? null : field('Variable', select('vw-screen-var', bound ? bound.id : said, choices, (v) => setWindow(page, { screen: v })), told),
    !coded(page) && bound && roleChosen(bound) ? roleField('vw-screen-role', page, bound) : null,
  ];
}

// Les fenêtres du programme en plus de la sienne, dans la fiche de la vue : combien, et de quoi en ajouter. Chacune a sa
// fiche : un clic sur elle, ou sur son onglet au-dessus du canevas.
function popupCount(page) {
  if (handWritten(page)) return null;
  const count = popupsOf(itemsOf(page)).length;
  return [
    h('div', { class: 'insp-sub', 'data-key': 'vw-popups' }, 'Autres fenêtres'),
    remark('vw-popup-count', count ? `${count} fenêtre${count > 1 ? 's' : ''} en plus de celle-ci` : 'Aucune',
      `Le programme en ouvre et en ferme d'autres pendant qu'il tourne : par un bouton, un article de menu, ou ${coded(page) ? 'le code (ui_show, ui_hide)' : 'le diagramme'}. `
      + 'Chacune a ses éléments ; elle dépend d\'une autre, où elle s\'affiche, ou c\'est une vraie fenêtre à part. Leurs onglets sont au-dessus du canevas.', { topic: 'fenetres' }),
    listTools(barGroup('Ajouter', barButton('vw-popup-add', 'Ajouter une fenêtre', { icon: 'add', text: true, onclick: () => addPopup(page) }))),
  ];
}

function filesText(page) {
  const files = page.files.map((f) => f.path);
  if (!files.length) return `${page.dir} ne contient que le modèle de la vue, vue.ihm.json.`;
  return `${page.dir} : vue.ihm.json, ${files.slice(0, 12).join(', ')}${files.length > 12 ? `, et ${files.length - 12} de plus` : ''}.`;
}

// De la vue dessinée à la page écrite à la main, et retour. Le modèle garde ses éléments ; le fichier de la page, créé
// s'il manque, reste dans le dossier.
async function setMode(page, hand) {
  try {
    if (hand) {
      const res = await api.viewPage(page.project);
      await reloadView(page, true);
      changeView(page, (m) => {
        m.page = 'index.html';
      });
      if (res.created) toast(`La page de départ est créée : ${page.dir}/index.html. Elle s'écrit à la main, et montre toutes les variables liées.`, 'info', 8000);
    } else {
      changeView(page, (m) => {
        delete m.page;
        if (!Array.isArray(m.items)) m.items = [];
      });
    }
  } catch (err) {
    reportError(err);
  }
}

// ------------------------------------------------------------------------------------------------------------------
// Reprendre la page à la main
// ------------------------------------------------------------------------------------------------------------------

// La page que « Reprendre la page à la main » écrit : le programme la sert à « / ».
const TAKEN_PAGE = 'index.html';

// Le HTML d'un bloc, tel que la page l'écrira : ce que le navigateur en comprend — la page du programme le posait
// d'un coup dans sa boîte, balises refermées —, sans ses scripts : posés ainsi ils ne s'exécutaient pas, écrits dans la
// page ils le feraient. Lu dans un document à part : rien ne s'y charge, rien ne s'y exécute.
function blockText(text) {
  const box = document.implementation.createHTMLDocument('').createElement('div');
  box.innerHTML = text;
  const scripts = box.querySelectorAll('script');
  for (const node of scripts) node.remove();
  return { html: box.innerHTML, scripts: scripts.length };
}

// Ce que la page reprise montre : les éléments du dessin, chacun à sa place et à sa taille, dans l'ordre où ils se dessinent ;
// et les variables locales et globales qu'ils montrent, avec leur rôle — une page écrite à la main ne lie celles-là que
// si la vue les nomme (« vars »).
function takenOver(page) {
  const vars = variablesOf(page);
  const fields = fieldsOf(page);
  const win = windowOf(page);
  // Une variable se nomme par son nom, plus lisible que son identifiant, tant que ce nom ne désigne qu'elle.
  const said = (v) => (variableOf(vars, v.name) === v ? v.name : v.id);
  const all = [];
  const linked = [];
  let scripts = 0;
  const screens = screensOf(page.model);
  const inside = insideOf(page.model);
  const byId = namedItems(page.model);
  for (const it of paintOrder(viewItems(itemsOf(page), vars, fields))) {
    const e = { id: it.key, item: it.item, x: Number(it.item.x) || 0, y: Number(it.item.y) || 0, ...boxSize(it), over: it.over };
    const holder = byId.get(inside.get(it.key));
    if (holder) {
      // Dans un conteneur : il le suit — ni écran à lui, ni « hors de la fenêtre ». Dans des onglets, il dit le sien.
      if (holder.kind === 'tabs' && pagesOf(holder).length) e.page = pageIn(it.item, holder);
    } else {
      // Son écran, si la vue l'a : la page ne le montre que sur lui.
      if (screens.some((x) => x.id === it.item.screen)) e.screen = it.item.screen;
      // Tout entier hors de la fenêtre, à ce qu'on sait de sa taille : la page du programme ne le montrait pas. Une autre
      // fenêtre, elle, n'y est jamais : elle s'ouvre où elle le dit.
      const seen = seenAt(it, { x: e.x, y: e.y, w: e.w, h: e.h });
      e.outside = !isPopup(it.decor) && (seen.x >= win.w || seen.y >= win.h || (e.w > 0 && seen.x + seen.w <= 0) || (e.h > 0 && seen.y + seen.h <= 0));
    }
    if (holds(it.decor) || it.decor === 'menu') {
      // Un panneau, des onglets, une fenêtre : la page dit ce qu'ils sont, et le module les dessine autour de ce qu'ils
      // contiennent.
      // Une barre de menus de même : le module la dessine et la fait vivre. La variable qui dit l'onglet montré, celle
      // qui reçoit l'article choisi s'y nomment comme celle d'un élément ; un nom que rien ne porte reste écrit.
      const told = decorBinds(it.decor) && typeof it.item.var === 'string' ? it.item.var : '';
      const v = told ? variableOf(vars.filter(it.decor === 'menu' ? saysArticle : saysScreen), told) : null;
      e.decor = it.decor;
      e.said = saidOf(it.item, { variable: v ? said(v) : told });
      if (holds(it.decor)) e.inside = [];
      if (v && !linked.includes(v)) linked.push(v);
    } else if (isDrawn(it.decor, it.item, it.over)) {
      // Un trait, une forme, un cadre qui se dessine : la page dit ce qu'ils sont, et le module les dessine à la taille de leur boîte.
      e.decor = it.decor;
      e.said = saidOf(it.item);
    } else if (it.decor) {
      e.decor = it.decor;
      if (it.decor === 'html') {
        const block = blockText(typeof it.item.html === 'string' ? it.item.html : '');
        e.html = block.html;
        scripts += block.scripts;
      }
    } else if (it.loose) {
      e.loose = true;
      e.said = saidOf(it.item, { role: it.control ? 'control' : 'indicator' });
    } else {
      const more = moreOf(it, vars, fields);
      e.said = saidOf(it.item, { variable: said(it.v), more: more.map(said) });
      for (const v of [it.v, ...more]) if (!linked.includes(v)) linked.push(v);
    }
    all.push(e);
  }
  // Chacun dans ce qui le contient, dans l'ordre du dessin ; « entries » les garde tous, pour les compter.
  const made = new Map(all.map((e) => [e.id, e]));
  const tops = [];
  for (const e of all) (made.get(inside.get(e.id))?.inside || tops).push(e);
  return { html: pageOf(tops, screens), entries: all, scripts, linked: linked.filter((v) => v.scope === 'local' || isGlobal(v)) };
}

// Écrit la page de la vue d'après son dessin, une fois pour toutes, et la rend à l'utilisateur : la vue devient une vue
// écrite à la main, dont la page garde les éléments de l'outil. Le dessin reste dans le modèle ; « Dessinée ici » y revient.
async function takeOver(page) {
  if (handWritten(page) || desktop(page)) return;
  try {
    const disk = await api.viewText(page.project, TAKEN_PAGE);
    const taken = takenOver(page);
    const hidden = taken.entries.filter((e) => e.outside).length;
    const edited = page.texts.get(TAKEN_PAGE);
    const notes = [
      `Filaire écrit ${page.dir}/${TAKEN_PAGE} d'après ce dessin : ${taken.entries.length} élément${taken.entries.length > 1 ? 's' : ''}, chacun à sa place. `
        + 'La page est ensuite à vous, dans le sous-onglet « Page » : Filaire ne la récrit plus, et ce que vous changerez au dessin ne s\'y verra pas.',
      'Le dessin est gardé : « Dessinée ici », dans la fiche de la vue, y revient.',
    ];
    const called = itemsOf(page).filter((it) => it.on).length;
    if (called) notes.push(`${called} élément${called > 1 ? 's ont' : ' a'} un VI de rappel : une page écrite à la main n'en appelle aucun.`);
    const ruled = itemsOf(page).filter((it) => followed(it).length).length;
    if (ruled) notes.push(`${ruled} élément${ruled > 1 ? 's ont' : ' a'} un réglage qui suit une valeur : dans une page écrite à la main, il garde celui de sa fiche.`);
    if (disk.present) notes.push(`${TAKEN_PAGE} existe déjà dans le dossier de la vue : il est remplacé` + (edited?.loaded && edited.text !== edited.saved ? ', avec ce que vous y avez écrit sans l\'enregistrer.' : '.'));
    if (taken.scripts) notes.push(`${taken.scripts > 1 ? 'Les scripts des blocs de HTML ne sont pas repris : ils' : 'Le script d\'un bloc de HTML n\'est pas repris : il'} ne s'exécutai${taken.scripts > 1 ? 'en' : ''}t pas dans la fenêtre.`);
    if (hidden) notes.push(`${hidden} élément${hidden > 1 ? 's sont' : ' est'} hors de la fenêtre : ${hidden > 1 ? 'ils restent' : 'il reste'} dans la page, caché${hidden > 1 ? 's' : ''} (« hidden »).`);
    const yes = await askConfirm({
      title: 'Reprendre la page à la main ?',
      message: notes.flatMap((text, k) => (k ? [h('br'), h('br'), text] : [text])),
      okLabel: disk.present ? 'Remplacer la page' : 'Écrire la page',
      danger: !!disk.present,
    });
    if (!yes || handWritten(page)) return;
    const res = await api.saveViewText(page.project, TAKEN_PAGE, taken.html, disk.digest);
    viewTextWritten(page, TAKEN_PAGE, taken.html, res.digest);
    await reloadView(page, true);   // le dossier de la vue a un fichier de plus
    changeView(page, (m) => {
      m.page = TAKEN_PAGE;
      const lines = Array.isArray(m.vars) ? m.vars : [];
      for (const v of taken.linked) {
        if (lines.some((x) => x && (x.var === v.id || x.var === v.name))) continue;
        lines.push(v.role === 'control' ? { var: v.id, role: 'control' } : { var: v.id });
      }
      if (lines.length) m.vars = lines;
    });
    showPane(page, TAKEN_PAGE);
    toast(`La page est écrite : ${page.dir}/${TAKEN_PAGE}. Elle est à vous ; « Aperçu » la joue sans compiler.`, 'info', 8000);
  } catch (err) {
    reportError(err);
  }
}

// Les réglages d'un graphe : ses axes, son tracé, ses courbes.
function graphSheet(rootEl, page, it, vars, { set, text, number }) {
  const fields = fieldsOf(page);
  const chart = it.style === 'chart';
  const regular = it.style === 'graph' && !isSignal(it.type, fields);
  put(rootEl,
    text('xLabel', 'Nom de l\'axe X', 'Écrit sous l\'axe : temps (s), fréquence (Hz).'),
    text('yLabel', 'Nom de l\'axe Y', 'Écrit le long de l\'axe : tension (V).'),
    number('yMin', 'Y minimum', 'Le bas de l\'axe Y ; vide : automatique.'),
    number('yMax', 'Y maximum', 'Le haut de l\'axe Y ; vide : automatique.'),
    chart ? null : number('xMin', 'X minimum', 'La gauche de l\'axe X ; vide : automatique.'),
    chart ? null : number('xMax', 'X maximum', 'La droite de l\'axe X ; vide : automatique.'),
    regular ? number('x0', 'Origine de X', 'L\'abscisse du premier point du tableau ; vide : 0.') : null,
    regular ? number('dx', 'Pas de X', 'L\'écart entre deux points : 0.001 pour un point par milliseconde ; vide : 1.') : null,
    field('Tracé', select('vi-plot', it.props.plot || defaultPlot(it.type, it.style), [['line', 'Ligne'], ['points', 'Points'], ['both', 'Ligne et points']],
      (v) => set({ plot: v === defaultPlot(it.type, it.style) ? null : v })), 'Des points reliés par une ligne, ou chacun sa marque.'),
    chart ? number('history', 'Historique', 'Le nombre de points que le graphe garde : 1 024 d\'office, 65 536 au plus.') : null,
    chart ? field('Axe X', select('vi-xMode', it.props.xMode === 'time' ? 'time' : 'index', [['index', 'Numéro du point'], ['time', 'Temps écoulé (s)']],
      (v) => set({ xMode: v === 'time' ? 'time' : null })), `Le rang de chaque écriture, ou l'instant où le ${coded(page) ? 'programme' : 'diagramme'} l'a faite.`) : null,
    it.style === 'xy' ? field('Repère', select('vi-square', it.props.square ? '1' : '', [['', 'Libre'], ['1', 'Orthonormé']], (v) => set({ square: v === '1' ? true : null })),
      'Orthonormé : une unité a la même longueur sur les deux axes ; un cercle reste un cercle.') : null,
    coded(page) ? null : field('Noms des courbes', textInput('vi-names', it.props.names ?? '', (v) => set({ names: v.replace(/\s+$/, '') }), true),
      'Un par ligne, dans l\'ordre des courbes ; une ligne vide garde le nom d\'office.'));
  // Les autres indicateurs du VI principal que ce graphe peut tracer avec le sien.
  const choices = coded(page) ? [] : moreChoices(it, vars, fields);
  if (!choices.length) return;
  const now = moreOf(it, vars, fields).map((v) => v.id);
  put(rootEl, fieldGroup('vi-more', 'Tracer aussi', 'Les indicateurs du VI principal qui se tracent de la même façon : cochés, ce graphe montre aussi leur courbe.',
    choices.map((v) => h('label', { class: 'insp-check' },
      h('input', {
        type: 'checkbox', 'data-key': 'vi-more-' + v.id, checked: now.includes(v.id) ? true : null,
        onchange: (e) => {
          const next = e.target.checked ? [...now, v.id] : now.filter((id) => id !== v.id);
          set({ more: next.length ? next : null });
        },
      }),
      h('span', {}, v.name)))));
}

// La place et la taille d'un élément ; et son rang, pour la touche Tab.
function whereFields(page, it, set) {
  const again = () => emit('selection');
  // D'une fenêtre, sa taille est celle de ce qu'elle montre ; la place où elle s'ouvre est avec ce qu'elle a de propre, et
  // celle qu'elle a sur la planche ne se règle qu'en la tirant.
  if (isPopup(it.decor)) return placeFields(it.item, popupFrame(it.item), { set, prefix: 'vi', again, low: [80, 40], what: 'Taille du contenu' });
  const box = els.get(it.key)?.box;
  const now = box ? rectOf(box) : { x: it.item.x, y: it.item.y, w: it.item.w || 0, h: it.item.h || 0 };
  const held = insideOf(page.model).get(it.key);
  const win = windowOf(page);
  const own = isOwn(page);   // l'élément qu'on compose n'a pas de fenêtre : ce qui dépasse de la feuille est de lui
  const lost = !held && !own && (now.x >= win.w || now.y >= win.h);
  return [
    placeFields(it.item, now, { set, prefix: 'vi', again, fixed: sizeOf(it).fixed, turns: canTurn(it), where: held ? `du bord de l'intérieur de « ${held} »` : own ? 'du bord de la feuille' : 'du bord de la fenêtre' }),
    lost ? remark('vi-outside', 'Hors de la fenêtre', 'Il est posé sur la planche, hors de toute fenêtre : le programme ne le montre pas. Ramenez-le dans celle du programme ou dans une autre, ou agrandissez-la.', { warn: true }) : null,
    takesKeyboard(it) && !own ? field('Rang de Tab', textInput('vi-tab', tabRank(it.item) ? String(tabRank(it.item)) : '', (v) => {
      const n = Number(String(v).replace(',', '.'));
      if (v.trim() === '') set({ tab: null });
      else if (Number.isFinite(n)) set({ tab: clamp(Math.round(n), 1, 10000) });
      else again();
    }), 'La touche Tab passe d\'abord par les éléments qui ont un rang, du plus petit au plus grand, puis par les autres, dans l\'ordre du dessin. Vide : sans rang. '
      + '« Ordre de tabulation », dans la barre, les donne au clic.') : null,
  ];
}

// Dans la page d'un élément à soi : la valeur que montre une pièce (choice) ; ce qu'elle est, plus bas dans la fiche (sheet).
function valueOf(page, it) {
  const { values } = page.model;
  const value = values.find((v) => v.id === it.item.var);
  return {
    choice: field('Valeur', select('vi-var', value ? value.id : '', [['', '(aucune)'], ...values.filter((v) => v.type || v === value).map((v) => [v.id, v.name])], (v) => bindItem(page, it.key, v)),
      'Celle que montre cette pièce ; plusieurs peuvent montrer la même. Une fois l\'élément posé sur une IHM, elle se lie à une variable.'),
    sheet: value ? [
      h('div', { class: 'insp-sub', 'data-key': 'vi-own-value' }, `Valeur « ${value.name} »`),
      ownValueFields(page, value, { change: (fn) => changeView(page, fn), again: () => emit('selection') }),
    ] : null,
  };
}

function itemSheet(rootEl, page, it, vars, titleLine) {
  const key = it.key;
  const code = coded(page);   // il porte sa valeur, et ses gestes appellent des fonctions (codesheet.js)
  const fields = fieldsOf(page);
  const set = (patch) => patchItem(page, key, withZones(it.props, patch));
  const text = (k, label, hint, multi = false) => field(label, textInput('vi-' + k, it.props[k] ?? '', (v) => set({ [k]: multi ? v.replace(/\s+$/, '') : v.trim() }), multi), hint);
  const number = (k, label, hint) => field(label, textInput('vi-' + k, it.props[k] ?? '', (v) => {
    const n = Number(String(v).replace(',', '.'));
    if (v.trim() === '') set({ [k]: null });
    else if (Number.isFinite(n)) set({ [k]: n });
    else emit('selection');   // pas un nombre : le champ reprend ce qu'il montrait
  }), hint);
  const name = field('ID', textInput('vi-id', key, (v) => renameItem(page, key, v)), isOwn(page) ? 'Le nom de cette pièce. Une fois l\'élément posé, il suit le sien : « vanne1_voyant1 ».'
    : code ? `Ce qui le désigne dans le code : sa constante en vient. La feuille de style et le script de l'IHM le nomment « #${key} ».`
    : `Ce qui le désigne : un nœud « Propriétés » le vise par son ID, la feuille de style et le script de la vue le nomment « #${key} ». Le changer entraîne les nœuds, pas les deux textes.`);
  const actions = h('div', { class: 'insp-actions insp-end' },
    barButton('vi-dup', 'Dupliquer', { icon: 'copy', hint: 'Ctrl+D', onclick: () => pasteItems(page, copied(page)) }),
    barButton('vi-front', 'Devant', { icon: 'front', title: 'le mettre devant les autres', onclick: () => reorder(page, [key], true) }),
    barButton('vi-back', 'Derrière', { icon: 'back', title: 'le mettre derrière les autres', onclick: () => reorder(page, [key], false) }),
    h('button', { type: 'button', class: 'danger', 'data-key': 'vi-del', onclick: () => removeItems(page, [key]) }, 'Supprimer'));
  const again = () => emit('selection');
  // Un élément à soi : ses valeurs, son modèle. L'une de ses pièces : de quoi revenir à lui, et la variable de sa valeur.
  const own = isBlock(it.item) ? ownFields(ownHost(page), it.item) : null;
  const block = own ? key : [...blocksAround(itemsOf(page), [key])][0];
  const piece = block && it.item.piece ? pieceFields(ownHost(page), it.item, block) : null;
  const valued = !!valueAt(itemsOf(page), key);   // sa variable et son rôle sont ceux de la valeur qu'il montre
  const value = isOwn(page) && !it.decor ? valueOf(page, it) : null;
  // Son écran, dans une vue qui en a plusieurs ; ce qui le contient, dans une vue qui a des panneaux ou des onglets.
  const where = [piece?.head, screenField(page, [it.item], 'vi-screen'), ...holderFields(page, it)];
  // Son état et son apparence : grisé, invisible ; ses lettres, son fond, sa bordure (elementfields.js). skip : ce que la
  // fiche montre déjà plus haut.
  const how = { write: (patches) => patchItems(page, patches), prefix: 'vi', again };
  const look = (skip = []) => lookFields([it], { ...how, skip });
  // Ceux de ses réglages qui suivent une valeur (ruleedit.js) ; only : ceux-là seulement.
  const rules = (only = null) => ruleFields(it.item, {
    only, kind: it.decor || (it.loose ? it.item.kind : it.style), set, prefix: 'vi', again, own: code ? key : it.item.var, code,
    now: (k) => (['x', 'y', 'w', 'h'].includes(k) && els.has(key) ? rectOf(els.get(key).box)[k] : it.props[k]),
    vars: isOwn(page) ? page.model.values : code ? codeValues(page)
      : vars.map((v) => ({ id: v.id, name: v.name, type: v.type, role: v.role, said: isGlobal(v) ? `${v.name} (globale)` : v.name })),
    waits: (rule) => (rule.value && block ? itemsOf(page).find((x) => x.id === block)?.from.values.find((v) => v.id === rule.value)?.name || '' : ''),
    choices: (k) => (k === 'src' ? page.files.filter((f) => IMAGES.test(f.path)).map((f) => [f.path, f.path]) : k === 'to' ? leadsOf(page) : null),
    create: isOwn(page) || projectInfo(page.project)?.main ? { label: isOwn(page) ? 'Nouvelle valeur…' : 'Nouvelle variable…', ask: (read, write) => followNew(page, key, read, write) } : null,
  }).concat(isOwn(page) ? trialFields(page, { ids: [it.item.var, ...followed(it.item)], ...trying(page) }) : []);
  // Les VI que l'IHM appelle quand l'utilisateur règle cet élément, clique dessus, y frappe une touche… (callbacks.js) ; dans un
  // projet textuel, les fonctions, après ce qui le nomme dans le code.
  const callbacks = (more) => (isOwn(page) ? null : code ? [
    inCode(page.project, it.item, 'vi'),
    functionFields({
      project: page.project, item: it.item, kind: it.item.kind, id: key, command: more.command, prefix: 'vi', set, again,
      who: () => {
        const now = itemsOf(page).find((x) => x?.id === key) || {};   // la fiche a pu ne pas suivre encore
        return [now.label, it.decor === 'label' ? '' : now.text].find((said) => typeof said === 'string' && said.trim()) || key;
      },
    }),
  ] : callbackFields({
    project: page.project, root: projectInfo(page.project)?.main, item: it.item, kind: it.decor || (it.loose ? it.item.kind : it.style), name: key, id: key, prefix: 'vi', again,
    set: (event, vi) => set({ [event]: vi }), ...more,
  }));
  const line = (said) => (isOwn(page) ? titleLine(said, 'mes-elements', 'vos éléments') : titleLine(said, 'vueweb', 'l\'IHM du projet et son éditeur'));
  if (isWrapper(it.item)) {
    const count = withContents(page.model, [key]).size - 1;
    put(rootEl,
      titleLine(ownTitle(it.item), 'mes-elements', 'vos éléments'),
      h('p', { class: 'insp-kind' }, `Votre élément — ${count} pièce${count > 1 ? 's' : ''}`),
      name, where, own, code ? inCode(page.project, it.item, 'vi') : null,
      look(['text', 'design', 'hollow', 'border', 'borderWidth', 'radius', 'font', 'size', 'bold', 'italic', 'ink']), rules(['x', 'y', 'dimmed', 'invisible']),
      whereFields(page, it, set), actions);
    return;
  }
  if (it.decor) {
    // Ce que règlent des onglets, une barre de menus : la variable qui dit l'onglet montré, qui reçoit l'article choisi.
    const chooses = it.decor === 'tabs' || it.decor === 'menu';
    const told = chooses ? variableOf(vars, typeof it.item.var === 'string' ? it.item.var : '') : null;
    // Un bouton mène à un écran, ou il ouvre une fenêtre, ou ferme la sienne.
    const to = it.decor === 'goto' && typeof it.props.to === 'string' ? it.props.to : '';
    put(rootEl,
      own ? titleLine(ownTitle(it.item), 'mes-elements', 'vos éléments') : line(movesPopup(to) ? 'Bouton de fenêtre' : DECORS[it.decor]),
      h('p', { class: 'insp-kind' }, own ? `Votre élément — ${DECORS[it.decor].toLowerCase()}` : movesPopup(to) ? (opensPopup(to) ? 'Ouvre une fenêtre' : 'Ferme sa fenêtre') : movesScreen(it.decor) ? 'Mène d\'un écran à l\'autre'
        : isPopup(it.decor) ? 'S\'ouvre et se ferme en marche' : holds(it.decor) ? 'Contient des éléments' : it.decor === 'menu' ? 'Menus de la fenêtre' : isOwn(page) ? 'Décor' : 'Décor de la vue'),
      name, where);
    if (it.decor === 'label') {
      put(rootEl,
        text('text', 'Texte', 'Ce qui est écrit dans la fenêtre.', true),
        labelFields(it.props, { set, prefix: 'vi', again }));
    } else if (it.decor === 'frame') {
      put(rootEl, text('text', 'Titre', 'Écrit sur le bord haut du cadre ; vide : un cadre sans titre.'), drawnFields([it], how));
    } else if (it.decor === 'line' || it.decor === 'shape') {
      put(rootEl, drawnFields([it], how));
    } else if (it.decor === 'panel') {
      const held = withContents(page.model, [key]).size - 1;
      put(rootEl,
        remark('vi-held', held ? `Contient ${held} élément${held > 1 ? 's' : ''}` : 'Vide',
          'Un élément y entre quand on le lâche dedans, et en sort quand on le lâche dehors. Il se déplace par son bord ou sa barre de titre ; dans son intérieur, on trace un cadre de sélection.'),
        text('text', 'Titre', 'Écrit dans sa barre de titre ; vide : un panneau sans barre de titre.'));
    } else if (isPopup(it.decor)) {
      put(rootEl, windowFields(page, it, { set, text, again }));
    } else if (it.decor === 'tabs') {
      put(rootEl, tabsFields(page, it, vars, set, valued ? piece?.variable || [] : null));
    } else if (it.decor === 'menu') {
      put(rootEl, menuFields(page, it, vars, valued ? piece?.variable || [] : null));
    } else if (it.decor === 'image') {
      const files = page.files.map((f) => f.path).filter((p) => IMAGES.test(p));
      const now = it.props.src || '';
      const choices = [['', '(aucune)'], ...files.map((p) => [p, p])];
      if (now && !files.includes(now)) choices.push([now, `${now} (absent du dossier)`]);
      put(rootEl,
        field('Fichier', select('vi-src', now, choices, (v) => set({ src: v })), isOwn(page) ? 'Une image de l\'élément : elle est gardée avec lui, et va dans le dossier de chaque IHM où il est posé.'
          : `Une image du dossier de la vue, ${page.dir} : elle entre dans le programme à la compilation.`),
        h('div', { class: 'insp-actions' }, h('button', { type: 'button', 'data-key': 'vi-import', onclick: () => importImage(page, key) }, 'Importer une image…')),
        text('alt', 'Texte de remplacement', 'Ce que lit un lecteur d\'écran ; vide pour une image de décor.'),
        desktop(page) && now && !DESKTOP_IMAGES.test(now) ? remark('vi-desktop', 'Un cadre vide dans la fenêtre de bureau', 'Elle lit les images PNG, BMP et JPEG : celle-ci n\'y est pas dessinée.', { warn: true }) : null);
    } else if (movesScreen(it.decor)) {
      const screens = screensOf(page.model);
      if (!screens.length && !movesPopup(to)) {
        put(rootEl, remark('vi-no-screens', it.decor === 'nav' ? 'Rien à montrer : un seul écran' : 'Ne mène nulle part : un seul écran',
          '« + Écran », au-dessus du canevas, en ajoute un.', { warn: true }));
      }
      if (it.decor === 'goto') {
        const choices = leadsOf(page, screens.length > 0 || !movesPopup(to));
        if (!choices.some(([id]) => id === to)) choices.unshift([to, lostLead(to) || (to ? `« ${to} » (pas un écran de la vue)` : '(nulle part)')]);
        put(rootEl,
          field('Mène à', select('vi-to', to, choices, (v) => set({ to: v })),
            'Un écran de la vue, ou celui qui suit ou précède l\'écran montré : au premier, « précédent » ne se clique pas ; au dernier, « suivant » non plus. '
            + 'Ou une autre fenêtre, qu\'il ouvre ou ramène devant ; ou il ferme celle où il est posé — celle du programme, il l\'arrête.'),
          text('text', 'Texte du bouton', 'Ce qui est écrit sur le bouton ; vide : le titre de l\'écran ou de la fenêtre où il mène, « Suivant », « Précédent » ou « Fermer ».'));
      } else {
        put(rootEl,
          field('Sens', select('vi-dir', it.props.dir === 'v' ? 'v' : '', [['', 'En ligne'], ['v', 'En colonne']], (v) => set({ dir: v })),
            'Ses onglets côte à côte, ou l\'un sous l\'autre. Elle en a un par écran de la vue, dans leur ordre, qui porte son titre.'));
      }
    } else {
      put(rootEl,
        field('HTML', textInput('vi-html', it.props.html ?? '', (v) => set({ html: v.replace(/\s+$/, '') }), true),
          `Posé tel quel dans la page, dans une boîte nommée « #${key} ». Un script ne s'y exécute pas : écrivez-le dans perso.js, où « filaire » lit et règle les ${code ? 'éléments' : 'variables'}.`),
        desktop(page) ? remark('vi-desktop', 'Un cadre vide dans la fenêtre de bureau', 'Elle n\'a pas de navigateur : ce bloc n\'y est pas dessiné.', { warn: true })
          : remark('vi-inert', 'Inerte sur le canevas', 'Le canevas le montre habillé par la feuille de style de la vue, avec les images de son dossier, mais sans script, sans lien, sans rien charger d\'ailleurs. '
            + 'La fenêtre du programme le montre entier.'));
    }
    put(rootEl, own, callbacks(code ? { command: chooses } : chooses ? choiceBound(it.decor, told && { name: told.name, type: told.type, base: told.base, control: told.role === 'control' })
      : { why: 'Un décor ne se règle pas : son VI n\'est pas appelé.' }));
    put(rootEl, look(it.decor === 'label' ? ['size', 'bold'] : []), isPopup(it.decor) ? null : rules(), whereFields(page, it, set), actions);
    return;
  }
  const control = it.control;
  const title = it.loose || code ? nameOf(it.item.kind, control) : it.v.name;
  const varChoices = [['', '(aucune)'], ...vars.map((v) => [v.id, saidOfVariable(page, v)])];
  const withGlobals = hasGlobals(page);
  if (it.missing) varChoices.push([it.item.var, `${it.item.var} (absente du VI principal${withGlobals ? ' et des variables globales' : ''})`]);
  const global = !it.loose && isGlobal(it.v);
  put(rootEl,
    line(title),
    h('p', { class: 'insp-kind' }, code ? `${control ? 'Commande' : 'Indicateur'} — ${typeName(it.item.kind, valueType(it.item)).replace(/^./, (c) => c.toLowerCase())}` : it.loose ? `${control ? 'Commande' : 'Indicateur'} — ${it.alone ? ALONE_SAYS[it.item.kind][0] : 'sans variable'}` : `${control ? 'Commande' : 'Indicateur'} — ${typeLabel(it.type)}`),
    code || isOwn(page) ? null : it.missing ? remark('vi-missing', `Variable « ${it.item.var} » introuvable`,
      `${withGlobals ? 'Ni le VI principal ni les variables globales du projet n\'en ont' : 'Le VI principal n\'en a pas'} de ce nom : choisissez-en une autre, ou retirez l'élément.`, { warn: true })
      : it.alone ? remark('vi-alone', ...ALONE_SAYS[it.item.kind].slice(1))
      : it.loose ? remark('vi-loose', 'À lier à une variable',
        `Il est dessiné, et ne fait rien : liez-le à une variable du VI principal${withGlobals ? ', ou à une variable globale du projet' : ''}.`) : null,
    global ? globalRemark('vi-global', it.v, control) : null,
    name, where,
    value ? value.choice : code ? null : valued ? piece?.variable : field('Variable', select('vi-var', it.loose ? (it.missing ? it.item.var : '') : it.v.id, varChoices, (v) => bindItem(page, key, v)),
      'La variable qu\'il montre, du VI principal ou parmi les globales du projet : une entrée se règle, une sortie se lit ; une variable locale et une globale ont le rôle choisi plus bas.'));
  // Sa forme : celles qui conviennent à sa variable, ou à la valeur qu'il porte ; sans variable, celles de la palette.
  const forms = code ? formsOf(page, it) : it.loose ? (control ? CONTROLS : INDICATORS).filter(([, , set]) => set?.dir !== 'v').map(([kind]) => [kind, nameOf(kind, control)]) : formsFor(it.type, control, fields);
  const formNow = it.loose ? it.item.kind : it.style;
  if (forms.length > 1 || it.unfit) {
    put(rootEl, field('Forme', select('vi-kind', formNow, forms.some(([id]) => id === formNow) ? forms : [...forms, [formNow, FORMS[formNow]]], (v) => set(toForm(page, it, v))),
      'Ce que l\'élément est dans la fenêtre.'));
  }
  // La forme du modèle ne convient pas à sa variable : il est dessiné sous la forme d'office, que la liste montre. La garder
  // se dit d'un bouton — on ne choisit pas dans une liste la ligne qui y est déjà.
  if (it.unfit) {
    put(rootEl,
      remark('vi-unfit', `« ${FORMS[it.item.kind]} » ne convient pas ici`,
        `Le modèle demande cette forme, qui ne convient pas à la variable : l'élément prend la forme « ${nameOf(it.style, control)} ». Gardez-la, ou choisissez-en une autre ci-dessus.`, { warn: true }),
      h('div', { class: 'insp-actions' },
        h('button', { type: 'button', 'data-key': 'vi-keep', onclick: () => set({ kind: it.style }) }, `Garder la forme « ${nameOf(it.style, control)} »`)));
  }
  if (desktop(page) && formNow === 'web') {
    put(rootEl, remark('vi-desktop', 'Un bouton dans la fenêtre de bureau', 'Elle n\'a pas de navigateur : elle nomme la page, et ce bouton l\'ouvre dans celui du poste.', { warn: true }));
  }
  if (desktop(page) && DESKTOP_LATER[formNow]) {
    put(rootEl, remark('vi-desktop', 'Un champ de texte dans la fenêtre de bureau', `Elle ne dessine pas encore un ${DESKTOP_LATER[formNow]}.`, { warn: true }));
  }
  if (valued || (isOwn(page) && !it.loose) ? false : code ? bothRoles(it.item) : it.loose ? ['field', 'text', 'check', 'tree', 'table'].includes(it.item.kind) : roleChosen(it.v)) {
    put(rootEl, field('Rôle', select('vi-role', control ? 'control' : 'indicator', [['indicator', 'Indicateur'], ['control', 'Commande']],
      (v) => (code ? set({ role: v === 'control' ? v : null }) : setRole(page, it, v))),
      code ? 'Un indicateur montre ce que le programme y écrit ; une commande, l\'utilisateur la règle aussi.'
      : global ? 'Un indicateur montre ce que les VI du projet écrivent dans la globale ; une commande se règle dans la fenêtre, et les VI la lisent. Elle a le même rôle dans toute la vue.'
        : 'Un indicateur montre ce que le diagramme écrit ; une commande se règle, et le diagramme la lit. Une variable locale a le même rôle dans toute la vue.'));
  }
  if (code) put(rootEl, valueFields(it.item, { set, prefix: 'vi', again }));
  put(rootEl,
    text('label', 'Libellé', `Le nom montré au-dessus de l'élément ; vide : ${code ? 'son ID' : 'celui de la variable'}.`),
    isKey(it.style) ? null : field('Libellé montré', select('vi-hideLabel', it.props.hideLabel ? '1' : '', [['', 'Oui'], ['1', 'Non']], (v) => set({ hideLabel: v === '1' ? true : null })),
      'Sans son libellé, l\'élément ne montre que sa valeur : un texte posé à côté peut le nommer.'));
  const type = it.type;
  const { base, rank } = type ? splitType(type) : { base: '', rank: 0 };
  const plot = isPlot(it.style);
  const number0 = !!type && rank === 0 && (isIntBase(base) || isFloatBase(base)) && !plot;
  if (type === 'bool' && control) {
    const action = actionOf(it.props, it.style, global);
    put(rootEl,
      field('Action mécanique', select('vi-action', action, actionsFor(global).map(([id, label]) => [id, label]), (v) => set({ action: v })),
        actionHelp(action, { global, coded: code, called: !!callbackOf(page.project, it.item) })));
    if (isKey(it.style)) put(rootEl, text('text', 'Texte du bouton', `Ce qui est écrit sur le bouton ; vide : ${code ? 'son ID' : 'le nom de la variable'}.`));
  }
  if (type === 'bool' && !isKey(it.style)) put(rootEl, stateFields(it, { set, prefix: 'vi', text }));
  if (number0) {
    // Les bornes d'une échelle (une barre, un cadran, un bouton rotatif…), ou celles de ce qu'un champ accepte.
    const scaled = hasScale(it.style) || it.style === 'slider';
    put(rootEl,
      formHas(it.style, 'min') ? number('min', 'Minimum', scaled ? 'Le bas de l\'échelle ; vide : 0.' : 'La plus petite valeur que la commande accepte ; vide : celle du type.') : null,
      formHas(it.style, 'max') ? number('max', 'Maximum', scaled ? 'Le haut de l\'échelle ; vide : 100.' : 'La plus grande valeur que la commande accepte ; vide : celle du type.') : null,
      control ? number('step', 'Pas', it.style === 'knob' ? 'Ce qu\'ajoute ou retire un cran ; vide : 1, ou le deux-centième de l\'échelle pour un flottant.' : 'Ce qu\'ajoute ou retire une flèche ; vide : 1.') : null,
      formHas(it.style, 'unit') ? text('unit', 'Unité', 'Écrite après la valeur : V, ms, °C.') : null,
      isFloatBase(base) && formHas(it.style, 'digits') ? number('digits', 'Décimales', 'Le nombre de chiffres après la virgule ; vide : autant qu\'il en faut.') : null);
  }
  // Ce que sa forme règle de plus : son sens, sa couleur, ses graduations, ses zones, son repère ; les colonnes d'un
  // tableur, les branches d'un arbre (elementfields.js) — un arbre les a même sans variable.
  if ((type || it.style === 'tree') && !plot) {
    put(rootEl, extraFields(it, {
      set, prefix: 'vi', again: showChosen, fields, value: it.v.default, sheet: 'Le canevas', path: pathOfVariable(it.v), folder: (value) => pickPath(page.project, { kind: 'folder' }, value),
      page: (value) => pickPage(page.project, value, page.dir),
      told: (id) => partLine(page.project, key, id, 'vi-node-constant'),
      lists: it.style === 'tree' && !code ? moreChoices(it, vars, fields).map((v) => [v.id, v.name]) : [], from: it.style === 'tree' && !code ? moreOf(it, vars, fields)[0]?.id ?? '' : '',
    }));
  }
  if (plot && !it.loose) graphSheet(rootEl, page, it, vars, { set, text, number });
  if (type === 'string' && formHas(it.style, 'lines')) {
    put(rootEl, field('Lignes', select('vi-lines', it.props.lines > 1 ? '3' : '1', [['1', 'Une'], ['3', 'Plusieurs']],
      (v) => set({ lines: v === '3' ? 3 : null, h: null })), 'Un champ d\'une ligne, ou de plusieurs.'));
  }
  if (control && type && formHas(it.style, 'when') && type !== 'bool' && !(isEnum(type) && rank === 0) && !(isCluster(type) && rank === 0 && !isDict(type))) {
    put(rootEl, field('Prise en compte', select('vi-when', it.props.when || (it.style === 'slider' || it.style === 'knob' ? 'input' : 'commit'), WHENS, (v) => set({ when: v })),
      'Quand le programme reçoit la valeur : à chaque frappe ou à chaque pas du glissement, ou à la validation (Entrée, le relâchement).'));
  }
  if (code) {
    // Ses choix ont changé de rang : ce qui les suit aussi, du même geste.
    const parted = (patch, rankOf) => patchItems(page, [[key, withZones(it.props, patch)], ...reranked(itemsOf(page), key, rankOf)]);
    put(rootEl, partsFields(page.project, it.item, { set: parted, prefix: 'vi', again }));
  }
  put(rootEl, own || value?.sheet, callbacks(code ? { command: control } : it.loose ? { why: 'Lié à aucune variable, cet élément ne règle rien : son VI n\'est pas appelé.' }
    : { command: control, value: { type, base: it.v.base }, name: it.v.name }));
  put(rootEl, look(), rules(), whereFields(page, it, set), actions);
}

// Où mènent un bouton, un article de menu : les écrans de la vue (screens), puis ses fenêtres, et de quoi fermer la sienne.
const leadsOf = (page, screens = true) => [
  ...(screens ? [['+1', 'L\'écran suivant'], ['-1', 'L\'écran précédent'], ...screensOf(page.model).map((x) => [x.id, `« ${x.title || x.id} »`])] : []),
  ...popupLeads(itemsOf(page)),
];

// Une fenêtre, dans sa fiche : ce qu'elle contient, ce qui l'ouvre sur la vue, son titre, et comment elle s'ouvre
// (popupedit.js).
function windowFields(page, it, { set, text, again }) {
  const items = itemsOf(page);
  const held = withContents(page.model, [it.key]).size - 1;
  const openers = items.filter((item) => {
    let found = false;
    eachLead([item], (lead) => { found ||= lead.to === '#' + it.key; });
    return found;
  }).map((item) => item.id);
  return [
    remark('vi-held', held ? `Contient ${held} élément${held > 1 ? 's' : ''}` : 'Vide',
      'Un élément y entre quand on le lâche dedans, et en sort quand on le lâche dans une autre fenêtre. Sur la planche, elle se déplace par son titre ou son bord ; dans son intérieur, on trace un cadre de sélection.'),
    remark('vi-openers', openers.length ? `Ouverte par ${openers.slice(0, 3).join(', ')}${openers.length > 3 ? `, et ${openers.length - 3} de plus` : ''}` : 'Aucun bouton ne l\'ouvre',
      'Un « Bouton de fenêtre » de la palette l\'ouvre, ou un article de menu, par « Mène à ». ' + (coded(page) ? 'Le programme aussi, par ui_show et ui_hide.'
        : 'Le diagramme aussi : le nœud « Méthode » (« Ouvrir la fenêtre », « Fermer la fenêtre »), ou « Propriétés » (« Ouverte »).'), { topic: 'fenetres' }),
    text('text', 'Titre', 'Écrit dans sa barre de titre ; vide : son ID.'),
    popupFields(it.item, {
      items, set, prefix: 'vi', again, desk: desktop(page), opens: `un bouton, un menu ou le ${coded(page) ? 'programme' : 'diagramme'}`,
      room: (id) => (id === POPUP_MAIN ? mainRect(page) : innerRoom(popupOf(page, id))),
    }),
  ];
}

// Ce qui contient un élément, dans sa fiche : « Dans », parmi les fenêtres, les panneaux et les onglets de la vue — rien,
// tant qu'elle n'en a pas d'autre que lui — ; et, dans des onglets, son onglet. Une fenêtre n'est dans rien.
function holderFields(page, it) {
  if (isPopup(it.decor)) return [];
  const byId = namedItems(page.model);
  const own = withContents(page.model, [it.key]);   // lui, et ce qu'il contient : il n'y entre pas
  const inside = insideOf(page.model);
  const above = holdChain(inside, it.key);
  // Le panneau qui réunit les pièces d'un élément à soi ne se voit pas : on n'y met rien d'ailleurs.
  const holders = [...byId.values()].filter((x) => holds(x.kind) && !own.has(x.id) && (!isWrapper(x) || above.includes(x.id)));
  if (!holders.length) return [];
  const holder = byId.get(inside.get(it.key));
  const pages = holder?.kind === 'tabs' ? pagesOf(holder) : [];
  const popups = popupsOf(itemsOf(page));
  const said = (x) => (isPopup(x.kind) ? popupSaid(x, popups) : x.id);
  return [
    field('Dans', select('vi-in', holder ? holder.id : '', [['', isOwn(page) ? 'La feuille' : popups.length ? 'La fenêtre du programme' : 'La fenêtre'],
      ...holders.map((x) => [x.id, `${isWrapper(x) ? 'Élément' : DECORS[x.kind]} « ${said(x)} »`])], (v) => moveInto(page, it.key, v)),
      'La fenêtre, le panneau ou les onglets qui le contiennent : il se déplace, se grise et se cache avec eux, et sa place se compte du bord de leur intérieur. On l\'y dépose aussi à la souris.'),
    pages.length > 1 ? field('Onglet', select('vi-page', pageIn(it.item, holder), pages.map((p) => [p.id, p.title || p.id]), (v) => {
      page.pages.set(holder.id, v);   // le canevas le suit sur son onglet
      patchItem(page, it.key, { page: v });
    }), `L'onglet de « ${holder.id} » où il se voit.`) : null,
  ];
}

// Des onglets, dans leur fiche : celui dont le canevas montre le contenu — son titre, son nom, sa place dans la liste —,
// de quoi en ajouter et en retirer ; où est leur barre ; et la variable qui dit l'onglet montré, par laquelle le
// diagramme le sait ou le choisit — avec les règles de celle des écrans. valued : ce qui prend la place de cette variable, pour
// une pièce d'un élément à soi.
function tabsFields(page, it, vars, set, valued = null) {
  const key = it.key;
  const pages = pagesOf(it.item);
  const current = shownPageOf(page, it.item);
  let id = current;   // le même quand on vient de le renommer, et que la fiche n'est pas encore redessinée (held.js)
  const k = pages.findIndex((p) => p.id === current);
  const inside = insideOf(page.model);
  const here = withContents(page.model, itemsOf(page).filter((x) => inside.get(x.id) === key && pageIn(x, it.item) === current).map((x) => x.id)).size;
  const fit = vars.filter(saysScreen);
  const said = typeof it.item.var === 'string' ? it.item.var : '';
  const bound = variableOf(fit, said);
  const choices = [['', '(aucune)'], ...fit.map((v) => [v.id, saidOfVariable(page, v)])];
  if (said && !bound) choices.push([said, `« ${said} » (${variableOf(vars, said) ? 'ni un nombre ni un texte' : 'absente du VI principal' + (hasGlobals(page) ? ' et des variables globales' : '')})`]);
  const told = !bound ? 'Une variable du VI principal ou une variable globale : un nombre — le rang de l\'onglet, à partir de 0 — ou un texte — son nom. '
    + 'Une commande : la fenêtre la règle à chaque changement d\'onglet, et le diagramme change d\'onglet en l\'écrivant. Un indicateur : seul le diagramme choisit l\'onglet.'
    : (bound.type === 'string' ? `Elle vaut le nom de l'onglet montré : « ${current} » pour celui-ci. ` : `Elle vaut le rang de l'onglet montré, à partir de 0 : ${Math.max(0, k)} pour celui-ci. `)
      + (bound.role === 'control' ? 'Une commande : la fenêtre la règle à chaque changement d\'onglet, et le diagramme change d\'onglet en l\'écrivant.'
        : 'Un indicateur : seul le diagramme choisit l\'onglet. Tant qu\'il tourne, la barre d\'onglets ne se clique pas.')
      + ' Une valeur qui ne désigne aucun onglet les laisse où ils sont.';
  return [
    h('div', { class: 'insp-sub' }, 'Onglets'),
    remark('vi-pages-count', `${pages.length} onglet${pages.length > 1 ? 's' : ''} ; ici, ${here} élément${here > 1 ? 's' : ''}`,
      'Un élément entre dans l\'onglet montré quand on le lâche dedans. Un clic sur un onglet, sur le canevas, montre son contenu ; les onglets se déplacent par leur barre ou leur bord.'),
    k < 0 ? null : field('Onglet', select('vi-pages', current, pages.map((p, n) => [p.id, `${n + 1}. ${p.title || p.id}`]), (v) => showTab(page, key, v)),
      'Celui dont le canevas montre le contenu. Le premier de la liste est celui que la fenêtre du programme montre au départ.'),
    k < 0 ? null : field('Titre', textInput('vi-pages-title', pages[k].title ?? '', (v) => editTab(page, key, id, { title: v })), 'Écrit sur son onglet ; vide : son nom.'),
    k < 0 ? null : field('Nom', textInput('vi-pages-id', current, (v) => { id = editTab(page, key, id, { id: v }); }),
      `${coded(page) ? 'Sa constante, dans le code, en vient' : 'Une variable de texte le dit au diagramme par ce nom'} ; le script de la vue le reçoit à chaque changement (l'événement « filaire-tab »).`),
    coded(page) && k >= 0 ? partLine(page.project, key, current, 'vi-pages-constant') : null,
    tabTools('vi', k, pages.length, { add: () => addTab(page, key), move: (by) => moveTab(page, key, id, by), remove: () => removeTab(page, key, id) }),
    field('Barre', select('vi-side', sideOf(it.item), [['top', 'En haut'], ['bottom', 'En bas'], ['left', 'À gauche'], ['right', 'À droite'], ['none', 'Cachée']],
      (v) => set({ side: v === 'top' ? null : v })), `Où sont les onglets. Cachée : ${coded(page) ? 'seul le programme' : 'seule la variable liée'} change alors l'onglet montré.`),
    ...(coded(page) ? [] : valued ? [valued] : [field('Variable', select('vi-pages-var', bound ? bound.id : said, choices, (v) => set({ var: v })), told),
      bound && roleChosen(bound) ? roleField('vi-pages-role', page, bound) : null]),
  ];
}

// Une barre de menus, dans sa fiche : l'entrée qu'on règle — un menu, un article, un séparateur —, de quoi en ajouter,
// en déplacer et en retirer, le bord où la barre est collée (menuedit.js) ; et la variable qui reçoit le nom de
// l'article choisi.
function menuFields(page, it, vars, valued = null) {
  const key = it.key;
  const host = menuHost(page);
  const { fields, clicked } = entryFields(host, key, it.item, {
    sheet: 'Le canevas',
    named: `${coded(page) ? 'Sa constante, dans le code, en vient' : 'La variable de la barre le reçoit quand on le choisit'}, et le script de la vue ${coded(page) ? 'le reçoit quand on le choisit' : 'aussi'} (l'événement « filaire-menu »). Chaque nom ne sert qu'une fois dans la barre.`,
    leads: leadsOf(page, screensOf(page.model).length > 0),
    led: true,
    reacts: coded(page) ? (article) => [
      partLine(page.project, key, article.id, 'vi-menu-constant'),
      articleFunction({ project: page.project, article, id: key, who: () => key, key: 'vi-menu-on', call: (name) => editEntry(host, key, { on: name }) }),
    ] : null,
  });
  // Sa variable : un texte, en commande — ou qui peut l'être, quand la vue choisit son rôle.
  const fit = vars.filter((v) => saysArticle(v) && (v.role === 'control' || roleChosen(v)));
  const said = typeof it.item.var === 'string' ? it.item.var : '';
  const bound = variableOf(fit, said);
  const other = bound ? null : variableOf(vars, said);
  const choices = [['', '(aucune)'], ...fit.map((v) => [v.id, saidOfVariable(page, v)])];
  if (said && !bound) {
    choices.push([said, `« ${said} » (${!other ? 'absente du VI principal' + (hasGlobals(page) ? ' et des variables globales' : '') : saysArticle(other) ? 'un indicateur' : 'pas un texte'})`]);
  }
  const idle = bound && bound.role !== 'control';
  const read = 'Le diagramme y lit ce nom, puis la vide pour attendre le choix suivant ; ou une structure d\'événements reçoit chaque choix.';
  const told = !bound
    ? `Une variable de texte du VI principal, ou une variable globale : elle reçoit le nom de l'article qu'on choisit. Il la faut en commande. ${read}`
    : `Elle reçoit le nom de l'article qu'on choisit${clicked ? ` : « ${clicked} » pour celui-ci` : ''}. ${read}`;
  return [
    ...fields,
    ...dockFields(host, key, it.item,
      'Le bord où la barre se colle : celui de la fenêtre, ou de l\'intérieur du conteneur où elle est posée. Couchée en haut ou en bas, debout sur un côté ; ses menus se déroulent vers l\'intérieur. '
      + 'Collée, elle suit la taille de ce qui la tient. Plusieurs barres collées se partagent les bords dans l\'ordre du dessin : celle de derrière prend tout son bord, '
      + 'les suivantes ce qui reste (« Derrière », « Devant »).'),
    coded(page) ? null : valued || field('Variable', select('vi-menu-var', bound ? bound.id : said, choices, (v) => bindMenu(page, key, v)), told),
    idle ? remark('vi-menu-idle', `« ${bound.name} » est un indicateur`, 'La barre ne peut pas la régler, et le projet ne se construit pas : faites-en une commande.', { warn: true }) : null,
    idle ? roleField('vi-menu-role', page, bound) : null,
  ];
}

// Le rôle de la variable qui dit l'écran ou l'onglet montré, ou qui reçoit l'article choisi, quand c'est la vue qui le choisit.
const roleField = (key, page, v) => field('Rôle', select(key, v.role === 'control' ? 'control' : 'indicator', [['indicator', 'Indicateur'], ['control', 'Commande']], (role) => setScreenRole(page, v, role)),
  `Indicateur : seul le diagramme l'écrit. Commande : la fenêtre la règle aussi. Une variable ${isGlobal(v) ? 'globale' : 'locale'} a le même rôle dans toute la vue.`);

// Le rôle d'un élément sans variable est le sien ; celui d'une variable locale vaut pour tous les éléments qui la
// montrent, et pour « vars » : le cœur refuse qu'elle soit commande ici et indicateur là.
function setRole(page, it, role) {
  const fields = fieldsOf(page);
  changeView(page, (m) => {
    const same = (said) => !it.loose && (said === it.v.id || said === it.v.name);
    for (const item of m.items || []) {
      if (isDecor(item.kind) || (it.loose ? item.id !== it.key : !same(item.var))) continue;
      item.role = role;
      const forms = it.loose ? (role === 'control' ? CONTROLS : INDICATORS).map(([kind]) => kind) : formsFor(it.type, role === 'control', fields).map(([id]) => id);
      if (!forms.includes(item.kind)) {
        item.kind = forms[0];
        delete item.w;
        delete item.h;
      }
    }
    for (const line of m.vars || []) {
      if (same(line.var)) line.role = role;
    }
  });
}
