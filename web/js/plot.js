// plot.js — ce qu'un graphe calcule, sans navigateur (0.60) : ce qu'un type permet de tracer, les courbes d'une valeur,
// les échelles et leurs graduations, l'allègement d'une longue courbe, le point le plus proche du pointeur, la trace
// d'un graphe déroulant. Le dessin est dans graph.js.
//
// Trois graphes, comme dans LabVIEW :
//   « chart »  le graphe déroulant : un nombre, dont chaque écriture ajoute un point ;
//   « graph »  le graphe : un tableau (une courbe), un tableau à deux dimensions ou une matrice (une courbe par ligne),
//              un signal ou un tableau de signaux, un tableau de complexes (sa partie réelle et sa partie imaginaire) ;
//   « xy »     le graphe XY : un tableau de complexes (réel en X, imaginaire en Y), des abscisses et des ordonnées
//              (un cluster de deux tableaux), des points (un tableau de clusters de deux nombres), ou un tableau à deux
//              dimensions dont la première ligne donne les abscisses.
//
// Une courbe : { name, x, y, x0, dx }. y est un Float64Array ; x aussi, ou null quand les abscisses sont régulières :
// x0 + i·dx. Une valeur qui n'est pas finie coupe la courbe.

import { splitType, isIntBase, isFloatBase, isCluster, isDict } from './types.js';

const isNum = (base) => isIntBase(base) || isFloatBase(base);

// Les couleurs des courbes, dans cet ordre, jamais recyclées : au-delà de la huitième, une courbe est grise.
export const COLORS = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647'];
// Les mêmes teintes dans le même ordre, au pas qu'il leur faut sur le fond sombre d'un graphe (le thème sombre de
// l'éditeur) : une courbe garde sa teinte d'un thème à l'autre.
export const COLORS_DARK = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263'];
export const GREY = '#8a94a0';
export const colorOf = (k, dark = false) => (k < COLORS.length ? (dark ? COLORS_DARK : COLORS)[k] : GREY);
// Les marques des points, une par courbe : la couleur n'est pas seule à les distinguer.
export const MARKS = ['circle', 'square', 'triangle', 'diamond', 'down', 'cross', 'plus', 'bar'];

// ------------------------------------------------------------------------------------------------------------------
// Ce qu'un type permet de tracer
// ------------------------------------------------------------------------------------------------------------------

// Ce qu'un cluster donne à tracer, d'après ses champs (fields : nom du type -> ses champs) :
//   un signal : un seul tableau de nombres, et un pas (un nombre nommé « dt », « dx » ou « pas ») ; son origine, s'il
//               en a une, est un nombre nommé « t0 », « x0 » ou « origine » ;
//   des abscisses et des ordonnées : deux champs, deux tableaux de nombres ;
//   un point : deux champs, deux nombres.
export function shapeOf(base, fields) {
  const list = fields(base) || [];
  const kind = (f) => {
    const s = splitType(f.type);
    return !isNum(s.base) ? '' : s.rank === 1 ? 'array' : s.rank === 0 ? 'number' : '';
  };
  const arrays = list.filter((f) => kind(f) === 'array');
  const numbers = list.filter((f) => kind(f) === 'number');
  const named = (re) => numbers.find((f) => re.test(String(f.name).trim()));
  const step = named(/^(dt|dx|pas)$/i);
  if (arrays.length === 1 && step) return { kind: 'signal', y: arrays[0].id, dt: step.id, t0: named(/^(t0|x0|origine)$/i)?.id || null };
  if (list.length === 2 && arrays.length === 2) return { kind: 'xy', x: arrays[0].id, y: arrays[1].id };
  if (list.length === 2 && numbers.length === 2) return { kind: 'point', x: numbers[0].id, y: numbers[1].id };
  return null;
}

// Les graphes qui conviennent à un type, celui d'office en premier ; aucun s'il ne se trace pas.
export function plotStyles(type, fields) {
  if (!type || isDict(type)) return [];
  const { base, rank } = splitType(type);
  if (isNum(base)) return rank === 0 ? ['chart'] : rank === 1 ? ['graph'] : rank === 2 ? ['graph', 'xy'] : [];
  if (base === 'mat') return rank === 0 ? ['graph', 'xy'] : [];
  if (base === 'c64') return rank === 1 ? ['xy', 'graph'] : rank === 2 ? ['xy'] : [];
  if (!isCluster(type) || !fields) return [];
  const shape = shapeOf(base, fields);
  if (!shape) return [];
  if (shape.kind === 'signal') return rank <= 1 ? ['graph'] : [];
  if (shape.kind === 'xy') return rank <= 1 ? ['xy'] : [];
  return rank === 1 ? ['xy'] : [];
}

// Un signal ? (Son graphe a ses abscisses : ni origine ni pas à régler.)
export function isSignal(type, fields) {
  const { base } = splitType(type);
  return !!fields && isCluster(type) && !isDict(type) && shapeOf(base, fields)?.kind === 'signal';
}

// ------------------------------------------------------------------------------------------------------------------
// Les courbes d'une valeur
// ------------------------------------------------------------------------------------------------------------------

const numbers = (a) => {
  const list = Array.isArray(a) ? a : [];
  const out = new Float64Array(list.length);
  for (let i = 0; i < list.length; i++) out[i] = list[i] === null || list[i] === undefined ? NaN : Number(list[i]);
  return out;
};
const finiteOr = (v, fallback) => (Number.isFinite(Number(v)) ? Number(v) : fallback);
const stepOr = (v) => (Number.isFinite(Number(v)) && Number(v) !== 0 ? Number(v) : 1);

// Les courbes que la valeur d'un type donne à un graphe de ce style. opts : { name (celui de la variable), x0, dx (les
// abscisses d'un tableau, 0 et 1 d'office) }.
export function seriesOf(style, type, value, fields, opts = {}) {
  const { base, rank } = splitType(type);
  const name = opts.name || '';
  const many = (label, k) => (name ? `${name}, ${label} ${k}` : `${label} ${k}`);
  const regular = (y, label) => ({ name: label, x: null, y, x0: finiteOr(opts.x0, 0), dx: stepOr(opts.dx) });
  const rows = Array.isArray(value) ? value : [];
  const out = [];
  if (style === 'graph') {
    if (isNum(base) && rank === 1) return [regular(numbers(value), name)];
    if ((isNum(base) && rank === 2) || (base === 'mat' && rank === 0)) return rows.map((row, k) => regular(numbers(row), many('ligne', k)));
    if (base === 'c64' && rank === 1) {
      return [regular(Float64Array.from(rows, (z) => Number(z?.[0])), name ? `${name}, réel` : 'réel'),
        regular(Float64Array.from(rows, (z) => Number(z?.[1])), name ? `${name}, imaginaire` : 'imaginaire')];
    }
    const shape = isCluster(type) && !isDict(type) ? shapeOf(base, fields) : null;
    if (shape?.kind === 'signal') {
      const one = (s, label) => ({ name: label, x: null, y: numbers(s?.[shape.y]), x0: shape.t0 ? finiteOr(s?.[shape.t0], 0) : 0, dx: stepOr(s?.[shape.dt]) });
      if (rank === 0) return [one(value && typeof value === 'object' ? value : {}, name)];
      if (rank === 1) return rows.map((s, k) => one(s, many('signal', k)));
    }
    return out;
  }
  if (style !== 'xy') return out;
  const pair = (xs, ys, label) => {
    const n = Math.min(xs.length, ys.length);
    return { name: label, x: xs.subarray(0, n), y: ys.subarray(0, n), x0: 0, dx: 1 };
  };
  const complex = (list, label) => pair(Float64Array.from(list, (z) => Number(z?.[0])), Float64Array.from(list, (z) => Number(z?.[1])), label);
  if (base === 'c64' && rank === 1) return [complex(rows, name)];
  if (base === 'c64' && rank === 2) return rows.map((row, k) => complex(Array.isArray(row) ? row : [], many('ligne', k)));
  if ((isNum(base) && rank === 2) || (base === 'mat' && rank === 0)) {
    // La première ligne donne les abscisses de toutes les autres.
    const xs = numbers(rows[0]);
    return rows.slice(1).map((row, k) => pair(xs, numbers(row), many('ligne', k + 1)));
  }
  const shape = isCluster(type) && !isDict(type) ? shapeOf(base, fields) : null;
  if (shape?.kind === 'xy') {
    const one = (c, label) => pair(numbers(c?.[shape.x]), numbers(c?.[shape.y]), label);
    if (rank === 0) return [one(value && typeof value === 'object' ? value : {}, name)];
    if (rank === 1) return rows.map((c, k) => one(c, many('courbe', k)));
  }
  if (shape?.kind === 'point' && rank === 1) {
    return [pair(Float64Array.from(rows, (p) => Number(p?.[shape.x])), Float64Array.from(rows, (p) => Number(p?.[shape.y])), name)];
  }
  return out;
}

// L'abscisse du point i d'une courbe.
export const xAt = (s, i) => (s.x ? s.x[i] : s.x0 + i * s.dx);

// ------------------------------------------------------------------------------------------------------------------
// Échelles
// ------------------------------------------------------------------------------------------------------------------

// L'étendue des courbes : { xMin, xMax, yMin, yMax }, sans ce qui n'est pas fini ; null s'il n'y a aucun point.
export function extent(series) {
  let xMin = Infinity;
  let xMax = -Infinity;
  let yMin = Infinity;
  let yMax = -Infinity;
  for (const s of series) {
    for (let i = 0; i < s.y.length; i++) {
      const y = s.y[i];
      const x = xAt(s, i);
      if (!Number.isFinite(y) || !Number.isFinite(x)) continue;
      if (x < xMin) xMin = x;
      if (x > xMax) xMax = x;
      if (y < yMin) yMin = y;
      if (y > yMax) yMax = y;
    }
  }
  return xMin > xMax ? null : { xMin, xMax, yMin, yMax };
}

// Le pas « rond » (1, 2 ou 5 fois une puissance de dix) qui donne à peu près « count » graduations sur une étendue.
export function niceStep(span, count) {
  if (!(span > 0) || !Number.isFinite(span)) return 1;
  const raw = span / Math.max(1, count);
  const e = Math.floor(Math.log10(raw));
  const r = raw / Number(`1e${e}`);
  // Écrit en décimal, puis lu : le nombre le plus proche de 0,0001, et non un produit qui s'en écarte d'un cheveu.
  return r <= 1 ? Number(`1e${e}`) : r <= 2 ? Number(`2e${e}`) : r <= 5 ? Number(`5e${e}`) : Number(`1e${e + 1}`);
}

// Un multiple d'un pas rond, débarrassé de l'erreur d'arrondi du produit (0.6000000000000001).
const tidy = (v) => Number(v.toPrecision(12));

// Les graduations d'un axe de min à max : { step, ticks }. Le pas est rond, d'après le nombre de graduations voulu ; ou
// celui qu'on donne (un repère orthonormé a le même sur ses deux axes).
export function ticksOf(min, max, count, step = niceStep(max - min, count)) {
  const first = Math.ceil(min / step - 1e-9);
  const ticks = [];
  for (let k = first; k * step <= max + step * 1e-9 && ticks.length < 200; k++) ticks.push(k === 0 ? 0 : tidy(k * step));
  return { step, ticks };
}

// Une étendue élargie à des bornes rondes, pour un axe automatique ; une étendue nulle s'ouvre autour de sa valeur.
export function niceRange(min, max, count) {
  if (!(max > min)) {
    const pad = min === 0 || !Number.isFinite(min) ? 1 : Math.abs(min) * 0.1;
    const mid = Number.isFinite(min) ? min : 0;
    return niceRange(mid - pad, mid + pad, count);
  }
  const step = niceStep(max - min, count);
  return [tidy(Math.floor(min / step + 1e-9) * step), tidy(Math.ceil(max / step - 1e-9) * step)];
}

// Le texte d'une graduation, d'après le pas de son axe et sa plus grande valeur : les mêmes décimales, le même exposant
// pour toutes.
export function tickText(v, step, top) {
  if (!Number.isFinite(v)) return '';
  const big = Math.max(Math.abs(top), step);
  if (big >= 1e6 || big < 1e-3) {
    const e = Math.floor(Math.log10(big) + 1e-9);
    const scale = Number(`1e${e}`);
    const d = Math.max(0, Math.min(6, -Math.floor(Math.log10(step / scale) + 1e-9)));
    return v === 0 ? '0' : `${(v / scale).toFixed(d)}e${e}`;
  }
  const d = Math.max(0, Math.min(8, -Math.floor(Math.log10(step) + 1e-9)));
  return v.toFixed(d);
}

// Une valeur lue sous le pointeur : six chiffres significatifs.
export function readText(v) {
  if (Number.isNaN(v)) return 'NaN';
  if (!Number.isFinite(v)) return v > 0 ? '+∞' : '−∞';
  if (v === 0) return '0';
  const a = Math.abs(v);
  return a >= 1e6 || a < 1e-4 ? v.toExponential(4).replace(/\.?0+e/, 'e') : String(Number(v.toPrecision(6)));
}

// ------------------------------------------------------------------------------------------------------------------
// Alléger une longue courbe
// ------------------------------------------------------------------------------------------------------------------

// Les points d'indice from à to (exclu) d'une courbe aux abscisses croissantes, ramenés à « cols » colonnes entre les
// abscisses xa et xb : pour chaque colonne qui a des points, son premier, son plus bas, son plus haut et son dernier.
// Rend [{ col, first, lo, hi, last, gap }], gap disant qu'une valeur non finie, ou une colonne vide de valeurs finies,
// la sépare de la précédente.
export function thin(s, from, to, xa, xb, cols) {
  const out = [];
  const scale = cols / (xb - xa);
  let cur = null;
  let broken = true;
  for (let i = from; i < to; i++) {
    const y = s.y[i];
    const x = xAt(s, i);
    if (!Number.isFinite(y) || !Number.isFinite(x)) {
      broken = true;
      continue;
    }
    const col = Math.min(cols - 1, Math.max(0, Math.floor((x - xa) * scale)));
    if (cur && cur.col === col && !broken) {
      if (y < cur.lo) cur.lo = y;
      if (y > cur.hi) cur.hi = y;
      cur.last = y;
      continue;
    }
    cur = { col, first: y, lo: y, hi: y, last: y, gap: broken };
    broken = false;
    out.push(cur);
  }
  return out;
}

// Les indices [from, to[ des points d'une courbe aux abscisses croissantes qui tombent entre xa et xb, avec un voisin de
// chaque côté pour que la courbe entre et sorte du cadre.
export function span(s, xa, xb) {
  const n = s.y.length;
  if (!n) return [0, 0];
  if (!s.x) {
    const a = Math.floor((Math.min(xa, xb) - s.x0) / s.dx);
    const b = Math.ceil((Math.max(xa, xb) - s.x0) / s.dx);
    const lo = Math.min(a, b);
    const hi = Math.max(a, b);
    return [Math.min(n, Math.max(0, lo - 1)), Math.max(0, Math.min(n, hi + 2))];
  }
  let lo = 0;
  let hi = n;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (s.x[mid] < xa) lo = mid + 1;
    else hi = mid;
  }
  const from = Math.max(0, lo - 1);
  hi = n;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (s.x[mid] <= xb) lo = mid + 1;
    else hi = mid;
  }
  return [from, Math.min(n, lo + 1)];
}

// ------------------------------------------------------------------------------------------------------------------
// Sous le pointeur
// ------------------------------------------------------------------------------------------------------------------

// L'indice du point d'une courbe aux abscisses croissantes le plus proche de l'abscisse x ; -1 si elle est vide.
export function nearestIndex(s, x) {
  const n = s.y.length;
  if (!n) return -1;
  if (!s.x) return Math.min(n - 1, Math.max(0, Math.round((x - s.x0) / s.dx)));
  let lo = 0;
  let hi = n - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (s.x[mid] < x) lo = mid + 1;
    else hi = mid;
  }
  return lo > 0 && Math.abs(s.x[lo - 1] - x) <= Math.abs(s.x[lo] - x) ? lo - 1 : lo;
}

// Le point le plus proche du pointeur sur un graphe XY : { series, index, d2 } (d2 : le carré de sa distance, en pixels),
// ou null. px et py donnent la place d'un point à l'écran.
export function nearestPoint(series, px, py, mx, my) {
  let best = null;
  for (let k = 0; k < series.length; k++) {
    const s = series[k];
    for (let i = 0; i < s.y.length; i++) {
      const x = xAt(s, i);
      const y = s.y[i];
      if (!Number.isFinite(x) || !Number.isFinite(y)) continue;
      const dx = px(x) - mx;
      const dy = py(y) - my;
      const d2 = dx * dx + dy * dy;
      if (!best || d2 < best.d2) best = { series: k, index: i, d2 };
    }
  }
  return best;
}

// ------------------------------------------------------------------------------------------------------------------
// La trace d'un graphe déroulant
// ------------------------------------------------------------------------------------------------------------------

// Ce qu'un indicateur a reçu, écriture après écriture : son numéro (n, depuis le dernier effacement), son instant (t, en
// secondes, cumulé d'une exécution à la suivante) et sa valeur (v).
export function newTrail() {
  return { n: [], t: [], v: [], count: 0, seen: 0, tBase: 0 };
}

// Une exécution commence : ses écritures se numérotent de zéro, son temps repart d'où la précédente s'est arrêtée.
export function startTrail(trail) {
  trail.seen = 0;
  const last = trail.t.length ? trail.t[trail.t.length - 1] : 0;
  trail.tBase = Number.isFinite(last) ? last : trail.tBase;
}

// Le diagramme l'a effacée (une méthode, format 52 des VI) : at, le rang de sa prochaine écriture dans l'exécution ; t, l'instant.
// Elle repart de rien, ses numéros et son temps aussi.
export function wipeTrail(trail, at, t) {
  Object.assign(trail, { n: [], t: [], v: [], count: 0, seen: at, tBase: -t });
}

// Ce que le programme rend de la trace : p = [instant, valeur, instant, valeur…], « at » le rang de la première dans
// l'exécution. Ce qu'on a déjà est passé (le dernier état est relu entier) ; ce qui a échappé laisse une coupure. On
// garde les « limit » dernières écritures. Rend le nombre de points ajoutés.
export function feedTrail(trail, at, p, limit) {
  const pairs = Math.floor((Array.isArray(p) ? p.length : 0) / 2);
  let skip = 0;
  if (at < trail.seen) skip = trail.seen - at;
  else if (at > trail.seen) {
    trail.count += at - trail.seen;
    if (trail.v.length) {
      trail.n.push(trail.count - 1);
      trail.t.push(trail.t[trail.t.length - 1]);   // l'instant du point d'avant : le temps reste croissant
      trail.v.push(NaN);
    }
  }
  let added = 0;
  for (let k = skip; k < pairs; k++) {
    trail.n.push(trail.count++);
    trail.t.push(trail.tBase + Number(p[2 * k]));
    trail.v.push(p[2 * k + 1] === null ? NaN : Number(p[2 * k + 1]));
    added++;
  }
  trail.seen = Math.max(trail.seen, at + pairs);
  const extra = trail.v.length - Math.max(1, limit);
  if (extra > 0) {
    trail.n.splice(0, extra);
    trail.t.splice(0, extra);
    trail.v.splice(0, extra);
  }
  return added;
}

// La courbe d'une trace : ses « length » derniers points, en numéros (mode « index ») ou en secondes (« time »).
export function trailSeries(trail, name, mode, length) {
  const total = trail ? trail.v.length : 0;
  const from = Math.max(0, total - Math.max(1, length));
  const xs = trail ? (mode === 'time' ? trail.t : trail.n) : [];
  return { name, x: Float64Array.from(xs.slice(from)), y: Float64Array.from(trail ? trail.v.slice(from) : []), x0: 0, dx: 1 };
}

// ------------------------------------------------------------------------------------------------------------------
// Les valeurs en texte
// ------------------------------------------------------------------------------------------------------------------

// Les courbes en colonnes séparées par des tabulations, pour un tableur : une colonne d'abscisses commune quand elles
// ont toutes les mêmes, sinon une par courbe.
export function tableText(series, xName = 'x') {
  if (!series.length) return '';
  const num = (v) => (Number.isFinite(v) ? String(v) : '');
  const same = series.every((s) => s.y.length === series[0].y.length && !s.x && !series[0].x && s.x0 === series[0].x0 && s.dx === series[0].dx);
  const rows = Math.max(...series.map((s) => s.y.length));
  const names = series.map((s, k) => s.name || `courbe ${k + 1}`);
  const lines = [same ? [xName, ...names].join('\t') : series.map((s, k) => `${xName}\t${names[k]}`).join('\t')];
  for (let i = 0; i < rows; i++) {
    if (same) lines.push([num(xAt(series[0], i)), ...series.map((s) => num(s.y[i]))].join('\t'));
    else lines.push(series.map((s) => (i < s.y.length ? `${num(xAt(s, i))}\t${num(s.y[i])}` : '\t')).join('\t'));
  }
  return lines.join('\n') + '\n';
}
