// designer.js — l'éditeur de la vue web d'un projet (« UI designer ») : sa palette, son canevas, et la fiche de ce qu'on y
// choisit.
//
// L'onglet « Vue web » montre le modèle de la vue (ihm/<vue>/vue.ihm.json) : à gauche, les variables du VI principal,
// les variables globales du projet et les éléments qu'on peut poser ; au milieu, la fenêtre du programme, où ils se posent, se déplacent et se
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
// ce qui est sur tous ; leurs onglets sont au-dessus de la fenêtre, et « + » en ajoute un (« Les écrans », plus bas).
//
// Un panneau, des onglets contiennent d'autres éléments : on les y dépose, et ils se déplacent, se copient et se
// suppriment avec eux. D'onglets, le canevas montre le contenu d'un seul : celui qu'on clique (« Les conteneurs »).
//
// Une barre de menus se colle à un bord de la fenêtre, ou de l'intérieur du conteneur qui la tient, et y reste quand
// leur taille change. Sa fiche règle ses menus et leurs articles, un à la fois ; le canevas déroule le menu qu'on règle
// (« Les barres de menus »).
//
// Ce que la page garde d'un onglet à l'autre est dans son objet (store.js, ViewPage) : son modèle, ses éléments choisis,
// son zoom, le sous-onglet montré, l'écran dessiné, l'onglet montré de chacun de ses éléments « onglets », l'entrée
// réglée de chacune de ses barres de menus, ses textes.

import { h, s, put, snap, clamp, clone, scopeGlyph } from './util.js';
import {
  S, on, emit, proj, docs, activePage, projectInfo, projectType, reportError, reveal, viewLoaded, reloadView, changeView as changeModel, undoView, saveView, closeTabs,
  viewText, reloadViewText, viewTextEdited, viewTextWritten, openVi, typeNatures,
} from './store.js';
import { api } from './api.js';
import { field, textInput, select, typeFields, arrangeButtons } from './fields.js';
import { showMenu, toast, askConfirm, askForm } from './dialogs.js';
import { attachEditor, renderProblems, closeEditorPopups } from './editor.js';
import { webLanguage, cssRehomed, cssLoads } from './weblang.js';
import { helpButton } from './help.js';
import { GRID, rectOf, initialOf, placeOn, originOn, innerOn, holderUnder, withHeld, outermostOf } from './sheet.js';
import { ACTIONS, WHENS, isLatch, isPlot, isKey, hasScale, defaultPlot, onPanel, actionOf, actionsFor } from './elements.js';
import { extraFields, formHas, lookFields, labelFields, plainOnDesktop } from './elementfields.js';
import { isSignal } from './plot.js';
import { splitType, isIntBase, isFloatBase, isEnum, isCluster, isDict, isConcrete, typeLabel, typeAbbr, typeClass, defaultValue } from './types.js';
import {
  FORMS, DECORS, isDecor, viewItems, drawView, roleIn, roleChosen, namesGlobal, variableOf, formsFor, nameOf, moreChoices, moreOf, sizeOf, tabRank, movesScreen, screensOf,
  screenTo, holds, holdersOf, pagesOf, pageIn, sideOf, HOLD_DEPTH, onEveryScreen, decorBinds, MENU_LINES, menusOf, unfolds, menuTitle, dockOf, lyingDock, menuThickness,
  dockedRect, isDocked, eachBarRoom, innerBox, unfoldIn,
} from './viewsheet.js';
import { buildPreview, showPreview, hidePreview, restartPreview } from './preview.js';
import { KIT_MODULE, saidOf, pageOf } from './viewpage.js';
import { aligned, axisOf, sized, spread, stepOnGrid, readingOrder, arrangeGroups, arrangeItems } from './viewgeom.js';

let root = null;        // #page
let ui = null;          // ce qui est construit une fois : la barre, la palette, le canevas
let shown = null;       // la page montrée
let els = new Map();    // nom de l'élément -> { it, box, handle }
let drawn = '';         // ce qui était dessiné : rien n'est refait si rien n'a changé
let listed = '';        // de même pour la palette
let clip = [];          // ce que Ctrl+C a copié
let barred = '';        // ce que la barre montrait
let styled = '';        // ce que la feuille de style du canevas contenait
const images = new Map();   // « projet, fichier, taille » -> la promesse de l'adresse de l'image, lue par l'API
const urls = new Map();     // … -> cette adresse, une fois l'image lue

const DRAG = 'application/x-filaire-vue';
const ZOOMS = [['0.5', '50 %'], ['0.75', '75 %'], ['1', '100 %'], ['1.5', '150 %'], ['2', '200 %']];
// Ce que la palette propose : [forme, rôle] ; un élément posé d'ici n'est lié à rien, et se lie ensuite.
const CONTROLS = [['button', 'control'], ['lit', 'control'], ['switch', 'control'], ['rocker', 'control'], ['toggle', 'control'], ['check', 'control'], ['field', 'control'],
  ['slider', 'control'], ['knob', 'control'], ['text', 'control']];
const INDICATORS = [['led', 'indicator'], ['field', 'indicator'], ['big', 'indicator'], ['bar', 'indicator'], ['gauge', 'indicator'], ['tank', 'indicator'], ['thermo', 'indicator'],
  ['text', 'indicator'], ['list', 'indicator'], ['chart', 'indicator'], ['graph', 'indicator'], ['xy', 'indicator']];
// Le début du nom d'un élément neuf : « bouton1 », « graphe2 »… C'est aussi son identifiant dans la page (« #bouton1 »).
// Des onglets sont un « classeur » : « onglets » est déjà le nom d'une barre d'écrans.
const NAMES = {
  button: 'bouton', switch: 'interrupteur', check: 'case', led: 'voyant', field: 'champ', slider: 'glissiere', bar: 'barre', select: 'choix', text: 'texte',
  list: 'liste', group: 'groupe', chart: 'graphe', graph: 'graphe', xy: 'graphe', label: 'libelle', frame: 'cadre', image: 'image', html: 'bloc',
  nav: 'onglets', goto: 'aller', rocker: 'bascule', toggle: 'levier', lit: 'bouton', knob: 'rotatif', gauge: 'cadran', tank: 'reservoir', thermo: 'thermometre',
  big: 'afficheur', panel: 'panneau', tabs: 'classeur', menu: 'menus',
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
const windowOf = (page) => {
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
const holderAt = (clientX, clientY, skip) => holderUnder(ui.sheet, els, clientX, clientY, skip);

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

// Celles que la vue peut montrer : les entrées, les sorties et les variables locales du VI principal, dans l'ordre où il
// les déclare, puis les variables globales du projet (« scope: 'global' »), dans le leur.
// Le document du VI fait foi s'il est ouvert, enregistré ou non ; sinon, son fichier. Leur type est celui que l'analyse
// a résolu ; leur rôle, celui que la vue leur donne (roleIn). Une globale dont l'identifiant est aussi celui d'une variable
// du VI principal n'y est pas : la fenêtre ne les distinguerait pas, et le cœur refuse de la lier.
function variablesOf(page) {
  const main = projectInfo(page.project)?.main;
  const doc = docs().find((d) => d.project === page.project && !d.cls && d.name === main);
  const analysed = proj(page.project).analysis?.vis?.[main]?.vars || {};
  const declared = doc ? doc.variables : page.declared;
  const list = [];
  for (const v of declared) {
    if (!['in', 'out', 'inout', 'local'].includes(v.scope)) continue;
    const type = analysed[v.id]?.type || v.type;
    if (!onPanel(type)) continue;
    const item = { id: v.id, name: v.name, scope: v.scope, type, default: v.default, base: v.base };
    item.role = roleIn(page.model, item);
    list.push(item);
  }
  for (const g of projectInfo(page.project)?.globals || []) {
    if (!onPanel(g.type) || declared.some((v) => v.id === g.id)) continue;
    const item = { id: g.id, name: g.name, scope: 'global', type: g.type, default: g.default, base: g.base };
    if (g.const) item.const = true;
    item.role = roleIn(page.model, item);
    list.push(item);
  }
  return list;
}

const isGlobal = (v) => v.scope === 'global';
// Le projet a des variables globales : ce que l'éditeur dit d'une variable introuvable parle alors d'elles aussi.
const hasGlobals = (page) => (projectInfo(page.project)?.globals || []).length > 0;
const SCOPES = { in: 'entrée du VI', out: 'sortie du VI', inout: 'entrée et sortie du VI', local: 'variable locale', global: 'variable globale du projet' };
// Ce qu'est une variable, en un mot, dans la liste d'une fiche.
const scopeWord = (v) => (isGlobal(v) ? (v.const ? 'constante du projet' : 'globale') : v.scope === 'local' ? 'locale' : v.scope === 'out' ? 'sortie' : 'entrée');
// Le signe de sa portée, comme dans l'arbre et sur le diagramme ; une variable locale, qui n'en a pas, a un point.
const scopeSign = (scope) => (scope === 'local' ? s('svg', { class: 'glyph', viewBox: '-0.5 -0.5 12 12', width: 11, height: 11, 'aria-hidden': 'true' }, s('path', { d: 'M5.5 3a2.5 2.5 0 1 0 0.01 0z' }))
  : scopeGlyph(scope, 11));
// Celui d'une variable : une constante du projet a le sien.
const signOf = (v) => scopeSign(isGlobal(v) && v.const ? 'const' : v.scope);

// ------------------------------------------------------------------------------------------------------------------
// Modifier le modèle
// ------------------------------------------------------------------------------------------------------------------

// Les barres de menus du modèle, dans l'ordre du dessin, chacune avec sa pièce (eachBarRoom, sheet.js) : la fenêtre, ou
// l'intérieur du conteneur qui la tient, moins les barres collées d'avant elle. Deux barres se voient ensemble dans le
// même conteneur — sur le même onglet —, ou sur la fenêtre, sur le même écran ou l'une des deux sur tous. visit(barre,
// pièce) la range s'il y a lieu, et dit si elle y est collée.
function barRooms(model, visit) {
  const inside = insideOf(model);
  const byId = namedItems(model);
  const win = model.window || {};
  const holderOf = (bar) => byId.get(inside.get(bar.id));
  const whole = (bar) => {
    const holder = holderOf(bar);
    return holder ? innerBox(holder) : { w: win.w > 0 ? win.w : 640, h: win.h > 0 ? win.h : 480 };
  };
  const together = (a, b) => {
    const holder = holderOf(a);
    if (holder !== holderOf(b)) return false;
    if (holder) return holder.kind !== 'tabs' || pageIn(a, holder) === pageIn(b, holder);
    return !a.screen || !b.screen || a.screen === b.screen;
  };
  eachBarRoom((Array.isArray(model.items) ? model.items : []).filter((it) => it?.kind === 'menu' && typeof it.id === 'string'), whole, together, visit);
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

// Ce qui dit qu'on a déplacé une barre de menus, ou changé sa longueur : sa place, sa longueur, son bord.
const dockTold = (item) => JSON.stringify(lyingDock(dockOf(item)) ? [item.x, item.y, item.w, item.dock] : [item.x, item.y, item.h, item.dock]);
// L'épaisseur qu'une barre dit : sa hauteur couchée, sa largeur debout.
const thickOf = (item) => (lyingDock(dockOf(item)) ? item.h : item.w);

// Modifie le modèle de la vue : fn le change en place, et le geste s'annule (store.js). Tout geste du designer passe par
// ici. Une barre de menus collée à son bord y reste : quand sa pièce change — la fenêtre, un panneau, des onglets, leur
// barre de titre, leur bordure changent de taille ; une barre collée avant elle arrive, s'en va, épaissit —, elle en
// reprend la longueur, et suit le bord ; quand ses lettres changent de taille, son épaisseur d'office les suit ; quand
// elle change de conteneur — glissée dans un panneau, sortie sur la fenêtre —, elle se colle au même bord de celui où
// elle arrive. Celle que le geste déplace ou rallonge là où elle est n'est plus collée : elle garde ce qu'il lui donne.
function changeView(page, fn) {
  return changeModel(page, (m) => {
    const stuck = new Map();
    const before = insideOf(m);
    barRooms(m, (item, room) => {
      if (!isDocked(item, room)) return false;
      stuck.set(item, { told: dockTold(item), thick: thickOf(item), plain: thickOf(item) === menuThickness(item), holder: before.get(item.id) || '', page: item.page || '' });
      return true;
    });
    fn(m);
    if (!stuck.size) return;
    const after = insideOf(m);
    // Dans l'ordre du dessin : la pièce d'une barre dépend des barres d'avant elle, déjà remises à leur place.
    barRooms(m, (item, room) => {
      const was = stuck.get(item);
      const rehomed = was && ((after.get(item.id) || '') !== was.holder || (item.page || '') !== was.page);
      if (!was || (!rehomed && dockTold(item) !== was.told)) return isDocked(item, room);
      // Sa place recalculée ; elle n'est écrite que là où elle change : un geste qui ne change rien ne change pas le
      // modèle, pas même l'ordre de ses clés, et ne compte pas parmi ceux qu'on annule.
      const probe = { ...item };
      if (was.plain && thickOf(item) === was.thick) delete probe[lyingDock(dockOf(item)) ? 'h' : 'w'];
      const rect = dockedRect(probe, room);
      for (const side of ['x', 'y', 'w', 'h']) {
        if (item[side] !== rect[side]) item[side] = rect[side];
      }
      return true;
    });
  });
}

function freeName(model, kind, control) {
  const taken = new Set((model.items || []).map((it) => it.id));
  const stem = kind === 'field' && !control ? 'afficheur' : NAMES[kind] || 'element';
  for (let k = 1; ; k++) {
    if (!taken.has(stem + k)) return stem + k;
  }
}

// Ce que le canevas montre de la fenêtre du programme, en pixels du modèle : toute la fenêtre tant qu'il n'est pas à l'écran.
function visiblePart(page) {
  const win = windowOf(page);
  if (!ui || !ui.sheet.isConnected) return { x: 0, y: 0, w: win.w, h: win.h };
  const zoom = zoomOf(page);
  const sheet = ui.sheet.getBoundingClientRect();
  const view = ui.scroll.getBoundingClientRect();
  const x0 = clamp((view.left - sheet.left) / zoom, 0, win.w);
  const y0 = clamp((view.top - sheet.top) / zoom, 0, win.h);
  return { x: x0, y: y0, w: clamp((view.right - sheet.left) / zoom, 0, win.w) - x0, h: clamp((view.bottom - sheet.top) / zoom, 0, win.h) - y0 };
}

// Une place libre dans la fenêtre pour un élément de cette taille, de haut en bas puis de gauche à droite : d'abord dans
// ce que le canevas en montre, pour que l'élément posé se voie ; à défaut ailleurs ; à défaut, en cascade.
function freePlace(page, size) {
  const win = windowOf(page);
  const w = size.w || 150;
  const tall = size.h || 52;
  const taken = [...els.values()].filter((e) => e.box.parentNode === ui.sheet).map((e) => rectOf(e.box));
  const free = (x, y) => !taken.some((r) => x < r.x + r.w + GRID && x + w + GRID > r.x && y < r.y + r.h + GRID && y + tall + GRID > r.y);
  const search = (zone) => {
    const up = (v) => Math.max(2 * GRID, Math.ceil(v / GRID) * GRID);
    for (let x = up(zone.x); x + w <= zone.x + zone.w - GRID; x += 2 * GRID) {
      for (let y = up(zone.y); y + tall <= zone.y + zone.h - GRID; y += GRID) {
        if (free(x, y)) return { x, y };
      }
    }
    return null;
  };
  const k = itemsOf(page).length % 12;
  return search(visiblePart(page)) || search({ x: 0, y: 0, w: win.w, h: win.h }) || { x: 2 * GRID + k * GRID, y: 2 * GRID + k * GRID };
}

// Pose un élément : une forme de la palette ({ kind, role }), ou une variable ({ var }), qui arrive sous la forme qui lui
// convient. at : où, sur la feuille ; à défaut, à une place libre. into : le conteneur où il arrive (innerOf), s'il est
// lâché sur un panneau ou sur des onglets. L'élément posé est choisi.
function addItem(page, spec, at = null, into = null) {
  if (handWritten(page)) return;
  const fields = fieldsOf(page);
  let refused = false;
  changeView(page, (m) => {
    if (!Array.isArray(m.items)) m.items = [];
    let item;
    let probe;
    if (spec.var) {
      const v = variablesOf(page).find((x) => x.id === spec.var);
      if (!v) return;
      // Une variable locale ou globale que rien ne montre encore prend le rôle demandé (une variable qu'on vient de créer).
      const fresh = roleChosen(v) && !m.items.some((x) => !isDecor(x.kind) && variableOf([v], x.var)) && !(m.vars || []).some((x) => variableOf([v], x.var));
      const control = fresh && spec.role ? spec.role === 'control' : v.role === 'control';
      const kind = formsFor(v.type, control, fields)[0][0];
      item = { id: freeName(m, kind, control), kind, var: v.id };
      if (roleChosen(v) && control) item.role = 'control';
      probe = { type: v.type, control, style: kind, props: item };
    } else {
      if (!(spec.kind in FORMS) && !isDecor(spec.kind)) return;
      const control = spec.role === 'control';
      item = { id: freeName(m, spec.kind, control), kind: spec.kind };
      if (!isDecor(spec.kind)) item.role = control ? 'control' : 'indicator';
      if (spec.kind === 'label') item.text = 'Texte';
      if (spec.kind === 'html') item.html = '<p>Bloc de <b>HTML</b></p>';
      if (spec.kind === 'panel') item.text = 'Panneau';
      if (spec.kind === 'tabs') item.pages = [{ id: 'onglet1', title: 'Onglet 1' }, { id: 'onglet2', title: 'Onglet 2' }];
      if (spec.kind === 'menu') item.menus = [{ id: 'menu1', title: 'Menu 1', items: [{ id: 'article1', title: 'Article 1' }] }];
      if (spec.kind === 'goto') {
        // « Suivant », d'office ; sur le dernier écran, où il ne mènerait nulle part, « Précédent ».
        const list = screensOf(m);
        item.to = list.length > 1 && list[list.length - 1].id === screenOf(page) ? '-1' : '+1';
      }
      probe = viewItems([{ ...item, x: 0, y: 0 }], [], fields)[0];
    }
    // Dans le conteneur visé, sur l'onglet qu'on y voit ; sinon sur l'écran qu'on dessine — une barre d'écrans et une
    // barre de menus, elles, sont d'office sur tous.
    const screen = screenOf(page);
    if (into && at) {
      item.in = into.key;
      if (into.page) item.page = into.page;
    } else if (screen && !onEveryScreen(item.kind)) item.screen = screen;
    const size = probe ? sizeOf(probe) : { w: 150, h: 0 };
    const base = into && at ? into : { x: 0, y: 0 };
    const place = at ? { x: Math.max(0, snap(at.x - base.x - (size.w || 150) / 2, GRID)), y: Math.max(0, snap(at.y - base.y - 20, GRID)) } : freePlace(page, size);
    item.x = place.x;
    item.y = place.y;
    // Un conteneur arrive derrière ce qui est déjà là : il ne cache rien, et on y dépose ensuite ce qu'il doit contenir.
    if (holds(item.kind)) m.items.unshift(item);
    else m.items.push(item);
    if (!holdsAll(m)) {
      m.items = m.items.filter((x) => x !== item);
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
    const fresh = roleChosen(v) && !(m.items || []).some((x) => x !== item && !isDecor(x.kind) && variableOf([v], x.var))
      && !(m.vars || []).some((x) => variableOf([v], x.var));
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

const patchItem = (page, key, patch) => patchItems(page, [[key, patch]]);

// Règle plusieurs éléments d'un seul geste, qui s'annule d'un coup. patches : [[nom de l'élément, retouche]] ; dans une
// retouche, une valeur vide retire le réglage.
function patchItems(page, patches) {
  return changeView(page, (m) => {
    for (const [key, patch] of patches) {
      const item = (m.items || []).find((x) => x.id === key);
      if (!item) continue;
      for (const [k, v] of Object.entries(patch)) {
        if (v === null || v === undefined || v === '') delete item[k];
        else item[k] = v;
      }
    }
  });
}

// Retire des éléments, et ce qu'ils contiennent : supprimer un panneau supprime ce qui est posé dedans, et le dit.
function removeItems(page, keys) {
  const asked = new Set(keys);
  let more = 0;
  const done = changeView(page, (m) => {
    const gone = withContents(m, keys);
    more = [...gone].filter((id) => !asked.has(id)).length;
    m.items = (m.items || []).filter((it) => !gone.has(it.id));
    page.sel = new Set([...page.sel].filter((k) => !gone.has(k)));
  });
  if (done && more) toast(`${more > 1 ? `Les ${more} éléments posés dedans sont retirés` : 'L\'élément posé dedans est retiré'} aussi. Ctrl+Z rend le tout.`, 'info', 6000);
}

// Recopie des éléments sous des noms libres. Une copie posée dans un conteneur recopié avec elle le suit, sous son
// nouveau nom ; les autres (tops) disent encore ce que disait leur modèle. Rend { items, tops } : les copies, dans
// l'ordre, et celles qui ne sont dans aucune autre.
function copiesOf(m, sources, vars) {
  const names = new Map();
  const items = [];
  for (const src of sources) {
    const item = clone(src);
    // Son nom dit ce qu'il est : un champ qui se règle est un « champ », celui qui se lit un « afficheur ».
    const v = isDecor(item.kind) ? null : variableOf(vars, item.var);
    item.id = freeName({ items: [...(m.items || []), ...items] }, item.kind, v ? v.role === 'control' : item.role === 'control');
    names.set(src.id, item.id);
    items.push(item);
  }
  const tops = [];
  for (const item of items) {
    if (names.has(item.in)) item.in = names.get(item.in);
    else tops.push(item);
  }
  return { items, tops };
}

// Recopie des éléments, décalés, sous des noms libres ; les copies sont choisies. items : eux, et ce qu'ils
// contiennent (copied). Une copie reste dans le conteneur de son modèle s'il est sur le canevas, sur l'onglet qu'on y
// voit ; sinon elle arrive sur la fenêtre, sur l'écran qu'on dessine — sauf celle d'un élément qui est sur tous les
// écrans, qui le reste.
function pasteItems(page, items, shift = 2 * GRID) {
  if (!items.length || handWritten(page)) return;
  const vars = variablesOf(page);
  const screen = screenOf(page);
  let refused = false;
  changeView(page, (m) => {
    if (!Array.isArray(m.items)) m.items = [];
    const byId = namedItems(m);
    const { items: made, tops } = copiesOf(m, items, vars);
    for (const item of made) {
      if (!tops.includes(item)) {
        delete item.screen;   // dans une autre copie : il la suit
        continue;
      }
      const was = typeof item.in === 'string';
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
}

const chosenItems = (page) => itemsOf(page).filter((it) => page.sel.has(it.id));
// Ce qu'on copie : les éléments choisis, et ce qu'ils contiennent — sur tous leurs onglets.
function copied(page) {
  const all = withContents(page.model, [...page.sel]);
  return itemsOf(page).filter((it) => all.has(it.id));
}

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
      item.x = Math.max(0, Math.round(move.x));
      item.y = Math.max(0, Math.round(move.y));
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
// La hauteur d'un élément se règle quand il a sa poignée de coin (viewsheet.js) : un graphe, un cadran, un décor ; pas un
// champ ni un bouton, que « Même hauteur » laisse comme ils sont.
// Ce qu'on range est ce qui est choisi, hors ce qu'un conteneur choisi contient déjà : cela le suit. Les places se
// comparent sur la feuille, où que chacun soit posé — on aligne un élément d'un panneau sur un autre de la fenêtre —, et
// s'écrivent comptées du coin de ce qui le contient.
const takesHeight = (e) => !!e.box.querySelector(':scope > .face-grip.corner');
const chosenEls = (page) => outermost(page.model, [...page.sel]).map((k) => els.get(k)).filter(Boolean);
const chosenRects = (page, only = () => true) => chosenEls(page).filter(only).map((e) => ({ key: e.it.key, ...placeOf(e.box) }));
// Ce qui est choisi, pour les menus : combien, combien dont la hauteur se règle, et la fenêtre où en centrer un seul.
const chosenCount = (page) => {
  const chosen = chosenEls(page);
  // Un seul élément se centre : dans la fenêtre, ou dans le panneau, les onglets où il est posé (align).
  return { count: chosen.length, tall: chosen.filter(takesHeight).length, framed: true, held: chosen.length === 1 && chosen[0].box.parentNode !== ui.sheet };
};

function arrange(page, changes, write) {
  if (!changes.length) return;
  const origins = new Map(chosenEls(page).map((e) => [e.it.key, originOf(e.box)]));
  changeView(page, (m) => {
    for (const [key, value] of changes) {
      const item = m.items.find((x) => x.id === key);
      if (item) write(item, value, origins.get(key) || { x: 0, y: 0 });
    }
  });
}

// Aligne les éléments choisis sur un repère : un bord ou l'axe de ce qui les entoure. Un seul se centre dans ce qui le
// contient : la fenêtre, ou l'intérieur de son conteneur.
function align(page, side) {
  const win = windowOf(page);
  const alone = chosenEls(page).length === 1 ? chosenEls(page)[0].box.parentNode : null;
  const frame = alone && alone !== ui.sheet ? placeOf(alone) : { x: 0, y: 0, w: win.w, h: win.h };
  arrange(page, aligned(chosenRects(page), side, frame), (item, place, from) => { item[axisOf(side)] = Math.max(0, place - from[axisOf(side)]); });
}

// Répartit les éléments choisis, trois au moins : les deux du bout restent où ils sont, les autres se rangent entre eux,
// le même vide entre deux voisins.
function distribute(page, way) {
  const axis = way === 'v' ? 'y' : 'x';
  arrange(page, spread(chosenRects(page), way), (item, place, from) => { item[axis] = Math.max(0, place - from[axis]); });
}

// Donne aux éléments choisis, deux au moins, la largeur du plus large, ou la hauteur du plus haut — à ceux dont la
// hauteur se règle.
function resize(page, dim) {
  arrange(page, sized(chosenRects(page, dim === 'h' ? takesHeight : undefined), dim), (item, size) => { item[dim] = size; });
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
function freeScreen(model) {
  const taken = new Set(screensOf(model).map((x) => x.id));
  for (let k = taken.size + 1; ; k++) {
    if (!taken.has('ecran' + k)) return 'ecran' + k;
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
  changeView(page, (m) => {
    let list = screensOf(m);
    if (!list.length) {
      list = [{ id: 'ecran1', title: 'Écran 1' }];
      // Ce qui est posé dans un conteneur ne dit pas d'écran : il est sur celui de son conteneur.
      const inside = insideOf(m);
      for (const item of Array.isArray(m.items) ? m.items : []) {
        if (item && typeof item === 'object' && !onEveryScreen(item.kind) && !inside.has(item.id)) item.screen = 'ecran1';
      }
    }
    m.screens = list;
    const id = freeScreen(m);
    list.push({ id, title: `Écran ${id.slice(5)}` });
    page.screen = id;
    page.sel = new Set();
    page.tabbing = null;
  });
}

// Ce qui ne va pas dans le nom qu'on veut donner à un écran ; rien s'il convient. Le cœur admet ceux d'un élément
// (src/view.cpp, isItemName).
function screenNameProblem(page, id, name) {
  if (!NAME.test(name) || /^filaire/i.test(name)) return 'Un nom d\'écran : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire ».';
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
      if (!item || typeof item !== 'object') continue;
      if (item.screen === id) item.screen = name;
      if (item.kind === 'goto' && item.to === id) item.to = name;
      for (const menu of item.kind === 'menu' && Array.isArray(item.menus) ? item.menus : []) {
        if (!menu || typeof menu !== 'object') continue;
        if (menu.to === id) menu.to = name;
        for (const a of Array.isArray(menu.items) ? menu.items : []) {
          if (a && typeof a === 'object' && a.to === id) a.to = name;
        }
      }
    }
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
      })), 'Sans accent ni espace. Un bouton d\'écran y mène par ce nom, la feuille de style et le script de la vue le nomment, et une variable de texte le dit au diagramme.'),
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
    const copy = { id: freeScreen(m), title: `${list[k].title || list[k].id} (copie)` };
    list.splice(k + 1, 0, copy);
    if (!Array.isArray(m.items)) m.items = [];
    const sources = withContents(m, m.items.filter((it) => it && it.screen === id).map((it) => it.id));
    const made = copiesOf(m, m.items.filter((it) => it && sources.has(it.id)), vars);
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
// conteneur qu'on change d'écran.
function moveToScreen(page, keys, screen) {
  const moved = new Set(keys);
  changeView(page, (m) => {
    const inside = insideOf(m);
    for (const item of m.items || []) {
      if (!moved.has(item.id) || inside.has(item.id)) continue;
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
// L'ordre de tabulation
// ------------------------------------------------------------------------------------------------------------------

// Ce qui prend le clavier dans la fenêtre : une commande, un bloc de HTML (ses liens, ses champs), une barre ou un
// bouton d'écran, des onglets qui montrent leur barre, une barre de menus qui en a — son rang est celui de ses
// titres. C'est à eux qu'un rang se donne (« tab ») ; la touche Tab passe
// par les rangs, du plus petit au plus grand, puis par le reste, dans l'ordre du dessin (viewsheet.js, rankBox). Le rang
// d'onglets est celui des boutons de leur barre ; ce qu'ils contiennent a le sien.
// Dans une vue à plusieurs écrans, l'ordre se règle écran par écran, sur ce que le canevas montre : la fenêtre ne
// parcourt que ce qu'elle montre, et ce qui est sur tous les écrans a partout le même rang.
const stripped = (it) => it.decor === 'tabs' && sideOf(it.item) !== 'none' && pagesOf(it.item).length > 0;
const menued = (it) => it.decor === 'menu' && menusOf(it.item).length > 0;
const takesKeyboard = (it) => (it.decor ? it.decor === 'html' || movesScreen(it.decor) || stripped(it) || menued(it) : !!it.control);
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
// retourner au diagramme pour chaque valeur qu'elle doit montrer. Une variable n'existe dans un VI que par ses accès
// (doc.js, pruneVariables) : le sien est posé sur le diagramme, sous ce qui s'y trouve — une écriture pour un indicateur,
// une lecture pour une commande —, comme le fait la face-avant pour un graphe. Le VI, ouvert s'il ne l'était pas, reste
// à enregistrer.
async function newVariable(page) {
  if (handWritten(page)) return;
  try {
    const main = projectInfo(page.project)?.main;
    if (!main) throw new Error('Le projet n\'a pas de VI principal où créer une variable.');
    await openVi(page.project, main, false);
    const doc = docs().find((x) => x.project === page.project && !x.cls && x.name === main);
    if (!doc) return;
    const state = { name: doc.uniqueVariableName('variable'), type: 'f64', role: 'indicator' };
    const message = h('div', { class: 'field-error', role: 'alert' });
    const made = await askForm({
      title: 'Créer une variable',
      okLabel: 'Créer et poser',
      build: (refresh) => [
        h('p', { class: 'dialog-text' }, `Une variable locale du VI principal, « ${main} », montrée par un élément de la vue. Son accès est posé sur le diagramme du VI, sous le reste : `
          + 'une écriture pour un indicateur, une lecture pour une commande.'),
        field('Nom', textInput('nv-name', state.name, (value) => {
          state.name = value.trim();
        })),
        typeFields(state.type, typeNatures(page.project, state.type).natures, (type) => {
          state.type = type;
          refresh();
        }, typeNatures(page.project, state.type).items),
        field('Rôle dans la vue', select('nv-role', state.role, [['indicator', 'Indicateur'], ['control', 'Commande']], (value) => {
          state.role = value;
        }), 'Un indicateur : le diagramme l\'écrit, la fenêtre la montre. Une commande : la fenêtre la règle, le diagramme la lit.'),
        message,
      ],
      submit: () => {
        const name = (document.querySelector('.dialog [data-key="nv-name"]')?.value ?? state.name).trim();
        const problem = !name ? 'Saisissez un nom.'
          : doc.findVariable(name) ? `« ${name} » est déjà une variable du VI principal${doc.findVariable(name).scope === 'global' ? ', ou du projet' : ''} : elle est dans la palette.`
            : !isConcrete(state.type) || !onPanel(state.type) ? `Ce type (${typeLabel(state.type)}) ne se montre pas sur une IHM.` : '';
        if (problem) {
          message.textContent = problem;
          return undefined;
        }
        return { ...state, name };
      },
    });
    if (!made || !S.tabs.includes(doc) || !S.tabs.includes(page) || handWritten(page)) return;
    const control = made.role === 'control';
    let created = null;
    doc.change(() => {
      created = doc.addVariable({ name: made.name, type: made.type, scope: 'local', default: defaultValue(made.type) });
      const low = doc.nodes.reduce((y, n) => Math.max(y, n.y + (n.h || 60)), 0);
      const leftmost = doc.nodes.reduce((x, n) => Math.min(x, n.x), Infinity);
      doc.addNode('var', snap(Number.isFinite(leftmost) ? leftmost : 60, GRID), snap(low + 40, GRID), { var: created.id, access: control ? 'read' : 'write' });
    });
    addItem(page, { var: created.id, role: made.role });
    toast(`« ${made.name} » est créée dans le VI principal, « ${main} », qui reste à enregistrer. ${control ? 'Sa lecture' : 'Son écriture'} est posée sur son diagramme, sous le reste : `
      + (control ? 'reliez-la à ce qui s\'en sert.' : 'reliez-y ce qu\'elle doit montrer.'), 'info', 9000);
  } catch (err) {
    reportError(err);
  }
}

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
    const seen = new Set(m.items.filter((it) => !isDecor(it.kind)).map((it) => variableOf(vars, it.var)?.id).filter(Boolean));
    const bottom = (control) => Math.max(0, ...[...els.values()].filter((e) => e.box.parentNode === ui.sheet).map((e) => rectOf(e.box))
      .filter((r) => (r.x < win.w / 2) === control).map((r) => r.y + r.h));
    const next = { true: snap(bottom(true) + 2 * GRID, GRID), false: snap(bottom(false) + 2 * GRID, GRID) };
    const made = [];
    for (const v of vars) {
      if (v.scope === 'local' || isGlobal(v) || seen.has(v.id)) continue;
      const control = v.role === 'control';
      const kind = formsFor(v.type, control, fields)[0][0];
      const item = { id: freeName(m, kind, control), kind, var: v.id };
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

// Le nom d'un élément, tel que le cœur l'admet (src/view.cpp, isItemName).
const NAME = /^[A-Za-z][A-Za-z0-9_-]{0,39}$/;

function renameItem(page, key, wanted) {
  const name = wanted.trim();
  if (name === key) return;
  const problem = !NAME.test(name) || /^filaire/i.test(name) ? 'Un nom d\'élément : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire ».'
    : itemsOf(page).some((it) => it.id === name) ? `Un autre élément porte déjà le nom « ${name} ».` : '';
  if (problem) {
    toast(problem, 'error');
    emit('selection');   // le champ reprend le nom de l'élément
    return;
  }
  changeView(page, (m) => {
    const item = (m.items || []).find((x) => x.id === key);
    if (!item) return;
    item.id = name;
    // Ce qui est posé dedans le nomme (« in ») ; le canevas garde l'onglet qu'il en montrait.
    for (const other of m.items) {
      if (other.in === key) other.in = name;
    }
    if (page.pages.has(key)) page.pages.set(name, page.pages.get(key));
    page.pages.delete(key);
    if (page.menus.has(key)) page.menus.set(name, page.menus.get(key));
    page.menus.delete(key);
    page.sel = new Set([...page.sel].map((k) => (k === key ? name : k)));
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
function freeTab(item) {
  const taken = new Set(pagesOf(item).map((p) => p.id));
  for (let k = taken.size + 1; ; k++) {
    if (!taken.has('onglet' + k)) return 'onglet' + k;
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
    const id = freeTab(item);
    if (list.length) stayFirst(m, key, id, list[0].id);
    list.push({ id, title: `Onglet ${id.slice(6)}` });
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
  if (!pages.some((p) => p.id === id)) return;
  const name = 'id' in patch ? String(patch.id).trim() : id;
  const problem = !NAME.test(name) || /^filaire/i.test(name) ? 'Un nom d\'onglet : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire ».'
    : name !== id && pages.some((p) => p.id === name) ? `Un autre onglet porte déjà le nom « ${name} ».` : '';
  if (problem) {
    toast(problem, 'error');
    emit('selection');   // le champ reprend le nom de l'onglet
    return;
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

// Une barre de menus dit ses menus (« menus » : un nom et un titre chacun) et chaque menu ses lignes (« items » : des
// articles, de même, et des séparateurs), dans l'ordre (sheet.js, « Une barre de menus »). Chaque nom ne sert qu'une fois
// dans la barre : c'est celui que reçoit sa variable. Ici, une entrée — un menu, un article, un séparateur — se désigne
// par son rang : « 2 » pour le troisième menu, « 2.0 » pour sa première ligne. La fiche en règle une à la fois
// (page.menus) ; tant que la barre est seule choisie, le canevas déroule le menu de cette entrée, et un clic y en
// choisit une autre.

// Les entrées d'une barre, à plat, dans l'ordre : { at, menu (son rang), line (celui de sa ligne ; -1 : le menu), entry }.
function entriesOf(item) {
  const out = [];
  menusOf(item).forEach((menu, k) => {
    out.push({ at: String(k), menu: k, line: -1, entry: menu });
    menu.items.forEach((a, j) => out.push({ at: `${k}.${j}`, menu: k, line: j, entry: a }));
  });
  return out;
}

// L'entrée que la fiche règle : celle qu'on a choisie, tant que la barre l'a ; sinon son premier menu. Rien : elle est vide.
function shownEntryOf(page, item) {
  const all = entriesOf(item);
  return all.find((x) => x.at === page.menus.get(item.id)) || all[0] || null;
}

// Choisit l'entrée que la fiche règle : le canevas déroule son menu.
function showEntry(page, key, at) {
  if (page.menus.get(key) === at) return;
  page.menus.set(key, at);
  paintSelection();
  emit('selection');
}

// L'entrée d'une barre de menus sous un point de la fenêtre du navigateur : le rang d'un titre, ou d'une ligne de la
// liste déroulée ; rien : le point n'est sur aucune. Par les places, et non par la cible du geste : un titre, un
// article grisé ne reçoit pas la souris.
function entryAt(box, x, y) {
  const bar = box.querySelector(':scope > .fd-menu');
  if (!bar) return '';
  const hit = (node) => {
    const r = node.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && x >= r.left && x < r.right && y >= r.top && y < r.bottom;
  };
  const titles = [...bar.querySelectorAll(':scope > .fd-menu-title')];
  const list = bar.querySelector(':scope > .fd-menu-list.open');
  if (list && hit(list)) {
    const k = titles.findIndex((t) => t.dataset.menu === list.dataset.menu);
    const j = [...list.children].findIndex(hit);
    return k < 0 ? '' : j < 0 ? String(k) : `${k}.${j}`;
  }
  const k = titles.findIndex(hit);
  return k < 0 ? '' : String(k);
}

// Le premier nom libre dans une barre, parmi ses menus et leurs articles : « menu3 », « article5 ».
function freeEntry(list, stem) {
  const taken = new Set(list.flatMap((menu) => [menu.id, ...menu.items.filter((a) => !a.sep).map((a) => a.id)]));
  for (let k = 1; ; k++) {
    if (!taken.has(stem + k)) return stem + k;
  }
}

// Une barre a-t-elle toutes les lignes que le cœur admet (kMaxMenuLines, src/view.cpp) ? Et ce qu'on en dit.
const menuFull = (list) => list.reduce((n, menu) => n + 1 + menu.items.length, 0) >= MENU_LINES;
const MENU_FULL = `Une barre de menus a ${MENU_LINES} lignes au plus : ses menus, leurs articles et leurs séparateurs.`;

// Change les menus d'une barre, d'un geste qui s'annule. fn(list, now) reçoit ses menus (menusOf : ce que le cœur en
// garde) et l'entrée que la fiche règle, les change en place, et rend le rang de l'entrée à régler ensuite — rien : il
// n'y avait rien à faire, et rien n'a changé.
function editMenus(page, key, fn) {
  return changeView(page, (m) => {
    const item = (m.items || []).find((x) => x.id === key);
    if (item?.kind !== 'menu') return;
    const list = menusOf(item);
    const next = fn(list, shownEntryOf(page, item));
    if (next === undefined) return;
    for (const menu of list) {
      if (!menu.items.length) delete menu.items;
    }
    if (list.length) item.menus = list;
    else delete item.menus;
    page.menus.set(key, next);
  });
}

// Ajoute un menu, après celui qu'on règle, et le règle. Sans article, c'en est un lui-même : on le clique.
function addMenu(page, key) {
  let full = false;
  editMenus(page, key, (list, now) => {
    full = menuFull(list);
    if (full) return undefined;
    const id = freeEntry(list, 'menu');
    const k = now ? now.menu + 1 : list.length;
    list.splice(k, 0, { id, title: `Menu ${id.slice(4)}`, items: [] });
    return String(k);
  });
  if (full) toast(MENU_FULL, 'error');
}

// Ajoute un article — ou un séparateur — au menu qu'on règle : après la ligne qu'on règle, sinon à la fin. Et le règle.
function addArticle(page, key, sep = false) {
  let full = false;
  editMenus(page, key, (list, now) => {
    if (!now) return undefined;
    full = menuFull(list);
    if (full) return undefined;
    const rows = list[now.menu].items;
    const j = now.line < 0 ? rows.length : now.line + 1;
    const id = sep ? '' : freeEntry(list, 'article');
    rows.splice(j, 0, sep ? { sep: true } : { id, title: `Article ${id.slice(7)}` });
    return `${now.menu}.${j}`;
  });
  if (full) toast(MENU_FULL, 'error');
}

// Change l'entrée qu'on règle : son titre, son nom, son état, l'écran où elle mène ({ title, id, dimmed, to }). Un nom
// qui ne convient pas est refusé, et dit pourquoi (le cœur admet ceux d'un élément : src/view.cpp, isItemName).
function editEntry(page, key, patch) {
  const item = namedItems(page.model).get(key);
  const now = item?.kind === 'menu' ? shownEntryOf(page, item) : null;
  if (!now || now.entry.sep) return;
  if ('id' in patch) {
    const name = String(patch.id).trim();
    const taken = entriesOf(item).some((x) => x.at !== now.at && !x.entry.sep && x.entry.id === name);
    const problem = !NAME.test(name) || /^filaire/i.test(name)
      ? `Un nom ${now.line < 0 ? 'de menu' : 'd\'article'} : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire ».`
      : taken ? `Dans cette barre, un autre menu ou un autre article porte déjà le nom « ${name} ».` : '';
    if (problem) {
      toast(problem, 'error');
      emit('selection');   // le champ reprend le nom de l'entrée
      return;
    }
  }
  editMenus(page, key, (list, at) => {
    const entry = at.line < 0 ? list[at.menu] : list[at.menu].items[at.line];
    if ('title' in patch) {
      if (String(patch.title).trim()) entry.title = String(patch.title).trim();
      else delete entry.title;
    }
    if ('id' in patch) entry.id = String(patch.id).trim();
    if ('dimmed' in patch) {
      if (patch.dimmed) entry.dimmed = true;
      else delete entry.dimmed;
    }
    if ('to' in patch) {
      if (patch.to) entry.to = patch.to;
      else delete entry.to;
    }
    return at.at;
  });
}

// Déplace l'entrée qu'on règle d'un rang : un menu parmi les menus, une ligne dans son menu.
function moveEntry(page, key, by) {
  editMenus(page, key, (list, now) => {
    if (!now) return undefined;
    const rows = now.line < 0 ? list : list[now.menu].items;
    const k = now.line < 0 ? now.menu : now.line;
    if (k + by < 0 || k + by >= rows.length) return undefined;
    rows.splice(k + by, 0, ...rows.splice(k, 1));
    return now.line < 0 ? String(k + by) : `${now.menu}.${k + by}`;
  });
}

// Retire l'entrée qu'on règle : un menu, avec ses articles ; ou une ligne. La fiche règle ensuite sa voisine.
function removeEntry(page, key) {
  editMenus(page, key, (list, now) => {
    if (!now) return undefined;
    if (now.line < 0) {
      list.splice(now.menu, 1);
      return String(Math.max(0, Math.min(now.menu, list.length - 1)));
    }
    const rows = list[now.menu].items;
    rows.splice(now.line, 1);
    return rows.length ? `${now.menu}.${Math.min(now.line, rows.length - 1)}` : String(now.menu);
  });
}

// Colle une barre de menus à un bord de ce qui la tient : elle en prend toute la longueur. D'un bord à celui d'en face,
// elle garde l'épaisseur qu'on lui a donnée ; couchée puis debout, ou l'inverse, elle prend celle d'office.
function setDock(page, key, side) {
  changeView(page, (m) => {
    const item = (m.items || []).find((x) => x.id === key);
    if (item?.kind !== 'menu') return;
    const was = dockOf(item);
    const thick = thickOf(item);
    const own = thick > 0 && thick !== menuThickness(item, was) && lyingDock(was) === lyingDock(side);
    if (side === 'top') delete item.dock;
    else item.dock = side;
    delete item.w;
    delete item.h;
    if (own) item[lyingDock(side) ? 'h' : 'w'] = thick;
    Object.assign(item, dockedRect(item, roomOf(m, item)));
  });
}

// Les variables qui peuvent recevoir le nom d'un article de menu : un texte (comme le cœur : viewLinks, src/view.cpp).
const saysArticle = (v) => v.type === 'string';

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
    if (!v || !roleChosen(v) || v.role === 'control') return;
    const named = (said) => said === v.id || said === v.name;
    const told = (m.items || []).some((x) => !isDecor(x.kind) && named(x.var)) || (Array.isArray(m.vars) ? m.vars : []).some((x) => x && named(x.var));
    if (!told) m.vars = [...(Array.isArray(m.vars) ? m.vars : []), { var: v.id, role: 'control' }];
  });
}

function setWindow(page, patch) {
  changeView(page, (m) => {
    const w = { ...(m.window || {}) };
    for (const [k, v] of Object.entries(patch)) {
      if (v === null || v === undefined || v === '') delete w[k];
      else w[k] = v;
    }
    m.window = w;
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
        const res = await api.addViewFile(page.project, plainName(file.name), await file.arrayBuffer());
        await reloadView(page, true);
        done(res.name);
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

async function importImage(page, key = null, at = null) {
  const name = await pickImage(page);
  if (!name) return;
  if (key) {
    patchItem(page, key, { src: name });
    return;
  }
  changeView(page, (m) => {
    if (!Array.isArray(m.items)) m.items = [];
    const item = { id: freeName(m, 'image'), kind: 'image', src: name };
    const place = at ? { x: Math.max(0, snap(at.x, GRID)), y: Math.max(0, snap(at.y, GRID)) } : freePlace(page, { w: 120, h: 80 });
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

const TREE_ROOT = '.filaire-racine';   // la racine de l'arbre : ce que « :root » désigne dans la page du programme
let pageSheets = null;                 // style.css et vue.css, pour l'arbre

// « :root » ne désigne que la racine du document : dans une feuille de l'arbre, c'est la sienne.
function rerooted(sheet) {
  const walk = (rules) => {
    for (const rule of rules) {
      if (typeof rule.selectorText === 'string' && rule.selectorText.includes(':root')) rule.selectorText = rule.selectorText.replaceAll(':root', TREE_ROOT);
      if (rule.cssRules?.length) walk(rule.cssRules);
    }
  };
  walk(sheet.cssRules);
  return sheet;
}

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

// Les feuilles de la page du programme, d'après celles de l'éditeur : ce sont les mêmes fichiers.
function sheetsOfPage() {
  pageSheets ||= ['style.css', 'vue.css'].map((name) => {
    const from = [...document.styleSheets].find((x) => x.href && new URL(x.href).pathname.endsWith('/' + name));
    const sheet = new CSSStyleSheet();
    sheet.replaceSync(from ? [...from.cssRules].map((rule) => rule.cssText).join('\n') : '');
    return rerooted(sheet);
  });
  return pageSheets;
}

// Le thème que la vue donne à la fenêtre du programme, tel qu'il se verrait sur cette machine.
const themeOf = (page) => {
  const said = page.model.window?.theme;
  return said === 'dark' || (said === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches) ? 'dark' : 'light';
};

// Un fichier du dossier de la vue, pour le canevas : l'API ne se lit qu'avec le jeton de la page, qu'une balise <img> ou
// une feuille de style ne savent pas donner. Chacun est lu une fois, et gardé tant qu'il ne change pas de taille.
// Rend { key, ready (la promesse de son adresse) } ; rien si le dossier ne l'a pas.
function fileOf(page, name) {
  const size = page.files.find((f) => f.path === name)?.size;
  if (size === undefined) return null;
  const key = JSON.stringify([page.project, name, size]);
  if (!images.has(key)) {
    images.set(key, api.viewFile(page.project, name).then((blob) => {
      const url = URL.createObjectURL(blob);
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
  if (!page) return [];
  const on = paneOf(page);
  return panesOf(page).map(([key, label]) => ({ label, checked: key === on, show: () => showPane(page, key) }));
}

// Pour le menu « Exécution » (menubar.js) : l'aperçu de la vue montrée — on y passe, ou il repart si on y est déjà.
// Rien, si l'onglet montré n'est pas celui d'une vue.
export function designerPreview() {
  const page = mine();
  if (!page) return null;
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
  const fields = fieldsOf(page);
  const bound = vars.filter((v) => (v.scope !== 'local' && !isGlobal(v)) || namesGlobal(page.model, v, isGlobal(v) ? own : []));
  return {
    elements: handWritten(page) ? [] : viewItems(itemsOf(page), vars, fields).map((it) => ({
      id: it.key,
      what: it.decor ? DECORS[it.decor] : it.loose ? 'élément sans variable' : `${nameOf(it.style, it.control)} de « ${it.v.name} »`,
    })),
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
    : entry.name === OWN_SCRIPT ? '// Le script de la vue. « filaire » y lit, règle et écoute les variables :\n// filaire.ecouter(\'nom\', (valeur) => { … });          Ctrl+Espace les propose' : '';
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

// Ce qu'est le texte montré, au-dessus de lui.
function textHead(page, entry) {
  const desk = desktop(page) && !handWritten(page);
  const away = 'La vue a une fenêtre de bureau, sans navigateur : ';
  const what = entry.name === OWN_STYLE ? (desk ? away + 'cette feuille de style ne s\'y applique pas, et le canevas ne l\'applique plus. Elle resservira si la vue reprend la fenêtre du navigateur.'
    : 'La page charge cette feuille une fois ses éléments dessinés. Le canevas l\'applique dès qu\'elle est écrite.')
    : entry.name === OWN_SCRIPT ? (desk ? away + 'ce script ne s\'y exécute pas. Il resservira si la vue reprend la fenêtre du navigateur.'
      : 'La page charge ce script après sa feuille de style. Il ne tourne pas dans l\'éditeur : « Exécuter » (F5) le montre à l\'œuvre.')
      : entry.name === page.model.page ? 'La page que le programme ouvre dans sa fenêtre.' : 'Un fichier du dossier de la vue, que le programme sert à sa page.';
  return [
    h('h1', {}, `${page.dir}/${entry.name}`),
    h('span', { class: 'fp-kind', dataset: { key: 'vd-text-kind' } }, (entry.present ? '' : 'Pas encore dans le dossier : l\'enregistrer le crée. ') + what),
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
  const bar = h('div', { class: 'vd-bar' });
  const side = h('div', { class: 'vd-side scroll' });
  // La fenêtre du programme, dans son arbre à part : la page de vue.html, et sa feuille, où les éléments se posent.
  const sheet = h('div', { class: 'face-sheet editing vd-sheet', id: 'filaire-feuille', tabindex: '0' });
  const top = h('html', { class: TREE_ROOT.slice(1), lang: 'fr', translate: 'no' }, h('body', { class: 'filaire-vue' }, h('div', { id: 'filaire-zone' }, sheet)));
  const host = h('div', { class: 'vd-page' });
  const tree = host.attachShadow({ mode: 'open' });
  const own = new CSSStyleSheet();
  tree.adoptedStyleSheets = [...sheetsOfPage(), own];
  tree.append(top);
  const grip = h('span', { class: 'face-zone-grip se vd-grip', title: 'Faire glisser pour changer la taille de la fenêtre' });
  const tag = h('div', { class: 'vd-tag' });
  const win = h('div', { class: 'vd-window' }, host, grip);
  const note = h('div', { class: 'vd-hand' });
  // Les écrans de la vue : leurs onglets, au-dessus de la fenêtre, dans la marge du canevas — rien ne s'en déplace.
  const screens = h('div', { class: 'vd-screens', role: 'tablist', 'aria-label': 'Les écrans de la vue' });
  const stage = h('div', { class: 'vd-stage' }, screens, win, tag);
  const scroll = h('div', { class: 'vd-scroll' }, stage, note);
  const code = h('div', { class: 'vd-code', hidden: true });
  // L'aperçu : ce qu'il lui faut savoir d'une vue lui est donné d'ici.
  const preview = buildPreview({ variables: variablesOf, fields: fieldsOf, ranges: rangesOf });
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
  return { root: h('div', { class: 'vd' }, bar, side, scroll, code, preview), bar, side, scroll, stage, win, sheet, tag, note, code, preview, top, own, screens };
}

// Entre quoi varie un nombre que la vue montre, pour l'aperçu : les bornes du premier élément qui le montre et qui en a
// (une glissière, une barre ; l'axe d'un graphe). identifiant de la variable -> [bas, haut].
function rangesOf(page) {
  const ranges = new Map();
  if (handWritten(page)) return ranges;
  for (const it of viewItems(itemsOf(page), variablesOf(page), fieldsOf(page))) {
    if (it.decor || it.loose || ranges.has(it.v.id)) continue;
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
    listed = '';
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
  if (root.firstChild !== ui.root || root.childNodes.length !== 1) {
    root.replaceChildren(ui.root);
    drawn = '';
    listed = '';
    barred = '';
  }
  if (shown !== page) {
    drawn = '';
    listed = '';
    barred = '';
  }
  shown = page;
  // La feuille de style d'une vue dessinée : lue avec elle, pour que le canevas l'applique.
  if (!handWritten(page)) viewText(page, OWN_STYLE);
  const pane = paneOf(page);
  ui.root.classList.toggle('texted', pane !== 'draw');
  ui.side.hidden = pane !== 'draw';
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
  renderPalette();
  renderCanvas(force);
  if (target) {
    els.get(target)?.box.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    emit('selection');
  }
}

function renderBar() {
  const page = shown;
  const hand = handWritten(page);
  const count = page.sel.size;
  const pane = paneOf(page);
  const panes = panesOf(page);
  const unsaved = (key) => {
    const entry = page.texts.get(key);
    return key === 'draw' ? page.unsaved : !!entry?.loaded && entry.text !== entry.saved;
  };
  // Elle n'est refaite que si ce qu'elle montre a changé : une frappe dans un texte ne la touche pas.
  const signature = JSON.stringify([page.project, hand, pane, panes, panes.map(([key]) => unsaved(key)), page.dirty, count, zoomOf(page), page.dir, !!page.tabbing]);
  if (signature === barred) return;
  barred = signature;
  const button = (key, label, title, action, off = false) => h('button', { type: 'button', class: 'tb', dataset: { key }, title, disabled: off ? true : null, onclick: action }, label);
  const tabs = h('div', { class: 'seg vd-tabs', role: 'tablist', 'aria-label': 'Ce que l\'onglet montre de la vue' }, panes.map(([key, label, title]) => h('button', {
    type: 'button', class: 'tb' + (key === pane ? ' on' : ''), role: 'tab', 'aria-selected': key === pane ? 'true' : 'false', title, dataset: { key: 'vd-tab', pane: key },
    onclick: () => showPane(page, key),
  }, label, unsaved(key) ? h('span', { class: 'dot-dirty', title: 'Modifications non enregistrées' }) : null)));
  // Les sous-onglets d'abord : ils disent ce que tout le reste de l'onglet montre.
  ui.bar.replaceChildren(
    tabs,
    button('vd-save', 'Enregistrer', 'Enregistrer la vue (Ctrl+S) : son modèle, sa feuille de style, son script ; elle l\'est aussi avant chaque compilation',
      () => saveView(page).catch(reportError), !page.dirty),
    ...(pane !== 'draw' ? [h('span', { class: 'vd-grow' })] : [
      h('span', { class: 'vd-sep' }),
      button('vd-all', 'Poser les E/S', 'Poser les entrées et les sorties : un élément pour chaque entrée et chaque sortie du VI principal que la vue ne montre pas encore',
        () => addAll(page), hand),
      button('vd-front', 'Devant', 'Mettre les éléments choisis devant les autres', () => reorder(page, [...page.sel], true), hand || !count),
      button('vd-back', 'Derrière', 'Mettre les éléments choisis derrière les autres', () => reorder(page, [...page.sel], false), hand || !count),
      button('vd-align', 'Aligner…', 'Aligner les éléments choisis (deux au moins), les répartir (trois au moins), leur donner la même taille ; un seul se centre dans la fenêtre, ou dans ce qui le contient',
        (e) => alignMenu(page, e.currentTarget), hand || !count),
      h('button', {
        type: 'button', class: 'tb' + (page.tabbing ? ' on' : ''), dataset: { key: 'vd-tab-order' }, 'aria-pressed': page.tabbing ? 'true' : 'false', disabled: hand ? true : null,
        title: 'L\'ordre de tabulation : cliquez les commandes dans l\'ordre où la touche Tab doit les parcourir dans la fenêtre ; Échap, ou ce bouton, pour finir',
        onclick: () => toggleTabbing(page),
      }, 'Tabulation'),
      h('span', { class: 'vd-grow' }),
      h('label', { class: 'tb-field', title: 'L\'échelle du canevas ; celle de la fenêtre du programme n\'en dépend pas' },
        h('span', {}, 'Zoom'),
        select('vd-zoom', String(zoomOf(page)), ZOOMS, (v) => {
          page.zoom = Number(v);
          render(true);
        })),
    ]),
    button('vd-folder', 'Dossier', `Ouvrir le dossier de la vue, ${page.dir} : ses images, sa feuille de style (perso.css), son script (perso.js)`,
      () => reveal('view', page.project).catch(reportError)),
    helpButton('vueweb', 'la vue web et son éditeur'));
}

function alignMenu(page, anchor) {
  const r = anchor.getBoundingClientRect();
  showMenu(r.left, r.bottom + 2, arrangeItems(chosenCount(page), arranging(page), 'vd'));
}

// Ce que les menus proposent pour l'ordre de tabulation.
const tabMenu = (page) => [
  { key: 'm-view-tab-click', label: 'Numéroter au clic', checked: !!page.tabbing, action: () => toggleTabbing(page) },
  { key: 'm-view-tab-place', label: 'D\'après la position des commandes', action: () => rankByPlace(page) },
  { key: 'm-view-tab-none', label: 'Comme le dessin (aucun rang)', disabled: !ranked(page), action: () => setRanks(page, new Map(), 'clear') },
];

// Une ligne de la palette : un clic pose l'élément à une place libre, le glisser le pose où on le lâche.
function palRow(spec, sym, name, title, cls = '', badge = null) {
  const row = h('div', {
    class: 'pal-item vd-pal ' + cls, tabindex: '0', role: 'button', draggable: 'true', title,
    dataset: spec.var ? { var: spec.var } : { kind: spec.kind, role: spec.role || '' },
    onclick: () => shown && addItem(shown, spec),
    onkeydown: (e) => {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      e.preventDefault();
      if (shown) addItem(shown, spec);
    },
    ondragstart: (e) => {
      e.dataTransfer.setData(DRAG, JSON.stringify(spec));
      e.dataTransfer.effectAllowed = 'copy';
    },
  }, sym, h('span', { class: 'pal-name' }, name), badge);
  return row;
}

function renderPalette() {
  const page = shown;
  const hand = handWritten(page);
  const vars = variablesOf(page);
  const uses = new Map();
  for (const it of itemsOf(page)) {
    const v = isDecor(it.kind) ? null : variableOf(vars, it.var);
    if (v) uses.set(v.id, (uses.get(v.id) || 0) + 1);
  }
  const signature = JSON.stringify([page.project, hand, vars, [...uses]]);
  if (signature === listed) return;
  listed = signature;
  const kindRow = ([kind, role]) => palRow({ kind, role }, h('span', { class: 'pal-sym vd-sym vs-' + kind + (role === 'control' ? ' vd-control' : '') }), nameOf(kind, role === 'control'),
    `${nameOf(kind, role === 'control')} : cliquez pour le poser, ou glissez-le sur la fenêtre ; il se lie ensuite à une variable.`);
  const decorRow = (kind) => palRow({ kind }, h('span', { class: 'pal-sym vd-sym vs-' + kind }), DECORS[kind], {
    label: 'Un texte : un titre, une légende.', frame: 'Un cadre, qui réunit des éléments sous un titre.',
    image: 'Une image du dossier de la vue.', html: 'Un bloc de HTML, écrit à la main, à sa place dans la fenêtre.',
    nav: 'Une barre d\'écrans : un onglet par écran de la vue, qui y mène d\'un clic. Elle est d\'office sur tous les écrans.',
    goto: 'Un bouton d\'écran : il mène à un écran de la vue, au suivant ou au précédent.',
    panel: 'Un panneau : une zone qui a son titre et son cadre, où l\'on dépose des éléments ; ils se déplacent, se grisent et se cachent avec lui.',
    tabs: 'Des onglets : chacun a ses éléments, qu\'on y dépose ; la fenêtre montre le contenu d\'un onglet à la fois.',
    menu: 'Une barre de menus : ses menus se déroulent, et le nom de l\'article choisi va à une variable de texte. Elle se colle à un bord : en haut, en bas, à gauche ou à droite.',
  }[kind]);
  ui.side.classList.toggle('off', hand);
  ui.side.replaceChildren();
  const own = vars.filter((v) => !isGlobal(v));
  const globals = vars.filter(isGlobal);
  const varRow = (v) => palRow({ var: v.id },
    h('span', { class: 'pal-sym vd-var ' + typeClass(v.type), title: typeLabel(v.type) }, signOf(v)),
    v.name,
    `« ${v.name} », ${v.const ? 'constante du projet' : SCOPES[v.scope]} (${typeLabel(v.type)}) : ${v.role === 'control' ? 'une commande' : 'un indicateur'}. Cliquez pour la montrer, ou glissez-la sur la fenêtre — sur un élément sans variable, elle s'y lie.`
    + (isGlobal(v) && !v.const ? ' Tous les VI du projet la lisent et l\'écrivent : la fenêtre la règle ou la montre, selon le rôle choisi dans la fiche.' : ''),
    uses.has(v.id) ? 'vd-used' : '', uses.has(v.id) ? h('span', { class: 'pal-count', title: 'Le nombre d\'éléments qui la montrent' }, String(uses.get(v.id))) : null);
  put(ui.side,
    h('div', { class: 'pal-sub' }, 'Variables du VI principal'),
    own.length ? own.map(varRow)
      : h('p', { class: 'vd-note' }, 'Le VI principal n\'a ni entrée, ni sortie, ni variable locale à montrer : créez-en une ici, ou donnez-lui des variables sur son diagramme.'),
    h('button', {
      type: 'button', class: 'mini vd-new', dataset: { key: 'vd-new-var' }, onclick: () => shown && newVariable(shown),
      title: 'Créer une variable locale dans le VI principal, et la poser sur la vue : son nom, son type, son rôle',
    }, '+ Créer une variable…'),
    // Les globales du projet : un sous-VI montre une valeur, ou lit un réglage, sans passer par le VI principal.
    h('div', { class: 'pal-sub', dataset: { key: 'vd-globals' } }, 'Variables globales'),
    globals.length ? globals.map(varRow)
      : h('p', { class: 'vd-note', dataset: { key: 'vd-no-globals' } }, 'Le projet n\'a pas de variable globale à montrer : elles se déclarent dans sa page « Variables globales ».'),
    h('div', { class: 'pal-sub' }, 'Commandes'), CONTROLS.map(kindRow),
    h('div', { class: 'pal-sub' }, 'Indicateurs'), INDICATORS.map(kindRow),
    h('div', { class: 'pal-sub' }, 'Décor'), Object.keys(DECORS).filter((kind) => !movesScreen(kind) && !holds(kind)).map(decorRow),
    // Ce qui contient d'autres éléments.
    h('div', { class: 'pal-sub', dataset: { key: 'vd-pal-holders' } }, 'Conteneurs'), Object.keys(DECORS).filter(holds).map(decorRow),
    // Ce qui mène d'un écran à l'autre, dans la fenêtre du programme.
    h('div', { class: 'pal-sub', dataset: { key: 'vd-pal-screens' } }, 'Écrans'), Object.keys(DECORS).filter(movesScreen).map(decorRow));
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
  const signature = JSON.stringify([page.project, hand ? [page.model.page, keepsElements(page)] : itemsOf(page), win.w, win.h, win.fit, zoom, vars, projectInfo(page.project)?.types,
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
      h('p', {}, h('strong', {}, 'La page de cette vue est écrite à la main.')),
      h('p', {}, `Le programme ouvre ${page.dir}/${page.model.page} dans sa fenêtre ; elle lit et règle les variables par filaire.js. Les réglages de la fenêtre sont dans la fiche, à droite.`),
      h('p', {}, 'Elle s\'écrit ici, dans le sous-onglet « Page » ; ses feuilles de style et ses scripts ont le leur.'),
      ...(keepsElements(page) ? [h('p', { dataset: { key: 'vd-kit' } },
        `Elle garde les éléments de Filaire : chaque boîte qui porte data-filaire — sa forme, sa variable, ses réglages — est dessinée par ${KIT_MODULE}, que le programme fournit, et vit comme dans une vue dessinée.`)] : []),
      h('p', {}, 'Pour dessiner la vue ici, à la place de cette page, choisissez « Dessinée ici » dans la fiche. Le fichier de la page reste dans son dossier.'),
      h('div', { class: 'insp-actions' },
        h('button', { type: 'button', dataset: { key: 'vd-write-page' }, onclick: () => showPane(page, String(page.model.page)) }, 'Écrire la page'),
        h('button', { type: 'button', dataset: { key: 'vd-open-folder' }, onclick: () => reveal('view', page.project).catch(reportError) }, 'Ouvrir le dossier de la vue')));
    return;
  }
  Object.assign(ui.stage.style, { width: win.w * zoom + 'px', height: win.h * zoom + 'px' });
  Object.assign(ui.win.style, { width: win.w + 'px', height: win.h + 'px', transform: zoom === 1 ? '' : `scale(${zoom})` });
  ui.tag.textContent = page.tabbing ? 'Ordre de tabulation : cliquez les commandes dans l\'ordre où la touche Tab doit les parcourir. Échap pour finir.'
    : `Fenêtre du programme, ${win.w} × ${win.h}` + (win.fit === 'scale' ? ', à l\'échelle' : '') + (desktop(page) ? ', de bureau' : '');
  ui.sheet.classList.toggle('tabbing', !!page.tabbing);
  renderScreens(page);
  // L'écran qu'on dessine, comme la page du programme le dit : la feuille de style de la vue peut le nommer.
  if (screen) ui.top.dataset.ecranMontre = screen;
  else delete ui.top.dataset.ecranMontre;
  const list = viewItems(shownItems(page), vars, fields);
  // Chaque boîte porte le nom de son élément, comme dans la page du programme : la feuille de style de la vue le nomme.
  els = drawView(ui.sheet, list, {
    fields, variables: vars, editing: true, ids: true, screens, screen,
    page: (key) => page.pages.get(key),
    value: (it) => initialOf(it.v, it.type, fields),
    image: () => '',
    html: (node, text) => blockHtml(page, node, text),
  });
  for (const e of els.values()) {
    const it = e.it;
    // Ce que l'onglet « Erreurs » dit de l'élément se voit aussi ici.
    e.box.classList.toggle('missing', !!it.missing);
    e.box.classList.toggle('unfit', !!it.unfit);
    e.box.title = it.decor ? '' : it.missing ? `« ${it.item.var} » : ${hasGlobals(page) ? 'ni le VI principal ni les variables globales du projet n\'ont' : 'le VI principal n\'a pas'} cette variable, ou son type ne se montre pas.`
      : it.loose ? 'Cet élément n\'est lié à aucune variable : glissez-en une dessus, ou choisissez-la dans sa fiche.'
        : it.unfit ? `La forme « ${FORMS[it.item.kind]} » ne convient pas à « ${it.v.name} » : l'élément prend la forme « ${nameOf(it.style, it.control)} ».` : '';
    // L'ordre de tabulation, tant qu'on le règle : le rang de ce qui prend le clavier, ou un point s'il n'en a pas.
    if (page.tabbing && takesKeyboard(it)) {
      const rank = tabRank(it.item);
      e.box.append(h('span', { class: 'vd-rank' + (rank ? '' : ' none'), dataset: { rank: String(rank) }, title: rank ? `Rang de tabulation : ${rank}` : 'Sans rang : après ceux qui en ont un' }, rank ? String(rank) : '·'));
    }
  }
  dimScreenLinks(page, screens, screen, vars);
  if (!list.length) {
    const some = vars.some((v) => v.scope !== 'local');
    ui.sheet.append(h('div', { class: 'face-empty vd-empty' },
      h('p', {}, screen ? 'Cet écran est vide.' : 'La vue est vide.'),
      h('p', {}, 'Cliquez une variable ou un élément de la palette, à gauche, ou glissez-le ici. Un élément se lie à une variable du VI principal : une entrée se règle, une sortie se lit.'
        + (hasGlobals(page) ? ' Ou à une variable globale du projet, que tous ses VI lisent et écrivent : son rôle se choisit dans sa fiche.' : '')),
      some ? h('div', { class: 'insp-actions' }, h('button', { type: 'button', dataset: { key: 'vd-all-empty' }, onclick: () => addAll(page) }, 'Poser les entrées et les sorties du VI principal'))
        : h('p', {}, 'Le VI principal n\'a encore ni entrée ni sortie : donnez-lui des variables sur son diagramme.')));
  }
  loadImages(page);
  paintSelection();
}

// Ce qui mène d'un écran à l'autre est éteint sur le canevas quand la fenêtre du programme l'éteindra (startScreens,
// vue.js) : ce qui ne mène nulle part depuis l'écran dessiné — « Précédent » sur le premier écran, « Suivant » sur le
// dernier, un écran que la vue n'a pas — ; et, quand la variable de l'écran montré est un indicateur, tout ce qui mène à
// un autre écran, puisque seul le diagramme choisit. Une balise d'un bloc de HTML qui dit où elle mène (data-vers) suit
// la même règle. Rien ne s'y clique de toute façon : c'est ce que la fenêtre montrera.
function dimScreenLinks(page, screens, screen, vars) {
  if (!screens.length) return;
  const said = typeof page.model.window?.screen === 'string' ? page.model.window.screen : '';
  const bound = said ? variableOf(vars.filter(saysScreen), said) : null;
  const free = !bound || bound.role === 'control';
  for (const node of ui.sheet.querySelectorAll('[data-vers]')) {
    if (!('disabled' in node)) continue;
    const target = screenTo(screens, screen, node.dataset.vers);
    node.disabled = !target || (!free && target !== screen);
  }
}

// Les écrans de la vue, au-dessus de la fenêtre : un onglet chacun, dans l'ordre — celui qu'on dessine est marqué —,
// puis de quoi en ajouter un. Un clic y passe ; le clic droit le renomme, le recopie, le range, le retire.
function renderScreens(page) {
  const screens = screensOf(page.model);
  const current = screenOf(page);
  ui.screens.replaceChildren(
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
  for (const [key, e] of els) e.box.classList.toggle('selected', shown.sel.has(key));
  // D'une barre de menus choisie seule, le canevas déroule le menu qu'on règle dans sa fiche, et y cerne ce qu'on règle.
  for (const [key, e] of els) {
    if (e.it.decor !== 'menu') continue;
    const now = shown.sel.size === 1 && shown.sel.has(key) && !shown.tabbing ? shownEntryOf(shown, e.it.item) : null;
    unfoldIn(e.box, e.it.item, now ? now.menu : -1, now ? now.line : -1);
  }
  // La barre dit ce qui s'applique aux éléments choisis : il en faut un — seul, il se centre encore dans la fenêtre.
  for (const key of ['vd-front', 'vd-back', 'vd-align']) {
    const b = ui.bar.querySelector(`[data-key="${key}"]`);
    if (b) b.disabled = handWritten(shown) || !shown.sel.size;
  }
  const save = ui.bar.querySelector('[data-key="vd-save"]');
  if (save) save.disabled = !shown.dirty;
}

function choose(page, keys) {
  page.sel = new Set(keys);
  paintSelection();
  emit('selection');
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

function onDown(e) {
  const page = shown;
  const target = aimed(e);
  if (!page || handWritten(page) || e.button !== 0 || target.closest('.vd-grip, .vd-empty, .vd-screens')) return;
  const zoom = zoomOf(page);
  const box = target.closest('.face-item');
  ui.sheet.focus({ preventScroll: true });
  if (page.tabbing) {
    // On règle l'ordre de tabulation : un clic sur une commande lui donne son rang ; un clic sur le fond finit.
    e.preventDefault();
    const el = box ? els.get(box.dataset.key) : null;
    if (el) tabClick(page, el.it);
    else toggleTabbing(page, false);
    return;
  }
  // Le fond de la fenêtre, et l'intérieur d'un conteneur, qui en est un aussi : on y trace un cadre de sélection. Un
  // conteneur se déplace par son bord, sa barre de titre ou sa barre d'onglets, comme tout élément.
  const inner = box && !target.closest('.face-grip, .fd-tab') ? innerAt(box, sheetPoint(e)) : null;
  if (!box || inner) {
    bandSelect(e, page, inner);
    return;
  }
  e.preventDefault();
  const key = box.dataset.key;
  if (e.shiftKey || e.ctrlKey || e.metaKey) {
    const next = new Set(page.sel);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    choose(page, next);
  } else if (!page.sel.has(key)) {
    choose(page, [key]);
  }
  const grip = target.closest('.face-grip')?.dataset.grip;
  // L'onglet pressé, dans une barre d'onglets : relâché sans avoir bougé, le canevas montre son contenu.
  const tab = grip ? null : target.closest('.fd-tab[data-onglet]');
  // L'entrée pressée, dans une barre de menus : relâchée sans avoir bougé, sa fiche la règle, et le canevas déroule
  // son menu.
  const entry = grip || e.shiftKey || e.ctrlKey || e.metaKey ? '' : entryAt(box, e.clientX, e.clientY);
  // Ce qu'on déplace : ce qui est choisi, hors ce qu'un conteneur choisi contient déjà — cela le suit. Chacun avec sa
  // place sur la feuille, le coin d'où sa place se compte, et ce qui le contient.
  const inside = insideOf(page.model);
  const byId = namedItems(page.model);
  const moved = grip ? [] : outermost(page.model, [...page.sel]).map((k) => els.get(k)).filter(Boolean).map((el) => {
    const holder = byId.get(inside.get(el.it.key));
    return { el, ...placeOf(el.box), origin: originOf(el.box), from: holder ? holder.id : '', page: holder?.kind === 'tabs' ? pageIn(el.it.item, holder) : '' };
  });
  // Celui qu'on tient : l'élément pressé, ou le conteneur choisi qui le contient.
  const held = moved.find((m) => m.el.box.contains(box));
  const skip = (b) => moved.some((m) => m.el.box.contains(b));
  const start = { x: e.clientX, y: e.clientY };
  // Ce qui vient sur la grille : ce qu'on tient — pris par un de ses éléments, un conteneur choisi est ce qui bouge.
  const own = { ...rectOf(held ? held.el.box : box) };
  let changed = false;
  let aim = null;   // le conteneur visé, pendant qu'on déplace
  const aimAt = (inner2) => {
    if (aim?.key === inner2?.key) return;
    if (aim) els.get(aim.key)?.box.classList.remove('vd-into');
    aim = inner2;
    if (aim) els.get(aim.key)?.box.classList.add('vd-into');
  };
  const move = (ev) => {
    const dx = snap((ev.clientX - start.x) / zoom, GRID);
    const dy = snap((ev.clientY - start.y) / zoom, GRID);
    if (!dx && !dy && !changed) return;
    if (grip) {
      changed = true;
      box.style.width = Math.max(2 * GRID, own.w + dx) + 'px';
      if (grip === 'se') {
        box.style.height = Math.max(2 * GRID, own.h + dy) + 'px';
        box.classList.add('sized');
      }
      return;
    }
    if (!changed) {
      // Ce qu'on déplace quitte son conteneur le temps du geste : il se voit partout sur la fenêtre, d'où qu'il vienne.
      for (const m of moved) ui.sheet.append(m.el.box);
    }
    changed = true;
    // L'élément qu'on tire vient sur la grille ; les autres le suivent du même pas, sans y revenir chacun de son côté :
    // ce qu'on a rangé au pixel — centré, réparti — reste rangé quand on le déplace.
    const [sx, sy] = stepOnGrid(own, dx, dy, GRID);
    for (const m of moved) {
      m.el.box.style.left = Math.max(0, m.x + sx) + 'px';
      m.el.box.style.top = Math.max(0, m.y + sy) + 'px';
    }
    aimAt(holderAt(ev.clientX, ev.clientY, skip));
  };
  const up = (ev) => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    if (!changed) {
      if (tab) showTab(page, key, tab.dataset.onglet);
      else if (entry) showEntry(page, key, entry);
      return;
    }
    if (grip) {
      changeView(page, (m) => {
        const r = rectOf(box);
        Object.assign((m.items || []).find((x) => x.id === key) || {}, { w: snap(r.w, GRID), ...(grip === 'se' ? { h: snap(r.h, GRID) } : {}) });
      });
    } else {
      // Où l'on lâche : sur un panneau, sur des onglets — ce qu'on tient y entre —, ou sur la fenêtre — il en sort. Tout
      // ce qu'on déplace avec lui le suit ; s'il reste où il était posé, chacun reste où il l'était.
      const into = holderAt(ev.clientX, ev.clientY, skip);
      aimAt(null);
      const to = into ? into.key : '';
      const rehomed = !!held && (to !== held.from || (into ? into.page : '') !== held.page);
      const base = into || { x: 0, y: 0 };
      // Dans son nouveau conteneur, ce qu'on tient vient sur la grille ; le reste garde sa place par rapport à lui.
      const at = held ? rectOf(held.el.box) : null;
      const fix = rehomed ? { x: snap(at.x - base.x, GRID) - (at.x - base.x), y: snap(at.y - base.y, GRID) - (at.y - base.y) } : { x: 0, y: 0 };
      rehome(page, moved.map((m) => {
        const r = rectOf(m.el.box);   // sur la feuille : la boîte y est posée le temps du geste
        return rehomed ? { key: m.el.it.key, into: to, page: into ? into.page : '', x: r.x - base.x + fix.x, y: r.y - base.y + fix.y }
          : { key: m.el.it.key, x: r.x - m.origin.x, y: r.y - m.origin.y };
      }));
    }
    drawn = '';   // ce que le geste a laissé sur les boîtes est redessiné d'après le modèle
    render();
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up);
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
// touche parmi ce qui y est posé — un conteneur se prend d'un bloc, avec ce qu'il contient. Un simple clic ne choisit
// plus rien sur le fond ; dans un conteneur, il le choisit.
function bandSelect(e, page, within) {
  const parent = within ? within.hold : ui.sheet;
  const from = sheetPoint(e);
  const band = h('div', { class: 'vd-band' });
  let drawnBand = false;
  const reach = (ev) => {
    const to = sheetPoint(ev);
    return { x: Math.min(from.x, to.x), y: Math.min(from.y, to.y), w: Math.abs(to.x - from.x), h: Math.abs(to.y - from.y) };
  };
  const move = (ev) => {
    const r = reach(ev);
    if (!drawnBand && r.w < 4 && r.h < 4) return;
    if (!drawnBand) ui.sheet.append(band);
    drawnBand = true;
    Object.assign(band.style, { left: r.x + 'px', top: r.y + 'px', width: r.w + 'px', height: r.h + 'px' });
  };
  const up = (ev) => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    band.remove();
    const more = e.shiftKey || e.ctrlKey || e.metaKey;
    if (!drawnBand) {
      if (!within) {
        if (page.sel.size) choose(page, []);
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
    const hit = [...els].filter(([, el]) => {
      if (el.box.parentNode !== parent) return false;
      const b = placeOf(el.box);
      return b.x < r.x + r.w && b.x + b.w > r.x && b.y < r.y + r.h && b.y + b.h > r.y;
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
  const start = { x: e.clientX, y: e.clientY };
  const size = (ev) => ({
    w: clamp(snap(own.w + (ev.clientX - start.x) / zoom, GRID), 80, 10000),
    h: clamp(snap(own.h + (ev.clientY - start.y) / zoom, GRID), 80, 10000),
  });
  const move = (ev) => {
    const now = size(ev);
    Object.assign(ui.win.style, { width: now.w + 'px', height: now.h + 'px' });
    ui.tag.textContent = `Fenêtre du programme, ${now.w} × ${now.h}`;
  };
  const up = (ev) => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    const now = size(ev);
    if (now.w !== own.w || now.h !== own.h) setWindow(page, now);
    else render(true);
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up);
}

function onDrop(e) {
  const page = shown;
  const raw = e.dataTransfer.getData(DRAG);
  if (!page || !raw || handWritten(page)) return;
  e.preventDefault();
  let spec = null;
  try {
    spec = JSON.parse(raw);
  } catch { /* rien à poser */ }
  if (!spec) return;
  // Une variable lâchée sur un élément qui n'en a pas s'y lie ; ailleurs, elle arrive avec le sien — un élément déjà
  // lié ne change pas de variable sur un geste qui a pu le viser sans le vouloir : sa fiche le fait.
  const box = aimed(e).closest?.('.face-item');
  const over = box ? els.get(box.dataset.key) : null;
  if (spec.var && over && !over.it.decor && over.it.loose) {
    bindItem(page, over.it.key, spec.var);
    choose(page, [over.it.key]);
    return;
  }
  // Lâché sur un panneau ou sur des onglets, il y entre.
  addItem(page, spec, sheetPoint(e), holderAt(e.clientX, e.clientY));
}

function onContext(e) {
  const page = shown;
  if (!page || handWritten(page)) return;
  e.preventDefault();
  // L'onglet d'un écran : ce qui se fait de lui.
  const strip = aimed(e).closest('.vd-screens');
  if (strip) {
    const tab = aimed(e).closest('.vd-screen[data-screen]');
    if (tab) showMenu(e.clientX, e.clientY, screenMenu(page, tab.dataset.screen, false));
    return;
  }
  const at = sheetPoint(e);
  const box = aimed(e).closest('.face-item');
  if (!box) {
    showMenu(e.clientX, e.clientY, [
      { label: 'Ajouter un texte', action: () => addItem(page, { kind: 'label' }, at) },
      { label: 'Ajouter un cadre', action: () => addItem(page, { kind: 'frame' }, at) },
      { label: 'Ajouter un panneau', action: () => addItem(page, { kind: 'panel' }, at) },
      { label: 'Ajouter des onglets', action: () => addItem(page, { kind: 'tabs' }, at) },
      { label: 'Ajouter une barre de menus', action: () => addItem(page, { kind: 'menu' }, at) },
      { label: 'Ajouter une image…', action: () => importImage(page, null, at) },
      { label: 'Ajouter un bloc de HTML', action: () => addItem(page, { kind: 'html' }, at) },
      '-',
      { label: 'Coller', hint: 'Ctrl+V', disabled: !clip.length, action: () => pasteItems(page, clip) },
      { label: 'Tout choisir', hint: 'Ctrl+A', disabled: !els.size, action: () => choose(page, allKeys(page)) },
      { label: 'Poser les entrées et les sorties du VI principal', action: () => addAll(page) },
      { label: 'Créer une variable…', action: () => newVariable(page) },
      '-',
      { label: 'Ordre de tabulation', items: tabMenu(page) },
    ]);
    return;
  }
  const el = els.get(box.dataset.key);
  if (!el) return;
  const it = el.it;
  if (!page.sel.has(it.key)) choose(page, [it.key]);
  const keys = [...page.sel];
  const forms = it.decor || it.loose ? [] : formsFor(it.type, it.control, fieldsOf(page));
  // L'écran des éléments choisis, s'ils sont tous sur le même : '' pour « tous », rien s'ils diffèrent. Ce qui est posé
  // dans un conteneur est sur le sien, et ne se met pas ailleurs sans lui.
  const screens = screensOf(page.model);
  const inside = insideOf(page.model);
  const free = chosenItems(page).filter((item) => !inside.has(item.id));
  const places = new Set(free.map((item) => (screens.some((x) => x.id === item.screen) ? item.screen : '')));
  const on = places.size === 1 ? [...places][0] : null;
  // Ce qui est choisi dans un conteneur : de quoi l'en sortir ; et, dans des onglets, le mettre sur un autre.
  const held = outermost(page.model, keys).filter((k) => inside.has(k));
  const holders = new Set(held.map((k) => inside.get(k)));
  const holder = holders.size === 1 ? namedItems(page.model).get([...holders][0]) : null;
  const tabs = holder?.kind === 'tabs' ? pagesOf(holder) : [];
  showMenu(e.clientX, e.clientY, [
    ...(forms.length > 1 && keys.length === 1 ? [...forms.map(([id, name]) => ({
      label: name, checked: it.style === id, action: () => patchItem(page, it.key, { kind: id, w: null, h: null }),
    })), '-'] : []),
    { label: 'Dupliquer', hint: 'Ctrl+D', action: () => pasteItems(page, copied(page)) },
    { label: 'Copier', hint: 'Ctrl+C', action: () => { clip = clone(copied(page)); } },
    { label: 'Mettre devant', action: () => reorder(page, keys, true) },
    { label: 'Mettre derrière', action: () => reorder(page, keys, false) },
    { label: 'Aligner', items: arrangeItems(chosenCount(page), arranging(page), 'vc') },
    !it.decor && !it.loose && keys.length === 1 ? { label: 'Délier de sa variable', action: () => bindItem(page, it.key, '') } : null,
    it.decor === 'tabs' && keys.length === 1 ? { key: 'vc-tab-add', label: 'Ajouter un onglet', action: () => addTab(page, it.key) } : null,
    it.decor === 'menu' && keys.length === 1 ? { key: 'vc-menu-add', label: 'Ajouter un menu', action: () => addMenu(page, it.key) } : null,
    it.decor === 'menu' && keys.length === 1 && menusOf(it.item).length ? { key: 'vc-menu-article', label: 'Ajouter un article', action: () => addArticle(page, it.key) } : null,
    held.length ? { key: 'vc-out', label: holder ? `Sortir de « ${holder.id} »` : 'Sortir de leur conteneur', action: () => moveOut(page, keys) } : null,
    tabs.length > 1 ? {
      label: 'Mettre sur l\'onglet',
      items: tabs.map((p) => ({
        label: p.title || p.id, checked: held.every((k) => pageIn(namedItems(page.model).get(k), holder) === p.id),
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
    '-',
    { label: keys.length > 1 ? `Supprimer ces ${keys.length} éléments` : 'Supprimer', hint: 'Suppr', danger: true, action: () => removeItems(page, keys) },
  ]);
}

// Ce que le menu « Édition » fait d'une vue dessinée, par les gestes du clavier (designerKey) et par les commandes de la
// barre de l'onglet : rien si l'onglet affiché n'est pas le sien, ou si sa page est écrite à la main. « some » : des éléments
// sont choisis, « several » : deux au moins ; « full » : il y a de quoi coller ; « any » : la vue a des éléments ;
// « desktop » : sa fenêtre est une fenêtre de bureau, qui n'a pas de page à reprendre à la main.
export function designerEdit() {
  const page = drawing();
  if (!page || handWritten(page)) return null;
  return {
    some: page.sel.size > 0,
    full: clip.length > 0,
    any: els.size > 0,
    desktop: desktop(page),
    arrange: arrangeGroups(chosenCount(page), arranging(page), 'm-view'),
    front: () => reorder(page, [...page.sel], true),
    back: () => reorder(page, [...page.sel], false),
    tabOrder: tabMenu(page),
    screens: screenMenu(page),
    addAll: () => addAll(page),
    newVariable: () => newVariable(page),
    takeOver: () => takeOver(page),
    copy: () => {
      clip = clone(copied(page));
    },
    cut: () => {
      clip = clone(copied(page));
      if (page.sel.size) removeItems(page, [...page.sel]);
    },
    paste: () => pasteItems(page, clip),
    duplicate: () => pasteItems(page, copied(page)),
    selectAll: () => choose(page, allKeys(page)),
    remove: () => {
      if (page.sel.size) removeItems(page, [...page.sel]);
    },
  };
}

// « Tout choisir » : ce qui est posé au même endroit que ce qui est choisi — dans le même conteneur, sur l'onglet qu'on
// y voit — ; sans cela, ce qui est posé sur la fenêtre. Ce qu'un conteneur contient le suit sans être choisi avec lui.
function allKeys(page) {
  const parents = new Set([...page.sel].map((k) => els.get(k)?.box.parentNode).filter(Boolean));
  const parent = parents.size === 1 ? [...parents][0] : ui.sheet;
  return [...els].filter(([, el]) => el.box.parentNode === parent).map(([key]) => key);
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
    else choose(page, []);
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
        item.x = Math.max(0, (Number(item.x) || 0) + dx);
        item.y = Math.max(0, (Number(item.y) || 0) + dy);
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
  const fields = fieldsOf(page);
  const list = handWritten(page) ? [] : viewItems(itemsOf(page), vars, fields);
  // Ce qui est choisi est sur le canevas : sur l'écran qu'on dessine, ou sur tous.
  const seen = new Set(shownItems(page).map((it) => it.id));
  const chosen = list.filter((it) => page.sel.has(it.key) && seen.has(it.key));
  if (chosen.length === 1) {
    itemSheet(rootEl, page, chosen[0], vars, titleLine);
    return;
  }
  const bound = list.filter((it) => !it.decor && !it.loose).length;
  const loose = list.filter((it) => !it.decor && it.loose).length;
  put(rootEl,
    titleLine('Vue web', 'vueweb', 'la vue web et son éditeur'),
    h('p', { class: 'insp-kind' }, `Vue « ${page.dir.split('/').pop()} » du projet « ${page.project} »`));
  if (chosen.length > 1) {
    put(rootEl,
      h('p', { class: 'insp-hint', 'data-key': 'vw-count' }, `${chosen.length} éléments choisis : les flèches les déplacent (avec Maj, d'un pixel), Suppr les retire.`),
      ...arrangeButtons(arrangeGroups(chosenCount(page), arranging(page), 'vw')),
      h('div', { class: 'insp-actions' }, h('button', { type: 'button', class: 'danger', 'data-key': 'vw-remove', onclick: () => removeItems(page, [...page.sel]) }, 'Supprimer')),
      screenField(page, chosen.map((it) => it.item), 'vw-screen-of'),
      // Leur état et leur apparence, réglés ensemble : ce que toutes leurs formes ont en commun (elementfields.js).
      lookFields(chosen, { write: (patches) => patchItems(page, patches), prefix: 'vw', again: () => emit('selection') }));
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
  const stopChoices = [['', 'Le programme s\'arrête'], ...stops.map((v) => [v.id, `« ${v.name} » passe à vrai`])];
  if (page.model.window?.stop && !stop) stopChoices.push([page.model.window.stop, `« ${page.model.window.stop} » (pas une commande booléenne de la vue)`]);
  const pageName = page.model.page || 'index.html';
  const desk = desktop(page);
  // Un réglage de la fenêtre de bureau : il se dit seulement quand il s'écarte de l'ordinaire, et le modèle ne le garde qu'alors.
  const deskField = (label, key, on, choices, hint) => field(label, select('vw-' + key, win[key] === on ? 'x' : '', [['', choices[0]], ['x', choices[1]]],
    (v) => setWindow(page, { [key]: v ? on : '' })), hint);
  put(rootEl,
    hand ? null : h('p', { class: 'insp-hint', 'data-key': 'vw-count' },
      `${list.length} élément${list.length > 1 ? 's' : ''}` + (list.length ? `, dont ${bound} lié${bound > 1 ? 's' : ''} à une variable` : '') + (loose ? ` et ${loose} à lier` : '') + '.'),
    field('Page', select('vw-mode', hand ? 'hand' : '', [['', 'Dessinée ici'], ['hand', `Écrite à la main (${pageName})`]], (v) => setMode(page, v === 'hand')),
      'Dessinée ici : le programme dessine les éléments posés sur le canevas. Écrite à la main : il ouvre un fichier HTML du dossier de la vue, qui lit et règle les variables par filaire.js.'),
    h('div', { class: 'insp-sub' }, 'Fenêtre du programme'),
    field('Fenêtre', select('vw-kind', desk ? 'desktop' : '', [['', 'Du navigateur'], ['desktop', 'De bureau']], (v) => setWindow(page, { kind: v })),
      'Du navigateur : le programme ouvre sa vue dans une fenêtre d\'Edge ou de Chrome, sans barre d\'adresse. De bureau : il dessine sa fenêtre lui-même, sans navigateur ni serveur local '
      + '— une application de bureau, compilée avec MinGW-w64 (SDL3 et Dear ImGui, que Filaire fournit).'),
    desk ? desktopNote(page, list) : null,
    field('Titre de la fenêtre', textInput('vw-title', win.title ?? '', (v) => setWindow(page, { title: v.trim() })), 'Écrit dans sa barre de titre ; vide : le nom du projet.'),
    h('div', { class: 'insp-sides' }, side('w', 'Largeur', 'La largeur de la fenêtre, en pixels : celle du canevas.'), side('h', 'Hauteur', 'Sa hauteur.')),
    field('Au démarrage', select('vw-start', win.start ?? '', [['', 'Fenêtre à cette taille'], ['maximized', 'Fenêtre agrandie'], ['fullscreen', 'Plein écran']],
      (v) => setWindow(page, { start: v })), 'En plein écran, la fenêtre n\'a ni barre de titre ni croix : Alt+F4 la ferme ; prévoyez un bouton « Arrêter ».'),
    hand && !kit ? null : field('Contenu de la fenêtre', select('vw-fit', win.fit === 'scale' ? 'scale' : '', [['', 'À sa taille'], ['scale', 'À l\'échelle de la fenêtre']],
      (v) => setWindow(page, { fit: v })), (kit ? 'Pour la zone que la page a gardée (#filaire-zone). ' : '')
      + 'À sa taille : les éléments gardent leurs pixels, centrés dans une fenêtre plus grande. À l\'échelle : ils grandissent et rétrécissent avec elle, leurs proportions gardées.'),
    field('Thème', select('vw-theme', win.theme === 'dark' || win.theme === 'system' ? win.theme : '', [['', 'Clair'], ['dark', 'Sombre'], ['system', 'Comme le système']],
      (v) => setWindow(page, { theme: v })), hand
      ? 'Sombre : la balise <html> de la page porte data-theme="dark", que sa feuille de style lit, et les boîtes de dialogue du programme sont sombres. Comme le système : quand la machine où il tourne l\'est.'
      : 'L\'aspect de la fenêtre du programme, que le canevas montre. Comme le système : sombre quand la machine où il tourne l\'est.'
        + (desk ? '' : ' Ses couleurs s\'ajustent dans « Style », par les variables « --… » : sous « :root » pour le thème clair, sous « :root[data-theme="dark"] » pour le sombre.')),
    field('À la fin du diagramme', select('vw-end', win.end === 'close' ? 'close' : '', [['', 'La fenêtre reste'], ['close', 'La fenêtre se ferme']],
      (v) => setWindow(page, { end: v })), 'La fenêtre reste sur les résultats jusqu\'à ce qu\'on la ferme, ou se ferme d\'elle-même. Sur une erreur, elle reste toujours.'),
    field('À la fermeture de la fenêtre', select('vw-stop', stop ? stop.id : page.model.window?.stop || '', stopChoices, (v) => setWindow(page, { stop: v })),
      'Fermer la fenêtre arrête le programme sur-le-champ. Ou bien une commande booléenne passe à vrai, comme un bouton « Arrêter » : le diagramme finit alors de lui-même (dix secondes au plus).'),
    desk && !hand ? [
      deskField('Croix de la fenêtre', 'closable', false, ['Ferme la fenêtre', 'Inactive tant que le diagramme tourne'],
        'Inactive : fermer la fenêtre ne fait rien tant que le diagramme tourne — prévoyez un bouton « Arrêter ». Une fois le diagramme fini, la croix ferme la fenêtre.'),
      deskField('Taille de la fenêtre', 'resizable', false, ['Se règle en tirant son bord', 'Fixe'],
        'Fixe : ni son bord ni sa case d\'agrandissement ne changent sa taille. « Au démarrage » vaut toujours : elle peut s\'ouvrir agrandie ou en plein écran.'),
      deskField('Déplacement', 'movable', false, ['Se déplace par sa barre de titre', 'Reste où elle s\'ouvre'],
        'Reste où elle s\'ouvre : au milieu de l\'écran, sans qu\'on puisse la tirer par sa barre de titre. Sous Windows seulement.'),
      deskField('Premier plan', 'top', true, ['Comme les autres fenêtres', 'Toujours devant les autres'],
        'Toujours devant les autres : la fenêtre reste visible quand on en clique une autre.'),
    ] : null,
    screenFields(page, vars),
    h('div', { class: 'insp-sub' }, 'Dossier de la vue'),
    h('p', { class: 'insp-hint', 'data-key': 'vw-files' }, filesText(page)),
    h('p', { class: 'insp-hint', 'data-key': 'vw-icon' }, page.files.some((f) => f.path === ICON)
      ? `L'icône de la fenêtre est ${ICON}, dans ce dossier.` : `L'icône de la fenêtre : rangez dans ce dossier un fichier nommé ${ICON}.`),
    hand || desk ? null : h('p', { class: 'insp-hint' },
      'perso.css et perso.js, rangés dans ce dossier, sont chargés par la page une fois la vue dessinée : chaque élément y porte son nom (« #bouton1 »), et « filaire » y lit et règle les variables. '
      + 'Ils s\'écrivent ici, dans les sous-onglets « Style » et « Script ».'),
    kit ? h('p', { class: 'insp-hint', 'data-key': 'vw-kit' },
      `La page garde les éléments de Filaire : elle charge ${KIT_MODULE}, qui dessine chaque boîte portant data-filaire. perso.css et perso.js, rangés dans ce dossier, sont chargés une fois ces éléments dessinés.`) : null,
    h('div', { class: 'insp-actions' },
      h('button', { type: 'button', 'data-key': 'vw-folder', onclick: () => reveal('view', page.project).catch(reportError) }, 'Ouvrir le dossier'),
      hand ? null : h('button', { type: 'button', 'data-key': 'vw-image', onclick: () => importImage(page) }, 'Importer une image…'),
      hand || desk ? null : h('button', {
        type: 'button', 'data-key': 'vw-take', onclick: () => takeOver(page),
        title: `Écrit ${TAKEN_PAGE} d'après ce dessin, une fois pour toutes : la page est ensuite à vous, à écrire dans le sous-onglet « Page ». Le dessin est gardé.`,
      }, 'Reprendre la page à la main…')));
}

// Ce qu'une fenêtre de bureau ne montre pas de cette vue : ce qui ne vit que dans un navigateur ; et ce qu'elle ne dessine
// pas encore. La vérification du projet le dit aussi (checkDesktop, src/view.cpp).
function desktopNote(page, list) {
  if (handWritten(page)) {
    return h('p', { class: 'insp-hint warn', 'data-key': 'vw-desktop' },
      `Une fenêtre de bureau dessine les éléments de la vue : la page écrite à la main, ${page.model.page}, ne s'y montre pas, et le projet ne se compile pas ainsi. `
      + 'Choisissez la fenêtre du navigateur, ou « Dessinée ici ».');
  }
  const has = (name) => page.files.some((f) => f.path === name);
  const blocks = list.filter((it) => it.decor === 'html').length;
  const images = list.filter((it) => it.decor === 'image' && typeof it.props.src === 'string' && it.props.src && has(it.props.src) && !DESKTOP_IMAGES.test(it.props.src)).map((it) => it.props.src);
  const lost = [
    has(OWN_STYLE) ? `la feuille de style (${OWN_STYLE})` : null,
    has(OWN_SCRIPT) ? `le script (${OWN_SCRIPT})` : null,
    blocks ? (blocks > 1 ? `${blocks} blocs HTML` : 'un bloc HTML') : null,
    ...[...new Set(images)].map((src) => `l'image ${src}`),
  ].filter(Boolean);
  // Des éléments, par leur nom : les six premiers, puis combien d'autres.
  const named = (some) => some.slice(0, 6).map((it) => `« ${it.key} »`).join(', ') + (some.length > 6 ? ` et ${some.length - 6} autre${some.length > 7 ? 's' : ''}` : '');
  // Ce qu'elle ne dessine pas encore : une vue qui en a ne se compile pas ; un élément y perd son état et son apparence.
  const later = list.filter((it) => holds(it.decor) || it.decor === 'menu');
  const plain = list.filter((it) => !later.includes(it) && plainOnDesktop(it));
  return [
    h('p', { class: 'insp-hint' + (lost.length ? ' warn' : ''), 'data-key': 'vw-desktop' },
      'Elle dessine les éléments de la vue aux mêmes mesures et aux mêmes couleurs. Ce qui ne vit que dans un navigateur n\'y est pas : la feuille de style et le script de la vue, '
      + 'les blocs HTML, les images qui ne sont ni PNG, ni BMP, ni JPEG. '
      + (lost.length ? `Dans cette vue : ${lost.join(', ')}.` : 'Cette vue n\'en a pas.')),
    later.length ? h('p', { class: 'insp-hint warn', 'data-key': 'vw-desktop-later' },
      `Elle ne dessine pas encore les panneaux, les onglets ni les barres de menus : avec ${named(later)}, le projet ne se compile pas. Choisissez la fenêtre du navigateur, ou `
      + `retirez ${later.length > 1 ? 'ces éléments' : 'cet élément'}.`) : null,
    plain.length ? h('p', { class: 'insp-hint warn', 'data-key': 'vw-desktop-look' },
      `Elle ne dessine pas encore l'état ni l'apparence d'un élément (« Grisé », « Police », « Couleur du fond »…) : elle montre sans ces réglages ${named(plain)}.`) : null,
  ];
}

// L'écran d'un élément, ou de plusieurs, dans leur fiche : rien, tant que la vue n'a pas d'écrans. Ce qui est posé dans un
// conteneur est sur le sien : c'est dans la fiche du conteneur qu'il se choisit.
function screenField(page, chosen, key) {
  const screens = screensOf(page.model);
  const inside = insideOf(page.model);
  const items = chosen.filter((item) => !inside.has(item.id));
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
      h('p', { class: 'insp-hint', 'data-key': 'vw-one-screen' },
        'La fenêtre n\'a qu\'un écran. Avec plusieurs, elle en montre un à la fois : '
        + (hand ? 'dans la page, une balise dit son écran (data-ecran) et ce qui y mène dit où (data-vers) ; une variable du diagramme peut aussi dire l\'écran montré.'
          : 'on passe de l\'un à l\'autre par une barre d\'écrans ou des boutons posés sur la vue, ou par une variable du diagramme.')),
      h('div', { class: 'insp-actions' }, h('button', { type: 'button', 'data-key': 'vw-screen-add', onclick: () => addScreen(page) }, 'Ajouter un écran'))];
  }
  const current = screenOf(page);
  const k = screens.findIndex((x) => x.id === current);
  // Ce qui est posé dans un conteneur compte avec lui.
  const inside = insideOf(page.model);
  const own = withContents(page.model, itemsOf(page).filter((it) => it.screen === current).map((it) => it.id)).size;
  const everywhere = withContents(page.model, itemsOf(page).filter((it) => !inside.has(it.id) && !screens.some((x) => x.id === it.screen)).map((it) => it.id)).size;
  // La variable qui dit l'écran montré : un nombre ou un texte, parmi celles que la vue peut lier.
  const fit = vars.filter(saysScreen);
  const said = typeof page.model.window?.screen === 'string' ? page.model.window.screen : '';
  const bound = variableOf(fit, said);
  const choices = [['', '(aucune)'], ...fit.map((v) => [v.id, `${v.name} — ${typeAbbr(v.type)}, ${scopeWord(v)}`])];
  if (said && !bound) choices.push([said, `« ${said} » (${variableOf(vars, said) ? 'ni un nombre ni un texte' : 'absente du VI principal' + (hasGlobals(page) ? ' et des variables globales' : '')})`]);
  const told = !bound ? 'Une variable du VI principal ou une variable globale : un nombre — le rang de l\'écran, à partir de 0 — ou un texte — son nom. '
    + 'Une commande : la fenêtre la règle à chaque changement d\'écran, et le diagramme change d\'écran en l\'écrivant. Un indicateur : seul le diagramme choisit l\'écran.'
    : (bound.type === 'string' ? `Elle vaut le nom de l'écran montré : « ${current} » pour celui-ci. ` : `Elle vaut le rang de l'écran montré, à partir de 0 : ${k} pour celui-ci. `)
      + (bound.role === 'control' ? 'Une commande : la fenêtre la règle à chaque changement d\'écran, et le diagramme change d\'écran en l\'écrivant.'
        : 'Un indicateur : seul le diagramme choisit l\'écran. Tant qu\'il tourne, la barre et les boutons d\'écran ne se cliquent pas.')
      + ' Une valeur qui ne désigne aucun écran laisse la fenêtre où elle est.';
  return [head,
    h('p', { class: 'insp-hint', 'data-key': 'vw-screen-count' },
      hand ? `${screens.length} écran${screens.length > 1 ? 's' : ''}, que la page nomme : une balise qui porte data-ecran n'est montrée que sur le sien, et ce qui porte data-vers y mène d'un clic. `
        + 'Cette liste dit leurs noms, leurs titres et leur ordre ; la page, elle, ne change que dans le sous-onglet « Page ».'
        : `${screens.length} écran${screens.length > 1 ? 's' : ''}. Celui-ci a ${own} élément${own > 1 ? 's' : ''} à lui` + (everywhere > 1 ? `, et les ${everywhere} éléments de tous les écrans` : everywhere ? ', et l\'élément de tous les écrans' : '') + '.'),
    field(hand ? 'Écran' : 'Écran dessiné', select('vw-screen', current, screens.map((x, n) => [x.id, `${n + 1}. ${x.title || x.id}`]), (v) => showScreen(page, v)),
      (hand ? 'Celui dont on règle ici le titre, le nom et la place dans la liste. ' : 'Celui que le canevas montre, comme ses onglets au-dessus de la fenêtre. ')
      + 'Le premier de la liste est celui que la fenêtre du programme montre au départ.'),
    field('Titre de l\'écran', textInput('vw-screen-title', screens[k].title ?? '', (v) => editScreen(page, current, { title: v })),
      hand ? 'Ce que « filaire.ecrans » en dit au script de la page ; vide : son nom. Les onglets écrits dans la page gardent leur texte.' : 'Écrit sur son onglet, dans une barre d\'écrans ; vide : son nom.'),
    field('Nom de l\'écran', textInput('vw-screen-id', current, (v) => editScreen(page, current, { id: v })),
      hand ? `La page le nomme : data-ecran="${current}" sur ses balises, data-vers="${current}" sur ce qui y mène. Le changer ici ne change pas la page : changez-le aussi dans le sous-onglet « Page ».`
        : `Un bouton d'écran y mène par ce nom ; la feuille de style le nomme, « :root[data-ecran-montre="${current}"] », et le script aussi, « filaire.afficher('${current}') ».`),
    h('div', { class: 'insp-actions' },
      h('button', { type: 'button', 'data-key': 'vw-screen-add', onclick: () => addScreen(page) }, 'Ajouter'),
      hand ? null : h('button', { type: 'button', 'data-key': 'vw-screen-dup', onclick: () => duplicateScreen(page, current) }, 'Dupliquer'),
      h('button', { type: 'button', 'data-key': 'vw-screen-first', disabled: k === 0 ? true : null, title: 'Déplacer cet écran vers le début de la liste', onclick: () => moveScreen(page, current, -1) }, 'Vers le début'),
      h('button', { type: 'button', 'data-key': 'vw-screen-last', disabled: k === screens.length - 1 ? true : null, title: 'Déplacer cet écran vers la fin de la liste', onclick: () => moveScreen(page, current, 1) }, 'Vers la fin'),
      h('button', {
        type: 'button', class: 'danger', 'data-key': 'vw-screen-del', onclick: () => removeScreen(page, current),
        title: hand ? 'Retirer cet écran de la liste, et ses éléments du dessin gardé. Ce que la page range sur lui (data-ecran) ne serait plus montré : retirez-le aussi de la page.'
          : 'Retirer cet écran, et ses éléments avec lui',
      }, 'Supprimer')),
    field('Variable de l\'écran montré', select('vw-screen-var', bound ? bound.id : said, choices, (v) => setWindow(page, { screen: v })), told),
    bound && roleChosen(bound) ? field('Son rôle', select('vw-screen-role', bound.role === 'control' ? 'control' : 'indicator',
      [['indicator', 'Indicateur : le diagramme choisit l\'écran'], ['control', 'Commande : la fenêtre la règle']], (v) => setScreenRole(page, bound, v)),
    isGlobal(bound) ? 'Une variable globale a le même rôle dans toute la vue.' : 'Une variable locale a le même rôle dans toute la vue.') : null,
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

// Ce que la page reprise montre : les éléments du dessin, chacun à sa place et à sa taille, dans l'ordre du modèle ;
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
  for (const it of viewItems(itemsOf(page), vars, fields)) {
    const size = sizeOf(it);
    const e = { id: it.key, item: it.item, x: Number(it.item.x) || 0, y: Number(it.item.y) || 0, w: it.item.w > 0 ? it.item.w : size.w, h: it.item.h > 0 ? it.item.h : size.h };
    const holder = byId.get(inside.get(it.key));
    if (holder) {
      // Dans un conteneur : il le suit — ni écran à lui, ni « hors de la fenêtre ». Dans des onglets, il dit le sien.
      if (holder.kind === 'tabs' && pagesOf(holder).length) e.page = pageIn(it.item, holder);
    } else {
      // Son écran, si la vue l'a : la page ne le montre que sur lui.
      if (screens.some((x) => x.id === it.item.screen)) e.screen = it.item.screen;
      // Tout entier hors de la fenêtre, à ce qu'on sait de sa taille : la page du programme ne le montrait pas.
      e.outside = e.x >= win.w || e.y >= win.h || (e.w > 0 && e.x + e.w <= 0) || (e.h > 0 && e.y + e.h <= 0);
    }
    if (holds(it.decor) || it.decor === 'menu') {
      // Un panneau, des onglets : la page dit ce qu'ils sont, et le module les dessine autour de ce qu'ils contiennent.
      // Une barre de menus de même : le module la dessine et la fait vivre. La variable qui dit l'onglet montré, celle
      // qui reçoit l'article choisi s'y nomment comme celle d'un élément ; un nom que rien ne porte reste écrit.
      const told = decorBinds(it.decor) && typeof it.item.var === 'string' ? it.item.var : '';
      const v = told ? variableOf(vars.filter(it.decor === 'menu' ? saysArticle : saysScreen), told) : null;
      e.decor = it.decor;
      e.said = saidOf(it.item, { variable: v ? said(v) : told });
      if (holds(it.decor)) e.inside = [];
      if (v && !linked.includes(v)) linked.push(v);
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
      (v) => set({ xMode: v === 'time' ? 'time' : null })), 'Le rang de chaque écriture, ou l\'instant où le diagramme l\'a faite.') : null,
    it.style === 'xy' ? field('Repère', select('vi-square', it.props.square ? '1' : '', [['', 'Libre'], ['1', 'Orthonormé']], (v) => set({ square: v === '1' ? true : null })),
      'Orthonormé : une unité a la même longueur sur les deux axes ; un cercle reste un cercle.') : null,
    field('Noms des courbes', textInput('vi-names', it.props.names ?? '', (v) => set({ names: v.replace(/\s+$/, '') }), true),
      'Un par ligne, dans l\'ordre des courbes ; une ligne vide garde le nom d\'office.'));
  // Les autres indicateurs du VI principal que ce graphe peut tracer avec le sien.
  const choices = moreChoices(it, vars, fields);
  if (!choices.length) return;
  const now = moreOf(it, vars, fields).map((v) => v.id);
  put(rootEl, h('div', { class: 'insp-field', 'data-key': 'vi-more' },
    h('span', { class: 'insp-label has-tip', title: 'Les indicateurs du VI principal qui se tracent de la même façon : cochés, ce graphe montre aussi leur courbe.' }, 'Tracer aussi'),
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

// La place et la taille d'un élément, au pixel.
function placeFields(page, it, set) {
  const box = els.get(it.key)?.box;
  const r = box ? rectOf(box) : { x: it.item.x, y: it.item.y, w: it.item.w || 0, h: it.item.h || 0 };
  const whole = (k, label, hint, low, shownValue, empty = false) => field(label, textInput('vi-' + k, shownValue, (v) => {
    const n = Number(String(v).replace(',', '.'));
    if (v.trim() === '' && empty) set({ [k]: null });
    else if (v.trim() !== '' && Number.isFinite(n)) set({ [k]: clamp(Math.round(n), low, k === 'x' || k === 'y' ? 100000 : 10000) });
    else emit('selection');
  }), hint);
  const held = insideOf(page.model).get(it.key);
  return [
    h('div', { class: 'insp-sides' },
      whole('x', 'Gauche', held ? `Son bord gauche, en pixels, compté du bord de l'intérieur de « ${held} ».` : 'Son bord gauche dans la fenêtre, en pixels.', 0, String(it.item.x ?? 0)),
      whole('y', 'Haut', 'Son bord haut.', 0, String(it.item.y ?? 0))),
    h('div', { class: 'insp-sides' },
      whole('w', 'Largeur', `Vide : sa largeur d'office (${r.w} à présent).`, 10, it.item.w > 0 ? String(it.item.w) : '', true),
      whole('h', 'Hauteur', `Vide : celle de son contenu (${r.h} à présent).`, 10, it.item.h > 0 ? String(it.item.h) : '', true)),
    takesKeyboard(it) ? whole('tab', 'Rang de tabulation',
      'La touche Tab passe d\'abord par les éléments qui ont un rang, du plus petit au plus grand, puis par les autres, dans l\'ordre du dessin. Vide : sans rang. '
      + '« Tabulation », dans la barre, les donne au clic.', 1, tabRank(it.item) ? String(tabRank(it.item)) : '', true) : null,
  ];
}

function itemSheet(rootEl, page, it, vars, titleLine) {
  const key = it.key;
  const fields = fieldsOf(page);
  const set = (patch) => patchItem(page, key, patch);
  const text = (k, label, hint, multi = false) => field(label, textInput('vi-' + k, it.props[k] ?? '', (v) => set({ [k]: multi ? v.replace(/\s+$/, '') : v.trim() }), multi), hint);
  const number = (k, label, hint) => field(label, textInput('vi-' + k, it.props[k] ?? '', (v) => {
    const n = Number(String(v).replace(',', '.'));
    if (v.trim() === '') set({ [k]: null });
    else if (Number.isFinite(n)) set({ [k]: n });
    else emit('selection');   // pas un nombre : le champ reprend ce qu'il montrait
  }), hint);
  const name = field('Nom', textInput('vi-id', key, (v) => renameItem(page, key, v)),
    `Son nom dans la vue, et son identifiant dans la page : la feuille de style et le script de la vue le nomment « #${key} ».`);
  const actions = h('div', { class: 'insp-actions' },
    h('button', { type: 'button', 'data-key': 'vi-dup', onclick: () => pasteItems(page, chosenItems(page)) }, 'Dupliquer'),
    h('button', { type: 'button', 'data-key': 'vi-front', onclick: () => reorder(page, [key], true) }, 'Devant'),
    h('button', { type: 'button', 'data-key': 'vi-back', onclick: () => reorder(page, [key], false) }, 'Derrière'),
    h('button', { type: 'button', class: 'danger', 'data-key': 'vi-del', onclick: () => removeItems(page, [key]) }, 'Supprimer'));
  // Son écran, dans une vue qui en a plusieurs ; ce qui le contient, dans une vue qui a des panneaux ou des onglets.
  const where = [screenField(page, [it.item], 'vi-screen'), ...holderFields(page, it)];
  const again = () => emit('selection');
  // Son état et son apparence : grisé, invisible ; ses lettres, son fond, sa bordure (elementfields.js). skip : ce que la
  // fiche montre déjà plus haut.
  const look = (skip = []) => lookFields([it], { write: (patches) => patchItems(page, patches), prefix: 'vi', again, skip });
  if (it.decor) {
    put(rootEl,
      titleLine(DECORS[it.decor], 'vueweb', 'la vue web et son éditeur'),
      h('p', { class: 'insp-kind' }, movesScreen(it.decor) ? 'Mène d\'un écran à l\'autre' : holds(it.decor) ? 'Contient des éléments' : it.decor === 'menu' ? 'Menus de la fenêtre' : 'Décor de la vue'),
      name, where);
    if (it.decor === 'label') {
      put(rootEl,
        text('text', 'Texte', 'Ce qui est écrit dans la fenêtre.', true),
        labelFields(it.props, { set, prefix: 'vi', again }));
    } else if (it.decor === 'frame') {
      put(rootEl, text('text', 'Titre', 'Écrit sur le bord haut du cadre ; vide : un cadre sans titre.'));
    } else if (it.decor === 'panel') {
      const held = withContents(page.model, [key]).size - 1;
      put(rootEl,
        h('p', { class: 'insp-hint', 'data-key': 'vi-held' }, (held ? `Il contient ${held} élément${held > 1 ? 's' : ''}` : 'Il ne contient rien')
          + ' : un élément y entre quand on le lâche dedans, et en sort quand on le lâche dehors. Il se déplace par son bord ou sa barre de titre ; dans son intérieur, on trace un cadre de sélection.'),
        text('text', 'Titre', 'Écrit dans sa barre de titre ; vide : un panneau sans barre de titre.'));
    } else if (it.decor === 'tabs') {
      put(rootEl, tabsFields(page, it, vars, set));
    } else if (it.decor === 'menu') {
      put(rootEl, menuFields(page, it, vars));
    } else if (it.decor === 'image') {
      const files = page.files.map((f) => f.path).filter((p) => IMAGES.test(p));
      const now = it.props.src || '';
      const choices = [['', '(aucune)'], ...files.map((p) => [p, p])];
      if (now && !files.includes(now)) choices.push([now, `${now} (absent du dossier)`]);
      put(rootEl,
        field('Fichier', select('vi-src', now, choices, (v) => set({ src: v })), `Une image du dossier de la vue, ${page.dir} : elle entre dans le programme à la compilation.`),
        h('div', { class: 'insp-actions' }, h('button', { type: 'button', 'data-key': 'vi-import', onclick: () => importImage(page, key) }, 'Importer une image…')),
        text('alt', 'Texte de remplacement', 'Ce que lit un lecteur d\'écran ; vide pour une image de décor.'),
        desktop(page) && now && !DESKTOP_IMAGES.test(now) ? h('p', { class: 'insp-hint warn', 'data-key': 'vi-desktop' },
          'La fenêtre de bureau lit les images PNG, BMP et JPEG : celle-ci n\'y sera pas dessinée, un cadre vide tiendra sa place.') : null);
    } else if (movesScreen(it.decor)) {
      const screens = screensOf(page.model);
      if (!screens.length) {
        put(rootEl, h('p', { class: 'insp-hint warn', 'data-key': 'vi-no-screens' },
          `La vue n'a pas d'écrans : ${it.decor === 'nav' ? 'cette barre n\'a rien à montrer' : 'ce bouton ne mène nulle part'}. « + Écran », au-dessus de la fenêtre, en ajoute un.`));
      }
      if (it.decor === 'goto') {
        const to = typeof it.props.to === 'string' ? it.props.to : '';
        const choices = [['+1', 'L\'écran suivant'], ['-1', 'L\'écran précédent'], ...screens.map((x) => [x.id, `« ${x.title || x.id} »`])];
        if (!choices.some(([id]) => id === to)) choices.unshift([to, to ? `« ${to} » (pas un écran de la vue)` : '(nulle part)']);
        put(rootEl,
          field('Mène à', select('vi-to', to, choices, (v) => set({ to: v })),
            'Un écran de la vue, ou celui qui suit ou précède l\'écran montré : au premier, « précédent » ne se clique pas ; au dernier, « suivant » non plus.'),
          text('text', 'Texte du bouton', 'Ce qui est écrit sur le bouton ; vide : le titre de l\'écran où il mène, « Suivant » ou « Précédent ».'));
      } else {
        put(rootEl,
          field('Sens', select('vi-dir', it.props.dir === 'v' ? 'v' : '', [['', 'En ligne'], ['v', 'En colonne']], (v) => set({ dir: v })),
            'Ses onglets côte à côte, ou l\'un sous l\'autre. Elle en a un par écran de la vue, dans leur ordre, qui porte son titre.'));
      }
    } else {
      put(rootEl,
        field('HTML', textInput('vi-html', it.props.html ?? '', (v) => set({ html: v.replace(/\s+$/, '') }), true),
          `Posé tel quel dans la page, dans une boîte nommée « #${key} ». Un script ne s'y exécute pas : écrivez-le dans perso.js, où « filaire » lit et règle les variables.`),
        desktop(page) ? h('p', { class: 'insp-hint warn', 'data-key': 'vi-desktop' },
          'La fenêtre de bureau n\'a pas de navigateur : ce bloc n\'y sera pas dessiné, un cadre vide tiendra sa place.')
          : h('p', { class: 'insp-hint' }, 'Le canevas le montre habillé par la feuille de style de la vue, avec les images de son dossier, mais inerte : sans script, sans lien, sans rien charger d\'ailleurs. '
            + 'La fenêtre du programme le montre entier.'));
    }
    put(rootEl, look(it.decor === 'label' ? ['size', 'bold'] : []), placeFields(page, it, set), actions);
    return;
  }
  const control = it.control;
  const title = it.loose ? nameOf(it.item.kind, control) : it.v.name;
  const varChoices = [['', '(aucune)'], ...vars.map((v) => [v.id, `${v.name} — ${typeAbbr(v.type)}, ${scopeWord(v)}`])];
  const withGlobals = hasGlobals(page);
  if (it.missing) varChoices.push([it.item.var, `${it.item.var} (absente du VI principal${withGlobals ? ' et des variables globales' : ''})`]);
  const global = !it.loose && isGlobal(it.v);
  put(rootEl,
    titleLine(title, 'vueweb', 'la vue web et son éditeur'),
    h('p', { class: 'insp-kind' }, it.loose ? `${control ? 'Commande' : 'Indicateur'} — sans variable` : `${control ? 'Commande' : 'Indicateur'} — ${typeLabel(it.type)}`),
    it.missing ? h('p', { class: 'insp-hint warn', 'data-key': 'vi-missing' },
      `${withGlobals ? 'Ni le VI principal ni les variables globales du projet n\'ont' : 'Le VI principal n\'a pas'} de variable « ${it.item.var} » à montrer : choisissez-en une autre, ou retirez l'élément.`)
      : it.loose ? h('p', { class: 'insp-hint', 'data-key': 'vi-loose' },
        `Il est dessiné, et ne fait rien : liez-le à une variable du VI principal${withGlobals ? ', ou à une variable globale du projet' : ''}.`) : null,
    global ? h('p', { class: 'insp-hint', 'data-key': 'vi-global' }, it.v.const
      ? 'Une constante du projet : la fenêtre la montre, rien ne la change.'
      : control ? 'Une variable globale du projet : la fenêtre la règle, et tous les VI du projet lisent ce qu\'elle a réglé.'
        : 'Une variable globale du projet : la fenêtre montre ce que les VI du projet y écrivent.') : null,
    name, where,
    field('Variable', select('vi-var', it.loose ? (it.missing ? it.item.var : '') : it.v.id, varChoices, (v) => bindItem(page, key, v)),
      'La variable qu\'il montre, du VI principal ou parmi les globales du projet : une entrée se règle, une sortie se lit ; une variable locale et une globale ont le rôle choisi plus bas.'));
  // Sa forme : celles qui conviennent à sa variable ; sans variable, celles de la palette.
  const forms = it.loose ? (control ? CONTROLS : INDICATORS).map(([kind]) => [kind, nameOf(kind, control)]) : formsFor(it.type, control, fields);
  const formNow = it.loose ? it.item.kind : it.style;
  if (forms.length > 1 || it.unfit) {
    put(rootEl, field('Forme', select('vi-kind', formNow, forms.some(([id]) => id === formNow) ? forms : [...forms, [formNow, FORMS[formNow]]], (v) => set({ kind: v, w: null, h: null })),
      'Ce que l\'élément est dans la fenêtre.'));
  }
  // La forme du modèle ne convient pas à sa variable : il est dessiné sous la forme d'office, que la liste montre. La garder
  // se dit d'un bouton — on ne choisit pas dans une liste la ligne qui y est déjà.
  if (it.unfit) {
    put(rootEl,
      h('p', { class: 'insp-hint warn', 'data-key': 'vi-unfit' },
        `Le modèle demande la forme « ${FORMS[it.item.kind]} », qui ne convient pas à cette variable : l'élément prend la forme « ${nameOf(it.style, control)} ». `
        + 'Gardez-la, ou choisissez-en une autre ci-dessus.'),
      h('div', { class: 'insp-actions' },
        h('button', { type: 'button', 'data-key': 'vi-keep', onclick: () => set({ kind: it.style }) }, `Garder la forme « ${nameOf(it.style, control)} »`)));
  }
  if (it.loose ? ['field', 'text', 'check'].includes(it.item.kind) : roleChosen(it.v)) {
    put(rootEl, field('Rôle', select('vi-role', control ? 'control' : 'indicator', [['indicator', 'Indicateur'], ['control', 'Commande']], (v) => setRole(page, it, v)),
      global ? 'Un indicateur montre ce que les VI du projet écrivent dans la globale ; une commande se règle dans la fenêtre, et les VI la lisent. Elle a le même rôle dans toute la vue.'
        : 'Un indicateur montre ce que le diagramme écrit ; une commande se règle, et le diagramme la lit. Une variable locale a le même rôle dans toute la vue.'));
  }
  put(rootEl,
    text('label', 'Libellé', 'Le nom montré au-dessus de l\'élément ; vide : celui de la variable.'),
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
        global ? 'Quand la valeur change. Sur une variable globale, un bouton commute et ne s\'arme pas : plusieurs VI la lisent, et le premier le désarmerait pour les autres.'
          : 'Quand la valeur change, et si elle revient d\'elle-même : comme dans LabVIEW.'),
      h('p', { class: 'insp-hint', 'data-key': 'vi-action-hint' }, ACTIONS.find(([id]) => id === action)[2] + (isLatch(action) ? ' À lire dans une boucle.' : '')));
    if (isKey(it.style)) put(rootEl, text('text', 'Texte du bouton', 'Ce qui est écrit sur le bouton ; vide : le nom de la variable.'));
  }
  if (type === 'bool' && !isKey(it.style)) {
    put(rootEl, text('onText', 'Texte à vrai', 'Écrit à côté de l\'élément quand la valeur est vraie ; vide : « vrai ».'),
      text('offText', 'Texte à faux', 'Écrit quand elle est fausse ; vide : « faux ».'));
  }
  if (number0) {
    // Les bornes d'une échelle (une barre, un cadran, un bouton rotatif…), ou celles de ce qu'un champ accepte.
    const scaled = hasScale(it.style) || it.style === 'slider';
    put(rootEl,
      formHas(it.style, 'min') ? number('min', 'Minimum', scaled ? 'Le bas de l\'échelle ; vide : 0.' : 'La plus petite valeur que la commande accepte ; vide : celle du type.') : null,
      formHas(it.style, 'max') ? number('max', 'Maximum', scaled ? 'Le haut de l\'échelle ; vide : 100.' : 'La plus grande valeur que la commande accepte ; vide : celle du type.') : null,
      control ? number('step', 'Pas', it.style === 'knob' ? 'Ce qu\'ajoute ou retire un cran ; vide : 1, ou le deux-centième de l\'échelle pour un flottant.' : 'Ce qu\'ajoute ou retire une flèche ; vide : 1.') : null,
      text('unit', 'Unité', 'Écrite après la valeur : V, ms, °C.'),
      isFloatBase(base) ? number('digits', 'Décimales', 'Le nombre de chiffres après la virgule ; vide : autant qu\'il en faut.') : null);
  }
  // Ce que sa forme règle de plus : son sens, sa couleur, ses graduations, ses zones, son repère (elementfields.js).
  if (type && !plot) put(rootEl, extraFields(it, { set, prefix: 'vi', again }));
  if (plot && !it.loose) graphSheet(rootEl, page, it, vars, { set, text, number });
  if (type === 'string') {
    put(rootEl, field('Hauteur', select('vi-lines', it.props.lines > 1 ? '3' : '1', [['1', 'Une ligne'], ['3', 'Plusieurs lignes']],
      (v) => set({ lines: v === '3' ? 3 : null, h: null })), 'Un champ d\'une ligne, ou de plusieurs.'));
  }
  if (control && type && type !== 'bool' && !(isEnum(type) && rank === 0) && !(isCluster(type) && rank === 0 && !isDict(type))) {
    put(rootEl, field('Prise en compte', select('vi-when', it.props.when || (it.style === 'slider' || it.style === 'knob' ? 'input' : 'commit'), WHENS, (v) => set({ when: v })),
      'Quand le programme reçoit la valeur : à chaque frappe ou à chaque pas du glissement, ou à la validation (Entrée, le relâchement).'));
  }
  put(rootEl, look(), placeFields(page, it, set), actions);
}

// Ce qui contient un élément, dans sa fiche : « Dans », parmi les panneaux et les onglets de la vue — rien, tant qu'elle
// n'en a pas d'autre que lui — ; et, dans des onglets, son onglet.
function holderFields(page, it) {
  const byId = namedItems(page.model);
  const own = withContents(page.model, [it.key]);   // lui, et ce qu'il contient : il n'y entre pas
  const holders = [...byId.values()].filter((x) => holds(x.kind) && !own.has(x.id));
  if (!holders.length) return [];
  const holder = byId.get(insideOf(page.model).get(it.key));
  const pages = holder?.kind === 'tabs' ? pagesOf(holder) : [];
  return [
    field('Dans', select('vi-in', holder ? holder.id : '', [['', 'La fenêtre'], ...holders.map((x) => [x.id, `${DECORS[x.kind]} « ${x.id} »`])], (v) => moveInto(page, it.key, v)),
      'Le panneau ou les onglets qui le contiennent : il se déplace, se grise et se cache avec eux, et sa place se compte du bord de leur intérieur. On l\'y dépose aussi à la souris.'),
    pages.length > 1 ? field('Onglet', select('vi-page', pageIn(it.item, holder), pages.map((p) => [p.id, p.title || p.id]), (v) => {
      page.pages.set(holder.id, v);   // le canevas le suit sur son onglet
      patchItem(page, it.key, { page: v });
    }), `L'onglet de « ${holder.id} » où il se voit.`) : null,
  ];
}

// Des onglets, dans leur fiche : celui dont le canevas montre le contenu — son titre, son nom, sa place dans la liste —,
// de quoi en ajouter et en retirer ; où est leur barre ; et la variable qui dit l'onglet montré, par laquelle le
// diagramme le sait ou le choisit — avec les règles de celle des écrans.
function tabsFields(page, it, vars, set) {
  const key = it.key;
  const pages = pagesOf(it.item);
  const current = shownPageOf(page, it.item);
  const k = pages.findIndex((p) => p.id === current);
  const inside = insideOf(page.model);
  const here = withContents(page.model, itemsOf(page).filter((x) => inside.get(x.id) === key && pageIn(x, it.item) === current).map((x) => x.id)).size;
  const fit = vars.filter(saysScreen);
  const said = typeof it.item.var === 'string' ? it.item.var : '';
  const bound = variableOf(fit, said);
  const choices = [['', '(aucune)'], ...fit.map((v) => [v.id, `${v.name} — ${typeAbbr(v.type)}, ${scopeWord(v)}`])];
  if (said && !bound) choices.push([said, `« ${said} » (${variableOf(vars, said) ? 'ni un nombre ni un texte' : 'absente du VI principal' + (hasGlobals(page) ? ' et des variables globales' : '')})`]);
  const told = !bound ? 'Une variable du VI principal ou une variable globale : un nombre — le rang de l\'onglet, à partir de 0 — ou un texte — son nom. '
    + 'Une commande : la fenêtre la règle à chaque changement d\'onglet, et le diagramme change d\'onglet en l\'écrivant. Un indicateur : seul le diagramme choisit l\'onglet.'
    : (bound.type === 'string' ? `Elle vaut le nom de l'onglet montré : « ${current} » pour celui-ci. ` : `Elle vaut le rang de l'onglet montré, à partir de 0 : ${Math.max(0, k)} pour celui-ci. `)
      + (bound.role === 'control' ? 'Une commande : la fenêtre la règle à chaque changement d\'onglet, et le diagramme change d\'onglet en l\'écrivant.'
        : 'Un indicateur : seul le diagramme choisit l\'onglet. Tant qu\'il tourne, la barre d\'onglets ne se clique pas.')
      + ' Une valeur qui ne désigne aucun onglet les laisse où ils sont.';
  return [
    h('p', { class: 'insp-hint', 'data-key': 'vi-pages-count' },
      `${pages.length} onglet${pages.length > 1 ? 's' : ''}. Celui-ci a ${here} élément${here > 1 ? 's' : ''} : un élément y entre quand on le lâche dedans. `
      + 'Un clic sur un onglet, sur le canevas, montre son contenu ; les onglets se déplacent par leur barre ou leur bord.'),
    k < 0 ? null : field('Onglet dessiné', select('vi-pages', current, pages.map((p, n) => [p.id, `${n + 1}. ${p.title || p.id}`]), (v) => showTab(page, key, v)),
      'Celui dont le canevas montre le contenu. Le premier de la liste est celui que la fenêtre du programme montre au départ.'),
    k < 0 ? null : field('Titre de l\'onglet', textInput('vi-pages-title', pages[k].title ?? '', (v) => editTab(page, key, current, { title: v })), 'Écrit sur son onglet ; vide : son nom.'),
    k < 0 ? null : field('Nom de l\'onglet', textInput('vi-pages-id', current, (v) => editTab(page, key, current, { id: v })),
      'Une variable de texte le dit au diagramme par ce nom ; le script de la vue le reçoit à chaque changement (l\'événement « filaire-onglet »).'),
    h('div', { class: 'insp-actions' },
      h('button', { type: 'button', 'data-key': 'vi-pages-add', onclick: () => addTab(page, key) }, 'Ajouter'),
      h('button', { type: 'button', 'data-key': 'vi-pages-first', disabled: k <= 0 ? true : null, title: 'Déplacer cet onglet vers le début de la liste', onclick: () => moveTab(page, key, current, -1) }, 'Vers le début'),
      h('button', {
        type: 'button', 'data-key': 'vi-pages-last', disabled: k < 0 || k === pages.length - 1 ? true : null, title: 'Déplacer cet onglet vers la fin de la liste',
        onclick: () => moveTab(page, key, current, 1),
      }, 'Vers la fin'),
      h('button', {
        type: 'button', class: 'danger', 'data-key': 'vi-pages-del', disabled: pages.length < 2 ? true : null, onclick: () => removeTab(page, key, current),
        title: pages.length < 2 ? 'Des onglets en ont au moins un' : 'Retirer cet onglet, et ce qui est posé sur lui',
      }, 'Supprimer')),
    field('Barre d\'onglets', select('vi-side', sideOf(it.item), [['top', 'En haut'], ['bottom', 'En bas'], ['left', 'À gauche'], ['right', 'À droite'], ['none', 'Cachée']],
      (v) => set({ side: v === 'top' ? null : v })), 'Où sont les onglets. Cachée : seule la variable liée change alors l\'onglet montré.'),
    field('Variable de l\'onglet montré', select('vi-pages-var', bound ? bound.id : said, choices, (v) => set({ var: v })), told),
    bound && roleChosen(bound) ? field('Son rôle', select('vi-pages-role', bound.role === 'control' ? 'control' : 'indicator',
      [['indicator', 'Indicateur : le diagramme choisit l\'onglet'], ['control', 'Commande : la fenêtre la règle']], (v) => setScreenRole(page, bound, v)),
    isGlobal(bound) ? 'Une variable globale a le même rôle dans toute la vue.' : 'Une variable locale a le même rôle dans toute la vue.') : null,
  ];
}

// Une barre de menus, dans sa fiche : l'entrée qu'on règle — un menu, un article, un séparateur : son titre, son nom, son
// état, l'écran où elle mène —, de quoi en ajouter, en déplacer et en retirer ; le bord où la barre est collée ; et la
// variable qui reçoit le nom de l'article choisi.
function menuFields(page, it, vars) {
  const key = it.key;
  const all = entriesOf(it.item);
  const now = shownEntryOf(page, it.item);
  const entry = now?.entry;
  const isMenu = !!now && now.line < 0;
  const named = !!now && !entry.sep;
  // Ce qu'on clique : un article, ou un menu qui n'en a pas.
  const clicked = named && (!isMenu || !unfolds(entry));
  const menus = all.filter((x) => x.line < 0).length;
  const articles = all.filter((x) => x.line >= 0 && !x.entry.sep).length;
  // Ses voisines : les menus de la barre, ou les lignes de son menu.
  const rows = !now ? [] : all.filter((x) => (isMenu ? x.line < 0 : x.menu === now.menu && x.line >= 0));
  const rank = now ? rows.findIndex((x) => x.at === now.at) : -1;
  const pad = '\u00a0\u00a0\u00a0\u00a0';
  const label = (x) => (x.line < 0 ? `${x.menu + 1}. ${menuTitle(x.entry)}` : pad + (x.entry.sep ? '———' : menuTitle(x.entry)));
  const screens = screensOf(page.model);
  const to = named && typeof entry.to === 'string' ? entry.to : '';
  const leads = [['', '(nulle part)'], ['+1', 'L\'écran suivant'], ['-1', 'L\'écran précédent'], ...screens.map((x) => [x.id, `« ${x.title || x.id} »`])];
  if (!leads.some(([id]) => id === to)) leads.push([to, `« ${to} » (pas un écran de la vue)`]);
  const docked = isDocked(it.item, roomOf(page.model, it.item));
  // Sa variable : un texte, en commande — ou qui peut l'être, quand la vue choisit son rôle.
  const fit = vars.filter((v) => saysArticle(v) && (v.role === 'control' || roleChosen(v)));
  const said = typeof it.item.var === 'string' ? it.item.var : '';
  const bound = variableOf(fit, said);
  const other = bound ? null : variableOf(vars, said);
  const choices = [['', '(aucune)'], ...fit.map((v) => [v.id, `${v.name} — ${typeAbbr(v.type)}, ${scopeWord(v)}`])];
  if (said && !bound) {
    choices.push([said, `« ${said} » (${!other ? 'absente du VI principal' + (hasGlobals(page) ? ' et des variables globales' : '') : saysArticle(other) ? 'un indicateur' : 'pas un texte'})`]);
  }
  const idle = bound && bound.role !== 'control';
  const read = 'Le diagramme y lit ce nom, puis la vide pour attendre le choix suivant ; ou une structure d\'événements reçoit chaque choix.';
  const told = !bound
    ? `Une variable de texte du VI principal, ou une variable globale : elle reçoit le nom de l'article qu'on choisit. Il la faut en commande. ${read}`
    : `Elle reçoit le nom de l'article qu'on choisit${clicked ? ` : « ${entry.id} » pour celui-ci` : ''}. ${read}`;
  return [
    h('p', { class: 'insp-hint', 'data-key': 'vi-menu-count' },
      (menus ? `${menus} menu${menus > 1 ? 's' : ''}, ${articles} article${articles > 1 ? 's' : ''}. ` : 'Elle n\'a aucun menu : « + Menu » en ajoute un. ')
      + 'Le canevas déroule le menu qu\'on règle ici ; un clic sur un titre ou sur un article de la barre choisie le règle.'),
    now ? field('Entrée', select('vi-menu-at', now.at, all.map((x) => [x.at, label(x)]), (v) => showEntry(page, key, v)),
      'Le menu, l\'article ou le séparateur que règlent les champs qui suivent. Un menu sans article en est un lui-même : on le clique.') : null,
    named ? field('Titre', textInput('vi-menu-title', entry.title ?? '', (v) => editEntry(page, key, { title: v })), isMenu ? 'Écrit dans la barre ; vide : son nom.' : 'Écrit dans le menu ; vide : son nom.') : null,
    named ? field('Nom', textInput('vi-menu-id', entry.id, (v) => editEntry(page, key, { id: v })), clicked
      ? 'La variable de la barre le reçoit quand on le choisit, et le script de la vue aussi (l\'événement « filaire-menu »). Chaque nom ne sert qu\'une fois dans la barre.'
      : 'Son nom dans la barre, où chaque nom ne sert qu\'une fois, parmi les menus et leurs articles.') : null,
    named ? field('Grisé', select('vi-menu-dimmed', entry.dimmed === true ? '1' : '0', [['1', 'Oui'], ['0', 'Non']], (v) => editEntry(page, key, { dimmed: v === '1' })),
      clicked ? 'Grisé, il se voit et ne se choisit pas.' : 'Grisé, ce menu ne se déroule pas.') : null,
    clicked && (screens.length || to) ? field('Mène à', select('vi-menu-to', to, leads, (v) => editEntry(page, key, { to: v })),
      'Choisi, il mène en plus à cet écran, et la variable de la barre reçoit son nom comme pour tout article. Comme un bouton d\'écran, il est grisé quand il ne mène nulle part : '
      + '« L\'écran suivant », sur le dernier.') : null,
    now && entry.sep ? h('p', { class: 'insp-hint', 'data-key': 'vi-menu-sep' }, 'Un séparateur : un trait entre deux articles.') : null,
    h('div', { class: 'insp-actions' },
      h('button', { type: 'button', 'data-key': 'vi-menu-add', title: 'Ajouter un menu à la barre, après celui-ci', onclick: () => addMenu(page, key) }, '+ Menu'),
      h('button', { type: 'button', 'data-key': 'vi-menu-article', disabled: now ? null : true, title: 'Ajouter un article à ce menu', onclick: () => addArticle(page, key) }, '+ Article'),
      h('button', { type: 'button', 'data-key': 'vi-menu-rule', disabled: now ? null : true, title: 'Ajouter un séparateur à ce menu', onclick: () => addArticle(page, key, true) }, '+ Séparateur')),
    h('div', { class: 'insp-actions' },
      h('button', { type: 'button', 'data-key': 'vi-menu-first', disabled: rank <= 0 ? true : null, title: 'Déplacer cette entrée vers le début', onclick: () => moveEntry(page, key, -1) }, 'Vers le début'),
      h('button', {
        type: 'button', 'data-key': 'vi-menu-last', disabled: rank < 0 || rank === rows.length - 1 ? true : null, title: 'Déplacer cette entrée vers la fin',
        onclick: () => moveEntry(page, key, 1),
      }, 'Vers la fin'),
      h('button', {
        type: 'button', class: 'danger', 'data-key': 'vi-menu-del', disabled: now ? null : true, onclick: () => removeEntry(page, key),
        title: isMenu ? 'Retirer ce menu, et ses articles' : 'Retirer cette ligne du menu',
      }, 'Supprimer')),
    field('Bord', select('vi-dock', dockOf(it.item), [['top', 'En haut'], ['bottom', 'En bas'], ['left', 'À gauche'], ['right', 'À droite']], (v) => setDock(page, key, v)),
      'Le bord où la barre se colle : celui de la fenêtre, ou de l\'intérieur du conteneur où elle est posée. Couchée en haut ou en bas, debout sur un côté ; ses menus se déroulent vers l\'intérieur. '
      + 'Collée, elle suit la taille de ce qui la tient. Plusieurs barres collées se partagent les bords dans l\'ordre du dessin : celle de derrière prend tout son bord, '
      + 'les suivantes ce qui reste (« Derrière », « Devant »).'),
    docked ? null : h('p', { class: 'insp-hint', 'data-key': 'vi-undocked' }, 'Elle n\'est plus collée à son bord : elle garde la place et la taille qu\'on lui a données, et ne suit plus la taille de ce qui la tient.'),
    docked ? null : h('div', { class: 'insp-actions' }, h('button', { type: 'button', 'data-key': 'vi-redock', onclick: () => setDock(page, key, dockOf(it.item)) }, 'La recoller à son bord')),
    field('Variable de l\'article choisi', select('vi-menu-var', bound ? bound.id : said, choices, (v) => bindMenu(page, key, v)), told),
    idle ? h('p', { class: 'insp-hint warn', 'data-key': 'vi-menu-idle' }, `« ${bound.name} » est un indicateur dans cette vue : la barre ne peut pas la régler, et le projet ne se construit pas. Faites-en une commande.`) : null,
    idle ? field('Son rôle', select('vi-menu-role', 'indicator', [['indicator', 'Indicateur : la barre ne règle rien'], ['control', 'Commande : la barre la règle']], (v) => setScreenRole(page, bound, v)),
      isGlobal(bound) ? 'Une variable globale a le même rôle dans toute la vue.' : 'Une variable locale a le même rôle dans toute la vue.') : null,
  ];
}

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
