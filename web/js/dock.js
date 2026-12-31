// dock.js — panneau du bas : console (compilation et exécution), liste d'erreurs, code C++ généré.

import { h, clamp, debounce, wheelSideways } from './util.js';
import { heldIn } from './held.js';
import {
  S, on, proj, activeDoc, activePage, activeProject, shownProject, projectInfo, isTextProject, projectFiles, runArgs, setRunArgs, saveRunArgs, targetOf, openOptions, openVi, openGlobals, openMacros, openTypes, openFile, openView, overridesFor,
  reportError, sendInput, pageDoc, openViMacrosByName,
} from './store.js';
import { focusMacroRow } from './macros.js';
import { editElement } from './face.js';
import { api } from './api.js';
import { toast } from './dialogs.js';
import { highlighted } from './editor.js';
import { lastPart } from './skeletons.js';
import { icon } from './icons.js';
import { setPanel } from './panels.js';
import { openPane } from './searchpane.js';

let view = null;
let currentTab = 'console';
let codeFiles = [];
let codeFile = '';
let codeSeq = 0;

const pane = (name) => document.getElementById('pane-' + name);
const added = new Map();   // les onglets ajoutés (addDockTab) : nom -> { tools, serves }

// Un onglet de plus dans le panneau du bas : son nom (data-tab), son titre ; tools(root) met ses commandes à droite de la
// rangée, quand il est affiché ; serves(project), faux : il n'a rien à montrer de ce projet, et se cache. Rend le volet à
// remplir. Repliés, les onglets restent, et rouvrent le panneau.
export function addDockTab(name, title, tools = null, serves = null) {
  const btn = h('button', { type: 'button', role: 'tab', 'aria-selected': 'false', dataset: { tab: name } }, title);
  btn.addEventListener('click', () => openDockTab(name));
  document.querySelector('.dock-tabs').append(btn);
  const el = h('div', { id: 'pane-' + name, class: 'pane', hidden: true });
  document.querySelector('.dock-body').append(el);
  added.set(name, { tools, serves });
  return el;
}

// Montre un onglet du panneau du bas, et le panneau s'il était replié.
export function openDockTab(name) {
  setPanel('dock', true);
  showDockTab(name);
}

export function initDock(diagramView) {
  view = diagramView;
  for (const btn of document.querySelectorAll('.dock-tabs button')) {
    btn.addEventListener('click', () => openDockTab(btn.dataset.tab));
  }
  pane('console').append(
    h('pre', { id: 'console-out', class: 'console', tabindex: '0', 'aria-label': 'Sortie de la compilation et du programme' }),
    consoleForm());
  on('job', updateConsoleForm);
  updateConsoleForm();
  consoleInfo('F5 compile et exécute le projet actif ; sa sortie s\'affiche ici.');

  on('console-clear', () => {
    lineLength = 0;
    document.getElementById('console-out').replaceChildren();
    promptPending(false);
    showDockTab('console');
  });
  on('console', consoleAdd);
  on('build-refused', () => showDockTab('errors'));
  on('analysis', () => {
    renderErrors();
    refreshCodeSoon();
  });
  on('state', () => {
    showTabs();
    refreshCodeSoon();            // les variables globales ont pu changer
    renderErrors();               // le projet actif aussi
    // Ses arguments ne sont pas ceux d'un autre projet. Ceux du même ont pu changer dans la page de ses options : le champ les
    // montre, à moins qu'on n'y écrive.
    const now = launchOf(activeProject());
    const writing = document.activeElement?.matches('#dock-tools .args') && toolsFor.split('\n')[0] === now.split('\n')[0];
    if (toolsFor !== now && !writing) renderTools();
  });
  on('active', () => {
    showTabs();
    renderErrors();
    refreshCodeSoon();
  });

  initResize();
  renderTools();
  renderErrors();
}

export function showDockTab(name) {
  const changed = currentTab !== name;
  currentTab = name;
  for (const btn of document.querySelectorAll('.dock-tabs button')) {
    const on_ = btn.dataset.tab === name;
    btn.classList.toggle('active', on_);
    btn.setAttribute('aria-selected', String(on_));
    pane(btn.dataset.tab).hidden = !on_;
  }
  // Les outils de l'onglet ne sont refaits que s'il change : montrer la console à chaque lancement ne
  // doit pas retirer le clavier au champ des arguments, où l'on est peut-être en train d'écrire.
  if (changed) renderTools();
  if (name === 'code') refreshCode();
  if (name === 'search' && changed) openPane();
}

// Un projet textuel (après la 0.62) ne génère rien : l'onglet « Code C++ » n'a rien à y montrer. « Rechercher » cherche dans les
// fichiers de code : il lui en faut.
function showTabs() {
  const project = shownProject();
  const hidden = { code: isTextProject(project), search: !projectFiles(project).length };
  for (const [name, { serves }] of added) if (serves) hidden[name] = !serves(project);
  for (const [name, off] of Object.entries(hidden)) document.querySelector(`.dock-tabs button[data-tab="${name}"]`).hidden = off;
  if (hidden[currentTab]) showDockTab('console');
}

// Outils propres à chaque onglet, à droite de la barre d'onglets.
let toolsFor = '';   // ce que montre le champ des arguments : le projet, son programme cible, sa ligne de commande
const launchOf = (project) => [project, projectInfo(project)?.type, targetOf(project), runArgs(project)].join('\n');

export function renderTools() {
  const tools = document.getElementById('dock-tools');
  if (heldIn(tools, renderTools)) return;
  tools.replaceChildren();
  added.get(currentTab)?.tools?.(tools);
  if (currentTab === 'console') {
    const project = activeProject();
    toolsFor = launchOf(project);
    const text = isTextProject(project);
    const target = targetOf(project);
    const library = !target && (projectInfo(project)?.type || 'exe') !== 'exe';   // sans programme cible, rien ne s'exécute
    const args = h('input', {
      type: 'text', class: 'field args', value: runArgs(project), spellcheck: 'false', autocomplete: 'off',
      placeholder: target ? '"%FILAIRE_SORTIE%"' : text ? 'fichier.txt "deux mots" …' : '--nom=valeur …',
      disabled: project ? null : true,
      title: (target ? `Arguments passés à « ${target} », le programme cible du projet actif, « ${project} ». ` : project ? `Arguments passés au programme du projet actif, « ${project} ». ` : '')
        + (target || text ? `${target ? '' : 'Sa fonction main les reçoit dans argv. '}Des guillemets gardent les espaces.` : 'Chaque entrée du VI principal est une option --nom=valeur ; --help les liste.'),
      oninput: () => setRunArgs(project, args.value),
      onchange: () => saveRunArgs(project).catch(reportError),
    });
    const options = (label, key, tip) => h('button', { type: 'button', class: 'mini' + (typeof label === 'string' ? '' : ' ic'), 'data-key': 'run-options', title: tip, 'aria-label': tip, onclick: () => openOptions(project, 'execution', key) }, label);
    tools.append(
      ...(library ? [options('Choisir un programme cible…', 'run.program', 'Une bibliothèque ne s\'exécute pas seule : le programme qui la charge')] : [
        h('label', { class: 'tool-field', title: args.title }, h('span', {}, 'Arguments', h('span', { class: 'tool-more' }, target ? ' du programme cible' : ' du programme')), args),
        project ? options(icon('settings', 14), 'run.args', 'Options d\'exécution : dossier de travail, environnement…') : '',
      ]),
      h('button', {
        class: 'mini',
        onclick: () => {
          lineLength = 0;
          document.getElementById('console-out').replaceChildren();
        },
      }, 'Effacer'));
  } else if (currentTab === 'code') {
    // Un onglet par fichier généré : la rangée défile quand ils sont nombreux ou que leurs noms sont longs.
    const files = h('div', { class: 'file-tabs' });
    for (const f of codeFiles) {
      files.append(h('button', {
        class: 'file-tab' + (f.name === codeFile ? ' active' : ''),
        title: f.name,
        onclick: () => {
          codeFile = f.name;
          renderCode();
          renderTools();
        },
      }, f.name));
    }
    wheelSideways(files);
    tools.append(files);
    files.querySelector('.active')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    if (codeFiles.length) {
      tools.append(h('button', {
        class: 'mini',
        onclick: async () => {
          const f = codeFiles.find((x) => x.name === codeFile);
          try {
            await navigator.clipboard.writeText(f.content);
            toast('Code copié dans le presse-papiers.');
          } catch {
            toast('Copie impossible : sélectionnez le texte puis Ctrl+C.', 'error');
          }
        },
      }, 'Copier'));
    }
  }
}

// --- Console ---------------------------------------------------------------------------------------

function consoleInfo(text) {
  consoleAdd({ k: 'info', t: text });
}

// Une ligne du programme plus longue que cela n'est montrée qu'à son début (0.60) : un tableau de cent mille nombres écrit
// d'un trait figeait la page une demi-minute, le temps de le mettre en lignes.
const LINE_MAX = 20000;
const LINE_CUT = ' … (ligne trop longue : la suite n\'est pas affichée)';
let lineLength = 0;      // ce qui est déjà montré de la ligne en cours du programme

// Ce qu'on montre d'un texte du programme : chaque ligne jusqu'à LINE_MAX caractères, puis une mention.
function shownOutput(text) {
  let shown = '';
  for (const part of text.split(/(\n)/)) {
    if (part === '\n') {
      shown += part;
      lineLength = 0;
    } else if (lineLength <= LINE_MAX) {
      const room = LINE_MAX - lineLength;
      shown += part.length > room ? part.slice(0, room) + LINE_CUT : part;
      lineLength += part.length > room ? LINE_MAX + 1 : part.length;
    }
  }
  return shown;
}

function consoleAdd(entry) {
  const out = document.getElementById('console-out');
  const nearBottom = out.scrollHeight - out.scrollTop - out.clientHeight < 40;
  if (entry.k === 'out') {
    let last = out.lastElementChild;
    if (!last || !last.classList.contains('c-out')) {
      last = h('span', { class: 'c-out' });
      out.append(last);
    }
    last.append(document.createTextNode(shownOutput(entry.t)));
    promptPending(!entry.t.endsWith('\n'));
  } else if (entry.k === 'in') {
    // Ce qui a été saisi s'inscrit à la suite de l'invite, sur sa ligne, comme dans un terminal.
    out.append(h('span', { class: 'c-in' }, entry.t));
    promptPending(false);
  } else {
    // Une ligne de l'éditeur ne se colle pas à une invite restée sans retour à la ligne.
    const last = out.lastElementChild;
    if (last && !last.classList.contains('c-line') && !last.textContent.endsWith('\n')) out.append(document.createTextNode('\n'));
    out.append(h('div', { class: 'c-line c-' + entry.k }, entry.t));
  }
  if (nearBottom) out.scrollTop = out.scrollHeight;
}

// --- Saisie destinée au programme en cours -----------------------------------------------------------

const typed = [];        // dernières lignes envoyées, pour les rappeler avec les flèches
let recall = -1;

// Les lignes partent l'une après l'autre, dans l'ordre où elles ont été validées : deux requêtes lancées
// ensemble peuvent arriver au serveur dans l'autre ordre, et le programme lirait alors la seconde ligne
// avant la première (0.19). La fin de saisie suit le même chemin.
let inputQueue = Promise.resolve(true);
function queueInput(text, eof = false) {
  inputQueue = inputQueue.then(() => sendInput(text, eof));
  return inputQueue;
}

// La rangée sous la console : un champ, « Envoyer », « Fin de saisie ». Elle ne sert que pendant
// qu'un programme s'exécute ; ce qui y est saisi part vers son entrée standard, ligne par ligne.
function consoleForm() {
  const field = h('input', {
    id: 'console-in', type: 'text', class: 'field', spellcheck: 'false', autocomplete: 'off',
    'aria-label': 'Saisie destinée au programme en cours',
  });
  const send = async () => {
    // Le champ se vide aussitôt : ce qu'on y tape ensuite n'est pas effacé quand la ligne est partie.
    const text = field.value;
    field.value = '';
    recall = -1;
    if (!(await queueInput(text + '\n'))) {
      if (!field.value) field.value = text;   // la ligne n'est pas partie : elle reste à envoyer
      return;
    }
    if (text && typed[0] !== text) typed.unshift(text);
    typed.length = Math.min(typed.length, 50);
  };
  field.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
      // Rappel des lignes déjà envoyées.
      recall = clamp(recall + (e.key === 'ArrowUp' ? 1 : -1), -1, typed.length - 1);
      field.value = recall < 0 ? '' : typed[recall];
      e.preventDefault();
    } else if (e.key.toLowerCase() === 'd' && e.ctrlKey && !field.value) {
      e.preventDefault();
      queueInput('', true);
    }
  });
  return h('form', {
    id: 'console-form',
    class: 'console-form',
    onsubmit: (e) => {
      e.preventDefault();
      send();
    },
  },
  h('span', { class: 'console-caret', 'aria-hidden': 'true' }, '›'),
  field,
  h('button', { type: 'submit', class: 'mini', id: 'console-send', title: 'Envoie la ligne au programme (Entrée)' }, 'Envoyer'),
  h('button', {
    type: 'button', class: 'mini', id: 'console-eof',
    title: 'Dit au programme qu\'il n\'y a plus rien à lire (Ctrl+D dans le champ vide)',
    onclick: () => queueInput('', true),
  }, 'Fin de saisie'));
}

// Le champ n'est actif que pendant qu'un programme peut lire ce qu'on y saisit.
function updateConsoleForm() {
  const form = document.getElementById('console-form');
  if (!form) return;
  const open = !!(S.job.running && S.job.phase === 'run' && S.job.input);
  form.classList.toggle('open', open);
  for (const el of form.querySelectorAll('input, button')) el.disabled = !open;
  const field = document.getElementById('console-in');
  field.placeholder = open ? 'Saisie pour le programme, puis Entrée'
    : S.job.running && S.job.inputOver ? 'La saisie est terminée' : 'Saisie pour le programme, pendant qu\'il s\'exécute';   // un antivirus peut le retenir : il n'est pas encore parti
  if (!S.job.running) pendingPrompt = false;
  showPending();
}

// Le programme a écrit une invite sans retour à la ligne : il attend sans doute une réponse. Le champ
// le signale, et prend le clavier si l'on n'est pas en train de saisir autre chose. (L'invite peut
// arriver avant que l'éditeur sache que le programme a démarré : l'état se rejoue quand il l'apprend.)
let pendingPrompt = false;

function promptPending(pending) {
  pendingPrompt = pending;
  showPending();
}

function showPending() {
  const form = document.getElementById('console-form');
  if (!form) return;
  const waiting = pendingPrompt && form.classList.contains('open');
  const was = form.classList.contains('waiting');
  form.classList.toggle('waiting', waiting);
  if (!waiting || was || currentTab !== 'console') return;
  const active = document.activeElement;
  const busy = active && (active.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(active.tagName));
  if (!busy && !document.querySelector('.backdrop, .menu')) document.getElementById('console-in').focus();
}

// --- Erreurs ---------------------------------------------------------------------------------------

const errorCount = (project) => (proj(project).analysis?.diagnostics || []).filter((d) => d.severity === 'error').length;

// La liste est celle du projet affiché. Quand le projet actif en est un autre et qu'il contient des
// erreurs, elles suivent sous son nom : ce sont elles qui empêchent F5 de compiler.
function renderErrors() {
  const root = pane('errors');
  if (heldIn(root, renderErrors)) return;
  const count = document.getElementById('err-count');
  const shown = shownProject();
  const active = activeProject();
  const other = active && active !== shown && errorCount(active) > 0 ? active : null;
  root.replaceChildren();
  const errors = (shown ? errorCount(shown) : 0) + (other ? errorCount(other) : 0);
  count.hidden = errors === 0;
  count.textContent = String(errors);
  if (!shown && !other) {
    root.append(h('div', { class: 'dock-note' }, 'Aucun VI ouvert.'));
    return;
  }
  if (shown) renderProjectErrors(root, shown, false);
  if (other) renderProjectErrors(root, other, true);
}

function renderProjectErrors(root, project, titled) {
  const doc = activeDoc();
  const analysis = proj(project).analysis;
  const diags = analysis?.diagnostics || [];
  if (titled) root.append(h('div', { class: 'dock-note diag-project' }, `Projet actif « ${project} » : c'est lui que compile F5.`));
  if (!analysis) {
    root.append(h('div', { class: 'dock-note' }, 'Vérification en cours…'));
    return;
  }
  if (!diags.length) {
    // Un projet textuel n'est lu en entier que par le compilateur.
    root.append(h('div', { class: 'dock-note good' }, isTextProject(project) ? `Rien de signalé dans le projet « ${project} ». Ctrl+B le compile : ce que le compilateur y trouve s'affiche ici, à sa ligne.`
      : `Aucune erreur dans le projet « ${project} » : il peut être compilé.`));
    return;
  }
  // Les erreurs d'abord, puis les avertissements ; à l'intérieur, le VI affiché en premier.
  const rank = (d) => (d.severity === 'error' ? 0 : 2) + (d.vi === doc?.name && doc?.project === project ? 0 : 1);
  for (const d of [...diags].sort((a, b) => rank(a) - rank(b))) {
    // Une faute du projet : celle d'une macro mène à la page des macros (0.25), celle d'une globale à la leur.
    // Une faute d'une ligne d'une liste de macros (0.28) mène à cette ligne, sur la page du projet ou du VI.
    const row = typeof d.macro === 'number' ? d.macro : -1;
    // Celle d'un type (0.38), à la page des types : les messages du cœur y parlent du type ou de son champ.
    const page = row >= 0 ? 'macros' : d.vi || d.file ? null
      : /^(Le|Les|Un|Deux) (types?|champs?) |^La valeur initiale du champ |^types\.json/.test(d.message) ? 'types'
        : d.element || /^L'IHM « |^La commande d'arrêt de l'IHM « |^ihm\/[^ ]+\/vue\.ihm\.json|, que l'IHM appelle \(/.test(d.message) ? 'view'   // celle de l'IHM du projet, à son éditeur
          : /macro/i.test(d.message) ? 'macros' : /globale/i.test(d.message) ? 'globals' : null;
    root.append(h('button', {
      class: 'diag ' + d.severity,
      title: d.file ? `Ouvrir code/${d.file} à la ligne ${d.line}` : row >= 0 ? `Afficher la ligne ${row + 1} des macros ${d.vi ? 'du VI' : 'du projet'}` : d.vi && d.element ? 'Afficher l\'élément concerné, sur la face-avant du VI'
        : d.vi ? 'Afficher le bloc concerné'
        : page === 'macros' ? 'Ouvrir la page des macros' : page === 'types' ? 'Ouvrir la page des types' : page === 'view' ? 'Ouvrir l\'IHM, sur l\'élément concerné'
          : page ? 'Ouvrir la page des variables globales' : '',   // une faute de macro sans ligne
      onclick: async () => {
        if (d.file) {
          openFile(project, d.file, d.line);
          return;
        }
        if (row >= 0) {
          try {
            if (d.vi) await openViMacrosByName(project, d.vi);
            else openMacros(project);
            focusMacroRow(row);
          } catch (err) {
            reportError(err);
          }
          return;
        }
        if (page === 'macros') openMacros(project);
        else if (page === 'types') openTypes(project);
        else if (page === 'view') openView(project, true, d.element || /(?:l'élément|l'image|le bloc de HTML|la fenêtre) « ([^ »]+) »/.exec(d.message)?.[1] || null);
        else if (page) openGlobals(project);
        if (!d.vi) return;
        try {
          await openVi(project, d.vi);
          if (d.element) editElement(activeDoc(), d.element);
          if (d.node) view.focusNode(d.node);
          // Une ligne d'un nœud de code : son texte s'ouvre, la ligne sélectionnée.
          if (d.node && d.line > 0) view.editCodeAt(d.node, d.line);
        } catch (err) {
          reportError(err);
        }
      },
    },
    h('span', { class: 'diag-sev' }, d.severity === 'error' ? 'Erreur' : 'Avertissement'),
    // Un membre de classe (0.41) : « mesurer (Capteur) » plutôt que sa clé.
    h('span', { class: 'diag-vi' }, d.vi ? (d.vi.includes(':') ? `${d.vi.slice(d.vi.indexOf(':') + 1)} (${d.vi.slice(0, d.vi.indexOf(':'))})` : d.vi) : d.file ? lastPart(d.file) : 'Projet'),
    h('span', { class: 'diag-msg' }, d.message)));
  }
}

// --- Code C++ --------------------------------------------------------------------------------------

const refreshCodeSoon = debounce(() => {
  if (currentTab === 'code') refreshCode();
}, 120);

async function refreshCode() {
  const page = activePage();
  const doc = activeDoc() || pageDoc(page);   // les macros d'un VI (0.28) : le code de ce VI, qui les définit
  const root = pane('code');
  const seq = ++codeSeq;
  if (!doc && page?.kind !== 'globals' && page?.kind !== 'macros' && page?.kind !== 'types') {
    codeFiles = [];
    root.replaceChildren(h('div', { class: 'dock-note' }, page?.kind === 'file' ? 'Ce fichier est compilé tel que vous l\'écrivez : rien n\'est généré à partir de lui.' : 'Aucun VI ouvert.'));
    renderTools();
    return;
  }
  try {
    // La page des variables globales montre les deux fichiers qui les portent.
    // La page des macros (0.25), fl_macros.h.
    const res = doc
      ? await api.codegen(doc.project, doc.name, overridesFor(doc.project))
      : page.kind === 'macros' ? await api.codegenMacros(page.project, overridesFor(page.project))
        : page.kind === 'types' ? await api.codegenTypes(page.project, overridesFor(page.project))   // fl_types.h et fl_types.cpp (0.38)
          : await api.codegenGlobals(page.project, overridesFor(page.project));
    if (seq !== codeSeq) return;
    codeFiles = res.files || [];
    if (!res.ok) {
      root.replaceChildren(h('div', { class: 'dock-note bad' }, res.error + ' Consultez l\'onglet Erreurs.'));
      renderTools();
      return;
    }
    if (!codeFiles.some((f) => f.name === codeFile)) {
      // Pour un VI, le fichier qui porte son code : son source, ou son en-tête s'il est un modèle variadique
      // (0.22) ; pour les variables globales, l'en-tête qui les déclare.
      const source = doc ? codeFiles.find((f) => f.code) || codeFiles.find((f) => f.name.endsWith('.cpp') && f.name !== 'main.cpp') : null;
      codeFile = (source || codeFiles[0])?.name || '';
    }
    renderCode();
    renderTools();
  } catch (err) {
    if (seq === codeSeq) root.replaceChildren(h('div', { class: 'dock-note bad' }, err.message));
  }
}

function renderCode() {
  const f = codeFiles.find((x) => x.name === codeFile);
  const pre = h('pre', { class: 'code', tabindex: '0', 'aria-label': 'Code C++ généré : ' + codeFile });
  if (f) pre.append(highlight(f.content));
  pane('code').replaceChildren(pre);
}

// Coloration du C++ généré (0.31 : le découpage de l'éditeur, cpp.js) : commentaires, chaînes,
// directives, nombres, mots-clés, types, fonctions de VI.
function highlight(code) {
  return highlighted(code, { vi: true });
}

// --- Hauteur du panneau ----------------------------------------------------------------------------

function initResize() {
  const handle = document.getElementById('dock-resize');
  const center = document.getElementById('center');
  const apply = (px) => center.style.setProperty('--dock', clamp(px, 90, Math.max(120, window.innerHeight - 220)) + 'px');
  try {
    const saved = Number(localStorage.getItem('filaire.dock'));
    if (saved) apply(saved);
  } catch { /* stockage indisponible */ }
  handle.addEventListener('pointerdown', (e) => {
    handle.setPointerCapture(e.pointerId);
    const startY = e.clientY;
    const startH = document.getElementById('dock').getBoundingClientRect().height;
    const move = (ev) => apply(startH + (startY - ev.clientY));
    const up = () => {
      handle.removeEventListener('pointermove', move);
      handle.removeEventListener('pointerup', up);
      try {
        localStorage.setItem('filaire.dock', String(Math.round(document.getElementById('dock').getBoundingClientRect().height)));
      } catch { /* stockage indisponible */ }
    };
    handle.addEventListener('pointermove', move);
    handle.addEventListener('pointerup', up);
  });
}
