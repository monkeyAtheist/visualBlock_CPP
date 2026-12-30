// macros.js — page « Macros » d'un projet (0.25) et page des macros d'un VI (0.28). Une ligne par entrée
// de la liste, dans l'ordre où le préprocesseur la lit :
//   - une macro, son nom et sa valeur : un #define que tous les VI voient (celles du projet, écrites dans
//     fl_macros.h), ou que seul le VI voit (en tête de son fichier) ;
//   - une macro-fonction, NOM(a, b), son corps sur une ou plusieurs lignes, et ce qu'elle est : une
//     expression, ou une instruction, écrite do { … } while (0) ; « ... » en dernier paramètre la rend
//     variadique (__VA_ARGS__, __VA_OPT__ en C++20) ;
//   - une directive : #ifdef, #ifndef, #if, #elif, #else, #endif, #undef, #error. Ce qu'entoure une
//     condition est décalé, et la colonne « Compilée » dit, d'après l'analyse, si chaque ligne l'est,
//     toujours, jamais, ou selon le mode Débogage.
// Une macro désactivée reste dans la liste et s'écrit en commentaire : on bascule ainsi une compilation
// conditionnelle sans rien perdre. Les macros du projet partent aussitôt vers macros.json ; celles d'un VI
// modifient son document, qui s'enregistre (Ctrl+S) et s'annule (Ctrl+Z) avec lui.
//
// 0.31 : valeurs, corps et conditions s'écrivent dans l'éditeur de code (editor.js) : coloration,
// complétion, aide de signature, fautes et pièges soulignés dès la frappe. Sous une macro-fonction,
// l'essai d'un appel montre ce qu'en fait le préprocesseur (preproc.js), avec les macros du projet et du
// VI, comme sans ou avec le mode Débogage ; sous une macro qui en nomme d'autres, sa valeur dépliée.

import { h } from './util.js';
import { heldIn } from './held.js';
import { on, proj, projectInfo, activePage, changeMacros, reportError, pageDoc, openVi, openMacros, openViMacros } from './store.js';
import { textInput, select, rebuild } from './fields.js';
import { showMenu } from './dialogs.js';
import { helpButton } from './help.js';
import { normalizeMacro } from './doc.js';
import { DIRECTIVES, RESULTS, depths, conditionOf, newEntry, isFunction, isDefine, directiveText } from './macrolist.js';
import { codeField, highlighted } from './editor.js';
import { compileDefs, expand } from './preproc.js';

let pending = 0;
let focusKey = '';   // champ qui reçoit le focus au prochain rendu : le nom d'une ligne ajoutée…
const tries = new Map();   // l'appel essayé sous chaque macro-fonction (projet|VI|nom), le temps de la session
let tryDebug = false;      // l'essai lit les macros comme en mode Débogage
const shownUpdates = [];   // les essais et les valeurs dépliées de la page affichée, que ce mode met à jour ensemble
// Ligne montrée depuis l'onglet Erreurs : elle s'éclaire un instant, même si la page se redessine entre-temps.
const flash = { row: -1, until: 0, shown: false };

export function initMacrosPage() {
  for (const evt of ['active', 'state', 'analysis', 'doc']) on(evt, schedule);
}

// Depuis l'onglet Erreurs (0.28) : la ligne k de la page affichée, mise en vue.
export function focusMacroRow(k) {
  Object.assign(flash, { row: k, until: Date.now() + 1600, shown: false });
  focusKey = '';
  schedule();
  setTimeout(schedule, 1700);   // l'éclairage s'éteint
}

function schedule() {
  if (pending) return;
  pending = setTimeout(function draw() {
    const root = document.getElementById('page');
    if (heldIn(root, draw)) return;
    pending = 0;
    if (activePage()?.kind !== 'macros') return;   // la page des globales a son propre rendu
    rebuild(root, render);
    if (focusKey) {
      // La ligne ajoutée au projet n'arrive qu'avec l'état relu : le focus l'attend jusque-là.
      const el = root.querySelector(`[data-key="${focusKey}"]`);
      if (el) {
        focusKey = '';
        el.focus();
        el.select?.();
      }
    }
    if (flash.row >= 0 && !flash.shown) {
      const tr = root.querySelector(`tr.m-row[data-row="${flash.row}"]`);
      if (tr) {
        flash.shown = true;
        tr.scrollIntoView({ block: 'center' });
      }
    }
  }, 0);
}

const run = (promise) => promise?.catch?.(reportError);

// La liste que montre la page, et sa façon de changer : macros.json pour le projet, le document pour un VI.
function sourceOf(page) {
  const analysis = proj(page.project).analysis;
  if (!page.vi) {
    return {
      list: projectInfo(page.project)?.macros || [],
      change: (compute) => run(changeMacros(page.project, (list) => compute(list).map(normalizeMacro))),
      lives: analysis?.macroLive || [],
      faults: (analysis?.diagnostics || []).filter((d) => !d.vi && (typeof d.macro === 'number' || (!d.node && /macro/i.test(d.message)))),
    };
  }
  const doc = pageDoc(page);
  if (!doc) return null;
  return {
    doc,
    list: doc.macros,
    change: (compute) => doc.change(() => {
      doc.macros = compute(doc.macros).map(normalizeMacro);
    }),
    lives: analysis?.vis?.[page.vi]?.macroLive || [],
    faults: (analysis?.diagnostics || []).filter((d) => d.vi === page.vi && (typeof d.macro === 'number' || (!d.node && /macro/i.test(d.message)))),
  };
}

// Un nom libre pour une macro nouvelle : MACRO, MACRO_2…
function freeName(list, stem) {
  const taken = new Set(list.map((m) => m.name));
  if (!taken.has(stem)) return stem;
  let k = 2;
  while (taken.has(`${stem}_${k}`)) k++;
  return `${stem}_${k}`;
}

// Ajoute des lignes après la ligne at (-1 : à la fin) ; le champ focus de la première prend le focus.
function insert(src, at, entries, focus) {
  const k = at < 0 ? src.list.length : at + 1;
  focusKey = focus ? `m-${focus}-${k}` : '';
  src.change((list) => [...list.slice(0, k), ...entries, ...list.slice(k)]);
  schedule();
}

// Ce que l'on peut ajouter : une macro, une macro-fonction, une instruction, une condition (son
// ouverture et son #endif), un #elif ou un #else, un #undef, un #error.
function additions(src, at) {
  const add = (kind) => {
    if (kind === 'define') return insert(src, at, [newEntry('define', freeName(src.list, 'MACRO'))], 'name');
    if (kind === 'function' || kind === 'statement') return insert(src, at, [newEntry(kind, freeName(src.list, kind === 'function' ? 'FONCTION' : 'INSTRUCTION'))], 'name');
    if (DIRECTIVES[kind].opens) return insert(src, at, [newEntry(kind), newEntry('endif')], 'text');
    return insert(src, at, [newEntry(kind)], DIRECTIVES[kind].text ? 'text' : null);
  };
  return [
    { label: 'Une macro', hint: '#define NOM valeur', action: () => add('define') },
    { label: 'Une macro-fonction', hint: '#define NOM(x) …', action: () => add('function') },
    { label: 'Une instruction', hint: 'do { … } while (0)', action: () => add('statement') },
    '-',
    { label: '#ifdef … #endif', hint: 'si une macro est définie', action: () => add('ifdef') },
    { label: '#ifndef … #endif', hint: 'si elle ne l\'est pas', action: () => add('ifndef') },
    { label: '#if … #endif', hint: 'selon une condition', action: () => add('if') },
    { label: '#elif', hint: 'sinon, si…', action: () => add('elif') },
    { label: '#else', hint: 'sinon', action: () => add('else') },
    '-',
    { label: '#undef', hint: 'retire une macro', action: () => add('undef') },
    { label: '#error', hint: 'arrête la compilation', action: () => add('error') },
  ];
}

// Le menu « ⋯ » d'une ligne : insérer dessous, entourer d'une condition, changer de sorte, retirer.
function rowMenu(src, k, anchor) {
  const list = src.list;
  const m = list[k];
  const d = m.directive;
  const opener = d && DIRECTIVES[d]?.opens;
  const wrap = (kind) => {
    // Entourer la ligne, ou toute la condition qu'elle ouvre, d'une condition nouvelle.
    const end = opener ? conditionOf(list, k).end : k;
    if (end < 0) return;
    focusKey = `m-text-${k}`;
    src.change((all) => [...all.slice(0, k), newEntry(kind), ...all.slice(k, end + 1), newEntry('endif'), ...all.slice(end + 1)]);
    schedule();
  };
  const remove = (keep) => {
    // Une condition : ses directives seules (keep), ou tout ce qu'elle contient.
    const c = conditionOf(list, k);
    const end = c.end < 0 ? list.length - 1 : c.end;
    const gone = keep ? new Set([k, ...c.branches, c.end]) : null;
    src.change((all) => (keep ? all.filter((x, j) => !gone.has(j)) : [...all.slice(0, k), ...all.slice(end + 1)]));
  };
  const r = anchor.getBoundingClientRect();
  showMenu(r.left, r.bottom + 2, [
    { label: 'Insérer dessous', items: additions(src, k) },
    { label: 'Entourer d\'une condition', items: ['ifdef', 'ifndef', 'if'].map((kind) => ({ label: `#${kind} … #endif`, action: () => wrap(kind) })) },
    !d ? {
      label: isFunction(m) ? 'En faire une macro simple' : 'En faire une macro-fonction',
      action: () => src.change((all) => all.map((x, j) => {
        if (j !== k) return x;
        if (isFunction(x)) return { name: x.name, value: String(x.value || '').split('\n')[0], description: x.description, active: x.active };
        return { ...x, params: ['x'] };
      })),
    } : null,
    '-',
    { label: 'Monter', disabled: k === 0, action: () => move(src, k, -1) },
    { label: 'Descendre', disabled: k === list.length - 1, action: () => move(src, k, 1) },
    '-',
    opener ? { label: 'Retirer la condition, garder son contenu', action: () => remove(true) } : null,
    opener ? { label: 'Retirer la condition et son contenu', action: () => remove(false) } : null,
    opener ? null : { label: 'Retirer cette ligne', action: () => src.change((all) => all.filter((x, j) => j !== k)) },
  ].filter((x) => x !== null));
}

function move(src, k, delta) {
  const j = k + delta;
  if (j < 0 || j >= src.list.length) return;
  src.change((all) => {
    const out = [...all];
    [out[k], out[j]] = [out[j], out[k]];
    return out;
  });
}

// Une ligne de la table. depth : le nombre de conditions qui l'entourent ; live : [sans FL_DEBUG, avec].
function row(page, src, m, k, depth, live, bad) {
  const set = (patch) => src.change((all) => all.map((x, j) => (j === k ? { ...x, ...patch } : x)));
  const context = macroContext(page, src, k);
  const d = m.directive;
  const meta = d ? DIRECTIVES[d] : null;
  const switchable = !d || meta?.switchable;
  const active = m.active !== false;
  const mono = (key, value, commit, multiline = false, placeholder = '') => {
    const el = textInput(key, value, commit, multiline);
    el.classList.add('mono');
    if (placeholder) el.placeholder = placeholder;
    return el;
  };

  // Ce qu'est la ligne : le nom d'une macro (avec les paramètres d'une macro-fonction), ou sa directive.
  let what;
  let body;
  if (d) {
    what = h('span', { class: 'm-directive', title: meta?.what || '' }, meta?.label || '#' + d);
    if (meta?.text === 'condition' || meta?.text === 'name') {
      body = codeField({
        key: `m-text-${k}`, value: directiveText(m), mode: meta.text, placeholder: meta.placeholder, context,
        label: meta.text === 'name' ? `Macro de ${meta.label}` : `Condition de ${meta.label}`,
        onCommit: (v) => set({ [meta.text]: v.trim() }),
      });
    } else {
      body = meta?.text
        ? mono(`m-text-${k}`, directiveText(m), (v) => set({ [meta.text]: v.trim() }), false, meta.placeholder)
        : h('span', { class: 'm-explain' }, meta?.what || '');
    }
  } else if (isFunction(m)) {
    const params = mono(`m-params-${k}`, m.params.join(', '), (v) => set({ params: v.trim() ? v.split(',').map((p) => p.trim()) : [] }), false, 'x, y, ...');
    params.setAttribute('aria-label', `Paramètres de la macro ${m.name}`);
    params.title = 'Les paramètres, séparés par des virgules ; « ... » en dernier rend la macro variadique (__VA_ARGS__).';
    what = h('div', { class: 'm-signature' },
      mono(`m-name-${k}`, m.name || '', (v) => set({ name: v.trim() }), false, 'NOM'),
      h('span', { class: 'm-paren' }, '('), params, h('span', { class: 'm-paren' }, ')'));
    let trial = null;
    const text = codeField({
      key: `m-value-${k}`, value: m.value || '', mode: 'body', multiline: true, rows: 1, context,
      placeholder: m.statement ? 'x = 0;' : '((x) * (x))', label: `Corps de la macro ${m.name}`,
      onCommit: (v) => set({ value: v.replace(/\s+$/, '') }),
      onInput: () => trial?.update(),
    });
    const statement = h('label', { class: 'm-option', title: 'Le corps devient do { … } while (0) : la macro s\'emploie comme une instruction, suivie d\'un point-virgule.' },
      h('input', { type: 'checkbox', 'data-key': `m-statement-${k}`, checked: m.statement ? true : null, onchange: (e) => set({ statement: e.target.checked }) }),
      'Instruction : do { … } while (0)');
    const result = select(`m-result-${k}`, m.statement ? 'none' : m.result || '', RESULTS, (v) => set({ result: v }));
    result.disabled = !!m.statement;
    result.title = 'Ce que rend son appel dans un diagramme, par le bloc « Appeler une macro »';
    trial = m.name ? tryLine(page, src, m, k, text.input) : null;
    body = h('div', { class: 'm-body' }, text,
      h('div', { class: 'm-options' }, statement, h('label', { class: 'm-option' }, 'Son appel rend', result)),
      trial?.el);
  } else {
    what = mono(`m-name-${k}`, m.name || '', (v) => set({ name: v.trim() }), false, 'NOM');
    let unfolded = null;
    const value = codeField({
      key: `m-value-${k}`, value: m.value || '', mode: 'value', context, label: `Valeur de la macro ${m.name}`,
      onCommit: (v) => set({ value: v.trim() }),
      onInput: () => unfolded?.update(),
    });
    unfolded = m.name ? expansionNote(page, src, m, k, value.input) : null;
    body = h('div', { class: 'm-body' }, value, unfolded?.el);
  }

  const [plain, debug] = live || [true, true];
  const compiled = !live ? '' : plain && debug ? 'toujours' : !plain && !debug ? 'jamais' : debug ? 'en Débogage' : 'hors Débogage';
  const button = (key, label, title, onclick, disabled = false) => h('button', {
    class: 'mini', 'data-key': `${key}-${k}`, title, 'aria-label': title, disabled: disabled ? true : null, onclick,
  }, label);
  return h('tr', {
    class: ['m-row', d ? 'm-dir' : isFunction(m) ? 'm-fn' : 'm-def', active ? '' : 'off', live && !plain && !debug ? 'dead' : '', bad ? 'bad' : '',
      flash.row === k && Date.now() < flash.until ? 'flash' : ''].filter(Boolean).join(' '),
    style: `--depth: ${depth}`,
    dataset: { row: String(k), macro: m.name || '' },
  },
  h('td', { class: 'm-active' }, switchable ? h('input', {
    type: 'checkbox', 'data-key': `m-active-${k}`, checked: active ? true : null,
    title: active ? 'Active : écrite dans le code. Décochez pour la désactiver sans la retirer.' : 'Désactivée : écrite en commentaire, elle est sans effet.',
    onchange: (e) => set({ active: e.target.checked }),
  }) : null),
  h('td', { class: 'm-what' }, what),
  h('td', { class: 'm-value' }, body),
  h('td', { class: 'm-desc' }, textInput(`m-desc-${k}`, m.description || '', (v) => set({ description: v.trim() }))),
  h('td', { class: 'm-live', title: compiled === 'jamais' ? 'Dans une branche qu\'aucun mode ne compile' : '' }, compiled),
  h('td', { class: 'm-actions' },
    button('m-up', '↑', 'Monter cette ligne', () => move(src, k, -1), k === 0),
    button('m-down', '↓', 'Descendre cette ligne', () => move(src, k, 1), k === src.list.length - 1),
    button('m-menu', '⋯', 'Insérer dessous, entourer d\'une condition…', (e) => rowMenu(src, k, e.currentTarget)),
    button('m-remove', '×', 'Retirer cette ligne', () => src.change((all) => all.filter((x, j) => j !== k)))));
}

// Ce que voit le texte de la ligne k : la norme du projet, et les macros définies par le projet (et le VI,
// sur la page d'un VI), la dernière définition de chaque nom, la ligne elle-même mise à part.
function macroContext(page, src, k) {
  return () => {
    const m = src.list[k] || {};
    const macros = new Map();
    const add = (list, of, own) => list.forEach((x, j) => {
      if (isDefine(x) && x.name && x.active !== false && !(own && j === k)) macros.set(x.name, { ...x, of });
    });
    if (page.vi) add(projectInfo(page.project)?.macros || [], 'projet', false);
    add(src.list, page.vi ? 'VI' : 'projet', true);
    return { name: m.name, params: m.params, statement: !!m.statement, standard: projectInfo(page.project)?.standard || 'c++17', macros };
  };
}

// Les macros telles que le préprocesseur les voit là où l'on écrit un appel, dans un VI : toutes celles du
// projet, puis celles du VI, chacune si elle est compilée dans le mode choisi (d'après la dernière
// vérification), #undef compris. La ligne k est prise telle qu'on l'écrit : current.
function definitionsFor(page, src, k, debug, current) {
  const byName = new Map();
  const standard = projectInfo(page.project)?.standard || 'c++17';
  byName.set('__cplusplus', { name: '__cplusplus', value: { 'c++20': '202002L', 'c++23': '202302L' }[standard] || '201703L' });
  if (debug) byName.set('FL_DEBUG', { name: 'FL_DEBUG', value: '1' });
  const walk = (list, lives, own) => list.forEach((x, j) => {
    const live = lives?.[j];
    if (live && !live[debug ? 1 : 0]) return;
    const entry = own && j === k ? current : x;
    if (entry.active === false) return;
    if (entry.directive === 'undef') byName.delete(String(entry.name || '').trim());
    else if (isDefine(entry) && entry.name) {
      byName.delete(entry.name);
      byName.set(entry.name, entry);
    }
  });
  if (page.vi) walk(projectInfo(page.project)?.macros || [], proj(page.project).analysis?.macroLive, false);
  walk(src.list, src.lives, true);
  return compileDefs([...byName.values()]);
}

// L'essai d'une macro-fonction : un appel à écrire, et ce qu'il devient, à mesure qu'on écrit l'un ou
// le corps de la macro.
function tryLine(page, src, m, k, bodyInput) {
  const key = `${page.project}|${page.vi || ''}|${m.name}`;
  const fallback = `${m.name}(${(m.params || []).map((p) => (p === '...' ? 'a, b' : p)).join(', ')})`;
  const call = h('input', {
    type: 'text', class: 'field', 'data-key': `m-try-${k}`, value: tries.get(key) ?? fallback, spellcheck: 'false', autocomplete: 'off',
    'aria-label': `Essai de la macro ${m.name}`, title: 'Un appel de la macro, tel qu\'on l\'écrirait dans un nœud de code',
  });
  const out = h('code', { class: 'm-try-out', 'data-key': `m-try-out-${k}`, 'aria-live': 'polite' });
  const error = h('div', { class: 'm-try-error', hidden: true });
  const debug = h('input', { type: 'checkbox', 'data-key': `m-try-debug-${k}`, checked: tryDebug ? true : null });
  const update = () => {
    tries.set(key, call.value);
    debug.checked = tryDebug;
    const defs = definitionsFor(page, src, k, tryDebug, { ...m, value: bodyInput.value });
    const r = expand(call.value, defs);
    out.replaceChildren(highlighted(r.text || ' ', { macros: new Set(defs.keys()) }, { directives: false }));
    error.textContent = r.errors.join(' ; ');
    error.hidden = !r.errors.length;
  };
  call.addEventListener('input', update);
  call.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') e.preventDefault();
  });
  // Le mode est celui de toute la page : chaque essai, chaque valeur dépliée le suit.
  debug.addEventListener('change', () => {
    tryDebug = debug.checked;
    for (const each of shownUpdates) each();
  });
  shownUpdates.push(update);
  update();
  return {
    update,
    el: h('div', { class: 'm-try' },
      h('span', { class: 'm-try-label' }, 'Essai'), call, h('span', { class: 'm-try-arrow', 'aria-hidden': 'true' }, '→'), out,
      h('label', { class: 'm-try-mode', title: 'Lire les macros comme en mode Débogage : FL_DEBUG défini' }, debug, 'Débogage'),
      error),
  };
}

// Sous une macro simple qui en nomme d'autres : sa valeur dépliée, telle qu'elle arrive dans le code.
function expansionNote(page, src, m, k, valueInput) {
  const out = h('code', {});
  const el = h('div', { class: 'm-expands', 'data-key': `m-expands-${k}`, hidden: true }, 'Dépliée : ', out);
  const update = () => {
    const defs = definitionsFor(page, src, k, tryDebug, { ...m, value: valueInput.value });
    const r = expand(m.name, defs);
    const plain = expand(valueInput.value, new Map()).text;
    const shown = !r.errors.length && r.text && r.text !== plain;
    el.hidden = !shown;
    if (shown) out.replaceChildren(highlighted(r.text, {}, { directives: false }));
  };
  shownUpdates.push(update);
  update();
  return { el, update };
}

function render(root) {
  const page = activePage();
  if (!page || page.kind !== 'macros') return;
  root.replaceChildren();
  shownUpdates.length = 0;
  const project = page.project;
  const src = sourceOf(page);
  const sub = page.vi ? `VI « ${page.vi} » du projet « ${project} »` : `Projet « ${project} »`;
  if (!src) {
    // Le VI n'est plus ouvert : la page ne peut plus modifier ses macros.
    root.append(
      h('header', { class: 'page-head' }, h('div', {}, h('h1', {}, page.name), h('p', { class: 'page-sub' }, sub))),
      h('p', { class: 'page-empty' }, 'Ce VI n\'est plus ouvert. ',
        h('button', { class: 'link', onclick: () => openVi(project, page.vi).then(() => openViMacros(pageDoc(page))).catch(reportError) }, 'Le rouvrir'),
        ' pour modifier ses macros.'));
    return;
  }
  const list = src.list;
  const bad = new Set(src.faults.filter((d) => typeof d.macro === 'number').map((d) => d.macro));
  const plus = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    showMenu(r.left, r.bottom + 2, additions(src, -1).slice(4));   // les directives seules
  };

  root.append(
    h('header', { class: 'page-head' },
      h('div', {},
        h('div', { class: 'page-title-line' }, h('h1', {}, page.vi ? 'Macros du VI' : 'Macros'), helpButton('macros', 'les macros')),
        h('p', { class: 'page-sub' }, sub)),
      h('div', { class: 'page-actions' },
        h('button', { class: 'btn primary', 'data-key': 'm-add', onclick: () => insert(src, -1, [newEntry('define', freeName(list, 'MACRO'))], 'name') }, 'Ajouter une macro'),
        h('button', {
          class: 'btn', 'data-key': 'm-add-function',
          onclick: () => insert(src, -1, [newEntry('function', freeName(list, 'FONCTION'))], 'name'),
        }, 'Ajouter une macro-fonction'),
        h('button', { class: 'btn', 'data-key': 'm-add-directive', onclick: plus }, 'Ajouter une directive ▾'),
        page.vi ? h('button', { class: 'btn', 'data-key': 'm-project', onclick: () => openMacros(project) }, 'Macros du projet') : null)));

  if (!list.length) {
    root.append(h('p', { class: 'page-empty' }, page.vi ? 'Aucune macro du VI pour l\'instant.' : 'Aucune macro pour l\'instant.'));
  } else {
    const depth = depths(list);
    root.append(h('table', { class: 'globals macros' },
      h('colgroup', {}, ['c-active', 'c-name', 'c-value', 'c-desc', 'c-live', 'c-actions'].map((c) => h('col', { class: c }))),
      h('thead', {}, h('tr', {},
        h('th', { scope: 'col', title: 'Écrite dans le code, ou en commentaire' }, 'Active'),
        h('th', { scope: 'col' }, 'Macro ou directive'),
        h('th', { scope: 'col', title: 'Vide : la macro est seulement définie, et se teste par defined()' }, 'Valeur, corps ou condition'),
        h('th', { scope: 'col' }, 'À quoi elle sert'),
        h('th', { scope: 'col', title: 'D\'après la dernière vérification : la ligne compte-t-elle, sans puis avec le mode Débogage ?' }, 'Compilée'),
        h('th', { scope: 'col' }, h('span', { class: 'sr-only' }, 'Actions')))),
      h('tbody', {}, list.map((m, k) => row(page, src, m, k, depth[k], src.lives[k], bad.has(k))))));
  }
  if (src.faults.length) root.append(h('ul', { class: 'page-faults' }, src.faults.map((d) => h('li', { class: d.severity }, d.message))));
}
