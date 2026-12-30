// libraries.js — l'explorateur de bibliothèques C/C++ : la boîte à outils d'un fichier de code (toolbox.js). Un arbre : les
// fonctions du projet, les extraits de code (snippets.js, ownsnippets.js), les convertisseurs (aidsheet.js), puis les fiches des
// bibliothèques (libdata.js) ; et leur recherche. Un clic ouvre la fiche, à droite (libsheet.js) ; un double-clic insère l'appel
// au curseur ; on peut aussi le glisser dans le texte.

import { h } from './util.js';
import { on, activePage } from './store.js';
import { addToolbox, renderToolbox } from './toolbox.js';
import { section, sectionOpen, keepSection } from './sections.js';
import { setPanel, foldPanel } from './panels.js';
import { headerFunctions, includeName, isSource, knownStamp, speaksC } from './codeindex.js';
import { librariesFor, searchEntries, entriesNamed, entryNamed } from './libdata.js';
import { ownEntry, callText, entryAt } from './libcall.js';
import { snippetsFor } from './snippets.js';
import { ownEntries, snippetsError } from './ownsnippets.js';
import { CONVERTERS } from './aidsheet.js';
import { KINDS, aroundOf, openEntry, shownEntry, insertEntry, dropped } from './libsheet.js';

const MOST = 200;            // fiches montrées d'une recherche
const banks = new Map();     // langue (« c », « cpp ») → { libraries, entries }, une fois lues ; ou l'erreur
let drawn = { key: '', root: null };
let dragged = null;          // la fiche qu'on glisse

const codePage = () => (activePage()?.kind === 'file' && isSource(activePage().file) ? activePage() : null);
const languageOf = (page) => (speaksC(page) ? 'c' : 'cpp');

// Les bibliothèques de la langue d'un fichier, si on les a lues ; sinon, les lit et redessine.
export function librariesOf(page) {
  const id = languageOf(page);
  if (!banks.has(id)) {
    banks.set(id, null);
    librariesFor({ c: id === 'c' }).then((bank) => {
      banks.set(id, bank);
      renderToolbox();
      for (const fn of waiting.splice(0)) fn();
    }, (err) => {
      banks.set(id, { error: err.message });
      renderToolbox();
    });
  }
  return banks.get(id)?.entries ? banks.get(id) : null;
}
const waiting = [];
export function whenLibraries(page, fn) {
  if (librariesOf(page)) fn();
  else waiting.push(fn);
}

// Les fiches des fonctions du projet : une par fonction ou macro de ses en-têtes. Les mêmes tant que rien n'a changé : la fiche
// ouverte garde ce qu'on y a écrit.
const own = new Map();       // projet → { stamp, version, entries, groups } ; version : avance quand la liste change
function ownGroups(page) {
  const { project } = page;
  let kept = own.get(project);
  if (!kept || kept.stamp !== knownStamp()) {
    const before = kept?.entries || new Map();
    const entries = new Map();
    const groups = headerFunctions(project).map(({ file, list }) => ({
      name: file,
      entries: list.map(({ symbol, what }) => {
        const key = `${file}\n${symbol.text}\n${what}`;
        const entry = before.get(key) || { ...ownEntry(symbol, file, what), path: ['Ce projet', file], file };
        entry.line = symbol.line;
        entries.set(key, entry);
        return entry;
      }),
    }));
    const same = kept && [...before.keys()].join('\n') === [...entries.keys()].join('\n');
    kept = { stamp: knownStamp(), version: (kept?.version || 0) + (same ? 0 : 1), entries, groups };
    own.set(project, kept);
  }
  // Le nom que ce fichier-ci donne à l'en-tête.
  for (const g of kept.groups) for (const e of g.entries) e.header = `"${includeName(page, g.name)}"`;
  return kept.groups;
}

// Les extraits de code d'un fichier : ceux que l'utilisateur garde, puis ceux de l'outil.
function snippetGroups(page) {
  const mine = ownEntries();
  return [...(mine.length ? [{ name: 'Mes extraits', entries: mine }] : []), ...snippetsFor(speaksC(page))];
}

// --- Le volet ---------------------------------------------------------------------------------------------

function row(entry, depth, where = '') {
  const [glyph, kind] = KINDS[entry.kind] || ['', ''];
  const el = h('button', {
    type: 'button', class: 'sym-row bib-row' + (/snippet|converter/.test(entry.kind) && !/main$/i.test(entry.name) ? ' said' : ''), draggable: String(entry.kind !== 'converter'), style: { paddingLeft: 12 + depth * 12 + 'px' }, title: [entry.sig || entry.name, entry.what || kind].join('\n'),
    onclick: () => openEntry(entry),
    ondblclick: () => insertEntry(entry),
    ondragstart: (e) => {
      dragged = entry;
      e.dataTransfer.setData('text/plain', callText(entryAt(entry, aroundOf(codePage()))));
      e.dataTransfer.effectAllowed = 'copy';
    },
    ondragend: () => {
      dragged = null;
    },
  }, h('span', { class: 'sym-kind', 'aria-hidden': 'true' }, glyph), h('span', { class: 'sym-name' }, entry.name), where ? h('span', { class: 'sym-line' }, where) : null);
  el.entry = entry;
  return el;
}

const count = (n) => n.toLocaleString('fr');

// Un groupe de l'arbre, sous sa bibliothèque : replié, il ne dessine rien.
function branch(group, key, depth) {
  const box = h('div', { class: 'bib-branch' });
  const body = h('div', {});
  const draw = (open) => {
    if (open && !body.childNodes.length) body.append(...contents(group, key, depth + 1));
    body.hidden = !open;
    box.classList.toggle('folded', !open);
    head.setAttribute('aria-expanded', String(open));
  };
  const head = h('button', {
    type: 'button', class: 'bib-group', style: { paddingLeft: 12 + depth * 12 + 'px' },
    onclick: () => {
      const open = body.hidden;
      keepSection(key, open);
      draw(open);
    },
  }, h('span', { class: 'sec-fold', 'aria-hidden': 'true' }), h('span', { class: 'sym-name' }, group.name), h('span', { class: 'pal-count' }, count(group.count ?? group.entries.length)));
  draw(sectionOpen(key, false));
  box.append(head, body);
  return box;
}

const contents = (group, key, depth) => [
  ...(group.groups || []).map((g) => branch(g, `${key}/${g.name}`, depth)),
  ...(group.entries || []).map((e) => row(e, depth)),
];

function tree(page, bank) {
  const mine = ownGroups(page);
  const snippets = snippetGroups(page);
  const all = (groups) => groups.reduce((n, g) => n + g.entries.length, 0);
  const top = (name, key, total, group) => section(key, name, { open: false, detail: count(total), fill: () => contents(group, key, 0) });
  return [
    mine.length ? top('Ce projet', 'bib-projet', all(mine), { groups: mine }) : null,
    top('Extraits', 'bib-extraits', all(snippets), { groups: snippets }),
    top('Convertisseurs', 'bib-convertisseurs', CONVERTERS.length, { entries: CONVERTERS }),
    ...bank.libraries.map((l) => top(l.name, 'bib-' + l.name, l.count, l)),
  ];
}

function results(page, bank, query) {
  const mine = [...ownGroups(page), ...snippetGroups(page)].flatMap((g) => g.entries);
  const found = searchEntries([...mine, ...CONVERTERS, ...bank.entries], query);
  if (!found.length) return [h('div', { class: 'empty-note' }, 'Rien de ce nom.')];
  return [
    ...found.slice(0, MOST).map((e) => row(e, 0, e.path[e.path.length - 1])),
    found.length > MOST ? h('div', { class: 'empty-note' }, `${count(found.length)} fiches : précisez pour voir la suite.`) : null,
  ];
}

function draw(root, query) {
  const page = codePage();
  const bank = librariesOf(page);
  ownGroups(page);
  const key = JSON.stringify([languageOf(page), page.project, page.file, !!bank, query, own.get(page.project).version, ownEntries().map((e) => e.name + e.code), snippetsError()]);
  if (drawn.key === key && drawn.root?.parentNode === root) return mark();
  const top = root.scrollTop;
  const same = drawn.query === query && drawn.root?.parentNode === root;
  const list = !bank ? [h('div', { class: 'empty-note' }, banks.get(languageOf(page))?.error || 'Lecture des fiches…')] : query ? results(page, bank, query) : tree(page, bank);
  drawn = { key, query, root: h('div', { class: 'bib-tree' }, list) };
  root.replaceChildren(drawn.root);
  root.scrollTop = same ? top : 0;
  mark();
}

// La fiche ouverte se voit dans l'arbre.
function mark() {
  for (const el of drawn.root?.querySelectorAll('.bib-row') || []) el.classList.toggle('active', el.entry === shownEntry());
}

// Montre ce qu'on y trouve sous un nom, le champ de recherche prêt.
export function searchLibraries(text) {
  setPanel('left', true);
  foldPanel('tools', false);
  const field = document.getElementById('palette-search');
  field.value = text;
  field.dispatchEvent(new Event('input', { bubbles: true }));
  field.focus();
  field.select();
}

// Montre les extraits de code, leur section ouverte et sous la main : les flèches y vont.
export function showSnippets() {
  searchLibraries('');
  const title = document.querySelector('#palette [data-key="sec-bib-extraits"] .sec-title');
  if (title?.getAttribute('aria-expanded') === 'false') title.click();
  title?.scrollIntoView({ block: 'nearest' });
  title?.focus();
}

// La fiche du nom où est le curseur, ouverte à droite ; vrai si une bibliothèque, ou un en-tête du projet, l'a.
// Une méthode que plusieurs classes ont (push_back), ou un nom qui n'est que celui d'une méthode : leur liste, à gauche.
export async function openNamed(page, { word, qualifier = '', member = false }) {
  const { entries } = await librariesFor({ c: speaksC(page) });
  const entry = entryNamed(ownGroups(page).flatMap((g) => g.entries), word, { qualifier, member }) || entryNamed(entries, word, { qualifier, member });
  const named = entriesNamed(entries, word).length;
  if (entry) openEntry(entry);
  if ((member && named > 1) || (!entry && named)) searchLibraries(word);
  return !!entry || named > 0;
}

// Ce qu'on vient de lâcher dans le texte d'un fichier, si c'est une fiche : les changements à faire (codeview.js, onDrop).
export function droppedIn(page, text, at) {
  const entry = dragged;
  dragged = null;
  return entry ? dropped(entry, page, text, at) : null;
}

export function initLibraries() {
  addToolbox({ id: 'bibliotheques', title: 'Bibliothèques et outils', search: 'Rechercher une fonction…', when: () => !!codePage(), draw });
  on('library-entry', mark);
  for (const evt of ['file-symbols', 'snippets']) on(evt, () => codePage() && renderToolbox());
  // Les flèches vont du champ de recherche à la liste, et d'une ligne à l'autre ; Entrée, depuis la recherche, ouvre la première.
  document.getElementById('palette-panel').addEventListener('keydown', (e) => {
    if (!codePage() || e.ctrlKey || e.altKey || e.metaKey) return;
    const lines = [...document.querySelectorAll('#palette .bib-row, #palette .bib-group, #palette .sec-title')].filter((el) => el.offsetParent);
    const at = lines.indexOf(document.activeElement);
    const searching = e.target.id === 'palette-search';
    if (searching && e.key === 'Enter') lines.find((el) => el.entry)?.click();
    else if (e.key === 'ArrowDown' && (searching || at >= 0)) lines[at + 1]?.focus();
    else if (e.key === 'ArrowUp' && at >= 0) (lines[at - 1] || document.getElementById('palette-search')).focus();
    else if (e.key === 'Enter' && e.shiftKey && lines[at]?.entry) insertEntry(lines[at].entry);
    else return;
    e.preventDefault();
  });
}
