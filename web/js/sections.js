// sections.js — ce qui se replie dans l'éditeur : les sections d'une fiche ou d'une page de réglages.
//
// Une section a un titre, qui la replie, et ce qu'elle contient. Ce qu'on replie le reste : le navigateur le retient sous la
// clé de la section, la même pour toutes les fiches qui l'ont (« Apparence » repliée l'est pour tous les éléments).
//
// Une page de réglages écrit ses sections (section). Une fiche se dessine d'un trait, titres (.insp-sub) et réglages à la
// suite : foldSheet la range une fois dessinée, chaque titre ouvrant sa section jusqu'au suivant. Ce qui ne revient à aucune
// (les boutons de l'élément entier, au bas de sa fiche) porte la classe insp-end.

import { h } from './util.js';
import { ask } from './ask.js';
import { helpButton } from './help.js';

const KEY = 'filaire.sections';
const kept = new Map();   // clé -> ouverte ou non, pour ce qu'on a replié ou déplié
try {
  for (const [key, open] of Object.entries(JSON.parse(localStorage.getItem(KEY) || '{}'))) kept.set(key, open === true);
} catch {
  kept.clear();
}

export const sectionOpen = (key, open = true) => (kept.has(key) ? kept.get(key) : open);

export function keepSection(key, open) {
  kept.set(key, open);
  try {
    localStorage.setItem(KEY, JSON.stringify(Object.fromEntries(kept)));
  } catch {
    // stockage indisponible : les sections reviendront comme au premier jour
  }
}

// La tête d'une section : son titre, qui la replie, puis ce qui est à sa droite. Le contenu est montré ou caché sur place,
// sans rien redessiner : un champ qu'on remplit ailleurs n'en sait rien.
function head(key, title, body, box, open, right) {
  const button = h('button', { type: 'button', class: 'sec-title', 'aria-expanded': String(open) },
    h('span', { class: 'sec-fold', 'aria-hidden': 'true' }), title);
  button.addEventListener('click', () => {
    const now = body.hidden;
    body.hidden = !now;
    box.classList.toggle('folded', !now);
    button.setAttribute('aria-expanded', String(now));
    keepSection(key, now);
  });
  body.hidden = !open;
  box.classList.toggle('folded', !open);
  return h('div', { class: 'sec-head' }, button, right);
}

// Une section : key, sous laquelle on retient si elle est ouverte ; son titre ; ce qu'elle contient.
//   open    ouverte la première fois (d'office), ou repliée ; ensuite, comme on l'a laissée
//   detail  en gris à côté du titre, et qui se lit encore quand elle est repliée : un nombre, un état
//   why     l'explication, derrière un « ? » ; topic : le sujet de l'aide, qu'ouvre un « ? » s'il n'y a pas d'explication
//   tools   des boutons, au bout de la ligne
//   fill    rend ce qu'elle contient, la première fois qu'on l'ouvre : pour une longue liste qui commence repliée
export function section(key, title, { open = true, detail = '', why = '', topic = '', tools = [], fill = null } = {}, ...children) {
  const box = h('section', { class: 'sec', dataset: { key: 'sec-' + key } });
  const body = h('div', { class: 'sec-body' }, children);
  if (fill) {
    if (sectionOpen(key, open)) body.append(...fill());
    else box.addEventListener('click', () => !body.childNodes.length && !body.hidden && body.append(...fill()));
  }
  box.append(head(key, [h('span', { class: 'sec-name' }, title), detail ? h('span', { class: 'sec-detail' }, detail) : null], body, box, sectionOpen(key, open),
    [why ? ask(why, { label: title, topic }) : topic ? helpButton(topic, title) : null, tools]), body);
  return box;
}

// La clé d'une section d'après son titre : ses mots, sans ce qui change d'une fiche à l'autre (un nombre, un nom entre
// guillemets, ce qui suit une virgule).
const keyOf = (title) => title.dataset.sec || title.textContent.replace(/[,«(\d].*$/su, '').trim().toLowerCase().replace(/\s+/g, '-');

const isTitle = (el) => el.nodeType === 1 && el.classList.contains('insp-sub');

// Range une fiche dessinée : root en contient les titres et les réglages, à la suite.
export function foldSheet(root) {
  let into = null;   // le contenu de la section ouverte par le dernier titre
  for (const el of [...root.childNodes]) {
    // Un groupe qui porte déjà son titre (une liste de broches) est une section à lui seul.
    const own = el.nodeType === 1 && !isTitle(el) && el.firstElementChild && isTitle(el.firstElementChild) ? el.firstElementChild : null;
    if (own) {
      const body = h('div', { class: 'sec-body' });
      body.append(...[...el.childNodes].filter((x) => x !== own));
      el.classList.add('sec');
      el.prepend(titled(own, body, el));
      el.append(body);
      into = null;
    } else if (isTitle(el)) {
      const box = h('section', { class: 'sec' });
      into = h('div', { class: 'sec-body' });
      root.insertBefore(box, el);
      box.append(titled(el, into, box), into);
    } else if (el.nodeType === 1 && el.classList.contains('insp-end')) into = null;
    else if (into) into.append(el);
  }
}

// Un titre de fiche, dans la tête de sa section. Ses boutons (le « ? » de l'aide) passent à côté : un bouton n'en contient
// pas d'autre. data-open="false" : une section qui commence repliée.
function titled(title, body, box) {
  const key = keyOf(title);
  const tools = [...title.querySelectorAll('button')];
  for (const b of tools) b.remove();
  box.dataset.sec = key;
  return head(key, title, body, box, sectionOpen(key, title.dataset.open !== 'false'), tools);
}
