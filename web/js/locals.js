// locals.js — les variables d'une fonction de C ou de C++ : ce qu'elle déclare, ses paramètres compris, et d'où à où chaque nom
// se voit. « Aller à la définition » en vit. Pur, sans DOM : essayé sous Node (tests/code.test.mjs).
//
// Ce n'est pas un compilateur : une déclaration se reconnaît à sa place (le début d'une instruction, d'un « for », d'un
// paramètre) et à sa forme (un type, puis des noms). « a * b; » en est une, comme pour le C++.

import { KEYWORDS, TYPES } from './cpp.js';
import { SPECIFIERS, afterAngles, closing, enclosing, matching, pointed, read, reserved } from './outline.js';

const HEADS = new Set(['for', 'if', 'while', 'switch', 'catch']);
const TESTS = new Set(['if', 'while', 'switch']);
const BEFORE_BLOCK = new Set([';', '{', '}', ':', 'else', 'do', 'try', 'const', 'noexcept', 'override', 'final', 'mutable']);
const POINTERS = new Set(['*', '&', '&&', '^', '...', 'const', 'volatile', 'restrict', '__restrict', '__restrict__']);
const MEASURED = new Set(['decltype', 'typeof', '__typeof__', '__typeof']);
const ATTRIBUTES = new Set(['alignas', '_Alignas', '__attribute__', '__declspec']);
const opensLambda = ({ t, type }) => (type === 'punct' ? ![')', ']', '['].includes(t) : /^(co_)?(return|yield|await)$/.test(t));
// Des mots qui entrent dans un type sans être des mots du C++ : ceux de Windows, de GCC et du C.
const MORE_TYPES = new Set(['__int8', '__int16', '__int32', '__int64', '__int128', '_Bool', '_Complex', '__complex__', '_Atomic', '__extension__', '_Thread_local', '__thread', '__const', '__volatile__']);
const NOT_A_TYPE = /^(\|\||[-+*/%&|^=!<>]=|=|\?|<<|\.|->|\+\+|--|;|\{)$/;

// « <…> » après un nom : les paramètres d'un modèle, ou « plus petit que » ? Le rang qui suit ; 0 pour une comparaison.
function pastArguments(items, k) {
  const past = afterAngles(items, k);
  if (!/^>>?$/.test(items[past - 1]?.t)) return 0;
  for (let j = k + 1; j < past - 1; j++) {
    if (matching[items[j].t] && items[j].t !== '{') j = closing(items, j);
    else if (NOT_A_TYPE.test(items[j].t) || (items[j].t === '&&' && !/^(,|>>?|\.\.\.)$/.test(items[j + 1].t))) return 0;
  }
  return past;
}

// Où finit l'instruction qui commence à ce rang, ce qu'elle commande compris.
function statementEnd(items, k) {
  for (;;) {
    const t = items[k]?.t;
    if (t === '{') return closing(items, k);
    if (HEADS.has(t)) {
      const end = statementEnd(items, closing(items, items[k + 1]?.t === '(' ? k + 1 : k + 2) + 1);      // « if constexpr ( »
      if (t !== 'if' || items[end + 1]?.t !== 'else') return end;
      k = end + 2;
    } else if (t === 'do' || t === 'else') k++;
    else break;
  }
  while (k < items.length && items[k].t !== ';') k = matching[items[k].t] ? closing(items, k) + 1 : k + 1;
  return Math.min(k, items.length - 1);
}

// Ce que déclare la fonction dont voici les morceaux, de son nom à la fin de son corps : [{ name, at, line, from, to, label }],
// dans l'ordre du texte. from et to, les rangs entre lesquels le nom se voit ; label : là où mène un « goto ».
function declaredIn(items) {
  const out = [];
  const end = items.length - 1;
  const add = (k, to, more = {}) => {
    const { t: name, type, at, line } = items[k];
    if (type === 'ident' && !reserved(name)) out.push({ name, at, line, from: k, to, ...more });
  };

  // « struct Point { … } », « enum { a, b } » : un type écrit sur place, son nom et ses valeurs. Le rang de sa fermante, 0 sinon.
  const types = new Set();     // les accolades d'un type : ses fonctions ont leurs variables, ses membres n'en sont pas
  const typeHere = (k, to) => {
    const kind = items[k].t;
    while (/^(class|struct|union|enum)$/.test(items[k]?.t)) k++;
    const named = items[k]?.type === 'ident' ? k++ : 0;
    if (!['{', ':', 'final'].includes(items[k]?.t)) return 0;
    while (k < end && items[k].t !== '{' && items[k].t !== ';') k++;
    if (items[k].t !== '{') return 0;
    const close = closing(items, k);
    if (named) add(named, to);
    if (kind === 'enum') {
      for (let j = k + 1; j < close; j++) {
        if (items[j - 1].t === ',' || j === k + 1) add(j, to);
        if (matching[items[j].t]) j = closing(items, j);
      }
    } else types.add(k);
    return close;
  };

  // Le rang qui suit le type écrit à ce rang ; 0 : ce n'en est pas un.
  const pastType = (k, to) => {
    let typed = false;
    for (; k <= end; k++) {
      const { t, type } = items[k];
      const next = items[k + 1]?.t;
      if (t === '[' && next === '[') k = closing(items, k);                                // « [[maybe_unused]] »
      else if ((MEASURED.has(t) || ATTRIBUTES.has(t)) && next === '(') {
        typed = typed || MEASURED.has(t);
        k = closing(items, k + 1);
      } else if (/^(class|struct|union|enum)$/.test(t)) {
        const close = typeHere(k, to);
        if (close) {
          typed = true;
          k = close;
        }
      } else if (TYPES.has(t) || /^(__int\d+|_Bool)$/.test(t)) typed = true;
      else if (SPECIFIERS.has(t) || MORE_TYPES.has(t) || t === '::' || t === 'typename') continue;
      else if (type !== 'ident' || KEYWORDS.has(t) || (typed && items[k - 1].t !== '::')) break;
      else {
        typed = true;
        if (next !== '<') continue;
        k = pastArguments(items, k + 1) - 1;
        if (k < 0) return 0;
      }
    }
    return typed ? k : 0;
  };

  // Une déclaration à ce rang : un type, puis des noms, qui se voient jusqu'à « to ». one : un paramètre, un seul nom ; valued :
  // il lui faut une valeur, ou une suite (« if (Point *p = trouve()) », « if (Point p; lit(p)) »).
  const declaration = (k, to, { one = false, valued = false } = {}) => {
    if (items[k]?.t === 'using' && items[k + 2]?.t === '=') return add(k + 1, to);
    const from = k;
    k = pastType(k, to);
    if (!k) return;
    const deduced = items.slice(from, k).some((x) => x.t === 'auto');
    for (;;) {
      const star = k;
      while (POINTERS.has(items[k]?.t)) k++;
      const linked = !one && items.slice(star, k).some((x) => x.t === '&' || x.t === '&&');      // une référence a sa valeur, elle aussi
      let names = [];
      if (items[k]?.t === '[' && deduced) {                                                  // « auto [a, b] = paire(); »
        const close = closing(items, k);
        for (let j = k + 1; j < close; j++) names.push(j);
        k = close + 1;
      } else if (items[k]?.t === '(' && pointed(items, k)) {                                  // « int (*rappel)(int) »
        names = [pointed(items, k)];
        k = closing(items, closing(items, k) + 1) + 1;
      } else if (items[k]?.type === 'ident' && !reserved(items[k].t)) names = [k++];
      else return;
      let filled = false;
      while (['[', '(', '{'].includes(items[k]?.t)) {
        filled = filled || items[k].t === '{';
        k = closing(items, k) + 1;
      }
      while (ATTRIBUTES.has(items[k]?.t) && items[k + 1]?.t === '(') k = closing(items, k + 1) + 1;      // « int n __attribute__((unused)) = 0; »
      const after = items[k]?.t;
      const enough = after === '=' || filled || (!linked && after === ';') || (!valued && (after === ':' || (!linked && [',', ')', undefined].includes(after))));
      if (!enough) return;
      for (const j of names) add(j, to);
      while (k <= end && ![',', ';', ')'].includes(items[k].t)) {
        const past = matching[items[k].t] ? closing(items, k) + 1 : items[k].t === '<' ? pastArguments(items, k) : 0;
        k = past || k + 1;
      }
      if (one || items[k]?.t !== ',') return;
      k++;
    }
  };

  // Les paramètres d'une liste, qui se voient jusqu'à « to ». Le rang de sa fermante.
  const parameters = (open, to) => {
    const close = closing(items, open);
    declaration(open + 1, to, { one: true });
    for (let k = open + 1; k < close; k++) {
      if (matching[items[k].t]) k = closing(items, k);
      else if (items[k].t === '<') k = (pastArguments(items, k) || k + 1) - 1;
      else if (items[k].t === ',') declaration(k + 1, to, { one: true });
    }
    return close;
  };

  // Une fonction dans la fonction. Le rang de l'accolade de son corps, après ses paramètres ; 0 : elle n'en a pas.
  const bodies = new Set();
  const bodyAfter = (k) => {
    while (k <= end && ![';', ',', '=', ')', ']', '}', '{'].includes(items[k].t)) k = matching[items[k].t] ? closing(items, k) + 1 : items[k].t === '<' ? afterAngles(items, k) : k + 1;
    if (items[k]?.t !== '{') return 0;
    bodies.add(k);
    return k;
  };
  // « [&, n = 1](int a) -> int { » : ce que déclare une lambda se voit dans son corps.
  const lambda = (open) => {
    const close = closing(items, open);
    const k = items[close + 1]?.t === '<' ? afterAngles(items, close + 1) : close + 1;
    const body = bodyAfter(items[k]?.t === '(' ? closing(items, k) + 1 : k);
    if (!body) return;
    for (let j = open + 1; j < close; j++) if (items[j + 1].t === '=') add(j, closing(items, body));
    if (items[k].t === '(') parameters(k, closing(items, body));
  };
  // « struct Fin { ~Fin() { … } }; » : une fonction d'un type écrit ici.
  const method = (open) => {
    let k = closing(items, open) + 1;
    if (items[k]?.t === '(') return;                                                          // « operator()(int a) » : la suivante
    if (items[k]?.t === ':') {                                                                // « : a(1), b{2} { »
      do {
        while (k < end && !matching[items[k].t]) k = items[k].t === '<' ? afterAngles(items, k) : k + 1;
        k = closing(items, k) + 1;
      } while (items[k]?.t === ',');
    }
    const body = bodyAfter(k);
    if (body) parameters(open, closing(items, body));
  };

  let open = items.findIndex((x) => x.t === '(');
  if (items[open - 1]?.t === 'operator') open = items.findIndex((x, k) => k > open + 1 && x.t === '(');
  if (open < 0) return out;

  // Ce qui est ouvert, avec le rang où il se ferme : un bloc d'instructions, un type, ou autre chose. first : où commence
  // l'instruction ; closed : l'ouvrante de ce qui vient de se fermer.
  const body = parameters(open, end) + 1;
  const opened = [];
  let first = body;
  let closed = open;
  const begin = (k) => {
    if (/^[A-Z_\d]+$/.test(items[k]?.t) && items[k + 1]?.t === '(' && items[closing(items, k + 1) + 1]?.type === 'ident') k = closing(items, k + 1) + 1;      // « Q_UNUSED(a) int b; »
    first = k;
    declaration(k, opened.length ? opened[opened.length - 1].close : end);
  };
  // Cette accolade ouvre-t-elle un bloc ? Sinon, une liste de valeurs : « Point p = { a * b, 1 }; », « return (Point){ 1, 2 }; ».
  const opensBlock = (k, close) => {
    if (bodies.has(k) || (!opened.length && close === end)) return true;
    if (opened.length && !opened[opened.length - 1].block) return false;
    const before = items[k - 1].t;
    if (before === ')') return items[closed - 1].type === 'ident' && items[closed - 1].t !== 'return';
    return BEFORE_BLOCK.has(before) || (before === ']' && items[k - 2].t === ']');              // « if (x) [[likely]] { »
  };
  for (let k = body; k <= end; k++) {
    const { t } = items[k];
    const before = items[k - 1].t;
    const inside = !opened.length || opened[opened.length - 1].block;
    if (matching[t]) {
      const close = closing(items, k);
      const block = t === '{' && opensBlock(k, close);
      const member = opened[opened.length - 1]?.type;
      opened.push({ at: k, close, block, type: types.has(k) });
      if (block) begin(k + 1);
      else if (member && t === '(') method(k);
      else if (t === '[' && items[k + 1]?.t !== '[' && opensLambda(items[k - 1])) lambda(k);
      else if (t === '(') {
        const head = before === 'constexpr' ? k - 2 : k - 1;
        if (HEADS.has(items[head]?.t)) declaration(k + 1, statementEnd(items, head), { valued: TESTS.has(items[head].t), one: items[head].t === 'catch' });
      }
    } else if (t === ')' || t === ']' || t === '}') {
      const last = opened.pop();
      closed = last?.at ?? closed;
      if (last?.block) begin(k + 1);
    } else if (t === ';' && inside) begin(k + 1);
    else if (t === ':' && inside && opened.length && (k === first + 1 || /^(case|default)$/.test(items[first]?.t))) {
      if (k === first + 1) add(first, end, { label: true });
      begin(k + 1);
    }
  }
  return out;
}

// Les variables et les paramètres d'une fonction (celle de symbols) : [{ name, at, line }], at et line dans ce texte.
export function localsOf(text, fn) {
  const items = read(text.slice(fn.at, fn.end)).filter((x) => x.type !== 'directive');
  return { items, list: declaredIn(items).map((x) => ({ ...x, at: fn.at + x.at, line: fn.line + x.line - 1 })) };
}

// Où est déclaré un nom de la fonction où l'on est : { at, line }, ou null. at : la place du mot dont on part. Le même nom, dans
// deux blocs, est deux variables : la dernière déclarée avant ce mot, de celles qu'on y voit.
export function localAt(text, list, word, at) {
  const fn = enclosing(list.filter((s) => s.kind === 'function'), at);
  if (!fn) return null;
  const { items, list: declared } = localsOf(text, fn);
  let here = items.length - 1;
  while (here > 0 && fn.at + items[here].at > at) here--;
  const label = items[here - 1]?.t === 'goto';
  const seen = declared.filter((x) => x.name === word && !!x.label === label && (label || (x.from <= here && here <= x.to)));
  return seen.length ? { at: seen[seen.length - 1].at, line: seen[seen.length - 1].line } : null;
}
