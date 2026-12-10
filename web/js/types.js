// types.js — les types de données vus par l'éditeur, et la saisie de leurs valeurs.
//
// Un type s'écrit comme dans les fichiers : « f64 », « i32 », « bool », « string » ; suivi de « [] »
// pour un tableau (« f64[] ») et d'autant de « [] » que de dimensions (« f64[][] »). Les blocs
// génériques déclarent « num » (un nombre) ou « any » (n'importe quoi) ; « unknown » : pas encore connu.

import { clamp } from './util.js';

const BASES = {
  f64: { abbr: 'DBL', label: 'flottant (DBL)', many: 'de flottants (DBL)', cpp: 'double' },
  i32: { abbr: 'I32', label: 'entier (I32)', many: 'd\'entiers (I32)', cpp: 'int32_t' },
  bool: { abbr: 'TF', label: 'booléen', many: 'de booléens', cpp: 'bool' },
  string: { abbr: 'abc', label: 'chaîne', many: 'de chaînes', cpp: 'std::string' },
  num: { abbr: 'num', label: 'numérique', many: 'de nombres', cpp: '?' },
  any: { abbr: '?', label: 'quelconque', many: '', cpp: '?' },
  unknown: { abbr: '?', label: 'indéterminé', many: '', cpp: '?' },
};

export const BASE_TYPES = [['f64', 'Flottant (DBL)'], ['i32', 'Entier (I32)'], ['bool', 'Booléen'], ['string', 'Chaîne']];
export const MAX_RANK = 4;

// « f64[][] » -> { base: 'f64', rank: 2 }.
export function splitType(type) {
  let base = typeof type === 'string' ? type : 'unknown';
  let rank = 0;
  while (base.endsWith('[]')) {
    base = base.slice(0, -2);
    rank++;
  }
  return Object.prototype.hasOwnProperty.call(BASES, base) && rank <= MAX_RANK ? { base, rank } : { base: 'unknown', rank: 0 };
}

export const baseOf = (type) => splitType(type).base;
export const rankOf = (type) => splitType(type).rank;
export const makeType = (base, rank) => base + '[]'.repeat(rank);

// Type complètement déterminé : une valeur simple ou un tableau de flottants, d'entiers, de booléens ou de chaînes.
export function isConcrete(type) {
  const base = baseOf(type);
  return base === 'f64' || base === 'i32' || base === 'bool' || base === 'string';
}

export function typeLabel(type) {
  const { base, rank } = splitType(type);
  if (!rank) return BASES[base].label;
  const what = rank === 1 ? 'tableau' : `tableau à ${rank} dimensions`;
  return BASES[base].many ? `${what} ${BASES[base].many}` : what;
}

// Abréviation d'un type, portée par les constantes de la palette : DBL, [DBL] pour un tableau.
export function typeAbbr(type) {
  const { base, rank } = splitType(type);
  return '['.repeat(rank) + BASES[base].abbr + ']'.repeat(rank);
}

// Classes CSS d'un type : la couleur vient du type de base, l'épaisseur du trait du nombre de dimensions.
export function typeClass(type) {
  const { base, rank } = splitType(type);
  return 't-' + base + (rank === 1 ? ' arr' : rank > 1 ? ' arr arr2' : '');
}

export function cppType(type) {
  const { base, rank } = splitType(type);
  let s = BASES[base].cpp;
  for (let k = 0; k < rank; k++) s = `std::vector<${s}>`;
  return s;
}

// --- Entiers en hexadécimal et en binaire ------------------------------------------------------

// Bases d'affichage d'un entier : sur le diagramme, dans les propriétés, et à la fin du programme.
export const INT_BASES = [['', 'Décimal'], ['hex', 'Hexadécimal'], ['bin', 'Binaire']];

// Le type est-il fait d'entiers : I32, tableau d'I32… ?
export function isIntegerType(type) {
  return isConcrete(type) && splitType(type).base === 'i32';
}

// Un entier dans sa base d'affichage : 0x0FFF (un nombre pair de chiffres, deux au moins),
// 0b0101_1010 (des groupes de quatre chiffres) ; un entier négatif, par son motif de 32 bits. Le
// programme écrit de même (flrt::shown_int).
export function intText(value, base) {
  const n = Math.round(Number(value) || 0) | 0;
  if (base !== 'hex' && base !== 'bin') return String(n);
  const step = base === 'hex' ? 2 : 4;
  let digits = (n >>> 0).toString(base === 'hex' ? 16 : 2).toUpperCase();
  while (digits.length % step) digits = '0' + digits;
  return base === 'hex' ? '0x' + digits : '0b' + digits.replace(/(.{4})(?=.)/g, '$1_');
}

// Lit un entier comme le programme lit ses options (flrt::parse_i32) : espaces autour, signe
// facultatif, 0x pour l'hexadécimal, 0b pour le binaire, « _ » entre deux chiffres. Hors du décimal,
// un nombre sans signe est un motif de 32 bits : 0xFFFFFFFF vaut -1. Renvoie { ok, value }.
export function parseInteger(text) {
  const m = /^\s*([+-]?)(0[xX](?=[0-9A-Za-z_])|0[bB](?=[0-9A-Za-z_]))?([0-9A-Za-z_]+)\s*$/.exec(String(text));
  if (!m) return { ok: false };
  const radix = !m[2] ? 10 : /x/i.test(m[2]) ? 16 : 2;
  const body = m[3];
  if (/^_|_$|__/.test(body)) return { ok: false };
  const digits = body.replace(/_/g, '');
  const valid = radix === 16 ? /^[0-9a-fA-F]+$/ : radix === 2 ? /^[01]+$/ : /^[0-9]+$/;
  if (!valid.test(digits)) return { ok: false };
  const big = BigInt((radix === 16 ? '0x' : radix === 2 ? '0b' : '') + digits);
  if (m[1] === '-') return big <= 2147483648n ? { ok: true, value: Number(-big) } : { ok: false };
  if (radix === 10 || m[1] === '+') return big <= 2147483647n ? { ok: true, value: Number(big) } : { ok: false };
  return big <= 4294967295n ? { ok: true, value: Number(BigInt.asIntN(32, big)) } : { ok: false };
}

// --- Valeurs -----------------------------------------------------------------------------------

// Valeur de départ d'un type : 0, faux, chaîne vide, tableau vide.
export function defaultValue(type) {
  const { base, rank } = splitType(type);
  if (rank) return [];
  return base === 'bool' ? false : base === 'string' ? '' : 0;
}

function formatScalar(base, value, intBase) {
  switch (base) {
    case 'bool': return value ? 'VRAI' : 'FAUX';
    case 'string': return '"' + String(value ?? '').replace(/\n/g, '↵') + '"';
    case 'i32': return intText(value, intBase);
    default: return String(Number(value) || 0);
  }
}

// Texte affiché sur le diagramme pour une constante : 2.5, "abc", VRAI, [1; 2.5; 4], 0x0FFF.
// intBase : base d'affichage d'un entier, « hex » ou « bin » ; décimal par défaut.
export function formatValue(type, value, intBase = '') {
  const { base, rank } = splitType(type);
  if (!rank) return formatScalar(base, value, intBase);
  const items = Array.isArray(value) ? value : [];
  if (!items.length) return '[ ]';
  if (rank > 1) return '[' + items.map((row) => formatValue(makeType(base, rank - 1), row, intBase)).join(' ') + ']';
  return '[' + items.map((v) => (base === 'bool' ? (v ? 'V' : 'F') : formatScalar(base, v, intBase))).join('; ') + ']';
}

// Les valeurs de ce type se saisissent-elles au clavier ? Oui jusqu'à deux dimensions, sauf pour un
// tableau de chaînes à deux dimensions.
export function isEditable(type) {
  const { base, rank } = splitType(type);
  return isConcrete(type) && (rank < 2 || (rank === 2 && base !== 'string'));
}

// La saisie occupe-t-elle plusieurs lignes ? (une chaîne, une chaîne par ligne, une rangée par ligne)
export function isMultiline(type) {
  const { base, rank } = splitType(type);
  return base === 'string' || rank > 1;
}

// Rappel de la façon de saisir un tableau, à placer sous le champ.
export function valueHint(type) {
  const { base, rank } = splitType(type);
  if (!rank) return '';
  if (!isEditable(type)) return 'Ce tableau ne se saisit pas ici ; sa valeur se modifie dans le fichier du VI.';
  if (rank > 1) return 'Une rangée par ligne ; dans une rangée, des valeurs séparées par un espace ou un point-virgule.';
  if (base === 'string') return 'Une chaîne par ligne.';
  if (base === 'bool') return 'V ou F, séparés par un espace ou un point-virgule.';
  return 'Valeurs séparées par un espace ou un point-virgule.';
}

// Texte de saisie d'une valeur, celui que parseValue relit : « 2.5 », « 1; 2.5; 4 », « 0x0FFF ».
export function valueText(type, value, intBase = '') {
  const { base, rank } = splitType(type);
  if (!rank) {
    if (base === 'string') return String(value ?? '');
    if (base === 'bool') return value ? 'vrai' : 'faux';
    if (base === 'i32') return intText(value ?? 0, intBase);
    return String(value ?? 0);
  }
  const items = Array.isArray(value) ? value : [];
  if (rank > 1) return items.map((row) => valueText(makeType(base, rank - 1), row, intBase)).join('\n');
  if (base === 'string') return items.map((v) => String(v ?? '').replace(/\n/g, ' ')).join('\n');
  if (base === 'bool') return items.map((v) => (v ? 'V' : 'F')).join('; ');
  if (base === 'i32') return items.map((v) => intText(v, intBase)).join('; ');
  return items.map((v) => String(Number(v) || 0)).join('; ');
}

const TRUE_WORDS = new Set(['v', 'vrai', 'true', 't', 'oui', '1']);
const FALSE_WORDS = new Set(['f', 'faux', 'false', 'non', '0']);

function parseScalar(base, text) {
  if (base === 'string') return { ok: true, value: text };
  const word = text.trim();
  if (base === 'bool') {
    const k = word.toLowerCase();
    if (TRUE_WORDS.has(k)) return { ok: true, value: true };
    if (FALSE_WORDS.has(k)) return { ok: true, value: false };
    return { ok: false };
  }
  if (base === 'i32') {
    // 0x1F, 0b0101_1010, -0x10 : comme dans le programme. Un nombre à virgule s'arrondit, plus bas.
    const integer = parseInteger(word);
    if (integer.ok || /^[+-]?0[xXbB]/.test(word)) return integer;
  }
  const n = Number(word.replace(',', '.'));   // la virgule décimale est acceptée
  if (word === '' || Number.isNaN(n)) return { ok: false };
  return { ok: true, value: base === 'i32' ? clamp(Math.round(n), -2147483648, 2147483647) : n };
}

// Lit une valeur saisie. Renvoie { ok, value } ; ok est faux si le texte ne convient pas au type.
export function parseValue(type, text) {
  const { base, rank } = splitType(type);
  if (!rank) return parseScalar(base, text);
  if (!isEditable(type)) return { ok: false };
  const source = String(text).replace(/\r/g, '');

  const row = (line) => {
    const out = [];
    for (const word of line.split(/[;\s]+/)) {
      if (!word) continue;
      const item = parseScalar(base, word);
      if (!item.ok) return null;
      out.push(item.value);
    }
    return out;
  };

  if (rank > 1) {
    const rows = [];
    for (const line of source.split('\n')) {
      if (!line.trim()) continue;
      const items = row(line);
      if (!items) return { ok: false };
      rows.push(items);
    }
    return { ok: true, value: rows };
  }
  if (base === 'string') return { ok: true, value: source === '' ? [] : source.split('\n') };
  const items = row(source);
  return items ? { ok: true, value: items } : { ok: false };
}

// Adapte une valeur à un nouveau type (changement du type d'une variable) : les nombres et les
// booléens se convertissent ; ce qui n'a pas la bonne forme repart de la valeur de départ.
export function convertValue(value, type) {
  const { base, rank } = splitType(type);
  const depth = (v) => (Array.isArray(v) ? 1 + (v.length ? depth(v[0]) : 0) : 0);
  if (rank) {
    if (!Array.isArray(value) || (value.length && depth(value) !== rank)) return [];
    return value.map((v) => convertValue(v, makeType(base, rank - 1)));
  }
  if (Array.isArray(value)) return defaultValue(type);
  if (base === 'bool') return value === true || value === 'true' || (typeof value === 'number' && value !== 0);
  if (base === 'string') return value === undefined || value === null ? '' : String(value);
  const n = Number(value);
  const num = Number.isFinite(n) ? n : 0;
  return base === 'i32' ? Math.round(num) : num;
}
