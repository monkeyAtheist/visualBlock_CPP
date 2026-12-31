// filepage.js — un fichier C ou C++ libre du projet (dossier code/), ouvert dans un onglet.
//
// Son texte est sur une feuille de code (codeview.js) : coloration, complétion, parenthèses, aide de signature, numéros des
// lignes, fautes dans la marge. Au-dessus d'elle, la barre de la page (bar.js) et celle de la recherche (findbar.js) ;
// dessous, ce que le compilateur y a signalé et, pour un en-tête d'un projet à diagrammes, les fonctions qui n'ont pas pu
// devenir des blocs. La liste de ce que le fichier définit est dans la fiche de droite (filesheet.js). Comme un VI, le
// fichier s'enregistre par Ctrl+S, et avant chaque compilation.
//
// La feuille d'un onglet vit aussi longtemps que lui (page.view) : passer d'un onglet à l'autre garde son curseur, son
// défilement et ce que Ctrl+Z sait défaire. Un fichier changé par un autre programme est relu quand la fenêtre redevient
// active, s'il n'a pas de modification en cours ; sinon l'enregistrement le refuse, et demande.

import { h, debounce } from './util.js';
import { heldIn } from './held.js';
import {
  S, on, emit, proj, activePage, reportError, viCalls, projectFiles, isTextProject, isGenerated, openFile, openView, fileText, fileEdited, reloadFile, reveal,
  scheduleCheck, setSourceFollower,
} from './store.js';
import { withConstants } from './codeui.js';
import { codeView } from './codeview.js';
import { findBar } from './findbar.js';
import { closeEditorPopups } from './editor.js';
import {
  definitions, headersOf, includeName, isSource, knownStamp, learnHeaders, nameAt, namesFor, pageSymbols, reachedHeaders, readTexts, speaksC, textsOf,
} from './codeindex.js';
import { headersFor } from './headers.js';
import { enclosing, includes } from './outline.js';
import { headersOf as headersIn, missingHeaders } from './libcall.js';
import { libraryNames } from './libdata.js';
import { droppedIn, librariesOf, openNamed, searchLibraries, showSnippets, whenLibraries } from './libraries.js';
import { commentKey, hereItems, insertItems } from './aidmenu.js';
import { askConfirm, askText, showMenu, toast } from './dialogs.js';
import { viewBar, barGroup, barButton, barGap } from './bar.js';
import { icon } from './icons.js';
import { helpButton } from './help.js';
import { extensionOf, folderOf, isHeaderName, isSourceName, lastPart, otherHalf } from './skeletons.js';

export function initFilePage() {
  on('active', render);
  on('analysis', () => shownFile() && refresh(shownFile()));
  on('state', () => {
    if (!shownFile()) return;
    refresh(shownFile());
    learn(shownFile().project, true);
  });
  on('file-loaded', (page) => {
    if (page.view && page.loaded) page.view.code.replaceText(page.text);   // relu : une étape de plus de son annulation
    if (page === activePage()) render();
  });
  on('file-goto', (page) => page === activePage() && goto(page));
  // L'IHM d'un projet textuel appelle ses fonctions : son onglet lit aussi les fichiers.
  on('active', () => drawnFor() && learn(drawnFor(), true));
  // L'outil a récrit un fichier du projet, ui.h : les noms qu'il donne sont ceux de la complétion.
  on('code-texts', (project) => (S.tabs.some((t) => t.kind === 'file' && t.project === project && t.view) ? learn(project) : learnt.delete(project)));
  window.addEventListener('focus', () => {
    for (const page of S.tabs) if (page.kind === 'file' && page.loaded && !page.dirty) reloadFile(page, true);
    if (shownFile() || drawnFor()) learn(shownFile()?.project || drawnFor());
  });
}

// Le projet textuel dont l'onglet affiché est l'IHM, s'il en est un.
const drawnFor = () => (activePage()?.kind === 'view' && isTextProject(activePage().project) ? activePage().project : '');

// Le fichier de l'onglet affiché, s'il est lu.
export const shownFile = () => (activePage()?.kind === 'file' && activePage().view ? activePage() : null);

const LANGUAGE = { css: 'css', js: 'js', html: 'html', htm: 'html' };
const isCode = (name) => /\.(c|cc|cpp|cxx|h|hh|hpp|hxx|inl|ipp|tpp|inc|rc|def|glsl|vert|frag)$/i.test(name);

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
  if (!page.view) {
    page.view = build(page);
    learn(page.project, true);
  }
  if (root.firstChild !== page.view.root || root.childNodes.length !== 1) {
    root.replaceChildren(page.view.root);
    page.view.input.scrollTop = page.view.top;    // le navigateur l'oublie quand la zone quitte la page
    page.view.input.scrollLeft = page.view.left;
    page.view.code.refresh();
  }
  refresh(page);
  if (page.index) namesFor(page);      // un en-tête du projet a pu changer pendant qu'on était ailleurs
  goto(page);
  caret(page);
}

// Les autres fichiers du projet, lus en arrière-plan : la complétion en connaît les noms, la fiche dit lesquels incluent
// celui-ci. once : une fois suffit, tant que le projet a les mêmes fichiers dans son programme ; sinon, quand la fenêtre
// redevient active, un autre programme a pu les changer.
const learnt = new Map();   // projet → ses fichiers, quand on les a lus
const filesOf = (project) => projectFiles(project).map((f) => f.name + (f.excluded ? '\t' : '')).join('\n');
async function learn(project, once = false) {
  if (once && learnt.get(project) === filesOf(project)) return;
  learnt.set(project, filesOf(project));
  const before = knownStamp();
  try {
    await readTexts(project);
  } catch {
    learnt.delete(project);
    return;
  }
  if (knownStamp() === before) return;
  learnHeaders(project, () => shownFile()?.project === project && symbolsRead(shownFile()));
  emit('code-read', project);
}

// Ce que le fichier définit a été relu : la fiche de droite, l'endroit où l'on est, la complétion.
function symbolsRead(page) {
  namesFor(page);
  learnLibrary(page);
  caret(page);
  emit('file-symbols', page);
}

const standardOf = (page) => S.info?.projects.find((p) => p.name === page.project)?.standard;

// Les noms des bibliothèques, pour la complétion : ceux des en-têtes de la norme, et des autres que le fichier inclut.
function learnLibrary(page) {
  if (!isSource(page.file)) return;
  const bank = librariesOf(page);
  if (!bank) {
    whenLibraries(page, () => page.view && learnLibrary(page));
    return;
  }
  const c = speaksC(page);
  const included = [...includes(page.text).map((i) => i.name), ...reachedHeaders(page).names];
  const key = [c, ...included].join('\n');
  if (page.library?.key === key) return;
  page.library = { key, map: libraryNames(bank.entries, { c, included, standard: headersFor({ c, standard: standardOf(page) }).map(([name]) => name) }) };
}

// Les en-têtes qu'il faut encore inclure pour un nom de la complétion : celui de sa bibliothèque, ou du fichier du projet qui
// le définit. Un en-tête qui inclut déjà ce fichier-ci ne s'inclut pas en retour.
function needs(page, n) {
  const { names, files } = reachedHeaders(page);
  if (n.entry) return missingHeaders(page.text, headersIn(n.entry), names);
  if (!n.header || n.header === page.file || files.has(n.header)) return [];
  if (reachedHeaders({ project: page.project, file: n.header, text: textsOf(page.project).get(n.header) || '' }).files.has(page.file)) return [];
  return [{ name: includeName(page, n.header), quoted: true }];
}

// Ce que le texte peut nommer : les VI du projet, les fonctions de ses autres fichiers, ce que celui-ci définit.
function context(page) {
  const c = page.context ||= { needs: (n) => needs(page, n) };
  const standard = standardOf(page);
  if (c.info !== S.info) {
    c.info = S.info;
    c.headers = headersOf(page, standard);
    c.vis = isTextProject(page.project) ? new Map() : viCalls(page.project, null);
    for (const f of isTextProject(page.project) ? [] : projectFiles(page.project)) {
      for (const fn of f.functions || []) {
        const params = /\((.*)\)\s*$/.exec(fn.text)?.[1] || '';
        const name = fn.name.split('::').pop();
        if (!c.vis.has(name)) c.vis.set(name, { params: params ? splitParams(params) : [], what: `Déclarée dans ${f.name}.`, insert: fn.name });
      }
    }
  }
  return { vis: c.vis, names: page.names?.map, library: page.library?.map, needs: c.needs, headers: c.headers, standard, c: speaksC(page), file: true };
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

// La barre du fichier : ce qu'il est et la fonction où l'on se trouve ; aller ailleurs, écrire, chercher ; puis le fichier
// sur le disque. Elle vit avec la feuille : refresh() et caret() n'y changent que ce qui change.
function buildBar(page) {
  const source = isSource(page.file);
  const folder = folderOf(page.file);
  const run = (name) => () => fileCommand(name);
  const under = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    return [r.left, r.bottom + 2];
  };
  const kind = h('span', { class: 'fp-kind' });
  const where = h('button', { type: 'button', class: 'tb fp-where', 'data-key': 'fp-where', 'aria-haspopup': 'menu', onclick: (e) => symbolMenu(page, ...under(e)) }, h('span', {}), icon('caret', 10));
  const pair = barButton('fp-pair', 'Sa source, son en-tête', { icon: 'swap', hint: 'Alt+O', onclick: run('pair') });
  const find = barButton('fp-search', 'Rechercher', { icon: 'search', hint: 'Ctrl+F', on: false, title: 'et remplacer (Ctrl+H)', onclick: () => (page.view.find.opened ? page.view.find.close() : fileCommand('find')) });
  const reload = async () => {
    if (page.dirty && !(await askConfirm({
      title: 'Relire le fichier ?', message: `Vos modifications non enregistrées de « ${page.file} » seront perdues.`, okLabel: 'Relire', danger: true,
    }))) return;
    reloadFile(page);
  };
  const write = barGroup('Écrire',
    barButton('fp-insert', 'Insérer', { icon: 'add', text: true, menu: true, title: 'un extrait de code, un commentaire, une valeur convertie', onclick: (e) => showMenu(...under(e), insertItems(page)) }),
    barButton('fp-comment', 'Commenter, décommenter', { icon: 'comment', hint: 'Ctrl+:', title: 'les lignes choisies', onclick: run('comment') }));
  const draw = barGroup('Son origine', barButton('fp-draw', 'Dessiner l\'IHM', { icon: 'window', text: true, title: 'dont ce fichier est l\'en-tête', onclick: () => openView(page.project) }));
  const bar = viewBar('Fichier de code',
    h('h1', { title: `code/${page.file}` }, h('span', {}, `code/${folder ? folder + '/' : ''}`), h('b', {}, lastPart(page.file))), kind,
    source ? where : null,
    source ? barGroup('Aller', barButton('fp-definition', 'Aller à la définition', { icon: 'definition', hint: 'F12', title: 'du nom où est le curseur', onclick: run('definition') }), pair) : null,
    source ? write : null,
    source ? draw : null,
    barGroup('Chercher', find),
    barGap(),
    barGroup('Le fichier',
      barButton('fp-reload', 'Relire', { icon: 'loop', title: 'reprendre le texte du fichier sur le disque', onclick: () => reload().catch(reportError) }),
      barButton('fp-folder', 'Ouvrir le dossier code', { icon: 'folder', title: 'dans l\'explorateur de fichiers', onclick: () => reveal('code', page.project).catch(reportError) }),
      helpButton('editeurcode', 'l\'éditeur de code')));
  bar.classList.add('fp-bar');
  return { bar, kind, where, pair, find, write, draw };
}

// Ce que le fichier définit, en liste : un clic y mène. Les membres et les valeurs restent dans leur type, comme dans la fiche.
function symbolMenu(page, x, y) {
  const at = page.view.input.selectionEnd;
  const here = page.index ? enclosing(page.index.symbols, at) : null;
  const list = pageSymbols(page).filter((s) => !['field', 'value', 'namespace'].includes(s.kind));
  showMenu(x, y, list.length ? list.slice(0, 400).map((s) => ({
    label: s.short + (s.kind === 'function' ? '()' : ''), hint: `ligne ${s.line}`, checked: s.at === here?.at, action: () => page.view.code.select(s.at, s.at + s.name.length),
  })) : [{ head: 'Ni fonction ni type dans ce fichier' }], { className: 'symbols' });
}

function build(page) {
  const notes = h('ul', { class: 'fp-notes' });
  const top = buildBar(page);
  const extension = extensionOf(page.file);

  const index = debounce(() => page.loaded && symbolsRead(page), 300);     // quand la main s'arrête

  const code = codeView({
    text: page.text, label: `Texte de ${page.file}`, key: 'fp-text',
    language: LANGUAGE[extension] || (isCode(page.file) ? undefined : 'text'),
    context: () => context(page),
    onChange: (text) => {
      fileEdited(page, text);
      view.find.update();
      index();
    },
    onCaret: () => caret(page),
    onDrop: (text, at) => droppedIn(page, text, at),
    onLocked: () => sayLocked(page),
    onKey: (e) => isSource(page.file) && commentKey(page, e),
  });
  const find = findBar(code, (shown) => {
    top.find.classList.toggle('on', shown);
    top.find.setAttribute('aria-pressed', String(shown));
  });
  const root = h('div', { class: 'fp' }, top.bar, find.root, code.root, notes);
  const view = { root, code, find, bar: top, input: code.input, gutter: code.gutter, notes, top: 0, left: 0, signed: '', refresh: () => refresh(page) };
  code.input.addEventListener('scroll', () => {
    if (!code.input.isConnected) return;
    view.top = code.input.scrollTop;
    view.left = code.input.scrollLeft;
  });
  // Ctrl+clic sur un nom : sa définition, comme F12.
  code.input.addEventListener('click', (e) => {
    if ((e.ctrlKey || e.metaKey) && !e.altKey && code.input.selectionStart === code.input.selectionEnd) gotoDefinition(page);
  });
  // Le menu du navigateur, qui corrige l'orthographe, reste à Maj + clic droit.
  code.input.addEventListener('contextmenu', (e) => {
    if (e.shiftKey) return;
    e.preventDefault();
    closeEditorPopups();
    showMenu(e.clientX, e.clientY, contextMenu(page), { onClose: () => code.input.focus({ preventScroll: true }) });
  });
  index();
  return view;
}

// Pourquoi le texte ne change pas sous les touches : une fois, pas à chacune.
let saidLocked = 0;
function sayLocked(page) {
  if (Date.now() - saidLocked < 3000) return;
  saidLocked = Date.now();
  toast(`« ${page.file} » ne se modifie pas ici : l'outil l'écrit d'après l'IHM du projet.`, 'info', 4000);
}

// Ce que le fichier est pour le programme : un mot, et ce qu'il veut dire.
function kindOf(page, info) {
  const text = isTextProject(page.project);
  if (info?.generated) return ['généré', 'Écrit par l\'outil d\'après l\'IHM du projet, à chaque enregistrement et avant chaque compilation : il ne se modifie pas ici'];
  if (info?.excluded) return ['exclu', 'Hors du programme : ni compilé, ni inclus'];
  if (isSourceName(page.file)) return [/\.c$/i.test(page.file) ? 'C' : 'C++', 'Compilé avec le projet'];
  if (isHeaderName(page.file)) return ['en-tête', text ? 'Compilé dans les fichiers qui l\'incluent' : 'Chaque fonction qu\'il déclare devient un bloc'];
  return ['texte', 'Ne se compile pas'];
}

// Où est le curseur : la barre d'état, et la fonction qui l'entoure, dans la barre de la page.
function caret(page) {
  const view = page.view;
  if (!view || page !== activePage()) return;
  const at = view.input.selectionEnd;
  const here = page.index ? enclosing(page.index.symbols, at) : null;
  const name = here ? here.short + (here.kind === 'function' ? '()' : '') : '';
  const { where } = view.bar;
  const shown = where.firstChild;
  if (shown.textContent !== (name || 'Fonctions')) shown.textContent = name || 'Fonctions';
  where.title = name ? `${here.full || name} : la fonction ou le type où est le curseur ; un clic mène à un autre` : 'Aller à une fonction, à un type de ce fichier';
  emit('file-caret', { page, ...view.code.place(at), chosen: Math.abs(view.input.selectionEnd - view.input.selectionStart), symbol: here });
}

// Les messages du compilateur et les fonctions sans bloc, sous le texte et dans la marge ; ce que dit la barre du fichier.
function refresh(page) {
  const { view } = page;
  if (!view) return;
  const files = projectFiles(page.project);
  const info = files.find((f) => f.name === page.file);
  const [kind, why] = kindOf(page, info);
  if (view.bar.kind.textContent !== kind) view.bar.kind.textContent = kind;
  view.bar.kind.title = why;
  const locked = !!info?.generated;
  if (view.code.locked !== locked) view.code.lock(locked);
  view.bar.write.hidden = locked;
  view.bar.draw.hidden = !locked;
  page.pair = otherHalf(page.file, files.map((f) => f.name));
  view.bar.pair.disabled = !page.pair;
  view.bar.pair.title = `${isHeaderName(page.file) ? 'Sa source' : 'Son en-tête'} (Alt+O)${page.pair ? ` : ${page.pair}` : ' : ce projet n\'en a pas de ce nom'}`;
  if (heldIn(view.notes, view.refresh)) return;
  const found = (proj(page.project).analysis?.diagnostics || []).filter((d) => d.file === page.file);
  const blocks = (isTextProject(page.project) ? [] : info?.functions || []).filter((f) => f.why)
    .map((f) => ({ severity: 'info', line: f.line, message: `« ${f.name} » n'est pas un bloc — ${f.why}` }));
  const list = [...found, ...blocks];
  // Les marques suivent le texte qu'on change ; elles ne reprennent leur ligne d'origine que si la liste a changé.
  const signed = JSON.stringify(list.map((d) => [d.severity, d.line, d.message]));
  if (signed === view.signed) return;
  view.signed = signed;
  view.code.setMarks('diag', list.map((d) => ({ line: d.line, cls: d.severity, title: d.message })));
  view.notes.replaceChildren(...list.map((d, k) => h('li', {}, h('button', {
    class: 'fp-note ' + d.severity, onclick: () => view.code.goto(view.code.marks('diag')[k]?.line || d.line),
  }, h('span', { class: 'lib-line' }, `ligne ${d.line}`), ' ', d.message.replace(/^code\/[^,:]+, ligne \d+ : /, '')))));
  view.notes.hidden = !list.length;
}

// Place le curseur là où l'onglet a été ouvert : une ligne, ou { line, column, length }.
function goto(page) {
  const to = page.goto;
  page.goto = 0;
  if (!to || !page.view) return;
  if (typeof to === 'number') page.view.code.goto(to);
  else page.view.code.goto(to.line, to.column, to.length);
}

// --- Aller à… ---------------------------------------------------------------------------------------

async function gotoLine(page) {
  const { code } = page.view;
  const read = (v) => /^(\d+)(?:\s*[:,]\s*(\d+))?$/.exec(v);
  const answer = await askText({
    title: 'Aller à la ligne', label: `De 1 à ${code.lineCount()} ; « 12:5 » va aussi à la colonne 5`, value: String(code.place().line), okLabel: 'Aller',
    validate: (v) => (read(v) ? null : 'Un numéro de ligne.'),
  });
  if (!answer) return;
  const [, line, column] = read(answer);
  code.goto(Number(line), Number(column) || 0);
}

// La définition du nom où est le curseur ; de la définition, sa déclaration ; d'un #include, le fichier. Plusieurs : un menu.
// Un nom que le projet ne définit pas : sa fiche, si une bibliothèque l'a.
async function gotoDefinition(page) {
  const { code } = page.view;
  closeEditorPopups();
  try {
    const found = await definitions(page, code.input.selectionStart);
    const { word, include, list } = found;
    if (include) {
      searchLibraries(include);
      toast(`<${include}> est un en-tête du système : ce qu'il apporte est à gauche.`);
    } else if (word && !list.length) {
      if (!isSource(page.file) || !(await openNamed(page, found))) toast(`« ${word} » n'est défini ni dans le projet, ni dans les bibliothèques connues.`);
    } else if (list.length === 1) jump(page.project, list[0]);
    else if (list.length) {
      const box = code.input.getBoundingClientRect();
      const mark = code.root.querySelector('.cf-caret')?.getBoundingClientRect() || box;
      showMenu(Math.min(mark.left, box.right - 60), Math.min(mark.top + 20, box.bottom - 20), [{ head: word },
        ...list.slice(0, 30).map((d) => ({ label: d.text.length > 80 ? d.text.slice(0, 79) + '…' : d.text, hint: `${lastPart(d.file)}:${d.line}`, action: () => jump(page.project, d) }))]);
    }
  } catch (err) {
    reportError(err);
  }
}

export function jump(project, { file, line, column = 0, length = 0 }) {
  openFile(project, file, column ? { line, column, length } : line);
}

// Ouvre un fichier du projet et y écrit : changes(page) rend les changements à y faire, l'un après l'autre (codeview.js, edits), qui
// s'annulent d'un coup. Le fichier reste à enregistrer.
export async function writeIn(project, file, changes) {
  openFile(project, file);
  const page = activePage();
  if (page?.kind !== 'file' || page.file !== file) return;
  if (!page.loaded) await fileText(page);
  if (!page.loaded) throw new Error(page.error || `« ${file} » ne se lit pas.`);
  if (page !== activePage()) return;   // on est allé ailleurs pendant qu'il se lisait
  render();                            // sa feuille est bâtie
  page.view.input.focus({ preventScroll: true });
  page.view.code.edits(changes(page));
  scheduleCheck(project, 0);           // l'IHM y trouve ce qu'on vient d'écrire
}

// Des constantes de ui.h ont changé de nom dans le dessin (pairs : l'ancienne → la nouvelle) : les sources du projet suivent. Une source ouverte
// change dans son onglet, où cela se défait ; une autre s'ouvre derrière l'onglet affiché, modifiée. Rien ne s'écrit sur le disque avant qu'on
// enregistre.
setSourceFollower(async (project, pairs) => {
  const done = [];
  for (const [file, known] of await readTexts(project)) {
    if (!isSource(file) || isGenerated(project, file) || !withConstants(known, pairs)) continue;
    openFile(project, file, 0, false);
    const page = S.tabs.find((t) => t.kind === 'file' && t.project === project && t.file === file);
    if (!page.loaded) await fileText(page);
    const change = page.loaded && withConstants(page.text, pairs);
    if (!change) continue;
    const { from, to, text, at } = change;
    if (page.view) {
      const { selectionStart: a, selectionEnd: b } = page.view.input;
      page.view.code.edit({ from, to, text, a: at(a), b: at(b) }, { keep: true });
    } else fileEdited(page, page.text.slice(0, from) + text + page.text.slice(to));
    done.push(file);
  }
  if (!done.length) return;
  emit('tabs');
  const [[was, now]] = pairs;
  toast(`${pairs.size > 1 ? `${pairs.size} constantes changent de nom` : `${was} devient ${now}`} : ${done.map((f) => `« ${f} »`).join(', ')} ${done.length > 1 ? 'suivent' : 'suit'}, à enregistrer avec l'IHM.`, 'info', 6000);
});

// --- Le clavier, le menu « Édition » -----------------------------------------------------------------

const browser = (command) => (page) => {
  page.view.input.focus({ preventScroll: true });
  document.execCommand(command);
};

// Coller depuis un menu demande une permission au navigateur ; Ctrl+V, jamais.
async function paste(page) {
  try {
    const text = (await navigator.clipboard.readText()).replace(/\r\n?/g, '\n');
    const { input, code } = page.view;
    if (text) code.edit({ from: input.selectionStart, to: input.selectionEnd, text });
    input.focus({ preventScroll: true });
  } catch {
    toast('Le navigateur garde le presse-papiers : collez avec Ctrl+V.');
  }
}

const ACTIONS = {
  undo: (page) => page.view.code.undo(),
  redo: (page) => page.view.code.redo(),
  cut: browser('cut'), copy: browser('copy'), paste,
  selectAll: (page) => page.view.input.select(),
  find: (page) => page.view.find.open(false),
  replace: (page) => page.view.find.open(true),
  next: (page) => page.view.find.next(),
  previous: (page) => page.view.find.next(true),
  line: gotoLine,
  definition: gotoDefinition,
  // La fiche du nom où est le curseur ; à défaut, ce que les bibliothèques ont d'approchant.
  library: async (page) => {
    if (!isSource(page.file)) return;
    const name = nameAt(page.view.code.text(), page.view.input.selectionStart);
    if (!name.word || !(await openNamed(page, name))) searchLibraries(name.word);
  },
  snippets: (page) => isSource(page.file) && showSnippets(),
  // De l'en-tête à la source du même nom, et retour.
  pair: (page) => (page.pair ? openFile(page.project, page.pair) : toast(`« ${lastPart(page.file)} » n'a ni en-tête ni source de ce nom dans le projet.`)),
  uses: (page) => {
    const { code, input } = page.view;
    const text = code.text();
    let a = input.selectionStart;
    let b = input.selectionEnd;
    if (a === b) {
      while (a > 0 && /\w/.test(text[a - 1])) a--;
      while (b < text.length && /\w/.test(text[b])) b++;
    }
    emit('project-search', { project: page.project, text: text.slice(a, b).split('\n')[0], word: true });
  },
  findAll: (page) => {
    const { code, input } = page.view;
    emit('project-search', { project: page.project, text: code.text().slice(input.selectionStart, input.selectionEnd).split('\n')[0] });
  },
};
for (const name of ['comment', 'duplicate', 'delete', 'moveUp', 'moveDown', 'indent', 'outdent']) {
  ACTIONS[name] = (page) => {
    page.view.input.focus({ preventScroll: true });
    page.view.code.command(name);
  };
}

export function fileCommand(name) {
  const page = shownFile();
  if (page) Promise.resolve(ACTIONS[name](page)).catch(reportError);
}

// Une touche, d'où que l'on soit dans la fenêtre quand un fichier est affiché ; vrai : traitée.
export function fileKey(e) {
  const page = shownFile();
  if (!page || document.querySelector('.backdrop, .menu')) return false;
  const mod = (e.ctrlKey || e.metaKey) && !e.altKey;
  const key = e.key.toLowerCase();
  const name = mod && !e.shiftKey ? { f: 'find', h: 'replace', g: 'line' }[key]
    : mod && key === 'f' ? 'findAll'
      : e.key === 'F3' && !mod ? (e.shiftKey ? 'previous' : 'next')
        : e.key === 'F12' && !mod ? (e.shiftKey ? 'uses' : 'definition')
          : e.key === 'F1' && e.shiftKey && !mod ? 'library'
            : e.ctrlKey && e.altKey && !e.shiftKey && (key === 'i' || e.code === 'KeyI') ? 'snippets'
              : e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey && key === 'o' && isSource(page.file) ? 'pair' : null;
  if (!name) return e.key === 'Escape' && page.view.find.close();
  fileCommand(name);
  return true;
}

// Ce qui change le texte : rien de cela pour un fichier que l'outil écrit.
const WRITES = new Set(['undo', 'redo', 'cut', 'paste', 'replace', 'comment', 'duplicate', 'delete', 'moveUp', 'moveDown', 'indent', 'outdent']);
const item = (name, label, hint, disabled = false) => ({
  key: 'm-file-' + name, label, hint, disabled: disabled || (WRITES.has(name) && !!shownFile()?.view.code.locked), action: () => fileCommand(name),
});

// Le clic droit dans le texte : ce que le curseur désigne, le presse-papiers, ce qu'on peut insérer.
function contextMenu(page) {
  const { code, input } = page.view;
  const chosen = input.selectionStart !== input.selectionEnd;
  const source = isSource(page.file);
  const named = !chosen && !!nameAt(code.text(), input.selectionStart).word;
  return [
    ...(source && !code.locked ? hereItems(page) : []),
    ...(source && named ? [item('definition', 'Aller à la définition', 'F12'), item('library', 'Sa fiche de bibliothèque', 'Maj+F1'), item('uses', 'Chercher ses usages', 'Maj+F12')] : []),
    '-',
    item('cut', 'Couper', 'Ctrl+X', !chosen), item('copy', 'Copier', 'Ctrl+C', !chosen), item('paste', 'Coller', 'Ctrl+V'),
    '-',
    source && !code.locked ? { key: 'm-file-insert', label: 'Insérer', items: insertItems(page) } : null,
    item('comment', 'Commenter, décommenter', 'Ctrl+:', code.plain),
    chosen ? item('findAll', 'Rechercher dans le projet…', 'Ctrl+Maj+F') : null,
  ].filter((it, k) => it && !(it === '-' && !k));
}

// Ce que le menu « Édition » propose quand un fichier est affiché ; null sinon.
export function fileEditMenu() {
  const page = shownFile();
  if (!page) return null;
  const { code, input } = page.view;
  const chosen = input.selectionStart !== input.selectionEnd;
  return [
    { ...item('undo', 'Annuler', 'Ctrl+Z', !code.canUndo), key: 'm-undo' },
    { ...item('redo', 'Rétablir', 'Ctrl+Y', !code.canRedo), key: 'm-redo' },
    '-',
    { ...item('cut', 'Couper', 'Ctrl+X', !chosen), key: 'm-cut' },
    { ...item('copy', 'Copier', 'Ctrl+C', !chosen), key: 'm-copy' },
    { ...item('paste', 'Coller', 'Ctrl+V'), key: 'm-paste' },
    { ...item('selectAll', 'Tout sélectionner', 'Ctrl+A'), key: 'm-select-all' },
    '-',
    item('find', 'Rechercher…', 'Ctrl+F'),
    item('replace', 'Remplacer…', 'Ctrl+H'),
    item('next', 'Place suivante', 'F3'),
    item('findAll', 'Rechercher dans le projet…', 'Ctrl+Maj+F'),
    '-',
    item('line', 'Aller à la ligne…', 'Ctrl+G'),
    item('definition', 'Aller à la définition', 'F12'),
    item('uses', 'Chercher ses usages', 'Maj+F12'),
    item('pair', isHeaderName(page.file) ? 'Aller à sa source' : 'Aller à son en-tête', 'Alt+O', !page.pair),
    item('library', 'Sa fiche de bibliothèque', 'Maj+F1', !isSource(page.file)),
    '-',
    isSource(page.file) && !code.locked ? { key: 'm-file-insert', label: 'Insérer', items: insertItems(page) } : null,
    {
      key: 'm-file-lines', label: 'Lignes',
      items: [
        item('comment', 'Commenter, décommenter', 'Ctrl+:', code.plain),
        item('duplicate', 'Dupliquer', 'Ctrl+D'),
        item('delete', 'Supprimer', 'Ctrl+Maj+K'),
        item('moveUp', 'Monter', 'Alt+↑'),
        item('moveDown', 'Descendre', 'Alt+↓'),
        item('indent', 'Décaler à droite', 'Tab'),
        item('outdent', 'Décaler à gauche', 'Maj+Tab'),
      ],
    },
  ];
}
