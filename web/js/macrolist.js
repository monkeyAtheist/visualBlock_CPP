// macrolist.js — ce que l'éditeur sait d'une liste de macros (0.28) : ses lignes, macros simples,
// macros-fonctions et directives, leur emboîtement, et la macro-fonction qu'appelle un bloc « Appeler une
// macro ». Les mêmes règles que le cœur (src/macros.cpp) ; l'analyse dit le reste : les lignes compilées,
// les fautes.

// Les directives, dans l'ordre où la page les propose. text : la clé de leur texte (name, condition ou
// message), absente pour #else et #endif.
export const DIRECTIVES = {
  ifdef: { label: '#ifdef', text: 'name', opens: true, placeholder: 'MACRO', what: 'si la macro est définie' },
  ifndef: { label: '#ifndef', text: 'name', opens: true, placeholder: 'MACRO', what: 'si la macro n\'est pas définie' },
  if: { label: '#if', text: 'condition', opens: true, placeholder: 'NB_VOIES > 4', what: 'si la condition est vraie' },
  elif: { label: '#elif', text: 'condition', branch: true, placeholder: 'NB_VOIES > 2', what: 'sinon, si la condition est vraie' },
  else: { label: '#else', branch: true, what: 'sinon' },
  endif: { label: '#endif', closes: true, what: 'fin de la condition' },
  undef: { label: '#undef', text: 'name', placeholder: 'MACRO', what: 'retire une macro', switchable: true },
  error: { label: '#error', text: 'message', placeholder: 'message', what: 'arrête la compilation', switchable: true },
};

export const isDefine = (m) => !m?.directive;
export const isFunction = (m) => isDefine(m) && Array.isArray(m.params);
export const isVariadic = (m) => isFunction(m) && m.params[m.params.length - 1] === '...';

// Le texte d'une directive : le nom qu'elle teste ou retire, sa condition, son message.
export function directiveText(m) {
  const key = DIRECTIVES[m.directive]?.text;
  return key ? String(m[key] ?? '') : '';
}

// Le retrait de chaque ligne : le nombre de conditions qui l'entourent. #elif, #else et #endif se rangent
// avec la directive qui ouvre leur condition.
export function depths(list) {
  const out = [];
  let depth = 0;
  for (const m of list) {
    const d = m.directive;
    if (d === 'elif' || d === 'else' || d === 'endif') depth = Math.max(0, depth - 1);
    out.push(depth);
    if (d === 'ifdef' || d === 'ifndef' || d === 'if' || d === 'elif' || d === 'else') depth++;
  }
  return out;
}

// Les lignes d'une condition ouverte à la ligne k (#if, #ifdef, #ifndef) : ses #elif, son #else et son
// #endif, s'il en a un. { branches: [rangs], end: rang ou -1 }.
export function conditionOf(list, k) {
  const branches = [];
  let depth = 0;
  for (let j = k + 1; j < list.length; j++) {
    const d = list[j].directive;
    if (d === 'ifdef' || d === 'ifndef' || d === 'if') depth++;
    else if ((d === 'elif' || d === 'else') && depth === 0) branches.push(j);
    else if (d === 'endif') {
      if (depth === 0) return { branches, end: j };
      depth--;
    }
  }
  return { branches, end: -1 };
}

// Une ligne nouvelle de chaque sorte, telle que la page l'ajoute.
export function newEntry(kind, name) {
  if (kind === 'define') return { name };
  if (kind === 'function') return { name, params: ['x'], value: '(x)' };
  if (kind === 'statement') return { name, params: ['x'], value: 'x;', statement: true };
  const d = DIRECTIVES[kind];
  const m = { directive: kind };
  if (d?.text === 'name') m.name = name || '';
  else if (d?.text) m[d.text] = '';
  return m;
}

// Ce que rend l'appel d'une macro-fonction : « none », « first » ou un type. Une instruction ne rend rien ;
// à défaut d'un choix, une macro qui a un paramètre nommé rend le type de sa première entrée.
export function macroResult(m) {
  if (m.statement) return 'none';
  if (m.result) return m.result;
  return (m.params || []).some((p) => p !== '...') ? 'first' : 'none';
}

// Les choix de la page pour ce que rend un appel.
export const RESULTS = [
  ['', 'Selon la macro'],
  ['first', 'Comme la première entrée'],
  ['f64', 'Un flottant (DBL)'],
  ['i32', 'Un entier (I32)'],
  ['bool', 'Un booléen'],
  ['string', 'Une chaîne'],
  ['none', 'Rien : une instruction'],
];

// La macro « name » vue d'un VI : la dernière définie et active dans ses macros, sinon dans celles du
// projet. Une approximation, que l'analyse précise : elle lit les directives, l'éditeur prend la dernière
// écrite.
export function findMacro(projectMacros, viMacros, name) {
  if (!name) return null;
  for (const list of [viMacros || [], projectMacros || []]) {
    for (let k = list.length - 1; k >= 0; k--) {
      const m = list[k];
      if (isDefine(m) && m.name === name && m.active !== false) return m;
    }
  }
  return null;
}

// Les macros d'un VI et de son projet, sans doublon, la dernière définition de chaque nom : pour choisir
// celle que lit « Valeur d'une macro » (functions faux) ou qu'appelle « Appeler une macro » (vrai).
export function visibleMacros(projectMacros, viMacros, functions) {
  const seen = new Map();
  for (const [list, of] of [[projectMacros || [], 'projet'], [viMacros || [], 'VI']]) {
    for (const m of list) {
      if (!isDefine(m) || !m.name) continue;
      seen.set(m.name, { ...m, of });
    }
  }
  return [...seen.values()].filter((m) => isFunction(m) === !!functions);
}

// Un appel de macro vu comme un bloc : une entrée par paramètre nommé (a1, a2…), le groupe des arguments
// de « ... » (v, v2…, de 0 à 16), une sortie si l'appel rend quelque chose. Même règle que le cœur
// (analysis.cpp, describeMacroCall).
export function macroCallDef(m) {
  if (!isFunction(m)) return null;
  const result = macroResult(m);
  const inputs = m.params.filter((p) => p !== '...').map((p, k) => ({ id: 'a' + (k + 1), name: p || '?', type: 'any' }));
  if (isVariadic(m)) inputs.push({ id: 'v', name: '…1', type: 'any', repeat: { max: 16, min: 0, default: 1 } });
  const outputs = result === 'none' ? [] : [{ id: 'out', name: 'résultat', type: result === 'first' ? 'any' : result }];
  return { name: m.name, inputs, outputs, statement: result === 'none', repeatName: { one: 'un argument', many: 'arguments' } };
}

// La signature d'une macro-fonction, telle que l'écrit son #define : NOM(a, b, ...).
export const signatureOf = (m) => `${m.name}(${(m.params || []).join(', ')})`;
