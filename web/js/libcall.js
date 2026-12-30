// libcall.js — ce qu'écrit une fiche de l'explorateur de bibliothèques (libraries.js) : l'appel, avec les valeurs données à
// ses paramètres, et les #include qui manquent au fichier. Pur, sans DOM : essayé sous Node (tests/code.test.mjs).
//
// Une fiche (web/bib/*.json, que fait tools/bibliotheques.py) : { name, kind, returns, sig, insert, header, what, more, params }.
// Un extrait de code (snippets.js) en est une aussi, dont les champs et le texte peuvent dépendre du fichier où l'on est.

import { includes, read } from './outline.js';
import { lineStart } from './editkeys.js';

// La fiche telle qu'elle vaut là où l'on est (around, snippets.js).
export function entryAt(entry, around) {
  const of = (v) => (typeof v === 'function' ? v(around) : v);
  return entry.kind === 'snippet' ? { ...entry, around, insert: of(entry.insert), params: (entry.params || []).map(([name, type, what, start, more]) => [name, type, what, of(start), more]) } : entry;
}

// Les paramètres d'une fiche : { name, type, what, start (la valeur d'office), label, options, presets, map, when, path, pick,
// lines, keep }.
export const paramsOf = (entry) => (entry.params || []).map(([name, type, what, start, more]) => ({ name, type, what, start, ...more }));

// Ce qui s'appelle, et rend une valeur que l'on peut garder.
export const isCall = (entry) => ['function', 'method', 'macro', 'operator', 'concept', 'variable', 'constant'].includes(entry.kind) && !/[;}\n]\s*$|\n/.test(entry.insert || entry.name);
export const givesValue = (entry) => isCall(entry) && !!entry.returns && !/^(void|\[\[noreturn\]\] void)$/.test(entry.returns);

// Un paramètre qui ne sert que si un autre a telle valeur (when) ; values : ce qu'on a écrit, { nom: texte }.
const valueOf = (p, values) => (Object.hasOwn(values, p.name) ? String(values[p.name]).trim() : p.start);
export const isUsed = (p, params, values) => !p.when || valueOf(params.find((x) => x.name === p.when[0]) || p, values) === p.when[1];

// Ce que valent ses champs : { nom: texte }.
const filled = (entry, values) => Object.fromEntries(paramsOf(entry).map((p) => [p.name, valueOf(p, values)]));

// Où sera le curseur dans un extrait, ou ce qui était sélectionné.
export const HOLE = '{{|}}';
const withoutHole = (text) => text.replace(/[ \t]*\{\{\|\}\}/g, '');

// L'appel, tel que la fiche l'écrit. Un champ vidé s'en va s'il est le dernier de sa parenthèse (un argument facultatif) ;
// ailleurs, il reprend sa valeur d'office. hole : garde la marque de l'endroit où l'on écrira.
export function callText(entry, values = {}, hole = false) {
  if (entry.make) return hole ? entry.make(filled(entry, values), entry.around) : withoutHole(entry.make(filled(entry, values), entry.around));
  const params = paramsOf(entry);
  const fill = (text, deep) => text.replace(/\{\{([^{}|]+)\}\}/g, (all, name) => {
    const p = params.find((x) => x.name === name);
    if (!p) return all;
    const said = valueOf(p, values) || (entry.own ? '' : p.start);         // d'un extrait à soi, un champ vidé est vide
    return p.map && Object.hasOwn(p.map, said) && deep < 3 ? fill(p.map[said], deep + 1) : said;
  });
  let text = entry.insert ?? entry.name;
  for (const p of [...params].reverse()) {
    if (p.map || valueOf(p, values)) continue;
    if (/^\w+$/.test(p.name)) text = text.replace(new RegExp(`(,\\s*|(?<=\\())\\{\\{${p.name}\\}\\}(?=\\s*\\))`), '');
  }
  return hole ? fill(text, 0) : withoutHole(fill(text, 0));
}

// Comme une instruction : « cible = appel; ».
export function statement(entry, values, target = '') {
  const call = callText(entry, values);
  return isCall(entry) ? `${target.trim() && givesValue(entry) ? target.trim() + ' = ' : ''}${call};` : call;
}

// --- Les #include -----------------------------------------------------------------------------------

export const includeLine = (h) => `#include ${h.quoted ? `"${h.name}"` : `<${h.name}>`}`;
const LEAD = /^(?:[ \t]*#[ \t]*include[ \t]*[<"][^<>"\n]+[>"][^\n]*\n)+\n*/;

// Les en-têtes qu'une fiche demande : [{ name, quoted }] ; ceux de son champ, et ceux que son code écrit en tête.
export function headersOf(entry) {
  const named = (entry.header || '').split(',').map((n) => n.trim()).filter(Boolean).map((n) => ({ name: n.replace(/"/g, ''), quoted: n.startsWith('"') }));
  const lead = LEAD.exec(entry.insert || '');
  return [...named, ...(lead ? includes(lead[0]).map(({ name, quoted }) => ({ name, quoted })) : [])];
}

// Un même en-tête, écrit à la façon du C ou du C++ : <math.h> et <cmath>.
const plain = (name) => (/^c[a-z]+$/.test(name) ? name.slice(1) + '.h' : name);

// Ceux qui manquent au texte ; reached : ceux qu'il a déjà par un en-tête du projet.
export function missingHeaders(text, headers, reached = []) {
  const has = new Set([...includes(text).map((i) => i.name), ...reached].map(plain));
  return headers.filter((h) => {
    const key = plain(h.name);
    if (has.has(key)) return false;
    has.add(key);
    return true;
  });
}

// « #ifndef GARDE », à la ligne k, va-t-il jusqu'au bout du fichier ? Celui qui donne une valeur d'office (« #ifndef TAILLE,
// #define TAILLE 10, #endif ») se ferme avant.
function toTheEnd(rows, k) {
  let depth = 0;
  for (let i = k; i < rows.length; i++) {
    if (/^\s*#\s*if/.test(rows[i])) depth++;
    else if (/^\s*#\s*endif\b/.test(rows[i]) && --depth === 0) return !/[^\s]/.test(rows.slice(i + 1).join('\n').replace(/\/\/.*|\/\*[^]*?\*\//g, ''));
  }
  return true;     // pas encore fermé : on l'écrit
}
// Ce qui se définit avant d'inclure un en-tête, parce qu'il en dépend.
const FIRST = /^(_\w+|UNICODE|STRICT|NOMINMAX|WINVER|WIN32_LEAN_AND_MEAN|\w+_IMPLEMENTATION)$/;

// Où écrire des #include de plus : [{ at, text }] ; après le dernier de la même sorte, à défaut après les autres, sinon en tête
// du fichier, sous son commentaire, son « #pragma once » ou sa garde. Ne comptent ni ceux qu'un #if garde, ni ceux qui suivent
// la première ligne de code : une liste dans une accolade (« enum { #include "codes.def" }; »), « main.moc » au bout du fichier.
export function includeEdits(text, headers) {
  const rows = text.split('\n');
  const code = read(text).find((x) => x.type !== 'directive')?.line ?? Infinity;
  let at = 0;
  let depth = 0;
  let comment = false;       // dans un commentaire de plusieurs lignes
  let head = 0;              // la fin de ce qui ouvre le fichier : commentaire, garde, #pragma once
  let opening = true;
  let guard = '';
  const found = [];
  for (const [k, row] of rows.entries()) {
    const end = Math.min(at + row.length + 1, text.length);
    const bare = row.trim();
    const directive = comment ? null : /^\s*#\s*(\w+)\s*(.*)$/.exec(row);
    const was = comment;
    if (comment ? bare.includes('*/') : bare.startsWith('/*') && !bare.includes('*/')) comment = !comment;
    if (directive) {
      const [, word, rest] = directive;
      const [name] = rest.split(/\s/);
      if (word === 'ifndef' && opening && !guard && toTheEnd(rows, k)) guard = name;
      else if (word === 'define' || word === 'pragma') {
        if (opening && (word === 'pragma' ? name === 'once' : name === guard || FIRST.test(name))) head = end;
      } else {
        opening = false;
        if (/^if/.test(word)) depth++;
        else if (word === 'endif' && depth) depth--;
      }
      if (word === 'include') {
        const [i] = includes(row);
        if (i && !depth && k + 1 < code) found.push({ name: i.name, quoted: i.quoted, start: at, end });
      }
    } else if (opening && (was || bare.startsWith('//') || bare.startsWith('/*'))) head = end;
    else if (bare) opening = false;
    at = end;
  }
  const edits = [];
  const put = (place, h) => {
    const same = edits.find((e) => e.at === place);
    if (same) same.lines.push(includeLine(h));
    else edits.push({ at: place, lines: [includeLine(h)] });
  };
  for (const h of headers) {
    const windows = /^(winsock2|ws2tcpip)\.h$/.test(h.name) ? found.find((f) => /^windows\.h$/i.test(f.name)) : null;    // avant lui, ou rien ne se compile
    const alike = found.filter((f) => f.quoted === h.quoted);
    const after = alike[alike.length - 1] || (h.quoted ? found[found.length - 1] : null);
    put(windows ? windows.start : after ? after.end : found.length && !h.quoted ? found[found.length - 1].end : head, h);
  }
  return edits.sort((a, b) => a.at - b.at).map(({ at: place, lines }) => {
    const before = place > 0 && text[place - 1] !== '\n' ? '\n' : '';       // le fichier finit sans fin de ligne
    const first = !found.length;                                            // le premier #include : une ligne vide autour
    const gap = first && place > 0 && text.slice(0, place).trim() && !/\n\s*\n$/.test(text.slice(0, place)) ? '\n' : '';
    const tail = first && text.slice(place).trim() && !text.slice(place).startsWith('\n') ? '\n' : '';
    return { at: place, text: before + gap + lines.join('\n') + '\n' + tail };
  });
}

// --- L'insertion ---------------------------------------------------------------------------------------

const indentOf = (text, at) => /^[ \t]*/.exec(text.slice(lineStart(text, at), at))[0];
// Le retrait d'une ligne vide : celui de la ligne écrite au-dessus, un cran de plus après « { ».
function indentHere(text, bol) {
  const above = text.slice(0, bol).trimEnd();
  return indentOf(text, above.length) + (/[{(]$/.test(above) ? '    ' : '');
}

// Un changement { from, to, text, a, b }, et les #include qu'il lui faut : la liste des changements à faire dans l'ordre, du bas
// du fichier vers le haut, pour que la place de chacun reste juste. La sélection [a, b[ du dernier est celle de la fin.
export function withIncludes(text, change, headers) {
  let { a = change.from + change.text.length, b = a } = change;
  const edits = includeEdits(text, headers).reverse();
  const out = edits.filter((e) => e.at > change.to).map((e) => ({ from: e.at, to: e.at, text: e.text, a: change.from, b: change.to }));
  out.push({ from: change.from, to: change.to, text: change.text, a, b });
  for (const e of edits) {
    if (e.at > change.to) continue;
    a += e.text.length;
    b += e.text.length;
    out.push({ from: e.at, to: e.at, text: e.text, a, b });
  }
  return out;
}

// Les changements qui insèrent une fiche à la sélection [a, b[. Sur une ligne vide, ou après une instruction, l'appel est une
// instruction, avec sa cible et son point-virgule ; au milieu d'une expression, il n'est que l'appel. reached : les en-têtes que
// le fichier a déjà par ceux du projet. Un extrait peut entourer ce qui est choisi (HOLE), ou avoir sa place à lui (edits) ;
// null : il ne l'a pas ici.
export function insertion(text, a, b, entry, values = {}, target = '', reached = []) {
  if (entry.edits) return entry.edits(text, a, b, filled(entry, values), entry.around);
  const snippet = entry.kind === 'snippet';
  let body = snippet ? callText(entry, values, true) : '';
  let around = '';                                                            // les lignes qu'il entoure
  if (b > a && body.includes(HOLE)) {
    if (!text.slice(lineStart(text, a), a).trim()) a = lineStart(text, a);
    if (text[b - 1] === '\n') b--;
    around = text.slice(a, b);
  }
  const bol = lineStart(text, a);
  const eol = text.indexOf('\n', b) < 0 ? text.length : text.indexOf('\n', b);
  const before = text.slice(bol, a);
  const alone = /(^|[;{}])\s*$/.test(before) && !text.slice(b, eol).trim();
  if (!snippet) body = alone ? statement(entry, values, target) : callText(entry, values);
  if (!text.trim()) return [{ from: 0, to: text.length, ...settled(whole(entry, body), 0) }];
  body = body.replace(LEAD, '');
  const bare = alone && !before;                                              // au bord d'une ligne vide
  const indent = around && !before ? leadOf(around) : bare ? indentHere(text, bol) : indentOf(text, a) + (/\{\s*$/.test(before) ? '    ' : '');
  // Une instruction après une autre, ou plusieurs lignes après du code : elles prennent leur propre ligne.
  const own = before.trim() && (alone || body.includes('\n'));
  if (/^[ \t]*\n/.test(text.slice(b))) body = body.replace(/\n$/, '');       // la fin de sa ligne est déjà là
  body = (own ? '\n' + indent : bare ? indent : '') + body.replace(/\n(?=[^\n#])/g, '\n' + indent);      // une directive reste au bord
  const from = own ? a - /[ \t]*$/.exec(before)[0].length : a;
  return withIncludes(text, { from, to: b, ...settled(body, from, around) }, missingHeaders(text, headersOf(entry), reached));
}

// Le retrait le plus petit de ces lignes.
const leadOf = (lines) => lines.split('\n').filter((l) => l.trim()).map((l) => /^[ \t]*/.exec(l)[0]).sort((x, y) => x.length - y.length)[0] || '';

// Le texte d'un extrait, ce qu'il entoure mis à sa place, au retrait de celle-ci ; le curseur y va : { text, a, b }.
function settled(body, from, around = '') {
  const at = body.indexOf(HOLE);
  if (at < 0) return { text: body, a: from + body.length, b: from + body.length };
  const pad = /[ \t]*$/.exec(body.slice(0, at))[0];
  const lead = leadOf(around).length;
  const inner = around.split('\n').map((l, k) => (l.trim() ? (k ? pad : '') + l.slice(Math.min(lead, /^[ \t]*/.exec(l)[0].length)) : '')).join('\n');
  const start = inner.startsWith('\n') ? at - pad.length : at;                // une ligne vide n'a pas de retrait
  const caret = from + start + inner.length;
  return { text: body.slice(0, start) + inner + body.slice(at + HOLE.length), a: caret, b: caret };
}

// Dans un fichier vide, tout s'écrit : ses #include, puis le code.
function whole(entry, body) {
  const lead = missingHeaders(body, headersOf(entry)).map(includeLine);
  return (lead.length ? lead.join('\n') + '\n' + (LEAD.test(body) ? '' : '\n') : '') + body + (body.endsWith('\n') ? '' : '\n');
}

// --- Les fonctions du projet -----------------------------------------------------------------------------

const TYPE_WORDS = new Set(['int', 'char', 'bool', 'float', 'double', 'void', 'long', 'short', 'unsigned', 'signed', 'auto', 'const', 'volatile', 'wchar_t', 'size_t']);

// Un paramètre tel qu'une déclaration l'écrit : « const char *nom = nullptr » → [nom, type, '', valeur d'office].
export function splitParam(text, rank) {
  const [, decl, start = ''] = /^(.*?)(?:(?<![=!<>])=(?!=)\s*(.*))?$/s.exec(text.trim());
  const pointer = /\(\s*[*&]+\s*([A-Za-z_]\w*)\s*\)/.exec(decl);        // int (*rappel)(int)
  const plainName = pointer ? null : /^(.*[\s*&>])([A-Za-z_]\w*)\s*((?:\[[^\]]*\]\s*)*)$/s.exec(decl.trim());
  const name = pointer ? pointer[1] : plainName && !TYPE_WORDS.has(plainName[2]) ? plainName[2] : '';
  const type = pointer ? decl.trim() : name ? (plainName[1].trim() + plainName[3].trim()) : decl.trim();
  return [name || `arg${rank + 1}`, type, '', start.trim() || name || `arg${rank + 1}`];
}

// La fiche d'une fonction d'un en-tête du projet, d'après ce que la liste du fichier en sait (outline.js).
export function ownEntry(symbol, header, what = '') {
  const params = (symbol.params || []).filter((p) => p && p !== 'void')
    .map((p, k) => (p === '...' ? ['arguments', '...', '', ''] : symbol.kind === 'macro' ? [p, '', '', p] : splitParam(p, k)));
  const returns = symbol.kind === 'function' ? /^((?:(?!\b(?:static|inline|extern|constexpr)\b)[^(])*?)[\s*&]*[\w:~]+\s*\(/.exec(symbol.text.replace(/\b(?:static|inline|extern|constexpr)\s+/g, ''))?.[1].trim() || '' : '';
  return {
    name: symbol.full, kind: symbol.kind, returns, sig: symbol.text, what, header: `"${header}"`, params,
    insert: `${symbol.full}(${params.map(([name]) => `{{${name}}}`).join(', ')})`,
  };
}
