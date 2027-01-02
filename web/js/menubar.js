// menubar.js — la barre de menus : toutes les commandes de l'éditeur, rangées, chacune avec son raccourci.
// Elle n'en invente aucune : ce sont celles de la barre d'outils, des menus de l'arborescence, du clavier. Les entrées d'un
// menu sont calculées quand il s'ouvre : ce qui ne peut pas se faire à cet instant est grisé.
// Un clic ouvre un menu ; tant qu'il est ouvert, survoler un autre titre l'ouvre à sa place, et les flèches de côté passent
// de l'un à l'autre.

import { h } from './util.js';
import {
  S, activeDoc, activeTab, activeProject, projectInfo, editedDoc, build, stopJob, saveSettings, setActiveProject, reportError,
  closeTab, closeTabs, showFace, gatesOn, loadState, openOptions, targetOf,
} from './store.js';
import { api } from './api.js';
import { showMenu, closeMenu } from './dialogs.js';
import { workspaceItems, projectItems, treeFlat, setTreeFlat } from './sidebar.js';
import { showHelp } from './help.js';
import { openInstruments } from './instruments.js';
import { runFace, faceEdit } from './face.js';
import { showSettings } from './settings.js';
import { cleanUp } from './options.js';
import { THEMES, prefs, setPrefs } from './theme.js';
import { PANELS, panelShown, togglePanel, toggleAllPanels } from './panels.js';
import { designerEdit, designerPanes, designerPreview } from './designer.js';
import { debugMenu } from './debugpanel.js';
import { fileEditMenu } from './filepage.js';

let view = null;      // la vue du diagramme
let actions = null;   // { save, saveAll } : ce que main.js sait faire d'un onglet
let open = null;      // le titre dont le menu est déroulé

const run = (promise) => Promise.resolve(promise).catch(reportError);
const diagramShown = () => !!activeDoc() && !activeDoc().face;

// « Enregistrer », « Annuler » et « Rétablir » suivent d'abord leur bouton de la barre d'outils : ce que la barre sait
// enregistrer ou annuler dans l'onglet affiché l'est aussi par le menu, par ce bouton, sans que ce module ait à connaître la
// sorte de page. Le menu y ajoute ce que font les touches et pas les boutons : la page des macros d'un VI enregistre et
// annule dans son VI (0.28).
const button = (id) => document.getElementById(id);
const live = (id) => !button(id).disabled;
const press = (id, otherwise) => (live(id) ? button(id).click() : otherwise());

function fileMenu() {
  const tab = activeTab();
  const dirty = S.tabs.filter((d) => d.dirty);
  return [
    ...workspaceItems(),
    '-',
    { key: 'm-save', label: 'Enregistrer', hint: 'Ctrl+S', disabled: !live('btn-save') && !editedDoc()?.dirty, action: () => press('btn-save', actions.save) },
    { key: 'm-save-all', label: 'Tout enregistrer', disabled: !dirty.length, action: () => actions.saveAll() },
    '-',
    { key: 'm-close-tab', label: 'Fermer l\'onglet', hint: 'clic milieu', disabled: !tab, action: () => closeTab(S.active) },
    { key: 'm-close-all', label: 'Fermer tous les onglets', disabled: !S.tabs.length, action: () => closeTabs([...S.tabs]) },
    '-',
    { key: 'm-settings', label: 'Paramètres…', hint: 'Ctrl+,', action: () => showSettings() },
  ];
}

// Ranger les éléments choisis — d'une vue web, d'une face-avant : aligner, répartir, donner la même taille. Un sous-menu
// est grisé quand aucune de ses lignes n'aurait rien à faire ; « Aligner » s'ouvre dès qu'un élément est choisi là où il
// peut se centrer dans la fenêtre.
const idle = (lines) => lines.every((line) => line.disabled);
const arrangeMenus = (edit, key) => [
  { key: key + '-align', label: 'Aligner', disabled: idle(edit.arrange.sides), items: [...edit.arrange.sides.slice(0, 3), '-', ...edit.arrange.sides.slice(3)] },
  { key: key + '-spread', label: 'Répartir', disabled: idle(edit.arrange.spreads), items: edit.arrange.spreads },
  { key: key + '-size', label: 'Même taille', disabled: idle(edit.arrange.sizes), items: edit.arrange.sizes },
];

function editMenu() {
  const file = fileEditMenu();   // un fichier de code est affiché : ses commandes
  if (file) return file;
  const undoable = editedDoc();   // le VI de l'onglet, ou celui dont la page montre les macros
  const on = diagramShown();
  // La vue web d'un projet, dans son éditeur : les mêmes entrées, sur ses éléments, par les gestes de son clavier. Une
  // entrée y est grisée quand le geste n'aurait rien à faire — rien de choisi, rien à coller.
  const drawn = designerEdit();
  const off = (can) => (drawn ? !can : !on);
  // Et les commandes de la barre de l'onglet « IHM », qui n'ont de sens que sur lui : elles ne sont au menu que là.
  const arrange = !drawn ? [] : [
    '-',
    { key: 'm-view-front', label: 'Mettre devant', disabled: !drawn.some, action: () => drawn.front() },
    { key: 'm-view-back', label: 'Mettre derrière', disabled: !drawn.some, action: () => drawn.back() },
    ...arrangeMenus(drawn, 'm-view'),
    ...(drawn.alone ? ['-', { key: 'm-view-new-value', label: 'Ajouter une valeur', action: () => drawn.newValue() }] : [
      { key: 'm-view-tab', label: 'Ordre de tabulation', items: drawn.tabOrder },
      { key: 'm-view-screens', label: 'Écrans', items: drawn.screens },
      { key: 'm-view-popups', label: 'Fenêtres', items: drawn.windows },
      ...(drawn.own.length ? ['-', ...drawn.own] : []),
    ]),
    ...(drawn.alone || drawn.coded ? [] : [
      '-',
      { key: 'm-view-all', label: 'Poser les entrées et les sorties', action: () => drawn.addAll() },
      { key: 'm-view-new-var', label: 'Créer une variable…', action: () => drawn.newVariable() },
      '-',
      { key: 'm-view-take', label: 'Reprendre la page à la main…', disabled: drawn.desktop, action: () => drawn.takeOver() },
    ]),
  ];
  // La face-avant d'un VI qu'on dispose (« Modifier ») : tout choisir, retirer ce qui est choisi, comme le font ses touches,
  // et ranger ses éléments choisis, comme ceux d'une vue.
  const face = drawn ? null : faceEdit();
  return [
    { key: 'm-undo', label: 'Annuler', hint: 'Ctrl+Z', disabled: !live('btn-undo') && !undoable?.undoStack.length, action: () => press('btn-undo', () => undoable.undo()) },
    { key: 'm-redo', label: 'Rétablir', hint: 'Ctrl+Y', disabled: !live('btn-redo') && !undoable?.redoStack.length, action: () => press('btn-redo', () => undoable.redo()) },
    '-',
    { key: 'm-cut', label: 'Couper', hint: 'Ctrl+X', disabled: off(drawn?.some), action: () => (drawn ? drawn.cut() : view.cut()) },
    { key: 'm-copy', label: 'Copier', hint: 'Ctrl+C', disabled: off(drawn?.some), action: () => (drawn ? drawn.copy() : view.copy()) },
    { key: 'm-paste', label: 'Coller', hint: 'Ctrl+V', disabled: off(drawn?.full), action: () => (drawn ? drawn.paste() : view.paste(false)) },
    { key: 'm-duplicate', label: 'Dupliquer', hint: 'Ctrl+D', disabled: off(drawn?.some), action: () => (drawn ? drawn.duplicate() : view.duplicate()) },
    '-',
    { key: 'm-select-all', label: 'Tout sélectionner', hint: 'Ctrl+A', disabled: face ? !face.any : off(drawn?.any), action: () => (drawn || face ? (drawn || face).selectAll() : view.selectAll()) },
    { key: 'm-delete', label: 'Supprimer la sélection', hint: 'Suppr', disabled: face ? !face.some : off(drawn?.some), action: () => (drawn || face ? (drawn || face).remove() : view.deleteSelection()) },
    ...arrange,
    ...(face ? ['-', ...arrangeMenus(face, 'm-face'), { key: 'm-face-popups', label: 'Fenêtres', items: face.windows }, '-', ...face.own] : []),
  ];
}

function viewMenu() {
  const doc = activeDoc();
  const on = diagramShown();
  const theme = prefs().theme;
  // Les sous-onglets de la vue web, quand c'est elle que l'onglet montre : le dessin, la feuille de style, le script.
  const panes = designerPanes();
  return [
    { key: 'm-diagram', label: 'Diagramme', hint: 'Ctrl+E', checked: !!doc && !doc.face, disabled: !doc, action: () => showFace(doc, false) },
    { key: 'm-face', label: 'Face-avant', hint: 'Ctrl+E', checked: !!doc?.face, disabled: !doc, action: () => showFace(doc, true) },
    ...(panes.length ? ['-', { head: 'IHM' }, ...panes.map((p, k) => ({ key: 'm-view-pane-' + k, label: p.label, checked: p.checked, action: p.show }))] : []),
    '-',
    { key: 'm-fit', label: 'Afficher tout le diagramme', hint: 'F', disabled: !on, action: () => view.fit() },
    { key: 'm-zoom-100', label: 'Taille réelle (100 %)', disabled: !on, action: () => view.zoomStep(0) },
    { key: 'm-zoom-in', label: 'Agrandir', hint: 'molette', disabled: !on, action: () => view.zoomStep(1.25) },
    { key: 'm-zoom-out', label: 'Réduire', hint: 'molette', disabled: !on, action: () => view.zoomStep(1 / 1.25) },
    { key: 'm-order', label: 'Numéroter les blocs', hint: 'O', checked: !!view.showOrder, disabled: !on, action: () => view.setShowOrder(!view.showOrder) },
    '-',
    ...PANELS.map(([name, label]) => ({ key: 'm-panel-' + name, label, checked: panelShown(name), action: () => togglePanel(name) })),
    { key: 'm-panels', label: PANELS.some(([name]) => panelShown(name)) ? 'La feuille seule' : 'Tous les panneaux', action: toggleAllPanels },
    '-',
    {
      key: 'm-theme',
      label: 'Thème',
      items: THEMES.map(([value, label]) => ({ key: 'm-theme-' + value, label, checked: theme === value, action: () => run(setPrefs({ theme: value })) })),
    },
    { key: 'm-gates', label: 'Blocs booléens en portes logiques', checked: gatesOn(), action: () => run(saveSettings({ gates: !gatesOn() })) },
    { key: 'm-tree-flat', label: 'VI en liste simple dans l\'arborescence', checked: treeFlat(), action: () => setTreeFlat(!treeFlat()) },
  ];
}

function projectMenu() {
  const list = S.info?.projects || [];
  const active = projectInfo(activeProject());
  if (!active) return [{ label: 'Aucun projet dans ce workspace', disabled: true, action: () => {} }];
  return [
    { head: active.name },
    {
      key: 'm-active',
      label: 'Projet actif',
      items: list.map((p) => ({ label: p.name, checked: p.name === active.name, action: () => run(setActiveProject(p.name)) })),
    },
    '-',
    ...projectItems(active, true),
  ];
}

function runMenu() {
  const project = activeProject();
  const running = !!S.job.running;
  const doc = activeDoc();
  const library = (projectInfo(project)?.type || 'exe') !== 'exe' && !targetOf(project);   // elle ne s'exécute pas seule
  const chains = S.info?.toolchains || [];
  const wanted = S.info?.settings?.toolchain;
  const current = chains.some((t) => t.id === wanted) ? wanted : chains[0]?.id;
  const preview = designerPreview();
  return [
    { key: 'm-run', label: library ? 'Compiler la bibliothèque' : 'Exécuter', hint: 'F5', disabled: !project || running, action: () => build(true) },
    { key: 'm-build', label: 'Compiler sans exécuter', hint: 'Ctrl+B', disabled: !project || running, action: () => build(false) },
    { key: 'm-rebuild', label: 'Tout recompiler', hint: 'Ctrl+Maj+B', disabled: !project || running, action: () => build(false, true) },
    { key: 'm-clean', label: 'Nettoyer', disabled: !project || running, action: () => cleanUp(project) },
    { key: 'm-stop', label: 'Arrêter', disabled: !running, action: () => stopJob() },
    '-',
    { key: 'm-run-vi', label: 'Exécuter ce VI seul', hint: 'Ctrl+R', disabled: !doc, action: () => runFace(doc) },
    // La vue web montrée, jouée sans compiler : son sous-onglet « Aperçu », qui repart si on y est déjà.
    { key: 'm-preview', label: 'Aperçu de l\'IHM, sans compiler', disabled: !preview, action: () => preview() },
    '-',
    ...debugMenu(),
    '-',
    {
      key: 'm-toolchain',
      label: 'Compilateur',
      items: [
        ...chains.map((t) => ({ label: t.name, checked: t.id === current, action: () => run(saveSettings({ toolchain: t.id })) })),
        chains.length ? '-' : null,
        { label: 'Rechercher à nouveau…', action: () => run(api.refreshToolchains().then(loadState)) },
      ],
    },
    { key: 'm-run-options', label: library ? 'Choisir un programme cible…' : 'Options d\'exécution…', disabled: !project, action: () => openOptions(project, 'execution', library ? 'run.program' : 'run.args') },
    { key: 'm-debug', label: 'Débogage', checked: !!S.info?.settings?.debug, action: () => run(saveSettings({ debug: !S.info?.settings?.debug })) },
  ];
}

function toolsMenu() {
  return [
    { key: 'm-instruments', label: 'Instruments…', action: () => openInstruments(view) },
    '-',
    { key: 'm-settings', label: 'Paramètres…', hint: 'Ctrl+,', action: () => showSettings() },
  ];
}

function helpMenu() {
  return [
    { key: 'm-help', label: 'Aide de Filaire', hint: 'F1', action: () => showHelp() },
    { key: 'm-keys', label: 'Raccourcis clavier', action: () => showHelp('clavier') },
    { key: 'm-interface', label: 'La fenêtre, le thème, les paramètres', action: () => showHelp('interface') },
    '-',
    { key: 'm-about', label: 'À propos de Filaire', action: () => showSettings('apropos') },
  ];
}

const MENUS = [
  ['fichier', 'Fichier', fileMenu],
  ['edition', 'Édition', editMenu],
  ['affichage', 'Affichage', viewMenu],
  ['projet', 'Projet', projectMenu],
  ['execution', 'Exécution', runMenu],
  ['outils', 'Outils', toolsMenu],
  ['aide', 'Aide', helpMenu],
];

function show(button) {
  const entry = MENUS.find(([id]) => id === button.dataset.menu);
  const r = button.getBoundingClientRect();
  const buttons = [...document.querySelectorAll('.menu-top')];
  open = button;
  button.setAttribute('aria-expanded', 'true');
  showMenu(r.left, r.bottom + 1, entry[2](), {
    className: 'bar',
    anchor: button,   // un appui sur le titre du menu déroulé est pour lui : il le referme, sans qu'il se rouvre
    onClose: () => {
      button.setAttribute('aria-expanded', 'false');
      if (open === button) open = null;
    },
    // Les flèches de côté que le menu n'a pas prises (aucun sous-menu à ouvrir ou à fermer) passent au menu voisin.
    onKey: (e) => {
      if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
      e.preventDefault();
      const i = buttons.indexOf(button) + (e.key === 'ArrowRight' ? 1 : -1);
      show(buttons[(i + buttons.length) % buttons.length]);
    },
  });
}

export function initMenubar(diagramView, tabActions) {
  view = diagramView;
  actions = tabActions;
  const root = document.getElementById('menus');
  for (const [id, label] of MENUS) {
    root.append(h('button', {
      class: 'menu-top', type: 'button', role: 'menuitem', 'aria-haspopup': 'true', 'aria-expanded': 'false', dataset: { menu: id },
      onclick: (e) => {
        if (open === e.currentTarget) closeMenu();
        else show(e.currentTarget);
      },
      onpointerenter: (e) => {
        if (open && open !== e.currentTarget) show(e.currentTarget);
      },
      onkeydown: (e) => {
        if (e.key === 'ArrowDown') {
          e.preventDefault();
          show(e.currentTarget);
        } else if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
          e.preventDefault();
          const buttons = [...root.querySelectorAll('.menu-top')];
          const i = buttons.indexOf(e.currentTarget) + (e.key === 'ArrowRight' ? 1 : -1);
          buttons[(i + buttons.length) % buttons.length].focus();
        }
      },
    }, label));
  }
}

