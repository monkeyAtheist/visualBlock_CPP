// main.js — démarrage de l'éditeur : barre d'outils, onglets, raccourcis clavier.

import { h, s, wheelSideways } from './util.js';
import { heldIn } from './held.js';
import {
  S, on, emit, proj, activeDoc, activeTab, activePage, activeProject, shownProject, projectInfo, projectFiles, isTextProject, isDoc, loadState, restoreSession, showTab, closeTab, closeTabs, saveDoc, saveFile,
  saveView, undoView,
  build, stopJob, resumeJob, saveSettings, scheduleCheck, setActiveProject, reportError, reveal, editedDoc, classMembers, viShown, memberShown, showFace, openOptions, targetOf,
} from './store.js';
import { api } from './api.js';
import { startPresence } from './presence.js';
import { DiagramView } from './diagram.js';
import { initSidebar, showInTree } from './sidebar.js';
import { initInspector } from './inspector.js';
import { initDock, showDockTab, openDockTab } from './dock.js';
import { initGlobalsPage } from './globals.js';
import { initMacrosPage } from './macros.js';
import { initTypesPage } from './typespage.js';
import { initLibraryPage } from './libpage.js';
import { initOptionsPage } from './options.js';
import { initFilePage, shownFile, fileKey, fileCommand } from './filepage.js';
import { initSearchPane } from './searchpane.js';
import { showMenu } from './dialogs.js';
import { showHelp } from './help.js';
import { openInstruments } from './instruments.js';
import { initFace, runFace, faceKey } from './face.js';
import { initDesigner, designerKey, designerPage } from './designer.js';
import { loadElementTable } from './elementfields.js';
import { setElementTable } from './ihmprops.js';
import { icon } from './icons.js';
import { initTheme } from './theme.js';
import { initPanels } from './panels.js';
import { initToolbox } from './toolbox.js';
import { initLibraries } from './libraries.js';
import { initMenubar } from './menubar.js';
import { initStatusbar } from './statusbar.js';
import { showSettings } from './settings.js';
import { initDebugSheet } from './debugsheet.js';
import { initDebugPanel, debugKey, debugStatus } from './debugpanel.js';
import { paused } from './debug.js';
import { lastPart } from './skeletons.js';

const $ = (id) => document.getElementById(id);

const view = new DiagramView($('canvas-wrap'));
initSidebar(view);
initInspector(view);
initDock(view);
initGlobalsPage(view);
initMacrosPage();
initTypesPage();
initLibraryPage();
initFilePage();
initOptionsPage();
initSearchPane(openDockTab);
initDesigner();
initFace();
initTheme();
initLibraries();
initToolbox();
initPanels();
initStatusbar();
initDebugSheet(view);
initDebugPanel(view);

// ---------------------------------------------------------------------------------------------
// Onglets
// ---------------------------------------------------------------------------------------------

function renderTabs() {
  const root = $('tabs');
  if (heldIn(root, renderTabs)) return;
  root.replaceChildren();
  const severalProjects = new Set(S.tabs.filter((d) => d.project).map((d) => d.project)).size > 1;   // un élément à soi n'est d'aucun
  S.tabs.forEach((d, i) => {
    const page = !isDoc(d);   // page du projet : son nom ne dit rien sans celui du projet
    // Un membre de classe (0.41) : « lire », sa classe en petit, comme le projet d'une page.
    const member = !page && d.cls ? d.member : null;
    // Une surcharge (0.45) : le nom de sa fonction, et les noms de ses entrées.
    const shown = page ? null : member !== null
      ? memberShown(d.project, d.cls, classMembers(d.project, d.cls).find((x) => x.name === member) || { name: member, role: d.role })
      : viShown(d.project, d.name);
    root.append(h('div', {
      class: 'tab' + (i === S.active ? ' active' : '') + (page ? ' page' : ''),
      role: 'tab',
      'aria-selected': String(i === S.active),
      title: d.project ? `${d.project} / ${d.name}` : `Votre élément « ${d.name} », dans tous vos projets`,
      onclick: () => showTab(i),
      onauxclick: (e) => {
        if (e.button === 1) closeTab(i);
      },
      oncontextmenu: (e) => {
        e.preventDefault();
        tabMenu(d, e.clientX, e.clientY);
      },
    },
    h('span', { class: 'tab-name' }, shown ? shown.name : d.kind === 'file' ? lastPart(d.name) : d.name, shown?.sig ? h('span', { class: 'tab-sig' }, ' ' + shown.sig) : null),
    member !== null ? h('span', { class: 'tab-proj tab-class' }, d.cls) : null,
    // Un fichier d'un sous-dossier : son nom, et ce dossier en petit.
    d.kind === 'file' && d.name.includes('/') ? h('span', { class: 'tab-proj tab-folder' }, d.name.slice(0, d.name.lastIndexOf('/'))) : null,
    !d.project ? h('span', { class: 'tab-proj' }, 'élément') : severalProjects || (page && !isTextProject(d.project)) ? h('span', { class: 'tab-proj' }, d.project) : null,
    !page && d.face ? h('span', { class: 'tab-face', title: 'Sa face-avant est affichée (Ctrl+E : son diagramme)' }, 'face-avant') : null,
    d.dirty ? h('span', { class: 'dot-dirty', title: 'Modifications non enregistrées' }) : null,
    h('button', {
      class: 'tab-close',
      title: 'Fermer',
      'aria-label': `Fermer ${d.name}`,
      onclick: (e) => {
        e.stopPropagation();
        closeTab(i);
      },
    }, '×')));
  });
  // Plus d'onglets que de place : la barre défile, et l'onglet affiché reste en vue.
  root.querySelector('.tab.active')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
}

wheelSideways($('tabs'));

// Menu d'un onglet, au clic droit : le fermer, fermer les autres, ceux de droite, tous ; enregistrer ;
// retrouver son VI dans l'arborescence. L'onglet visé n'a pas besoin d'être celui qui est affiché.
function tabMenu(tab, x, y) {
  const at = S.tabs.indexOf(tab);
  const others = S.tabs.filter((d) => d !== tab);
  const right = S.tabs.slice(at + 1);
  const saved = S.tabs.filter((d) => !d.dirty);
  const vi = isDoc(tab);
  showMenu(x, y, [
    { label: 'Fermer', hint: 'clic milieu', action: () => closeTab(S.tabs.indexOf(tab)) },
    { label: 'Fermer les autres', disabled: !others.length, action: () => closeTabs(others) },
    { label: 'Fermer les onglets à droite', disabled: !right.length, action: () => closeTabs(right) },
    { label: 'Fermer les onglets sans modification', disabled: !saved.length || saved.length === S.tabs.length, action: () => closeTabs(saved) },
    { label: 'Tout fermer', action: () => closeTabs([...S.tabs]) },
    '-',
    vi || tab.kind === 'file' || tab.kind === 'view' ? {
      label: 'Enregistrer',
      hint: 'Ctrl+S',
      disabled: !tab.dirty,
      action: () => saveTab(tab),
    } : null,
    ...(tab.project ? [
      { label: 'Montrer dans l\'arborescence', action: () => showInTree(tab.project, vi ? tab.name : null, vi ? undefined : tab.kind, tab.file) },
      { label: 'Ouvrir le dossier du projet', action: () => reveal('project', tab.project).catch(reportError) },
    ] : [{ label: 'Ouvrir le dossier de vos éléments', action: () => reveal('own').catch(reportError) }]),
  ]);
}

// ---------------------------------------------------------------------------------------------
// Barre d'outils
// ---------------------------------------------------------------------------------------------

let statusTimer = 0;

function setStatus(text, kind = '') {
  const el = $('status');
  el.textContent = text;
  el.title = text;          // coupé dans une fenêtre étroite, il se lit au survol
  el.className = kind;
  clearTimeout(statusTimer);
  if (text && kind !== 'busy') statusTimer = setTimeout(() => setStatus(''), 4000);
}

// Flèche d'exécution : entière quand le projet est exécutable, brisée quand il contient des erreurs.
function drawRunArrow(broken) {
  const arrow = $('run-arrow');
  arrow.replaceChildren(broken
    ? s('g', {}, s('path', { d: 'M1 5h6l-2.5 4H1z' }), s('path', { d: 'M9.5 5H11V1l8 6-8 6V9H7z' }))
    : s('path', { d: 'M1 5h10V1l8 6-8 6V9H1z' }));
}

// Annuler, rétablir : dans un VI, dans le dessin de la vue web, dans le texte d'un fichier.
function updateUndo() {
  const undoable = activeDoc() || designerPage();
  const code = shownFile()?.view.code;
  $('btn-undo').disabled = !(code ? code.canUndo : undoable?.undoStack.length);
  $('btn-redo').disabled = !(code ? code.canRedo : undoable?.redoStack.length);
}
on('file-caret', updateUndo);

function updateToolbar() {
  const doc = activeDoc();
  const running = S.job.running;
  $('btn-save').disabled = !(doc || editedFile() || editedView())?.dirty;
  updateUndo();
  const project = activeProject();
  $('btn-run').disabled = !project || running;
  $('btn-build').disabled = !project || running;
  $('btn-stop').disabled = !running;

  const analysis = project ? proj(project).analysis : null;
  const errors = analysis ? analysis.diagnostics.filter((d) => d.severity === 'error').length : 0;
  drawRunArrow(errors > 0);
  $('btn-run').classList.toggle('broken', errors > 0);
  $('btn-run').title = !project ? 'Ce workspace ne contient aucun projet'
    : errors > 0 ? `Le projet actif, « ${project} », contient des erreurs : voir l'onglet Erreurs`
      : targetOf(project) ? `Compiler la bibliothèque du projet actif, « ${project} », puis lancer son programme cible, « ${targetOf(project)} » (F5)`
      : (projectInfo(project)?.type || 'exe') !== 'exe' ? `Compiler la bibliothèque du projet actif, « ${project} » (F5).${isTextProject(project) ? '' : ' Pour essayer un VI : sa face-avant, « Exécuter ce VI »'}`
        : `Exécuter le projet actif, « ${project} » (F5). Il n'est recompilé que si quelque chose a changé`;
  $('btn-build').title = project ? `Compiler « ${project} » sans l'exécuter (Ctrl+B). Rien n'est recompilé si rien n'a changé ; avec Maj, tout l'est`
    : 'Compiler sans exécuter (Ctrl+B)';
  $('run-label').textContent = !running ? RUN_LABELS[0] : S.job.phase !== 'run' ? RUN_LABELS[1] : paused() ? 'En pause' : RUN_LABELS[2];
}

// Le bouton d'exécution change de libellé pendant qu'il travaille. Sa largeur, elle, ne change pas :
// c'est celle du plus long des trois, mesurée une fois. Sans cela la barre d'outils, qui passe à la
// ligne quand elle manque de place, gagnait une ligne le temps d'une compilation à certaines largeurs
// de fenêtre, et toute la page sautait.
const RUN_LABELS = ['Exécuter', 'Compilation…', 'Exécution…'];

function settleRunLabel() {
  const button = $('btn-run');
  button.style.minWidth = '';   // une mesure d'avant (une autre police) ne doit pas fausser celle-ci
  let widest = 0;
  for (const text of RUN_LABELS) {
    $('run-label').textContent = text;
    widest = Math.max(widest, button.getBoundingClientRect().width);
  }
  $('run-label').textContent = RUN_LABELS[0];
  button.style.minWidth = Math.ceil(widest) + 'px';
}

// Le projet actif se choisit aussi dans la barre d'outils, à côté du bouton qui le lance.
function renderProjects() {
  const sel = $('sel-project');
  const list = S.info?.projects || [];
  sel.replaceChildren();
  if (!list.length) sel.append(h('option', { value: '' }, 'Aucun projet'));
  for (const p of list) sel.append(h('option', { value: p.name }, p.name));
  sel.value = activeProject() || '';
  sel.disabled = !list.length || S.job.running;
  sayChoice(sel);
}

// Une liste de la barre d'outils peut couper le nom choisi : il se lit en entier au survol, devant ce que la liste règle.
function sayChoice(sel) {
  const name = sel.selectedOptions[0]?.value ? sel.selectedOptions[0].textContent : '';
  sel.title = (name && name + '\n') + sel.closest('.tb-field').title;
}

function renderToolchains() {
  const sel = $('sel-toolchain');
  const list = S.info?.toolchains || [];
  sel.replaceChildren();
  if (!list.length) sel.append(h('option', { value: '' }, 'Aucun compilateur trouvé'));
  for (const t of list) sel.append(h('option', { value: t.id, title: t.path }, t.name));
  sel.append(h('option', { value: '__refresh' }, 'Rechercher à nouveau…'));
  const wanted = S.info?.settings?.toolchain;
  sel.value = list.some((t) => t.id === wanted) ? wanted : (list[0]?.id ?? '');
  sayChoice(sel);
  $('chk-debug').checked = !!S.info?.settings?.debug;
}

const editedFile = () => (activePage()?.kind === 'file' ? activePage() : null);
// La vue web d'un projet, dans son éditeur : elle s'enregistre et s'annule comme un VI.
const editedView = () => (activePage()?.kind === 'view' ? activePage() : null);

function save() {
  return saveTab(editedFile() || editedView() || editedDoc());   // le VI de l'onglet, ou celui dont la page montre les macros (0.28)
}

async function saveTab(tab) {
  if (!tab || !tab.dirty) return;
  try {
    if (!(isDoc(tab) ? (await saveDoc(tab), true) : tab.kind === 'view' ? await saveView(tab) : await saveFile(tab))) return;
    setStatus('Enregistré', 'good');
  } catch (err) {
    reportError(err);
  }
}

// Les pictogrammes de la barre d'outils : le nom de chaque bouton est dans son infobulle et son aria-label.
for (const [id, name] of [['btn-save', 'save'], ['btn-undo', 'undo'], ['btn-redo', 'redo'], ['btn-build', 'build'], ['btn-stop', 'stop'],
  ['btn-instruments', 'instruments'], ['btn-settings', 'settings'], ['btn-help', 'help'], ['btn-new-project', 'add-project'], ['btn-workspace-menu', 'more'],
  ['fold-left', 'fold-left'], ['fold-right', 'fold-right'], ['fold-dock', 'fold-down']]) $(id).replaceChildren(icon(name));

async function saveAll() {
  for (const tab of S.tabs.filter((d) => d.dirty)) await saveTab(tab);
}

initMenubar(view, { save, saveAll });

$('btn-help').addEventListener('click', () => showHelp());
$('btn-settings').addEventListener('click', () => showSettings());
$('btn-instruments').addEventListener('click', () => openInstruments(view));
$('btn-save').addEventListener('click', save);
$('btn-undo').addEventListener('click', () => (shownFile() ? fileCommand('undo') : designerPage() ? undoView(designerPage()) : activeDoc()?.undo()));
$('btn-redo').addEventListener('click', () => (shownFile() ? fileCommand('redo') : designerPage() ? undoView(designerPage(), true) : activeDoc()?.redo()));
$('btn-run').addEventListener('click', () => build(true));
$('btn-build').addEventListener('click', (e) => build(false, e.shiftKey));   // Maj : recompiler quand même (0.34.1)
$('btn-stop').addEventListener('click', () => stopJob());
$('btn-diagram').addEventListener('click', () => showFace(activeDoc(), false));
$('btn-face').addEventListener('click', () => showFace(activeDoc(), true));
$('chk-debug').addEventListener('change', (e) => saveSettings({ debug: e.target.checked }).catch(reportError));
$('sel-project').addEventListener('change', (e) => setActiveProject(e.target.value).catch((err) => {
  reportError(err);
  renderProjects();   // le choix refusé ne reste pas affiché
}));
$('sel-toolchain').addEventListener('change', async (e) => {
  try {
    if (e.target.value === '__refresh') {
      await api.refreshToolchains();
      await loadState();
      setStatus(S.info.toolchains.length ? 'Compilateurs mis à jour' : 'Aucun compilateur trouvé', S.info.toolchains.length ? 'good' : 'bad');
    } else {
      await saveSettings({ toolchain: e.target.value });
    }
  } catch (err) {
    reportError(err);
  }
});

// ---------------------------------------------------------------------------------------------
// Événements de l'état
// ---------------------------------------------------------------------------------------------

on('state', () => {
  renderToolchains();
  renderProjects();
  renderTabs();
  updateToolbar();
  if (activeDoc()) view.render();   // les variables globales du projet ont pu changer
});

on('active', () => {
  const doc = activeDoc();
  const tab = activeTab();
  // Une page de projet prend la place de la feuille ; la face-avant d'un VI (0.59), celle de son diagramme.
  const face = !!doc?.face;
  $('canvas-wrap').hidden = !!activePage() || face;
  $('page').hidden = !activePage();
  $('view-switch').hidden = !doc;
  $('btn-diagram').classList.toggle('on', !!doc && !face);
  $('btn-face').classList.toggle('on', face);
  view.setDoc(face ? null : doc);   // le diagramme caché n'a rien à dessiner : il se retrouvera à sa taille
  renderTabs();
  updateToolbar();
  document.title = tab ? `${tab.name} — ${tab.project} — Filaire` : 'Filaire';
});

on('doc', (doc) => {
  if (doc === activeDoc()) view.render();
  renderTabs();
  updateToolbar();
  scheduleCheck(doc.project);
});

on('doc-saved', () => {
  renderTabs();
  updateToolbar();
});

// Un VI ouvert derrière l'onglet affiché (0.50) : la barre des onglets le montre, rien d'autre ne change.
on('tabs', () => {
  renderTabs();
  updateToolbar();
});

on('analysis', (project) => {
  if (activeDoc()?.project === project) view.render();
  renderTabs();   // les entrées d'une surcharge, dans son onglet (0.45)
  updateToolbar();
});

// La page d'un projet peut rester ouverte alors que le projet a disparu du workspace.
on('state', () => {
  const page = activePage();
  if (page && !S.info.projects.some((p) => p.name === page.project)) closeTab(S.active);
});

on('job', () => {
  updateToolbar();
  renderProjects();
  if (S.job.running) setStatus(S.job.phase === 'run' ? debugStatus() || 'Exécution en cours' : 'Compilation en cours', 'busy');
  else setStatus(S.job.ok ? (S.job.run ? 'Programme terminé' : 'Compilation réussie') : 'Terminé avec une erreur', S.job.ok ? 'good' : 'bad');
});

on('build-refused', () => setStatus('Le projet contient des erreurs', 'bad'));

// Le programme que l'on débogue s'est arrêté, ou est reparti.
on('debug', () => {
  if (!S.job.running || S.job.phase !== 'run') return;
  $('run-label').textContent = paused() ? 'En pause' : RUN_LABELS[2];
  setStatus(debugStatus() || 'Exécution en cours', 'busy');
});

// La police de l'interface a changé (Paramètres) : les blocs se mesurent à nouveau, la feuille se redessine.
on('theme', () => {
  settleRunLabel();
  if (activeDoc()) view.render();
});

// ---------------------------------------------------------------------------------------------
// Clavier
// ---------------------------------------------------------------------------------------------

document.addEventListener('keydown', (e) => {
  // La fenêtre des instruments (0.30) garde le clavier : rien ne doit toucher au diagramme qu'elle couvre.
  if (document.querySelector('.inst-window')) return;
  const t = e.target;
  const editing = t.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName);
  const mod = e.ctrlKey || e.metaKey;
  const key = e.key.toLowerCase();

  // Raccourcis valables partout, même pendant une saisie.
  if (mod && key === 's') {
    e.preventDefault();
    if (editing && !editedFile()) t.blur();   // valide le champ en cours avant d'enregistrer
    setTimeout(save, 0);
    return;
  }
  // Ce qui lance le programme le valide aussi : il part avec ce qu'on voit. La console garde le clavier, pour relancer ; ses
  // arguments s'enregistrent sans qu'on les quitte (saveRunArgs).
  if ((/^F(5|1[01])$/.test(e.key) || (mod && key === 'b')) && editing && !S.job.running && !editedFile() && !t.closest('#dock')) t.blur();
  // Le débogage : F8, F9, F10, F11, et F5 quand le programme attend.
  if (/^F(5|8|9|1[01])$/.test(e.key) && !document.querySelector('.backdrop') && debugKey(e, editing)) {
    e.preventDefault();
    return;
  }
  if (e.key === 'F5') {
    e.preventDefault();
    build(true);
    return;
  }
  if (mod && key === 'b') {
    e.preventDefault();
    build(false, e.shiftKey);   // Ctrl+Maj+B : recompiler même si rien n'a changé (0.34.1)
    return;
  }
  // Les paramètres et l'aide, d'où que l'on soit, sauf sous une autre fenêtre.
  if (mod && e.key === ',' && !document.querySelector('.backdrop')) {
    e.preventDefault();
    if (editing) t.blur();
    showSettings();
    return;
  }
  if (e.key === 'F1' && !(e.shiftKey && shownFile()) && !document.querySelector('.backdrop')) {     // Maj+F1, dans un fichier : filepage.js
    e.preventDefault();
    showHelp();
    return;
  }
  // La face-avant (0.59) : Ctrl+E passe du diagramme à elle, et retour ; Ctrl+R exécute ce VI seul, comme dans LabVIEW.
  if (mod && !e.shiftKey && !e.altKey && key === 'e' && activeDoc() && !document.querySelector('.backdrop')) {
    e.preventDefault();
    if (editing) t.blur();
    showFace(activeDoc());
    return;
  }
  if (mod && !e.shiftKey && !e.altKey && key === 'r' && activeDoc() && !document.querySelector('.backdrop')) {
    e.preventDefault();
    if (editing) t.blur();
    runFace(activeDoc());
    return;
  }

  // Un fichier de code : rechercher, aller à une ligne, à une définition. Dans tout le projet, d'où que l'on soit.
  if (fileKey(e)) {
    e.preventDefault();
    return;
  }
  if (mod && e.shiftKey && !e.altKey && key === 'f' && !document.querySelector('.backdrop') && projectFiles(shownProject()).length) {
    e.preventDefault();
    emit('project-search', { project: shownProject() });
    return;
  }

  if (editing || document.querySelector('.backdrop, .menu')) return;
  // Les options du projet qu'on regarde, comme les propriétés d'un projet sous Windows.
  if (e.altKey && !mod && !e.shiftKey && e.key === 'Enter' && (shownProject() || activeProject())) {
    e.preventDefault();
    openOptions(shownProject() || activeProject());
    return;
  }
  // L'éditeur de la vue web a ses raccourcis : annuler, choisir, déplacer, retirer ses éléments.
  if (editedView()) {
    if (designerKey(e)) e.preventDefault();
    return;
  }
  // La page des macros d'un VI (0.28) : Ctrl+Z et Ctrl+Y y annulent et rétablissent dans le VI.
  const page = !activeDoc() ? editedDoc() : null;
  if (page && mod && (key === 'z' || key === 'y')) {
    e.preventDefault();
    if (key === 'z' && !e.shiftKey) page.undo();
    else page.redo();
    return;
  }
  const doc = activeDoc();
  if (!doc) return;

  // Un fil câblé au clic : Échap l'abandonne, Retour arrière retire son dernier point d'ancrage, Suppr
  // supprime le fil qu'on a décroché d'une entrée. Un raccourci qui changerait le diagramme
  // l'abandonne d'abord.
  if (view.wiring) {
    if (e.key === 'Escape') {
      e.preventDefault();
      view.cancelWiring();
      return;
    }
    if (e.key === 'Backspace') {
      e.preventDefault();
      view.dropAnchor();
      return;
    }
    if (e.key === 'Delete') {
      e.preventDefault();
      view.deleteWiring();
      return;
    }
    if (mod || e.key.startsWith('Arrow')) view.cancelWiring();
  }
  // Un bloc pris dans la boîte à outils : Échap le rend, bien que le clavier soit encore dans la colonne où on l'a pris.
  if (view.armed && e.key === 'Escape') {
    view.disarm();
    return;
  }

  if (mod && key === 'z' && !e.shiftKey) {
    e.preventDefault();
    doc.undo();
    return;
  }
  if (mod && (key === 'y' || (key === 'z' && e.shiftKey))) {
    e.preventDefault();
    doc.redo();
    return;
  }

  // Les raccourcis du diagramme ne s'appliquent pas quand le clavier est dans un panneau.
  if (t.closest?.('#dock, #right, #left')) return;

  // La face-avant a les siens : choisir, déplacer, retirer ses éléments.
  if (doc.face) {
    if (faceKey(e)) e.preventDefault();
    return;
  }

  if (mod && key === 'a') {
    e.preventDefault();
    view.selectAll();
  } else if (mod && key === 'c') {
    if (!String(window.getSelection())) view.copy();
  } else if (mod && key === 'x') {
    e.preventDefault();
    view.cut();
  } else if (mod && key === 'v') {
    e.preventDefault();
    view.paste();
  } else if (mod && key === 'd') {
    e.preventDefault();
    view.duplicate();
  } else if (e.key === 'Delete' || e.key === 'Backspace') {
    e.preventDefault();
    view.deleteSelection();
  } else if (e.key === 'Escape') {
    view.disarm();
    view.cancelDrag();
  } else if (key === 'f' && !mod) {
    view.fit();
  } else if (key === 'o' && !mod) {
    view.setShowOrder(!view.showOrder);
  } else if (e.key === 'ArrowLeft' || e.key === 'ArrowRight' || e.key === 'ArrowUp' || e.key === 'ArrowDown') {
    e.preventDefault();
    const step = 10;
    view.nudge(e.key === 'ArrowLeft' ? -step : e.key === 'ArrowRight' ? step : 0, e.key === 'ArrowUp' ? -step : e.key === 'ArrowDown' ? step : 0);
  } else if (e.key === ' ') {
    e.preventDefault();
    view.spaceDown = true;   // Espace maintenu + glisser : déplace la vue
  }
});

document.addEventListener('keyup', (e) => {
  if (e.key === ' ') view.spaceDown = false;
});

window.addEventListener('blur', () => {
  view.spaceDown = false;
});

// Fermer la fenêtre avec des modifications en cours, ou pendant qu'un programme tourne (il s'arrêterait
// avec Filaire, quand l'outil s'arrête avec sa fenêtre), demande confirmation.
window.addEventListener('beforeunload', (e) => {
  if (S.tabs.some((d) => d.dirty) || S.job?.running) {
    e.preventDefault();
    e.returnValue = '';
  }
});

// ---------------------------------------------------------------------------------------------
// Démarrage
// ---------------------------------------------------------------------------------------------

settleRunLabel();
startPresence();

(async () => {
  try {
    await loadState();
    setElementTable(await loadElementTable());   // les réglages qu'un nœud « Propriétés » lit et écrit (ihmprops.js)
    await restoreSession();
    if (!S.tabs.length) emit('active');
    await resumeJob();
    for (const t of S.info.toolchains) {
      if (t.hint) emit('console', { k: 'err', t: t.hint });
    }
    if (!S.info.toolchains.length) {
      showDockTab('console');
      emit('console', {
        k: 'err',
        t: 'Aucun compilateur C++ trouvé. Installez MinGW-w64 (g++), LLVM (clang++) ou Visual Studio, ajoutez-le au PATH, '
          + 'puis choisissez « Rechercher à nouveau… » dans la liste Compilateur.',
      });
    }
  } catch (err) {
    reportError(err);
  }
})();
