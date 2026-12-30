// rubrics.js — la colonne de gauche d'une page de réglages : le champ qui en cherche un, et les rubriques, par groupes.
//
// Elle ne connaît aucun réglage. La page lui donne ses rubriques et, pendant une recherche, combien de leurs réglages y
// répondent ; elle rend son élément, et dit ce qu'on y a choisi ou tapé. Un texte se cherche sans accents ni majuscules, mot
// par mot : « edition lien » trouve « Édition de liens ».

import { h } from './util.js';
import { icon } from './icons.js';

const plain = (text) => String(text).normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

// De quoi reconnaître ce que l'on cherche : une fonction qui dit si un texte en a tous les mots. Rien de cherché : nul.
export function finder(query) {
  const words = plain(query || '').split(/[\s']+/).filter(Boolean);
  if (!words.length) return null;
  return (text) => {
    const t = plain(text);
    return words.every((w) => t.includes(w));
  };
}

// La colonne :
//   label     son nom, pour un lecteur d'écran ;
//   groups    [{ label, items: [{ id, label, icon, found }] }] — found : le nombre de réglages trouvés, pendant une recherche ;
//   current   la rubrique montrée ; query : ce qu'on cherche ; hint : ce que dit le champ vide ;
//   onSelect(id), onQuery(texte) ;
//   onEnter() à la touche Entrée du champ.
export function rubrics({ label, groups, current, query = '', hint = 'Rechercher un réglage', onSelect, onQuery, onEnter }) {
  const searching = !!finder(query);
  const clear = () => {
    input.value = '';
    input.focus();
    onQuery('');
  };
  const input = h('input', {
    type: 'text', class: 'field', 'data-key': 'rub-query', value: query, placeholder: hint, 'aria-label': hint, spellcheck: 'false', autocomplete: 'off',
    oninput: (e) => onQuery(e.target.value),
    onkeydown: (e) => {
      if (e.key === 'Enter') onEnter?.();
      else if (e.key === 'Escape' && query) clear();
      else if (e.key === 'ArrowDown') list.querySelector('.rub-item[tabindex="0"]')?.focus();
      else return;
      e.preventDefault();
      e.stopPropagation();
    },
  });
  const item = (it) => {
    const shown = !searching && it.id === current;
    return h('button', {
      type: 'button', class: 'rub-item' + (searching && !it.found ? ' none' : ''), 'data-key': 'rub-' + it.id, 'aria-current': shown ? 'true' : null,
      tabindex: it.id === current ? '0' : '-1', onclick: () => onSelect(it.id),
    }, it.icon ? icon(it.icon, 15) : null, h('span', { class: 'rub-name' }, it.label), searching && it.found ? h('span', { class: 'rub-found' }, String(it.found)) : null);
  };
  const list = h('div', { class: 'rub-list' }, groups.filter((g) => g.items.length).map((g) => h('div', { class: 'rub-group', role: 'group', 'aria-label': g.label },
    h('div', { class: 'rub-head' }, g.label), g.items.map(item))));
  // Les flèches passent d'une rubrique à l'autre, et la montrent.
  list.addEventListener('keydown', (e) => {
    const all = [...list.querySelectorAll('.rub-item')];
    const at = all.indexOf(e.target.closest('.rub-item'));
    const to = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: all.length - 1 }[e.key];
    if (to === undefined || at < 0) return;
    e.preventDefault();
    const next = all[Math.min(Math.max(to, 0), all.length - 1)];
    next.focus();
    if (next !== all[at]) next.click();
  });
  return h('nav', { class: 'rub', 'aria-label': label },
    h('div', { class: 'rub-search' }, icon('search', 14), input,
      query ? h('button', { type: 'button', class: 'rub-clear', 'data-key': 'rub-clear', title: 'Effacer la recherche', 'aria-label': 'Effacer la recherche', onclick: clear }, icon('close', 12)) : null),
    list);
}
