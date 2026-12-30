// libcall.js — ce qu'écrit une fiche de l'explorateur de bibliothèques (libraries.js) : l'appel, avec les valeurs données à
// ses paramètres, et les #include qui manquent au fichier. Pur, sans DOM : essayé sous Node (tests/code.test.mjs).
//
// Une fiche (web/bib/*.json, que fait tools/bibliotheques.py) : { name, kind, returns, sig, insert, header, what, more, params }.

import { includes } from './outline.js';

// Les paramètres d'une fiche : { name, type, what, start (la valeur d'office), options, presets, map, when, path }.
export const paramsOf = (entry) => (entry.params || []).map(([name, type, what, start, more]) => ({ name, type, what, start, ...more }));

// Ce qui s'appelle, et rend une valeur que l'on peut garder.
export const isCall = (entry) => ['function', 'method', 'macro', 'operator', 'concept', 'variable', 'constant'].includes(entry.kind) && !/[;}\n]\s*$|\n/.test(entry.insert || entry.name);
export const givesValue = (entry) => isCall(entry) && !!entry.returns && !/^(void|\[\[noreturn\]\] void)$/.test(entry.returns);

// Un paramètre qui ne sert que si un autre a telle valeur (when) ; values : ce qu'on a écrit, { nom: texte }.
const valueOf = (p, values) => (Object.hasOwn(values, p.name) ? String(values[p.name]).trim() : p.start);
export const isUsed = (p, params, values) => !p.when || valueOf(params.find((x) => x.name === p.when[0]) || p, values) === p.when[1];

// L'appel, tel que la fiche l'écrit. Un champ vidé s'en va s'il est le dernier de sa parenthèse (un argument facultatif) ;
// ailleurs, il reprend sa valeur d'office.
export function callText(entry, values = {}) {
  const params = paramsOf(entry);
  const fill = (text, deep) => text.replace(/\{\{(\w+)\}\}/g, (all, name) => {
    const p = params.find((x) => x.name === name);
    if (!p) return all;
    const said = valueOf(p, values) || p.start;
    return p.map && Object.hasOwn(p.map, said) && deep < 3 ? fill(p.map[said], deep + 1) : said;
  });
  let text = entry.insert ?? entry.name;
  for (const p of [...params].reverse()) {
    if (p.map || !Object.hasOwn(values, p.name) || String(values[p.name]).trim()) continue;
    text = text.replace(new RegExp(`(,\\s*|(?<=\\())\\{\\{${p.name}\\}\\}(?=\\s*\\))`), '');
  }
  return fill(text, 0);
}

// Comme une instruction : « cible = appel; ».
export function statement(entry, values, target = '') {
  const call = callText(entry, values);
  return isCall(entry) ? `${target.trim() && givesValue(entry) ? target.trim() + ' = ' : ''}${call};` : call;
}

// --- Les #include -----------------------------------------------------------------------------------

const line = (h) => `#include ${h.quoted ? `"${h.name}"` : `<${h.name}>`}`;
const LEAD = /^(?:[ \t]*#[ \t]*include[ \t]*[<"][^<>"\n]+[>"][^\n]*\n)+\n*/;

// Les en-têtes qu'une fiche demande : [{ name, quoted }] ; ceux de son champ, et ceux que son code écrit en tête.
export function headersOf(entry) {
  const named = (entry.header || '').split(',').map((n) => n.trim()).filter(Boolean).map((n) => ({ name: n.replace(/"/g, ''), quoted: n.startsWith('"') }));
  const lead = LEAD.exec(entry.insert || '');
  return [...named, ...(lead ? includes(lead[0]).map(({ name, quoted }) => ({ name, quoted })) : [])];
}

// Un même en-tête, écrit à la façon du C ou du C++ : <math.h> et <cmath>.
const plain = (name) => (/^c[a-z]+$/.test(name) && !name.endsWith('.h') ? name.slice(1) + '.h' : name);

export function missingHeaders(text, headers) {
  const has = new Set(includes(text).map((i) => plain(i.name)));
  return headers.filter((h) => {
    const key = plain(h.name);
    if (has.has(key)) return false;
    has.add(key);
    return true;
  });
}

// Où écrire des #include de plus : [{ at, text }] ; après le dernier de la même sorte, à défaut après les autres, sinon en tête
// du fichier, sous son commentaire, son « #pragma once » ou sa garde. Ceux qu'un #if garde ne comptent pas.
export function includeEdits(text, headers) {
  const rows = text.split('\n');
  let at = 0;
  let depth = 0;
  let comment = false;       // dans un commentaire de plusieurs lignes
  let head = 0;              // la fin de ce qui ouvre le fichier : commentaire, garde, #pragma once
  let opening = true;
  let guard = '';
  const found = [];
  for (const row of rows) {
    const end = Math.min(at + row.length + 1, text.length);
    const bare = row.trim();
    const directive = comment ? null : /^\s*#\s*(\w+)\s*(.*)$/.exec(row);
    const was = comment;
    if (comment ? bare.includes('*/') : bare.startsWith('/*') && !bare.includes('*/')) comment = !comment;
    if (directive) {
      const [, word, rest] = directive;
      if (word === 'ifndef' && opening && !guard) guard = rest.trim();
      else if (word === 'define' && opening && guard && rest.trim().split(/\s/)[0] === guard && depth === 0) head = end;
      else if (/^if/.test(word)) depth++;
      else if (word === 'endif' && depth) depth--;
      else if (word === 'pragma' && /^once\b/.test(rest) && opening) head = end;
      if (word === 'include') {
        const [i] = includes(row);
        if (i && !depth) found.push({ name: i.name, quoted: i.quoted, start: at, end });
      }
      if (!['ifndef', 'define', 'pragma'].includes(word)) opening = false;
    } else if (opening && (was || bare.startsWith('//') || bare.startsWith('/*'))) head = end;
    else if (bare) opening = false;
    at = end;
  }
  const edits = [];
  const put = (place, h) => {
    const same = edits.find((e) => e.at === place);
    if (same) same.lines.push(line(h));
    else edits.push({ at: place, lines: [line(h)] });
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

const indentOf = (text, at) => /^[ \t]*/.exec(text.slice(text.lastIndexOf('\n', at - 1) + 1, at))[0];

// Ce que devient le texte quand on y insère une fiche à la sélection [a, b[ : un changement { from, to, text, a, b } qui
// emporte les #include manquants, pour qu'un seul Ctrl+Z défasse tout. Sur une ligne vide, l'appel est une instruction, avec
// son point-virgule ; au milieu d'une expression, il n'est que l'appel.
export function insertion(text, a, b, entry, values = {}, target = '') {
  const bol = text.lastIndexOf('\n', a - 1) + 1;
  const eol = text.indexOf('\n', b) < 0 ? text.length : text.indexOf('\n', b);
  const before = text.slice(bol, a);
  const after = text.slice(b, eol);
  const starts = /(^|[;{}])\s*$/.test(before);
  let body = starts && !after.trim() ? statement(entry, values, target) : callText(entry, values);
  if (!text.trim()) return { from: 0, to: text.length, text: whole(entry, body), a: whole(entry, body).length, b: whole(entry, body).length };
  body = body.replace(LEAD, '');
  const indent = indentOf(text, a) + (/\{\s*$/.test(before) ? '    ' : '');
  // Une instruction après une autre, ou plusieurs lignes après du code : elles prennent leur propre ligne.
  const own = before.trim() && ((starts && !after.trim()) || body.includes('\n'));
  body = (own ? '\n' + indent : '') + body.replace(/\n(?=[^\n])/g, '\n' + indent);
  const edits = includeEdits(text, missingHeaders(text, headersOf(entry)));
  const up = edits.filter((e) => e.at <= bol);      // ceux d'après la place où l'on écrit restent à faire : le fichier a un ordre à lui
  const down = edits.filter((e) => e.at > bol);
  const from = up.length ? up[0].at : a;
  const to = down.length ? down[down.length - 1].at : b;
  let out = '';
  let at = from;
  for (const e of up) {
    out += text.slice(at, e.at) + e.text;
    at = e.at;
  }
  out += text.slice(at, a) + body;
  const caret = from + out.length;
  at = b;
  for (const e of down) {
    out += text.slice(at, e.at) + e.text;
    at = e.at;
  }
  return { from, to, text: out, a: caret, b: caret };
}

// Dans un fichier vide, tout s'écrit : ses #include, puis le code.
function whole(entry, body) {
  const lead = missingHeaders(body, headersOf(entry)).map(line);
  return (lead.length ? lead.join('\n') + '\n' + (LEAD.test(body) ? '' : '\n') : '') + body + (body.endsWith('\n') ? '' : '\n');
}
