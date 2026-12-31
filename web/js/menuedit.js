// menuedit.js — les barres de menus, dans les deux éditeurs qui en posent : la face-avant d'un VI (face.js) et une vue
// web dessinée (designer.js). Ce que l'un et l'autre font d'une barre : la garder collée à son bord, désigner un menu,
// un article ou un séparateur, le trouver sous la souris, en ajouter, les changer, les déplacer, les retirer, et leur
// part de la fiche. Le dessin est dans sheet.js (« Une barre de menus »).
//
// Une barre dit ses menus (« menus » : un nom et un titre chacun) et chaque menu ses lignes (« items » : des articles,
// de même, et des séparateurs), dans l'ordre. Chaque nom ne sert qu'une fois dans la barre : c'est celui que reçoit sa
// variable. Ici, une entrée — un menu, un article, un séparateur — se désigne par son rang : « 2 » pour le troisième
// menu, « 2.0 » pour sa première ligne. La fiche en règle une à la fois ; tant que la barre est seule choisie, la
// feuille déroule le menu de cette entrée, et un clic y en choisit une autre.
//
// L'éditeur d'où l'on règle la barre (host) dit ce qui lui est propre :
//   prefix        le début des clés de sa fiche (« vi », « fa ») ;
//   picked        une Map : la clé d'une barre -> le rang de l'entrée que sa fiche règle ;
//   item(clé)     l'élément de la barre dans le modèle, tel qu'il est à présent ; rien, si ce n'en est pas une ;
//   change(fn)    un geste, qui s'annule : fn() change le modèle en place ;
//   room(élément) sa pièce (eachBarRoom, sheet.js), d'où elle se colle à son bord ; rien, là où elle n'en a pas ;
//   again()       redessine ce qui est choisi, et la fiche ;
//   stems         le début du nom d'un menu neuf et d'un article neuf, { menu, article }, quand ce n'est pas celui d'ici (STEMS).

import { h } from './util.js';
import { toast } from './dialogs.js';
import { field, textInput, select, remark, listTools } from './fields.js';
import { barGroup, barButton } from './bar.js';
import { isItemName } from './doc.js';
import { lostLead } from './popupedit.js';
import { MENU_LINES, menusOf, unfolds, menuTitle, dockOf, lyingDock, menuThickness, dockedRect, isDocked } from './sheet.js';

// ------------------------------------------------------------------------------------------------------------------
// Une barre collée à son bord
// ------------------------------------------------------------------------------------------------------------------

// Ce qui dit qu'on a déplacé une barre, ou changé sa longueur : sa place, sa longueur, son bord.
const placeTold = (item) => JSON.stringify(lyingDock(dockOf(item)) ? [item.x, item.y, item.w, item.dock] : [item.x, item.y, item.h, item.dock]);
// L'épaisseur qu'une barre dit : sa hauteur couchée, sa largeur debout.
export const thickOf = (item) => (lyingDock(dockOf(item)) ? item.h : item.w);

// Un geste laisse à leur bord les barres qui y étaient collées : quand leur pièce change — la fenêtre, un panneau, des
// onglets, leur barre de titre, leur bordure changent de taille ; une barre collée avant elles arrive, s'en va,
// épaissit —, elles en reprennent la longueur, et suivent le bord ; quand leurs lettres changent de taille, leur
// épaisseur d'office les suit ; quand elles changent de conteneur — glissées dans un panneau, sorties sur la fenêtre —,
// elles se collent au même bord de celui où elles arrivent. Celle que le geste déplace ou rallonge là où elle est n'est
// plus collée : elle garde ce qu'il lui donne.
// eachBar(visit) : appelle visit(barre, pièce, où) pour chaque barre du modèle tel qu'il est, dans l'ordre du dessin
// (eachBarRoom) — où : ce qui la tient et l'onglet où elle est, en un texte ; visit rend vrai si elle est collée.
// change() : le geste.
export function keepDocked(eachBar, change) {
  const stuck = new Map();
  eachBar((item, room, where) => {
    // Là où elle n'a pas de bord, une barre n'est pas collée ; elle le sera où elle en trouvera un.
    if (room && !isDocked(item, room)) return false;
    stuck.set(item, { told: placeTold(item), thick: thickOf(item), plain: thickOf(item) === menuThickness(item), where });
    return !!room;
  });
  change();
  if (!stuck.size) return;
  // Dans l'ordre du dessin : la pièce d'une barre dépend des barres d'avant elle, déjà remises à leur place.
  eachBar((item, room, where) => {
    if (!room) return false;
    const was = stuck.get(item);
    const rehomed = was && where !== was.where;
    if (!was || (!rehomed && placeTold(item) !== was.told)) return isDocked(item, room);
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
}

// Colle une barre à un bord de ce qui la tient : elle en prend toute la longueur. D'un bord à celui d'en face, elle
// garde l'épaisseur qu'on lui a donnée ; couchée puis debout, ou l'inverse, elle prend celle d'office. Là où elle n'a
// pas de bord, ce n'est que le sens où elle se couche et où ses menus se déroulent : elle reste à sa place, et garde sa
// longueur.
export function setDock(host, key, side) {
  host.change(() => {
    const item = host.item(key);
    if (!item) return;
    const was = dockOf(item);
    const thick = thickOf(item);
    const long = lyingDock(was) ? item.w : item.h;
    const own = thick > 0 && thick !== menuThickness(item, was) && lyingDock(was) === lyingDock(side);
    if (side === 'top') delete item.dock;
    else item.dock = side;
    delete item.w;
    delete item.h;
    if (own) item[lyingDock(side) ? 'h' : 'w'] = thick;
    const room = host.room(item);
    if (room) Object.assign(item, dockedRect(item, room));
    else Object.assign(item, lyingDock(side) ? { w: long || 320, h: own ? thick : menuThickness(item) } : { w: own ? thick : menuThickness(item), h: long || 320 });
  });
}

// ------------------------------------------------------------------------------------------------------------------
// Ses entrées
// ------------------------------------------------------------------------------------------------------------------

// Les entrées d'une barre, à plat, dans l'ordre. Chacune : { at (son rang, « 2.0 »), menu (celui de son menu), line
// (celui de sa ligne ; -1 : le menu lui-même), entry (ce que le modèle en dit) }.
export function entriesOf(item) {
  const out = [];
  menusOf(item).forEach((menu, k) => {
    out.push({ at: String(k), menu: k, line: -1, entry: menu });
    menu.items.forEach((a, j) => out.push({ at: `${k}.${j}`, menu: k, line: j, entry: a }));
  });
  return out;
}

// L'entrée que la fiche règle : celle qu'on a choisie, tant que la barre l'a ; sinon son premier menu. Rien : elle est
// vide.
export function shownEntryOf(picked, key, item) {
  const all = entriesOf(item);
  return all.find((x) => x.at === picked.get(key)) || all[0] || null;
}

// Choisit l'entrée que la fiche règle : la feuille déroule son menu.
export function showEntry(host, key, at) {
  if (host.picked.get(key) === at) return;
  host.picked.set(key, at);
  host.again();
}

// L'entrée d'une barre de menus sous un point de la fenêtre du navigateur : le rang d'un titre, ou d'une ligne de la
// liste déroulée ; rien : le point n'est sur aucune. Par les places, et non par la cible du geste : un titre, un
// article grisé ne reçoit pas la souris.
export function entryAt(box, x, y) {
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

// Les menus d'une barre qu'on vient de poser : de quoi voir ce qu'elle fait.
const STEMS = { menu: 'menu', article: 'article' };
export const firstMenus = ({ menu, article } = STEMS) => [{ id: menu + '1', title: 'Menu 1', items: [{ id: article + '1', title: 'Article 1' }] }];

// Une barre a-t-elle toutes les lignes que le cœur admet (kMaxMenuLines, src/view.cpp ; kMaxPanelMenus,
// src/model.cpp) ? Et ce qu'on en dit.
const menuFull = (list) => list.reduce((n, menu) => n + 1 + menu.items.length, 0) >= MENU_LINES;
const MENU_FULL = `Une barre de menus a ${MENU_LINES} lignes au plus : ses menus, leurs articles et leurs séparateurs.`;

// Les menus d'une barre tels qu'ils s'écrivent : un menu sans article n'a pas d'« items ».
function written(list) {
  for (const menu of list) {
    if (!menu.items.length) delete menu.items;
  }
  return list;
}

// Change les menus d'une barre, d'un geste qui s'annule. fn(list, now) reçoit une copie de ses menus (menusOf : ce que
// le cœur en garde) et l'entrée que la fiche règle, change la copie en place, et rend le rang de l'entrée à régler
// ensuite — rien : il n'y a rien à faire. Un geste qui ne change rien n'a pas lieu.
function editMenus(host, key, fn) {
  const item = host.item(key);
  if (!item) return;
  const list = menusOf(item).map((menu) => ({ ...menu, items: menu.items.map((a) => ({ ...a })) }));
  const next = fn(list, shownEntryOf(host.picked, key, item));
  if (next === undefined || JSON.stringify(written(list)) === JSON.stringify(written(menusOf(item)))) return;
  host.change(() => {
    const now = host.item(key);
    if (list.length) now.menus = list;
    else delete now.menus;
    host.picked.set(key, next);
  });
}

// Ajoute un menu, après celui qu'on règle, et le règle. Sans article, c'en est un lui-même : on le clique.
export function addMenu(host, key) {
  editMenus(host, key, (list, now) => {
    if (menuFull(list)) {
      toast(MENU_FULL, 'error');
      return undefined;
    }
    const { menu } = host.stems || STEMS;
    const id = freeEntry(list, menu);
    const k = now ? now.menu + 1 : list.length;
    list.splice(k, 0, { id, title: `Menu ${id.slice(menu.length)}`, items: [] });
    return String(k);
  });
}

// Ajoute un article — ou un séparateur — au menu qu'on règle : après la ligne qu'on règle, sinon à la fin. Et le règle.
export function addArticle(host, key, sep = false) {
  editMenus(host, key, (list, now) => {
    if (!now) return undefined;
    if (menuFull(list)) {
      toast(MENU_FULL, 'error');
      return undefined;
    }
    const rows = list[now.menu].items;
    const j = now.line < 0 ? rows.length : now.line + 1;
    const { article } = host.stems || STEMS;
    const id = sep ? '' : freeEntry(list, article);
    rows.splice(j, 0, sep ? { sep: true } : { id, title: `Article ${id.slice(article.length)}` });
    return `${now.menu}.${j}`;
  });
}

// Change l'entrée qu'on règle : son titre, son nom, son état, l'écran où elle mène, la fonction qu'elle appelle dans un projet
// textuel ({ title, id, dimmed, to, on }). Un nom qui ne convient pas est refusé, et dit pourquoi.
export function editEntry(host, key, patch) {
  const item = host.item(key);
  const now = item ? shownEntryOf(host.picked, key, item) : null;
  if (!now || now.entry.sep) return;
  if ('id' in patch) {
    const name = String(patch.id).trim();
    const taken = entriesOf(item).some((x) => x.at !== now.at && !x.entry.sep && x.entry.id === name);
    const problem = !isItemName(name)
      ? `Un nom ${now.line < 0 ? 'de menu' : 'd\'article'} : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire ».`
      : taken ? `Dans cette barre, un autre menu ou un autre article porte déjà le nom « ${name} ».` : '';
    if (problem) {
      toast(problem, 'error');
      host.again();   // le champ reprend le nom de l'entrée
      return;
    }
  }
  editMenus(host, key, (list, at) => {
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
    for (const k of ['to', 'on']) {
      if (!(k in patch)) continue;
      if (patch[k]) entry[k] = patch[k];
      else delete entry[k];
    }
    return at.at;
  });
}

// Déplace l'entrée qu'on règle d'un rang : un menu parmi les menus, une ligne dans son menu.
function moveEntry(host, key, by) {
  editMenus(host, key, (list, now) => {
    if (!now) return undefined;
    const rows = now.line < 0 ? list : list[now.menu].items;
    const k = now.line < 0 ? now.menu : now.line;
    if (k + by < 0 || k + by >= rows.length) return undefined;
    rows.splice(k + by, 0, ...rows.splice(k, 1));
    return now.line < 0 ? String(k + by) : `${now.menu}.${k + by}`;
  });
}

// Retire l'entrée qu'on règle : un menu, avec ses articles ; ou une ligne. La fiche règle ensuite sa voisine.
function removeEntry(host, key) {
  editMenus(host, key, (list, now) => {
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

// ------------------------------------------------------------------------------------------------------------------
// Sa fiche
// ------------------------------------------------------------------------------------------------------------------

// Les variables qui peuvent recevoir le nom d'un article de menu : un texte (comme le cœur : viewLinks, src/view.cpp).
export const saysArticle = (v) => v.type === 'string';

// L'entrée qu'on règle, dans la fiche d'une barre, et de quoi en ajouter, en déplacer et en retirer. said : ce qui
// dépend de l'éditeur — { sheet : ce qui déroule le menu (« Le canevas », « La feuille ») ; named : ce qu'il y a à dire
// du nom d'un article ; leads : là où il peut mener, [[écran ou fenêtre, ce qu'on en lit]], quand l'IHM le règle d'ici ;
// led : l'on choisit où il mène ; reacts(article) : ce qui y répond, dans un projet textuel }. Rend { fields, clicked } —
// clicked : le nom de l'article que cette entrée est (un article, ou un menu qui n'en a pas), ou ''.
export function entryFields(host, key, item, said) {
  const p = host.prefix;
  const all = entriesOf(item);
  const now = shownEntryOf(host.picked, key, item);
  const entry = now?.entry;
  const isMenu = !!now && now.line < 0;
  const named = !!now && !entry.sep;
  const clicked = named && (!isMenu || !unfolds(entry));
  const menus = all.filter((x) => x.line < 0).length;
  const articles = all.filter((x) => x.line >= 0 && !x.entry.sep).length;
  // Ses voisines : les menus de la barre, ou les lignes de son menu.
  const rows = !now ? [] : all.filter((x) => (isMenu ? x.line < 0 : x.menu === now.menu && x.line >= 0));
  const rank = now ? rows.findIndex((x) => x.at === now.at) : -1;
  const pad = '\u00a0\u00a0\u00a0\u00a0';
  const label = (x) => (x.line < 0 ? `${x.menu + 1}. ${menuTitle(x.entry)}` : pad + (x.entry.sep ? '———' : menuTitle(x.entry)));
  const to = named && typeof entry.to === 'string' ? entry.to : '';
  const leads = [['', '(nulle part)'], ...(said.leads || [])];
  if (!leads.some(([id]) => id === to)) leads.push([to, lostLead(to) || `« ${to} » (pas un écran de la vue)`]);
  const fields = [
    h('div', { class: 'insp-sub' }, 'Menus'),
    menus ? remark(p + '-menu-count', `${menus} menu${menus > 1 ? 's' : ''}, ${articles} article${articles > 1 ? 's' : ''}`,
      `${said.sheet} déroule le menu qu'on règle ici ; un clic sur un titre ou sur un article de la barre choisie le règle.`) : remark(p + '-menu-count', 'Aucun menu'),
    now ? field('Entrée', select(p + '-menu-at', now.at, all.map((x) => [x.at, label(x)]), (v) => showEntry(host, key, v)),
      'Le menu, l\'article ou le séparateur que règlent les champs qui suivent. Un menu sans article en est un lui-même : on le clique.') : null,
    named ? field('Titre', textInput(p + '-menu-title', entry.title ?? '', (v) => editEntry(host, key, { title: v })), isMenu ? 'Écrit dans la barre ; vide : son nom.' : 'Écrit dans le menu ; vide : son nom.') : null,
    named ? field('Nom', textInput(p + '-menu-id', entry.id, (v) => editEntry(host, key, { id: v })),
      clicked ? said.named : 'Son nom dans la barre, où chaque nom ne sert qu\'une fois, parmi les menus et leurs articles.') : null,
    named ? field('Grisé', select(p + '-menu-dimmed', entry.dimmed === true ? '1' : '0', [['1', 'Oui'], ['0', 'Non']], (v) => editEntry(host, key, { dimmed: v === '1' })),
      clicked ? 'Grisé, il se voit et ne se choisit pas.' : 'Grisé, ce menu ne se déroule pas.') : null,
    clicked && (said.led || to) ? field('Mène à', select(p + '-menu-to', to, leads, (v) => editEntry(host, key, { to: v })),
      `Choisi, il mène en plus à cet écran, ouvre cette fenêtre ou ferme la sienne${said.reacts ? '' : ', et la variable de la barre reçoit son nom comme pour tout article'}. Comme un bouton d'écran, il est grisé `
      + 'quand il ne mène nulle part : « L\'écran suivant », sur le dernier.') : null,
    clicked && said.reacts ? said.reacts(entry) : null,
    now && entry.sep ? remark(p + '-menu-sep', 'Un trait entre deux articles') : null,
    listTools(
      barGroup('Ajouter',
        barButton(p + '-menu-add', 'Menu', { icon: 'add', text: true, title: 'en ajouter un à la barre, après celui-ci', onclick: () => addMenu(host, key) }),
        barButton(p + '-menu-article', 'Article', { icon: 'add', text: true, off: !now, title: 'en ajouter un à ce menu', onclick: () => addArticle(host, key) }),
        barButton(p + '-menu-rule', 'Séparateur', { icon: 'add', text: true, off: !now, title: 'en ajouter un à ce menu', onclick: () => addArticle(host, key, true) })),
      barGroup('Déplacer',
        barButton(p + '-menu-first', 'Vers le début', { icon: isMenu ? 'left' : 'up', off: rank <= 0, title: 'cette entrée, d\'un rang', onclick: () => moveEntry(host, key, -1) }),
        barButton(p + '-menu-last', 'Vers la fin', { icon: isMenu ? 'right' : 'down', off: rank < 0 || rank === rows.length - 1, title: 'cette entrée, d\'un rang', onclick: () => moveEntry(host, key, 1) })),
      barGroup('Retirer', barButton(p + '-menu-del', 'Supprimer', {
        icon: 'trash', danger: true, off: !now, title: isMenu ? 'ce menu, et ses articles' : 'cette ligne du menu', onclick: () => removeEntry(host, key),
      }))),
  ];
  return { fields, clicked: clicked ? entry.id : '' };
}

// Le bord d'une barre, dans sa fiche. hint : ce qu'il y a à en dire là où elle est posée.
export function dockFields(host, key, item, hint) {
  const p = host.prefix;
  const room = host.room(item);
  const docked = !room || isDocked(item, room);
  return [
    field('Bord', select(p + '-dock', dockOf(item), [['top', 'En haut'], ['bottom', 'En bas'], ['left', 'À gauche'], ['right', 'À droite']], (v) => setDock(host, key, v)), hint),
    docked ? null : remark(p + '-undocked', 'Décollée de son bord', 'Elle garde la place et la taille qu\'on lui a données, et ne suit plus la taille de ce qui la tient.'),
    docked ? null : h('div', { class: 'insp-actions' }, h('button', { type: 'button', 'data-key': p + '-redock', onclick: () => setDock(host, key, dockOf(item)) }, 'La recoller à son bord')),
  ];
}
