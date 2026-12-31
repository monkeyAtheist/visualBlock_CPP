// sidebar.js — colonne de gauche : arborescence workspace / projets / VI, et les blocs, boîte à outils d'un diagramme
// (toolbox.js).
//
// L'arborescence montre le workspace : ses projets, dont le projet actif (celui que compilent F5 et
// Ctrl+B), et sous chacun ses variables globales puis ses VI, les sous-VI rangés sous les VI qui les
// appellent. Chaque ligne a son menu, au clic droit comme par son bouton « ⋯ ».

import { h, s, clamp, scopeGlyph, symClass } from './util.js';
import { heldIn } from './held.js';
import {
  S, on, proj, activeDoc, activePage, activeProject, isDoc, openVi, openGlobals, openMacros, openTypes, createProject, createVi, renameVi, deleteVi,
  duplicateVi, setMain, renameProject, duplicateProject, deleteProject, setActiveProject, addExample, importProject, openWorkspace,
  saveDoc, reveal, reportError, saveSettings, gatesOn, setOutput, setExported, openViMacrosByName, classMembers, memberKey, build, openOptions, targetOf,
  createOverload, viShown, memberShown, viFunction, viOverloads, memberFunction, openLibrary, projectLibraries, createLibrary, deleteLibrary, showFace,
  isTextProject, projectIhm, setProjectIhm, openView, calledBy, viewCallbacks,
} from './store.js';
import { showMenu, askText, askConfirm, askForm, dialogField, nameError, toast } from './dialogs.js';
import { pickProject, pickWorkspace, pickNewWorkspace, askExample, freeName, baseName } from './workspace.js';
import { catalog } from './catalog.js';
import { subgroups } from './pose.js';
import { operatorOf, OPERATORS } from './blocks.js';
import { drawCodeTree, dropOn, newFile, newFolder, addFiles, unfoldTo } from './codetree.js';
import { OUTPUTS, ihmsOf, cleanUp } from './options.js';
import { addToolbox, renderToolbox, plain } from './toolbox.js';
import { section } from './sections.js';
import { ask } from './ask.js';

let view = null;
const expanded = new Set();          // projets dépliés
const collapsed = new Set();         // VI dont les sous-VI sont repliés : « projet\nVI\nsous-VI… »
let flat = false;                    // les VI en liste simple, sans rangement par appels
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
  initSplit();
  // Les blocs se posent sur un diagramme : sa face-avant a les siens (facepalette.js), une page de projet n'en a pas.
  addToolbox({
    id: 'blocs', title: 'Blocs', search: 'Rechercher un bloc',
    when: () => !!activeDoc() && !activeDoc().face,
    draw: drawBlocks,
  });
  on('state', () => {
    // Un projet qui devient le projet actif se déplie : c'est avec lui que l'on va travailler.
    if (S.info.active !== lastActive && treeOf === S.info.workspace) expanded.add(S.info.active);
    lastActive = S.info.active;
    renderTree();
  });
  on('active', () => {
    const d = activeDoc() || activePage();
    if (d) expanded.add(d.project);
    renderTree();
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
  // Les variables, et les sous-VI, que la surcharge (0.45) montre avec leurs entrées.
  return JSON.stringify(catalog(activeDoc()).filter((it) => it.type === 'var' || it.type === 'subvi').map((it) => [it.label, it.symbol, it.tone]));
}

function renderPaletteIfChanged() {
  if (activeDoc() && variablesKey() !== paletteKey) renderToolbox();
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

// Ce que dit la boîte « Nouveau projet » de chaque IHM.
const IHM_HINTS = {
  none: 'Le programme parle dans la console.',
  panel: 'Le programme ouvre la face-avant de son VI principal dans une fenêtre à lui.',
  web: 'Le programme ouvre dans sa fenêtre une IHM à lui, liée aux variables de son VI principal. Elle se dessine dans l\'éditeur : « IHM », sous le projet.',
  code: 'Le programme ouvre dans sa fenêtre une IHM à lui, qui se dessine dans l\'éditeur : « IHM », sous le projet. L\'outil en tire ui.h, que votre code inclut : un nom pour chaque élément, '
    + 'les fonctions que l\'IHM appelle, et de quoi la lire et la régler.',
};
const ihmHint = (kind, text) => IHM_HINTS[text && kind === 'web' ? 'code' : kind];

// Ce qu'un projet peut être : des diagrammes de blocs, ou des fichiers texte avec leur propre main.
const KINDS = [
  ['', 'Diagramme', 'Des blocs reliés par des fils'],
  ['cpp', 'C++', 'Des fichiers texte, votre main'],
  ['c', 'C', 'Des fichiers texte, votre main'],
];

async function newProject() {
  const made = { kind: '', ihm: 'none', output: 'exe' };
  const input = h('input', { type: 'text', class: 'field', value: '', spellcheck: 'false', autocomplete: 'off', dataset: { key: 'np-name' } });
  const message = h('div', { class: 'field-error', role: 'alert' });
  // Son IHM, parmi celles que sa sorte et ce qu'il produit admettent.
  const wanted = () => (made.kind && (made.ihm === 'panel' || made.output !== 'exe') ? 'none' : made.ihm);
  const list = (key, options, value, onchange) => h('select', { class: 'field', dataset: { key }, onchange: (e) => onchange(e.target.value) },
    options.map(([v, label]) => h('option', { value: v, selected: v === value ? true : null }, label)));
  const done = await askForm({
    title: 'Nouveau projet',
    okLabel: 'Créer le projet',
    build: (refresh) => [
      dialogField('Nom', input, ask('Ce sera aussi le nom de son dossier, et du programme ou de la bibliothèque qu\'il produit.', { label: 'Nom', quiet: true })),
      message,
      h('div', { class: 'kind-cards', role: 'radiogroup', 'aria-label': 'Sorte de projet' }, KINDS.map(([kind, label, what]) => h('button', {
        type: 'button', class: 'kind-card' + (made.kind === kind ? ' on' : ''), role: 'radio', 'aria-checked': String(made.kind === kind), dataset: { key: 'np-kind-' + (kind || 'vi') },
        onclick: () => {
          made.kind = kind;
          refresh();
        },
      }, h('b', {}, label), h('span', {}, what)))),
      made.kind ? dialogField('Ce qu\'il produit', list('np-output', OUTPUTS, made.output, (v) => {
        made.output = v;
        refresh();
      })) : null,
      // L'IHM du programme : elle se change ensuite par le menu du projet, comme ce qu'il produit. Une bibliothèque n'en a pas.
      made.kind && made.output !== 'exe' ? null : dialogField('IHM du programme', list('np-ihm', ihmsOf(made.kind), wanted(), (v) => {
        made.ihm = v;
      }), ask(ihmsOf(made.kind).map(([v, label]) => `${label} : l${ihmHint(v, made.kind).slice(1)}`).join(' '), { label: 'IHM du programme', quiet: true })),
    ],
    submit: () => {
      const v = input.value.trim();
      const err = nameError(v) || (projectNames().some((n) => sameName(n, v)) ? 'Un projet porte déjà ce nom.' : null);
      if (err) {
        message.textContent = err;
        input.focus();
        return undefined;
      }
      return { name: v };
    },
  });
  if (!done) return;
  viewCreated(await run(createProject(done.name, made.kind ? { kind: made.kind, output: made.output, ihm: wanted() } : { ihm: made.ihm })));
  if (made.kind && wanted() === 'web') toast('L\'IHM se dessine dans l\'onglet « IHM ». L\'outil en tire ui.h, que votre main inclut.', 'info', 9000);
}

// La vue web, choisie pour la première fois, est créée vide : on dit où elle se dessine.
function viewCreated(res, text = false) {
  if (!res?.created) return;
  toast(`L'IHM du projet est créée dans ${res.created}. Elle se dessine dans l'onglet « IHM », sous le projet : `
    + (text ? 'posez-y des éléments ; votre code la montre par ui_run, que donne ui.h.' : 'posez-y des éléments, liés aux variables du VI principal.'), 'info', 9000);
}

// Choisir la vue web ouvre son éditeur.
async function chooseIhm(project, kind) {
  const res = await run(setProjectIhm(project, kind));
  if (!res) return;
  viewCreated(res, isTextProject(project));
  if (kind === 'web') openView(project);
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
    const picked = await pickProject();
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
  const unsaved = S.tabs.some((d) => d.project === project && d.dirty);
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
  // Une surcharge (0.45) : renommée, elle devient une fonction à elle, sauf sous le nom de la sienne ; le nom d'une autre
  // fonction surchargée est refusé.
  const own = viFunction(project, vi);
  const overloaded = (v) => Object.values(info.fns || {}).some((fn) => sameName(fn, v) && !sameName(fn, own));
  const name = await askText({
    title: `Renommer « ${vi} »`,
    label: viOverloads(project, vi).length ? 'Nouveau nom de fichier : renommée, cette surcharge de « ' + own + ' » devient une fonction à elle ; les appels seront mis à jour'
      : 'Nouveau nom (les appels de ce sous-VI seront mis à jour)',
    value: vi,
    okLabel: 'Renommer',
    validate: (v) => nameError(v) || (v !== vi && info.vis.some((x) => sameName(x, v) && x !== vi) ? 'Un VI porte déjà ce nom dans ce projet.'
      : overloaded(v) ? `« ${v.trim()} » est le nom d'une fonction surchargée : « Ajouter une surcharge » sur l'une des siennes en crée une autre.` : null),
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

// Les membres d'une classe (0.41) : renommés, dupliqués, supprimés dans leur classe.
async function renameMemberDialog(project, cls, m) {
  const taken = classMembers(project, cls).map((x) => x.name);
  // Une surcharge (0.45) : le nom de fonction d'une autre méthode surchargée de la classe est refusé.
  const overloaded = (v) => m.role === 'method' && classMembers(project, cls).some((x) => x.role === 'method' && x.overload && sameName(x.overload, v)
    && !sameName(x.overload, memberFunction(m)));
  const name = await askText({
    title: `Renommer « ${m.name} » (${cls})`,
    label: 'Nouveau nom (les nœuds qui l\'appellent seront mis à jour)',
    value: m.name,
    okLabel: 'Renommer',
    validate: (v) => nameError(v) || (v !== m.name && taken.some((x) => sameName(x, v) && x !== m.name) ? `La classe « ${cls} » a déjà un membre de ce nom.`
      : overloaded(v) ? `« ${v.trim()} » est le nom d'une méthode surchargée : « Ajouter une surcharge » sur l'une des siennes en crée une autre.` : null),
  });
  if (name && name !== m.name) await run(renameVi(project, memberKey(cls, m.name), memberKey(cls, name)));
}

async function duplicateMemberDialog(project, cls, m) {
  const taken = classMembers(project, cls).map((x) => x.name);
  const name = await askText({
    title: `Dupliquer « ${m.name} » (${cls})`,
    label: 'Nom de la copie',
    value: freeName(m.name + ' copie', taken),
    okLabel: 'Dupliquer',
    validate: (v) => nameError(v) || (taken.some((x) => sameName(x, v)) ? `La classe « ${cls} » a déjà un membre de ce nom.` : null),
  });
  if (name) await run(duplicateVi(project, memberKey(cls, m.name), memberKey(cls, name)));
}

async function deleteMemberDialog(project, cls, m) {
  const yes = await askConfirm({
    title: `Supprimer « ${m.name} » (${cls}) ?`,
    message: 'Son fichier est déplacé dans la corbeille du workspace (le dossier « .corbeille »). Les nœuds qui l\'appellent signaleront une erreur.',
    okLabel: 'Supprimer',
    danger: true,
  });
  if (yes) await run(deleteVi(project, memberKey(cls, m.name)));
}

function memberMenu(p, cls, m, x, y) {
  showMenu(x, y, [
    { label: 'Ouvrir', action: () => run(openVi(p.name, memberKey(cls, m.name))) },
    { label: 'Page des types', action: () => openTypes(p.name) },
    '-',
    // La surcharge (0.45) : une copie, de même nom de fonction, dont les entrées restent à changer ; un autre constructeur.
    m.role === 'destructor' ? null : { label: m.role === 'constructor' ? 'Ajouter un constructeur' : 'Ajouter une surcharge',
      action: () => run(createOverload(p.name, memberKey(cls, m.name))) },
    { label: 'Renommer…', action: () => renameMemberDialog(p.name, cls, m) },
    { label: 'Dupliquer…', disabled: m.role === 'destructor', action: () => duplicateMemberDialog(p.name, cls, m) },
    '-',
    { label: 'Supprimer…', danger: true, action: () => deleteMemberDialog(p.name, cls, m) },
  ]);
}

async function deleteViDialog(project, vi) {
  const yes = await askConfirm({
    title: `Supprimer « ${vi} » ?`,
    message: 'Son fichier est déplacé dans la corbeille du workspace (le dossier « .corbeille »). Les VI qui l\'appellent comme sous-VI signaleront une erreur, '
      + 'et les commandes d\'une IHM dont il est le VI de rappel aussi.',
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
  const unsaved = S.tabs.filter((d) => d.dirty);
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
    const picked = await pickWorkspace();
    if (picked && picked.path !== S.info.workspace) await switchWorkspace(picked.path);
  } catch (err) {
    reportError(err);
  }
}

async function newWorkspaceDialog() {
  try {
    const picked = await pickNewWorkspace();
    if (picked) await switchWorkspace(picked.path, true);
  } catch (err) {
    reportError(err);
  }
}

// ---------------------------------------------------------------------------------------------
// Menus
// ---------------------------------------------------------------------------------------------

function workspaceMenu(x, y) {
  showMenu(x, y, [...workspaceItems(), '-', ...displayItems()]);
}

// Les VI de l'arborescence en liste simple, ou rangés sous ceux qui les appellent : pour la barre de menus et les paramètres.
export const treeFlat = () => flat;
export function setTreeFlat(value) {
  flat = !!value;
  saveTree();
  renderTree();
}

// Les entrées du menu du workspace (le bouton « ⋯ » du panneau, le menu « Fichier » de la barre de menus) : ses projets,
// ses dossiers ; puis, à part, ce qui règle l'affichage.
export function workspaceItems() {
  const recent = (S.info.recentWorkspaces || []).slice(0, 5);
  return [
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
  ];
}

function displayItems() {
  return [
    {
      label: flat ? 'Ranger les sous-VI sous les VI qui les appellent' : 'Afficher les VI en liste simple',
      action: () => setTreeFlat(!flat),
    },
    {
      // Réglage du workspace (0.23) : Et, Ou, Non… dessinés en portes logiques, par défaut (0.28), ou avec leur symbole.
      label: gatesOn() ? 'Dessiner les blocs booléens avec leur symbole' : 'Dessiner les blocs booléens en portes logiques',
      action: () => saveSettings({ gates: !gatesOn() }).catch(reportError),
    },
  ];
}

// Dossier qui contient un workspace, abrégé par la gauche : le menu reste étroit.
function shortPath(path) {
  const parent = path.slice(0, Math.max(0, path.length - baseName(path).length - 1));
  return parent.length > 26 ? '…' + parent.slice(-25) : parent;
}

function projectMenu(p, x, y) {
  showMenu(x, y, projectItems(p));
}

// Les entrées du menu d'un projet : celui de sa ligne dans l'arborescence, et le menu « Projet » de la barre de menus, qui est
// celui du projet actif (own) — il n'a pas à proposer de le rendre actif, ni de le compiler : le menu « Exécution » le fait.
export function projectItems(p, own = false) {
  const isActive = p.name === activeProject();
  const text = isTextProject(p.name);   // ni VI, ni ce qui s'y déclare
  const busy = !!S.job.running;
  const key = (hint) => (isActive ? hint : '');   // les touches sont pour le projet actif
  return [
    ...(own ? [] : [
      { label: 'Définir comme projet actif', disabled: isActive, action: () => run(setActiveProject(p.name)) },
      '-',
      // Une bibliothèque ne s'exécute pas seule : il lui faut un programme cible.
      (p.type || 'exe') === 'exe' || targetOf(p.name)
        ? { label: 'Exécuter', hint: key('F5'), disabled: busy, action: () => build(true, false, p.name) }
        : { label: 'Choisir un programme cible…', action: () => openOptions(p.name, 'execution', 'run.program') },
      { label: 'Compiler', hint: key('Ctrl+B'), disabled: busy, action: () => build(false, false, p.name) },
      { label: 'Tout recompiler', hint: key('Ctrl+Maj+B'), disabled: busy, action: () => build(false, true, p.name) },
      { label: 'Nettoyer', disabled: busy, action: () => cleanUp(p.name) },
      '-',
    ]),
    {
      label: 'Ajouter',
      items: [
        text ? null : { label: 'Nouveau VI…', action: () => newVi(p.name) },
        { label: 'Nouveau fichier C/C++…', action: () => newFile(p.name) },
        text ? { label: 'Nouveau dossier…', action: () => newFolder(p.name) } : null,
        '-',
        { label: 'Fichiers C/C++ existants…', action: () => addFiles(p.name) },
        text ? { label: 'Dossier existant…', action: () => addFiles(p.name, '', true) } : null,
        text ? null : { label: 'Bibliothèque (DLL)…', action: () => newLibrary(p.name) },   // 0.49
      ],
    },
    ...(text ? [] : [
      { label: 'Variables globales', action: () => openGlobals(p.name) },
      { label: 'Types', action: () => openTypes(p.name) },
      { label: 'Macros', action: () => openMacros(p.name) },
    ]),
    '-',
    { label: 'Options du projet…', hint: own ? 'Alt+Entrée' : '', action: () => openOptions(p.name) },
    {
      // Ce qu'il produit ; une bibliothèque exporte les VI que leur menu, ou leur fiche, désigne.
      label: 'Sortie',
      items: OUTPUTS.map(([v, label]) => ({
        label: ((p.type || 'exe') === v ? '✓ ' : '') + label, action: () => run(setOutput(p.name, v)),
      })),
    },
    // Une bibliothèque sans diagramme n'a que ses fonctions.
    text && (p.type || 'exe') !== 'exe' && projectIhm(p.name) === 'none' ? null : {
      // Ce que le programme montre : rien (la console), la face-avant de son VI principal, ou la vue web du projet.
      label: 'IHM du programme',
      items: [
        ...ihmsOf(text).map(([v, label]) => ({ label: (projectIhm(p.name) === v ? '✓ ' : '') + label, action: () => chooseIhm(p.name, v) })),
        '-',
        { label: 'Dessiner l\'IHM', disabled: projectIhm(p.name) !== 'web', action: () => openView(p.name) },
        { label: 'Ouvrir le dossier de l\'IHM', disabled: projectIhm(p.name) !== 'web', action: () => run(reveal('view', p.name)) },
      ],
    },
    '-',
    { label: 'Renommer…', action: () => renameProjectDialog(p.name) },
    { label: 'Dupliquer…', action: () => duplicateProjectDialog(p.name) },
    { label: 'Ouvrir le dossier du projet', action: () => run(reveal('project', p.name)) },
    '-',
    { label: 'Supprimer…', danger: true, action: () => deleteProjectDialog(p.name) },
  ];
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

// Les types du projet (0.38) : ouvrir leur page, ou y ajouter un cluster, une énumération (0.39), une classe (0.41), une
// interface (0.44).
function typesMenu(p, x, y) {
  const add = (key) => () => {
    openTypes(p.name);
    setTimeout(() => document.querySelector(`#page [data-key="${key}"]`)?.click(), 0);
  };
  showMenu(x, y, [
    { label: 'Ouvrir', action: () => openTypes(p.name) },
    { label: 'Ajouter un cluster', action: add('t-add') },
    { label: 'Ajouter une énumération', action: add('t-add-enum') },
    { label: 'Ajouter une classe', action: add('t-add-class') },   // 0.41
    { label: 'Ajouter une interface', action: add('t-add-interface') },   // 0.44
  ]);
}

// Les macros du projet (0.25) : ouvrir leur page, ou y ajouter une macro.
// Une bibliothèque (0.49) : son nom, celui de son fichier dans dll/ ; elle commence sans fonction, sa page la remplit.
async function newLibrary(project) {
  const taken = projectLibraries(project).map((l) => l.name.toLowerCase());
  const name = await askText({
    title: 'Nouvelle bibliothèque (DLL)',
    label: 'Son nom (celui de la DLL sans « .dll », par exemple)',
    okLabel: 'Créer',
    validate: (v) => (!v ? 'Saisissez un nom.'
      : !/^[A-Za-z][A-Za-z0-9_-]{0,39}$/.test(v) ? 'Des lettres sans accent, des chiffres, « _ » ou « - », une lettre d\'abord.'
        : taken.includes(v.toLowerCase()) ? 'Le projet a déjà une bibliothèque de ce nom.' : null),
  });
  if (name) await run(createLibrary(project, name, name + '.dll'));
}

function libraryMenu(p, lib, x, y) {
  showMenu(x, y, [
    { label: 'Ouvrir', action: () => openLibrary(p.name, lib.name) },
    { label: 'Ajouter une bibliothèque (DLL)…', action: () => newLibrary(p.name) },
    { label: 'Ouvrir le dossier dll', action: () => run(reveal('dll', p.name)) },
    '-',
    {
      label: 'Supprimer…', danger: true,
      action: async () => {
        const yes = await askConfirm({
          title: `Supprimer la bibliothèque « ${lib.name} » ?`,
          message: 'Sa définition et son en-tête vont dans la corbeille du workspace ; la DLL reste dans le dossier dll/. Les blocs de ses fonctions signaleront une erreur.',
          okLabel: 'Supprimer',
          danger: true,
        });
        if (yes) await run(deleteLibrary(p.name, lib.name));
      },
    },
  ]);
}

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

// Ouvre un VI sur sa face-avant (0.59).
async function openFace(project, vi) {
  await openVi(project, vi);
  const doc = S.tabs.find((d) => isDoc(d) && d.project === project && d.name === vi);
  if (doc) showFace(doc, true);
}

// Le dessin d'une face-avant, pour l'arborescence : un pupitre, un voyant et deux réglettes.
const faceGlyph = () => s('svg', { viewBox: '0 0 14 12', width: 14, height: 12, 'aria-hidden': 'true' },
  s('rect', { x: 0.5, y: 0.5, width: 13, height: 11, fill: 'none', stroke: 'currentColor' }),
  s('circle', { cx: 3.5, cy: 4, r: 1.5, fill: 'currentColor' }),
  s('path', { d: 'M7 4h4.5M2.5 8h9', fill: 'none', stroke: 'currentColor' }));

function viMenu(p, vi, x, y) {
  showMenu(x, y, [
    { label: 'Ouvrir', action: () => run(openVi(p.name, vi)) },
    { label: 'Ouvrir sa face-avant', hint: 'Ctrl+E', action: () => run(openFace(p.name, vi)) },   // 0.59
    { label: 'Définir comme VI principal', disabled: p.main === vi, action: () => run(setMain(p.name, vi)) },
    (p.type || 'exe') === 'exe' ? null
      : { label: (p.exports || []).includes(vi) ? '✓ Exporter ce VI' : 'Exporter ce VI', action: () => run(setExported(p.name, vi, !(p.exports || []).includes(vi))) },
    { label: 'Macros du VI', action: () => run(openViMacrosByName(p.name, vi)) },   // 0.28
    '-',
    { label: 'Ajouter une surcharge', action: () => run(createOverload(p.name, vi)) },   // 0.45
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

// Ce qu'une ligne propose, à son bout. Ces boutons viennent au survol, ou quand le clavier y arrive ; au repos, ils ne
// prennent la place de rien : la liste reste nette, un nom se lit en entier.
const rowTools = (...buttons) => h('span', { class: 'row-tools' }, buttons);
const moreTool = (label, open) => rowTools(moreButton(label, open));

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
// cours comprises, sinon d'après ce qui est enregistré. Un VI de rappel (format 50) se range de même sous le VI dont
// l'IHM l'appelle : celle de sa face-avant et, pour le VI principal, la vue web du projet. rung : ceux que seule l'IHM
// appelle, sans que le diagramme en ait un nœud.
function callsOf(p) {
  const calls = new Map();
  const rung = new Map();
  for (const vi of p.vis) {
    const doc = S.tabs.find((d) => isDoc(d) && d.project === p.name && d.name === vi);
    const { subs, callbacks } = doc ? calledBy(doc) : { subs: p.calls?.[vi] || [], callbacks: p.callbacks?.[vi] || [] };
    const asked = vi === p.main ? [...callbacks, ...viewCallbacks(p.name).map((c) => c.on)] : callbacks;
    calls.set(vi, [...new Set([...subs, ...asked])].filter((c) => c !== vi && p.vis.includes(c)).sort((a, b) => a.localeCompare(b)));
    rung.set(vi, new Set(asked.filter((c) => !subs.includes(c))));
  }
  return { calls, rung };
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
export function showInTree(project, vi = null, pageKind = 'globals', file = null) {
  expanded.add(project);
  if (file) unfoldTo(project, file);
  for (const key of [...collapsed]) if (key.startsWith(project + '\n')) collapsed.delete(key);
  saveTree();
  renderTree();
  const rows = [...document.querySelectorAll('#tree .tree-row.vi')].filter((row) => row.dataset.project === project);
  const row = vi ? rows.find((r) => r.dataset.vi === vi) : file ? rows.find((r) => r.dataset.file === file) : rows.find((r) => r.dataset.page === pageKind);
  if (!row) return;
  row.scrollIntoView({ block: 'center' });
  row.classList.add('flash');
  setTimeout(() => row.classList.remove('flash'), 1600);
}

// Le nom d'une ligne : celui de la fonction, et pour une surcharge (0.45), en plus discret, les noms de ses entrées.
const treeName = (shown) => h('span', { class: 'tree-name' }, shown.name, shown.sig ? h('span', { class: 'tree-sig' }, ' ' + shown.sig) : null);

// La vue web d'un projet, s'il en a choisi une : elle se dessine dans un onglet à elle. page : l'onglet affiché.
function viewRow(p, page) {
  const viewMenu = (x, y) => showMenu(x, y, [
    { label: 'Ouvrir', action: () => openView(p.name) },
    { label: 'Ouvrir le dossier de l\'IHM', action: () => run(reveal('view', p.name)) },
  ]);
  return h('div', {
    class: 'tree-row vi view' + (page?.kind === 'view' && page.project === p.name ? ' active' : ''),
    dataset: { project: p.name, page: 'view' },
    title: `L'IHM du projet, qui se dessine dans cet onglet — ses éléments, ${isTextProject(p.name) ? 'que le code lit et règle par ui.h' : 'liés aux variables du VI principal'}`,
    onclick: () => openView(p.name),
    oncontextmenu: (e) => {
      e.preventDefault();
      viewMenu(e.clientX, e.clientY);
    },
  },
  h('span', { class: 'twisty' }),
  h('span', { class: 'vi-icon view-icon' }, s('svg', { class: 'glyph', viewBox: '-0.5 -0.5 12 12', width: 11, height: 11, 'aria-hidden': 'true' }, s('path', { d: 'M0.5 1.5h10v8h-10zM0.5 4h10' }))),
  h('span', { class: 'tree-name' }, 'IHM'),
  moreTool('Actions sur l\'IHM', viewMenu));
}

export function renderTree() {
  const root = document.getElementById('tree');
  if (!S.info || heldIn(root, renderTree)) return;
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

  // Ce que l'arborescence prête aux lignes des fichiers (codetree.js).
  const codeRows = {
    page, collapsed, more: moreTool, redraw: renderTree,
    refold: (key) => {
      if (collapsed.has(key)) collapsed.delete(key);
      else collapsed.add(key);
      saveTree();
      renderTree();
    },
  };

  for (const p of S.info.projects) {
    const open = expanded.has(p.name);
    const isActive = p.name === current;
    const text = isTextProject(p.name);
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
      ...dropOn(p.name, ''),
    },
    h('span', { class: 'twisty' }, open ? '▾' : '▸'),
    h('span', { class: 'tree-name' }, p.name),
    text ? h('span', { class: 'tree-kind', title: 'Projet textuel : des fichiers, sans diagramme' }, p.files.some((f) => f.kind === 'cpp') || !p.files.some((f) => f.kind === 'c') ? 'C++' : 'C') : null,
    isActive ? h('span', { class: 'tree-tag' }, 'actif') : null,
    rowTools(
      h('button', {
        class: 'row-action new-vi',
        title: text ? `Créer un fichier dans « ${p.name} »` : `Créer un VI dans « ${p.name} »`,
        'aria-label': text ? `Créer un fichier dans « ${p.name} »` : null,
        onclick: (e) => {
          e.stopPropagation();
          if (text) newFile(p.name);
          else newVi(p.name);
        },
      }, text ? '+' : '+ VI'),
      moreButton(`Actions sur le projet « ${p.name} »`, (x, y) => projectMenu(p, x, y)))));
    if (!open) continue;
    if (p.error) root.append(h('div', { class: 'empty-note bad' }, p.error));
    if (text) {   // rien que son IHM et ses fichiers : ni VI, ni ce qui se déclare pour eux
      if (p.ihm === 'web') root.append(viewRow(p, page));
      drawCodeTree(root, p, codeRows);
      continue;
    }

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
    moreTool('Actions sur les variables globales', (x, y) => globalsMenu(p, x, y))));
    // Ses types (0.38), les clusters et les énumérations (0.39), sur une page à eux.
    const typeCount = (p.types || []).length;
    root.append(h('div', {
      class: 'tree-row vi types' + (page?.kind === 'types' && page.project === p.name ? ' active' : ''),
      dataset: { project: p.name, page: 'types' },
      title: 'Types du projet : ses clusters, qui réunissent plusieurs valeurs sous un nom, et ses énumérations, des listes de noms',
      onclick: () => openTypes(p.name),
      oncontextmenu: (e) => {
        e.preventDefault();
        typesMenu(p, e.clientX, e.clientY);
      },
    },
    h('span', { class: 'twisty' }),
    h('span', { class: 'vi-icon type-icon' }, '{}'),
    h('span', { class: 'tree-name' }, 'Types'),
    typeCount ? h('span', { class: 'tree-count' }, String(typeCount)) : null,
    moreTool('Actions sur les types', (x, y) => typesMenu(p, x, y))));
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
    moreTool('Actions sur les macros', (x, y) => macrosMenu(p, x, y))));
    if (p.ihm === 'web') root.append(viewRow(p, page));

    // Ses bibliothèques (0.49) : une ligne chacune, ses fonctions dessous, qui se glissent sur un diagramme comme des blocs.
    for (const lib of projectLibraries(p.name)) {
      const key = [p.name, '#dll', lib.name].join('\n');
      const fns = lib.blocks || [];
      const libOpen = !collapsed.has(key);
      const trouble = !lib.headerFound ? 'son en-tête manque' : lib.broken ? `${lib.broken} fonction${lib.broken > 1 ? 's' : ''} cochée${lib.broken > 1 ? 's' : ''} sans bloc` : '';
      root.append(h('div', {
        class: 'tree-row vi library-row' + (page?.kind === 'library' && page.project === p.name && page.library === lib.name ? ' active' : '') + (trouble ? ' warn' : ''),
        dataset: { project: p.name, library: lib.name },
        title: `Bibliothèque « ${lib.name} » (dll/${lib.name}.json)` + (trouble ? ` : ${trouble}` : '') + '. Ses fonctions se glissent sur un diagramme.',
        onclick: () => openLibrary(p.name, lib.name),
        oncontextmenu: (e) => {
          e.preventDefault();
          libraryMenu(p, lib, e.clientX, e.clientY);
        },
      },
      h('span', {
        class: 'twisty' + (fns.length ? ' fold' : ''),
        title: fns.length ? (libOpen ? 'Replier ses fonctions' : 'Montrer ses fonctions') : null,
        onclick: fns.length ? (e) => {
          e.stopPropagation();
          if (libOpen) collapsed.add(key);
          else collapsed.delete(key);
          saveTree();
          renderTree();
        } : null,
      }, fns.length ? (libOpen ? '▾' : '▸') : ''),
      h('span', { class: 'vi-icon dll-icon' }, 'DLL'),
      h('span', { class: 'tree-name' }, lib.name),
      fns.length ? h('span', { class: 'tree-count' }, String(fns.length)) : null,
      moreTool('Actions sur la bibliothèque', (x, y) => libraryMenu(p, lib, x, y))));
      if (!libOpen) continue;
      for (const fn of fns) {
        root.append(h('div', {
          class: 'tree-row vi member-row dll-fn-row',
          dataset: { project: p.name, library: lib.name, fn },
          draggable: 'true',
          title: `Fonction « ${fn} » de la bibliothèque « ${lib.name} » : glissez-la sur un diagramme`,
          onclick: () => openLibrary(p.name, lib.name),
          ondragstart: (e) => {
            e.dataTransfer.setData('application/x-filaire', JSON.stringify({ type: `dll.${lib.name}.${fn}`, project: p.name }));
            e.dataTransfer.effectAllowed = 'copy';
          },
        },
        h('span', { class: 'twisty' }),
        h('span', { class: 'vi-icon member-icon' }, 'ƒ'),
        h('span', { class: 'tree-name' }, fn)));
      }
    }

    // Ses fichiers C et C++ libres, rangés dans leurs dossiers ; sous un en-tête, les fonctions qui se glissent comme des blocs.
    drawCodeTree(root, p, codeRows);

    // Ses classes (0.41) : une ligne chacune, ses membres dessous, qui s'ouvrent comme des VI. Glissé sur un diagramme,
    // un membre pose ce qui l'exécute : « Méthode » pour une méthode, « Instancier » pour le constructeur, « Détruire »
    // pour le destructeur ; la classe elle-même pose « Instancier » (0.42).
    const ROLE_GLYPH = { constructor: '+', destructor: '×', method: 'ƒ' };
    const ROLE_WORD = { constructor: 'Constructeur', destructor: 'Destructeur', method: 'Méthode' };
    for (const t of (p.types || []).filter((x) => x.kind === 'class')) {
      const key = [p.name, '#classe', t.name].join('\n');
      const members = classMembers(p.name, t.name);
      const unfolded = !collapsed.has(key);
      // Une interface (0.44) ne s'instancie pas : elle ne se glisse pas.
      const iface = !!t.interface;
      root.append(h('div', {
        class: 'tree-row vi class-row' + (iface ? ' interface-row' : ''),
        dataset: { project: p.name, cls: t.name },
        draggable: iface ? null : 'true',
        // Finale, à instance unique (0.47) : glissée, une classe à instance unique pose « Instancier », qui rend son objet.
        title: `${iface ? 'Interface' : t.singleton ? 'Classe à instance unique' : t.final ? 'Classe finale' : 'Classe'} « ${t.name} »${t.base ? `, dérivée de « ${t.base} »` : ''}`
          + `${t.description ? ' : ' + t.description.replace(/\.$/, '') : ''}`
          + (iface ? '' : t.singleton ? '. Glissez-la sur un diagramme pour obtenir son instance.' : '. Glissez-la sur un diagramme pour l\'instancier.'),
        onclick: () => openTypes(p.name),
        oncontextmenu: (e) => {
          e.preventDefault();
          typesMenu(p, e.clientX, e.clientY);
        },
        ondragstart: iface ? null : (e) => {
          e.dataTransfer.setData('application/x-filaire', JSON.stringify({ type: 'new', props: { type: t.name }, project: p.name }));
          e.dataTransfer.effectAllowed = 'copy';
        },
      },
      h('span', {
        class: 'twisty' + (members.length ? ' fold' : ''),
        title: members.length ? (unfolded ? 'Replier ses membres' : 'Montrer ses membres') : null,
        onclick: members.length ? (e) => {
          e.stopPropagation();
          if (unfolded) collapsed.add(key);
          else collapsed.delete(key);
          saveTree();
          renderTree();
        } : null,
      }, members.length ? (unfolded ? '▾' : '▸') : ''),
      h('span', { class: 'vi-icon class-icon' }, iface ? '◇' : '◆'),
      h('span', { class: 'tree-name' }, t.name),
      t.singleton ? h('span', { class: 'tree-tag', title: 'Une seule instance, créée à son premier usage' }, 'unique')
        : t.final ? h('span', { class: 'tree-tag', title: 'Aucune classe n\'en dérive' }, 'finale') : null,
      members.length ? h('span', { class: 'tree-count' }, String(members.length)) : null,
      moreTool('Actions sur les types', (x, y) => typesMenu(p, x, y))));
      if (!unfolded) continue;
      const order = { constructor: 0, destructor: 1, method: 2, operator: 3 };
      const rank = (m) => order[m.op ? 'operator' : m.role] * 10 + (m.op ? OPERATORS.findIndex((o) => o.op === m.op) : 0);
      for (const m of [...members].sort((a, b) => rank(a) - rank(b) || a.name.localeCompare(b.name, 'fr'))) {
        const vi = memberKey(t.name, m.name);
        const doc = S.tabs.find((d) => isDoc(d) && d.project === p.name && d.name === vi);
        const hasErrors = proj(p.name).analysis?.vis?.[vi]?.ok === false;
        // Un constructeur parmi plusieurs (0.45) : « Instancier » le choisit.
        const several = members.filter((x) => x.role === 'constructor').length > 1;
        // Un opérateur (0.46) pose le bloc qui l'applique : « Additionner » pour « + ».
        const op = m.op ? operatorOf(m.op) : null;
        const item = m.role === 'constructor' ? { type: 'new', props: several ? { type: t.name, ctor: m.name } : { type: t.name } }
          : m.role === 'destructor' ? { type: 'delete', props: { type: t.name } } : op ? { type: op.block } : { type: 'invoke', props: { type: t.name, method: m.name } };
        root.append(h('div', {
          class: 'tree-row vi member-row' + (shown && doc === shown ? ' active' : ''),
          style: { paddingLeft: '40px' },
          dataset: { project: p.name, vi, member: m.name, role: m.role },
          draggable: 'true',
          title: `${op ? `Opérateur ${m.op}` : m.static ? 'Méthode de classe' : ROLE_WORD[m.role]}${m.const ? (op ? ' constant' : ' constante') : ''}`
            + `${m.private ? ' privée' : m.protected ? ' protégée' : ''}${m.pure || iface ? ' virtuel' + (op ? '' : 'le') + ' pur' + (op ? '' : 'e') : m.virtual ? (op ? ' virtuel' : ' virtuelle') : ''} de `
            + `${iface ? 'l\'interface' : 'la classe'} « ${t.name} »${m.description ? ' : ' + m.description.replace(/\.$/, '') : ''}. Glissez-le sur un diagramme pour ${
              m.role === 'constructor' ? 'instancier la classe' : m.role === 'destructor' ? 'détruire un objet' : op ? `poser « ${op.name} », qui l'applique` : 'l\'appeler'}.`,
          onclick: () => run(openVi(p.name, vi)),
          oncontextmenu: (e) => {
            e.preventDefault();
            memberMenu(p, t.name, m, e.clientX, e.clientY);
          },
          ondragstart: (e) => {
            e.dataTransfer.setData('application/x-filaire', JSON.stringify({ ...item, project: p.name }));
            e.dataTransfer.effectAllowed = 'copy';
          },
        },
        h('span', { class: 'twisty' }),
        h('span', { class: 'vi-icon member-icon' }, op ? op.glyph : ROLE_GLYPH[m.role]),
        treeName(memberShown(p.name, t.name, m)),
        m.private ? h('span', { class: 'tree-tag', title: 'Méthode privée : seuls les membres de la classe l\'appellent' }, 'privée') : null,
        m.protected ? h('span', { class: 'tree-tag', title: 'Méthode protégée : les membres de la classe et des classes qui en dérivent l\'appellent' }, 'protégée') : null,
        !iface && (m.pure || m.virtual) ? h('span', { class: 'tree-tag', title: m.pure ? 'Virtuelle pure : pas de code, les classes dérivées la redéfinissent'
          : 'Virtuelle : une classe dérivée peut la redéfinir' }, m.pure ? 'pure' : 'virtuelle') : null,
        // Une méthode de classe, une méthode constante (0.47).
        m.static ? h('span', { class: 'tree-tag', title: 'Méthode de classe : elle s\'exécute sans objet' }, 'de classe') : null,
        m.const ? h('span', { class: 'tree-tag', title: 'Constante : elle ne change pas l\'objet' }, op ? 'constant' : 'constante') : null,
        doc?.dirty ? h('span', { class: 'dot-dirty', title: 'Modifications non enregistrées' }) : null,
        hasErrors ? h('span', { class: 'dot-error', title: 'Ce membre contient des erreurs' }) : null,
        moreTool(`Actions sur « ${m.name} »`, (x, y) => memberMenu(p, t.name, m, x, y))));
      }
    }

    const analysis = proj(p.name).analysis;
    const { calls, rung } = flat ? { calls: new Map(), rung: new Map() } : callsOf(p);
    const addVi = (vi, depth, trail) => {
      const doc = S.tabs.find((d) => isDoc(d) && d.project === p.name && d.name === vi);
      const isMain = p.main === vi;
      const hasErrors = analysis?.vis?.[vi] && analysis.vis[vi].ok === false;
      const again = trail.includes(vi);                       // appel récursif : la branche s'arrête là
      const kids = again || depth >= 12 ? [] : calls.get(vi) || [];
      const key = [p.name, ...trail, vi].join('\n');
      const unfolded = kids.length > 0 && !collapsed.has(key);
      // Sa face-avant (0.59), d'un clic : ses commandes et ses indicateurs, pour l'exécuter seul.
      const toFace = h('button', {
        class: 'row-action face-action' + (doc?.face ? ' shown' : ''),
        title: `Ouvrir la face-avant de « ${vi} »`,
        'aria-label': `Ouvrir la face-avant de « ${vi} »`,
        onclick: (e) => {
          e.stopPropagation();
          run(openFace(p.name, vi));
        },
      }, faceGlyph());
      root.append(h('div', {
        class: 'tree-row vi' + (shown && doc === shown ? ' active' : ''),
        style: { paddingLeft: 26 + depth * 14 + 'px' },
        dataset: { project: p.name, vi, depth: String(depth) },
        draggable: 'true',
        title: isMain ? 'VI principal : point d\'entrée de l\'exécutable'
          : rung.get(trail[trail.length - 1])?.has(vi) ? `VI de rappel : l'IHM de « ${trail[trail.length - 1]} » l'appelle quand l'utilisateur règle une commande. Glissez-le sur un diagramme pour l'appeler aussi de là.`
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
      treeName(viShown(p.name, vi)),
      again ? h('span', { class: 'tree-tag', title: 'Ce VI s\'appelle lui-même, directement ou non' }, 'récursif') : null,
      doc?.dirty ? h('span', { class: 'dot-dirty', title: 'Modifications non enregistrées' }) : null,
      hasErrors ? h('span', { class: 'dot-error', title: 'Ce VI contient des erreurs' }) : null,
      // Ouverte, sa face-avant est une marque de la ligne : elle reste.
      doc?.face ? toFace : null,
      rowTools(doc?.face ? null : toFace, moreButton(`Actions sur le VI « ${vi} »`, (x, y) => viMenu(p, vi, x, y)))));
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

// Les blocs que le diagramme affiché peut recevoir ; query : ce qu'on cherche.
function drawBlocks(root, query) {
  const doc = activeDoc();
  root.replaceChildren();
  const items = catalog(doc);
  paletteKey = variablesKey();

  if (query) {
    const found = items.filter((it) => plain(it.label + ' ' + it.group + ' ' + (it.keywords || '')).includes(query));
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
  // Chaque famille se replie ; dedans, les mêmes sous-groupes que dans le menu de pose, sauf le nom qui redirait celui de la famille.
  root.append(...groups.map((g) => section('blocs-' + g.name, g.name, {}, subgroups(g.items).flatMap((sub) => [
    sub.name && sub.name !== g.name ? h('div', { class: 'pal-sub' }, sub.name) : null, ...sub.items.map((it) => paletteItem(it, doc))]))));
}
