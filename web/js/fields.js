// fields.js — champs de saisie des propriétés : texte, liste, valeur d'un type donné, type et forme.
// Servent au panneau des propriétés et aux boîtes de dialogue.

import { h } from './util.js';
import {
  isConcrete, splitType, makeType, formatValue, valueText, parseValue, isEditable, isMultiline, INT_BASES,
} from './types.js';

export const SHAPES = [['0', 'Valeur simple'], ['1', 'Tableau'], ['2', 'Tableau à 2 dimensions']];

// Reconstruit un panneau sans faire perdre la main : le champ en cours de saisie (repéré par son
// attribut data-key) retrouve le focus, son texte et sa sélection.
export function rebuild(root, render) {
  const focused = root.contains(document.activeElement) ? document.activeElement : null;
  const keep = focused?.dataset.key
    ? { key: focused.dataset.key, value: focused.value, start: focused.selectionStart, end: focused.selectionEnd, text: focused.matches('input[type=text], textarea') }
    : null;
  if (focused) focused.suspended = true;   // son retrait ne vaut pas validation (voir textInput)
  render(root);
  if (!keep) return;
  const el = root.querySelector(`[data-key="${keep.key}"]`);
  if (!el) return;
  if (keep.text) {
    el.value = keep.value;
    try {
      el.setSelectionRange(keep.start, keep.end);
    } catch { /* champ sans sélection */ }
  }
  el.focus();
}

export function field(label, control, hint) {
  return h('label', { class: 'insp-field' }, h('span', { class: 'insp-label' }, label), control,
    hint ? h('span', { class: 'insp-hint' }, hint) : null);
}

// La valeur est validée quand le champ perd le focus, ou à la touche Entrée, si elle a changé.
//
// On ne s'en remet pas à l'événement « change » du navigateur : un champ reconstruit pendant la saisie
// (le panneau des propriétés se redessine à chaque vérification du projet) reçoit son texte par
// programme, et le navigateur ne le tient alors plus pour modifié. Le champ que l'on s'apprête à
// remplacer est marqué « suspended » : son retrait ne valide rien.
export function textInput(key, value, onCommit, multiline = false) {
  const el = h(multiline ? 'textarea' : 'input', { class: 'field', 'data-key': key, spellcheck: 'false', autocomplete: 'off', rows: multiline ? 3 : null });
  if (!multiline) el.type = 'text';
  el.value = value;
  let committed = String(value);
  el.addEventListener('blur', () => {
    if (el.suspended || el.value === committed) return;
    committed = el.value;
    onCommit(el.value);
  });
  if (!multiline) {
    el.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') el.blur();
    });
  }
  return el;
}

export function select(key, value, options, onCommit) {
  const el = h('select', { class: 'field', 'data-key': key },
    options.map(([v, label]) => h('option', { value: v, selected: v === value ? true : null }, label)));
  el.value = value;
  el.addEventListener('change', () => onCommit(el.value));
  return el;
}

// Champ adapté au type d'une valeur (constante, valeur initiale d'une variable, paramètre).
// onInvalid : appelé quand la saisie ne convient pas au type, pour réafficher la valeur précédente.
// onText : si elle est donnée, un champ de texte lui remet la saisie telle quelle au lieu de la lire.
// C'est alors à l'appelant de la lire, avec le type que la valeur aura quand il l'écrira : celui du
// champ est le type du dernier dessin, qui peut avoir changé depuis (page des variables globales).
// intBase : base d'affichage d'un entier (« hex », « bin ») ; la saisie admet toujours les trois.
export function valueField(key, type, value, onCommit, onInvalid = () => {}, onText = null, intBase = '') {
  if (type === 'bool') {
    const box = h('input', { type: 'checkbox', 'data-key': key });
    box.checked = !!value;
    const text = h('span', {}, box.checked ? 'Vrai' : 'Faux');
    box.addEventListener('change', () => {
      text.textContent = box.checked ? 'Vrai' : 'Faux';
      onCommit(box.checked);
    });
    return h('span', { class: 'insp-check' }, box, text);
  }
  if (!isEditable(type)) return h('span', { class: 'insp-static' }, formatValue(type, value, intBase));   // affiché, non modifiable ici
  const el = textInput(key, valueText(type, value, intBase), (text) => {
    if (onText) {
      onText(text);
      return;
    }
    const parsed = parseValue(type, text);
    if (!parsed.ok) {
      onInvalid();
      return;
    }
    onCommit(parsed.value);
  }, isMultiline(type));
  if (type === 'f64' || (type === 'i32' && !intBase)) el.inputMode = 'decimal';
  return el;
}

// Base d'affichage d'un entier : décimal, hexadécimal ou binaire.
export function intBaseField(key, base, onCommit) {
  return field('Affichage', select(key, base || '', INT_BASES, onCommit),
    'Hexadécimal : 0x0FFF ; binaire : 0b0101_1010 ; un entier négatif s\'y montre par son motif de 32 bits. '
    + 'Une valeur se saisit dans l\'une ou l\'autre base, quel que soit l\'affichage.');
}

// Type d'une variable : sa nature (flottant, entier…) et sa forme (valeur simple, tableau).
// natures : [valeur, libellé] ; la valeur « auto » désigne le type automatique, qui n'a pas de forme.
export function typeFields(type, natures, onChange) {
  const { base, rank } = splitType(type);
  const concrete = isConcrete(type);
  // Une matrice (0.19) ne forme pas de tableau : elle n'a pas de forme à choisir.
  const fields = [field('Type', select('dataType', concrete ? base : 'auto', natures, (v) => onChange(v === 'auto' ? 'auto' : makeType(v, v === 'mat' ? 0 : rank))))];
  if (concrete && base !== 'mat') {
    const shapes = rank > 2 ? [...SHAPES, [String(rank), `Tableau à ${rank} dimensions`]] : SHAPES;
    fields.push(field('Forme', select('shape', String(rank), shapes, (v) => onChange(makeType(base, Number(v))))));
  }
  return fields;
}
