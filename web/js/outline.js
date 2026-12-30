// outline.js — ce qu'un texte C ou C++ définit : ses fonctions, ses types, ses macros, ses variables, chacun à sa ligne. La
// liste des fonctions d'un fichier, « Aller à la définition » et la complétion en vivent. Pur, sans DOM : essayé sous Node
// (tests/code.test.mjs).
//
// Ce n'est pas un compilateur : il suit les accolades et regarde comment commence chaque déclaration. Il ne développe pas les
// macros ; ce qu'il ne comprend pas, il le passe. Après « #else », les accolades reprennent où elles en étaient au « #if » :
// deux débuts d'une même fonction, un par système, ne décalent pas la suite.
//
// symbols(text) → [{ name, full, kind, at, end, line, decl, text, params }] dans l'ordre du texte :
//   name   le nom seul ; full, avec ses espaces de noms et ses classes (« geo::Point::x ») ; short, sans l'espace de noms
//          qui l'entoure (« Point::x »)
//   kind   'function', 'class', 'struct', 'union', 'enum', 'type' (typedef, using, concept), 'macro', 'variable', 'field',
//          'value' (d'une énumération), 'namespace'
//   at     la place de son nom ; end, la fin de ce qu'il définit ; line, sa ligne (la première est 1)
//   decl   vrai pour une déclaration sans corps : un prototype, « class X; », « extern int n; »
//   text   sa première ligne, d'un trait : « double aire(double rayon) » ; params, ceux d'une fonction ou d'une macro
//   member vrai s'il est écrit dans une classe

import { tokenize, endsLine, KEYWORDS, TYPES } from './cpp.js';

const BLOCK = new Set(['class', 'struct', 'union', 'enum']);
const SPECIFIERS = new Set(['static', 'inline', 'extern', 'constexpr', 'consteval', 'constinit', 'virtual', 'explicit', 'friend', 'const', 'volatile', 'mutable', 'thread_local', 'register', 'typedef', 'extern "C"', 'extern "C++"']);
const CALLS = new Set(['decltype', '__attribute__', '__declspec', 'alignas', 'noexcept', 'throw', 'requires', 'explicit', 'sizeof', 'static_assert', 'asm', '__asm__', '_Alignas', '_Static_assert']);
const AFTER = new Set(['const', 'noexcept', 'override', 'final', 'volatile', 'throw', 'try', 'requires', '__attribute__']);
const ACCESS = new Set(['public', 'private', 'protected', 'signals', 'slots', 'Q_SIGNALS', 'Q_SLOTS']);
const STATEMENTS = new Set(['if', 'for', 'while', 'switch', 'return', 'do', 'else', 'case', 'goto', 'delete', 'new', 'throw', 'catch']);

const reserved = (t) => KEYWORDS.has(t) || TYPES.has(t);
const matching = { __proto__: null, '(': ')', '[': ']', '{': '}' };      // « constructor » n'en est pas une

// Les morceaux utiles, avec leur ligne ; les directives, à part, à leur rang.
function read(text) {
  const out = [];
  let line = 1;
  let directive = null;    // celle qu'on lit
  for (const t of tokenize(text)) {
    const here = line;
    for (let k = t.text.indexOf('\n'); k >= 0; k = t.text.indexOf('\n', k + 1)) line++;
    if (t.type === 'space') {
      if (directive && endsLine(t.text)) directive = null;
      continue;
    }
    if (t.type === 'comment') continue;
    const item = { t: t.text, type: t.type, at: t.start, end: t.end, line: here };
    if (t.type === 'directive') {
      directive = { ...item, word: t.text.replace(/^#\s*/, ''), rest: [] };
      out.push(directive);
    } else if (directive) directive.rest.push(item);
    else if (t.type === 'string' && out[out.length - 1]?.t === 'extern') Object.assign(out[out.length - 1], { t: `extern ${t.text}`, type: 'string', end: t.end });   // d'un bloc
    else out.push(item);
  }
  return out;
}

// L'indice de la fermante de l'ouvrante k ; la fin de la liste si rien ne la ferme. Une branche « #else » reprend au compte
// de son « #if » ; celle d'un « #if » plus ancien que l'ouvrante ne la concerne pas.
function closing(items, k) {
  const open = items[k].t;
  const close = matching[open];
  const branches = [];
  let depth = 0;
  for (let i = k; i < items.length; i++) {
    const { t, word } = items[i];
    if (word === undefined) {
      if (t === open) depth++;
      else if (t === close && --depth === 0) return i;
    } else if (/^if/.test(word)) branches.push(depth);
    else if (word === 'endif') branches.pop();
    else if (/^el/.test(word) && branches.length) depth = branches[branches.length - 1];
    else if (/^el/.test(word)) {
      for (let deep = 0; ++i < items.length;) {
        if (/^if/.test(items[i].word)) deep++;
        else if (items[i].word === 'endif' && --deep < 0) break;
      }
    }
  }
  return items.length - 1;
}

// Après « template », la fin de ses paramètres : l'indice qui suit « > ».
function afterAngles(items, k) {
  if (items[k]?.t !== '<') return k;
  let depth = 0;
  for (let i = k; i < items.length; i++) {
    const { t } = items[i];
    if (t === '<') depth++;
    else if (t === '>' && --depth <= 0) return i + 1;
    else if (t === '>>' && (depth -= 2) <= 0) return i + 1;
    else if (t === '(' || t === '[' || t === '{') i = closing(items, i);
    else if (t === ';') return i;
  }
  return items.length;
}

// La place après « template <…> », à la place k, et la clause « requires … » qui peut le suivre.
function afterTemplate(items, k) {
  k = afterAngles(items, k + 1);
  if (items[k]?.t !== 'requires') return k;
  do {
    k++;                                                       // « requires », « && », « || »
    if (items[k]?.t === 'requires') k += items[k + 1]?.t === '(' ? closing(items, k + 1) - k + 1 : 1;
    if (matching[items[k]?.t]) k = closing(items, k) + 1;
    else for (let more = true; more && k < items.length;) {      // « std::integral<T> »
      if (items[k].t === '::') k++;
      k = afterAngles(items, k + 1);
      more = items[k]?.t === '::';
    }
  } while (items[k]?.t === '&&' || items[k]?.t === '||');
  return k;
}

// Des morceaux remis sur une ligne, espacés comme dans le texte : un blanc où il y en a, une fin de ligne ou un commentaire ;
// aucun au bord des parenthèses, toujours un après une virgule.
export function flat(items) {
  let out = '';
  let last = null;
  for (const it of items) {
    if (last && (last.t === ',' || (it.at > last.end && !/^[([]$/.test(last.t) && !/^[)\],;]$/.test(it.t)))) out += ' ';
    out += it.t;
    last = it;
  }
  return out;
}

// Les paramètres entre deux parenthèses, coupés à leurs virgules.
function paramsOf(items, open, close) {
  const out = [];
  let from = open + 1;
  let depth = 0;
  let angle = 0;
  for (let i = open + 1; i <= close; i++) {
    const { t } = items[i];
    if (i === close || (t === ',' && depth === 0 && angle <= 0)) {
      if (i > from) out.push(flat(items.slice(from, i)));
      from = i + 1;
      angle = 0;
    } else if (matching[t]) depth++;
    else if (t === ')' || t === ']' || t === '}') depth--;
    else if (t === '<') angle++;
    else if (t === '>') angle--;
    else if (t === '>>') angle -= 2;
  }
  return out.length === 1 && out[0] === 'void' ? [] : out;
}

export function symbols(text) {
  const items = read(text);
  const found = [];
  const branches = [];     // les #if ouverts : l'état où reprendre à #else
  let scopes = [];         // { kind, name } : espaces de noms et types ouverts
  let head = [];           // ce qui précède, depuis la dernière déclaration finie
  let closed = null;       // la fonction qui vient de se fermer
  let aliasing = false;    // un type vient de se fermer, sous « typedef » : les noms qui suivent sont les siens

  const prefix = (names = []) => [...scopes.map((s) => s.name).filter(Boolean), ...names].join('::');
  const add = (kind, item, more = {}) => {
    const s = { name: item.t, full: item.t, kind, at: item.at, end: item.end, line: item.line, decl: false, text: item.t, ...more };
    s.full = prefix(more.qualifiers ? [...more.qualifiers, s.name] : [s.name]);
    s.member = BLOCK.has(scopes[scopes.length - 1]?.kind);
    s.short = [...scopes.filter((x) => BLOCK.has(x.kind) && x.name).map((x) => x.name), ...(more.qualifiers || []), s.name].join('::');
    delete s.qualifiers;
    found.push(s);
    return s;
  };

  const define = ({ word, rest }) => {
    if (word !== 'define' || rest[0]?.type !== 'ident') return;
    const [name, open] = rest;
    const call = open?.t === '(' && open.at === name.end;
    const close = call ? closing(rest, 1) : 0;
    const params = call ? rest.slice(2, close).filter((x) => x.t !== ',').map((x) => x.t) : undefined;
    const s = add('macro', name, { end: rest[rest.length - 1].end, params, text: `#define ${name.t}${call ? `(${params.join(', ')})` : ''} ${flat(rest.slice(call ? close + 1 : 1))}`.trim().slice(0, 200) });
    s.full = s.short = s.name;
  };

  // Une macro seule sur sa ligne, devant une déclaration, n'en est pas : « Q_OBJECT », « DECLARE_HANDLE(poignee) » ; sauf si la
  // déclaration n'a pas d'autre type : « API(void) », puis « lire(int voie); ».
  const bare = (list) => {
    if (list[0]?.type !== 'ident' || !/^[A-Z_\d]+$/.test(list[0].t)) return list;
    const past = list[1]?.t === '(' ? closing(list, 1) + 1 : 1;
    const next = list[past];
    if (next?.type !== 'ident' || next.line === list[past - 1].line || (past === 1 && !reserved(next.t) && !SPECIFIERS.has(next.t))) return list;
    const rest = bare(list.slice(past));
    return rest[1]?.t === '(' ? list : rest;
  };

  // Où commence une déclaration : après « template <…> », « static », et la macro ou l'attribut d'un type (« EXPORTE class X »).
  const startOf = (list) => {
    let k = 0;
    const past = () => {
      for (;;) {
        if (list[k]?.t === 'template') k = afterTemplate(list, k);
        else if (list[k]?.t === '[') k = closing(list, k) + 1;
        else if (SPECIFIERS.has(list[k]?.t)) k++;
        else return k;
      }
    };
    const start = past();
    while (list[k]?.type === 'ident' && (!reserved(list[k].t) || CALLS.has(list[k].t))) {
      k = list[k + 1]?.t === '(' ? closing(list, k + 1) + 1 : k + 1;
      if (BLOCK.has(list[past()]?.t)) return k;
    }
    return start;
  };

  // « (*rappel)(int) », « (WINAPI *Rappel)(int) », « (&suite)[3] » : l'indice du nom que ces parenthèses entourent, 0 sans.
  const pointed = (list, open) => {
    const close = closing(list, open);
    let k = open + 1;
    while (k < close && (list[k].type === 'ident' || list[k].t === '::')) k++;
    if (!['*', '&', '&&', '^'].includes(list[k]?.t) || !['(', '['].includes(list[close + 1]?.t)) return 0;
    while (k < close && (list[k].type !== 'ident' || KEYWORDS.has(list[k].t))) k++;
    return k < close ? k : 0;
  };

  // Le nom d'une fonction : ce qui précède la première parenthèse qui en ouvre les paramètres.
  const functionIn = (list) => {
    let i = 0;
    while (list[i]?.t === 'template') i = afterTemplate(list, i);
    const start = i;
    for (; i < list.length; i++) {
      const { t } = list[i];
      if (t === '=' && list[i - 1]?.t !== 'operator') return null;
      if (t === 'operator') {
        let open = i + 1;
        if (list[open]?.t === '(' && list[open + 1]?.t === ')') open += 2;
        while (open < list.length && list[open].t !== '(' && !(list[open].t === '[' && list[open + 1]?.t === '[')) open++;
        const name = { ...list[i], t: 'operator' + (/^\w/.test(list[i + 1]?.t || '') ? ' ' : '') + flat(list.slice(i + 1, open)), end: list[open - 1].end };
        if (list[open]?.t === '[') open = closing(list, open) + 1;      // « operator() [[nodiscard]] (int a) »
        if (list[open]?.t !== '(') return null;
        return { first: i, name, open, close: closing(list, open), start };
      }
      if (t === '[' || t === '{') {
        i = closing(list, i);
        continue;
      }
      if (t === '<' && list[i - 1]?.type === 'ident') {
        const after = afterAngles(list, i);
        if (after < list.length) i = after - 1;
        continue;
      }
      if (t !== '(' || i === 0) continue;
      const before = list[i - 1];
      const close = closing(list, i);
      const k = CALLS.has(before.t) ? 0 : pointed(list, i);
      if (k) {
        // « void (*gestion)(int) » : un pointeur de fonction n'est pas une fonction ; « void (*choisir(int voie))(int) » en rend un.
        if (list[k + 1]?.t !== '(') return null;
        return { first: k, name: list[k], open: k + 1, close: closing(list, k + 1), start, stop: list.length };
      }
      if (before.type !== 'ident' || CALLS.has(before.t)) {
        i = close;
        continue;
      }
      if (reserved(before.t)) return null;
      // « EXPORTE(int) lire(void) » : une macro devant la déclaration, pas son nom.
      if (list[close + 1]?.type === 'ident' && !AFTER.has(list[close + 1].t) && before.t !== scopes[scopes.length - 1]?.name && !list.slice(0, i - 1).some((x) => x.type === 'ident' && !SPECIFIERS.has(x.t))) {
        i = close;
        continue;
      }
      return { first: i - 1, name: before, open: i, close, start };
    }
    return null;
  };

  const functionSymbol = (list, decl, end) => {
    const fn = functionIn(list);
    if (!fn) return null;
    let { first } = fn;
    let { name } = fn;
    if (list[first - 1]?.t === '~') name = { ...name, t: '~' + name.t, at: list[--first].at };
    const qualifiers = [];
    while (list[first - 1]?.t === '::') {
      // « geo::Point<T>::x » : les paramètres d'un modèle ne font pas partie du nom.
      let k = first - 2;
      if (list[k]?.t === '>') {
        for (let depth = 0; k >= 0; k--) {
          if (list[k].t === '>') depth++;
          else if (list[k].t === '<' && --depth === 0) break;
        }
        k--;
      }
      if (list[k]?.type !== 'ident' || reserved(list[k].t)) break;
      qualifiers.unshift(list[k].t);
      first = k;
    }
    const { start } = fn;
    const typed = list.slice(start, first).some((x) => x.type === 'ident' && !SPECIFIERS.has(x.t));
    const scope = scopes[scopes.length - 1];
    const owner = qualifiers[qualifiers.length - 1] || (BLOCK.has(scope?.kind) ? scope.name : '');
    const special = owner && (name.t === owner || name.t === '~' + owner);
    if (!typed && !special && !name.t.startsWith('operator')) {
      // Sans type devant : une macro qu'on emploie, ou « main() » du vieux C, qui a un corps.
      if (decl || list.length !== fn.close + 1) return null;
    }
    const params = paramsOf(list, fn.open, fn.close);
    // « Point p(1, 2); » : des valeurs, donc une variable.
    if (decl && params.some((p) => /^([-+]?\s*\d|"|'|true$|false$|nullptr$|NULL$|&|\*|[^=]*(\w\.\w|->))/.test(p))) return null;
    if (list.some((x) => x.t === 'friend') && decl) return null;
    let stop = fn.stop || fn.close + 1;
    while (list[stop] && ['const', 'noexcept', 'override', 'final', 'volatile', '&', '&&'].includes(list[stop].t)) stop++;
    if (list[stop]?.t === '->') stop = list.length;      // « auto f(int a) -> int »
    // Hors de sa classe, « Point::~Point() = default; » définit.
    return add('function', name, { qualifiers, decl: decl && !qualifiers.length, end, params, text: flat(list.slice(start, stop).filter((x) => x.type !== 'directive')) });
  };

  // Les noms qu'une déclaration sans parenthèses introduit : « int a, *b[4] = { … }; ».
  const variablesIn = (list, kind) => {
    let i = 0;
    while (list[i]?.t === 'template') i = afterTemplate(list, i);
    if (list.slice(i).some((x) => x.t === 'friend') || STATEMENTS.has(list[i]?.t)) return;
    const from = i;
    const decl = /^extern\b/.test(list[from]?.t) && !list.some((x) => x.t === '=');
    let last = null;
    let owners = [];   // « int Point::nombre = 0; » : la classe d'un membre défini hors d'elle
    let before = '';
    let seen = 0;      // les noms vus : le type, puis la variable
    let skip = false;  // après « = » : sa valeur
    const take = () => {
      if (last && seen > 1) add(kind, last, { qualifiers: owners, decl, text: flat(list.slice(from)).slice(0, 200) });
      last = null;
      seen = Math.max(1, seen - 1);
      skip = false;
    };
    for (; i < list.length; i++) {
      const { t, type } = list[i];
      if (t === ',') take();
      else if (skip && !matching[t]) continue;
      else if (t === '=') skip = true;
      else if (t === '(' && !skip && pointed(list, i)) {
        last = list[pointed(list, i)];    // un pointeur de fonction : son nom
        owners = [];
        seen += 2;
        i = closing(list, closing(list, i) + 1);
      } else if (matching[t]) i = closing(list, i);
      else if (t === '<' && list[i - 1]?.type === 'ident') i = Math.max(i, afterAngles(list, i) - 1);
      else if (t === ':' && kind === 'field') skip = true;   // un champ de bits
      else if (t === '::') last = null;
      else if (type === 'ident' && !CALLS.has(t) && (!KEYWORDS.has(t) || TYPES.has(t))) {
        const inside = list[i - 1]?.t === '::';
        owners = inside ? [...owners, before] : [];
        before = t;
        if (!inside) seen++;
        last = TYPES.has(t) ? null : list[i];
      }
    }
    take();
  };

  // Les noms que donne un « typedef » : « unsigned char octet, *octets », « char Nom[MAX] », « int calcul(int a) » ; celui d'un
  // pointeur de fonction est entre ses parenthèses, « void (CALLBACK *Rappel)(int code) ».
  const aliasesIn = (list) => {
    const names = [];
    let name = null;
    for (let i = 0; i < list.length; i++) {
      const { t, type } = list[i];
      if (t === ',') {
        if (name) names.push(name);
        name = null;
      } else if (matching[t]) {
        if (t === '(') name = list[pointed(list, i) || -1] || name;
        i = closing(list, i);
      } else if (t === '<' && list[i - 1]?.type === 'ident') i = Math.max(i, afterAngles(list, i) - 1);
      else if (type === 'ident' && !KEYWORDS.has(t) && !CALLS.has(t)) name = list[i];
    }
    return name ? [...names, name] : names;
  };

  const finish = (end) => {
    // Une déclaration finie par « ; ».
    const list = bare(head);
    head = [];
    if (aliasing) {
      aliasing = false;
      for (const x of aliasesIn(list)) add('type', x, { end });
      return;
    }
    const k = startOf(list);
    const first = list[k];
    if (!first || STATEMENTS.has(first.t)) return;
    if (list.some((x) => x.t === 'typedef')) {
      for (const x of aliasesIn(list)) add('type', x, { end, text: flat(list) });
      return;
    }
    if (first.t === 'using' || first.t === 'concept') {
      if (list.some((x) => x.t === '=')) add('type', list[k + 1], { end, text: flat(list) });
      return;
    }
    if (first.t === 'namespace') {
      if (list[k + 2]?.t === '=') add('namespace', list[k + 1], { end, text: flat(list) });      // « namespace fs = std::filesystem; »
      return;
    }
    if (BLOCK.has(first.t)) {
      // « struct Point; », « class API Moteur; », « enum class Etat : char; » : le type est annoncé ; « struct Point p; », une variable.
      const colon = list.findIndex((x) => x.t === ':');
      const names = list.slice(k + 1, colon < 0 ? list.length : colon).filter((x) => x.t !== 'class' && x.t !== 'struct');
      if (names.length && names.every((x, j) => x.type === 'ident' && (j === names.length - 1 || /^[A-Z_\d]+$/.test(x.t)))) {
        if (!list.some((x) => x.t === 'friend')) add(first.t, names[names.length - 1], { end, decl: true, text: flat(list) });
        return;
      }
    }
    if (functionSymbol(list, true, end)) return;
    variablesIn(list, BLOCK.has(scopes[scopes.length - 1]?.kind) ? 'field' : 'variable');
  };

  let i = 0;
  // Ce qui va d'un bloc, jusqu'à sa fermante, au milieu d'une déclaration.
  const swallow = () => {
    for (const close = closing(items, i); i <= close && i < items.length; i++) if (items[i].type === 'directive') define(items[i]); else head.push(items[i]);
    i--;
  };
  for (; i < items.length; i++) {
    const it = items[i];
    if (it.type === 'directive') {
      if (it.word === 'define') define(it);
      else if (/^if/.test(it.word)) branches.push({ scopes: [...scopes], head: [...head], aliasing });
      else if (/^el/.test(it.word) && branches.length) {
        const at = branches[branches.length - 1];
        for (const s of scopes.slice(at.scopes.length)) if (s.symbol) s.symbol.end = it.at;
        scopes = [...at.scopes];
        head = [...at.head];
        aliasing = at.aliasing;
      } else if (it.word === 'endif') branches.pop();
      continue;
    }
    // Dans un corps, seules les accolades comptent.
    if (scopes[scopes.length - 1]?.kind === 'body') {
      if (it.t === '{') scopes.push({ kind: 'body', name: '' });
      else if (it.t === '}') {
        const { symbol } = scopes.pop();
        if (symbol) {
          symbol.end = it.end;
          closed = symbol;
        }
      }
      continue;
    }
    if (it.t === ';') {
      finish(it.end);
      continue;
    }
    if (it.t === '}') {
      const scope = scopes.pop();
      if (scope?.symbol) scope.symbol.end = it.end;
      aliasing = !!scope?.typedef;
      // « } nom; » : les noms qui suivent un type en sont des variables, ou, sous « typedef », ses autres noms.
      head = BLOCK.has(scope?.kind) && !aliasing ? [{ ...it, t: `${scope.kind} ${scope.name || '…'}`, type: 'ident' }] : [];
      continue;
    }
    if (it.t === ':' && ACCESS.has(head[head.length - 1]?.t)) {
      head = [];
      continue;
    }
    if (it.t !== '{') {
      // Ce qui est entre parenthèses, avec ses accolades (un lambda par défaut), va d'un bloc.
      if (it.t === '(' || it.t === '[') swallow();
      else head.push(it);
      continue;
    }

    // Une accolade s'ouvre : que commence-t-elle ?
    head = bare(head);
    const k = startOf(head);
    const word = head[k]?.t;
    if (head.some((x) => x.t === 'namespace') && !head.some((x) => x.t === '=')) {
      const names = head.slice(head.findIndex((x) => x.t === 'namespace') + 1).filter((x) => x.type === 'ident' && x.t !== 'inline');
      const symbol = names.length ? add('namespace', names[names.length - 1], { qualifiers: names.slice(0, -1).map((x) => x.t), text: flat(head) }) : null;
      scopes.push({ kind: 'namespace', name: names.map((x) => x.t).join('::'), symbol });
      head = [];
      continue;
    }
    if (head.length === 1 && head[0].type === 'string') {
      scopes.push({ kind: 'namespace', name: '' });    // extern "C" {
      head = [];
      continue;
    }
    if (BLOCK.has(word) && !head.slice(k).some((x) => x.t === '=')) {      // « template <typename T = int> class » : ce « = » n'en est pas
      // Le nom : le dernier avant « : » (ses bases), « final » ou l'accolade ; les attributs entre crochets n'en sont pas.
      let name = null;
      for (let j = k + 1; j < head.length && head[j].t !== ':'; j++) {
        if (head[j].t === '[' || head[j].t === '(') j = closing(head, j);
        else if (head[j].t === '<') j = afterAngles(head, j) - 1;
        else if (head[j].type === 'ident' && !['final', 'class', 'struct', 'alignas', '__attribute__', '__declspec'].includes(head[j].t)) name = head[j];
      }
      const colon = head.findIndex((x, j) => j > k && x.t === ':');
      const fn = colon < 0 ? functionIn(head) : null;
      if (!fn) {
        const symbol = name ? add(word, name, { text: flat(head) }) : null;
        const typedef = head.some((x) => x.t === 'typedef');
        if (word === 'enum') {
          const close = closing(items, i);
          for (let j = i + 1, start = true; j < close; j++) {
            if (items[j].type === 'directive') {
              define(items[j]);
              continue;
            }
            if (start && items[j].type === 'ident') add('value', items[j], { text: `${name ? name.t + ' ' : ''}${items[j].t}` });
            start = items[j].t === ',';
            if (matching[items[j].t]) j = closing(items, j);
          }
          if (symbol) symbol.end = items[close].end;
          i = close;
          head = typedef ? [] : [{ ...items[close], t: `enum ${name?.t || '…'}`, type: 'ident' }];
          aliasing = typedef;
        } else {
          scopes.push({ kind: word, name: name?.t || '', symbol, typedef });
          head = [];
        }
        continue;
      }
    }
    // « try { } catch (…) { » : la suite de la même fonction.
    if (head[0]?.t === 'catch') {
      scopes.push({ kind: 'body', name: '', symbol: closed });
      head = [];
      continue;
    }
    // Un corps de fonction, ou une valeur entre accolades : l'un finit la déclaration, l'autre non.
    // « Point::Point(int x) : x_(x) { » : la liste qui initialise les membres n'est pas dans la signature.
    let list = head;
    let depth = 0;
    let angle = 0;
    const colon = head.findIndex((x, j) => {
      if (matching[x.t]) depth++;
      else if (x.t === ')' || x.t === ']' || x.t === '}') depth--;
      else if (x.t === '<') angle++;
      else if (x.t === '>') angle--;
      return x.t === ':' && depth === 0 && angle <= 0 && head[j - 1]?.t === ')';
    });
    if (colon > 0) list = head.slice(0, colon);
    if (list[list.length - 1]?.t === 'try') list = list.slice(0, -1);
    const fn = functionIn(list);
    const close = fn && colon < 0 ? i : closing(items, i);
    const last = head[head.length - 1];
    // « : x_{0}, y_(1) { » : cette accolade-ci initialise un membre, le corps vient après.
    const member = colon > 0 && last.type === 'ident' && last.t !== 'try' && (items[close + 1]?.t === ',' || items[close + 1]?.t === '{');
    if (!fn && (!last || last.t === ')') && !head.some((x) => x.t === '=')) {
      scopes.push({ kind: 'body', name: '' });    // le corps de ce qu'on ne sait pas nommer : la suite n'en est pas
      head = [];
      continue;
    }
    if (!fn || member) {
      swallow();
      continue;
    }
    scopes.push({ kind: 'body', name: '', symbol: functionSymbol(list, false, text.length) });
    head = [];
  }
  return found;
}

// Les #include d'un texte : [{ name, quoted, line, at, end }], at et end entourant son nom.
export function includes(text) {
  const out = [];
  let at = 0;
  let line = 1;
  for (const row of text.split('\n')) {
    const m = /^(\s*#\s*include\s*)(["<])([^">]+)[">]/.exec(row);
    if (m) out.push({ name: m[3].trim(), quoted: m[2] === '"', line, at: at + m[1].length + 1, end: at + m[1].length + 1 + m[3].length });
    at += row.length + 1;
    line++;
  }
  return out;
}

// La fonction ou le type où l'on est : le plus petit de ceux qui contiennent cette place.
export function enclosing(list, at) {
  let best = null;
  for (const s of list) {
    if (s.decl || !['function', 'class', 'struct', 'union', 'enum'].includes(s.kind) || at < s.at || at > s.end) continue;
    if (!best || s.end - s.at <= best.end - best.at) best = s;
  }
  return best;
}

// Une variable ou un paramètre de la fonction où l'on est : { at, line }, ou null. at : la place du mot dont on part.
export function localAt(text, list, word, at) {
  const fn = enclosing(list.filter((s) => s.kind === 'function'), at);
  if (!fn) return null;
  const body = text.slice(fn.at, fn.end);
  const items = read(body).filter((x) => x.type !== 'directive');
  for (let k = 1; k < items.length; k++) {
    if (items[k].t !== word || items[k].type !== 'ident') continue;
    let j = k - 1;
    while (j >= 0 && (items[j].t === '*' || items[j].t === '&' || items[j].t === '&&' || items[j].t === 'const')) j--;
    const type = items[j];
    const next = items[k + 1]?.t;
    const typed = type && (type.t === '>' || (type.type === 'ident' && !STATEMENTS.has(type.t) && !['sizeof', 'not', 'and', 'or', 'co_return', 'co_yield', 'co_await', 'typename', 'operator'].includes(type.t)))
      && !(j === k - 1 ? false : ['=', '(', ',', 'return'].includes(items[j - 1]?.t) && !TYPES.has(type.t) && next !== ',' && next !== ')');
    if (typed && ['=', ';', ',', ')', '(', '{', '[', ':'].includes(next)) return { at: fn.at + items[k].at, line: fn.line + items[k].line - 1 };
    if (['[', ',', '&'].includes(items[k - 1].t) && autoList(items, k)) return { at: fn.at + items[k].at, line: fn.line + items[k].line - 1 };
  }
  return null;
}

// « auto [a, b] = » : le mot k est-il dans cette liste ?
function autoList(items, k) {
  let j = k - 1;
  while (j > 0 && (items[j].t === ',' || items[j].type === 'ident')) j--;
  if (items[j].t !== '[') return false;
  while (j > 0 && ['[', '&', '&&'].includes(items[j].t)) j--;
  return items[j].t === 'auto';
}

// De tous les symboles d'un même nom, [{ file, symbol }], ceux où aller. D'une définition, on va à sa déclaration, et
// l'inverse ; d'ailleurs, aux définitions, ou à défaut aux déclarations. from : le fichier et la place du mot, ce qui le
// précède (« Classe:: », « . »), la classe ou la fonction où l'on est.
export function choose(found, { file, at, qualifier = '', member = false, scope = '' }) {
  const kept = (test) => {
    const some = found.filter(test);
    if (some.length) found = some;
  };
  if (found.length > 1) found = found.filter((x) => x.symbol.kind !== 'namespace');
  const here = found.find((x) => x.file === file && x.symbol.at === at);
  if (here) {
    const twins = found.filter((x) => x !== here && x.symbol.full === here.symbol.full);
    const other = twins.filter((x) => x.symbol.decl !== here.symbol.decl);
    // Des surcharges : celle qui a les mêmes paramètres d'abord.
    const args = (s) => (s.params || []).map((p) => p.replace(/\s*=.*$/, '').replace(/\s*\b\w+$/, (m, k, all) => (all.length > m.length ? '' : m)).replace(/\s/g, '')).join();
    const same = other.filter((x) => args(x.symbol) === args(here.symbol));
    if (same.length || other.length) return same.length ? same : other;
    return twins.length ? twins : [here];
  }
  if (qualifier) kept((x) => x.symbol.full.endsWith(`${qualifier}::${x.symbol.name}`));
  else if (member) kept((x) => x.symbol.full.includes('::') && ['function', 'field'].includes(x.symbol.kind));
  else {
    // Dans une méthode, ses propres membres d'abord ; ailleurs, pas ceux des classes.
    const owner = scope.includes('::') ? scope.slice(0, scope.lastIndexOf('::')) : scope;
    if (owner && found.some((x) => x.symbol.full === `${owner}::${x.symbol.name}`)) kept((x) => x.symbol.full === `${owner}::${x.symbol.name}`);
    else kept((x) => !found.some((y) => y.symbol.full === x.symbol.full && y.symbol.member));
  }
  // Une classe plutôt que son constructeur.
  kept((x) => !(x.symbol.kind === 'function' && found.some((y) => y !== x && ['class', 'struct', 'union'].includes(y.symbol.kind) && !y.symbol.decl && x.symbol.full === `${y.symbol.full}::${y.symbol.name}`)));
  kept((x) => !x.symbol.decl);
  return found;
}

// Le commentaire écrit juste au-dessus d'une place : ses mots, d'un trait, sans ses étoiles ni ses balises (@brief) ; '' s'il n'y
// en a pas. C'est ce que l'explorateur de bibliothèques dit d'une fonction du projet.
export function commentAbove(text, at) {
  const rows = text.slice(0, text.lastIndexOf('\n', at - 1) + 1).split('\n').slice(0, -1);
  const out = [];
  if (/\*\/\s*$/.test(rows[rows.length - 1] || '')) {
    do out.unshift(rows.pop()); while (rows.length && !out[0].includes('/*'));
    if (!/^\s*\/\*/.test(out[0])) return '';
  } else while (/^\s*\/\//.test(rows[rows.length - 1] || '')) out.unshift(rows.pop());
  const said = [];
  for (const row of out) {
    const line = row.replace(/\*\/\s*$/, '').replace(/^\s*(?:\/\*+!?<?|\/\/+!?<?|\*+)/, '').replace(/[@\\]brief\s*/, '').trim();
    if (/^[@\\]\w+/.test(line)) break;                 // @param, @return : la suite est pour chaque paramètre
    if (/[\p{L}\d]/u.test(line)) said.push(line);
    else if (said.length) break;                      // une ligne vide : la première phrase est finie
  }
  return said.join(' ').slice(0, 400);
}
