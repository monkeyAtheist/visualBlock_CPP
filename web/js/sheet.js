// La feuille d'une face-avant : ses éléments, leur place, leurs valeurs pendant que le programme tourne.
//
// Ce module est ce que l'éditeur (face.js) et la page d'un programme à IHM (ihm.js, 0.61) ont en commun : la même feuille,
// dessinée et tenue à jour par le même code. Il ne connaît ni l'éditeur ni le programme : ce qu'il lui faut du VI lui est
// donné (ses variables, ses éléments posés, les types du projet), et ce qui change d'une face-avant à l'autre aussi (où
// envoyer un réglage, quelle feuille est montrée).
//
// « live » : ce qu'une face-avant retient pendant qu'elle vit — dans l'éditeur, le document du VI lui-même ; dans la
// page d'un programme, un objet fait par newLive(). Ses champs : faceNow (commande -> valeur réglée), faceSeen
// (indicateur -> valeur lue), faceFresh (indicateurs écrits par cette exécution), faceLatched (boutons armés), faceMine
// (commande réglée -> version de l'état du programme qui la connaît ; Infinity : pas encore), faceSeq (commande -> rang de
// son dernier réglage envoyé), faceLate (commande -> dernier état écarté en attendant la réponse à son réglage),
// faceTrails (indicateur -> sa trace), faceTraced (indicateur -> longueur de sa trace), faceViews (élément -> ce que son
// graphe garde d'un dessin au suivant), facePages (des onglets -> l'onglet qu'ils montrent), faceProps (élément -> les
// réglages que le diagramme lui a écrits, format 47).

import { h, snap } from './util.js';
import { createElement, onPanel, styleOf, defaultSize, takesHeight, clusterDefault, applyLook, styleLabel } from './elements.js';
import { plotStyles, newTrail, feedTrail, wipeTrail, trailSeries } from './plot.js';
import { splitType, isEnum, enumValues, isCluster, isDict, isFloatBase, defaultValue, isImage, isSound, isIntBase, makeType } from './types.js';
import { lookOf } from './scale.js';
import { isDrawn, drawnSize, decorBody, canTurn, angleOf, boundsOf, turnBox } from './decor.js';
import { rulesOf, ruledProps } from './rules.js';

export const GRID = 10;
export const LEFT = 40;       // la colonne des commandes
export const RIGHT = 340;     // celle des indicateurs
export const TOP = 30;
export const GAP = 18;

export function newLive() {
  return {
    faceNow: new Map(), faceSeen: new Map(), faceFresh: new Set(), faceLatched: new Set(), faceMine: new Map(), faceSeq: new Map(), faceLate: new Map(),
    faceTrails: new Map(), faceTraced: {}, faceViews: new Map(), facePages: new Map(), faceProps: new Map(),
  };
}

// ------------------------------------------------------------------------------------------------------------------
// Types et valeurs
// ------------------------------------------------------------------------------------------------------------------

export const isScalarCluster = (type) => isCluster(type) && splitType(type).rank === 0 && !isDict(type);

// Une valeur de la feuille telle que le programme l'attend.
export function toWire(type, value, fields) {
  const { base, rank, item } = splitType(type);
  if (isDict(type)) {
    const out = {};
    for (const [k, v] of Object.entries(value && typeof value === 'object' ? value : {})) out[k] = toWire(item, v, fields);
    return out;
  }
  if (rank > 0) return (Array.isArray(value) ? value : []).map((x) => toWire(makeType(base, rank - 1), x, fields));
  if (base === 'mat') return (Array.isArray(value) ? value : []).map((row) => (Array.isArray(row) ? row : []).map((x) => toWire('f64', x)));
  if (isEnum(type)) {
    const values = enumValues(type) || [];
    return (values.find((x) => x.id === value) || values[0])?.value ?? 0;
  }
  if (isCluster(type)) {
    const out = {};
    const now = value && typeof value === 'object' ? value : {};
    for (const f of fields(base)) {
      if (!onPanel(f.type) || isImage(f.type) || isSound(f.type)) continue;
      out[f.id] = toWire(f.type, f.id in now ? now[f.id] : (isScalarCluster(f.type) ? clusterDefault(f.type, fields) : f.default ?? defaultValue(f.type)), fields);
    }
    return out;
  }
  if (isFloatBase(base)) {
    const n = Number(value);
    return Number.isNaN(n) ? 'NaN' : n === Infinity ? 'Infinity' : n === -Infinity ? '-Infinity' : n;
  }
  if (base === 'c64') return (Array.isArray(value) ? value : [value, 0]).slice(0, 2).map((x) => toWire('f64', x));
  if (base === 'bool') return !!value;
  if (base === 'string') return value && typeof value === 'object' ? value : String(value ?? '');
  if (isIntBase(base)) return typeof value === 'string' && /^-?\d+$/.test(value) ? value : Math.round(Number(value) || 0);
  return value ?? null;
}

// Une valeur lue du programme telle que la feuille la garde.
export function fromWire(type, wire, fields) {
  const { base, rank, item } = splitType(type);
  if (isDict(type)) {
    const out = {};
    for (const [k, v] of Object.entries(wire && typeof wire === 'object' ? wire : {})) out[k] = fromWire(item, v, fields);
    return out;
  }
  if (rank > 0) return (Array.isArray(wire) ? wire : []).map((x) => fromWire(makeType(base, rank - 1), x, fields));
  if (base === 'mat') return (Array.isArray(wire) ? wire : []).map((row) => (Array.isArray(row) ? row : []).map((x) => fromWire('f64', x)));
  if (isEnum(type)) return (enumValues(type) || []).find((x) => x.value === wire)?.id ?? null;
  if (isCluster(type)) {
    const out = {};
    for (const f of fields(base)) {
      if (wire && typeof wire === 'object' && f.id in wire) out[f.id] = fromWire(f.type, wire[f.id], fields);
    }
    return out;
  }
  if (isFloatBase(base)) return wire === 'NaN' ? NaN : wire === 'Infinity' ? Infinity : wire === '-Infinity' ? -Infinity : Number(wire);
  if (base === 'c64') return (Array.isArray(wire) ? wire : [wire, 0]).map((x) => fromWire('f64', x));
  return wire;
}

// La valeur de départ d'une variable sur la face-avant : sa valeur initiale.
export function initialOf(v, type, fields) {
  if (isScalarCluster(type)) return clusterDefault(type, fields);
  return v.default ?? defaultValue(type);
}

// La valeur du moment d'un élément : celle qu'on a réglée ou lue, sinon sa valeur initiale.
export function currentOf(live, it, fields) {
  const store = it.control ? live.faceNow : live.faceSeen;
  return store.has(it.v.id) ? store.get(it.v.id) : initialOf(it.v, it.type, fields);
}

// ------------------------------------------------------------------------------------------------------------------
// Un panneau, des onglets, une fenêtre : les décors qui contiennent d'autres éléments
// ------------------------------------------------------------------------------------------------------------------
//
// Ce qu'une face-avant et une vue web dessinée en ont en commun (viewsheet.js le reprend d'ici). Le panneau (« panel »)
// est un rectangle avec son titre ; les onglets (« tabs », « pages » : [{ id, title }]) montrent un de leurs contenus à
// la fois. Un élément dit ce qui le contient (« in ») et, dans des onglets, l'onglet où il est (« page » ; sans rien
// dire, le premier). Sa place (« x », « y ») se compte alors du coin de l'intérieur de ce qui le contient ; sa boîte est
// dans celle de son conteneur, qui la coupe à son bord, et il se grise et se cache avec lui. Une fenêtre de plus (« popup »)
// contient de même ce qu'on y pose ; elle, n'est dans aucun élément (« Les fenêtres », plus bas).

export const isPopup = (kind) => kind === 'popup';
export const holds = (kind) => kind === 'panel' || kind === 'tabs' || isPopup(kind);

// Les onglets d'un élément « tabs » : ceux qui ont un nom, une fois chacun, dans l'ordre — le premier est celui qu'on
// voit au départ.
export function pagesOf(item) {
  const seen = new Set();
  return (Array.isArray(item?.pages) ? item.pages : []).filter((p) => {
    if (!p || typeof p.id !== 'string' || !p.id || seen.has(p.id)) return false;
    seen.add(p.id);
    return true;
  });
}
// L'onglet où est un élément posé dans des onglets : celui qu'il dit, s'ils l'ont ; sinon le premier. '' : ils n'en ont
// aucun, et tout ce qu'ils contiennent est sur leur seul contenu.
export function pageIn(item, holder) {
  const pages = pagesOf(holder);
  return (pages.find((p) => p.id === item?.page) || pages[0])?.id || '';
}
// Où est la barre d'onglets : en haut (d'office), en bas, à gauche, à droite, ou cachée (« none »).
export const SIDES = ['top', 'bottom', 'left', 'right', 'none'];
export const sideOf = (item) => (SIDES.includes(item?.side) ? item.side : 'top');

// Un conteneur peut en contenir un autre, jusqu'à cette profondeur : un élément a huit conteneurs au plus autour de lui.
export const HOLD_DEPTH = 8;

// Ce qui contient chaque élément : nom de l'élément -> nom de son conteneur. Un élément qui ne dit rien (« in »), qui
// nomme un élément qu'on n'a pas, ou qui n'en contient pas d'autres, est dans la fenêtre principale. Deux règles gardent
// un arbre, quoi que dise le modèle, et le cœur a les mêmes (src/view.cpp) : dans l'ordre de la liste, l'élément qui
// fermerait une boucle (a dans b, b dans a) reste dans la fenêtre ; puis, de la fenêtre vers le fond, celui qui aurait
// plus de huit conteneurs autour de lui y revient, avec ce qu'il contient.
export function holdersOf(items) {
  const byId = new Map();
  for (const item of Array.isArray(items) ? items : []) {
    if (item && typeof item === 'object' && typeof item.id === 'string' && item.id && !byId.has(item.id)) byId.set(item.id, item);
  }
  const inside = new Map();
  for (const [id, item] of byId) {
    const to = item.in;
    if (typeof to !== 'string' || isPopup(item.kind) || !holds(byId.get(to)?.kind)) continue;
    let k = to;
    while (k !== undefined && k !== id) k = inside.get(k);
    if (k === undefined) inside.set(id, to);
  }
  const depth = new Map();
  for (const start of [...inside.keys()]) {
    const chain = [];
    let k = start;
    while (inside.has(k) && !depth.has(k)) {
      chain.push(k);
      k = inside.get(k);
    }
    let d = depth.get(k) || 0;
    for (const id of chain.reverse()) {
      d += 1;
      if (d > HOLD_DEPTH) {
        inside.delete(id);
        d = 0;
      }
      depth.set(id, d);
    }
  }
  return inside;
}
// Les conteneurs d'un élément, du plus proche au plus lointain (inside : ce que rend holdersOf).
export function holdChain(inside, id) {
  const chain = [];
  for (let k = inside.get(id); k !== undefined; k = inside.get(k)) chain.push(k);
  return chain;
}
// Ces éléments, et tout ce qu'ils contiennent, à toute profondeur.
export function withHeld(inside, keys) {
  const top = new Set(keys);
  const all = new Set(keys);
  for (const id of inside.keys()) {
    if (holdChain(inside, id).some((k) => top.has(k))) all.add(id);
  }
  return all;
}
// Parmi ces éléments, ceux qu'aucun autre de la liste ne contient : ce qui est posé dans un conteneur choisi le suit.
export function outermostOf(inside, keys) {
  const all = new Set(keys);
  return [...all].filter((id) => !holdChain(inside, id).some((k) => all.has(k)));
}

// --- Les fenêtres : celles d'une IHM en plus de la sienne (format 56 des VI, format 12 des vues) ---
//
// Comme un panel de LabWindows/CVI, une fenêtre (« popup ») s'ouvre et se ferme pendant que le programme tourne. Elle dit
// celle dont elle dépend (« parent ») : la fenêtre principale (POPUP_MAIN), ou une autre, par son nom. Elle s'affiche alors
// dans elle, et se ferme avec elle ; sans parent, c'est une vraie fenêtre, à part. « w » et « h » sont la taille de son
// contenu ; son bord et sa barre de titre s'y ajoutent. « x » et « y » sont sa place sur la planche de l'éditeur ; dans le
// programme, celle où elle s'ouvre — au centre, si elles n'y sont pas. Qui l'ouvre et la ferme : windows.js.

export const POPUP_MAIN = '!main';
// Ce que fait un bouton, un article de menu (« to ») : « # » et le nom d'une fenêtre l'ouvre ; ceci ferme celle où il est.
export const POPUP_CLOSE = '!close';
export const opensPopup = (to) => typeof to === 'string' && to.length > 1 && to[0] === '#';
export const movesPopup = (to) => to === POPUP_CLOSE || opensPopup(to);
// Une fenêtre dépend de huit autres au plus, l'une de l'autre.
const POPUP_DEPTH = 8;

// Celle dont chaque fenêtre dépend : son nom -> celui d'une autre, POPUP_MAIN, ou '' (aucune). Un parent qu'on n'a pas, qui
// fermerait une boucle, ou au bout d'une chaîne trop longue ne compte pas : les règles du cœur (settlePopups, src/model.cpp).
export function parentsOf(items) {
  const up = new Map();
  const popups = (Array.isArray(items) ? items : []).filter((item) => {
    if (!isPopup(item?.kind) || typeof item.id !== 'string' || !item.id || up.has(item.id)) return false;
    up.set(item.id, '');
    return true;
  });
  const another = (id) => (up.get(id) && up.get(id) !== POPUP_MAIN ? up.get(id) : '');
  for (const { id, parent } of popups) {
    if (parent === POPUP_MAIN) up.set(id, parent);
    if (typeof parent !== 'string' || !up.has(parent)) continue;
    let k = parent;
    while (k && k !== id) k = another(k);
    if (!k) up.set(id, parent);
  }
  for (const { id } of popups) {
    let depth = 0;
    for (let k = another(id); k; k = another(k)) depth++;
    if (depth >= POPUP_DEPTH) up.set(id, '');
  }
  return up;
}
// La vraie fenêtre où celle-ci s'affiche : le nom de celle qui ne dépend d'aucune, elle-même peut-être ; '' : la principale.
// parents : ce que rend parentsOf.
export function rootOf(parents, id) {
  let k = id;
  while (parents.get(k) && parents.get(k) !== POPUP_MAIN) k = parents.get(k);
  return parents.get(k) === POPUP_MAIN ? '' : k;
}
// La fenêtre où est chaque élément : son nom -> celui d'une fenêtre de plus. Celui de la fenêtre principale n'y est pas.
// inside : ce que rend holdersOf.
export function windowsOf(items, inside) {
  const popups = new Set((Array.isArray(items) ? items : []).filter((item) => isPopup(item?.kind)).map((item) => item.id));
  const at = new Map();
  for (const id of inside.keys()) {
    const popup = holdChain(inside, id).find((k) => popups.has(k));
    if (popup) at.set(id, popup);
  }
  return at;
}

// Ce qu'on lit sur la barre d'une fenêtre : son titre, à défaut son nom.
export const popupTitle = (item) => String(item?.text || item?.name || item?.id || 'Fenêtre');
// Ses mesures : son bord ; sa barre de titre ; son contenu, { w, h } ; sa boîte, bord et barre compris, { wide, tall }.
// Celles de la feuille de style (« Une fenêtre », style.css), que la fenêtre de bureau suit aussi : un bord de 1 px, ou celui
// qu'on règle ; la barre, 28 px, ou la taille de ses lettres plus 14.
export function popupFrame(item) {
  const look = lookOf(item).vars;
  const edge = '--fl-edge-w' in look ? parseInt(look['--fl-edge-w'], 10) : 1;
  const letters = '--fl-size' in look ? parseInt(look['--fl-size'], 10) : 0;
  const title = Math.max(28, letters ? letters + 14 : 0);
  const w = item?.w > 0 ? item.w : 320;
  const tall = item?.h > 0 ? item.h : 240;
  return { edge, title, w, h: tall, wide: w + 2 * edge, tall: tall + title + 2 * edge };
}
// Sa barre : son titre, et la croix qui la ferme, si l'utilisateur le peut.
const popupBar = (item) => h('div', { class: 'fd-panel-title fd-popup-bar' }, h('span', { class: 'fd-popup-text' }, popupTitle(item)),
  item.closable === false ? null : h('button', { type: 'button', class: 'fd-popup-close', tabindex: '-1', 'aria-label': 'Fermer' }, '×'));

// Le titre d'un panneau, quand il en a un : une barre, en haut.
const panelTitle = (item) => (item.text ? h('div', { class: 'fd-panel-title' }, String(item.text)) : null);
// Ce que porte le bouton d'un onglet : son titre, à défaut son nom.
const pageTitle = (p) => (typeof p.title === 'string' && p.title ? p.title : p.id);

// Le corps d'un panneau, d'onglets ou d'une fenêtre (kind), d'après leur élément du modèle. Un panneau : son titre, puis ce
// qu'il contient (« fd-hold » : c'est là que se posent les boîtes de ses éléments) ; une fenêtre, de même, sous sa barre. Des
// onglets : la barre, un bouton par onglet (data-onglet), et un contenu par onglet (data-page), dont un seul se voit — wanted,
// s'ils l'ont ; sinon le premier.
export function holderNode(kind, item, wanted = '') {
  if (isPopup(kind)) return h('div', { class: 'fd fd-panel fd-popup' }, popupBar(item), h('div', { class: 'fd-hold' }));
  if (kind === 'panel') return h('div', { class: 'fd fd-panel' }, panelTitle(item), h('div', { class: 'fd-hold' }));
  const pages = pagesOf(item);
  const shown = (pages.find((p) => p.id === wanted) || pages[0])?.id || '';
  return h('div', { class: 'fd fd-tabs at-' + sideOf(item) },
    h('div', { class: 'fd-tabs-strip', role: 'tablist' }, pages.length ? pages.map((p) => h('button', {
      type: 'button', class: 'fd-tab' + (p.id === shown ? ' on' : ''), role: 'tab', 'aria-selected': p.id === shown ? 'true' : 'false', dataset: { onglet: p.id },
    }, pageTitle(p))) : h('span', { class: 'fd-tabs-none' }, 'Onglets')),
    h('div', { class: 'fd-tabs-body' }, (pages.length ? pages : [{ id: '' }]).map((p) => h('div', {
      class: 'fd-hold', role: pages.length ? 'tabpanel' : null, hidden: p.id !== shown, dataset: { page: p.id },
    }))));
}

// Où se posent, dans la boîte d'un conteneur, les boîtes de ce qu'il contient : le contenu d'un panneau ; ceux d'onglets,
// un par onglet (data-page), dans l'ordre.
const holdNodes = (box) => [...box.querySelectorAll(':scope > .fd-panel > .fd-hold, :scope > .fd-tabs > .fd-tabs-body > .fd-hold')];
// Celui où va cet élément (member), d'après ce que dit son conteneur (holder, un élément du modèle).
export function holdFor(box, holder, member) {
  const nodes = holdNodes(box);
  return (holder.kind === 'tabs' ? nodes.find((n) => n.dataset.page === pageIn(member, holder)) : nodes[0]) || null;
}

// Les boutons de la barre d'onglets d'une boîte, et ses contenus : { tabs, holds }, dans l'ordre des onglets.
export const pageNodes = (box) => ({ tabs: [...box.querySelectorAll(':scope > .fd-tabs > .fd-tabs-strip > .fd-tab')], holds: holdNodes(box) });
// L'onglet que montre la boîte d'onglets ('' : elle n'en a pas).
export const shownPage = (box) => holdNodes(box).find((n) => !n.hidden)?.dataset.page || '';
// Montre un onglet : son contenu se voit, les autres sont cachés, et son bouton est marqué. Rend le contenu qui vient
// d'être caché et celui qui vient d'être montré ({ left, came } ; rien si la boîte n'a pas cet onglet, ou le montre déjà).
export function showPage(box, id) {
  const { tabs, holds: nodes } = pageNodes(box);
  const came = nodes.find((n) => n.dataset.page === id);
  if (!came || !came.hidden) return null;
  const left = nodes.find((n) => !n.hidden) || null;
  for (const n of nodes) n.hidden = n !== came;
  for (const tab of tabs) {
    const here = tab.dataset.onglet === id;
    tab.classList.toggle('on', here);
    tab.setAttribute('aria-selected', here ? 'true' : 'false');
  }
  return { left, came };
}

// Refait ce qu'un conteneur dessine de lui-même — le titre d'un panneau, d'une fenêtre, la barre d'onglets, son état et son
// apparence — sans toucher à ce qu'il contient. box : sa boîte ; item : l'élément du modèle, tel qu'il est à présent ; o :
// comme pour drawView (editing).
export function dressHolder(box, item, o = {}) {
  const body = box.querySelector(':scope > .fd-panel, :scope > .fd-tabs');
  if (body?.classList.contains('fd-popup')) {
    // La barre reste : on la tient peut-être, pour déplacer la fenêtre.
    body.querySelector(':scope > .fd-popup-bar > .fd-popup-text').textContent = popupTitle(item);
  } else if (body?.classList.contains('fd-panel')) {
    const had = body.querySelector(':scope > .fd-panel-title');
    const title = panelTitle(item);
    if (had && title) had.replaceWith(title);
    else if (title) body.prepend(title);
    else had?.remove();
  } else if (body) {
    for (const side of SIDES) body.classList.toggle('at-' + side, side === sideOf(item));
    const pages = pagesOf(item);
    for (const tab of pageNodes(box).tabs) {
      const p = pages.find((x) => x.id === tab.dataset.onglet);
      if (p) tab.textContent = pageTitle(p);
    }
  }
  applyLook(box, item, { editing: !!o.editing });
}

// L'intérieur d'un panneau, d'onglets, d'une fenêtre, d'après leur élément du modèle : { x, y, w, h } — son coin, compté du coin
// de leur boîte, et sa taille. Ce sont les mesures de la feuille de style (« Un panneau, des onglets », style.css), que le
// modèle fixe : une bordure de 1 px, ou celle qu'on règle ; la barre de titre d'un panneau, 28 px, ou la taille de ses
// lettres plus 14 ; la barre d'onglets, 30 px en haut ou en bas — ou la taille des lettres plus 16 —, 120 px sur un côté.
// Pour qui range sans attendre le dessin (une barre de menus collée à un bord : innerRoom).
export function innerBox(item) {
  if (isPopup(item?.kind)) {
    const frame = popupFrame(item);
    return { x: frame.edge, y: frame.edge + frame.title, w: frame.w, h: frame.h };
  }
  const tabs = item?.kind === 'tabs';
  const w = item?.w > 0 ? item.w : tabs ? 320 : 240;
  const tall = item?.h > 0 ? item.h : tabs ? 200 : 160;
  const look = lookOf(item).vars;
  const b = '--fl-edge-w' in look ? parseInt(look['--fl-edge-w'], 10) : 1;
  const letters = '--fl-size' in look ? parseInt(look['--fl-size'], 10) : 0;
  const box = (x, y, across, down) => ({ x, y, w: Math.max(0, across), h: Math.max(0, down) });
  if (!tabs) {
    const title = item?.text ? Math.max(28, letters ? letters + 14 : 0) : 0;
    return box(b, b + title, w - 2 * b, tall - 2 * b - title);
  }
  const side = sideOf(item);
  if (side === 'left' || side === 'right') return box(b + (side === 'left' ? 120 : 0), b, w - 120 - 2 * b, tall - 2 * b);
  const strip = side === 'none' ? 0 : Math.max(30, letters ? letters + 16 : 0);
  return box(b, b + (side === 'top' ? strip : 0), w - 2 * b, tall - strip - 2 * b);
}
// La pièce qu'il donne aux barres de menus qu'il tient (eachBarRoom) : cette taille, comptée de son propre coin, comme la
// place de tout ce qu'on y pose.
export const innerRoom = (item) => ({ ...innerBox(item), x: 0, y: 0 });

// ------------------------------------------------------------------------------------------------------------------
// Une barre de menus
// ------------------------------------------------------------------------------------------------------------------
//
// Ce qu'une face-avant et une vue web dessinée en ont en commun (viewsheet.js le reprend d'ici). La barre (« menu »)
// est un décor posé comme un autre, que l'éditeur colle à un bord (« dock » : en haut d'office, en bas, à gauche, à
// droite) : couchée en haut ou en bas, debout sur un côté, et ses menus se déroulent vers l'intérieur. Elle dit ses
// menus (« menus » : [{ id, title, dimmed, to, items }]) et chaque menu ses articles (« items » : [{ id, title, dimmed,
// to }], ou { sep: true }, un séparateur) ; un menu sans article en est un lui-même : on le clique. Chaque nom ne sert
// qu'une fois dans la barre. Choisir un article dit son nom : à la variable que la barre lie, une commande de texte
// (« var » dans une vue, « menuVar » sur une face-avant), et à la page d'une vue (l'événement « filaire-menu »).
// « to », dans une vue qui a des écrans, mène en plus à l'un d'eux.

export const DOCKS = ['top', 'bottom', 'left', 'right'];
export const dockOf = (item) => (DOCKS.includes(item?.dock) ? item.dock : 'top');
// Couchée (en haut, en bas), ou debout (sur un côté) ?
export const lyingDock = (dock) => dock === 'top' || dock === 'bottom';
// Au plus, comme le cœur (kMaxMenuLines, src/view.cpp) : les menus d'une barre, leurs articles et leurs séparateurs.
export const MENU_LINES = 200;
// La marge d'une liste déroulée, en haut et en bas (.fd-menu-list, web/style.css).
const MENU_PAD = 4;

// Les menus d'une barre : ceux qui ont un nom, et leurs articles — ceux qui ont un nom, et les séparateurs —, dans
// l'ordre. Un nom déjà pris dans la barre, par un menu ou par un article, écarte celui qui le reprend.
export function menusOf(item) {
  const seen = new Set();
  const named = (x) => {
    if (!x || typeof x !== 'object' || typeof x.id !== 'string' || !x.id || seen.has(x.id)) return false;
    seen.add(x.id);
    return true;
  };
  const out = [];
  for (const menu of Array.isArray(item?.menus) ? item.menus : []) {
    if (!named(menu)) continue;
    const items = [];
    for (const a of Array.isArray(menu.items) ? menu.items : []) {
      if (a && typeof a === 'object' && a.sep === true) items.push({ sep: true });
      else if (named(a)) items.push(a);
    }
    out.push({ ...menu, items });
  }
  return out;
}
// Un menu se déroule-t-il ? Il lui faut un article ; sinon c'en est un lui-même.
export const unfolds = (menu) => Array.isArray(menu?.items) && menu.items.some((a) => !a.sep);
// Ce qu'on lit sur un menu, sur un article : son titre, à défaut son nom.
export const menuTitle = (x) => (typeof x?.title === 'string' && x.title ? x.title : x?.id || '');

// L'épaisseur d'office d'une barre : sa hauteur quand elle est couchée — 30 px, ou la taille de ses lettres plus 16 —,
// sa largeur quand elle est debout.
export function menuThickness(item, dock = dockOf(item)) {
  if (!lyingDock(dock)) return 160;
  const look = lookOf(item).vars;
  return Math.max(30, '--fl-size' in look ? parseInt(look['--fl-size'], 10) + 16 : 0);
}
// La place d'une barre collée à son bord, dans sa pièce (room : { x, y, w, h } — la fenêtre, ou l'intérieur d'un
// conteneur, ou ce qu'il en reste : eachBarRoom ; x et y, comptés du coin de ce qui la tient, valent 0 sans rien dire) :
// toute la longueur du bord, et son épaisseur — celle qu'elle a, sinon celle d'office.
export function dockedRect(item, room) {
  const dock = dockOf(item);
  const left = Number(room.x) || 0;
  const top = Number(room.y) || 0;
  if (lyingDock(dock)) {
    const thick = item.h > 0 ? item.h : menuThickness(item, dock);
    return { x: left, y: dock === 'top' ? top : top + Math.max(0, room.h - thick), w: room.w, h: thick };
  }
  const thick = item.w > 0 ? item.w : menuThickness(item, dock);
  return { x: dock === 'left' ? left : left + Math.max(0, room.w - thick), y: top, w: thick, h: room.h };
}
// Est-elle à cette place ?
export const isDocked = (item, room) => {
  const r = dockedRect(item, room);
  return (Number(item.x) || 0) === r.x && (Number(item.y) || 0) === r.y && item.w === r.w && item.h === r.h;
};
// Ce qui reste d'une pièce à côté d'une barre collée, là où elle est : ce qui est au-delà de son bord tourné vers
// l'intérieur.
export function roomBeside(room, bar) {
  const dock = dockOf(bar);
  const x = Number(bar.x) || 0;
  const y = Number(bar.y) || 0;
  let left = Number(room.x) || 0;
  let top = Number(room.y) || 0;
  let right = left + room.w;
  let bottom = top + room.h;
  if (dock === 'top') top = Math.max(top, y + (bar.h > 0 ? bar.h : 0));
  else if (dock === 'bottom') bottom = Math.min(bottom, y);
  else if (dock === 'left') left = Math.max(left, x + (bar.w > 0 ? bar.w : 0));
  else right = Math.min(right, x);
  return { x: left, y: top, w: Math.max(0, right - left), h: Math.max(0, bottom - top) };
}
// Plusieurs barres collées au même endroit se rangent dans l'ordre où elles sont dessinées : la première prend tout son
// bord, chacune des suivantes ce qui reste une fois collées les barres d'avant elle qu'on voit en même temps qu'elle —
// une barre debout posée après la barre du haut commence sous elle. bars : les barres, dans l'ordre ; whole(bar) : ce
// qui la tient, entier ({ x, y, w, h } ; x et y valent 0 sans rien dire), ou rien, là où elle n'a pas de bord où se
// coller — une face-avant qui n'est pas l'IHM du programme ; together(a, b) : se voient-elles ensemble, au même
// endroit ? visit(bar, room) reçoit chaque barre avec sa pièce, la range s'il y a lieu, et dit si elle y est collée.
export function eachBarRoom(bars, whole, together, visit) {
  const docked = [];
  for (const bar of bars) {
    const all = whole(bar);
    let room = all ? { x: Number(all.x) || 0, y: Number(all.y) || 0, w: all.w, h: all.h } : null;
    for (const prev of room ? docked : []) {
      if (together(prev, bar)) room = roomBeside(room, prev);
    }
    if (visit(bar, room)) docked.push(bar);
  }
}

// Ce que dit la balise d'un article : son nom (data-article) et, s'il mène à un écran, lequel (data-vers) — la page y
// mène comme pour un bouton d'écran, et le grise de même quand il ne mène nulle part (startScreens, vue.js). Un article
// grisé ne mène nulle part.
const articleData = (a) => (typeof a.to === 'string' && a.to && a.dimmed !== true ? { article: a.id, vers: a.to } : { article: a.id });

// Le corps d'une barre de menus, d'après son élément du modèle : ses titres, côte à côte ou l'un sous l'autre, puis une
// liste par menu qui se déroule (data-menu), cachée tant qu'on ne l'ouvre pas (wireMenu).
export function menuNode(item) {
  const menus = menusOf(item);
  const dock = dockOf(item);
  const bar = h('div', { class: 'fd fd-menu at-' + dock, role: 'menubar', 'aria-label': 'Menus', 'aria-orientation': lyingDock(dock) ? 'horizontal' : 'vertical' });
  if (!menus.length) {
    bar.append(h('span', { class: 'fd-menu-none' }, 'Barre de menus'));
    return bar;
  }
  for (const menu of menus) {
    const list = unfolds(menu);
    bar.append(h('button', {
      type: 'button', class: 'fd-menu-title' + (list ? ' unfolds' : ''), role: 'menuitem', disabled: menu.dimmed === true ? true : null,
      'aria-haspopup': list ? 'menu' : null, 'aria-expanded': list ? 'false' : null, dataset: list ? { menu: menu.id } : articleData(menu),
    }, h('span', { class: 'fd-menu-text' }, menuTitle(menu))));
  }
  for (const menu of menus.filter(unfolds)) {
    bar.append(h('div', { class: 'fd-menu-list', role: 'menu', 'aria-label': menuTitle(menu), popover: 'manual', dataset: { menu: menu.id } }, menu.items.map((a) => (a.sep
      ? h('div', { class: 'fd-menu-sep', role: 'separator' })
      : h('button', { type: 'button', class: 'fd-menu-item', role: 'menuitem', tabindex: '-1', disabled: a.dimmed === true ? true : null, dataset: articleData(a) }, menuTitle(a))))));
  }
  return bar;
}

// La place d'une liste déroulée dans la boîte de sa barre (« inline »), comptée du coin de la barre : contre son titre,
// vers l'intérieur.
function placeInside(dock, title, list) {
  const across = dock === 'left' ? title.offsetLeft + title.offsetWidth : dock === 'right' ? title.offsetLeft - list.offsetWidth : title.offsetLeft;
  const down = dock === 'top' ? title.offsetTop + title.offsetHeight : dock === 'bottom' ? title.offsetTop - list.offsetHeight : title.offsetTop;
  list.style.left = across + 'px';
  list.style.top = down + 'px';
}

// Sur le canevas d'un éditeur, où une barre ne vit pas : déroule dans sa boîte le menu de rang « rank » — aucun, pour un
// rang qu'elle n'a pas — et y marque ce qu'on règle (« picked ») : la ligne de rang « line » de ce menu — un article, un
// séparateur —, ou son titre (line < 0).
export function unfoldIn(box, item, rank = -1, line = -1) {
  const bar = box.querySelector(':scope > .fd-menu');
  if (!bar) return;
  const dock = dockOf(item);
  const titles = [...bar.querySelectorAll(':scope > .fd-menu-title')];
  const shown = titles[rank] || null;
  titles.forEach((title) => {
    title.classList.toggle('open', title === shown && !!title.dataset.menu);
    title.classList.toggle('picked', title === shown && line < 0);
  });
  for (const list of bar.querySelectorAll(':scope > .fd-menu-list')) {
    const on = !!shown && shown.dataset.menu === list.dataset.menu;
    list.classList.add('inline');
    list.classList.toggle('open', on);
    [...list.children].forEach((node, k) => node.classList.toggle('picked', on && k === line));
    if (on) placeInside(dock, shown, list);
  }
  // Déroulée dans la boîte de sa barre, la liste passerait sous ce qui est posé après elle : la boîte monte (« unfolded »).
  box.classList.toggle('unfolded', !!shown?.dataset.menu);
}

// Les barres vivantes de la page : un clic ailleurs, la fenêtre qui change de taille ou qui perd la main, la page qui
// défile referment leur menu. Une barre qui n'est plus dans la page est oubliée.
const wired = new Set();
let watching = false;
function watchMenus() {
  if (watching) return;
  watching = true;
  const each = (f) => {
    for (const menu of [...wired]) {
      if (menu.bar.isConnected) f(menu);
      else wired.delete(menu);
    }
  };
  document.addEventListener('pointerdown', (e) => {
    const path = e.composedPath();
    each((menu) => {
      if (!path.includes(menu.bar)) menu.close();
    });
  }, true);
  document.addEventListener('scroll', (e) => each((menu) => {
    if (!(e.target instanceof Node && menu.bar.contains(e.target))) menu.close();
  }), true);
  window.addEventListener('resize', () => each((menu) => menu.close()));
  window.addEventListener('blur', () => each((menu) => menu.close()));
}

// Fait vivre une barre de menus dessinée. box : sa boîte ; item : son élément du modèle ; pick(article, nœud) : un
// article vient d'être choisi — son nom, et sa balise. Un clic sur un titre déroule son menu, un autre le referme ; tant
// qu'un menu est déroulé, passer la souris sur un autre titre déroule le sien. La liste se déroule vers l'intérieur,
// au-dessus de tout — dans la couche du dessus du navigateur (l'API Popover), qu'aucun conteneur ne coupe — et reste
// dans la fenêtre. Au clavier : les flèches le long de la barre passent d'un titre à l'autre, celle qui pointe vers
// l'intérieur déroule, Haut et Bas parcourent les articles, Entrée ou Espace choisit, Échap referme, Tab aussi.
// Rend { bar, close() }, ou rien si la boîte n'est pas celle d'une barre.
export function wireMenu(box, item, pick) {
  const bar = box.querySelector(':scope > .fd-menu');
  if (!bar) return null;
  const dock = dockOf(item);
  const lying = lyingDock(dock);
  // Sans l'API Popover (un navigateur d'avant 2024), la liste se déroule dans la boîte de la barre.
  const layered = typeof bar.showPopover === 'function';
  const titles = () => [...bar.querySelectorAll(':scope > .fd-menu-title:not(:disabled)')];
  const lists = () => [...bar.querySelectorAll(':scope > .fd-menu-list')];
  const listOf = (title) => (title?.dataset.menu ? lists().find((l) => l.dataset.menu === title.dataset.menu) : null) || null;
  const articles = (list) => [...list.querySelectorAll(':scope > .fd-menu-item:not(:disabled)')];
  for (const list of layered ? [] : lists()) list.classList.add('inline');
  let open = null;   // le titre du menu déroulé

  // Donne le clavier à un titre ou à un article, sans que la page défile. Dans une liste plus haute que la fenêtre,
  // l'article vient en vue ; au bout de la liste, sa marge avec lui.
  const reach = (node) => {
    if (!node) return;
    node.focus({ preventScroll: true });
    const list = node.closest('.fd-menu-list');
    if (!list) return;
    const above = node.offsetTop - MENU_PAD;
    const below = node.offsetTop + node.offsetHeight + MENU_PAD - list.clientHeight;
    if (list.scrollTop > above) list.scrollTop = above;
    else if (list.scrollTop < below) list.scrollTop = below;
  };
  // Où se déroule la liste : contre son titre, vers l'intérieur ; retournée si elle sortait de la fenêtre, puis ramenée
  // à son bord. Une page mise à l'échelle (une zone agrandie ou réduite) met la liste à la même échelle ; ce qui la
  // borne à la fenêtre — neuf dixièmes de sa largeur, de sa hauteur — en tient compte (« --m-scale », web/style.css).
  const place = (title, list) => {
    // L'échelle se lit sur la barre, dont la taille est celle, entière, de son élément : la largeur d'un titre est
    // celle de son texte, qui ne tombe pas sur un pixel.
    const k = bar.offsetWidth > 0 ? bar.getBoundingClientRect().width / bar.offsetWidth : 1;
    list.style.setProperty('--m-scale', String(Number(k.toFixed(4))));
    if (!layered) {
      placeInside(dock, title, list);
      return;
    }
    const r = title.getBoundingClientRect();
    list.style.transform = Math.abs(k - 1) > 0.005 ? `scale(${Number(k.toFixed(4))})` : '';
    const w = list.offsetWidth * k;
    const tall = list.offsetHeight * k;
    const wide = window.innerWidth;
    const high = window.innerHeight;
    let x = dock === 'left' ? r.right : dock === 'right' ? r.left - w : r.left;
    let y = dock === 'top' ? r.bottom : dock === 'bottom' ? r.top - tall : r.top;
    if (dock === 'top' && y + tall > high && r.top - tall >= 0) y = r.top - tall;
    else if (dock === 'bottom' && y < 0 && r.bottom + tall <= high) y = r.bottom;
    else if (dock === 'left' && x + w > wide && r.left - w >= 0) x = r.left - w;
    else if (dock === 'right' && x < 0 && r.right + w <= wide) x = r.right;
    list.style.left = Math.round(Math.max(0, Math.min(x, wide - w))) + 'px';
    list.style.top = Math.round(Math.max(0, Math.min(y, high - tall))) + 'px';
  };
  const close = () => {
    if (!open) return;
    const list = listOf(open);
    open.setAttribute('aria-expanded', 'false');
    open.classList.remove('open');
    open = null;
    box.classList.remove('unfolded');
    if (!list) return;
    list.classList.remove('open');
    if (layered && list.matches(':popover-open')) list.hidePopover();
  };
  // Déroule le menu d'un titre. focus : 'first' ou 'last', l'article qui prend le clavier ; rien : le titre le garde.
  const show = (title, focus = '') => {
    const list = listOf(title);
    if (!list || title.disabled) {
      // Un titre sans liste, un article lui-même : ce qui était déroulé se referme, et il prend le clavier.
      close();
      if (!title.disabled) reach(title);
      return;
    }
    if (open !== title) {
      close();
      open = title;
      title.setAttribute('aria-expanded', 'true');
      title.classList.add('open');
      list.classList.add('open');
      if (layered && list.isConnected) list.showPopover();
      else box.classList.add('unfolded');   // dans la boîte de la barre : devant ce qui est posé après elle
      place(title, list);
      list.scrollTop = 0;   // une longue liste se déroule de son début, où qu'on l'ait laissée
    }
    const all = articles(list);
    const node = focus === 'first' ? all[0] : focus === 'last' ? all[all.length - 1] : null;
    reach(node || title);
  };
  const stepFrom = (nodes, node, by) => (nodes.length ? nodes[(nodes.indexOf(node) + by + nodes.length) % nodes.length] : null);

  bar.addEventListener('click', (e) => {
    const node = e.target instanceof Element ? e.target.closest('.fd-menu-title, .fd-menu-item') : null;
    if (!node || node.disabled || !bar.contains(node)) return;
    if (node.classList.contains('fd-menu-title') && node.dataset.menu) {
      // Au clavier (Entrée, Espace), le premier article prend le clavier ; à la souris, le titre le garde.
      if (open === node) close();
      else show(node, e.detail === 0 ? 'first' : '');
      return;
    }
    // Un article — d'une liste, ou un menu qui n'en a pas : le menu se referme, et son titre reprend le clavier.
    const title = open;
    close();
    if (title && node.classList.contains('fd-menu-item')) reach(title);
    pick(node.dataset.article, node);
  });
  // Un menu déroulé, la souris sur un autre titre : le sien se déroule — ou tout se referme, s'il n'a pas d'article.
  bar.addEventListener('pointerover', (e) => {
    if (!open || e.pointerType === 'touch') return;
    const title = e.target instanceof Element ? e.target.closest('.fd-menu-title') : null;
    if (title && title !== open && !title.disabled && bar.contains(title)) show(title);
  });
  bar.addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.altKey || e.metaKey) return;
    // Tab passe à ce qui suit, comme partout : le menu déroulé se referme d'abord.
    if (e.key === 'Tab') {
      close();
      return;
    }
    const node = e.target instanceof Element ? e.target.closest('.fd-menu-title, .fd-menu-item') : null;
    if (!node || !bar.contains(node)) return;
    const [before, after] = lying ? ['ArrowLeft', 'ArrowRight'] : ['ArrowUp', 'ArrowDown'];
    const into = { top: 'ArrowDown', bottom: 'ArrowUp', left: 'ArrowRight', right: 'ArrowLeft' }[dock];
    const back = { top: 'ArrowUp', bottom: 'ArrowDown', left: 'ArrowLeft', right: 'ArrowRight' }[dock];
    let done = true;
    if (node.classList.contains('fd-menu-title')) {
      if (e.key === before || e.key === after) {
        // D'un titre à l'autre ; un menu était déroulé : celui du titre où l'on arrive l'est à son tour.
        const to = stepFrom(titles(), node, e.key === after ? 1 : -1);
        if (open && to) show(to);
        else reach(to);
      } else if (e.key === into && node.dataset.menu) show(node, dock === 'bottom' ? 'last' : 'first');
      else if (e.key === 'Escape' && open) close();
      else if (e.key === 'Home') reach(titles()[0]);
      else if (e.key === 'End') reach(titles().pop());
      else done = false;
    } else {
      const list = node.closest('.fd-menu-list');
      const all = articles(list);
      const title = open;
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') reach(stepFrom(all, node, e.key === 'ArrowDown' ? 1 : -1));
      else if (e.key === 'Home') reach(all[0]);
      else if (e.key === 'End') reach(all[all.length - 1]);
      else if (e.key === 'Escape' || (!lying && e.key === back)) {
        close();
        reach(title);
      } else if (lying && (e.key === before || e.key === after) && title) {
        // Sur une barre couchée, Gauche et Droite passent au menu voisin, déroulé lui aussi.
        const to = stepFrom(titles(), title, e.key === after ? 1 : -1);
        if (to) show(to, 'first');
      } else done = false;
    }
    if (done) {
      e.preventDefault();
      e.stopPropagation();
    }
  });
  // Le clavier quitte la barre pour autre chose : son menu se referme. Il n'est allé nulle part — un clic dans la liste
  // sur un séparateur, sur un article grisé —, ou à ce qui entoure la barre, la feuille de l'éditeur, qui le prend alors :
  // le menu reste déroulé, et son titre reprend le clavier.
  bar.addEventListener('focusout', (e) => {
    const to = e.relatedTarget instanceof Node ? e.relatedTarget : null;
    if (!open || (to && bar.contains(to))) return;
    if (to && !to.contains(bar)) {
      close();
      return;
    }
    const title = open;
    queueMicrotask(() => {
      if (open === title && !bar.contains(document.activeElement)) reach(title);
    });
  });
  const menu = { bar, close };
  wired.add(menu);
  watchMenus();
  return menu;
}

// ------------------------------------------------------------------------------------------------------------------
// Les éléments d'une face-avant
// ------------------------------------------------------------------------------------------------------------------

// La clé d'un élément posé : « v:<variable> », « g:<variable globale> », « d:<décor> » (comme panelKey, dans doc.js).
export const itemKey = (item) => (item.var ? 'v:' + item.var : item.global ? 'g:' + item.global : 'd:' + item.id);
// Ce que désigne cette clé quand on annonce un geste au programme (gestures.js) : la variable que montre l'élément, par
// l'identifiant qu'elle a pour lui, ou son décor, « #d1 », et la variable qu'il règle si ce sont des onglets, une barre de
// menus. items : les éléments de la feuille.
export function faceTargets(key, items) {
  const id = key.slice(2);
  if (!key.startsWith('d:')) return { ids: [id], shown: id };
  const decor = items.find((it) => it.key === key)?.item;
  return { ids: ['#' + id], shown: decor?.pageVar || decor?.menuVar };
}
export const decorKey = (id) => itemKey({ id });
// Les éléments montrés (els : clé -> élément) que désigne une cible, dans l'ordre de la feuille.
export const shownOf = (id, items, els) => items.filter((it) => faceTargets(it.key, items)?.ids.includes(id)).map((it) => els.get(it.key)).filter(Boolean);

// Les éléments d'un VI : ceux de ses entrées et de ses sorties, ceux des variables locales et des variables globales du
// projet qu'on y a posées, et ses décors.
// variables : celles du VI ; panel : ses éléments posés ou réglés ; typeOf(v) : le type d'une variable, tel que l'analyse
// l'a résolu ; fields(nom) : les champs d'un cluster du projet ; globals : les variables globales du projet.
// Chacun : { key, v, type, control, item (ce qui en est enregistré, ou null), style, props, hidden }. Celui d'une globale
// porte la globale dans « v », avec « scope: 'global' ».
export function sheetItems(variables, panel, typeOf, fields, globals = []) {
  const list = [];
  for (const v of variables) {
    const type = typeOf(v);
    const item = panel.find((it) => itemKey(it) === 'v:' + v.id) || null;
    if (v.scope === 'local' && !item) continue;
    if (!onPanel(type)) continue;
    const control = v.scope === 'local' ? item.role === 'control' : v.scope !== 'out';
    list.push({ key: 'v:' + v.id, v, type, control, item, style: styleOf(type, control, item?.style, fields), props: item || {}, hidden: !!item?.hidden });
  }
  // Une globale n'y vient que si on l'y pose : en commande ou en indicateur, une constante toujours en indicateur. Comme le
  // cœur, la feuille ignore celle qui n'existe plus, et celle dont l'identifiant est aussi celui d'une variable du VI.
  for (const item of panel) {
    if (item.var || !item.global) continue;
    const g = globals.find((x) => x.id === item.global);
    if (!g || variables.some((v) => v.id === g.id)) continue;
    const v = { ...g, scope: 'global' };
    const type = typeOf(v);
    if (!onPanel(type)) continue;
    const control = item.role === 'control' && !g.const;
    list.push({ key: 'g:' + g.id, v, type, control, item, style: styleOf(type, control, item.style, fields), props: item, hidden: !!item.hidden });
  }
  for (const item of panel) {
    if (!item.var && !item.global) list.push({ key: itemKey(item), decor: item.kind, item, props: item });
  }
  return list;
}

// --- Un panneau, des onglets sur une face-avant (format 48) ---

// Ce qui contient chaque élément d'une face-avant : sa clé -> celle de son conteneur. Un élément dit le sien par
// l'identifiant d'un décor (« in ») ; les règles sont celles d'une vue (holdersOf). list : ses éléments (sheetItems) ; un
// élément retiré de la face-avant n'est dans rien.
export function faceHolders(list) {
  return holdersOf(list.filter((it) => !it.hidden).map((it) => ({ id: it.key, kind: it.decor || '', in: typeof it.item?.in === 'string' && it.item.in ? 'd:' + it.item.in : undefined })));
}

// Une variable dit-elle un onglet ? Un nombre — son rang, à partir de 0 — ou un texte — son nom —, pas un tableau.
export function saysPage(type) {
  const { base, rank } = splitType(type);
  return rank === 0 && (type === 'string' || isIntBase(base) || isFloatBase(base));
}
// L'onglet que dit une valeur, parmi ceux-là ; '' : aucun — un rang hors de la liste, un nom inconnu.
export function pageSaid(pages, type, value) {
  if (type === 'string') return pages.some((p) => p.id === value) ? value : '';
  const n = typeof value === 'string' && value.trim() !== '' ? Number(value) : value;
  return typeof n === 'number' && Number.isInteger(n) ? pages[n]?.id || '' : '';
}
// L'élément de la variable qui dit l'onglet montré (« pageVar » des onglets) : une variable du VI, ou une variable globale
// posée sur cette face-avant, qui est un nombre ou un texte — même retirée de la feuille, elle vit. Rien : ils ne
// changent qu'au clic.
export function pageTeller(it, list) {
  const id = typeof it.item?.pageVar === 'string' ? it.item.pageVar : '';
  return (id && list.find((x) => !x.decor && x.v.id === id && saysPage(x.type))) || null;
}
// L'élément de la variable qui reçoit le nom de l'article choisi (« menuVar » d'une barre de menus) : une commande de
// texte du VI, ou une variable globale posée en commande sur cette face-avant — même retirée de la feuille, elle vit.
// Rien : la barre ne règle rien.
export function articleTeller(it, list) {
  const id = typeof it.item?.menuVar === 'string' ? it.item.menuVar : '';
  return (id && list.find((x) => !x.decor && x.control && x.type === 'string' && x.v.id === id)) || null;
}

// --- Graphes (0.60) ---

// La longueur de l'historique d'un graphe déroulant : celle qu'on lui a réglée, 1 024 points d'office.
export const historyOf = (it) => Math.min(65536, Math.max(16, Math.round(Number(it.props.history)) || 1024));

// Le type de ce qui donne ses branches à un arbre : un tableau de textes, un chemin par branche (tree.js).
export const BRANCHES = 'string[]';

// Ce qu'un élément peut montrer avec sa variable. Un graphe : les indicateurs de la face-avant qui se tracent de la même
// façon. Un arbre : ses tableaux de textes, qui peuvent donner ses branches — une commande aussi.
export const moreChoices = (it, items, fields) => items.filter((o) => !o.decor && o.v.id !== it.v.id
  && (it.style === 'tree' ? o.type === BRANCHES : !o.control && plotStyles(o.type, fields).includes(it.style)));

// Ce qu'il montre avec elle (« more », dans cet ordre) ; un arbre n'en prend qu'un.
export function moreOf(it, items, fields) {
  const choices = moreChoices(it, items, fields);
  const more = (Array.isArray(it.props.more) ? it.props.more : []).map((id) => choices.find((o) => o.v.id === id)).filter(Boolean);
  return it.style === 'tree' ? more.slice(0, 1) : more;
}

// Les courbes d'un graphe déroulant : sa trace, et celles des indicateurs tracés avec lui.
export function trailsOf(live, it, items, fields) {
  const mode = it.props.xMode === 'time' ? 'time' : 'index';
  return [it, ...moreOf(it, items, fields)].map((o) => trailSeries(live.faceTrails.get(o.v.id), o.props.label || o.v.name, mode, historyOf(it)));
}

// Les indicateurs dont le programme garde chaque écriture, et combien : { identifiant : longueur }.
export function tracedOf(items, fields) {
  const traced = {};
  for (const it of items) {
    if (it.decor || it.control || it.hidden || it.style !== 'chart') continue;
    for (const o of [it, ...moreOf(it, items, fields)]) traced[o.v.id] = Math.max(traced[o.v.id] || 0, historyOf(it));
  }
  return traced;
}

// Ce que le graphe d'un élément garde d'un dessin au suivant.
export function viewOf(live, key) {
  if (!live.faceViews.has(key)) live.faceViews.set(key, {});
  return live.faceViews.get(key);
}

// ------------------------------------------------------------------------------------------------------------------
// La feuille
// ------------------------------------------------------------------------------------------------------------------

export const rectOf = (box) => ({ x: box.offsetLeft, y: box.offsetTop, w: box.offsetWidth, h: box.offsetHeight });

// --- Les réglages que le diagramme écrit (format 47 des VI) ---
//
// Le nœud « Propriétés » lit et écrit, pendant que le programme tourne, les réglages de la fiche d'un élément : son
// libellé, ses bornes, sa couleur, sa place. Une propriété voyage avec l'état du programme, parmi ses valeurs, sous le
// nom « <variable>.<réglage> » — elle vise l'élément qui montre cette variable — ou « #<décor>.<réglage> ». Elle vaut le
// réglage, ou null quand le diagramme l'a retiré : l'élément reprend alors son réglage d'office. La feuille garde ce que
// le diagramme a écrit (live.faceProps : clé de l'élément -> { réglage : valeur, ou null }), le pose par-dessus les
// réglages de la fiche, et rhabille l'élément par le chemin de sa naissance. Rien n'en est enregistré.

// Ce que le programme dit d'un réglage, tel que la feuille le garde : sa valeur, ou null pour un réglage absent — le
// texte vide en est un, et des octets qui ne sont pas un texte ne règlent rien.
export const propValue = (wire) => (typeof wire === 'boolean' || (typeof wire === 'number' && Number.isFinite(wire)) || (typeof wire === 'string' && wire !== '') ? wire : null);

// Ce que le nom d'une propriété désigne : { variable, key } pour « v2.max », { element, key } pour « #d1.text ». Rien si
// ce n'en est pas un.
export function propName(id) {
  const dot = typeof id === 'string' ? id.lastIndexOf('.') : -1;
  if (dot < 1 || dot === id.length - 1) return null;
  const key = id.slice(dot + 1);
  if (id[0] !== '#') return { variable: id.slice(0, dot), key };
  return dot > 1 ? { element: id.slice(1, dot), key } : null;
}

// Des réglages, ceux que le diagramme a écrits (written : { réglage : valeur, ou null s'il l'a retiré }) posés
// par-dessus ceux de la fiche.
export function withProps(props, written) {
  const out = { ...props };
  for (const [key, value] of Object.entries(written)) {
    if (value === null) delete out[key];
    else out[key] = value;
  }
  return out;
}

// L'élément tel que l'exécution le montre : celui de la fiche, sous ce que lui donnent ses règles (« rules », rules.js), et par-dessus
// elles les réglages que le diagramme lui a écrits. known : ce que valent les variables de la feuille (knownOf). Rangé d'office, il
// n'a pas de place dont s'écarter.
export function liveItem(live, it, known) {
  const ruled = ruledProps(it.props, known);
  if (it.props.x === undefined || it.props.y === undefined) for (const k of ['x', 'y']) delete ruled[k];
  const written = { ...ruled, ...live.faceProps?.get(it.key) };
  if (!Object.keys(written).length) return it;
  const props = withProps(it.props, written);
  return { ...it, item: props, props, written };
}
// Ce que vaut une variable de la feuille, et son type : { value, type } ; rien si elle n'y est pas.
export const knownOf = (live, items, fields) => (id) => {
  const it = items.find((x) => !x.decor && x.v.id === id);
  return it ? { value: currentOf(live, it, fields), type: it.type } : null;
};

// Ce qui prend le clavier dans le corps d'un élément, dans l'ordre.
const focusStops = (node) => [...node.querySelectorAll('input, select, textarea, button, [tabindex]')];

// Avant de refaire ou de retirer le corps d'un élément : ce qu'on y tenait est relâché, et ce qui y avait le clavier le
// perd — une saisie en cours est validée, comme chaque fois qu'un champ perd le clavier. Rend le rang, parmi ce qui y
// prend le clavier, de ce qui l'avait ; −1 si rien ne l'avait.
export function settle(node) {
  for (const button of node.querySelectorAll('button')) button.dispatchEvent(new Event('pointercancel'));
  const focused = node.contains(document.activeElement) ? focusStops(node).indexOf(document.activeElement) : -1;
  if (node.contains(document.activeElement)) document.activeElement.blur();
  return focused;
}

// Rend le clavier à ce qui, dans un corps refait, est à la place de ce qui l'avait (settle).
export function refocus(node, rank) {
  if (rank >= 0) focusStops(node)[rank]?.focus({ preventScroll: true });
}

// --- Pour qui dispose une feuille (face.js, designer.js) : où est une boîte, quel conteneur un point vise ---

// La place d'une balise sur la feuille (sheet), en pixels du modèle, où qu'elle soit posée : pour une boîte de la feuille,
// c'est sa place (rectOf) ; pour ce qui est dans un conteneur, sa place sur la feuille.
export function placeOn(sheet, node) {
  let x = node.offsetLeft;
  let y = node.offsetTop;
  for (let p = node.offsetParent; p && p !== sheet; p = p.offsetParent) {
    x += p.offsetLeft + p.clientLeft;
    y += p.offsetTop + p.clientTop;
  }
  return { x, y, w: node.offsetWidth, h: node.offsetHeight };
}
// Le coin de ce dans quoi une boîte est posée : celui de la feuille, (0, 0), ou celui de l'intérieur de son conteneur.
// La place d'un élément dans le modèle se compte de là.
export function originOn(sheet, box) {
  const p = box.offsetParent;
  if (!p || p === sheet) return { x: 0, y: 0 };
  const r = placeOn(sheet, p);
  return { x: r.x + p.clientLeft, y: r.y + p.clientTop };
}
// L'intérieur qu'un conteneur montre — celui d'un panneau, celui de l'onglet qu'on voit —, où se posent les boîtes de ce
// qu'il contient : { key, page, hold, x, y, w, h } — sa clé, cet onglet ('' pour un panneau), la balise, et sa place sur
// la feuille. Rien : la boîte n'est pas celle d'un conteneur. els : la table des éléments dessinés.
export function innerOn(sheet, els, box) {
  const el = els.get(box.dataset.key);
  if (!el || el.box !== box || !holds(el.it.decor)) return null;
  const hold = holdNodes(box).find((n) => !n.hidden);
  return hold ? { key: el.it.key, page: hold.dataset.page || '', hold, ...placeOn(sheet, hold) } : null;
}
// Le conteneur que vise un point de la fenêtre du navigateur : celui du dessus, parmi ceux de la feuille — hors ceux
// qu'on écarte (skip : ce qu'on déplace, et ce qu'il contient). Rien : le point vise la feuille.
export function holderUnder(sheet, els, clientX, clientY, skip = () => false) {
  for (const node of sheet.getRootNode().elementsFromPoint(clientX, clientY)) {
    const box = node.closest?.('.face-item');
    if (!box || !sheet.contains(box) || skip(box)) continue;
    const inner = innerOn(sheet, els, box);
    if (inner) return inner;
  }
  return null;
}

// Les formes d'un élément qu'une face-avant montre aussi sans variable, chacune un décor de son nom : une horloge, l'heure du PC ; un
// cadre web, la page que dit sa fiche. type : celui de la variable qu'elle montrerait ; name : ce qu'elle porte tant qu'elle n'a pas
// de libellé ; first : la valeur qui la met en marche.
export const FREE = { clock: { type: 'f64', name: 'Horloge', first: 0 }, web: { type: 'string', name: 'Page web', first: '' } };

// La taille d'office d'un décor d'une face-avant ; un texte prend celle de ses lettres, un trait impose son épaisseur
// (« fixed » : decor.js).
const DECOR_SIZES = { frame: { w: 240, h: 160 }, panel: { w: 240, h: 160 }, tabs: { w: 320, h: 200 }, menu: { w: 320, h: 30 }, popup: { w: 320, h: 240 } };
export const decorSize = (it) => (it.decor === 'line' || it.decor === 'shape' ? drawnSize(it.decor, it.item)
  : FREE[it.decor] ? defaultSize(FREE[it.decor].type, false, it.decor, it.item) : DECOR_SIZES[it.decor] || { w: 0, h: 0 });

// Les poignées d'un élément qu'on dispose : à droite, pour sa largeur ; au coin, pour sa hauteur aussi, si elle se règle
// (tall). Ce que son dessin impose (fixed : « w », « h ») n'en a pas : un trait debout a la sienne au pied. Un décor qui se tourne
// (decor.js) en a une de plus, ronde, au-dessus de lui — au-dessous quand le haut n'a pas la place.
const PULLS = ['ew-resize', 'nwse-resize', 'ns-resize', 'nesw-resize'];
export function gripsOf(it, fixed, tall) {
  const angle = angleOf(it);
  // Le curseur dit où l'on tire : tourné avec sa boîte, un bord droit se tire vers le bas.
  const grip = (kind, look, name, at) => h('span', { class: 'face-grip' + look, dataset: { grip: kind }, title: `Faire glisser pour changer la ${name}`,
    style: angle ? { cursor: PULLS[(at + Math.round(angle / 45) + 8) % 4] } : {} });
  const long = fixed ? 'longueur' : 'largeur';
  const pulls = fixed === 'w' ? [grip('s', ' foot', long, 2)] : [grip('e', '', long, 0), ...(tall && fixed !== 'h' ? [grip('se', ' corner', 'taille', 1)] : [])];
  if (!canTurn(it)) return pulls;
  const under = (Number(it.item?.y) || 0) < TURN_ROOM && Math.abs(angle) < 90;
  return [...pulls, h('span', { class: 'face-grip turn' + (under ? ' under' : ''), dataset: { grip: 'turn' }, title: 'Faire glisser pour tourner ; avec Maj, au degré près' })];
}
const TURN_ROOM = 28;   // ce que la poignée ronde prend au-dessus d'un élément (style.css)

// Ce qui va être caché, ou grisé, rend ce qu'il tenait (settle). Rend vrai si le clavier y était.
function letGo(node) {
  const had = node.contains(document.activeElement);
  settle(node);
  return had;
}

// Ce qui prend le clavier dans la fenêtre, dans l'ordre de la touche Tab : ce qui a un rang d'abord, du plus petit au plus
// grand, puis le reste dans l'ordre de la page.
export function tabStops() {
  const nodes = [...document.querySelectorAll('input, select, textarea, button, a[href], [tabindex]')]
    .filter((n) => n.tabIndex >= 0 && !n.disabled && !n.closest('[inert]') && n.getClientRects().length);
  return [...nodes.filter((n) => n.tabIndex > 0).sort((a, b) => a.tabIndex - b.tabIndex), ...nodes.filter((n) => n.tabIndex === 0)];
}

// --- Les méthodes : ce que le diagramme fait faire à un élément (format 52 des VI) ---
//
// L'état du programme les dit (« calls »), de la plus ancienne à la plus récente : { id, do, … }. « id » est la cible, nommée
// comme celle d'un geste (gestures.js) : « v3 », tous les éléments qui montrent cette variable ; « #Texte1 », un élément.

// Ce qu'un état efface des graphes déroulants, avant de leur donner les écritures qui suivent : [la variable, le rang de sa
// prochaine écriture, l'instant].
export function wiped(calls) {
  return (Array.isArray(calls) ? calls : []).filter((c) => c.do === 'clear')
    .flatMap((c) => Object.entries(c.trails || {}).map(([id, at]) => [id, Number(at) || 0, Number(c.t) || 0]));
}

// Le reste, une fois les valeurs et les réglages en place. aimed(cible) : les éléments qu'elle désigne, { box, handle }.
// dialog : une boîte de dialogue du programme est ouverte ; elle garde le clavier jusqu'à sa réponse. Rend ce qui n'a pas pu se
// faire encore, à redonner avec l'état suivant.
export function obey(calls, aimed, dialog = false) {
  const later = [];
  for (const c of Array.isArray(calls) ? calls : []) {
    if (c.do === 'scroll') for (const e of aimed(c.id)) e.handle?.line?.(Number(c.line));
    if (c.do !== 'focus') continue;
    if (dialog) {
      later.push(c);
      continue;
    }
    // Comme la touche Tab : au premier de ces éléments qui le prend, tout le texte d'un champ choisi. Un élément grisé, caché,
    // sur un autre écran, ne le prend pas.
    const boxes = aimed(c.id).map((e) => e.box);
    const node = tabStops().find((n) => boxes.some((box) => box.contains(n)));
    node?.focus();
    if (node?.tagName === 'INPUT') node.select?.();
  }
  return later;
}

// Un écran qui s'en va, un onglet qu'on quitte, dans la fenêtre d'un programme : ce qui y était tenu est rendu (letGo),
// et le clavier n'est alors donné à rien : la touche Tab qui suit prend le premier élément de ce que la fenêtre montre
// dans l'ordre de tabulation (Maj+Tab, le dernier). Rend leave(nœud), à appeler sur ce qui va être caché. À n'appeler
// qu'une fois, et dans la page d'un programme : elle écoute le clavier de tout le document.
export function keepKeyboard() {
  let lost = false;               // ce qui avait le clavier est parti, et rien ne l'a repris depuis
  const leave = (node) => {
    if (letGo(node)) lost = true;
  };
  // Sans cela, chaque navigateur repartirait d'où il l'entend — de la place, dans la page, de ce qui vient d'être caché.
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Tab' || !lost || e.ctrlKey || e.altKey || e.metaKey) return;
    lost = false;
    if (document.activeElement && document.activeElement !== document.body) return;
    const stops = tabStops();
    const node = e.shiftKey ? stops[stops.length - 1] : stops[0];
    if (!node) return;
    e.preventDefault();
    node.focus();
  });
  document.addEventListener('focusin', () => { lost = false; });
  document.addEventListener('pointerdown', () => { lost = false; }, true);
  return leave;
}

// La feuille n'est pas montrée : l'onglet que disent ces valeurs est retenu pour quand elle le sera (live.facePages).
function notePages(live, items, said) {
  for (const it of live.facePages ? items : []) {
    if (it.decor !== 'tabs' || it.hidden) continue;
    const told = pageTeller(it, items);
    const id = told && said.has(told.v.id) ? pageSaid(pagesOf(it.item), told.type, said.get(told.v.id)) : '';
    if (id) live.facePages.set(it.key, id);
  }
}

// Des onglets suivent leur variable : une valeur qui dit un de leurs onglets le montre ; une autre les laisse où ils
// sont. said : variable -> ce qu'elle vaut à présent.
function followPages(els, said) {
  for (const e of els.values()) {
    const told = e.tabs?.told;
    if (!told || !said.has(told.v.id)) continue;
    const id = pageSaid(pagesOf(e.it.item), told.type, said.get(told.v.id));
    if (id) e.tabs.show(id, false);
  }
}

// Fait vivre des onglets dessinés : e.tabs = { told (l'élément de leur variable, ou rien), show(onglet, tell), paint() }.
// Sur une feuille qui sert, un clic sur leur barre change d'onglet ; sur une feuille qu'on dispose, c'est l'éditeur qui
// le fait (face.js), par show.
function wireTabs(e, els, items, o) {
  const pages = pagesOf(e.it.item);
  const told = pageTeller(e.it, items);
  const tabs = {
    told,
    held: false,   // le diagramme tient la barre : leur variable est un indicateur, et il tourne (holdTabs)
    paint() {
      for (const tab of pageNodes(e.box).tabs) tab.disabled = tabs.held && !tab.classList.contains('on');
    },
    // Montre un onglet. tell : c'est la feuille qui en change — elle le dit au diagramme, par la commande que les onglets
    // lient à l'onglet montré, et l'élément de cette commande le montre aussi.
    show(id, tell) {
      const moved = showPage(e.box, id);
      if (moved) {
        o.live.facePages?.set(e.it.key, id);
        if (moved.left) (o.leave || letGo)(moved.left);
        // Un graphe ne s'est pas dessiné tant qu'il était caché : il reprend ses pixels.
        for (const g of moved.came.querySelectorAll('.fg')) g.dispatchEvent(new Event('fl-redraw'));
        tabs.paint();
      }
      if (!tell || !told?.control || !pages.some((p) => p.id === id)) return;
      const value = told.type === 'string' ? id : pages.findIndex((p) => p.id === id);
      o.onInput(told, { value });
      els.get(told.key)?.handle?.set(value, false);
    },
  };
  e.tabs = tabs;
  if (o.editing || !pages.length) return;
  e.box.querySelector(':scope > .fd-tabs > .fd-tabs-strip')?.addEventListener('click', (ev) => {
    const tab = ev.target instanceof Element ? ev.target.closest('.fd-tab[data-onglet]') : null;
    if (tab && !tab.disabled) tabs.show(tab.dataset.onglet, true);
  });
  // Au départ, une commande de texte qui ne dit aucun onglet (elle est vide) reçoit celui qu'ils montrent.
  if (told?.control && told.type === 'string' && currentOf(o.live, told, o.fields) === '') tabs.show(shownPage(e.box), true);
}

// Les barres d'onglets que le diagramme tient : celles dont la variable est un indicateur ne se cliquent pas tant qu'il
// tourne (running) — lui seul choisit alors l'onglet. À rappeler quand il part et quand il finit.
export function holdTabs(els, running) {
  for (const e of els.values()) {
    if (!e.tabs) continue;
    e.tabs.held = !!running && !!e.tabs.told && !e.tabs.told.control;
    e.tabs.paint();
  }
}

// Le corps d'un élément — celui d'un décor, ou un élément de face-avant — et de quoi le régler (handle ; rien pour un
// décor) ; wear(réglages) l'habille d'autres réglages, quand il ne peut pas être refait. list : les éléments de la feuille, tels qu'elle les montre ; els : la table de ceux qu'elle dessine.
function bodyOf(it, list, o, els) {
  if (holds(it.decor)) {
    const told = o.editing ? null : pageTeller(it, list);
    const said = told ? pageSaid(pagesOf(it.item), told.type, currentOf(o.live, told, o.fields)) : '';
    const was = o.live.facePages?.get(it.key) || '';
    return { node: holderNode(it.decor, it.item, told?.control ? said || was : was || said), handle: null };
  }
  if (it.decor === 'menu') return { node: menuNode(it.item), handle: null };
  if (isDrawn(it.decor, it.item, it.over)) return { node: decorBody(it.decor, it.item), handle: null };
  // Une horloge, un cadre web qui ne sont à aucune variable : l'heure du PC, qui avance d'elle-même ; la page de sa fiche.
  if (FREE[it.decor]) {
    const { type, name, first } = FREE[it.decor];
    const made = createElement({ type, control: false, style: it.decor, props: it.item, name, loose: true }, { fields: o.fields, frames: o.frames || null });
    made.set(first);
    return { node: made.root, handle: null, wear: made.redress };
  }
  if (it.decor) {
    // Un texte sans rien garde de quoi le voir et le saisir ; celui que le diagramme a écrit se montre tel quel, même vide.
    const text = it.item.text || (it.decor === 'frame' || (it.written && 'text' in it.written) ? '' : 'Texte');
    const node = h('div', { class: 'fd fd-' + it.decor }, it.decor === 'frame' ? h('span', { class: 'fd-title' }, text) : text);
    return { node: it.decor === 'text' ? styleLabel(node, it.item) : node, handle: null };
  }
  const base = it.v.base && !it.props.base ? { ...it.props, base: it.v.base } : it.props;
  const handle = createElement({ type: it.type, control: it.control, style: it.style, props: base, name: it.v.name, path: o.pathOf?.(it) || null, global: it.v.scope === 'global' }, {
    fields: o.fields,
    onInput: (message) => {
      o.onInput(it, message);
      if ('value' in message) followPages(els, new Map([[it.v.id, message.value]]));   // des onglets suivent peut-être cette commande
    },
    onGesture: (event, at) => o.onGesture?.(it, event, at),
    browse: o.browse ? (value, wish) => o.browse(it, value, wish) : null,
    disk: o.disk || null,
    frames: o.frames || null,
    more: () => moreOf(it, list, o.fields).map((x) => ({ name: x.props.label || x.v.name, type: x.type, value: currentOf(o.live, x, o.fields) })),
    trails: () => trailsOf(o.live, it, list, o.fields),
    view: viewOf(o.live, it.key),
    picture: o.picture ? (by) => o.picture(it, by) : null,
  });
  handle.set(currentOf(o.live, it, o.fields), !it.control && !o.live.faceFresh.has(it.v.id) && !o.idle);
  return { node: handle.root, handle, wear: handle.redress };
}

// Un graphe suit sa variable et celles qu'il trace avec elle.
const sourcesOf = (it, handle, list, o) => (handle?.follows ? [it.v.id, ...moreOf(it, list, o.fields).map((x) => x.v.id)] : null);

// Donne à la boîte d'un élément sa taille : celle de ses réglages, sinon sa taille d'office, qu'elle rend. Celle d'une fenêtre
// a son bord et sa barre de titre en plus.
function sizeBox(box, it) {
  const size = it.decor ? decorSize(it) : defaultSize(it.type, it.control, it.style, it.props);
  const frame = isPopup(it.decor) ? popupFrame(it.item) : null;
  const w = frame ? frame.wide : it.item?.w > 0 && size.fixed !== 'w' ? it.item.w : size.w;
  const tall = frame ? frame.tall : it.item?.h > 0 && size.fixed !== 'h' ? it.item.h : size.h;
  box.style.width = w ? w + 'px' : '';
  box.style.height = tall ? tall + 'px' : '';
  box.classList.toggle('sized', !!tall);
  turnBox(box, it);
  return size;
}

// Et sa place, pour ce que ses réglages en disent.
function placeBox(box, it) {
  if (Number.isFinite(it.item?.x)) box.style.left = it.item.x + 'px';
  if (Number.isFinite(it.item?.y)) box.style.top = it.item.y + 'px';
}

// Rhabille un élément déjà dessiné, d'après d'autres réglages — ceux que le diagramme vient de lui écrire : son corps
// est refait par le chemin de sa naissance, et sa boîte, qui reste, reprend sa taille, et sa place si elle est réglée.
// Un panneau, des onglets gardent leur corps, où est posé ce qu'ils contiennent : leur titre, leur barre, leur apparence
// sont refaits autour (dressHolder), et ce qu'ils contiennent n'en sait rien ; une barre de menus garde le sien, qui vit
// (wireMenu) ; une fenêtre, le sien, sa place et sa taille, que l'utilisateur a peut-être changées (windows.js). Un élément que le diagramme grise ou cache pendant qu'on s'en sert finit le geste comme s'il perdait le
// clavier, et ne le retrouve pas ; un menu déroulé se referme, sans rien choisir.
// Ce qui tient à la boîte — ses poignées, le choix qu'on en a fait, sa place d'office — n'en sait rien non plus.
function redress(e, it, list, o, els) {
  const at = list.indexOf(e.it);
  if (at >= 0) list[at] = it;
  const off = lookOf(it.props).off;
  if (off) {
    e.menu?.close();
    (o.leave || letGo)(e.box);
  }
  it.over = e.it.over;
  e.it = it;
  if (!isPopup(it.decor)) {
    sizeBox(e.box, it);
    placeBox(e.box, it);
  }
  if (holds(it.decor) || it.decor === 'menu') {
    dressHolder(e.box, it.item, { editing: !!o.editing });
    return;
  }
  if (e.wear) {   // un cadre web : la page qu'il montre ne survivrait pas à un corps neuf (webframe.js)
    e.wear(it.props);
    applyLook(e.box, it.props, { editing: !!o.editing });
    return;
  }
  const old = e.box.firstElementChild;
  const focused = old && !off ? settle(old) : -1;
  const { node, handle, wear } = bodyOf(it, list, o, els);
  if (old) old.replaceWith(node);
  else e.box.prepend(node);
  e.handle = handle;
  e.wear = wear;
  e.sources = sourcesOf(it, handle, list, o);
  applyLook(e.box, it.props, { editing: !!o.editing });
  refocus(node, focused);
}

// Fait vivre une barre de menus dessinée : l'article qu'on choisit dit son nom à la commande de texte qu'elle lie.
// C'est un réglage comme un autre, chaque fois, même deux fois de suite le même article ; l'élément de cette commande
// le montre, et des onglets que dit la même variable montrent l'onglet de ce nom.
function wireBar(e, els, items, o) {
  const told = articleTeller(e.it, items);
  e.menu = wireMenu(e.box, e.it.item, (article) => {
    if (!told) return;
    o.onInput(told, { value: article });
    els.get(told.key)?.handle?.set(article, false);
    followPages(els, new Map([[told.v.id, article]]));
  });
}

// Dessine les éléments sur la feuille, et les place. o : { live, fields, editing (leurs poignées), idle (rien ne tourne :
// un indicateur n'est pas estompé), onInput(it, message) (une commande vient d'être réglée), onGesture(it, événement, cases)
// (ce qu'un tableur, un arbre dit de lui-même : tell, gestures.js), leave(nœud) (de quoi quitter ce qu'on cache ou ce qu'on
// grise : keepKeyboard, dans la fenêtre d'un programme) } ; et, pour les fichiers du disque (files.js), pathOf(it) (ce que le
// diagramme attend du texte d'une commande quand il en fait un chemin, ou rien), browse(it, valeur, demande) (en faire choisir
// un), disk (lire un dossier) ; frames, de quoi donner la page d'un cadre web (webframe.js).
// Une feuille qu'on dispose montre les réglages de la fiche ; sinon, par-dessus, ceux que le diagramme a écrits.
// Ce qui est posé dans un panneau ou dans des onglets est dessiné dans leur boîte, à sa place comptée de leur intérieur.
// D'onglets, un seul contenu se voit. Sur une feuille qui sert : celui que dit leur commande, si elle en dit un ; sinon
// celui qu'ils montraient (live.facePages, où la feuille note chaque changement) ; sinon celui que dit leur indicateur ;
// sinon le premier. Sur une feuille qu'on dispose : celui qu'ils montraient, sinon le premier.
// Une barre de menus vit sur une feuille qui sert ; sur une feuille qu'on dispose, c'est l'éditeur qui en déroule un
// menu (unfoldIn).
// Une fenêtre est posée sur la feuille, dans l'éditeur ; dans un programme, où le dit popupIn(it, table) (windows.js ; rien :
// nulle part).
// Rend la table des éléments dessinés : clé -> { handle, it, box, sources, tabs (pour des onglets : wireTabs), menu
// (pour une barre de menus qui vit : wireMenu), redress(élément) (le rhabille) }.
export function fillSheet(sheet, items, o) {
  const els = new Map();
  sheet.replaceChildren();
  const list = o.editing ? [...items] : items.map((it) => liveItem(o.live, it, knownOf(o.live, items, o.fields)));
  const autos = { true: [], false: [] };
  const inside = faceHolders(list);
  const made = [];
  const plates = new Set();   // la feuille, un conteneur où une forme est posée : un cadre qui la suit est devant elle
  for (const it of list) {
    if (it.hidden) continue;
    const level = inside.get(it.key) || '';
    if (it.decor === 'shape') plates.add(level);
    it.over = it.decor === 'frame' && plates.has(level);
    const { node, handle, wear } = bodyOf(it, list, o, els);
    const box = h('div', { class: 'face-item' + (it.decor ? ' decor decor-' + it.decor : ''), dataset: { key: it.key } }, node);
    const size = sizeBox(box, it);
    applyLook(box, it.props, { editing: !!o.editing });   // son état et son apparence : grisé, invisible, lettres, fond, bordure
    // L'onglet qu'on voit est retenu : la feuille le remontre quand elle se redessine, en changeant de mode aussi.
    if (it.decor === 'tabs' && shownPage(box)) o.live.facePages?.set(it.key, shownPage(box));
    if (o.editing) box.append(...gripsOf(it, size.fixed, it.decor && !FREE[it.decor] ? size.h > 0 : takesHeight(it.style, it.props)));
    made.push([it, box]);
    const e = { handle, wear, it, box, sources: sourcesOf(it, handle, list, o) };
    e.redress = (next) => redress(e, next, list, o, els);
    els.set(it.key, e);
  }
  // Chacun à sa place : sur la feuille, ou dans le contenu de ce qui le tient — où sa place se compte de l'intérieur.
  for (const [it, box] of made) {
    const holder = els.get(inside.get(it.key));
    const hold = holder ? holdFor(holder.box, holder.it.item, it.item) : null;
    if (isPopup(it.decor) && o.popupIn) {
      o.popupIn(it, els)?.append(box);
      continue;
    }
    (hold || sheet).append(box);
    const placed = it.item && Number.isFinite(it.item.x) && Number.isFinite(it.item.y);
    if (hold) Object.assign(box.style, { left: '0px', top: '0px' });   // sans place, au coin de l'intérieur
    if (placed || hold) placeBox(box, it);
    else autos[String(!!it.control)].push(box);
  }
  for (const e of els.values()) {
    if (e.it.decor === 'tabs') wireTabs(e, els, list, o);
    else if (e.it.decor === 'menu' && !o.editing) wireBar(e, els, list, o);
  }
  // Les éléments sans place : en colonne, les commandes à gauche et les indicateurs à droite, sous ceux qui y sont déjà.
  const taken = [...els.values()].filter((e) => e.box.parentNode === sheet && e.box.style.left).map((e) => rectOf(e.box));
  for (const control of [true, false]) {
    let y = TOP;
    const x = control ? LEFT : RIGHT;
    for (const box of autos[String(control)]) {
      box.style.left = x + 'px';
      const height = box.offsetHeight;
      const width = box.offsetWidth;
      const free = (top) => !taken.some((r) => x < r.x + r.w && x + width > r.x && top < r.y + r.h + 4 && top + height + 4 > r.y);
      while (!free(y)) y += GRID;
      box.style.top = y + 'px';
      box.classList.add('auto');
      taken.push({ x, y, w: width, h: height });
      y = snap(y + height + GAP, GRID);
    }
  }
  // Un élément sans place à qui le diagramme n'en a écrit qu'une moitié la prend, et garde l'autre d'office.
  for (const e of els.values()) {
    if (e.box.classList.contains('auto')) placeBox(e.box, e.it);
  }
  // La feuille couvre ses éléments, et un peu plus.
  const reach = extentOf(els);
  sheet.style.minWidth = `max(100%, ${reach.right + 80}px)`;
  sheet.style.minHeight = `max(100%, ${reach.bottom + 80}px)`;
  return els;
}

// Ce que les éléments dessinés occupent de la feuille : { left, top, right, bottom } ; des zéros s'il n'y en a pas. Ce qui
// est posé dans un conteneur ne compte pas : il est dans sa boîte, et sa place se compte d'elle. Ni une fenêtre qui n'est pas
// sur la feuille (windows.js).
export function extentOf(els) {
  let left = Infinity;
  let top = Infinity;
  let right = 0;
  let bottom = 0;
  for (const e of els.values()) {
    if (!e.box.parentElement || e.box.parentElement.closest('.face-item, .fw-layer')) continue;
    const r = boundsOf(rectOf(e.box), angleOf(e.it));
    left = Math.min(left, r.x);
    top = Math.min(top, r.y);
    right = Math.max(right, r.x + r.w);
    bottom = Math.max(bottom, r.y + r.h);
  }
  return { left: Number.isFinite(left) ? left : 0, top: Number.isFinite(top) ? top : 0, right, bottom };
}

// ------------------------------------------------------------------------------------------------------------------
// Pendant que le programme tourne
// ------------------------------------------------------------------------------------------------------------------
//
// ctx : ce qui dépend de qui montre la feuille — { fields, post(demande) (envoie un réglage au programme, et rend une
// promesse de sa réponse : { ok, version, error, idle }), els() (la table des éléments si cette feuille est montrée, sinon
// null), items() (les éléments du VI) } ; et, pour les réglages que le diagramme écrit, editing() (on dispose la feuille :
// elle garde les réglages de la fiche), dressed(clés) (le diagramme vient d'écrire un réglage à ces éléments : ceux qui
// sont montrés sont rhabillés), wrote(élément, réglage) (de même, un réglage à la fois) et drawn() (tous les éléments de la
// feuille, ceux qu'elle ne montre pas aussi), si qui la montre en a.

// Une commande vient d'être réglée sur la feuille. Tant que le programme n'a pas dit avoir pris ce réglage, ce qu'il rend
// de cette commande est plus ancien que lui : la feuille garde le sien (applyState). Un arbre dont elle donne les branches
// les reprend aussitôt, que le programme tourne ou non.
export function noteInput(live, it, message, ctx) {
  const id = it.v.id;
  live.faceMine.set(id, Infinity);
  if (!('value' in message)) return;
  live.faceNow.set(id, message.value);
  if (message.latch) live.faceLatched.add(id);
  else live.faceLatched.delete(id);
  for (const e of ctx.els()?.values() || []) {
    if (e.it.key !== it.key && e.sources?.includes(id)) e.handle.set(currentOf(live, e.it, ctx.fields), e.handle.root.classList.contains('stale'));
  }
  followRules(live, new Set([id]), ctx);
}

// Ces variables ont changé (ids) : les éléments dont une règle les suit sont rhabillés, si elle leur donne autre chose qu'avant.
function followRules(live, ids, ctx) {
  if (ctx.editing?.()) return;
  const items = ctx.items();
  const known = knownOf(live, items, ctx.fields);
  const all = ctx.drawn?.() || ctx.els();
  const moved = [];
  for (const it of items) {
    if (!rulesOf(it.props).some((rule) => ids.has(rule.var))) continue;
    const next = liveItem(live, it, known);
    const was = all?.get(it.key)?.it;
    if (was && sameWritten(was.written, next.written)) continue;
    ctx.els()?.get(it.key)?.redress(next);
    moved.push(it.key);
  }
  if (moved.length) ctx.dressed?.(moved);
}
// Deux jeux de réglages écrits — des oui ou non, des nombres, des textes, ou rien — sont-ils les mêmes ?
export function sameWritten(a = {}, b = {}) {
  const keys = Object.keys(a);
  return keys.length === Object.keys(b).length && keys.every((k) => k in b && a[k] === b[k]);
}

// Envoie un réglage au programme qui tourne ; sa réponse dit depuis quelle version de son état il le connaît.
export function sendInput(live, it, message, ctx) {
  const id = it.v.id;
  const turn = (live.faceSeq.get(id) || 0) + 1;
  live.faceSeq.set(id, turn);
  const wire = 'value' in message ? { id, value: toWire(it.type, message.value, ctx.fields), latch: !!message.latch, held: !!message.held } : { id, release: true };
  ctx.post(wire).then((res) => {
    // Seule la réponse au dernier réglage compte : un plus ancien est déjà recouvert.
    if (live.faceSeq.get(id) === turn && res.ok && Number.isFinite(res.version)) {
      live.faceMine.set(id, res.version);
      // Un état qui connaissait déjà ce réglage est arrivé avant cette réponse (un bouton armé, lu aussitôt) : il vaut.
      const late = live.faceLate.get(id);
      live.faceLate.delete(id);
      if (late && late.version >= res.version) applyState(live, { [id]: late.wire }, late.version, null, ctx);
    }
    const e = ctx.els()?.get(it.key);
    if (!e) return;
    e.box.classList.toggle('refused', !res.ok && !res.idle);
    e.box.title = !res.ok && !res.idle ? res.error || '' : '';
  }).catch(() => { /* le programme vient de finir : la valeur servira à la prochaine exécution */ });
}

// Les réglages que le programme n'a pas encore reçus : faits avant qu'il réponde, ils lui partent quand il répond.
export function flushInputs(live, ctx) {
  const byId = new Map(ctx.items().filter((it) => !it.decor && it.control).map((it) => [it.v.id, it]));
  for (const [id, version] of live.faceMine) {
    const it = byId.get(id);
    if (version !== Infinity || !it || !live.faceNow.has(id)) continue;
    sendInput(live, it, { value: live.faceNow.get(id), latch: live.faceLatched.has(id) }, ctx);
  }
}

// Ce que l'état du programme (à sa version) dit de la face-avant. Une commande réglée depuis garde la valeur de la feuille.
// trails : ce qu'il a gardé des écritures des indicateurs tracés depuis son état précédent ; calls : ce que le diagramme fait
// faire aux éléments (obey, à appeler ensuite), dont les graphes qu'il efface. Rend les variables qui ont changé.
export function applyState(live, values, version, trails, ctx, calls = null) {
  const items = ctx.items();
  const byId = new Map(items.filter((it) => !it.decor).map((it) => [it.v.id, it]));
  const shown = ctx.els();
  const changed = new Set();
  const said = new Map();   // ce que valent à présent les variables que cet état a changées
  const dressed = new Set();
  for (const [id, wire] of Object.entries(values)) {
    const it = byId.get(id);
    if (!it) {
      // Ce qui n'est pas une variable de la face-avant : peut-être le réglage d'un élément, que le diagramme vient d'écrire.
      const key = noteProp(live, id, wire, items, ctx);
      if (key) dressed.add(key);
      continue;
    }
    if (it.control && live.faceMine.has(id) && !(version >= live.faceMine.get(id))) {
      live.faceLate.set(id, { version, wire });   // peut-être plus récent que le réglage, dont la réponse n'est pas encore là
      continue;
    }
    const value = fromWire(it.type, wire, ctx.fields);
    if (it.control) {
      live.faceNow.set(id, value);
      if (it.type === 'bool' && !value) live.faceLatched.delete(id);   // un bouton armé, lu, revient à faux
    } else {
      live.faceSeen.set(id, value);
      live.faceFresh.add(id);
    }
    changed.add(id);
    said.set(id, value);
    const e = shown ? shown.get(it.key) : null;
    if (e?.handle && !e.sources) e.handle.set(value, false);
  }
  // Des onglets suivent leur variable — ceux qui sont hors de la zone de la fenêtre aussi : ils peuvent y entrer.
  if (shown && said.size) followPages(ctx.drawn?.() || shown, said);
  else if (said.size) notePages(live, items, said);
  if (dressed.size) ctx.dressed?.([...dressed]);
  for (const [id, at, t] of wiped(calls)) {
    if (!live.faceTrails.has(id)) live.faceTrails.set(id, newTrail());
    wipeTrail(live.faceTrails.get(id), at, t);
    changed.add(id);
  }
  for (const [id, part] of Object.entries(trails && typeof trails === 'object' ? trails : {})) {
    if (!part || !Array.isArray(part.p)) continue;
    if (!live.faceTrails.has(id)) live.faceTrails.set(id, newTrail());
    if (feedTrail(live.faceTrails.get(id), Number(part.at) || 0, part.p, live.faceTraced[id] || 1024)) changed.add(id);
  }
  // Un graphe se redessine quand sa variable, ou l'une de celles qu'il trace avec elle, a changé ; et ce qui suit une valeur, avec elle.
  if (!shown || !changed.size) return changed;
  for (const e of shown.values()) {
    if (e.sources && e.sources.some((id) => changed.has(id))) e.handle.set(currentOf(live, e.it, ctx.fields), false);
  }
  followRules(live, changed, ctx);
  return changed;
}

// Le programme dit ce que vaut une propriété (« v2.max », « #d1.text ») : la feuille le garde, et l'élément visé est
// rhabillé s'il est montré. Rend la clé de cet élément ; rien si ce n'est pas le réglage d'un élément de cette
// face-avant, s'il n'a pas changé, ou si on dispose la feuille.
function noteProp(live, id, wire, items, ctx) {
  const name = propName(id);
  if (!name || !live.faceProps) return '';
  const it = items.find((x) => (name.element ? x.decor && x.item.id === name.element : !x.decor && x.v.id === name.variable));
  if (!it) return '';
  const value = propValue(wire);
  if (!live.faceProps.has(it.key)) live.faceProps.set(it.key, {});
  const written = live.faceProps.get(it.key);
  if (name.key in written && written[name.key] === value) return '';
  written[name.key] = value;
  if (ctx.editing?.()) return '';
  // Une fenêtre que cette page ne montre pas est rhabillée aussi : c'est d'après elle que la vraie s'ouvrira (windows.js).
  (ctx.els()?.get(it.key) || (isPopup(it.decor) ? ctx.drawn?.().get(it.key) : null))?.redress(liveItem(live, it, knownOf(live, items, ctx.fields)));
  ctx.wrote?.(it, name.key);
  return it.key;
}
