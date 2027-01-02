// elementfields.js — les réglages qu'une forme d'élément a en plus des autres : l'échelle d'un cadran, d'une barre, d'un
// réservoir, d'un bouton rotatif — son sens, ses graduations, ses zones de couleur, son repère —, la couleur d'un élément,
// le contour d'un voyant ; les colonnes d'un tableur, et ce qu'on y fait des lignes ; les branches d'un arbre, ou la
// variable qui les donne (treeedit.js) ; le petit dossier d'un champ, le dossier d'où part un explorateur, ce qu'on y choisit ; la
// page d'un cadre web.
// Et ceux que tous les éléments ont : leur état (grisé, invisible) et leur apparence — la police, la taille, la graisse et
// la couleur des lettres, le fond, la bordure —, pour un élément comme pour plusieurs éléments choisis (lookFields) ; ce que
// dessinent un trait, une forme, un cadre (drawnFields).
//
// Les deux fiches d'un élément s'en servent : celle d'un élément de face-avant (face.js) et celle d'un élément de vue
// (designer.js). Ce qu'une forme règle, le nom d'un réglage, ce qu'il dit et ce qu'il vaut d'office viennent de la table
// des éléments (resources/ihm.elements.json, que l'outil sert à /api/elements) : elle est lue une fois, au démarrage.

import { h, s, clamp } from './util.js';
import { api } from './api.js';
import { isTextProject, shownProject } from './store.js';
import { field, fieldGroup, gallery, select, textInput, remark, listTools } from './fields.js';
import { barGroup, barButton } from './bar.js';
import { toast } from './dialogs.js';
import { rangeOf, partOf, numberOf, colorOf, zonesOf, fontOf, FONTS, FAMILIES, designOf, designClasses, NEW_DESIGN } from './scale.js';
import { scaleShown, isUpright } from './elements.js';
import { tableKind, columnsOf, columnSettings, gridWidth } from './table.js';
import { SEPARATOR } from './tree.js';
import { branchFields } from './treeedit.js';
import { setCodeTable, codeStem } from './codeui.js';
import { splitType, isFloatBase, typeClass } from './types.js';
import { wishOf, kindsOf } from './files.js';
import { decorSign, figureOf, turnOf, turns, reliefOf, turnedLine } from './decor.js';
import { patternsText } from './paths.js';

let table = null;

// Lit la table. Sans elle, une fiche n'a pas ces réglages-ci : le reste de l'éditeur marche.
export async function loadElementTable() {
  try {
    table = await api.elements();
    setCodeTable(table.code);
  } catch (e) {
    console.warn('La table des éléments ne se lit pas : ' + (e?.message || e));
  }
  return table;
}

// Ce qu'on lit d'un réglage, d'un événement : dans un projet textuel, sans diagramme ni variable, ce que la table en dit pour le code.
const textual = () => isTextProject(shownProject());
const hintOf = (key) => (textual() && table.code?.hints?.[key]) || table.keys[key]?.hint || '';

// Ce qu'un élément annonce, et ce qui y répond — un VI de rappel (callbacks.js), une fonction d'un projet textuel (codesheet.js) : le nom
// de l'événement, ce qu'il dit.
export const elementEvent = (key) => {
  const event = table?.events?.[key];
  return event ? { ...event, hint: (textual() && table.code?.hints?.[key]) || event.hint } : { name: 'Au changement', hint: '' };
};
// Un élément de cette sorte prend-il le clavier sans être une commande — une liste, un graphe, un tableur, un panneau ?
export const takesKeyboard = (kind) => (table?.forms?.[kind] || table?.decors?.[kind])?.focus === true;

// Ce qu'un élément de cette sorte prend en naissant, s'il en a une : la famille de design des éléments neufs.
export const bornWith = (kind) => ((table?.forms?.[kind] || table?.decors?.[kind])?.keys?.includes('design') ? { design: NEW_DESIGN } : {});

// Une forme a-t-elle ce réglage ? Vrai tant qu'on ne sait pas.
export const formHas = (style, key) => !table?.forms?.[style] || (table.forms[style].keys || []).includes(key);

// Ce qu'un réglage vaut d'office pour une forme : ce que dit la forme, sinon ce que dit le réglage.
const defaultOf = (style, key) => table.forms[style]?.defaults?.[key] ?? table.keys[key]?.default;

// Les réglages que ce module pose dans une fiche, dans l'ordre où elle les montre.
const EXTRA = ['dir', 'lid', 'dial', 'seconds', 'date', 'numerals', 'places', 'zeros', 'ghost', 'fit', 'sharp', 'color', 'shape', 'readout', 'scale', 'ticks', 'mark', 'zones', 'paint', 'cols', 'head', 'rowNums', 'stripes', 'addRows', 'follow',
  'nodes', 'unfolded', 'browse', 'root', 'above', 'pick', 'files', 'details', 'url'];

// Un élément qui montre ou règle une variable globale du projet : ce que cela change, dans sa fiche.
export const globalRemark = (key, v, control) => remark(key, v.const ? 'Constante du projet' : 'Variable globale du projet',
  v.const ? 'La fenêtre la montre, rien ne la change.' : control ? 'La fenêtre la règle, et tous les VI du projet lisent ce qu\'elle a réglé.' : 'La fenêtre montre ce que les VI du projet y écrivent.');

// Des onglets, dans leur fiche : de quoi en ajouter, déplacer celui qu'on règle — le k-ième de count —, le retirer.
// act : { add(), move(±1), remove() }.
export const tabTools = (prefix, k, count, act) => listTools(
  barGroup('Ajouter', barButton(prefix + '-pages-add', 'Ajouter un onglet', { icon: 'add', onclick: act.add })),
  barGroup('Déplacer',
    barButton(prefix + '-pages-first', 'Vers le début', { icon: 'up', off: k <= 0, title: 'cet onglet, d\'un rang', onclick: () => act.move(-1) }),
    barButton(prefix + '-pages-last', 'Vers la fin', { icon: 'down', off: k < 0 || k === count - 1, title: 'cet onglet, d\'un rang', onclick: () => act.move(1) })),
  barGroup('Retirer', barButton(prefix + '-pages-del', 'Supprimer', {
    icon: 'trash', danger: true, off: count < 2, title: count < 2 ? 'des onglets en ont au moins un' : 'cet onglet, et ce qui est posé sur lui', onclick: act.remove,
  })));

// La place et la taille d'un élément, au pixel. item : ses réglages ; now : ce que mesure sa boîte, { x, y, w, h } ; where :
// d'où se compte sa place ; tall : sa hauteur se règle ; fixed : celle de ses deux dimensions que son dessin impose, « w »
// ou « h » (un trait : drawnSize, decor.js), et l'autre est sa longueur ; low : la plus petite largeur, la plus petite
// hauteur ; what : ce que mesure sa taille, pour ce qui n'a pas de place à régler : une fenêtre, dont la taille est toujours
// dite ; turns : il se tourne (decor.js), et sa place, celle de sa boîte droite, peut alors dépasser le bord. Un élément que la
// feuille range d'elle-même prend place où il est dès qu'on en règle un bord.
export function placeFields(item, now, { set, prefix, again, where, tall = true, fixed = '', low = [10, 10], what = '', turns = false }) {
  const placed = Number.isFinite(item?.x);
  const least = turns && item?.angle ? -100000 : 0;
  const whole = (k, label, hint, shown, min, max, patchOf) => field(label, textInput(`${prefix}-${k}`, shown, (v) => {
    const n = Number(String(v).replace(',', '.'));
    if (v.trim() !== '' && Number.isFinite(n)) set(patchOf(clamp(Math.round(n), min, max)));
    else if (v.trim() === '' && (k === 'w' || k === 'h')) set({ [k]: null });
    else again();   // pas un nombre : le champ reprend ce qu'il montrait
  }), hint);
  const edge = (k, label, hint) => whole(k, label, hint, String((placed ? item[k] : now[k]) ?? 0), least, 100000, (n) => (placed ? { [k]: n } : { x: now.x, y: now.y, [k]: n }));
  const side = (k, label, hint, min) => whole(k, label, hint, item?.[k] > 0 ? String(item[k]) : what ? String(now[k]) : '', min, 10000, (n) => ({ [k]: n }));
  const long = (k, min) => side(k, 'Longueur', `D'un bout à l'autre ; vide : sa longueur d'office (${now[k]} à présent).`, min);
  return [
    h('div', { class: 'insp-sub', 'data-key': `${prefix}-place` }, what || 'Position et taille'),
    what ? null : h('div', { class: 'insp-sides' }, edge('x', 'Gauche', `Son bord gauche, en pixels, compté ${where}.`), edge('y', 'Haut', 'Son bord haut.')),
    fixed ? (fixed === 'h' ? long('w', low[0]) : long('h', low[1]))
      : h('div', { class: 'insp-sides' }, side('w', 'Largeur', `Vide : sa largeur d'office (${now.w} à présent).`, low[0]),
        tall ? side('h', 'Hauteur', `Vide : ${what ? 'sa hauteur d\'office' : 'celle de son contenu'} (${now.h} à présent).`, low[1]) : null),
    turns && table ? field(table.keys.angle.name, numberControl(`${prefix}-angle`, item?.angle ? String(item.angle) : '', (n) => set({ angle: Math.round(((n || 0) % 360) * 100) / 100 || null }), again),
      `${table.keys.angle.hint} La poignée ronde de l'élément le tourne aussi ; avec Maj, au degré près.`) : null,
  ];
}

// Ce que plusieurs éléments choisis n'ont pas en commun : la fiche le dit, et ne le change que si on choisit autre chose.
const MIXED = '(différents)';

// Une couleur écrite, sur six chiffres : ce que demande la palette du navigateur.
const sixDigits = (c) => (c.length === 4 ? '#' + [...c.slice(1)].map((x) => x + x).join('') : c).toLowerCase();

// Le choix d'une couleur : celles qui ont un nom, ou « Autre… », qui ouvre un champ où l'écrire (« #c00000 ») et, à côté,
// la palette du navigateur. first : le nom de ce qu'on a sans rien choisir, ou rien si une couleur est due ; same : la
// couleur nommée qui est celle d'office (le vert d'un voyant) — elle n'a pas deux lignes. onPick(couleur) : '' pour celle
// d'office. mixed : plusieurs éléments sont choisis, et n'ont pas la même.
export function colorControl(key, now, first, onPick, again, same = '', mixed = false) {
  const named = table.colors.filter(([id]) => id !== same);
  const shown = mixed || now === same ? '' : now;
  const custom = !!shown && !named.some(([id]) => id === shown);
  const choices = [...(mixed ? [['~', MIXED]] : []), ...(first ? [['', first]] : []), ...named, ['#', 'Autre…']];
  const pick = select(key, mixed ? '~' : custom ? '#' : shown, choices, (v) => {
    if (v !== '~') onPick(v === '#' ? '#808080' : v);
  });
  if (!custom) return pick;
  return h('span', { class: 'insp-color broad' }, pick, textInput(key + '-hex', shown, (v) => {
    const c = v.trim();
    if (c.startsWith('#') && colorOf(c)) onPick(c);
    else {
      toast('Une couleur s\'écrit « #c00000 », ou « #c00 ».', 'error');
      again();
    }
  }), h('input', {
    type: 'color', class: 'insp-swatch', 'data-key': key + '-pick', value: sixDigits(shown), title: 'Choisir la couleur dans une palette', 'aria-label': 'Choisir la couleur dans une palette',
    onchange: (e) => onPick(e.target.value),
  }));
}

// Un nombre saisi : vide, il retire le réglage ; ce qui n'en est pas un est refusé, et le champ reprend ce qu'il montrait.
export function numberControl(key, now, onPick, again, whole = null) {
  return textInput(key, now ?? '', (v) => {
    const n = Number(String(v).replace(',', '.'));
    if (v.trim() === '') onPick(null);
    else if (!Number.isFinite(n)) again();
    else onPick(whole ? clamp(Math.round(n), whole[0], whole[1]) : n);
  });
}

// Un jeu de couleurs tout fait de la table (« sets » : [[nom, titre, [[part de l'échelle, couleur], …]], …]), à l'échelle
// d'un élément : les zones qu'il lui donne.
const zonesFrom = (parts, range) => parts.map(([at, color]) => ({ from: Number((range.from + at * (range.to - range.from)).toPrecision(6)), color }));
// Celui dont viennent les zones d'un élément, ou rien : elles sont à lui.
function setOf(props) {
  const range = rangeOf(props);
  const zones = Array.isArray(props?.zones) ? props.zones : [];
  if (range.flat || !zones.length) return '';
  return (table?.keys.zones.sets || []).find(([, , parts]) => {
    const own = zonesFrom(parts, range);
    return own.length === zones.length && own.every((z, k) => z.color === zones[k]?.color && z.from === numberOf(zones[k]?.from));
  })?.[0] || '';
}
// Une retouche qui change les bornes d'un élément emporte son jeu de couleurs : il reste réparti sur l'échelle nouvelle. Des
// zones que l'utilisateur a réglées lui-même gardent leurs valeurs.
export function withZones(props, patch) {
  if (!('min' in patch || 'max' in patch) || 'zones' in patch) return patch;
  const set = setOf(props);
  const range = rangeOf({ ...props, ...patch });
  return set && !range.flat ? { ...patch, zones: zonesFrom(table.keys.zones.sets.find(([id]) => id === set)[2], range) } : patch;
}

// Une bande de couleurs, pour un choix par images : [[part, couleur], …], côte à côte ou fondues ; rien : une bande vide.
const strip = (parts, blend = false) => {
  const node = h('span', { class: 'insp-strip' });
  const stops = parts.map(([at, color], k) => `${color} ${at * 100}%` + (blend ? '' : ` ${(parts[k + 1]?.[0] ?? 1) * 100}%`));
  if (stops.length) node.style.setProperty('--strip', `linear-gradient(to right, ${stops.join(', ')}${stops.length > 1 ? '' : ', ' + parts[0][1]})`);
  return node;
};
// Un élément qu'on dresse, qu'on couche : sa longueur le suit, si on l'a réglée, et l'épaisseur d'une barre aussi — couchée,
// sa hauteur sans son libellé ni ses graduations ; debout, ce que sa largeur a de plus que ce qui l'entoure (style.css, « La
// hauteur réglée »).
function turned(it) {
  const { w = null, h: tall = null } = it.item || {};
  const around = (it.props.hideLabel ? 0 : 20) + (scaleShown(it.style, it.props) ? 17 : 0);
  const thick = (n, by) => (it.style === 'bar' && n > 0 ? Math.max(20, n + by) : null);
  return isUpright(it.style, it.props) ? { w: tall > 0 ? tall : null, h: thick(w, around - 66) } : { w: thick(tall, 66 - around), h: w > 0 ? w : null };
}
// Les petits dessins des autres choix par images : le couvercle d'un réservoir.
const LIDS = {
  open: () => s('svg', { width: 22, height: 20, 'stroke-width': 1.6 }, s('path', { d: 'M4 5V17.5H18V5' })),
  flat: () => s('svg', { width: 22, height: 20, 'stroke-width': 1.6 }, s('path', { d: 'M4 6V17.5H18V6M2.5 6H19.5M8.5 5V2.8H13.5V5' })),
  dome: () => s('svg', { width: 22, height: 20, 'stroke-width': 1.6 }, s('path', { d: 'M4 8V17.5H18V8ZM4 8C4 1.6 18 1.6 18 8' })),
};

// … comment une horloge dit l'heure : des aiguilles, des chiffres, des segments.
const DIALS = {
  hands: () => s('svg', { width: 22, height: 20, 'stroke-width': 1.6 }, s('circle', { cx: 11, cy: 10, r: 8 }), s('path', { d: 'M11 5V10H15' })),
  digits: () => s('svg', { width: 32, height: 20 }, s('text', { x: 16, y: 14, 'text-anchor': 'middle', 'font-size': 11, 'font-weight': 700, fill: 'currentColor', stroke: 'none' }, '12:30')),
  seven: () => s('svg', { width: 22, height: 20, 'stroke-width': 2 }, s('path', { d: 'M5 4V9M5 11V16M10 3H15M16 4V9M10 10H15M9 11V16M10 17H15' })),
};
// … et comment une image tient dans son cadre : entière, plus grande que lui, étirée, à sa taille.
const FITS = {
  whole: () => [s('rect', { x: 7, y: 3.5, width: 8, height: 13, fill: 'currentColor', 'fill-opacity': 0.4, stroke: 'none' })],
  cover: () => [s('rect', { x: 1.5, y: 0.5, width: 19, height: 19, fill: 'currentColor', 'fill-opacity': 0.4, stroke: 'none' })],
  stretch: () => [s('rect', { x: 1.5, y: 3.5, width: 19, height: 13, fill: 'currentColor', 'fill-opacity': 0.2, stroke: 'none' }), s('path', { d: 'M5 10H17M7.5 7.5L5 10L7.5 12.5M14.5 7.5L17 10L14.5 12.5' })],
  real: () => [s('rect', { x: 8.5, y: 7.5, width: 5, height: 5, fill: 'currentColor', 'fill-opacity': 0.4, stroke: 'none' })],
};
const fitting = (k) => s('svg', { width: 22, height: 20, 'stroke-width': 1.4 }, FITS[k](), s('rect', { x: 1.5, y: 3.5, width: 19, height: 13 }));

// Les zones de couleur d'une échelle : un jeu tout fait, d'un clic ; une ligne par zone — où elle commence, sa couleur — et
// de quoi en ajouter une. Chaque geste part de ce qu'elles sont alors, et non de ce que la fiche montrait : elle ne se redessine
// pas tant que la souris y tient un bouton (held.js), et le seuil qu'on vient de taper compte pour le clic qui suit.
function zonesField(it, prefix, set, again) {
  const info = table.keys.zones;
  const range = rangeOf(it.props);
  let zones = (Array.isArray(it.props.zones) ? it.props.zones : []).filter((z) => z && typeof z === 'object')
    .map((z) => ({ from: numberOf(z.from) ?? range.from, color: typeof z.color === 'string' && colorOf(z.color) ? z.color : 'red' }));
  const write = (next) => {
    zones = next;
    set({ zones: next.length ? next.map((z) => ({ ...z })).sort((a, b) => a.from - b.from) : null });
  };
  const patch = (z, change) => {
    Object.assign(z, change);
    write(zones);
  };
  const rows = zones.map((z, k) => h('div', { class: 'insp-zone' },
    numberControl(`${prefix}-zone-from-${k}`, String(z.from), (n) => (n === null ? again() : patch(z, { from: n })), again),
    colorControl(`${prefix}-zone-color-${k}`, z.color, '', (c) => patch(z, { color: c }), again),
    h('button', {
      type: 'button', class: 'mini', 'data-key': `${prefix}-zone-del-${k}`, title: 'Retirer cette zone', 'aria-label': 'Retirer cette zone',
      onclick: () => write(zones.filter((x) => x !== z)),
    }, '×')));
  // Une zone de plus : au-dessus de la dernière, à mi-chemin du haut de l'échelle ; la première, aux quatre cinquièmes.
  const add = () => {
    const { from: low, to } = rangeOf(it.props);
    const top = zones.length ? Math.max(...zones.map((z) => z.from)) : null;
    const from = top === null ? low + 0.8 * (to - low) : (Math.min(top, to) + to) / 2;
    write([...zones, { from: Number(from.toPrecision(6)), color: 'red' }]);
  };
  const now = setOf(it.props);
  const sets = range.flat ? null : gallery(`${prefix}-zone-set`, now || (zones.length ? '?' : ''),
    [['', 'Une seule couleur', strip([])], ...info.sets.map(([id, name, parts]) => [id, name, strip(parts.map(([at, c]) => [at, colorOf(c)]))])],
    (id) => write(id ? zonesFrom(info.sets.find((x) => x[0] === id)[2], rangeOf(it.props)) : []));
  sets?.setAttribute('aria-label', 'Jeux de couleurs');
  return fieldGroup(prefix + '-zones', info.name, info.hint,
    sets,
    rows.length ? h('div', { class: 'insp-zone insp-zone-head' }, h('span', {}, info.of.from.name), h('span', {}, info.of.color.name), h('span', {})) : null,
    rows,
    listTools(barGroup('Ajouter', barButton(prefix + '-zone-add', 'Zone', { icon: 'add', text: true, title: 'en ajouter une, au-dessus de la dernière', onclick: add }))));
}

// Ce que la fiche règle d'un élément fait de morceaux — une colonne d'un tableur, une branche d'un arbre : le début du nom
// des champs de l'éditeur et la clé de l'élément -> l'identifiant du morceau. Tant que l'élément est seul choisi, la
// feuille de l'éditeur le cerne (markParts) ; un clic dessus le choisit (partAt, showPart).
const parts = new Map();
const partShown = (prefix, key) => parts.get(`${prefix} ${key}`) ?? '';
export const showPart = (prefix, key, id) => { parts.set(`${prefix} ${key}`, id); };
// L'élément a changé de nom : sa fiche règle toujours le même morceau.
export const keepPart = (prefix, key, name) => showPart(prefix, name, partShown(prefix, key));

// Le morceau d'un élément sous un point de la fenêtre du navigateur : l'identifiant d'une colonne, le nom d'une branche ;
// rien : le point n'est sur aucun. Par les places : sur la feuille d'un éditeur, c'est la boîte qui reçoit la souris.
export function partAt(box, x, y) {
  const under = (node) => {
    const r = node.getBoundingClientRect();
    return r.width > 0 && x >= r.left && x < r.right && y >= r.top && y < r.bottom;
  };
  const body = box.querySelector(':scope > :is(.fs-table, .fs-tree) .fe-list');
  if (!body || !under(body)) return '';
  const node = [...body.querySelectorAll('.ft-th, .fn-line')].find(under);
  return node?.dataset.col ?? node?.dataset.branch ?? '';
}

// Cerne, sur la feuille d'un éditeur, le morceau que règle la fiche de l'élément seul choisi — alone, sa clé ; rien : aucun
// ne l'est. els : les éléments dessinés, chacun par sa clé.
export function markParts(prefix, els, alone) {
  for (const [key, e] of els) e.handle?.mark?.(key === alone ? partShown(prefix, key) : null);
}

// Les colonnes d'un tableur : celle qu'on règle — son titre, sa largeur, ses décimales, si on la voit —, et sa place parmi
// les autres. value : la valeur de départ de sa variable, qui dit combien une grille a de colonnes ; fields : les champs
// d'un cluster, par le nom de son type.
// « cols » n'est écrit que s'il dit quelque chose, et nomme alors toutes les colonnes dans l'ordre où on les voit : une
// colonne qui arrive ensuite — un champ de plus au cluster — se met après elles. Celles d'une grille gardent leur rang : on
// ne nomme que les premières, jusqu'à la dernière qu'on règle.
function columnFields(it, { set, prefix, again, fields, value, sheet }) {
  const props = it.props || {};
  const grid = tableKind(it.type) === 'grid';
  const all = columnsOf(it.type, value, fields, props);
  const own = columnsOf(it.type, value, fields).map((c) => c.id);
  let said = new Map(columnSettings(props).map((c) => [(all.find((x) => x.id === c.id) || all.find((x) => x.name === c.id))?.id, c]));
  const now = all.find((c) => c.id === partShown(prefix, it.key)) || all[0] || null;
  const k = now ? all.indexOf(now) : -1;
  const named = grid ? gridWidth([], props) : 0;
  const ranks = (n) => Array.from({ length: n }, (_, j) => String(j));
  const write = (order, patch = {}) => {
    const list = order.map((id) => {
      const entry = { ...said.get(id), id, ...(id === now?.id ? patch : {}) };
      for (const key of Object.keys(entry)) if (entry[key] === null || entry[key] === '' || entry[key] === false) delete entry[key];
      return entry;
    });
    said = new Map(list.map((c) => [c.id, c]));   // le clic qui suit une saisie en part : la fiche n'est pas encore redessinée (held.js)
    const plain = !grid && list.every((c) => Object.keys(c).length === 1) && order.join() === own.join();
    set({ cols: list.length && !plain ? list : null });
  };
  const ids = all.map((c) => c.id);
  const change = (patch) => write(grid ? ranks(Math.max(named, k + 1)) : ids, patch);
  const move = (by) => {
    const order = [...ids];
    order.splice(k + by, 0, ...order.splice(k, 1));
    write(order);
  };
  const show = (id) => {
    showPart(prefix, it.key, id);
    again();
  };
  const entry = (now && said.get(now.id)) || {};
  const lines = (c, n) => `${n + 1}. ${c.title}${c.title === c.name ? '' : ` (${c.name})`}${c.hidden ? ' — cachée' : ''}`;
  const floats = all.some((c) => splitType(c.type).rank === 0 && isFloatBase(splitType(c.type).base));
  const isFloat = now && splitType(now.type).rank === 0 && isFloatBase(splitType(now.type).base);
  const { of } = table.keys.cols;
  return [
    h('div', { class: 'insp-sub', 'data-key': `${prefix}-cols` }, table.keys.cols.name),
    now ? field('Colonne', select(`${prefix}-col`, now.id, all.map((c, n) => [c.id, lines(c, n)]), show),
      'La colonne que règlent les champs qui suivent.' + (props.head !== false ? ` ${sheet} cerne son titre ; un clic sur un autre, dans le tableur choisi, la règle.` : ''))
      : remark(`${prefix}-col-none`, 'Aucune colonne', grid ? 'Ses colonnes sont celles de la valeur, ou celles qu\'on nomme ici.' : 'Ce type n\'a rien à montrer en colonnes.'),
    now ? field(of.title.name, textInput(`${prefix}-col-title`, typeof entry.title === 'string' ? entry.title : '', (v) => change({ title: v.trim() })), `Écrit en tête de la colonne ; vide : « ${now.name} ».`) : null,
    now ? field(of.w.name, numberControl(`${prefix}-col-w`, entry.w, (n) => change({ w: n }), again, [of.w.min, of.w.max]),
      'En pixels ; vide : selon son type et son titre. Les colonnes sans largeur se partagent ce qui reste.') : null,
    isFloat ? field(of.digits.name, numberControl(`${prefix}-col-digits`, entry.digits, (n) => change({ digits: n }), again, [of.digits.min, of.digits.max]), 'Le nombre de chiffres après la virgule dans cette colonne ; vide : celui de tout le tableur.') : null,
    now ? field(of.hidden.name, select(`${prefix}-col-hidden`, now.hidden ? '1' : '0', [['1', 'Oui'], ['0', 'Non']], (v) => change({ hidden: v === '1' })), 'Une colonne cachée ne se voit pas ; sa valeur reste celle du programme.') : null,
    grid ? listTools(
      barGroup('Ajouter', barButton(`${prefix}-col-add`, 'Ajouter une colonne', {
        icon: 'add', title: 'la nommer : le tableur la montre même sans valeur', onclick: () => {
          showPart(prefix, it.key, String(all.length));
          write(ranks(all.length + 1));
        },
      })),
      barGroup('Retirer', barButton(`${prefix}-col-del`, 'Retirer la dernière', { icon: 'trash', danger: true, off: !named, title: 'ne plus nommer la dernière colonne', onclick: () => write(ranks(named - 1)) })))
      : listTools(barGroup('Déplacer',
        barButton(`${prefix}-col-first`, 'Vers le début', { icon: 'left', off: k <= 0, title: 'cette colonne, d\'un rang vers la gauche', onclick: () => move(-1) }),
        barButton(`${prefix}-col-last`, 'Vers la fin', { icon: 'right', off: k < 0 || k === all.length - 1, title: 'cette colonne, d\'un rang vers la droite', onclick: () => move(1) }))),
    h('div', { class: 'insp-sub' }, 'Tableur'),
    floats ? field(table.keys.digits.name, numberControl(`${prefix}-digits`, props.digits, (n) => set({ digits: n }), again, [table.keys.digits.min, table.keys.digits.max]),
      'Le nombre de chiffres après la virgule des flottants ; vide : autant qu\'il en faut.') : null,
  ];
}

// Les branches d'un arbre : dessinées dans sa fiche, ou données en marche par un tableau de textes (« more », le premier),
// et alors ce qui sépare les morceaux d'un chemin. lists : les tableaux de textes que l'arbre peut prendre, [nom interne,
// nom montré] chacun ; from : celui qu'il prend, ou rien.
function treeFields(it, { set, prefix, again, lists, from, sheet, told }) {
  const cut = typeof it.props?.sep === 'string' && it.props.sep ? it.props.sep : SEPARATOR;
  return [
    h('div', { class: 'insp-sub', 'data-key': `${prefix}-nodes` }, table.keys.nodes.name),
    lists.length || from ? field('Origine', select(`${prefix}-nodes-from`, from, [['', 'Dessinées ici'], ...lists], (v) => set({ more: v ? [v] : null })),
      'Dessinées dans cette fiche, ou données en marche par un tableau de textes du diagramme : un chemin par branche.') : null,
    from ? field(table.keys.sep.name, textInput(`${prefix}-sep`, it.props?.sep ?? '', (v) => set({ sep: v.trim() && v.trim() !== SEPARATOR ? v.trim() : null })), table.keys.sep.hint) : null,
    from ? remark(`${prefix}-nodes-hint`, `Un chemin par branche : « Moteur${cut}Vitesse »`,
      `Ce texte donne la branche « Vitesse » de la branche « Moteur ». ${it.control ? 'Le diagramme le reçoit quand on la choisit.' : 'Le diagramme l\'écrit pour la montrer.'}`) : null,
    from ? null : branchFields(it, {
      set, prefix, again, sheet, shown: partShown(prefix, it.key), pick: (id) => showPart(prefix, it.key, id),
      ...(textual() ? { stem: codeStem('branch'), named: 'Son nom dans le code. Chaque nom ne sert qu\'une fois dans l\'arbre.', told } : {}),
    }),
    h('div', { class: 'insp-sub' }, 'Arbre'),
  ];
}

// Les réglages de plus d'un élément, pour sa fiche. it : { style, props, control, type, key } ; set(retouche) le règle — une
// clé à null retire le réglage ; prefix : le début du nom de chaque champ (« vi », « fa ») ; again() redessine la fiche,
// quand une saisie est refusée ; fields et value : pour les colonnes d'un tableur (columnFields) ; lists et from : pour les
// branches d'un arbre (treeFields) ; path : ce que le diagramme attend d'un texte dont il fait un chemin (pathOfVariable,
// files.js) ; folder(chemin) : fait choisir un dossier du disque, et rend son chemin ou null ; page(texte), de même, la page d'un
// cadre web ; told(nom) : dans un projet textuel, comment le code nomme une branche d'un arbre.
export function extraFields(it, {
  set, prefix, again, fields = () => [], value = null, lists = [], from = '', sheet = '', path = null, folder = async () => null, page = async () => null, told = () => null,
}) {
  if (!table?.forms?.[it.style]) return [];
  const keys = table.forms[it.style].keys || [];
  const props = it.props || {};
  const yesNo = (k, now) => select(`${prefix}-${k}`, now ? '1' : '0', [['1', 'Oui'], ['0', 'Non']], (v) => set({ [k]: (v === '1') === (defaultOf(it.style, k) === true) ? null : v === '1' }));
  // Un choix par images : le premier de la table est celui d'office, et ne s'écrit pas.
  const pictured = (k, draw) => {
    const { values } = table.keys[k];
    return gallery(`${prefix}-${k}`, values.some(([v]) => v === props[k]) ? props[k] : values[0][0], values.map(([v, name]) => [v, name, draw(v)]),
      (v) => set({ [k]: v === values[0][0] ? null : v }));
  };
  const build = {
    // Dressée ou couchée, une barre garde sa longueur et son épaisseur, si on les a réglées.
    dir: () => select(`${prefix}-dir`, props.dir === 'v' ? 'v' : 'h', table.keys.dir.values, (v) => {
      if (v !== (props.dir === 'v' ? 'v' : 'h')) set({ dir: v === 'v' ? 'v' : null, ...turned(it) });
    }),
    lid: () => pictured('lid', (v) => LIDS[v]()),
    // Une horloge : les chiffres d'un cadran n'ont de sens qu'avec des aiguilles, les segments éteints qu'en 7 segments.
    dial: () => pictured('dial', (v) => DIALS[v]()),
    seconds: () => yesNo('seconds', props.seconds !== false),
    date: () => yesNo('date', props.date === true),
    numerals: () => (['digits', 'seven'].includes(props.dial) ? null : yesNo('numerals', props.numerals === true)),
    // Un afficheur 7 segments : sans nombre de chiffres réglé, il n'a pas de case libre où mettre un zéro.
    places: () => numberControl(`${prefix}-places`, props.places, (n) => set({ places: n, ...(n ? {} : { zeros: null }) }), again, [table.keys.places.min, table.keys.places.max]),
    zeros: () => (props.places ? yesNo('zeros', props.zeros === true) : null),
    ghost: () => (it.style === 'clock' && props.dial !== 'seven' ? null : yesNo('ghost', props.ghost !== false)),
    fit: () => pictured('fit', fitting),
    sharp: () => yesNo('sharp', props.sharp === true),
    color: () => (it.style === 'led' || it.style === 'lit'
      ? colorControl(`${prefix}-color`, typeof props.color === 'string' ? props.color : '', 'Vert', (c) => set({ color: c || null }), again, 'green')
      : colorControl(`${prefix}-color`, typeof props.color === 'string' ? props.color : '', 'D\'office', (c) => set({ color: c || null }), again)),
    shape: () => select(`${prefix}-shape`, props.shape === 'square' ? 'square' : 'round', table.keys.shape.values, (v) => set({ shape: v === 'square' ? 'square' : null })),
    readout: () => yesNo('readout', props.readout !== false),
    scale: () => yesNo('scale', scaleShown(it.style, props)),
    // Ce que les zones peignent sur ce qui est rempli : sans zone, il n'y a rien à choisir.
    paint: () => {
      const range = rangeOf(props);
      const zones = zonesOf(props, range).map((z) => [partOf(range, z.from), z.color]);
      if (!zones.length) return null;
      const parts = zones[0][0] > 0 ? [[0, colorOf(props.color) || 'var(--slate-2)'], ...zones] : zones;
      const drawings = { value: strip([[0, parts[parts.length - 1][1]], [0.7, 'transparent']]), zones: strip(parts), blend: strip(parts, true) };
      return gallery(`${prefix}-paint`, ['zones', 'blend'].includes(props.paint) ? props.paint : 'value', table.keys.paint.values.map(([v, name]) => [v, name, drawings[v]]),
        (v) => set({ paint: v === 'value' ? null : v }));
    },
    ticks: () => (scaleShown(it.style, props) ? numberControl(`${prefix}-ticks`, props.ticks, (n) => set({ ticks: n || null }), again, [table.keys.ticks.min, table.keys.ticks.max]) : null),
    mark: () => numberControl(`${prefix}-mark`, props.mark, (n) => set({ mark: n }), again),
    head: () => yesNo('head', props.head !== false),
    rowNums: () => (tableKind(it.type) === 'dict' ? null : yesNo('rowNums', props.rowNums !== false)),
    stripes: () => yesNo('stripes', props.stripes === true),
    addRows: () => (it.control ? yesNo('addRows', props.addRows !== false) : null),
    follow: () => (it.control ? null : yesNo('follow', props.follow === true)),
    unfolded: () => yesNo('unfolded', props.unfolded === true),
    // Un champ de texte d'une ligne, et son petit dossier : « Selon le diagramme » dit ce qu'il en est.
    browse: () => (!it.control || props.lines > 1 ? null : select(`${prefix}-browse`, props.browse || '',
      textual() ? [['', 'Non'], ...table.keys.browse.values.filter(([v]) => v && v !== 'none')]
        : table.keys.browse.values.map(([v, name]) => [v, v ? name : `${name} (${path ? 'oui' : 'non'})`]), (v) => set({ browse: v || null }))),
    root: () => h('span', { class: 'insp-color' }, textInput(`${prefix}-root`, props.root ?? '', (v) => set({ root: v.trim() || null })),
      barButton(`${prefix}-root-pick`, 'Parcourir…', {
        icon: 'folder', title: 'choisir ce dossier sur le disque', onclick: () => folder(props.root || '').then((picked) => typeof picked === 'string' && set({ root: picked })),
      })),
    above: () => yesNo('above', props.above !== false),
    pick: () => select(`${prefix}-pick`, props.pick === 'folder' ? 'folder' : 'file', table.keys.pick.values, (v) => set({ pick: v === 'folder' ? 'folder' : null })),
    // Un dossier ne se choisit pas d'après ses fichiers : il n'y a de sortes que pour un fichier.
    files: () => {
      const wish = it.style === 'files' ? { kind: props.pick === 'folder' ? 'folder' : 'open' } : it.control ? wishOf(props, path) : null;
      if (!wish || wish.kind === 'folder') return null;
      const input = textInput(`${prefix}-files`, props.files ?? '', (v) => {
        const text = patternsText(v);
        if (!text || kindsOf(text).length) set({ files: text || null });
        else again();   // des noms sans motif
      });
      input.placeholder = (it.style === 'text' && path?.files?.join('|')) || '*.csv;*.txt';
      return input;
    },
    details: () => yesNo('details', props.details !== false),
    // La page d'un cadre web : une adresse, un fichier — le petit dossier le fait choisir —, du HTML.
    url: () => {
      const input = textInput(`${prefix}-url`, props.url ?? '', (v) => set({ url: v.trim() || null }));
      input.placeholder = 'https://… ou aide/index.html';
      return h('span', { class: 'insp-color' }, input, barButton(`${prefix}-url-pick`, 'Parcourir…', {
        icon: 'folder', title: 'choisir une page sur le disque', onclick: () => page(props.url || '').then((picked) => typeof picked === 'string' && set({ url: picked })),
      }));
    },
  };
  return EXTRA.filter((k) => keys.includes(k)).flatMap((k) => {
    if (k === 'zones') return [zonesField(it, prefix, set, again)];
    // Sans variable, un tableur n'a pas encore de colonnes à régler.
    if (k === 'cols') return it.loose ? [h('div', { class: 'insp-sub' }, 'Tableur')] : columnFields(it, { set, prefix, again, fields, value, sheet });
    if (k === 'nodes') return treeFields(it, { set, prefix, again, lists, from, sheet, told });
    const control = build[k]();
    return [control ? field(table.keys[k].name, control, hintOf(k)) : null];
  });
}

// Le texte qui dit l'état d'un voyant, d'une case, d'un interrupteur : montré ou non, et ses deux textes. text : le champ de
// texte de la fiche qui appelle.
export const stateFields = (it, { set, prefix, text }) => [
  table?.keys?.hideText ? field('Texte d\'état', select(`${prefix}-hideText`, it.props.hideText ? '1' : '', [['', 'Oui'], ['1', 'Non']], (v) => set({ hideText: v === '1' ? true : null })), table.keys.hideText.hint) : null,
  ...(it.props.hideText ? [] : [text('onText', 'Texte à vrai', 'Écrit à côté de l\'élément quand la valeur est vraie ; vide : « vrai ».'),
    text('offText', 'Texte à faux', 'Écrit quand elle est fausse ; vide : « faux ».')]),
];

// ------------------------------------------------------------------------------------------------------------------
// L'état et l'apparence : ce que tous les éléments règlent, un élément à la fois ou plusieurs ensemble
// ------------------------------------------------------------------------------------------------------------------

// Ces réglages, dans l'ordre où une fiche les montre.
const STATE = ['dimmed', 'invisible'];
const LOOK = ['design', 'font', 'size', 'bold', 'italic', 'ink', 'labelInk', 'fill', 'fade', 'hollow', 'border', 'borderWidth', 'radius'];

// Sous « Apparence », un mot par réglage : son nom entier, celui que montre un nœud « Propriétés », ouvre son explication.
const BRIEF = { size: 'Taille', ink: 'Lettres', labelInk: 'Libellé', fill: 'Fond', border: 'Bordure', borderWidth: 'Épaisseur', ends: 'Flèche', dash: 'Trait', thick: 'Épaisseur' };

// La ligne de la table pour un élément : celle de sa forme, ou de son décor — le texte d'une face-avant (« text ») est le
// décor « label » d'une vue, et une horloge sans variable y est un décor.
const lineOf = (it) => (it.decor === 'text' ? table.decors?.label : it.decor ? table.decors?.[it.decor] || table.forms?.[it.decor] : table.forms?.[it.style]) || null;

// Ce qu'un réglage vaut d'office pour cette ligne : ce qu'elle dit, sinon ce que dit le réglage.
const defaultIn = (line, key) => line.defaults?.[key] ?? table.keys[key]?.default;

// Les polices du PC que le champ propose : celles de Windows, que la fenêtre du programme trouvera le plus souvent.
const PC_FONTS = ['Arial', 'Bahnschrift', 'Calibri', 'Cambria', 'Candara', 'Cascadia Mono', 'Consolas', 'Constantia', 'Corbel', 'Courier New', 'Georgia', 'Impact',
  'Lucida Console', 'Segoe UI', 'Tahoma', 'Times New Roman', 'Trebuchet MS', 'Verdana'];

// Ce PC a-t-il cette police ? Un texte écrit avec elle n'a pas la largeur du même texte écrit avec ce qui la remplace —
// devant deux remplaçantes qui ne se ressemblent pas, pour le cas où elle serait l'une d'elles.
function hasFont(name) {
  const ctx = document.createElement('canvas').getContext('2d');
  if (!ctx) return true;
  const width = (family) => {
    ctx.font = `72px ${family}`;
    return ctx.measureText('mmmmmmmmmmlliIWW@01').width;
  };
  return ['monospace', 'serif'].some((base) => width(`"${name}", ${base}`) !== width(base));
}

// Les noms qu'une police réglée cite, sans ses guillemets.
const fontNames = (said) => String(said).split(',').map((x) => x.trim().replace(/^(["'])(.*)\1$/, '$2').trim()).filter(Boolean);

// L'échantillon d'une famille de design : un interrupteur allumé, tel qu'elle le dessine.
const designSign = (design) => h('span', { class: ['fe', typeClass('bool'), 'fe-control', 'fs-switch', 'on', 'insp-design', ...designClasses(design)].join(' ') },
  h('span', { class: 'fe-body' }, h('span', { class: 'fe-switch' }, h('span', { class: 'fe-knob' }))));

// De quoi régler d'un geste un élément, ou plusieurs éléments choisis : le champ de chaque sorte de réglage, qui montre ce
// qu'ils ont en commun.
// list : les éléments — chacun { key, style ou decor, props } ; write(retouches) les règle tous d'un geste — retouches :
// [[clé de l'élément, { réglage: valeur }]], une valeur à null retire le réglage ; prefix : le début du nom de chaque
// champ ; again() redessine la fiche, quand une saisie est refusée.
// Un réglage n'est montré que si toutes les formes choisies l'ont (has) ; quand les éléments n'ont pas la même valeur, la
// fiche dit « (différents) », et ne change rien tant qu'on n'en choisit pas une. Rien si la table ne dit pas tout d'eux.
function sharedControls(list, { write, prefix, again }) {
  if (!table || !list.length) return null;
  const lines = list.map(lineOf);
  if (lines.some((line) => !line)) return null;
  // Un réglage commun à toutes les formes, moins celles qui s'en passent (« without ») ; ou propre à chacune de celles-ci.
  const has = (k) => (table.common.includes(k) ? !lines.some((line) => (line.without || []).includes(k)) : lines.every((line) => (line.keys || []).includes(k)));
  const all = (patchOf) => write(list.map((it, n) => [it.key, patchOf(lines[n], it)]));
  // Ce que les éléments ont en commun pour un réglage, ou MIXED.
  const shared = (read) => {
    const values = list.map((it, n) => read(it.props || {}, lines[n]));
    return values.every((v) => v === values[0]) ? values[0] : MIXED;
  };
  const text = (k) => shared((props) => (typeof props[k] === 'string' ? props[k] : ''));
  const yesNo = (k) => {
    const now = shared((props, line) => (typeof props[k] === 'boolean' ? props[k] : defaultIn(line, k) === true));
    return select(`${prefix}-${k}`, now === MIXED ? '' : now ? '1' : '0', [...(now === MIXED ? [['', MIXED]] : []), ['1', 'Oui'], ['0', 'Non']], (v) => {
      // Ce qu'un élément vaut d'office ne s'écrit pas : il le vaut, et le vaudra si sa forme change d'avis.
      if (v !== '') all((line) => ({ [k]: (v === '1') === (defaultIn(line, k) === true) ? null : v === '1' }));
    });
  };
  const number = (k) => {
    const now = shared((props) => (props[k] ?? '') === '' ? '' : String(props[k]));
    const input = numberControl(`${prefix}-${k}`, now === MIXED ? '' : now, (n) => all(() => ({ [k]: n })), again, [table.keys[k].min, table.keys[k].max]);
    if (now === MIXED) input.placeholder = MIXED;
    return input;
  };
  const color = (k) => {
    const now = text(k);
    return colorControl(`${prefix}-${k}`, now === MIXED ? '' : now, k === 'fade' ? 'Aucun' : 'D\'office', (c) => all(() => ({ [k]: c || null })), again, '', now === MIXED);
  };
  // Un choix par images. nowOf(réglages) : ce qu'un élément en montre ; patchOf(valeur, élément) : ce que le choix écrit.
  const pictured = (k, draw, { values = table.keys[k].values, nowOf = null, patchOf = null } = {}) => {
    const first = values[0][0];
    const now = shared(nowOf || ((props) => (values.some(([v]) => v === props[k]) ? props[k] : first)));
    return gallery(`${prefix}-${k}`, now === MIXED ? '?' : now, values.map(([v, name]) => [v, name, draw(v)]),
      (v) => all((line, it) => (patchOf ? patchOf(v, it) : { [k]: v === first ? null : v })));
  };
  // La famille de design : un échantillon de chacune. Celle qu'on choisit s'écrit toujours : d'une entrée que rien ne réglait,
  // une face-avant ne montre pas forcément la première (doc.js, bareFace). Ceux des éléments choisis qui n'en ont pas — un
  // texte, un trait — restent comme ils sont.
  const design = () => {
    const able = lines.map((line) => (line.keys || []).includes('design'));
    const seen = list.filter((it, n) => able[n]).map((it) => designOf(it.props));
    if (!seen.length) return null;
    return gallery(`${prefix}-design`, seen.every((v) => v === seen[0]) ? seen[0] : '?', table.keys.design.values.map(([v, name]) => [v, name, designSign(v)]),
      (v) => write(list.filter((it, n) => able[n]).map((it) => [it.key, { design: v }])));
  };
  // La ligne d'un réglage : son nom court, son champ ; « ? » dit le reste.
  const row = (k, control) => field(BRIEF[k] || table.keys[k].name, control, (BRIEF[k] ? `${table.keys[k].name}. ` : '') + hintOf(k));
  return { has, all, shared, text, yesNo, number, color, pictured, design, row };
}

// Ce que dessinent un trait, une forme, un cadre (decor.js), pour la fiche d'un élément ou celle de plusieurs : ce qu'ils
// sont se choisit d'après des images. Rien s'ils n'ont rien de cela en commun. Les réglages d'un trait y sont tous ; le fond
// et la bordure d'une forme, d'un cadre sont sous « Apparence » (lookFields).
const DRAWN = ['figure', 'turn', 'way', 'ends', 'dash', 'thick', 'color', 'relief', 'shadow'];
export function drawnFields(list, { write, prefix, again }) {
  const c = sharedControls(list, { write, prefix, again });
  if (!c || !c.has('relief')) return [];
  const every = (test) => list.every((it) => test(it.props || {}));
  const flat = every((props) => reliefOf(props) === 'flat');
  const line = c.has('thick');
  const build = {
    figure: () => c.pictured('figure', (v) => decorSign('shape', { figure: v }, 24, 18), { patchOf: (v) => ({ figure: v === 'rect' ? null : v, ...(turns(v) ? {} : { turn: null }) }) }),
    // Où pointe un triangle, une flèche : les autres n'ont pas de sens.
    turn: () => {
      if (!every((props) => turns(figureOf(props)))) return null;
      return c.pictured('turn', (v) => decorSign('shape', { figure: figureOf(list[0].props), turn: v }, 20, 18), {
        values: table.keys.turn.values.filter(([v]) => v), nowOf: turnOf,
        patchOf: (v, it) => ({ turn: v === turnOf({ figure: it.props.figure }) ? null : v }),
      });
    },
    // Un trait qu'on tourne garde sa longueur.
    way: () => c.pictured('way', (v) => decorSign('line', { way: v }, 20, 18), { patchOf: (v, it) => turnedLine(it.item || it.props, v) }),
    ends: () => c.pictured('ends', (v) => decorSign('line', { ends: v }, 34, 14)),
    // Ce qui est en relief est toujours plein ; une flèche reste à plat ; un trait en creux est un trait gravé.
    dash: () => (flat ? c.pictured('dash', (v) => decorSign('line', { dash: v, thick: v === 'double' ? 5 : 2 }, 34, 14)) : null),
    thick: () => c.number('thick'),
    color: () => (line ? c.color('color') : null),
    relief: () => {
      if (line && every((props) => props.ends && props.ends !== 'none')) return null;
      if (!line) return c.pictured('relief', (v) => decorSign('shape', { relief: v, borderWidth: v === 'flat' ? 1 : 4 }, 28, 18));
      return c.pictured('relief', (v) => decorSign('line', { relief: v, thick: v === 'flat' ? 2 : 4 }, 34, 14), {
        values: table.keys.relief.values.filter(([v]) => v !== 'sunken'), nowOf: (props) => (reliefOf(props) === 'sunken' ? 'etched' : reliefOf(props)),
      });
    },
    shadow: () => c.yesNo('shadow'),
  };
  const rows = DRAWN.filter(c.has).map((k) => [k, build[k]()]).filter(([, control]) => control).map(([k, control]) => c.row(k, control));
  return rows.length ? [h('div', { class: 'insp-sub', 'data-key': `${prefix}-drawn` }, 'Dessin'), ...rows] : [];
}

// Les réglages d'état et d'apparence, pour la fiche d'un élément ou celle de plusieurs éléments choisis (sharedControls).
// skip : les réglages que la fiche montre déjà ailleurs (la taille et la graisse d'un texte de décor).
export function lookFields(list, { write, prefix, again, skip = [] }) {
  const c = sharedControls(list, { write, prefix, again });
  if (!c) return [];
  const { all, text, yesNo, number, color, design } = c;
  // Ce qui n'a pas d'effet ne se montre pas : le fond d'une forme qui n'en a pas, l'arrondi de ce qui n'est pas un rectangle.
  const hollow = c.shared((props) => props.hollow === true) === true;
  const square = list.every((it) => it.decor !== 'shape' || figureOf(it.props || {}) === 'rect');
  const has = (k) => !skip.includes(k) && (k === 'design' || c.has(k)) && !(hollow && (k === 'fill' || k === 'fade')) && (k !== 'radius' || square);
  // La police : celle de la forme, l'une des trois qui ne nomment aucun fichier, ou « Autre… », qui ouvre un champ où
  // écrire le nom d'une police du PC.
  const font = () => {
    const now = text('font');
    const mixed = now === MIXED;
    const custom = !mixed && !!now && !Object.keys(FONTS).includes(now);
    const choices = [...(mixed ? [['~', MIXED]] : []), ['', 'D\'office'], ['sans', 'Sans empattements'], ['serif', 'À empattements'], ['mono', 'À chasse fixe'], ['#', 'Autre…']];
    const pick = select(`${prefix}-font`, mixed ? '~' : custom ? '#' : now, choices, (v) => {
      if (v !== '~') all(() => ({ font: v === '#' ? 'Arial' : v || null }));
    });
    if (!custom) return [field(table.keys.font.name, pick, table.keys.font.hint)];
    const name = textInput(`${prefix}-font-name`, now, (v) => {
      if (fontOf(v)) all(() => ({ font: fontNames(v).join(', ') }));
      else {
        toast('Une police se nomme par ses lettres : « Segoe UI », « Consolas ».', 'error');
        again();
      }
    });
    name.setAttribute('list', `${prefix}-font-list`);
    // Une famille que CSS connaît sans guillemets (« serif », « monospace ») ne manque à aucun PC.
    const known = fontNames(now).some((n) => FAMILIES.includes(n.toLowerCase()) || hasFont(n));
    return [
      field(table.keys.font.name, h('span', { class: 'insp-color' }, pick, name, h('datalist', { id: `${prefix}-font-list` }, PC_FONTS.map((n) => h('option', { value: n })))), table.keys.font.hint),
      known ? null : remark(`${prefix}-font-missing`, `« ${now} » n'est pas sur ce PC`, 'Ici, l\'élément garde la police de la fenêtre.', { warn: true }),
    ];
  };
  const build = {
    dimmed: () => yesNo('dimmed'),
    invisible: () => yesNo('invisible'),
    design,
    size: () => number('size'),
    bold: () => yesNo('bold'),
    italic: () => yesNo('italic'),
    ink: () => color('ink'),
    labelInk: () => color('labelInk'),
    fill: () => color('fill'),
    fade: () => color('fade'),
    hollow: () => yesNo('hollow'),
    border: () => color('border'),
    borderWidth: () => number('borderWidth'),
    radius: () => number('radius'),
  };
  const rows = (keys) => keys.filter(has).flatMap((k) => {
    if (k === 'font') return font();
    const control = build[k]();
    return control ? [c.row(k, control)] : [];
  });
  const state = rows(STATE);
  const look = rows(LOOK);
  return [
    state.length ? h('div', { class: 'insp-sub', 'data-key': `${prefix}-state` }, 'État') : null, ...state,
    look.length ? h('div', { class: 'insp-sub', 'data-key': `${prefix}-look` }, 'Apparence') : null, ...look,
  ].filter(Boolean);
}

// Ce qu'un texte de décor règle sur ses lettres mêmes : leur taille, leur graisse, leur alignement, leur couleur — sur
// une face-avant comme dans une vue. props : ses réglages ; set(retouche) le règle. Sans la table, la couleur s'écrit.
export function labelFields(props, { set, prefix, again }) {
  const number = textInput(`${prefix}-size`, props.size ?? '', (v) => {
    const n = Number(String(v).replace(',', '.'));
    if (v.trim() === '') set({ size: null });
    else if (Number.isFinite(n)) set({ size: n });
    else again();   // pas un nombre : le champ reprend ce qu'il montrait
  });
  const written = () => textInput(`${prefix}-color`, props.color ?? '', (v) => {
    const c = v.trim();
    if (c === '' || (c.startsWith('#') && colorOf(c))) set({ color: c });
    else {
      toast('Une couleur s\'écrit « #c00000 », ou « #c00 ».', 'error');
      again();
    }
  });
  return [
    field('Taille', number, 'La hauteur des lettres, en pixels ; vide : 14.'),
    field('Graisse', select(`${prefix}-bold`, props.bold === false ? '0' : '', [['', 'Gras'], ['0', 'Normal']], (v) => set({ bold: v === '0' ? false : null })), 'Un titre, ou un texte courant.'),
    field('Alignement', select(`${prefix}-align`, props.align || '', [['', 'À gauche'], ['center', 'Centré'], ['right', 'À droite']], (v) => set({ align: v })),
      'Dans sa largeur, quand elle est réglée.'),
    field('Couleur', table ? colorControl(`${prefix}-color`, typeof props.color === 'string' ? props.color : '', 'D\'office', (c) => set({ color: c || null }), again) : written(),
      'La couleur des lettres : une de celles qui ont un nom, que chaque thème teint à sa façon, ou « Autre… », qui s\'écrit comme en CSS (#c00000).'),
  ];
}
