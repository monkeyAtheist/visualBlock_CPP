// macrocheck.js — les fautes et les pièges d'un texte de macro ou de code (0.31), chacun à sa place dans
// le texte, pour que l'éditeur le souligne. Pur, sans DOM : essayé sous Node (tests/editeur.test.mjs).
//
// Les fautes (error) sont celles que le cœur refuse aussi, dites ici dès la frappe et à leur place :
// « # » qui ne précède pas un paramètre, « ## » au bord, __VA_ARGS__ hors d'une macro variadique… Les
// pièges (warning) se compilent, mais trompent à l'usage : un paramètre que rien n'entoure de
// parenthèses (CARRE(a + 1) donnerait a + 1 * a + 1), un « ; » final, un break qui sortirait du
// do { … } while (0). Les remarques (info) signalent un paramètre évalué plusieurs fois, ou un nom proche
// d'une macro connue.
//
// problems(text, ctx) → [{ from, to, severity, message }], from et to comptés en caractères. ctx :
//   mode       'value' (macro simple), 'body' (corps d'une macro-fonction), 'condition' (#if, #elif),
//              'name' (#ifdef, #ifndef, #undef), 'code' (nœud de code C++)
//   name       le nom de la macro (value, body)
//   params     ses paramètres, « ... » en dernier si elle est variadique (body)
//   statement  son corps devient do { … } while (0) (body)
//   standard   'c++17', 'c++20' ou 'c++23'
//   macros     Map des macros connues : nom → { params: null ou [...], variadic }
//   file       vrai pour un fichier entier : ses directives et ses branches « #else » ne sont pas contrôlées

import { tokenize, significant, bracketPairs, mainBranch, PREDEFINED } from './cpp.js';
import { compileDefs, expand } from './preproc.js';

const ASSIGN = new Set(['=', '+=', '-=', '*=', '/=', '%=', '&=', '|=', '^=', '<<=', '>>=']);
const LEFT = new Set(['(', '[', ',', '{', ';', '}', '?', ...ASSIGN]);
const RIGHT = new Set([')', ']', ',', ';', '}', ':', ...ASSIGN]);
const CONDITION_OPS = new Set(['!', '&&', '||', '==', '!=', '<', '<=', '>', '>=', '+', '-', '*', '/', '%', '(', ')']);
const LOOPS = new Set(['for', 'while', 'do', 'switch']);

export function problems(text, ctx = {}) {
  const src = String(text ?? '');
  const mode = ctx.mode || 'code';
  const out = [];
  const add = (from, to, severity, message) => out.push({ from, to: Math.max(to, from + 1), severity, message });
  const all = tokenize(src, { directives: mode === 'code' });
  const tokens = ctx.file ? mainBranch(all) : all;
  const sig = significant(tokens);
  const macros = ctx.macros || new Map();

  // Ce que rien ne ferme, ce que le C++ ne connaît pas.
  for (const t of tokens) {
    if (t.open && t.type === 'comment') add(t.start, t.end, 'error', 'commentaire /* sans sa fin */');
    else if (t.open && t.type === 'string') add(t.start, t.end, 'error', 'chaîne sans son guillemet fermant');
    else if (t.open && t.type === 'char') add(t.start, t.end, 'error', 'caractère sans son apostrophe fermante');
    else if (t.type === 'other') add(t.start, t.end, 'warning', `« ${t.text} » n'est pas un caractère du C++`);
  }

  if (mode === 'name') {
    const name = src.trim();
    if (!name) return out;
    if (!/^[A-Za-z_]\w*$/.test(name)) add(0, src.length, 'error', `« ${name} » n'est pas un nom de macro`);
    else if (!macros.has(name) && !PREDEFINED.has(name)) {
      const near = closest(name, [...macros.keys()]);
      add(src.indexOf(name), src.indexOf(name) + name.length, 'info',
        `${name} n'est définie ni par le projet ni par le compilateur` + (near ? ` : vouliez-vous dire ${near} ?` : ''));
    }
    return out;
  }

  // Parenthèses, crochets, accolades.
  const pairs = bracketPairs(sig);
  const unmatched = mode === 'code' || mode === 'condition' ? 'error' : 'warning';
  for (const [k, other] of pairs) {
    if (other !== -1) continue;
    const t = sig[k];
    const twin = { '(': ')', '[': ']', '{': '}', ')': '(', ']': '[', '}': '{' }[t.text];
    add(t.start, t.end, unmatched, '([{'.includes(t.text) ? `« ${t.text} » sans sa « ${twin} »` : `« ${t.text} » sans sa « ${twin} » qui l'ouvre`);
  }

  if (mode === 'condition') return out.concat(conditionProblems(sig, macros));

  const params = (ctx.params || []).filter((p) => p && p !== '...');
  const variadic = (ctx.params || [])[ctx.params?.length - 1] === '...';
  const isMacroBody = mode === 'value' || mode === 'body';

  if (isMacroBody) {
    // Une ligne qui finit par « \ » ; « // » dans un corps de plusieurs lignes (cf. macroEntryErrors).
    const lines = src.split('\n');
    let at = 0;
    for (const line of lines) {
      const t = line.replace(/\s+$/, '');
      if (t.endsWith('\\')) add(at + t.length - 1, at + t.length, 'error', 'une ligne finit par « \\ » : Filaire prolonge lui-même chaque ligne');
      at += line.length + 1;
    }
    if (mode === 'value' && lines.length > 1) add(src.indexOf('\n'), src.indexOf('\n') + 1, 'error', 'la valeur d\'une macro tient sur une ligne');
    if (lines.filter((l) => l.trim()).length > 1) {
      for (const t of tokens) {
        if (t.type === 'comment' && t.text.startsWith('//')) {
          add(t.start, t.end, 'error', 'ce commentaire « // » emporterait la suite du corps, qui tient en une ligne une fois écrit : employez /* … */');
        }
      }
    }
    // ## au bord.
    if (sig.length && (sig[0].type === 'hashhash' || sig[sig.length - 1].type === 'hashhash')) {
      const t = sig[0].type === 'hashhash' ? sig[0] : sig[sig.length - 1];
      add(t.start, t.end, 'error', '« ## » colle deux morceaux : il ne peut ni commencer ni finir ' + (mode === 'value' ? 'la valeur' : 'le corps'));
    }
  }

  // __VA_ARGS__, __VA_OPT__, # : à leur place.
  const isParamName = (t) => t?.type === 'ident' && (params.includes(t.text) || (variadic && (t.text === '__VA_ARGS__' || t.text === '__VA_OPT__')));
  sig.forEach((t, k) => {
    if (t.type === 'ident' && (t.text === '__VA_ARGS__' || t.text === '__VA_OPT__')) {
      if (mode === 'code') return;
      if (!variadic) {
        add(t.start, t.end, 'error', `« ${t.text} » ne s'emploie que dans une macro variadique, dont le dernier paramètre est « ... »`);
      } else if (t.text === '__VA_OPT__') {
        if (!(ctx.standard >= 'c++20')) add(t.start, t.end, 'error', '« __VA_OPT__ » demande le C++20 : choisissez-le pour le projet (« Norme du C++ »)');
        if (sig[k + 1]?.text !== '(') add(t.start, t.end, 'error', '« __VA_OPT__ » est suivi de ce qu\'il ajoute, entre parenthèses : __VA_OPT__(,)');
      }
    }
    if (mode === 'body' && t.type === 'hash' && !isParamName(sig[k + 1])) {
      add(t.start, t.end, 'error', '« # » change un paramètre en chaîne : il précède le nom d\'un paramètre (#x)');
    }
  });

  if (mode === 'body' && ctx.statement) {
    const last = sig[sig.length - 1];
    if (last && last.text !== ';' && last.text !== '}') add(last.start, last.end, 'error', 'une instruction se termine par « ; » : son corps devient do { … } while (0)');
  }

  // Les appels de macros-fonctions : le nombre de leurs arguments.
  sig.forEach((t, k) => {
    const def = t.type === 'ident' ? macros.get(t.text) : null;
    if (!def?.params || sig[k - 1]?.text === '.' || sig[k - 1]?.text === '->' || sig[k - 1]?.text === '::' || sig[k - 1]?.type === 'hash') return;
    if (sig[k + 1]?.text !== '(') {
      if (mode === 'code') add(t.start, t.end, 'warning', `${t.text} est une macro-fonction : appelez-la avec ses parenthèses, ${t.text}(…)`);
      return;
    }
    const count = argumentCount(sig, k + 1, pairs);
    if (count === null) return;
    const named = def.params.filter((p) => p !== '...').length;
    const fits = def.variadic ? count >= named : count === named;
    if (!fits) {
      add(t.start, t.end, mode === 'code' ? 'error' : 'warning',
        `${t.text} attend ${def.variadic ? 'au moins ' : ''}${named} argument${named > 1 ? 's' : ''}, et en reçoit ${count}`);
    }
  });

  const cx = { ...ctx, mode, text: src };   // le texte, pour illustrer un piège par son expansion
  if (mode === 'value' || (mode === 'body' && !ctx.statement)) out.push(...expressionTraps(sig, cx, params, variadic));
  if (mode === 'body') out.push(...parameterUse(sig, cx, params, variadic));
  if (mode === 'body' && ctx.statement) out.push(...statementTraps(sig));

  // Un nom en capitales proche d'une macro connue : une faute de frappe.
  const known = [...macros.keys()];
  for (const t of sig) {
    if (t.type !== 'ident' || !/^[A-Z][A-Z0-9_]+$/.test(t.text) || macros.has(t.text) || PREDEFINED.has(t.text) || params.includes(t.text) || t.text === ctx.name) continue;
    const near = closest(t.text, known);
    if (near) add(t.start, t.end, 'info', `${t.text} n'est pas une macro connue : vouliez-vous dire ${near} ?`);
  }
  // Une macro qui se nomme elle-même.
  if (isMacroBody && ctx.name) {
    for (const [k, t] of sig.entries()) {
      if (t.type === 'ident' && t.text === ctx.name && !['.', '->', '::'].includes(sig[k - 1]?.text)) {
        add(t.start, t.end, 'warning', `${ctx.name} ne se rappelle pas : le préprocesseur laisse son nom tel quel`);
        break;
      }
    }
  }
  return out;
}

// Le nombre d'arguments d'un appel dont la parenthèse ouvrante est sig[open] ; null si elle n'est pas fermée.
function argumentCount(sig, open, pairs) {
  const close = pairs.get(open);
  if (close === undefined || close < 0) return null;
  if (close === open + 1) return 0;
  let count = 1;
  for (let k = open + 1; k < close; k++) {
    const t = sig[k];
    if (t.text === '(' || t.text === '[' || t.text === '{') {
      const end = pairs.get(k);
      if (end > k) k = end;
    } else if (t.text === ',') count++;
  }
  return count;
}

// Une condition de #if : des entiers, des macros, defined, et les opérateurs que l'analyse calcule.
function conditionProblems(sig, macros) {
  const out = [];
  const add = (t, severity, message) => out.push({ from: t.start, to: t.end, severity, message });
  sig.forEach((t, k) => {
    if (t.type === 'string' || t.type === 'char') add(t, 'error', 'une condition compare des entiers, pas des textes');
    else if (t.type === 'number' && !/^(0[xX][0-9a-fA-F']+|0[bB][01']+|\d[\d']*)[uUlL]*$/.test(t.text)) add(t, 'error', `« ${t.text} » : une condition calcule sur des entiers`);
    else if (t.type === 'punct' && !CONDITION_OPS.has(t.text)) add(t, 'error', `Filaire ne calcule pas « ${t.text} » dans une condition : ! && || == != < <= > >= + - * / %`);
    else if (t.type === 'ident' && t.text !== 'defined' && t.text !== 'true' && t.text !== 'false') {
      const tested = sig[k - 1]?.text === 'defined' || (sig[k - 1]?.text === '(' && sig[k - 2]?.text === 'defined');
      const def = macros.get(t.text);
      if (def?.params && !tested) add(t, 'error', `${t.text} est une macro-fonction : elle n'a pas sa place dans une condition`);
      else if (!def && !PREDEFINED.has(t.text) && !tested) {
        const near = closest(t.text, [...macros.keys()]);
        add(t, 'info', `${t.text} n'est pas définie ici : elle vaut 0 dans la condition` + (near ? ` (vouliez-vous dire ${near} ?)` : ''));
      }
    }
  });
  return out;
}

// Une valeur ou une macro-fonction qui s'emploie comme une expression : ses paramètres et son corps
// entourés de parenthèses, pas de « ; » final.
function expressionTraps(sig, ctx, params, variadic) {
  const out = [];
  if (!sig.length) return out;
  const what = ctx.mode === 'value' ? 'la valeur' : 'le corps';
  const last = sig[sig.length - 1];
  if (last.text === ';') {
    out.push({
      from: last.start, to: last.end, severity: 'warning',
      message: `ce « ; » serait recopié à chaque emploi, et « if (…) ${ctx.name || 'X'}${ctx.mode === 'body' ? '(…)' : ''}; else … » ne se compilerait plus`
        + (ctx.mode === 'body' ? ' : retirez-le, ou cochez « Instruction »' : ' : retirez-le'),
    });
  }
  const body = last.text === ';' ? sig.slice(0, -1) : sig;
  const operators = topLevelOperators(body);
  const wrapped = body.length >= 2 && body[0].text === '(' && bracketPairs(body).get(0) === body.length - 1;
  const unary = operators.length === 1 && operators[0] === 0 && ['-', '+', '!', '~'].includes(body[0].text);
  if (operators.length && !wrapped && !unary) {
    const call = ctx.mode === 'body' ? `${ctx.name || 'F'}(${params.concat(variadic ? ['0'] : []).join(', ')})` : ctx.name || 'X';
    const example = sample(ctx, `2 * ${call}`);
    out.push({
      from: body[0].start, to: body[body.length - 1].end, severity: 'warning',
      message: `entourez ${what} de parenthèses` + (example ? ` : 2 * ${call} donnerait ${example}` : ''),
    });
  }
  return out;
}

// Les opérateurs hors de toute parenthèse : leurs rangs dans body. Les < > d'un modèle (std::vector<int>)
// et l'accès à un membre (. -> ::) n'en sont pas.
function topLevelOperators(body) {
  const pairs = bracketPairs(body);
  const out = [];
  let depth = 0;
  for (let k = 0; k < body.length; k++) {
    const t = body[k];
    if (t.type !== 'punct') continue;
    if (t.text === '(' || t.text === '[' || t.text === '{') {
      const end = pairs.get(k);
      if (end > k) {
        k = end;
        continue;
      }
      depth++;
      continue;
    }
    if (['.', '->', '::', ')', ']', '}'].includes(t.text)) continue;
    if (t.text === '<' && body[k - 1]?.type === 'ident') {
      const close = body.findIndex((x, n) => n > k && x.text === '>');
      if (close > k && !body.slice(k + 1, close).some((x) => [';', '{', '(', ')', '&&', '||'].includes(x.text))) {
        k = close;
        continue;
      }
    }
    if (depth === 0) out.push(k);
  }
  return out;
}

// Les paramètres d'une macro-fonction : chacun entouré, employé, une seule fois évalué.
function parameterUse(sig, ctx, params, variadic) {
  const out = [];
  const uses = new Map(params.map((p) => [p, []]));
  // Ce qu'aucun calcul n'évalue : l'intérieur de sizeof( ), decltype( )…
  const pairs = bracketPairs(sig);
  const unevaluated = new Set();
  sig.forEach((t, k) => {
    if (t.type === 'ident' && ['sizeof', 'decltype', 'alignof', 'typeid', 'noexcept'].includes(t.text) && sig[k + 1]?.text === '(') {
      for (let j = k + 2; j < (pairs.get(k + 1) ?? k + 1); j++) unevaluated.add(j);
    }
  });
  sig.forEach((t, k) => {
    if (t.type !== 'ident' || !uses.has(t.text)) return;
    const prev = sig[k - 1];
    const next = sig[k + 1];
    if (prev && ['.', '->', '::'].includes(prev.text)) return;   // un nom de membre, pas le paramètre
    const textual = prev?.type === 'hash' || prev?.type === 'hashhash' || next?.type === 'hashhash';
    uses.get(t.text).push({ t, k, textual: textual || unevaluated.has(k) });
  });
  const statement = !!ctx.statement;
  for (const [p, list] of uses) {
    if (!list.length) {
      out.push({ from: 0, to: 0, severity: 'warning', message: `le paramètre ${p} n'est pas employé`, param: p });
      continue;
    }
    const evaluated = list.filter((u) => !u.textual);
    if (evaluated.length > 1) {
      const u = evaluated[1];
      out.push({ from: u.t.start, to: u.t.end, severity: 'info', message: `${p} est évalué ${evaluated.length} fois : un argument comme i++ ou lire() le serait autant de fois` });
    }
    if (sig.length === 1) continue;   // le corps n'est que le paramètre
    const bad = evaluated.filter(({ k }) => {
      const prev = sig[k - 1];
      const next = sig[k + 1];
      if (next?.text === '(') return false;   // appelé comme une fonction : F(f) → f(…)
      // Deux noms côte à côte, c'est une déclaration (int x, T nom) ; un texte qui touche une chaîne se
      // colle à elle (printf(fmt "\n")) : des parenthèses l'en empêcheraient.
      if (prev?.type === 'ident' || next?.type === 'ident' || prev?.type === 'string' || next?.type === 'string') return false;
      const leftOk = prev ? LEFT.has(prev.text) || prev.text === 'return' || (prev.text === '<' && next?.text === '>') : statement;
      const rightOk = next ? RIGHT.has(next.text) || (next.text === '>' && prev?.text === '<') : statement;
      return !(leftOk && rightOk);
    });
    if (bad.length) {
      const call = `${ctx.name || 'F'}(${params.map((q) => (q === p ? 'a + 1' : q)).concat(variadic ? ['0'] : []).join(', ')})`;
      const example = statement ? '' : sample(ctx, call);
      for (const { t } of bad) {
        out.push({
          from: t.start, to: t.end, severity: 'warning',
          message: `entourez ${p} de parenthèses, (${p})` + (example ? ` : ${call} donnerait ${example}` : ''),
        });
      }
    }
  }
  if (variadic && !sig.some((t) => t.text === '__VA_ARGS__' || t.text === '__VA_OPT__')) {
    out.push({ from: 0, to: 0, severity: 'warning', message: 'les arguments de « ... » ne sont pas employés : écrivez __VA_ARGS__ dans le corps' });
  }
  return out;
}

// Une instruction devient do { … } while (0) : break et continue en sortiraient, return quitterait
// la fonction qui l'appelle.
function statementTraps(sig) {
  const out = [];
  const pairs = bracketPairs(sig);
  const loops = [];   // fins des corps de boucle ouverts : un break y reste
  sig.forEach((t, k) => {
    while (loops.length && k > loops[loops.length - 1]) loops.pop();
    if (t.type === 'ident' && LOOPS.has(t.text)) {
      // Le corps de la boucle : le bloc { … } qui suit ses parenthèses, ou l'instruction jusqu'au « ; ».
      let j = k + 1;
      if (sig[j]?.text === '(') j = (pairs.get(j) ?? j) + 1;
      const end = sig[j]?.text === '{' ? pairs.get(j) ?? sig.length : sig.findIndex((x, n) => n >= j && x.text === ';');
      loops.push(end < 0 ? sig.length : end);
    }
    if (t.type === 'ident' && (t.text === 'break' || t.text === 'continue') && !loops.length) {
      out.push({ from: t.start, to: t.end, severity: 'warning', message: `${t.text} sortirait du do { … } while (0) qui entoure le corps, et non de la boucle où la macro est appelée` });
    }
    if (t.type === 'ident' && t.text === 'return') {
      out.push({ from: t.start, to: t.end, severity: 'warning', message: 'return quitterait la fonction qui appelle la macro : le VI entier, ou le nœud de code' });
    }
  });
  return out;
}

// L'expansion d'un appel, pour illustrer un piège : la macro seule, telle qu'elle est écrite.
function sample(ctx, call) {
  try {
    const def = { name: ctx.name || (ctx.mode === 'body' ? 'F' : 'X'), body: ctx.text ?? '' };
    if (ctx.mode === 'body') def.params = ctx.params || [];
    if (!def.body) return '';
    const r = expand(call, compileDefs([def]));
    return r.errors.length ? '' : r.text;
  } catch {
    return '';
  }
}

// Le nom de la liste le plus proche de name (deux fautes de frappe au plus), ou ''.
export function closest(name, names) {
  let best = '';
  let bestD = 3;
  for (const n of names) {
    if (n === name || Math.abs(n.length - name.length) > 2) continue;
    const d = distance(name, n);
    if (d < bestD) {
      bestD = d;
      best = n;
    }
  }
  return best;
}

function distance(a, b) {
  const row = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    let prev = row[0];
    row[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const tmp = row[j];
      row[j] = Math.min(row[j] + 1, row[j - 1] + 1, prev + (a[i - 1] === b[j - 1] ? 0 : 1));
      prev = tmp;
    }
  }
  return row[b.length];
}
