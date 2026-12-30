// panels.js — les volets qui entourent la feuille : la colonne de gauche (le workspace, la boîte à outils), la fiche des
// propriétés à droite, le panneau du bas (console, erreurs, code).
//
// Chacun se replie, et la feuille prend la place. Rien ne disparaît tout à fait : une colonne repliée laisse à son bord une
// bande étroite, où le nom de ses volets la rouvre d'un clic ; le panneau du bas laisse la rangée de ses onglets. Les deux
// volets de gauche se replient aussi l'un sans l'autre, sous leur titre. La limite d'une colonne se tire ; un double-clic
// lui rend sa largeur. Le navigateur retient tout cela ; ce que l'on a caché revient de lui-même quand il a quelque chose à
// dire.

import { S, on, emit } from './store.js';
import { h, clamp } from './util.js';
import { heldIn } from './held.js';
import { icon } from './icons.js';
import { toolboxShown } from './toolbox.js';

export const PANELS = [
  ['left', 'Workspace et boîte à outils', 'panel-left'],
  ['dock', 'Console, erreurs et code', 'panel-bottom'],
  ['right', 'Propriétés', 'panel-right'],
];
const KEY = 'filaire.panels';
const hidden = new Set();

// Les deux volets de gauche : leur nom dans la bande de la colonne, et leur élément.
const STACK = [['tree', 'tree-panel', () => 'Workspace'], ['tools', 'palette-panel', () => toolboxShown()?.title || '']];
const FOLDS = 'filaire.volets';
const folded = new Set();

// Les colonnes dont la largeur se tire : entre quelles largeurs.
const SIDES = { left: [180, 520], right: [220, 620] };
const WIDTHS = 'filaire.widths';
const widths = {};

const $ = (id) => document.getElementById(id);
const read = (key, none) => {
  try {
    return JSON.parse(localStorage.getItem(key) || 'null') ?? none;
  } catch {
    return none;
  }
};
const write = (key, value) => {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // stockage indisponible : tout reviendra comme au premier lancement
  }
};

export const panelShown = (name) => !hidden.has(name);

// Un volet de gauche est-il replié sous son titre ? Seul dans sa colonne, jamais : c'est elle qui se replie.
const isFolded = (name) => !!toolboxShown() && folded.has(name);

function apply() {
  for (const [name] of PANELS) document.body.classList.toggle('no-' + name, hidden.has(name));
  $('left').classList.toggle('alone', !toolboxShown());
  for (const [name, id] of STACK) {
    $('left').classList.toggle('fold-' + name, isFolded(name));
    $(id).querySelector('.panel-title').setAttribute('aria-expanded', String(!isFolded(name)));
  }
  for (const side of Object.keys(SIDES)) {
    if (widths[side]) $('workarea').style.setProperty(`--${side}-set`, widths[side] + 'px');
    else $('workarea').style.removeProperty(`--${side}-set`);
  }
}

export function setPanel(name, shown) {
  if (panelShown(name) === !!shown) return;
  if (shown) hidden.delete(name);
  else hidden.add(name);
  apply();
  write(KEY, [...hidden]);
  emit('panels');
}

export const togglePanel = (name) => setPanel(name, !panelShown(name));

// Tous cachés, ou tous montrés : la feuille seule, puis retour.
export function toggleAllPanels() {
  const any = PANELS.some(([name]) => panelShown(name));
  for (const [name] of PANELS) setPanel(name, !any);
}

// Replie ou rouvre l'un des volets de gauche, sous son titre.
export function foldPanel(name, fold = !folded.has(name)) {
  if (fold === folded.has(name) || (fold && !toolboxShown())) return;
  if (fold) folded.add(name);
  else folded.delete(name);
  apply();
  write(FOLDS, [...folded]);
}

// La bande d'une colonne repliée : les noms de ses volets, qui la rouvrent. names : [volet de gauche ou '', nom].
function drawStrip(side, names) {
  const what = `Rouvrir : ${names.map(([, text]) => text).join(', ')}`;
  $(side + '-strip').replaceChildren(
    h('button', { type: 'button', class: 'strip-open', title: what, 'aria-label': what, onclick: () => setPanel(side, true) }, icon(side === 'left' ? 'fold-right' : 'fold-left', 15)),
    ...names.map(([name, text]) => h('button', {
      type: 'button', class: 'strip-name', title: `Rouvrir « ${text} »`,
      onclick: () => {
        if (name) foldPanel(name, false);
        setPanel(side, true);
      },
    }, text)));
}

function drawLeft() {
  if (heldIn($('left-strip'), drawLeft)) return;
  drawStrip('left', STACK.map(([name, , text]) => [name, text()]).filter(([, text]) => text));
}

// La limite d'une colonne se tire de côté. On part de la largeur qu'elle a : une fenêtre étroite la borne (style.css).
function initEdge(side) {
  const edge = $(side + '-edge');
  const [low, high] = SIDES[side];
  const set = (px) => {
    widths[side] = px;
    apply();
  };
  edge.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    edge.setPointerCapture(e.pointerId);
    const from = $(side).getBoundingClientRect().width;
    const sign = side === 'left' ? 1 : -1;
    const move = (ev) => set(Math.round(clamp(from + sign * (ev.clientX - e.clientX), low, high)));
    const up = () => {
      edge.removeEventListener('pointermove', move);
      edge.removeEventListener('pointerup', up);
      edge.removeEventListener('pointercancel', up);
      write(WIDTHS, widths);
      emit('panels');   // la feuille a changé de largeur
    };
    edge.addEventListener('pointermove', move);
    edge.addEventListener('pointerup', up);
    edge.addEventListener('pointercancel', up);
  });
  edge.addEventListener('dblclick', () => {
    set(0);
    write(WIDTHS, widths);
    emit('panels');
  });
}

export function initPanels() {
  for (const name of [].concat(read(KEY, []))) if (PANELS.some(([n]) => n === name)) hidden.add(name);
  for (const name of [].concat(read(FOLDS, []))) if (STACK.some(([n]) => n === name)) folded.add(name);
  const kept = read(WIDTHS, {}) || {};
  for (const [side, [low, high]] of Object.entries(SIDES)) if (Number.isFinite(kept[side]) && kept[side] >= low) widths[side] = Math.min(kept[side], high);
  for (const [name, id] of STACK) $(id).querySelector('.panel-title').addEventListener('click', () => foldPanel(name));
  for (const [name] of PANELS) $('fold-' + name).addEventListener('click', () => setPanel(name, false));
  for (const side of Object.keys(SIDES)) initEdge(side);
  apply();
  drawLeft();
  drawStrip('right', [['', 'Propriétés']]);
  on('toolbox', () => {
    apply();
    drawLeft();
  });
  // Une compilation qui part, un programme qui s'exécute, une compilation refusée : le panneau du bas a quelque chose à montrer.
  on('job', () => {
    if (S.job.running) setPanel('dock', true);
  });
  on('build-refused', () => setPanel('dock', true));
}
