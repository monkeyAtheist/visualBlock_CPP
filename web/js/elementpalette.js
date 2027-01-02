// elementpalette.js — la palette des éléments : ce qu'on pose sur une IHM, sur la vue web d'un projet (designer.js) comme sur
// la face-avant d'un VI (face.js).
//
// C'est la boîte à outils de ces deux pages (toolbox.js), la même des deux côtés : les variables qu'on peut montrer, puis,
// par familles qui se replient, les commandes, les indicateurs, les décors, les traits et les formes, les conteneurs, et les
// fenêtres — dans une vue, avec ce qui mène d'un écran à l'autre. Un clic pose l'élément à une place libre ; glissé, il
// arrive où on le lâche. Ce module la dessine et dit ce qu'on y a pris (« spec » : { var }, une variable ; { kind, role,
// set }, une forme et ses réglages ; { kind, set }, un décor ; { kind: 'goto', opens: true }, un bouton de fenêtre ; { own },
// un des éléments de l'utilisateur, par son nom : ownelements.js) ; chaque page le pose à sa façon.
//
// Ce que les deux pages font aussi l'une comme l'autre est ici : trouver une place libre, demander une variable de plus,
// et poser son accès sur le diagramme.

import { h, s, snap, scopeGlyph } from './util.js';
import { typeNatures } from './store.js';
import { askForm } from './dialogs.js';
import { field, textInput, select, typeFields } from './fields.js';
import { ask } from './ask.js';
import { section } from './sections.js';
import { plain } from './toolbox.js';
import { onPanel } from './elements.js';
import { bornWith } from './elementfields.js';
import { DECORS, nameOf, holds, isPopup, movesScreen } from './viewsheet.js';
import { GRID } from './sheet.js';
import { decorSign } from './decor.js';
import { isConcrete, typeLabel, typeClass } from './types.js';
import { readOf } from './rules.js';

export const DRAG = 'application/x-filaire-vue';

// Les formes, dans l'ordre de la palette : [forme, rôle, les réglages qu'elle a en arrivant]. Une forme qui se couche et qui
// se dresse y a deux lignes, et un champ de texte aussi : au bout du second, un petit dossier fait choisir un fichier.
export const CONTROLS = [['button', 'control'], ['lit', 'control'], ['switch', 'control'], ['rocker', 'control'], ['toggle', 'control'], ['check', 'control'], ['field', 'control'],
  ['slider', 'control', { dir: 'h' }], ['slider', 'control', { dir: 'v' }], ['knob', 'control'], ['text', 'control'], ['text', 'control', { browse: 'open' }], ['files', 'control'],
  ['tree', 'control'], ['table', 'control']];
export const INDICATORS = [['led', 'indicator'], ['field', 'indicator'], ['big', 'indicator'], ['seven', 'indicator'], ['bar', 'indicator', { dir: 'h', scale: true }],
  ['bar', 'indicator', { dir: 'v', scale: true }], ['gauge', 'indicator'], ['tank', 'indicator'], ['thermo', 'indicator'], ['clock', 'indicator', { hideLabel: true }],
  ['text', 'indicator'], ['picture', 'indicator'], ['web', 'indicator', { hideLabel: true }], ['tree', 'indicator'], ['list', 'indicator'], ['table', 'indicator'], ['chart', 'indicator'], ['graph', 'indicator'], ['xy', 'indicator']];
// Les traits, les formes, les plaques : [sorte, nom, les réglages qu'ils ont en arrivant]. Un clic les donne tout faits ; la
// fiche change chacun en un autre.
export const DRAWINGS = [['line', 'Trait horizontal', {}], ['line', 'Trait vertical', { way: 'v' }], ['line', 'Flèche', { ends: 'end' }],
  ['shape', 'Rectangle', {}], ['shape', 'Rectangle arrondi', { radius: 12 }], ['shape', 'Ellipse', { figure: 'ellipse' }], ['shape', 'Triangle', { figure: 'triangle' }],
  ['shape', 'Plaque en relief', { relief: 'raised' }], ['shape', 'Plaque en creux', { relief: 'sunken' }], ['frame', 'Cadre gravé', { relief: 'etched' }]];
// Ce qu'est un décor, au survol de sa ligne.
const DECOR_HINTS = {
  label: 'un titre, une légende', frame: 'réunit des éléments sous un titre', image: 'une image du dossier de la vue', html: 'écrit à la main, à sa place dans la fenêtre',
  nav: 'un onglet par écran, qui y mène', goto: 'mène à un écran, au suivant ou au précédent', panel: 'une zone titrée où l\'on dépose des éléments, qui la suivent',
  tabs: 'chacun a ses éléments, la fenêtre en montre un à la fois', menu: 'collée à un bord ; le nom de l\'article choisi va à une variable de texte',
  popup: 's\'ouvre et se ferme pendant que le programme tourne ; on y dépose des éléments. Lâchée sur une autre, elle en dépend',
};
const CODED_HINTS = { menu: 'collée à un bord ; choisir un article appelle sa fonction' };   // dans un projet textuel

// --- Ce qu'est une variable ------------------------------------------------------------------------------------------

export const SCOPES = { in: 'entrée du VI', out: 'sortie du VI', inout: 'entrée et sortie du VI', local: 'variable locale', global: 'variable globale du projet' };
// Le signe de sa portée, comme dans l'arbre et sur le diagramme ; une variable locale, qui n'en a pas, a un point ; une
// constante du projet a le sien.
const signOf = (v) => (v.scope === 'local' ? s('svg', { class: 'glyph', viewBox: '-0.5 -0.5 12 12', width: 11, height: 11, 'aria-hidden': 'true' }, s('path', { d: 'M5.5 3a2.5 2.5 0 1 0 0.01 0z' }))
  : scopeGlyph(v.scope === 'global' && v.const ? 'const' : v.scope, 11));

// --- Les lignes et les familles ----------------------------------------------------------------------------------------

// La ligne d'une variable { id, name, type, scope, const }. role : ce qu'elle sera (« une commande ») ; used : elle se montre
// déjà ; count : combien de fois, pour une page où elle le peut plusieurs fois.
export const variableRow = (v, { role, does, used = false, count = 0 }) => ({
  spec: { var: v.id }, name: v.name, used, count,
  title: `« ${v.name} », ${v.const ? 'constante du projet' : SCOPES[v.scope]} (${typeLabel(v.type)}) : ${role}. ${does}`,
  sym: () => h('span', { class: 'pal-sym vd-var ' + typeClass(v.type) }, signOf(v)),
});

// Ce qui distingue une ligne de l'autre, quand une forme en a plusieurs.
const variantOf = (set) => (set?.dir === 'v' || set?.way === 'v' ? 'v' : set?.browse ? 'file' : set?.ends || set?.figure || set?.relief || (set?.radius ? 'round' : ''));
const formRow = ([kind, role, set]) => {
  const name = set?.browse ? 'Champ de fichier' : nameOf(kind, role === 'control') + (set?.dir ? (set.dir === 'v' ? ' verticale' : ' horizontale') : '');
  return {
    spec: { kind, role, set }, name, title: `${name} : cliquez pour le poser, ou glissez-le`,
    sym: () => h('span', { class: `pal-sym vd-sym vs-${kind}${variantOf(set) ? ' vs-' + variantOf(set) : ''}${role === 'control' ? ' vd-control' : ''}` }),
  };
};
const decorRow = (kind, coded) => ({
  spec: { kind }, name: DECORS[kind], title: `${DECORS[kind]} : ${(coded && CODED_HINTS[kind]) || DECOR_HINTS[kind] || 'cliquez pour le poser, ou glissez-le'}`,
  sym: () => h('span', { class: 'pal-sym vd-sym vs-' + kind }),
});
// Un bouton d'écran, qui ouvre une fenêtre ou ferme la sienne : une ligne à lui.
const opener = {
  spec: { kind: 'goto', opens: true }, mark: 'goto-popup', name: 'Bouton de fenêtre', title: 'Bouton de fenêtre : en ouvre une ; posé dans une fenêtre, il la ferme',
  sym: () => h('span', { class: 'pal-sym vd-sym vs-opens' }),
};

// Un trait, une forme : son signe est son dessin même, en petit.
const drawingRow = ([kind, name, set]) => ({
  spec: { kind, set }, name, title: `${name} : cliquez pour le poser, ou glissez-le`,
  sym: () => h('span', { class: 'pal-sym vd-sym vd-art' }, decorSign(kind, { ...set, ...(set.radius ? { radius: 4 } : {}) }, 24, 14)),
});

// Les réglages qu'une forme prise dans la palette a en arrivant, tels qu'un modèle les garde : sa famille de design, et les
// siens — couchée, une barre l'est d'office, et rien ne s'en écrit.
export const comesWith = (spec) => ({ ...bornWith(spec.kind), ...Object.fromEntries(Object.entries(spec.set || {}).filter(([k, v]) => !(k === 'dir' && v === 'h'))) });

// Les familles d'éléments qu'une page propose après ses variables. decors : les décors qu'elle sait poser ; coded : la page est l'IHM d'un
// projet textuel — une liste déroulante s'y pose aussi, avec ses choix ; ailleurs, elle vient d'une énumération.
export function elementFamilies(decors = Object.keys(DECORS), coded = false) {
  const file = CONTROLS.findIndex(([kind]) => kind === 'files');
  const controls = coded ? [...CONTROLS.slice(0, file), ['select', 'control'], ...CONTROLS.slice(file)] : CONTROLS;
  return [
    { key: 'controls', title: 'Commandes', rows: controls.map(formRow) },
    { key: 'indicators', title: 'Indicateurs', rows: INDICATORS.map(formRow) },
    { key: 'decor', title: 'Décor', rows: decors.filter((kind) => !movesScreen(kind) && !holds(kind) && kind !== 'line' && kind !== 'shape').map((kind) => decorRow(kind, coded)) },
    { key: 'drawings', title: 'Traits et formes', rows: DRAWINGS.filter(([kind]) => decors.includes(kind)).map(drawingRow) },
    { key: 'holders', title: 'Conteneurs', rows: decors.filter((kind) => holds(kind) && !isPopup(kind)).map((kind) => decorRow(kind, coded)) },
    {
      key: 'screens', title: decors.some(movesScreen) ? 'Écrans et fenêtres' : 'Fenêtres',
      rows: [...decors.filter(movesScreen), ...decors.filter(isPopup)].map((kind) => decorRow(kind, coded)).concat(decors.includes('goto') && decors.some(isPopup) ? [opener] : []),
    },
  ];
}

let drawn = '';   // ce que montrait la palette : elle n'est pas refaite, et garde le clavier, tant que rien n'y change

// Dessine la palette dans root. families : [{ key, title, rows, why, tools }], tools() rendant les boutons de la tête d'une
// famille ; query : ce qu'on cherche ; pose(spec) : un clic, ou Entrée ; off : rien ne se pose pour l'instant.
// Une famille à tuiles (add : { name, title, act }, une tuile de plus au bout, qui en crée une) montre chaque ligne par son
// dessin (art) ; menu(x, y) : son clic droit ; note() : ce qui se lit dessous. stamp : ce dont le dessin dépend encore.
export function drawPalette(root, query, families, { page, pose, off = false }) {
  const shown = families.filter((f) => f.rows.length || f.tools);
  const signature = JSON.stringify([page, query, off, shown.map((f) => [f.key, f.title, f.stamp, f.rows.map((r) => [r.spec, r.name, r.title, r.used, r.count, r.stamp])])]);
  if (signature === drawn && root.firstElementChild?.classList.contains('vd-side')) return;
  drawn = signature;
  const piece = (r, shape, ...inside) => h('div', {
    class: shape + ' vd-pal' + (r.used ? ' vd-used' : ''), tabindex: '0', role: 'button', draggable: 'true', title: r.title,
    dataset: r.spec.var ? { var: r.spec.var } : r.spec.own ? { own: r.spec.own }
      : { kind: r.mark || r.spec.kind + (variantOf(r.spec.set) ? '-' + variantOf(r.spec.set) : ''), role: r.spec.role || '' },
    onclick: () => pose(r.spec),
    onkeydown: (e) => {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      e.preventDefault();
      pose(r.spec);
    },
    ondragstart: (e) => {
      e.dataTransfer.setData(DRAG, JSON.stringify(r.spec));
      e.dataTransfer.effectAllowed = 'copy';
    },
    oncontextmenu: r.menu ? (e) => {
      e.preventDefault();
      r.menu(e.clientX, e.clientY);
    } : null,
  }, inside);
  const name = (r) => h('span', { class: 'pal-name' }, r.name);
  const line = (r) => piece(r, 'pal-item', r.sym(), name(r), r.count ? h('span', { class: 'pal-count', title: 'Le nombre d\'éléments qui s\'en servent' }, String(r.count)) : null);
  const tiles = (f) => [
    h('div', { class: 'pal-tiles' }, f.rows.map((r) => piece(r, 'pal-tile', h('span', { class: 'pal-art' }, r.art()), name(r))),
      h('button', { type: 'button', class: 'pal-tile pal-add', 'data-key': `pal-${f.key}-add`, title: f.add.title, onclick: f.add.act }, h('span', { class: 'pal-art', 'aria-hidden': 'true' }, '+'), name(f.add))),
    f.note?.(),
  ];
  const found = query ? shown.flatMap((f) => f.rows.filter((r) => plain(`${r.name} ${f.title}`).includes(query))) : [];
  root.replaceChildren(h('div', { class: 'vd-side' + (off ? ' off' : '') },
    query ? (found.length ? found.map(line) : h('div', { class: 'empty-note' }, 'Aucun élément ne correspond à cette recherche.'))
      : shown.map((f) => section('pal-' + f.key, f.title, { why: f.why, topic: f.topic, tools: f.tools?.() },
        f.add ? tiles(f) : f.rows.length ? f.rows.map(line) : h('p', { class: 'vd-note' }, 'Aucune à montrer.')))));
}

// Ce qu'on lâche sur une page : ce que la palette y avait mis (spec), ou rien si ce n'est pas d'elle.
export function droppedOn(e) {
  const raw = e.dataTransfer.getData(DRAG);
  if (!raw) return null;
  e.preventDefault();
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

// --- Poser ---------------------------------------------------------------------------------------------------------------

// Une place libre pour un élément de cette taille ({ w, h }), à la grille, de haut en bas puis de gauche à droite : dans la
// première de ces zones ({ x, y, w, h }) où il tient. taken : les rectangles de ce qui est déjà posé. Rien s'il n'y en a pas.
export function freeSpot(size, taken, zones) {
  const w = size.w || 150;
  const tall = size.h || 52;
  const free = (x, y) => !taken.some((r) => x < r.x + r.w + GRID && x + w + GRID > r.x && y < r.y + r.h + GRID && y + tall + GRID > r.y);
  const up = (v) => Math.max(2 * GRID, Math.ceil(v / GRID) * GRID);
  for (const zone of zones) {
    for (let x = up(zone.x); x + w <= zone.x + zone.w - GRID; x += 2 * GRID) {
      for (let y = up(zone.y); y + tall <= zone.y + zone.h - GRID; y += GRID) {
        if (free(x, y)) return { x, y };
      }
    }
  }
  return null;
}

// Où arrive un élément de cette taille lâché en ce point : sous le pointeur, à la grille ; compté du coin de base.
export const dropSpot = (at, size, base = { x: 0, y: 0 }) => ({
  x: Math.max(0, snap(at.x - base.x - (size.w || 150) / 2, GRID)), y: Math.max(0, snap(at.y - base.y - 20, GRID)),
});

// --- Une variable de plus --------------------------------------------------------------------------------------------------

// L'accès à une variable qu'on vient de créer dans un VI, posé sur son diagramme, sous ce qui s'y trouve : une variable
// n'existe dans un VI que par ce qui s'en sert (doc.js, usesOf). À appeler dans un geste.
export function placeAccess(doc, v, access) {
  const low = doc.nodes.reduce((y, n) => Math.max(y, n.y + (n.h || 60)), 0);
  const leftmost = doc.nodes.reduce((x, n) => Math.min(x, n.x), Infinity);
  doc.addNode('var', snap(Number.isFinite(leftmost) ? leftmost : 60, GRID), snap(low + 40, GRID), { var: v.id, access });
}

// Demande le nom, le type, le rôle de ce qu'on crée : { name, type, role }, ou rien si l'on renonce. head : la ligne du haut ; now : ce
// que la question propose ; taken(nom) : ce qui empêche ce nom, ou rien. read : une règle la suivra (ruleedit.js, rules.js), qui ne
// lit qu'une valeur simple, et que le diagramme écrit.
function askNew({ title, okLabel, project, head = null, now, taken, read = false }) {
  const state = { role: 'indicator', ...now };
  const message = h('div', { class: 'field-error', role: 'alert' });
  const fits = (type) => onPanel(type) && (!read || !!readOf(type));
  return askForm({
    title, okLabel,
    build: (refresh) => {
      const { natures, items } = typeNatures(project, state.type);
      return [
        head,
        field('Nom', textInput('nv-name', state.name, (value) => {
          state.name = value.trim();
        })),
        typeFields(state.type, read ? natures.filter(([type]) => fits(type)) : natures, (type) => {
          state.type = type;
          refresh();
        }, items),
        read ? null : field('Rôle', select('nv-role', state.role, [['indicator', 'Indicateur'], ['control', 'Commande']], (value) => {
          state.role = value;
        }), 'Un indicateur : le diagramme l\'écrit, la fenêtre la montre. Une commande : la fenêtre la règle, le diagramme la lit.'),
        message,
      ];
    },
    submit: () => {
      const name = (document.querySelector('.dialog [data-key="nv-name"]')?.value ?? state.name).trim();
      const problem = !name ? 'Saisissez un nom.' : taken(name)
        || (!isConcrete(state.type) || !fits(state.type) ? `Ce type (${typeLabel(state.type)}) ne ${read ? 'se suit pas : il faut un booléen, un nombre, un texte ou une énumération' : 'se montre pas sur une IHM'}.` : '');
      if (problem) {
        message.textContent = problem;
        return undefined;
      }
      return { ...state, name };
    },
  });
}
// … une variable locale de plus pour ce VI, que l'IHM montrera, ou qu'une règle suivra (read, d'abord de ce type).
export const askVariable = (doc, where, read = '') => askNew({
  title: 'Créer une variable', okLabel: read ? 'Créer' : 'Créer et poser', project: doc.project, read: !!read,
  head: h('p', { class: 'dialog-text' }, `Variable locale ${where} `,
    ask('Son accès est posé sur le diagramme, sous le reste : une écriture pour un indicateur, une lecture pour une commande. Reliez-le à ce qui s\'en sert.', { label: 'Créer une variable' })),
  now: { name: doc.uniqueVariableName('variable'), type: read || 'f64' },
  taken: (name) => {
    const v = doc.findVariable(name);
    return v ? `« ${name} » est déjà une variable ${v.scope === 'global' ? 'du projet' : 'du VI'} : elle est dans la palette.` : '';
  },
});
// … une valeur de plus pour l'élément à soi qu'on compose (ownpage.js), qu'une règle suivra. names : celles qu'il a déjà.
export const askValue = (names, read) => askNew({
  title: 'Ajouter une valeur', okLabel: 'Ajouter', project: '', read: true, now: { name: '', type: read },
  taken: (name) => (names.includes(name) ? `Cet élément a déjà une valeur « ${name} ».` : ''),
});
