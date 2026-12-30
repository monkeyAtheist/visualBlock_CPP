// popupedit.js — les fenêtres d'une IHM en plus de la sienne, dans l'éditeur : ce que le canevas d'une vue web (designer.js)
// et la face-avant d'un VI (face.js) en font de la même façon.
//
// Une fenêtre (« popup », sheet.js) est posée sur la planche : à côté de la fenêtre du programme, ou dessous. On y dépose des
// éléments comme dans un panneau. Sa place sur la planche (« x », « y ») n'est que pour l'éditeur ; celle où elle s'ouvre est
// « at ». Elle dépend d'une autre, ou d'aucune (« parent »). Ce module dit où en poser une de plus, ce qu'on lit dessous,
// de laquelle elle peut dépendre, ce qui l'ouvre ; il fait sa fiche ; et il fait défiler la planche sous ce qu'on y tire.
// Chaque page l'écrit dans son modèle à sa façon.

import { h, clamp } from './util.js';
import { field, textInput, select } from './fields.js';
import { GRID, POPUP_MAIN, POPUP_CLOSE, isPopup, opensPopup, parentsOf, popupTitle, popupFrame, rectOf } from './sheet.js';

// Les fenêtres d'un modèle, dans son ordre.
export const popupsOf = (items) => (Array.isArray(items) ? items : []).filter((item) => isPopup(item?.kind) && typeof item.id === 'string' && item.id);

// Comment une liste nomme une fenêtre : par son titre ; avec son ID, quand une autre a le même.
export function popupSaid(item, popups) {
  const title = popupTitle(item);
  const id = item.name || item.id;
  return id !== title && popups.some((x) => x !== item && popupTitle(x) === title) ? `${title} (${id})` : title;
}

// --- Celle dont une fenêtre dépend ---------------------------------------------------------------------------------------

// De quoi une fenêtre peut dépendre : [[ce que le modèle en garde, ce qu'on en lit]]. Ni d'elle-même, ni d'une fenêtre qui
// dépend déjà d'elle, ni d'une chaîne plus longue que le cœur n'en admet (parentsOf).
export function parentChoices(item, items) {
  const popups = popupsOf(items);
  const wanted = parentsOf(popups);
  const fits = (id) => {
    const then = parentsOf(popups.map((x) => (x === item ? { ...x, parent: id } : x)));
    return popups.every((x) => then.get(x.id) === (x === item ? id : wanted.get(x.id)));
  };
  return [['', 'Aucune'], [POPUP_MAIN, 'La fenêtre du programme'], ...popups.filter((x) => x !== item && fits(x.id)).map((x) => [x.id, `« ${popupSaid(x, popups)} »`])];
}

// Des fenêtres s'en vont (gone : leurs noms) : celles qui dépendaient d'elles dépendent à présent de ce dont elles
// dépendaient. À appeler avant de les retirer du modèle.
export function leavePopups(items, gone) {
  const parents = parentsOf(items);
  for (const item of popupsOf(items)) {
    if (gone.has(item.id) || !gone.has(parents.get(item.id))) continue;
    let up = parents.get(item.id);
    while (gone.has(up)) up = parents.get(up);
    if (up) item.parent = up;
    else delete item.parent;
  }
}

// --- Ce qui ouvre une fenêtre, ou la ferme -------------------------------------------------------------------------------

// Ce qui dit où il mène (« to ») dans un modèle : ses boutons d'écran, les menus sans article et les articles de ses barres.
export function eachLead(items, visit) {
  for (const item of Array.isArray(items) ? items : []) {
    if (!item || typeof item !== 'object') continue;
    if (item.kind === 'goto') visit(item);
    for (const menu of item.kind === 'menu' && Array.isArray(item.menus) ? item.menus : []) {
      if (!menu || typeof menu !== 'object') continue;
      visit(menu);
      for (const article of Array.isArray(menu.items) ? menu.items : []) if (article && typeof article === 'object') visit(article);
    }
  }
}

// Une fenêtre change de nom : celles qui en dépendent, et ce qui l'ouvre, la suivent.
export function renamePopup(items, was, name) {
  for (const item of popupsOf(items)) if (item.parent === was) item.parent = name;
  eachLead(items, (lead) => {
    if (lead.to === '#' + was) lead.to = '#' + name;
  });
}

// Ce qu'un bouton, un article de menu peut faire des fenêtres : [[ce que le modèle en garde, ce qu'on en lit]].
export function popupLeads(items) {
  const popups = popupsOf(items);
  return [...popups.map((x) => ['#' + x.id, `Ouvrir « ${popupSaid(x, popups)} »`]), [POPUP_CLOSE, 'Fermer sa fenêtre']];
}
// Ce qu'ouvre un bouton de fenêtre neuf : la première que rien n'ouvre encore, sinon la première ; rien, sans fenêtre.
export function leadToFirst(items) {
  const popups = popupsOf(items);
  const led = new Set();
  eachLead(items, (lead) => led.add(lead.to));
  const next = popups.find((x) => !x.shown && !led.has('#' + x.id)) || popups[0];
  return next ? '#' + next.id : '';
}
// Ce qu'une liste dit d'une fenêtre visée que l'IHM n'a pas.
export const lostLead = (to) => (opensPopup(to) ? `Ouvrir « ${to.slice(1)} » (absente)` : '');

// --- La planche ----------------------------------------------------------------------------------------------------------

// Ce qu'on laisse entre deux fenêtres de la planche : à côté, et dessous, où l'on lit ce qu'est celle du dessus.
const BESIDE = 40;
const BELOW = 50;

// Où poser une fenêtre de cette taille ({ wide, tall }) : la place libre la plus haute, puis la plus à gauche, depuis « top »,
// sans dépasser « across ». taken : les rectangles de ce qui est déjà sur la planche. À la grille.
export function boardSpot({ wide, tall }, taken, { left = 0, top = 0, across = 0 } = {}) {
  const up = (v) => Math.ceil(v / GRID) * GRID;
  const from = (start, ends) => [...new Set([up(start), ...ends.map(up)])].filter((v) => v >= start).sort((a, b) => a - b);
  const xs = from(left, taken.map((r) => r.x + r.w + BESIDE));
  const ys = from(top, taken.map((r) => r.y + r.h + BELOW));
  const free = (x, y) => !taken.some((r) => x < r.x + r.w + BESIDE && x + wide + BESIDE > r.x && y < r.y + r.h + BELOW && y + tall + BELOW > r.y);
  for (const y of ys) {
    for (const x of xs) {
      if ((x === xs[0] || x + wide <= left + across) && free(x, y)) return { x, y };
    }
  }
  return { x: xs[0], y: ys[ys.length - 1] };   // sous tout le reste : toujours libre
}

// Donne sa place à une fenêtre neuve. drop(taille) : le coin où elle tombe, quand on la lâche sur la planche ; over : la
// fenêtre qui est dessous, son intérieur sur la planche et son nom ({ key, x, y, w, h }), dont elle dépend alors, et où elle
// s'ouvrira là. Sans eux, et sur une autre, elle va à une place libre : la planche les montre l'une à côté de l'autre, pour
// qu'on les dispose toutes. taken, room : boardSpot.
export function placePopup(item, { drop = null, over = null, taken, room }) {
  const size = popupFrame(item);
  const spot = drop ? drop({ w: size.wide, h: size.tall }) : null;
  if (over && spot) {
    item.parent = over.key;
    const within = (k, side, own) => clamp(Math.round((spot[k] - over[k]) / GRID) * GRID, 0, Math.max(0, Math.floor((over[side] - own) / GRID) * GRID));
    item.at = [within('x', 'w', size.wide), within('y', 'h', size.tall)];
  }
  Object.assign(item, spot && !over ? spot : boardSpot(size, taken, room));
}
// Ce qu'on dit alors de celle qu'on a lâchée sur une autre.
export const saysHeld = (item, over, items) => `« ${popupTitle(item)} » dépend de ${over.key === POPUP_MAIN ? 'la fenêtre du programme'
  : `« ${popupTitle(popupsOf(items).find((x) => x.id === over.key))} »`} : elle s'y ouvrira là où vous l'avez lâchée. Ici, elle se dessine à part.`;

// La fenêtre du programme change de taille (was, now : { x, y, w, h }) : ce qui était dessous le reste, et ce qui était à
// droite, à la même distance d'elle.
export function shiftPopups(items, was, now) {
  for (const item of popupsOf(items)) {
    const [x, y] = [Number(item.x) || 0, Number(item.y) || 0];
    if (x >= was.x + was.w) item.x = Math.max(0, x + now.x + now.w - was.x - was.w);
    if (y >= was.y + was.h) item.y = Math.max(0, y + now.y + now.h - was.y - was.h);
  }
}

// La taille que le modèle garde d'une fenêtre dont la boîte a celle-ci ({ w, h }), à la grille : celle de son contenu.
const LEAST = { w: 80, h: 40 };
export function contentOf(item, box) {
  const { edge, title } = popupFrame(item);
  const inner = { w: box.w - 2 * edge, h: box.h - title - 2 * edge };
  return Object.fromEntries(Object.entries(inner).map(([k, v]) => [k, clamp(Math.round(v / GRID) * GRID, LEAST[k], 10000)]));
}

// Ce qu'on lit sous une fenêtre de la planche, en deux lignes : son titre et la taille de son contenu ; où elle s'affiche.
export function popupCaption(item, items, size = popupFrame(item)) {
  const popups = popupsOf(items);
  const up = parentsOf(popups).get(item.id);
  const holder = popups.find((x) => x.id === up);
  const where = up === POPUP_MAIN ? 'Dans la fenêtre du programme' : holder ? `Dans « ${popupTitle(holder)} »` : 'À part';
  return [`${popupTitle(item)}, ${size.w} × ${size.h}`, [where, item.modal ? 'modale' : '', item.shown ? 'ouverte au départ' : ''].filter(Boolean).join(', ')];
}

// De même pour toutes, chacune sous la sienne. boxOf(fenêtre) : sa boîte sur la planche, ou rien ; front : le nom de la
// fenêtre courante ; zoom : l'échelle de la planche ; size : la taille de celles qu'on tire, par leur nom (popupFrame).
export const popupCaptions = (items, { boxOf, front = '', zoom = 1, size = {} }) => popupsOf(items).filter(boxOf).map((item) => {
  const r = rectOf(boxOf(item));
  return h('div', { class: 'vd-caption' + (item.id === front ? ' on' : ''), dataset: { popup: item.id },
    style: { left: r.x * zoom + 'px', top: (r.y + r.h) * zoom + 'px', maxWidth: Math.max(180, r.w * zoom + 32) + 'px' } },
  popupCaption(item, items, size[item.id]).map((line) => h('div', {}, line)));
});

// Les onglets des fenêtres, au-dessus de la planche : celle du programme (main : ce qu'on en lit), puis les autres ; un clic y
// passe (go(nom), '' pour celle du programme). add : de quoi en ajouter une, ou rien.
export function popupTabs(popups, { front = '', main = 'Programme', go, add = null }) {
  const tab = (id, title, hint) => h('button', {
    type: 'button', class: 'vd-screen vd-popup' + (id === front ? ' on' : ''), role: 'tab', 'aria-selected': String(id === front), dataset: { key: 'vd-popup', popup: id }, title: hint, onclick: () => go(id),
  }, title);
  return [
    ...(popups.length ? [h('span', { class: 'vd-strip-name' }, 'Fenêtres'), tab('', main, main === 'Programme' ? 'La fenêtre du programme : un clic y passe' : 'Ce qui n\'est dans aucune fenêtre : un clic y passe'),
      ...popups.map((x) => tab(x.id, popupSaid(x, popups), `La fenêtre « ${x.name || x.id} » : un clic la choisit, et l'amène sous les yeux`))] : []),
    ...(add ? [h('button', {
      type: 'button', class: 'vd-screen vd-screen-add', dataset: { key: 'vd-popup-add' }, 'aria-label': 'Ajouter une fenêtre',
      title: 'Ajouter une fenêtre : elle s\'ouvre et se ferme pendant que le programme tourne', onclick: () => add(),
    }, popups.length ? '+' : '+ Fenêtre')] : []),
  ];
}
// Marque celui de la fenêtre courante, et ce qu'on lit sous elle.
export function markFront(nodes, front) {
  for (const node of nodes) {
    node.classList.toggle('on', node.dataset.popup === front);
    if (node.role === 'tab') node.setAttribute('aria-selected', String(node.dataset.popup === front));
  }
}

// Pendant qu'on tire quelque chose sur la planche (scroller : ce qui défile) : elle défile quand le pointeur reste à son
// bord, et le geste se refait là où l'on est — again(son dernier mouvement) —, que ce soit de là ou de la molette. Rend
// { note(mouvement), stop() }.
const NEAR = 22;      // à cette distance du bord, en pixels
const WAIT_MS = 250;  // depuis ce temps : un geste qui ne fait que passer ne fait rien défiler
export function scrollAtEdges(scroller, again) {
  let last = null;
  let since = 0;
  const pull = (v, low, high) => clamp(v < low + NEAR ? v - low - NEAR : v > high - NEAR ? v - high + NEAR : 0, -NEAR, NEAR);
  const timer = setInterval(() => {
    if (!last) return;
    const r = scroller.getBoundingClientRect();
    const [dx, dy] = [pull(last.clientX, r.left, r.left + scroller.clientWidth), pull(last.clientY, r.top, r.top + scroller.clientHeight)];
    if (!dx && !dy) since = 0;
    else if (!since) since = performance.now();
    else if (performance.now() - since >= WAIT_MS) scroller.scrollBy(dx, dy);
  }, 30);
  const moved = () => last && again(last);
  scroller.addEventListener('scroll', moved);
  return {
    note: (e) => { last = e; },
    stop: () => {
      clearInterval(timer);
      scroller.removeEventListener('scroll', moved);
    },
  };
}

// --- Sa fiche ------------------------------------------------------------------------------------------------------------

// Ce qu'une fenêtre règle, dans sa fiche : dont elle dépend, comment elle s'ouvre, ce que l'utilisateur peut en faire.
// said : { items (ceux du modèle), set(retouche) (une valeur vide retire le réglage), prefix (celui des clés de ses champs),
// again() (la refaire), room(nom) (la place qu'il y a dans la fenêtre dont elle dépend, { w, h }), desk (une fenêtre à part
// y est une fenêtre de bureau : tout s'y règle), opens (ce qui l'ouvre, en un mot) }.
export function popupFields(item, { items, set, prefix, again, room, desk = false, opens }) {
  const up = parentsOf(popupsOf(items)).get(item.id) || '';
  const frame = popupFrame(item);
  const at = Array.isArray(item.at) && item.at.length === 2 && item.at.every(Number.isFinite) ? item.at : null;
  const flag = (key, label, on, choices, hint) => field(label, select(`${prefix}-${key}`, item[key] === on ? 'x' : '', [['', choices[0]], ['x', choices[1]]], (v) => set({ [key]: v ? on : null })), hint);
  // Sa place, quand on veut la dire : d'abord celle qu'elle a au centre de celle dont elle dépend.
  const middle = () => {
    const inside = up ? room(up) : null;
    return inside ? [Math.max(0, Math.round((inside.w - frame.wide) / 2)), Math.max(0, Math.round((inside.h - frame.tall) / 2))] : [100, 100];
  };
  const edge = (k, label, hint) => field(label, textInput(`${prefix}-at-${k}`, String(at[k]), (v) => {
    const n = Number(String(v).replace(',', '.'));
    if (v.trim() !== '' && Number.isFinite(n)) set({ at: at.map((old, j) => (j === k ? clamp(Math.round(n), 0, 100000) : old)) });
    else again();   // pas un nombre : le champ reprend ce qu'il montrait
  }), hint);
  // Une vraie fenêtre d'un navigateur a sa croix, se déplace et se redimensionne : le système en décide.
  const free = !up && !desk;
  const kept = (key, on) => !free || item[key] === on;
  return [
    h('div', { class: 'insp-sub', 'data-key': `${prefix}-popup` }, 'Comportement'),
    field('Dépend de', select(`${prefix}-parent`, up, parentChoices(item, items), (v) => set({ parent: v })),
      'La fenêtre où elle s\'affiche. Elle ne sort pas de celle dont elle dépend, et se ferme avec elle. Aucune : c\'est une vraie fenêtre, à part, qui a sa place dans la barre des tâches. '
      + 'Une fenêtre peut dépendre d\'une autre qui dépend elle-même d\'une troisième.'),
    flag('shown', 'Au départ', true, ['Fermée', 'Ouverte'], `Ouverte avec le programme, ou plus tard : par ${opens}. Rouverte, elle revient là où l'utilisateur l'avait laissée.`),
    field('Place', select(`${prefix}-at`, at ? 'x' : '', [['', 'Au centre'], ['x', 'À une place']], (v) => set({ at: v ? middle() : null })),
      up ? 'Où elle s\'ouvre, dans celle dont elle dépend. Sa place sur la planche n\'en dit rien : elle n\'est que pour l\'éditeur.'
        : 'Où elle s\'ouvre, à l\'écran. Sa place sur la planche n\'en dit rien : elle n\'est que pour l\'éditeur.'),
    at ? h('div', { class: 'insp-sides' }, edge(0, 'Gauche', up ? 'Son bord gauche, en pixels, compté du bord de l\'intérieur de celle dont elle dépend.' : 'Son bord gauche, en pixels, compté du bord de l\'écran.'),
      edge(1, 'Haut', 'Son bord haut.')) : null,
    flag('modal', 'Modale', true, ['Non', 'Oui'], 'Tant qu\'une fenêtre modale est ouverte, les autres fenêtres du programme ne répondent plus : il faut d\'abord la fermer.'),
    kept('closable', false) ? flag('closable', 'Croix', false, ['Ferme la fenêtre', 'Sans croix'], `Sans croix, elle ne se ferme que par ${opens}.`) : null,
    kept('movable', false) ? flag('movable', 'Position', false, ['Libre', 'Fixe'], 'Libre : l\'utilisateur la déplace par son titre.') : null,
    kept('resizable', false) ? flag('resizable', 'Taille', false, ['Réglable', 'Fixe'], 'Réglable : l\'utilisateur change sa taille par ses bords.') : null,
    kept('top', true) ? flag('top', 'Premier plan', true, ['Comme les autres', 'Toujours devant'], up ? 'Toujours devant : elle reste au-dessus des autres fenêtres de celle dont elle dépend.'
      : 'Toujours devant : elle reste visible quand on en clique une autre.') : null,
  ];
}
