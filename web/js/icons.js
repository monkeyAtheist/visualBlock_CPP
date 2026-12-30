// icons.js — les pictogrammes de la barre d'outils, de la barre de menus et de la barre d'état.
// Dessinés ici, au trait, sur une grille de 16 × 16 : pas de police d'icônes, pas de fichier à charger, et aucun logo de
// marque. Chacun prend la couleur du texte qui l'entoure (currentColor) : il suit le thème sans rien savoir de lui.
// Un tracé : une chaîne (un chemin au trait), ou { d, fill: true } pour un aplat.

import { s } from './util.js';

const ICONS = {
  // Fichier, édition
  save: ['M3 2.5h7.5L13.5 5.5v8h-10.5z', 'M5.5 2.5v3.5h4.5V2.5', 'M5.5 13.5V9.5h5v4'],
  undo: ['M6 4 3 7l3 3', 'M3 7h6a3.5 3.5 0 0 1 0 7H7.5'],
  redo: ['M10 4l3 3-3 3', 'M13 7H7a3.5 3.5 0 0 0 0 7h1.5'],
  // Exécution
  build: ['M9.2 2.6l4.2 4.2-1.9 1.9-1.2-1.2-5.6 5.6a1.35 1.35 0 0 1-1.9-1.9l5.6-5.6-1.2-1.2z'],
  stop: [{ d: 'M4 4h8v8H4z', fill: true }],
  run: [{ d: 'M1.5 6h7V3.2L14.6 8l-6.1 4.8V10h-7z', fill: true }],
  loop: ['M3.1 7A5 5 0 0 1 12 4.9', 'M12.6 2.3v3H9.6', 'M12.9 9A5 5 0 0 1 4 11.1', 'M3.4 13.7v-3h3'],
  bug: ['M5.5 6.5a2.5 2.5 0 0 1 5 0v3a2.5 2.5 0 0 1-5 0z', 'M6.3 4.6 5 3M9.7 4.6 11 3M5.5 8H3M13 8h-2.5M5.7 10.6 3.8 12.5M10.3 10.6l1.9 1.9M8 7v5'],
  // Débogage : attendre, repartir ; par-dessus un bloc, dedans, dehors ; vider une liste
  'dbg-pause': [{ d: 'M4 3.5h2.6v9H4zM9.4 3.5H12v9H9.4z', fill: true }],
  'dbg-continue': [{ d: 'M3 3.2h1.8v9.6H3zM6.6 3.2 13.6 8l-7 4.8z', fill: true }],
  'dbg-over': ['M2.6 8.6a5.4 5.4 0 0 1 10.4-1.4', 'M13.4 3.6v3.9H9.6', { d: 'M8 10.4a1.7 1.7 0 1 0 0 3.4 1.7 1.7 0 0 0 0-3.4z', fill: true }],
  'dbg-into': ['M8 1.8v6.4', 'M5 5.4l3 3 3-3', { d: 'M8 10.4a1.7 1.7 0 1 0 0 3.4 1.7 1.7 0 0 0 0-3.4z', fill: true }],
  'dbg-out': ['M8 8.6V2.2', 'M5 5l3-3 3 3', { d: 'M8 10.4a1.7 1.7 0 1 0 0 3.4 1.7 1.7 0 0 0 0-3.4z', fill: true }],
  // Outils
  instruments: ['M2.5 3.5h11v9h-11z', 'M4.5 8c.8-2.6 1.6-2.6 2.4 0s1.6 2.6 2.4 0 1.5-2.4 2.2-.6'],
  settings: [
    'M8 5.6a2.4 2.4 0 1 0 0 4.8 2.4 2.4 0 0 0 0-4.8z',
    'M6.9 1.8h2.2l.35 1.75 1.15.48 1.5-.98 1.55 1.55-.98 1.5.48 1.15 1.75.35v2.2l-1.75.35-.48 1.15.98 1.5-1.55 1.55-1.5-.98-1.15.48-.35 1.75H6.9l-.35-1.75-1.15-.48-1.5.98L2.35 11.7l.98-1.5-.48-1.15L1.1 8.7V6.5l1.75-.35.48-1.15-.98-1.5L3.9 1.95l1.5.98 1.15-.48z',
  ],
  help: ['M8 1.8a6.2 6.2 0 1 0 0 12.4A6.2 6.2 0 0 0 8 1.8z', 'M6.2 6.3a1.85 1.85 0 1 1 2.7 1.65c-.6.33-.9.7-.9 1.35', { d: 'M8 10.7a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5z', fill: true }],
  // Les panneaux : la fenêtre, et la partie que le bouton montre ou cache.
  'panel-left': ['M2 3h12v10H2z', { d: 'M2 3h4v10H2z', fill: true }],
  'panel-right': ['M2 3h12v10H2z', { d: 'M10 3h4v10h-4z', fill: true }],
  'panel-bottom': ['M2 3h12v10H2z', { d: 'M2 9.5h12V13H2z', fill: true }],
  // Thème
  sun: ['M8 5.2a2.8 2.8 0 1 0 0 5.6 2.8 2.8 0 0 0 0-5.6z', 'M8 1.3v1.6M8 13.1v1.6M1.3 8h1.6M13.1 8h1.6M3.3 3.3l1.1 1.1M11.6 11.6l1.1 1.1M3.3 12.7l1.1-1.1M11.6 4.4l1.1-1.1'],
  moon: ['M13.2 9.6A5.6 5.6 0 0 1 6.4 2.8a5.6 5.6 0 1 0 6.8 6.8z'],
  system: ['M2 3h12v8H2z', 'M6 13.5h4M8 11v2.5'],
  // Barre d'état
  folder: ['M1.8 4.2h4.3l1.3 1.5h6.8v7.1H1.8z'],
  chip: ['M4.5 4.5h7v7h-7z', 'M6.5 2.3v2.2M9.5 2.3v2.2M6.5 11.5v2.2M9.5 11.5v2.2M2.3 6.5h2.2M2.3 9.5h2.2M11.5 6.5h2.2M11.5 9.5h2.2'],
  check: ['M3 8.5l3.2 3.2L13 4.8'],
  error: ['M8 1.8a6.2 6.2 0 1 0 0 12.4A6.2 6.2 0 0 0 8 1.8z', 'M5.8 5.8l4.4 4.4M10.2 5.8l-4.4 4.4'],
  warning: ['M8 2.2 14.3 13.2H1.7z', 'M8 6.4v3.2', { d: 'M8 10.6a.7.7 0 1 0 0 1.4.7.7 0 0 0 0-1.4z', fill: true }],
  // Barres et volets
  caret: ['M4.5 6.5 8 10l3.5-3.5'],
  'go-back': ['M9.8 3.5 5.3 8l4.5 4.5'],
  more: [{ d: 'M3.5 6.8a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4zM8 6.8a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4zM12.5 6.8a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4z', fill: true }],
  add: ['M8 3v10M3 8h10'],
  'add-project': ['M14.2 8.2V5.7H7.4L6.1 4.2H1.8v8.6h6', 'M11.8 9.6v5M9.3 12.1h5'],
  'fold-left': ['M9.5 4 5.5 8l4 4', 'M3 3.5v9'],
  'fold-right': ['M6.5 4l4 4-4 4', 'M13 3.5v9'],
  // Les rubriques d'un projet : la vue d'ensemble, ce qu'il produit, la liaison, les étapes, les commandes
  overview: ['M2.5 2.5h4.6v6H2.5zM9 2.5h4.5v3.6H9zM9 8.2h4.5v5.3H9zM2.5 10.6h4.6v2.9H2.5z'],
  output: ['M2.5 5.2 8 2.3l5.5 2.9v5.6L8 13.7l-5.5-2.9z', 'M2.5 5.2 8 8l5.5-2.8M8 8v5.7'],
  link: ['M6.7 9.3a2.6 2.6 0 0 0 3.7 0l2.3-2.3a2.6 2.6 0 0 0-3.7-3.7l-1 1', 'M9.3 6.7a2.6 2.6 0 0 0-3.7 0L3.3 9a2.6 2.6 0 0 0 3.7 3.7l1-1'],
  steps: ['M6.5 4h7M6.5 8h7M6.5 12h7', 'M2.4 4.1l.9.9 1.6-1.9M2.4 8.1l.9.9 1.6-1.9M2.4 12.1l.9.9 1.6-1.9'],
  terminal: ['M2 3h12v10H2z', 'M4.6 6.2 6.6 8l-2 1.8M8.2 10h3'],
  'fold-down': ['M4 6.5l4 4 4-4', 'M3.5 13h9'],
  // Un écran qu'on dessine : poser, ranger, l'ordre de tabulation, les valeurs, la fenêtre du programme
  'pose-all': ['M7 2.5h6.5v11H7z', 'M1.5 5.5h3.7M3.6 3.8l1.7 1.7-1.7 1.7M1.5 10.5h3.7M3.6 8.8l1.7 1.7-1.7 1.7'],
  'align-left': ['M2.3 2v12', 'M4.8 3.5h8.4v3H4.8zM4.8 9.5h5v3h-5z'],
  'align-center': ['M8 1.8v1.7M8 6.5v3M8 12.5v1.7', 'M3.2 3.5h9.6v3H3.2zM5.2 9.5h5.6v3H5.2z'],
  'align-right': ['M13.7 2v12', 'M2.8 3.5h8.4v3H2.8zM6.2 9.5h5v3h-5z'],
  'align-top': ['M2 2.3h12', 'M3.5 4.8h3v8.4h-3zM9.5 4.8h3v5h-3z'],
  'align-middle': ['M1.8 8h1.7M6.5 8h3M12.5 8h1.7', 'M3.5 3.2h3v9.6h-3zM9.5 5.2h3v5.6h-3z'],
  'align-bottom': ['M2 13.7h12', 'M3.5 2.8h3v8.4h-3zM9.5 6.2h3v5h-3z'],
  'spread-h': ['M2.3 2.5v11M13.7 2.5v11', 'M6.2 4.5h3.6v7H6.2z'],
  'spread-v': ['M2.5 2.3h11M2.5 13.7h11', 'M4.5 6.2h7v3.6h-7z'],
  'size-w': ['M3 2.8h10v4.4H3z', 'M3 9.8v4M13 9.8v4M3.2 11.8h9.6'],
  'size-h': ['M2.8 3h4.4v10H2.8z', 'M9.8 3h4M9.8 13h4M11.8 3.2v9.6'],
  front: [{ d: 'M2.5 2.5h7.5V10H2.5z', fill: true }, 'M12 6.5h1.5v7h-7V12'],
  back: ['M2.5 2.5h7.5V10H2.5z', { d: 'M11.6 6h2.4v8H6v-2.4h5.6z', fill: true }],
  diagram: ['M1.8 3h4.7v4.2H1.8z', 'M9.5 8.8h4.7V13H9.5z', 'M6.5 5.1h1.6v5.8h1.4'],
  globals: ['M8 1.8a6.2 6.2 0 1 0 0 12.4A6.2 6.2 0 0 0 8 1.8z', 'M1.8 8h12.4M8 1.8c3 3.4 3 9 0 12.4M8 1.8c-3 3.4-3 9 0 12.4'],
  'tab-order': ['M2 8h8.6', 'M7.8 5.2 10.6 8l-2.8 2.8', 'M13.6 4.2v7.6'],
  values: ['M2 4.5h12M2 8h12M2 11.5h12', { d: 'M4 3h2v3H4zM9.5 6.5h2v3h-2zM5.5 10h2v3h-2z', fill: true }],
  window: ['M2 3h12v10H2z', 'M2 5.8h12', { d: 'M3.4 4h1v1h-1z', fill: true }],
  // Une liste qu'on règle ligne à ligne : déplacer, ranger dedans, sortir, dupliquer, retirer
  up: ['M8 13V3.5', 'M4 7.5l4-4 4 4'],
  down: ['M8 3v9.5', 'M4 8.5l4 4 4-4'],
  left: ['M13 8H3.5', 'M7.5 4l-4 4 4 4'],
  right: ['M3 8h9.5', 'M8.5 4l4 4-4 4'],
  indent: ['M2.5 3h11M7.5 6.3h6M7.5 9.7h6M2.5 13h11', 'M2.5 5.8 5 8l-2.5 2.2'],
  outdent: ['M2.5 3h11M7.5 6.3h6M7.5 9.7h6M2.5 13h11', 'M5 5.8 2.5 8 5 10.2'],
  copy: ['M5.5 5.5h8v8h-8z', 'M10.5 5.5v-3h-8v8h3'],
  trash: ['M2.5 4.3h11', 'M6 4.3V2.5h4v1.8', 'M4 4.3l.7 9.2h6.6l.7-9.2', 'M6.7 6.8v4.3M9.3 6.8v4.3'],
  edit: ['M3 13l.6-2.9 7-7 2.3 2.3-7 7z', 'M9.1 4.6l2.3 2.3'],
  import: ['M8 2.3v7.2', 'M5 6.7l3 3 3-3', 'M2.5 10.8v2.7h11v-2.7'],
  export: ['M8 9.7V2.5', 'M5 5.3l3-3 3 3', 'M2.5 10.8v2.7h11v-2.7'],
  // Divers
  close: ['M4 4l8 8M12 4l-8 8'],
  open: ['M9.5 2.5h4v4', 'M13.5 2.5 7.5 8.5', 'M7 4H2.5v9.5H12V9'],
  prev: ['M4.5 9.5 8 6l3.5 3.5'],
  next: ['M4.5 6.5 8 10l3.5-3.5'],
  swap: ['M3 5.5h9.5', 'M10 3l2.5 2.5L10 8', 'M13 10.5H3.5', 'M6 8l-2.5 2.5L6 13'],
  definition: ['M6 2.8C4.4 2.8 4.6 4 4.6 5.4 4.6 7 4 7.6 3 8c1 .4 1.6 1 1.6 2.6 0 1.4-.2 2.6 1.4 2.6', 'M10 2.8c1.6 0 1.4 1.2 1.4 2.6C11.4 7 12 7.6 13 8c-1 .4-1.6 1-1.6 2.6 0 1.4.2 2.6-1.4 2.6', { d: 'M8 7a1 1 0 1 0 0 2 1 1 0 0 0 0-2z', fill: true }],
  comment: ['M7 2.8 4 13.2', 'M12 2.8 9 13.2'],
  search: ['M7 2.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9z', 'M10.3 10.3l3.4 3.4'],
  grid: [{ d: 'M3 3h1.6v1.6H3zM7.2 3h1.6v1.6H7.2zM11.4 3H13v1.6h-1.6zM3 7.2h1.6v1.6H3zM7.2 7.2h1.6v1.6H7.2zM11.4 7.2H13v1.6h-1.6zM3 11.4h1.6V13H3zM7.2 11.4h1.6V13H7.2zM11.4 11.4H13V13h-1.6z', fill: true }],
};

export const iconNames = () => Object.keys(ICONS);

// Le pictogramme « name », de « size » pixels de côté. Décoratif : c'est le bouton qui porte le nom (aria-label, title).
export function icon(name, size = 16) {
  const paths = ICONS[name];
  if (!paths) return null;
  return s('svg', { class: 'ico ico-' + name, viewBox: '0 0 16 16', width: size, height: size, 'aria-hidden': 'true', focusable: 'false' },
    ...paths.map((p) => (typeof p === 'string' ? s('path', { d: p }) : s('path', { d: p.d, class: 'solid' }))));
}
