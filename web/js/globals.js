// globals.js — page « Variables globales » d'un projet : le seul endroit où elles se déclarent.
// Un tableau, une ligne par variable : nom, type, valeur initiale, constante ou non, à quoi elle
// sert, et les VI qui s'en servent. Chaque modification part aussitôt vers globals.json.

import { h, scopeGlyph } from './util.js';
import {
  on, proj, projectInfo, activePage, activeDoc, openVi, openView, showFace, addGlobal, updateGlobal, removeGlobal, globalNameError, reportError, typeNatures,
} from './store.js';
import {
  INT_BASES, typeClass, splitType, makeType, convertValue, parseValue, defaultValue, valueHint, isIntegerType, isUnarrayable,
  hasItem, makeRef, withBase, isReference, isImage, isSound, isDict,
} from './types.js';
import { textInput, select, valueField, rebuild, SHAPES, dictSelects, dictBox } from './fields.js';
import { toast, askConfirm } from './dialogs.js';
import { helpButton } from './help.js';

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
    // Ou la boucle d'un registre (0.20), ou la structure d'événements qui l'écoute (format 46), ou le nœud « Propriétés »
    // de l'IHM qui la vise (format 47).
    const first = doc?.accesses(id)[0] || doc?.registersOn(id)[0]?.node || doc?.firstListener(id) || doc?.propsOn(id)[0];
    if (first) view.focusNode(first.id);
  } catch (err) {
    reportError(err);
  }
}

// Ouvre un VI sur sa face-avant, où la globale a son élément.
async function showOnFace(project, vi) {
  try {
    await openVi(project, vi);
    const doc = activeDoc();
    if (doc) showFace(doc, true);
  } catch (err) {
    reportError(err);
  }
}

// Les VI qui lisent la variable, puis ceux qui y écrivent, d'après la dernière vérification du projet ; les IHM qui la
// montrent : les faces-avant où elle est posée, la vue web qui la lie ; et les VI dont un nœud « Propriétés » de l'IHM la
// vise (format 47).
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
  const faces = analysis.globals?.[g.id]?.faces || [];
  const viewed = analysis.globals?.[g.id]?.view === true;
  // Les VI dont un nœud « Propriétés » de l'IHM la vise (format 47) : il règle les éléments qui la montrent.
  const aimed = analysis.globals?.[g.id]?.aimed || [];
  if (!readers.length && !writers.length && !faces.length && !viewed && !aimed.length) return h('span', { class: 'muted' }, 'pas encore utilisée');
  const links = (names) => names.map((name, i) => [
    i ? ', ' : '',
    h('button', { class: 'link', title: `Ouvrir « ${name} » sur son premier accès à cette variable`, onclick: () => show(project, name, g.id) }, name),
  ]);
  return [
    readers.length ? h('div', {}, 'lue dans ', links(readers)) : null,
    writers.length
      ? h('div', { class: g.const ? 'bad' : null, title: g.const ? 'Une constante ne s\'écrit pas : ces VI sont en erreur.' : null }, 'écrite dans ', links(writers))
      : null,
    faces.length ? h('div', { class: 'g-faces' }, 'sur la face-avant de ', faces.map((name, i) => [
      i ? ', ' : '',
      h('button', { class: 'link', title: `Ouvrir la face-avant de « ${name} », où cette variable a son élément`, onclick: () => showOnFace(project, name) }, name),
    ])) : null,
    viewed ? h('div', { class: 'g-view' }, 'dans ',
      h('button', { class: 'link', title: 'Ouvrir la vue web du projet, qui lie cette variable', onclick: () => openView(project) }, 'la vue web')) : null,
    // Des espaces insécables dans les guillemets : la colonne est étroite, et la ligne se couperait après « « ».
    aimed.length ? h('div', { class: 'g-aimed' }, 'visée par un nœud «\u00a0Propriétés\u00a0» dans ', aimed.map((name, i) => [
      i ? ', ' : '',
      h('button', { class: 'link', title: `Ouvrir « ${name} » sur le nœud « Propriétés » qui règle les éléments de cette variable`, onclick: () => show(project, name, g.id) }, name),
    ])) : null,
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

// Les éléments d'une file d'attente ou d'un notificateur (0.33) : leur type, et leur forme.
function itemCell(project, g, reitem, reshapeItem) {
  const element = splitType(splitType(g.type).item);
  const choose = select('g-item-' + g.id, element.base, typeNatures(project, g.type).items, reitem);
  choose.setAttribute('aria-label', `Type des éléments de « ${g.name} »`);
  const shapes = element.rank > 2 ? [...SHAPES, [String(element.rank), `Tableau à ${element.rank} dimensions`]] : SHAPES;
  const shape = isUnarrayable(element.base) ? null : select('g-item-shape-' + g.id, String(element.rank), shapes, reshapeItem);
  shape?.setAttribute('aria-label', `Forme des éléments de « ${g.name} »`);
  return h('div', { class: 'g-items' }, h('span', { class: 'g-items-of' }, 'de'), choose, shape);
}

// Un dictionnaire (0.56) : sa clé, le type de ses valeurs et leur forme, chaque choix appliqué au type du moment.
function dictCell(project, g, change, retype) {
  const [key, item, form] = dictSelects(g.type, ['g-key-' + g.id, 'g-item-' + g.id, 'g-item-shape-' + g.id],
    (make) => change((now) => (isDict(now.type) ? retype(make(now.type))(now) : {})), typeNatures(project, g.type).items);
  key.setAttribute('aria-label', `Clé de « ${g.name} »`);
  item.setAttribute('aria-label', `Type des valeurs de « ${g.name} »`);
  form?.setAttribute('aria-label', `Forme des valeurs de « ${g.name} »`);
  return dictBox(key, item, form);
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
  // Un type qui n'est plus entier perd sa base d'affichage ; une référence, une image (0.50), qui ne sont jamais des
  // constantes, perdent cette marque, que plus aucune case ne permettrait d'ôter.
  const retype = (type) => (now) => ({
    type, default: convertValue(now.default ?? defaultValue(now.type), type), ...(isIntegerType(type) ? {} : { base: undefined }),
    ...(isReference(type) || isImage(type) || isSound(type) ? { const: undefined } : {}),
  });
  // Une matrice (0.19), une session d'instrument (0.30), une référence (0.33) ne forment pas de tableau :
  // pas de forme. Une file d'attente, un notificateur : à la place, le type de leurs éléments et leur forme.
  const rebase = (b) => change((now) => retype(withBase(b, now.type))(now));
  const reshape = (r) => change((now) => (isUnarrayable(splitType(now.type).base) ? {} : retype(makeType(splitType(now.type).base, Number(r)))(now)));
  const reitem = (b) => change((now) => {
    const t = splitType(now.type);
    return hasItem(t.base) ? retype(makeRef(t.base, withBase(b, t.item)))(now) : {};
  });
  const reshapeItem = (r) => change((now) => {
    const t = splitType(now.type);
    const element = hasItem(t.base) ? splitType(t.item) : null;
    return element && !isUnarrayable(element.base) ? retype(makeRef(t.base, makeType(element.base, Number(r))))(now) : {};
  });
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
      h('td', {}, select('g-type-' + g.id, base, typeNatures(project, g.type).natures, rebase)),
      h('td', {}, hasItem(base) ? itemCell(project, g, reitem, reshapeItem) : base === 'dict' ? dictCell(project, g, change, retype)
        : isUnarrayable(base) ? null : select('g-shape-' + g.id, String(rank), shapes, reshape)),
      h('td', { class: 'g-value', title: valueHint(g.type) || null }, valueField('g-default-' + g.id, g.type, value, ticked, schedule, typed, g.base)),
      // Une référence (0.33) se crée pendant l'exécution : constante, elle resterait non créée. Une image (0.50) n'a
      // pas de valeur à écrire : constante, elle resterait vide.
      h('td', { class: 'g-const' }, isReference(g.type) || isImage(g.type) || isSound(g.type) ? null : constant),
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

  // Ce que sont ces variables, et où elles s'enregistrent : dans l'aide, au « ? » du titre (0.44).
  root.append(
    h('header', { class: 'page-head' },
      h('div', {},
        h('div', { class: 'page-title-line' }, h('h1', {}, 'Variables globales'), helpButton('globales', 'les variables globales')),
        h('p', { class: 'page-sub' }, `Projet « ${project} »`)),
      h('button', { class: 'btn primary', 'data-key': 'g-add', onclick: () => add(project) }, 'Ajouter une variable')));

  if (!globals.length) {
    root.append(h('p', { class: 'page-empty' }, 'Aucune variable globale pour l\'instant.'));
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
}
