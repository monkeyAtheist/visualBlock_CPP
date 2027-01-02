// ihmprops.js — le nœud « Propriétés » d'un élément de l'IHM (format 47 des VI), vu de l'éditeur.
//
// Le nœud lit et écrit, pendant que le programme tourne, les réglages de la fiche d'un élément de l'IHM : son libellé,
// ses bornes, sa couleur, sa place… Sa cible est l'une de cinq (props) : une variable du VI (« var ») ou une variable
// globale du projet (« global ») — tous les éléments qui la montrent, sur la face-avant comme sur la vue web —, un
// élément de la vue web dessinée du projet, par son nom (« element »), un décor de la face-avant du VI (« decor »), ou
// l'élément dont l'ID arrive sur un fil, à l'entrée « ID » du nœud (« wired », format 54 ; « kind » : la sorte qu'on y
// attend, s'il y en a une). Puis une ligne par réglage (props.items), comme le nœud « Propriétés » d'un objet : « max » se
// lit, « =max » s'écrit.
//
// Mêmes règles que le cœur (src/view.cpp, ihmKey ; src/analysis.cpp, describeIhmProp) : les réglages sont ceux de la
// table des éléments (resources/ihm.elements.json), et leur type sur un fil ne dépend pas de l'élément. Ce qu'une cible
// offre vient des sortes des éléments qui la montrent, que dit l'analyse du projet (analysis.vis[VI].ihm, analysis.ihm).

import { proj, projectInfo } from './store.js';
import { SCOPE_GLYPHS } from './util.js';
import { objPropItem, objPropText } from './blocks.js';
import { stylesFor } from './elements.js';
import { isConcrete } from './types.js';

const IHM_PROP = 'ihmprop';
export const isIhmProp = (node) => node?.type === IHM_PROP;

// Les quatre sortes de cible qu'on choisit, dans l'ordre où le cœur les lit (normalizeIhmTarget) : une seule vaut.
const IHM_SORTS = [
  ['var', 'Variable'],
  ['global', 'Variable globale'],
  ['element', 'Élément de la vue'],
  ['decor', 'Décor'],
];
// Avec celle qui arrive sur un fil : ce qu'un nœud peut viser.
export const AIM_SORTS = [...IHM_SORTS, ['wired', 'Élément reçu sur un fil']];
// L'entrée qui reçoit alors son ID (kPinIhmId, src/model.cpp), dans l'en-tête du nœud.
const PIN_ID = 'id';

// Les pictogrammes de l'onglet du nœud, au trait, sur 11 × 11 comme ceux des portées (util.js) : ce qu'il vise se lit sans
// un mot. Des curseurs pour une variable, le globe d'une variable globale, une fenêtre pour un élément de la vue web qui en
// montre une ; pour un décor, ce qu'il est. Un fil qui entre dans un élément, pour celui dont l'ID arrive sur un fil. Et une
// fenêtre et sa croix pour celle du programme, qu'un nœud « Méthode » peut viser (ihmcalls.js).
export const IHM_SIGNS = {
  var: SCOPE_GLYPHS.settings,
  global: SCOPE_GLYPHS.global,
  element: 'M0.5 1h10v9H0.5zM0.5 3.8h10M2.3 2.4h0.01M4.1 2.4h0.01',
  text: 'M1.7 2.8V1h7.6v1.8M5.5 1v9M3.8 10h3.4',
  frame: 'M3.1 1.7H0.7v8.6h9.6V1.7H7.9M4.6 1.7h1.8',
  panel: 'M0.5 1h10v9H0.5zM2.6 3.4h2.6v1.9H2.6zM2.6 7.7h5.8M7.3 3.4h1.1',
  tabs: 'M0.5 3.7h10v6.4H0.5zM0.5 3.7V1h3.7v2.7M4.2 1.9h3.3v1.8',
  menu: 'M0.5 1h10v2.4H0.5zM0.5 3.4v6.7h6.4V3.4M4.2 1v2.4M2.4 5.7h2.6M2.4 7.8h2.6',
  image: 'M0.5 1.2h10v8.6H0.5zM0.9 9l2.9-3.4 2.1 2.2 1.4-1.4 2.7 2.6M7.4 3.7h0.01',
  html: 'M3.6 2.2L0.7 5.5l2.9 3.3M7.4 2.2l2.9 3.3-2.9 3.3',
  screens: 'M0.5 3.6h6.9v6.6H0.5zM3.4 3.6V0.8h7.1v6.8H7.4',
  popup: 'M0.5 1h10v9H0.5zM0.5 3.6h10M8 1.7l1.2 1.2M9.2 1.7L8 2.9',
  wired: 'M0.3 5.5h4.4M3 3.6l1.9 1.9L3 7.4M4.6 1h5.9v9H4.6',
  window: 'M0.5 1h10v9H0.5zM0.5 3.8h10M7.4 1.7l1.4 1.4M8.8 1.7L7.4 3.1',
};
// Le pictogramme d'un décor, par sa sorte : celle d'une face-avant (« text »), celle d'une vue (« label »).
const DECOR_SIGNS = {
  text: 'text', label: 'text', frame: 'frame', panel: 'panel', tabs: 'tabs', menu: 'menu', image: 'image', html: 'html', nav: 'screens', goto: 'screens', popup: 'popup', clock: 'element', web: 'element',
};

// La table des éléments, lue une fois au démarrage (elementfields.js, loadElementTable). Sans elle, le nœud n'offre rien.
let table = null;
export function setElementTable(t) {
  table = t && typeof t === 'object' ? t : null;
}
export const elementTable = () => table;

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

// Les réglages d'une sorte d'élément — une forme, un décor —, dans l'ordre de la table : les communs, moins ceux dont elle se
// passe (« without »), puis les siens.
const kindKeys = (kind) => {
  const line = table?.forms?.[kind] || table?.decors?.[kind];
  return [...(table?.common || []).filter((k) => !(line?.without || []).includes(k)), ...(line?.keys || [])];
};
// Ceux qu'une règle écrit sur un élément de cette sorte (« Suit une valeur », ruleedit.js) : ce qu'un nœud « Propriétés » y écrirait. Les
// siens d'abord, puis sa place, sa taille, son état.
export function ruledKeys(kind) {
  const common = new Set(table?.common || []);
  const keys = kindKeys(kind).map(ihmKey).filter((k) => k?.write);
  return [...keys.filter((k) => !common.has(k.id)), ...keys.filter((k) => common.has(k.id))];
}
// Le nom d'une sorte : « Cadran », « Texte ».
const ihmKindName = (kind) => (table?.forms?.[kind] || table?.decors?.[kind])?.name || kind;

// La cible d'un nœud : { sort, id } ; rien s'il n'en a pas. Celle d'un nœud « Méthode » peut être la fenêtre, sans identifiant.
// L'élément reçu sur un fil n'en a pas non plus ; kind : la sorte qu'on y attend, ou rien.
export function ihmTarget(node) {
  if (node?.props?.window === true) return { sort: 'window', id: '' };
  if (node?.props?.wired === true) return { sort: 'wired', id: '', kind: node.props.kind || '' };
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
const decorKind = (it) => (it && it.kind !== 'text' && (table?.decors?.[it.kind] || table?.forms?.[it.kind]) ? it.kind : 'label');
const decorName = (it) => it.name || it.id;   // son ID, que le cœur donne à qui n'en a pas (nameDecors, src/model.cpp)

// Ce que l'analyse dit des IHM du projet, pour ce VI : { vars, decors } (ce que montre sa face-avant, et la vue web s'il
// est le VI principal), { globals, elements } ; chacun avec les méthodes de ses cibles (« methods », ihmcalls.js). Rien
// tant qu'elle n'a pas répondu.
export function shownBy(doc) {
  const a = proj(doc.project).analysis;
  return { vi: a?.vis?.[doc.name]?.ihm || null, project: a?.ihm || null };
}

// Les sortes d'éléments que montrent les IHM du projet, toutes ensemble : la vue web, et la face-avant de chaque VI.
function kindsShown(doc) {
  const a = proj(doc.project).analysis;
  const lists = [a?.ihm, ...Object.values(a?.vis || {}).map((v) => v.ihm)].filter(Boolean)
    .flatMap((ihm) => [...Object.values(ihm.vars || {}), ...Object.values(ihm.globals || {}), Object.values(ihm.decors || {}), (ihm.elements || []).map((e) => e.kind)]);
  return [...new Set(lists.flat())];
}

// Les sortes des éléments que vise une cible, d'après l'analyse ; aucune si rien ne la montre, ou si on ne le sait pas. Pour
// un élément reçu sur un fil : celle qu'on y attend, ou toutes celles qu'il pourrait être.
export function kindsOf(target, doc) {
  const { vi, project } = shownBy(doc);
  if (target.sort === 'wired') return target.kind ? [target.kind] : kindsShown(doc);
  if (target.sort === 'var') return vi?.vars?.[target.id] || [];
  if (target.sort === 'global') return project?.globals?.[target.id] || [];
  if (target.sort === 'element') return (project?.elements || []).filter((e) => e.id === target.id).map((e) => e.kind);
  const decor = decorOf(doc, target.id);
  return decor ? [vi?.decors?.[target.id] || decorKind(decor)] : [];
}

// Les sortes qu'une cible pourrait prendre, quand aucune IHM ne la montre encore : les formes qui conviennent au type
// d'une variable, toutes les formes et tous les décors pour un élément qu'on ne connaît pas.
export function possibleKinds(target, doc) {
  if (target.sort === 'decor') return [decorKind(decorOf(doc, target.id))];
  if (target.sort === 'element' || target.sort === 'wired') return [...Object.keys(table?.forms || {}), ...Object.keys(table?.decors || {})];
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

// Le type d'une variable que vise un nœud, d'où l'onglet prend sa couleur : celui qu'elle déclare, ou celui que l'analyse a
// résolu dans ce VI (vi) ; de même pour une globale.
function typeOf(doc, vi, id, declared) {
  const a = proj(doc.project).analysis;
  return a?.vis?.[vi]?.vars?.[id]?.type || a?.globals?.[id]?.type || declared || 'unknown';
}

// Comment la cible se dit. title : son ID, seul sur le nœud ; of : après « Propriétés » dans une phrase, comme le dit le
// cœur — « de « jauge » », « de l'élément « titre » », « du décor « Texte1 » ». sign et type : son pictogramme, et le type
// de sa variable, qui colore l'onglet — rien pour un décor. found : elle existe. Qu'aucune IHM ne la montre, c'est
// l'analyse qui le dit, sur le nœud.
export function ihmTargetSaid(node, doc) {
  const target = ihmTarget(node);
  if (!target) return { title: 'à choisir', of: '', sign: 'var', type: 'unknown', found: false, target: null };
  if (target.sort === 'window') return { title: 'Fenêtre', of: 'de la fenêtre', sign: 'window', type: null, found: true, target };
  if (target.sort === 'wired') return { title: target.kind ? ihmKindName(target.kind) : 'Élément reçu', of: 'de l\'élément reçu', sign: 'wired', type: 'string', found: true, target };
  if (target.sort === 'var') {
    const v = doc.variable(target.id);
    const name = v?.name || 'sans nom';
    return { title: v ? name : 'variable ?', of: v ? `de « ${name} »` : 'd\'une variable ?', sign: 'var', type: typeOf(doc, doc.name, target.id, v?.type), found: !!v, target };
  }
  if (target.sort === 'global') {
    const g = doc.globals().find((x) => x.id === target.id);
    return { title: g ? g.name : 'globale ?', of: g ? `de « ${g.name} »` : 'd\'une variable globale ?', sign: 'global', type: typeOf(doc, doc.name, target.id, g?.type), found: !!g, target };
  }
  if (target.sort === 'element') {
    // Sans vue dessinée, rien ne dit que l'élément manque : le nœud ne fait rien, et l'analyse le dit.
    const { project } = shownBy(doc);
    const drawn = Array.isArray(project?.elements) && project.elements.length > 0;
    const e = project?.elements?.find((x) => x.id === target.id);
    // Un élément qui montre une variable du VI principal, ou une globale, a la couleur de son type ; un décor n'en a pas.
    const decor = e && table?.decors?.[e.kind];
    return {
      title: target.id, of: `de l'élément « ${target.id} »`, sign: decor ? DECOR_SIGNS[e.kind] || 'element' : 'element',
      type: decor ? null : e?.var ? typeOf(doc, projectInfo(doc.project)?.main, e.var) : 'unknown', found: !drawn || !!e, target,
    };
  }
  const d = decorOf(doc, target.id);
  return { title: d ? decorName(d) : 'décor ?', of: d ? `du décor « ${decorName(d)} »` : 'd\'un décor ?', sign: DECOR_SIGNS[d?.kind] || 'frame', type: null, found: !!d, target };
}

// Un décor dans une liste : son ID, puis ce qui y est écrit, pour le reconnaître (« Texte1 : Dans la plage », « Onglets1 :
// Mesures, Réglages », « Menu1 : Fichier, Aide ») ; à défaut, ce qu'il est, dans les mots de la table.
export function decorChoice(it) {
  const titles = it.kind === 'tabs' ? it.pages : it.kind === 'menu' ? it.menus : null;
  const written = titles ? titles.map((p) => p.title || p.id).join(', ') : String(it.text ?? '');
  const text = written.replace(/\s+/g, ' ').trim();
  return `${decorName(it)} : ${text ? (text.length > 32 ? text.slice(0, 31) + '…' : text) : table?.decors?.[decorKind(it)]?.a}`;
}

// Les sortes d'élément qu'un nœud peut dire attendre sur un fil : n'importe laquelle, puis les formes et les décors de la
// table, chacune par son nom : [[identifiant, nom]].
export const awaitedKinds = () => [['', 'N\'importe laquelle'],
  ...[...Object.keys(table?.forms || {}), ...Object.keys(table?.decors || {})].map((kind) => [kind, ihmKindName(kind)])];

// L'entrée « ID » d'un nœud dont l'élément arrive sur un fil (format 54) : dans son en-tête, au-dessus de ses rangées. values :
// ce que l'éditeur propose à la constante qu'on y câble (choices.js), les noms auxquels répondent les IHM du projet.
export const idPins = (target, doc) => (target?.sort === 'wired' ? [{ id: PIN_ID, name: 'ID', type: 'string', row: -1, values: shownBy(doc).project?.names || [] }] : []);

// Ce qu'un nœud de ce VI peut viser, par sorte : { var: [[identifiant, nom]], global, element, decor, wired }.
export function ihmTargets(doc) {
  const { vi, project } = shownBy(doc);
  const off = (shown) => (vi || project) && !shown ? ' (pas sur l\'IHM)' : '';
  return {
    var: doc.variables.map((v) => [v.id, (v.name || 'sans nom') + off(vi?.vars?.[v.id])]),
    global: doc.globals().filter((g) => !doc.variable(g.id)).map((g) => [g.id, g.name + off(project?.globals?.[g.id])]),
    element: (project?.elements || []).map((e) => [e.id, `${e.id} (${ihmKindName(e.kind)})`]),
    decor: doc.panel.filter(isDecor).map((it) => [it.id, decorChoice(it)]),
    wired: [['', 'Un élément reçu sur un fil']],
  };
}

// Les éléments dont un cadre d'une structure d'événements peut attendre un geste (format 51), sorte par sorte, les sortes
// vides à part : [{ label, list: [[« var », identifiant, nom], …] }]. Une variable du VI et une globale s'y disent de même.
// form : ceux-là seulement que l'IHM montre sous cette forme, un tableur, un arbre (format 53).
export function eventTargets(doc, form = '') {
  const targets = ihmTargets(doc);
  return IHM_SORTS.map(([sort, label]) => ({
    label,
    list: targets[sort].filter(([id]) => !form || kindsOf({ sort, id }, doc).includes(form)).map(([id, name]) => [sort === 'global' ? 'var' : sort, id, name]),
  })).filter(({ list }) => list.length);
}

// Les réglages d'un nœud, sans rien qui dise sa cible ; puis avec celle-ci : « id » d'une sorte qu'on choisit, l'élément reçu
// sur un fil — « id » est alors la sorte qu'on y attend, ou rien —, la fenêtre (ihmcalls.js).
export function aimedProps(node, sort, id) {
  const props = { ...node.props };
  for (const [s] of [...AIM_SORTS, ['window'], ['kind']]) delete props[s];
  props[sort] = sort === 'wired' || sort === 'window' ? true : id;
  if (sort === 'wired' && id) props.kind = id;
  return props;
}

// Les réglages d'un nœud qui prend une autre cible : ses lignes dont la nouvelle cible a le réglage, dans le même sens ;
// sinon une ligne, la première qu'elle offre.
export function ihmPropsFor(node, sort, id, doc) {
  const props = aimedProps(node, sort, id);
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
// gauche, celle d'une lecture à droite. title : l'ID de sa cible, tout ce qu'il écrit dans son en-tête ; name : son nom dans
// une phrase. missing : il n'a pas de cible, ou elle n'existe plus. L'élément qui arrive sur un fil a son entrée dans l'en-tête.
export function ihmPropDef(node, doc) {
  const said = ihmTargetSaid(node, doc);
  const inputs = idPins(said.target, doc);
  const outputs = [];
  (node.props?.items || []).forEach((s, k) => {
    const { write, id } = objPropItem(s);
    const key = ihmKey(id);
    const pin = { id: write ? objPropText(id, true) : id, name: key ? key.name : id, type: key ? key.type : 'unknown', row: k, write };
    // Un choix, une couleur : ce que l'éditeur propose à la constante qu'on y câble (choices.js).
    if (write && key?.values.length) pin.values = key.values.filter((v) => v !== '');
    (write ? inputs : outputs).push(pin);
  });
  return {
    kind: IHM_PROP, title: said.title, name: said.of ? `Propriétés ${said.of}` : 'Propriétés', sign: said.sign, type: said.type, inputs, outputs,
    missing: !said.target || !said.found, said,
  };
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

// Ce que vise un nœud qu'on pose : la première variable du VI que l'IHM montre — à défaut la première variable globale
// montrée, le premier élément de la vue web, la première variable du VI, le premier décor. Rien s'il n'y a rien à viser.
export function firstTarget(doc) {
  const { vi, project } = shownBy(doc);
  const v = doc.variables.find((x) => vi?.vars?.[x.id]);
  const g = doc.globals().find((x) => !doc.variable(x.id) && project?.globals?.[x.id]);
  const e = (project?.elements || [])[0];
  const d = doc.panel.find(isDecor);
  return v ? ['var', v.id] : g ? ['global', g.id] : e ? ['element', e.id] : doc.variables[0] ? ['var', doc.variables[0].id] : d ? ['decor', d.id] : null;
}

// Les réglages du nœud qu'on pose : il lit un réglage de ce qu'il vise. Sans rien à viser, il est posé nu : sa fiche fait
// choisir.
export function ihmFirstProps(doc) {
  const target = firstTarget(doc);
  return target ? ihmPropsFor({ props: { items: [] } }, target[0], target[1], doc) : { items: [] };
}
