// filepage.js — un fichier C ou C++ libre du projet (dossier code/), ouvert dans un onglet.
//
// L'éditeur est celui du nœud de code (editor.js) : coloration, complétion, parenthèses, aide de signature ; ici sur toute la
// page, avec le numéro des lignes. Comme un VI, le fichier s'enregistre par Ctrl+S, et avant chaque compilation. Sous le texte,
// ce que le compilateur y a signalé et, pour un en-tête, les fonctions qui n'ont pas pu devenir des blocs.
//
// La zone de texte d'un onglet vit aussi longtemps que lui (page.view) : passer d'un onglet à l'autre garde son curseur, son
// défilement et ce que Ctrl+Z sait défaire. Un fichier changé par un autre programme est relu quand la fenêtre redevient
// active, s'il n'a pas de modification en cours ; sinon l'enregistrement le refuse, et demande.

import { h } from './util.js';
import { heldIn } from './held.js';
import { S, on, proj, activePage, reportError, viCalls, projectFiles, isTextProject, fileText, fileEdited, reloadFile, saveFile } from './store.js';
import { attachEditor } from './editor.js';
import { askConfirm } from './dialogs.js';
import { helpButton } from './help.js';

// Au-delà, le texte n'est plus recoloré à chaque frappe : il s'édite tel quel.
const COLOR_MAX = 200000;

export function initFilePage() {
  on('active', render);
  on('analysis', () => activePage()?.kind === 'file' && refresh(activePage()));
  on('state', () => activePage()?.kind === 'file' && refresh(activePage()));
  on('file-loaded', (page) => {
    page.view = null;
    if (page === activePage()) render();
  });
  on('file-goto', (page) => page === activePage() && goto(page));
  window.addEventListener('focus', () => {
    for (const page of S.tabs) if (page.kind === 'file' && page.loaded && !page.dirty) reloadFile(page, true);
  });
}

function render() {
  const page = activePage();
  const root = document.getElementById('page');
  root.classList.toggle('file', page?.kind === 'file');
  if (page?.kind !== 'file') return;
  if (!page.loaded) {
    root.replaceChildren(h('p', { class: 'page-empty' }, page.error || 'Lecture du fichier…'));
    if (!page.error) fileText(page);
    return;
  }
  if (!page.view) page.view = build(page);
  if (root.firstChild !== page.view.root || root.childNodes.length !== 1) {
    root.replaceChildren(page.view.root);
    page.view.input.scrollTop = page.view.top;    // le navigateur l'oublie quand la zone quitte la page
    page.view.input.scrollLeft = page.view.left;
  }
  refresh(page);
  goto(page);
}

// Ce que le texte peut nommer : les VI du projet, les fonctions de ses autres fichiers.
function context(page) {
  const vis = viCalls(page.project, null);
  for (const f of projectFiles(page.project)) {
    for (const fn of f.functions || []) {
      const params = /\((.*)\)\s*$/.exec(fn.text)?.[1] || '';
      const name = fn.name.split('::').pop();
      if (!vis.has(name)) vis.set(name, { params: params ? splitParams(params) : [], what: `Déclarée dans ${f.name}.`, insert: fn.name });
    }
  }
  return { vis, standard: S.info?.projects.find((p) => p.name === page.project)?.standard };
}

function splitParams(text) {
  const out = [''];
  let nest = 0;
  for (const c of text) {
    if ('(<[{'.includes(c)) nest++;
    if (')>]}'.includes(c)) nest--;
    if (c === ',' && !nest) out.push('');
    else out[out.length - 1] += c;
  }
  return out.map((p) => p.trim());
}

function build(page) {
  const input = h('textarea', { class: 'field mono', 'data-key': 'fp-text', wrap: 'off', 'aria-label': `Texte de ${page.file}` });
  input.value = page.text;
  const pre = h('pre', { class: 'field mono cf-hl', 'aria-hidden': 'true' });
  const gutter = h('pre', { class: 'fp-gutter mono', 'aria-hidden': 'true' });
  const notes = h('ul', { class: 'fp-notes' });
  const reload = h('button', {
    class: 'btn', 'data-key': 'fp-reload', title: 'Reprendre le texte du fichier sur le disque',
    onclick: async () => {
      if (page.dirty && !(await askConfirm({
        title: 'Relire le fichier ?', message: `Vos modifications non enregistrées de « ${page.file} » seront perdues.`, okLabel: 'Relire', danger: true,
      }))) return;
      reloadFile(page);
    },
  }, 'Relire');
  const store = h('button', { class: 'btn', 'data-key': 'fp-save', title: 'Enregistrer (Ctrl+S)', onclick: () => saveFile(page).catch(reportError) }, 'Enregistrer');
  const root = h('div', { class: 'fp' },
    h('div', { class: 'fp-head' }, h('h1', {}, `code/${page.file}`), h('span', { class: 'fp-kind' }, kindText(page)), helpButton('fichiers', 'Fichiers C/C++'), reload, store),
    h('div', { class: 'cf multi fp-edit' }, gutter, h('div', { class: 'cf-box' }, pre, input)),
    notes);
  const view = { root, input, gutter, notes, store, lines: 0, top: 0, left: 0, editor: null, refresh: () => refresh(page) };
  const number = () => {
    const n = input.value.split('\n').length;
    if (n === view.lines) return;
    view.lines = n;
    gutter.textContent = Array.from({ length: n }, (_, k) => k + 1).join('\n') + '\n';
  };
  const changed = () => {
    number();
    fileEdited(page, input.value);
  };
  if (input.value.length <= COLOR_MAX) {
    view.editor = attachEditor(input, pre, { mode: 'code', multiline: true, tabIndents: true, context: () => context(page), onInput: changed });
  } else {
    root.classList.add('plain');
    input.setAttribute('spellcheck', 'false');
    input.addEventListener('input', changed);
  }
  input.addEventListener('scroll', () => {
    if (!input.isConnected) return;
    view.top = input.scrollTop;
    view.left = input.scrollLeft;
    gutter.scrollTop = input.scrollTop;
  });
  number();
  return view;
}

function kindText(page) {
  const name = page.file;
  if (/\.c$/i.test(name)) return 'C, compilé avec le projet';
  if (/\.(h|hh|hpp|hxx|inl)$/i.test(name)) return isTextProject(page.project) ? 'en-tête' : 'en-tête : chaque fonction déclarée devient un bloc';
  return /\.(cpp|cc|cxx|c\+\+)$/i.test(name) ? 'C++, compilé avec le projet' : 'texte';
}

// Les messages du compilateur et les fonctions sans bloc, sous le texte ; l'état du bouton.
function refresh(page) {
  const view = page.view;
  if (!view) return;
  view.store.disabled = !page.dirty;
  if (heldIn(view.notes, view.refresh)) return;
  const found = (proj(page.project).analysis?.diagnostics || []).filter((d) => d.file === page.file);
  const info = projectFiles(page.project).find((f) => f.name === page.file);
  const row = (kind, line, text) => h('li', {}, h('button', { class: 'fp-note ' + kind, onclick: () => goto(page, line) }, h('span', { class: 'lib-line' }, `ligne ${line}`), ' ', text));
  view.notes.replaceChildren(
    ...found.map((d) => row(d.severity, d.line, d.message)),
    ...(isTextProject(page.project) ? [] : info?.functions || []).filter((f) => f.why).map((f) => row('info', f.line, `« ${f.name} » n'est pas un bloc — ${f.why}`)));
  view.notes.hidden = !view.notes.childNodes.length;
}

// Place le curseur sur une ligne : celle qu'on demande, ou celle avec laquelle l'onglet a été ouvert.
function goto(page, line = page.goto) {
  page.goto = 0;
  if (!line || !page.view) return;
  const { input } = page.view;
  const lines = input.value.split('\n');
  const n = Math.min(line, lines.length);
  const from = lines.slice(0, n - 1).join('\n').length + (n > 1 ? 1 : 0);
  input.focus();
  input.setSelectionRange(from, from + lines[n - 1].length);
  const height = parseFloat(getComputedStyle(input).lineHeight) || 18;
  input.scrollTop = Math.max(0, (n - 1) * height - input.clientHeight / 3);
  page.view.editor?.paint();
}
