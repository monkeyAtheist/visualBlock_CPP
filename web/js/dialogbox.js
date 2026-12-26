// dialogbox.js — les boîtes de dialogue d'un programme (0.61) : un message, une question, une saisie.
//
// Le programme les demande (les blocs « Message », « Question », « Saisir une valeur ») et attend la réponse. Deux pages
// les montrent, avec ce module : la fenêtre d'un programme à IHM (ihm.js), et la face-avant de l'éditeur pour un VI qu'on
// y exécute (face.js). Il ne dépend que de util.js : la fenêtre d'un programme n'a pas l'éditeur avec elle.

import { h } from './util.js';

// Ce qu'une saisie doit être quand le programme attend un nombre : ce que la boîte accepte, et ce qu'elle dit sinon.
export const CHECKS = {
  f64: [/^\s*[+-]?(\d+([.,]\d*)?|[.,]\d+)([eE][+-]?\d+)?\s*$/, 'Un nombre est attendu, par exemple 12 ou 3,5.'],
  i32: [/^\s*[+-]?(0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*)\s*$/, 'Un nombre entier est attendu, par exemple 12, -3 ou 0x1F.'],
};

// Ouvre une boîte dans « host », par-dessus ce qu'il montre. buttons : [libellé, action] ; le premier est celui de la
// touche Entrée, à droite. escape : ce que fait la touche Échap, s'il y a lieu. behind : ce qui ne se règle plus tant
// que la boîte est là. Rend { el, close } ; une action qui doit refermer la boîte appelle close.
export function openBox(host, { cls = '', heading, text, input = null, hint = null, buttons, escape = null, behind = null }) {
  const [first, ...others] = buttons;
  const form = h('form', { class: 'dialog prog-dialog ' + cls, role: 'dialog', 'aria-modal': 'true', 'aria-label': heading || text },
    heading ? h('h3', {}, heading) : null,
    h('p', { class: 'prog-text' }, text),
    input, hint,
    h('div', { class: 'dialog-actions' },
      others.map(([label, act]) => h('button', { class: 'btn', type: 'button', onclick: act }, label)).reverse(),
      h('button', { class: 'btn primary', type: 'submit' }, first[0])));
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    first[1]();
  });
  // Le clavier est à la boîte : une touche frappée n'agit pas sur ce qu'elle couvre (Suppr n'y retire rien, les flèches n'y
  // déplacent rien). Les raccourcis de la page qui la porte passent : Ctrl+E, Ctrl+S, F5 dans l'éditeur.
  form.addEventListener('keydown', (e) => {
    if (!(e.ctrlKey || e.metaKey || e.altKey) && !/^F\d+$/.test(e.key)) e.stopPropagation();
    if (e.key !== 'Escape') return;
    e.preventDefault();
    if (escape) escape();
  });
  const el = h('div', { class: 'prog-back' }, form);
  if (behind) behind.inert = true;
  host.append(el);
  (input || form.querySelector('button[type=submit]')).focus({ preventScroll: true });
  if (input) input.select();
  let open = true;
  return {
    el,
    close() {
      if (!open) return;
      open = false;
      el.remove();
      if (behind) behind.inert = false;
    },
  };
}

// La boîte d'une demande du programme. d : ce que l'état du programme en dit ({ id, kind, title, text, buttons, value,
// check, cancel }). answer(bouton, texte) est appelée une fois, quand on y a répondu : la boîte est alors refermée
// (bouton −1 : refermée par Échap, quand elle le permet).
export function programBox(host, d, answer, behind = null) {
  const labels = Array.isArray(d.buttons) && d.buttons.length ? d.buttons : ['OK'];
  const input = d.kind === 'input' ? h('input', { class: 'field prog-input', type: 'text', value: d.value || '', autocomplete: 'off', spellcheck: 'false' }) : null;
  const hint = input ? h('p', { class: 'prog-hint', role: 'alert' }) : null;
  let box = null;
  const reply = (button) => {
    box.close();
    answer(button, input ? input.value : '');
  };
  const validate = () => {
    const check = input && CHECKS[d.check];
    if (check && !check[0].test(input.value)) {
      hint.textContent = check[1];
      input.focus();
      input.select();
      return;
    }
    reply(0);
  };
  box = openBox(host, {
    heading: d.title, text: d.text || '', input, hint,
    buttons: [[labels[0], validate], ...labels.slice(1).map((label, k) => [label, () => reply(k + 1)])],
    escape: d.cancel ? () => reply(-1) : null,
    behind,
  });
  return box;
}
