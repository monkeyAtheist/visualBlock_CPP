// toolbox.js — la boîte à outils : le second volet de la colonne de gauche. Ce qu'on y prend dépend de la page affichée :
// les blocs d'un diagramme, les éléments d'une face-avant ou d'une vue web.
//
// Chaque module déclare la sienne (addToolbox) ; le volet montre celle qui va à la page affichée, sous son titre, avec son
// champ de recherche. Une page qui n'en a pas — les types, les variables globales — rend toute la colonne à l'arborescence.

import { on, emit } from './store.js';
import { heldIn } from './held.js';

const $ = (id) => document.getElementById(id);

const boxes = [];
let shown = null;              // celle que montre le volet
const queries = new Map();     // ce qu'on a tapé dans la recherche de chacune
const scrolls = new Map();     // où chacune en était de son défilement

// box :
//   id, title       son nom sous lequel on retient ce qu'on y cherche, et celui du volet
//   search          ce que dit son champ de recherche
//   when()          vraie quand la page affichée est à elle
//   draw(root, q)   la dessine dans root ; q : ce qu'on cherche, sans accent ni majuscule (plain), '' si rien
//   tools()         des boutons pour la tête du volet, s'il en faut
export function addToolbox(box) {
  boxes.push(box);
}

export const toolboxShown = () => shown;
export const plain = (text) => String(text).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

// Montre la boîte à outils de la page affichée, à jour.
export function renderToolbox() {
  const root = $('palette');
  if (heldIn($('palette-panel'), renderToolbox)) return;
  const box = boxes.find((b) => b.when()) || null;
  const search = $('palette-search');
  const turned = box !== shown;
  if (turned) {
    if (shown) scrolls.set(shown.id, root.scrollTop);
    shown = box;
    root.replaceChildren();
    if (box) {
      $('palette-title').textContent = box.title;
      search.placeholder = box.search;
      search.setAttribute('aria-label', box.search);
      search.value = queries.get(box.id) || '';
    }
    emit('toolbox');   // le volet paraît, disparaît ou change de nom (panels.js)
  }
  if (!box) return;
  $('palette-tools').replaceChildren(...(box.tools?.() || []).filter(Boolean));
  box.draw(root, plain(search.value.trim()));
  if (turned) root.scrollTop = scrolls.get(box.id) || 0;   // où on l'avait laissée, et non où en était l'autre
}

export function initToolbox() {
  $('palette-search').addEventListener('input', (e) => {
    if (shown) queries.set(shown.id, e.target.value);
    renderToolbox();
  });
  for (const name of ['active', 'state']) on(name, renderToolbox);
}
