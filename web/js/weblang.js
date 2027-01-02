// weblang.js — ce que l'éditeur de code (editor.js) sait du CSS, du JavaScript et du HTML : la feuille de style, le script
// et la page d'une vue web, que l'on écrit dans l'onglet « IHM » (designer.js).
//
// Pour chacun des trois, webLanguage(nom) rend :
//   tokens(texte)            le texte en morceaux, { type, text, start, end, cls }, qui le couvrent en entier ; « cls » est la
//                            classe de sa couleur — celles du C++ (style.css, « tk-… »), pour que les deux thèmes les aient ;
//   problems(texte, ctx)     ce qui ne se ferme pas (un commentaire, une chaîne, une accolade) et, dans un script, ce que
//                            « filaire » n'a pas : [{ from, to, severity, message }], comme macrocheck.js ;
//   word(texte, place)       le nom que l'on écrit à cette place, et ce qu'il peut être : { word, from, to, scoped, what } ;
//   candidates(ctx, w)       ce que la complétion propose pour ce nom ;
//   call(texte, place)       la fonction de « filaire » dont le curseur est entre les parenthèses : { name, params, what, arg }.
// ctx, ce que le texte peut nommer : { elements: [{ id, what }], variables: [{ name, id, what, role }], properties: [nom],
// theme: [{ name, what }], screens: [{ id, what }], windows: [{ id, what }] } — les éléments de la vue, les variables qu'elle
// lie, les propriétés que le navigateur connaît, les couleurs du thème, ses écrans, ses autres fenêtres.
//
// Ce n'est pas un analyseur : il colore, il propose et il prévient ; le navigateur reste seul juge de ce qu'il lit. Une
// feuille de style ou une page que le navigateur redresse de lui-même ne reçoit donc que des avertissements ; un script
// qui ne se ferme pas, lui, ne s'exécute pas du tout : c'est une faute.
//
// Pur, sans DOM : essayé sous Node (tests/editeur.test.mjs).

import { significant, bracketPairs } from './cpp.js';
import { closest } from './macrocheck.js';

// Ce que « filaire » offre à la page d'une vue (filaire.js, qui fait foi : tests/editeur.test.mjs les compare) :
// [nom, ses paramètres (rien : ce n'est pas une fonction), ce que c'est, ce que nomme son premier paramètre (« screen », un
// écran ; « window », une autre fenêtre ; sinon une variable)].
export const FILAIRE = [
  ['ready', null, 'Une promesse, tenue quand le programme a donné ses premières valeurs.'],
  ['finished', null, 'Une promesse, tenue quand le diagramme a fini : { code, error }.'],
  ['variables', null, 'Les variables que la vue lie : [{ name, id, control, type }] ; « control » est vrai pour une commande.'],
  ['project', null, 'Le nom du projet.'],
  ['window', null, 'La fenêtre où est la page : { name, title, width, height } ; « name » est vide dans celle du programme.'],
  ['screens', null, 'Les écrans de la vue, dans l\'ordre : [{ name, title }] ; vide si elle n\'en a qu\'un.'],
  ['screen', null, 'Le nom de l\'écran montré ; « filaire-screen », sur document, dit chaque changement.'],
  ['showScreen', ['name'], 'Montre un écran de la vue, comme un clic sur son onglet ; refuse un nom qu\'elle n\'a pas, ou quand c\'est le diagramme qui choisit l\'écran.', 'screen'],
  ['windows', null, 'Les autres fenêtres de la vue : [{ name, title, open }] ; « filaire-window », sur document, dit chaque changement.'],
  ['open', ['name'], 'Ouvre une fenêtre de la vue, ou l\'amène au premier plan ; refuse un nom qu\'elle n\'a pas.', 'window'],
  ['close', ['name'], 'Ferme une fenêtre de la vue, et celles qui en dépendent ; sans nom, celle où est le script.', 'window'],
  ['get', ['name'], 'La dernière valeur connue de la variable ; undefined avant « ready ».'],
  ['listen', ['name', 'f'], 'Appelle f(valeur, nom) à chaque changement, et d\'abord avec la valeur connue ; rend de quoi arrêter l\'écoute.'],
  ['set', ['name', 'value'], 'Règle une commande ; une promesse, rompue si le programme refuse la valeur.'],
  ['press', ['name'], 'Un bouton armé : vrai, puis faux dès que le diagramme l\'a lu.'],
  ['hold', ['name'], 'Un bouton tenu : vrai tant qu\'on le tient ; « release » le rend.'],
  ['release', ['name'], 'Relâche un bouton tenu : faux une fois lu.'],
  ['follow', ['name', 'f', '{ points }'], 'Appelle f(valeur, instant, rang) pour chaque écriture d\'un nombre, sans en perdre : de quoi tracer une courbe.'],
  ['image', ['name', 'k'], 'Les pixels d\'une image, k fois plus petite : une promesse d\'un ImageData, pour un <canvas> ; de null si elle est vide.'],
];
// Leurs noms jusqu'au 31 décembre 2026, en français : « filaire » les garde, et un script écrit avec eux est juste. L'éditeur les
// comprend, et ne propose que les nouveaux.
export const BEFORE = {
  pret: 'ready', fini: 'finished', projet: 'project', fenetre: 'window', ecrans: 'screens', ecran: 'screen', afficher: 'showScreen', fenetres: 'windows',
  ouvrir: 'open', fermer: 'close', lire: 'get', ecouter: 'listen', ecrire: 'set', appuyer: 'press', tenir: 'hold', relacher: 'release', suivre: 'follow',
};
const FILAIRE_NAMES = new Map(FILAIRE.map((f) => [f[0], f]));
for (const [old, name] of Object.entries(BEFORE)) FILAIRE_NAMES.set(old, [old, ...FILAIRE_NAMES.get(name).slice(1)]);
// Ce qu'un tel paramètre peut nommer, dans la vue que dit ctx : { list, bad (ce qu'on dit d'un autre nom) } ; list : rien, on ne
// sait pas.
const namesOf = (ctx, what) => {
  if (what === 'screen') return { list: ctx.screens, bad: 'la vue n\'a pas d\'écran' };
  if (what === 'window') return { list: ctx.windows, bad: 'la vue n\'a pas de fenêtre' };
  return { list: ctx.variables, bad: 'la vue ne lie pas de variable' };
};

const isSpace = (c) => c === ' ' || c === '\t' || c === '\n' || c === '\r' || c === '\f' || c === '\v';
const isDigit = (c) => c >= '0' && c <= '9';

// Une chaîne entre guillemets, depuis son guillemet : sa fin, et open si rien ne la ferme avant la fin de la ligne.
function quoted(s, from, q) {
  let k = from + 1;
  while (k < s.length) {
    if (s[k] === '\\') k += 2;
    else if (s[k] === q) return { end: k + 1, open: false };
    else if (s[k] === '\n') return { end: k, open: true };
    else k++;
  }
  return { end: s.length, open: true };
}

// Les parenthèses, crochets et accolades qui n'ont pas leur paire.
function unbalanced(tokens, severity, out) {
  const sig = significant(tokens);
  const twin = { '(': ')', '[': ']', '{': '}', ')': '(', ']': '[', '}': '{' };
  for (const [k, other] of bracketPairs(sig)) {
    if (other >= 0) continue;
    const t = sig[k];
    out.push({
      from: t.start, to: t.end, severity,
      message: '([{'.includes(t.text) ? `« ${t.text} » sans sa « ${twin[t.text]} »` : `« ${t.text} » sans sa « ${twin[t.text]} » qui l'ouvre`,
    });
  }
}

// ------------------------------------------------------------------------------------------------------------------
// CSS
// ------------------------------------------------------------------------------------------------------------------

const isNameStart = (c) => /[A-Za-z_\u00a0-\uffff]/.test(c || '');
const isName = (c) => /[-\w\u00a0-\uffff]/.test(c || '');
const CSS_NUMBER = /[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?/y;

// Un nom ou une chaîne, ses échappements défaits : « u\72l » est « url », « \"" » un guillemet, une fin de ligne
// échappée rien.
const cssPlain = (s) => s.replace(/\\(?:([0-9a-fA-F]{1,6})[ \t\n\r\f]?|\n|([^\n]))/g,
  (m, hex, ch) => (hex ? String.fromCodePoint(Math.min(parseInt(hex, 16), 0x10ffff) || 0xfffd) : ch || ''));

// La fin d'un nom. Un caractère échappé en fait partie : celui qui suit la barre, ou son numéro — six chiffres au plus,
// et le blanc qui les termine (« u\72 l » est « url »).
const CSS_ESCAPE = /[0-9a-fA-F]{1,6}[ \t\n\r\f]?/y;

function nameEnd(s, k) {
  while (k < s.length) {
    if (s[k] === '\\' && k + 1 < s.length && s[k + 1] !== '\n') {
      CSS_ESCAPE.lastIndex = k + 1;
      k += 1 + (CSS_ESCAPE.exec(s)?.[0].length || 1);
    } else if (isName(s[k])) k++;
    else break;
  }
  return k;
}

function cssLex(s) {
  const out = [];
  let i = 0;
  const push = (type, end, extra) => {
    const t = { type, text: s.slice(i, end), start: i, end, cls: '', ...extra };
    out.push(t);
    i = end;
    return t;
  };
  const startsName = (k) => isNameStart(s[k]) || (s[k] === '\\' && k + 1 < s.length && s[k + 1] !== '\n');
  while (i < s.length) {
    const c = s[i];
    if (isSpace(c)) {
      let k = i + 1;
      while (k < s.length && isSpace(s[k])) k++;
      push('space', k);
      continue;
    }
    if (c === '/' && s[i + 1] === '*') {
      const k = s.indexOf('*/', i + 2);
      if (k < 0) push('comment', s.length, { open: true });
      else push('comment', k + 2);
      continue;
    }
    if (c === '"' || c === '\'') {
      const r = quoted(s, i, c);
      push('string', r.end, r.open ? { open: true } : undefined);
      continue;
    }
    if (c === '@' && (startsName(i + 1) || s[i + 1] === '-')) {
      push('at', nameEnd(s, i + 1));
      continue;
    }
    if (c === '#' && (isName(s[i + 1]) || startsName(i + 1))) {
      push('hash', nameEnd(s, i + 1));
      continue;
    }
    if (c === '.' && (startsName(i + 1) || (s[i + 1] === '-' && (startsName(i + 2) || s[i + 2] === '-')))) {
      push('class', nameEnd(s, i + 1));
      continue;
    }
    // Un nombre et son unité ; un signe en fait partie s'il ne suit pas une valeur (« 2n+1 », « a - b »).
    const digits = isDigit(c) || (c === '.' && isDigit(s[i + 1]));
    const last = out[out.length - 1];
    const signed = (c === '+' || c === '-') && (isDigit(s[i + 1]) || (s[i + 1] === '.' && isDigit(s[i + 2])))
      && !(last && (['number', 'ident', 'hash', 'class'].includes(last.type) || last.text === ')' || last.text === ']'));
    if (digits || signed) {
      CSS_NUMBER.lastIndex = i;
      let k = i + CSS_NUMBER.exec(s)[0].length;
      if (s[k] === '%') k++;
      else if (startsName(k)) k = nameEnd(s, k);
      push('number', k);
      continue;
    }
    if (startsName(i) || (c === '-' && (startsName(i + 1) || s[i + 1] === '-'))) {
      const t = push('ident', nameEnd(s, i + 1));
      // url( … ) sans guillemets : tout ce qu'elle entoure est une adresse, jusqu'à sa parenthèse — une parenthèse
      // échappée n'en est pas une.
      if (s[i] === '(' && cssPlain(t.text).toLowerCase() === 'url') {
        push('punct', i + 1);
        let k = i;
        while (k < s.length && isSpace(s[k]) && s[k] !== '\n') k++;
        if (k < s.length && s[k] !== '"' && s[k] !== '\'' && s[k] !== ')') {
          while (k < s.length && s[k] !== ')' && s[k] !== '\n') k += s[k] === '\\' && k + 1 < s.length && s[k + 1] !== '\n' ? 2 : 1;
          push('string', k);
        }
      }
      continue;
    }
    if ('{}()[]:;,>+~*=|^$!/.&%<'.includes(c)) {
      push('punct', i + 1);
      continue;
    }
    const cp = s.codePointAt(i);
    push('other', i + (cp > 0xffff ? 2 : 1));
  }
  return out;
}

// Les couleurs, et le rôle de chaque morceau (« role ») : un sélecteur, le début d'une règle « @ », une propriété, une
// valeur. Dans un bloc, ce qui rencontre une « { » avant son « ; » est une règle imbriquée ; le reste, une déclaration.
function cssPaint(toks) {
  const n = toks.length;
  const next = (k) => {
    for (let j = k + 1; j < n; j++) if (toks[j].type !== 'space' && toks[j].type !== 'comment') return toks[j];
    return null;
  };
  const common = (t, role) => {
    t.role = role;
    if (t.type === 'comment') t.cls = 'tk-comment';
    else if (t.type === 'string') t.cls = 'tk-string';
    else return false;
    return true;
  };
  // Une valeur, ou ce qui suit le nom d'une règle « @ » (media : entre parenthèses, « largeur: » est une propriété).
  const value = (a, b, role) => {
    let nest = 0;
    for (let k = a; k < b; k++) {
      const t = toks[k];
      if (common(t, role)) continue;
      if (t.type === 'number' || t.type === 'hash') t.cls = 'tk-number';
      else if (t.type === 'punct' && t.text === '(') nest++;
      else if (t.type === 'punct' && t.text === ')') nest = Math.max(0, nest - 1);
      else if (t.type === 'punct' && t.text === '!' && next(k)?.text.toLowerCase() === 'important') t.cls = 'tk-pp';
      else if (t.type === 'ident') {
        const after = toks[k + 1];
        if (t.text.startsWith('--')) t.cls = 'tk-param';
        else if (after?.type === 'punct' && after.text === '(') t.cls = 'tk-pre';
        else if (t.text.toLowerCase() === 'important' && k > a && toks.slice(a, k).reverse().find((x) => x.type !== 'space' && x.type !== 'comment')?.text === '!') t.cls = 'tk-pp';
        else if (role === 'at' && nest && next(k)?.text === ':') t.cls = 'tk-type';
      }
    }
  };
  const selector = (a, b) => {
    let pseudo = false;
    let square = 0;
    for (let k = a; k < b; k++) {
      const t = toks[k];
      if (common(t, 'selector') || t.type === 'space') continue;
      if (t.type === 'hash') t.cls = 'tk-macro';
      else if (t.type === 'class') t.cls = 'tk-type';
      else if (t.type === 'number') t.cls = 'tk-number';
      else if (t.type === 'ident') t.cls = pseudo ? 'tk-param' : square ? '' : 'tk-keyword';
      else if (t.type === 'punct' && t.text === '[') square++;
      else if (t.type === 'punct' && t.text === ']') square = Math.max(0, square - 1);
      pseudo = t.type === 'punct' && t.text === ':';
    }
  };
  let depth = 0;
  let k = 0;
  while (k < n) {
    let end = k;
    let rule = false;
    for (; end < n; end++) {
      const t = toks[end];
      if (t.type !== 'punct') continue;
      if (t.text === '{') rule = true;
      if (t.text === '{' || t.text === ';' || t.text === '}') break;
    }
    let first = k;
    while (first < end && (toks[first].type === 'space' || toks[first].type === 'comment')) first++;
    for (let j = k; j < first; j++) common(toks[j], depth ? 'value' : 'selector');
    if (first < end && toks[first].type === 'at') {
      toks[first].cls = 'tk-keyword';
      toks[first].role = 'at';
      value(first + 1, end, 'at');
    } else if (rule || depth === 0) {
      selector(first, end);
    } else if (first < end) {
      // Une déclaration : sa propriété, « : », sa valeur.
      const colon = toks.findIndex((t, j) => j > first && j < end && t.type === 'punct' && t.text === ':');
      const p = toks[first];
      common(p, 'property');
      if (p.type === 'ident') p.cls = p.text.startsWith('--') ? 'tk-param' : 'tk-type';
      const stop = colon < 0 ? end : colon;
      for (let j = first + 1; j < stop; j++) common(toks[j], 'property');
      if (colon >= 0) {
        toks[colon].role = 'value';
        value(colon + 1, end, 'value');
      }
    }
    if (end < n) {
      toks[end].role = toks[end].text === '{' || depth === 0 ? 'selector' : 'value';
      if (toks[end].text === '{') depth++;
      else if (toks[end].text === '}') depth = Math.max(0, depth - 1);
    }
    k = end + 1;
  }
  return toks;
}

function cssProblems(toks) {
  const out = [];
  for (const t of toks) {
    if (t.open && t.type === 'comment') out.push({ from: t.start, to: t.start + 2, severity: 'warning', message: 'commentaire /* sans sa fin */ : la suite de la feuille n\'est pas lue' });
    else if (t.open && t.type === 'string') out.push({ from: t.start, to: Math.max(t.end, t.start + 1), severity: 'warning', message: 'chaîne sans son guillemet fermant' });
  }
  unbalanced(toks, 'warning', out);
  return out;
}

// Ce que dit une chaîne, ou une adresse écrite sans guillemets : son texte, ses échappements défaits.
const cssSaid = (t) => (t.text[0] === '"' || t.text[0] === '\'' ? cssPlain(t.text.slice(1, t.open ? undefined : -1)) : cssPlain(t.text).trim());

// Vrai si ce texte de CSS — la valeur d'une déclaration, une règle — chargerait une adresse que local(adresse) ne tient
// pas pour sienne. Une adresse : ce qu'entoure « url( » ou « src( » ; et une chaîne dans une fonction d'image
// (« image-set("a.png" 1x) »), sauf le type qu'elle annonce (« type("image/png") »). Ce qui ne se lit pas ici — une
// variable là où une adresse est attendue — compte pour une adresse d'ailleurs. Les noms sont lus leurs échappements
// défaits : « u\72l( » est « url( ».
const IMAGE_FUNCTIONS = new Set(['image-set', '-webkit-image-set', 'image', 'cross-fade', '-webkit-cross-fade']);
const DEFERRED = new Set(['var', 'env', 'attr']);

export function cssLoads(text, local) {
  const toks = cssLex(String(text)).filter((t) => t.type !== 'space' && t.type !== 'comment');
  const open = [];   // les fonctions et les parenthèses ouvertes
  const address = () => open[open.length - 1] === 'url' || open[open.length - 1] === 'src';
  const image = () => open.some((f) => IMAGE_FUNCTIONS.has(f));
  for (let k = 0; k < toks.length; k++) {
    const t = toks[k];
    const next = toks[k + 1];
    if (t.type === 'ident' && next?.type === 'punct' && next.text === '(' && next.start === t.end) {
      const name = cssPlain(t.text).toLowerCase();
      if (DEFERRED.has(name) && (address() || image())) return true;
      open.push(name);
      k++;
    } else if (t.type === 'punct' && t.text === '(') {
      open.push('(');
    } else if (t.type === 'punct' && t.text === ')') {
      open.pop();
    } else if (t.type === 'string' && (address() || (image() && open[open.length - 1] !== 'type')) && !local(cssSaid(t))) {
      return true;
    }
  }
  return false;
}

// Une feuille de style, pour un autre lieu que sa page (le canevas de l'onglet « IHM ») : chaque adresse « url(…) »
// y devient ce qu'en dit resolve(adresse) — rien : elle ne mène nulle part —, et les règles « @import », qui chargeraient
// d'autres feuilles, en sont retirées.
export function cssRehomed(text, resolve) {
  const toks = LANGUAGES.css.tokens(text);
  let out = '';
  for (let k = 0; k < toks.length; k++) {
    const t = toks[k];
    if (t.type === 'at' && t.text.toLowerCase() === '@import') {
      while (k < toks.length && !(toks[k].type === 'punct' && (toks[k].text === ';' || toks[k].text === '{' || toks[k].text === '}'))) k++;
      if (toks[k]?.text !== ';') k--;
      continue;
    }
    // L'adresse d'une « url( » : une chaîne, des blancs avant elle peut-être, juste après la parenthèse.
    let b = k - 1;
    while (b > 0 && (toks[b].type === 'space' || toks[b].type === 'comment')) b--;
    const open = toks[b];
    const name = toks[b - 1];
    if (t.type === 'string' && open?.type === 'punct' && open.text === '(' && name?.type === 'ident' && name.end === open.start && cssPlain(name.text).toLowerCase() === 'url') {
      const said = cssSaid(t);
      const to = resolve(said) || 'about:invalid';
      out += '"' + String(to).replace(/["\\\n]/g, (c) => (c === '\n' ? '\\a ' : '\\' + c)) + '"';
      continue;
    }
    out += t.text;
  }
  return out;
}

// ------------------------------------------------------------------------------------------------------------------
// JavaScript
// ------------------------------------------------------------------------------------------------------------------

const JS_KEYWORDS = new Set([
  'async', 'await', 'break', 'case', 'catch', 'class', 'const', 'continue', 'debugger', 'default', 'delete', 'do', 'else', 'export', 'extends', 'false', 'finally',
  'for', 'function', 'if', 'import', 'in', 'instanceof', 'let', 'new', 'null', 'of', 'return', 'static', 'super', 'switch', 'this', 'throw', 'true', 'try',
  'typeof', 'undefined', 'var', 'void', 'while', 'with', 'yield',
]);
const JS_GLOBALS = new Set([
  'Array', 'BigInt', 'Boolean', 'Date', 'Error', 'Infinity', 'Intl', 'JSON', 'Map', 'Math', 'NaN', 'Number', 'Object', 'Promise', 'RegExp', 'Set', 'String', 'Symbol',
  'clearInterval', 'clearTimeout', 'console', 'document', 'globalThis', 'isFinite', 'isNaN', 'location', 'navigator', 'parseFloat', 'parseInt', 'queueMicrotask',
  'requestAnimationFrame', 'setInterval', 'setTimeout', 'window',
]);
// Après eux, « / » ouvre une expression régulière ; après un autre nom, c'est une division.
const REGEX_AFTER = new Set(['return', 'typeof', 'instanceof', 'in', 'of', 'new', 'delete', 'void', 'throw', 'case', 'do', 'else', 'yield', 'await']);
const JS_PUNCT = [
  '>>>=', '...', '===', '!==', '**=', '<<=', '>>=', '>>>', '&&=', '||=', '??=', '=>', '==', '!=', '<=', '>=', '&&', '||', '??', '?.', '++', '--', '+=', '-=', '*=', '/=',
  '%=', '&=', '|=', '^=', '<<', '>>', '**', '{', '}', '(', ')', '[', ']', ';', ',', '<', '>', '+', '-', '*', '/', '%', '&', '|', '^', '!', '~', '?', ':', '=', '.',
];
const JS_NUMBER = /(?:0[xX][\da-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)(?:[eE][+-]?\d[\d_]*)?)n?/y;
const isJsWordStart = (c) => /[A-Za-z_$\p{L}]/u.test(c || '');
const isJsWord = (c) => /[\w$\p{L}\p{N}]/u.test(c || '');

function jsLex(s) {
  const out = [];
  let i = 0;
  let last = null;      // le dernier morceau qui compte : il dit si « / » divise ou ouvre une expression régulière
  let depth = 0;        // les accolades ouvertes
  const holes = [];     // pour chaque « ${ » d'un gabarit, la profondeur à laquelle sa « } » le ferme
  const push = (type, end, extra) => {
    const t = { type, text: s.slice(i, end), start: i, end, cls: '', ...extra };
    out.push(t);
    i = end;
    if (type !== 'space' && type !== 'comment') last = t;
    return t;
  };
  // Un morceau de gabarit ` … `, depuis la place from : jusqu'à son accent fermant, ou jusqu'au « $ » d'un « ${ », dont
  // l'accolade est un morceau à part (elle a sa paire, comme les autres).
  const template = (from) => {
    let k = from;
    while (k < s.length) {
      if (s[k] === '\\') k += 2;
      else if (s[k] === '`') {
        push('string', k + 1);
        return;
      } else if (s[k] === '$' && s[k + 1] === '{') {
        push('string', k + 1);
        push('punct', i + 1);
        holes.push(depth);
        depth++;
        return;
      } else k++;
    }
    push('string', s.length, { open: true });
  };
  const regexEnd = () => {
    let k = i + 1;
    let set = false;
    while (k < s.length && s[k] !== '\n') {
      if (s[k] === '\\') {
        k += 2;
        continue;
      }
      if (s[k] === '[') set = true;
      else if (s[k] === ']') set = false;
      else if (s[k] === '/' && !set) {
        k++;
        while (k < s.length && /[a-z]/i.test(s[k])) k++;
        return k;
      }
      k++;
    }
    return -1;
  };
  while (i < s.length) {
    const c = s[i];
    if (isSpace(c)) {
      let k = i + 1;
      while (k < s.length && isSpace(s[k])) k++;
      push('space', k);
      continue;
    }
    if (c === '/' && s[i + 1] === '/') {
      let k = s.indexOf('\n', i);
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
    if (c === '"' || c === '\'') {
      const r = quoted(s, i, c);
      push('string', r.end, r.open ? { open: true } : undefined);
      continue;
    }
    if (c === '`') {
      template(i + 1);
      continue;
    }
    if (isDigit(c) || (c === '.' && isDigit(s[i + 1]))) {
      JS_NUMBER.lastIndex = i;
      push('number', i + JS_NUMBER.exec(s)[0].length);
      continue;
    }
    if (isJsWordStart(c) || (c === '#' && isJsWordStart(s[i + 1]))) {
      let k = i + 1;
      while (k < s.length && isJsWord(s[k])) k++;
      push('ident', k);
      continue;
    }
    if (c === '/') {
      const may = !last || (last.type === 'punct' ? ![')', ']', '++', '--'].includes(last.text) : last.type === 'ident' && REGEX_AFTER.has(last.text));
      const end = may ? regexEnd() : -1;
      if (end > 0) {
        push('regex', end);
        continue;
      }
    }
    if (c === '{') {
      push('punct', i + 1);
      depth++;
      continue;
    }
    if (c === '}') {
      push('punct', i + 1);
      depth = Math.max(0, depth - 1);
      // La « } » d'un « ${ » : le gabarit reprend.
      if (holes.length && holes[holes.length - 1] === depth) {
        holes.pop();
        template(i);
      }
      continue;
    }
    const p = JS_PUNCT.find((x) => s.startsWith(x, i));
    if (p) {
      push('punct', i + p.length);
      continue;
    }
    const cp = s.codePointAt(i);
    push('other', i + (cp > 0xffff ? 2 : 1));
  }
  return out;
}

function jsPaint(toks) {
  const sig = significant(toks);
  for (const t of toks) if (t.type === 'comment') t.cls = 'tk-comment';
  sig.forEach((t, k) => {
    const prev = sig[k - 1];
    const next = sig[k + 1];
    if (t.type === 'string') t.cls = 'tk-string';
    else if (t.type === 'regex') t.cls = 'tk-pre';
    else if (t.type === 'number') t.cls = 'tk-number';
    else if (t.type === 'other') t.cls = 'tk-bad';
    else if (t.type === 'ident') {
      const member = prev?.type === 'punct' && (prev.text === '.' || prev.text === '?.');
      const key = next?.text === ':' && next.type === 'punct' && prev?.type === 'punct' && (prev.text === '{' || prev.text === ',');
      if (member || key) return;   // une propriété : « x.default », « { class: … } »
      if (t.text === 'filaire') t.cls = 'tk-macro';
      else if (JS_KEYWORDS.has(t.text)) t.cls = 'tk-keyword';
      else if (JS_GLOBALS.has(t.text)) t.cls = 'tk-type';
    }
  });
  return toks;
}

// Le texte d'une chaîne simple, sans ses guillemets ; rien si elle n'en est pas une (un gabarit, une chaîne ouverte).
function plainString(t) {
  if (!t || t.type !== 'string' || t.open || !/^(['"])[^\\]*\1$/s.test(t.text)) return null;
  return t.text.slice(1, -1);
}

function jsProblems(toks, ctx = {}) {
  const out = [];
  for (const t of toks) {
    if (t.open && t.type === 'comment') out.push({ from: t.start, to: t.start + 2, severity: 'error', message: 'commentaire /* sans sa fin */' });
    else if (t.open && t.type === 'string') {
      out.push({ from: t.start, to: Math.max(t.end, t.start + 1), severity: 'error', message: t.text[0] === '"' || t.text[0] === '\'' ? 'chaîne sans son guillemet fermant' : 'gabarit sans son accent grave fermant' });
    }
  }
  unbalanced(toks, 'error', out);
  // Ce que « filaire » n'a pas ; une variable que la vue ne lie pas, un écran, une fenêtre qu'elle n'a pas.
  const sig = significant(toks);
  sig.forEach((t, k) => {
    if (t.type !== 'ident' || t.text !== 'filaire' || sig[k + 1]?.text !== '.' || sig[k + 2]?.type !== 'ident') return;
    if (sig[k - 1]?.type === 'punct' && (sig[k - 1].text === '.' || sig[k - 1].text === '?.')) return;
    const member = sig[k + 2];
    const api = FILAIRE_NAMES.get(member.text);
    if (!api) {
      const like = closest(member.text, [...FILAIRE_NAMES.keys()]);
      const near = Object.hasOwn(BEFORE, like) ? BEFORE[like] : like;
      out.push({ from: member.start, to: member.end, severity: 'warning', message: `filaire.${member.text} n'existe pas` + (near ? ` : vouliez-vous dire filaire.${near} ?` : '') });
      return;
    }
    const { list, bad } = namesOf(ctx, api[3]);
    if (!api[1] || !Array.isArray(list) || sig[k + 3]?.text !== '(') return;
    const name = plainString(sig[k + 4]);
    if (name === null || list.some((v) => v.name === name || v.id === name)) return;
    out.push({ from: sig[k + 4].start, to: sig[k + 4].end, severity: 'warning', message: `${bad} « ${name} »` });
  });
  return out;
}

// ------------------------------------------------------------------------------------------------------------------
// HTML
// ------------------------------------------------------------------------------------------------------------------

const TAG = /<\/?[A-Za-z][^\s/>]*/y;
const ENTITY = /&(?:#\d+|#[xX][\da-fA-F]+|[A-Za-z][\dA-Za-z]*);/y;

// Les morceaux, et les parties écrites dans un autre langage (le contenu d'un <style>, d'un <script>) : [{ language, tokens }].
function htmlLex(s) {
  const out = [];
  const parts = [];
  let i = 0;
  const push = (type, end, cls = '', extra) => {
    const t = { type, text: s.slice(i, end), start: i, end, cls, ...extra };
    out.push(t);
    i = end;
    return t;
  };
  const spaces = () => {
    let k = i;
    while (k < s.length && isSpace(s[k])) k++;
    if (k > i) push('space', k);
  };
  // Le contenu d'un <style> ou d'un <script>, jusqu'à sa balise fermante.
  const raw = (name, language) => {
    const m = new RegExp('</' + name, 'i').exec(s.slice(i));
    const end = m ? i + m.index : s.length;
    if (end === i) return;
    if (!language) {
      push('text', end);
      return;
    }
    const sub = language.tokens(s.slice(i, end)).map((t) => ({ ...t, start: t.start + i, end: t.end + i }));
    parts.push({ language, tokens: sub });
    out.push(...sub);
    i = end;
  };
  while (i < s.length) {
    if (s.startsWith('<!--', i)) {
      const k = s.indexOf('-->', i + 4);
      if (k < 0) push('comment', s.length, 'tk-comment', { open: true });
      else push('comment', k + 3, 'tk-comment');
      continue;
    }
    if (s[i] === '<' && (s[i + 1] === '!' || s[i + 1] === '?')) {
      const k = s.indexOf('>', i);
      push('doctype', k < 0 ? s.length : k + 1, 'tk-pre');
      continue;
    }
    TAG.lastIndex = i;
    const m = TAG.exec(s);
    if (m) {
      const closing = s[i + 1] === '/';
      const lt = push('punct', i + (closing ? 2 : 1), 'tk-ns');
      const name = push('tag', lt.start + m[0].length, 'tk-keyword').text.toLowerCase();
      let type = '';
      let closed = false;
      let single = false;
      for (;;) {
        spaces();
        if (i >= s.length || s[i] === '<') {
          lt.open = true;   // la fin du texte, ou une autre balise : celle-ci n'a pas son « > »
          lt.tag = name;
          break;
        }
        if (s[i] === '>' || (s[i] === '/' && s[i + 1] === '>')) {
          single = s[i] === '/';
          push('punct', i + (single ? 2 : 1), 'tk-ns');
          closed = true;
          break;
        }
        let k = i;
        while (k < s.length && !/[\s"'<>/=]/.test(s[k])) k++;
        if (k === i) {
          push('other', i + 1, 'tk-bad');   // un guillemet, un « = » ou un « / » qui n'a rien à faire là
          continue;
        }
        const attr = push('attr', k, 'tk-type').text.toLowerCase();
        k = i;
        while (k < s.length && isSpace(s[k])) k++;
        if (s[k] !== '=') continue;
        spaces();
        push('punct', i + 1);
        spaces();
        let said = '';
        if (s[i] === '"' || s[i] === '\'') {
          const e = s.indexOf(s[i], i + 1);
          const t = e < 0 ? push('string', s.length, 'tk-string', { open: true }) : push('string', e + 1, 'tk-string');
          said = t.text.slice(1, e < 0 ? undefined : -1);
        } else {
          k = i;
          while (k < s.length && !/[\s"'=<>`]/.test(s[k])) k++;
          if (k > i) said = push('string', k, 'tk-string').text;
        }
        if (attr === 'type') type = said.trim().toLowerCase();
      }
      if (closed && !closing && !single && name === 'style') raw('style', LANGUAGES.css);
      else if (closed && !closing && !single && name === 'script') raw('script', !type || /javascript|ecmascript|module/.test(type) ? LANGUAGES.js : null);
      continue;
    }
    if (s[i] === '&') {
      ENTITY.lastIndex = i;
      const e = ENTITY.exec(s);
      if (e) {
        push('entity', i + e[0].length, 'tk-number');
        continue;
      }
    }
    let k = i + 1;
    while (k < s.length && s[k] !== '<' && s[k] !== '&') k++;
    push(/^\s+$/.test(s.slice(i, k)) ? 'space' : 'text', k);
  }
  return { tokens: out, parts };
}

function htmlProblems(text, ctx) {
  const { tokens, parts } = htmlLex(text);
  const out = [];
  for (const t of tokens) {
    if (!t.open) continue;
    if (t.type === 'comment' && t.text.startsWith('<!--')) out.push({ from: t.start, to: t.start + 4, severity: 'warning', message: 'commentaire <!-- sans sa fin -->' });
    else if (t.type === 'punct' && t.tag) out.push({ from: t.start, to: t.end + t.tag.length, severity: 'warning', message: `balise « ${t.text}${t.tag} » sans son « > »` });
    else if (t.type === 'string' && t.cls === 'tk-string' && (t.text[0] === '"' || t.text[0] === '\'') && !parts.some((p) => p.tokens.includes(t))) {
      out.push({ from: t.start, to: t.start + 1, severity: 'warning', message: 'valeur sans son guillemet fermant' });
    }
  }
  for (const p of parts) out.push(...p.language.check(p.tokens, ctx));
  return out.sort((a, b) => a.from - b.from);
}

// ------------------------------------------------------------------------------------------------------------------
// Ce que l'éditeur propose
// ------------------------------------------------------------------------------------------------------------------

const item = (name, insert, after, kind, label, what) => ({ name, insert, after, kind, label, what });

// Le morceau où se trouve le curseur : celui qu'il touche par la fin, sinon celui qui le contient.
function tokenAt(toks, at) {
  return toks.find((t) => t.end === at && t.type !== 'space') || toks.find((t) => t.start < at && t.end > at) || null;
}

// En CSS : « #nom » dans un sélecteur (un élément de la vue), « --nom » (une couleur du thème, une variable de la feuille),
// le début d'une propriété.
function cssWord(text, at, toks) {
  const m = /(?:#|--|-)?[\w\u00a0-\uffff][-\w\u00a0-\uffff]*$|#$|--$/.exec(text.slice(Math.max(0, at - 80), at));
  const word = m ? m[0] : '';
  const after = /^[-\w\u00a0-\uffff]*/.exec(text.slice(at, at + 80))[0];
  const t = tokenAt(toks, at);
  let what = '';
  if (t?.type === 'comment' || t?.type === 'string') what = '';
  else if (word.startsWith('#')) what = t?.role === 'selector' ? 'element' : '';
  else if (word.startsWith('--')) what = 'variable';
  else if (t?.role === 'property') what = 'property';
  // colon : la propriété a déjà son « : » ; la liste n'en ajoute pas un second.
  return {
    word, from: at - word.length, to: at + after.length, scoped: !!what && (word.startsWith('#') || word.startsWith('--')), what,
    colon: /^\s*:/.test(text.slice(at + after.length, at + after.length + 20)),
  };
}

function cssCandidates(ctx, w, text) {
  if (w.what === 'element') return (ctx.elements || []).map((e) => item('#' + e.id, '#' + e.id, '', 'el', '#' + e.id, e.what));
  if (w.what === 'property') return (ctx.properties || []).map((p) => item(p, w.colon ? p : p + ': ', '', 'prop', p, ''));
  if (w.what !== 'variable') return [];
  const out = (ctx.theme || []).map((v) => item(v.name, v.name, '', 'theme', v.name, v.what));
  // Celles que la feuille déclare elle-même.
  const seen = new Set(out.map((x) => x.name));
  for (const t of LANGUAGES.css.tokens(text)) {
    if (t.role === 'property' && t.type === 'ident' && t.text.startsWith('--') && t.text !== w.word && !seen.has(t.text)) {
      seen.add(t.text);
      out.push(item(t.text, t.text, '', 'var', t.text, 'déclarée dans cette feuille'));
    }
  }
  return out;
}

// La fonction de « filaire » dont la parenthèse ouvrante est sig[open] : [nom, paramètres, ce qu'elle fait], ou rien.
function filaireCall(sig, open) {
  if (sig[open]?.text !== '(' || sig[open - 1]?.type !== 'ident' || sig[open - 2]?.text !== '.' || sig[open - 3]?.text !== 'filaire') return null;
  const api = FILAIRE_NAMES.get(sig[open - 1].text);
  return api && api[1] ? api : null;
}

// En JavaScript : ce qui suit « filaire. » ; entre les guillemets du premier argument d'une de ses fonctions, ce qu'elle nomme
// — une variable de la vue, un écran, une fenêtre —, et entre ceux de getElementById, un de ses éléments ; ailleurs, un mot
// du langage.
function jsWord(text, at, toks) {
  const t = tokenAt(toks, at);
  if (t?.type === 'comment' || t?.type === 'regex') return { word: '', from: at, to: at, scoped: false, what: '' };
  if (t?.type === 'string' && t.start < at && (t.text[0] === '"' || t.text[0] === '\'') && (t.open || at < t.end)) {
    const sig = significant(toks);
    const k = sig.indexOf(t);
    let what = '';
    const api = filaireCall(sig, k - 1);
    if (api) what = api[3] || 'variable';
    else if (sig[k - 1]?.text === '(' && sig[k - 2]?.text === 'getElementById') what = 'id';
    // Une chaîne pas encore fermée court jusqu'au bout de sa ligne : ce qu'on choisit remplace ce qui est écrit avant le
    // curseur, pas la suite, et la ferme.
    return { word: text.slice(t.start + 1, at), from: t.start + 1, to: t.open ? at : Math.max(at, t.end - 1), scoped: !!what, what, quote: t.text[0], open: !!t.open };
  }
  const m = /[A-Za-z_$][\w$]*$/.exec(text.slice(Math.max(0, at - 80), at));
  const word = m ? m[0] : '';
  const from = at - word.length;
  const after = /^[\w$]*/.exec(text.slice(at, at + 80))[0];
  const before = text.slice(Math.max(0, from - 40), from);
  if (/(?:^|[^\w$.])filaire\s*\.\s*$/.test(before)) return { word, from, to: at + after.length, scoped: true, what: 'filaire' };
  if (/\.\s*$/.test(before)) return { word, from, to: at + after.length, scoped: false, what: '' };   // une propriété : on n'en sait rien
  return { word, from, to: at + after.length, scoped: false, what: 'word' };
}

function jsCandidates(ctx, w) {
  if (w.what === 'filaire') {
    return FILAIRE.map(([name, params, what]) => item(name, params ? name + '(' : name, params ? ')' : '', 'api', `filaire.${name}${params ? `(${params.join(', ')})` : ''}`, what));
  }
  const quote = w.quote || '\'';
  const esc = (s) => String(s).replace(/\\/g, '\\\\').split(quote).join('\\' + quote) + (w.open ? quote : '');
  if (w.what === 'variable') return (ctx.variables || []).map((v) => item(v.name, esc(v.name), '', 'var', v.name, v.what));
  if (w.what === 'screen' || w.what === 'window') return (ctx[w.what + 's'] || []).map((e) => item(e.id, esc(e.id), '', 'el', e.id, e.what));
  if (w.what === 'id') return (ctx.elements || []).map((e) => item(e.id, esc(e.id), '', 'el', e.id, e.what));
  if (w.what !== 'word') return [];
  const out = [item('filaire', 'filaire', '', 'api', 'filaire', 'Ce par quoi la page lit, règle et écoute les variables du programme.')];
  for (const k of JS_KEYWORDS) out.push(item(k, k, '', 'kw', k, ''));
  for (const g of JS_GLOBALS) out.push(item(g, g, '', 'kw', g, ''));
  return out;
}

// La fonction de « filaire » dont le curseur est entre les parenthèses, et le rang de l'argument que l'on écrit.
function jsCall(text, at) {
  const sig = significant(jsLex(text.slice(0, at)));
  let depth = 0;
  let arg = 0;
  for (let k = sig.length - 1; k >= 0; k--) {
    const t = sig[k];
    if (t.type !== 'punct') continue;
    if (t.text === ')' || t.text === ']' || t.text === '}') depth++;
    else if (t.text === '(' || t.text === '[' || t.text === '{') {
      if (depth > 0) {
        depth--;
        continue;
      }
      const api = filaireCall(sig, k);
      return api ? { name: 'filaire.' + api[0], params: api[1], what: api[2], arg } : null;
    } else if (t.text === ',' && depth === 0) arg++;
  }
  return null;
}

// ------------------------------------------------------------------------------------------------------------------
// Les trois langages
// ------------------------------------------------------------------------------------------------------------------

// Le dernier texte découpé de chaque langage : l'éditeur le redemande, à chaque frappe, pour le calque, les fautes et la
// complétion.
function cached(lex) {
  let text = null;
  let toks = null;
  return (s) => {
    const src = String(s ?? '');
    if (src !== text) {
      toks = lex(src);
      text = src;
    }
    return toks;
  };
}

const none = { word: (text, at) => ({ word: '', from: at, to: at, scoped: false, what: '' }), candidates: () => [], call: () => null, opens: () => false };

const LANGUAGES = {
  css: {
    ...none,
    name: 'css',
    tokens: cached((s) => cssPaint(cssLex(s))),
    check: (toks) => cssProblems(toks),
    problems: (text) => cssProblems(LANGUAGES.css.tokens(text)),
    word: (text, at) => cssWord(text, at, LANGUAGES.css.tokens(text)),
    candidates: cssCandidates,
    // Ce que l'on vient de taper ouvre-t-il la liste ? « # » d'un sélecteur, le second « - » d'une variable.
    opens: (typed) => typed === '#' || typed === '-',
  },
  js: {
    ...none,
    name: 'js',
    tokens: cached((s) => jsPaint(jsLex(s))),
    check: (toks, ctx) => jsProblems(toks, ctx),
    problems: (text, ctx) => jsProblems(LANGUAGES.js.tokens(text), ctx),
    word: (text, at) => jsWord(text, at, LANGUAGES.js.tokens(text)),
    candidates: jsCandidates,
    call: jsCall,
    opens: (typed) => typed === '.' || typed === '\'' || typed === '"',
  },
  html: {
    ...none,
    name: 'html',
    tokens: cached((s) => htmlLex(s).tokens),
    problems: htmlProblems,
  },
};

// Le langage d'un nom (« css », « js », « html ») ou d'un fichier, d'après son extension ; rien pour un autre texte.
export function webLanguage(name) {
  const said = String(name || '').toLowerCase();
  const ext = /\.([a-z0-9]+)$/.exec(said)?.[1] || said;
  if (ext === 'css') return LANGUAGES.css;
  if (ext === 'js' || ext === 'mjs' || ext === 'json') return LANGUAGES.js;
  if (ext === 'html' || ext === 'htm' || ext === 'svg' || ext === 'xml') return LANGUAGES.html;
  return null;
}
