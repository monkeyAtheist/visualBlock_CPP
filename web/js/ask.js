// ask.js — le « ? » : ce qu'un réglage, un titre, un volet n'écrit pas à l'écran, à un clic.
//
// L'écran montre des noms et des valeurs. Ce qui s'explique tient derrière ce « ? » : au survol, le navigateur le dit ; au
// clic, une bulle s'ouvre à côté, qui se lit sans hâte et se referme au clic suivant, à Échap, ou dès qu'on passe à autre
// chose. topic : le sujet de l'aide (help.js) qui en dit plus long ; la bulle y mène.

import { h } from './util.js';
import { closeMenu, placeOverlay, installOverlay } from './dialogs.js';

let said = null;   // l'explication que montre la bulle ouverte : un second clic la referme

export function ask(text, { label = '', topic = '', quiet = false } = {}) {
  return h('button', {
    type: 'button', class: 'ask', title: text, 'aria-label': label ? `Explication : ${label}` : 'Explication',
    // Celui d'un réglage n'est pas un arrêt de Tab : on passe d'un champ au suivant, et le champ dit lui-même son
    // explication à un lecteur d'écran (son titre).
    tabindex: quiet ? '-1' : null,
    onclick: (e) => {
      e.preventDefault();   // dans le libellé d'un réglage : le clic n'est pas pour lui
      e.stopPropagation();
      const again = said === text;
      closeMenu();
      if (!again) open(e.currentTarget, text, topic);
    },
  }, '?');
}

// Un signe double ne commence pas une ligne, un guillemet n'en finit pas une : l'espace qui les tient ne se coupe pas.
export const bound = (text) => text.replace(/ (?=[:;!?»])/g, '\u00a0').replace(/« /g, '«\u00a0');

function open(from, text, topic) {
  const r = from.getBoundingClientRect();
  const bubble = h('div', { class: 'ask-bubble', role: 'note' }, h('p', {}, bound(text)),
    topic ? h('button', { type: 'button', class: 'link', onclick: async () => {
      closeMenu();
      // Chargée au clic : l'aide tient au workspace (store.js), et les champs d'une fiche (fields.js), qui se servent de ce
      // module, s'essaient aussi sans navigateur (tests/editeur.test.mjs).
      const { showHelp } = await import('./help.js');
      showHelp(topic);
    } }, 'En savoir plus') : null);
  placeOverlay(bubble, r.left - 12, r.bottom + 6);
  // Trop bas : au-dessus du « ? », plutôt que dessus.
  if (bubble.getBoundingClientRect().top < r.bottom) bubble.style.top = Math.max(4, r.top - 6 - bubble.offsetHeight) + 'px';
  said = text;
  installOverlay(bubble, {
    anchor: from,
    onClose: () => {
      said = null;
    },
  });
}
