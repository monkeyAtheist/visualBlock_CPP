// preproc.js — l'expansion d'un appel de macro, telle que la fait le préprocesseur (0.31) : l'essai de la
// page des macros, qui montre ce que devient CARRE(a + 1). Pur, sans DOM ; essayé contre g++ -E
// (tests/editeur.test.mjs).
//
// L'algorithme est celui de la norme, dans la forme qu'en a donnée Dave Prosser : chaque morceau porte
// l'ensemble des macros dont il est issu (son « ensemble caché ») et n'est plus remplacé par l'une d'elles,
// si bien qu'une macro ne se rappelle jamais elle-même. Les arguments sont remplacés avant d'entrer dans
// le corps, sauf auprès de # (qui en fait une chaîne) et de ## (qui colle deux morceaux) ; le résultat est
// relu avec ce qui suit l'appel, où une macro-fonction peut trouver sa parenthèse.

import { tokenize } from './cpp.js';

const EMPTY = new Set();
const MAX_STEPS = 20000;     // remplacements, au plus : une macro mal faite ne bloque pas la page
const MAX_TOKENS = 50000;    // morceaux produits, au plus, par une expansion
const OVERFLOW = new Error('expansion trop longue');

// Les morceaux du préprocesseur : { t (texte), k (sorte), sp (précédé d'un blanc), hide }.
export function ppTokens(text) {
  const out = [];
  let sp = false;
  for (const tok of tokenize(text, { directives: false })) {
    if (tok.type === 'space' || tok.type === 'comment') {
      sp = true;
      continue;
    }
    out.push({ t: tok.text, k: tok.type, sp, hide: EMPTY });
    sp = false;
  }
  return out;
}

// Les définitions, d'une liste d'entrées { name, params (absent pour une macro simple, « ... » en
// dernier pour une macro variadique), body ou value, statement } : une instruction s'écrit
// do { … } while (0), comme le fait le cœur (macroLines). Une entrée plus loin dans la liste remplace
// une précédente du même nom.
export function compileDefs(list) {
  const defs = new Map();
  for (const d of list) {
    if (!d?.name) continue;
    const params = Array.isArray(d.params) ? d.params.map((p) => String(p).trim()) : null;
    const text = String(d.body ?? d.value ?? '');
    defs.set(d.name, {
      params,
      variadic: !!params && params[params.length - 1] === '...',
      body: ppTokens(params && d.statement ? `do { ${text} } while (0)` : text),
    });
  }
  return defs;
}

const clone = (x, sp = x.sp) => ({ t: x.t, k: x.k, sp, hide: x.hide });
const isPunct = (x, t) => x && x.k === 'punct' && x.t === t;
const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

// L'expansion d'un texte avec les macros defs (une Map, voir compileDefs). Rend { text, tokens, errors }.
export function expand(text, defs) {
  const errors = [];
  const say = (message) => {
    if (!errors.includes(message)) errors.push(message);
  };
  let steps = 0;
  let produced = 0;
  let tokens;
  try {
    tokens = expandList(ppTokens(text));
  } catch (err) {
    if (err !== OVERFLOW) throw err;
    say('l\'expansion ne s\'arrête pas : une macro en appelle d\'autres sans fin');
    tokens = ppTokens(text);
  }
  return { text: render(tokens), tokens, errors };

  // Remplace dans ts les morceaux de from à to (compris) par body, sans étaler un long tableau en arguments.
  function replace(ts, from, to, body) {
    produced += body.length;
    if (++steps > MAX_STEPS || produced > MAX_TOKENS) throw OVERFLOW;
    return ts.slice(0, from).concat(body, ts.slice(to + 1));
  }

  function expandList(input) {
    let ts = input;
    const res = [];
    let i = 0;
    while (i < ts.length) {
      const tok = ts[i];
      const def = tok.k === 'ident' ? defs.get(tok.t) : null;
      if (!def || tok.hide.has(tok.t)) {
        res.push(tok);
        i++;
        continue;
      }
      if (!def.params) {
        ts = replace(ts, i, i, subst(def, null, addHide(tok.hide, tok.t), tok));
        continue;
      }
      // Une macro-fonction n'est appelée que si une parenthèse la suit ; sinon son nom reste.
      if (!isPunct(ts[i + 1], '(')) {
        res.push(tok);
        i++;
        continue;
      }
      const call = collect(ts, i + 1);
      if (!call) {
        say(`l'appel de ${tok.t} n'a pas sa parenthèse fermante`);
        for (let k = i; k < ts.length; k++) res.push(ts[k]);
        return res;
      }
      const args = fit(def, call.args, tok.t);
      if (!args) {
        for (let k = i; k <= call.end; k++) res.push(ts[k]);
        i = call.end + 1;
        continue;
      }
      const hs = addHide(intersect(tok.hide, ts[call.end].hide), tok.t);
      ts = replace(ts, i, call.end, subst(def, args, hs, tok));
    }
    return res;
  }

  // Les arguments d'un appel dont la parenthèse ouvrante est ts[open] : { args, end } (end : le rang de
  // la parenthèse fermante), ou null s'il n'est pas fermé. Une virgule entre parenthèses ne sépare pas.
  function collect(ts, open) {
    const args = [[]];
    let depth = 0;
    for (let k = open; k < ts.length; k++) {
      const x = ts[k];
      if (isPunct(x, '(')) {
        depth++;
        if (depth === 1) continue;
      } else if (isPunct(x, ')')) {
        depth--;
        if (depth === 0) return { args, end: k };
      } else if (isPunct(x, ',') && depth === 1) {
        args.push([]);
        continue;
      }
      args[args.length - 1].push(x);
    }
    return null;
  }

  // Les arguments rangés par paramètre : { map, va } (va : ceux de « ... », virgules comprises), ou
  // null si leur nombre ne convient pas (la faute est dite).
  function fit(def, args, name) {
    const named = def.variadic ? def.params.slice(0, -1) : def.params;
    let list = args;
    if (named.length === 0 && !def.variadic) {
      if (args.length === 1 && args[0].length === 0) list = [];
      else {
        say(`${name} n'attend pas d'argument : ${name}()`);
        return null;
      }
    }
    if (!def.variadic && list.length !== named.length) {
      say(`${name} attend ${plural(named.length, 'argument', 'arguments')}, et en reçoit ${list.length}`);
      return null;
    }
    if (def.variadic && list.length < named.length) {
      say(`${name} attend au moins ${plural(named.length, 'argument', 'arguments')}, et en reçoit ${list.length}`);
      return null;
    }
    const map = new Map();
    named.forEach((p, k) => map.set(p, list[k]));
    let va = null;
    if (def.variadic) {
      va = [];
      list.slice(named.length).forEach((a, k) => {
        if (k > 0) va.push({ t: ',', k: 'punct', sp: false, hide: EMPTY });
        for (const x of a) va.push(x);
      });
    }
    return { map, va };
  }

  // Le corps d'une macro, ses paramètres remplacés, # et ## appliqués ; chaque morceau reçoit hs.
  function subst(def, args, hs, call) {
    const items = substItems(def, def.body, args);
    const res = pasteAll(items).filter((x) => x.k !== 'placemarker').map((x) => ({ ...x, hide: union(x.hide, hs) }));
    if (res.length) res[0] = { ...res[0], sp: call.sp };
    return res;
  }

  function substItems(def, body, args) {
    const raw = (name) => (name === '__VA_ARGS__' ? args.va : args.map.get(name));
    const isParam = (x) => !!args && x?.k === 'ident' && (args.map.has(x.t) || (def.variadic && x.t === '__VA_ARGS__'));
    const memo = new Map();
    const expanded = (name) => {
      if (!memo.has(name)) memo.set(name, expandList(raw(name).map((x) => clone(x))));
      return memo.get(name);
    };
    const out = [];
    for (let k = 0; k < body.length; k++) {
      const tok = body[k];
      if (args && tok.k === 'hash' && isParam(body[k + 1])) {
        out.push({ t: stringify(raw(body[k + 1].t)), k: 'string', sp: tok.sp, hide: EMPTY });
        k++;
        continue;
      }
      if (tok.k === 'hashhash') {
        out.push(PASTE);
        continue;
      }
      if (args && def.variadic && tok.k === 'ident' && tok.t === '__VA_OPT__' && isPunct(body[k + 1], '(')) {
        // __VA_OPT__(…) : son contenu si les arguments de « ... » ne sont pas vides une fois remplacés.
        let depth = 0;
        let end = k + 1;
        for (; end < body.length; end++) {
          if (isPunct(body[end], '(')) depth++;
          else if (isPunct(body[end], ')') && --depth === 0) break;
        }
        const content = body.slice(k + 2, end);
        k = end;
        if (!expanded('__VA_ARGS__').length) {
          out.push(placemarker(tok.sp));
          continue;
        }
        const inner = pasteAll(substItems(def, content, args)).filter((x) => x.k !== 'placemarker');
        if (!inner.length) out.push(placemarker(tok.sp));
        else inner.forEach((x, n) => out.push(clone(x, n === 0 ? tok.sp : x.sp)));
        continue;
      }
      if (isParam(tok)) {
        const nearPaste = out[out.length - 1] === PASTE || body[k + 1]?.k === 'hashhash';
        const toks = nearPaste ? raw(tok.t) : expanded(tok.t);
        produced += toks.length;
        if (produced > MAX_TOKENS) throw OVERFLOW;
        if (!toks.length) out.push(placemarker(tok.sp));
        else toks.forEach((x, n) => out.push(clone(x, n === 0 ? tok.sp : x.sp)));
        continue;
      }
      out.push(clone(tok));
    }
    return out;
  }

  // ## : chaque marque colle le morceau qui la précède à celui qui la suit.
  function pasteAll(items) {
    const res = [];
    for (let k = 0; k < items.length; k++) {
      const x = items[k];
      if (x !== PASTE) {
        res.push(x);
        continue;
      }
      const left = res.pop();
      const right = items[k + 1];
      k++;
      if (!left || !right || right === PASTE) continue;   // « ## » au bord : la page le dit déjà
      res.push(paste(left, right));
    }
    return res;
  }

  function paste(a, b) {
    if (a.k === 'placemarker') return b;
    if (b.k === 'placemarker') return a;
    const text = a.t + b.t;
    const toks = ppTokens(text);
    if (toks.length !== 1 || toks[0].t !== text) {
      say(`## colle « ${a.t} » et « ${b.t} » : « ${text} » n'est pas un seul symbole du C++`);
      return { t: text, k: 'other', sp: a.sp, hide: EMPTY };
    }
    return { t: text, k: toks[0].k, sp: a.sp, hide: EMPTY };
  }
}

const PASTE = { t: '##', k: 'paste', sp: false, hide: EMPTY };
const placemarker = (sp) => ({ t: '', k: 'placemarker', sp, hide: EMPTY });

const addHide = (set, name) => new Set([...set, name]);
const union = (a, b) => (a.size === 0 ? b : b.size === 0 ? a : new Set([...a, ...b]));
const intersect = (a, b) => new Set([...a].filter((x) => b.has(x)));

// #x : l'argument en chaîne ; un blanc entre deux morceaux devient une espace, et dans une chaîne ou un
// caractère, " et \ sont échappés.
export function stringify(toks) {
  let s = '';
  let first = true;
  for (const x of toks) {
    if (x.k === 'placemarker') continue;
    if (!first && x.sp) s += ' ';
    first = false;
    s += x.k === 'string' || x.k === 'char' ? x.t.replace(/[\\"]/g, (c) => '\\' + c) : x.t;
  }
  return `"${s}"`;
}

// Le texte d'une suite de morceaux : une espace là où il y en avait une, et là où deux morceaux
// accolés se liraient autrement (+ et + ne font pas ++).
export function render(toks) {
  let s = '';
  let prev = null;
  for (const x of toks) {
    if (x.k === 'placemarker') continue;
    if (prev && (x.sp || merges(prev.t, x.t))) s += ' ';
    s += x.t;
    prev = x;
  }
  return s;
}

function merges(a, b) {
  const toks = ppTokens(a + b);
  return toks.length !== 2 || toks[0].t !== a;
}
