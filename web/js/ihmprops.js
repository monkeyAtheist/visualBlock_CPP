// ihmprops.js — le nœud « Propriétés » d'un élément de l'IHM (format 47 des VI), vu de l'éditeur.
//
// Le nœud lit et écrit, pendant que le programme tourne, les réglages de la fiche d'un élément de l'IHM : son libellé,
// ses bornes, sa couleur, sa place… Sa cible est l'une de quatre (props) : une variable du VI (« var ») ou une variable
// globale du projet (« global ») — tous les éléments qui la montrent, sur la face-avant comme sur la vue web —, un
// élément de la vue web dessinée du projet, par son nom (« element »), un décor de la face-avant du VI (« decor »). Puis
// une ligne par réglage (props.items), comme le nœud « Propriétés » d'un objet : « max » se lit, « =max » s'écrit.
//
// Mêmes règles que le cœur (src/view.cpp, ihmKey ; src/analysis.cpp, describeIhmProp) : les réglages sont ceux de la
// table des éléments (resources/ihm.elements.json), et leur type sur un fil ne dépend pas de l'élément. Ce qu'une cible
// offre vient des sortes des éléments qui la montrent, que dit l'analyse du projet (analysis.vis[VI].ihm, analysis.ihm).

import { proj } from './store.js';
import { objPropItem, objPropText } from './blocks.js';
import { stylesFor } from './elements.js';
import { isConcrete } from './types.js';

const IHM_PROP = 'ihmprop';
export const isIhmProp = (node) => node?.type === IHM_PROP;

// Les quatre sortes de cible, dans l'ordre où le cœur les lit (normalizeIhmProp) : une seule vaut.
export const IHM_SORTS = [
  ['var', 'Une variable de ce VI'],
  ['global', 'Une variable globale'],
  ['element', 'Un élément de la vue web'],
  ['decor', 'Un décor de la face-avant'],
];

// La table des éléments, lue une fois au démarrage (elementfields.js, loadElementTable). Sans elle, le nœud n'offre rien.
let table = null;
export function setElementTable(t) {
  table = t && typeof t === 'object' ? t : null;
}

// Le type d'un réglage sur un fil : un entier, un nombre, un booléen, ou un texte — un choix et une couleur en sont un.
// Une liste (les zones de couleur) et des variables (« Tracer aussi ») ne se lisent pas depuis un diagramme.
const WIRE = { int: 'i32', number: 'f64', bool: 'bool', string: 'string', text: 'string', choice: 'string', color: 'string' };

// Un réglage de la table, tel qu'un diagramme le lit et l'écrit : { id, name, type, write (il s'écrit aussi), description,
// values (ce qu'une écriture admet : les valeurs d'un choix, les noms des couleurs), said (ce qu'en dire) }. Rien s'il
// n'est pas dans la table, ou ne se lit pas depuis un diagramme.
export function ihmKey(id) {
  const k = table?.keys?.[id];
  const type = k ? WIRE[k.type] : null;
  if (!type) return null;
  const pairs = k.type === 'color' ? table.colors || [] : k.type === 'choice' ? k.values || [] : [];
  const absent = k.type === 'int' ? '−1' : k.type === 'number' ? '« pas un nombre » (NaN)' : k.type === 'bool' ? '' : 'un texte vide';
  const admitted = !pairs.length ? '' : (k.type === 'color' ? ' Une couleur : ' : ' Un choix : ')
    + pairs.filter(([v]) => v !== '').map(([v, label]) => `« ${v} » (${label})`).join(', ') + (k.type === 'color' ? ', ou « #c00000 ».' : '.');
  return {
    id, name: k.name || id, type, write: k.live !== false, values: pairs.map(([v]) => v),
    description: (k.hint || '') + admitted + (absent ? ` Absent, il se lit ${absent} ; l'écrire ainsi le retire.` : '')
      + (k.live === false ? ' Il se lit, sans s\'écrire : il est fixé quand la fenêtre se dessine.' : ''),
  };
}

// Les réglages d'une sorte d'élément — une forme, un décor —, dans l'ordre de la table : les communs, puis les siens.
const kindKeys = (kind) => [...(table?.common || []), ...((table?.forms?.[kind] || table?.decors?.[kind])?.keys || [])];
// Le nom d'une sorte : « Cadran », « Texte ».
const ihmKindName = (kind) => (table?.forms?.[kind] || table?.decors?.[kind])?.name || kind;

// La cible d'un nœud : { sort, id } ; rien s'il n'en a pas.
export function ihmTarget(node) {
  for (const [sort] of IHM_SORTS) {
    const id = node?.props?.[sort];
    if (typeof id === 'string' && id) return { sort, id };
  }
  return null;
}

// Un décor de la face-avant du VI : un élément de « panel » qui n'est ni celui d'une variable ni celui d'une globale.
const isDecor = (it) => !it.var && !it.global && typeof it.id === 'string' && !!it.id;
const decorOf = (doc, id) => doc.panel.find((it) => isDecor(it) && it.id === id) || null;
// Sa sorte dans la table : un texte y est un « label » (faceDecorKind, src/view.cpp).
const decorKind = (it) => (it && it.kind !== 'text' && table?.decors?.[it.kind] ? it.kind : 'label');
const decorName = (it) => String(it.text ?? '').trim() || it.id;

// Ce que l'analyse dit des IHM du projet, pour ce VI : { vars, decors } (ce que montre sa face-avant, et la vue web s'il
// est le VI principal), { globals, elements }. Rien tant qu'elle n'a pas répondu.
function shownBy(doc) {
  const a = proj(doc.project).analysis;
  return { vi: a?.vis?.[doc.name]?.ihm || null, project: a?.ihm || null };
}

// Les sortes des éléments que vise une cible, d'après l'analyse ; aucune si rien ne la montre, ou si on ne le sait pas.
function kindsOf(target, doc) {
  const { vi, project } = shownBy(doc);
  if (target.sort === 'var') return vi?.vars?.[target.id] || [];
  if (target.sort === 'global') return project?.globals?.[target.id] || [];
  if (target.sort === 'element') return (project?.elements || []).filter((e) => e.id === target.id).map((e) => e.kind);
  const decor = decorOf(doc, target.id);
  return decor ? [vi?.decors?.[target.id] || decorKind(decor)] : [];
}

// Les sortes qu'une cible pourrait prendre, quand aucune IHM ne la montre encore : les formes qui conviennent au type
// d'une variable, toutes les formes et tous les décors pour un élément qu'on ne connaît pas.
function possibleKinds(target, doc) {
  if (target.sort === 'decor') return [decorKind(decorOf(doc, target.id))];
  if (target.sort === 'element') return [...Object.keys(table?.forms || {}), ...Object.keys(table?.decors || {})];
  const v = doc.resolve(target.id);
  const resolved = proj(doc.project).analysis?.vis?.[doc.name]?.vars?.[target.id]?.type;
  const type = v && isConcrete(v.type) ? v.type : resolved;
  if (!type || !isConcrete(type)) return Object.keys(table?.forms || {});
  return [...new Set([...stylesFor(type, true), ...stylesFor(type, false)].map(([id]) => id))];
}

// Ce qu'offre la cible d'un nœud, comme « Propriétés » d'un objet offre des attributs (objPropChoices, blocks.js) :
// [{ id, name, type, read, write, description, own }]. D'abord les réglages de sa sorte (own), dans l'ordre de la table,
// puis ceux que tous les éléments ont : sa place, sa taille. C'est l'ordre des menus, et celui où la poignée en ajoute.
export function ihmChoices(node, doc) {
  const target = ihmTarget(node);
  if (!table || !target) return [];
  const known = kindsOf(target, doc);
  const kinds = known.length ? known : possibleKinds(target, doc);
  const common = new Set(table.common || []);
  const offered = new Set(kinds.flatMap(kindKeys));
  const all = Object.keys(table.keys || {}).filter((id) => offered.has(id)).map(ihmKey).filter(Boolean)
    .map((k) => ({ ...k, read: true, own: !common.has(k.id) }));
  return [...all.filter((c) => c.own), ...all.filter((c) => !c.own)];
}

// La ligne qu'un nœud prend d'abord : la lecture du premier réglage que sa cible offre.
function ihmFirstItems(choices) {
  return choices.length ? [choices[0].id] : [];
}

// Comment la cible se dit, comme sur le nœud que le cœur décrit : « de « jauge » », « de l'élément « titre » », « du
// décor « Mesure » ». found : elle existe. Qu'aucune IHM ne la montre, c'est l'analyse qui le dit, sur le nœud.
function ihmTargetSaid(node, doc) {
  const target = ihmTarget(node);
  if (!target) return { of: '', found: false, target: null };
  if (target.sort === 'var') {
    const v = doc.variable(target.id);
    return { of: v ? `de « ${v.name || 'sans nom'} »` : 'd\'une variable ?', found: !!v, target };
  }
  if (target.sort === 'global') {
    const g = doc.globals().find((x) => x.id === target.id);
    return { of: g ? `de « ${g.name} »` : 'd\'une variable globale ?', found: !!g, target };
  }
  if (target.sort === 'element') {
    // Sans vue dessinée, rien ne dit que l'élément manque : le nœud ne fait rien, et l'analyse le dit.
    const { project } = shownBy(doc);
    const drawn = Array.isArray(project?.elements) && project.elements.length > 0;
    return { of: `de l'élément « ${target.id} »`, found: !drawn || project.elements.some((e) => e.id === target.id), target };
  }
  const d = decorOf(doc, target.id);
  return { of: d ? `du décor « ${decorName(d)} »` : 'd\'un décor ?', found: !!d, target };
}

// Ce qu'un nœud de ce VI peut viser, par sorte : { var: [[identifiant, nom]], global, element, decor }.
export function ihmTargets(doc) {
  const { vi, project } = shownBy(doc);
  const off = (shown) => (vi || project) && !shown ? ' (pas sur l\'IHM)' : '';
  return {
    var: doc.variables.map((v) => [v.id, (v.name || 'sans nom') + off(vi?.vars?.[v.id])]),
    global: doc.globals().filter((g) => !doc.variable(g.id)).map((g) => [g.id, g.name + off(project?.globals?.[g.id])]),
    element: (project?.elements || []).map((e) => [e.id, `${e.id} (${ihmKindName(e.kind)})`]),
    decor: doc.panel.filter(isDecor).map((it) => [it.id, `${decorName(it)} (${ihmKindName(decorKind(it))})`]),
  };
}

// Les réglages d'un nœud qui prend une autre cible : ses lignes dont la nouvelle cible a le réglage, dans le même sens ;
// sinon une ligne, la première qu'elle offre.
export function ihmPropsFor(node, sort, id, doc) {
  const props = { ...node.props };
  for (const [s] of IHM_SORTS) delete props[s];
  props[sort] = id;
  const choices = ihmChoices({ ...node, props }, doc);
  const kept = (node.props.items || []).filter((s) => {
    const item = objPropItem(s);
    const c = choices.find((x) => x.id === item.id);
    return !!c && (item.write ? c.write : c.read);
  });
  props.items = kept.length ? kept : ihmFirstItems(choices);
  return props;
}

// Le nœud vu comme un bloc (geometry.js), comme le cœur le décrit : une rangée par ligne, la broche d'une écriture à
// gauche, celle d'une lecture à droite. missing : il n'a pas de cible, ou elle n'existe plus.
export function ihmPropDef(node, doc) {
  const said = ihmTargetSaid(node, doc);
  const inputs = [];
  const outputs = [];
  (node.props?.items || []).forEach((s, k) => {
    const { write, id } = objPropItem(s);
    const key = ihmKey(id);
    const pin = { id: write ? objPropText(id, true) : id, name: key ? key.name : id, type: key ? key.type : 'unknown', row: k, write };
    // Un choix, une couleur : ce que l'éditeur propose à la constante qu'on y câble (choices.js).
    if (write && key?.values.length) pin.values = key.values.filter((v) => v !== '');
    (write ? inputs : outputs).push(pin);
  });
  return { kind: IHM_PROP, name: said.of ? `Propriétés ${said.of}` : 'Propriétés', inputs, outputs, missing: !said.target || !said.found, said };
}

// Ce dont le nœud montre des lignes, sous la forme qu'attendent la poignée et le compteur d'un nœud à lignes
// (resizeItems, blocks.js).
export function ihmItemsClass(node, doc) {
  const said = ihmTargetSaid(node, doc);
  return said.target ? { type: IHM_PROP, name: said.of, objprop: true, choices: ihmChoices(node, doc), properties: [] } : null;
}

// Le nombre de lignes du nœud : autant que de réglages à lire et à écrire, au moins une.
export function ihmItemRange(node, doc) {
  const cls = ihmItemsClass(node, doc);
  if (!cls) return null;
  const items = node.props.items || [];
  const max = cls.choices.reduce((n, c) => n + (c.read ? 1 : 0) + (c.write ? 1 : 0), 0);
  return {
    count: items.length, min: 1, max: Math.max(max, items.length, 1), fixed: 0, per: 1,
    label: 'Nombre de réglages', add: 'Ajouter un réglage', remove: 'Retirer le dernier réglage',
  };
}

// Les réglages du nœud qu'on pose : il vise la première variable du VI que l'IHM montre — à défaut la première variable
// globale montrée, le premier élément de la vue web, la première variable du VI, le premier décor —, et en lit un
// réglage. Sans rien à viser, il est posé nu : sa fiche fait choisir.
export function ihmFirstProps(doc) {
  const { vi, project } = shownBy(doc);
  const v = doc.variables.find((x) => vi?.vars?.[x.id]);
  const g = doc.globals().find((x) => !doc.variable(x.id) && project?.globals?.[x.id]);
  const e = (project?.elements || [])[0];
  const d = doc.panel.find(isDecor);
  const target = v ? ['var', v.id] : g ? ['global', g.id] : e ? ['element', e.id] : doc.variables[0] ? ['var', doc.variables[0].id] : d ? ['decor', d.id] : null;
  return target ? ihmPropsFor({ props: { items: [] } }, target[0], target[1], doc) : { items: [] };
}
