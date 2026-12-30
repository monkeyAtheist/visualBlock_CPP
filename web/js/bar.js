// bar.js — la barre d'une vue ou d'une page : une seule ligne, des groupes séparés d'un trait, des pictogrammes.
//
// Toutes les barres de l'éditeur ont le même ordre : ce que la page montre (ses modes), ce qu'on y fait, puis, à droite,
// comment on le regarde, le dossier, et le « ? » de l'aide. Un bouton est un pictogramme (icons.js) ; son nom se lit au
// survol et par un lecteur d'écran. Une action propre à la page, qu'on ne devine pas à son dessin, garde son nom à côté
// (text). Un bouton n'est jamais seul entre deux autres qui n'ont rien à voir avec lui : il est dans un groupe, ou dans un
// menu.

import { h } from './util.js';
import { icon } from './icons.js';

// La barre : label, ce qu'elle est pour un lecteur d'écran ; ses groupes, de gauche à droite. Une page qui les refait la
// crée vide.
export const viewBar = (label, ...groups) => fillBar(h('div', { class: 'page-bar', role: 'toolbar', 'aria-label': label }), ...groups);

// Ce que la barre montre à présent. Rien (null) ne laisse pas de trace : une barre écrit ses groupes d'un trait, avec leurs
// conditions.
export function fillBar(bar, ...groups) {
  bar.replaceChildren(...groups.flat(Infinity).filter(Boolean));
  return bar;
}

// Des boutons qui vont ensemble, sous un nom que dit un lecteur d'écran.
export function barGroup(label, ...tools) {
  const kept = tools.flat(Infinity).filter(Boolean);
  return kept.length ? h('div', { class: 'bar-group', role: 'group', 'aria-label': label || null }, kept) : null;
}

// Un bouton. key : sa clé (data-key), par où un essai le trouve ; id s'il en faut un.
//   icon    son pictogramme ; sans lui, son nom s'écrit
//   text    vrai : son nom à côté du pictogramme ; une chaîne : ce nom-là, plus court que celui du survol
//   title   ce qu'il fait, au survol, sous son nom ; hint : son raccourci
//   on      un bouton à deux états : enfoncé ou non ; menu : il ouvre un menu (onclick le montre), un chevron le dit
//   danger  il retire quelque chose
export function barButton(key, label, {
  id = null, icon: name = '', text = false, title = '', hint = '', off = false, on = null, menu = false, primary = false, danger = false, onclick,
} = {}) {
  const written = text === true || !name ? label : text;
  const said = label + (hint ? ` (${hint})` : '');
  return h('button', {
    type: 'button', id, class: 'tb' + (name && !written ? ' ic' : '') + (primary ? ' primary' : '') + (on ? ' on' : '') + (menu ? ' has-menu' : '') + (danger ? ' danger' : ''),
    'data-key': key, title: title ? `${said} : ${title}` : said, 'aria-label': written ? null : label,
    'aria-pressed': on === null ? null : String(!!on), 'aria-haspopup': menu ? 'menu' : null, disabled: off ? true : null, onclick,
  }, name ? icon(name) : null, written ? h('span', {}, written) : null, menu ? icon('caret', 10) : null);
}

// Un état qui dure, à cocher : une vraie case, sous l'apparence d'un bouton qui reste enfoncé. Mêmes réglages qu'un bouton ;
// change(vrai ou faux) : ce qu'elle fait.
export function barCheck(key, label, checked, { id = null, icon: name = '', text = false, title = '', off = false, change } = {}) {
  const written = text === true || !name ? label : text;
  return h('label', { class: 'tb bar-check' + (name && !written ? ' ic' : ''), title: title ? `${label} : ${title}` : label },
    h('input', { type: 'checkbox', id, 'data-key': key, 'aria-label': label, checked: checked ? true : null, disabled: off ? true : null, onchange: (e) => change(e.target.checked) }),
    name ? icon(name) : null, written ? h('span', {}, written) : null);
}

// Ce que la page montre, un mode à la fois. list : [clé, nom, explication, marque] ; marque : un élément de plus après le nom
// (le point d'un texte pas encore enregistré). cls : une classe de plus, pour qui les cherche.
export const barModes = (key, label, list, current, pick, cls = '') => h('div', { class: ('seg ' + cls).trim(), role: 'tablist', 'aria-label': label },
  list.map(([id, name, title, mark]) => h('button', {
    type: 'button', class: 'tb' + (id === current ? ' on' : ''), role: 'tab', 'aria-selected': String(id === current), title: title || null, 'data-key': key, 'data-pane': id,
    onclick: () => pick(id),
  }, name, mark || null)));

// Ce qui suit est poussé au bout de la barre.
export const barGap = () => h('span', { class: 'bar-gap' });
