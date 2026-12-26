// theme.js — les préférences de l'utilisateur pour l'éditeur : son thème, la police de l'interface, la grille de la feuille.
// Elles le suivent d'un workspace à l'autre : le serveur les garde dans son fichier de réglages (S.info.prefs, /api/prefs),
// à côté du dernier workspace ouvert. Les réglages d'un workspace (compilateur, débogage) restent, eux, avec le workspace.
//
// Le thème s'applique par un attribut de <html> : data-theme="dark" retourne les variables de la feuille de style, et rien
// d'autre ne le sait. « Comme le système » se décide ici, et non par une règle @media : la fenêtre d'un programme à IHM
// charge la même feuille et doit rester claire. Le script en tête de index.html pose le thème avant le premier dessin ;
// ce module suit ensuite les changements.

import { S, on, emit } from './store.js';
import { api } from './api.js';
import { forgetWidths } from './util.js';

export const THEMES = [
  ['light', 'Clair', 'sun'],
  ['dark', 'Sombre', 'moon'],
  ['system', 'Comme le système', 'system'],
];
export const FONTS = [
  ['technique', 'Technique (Bahnschrift)'],
  ['systeme', 'Système (Segoe UI)'],
];
const DEFAULTS = { theme: 'light', font: 'technique', grid: true };

const root = document.documentElement;
const media = window.matchMedia('(prefers-color-scheme: dark)');

// Ce qui est retenu, complété par les valeurs d'origine. Avant le premier état : ce que la page a reçu du serveur.
export function prefs() {
  const known = S.info?.prefs || { theme: root.dataset.themePref };
  const p = { ...DEFAULTS, ...known };
  if (!THEMES.some(([v]) => v === p.theme)) p.theme = DEFAULTS.theme;
  if (!FONTS.some(([v]) => v === p.font)) p.font = DEFAULTS.font;
  p.grid = p.grid !== false;
  return p;
}

export const isDark = () => root.dataset.theme === 'dark';
export const systemIsDark = () => media.matches;

function apply() {
  const p = prefs();
  const theme = p.theme === 'dark' || (p.theme === 'system' && media.matches) ? 'dark' : 'light';
  const themeChanged = root.dataset.theme !== theme;
  const fontChanged = (root.dataset.font || DEFAULTS.font) !== p.font && root.dataset.font !== '__FILAIRE_FONT__';
  root.dataset.themePref = p.theme;
  root.dataset.theme = theme;
  root.dataset.font = p.font;
  if (p.grid) delete root.dataset.grid;
  else root.dataset.grid = 'off';
  try {
    localStorage.setItem('filaire.theme', p.theme);   // pour une page servie par un outil qui ne l'écrirait pas
  } catch {
    // sans stockage local, le serveur seul le retient
  }
  if (fontChanged) forgetWidths();
  // Ce qui se dessine sur un canevas (les graphes) ne suit pas les variables de la feuille : on le prévient.
  if (themeChanged) document.dispatchEvent(new Event('filaire-theme'));
  if (themeChanged || fontChanged) emit('theme', { theme, font: p.font });
}

// Change des préférences : tout de suite à l'écran, puis chez le serveur. Refusé, l'écran revient à ce qui était retenu.
export async function setPrefs(values) {
  if (!S.info) return;
  const before = S.info.prefs;
  S.info.prefs = { ...before, ...values };
  apply();
  emit('prefs');
  try {
    S.info.prefs = (await api.prefs(values)).prefs;
  } catch (err) {
    S.info.prefs = before;
    apply();
    emit('prefs');
    throw err;
  }
}

// Le thème suivant, pour le bouton de la barre d'état : clair, sombre, comme le système.
export function nextTheme() {
  const i = THEMES.findIndex(([v]) => v === prefs().theme);
  return THEMES[(i + 1) % THEMES.length][0];
}

export function initTheme() {
  on('state', apply);
  media.addEventListener('change', apply);
}
