// codeview.js — la feuille d'un fichier de code : le texte en couleurs, sa marge avec les numéros des lignes, ses gestes, son
// annulation. La page d'un fichier (filepage.js) la pose et l'entoure.
//
// La saisie est une vraie zone de texte, comme partout dans l'éditeur (editor.js, qui apporte la complétion, l'aide de
// signature et les fautes soulignées). Ici, le calque et la marge ne dessinent que les lignes en vue : un fichier de dix mille
// lignes s'écrit comme un petit. Le navigateur fait défiler la zone ; la feuille suit, sans jamais défiler elle-même.
//
// Les lignes marquées dans la marge (les fautes du compilateur ; plus tard, des points d'arrêt) suivent leur texte quand on
// insère ou retire des lignes au-dessus.
//
// codeView(opts) → une feuille. opts :
//   text, label, key   le texte ; son nom pour un lecteur d'écran ; la clé de la zone (data-key)
//   language           rien : du C ou du C++ ; 'css', 'js', 'html' ; 'text' : un texte sans couleurs
//   context()          ce que le texte peut nommer (editor.js)
//   onChange(text)     après chaque changement
//   onCaret()          le curseur a bougé, ou la sélection
//   onKey(e)           une touche, avant la feuille ; vrai : traitée
//   onDrop(text, at)   ce qu'on lâche à la place at du texte d'avant : les changements à faire à la place ; null, rien de spécial
//   onMark(line)       un clic dans la marge, à gauche des numéros ; sans lui, tout clic dans la marge choisit la ligne
//   onLocked()         on a voulu changer le texte d'une feuille verrouillée (lock) : à lui de dire pourquoi elle l'est

import { h, clamp } from './util.js';
import { attachEditor, pieces, balanced, live } from './editor.js';
import { textAt } from './cpp.js';
import { webLanguage } from './weblang.js';
import { difference, newlines, movedLine, EditHistory } from './edithistory.js';
import {
  toggleComment, moveLines, duplicateLines, deleteLines, shiftLines, newline, typePair, erasePair, closeBlock, homeOf, lineStart, lineEnd, wordRange,
} from './editkeys.js';

const OVER = 25;              // lignes dessinées au-delà de celles en vue
const COLOR_MAX = 2000000;    // au-delà, un texte s'édite sans couleurs

// La langue d'un texte ordinaire : ni couleurs, ni fautes, ni liste. D'une page web, les couleurs seulement.
const plainLanguage = (tokens) => ({
  tokens: tokens || ((text) => (text ? [{ type: 'text', text, start: 0, end: text.length, cls: '' }] : [])),
  problems: () => [], word: (text, at) => ({ word: '', from: at, to: at }), candidates: () => [], call: () => null, opens: () => false,
});

const rowOf = (starts, at) => {   // l'indice de la ligne d'une place (dichotomie)
  let a = 0;
  let b = starts.length - 1;
  while (a < b) {
    const m = (a + b + 1) >> 1;
    if (starts[m] <= at) a = m;
    else b = m - 1;
  }
  return a;
};

export function codeView(opts) {
  const plain = opts.language === 'text' || opts.text.length > COLOR_MAX;
  const language = plain ? plainLanguage() : opts.language ? plainLanguage(webLanguage(opts.language).tokens) : null;
  const mark = opts.language ? { css: null, html: null, js: '//' }[opts.language] ?? (opts.language === 'text' ? '#' : null) : '//';

  const input = h('textarea', { class: 'field mono', 'data-key': opts.key || null, wrap: 'off', 'aria-label': opts.label || null });
  input.value = opts.text;
  input.setSelectionRange(0, 0);
  const strip = h('div', { class: 'cf-current' });
  const sheet = h('div', { class: 'cf-sheet' });
  const pre = h('pre', { class: 'field mono cf-hl', 'aria-hidden': 'true' }, strip, sheet);
  const shownRows = h('div', { class: 'fp-shown' });
  const rows = h('div', { class: 'fp-rows' }, shownRows);
  const gutter = h('pre', { class: 'fp-gutter mono' + (opts.onMark ? ' marks' : ''), 'aria-hidden': 'true' }, rows);
  const root = h('div', { class: 'cf multi fp-edit' }, gutter, h('div', { class: 'cf-box' }, pre, input));

  let known = input.value;                      // le texte tel que la feuille le connaît
  let starts = lineStarts(known);
  let state = { text: known, tokens: [], classes: [], found: [], caret: 0, match: [] };
  let shown = { a: 0, b: 0 };                   // les lignes dessinées
  let height = 0;                               // la hauteur d'une ligne
  let heightFor = '';
  let pad = { top: 4, left: 7 };
  let finds = { list: [], at: -1 };             // ce que la recherche a trouvé, et la place où elle est
  let occurrences = null;                       // l'expression du mot choisi, montré partout où il est
  let probe = -1;                               // une place à mesurer, le temps d'un dessin
  let before = [0, 0];                          // la sélection avant le changement en cours
  let composing = null;                         // le texte d'avant une composition (un accent, une méthode de saisie)
  const history = new EditHistory();
  const marks = new Map();                      // sorte → [{ line, cls, title }]

  // --- Dessiner -----------------------------------------------------------------------------------

  // La hauteur d'une ligne telle que la zone la fait : à certains zooms, ce n'est pas tout à fait celle du style, et l'écart
  // se verrait au bout de mille lignes.
  function measure() {
    const key = `${starts.length}/${input.clientHeight}/${window.devicePixelRatio}`;
    if (height && heightFor === key) return;
    const style = getComputedStyle(input);
    pad = { top: parseFloat(style.paddingTop) || 4, left: parseFloat(style.paddingLeft) || 7 };   // le calque a la même bordure
    const inner = input.scrollHeight - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom);
    height = parseFloat(style.lineHeight) || 18;
    if (input.clientHeight && input.scrollHeight > input.clientHeight && starts.length > 50) height = inner / starts.length;
    if (input.clientHeight) heightFor = key;
    rows.style.minWidth = String(starts.length).length + 'ch';
    rows.style.height = starts.length * height + 200 + 'px';     // la marge défile au moins aussi loin que le texte
  }

  function render(force) {
    measure();
    const { scrollTop: top, scrollLeft: left, clientHeight } = input;
    const a = clamp(Math.floor(top / height), 0, starts.length - 1);
    const b = Math.min(starts.length, Math.ceil((top + (clientHeight || 900)) / height) + 1);
    if (force || a < shown.a || b > shown.b) drawLines(Math.max(0, a - OVER), Math.min(starts.length, b + OVER));
    sheet.style.transform = `translate(${pad.left - left}px, ${pad.top + shown.a * height - top}px)`;
    if (gutter.scrollTop !== top) gutter.scrollTop = top;
    const row = rowOf(starts, state.caret >= 0 ? state.caret : input.selectionDirection === 'backward' ? input.selectionStart : input.selectionEnd);
    strip.style.transform = `translateY(${pad.top + row * height - top}px)`;
    strip.style.height = height + 'px';
    strip.hidden = state.caret < 0;
  }

  function drawLines(a, b) {
    const { text } = state;
    const from = starts[a];
    const to = b < starts.length ? starts[b] - 1 : text.length;
    const over = state.match.map(([x, y]) => ({ from: x, to: y, cls: 'cf-match' }));
    if (occurrences) {
      occurrences.lastIndex = from;
      for (let m = occurrences.exec(text); m && m.index < to; m = occurrences.exec(text)) over.push({ from: m.index, to: m.index + m[0].length, cls: 'cf-same' });
    }
    for (let k = firstFrom(finds.list, from); k < finds.list.length && finds.list[k].from < to; k++) {
      over.push({ from: finds.list[k].from, to: finds.list[k].to, cls: k === finds.at ? 'cf-find on' : 'cf-find' });
    }
    const carets = [];
    if (state.caret >= from && state.caret <= to) carets.push({ at: state.caret, cls: 'cf-caret' });
    if (probe >= from && probe <= to) carets.push({ at: probe, cls: 'cf-probe' });
    sheet.replaceChildren(pieces(text, from, to, { tokens: state.tokens, classes: state.classes, found: state.found, marks: over, carets }), '\n');
    shown = { a, b };
    drawRows();
  }

  function drawRows() {
    const current = rowOf(starts, state.caret >= 0 ? state.caret : input.selectionEnd);
    const byLine = new Map();
    for (const list of marks.values()) {
      for (const m of list) if (m.line > shown.a && m.line <= shown.b) byLine.set(m.line, [...(byLine.get(m.line) || []), m]);
    }
    const out = [];
    for (let k = shown.a; k < shown.b; k++) {
      const here = byLine.get(k + 1);
      const cls = 'fp-line' + (k === current ? ' current' : '') + (here ? ' ' + here.map((m) => m.cls).join(' ') : '');
      out.push(h('div', { class: cls, title: here?.map((m) => m.title).filter(Boolean).join('\n') || null, dataset: { line: String(k + 1) } }, k + 1 + '\n'));
    }
    shownRows.replaceChildren(...out);
    shownRows.style.top = shown.a * height + 'px';
  }

  // Le mot choisi en entier se montre partout où il est dans les lignes en vue.
  function seeWord() {
    const { selectionStart: a, selectionEnd: b } = input;
    const word = b > a && b - a < 80 ? known.slice(a, b) : '';
    const whole = /^[A-Za-z_]\w+$/.test(word) && !/\w/.test(known[a - 1] || '') && !/\w/.test(known[b] || '');
    occurrences = whole && !plain ? new RegExp(`\\b${word}\\b`, 'g') : null;
  }

  // --- Changer le texte ---------------------------------------------------------------------------

  // Ce qui mène du texte d'avant à celui de la zone, pour l'annulation ; null si rien n'a changé.
  function stepFrom(old) {
    const text = input.value;
    const d = difference(old, text, before[0]);
    return d && {
      at: d.at, removed: old.slice(d.at, d.at + d.removed), added: text.slice(d.at, d.at + d.added), before, after: [input.selectionStart, input.selectionEnd],
    };
  }

  function changed(typing, { undoing = false, joined = false } = {}) {
    const text = input.value;
    const step = stepFrom(known);
    if (!step) return;
    const d = { at: step.at, removed: step.removed.length, added: step.added.length };
    // Un accent qui se compose (« ^ », puis « ê ») se retient en une fois, quand il est fini.
    if (!undoing && composing === null) history.push(step, typing, joined);
    const move = { line: rowOf(starts, d.at) + 1, bol: starts.includes(d.at) && step.added.endsWith('\n'), removed: newlines(step.removed), added: newlines(step.added) };
    if (move.removed || move.added) for (const list of marks.values()) for (const m of list) m.line = movedLine(m.line, move);
    known = text;
    starts = move.removed || move.added ? lineStarts(text) : shifted(starts, d.at, d.added - d.removed);
    editor.shift(d);
    finds = { list: [], at: -1 };
    opts.onChange?.(text);
  }

  const view = {
    root, input, gutter, plain,
    busy: false,                  // la feuille écrit elle-même : l'éditeur attend qu'elle ait fini
    text: () => known,
    lineCount: () => starts.length,

    // --- Ce que l'éditeur (editor.js) demande à sa feuille
    draw(next) {
      if (next.text !== known) changed(false);
      state = next;
      seeWord();
      render(true);
    },
    scrolled: () => render(false),
    typed(e) {
      if (composing !== null) return;
      // Une fiche de bibliothèque lâchée dans le texte (libraries.js) : le navigateur en a posé le nom là où l'on a lâché.
      const list = e?.inputType === 'insertFromDrop' && opts.onDrop?.(known, input.selectionStart);
      if (list) {
        input.value = known;
        view.edits(list);
        return;
      }
      changed(/^(insertText|deleteContent(Backward|Forward))$/.test(e?.inputType || '') && (e.data || '').length < 3);
    },
    // Écrit un changement { from, to, text, a, b } : une étape de l'annulation, puis la sélection [a, b[. typing : une touche.
    // Une feuille verrouillée (lock) ne change que de ce qu'on relit du disque (reread).
    edit(change, { typing = false, undoing = false, joined = false, keep = false, reread = false } = {}) {
      if (input.readOnly && !reread) return refused();
      const { from, to, text, a = from + text.length, b = a } = change;
      const old = known.slice(from, to);
      before = [input.selectionStart, input.selectionEnd];
      view.busy = true;
      if (old !== text) {
        input.setSelectionRange(from, to);
        // Une courte frappe passe par le navigateur, qui ne remet en page que ses lignes ; le reste, d'un bloc.
        const short = document.activeElement === input && newlines(old) + newlines(text) < 4 && text.length + old.length < 400;
        const want = known.length - old.length + text.length;
        if (!(short && document.execCommand?.(text ? 'insertText' : 'delete', false, text)) || input.value.length !== want) {
          if (input.value !== known) input.value = known;
          input.setRangeText(text, from, to, 'end');
        }
      }
      input.setSelectionRange(a, b);
      view.busy = false;
      changed(typing, { undoing, joined });
      editor.moved();
      if (!keep) view.reveal(b);
      return true;
    },
    // Plusieurs changements, l'un après l'autre, qui se défont d'un coup ; chacun est dit dans le texte que laisse le précédent.
    edits(list) {
      if (input.readOnly) refused();
      else list.forEach((change, k) => view.edit(change, { joined: k > 0, keep: k + 1 < list.length }));
    },

    // --- Ce que la page demande
    // Rend une place visible ; center : au milieu si elle ne l'est pas déjà.
    reveal(at, center = false) {
      if (!input.clientHeight) return;
      measure();
      const row = rowOf(starts, at);
      const y = row * height;
      const top = input.scrollTop;
      const room = input.clientHeight - pad.top - height;
      if (y < top || y > top + room) input.scrollTop = center || y < top - room || y > top + 2 * room ? Math.max(0, y - input.clientHeight / 3) : y < top ? y : y - room + pad.top;
      probe = at;
      render(true);
      const spot = sheet.querySelector('.cf-probe');
      probe = -1;
      if (!spot) return;
      const x = spot.getBoundingClientRect().left - input.getBoundingClientRect().left;
      if (x < pad.left) input.scrollLeft = Math.max(0, input.scrollLeft + x - 40);
      else if (x > input.clientWidth - 20) input.scrollLeft += x - input.clientWidth + 80;
      render(false);
    },
    select(a, b = a, { focus = true, center = true } = {}) {
      if (focus) input.focus({ preventScroll: true });
      history.seal();
      input.setSelectionRange(a, b);
      editor.moved();
      view.reveal(b, center);
      view.reveal(a, center);
      opts.onCaret?.();
    },
    // Une ligne, la première étant 1 : toute la ligne ; avec une colonne, length caractères à partir d'elle.
    goto(line, column = 0, length = 0) {
      const row = clamp(line, 1, starts.length) - 1;
      const end = row + 1 < starts.length ? starts[row + 1] - 1 : known.length;
      if (column) {
        const at = Math.min(starts[row] + column - 1, end);
        view.select(at, Math.min(at + length, known.length));
      } else view.select(starts[row], end);
    },
    place(at = input.selectionEnd) {
      const row = rowOf(starts, at);
      return { line: row + 1, column: at - starts[row] + 1 };
    },
    startOf: (line) => starts[clamp(line, 1, starts.length) - 1],
    // Le texte change en entier (relu du disque) : c'est une étape aussi, et le curseur reste où il était.
    replaceText(text) {
      const d = difference(known, text);
      if (!d) return;
      const at = Math.min(input.selectionStart, text.length);
      view.edit({ from: d.at, to: d.at + d.removed, text: text.slice(d.at, d.at + d.added), a: at, b: at }, { keep: true, reread: true });
    },
    // Un texte qui se lit et se copie, sans se modifier : ce que l'outil écrit lui-même.
    get locked() { return input.readOnly; },
    lock(on) {
      input.readOnly = on;
      root.classList.toggle('locked', on);
    },
    undo: () => replay(() => history.undo()),
    redo: () => replay(() => history.redo()),
    get canUndo() { return !input.readOnly && history.canUndo; },
    get canRedo() { return !input.readOnly && history.canRedo; },
    seal: () => history.seal(),
    // Les lignes marquées d'une sorte : [{ line, cls, title }] ; elles suivent le texte.
    setMarks(kind, list) {
      marks.set(kind, list.map((m) => ({ ...m })));
      drawRows();
    },
    marks: (kind) => marks.get(kind) || [],
    setFinds(list, at = -1) {
      finds = { list, at };
      render(true);
    },
    command(name) {
      const change = COMMANDS[name]?.(known, input.selectionStart, input.selectionEnd, mark);
      if (change) view.edit(change);
      return !!change;
    },
    refresh() {
      heightFor = '';
      editor.paint();
    },
    complete: () => editor.complete(),
    reading: () => editor.reading(),
    destroy: () => editor.destroy(),
  };

  function refused() {
    opts.onLocked?.();
    return false;
  }

  function replay(next) {
    let change = input.readOnly ? null : next();
    if (!change) return false;
    for (; change?.more; change = next()) view.edit(change, { undoing: true, keep: true });
    view.edit(change, { undoing: true });
    return true;
  }

  // --- Le clavier ---------------------------------------------------------------------------------

  // Dans une chaîne, un caractère, un commentaire, rien ne s'ouvre ni ne se referme tout seul.
  const around = (at) => textAt(editor.reading().tokens, at);

  function onKey(e) {
    if (opts.onKey?.(e)) return true;
    // Verrouillée, elle laisse au navigateur ce qu'il fait d'un texte : aller, choisir, copier, passer au champ suivant.
    if (input.readOnly && e.key !== 'Home') {
      if (/^(.|Enter|Backspace|Delete)$/u.test(e.key) && !e.ctrlKey && !e.metaKey && !e.altKey) refused();
      return true;
    }
    const { selectionStart: a, selectionEnd: b } = input;
    const alt = e.altKey && !e.ctrlKey && !e.metaKey;
    const mod = (e.ctrlKey || e.metaKey) && !e.altKey;
    const key = e.key.toLowerCase();
    const done = (change, typing) => {
      if (!change) return false;
      e.preventDefault();
      view.edit(change, { typing });
      return true;
    };
    const run = (name) => {
      e.preventDefault();
      view.command(name);
      return true;
    };
    if (mod && key === 'z' && !e.shiftKey) {
      e.preventDefault();
      view.undo();
      return true;
    }
    if (mod && (key === 'y' || (key === 'z' && e.shiftKey))) {
      e.preventDefault();
      view.redo();
      return true;
    }
    if (mod && (e.key === '/' || e.key === ':')) return run('comment');
    if (mod && key === 'd' && !e.shiftKey) return run('duplicate');
    if (mod && key === 'k' && e.shiftKey) return run('delete');
    if (alt && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) return run((e.shiftKey ? 'copy' : 'move') + (e.key === 'ArrowUp' ? 'Up' : 'Down'));
    if (e.key === 'Tab' && !mod && !alt) return run(e.shiftKey ? 'outdent' : 'indent');
    if (e.key === 'Enter' && mod) return done({ from: lineEnd(known, b), to: lineEnd(known, b), text: '\n' + /^[ \t]*/.exec(known.slice(lineStart(known, b), b))[0] });
    if (e.key === 'Enter' && !alt) return done(plain ? newline(known, a, b) : newline(known, a, b, around(a)?.type === 'comment'));
    if (e.key === 'Home' && !mod && !alt) {
      e.preventDefault();
      const back = input.selectionDirection === 'backward';
      const to = homeOf(known, back ? a : b);
      const fixed = back ? b : a;
      if (e.shiftKey) input.setSelectionRange(Math.min(to, fixed), Math.max(to, fixed), to < fixed ? 'backward' : 'forward');
      else input.setSelectionRange(to, to);
      editor.moved();
      view.reveal(to);
      return true;
    }
    if (plain || language) return false;
    if (e.key === 'Backspace' && !mod && !alt) return done(erasePair(known, a, b), true);
    // Une lettre : « AltGr » tape des accolades sur un clavier français, et se présente comme Ctrl+Alt.
    if (e.key.length !== 1 || ((e.ctrlKey || e.metaKey || e.altKey) && !e.getModifierState('AltGraph') && !(e.ctrlKey && e.altKey))) return false;
    if (!/[()[\]{}<>"']/.test(e.key)) return false;
    const quiet = !!around(a);
    const read = editor.reading();
    if (e.key === '}' && !quiet) {
      const change = closeBlock(known, a, b, '}', openerOf(read, a));
      if (change) return done(change, true);
    }
    if (!done(typePair(known, a, b, e.key, { quiet, spare: (closer) => balanced(live(read), closer) }), true)) return false;
    if ('<"'.includes(e.key) && a === b) editor.header();     // « #include < » : les en-têtes se proposent aussitôt
    return true;
  }

  const editor = attachEditor(input, pre, { mode: 'code', multiline: true, language, sheet: view, context: opts.context, onKeyDown: onKey });

  input.addEventListener('beforeinput', (e) => {
    // « Annuler » du menu du navigateur : l'annulation est celle de la feuille.
    if (e.inputType === 'historyUndo' || e.inputType === 'historyRedo') {
      e.preventDefault();
      if (e.inputType === 'historyUndo') view.undo();
      else view.redo();
      return;
    }
    if (!view.busy && composing === null) before = [input.selectionStart, input.selectionEnd];
  });
  input.addEventListener('compositionstart', () => {
    composing = known;
    before = [input.selectionStart, input.selectionEnd];
  });
  input.addEventListener('compositionend', () => {
    const step = composing === null ? null : stepFrom(composing);
    composing = null;
    if (step) history.push(step, true);
    changed(true, { undoing: true });
    editor.paint();
  });
  // Le curseur a bougé sans rien écrire : ce qui suit se défera à part.
  const moved = () => {
    history.seal();
    opts.onCaret?.();
  };
  input.addEventListener('keyup', (e) => {
    if (/^(Arrow|Home|End|Page)/.test(e.key)) moved();
  });
  input.addEventListener('mousedown', moved);
  input.addEventListener('mouseup', () => {
    editor.moved();
    opts.onCaret?.();
  });
  input.addEventListener('select', () => {
    seeWord();
    render(true);
    opts.onCaret?.();
  });
  input.addEventListener('input', () => opts.onCaret?.());

  gutter.addEventListener('mousedown', (e) => {
    const row = e.target.closest?.('.fp-line');
    if (e.button !== 0 || !row) return;
    e.preventDefault();
    const line = Number(row.dataset.line);
    if (opts.onMark && e.clientX < gutter.getBoundingClientRect().left + 16) opts.onMark(line);
    else view.goto(line);
  });
  // Au-dessus de la marge, la molette fait défiler le texte.
  gutter.addEventListener('wheel', (e) => {
    input.scrollTop += e.deltaMode === 1 ? e.deltaY * height : e.deltaY;
    e.preventDefault();
  }, { passive: false });
  // La feuille change de taille avec les panneaux de la fenêtre.
  if (typeof ResizeObserver !== 'undefined') {
    new ResizeObserver(() => {
      if (input.clientHeight) render(false);
    }).observe(input);
  }
  view.editor = editor;
  return view;
}

const COMMANDS = {
  comment: (text, a, b, mark) => (mark ? toggleComment(text, a, b, mark) : null),
  duplicate: (text, a, b) => (b > a && !text.slice(a, b).includes('\n') ? { from: b, to: b, text: text.slice(a, b), a: b, b: b + b - a } : duplicateLines(text, a, b)),
  copyUp: (text, a, b) => duplicateLines(text, a, b, true),
  copyDown: (text, a, b) => duplicateLines(text, a, b),
  delete: (text, a, b) => deleteLines(text, a, b),
  moveUp: (text, a, b) => moveLines(text, a, b, false),
  moveDown: (text, a, b) => moveLines(text, a, b, true),
  indent: (text, a, b) => shiftLines(text, a, b, false),
  outdent: (text, a, b) => shiftLines(text, a, b, true),
};

export { wordRange };

function lineStarts(text) {
  const out = [0];
  for (let k = text.indexOf('\n'); k >= 0; k = text.indexOf('\n', k + 1)) out.push(k + 1);
  return out;
}

// Les mêmes lignes, dont l'une a changé de longueur.
function shifted(starts, at, by) {
  if (!by) return starts;
  for (let k = rowOf(starts, at) + 1; k < starts.length; k++) starts[k] += by;
  return starts;
}

const firstFrom = (list, at) => {     // la première place trouvée qui finit après at
  let a = 0;
  let b = list.length;
  while (a < b) {
    const m = (a + b) >> 1;
    if (list[m].to <= at) a = m + 1;
    else b = m;
  }
  return a;
};

// La place de l'accolade ouverte qui attend sa fermante, avant at ; -1 : aucune.
function openerOf(read, at) {
  const sig = live(read);
  let depth = 0;
  for (let k = sig.length - 1; k >= 0; k--) {
    if (sig[k].start >= at) continue;
    if (sig[k].text === '}') depth++;
    else if (sig[k].text === '{' && depth-- === 0) return sig[k].start;
  }
  return -1;
}
