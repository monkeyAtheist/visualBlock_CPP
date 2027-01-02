// face.js — la face-avant d'un VI (0.59) : ses commandes et ses indicateurs, que l'on dispose, que l'on règle, et par
// lesquels on exécute le VI seul.
//
// Chaque entrée du VI y a sa commande, chaque sortie son indicateur, placés d'office : les commandes à gauche, les
// indicateurs à droite. Un élément que l'on déplace, redimensionne ou règle s'enregistre dans le VI (« panel ») ; une
// variable locale n'y vient que si on l'y pose. Une variable globale du projet s'y pose de même, en commande ou en
// indicateur (le clic droit sur la feuille) : tous les VI du projet la lisent et l'écrivent alors à travers la fenêtre.
//
// Deux modes. « Utiliser » : les commandes se règlent, « Exécuter ce VI » le compile et le lance seul, avec leurs
// valeurs ; pendant qu'il tourne, chaque lecture d'une commande prend sa valeur du moment, et les indicateurs suivent
// ce que le diagramme écrit. « Modifier » : les éléments se choisissent, se déplacent, se redimensionnent ; leur fiche
// les règle.
//
// Les valeurs voyagent entre la page et le programme par l'outil (/api/face/state, /api/face/set), en JSON ; une
// énumération y est son entier, que l'éditeur garde par l'identifiant de sa valeur (toWire, fromWire, dans sheet.js).
//
// Depuis la 0.60, un indicateur peut être un graphe (elements.js, graph.js). Un graphe déroulant montre chaque écriture
// de sa variable : le programme les garde toutes (« traced »), et les rend avec son état (« trails »).
//
// Après la 0.62 (format 48 des VI), deux décors contiennent d'autres éléments : le panneau et les onglets (« Un panneau,
// des onglets », plus bas). On y dépose un élément à la souris, on l'en sort de même ; il se déplace, se grise, se cache
// et se supprime avec eux. Un troisième porte des menus (format 49) : la barre de menus (« Les barres de menus »), que
// l'on règle comme dans une vue web (menuedit.js). Un quatrième est une autre fenêtre du programme (format 56 ; « Les
// fenêtres ») : la feuille les montre toutes, à côté de la sienne ou dessous, et défile jusqu'à elles.
//
// Un élément à soi (« Mes éléments ») s'y pose pièce par pièce, et un groupe d'éléments s'y garde comme sur une IHM (ownmodel.js).

import { h, put, snap, clamp } from './util.js';
import { heldIn } from './held.js';
import {
  S, on, emit, proj, activeDoc, projectType, projectInfo, launching, buildFace, stopJob, showFace, reportError, ensureSignalType, setProjectIhm, openGlobals,
} from './store.js';
import { api } from './api.js';
import { showMenu, toast } from './dialogs.js';
import { programBox, newNotices } from './dialogbox.js';
import { field, fieldGroup, textInput, select, remark, listTools, arrangeButtons } from './fields.js';
import { viewBar, fillBar, barGroup, barButton, barCheck, barGap } from './bar.js';
import { helpButton } from './help.js';
import { addToolbox, renderToolbox } from './toolbox.js';
import { DRAG, elementFamilies, variableRow, drawPalette, droppedOn, comesWith, freeSpot, dropSpot, askVariable, placeAccess } from './elementpalette.js';
import {
  popupsOf, popupSaid, popupFields, popupCaptions, popupTabs, markFront, parentChoices, leavePopups, shiftPopups, placePopup, saysHeld, contentOf, scrollAtEdges,
} from './popupedit.js';
import { sampleType, nameOf } from './viewsheet.js';
import { blockFor, variableFor, piecesApart, viewLike } from './ownmodel.js';
import { ownElements, ownFamily } from './ownelements.js';
import { ownEntries, ownButtons } from './ownsheet.js';
import { openOwn } from './ownpage.js';
import { aligned, axisOf, sized, spread, stepOnGrid, arrangeGroups, arrangeItems } from './viewgeom.js';
import { canTurn, angleOf } from './decor.js';
import { seenAt, seenFrom, leastOf, withinEdges, pullStep, keepCorner, turnFrom } from './turning.js';
import { onPanel, stylesFor, styleOf, WHENS, isPlot, isKey, hasScale, defaultPlot, defaultSize, actionOf, actionsFor, actionHelp, pictureOf } from './elements.js';
import {
  globalRemark, tabTools, placeFields, extraFields, formHas, bornWith, drawnFields, lookFields, labelFields, stateFields, partAt, showPart, markParts, withZones,
} from './elementfields.js';
import { callbackFields, callbackItems, callbackOf, choiceBound } from './callbacks.js';
import { ruleFields } from './ruleedit.js';
import { followed, rulesOf } from './rules.js';
import { formStart } from './treeedit.js';
import { NEW_DESIGN } from './scale.js';
import { keepDocked, thickOf, shownEntryOf, showEntry, entryAt, addMenu, addArticle, firstMenus, saysArticle, entryFields, dockFields } from './menuedit.js';
import { isSignal, newTrail, startTrail } from './plot.js';
import {
  GRID, sheetItems, fillSheet, rectOf, extentOf, toWire, isScalarCluster, noteInput, sendInput, flushInputs, applyState,
  currentOf as sheetCurrent, moreChoices as sheetChoices, moreOf as sheetMore, tracedOf as sheetTraced,
  holds, pagesOf, pageIn, sideOf, holdersOf, faceHolders, saysPage, holdTabs, shownPage, placeOn, originOn, innerOn, holderUnder, withHeld, outermostOf, HOLD_DEPTH, decorSize,
  innerRoom, menusOf, dockOf, dockedRect, isDocked, eachBarRoom, unfoldIn, articleTeller, pageTeller,
  faceTargets, decorKey, shownOf, obey, isPopup, POPUP_MAIN, parentsOf, windowsOf, popupFrame, FREE,
} from './sheet.js';
import { listenGestures, postsInTurn } from './gestures.js';
import { IHM_ZONE, IHM_MIN, IHM_MAX, DECOR_STEMS, panelKey, isItemName } from './doc.js';
import { decorChoice } from './ihmprops.js';
import { variablePath } from './paths.js';
import { pickPath, pickPage, projectDisk, projectFrames } from './pathpick.js';
import { pathOfVariable } from './files.js';
import { splitType, isEnum, isFloatBase, defaultValue, isImage, isSound, isCluster, typeLabel, isIntBase } from './types.js';

const LOOP_MS = 250;   // en continu : le temps laissé entre la fin d'une exécution et la suivante

let root = null;       // #face
let sheet = null;      // la feuille, où sont les éléments
let bar = null;        // sa barre d'outils
let strip = null;      // sous elle, les fenêtres de la face-avant, quand elle en a d'autres que la sienne
let captions = null;   // ce qu'on lit sous chacune, sur la feuille qu'on dispose
let shownDoc = null;   // le VI dont la face-avant est affichée
let drawn = '';        // ce qui était dessiné : rien n'est refait si rien n'a changé
let els = new Map();   // clé de l'élément -> { handle, type, control, box }
let watching = null;   // le VI en cours d'exécution depuis sa face-avant
let latest = null;     // le dernier lancé : l'outil en a encore les images, même quand il a fini
let scroll = null;     // ce qui fait défiler la feuille
let box = null;        // la boîte de dialogue montrée : { doc, id, close }
let notices = null;    // les notifications du VI exécuté, sur sa face-avant (newNotices)
let gestures = null;   // ce que l'utilisateur fait d'un élément du VI qui tourne : un clic, une touche (gestures.js)
const posts = postsInTurn();
const postToProgram = (message) => posts.post(() => api.faceSet(message));

// ------------------------------------------------------------------------------------------------------------------
// Types et valeurs
// ------------------------------------------------------------------------------------------------------------------

// Le type d'une variable tel que l'analyse l'a résolu (une sortie « auto » y a le sien).
function typeOf(doc, v) {
  return proj(doc.project).analysis?.vis?.[doc.name]?.vars?.[v.id]?.type || v.type;
}

const fieldsOf = (doc) => (name) => projectType(doc.project, name)?.fields || [];
// La feuille (sheet.js) est la même pour l'éditeur et pour la page d'un programme à IHM : ici, ce qu'elle retient d'une
// face-avant qui vit est gardé par le document du VI, et ses champs de cluster viennent du projet.
const currentOf = (doc, it) => sheetCurrent(doc, it, fieldsOf(doc));

// ------------------------------------------------------------------------------------------------------------------
// Les éléments d'une face-avant
// ------------------------------------------------------------------------------------------------------------------

// Les éléments du VI : ceux de ses entrées et de ses sorties, ceux des variables locales et des variables globales du
// projet qu'on y a posées, et ses décors.
// Chacun : { key, v, type, control, item (ce qui en est enregistré, ou null), style, props, hidden }. Où l'on n'a rien posé ni
// réglé, ils sont de la famille de design des éléments neufs (doc.js, bareFace).
export function faceItems(doc) {
  const list = sheetItems(doc.variables, doc.panel, (v) => (v.scope === 'global' ? v.type : typeOf(doc, v)), fieldsOf(doc), doc.globals());
  return doc.bareFace ? list.map((it) => ({ ...it, props: { ...it.props, design: NEW_DESIGN } })) : list;
}

// Les variables globales du projet qui peuvent encore se poser sur cette face-avant : celles dont le type s'y montre, qui
// n'y sont pas déjà, et dont l'identifiant n'est pas celui d'une variable du VI (la fenêtre ne les distinguerait pas).
export function faceGlobals(doc) {
  return doc.globals().filter((g) => !doc.variable(g.id) && !doc.panelItem('g:' + g.id) && onPanel(g.type));
}

// Pose une globale sur la face-avant : en commande (la fenêtre la règle) ou en indicateur (elle la montre).
export function placeGlobal(doc, id, control, place = {}) {
  const g = doc.globals().find((x) => x.id === id);
  if (!g || doc.variable(id) || doc.panelItem('g:' + id) || !onPanel(g.type)) return;
  doc.faceMode = 'edit';
  changeFace(doc, () => {
    doc.setPanelItem('g:' + id, { ...place, role: control && !g.const ? 'control' : null, ...bornWith(styleOf(g.type, control, null, fieldsOf(doc))) });
    doc.faceSel = new Set(['g:' + id]);
  });
  emit('selection');
}

// La commande d'une chaîne que lisent, sur le diagramme, des entrées qui attendent un chemin du disque (paths.js) : ce
// qu'elles attendent. Rien pour les autres éléments.
function pathOf(doc, it) {
  if (it.decor || !it.control || it.type !== 'string') return null;
  const p = proj(doc.project);
  // Une globale est lue par tous les VI du projet : c'est leur analyse qui le sait.
  if (it.v.scope === 'global') return pathOfVariable(p.analysis?.globals?.[it.v.id]);
  return variablePath(doc, { blocks: p.blocks, analysis: p.analysis }, it.v.id);
}

// --- Graphes (0.60) : voir sheet.js ---

const moreChoices = (doc, it, items) => sheetChoices(it, items, fieldsOf(doc));
const moreOf = (doc, it, items) => sheetMore(it, items, fieldsOf(doc));
const tracedOf = (doc, items) => sheetTraced(items, fieldsOf(doc));

// Efface ce qu'un graphe déroulant a reçu.
function clearChart(doc, it) {
  for (const o of [it, ...moreOf(doc, it, faceItems(doc))]) doc.faceTrails.delete(o.v.id);
  if (shownDoc === doc) els.get(it.key)?.handle?.set(currentOf(doc, it), false);
}

// Les entrées et les sorties qui n'ont pas d'élément : une référence, un objet, une session.
export function faceLess(doc) {
  return doc.variables.filter((v) => v.scope !== 'local' && !onPanel(typeOf(doc, v)));
}

// Pourquoi ce VI ne s'exécute pas seul ; vide s'il le peut.
export function faceRefusal(doc) {
  if (doc.cls) return 'Un membre de classe a besoin d\'un objet : il ne s\'exécute pas seul. Appelez-le depuis un VI.';
  const vi = proj(doc.project).analysis?.vis?.[doc.name];
  if (vi?.generic) return 'Un VI générique ne s\'exécute pas seul : son type T vient de chaque appel. Appelez-le depuis un VI.';
  if (vi?.interface?.form) return 'Ce VI reçoit ses valeurs sous une forme variadique du C++ : il ne s\'exécute pas seul.';
  return '';
}

// ------------------------------------------------------------------------------------------------------------------
// Un panneau, des onglets (format 48) : les décors qui contiennent d'autres éléments
// ------------------------------------------------------------------------------------------------------------------
//
// Comme dans une vue web (designer.js), dont la feuille a le même dessin (sheet.js). Un élément — celui d'une variable,
// un décor — dit ce qui le contient (« in » : l'identifiant du panneau, des onglets) et, dans des onglets, son onglet
// (« page ») ; sa place se compte du coin de leur intérieur. Ce qui se fait d'un conteneur se fait de ce qu'il contient :
// le déplacer, le supprimer. D'onglets, la feuille montre un contenu à la fois : ce qui est sur un autre onglet ne se
// choisit pas tant qu'on ne le voit pas.

// Ce qui contient quoi sur cette face-avant : clé d'un élément -> clé de son conteneur (les règles : holdersOf).
const insideOf = (doc) => faceHolders(faceItems(doc));
// Sur la feuille, ce qu'elle sait dire de ses boîtes (sheet.js) : la place d'une balise, où qu'elle soit posée ; le coin
// d'où se compte la place d'une boîte — celui de la feuille, ou celui de l'intérieur de son conteneur — ; l'intérieur
// qu'un conteneur montre ({ key, page, hold, x, y, w, h }) ; le conteneur que vise un point de la fenêtre du navigateur.
const placeOf = (node) => placeOn(sheet, node);
const originOf = (box) => originOn(sheet, box);
const innerOf = (box) => innerOn(sheet, els, box);
const holderAt = (clientX, clientY, skip) => holderUnder(sheet, els, clientX, clientY, skip);
// Ce qui est posé sur un onglet qu'on ne voit pas : dessiné, mais caché.
const unseen = (e) => !!e.box.closest('.fd-hold[hidden]');

// Ce que dit un geste refusé parce qu'il mettrait un conteneur trop profond.
const TOO_DEEP = `Un élément a ${HOLD_DEPTH} conteneurs au plus autour de lui, l'un dans l'autre : rien n'a changé.`;

// Pose des éléments ailleurs, d'un seul geste. moves : [{ key, x, y, into, page }] — la place de chacun, comptée d'où il
// est posé ; into : la clé du conteneur où il va (page : son onglet), '' pour la feuille, rien s'il reste où il est.
// Refusé, et rien ne change, si l'un d'eux aurait alors trop de conteneurs autour de lui. Rend vrai si c'est fait.
function rehome(doc, moves) {
  if (!moves.length) return false;
  const to = new Map(moves.filter((m) => m.into !== undefined).map((m) => [m.key, m.into]));
  const items = faceItems(doc).filter((it) => !it.hidden);
  const kinds = new Map(items.map((it) => [it.key, it.decor || '']));
  const said = (it) => (to.has(it.key) ? to.get(it.key) : typeof it.item?.in === 'string' && it.item.in ? 'd:' + it.item.in : '');
  const wanted = items.map((it) => ({ id: it.key, kind: it.decor || '', in: said(it) || undefined }));
  const fits = holdersOf(wanted);
  if (wanted.some((x) => x.in && holds(kinds.get(x.in)) && fits.get(x.id) !== x.in)) {
    toast(TOO_DEEP, 'error');
    return false;
  }
  changeFace(doc, () => {
    for (const m of moves) {
      const patch = withinEdges(els.get(m.key), m.x, m.y);
      if (m.into !== undefined) Object.assign(patch, { in: m.into ? m.into.slice(2) : null, page: m.into && m.page ? m.page : null });
      doc.setPanelItem(m.key, patch);
    }
  });
  return true;
}

// Met un élément dans un conteneur, ou sur la feuille (target vide), depuis sa fiche : à la même place sur la feuille si
// le conteneur s'y voit et qu'elle tombe dans son intérieur ; sinon près de son coin.
function moveInto(doc, key, target) {
  const el = els.get(key);
  const to = target ? els.get(target) : null;
  if (!el || (target && !to)) return;
  const inner = to && !unseen(to) ? innerOf(to.box) : null;
  const at = placeOf(el.box);
  let place = { x: 2 * GRID, y: 2 * GRID };
  if (!target) place = { x: at.x, y: at.y };
  else if (inner && at.x >= inner.x && at.y >= inner.y && at.x < inner.x + inner.w - GRID && at.y < inner.y + inner.h - GRID) place = { x: at.x - inner.x, y: at.y - inner.y };
  if (!rehome(doc, [{ key, into: target, page: to?.it.decor === 'tabs' ? shownPage(to.box) : '', ...place }])) emit('selection');   // refusé : la fiche redit où il est
}

// Sort des éléments de leur conteneur : chacun va là où son conteneur est posé — dans le conteneur d'au-dessus, ou sur la
// feuille —, sans bouger sur la feuille.
function moveOut(doc, keys) {
  const inside = insideOf(doc);
  rehome(doc, outermostOf(inside, keys).filter((k) => els.has(k) && els.has(inside.get(k))).map((k) => {
    const holder = els.get(inside.get(k));
    const up = els.get(inside.get(holder.it.key));
    const at = placeOf(els.get(k).box);
    const base = originOf(holder.box);
    return { key: k, into: up ? up.it.key : '', page: up?.it.decor === 'tabs' ? pageIn(holder.it.item, up.it.item) : '', x: at.x - base.x, y: at.y - base.y };
  }));
}

// --- Les onglets d'un décor « onglets » ---
//
// Des onglets disent leur liste (« pages » : un nom et un titre chacun), dans l'ordre : le premier est celui qu'on voit
// au départ. Chaque élément posé dedans dit le sien (« page ») ; sans le dire, il est sur le premier. Le nom d'un onglet
// est celui qu'une variable de texte dit au diagramme.

// Au plus, comme le cœur et l'éditeur d'une vue.
const PAGES_MAX = 100;

// Le nom d'un onglet neuf : « onglet3 » pour le troisième, ou le premier nom libre après lui.
function freeTab(item) {
  const taken = new Set(pagesOf(item).map((p) => p.id));
  for (let k = taken.size + 1; ; k++) {
    if (!taken.has('onglet' + k)) return 'onglet' + k;
  }
}

// Montre le contenu d'un onglet sur la feuille qu'on dispose ; ce qui était choisi et ne s'y voit plus ne l'est plus.
function showTab(doc, key, id) {
  const e = els.get(key);
  if (!e?.tabs || shownPage(e.box) === id) return;
  e.tabs.show(id, false);
  paintSelection();
  emit('selection');   // la fiche dit l'onglet qu'on voit
}

// Ajoute un onglet, après les autres, et le montre.
function addTab(doc, key) {
  const now = doc.panelItem(key);
  if (now?.kind !== 'tabs') return;
  if (pagesOf(now).length >= PAGES_MAX) {
    toast(`Des onglets en ont ${PAGES_MAX} au plus.`, 'error');
    return;
  }
  changeFace(doc, () => {
    const item = doc.panelItem(key);
    const id = freeTab(item);
    item.pages = [...pagesOf(item), { id, title: `Onglet ${id.slice(6)}` }];
    doc.facePages.set(key, id);
  });
}

// Change le titre d'un onglet, ou son nom ({ id, title }) : ce qui est posé sur lui le suit. Un nom qui ne convient pas
// est refusé, et dit pourquoi.
function editTab(doc, key, id, patch) {
  const now = doc.panelItem(key);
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
  changeFace(doc, () => {
    const item = doc.panelItem(key);
    const list = pagesOf(item);
    const p = list.find((x) => x.id === id);
    if ('title' in patch) {
      if (String(patch.title).trim()) p.title = String(patch.title).trim();
      else delete p.title;
    }
    if (name !== id) {
      p.id = name;
      for (const other of doc.panel) {
        if (other.in === item.id && other.page === id) other.page = name;
      }
      if (doc.facePages.get(key) === id) doc.facePages.set(key, name);
    }
    item.pages = list;
  });
  return name;
}

// Déplace un onglet dans la liste. Ce qui ne disait pas son onglet était sur le premier : il le dit, pour y rester quand
// le premier change.
function moveTab(doc, key, id, by) {
  const now = doc.panelItem(key);
  const k = now?.kind === 'tabs' ? pagesOf(now).findIndex((p) => p.id === id) : -1;
  if (k < 0 || k + by < 0 || k + by >= pagesOf(now).length) return;
  changeFace(doc, () => {
    const item = doc.panelItem(key);
    const list = pagesOf(item);
    for (const other of doc.panel) {
      if (other.in === item.id && !list.some((p) => p.id === other.page)) other.page = list[0].id;
    }
    list.splice(k + by, 0, ...list.splice(k, 1));
    item.pages = list;
  });
}

// Retire un onglet, et ce qui est posé sur lui. Le dernier ne se retire pas : des onglets en ont au moins un. Le geste
// s'annule.
function removeTab(doc, key, id) {
  const now = doc.panelItem(key);
  const pages = now?.kind === 'tabs' ? pagesOf(now) : [];
  const k = pages.findIndex((p) => p.id === id);
  if (k < 0 || pages.length < 2) return;
  const items = faceItems(doc);
  const inside = faceHolders(items);
  const on = items.filter((it) => inside.get(it.key) === key && pageIn(it.item, now) === id).map((it) => it.key);
  let gone = 0;
  changeFace(doc, () => {
    const out = discard(doc, on);
    gone = out.length;
    // Une entrée, une sortie retirée avec son onglet n'y reviendra pas : elle se remettra à sa place d'office.
    for (const other of doc.panel) {
      if (out.includes(panelKey(other)) && other.hidden) for (const q of ['in', 'page', 'x', 'y']) delete other[q];
    }
    const item = doc.panelItem(key);
    item.pages = pages.filter((p) => p.id !== id);
    doc.facePages.set(key, item.pages[Math.min(k, item.pages.length - 1)].id);
    doc.faceSel = new Set([...doc.faceSel].filter((chosen) => !out.includes(chosen)));
  });
  emit('selection');
  if (gone) toast(`L'onglet est retiré, avec ${gone > 1 ? `ses ${gone} éléments` : 'son élément'}. Ctrl+Z le rend.`, 'info', 6000);
}

// ------------------------------------------------------------------------------------------------------------------
// Les barres de menus (format 49)
// ------------------------------------------------------------------------------------------------------------------
//
// Une barre se colle au bord de ce qui la tient, comme dans une vue web : l'intérieur d'un panneau ou d'onglets ; sur
// la feuille, la fenêtre du programme, quand cette face-avant en est l'IHM — la zone qu'elle lui donne. Sinon la
// feuille n'a pas de bord : la barre y reste où on la pose. Choisir un article dit son nom à la variable de la barre
// (« menuVar ») : une commande de texte de cette face-avant.

// Les barres de la face-avant, dans l'ordre du dessin, chacune avec sa pièce (eachBarRoom, sheet.js) — rien, sur une
// feuille sans fenêtre. visit(barre, pièce, où) la range s'il y a lieu, et dit si elle y est collée ; où : ce qui la
// tient et son onglet, en un texte.
function barRooms(doc, visit) {
  const items = faceItems(doc).filter((it) => !it.hidden);
  const byKey = new Map(items.map((it) => [it.key, it]));
  const inside = faceHolders(items);
  const holderOf = (item) => byKey.get(inside.get(panelKey(item)));
  const zone = frameOf(doc);
  const together = (a, b) => {
    const holder = holderOf(a);
    return holder === holderOf(b) && (holder?.decor !== 'tabs' || pageIn(a, holder.item) === pageIn(b, holder.item));
  };
  eachBarRoom(items.filter((it) => it.decor === 'menu').map((it) => it.item), (item) => (holderOf(item) ? innerRoom(holderOf(item).item) : zone), together,
    (item, room) => visit(item, room, `${inside.get(panelKey(item)) || (zone ? 'zone' : '')}\n${item.page || ''}`));
}

// La pièce d'une barre, d'après la face-avant telle qu'elle est ; rien : elle n'a pas de bord où se coller.
function roomOf(doc, item) {
  let found = null;
  barRooms(doc, (bar, room) => {
    if (bar === item) found = room;
    return !!room && isDocked(bar, room);
  });
  return found;
}

// Un geste sur la face-avant, qui s'annule. Tous passent par ici : une barre de menus collée à son bord y reste
// (keepDocked, menuedit.js), et la variable qu'aucune barre, qu'aucun onglet ne nomme plus s'en va si elle n'était ici
// que pour eux (dropTeller).
function changeFace(doc, fn) {
  doc.change(() => {
    const told = () => new Set(doc.panel.flatMap((item) => [item.menuVar, item.pageVar, ...followed(item)]).filter(Boolean));
    const before = told();
    if (doc.panel.some((item) => item.kind === 'menu')) keepDocked((visit) => barRooms(doc, visit), () => fn(doc));
    else fn(doc);
    for (const id of doc.panel.flatMap(followed)) placeTeller(doc, id, 'indicator');
    const after = told();
    for (const id of before) {
      if (!after.has(id)) dropTeller(doc, id);
    }
  });
}

// Ce que la face-avant dit d'une barre à l'éditeur de ses menus (menuedit.js). L'entrée que sa fiche règle — un menu,
// un article, un séparateur — est retenue par le document (doc.faceMenus) ; tant que la barre est seule choisie, la
// feuille déroule le menu de cette entrée, et un clic y en choisit une autre.
const menuHost = (doc) => ({
  prefix: 'fa',
  picked: doc.faceMenus,
  item: (key) => {
    const item = doc.panelItem(key);
    return item?.kind === 'menu' ? item : null;
  },
  change: (fn) => changeFace(doc, fn),
  room: (item) => roomOf(doc, item),
  again: showChosen,
});

// Une barre de menus de plus, choisie : collée en haut de la fenêtre du programme si cette face-avant en est l'IHM,
// sinon là où l'on a cliqué.
function addBar(doc, place) {
  doc.faceMode = 'edit';
  changeFace(doc, () => {
    const item = doc.addPanelDecor('menu', { ...place, w: 320, h: 30, menus: firstMenus(), ...bornWith('menu') });
    const room = roomOf(doc, item);
    if (room) Object.assign(item, dockedRect(item, room));
    doc.faceSel = new Set(['d:' + item.id]);
  });
  emit('selection');
}

// La variable qui reçoit le nom de l'article choisi est une commande de cette face-avant. Une variable locale, une
// variable globale du projet qu'on n'y a pas posée y vient sans se montrer (« hidden ») : c'est la barre qui la règle.
// Le menu de la feuille la montre, si on le veut (« Remettre ») ; sinon, elle s'en va avec la dernière barre qui la
// nomme. De même celle qu'un réglage suit (« Suit une valeur », ruleedit.js), que le diagramme écrit : un indicateur.
const tellerKey = (doc, id) => (doc.variable(id) ? 'v:' : 'g:') + id;
const placedByChoice = (doc, id) => !doc.variable(id) || doc.variable(id).scope === 'local';
function placeTeller(doc, id, role = 'control') {
  if (!doc.variable(id) && !doc.globals().some((g) => g.id === id)) return;
  if (placedByChoice(doc, id) && !doc.panelItem(tellerKey(doc, id))) doc.setPanelItem(tellerKey(doc, id), { ...(role === 'control' ? { role } : {}), hidden: true, ...bornWith('field') });
}
function dropTeller(doc, id) {
  if (placedByChoice(doc, id) && doc.panelItem(tellerKey(doc, id))?.hidden) doc.dropPanelItem(tellerKey(doc, id));
}

// Lie une barre à la variable qui recevra le nom de l'article choisi ; '' : à aucune.
function bindMenu(doc, key, id) {
  changeFace(doc, () => {
    if (id) placeTeller(doc, id);
    doc.setPanelItem(key, { menuVar: id });
  });
}

// Crée la variable d'une barre : une variable locale de texte, et sa lecture sur le diagramme.
function newTeller(doc, key) {
  let made = null;
  changeFace(doc, () => {
    made = doc.addVariable({ name: doc.uniqueVariableName('article'), type: 'string', scope: 'local', default: '' });
    placeAccess(doc, made, 'read');
    placeTeller(doc, made.id);
    doc.setPanelItem(key, { menuVar: made.id });
  });
  emit('selection');
  toast(`« ${made.name} » est créée, une variable locale de texte. Sa lecture est posée sur le diagramme, sous le reste : elle rend le nom de l'article choisi.`, 'info', 9000);
}

// ------------------------------------------------------------------------------------------------------------------
// Les fenêtres (format 56)
// ------------------------------------------------------------------------------------------------------------------
//
// Comme dans une vue web (designer.js, popupedit.js), le programme en a d'autres que la sienne : des décors (« popup ») qui
// contiennent des éléments, et qui s'ouvrent et se ferment pendant qu'il tourne. La feuille les montre toutes, à côté de celle
// du programme — la zone que sa fenêtre montre — ou dessous : leur place sur la feuille n'est que pour l'éditeur. L'une d'elles
// est la fenêtre courante (doc.faceFront, le nom de son décor ; '' : la feuille) : celle où l'on a cliqué, où arrive un clic
// dans la palette.
//
// Le labo (« Exécuter ce VI ») les laisse sur la feuille, où tout se règle et se lit : une fenêtre fermée y est pâle. Sa croix la
// ferme, et le VI l'apprend comme dans son programme ; ce qui l'ouvre dans la feuille est ce qui l'ouvrirait à l'écran : le
// diagramme.

const popupOf = (doc, id) => popupsOf(doc.panel).find((x) => x.id === id) || null;
const frontOf = (doc) => (popupOf(doc, doc.faceFront) ? doc.faceFront : '');
// Ce que nomme l'onglet de la fenêtre du programme : elle, quand cette face-avant en est l'IHM ; la feuille, sinon.
const mainSaid = (doc) => (ihmOn(doc) ? 'Programme' : 'Feuille');

// La fenêtre courante suit ce qu'on choisit : celle où tout cela est posé, ou celle qu'on a choisie.
function followFront(doc) {
  if (!doc.faceSel.size) return;
  const items = faceItems(doc);
  const within = windowsOf(items.map((it) => ({ id: it.key, kind: it.decor })), faceHolders(items));
  const all = new Set([...doc.faceSel].filter((key) => els.has(key)).map((key) => (isPopup(els.get(key).it.decor) ? key : within.get(key) || '').slice(2)));
  if (all.size === 1) doc.faceFront = [...all][0];
}

// Ce qu'on voit de la feuille, et ce qu'on y voit d'un rectangle.
function viewed() {
  const r = sheet.getBoundingClientRect();
  const view = scroll.getBoundingClientRect();
  const x = Math.max(0, view.left - r.left);
  const y = Math.max(0, view.top - r.top);
  return { x, y, w: view.right - r.left - x, h: view.bottom - r.top - y };
}
function seenOf(r, view = viewed()) {
  const x = Math.max(r.x, view.x);
  const y = Math.max(r.y, view.y);
  return { x, y, w: Math.max(0, Math.min(r.x + r.w, view.x + view.w) - x), h: Math.max(0, Math.min(r.y + r.h, view.y + view.h) - y) };
}

// L'intérieur de la fenêtre où arrive ce qu'on pose d'un clic ; rien : la feuille. C'est la fenêtre courante, ou celle dont on
// voit le plus, si l'on ne voit plus rien d'elle.
function homeOf(doc) {
  const view = viewed();
  const boxOf = (id) => els.get('d:' + id)?.box;
  const places = new Map([['', frameOf(doc) || view], ...popupsOf(doc.panel).filter((x) => boxOf(x.id)).map((x) => [x.id, placeOf(boxOf(x.id))])]);
  const area = (id) => {
    const r = seenOf(places.get(id), view);
    return r.w * r.h;
  };
  let id = places.has(frontOf(doc)) ? frontOf(doc) : '';
  if (!area(id)) id = [...places.keys()].reduce((best, k) => (area(k) > area(best) ? k : best), id);
  return id ? innerOf(boxOf(id)) : null;
}

// La fenêtre que vise un point de celle du navigateur : { key, x, y, w, h }, son nom et son intérieur sur la feuille ; rien :
// la feuille.
function windowAt(doc, e) {
  for (const node of document.elementsFromPoint(e.clientX, e.clientY)) {
    const box = node.closest?.('.decor-popup');
    if (!box || !sheet.contains(box)) continue;
    const inner = innerOf(box);
    return { ...inner, key: inner.key.slice(2) };
  }
  const z = frameOf(doc);
  const at = sheetPoint(e);
  return z && at.x >= z.x && at.y >= z.y && at.x < z.x + z.w && at.y < z.y + z.h ? { ...z, key: POPUP_MAIN } : null;
}

// Ajoute une fenêtre, et la choisit. D'un clic, elle est à part, à une place libre de la feuille. Lâchée (at), elle reste où
// elle tombe ; lâchée sur une fenêtre (over : windowAt), elle en dépend, et s'y ouvrira là.
function addPopup(doc, at = null, over = null) {
  if (turning(doc)) return;
  const z = frameOf(doc);
  const taken = [...(z ? [z] : []), ...[...els.values()].filter((e) => e.box.parentNode === sheet).map((e) => rectOf(e.box))];
  let item = null;
  posed(doc, () => {
    item = doc.addPanelDecor('popup', bornWith('popup'));
    item.text = `Fenêtre ${item.name.slice(DECOR_STEMS.popup.length)}`;
    placePopup(item, {
      drop: at && ((size) => dropSpot(at, size)), over, taken,
      room: { left: z ? z.x : 2 * GRID, top: z ? z.y : 2 * GRID, across: Math.max(640, z ? z.w : 0) },
    });
    return 'd:' + item.id;
  });
  if (over) toast(saysHeld(item, over, doc.panel), 'info', 7000);
}

// Passe à une fenêtre ('' : celle du programme, ou la feuille) : la feuille défile jusqu'à elle ; qu'on dispose, elle la choisit.
function showPopup(doc, id) {
  doc.faceFront = id;
  doc.faceSel = new Set(id && doc.faceMode === 'edit' ? ['d:' + id] : []);
  showChosen();
  const z = frameOf(doc);
  if (id) els.get('d:' + id)?.box.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  else scroll.scrollTo(z ? Math.max(0, z.x - 2 * GRID) : 0, z ? Math.max(0, z.y - 2 * GRID) : 0);
}

// Ce que les menus proposent pour les fenêtres : celles de la face-avant, pour y passer (list) ; de quoi en ajouter ; et de quoi
// retirer l'une d'elles — la fenêtre courante, ou celle dont c'est l'onglet (id).
function popupMenu(doc, id = frontOf(doc), list = true) {
  const popups = popupsOf(doc.panel);
  return [
    ...(list && popups.length ? [{ label: ihmOn(doc) ? 'La fenêtre du programme' : 'La feuille', checked: !frontOf(doc), action: () => showPopup(doc, '') },
      ...popups.map((x) => ({ label: popupSaid(x, popups), checked: x.id === frontOf(doc), action: () => showPopup(doc, x.id) })), '-'] : []),
    { key: 'm-face-popup-add', label: 'Ajouter une fenêtre', action: () => addPopup(doc) },
    '-',
    { key: 'm-face-popup-del', label: 'Supprimer la fenêtre', danger: true, disabled: !id, action: () => removeItems(doc, ['d:' + id]) },
  ];
}

// Les fenêtres de la face-avant, au-dessus de la feuille : un onglet chacune — la fenêtre courante est marquée
// (paintSelection) —, puis de quoi en ajouter une. Une face-avant qui n'en a pas n'a cette rangée que si elle est l'IHM du
// programme, et qu'on la dispose.
function renderPopups() {
  const doc = shownDoc;
  if (!doc || heldIn(strip, renderPopups)) return;
  const popups = popupsOf(doc.panel);
  const editing = doc.faceMode === 'edit';
  strip.hidden = !popups.length && !(editing && ihmOn(doc));
  strip.firstElementChild.replaceChildren(...popupTabs(popups, { front: frontOf(doc), main: mainSaid(doc), go: (id) => showPopup(doc, id), add: editing ? () => addPopup(doc) : null }));
  paintOpen(doc);
}

// Ce qu'on lit sous chaque fenêtre de la feuille qu'on dispose. size : la taille de celle qu'on tire, par son nom.
function drawCaptions(doc, size = {}) {
  captions?.replaceChildren(...popupCaptions(doc.panel, { boxOf: (item) => els.get('d:' + item.id)?.box, front: frontOf(doc), size }));
}

// Qui est ouverte, quand la feuille sert : une fenêtre l'est quand le diagramme l'a ouverte, ou dès le départ, et que toutes
// celles dont elle dépend le sont. Les autres sont pâles, et leur onglet pointillé. follow : le programme vient de le dire ; celle
// qui s'ouvre se montre.
function paintOpen(doc, follow = false) {
  const editing = doc.faceMode === 'edit';
  const up = parentsOf(doc.panel);
  const said = (id) => els.get('d:' + id)?.it.item.shown === true;
  const open = (id) => {
    for (let k = id; k && k !== POPUP_MAIN; k = up.get(k)) if (!said(k)) return false;
    return true;
  };
  let came = null;
  for (const id of up.keys()) {
    const box = els.get('d:' + id)?.box;
    if (!box) continue;
    const shut = !editing && !open(id);
    if (follow && !shut && box.classList.contains('fw-shut')) came = box;
    box.classList.toggle('fw-shut', shut);
    box.title = shut ? 'Fermée : elle s\'ouvre quand le diagramme l\'ouvre' : '';
    strip.querySelector(`[data-popup="${CSS.escape(id)}"]`)?.classList.toggle('shut', shut);
  }
  came?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
}

// La croix d'une fenêtre, pendant que le VI tourne dans le labo : il l'apprend comme dans son programme — elle n'est plus
// ouverte, puis « fenêtre fermée ».
function shutPopup(doc, key) {
  const e = els.get(key);
  if (watching !== doc || !S.job.running || !e || e.box.classList.contains('fw-shut')) return;
  postToProgram({ id: `#${key.slice(2)}.shown`, value: false }).catch(() => { /* le VI vient de finir */ });
  gestures.shut(key);
}

// ------------------------------------------------------------------------------------------------------------------
// La vue
// ------------------------------------------------------------------------------------------------------------------

export function initFace() {
  root = document.getElementById('face');
  notices = newNotices(root, (id) => {
    api.faceAnswer({ notice: id }).catch(() => { /* le programme n'est plus là */ });
  });
  bar = viewBar('La face-avant');
  bar.classList.add('face-bar');
  sheet = h('div', { class: 'face-sheet', tabindex: '0' });
  strip = h('div', { class: 'vd-strip face-strip', hidden: true }, h('div', { class: 'vd-screens vd-popups', role: 'tablist', 'aria-label': 'Les fenêtres du programme' }));
  scroll = h('div', { class: 'face-scroll' }, sheet);
  root.append(bar, strip, scroll);
  // La feuille d'un VI se retrouve où on l'avait laissée.
  scroll.addEventListener('scroll', () => {
    if (shownDoc) shownDoc.faceScroll = [scroll.scrollLeft, scroll.scrollTop];
  });
  sheet.addEventListener('pointerdown', onSheetDown);
  sheet.addEventListener('contextmenu', onContext);
  sheet.addEventListener('click', (e) => {
    const cross = e.target.closest('.fd-popup-close');
    if (cross && mine() && mine().faceMode !== 'edit') shutPopup(mine(), cross.closest('.decor-popup').dataset.key);
  });
  strip.addEventListener('contextmenu', (e) => {
    const doc = mine();
    const { popup } = e.target.closest('.vd-popup')?.dataset || {};
    if (!doc) return;
    e.preventDefault();
    if (popup !== undefined && doc.faceMode === 'edit') showMenu(e.clientX, e.clientY, popupMenu(doc, popup, false));
  });
  sheet.addEventListener('dragover', (e) => {
    if (!mine() || turning(mine()) || !e.dataTransfer.types.includes(DRAG)) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = 'copy';
  });
  // Ce qu'on vient de poser depuis la palette a le clavier : les flèches le déplacent, Suppr le retire.
  const posing = (...what) => {
    pose(mine(), ...what);
    sheet.focus({ preventScroll: true });
  };
  sheet.addEventListener('drop', (e) => {
    const spec = mine() ? droppedOn(e) : null;
    if (spec) posing(spec, sheetPoint(e), isPopup(spec.kind) ? windowAt(mine(), e) : holderAt(e.clientX, e.clientY));
  });
  addToolbox({
    id: 'face', title: 'Éléments', search: 'Rechercher un élément',
    when: () => !!activeDoc()?.face,
    draw: (el, query) => {
      const doc = activeDoc();
      drawPalette(el, query, paletteFamilies(doc), { page: [doc.project, doc.name], off: turning(doc) || doc.faceLoop, pose: (spec) => posing(spec) });
    },
  });
  // Le VI qui tourne reçoit les gestes qu'il attend, comme dans la fenêtre de son programme ; pas ceux qui disposent sa
  // face-avant, ni ceux qu'on fait sur une autre.
  gestures = listenGestures({
    zone: () => (watching && watching === shownDoc && watching.faceMode !== 'edit' ? sheet : null), among: true,
    targetsOf: (key) => faceTargets(key, faceItems(watching)), keyOf: decorKey, settled: posts.settled, send: postToProgram,
  });
  for (const evt of ['active', 'doc', 'analysis', 'state']) on(evt, () => render());
  on('job', onJob);
}

const mine = () => (shownDoc && shownDoc === activeDoc() && shownDoc.face ? shownDoc : null);

// Dessine la face-avant du VI affiché, si elle est montrée.
export function render(force = false) {
  const doc = activeDoc();
  const came = !!doc?.face && doc !== shownDoc;
  const next = doc && doc.face ? doc : null;
  if (next !== shownDoc) notices.clear();
  shownDoc = next;
  root.hidden = !shownDoc;
  syncBox();
  if (!shownDoc) {
    drawn = '';
    return;
  }
  renderBar();
  const items = faceItems(shownDoc);
  // Ce dont dépend le dessin : les éléments, leurs types et leurs réglages, le mode, les types du projet.
  const signature = JSON.stringify([shownDoc.project, shownDoc.name, shownDoc.faceMode,
    items.map((it) => [it.key, it.type, it.control, it.v?.name, it.v?.base, it.item, pathOf(shownDoc, it)?.kind]), projectInfo(shownDoc.project)?.types,
    isMain(shownDoc) ? shownDoc.ihm : null, webView(shownDoc)]);
  if (!force && !came && signature === drawn) {
    paintSelection();
    return;
  }
  drawn = signature;
  const [left, top] = (came ? shownDoc.faceScroll : [scroll.scrollLeft, scroll.scrollTop]) || [0, 0];
  build(items);
  scroll.scrollTo(left, top);   // la feuille, le temps d'être refaite, a pu être plus courte
}

// Les pixels d'une image de cette face-avant, by fois plus petite : le programme les donne, ou, quand il a fini, l'outil, à qui
// il les laisse. Avant que le VI relancé en ait écrit une, et une fois qu'un autre a tourné, c'est la dernière qu'on a vue.
async function pictureFor(doc, id, by) {
  if (doc === latest) {
    try {
      const picture = pictureOf(await api.facePicture(id, by));
      if (picture) doc.facePictures.set(id, picture);
    } catch { /* il n'en a pas, ou pas encore */ }
  }
  return doc.facePictures.get(id) || null;
}

// Le VI part ou tourne, lancé d'ici.
const turning = (doc) => doc.faceRun.state === 'building' || doc.faceRun.state === 'running';

function build(items) {
  const doc = shownDoc;
  const editing = doc.faceMode === 'edit';
  sheet.classList.toggle('editing', editing);
  // Ce que le diagramme a écrit des réglages des éléments (le nœud « Propriétés ») tient jusqu'à l'exécution suivante, ou
  // jusqu'à ce qu'on dispose la face-avant : on y voit alors, et on y règle, ce que dit la fiche. Pendant que le VI
  // tourne, la feuille qu'on dispose les met seulement de côté.
  if (editing && watching !== doc) doc.faceProps.clear();
  els = fillSheet(sheet, items, {
    live: doc, fields: fieldsOf(doc), editing, idle: doc.faceRun.state === 'idle', onInput: (it, message) => onInput(doc, it, message),
    onGesture: (it, event, at) => gestures.tell(event, it.key, at),
    picture: (it, by) => pictureFor(doc, it.v.id, by),
    // Une commande dont la valeur est un chemin : elle se choisit sur le disque, par le navigateur de fichiers, ou dans un
    // explorateur posé là. Celui d'une face-avant qu'on dispose montre un disque d'exemple.
    pathOf: (it) => pathOf(doc, it),
    browse: (it, value, wish) => pickPath(doc.project, { ...pathOf(doc, it), kind: wish.kind, files: [wish.files] }, value).catch((err) => {
      reportError(err);
      return null;
    }),
    disk: editing ? null : projectDisk(doc.project),
    // Un cadre web montre sa page quand la face-avant sert ; celui d'une face-avant qu'on dispose dit laquelle.
    frames: editing ? null : projectFrames(doc.project),
  });
  // Tant que le VI tourne, lui seul change l'onglet de ceux dont la variable est un indicateur.
  holdTabs(els, turning(doc));
  if (!els.size) {
    sheet.append(h('div', { class: 'face-empty' },
      h('p', {}, 'La face-avant est vide.'),
      h('p', {}, 'Cliquez un élément de la palette, ou glissez-le ici : sa variable vient avec lui.')));
  }
  // L'IHM du programme (0.61) : la zone de la face-avant que sa fenêtre montre.
  if (ihmOn(doc)) sheet.append(zoneFrame(doc.ihm.zone, editing));
  captions = editing ? h('div', { class: 'vd-captions' }) : null;
  if (captions) sheet.append(captions);
  drawCaptions(doc);
  fitSheet(doc);
  paintOpen(doc);
  renderPopups();
  paintSelection();
}

// La feuille couvre ses éléments, la zone que montre la fenêtre du programme, et un peu plus ; qu'on dispose, de quoi poser
// encore plus bas. zone : celle-ci, quand on la tire. Pendant un geste (grow), la feuille ne fait que grandir : si elle se
// resserrait sous ce qu'on remonte, elle défilerait, et l'emporterait plus haut encore.
const BELOW = 320;
let fitted = { w: 0, h: 0 };
function fitSheet(doc, { zone = frameOf(doc), grow = false } = {}) {
  const reach = extentOf(els);
  const z = zone || { x: 0, y: 0, w: 0, h: 0 };
  const size = { w: Math.max(reach.right, z.x + z.w) + 80, h: Math.max(reach.bottom, z.y + z.h) + (doc.faceMode === 'edit' ? BELOW : 80) };
  fitted = grow ? { w: Math.max(size.w, fitted.w), h: Math.max(size.h, fitted.h) } : size;
  sheet.style.minWidth = `max(100%, ${fitted.w}px)`;
  sheet.style.minHeight = `max(100%, ${fitted.h}px)`;
}

// ------------------------------------------------------------------------------------------------------------------
// L'IHM du programme (0.61) : la face-avant du VI principal, dans la fenêtre du programme compilé
// ------------------------------------------------------------------------------------------------------------------

// Ce VI est le VI principal de son projet : c'est sa face-avant qui peut être l'IHM du programme.
const isMain = (doc) => !doc.cls && projectInfo(doc.project)?.main === doc.name;
// Le projet a choisi une vue web : c'est elle que le programme ouvre, et la face-avant du VI principal reste pour le labo.
const webView = (doc) => projectInfo(doc.project)?.ihm === 'web';
// Cette face-avant est l'IHM du programme.
const ihmOn = (doc) => isMain(doc) && !!doc.ihm?.on && !webView(doc);

const zoneText = (z) => `Fenêtre du programme, ${z.w} × ${z.h}`;

// Le cadre de la zone : ce qui est dedans se voit dans la fenêtre du programme, ce qui est dehors reste pour le labo.
function zoneFrame(z, editing) {
  return h('div', { class: 'face-zone', id: 'face-zone', style: { left: z.x + 'px', top: z.y + 'px', width: z.w + 'px', height: z.h + 'px' } },
    h('span', {
      class: 'face-zone-tag', dataset: { zone: 'move' },
      title: editing ? 'La partie de la face-avant que montre la fenêtre du programme. Faites glisser cette étiquette pour la déplacer, ses poignées pour la redimensionner.'
        : 'La partie de la face-avant que montre la fenêtre du programme (« Modifier » pour la régler)',
    }, zoneText(z)),
    editing ? ['e', 's', 'se'].map((g) => h('span', { class: 'face-zone-grip ' + g, dataset: { zone: g }, title: 'Faire glisser pour changer la taille de la zone' })) : null);
}

// La zone qui entoure les éléments dessinés, à la grille, avec une marge ; celle d'office s'il n'y en a pas. Les barres
// de menus collées à ses bords — ou qui s'y colleront, quand la fenêtre arrive — n'en sont pas : elle leur garde leur
// place, au-delà de la marge. Les autres fenêtres du programme n'en sont pas non plus : elles ont la leur.
function zoneAround(doc) {
  const inside = insideOf(doc);
  const bars = new Set();
  const edge = { top: 0, bottom: 0, left: 0, right: 0 };
  barRooms(doc, (bar, room) => {
    const stuck = !room || isDocked(bar, room);
    if (stuck && !inside.has(panelKey(bar))) {
      bars.add(panelKey(bar));
      edge[dockOf(bar)] += thickOf(bar) || 0;
    }
    return !!room && stuck;
  });
  const rest = new Map([...els].filter(([key, e]) => !bars.has(key) && !isPopup(e.it.decor)));
  if (!rest.size) return { ...IHM_ZONE };
  const r = extentOf(rest);
  const x = Math.max(0, Math.floor((r.left - 20 - edge.left) / GRID) * GRID);
  const y = Math.max(0, Math.floor((r.top - 20 - edge.top) / GRID) * GRID);
  const side = (far) => clamp(Math.ceil(far / GRID) * GRID, IHM_MIN, IHM_MAX);
  return { x, y, w: side(r.right + 20 + edge.right - x), h: side(r.bottom + 20 + edge.bottom - y) };
}

// Règle l'IHM ; la première fois, sa zone est celle qui entoure les éléments. Les fenêtres posées à côté de la zone, ou
// dessous, y restent quand elle change.
function setIhm(doc, patch) {
  changeFace(doc, () => {
    const was = doc.ihm ? { ...doc.ihm.zone } : null;
    const now = doc.setIhm(doc.ihm ? patch : { zone: zoneAround(doc), ...patch }).zone;
    if (was && patch.zone) shiftPopups(doc.panel, was, now);
  });
  emit('selection');   // la fiche montre la fenêtre
}

// La case « IHM du programme ». Dans un projet qui avait choisi sa vue web, la cocher revient à choisir « Face avant du VI
// principal » dans le menu du projet : project.json ne nomme plus la vue, dont les fichiers restent.
function checkIhm(doc, checked) {
  if (!webView(doc)) {
    setIhm(doc, { on: checked });
    return;
  }
  if (!checked) return;
  if (!doc.ihm?.on) setIhm(doc, { on: true });
  setProjectIhm(doc.project, 'panel').then(() => emit('selection'), reportError);
}

// Déplace la zone (son étiquette) ou la redimensionne (ses poignées).
function dragZone(doc, e, part) {
  e.preventDefault();
  if (doc.faceSel.size) {
    doc.faceSel.clear();
    paintSelection();
    emit('selection');
  }
  const frame = document.getElementById('face-zone');
  const start = sheetPoint(e);
  const from = { ...doc.ihm.zone };
  let z = from;
  const edges = scrollAtEdges(scroll, (ev) => move(ev));
  const move = (ev) => {
    const at = sheetPoint(ev);
    const dx = snap(at.x - start.x, GRID);
    const dy = snap(at.y - start.y, GRID);
    if (dx || dy) edges.note(ev);
    z = part === 'move' ? { ...from, x: Math.max(0, from.x + dx), y: Math.max(0, from.y + dy) }
      : { ...from, w: part === 's' ? from.w : clamp(from.w + dx, IHM_MIN, IHM_MAX), h: part === 'e' ? from.h : clamp(from.h + dy, IHM_MIN, IHM_MAX) };
    Object.assign(frame.style, { left: z.x + 'px', top: z.y + 'px', width: z.w + 'px', height: z.h + 'px' });
    frame.querySelector('.face-zone-tag').textContent = zoneText(z);
    fitSheet(doc, { zone: z, grow: true });
  };
  const up = () => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    edges.stop();
    if (z.x === from.x && z.y === from.y && z.w === from.w && z.h === from.h) return;
    setIhm(doc, { zone: z });
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up);
}

// La fiche de l'IHM : sur la face-avant du VI principal, quand aucun élément n'est choisi.
function ihmSheet(rootEl, doc) {
  const ihm = doc.ihm;
  const on = ihmOn(doc);
  const z = ihm?.zone || IHM_ZONE;
  const side = (k, label, hint) => field(label, textInput('ihm-' + k, String(z[k]), (v) => {
    const n = Number(String(v).replace(',', '.'));
    if (v.trim() !== '' && Number.isFinite(n)) setIhm(doc, { zone: { [k]: n } });
    else emit('selection');   // pas un nombre : le champ reprend la valeur de la zone
  }), hint);
  const stops = faceItems(doc).filter((it) => !it.decor && it.control && it.type === 'bool');
  put(rootEl,
    h('div', { class: 'insp-sub' }, 'IHM du programme'),
    h('label', { class: 'insp-check' },
      h('input', { type: 'checkbox', 'data-key': 'ihm-on', checked: on ? true : null, onchange: (e) => checkIhm(doc, e.target.checked) }),
      h('span', {}, 'Cette face-avant')),
    on ? remark('ihm-hint', 'Dans sa fenêtre, sans console', 'Compilé, le programme ouvre cette face-avant dans une fenêtre à lui, et finit quand on la ferme. « Exécuter » (F5) le lance ainsi.')
      : webView(doc) ? remark('ihm-hint', 'Le programme ouvre l\'IHM du projet',
        'Le projet a son IHM à lui : cette face-avant reste pour le labo. Cochée, c\'est de nouveau elle que le programme ouvre, et l\'IHM du projet reste dans son dossier.')
        : remark('ihm-hint', 'Le programme reste dans la console', 'Cochée, le programme compilé ouvre cette face-avant dans une fenêtre à lui, à la place de la console.'));
  if (!on) return;
  put(rootEl,
    field('Titre', textInput('ihm-title', ihm.title ?? '', (v) => setIhm(doc, { title: v.trim() })), 'Écrit dans la barre de titre de la fenêtre ; vide : le nom du projet.'),
    remark('ihm-zone', 'La zone montrée', 'La fenêtre montre ce cadre et rien d\'autre : ce qui est dehors reste pour le labo. En mode « Modifier », son étiquette le déplace, ses poignées le redimensionnent.'),
    h('div', { class: 'insp-sides' }, side('w', 'Largeur', 'La largeur de la zone que la fenêtre montre, en pixels.'), side('h', 'Hauteur', 'Sa hauteur.')),
    h('div', { class: 'insp-sides' }, side('x', 'Gauche', 'Le bord gauche de la zone sur la face-avant.'), side('y', 'Haut', 'Son bord haut.')),
    h('div', { class: 'insp-actions' },
      h('button', { type: 'button', 'data-key': 'ihm-fit', onclick: () => setIhm(doc, { zone: zoneAround(doc) }) }, 'Ajuster aux éléments')),
    field('Au démarrage', select('ihm-start', ihm.start ?? '', [['', 'À cette taille'], ['maximized', 'Agrandie'], ['fullscreen', 'Plein écran']],
      (v) => setIhm(doc, { start: v })), 'En plein écran, la fenêtre n\'a ni barre de titre ni croix : rien à déplacer, à réduire ou à fermer d\'un clic. Alt+F4 la ferme ; prévoyez un bouton « Arrêter ».'),
    field('Contenu', select('ihm-scale', ihm.fit === 'scale' ? 'scale' : '', [['', 'À sa taille'], ['scale', 'À l\'échelle']],
      (v) => setIhm(doc, { fit: v })), 'Le contenu de la fenêtre. À sa taille : la zone garde ses pixels, centrée dans une fenêtre plus grande qu\'elle. À l\'échelle : elle grandit et rétrécit avec la fenêtre, ses proportions gardées.'),
    field('À la fin', select('ihm-end', ihm.end === 'close' ? 'close' : '', [['', 'Reste ouverte'], ['close', 'Se ferme']],
      (v) => setIhm(doc, { end: v })), 'Quand le diagramme est fini : la fenêtre reste sur les résultats jusqu\'à ce qu\'on la ferme, ou se ferme d\'elle-même. Sur une erreur, elle reste toujours.'),
    field('À la fermeture', select('ihm-stop', stops.some((it) => it.v.id === ihm.stop) ? ihm.stop : '',
      [['', 'Tout s\'arrête'], ...stops.map((it) => [it.v.id, `« ${it.props.label || it.v.name} » à vrai`])], (v) => setIhm(doc, { stop: v })),
      'Fermer la fenêtre arrête le programme sur-le-champ. Ou bien une commande booléenne passe à vrai, comme un bouton « Arrêter » : le diagramme finit alors de lui-même (dix secondes au plus), le temps de tout remettre en ordre.'));
  popupCount(rootEl, doc);
}

// Les fenêtres du programme en plus de la sienne : combien, et de quoi en ajouter. Chacune a sa fiche : un clic sur elle, ou sur
// son onglet au-dessus de la feuille.
function popupCount(rootEl, doc) {
  const count = popupsOf(doc.panel).length;
  put(rootEl,
    h('div', { class: 'insp-sub', 'data-key': 'fa-popups' }, 'Autres fenêtres'),
    remark('fa-popup-count', count ? `${count} fenêtre${count > 1 ? 's' : ''} en plus de celle-ci` : 'Aucune',
      'Le programme en ouvre et en ferme d\'autres pendant qu\'il tourne : le diagramme, par le nœud « Méthode » (Ouvrir, Fermer) ou « Propriétés » (Ouverte). Chacune a ses éléments ; elle dépend '
      + 'd\'une autre, où elle s\'affiche, ou c\'est une vraie fenêtre à part. Elles se disposent sur la feuille, à côté de celle-ci ou dessous.', { topic: 'fenetres' }),
    listTools(barGroup('Ajouter', barButton('fa-popup-add', 'Ajouter une fenêtre', { icon: 'add', text: true, off: turning(doc), onclick: () => addPopup(doc) }))));
}

function paintSelection() {
  const doc = shownDoc;
  // Ce qu'un onglet ne montre plus n'est plus choisi : on ne déplace ni ne supprime ce qu'on ne voit pas.
  const hidden = [...doc.faceSel].filter((key) => els.has(key) && unseen(els.get(key)));
  if (hidden.length) {
    for (const key of hidden) doc.faceSel.delete(key);
    emit('selection');
  }
  for (const [key, e] of els) e.box.classList.toggle('selected', doc.faceMode === 'edit' && doc.faceSel.has(key));
  // La fenêtre où est ce qu'on a choisi est la fenêtre courante : son onglet le dit, et ce qu'on lit dessous.
  followFront(doc);
  markFront([...strip.querySelectorAll('[data-popup]'), ...(captions?.children || [])], frontOf(doc));
  // D'une barre de menus choisie seule, la feuille déroule le menu qu'on règle dans sa fiche, et y cerne ce qu'on règle.
  for (const [key, e] of doc.faceMode === 'edit' ? els : []) {
    if (e.it.decor !== 'menu') continue;
    const now = doc.faceSel.size === 1 && doc.faceSel.has(key) ? shownEntryOf(doc.faceMenus, key, e.it.item) : null;
    unfoldIn(e.box, e.it.item, now ? now.menu : -1, now ? now.line : -1);
  }
  // De même la colonne, la branche qu'on règle, d'un tableur ou d'un arbre choisi seul.
  markParts('fa', els, doc.faceMode === 'edit' && doc.faceSel.size === 1 ? [...doc.faceSel][0] : '');
  // « Aligner », dans la barre, suit ce qui est choisi.
  const align = document.getElementById('face-align');
  if (align) align.disabled = !arrangeable(doc);
}

// Redessine ce qui marque les éléments choisis, et leur fiche.
function showChosen() {
  paintSelection();
  emit('selection');
}

// --- La barre ---------------------------------------------------------------------------------------------------------

const STATES = {
  idle: '', building: 'Compilation…', running: 'En cours…', stopped: 'Arrêté', refused: 'Le VI contient des erreurs',
};

// Ce que la barre dit de l'exécution. En continu, le VI repart sans cesse : un seul mot, qui ne clignote pas.
function stateText(run, loop) {
  if (loop && (run.state === 'building' || run.state === 'running' || (run.state === 'done' && run.code === 0))) return 'En continu…';
  if (run.state === 'done') return run.code === 0 ? 'Terminé' : `Terminé sur une erreur (code ${run.code})`;
  return STATES[run.state] || '';
}

function renderBar() {
  const doc = shownDoc;
  if (!doc || heldIn(bar, renderBar)) return;
  const running = S.job.running;
  const own = watching === doc && running;
  const refusal = faceRefusal(doc);
  const under = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    return [r.left, r.bottom + 2];
  };
  const mode = (id, key, label, title, off) => h('button', {
    type: 'button', id, class: 'tb' + (doc.faceMode === key ? ' on' : ''), 'aria-pressed': String(doc.faceMode === key), title, disabled: off ? true : null, onclick: () => setMode(doc, key),
  }, label);
  fillBar(bar,
    h('div', { class: 'seg', role: 'group', 'aria-label': 'Mode de la face-avant' },
      mode('face-use', 'use', 'Utiliser', 'Régler les commandes, exécuter le VI', false),
      mode('face-edit', 'edit', 'Modifier', 'Déplacer, redimensionner et régler les éléments', own)),
    barGroup('Exécuter',
      barButton('face-run', 'Exécuter ce VI', {
        id: 'face-run', icon: 'run', text: true, primary: true, hint: 'Ctrl+R', off: running || !!refusal, onclick: () => runFace(doc),
        title: refusal || `compile s'il le faut, puis exécute « ${doc.name} » seul, avec les valeurs de ses commandes`,
      }),
      barCheck('face-loop', 'En continu', doc.faceLoop, {
        id: 'face-loop', icon: 'loop', off: !!refusal, title: 'relance le VI dès qu\'il a fini, tant que c\'est coché : ses sorties suivent ses commandes',
        change: (on) => {
          doc.faceLoop = on;
          // Cochée : le VI part dès que rien d'autre ne tourne (la tâche d'avant finit à peine après son dernier état).
          if (doc.faceLoop) again(doc);
          renderBar();
        },
      }),
      barButton('face-stop', 'Arrêter', { id: 'face-stop', icon: 'stop', off: !own && !doc.faceLoop, title: 'le programme', onclick: () => stopFace(doc) })),
    h('span', { id: 'face-state', class: 'face-state ' + doc.faceRun.state + (doc.faceRun.state === 'done' && doc.faceRun.code !== 0 ? ' bad' : ''), role: 'status' },
      stateText(doc.faceRun, doc.faceLoop)),
    barGap(),
    // Ranger les éléments choisis : en « Modifier » seulement, où ils se choisissent.
    doc.faceMode === 'edit' ? barGroup('Ranger', barButton('face-align', 'Aligner', {
      id: 'face-align', icon: 'align-left', menu: true, off: !arrangeable(doc), onclick: (e) => showMenu(...under(e), arrangeItems(chosenCount(doc), arranging(doc), 'fb')),
      title: 'les éléments choisis (deux au moins), les répartir (trois au moins), leur donner la même taille ; un seul se centre dans le panneau, les onglets où il est posé'
        + (frameOf(doc) ? ', ou dans la fenêtre du programme' : ''),
    })) : null,
    barGroup('Valeurs', barButton('face-defaults', 'Valeurs initiales', {
      id: 'face-defaults', icon: 'values', menu: true, off: own, title: 'celles que ses commandes ont au départ', onclick: (e) => defaultsMenu(doc, ...under(e)),
    })),
    // Un sous-VI n'a pas cette case : c'est l'affaire du VI principal.
    isMain(doc) ? barGroup('Programme', barCheck('face-ihm', 'IHM du programme', ihmOn(doc), {
      id: 'face-ihm', icon: 'window', text: true, off: own, change: (on) => checkIhm(doc, on),
      title: 'la face-avant de ce VI, le VI principal du projet, s\'ouvre dans une fenêtre à elle, à la place de la console',
    })) : null,
    barGroup('Aide', helpButton('faceavant', 'la face-avant')));
  renderToolbox();   // rien ne se pose tant que le VI tourne
}

function setMode(doc, mode) {
  if (doc.faceMode === mode) return;
  doc.faceMode = mode;
  if (mode === 'use') doc.faceSel.clear();
  render(true);
  emit('selection');
}

// Un VI garde la valeur initiale de ces types ; un cluster, un tableau ou un dictionnaire de clusters n'en ont pas : ils
// partent de celles de leurs champs, ou vides.
const keepsInitial = (type) => !isCluster(splitType(type).item || type) && !isImage(type) && !isSound(type);
// Une valeur que le fichier d'un VI sait garder : le JSON n'écrit pas un flottant non fini.
const storable = (v) => (typeof v === 'number' ? Number.isFinite(v) : Array.isArray(v) ? v.every(storable) : v && typeof v === 'object' ? Object.values(v).every(storable) : true);

function defaultsMenu(doc, x, y) {
  const controls = faceItems(doc).filter((it) => it.control && !it.decor);
  showMenu(x, y, [
    {
      label: 'Prendre les valeurs actuelles comme valeurs initiales',
      disabled: !controls.some((it) => doc.faceNow.has(it.v.id) && keepsInitial(it.type)),
      action: () => changeFace(doc, () => {
        for (const it of controls) {
          if (!doc.faceNow.has(it.v.id) || !keepsInitial(it.type)) continue;
          const value = doc.faceNow.get(it.v.id);
          // Ce que le fichier du VI ne sait pas garder (un flottant non fini) reste hors de lui.
          if (!storable(value)) continue;
          it.v.default = value;
        }
      }),
    },
    {
      label: 'Revenir aux valeurs initiales',
      disabled: !doc.faceNow.size,
      action: () => {
        doc.faceNow.clear();
        doc.faceLatched.clear();
        render(true);
      },
    },
  ]);
}

// --- Régler une commande ----------------------------------------------------------------------------------------------

// Ce qui, pour la feuille, dépend de l'éditeur : un réglage part par l'outil, et la feuille n'est montrée que si ce VI l'est.
const liveOf = (doc) => ({
  fields: fieldsOf(doc), post: postToProgram, els: () => (shownDoc === doc ? els : null), items: () => faceItems(doc),
  // Les réglages que le diagramme écrit (le nœud « Propriétés ») : la feuille qu'on dispose garde ceux de la fiche ; un
  // élément rhabillé a pu changer de place ou de taille.
  editing: () => doc.faceMode === 'edit',
  dressed: () => {
    if (shownDoc !== doc) return;
    fitSheet(doc);
    paintSelection();
    paintOpen(doc, watching === doc);
  },
});

function onInput(doc, it, message) {
  // Un réglage fait pendant la compilation part avec le premier état (flush).
  const ctx = liveOf(doc);
  noteInput(doc, it, message, ctx);
  if (watching === doc && S.job.running && S.job.phase === 'run') sendInput(doc, it, message, ctx);
}

// --- Les boîtes de dialogue du VI (0.61) --------------------------------------------------------------------------------

// Un VI exécuté depuis sa face-avant montre ici ses boîtes de dialogue, ses popups et ses notifications (les blocs du groupe
// « Popup ») : par-dessus la feuille, qui ne se règle plus tant qu'on n'a pas répondu ; la barre reste à portée, pour arrêter le VI.

// Accorde la boîte montrée au VI affiché : la sienne, s'il en attend une ; aucune sinon.
function syncBox() {
  const doc = shownDoc;
  const d = doc && doc.faceDialog && doc.faceDialog.id !== doc.faceAnswered ? doc.faceDialog : null;
  if (box && (!d || box.doc !== doc || box.id !== d.id)) {
    box.close();
    box = null;
  }
  if (!d || box) return;
  const opened = programBox(root, d, (reply) => {
    box = null;
    doc.faceAnswered = d.id;
    api.faceAnswer({ id: d.id, ...reply }).catch(reportError);
  }, { behind: scroll, picture: async (id, by) => pictureOf(await api.facePicture(id, by)) });
  box = { doc, id: d.id, close: opened.close };
}

// Ce que l'état du VI dit de sa boîte de dialogue : celle qui attend, ou aucune.
function setDialog(doc, d) {
  const had = doc.faceDialog ? doc.faceDialog.id : 0;
  doc.faceDialog = d || null;
  if ((d ? d.id : 0) === had) return;
  if (shownDoc === doc) syncBox();
  else if (d && d.id !== doc.faceAnswered) toast(`« ${doc.name} » attend une réponse : sa boîte de dialogue est sur sa face-avant.`, 'info', 6000);
}

// Ses notifications : sur sa face-avant, ou en bas de l'éditeur quand il montre autre chose. Chacune une fois.
function showNotices(doc, list) {
  const fresh = (Array.isArray(list) ? list : []).filter((n) => n.id > doc.faceNoticed);
  if (!fresh.length) return;
  doc.faceNoticed = Math.max(...fresh.map((n) => n.id));
  if (shownDoc === doc) {
    notices.show(fresh);
    return;
  }
  for (const n of fresh) toast(`« ${doc.name} » : ${[n.title, n.text].filter(Boolean).join(' — ')}`, { error: 'error', warning: 'warning' }[n.nature] || 'info', n.left ?? 8000);
}

// --- Exécuter le VI ---------------------------------------------------------------------------------------------------

export async function runFace(doc) {
  if (!doc || launching()) return;
  const refusal = faceRefusal(doc);
  if (refusal) {
    toast(refusal, 'error');
    return;
  }
  const items = faceItems(doc).filter((it) => !it.decor);
  const values = {};
  const latched = [];
  for (const it of items) {
    if (!it.control || isImage(it.type) || isSound(it.type)) continue;
    values[it.v.id] = toWire(it.type, currentOf(doc, it), fieldsOf(doc));
    if (it.type === 'bool' && doc.faceLatched.has(it.v.id) && values[it.v.id] === true) latched.push(it.v.id);
  }
  // Les graphes déroulants : le programme gardera chaque écriture de leurs indicateurs. Leur trace continue d'une
  // exécution à la suivante, sauf si on a réglé le graphe pour qu'il s'efface.
  const all = faceItems(doc);
  const traced = tracedOf(doc, all);
  for (const it of all) {
    if (!it.decor && it.style === 'chart' && it.props.clearOnRun) for (const o of [it, ...moreOf(doc, it, all)]) doc.faceTrails.delete(o.v.id);
  }
  for (const id of Object.keys(traced)) {
    if (!doc.faceTrails.has(id)) doc.faceTrails.set(id, newTrail());
    startTrail(doc.faceTrails.get(id));
  }
  doc.faceTraced = traced;
  doc.faceMine.clear();   // ces valeurs partent avec l'exécution : le programme les connaît dès son premier état
  doc.faceSeq.clear();
  doc.faceLate.clear();
  doc.faceRun = { state: 'building', code: 0 };
  doc.faceFresh.clear();
  doc.faceProps.clear();   // chaque exécution repart des réglages de la fiche
  doc.faceAnswered = 0;   // les boîtes de dialogue se comptent à partir de un, à chaque exécution ; les notifications aussi
  doc.faceNoticed = 0;
  notices.clear();
  setDialog(doc, null);
  watching = doc;
  latest = doc;
  if (shownDoc === doc) render(true);
  const started = await buildFace(doc, values, latched, traced);
  if (!started) {
    doc.faceRun = { state: 'refused', code: 0 };
    doc.faceLoop = false;
    watching = null;
    if (shownDoc === doc) render(true);
    return;
  }
  watch(doc);
}

export function stopFace(doc) {
  doc.faceLoop = false;
  if (watching === doc && S.job.running) stopJob();
  if (shownDoc === doc) renderBar();
}

// Suit le programme : ce qui change sur sa face-avant, jusqu'à ce qu'il finisse ou qu'on l'arrête.
async function watch(doc) {
  let since = 0;
  let first = true;
  let held = [];
  const turn = doc.faceRun;
  try {
    for (;;) {
      if (doc.faceRun !== turn && doc.faceRun.state !== 'running') return;   // une autre exécution a pris sa place
      const st = await api.faceState(since);
      if (st.values) {
        since = st.version;
        apply(doc, st.values, st.version, st.trails, st.calls);
        if (first && !st.done) {
          flush(doc);   // le programme répond : ce qu'on a réglé pendant sa compilation lui part
          gestures.hear(st.hears);
        }
        first = false;
        setDialog(doc, st.done ? null : st.dialog || null);
        showNotices(doc, st.notices);
        held = orders(doc, [...held, ...(st.calls || [])], !!st.dialog);
        if (st.done) {
          finish(doc, 'done', st.code);
          return;
        }
      } else if (!st.active) {
        // Sa tâche a fini sans dernier état : une erreur de compilation, un arrêt — ou un programme qui s'est arrêté de
        // lui-même avant d'avoir ouvert sa face-avant (une option refusée, une bibliothèque introuvable) : son code le dit.
        // Arrêté sitôt parti, avant que l'éditeur ait relu où en est sa tâche, il n'a pas été refusé.
        const died = st.ran === true && st.stopped === false && st.exitCode !== 0;
        finish(doc, died ? 'done' : doc.faceRun.state === 'building' && !S.job.ok && !st.stopped ? 'refused' : 'stopped', died ? st.exitCode : 0);
        return;
      }
    }
  } catch (err) {
    finish(doc, 'stopped', 0);
    reportError(err);
  }
}

// Les réglages que le programme n'a pas encore reçus : faits pendant sa compilation, ils lui partent quand il répond.
function flush(doc) {
  flushInputs(doc, liveOf(doc));
}

// Ce que l'état du programme (à sa version) dit de la face-avant.
function apply(doc, values, version, trails = null, calls = null) {
  applyState(doc, values, version, trails, liveOf(doc), calls);
}

// Ce que le diagramme fait faire à un élément (le nœud « Méthode ») : montrer une de ses lignes, lui donner le clavier — à
// moins qu'on ne dispose cette face-avant, ou qu'on n'écrive ailleurs dans l'éditeur. asking : une boîte de dialogue du
// programme attend sa réponse. Rend ce qui l'attend avec elle.
function orders(doc, calls, asking) {
  if (shownDoc !== doc || !calls.length) return [];
  const at = document.activeElement;
  const busy = doc.faceMode === 'edit' || (at && !sheet.contains(at) && at.matches('input, textarea, select, [contenteditable]'));
  return obey(busy ? calls.filter((c) => c.do !== 'focus') : calls, (id) => shownOf(id, faceItems(doc), els), asking);
}

function finish(doc, state, code) {
  doc.faceRun = { state, code };
  setDialog(doc, null);   // il ne tourne plus : sa boîte n'attend plus personne
  if (state !== 'done') notices.clear();   // ce qu'il a dit en finissant se lit encore
  if (watching === doc) {
    watching = null;
    gestures.hear({});
  }
  if (shownDoc === doc) {
    renderBar();
    holdTabs(els, false);   // il ne tient plus les barres d'onglets
    // Ce que cette exécution n'a pas écrit reste montré, estompé.
    for (const e of els.values()) {
      if (e.handle && !e.it.control) e.handle.set(currentOf(doc, e.it), !doc.faceFresh.has(e.it.v.id));
    }
  }
  // En continu : il repart dès qu'il a fini, tant que tout va bien et que la case reste cochée.
  if (doc.faceLoop && state === 'done' && code === 0 && S.tabs.includes(doc)) setTimeout(() => again(doc), LOOP_MS);
  else if (doc.faceLoop) doc.faceLoop = false;   // une erreur, un arrêt : il ne repart pas
  if (shownDoc === doc) renderBar();
}

// Relance un VI exécuté en continu. Son dernier état arrive un peu avant que sa tâche soit dite finie : on l'attend.
function again(doc) {
  if (doc.faceWait) return;   // il attend déjà son tour
  const turn = () => {
    doc.faceWait = false;
    if (!doc.faceLoop || !S.tabs.includes(doc)) return;
    if (S.job.running) {
      doc.faceWait = true;
      setTimeout(turn, 40);
      return;
    }
    runFace(doc);
  };
  turn();
}

function onJob() {
  const doc = watching;
  if (doc && S.job.face === doc.name && S.job.project === doc.project) {
    if (S.job.running && S.job.phase === 'run' && doc.faceRun.state === 'building') doc.faceRun = { ...doc.faceRun, state: 'running' };
  }
  if (shownDoc) renderBar();
}

// ------------------------------------------------------------------------------------------------------------------
// Disposer : choisir, déplacer, redimensionner
// ------------------------------------------------------------------------------------------------------------------

// Un point de la fenêtre du navigateur, sur la feuille.
function sheetPoint(e) {
  const r = sheet.getBoundingClientRect();
  return { x: e.clientX - r.left, y: e.clientY - r.top };
}

function onSheetDown(e) {
  const doc = mine();
  if (!doc || doc.faceMode !== 'edit' || e.button !== 0) return;
  const zone = e.target.closest('[data-zone]')?.dataset.zone;
  if (zone) {
    dragZone(doc, e, zone);
    return;
  }
  const box = e.target.closest('.face-item');
  // Le fond de la feuille, et l'intérieur d'un conteneur, qui en est un aussi : on y trace un cadre de sélection. Un
  // conteneur se déplace par son bord, sa barre de titre ou sa barre d'onglets, comme tout élément.
  const inner = box && !e.target.closest('.face-grip, .fd-tab') ? innerAt(box, sheetPoint(e)) : null;
  if (!box || inner) {
    bandSelect(doc, e, inner);
    return;
  }
  e.preventDefault();
  sheet.focus();
  const key = box.dataset.key;
  const grip = e.target.closest('.face-grip')?.dataset.grip;
  if (!grip && (e.shiftKey || e.ctrlKey || e.metaKey)) {
    if (doc.faceSel.has(key)) doc.faceSel.delete(key);
    else doc.faceSel.add(key);
  } else if (!doc.faceSel.has(key)) {
    doc.faceSel = new Set([key]);
  }
  paintSelection();
  emit('selection');
  // L'onglet pressé, dans une barre d'onglets : relâché sans avoir bougé, la feuille montre son contenu.
  const tab = grip ? null : e.target.closest('.fd-tab[data-onglet]');
  // L'entrée pressée, dans une barre de menus : relâchée sans avoir bougé, sa fiche la règle, et la feuille déroule son
  // menu. De même le titre d'une colonne dans un tableur, une branche dans un arbre.
  const plain = !grip && !e.shiftKey && !e.ctrlKey && !e.metaKey;
  const entry = plain ? entryAt(box, e.clientX, e.clientY) : '';
  const part = plain ? partAt(box, e.clientX, e.clientY) : '';
  // Ce qu'on déplace : ce qui est choisi, hors ce qu'un conteneur choisi contient déjà — cela le suit. Chacun avec sa
  // place sur la feuille, le coin d'où sa place se compte, et ce qui le contient.
  const inside = insideOf(doc);
  const moved = grip ? [] : chosenEls(doc).map((el) => {
    const holder = els.get(inside.get(el.it.key));
    const place = placeOf(el.box);
    return { el, ...place, least: leastOf(el.it, place), origin: originOf(el.box), from: holder ? holder.it.key : '', page: holder?.it.decor === 'tabs' ? pageIn(el.it.item, holder.it.item) : '' };
  });
  // Celui qu'on tient : l'élément pressé, ou le conteneur choisi qui le contient.
  const held = moved.find((m) => m.el.box.contains(box));
  const skip = (b) => moved.some((m) => m.el.box.contains(b));
  // Une fenêtre se déplace sur la feuille, sans jamais entrer dans une autre : c'est sa fiche qui dit de laquelle elle dépend.
  const popup = isPopup(held?.el.it.decor);
  const framed = grip && isPopup(els.get(key)?.it.decor) ? els.get(key).it.item : null;   // celle dont on tire le bord
  const start = sheetPoint(e);
  // Ce qui vient sur la grille : ce qu'on tient — pris par un de ses éléments, un conteneur choisi est ce qui bouge.
  const own = { ...rectOf(held ? held.el.box : box) };
  const { it } = els.get(key);
  const turning = grip === 'turn' ? turnFrom(box, it, placeOf(box), start) : null;   // on le tourne
  const before = angleOf(it);
  let angle = before;
  let corner = {};                                                                   // où va un élément tourné dont on tire un bord
  let changed = false;
  // Le coin règle aussi la hauteur ; celle qui suivait le contenu de l'élément ne s'écrit que si on la change. Au pied d'un
  // trait debout, elle seule se règle.
  const wide = grip !== 's';
  const deep = grip === 'se' || grip === 's';
  const least = box.classList.contains('decor') ? 2 * GRID : 60;
  let tall = deep && box.classList.contains('sized');
  let aim = null;   // le conteneur visé, pendant qu'on déplace
  const aimAt = (to) => {
    if (aim?.key === to?.key) return;
    if (aim) els.get(aim.key)?.box.classList.remove('face-into');
    aim = to;
    if (aim) els.get(aim.key)?.box.classList.add('face-into');
  };
  const edges = scrollAtEdges(scroll, (ev) => move(ev));
  const move = (ev) => {
    const to = sheetPoint(ev);
    if (turning) {
      angle = turning(to, ev.shiftKey);
      changed = changed || angle !== before;
      sayAngle(angle);
      return;
    }
    const [dx, dy] = (grip ? pullStep(it, to.x - start.x, to.y - start.y) : [to.x - start.x, to.y - start.y]).map((d) => snap(d, GRID));
    if (!dx && !dy && !changed) return;
    edges.note(ev);
    if (grip) {
      changed = true;
      tall = deep && (tall || dy !== 0);
      const size = framed ? popupFrame({ ...framed, ...contentOf(framed, { w: own.w + dx, h: own.h + (tall ? dy : 0) }) }) : null;
      if (wide) box.style.width = (size ? size.wide : Math.max(least, own.w + dx)) + 'px';
      if (tall) {
        box.style.height = (size ? size.tall : Math.max(20, own.h + dy)) + 'px';
        box.classList.add('sized');
      }
      corner = keepCorner(box, it, own);
      if (size) drawCaptions(doc, { [framed.id]: size });
      fitSheet(doc, { grow: true });
      return;
    }
    if (!changed) {
      // Ce qu'on déplace quitte son conteneur le temps du geste : il se voit partout sur la feuille, d'où qu'il vienne.
      for (const m of moved) {
        sheet.append(m.el.box);
        m.el.box.classList.add('face-moved');
      }
    }
    changed = true;
    // L'élément qu'on tire vient sur la grille ; les autres le suivent du même pas, sans y revenir chacun de son côté :
    // ce qu'on a rangé au pixel — centré, réparti — reste rangé quand on le déplace.
    const [sx, sy] = stepOnGrid(own, dx, dy, GRID);
    for (const m of moved) {
      m.el.box.style.left = Math.max(m.least.x, m.x + sx) + 'px';
      m.el.box.style.top = Math.max(m.least.y, m.y + sy) + 'px';
    }
    if (popup) drawCaptions(doc);
    else aimAt(holderAt(ev.clientX, ev.clientY, skip));
    fitSheet(doc, { grow: true });
  };
  const up = (ev) => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    edges.stop();
    if (!changed) {
      if (tab) showTab(doc, key, tab.dataset.onglet);
      else if (entry) showEntry(menuHost(doc), key, entry);
      else if (part) {
        showPart('fa', key, part);
        showChosen();
      }
      return;
    }
    if (turning) {
      changeFace(doc, () => doc.setPanelItem(key, { angle: angle || null }));
      return;
    }
    if (grip) {
      changeFace(doc, () => {
        const r = rectOf(box);   // comptée d'où il est posé : la feuille, ou l'intérieur de son conteneur
        // Celui que la feuille rangeait d'office prend la place où il est ; les autres gardent la leur, au pixel.
        const place = box.classList.contains('auto') ? { x: snap(r.x, GRID), y: snap(r.y, GRID) } : {};
        const size = framed ? contentOf(framed, r) : { w: snap(r.w, GRID), h: snap(r.h, GRID) };
        doc.setPanelItem(key, { ...place, ...corner, ...(wide ? { w: size.w } : {}), ...(tall ? { h: size.h } : {}) });
      });
      return;
    }
    // Où l'on lâche : sur un panneau, sur des onglets, sur une autre fenêtre — ce qu'on tient y entre —, ou sur la
    // feuille — il en sort. Tout ce qu'on déplace avec lui le suit ; s'il reste où il était posé, chacun reste où il l'était.
    const into = popup ? null : holderAt(ev.clientX, ev.clientY, skip);
    aimAt(null);
    const to = into ? into.key : '';
    const rehomed = !!held && !popup && (to !== held.from || (into ? into.page : '') !== held.page);
    const base = into || { x: 0, y: 0 };
    // Dans son nouveau conteneur, ce qu'on tient vient sur la grille ; le reste garde sa place par rapport à lui.
    const at = held ? rectOf(held.el.box) : null;
    const fix = rehomed ? { x: snap(at.x - base.x, GRID) - (at.x - base.x), y: snap(at.y - base.y, GRID) - (at.y - base.y) } : { x: 0, y: 0 };
    drawn = '';   // ce que le geste a laissé sur les boîtes est redessiné d'après le document
    const done = rehome(doc, moved.map((m) => {
      const r = rectOf(m.el.box);   // sur la feuille : la boîte y est posée le temps du geste
      if (isPopup(m.el.it.decor)) return { key: m.el.it.key, x: r.x, y: r.y };
      return rehomed ? { key: m.el.it.key, into: to, page: into ? into.page : '', x: r.x - base.x + fix.x, y: r.y - base.y + fix.y }
        : { key: m.el.it.key, x: r.x - m.origin.x, y: r.y - m.origin.y };
    }));
    if (!done) render();   // refusé : chacun retrouve sa place
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up);
}

// Pendant qu'on tourne un élément, sa fiche dit son angle.
const sayAngle = (angle) => { const input = document.querySelector('#inspector [data-key="fa-angle"]'); if (input) input.value = angle ? String(angle) : ''; };

// À cette distance du bord de son intérieur, un conteneur se prend encore par son bord.
const EDGE = 8;
// L'intérieur d'un conteneur, si ce point de la feuille y est, loin de son bord : là, un geste trace un cadre de
// sélection ; ailleurs sur le conteneur, il le déplace.
function innerAt(box, at) {
  const inner = innerOf(box);
  return inner && at.x >= inner.x + EDGE && at.x <= inner.x + inner.w - EDGE && at.y >= inner.y + EDGE && at.y <= inner.y + inner.h - EDGE ? inner : null;
}

// Un cadre de sélection, tracé sur le fond de la feuille ou dans l'intérieur d'un conteneur (within) : il prend ce qu'il
// touche parmi ce qui y est posé — un conteneur se prend d'un bloc, avec ce qu'il contient —, et, avec Maj ou Ctrl,
// l'ajoute à ce qui est déjà choisi. Parti de la fenêtre du programme (main), il ne prend pas les autres fenêtres qu'il touche.
// Un simple clic ne choisit plus rien sur le fond ; dans un conteneur, il le choisit.
// Comme sur le canevas d'une vue web (designer.js).
function bandSelect(doc, e, within = null) {
  const parent = within ? within.hold : sheet;
  const main = !within && windowAt(doc, e)?.key === POPUP_MAIN;
  const from = sheetPoint(e);
  const band = h('div', { class: 'face-band' });
  let traced = false;
  const reach = (ev) => {
    const to = sheetPoint(ev);
    return { x: Math.min(from.x, to.x), y: Math.min(from.y, to.y), w: Math.abs(to.x - from.x), h: Math.abs(to.y - from.y) };
  };
  const choose = (keys) => {
    doc.faceSel = new Set(keys);
    showChosen();
  };
  const edges = scrollAtEdges(scroll, (ev) => move(ev));
  const move = (ev) => {
    const r = reach(ev);
    if (!traced && r.w < 4 && r.h < 4) return;
    if (!traced) sheet.append(band);
    traced = true;
    edges.note(ev);
    Object.assign(band.style, { left: r.x + 'px', top: r.y + 'px', width: r.w + 'px', height: r.h + 'px' });
  };
  const up = (ev) => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    edges.stop();
    band.remove();
    const more = e.shiftKey || e.ctrlKey || e.metaKey;
    if (!within) doc.faceFront = '';
    if (!traced) {
      if (!within) {
        if (doc.faceSel.size) choose([]);
        else paintSelection();
      } else if (more) {
        const next = new Set(doc.faceSel);
        if (next.has(within.key)) next.delete(within.key);
        else next.add(within.key);
        choose(next);
      } else {
        choose([within.key]);
      }
      return;
    }
    const r = reach(ev);
    const hit = [...els].filter(([, el]) => {
      if (el.box.parentNode !== parent || (main && isPopup(el.it.decor))) return false;
      const b = seenAt(el.it, placeOf(el.box));
      return b.x < r.x + r.w && b.x + b.w > r.x && b.y < r.y + r.h && b.y + b.h > r.y;
    }).map(([key]) => key);
    choose(more ? [...new Set([...doc.faceSel, ...hit])] : hit);
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up);
  e.preventDefault();
  sheet.focus({ preventScroll: true });
}

// ------------------------------------------------------------------------------------------------------------------
// Ranger les éléments choisis : les aligner, les répartir, leur donner la même taille
// ------------------------------------------------------------------------------------------------------------------
// Les calculs sont ceux de l'éditeur d'une vue web (viewgeom.js). Ici, un élément qu'on n'a jamais déplacé n'a pas de
// place écrite : la feuille le range en colonne, autour de ceux qui en ont une (sheet.js). Ranger écrit donc, avec ce
// qu'il change, la place de tous ceux qui n'en avaient pas — choisis ou non : sans cela la colonne se referait autour
// des éléments rangés, et le geste déplacerait ce qu'on n'a pas choisi.
// Ce qu'on range est ce qui est choisi, hors ce qu'un conteneur choisi contient déjà : cela le suit. Les places se
// comparent sur la feuille, où que chacun soit posé — on aligne un élément d'un panneau sur un autre de la feuille —, et
// s'écrivent comptées du coin de ce qui le contient. D'un élément tourné, c'est ce qu'on en voit qui s'aligne et se répartit
// (turning.js) ; sa taille est celle de sa boîte droite.

// La hauteur d'un élément se règle quand il a sa poignée de coin (sheet.js) : tous, sauf une glissière couchée et un texte.
const takesHeight = (e) => !!e.box.querySelector(':scope > .face-grip:is(.corner, .foot)');
const takesWidth = (e) => !e.box.querySelector(':scope > .face-grip.foot');   // tous, sauf un trait debout
const chosenEls = (doc) => outermostOf(insideOf(doc), [...doc.faceSel]).map((k) => els.get(k)).filter((e) => e && !unseen(e));
// La fenêtre où un élément seul se centre : la zone que montre la fenêtre du programme, si cette face-avant est son IHM.
const frameOf = (doc) => (ihmOn(doc) ? doc.ihm.zone : null);
// Le conteneur d'un élément choisi seul : il se centre dans son intérieur, plutôt que dans la fenêtre.
const holdOf = (doc) => {
  const chosen = chosenEls(doc);
  return chosen.length === 1 && chosen[0].box.parentNode !== sheet ? chosen[0].box.parentNode : null;
};
// Ce qui est choisi, pour les menus : combien, combien dont la hauteur se règle, s'il y a où en centrer un seul, et si
// c'est dans son conteneur.
const chosenCount = (doc) => {
  const chosen = chosenEls(doc);
  const held = !!holdOf(doc);
  // Une fenêtre seule ne se centre pas dans une autre : sa place sur la feuille n'est que pour l'éditeur.
  return { count: chosen.length, tall: chosen.filter(takesHeight).length, framed: held || (!!frameOf(doc) && !isPopup(chosen[0]?.it.decor)), held };
};

// Écrit ce qu'un calcul rend — [[clé, valeur], …], patch(valeur, coin, élément) disant ce que la valeur règle —, et la place
// où ils sont de ceux que la feuille rangeait d'office. En une fois : une seule annulation.
function arrange(doc, changes, patch) {
  if (!changes.length) return;
  const said = new Map(changes);
  changeFace(doc, () => {
    for (const e of els.values()) {
      const key = e.it.key;
      const auto = e.box.classList.contains('auto');
      if (!auto && !said.has(key)) continue;
      const r = rectOf(e.box);
      doc.setPanelItem(key, { ...(auto ? { x: r.x, y: r.y } : {}), ...(said.has(key) ? patch(said.get(key), seenFrom(e.it, placeOf(e.box), originOf(e.box)), e.it) : {}) });
    }
  });
}

// Ce qu'on voit de ce qui est choisi, chacun à sa place sur la feuille.
const rectsOf = (doc) => chosenEls(doc).map((e) => ({ key: e.it.key, ...seenAt(e.it, placeOf(e.box)) }));
// Une place, sur cet axe, qui reste dans ce qui tient l'élément.
const edged = (it, axis, place) => ({ [axis]: withinEdges(els.get(it.key), axis === 'x' ? place : 0, axis === 'y' ? place : 0)[axis] });

// Ce que les menus font de ces gestes : aligner sur un repère — un seul élément se centre dans son conteneur, sinon dans
// la fenêtre du programme —, répartir, donner la largeur du plus large ou la hauteur du plus haut. patch(valeur, coin) :
// le coin d'où se compte la place de l'élément. Une fenêtre garde la taille de son contenu : sans son bord, ni sa barre.
const arranging = (doc) => ({
  align: (side) => arrange(doc, aligned(rectsOf(doc), side, holdOf(doc) ? placeOf(holdOf(doc)) : frameOf(doc)), (place, from, it) => edged(it, axisOf(side), place - from[axisOf(side)])),
  spread: (way) => arrange(doc, spread(rectsOf(doc), way), (place, from, it) => edged(it, way === 'v' ? 'y' : 'x', place - from[way === 'v' ? 'y' : 'x'])),
  size: (dim) => arrange(doc, sized(chosenEls(doc).filter(dim === 'h' ? takesHeight : takesWidth).map((e) => ({ key: e.it.key, ...placeOf(e.box) })), dim), (size, from, it) => {
    const frame = isPopup(it.decor) ? popupFrame(it.item) : null;
    return { [dim]: !frame ? size : dim === 'w' ? size - (frame.wide - frame.w) : size - (frame.tall - frame.h) };
  }),
});

// Y a-t-il de quoi ranger ? Deux éléments choisis, ou un seul et une fenêtre où le centrer.
const arrangeable = (doc) => {
  const chosen = chosenCount(doc);
  return chosen.count > 1 || (chosen.count === 1 && chosen.framed);
};

// Devant, derrière : les décors se dessinent dans leur ordre, le dernier dessus — les formes, les cadres et les conteneurs
// restant sous les commandes et les indicateurs.
const reorder = (doc, keys, front) => changeFace(doc, () => doc.reorderPanel(keys, front));

// Ce que le menu « Édition » fait d'une face-avant qu'on dispose (« Modifier ») : tout choisir et retirer ce qui est
// choisi, comme ses touches (faceKey), et ranger les éléments choisis. Rien si ce n'est pas elle que l'onglet montre.
export function faceEdit() {
  const doc = mine();
  if (!doc || doc.faceMode !== 'edit') return null;
  return {
    any: els.size > 0,
    some: chosenEls(doc).length > 0,
    selectAll: () => chooseAll(doc),
    remove: () => {
      if (doc.faceSel.size) removeItems(doc, [...doc.faceSel]);
    },
    arrange: arrangeGroups(chosenCount(doc), arranging(doc), 'm-face'),
    windows: popupMenu(doc),
    own: ownEntries(keeping(doc), 'm-face'),
  };
}

// Ce qui remet un élément à sa place d'office : il oublie sa place, sa taille, et ce qui le contenait — la feuille le range
// en colonne, avec ceux qu'on n'a jamais déplacés.
const OFFICE = { x: null, y: null, w: null, h: null, in: null, page: null };

function onContext(e) {
  const doc = mine();
  if (!doc) return;
  e.preventDefault();
  const box = e.target.closest('.face-item');
  const editing = doc.faceMode === 'edit';
  // Le fond de la feuille, ou l'intérieur d'une fenêtre (room) : ce qui se pose là. Celle qu'on vise devient la fenêtre courante.
  const room = editing && box && isPopup(els.get(box.dataset.key)?.it.decor) ? innerAt(box, sheetPoint(e)) : null;
  if (!box || room) {
    doc.faceFront = '';
    if (room) doc.faceSel = new Set([room.key]);
    if (room) showChosen();
    else paintSelection();
    sheetMenu(doc, e, room);
    return;
  }
  const el = els.get(box.dataset.key);
  if (!el) return;
  const it = el.it;
  const key = it.key;
  // En « Modifier », le clic droit choisit l'élément s'il ne l'était pas : « Aligner » range ce qu'on voit choisi.
  if (editing && !doc.faceSel.has(key)) {
    doc.faceSel = new Set([key]);
    paintSelection();
    emit('selection');
  }
  const styles = it.decor ? [] : stylesFor(it.type, it.control, fieldsOf(doc));
  const graph = el.handle?.graph;
  // Ce qui est choisi dans un panneau, dans des onglets : de quoi l'en sortir ; et, dans des onglets, le mettre sur un autre.
  const inside = insideOf(doc);
  const held = editing ? chosenEls(doc).map((x) => x.it.key).filter((k) => inside.has(k) && !isPopup(els.get(inside.get(k))?.it.decor)) : [];
  const holders = new Set(held.map((k) => inside.get(k)));
  const holder = holders.size === 1 ? els.get([...holders][0])?.it : null;
  const tabs = holder?.decor === 'tabs' ? pagesOf(holder.item) : [];
  showMenu(e.clientX, e.clientY, [
    ...(graph ? [
      { label: 'Échelle automatique', disabled: !graph.zoomed(), action: () => graph.auto() },
      it.style === 'chart' ? { label: 'Effacer le graphe', action: () => clearChart(doc, it) } : null,
      { label: 'Copier les valeurs', action: () => copyText(graph.text(), 'Les valeurs du graphe sont dans le presse-papiers : collez-les dans un tableur.') },
      { label: 'Enregistrer l\'image…', action: () => saveImage(graph.image(it.props.label || it.v.name), it.props.label || it.v.name) },
      '-',
    ] : []),
    { label: 'Régler cet élément…', action: () => editElement(doc, key) },
    ...(styles.length > 1 ? ['-', ...styles.map(([id, name]) => ({
      label: name, checked: it.style === id, action: () => changeFace(doc, () => doc.setPanelItem(key, { style: id, w: null, h: null, ...formStart(id, it.props) })),
    }))] : []),
    '-',
    editing ? { label: 'Aligner', disabled: !arrangeable(doc), items: arrangeItems(chosenCount(doc), arranging(doc), 'fc') } : null,
    ...(editing && it.decor && !isPopup(it.decor) ? [
      { label: 'Mettre devant', action: () => reorder(doc, [key], true) },
      { label: 'Mettre derrière', action: () => reorder(doc, [key], false) },
    ] : []),
    ...(editing ? ownEntries(keeping(doc), 'fc') : []),
    ...callbackItems(doc.project, it.props),
    editing && isPopup(it.decor) && doc.faceSel.size === 1 ? {
      key: 'fc-popup-parent', label: 'Dépend de',
      items: parentChoices(it.item, doc.panel).map(([id, label]) => ({ label, checked: id === (parentsOf(doc.panel).get(it.item.id) || ''), action: () => patchItems(doc, [[key, { parent: id }]]) })),
    } : null,
    editing && it.decor === 'tabs' ? { key: 'fc-tab-add', label: 'Ajouter un onglet', action: () => addTab(doc, key) } : null,
    editing && it.decor === 'menu' && doc.faceSel.size === 1 ? { key: 'fc-menu-add', label: 'Ajouter un menu', action: () => addMenu(menuHost(doc), key) } : null,
    editing && it.decor === 'menu' && doc.faceSel.size === 1 && menusOf(it.item).length ? { key: 'fc-menu-article', label: 'Ajouter un article', action: () => addArticle(menuHost(doc), key) } : null,
    held.length ? { key: 'fc-out', label: holder ? `Sortir de « ${holder.item.name} »` : 'Sortir de leur conteneur', action: () => moveOut(doc, held) } : null,
    tabs.length > 1 ? {
      label: 'Mettre sur l\'onglet',
      items: tabs.map((p) => ({
        label: p.title || p.id, checked: held.every((k) => pageIn(els.get(k).it.item, holder.item) === p.id),
        action: () => {
          doc.facePages.set(holder.key, p.id);   // la feuille les suit sur leur onglet : ils restent choisis
          drawn = '';
          patchItems(doc, held.map((k) => [k, { page: p.id }]));
        },
      })),
    } : null,
    it.decor || !shownOnDiagram(doc, it) ? null : { label: 'Montrer sur le diagramme', action: () => showOnDiagram(doc, it.v.id) },
    it.decor || it.v.scope !== 'global' ? null : { label: 'Ouvrir les variables globales', action: () => openGlobals(doc.project) },
    it.item && Number.isFinite(it.item.x) && !it.decor ? { label: 'Remettre à sa place d\'office', action: () => changeFace(doc, () => doc.setPanelItem(key, OFFICE)) } : null,
    { label: it.decor ? 'Supprimer' : 'Retirer de la face-avant', danger: true, action: () => removeItems(doc, [key]) },
  ]);
}

// Amène un élément sous les yeux : l'onglet où il est, de chacun des « onglets » qui le contiennent.
function bringUp(doc, key) {
  const items = new Map(faceItems(doc).map((it) => [it.key, it]));
  const inside = insideOf(doc);
  for (let k = key; inside.has(k); k = inside.get(k)) {
    const holder = items.get(inside.get(k));
    if (holder.decor === 'tabs') doc.facePages.set(holder.key, pageIn(items.get(k).item, holder.item));
  }
}

// Choisit un élément de la face-avant d'un VI, sous sa clé, pour le régler : la face-avant se montre, et sa fiche avec elle.
export function editElement(doc, key) {
  doc.faceMode = 'edit';
  bringUp(doc, key);
  doc.faceSel = new Set([key]);
  showFace(doc, true);
  render(true);
  emit('selection');
}

// Met un texte dans le presse-papiers, et le dit.
function copyText(text, said) {
  const done = () => toast(said, 'info', 4000);
  if (navigator.clipboard?.writeText) navigator.clipboard.writeText(text).then(done).catch(reportError);
  else reportError(new Error('Le presse-papiers n\'est pas accessible depuis cette page.'));
}

// Enregistre une image (une adresse « data: ») sous un nom.
function saveImage(url, name) {
  const link = h('a', { href: url, download: String(name || 'graphe').replace(/[^\p{L}\p{N} ._-]+/gu, '_') + '.png' });
  document.body.append(link);
  link.click();
  link.remove();
}

// ------------------------------------------------------------------------------------------------------------------
// Poser un élément : la palette, dans la boîte à outils de l'éditeur (elementpalette.js), et le menu de la feuille
// ------------------------------------------------------------------------------------------------------------------
//
// Comme sur une vue web, un clic pose l'élément à une place libre, et glissé, il arrive où on le lâche, dans le panneau ou
// les onglets qu'il vise. Mais un élément d'une face-avant montre toujours une variable, sauf un décor, une horloge, qui dit
// l'heure du PC, et un cadre web, qui montre la page de sa fiche : une forme posée arrive avec la sienne, une variable locale,
// dont l'accès est posé sur le diagramme, comme dans LabVIEW une commande y amène son terminal. Une variable n'a qu'un
// élément : déjà posée, un clic le choisit, et la glisser l'amène là.

// Ce que la palette propose : les variables du VI et du projet, puis les éléments, et les décors d'une face-avant.
const FACE_DECORS = ['label', 'frame', 'line', 'shape', 'panel', 'tabs', 'menu', 'popup'];
function paletteFamilies(doc) {
  const placed = new Map(faceItems(doc).filter((it) => !it.decor && !it.hidden).map((it) => [it.v.id, it]));
  const row = (v) => {
    const it = placed.get(v.id);
    const shown = { ...v, type: v.scope === 'global' ? v.type : typeOf(doc, v) };
    return variableRow(shown, {
      role: (it ? it.control : comesAsControl(doc, v)) ? 'une commande' : 'un indicateur', used: !!it,
      does: it ? 'Elle est sur la face-avant : cliquez pour la choisir' : 'Cliquez pour la montrer, ou glissez-la sur la feuille',
    });
  };
  return [
    {
      key: 'vars', title: 'Variables du VI', rows: doc.variables.filter((v) => onPanel(typeOf(doc, v))).map(row),
      why: 'Les entrées du VI ont leur commande, ses sorties leur indicateur ; une variable locale se montre si on la pose. Déjà posée, un clic la choisit.',
      tools: () => [barButton('fa-new-var', 'Créer une variable', { icon: 'add', title: 'locale au VI, et posée sur la face-avant', onclick: () => mine() && newVariable(mine()) })],
    },
    {
      key: 'globals', title: 'Variables globales', rows: doc.allVariables().filter((v) => v.scope === 'global' && onPanel(v.type)).map(row),
      why: 'Tous les VI du projet les lisent et les écrivent : la fenêtre les règle ou les montre, selon le rôle choisi dans la fiche.', topic: 'globales',
    },
    ownFamily({ create: () => openOwn(''), edit: openOwn }),
    ...elementFamilies(FACE_DECORS),
  ];
}

// Ce que devient une variable qu'on pose : une entrée se règle, une sortie se montre ; une variable locale se règle quand le
// diagramme ne fait que la lire. Une variable globale se montre, d'office : d'autres VI l'écrivent peut-être.
function comesAsControl(doc, v) {
  if (v.scope !== 'local') return v.scope === 'in' || v.scope === 'inout';
  const uses = doc.accesses(v.id);
  return uses.length > 0 && uses.every((n) => n.props.access === 'read');
}

// Où arrive ce qu'on pose : sous le pointeur (at, un point de la feuille), dans le conteneur visé (into) ; sinon à une place
// libre de ce qu'on voit, dans la fenêtre courante (homeOf) — celle du programme si cette face-avant en est l'IHM, la feuille
// sinon, ou une autre — ; à défaut, sous le reste.
function landing(doc, size, at, into) {
  if (at) return { ...dropSpot(at, size, into || undefined), in: into ? into.key.slice(2) : null, page: into?.page || null };
  const home = homeOf(doc);
  const taken = [...els.values()].filter((e) => e.box.parentNode === (home ? home.hold : sheet)).map((e) => rectOf(e.box));
  if (home) {
    const seen = seenOf(home);
    const spot = freeSpot(size, taken, [{ ...seen, x: seen.x - home.x, y: seen.y - home.y }, { x: 0, y: 0, w: home.w, h: home.h }]);
    return { ...(spot || { x: 2 * GRID, y: 2 * GRID }), in: home.key.slice(2), page: null };
  }
  const z = frameOf(doc);
  return freeSpot(size, taken, [z && seenOf(z), z, viewed()].filter(Boolean)) || { x: 2 * GRID, y: snap(extentOf(els).bottom + 2 * GRID, GRID) };
}

// Fait un geste qui pose l'élément key, ou plusieurs, le choisit et l'amène à l'écran. make() le pose et rend sa clé.
function posed(doc, make) {
  let keys = [];
  doc.faceMode = 'edit';
  changeFace(doc, () => {
    keys = [make()].flat();
    doc.faceSel = new Set(keys);
  });
  emit('selection');
  els.get(keys[0])?.box.scrollIntoView({ block: 'nearest', inline: 'nearest' });
}

// La valeur de départ d'une variable neuve de ce type ; un cluster a celles de ses champs.
const startOf = (type) => (isCluster(splitType(type).item || type) ? undefined : defaultValue(type));

// Crée une variable locale, pose son accès sur le diagramme et son élément ici.
function poseNew(doc, { name, type, control, style = null, more = {} }, place) {
  let v = null;
  posed(doc, () => {
    v = doc.addVariable({ name, type, scope: 'local', default: startOf(type) });
    placeAccess(doc, v, control ? 'read' : 'write');
    doc.setPanelItem('v:' + v.id, { ...place, role: control ? 'control' : null, style, ...bornWith(styleOf(type, control, style, fieldsOf(doc))), ...more });
    return 'v:' + v.id;
  });
  toast(`« ${v.name} » est créée, une variable locale. ${control ? 'Sa lecture' : 'Son écriture'} est posée sur le diagramme, sous le reste.`, 'info', 6000);
}

// Un décor neuf : sa sorte dans le VI, et ce qu'il a d'office.
const DECOR_STARTS = {
  label: ['text', { text: 'Texte' }], frame: ['frame', { w: 240, h: 160, text: 'Cadre' }], panel: ['panel', { w: 240, h: 160, text: 'Panneau' }],
  tabs: ['tabs', { w: 320, h: 200, pages: [{ id: 'onglet1', title: 'Onglet 1' }, { id: 'onglet2', title: 'Onglet 2' }] }],
  line: ['line', {}], shape: ['shape', {}], clock: ['clock', {}], web: ['web', {}],
};
// more : les réglages que la ligne de la palette lui donne.
function poseDecor(doc, kind, place, more = {}) {
  if (kind === 'menu') {
    addBar(doc, place);
    return;
  }
  const [sort, start] = DECOR_STARTS[kind];
  posed(doc, () => 'd:' + doc.addPanelDecor(sort, { ...place, ...start, ...bornWith(kind), ...more }).id);
}

// Pose une variable du VI ou du projet ; celle qui a déjà son élément l'amène où on la lâche, ou le choisit.
function poseVariable(doc, id, at, into) {
  const v = doc.variable(id) || doc.globals().find((g) => g.id === id);
  if (!v) return;
  const key = (doc.variable(id) ? 'v:' : 'g:') + id;
  const it = faceItems(doc).find((x) => x.key === key && !x.hidden);
  if (it && !at) {
    editElement(doc, key);
    els.get(key)?.box.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    return;
  }
  const type = v.scope === 'global' ? v.type : typeOf(doc, v);
  const control = it ? it.control : comesAsControl(doc, v);
  // Une image qu'on pose se montre ; tant qu'on n'en dit rien, elle se lit en toutes lettres (styleOf).
  const first = stylesFor(type, control, fieldsOf(doc))[0][0];
  const style = it || styleOf(type, control, null, fieldsOf(doc)) === first ? {} : { style: first };
  const born = it || doc.panelItem(key) ? {} : bornWith(first);
  const place = landing(doc, defaultSize(type, control, it ? it.style : first), at, into);
  posed(doc, () => {
    doc.setPanelItem(key, { ...place, ...style, ...born, hidden: null, ...(it || (v.scope !== 'local' && v.scope !== 'global') ? {} : { role: control ? 'control' : null }) });
    return key;
  });
}

// Pourquoi une pièce d'un élément à soi ne va pas sur une face-avant (piecesApart, ownmodel.js).
const LEFT_OUT = {
  kind: 'une face-avant n\'a ni image de dossier ni bloc HTML',
  again: 'une face-avant montre chaque variable une fois',
  type: 'le type de la valeur est celui d\'un autre projet',
};
// Pose un élément à soi : ses pièces, chacune un élément comme un autre, et une variable locale pour chacune de ses valeurs. Elles sont
// choisies ensemble : on les déplace encore d'un geste.
function poseOwn(doc, element, at, into) {
  const { pieces, values, left, depth } = piecesApart(element, (kind) => kind === 'menu' || kind in DECOR_STARTS);
  const without = Object.entries(LEFT_OUT).map(([why, said]) => [left.filter((p) => p.why === why).map((p) => p.id).join(', '), said]).filter(([ids]) => ids)
    .map(([ids, said]) => `Sans ${ids} : ${said}.`);
  if (depth + depthIn(doc, into) > HOLD_DEPTH || !pieces.length) {
    toast(pieces.length ? TOO_DEEP : without.join(' '), 'error', 6000);
    return;
  }
  const place = landing(doc, element, at, into);
  const block = blockFor(element, (name) => doc.uniqueVariableName(name) !== name);
  const vars = new Map();   // valeur -> sa variable
  posed(doc, () => {
    for (const value of values) {
      const { id, type, role, seen } = value;
      const control = role === 'control';
      const v = doc.addVariable({ name: doc.uniqueVariableName(variableFor(block, element, value)), type, scope: 'local', default: startOf(type) });
      vars.set(id, v);
      placeAccess(doc, v, control ? 'read' : 'write');
      if (!seen) doc.setPanelItem('v:' + v.id, { role: control ? 'control' : null, hidden: true, ...bornWith('field') });
    }
    const made = new Map();   // pièce -> sa clé ici
    for (const { id, kind, decor, value, more, set } of pieces) {
      const v = vars.get(value);
      if (decor) {
        const item = doc.addPanelDecor(DECOR_STARTS[kind]?.[0] || kind, set);
        made.set(id, panelKey(item));
        if (v) item[kind === 'tabs' ? 'pageVar' : 'menuVar'] = v.id;
        continue;
      }
      const { type, role } = values.find((x) => x.id === value);
      const control = role === 'control';
      made.set(id, 'v:' + v.id);
      doc.setPanelItem('v:' + v.id, {
        ...set, role: control ? 'control' : null, style: styleOf(type, control, null, fieldsOf(doc)) === kind ? null : kind, more: more.length ? more.map((x) => vars.get(x).id) : null,
      });
    }
    for (const { id, in: holder, page, x, y, rules } of pieces) {
      doc.setPanelItem(made.get(id), {
        ...(holder ? { in: made.get(holder).slice(2), page, x, y } : { in: place.in, page: place.page, x: place.x + x, y: place.y + y }),
        ...(rules.length ? { rules: rules.map((rule) => ({ ...rule, var: vars.get(rule.var).id })) } : {}),
      });
    }
    // Ses décors gardent entre eux l'ordre du modèle : un conteneur neuf arrive sinon derrière tout le reste.
    const own = new Set([...made.values()].map((key) => doc.panelItem(key)));
    doc.panel = [...doc.panel.filter((it) => !own.has(it)), ...own];
    return pieces.filter((p) => !p.in).map((p) => made.get(p.id));
  });
  const names = [...vars.values()].map((v) => `« ${v.name} »`);
  const created = names.length > 4 ? `${names.length} variables locales sont créées, de ${names[0]} à ${names[names.length - 1]}. Leurs accès sont posés sur le diagramme, sous le reste.`
    : names.length > 1 ? `${names.slice(0, -1).join(', ')} et ${names[names.length - 1]} sont créées, des variables locales. Leurs accès sont posés sur le diagramme, sous le reste.`
      : names.length ? `${names[0]} est créée, une variable locale. Son accès est posé sur le diagramme, sous le reste.` : '';
  if (created || without.length) toast([created, ...without].filter(Boolean).join(' '), 'info', 7000);
}

// Combien de conteneurs aurait autour de lui ce qu'on lâche dans celui-ci.
function depthIn(doc, into) {
  const inside = insideOf(doc);
  let depth = into ? 1 : 0;
  for (let k = into?.key; inside.has(k); k = inside.get(k)) depth++;
  return depth;
}

// De quoi garder comme élément à soi ce qu'on a choisi ici (keepOwn, ownsheet.js) : la face-avant, dite comme une vue. Aucun de ses
// éléments n'est un bloc, aucun n'a d'image.
function keeping(doc) {
  const said = () => viewLike(faceItems(doc));
  const named = (make) => make(said().names);
  return {
    project: doc.project, fields: fieldsOf(doc), items: () => said().items, vars: () => said().variables, has: () => false,
    boxes: () => named((names) => new Map([...els].map(([key, e]) => [names.get(key), placeOf(e.box)]))),
    chosen: () => named((names) => [...doc.faceSel].map((key) => names.get(key)).filter(Boolean)),
  };
}

// Pose ce qu'on a pris dans la palette. at : où, sur la feuille ; into : le conteneur où on le lâche ; d'une fenêtre, celle qui
// est dessous (windowAt).
function pose(doc, spec, at = null, into = null) {
  if (!doc || turning(doc)) return;
  if (isPopup(spec.kind)) {
    addPopup(doc, at, into);
    return;
  }
  if (spec.own) {
    const element = ownElements().find((e) => e.name === spec.own);
    if (element) poseOwn(doc, element, at, into);
    return;
  }
  if (depthIn(doc, into) > HOLD_DEPTH) {
    toast(TOO_DEEP, 'error');
    return;
  }
  if (spec.var) {
    poseVariable(doc, spec.var, at, into);
    return;
  }
  if (spec.kind in DECOR_STARTS || FACE_DECORS.includes(spec.kind)) {
    const more = comesWith(spec);
    const { w, h: tall } = decorSize({ decor: spec.kind, item: more });
    poseDecor(doc, spec.kind, landing(doc, { w: w || 60, h: tall || 20 }, at, into), more);
    return;
  }
  const type = sampleType(spec.kind);
  const control = spec.role === 'control';
  if (!type) return;
  const name = nameOf(spec.kind, control);
  poseNew(doc, {
    name: doc.uniqueVariableName(name[0].toLowerCase() + name.slice(1)), type, control, more: { ...formStart(spec.kind, {}), ...comesWith(spec) },
    style: styleOf(type, control, null, fieldsOf(doc)) === spec.kind ? null : spec.kind,
  }, landing(doc, defaultSize(type, control, spec.kind, spec.set || {}), at, into));
}

// Celle qu'une règle suivra (ruleedit.js), qui n'existe pas encore : une variable locale, que le diagramme écrit et que la feuille ne
// montre pas. write(identifiant, type) : ce qu'elle change à l'élément.
async function followNew(doc, key, read, write) {
  try {
    const made = await askVariable(doc, `de « ${doc.cls ? doc.member : doc.name} ».`, read);
    if (!made || !S.tabs.includes(doc) || turning(doc) || !faceItems(doc).some((it) => it.key === key)) return;
    changeFace(doc, () => {
      const v = doc.addVariable({ name: made.name, type: made.type, scope: 'local', default: defaultValue(made.type) });
      placeAccess(doc, v, 'write');
      doc.setPanelItem(key, write(v.id, made.type));
    });
    emit('selection');
    toast(`« ${made.name} » est créée, une variable locale. Son écriture est posée sur le diagramme, sous le reste : reliez-y ce qu'elle doit dire.`, 'info', 9000);
  } catch (err) {
    reportError(err);
  }
}

// Une variable de plus, demandée d'ici : son nom, son type, son rôle.
async function newVariable(doc) {
  try {
    const made = await askVariable(doc, `de « ${doc.cls ? doc.member : doc.name} ».`);
    if (!made || !S.tabs.includes(doc) || turning(doc)) return;
    const control = made.role === 'control';
    poseNew(doc, { name: made.name, type: made.type, control }, landing(doc, defaultSize(made.type, control, stylesFor(made.type, control, fieldsOf(doc))[0][0])));
  } catch (err) {
    reportError(err);
  }
}

// Un graphe de plus, par le menu de la feuille. signal : le graphe d'un signal, dont le type est ajouté au projet s'il n'y
// est pas.
async function addGraph(doc, kind, place, signal = false) {
  try {
    const type = signal ? await ensureSignalType(doc.project) : sampleType(kind);
    const name = nameOf(kind, false);
    poseNew(doc, { name: doc.uniqueVariableName(signal ? 'signal' : name[0].toLowerCase() + name.slice(1)), type, control: false, style: kind }, place);
  } catch (err) {
    reportError(err);
  }
}

// Le menu du fond de la feuille, ou de l'intérieur d'une fenêtre (room) : ce qu'on y ajoute arrive où l'on a cliqué.
function sheetMenu(doc, e, room = null) {
  const at = sheetPoint(e);
  const over = windowAt(doc, e);
  const base = room || { x: 0, y: 0 };
  const place = { x: snap(Math.max(0, at.x - base.x), GRID), y: snap(Math.max(0, at.y - base.y), GRID), ...(room ? { in: room.key.slice(2) } : {}) };
  const hidden = faceItems(doc).filter((it) => it.hidden);
  const locals = doc.variables.filter((v) => v.scope === 'local' && !doc.panelItem('v:' + v.id) && onPanel(typeOf(doc, v)));
  // Les globales du projet : deux sous-menus, l'un par rôle. Une constante ne se règle pas : elle n'est qu'un indicateur.
  const globals = faceGlobals(doc);
  const settable = globals.filter((g) => !g.const);
  const pose = (list, control) => list.map((g) => ({ label: g.name, hint: g.const ? 'constante' : typeLabel(g.type), action: () => placeGlobal(doc, g.id, control, place) }));
  const add = (make) => {
    doc.faceMode = 'edit';
    changeFace(doc, make);
  };
  showMenu(e.clientX, e.clientY, [
    { label: 'Ajouter un texte', action: () => poseDecor(doc, 'label', place) },
    { label: 'Ajouter un cadre', action: () => poseDecor(doc, 'frame', place) },
    { label: 'Ajouter un panneau', action: () => poseDecor(doc, 'panel', place) },
    { label: 'Ajouter des onglets', action: () => poseDecor(doc, 'tabs', place) },
    { label: 'Ajouter une barre de menus', action: () => poseDecor(doc, 'menu', place) },
    // À part, à une place libre — là où l'on a cliqué, hors de toute fenêtre — ; ou dans celle-ci.
    { label: 'Ajouter une fenêtre', action: () => addPopup(doc, over ? null : at) },
    over ? { label: 'Ajouter une fenêtre dedans', action: () => addPopup(doc, at, over) } : null,
    '-',
    { label: 'Ajouter un graphe déroulant', hint: 'un nombre à chaque tour', action: () => addGraph(doc, 'chart', place) },
    { label: 'Ajouter un graphe', hint: 'un tableau', action: () => addGraph(doc, 'graph', place) },
    { label: 'Ajouter un graphe de signal', hint: 'des valeurs et leur pas', action: () => addGraph(doc, 'graph', place, true) },
    { label: 'Ajouter un graphe XY', hint: 'des complexes, X et Y', action: () => addGraph(doc, 'xy', place) },
    locals.length ? '-' : null,
    ...locals.flatMap((v) => [
      { label: `Poser « ${v.name} » en indicateur`, action: () => add(() => doc.setPanelItem('v:' + v.id, { ...place, ...bornWith('field') })) },
      { label: `Poser « ${v.name} » en commande`, action: () => add(() => doc.setPanelItem('v:' + v.id, { ...place, role: 'control', ...bornWith('field') })) },
    ]),
    globals.length ? '-' : null,
    globals.length ? { label: 'Poser une variable globale en indicateur', items: pose(globals, false) } : null,
    settable.length ? { label: 'Poser une variable globale en commande', items: pose(settable, true) } : null,
    hidden.length ? '-' : null,
    ...hidden.map((it) => ({ label: `Remettre « ${it.v.name} »`, action: () => changeFace(doc, () => doc.setPanelItem(it.key, { hidden: null })) })),
    '-',
    { label: 'Tout remettre en place', disabled: !doc.panel.some((it) => (it.var || it.global) && Number.isFinite(it.x)), action: () => changeFace(doc, () => {
      for (const it of doc.panel) {
        if (!it.var && !it.global) continue;
        for (const k of Object.keys(OFFICE)) delete it[k];
      }
      doc.panel = doc.panel.filter((it) => !it.var || Object.keys(it).length > 1);
    }) },
    room ? { label: 'Supprimer la fenêtre', danger: true, action: () => removeItems(doc, [room.key]) } : null,
  ]);
}

// Retire des éléments, et ce qu'ils contiennent. À appeler dans change() ; rend les clés de tout ce qui est parti.
// Une entrée, une sortie n'est plus montrée (elle se remet par le menu de la feuille) ; une variable locale, une variable
// globale et un décor quittent la face-avant — sauf la commande qui reçoit l'article choisi dans une barre de menus qui
// reste : elle ne se montre plus, et la barre la règle toujours.
function discard(doc, keys) {
  const items = faceItems(doc);
  const gone = [...withHeld(faceHolders(items), keys)];
  leavePopups(doc.panel, new Set(gone.filter((key) => key.startsWith('d:')).map((key) => key.slice(2))));
  const told = new Set(items.filter((x) => x.decor === 'menu' && !gone.includes(x.key)).map((x) => articleTeller(x, items)?.key));
  for (const key of gone) {
    const it = items.find((x) => x.key === key);
    if (!it) continue;
    if (it.decor || (!told.has(key) && (it.v.scope === 'local' || it.v.scope === 'global'))) doc.dropPanelItem(key);
    else doc.setPanelItem(key, { hidden: true });
  }
  // Ce qui se disait dans un conteneur parti n'est plus dans rien : une entrée, une sortie retirée avec lui se remettra à
  // sa place d'office.
  const left = new Set(doc.panel.filter((it) => !it.var && !it.global).map((it) => it.id));
  for (const it of doc.panel) {
    if (typeof it.in === 'string' && !left.has(it.in)) for (const k of ['in', 'page', 'x', 'y']) delete it[k];
  }
  return gone;
}

// Retire des éléments : supprimer un panneau, des onglets retire ce qui est posé dedans, et le dit.
function removeItems(doc, keys) {
  const asked = new Set(keys);
  let more = 0;
  changeFace(doc, () => {
    more = discard(doc, keys).filter((key) => !asked.has(key)).length;
  });
  doc.faceSel.clear();
  emit('selection');
  if (more) toast(`${more > 1 ? `Les ${more} éléments posés dedans sont retirés` : 'L\'élément posé dedans est retiré'} aussi. Ctrl+Z rend le tout.`, 'info', 6000);
}

// Le diagramme de ce VI se sert-il de la variable de l'élément ? Une globale posée ici peut n'être lue et écrite que par
// d'autres VI ; une commande peut ne servir qu'à appeler son VI de rappel (format 50).
const shownOnDiagram = (doc, it) => doc.usesOnDiagram(it.v.id) > 0;

function showOnDiagram(doc, varId) {
  // Un accès, ou à défaut la boucle dont un registre travaille sur la variable (0.20), la structure d'événements qui
  // l'écoute (format 46), ou le nœud « Propriétés » qui vise son élément (format 47).
  const access = doc.accesses(varId)[0] || doc.registersOn(varId)[0]?.node || doc.firstListener(varId) || doc.propsOn(varId)[0];
  showFace(doc, false);
  if (!access) return;
  doc.reveal(access.id);
  doc.sel.nodes = new Set([access.id]);
  doc.sel.wires.clear();
  emit('doc', doc);
  emit('selection');
}

// « Tout choisir » : ce qui est posé au même endroit que ce qui est choisi — dans le même conteneur, sur l'onglet qu'on
// y voit ; d'une fenêtre choisie, ce qu'elle contient — ; sans cela, ce qui est posé sur la fenêtre courante, ou sur la
// feuille. Ce qu'un conteneur contient le suit sans être choisi avec lui.
function chooseAll(doc) {
  const holdOf = (e) => (isPopup(e.it.decor) ? innerOf(e.box)?.hold : e.box.parentNode);
  const parents = new Set([...doc.faceSel].map((k) => els.get(k)).filter(Boolean).map(holdOf));
  const front = els.get('d:' + frontOf(doc));
  const parent = parents.size === 1 ? [...parents][0] : front ? holdOf(front) : sheet;
  const all = [...els].filter(([, e]) => e.box.parentNode === parent && !isPopup(e.it.decor)).map(([key]) => key);
  if (!all.length) return;
  doc.faceSel = new Set(all);
  paintSelection();
  emit('selection');
}

// Le clavier de la face-avant, quand le pointeur n'est pas dans un champ : rend vrai si la touche est prise.
export function faceKey(e) {
  const doc = mine();
  if (!doc) return false;
  const mod = e.ctrlKey || e.metaKey;
  if (doc.faceMode !== 'edit') return false;
  if (e.key === 'Delete' || e.key === 'Backspace') {
    if (doc.faceSel.size) removeItems(doc, [...doc.faceSel]);
    return true;
  }
  if (e.key === 'Escape') {
    doc.faceSel.clear();
    paintSelection();
    emit('selection');
    return true;
  }
  if (mod && e.key.toLowerCase() === 'a') {
    chooseAll(doc);
    return true;
  }
  if (e.key.startsWith('Arrow') && doc.faceSel.size) {
    const dx = e.key === 'ArrowLeft' ? -GRID : e.key === 'ArrowRight' ? GRID : 0;
    const dy = e.key === 'ArrowUp' ? -GRID : e.key === 'ArrowDown' ? GRID : 0;
    // Le coin de ce qui est choisi vient sur la grille, puis avance d'un pas ; chacun le suit du même pas : ce qu'on a
    // rangé au pixel reste rangé. Un élément seul vient sur la grille, comme avant. Les places sont comptées d'où chacun
    // est posé : dans un conteneur, la grille est celle de son intérieur.
    const rects = chosenEls(doc).map((e) => ({ key: e.it.key, ...rectOf(e.box) }));
    if (!rects.length) return true;
    const [sx, sy] = stepOnGrid({ x: Math.min(...rects.map((r) => r.x)), y: Math.min(...rects.map((r) => r.y)) }, dx, dy, GRID);
    changeFace(doc, () => {
      for (const r of rects) doc.setPanelItem(r.key, withinEdges(els.get(r.key), r.x + sx, r.y + sy));
    });
    return true;
  }
  return false;
}

// ------------------------------------------------------------------------------------------------------------------
// La fiche : la face-avant, ou l'élément choisi
// ------------------------------------------------------------------------------------------------------------------

export function renderFaceInspector(rootEl, doc, titleLine) {
  const items = faceItems(doc);
  const chosen = doc.faceMode === 'edit' ? items.filter((it) => doc.faceSel.has(it.key)) : [];
  if (chosen.length === 1) {
    elementSheet(rootEl, doc, chosen[0], titleLine);
    return;
  }
  const shown = items.filter((it) => !it.decor && !it.hidden);
  const controls = shown.filter((it) => it.control).length;
  const refusal = faceRefusal(doc);
  const less = faceLess(doc);
  put(rootEl,
    titleLine(doc.cls ? doc.member : doc.name, 'faceavant', 'la face-avant'),
    h('p', { class: 'insp-kind' }, `Face-avant du VI « ${doc.name} »`),
    chosen.length > 1 ? remark('face-count', `${chosen.length} éléments choisis`, 'Les flèches les déplacent, Suppr les retire.')
      : remark('face-count', `${controls} commande${controls > 1 ? 's' : ''}, ${shown.length - controls} indicateur${shown.length - controls > 1 ? 's' : ''}`),
    ...(chosen.length > 1 ? arrangeButtons(arrangeGroups(chosenCount(doc), arranging(doc), 'fa')) : []),
    chosen.length > 1 ? ownButtons(keeping(doc), 'fa') : null,
    // Leur état et leur apparence, réglés ensemble : ce que toutes leurs formes ont en commun (elementfields.js).
    ...(chosen.length > 1 ? [drawnFields, lookFields].flatMap((of) => of(chosen, { write: (patches) => patchItems(doc, patches), prefix: 'fa', again: () => emit('selection') })) : []),
    refusal ? h('p', { class: 'insp-hint warn', 'data-key': 'face-refusal' }, refusal) : null,
    less.length ? remark('face-less', `Sans élément : ${less.map((v) => `« ${v.name} »`).join(', ')}`,
      `${less.map((v) => `« ${v.name} » : ${typeLabel(typeOf(doc, v))}`).join(' ; ')}. ${less.length > 1 ? 'Elles partent' : 'Elle part'} non créée${less.length > 1 ? 's' : ''} quand le VI s'exécute seul.`) : null);
  if (isMain(doc) && chosen.length === 0) ihmSheet(rootEl, doc);
  else if (chosen.length === 0 && popupsOf(doc.panel).length) popupCount(rootEl, doc);
}

// Les réglages d'un graphe (0.60) : ses axes, son tracé, ses courbes.
function graphSheet(rootEl, doc, it, { set, text, number }) {
  const chart = it.style === 'chart';
  const regular = it.style === 'graph' && !isSignal(it.type, fieldsOf(doc));
  const yesNo = (key, on, off, yes, label, hint) => field(label, select('fa-' + key, it.props[key] ? '1' : '', [['', off], ['1', yes]],
    (v) => set({ [key]: v === '1' ? on : null })), hint);
  put(rootEl,
    text('xLabel', 'Nom de l\'axe X', 'Écrit sous l\'axe : temps (s), fréquence (Hz).'),
    text('yLabel', 'Nom de l\'axe Y', 'Écrit le long de l\'axe : tension (V).'),
    number('yMin', 'Y minimum', 'Le bas de l\'axe Y ; vide : automatique.'),
    number('yMax', 'Y maximum', 'Le haut de l\'axe Y ; vide : automatique.'),
    chart ? null : number('xMin', 'X minimum', 'La gauche de l\'axe X ; vide : automatique.'),
    chart ? null : number('xMax', 'X maximum', 'La droite de l\'axe X ; vide : automatique.'),
    regular ? number('x0', 'Origine de X', 'L\'abscisse du premier point du tableau ; vide : 0.') : null,
    regular ? number('dx', 'Pas de X', 'L\'écart entre deux points : 0.001 pour un point par milliseconde ; vide : 1.') : null,
    field('Tracé', select('fa-plot', it.props.plot || defaultPlot(it.type, it.style), [['line', 'Ligne'], ['points', 'Points'], ['both', 'Ligne et points']],
      (v) => set({ plot: v === defaultPlot(it.type, it.style) ? null : v })), 'Des points reliés par une ligne, ou chacun sa marque.'),
    chart ? number('history', 'Historique', 'Le nombre de points que le graphe garde : 1 024 d\'office, 65 536 au plus.') : null,
    chart ? field('Axe X', select('fa-xMode', it.props.xMode === 'time' ? 'time' : 'index', [['index', 'Numéro du point'], ['time', 'Temps écoulé (s)']],
      (v) => set({ xMode: v === 'time' ? 'time' : null })), 'Le rang de chaque écriture, ou l\'instant où le diagramme l\'a faite.') : null,
    chart ? yesNo('clearOnRun', true, 'Le graphe continue', 'Le graphe s\'efface', 'À chaque exécution', 'Garder les points des exécutions précédentes, ou repartir d\'un graphe vide.') : null,
    it.style === 'xy' ? yesNo('square', true, 'Libre', 'Orthonormé', 'Repère', 'Orthonormé : une unité a la même longueur sur les deux axes ; un cercle reste un cercle.') : null,
    field('Noms des courbes', textInput('fa-names', it.props.names ?? '', (v) => set({ names: v.replace(/\s+$/, '') }), true),
      'Un par ligne, dans l\'ordre des courbes ; une ligne vide garde le nom d\'office.'));
  // Les autres indicateurs de la face-avant que ce graphe peut tracer avec le sien.
  const items = faceItems(doc);
  const choices = moreChoices(doc, it, items);
  if (!choices.length) return;
  const now = moreOf(doc, it, items).map((o) => o.v.id);
  put(rootEl, fieldGroup('fa-more', 'Tracer aussi', 'Les indicateurs de cette face-avant qui se tracent de la même façon : cochés, ce graphe montre aussi leur courbe.',
    choices.map((o) => h('label', { class: 'insp-check' },
      h('input', {
        type: 'checkbox', 'data-key': 'fa-more-' + o.v.id, checked: now.includes(o.v.id) ? true : null,
        onchange: (e) => {
          const next = e.target.checked ? [...now, o.v.id] : now.filter((id) => id !== o.v.id);
          set({ more: next.length ? next : null });
        },
      }),
      h('span', {}, o.v.name)))));
}

// Règle plusieurs éléments d'un seul geste, qui s'annule d'un coup. patches : [[clé, retouche]].
function patchItems(doc, patches) {
  changeFace(doc, () => {
    for (const [key, patch] of patches) doc.setPanelItem(key, patch);
  });
}

const DECOR_NAMES = {
  text: 'Texte', frame: 'Cadre', panel: 'Panneau', tabs: 'Onglets', menu: 'Barre de menus', line: 'Trait', shape: 'Forme', clock: 'Horloge', web: 'Cadre web',
  popup: 'Fenêtre',
};

// Où est posé un élément, dans sa fiche : ce qui le contient (« Dans ») et, dans des onglets, son onglet. Rien tant que
// la face-avant n'a ni panneau, ni onglets, ni fenêtre où le mettre. Une fenêtre, elle, n'est dans rien.
function holderFields(doc, it) {
  if (isPopup(it.decor)) return [];
  const items = faceItems(doc).filter((x) => !x.hidden);
  const inside = faceHolders(items);
  const own = withHeld(inside, [it.key]);   // lui, et ce qu'il contient : il n'y entre pas
  const holders = items.filter((x) => holds(x.decor) && !own.has(x.key));
  if (!holders.length) return [];
  const holder = items.find((x) => x.key === inside.get(it.key)) || null;
  const pages = holder?.decor === 'tabs' ? pagesOf(holder.item) : [];
  return [
    field('Dans', select('fa-in', holder ? holder.key : '', [['', 'La feuille'], ...holders.map((x) => [x.key, decorChoice(x.item)])], (v) => moveInto(doc, it.key, v)),
      'Le panneau, les onglets ou la fenêtre qui le contiennent : il se déplace, se grise et se cache avec eux, et sa place se compte du bord de leur intérieur. On l\'y dépose aussi à la souris.'),
    pages.length > 1 ? field('Onglet', select('fa-page', pageIn(it.item, holder.item), pages.map((p) => [p.id, p.title || p.id]), (v) => {
      doc.facePages.set(holder.key, v);   // la feuille le suit sur son onglet
      drawn = '';
      patchItems(doc, [[it.key, { page: v }]]);
    }), 'Celui des onglets de son conteneur où il se voit.') : null,
  ];
}

// Des onglets, dans leur fiche : celui qu'on voit sur la feuille — son titre, son nom, sa place dans la liste —, de quoi
// en ajouter et en retirer ; où est leur barre ; et la variable qui dit l'onglet montré, par laquelle le diagramme le
// sait ou le choisit.
function tabsFields(doc, it, set) {
  const key = it.key;
  const pages = pagesOf(it.item);
  const box = els.get(key)?.box;
  const current = (box && shownPage(box)) || pages[0]?.id || '';
  const k = pages.findIndex((p) => p.id === current);
  const items = faceItems(doc);
  const inside = faceHolders(items);
  const here = withHeld(inside, items.filter((x) => inside.get(x.key) === key && pageIn(x.item, it.item) === current).map((x) => x.key)).size;
  // Les variables qui peuvent dire un onglet : celles que la face-avant montre — entrées, sorties, locales et globales
  // posées —, un nombre ou un texte.
  const fit = items.filter((x) => !x.decor && saysPage(x.type));
  const said = typeof it.item.pageVar === 'string' ? it.item.pageVar : '';
  const bound = fit.find((x) => x.v.id === said) || null;
  const choices = [['', '(aucune)'], ...fit.map((x) => [x.v.id, `${x.v.name} — ${typeLabel(x.type)}, ${x.control ? 'commande' : 'indicateur'}`])];
  if (said && !bound) choices.push([said, `« ${said} » (${items.some((x) => !x.decor && x.v.id === said) ? 'ni un nombre ni un texte' : 'absente de cette face-avant'})`]);
  let id = current;   // le même quand on vient de le renommer, et que la fiche n'est pas encore redessinée (held.js)
  const told = !bound ? 'Une variable que cette face-avant montre : un nombre — le rang de l\'onglet, à partir de 0 — ou un texte — son nom. '
    + 'Une commande : la face-avant la règle à chaque changement d\'onglet, et le diagramme change d\'onglet en l\'écrivant. Un indicateur : seul le diagramme choisit l\'onglet.'
    : (bound.type === 'string' ? `Elle vaut le nom de l'onglet montré : « ${current} » pour celui-ci. ` : `Elle vaut le rang de l'onglet montré, à partir de 0 : ${Math.max(0, k)} pour celui-ci. `)
      + (bound.control ? 'Une commande : la face-avant la règle à chaque changement d\'onglet, et le diagramme change d\'onglet en l\'écrivant.'
        : 'Un indicateur : seul le diagramme choisit l\'onglet. Tant qu\'il tourne, la barre d\'onglets ne se clique pas.')
      + ' Une valeur qui ne désigne aucun onglet les laisse où ils sont.';
  return [
    h('div', { class: 'insp-sub' }, 'Onglets'),
    remark('fa-pages-count', `${pages.length} onglet${pages.length > 1 ? 's' : ''} ; ici, ${here} élément${here > 1 ? 's' : ''}`,
      'Un élément entre dans l\'onglet montré quand on le lâche dedans. Un clic sur un onglet, sur la feuille, montre son contenu ; les onglets se déplacent par leur barre ou leur bord.'),
    k < 0 ? null : field('Onglet', select('fa-pages', current, pages.map((p, n) => [p.id, `${n + 1}. ${p.title || p.id}`]), (v) => showTab(doc, key, v)),
      'Celui dont la feuille montre le contenu. Le premier de la liste est celui qu\'on voit au départ.'),
    k < 0 ? null : field('Titre', textInput('fa-pages-title', pages[k].title ?? '', (v) => editTab(doc, key, id, { title: v })), 'Écrit sur son onglet ; vide : son nom.'),
    k < 0 ? null : field('Nom', textInput('fa-pages-id', current, (v) => { id = editTab(doc, key, id, { id: v }); }), 'Une variable de texte le dit au diagramme par ce nom.'),
    tabTools('fa', k, pages.length, { add: () => addTab(doc, key), move: (by) => moveTab(doc, key, id, by), remove: () => removeTab(doc, key, id) }),
    field('Barre', select('fa-side', sideOf(it.item), [['top', 'En haut'], ['bottom', 'En bas'], ['left', 'À gauche'], ['right', 'À droite'], ['none', 'Cachée']],
      (v) => set({ side: v === 'top' ? null : v })), 'Où sont les onglets. Cachée : seule la variable liée change alors l\'onglet montré.'),
    field('Variable', select('fa-pages-var', bound ? bound.v.id : said, choices, (v) => set({ pageVar: v })), told),
  ];
}

// Une barre de menus, dans sa fiche : l'entrée qu'on règle — un menu, un article, un séparateur —, de quoi en ajouter,
// en déplacer et en retirer, le bord où la barre est collée (menuedit.js) ; et la variable qui reçoit le nom de
// l'article choisi.
function menuFields(doc, it) {
  const key = it.key;
  const host = menuHost(doc);
  const { fields, clicked } = entryFields(host, key, it.item, {
    sheet: 'La feuille',
    named: 'La variable de la barre le reçoit quand on le choisit. Chaque nom ne sert qu\'une fois dans la barre.',
  });
  const room = roomOf(doc, it.item);
  const held = insideOf(doc).has(key);
  // Ce qui peut recevoir ce nom : une commande de texte de la face-avant ; une variable locale, une globale du projet qui
  // n'y sont pas, et y viendront en commande.
  const items = faceItems(doc).filter((x) => !x.decor);
  const words = { in: 'entrée', inout: 'entrée et sortie', local: 'locale', global: 'globale' };
  const fit = [
    ...items.filter((x) => x.control && saysArticle(x)).map((x) => ({ id: x.v.id, name: x.v.name, scope: x.v.scope, unseen: x.hidden })),
    ...doc.variables.filter((v) => v.scope === 'local' && !doc.panelItem('v:' + v.id) && typeOf(doc, v) === 'string'),
    ...faceGlobals(doc).filter((g) => !g.const && saysArticle(g)).map((g) => ({ id: g.id, name: g.name, scope: 'global' })),
  ];
  const said = typeof it.item.menuVar === 'string' ? it.item.menuVar : '';
  const here = items.find((x) => x.v.id === said) || null;   // sur la face-avant, montrée ou non
  const bound = articleTeller(it, items) ? fit.find((v) => v.id === said) : null;
  const away = here ? null : fit.find((v) => v.id === said) || null;   // une variable qui conviendrait, et n'y est pas
  const choices = [['', '(aucune)'], ...fit.filter((v) => v !== away).map((v) => [v.id, `${v.name} — ${typeLabel('string')}, ${words[v.scope]}`])];
  const saidName = here?.v.name || away?.name || said;
  if (said && !bound) choices.push([said, `« ${saidName} » (${!here ? 'absente de cette face-avant' : saysArticle(here) ? 'un indicateur' : 'pas un texte'})`]);
  const read = 'Le diagramme y lit ce nom, puis la vide pour attendre le choix suivant ; ou une structure d\'événements reçoit chaque choix.';
  const told = !bound
    ? `Une variable de texte du VI, ou une variable globale du projet : elle reçoit le nom de l'article qu'on choisit. Il la faut en commande ; celle qui n'est pas sur la face-avant y vient sans se montrer. ${read}`
    : `Elle reçoit le nom de l'article qu'on choisit${clicked ? ` : « ${clicked} » pour celui-ci` : ''}. ${read}${bound.unseen ? ' La feuille ne la montre pas : un clic droit sur le fond l\'y met (« Remettre »).' : ''}`;
  return [
    ...fields,
    ...dockFields(host, key, it.item, !room
      ? 'Le sens où la barre se couche — en haut ou en bas — ou se dresse — sur un côté —, et où ses menus se déroulent.'
      : `Le bord ${held ? 'de l\'intérieur de son conteneur' : 'de la fenêtre du programme'} où la barre se colle. Couchée en haut ou en bas, debout sur un côté ; ses menus se déroulent vers l'intérieur. `
        + 'Collée, elle suit la taille de ce qui la tient. Plusieurs barres collées se partagent les bords dans l\'ordre où elles sont arrivées : la première prend tout son bord, les suivantes ce qui reste.'),
    room ? null : remark('fa-free', 'Posée librement',
      'Cette face-avant n\'est pas l\'IHM du programme : la barre reste où vous la posez. Elle se colle à son bord dans un panneau, dans des onglets, et dans la fenêtre du programme.'),
    field('Variable', select('fa-menu-var', bound ? bound.id : said, choices, (v) => bindMenu(doc, key, v)), told),
    !said || bound ? null : remark('fa-menu-idle', `« ${saidName} » ${!here ? 'n\'est pas ici' : saysArticle(here) ? 'est un indicateur' : 'n\'est pas un texte'}`,
      `La barre ne la règle pas : ${!here ? 'cette face-avant ne l\'a pas' : 'il lui faut une commande de texte'}.`, { warn: true }),
    bound ? null : h('div', { class: 'insp-actions' },
      away ? h('button', {
        type: 'button', 'data-key': 'fa-menu-place', onclick: () => bindMenu(doc, key, said),
        title: 'La mettre sur cette face-avant, en commande, sans la montrer : la barre la règle alors',
      }, `Reprendre « ${saidName} »`) : null,
      h('button', {
        type: 'button', 'data-key': 'fa-menu-new', onclick: () => newTeller(doc, key),
        title: 'Créer une variable locale de texte pour cette barre ; sa lecture est posée sur le diagramme, sous le reste',
      }, 'Créer sa variable')),
  ];
}

// La place et la taille d'un élément. Les écrire fixe la place de ceux que la feuille rangeait d'office (arrange) : aucun ne
// bouge. L'élément y revient d'un bouton. D'une fenêtre, sa taille est celle de ce qu'elle montre ; la place où elle s'ouvre est
// avec ce qu'elle a de propre, et celle qu'elle a sur la feuille ne se règle qu'en la tirant.
function whereFields(doc, it, set) {
  if (isPopup(it.decor)) return placeFields(it.item, popupFrame(it.item), { set, prefix: 'fa', again: () => emit('selection'), low: [80, 40], what: 'Taille du contenu' });
  const el = els.get(it.key);
  if (!el) return [];
  const holder = insideOf(doc).get(it.key);
  return [
    placeFields(it.item, rectOf(el.box), {
      set: (patch) => arrange(doc, [[it.key, patch]], (p) => p), prefix: 'fa', again: () => emit('selection'), tall: takesHeight(el), fixed: it.decor ? decorSize(it).fixed : '', turns: canTurn(it),
      where: holder ? 'du bord de l\'intérieur de son conteneur' : 'du bord de la feuille',
    }),
    !it.decor && Number.isFinite(it.item?.x) ? h('div', { class: 'insp-actions' }, h('button', { type: 'button', 'data-key': 'fa-office', onclick: () => set(OFFICE) }, 'Remettre à sa place')) : null,
  ];
}

// Une horloge, un cadre web qui ne sont à aucune variable (FREE, sheet.js) : leur libellé, et ce que règle leur forme
// (elementfields.js). Ce que la fiche en dit : sous son titre ; une remarque, et son « ? » ; ce que vaut un libellé vide ; ce qui
// reste sans lui.
const FREE_SAYS = {
  clock: ['l\'heure du PC', 'Montre l\'heure du PC',
    'Pour montrer l\'instant que dit le diagramme, donnez la forme « Horloge » à une variable numérique : elle en lit les secondes, ce que rend le bloc « Horodatage ».',
    'Le nom montré au-dessus d\'elle ; vide : « Horloge ».', 'Sans son libellé, elle ne montre que l\'heure.'],
  web: ['une page', 'Montre la page de sa fiche',
    'Le diagramme la change par la propriété « Page » (nœud « Propriétés »). Ou donnez la forme « Cadre web » à une variable de texte que le diagramme écrit : elle dit alors l\'adresse, le '
    + 'chemin ou le HTML à montrer.',
    'Le nom montré au-dessus de lui ; vide : « Page web ».', 'Sans son libellé, il ne montre que la page.'],
};
const freeFields = (it, { set, prefix, again, text, page }) => {
  const [, said, why, name, bare] = FREE_SAYS[it.decor];
  return [
    remark(`${prefix}-alone`, said, why),
    text('label', 'Libellé', name),
    field('Libellé montré', select(`${prefix}-hideLabel`, it.props.hideLabel ? '1' : '', [['', 'Oui'], ['1', 'Non']], (v) => set({ hideLabel: v === '1' ? true : null })), bare),
    extraFields({ style: it.decor, props: it.props, control: false, type: FREE[it.decor].type, key: it.key, loose: true }, { set, prefix, again, page }),
  ];
};

// Combien d'éléments un panneau contient, et comment ils y entrent.
function panelRemark(doc, key) {
  const n = withHeld(faceHolders(faceItems(doc).filter((x) => !x.hidden)), [key]).size - 1;
  return remark('fa-held', n ? `Contient ${n} élément${n > 1 ? 's' : ''}` : 'Vide',
    'Un élément y entre quand on le lâche dedans, et en sort quand on le lâche sur la feuille. Le panneau se déplace par son bord ou sa barre.');
}

// Une fenêtre, dans sa fiche : ce qu'elle contient, ce qui l'ouvre, et comment elle s'ouvre (popupedit.js).
function windowFields(doc, it, set, again) {
  const n = withHeld(faceHolders(faceItems(doc).filter((x) => !x.hidden)), [it.key]).size - 1;
  return [
    remark('fa-held', n ? `Contient ${n} élément${n > 1 ? 's' : ''}` : 'Vide',
      'Un élément y entre quand on le lâche dedans, et en sort quand on le lâche dehors. Sur la feuille, elle se déplace par son titre ou son bord ; dans son intérieur, on trace un cadre de sélection.'),
    remark('fa-openers', 'S\'ouvre par le diagramme',
      'Le nœud « Méthode » a pour elle « Ouvrir la fenêtre », « Fermer la fenêtre » et « Mettre au premier plan » ; sa propriété « Ouverte » se lit et s\'écrit (nœud « Propriétés »). '
      + 'Pour l\'ouvrir d\'un bouton de la face-avant : dans une structure d\'événements, le cadre de ce bouton.', { topic: 'fenetres' }),
    field('Titre', textInput('fa-text', it.props.text ?? '', (v) => set({ text: v.trim() })), 'Écrit dans sa barre de titre ; vide : son ID.'),
    popupFields(it.item, {
      items: doc.panel, set, prefix: 'fa', again, opens: 'le diagramme',
      room: (id) => (id === POPUP_MAIN ? frameOf(doc) : innerRoom(popupOf(doc, id))),
    }),
  ];
}

function elementSheet(rootEl, doc, it, titleLine) {
  const key = it.key;
  const set = (patch) => changeFace(doc, () => doc.setPanelItem(key, withZones(it.props, patch)));
  const again = () => emit('selection');
  // Son état et son apparence : grisé, invisible ; ses lettres, son fond, sa bordure (elementfields.js). skip : ce que la
  // fiche montre déjà plus haut.
  const how = { write: (patches) => patchItems(doc, patches), prefix: 'fa', again };
  const look = (skip = []) => lookFields([it], { ...how, skip });
  // Ceux de ses réglages qui suivent une valeur (ruleedit.js). Pour s'écarter de sa place, il lui en faut une : les éléments que la
  // feuille range d'office prennent alors celle où on les voit.
  const shifts = (patch) => els.get(key)?.box.classList.contains('auto') && rulesOf(patch).some((rule) => rule.key === 'x' || rule.key === 'y');
  const rules = () => ruleFields(it.item, {
    kind: it.decor === 'text' ? 'label' : it.decor || it.style, prefix: 'fa', again, own: it.v?.id,
    set: (patch) => (shifts(patch) ? arrange(doc, [[key, patch]], (x) => x) : set(patch)),
    now: (k) => (['x', 'y', 'w', 'h'].includes(k) && els.has(key) ? rectOf(els.get(key).box)[k] : it.props[k]),
    vars: [...doc.variables.map((v) => ({ id: v.id, name: v.name, type: typeOf(doc, v), role: v.scope === 'in' ? 'control' : '' })), ...doc.globals().filter((g) => !doc.variable(g.id)).map((g) => ({ id: g.id, name: g.name, type: g.type, said: `${g.name} (globale)` }))],
    create: { label: 'Nouvelle variable…', ask: (read, write) => followNew(doc, key, read, write) },
  });
  const text = (k, label, hint, multi = false) => field(label, textInput('fa-' + k, it.props[k] ?? '', (v) => set({ [k]: v.trim() }), multi), hint);
  const number = (k, label, hint) => field(label, textInput('fa-' + k, it.props[k] ?? '', (v) => {
    const n = Number(String(v).replace(',', '.'));
    set({ [k]: v.trim() === '' || !Number.isFinite(n) ? null : n });
  }), hint);
  // Les VI que l'IHM appelle quand l'utilisateur règle cet élément, clique dessus, y frappe une touche… (callbacks.js) : les
  // écrire, ou les retirer. v : la variable qu'il montre, ou qu'il règle. Le diagramme ne s'en servait pas : son VI de rappel
  // retiré, elle ne sert plus à rien (doc.js, usesOf).
  const callbacks = (v, more) => callbackFields({
    project: doc.project, root: doc.name, item: it.props, prefix: 'fa', again,
    set: (event, vi) => {
      set({ [event]: vi });
      if (!vi && v && v.scope !== 'global' && !doc.variable(v.id)) {
        toast(`« ${v.name} » n'est ni lue par le diagramme, ni reliée à un VI de rappel : elle a quitté le VI (Ctrl+Z pour la reprendre).`, 'info', 6000);
      }
    },
    ...more,
  });
  if (it.decor) {
    // Ce que des onglets, une barre de menus règlent : la variable qui dit l'onglet montré, qui reçoit l'article choisi.
    const chooses = it.decor === 'tabs' || it.decor === 'menu';
    const items = chooses ? faceItems(doc) : [];
    const told = it.decor === 'tabs' ? pageTeller(it, items) : items.find((x) => !x.decor && x.v.id === it.item.menuVar && saysArticle(x));
    const rename = (v) => {
      const problem = doc.renameDecor(key, v.trim());
      if (problem) toast(problem, 'error');
      emit('selection');   // refusé, ou entouré d'espaces : le champ reprend son ID
    };
    put(rootEl,
      titleLine(DECOR_NAMES[it.decor] || 'Décor', 'faceavant', 'la face-avant'),
      h('p', { class: 'insp-kind' }, FREE[it.decor] ? `Indicateur — ${FREE_SAYS[it.decor][0]}` : isPopup(it.decor) ? 'S\'ouvre et se ferme en marche' : 'Décor de la face-avant'),
      field('ID', textInput('fa-id', it.props.name ?? '', rename), 'Ce qui le désigne sur le diagramme : un nœud « Propriétés » le vise par son ID. Il ne se voit pas dans la fenêtre.'),
      holderFields(doc, it),
      isPopup(it.decor) ? windowFields(doc, it, set, again) : null,
      ['text', 'frame', 'panel'].includes(it.decor) ? text('text', it.decor === 'text' ? 'Texte' : 'Titre',
        it.decor === 'panel' ? 'Écrit dans sa barre, en haut ; vide : le panneau n\'a pas de barre.' : 'Ce qui est écrit sur la face-avant.', it.decor === 'text') : null,
      it.decor === 'text' ? labelFields(it.props, { set, prefix: 'fa', again }) : null,
      drawnFields([it], how),
      FREE[it.decor] ? freeFields(it, { set, prefix: 'fa', again, text, page: (value) => pickPage(doc.project, value) }) : null,
      it.decor === 'tabs' ? tabsFields(doc, it, set) : null,
      it.decor === 'menu' ? menuFields(doc, it) : null,
      it.decor === 'panel' ? panelRemark(doc, key) : null,
      callbacks(told?.v, {
        kind: it.decor === 'text' ? 'label' : it.decor, name: it.props.name, id: it.props.name,
        ...(chooses ? choiceBound(it.decor, told && { name: told.v.name, type: told.type, base: told.v.base, control: told.control })
          : { why: 'Un décor ne se règle pas : son VI n\'est pas appelé.' }),
      }),
      look(it.decor === 'text' ? ['size', 'bold'] : []),
      isPopup(it.decor) ? null : rules(),
      whereFields(doc, it, set),
      h('div', { class: 'insp-actions insp-end' },
        isPopup(it.decor) ? null : barButton('fa-front', 'Devant', { icon: 'front', title: 'le mettre devant les autres décors', onclick: () => reorder(doc, [key], true) }),
        isPopup(it.decor) ? null : barButton('fa-back', 'Derrière', { icon: 'back', title: 'le mettre derrière les autres décors', onclick: () => reorder(doc, [key], false) }),
        h('button', { type: 'button', class: 'danger', 'data-key': 'fa-del', onclick: () => removeItems(doc, [key]) }, 'Supprimer')));
    return;
  }
  const { base, rank } = splitType(it.type);
  const plot = isPlot(it.style);
  const number0 = rank === 0 && (isIntBase(base) || isFloatBase(base)) && !plot;
  const styles = stylesFor(it.type, it.control, fieldsOf(doc));
  const global = it.v.scope === 'global';
  // L'ID d'un élément lié à une variable est le nom de celle-ci : le changer la renomme. Une globale se nomme sur sa page.
  const id = textInput('fa-id', it.v.name, (v) => {
    const name = v.trim();
    const problem = !name ? 'Un élément a toujours un ID.' : name !== it.v.name && doc.findVariable(name)
      ? `Une autre variable s'appelle « ${name} ». Pour n'en faire qu'une, renommez celle-ci sur le diagramme.` : '';
    if (problem) toast(problem, 'error');
    if (problem || name === it.v.name) emit('selection');   // le champ reprend le nom de la variable
    else doc.renameVariable(it.v.id, name);
  });
  id.disabled = global;
  put(rootEl,
    titleLine(it.v.name, 'faceavant', 'la face-avant'),
    h('p', { class: 'insp-kind' }, `${it.control ? 'Commande' : 'Indicateur'} — ${typeLabel(it.type)}`),
    global ? globalRemark('fa-global', it.v, it.control) : null,
    field('ID', id, global ? 'Le nom de sa variable globale ; il se change dans « Variables globales ».' : 'Le nom de sa variable : le changer ici la renomme, partout dans ce VI.'),
    holderFields(doc, it),
    styles.length > 1 ? field('Forme', select('fa-style', it.style, styles, (v) => set({ style: v, w: null, h: null, ...formStart(v, it.props) })), 'Ce que l\'élément est sur la face-avant.') : null,
    // Le rôle se choisit pour une variable locale et pour une globale ; une constante du projet n'est qu'un indicateur.
    it.v.scope === 'local' || (global && !it.v.const) ? field('Rôle', select('fa-role', it.control ? 'control' : 'indicator', [['indicator', 'Indicateur'], ['control', 'Commande']],
      (v) => set({ role: v === 'control' ? 'control' : null, style: null })),
    global ? 'Un indicateur montre ce que les VI du projet écrivent dans la globale ; une commande se règle dans la fenêtre, et les VI la lisent.'
      : 'Un indicateur montre ce que le diagramme y écrit ; une commande se règle, et le diagramme la lit.') : null,
    text('label', 'Libellé', 'Le nom montré sur la face-avant ; vide : celui de la variable.'));
  if (it.type === 'bool' && it.control) {
    const action = actionOf(it.props, it.style, global);
    put(rootEl,
      field('Action mécanique', select('fa-action', action, actionsFor(global).map(([id, name]) => [id, name]), (v) => set({ action: v })),
        actionHelp(action, { global, called: !!callbackOf(doc.project, it.props) })));
    if (isKey(it.style)) put(rootEl, text('text', 'Texte du bouton', 'Ce qui est écrit sur le bouton ; vide : le nom de la variable.'));
  }
  if (it.type === 'bool' && !isKey(it.style)) put(rootEl, stateFields(it, { set, prefix: 'fa', text }));
  if (number0) {
    // Les bornes d'une échelle (une barre, un cadran, un bouton rotatif…), ou celles de ce qu'un champ accepte.
    const scaled = hasScale(it.style) || it.style === 'slider';
    put(rootEl,
      formHas(it.style, 'min') ? number('min', 'Minimum', scaled ? 'Le bas de l\'échelle ; vide : 0.' : 'La plus petite valeur que la commande accepte ; vide : celle du type.') : null,
      formHas(it.style, 'max') ? number('max', 'Maximum', scaled ? 'Le haut de l\'échelle ; vide : 100.' : 'La plus grande valeur que la commande accepte ; vide : celle du type.') : null,
      it.control ? number('step', 'Pas', it.style === 'knob' ? 'Ce qu\'ajoute ou retire un cran ; vide : 1, ou le deux-centième de l\'échelle pour un flottant.' : 'Ce qu\'ajoute ou retire une flèche ; vide : 1.') : null,
      formHas(it.style, 'unit') ? text('unit', 'Unité', 'Écrite après la valeur : V, ms, °C.') : null,
      isFloatBase(base) && formHas(it.style, 'digits') ? number('digits', 'Décimales', 'Le nombre de chiffres après la virgule ; vide : autant qu\'il en faut.') : null);
  }
  // Ce que sa forme règle de plus : son sens, sa couleur, ses graduations, ses zones, son repère ; les colonnes d'un
  // tableur, les branches d'un arbre (elementfields.js).
  if (!plot) {
    const items = it.style === 'tree' ? faceItems(doc) : [];
    put(rootEl, extraFields(it, {
      set, prefix: 'fa', again: showChosen, fields: fieldsOf(doc), value: it.v.default, sheet: 'La feuille', path: pathOf(doc, it), folder: (value) => pickPath(doc.project, { kind: 'folder' }, value),
      page: (value) => pickPage(doc.project, value),
      lists: moreChoices(doc, it, items).map((o) => [o.v.id, o.props.label || o.v.name]), from: moreOf(doc, it, items)[0]?.v.id ?? '',
    }));
  }
  if (plot) graphSheet(rootEl, doc, it, { set, text, number });
  if (it.type === 'string' && formHas(it.style, 'lines')) put(rootEl, field('Lignes', select('fa-lines', it.props.lines > 1 ? '3' : '1', [['1', 'Une'], ['3', 'Plusieurs']],
    (v) => set({ lines: v === '3' ? 3 : null, h: null })), 'Un champ d\'une ligne, ou de plusieurs.'));
  if (it.control && formHas(it.style, 'when') && it.type !== 'bool' && !(isEnum(it.type) && rank === 0) && !isScalarCluster(it.type)) {
    put(rootEl, field('Prise en compte', select('fa-when', it.props.when || (it.style === 'slider' || it.style === 'knob' ? 'input' : 'commit'), WHENS, (v) => set({ when: v })),
      'Quand le programme reçoit la valeur : à chaque frappe ou à chaque pas du glissement, ou à la validation (Entrée, le relâchement).'));
  }
  put(rootEl, callbacks(it.v, {
    kind: it.style, name: it.v.name, command: it.control, value: { type: it.type, base: it.v.base },
  }));
  put(rootEl, look(), rules());
  put(rootEl, whereFields(doc, it, set));
  put(rootEl, h('div', { class: 'insp-actions insp-end' },
    shownOnDiagram(doc, it) ? barButton('fa-show', 'Montrer sur le diagramme', { icon: 'diagram', onclick: () => showOnDiagram(doc, it.v.id) }) : null,
    global ? barButton('fa-globals', 'Variables globales', { icon: 'globals', title: 'ouvrir leur page', onclick: () => openGlobals(doc.project) }) : null,
    h('button', { type: 'button', class: 'danger', 'data-key': 'fa-del', title: 'Retirer de la face-avant', onclick: () => removeItems(doc, [key]) }, 'Retirer')));
}
