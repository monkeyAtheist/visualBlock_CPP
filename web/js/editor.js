// editor.js — l'éditeur de code (0.31) : un texte C++ coloré pendant qu'on l'écrit, sa complétion, l'aide
// de signature, ses fautes soulignées. Il sert aux pages des macros (valeurs, corps, conditions) et au
// nœud de code C++ du diagramme.
//
// La saisie reste une vraie zone de texte, dont le texte est transparent : dessous, un calque <pre> au
// même corps, aux mêmes marges, montre le même texte en couleurs, les fautes ondulées, la parenthèse
// assortie à celle du curseur. Le clavier, la sélection, l'annulation (Ctrl+Z), le lecteur d'écran sont
// donc ceux du navigateur ; le calque suit le défilement de la zone.
//
// La complétion s'ouvre d'elle-même après deux lettres d'un nom, après « std:: », ou par Ctrl+Espace ;
// ↑ ↓ choisissent, Entrée ou Tab insèrent, Échap ferme. Entre les parenthèses d'une macro-fonction ou
// d'une fonction de la bibliothèque standard, l'aide de signature montre ses paramètres, celui que l'on
// écrit en gras. Entrée garde le retrait de la ligne (un cran de plus après « { ») ; Ctrl+] et Ctrl+[
// décalent les lignes choisies, et Tab aussi quand le champ le veut (le nœud de code : la page des
// macros garde Tab pour passer d'un champ à l'autre).
//
// La feuille de style, le script et la page d'une vue web s'y écrivent aussi (« language », weblang.js) : mêmes couleurs,
// même clavier ; la liste propose alors les éléments de la vue, ses variables, ce que « filaire » offre, et l'aide de
// signature est celle de ses fonctions.
//
// Un fichier entier s'écrit de même, sur une feuille à lui (« sheet », codeview.js) : elle ne dessine que les lignes en vue,
// retient ce qu'on annule, et a ses gestes ; la complétion, l'aide de signature et les fautes restent celles d'ici.

import { h, debounce } from './util.js';
import { tokenize, classify, significant, bracketPairs, mainBranch, textAt, tokenAfter, tokenFrom, PREDEFINED } from './cpp.js';
import { problems } from './macrocheck.js';
import { STD, WORDS, stdFunction } from './cppnames.js';
import { webLanguage } from './weblang.js';
import { difference } from './edithistory.js';
import { lineStart } from './editkeys.js';
import { includeLine, withIncludes } from './libcall.js';

const TAB = '    ';
const RANK = { error: 3, warning: 2, info: 1 };
const KIND_ORDER = { head: 0, param: 0, pin: 1, name: 1, macro: 2, fn: 2, pre: 3, word: 4, std: 5, lib: 5, el: 0, var: 0, theme: 1, api: 1, prop: 2, kw: 4 };
const LAZY = 100000;   // au-delà, une frappe ne relit que les lignes qu'elle change ; le reste, quand la main s'arrête

// Une seule liste et une seule aide ouvertes à la fois, dans toute la page.
let shown = null;   // { owner, close }

export function closeEditorPopups() {
  shown?.close();
}

// Branche l'éditeur sur une zone de texte et son calque. opts :
//   mode        'value', 'body', 'condition', 'name' ou 'code' (voir macrocheck.js)
//   language    rien : du C++ ; 'css', 'js', 'html', ou le nom d'un fichier qui en est (weblang.js). « mode » ne compte
//               alors pas, et context() rend ce que ce texte-là peut nommer : { elements, variables, properties, theme }.
//               Ou une langue toute faite, celle d'un texte sans couleurs (codeview.js)
//   context()   ce que le texte peut nommer : { params, statement, standard, name, macros (Map nom →
//               { params, variadic, statement, value, description, of }), pins ([{ name, type }]), names (Map nom →
//               { params, what, label, insert } : ce qu'un projet définit), library (Map, de même : les bibliothèques),
//               needs(nom de l'une des deux) : les en-têtes à inclure pour s'en servir, [{ name, quoted }],
//               c (vrai : du C, sans rien de « std:: »), headers ({ system, project } : [nom, ce qu'il apporte], ce qu'un
//               #include peut nommer) }
//   sheet       la feuille d'un fichier entier : { draw(état), typed(e), edit(changement), scrolled(), busy }
//   multiline   Entrée va à la ligne (sinon elle valide, par la perte du focus)
//   tabIndents  Tab décale les lignes au lieu de passer au champ suivant
//   onProblems(list)   les fautes du texte, à chaque changement
//   onInput()          après chaque frappe, le calque redessiné
//   onKeyDown(e)       appelé d'abord pour les touches que la liste ne prend pas ; vrai : traitée
// Rend { paint, recheck, close, destroy, problems, moved, reading, complete, header, shift }.
export function attachEditor(input, pre, opts = {}) {
  const mode = opts.mode || 'code';
  const lang = typeof opts.language === 'string' ? webLanguage(opts.language) : opts.language || null;
  const sheet = opts.sheet || null;
  let found = [];
  let foundFor = null;
  let complete = null;   // { box, items, k, from, to }
  let sigBox = null;

  const ctx = () => opts.context?.() || {};
  const macrosOf = (c) => (c.macros instanceof Map ? c.macros : new Map());

  input.classList.add('cf-input');
  input.setAttribute('spellcheck', 'false');
  input.setAttribute('autocomplete', 'off');
  input.setAttribute('autocapitalize', 'off');

  // --- Le calque ---------------------------------------------------------------------------------

  // Le texte découpé et la classe de chaque morceau : { text, tokens, classes }. Un texte n'est découpé qu'une fois ; déplacer
  // le curseur ne le relit pas.
  let last = { text: null };
  const settle = debounce(() => {
    last = { text: null };
    if (input.isConnected) paint();
  }, 250);

  function classesOf(tokens, c) {
    if (lang) return tokens.map((t) => t.cls);
    const params = c.params || [];
    return classify(tokens, {
      params: new Set(params.filter((p) => p !== '...')),
      variadic: params[params.length - 1] === '...',
      pins: new Set((c.pins || []).map((p) => p.name)),
      macros: new Set(macrosOf(c).keys()),
    });
  }
  const cut = (text) => (lang ? lang.tokens(text) : tokenize(text, { directives: mode === 'code' }));

  function reading() {
    const text = input.value;
    if (last.text !== text) {
      if (sheet && !lang && last.text !== null && text.length > LAZY) {
        last = carried(last, text, cut, (tokens) => classesOf(tokens, ctx()));
        settle();
      } else {
        const tokens = cut(text);
        last = { text, tokens, classes: classesOf(tokens, ctx()) };
      }
    } else if (!sheet) last.classes = classesOf(last.tokens, ctx());   // une macro, une broche ont pu changer de nom
    return last;
  }

  function check(text, c) {
    foundFor = text;
    found = lang ? lang.problems(text, c) : problems(text, { mode, ...c, macros: macroDefs(macrosOf(c)) });
    opts.onProblems?.(found);
  }
  // Les fautes d'un fichier entier, une fois la main arrêtée ; d'ici là, les précédentes suivent leur texte.
  const checkSoon = debounce(() => {
    if (!input.isConnected || foundFor === input.value) return;
    check(input.value, ctx());
    paint();
  }, 350);

  function paint() {
    const { text, tokens, classes } = reading();
    const focused = document.activeElement === input;
    const caret = input.selectionStart === input.selectionEnd ? input.selectionEnd : -1;
    if (sheet) {
      if (text !== foundFor) checkSoon();
      sheet.draw({ text, tokens, classes, found, caret, match: caret < 0 || !focused ? [] : matchingBrackets(last, caret, true) });
      return;
    }
    if (text !== foundFor) check(text, ctx());
    const match = caret < 0 || !focused ? [] : matchingBrackets(last, caret);
    // Une fin de ligne de plus : la dernière ligne, même vide, a sa hauteur.
    pre.replaceChildren(pieces(text, 0, text.length, {
      tokens, classes, found, marks: match.map(([from, to]) => ({ from, to, cls: 'cf-match' })), carets: caret < 0 ? [] : [{ at: caret, cls: 'cf-caret' }],
    }), '\n');
    syncScroll();
  }

  function syncScroll() {
    if (sheet) {
      sheet.scrolled();
      return;
    }
    pre.scrollTop = input.scrollTop;
    pre.scrollLeft = input.scrollLeft;
  }

  // --- Saisie ------------------------------------------------------------------------------------

  // Comme si c'était tapé : l'annulation de la zone le défait.
  function insert(text, start = input.selectionStart, end = input.selectionEnd) {
    if (sheet) {
      sheet.edit({ from: start, to: end, text, a: start + text.length, b: start + text.length });
      return;
    }
    input.focus();
    input.setSelectionRange(start, end);
    if (!document.execCommand?.('insertText', false, text)) {
      input.setRangeText(text, start, end, 'end');
      input.dispatchEvent(new Event('input', { bubbles: true }));
    }
  }

  function shift(less) {
    const { selectionStart: a, selectionEnd: b, value } = input;
    if (a === b && !less) {
      insert(TAB);
      return;
    }
    const from = lineStart(value, a);
    const lines = value.slice(from, b).split('\n');
    const out = lines.map((l) => (less ? l.replace(/^( {1,4}|\t)/, '') : (l ? TAB + l : l)));
    insert(out.join('\n'), from, b);
    const first = out[0].length - lines[0].length;
    input.setSelectionRange(Math.max(from, a + first), from + out.join('\n').length);
  }

  function newline() {
    const at = input.selectionStart;
    const current = input.value.slice(lineStart(input.value, at), at);
    const lead = /^[ \t]*/.exec(current)[0];
    insert('\n' + lead + (/[{(\[]\s*$/.test(current) ? TAB : ''));
  }

  // --- Complétion --------------------------------------------------------------------------------

  // Le nom en cours d'écriture : { word, from, scoped (après « std:: ») }.
  function wordAt() {
    if (lang) return lang.word(input.value, input.selectionStart);
    const at = input.selectionStart;
    const before = input.value.slice(Math.max(0, at - 256), at);
    const inc = mode === 'code' && /^[ \t]*#[ \t]*include[ \t]*([<"])([^<>"]*)$/.exec(before.slice(before.lastIndexOf('\n') + 1));
    if (inc) {
      const rest = /^[\w./-]*[>"]?/.exec(input.value.slice(at, at + 256))[0];
      return { word: inc[2], from: at - inc[2].length, to: at + rest.length, scoped: false, header: inc[1] };
    }
    const scoped = /\bstd::([A-Za-z_]\w*)?$/.exec(before);
    if (scoped) return { word: scoped[1] || '', from: at - (scoped[1] || '').length, to: at, scoped: true };
    const m = /(?<!\w)[A-Za-z_]\w*$/.exec(before);      // « 0xFF » n'est pas un nom
    const word = m ? m[0] : '';
    // Le reste du nom, après le curseur, est remplacé aussi.
    const after = /^\w*/.exec(input.value.slice(at, at + 256))[0];
    // Après « . », « -> » ou « :: », ce ne sont ni un mot du langage ni un nom de la bibliothèque standard.
    return { word, from: at - word.length, to: at + after.length, scoped: false, member: /(\.|->|::)\s*$/.test(before.slice(0, before.length - word.length)) };
  }

  function candidates(c, w) {
    if (lang) return lang.candidates(c, w, input.value);
    const out = [];
    const params = c.params || [];
    const macros = macrosOf(c);
    if (w.header) {
      const [own, close] = w.header === '<' ? ['system', '>'] : ['project', '"'];
      return (c.headers?.[own] || []).map(([name, what]) => item(name, name + close, '', 'head', name, what));
    }
    const library = c.library instanceof Map ? c.library : new Map();
    const std = (name) => (library.get(name)?.insert === 'std::' + name ? library.get(name) : null);     // la fiche d'un nom de std
    if (w.scoped) {
      const usual = new Set(STD.map(([name]) => name));
      for (const [name, p, what] of STD) out.push(item(name, p ? name + '(' : name, p ? ')' : '', 'std', `std::${name}${p ? `(${p.join(', ')})` : ''}`, what, std(name)));
      for (const [name, n] of library) if (std(name) && !usual.has(name)) out.push(item(name, name + (n.params ? '(' : ''), n.params ? ')' : '', 'std', n.label, n.what, n));
      return out;
    }
    if (mode === 'body') {
      for (const p of params) if (p !== '...') out.push(item(p, p, '', 'param', p, 'paramètre'));
      if (params[params.length - 1] === '...') {
        out.push(item('__VA_ARGS__', '__VA_ARGS__', '', 'param', '__VA_ARGS__', 'les arguments de « ... »'));
        if (c.standard >= 'c++20') out.push(item('__VA_OPT__', '__VA_OPT__(', ')', 'param', '__VA_OPT__(…)', 'ce qu\'il entoure, si « ... » a des arguments'));
      }
    }
    if (mode === 'code') for (const p of c.pins || []) if (p.name) out.push(item(p.name, p.name, '', 'pin', p.name, p.type ? `broche, ${p.type}` : 'broche'));
    // Les VI du projet (0.55), qu'un nœud de code appelle par le nom de leur fonction.
    if (mode === 'code' && c.vis instanceof Map) {
      for (const [name, f] of c.vis) out.push(item(name, (f.insert || name) + '(', f.insert ? ')' : ');', 'fn', `${name}${f.generic ? '<T>' : ''}(${f.params.join(', ')})`, f.what));
    }
    // Ce que définissent le fichier et le projet (après la 0.62), puis les bibliothèques.
    if (c.names instanceof Map) {
      for (const [name, n] of c.names) {
        if (!n.params && !n.what && library.has(name) && !w.member) continue;     // un mot du texte, qu'une bibliothèque connaît mieux
        out.push(item(name, (n.insert || name) + (n.params ? '(' : ''), n.params ? ')' : '', 'name', n.label || (n.params ? `${name}(${n.params.join(', ')})` : name), n.what, n));
      }
      if (w.member) return out;
    }
    const usual = c.c ? null : new Set(STD.map(([name]) => name));
    for (const [name, n] of library) if (!usual?.has(name) || !std(name)) out.push(item(name, (n.insert || name) + (n.params ? '(' : ''), n.params ? ')' : '', 'lib', n.label || name, n.what, n));
    for (const [name, m] of macros) {
      if (name === c.name && (mode === 'body' || mode === 'value')) continue;
      const fn = Array.isArray(m.params);
      if (fn && (mode === 'condition' || mode === 'name')) {
        if (mode === 'name') out.push(item(name, name, '', 'macro', `${name}(${m.params.join(', ')})`, describe(m)));
        continue;
      }
      if (fn) out.push(item(name, name + '(', m.statement && mode === 'code' ? ');' : ')', 'fn', `${name}(${m.params.join(', ')})`, describe(m)));
      else out.push(item(name, name, '', 'macro', name + (m.value ? ` = ${m.value}` : ''), describe(m)));
    }
    for (const [name, what] of PREDEFINED) {
      if (!macros.has(name)) out.push(item(name, name, '', 'pre', name, what));
    }
    if (mode === 'condition') out.push(item('defined', 'defined(', ')', 'word', 'defined(MACRO)', 'vrai si la macro est définie'));
    if (mode === 'condition' || mode === 'name') return out;
    for (const [w2, what] of WORDS) if (!c.c || !KEYWORDS_CPP.has(w2)) out.push(item(w2, w2, '', 'word', w2, what));
    if (!c.c) for (const [name, p, what] of STD) out.push(item(name, `std::${name}${p ? '(' : ''}`, p ? ')' : '', 'std', `std::${name}${p ? `(${p.join(', ')})` : ''}`, what, std(name)));
    return out;
  }

  function rank(list, word) {
    const low = word.toLowerCase();
    const scored = [];
    for (const it of list) {
      const name = it.name.toLowerCase();
      let score = -1;
      if (!low) score = 2;
      else if (it.name.startsWith(word)) score = 0;
      else if (name.startsWith(low)) score = 1;
      else if (low.length >= 2 && name.includes(low)) score = 3;
      if (score < 0) continue;
      if (it.name === word && !it.after) continue;   // déjà écrit en entier
      scored.push([score, KIND_ORDER[it.kind] ?? 9, it]);
    }
    scored.sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2].name.localeCompare(b[2].name));
    const seen = new Set();
    return scored.map((x) => x[2]).filter((it) => !seen.has(it.label) && seen.add(it.label)).slice(0, 40);
  }

  function showComplete(force) {
    const w = wordAt();
    // Dans un commentaire ou une chaîne, rien ne se propose qu'on ne demande.
    if (!force && !w.header && ((w.word.length < 2 && !w.scoped) || (!lang && textAt(reading().tokens, input.selectionStart)))) {
      closeComplete();
      return;
    }
    const items = rank(candidates(ctx(), w), w.word);
    if (!items.length) {
      closeComplete();
      return;
    }
    const keep = complete?.items[complete.k]?.label;
    closeComplete(true);
    const k = Math.max(0, items.findIndex((it) => it.label === keep));
    const detail = h('div', { class: 'cf-detail' });
    const box = h('div', { class: 'cf-complete', role: 'listbox', 'aria-label': 'Complétion' },
      h('div', { class: 'cf-items' }, items.map((it, j) => h('div', {
        class: 'cf-item' + (j === k ? ' active' : ''), role: 'option', 'aria-selected': j === k ? 'true' : 'false', dataset: { kind: it.kind },
        onmousedown: (e) => {
          e.preventDefault();   // la zone garde le focus
          accept(j);
        },
      }, h('span', { class: 'cf-label' }, it.label), h('span', { class: 'cf-kind' }, KIND_LABEL[it.kind] || '')))),
      detail);
    document.body.append(box);
    complete = { box, items, k, from: w.from, to: w.to, detail };
    showDetail();
    place(box, w.word.length);
    own();
  }

  // Les en-têtes qui manquent au fichier pour un nom proposé.
  const headersFor = (it) => (sheet && it?.source && ctx().needs?.(it.source)) || [];

  function showDetail() {
    const it = complete?.items[complete.k];
    const add = headersFor(it);
    complete.detail.textContent = [it?.what, add.length ? `Ajoute ${add.map(includeLine).join(', ')}.` : ''].filter(Boolean).join(' ');
    complete.detail.hidden = !complete.detail.textContent;
  }

  function moveComplete(delta) {
    const n = complete.items.length;
    const k = (complete.k + delta + n) % n;
    const rows = complete.box.querySelectorAll('.cf-item');
    rows[complete.k]?.classList.remove('active');
    rows[complete.k]?.setAttribute('aria-selected', 'false');
    rows[k]?.classList.add('active');
    rows[k]?.setAttribute('aria-selected', 'true');
    rows[k]?.scrollIntoView({ block: 'nearest' });
    complete.k = k;
    showDetail();
  }

  function accept(k = complete?.k) {
    const it = complete?.items[k];
    if (!it) return;
    const { from } = complete;
    const to = Math.max(input.selectionStart, Math.min(complete.to, input.value.length));
    const add = headersFor(it);
    closeComplete();
    const at = from + it.insert.length;
    if (add.length) sheet.edits(withIncludes(input.value, { from, to, text: it.insert + it.after, a: at, b: at }, add));
    else {
      insert(it.insert + it.after, from, to);
      if (it.after) input.setSelectionRange(at, at);
    }
    paint();
    updateSignature();
  }

  function closeComplete(keepOwner) {
    complete?.box.remove();
    complete = null;
    if (!keepOwner && !sigBox && shown?.owner === input) shown = null;
  }

  // --- Aide de signature ---------------------------------------------------------------------------

  // La macro-fonction ou la fonction dont le curseur est entre les parenthèses, et le rang de l'argument.
  function callAt() {
    const toks = signs(reading());
    let depth = 0;
    let arg = 0;
    for (let k = tokenFrom(toks, input.selectionStart) - 1; k >= 0; k--) {
      const t = toks[k];
      if (t.type !== 'punct') continue;
      if (t.text === ')' || t.text === ']' || t.text === '}') depth++;
      else if (t.text === '(' || t.text === '[' || t.text === '{') {
        if (depth > 0) {
          depth--;
          continue;
        }
        if (t.text !== '(') return null;
        // Un VI générique appelé avec son type (0.55) : vi_Carre<float>( ; le nom est avant les chevrons.
        let at = k - 1;
        if (toks[at]?.text === '>') {
          let nest = 0;
          for (; at >= 0; at--) {
            if (toks[at].text === '>') nest++;
            else if (toks[at].text === '<' && --nest === 0) break;
          }
          at--;
        }
        if (toks[at]?.type !== 'ident') return null;
        const scoped = toks[at - 1]?.text === '::';
        return { name: toks[at].text, scoped, std: scoped && toks[at - 2]?.text === 'std', arg };
      } else if (t.text === ',' && depth === 0) arg++;
    }
    return null;
  }

  function updateSignature() {
    const call = document.activeElement !== input ? null : lang ? lang.call(input.value, input.selectionStart) : callAt();
    let sig = null;
    if (call && lang) {
      sig = { name: call.name, params: call.params, what: call.what };
    } else if (call) {
      const m = !call.scoped ? macrosOf(ctx()).get(call.name) : null;
      const f = call.std ? stdFunction(call.name) : null;
      const c = ctx();
      const vi = !call.scoped && c.vis instanceof Map ? c.vis.get(call.name) : null;   // un VI du projet (0.55)
      const named = c.names instanceof Map ? c.names.get(call.name) : null;
      const known = c.library instanceof Map ? c.library.get(call.name) : null;
      const own = named?.params ? named : known && (!call.scoped || known.insert === (call.std ? 'std::' : '') + call.name) ? known : null;
      if (m && Array.isArray(m.params)) sig = { name: call.name, params: m.params, what: describe(m) };
      else if (f) sig = { name: 'std::' + call.name, params: f.params, what: f.what };
      else if (vi) sig = { name: call.name, params: vi.params, what: vi.what };
      else if (own?.params) sig = { name: call.name, params: own.params, what: own.what };
    }
    sigBox?.remove();
    sigBox = null;
    if (!sig) return;
    const n = sig.params.length;
    const current = sig.params[n - 1] === '...' && call.arg >= n - 1 ? n - 1 : call.arg;
    sigBox = h('div', { class: 'cf-sig', role: 'tooltip' },
      h('div', { class: 'cf-sig-call' }, sig.name, '(',
        sig.params.map((p, j) => [j ? ', ' : '', j === current ? h('b', {}, p) : p]), ')'),
      sig.what ? h('div', { class: 'cf-sig-what' }, sig.what) : null);
    if (current >= n) sigBox.append(h('div', { class: 'cf-sig-what bad' }, n ? `${n} argument${n > 1 ? 's' : ''} au plus` : 'aucun argument'));
    document.body.append(sigBox);
    place(sigBox, 0, true);
    own();
  }

  // --- Placement et fermeture ----------------------------------------------------------------------

  // Sous le curseur (ou au-dessus pour l'aide de signature), dans la fenêtre.
  function place(box, back, above = false) {
    const mark = pre.querySelector('.cf-caret');
    const r = (mark || input).getBoundingClientRect();
    const cw = charWidth();
    const line = parseFloat(getComputedStyle(pre).lineHeight) || 16;
    let x = r.left - back * cw;
    let y = above ? r.top - box.offsetHeight - 4 : r.top + line + 2;
    if (!above && y + box.offsetHeight > window.innerHeight - 4) y = r.top - box.offsetHeight - 4;
    if (above && y < 4) y = r.top + line + 2;
    x = Math.max(4, Math.min(x, window.innerWidth - box.offsetWidth - 4));
    box.style.left = Math.round(x) + 'px';
    box.style.top = Math.round(Math.max(4, y)) + 'px';
  }

  let cw = 0;
  function charWidth() {
    if (!cw) {
      const style = getComputedStyle(pre);
      const ctx2 = document.createElement('canvas').getContext('2d');
      ctx2.font = `${style.fontSize} ${style.fontFamily}`;
      cw = ctx2.measureText('0').width || 7;
    }
    return cw;
  }

  function own() {
    if (shown && shown.owner !== input) shown.close();
    shown = { owner: input, close: closeAll };
  }

  function closeAll() {
    complete?.box.remove();
    complete = null;
    sigBox?.remove();
    sigBox = null;
    if (shown?.owner === input) shown = null;
  }

  // --- Événements ----------------------------------------------------------------------------------

  const onInput = (e) => {
    if (sheet?.busy) return;   // la feuille écrit elle-même : elle redessinera
    sheet?.typed(e);
    paint();
    const typed = e?.data || '';
    if (complete) {
      // La liste ouverte suit le nom que l'on écrit, même d'une lettre ; elle se ferme quand il n'y en a plus.
      const w = wordAt();
      if (w.word || w.scoped || w.header) showComplete(true);
      else closeComplete();
    } else if (/^[A-Za-z0-9_]$/.test(typed.slice(-1)) || (lang ? lang.opens(typed.slice(-1))
      : (typed === ':' && /\bstd::$/.test(input.value.slice(0, input.selectionStart))) || ('<"/'.includes(typed || ' ') && wordAt().header))) showComplete(false);
    updateSignature();
    opts.onInput?.();
  };
  const onKey = (e) => {
    if (e.isComposing) return;       // les touches d'un accent ou d'un mot qui se compose sont au navigateur
    const mod = e.ctrlKey || e.metaKey;
    if (mod && (e.key === ' ' || e.code === 'Space')) {
      e.preventDefault();
      e.stopPropagation();
      if (!input.readOnly) showComplete(true);
      return;
    }
    if (complete) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        e.stopPropagation();
        moveComplete(e.key === 'ArrowDown' ? 1 : -1);
        return;
      }
      if ((e.key === 'Enter' && !mod) || e.key === 'Tab') {
        e.preventDefault();
        e.stopPropagation();
        accept();
        return;
      }
      if (e.key === 'Escape') {
        e.preventDefault();
        e.stopPropagation();
        closeComplete();
        return;
      }
      if (['ArrowLeft', 'ArrowRight', 'Home', 'End', 'PageUp', 'PageDown'].includes(e.key)) closeComplete();
    }
    if (e.key === 'Escape' && sigBox) {
      e.preventDefault();
      e.stopPropagation();
      sigBox.remove();
      sigBox = null;
      return;
    }
    if (opts.onKeyDown?.(e)) return;
    // Une parenthèse fermante devant celle que la complétion a posée : on passe dessus, sans la doubler.
    if (!mod && (e.key === ')' || e.key === ']') && input.selectionStart === input.selectionEnd
        && input.value[input.selectionStart] === e.key && balanced(signs(reading()), e.key)) {
      e.preventDefault();
      input.setSelectionRange(input.selectionStart + 1, input.selectionStart + 1);
      onMove();
      return;
    }
    if (mod && (e.key === ']' || e.key === '[')) {
      e.preventDefault();
      shift(e.key === '[');
    } else if (e.key === 'Tab' && opts.tabIndents) {
      e.preventDefault();
      shift(e.shiftKey);
    } else if (e.key === 'Enter' && !mod) {
      e.preventDefault();
      if (opts.multiline) newline();
      else input.blur();
    }
  };
  const onMove = () => {
    paint();
    updateSignature();
  };
  const onBlur = () => {
    closeAll();
    paint();   // la parenthèse assortie s'efface
  };
  // Le champ a défilé : la liste de complétion suit le curseur, et ne se ferme que s'il n'est plus en vue (0.62). Une ligne
  // plus longue que le champ le fait défiler à chaque lettre, et l'événement n'arrive qu'à l'image suivante : fermer la
  // liste ici, c'était retirer celle que la lettre venait d'ouvrir.
  const onScroll = () => {
    syncScroll();
    if (!complete) return;
    const mark = pre.querySelector('.cf-caret');
    const view = input.getBoundingClientRect();
    const r = mark ? mark.getBoundingClientRect() : null;
    if (!r || r.bottom <= view.top || r.top >= view.bottom || r.left < view.left - 1 || r.left > view.right + 1) closeComplete();
    else place(complete.box, wordAt().word.length);
  };
  input.addEventListener('input', onInput);
  input.addEventListener('keydown', onKey);
  input.addEventListener('keyup', (e) => {
    if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', 'Home', 'End', 'PageUp', 'PageDown'].includes(e.key) && !complete) onMove();
  });
  input.addEventListener('click', onMove);
  input.addEventListener('focus', onMove);
  input.addEventListener('blur', onBlur);
  input.addEventListener('scroll', onScroll);
  input.cfRefresh = paint;   // le champ reconstruit pendant la saisie (fields.js, rebuild) reprend ses couleurs

  paint();
  return {
    paint,
    recheck() {
      foundFor = null;
      paint();
    },
    close: closeAll,
    destroy() {
      closeAll();
      input.removeEventListener('input', onInput);
      input.removeEventListener('keydown', onKey);
    },
    problems: () => found,
    moved: onMove,
    reading,
    complete: () => showComplete(true),
    header: () => wordAt().header && showComplete(true),
    // Les fautes suivent le texte qui change ; celles qu'il touche s'effacent jusqu'à la prochaine lecture.
    shift({ at, removed, added }) {
      const by = added - removed;
      found = found.filter((p) => p.to < at || p.from >= at + removed).map((p) => (p.from >= at + removed ? { ...p, from: p.from + by, to: p.to + by } : p));
    },
  };
}

// Un morceau du texte, de from à to, en couleurs. found : les fautes à souligner ; marks : [{ from, to, cls }] ; carets : des
// marques sans largeur, [{ at, cls }], là où est le curseur.
export function pieces(text, from, to, { tokens, classes, found = [], marks = [], carets = [] }) {
  const cuts = new Set([from, to]);
  const add = (at) => {
    if (at > from && at < to) cuts.add(at);
  };
  let ti = tokenAfter(tokens, from);
  for (let k = ti; k < tokens.length && tokens[k].start < to; k++) {
    add(tokens[k].start);
    add(tokens[k].end);
  }
  const wrong = found.filter((p) => p.to > p.from && p.from < to && p.to > from);
  const over = marks.filter((p) => p.from < to && p.to > from);
  for (const p of [...wrong, ...over]) {
    add(p.from);
    add(p.to);
  }
  for (const c of carets) add(c.at);
  const at = [...cuts].sort((a, b) => a - b);
  const frag = document.createDocumentFragment();
  const mark = (place) => {
    for (const c of carets) if (c.at === place) frag.append(h('span', { class: c.cls }));
  };
  for (let n = 0; n + 1 < at.length; n++) {
    const a = at[n];
    const b = at[n + 1];
    mark(a);
    while (ti < tokens.length && tokens[ti].end <= a) ti++;
    const cls = [tokens[ti]?.start <= a ? classes[ti] || '' : ''];
    let worst = '';
    for (const p of wrong) if (p.from <= a && p.to >= b && RANK[p.severity] > (RANK[worst] || 0)) worst = p.severity;
    if (worst) cls.push('cf-' + worst);
    for (const p of over) if (p.from <= a && p.to >= b) cls.push(p.cls);
    const piece = text.slice(a, b);
    const name = cls.filter(Boolean).join(' ');
    frag.append(name ? h('span', { class: name }, piece) : piece);
  }
  mark(to);
  return frag;
}

// Un grand texte où l'on tape : seules les lignes changées sont relues, le reste est décalé. Ce que la frappe change plus loin
// (« /* » ouvert) se voit à la relecture entière, peu après.
function carried(old, text, cut, classesOf) {
  const d = difference(old.text, text);
  const by = d.added - d.removed;
  const lineEnd = (t) => t.type === 'space' && t.text.includes('\n');
  let first = Math.min(tokenAfter(old.tokens, Math.max(0, d.at - 1)), old.tokens.length);
  while (first > 0 && !(first < old.tokens.length && lineEnd(old.tokens[first]) && old.tokens[first].end <= d.at)) first--;
  let stop = tokenFrom(old.tokens, d.at + d.removed);
  while (stop < old.tokens.length && !(lineEnd(old.tokens[stop]) && old.tokens[stop].start >= d.at + d.removed)) stop++;
  const from = first < old.tokens.length ? old.tokens[first].start : 0;
  const to = stop < old.tokens.length ? old.tokens[stop].start + by : text.length;
  const fresh = cut(text.slice(from, to));
  const classes = classesOf(fresh);
  for (const t of fresh) {
    t.start += from;
    t.end += from;
  }
  const rest = old.tokens.slice(stop);
  for (const t of rest) {
    t.start += by;
    t.end += by;
  }
  return { text, tokens: old.tokens.slice(0, first).concat(fresh, rest), classes: old.classes.slice(0, first).concat(classes, old.classes.slice(stop)) };
}

// Les morceaux qui comptent d'un texte découpé, et ses parenthèses par paires : une fois chacun.
export const signs = (read) => (read.signs ||= significant(read.tokens));
// D'un fichier entier, ceux dont les parenthèses se répondent : une seule branche de chaque #if.
export const live = (read) => (read.live ||= significant(mainBranch(read.tokens)));

const KEYWORDS_CPP = new Set(['auto', 'bool', 'catch', 'class', 'constexpr', 'const_cast', 'decltype', 'delete', 'dynamic_cast', 'explicit', 'false', 'final', 'friend', 'mutable', 'namespace',
  'new', 'noexcept', 'nullptr', 'operator', 'override', 'private', 'protected', 'public', 'reinterpret_cast', 'static_cast', 'template', 'this', 'throw', 'true', 'try', 'typename', 'using', 'virtual']);

const KIND_LABEL = {
  name: '', head: '', lib: 'bibliothèque', param: 'paramètre', pin: 'broche', macro: 'macro', fn: 'macro-fonction', pre: 'prédéfinie', word: 'C++', std: 'std',
  el: 'élément', var: 'variable', theme: 'thème', api: 'filaire', prop: 'propriété', kw: '',
};
const SEVERITY_WORD = { error: 'Faute', warning: 'Attention', info: 'Remarque' };

// Un texte C++ coloré, en lecture seule : l'expansion d'un essai, le code généré du panneau du bas.
export function highlighted(text, ctx = {}, options = {}) {
  const tokens = tokenize(text, options);
  const classes = classify(tokens, ctx);
  const frag = document.createDocumentFragment();
  tokens.forEach((t, k) => frag.append(classes[k] ? h('span', { class: classes[k] }, t.text) : t.text));
  return frag;
}

// source : d'où vient ce nom, pour savoir quel en-tête il demande (context().needs).
function item(name, insert, after, kind, label, what, source = null) {
  return { name, insert, after, kind, label, what, source };
}

function describe(m) {
  const bits = [];
  if (m.description) bits.push(m.description);
  if (m.of) bits.push(`macro du ${m.of}`);
  return bits.join(' — ');
}

// Vrai si les parenthèses (les crochets, les accolades) du texte se ferment toutes : une fermante de plus serait de trop.
export function balanced(sig, closer) {
  const opener = closer === ')' ? '(' : closer === ']' ? '[' : '{';
  let depth = 0;
  for (const t of sig) {
    if (t.text === opener) depth++;
    else if (t.text === closer) depth--;
  }
  return depth === 0;
}

// Les macros connues, telles que les contrôles les lisent : nom → { params, variadic }.
function macroDefs(map) {
  const out = new Map();
  for (const [name, m] of map) {
    const params = Array.isArray(m.params) ? m.params : null;
    out.set(name, { params, variadic: !!params && params[params.length - 1] === '...' });
  }
  return out;
}

// La parenthèse (crochet, accolade) que touche le curseur, et sa paire : [[début, fin], [début, fin]].
function matchingBrackets(read, caret, file = false) {
  const sig = file ? live(read) : signs(read);
  const next = tokenFrom(sig, caret);
  const touching = [sig[next - 1]?.end === caret ? next - 1 : -1, sig[next]?.start === caret ? next : -1].filter((k) => k >= 0 && /^[()[\]{}]$/.test(sig[k].text));
  if (!touching.length) return [];
  const pairs = read.pairs ||= bracketPairs(sig);
  for (const k of touching) {
    if (!pairs.has(k)) continue;
    const other = pairs.get(k);
    if (other < 0) return [];
    return [[sig[k].start, sig[k].end], [sig[other].start, sig[other].end]];
  }
  return [];
}

// Les fautes en liste, sous le champ : les plus graves d'abord, une fois chacune ; un clic sur l'une
// sélectionne sa place dans le texte.
export function renderProblems(list, found, input, max = 4) {
  const seen = new Set();
  const items = found
    .slice()
    .sort((a, b) => RANK[b.severity] - RANK[a.severity] || a.from - b.from)
    .filter((p) => !seen.has(p.message) && seen.add(p.message));
  list.replaceChildren(...items.slice(0, max).map((p) => h('li', {
    class: 'cf-problem ' + p.severity,
    title: p.to > p.from ? 'Montrer dans le texte' : '',
    onmousedown: (e) => {
      if (p.to <= p.from) return;
      e.preventDefault();
      input.focus();
      input.setSelectionRange(p.from, Math.min(p.to, input.value.length));
    },
  }, h('span', { class: 'sr-only' }, SEVERITY_WORD[p.severity] + ' : '), p.message)));
  if (items.length > max) list.append(h('li', { class: 'cf-problem more' }, `et ${items.length - max} de plus`));
  list.hidden = !items.length;
}

// Un champ de code tout prêt, pour une page : le calque, la zone, la liste des fautes. La valeur est
// validée quand le champ perd le focus, si elle a changé (comme textInput, dans fields.js). Une saisie
// d'une ligne refuse les fins de ligne (un collage les change en espaces).
export function codeField({ key, value, mode, multiline = false, placeholder = '', label = '', context, onCommit, onInput, rows }) {
  const text = String(value ?? '');
  const lines = () => input.value.split('\n').length;
  const input = h('textarea', {
    class: 'field mono', 'data-key': key, wrap: 'off', rows: multiline ? Math.min(14, Math.max(rows || 2, text.split('\n').length)) : 1,
    'aria-label': label || null, placeholder: placeholder || null,
  });
  input.value = text;
  const pre = h('pre', { class: 'field mono cf-hl', 'aria-hidden': 'true' });
  const list = h('ul', { class: 'cf-problems', hidden: true });
  const wrap = h('div', { class: 'cf ' + (multiline ? 'multi' : 'single') }, h('div', { class: 'cf-box' }, pre, input), list);
  let committed = text;
  input.addEventListener('blur', () => {
    if (input.suspended || input.value === committed) return;
    committed = input.value;
    onCommit(input.value);
  });
  if (!multiline) {
    input.addEventListener('input', () => {
      if (!input.value.includes('\n')) return;
      const at = input.selectionStart;
      input.value = input.value.replace(/\r?\n/g, ' ');
      input.setSelectionRange(at, at);
    }, true);
  } else {
    input.addEventListener('input', () => {
      input.rows = Math.min(14, Math.max(rows || 2, lines()));
    });
  }
  const editor = attachEditor(input, pre, {
    mode, multiline, context, onInput,
    onProblems: (found) => renderProblems(list, found, input),
  });
  wrap.editor = editor;
  wrap.input = input;
  return wrap;
}
