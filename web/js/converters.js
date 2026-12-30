// converters.js — les convertisseurs des aides à l'écriture (aidsheet.js) : une couleur, un nombre, des caractères, lus sous
// toutes les écritures du C et du C++, rendus dans celle qu'on veut. Pur, sans DOM : essayé sous Node (tests/code.test.mjs).

// --- Une couleur ---------------------------------------------------------------------------------------

// Les écritures d'une couleur : [clé, nom, l'en-tête qu'il faut]. Celles d'une fonction ou d'une macro s'insèrent telles quelles.
export const COLOR_FORMATS = [
  ['#', '#RRGGBB'], ['0x', '0xRRGGBB'], ['0xa', '0xAARRGGBB (GDI+, QRgb)'], ['int', 'Entier décimal'],
  ['rgb', 'rgb(r, g, b)'], ['rgba', 'rgba(r, g, b, a)'], ['list', 'r, g, b'], ['list4', 'r, g, b, a'], ['brace', '{ r, g, b, a } (SDL_Color)'],
  ['float', 'Flottants de 0 à 1 (OpenGL)'], ['RGB', 'RGB(r, g, b) (Windows)', 'windows.h'], ['QColor', 'QColor(r, g, b, a) (Qt)', 'QColor'],
];

const hex2 = (n) => n.toString(16).toUpperCase().padStart(2, '0');
const byte = (n) => Math.min(255, Math.max(0, Math.round(n)));
const real = (n, digits) => String(Number(n.toFixed(digits)));

export function writeColor({ r, g, b, a = 255 }, format) {
  const bare = hex2(r) + hex2(g) + hex2(b);
  switch (format) {
    case '0x': return '0x' + bare;
    case '0xa': return '0x' + hex2(a) + bare;
    case 'int': return String(r * 65536 + g * 256 + b);
    case 'rgb': return `rgb(${r}, ${g}, ${b})`;
    case 'rgba': return `rgba(${r}, ${g}, ${b}, ${real(a / 255, 3)})`;
    case 'list': return `${r}, ${g}, ${b}`;
    case 'list4': return `${r}, ${g}, ${b}, ${a}`;
    case 'brace': return `{ ${r}, ${g}, ${b}, ${a} }`;
    case 'float': return [r, g, b, a].map((n) => (n / 255).toFixed(3) + 'f').join(', ');
    case 'RGB': return `RGB(${r}, ${g}, ${b})`;
    case 'QColor': return a === 255 ? `QColor(${r}, ${g}, ${b})` : `QColor(${r}, ${g}, ${b}, ${a})`;
    default: return a === 255 ? '#' + bare : '#' + bare + hex2(a);
  }
}

// La couleur qu'un texte écrit, et son écriture : { r, g, b, a, format } ; null, ce n'en est pas une.
export function readColor(text) {
  const t = text.trim();
  const of = (hex, a, format) => ({ r: parseInt(hex.slice(0, 2), 16), g: parseInt(hex.slice(2, 4), 16), b: parseInt(hex.slice(4, 6), 16), a, format });
  let m = /^#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/i.exec(t);
  if (m) {
    const hex = m[1].length === 3 ? [...m[1]].map((c) => c + c).join('') : m[1];
    return of(hex, hex.length === 8 ? parseInt(hex.slice(6), 16) : 255, '#');
  }
  if ((m = /^0x([0-9a-f]{6})$/i.exec(t))) return of(m[1], 255, '0x');
  if ((m = /^0x([0-9a-f]{2})([0-9a-f]{6})$/i.exec(t))) return of(m[2], parseInt(m[1], 16), '0xa');
  if (/^\d+$/.test(t) && Number(t) <= 0xffffff) return of(Number(t).toString(16).padStart(6, '0'), 255, 'int');
  m = /^(rgba?|RGB|QColor|SDL_Color|\(SDL_Color\))?\s*([({]?)([^(){}]*)([)}]?)$/.exec(t);
  if (!m || (m[1] && !m[2]) || !!m[2] !== !!m[4]) return null;
  const parts = m[3].split(',').map((p) => p.trim());
  if (parts.length < 3 || parts.length > 4 || parts.some((p) => !/^(\d+(\.\d*)?|\.\d+)[f%]?$/.test(p))) return null;
  const values = parts.map(parseFloat);
  // Des composantes de 0 à 1 : des flottants, écrits comme tels.
  if (!/^rgba?$/.test(m[1] || '') && parts.some((p) => /[.f]/.test(p))) {
    if (values.some((v) => v > 1)) return null;
    const [r, g, b, a = 1] = values.map((v) => byte(v * 255) / 1);
    return { r, g, b, a: parts.length === 4 ? a : 255, format: 'float' };
  }
  const css = m[1] === 'rgba' || m[1] === 'rgb';
  const alpha = parts.length === 3 ? 255 : css ? byte((parts[3].endsWith('%') ? values[3] / 100 : values[3]) * 255) : values[3];
  if ([...values.slice(0, 3), alpha].some((v) => v > 255)) return null;
  const [r, g, b] = values.map(byte);
  const format = css ? (parts.length === 4 ? 'rgba' : 'rgb') : m[1] === 'RGB' ? 'RGB' : m[1] === 'QColor' ? 'QColor' : m[2] === '{' ? 'brace' : parts.length === 4 ? 'list4' : 'list';
  return { r, g, b, a: byte(alpha), format };
}

const COLORS = /#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b|\b0[xX](?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6})\b|\b(?:rgba?|RGB|QColor|SDL_Color)\s*[({][^(){}\n]*[)}]/g;

// La couleur écrite là où est le curseur : { from, to, color } ; null, il n'y en a pas. sure : ce qui ne peut être qu'une
// couleur (« 0x336699 » peut n'être qu'un nombre).
export function colorAt(text, at) {
  const bol = text.lastIndexOf('\n', at - 1) + 1;
  const eol = text.indexOf('\n', at) < 0 ? text.length : text.indexOf('\n', at);
  for (const m of text.slice(bol, eol).matchAll(COLORS)) {
    const from = bol + m.index;
    const to = from + m[0].length;
    if (from > at || to < at) continue;
    const color = readColor(m[0]);
    if (color) return { from, to, color, sure: !color.format.startsWith('0x') };
  }
  return null;
}

// --- Un nombre --------------------------------------------------------------------------------------------

const TOKEN = /\s*(?:(0[xX][0-9a-fA-F]+(?:['_][0-9a-fA-F]+)*|0[bB][01]+(?:['_][01]+)*|\d[0-9a-fA-F]*[hH](?!\w)|[01]+[bB](?!\w)|\d+(?:['_]\d+)*)([uUlLzZ]{0,3})(?![\w.])|'(\\(?:x[0-9a-fA-F]{1,2}|[0-7]{1,3}|.)|[^'\\])'|(<<|>>|[-+*/%&|^~(),]|rol\b|ror\b|gray\b))/y;
const LEVEL = { '|': 1, '^': 2, '&': 3, '<<': 4, '>>': 4, '+': 5, '-': 5, '*': 6, '/': 6, '%': 6 };
const ESCAPES = { n: 10, t: 9, r: 13, 0: 0, a: 7, b: 8, f: 12, v: 11, "'": 39, '"': 34, '\\': 92, '?': 63 };

function literal(text) {
  const t = text.replace(/['_]/g, '');
  if (/^0[xb]/i.test(t)) return BigInt(t.toLowerCase());
  if (/h$/i.test(t)) return BigInt('0x' + t.slice(0, -1));
  if (/^[01]+b$/i.test(t)) return BigInt('0b' + t.slice(0, -1));
  if (/^0\d+$/.test(t)) {
    if (/[89]/.test(t)) throw new Error('Un nombre qui commence par 0 est en octal : ses chiffres vont de 0 à 7.');
    return BigInt('0o' + t.slice(1));
  }
  return BigInt(t);
}

const charCode = (text) => (text[0] !== '\\' ? text.codePointAt(0) : text[1] === 'x' ? parseInt(text.slice(2), 16) : /^\\[0-7]/.test(text) ? parseInt(text.slice(1), 8) : ESCAPES[text[1]] ?? text.charCodeAt(1));

// Ce que vaut une expression entière du C — 0xF0 | 3, 1 << 5, ~0x0F, 'A' + 1 — ou un nombre à virgule : { value } ; { real } en
// plus pour un nombre à virgule, value étant alors ses bits ; { error } : ce qui ne va pas. bits sert à rol, ror et gray, et aux
// bits d'un nombre à virgule.
export function readNumber(text, bits = 32) {
  const t = text.trim();
  if (!t) return { error: '' };
  if (/^[-+]?(?:\d+\.\d*|\.\d+|\d+,\d+|\d+(?=[eE]))(?:[eE][-+]?\d+)?[fFlL]?$/.test(t)) {
    const n = parseFloat(t.replace(',', '.'));
    return { value: bitsOf(n, bits === 64 ? 64 : 32), real: n };
  }
  const tokens = [];
  TOKEN.lastIndex = 0;
  while (TOKEN.lastIndex < t.length) {
    const from = TOKEN.lastIndex;
    const m = TOKEN.exec(t);
    if (!m) return { error: `« ${t.slice(from).trim()} » ne se lit pas.` };
    tokens.push(m[4] ? { op: m[4] } : { value: m[1] !== undefined ? m[1] : null, char: m[3] });
  }
  let k = 0;
  const wide = (n) => BigInt.asUintN(bits, n);
  const small = (n) => {
    if (n < 0n || n > 255n) throw new Error('Un décalage va de 0 à 255.');
    return n;
  };
  const need = (op) => {
    if (tokens[k]?.op !== op) throw new Error(tokens[k] ? `« ${op} » attendu.` : 'Le calcul n\'est pas fini.');
    k++;
  };
  function one() {
    const t0 = tokens[k++];
    if (!t0) throw new Error('Le calcul n\'est pas fini.');
    if (!t0.op) return t0.char !== undefined ? BigInt(charCode(t0.char)) : literal(t0.value);
    if (t0.op === '(') {
      const v = many(0);
      need(')');
      return v;
    }
    if (t0.op === '-') return -one();
    if (t0.op === '+') return one();
    if (t0.op === '~') return ~one();
    if (t0.op === 'gray') {
      need('(');
      let v = wide(many(0));
      need(')');
      for (let shift = 1n; shift < BigInt(bits); shift <<= 1n) v ^= v >> shift;
      return v;
    }
    if (t0.op === 'rol' || t0.op === 'ror') {
      need('(');
      const v = wide(many(0));
      need(',');
      const by = ((many(0) % BigInt(bits)) + BigInt(bits)) % BigInt(bits);
      need(')');
      const left = t0.op === 'rol' ? by : BigInt(bits) - by;
      return wide((v << left) | (v >> (BigInt(bits) - left)));
    }
    throw new Error(`« ${t0.op} » : il manque un nombre avant.`);
  }
  function many(level) {
    let v = one();
    for (;;) {
      const { op } = tokens[k] || {};
      if (!(LEVEL[op] > level)) return v;
      k++;
      const w = many(LEVEL[op]);
      if ((op === '/' || op === '%') && !w) throw new Error('Division par zéro.');
      v = op === '|' ? v | w : op === '^' ? v ^ w : op === '&' ? v & w : op === '<<' ? v << small(w) : op === '>>' ? v >> small(w)
        : op === '+' ? v + w : op === '-' ? v - w : op === '*' ? v * w : op === '/' ? v / w : v % w;
    }
  }
  try {
    const value = many(0);
    if (k < tokens.length) throw new Error(`« ${tokens[k].op || tokens[k].value || tokens[k].char} » est de trop.`);
    return { value };
  } catch (err) {
    return { error: err.message };
  }
}

const view = new DataView(new ArrayBuffer(8));
function bitsOf(n, bits) {
  if (bits === 64) {
    view.setFloat64(0, n);
    return view.getBigUint64(0);
  }
  view.setFloat32(0, n);
  return BigInt(view.getUint32(0));
}
function realOf(value, bits) {
  if (bits === 64) {
    view.setBigUint64(0, value);
    return view.getFloat64(0);
  }
  view.setUint32(0, Number(value));
  return view.getFloat32(0);
}

// Un nombre à virgule, le plus court qui se relise le même ; « f » au bout d'un float.
function realText(n, bits) {
  if (Number.isNaN(n)) return 'NAN';
  if (!Number.isFinite(n)) return n < 0 ? '-INFINITY' : 'INFINITY';
  let t = String(n);
  if (bits === 32) {
    for (let p = 1; p <= 9; p++) {
      t = String(Number(n.toPrecision(p)));
      if (Math.fround(Number(t)) === n) break;
    }
  }
  return (/[.e]/.test(t) ? t.replace('e+', 'e') : t + '.0') + (bits === 32 ? 'f' : '');
}

const decimal = (n) => (n > 9223372036854775807n ? n + 'ULL' : n === -9223372036854775808n ? '(-9223372036854775807LL - 1)' : String(n));

// La taille qu'une valeur demande : 8, 16, 32 ou 64 bits ; 0 : plus que 64.
export const bitsFor = (value) => [8, 16, 32, 64].find((n) => value >= -(1n << BigInt(n - 1)) && value < 1n << BigInt(n)) || 0;
// Celle qu'un littéral montre : ses chiffres en hexadécimal ou en binaire ; à défaut 32 bits, ou 64.
export function bitsShown(text) {
  const t = text.trim().replace(/['_]/g, '');
  const m = /^0[xX]([0-9a-fA-F]+)[uUlL]*$/.exec(t);
  const digits = m ? m[1].length * 4 : /^0[bB]([01]+)$/.exec(t)?.[1].length || 0;
  if (digits) return [8, 16, 32, 64].find((n) => digits <= n) || 64;
  const { value } = readNumber(t);
  return value !== undefined && value !== null && bitsFor(value) === 64 ? 64 : 32;
}

const grouped = (bits, mark) => (mark ? bits.replace(/(?=(?:.{4})+$)(?!^)/g, mark) : bits);
export const bitText = (value, bits) => BigInt.asUintN(bits, value).toString(2).padStart(bits, '0');

// Un nombre sous toutes ses écritures : [{ id, label, text }]. signed : il porte un signe ; marks : « ' » entre les chiffres d'un
// binaire se lit (C++14, C23).
export function numberForms(value, { bits = 32, signed = false, marks = false } = {}) {
  const u = BigInt.asUintN(bits, value);
  const s = BigInt.asIntN(bits, value);
  const hex = u.toString(16).toUpperCase().padStart(bits / 4, '0');
  const bytes = hex.match(/../g).map((x) => '0x' + x);
  const mark = marks ? "'" : '';
  const out = [
    { id: 'dec', label: 'Décimal', text: decimal(signed ? s : u) },
    { id: 'hex', label: 'Hexadécimal', text: '0x' + hex },
    { id: 'bin', label: 'Binaire', text: '0b' + grouped(bitText(u, bits), mark) },
    { id: 'oct', label: 'Octal', text: u ? '0' + u.toString(8) : '0' },
  ];
  if (u >= 32n && u < 127n) out.push({ id: 'char', label: 'Caractère', text: charText(Number(u)) });
  if (bits >= 32) out.push({ id: 'real', label: bits === 32 ? 'Bits d\'un float' : 'Bits d\'un double', text: realText(realOf(u, bits), bits) });
  if (bits > 8) {
    out.push({ id: 'big', label: 'Octets, poids fort d\'abord', text: bytes.join(', ') });
    out.push({ id: 'little', label: 'Octets, poids faible d\'abord', text: [...bytes].reverse().join(', ') });
  }
  out.push({ id: 'gray', label: 'Code Gray', text: '0b' + grouped(bitText(u ^ (u >> 1n), bits), mark) });
  out.push({ id: 'mirror', label: 'Bits à l\'envers', text: '0b' + grouped([...bitText(u, bits)].reverse().join(''), mark) });
  return out;
}

// Le nombre écrit là où est le curseur : { from, to, text } ; null, il n'y en a pas.
export function numberAt(text, at) {
  const bol = text.lastIndexOf('\n', at - 1) + 1;
  const eol = text.indexOf('\n', at) < 0 ? text.length : text.indexOf('\n', at);
  for (const m of text.slice(bol, eol).matchAll(/(?<![\w.#"'])(?:0[xX][0-9a-fA-F']+|0[bB][01']+|\d[\d']*(?:\.\d*)?(?:[eE][-+]?\d+)?|\.\d+)[uUlLzZfF]{0,3}(?![\w.])|'(?:\\(?:x[0-9a-fA-F]{1,2}|[0-7]{1,3}|.)|[^'\\\n])'/g)) {
    const from = bol + m.index;
    const to = from + m[0].length;
    if (from <= at && at <= to) return { from, to, text: m[0] };
  }
  return null;
}

// --- Des caractères ------------------------------------------------------------------------------------------

export const ENCODINGS = [['utf8', 'Octets en UTF-8'], ['ansi', 'Octets en Windows-1252'], ['utf16', 'UTF-16 (wchar_t de Windows)'], ['code', 'Points de code Unicode']];
export const VALUE_FORMATS = [['hex', 'Hexadécimal'], ['dec', 'Décimal'], ['bin', 'Binaire'], ['string', 'Chaîne du C']];
export const SEPARATORS = [[', ', 'Virgule'], [' ', 'Espace'], ['; ', 'Point-virgule'], ['\n', 'Une par ligne']];

const HIGH = '€\u0081‚ƒ„…†‡ˆ‰Š‹Œ\u008dŽ\u008f\u0090‘’“”•–—˜™š›œ\u009džŸ';       // de 0x80 à 0x9F en Windows-1252
const ansiChar = (n) => (n >= 0x80 && n <= 0x9f ? HIGH[n - 0x80] : String.fromCharCode(n));

// Les valeurs des caractères d'un texte ; null : l'un d'eux n'existe pas dans ce codage.
export function valuesOf(text, encoding) {
  if (encoding === 'utf8') return [...new TextEncoder().encode(text)];
  if (encoding === 'utf16') return Array.from({ length: text.length }, (_, k) => text.charCodeAt(k));
  const codes = [...text].map((c) => c.codePointAt(0));
  if (encoding !== 'ansi') return codes;
  const out = [...text].map((c, k) => (HIGH.includes(c) ? 0x80 + HIGH.indexOf(c) : codes[k] < 0x80 || (codes[k] > 0x9f && codes[k] < 0x100) ? codes[k] : -1));
  return out.includes(-1) ? null : out;
}

// Le texte de ces valeurs ; null : elles n'en écrivent pas un.
export function textOf(values, encoding) {
  const most = { utf8: 0xff, ansi: 0xff, utf16: 0xffff, code: 0x10ffff }[encoding];
  if (values.some((v) => !Number.isInteger(v) || v < 0 || v > most)) return null;
  if (encoding === 'ansi') return values.map(ansiChar).join('');
  if (encoding === 'utf16') return String.fromCharCode(...values);
  if (encoding === 'code') return String.fromCodePoint(...values);
  try {
    return new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(Uint8Array.from(values));
  } catch {
    return null;
  }
}

export function writeValues(values, format, separator = ', ') {
  const wide = (v, base, one) => v.toString(base).toUpperCase().padStart(Math.max(one, Math.ceil(v.toString(base).length / one) * one), '0');
  return values.map((v) => (format === 'hex' ? '0x' + wide(v, 16, 2) : format === 'bin' ? '0b' + wide(v, 2, 8) : String(v))).join(separator);
}

// Un texte en chaîne du C : ses octets, ce qui n'est pas de l'ASCII en « \303 » (toujours trois chiffres : « \xC3 » avalerait le
// « e » qui le suit) ; en UTF-16 ou en points de code, une chaîne large et ses « \u00E9 ».
export function cString(text, encoding) {
  const plain = (n) => (n === 34 ? '\\"' : n === 92 ? '\\\\' : n === 10 ? '\\n' : n === 9 ? '\\t' : n === 13 ? '\\r' : n >= 32 && n < 127 ? String.fromCharCode(n) : null);
  if (encoding === 'utf8' || encoding === 'ansi') {
    const values = valuesOf(text, encoding);
    return values && `"${values.map((n) => plain(n) ?? '\\' + n.toString(8).padStart(3, '0')).join('')}"`;
  }
  return `L"${[...text].map((c) => {
    const n = c.codePointAt(0);
    return plain(n) ?? (n < 0xa0 ? '\\' + n.toString(8).padStart(3, '0') : n > 0xffff ? '\\U' + n.toString(16).toUpperCase().padStart(8, '0') : '\\u' + n.toString(16).toUpperCase().padStart(4, '0'));
  }).join('')}"`;
}

// Des valeurs lues : 65, 0x41, 41h, 0b1000001, 1000001b, 'A', séparées par des blancs, des virgules, des points-virgules, entre
// accolades ou non ; ou une chaîne du C, dont on lit les « \ ». null : l'une ne se lit pas.
export function readValues(text, encoding = 'utf8') {
  const t = text.trim();
  const string = /^(?:L|u8|u|U)?"((?:[^"\\]|\\.)*)"$/s.exec(t);
  if (string) {
    const out = [];
    for (const m of string[1].matchAll(/\\(?:x([0-9a-fA-F]+)|([0-7]{1,3})|u([0-9a-fA-F]{4})|U([0-9a-fA-F]{8})|(.))|([^\\])/gsu)) {
      const [, hex, oct, u4, u8, escaped, char] = m;
      if (hex !== undefined || oct !== undefined) out.push(hex !== undefined ? parseInt(hex, 16) : parseInt(oct, 8));
      else out.push(...(valuesOf(char ?? (escaped !== undefined ? String.fromCharCode(ESCAPES[escaped] ?? escaped.charCodeAt(0)) : String.fromCodePoint(parseInt(u4 || u8, 16))), encoding) || [NaN]));
    }
    return out.some(Number.isNaN) ? null : out;
  }
  const out = [];
  for (const m of t.replace(/[{}[\]();|,]/g, ' ').matchAll(/'(?:\\.[0-9a-fA-F]*|[^'\\])'|\S+/g)) {
    const w = m[0].replace(/^U\+/i, '0x');
    const { value } = readNumber(/^0\d+$/.test(w) ? w.replace(/^0+(?=\d)/, '') : w);       // « 007 » : un octet recopié, pas de l'octal
    if (value === undefined || value < 0n || value > 0x10ffffn || /[-+*/%&^~<>.]/.test(w.replace(/'.*'/, ''))) return null;
    out.push(Number(value));
  }
  return out;
}

const CONTROLS = ['nul', 'début d\'en-tête (SOH)', 'début de texte (STX)', 'fin de texte (ETX)', 'fin de transmission (EOT)', 'demande (ENQ)', 'accusé de réception (ACK)', 'sonnerie (BEL)',
  'retour arrière (BS)', 'tabulation (HT)', 'saut de ligne (LF)', 'tabulation verticale (VT)', 'saut de page (FF)', 'retour chariot (CR)', 'SO', 'SI', 'échappement de liaison (DLE)', 'XON (DC1)', 'DC2',
  'XOFF (DC3)', 'DC4', 'refus (NAK)', 'synchronisation (SYN)', 'fin de bloc (ETB)', 'annulation (CAN)', 'fin de support (EM)', 'substitution (SUB)', 'échappement (ESC)', 'séparateur de fichier (FS)',
  'séparateur de groupe (GS)', 'séparateur d\'article (RS)', 'séparateur d\'unité (US)'];

// Un caractère, tel que le C l'écrit.
export function charText(n) {
  const known = { 0: '\\0', 7: '\\a', 8: '\\b', 9: '\\t', 10: '\\n', 11: '\\v', 12: '\\f', 13: '\\r', 39: "\\'", 92: '\\\\' }[n];
  return `'${known || (n < 32 || n > 126 ? '\\x' + hex2(n) : String.fromCharCode(n))}'`;
}

// La table des caractères : [{ code, shown, name, text, dec, hex }], de 0 à 127, ou à 255 en Windows-1252.
export const characterTable = (all) => Array.from({ length: all ? 256 : 128 }, (_, n) => {
  const c = ansiChar(n);
  const hidden = n < 32 || n === 127 || /[\u0080-\u009f]/.test(c);
  return {
    code: n, shown: hidden ? '' : n === 32 ? '␣' : n === 160 ? '⍽' : c, text: charText(n), dec: String(n), hex: '0x' + hex2(n),
    name: CONTROLS[n] || { 32: 'espace', 127: 'suppression (DEL)', 160: 'espace insécable' }[n] || (hidden ? 'aucun caractère' : n > 127 ? 'UTF-8 : ' + writeValues(valuesOf(c, 'utf8'), 'hex', ' ') : ''),
  };
});

// Les lignes de la table qui répondent à une recherche : un caractère, son nom, son code en décimal ou en hexadécimal.
export function searchCharacters(rows, query) {
  const q = query.trim();
  if (!q) return rows;
  const one = [...query].length === 1 ? query : q;
  const exact = rows.filter((r) => r.shown === one || r.dec === q || r.hex.toLowerCase() === q.toLowerCase() || r.hex.slice(2).toLowerCase() === q.toLowerCase() || r.text === q);
  const bare = (t) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  return [...new Set([...exact, ...rows.filter((r) => q.length > 1 && bare(r.name).includes(bare(q)))])];
}
