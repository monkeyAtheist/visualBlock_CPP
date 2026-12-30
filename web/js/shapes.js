// shapes.js — les dessins tout faits d'une IHM : des chiffres à sept segments, le cadran d'une horloge.
//
// Des points, des angles et des textes, calculés : elements.js les dessine. Rien ici ne touche à la page, et
// tests/editeur.test.mjs l'essaie sous Node. Comme elements.js, il fait partie de la page d'un programme à IHM : il
// n'importe rien. La fenêtre de bureau a les mêmes mesures et fait les mêmes calculs (resources/desktop_transport.cpp,
// « Les chiffres à sept segments », « Une horloge ») : qui change l'un change l'autre, et
// tests/test_vue_bureau_indicateurs.py les compare.

// --- Les chiffres à sept segments ---------------------------------------------------------------------------------------

// Une case, dans ses mesures à elle : dix de large, dix-huit de haut. Ses segments, chacun par ses coins : a, en haut ; b et
// c, à droite ; d, en bas ; e et f, à gauche ; g, au milieu. D'une case à la suivante il y a onze et demi : le point décimal
// y tient, sans déplacer les chiffres.
export const SEGMENTS = {
  a: [[1.6, 0], [8.4, 0], [7, 1.7], [3, 1.7]],
  b: [[8.8, 0.4], [8.8, 8.4], [8, 8.9], [7.1, 8], [7.1, 2.1]],
  c: [[8.8, 9.6], [8.8, 17.6], [7.1, 15.9], [7.1, 10], [8, 9.1]],
  d: [[1.6, 18], [3, 16.3], [7, 16.3], [8.4, 18]],
  e: [[1.2, 9.6], [2, 9.1], [2.9, 10], [2.9, 15.9], [1.2, 17.6]],
  f: [[1.2, 0.4], [2.9, 2.1], [2.9, 8], [2, 8.9], [1.2, 8.4]],
  g: [[2.4, 9], [3.2, 8.15], [6.8, 8.15], [7.6, 9], [6.8, 9.85], [3.2, 9.85]],
};
export const CELL = { step: 11.5, high: 18, colon: 5, lean: 0.0875, dot: [10.35, 17.05], dotR: 0.95, colons: [[2.5, 5.6], [2.5, 12.4]], colonR: 1.05 };

// Ce qu'allume chaque signe : les chiffres, ceux de l'hexadécimal — « b » et « d » minuscules, pour ne pas les prendre pour
// 8 et 0 —, et le signe moins. Le « 0x » de l'hexadécimal, le « 0b » du binaire et ses « _ » n'ont pas de case.
const LIT = {
  0: 'abcdef', 1: 'bc', 2: 'abdeg', 3: 'abcdg', 4: 'bcfg', 5: 'acdfg', 6: 'acdefg', 7: 'abc', 8: 'abcdefg', 9: 'abcdfg',
  A: 'abcefg', B: 'cdefg', C: 'adef', D: 'bcdeg', E: 'adefg', F: 'aefg', '-': 'g',
};

// Un nombre écrit, en cases : [{ lit : ses segments allumés, dot : son point }], ou { colon: true }, les deux points d'une
// heure. Le point décimal va à la case du chiffre qu'il suit. places : le nombre de cases, de 1 à 16 ; absent, autant qu'il
// en faut. Un nombre plus court se range à droite, derrière des cases éteintes — ou des zéros (zeros), le signe restant
// devant ; un nombre plus long, ou ce qui n'en est pas un (NaN, l'infini), ne se devine pas : un tiret dans chaque case. Des
// tirets et des deux-points se montrent tels quels : l'heure qu'on n'a pas.
export function cellsOf(text, places = 0, zeros = false) {
  const said = String(text ?? '').replace(/^([-−]?)0[xb]/i, '$1').replace(/−/g, '-').replace(/_/g, '').toUpperCase();
  const known = /^-[-:]*$/.test(said) || (/^-?[0-9A-F.:]*(E[+-]?\d+)?$/.test(said) && /[0-9A-F]/.test(said));
  const cells = [];
  for (const c of known ? said : '---') {
    const last = cells[cells.length - 1];
    if (c === '.') {
      if (last && !last.dot && !last.colon) last.dot = true;
      else cells.push({ lit: '', dot: true });
    } else if (c === ':') cells.push({ colon: true });
    else if (c in LIT) cells.push({ lit: LIT[c], dot: false });
  }
  const n = Number.isInteger(places) && places >= 1 && places <= 16 ? places : 0;
  if (!n) return cells;
  if (!known || cells.length > n) return Array.from({ length: n }, () => ({ lit: 'g', dot: false }));
  const signed = zeros && said.startsWith('-');
  const lead = Array.from({ length: n - cells.length }, () => ({ lit: zeros ? LIT[0] : '', dot: false }));
  return signed ? [cells[0], ...lead, ...cells.slice(1)] : [...lead, ...cells];
}

// La largeur de ces cases, dans leurs mesures : penchées, elles débordent à gauche de ce que la hauteur les penche.
export const cellsWidth = (cells) => cells.reduce((sum, c) => sum + (c.colon ? CELL.colon : CELL.step), 0) + CELL.high * CELL.lean;

// L'unité d'un afficheur, à droite de ses chiffres : la taille de ses lettres, ce qui l'en sépare, et la place qu'on lui
// laisse, comptée d'après leur nombre.
export const UNIT = { size: 6.6, gap: 1.2, letter: 0.62 };
export const unitRoom = (unit) => (unit ? UNIT.gap + UNIT.size * UNIT.letter * [...unit].length : 0);

// --- Une horloge ----------------------------------------------------------------------------------------------------------

// Son cadran, autour de son centre : le rayon du cercle ; un trait par heure, plus long et plus épais toutes les trois
// heures ; ses aiguilles, d'un peu derrière le centre à leur pointe, et leur épaisseur. Avec les chiffres, les traits se
// retirent vers le bord.
export const DIAL_FACE = { r: 47, edge: 2, tick: { from: 42.5, to: 37.5, wide: 1.5 }, quarter: { from: 42.5, to: 33.5, wide: 3 },
  slim: { from: 43, to: 40.5, wide: 1.5 }, slimQuarter: { from: 43, to: 40.5, wide: 3 }, numeral: 34, letters: 9.5,
  hour: { from: -5, to: 22, wide: 4.4 }, minute: { from: -6, to: 34, wide: 3 }, second: { from: -9, to: 37, wide: 1.4 }, hub: 3 };

// Le dessin entier d'une horloge selon ce qu'elle montre (« dial ») — des aiguilles, l'heure en chiffres (« digits ») ou en
// sept segments (« seven ») —, avec ses secondes ou non, avec la date dessous ou non : sa largeur et sa hauteur ; le centre
// de son cadran, ou l'heure écrite, sa ligne de base et la taille de ses lettres ; de même, la date. La place de ce qui
// s'écrit est comptée large : une police aux lettres larges y tient aussi.
export function clockFrame(dial, seconds = true, date = false) {
  if (dial === 'digits') return { w: seconds || date ? 94 : 60, h: date ? 29 : 20, timeY: 16.4, timeSize: 18, dateY: 26.6, dateSize: 5.8 };
  if (dial === 'seven') return { w: cellsWidth(cellsOf(seconds || date ? '00:00:00' : '00:00')), h: date ? 26 : CELL.high, dateY: 24.4, dateSize: 5 };
  return { w: 100, h: date ? 110 : 100, cx: 50, cy: 50, dateY: 107.5, dateSize: 6.4 };
}

const DAYS = ['dimanche', 'lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi'];
const MONTHS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
const two = (n) => String(n).padStart(2, '0');

// L'heure de ce poste à cet instant, donné en secondes depuis 1970 (« Horodatage ») : { hour, minute, second : l'angle de
// chaque aiguille, en degrés, 0 vers le haut ; time : « 14:32:07 », ou « 14:32 » sans les secondes ; date : « mercredi
// 30 décembre 2026 » }. Rien pour ce qui n'est pas un instant : zéro, ce que vaut une variable que rien n'a encore écrite ;
// un nombre qui n'est pas fini, ou hors du calendrier.
export function clockOf(seconds, withSeconds = true) {
  const n = Number(seconds);
  const at = new Date(Math.floor(n) * 1000);
  const year = at.getFullYear();
  if (!n || !Number.isFinite(n) || !(year >= 1 && year <= 9999)) return null;
  const [hh, mm, ss] = [at.getHours(), at.getMinutes(), at.getSeconds()];
  return {
    hour: ((hh % 12) + mm / 60) * 30,
    minute: (mm + ss / 60) * 6,
    second: ss * 6,
    time: `${two(hh)}:${two(mm)}` + (withSeconds ? `:${two(ss)}` : ''),
    date: `${DAYS[at.getDay()]} ${at.getDate() === 1 ? '1er' : at.getDate()} ${MONTHS[at.getMonth()]} ${year}`,
  };
}
