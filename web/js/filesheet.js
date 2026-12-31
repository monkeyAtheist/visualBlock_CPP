// filesheet.js — la fiche de droite quand un fichier de code est affiché : ce qu'il définit, dans l'ordre du texte (un clic y
// mène), et ce qu'il est. La ligne de la fonction où est le curseur est marquée.

import { h } from './util.js';
import { on, activePage, openFile } from './store.js';
import { pageSymbols, included, textsOf } from './codeindex.js';
import { includes } from './outline.js';
import { lastPart, isHeaderName, isSourceName, extensionOf } from './skeletons.js';
import { renderEntrySheet } from './libsheet.js';

const GLYPH = { function: 'ƒ', class: 'C', struct: 'S', union: 'U', enum: 'E', type: 'T', macro: '#', variable: 'v', field: 'v', value: '=', namespace: '{}' };
const NAME = {
  function: 'fonction', class: 'classe', struct: 'structure', union: 'union', enum: 'énumération', type: 'type', macro: 'macro', variable: 'variable', field: 'membre',
  value: 'valeur', namespace: 'espace de noms',
};
// Ce qu'est un fichier d'après son nom : sous son titre, comme un bloc y dit sa catégorie.
const kindOf = (name) => (isHeaderName(name) ? 'En-tête' : isSourceName(name) ? (extensionOf(name) === 'c' ? 'Source C' : 'Source C++') : 'Fichier texte');
let wanted = '';          // ce qu'on tape au-dessus de la liste
let current = null;       // { page, symbol } : où est le curseur

on('file-caret', ({ page, symbol }) => {
  current = { page, symbol };
  mark();
});

// La ligne de la fonction où l'on est.
function mark() {
  const list = document.querySelector('#inspector .sym-list');
  if (!list) return;
  const at = current?.page === activePage() && current.symbol ? String(current.symbol.at) : '';
  for (const row of list.querySelectorAll('.sym-row')) {
    const here = at !== '' && row.dataset.at === at;
    if (here && !row.classList.contains('active')) row.scrollIntoView({ block: 'nearest' });
    row.classList.toggle('active', here);
  }
}

function symbolRow(page, s) {
  const inside = s.member || (s.kind === 'value');
  return h('button', {
    type: 'button', class: 'sym-row' + (s.decl ? ' decl' : ''), 'data-key': `sym-${s.at}`, dataset: { at: String(s.at), kind: s.kind }, style: inside ? { paddingLeft: '22px' } : null,
    title: `${s.text}\n${NAME[s.kind]}${s.decl ? ', déclarée ici' : ''}, ligne ${s.line}`,
    onclick: () => page.view?.code.select(s.at, s.at + s.name.length),
  }, h('span', { class: 'sym-kind', 'aria-hidden': 'true' }, GLYPH[s.kind]), h('span', { class: 'sym-name' }, inside ? s.name : s.short), h('span', { class: 'sym-line' }, String(s.line)));
}

export function renderFileSheet(root, page, titleLine) {
  if (renderEntrySheet(root, page, titleLine)) return;      // la fiche d'une bibliothèque, ouverte depuis l'explorateur
  root.append(titleLine(lastPart(page.file), 'editeurcode', 'l\'éditeur de code'),
    h('p', { class: 'insp-kind' }, `${kindOf(page.file)} du projet « ${page.project} »`));
  if (!page.loaded) return;
  const all = pageSymbols(page);
  const list = h('div', { class: 'sym-list' });
  const draw = () => {
    const word = wanted.trim().toLowerCase();
    // Sans rien chercher, les membres et les valeurs d'une énumération restent dans leur type.
    const kept = all.filter((s) => (word ? s.full.toLowerCase().includes(word) : !['field', 'value', 'namespace'].includes(s.kind)));
    list.replaceChildren(...kept.slice(0, 2000).map((s) => symbolRow(page, s)));
    if (!kept.length) list.append(h('div', { class: 'insp-hint' }, all.length ? 'Rien de ce nom.' : 'Ni fonction ni type dans ce fichier.'));
    mark();
  };
  if (all.length > 7 || wanted) {
    const find = h('input', { type: 'search', class: 'field', 'data-key': 'sym-find', value: wanted, placeholder: 'Rechercher dans ce fichier', 'aria-label': 'Rechercher une fonction, un type', spellcheck: 'false', autocomplete: 'off' });
    find.addEventListener('input', () => {
      wanted = find.value;
      draw();
    });
    root.append(h('div', { class: 'sym-find' }, find));
  }
  root.append(h('h3', { class: 'insp-sub' }, 'Fonctions et types'), list);
  draw();

  // Les fichiers du projet qu'il inclut ; ceux qui l'incluent.
  const link = (name) => h('button', { type: 'button', class: 'sym-row file', 'data-key': `sym-${name}`, title: `code/${name}`, onclick: () => openFile(page.project, name) }, h('span', { class: 'sym-name' }, name));
  const uses = [...new Set(includes(page.text).map((i) => included(page.project, page.file, i.name)).filter(Boolean))];
  const users = !isHeaderName(page.file) ? [] : [...textsOf(page.project)].filter(([name, text]) => name !== page.file && text.includes(lastPart(page.file))
    && includes(text).some((i) => included(page.project, name, i.name) === page.file)).map(([name]) => name);
  if (uses.length) root.append(h('h3', { class: 'insp-sub' }, 'Il inclut'), h('div', { class: 'sym-files' }, uses.map(link)));
  if (users.length) root.append(h('h3', { class: 'insp-sub' }, 'Inclus par'), h('div', { class: 'sym-files' }, users.map(link)));
  const bytes = new TextEncoder().encode(page.text).length;
  root.append(h('h3', { class: 'insp-sub' }, 'Fichier'), h('div', { class: 'insp-hint', 'data-key': 'file-facts' },
    `${page.text.split('\n').length} lignes, ${bytes < 10000 ? bytes + ' octets' : Math.round(bytes / 1000).toLocaleString('fr') + ' Ko'}, en UTF-8.`));
}
