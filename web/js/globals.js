// globals.js — page « Variables globales » d'un projet : le seul endroit où elles se déclarent.
// Un tableau, une ligne par variable : nom, type, valeur initiale, constante ou non, à quoi elle
// sert, et les VI qui s'en servent. Chaque modification part aussitôt vers globals.json.

import { h, scopeGlyph } from './util.js';
import {
  on, proj, projectInfo, activePage, activeDoc, openVi, addGlobal, updateGlobal, removeGlobal, globalNameError, reportError,
} from './store.js';
import { BASE_TYPES, INT_BASES, typeClass, splitType, makeType, convertValue, parseValue, defaultValue, valueHint, isIntegerType } from './types.js';
import { textInput, select, valueField, rebuild, SHAPES } from './fields.js';
import { toast, askConfirm } from './dialogs.js';

let view = null;
let pending = 0;
let focusName = null;   // globale qui vient d'être ajoutée : son nom reçoit le focus au prochain rendu

export function initGlobalsPage(diagramView) {
  view = diagramView;
  for (const evt of ['active', 'state', 'analysis']) on(evt, schedule);
}

function schedule() {
  if (pending) return;
  pending = setTimeout(() => {
    pending = 0;
    // La page des macros (0.25) partage cet emplacement : un rendu à vide y suspendrait le champ qui a le focus.
    if (activePage()?.kind !== 'globals') return;
    const root = document.getElementById('page');
    rebuild(root, render);
    if (focusName) {
      const el = root.querySelector(`[data-key="g-name-${focusName}"]`);
      focusName = null;
      if (el) {
        el.focus();
        el.select();
      }
    }
  }, 0);
}

// Montre, dans un VI, le premier accès à une globale.
async function show(project, vi, id) {
  try {
    await openVi(project, vi);
    const doc = activeDoc();
    const first = doc?.accesses(id)[0] || doc?.registersOn(id)[0]?.node;   // ou la boucle d'un registre (0.20)
    if (first) view.focusNode(first.id);
  } catch (err) {
    reportError(err);
  }
}

// Les VI qui lisent la variable, puis ceux qui y écrivent, d'après la dernière vérification du projet.
function usage(project, g, analysis) {
  if (!analysis) return h('span', { class: 'muted' }, 'vérification en cours');
  const readers = [];
  const writers = [];
  for (const [name, vi] of Object.entries(analysis.vis || {})) {
    const v = vi.vars?.[g.id];
    if (!v || v.scope !== 'global') continue;   // une variable du VI peut porter le même identifiant
    if (v.reads) readers.push(name);
    if (v.writes) writers.push(name);
  }
  if (!readers.length && !writers.length) return h('span', { class: 'muted' }, 'pas encore utilisée');
  const links = (names) => names.map((name, i) => [
    i ? ', ' : '',
    h('button', { class: 'link', title: `Ouvrir « ${name} » sur son premier accès à cette variable`, onclick: () => show(project, name, g.id) }, name),
  ]);
  return [
    readers.length ? h('div', {}, 'lue dans ', links(readers)) : null,
    writers.length
      ? h('div', { class: g.const ? 'bad' : null, title: g.const ? 'Une constante ne s\'écrit pas : ces VI sont en erreur.' : null }, 'écrite dans ', links(writers))
      : null,
  ];
}

async function add(project) {
  let k = (projectInfo(project)?.globals || []).length + 1;
  let name = `globale ${k}`;
  while (globalNameError(project, name)) name = `globale ${++k}`;
  try {
    const g = await addGlobal(project, { name, type: 'f64' });
    focusName = g.id;
    schedule();
  } catch (err) {
    reportError(err);
  }
}

function rename(project, g, text) {
  const name = text.trim();
  if (name === g.name) {
    schedule();   // des espaces en trop : le champ reprend le nom tel qu'il est
    return;
  }
  const err = globalNameError(project, name, g.id);
  if (err) {
    toast(err, 'error');
    schedule();
    return;
  }
  updateGlobal(project, g.id, { name }).catch((err) => {
    reportError(err);
    schedule();
  });
}

async function remove(project, g) {
  const yes = await askConfirm({
    title: `Supprimer « ${g.name} » ?`,
    message: 'La variable globale sera retirée du projet. Cette suppression ne s\'annule pas.',
    okLabel: 'Supprimer la variable',
    danger: true,
  });
  if (!yes) return;
  try {
    await removeGlobal(project, g.id);
  } catch (err) {
    reportError(err);
  }
}

function row(project, g, analysis) {
  const change = (patch) => updateGlobal(project, g.id, patch).catch((err) => {
    reportError(err);
    schedule();
  });
  const { base, rank } = splitType(g.type);
  const value = g.default ?? defaultValue(g.type);
  // La page n'est redessinée qu'au retour du serveur : entre-temps, ses champs sont ceux de l'ancien
  // type. Ce qui dépend du type se calcule donc au moment de l'écriture, sur la variable telle qu'elle
  // est alors. La nature et la forme se changent séparément : chacune garde de l'autre ce qui vient
  // peut-être d'être choisi. La valeur convertie part de celle qui vient peut-être d'être saisie.
  // Un type qui n'est plus entier perd sa base d'affichage.
  const retype = (type) => (now) => ({
    type, default: convertValue(now.default ?? defaultValue(now.type), type), ...(isIntegerType(type) ? {} : { base: undefined }),
  });
  // Une matrice (0.19) ne forme pas de tableau : elle n'a pas de forme.
  const rebase = (b) => change((now) => retype(makeType(b, b === 'mat' ? 0 : splitType(now.type).rank))(now));
  const reshape = (r) => change((now) => (splitType(now.type).base === 'mat' ? {} : retype(makeType(splitType(now.type).base, Number(r)))(now)));
  // La valeur saisie se lit de même avec le type du moment. Lue avec celui du champ affiché, « 1 2,5 »
  // saisi aussitôt après le passage à « Tableau » était refusé, et perdu.
  const typed = (text) => change((now) => {
    const parsed = parseValue(now.type, text);
    if (parsed.ok) return { default: parsed.value };
    schedule();   // la saisie ne convient pas à ce type : le champ reprend la valeur enregistrée
    return {};
  });
  const ticked = (v) => change((now) => ({ default: convertValue(v, now.type) }));
  const ident = analysis?.globals?.[g.id]?.ident;
  const shapes = rank > 2 ? [...SHAPES, [String(rank), `Tableau à ${rank} dimensions`]] : SHAPES;

  const constant = h('input', { type: 'checkbox', 'data-key': 'g-const-' + g.id, 'aria-label': `« ${g.name} » est une constante` });
  constant.checked = !!g.const;
  constant.addEventListener('change', () => change({ const: constant.checked }));

  // À quoi elle sert : sous le nom, et en commentaire dans le C++ généré.
  const description = textInput('g-desc-' + g.id, g.description || '', (text) => change({ description: text.trim() }));
  description.classList.add('g-desc');
  description.placeholder = 'À quoi sert-elle ?';
  description.setAttribute('aria-label', `Description de « ${g.name} »`);
  description.title = g.description || 'Reprise en commentaire dans le code C++ généré';

  // Deux lignes par variable : ce qui la définit, puis sa description et son nom en C++.
  return h('tbody', { class: 'g-var' + (g.const ? ' const' : ''), dataset: { global: g.id } },
    h('tr', {},
      h('td', { class: 'g-name' },
        h('div', { class: 'g-name-line' },
          h('span', { class: 'pin-chip ' + typeClass(g.type), title: g.const ? 'Constante' : 'Variable globale' }, scopeGlyph(g.const ? 'const' : 'global', 14)),
          textInput('g-name-' + g.id, g.name, (text) => rename(project, g, text)))),
      h('td', {}, select('g-type-' + g.id, base, BASE_TYPES, rebase)),
      h('td', {}, base === 'mat' ? null : select('g-shape-' + g.id, String(rank), shapes, reshape)),
      h('td', { class: 'g-value', title: valueHint(g.type) || null }, valueField('g-default-' + g.id, g.type, value, ticked, schedule, typed, g.base)),
      h('td', { class: 'g-const' }, constant),
      h('td', { class: 'g-usage', rowspan: '2' }, usage(project, g, analysis)),
      h('td', { class: 'g-actions', rowspan: '2' },
        h('button', { class: 'mini g-delete', title: `Supprimer « ${g.name} »`, 'aria-label': `Supprimer « ${g.name} »`, onclick: () => remove(project, g) }, '×'))),
    h('tr', {},
      h('td', { class: 'g-more', colspan: '5' },
        h('div', { class: 'g-more-line' },
          description,
          // Un entier s'affiche en décimal, en hexadécimal ou en binaire.
          isIntegerType(g.type)
            ? h('label', { class: 'g-base' }, 'Affichage',
              select('g-base-' + g.id, g.base || '', INT_BASES, (b) => change({ base: b || undefined })))
            : null,
          ident ? h('code', { class: 'g-ident', title: 'Son nom dans le code C++ généré' }, ident) : null))));
}

function render(root) {
  // La page des macros (0.25) partage le même emplacement : seule la page affichée y écrit.
  const page = activePage();
  if (!page || page.kind !== 'globals') return;
  root.replaceChildren();
  const project = page.project;
  const globals = projectInfo(project)?.globals || [];
  const analysis = proj(project).analysis;

  root.append(
    h('header', { class: 'page-head' },
      h('div', {},
        h('h1', {}, 'Variables globales'),
        h('p', { class: 'page-sub' }, `Projet « ${project} »`)),
      h('button', { class: 'btn primary', 'data-key': 'g-add', onclick: () => add(project) }, 'Ajouter une variable')),
    h('p', { class: 'page-text' },
      'Elles se déclarent ici, et nulle part ailleurs ; tous les VI du projet les lisent et y écrivent. Dans un VI, posez une variable '
      + 'et choisissez-la dans sa liste, ou prenez-la dans la palette sous « Variables existantes ». Une constante se lit, elle ne s\'écrit pas.'));

  if (!globals.length) {
    root.append(h('p', { class: 'page-empty' },
      'Ce projet n\'a pas encore de variable globale. Ajoutez-en une pour partager une valeur entre plusieurs VI, ou pour donner un nom à une constante du projet.'));
  } else {
    root.append(h('table', { class: 'globals' },
      h('colgroup', {}, ['c-name', 'c-type', 'c-shape', 'c-value', 'c-const', 'c-usage', 'c-actions'].map((c) => h('col', { class: c }))),
      h('thead', {}, h('tr', {},
        h('th', { scope: 'col' }, 'Nom'),
        h('th', { scope: 'col' }, 'Type'),
        h('th', { scope: 'col' }, 'Forme'),
        h('th', { scope: 'col' }, 'Valeur initiale'),
        h('th', { scope: 'col', title: 'Lecture seule : sa valeur est celle déclarée ici' }, 'Constante'),
        h('th', { scope: 'col' }, 'Utilisation'),
        h('th', { scope: 'col' }, h('span', { class: 'sr-only' }, 'Actions')))),
      globals.map((g) => row(project, g, analysis))));
  }
  root.append(h('p', { class: 'page-note' },
    'Chaque modification est enregistrée aussitôt dans ', h('code', {}, 'globals.json'), ', à la racine du projet : elle ne passe ni par « Enregistrer » ni par « Annuler ».'));
}
