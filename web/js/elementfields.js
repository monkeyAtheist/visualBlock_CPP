// elementfields.js — les réglages qu'une forme d'élément a en plus des autres : l'échelle d'un cadran, d'une barre, d'un
// réservoir, d'un bouton rotatif — son sens, ses graduations, ses zones de couleur, son repère —, la couleur d'un élément,
// le contour d'un voyant, la taille des chiffres d'un grand afficheur.
//
// Les deux fiches d'un élément s'en servent : celle d'un élément de face-avant (face.js) et celle d'un élément de vue
// (designer.js). Ce qu'une forme règle, le nom d'un réglage, ce qu'il dit et ce qu'il vaut d'office viennent de la table
// des éléments (resources/ihm.elements.json, que l'outil sert à /api/elements) : elle est lue une fois, au démarrage.

import { h, clamp } from './util.js';
import { api } from './api.js';
import { field, select, textInput } from './fields.js';
import { toast } from './dialogs.js';
import { rangeOf, numberOf, colorOf } from './scale.js';
import { scaleShown } from './elements.js';

let table = null;

// Lit la table. Sans elle, une fiche n'a pas ces réglages-ci : le reste de l'éditeur marche.
export async function loadElementTable() {
  try {
    table = await api.elements();
  } catch (e) {
    console.warn('La table des éléments ne se lit pas : ' + (e?.message || e));
  }
  return table;
}

// Une forme a-t-elle ce réglage ? Vrai tant qu'on ne sait pas.
export const formHas = (style, key) => !table?.forms?.[style] || (table.forms[style].keys || []).includes(key);

// Ce qu'un réglage vaut d'office pour une forme : ce que dit la forme, sinon ce que dit le réglage.
const defaultOf = (style, key) => table.forms[style]?.defaults?.[key] ?? table.keys[key]?.default;

// Les réglages que ce module pose dans une fiche, dans l'ordre où elle les montre.
const EXTRA = ['dir', 'color', 'shape', 'size', 'readout', 'scale', 'ticks', 'mark', 'zones'];

// Le choix d'une couleur : celles qui ont un nom, ou « Autre… », qui ouvre un champ où l'écrire (« #c00000 »). first : le
// nom de ce qu'on a sans rien choisir, ou rien si une couleur est due ; same : la couleur nommée qui est celle d'office
// (le vert d'un voyant) — elle n'a pas deux lignes. onPick(couleur) : '' pour celle d'office.
function colorControl(key, now, first, onPick, again, same = '') {
  const named = table.colors.filter(([id]) => id !== same);
  const shown = now === same ? '' : now;
  const custom = !!shown && !named.some(([id]) => id === shown);
  const choices = [...(first ? [['', first]] : []), ...named, ['#', 'Autre…']];
  const pick = select(key, custom ? '#' : shown, choices, (v) => onPick(v === '#' ? '#808080' : v));
  if (!custom) return pick;
  return h('span', { class: 'insp-color' }, pick, textInput(key + '-hex', shown, (v) => {
    const c = v.trim();
    if (c.startsWith('#') && colorOf(c)) onPick(c);
    else {
      toast('Une couleur s\'écrit « #c00000 », ou « #c00 ».', 'error');
      again();
    }
  }));
}

// Un nombre saisi : vide, il retire le réglage ; ce qui n'en est pas un est refusé, et le champ reprend ce qu'il montrait.
function numberControl(key, now, onPick, again, whole = null) {
  return textInput(key, now ?? '', (v) => {
    const n = Number(String(v).replace(',', '.'));
    if (v.trim() === '') onPick(null);
    else if (!Number.isFinite(n)) again();
    else onPick(whole ? clamp(Math.round(n), whole[0], whole[1]) : n);
  });
}

// Les zones de couleur d'une échelle : une ligne par zone — où elle commence, sa couleur — et de quoi en ajouter une.
function zonesField(it, prefix, set, again) {
  const info = table.keys.zones;
  const range = rangeOf(it.props);
  const zones = (Array.isArray(it.props.zones) ? it.props.zones : []).filter((z) => z && typeof z === 'object')
    .map((z) => ({ from: numberOf(z.from) ?? range.from, color: typeof z.color === 'string' && colorOf(z.color) ? z.color : 'red' }));
  const write = (next) => set({ zones: next.length ? [...next].sort((a, b) => a.from - b.from) : null });
  const patch = (k, change) => write(zones.map((z, j) => (j === k ? { ...z, ...change } : z)));
  const rows = zones.map((z, k) => h('div', { class: 'insp-zone' },
    numberControl(`${prefix}-zone-from-${k}`, String(z.from), (n) => (n === null ? again() : patch(k, { from: n })), again),
    colorControl(`${prefix}-zone-color-${k}`, z.color, '', (c) => patch(k, { color: c }), again),
    h('button', {
      type: 'button', class: 'mini', 'data-key': `${prefix}-zone-del-${k}`, title: 'Retirer cette zone', 'aria-label': 'Retirer cette zone',
      onclick: () => write(zones.filter((_, j) => j !== k)),
    }, '×')));
  // Une zone de plus : au-dessus de la dernière, à mi-chemin du haut de l'échelle ; la première, aux quatre cinquièmes.
  const add = () => {
    const top = zones.length ? Math.max(...zones.map((z) => z.from)) : null;
    const from = top === null ? range.from + 0.8 * (range.to - range.from) : (Math.min(top, range.to) + range.to) / 2;
    write([...zones, { from: Number(from.toPrecision(6)), color: 'red' }]);
  };
  return h('div', { class: 'insp-field', 'data-key': prefix + '-zones' },
    h('span', { class: 'insp-label has-tip', title: info.hint }, info.name),
    rows.length ? h('div', { class: 'insp-zone insp-zone-head' }, h('span', {}, info.of.from.name), h('span', {}, info.of.color.name), h('span', {})) : null,
    rows,
    h('div', { class: 'insp-actions' }, h('button', { type: 'button', 'data-key': prefix + '-zone-add', onclick: add }, '+ Zone')));
}

// Les réglages de plus d'un élément, pour sa fiche. it : { style, props, control } ; set(retouche) le règle — une clé à
// null retire le réglage ; prefix : le début du nom de chaque champ (« vi », « fa ») ; again() redessine la fiche, quand
// une saisie est refusée.
export function extraFields(it, { set, prefix, again }) {
  if (!table?.forms?.[it.style]) return [];
  const keys = table.forms[it.style].keys || [];
  const props = it.props || {};
  const yesNo = (k, now) => select(`${prefix}-${k}`, now ? '1' : '0', [['1', 'Oui'], ['0', 'Non']], (v) => set({ [k]: (v === '1') === (defaultOf(it.style, k) === true) ? null : v === '1' }));
  const build = {
    dir: () => select(`${prefix}-dir`, props.dir === 'v' ? 'v' : 'h', table.keys.dir.values, (v) => set({ dir: v === 'v' ? 'v' : null, w: null, h: null })),
    color: () => (it.style === 'led' || it.style === 'lit'
      ? colorControl(`${prefix}-color`, typeof props.color === 'string' ? props.color : '', 'Vert', (c) => set({ color: c || null }), again, 'green')
      : colorControl(`${prefix}-color`, typeof props.color === 'string' ? props.color : '', 'Celle du type', (c) => set({ color: c || null }), again)),
    shape: () => select(`${prefix}-shape`, props.shape === 'square' ? 'square' : 'round', table.keys.shape.values, (v) => set({ shape: v === 'square' ? 'square' : null })),
    size: () => numberControl(`${prefix}-size`, props.size, (n) => set({ size: n }), again, [table.keys.size.min, table.keys.size.max]),
    readout: () => yesNo('readout', props.readout !== false),
    scale: () => yesNo('scale', scaleShown(it.style, props)),
    ticks: () => (scaleShown(it.style, props) ? numberControl(`${prefix}-ticks`, props.ticks, (n) => set({ ticks: n || null }), again, [table.keys.ticks.min, table.keys.ticks.max]) : null),
    mark: () => numberControl(`${prefix}-mark`, props.mark, (n) => set({ mark: n }), again),
  };
  return EXTRA.filter((k) => keys.includes(k)).map((k) => {
    if (k === 'zones') return zonesField(it, prefix, set, again);
    const control = build[k]();
    return control ? field(table.keys[k].name, control, table.keys[k].hint) : null;
  });
}
