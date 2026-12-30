// settings.js — la fenêtre « Paramètres » : ses rubriques à gauche, leurs réglages à droite, comme la fenêtre d'aide.
// Elle n'ajoute aucun réglage caché : chacun existe aussi là où l'on s'en sert (barre d'outils, menus, barre d'état), et la
// fenêtre les réunit. Un réglage s'applique dès qu'on le change, sans bouton « Valider » ; chacun dit où il est retenu :
//   « pour vous »         dans le fichier de réglages de l'utilisateur, d'un workspace à l'autre (theme.js) ;
//   « pour ce workspace »  dans le fichier du workspace (S.info.settings) : il suit le dossier ;
//   « sur ce poste »       par le navigateur de la fenêtre.

import { h, s } from './util.js';
import { heldIn } from './held.js';
import { S, on, saveSettings, reportError, gatesOn, loadState, reveal } from './store.js';
import { api } from './api.js';
import { icon } from './icons.js';
import { THEMES, FONTS, prefs, setPrefs, systemIsDark } from './theme.js';
import { treeFlat, setTreeFlat } from './sidebar.js';
import { PANELS, panelShown, setPanel } from './panels.js';
import { showHelp } from './help.js';

const TABS = [
  ['apparence', 'Apparence'],
  ['editeur', 'Éditeur'],
  ['compilation', 'Compilation'],
  ['apropos', 'À propos'],
];
const SCOPES = { user: 'pour vous', workspace: 'pour ce workspace', local: 'sur ce poste' };

let open = null;   // { select, render, close } tant que la fenêtre est ouverte

// Tout ce qui peut changer un réglage sous la fenêtre ouverte (un menu, la barre d'état, le système) la fait redessiner.
for (const name of ['state', 'prefs', 'panels', 'theme']) on(name, () => open?.render());

const run = (promise) => Promise.resolve(promise).catch(reportError);

// Une ligne de réglage : son nom, ce qu'il fait, où il est retenu ; à droite, de quoi le changer.
function row(name, what, scope, ...control) {
  return h('div', { class: 'set-row' },
    h('div', {},
      h('div', { class: 'set-name' }, name),
      what ? h('div', { class: 'set-what' }, what) : null,
      scope ? h('span', { class: 'set-scope', title: 'Où ce réglage est retenu' }, SCOPES[scope]) : null),
    h('div', { class: 'set-control' }, control));
}

// La même, pour un réglage qui demande de la place : de quoi le changer vient sous son nom.
function wideRow(...args) {
  const el = row(...args);
  el.classList.add('wide');
  return el;
}

function check(key, label, checked, onChange) {
  return h('label', { class: 'set-check' },
    h('input', { type: 'checkbox', 'data-key': key, checked: checked ? true : null, onchange: (e) => onChange(e.target.checked) }),
    label);
}

function select(key, label, options, value, onChange) {
  const el = h('select', { class: 'field', 'data-key': key, 'aria-label': label, onchange: (e) => onChange(e.target.value) },
    options.map(([v, text]) => h('option', { value: v }, text)));
  el.value = value;
  return el;
}

// L'aperçu d'un thème : une fenêtre en petit, sa barre, son panneau, sa feuille, un bloc et un fil. « Comme le système »
// montre les deux, de part et d'autre d'une diagonale.
const THUMB = {
  light: { bar: '#e2e7ec', panel: '#eef1f4', paper: '#fcfdfe', block: '#ffffff', ink: '#18222e', wire: '#2160c4', line: '#c6cdd6' },
  dark: { bar: '#252c34', panel: '#1c2229', paper: '#151a20', block: '#2c343d', ink: '#e6eaef', wire: '#6ea5fd', line: '#424b56' },
};

function thumbParts(c) {
  return [
    s('rect', { x: 0, y: 0, width: 120, height: 70, fill: c.paper }),
    s('rect', { x: 0, y: 0, width: 120, height: 11, fill: c.bar }),
    s('rect', { x: 0, y: 11, width: 26, height: 59, fill: c.panel }),
    s('path', { d: 'M0 11.5h120M26.5 11v59', fill: 'none', stroke: c.line, 'stroke-width': 1 }),
    s('path', { d: 'M5 20h14M5 26h11M5 32h15M5 38h9', fill: 'none', stroke: c.ink, 'stroke-width': 1.6, opacity: 0.45 }),
    s('path', { d: 'M62 33h12v14h10', fill: 'none', stroke: c.wire, 'stroke-width': 2 }),
    s('rect', { x: 38, y: 25, width: 24, height: 16, rx: 1.5, fill: c.block, stroke: c.ink, 'stroke-width': 1.2 }),
    s('rect', { x: 84, y: 39, width: 24, height: 16, rx: 1.5, fill: c.block, stroke: c.ink, 'stroke-width': 1.2 }),
  ];
}

function themeThumb(value) {
  const svg = s('svg', { class: 'theme-thumb', viewBox: '0 0 120 70', preserveAspectRatio: 'none', 'aria-hidden': 'true' });
  if (value !== 'system') {
    svg.append(...thumbParts(THUMB[value]));
    return svg;
  }
  const id = 'theme-thumb-half';
  svg.append(
    s('defs', {}, s('clipPath', { id }, s('path', { d: 'M120 0v70H0z' }))),
    ...thumbParts(THUMB.light),
    s('g', { 'clip-path': `url(#${id})` }, ...thumbParts(THUMB.dark)));
  return svg;
}

function appearance() {
  const p = prefs();
  return [
    h('h2', { class: 'set-title' }, 'Apparence'),
    h('p', { class: 'set-lead' }, 'L\'allure de l\'éditeur. Les programmes que vous compilez ne changent pas : la fenêtre d\'un programme à IHM reste claire.'),
    wideRow('Thème', 'Clair, sombre, ou celui de Windows : l\'éditeur suit alors le réglage du système quand il change.', 'user',
      h('div', { class: 'theme-cards', role: 'group', 'aria-label': 'Thème' },
        THEMES.map(([value, label, glyph]) => h('button', {
          type: 'button', class: 'theme-card', 'data-theme-choice': value, 'aria-pressed': String(p.theme === value),
          onclick: () => run(setPrefs({ theme: value })),
        }, themeThumb(value), h('span', { class: 'theme-name' }, icon(glyph, 14), label)))),
      p.theme === 'system' ? h('p', { class: 'set-note' }, `Le système demande en ce moment le thème ${systemIsDark() ? 'sombre' : 'clair'}.`) : null),
    row('Police de l\'interface', 'La police technique des plans, ou celle des fenêtres de Windows. Les blocs du diagramme suivent : leur largeur peut changer un peu.', 'user',
      select('font', 'Police de l\'interface', FONTS, p.font, (value) => run(setPrefs({ font: value })))),
    row('Grille de la feuille', 'Les points qui quadrillent le diagramme et la face-avant. Les blocs s\'alignent sur elle même quand elle est cachée.', 'user',
      check('grid', 'Afficher la grille', p.grid, (value) => run(setPrefs({ grid: value })))),
    row('Panneaux', 'Ce qui entoure la feuille. Aussi dans le menu Affichage et dans la barre d\'état, en bas à droite.', 'local',
      PANELS.map(([name, label]) => check('panel-' + name, label, panelShown(name), (value) => setPanel(name, value)))),
  ];
}

function editor() {
  return [
    h('h2', { class: 'set-title' }, 'Éditeur'),
    h('p', { class: 'set-lead' }, 'Ce que montrent le diagramme et l\'arborescence des projets.'),
    row('Blocs booléens', 'Et, Ou, Non, Ou exclusif… dessinés comme les portes logiques d\'un schéma, ou comme les autres blocs, avec leur symbole.', 'workspace',
      select('gates', 'Blocs booléens', [['on', 'En portes logiques'], ['off', 'Avec leur symbole']], gatesOn() ? 'on' : 'off',
        (value) => run(saveSettings({ gates: value === 'on' })))),
    row('Arborescence des projets', 'Les sous-VI rangés sous les VI qui les appellent, ou tous les VI d\'un projet en une seule liste.', 'local',
      select('tree', 'Arborescence des projets', [['calls', 'Sous-VI sous leurs appelants'], ['flat', 'Liste simple']], treeFlat() ? 'flat' : 'calls',
        (value) => setTreeFlat(value === 'flat'))),
    row('Raccourcis clavier', 'Ceux du diagramme, de la face-avant et de l\'éditeur de code. Chaque menu rappelle les siens.', null,
      h('button', { type: 'button', class: 'btn', onclick: () => showHelp('clavier') }, 'Voir les raccourcis')),
  ];
}

function compilation() {
  const chains = S.info?.toolchains || [];
  const wanted = S.info?.settings?.toolchain;
  const current = chains.find((t) => t.id === wanted) || chains[0] || null;
  return [
    h('h2', { class: 'set-title' }, 'Compilation'),
    h('p', { class: 'set-lead' }, 'Avec quoi les projets de ce workspace sont compilés. Ce qui est propre à l\'un d\'eux — ce qu\'il produit, sa norme du C++, ses bibliothèques — se règle dans ses options.'),
    row('Compilateur', 'Les compilateurs C++ trouvés sur ce poste : g++ (MinGW-w64), clang++, Visual Studio.', 'workspace',
      chains.length
        ? select('toolchain', 'Compilateur', chains.map((t) => [t.id, t.name]), current.id, (value) => run(saveSettings({ toolchain: value })))
        : h('p', { class: 'set-note' }, 'Aucun compilateur C++ trouvé. Installez MinGW-w64 (g++), LLVM (clang++) ou Visual Studio, ajoutez-le au PATH, puis cherchez à nouveau.'),
      h('button', { type: 'button', class: 'btn', 'data-key': 'toolchains-refresh', onclick: () => run(api.refreshToolchains().then(loadState)) }, 'Rechercher à nouveau'),
      current?.path ? h('p', { class: 'set-note' }, current.path) : null,
      current?.hint ? h('p', { class: 'set-note' }, current.hint) : null),
    row('Débogage', 'Compile sans optimisation, avec les symboles de débogage. Décoché : le programme est optimisé.', 'workspace',
      check('debug', 'Compiler pour le débogage', !!S.info?.settings?.debug, (value) => run(saveSettings({ debug: value })))),
  ];
}

function about() {
  const info = S.info || {};
  return [
    h('h2', { class: 'set-title' }, 'À propos de Filaire'),
    h('p', { class: 'set-lead' }, 'Un outil de programmation visuelle : des diagrammes de blocs reliés par des fils, dont il génère du C++17, qu\'il compile en un programme natif.'),
    h('dl', { class: 'set-facts' },
      h('dt', {}, 'Version'), h('dd', {}, info.version || ''),
      h('dt', {}, 'Système'), h('dd', {}, info.platform || ''),
      h('dt', {}, 'Workspace'), h('dd', {}, h('code', {}, info.workspace || ''), ' ',
        h('button', { type: 'button', class: 'link', onclick: () => run(reveal('workspace')) }, 'ouvrir le dossier')),
      h('dt', {}, 'Vos préférences'), h('dd', {}, info.prefsFile ? h('code', {}, info.prefsFile) : 'aucun fichier où les retenir sur ce poste',
        h('div', { class: 'set-what' }, 'Le thème, la police et la grille y sont retenus, avec le dernier workspace ouvert.')),
      h('dt', {}, 'Réglages du workspace'), h('dd', {}, 'Le compilateur, le débogage et le dessin des blocs booléens restent dans le dossier du workspace.')),
  ];
}

const PAGES = { apparence: appearance, editeur: editor, compilation, apropos: about };

export function showSettings(tab = null) {
  if (open) {
    if (tab) open.select(tab);
    return;
  }
  const nav = h('nav', { class: 'set-nav', 'aria-label': 'Rubriques des paramètres' });
  const body = h('div', { class: 'set-body', tabindex: '-1' });
  const panel = h('div', { class: 'settings-window', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Paramètres' },
    h('header', { class: 'set-head' },
      h('h3', {}, 'Paramètres'),
      h('button', { type: 'button', class: 'tb ic', 'data-key': 'settings-help', title: 'Aide : la fenêtre, le thème, les paramètres', 'aria-label': 'Aide : la fenêtre, le thème, les paramètres', onclick: () => {
        close();
        showHelp('interface');
      } }, icon('help')),
      h('button', { class: 'btn', type: 'button', 'data-key': 'settings-close', onclick: () => close() }, 'Fermer')),
    h('div', { class: 'set-main' }, nav, body));
  const back = h('div', { class: 'backdrop settings-backdrop' }, panel);
  let current = TABS[0][0];

  // Le contenu est refait à chaque changement : il dit toujours ce qui est retenu. Le clavier reste sur le réglage touché.
  function render() {
    if (heldIn(panel, render)) return;
    const key = document.activeElement?.closest?.('.settings-window') ? document.activeElement.dataset.key || document.activeElement.dataset.themeChoice : null;
    const top = body.scrollTop;
    nav.replaceChildren(...TABS.map(([id, label]) => h('button', {
      type: 'button', class: 'set-tab', role: 'tab', 'data-tab': id, 'aria-selected': String(id === current), onclick: () => selectTab(id),
    }, label)));
    body.replaceChildren(...PAGES[current]().flat(Infinity).filter(Boolean));
    body.scrollTop = top;
    if (key) (body.querySelector(`[data-key="${key}"]`) || body.querySelector(`[data-theme-choice="${key}"]`))?.focus();
  }
  function selectTab(id) {
    current = PAGES[id] ? id : TABS[0][0];
    render();
    body.scrollTop = 0;
  }
  const onKey = (e) => {
    if (e.key === 'Escape' && !document.querySelector('.menu')) {
      e.stopPropagation();
      close();
    }
  };
  function close() {
    back.remove();
    document.removeEventListener('keydown', onKey, true);
    open = null;
  }
  back.addEventListener('pointerdown', (e) => {
    if (e.target === back) close();
  });
  document.addEventListener('keydown', onKey, true);
  (document.getElementById('overlays') || document.body).append(back);
  open = { select: selectTab, render, close };
  selectTab(tab || current);
  body.querySelector('[aria-pressed="true"], input, select, button')?.focus();
}

