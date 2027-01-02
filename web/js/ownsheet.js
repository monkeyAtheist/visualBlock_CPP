// ownsheet.js — « Mes éléments », sur une IHM : ce que le designer fait d'un élément à soi. Le poser, lier ses valeurs à des
// variables, reprendre son modèle quand il a changé, séparer ses pièces ; et garder comme élément ce qu'on a choisi. Sa fiche, et
// ce que les menus en proposent, sont ici ; le calcul est dans ownmodel.js, la bibliothèque dans ownelements.js.
//
// Une fiche, un geste reçoivent de quoi agir sur la vue (host : ownHost, designer.js) :
//   project, fields(nom)  le projet, et les champs d'un de ses clusters
//   items(), vars()       les éléments du modèle ; les variables que la vue peut montrer
//   chosen(), choose(noms)
//   boxes()               la place de chacun sur la feuille : nom -> { x, y, w, h }
//   change(fn(modèle))    un geste, qui s'annule d'un coup
//   add(spec, at, into)   pose un élément (addItem)
//   open(v, sauf)         la vue choisit-elle encore le rôle de cette variable — rien ne la montre, sauf ceux-là ?
//   command(modèle, v)    en fait une commande, si rien ne dit encore son rôle
//   said(v)               ce qu'est une variable, dans une liste : son nom, son type, d'où elle vient
//   create                ajoute des variables au VI principal ; rien, s'il n'y en a pas
//   has(fichier)          le dossier de la vue a-t-il ce fichier ?
//   reread(), alive()     relit ce dossier ; l'onglet de la vue est-il encore là ?
//   edit(nom)             ouvre la page d'un élément
//   fit(élément), given() l'élément tel que cette vue le pose ; ses éléments et ses variables, tels qu'un élément à soi les garde.
//                         Seule l'IHM d'un projet textuel les a : une pièce y porte sa valeur au lieu d'en attendre une (codeui.js)

import { h } from './util.js';
import { api } from './api.js';
import { reportError } from './store.js';
import { field, select, remark } from './fields.js';
import { ask } from './ask.js';
import { toast } from './dialogs.js';
import { nameOf, variableOf } from './viewsheet.js';
import { typeLabel } from './types.js';
import { isBlock, isWrapper, piecesOf, valueAt, valueFor, valuesOf, variableFor, linkBlock, suits, captured, staysHome, sourceOf, isStale, refreshBlock, loosenBlock } from './ownmodel.js';
import { ownElements, wholeOwn, saveOwn, newKey, freeOwn, base64Of, bringImages, askOwn } from './ownelements.js';
import { pictured } from './rules.js';

const itemOf = (host, key) => host.items().find((it) => it.id === key);
const several = (n, one, many = one + 's') => `${n} ${n > 1 ? many : one}`;

// --- Poser ------------------------------------------------------------------------------------------------------------------

// Pose un élément à soi : ses images vont d'abord dans le dossier de la vue.
export async function poseOwn(host, name, at = null, into = null) {
  try {
    const element = await wholeOwn(name);
    const images = await brought(host, element);
    if (host.alive()) host.add({ element: fitted(host, element), images }, at, into);
  } catch (err) {
    reportError(err);
  }
}
async function brought(host, element) {
  if (!Object.keys(element.images || {}).length) return {};
  const images = await bringImages(host.project, element);
  await host.reread();
  return images;
}

// --- Ses valeurs --------------------------------------------------------------------------------------------------------------

// Les variables qui conviennent à une valeur d'un bloc : ses pièces savent les montrer, et la vue leur donne ce rôle, ou le peut encore.
function fitting(host, root, value) {
  const pieces = piecesOf(host.items(), root.id);
  const own = new Set(root.from.items.filter((p) => p.var === value.id).map((p) => pieces.get(p.id)));
  return host.vars().filter((v) => suits(root.from, value, v, host.fields) && (v.role === value.role || host.open(v, (it) => own.has(it))));
}

// Lie des valeurs d'un bloc : { valeur: variable, ou rien pour la délier }.
export function linkOwn(host, key, links) {
  host.change((m) => {
    const vars = host.vars();
    linkBlock(m.items, key, links, vars);
    // Une barre de menus, des onglets ne disent pas le rôle de leur variable.
    for (const value of m.items.find((it) => it.id === key).from.values) {
      const v = links[value.id] && value.role === 'control' ? variableOf(vars, links[value.id]) : null;
      if (v) host.command(m, v);
    }
  });
}

// Une variable lâchée sur un élément du canevas : si c'est une pièce d'un bloc, elle va à la valeur qu'il montre, ou à la première qui
// l'attend. Rend le nom du bloc ; rien si aucune ne lui convient.
export function dropOnOwn(host, key, id) {
  const items = host.items();
  const v = host.vars().find((x) => x.id === id);
  const aim = v && valueFor(items, key, (from, value) => suits(from, value, v, host.fields) && (v.role === value.role || host.open(v)));
  if (!aim) return '';
  linkOwn(host, aim.key, { [aim.value.id]: v.id });
  return aim.key;
}

const ROLES = { control: 'Commande', indicator: 'Indicateur' };
const typeSaid = (value) => (value.type ? typeLabel(value.type) : 'un type du projet où elle a été gardée');

// Le choix de la variable d'une valeur. key, label : ceux du champ.
function valueField(host, root, value, key, label, hint) {
  const said = root.links?.[value.id] || '';
  const fit = fitting(host, root, value);
  const bound = variableOf(fit, said);
  const choices = [['', host.fit ? '(aucun)' : '(aucune)'], ...fit.map((v) => [v.id, host.said(v)])];
  if (said && !bound) {
    const other = variableOf(host.vars(), said);
    choices.push([said, `« ${other ? other.name : said} » (${other ? 'ne convient pas' : 'introuvable'})`]);
  }
  return field(label, select(key, bound ? bound.id : said, choices, (v) => linkOwn(host, root.id, { [value.id]: v })), hint);
}

const waitingOf = (host, root) => valuesOf(host.items(), root.id).filter((v) => !root.links?.[v.id]);
// Une variable du VI principal pour chaque valeur que rien ne lie encore, et le lien avec elle.
async function createFor(host, key) {
  const root = itemOf(host, key);
  const wanted = waitingOf(host, root).filter((v) => v.type);
  try {
    const made = await host.create(wanted.map((v) => ({ name: variableFor(key, root.from, v), type: v.type, role: v.role })), () => isBlock(itemOf(host, key)));
    if (made) linkOwn(host, key, Object.fromEntries(wanted.map((v, k) => [v.id, made[k]])));
  } catch (err) {
    reportError(err);
  }
}

// --- Sa fiche -----------------------------------------------------------------------------------------------------------------

const button = (key, label, onclick, title = null) => h('button', { type: 'button', 'data-key': key, onclick, title }, label);
const sourceFor = (root) => sourceOf(root, ownElements());
const fitted = (host, element) => (host.fit ? host.fit(element) : element);
const staleFrom = (host, root) => {
  const source = sourceFor(root);
  return !!source && isStale(root, fitted(host, source));
};

// Ce qu'on lit en tête de la fiche d'un bloc : le nom de son modèle.
export const ownTitle = (item) => sourceFor(item)?.name || item.from.name;

const maker = (host, root) => {
  const waiting = waitingOf(host, root).length;
  return host.create && waitingOf(host, root).some((v) => v.type) ? h('div', { class: 'insp-actions' }, button('vi-own-create', waiting > 1 ? 'Créer ses variables' : 'Créer sa variable',
    () => createFor(host, root.id), 'locales au VI principal, une par valeur à lier')) : null;
};
// Celle que montre un bloc d'une seule pièce, si c'est la seule : sa fiche en a la variable, comme pour un autre élément.
const loneValue = (host, item) => {
  const values = valuesOf(host.items(), item.id);
  return values.length === 1 && valueAt(host.items(), item.id)?.value === values[0];
};

// La fiche d'un bloc : la variable de chacune de ses valeurs, puis ce qui se fait de lui et de son modèle.
export function ownFields(host, item) {
  const source = sourceFor(item);
  const stale = staleFrom(host, item);
  const values = loneValue(host, item) ? [] : valuesOf(host.items(), item.id);
  const rows = values.map((value) => valueField(host, item, value, 'vi-own-' + value.id, value.name, `${ROLES[value.role]}, ${typeSaid(value)}.`));
  if (rows.some((row) => row.matches('.broad'))) for (const row of rows) row.classList.add('broad');   // toutes ses listes s'alignent
  return [
    values.length ? [
      h('div', { class: 'insp-sub', 'data-key': 'vi-own-values' }, 'Ses valeurs', ask(
        host.fit ? 'Ce que suivent ses réglages : la valeur d\'une de ses pièces ou, si vous préférez, celle d\'un autre élément de l\'IHM. La liste n\'offre que ceux qui conviennent.'
          : 'Ce que montrent ses pièces, à lier chacune à une variable du VI principal ou à une variable globale. La liste n\'offre que celles qui conviennent : de ce type, et du même rôle dans la vue. '
          + 'Une variable lâchée sur lui va à la valeur qu\'on vise.', { label: 'Ses valeurs' })),
      rows, maker(host, item),
    ] : null,
    h('div', { class: 'insp-sub', 'data-key': 'vi-own-model' }, `Modèle « ${source ? source.name : item.from.name} »`),
    !source ? remark('vi-own-gone', 'Il n\'est plus dans « Mes éléments »', 'Ce qui est posé ici reste comme il est. « Garder comme élément… », au clic droit, l\'y remet.')
      : stale ? remark('vi-own-stale', 'Il a changé', 'Il a été modifié depuis que celui-ci est posé. « Mettre à jour » reprend ce qu\'il est devenu ; ce que vous avez réglé ici reste.', { warn: true })
        : null,
    h('div', { class: 'insp-actions' },
      stale ? button('vi-own-refresh', 'Mettre à jour', () => refreshOwn(host, [item.id])) : null,
      source ? button('vi-own-edit', 'Modifier', () => host.edit(source.name), `ouvre la page de « ${source.name} »`) : null,
      button('vi-own-loosen', loosening([item]), () => loosenOwn(host, [item.id]), 'ce qui est ici reste où il est, et ne suit plus son modèle')),
  ].flat();
}
const loosening = (blocks) => (blocks.some(isWrapper) ? (blocks.length > 1 ? 'Séparer leurs pièces' : 'Séparer ses pièces') : blocks.length > 1 ? 'Détacher de leurs modèles' : 'Détacher de son modèle');

// D'une pièce d'un bloc, ou du bloc que fait une seule : de quoi revenir à lui, et la variable de la valeur qu'elle montre — rien, si elle
// n'en attend pas.
export function pieceFields(host, item, block) {
  const root = itemOf(host, block);
  const aim = valueAt(host.items(), item.id);
  const beside = aim ? aimedBy(root, aim.value) - 1 : 0;
  return {
    head: root === item ? null : h('div', { class: 'insp-actions' }, button('vi-own-up', `Élément « ${block} »`, () => host.choose([block]), 'celui dont il est une pièce (Échap)')),
    variable: aim ? [
      valueField(host, root, aim.value, 'vi-var', 'Variable',
        `Ce que montre la valeur « ${aim.value.name} » de « ${block} »${beside ? `, comme ${several(beside, 'autre pièce', 'autres pièces')}` : ''}.`),
      root === item && loneValue(host, item) ? maker(host, item) : null,
    ] : null,
  };
}
const aimedBy = (root, value) => root.from.items.filter((p) => p.var === value.id).length;

// Ce que dit, au survol, une pièce que rien ne lie.
export function waitingSaid(items, key) {
  const aim = valueAt(items, key);
  return aim ? `La valeur « ${aim.value.name} » de « ${aim.key} » n'est liée à aucune variable : glissez-en une dessus, ou choisissez-la dans la fiche.` : '';
}
// Ce que dit, au survol, chaque pièce d'un bloc : le nom de son modèle, puis la variable de chacune de ses valeurs. nom -> texte.
export function blocksSaid(items, vars) {
  const said = new Map();
  for (const root of items.filter(isBlock)) {
    const shown = (id) => (id ? variableOf(vars, id)?.name || `« ${id} » (introuvable)` : '(aucune)');
    const text = [ownTitle(root), ...valuesOf(items, root.id).map((v) => `${v.name} : ${shown(root.links?.[v.id])}`)].join('\n');
    for (const { id } of [root, ...piecesOf(items, root.id).values()]) said.set(id, text);
  }
  return said;
}

// --- Ce qui se fait des éléments choisis ------------------------------------------------------------------------------------------

const staleAmong = (host, roots) => roots.filter((root) => staleFrom(host, root));

// Reprend, dans ces blocs, ce que leurs modèles sont devenus.
export async function refreshOwn(host, keys) {
  try {
    const sources = new Map();
    for (const key of keys) {
      const name = sourceFor(itemOf(host, key))?.name;
      if (!name || sources.has(name)) continue;
      const element = await wholeOwn(name);
      sources.set(name, { element: fitted(host, element), images: await brought(host, element) });
    }
    if (!host.alive()) return;
    const made = [];
    host.change((m) => {
      for (const key of keys) {
        const root = m.items.find((it) => it.id === key);
        const next = isBlock(root) && sources.get(sourceFor(root)?.name);
        if (next) made.push(refreshBlock(m.items, key, next.element, { images: next.images, variables: host.vars(), fields: host.fields }));
      }
    });
    if (made.length) host.choose(made);
  } catch (err) {
    reportError(err);
  }
}

// Défait ces blocs : leurs pièces restent où elles sont.
export function loosenOwn(host, keys) {
  let tops = [];
  host.change((m) => {
    tops = keys.flatMap((key) => (isBlock(m.items.find((it) => it.id === key)) ? loosenBlock(m.items, key) : [key]));
  });
  host.choose(tops);
}

// Le nom qu'on propose pour l'élément que feraient ceux-ci : le titre d'un panneau, d'un cadre qui les tient tous ; le nom d'un modèle ;
// ce qu'est celui qui est seul.
function wouldBe(items, boxes) {
  const box = (it) => boxes.get(it.id) || { x: 0, y: 0, w: 0, h: 0 };
  const around = (a, b) => a.x <= b.x && a.y <= b.y && a.x + a.w >= b.x + b.w && a.y + a.h >= b.y + b.h;
  const first = items.find((it) => items.every((other) => around(box(it), box(other))));
  if (!first) return 'Élément';
  if (isBlock(first)) return first.from.name;
  return (typeof first.text === 'string' && first.text.trim()) || first.label || (items.length > 1 ? 'Élément' : nameOf(first.kind, first.role === 'control'));
}

// Garde ce qui est choisi comme un élément à soi : ses pièces, leurs réglages, leur place, leurs images. La vue ne change pas.
export async function keepOwn(host, keys = host.chosen()) {
  const { items, variables } = host.given ? host.given() : { items: host.items(), variables: host.vars() };
  const got = captured(items, keys, { boxes: host.boxes(), variables, fields: host.fields });
  if (!got) {
    toast('Un bouton d\'écran, une barre d\'écrans, une fenêtre restent à leur IHM : il n\'y a rien d\'autre à garder ici.', 'error', 6000);
    return;
  }
  const { element, images, left } = got;
  element.name = freeOwn(wouldBe(keys.map((key) => itemOf(host, key)), host.boxes()));
  try {
    const said = await askOwn({
      title: 'Garder comme élément', element,
      notes: left.length ? [remark('own-left', `Sans ${left.join(', ')}`, 'Ce qui mène à un écran ou ouvre une fenêtre n\'a de sens que dans son IHM.')] : [],
    });
    if (!said) return;
    const files = {};
    for (const name of images.filter(host.has)) files[name] = await base64Of(await api.viewFile(host.project, name));
    element.items = element.items.map((it) => pictured(it, (name) => files[name] && name));   // absente du dossier : une image à choisir
    const { element: kept } = await saveOwn({ ...element, ...said, key: newKey(), images: files });
    toast(`« ${kept.name} » est dans « Mes éléments ».`);
  } catch (err) {
    reportError(err);
  }
}

// Ce que les menus proposent pour les éléments choisis. prefix : le début de la clé de chaque entrée. Quand il n'y a rien à garder
// — rien de choisi, ou une fenêtre, un bouton d'écran, qui restent à leur IHM —, la barre de menus grise la dernière, et les autres
// s'en passent.
export function ownEntries(host, prefix) {
  const chosen = host.chosen();
  const items = host.items();
  const keeps = items.some((it) => chosen.includes(it.id) && !staysHome(it));
  const blocks = items.filter((it) => chosen.includes(it.id) && isBlock(it));
  const source = blocks.length === 1 && chosen.length === 1 ? sourceFor(blocks[0]) : null;
  const stale = staleAmong(host, blocks);
  const names = new Set(stale.map((root) => sourceFor(root).name));
  return [
    source ? { key: prefix + '-own-edit', label: `Modifier « ${source.name} »`, action: () => host.edit(source.name) } : null,
    stale.length ? {
      key: prefix + '-own-refresh', label: names.size > 1 ? 'Mettre à jour d\'après leurs modèles' : `Mettre à jour d'après « ${[...names][0]} »`, action: () => refreshOwn(host, stale.map((it) => it.id)),
    } : null,
    blocks.length ? { key: prefix + '-own-loosen', label: loosening(blocks), action: () => loosenOwn(host, chosen) } : null,
    keeps || prefix.startsWith('m-') ? { key: prefix + '-own-keep', label: 'Garder comme élément…', disabled: !keeps, action: () => keepOwn(host) } : null,
  ].filter(Boolean);
}
// Les mêmes, en boutons, dans la fiche de plusieurs éléments choisis.
export function ownButtons(host, prefix) {
  const entries = ownEntries(host, prefix);
  return entries.length ? h('div', { class: 'insp-actions' }, entries.map((x) => button(x.key, x.label, x.action))) : null;
}

// Ce que le menu d'une tuile de la palette y ajoute : mettre à jour, d'un coup, tous ceux de la vue qui sont d'un modèle d'avant.
export function tileEntries(host, element) {
  const stale = staleAmong(host, host.items().filter(isBlock)).filter((root) => sourceFor(root).name === element.name);
  return stale.length ? [{ label: stale.length > 1 ? `Mettre à jour les ${stale.length} de cette IHM` : 'Mettre à jour celui de cette IHM', action: () => refreshOwn(host, stale.map((it) => it.id)) }] : [];
}
