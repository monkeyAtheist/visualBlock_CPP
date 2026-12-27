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

import { h } from './util.js';
import { tokenize, classify, significant, bracketPairs, PREDEFINED } from './cpp.js';
import { problems } from './macrocheck.js';
import { STD, WORDS, stdFunction } from './cppnames.js';
import { webLanguage } from './weblang.js';

const TAB = '    ';
const RANK = { error: 3, warning: 2, info: 1 };
const KIND_ORDER = { param: 0, pin: 1, macro: 2, fn: 2, pre: 3, word: 4, std: 5, el: 0, var: 0, theme: 1, api: 1, prop: 2, kw: 4 };

// Une seule liste et une seule aide ouvertes à la fois, dans toute la page.
let shown = null;   // { owner, close }

export function closeEditorPopups() {
  shown?.close();
}

// Branche l'éditeur sur une zone de texte et son calque. opts :
//   mode        'value', 'body', 'condition', 'name' ou 'code' (voir macrocheck.js)
//   language    rien : du C++ ; 'css', 'js', 'html', ou le nom d'un fichier qui en est (weblang.js). « mode » ne compte
//               alors pas, et context() rend ce que ce texte-là peut nommer : { elements, variables, properties, theme }
//   context()   ce que le texte peut nommer : { params, statement, standard, name, macros (Map nom →
//               { params, variadic, statement, value, description, of }), pins ([{ name, type }]) }
//   multiline   Entrée va à la ligne (sinon elle valide, par la perte du focus)
//   tabIndents  Tab décale les lignes au lieu de passer au champ suivant
//   onProblems(list)   les fautes du texte, à chaque changement
//   onInput()          après chaque frappe, le calque redessiné
//   onKeyDown(e)       appelé d'abord pour les touches que la liste ne prend pas ; vrai : traitée
// Rend { paint, recheck, close, destroy, problems }.
export function attachEditor(input, pre, opts = {}) {
  const mode = opts.mode || 'code';
  const lang = opts.language ? webLanguage(opts.language) : null;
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

  function paint() {
    const text = input.value;
    const c = ctx();
    const params = c.params || [];
    const tokens = lang ? lang.tokens(text) : tokenize(text, { directives: mode === 'code' });
    const classes = lang ? tokens.map((t) => t.cls) : classify(tokens, {
      params: new Set(params.filter((p) => p !== '...')),
      variadic: params[params.length - 1] === '...',
      pins: new Set((c.pins || []).map((p) => p.name)),
      macros: new Set(macrosOf(c).keys()),
    });
    if (text !== foundFor) {
      foundFor = text;
      found = lang ? lang.problems(text, c) : problems(text, { mode, ...c, macros: macroDefs(macrosOf(c)) });
      opts.onProblems?.(found);
    }
    const focused = document.activeElement === input;
    const caret = input.selectionStart === input.selectionEnd ? input.selectionEnd : -1;
    const match = caret < 0 || !focused ? [] : matchingBrackets(tokens, caret);
    const cuts = new Set([0, text.length]);
    for (const t of tokens) {
      cuts.add(t.start);
      cuts.add(t.end);
    }
    const marks = found.filter((p) => p.to > p.from && p.from < text.length);
    for (const p of marks) {
      cuts.add(p.from);
      cuts.add(Math.min(p.to, text.length));
    }
    for (const [a, b] of match) {
      cuts.add(a);
      cuts.add(b);
    }
    if (caret >= 0) cuts.add(caret);
    const at = [...cuts].sort((a, b) => a - b);
    const frag = document.createDocumentFragment();
    const marker = () => h('span', { class: 'cf-caret' });
    let ti = 0;
    for (let n = 0; n + 1 < at.length; n++) {
      const a = at[n];
      const b = at[n + 1];
      if (a === caret) frag.append(marker());
      while (ti < tokens.length && tokens[ti].end <= a) ti++;
      const cls = [classes[ti] || ''];
      let worst = '';
      for (const p of marks) if (p.from <= a && p.to >= b && RANK[p.severity] > (RANK[worst] || 0)) worst = p.severity;
      if (worst) cls.push('cf-' + worst);
      if (match.some(([x, y]) => x <= a && y >= b)) cls.push('cf-match');
      const piece = text.slice(a, b);
      const name = cls.filter(Boolean).join(' ');
      frag.append(name ? h('span', { class: name }, piece) : piece);
    }
    if (caret === text.length) frag.append(marker());
    frag.append('\n');   // la dernière ligne, même vide, a sa hauteur
    pre.replaceChildren(frag);
    syncScroll();
  }

  function syncScroll() {
    pre.scrollTop = input.scrollTop;
    pre.scrollLeft = input.scrollLeft;
  }

  // --- Saisie ------------------------------------------------------------------------------------

  // Comme si c'était tapé : l'annulation de la zone le défait.
  function insert(text, start = input.selectionStart, end = input.selectionEnd) {
    input.focus();
    input.setSelectionRange(start, end);
    if (!document.execCommand?.('insertText', false, text)) {
      input.setRangeText(text, start, end, 'end');
      input.dispatchEvent(new Event('input', { bubbles: true }));
    }
  }
  const lineStart = (at) => input.value.lastIndexOf('\n', at - 1) + 1;

  function shift(less) {
    const { selectionStart: a, selectionEnd: b, value } = input;
    if (a === b && !less) {
      insert(TAB);
      return;
    }
    const from = lineStart(a);
    const lines = value.slice(from, b).split('\n');
    const out = lines.map((l) => (less ? l.replace(/^( {1,4}|\t)/, '') : (l ? TAB + l : l)));
    insert(out.join('\n'), from, b);
    const first = out[0].length - lines[0].length;
    input.setSelectionRange(Math.max(from, a + first), from + out.join('\n').length);
  }

  function newline() {
    const at = input.selectionStart;
    const current = input.value.slice(lineStart(at), at);
    const lead = /^[ \t]*/.exec(current)[0];
    insert('\n' + lead + (/[{(\[]\s*$/.test(current) ? TAB : ''));
  }

  // --- Complétion --------------------------------------------------------------------------------

  // Le nom en cours d'écriture : { word, from, scoped (après « std:: ») }.
  function wordAt() {
    if (lang) return lang.word(input.value, input.selectionStart);
    const at = input.selectionStart;
    const before = input.value.slice(0, at);
    const scoped = /\bstd::([A-Za-z_]\w*)?$/.exec(before);
    if (scoped) return { word: scoped[1] || '', from: at - (scoped[1] || '').length, to: at, scoped: true };
    const m = /[A-Za-z_]\w*$/.exec(before);
    const word = m ? m[0] : '';
    // Le reste du nom, après le curseur, est remplacé aussi.
    const after = /^\w*/.exec(input.value.slice(at))[0];
    return { word, from: at - word.length, to: at + after.length, scoped: false };
  }

  function candidates(c, w) {
    if (lang) return lang.candidates(c, w, input.value);
    const out = [];
    const params = c.params || [];
    const macros = macrosOf(c);
    if (w.scoped) {
      for (const [name, p, what] of STD) out.push(item(name, p ? name + '(' : name, p ? ')' : '', 'std', `std::${name}${p ? `(${p.join(', ')})` : ''}`, what));
      return out;
    }
    if (mode === 'body') {
      for (const p of params) if (p !== '...') out.push(item(p, p, '', 'param', p, 'paramètre'));
      if (params[params.length - 1] === '...') {
        out.push(item('__VA_ARGS__', '__VA_ARGS__', '', 'param', '__VA_ARGS__', 'les arguments de « ... »'));
        if (c.standard === 'c++20') out.push(item('__VA_OPT__', '__VA_OPT__(', ')', 'param', '__VA_OPT__(…)', 'ce qu\'il entoure, si « ... » a des arguments'));
      }
    }
    if (mode === 'code') for (const p of c.pins || []) if (p.name) out.push(item(p.name, p.name, '', 'pin', p.name, p.type ? `broche, ${p.type}` : 'broche'));
    // Les VI du projet (0.55), qu'un nœud de code appelle par le nom de leur fonction.
    if (mode === 'code' && c.vis instanceof Map) {
      for (const [name, f] of c.vis) out.push(item(name, (f.insert || name) + '(', f.insert ? ')' : ');', 'fn', `${name}${f.generic ? '<T>' : ''}(${f.params.join(', ')})`, f.what));
    }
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
    for (const [w2, what] of WORDS) out.push(item(w2, w2, '', 'word', w2, what));
    for (const [name, p, what] of STD) out.push(item(name, `std::${name}${p ? '(' : ''}`, p ? ')' : '', 'std', `std::${name}${p ? `(${p.join(', ')})` : ''}`, what));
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
    if (!force && w.word.length < 2 && !w.scoped) {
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

  function showDetail() {
    const it = complete?.items[complete.k];
    complete.detail.textContent = it?.what || '';
    complete.detail.hidden = !it?.what;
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
    closeComplete();
    insert(it.insert + it.after, from, to);
    if (it.after) {
      const at = from + it.insert.length;
      input.setSelectionRange(at, at);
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
    const at = input.selectionStart;
    const toks = significant(tokenize(input.value.slice(0, at), { directives: mode === 'code' }));
    let depth = 0;
    let arg = 0;
    for (let k = toks.length - 1; k >= 0; k--) {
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
      const vi = !call.scoped && ctx().vis instanceof Map ? ctx().vis.get(call.name) : null;   // un VI du projet (0.55)
      if (m && Array.isArray(m.params)) sig = { name: call.name, params: m.params, what: describe(m) };
      else if (f) sig = { name: 'std::' + call.name, params: f.params, what: f.what };
      else if (vi) sig = { name: call.name, params: vi.params, what: vi.what };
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
    paint();
    const typed = e?.data || '';
    if (complete) {
      // La liste ouverte suit le nom que l'on écrit, même d'une lettre ; elle se ferme quand il n'y en a plus.
      const w = wordAt();
      if (w.word || w.scoped) showComplete(true);
      else closeComplete();
    } else if (lang ? /^[A-Za-z0-9_]$/.test(typed.slice(-1)) || lang.opens(typed.slice(-1))
      : /^[A-Za-z0-9_]$/.test(typed.slice(-1)) || (typed === ':' && /\bstd::$/.test(input.value.slice(0, input.selectionStart)))) showComplete(false);
    updateSignature();
    opts.onInput?.();
  };
  const onKey = (e) => {
    const mod = e.ctrlKey || e.metaKey;
    if (mod && (e.key === ' ' || e.code === 'Space')) {
      e.preventDefault();
      e.stopPropagation();
      showComplete(true);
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
        && input.value[input.selectionStart] === e.key && balanced(lang ? lang.tokens(input.value) : tokenize(input.value), e.key)) {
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
  };
}

const KIND_LABEL = {
  param: 'paramètre', pin: 'broche', macro: 'macro', fn: 'macro-fonction', pre: 'prédéfinie', word: 'C++', std: 'std',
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

function item(name, insert, after, kind, label, what) {
  return { name, insert, after, kind, label, what };
}

function describe(m) {
  const bits = [];
  if (m.description) bits.push(m.description);
  if (m.of) bits.push(`macro du ${m.of}`);
  return bits.join(' — ');
}

// Vrai si les parenthèses (ou les crochets) du texte, déjà découpé, se ferment toutes : une fermante de plus serait de trop.
function balanced(tokens, closer) {
  const opener = closer === ')' ? '(' : '[';
  let depth = 0;
  for (const t of significant(tokens)) {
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
function matchingBrackets(tokens, caret) {
  const sig = significant(tokens);
  const pairs = bracketPairs(sig);
  for (const k of [sig.findIndex((t) => t.end === caret), sig.findIndex((t) => t.start === caret)]) {
    if (k < 0 || !pairs.has(k)) continue;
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
