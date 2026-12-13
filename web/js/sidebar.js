// sidebar.js — colonne de gauche : arborescence workspace / projets / VI, et palette de blocs.
//
// L'arborescence montre le workspace : ses projets, dont le projet actif (celui que compilent F5 et
// Ctrl+B), et sous chacun ses variables globales puis ses VI, les sous-VI rangés sous les VI qui les
// appellent. Chaque ligne a son menu, au clic droit comme par son bouton « ⋯ ».

import { h, clamp, scopeGlyph, symClass } from './util.js';
import {
  S, on, proj, docs, activeDoc, activePage, activeProject, isDoc, openVi, openGlobals, openMacros, createProject, createVi, renameVi, deleteVi,
  duplicateVi, setMain, renameProject, duplicateProject, deleteProject, setActiveProject, addExample, importProject, openWorkspace,
  saveDoc, reveal, reportError, saveSettings, gatesOn, setStandard, openViMacrosByName,
} from './store.js';
import { showMenu, askText, askConfirm, askForm, nameError, toast } from './dialogs.js';
import { pickFolder, askExample, freeName, baseName } from './workspace.js';
import { catalog } from './catalog.js';
import { subgroups } from './pose.js';

let view = null;
const expanded = new Set();          // projets dépliés
const collapsed = new Set();         // VI dont les sous-VI sont repliés : « projet\nVI\nsous-VI… »
let flat = false;                    // les VI en liste simple, sans rangement par appels
const collapsedGroups = new Set();   // catégories de palette repliées
let treeOf = null;                   // workspace dont l'arborescence a été restaurée
let lastActive = null;               // projet actif au dernier état reçu

export function initSidebar(diagramView) {
  view = diagramView;
  document.getElementById('btn-new-project').addEventListener('click', newProject);
  document.getElementById('btn-workspace-menu').addEventListener('click', (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    workspaceMenu(r.left, r.bottom + 2);
  });
  // Dans ce panneau, le clic droit ouvre les menus de l'éditeur, jamais celui du navigateur : hors
  // d'une ligne, celui du workspace.
  document.getElementById('tree-panel').addEventListener('contextmenu', (e) => {
    e.preventDefault();
    if (!e.target.closest('.tree-row')) workspaceMenu(e.clientX, e.clientY);
  });
  document.getElementById('palette-search').addEventListener('input', renderPalette);
  initSplit();
  on('state', () => {
    // Un projet qui devient le projet actif se déplie : c'est avec lui que l'on va travailler.
    if (S.info.active !== lastActive && treeOf === S.info.workspace) expanded.add(S.info.active);
    lastActive = S.info.active;
    renderTree();
    renderPalette();
  });
  on('active', () => {
    const d = activeDoc() || activePage();
    if (d) expanded.add(d.project);
    renderTree();
    renderPalette();
  });
  on('doc', renderTree);
  on('doc-saved', renderTree);
  on('analysis', renderTree);
  // La palette propose les variables du VI : elle suit leur liste, leurs noms et leurs types.
  on('doc', renderPaletteIfChanged);
  on('analysis', renderPaletteIfChanged);
}

let paletteKey = '';

function variablesKey() {
  return JSON.stringify(catalog(activeDoc()).filter((it) => it.type === 'var').map((it) => [it.label, it.symbol, it.tone]));
}

function renderPaletteIfChanged() {
  if (activeDoc() && variablesKey() !== paletteKey) renderPalette();
}

// La limite entre l'arborescence et la palette se tire à la souris.
function initSplit() {
  const left = document.getElementById('left');
  const handle = document.getElementById('left-resize');
  const apply = (px) => left.style.setProperty('--tree', clamp(px, 90, Math.max(120, left.getBoundingClientRect().height - 140)) + 'px');
  try {
    const saved = Number(localStorage.getItem('filaire.tree-height'));
    if (saved) apply(saved);
  } catch { /* stockage indisponible */ }
  handle.addEventListener('pointerdown', (e) => {
    handle.setPointerCapture(e.pointerId);
    const panel = document.getElementById('tree-panel');
    const startY = e.clientY;
    const startH = panel.getBoundingClientRect().height;
    const move = (ev) => apply(startH + (ev.clientY - startY));
    const up = () => {
      handle.removeEventListener('pointermove', move);
      handle.removeEventListener('pointerup', up);
      try {
        localStorage.setItem('filaire.tree-height', String(Math.round(panel.getBoundingClientRect().height)));
      } catch { /* stockage indisponible */ }
    };
    handle.addEventListener('pointermove', move);
    handle.addEventListener('pointerup', up);
  });
}

// ---------------------------------------------------------------------------------------------
// Actions sur le workspace, les projets et les VI
// ---------------------------------------------------------------------------------------------

const projectNames = () => S.info.projects.map((p) => p.name);
const sameName = (a, b) => a.toLowerCase() === b.toLowerCase();
const run = (promise) => promise.catch(reportError);

async function newProject() {
  const name = await askText({
    title: 'Nouveau projet',
    label: 'Nom du projet (ce sera aussi le nom de son dossier et de l\'exécutable)',
    okLabel: 'Créer le projet',
    validate: (v) => nameError(v) || (projectNames().some((n) => sameName(n, v)) ? 'Un projet porte déjà ce nom.' : null),
  });
  if (name) await run(createProject(name));
}

async function addExampleDialog() {
  try {
    const choice = await askExample(projectNames());
    if (choice) await addExample(choice.example, choice.name);
  } catch (err) {
    reportError(err);
  }
}

async function importDialog() {
  try {
    const picked = await pickFolder({ title: 'Importer un projet', okLabel: 'Importer ce projet', mode: 'project' });
    if (!picked) return;
    // Le projet garde le nom de son dossier, sauf si ce nom est pris ou ne convient pas.
    let name = picked.name;
    if (nameError(name) || projectNames().some((n) => sameName(n, name))) {
      name = await askText({
        title: `Importer « ${picked.name} »`,
        label: 'Nom du projet dans le workspace',
        value: nameError(name) ? '' : freeName(name, projectNames()),
        okLabel: 'Importer',
        validate: (v) => nameError(v) || (projectNames().some((n) => sameName(n, v)) ? 'Un projet porte déjà ce nom.' : null),
      });
      if (!name) return;
    }
    await importProject(picked.path, name);
  } catch (err) {
    reportError(err);
  }
}

async function renameProjectDialog(project) {
  const name = await askText({
    title: `Renommer le projet « ${project} »`,
    label: 'Nouveau nom (son dossier et son exécutable le prendront aussi)',
    value: project,
    okLabel: 'Renommer',
    validate: (v) => nameError(v) || (projectNames().some((n) => n !== project && sameName(n, v)) ? 'Un projet porte déjà ce nom.' : null),
  });
  if (name && name !== project) await run(renameProject(project, name));
}

async function duplicateProjectDialog(project) {
  const name = await askText({
    title: `Dupliquer le projet « ${project} »`,
    label: 'Nom de la copie',
    value: freeName(project + ' copie', projectNames()),
    okLabel: 'Dupliquer',
    validate: (v) => nameError(v) || (projectNames().some((n) => sameName(n, v)) ? 'Un projet porte déjà ce nom.' : null),
  });
  if (name) await run(duplicateProject(project, name));
}

async function deleteProjectDialog(project) {
  const unsaved = docs().some((d) => d.project === project && d.dirty);
  const yes = await askConfirm({
    title: `Supprimer le projet « ${project} » ?`,
    message: 'Son dossier est déplacé dans la corbeille du workspace (le dossier « .corbeille »), d\'où il peut être ressorti à la main.'
      + (unsaved ? ' Les modifications non enregistrées de ses VI ouverts seront perdues.' : ''),
    okLabel: 'Supprimer le projet',
    danger: true,
  });
  if (yes) await run(deleteProject(project));
}

async function newVi(project) {
  const info = S.info.projects.find((p) => p.name === project);
  const name = await askText({
    title: `Nouveau VI dans « ${project} »`,
    label: 'Nom du VI',
    okLabel: 'Créer le VI',
    validate: (v) => nameError(v) || (info.vis.some((x) => sameName(x, v)) ? 'Un VI porte déjà ce nom dans ce projet.' : null),
  });
  if (name) await run(createVi(project, name));
}

async function renameViDialog(project, vi) {
  const info = S.info.projects.find((p) => p.name === project);
  const name = await askText({
    title: `Renommer « ${vi} »`,
    label: 'Nouveau nom (les appels de ce sous-VI seront mis à jour)',
    value: vi,
    okLabel: 'Renommer',
    validate: (v) => nameError(v) || (v !== vi && info.vis.some((x) => sameName(x, v) && x !== vi) ? 'Un VI porte déjà ce nom dans ce projet.' : null),
  });
  if (name && name !== vi) await run(renameVi(project, vi, name));
}

async function duplicateViDialog(project, vi) {
  const info = S.info.projects.find((p) => p.name === project);
  const name = await askText({
    title: `Dupliquer « ${vi} »`,
    label: 'Nom de la copie',
    value: freeName(vi + ' copie', info.vis),
    okLabel: 'Dupliquer',
    validate: (v) => nameError(v) || (info.vis.some((x) => sameName(x, v)) ? 'Un VI porte déjà ce nom dans ce projet.' : null),
  });
  if (name) await run(duplicateVi(project, vi, name));
}

async function deleteViDialog(project, vi) {
  const yes = await askConfirm({
    title: `Supprimer « ${vi} » ?`,
    message: 'Son fichier est déplacé dans la corbeille du workspace (le dossier « .corbeille »). Les VI qui l\'appellent comme sous-VI signaleront une erreur.',
    okLabel: 'Supprimer le VI',
    danger: true,
  });
  if (yes) await run(deleteVi(project, vi));
}

// Changer de workspace referme tout : ce qui n'est pas enregistré est d'abord proposé à l'enregistrement.
async function switchWorkspace(path, create = false) {
  if (S.job.running) {
    toast('Arrêtez d\'abord la compilation ou le programme en cours.', 'error');
    return;
  }
  const unsaved = docs().filter((d) => d.dirty);
  if (unsaved.length) {
    const choice = await askForm({
      title: 'Changer de workspace',
      okLabel: 'Tout enregistrer et continuer',
      aside: { label: 'Continuer sans enregistrer', value: 'discard' },
      build: () => h('p', { class: 'dialog-text' }, unsaved.length === 1
        ? `Le VI « ${unsaved[0].name} » contient des modifications non enregistrées.`
        : `${unsaved.length} VI contiennent des modifications non enregistrées.`),
      submit: () => 'save',
    });
    if (!choice) return;
    if (choice === 'save') {
      try {
        for (const d of unsaved) await saveDoc(d);
      } catch (err) {
        reportError(err);
        return;
      }
    }
  }
  try {
    await openWorkspace(path, create);
    toast(S.info.projects.length ? `Workspace ouvert : ${S.info.workspace}` : 'Ce workspace est vide : créez un projet ou ajoutez un exemple.');
  } catch (err) {
    reportError(err);
  }
}

async function openWorkspaceDialog() {
  try {
    const picked = await pickFolder({ title: 'Ouvrir un workspace', okLabel: 'Ouvrir ce dossier', mode: 'workspace' });
    if (picked && picked.path !== S.info.workspace) await switchWorkspace(picked.path);
  } catch (err) {
    reportError(err);
  }
}

async function newWorkspaceDialog() {
  try {
    const picked = await pickFolder({ title: 'Nouveau workspace', okLabel: 'Créer le workspace', mode: 'create' });
    if (picked) await switchWorkspace(picked.path, true);
  } catch (err) {
    reportError(err);
  }
}

// ---------------------------------------------------------------------------------------------
// Menus
// ---------------------------------------------------------------------------------------------

function workspaceMenu(x, y) {
  const recent = (S.info.recentWorkspaces || []).slice(0, 5);
  showMenu(x, y, [
    { label: 'Nouveau projet…', action: newProject },
    { label: 'Ajouter un exemple…', action: addExampleDialog },
    { label: 'Importer un projet…', action: importDialog },
    '-',
    { label: 'Ouvrir un autre workspace…', action: openWorkspaceDialog },
    { label: 'Nouveau workspace…', action: newWorkspaceDialog },
    recent.length ? { head: 'Workspaces récents' } : null,
    ...recent.map((path) => ({ label: baseName(path), hint: shortPath(path), action: () => switchWorkspace(path) })),
    '-',
    { label: 'Ouvrir le dossier du workspace', action: () => run(reveal('workspace')) },
    { label: 'Ouvrir la corbeille', action: () => run(reveal('trash')) },
    '-',
    {
      label: flat ? 'Ranger les sous-VI sous les VI qui les appellent' : 'Afficher les VI en liste simple',
      action: () => {
        flat = !flat;
        saveTree();
        renderTree();
      },
    },
    {
      // Réglage du workspace (0.23) : Et, Ou, Non… dessinés en portes logiques, par défaut (0.28), ou avec leur symbole.
      label: gatesOn() ? 'Dessiner les blocs booléens avec leur symbole' : 'Dessiner les blocs booléens en portes logiques',
      action: () => saveSettings({ gates: !gatesOn() }).catch(reportError),
    },
  ]);
}

// Dossier qui contient un workspace, abrégé par la gauche : le menu reste étroit.
function shortPath(path) {
  const parent = path.slice(0, Math.max(0, path.length - baseName(path).length - 1));
  return parent.length > 26 ? '…' + parent.slice(-25) : parent;
}

function projectMenu(p, x, y) {
  const isActive = p.name === activeProject();
  showMenu(x, y, [
    { label: 'Définir comme projet actif', disabled: isActive, action: () => run(setActiveProject(p.name)) },
    '-',
    { label: 'Nouveau VI…', action: () => newVi(p.name) },
    { label: 'Variables globales', action: () => openGlobals(p.name) },
    { label: 'Macros', action: () => openMacros(p.name) },
    {
      // La norme du C++ de ses programmes (0.28) : le C++20 apporte __VA_OPT__ aux macros variadiques.
      label: 'Norme du C++',
      items: [['c++17', 'C++17'], ['c++20', 'C++20']].map(([v, label]) => ({
        label: ((p.standard || 'c++17') === v ? '✓ ' : '') + label, action: () => run(setStandard(p.name, v)),
      })),
    },
    '-',
    { label: 'Renommer…', action: () => renameProjectDialog(p.name) },
    { label: 'Dupliquer…', action: () => duplicateProjectDialog(p.name) },
    { label: 'Ouvrir le dossier du projet', action: () => run(reveal('project', p.name)) },
    '-',
    { label: 'Supprimer…', danger: true, action: () => deleteProjectDialog(p.name) },
  ]);
}

function globalsMenu(p, x, y) {
  showMenu(x, y, [
    { label: 'Ouvrir', action: () => openGlobals(p.name) },
    {
      label: 'Ajouter une variable globale',
      action: () => {
        openGlobals(p.name);
        // La page vient de s'afficher : son bouton ouvre la boîte de saisie.
        setTimeout(() => document.querySelector('#page [data-key="g-add"]')?.click(), 0);
      },
    },
  ]);
}

// Les macros du projet (0.25) : ouvrir leur page, ou y ajouter une macro.
function macrosMenu(p, x, y) {
  showMenu(x, y, [
    { label: 'Ouvrir', action: () => openMacros(p.name) },
    {
      label: 'Ajouter une macro',
      action: () => {
        openMacros(p.name);
        setTimeout(() => document.querySelector('#page [data-key="m-add"]')?.click(), 0);
      },
    },
  ]);
}

function viMenu(p, vi, x, y) {
  showMenu(x, y, [
    { label: 'Ouvrir', action: () => run(openVi(p.name, vi)) },
    { label: 'Définir comme VI principal', disabled: p.main === vi, action: () => run(setMain(p.name, vi)) },
    { label: 'Macros du VI', action: () => run(openViMacrosByName(p.name, vi)) },   // 0.28
    '-',
    { label: 'Renommer…', action: () => renameViDialog(p.name, vi) },
    { label: 'Dupliquer…', action: () => duplicateViDialog(p.name, vi) },
    '-',
    { label: 'Supprimer…', danger: true, action: () => deleteViDialog(p.name, vi) },
  ]);
}

// Bouton « ⋯ » d'une ligne : le même menu qu'au clic droit, pour qui ne pense pas au clic droit.
function moreButton(label, open) {
  return h('button', {
    class: 'row-action more',
    title: label,
    'aria-label': label,
    onclick: (e) => {
      e.stopPropagation();
      const r = e.currentTarget.getBoundingClientRect();
      open(r.left, r.bottom + 2);
    },
  }, '⋯');
}

// ---------------------------------------------------------------------------------------------
// Arborescence
// ---------------------------------------------------------------------------------------------

// Ce qui est déplié se retrouve d'une session à l'autre, workspace par workspace.
function saveTree() {
  try {
    localStorage.setItem('filaire.tree', JSON.stringify({
      workspace: S.info.workspace, open: [...expanded], collapsed: [...collapsed], flat,
    }));
  } catch { /* stockage indisponible : l'arborescence repartira de son état par défaut */ }
}

function restoreTree() {
  expanded.clear();
  collapsed.clear();
  flat = false;
  let saved = null;
  try {
    saved = JSON.parse(localStorage.getItem('filaire.tree') || 'null');
  } catch { saved = null; }
  if (saved?.workspace === S.info.workspace) {
    for (const name of saved.open || []) expanded.add(name);
    for (const key of saved.collapsed || []) collapsed.add(key);
    flat = !!saved.flat;
  } else if (S.info.active) {
    expanded.add(S.info.active);   // première visite : seul le projet actif est déplié
  }
}

// Sous-VI qu'appelle chaque VI d'un projet : d'après le diagramme des VI ouverts, modifications en
// cours comprises, sinon d'après ce qui est enregistré.
function callsOf(p) {
  const calls = new Map();
  for (const vi of p.vis) {
    const doc = S.tabs.find((d) => isDoc(d) && d.project === p.name && d.name === vi);
    let list = p.calls?.[vi] || [];
    if (doc) {
      list = [];
      for (const { node } of doc.index().nodes.values()) {
        if (node.type === 'subvi' && node.props.vi) list.push(node.props.vi);
      }
    }
    calls.set(vi, [...new Set(list)].filter((c) => c !== vi && p.vis.includes(c)).sort((a, b) => a.localeCompare(b)));
  }
  return calls;
}

// VI qui se rangent directement sous le projet : le VI principal d'abord, puis ceux que personne
// n'appelle. Des VI qui ne font que s'appeler entre eux n'ont pas de point d'entrée : le premier
// par ordre de nom en tient lieu, pour qu'aucun VI ne manque à l'arborescence.
function rootsOf(p, calls) {
  const called = new Set([...calls.values()].flat());
  const roots = p.vis.filter((vi) => vi === p.main || !called.has(vi));
  roots.sort((a, b) => (b === p.main) - (a === p.main) || a.localeCompare(b));
  const reached = new Set();
  const visit = (vi) => {
    if (reached.has(vi)) return;
    reached.add(vi);
    for (const c of calls.get(vi) || []) visit(c);
  };
  roots.forEach(visit);
  for (const vi of p.vis) {
    if (reached.has(vi)) continue;
    roots.push(vi);
    visit(vi);
  }
  return roots;
}

// Montre dans l'arborescence la ligne d'un VI (ou, sans nom de VI, celle de la page du projet : ses
// variables globales, ou ses macros) : le projet se déplie, les sous-VI repliés sur le chemin aussi, la
// ligne vient à l'écran et clignote une fois.
export function showInTree(project, vi = null, pageKind = 'globals') {
  expanded.add(project);
  for (const key of [...collapsed]) if (key.startsWith(project + '\n')) collapsed.delete(key);
  saveTree();
  renderTree();
  const rows = [...document.querySelectorAll('#tree .tree-row.vi')].filter((row) => row.dataset.project === project);
  const row = vi ? rows.find((r) => r.dataset.vi === vi) : rows.find((r) => r.dataset.page === pageKind);
  if (!row) return;
  row.scrollIntoView({ block: 'center' });
  row.classList.add('flash');
  setTimeout(() => row.classList.remove('flash'), 1600);
}

export function renderTree() {
  const root = document.getElementById('tree');
  if (!S.info) return;
  if (treeOf !== S.info.workspace) {
    treeOf = S.info.workspace;
    restoreTree();
  }
  const pathEl = document.getElementById('workspace-path');
  pathEl.textContent = '‎' + S.info.workspace + '‎';   // le texte est coupé à gauche (voir .panel-sub)
  pathEl.title = 'Dossier du workspace : ' + S.info.workspace;
  document.querySelector('#tree-panel .panel-head h2').title = pathEl.title;

  const shown = activeDoc();
  const page = activePage();
  const current = activeProject();
  root.replaceChildren();

  if (!S.info.projects.length) {
    root.append(h('div', { class: 'empty-note' },
      h('p', {}, 'Ce workspace ne contient aucun projet.'),
      h('div', { class: 'empty-actions' },
        h('button', { class: 'mini', onclick: newProject }, 'Nouveau projet'),
        h('button', { class: 'mini', onclick: addExampleDialog }, 'Ajouter un exemple'))));
    return;
  }

  for (const p of S.info.projects) {
    const open = expanded.has(p.name);
    const isActive = p.name === current;
    const toggle = () => {
      if (open) expanded.delete(p.name);
      else expanded.add(p.name);
      saveTree();
      renderTree();
    };
    root.append(h('div', {
      class: 'tree-row project' + (isActive ? ' current' : ''),
      dataset: { project: p.name },
      title: isActive ? 'Projet actif : c\'est lui que compilent F5 et Ctrl+B' : 'Clic droit : en faire le projet actif, le renommer, le dupliquer…',
      onclick: toggle,
      oncontextmenu: (e) => {
        e.preventDefault();
        projectMenu(p, e.clientX, e.clientY);
      },
    },
    h('span', { class: 'twisty' }, open ? '▾' : '▸'),
    h('span', { class: 'tree-name' }, p.name),
    isActive ? h('span', { class: 'tree-tag' }, 'actif') : null,
    h('button', {
      class: 'row-action new-vi',
      title: `Créer un VI dans « ${p.name} »`,
      onclick: (e) => {
        e.stopPropagation();
        newVi(p.name);
      },
    }, '+ VI'),
    moreButton(`Actions sur le projet « ${p.name} »`, (x, y) => projectMenu(p, x, y))));
    if (!open) continue;
    if (p.error) root.append(h('div', { class: 'empty-note bad' }, p.error));

    // Les déclarations du projet d'abord : ses variables globales, sur une page à elles.
    const count = (p.globals || []).length;
    root.append(h('div', {
      class: 'tree-row vi globals' + (page?.kind === 'globals' && page.project === p.name ? ' active' : ''),
      dataset: { project: p.name, page: 'globals' },
      title: 'Variables globales et constantes du projet : elles se déclarent sur cette page',
      onclick: () => openGlobals(p.name),
      oncontextmenu: (e) => {
        e.preventDefault();
        globalsMenu(p, e.clientX, e.clientY);
      },
    },
    h('span', { class: 'twisty' }),
    h('span', { class: 'vi-icon' }, scopeGlyph('global', 11)),
    h('span', { class: 'tree-name' }, 'Variables globales'),
    count ? h('span', { class: 'tree-count' }, String(count)) : null,
    moreButton('Actions sur les variables globales', (x, y) => globalsMenu(p, x, y))));
    // Ses macros (0.25), sur une page à elles aussi.
    const macroCount = (p.macros || []).length;
    root.append(h('div', {
      class: 'tree-row vi macros' + (page?.kind === 'macros' && !page.vi && page.project === p.name ? ' active' : ''),
      dataset: { project: p.name, page: 'macros' },
      title: 'Macros du projet : les #define que voient tous ses VI, pour la compilation conditionnelle',
      onclick: () => openMacros(p.name),
      oncontextmenu: (e) => {
        e.preventDefault();
        macrosMenu(p, e.clientX, e.clientY);
      },
    },
    h('span', { class: 'twisty' }),
    h('span', { class: 'vi-icon macro-icon' }, '#'),
    h('span', { class: 'tree-name' }, 'Macros'),
    macroCount ? h('span', { class: 'tree-count' }, String(macroCount)) : null,
    moreButton('Actions sur les macros', (x, y) => macrosMenu(p, x, y))));

    const analysis = proj(p.name).analysis;
    const calls = flat ? new Map() : callsOf(p);
    const addVi = (vi, depth, trail) => {
      const doc = S.tabs.find((d) => isDoc(d) && d.project === p.name && d.name === vi);
      const isMain = p.main === vi;
      const hasErrors = analysis?.vis?.[vi] && analysis.vis[vi].ok === false;
      const again = trail.includes(vi);                       // appel récursif : la branche s'arrête là
      const kids = again || depth >= 12 ? [] : calls.get(vi) || [];
      const key = [p.name, ...trail, vi].join('\n');
      const unfolded = kids.length > 0 && !collapsed.has(key);
      root.append(h('div', {
        class: 'tree-row vi' + (shown && doc === shown ? ' active' : ''),
        style: { paddingLeft: 26 + depth * 14 + 'px' },
        dataset: { project: p.name, vi, depth: String(depth) },
        draggable: 'true',
        title: isMain ? 'VI principal : point d\'entrée de l\'exécutable'
          : depth ? `Sous-VI appelé par « ${trail[trail.length - 1]} ». Glissez-le sur un diagramme pour l'appeler ailleurs.`
            : 'Glissez ce VI sur un diagramme pour l\'appeler comme sous-VI',
        onclick: () => run(openVi(p.name, vi)),
        oncontextmenu: (e) => {
          e.preventDefault();
          viMenu(p, vi, e.clientX, e.clientY);
        },
        ondragstart: (e) => {
          e.dataTransfer.setData('application/x-filaire', JSON.stringify({ type: 'subvi', props: { vi }, project: p.name }));
          e.dataTransfer.effectAllowed = 'copy';
        },
      },
      h('span', {
        class: 'twisty' + (kids.length ? ' fold' : ''),
        title: kids.length ? (unfolded ? 'Replier ses sous-VI' : 'Montrer ses sous-VI') : null,
        onclick: kids.length ? (e) => {
          e.stopPropagation();
          if (unfolded) collapsed.add(key);
          else collapsed.delete(key);
          saveTree();
          renderTree();
        } : null,
      }, kids.length ? (unfolded ? '▾' : '▸') : ''),
      h('span', { class: 'vi-icon' + (isMain ? ' main' : '') }, isMain ? '▶' : '▣'),
      h('span', { class: 'tree-name' }, vi),
      again ? h('span', { class: 'tree-tag', title: 'Ce VI s\'appelle lui-même, directement ou non' }, 'récursif') : null,
      doc?.dirty ? h('span', { class: 'dot-dirty', title: 'Modifications non enregistrées' }) : null,
      hasErrors ? h('span', { class: 'dot-error', title: 'Ce VI contient des erreurs' }) : null,
      moreButton(`Actions sur le VI « ${vi} »`, (x, y) => viMenu(p, vi, x, y))));
      if (unfolded) {
        for (const kid of kids) addVi(kid, depth + 1, [...trail, vi]);
      }
    };
    for (const vi of flat ? p.vis : rootsOf(p, calls)) addVi(vi, 0, []);
    if (!p.vis.length && !p.error) root.append(h('div', { class: 'empty-note' }, 'Aucun VI dans ce projet.'));
  }
}

// ---------------------------------------------------------------------------------------------
// Palette
// ---------------------------------------------------------------------------------------------

const normalize = (str) => String(str).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

function paletteItem(item, doc) {
  return h('div', {
    class: 'pal-item',
    draggable: 'true',
    tabindex: '0',
    title: item.label + (item.description ? ' : ' + item.description : '') + '\nGlissez sur la feuille, ou cliquez puis cliquez sur la feuille.',
    onclick: () => view.arm(item),
    ondblclick: () => {
      view.disarm();
      view.addAtCenter(item);
    },
    onkeydown: (e) => {
      if (e.key === 'Enter') view.addAtCenter(item);
    },
    ondragstart: (e) => {
      view.disarm();
      e.dataTransfer.setData('application/x-filaire', JSON.stringify({ type: item.type, props: item.props, project: item.type === 'subvi' ? doc.project : undefined }));
      e.dataTransfer.effectAllowed = 'copy';
    },
  },
  h('span', { class: 'pal-sym' + symClass(item) }, item.glyph ? scopeGlyph(item.glyph, 11) : (item.symbol || '')),
  h('span', { class: 'pal-name' }, item.label));
}

export function renderPalette() {
  const root = document.getElementById('palette');
  const doc = activeDoc();
  root.replaceChildren();
  if (!doc) {
    root.append(h('div', { class: 'empty-note' }, activePage()
      ? 'Les blocs se posent sur le diagramme d\'un VI.'
      : 'Ouvrez un VI pour afficher les blocs disponibles.'));
    return;
  }
  const query = normalize(document.getElementById('palette-search').value.trim());
  const items = catalog(doc);
  paletteKey = variablesKey();

  if (query) {
    const found = items.filter((it) => normalize(it.label + ' ' + it.group + ' ' + (it.keywords || '')).includes(query));
    if (!found.length) root.append(h('div', { class: 'empty-note' }, 'Aucun bloc ne correspond à cette recherche.'));
    for (const it of found) root.append(paletteItem(it, doc));
    return;
  }

  const groups = [];
  for (const it of items) {
    let g = groups.find((x) => x.name === it.group);
    if (!g) {
      g = { name: it.group, items: [] };
      groups.push(g);
    }
    g.items.push(it);
  }
  for (const g of groups) {
    const open = !collapsedGroups.has(g.name);
    root.append(h('button', {
      class: 'pal-group',
      'aria-expanded': String(open),
      onclick: () => {
        if (open) collapsedGroups.add(g.name);
        else collapsedGroups.delete(g.name);
        renderPalette();
      },
    }, h('span', { class: 'twisty' }, open ? '▾' : '▸'), h('span', {}, g.name), h('span', { class: 'pal-count' }, String(g.items.length))));
    if (!open) continue;
    // Les mêmes sous-groupes que dans le menu de pose.
    for (const sub of subgroups(g.items)) {
      if (sub.name) root.append(h('div', { class: 'pal-sub' }, sub.name));
      for (const it of sub.items) root.append(paletteItem(it, doc));
    }
  }
}
