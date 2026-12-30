// debugvalue.js — la valeur d'un fil, telle que le programme débogué la donne, écrite pour être lue : en une ligne, ou
// ligne par ligne quand elle a des parties. Rien de la page ici : tests/editeur.test.mjs l'essaie sous Node.
//
// Ce que donne le programme (resources/debug_transport.cpp, Reader) : du JSON ordinaire, plus quelques formes. Un nombre qui
// ne s'écrit pas en JSON est un texte (« NaN », « Infinity », un entier de plus de 2^53) ; ce qui a été coupé dit sa taille
// entière, { "~n": 5000, "~": […] } ou { "~n": 5000, "~s": "…" } ; des octets qui ne sont pas un texte, { "hex": "…" } ; ce
// qu'un fil ne fait que désigner, { "~r": "File « mesures » (3)" }. Un cluster a pour clés les identifiants de ses champs.

import { splitType, makeType, isMatrix, isDict, isCluster, isEnum, enumName, isIntBase, isFloatBase } from './types.js';

const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const grouped = (n) => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '\u202f');

// La valeur, et sa taille entière quand elle a été coupée (null sinon).
function whole(v) {
  if (!isObj(v) || !('~n' in v)) return { v, total: null };
  return { v: '~' in v ? v['~'] : '~s' in v ? v['~s'] : { hex: v.hex }, total: v['~n'] };
}

const ODD = { NaN: 'NaN', Infinity: 'Inf', '-Infinity': '-Inf' };
// Un nombre ; digits : combien de chiffres en garder (0 : tous).
function numberText(v, digits = 0) {
  if (typeof v !== 'number') return ODD[v] || String(v);
  return String(digits && !Number.isInteger(v) ? Number(v.toPrecision(digits)) : v);
}

function textOf(s, cut) {
  return '"' + String(s).replace(/\n/g, '↵') + (cut ? '…' : '') + '"';
}

// Une valeur sans parties ; null si elle en a (un tableau, un cluster, un dictionnaire).
function single(type, value, digits) {
  const { v, total } = whole(value);
  const { base, rank } = splitType(type);
  if (v === null || v === undefined) return '…';
  if (typeof v === 'boolean') return v ? 'VRAI' : 'FAUX';
  if (typeof v === 'number') return isEnum(type) ? enumName(base, v) : numberText(v, digits);
  if (typeof v === 'string') return !rank && (isIntBase(base) || isFloatBase(base)) ? numberText(v) : textOf(v, total !== null);
  if (isObj(v)) {
    if ('~r' in v) return v['~r'];
    if ('hex' in v) return (v.hex.match(/../g) || []).join(' ').toUpperCase() + (total !== null ? ' …' : '');
    if (type === 'image') return v.w && v.h ? `image ${v.w} × ${v.h}` : 'image vide';
    if (type === 'sound') return soundText(v);
    return null;
  }
  if (base === 'c64' && !rank) {
    const [re, im] = v;
    const minus = typeof im === 'number' ? im < 0 || Object.is(im, -0) : String(im).startsWith('-');
    const size = typeof im === 'number' ? Math.abs(im) : String(im).replace('-', '');
    return numberText(re, digits) + (minus ? '-' : '+') + numberText(size, digits) + 'i';
  }
  return null;
}

function soundText(v) {
  if (!v.n) return 'son vide';
  const seconds = v.fe ? `${numberText(v.n / v.fe, 3)} s, ` : '';
  return `son : ${seconds}${v.voies} voie${v.voies > 1 ? 's' : ''}, ${grouped(v.fe)} Hz`;
}

// Les parties d'une valeur : [{ name, type, v }], et combien elle en a. fieldsOf : le nom d'un cluster -> ses champs.
function partsOf(type, value, fieldsOf) {
  const { v, total } = whole(value);
  if (isMatrix(type)) return { kind: 'array', total: total ?? v.length, parts: v.map((row) => ({ name: '', type: 'f64[]', v: row })) };
  if (Array.isArray(v)) {
    const { base, rank } = splitType(type);
    const item = rank ? makeType(base, rank - 1) : 'any';
    return { kind: 'array', total: total ?? v.length, parts: v.map((one) => ({ name: '', type: item, v: one })) };
  }
  const keys = Object.keys(v);
  if (isDict(type)) {
    const { item } = splitType(type);
    return { kind: 'dict', total: total ?? keys.length, parts: keys.map((key) => ({ name: key, type: item, v: v[key] })) };
  }
  // Un cluster : ses champs dans l'ordre du type. Sans son type (un fil générique), les clés telles quelles.
  const fields = isCluster(type) ? fieldsOf(splitType(type).base) : null;
  const parts = fields ? fields.filter((f) => f.id in v).map((f) => ({ name: f.name, type: f.type, v: v[f.id] }))
    : keys.map((key) => ({ name: key, type: 'any', v: v[key] }));
  return { kind: 'cluster', total: total ?? parts.length, parts };
}

const none = () => null;

// En une ligne : 12.5, "abc", VRAI, [1; 2; 3; …], {tension = 5; nom = "U1"}. max : la place, en caractères ; digits : les
// chiffres gardés d'un nombre à virgule (0 : tous).
export function valueLine(type, value, { fieldsOf = none, max = 80, digits = 0 } = {}) {
  const one = single(type, value, digits);
  if (one !== null) return one.length > max ? one.slice(0, Math.max(1, max - 1)) + '…' : one;
  const { kind, total, parts } = partsOf(type, value, fieldsOf);
  const [open, close] = kind === 'array' ? '[]' : '{}';
  if (!total) return open + ' ' + close;
  const nested = kind === 'array' && parts.length > 0 && single(parts[0].type, parts[0].v, digits) === null;
  const sep = nested ? ' ' : '; ';
  let out = open;
  for (let k = 0; k < parts.length; k++) {
    const p = parts[k];
    const head = (k ? sep : '') + (kind === 'array' ? '' : p.name + ' = ');
    const room = max - out.length - head.length - 1;
    if (room < 3) return out + (k ? sep : '') + '…' + close;
    const flag = kind === 'array' && typeof p.v === 'boolean';
    out += head + (flag ? (p.v ? 'V' : 'F') : valueLine(p.type, p.v, { fieldsOf, max: room, digits }));
  }
  return out + (parts.length < total ? sep + '…' : '') + close;
}

// Sa taille, si elle en a une : « 1 000 éléments », « 3 × 4 », « 12 entrées », « 5 000 caractères ».
export function valueSize(type, value) {
  const { v, total } = whole(value);
  const many = (n, word) => `${grouped(n)} ${word}${n > 1 ? 's' : ''}`;
  if (typeof v === 'string') {
    const { base, rank } = splitType(type);
    if (total !== null) return many(total, 'octet');   // coupé : le programme ne compte que des octets
    return base === 'string' && !rank && v.length > 0 ? many(v.length, 'caractère') : '';
  }
  if (isObj(v) && 'hex' in v) return many(total ?? v.hex.length / 2, 'octet');
  if (single(type, value, 0) !== null) return '';
  if (Array.isArray(v)) {
    const rows = total ?? v.length;
    if ((isMatrix(type) || splitType(type).rank > 1) && rows) {
      const first = whole(v[0]);
      if (Array.isArray(first.v)) return `${grouped(rows)} × ${grouped(first.total ?? first.v.length)}`;
    }
    return many(rows, 'élément');
  }
  return isDict(type) ? many(total ?? Object.keys(v).length, 'entrée') : '';
}

// Ligne par ligne, pour une bulle ou une sonde : [{ depth, name, text }], limit lignes au plus ; more : ce qui n'y est pas. Un
// cluster donne un champ par ligne, et les champs d'un cluster qu'il contient dessous ; un tableau, un dictionnaire, un
// élément par ligne ; un texte, ses lignes ; le reste, la seule ligne de sa valeur.
export function valueRows(type, value, { fieldsOf = none, limit = 12, max = 80 } = {}) {
  const rows = [];
  let more = 0;
  const { v, total } = whole(value);
  if (typeof v === 'string' && splitType(type).base === 'string' && v.includes('\n')) {
    const lines = v.split('\n');
    for (const line of lines.slice(0, limit)) rows.push({ depth: 0, name: '', text: line });
    return { rows, more: Math.max(0, lines.length - limit) || (total !== null ? 1 : 0) };
  }
  const walk = (t, one, depth) => {
    const { kind, total: count, parts } = partsOf(t, one, fieldsOf);
    parts.forEach((p, k) => {
      if (rows.length >= limit) {
        more++;
        return;
      }
      const name = kind === 'array' ? `[${k}]` : p.name;
      const deep = depth < 3 && kind !== 'array' && isCluster(p.type) && !splitType(p.type).rank && single(p.type, p.v, 0) === null;
      rows.push({ depth, name, text: deep ? '' : valueLine(p.type, p.v, { fieldsOf, max }) });
      if (deep) walk(p.type, p.v, depth + 1);
    });
    if (!depth) more += Math.max(0, count - parts.length);
  };
  if (hasParts(type, value)) walk(type, value, 0);
  else rows.push({ depth: 0, name: '', text: valueLine(type, value, { fieldsOf, max: max * 4 }) });
  return { rows, more };
}

// A-t-elle des parties à montrer ligne par ligne ? Un tableau vide n'en a pas.
export function hasParts(type, value) {
  const { v } = whole(value);
  if (typeof v === 'string') return splitType(type).base === 'string' && v.includes('\n');
  return single(type, value, 0) === null && Object.keys(v).length > 0;
}
