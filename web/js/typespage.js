// typespage.js — page « Types » d'un projet (0.38) : le seul endroit où ses clusters se déclarent.
// Un cluster réunit des champs sous un nom ; il devient une struct dans le code C++ généré. Une carte par
// type : son nom, à quoi il sert, puis ses champs, un par ligne (nom, type, forme, valeur initiale,
// description). Chaque modification part aussitôt vers types.json.
// Depuis la 0.39, ses énumérations aussi : une liste de noms, chacun valant un entier ; un enum class dans le
// code C++. Leur carte a une ligne par valeur : nom, entier, description.
// Depuis la 0.41, ses classes : leurs attributs, comme les champs d'un cluster, chacun public ou privé ; puis leurs
// membres, des diagrammes rangés sous la classe (méthodes, constructeur, destructeur), qui s'ouvrent comme des VI.
// Depuis la 0.44, leur héritage : une classe de base, des interfaces, des attributs et des méthodes protégés, des
// méthodes virtuelles et virtuelles pures ; et les interfaces elles-mêmes, des classes sans attribut. La page ne dit
// plus ce que sont ces notions : son bouton « ? » ouvre l'aide, et le survol des colonnes dit ce qu'elles règlent.
// Depuis la 0.47, les membres de classe : la sorte d'un attribut (de l'objet, de la classe, constante) et d'une méthode
// (de l'objet, constante, de la classe) ; une classe finale, ou à instance unique.

import { h } from './util.js';
import { heldIn } from './held.js';
import {
  on, proj, projectInfo, activePage, openVi, changeTypes, projectTypes, namedChoices, docs, reportError, classMembers, memberKey, createMember, deleteVi,
  saveDoc, loadState, scheduleCheck, createAccessor, createOverload, memberShown, memberFunction, createOperator, typeIds, typesWritten,
} from './store.js';
import { api } from './api.js';
import {
  ITEM_TYPES, typeClass, splitType, makeType, convertValue, parseValue, defaultValue, valueHint, isUnarrayable, withBase, isTypeName, TYPE_NAME_RULE,
  namedOf, isCluster, isHandle, typeAbbr, isDict, isClassName,
} from './types.js';
import { textInput, select, valueField, rebuild, shapesFor, dictSelects, dictBox } from './fields.js';
import { toast, askConfirm, askText, showMenu } from './dialogs.js';
import { helpButton } from './help.js';
import { classAncestors, classInterfaces, memberAccess, OPERATORS, operatorOf, fieldKind, methodKind } from './blocks.js';
import { createOverride, openLibrary, ensureSignalType } from './store.js';

let pending = 0;
let focusKey = null;   // champ à saisir au prochain rendu : le nom d'un type ou d'un champ qui vient d'être ajouté
// Les accesseurs créés ou supprimés d'un clic (0.43) que la dernière vérification ne connaît pas encore : la case garde
// l'état demandé jusqu'à la suivante. Clé : projet/classe/attribut/sorte ; valeur : { name, gone }.
const pendingAccessors = new Map();
// Ce que la page vient d'ajouter à un type, champ ou valeur, et que rien n'a encore pu désigner (partId, namePart) ; vrai s'il a
// retrouvé, sous son nom d'office, l'identifiant d'un disparu. Clé : projet/type/identifiant.
const fresh = new Map();
const partKey = (project, tid, id) => `${project}/${tid}/${id}`;

export function initTypesPage() {
  for (const evt of ['active', 'state', 'analysis']) on(evt, schedule);
  on('active', () => fresh.clear());   // un diagramme, une vue, la page des globales peuvent le désigner
}

function schedule() {
  if (pending) return;
  pending = setTimeout(function draw() {
    const root = document.getElementById('page');
    if (heldIn(root, draw)) return;
    pending = 0;
    if (activePage()?.kind !== 'types') return;   // les pages des globales et des macros ont leur propre rendu
    rebuild(root, render);
    if (focusKey) {
      const el = root.querySelector(`[data-key="${focusKey}"]`);
      focusKey = null;
      if (el) {
        el.focus();
        el.select();
      }
    }
  }, 0);
}

// Une écriture : la liste des types, changée par compute. Un refus du serveur est dit, et la page reprend
// ce qui est enregistré. Rend vrai si c'est écrit.
function write(project, compute) {
  return changeTypes(project, compute).then(() => true, (err) => {
    reportError(err);
    schedule();
    return false;
  });
}

// Le type d'identifiant id, changé par patch (des champs, ou une fonction du type tel qu'il est alors).
function patchType(project, id, patch) {
  // La valeur initiale d'un champ peut désigner ce qu'on vient d'ajouter à un autre type, une énumération.
  for (const key of fresh.keys()) if (!key.startsWith(partKey(project, id, ''))) fresh.delete(key);
  return write(project, (types) => types.map((t) => (t.id === id ? { ...t, ...(typeof patch === 'function' ? patch(t) : patch) } : t)));
}
// Un de ses champs, celui que montre une ligne de la page (row).
const patchField = (project, id, row, patch) => patchType(project, id, (t) => ({
  fields: t.fields.map((f) => (f.id === row.id ? clean({ ...f, ...(typeof patch === 'function' ? patch(f) : patch) }) : f)),
}));

// Un champ tel qu'il s'enregistre : sans valeur initiale quand elle est celle de son type, sans description vide.
function clean(f) {
  const out = { id: f.id, name: f.name, type: f.type };
  const zero = JSON.stringify(defaultValue(f.type));
  if (f.default !== undefined && f.default !== null && JSON.stringify(f.default) !== zero) out.default = f.default;
  if (f.description) out.description = f.description;
  if (f.access === 'public' || f.access === 'protected') out.access = f.access;   // un attribut public (0.41) ou protégé (0.44) d'une classe
  if (f.const) out.const = true;   // une constante de classe (0.47)
  else if (f.static) out.static = true;   // un attribut de classe
  return out;
}

// L'identifiant d'un champ, d'une valeur qui s'ajoute à un type (now) sous ce nom : celui qu'a laissé le dernier de ce nom, sinon
// un qui n'a pas servi. Un nœud, une constante, une vue, un autre type nomment encore ce qu'on a retiré : son identifiant, donné
// à un autre, leur ferait montrer celui-ci sans le dire.
function partId(project, now, name) {
  const here = idsOf(now);
  const left = typeIds(project, now).left(name, here);
  const id = left || typeIds(project, now).next(here);
  fresh.set(partKey(project, now.id, id), !!left);
  return id;
}
const idsOf = (t) => new Set((t.values || t.fields).map((o) => o.id));

// Le champ, la valeur que montre une ligne de la page (row) prend un nom. Ce qu'on vient d'ajouter reprend l'identifiant qu'a
// laissé le dernier de ce nom : ce qui désignait celui qu'on avait retiré s'y rétablit. Et s'il en avait retrouvé un sous son
// nom d'office, il le rend.
function namePart(project, t, row, name) {
  const was = row.id;
  patchType(project, t.id, (now) => {
    const key = partKey(project, t.id, was);
    const left = fresh.has(key) ? typeIds(project, now).left(name, idsOf(now)) : null;
    const id = left || (fresh.get(key) ? typeIds(project, now).next(idsOf(now)) : was);
    if (!left && fresh.has(key)) fresh.set(partKey(project, t.id, id), false);
    row.id = id;   // ce qu'on fait sur la ligne avant que la page se redessine porte encore sur lui
    const list = now.values ? 'values' : 'fields';
    return { [list]: now[list].map((o) => (o.id === was ? { ...o, id, name } : o)) };
  }).then((written) => {
    if (!written) row.id = was;
    if (row.id === was) return;
    // La page va se redessiner : le curseur retrouve sa case sous le nouvel identifiant.
    for (const el of document.querySelectorAll(`#page [data-key$="-${t.id}-${was}"]`)) el.dataset.key = el.dataset.key.slice(0, -was.length) + row.id;
  });
}

function freeName(taken, stem) {
  let k = taken.size + 1;
  while (taken.has(`${stem} ${k}`)) k++;
  return `${stem} ${k}`;
}

// kind : « cluster », ou « enum » pour une énumération (0.39), qui naît avec deux valeurs, ou « class » pour une
// classe (0.41), qui naît sans attribut ni membre, ou « interface » (0.44), une classe qui le dit.
async function addType(project, kind = 'cluster') {
  let created = null;
  await write(project, (types) => {
    const stem = kind === 'class' ? 'Classe' : kind === 'interface' ? 'Interface' : 'Type';
    const id = typeIds(project).next(new Set(types.map((t) => t.id)));
    const base = { id, kind: kind === 'interface' ? 'class' : kind, name: freeName(new Set(types.map((t) => t.name)), stem) };
    created = kind === 'enum'
      ? { ...base, values: [{ id: 'v1', name: 'valeur 1', value: 0 }, { id: 'v2', name: 'valeur 2', value: 1 }] }
      : kind === 'class' ? { ...base, fields: [] }
        : kind === 'interface' ? { ...base, interface: true, fields: [] }
          : { ...base, fields: [{ id: 'f1', name: 'champ 1', type: 'f64' }] };
    return [...types, created];
  });
  if (created) {
    focusKey = 't-name-' + created.id;
    schedule();
  }
}

// La première lettre d'un nom de type est une majuscule : celle que l'on a saisie en minuscule le devient,
// accentuée ou non (« état » donne « État », 0.39).
const capitalized = (text) => text.replace(/^\p{Ll}/u, (c) => c.toLocaleUpperCase('fr'));

function renameType(project, t, text) {
  const name = capitalized(text.trim().replace(/\s+/g, ' '));
  if (name === t.name) {
    schedule();
    return;
  }
  const error = !name ? 'Saisissez un nom.'
    : !isTypeName(name) ? `« ${name} » ne convient pas. ${TYPE_NAME_RULE}`
      : projectTypes(project).some((o) => o.id !== t.id && o.name === name) ? `Un type nommé « ${name} » existe déjà dans ce projet.` : null;
  if (error) {
    toast(error, 'error');
    schedule();
    return;
  }
  patchType(project, t.id, { name });
}

// Les VI ouverts qui emploient ce type, enregistrés ou non : le serveur ne connaît que les fichiers. Les membres d'une
// classe (0.41) partent avec elle : ils ne comptent pas.
const CLASS_NODES = ['new', 'invoke', 'delete', 'self'];
function openUsers(project, name) {
  const users = [];
  for (const d of docs()) {
    if (d.project !== project || d.cls === name) continue;
    const inVars = d.variables.some((v) => namedOf(v.type) === name);
    let inNodes = false;
    for (const e of d.index().nodes.values()) {
      const n = e.node;
      if ((n.type === 'bundle' || n.type === 'unbundle' || n.type === 'enum' || n.type === 'toenum' || CLASS_NODES.includes(n.type)) && n.props?.type === name) inNodes = true;
      if (n.type === 'case' && n.props?.selector === 'enum' && n.props?.type === name) inNodes = true;
      if (n.type === 'code') inNodes = inNodes || [...(n.props?.inputs || []), ...(n.props?.outputs || [])].some((p) => namedOf(p.type) === name);
    }
    if (inVars || inNodes) users.push(d.name);
  }
  return users;
}

// Le type de ce nom en contient-il un autre, par un champ, directement ou non ?
function contains(project, name, inner) {
  const seen = new Set();
  const todo = [name];
  while (todo.length) {
    const current = todo.pop();
    const t = projectTypes(project).find((o) => o.name === current);
    for (const f of t?.fields || []) {   // une énumération n'a pas de champs : elle ne contient rien
      const used = namedOf(f.type);
      if (!used || seen.has(used)) continue;
      if (used === inner) return true;
      seen.add(used);
      todo.push(used);
    }
  }
  return false;
}

async function removeType(project, t) {
  // Ce qui l'emploie encore et que l'éditeur connaît : un champ d'un autre type, une globale, un VI ouvert.
  // Le serveur dira le reste : un VI enregistré qui n'est pas ouvert.
  const holder = projectTypes(project).find((o) => o.id !== t.id && (o.fields || []).some((f) => namedOf(f.type) === t.name));
  const field = holder?.fields.find((f) => namedOf(f.type) === t.name);
  const global = (projectInfo(project)?.globals || []).find((g) => namedOf(g.type) === t.name);
  const users = openUsers(project, t.name);
  const heir = projectTypes(project).find((o) => o.id !== t.id && (o.base === t.name || (o.interfaces || []).includes(t.name)));
  const user = holder ? `le champ « ${field.name} » du type « ${holder.name} »` : global ? `la variable globale « ${global.name} »`
    : heir ? `la classe « ${heir.name} », qui ${heir.base === t.name ? 'en hérite' : 'l\'implémente'}`
      : users.length ? `le VI « ${users[0]} »` : null;
  if (user) {
    toast(`Le type « ${t.name} » est encore employé par ${user}.`, 'error');
    return;
  }
  const yes = await askConfirm({
    title: `Supprimer ${t.interface ? 'l\'interface' : t.kind === 'class' ? 'la classe' : 'le type'} « ${t.name} » ?`,
    message: t.kind === 'class'
      ? `${t.interface ? 'L\'interface' : 'La classe'} sera retirée du projet${t.interface ? '' : ', avec ses attributs'} ; le dossier de ses membres ira dans la corbeille du workspace. Cette suppression ne s'annule pas.`
      : `Le type sera retiré du projet, avec ses ${t.kind === 'enum' ? 'valeurs' : 'champs'}. Cette suppression ne s'annule pas.`,
    okLabel: t.interface ? 'Supprimer l\'interface' : t.kind === 'class' ? 'Supprimer la classe' : 'Supprimer le type',
    danger: true,
  });
  if (yes) write(project, (types) => types.filter((o) => o.id !== t.id));
}

function addField(project, t) {
  let created = null;
  patchType(project, t.id, (now) => {
    const name = freeName(new Set(now.fields.map((f) => f.name)), t.kind === 'class' ? 'attribut' : 'champ');
    created = { id: partId(project, now, name), name, type: 'f64' };
    return { fields: [...now.fields, created] };
  }).then(() => {
    if (!created) return;
    focusKey = `f-name-${t.id}-${created.id}`;
    schedule();
  });
}

function renameField(project, t, f, text) {
  const name = text.trim();
  if (name === f.name) {
    schedule();
    return;
  }
  const error = !name ? 'Saisissez un nom.' : t.fields.some((o) => o.id !== f.id && o.name === name)
    ? (t.kind === 'class' ? `La classe « ${t.name} » a déjà un attribut « ${name} ».` : `Le type « ${t.name} » a déjà un champ « ${name} ».`) : null;
  if (error) {
    toast(error, 'error');
    schedule();
    return;
  }
  namePart(project, t, f, name);
}

const moveField = (project, t, f, step) => patchType(project, t.id, (now) => {
  const fields = [...now.fields];
  const i = fields.findIndex((o) => o.id === f.id);
  const j = i + step;
  if (i < 0 || j < 0 || j >= fields.length) return {};
  [fields[i], fields[j]] = [fields[j], fields[i]];
  return { fields };
});

// Les VI qui emploient le type, d'après la dernière vérification du projet : une variable, une broche. Pas les membres
// d'une classe (0.41), qui l'emploient tous.
function usage(project, t, analysis) {
  if (!analysis) return h('span', { class: 'muted' }, 'vérification en cours');
  const users = [];
  for (const [name, vi] of Object.entries(analysis.vis || {})) {
    if (name.startsWith(t.name + ':')) continue;
    const inVars = Object.values(vi.vars || {}).some((v) => namedOf(v.type) === t.name);
    const inPins = Object.values(vi.pins || {}).some((type) => namedOf(type) === t.name);
    if (inVars || inPins) users.push(name);
  }
  const fields = projectTypes(project).filter((o) => o.id !== t.id && (o.fields || []).some((f) => namedOf(f.type) === t.name)).map((o) => o.name);
  const globals = (projectInfo(project)?.globals || []).filter((g) => namedOf(g.type) === t.name).map((g) => g.name);
  // L'héritage (0.44) : les classes qui en dérivent, ou qui implémentent l'interface.
  const heirs = projectTypes(project).filter((o) => o.id !== t.id && (o.base === t.name || (o.interfaces || []).includes(t.name))).map((o) => o.name);
  if (!users.length && !fields.length && !globals.length && !heirs.length) return h('span', { class: 'muted' }, 'pas encore employé');
  return [
    heirs.length ? h('span', {}, `${t.interface ? 'implémentée par' : 'base de'} ${heirs.map((n) => `« ${n} »`).join(', ')}${users.length || fields.length || globals.length ? ' ; ' : ''}`) : null,
    users.length ? h('span', {}, 'employé dans ', users.map((name, i) => [
      i ? ', ' : '',
      h('button', { class: 'link', title: `Ouvrir « ${name} »`, onclick: () => openVi(project, name).catch(reportError) }, name),
    ])) : null,
    fields.length ? h('span', {}, `${users.length ? ' ; ' : ''}champ de ${fields.map((n) => `« ${n} »`).join(', ')}`) : null,
    globals.length ? h('span', {}, `${users.length || fields.length ? ' ; ' : ''}globale ${globals.map((n) => `« ${n} »`).join(', ')}`) : null,
  ];
}

function fieldRow(project, t, f, k, idents) {
  const change = (patch) => patchField(project, t.id, f, patch);
  const { base, rank } = splitType(f.type);
  const key = (what) => `f-${what}-${t.id}-${f.id}`;
  // Comme sur la page des globales : ce qui dépend du type se calcule au moment de l'écriture, sur le champ
  // tel qu'il est alors.
  const retype = (type) => (now) => ({ type, default: convertValue(now.default ?? defaultValue(now.type), type) });
  const rebase = (b) => change((now) => retype(withBase(b, now.type))(now));
  const reshape = (r) => change((now) => (isUnarrayable(splitType(now.type).base) ? {} : retype(makeType(splitType(now.type).base, Number(r)))(now)));
  const typed = (text) => change((now) => {
    const parsed = parseValue(now.type, text);
    if (parsed.ok) return { default: parsed.value };
    schedule();
    return {};
  });
  const ticked = (v) => change((now) => ({ default: convertValue(v, now.type) }));
  // Les valeurs qu'un champ peut être : celles de base, et les autres types du projet, sauf ceux qui
  // contiennent déjà celui-ci : un cluster ne peut pas se contenir lui-même. Un cluster ne contient pas d'objet ; un
  // attribut d'une classe (0.41) peut en être un, de n'importe quelle classe, la sienne comprise.
  const attribute = t.kind === 'class';
  const natures = [...ITEM_TYPES,
    ...namedChoices(project, isTypeName(base) ? base : null, attribute ? null : 'value')
      .filter(([name]) => attribute || (name !== t.name && !contains(project, name, t.name)))];
  // Un dictionnaire (0.56) parmi les types du champ ; ses valeurs, des valeurs de ces types, sans objet.
  const values = natures.filter(([name]) => !isClassName(name));
  const element = base === 'dict' ? splitType(splitType(f.type).item).base : null;
  if (isTypeName(element) && !values.some(([name]) => name === element)) values.push(...namedChoices(project, element, 'value').filter(([name]) => name === element));
  natures.splice(natures.findIndex(([v]) => v === 'image'), 0, ['dict', 'Dictionnaire']);

  const name = textInput(key('name'), f.name, (text) => renameField(project, t, f, text));
  name.setAttribute('aria-label', `Nom du champ ${k + 1} de « ${t.name} »`);
  const type = select(key('type'), base, natures, rebase);
  type.setAttribute('aria-label', `Type du champ « ${f.name} »`);
  let shape = isUnarrayable(base) ? null : select(key('shape'), String(rank), shapesFor(rank), reshape);
  shape?.setAttribute('aria-label', `Forme du champ « ${f.name} »`);
  if (base === 'dict') {
    // Sa clé, le type de ses valeurs et leur forme, chaque choix appliqué au type du moment.
    const [chooseKey, choose, form] = dictSelects(f.type, [key('key'), key('item'), key('item-shape')],
      (make) => change((now) => (isDict(now.type) ? retype(make(now.type))(now) : {})), values);
    chooseKey.setAttribute('aria-label', `Clé du champ « ${f.name} »`);
    choose.setAttribute('aria-label', `Type des valeurs du champ « ${f.name} »`);
    form?.setAttribute('aria-label', `Forme des valeurs du champ « ${f.name} »`);
    shape = dictBox(chooseKey, choose, form);
  }
  const description = textInput(key('desc'), f.description || '', (text) => change({ description: text.trim() }));
  description.classList.add('g-desc');
  description.placeholder = 'À quoi sert-il ?';
  description.setAttribute('aria-label', `Description du champ « ${f.name} »`);
  const ident = idents?.fields?.[f.id];
  const last = t.fields.length - 1;
  // Un attribut (0.41) : public, ou privé, ce qu'il est sans rien dire ; protégé depuis la 0.44.
  const open = attribute ? select(key('scope'), f.access === 'public' || f.access === 'protected' ? f.access : 'private',
    [['public', 'public'], ['protected', 'protégé'], ['private', 'privé']], (v) => change({ access: v === 'private' ? undefined : v })) : null;
  open?.setAttribute('aria-label', `Portée de l'attribut « ${f.name} »`);
  if (open) open.title = SCOPE_TIP.field;
  // Sa sorte (0.47) : de chaque objet, de la classe (un seul pour toute la classe), ou constante de la classe.
  const sort = attribute ? select(key('kind'), fieldKind(f), [['object', 'de l\'objet'], ['static', 'de classe'], ['const', 'constante']],
    (v) => change({ static: v === 'static' ? true : undefined, const: v === 'const' ? true : undefined })) : null;
  sort?.setAttribute('aria-label', `Sorte de l'attribut « ${f.name} »`);
  if (sort) sort.title = SCOPE_TIP.kind;
  const wide = fieldKind(f) !== 'object';
  return h('tr', { class: 't-field', dataset: { field: f.id } },
    h('td', { class: 't-fname' },
      h('div', { class: 'g-name-line' }, h('span', { class: 'pin-chip ' + typeClass(f.type), title: attribute ? 'Attribut' : 'Champ' }), name)),
    h('td', {}, type),
    h('td', {}, shape),
    h('td', { class: 'g-value', title: valueHint(f.type) || null },
      valueField(key('default'), f.type, f.default ?? defaultValue(f.type), ticked, schedule, isCluster(f.type) || isHandle(f.type) ? null : typed)),
    attribute ? h('td', { class: 't-fkind' }, sort) : null,
    attribute ? h('td', { class: 't-fscope' }, open) : null,
    attribute ? h('td', { class: 't-faccess' }, wide ? h('span', { class: 'muted', title: '« Propriétés de la classe » le lit' + (f.const ? '' : ' et l\'écrit') + ', sans accesseur' }, '—')
      : [accessorLine(project, t, f, 'get', idents), accessorLine(project, t, f, 'set', idents)]) : null,
    h('td', { class: 't-fdesc' }, h('div', { class: 't-fdesc-line' }, description,
      ident && ident !== f.name ? h('code', { class: 'g-ident', title: `Son nom dans le code C++ généré : ${ident}` }, ident) : null)),
    h('td', { class: 't-factions' },
      h('button', { class: 'mini', 'data-key': key('up'), disabled: k === 0 ? true : null, title: 'Monter ce champ', 'aria-label': `Monter le champ « ${f.name} »`,
        onclick: () => moveField(project, t, f, -1) }, '↑'),
      h('button', { class: 'mini', 'data-key': key('down'), disabled: k === last ? true : null, title: 'Descendre ce champ', 'aria-label': `Descendre le champ « ${f.name} »`,
        onclick: () => moveField(project, t, f, 1) }, '↓'),
      h('button', {
        class: 'mini g-delete', 'data-key': key('delete'), disabled: last === 0 && !attribute ? true : null,
        title: last === 0 && !attribute ? 'Un cluster garde au moins un champ' : `Supprimer ${attribute ? 'l\'attribut' : 'le champ'} « ${f.name} »`,
        'aria-label': `Supprimer ${attribute ? 'l\'attribut' : 'le champ'} « ${f.name} »`,
        onclick: () => removeField(project, t, f, idents),
      }, '×')));
}

// Retire un champ, ou un attribut (0.41). Ses accesseurs (0.43) partent avec lui, après confirmation : sans l'attribut
// qu'ils lisent et écrivent, ils seraient en erreur.
async function removeField(project, t, f, idents) {
  const known = t.kind === 'class' ? idents?.accessors?.[f.id] || {} : {};
  const names = [known.get, known.set].filter(Boolean);
  if (names.length) {
    const two = names.length === 2;
    const yes = await askConfirm({
      title: `Supprimer l'attribut « ${f.name} » ?`,
      message: `${two ? 'Ses accesseurs' : 'Son accesseur'}, ${names.map((n) => `« ${n} »`).join(' et ')}, ${two ? 'seront supprimés' : 'sera supprimé'} avec lui : `
        + `${two ? 'leurs fichiers vont' : 'son fichier va'} dans la corbeille du workspace (le dossier « .corbeille »).`,
      okLabel: two ? 'Supprimer l\'attribut et ses accesseurs' : 'Supprimer l\'attribut et son accesseur',
      danger: true,
    });
    if (!yes) return;
  }
  await patchType(project, t.id, (now) => ({ fields: now.fields.filter((o) => o.id !== f.id) }));
  if (projectTypes(project).find((o) => o.id === t.id)?.fields?.some((o) => o.id === f.id)) return;   // refusé : le serveur l'a dit
  for (const name of names) await deleteVi(project, memberKey(t.name, name)).catch(reportError);
}

// --- Accesseurs (0.43) ---------------------------------------------------------------------------

const ACCESSOR_WORD = { get: 'getter', set: 'setter' };
// Le nom que le serveur donnera à l'accesseur créé : « get_ » ou « set_ », puis le nom de l'attribut, ses espaces et les
// caractères qu'un nom de fichier n'admet pas changés en « _ » (accessorName, dans model.cpp).
const accessorName = (field, kind) => `${kind}_${field.split(/[ <>:"/\\|?*\x00-\x1f]+/).filter(Boolean).join('_')}`;

// Une case de la colonne « Getter et setter » : cochée, l'accesseur existe, et son nom ouvre son diagramme ; décochée,
// le nom qu'aura celui qu'elle crée. Sans vérification du projet, on ne sait pas : la case attend.
function accessorLine(project, t, f, kind, idents) {
  const k = `${project}/${t.id}/${f.id}/${kind}`;
  const known = idents?.accessors?.[f.id]?.[kind] || null;
  const asked = pendingAccessors.get(k);
  if (asked && (asked.gone ? known !== asked.name : known === asked.name)) pendingAccessors.delete(k);   // la vérification le sait
  const still = pendingAccessors.get(k);
  const name = still ? (still.gone ? null : still.name) : known;
  const ready = !!idents;
  const key = `f-${kind}-${t.id}-${f.id}`;
  const proposed = accessorName(f.name, kind);
  const box = h('input', {
    type: 'checkbox', class: 't-accessor', 'data-key': key, checked: name ? true : null, disabled: ready ? null : true,
    'aria-label': `${kind === 'get' ? 'Getter' : 'Setter'} de l'attribut « ${f.name} »`,
    title: !ready ? 'Vérification du projet en cours' : name ? `Décochez pour supprimer « ${name} »` : `Cochez pour créer le ${ACCESSOR_WORD[kind]} « ${proposed} »`,
    onchange: (e) => (e.target.checked ? addAccessor(project, t, f, kind) : removeAccessor(project, t, f, kind, name)),
  });
  const label = name
    ? h('button', { class: 'link g-accessor', 'data-key': key + '-open', title: `Ouvrir « ${name} », le ${ACCESSOR_WORD[kind]} de « ${f.name} »`,
      onclick: () => openVi(project, memberKey(t.name, name)).catch(reportError) }, name)
    : h('span', { class: 'g-accessor muted', 'data-key': key + '-name' }, proposed);
  return h('div', { class: 't-accessor-line' }, box, label);
}

async function addAccessor(project, t, f, kind) {
  await typesWritten(project);   // l'attribut vient peut-être de changer d'identifiant avec son nom (namePart)
  fresh.clear();                 // et l'accesseur le désigne
  const k = `${project}/${t.id}/${f.id}/${kind}`;
  pendingAccessors.set(k, { name: accessorName(f.name, kind), gone: false });
  try {
    const name = await createAccessor(project, t.name, f.id, kind);
    pendingAccessors.set(k, { name, gone: false });
  } catch (err) {
    pendingAccessors.delete(k);
    reportError(err);
  }
  schedule();
}

async function removeAccessor(project, t, f, kind, name) {
  const k = `${project}/${t.id}/${f.id}/${kind}`;
  const open = f.access === 'public';
  const verb = kind === 'get' ? 'lire' : 'écrire';
  const yes = await askConfirm({
    title: `Supprimer le ${ACCESSOR_WORD[kind]} « ${name} » ?`,
    message: 'Son fichier va dans la corbeille du workspace (le dossier « .corbeille »). Hors de la classe, « Propriétés » '
      + (open ? `${kind === 'get' ? 'lira' : 'écrira'} « ${f.name} » directement, l'attribut étant public` : `ne pourra plus ${verb} « ${f.name} », qui est privé`)
      + ' ; les nœuds « Méthode » qui l\'appellent signaleront une erreur.',
    okLabel: 'Supprimer',
    danger: true,
  });
  if (!yes) {
    schedule();
    return;
  }
  pendingAccessors.set(k, { name, gone: true });
  await deleteVi(project, memberKey(t.name, name)).catch((err) => {
    pendingAccessors.delete(k);
    reportError(err);
  });
  schedule();
}

// --- Classes (0.41) --------------------------------------------------------------------------------

const ROLE_WORD = { constructor: 'constructeur', destructor: 'destructeur', method: 'méthode' };
const ROLE_GLYPH = { constructor: '+', destructor: '×', method: 'ƒ' };
// Ce que règlent la portée et la virtualité, au survol de leurs colonnes et de leurs listes (0.44).
const SCOPE_TIP = {
  field: 'Public : il se lit et s\'écrit partout. Protégé : dans les membres de la classe et des classes qui en dérivent. Privé : dans les seuls membres de la classe ; ailleurs, par ses accesseurs.',
  member: 'Publique : partout. Protégée : dans les membres de la classe et des classes qui en dérivent. Privée : dans les seuls membres de la classe.',
  virtual: 'Virtuelle : une classe dérivée peut la redéfinir, et l\'appel exécute celle de la classe de l\'objet. Pure : elle n\'a pas de code, et la classe devient abstraite.',
  // 0.47
  kind: 'De l\'objet : chaque objet a le sien. De classe : un seul pour toute la classe, que « Propriétés de la classe » lit et écrit sans objet. '
    + 'Constante : de classe, et elle ne s\'écrit pas.',
  role: 'Méthode constante : elle ne change pas l\'objet. Méthode de classe : elle s\'exécute sans objet, « Méthode » l\'appelle sans rien câbler.',
};

// Un membre change de portée ou de virtualité (0.44, patch : { access }, { virtual, pure }) : le diagramme ouvert d'abord,
// enregistré aussitôt ; sinon son fichier.
async function setMemberFlags(project, t, m, patch) {
  const key = memberKey(t.name, m.name);
  const doc = docs().find((d) => d.project === project && d.name === key);
  if (doc) {
    if ('access' in patch) {
      doc.isPrivate = patch.access === 'private';
      doc.isProtected = patch.access === 'protected';
    }
    if ('virtual' in patch) {
      doc.isPure = !!patch.pure;
      doc.isVirtual = !!patch.pure || !!patch.virtual;
    }
    if ('kind' in patch) {   // 0.47
      doc.isStatic = patch.kind === 'static';
      doc.isConst = patch.kind === 'const';
    }
    doc.dirty = true;
    await saveDoc(doc);
  } else {
    const data = await api.vi(project, key);
    const vi = typeof data === 'string' ? JSON.parse(data) : data;
    if ('access' in patch) {
      if (patch.access === 'public') delete vi.access;
      else vi.access = patch.access;
    }
    if ('virtual' in patch) {
      delete vi.virtual;
      delete vi.pure;
      if (patch.pure) vi.pure = true;
      else if (patch.virtual) vi.virtual = true;
    }
    if ('kind' in patch) {   // 0.47
      delete vi.static;
      delete vi.const;
      if (patch.kind === 'static') vi.static = true;
      else if (patch.kind === 'const') vi.const = true;
    }
    await api.saveVi(project, key, vi);
  }
  await loadState();
  scheduleCheck(project, 0);
}

async function addMember(project, t, role) {
  const taken = classMembers(project, t.name).map((m) => m.name.toLowerCase());
  let name = role === 'constructor' ? 'Constructeur' : role === 'destructor' ? 'Destructeur' : null;
  // Plusieurs constructeurs (0.45) : « Constructeur (2) », le premier nom libre.
  for (let k = 2; role === 'constructor' && taken.includes(name.toLowerCase()); k++) name = `Constructeur (${k})`;
  if (!name) {
    name = await askText({
      title: `Nouvelle méthode de « ${t.name} »`,
      label: 'Nom de la méthode',
      value: freeName(new Set(classMembers(project, t.name).map((m) => m.name)), 'méthode'),
      okLabel: 'Créer',
      validate: (v) => (!v.trim() ? 'Saisissez un nom.' : /[<>:"/\\|?*]/.test(v) ? 'Un nom de membre ne contient aucun de ces caractères : < > : " / \\ | ? *'
        : taken.includes(v.trim().toLowerCase()) ? `La classe « ${t.name} » a déjà un membre de ce nom.` : null),
    });
    if (!name) return;
    name = name.trim();
  }
  await createMember(project, t.name, name, role).catch(reportError);
}

async function removeMember(project, t, m) {
  const yes = await askConfirm({
    title: `Supprimer ${m.op ? 'l\'opérateur' : m.role === 'method' ? 'la méthode' : 'le ' + ROLE_WORD[m.role]} « ${m.name} » ?`,
    message: 'Son fichier est déplacé dans la corbeille du workspace (le dossier « .corbeille »). Les nœuds qui l\'appellent signaleront une erreur.',
    okLabel: 'Supprimer',
    danger: true,
  });
  if (yes) await deleteVi(project, memberKey(t.name, m.name)).catch(reportError);
}

// Une ligne du tableau des membres. Une méthode a sa portée et sa virtualité (0.44) ; celle qui redéfinit une méthode
// héritée le dit, d'après la vérification du projet (idents.overrides) : elle est virtuelle d'office. Une interface n'a
// que des méthodes publiques et virtuelles pures : ni l'une ni l'autre colonne.
function memberRow(project, t, m, idents) {
  const key = (what) => `m-${what}-${t.id}-${m.name}`;
  const method = m.role === 'method';
  const iface = !!t.interface;
  const over = method ? idents?.overrides?.[m.name] : null;
  const overClass = over ? over.slice(0, over.indexOf(':')) : null;
  // Un opérateur (0.46) est public : pas de choix.
  const access = method && !m.op ? select(key('access'), memberAccess(m), [['public', 'publique'], ['protected', 'protégée'], ['private', 'privée']],
    (v) => setMemberFlags(project, t, m, { access: v }).catch(reportError)) : null;
  if (access) access.title = SCOPE_TIP.member;
  const virtual = over ? h('span', { class: 'muted', title: `Elle redéfinit la méthode virtuelle de même nom de « ${overClass} » : elle est virtuelle d'office.` }, `redéfinit ${overClass}`)
    : method && m.static ? h('span', { class: 'muted', title: 'Une méthode de classe s\'exécute sans objet : elle n\'est pas virtuelle.' }, '—')
    : method ? select(key('virtual'), m.pure ? 'pure' : m.virtual ? 'virtual' : 'no', [['no', '—'], ['virtual', 'virtuelle'], ['pure', 'pure']],
      (v) => setMemberFlags(project, t, m, { virtual: v !== 'no', pure: v === 'pure' }).catch(reportError)) : h('span', { class: 'muted' }, '—');
  if (virtual.tagName === 'SELECT') virtual.title = SCOPE_TIP.virtual;
  // Une surcharge (0.45) : le nom de sa fonction, et les noms de ses entrées ; son nom de fichier au survol. Un opérateur
  // (0.46) : son symbole, et le bloc qui l'applique au survol.
  const shown = memberShown(project, t.name, m);
  const op = m.op ? operatorOf(m.op) : null;
  // La sorte d'une méthode (0.47), dans sa colonne « Rôle » : de l'objet, constante, de classe ; un opérateur, constant ou non.
  const roles = op ? [['object', 'opérateur'], ['const', 'opérateur constant']] : [['object', 'méthode'], ['const', 'méthode constante'], ['static', 'méthode de classe']];
  const role = method ? select(key('kind'), methodKind(m), roles, (v) => setMemberFlags(project, t, m, { kind: v }).catch(reportError)) : null;
  if (role) role.title = SCOPE_TIP.role;
  return h('tr', { class: 't-member', dataset: { member: m.name, role: m.role } },
    h('td', { class: 't-mname' },
      h('div', { class: 'g-name-line' },
        h('span', { class: 'member-chip', title: op ? `Opérateur ${m.op} : « ${op.name} » l'applique aux objets de la classe` : ROLE_WORD[m.role] },
          op ? op.glyph : ROLE_GLYPH[m.role]),
        h('button', { class: 'link', 'data-key': key('open'), title: `Ouvrir le diagramme de « ${m.name} »`, onclick: () => openVi(project, memberKey(t.name, m.name)).catch(reportError) },
          shown.name, shown.sig ? h('span', { class: 'member-sig' }, ' ' + shown.sig) : null))),
    iface ? null : h('td', { class: 't-mrole' }, role || ROLE_WORD[m.role]),
    iface ? null : h('td', { class: 't-maccess' }, access || h('span', { class: 'muted' }, 'publique')),
    iface ? null : h('td', { class: 't-mvirtual' }, virtual),
    h('td', { class: 't-mdesc' }, m.description ? m.description : h('span', { class: 'muted' }, '—')),
    h('td', { class: 't-factions' },
      m.role === 'destructor' ? null : h('button', {
        class: 'mini', 'data-key': key('overload'),
        title: m.role === 'constructor' ? 'Ajouter un constructeur, copie de celui-ci : changez ensuite ses entrées'
          : `Ajouter une surcharge de « ${memberFunction(m)} », copie de celle-ci : changez ensuite ses entrées`,
        'aria-label': m.role === 'constructor' ? `Ajouter un constructeur, copie de « ${m.name} »` : `Ajouter une surcharge de « ${memberFunction(m)} »`,
        onclick: () => createOverload(project, memberKey(t.name, m.name)).catch(reportError),
      }, '⊕'),
      h('button', { class: 'mini g-delete', 'data-key': key('delete'), title: `Supprimer « ${m.name} »`, 'aria-label': `Supprimer le membre « ${m.name} »`,
        onclick: () => removeMember(project, t, m) }, '×')));
}

// L'héritage d'une classe (0.44), sous son en-tête : sa classe de base, parmi celles qui ne bouclent pas (ni elle, ni une
// classe qui en dérive), et les interfaces qu'elle implémente, une étiquette chacune.
function inheritRow(project, t) {
  const types = projectTypes(project);
  // Ni une classe finale, ni une classe à instance unique (0.47) : aucune classe n'en dérive.
  const classes = types.filter((o) => o.kind === 'class' && !o.interface && !o.final && !o.singleton && o.id !== t.id
    && !classAncestors(types, o.name).some((a) => a.id === t.id));
  const choices = [['', 'aucune'], ...classes.map((o) => [o.name, o.name])];
  if (t.base && !classes.some((o) => o.name === t.base)) choices.push([t.base, `${t.base} (introuvable)`]);
  const base = select('t-base-' + t.id, t.base || '', choices, (v) => patchType(project, t.id, { base: v || undefined }));
  base.setAttribute('aria-label', `Classe de base de « ${t.name} »`);
  base.title = 'La classe dont elle hérite : ses attributs et ses méthodes deviennent les siens.';
  const own = t.interfaces || [];
  // Pas une interface que sa base implémente déjà (0.45) : elle l'implémente par elle.
  const have = new Set(classInterfaces(types, t.name).map((o) => o.name));
  const free = types.filter((o) => o.kind === 'class' && o.interface && !own.includes(o.name) && !have.has(o.name));
  const setOwn = (list) => patchType(project, t.id, { interfaces: list.length ? list : undefined });
  const chips = own.map((name) => h('span', { class: 'iface-chip', title: `« ${t.name} » implémente l'interface « ${name} »` },
    h('span', { class: 'pin-chip t-object' }), name,
    h('button', { class: 'chip-x', type: 'button', 'data-key': `t-iface-del-${t.id}-${name}`, title: `Retirer l'interface « ${name} »`, 'aria-label': `Retirer l'interface « ${name} »`,
      onclick: () => setOwn(own.filter((x) => x !== name)) }, '×')));
  const add = free.length ? h('button', {
    class: 'mini', type: 'button', 'data-key': 't-iface-add-' + t.id, title: 'Implémenter une interface', 'aria-label': `Implémenter une interface dans « ${t.name} »`,
    onclick: (e) => {
      const r = e.currentTarget.getBoundingClientRect();
      showMenu(r.left, r.bottom + 2, free.map((o) => ({ label: o.name, key: `t-iface-${t.id}-${o.name}`, action: () => setOwn([...own, o.name]) })));
    },
  }, '+') : null;
  // Finale, à instance unique (0.47) : deux cases, la précision au survol.
  const flag = (prop, label, tip) => h('label', { class: 'inherit-field inherit-flag', title: tip },
    h('input', { type: 'checkbox', 'data-key': `t-${prop}-${t.id}`, checked: t[prop] ? true : null,
      onchange: (e) => patchType(project, t.id, { [prop]: e.target.checked ? true : undefined }) }),
    h('span', { class: 'inherit-label' }, label));
  return h('div', { class: 'type-inherit' },
    h('label', { class: 'inherit-field' }, h('span', { class: 'inherit-label' }, 'Hérite de'), base),
    own.length || free.length ? h('div', { class: 'inherit-field' }, h('span', { class: 'inherit-label' }, 'Implémente'),
      chips.length ? chips : h('span', { class: 'muted' }, 'aucune interface'), add) : null,
    flag('final', 'Finale', 'Aucune classe n\'en dérive : « Hérite de » ne la propose plus.'),
    flag('singleton', 'Instance unique', 'Un seul objet, créé à son premier usage : « Instancier » le rend à chaque fois, et il ne se détruit pas. '
      + 'Son constructeur n\'a pas d\'entrée, et aucune classe n\'en dérive.'));
}

// Ce qu'une classe dérivée hérite (0.44) : une ligne pour ses attributs, une pour ses méthodes, chacun avec la classe qui le
// déclare au survol. Et les méthodes héritées qu'elle peut redéfinir : virtuelles, ou d'une interface.
function inherited(project, t, analysis) {
  const types = projectTypes(project);
  const ancestors = classAncestors(types, t.name);
  const ownNames = new Set(classMembers(project, t.name).map((m) => m.name));
  const fields = ancestors.flatMap((a) => (a.fields || []).map((f) => ({ name: f.name, from: a.name, access: f.access })));
  const seen = new Set(ownNames);
  const methods = [];
  const redefinable = [];
  const isVirtual = (cls, m) => m.virtual || m.pure || !!projectTypes(project).find((o) => o.name === cls)?.interface || !!analysis?.types?.[cls]?.overrides?.[m.name];
  for (const a of [...ancestors, ...classInterfaces(types, t.name)]) {
    for (const m of classMembers(project, a.name)) {
      if (m.role !== 'method') continue;
      if (!seen.has(m.name)) {
        seen.add(m.name);
        // Une surcharge (0.45) se montre par le nom de sa fonction et ses entrées.
        const shown = memberShown(project, a.name, m);
        const label = shown.sig ? `${shown.name} ${shown.sig}` : shown.name;
        methods.push({ name: label, from: a.name });
        if (isVirtual(a.name, m) && !m.private) redefinable.push({ name: m.name, label, from: a.name, pure: m.pure || !!a.interface });
      }
    }
  }
  const line = (label, list, word) => (list.length ? h('p', { class: 'type-inherited', 'data-key': `t-inherited-${word}-${t.id}` },
    h('span', { class: 'inherit-label' }, label),
    list.map((x, k) => [k ? ', ' : '', h('span', { title: `De « ${x.from} »${x.access === 'protected' ? ', protégé' : x.access === 'public' ? ', public' : x.access === undefined && word === 'fields' ? ', privé' : ''}` }, x.name)])) : null);
  return { fields: line('Attributs hérités', fields, 'fields'), methods: line('Méthodes héritées', methods, 'methods'), redefinable };
}

// « Ajouter un opérateur ▾ » (0.46) : l'un des six opérateurs, que le bloc qui le nomme appliquera aux objets de la classe.
function operatorButton(project, t) {
  return h('button', {
    class: 'btn', 'data-key': 't-add-op-' + t.id, 'aria-haspopup': 'menu',
    title: 'Un diagramme qui calcule x + y, x == y… pour deux objets de la classe : les blocs « Additionner », « Égal ? »… l\'appliquent.',
    onclick: (e) => {
      const r = e.currentTarget.getBoundingClientRect();
      showMenu(r.left, r.bottom + 2, OPERATORS.map((o) => ({
        label: `opérateur ${o.op}`, hint: o.name, key: `t-op-${t.id}-${o.word}`,
        action: () => createOperator(project, t.name, o.op).catch(reportError),
      })));
    },
  }, 'Ajouter un opérateur ▾');
}

// « Redéfinir ▾ » (0.44) : une méthode héritée qu'elle n'a pas encore, créée aux mêmes entrées et sorties.
function redefineButton(project, t, list) {
  if (!list.length) return null;
  return h('button', {
    class: 'btn', 'data-key': 't-redefine-' + t.id, 'aria-haspopup': 'menu',
    title: 'Crée une méthode de même nom, aux mêmes entrées et sorties, qui exécute d\'abord celle de la base : à compléter.',
    onclick: (e) => {
      const r = e.currentTarget.getBoundingClientRect();
      showMenu(r.left, r.bottom + 2, list.map((x) => ({
        label: x.label || x.name, hint: `${x.pure ? 'pure, ' : ''}de ${x.from}`, key: `t-redefine-${t.id}-${x.name}`,
        action: () => createOverride(project, t.name, x.name).catch(reportError),
      })));
    },
  }, 'Redéfinir ▾');
}

// La carte d'une classe (0.41), ou d'une interface (0.44) : son en-tête, son héritage, ses attributs, ses membres. Une
// interface n'a ni attribut, ni constructeur, ni destructeur ; ses méthodes sont publiques et virtuelles pures.
function classCard(project, t, analysis) {
  const idents = analysis?.types?.[t.name] || null;
  const iface = !!t.interface;
  const what = iface ? 'l\'interface' : 'la classe';
  const name = textInput('t-name-' + t.id, t.name, (text) => renameType(project, t, text));
  name.setAttribute('aria-label', iface ? 'Nom de l\'interface' : 'Nom de la classe');
  const description = textInput('t-desc-' + t.id, t.description || '', (text) => patchType(project, t.id, { description: text.trim() || undefined }));
  description.classList.add('g-desc');
  description.placeholder = iface ? 'Ce qu\'elle promet' : 'À quoi sert-elle ?';
  description.setAttribute('aria-label', `Description de ${what} « ${t.name} »`);
  description.title = t.description || 'Reprise en commentaire dans le code C++ généré';
  const members = classMembers(project, t.name);
  const has = (role) => members.some((m) => m.role === role);
  const order = { constructor: 0, destructor: 1, method: 2, operator: 3 };
  const rank = (m) => order[m.op ? 'operator' : m.role] * 10 + (m.op ? OPERATORS.findIndex((o) => o.op === m.op) : 0);
  const heritage = iface ? null : inherited(project, t, analysis);
  // Abstraite (0.44) : des méthodes virtuelles pures que rien ne redéfinit ; l'analyse dit lesquelles.
  const missing = (idents?.missing || []).map((k) => k.slice(k.indexOf(':') + 1));
  const tag = iface ? h('span', { class: 'type-tag', title: 'Une interface : des méthodes virtuelles pures, sans attribut ; elle ne s\'instancie pas' }, 'interface')
    : idents?.abstract ? h('span', { class: 'type-tag', 'data-key': 't-abstract-' + t.id,
      title: `Abstraite : ${missing.map((n) => `« ${n} »`).join(', ')} ${missing.length > 1 ? 'restent virtuelles pures' : 'reste virtuelle pure'} ; « Instancier » la refuse` }, 'abstraite') : null;
  return h('section', { class: 'type-card class-card' + (iface ? ' interface-card' : ''), dataset: { type: t.id, kind: iface ? 'interface' : 'class' } },
    h('header', { class: 'type-head' },
      h('span', { class: 'pin-chip t-object', title: iface ? 'Interface' : 'Classe' }),
      name,
      description,
      tag,
      idents ? h('code', { class: 'g-ident', title: `Sa classe dans le code C++ généré` }, 'flt::' + idents.ident) : null,
      h('button', { class: 'mini g-delete', 'data-key': 't-delete-' + t.id, title: `Supprimer ${what} « ${t.name} »`, 'aria-label': `Supprimer ${what} « ${t.name} »`,
        onclick: () => removeType(project, t) }, '×')),
    iface ? null : inheritRow(project, t),
    iface ? null : t.fields.length ? h('table', { class: 'globals type-fields class-fields' },
      h('colgroup', {}, ['c-name', 'c-type', 'c-shape', 'c-value', 'c-kind', 'c-scope', 'c-access', 'c-desc', 'c-factions'].map((c) => h('col', { class: c }))),
      h('thead', {}, h('tr', {},
        h('th', { scope: 'col' }, 'Attribut'),
        h('th', { scope: 'col' }, 'Type'),
        h('th', { scope: 'col' }, 'Forme'),
        h('th', { scope: 'col' }, 'Valeur initiale'),
        h('th', { scope: 'col', title: SCOPE_TIP.kind }, 'Sorte'),
        h('th', { scope: 'col', title: SCOPE_TIP.field }, 'Portée'),
        h('th', { scope: 'col', title: 'Cochez pour créer le getter ou le setter d\'un attribut, décochez pour le supprimer ; un clic sur son nom l\'ouvre' }, 'Getter et setter'),
        h('th', { scope: 'col' }, 'Description'),
        h('th', { scope: 'col' }, h('span', { class: 'sr-only' }, 'Actions')))),
      h('tbody', {}, t.fields.map((f, k) => fieldRow(project, t, { ...f }, k, idents)))) : h('p', { class: 'type-empty' }, 'Aucun attribut.'),
    heritage?.fields,
    iface ? null : h('div', { class: 'type-foot' },
      h('button', { class: 'btn', 'data-key': 't-add-field-' + t.id, onclick: () => addField(project, t) }, 'Ajouter un attribut')),
    members.length ? h('table', { class: 'globals class-members' },
      h('colgroup', {}, (iface ? ['c-name', 'c-desc', 'c-factions'] : ['c-name', 'c-role', 'c-access', 'c-virtual', 'c-desc', 'c-factions']).map((c) => h('col', { class: c }))),
      h('thead', {}, h('tr', {},
        h('th', { scope: 'col' }, iface ? 'Méthode' : 'Membre'),
        iface ? null : h('th', { scope: 'col', title: SCOPE_TIP.role }, 'Rôle'),
        iface ? null : h('th', { scope: 'col', title: SCOPE_TIP.member }, 'Portée'),
        iface ? null : h('th', { scope: 'col', title: SCOPE_TIP.virtual }, 'Virtuelle'),
        h('th', { scope: 'col' }, 'Description'),
        h('th', { scope: 'col' }, h('span', { class: 'sr-only' }, 'Actions')))),
      h('tbody', {}, [...members].sort((a, b) => rank(a) - rank(b) || a.name.localeCompare(b.name, 'fr')).map((m) => memberRow(project, t, m, idents))))
      : h('p', { class: 'type-empty' }, iface ? 'Aucune méthode.' : 'Aucun membre.'),
    heritage?.methods,
    h('footer', { class: 'type-foot' },
      h('button', { class: 'btn', 'data-key': 't-add-method-' + t.id, onclick: () => addMember(project, t, 'method') }, 'Ajouter une méthode'),
      operatorButton(project, t),
      iface ? null : h('button', { class: 'btn', 'data-key': 't-add-ctor-' + t.id,
        title: has('constructor') ? 'Un autre constructeur, aux entrées différentes : « Instancier » choisit le sien'
          : 'Un diagramme exécuté par « Instancier », sur l\'objet neuf ; ses entrées sont celles d\'« Instancier »',
        onclick: () => addMember(project, t, 'constructor') }, 'Ajouter un constructeur'),
      iface ? null : h('button', { class: 'btn', 'data-key': 't-add-dtor-' + t.id, disabled: has('destructor') ? true : null,
        title: has('destructor') ? 'La classe a déjà un destructeur' : 'Un diagramme exécuté quand l\'objet est détruit, par « Détruire » ou quand plus rien ne le désigne',
        onclick: () => addMember(project, t, 'destructor') }, 'Ajouter un destructeur'),
      heritage ? redefineButton(project, t, heritage.redefinable) : null,
      h('span', { class: 'g-usage type-usage' }, usage(project, t, analysis))));
}

// --- Énumérations (0.39) ---------------------------------------------------------------------------

// Une de ses valeurs, celle que montre une ligne de la page (row), changée par patch. Une description vide ne s'enregistre pas.
const patchValue = (project, id, row, patch) => patchType(project, id, (t) => ({
  values: t.values.map((v) => {
    if (v.id !== row.id) return v;
    const out = { ...v, ...(typeof patch === 'function' ? patch(v) : patch) };
    if (!out.description) delete out.description;
    return out;
  }),
}));

function addValue(project, t) {
  let created = null;
  patchType(project, t.id, (now) => {
    // Son entier : celui de la dernière valeur plus un, comme en C ; le premier libre au-delà s'il est pris.
    const taken = new Set(now.values.map((v) => v.value));
    let value = now.values.length ? now.values[now.values.length - 1].value + 1 : 0;
    while (taken.has(value)) value++;
    const name = freeName(new Set(now.values.map((v) => v.name)), 'valeur');
    created = { id: partId(project, now, name), name, value };
    return { values: [...now.values, created] };
  }).then(() => {
    if (!created) return;
    focusKey = `v-name-${t.id}-${created.id}`;
    schedule();
  });
}

function renameValue(project, t, v, text) {
  const name = text.trim().replace(/\s+/g, ' ');
  if (name === v.name) {
    schedule();
    return;
  }
  const error = !name ? 'Saisissez un nom.' : t.values.some((o) => o.id !== v.id && o.name === name) ? `L'énumération « ${t.name} » a déjà une valeur « ${name} ».` : null;
  if (error) {
    toast(error, 'error');
    schedule();
    return;
  }
  namePart(project, t, v, name);
}

// L'entier d'une valeur : un entier de 32 bits, en décimal ou en hexadécimal (0x10), qui n'est celui d'aucune autre.
function renumberValue(project, t, v, text) {
  const parsed = parseValue('i32', text.trim());
  const whole = parsed.ok && /^[+-]?(0[xXbB][0-9a-fA-F_]+|\d+)$/.test(text.trim());
  const other = whole ? t.values.find((o) => o.id !== v.id && o.value === parsed.value) : null;
  const error = !whole ? `« ${text.trim()} » n'est pas un entier de 32 bits.` : other ? `« ${other.name} » vaut déjà ${parsed.value} : chaque valeur a son entier.` : null;
  if (error) {
    toast(error, 'error');
    schedule();
    return;
  }
  if (parsed.value === v.value) {
    schedule();
    return;
  }
  patchValue(project, t.id, v, { value: parsed.value });
}

const moveValue = (project, t, v, step) => patchType(project, t.id, (now) => {
  const values = [...now.values];
  const i = values.findIndex((o) => o.id === v.id);
  const j = i + step;
  if (i < 0 || j < 0 || j >= values.length) return {};
  [values[i], values[j]] = [values[j], values[i]];
  return { values };
});

function valueRow(project, t, v, k, idents) {
  const key = (what) => `v-${what}-${t.id}-${v.id}`;
  const name = textInput(key('name'), v.name, (text) => renameValue(project, t, v, text));
  name.setAttribute('aria-label', `Nom de la valeur ${k + 1} de « ${t.name} »`);
  const number = textInput(key('value'), String(v.value), (text) => renumberValue(project, t, v, text));
  number.classList.add('t-vnumber');
  number.inputMode = 'numeric';
  number.setAttribute('aria-label', `Entier que vaut « ${v.name} »`);
  const description = textInput(key('desc'), v.description || '', (text) => patchValue(project, t.id, v, { description: text.trim() }));
  description.classList.add('g-desc');
  description.placeholder = 'Que veut-elle dire ?';
  description.setAttribute('aria-label', `Description de la valeur « ${v.name} »`);
  const ident = idents?.values?.[v.id];
  const last = t.values.length - 1;
  return h('tr', { class: 't-field t-value', dataset: { value: v.id } },
    h('td', { class: 't-fname' },
      h('div', { class: 'g-name-line' }, h('span', { class: 'pin-chip t-enum', title: 'Valeur' }), name)),
    h('td', {}, number),
    h('td', { class: 't-fdesc' }, h('div', { class: 't-fdesc-line' }, description,
      ident && ident !== v.name ? h('code', { class: 'g-ident', title: 'Son nom dans le code C++ généré' }, ident) : null)),
    h('td', { class: 't-factions' },
      h('button', { class: 'mini', 'data-key': key('up'), disabled: k === 0 ? true : null, title: 'Monter cette valeur', 'aria-label': `Monter la valeur « ${v.name} »`,
        onclick: () => moveValue(project, t, v, -1) }, '↑'),
      h('button', { class: 'mini', 'data-key': key('down'), disabled: k === last ? true : null, title: 'Descendre cette valeur', 'aria-label': `Descendre la valeur « ${v.name} »`,
        onclick: () => moveValue(project, t, v, 1) }, '↓'),
      h('button', {
        class: 'mini g-delete', 'data-key': key('delete'), disabled: last === 0 ? true : null,
        title: last === 0 ? 'Une énumération garde au moins une valeur' : `Supprimer la valeur « ${v.name} »`, 'aria-label': `Supprimer la valeur « ${v.name} »`,
        onclick: () => patchType(project, t.id, (now) => ({ values: now.values.filter((o) => o.id !== v.id) })),
      }, '×')));
}

function enumCard(project, t, analysis) {
  const idents = analysis?.types?.[t.name] || null;
  const name = textInput('t-name-' + t.id, t.name, (text) => renameType(project, t, text));
  name.setAttribute('aria-label', 'Nom du type');
  const description = textInput('t-desc-' + t.id, t.description || '', (text) => patchType(project, t.id, { description: text.trim() || undefined }));
  description.classList.add('g-desc');
  description.placeholder = 'À quoi sert-elle ?';
  description.setAttribute('aria-label', `Description du type « ${t.name} »`);
  description.title = t.description || 'Reprise en commentaire dans le code C++ généré';
  return h('section', { class: 'type-card enum-card', dataset: { type: t.id, kind: 'enum' } },
    h('header', { class: 'type-head' },
      h('span', { class: 'pin-chip t-enum', title: 'Énumération' }),
      name,
      description,
      idents ? h('code', { class: 'g-ident', title: 'Son enum class dans le code C++ généré' }, 'flt::' + idents.ident) : null,
      h('button', { class: 'mini g-delete', 'data-key': 't-delete-' + t.id, title: `Supprimer le type « ${t.name} »`, 'aria-label': `Supprimer le type « ${t.name} »`,
        onclick: () => removeType(project, t) }, '×')),
    h('table', { class: 'globals type-fields enum-values' },
      h('colgroup', {}, ['c-name', 'c-number', 'c-desc', 'c-factions'].map((c) => h('col', { class: c }))),
      h('thead', {}, h('tr', {},
        h('th', { scope: 'col' }, 'Valeur'),
        h('th', { scope: 'col' }, 'Entier'),
        h('th', { scope: 'col' }, 'Description'),
        h('th', { scope: 'col' }, h('span', { class: 'sr-only' }, 'Actions')))),
      h('tbody', {}, (t.values || []).map((v, k) => valueRow(project, t, { ...v }, k, idents)))),
    h('footer', { class: 'type-foot' },
      h('button', { class: 'btn', 'data-key': 't-add-value-' + t.id, onclick: () => addValue(project, t) }, 'Ajouter une valeur'),
      h('span', { class: 'g-usage type-usage' }, usage(project, t, analysis))));
}

// Un type d'une bibliothèque (0.49) : une struct ou une enum de son en-tête, qui se lit ici sans s'y modifier.
function libraryCard(project, t, analysis) {
  const idents = analysis?.types?.[t.name] || null;
  const isEnum = t.kind === 'enum';
  return h('section', { class: 'type-card library-card' + (isEnum ? ' enum-card' : ''), dataset: { type: t.id } },
    h('header', { class: 'type-head' },
      h('span', { class: 'pin-chip ' + (isEnum ? 't-enum' : 't-cluster'), title: isEnum ? 'Énumération' : 'Cluster' }),
      h('strong', { class: 'lib-type-name' }, t.name),
      h('span', { class: 'g-desc lib-type-from' }, `${isEnum ? 'enum' : 'struct'} de la bibliothèque « ${t.library} »${t.description ? ' — ' + t.description : ''}`),
      idents ? h('code', { class: 'g-ident', title: isEnum ? 'Son enum class dans le code C++ généré' : 'Sa struct dans le code C++ généré' }, 'flt::' + idents.ident) : null,
      h('button', { class: 'btn small', 'data-key': 't-lib-' + t.id, title: 'Ses champs suivent l\'en-tête de la bibliothèque', onclick: () => openLibrary(project, t.library) },
        'Page de la bibliothèque')),
    h('table', { class: 'globals type-fields lib-type-fields' },
      h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, isEnum ? 'Valeur' : 'Champ'), h('th', { scope: 'col' }, isEnum ? 'Entier' : 'Type'))),
      h('tbody', {}, isEnum
        ? t.values.map((v) => h('tr', {}, h('td', { class: 'mono' }, v.name), h('td', {}, String(v.value ?? ''))))
        : t.fields.map((f) => h('tr', {}, h('td', { class: 'mono' }, f.name), h('td', {}, typeAbbr(f.type)))))));
}

function card(project, t, analysis) {
  if (t.library) return libraryCard(project, t, analysis);
  if (t.kind === 'enum') return enumCard(project, t, analysis);
  if (t.kind === 'class') return classCard(project, t, analysis);
  const idents = analysis?.types?.[t.name] || null;
  const name = textInput('t-name-' + t.id, t.name, (text) => renameType(project, t, text));
  name.setAttribute('aria-label', 'Nom du type');
  const description = textInput('t-desc-' + t.id, t.description || '', (text) => patchType(project, t.id, { description: text.trim() || undefined }));
  description.classList.add('g-desc');
  description.placeholder = 'À quoi sert-il ?';
  description.setAttribute('aria-label', `Description du type « ${t.name} »`);
  description.title = t.description || 'Reprise en commentaire dans le code C++ généré';
  return h('section', { class: 'type-card', dataset: { type: t.id } },
    h('header', { class: 'type-head' },
      h('span', { class: 'pin-chip t-cluster', title: 'Cluster' }),
      name,
      description,
      idents ? h('code', { class: 'g-ident', title: 'Sa struct dans le code C++ généré' }, 'flt::' + idents.ident) : null,
      h('button', { class: 'mini g-delete', 'data-key': 't-delete-' + t.id, title: `Supprimer le type « ${t.name} »`, 'aria-label': `Supprimer le type « ${t.name} »`,
        onclick: () => removeType(project, t) }, '×')),
    h('table', { class: 'globals type-fields cluster-fields' },
      h('colgroup', {}, ['c-name', 'c-type', 'c-shape', 'c-value', 'c-desc', 'c-factions'].map((c) => h('col', { class: c }))),
      h('thead', {}, h('tr', {},
        h('th', { scope: 'col' }, 'Champ'),
        h('th', { scope: 'col' }, 'Type'),
        h('th', { scope: 'col' }, 'Forme'),
        h('th', { scope: 'col' }, 'Valeur initiale'),
        h('th', { scope: 'col' }, 'Description'),
        h('th', { scope: 'col' }, h('span', { class: 'sr-only' }, 'Actions')))),
      h('tbody', {}, t.fields.map((f, k) => fieldRow(project, t, { ...f }, k, idents)))),
    h('footer', { class: 'type-foot' },
      h('button', { class: 'btn', 'data-key': 't-add-field-' + t.id, onclick: () => addField(project, t) }, 'Ajouter un champ'),
      h('span', { class: 'g-usage type-usage' }, usage(project, t, analysis))));
}

function render(root) {
  const page = activePage();
  if (!page || page.kind !== 'types') return;
  root.replaceChildren();
  const project = page.project;
  const types = projectTypes(project);
  const analysis = proj(project).analysis;

  // « Ajouter un type ▾ » (0.44) : les quatre sortes de types, chacune dite en quelques mots.
  const addMenu = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    showMenu(r.left, r.bottom + 2, [
      { label: 'Cluster', hint: 'des valeurs réunies', key: 't-add', title: 'Plusieurs valeurs sous un nom, comme une struct en C++', action: () => addType(project) },
      {
        label: 'Signal', hint: 'des valeurs et leur pas', key: 't-add-signal',
        title: 'Un cluster fait pour les graphes : des valeurs (Y), l\'abscisse de la première (t0) et l\'écart entre deux valeurs (dt)',
        action: () => ensureSignalType(project).then(() => schedule()).catch(reportError),
      },
      { label: 'Énumération', hint: 'une liste de noms', key: 't-add-enum', title: 'Des noms, chacun valant un entier, comme un enum en C++', action: () => addType(project, 'enum') },
      { label: 'Classe', hint: 'des attributs et des méthodes', key: 't-add-class', title: 'Des attributs et les membres qui s\'en servent, comme une class en C++', action: () => addType(project, 'class') },
      { label: 'Interface', hint: 'des méthodes à implémenter', key: 't-add-interface', title: 'Des méthodes virtuelles pures, que les classes qui l\'implémentent redéfinissent', action: () => addType(project, 'interface') },
    ]);
  };
  root.append(
    h('header', { class: 'page-head' },
      h('div', {},
        h('div', { class: 'page-title-line' }, h('h1', {}, 'Types'), helpButton('types', 'la page des types')),
        h('p', { class: 'page-sub' }, `Projet « ${project} »`)),
      h('div', { class: 'page-actions' },
        h('button', { class: 'btn primary', 'data-key': 't-add-menu', 'aria-haspopup': 'menu', onclick: addMenu }, 'Ajouter un type ▾'))));

  if (!types.length) root.append(h('p', { class: 'page-empty' }, 'Aucun type pour l\'instant.'));
  else root.append(h('div', { class: 'type-cards' }, types.map((t) => card(project, t, analysis))));
}
