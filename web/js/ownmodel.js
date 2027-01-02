// ownmodel.js — « Mes éléments », ceux que l'utilisateur compose et garde : ce qu'on en fait, sans la page ni l'éditeur.
//
// Un élément à soi est au workspace, dans un fichier (src/ownelements.h) : { key, name, what, w, h, values, items, images }.
// « items » sont ses pièces, des éléments d'une vue (viewsheet.js), dont la place se compte de son coin ; « values »
// ([{ id, name, type, role }]), ce qu'elles montrent, ou ce que suivent leurs réglages : « var » et « more » d'une pièce, « var »
// d'une de ses règles (rules.js) en nomment une, qu'une variable du projet remplit une fois l'élément posé. « key » le désigne, même
// s'il change de nom.
//
// Posé, c'est un bloc : un élément de la vue qui garde ce qu'était son modèle ce jour-là (« from », sans ses images) et ce
// que montre chacune de ses valeurs (« links » : { valeur: variable }). Quand tout le modèle tient dans une pièce — un
// cadran ; un panneau, et ce qu'il contient —, le bloc est cette pièce ; sinon, un panneau sans fond ni bordure les réunit.
// Chaque pièce posée dit laquelle elle est dans le modèle (« piece »), et chacune de ses règles, la valeur qu'elle y suit (« value ») —
// celle qu'on a ajoutée ici n'en dit pas. Le programme n'en sait rien (programItem, src/view.cpp) : pour lui, ce sont des éléments
// comme les autres.
//
// Ce que l'utilisateur change au bloc y reste ; ce qu'il change au modèle n'y vient que s'il le demande (refreshBlock).
//
// Les gestes reçoivent les éléments d'une vue et les changent en place, comme ceux du designer (changeView). Ce module
// s'essaie sous Node (tests/elements_personnels.test.mjs).

import { clone } from './util.js';
import { namedOf, isEnum } from './types.js';
import { CALLBACK_KEYS } from './structures.js';
import { eachLead } from './popupedit.js';
import { isItemName } from './doc.js';
import { holdersOf, holdChain, withHeld, outermostOf, innerBox, lyingDock, dockOf, saysPage } from './sheet.js';
import { isDecor, decorBinds, isPopup, viewItems, variableOf, moreOf, moreChoices, sizeOf, boxSize, formsFor, roleChosen } from './viewsheet.js';
import { rulesOf, followed, sameLines, readOf, picturesOf, pictured } from './rules.js';
import { angleOf, boundsOf } from './decor.js';

// Le côté le plus court d'un élément d'une vue (kMinItemSide, src/view.cpp).
const LEAST = 10;
// Ce qui n'a de sens que dans son IHM : ce qui mène à un écran, une fenêtre.
const STAYS = ['nav', 'goto', 'popup'];
export const staysHome = (item) => STAYS.includes(item?.kind);
// Ce qui fait d'un élément un bloc, ou l'une de ses pièces, et que le programme ne reçoit pas (kOwnKeys, src/view.cpp).
const OWN = ['piece', 'from', 'links', 'images'];
// Ce qui rattache une pièce à la vue où elle est, et que son modèle ne garde pas : son écran, son rang de tabulation, ses VI
// de rappel.
const OF_ITS_VIEW = ['screen', 'tab', ...OWN, ...CALLBACK_KEYS];

const same = (a, b) => {
  if (a === b) return true;
  if (!a || !b || typeof a !== 'object' || typeof b !== 'object' || Array.isArray(a) !== Array.isArray(b)) return false;
  return [...new Set([...Object.keys(a), ...Object.keys(b)])].every((k) => same(a[k], b[k]));
};
const byName = (items) => new Map(items.map((it) => [it.id, it]));
const round = (v) => Math.round(v) + 0;   // jamais « −0 », qui n'est pas égal à zéro pour qui compare deux éléments
const whole = (v) => round(Number(v) || 0);

// --- Les noms ------------------------------------------------------------------------------------------------------------

// De quoi nommer un élément d'après un texte : sans accent ni espace, comme l'admet le cœur (isItemName).
export function stemOf(text, fallback = 'element') {
  const bare = String(text ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const stem = bare.replace(/[^a-z0-9]+/g, '_').replace(/^[0-9_]+/, '').slice(0, 20).replace(/_+$/, '');
  return isItemName(stem) ? stem : fallback;
}
// Un nom libre : celui-ci, sinon le premier qui l'est derrière lui. numbered : il porte toujours son numéro.
function freeOf(stem, taken, numbered = false) {
  if (!numbered && !taken.has(stem)) return stem;
  const head = stem.slice(0, 35) + (/[0-9]$/.test(stem.slice(0, 35)) ? '_' : '');
  for (let k = numbered ? 1 : 2; ; k++) {
    if (!taken.has(head + k)) return head + k;
  }
}
// Celui d'une pièce dans une vue : derrière celui de son bloc.
const pieceName = (block, piece, taken) => freeOf(`${block}_${piece}`.slice(0, 40), taken);

// --- Un modèle -----------------------------------------------------------------------------------------------------------

// Des pièces qui disent toutes leur rôle, celui de la valeur qu'elles montrent : un fichier écrit à la main peut le taire.
export function roled(items, values) {
  const roles = new Map(values.map((v) => [v.id, v.role]));
  return items.map((it) => (isDecor(it.kind) || it.role || !roles.has(it.var) ? it : { ...it, role: roles.get(it.var) }));
}
// Ce qu'un bloc garde de son modèle. Une pièce sans libellé y a le nom de sa valeur pour le sien : liée, elle reste comme on l'a vue en la
// composant. Celle qui est tout l'élément prend plutôt le nom de sa variable, comme un élément ordinaire.
export function modelOf({ key, name, w, h, values = [], items = [] }) {
  const names = new Map(values.map((v) => [v.id, v.name]));
  const said = (it) => (items.length < 2 || isDecor(it.kind) || it.label || !names.has(it.var) ? it : { ...it, label: names.get(it.var) });
  return clone({ key, name, w, h, values, items: roled(items, values).map(said) });
}
// Ses valeurs, comme les variables que ses pièces montrent (viewItems) : dans sa page, dans sa vignette. Celle dont le type est
// d'un projet n'en dit pas : une pièce se dessine alors comme si rien ne la liait.
export const valuesShown = (values) => values.filter((v) => v.type).map((v) => ({ id: v.id, name: v.name, scope: 'local', type: v.type, role: v.role }));
// Ses pièces du premier niveau, que les autres suivent.
const topsOf = (items) => outermostOf(holdersOf(items), items.map((it) => it.id));

// Une valeur de plus, sous un nom qu'aucune autre n'a.
export function addValue(values, name, type, control) {
  const names = new Set(values.map((v) => v.name));
  let said = name;
  for (let k = 2; names.has(said); k++) said = `${name} ${k}`;
  const id = freeOf(stemOf(said, 'valeur'), new Set(values.map((v) => v.id)));
  const value = { id, name: said, ...(type && !namedOf(type) ? { type } : {}), role: control ? 'control' : 'indicator' };
  values.push(value);
  return value;
}
// Le rôle d'une valeur est celui de la première pièce qui la montre ; celle que rien ne montre garde le sien.
export function keepRoles(values, items) {
  for (const value of values) {
    const item = items.find((it) => !isDecor(it.kind) && it.var === value.id);
    if (item) value.role = item.role === 'control' ? 'control' : 'indicator';
  }
}

// De combien un élément du modèle est tourné (decor.js).
const turnOfItem = (item) => angleOf({ decor: item.kind, props: item });

// Compte la place de ces éléments du coin de ce qu'ils couvrent ensemble, et rend sa taille. boxes : nom -> sa boîte sur la feuille,
// { x, y, w, h } ; celle d'un élément tourné est droite, et c'est ce qu'on en voit qui couvre.
function cornered(tops, boxes) {
  const places = tops.map((it) => boxes.get(it.id) || { x: whole(it.x), y: whole(it.y), w: whole(it.w), h: whole(it.h) });
  const rects = tops.map((it, k) => boundsOf(places[k], turnOfItem(it)));
  const x0 = Math.floor(Math.min(...rects.map((r) => r.x)));
  const y0 = Math.floor(Math.min(...rects.map((r) => r.y)));
  tops.forEach((it, k) => Object.assign(it, { x: Math.round(places[k].x) - x0, y: Math.round(places[k].y) - y0 }));
  return {
    w: Math.max(LEAST, Math.ceil(Math.max(...rects.map((r) => r.x + r.w))) - x0),
    h: Math.max(LEAST, Math.ceil(Math.max(...rects.map((r) => r.y + r.h))) - y0),
  };
}

// L'élément que font ces éléments d'une vue (keys, et ce qu'ils contiennent), sans nom encore. boxes : comme pour cornered ;
// variables, fields : ce que la vue montre (viewItems). Rien ne change dans la vue.
// Rend { element, images, left } : images, celles de ses décors, à y joindre ; left, les noms de ceux qui n'y entrent pas
// (STAYS). Rien, si aucun n'y entre.
export function captured(given, keys, { boxes, variables, fields }) {
  const items = clone(given);
  // Une pièce d'un bloc y reprend le nom qu'elle avait dans son modèle ; et un bloc y entre sans le panneau qui la tenait.
  const called = new Map(items.map((it) => [it.id, isItemName(it.piece || '') ? it.piece : it.id]));
  const awaited = awaitedIn(items);
  const rules = new Map(items.map((it) => [it, rulesOf(it)]));   // loosenBlock retire celles qui attendent
  const chosen = new Set(keys);
  for (const key of withHeld(holdersOf(items), keys)) {
    const root = items.find((it) => it.id === key);
    if (!isBlock(root) || !wraps(root)) continue;
    const tops = loosenBlock(items, key);
    if (chosen.delete(key)) tops.forEach((id) => chosen.add(id));
  }
  const inside = holdersOf(items);
  const all = withHeld(inside, chosen);
  const byId = byName(items);
  const stays = (it) => staysHome(it) || holdChain(inside, it.id).some((k) => all.has(k) && isPopup(byId.get(k).kind));
  const list = items.filter((it) => all.has(it.id));
  const kept = list.filter((it) => !stays(it));
  if (!kept.length) return null;
  const tops = new Set(outermostOf(inside, kept.map((it) => it.id)));

  // Le nom de chaque pièce : le sien, renuméroté depuis 1.
  const names = new Map();
  const taken = new Set();
  for (const it of kept) {
    const own = called.get(it.id);
    const stem = own.replace(/[0-9]+$/, '');
    names.set(it.id, stem !== own && isItemName(stem) ? freeOf(stem, taken, true) : freeOf(own, taken));
    taken.add(names.get(it.id));
  }

  // Ses valeurs : une par variable montrée, ou suivie par un réglage ; une aussi pour chaque élément que rien ne liait, et pour chaque
  // valeur qu'attendent les pièces d'un bloc. Une valeur a pour nom le libellé qu'on lit sur la première pièce qui la montre, si une
  // autre ne l'a pas déjà ; sinon, celui de la variable.
  const values = [];
  const byVariable = new Map();
  const valueOf = (v, label = '') => {
    const said = String(label).trim();
    const name = said && said.length <= 60 && !values.some((x) => x.name === said) ? said : v.name;
    if (!byVariable.has(v)) byVariable.set(v, addValue(values, name, v.type, v.role === 'control'));
    return byVariable.get(v);
  };
  const waited = (value) => {
    if (!byVariable.has(value)) byVariable.set(value, addValue(values, value.name, value.type, value.role === 'control'));
    return byVariable.get(value);
  };
  const shown = new Map(viewItems(kept, variables, fields).map((it) => [it.key, it]));
  // Ses réglages qui suivent une variable suivent la valeur qu'elle devient ; une règle qui n'en attendait aucune s'en va.
  const ruled = (src) => rules.get(src).map((rule) => {
    const v = variableOf(variables, rule.var);
    const value = v && readOf(v.type) ? valueOf(v) : !rule.var && awaited.has(rule) ? waited(awaited.get(rule)) : null;
    return value && { key: rule.key, var: value.id, map: clone(rule.map) };
  }).filter(Boolean);
  const pieces = kept.map((src) => {
    const item = clone(src);
    for (const k of [...OF_ITS_VIEW, 'var', 'more', 'rules']) delete item[k];
    // Ses valeurs à elle d'abord, puis celles que suivent ses réglages.
    const settle = () => {
      const own = ruled(src);
      if (own.length) item.rules = own;
      return item;
    };
    item.id = names.get(src.id);
    if (tops.has(src.id)) {
      delete item.in;
      delete item.page;
    } else {
      item.in = names.get(inside.get(src.id));
    }
    if (isDecor(item.kind)) {
      const v = decorBinds(item.kind) ? variableOf(variables, src.var) : null;
      if (v) item.var = valueOf(v).id;
      else if (awaited.has(src)) item.var = waited(awaited.get(src)).id;
      eachLead([item], (lead) => { delete lead.to; });
      return settle();
    }
    const it = shown.get(src.id);
    if (!it || it.alone) return settle();   // une horloge, un cadre web vivent sans variable
    const value = !it.loose ? valueOf(it.v, src.label) : awaited.has(src) ? waited(awaited.get(src)) : addValue(values, it.v.name, it.type, it.control);
    Object.assign(item, { kind: it.style, var: value.id, role: value.role });
    if (kept.length > 1 && item.label === value.name) delete item.label;   // c'est le sien d'office (modelOf), même si la valeur change de nom
    if (it.loose) return settle();
    if (it.v.base && !item.base) item.base = it.v.base;
    const more = moreOf(it, variables, fields).map((v) => valueOf(v).id);
    if (more.length) item.more = more;
    return settle();
  });
  const size = cornered(pieces.filter((it, k) => tops.has(kept[k].id)), new Map(kept.map((it) => [names.get(it.id), boxes.get(it.id)])));
  return {
    element: { name: '', ...size, values, items: pieces },
    images: [...new Set(pieces.flatMap(picturesOf))],
    left: list.filter(stays).map((it) => it.id),
  };
}

// Ce qu'attendent les pièces des blocs que rien ne lie encore : la pièce, ou l'une de ses règles -> la valeur du modèle, la même pour
// toutes celles d'un bloc qui l'attendent.
function awaitedIn(items) {
  const out = new Map();
  for (const root of items.filter(isBlock)) {
    const { from } = clone({ from: root.from });
    const said = (id) => from.values.find((v) => v.id === id);
    for (const [piece, item] of piecesOf(items, root.id)) {
      const value = said(from.items.find((p) => p.id === piece)?.var);
      if (value && !item.var) out.set(item, value);
      for (const rule of rulesOf(item)) if (!rule.var && said(rule.value)) out.set(rule, said(rule.value));
    }
  }
  return out;
}

// L'élément que fait sa page, prêt à garder : sa taille est celle de ce que ses pièces couvrent, d'où leur place se compte ; de ses
// valeurs, il garde celles qu'une pièce montre. boxes : comme pour cornered.
export function settled(element, boxes) {
  const items = clone(element.items);
  const tops = new Set(topsOf(items));
  const size = cornered(items.filter((it) => tops.has(it.id)), boxes);
  const used = new Set(items.flatMap(namedBy));
  return { ...element, ...size, values: element.values.filter((v) => used.has(v.id)), items };
}

// Les valeurs que nomme une pièce d'un modèle : celle qu'elle montre, celles qu'elle montre avec elle, celles que suivent ses réglages.
const namedBy = (piece) => [piece.var, ...(Array.isArray(piece.more) ? piece.more : []), ...followed(piece)].filter(Boolean);

// --- Un bloc -------------------------------------------------------------------------------------------------------------

export const isBlock = (item) => !!item?.from && typeof item.from === 'object' && Array.isArray(item.from.items) && Array.isArray(item.from.values);
// Ses pièces sont-elles dans un panneau à lui, qui n'est pas l'une d'elles ?
const wraps = (root) => !root.piece;
// Ce panneau, parmi les éléments d'une vue : il ne se voit pas, et ne tient que les pièces de son bloc.
export const isWrapper = (item) => isBlock(item) && wraps(item);
// Le bloc où est un élément — lui-même, ou celui qui le contient, le plus au-dehors ; '' s'il n'est dans aucun.
export function blockOf(items, id, inside = holdersOf(items)) {
  const byId = byName(items);
  return [id, ...holdChain(inside, id)].reverse().find((k) => isBlock(byId.get(k))) || '';
}
// Ce que tient un bloc : lui, et tout ce qu'il contient.
function heldBy(items, key) {
  const all = withHeld(holdersOf(items), [key]);
  return items.filter((it) => all.has(it.id));
}
// Le bloc dont un élément serait une pièce : lui-même s'il en est un, sinon le plus proche qui le contient ; '' s'il n'est dans
// aucun.
function nearestOf(items, id, inside = holdersOf(items), byId = byName(items)) {
  return [id, ...holdChain(inside, id)].find((k) => isBlock(byId.get(k))) || '';
}
// Les pièces d'un bloc, d'après leur nom dans le modèle. Celles d'un autre, posé dedans, sont à lui.
export function piecesOf(items, key) {
  const inside = holdersOf(items);
  const byId = byName(items);
  return new Map(heldBy(items, key).filter((it) => it.piece && nearestOf(items, it.id, inside, byId) === key).map((it) => [it.piece, it]));
}

// De bloc en bloc, du dehors vers le dedans, jusqu'à cet élément.
function pathTo(items, id, inside = holdersOf(items)) {
  const byId = byName(items);
  return [id, ...holdChain(inside, id)].reverse().filter((k) => k === id || isBlock(byId.get(k)));
}
// Ce que choisit un clic sur un élément, comme dans un groupe de formes : le bloc où il est ; une fois qu'on a choisi quelque chose
// dans ce bloc (chosen), ce qui y est sous la souris.
export function clickedIn(items, id, chosen) {
  const inside = holdersOf(items);
  return pathTo(items, id, inside).find((k) => k === id || ![...chosen].some((c) => holdChain(inside, c).includes(k)));
}
// Et un second clic au même endroit, le bloc une fois choisi (key) : ce qui est dedans.
export function deeperIn(items, id, key) {
  const path = pathTo(items, id);
  return path[path.indexOf(key) + 1] || key;
}
// Les blocs où sont ces éléments, chacun le plus proche de ceux qui le contiennent : celui que cerne le canevas pendant qu'on règle une de
// ses pièces, et où revient Échap.
export function blocksAround(items, keys) {
  const inside = holdersOf(items);
  const byId = byName(items);
  return new Set([...keys].map((id) => holdChain(inside, id).find((k) => isBlock(byId.get(k)))).filter(Boolean));
}

// La valeur que montre une pièce d'un bloc : { key, le nom du bloc ; value }. Rien pour un autre élément.
export function valueAt(items, id) {
  const key = nearestOf(items, id);
  const item = items.find((it) => it.id === id);
  if (!key || !item.piece) return null;
  const { from } = items.find((it) => it.id === key);
  const value = from.values.find((v) => v.id === from.items.find((p) => p.id === item.piece)?.var);
  return value ? { key, value } : null;
}

// Les valeurs d'un bloc que montrent ses pièces : celle dont on a retiré ici toutes les pièces n'attend plus rien.
export function valuesOf(items, key) {
  const { from } = items.find((it) => it.id === key);
  const pieces = piecesOf(items, key);
  const seen = new Set(from.items.filter((p) => pieces.has(p.id)).flatMap(namedBy));
  return from.values.filter((v) => seen.has(v.id));
}

// Ce que lierait une variable lâchée sur un élément d'un bloc : { key, value }, la valeur qu'il montre, sinon l'une de celles que suivent
// ses réglages, sinon la première que rien ne lie et qui l'admet — admits(modèle, valeur). Rien s'il n'y en a pas.
export function valueFor(items, id, admits) {
  const key = nearestOf(items, id);
  if (!key) return null;
  const { from, links } = items.find((it) => it.id === key);
  const free = valuesOf(items, key).filter((v) => !links?.[v.id] && admits(from, v));
  const own = namedBy(from.items.find((p) => p.id === items.find((it) => it.id === id).piece) || {});
  const value = own.map((said) => free.find((v) => v.id === said)).find(Boolean) || free[0];
  return value ? { key, value } : null;
}

// Les noms que prennent des copies de blocs, et de leurs pièces : ancien -> nouveau. sources : ce qu'on recopie ; taken : les noms
// déjà pris dans la vue. Les autres éléments n'y sont pas.
export function copyNames(sources, taken) {
  const used = new Set(taken);
  const names = new Map();
  const give = (id, name) => {
    names.set(id, name);
    used.add(name);
  };
  for (const root of sources.filter(isBlock)) {
    give(root.id, freeOf(stemOf(root.from.name), used, true));
    for (const [piece, item] of piecesOf(sources, root.id)) if (item !== root) give(item.id, pieceName(names.get(root.id), piece, used));
  }
  return names;
}
// Un élément prend un autre nom : les pièces d'un bloc nommées derrière lui le suivent, si leur nouveau nom est libre. Rend les noms qui
// changent, ancien -> nouveau.
export function newNames(items, key, name) {
  const names = new Map([[key, name]]);
  const taken = new Set([...items.map((it) => it.id), name]);
  for (const { id } of piecesOf(items, key).values()) {
    const said = name + id.slice(key.length);
    if (id === key || !id.startsWith(key + '_') || said.length > 40 || taken.has(said)) continue;
    names.set(id, said);
    taken.add(said);
  }
  return names;
}

// Le bloc de chaque pièce d'une vue : l'élément -> l'élément. Pour tidyBlocks, avant un geste.
export function blocksOf(items) {
  const inside = holdersOf(items);
  const byId = byName(items);
  return new Map(items.filter((it) => it.piece).map((it) => [it, byId.get(nearestOf(items, it.id, inside, byId))]));
}

// Après un geste, quel qu'il soit : ce qu'on a sorti d'un bloc, ou recopié à côté de lui, n'en est plus une pièce ; et un bloc dont on a
// retiré toutes les pièces n'en est plus un. was : ce que rendait blocksOf avant ce geste.
export function tidyBlocks(items, was) {
  const now = blocksOf(items);
  const seen = new Map(items.filter(isBlock).map((root) => [root, new Set(wraps(root) ? [] : [root.piece])]));
  // Celles d'avant d'abord : d'une pièce et de sa copie, c'est la pièce qui le reste.
  for (const it of [...now.keys()].sort((a, b) => was.has(b) - was.has(a))) {
    if (isBlock(it)) continue;
    const root = now.get(it);
    const stayed = root && (!was.has(it) || was.get(it) === root) && !seen.get(root).has(it.piece) && root.from.items.some((p) => p.id === it.piece);
    if (stayed) seen.get(root).add(it.piece);
    else delete it.piece;
  }
  for (const [root, pieces] of seen) if (!pieces.size) loosenBlock(items, root.id);
}

// Une pièce telle que la dit le modèle, sous ces noms-là, et que rien ne lie encore.
function born(piece, names, images) {
  const item = { ...pictured(clone(piece), named(images)), id: names.get(piece.id), piece: piece.id };
  if (names.has(piece.in)) item.in = names.get(piece.in);
  else delete item.in;
  delete item.var;
  delete item.more;
  if (item.rules) item.rules = rulesOf(item).map(({ key, var: value, map }) => ({ key, value, map }));
  return item;
}
// Le nom qu'a ici une image du modèle, quand elle a dû en changer.
const named = (images) => (name) => images?.[name] || name;

// Les éléments d'un bloc neuf, lui d'abord. taken : les noms déjà pris dans la vue ; images : { image du modèle: son nom dans
// le dossier de la vue }, pour celles qui ont dû en changer. Sa place, son écran, ce qui le contient sont à qui le pose.
export function newBlock(element, { taken = [], images = {} } = {}) {
  const from = modelOf(element);
  const used = new Set(taken);
  const id = freeOf(stemOf(from.name), used, true);
  used.add(id);
  const tops = topsOf(from.items);
  const lone = tops.length === 1;
  const names = new Map();
  for (const piece of from.items) {
    names.set(piece.id, lone && piece.id === tops[0] ? id : pieceName(id, piece.id, used));
    used.add(names.get(piece.id));
  }
  const made = from.items.map((piece) => ({ ...born(piece, names, images), ...(!lone && tops.includes(piece.id) ? { in: id } : {}) }));
  const root = lone ? made.find((it) => it.id === id) : holderFor(id, from);
  Object.assign(root, { from, links: {} }, Object.keys(images).length ? { images } : {});
  const items = [root, ...made.filter((it) => it !== root)];
  linkPieces(items, id);
  return items;
}
// Le panneau qui tient les pièces d'un bloc, et qui ne se voit pas.
const holderFor = (id, { w, h }) => ({ id, kind: 'panel', hollow: true, borderWidth: 0, w, h });

// Ce que montrent les pièces que rien ne lie encore : nom de l'élément -> celui de sa valeur, que le canevas écrit à la place de
// celui d'une variable.
export function valueNames(items) {
  const names = new Map();
  for (const root of items.filter(isBlock)) {
    const said = new Map(root.from.values.map((v) => [v.id, v.name]));
    const pieces = piecesOf(items, root.id);
    for (const { id, var: value } of root.from.items) {
      const item = pieces.get(id);
      if (item && !item.var && said.has(value)) names.set(item.id, said.get(value));
    }
  }
  return names;
}

// Cette variable convient-elle à cette valeur : chaque pièce qui montre la valeur sait-elle la montrer ? Son rôle est à qui l'offre :
// une vue n'en donne qu'un à chaque variable.
export function suits(from, value, v, fields) {
  const control = value.role === 'control';
  return from.items.every((piece) => {
    const beside = Array.isArray(piece.more) && piece.more.includes(value.id);
    if (beside && !moreChoices({ style: piece.kind, v: { id: '' } }, [{ ...v, role: value.role }], fields).length) return false;
    // Un de ses réglages la suit : ses lignes sont écrites pour ce type-là. D'une énumération d'un autre projet, on ne le sait plus.
    if (followed(piece).includes(value.id) && !(value.type ? sameLines(value.type, v.type) : isEnum(v.type))) return false;
    if (piece.var !== value.id) return true;
    if (piece.kind === 'menu') return control && v.type === 'string';
    if (piece.kind === 'tabs') return saysPage(v.type);
    return formsFor(v.type, control, fields).some(([id]) => id === piece.kind);
  });
}

// Lie les valeurs d'un bloc. links : { valeur: l'identifiant d'une variable, ou rien pour la délier } ; variables : celles que la vue
// peut montrer. Une variable dont la vue choisit le rôle prend celui de la valeur.
export function linkBlock(items, key, links, variables) {
  const root = items.find((it) => it.id === key);
  const { from, links: was } = root;
  const now = { ...was, ...links };
  root.links = Object.fromEntries(from.values.filter((value) => now[value.id]).map((value) => [value.id, now[value.id]]));
  const pieces = piecesOf(items, key);
  for (const piece of from.items) {
    const item = pieces.get(piece.id);
    for (const rule of rulesOf(item)) {
      if (!rule.value) continue;   // celle qu'on a ajoutée ici
      if (root.links[rule.value]) rule.var = root.links[rule.value];
      else delete rule.var;
    }
    if (!item || !piece.var || isDecor(item.kind) !== isDecor(piece.kind)) continue;   // une horloge n'attend pas de valeur : ce qu'on y lie ici y reste
    const said = root.links[piece.var];
    if (said) item.var = said;
    else delete item.var;
    if (isDecor(piece.kind)) continue;
    const v = said ? variableOf(variables, said) : null;
    if (piece.role && (!v || roleChosen(v))) item.role = piece.role;
    else delete item.role;
    // Ses autres courbes : celles de ses valeurs, puis celles qu'on y a ajoutées ici.
    const beside = besideOf(piece, was);
    const more = [...new Set([...besideOf(piece, root.links), ...(Array.isArray(item.more) ? item.more : []).filter((id) => !beside.includes(id))])];
    if (more.length) item.more = more;
    else delete item.more;
  }
}
// Dans l'IHM d'un projet textuel, ce que suivent les réglages d'un élément à soi est la valeur d'une de ses pièces (« piece », ownToCode,
// codeui.js) : tant qu'on n'y a pas choisi celle d'un autre élément, ils suivent celle-là.
function linkPieces(items, key) {
  const root = items.find((it) => it.id === key);
  const pieces = piecesOf(items, key);
  const free = root.from.values.filter((v) => v.piece && !root.links?.[v.id] && pieces.has(v.piece));
  if (free.length) linkBlock(items, key, Object.fromEntries(free.map((v) => [v.id, pieces.get(v.piece).id])), []);
}
// Là, un réglage suit un élément par son ID : ces éléments en ont changé (names : ancien -> nouveau).
export function followNames(items, names) {
  for (const item of items) {
    for (const rule of rulesOf(item)) if (names.has(rule.var)) rule.var = names.get(rule.var);
    for (const [value, id] of Object.entries(item.links || {})) if (names.has(id)) item.links[value] = names.get(id);
  }
}

// Les variables liées aux valeurs qu'une pièce montre avec la sienne.
const besideOf = (piece, links) => (piece.more || []).map((id) => links?.[id]).filter(Boolean);

// --- Sa taille -----------------------------------------------------------------------------------------------------------

const scaled = (v, ratio) => Math.max(0, Math.round(v * ratio));
const longer = (v, ratio) => Math.max(LEAST, Math.round(v * ratio));

// Ce que deviennent la place et les côtés d'une boîte quand ce qui la tient s'étire de tant (by : { x, y }) : { x(v), y(v), w(v), h(v),
// shift (de même, un décalage de sa place : { x(v), y(v) }) }. size : ses côtés d'avant, s'ils sont connus ; still : celui que son
// dessin impose. Tournée d'angle, elle garde son angle : c'est la place de son centre qui s'étire, et, couchée sur le côté, sa largeur
// suit la hauteur.
function stretcher(size, by, angle, still = '') {
  const lying = Math.abs(Math.abs(angle) - 90) <= 45;
  const rate = { x: by.x, y: by.y, w: lying ? by.y : by.x, h: lying ? by.x : by.y };
  const side = (k) => (v) => (rate[k] === 1 || still === k || !(v > 0) ? v : longer(v, rate[k]));
  const place = (k, d) => (v) => {
    if (!angle) return rate[k] === 1 ? v : scaled(whole(v), rate[k]);
    const was = size[d] > 0 ? size[d] : 0;
    return round((whole(v) + was / 2) * rate[k] - side(d)(was) / 2);
  };
  const shift = Object.fromEntries(['x', 'y'].map((k) => [k, (v) => round(v * rate[k])]));
  return { x: place('x', 'w'), y: place('y', 'h'), w: side('w'), h: side('h'), shift };
}
// Une taille, un décalage qui suivent une valeur : les lignes de la règle s'étirent de même.
function stretched({ key, map }, to) {
  const by = to.shift[key] || { w: to.w, h: to.h }[key];
  return by ? map.map(([at, v]) => [at, typeof v === 'number' ? by(v) : v]) : map;
}

// Où sont les pièces d'un modèle étiré à cette taille : nom -> { x, y, w, h, rules (ses règles, étirées de même) }. Le côté que le
// modèle laisse à son contenu, ou que son dessin impose — l'épaisseur d'un trait, d'une barre de menus —, ne s'étire pas : il y est
// comme le modèle le dit.
function laid(from, size) {
  const byId = byName(from.items);
  const inside = holdersOf(from.items);
  const drawn = new Map(viewItems(from.items, valuesShown(from.values), () => []).map((it) => [it.key, it]));
  const spots = new Map();
  // De combien s'étire ce que tient un conteneur du modèle — ou, au premier niveau, le modèle.
  const stretch = (id) => {
    if (!id) return { x: size.w / from.w, y: size.h / from.h };
    const [was, now] = [innerBox(byId.get(id)), innerBox({ ...byId.get(id), ...sidesOf(spotOf(id)) })];
    return { x: was.w ? now.w / was.w : 1, y: was.h ? now.h / was.h : 1 };
  };
  const spotOf = (id) => {
    if (spots.has(id)) return spots.get(id);
    const piece = byId.get(id);
    const by = stretch(inside.get(id));
    const it = drawn.get(id);
    const still = !it ? '' : it.decor === 'menu' ? (lyingDock(dockOf(piece)) ? 'h' : 'w') : sizeOf(it).fixed;
    const base = it ? boxSize(it) : { w: 0, h: 0 };
    const to = stretcher(base, by, turnOfItem(piece), still);
    // Un côté que le modèle ne dit pas ne s'écrit que s'il change.
    const side = (k) => { const v = to[k](base[k]); return v === base[k] ? piece[k] : v; };
    const spot = { x: to.x(piece.x), y: to.y(piece.y), w: side('w'), h: side('h'), rules: rulesOf(piece).map((rule) => ({ ...rule, map: stretched(rule, to) })) };
    spots.set(id, spot);
    return spot;
  };
  for (const id of byId.keys()) spotOf(id);
  return spots;
}
// Les côtés d'un élément qui en règle.
const sidesOf = ({ w, h }) => ({ ...(w > 0 ? { w } : {}), ...(h > 0 ? { h } : {}) });
const blockSize = (root) => ({ w: root.from.w, h: root.from.h, ...sidesOf(root) });
// De combien s'étire ce que tient un conteneur dont la taille change ; pour un élément qui n'en est pas un, cela ne sert pas.
function stretchOf(was, now) {
  const [a, b] = [innerBox(was), innerBox(now)];
  return { x: a.w ? b.w / a.w : 1, y: a.h ? b.h / a.h : 1 };
}
const put = (item, k, value) => {
  if (value === undefined) delete item[k];
  else item[k] = value;
};

// Donne cette taille à un bloc (given : { w, h }, ou l'un des deux ; rien pour un côté : celui de son modèle) : ce qu'il contient
// s'étire avec lui. Une pièce restée où son modèle la met y revient au pixel près, quoi qu'on ait fait de sa taille entre-temps ;
// celle qu'on a déplacée ou retaillée suit, dans la même proportion.
export function resizeBlock(items, key, given) {
  const root = items.find((it) => it.id === key);
  const was = blockSize(root);
  const first = wraps(root) ? root.from : root.from.items.find((p) => p.id === root.piece) || {};
  const now = Object.fromEntries(Object.entries(given).map(([k, v]) => [k, v > 0 ? v : root.from[k]]));
  const [before, after] = [laid(root.from, was), laid(root.from, { ...was, ...sidesOf(now) })];
  const inside = holdersOf(items);
  const depth = (it) => holdChain(inside, it.id).length;
  // Les conteneurs d'abord, du dehors vers le dedans : ce qu'ils tiennent s'étire comme leur intérieur.
  const rates = new Map([[key, stretchOf(root, { ...root, ...now })]]);
  const own = new Set(piecesOf(items, key).values());
  for (const item of heldBy(items, key).filter((it) => it !== root).sort((a, b) => depth(a) - depth(b))) {
    const by = rates.get(inside.get(item.id));
    const old = { ...item };
    const [a, b] = own.has(item) ? [before.get(item.piece), after.get(item.piece)] : [];
    const to = stretcher(old, by, turnOfItem(item));
    for (const k of ['x', 'y', 'w', 'h']) {
      if (a && item[k] === a[k]) put(item, k, b[k]);
      else if (item[k] !== undefined) item[k] = to[k](item[k]);
    }
    // De même les lignes de ses règles : celles du modèle y reviennent, celles qu'on a changées suivent.
    for (const rule of rulesOf(item)) {
      const k = a ? a.rules.findIndex((r) => r.key === rule.key && r.var === rule.value && same(r.map, rule.map)) : -1;
      rule.map = k < 0 ? stretched(rule, to) : clone(b.rules[k].map);
    }
    rates.set(item.id, stretchOf(old, item));
  }
  Object.assign(root, now);
  for (const k of Object.keys(given)) if (!(given[k] > 0)) put(root, k, first[k]);   // une hauteur que le modèle laisse à son contenu
}

// --- Son modèle a changé --------------------------------------------------------------------------------------------------

// Le modèle d'un bloc, parmi les éléments de l'utilisateur : celui qui a sa clé, même s'il a changé de nom — de deux copies, celle qui
// porte encore le sien — ; à défaut, celui de son nom.
export function sourceOf(root, elements) {
  const { key, name } = root.from;
  const own = key ? elements.filter((e) => e.key === key) : [];
  return own.find((e) => e.name === name) || own[0] || elements.find((e) => e.name === name) || null;
}
// Ce modèle n'est plus celui qu'on a posé. Il l'est encore, sous un autre nom.
export const isStale = (root, element) => !same({ ...root.from, key: '', name: '' }, { ...modelOf(element), key: '', name: '' });

// Le même bloc, recopié dans une IHM où son modèle se pose autrement (ownToCode, codeui.js) : rien ne l'y lie encore, et chacune de ses
// pièces porte ce que ce modèle dit de sa valeur.
export function recastBlock(items, key, element) {
  const root = items.find((it) => it.id === key);
  root.from = modelOf(element);
  root.links = {};
  const pieces = piecesOf(items, key);
  for (const piece of root.from.items) {
    const item = pieces.get(piece.id);
    if (item?.kind === piece.kind) for (const k of ['type', 'curves']) put(item, k, piece[k] && clone(piece[k]));
  }
  linkPieces(items, key);
}

// Ce que la reprise d'un modèle compare à part : ce qui tient une pièce, sa place, ce qui la lie.
const APART = ['id', 'in', 'page', 'screen', 'x', 'y', 'w', 'h', 'var', 'more', 'role', 'rules', ...OWN];
// Les réglages d'une pièce : ceux que l'utilisateur a changés ici (ours, comparés à base, le modèle d'alors) restent ; les autres
// sont ceux du modèle d'aujourd'hui (theirs).
function merged(ours, base, theirs) {
  const out = {};
  for (const k of new Set([...Object.keys(theirs), ...Object.keys(ours)])) {
    const value = same(ours[k], base[k]) ? theirs[k] : ours[k];
    if (value !== undefined && !APART.includes(k)) out[k] = value;
  }
  return out;
}

// Une règle d'une pièce posée, telle que son modèle la dirait ; et celle d'un modèle, sur une pièce que rien ne lie encore.
const said = ({ key, value, map }) => ({ key, var: value, map });
const asked = ({ key, var: value, map }) => ({ key, value, map: clone(map) });
const putRules = (item, rules) => put(item, 'rules', rules.length ? rules : undefined);
// Les règles d'une pièce du modèle, à cette taille du bloc, ses images sous le nom qu'elles ont ici.
const rulesAt = (piece, spot, images) => rulesOf(pictured({ ...piece, rules: spot?.rules }, named(images)));

// Reprend dans un bloc ce que son modèle est devenu : ce qu'on y a changé, retiré, ajouté reste. images : comme pour newBlock ;
// variables, fields : comme pour linkBlock et suits. Rend le nom du bloc : sa pièce unique garde le sien, et si d'autres la
// rejoignent, un panneau les tient, sous un nom de plus.
export function refreshBlock(items, key, element, { images = {}, variables = [], fields = () => [] } = {}) {
  const root = items.find((it) => it.id === key);
  const { from } = root;
  const next = modelOf(element);
  const was = blockSize(root);
  const now = { w: longer(next.w, was.w / from.w), h: longer(next.h, was.h / from.h) };
  const [before, after] = [laid(from, was), laid(next, now)];
  const inside = holdersOf(items);
  const held = heldBy(items, key);
  const ours = piecesOf(items, key);
  const base = byName(from.items);
  const baseIn = holdersOf(from.items);
  const nextIn = holdersOf(next.items);

  // Ses pièces, à présent : celles du modèle, sans celles qu'on a retirées ici ni ce qu'elles contiendraient.
  const dropped = (id) => base.has(id) && !ours.has(id);
  const pieces = next.items.filter(({ id }) => ours.has(id) || ![id, ...holdChain(nextIn, id)].some(dropped));
  const taken = new Set(items.map((it) => it.id));
  const names = new Map();
  for (const { id } of pieces) if (ours.has(id)) names.set(id, ours.get(id).id);
  const tops = topsOf(next.items);
  const lone = !wraps(root) && tops.length === 1 && pieces.some(({ id }) => id === tops[0]);
  // La pièce unique qui en remplace une autre prend son nom : c'est encore lui.
  if (lone && !names.has(tops[0]) && !names.has(root.piece)) names.set(tops[0], key);
  for (const { id } of pieces) {
    if (!names.has(id)) names.set(id, pieceName(key, id, taken));
    taken.add(names.get(id));
  }
  const block = lone ? names.get(tops[0]) : wraps(root) ? key : pieceName(key, 'bloc', taken);
  const own = new Set(ours.values());
  const extras = held.filter((it) => it !== root && !own.has(it));   // ce qu'on y a posé ici, d'autres blocs compris
  const there = new Set([block, ...names.values(), ...extras.map((it) => it.id)]);

  const made = pieces.map((piece) => {
    const mine = ours.get(piece.id);
    const spot = after.get(piece.id);
    const home = names.get(nextIn.get(piece.id)) || block;
    const id = names.get(piece.id);
    if (!mine) {
      const item = { ...born(piece, names, images), in: home };
      for (const k of ['x', 'y', 'w', 'h']) put(item, k, spot[k]);
      putRules(item, rulesAt(piece, spot, images).map(asked));
      return item;
    }
    const old = base.get(piece.id) || {};
    const item = { id, ...merged(mine, pictured(old, named(root.images)), pictured(piece, named(images))), piece: piece.id };
    // Ses règles d'un bloc : celles du modèle, si l'on n'a rien changé à celles d'alors ; sinon celles d'ici. Celle d'une valeur que le
    // modèle n'a plus garde sa variable, comme si on l'avait ajoutée ici.
    const kept = same(rulesOf(mine).map(said), rulesAt(old, before.get(piece.id), root.images));
    putRules(item, kept ? rulesAt(piece, spot, images).map(asked) : rulesOf(mine).map(({ value, ...rule }) => (next.values.some((v) => v.id === value) ? { ...rule, value } : rule)).filter((r) => r.value || r.var));
    if (!piece.var) for (const k of ['var', 'role', 'more']) put(item, k, (old.var ? piece : mine)[k]);
    else if (Array.isArray(mine.more)) item.more = mine.more.filter((id) => !besideOf(old, root.links).includes(id));   // linkBlock y remet les siennes
    // Ce qui la tient : ce que dit le modèle, sauf si on l'a mise ailleurs ici ; sa place se compte alors de là.
    const wasIn = names.get(baseIn.get(piece.id)) || ours.get(baseIn.get(piece.id))?.id || key;
    const moved = mine !== root && there.has(inside.get(mine.id)) && (inside.get(mine.id) !== wasIn || mine.page !== old.page);
    item.in = moved ? inside.get(mine.id) : home;
    put(item, 'page', moved ? mine.page : piece.page);
    const stayed = mine !== root && baseIn.get(piece.id) === nextIn.get(piece.id);
    for (const k of ['x', 'y', 'w', 'h']) {
      const place = k === 'x' || k === 'y';
      const own = mine[k] !== before.get(piece.id)?.[k] && (place ? moved || stayed : true);
      put(item, k, own || (place && moved) ? mine[k] : spot[k]);
    }
    return item;
  });
  // Ce qu'on a posé soi-même dans le bloc y reste ; ce que tenait une pièce qui n'est plus se voit à la même place.
  for (const it of extras) {
    if (there.has(it.in)) continue;
    const at = shiftOf(items, inside, it.in, key);
    Object.assign(it, { in: block, x: whole(it.x) + at.x, y: whole(it.y) + at.y });
    delete it.page;
  }

  let top = made.find((it) => it.id === block);
  if (!top) {
    top = wraps(root) ? { ...root, ...now } : holderFor(block, now);
    made.unshift(top);
  }
  for (const k of ['x', 'y', 'in', 'page', 'screen']) put(top, k, root[k]);
  const fits = ([id, said]) => {
    const value = next.values.find((v) => v.id === id);
    const v = variableOf(variables, said);
    return value && (!v || suits(next, value, v, fields));
  };
  Object.assign(top, { from: next, links: Object.fromEntries(Object.entries(root.links || {}).filter(fits)) });
  put(top, 'images', Object.keys(images).length ? images : undefined);

  const order = inOrder([...made.filter((it) => it !== top), ...extras], from.items.map((p) => ours.get(p.id)?.id), held.map((it) => it.id));
  const at = items.indexOf(root);
  const gone = new Set(held);
  const beside = [items.slice(0, at), items.slice(at)].map((list) => list.filter((it) => !gone.has(it)));
  items.splice(0, items.length, ...beside[0], top, ...order, ...beside[1]);
  linkBlock(items, block, {}, variables);
  linkPieces(items, block);
  return block;
}
// De combien le coin de l'intérieur de ce conteneur est loin de celui du bloc.
function shiftOf(items, inside, holder, key) {
  const byId = byName(items);
  const at = { x: 0, y: 0 };
  for (const id of [holder, ...holdChain(inside, holder)]) {
    if (id === key || !byId.has(id)) break;
    const inner = innerBox(byId.get(id));
    at.x += whole(byId.get(id).x) + inner.x;
    at.y += whole(byId.get(id).y) + inner.y;
  }
  return at;
}
// L'ordre où se dessinent les éléments d'un bloc repris (list, dans celui du modèle) : le leur, si l'on n'y a rien changé ici ; sinon
// celui d'ici, où chacun de ceux qui arrivent suit celui qu'il suit dans le modèle. was, now : les noms, dans l'ordre du
// modèle d'alors et dans celui d'ici.
function inOrder(list, was, now) {
  const present = new Set(list.map((it) => it.id));
  const ranks = now.filter((id) => present.has(id));
  if (same(was.filter((id) => present.has(id)), ranks)) return list;
  list.forEach((it, k) => {
    if (!ranks.includes(it.id)) ranks.splice(k ? ranks.indexOf(list[k - 1].id) + 1 : 0, 0, it.id);
  });
  return [...list].sort((a, b) => ranks.indexOf(a.id) - ranks.indexOf(b.id));
}

// Défait un bloc : ses pièces sont des éléments comme les autres, là où elles étaient, et gardent leurs variables. Un autre bloc, posé
// dedans, en reste un. Rend les noms de celles que rien d'autre ne tient.
export function loosenBlock(items, key) {
  const root = items.find((it) => it.id === key);
  const held = heldBy(items, key).filter((it) => it !== root);
  const wrapped = wraps(root);
  for (const it of [root, ...piecesOf(items, key).values()]) {
    putRules(it, rulesOf(it).filter((rule) => rule.var).map(({ value, ...rule }) => rule));   // une règle qui attendait sa valeur s'en va
    for (const k of OWN) delete it[k];
  }
  if (!wrapped) return [key];
  // Son panneau s'en va : ce qu'il tenait prend sa place dans la vue, et son état.
  const tops = held.filter((it) => it.in === key);
  const inner = innerBox(root);
  for (const it of tops) {
    Object.assign(it, { x: whole(root.x) + inner.x + whole(it.x), y: whole(root.y) + inner.y + whole(it.y) });
    for (const k of ['in', 'page', 'screen']) put(it, k, root[k]);
    for (const k of ['dimmed', 'invisible']) if (root[k]) it[k] = root[k];
  }
  const at = items.indexOf(root);
  const out = new Set([root, ...held]);
  const beside = [items.slice(0, at), items.slice(at)].map((list) => list.filter((it) => !out.has(it)));
  items.splice(0, items.length, ...beside[0], ...held, ...beside[1]);
  return tops.map((it) => it.id);
}

// --- Sur la face-avant d'un VI ---------------------------------------------------------------------------------------------

// Le nom de la variable qui vient avec une valeur d'un bloc : celui de la valeur, derrière celui du bloc — sauf si le bloc n'a qu'une pièce,
// qu'elle nomme alors.
export const variableFor = (block, { items }, value) => (items.length > 1 ? `${block} ${value.name}` : value.name);
// Le nom qu'aurait son bloc sur une face-avant, d'après celui des variables qu'il y amènerait. taken(nom) : une variable le porte-t-elle ?
export const blockFor = (element, taken) => freeOf(stemOf(element.name), { has: (block) => element.values.some((v) => taken(`${block} ${v.name}`)) }, true);

// Une face-avant montre chaque variable une fois, n'a pas tous les décors, et rien n'y réunit les pièces d'un élément à soi : elles s'y
// posent une à une. takes(sorte) : a-t-elle ce décor ? Rend :
//   pieces  celles qui y vont, dans l'ordre du modèle : { id, kind, decor, in, page, x, y, value, more, rules, set } — value, more : les
//           valeurs qu'elle montre ; rules : ses règles, où « var » est une valeur ; set : ses autres réglages, sa taille comprise ;
//   values  celles qu'il leur faut ; seen : l'une d'elles la montre — les autres disent un onglet, reçoivent un article, se tracent
//           avec une autre, ou ne servent qu'à des règles ;
//   left    celles qui n'y vont pas, { id, why } : « kind », un décor qu'elle n'a pas ; « again », une autre montre déjà sa valeur ;
//           « type », le sien est celui d'un autre projet ;
//   depth   combien de conteneurs l'une d'elles a autour d'elle, au plus.
export function piecesApart(element, takes) {
  const { values, items } = modelOf(element);
  const inside = holdersOf(items);
  const typed = new Set(values.filter((v) => v.type).map((v) => v.id));
  const seen = new Set();
  const wanted = new Set();
  const pieces = [];
  const left = [];
  for (const it of items) {
    const decor = isDecor(it.kind) || !it.var;   // une horloge, un cadre web vivent sans variable
    const why = decor ? (takes(it.kind) ? '' : 'kind') : seen.has(it.var) ? 'again' : typed.has(it.var) ? '' : 'type';
    if (why) {
      left.push({ id: it.id, why });
      continue;
    }
    if (!decor) seen.add(it.var);
    const value = typed.has(it.var) ? it.var : null;
    const more = (Array.isArray(it.more) ? it.more : []).filter((id) => typed.has(id));
    const rules = rulesOf(it).filter((rule) => typed.has(rule.var));
    for (const id of [value, ...more, ...rules.map((rule) => rule.var)]) wanted.add(id);
    const set = Object.fromEntries(Object.entries(it).filter(([k]) => k === 'w' || k === 'h' || !(k === 'kind' || APART.includes(k))));
    pieces.push({ id: it.id, kind: it.kind, decor, in: inside.get(it.id) || null, page: it.page, x: whole(it.x), y: whole(it.y), value, more, rules, set });
  }
  return {
    pieces, left, values: values.filter((v) => wanted.has(v.id)).map((v) => ({ ...v, seen: seen.has(v.id) })),
    depth: Math.max(0, ...pieces.map(({ id }) => holdChain(inside, id).length)),
  };
}

// Sur une face-avant, les formes, les cadres et les conteneurs sont derrière le reste, et les barres de menus devant (style.css).
const layerOf = ({ decor }) => (['frame', 'panel', 'tabs', 'shape'].includes(decor) ? 0 : decor === 'menu' ? 2 : 1);
// Ce qu'un élément d'une face-avant dit autrement qu'une vue, ou qu'elle seule en dit.
const OF_A_FACE = ['var', 'global', 'id', 'name', 'kind', 'in', 'hidden', 'style', 'role', 'more', 'rules', 'pageVar', 'menuVar'];
// Les éléments d'une face-avant (list : sheetItems, sheet.js) dits comme ceux d'une vue, pour qu'on en garde un groupe (captured) :
// { items, variables, names }, items dans l'ordre où ils se dessinent. Une variable y est désignée par la clé de son élément ; names : la clé
// d'un élément -> son nom dans items.
export function viewLike(list) {
  const shown = list.filter((it) => !it.hidden).sort((a, b) => layerOf(a) - layerOf(b));
  const names = new Map();
  const taken = new Set();
  for (const it of shown) {
    const said = it.decor ? it.item.name : it.props.label || it.v.name;
    names.set(it.key, freeOf(isItemName(said || '') ? said : stemOf(said, it.decor || it.style), taken));
    taken.add(names.get(it.key));
  }
  const keyOf = (id) => id && list.find((it) => !it.decor && it.v.id === id)?.key;
  const roleOf = (it) => (it.control ? 'control' : 'indicator');
  const items = shown.map((it) => {
    const { props } = it;
    const said = {
      in: names.get('d:' + props.in), var: it.decor ? keyOf(props.pageVar || props.menuVar) : it.key, role: it.decor ? '' : roleOf(it),
      more: (Array.isArray(props.more) ? props.more : []).map(keyOf).filter(Boolean),
      rules: rulesOf(props).map((rule) => ({ ...rule, var: keyOf(rule.var) })).filter((rule) => rule.var),
    };
    return {
      id: names.get(it.key), kind: it.decor === 'text' ? 'label' : it.decor || it.style, ...Object.fromEntries(Object.entries(props).filter(([k]) => !OF_A_FACE.includes(k))),
      ...Object.fromEntries(Object.entries(said).filter(([, v]) => v?.length)),
    };
  });
  const variables = list.filter((it) => !it.decor).map((it) => ({ ...it.v, id: it.key, type: it.type, scope: 'local', role: roleOf(it) }));
  return { items, variables, names };
}
