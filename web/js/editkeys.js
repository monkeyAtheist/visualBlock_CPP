// editkeys.js — les gestes du clavier dans un texte de code : commenter, déplacer, dupliquer ou retirer des lignes, aller à la
// ligne avec le bon retrait, ouvrir et refermer une paire. Pur, sans DOM : essayé sous Node (tests/code.test.mjs).
//
// Un geste prend le texte et la sélection [a, b[, et rend ce qu'il y change : { from, to, text, a, b }, remplacer [from, to[
// par text puis choisir [a, b[ ; null, rien à faire. C'est à l'éditeur de l'écrire comme si c'était tapé, pour que Ctrl+Z le
// défasse d'un coup.

export const TAB = '    ';

export const lineStart = (text, at) => (at > 0 ? text.lastIndexOf('\n', at - 1) + 1 : 0);
export const lineEnd = (text, at) => {
  const end = text.indexOf('\n', at);
  return end < 0 ? text.length : end;
};
const leadOf = (line) => /^[ \t]*/.exec(line)[0];

// Les lignes entières que touche une sélection : [début, fin[ ; une sélection qui s'arrête au début d'une ligne ne la prend pas.
export function lineSpan(text, a, b) {
  const last = b > a && lineStart(text, b) === b ? b - 1 : b;
  return [lineStart(text, a), lineEnd(text, last)];
}

// Met ces lignes en commentaire, ou les en retire si toutes en sont. mark : ce qui commence un commentaire (« // », « # »).
export function toggleComment(text, a, b, mark = '//') {
  const [from, to] = lineSpan(text, a, b);
  const lines = text.slice(from, to).split('\n');
  const full = lines.filter((l) => l.trim());
  if (!full.length) return { from, to, text: lines[0] + mark + ' ', a: from + lines[0].length + mark.length + 1, b: from + lines[0].length + mark.length + 1 };
  const off = full.every((l) => l.trimStart().startsWith(mark));
  const column = Math.min(...full.map((l) => leadOf(l).length));
  let shift = null;    // de combien la première ligne a changé, et où
  const out = lines.map((l, k) => {
    if (!l.trim()) return l;
    const at = off ? leadOf(l).length : column;
    const old = off ? mark.length + (l[at + mark.length] === ' ' ? 1 : 0) : 0;
    if (k === 0) shift = { at: from + at, by: off ? -old : mark.length + 1 };
    return off ? l.slice(0, at) + l.slice(at + old) : l.slice(0, at) + mark + ' ' + l.slice(at);
  });
  const joined = out.join('\n');
  // Une sélection prend ses lignes entières ; le curseur seul reste sur la lettre où il était.
  if (a !== b) return { from, to, text: joined, a: from, b: from + joined.length };
  const at = shift && a >= shift.at ? Math.max(shift.at, a + shift.by) : a;
  return { from, to, text: joined, a: at, b: at };
}

// Échange ces lignes avec celle du dessus (down faux) ou du dessous.
export function moveLines(text, a, b, down) {
  const [from, to] = lineSpan(text, a, b);
  if (down ? to >= text.length : from === 0) return null;
  const block = text.slice(from, to);
  if (down) {
    const end = lineEnd(text, to + 1);
    const next = text.slice(to + 1, end);
    return { from, to: end, text: next + '\n' + block, a: a + next.length + 1, b: b + next.length + 1 };
  }
  const start = lineStart(text, from - 1);
  const before = text.slice(start, from - 1);
  return { from: start, to, text: block + '\n' + before, a: a - before.length - 1, b: b - before.length - 1 };
}

// Copie ces lignes : la copie est dessous, et le curseur y est (up : il reste sur l'original).
export function duplicateLines(text, a, b, up = false) {
  const [from, to] = lineSpan(text, a, b);
  const block = text.slice(from, to);
  const by = up ? 0 : block.length + 1;
  return { from: to, to, text: '\n' + block, a: a + by, b: b + by };
}

export function deleteLines(text, a, b) {
  const [from, to] = lineSpan(text, a, b);
  if (to < text.length) return { from, to: to + 1, text: '', a: from, b: from };
  const start = Math.max(0, from - 1);
  return { from: start, to, text: '', a: lineStart(text, start), b: lineStart(text, start) };
}

// Décale ces lignes d'un cran ; less : en sens inverse.
export function shiftLines(text, a, b, less) {
  if (a === b && !less) return { from: a, to: a, text: TAB, a: a + TAB.length, b: a + TAB.length };
  const from = lineStart(text, a);
  const lines = text.slice(from, b).split('\n');
  const out = lines.map((l) => (less ? l.replace(/^( {1,4}|\t)/, '') : (l ? TAB + l : l)));
  const joined = out.join('\n');
  if (joined === lines.join('\n')) return null;
  return { from, to: b, text: joined, a: Math.max(from, a + out[0].length - lines[0].length), b: from + joined.length };
}

const PAIRS = { '(': ')', '[': ']', '{': '}' };

// Entrée : la ligne neuve prend le retrait de la précédente, un cran de plus après une ouvrante ; entre « { » et « } », la
// fermante passe à la ligne d'après. comment : le curseur est dans un commentaire « /* » ; ses « * » continuent.
export function newline(text, a, b, comment = false) {
  const before = text.slice(lineStart(text, a), a);
  const lead = leadOf(before);
  if (comment && /^[ \t]*(\/\*|\*)/.test(before)) {
    const add = '\n' + lead + (/^[ \t]*\/\*/.test(before) ? ' * ' : '* ');
    return { from: a, to: b, text: add, a: a + add.length, b: a + add.length };
  }
  const opener = /([{([])[ \t]*$/.exec(before)?.[1];
  const inner = '\n' + lead + (opener ? TAB : '');
  const after = /^[ \t]*/.exec(text.slice(b))[0].length;
  const closes = opener && text[b + after] === PAIRS[opener];
  // Les espaces qui suivaient le curseur ne s'ajoutent pas au retrait.
  return { from: a, to: b + after, text: inner + (closes ? '\n' + lead : ''), a: a + inner.length, b: a + inner.length };
}

// Ce qu'une lettre tapée ouvre ou referme ; null : elle s'écrit simplement. quiet : on est dans une chaîne ou un commentaire,
// où rien ne s'ouvre. spare(fermante) : vrai si le texte n'a pas besoin d'une fermante de plus.
export function typePair(text, a, b, key, { quiet = false, spare = () => true } = {}) {
  const next = text[b] || '';
  const prev = text[a - 1] || '';
  const free = !next || /[\s)\]};,]/.test(next);
  if (PAIRS[key]) {
    if (a !== b && !quiet) return { from: a, to: b, text: key + text.slice(a, b) + PAIRS[key], a: a + 1, b: b + 1 };
    if (a === b && free && !quiet) return { from: a, to: a, text: key + PAIRS[key], a: a + 1, b: a + 1 };
    return null;
  }
  if ((key === ')' || key === ']' || key === '}') && a === b && next === key && spare(key)) return { from: a, to: a, text: '', a: a + 1, b: a + 1 };
  if (key === '>' && a === b && next === '>' && /^\s*#\s*include\s*<[^<>]*$/.test(text.slice(lineStart(text, a), a))) return { from: a, to: a, text: '', a: a + 1, b: a + 1 };
  if (key === '<' && a === b && free && /^\s*#\s*include\s*$/.test(text.slice(lineStart(text, a), a))) return { from: a, to: a, text: '<>', a: a + 1, b: a + 1 };
  if (key === '"' || key === '\'') {
    if (a === b && next === key && prev !== '\\') return { from: a, to: a, text: '', a: a + 1, b: a + 1 };
    if (quiet) return null;
    if (a !== b) return text.slice(a, b).includes('\n') ? null : { from: a, to: b, text: key + text.slice(a, b) + key, a: a + 1, b: b + 1 };
    if (free && !/[\w"'\\]/.test(prev)) return { from: a, to: a, text: key + key, a: a + 1, b: a + 1 };
  }
  return null;
}

// Retour arrière entre une ouvrante et sa fermante : les deux partent.
export function erasePair(text, a, b) {
  const prev = text[a - 1];
  if (a !== b || a === 0 || !(PAIRS[prev] === text[a] || ((prev === '"' || prev === '\'') && text[a] === prev && text[a - 2] !== '\\'))) return null;
  return { from: a - 1, to: a + 1, text: '', a: a - 1, b: a - 1 };
}

// Une fermante tapée sur une ligne vide se met au retrait de la ligne de son ouvrante. opener : la place de celle-ci, -1 sans.
export function closeBlock(text, a, b, key, opener) {
  const from = lineStart(text, a);
  if (a !== b || opener < 0 || text.slice(from, a).trim() || (text.slice(b, lineEnd(text, b)).trim() && text[b] !== key)) return null;
  const lead = leadOf(text.slice(lineStart(text, opener), opener));
  const already = text[b] === key ? 1 : 0;   // celle que l'ouvrante avait posée
  return { from, to: b + already, text: lead + key, a: from + lead.length + 1, b: from + lead.length + 1 };
}

// Origine : d'abord le premier caractère de la ligne, puis sa marge.
export function homeOf(text, at) {
  const from = lineStart(text, at);
  const first = from + leadOf(text.slice(from, lineEnd(text, at))).length;
  return at === first ? from : first;
}

// Le mot où l'on est : [début, fin[, vide s'il n'y en a pas.
export function wordRange(text, at) {
  let from = at;
  let to = at;
  while (from > 0 && /[\w$]/.test(text[from - 1])) from--;
  while (to < text.length && /[\w$]/.test(text[to])) to++;
  return [from, to];
}

// La ligne (la première est 1) et la colonne d'une place ; la place d'une ligne.
export function lineOf(text, at) {
  let n = 1;
  for (let k = text.indexOf('\n'); k >= 0 && k < at; k = text.indexOf('\n', k + 1)) n++;
  return { line: n, column: at - lineStart(text, at) + 1 };
}
export function placeOfLine(text, line) {
  let at = 0;
  for (let n = 1; n < line; n++) {
    const next = text.indexOf('\n', at);
    if (next < 0) return at;
    at = next + 1;
  }
  return at;
}
