// panels.js — les trois panneaux qui entourent la feuille se replient : la colonne des projets et des blocs, la fiche des
// propriétés, le panneau du bas (console, erreurs, code). La feuille prend la place. L'état de chacun est retenu par le
// navigateur, comme la hauteur du panneau du bas ; ce que l'on a caché revient de lui-même quand il a quelque chose à dire.

import { S, on, emit } from './store.js';

export const PANELS = [
  ['left', 'Projets et blocs', 'panel-left'],
  ['dock', 'Console, erreurs et code', 'panel-bottom'],
  ['right', 'Propriétés', 'panel-right'],
];
const KEY = 'filaire.panels';
const hidden = new Set();

export const panelShown = (name) => !hidden.has(name);

function apply() {
  for (const [name] of PANELS) document.body.classList.toggle('no-' + name, hidden.has(name));
}

export function setPanel(name, shown) {
  if (panelShown(name) === !!shown) return;
  if (shown) hidden.delete(name);
  else hidden.add(name);
  apply();
  try {
    localStorage.setItem(KEY, JSON.stringify([...hidden]));
  } catch {
    // stockage indisponible : les panneaux reviendront tous au prochain lancement
  }
  emit('panels');
}

export const togglePanel = (name) => setPanel(name, !panelShown(name));

// Tous cachés, ou tous montrés : la feuille seule, puis retour.
export function toggleAllPanels() {
  const any = PANELS.some(([name]) => panelShown(name));
  for (const [name] of PANELS) setPanel(name, !any);
}

export function initPanels() {
  try {
    for (const name of JSON.parse(localStorage.getItem(KEY) || '[]')) {
      if (PANELS.some(([n]) => n === name)) hidden.add(name);
    }
  } catch {
    hidden.clear();
  }
  apply();
  // Une compilation qui part, un programme qui s'exécute, une compilation refusée : le panneau du bas a quelque chose à montrer.
  on('job', () => {
    if (S.job.running) setPanel('dock', true);
  });
  on('build-refused', () => setPanel('dock', true));
}
