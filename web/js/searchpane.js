// searchpane.js — l'onglet « Rechercher » du panneau du bas : chercher et remplacer dans tous les fichiers de code d'un projet.
//
// Ce qui est tapé se cherche aussitôt, dans les textes du disque et, pour un fichier ouvert, dans son onglet tel qu'il est. Un
// résultat ouvre son fichier, la place choisie. « Tout remplacer » écrit les fichiers fermés et change les onglets ouverts ;
// « Défaire » rend à chacun son texte.

import { h, debounce } from './util.js';
import { heldIn } from './held.js';
import { S, on, shownProject, projectFiles, isGenerated, openFile, fileEdited, reportError, loadState, scheduleCheck } from './store.js';
import { api } from './api.js';
import { readTexts, textsOf, digestOf, isPartial } from './codeindex.js';
import { pattern, matches, matchLines, replaceAll } from './search.js';
import { lastSearch, searchToggles } from './findbar.js';
import { askConfirm } from './dialogs.js';

const MOST = 2000;        // résultats montrés
let project = null;       // celui où l'on cherche
let results = [];         // [{ file, list, lines }]
let total = 0;
let looks = 0;            // les recherches faites
let undo = null;          // ce que le dernier « Tout remplacer » a changé : [{ file, before, after }]
let show = () => {};      // ouvre l'onglet
let query = null;
let by = null;
let status = null;
let replaceButton = null;
let undoButton = null;
let toggles = [];

export function initSearchPane(showTab) {
  show = showTab;
  const pane = document.getElementById('pane-search');
  query = h('input', { type: 'text', class: 'field mono', 'data-key': 'ps-text', placeholder: 'Rechercher dans les fichiers du projet', 'aria-label': 'Rechercher dans les fichiers du projet', spellcheck: 'false', autocomplete: 'off' });
  by = h('input', { type: 'text', class: 'field mono', 'data-key': 'ps-by', placeholder: 'Remplacer par', 'aria-label': 'Remplacer par', spellcheck: 'false', autocomplete: 'off' });
  status = h('span', { class: 'find-count', role: 'status', 'data-key': 'ps-status' });
  toggles = searchToggles(lastSearch, () => look(), 'ps-');
  replaceButton = h('button', { type: 'button', class: 'mini', 'data-key': 'ps-all', disabled: true, onclick: () => replaceEverywhere().catch(reportError) }, 'Tout remplacer');
  undoButton = h('button', { type: 'button', class: 'mini', 'data-key': 'ps-undo', hidden: true, onclick: () => putBack().catch(reportError) }, 'Défaire');
  query.addEventListener('input', () => {
    lastSearch.text = query.value;
    lookSoon(looks);
  });
  by.addEventListener('input', () => {
    lastSearch.by = by.value;
  });
  query.addEventListener('keydown', (e) => {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    fresh();
  });
  pane.append(h('div', { class: 'ps-form' }, query, h('span', { class: 'find-opts' }, toggles), by, replaceButton, undoButton, status), h('div', { class: 'ps-results' }));
  on('project-search', ({ project: where, text, word }) => {
    if (text) {
      lastSearch.text = text;
      lastSearch.regex = false;
      lastSearch.word = !!word;
      if (word) lastSearch.cased = true;
    }
    project = where || shownProject();
    undo = null;
    show('search');
    query.focus();
    query.select();
  });
  on('active', () => {
    const now = shownProject();
    if (!pane.hidden && now && now !== project && projectFiles(now).length) openPane();
  });
}

// L'onglet s'ouvre : la recherche en cours, dans le projet affiché.
export function openPane() {
  project = shownProject() || project;
  query.value = lastSearch.text;
  by.value = lastSearch.by;
  for (const t of toggles) t.sync();
  fresh();
}

async function fresh() {
  if (!project) return;
  try {
    await readTexts(project);
    look();
  } catch (err) {
    status.textContent = err.message;
  }
}

// Ce qu'on vient de taper se cherche un instant après, sauf si c'est fait depuis : ce que « Tout remplacer » a dit reste à l'écran.
const lookSoon = debounce((then) => looks === then && look(), 150);

function look() {
  const { re, error } = pattern(lastSearch);
  looks++;
  results = [];
  total = 0;
  for (const [file, text] of [...textsOf(project)].sort((a, b) => a[0].localeCompare(b[0], 'fr'))) {
    const list = matches(text, re, 100000);
    if (!list.length) continue;
    const room = Math.max(0, MOST - total);
    total += list.length;
    results.push({ file, list, lines: matchLines(text, list.slice(0, room)) });
  }
  const places = total === 1 ? '1 résultat' : `${total} résultats`;
  status.textContent = error || (!lastSearch.text ? '' : !total ? `Aucun résultat dans « ${project} »` : `${places} dans ${results.length} fichier${results.length > 1 ? 's' : ''}`
    + (total > MOST ? `, dont ${MOST} montrés` : '')) + (!error && lastSearch.text && isPartial(project) ? ' (le projet est trop gros pour être lu en entier)' : '');
  status.classList.toggle('bad', !!error);
  replaceButton.disabled = !changing().length;
  undoButton.hidden = !undo;
  draw();
}

function draw() {
  const root = document.querySelector('#pane-search .ps-results');
  if (heldIn(root, draw)) return;
  root.replaceChildren(...results.filter((r) => r.lines.length).map((r) => h('div', { class: 'ps-file' },
    h('div', { class: 'ps-name' }, r.file, h('span', { class: 'tree-count' }, String(r.list.length))),
    r.lines.map((m) => h('button', {
      type: 'button', class: 'ps-row', dataset: { file: r.file, line: String(m.line) }, onclick: () => openFile(project, r.file, { line: m.line, column: m.column, length: m.to - m.from }),
    }, h('span', { class: 'ps-line' }, String(m.line)), h('span', { class: 'ps-text' }, m.before, h('mark', {}, m.found), m.after))))));
}

// Les fichiers où l'on remplace : pas celui que l'outil écrit d'après l'IHM.
const changing = () => results.filter((r) => !isGenerated(project, r.file));
const openTab = (file) => S.tabs.find((t) => t.kind === 'file' && t.project === project && t.file === file && t.loaded);

// Met un texte dans un fichier : son onglet ouvert, où cela se défait et reste à enregistrer ; sinon le disque.
async function put(file, change, after) {
  const page = openTab(file);
  if (page?.view) page.view.code.edit(change, { keep: true });
  else if (page) fileEdited(page, after);
  else await api.saveCode(project, file, after, digestOf(project, file));
}

async function replaceEverywhere() {
  await readTexts(project);
  look();
  const { re } = pattern(lastSearch);
  const there = changing();
  if (!re || !there.length) return;
  const count = there.reduce((n, r) => n + r.list.length, 0);
  const closed = there.filter((r) => !openTab(r.file)).length;
  const yes = await askConfirm({
    title: `Remplacer ${count === 1 ? 'une place' : count + ' places'} dans ${there.length === 1 ? 'un fichier' : there.length + ' fichiers'} ?`,
    message: `« ${lastSearch.text} » deviendra « ${lastSearch.by} ». ` + (closed === there.length ? 'Les fichiers sont écrits aussitôt.' : closed ? 'Les fichiers fermés sont écrits aussitôt ; les onglets ouverts restent à enregistrer.'
      : 'Les onglets restent à enregistrer.') + ' « Défaire » rend à chacun son texte.',
    okLabel: 'Tout remplacer',
  });
  if (!yes) return;
  const texts = textsOf(project);
  const done = [];
  for (const { file } of there) {
    const before = texts.get(file);
    const change = replaceAll(before, matches(before, re, Infinity), re, lastSearch.by, lastSearch.regex);
    if (!change) continue;
    const after = before.slice(0, change.from) + change.text + before.slice(change.to);
    await put(file, { from: change.from, to: change.to, text: change.text, a: change.from, b: change.from }, after);
    done.push({ file, before, after, count: change.count });
  }
  await after(done);
}

async function putBack() {
  const list = undo || [];
  undo = null;
  await readTexts(project);
  const texts = textsOf(project);
  const kept = list.filter((x) => texts.get(x.file) !== x.after);
  for (const { file, before, after: now } of list) {
    if (texts.get(file) === now) await put(file, { from: 0, to: now.length, text: before, a: 0, b: 0 }, before);
  }
  await after(null);
  if (kept.length) status.textContent = `Laissé tel quel, changé depuis : ${kept.map((x) => x.file).join(', ')}.`;
}

async function after(done) {
  undo = done;
  await loadState();
  scheduleCheck(project, 0);
  await fresh();
  if (done) {
    const count = done.reduce((n, d) => n + d.count, 0);
    status.textContent = `${count === 1 ? 'Une place remplacée' : count + ' places remplacées'} dans ${done.length === 1 ? 'un fichier' : done.length + ' fichiers'}.`;
  }
}
