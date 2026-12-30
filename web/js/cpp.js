// cpp.js — le C++ découpé en morceaux (0.31), pour le colorer, le compléter et le contrôler : l'éditeur
// des macros et du nœud de code, le texte d'un nœud de code sur le diagramme, le code généré du panneau
// du bas. Pur, sans DOM : essayé sous Node (tests/editeur.test.mjs).
//
// Le découpage couvre tout le texte, morceau après morceau, si bien que le texte se reconstruit à
// l'identique en les mettant bout à bout. Un morceau : { type, text, start, end }, et open: true pour une
// chaîne, un caractère ou un commentaire que rien ne ferme. Les types :
//   space      espaces, tabulations, fins de ligne, « \ » de fin de ligne
//   comment    // jusqu'à la fin de la ligne, /* … */
//   string     "…", R"x(…)x", avec leur préfixe (u8, u, U, L) et leur suffixe ("…"s) ; <cmath> après #include
//   char       '…', avec leur préfixe
//   number     un nombre du préprocesseur : 42, 0x1F, 1'000, 2.5e-3, 1.0f, 10ms
//   directive  « # » en tête de ligne et le nom qui le suit (#define, #  include) ; seulement si
//              directives est vrai : dans le corps d'une macro, # change un paramètre en chaîne
//   hash       #        hashhash  ##
//   ident      un nom   punct     un opérateur ou une ponctuation   other  un caractère inconnu du C++

export const KEYWORDS = new Set([
  'alignas', 'alignof', 'and', 'and_eq', 'asm', 'bitand', 'bitor', 'break', 'case', 'catch', 'class', 'compl',
  'concept', 'const', 'consteval', 'constexpr', 'constinit', 'const_cast', 'continue', 'co_await', 'co_return',
  'co_yield', 'decltype', 'default', 'delete', 'do', 'dynamic_cast', 'else', 'enum', 'explicit', 'export', 'extern',
  'false', 'for', 'friend', 'goto', 'if', 'inline', 'mutable', 'namespace', 'new', 'noexcept', 'not', 'not_eq',
  'nullptr', 'operator', 'or', 'or_eq', 'private', 'protected', 'public', 'register', 'reinterpret_cast', 'requires',
  'return', 'sizeof', 'static', 'static_assert', 'static_cast', 'struct', 'switch', 'template', 'this',
  'thread_local', 'throw', 'true', 'try', 'typedef', 'typeid', 'typename', 'union', 'using', 'virtual', 'volatile',
  'while',
]);

export const TYPES = new Set([
  'auto', 'bool', 'char', 'char8_t', 'char16_t', 'char32_t', 'double', 'float', 'int', 'long', 'short', 'signed',
  'unsigned', 'void', 'wchar_t', 'size_t', 'ptrdiff_t', 'int8_t', 'int16_t', 'int32_t', 'int64_t', 'uint8_t',
  'uint16_t', 'uint32_t', 'uint64_t', 'intptr_t', 'uintptr_t',
]);

// Ce que le compilateur et Filaire définissent : une macro qu'on emploie sans l'avoir écrite.
export const PREDEFINED = new Map([
  ['FL_DEBUG', 'défini en mode Débogage'],
  ['__FILE__', 'le nom du fichier, à l\'endroit de l\'appel'],
  ['__LINE__', 'le numéro de la ligne, à l\'endroit de l\'appel'],
  ['__func__', 'le nom de la fonction où l\'on est'],
  ['__cplusplus', 'la norme du C++ : 201703L, 202002L ou 202302L'],
  ['_WIN32', 'défini sous Windows'],
  ['__linux__', 'défini sous Linux'],
  ['__APPLE__', 'défini sous macOS'],
  ['NULL', 'pointeur nul (préférez nullptr)'],
  ['EOF', 'fin de fichier, rendue par getc'],
  ['INFINITY', 'l\'infini des flottants'],
  ['NAN', 'un flottant qui n\'est pas un nombre'],
  ['M_PI', 'π, si l\'en-tête le définit (préférez une macro à vous)'],
  ['SIZE_MAX', 'le plus grand size_t'],
  ['INT_MAX', 'le plus grand int'],
  ['INT_MIN', 'le plus petit int'],
  ['RAND_MAX', 'la plus grande valeur de rand()'],
  ['EXIT_SUCCESS', 'code de sortie : réussite'],
  ['EXIT_FAILURE', 'code de sortie : échec'],
]);

// Les ponctuations, des plus longues aux plus courtes.
const PUNCT = [
  '<=>', '>>=', '<<=', '->*', '...', '::', '->', '++', '--', '<<', '>>', '<=', '>=', '==', '!=', '&&', '||', '+=', '-=',
  '*=', '/=', '%=', '&=', '|=', '^=', '.*', '{', '}', '[', ']', '(', ')', '<', '>', ';', ':', ',', '.', '?', '+', '-',
  '*', '/', '%', '^', '&', '|', '~', '!', '=',
];

const isWordStart = (c) => /[A-Za-z_\p{L}]/u.test(c || '');
const isWord = (c) => /[A-Za-z0-9_\p{L}\p{N}]/u.test(c || '');
const isDigit = (c) => c >= '0' && c <= '9';

export function tokenize(text, { directives = true } = {}) {
  const s = String(text ?? '');
  const out = [];
  let i = 0;
  let lineStart = true;   // rien que des blancs depuis le début de la ligne
  let afterInclude = false;
  const push = (type, end, extra) => {
    out.push({ type, text: s.slice(i, end), start: i, end, ...extra });
    i = end;
  };
  // Une chaîne ou un caractère qui commence à j (le guillemet) ; rend sa fin, et open si rien ne la ferme. « \ » au bout d'une
  // ligne la prolonge sur la suivante.
  const quoted = (j, q) => {
    let k = j + 1;
    while (k < s.length && s[k] !== q && s[k] !== '\n') k += s[k] !== '\\' ? 1 : s[k + 1] === '\r' && s[k + 2] === '\n' ? 3 : 2;
    if (k < s.length && s[k] === q) return { end: k + 1, open: false };
    return { end: Math.min(k, s.length), open: true };
  };
  const suffix = (k) => {
    while (k < s.length && isWord(s[k])) k++;
    return k;
  };
  while (i < s.length) {
    const c = s[i];
    // Blancs, et « \ » qui prolonge la ligne.
    if (c === ' ' || c === '\t' || c === '\n' || c === '\r' || c === '\f' || c === '\v' || (c === '\\' && (s[i + 1] === '\n' || (s[i + 1] === '\r' && s[i + 2] === '\n')))) {
      let k = i;
      while (k < s.length) {
        if (s[k] === '\\' && s[k + 1] === '\n') k += 2;
        else if (s[k] === '\\' && s[k + 1] === '\r' && s[k + 2] === '\n') k += 3;
        else if (' \t\r\f\v'.includes(s[k])) k++;
        else if (s[k] === '\n') {
          k++;
          lineStart = true;
          afterInclude = false;
        } else break;
      }
      push('space', k);
      continue;
    }
    if (c === '/' && s[i + 1] === '/') {
      let k = s.indexOf('\n', i);
      while (k > 0 && /\\\r?$/.test(s.slice(k - 2, k))) k = s.indexOf('\n', k + 1);      // « \ » au bout : la ligne suivante en est aussi
      if (k < 0) k = s.length;
      push('comment', k);
      continue;
    }
    if (c === '/' && s[i + 1] === '*') {
      const k = s.indexOf('*/', i + 2);
      if (k < 0) push('comment', s.length, { open: true });
      else push('comment', k + 2);
      continue;
    }
    const wasLineStart = lineStart;
    lineStart = false;
    // #include <…>
    if (afterInclude && c === '<') {
      const k = s.indexOf('>', i);
      const nl = s.indexOf('\n', i);
      if (k > 0 && (nl < 0 || k < nl)) {
        push('string', k + 1);
        afterInclude = false;
        continue;
      }
    }
    if (c === '#') {
      if (directives && wasLineStart) {
        let k = i + 1;
        while (k < s.length && (s[k] === ' ' || s[k] === '\t')) k++;
        const nameStart = k;
        while (k < s.length && isWord(s[k])) k++;
        afterInclude = s.slice(nameStart, k) === 'include';
        push('directive', k);
        continue;
      }
      if (s[i + 1] === '#') push('hashhash', i + 2);
      else push('hash', i + 1);
      continue;
    }
    // Préfixe d'une chaîne ou d'un caractère : u8, u, U, L, et R pour une chaîne brute.
    const pre = /^(u8|u|U|L)?(R)?(["'])/.exec(s.slice(i, i + 5));
    if (pre && !(pre[2] && pre[3] === '\'')) {
      const q = i + pre[0].length - 1;
      if (pre[2]) {
        // Chaîne brute : R"délimiteur( … )délimiteur"
        const paren = s.indexOf('(', q + 1);
        const delim = paren < 0 ? null : s.slice(q + 1, paren);
        if (delim !== null && /^[^\s()\\]{0,16}$/.test(delim)) {
          const close = s.indexOf(')' + delim + '"', paren + 1);
          if (close < 0) push('string', s.length, { open: true });
          else push('string', suffix(close + delim.length + 2));
          continue;
        }
      } else if (pre[3] === '"' || !isDigit(s[i - 1] ?? '')) {
        const r = quoted(q, pre[3]);
        push(pre[3] === '"' ? 'string' : 'char', r.open ? r.end : suffix(r.end), r.open ? { open: true } : undefined);
        continue;
      }
    }
    // Un nombre : chiffre, ou point suivi d'un chiffre ; puis chiffres, lettres, points, ' entre
    // chiffres, et signe après un exposant.
    if (isDigit(c) || (c === '.' && isDigit(s[i + 1]))) {
      let k = i + 1;
      while (k < s.length) {
        const d = s[k];
        if ((d === '+' || d === '-') && /[eEpP]/.test(s[k - 1])) k++;
        else if (d === '\'' && isWord(s[k + 1])) k += 2;
        else if (isWord(d) || d === '.') k++;
        else break;
      }
      push('number', k);
      continue;
    }
    if (isWordStart(c)) {
      let k = i + 1;
      while (k < s.length && isWord(s[k])) k++;
      push('ident', k);
      continue;
    }
    const p = PUNCT.find((x) => s.startsWith(x, i));
    if (p) {
      push('punct', i + p.length);
      continue;
    }
    // Un caractère que le C++ ne connaît pas (@, $, `) ; une paire de substitution reste entière.
    const cp = s.codePointAt(i);
    push('other', i + (cp > 0xffff ? 2 : 1));
  }
  return out;
}

// L'indice du premier morceau qui finit après une place ; et du premier qui commence à une place, ou après (dichotomie).
const firstPast = (tokens, still) => {
  let a = 0;
  let b = tokens.length;
  while (a < b) {
    const m = (a + b) >> 1;
    if (still(tokens[m])) a = m + 1;
    else b = m;
  }
  return a;
};
export const tokenAfter = (tokens, at) => firstPast(tokens, (t) => t.end <= at);
export const tokenFrom = (tokens, at) => firstPast(tokens, (t) => t.start < at);

// Le commentaire, la chaîne ou le caractère où est la place at ; null : dans du code. Au bout d'un « // », ou d'un texte que rien
// ne ferme, on y est encore.
export function textAt(tokens, at) {
  const k = tokenAfter(tokens, at);
  const t = tokens[k];
  const said = (x) => ['comment', 'string', 'char'].includes(x?.type);
  if (t && t.start < at) return said(t) ? t : null;
  const before = tokens[k - 1];
  return before && before.end === at && said(before) && (before.open || before.text.startsWith('//')) ? before : null;
}

// Les morceaux qui comptent : sans blancs ni commentaires.
export const significant = (tokens) => tokens.filter((t) => t.type !== 'space' && t.type !== 'comment');

// Une fin de ligne que rien ne prolonge : elle finit une directive.
export const endsLine = (space) => /(^|[^\\\r])\r?\n/.test(space);

// Les morceaux d'un fichier entier qui se lisent d'un trait : sans les lignes des directives, sans les branches « #else » d'un
// #if, sans ce qu'écarte « #if 0 ». Leurs parenthèses se répondent, même si chaque système a la sienne.
export function mainBranch(tokens) {
  const out = [];
  const branches = [];    // les #if ouverts : vrai si la branche où l'on est ne compte pas
  let directive = null;   // celle dont on lit la ligne : [son nom, la suite]
  const follow = ([word, rest]) => {
    if (/^if/.test(word)) branches.push(word === 'if' && /^(0|false)$/.test(rest));
    else if (word === 'endif') branches.pop();
    else if (/^el/.test(word) && branches.length) branches[branches.length - 1] = branches[branches.length - 1] !== true;
  };
  for (const t of tokens) {
    if (t.type === 'space') {
      if (directive && endsLine(t.text)) {
        follow(directive);
        directive = null;
      }
    } else if (t.type === 'directive') {
      directive = [t.text.replace(/^#\s*/, ''), ''];
      continue;
    } else if (directive && !(t.open && t.type === 'comment')) {
      if (t.type !== 'comment') directive[1] += t.text;
      continue;
    }
    if (!branches.includes(true) || (t.open && t.type === 'comment')) out.push(t);
  }
  return out;
}

// La classe de coloration de chaque morceau. ctx : params (Set des paramètres d'une macro), variadic,
// pins (Set des noms des broches d'un nœud de code), macros (Set des macros connues), vi (colorer
// les fonctions vi_… du code généré).
export function classify(tokens, ctx = {}) {
  const sig = [];
  return tokens.map((t) => {
    let cls = '';
    switch (t.type) {
      case 'comment': cls = 'tk-comment'; break;
      case 'string': case 'char': cls = 'tk-string'; break;
      case 'number': cls = 'tk-number'; break;
      case 'directive': cls = 'tk-pre'; break;
      case 'hash': case 'hashhash': cls = 'tk-pp'; break;
      case 'other': cls = 'tk-bad'; break;
      case 'ident': {
        const prev = sig[sig.length - 1];
        const member = prev && prev.type === 'punct' && (prev.text === '.' || prev.text === '->');
        const scoped = prev && prev.type === 'punct' && prev.text === '::';
        if (!member && !scoped && ctx.params?.has(t.text)) cls = 'tk-param';
        else if (!member && ctx.variadic && (t.text === '__VA_ARGS__' || t.text === '__VA_OPT__')) cls = 'tk-param';
        else if (!member && !scoped && ctx.pins?.has(t.text)) cls = 'tk-pin';
        else if (!member && !scoped && (ctx.macros?.has(t.text) || PREDEFINED.has(t.text))) cls = 'tk-macro';
        else if (KEYWORDS.has(t.text)) cls = 'tk-keyword';
        else if (TYPES.has(t.text)) cls = 'tk-type';
        else if (scoped && sig[sig.length - 2]?.text === 'std') cls = 'tk-std';
        else if (t.text === 'std' || t.text === 'flrt') cls = 'tk-ns';
        else if (ctx.vi && t.text.startsWith('vi_')) cls = 'tk-vi';
        break;
      }
      default: break;
    }
    if (t.type !== 'space' && t.type !== 'comment') sig.push(t);
    return cls;
  });
}

// Le texte en lignes de morceaux colorés, pour un dessin ligne à ligne (le nœud de code du diagramme) :
// [[{ text, cls }]], un morceau qui passe d'une ligne à l'autre (un commentaire /* … */) coupé à chaque fin de ligne.
export function coloredLines(text, ctx = {}, options = {}) {
  const tokens = tokenize(text, options);
  const classes = classify(tokens, ctx);
  const lines = [[]];
  tokens.forEach((t, k) => {
    const parts = t.text.split('\n');
    parts.forEach((part, j) => {
      if (j > 0) lines.push([]);
      if (part) lines[lines.length - 1].push({ text: part.replace(/\r$/, ''), cls: classes[k] });
    });
  });
  return lines;
}

// Les paires de parenthèses, crochets et accolades : pour chaque ouvrante ou fermante (son rang dans
// tokens), le rang de sa paire, ou -1 si elle n'en a pas. Les < > n'en sont pas : ce sont aussi des
// opérateurs.
export function bracketPairs(tokens) {
  const close = { ')': '(', ']': '[', '}': '{' };
  const pair = new Map();
  const stack = [];   // les ouvrantes en attente de leur fermante
  tokens.forEach((t, k) => {
    if (t.type !== 'punct') return;
    if (t.text === '(' || t.text === '[' || t.text === '{') {
      stack.push(k);
      return;
    }
    if (!close[t.text]) return;
    // Son ouvrante : la plus proche de la même sorte ; celles qui se sont ouvertes après elle ne se
    // ferment jamais.
    let j = stack.length - 1;
    while (j >= 0 && tokens[stack[j]].text !== close[t.text]) j--;
    if (j < 0) {
      pair.set(k, -1);
      return;
    }
    for (const lost of stack.splice(j + 1)) pair.set(lost, -1);
    const opener = stack.pop();
    pair.set(opener, k);
    pair.set(k, opener);
  });
  for (const lost of stack) pair.set(lost, -1);
  return pair;
}
