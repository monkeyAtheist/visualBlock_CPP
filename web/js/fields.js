// fields.js — champs de saisie des propriétés : texte, liste, valeur d'un type donné, type et forme.
// Servent au panneau des propriétés et aux boîtes de dialogue.

import { h } from './util.js';
import { ask } from './ask.js';
import { barButton, barGroup } from './bar.js';
import { closeEditorPopups } from './editor.js';
import {
  isConcrete, splitType, makeType, formatValue, valueText, parseValue, isEditable, isMultiline, isUnarrayable, INT_BASES,
  hasItem, makeRef, withBase, ITEM_TYPES, isRealBase, enumValues, isGenericType, KEY_TYPES, makeDict,
} from './types.js';

export const SHAPES = [['0', 'Valeur simple'], ['1', 'Tableau'], ['2', 'Tableau à 2 dimensions']];

// Les formes proposées pour un type de ce nombre de dimensions : au-delà de deux, la sienne en plus.
export const shapesFor = (rank) => (rank > 2 ? [...SHAPES, [String(rank), `Tableau à ${rank} dimensions`]] : SHAPES);

// Le type des éléments d'une file d'attente ou d'un notificateur (0.33), et leur forme : deux listes.
// items : ce que ces éléments peuvent être ; les valeurs de base à défaut, les types du projet en plus (0.38).
export function itemSelects(type, keys, onChange, items = ITEM_TYPES) {
  const { base, item } = splitType(type);
  const element = splitType(item);
  const choose = select(keys[0], element.base, items, (v) => onChange(makeRef(base, withBase(v, item))));
  const shape = isUnarrayable(element.base) ? null
    : select(keys[1], String(element.rank), shapesFor(element.rank), (v) => onChange(makeRef(base, makeType(element.base, Number(v)))));
  return [choose, shape];
}

// Un dictionnaire (0.56) : sa clé, le type de ses valeurs et leur forme ; trois listes, la dernière nulle pour des valeurs qui
// ne forment pas de tableau. items : ce que ses valeurs peuvent être, comme les éléments d'une file. onRetype reçoit ce que
// fait le choix, une fonction du type du moment vers le nouveau : la page des globales l'applique au type tel qu'il est
// quand elle écrit, qui a pu changer depuis le dessin.
export function dictSelects(type, keys, onRetype, items = ITEM_TYPES) {
  const { key, item } = splitType(type);
  const value = splitType(item);
  const chooseKey = select(keys[0], key, KEY_TYPES, (v) => onRetype((now) => makeDict(v, splitType(now).item)));
  const choose = select(keys[1], value.base, items, (v) => onRetype((now) => makeDict(splitType(now).key, withBase(v, splitType(now).item))));
  const shape = isUnarrayable(value.base) ? null
    : select(keys[2], String(value.rank), shapesFor(value.rank),
      (v) => onRetype((now) => makeDict(splitType(now).key, makeType(splitType(splitType(now).item).base, Number(v)))));
  return [chooseKey, choose, shape];
}

// Les trois listes d'un dictionnaire dans une case de tableau (pages des globales et des types) : sa clé, puis ses valeurs
// et leur forme, l'une sous l'autre.
export function dictBox(chooseKey, choose, shape) {
  return h('div', { class: 'g-dict' },
    h('span', { class: 'g-items-of' }, 'clé'), chooseKey,
    h('span', { class: 'g-items-of', title: 'Les valeurs' }, '→'), choose,
    shape ? h('span', {}) : null, shape);
}

// Reconstruit un panneau sans faire perdre la main : le champ en cours de saisie (repéré par son
// attribut data-key) retrouve le focus, son texte et sa sélection.
export function rebuild(root, render) {
  const focused = root.contains(document.activeElement) ? document.activeElement : null;
  const keep = focused?.dataset.key
    ? { key: focused.dataset.key, value: focused.value, start: focused.selectionStart, end: focused.selectionEnd, text: focused.matches('input[type=text], textarea') }
    : null;
  if (focused) focused.suspended = true;   // son retrait ne vaut pas validation (voir textInput)
  if (focused?.classList.contains('cf-input')) closeEditorPopups();   // la liste de complétion du champ remplacé
  render(root);
  if (!keep) return;
  const el = root.querySelector(`[data-key="${keep.key}"]`);
  if (!el) return;
  if (keep.text) {
    el.value = keep.value;
    try {
      el.setSelectionRange(keep.start, keep.end);
    } catch { /* champ sans sélection */ }
    el.cfRefresh?.();   // un champ de code (editor.js) recolore le texte rendu
  }
  el.focus();
}

const FILLED = 'input, select, textarea';
const LONG_CHOICE = 18;   // ce qu'une liste montre d'un choix, à côté de son nom, dans une fiche de largeur ordinaire
let fields = 0;   // les réglages dessinés depuis l'ouverture : de quoi donner à chaque commande un identifiant que nulle autre n'a

// Un réglage : son nom à gauche, de quoi le changer à droite. hint : ce qu'il règle, derrière un « ? » que montre la ligne
// quand on s'en approche ; il se lit aussi au survol du nom et de la commande. shown : une indication qui dit un état, ou ce
// qui manque (« en ce moment… », « aucune macro… »), reste écrite sous la commande, comme un texte qui n'en est pas un.
// Une commande qui a besoin de place prend toute la largeur, son nom au-dessus : un texte de plusieurs lignes, une liste dont un
// choix ne tiendrait pas à côté du nom, ce qui porte la classe « broad », et un nom trop long pour deux lignes.
export function field(label, control, hint, shown = false) {
  const tip = hint && !shown && typeof hint === 'string' ? hint : null;
  const el = control && control.nodeType === 1 ? control : null;
  // Un choix par images (gallery) est fait de plusieurs boutons, chacun son nom au survol : le libellé n'est celui d'aucun, il
  // nomme leur groupe.
  const many = !!el && el.matches('.insp-gallery');
  if (many) el.setAttribute('aria-label', label);
  else if (tip && el && !el.title) el.title = tip;
  // Le nom désigne la commande, pas le « ? » qui la précède : un clic sur le nom y mène, et c'est lui qu'annonce un lecteur
  // d'écran ; avec ce que dit la case, si c'en est une (« Condition », « Continuer si vrai »).
  const own = el && (el.matches(FILLED) ? el : el.querySelector(FILLED));
  const broad = !!el && (String(label).length > 30 || el.matches('textarea, .broad') || !!el.querySelector('textarea, .broad')
    || [...(own?.options || [])].some((o) => o.text.length > LONG_CHOICE));
  if (own) {
    own.id ||= 'field-' + (++fields);
    const check = own.closest('.insp-check');
    if (check) check.id = own.id + '-check';
    if (!own.getAttribute('aria-label')) own.setAttribute('aria-labelledby', own.id + '-name' + (check ? ' ' + check.id : ''));
  }
  return h(many ? 'div' : 'label', { class: 'insp-field' + (broad ? ' broad' : ''), for: own?.id },
    h('span', { class: 'insp-name' }, h('span', { class: 'insp-label' + (tip ? ' has-tip' : ''), id: own ? own.id + '-name' : null, title: tip }, label),
      tip ? ask(tip, { label, quiet: true }) : null), control,
    hint && !tip ? h('span', { class: 'insp-hint' }, hint) : null);
}

// Un réglage fait de plusieurs commandes — des cases à cocher, des lignes qu'on ajoute et qu'on retire — : son nom au-dessus,
// sur toute la largeur. key : sa clé (data-key).
export function fieldGroup(key, label, hint, ...controls) {
  return h('div', { class: 'insp-field broad', role: 'group', 'aria-label': label, 'data-key': key },
    h('span', { class: 'insp-name' }, h('span', { class: 'insp-label' + (hint ? ' has-tip' : ''), title: hint || null }, label), hint ? ask(hint, { label, quiet: true }) : null), controls);
}

// Une ligne de la fiche qui n'est pas un réglage : un compte, un état, ce qui manque. Quelques mots ; ce qui les explique
// tient derrière un « ? » (ask.js), à côté du texte et non dedans. key : sa clé (data-key) ; warn : quelque chose ne va pas.
export function remark(key, text, why = '', { warn = false, topic = '' } = {}) {
  const said = h('p', { class: 'insp-hint' + (warn ? ' warn' : ''), 'data-key': key || null, title: why || null }, text);
  return why ? h('div', { class: 'insp-said' }, said, ask(why, { label: text, topic })) : said;
}

// Les boutons d'une liste qui se règle ligne à ligne — des écrans, des onglets, des colonnes, des branches, des menus — : une
// rangée, en groupes (bar.js, barGroup) : ajouter, déplacer, retirer.
export const listTools = (...groups) => h('div', { class: 'insp-tools' }, groups.filter(Boolean));

// Les boutons d'une fiche qui rangent plusieurs éléments choisis, d'après les groupes d'un menu (viewgeom.js,
// arrangeGroups) : les mêmes gestes, sous les mêmes noms, une rangée par groupe — les trois repères en X, les trois en Y,
// répartir, même taille. Des pictogrammes : le nom de chacun se lit au survol. Un geste qui n'aurait rien à faire n'a pas
// de bouton.
export function arrangeButtons(groups) {
  const row = (lines) => {
    const live = lines.filter((line) => !line.disabled);
    return live.length ? barGroup('', live.map((line) => barButton(line.key, line.label, { icon: line.icon, onclick: line.action }))) : null;
  };
  return [h('div', { class: 'insp-sub' }, 'Ranger'),
    h('div', { class: 'insp-arrange' }, [row(groups.sides.slice(0, 3)), row(groups.sides.slice(3)), row(groups.spreads), row(groups.sizes)])];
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

// Un choix par images : un bouton par valeur, son dessin dessus, son nom au survol et pour un lecteur d'écran. choices :
// [[valeur, nom, dessin (un nœud)]] ; value : celle du moment, ou rien de ce qui est proposé. Au clavier, comme des boutons
// d'option : Tab s'arrête sur un seul, les flèches passent de l'un à l'autre. Chaque bouton a sa clé, « clé-valeur ».
export function gallery(key, value, choices, onCommit) {
  const known = choices.some(([v]) => v === value);
  const root = h('div', { class: 'insp-gallery', role: 'radiogroup', 'data-key': key });
  choices.forEach(([v, name, drawing], k) => {
    root.append(h('button', {
      type: 'button', role: 'radio', class: v === value ? 'on' : '', 'data-key': `${key}-${v || 'none'}`, title: name, 'aria-label': name,
      'aria-checked': String(v === value), tabindex: v === value || (!known && k === 0) ? '0' : '-1',
      onclick: () => {
        if (v !== value) onCommit(v);
      },
      onkeydown: (e) => {
        const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
        if (!step) return;
        e.preventDefault();
        const next = root.children[(k + step + choices.length) % choices.length];
        next.focus();   // la fiche redessinée rend le clavier au bouton qui l'avait : celui qu'on vient de choisir
        next.click();
      },
    }, drawing));
  });
  return root;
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
  // Une énumération (0.39) : la liste des noms de ses valeurs. Une valeur qu'elle n'a plus reste visible.
  const named = splitType(type).rank ? null : enumValues(type);
  if (named) {
    const current = value ?? named[0]?.id ?? '';
    const options = named.map((v) => [v.id, v.name]);
    if (!named.some((v) => v.id === current)) options.push([current, formatValue(type, current)]);
    return select(key, current, options, onCommit);
  }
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
  if (isRealBase(type) && !intBase) el.inputMode = 'decimal';
  return el;
}

// Base d'affichage d'un entier : décimal, hexadécimal ou binaire.
export function intBaseField(key, base, onCommit) {
  return field('Affichage', select(key, base || '', INT_BASES, onCommit),
    'Hexadécimal : 0x0FFF ; binaire : 0b0101_1010 ; un entier négatif s\'y montre par le motif de ses bits (32 pour un I32, 8 pour un I8). '
    + 'Une valeur se saisit dans l\'une ou l\'autre base, quel que soit l\'affichage.');
}

// Type d'une variable : sa nature (flottant, entier…) et sa forme (valeur simple, tableau).
// natures : [valeur, libellé] ; la valeur « auto » désigne le type automatique, qui n'a pas de forme.
export function typeFields(type, natures, onChange, items = ITEM_TYPES) {
  const { base, rank } = splitType(type);
  // Un type générique d'une entrée ou d'une sortie de VI (0.55) se choisit comme un type, avec sa forme : T, un tableau de T.
  const concrete = isConcrete(type) || isGenericType(type);
  // Une matrice (0.19), une session d'instrument (0.30), une référence (0.33) ne forment pas de tableau :
  // pas de forme à choisir. Une file d'attente, un notificateur : le type de leurs éléments, et leur forme.
  const fields = [field('Type', select('dataType', concrete ? base : 'auto', natures, (v) => onChange(v === 'auto' ? 'auto' : withBase(v, type))))];
  if (concrete && hasItem(base)) {
    const [choose, shape] = itemSelects(type, ['itemType', 'itemShape'], onChange, items);
    fields.push(field('Éléments', choose));
    if (shape) fields.push(field('Forme des éléments', shape));
  } else if (concrete && base === 'dict') {
    // Un dictionnaire (0.56) : sa clé, ses valeurs et leur forme.
    const [chooseKey, choose, shape] = dictSelects(type, ['keyType', 'itemType', 'itemShape'], (make) => onChange(make(type)), items);
    fields.push(field('Clé', chooseKey, 'Une chaîne, ou un entier.'));
    fields.push(field('Valeurs', choose));
    if (shape) fields.push(field('Forme des valeurs', shape));
  } else if (concrete && !isUnarrayable(base)) {
    fields.push(field('Forme', select('shape', String(rank), shapesFor(rank), (v) => onChange(makeType(base, Number(v))))));
  }
  return fields;
}
