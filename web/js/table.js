// table.js — le tableur d'une feuille : une valeur faite de plusieurs, montrée en lignes et en colonnes, une par case.
//
// Il montre ce que les diagrammes produisent déjà (tableKind) : un tableau de clusters, une ligne par élément et une
// colonne par champ ; un tableau de valeurs simples, une seule colonne ; un tableau à deux dimensions, une matrice ; un
// dictionnaire, sa clé d'abord. Une commande y règle les cases, y ajoute, y déplace et y retire des lignes ; un indicateur
// les montre, et l'on y choisit des cases pour les copier. Il n'a ni formule, ni tri, ni format à lui : une case vaut ce
// que vaut l'élément du tableau, et rien n'est écrit que le diagramme ne lise.
//
// Deux parties. La première ne touche pas à la page : ce que sont les colonnes et les lignes d'une valeur, la même valeur
// une case ou une ligne changées, ce qui se copie et ce qui se colle — tests/editeur.test.mjs l'essaie sous Node. La
// seconde la dessine (createTable), et ne dessine que ce qu'on en voit : dix mille lignes n'en coûtent qu'une vingtaine.
// Une valeur n'est jamais changée en place : chaque réglage en rend une neuve.
//
// Comme elements.js, il fait partie de la page d'un programme à IHM : il n'importe rien du reste de l'éditeur.

import { h, clamp } from './util.js';
import {
  splitType, makeType, isCluster, isDict, isMatrix, isEnum, enumValues, isIntBase, isFloatBase, isEditable, valueText, valueHint, parseValue, defaultValue,
  sortedEntries, clusterDefault, onPanel, clampInt,
} from './types.js';

// ------------------------------------------------------------------------------------------------------------------
// Ce qu'il montre : des colonnes, des lignes
// ------------------------------------------------------------------------------------------------------------------

// Comment les valeurs d'un type se rangent en lignes : « records », un tableau de clusters, un champ par colonne ;
// « list », un tableau de valeurs simples, une seule colonne ; « grid », un tableau à deux dimensions ou une matrice, une
// rangée par ligne ; « dict », un dictionnaire, une clé par ligne. '' : ce type n'a pas de tableur.
export function tableKind(type) {
  if (isMatrix(type)) return 'grid';
  if (isDict(type)) return 'dict';
  const { rank } = splitType(type);
  if (rank === 2) return 'grid';
  if (rank !== 1) return '';
  return isCluster(type) ? 'records' : 'list';
}

// Le type d'une ligne : un élément du tableau, une rangée, la valeur d'une clé.
function lineType(type) {
  if (isMatrix(type)) return 'f64[]';
  const { base, rank, item } = splitType(type);
  return base === 'dict' ? item : makeType(base, rank - 1);
}
const isRecord = (type) => isCluster(type) && !isDict(type) && splitType(type).rank === 0;

// Les identifiants des colonnes qui ne sont pas un champ : celle des clés d'un dictionnaire, et la seule d'un tableau de
// valeurs simples. Les colonnes d'une grille portent leur rang. (Un champ de cluster a le sien : f1, f2…)
export const KEY_COLUMN = '@';
export const ONLY_COLUMN = '0';
// Le plus grand rang qu'un réglage de colonne nomme dans une grille : au-delà, il est mal écrit.
const MAX_COLUMNS = 1000;

const longest = (rows) => rows.reduce((n, row) => Math.max(n, Array.isArray(row) ? row.length : 0), 0);
const rankOfColumn = (id) => (/^(0|[1-9]\d{0,3})$/.test(id) && Number(id) < MAX_COLUMNS ? Number(id) : -1);
// Ce que la fiche dit de chaque colonne (« cols »), sans ce qui n'en nomme aucune.
export const columnSettings = (props) => (Array.isArray(props?.cols) ? props.cols : []).filter((c) => c && typeof c === 'object' && typeof c.id === 'string' && c.id !== '');
const wholeIn = (v, low, high) => (Number.isInteger(v) && v >= low && v <= high ? v : null);

// Le nombre de colonnes d'une grille : la plus longue rangée, ou plus si la fiche en nomme davantage — une grille vide
// montre celles qu'on lui a nommées.
export function gridWidth(value, props = {}) {
  return columnSettings(props).reduce((n, c) => Math.max(n, rankOfColumn(c.id) + 1), longest(Array.isArray(value) ? value : []));
}

// Les colonnes d'une valeur, dans l'ordre où le tableur les montre, les cachées comprises. Chacune : { id, name (celui du
// champ, « Clé », « Valeur », un rang), title (celui de la fiche, sinon son nom), type, at (d'où vient la case : « field »,
// « key », « self », « rank »), start (la valeur de départ du champ), w (largeur réglée, ou null), digits, hidden, rank (son
// rang dans la valeur, à partir de 0, quoi que dise la fiche : un diagramme la reconnaît par là) }.
// « cols » de la fiche en règle : [{ id, title, w, digits, hidden }]. Son ordre est celui des colonnes, celles qu'il ne
// nomme pas après les autres ; dans une grille, une colonne reste à son rang. id : celui du champ, qui survit à un champ
// renommé ; une page écrite à la main peut dire son nom.
export function columnsOf(type, value, fields, props = {}) {
  const kind = tableKind(type);
  if (!kind) return [];
  const line = lineType(type);
  const own = [];
  if (kind === 'dict') own.push({ id: KEY_COLUMN, name: 'Clé', type: splitType(type).key, at: 'key' });
  if (kind === 'grid') {
    const cell = makeType(splitType(line).base, 0);
    const width = gridWidth(value, props);
    for (let k = 0; k < width; k++) own.push({ id: String(k), name: String(k), type: cell, at: 'rank' });
  } else if (isRecord(line)) {
    for (const f of fields(splitType(line).base) || []) {
      if (onPanel(f.type)) own.push({ id: f.id, name: f.name, type: f.type, at: 'field', start: f.default ?? blankOf(f.type, fields) });
    }
  } else own.push({ id: ONLY_COLUMN, name: 'Valeur', type: line, at: 'self' });
  const said = new Map();
  for (const set of columnSettings(props)) {
    const col = own.find((c) => c.id === set.id) || own.find((c) => c.name === set.id);
    if (col) said.set(col, set);
  }
  const named = kind === 'grid' ? [] : [...said.keys()];
  return [...named, ...own.filter((c) => !named.includes(c))].map((c) => {
    const set = said.get(c) || {};
    return {
      ...c,
      rank: own.indexOf(c),
      title: typeof set.title === 'string' && set.title.trim() ? set.title.trim() : c.name,
      w: wholeIn(set.w, 20, 2000),
      digits: wholeIn(set.digits, 0, 12) ?? wholeIn(props.digits, 0, 12),
      hidden: set.hidden === true,
    };
  });
}

// Les lignes d'une valeur, dans l'ordre où le tableur les montre : les éléments du tableau ; d'un dictionnaire, ses
// entrées [clé, valeur], rangées comme le programme les range.
export function linesOf(type, value) {
  if (isDict(type)) return sortedEntries(splitType(type).key, value);
  return Array.isArray(value) ? value : [];
}

// Ce que vaut la case d'une ligne (linesOf) dans une colonne ; undefined : la ligne n'en a pas — une rangée plus courte
// que les autres. Un champ que la ligne ne dit pas a sa valeur de départ, comme le programme le lira.
export function cellOf(type, line, col) {
  if (line === undefined) return undefined;
  if (col.at === 'key') return line[0];
  const x = isDict(type) ? line[1] : line;
  if (col.at === 'self') return x;
  if (col.at === 'rank') return Array.isArray(x) ? x[Number(col.id)] : undefined;
  return x && typeof x === 'object' && col.id in x ? x[col.id] : col.start;
}

// ------------------------------------------------------------------------------------------------------------------
// La même valeur, une case ou des lignes changées
// ------------------------------------------------------------------------------------------------------------------

const listed = (value) => (Array.isArray(value) ? value : []);
const entered = (value) => (value && typeof value === 'object' && !Array.isArray(value) ? Object.entries(value) : []);

// Une matrice a toutes ses rangées de la même longueur : les plus courtes se complètent de zéros.
function squared(rows) {
  const width = longest(rows);
  return rows.map((row) => (listed(row).length === width ? row : [...listed(row), ...Array(width - listed(row).length).fill(0)]));
}

// Une case neuve : la valeur de départ de son type.
export const blankOf = (type, fields) => (isRecord(type) ? clusterDefault(type, fields) : defaultValue(type));

// Une ligne neuve ; d'une grille, une rangée de cette largeur.
function blankLine(type, fields, width) {
  const line = lineType(type);
  if (tableKind(type) !== 'grid') return blankOf(line, fields);
  const { base } = splitType(line);
  return Array.from({ length: width }, () => blankOf(makeType(base, 0), fields));
}

// Une clé qui ne sert pas encore : l'entier après le plus grand, ou « clé », « clé 2 », « clé 3 »… ; null : il n'y en a plus.
export function freeKey(type, value) {
  const { key } = splitType(type);
  const taken = new Set(entered(value).map(([k]) => k));
  if (isIntBase(key)) {
    let top = -1n;
    for (const k of taken) if (/^-?\d+$/.test(k) && BigInt(k) > top) top = BigInt(k);
    const next = String(clampInt(key, String(top + 1n)));
    return taken.has(next) ? null : next;
  }
  for (let k = 1; ; k++) {
    const name = k === 1 ? 'clé' : `clé ${k}`;
    if (!taken.has(name)) return name;
  }
}

// Une valeur dont on change des cases à la suite, recopiée une seule fois : une case, un collage, une sélection qu'on vide.
// Une ligne s'y nomme par son rang, celle d'un dictionnaire par sa clé. put(ligne, colonne, x) : la case vaut x — une ligne
// ou une rangée trop courte est complétée jusqu'à elle ; has(ligne) ; add(ligne, largeur) : une ligne neuve, au bout, ou sous
// cette clé ; made() : la valeur neuve.
function changing(type, value, fields) {
  const line = lineType(type);
  const cell = (was, col, x) => (col.at === 'field' ? { ...blankOf(line, fields), ...was, [col.id]: x } : x);
  if (isDict(type)) {
    const entries = new Map(entered(value));
    return {
      has: (key) => entries.has(key),
      add: (key) => { entries.set(key, blankLine(type, fields, 1)); },
      put: (key, col, x) => { entries.set(key, cell(entries.get(key), col, x)); },
      made: () => Object.fromEntries(entries),
    };
  }
  const rows = listed(value).slice();
  const own = new Set();             // les rangées déjà recopiées
  return {
    has: (r) => r >= 0 && r < rows.length,
    add: (r, width) => { rows.push(blankLine(type, fields, Math.max(1, width))); },
    put(r, col, x) {
      if (col.at !== 'rank') {
        rows[r] = cell(rows[r], col, x);
        return;
      }
      if (!own.has(r)) rows[r] = listed(rows[r]).slice();
      own.add(r);
      while (rows[r].length < Number(col.id)) rows[r].push(blankOf(col.type, fields));
      rows[r][Number(col.id)] = x;
    },
    made: () => (isMatrix(type) ? squared(rows) : rows),
  };
}

// La même valeur, une case changée : x est ce que vaut la case, comme l'éditeur la garde. null : elle ne peut pas le
// valoir — une clé de dictionnaire qui sert déjà.
export function withCell(type, value, r, col, x, fields) {
  const key = isDict(type) ? linesOf(type, value)[r]?.[0] : r;
  const next = changing(type, value, fields);
  if (!next.has(key)) return null;
  if (col.at === 'key') {
    const name = String(x);
    if (name === key) return value;
    return next.has(name) ? null : Object.fromEntries(entered(value).map(([k, v]) => [k === key ? name : k, v]));
  }
  next.put(key, col, x);
  return next.made();
}

// La même valeur, ces cases-là revenues à la valeur de départ de leur type : [[ligne (linesOf), colonne], …]. Une clé reste.
export function withBlankCells(type, value, cells, fields) {
  const next = changing(type, value, fields);
  const lines = isDict(type) ? linesOf(type, value) : null;
  for (const [r, col] of cells) next.put(lines ? lines[r][0] : r, col, defaultValue(col.type));
  return next.made();
}

// La même valeur, n lignes neuves insérées avant la ligne « at » ; dans un dictionnaire, n clés neuves, que leur nom range.
// width : la largeur d'une rangée neuve, dans une grille.
export function withNewLines(type, value, at, n, fields, width = 1) {
  if (isDict(type)) {
    let next = value;
    for (let k = 0; k < n; k++) {
      const key = freeKey(type, next);
      if (key === null) break;
      next = Object.fromEntries([...entered(next), [key, blankLine(type, fields, 1)]]);
    }
    return next ?? {};
  }
  const rows = listed(value).slice();
  rows.splice(clamp(at, 0, rows.length), 0, ...Array.from({ length: n }, () => blankLine(type, fields, Math.max(1, width))));
  return isMatrix(type) ? squared(rows) : rows;
}

// La même valeur, sans les lignes « from » à « to » comprises.
export function withoutLines(type, value, from, to) {
  if (isDict(type)) {
    const gone = new Set(linesOf(type, value).slice(from, to + 1).map(([k]) => k));
    return Object.fromEntries(entered(value).filter(([k]) => !gone.has(k)));
  }
  return listed(value).filter((_, k) => k < from || k > to);
}

// La même valeur, les lignes « from » à « to » déplacées de « by » rangs ; null : elles sont au bout, ou c'est un
// dictionnaire, que ses clés rangent.
export function withMovedLines(type, value, from, to, by) {
  const rows = listed(value).slice();
  if (isDict(type) || from < 0 || to >= rows.length || from + by < 0 || to + by >= rows.length) return null;
  rows.splice(from + by, 0, ...rows.splice(from, to - from + 1));
  return rows;
}

// Une grille, n colonnes neuves insérées avant la colonne « at » ; sans aucune rangée, elle en a une.
export function withNewColumns(type, value, at, n, fields) {
  const cell = makeType(splitType(lineType(type)).base, 0);
  const rows = listed(value).length ? listed(value) : [[]];
  return rows.map((row) => {
    const next = listed(row).slice();
    while (next.length < at) next.push(blankOf(cell, fields));
    next.splice(at, 0, ...Array.from({ length: n }, () => blankOf(cell, fields)));
    return next;
  });
}

// Une grille sans ses colonnes « from » à « to » comprises.
export const withoutColumns = (value, from, to) => listed(value).map((row) => listed(row).filter((_, k) => k < from || k > to));

// Au-delà, un réglage n'annonce plus ses cases une à une (kEventMany, resources/panel_events.h) : « relisez tout ».
const MANY_CELLS = 1000;

// Les cases qu'un réglage a changées, telles qu'on les annonce au programme (« case changée ») : [[ligne, colonne, nom de la
// colonne], …], dans l'ordre où elles se lisent. was, now : la valeur d'avant, celle d'après, où les rangs se comptent. put :
// celles que le réglage a touchées, [[ligne, colonne], …], une ligne par son rang, ou par sa clé dans un dictionnaire. Une
// case qui vaut ce qu'elle valait n'en est pas une ; une case qui n'existait pas, si. Plus de mille : une seule, sans rang.
export function changedCells(type, was, now, put) {
  const keyed = isDict(type) ? [was, now].map((v) => new Map(linesOf(type, v).map((line, r) => [line[0], { line, r }]))) : null;
  const find = (k, line) => (keyed ? keyed[k].get(line) : { line: listed(k ? now : was)[line], r: line });
  const said = (x) => JSON.stringify(x, (_, v) => (typeof v === 'number' && !Number.isFinite(v) ? String(v) : v));   // « nan » n'est pas « inf »
  const cells = new Map();
  for (const [line, col] of put) {
    const after = find(1, line);
    if (!after || said(cellOf(type, find(0, line)?.line, col)) === said(cellOf(type, after.line, col))) continue;
    cells.set(`${after.r} ${col.rank}`, [after.r, col.rank, col.name]);
  }
  return cells.size > MANY_CELLS ? [[-1, -1, '']] : [...cells.values()].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
}

// ------------------------------------------------------------------------------------------------------------------
// Copier, coller : du texte, comme les tableurs l'échangent
// ------------------------------------------------------------------------------------------------------------------

// Le texte des cases tel qu'Excel ou LibreOffice le mettent au presse-papiers : une tabulation entre deux cases, une fin de
// ligne entre deux rangées. Une case qui en contient, ou qui commence par un guillemet, est entre guillemets, les siens
// doublés.
export function cellsText(rows) {
  const quoted = (s) => (/[\t\r\n]/.test(s) || s.startsWith('"') ? '"' + s.replace(/"/g, '""') + '"' : s);
  return rows.map((row) => row.map(quoted).join('\t')).join('\r\n');
}

// Les cases d'un tel texte. Un guillemet qui ne se referme pas est un caractère comme un autre ; la dernière fin de ligne ne
// fait pas une rangée de plus.
export function parseCells(text) {
  const src = String(text).replace(/\r\n?/g, '\n');
  const rows = [[]];
  let k = 0;
  const cell = () => {
    if (src[k] === '"') {
      let said = '';
      for (let j = k + 1; j < src.length; j++) {
        if (src[j] !== '"') said += src[j];
        else if (src[j + 1] === '"') said += src[j++];
        else {
          k = j + 1;
          while (k < src.length && src[k] !== '\t' && src[k] !== '\n') said += src[k++];
          return said;
        }
      }
    }
    const from = k;
    while (k < src.length && src[k] !== '\t' && src[k] !== '\n') k++;
    return src.slice(from, k);
  };
  for (;;) {
    rows[rows.length - 1].push(cell());
    if (k >= src.length) break;
    if (src[k++] === '\n') {
      if (k >= src.length) break;
      rows.push([]);
    }
  }
  return rows;
}

// Une case à copier : sa valeur entière, et non ce que la fiche en montre — un flottant garde toutes ses décimales. comma :
// la virgule décimale de l'ordinateur, celle que le tableur d'à côté attend.
export function copyOf(type, x, comma = false) {
  const { base, rank } = splitType(type);
  if (x === undefined) return '';
  if (rank === 0 && isFloatBase(base)) {
    const n = String(typeof x === 'number' ? x : Number(x));
    return comma ? n.replace('.', ',') : n;
  }
  if (type === 'string') return typeof x === 'string' ? x : '';
  return isEditable(type) ? valueText(type, x) : '';
}

// Ce qu'un texte saisi ou collé vaut dans une case : { ok, value }. Un nombre peut avoir des espaces entre ses milliers,
// comme un tableur les montre.
export function readCell(type, text) {
  const { base, rank } = splitType(type);
  const number = rank === 0 && (isIntBase(base) || isFloatBase(base));
  return parseValue(type, number ? String(text).replace(/[\s\u00a0\u202f]/g, '') : String(text));
}

// Colle des cases (parseCells) dans une valeur, à partir de la ligne r et de la colonne c de celles qu'on voit (cols).
// grow : on peut lui ajouter des lignes — et, à une grille, des colonnes. Rend { value, rows, cols (ce que le collage a
// couvert), wrong (le nombre de cases qui n'ont pas pris ce qu'on y collait : elles gardent leur valeur), more (des lignes
// qui n'ont pas trouvé de place), put (les cases qui en ont pris une : [[ligne, colonne], …], pour changedCells) }.
export function pasteCells(type, value, r, c, cells, cols, fields, { grow = false, props = {} } = {}) {
  const out = { value, rows: 0, cols: 0, wrong: 0, more: 0, put: [] };
  const kind = tableKind(type);
  let shown = cols;
  const wide = longest(cells);
  if (kind === 'grid' && grow && c + wide > shown.length) {
    const width = gridWidth(out.value, props);
    out.value = withNewColumns(type, out.value, width, c + wide - shown.length, fields);
    shown = [...shown, ...columnsOf(type, out.value, fields, props).slice(width)];
  }
  const lines = kind === 'dict' ? linesOf(type, out.value) : null;
  const keyAt = lines ? shown.slice(c, c + wide).findIndex((x) => x.at === 'key') : -1;
  const width = kind === 'grid' ? gridWidth(out.value, props) : 1;
  const next = changing(type, out.value, fields);
  let changed = false;
  cells.forEach((row, k) => {
    let line = lines ? lines[r + k]?.[0] : r + k;
    if (keyAt >= 0) {
      // Un dictionnaire où l'on colle des clés : une clé qu'il a déjà reçoit les valeurs de sa ligne, une autre s'y ajoute.
      const key = readCell(splitType(type).key, row[keyAt] ?? '');
      if (!key.ok) {
        out.wrong++;
        return;
      }
      line = String(key.value);
    }
    if (!next.has(line)) {
      if (!grow || (lines && keyAt < 0)) {
        out.more++;
        return;
      }
      next.add(line, width);
      if (keyAt >= 0) out.put.push([line, shown[c + keyAt]]);
      changed = true;
    }
    out.rows++;
    for (let j = 0; j < row.length; j++) {
      const col = shown[c + j];
      if (!col) break;
      out.cols = Math.max(out.cols, j + 1);
      if (j === keyAt) continue;
      if (!isEditable(col.type)) {
        if (row[j] !== '') out.wrong++;
        continue;
      }
      const read = readCell(col.type, row[j]);
      if (!read.ok) {
        out.wrong++;
        continue;
      }
      next.put(line, col, read.value);
      out.put.push([line, col]);
      changed = true;
    }
  });
  if (changed) out.value = next.made();
  return out;
}

// ------------------------------------------------------------------------------------------------------------------
// Où se posent ses colonnes et ses lignes
// ------------------------------------------------------------------------------------------------------------------

// La hauteur d'une ligne, en pixels, l'en-tête comprise : celle de ses lettres (« size »), et de quoi les entourer.
export function lineHeight(props = {}) {
  const size = Number(props.size);
  return Math.max(24, Math.round((size >= 6 && size <= 400 ? size : 12.5) * 1.35) + 7);
}

// La largeur d'office d'une colonne : de quoi lire une valeur de son type, et son titre.
function columnWidth(col) {
  const { base, rank } = splitType(col.type);
  const need = rank || isDict(col.type) || isCluster(col.type) ? 130 : base === 'bool' ? 52 : isIntBase(base) ? 64 : isFloatBase(base) ? 78 : base === 'string' ? 100 : 90;
  return Math.max(need, Math.min(220, Math.round(col.title.length * 7.4) + 18));
}

// La place de chaque colonne : { at : [{ x, w }], width }, en pixels entiers. room : la largeur à remplir — ce qui en
// reste se partage entre les colonnes dont rien ne règle la largeur ; widths : celles qu'on a tirées à la souris
// (identifiant -> pixels), qui passent avant celles de la fiche.
export function layoutOf(cols, room, widths = {}) {
  const set = cols.map((c) => widths[c.id] ?? c.w ?? null);
  const least = cols.map((c, k) => set[k] ?? columnWidth(c));
  const free = least.reduce((n, w, k) => n + (set[k] === null ? w : 0), 0);
  let spare = Math.max(0, Math.floor(room) - least.reduce((n, w) => n + w, 0));
  let left = free;
  let x = 0;
  const at = least.map((w, k) => {
    let more = 0;
    if (set[k] === null && left > 0) {
      more = Math.round((spare * w) / left);   // la dernière prend ce que les arrondis ont laissé
      spare -= more;
      left -= w;
    }
    const place = { x, w: w + more };
    x += place.w;
    return place;
  });
  return { at, width: x };
}

// Les rangs de ce qu'on voit d'une suite de places { x, w } entre « from » et « to » : [premier, dernier] ; [0, -1] : rien.
export function shownColumns(at, from, to) {
  const first = at.findIndex((p) => p.x + p.w > from);
  if (first < 0) return [0, -1];
  let last = first;
  while (last + 1 < at.length && at[last + 1].x < to) last++;
  return [first, last];
}

// ------------------------------------------------------------------------------------------------------------------
// Le dessin
// ------------------------------------------------------------------------------------------------------------------

let tables = 0;   // pour que l'identifiant d'une case soit le seul de sa page : les lecteurs d'écran suivent la case choisie par là

const plural = (n, one, many = one + 's') => `${n} ${n > 1 ? many : one}`;
// Une touche qui écrit : un caractère, ou ce qui en commence un (l'accent circonflexe d'un clavier français). AltGr, sous
// Windows, dit aussi Ctrl et Alt.
const writes = (e) => (e.key.length === 1 && (e.getModifierState('AltGraph') || (!e.ctrlKey && !e.altKey && !e.metaKey))) || e.key === 'Dead' || e.key === 'Process';
const commaHere = () => (1.5).toLocaleString().includes(',');
// Ce qu'une case attendait, quand elle ne prend pas ce qu'on y a saisi.
const refusal = (type) => valueHint(type) || (splitType(type).base === 'bool' ? 'Vrai ou faux.' : isEnum(type) ? 'Une des valeurs de l\'énumération.' : 'Un nombre.');

// Le corps d'un tableur. spec et env : ceux de createElement (elements.js) ; lineText(type, valeur, fields, props) : une
// valeur sur une ligne, comme la liste d'un tableau l'écrit. Rend { set, get, mark } ; env.view garde, d'un dessin au
// suivant, ce qu'on y voit : le défilement, la case choisie, les largeurs tirées à la souris.
//
// Une seule balise y prend le clavier, la grille : la touche Tab la passe d'un pas, les flèches y mènent d'une case à
// l'autre. Une saisie se pose sur la case, dans un champ à elle, et s'enlève quand on la valide ou qu'on l'abandonne ; ce
// que le programme écrit pendant ce temps se montre autour, et la saisie vaut pour la valeur du moment où on la valide.
export function createTable(spec, env, body, root, { lineText }) {
  const { type, control, props } = spec;
  const kind = tableKind(type);
  const uid = `ft${++tables}`;
  const rowH = lineHeight(props);
  const grows = control && props.addRows !== false;                    // des lignes s'ajoutent et se retirent
  const numbered = kind !== 'dict' && props.rowNums !== false;         // leur rang devant ; un dictionnaire a ses clés
  const titled = props.head !== false;
  const kept = env.view ? (env.view.table ||= {}) : {};
  const widths = (kept.widths ||= {});
  let value = control || kind !== 'dict' ? defaultValue(type) : {};
  let cols = [];                    // les colonnes qu'on voit (columnsOf)
  let lines = [];                   // les lignes (linesOf)
  let layout = { at: [], width: 0 };
  let numW = 0;
  const delW = grows ? 24 : 0;
  const drawn = new Map();          // rang d'une ligne -> { root, cells : rang d'une colonne -> sa case }
  const heads = new Map();          // rang d'une colonne -> sa case dans l'en-tête
  let edit = null;                  // la saisie en cours : { r, key, col, node, before, quick }
  let marked = null;                // dans un éditeur, la colonne que règle sa fiche (mark)
  // La case choisie, et l'autre coin de ce qu'on a choisi avec elle ; whole : des lignes entières (« row »), des colonnes
  // entières (« col »). Un dessin neuf reprend ce qu'on avait choisi dans le précédent, une fois sa valeur arrivée (set).
  const chosenBefore = () => ({ r: kept.r ?? -1, c: kept.c ?? 0, r2: kept.r2 ?? kept.r ?? -1, c2: kept.c2 ?? kept.c ?? 0, whole: kept.whole || '' });
  const at = chosenBefore();
  let given = false;                // sa valeur est arrivée

  root.classList.add('fe-tall');
  const head = h('div', { class: 'ft-head', role: 'row', 'aria-rowindex': '1' });
  const corner = h('div', { class: 'ft-corner' });
  const rows = h('div', { class: 'ft-rows', role: 'rowgroup' });
  const foot = h('div', { class: 'ft-foot' });
  const grid = h('div', {
    class: 'fe-list fe-table' + (props.stripes === true ? ' ft-striped' : ''), role: 'grid', tabindex: '0', 'aria-label': props.label || spec.name,
    'aria-multiselectable': 'true', 'aria-readonly': control ? null : 'true', style: `--ft-h: ${rowH}px`,
  }, titled ? head : null, rows, foot);
  if (titled) head.append(corner);
  body.append(grid);

  // --- Ce qu'on en voit ---

  const cellId = (r, c) => `${uid}-${r}-${c}`;
  const range = () => {
    const wide = at.whole === 'row' ? [0, cols.length - 1] : [Math.min(at.c, at.c2), Math.max(at.c, at.c2)];
    const tall = at.whole === 'col' ? [0, lines.length - 1] : [Math.min(at.r, at.r2), Math.max(at.r, at.r2)];
    return { r1: tall[0], r2: tall[1], c1: wide[0], c2: wide[1] };
  };
  const headH = titled ? rowH : 0;

  // Les places de tout : à refaire quand les colonnes, le nombre de lignes ou la largeur changent.
  function measure() {
    numW = numbered ? Math.max(32, String(Math.max(0, lines.length - 1)).length * 8 + 14) : 0;
    // Sur un écran à 150 %, la largeur vraie a une fraction de pixel, et clientWidth l'arrondit parfois au-dessus : les colonnes en
    // laissent un, sans quoi la grille défilerait de travers pour rien.
    const wide = grid.clientWidth - (Number.isInteger(window.devicePixelRatio) ? 0 : 1);
    layout = layoutOf(cols, wide - numW - delW, widths);
    const total = numW + layout.width + delW;
    grid.style.setProperty('--ft-w', `max(100%, ${total}px)`);
    grid.style.setProperty('--ft-num', numW + 'px');
    rows.style.height = lines.length * rowH + 'px';
  }

  function write(node, col, x) {
    const text = x === undefined ? '' : lineText(col.type, x, env.fields, { digits: col.digits ?? undefined, base: props.base }).replace(/\r?\n/g, ' ↵ ');
    if (node.textContent !== text) node.textContent = text;
  }

  // Une case : un booléen est une case à cocher, le reste un texte.
  function drawCell(cell, r, c) {
    const col = cols[c];
    const x = cellOf(type, lines[r], col);
    const place = layout.at[c];
    Object.assign(cell.style, { left: numW + place.x + 'px', width: place.w + 'px' });
    const { r1, r2, c1, c2 } = range();
    const chosen = r >= r1 && r <= r2 && c >= c1 && c <= c2;
    const current = r === at.r && c === at.c;
    cell.className = 'ft-td' + cell.dataset.look + (chosen ? ' sel' : '') + (current ? ' cur' : '');
    cell.setAttribute('aria-selected', String(chosen));
    if (col.type === 'bool') {
      const box = cell.firstElementChild;
      box.hidden = x === undefined;
      box.classList.toggle('on', x === true);
      box.setAttribute('aria-checked', String(x === true));
    } else write(cell, col, x);
  }

  // Où se range ce qu'une colonne montre : les nombres à droite, une case à cocher au milieu ; son titre fait de même.
  function sideOf(col) {
    const { base, rank } = splitType(col.type);
    if (rank !== 0 || isDict(col.type)) return '';
    return base === 'bool' ? ' ft-mid' : isIntBase(base) || isFloatBase(base) || base === 'c64' ? ' ft-right' : '';
  }

  function newCell(r, c) {
    const col = cols[c];
    const cell = h('div', {
      class: 'ft-td', role: 'gridcell', id: cellId(r, c), 'aria-colindex': String(c + 1), dataset: { r, c, look: sideOf(col) + (control && !isEditable(col.type) ? ' ft-fixed' : '') },
    });
    if (col.type === 'bool') cell.append(h('span', { class: 'ft-check', role: 'checkbox', 'aria-disabled': control ? null : 'true' }));
    return cell;
  }

  // Une ligne : son rang, celles de ses cases qu'on voit, et la croix qui la retire.
  function drawLine(r, from, to) {
    let line = drawn.get(r);
    if (!line) {
      const box = h('div', { class: 'ft-row' + (r % 2 ? ' odd' : ''), role: 'row', 'aria-rowindex': String(r + (titled ? 2 : 1)), dataset: { r }, style: { top: r * rowH + 'px' } });
      if (numbered) box.append(h('div', { class: 'ft-num', role: 'rowheader', dataset: { r } }, String(r)));
      if (grows) box.append(h('button', { type: 'button', class: 'ft-del', tabindex: '-1', dataset: { r }, title: 'Retirer cette ligne', 'aria-label': `Retirer la ligne ${r}` }, '×'));
      line = { root: box, cells: new Map() };
      drawn.set(r, line);
      rows.append(box);
    }
    line.root.classList.toggle('current', r === at.r);
    for (const [c, cell] of line.cells) {
      if (c >= from && c <= to) continue;
      cell.remove();
      line.cells.delete(c);
    }
    for (let c = from; c <= to; c++) {
      if (!line.cells.has(c)) {
        const cell = newCell(r, c);
        line.cells.set(c, cell);
        line.root.append(cell);
      }
      drawCell(line.cells.get(c), r, c);
    }
  }

  function drawHead(from, to) {
    if (!titled) return;
    const { c1, c2 } = range();
    for (const [c, cell] of heads) {
      if (c >= from && c <= to) continue;
      cell.remove();
      heads.delete(c);
    }
    for (let c = from; c <= to; c++) {
      let cell = heads.get(c);
      if (!cell) {
        cell = h('div', { class: 'ft-th' + sideOf(cols[c]), role: 'columnheader', 'aria-colindex': String(c + 1), dataset: { c, col: cols[c].id } }, h('span', { class: 'ft-title' }));
        if (kind === 'grid' && grows) cell.append(h('button', { type: 'button', class: 'ft-delcol', tabindex: '-1', dataset: { c }, title: 'Retirer cette colonne', 'aria-label': `Retirer la colonne ${cols[c].title}` }, '×'));
        cell.append(h('span', { class: 'ft-size', dataset: { c }, title: 'Faire glisser pour changer la largeur ; double-clic : celle d\'office' }));
        heads.set(c, cell);
        head.append(cell);
      }
      const place = layout.at[c];
      Object.assign(cell.style, { left: numW + place.x + 'px', width: place.w + 'px' });
      cell.classList.toggle('sel', at.whole === 'col' && c >= c1 && c <= c2);
      cell.classList.toggle('picked', cols[c].id === marked);
      if (cell.firstElementChild.textContent !== cols[c].title) cell.firstElementChild.textContent = cols[c].title;
    }
  }

  // Redessine ce qu'on voit : les lignes et les colonnes sous la fenêtre de la grille, et deux de plus de chaque côté.
  function paint() {
    const tall = grid.clientHeight;
    if (!tall) return;                              // pas encore sur la page, ou dans un onglet caché
    const top = grid.scrollTop;
    const left = grid.scrollLeft;
    const first = Math.max(0, Math.floor(top / rowH) - 2);
    const last = Math.min(lines.length - 1, Math.ceil((top + tall - headH) / rowH) + 1);
    const [from, to] = shownColumns(layout.at, left, left + grid.clientWidth - numW);
    for (const [r, line] of drawn) {
      if (r >= first && r <= last) continue;
      line.root.remove();
      drawn.delete(r);
    }
    for (let r = first; r <= last; r++) drawLine(r, from, to);
    drawHead(from, to);
    const seen = drawn.get(at.r)?.cells.has(at.c);
    if (seen) grid.setAttribute('aria-activedescendant', cellId(at.r, at.c));
    else grid.removeAttribute('aria-activedescendant');
  }

  // Après la dernière ligne, de quoi en ajouter une ; au bout des titres d'une grille, de quoi ajouter une colonne. Ces
  // boutons sont posés une fois pour toutes : refaits quand le programme écrit, ils changeraient sous la souris entre
  // l'appui et le relâchement, et le clic se perdrait.
  if (grows) foot.append(h('button', { type: 'button', class: 'ft-add', tabindex: '-1', title: 'Ajouter une ligne à la fin' }, kind === 'dict' ? '+ Clé' : '+ Ligne'));
  if (grows && titled && kind === 'grid') corner.after(h('button', { type: 'button', class: 'ft-newcol', tabindex: '-1', title: 'Ajouter une colonne à droite', 'aria-label': 'Ajouter une colonne à droite' }, '+'));

  // Et ce qu'il dit quand il n'a rien à montrer.
  function drawFoot() {
    const none = kind === 'dict' ? 'dictionnaire vide' : 'tableau vide';
    const says = cols.length ? (lines.length ? '' : none) : kind === 'grid' ? none : 'Aucune colonne à montrer.';
    const was = foot.querySelector('.fe-note');
    if ((was?.textContent ?? '') === says) return;
    was?.remove();
    if (says) foot.append(h('span', { class: 'fe-note' }, says));
  }

  let shape = '';                   // ce qui, changé, demande de refaire toutes les cases
  function refresh() {
    lines = linesOf(type, value);
    cols = columnsOf(type, value, env.fields, props).filter((c) => !c.hidden);
    const now = JSON.stringify(cols.map((c) => [c.id, c.type, c.title, c.w]));
    if (now !== shape) {
      shape = now;
      for (const line of drawn.values()) line.root.remove();
      for (const cell of heads.values()) cell.remove();
      drawn.clear();
      heads.clear();
    }
    grid.setAttribute('aria-rowcount', String(lines.length + (titled ? 1 : 0)));
    grid.setAttribute('aria-colcount', String(cols.length));
    // Ce qu'on avait choisi reste sur ce qui existe encore.
    const bound = (n, end) => Math.min(n, end - 1);
    Object.assign(at, { r: bound(at.r, lines.length), r2: bound(at.r2, lines.length), c: Math.max(0, bound(at.c, cols.length)), c2: Math.max(0, bound(at.c2, cols.length)) });
    drawFoot();
    measure();
    paint();
    followEdit();
  }

  // Une saisie en cours reste sur sa case quand le programme change la valeur autour d'elle ; sa ligne ou sa colonne
  // n'est plus là : elle est abandonnée.
  function followEdit() {
    if (!edit) return;
    const r = rankNow(edit);
    const c = cols.findIndex((x) => x.id === edit.col.id);
    if (r < 0 || c < 0) {
      const held = edit.node === document.activeElement;
      stop();
      if (held) grid.focus({ preventScroll: true });
      return;
    }
    const place = layout.at[c];
    edit.node.style.left = numW + place.x + 'px';
    edit.node.style.top = r * rowH + 'px';
    edit.node.style.setProperty('--w', place.w + 'px');
  }

  // --- Choisir ---

  // Retient ce qu'on a choisi. Une autre case, une autre ligne, une autre colonne que celle qu'on avait : le programme
  // l'apprend (« case choisie »), une fois par geste, là où celui-ci s'arrête.
  let held = null;                  // ce qu'on avait avant le geste en cours
  const spotOf = ({ r, c, whole }) => [whole, whole === 'col' ? -1 : r, whole === 'row' ? -1 : c].join(' ');
  function keep() {
    if (held === null) {
      held = spotOf(kept);
      queueMicrotask(() => {
        const was = held;
        held = null;
        if (spotOf(kept) === was) return;
        const col = at.whole === 'row' ? null : cols[at.c];
        env.onGesture?.('pick', [[at.whole === 'col' ? -1 : at.r, col?.rank ?? -1, col?.name ?? '']]);
      });
    }
    Object.assign(kept, { r: at.r, c: at.c, r2: at.r2, c2: at.c2, whole: at.whole });
  }

  // Fait défiler jusqu'à ce qu'on voie une case ; d'une colonne seule, r est négatif.
  function reveal(r, c) {
    const place = layout.at[c];
    if (!place) return;
    const top = r * rowH;
    const tall = grid.clientHeight - headH;
    if (r >= 0 && top < grid.scrollTop) grid.scrollTop = top;
    else if (r >= 0 && top + rowH > grid.scrollTop + tall) grid.scrollTop = top + rowH - tall;
    const wide = grid.clientWidth - numW - delW;
    if (place.x < grid.scrollLeft) grid.scrollLeft = place.x;
    else if (place.x + place.w > grid.scrollLeft + wide) grid.scrollLeft = Math.min(place.x, place.x + place.w - wide);
  }

  // Choisit une case ; extend : tout ce qui est entre celle qu'on avait et elle. whole : des lignes, des colonnes entières.
  function pick(r, c, { extend = false, whole = '' } = {}) {
    if (!lines.length && whole !== 'col') return;
    const row = clamp(r, 0, Math.max(0, lines.length - 1));
    const col = clamp(c, 0, Math.max(0, cols.length - 1));
    if (extend && at.r >= 0 && at.whole === whole) Object.assign(at, { r2: row, c2: col });
    else Object.assign(at, { r: row, c: col, r2: row, c2: col, whole });
    keep();
    reveal(extend ? at.r2 : at.r, extend ? at.c2 : at.c);
    paint();
  }
  // La case où mène une flèche : à côté de celle qu'on a, ou de l'autre coin de ce qu'on étend.
  const step = (dr, dc, extend) => pick((extend ? at.r2 : at.r) + dr, (extend ? at.c2 : at.c) + dc, { extend });

  // --- Régler ---

  // La fiche ne garde rien d'une valeur : c'est la valeur entière qui part, une case ou une ligne changées. put : les cases
  // qu'on y a mises, s'il y en a (changedCells) ; le programme apprend ensuite lesquelles ont changé.
  function say(next, put = []) {
    const was = value;
    value = next;
    refresh();
    env.onInput?.({ value });
    const told = changedCells(type, was, next, put);
    if (told.length) env.onGesture?.('cell', told);
  }
  const lineName = (r) => (kind === 'dict' ? lines[r][0] : r);     // une ligne, telle que changedCells la nomme

  // Où est, à présent, la ligne d'une saisie : son rang, ou celui de sa clé. -1 : elle n'est plus là.
  const rankNow = (e) => (kind === 'dict' ? lines.findIndex(([k]) => k === e.key) : e.r < lines.length ? e.r : -1);

  function stop() {
    const { node } = edit;
    edit = null;
    node.remove();
  }

  // Prend ce qu'on a saisi. Faux : cela ne convient pas, et la saisie reste, marquée, avec de quoi la corriger. then(valeur) :
  // ce que le même geste y change encore. Le programme ne reçoit alors qu'une valeur, et la page n'en revoit pas une d'avant.
  function commit(then = null) {
    const { col, node, before } = edit;
    const r = rankNow(edit);
    const put = [];
    let next = value;                  // rien n'est changé, ou la ligne n'est plus là : il n'y a rien à régler
    if (node.value !== before && r >= 0) {
      const read = node.tagName === 'SELECT' ? { ok: true, value: node.value } : readCell(col.type, node.value);
      next = read.ok ? withCell(type, value, r, col, read.value, env.fields) : null;
      if (next === null) {
        node.classList.add('invalid');
        node.title = read.ok ? 'Cette clé sert déjà.' : refusal(col.type);
        return false;
      }
      put.push([col.at === 'key' ? String(read.value) : lineName(r), col]);
      if (col.at === 'key') {
        at.r = at.r2 = linesOf(type, next).findIndex(([k]) => k === String(read.value));
        keep();
      }
    }
    stop();
    if (then) next = then(next);
    if (next !== value) say(next, put);
    return true;
  }

  // Ouvre une saisie sur une case. quick : on a commencé à taper, et ce qu'on tape remplace ce qu'elle vaut — les flèches
  // valident alors, au lieu de se déplacer dans le texte.
  function open(r, c, quick = false) {
    const col = cols[c];
    if (!control || edit || !col || !(r >= 0 && r < lines.length) || !isEditable(col.type)) return false;
    if (col.type === 'bool') {
      const next = withCell(type, value, r, col, cellOf(type, lines[r], col) !== true, env.fields);
      if (next !== null) say(next, [[lineName(r), col]]);
      return true;
    }
    reveal(r, c);
    paint();
    const x = cellOf(type, lines[r], col);
    let node;
    if (isEnum(col.type) && splitType(col.type).rank === 0) {
      node = h('select', { class: 'ft-edit' }, ...(enumValues(col.type) || []).map((v) => h('option', { value: v.id }, v.name)));
      node.value = x ?? '';
    } else {
      node = h('textarea', { class: 'ft-edit' + (/ft-right/.test(newCell(r, c).dataset.look) ? ' ft-right' : ''), rows: '1', wrap: 'off', spellcheck: 'false', autocomplete: 'off' });
      node.value = x === undefined ? '' : col.type === 'string' ? (typeof x === 'string' ? x : '') : valueText(col.type, x);
    }
    node.setAttribute('aria-label', `${col.title}, ligne ${r}`);
    node.style.setProperty('--h', rowH + 'px');
    edit = { r, key: kind === 'dict' ? lines[r][0] : null, col, node, before: node.value, quick };
    followEdit();
    if (quick && node.tagName === 'TEXTAREA') node.value = '';
    rows.append(node);
    node.addEventListener('input', () => {
      node.classList.remove('invalid');
      node.removeAttribute('title');
    });
    // Une liste vaut dès qu'on y choisit ; un texte, quand on le quitte. Ce qui ne convient pas est alors abandonné. Au
    // clavier, chaque flèche, chaque lettre change déjà la liste : on n'a pas fini de choisir, et Entrée le dira.
    if (node.tagName === 'SELECT') {
      let keyed = quick;
      node.addEventListener('keydown', (e) => { keyed = !e.altKey && ((e.key.length === 1 && e.key !== ' ') || /^(Arrow|Page|Home|End)/.test(e.key)); });
      node.addEventListener('pointerdown', () => { keyed = false; });
      node.addEventListener('change', () => { if (!keyed && edit?.node === node && commit()) grid.focus({ preventScroll: true }); });
    }
    node.addEventListener('blur', () => { if (edit?.node === node && !commit()) stop(); });
    node.focus({ preventScroll: true });
    if (!quick && node.select) node.select();
    return true;
  }

  // Les cases choisies reviennent à la valeur de départ de leur type ; une clé, une case qui ne se règle pas restent.
  function clear() {
    const { r1, r2, c1, c2 } = range();
    if (!control || r1 < 0) return;
    const some = [];
    for (let r = r1; r <= r2; r++) {
      for (const col of cols.slice(c1, c2 + 1)) {
        if (col.at !== 'key' && isEditable(col.type) && cellOf(type, lines[r], col) !== undefined) some.push([r, col]);
      }
    }
    if (some.length) say(withBlankCells(type, value, some, env.fields), some.map(([r, col]) => [lineName(r), col]));
  }

  // Une valeur avec une ligne de plus, à ce rang ; d'un dictionnaire, avec une clé de plus. Rend { next, r (le rang de cette
  // ligne) }, ou rien : ce tableur garde ses lignes.
  function grown(from, rank) {
    const key = kind === 'dict' ? freeKey(type, from) : null;
    if (!grows || (kind === 'dict' && key === null)) return null;
    const next = withNewLines(type, from, rank, 1, env.fields, gridWidth(from, props));
    return { next, r: kind === 'dict' ? linesOf(type, next).findIndex(([k]) => k === key) : clamp(rank, 0, linesOf(type, from).length) };
  }

  // Le repère va sur la ligne qu'on vient d'ajouter ; d'un dictionnaire, on saisit aussitôt le nom de la clé.
  function land(r, c) {
    const key = kind === 'dict' ? cols.findIndex((x) => x.at === 'key') : -1;
    pick(r, key >= 0 ? key : c);
    if (key >= 0) open(at.r, at.c);
  }

  function addLine(rank, c = at.c) {
    const made = grown(value, rank);
    if (!made) return;
    say(made.next);
    land(made.r, c);
  }

  function dropLines(from, to) {
    if (!grows || from < 0 || !lines.length) return;
    say(withoutLines(type, value, from, to));
    pick(Math.min(from, lines.length - 1), at.c);
  }

  function dropColumns(from, to) {
    if (!grows || kind !== 'grid' || !cols[from]) return;
    say(withoutColumns(value, Number(cols[from].id), Number(cols[to].id)));
    pick(at.r, Math.min(from, cols.length - 1));
  }

  function addColumn() {
    if (!grows || kind !== 'grid') return;
    say(withNewColumns(type, value, gridWidth(value, props), 1, env.fields));
    pick(Math.max(0, at.r), cols.length - 1);
  }

  // Ce qu'on a choisi reste choisi : les lignes déplacées.
  function moveLines(by) {
    const { r1, r2 } = range();
    const next = grows && r1 >= 0 ? withMovedLines(type, value, r1, r2, by) : null;
    if (!next) return;
    at.r += by;
    at.r2 += by;
    keep();
    say(next);
    reveal(at.r, at.c);
    paint();
  }

  // --- Copier, coller ---

  function copied() {
    const { r1, r2, c1, c2 } = range();
    if (r1 < 0) return '';
    const comma = commaHere();
    const some = cols.slice(c1, c2 + 1);
    return cellsText(lines.slice(r1, r2 + 1).map((line) => some.map((col) => {
      const x = cellOf(type, line, col);
      return x !== undefined && !isEditable(col.type) ? lineText(col.type, x, env.fields, {}) : copyOf(col.type, x, comma);
    })));
  }
  for (const name of ['copy', 'cut']) {
    grid.addEventListener(name, (e) => {
      if (edit || at.r < 0) return;       // dans une saisie, c'est son texte qui se copie
      e.clipboardData.setData('text/plain', copied());
      e.preventDefault();
      if (name === 'cut') clear();
    });
  }
  grid.addEventListener('paste', (e) => {
    const text = e.clipboardData.getData('text/plain');
    if (edit || !control || !text) return;
    e.preventDefault();
    const { r1, c1 } = range();
    const done = pasteCells(type, value, Math.max(0, r1), Math.max(0, c1), parseCells(text), cols, env.fields, { grow: grows, props });
    if (done.value !== value) say(done.value, done.put);
    // Une clé collée peut avoir changé de rang : dans un dictionnaire, on ne choisit que là où l'on était.
    if (kind !== 'dict' && done.rows) {
      pick(Math.max(0, r1), Math.max(0, c1));
      pick(at.r + done.rows - 1, at.c + Math.max(1, done.cols) - 1, { extend: true });
    }
    note([done.wrong ? `${plural(done.wrong, 'case')} ${done.wrong > 1 ? 'n\'ont' : 'n\'a'} pas pris ce qu'on y collait.` : '',
      done.more ? `${plural(done.more, 'ligne')} de trop : ce tableau garde les siennes.` : ''].filter(Boolean).join(' '));
  });

  // Ce qu'un collage a laissé de côté, dit un moment au pied de la grille.
  let noted = null;
  function note(text) {
    clearTimeout(noted);
    grid.querySelector('.ft-said')?.remove();
    if (!text) return;
    grid.append(h('div', { class: 'ft-said', role: 'status' }, text));
    noted = setTimeout(() => grid.querySelector('.ft-said')?.remove(), 6000);
  }

  // --- La souris ---

  const partOf = (target, cls) => (target instanceof Element ? target.closest('.' + cls) : null);
  // Une fenêtre qui met sa vue à l'échelle agrandit la grille : la souris compte en pixels de l'écran, les places non.
  const scaled = () => grid.getBoundingClientRect().width / grid.offsetWidth || 1;
  let drag = null;                  // ce qu'on tire : { size : le rang d'une colonne, x, w } ou { from : 'cell', 'row' ou 'col' }
  let edge = { c: -1, at: 0 };      // le dernier appui sur le bord d'une colonne : le second, aussitôt, lui rend sa largeur

  grid.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || partOf(e.target, 'ft-edit')) return;
    if (edit && !commit()) stop();
    const size = partOf(e.target, 'ft-size');
    const cell = partOf(e.target, 'ft-td');
    const num = partOf(e.target, 'ft-num');
    const title = partOf(e.target, 'ft-th');
    if (partOf(e.target, 'ft-del') || partOf(e.target, 'ft-delcol')) return;
    if (size) {
      const c = Number(size.dataset.c);
      const again = edge.c === c && e.timeStamp - edge.at < 500;
      edge = { c: again ? -1 : c, at: e.timeStamp };
      if (again) {
        delete widths[cols[c].id];
        measure();
        paint();
        return;
      }
      drag = { size: c, x: e.clientX, w: layout.at[c].w };
      grid.setPointerCapture(e.pointerId);
    } else if (cell) {
      pick(Number(cell.dataset.r), Number(cell.dataset.c), { extend: e.shiftKey });
      drag = { from: 'cell' };
    } else if (num) {
      pick(Number(num.dataset.r), 0, { extend: e.shiftKey, whole: 'row' });
      drag = { from: 'row' };
    } else if (title) {
      pick(0, Number(title.dataset.c), { extend: e.shiftKey, whole: 'col' });
      drag = { from: 'col' };
    } else if (partOf(e.target, 'ft-corner')) selectAll();
  });
  grid.addEventListener('pointermove', (e) => {
    if (!(e.buttons & 1)) drag = null;                              // relâché hors de la grille, avant qu'elle ne suive la souris
    if (!drag) return;
    if ('size' in drag) {
      edge.c = -1;
      widths[cols[drag.size].id] = Math.round(clamp(drag.w + (e.clientX - drag.x) / scaled(), 24, 2000));
      measure();
      paint();
      return;
    }
    // La case sous le pointeur, d'après les places : au-delà d'un bord, la grille défile d'elle-même jusqu'à elle.
    const box = grid.getBoundingClientRect();
    const k = scaled();
    const x = (e.clientX - box.left) / k - grid.clientLeft - numW + grid.scrollLeft;
    const y = (e.clientY - box.top) / k - grid.clientTop - headH + grid.scrollTop;
    const c = layout.at.findIndex((p) => x < p.x + p.w);
    const r = clamp(Math.floor(y / rowH), 0, Math.max(0, lines.length - 1));
    const col = c < 0 ? cols.length - 1 : c;
    const next = drag.from === 'row' ? [r, at.c2] : drag.from === 'col' ? [at.r2, col] : [r, col];
    if (next[0] !== at.r2 || next[1] !== at.c2) {
      if (!grid.hasPointerCapture(e.pointerId)) grid.setPointerCapture(e.pointerId);
      pick(next[0], next[1], { extend: true, whole: at.whole });
    }
  });
  for (const name of ['pointerup', 'pointercancel']) grid.addEventListener(name, () => { drag = null; });

  function selectAll() {
    if (!lines.length) return;
    Object.assign(at, { r: 0, c: 0, r2: lines.length - 1, c2: cols.length - 1, whole: '' });
    keep();
    paint();
  }

  grid.addEventListener('click', (e) => {
    const del = partOf(e.target, 'ft-del');
    const drop = partOf(e.target, 'ft-delcol');
    const box = partOf(e.target, 'ft-check');
    if (del) dropLines(Number(del.dataset.r), Number(del.dataset.r));
    else if (drop) dropColumns(Number(drop.dataset.c), Number(drop.dataset.c));
    else if (partOf(e.target, 'ft-add')) addLine(lines.length, 0);
    else if (partOf(e.target, 'ft-newcol')) addColumn();
    else if (box && control) open(Number(box.parentElement.dataset.r), Number(box.parentElement.dataset.c));
    else return;
    if (!edit) grid.focus({ preventScroll: true });
  });
  grid.addEventListener('dblclick', (e) => {
    const cell = partOf(e.target, 'ft-td');
    if (cell && !partOf(e.target, 'ft-check')) open(Number(cell.dataset.r), Number(cell.dataset.c));
  });
  // Une case plus étroite que ce qu'elle dit le dit en entier au passage de la souris.
  grid.addEventListener('pointerover', (e) => {
    const cell = partOf(e.target, 'ft-td') || partOf(e.target, 'ft-title');
    if (!cell) return;
    if (cell.scrollWidth > cell.clientWidth) cell.title = cell.textContent;
    else cell.removeAttribute('title');
  });
  grid.addEventListener('scroll', () => {
    Object.assign(kept, { top: grid.scrollTop, left: grid.scrollLeft });
    paint();
  });

  // --- Le clavier ---

  // Dans une saisie : Entrée valide et descend, Tab valide et passe à droite, Échap abandonne ; Alt+Entrée fait une ligne
  // de plus dans le texte. Au bout de la dernière ligne, Tab en ajoute une.
  function editKey(e) {
    const { node, quick } = edit;
    const leave = (dr, dc) => {
      e.preventDefault();
      let made = null;                 // la ligne que Tab ajoute, au bout de la dernière
      const add = (v) => {
        made = grown(v, lines.length);
        return made ? made.next : v;
      };
      if (!commit(at.c + dc >= cols.length && at.r + 1 >= lines.length ? add : null)) return;
      grid.focus({ preventScroll: true });
      if (made) land(made.r, 0);
      else if (dc && at.c + dc >= cols.length) {
        if (at.r + 1 < lines.length) pick(at.r + 1, 0);
      } else if (dc && at.c + dc < 0) {
        if (at.r > 0) pick(at.r - 1, cols.length - 1);
      } else pick(at.r + dr, at.c + dc);
    };
    if (e.key === 'Enter' && e.altKey && node.tagName === 'TEXTAREA') {
      e.preventDefault();
      node.setRangeText('\n', node.selectionStart, node.selectionEnd, 'end');
      node.dispatchEvent(new Event('input'));
    } else if (e.key === 'Enter') leave(e.shiftKey ? -1 : 1, 0);
    else if (e.key === 'Tab') leave(0, e.shiftKey ? -1 : 1);
    else if (e.key === 'Escape') {
      e.preventDefault();
      stop();
      grid.focus({ preventScroll: true });
    } else if (quick && !e.ctrlKey && !e.shiftKey && !e.altKey && node.tagName === 'TEXTAREA' && ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.key)) {
      leave(e.key === 'ArrowUp' ? -1 : e.key === 'ArrowDown' ? 1 : 0, e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0);
    }
    e.stopPropagation();
  }

  // Sur la grille. Rend vrai pour une touche qu'elle prend : elle n'est plus à la page, ni à l'éditeur.
  function gridKey(e) {
    const mod = e.ctrlKey || e.metaKey;
    const page = Math.max(1, Math.floor((grid.clientHeight - headH) / rowH) - 1);
    const last = lines.length - 1;
    if (at.r < 0 && lines.length && ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'Home', 'End', 'PageUp', 'PageDown'].includes(e.key)) pick(0, 0);
    else if (e.altKey && !mod && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) moveLines(e.key === 'ArrowUp' ? -1 : 1);
    else if (e.key === 'ArrowUp') step(mod ? -lines.length : -1, 0, e.shiftKey);
    else if (e.key === 'ArrowDown') step(mod ? lines.length : 1, 0, e.shiftKey);
    else if (e.key === 'ArrowLeft') step(0, mod ? -cols.length : -1, e.shiftKey);
    else if (e.key === 'ArrowRight') step(0, mod ? cols.length : 1, e.shiftKey);
    else if (e.key === 'PageUp') step(-page, 0, e.shiftKey);
    else if (e.key === 'PageDown') step(page, 0, e.shiftKey);
    else if (e.key === 'Home') pick(mod ? 0 : e.shiftKey ? at.r2 : at.r, 0, { extend: e.shiftKey });
    else if (e.key === 'End') pick(mod ? last : e.shiftKey ? at.r2 : at.r, cols.length - 1, { extend: e.shiftKey });
    else if (mod && e.key.toLowerCase() === 'a' && !e.altKey) selectAll();
    else if (mod && ['c', 'x', 'v'].includes(e.key.toLowerCase()) && !e.altKey) {
      e.stopPropagation();          // le navigateur en fait un « copy », un « cut », un « paste » (plus haut)
      return false;
    } else if (e.key === 'Escape' && (at.r !== at.r2 || at.c !== at.c2 || at.whole)) pick(at.r, at.c);
    else if (!control) return false;
    else if (e.key === 'Enter' || e.key === 'F2') return open(at.r, at.c) || lines.length > 0;
    else if (e.key === ' ' && cols[at.c]?.type === 'bool') open(at.r, at.c);
    else if (e.key === 'Insert' && !mod && !e.shiftKey) addLine(Math.max(0, range().r1));
    else if (e.key === 'Delete' && mod) {
      const { r1, r2, c1, c2 } = range();
      if (at.whole === 'col') dropColumns(c1, c2);
      else dropLines(r1, r2);
    } else if (e.key === 'Delete' || e.key === 'Backspace') clear();
    else if (writes(e)) {
      // Taper remplace : la saisie s'ouvre vide, et le navigateur y écrit la touche. Une case à cocher n'a pas de texte.
      if (cols[at.c]?.type === 'bool') return true;
      if (open(at.r, at.c, true)) e.stopPropagation();
      return false;
    } else return false;
    return true;
  }
  grid.addEventListener('keydown', (e) => {
    if (edit && e.target === edit.node) editKey(e);
    else if (gridKey(e)) {
      e.preventDefault();
      e.stopPropagation();
    }
  });
  // Le clavier arrive sur la grille : il y a une case choisie, la première si l'on n'en avait pas.
  grid.addEventListener('focus', () => { if (at.r < 0 && lines.length) pick(0, 0); });

  // --- Sa taille ---

  // À sa première place sur la page, elle retrouve le défilement qu'elle avait, ou celui qu'on lui a demandé hors de vue
  // (line) ; ensuite, elle suit la taille qu'on lui donne — celle d'un onglet qu'on montre compris.
  let placed = false;
  new ResizeObserver(() => {
    measure();
    if (!placed && grid.clientHeight) {
      placed = true;
      grid.scrollTop = kept.top || 0;
      grid.scrollLeft = kept.left || 0;
    }
    paint();
    followEdit();
  }).observe(grid);

  // La dernière ligne reste en vue quand le programme en ajoute (« follow »), tant qu'on n'a pas fait défiler vers le haut.
  const atEnd = () => !placed || grid.scrollTop + grid.clientHeight >= grid.scrollHeight - rowH / 2;

  refresh();
  return {
    set(v) {
      const follow = props.follow === true && !edit && atEnd();
      const before = lines.length;
      if (!given) Object.assign(at, chosenBefore());
      given = true;
      value = v ?? (isDict(type) ? {} : []);
      refresh();
      if (follow && lines.length !== before && placed) {
        grid.scrollTop = grid.scrollHeight;
        paint();
      }
    },
    get: () => value,
    // Fait défiler jusqu'à une ligne, en haut du tableau ; négative, ou au-delà : la dernière. Hors de vue — sur un autre onglet,
    // un autre écran —, il ne défile pas : il s'y mettra en se montrant.
    line(k) {
      kept.top = k < 0 || k >= lines.length ? lines.length * rowH : k * rowH;
      if (grid.clientHeight) grid.scrollTop = kept.top;
      else placed = false;
    },
    // Sur la feuille d'un éditeur : cerne le titre de la colonne que règle sa fiche — '' : la première ; null : aucune.
    mark(id) {
      const all = id === null ? [] : columnsOf(type, value, env.fields, props);
      const aim = (all.find((c) => c.id === id) || all[0])?.id ?? null;
      if (aim === marked) return;
      marked = aim;
      reveal(-1, cols.findIndex((c) => c.id === marked));
      paint();
    },
  };
}
