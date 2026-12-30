// findbar.js — la barre « Rechercher et remplacer » d'un fichier, au-dessus de son texte.
//
// Elle s'ouvre par Ctrl+F, ou Ctrl+H avec le remplacement ; ce qu'on y tape se cherche aussitôt. Entrée ou F3 : la place
// suivante ; Maj : la précédente ; Échap : la barre se ferme, la place trouvée reste choisie. Ce qu'on a cherché se retrouve
// d'un fichier à l'autre. « Tout remplacer » se défait d'un seul Ctrl+Z.

import { h, debounce } from './util.js';
import { toast } from './dialogs.js';
import { icon } from './icons.js';
import { pattern, matches, nearest, replaceAll, replacement } from './search.js';

export const lastSearch = { text: '', by: '', cased: false, word: false, regex: false };
const MOST = 20000;

// Les trois cases d'une recherche ; change() après chaque clic. prefix : le début de leur clé.
export function searchToggles(state, change, prefix) {
  return [['cased', 'Aa', 'Distinguer majuscules et minuscules'], ['word', 'Mot', 'Un mot entier'], ['regex', '.*', 'Expression régulière']].map(([key, text, title]) => {
    const button = h('button', {
      type: 'button', class: 'find-opt', 'data-key': prefix + key, title, 'aria-label': title, 'aria-pressed': String(state[key]),
      onclick: () => {
        state[key] = !state[key];
        button.setAttribute('aria-pressed', String(state[key]));
        change();
      },
    }, text);
    button.sync = () => button.setAttribute('aria-pressed', String(state[key]));
    return button;
  });
}

// code : la feuille (codeview.js) où l'on cherche ; shown(vrai ou faux) : la barre s'ouvre, se ferme.
export function findBar(code, shown = () => {}) {
  let list = [];
  let at = -1;
  let opened = false;

  const query = h('input', { type: 'text', class: 'field mono', 'data-key': 'find-text', placeholder: 'Rechercher', 'aria-label': 'Rechercher', spellcheck: 'false', autocomplete: 'off' });
  const by = h('input', { type: 'text', class: 'field mono', 'data-key': 'find-by', placeholder: 'Remplacer par', 'aria-label': 'Remplacer par', spellcheck: 'false', autocomplete: 'off' });
  const count = h('span', { class: 'find-count', role: 'status', 'data-key': 'find-count' });
  const toggles = searchToggles(lastSearch, () => {
    look(true);
    query.focus();
  }, 'find-');
  const tool = (name, title, action, key) => h('button', { type: 'button', class: 'find-btn', title, 'aria-label': title, 'data-key': key, onclick: action }, icon(name, 14));
  const replaceRow = h('div', { class: 'find-row' }, by,
    h('button', { type: 'button', class: 'mini', 'data-key': 'find-one', title: 'Remplacer cette place, et aller à la suivante (Entrée)', onclick: () => replaceOne() }, 'Remplacer'),
    h('button', { type: 'button', class: 'mini', 'data-key': 'find-all', title: 'Remplacer toutes les places du fichier', onclick: () => replaceEach() }, 'Tout remplacer'));
  const root = h('div', { class: 'fp-find', hidden: true, role: 'search' },
    h('div', { class: 'find-row' }, query, h('span', { class: 'find-opts' }, toggles), count,
      tool('prev', 'Place précédente (Maj+F3)', () => next(true), 'find-prev'), tool('next', 'Place suivante (F3)', () => next(), 'find-next'),
      tool('close', 'Fermer (Échap)', () => close(), 'find-close')),
    replaceRow);

  const compiled = () => pattern(lastSearch);

  function show() {
    const { error } = compiled();
    count.textContent = error || (!lastSearch.text ? '' : !list.length ? 'Aucun résultat' : `${at >= 0 ? at + 1 : '–'} sur ${list.length}${list.length >= MOST ? ' et plus' : ''}`);
    count.classList.toggle('bad', !!error || (!!lastSearch.text && !list.length));
    count.title = error || '';
  }

  // Cherche dans le texte tel qu'il est. go : va à la place la plus proche du curseur, sans prendre le clavier à la barre.
  function look(go) {
    list = matches(code.text(), compiled().re, MOST);
    at = -1;
    if (go && list.length) {
      at = nearest(list, code.input.selectionStart);
      code.select(list[at].from, list[at].to, { focus: false });
    } else at = list.findIndex((m) => m.from === code.input.selectionStart && m.to === code.input.selectionEnd);
    if (opened) code.setFinds(list, at);
    show();
  }

  function next(back = false) {
    if (!lastSearch.text) {
      open(false);
      return;
    }
    if (!opened || !list.length) list = matches(code.text(), compiled().re, MOST);
    at = nearest(list, back ? code.input.selectionStart : code.input.selectionEnd, back);
    if (at >= 0) code.select(list[at].from, list[at].to, { focus: !opened || document.activeElement === code.input });
    if (opened) code.setFinds(list, at);
    else if (at < 0) toast(compiled().error || `« ${lastSearch.text} » n'est pas dans ce fichier.`, 'error');
    show();
  }

  function replaceOne() {
    const { re } = compiled();
    if (!re) return;
    const here = list.find((m) => m.from === code.input.selectionStart && m.to === code.input.selectionEnd);
    if (here) {
      const text = replacement(code.text(), here, re, lastSearch.by, lastSearch.regex);
      code.edit({ from: here.from, to: here.to, text });
      list = matches(code.text(), re, MOST);
    }
    next();
  }

  function replaceEach() {
    const { re } = compiled();
    const change = re && replaceAll(code.text(), matches(code.text(), re, Infinity), re, lastSearch.by, lastSearch.regex);
    if (!change) return;
    code.edit({ ...change, a: change.from, b: change.from });
    look(false);
    toast(change.count === 1 ? 'Une place remplacée.' : `${change.count} places remplacées.`);
  }

  function open(withReplace) {
    const { selectionStart: a, selectionEnd: b } = code.input;
    const chosen = code.text().slice(a, b);
    if (chosen && !chosen.includes('\n') && chosen.length < 200 && !(lastSearch.regex && opened)) {
      lastSearch.text = chosen;
      lastSearch.regex = false;
    }
    opened = true;
    root.hidden = false;
    shown(true);
    replaceRow.hidden = !withReplace;
    query.value = lastSearch.text;
    by.value = lastSearch.by;
    for (const t of toggles) t.sync();
    look(false);
    code.reveal(code.input.selectionStart, true);   // la barre a poussé le texte vers le bas
    query.focus();
    query.select();
  }

  function close(focus = true) {
    if (!opened) return false;
    opened = false;
    root.hidden = true;
    shown(false);
    code.setFinds([], -1);
    if (focus) code.input.focus({ preventScroll: true });
    return true;
  }

  query.addEventListener('input', () => {
    lastSearch.text = query.value;
    look(true);
  });
  by.addEventListener('input', () => {
    lastSearch.by = by.value;
  });
  root.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') close();
    else if (e.key === 'Enter' && e.target === query) next(e.shiftKey);
    else if (e.key === 'Enter' && e.target === by) replaceOne();
    else return;
    e.preventDefault();
    e.stopPropagation();
  });

  return {
    root, open, close, next,
    get opened() { return opened; },
    // Le texte a changé sous la barre ouverte : elle le relit, sans bouger le curseur.
    update: debounce(() => {
      if (opened) look(false);
    }, 120),
  };
}
