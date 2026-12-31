// ihmcalls.js — le nœud « Méthode » d'un élément de l'IHM (format 52 des VI), vu de l'éditeur.
//
// Le nœud fait faire quelque chose à un élément de l'IHM, ou à la fenêtre du programme, pendant qu'il tourne : lui donner
// le clavier, effacer un graphe, montrer une ligne, fermer la fenêtre. Sa cible est l'une des cinq du nœud « Propriétés »
// (ihmprops.js), ou la fenêtre (« window » : vrai). Sa méthode (« method ») est l'une de celles de la table des éléments
// (« methods », resources/ihm.elements.json), et les entrées de la méthode sont les broches du nœud.
//
// Mêmes règles que le cœur (src/view.cpp, ihmMethod et ihmDoes ; src/analysis.cpp, describeIhmCall). Ce qu'une cible offre
// vient de l'analyse du projet, qui connaît chaque élément (analysis.vis[VI].ihm.methods, analysis.ihm.methods).

import { AIM_SORTS, elementTable, shownBy, kindsOf, possibleKinds, ihmTarget, ihmTargets, ihmTargetSaid, idPins, aimedProps, firstTarget } from './ihmprops.js';

const IHM_CALL = 'ihmcall';
export const isIhmCall = (node) => node?.type === IHM_CALL;

// Les sortes de cible : celles de « Propriétés », puis la fenêtre. Ce qu'un nœud de ce VI peut viser, sorte par sorte.
export const CALL_SORTS = [...AIM_SORTS, ['window', 'Fenêtre']];
export const callTargets = (doc) => ({ ...ihmTargets(doc), window: [['', 'Fenêtre du programme']] });

const WIRE = { int: 'i32', number: 'f64', bool: 'bool', string: 'string' };

// Une méthode de la table : { id, name, description, of (à qui elle s'adresse), inputs }. Rien si elle n'y est pas.
export function ihmMethod(id) {
  const m = elementTable()?.methods?.[id];
  if (!m) return null;
  return {
    id, name: m.name || id, description: m.hint || '', of: m.of || [],
    inputs: Object.entries(m.inputs || {}).map(([pin, p]) => ({ id: pin, name: p.name || pin, type: WIRE[p.type] || 'string', default: p.default, description: p.hint || '' })),
  };
}
const allMethods = () => Object.keys(elementTable()?.methods || {}).map(ihmMethod);

// Un élément de cette sorte aurait-il cette méthode ? Ce qu'en dit la table seule, quand l'analyse ne connaît pas la cible :
// une forme peut être celle d'une commande, qui prend le clavier.
function kindDoes(kind, method) {
  const form = !!elementTable()?.forms?.[kind];
  return method.of.some((of) => of === kind
    || (of === 'keyboard' && (form || !!elementTable()?.decors?.[kind]?.focus))
    || (of === 'value' && (form || ['panel', 'tabs', 'popup'].includes(kind))));
}

// Les méthodes qu'offre la cible d'un nœud, dans l'ordre de la table.
export function ihmMethods(node, doc) {
  const target = ihmTarget(node);
  if (!target) return [];
  if (target.sort === 'window') return allMethods().filter((m) => m.of.includes('window'));
  const { vi, project } = shownBy(doc);
  const here = target.sort === 'var' || target.sort === 'decor' ? vi : project;
  const known = here?.methods?.[(target.sort === 'var' || target.sort === 'global' ? '' : '#') + target.id];
  if (known) return allMethods().filter((m) => known.includes(m.id));
  const kinds = kindsOf(target, doc);
  return allMethods().filter((m) => (kinds.length ? kinds : possibleKinds(target, doc)).some((kind) => kindDoes(kind, m)));
}

// Le nœud qui prend une autre cible : il garde sa méthode si la nouvelle cible l'a ; sinon, celle qui n'est faite que pour
// elle — « Effacer le graphe » —, ou la première qu'elle offre.
export function ihmCallFor(node, sort, id, doc) {
  const props = aimedProps(node, sort, id);
  const next = { ...node, props };
  const offered = ihmMethods(next, doc);
  if (!offered.some((m) => m.id === props.method)) {
    const kinds = sort === 'window' ? [] : sort === 'wired' ? [id].filter(Boolean) : kindsOf({ sort, id }, doc);
    const own = offered.find((m) => m.of.length === 1 && kinds.includes(m.of[0])) || offered[0];
    delete props.method;
    if (own) props.method = own.id;
  }
  return props;
}

// Le nœud vu comme un bloc (geometry.js), comme le cœur le décrit : le nom de sa méthode sous l'ID de sa cible, puis une
// rangée par entrée de la méthode. missing : sa cible ou sa méthode manque.
export function ihmCallDef(node, doc) {
  const said = ihmTargetSaid(node, doc);
  const method = ihmMethod(node.props?.method);
  return {
    kind: IHM_CALL, title: said.title, method: method ? method.name : 'méthode à choisir',
    name: 'Méthode' + (method ? ` « ${method.name} »` : '') + (said.of ? ` ${said.of}` : ''), sign: said.sign, type: said.type,
    inputs: [...idPins(said.target, doc), ...(method?.inputs || []).map((p, k) => ({ ...p, row: k + 1 }))], outputs: [],
    missing: !said.target || !said.found || !method, said,
  };
}

// Le nœud qu'on pose : il vise ce que viserait « Propriétés » ; sans rien à viser, la fenêtre.
export function ihmFirstCall(doc) {
  const [sort, id] = firstTarget(doc) || ['window', ''];
  return ihmCallFor({ type: IHM_CALL, props: {} }, sort, id, doc);
}
