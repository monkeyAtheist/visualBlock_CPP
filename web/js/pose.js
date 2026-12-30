// pose.js — le menu de pose : ce qui se pose sur un diagramme, rangé par familles.
//
// Un clic droit sur la feuille l'ouvre sous le pointeur. Trois chemins vers un bloc, du plus court au
// plus long : son nom, saisi dans le champ (le curseur y est déjà) ; les derniers blocs posés ; sa
// famille. Chaque famille est une tuile ; sa plaque s'ouvre à côté, au survol ou au clic, et range
// ses blocs en sous-groupes. Une seconde présentation, en liste repliable, se choisit dans le menu
// même et se retient.
//
// Le clavier fait tout ce que fait la souris : les flèches déplacent un repère sur les tuiles et les
// blocs, Entrée ouvre une famille ou pose le bloc, Échap revient d'un pas (la plaque, puis le texte
// cherché, puis le menu).

import { h, s, put, scopeGlyph, symClass } from './util.js';
import { closeMenu, placeOverlay, installOverlay } from './dialogs.js';

// ---------------------------------------------------------------------------------------------
// Réglages retenus d'une fois sur l'autre
// ---------------------------------------------------------------------------------------------

const PREF_MODE = 'filaire.pose.mode';       // 'tiles' ou 'list'
const PREF_OPEN = 'filaire.pose.open';       // sections dépliées de la liste
const PREF_RECENT = 'filaire.pose.recent';   // derniers éléments posés, le plus récent d'abord
const RECENT_KEPT = 12;
const RECENT_SHOWN = 6;

function readPref(key, fallback) {
  try {
    const v = JSON.parse(localStorage.getItem(key));
    return v ?? fallback;
  } catch {
    return fallback;
  }
}

function writePref(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch { /* stockage indisponible : le réglage ne vaut que pour cette fois */ }
}

// Ce qui se retient d'un élément posé : un bloc ou une structure par son type, une nouvelle variable
// par sa portée, un sous-VI par son nom. Un accès à une variable existante ne se retient pas : son
// identifiant ne vaut que dans son VI.
function recentKey(item) {
  if (item.type === 'var') return item.props?.var ? null : 'var:' + (item.props?.scope || 'local');
  if (item.type === 'subvi') return 'subvi:' + item.props?.vi;
  if (item.type === 'prop' || item.type === 'method') return item.type + ':' + item.props?.class;
  if (item.type === 'bundle' || item.type === 'unbundle') return item.type + ':' + (item.props?.type || '');   // un type du projet (0.38)
  if (item.type === 'enum' || item.type === 'toenum') return item.type + ':' + (item.props?.type || '');     // une énumération du projet (0.39)
  // Les nœuds d'une classe (0.42) : cinq blocs, quelle que soit la classe ; elle se choisit dans le nœud. « Méthode
  // parente » (0.44) : le membre où il est posé dit tout.
  if (['new', 'invoke', 'delete', 'self', 'objprop', 'parent'].includes(item.type)) return item.type;
  if (item.type === 'disable' && item.props?.ask) return 'disable:' + item.props.ask;   // #ifdef, #ifndef, #if (0.28)
  return item.type;
}

export function rememberPosed(item) {
  const key = recentKey(item);
  if (!key) return;
  const list = readPref(PREF_RECENT, []).filter((k) => k !== key);
  list.unshift(key);
  writePref(PREF_RECENT, list.slice(0, RECENT_KEPT));
}

// ---------------------------------------------------------------------------------------------
// Familles
// ---------------------------------------------------------------------------------------------

// Ordre des tuiles. Une famille que cette liste ne connaît pas (la catégorie d'une bibliothèque de
// blocs du projet) vient après, dans l'ordre où le catalogue la présente.
const FAMILY_ORDER = [
  'Variables', 'Structures', 'Constantes', 'Numérique', 'Comparaison', 'Booléen', 'Bits', 'Chaîne', 'Tableau', 'Dictionnaire', 'Cluster', 'Énumération', 'Classe',
  'Algèbre', 'Analyse',
  'Signal', 'Console', 'IHM', 'Système',
  'Fichiers', 'Image', 'Vidéo', 'Son', 'Wi-Fi', 'Bluetooth', 'Instruments', 'Liaisons', 'Web', 'Temps', 'Synchronisation', 'Erreurs', 'Sous-VI', 'Bibliothèques', 'Fichiers C/C++',
];

// Pictogrammes, dessinés à l'encre sur 32 × 32 comme les symboles d'un plan. La couleur n'y dit que
// le type que la famille manipule : orange pour les nombres, bleu pour les entiers, vert pour les
// booléens, magenta pour les chaînes.
const text = (x, y, size, content, cls) => s('text', { x, y, 'font-size': size, 'text-anchor': 'middle', class: cls || null }, content);
const ICONS = {
  Variables: () => [s('rect', { x: 4.5, y: 10.5, width: 23, height: 12, rx: 1.5 }), text(16, 20.6, 12, 'x', 'it')],
  Structures: () => [
    s('rect', { x: 4.5, y: 8.5, width: 23, height: 17 }),
    s('rect', { x: 8, y: 5.5, width: 9, height: 6, class: 'solid' }),
    s('rect', { x: 7.5, y: 19.5, width: 4, height: 3.5 }),
    s('rect', { x: 20.5, y: 19.5, width: 4, height: 3.5, class: 'solid' }),
  ],
  Constantes: () => [s('rect', { x: 4.5, y: 10.5, width: 23, height: 11, class: 't-f64' }), text(16, 19.8, 10.5, '1,5', 't-f64')],
  Numérique: () => [text(10, 14.5, 13, '+', 't-f64'), text(22, 14.5, 13, '−', 't-f64'), text(10, 27, 13, '×', 't-f64'), text(22, 27, 13, '÷', 't-f64')],
  Comparaison: () => [text(13.5, 23.5, 21, '≥'), s('rect', { x: 23.5, y: 13.5, width: 5, height: 5, class: 't-bool solid' })],
  Booléen: () => [s('path', { d: 'M10.5 8.5h5.5a7.5 7.5 0 0 1 0 15h-5.5zM5 12.5h5.5M5 19.5h5.5M23.5 16h4.5', class: 't-bool' })],
  // Quatre bits d'un registre, et le sens d'un décalage.
  Bits: () => [
    s('rect', { x: 3.5, y: 8.5, width: 5.5, height: 7, class: 't-i32 solid' }),
    s('rect', { x: 10, y: 8.5, width: 5.5, height: 7, class: 't-i32' }),
    s('rect', { x: 16.5, y: 8.5, width: 5.5, height: 7, class: 't-i32 solid' }),
    s('rect', { x: 23, y: 8.5, width: 5.5, height: 7, class: 't-i32 solid' }),
    s('path', { d: 'M6 22.5h19M21.5 19l3.5 3.5-3.5 3.5' }),
  ],
  Chaîne: () => [text(16, 21, 13, '“ab”', 't-string')],
  Tableau: () => [
    s('path', { d: 'M9.5 7.5h-4v17h4M22.5 7.5h4v17h-4', class: 'thick' }),
    s('rect', { x: 9.5, y: 13.5, width: 3.5, height: 5, class: 'solid' }),
    s('rect', { x: 14.3, y: 13.5, width: 3.5, height: 5, class: 'solid' }),
    s('rect', { x: 19, y: 13.5, width: 3.5, height: 5, class: 'solid' }),
  ],
  // Un dictionnaire (0.56) : trois clés, chacune avec sa valeur.
  Dictionnaire: () => [
    s('rect', { x: 4.5, y: 6.5, width: 8, height: 5, class: 't-dict' }),
    s('rect', { x: 4.5, y: 13.5, width: 8, height: 5, class: 't-dict' }),
    s('rect', { x: 4.5, y: 20.5, width: 8, height: 5, class: 't-dict' }),
    s('path', { d: 'M14 9h5M14 16h5M14 23h5' }),
    s('rect', { x: 20.5, y: 6.5, width: 7, height: 5, class: 't-dict solid' }),
    s('rect', { x: 20.5, y: 13.5, width: 7, height: 5, class: 't-dict solid' }),
    s('rect', { x: 20.5, y: 20.5, width: 7, height: 5, class: 't-dict solid' }),
  ],
  // Un cluster entre ses accolades (0.38) : trois champs, de trois types.
  Cluster: () => [
    s('path', { d: 'M10.5 6.5c-3 0-3 2-3 4.5s0 5-2.5 5c2.5 0 2.5 2.5 2.5 5s0 4.5 3 4.5M21.5 6.5c3 0 3 2 3 4.5s0 5 2.5 5c-2.5 0-2.5 2.5-2.5 5s0 4.5-3 4.5', class: 't-cluster' }),
    s('rect', { x: 12.5, y: 9, width: 7, height: 3.6, class: 't-f64 solid' }),
    s('rect', { x: 12.5, y: 14.2, width: 7, height: 3.6, class: 't-string solid' }),
    s('rect', { x: 12.5, y: 19.4, width: 7, height: 3.6, class: 't-bool solid' }),
  ],
  // Une énumération (0.39) : la valeur choisie dans sa case à chevron, et les autres noms de la liste dessous.
  Énumération: () => [
    s('rect', { x: 4.5, y: 6.5, width: 23, height: 8.5, class: 't-enum' }),
    s('path', { d: 'M8 10.8h8.5', class: 't-enum thick' }),
    s('path', { d: 'M20.3 9.3l2.2 2.8 2.2-2.8', class: 't-enum' }),
    s('path', { d: 'M8 19.5h13M8 24.5h9.5' }),
  ],
  // Une classe (0.41) : un objet, losange plein à la couleur des objets, d'où part un fil à trait double vers une
  // méthode, f.
  Classe: () => [
    s('path', { d: 'M10 9.5l5.5 6.5-5.5 6.5-5.5-6.5z', class: 't-object solid' }),
    s('path', { d: 'M15.5 14.6h5M15.5 17.4h5', class: 't-object' }),
    s('rect', { x: 20.5, y: 9.5, width: 7, height: 13, rx: 1 }),
    text(24, 19.6, 9, 'ƒ'),
  ],
  // Une matrice entre ses crochets : l'identité, sa diagonale pleine.
  Algèbre: () => [
    s('path', { d: 'M9.5 6.5h-4v19h4M22.5 6.5h4v19h-4' }),
    s('rect', { x: 9.5, y: 10, width: 5, height: 5, class: 't-f64 solid' }),
    s('rect', { x: 17.5, y: 10, width: 5, height: 5, class: 't-f64' }),
    s('rect', { x: 9.5, y: 17, width: 5, height: 5, class: 't-f64' }),
    s('rect', { x: 17.5, y: 17, width: 5, height: 5, class: 't-f64 solid' }),
  ],
  // Une courbe de mesures sur ses axes, l'aire sous sa fin : dériver, intégrer, ajuster (0.26).
  Analyse: () => [
    s('path', { d: 'M16.5 10.6c3.4 0 4.6 6.4 7.5 6.4 1.6 0 2.4-1.6 3-2.6V26H16.5z', class: 't-f64 area' }),
    s('path', { d: 'M5.5 4.5V26.5H28.5' }),
    s('path', { d: 'M7.5 23.5c3.6 0 4.8-12.9 9-12.9 3.4 0 4.6 6.4 7.5 6.4 1.6 0 2.4-1.6 3-2.6', class: 't-f64' }),
  ],
  // Une sinusoïde et, sous elle, les raies de son spectre : générer, analyser, filtrer (0.27).
  Signal: () => [
    s('path', { d: 'M4 11c1.8-4.7 4.2-4.7 6 0s4.2 4.7 6 0 4.2-4.7 6 0 4.2 4.7 6 0', class: 't-f64' }),
    s('path', { d: 'M4.5 27.5H27.5' }),
    s('path', { d: 'M9.5 27.5v-3M16 27.5v-7.5M22.5 27.5v-4.5', class: 't-f64 thick' }),
  ],
  Console: () => [s('rect', { x: 4.5, y: 7.5, width: 23, height: 17 }), s('path', { d: 'M9 12.5l4 3.5-4 3.5M15.5 20h7' })],
  // Une fenêtre, sa barre de titre, et ce qu'on y règle : un cadran, deux lignes de réglages (format 47).
  IHM: () => [
    s('rect', { x: 3.5, y: 5.5, width: 25, height: 21, rx: 1.5 }),
    s('path', { d: 'M3.5 10.5h25' }),
    s('path', { d: 'M7.5 21.5a4.5 4.5 0 0 1 9 0M12 21.5l2.7-3.5', class: 't-f64' }),
    s('path', { d: 'M20 15.5h5M20 19.5h5', class: 't-bool' }),
  ],
  // Un écran sur son pied, une fenêtre et sa barre de titre, le pointeur de la souris : ce PC, ses fenêtres, le clavier
  // et la souris (0.48).
  Système: () => [
    s('rect', { x: 3.5, y: 4.5, width: 25, height: 18, rx: 1.5 }),
    s('path', { d: 'M16 22.5v4M11.5 26.5h9' }),
    s('rect', { x: 7, y: 8.5, width: 12.5, height: 9.5, class: 't-window' }),
    s('rect', { x: 7, y: 8.5, width: 12.5, height: 3, class: 't-window solid' }),
    s('path', { d: 'M20.5 12.5v9.5l2.3-2.2 1.7 3.6 1.8-.9-1.7-3.5h3.2z', class: 'solid' }),
  ],
  // Un composant et ses broches : une DLL et les fonctions qu'elle offre (0.49).
  Bibliothèques: () => [
    s('rect', { x: 7.5, y: 6.5, width: 17, height: 19, rx: 1.5 }),
    s('path', { d: 'M3.5 11h4M3.5 16h4M3.5 21h4M24.5 11h4M24.5 16h4M24.5 21h4' }),
    text(16, 19, 7, 'DLL'),
  ],
  // Une feuille au coin corné, et le nom du langage : les fonctions des fichiers libres du projet.
  'Fichiers C/C++': () => [
    s('path', { d: 'M7.5 4.5h11l6 6v17h-17z' }),
    s('path', { d: 'M18.5 4.5v6h6' }),
    text(16, 21.5, 8, 'C++'),
  ],
  // Une feuille au coin corné, et ses lignes de texte.
  Fichiers: () => [
    s('path', { d: 'M7.5 4.5h11l6 6v17h-17z' }),
    s('path', { d: 'M18.5 4.5v6h6' }),
    s('path', { d: 'M11 15.5h10M11 19.5h10M11 23.5h6', class: 't-string' }),
  ],
  // Un tableau dans son cadre : des montagnes et un soleil (0.50).
  Image: () => [
    s('rect', { x: 4.5, y: 6.5, width: 23, height: 19, rx: 1.5 }),
    s('path', { d: 'M4.5 22.5l7-7.5 5 5.5 3.5-3.5 7.5 7', class: 't-image' }),
    s('circle', { cx: 21, cy: 12, r: 2.5, class: 't-image solid' }),
  ],
  // Une caméra : son boîtier, son objectif, et la pellicule qui défile (0.51).
  Vidéo: () => [
    s('rect', { x: 3.5, y: 9.5, width: 17, height: 13, rx: 2 }),
    s('circle', { cx: 12, cy: 16, r: 3.5, class: 't-camera' }),
    s('path', { d: 'M20.5 13.5l7-3.5v12l-7-3.5', class: 't-video' }),
    s('circle', { cx: 12, cy: 16, r: 1.2, class: 't-camera solid' }),
  ],
  // Un haut-parleur et ses ondes (0.52).
  Son: () => [
    s('path', { d: 'M4.5 12.5h5l6.5-5.5v18l-6.5-5.5h-5z' }),
    s('path', { d: 'M20 12.5a5 5 0 0 1 0 7M23.5 9a10 10 0 0 1 0 14', class: 't-sound' }),
  ],
  // Le signe du Wi-Fi : trois ondes autour d'un point d'accès (0.53).
  'Wi-Fi': () => [
    s('path', { d: 'M12.5 20.5a5 5 0 0 1 7 0M9 17a10 10 0 0 1 14 0M5.5 13.5a15 15 0 0 1 21 0' }),
    s('circle', { cx: 16, cy: 24, r: 1.8, class: 't-f64 solid' }),
  ],
  // Une balise qui annonce tout autour d'elle : deux ondes autour d'un point (0.54).
  Bluetooth: () => [
    s('circle', { cx: 16, cy: 16, r: 6.5 }),
    s('circle', { cx: 16, cy: 16, r: 11.5, 'stroke-dasharray': '3.2 2.6' }),
    s('circle', { cx: 16, cy: 16, r: 2.2, class: 't-f64 solid' }),
  ],
  // Un appareil de mesure : son écran et sa trace, un bouton, des prises (0.30).
  Instruments: () => [
    s('rect', { x: 4.5, y: 7.5, width: 23, height: 17, rx: 1.5 }),
    s('rect', { x: 7.5, y: 10.5, width: 12, height: 8.5 }),
    s('path', { d: 'M9 16.5h2l1.5-3.5 2 5.5 1.5-2h3', class: 't-instrument_session' }),
    s('circle', { cx: 23.5, cy: 13.5, r: 2 }),
    s('path', { d: 'M21.5 21h0.5M25 21h0.5', class: 'thick' }),
  ],
  // Deux bouts, et ce qui va de l'un à l'autre dans les deux sens : port série, réseau, pipes (0.35).
  Liaisons: () => [
    s('rect', { x: 3.5, y: 11.5, width: 6.5, height: 9, class: 't-link solid' }),
    s('rect', { x: 22, y: 11.5, width: 6.5, height: 9, class: 't-link' }),
    s('path', { d: 'M12 13.5h7.5M17 11l2.5 2.5-2.5 2.5M20 18.5h-7.5M15 16l-2.5 2.5 2.5 2.5' }),
  ],
  // Le globe des adresses : requêtes HTTP et HTTPS, serveur de pages (0.36).
  Web: () => [
    s('circle', { cx: 16, cy: 16, r: 10.5 }),
    s('path', { d: 'M5.5 16h21M7.5 10.5h17M7.5 21.5h17' }),
    s('path', { d: 'M16 5.5c-5.5 5-5.5 16 0 21M16 5.5c5.5 5 5.5 16 0 21', class: 't-web_session' }),
  ],
  Temps: () => [s('circle', { cx: 16, cy: 17.5, r: 8.5 }), s('path', { d: 'M16 12.5v5l3.5 2.5M13.5 5.5h5M16 5.5v3.5' })],
  // Deux fils d'exécution qui se rejoignent devant un cadenas : verrous, files d'attente, arrêt (0.33).
  Synchronisation: () => [
    s('path', { d: 'M3.5 9.5h5.5l4.5 6.5M3.5 23.5h5.5l4.5-6.5' }),
    s('path', { d: 'M19.5 14.5v-3.2a3.5 3.5 0 0 1 7 0v3.2' }),
    s('rect', { x: 17, y: 14.5, width: 12, height: 10.5, rx: 1.5, class: 't-mutex solid' }),
  ],
  Erreurs: () => [s('path', { d: 'M16 6.5l11 18.5h-22z' }), s('path', { d: 'M16 13v6M16 21.6v0.4', class: 'thick' })],
  'Sous-VI': () => [
    s('rect', { x: 6.5, y: 8.5, width: 19, height: 16 }),
    s('rect', { x: 6.5, y: 8.5, width: 19, height: 5, class: 'solid' }),
    s('rect', { x: 3.5, y: 17, width: 3.5, height: 3.5, class: 't-f64 solid' }),
    s('rect', { x: 25, y: 17, width: 3.5, height: 3.5, class: 't-f64 solid' }),
  ],
  '': () => [text(16, 21.5, 15, '{ }')],     // famille d'une bibliothèque du projet
};

function familyIcon(name, size = 32) {
  return s('svg', { class: 'pose-icon', viewBox: '0 0 32 32', width: size, height: size, 'aria-hidden': 'true' }, (ICONS[name] || ICONS[''])());
}

function familiesOf(items) {
  const map = new Map();
  for (const it of items) {
    const name = it.family || it.group || 'Divers';
    if (!map.has(name)) map.set(name, { name, items: [] });
    map.get(name).items.push(it);
  }
  const rank = (name) => {
    const i = FAMILY_ORDER.indexOf(name);
    return i < 0 ? FAMILY_ORDER.length : i;
  };
  return [...map.values()].sort((a, b) => rank(a.name) - rank(b.name));
}

// Sous-groupes d'une famille, dans l'ordre où ils apparaissent ; ce qui n'en a pas vient en tête.
export function subgroups(items) {
  const out = [];
  for (const it of items) {
    const name = it.sub || '';
    let g = out.find((x) => x.name === name);
    if (!g) {
      g = { name, items: [] };
      if (name) out.push(g);
      else out.unshift(g);
    }
    g.items.push(it);
  }
  return out;
}

const normalize = (str) => String(str).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

// Recherche : le nom d'abord (début du nom, début d'un mot, ailleurs dans le nom), puis les mots-clés
// et la famille. Tous les mots saisis doivent s'y trouver.
function search(items, query) {
  const words = normalize(query).split(/\s+/).filter(Boolean);
  const found = [];
  for (const it of items) {
    const label = normalize(it.label);
    const rest = normalize((it.keywords || '') + ' ' + (it.family || '') + ' ' + (it.sub || ''));
    let score = 0;
    for (const w of words) {
      const at = label.indexOf(w);
      if (at === 0) score += 0;
      else if (at > 0 && /[\s'(«-]/.test(label[at - 1])) score += 1;
      else if (at > 0) score += 2;
      else if (rest.includes(w)) score += 4;
      else {
        score = -1;
        break;
      }
    }
    if (score >= 0) found.push({ it, score });
  }
  found.sort((a, b) => a.score - b.score);     // tri stable : à score égal, l'ordre du catalogue
  return found.map((f) => f.it);
}

// ---------------------------------------------------------------------------------------------
// Le menu
// ---------------------------------------------------------------------------------------------

// Largeur d'une plaque de famille, à une et à deux colonnes : les mêmes que dans la feuille de style
// (.pose-family et .pose-family.wide).
const PLATE_NARROW = 236;
const PLATE_WIDE = 520;

const MODE_ICONS = {
  tiles: 'M2 2h4v4H2zM8 2h4v4H8zM2 8h4v4H2zM8 8h4v4H8z',
  list: 'M2 3h10M2 7h10M2 11h10',
};

// items : le catalogue (voir catalog.js) ; onPick reçoit l'élément choisi.
// opts.title : ligne d'en-tête (« Remplacer … par ») ; opts.family : famille ouverte d'emblée.
export function showPose(x, y, items, onPick, opts = {}) {
  closeMenu();
  const families = familiesOf(items);
  let mode = readPref(PREF_MODE, 'tiles') === 'list' ? 'list' : 'tiles';
  const opened = new Set(readPref(PREF_OPEN, []));
  let family = null;        // famille dont la plaque est ouverte
  let zone = 'root';        // plaque où se trouve le repère du clavier : 'root' ou 'family'
  let cursor = null;        // élément repéré (.pose-target)
  let hoverTimer = 0;

  const input = h('input', {
    type: 'search', class: 'picker-input', placeholder: 'Rechercher un bloc', spellcheck: 'false', autocomplete: 'off',
    'aria-label': 'Rechercher un bloc',
  });
  const modeButton = (m, title) => h('button', {
    type: 'button', class: 'pose-mode', title, 'aria-label': title, dataset: { mode: m },
    onclick: () => setMode(m),
  }, s('svg', { viewBox: '0 0 14 14', width: 14, height: 14, 'aria-hidden': 'true' }, s('path', { d: MODE_ICONS[m] })));
  const modes = h('div', { class: 'pose-modes', role: 'group', 'aria-label': 'Présentation du menu' },
    modeButton('tiles', 'Familles en tuiles'), modeButton('list', 'Liste repliable'));
  const body = h('div', { class: 'pose-body' });
  const info = h('div', { class: 'pose-info', dataset: { hint: 'Flèches pour choisir, Entrée pour poser, Échap pour revenir.' } });
  const root = h('div', { class: 'pose-root' },
    opts.title ? h('div', { class: 'pose-title' }, opts.title) : null,
    h('div', { class: 'pose-bar' }, input, modes), body, info);
  const plate = h('div', { class: 'pose-family', hidden: true });
  const plateInfo = h('div', { class: 'pose-info', dataset: { hint: 'Entrée ou clic : pose le bloc à l\'endroit du clic droit.' } });
  const box = h('div', { class: 'menu pose', role: 'dialog', 'aria-label': opts.title || 'Poser un bloc' }, root, plate);

  const pick = (item) => {
    closeMenu();
    onPick(item);
  };

  // --- repère du clavier, partagé avec le survol ---------------------------------------------

  const targets = () => [...(zone === 'family' ? plate : body).querySelectorAll('.pose-target')];
  const describe = (el) => {
    const text = el?._item?.description || '';
    info.textContent = zone === 'root' ? text : '';
    plateInfo.textContent = zone === 'family' ? text : '';
  };
  const setCursor = (el, scroll = true) => {
    if (cursor === el) return;
    cursor?.classList.remove('active');
    cursor = el || null;
    cursor?.classList.add('active');
    if (cursor && scroll) cursor.scrollIntoView({ block: 'nearest' });
    describe(cursor);
  };

  // Déplacement dans une grille quelconque. De côté : la cible la plus proche dans la même rangée.
  // De haut en bas : la rangée la plus proche, et dans cette rangée la cible la mieux alignée.
  const step = (dx, dy) => {
    const list = targets();
    if (!list.length) return false;
    if (!cursor || !list.includes(cursor)) {
      setCursor(dy < 0 ? list[list.length - 1] : list[0]);
      return true;
    }
    const mid = (r) => [r.left + r.width / 2, r.top + r.height / 2];
    const c = cursor.getBoundingClientRect();
    const [cx, cy] = mid(c);
    const found = [];
    for (const el of list) {
      if (el === cursor) continue;
      const [x, y] = mid(el.getBoundingClientRect());
      const along = dx ? (x - cx) * dx : (y - cy) * dy;
      const across = dx ? Math.abs(y - cy) : Math.abs(x - cx);
      if (along < 4 || (dx && across > c.height / 2)) continue;
      found.push({ el, along, across });
    }
    if (!found.length) return false;
    const nearest = Math.min(...found.map((f) => f.along));
    const row = found.filter((f) => f.along <= nearest + (dx ? 0 : 6));
    row.sort((p, q) => p.across - q.across);
    setCursor(row[0].el);
    return true;
  };

  // --- éléments ----------------------------------------------------------------------------------

  const chip = (item) => h('span', { class: 'sym' + symClass(item) }, item.glyph ? scopeGlyph(item.glyph, 11) : (item.symbol || ''));
  const itemButton = (item, where, extra) => {
    const el = h('button', {
      type: 'button', class: 'pose-item pose-target', title: item.label,
      onclick: () => pick(item),
      onpointermove: () => {
        if (zone !== where) {
          zone = where;
          cursor?.classList.remove('active');
          cursor = null;
        }
        setCursor(el, false);
      },
    }, chip(item), h('span', { class: 'pose-name' }, item.label), extra || null);
    el._item = item;
    return el;
  };
  // Une famille de plus de quatre éléments se range sur deux colonnes, tous ses sous-groupes avec elle.
  const isWide = (fam) => fam.items.length > 4;
  const groupsOf = (fam, where) => subgroups(fam.items).map((g) => [
    g.name ? h('div', { class: 'pose-head' }, g.name) : null,
    h('div', { class: 'pose-items' + (isWide(fam) ? ' two' : '') }, g.items.map((it) => itemButton(it, where))),
  ]);

  // --- plaque d'une famille (présentation en tuiles) ---------------------------------------------

  // Où tient une plaque de cette largeur : à droite des tuiles, à gauche, ou par-dessus faute de place.
  const sideFor = (width) => {
    const r = box.getBoundingClientRect();
    return window.innerWidth - r.right - 8 >= width ? 'right' : r.left - 8 >= width ? 'left' : 'over';
  };
  // Le survol d'une tuile, et le repère du clavier, ne montrent la plaque que si elle tient à côté :
  // par-dessus, elle cacherait les tuiles que l'on est en train de parcourir.
  const opensBeside = (name) => {
    const fam = families.find((f) => f.name === name);
    return !!fam && sideFor(isWide(fam) ? PLATE_WIDE : PLATE_NARROW) !== 'over';
  };

  const layoutPlate = () => {
    plate.classList.remove('left', 'over');
    plate.style.top = '';
    plate.style.maxHeight = (window.innerHeight - 16) + 'px';
    const r = box.getBoundingClientRect();
    const side = sideFor(plate.offsetWidth);
    if (side !== 'right') plate.classList.add(side);
    // Alignée sur le haut du menu, remontée si elle dépasserait le bas de la fenêtre.
    const overflow = r.top + plate.offsetHeight - (window.innerHeight - 8);
    if (overflow > 0) plate.style.top = (-Math.min(overflow, r.top - 8)) + 'px';
  };

  const closeFamily = () => {
    clearTimeout(hoverTimer);   // le survol d'une tuile, encore en attente, rouvrirait la plaque qu'on vient de fermer
    if (!family) return;
    const tile = body.querySelector('.pose-tile.open');
    family = null;
    plate.hidden = true;
    plate.replaceChildren();
    tile?.classList.remove('open');
    zone = 'root';
    cursor = null;
    setCursor(tile || null);
  };

  // enter : le repère du clavier passe dans la plaque (clic ou Entrée) ; sinon il reste sur la tuile (survol, flèches).
  const openFamily = (name, enter) => {
    const fam = families.find((f) => f.name === name);
    if (!fam) return;
    if (family !== name) {
      family = name;
      for (const t of body.querySelectorAll('.pose-tile')) t.classList.toggle('open', t.dataset.family === name);
      plate.replaceChildren(
        h('div', { class: 'pose-fam-head' },
          h('button', { type: 'button', class: 'pose-back', title: 'Revenir aux familles (Échap)', 'aria-label': 'Revenir aux familles', onclick: closeFamily }, '‹'),
          familyIcon(name, 20), h('span', { class: 'pose-fam-name' }, name), h('span', { class: 'pose-count' }, String(fam.items.length))),
        h('div', { class: 'pose-fam-body' }, groupsOf(fam, 'family')),
        plateInfo);
      plate.classList.toggle('wide', isWide(fam));
      plate.hidden = false;
      layoutPlate();
    }
    if (enter) {
      zone = 'family';
      cursor?.classList.remove('active');
      cursor = null;
      setCursor(plate.querySelector('.pose-target'));
    }
  };

  // --- contenu de la plaque principale --------------------------------------------------------------

  const tile = (fam) => {
    const el = h('button', {
      type: 'button', class: 'pose-tile pose-target', dataset: { family: fam.name }, 'aria-haspopup': 'true',
      title: `${fam.name} : ${fam.items.length} ${fam.items.length > 1 ? 'éléments' : 'élément'}`,
      onclick: () => openFamily(fam.name, true),
      onpointerenter: () => {
        clearTimeout(hoverTimer);
        if (opensBeside(fam.name)) hoverTimer = setTimeout(() => openFamily(fam.name, false), 140);
      },
      onpointerleave: () => clearTimeout(hoverTimer),
    }, familyIcon(fam.name), h('span', { class: 'pose-tile-name' }, fam.name));
    return el;
  };

  const recents = () => {
    const byKey = new Map();
    for (const it of items) {
      const key = recentKey(it);
      if (key && !byKey.has(key)) byKey.set(key, it);
    }
    return readPref(PREF_RECENT, []).map((key) => byKey.get(key)).filter(Boolean).slice(0, RECENT_SHOWN);
  };

  const renderTiles = () => {
    const last = recents();
    put(body,
      last.length ? [h('div', { class: 'pose-head' }, 'Derniers posés'), h('div', { class: 'pose-items two' }, last.map((it) => itemButton(it, 'root')))] : null,
      h('div', { class: 'pose-tiles' }, families.map(tile)));
  };

  const renderList = () => {
    const last = recents();
    if (last.length) body.append(h('div', { class: 'pose-head' }, 'Derniers posés'), h('div', { class: 'pose-items two' }, last.map((it) => itemButton(it, 'root'))));
    for (const fam of families) {
      const open = opened.has(fam.name);
      const header = h('button', {
        type: 'button', class: 'pose-section pose-target', 'aria-expanded': String(open), dataset: { family: fam.name },
        onclick: () => toggleSection(fam.name),
      }, h('span', { class: 'twisty' }, open ? '▾' : '▸'), familyIcon(fam.name, 18), h('span', { class: 'pose-name' }, fam.name),
      h('span', { class: 'pose-count' }, String(fam.items.length)));
      body.append(header);
      if (open) body.append(h('div', { class: 'pose-section-body' }, groupsOf({ ...fam, items: fam.items }, 'root')));
    }
  };

  const renderResults = (query) => {
    const found = search(items, query).slice(0, 60);
    if (!found.length) {
      body.append(h('div', { class: 'picker-empty' }, 'Aucun bloc ne correspond.'));
      return;
    }
    body.append(h('div', { class: 'pose-results' }, found.map((it) => itemButton(it, 'root', h('span', { class: 'pose-of' }, it.family || '')))));
  };

  const render = () => {
    const query = input.value.trim();
    clearTimeout(hoverTimer);
    family = null;
    plate.hidden = true;
    plate.replaceChildren();
    zone = 'root';
    cursor = null;
    body.replaceChildren();
    box.classList.toggle('list', mode === 'list');
    box.classList.toggle('searching', !!query);
    for (const b of modes.children) b.setAttribute('aria-pressed', String(b.dataset.mode === mode));
    if (query) renderResults(query);
    else if (mode === 'list') renderList();
    else renderTiles();
    describe(null);
    if (query) setCursor(body.querySelector('.pose-target'));
    fit();
  };

  // Le contenu vient de changer de hauteur (résultats d'une recherche, autre présentation) : le menu
  // remonte s'il dépasserait le bas de la fenêtre.
  const fit = () => {
    if (!box.isConnected) return;
    const r = box.getBoundingClientRect();
    box.style.top = Math.max(4, Math.min(r.top, window.innerHeight - 8 - r.height)) + 'px';
  };

  function setMode(m) {
    mode = m;
    writePref(PREF_MODE, m);
    render();
    input.focus();
  }

  function toggleSection(name, want) {
    const open = want ?? !opened.has(name);
    if (open) opened.add(name);
    else opened.delete(name);
    writePref(PREF_OPEN, [...opened]);
    // La liste est redessinée : elle reste où elle en était, la section sous le pointeur.
    const top = body.scrollTop;
    render();
    body.scrollTop = top;
    const header = body.querySelector(`.pose-section[data-family="${CSS.escape(name)}"]`);
    setCursor(header, false);
    // Une section dépliée se montre en entier si elle le peut : la liste descend de ce qu'il faut, sans
    // jamais faire sortir son titre par le haut.
    const content = open ? header?.nextElementSibling : null;
    if (content?.classList.contains('pose-section-body')) {
      const need = content.offsetTop + content.offsetHeight - body.clientHeight;
      body.scrollTop = Math.min(header.offsetTop, Math.max(body.scrollTop, need));
    } else if (header) {
      header.scrollIntoView({ block: 'nearest' });
    }
  }

  // --- clavier -----------------------------------------------------------------------------------

  const activate = () => {
    if (!cursor) {
      const first = targets()[0];
      if (input.value.trim() && first?._item) pick(first._item);
      return;
    }
    if (cursor._item) pick(cursor._item);
    else if (cursor.classList.contains('pose-tile')) openFamily(cursor.dataset.family, true);
    else if (cursor.classList.contains('pose-section')) toggleSection(cursor.dataset.family);
  };

  // Les flèches gauche et droite ne servent au menu que si le champ est vide : sinon elles déplacent
  // le curseur dans le texte saisi.
  input.addEventListener('keydown', (e) => {
    const empty = !input.value;
    let done = true;
    if (e.key === 'ArrowDown') step(0, 1);
    else if (e.key === 'ArrowUp') step(0, -1);
    else if (e.key === 'Enter') activate();
    else if (e.key === 'ArrowRight' && empty) {
      if (cursor?.classList.contains('pose-section')) toggleSection(cursor.dataset.family, true);
      else if (!step(1, 0) && zone === 'root' && cursor?.classList.contains('pose-tile')) openFamily(cursor.dataset.family, true);
    } else if (e.key === 'ArrowLeft' && empty) {
      if (cursor?.classList.contains('pose-section')) toggleSection(cursor.dataset.family, false);
      else if (!step(-1, 0) && zone === 'family') closeFamily();
    } else if (e.key === 'Backspace' && empty && zone === 'family') closeFamily();
    else done = false;
    if (done) {
      e.preventDefault();
      // Le repère arrivé sur une tuile en montre la plaque, comme le ferait le survol.
      if (zone === 'root' && mode === 'tiles' && cursor?.classList.contains('pose-tile') && opensBeside(cursor.dataset.family)) openFamily(cursor.dataset.family, false);
      else if (zone === 'root' && mode === 'tiles' && family && !cursor?.classList.contains('pose-tile') && e.key !== 'Enter') {
        const keep = cursor;
        closeFamily();
        setCursor(keep);
      }
    }
  });
  input.addEventListener('input', render);

  // Échap revient d'un pas : la plaque d'une famille, puis le texte cherché, puis le menu.
  const onEscape = () => {
    if (family) {
      closeFamily();
      return true;
    }
    if (input.value) {
      input.value = '';
      render();
      return true;
    }
    return false;
  };

  // Le curseur de saisie reste dans le champ quoi que l'on clique dans le menu : on peut toujours taper.
  box.addEventListener('mousedown', (e) => {
    if (e.target !== input) e.preventDefault();
  });

  render();
  placeOverlay(box, x, y);
  // Si la plaque d'une grande famille ne tient ni à droite ni à gauche des tuiles alors que la fenêtre
  // est assez large pour les deux, le menu se décale vers la gauche de ce qu'il faut.
  const r = box.getBoundingClientRect();
  const need = PLATE_WIDE + 8;
  if (window.innerWidth - r.right < need && r.left < need && window.innerWidth >= r.width + need + 8) {
    box.style.left = (window.innerWidth - need - r.width) + 'px';
  }
  installOverlay(box, { onEscape });
  if (opts.family && mode === 'tiles') openFamily(opts.family, true);
  else if (opts.family) {
    toggleSection(opts.family, true);
  }
  input.focus();
}
