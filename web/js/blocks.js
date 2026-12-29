// blocks.js — ce que l'éditeur sait d'un bloc de bibliothèque au-delà de son dessin : ses entrées
// répétables et leurs exemplaires. Les mêmes règles que le cœur (src/blocks.cpp) : les dernières
// entrées d'un bloc peuvent être répétables, et forment alors un groupe ; un nœud en porte de 1 à N
// exemplaires, autant que le dit sa propriété « repeat ». Le premier exemplaire garde l'identifiant
// des broches, les suivants y ajoutent leur rang (y, y2, y3…), et ils se suivent sur le nœud :
// indice, valeur, indice 2, valeur 2… Une sortie peut se répéter avec le groupe : chaque exemplaire
// a alors la sienne. L'appel d'un VI à sortie répétable sans entrée répétable (0.21) a un groupe sans
// entrées : ses exemplaires ne sont que des sorties, et la première porte leur nombre.

import { isWritableDict } from './types.js';

export const REPEAT_PROP = 'repeat';
const DEFAULT_MAX = 16;
const MAX = 32;

const repeats = (pin) => pin && pin.repeat !== undefined && pin.repeat !== null && pin.repeat !== false;

// Le groupe répété d'un bloc : { pin, pins, outs, max, min, initial, size } — sa première entrée (qui en
// porte le nombre d'exemplaires), ses entrées, les sorties qui se répètent avec lui ; null s'il n'en a pas.
// Un groupe sans entrées (0.21) : pin est sa première sortie, pins est vide. Un groupe compte au moins un
// exemplaire, sauf celui qui le dit (« min » : 0, les arguments de « ... » d'un appel de macro, 0.28).
export function repeatOf(def) {
  const inputs = def?.inputs || [];
  let first = inputs.length;
  while (first > 0 && repeats(inputs[first - 1])) first--;
  const outs = (def?.outputs || []).filter(repeats);
  const pin = first < inputs.length ? inputs[first] : outs[0];
  if (!pin) return null;
  const r = pin.repeat;
  const max = typeof r === 'number' ? r : (typeof r === 'object' && r.max !== undefined ? r.max : DEFAULT_MAX);
  const initial = typeof r === 'object' && r.default !== undefined ? r.default : 1;
  const min = typeof r === 'object' && r.min === 0 ? 0 : 1;
  if (!Number.isInteger(max) || max < 2 || max > MAX) return null;
  const pins = inputs.slice(first);
  return { pin, pins, outs, first, size: pins.length, max, min, initial: Number.isInteger(initial) && initial >= min && initial <= max ? initial : 1 };
}

// Nombre d'exemplaires du groupe pour un nœud aux propriétés données.
export function repeatCount(def, props) {
  const r = repeatOf(def);
  if (!r) return 1;
  const asked = props?.[REPEAT_PROP];
  if (typeof asked !== 'number' || Number.isNaN(asked)) return r.initial;
  if (!(asked >= r.min)) return r.min;
  return asked > r.max ? r.max : Math.trunc(asked);
}

export const repeatedPinId = (id, k) => (k <= 1 ? id : id + k);

// Un nom qui finit par un nombre le voit augmenter (« chaîne 2 », « chaîne 3 ») ; un autre reçoit son
// rang, collé s'il tient en une lettre (« y2 »), après une espace sinon (« valeur 2 »).
export function repeatedPinName(name, k) {
  if (k <= 1) return name;
  const m = /^(.*?)(\d{1,6})$/.exec(name);
  if (m) return m[1] + (Number(m[2]) + k - 1);
  return [...name].length === 1 ? name + k : name + ' ' + k;
}

const copyOf = (pin, k) => ({ ...pin, id: repeatedPinId(pin.id, k), name: repeatedPinName(pin.name, k), origin: pin.id, copy: k });

// Entrées d'un nœud : celles du bloc, le groupe en autant d'exemplaires qu'il en demande.
export function blockInputs(def, props) {
  const inputs = def?.inputs || [];
  const r = repeatOf(def);
  if (!r) return inputs;
  const out = inputs.slice(0, r.first);
  const count = repeatCount(def, props);
  for (let k = 1; k <= count; k++) out.push(...r.pins.map((p) => copyOf(p, k)));
  return out;
}

// Une constante dont le type se choisit (0.39, « represents » du catalogue) : la constante entière est un I32
// au départ, ou tout autre entier ; la constante tableau d'entiers, un tableau d'octets. Le type que dit le nœud
// (props.type), le premier de la liste à défaut ; null pour un bloc qui n'en propose pas.
export function representedType(def, props) {
  // La constante dictionnaire (0.56, « represents » : « dict ») : un dictionnaire de clés chaînes ou entières vers des nombres,
  // des booléens ou des chaînes ; celui du bloc à défaut.
  if (def?.represents === 'dict') return isWritableDict(props?.type) ? props.type : def.outputs?.[0]?.type || null;
  const list = Array.isArray(def?.represents) && def.represents.length ? def.represents : null;
  if (!list) return null;
  return list.includes(props?.type) ? props.type : list[0];
}

// Sorties d'un nœud : celles qui se répètent avec le groupe, en autant d'exemplaires. La sortie d'une constante
// typée a le type que dit le nœud.
export function blockOutputs(def, props) {
  const typed = representedType(def, props);
  const outputs = typed ? (def.outputs || []).map((p) => ({ ...p, type: typed })) : (def?.outputs || []);
  const r = repeatOf(def);
  if (!r || !r.outs.length) return outputs;
  const out = outputs.filter((p) => !repeats(p));
  const count = repeatCount(def, props);
  for (let k = 1; k <= count; k++) out.push(...r.outs.map((p) => copyOf(p, k)));
  return out;
}

// Un appel de sous-VI vu comme un bloc (0.18) : ses entrées et ses sorties, celles de l'interface du VI
// appelé. Son entrée répétable (la dernière, « repeat » dans l'interface) a pour type l'élément du tableau
// que le VI reçoit, et nomme ses entrées : « Nombre d'entrées « valeurs » ». Sa sortie répétable (0.21),
// la dernière aussi, a pour type l'élément du tableau que le VI rend : avec une entrée répétable, elle se
// répète avec elle, une sortie en face de chaque entrée ; seule, elle porte le nombre de ses sorties et
// les nomme : « Nombre de sorties « résultats » ».
export function subviDef(iface) {
  if (!iface) return null;
  const element = (type) => (String(type).endsWith('[]') ? type.slice(0, -2) : type);
  let repeatName;
  const inputs = (iface.inputs || []).map((t) => {
    const pin = { id: t.id, name: t.name, type: t.type, inout: !!t.inout };
    if (t.repeat) {
      pin.repeat = t.repeat;
      pin.type = element(t.type);
      repeatName = { one: `une entrée « ${t.name} »`, many: `entrées « ${t.name} »` };
    }
    return pin;
  });
  const paired = !!repeatName;
  const outputs = (iface.outputs || []).map((t) => {
    const pin = { id: t.id, name: t.name, type: t.type, inout: !!t.inout };
    if (t.repeat) {
      pin.repeat = paired ? true : t.repeat;
      pin.type = element(t.type);
      if (!paired) repeatName = { one: `une sortie « ${t.name} »`, many: `sorties « ${t.name} »` };
    }
    return pin;
  });
  return repeatName ? { inputs, outputs, repeatName } : { inputs, outputs };
}

// Nœuds de propriétés et de méthodes (0.19) : ce qu'un type de valeur offre, d'après les classes de la
// bibliothèque (« classes » de core.blocks.json), vu comme un bloc. Mêmes règles que le cœur
// (analysis.cpp, describeMember) : l'entrée « o » reçoit la valeur ; un nœud de propriétés a une sortie
// par propriété choisie (props.items), un nœud de méthode les entrées et les sorties de sa méthode
// (props.method). Le type de valeur est props.class : « mat », « c64 ».
export function classOf(blocks, type) {
  return (blocks?.classes || []).find((c) => c.type === type) || null;
}

export function memberDef(node, blocks) {
  const cls = classOf(blocks, node?.props?.class);
  if (!cls) return null;
  const input = { id: 'o', name: cls.noun, type: cls.type };
  if (node.type === 'prop') {
    const outputs = (node.props.items || []).map((id) => {
      const m = (cls.properties || []).find((p) => p.id === id);
      return { id, name: m ? m.name : id, type: m ? m.type : 'unknown' };
    });
    return { kind: 'prop', cls, name: cls.name, inputs: [input], outputs };
  }
  const method = (cls.methods || []).find((m) => m.id === node.props.method) || null;
  return {
    kind: 'method', cls, method, name: method ? method.name : 'Méthode',
    inputs: [input, ...(method?.inputs || [])], outputs: method?.outputs || [],
  };
}

// Nœuds « Assembler » et « Désassembler » (0.38) : un type du projet (props.type, son nom) et ceux de ses
// champs que le nœud montre (props.items, leurs identifiants), vus comme un bloc. Mêmes règles que le cœur
// (analysis.cpp, describeBundle) : « Désassembler » reçoit le cluster sur « o » et rend une sortie par
// champ montré ; « Assembler » a une entrée par champ montré, plus « o », « à partir de », facultative, et
// rend le cluster sur « out ». Une broche porte l'identifiant de son champ.
export const isBundle = (node) => node?.type === 'bundle' || node?.type === 'unbundle';
export const clusterOf = (types, name) => (types || []).find((t) => t.name === name && t.kind !== 'enum' && t.kind !== 'class') || null;
// Une classe du projet (0.41) ; ce qui a des champs, un cluster ou une classe, dont les attributs sont les champs.
export const classTypeOf = (types, name) => (types || []).find((t) => t.name === name && t.kind === 'class') || null;
export const fieldsTypeOf = (types, name) => clusterOf(types, name) || classTypeOf(types, name);

// Le chemin d'un champ montré (0.40) : « f4.f1 », le champ f1 du cluster que porte le champ f4 de t, à toute
// profondeur. Rend les champs traversés, ou null si le chemin ne mène à rien : un champ retiré, le sous-champ d'un
// nombre, d'une énumération ou d'un tableau de clusters. Mêmes règles que le cœur (analysis.cpp, fieldPath).
export function fieldPath(types, t, path) {
  const ids = String(path ?? '').split('.');
  const chain = [];
  let at = t;
  for (let k = 0; k < ids.length; k++) {
    // Sur un objet (0.44), le premier pas peut être un attribut hérité : « t1/f2 ».
    const f = k === 0 && at?.kind === 'class' ? classField(types, at, ids[k])?.field : (at?.fields || []).find((x) => x.id === ids[k]);
    if (!f) return null;
    chain.push(f);
    if (k < ids.length - 1 && !(at = clusterOf(types, f.type))) return null;
  }
  return chain;
}

// Deux champs montrés dont l'un contient l'autre, ou le même deux fois : « Assembler » écrirait deux fois (0.40).
export const overlaps = (a, b) => a === b || a.startsWith(b + '.') || b.startsWith(a + '.');

// Tous les champs qu'« Assembler » ou « Désassembler » peut montrer d'un type, chacun suivi de ceux de ses
// sous-champs quand il est un cluster (0.40) : { id: 'f4.f1', name: 'limites.min', type, description, depth }.
// Un type qui se contiendrait n'est pas suivi : le cœur le refuse, l'éditeur n'en descend pas. Les attributs d'une
// classe (0.41) : ceux qui sont privés, avec leurs sous-champs, ne se montrent que dans un membre de la classe (owner,
// le nom de la classe du VI que l'on regarde).
export function fieldPaths(types, t, owner = null) {
  const out = [];
  const walk = (type, prefix, names, depth, seen) => {
    for (const f of type.fields || []) {
      const id = prefix ? `${prefix}.${f.id}` : f.id;
      const name = names ? `${names}.${f.name}` : f.name;
      out.push({ id, name, type: f.type, description: f.description, depth });
      const inner = clusterOf(types, f.type);
      if (inner && !seen.has(inner.name)) walk(inner, id, name, depth + 1, new Set(seen).add(inner.name));
    }
  };
  if (!t) return out;
  if (t.kind === 'class') {
    // Une classe : ses attributs et ceux dont elle hérite (0.44), chacun s'il se nomme d'ici (reachable).
    for (const { item, field: f, owner: decl } of classFields(types, t)) {
      if (isClassField(f) || !reachable(types, decl.name, fieldAccess(f), owner, t.name)) continue;   // un attribut de classe (0.47) : pas dans l'objet
      out.push({ id: item, name: f.name, type: f.type, description: f.description, depth: 0, inherited: decl !== t });
      const inner = clusterOf(types, f.type);
      if (inner) walk(inner, item, f.name, 1, new Set([t.name, inner.name]));
    }
    return out;
  }
  walk(t, '', '', 0, new Set([t.name]));
  return out;
}

export function bundleDef(node, types) {
  const t = isBundle(node) ? fieldsTypeOf(types, node.props?.type) : null;
  if (!t) return null;
  // Un champ montré est un chemin (0.40) : sa broche le porte, son nom est celui des champs traversés.
  const shown = (node.props.items || []).map((id) => {
    const chain = fieldPath(types, t, id);
    const f = chain ? chain[chain.length - 1] : null;
    return { id, name: chain ? chain.map((x) => x.name).join('.') : id, type: f ? f.type : 'unknown', gone: !chain };
  });
  // Sur un objet (0.41), « Assembler » change l'objet câblé, qu'il rend ; « Désassembler » le rend aussi, en tête.
  const object = t.kind === 'class';
  if (node.type === 'bundle') {
    return {
      kind: 'bundle', cluster: t, object, name: 'Assembler ' + t.name,
      inputs: [object ? { id: 'o', name: t.name, type: t.name } : { id: 'o', name: 'à partir de', type: t.name, optional: true }, ...shown],
      outputs: [{ id: 'out', name: t.name, type: t.name }],
    };
  }
  return {
    kind: 'unbundle', cluster: t, object, name: 'Désassembler ' + t.name, inputs: [{ id: 'o', name: t.name, type: t.name }],
    outputs: object ? [{ id: 'out', name: t.name, type: t.name }, ...shown] : shown,
  };
}

// Les nœuds d'une classe du projet (0.41), vus comme un bloc : « Instancier » (new), « Méthode » (invoke), « Détruire »
// (delete), « Cet objet » (self). Mêmes règles que le cœur (analysis.cpp, describeClassNode) : « Instancier » a les
// entrées du constructeur de la classe et rend l'objet ; « Méthode » reçoit l'objet sur « o », puis les entrées de la
// méthode (props.method, son nom de membre), et le rend en tête de ses sorties. Les broches d'un membre sont celles
// de son interface, que donne l'analyse (analysis.vis["Classe:membre"]) ; members : les membres de chaque classe,
// d'après l'état du projet ({ Classe: [{ name, role, private }] }).
export const isClassNode = (node) => node?.type === 'new' || node?.type === 'invoke' || node?.type === 'delete' || node?.type === 'self'
  || node?.type === 'objprop' || node?.type === 'parent';

// --- L'héritage (0.44) ---------------------------------------------------------------------------------
// Mêmes règles que le cœur (analysis.cpp) : une classe hérite d'une autre (t.base), sur autant de niveaux que l'on
// veut, et implémente des interfaces (t.interfaces) ; une interface (t.interface) n'a que des méthodes, virtuelles pures.
export const isInterfaceType = (t) => t?.kind === 'class' && !!t.interface;

// Les ancêtres d'une classe, de sa base à la racine : des types du projet ; une boucle s'arrête.
export function classAncestors(types, name) {
  const out = [];
  const seen = new Set([name]);
  let at = classTypeOf(types, name)?.base || '';
  while (at && !seen.has(at)) {
    const t = classTypeOf(types, at);
    if (!t || t.interface) break;
    out.push(t);
    seen.add(at);
    at = t.base || '';
  }
  return out;
}

// Les interfaces qu'une classe implémente : les siennes, puis celles de ses ancêtres.
export function classInterfaces(types, name) {
  const out = [];
  for (const t of [classTypeOf(types, name), ...classAncestors(types, name)]) {
    for (const i of t?.interfaces || []) {
      const it = classTypeOf(types, i);
      if (it?.interface && !out.includes(it)) out.push(it);
    }
  }
  return out;
}

// La classe « derived » est-elle « base », en hérite-t-elle, ou implémente-t-elle l'interface « base » ?
export function derivesFrom(types, derived, base) {
  if (!derived || !base) return false;
  if (derived === base) return true;
  return classAncestors(types, derived).some((t) => t.name === base) || classInterfaces(types, derived).some((t) => t.name === base);
}

// Les membres de classe (0.47) : un attribut de classe (static), ou une constante de classe (const), qui l'est aussi ; une
// méthode de classe (m.static), une méthode constante (m.const) ; une classe finale (t.final), à instance unique (t.singleton).
export const isClassField = (f) => !!(f?.static || f?.const);
export const fieldKind = (f) => (f?.const ? 'const' : f?.static ? 'static' : 'object');
export const methodKind = (m) => (m?.static ? 'static' : m?.const ? 'const' : 'object');

// La portée d'un attribut, d'un membre : 'public', 'protected' ou 'private'.
export const fieldAccess = (f) => (f?.access === 'public' ? 'public' : f?.access === 'protected' ? 'protected' : 'private');
export const memberAccess = (m) => (m?.private ? 'private' : m?.protected ? 'protected' : 'public');

// Un membre ou un attribut de la classe owner, de portée access, se nomme-t-il d'un VI de la classe from (null hors de
// toute classe), sur un objet de la classe via ? Comme en C++ : public partout ; privé dans les membres de sa classe ;
// protégé aussi dans ceux des classes qui en dérivent, sur un objet de leur classe ou d'une classe qui en dérive.
export function reachable(types, owner, access, from, via) {
  if (access === 'public') return true;
  if (!from) return false;
  if (from === owner) return true;
  if (access === 'private') return false;
  return derivesFrom(types, from, owner) && derivesFrom(types, via, from);
}

// Les attributs d'un objet de la classe t : les siens, puis ceux de ses ancêtres, de sa base à la racine. item : ce qui
// les désigne dans un nœud, « f2 » pour les siens, « t1/f2 » pour un attribut hérité (l'identifiant de sa classe).
export function classFields(types, t) {
  if (!t) return [];
  const out = (t.fields || []).map((f) => ({ item: f.id, field: f, owner: t, inherited: false }));
  for (const a of classAncestors(types, t.name)) for (const f of a.fields || []) out.push({ item: `${a.id}/${f.id}`, field: f, owner: a, inherited: true });
  return out;
}
// L'attribut que désigne item sur un objet de la classe t ; null s'il n'y en a pas.
export const classField = (types, t, item) => classFields(types, t).find((c) => c.item === item || (c.owner === t && `${t.id}/${c.field.id}` === item)) || null;

// Le membre « name » d'un objet de la classe cls : le sien, sinon celui de l'ancêtre le plus proche qui en a un, sinon
// celui d'une interface. { m, cls } ; null s'il n'y en a pas. members : ceux de chaque classe, d'après l'état du projet.
export function findClassMember(types, members, cls, name) {
  if (!name) return null;
  for (const t of [classTypeOf(types, cls), ...classAncestors(types, cls), ...classInterfaces(types, cls)]) {
    const m = t ? (members?.[t.name] || []).find((x) => x.name === name) : null;
    if (m) return { m, cls: t.name };
  }
  return null;
}

// Les méthodes qu'appelle « Méthode » sur un objet de la classe cls, d'un VI de la classe owner (null hors de toute
// classe) : les siennes, puis celles qu'elle hérite sans les redéfinir, puis celles de ses interfaces qu'elle n'a pas
// encore. { name, cls (celle qui la déclare), m, inherited }.
export function classMethods(types, members, cls, owner) {
  const out = [];
  const seen = new Set();
  for (const t of [classTypeOf(types, cls), ...classAncestors(types, cls), ...classInterfaces(types, cls)]) {
    for (const m of t ? members?.[t.name] || [] : []) {
      if (m.role !== 'method' || m.op || seen.has(m.name)) continue;   // un opérateur (0.46) : son bloc l'applique, pas « Méthode »
      seen.add(m.name);
      // Une méthode de classe (0.47) se nomme d'ici comme en C++, sans l'objet par lequel on y accède.
      if (reachable(types, t.name, memberAccess(m), owner, m.static ? owner : cls)) out.push({ name: m.name, cls: t.name, m, inherited: t.name !== cls });
    }
  }
  return out;
}

// Le nom de fonction d'une méthode (0.45) : celui dont elle est une surcharge, sinon son nom de fichier ; « opérateur + »
// pour un opérateur (0.46).
export const fnOf = (m) => (m?.role === 'method' && m.op ? `opérateur ${m.op}` : m?.role === 'method' && m.overload ? m.overload : m?.name ?? '');

// Les opérateurs d'une classe (0.46) : leur symbole, le bloc qui l'applique et son nom, le glyphe que montre l'éditeur, et
// un mot pour les clés de l'interface. « Différent ? » passe par « == », « Supérieur ? » et les autres comparaisons par « < ».
export const OPERATORS = [
  { op: '+', block: 'num.add', name: 'Additionner', glyph: '+', word: 'plus' },
  { op: '-', block: 'num.sub', name: 'Soustraire', glyph: '−', word: 'moins' },
  { op: '*', block: 'num.mul', name: 'Multiplier', glyph: '×', word: 'fois' },
  { op: '/', block: 'num.div', name: 'Diviser', glyph: '÷', word: 'divise' },
  { op: '==', block: 'cmp.eq', name: 'Égal ?', glyph: '=', word: 'egal' },
  { op: '<', block: 'cmp.lt', name: 'Inférieur ?', glyph: '<', word: 'inferieur' },
];
export const operatorOf = (op) => OPERATORS.find((o) => o.op === op) || null;

// Les constructeurs parmi lesquels « Instancier » choisit pour la classe cls (0.45) : les siens, sinon ceux de l'ancêtre
// le plus proche qui en a, dans l'ordre de leur nom ; ceux de ses ancêtres seuls pour « Méthode parente » (ancestorsOnly).
// { list, cls } ; null s'il n'y en a pas.
export function constructorsOf(types, members, cls, ancestorsOnly = false) {
  const chain = ancestorsOnly ? classAncestors(types, cls) : [classTypeOf(types, cls), ...classAncestors(types, cls)];
  for (const t of chain) {
    const list = t ? (members?.[t.name] || []).filter((x) => x.role === 'constructor') : [];
    if (list.length) return { list: [...list].sort((x, y) => (x.name < y.name ? -1 : x.name > y.name ? 1 : 0)), cls: t.name };
  }
  return null;
}
// Celui que choisit le nœud (props.ctor, son nom de membre) ; sans choix, le premier. { m, cls } ; null si aucun.
export function chosenConstructor(found, ctor) {
  if (!found) return null;
  const m = ctor ? found.list.find((x) => x.name === ctor) : found.list[0];
  return m ? { m, cls: found.cls } : null;
}

// Le constructeur qu'« Instancier » exécute pour la classe cls : le sien, sinon celui de l'ancêtre le plus proche ; de
// même le destructeur, le premier de la chaîne. { m, cls } ; null s'il n'y en a pas.
export function nearestMember(types, members, cls, role) {
  for (const t of [classTypeOf(types, cls), ...classAncestors(types, cls)]) {
    const m = t ? (members?.[t.name] || []).find((x) => x.role === role) : null;
    if (m) return { m, cls: t.name };
  }
  return null;
}

// Le membre que « Méthode parente » exécute dans le membre member, de rôle role, de la classe cls : le constructeur de
// l'ancêtre le plus proche qui en a un, ou sa méthode de même nom. { m, cls } ; null s'il n'y en a pas.
export function parentMemberOf(types, members, cls, member, role, ctor = null) {
  // Un constructeur (0.45) : celui de l'ancêtre le plus proche que le nœud choisit, le premier par défaut.
  if (role === 'constructor') return chosenConstructor(constructorsOf(types, members, cls, true), ctor);
  for (const a of classAncestors(types, cls)) {
    const m = (members?.[a.name] || []).find((x) => (role === 'constructor' ? x.role === 'constructor' : role === 'method' && x.role === 'method' && x.name === member));
    if (m) return { m, cls: a.name };
  }
  return null;
}

// « Propriétés » d'un objet (0.42), comme le Property Node de LabVIEW : une ligne par attribut, lue (son identifiant,
// « f2 ») ou écrite (« =f2 »), dans l'ordre où elles s'exécutent. La broche d'une lecture est une sortie qui porte
// l'identifiant de l'attribut ; celle d'une écriture, une entrée qui porte la ligne entière.
export const objPropItem = (s) => {
  const text = String(s ?? '');
  return text.startsWith('=') ? { write: true, id: text.slice(1) } : { write: false, id: text };
};
export const objPropText = (id, write) => (write ? '=' : '') + id;

// Ce que « Propriétés » offre de la classe t, vu d'un VI de la classe owner (null hors de toute classe) : chaque
// attribut, les siens et ceux dont elle hérite (0.44, « t1/f2 »), et ce qui s'en fait. « Propriétés » de la classe
// (classWide, 0.47) : ses attributs et ses constantes de classe, sans accesseur, une constante en lecture seulement. Dans un membre de la classe qui le
// déclare, tout attribut se lit et s'écrit ; ailleurs, un attribut qui se nomme d'ici (reachable) de même, les autres par
// leurs accesseurs tels que l'analyse les a reconnus (analysis.types[nom].accessors, { f2: { get: 'get_gain', set:
// 'set_gain' } }) : le getter pour le lire, le setter pour l'écrire. types : ceux du projet, pour la chaîne de t.
export function objPropChoices(t, owner, analysis, types = null, classWide = false) {
  if (!t) return [];
  const all = types || [t];
  // Hors de la classe qui le déclare, l'accesseur d'abord, même pour un attribut public (0.43) ; dans ses membres, l'attribut.
  return classFields(all, t).filter(({ field: f }) => isClassField(f) === !!classWide).map(({ item, field: f, owner: decl }) => {
    const own = owner === decl.name;
    if (classWide) {
      const open = own || reachable(all, decl.name, fieldAccess(f), owner, owner);
      return {
        id: item, name: f.name, type: f.type, description: f.description || '', owner: decl.name, inherited: decl !== t,
        read: open, write: open && !f.const, get: null, set: null, constant: !!f.const,
      };
    }
    const open = own || reachable(all, decl.name, fieldAccess(f), owner, t.name);
    const a = own ? {} : analysis?.types?.[decl.name]?.accessors?.[f.id] || {};
    return {
      id: item, name: f.name, type: f.type, description: f.description || '', owner: decl.name, inherited: decl !== t,
      read: open || !!a.get, write: open || !!a.set, get: a.get || null, set: a.set || null,
    };
  }).filter((c) => c.read || c.write);
}

// Les lignes d'un nœud « Propriétés » portées à n : les premières d'avant ; pour en retirer, partent d'abord celles dont
// l'attribut n'est plus offert, puis les dernières ; pour en ajouter, les attributs pas encore lus, puis pas encore écrits.
export function resizeObjItems(items, n, choices) {
  const wanted = Math.max(1, n);
  const known = new Set((choices || []).map((c) => c.id));
  const gone = (s) => !known.has(objPropItem(s).id);
  let out = [...(items || [])];
  while (out.length > wanted && out.some(gone)) out.splice(out.findIndex(gone), 1);
  out = out.slice(0, wanted);
  for (const c of choices || []) {
    if (out.length >= wanted) break;
    if (c.read && !out.includes(c.id)) out.push(c.id);
  }
  for (const c of choices || []) {
    if (out.length >= wanted) break;
    if (c.write && !out.includes('=' + c.id)) out.push('=' + c.id);
  }
  return out;
}
// Toutes les lignes de « Propriétés » en écriture (write), ou en lecture : celles qui le peuvent. Une ligne déjà dans ce
// sens garde le sien ; une autre ne le prend que si aucune ligne ne l'a déjà, sans quoi elle reste comme elle est.
export function objPropAllItems(items, choices, write) {
  const list = items || [];
  const target = list.map((s) => {
    const { id } = objPropItem(s);
    const c = (choices || []).find((x) => x.id === id);
    return c && (write ? c.write : c.read) ? objPropText(id, write) : s;
  });
  const out = list.map((s, k) => (target[k] === s ? s : null));
  list.forEach((s, k) => {
    if (out[k] === null) out[k] = out.includes(target[k]) ? s : target[k];
  });
  return out;
}
export const memberKeyOf = (cls, member) => `${cls}:${member}`;

// here : le membre où le nœud est posé, { cls, member, role }, pour « Méthode parente » (0.44), qui exécute ce membre
// tel que la classe de base le définit, sans objet à câbler. def.owner : la classe qui déclare le membre exécuté.
export function classDef(node, types, analysis, members, here = null) {
  const pins = (key, side) => (analysis?.vis?.[key]?.interface?.[side] || []).map((p) => ({ id: p.id, name: p.name, type: p.type, inout: !!p.inout }));
  if (node?.type === 'parent') {
    const found = here?.cls ? parentMemberOf(types, members, here.cls, here.member, here.role, node.props?.ctor || null) : null;
    if (!found) return null;
    const key = memberKeyOf(found.cls, found.m.name);
    return {
      kind: 'parent', cls: classTypeOf(types, found.cls), member: found.m, owner: found.cls, name: `${found.cls} : ${fnOf(found.m)}`,
      inputs: pins(key, 'inputs'), outputs: pins(key, 'outputs'),
    };
  }
  const t = isClassNode(node) ? classTypeOf(types, node.props?.type) : null;
  if (!t) return null;
  const object = { id: 'o', name: t.name, type: t.name };
  const out = { id: 'out', name: t.name, type: t.name };
  if (node.type === 'self') return { kind: 'self', cls: t, name: 'Cet objet', inputs: [], outputs: [out] };
  if (node.type === 'objprop') {
    // Une rangée par ligne, sous celle de l'objet : la broche d'une écriture à gauche, celle d'une lecture à droite.
    // « Propriétés » de la classe (0.47) : pas d'objet, la première ligne en tête.
    const wide = !!node.props?.static;
    const ins = wide ? [] : [{ ...object, row: 0 }];
    const outs = wide ? [] : [{ ...out, row: 0 }];
    (node.props?.items || []).forEach((s, k) => {
      const { write, id } = objPropItem(s);
      const f = classField(types, t, id)?.field;   // un attribut hérité : « t1/f2 » (0.44)
      (write ? ins : outs).push({ id: write ? '=' + id : id, name: f ? f.name : id, type: f ? f.type : 'unknown', row: wide ? k : k + 1, write });
    });
    return { kind: 'objprop', cls: t, name: (wide ? 'Propriétés de la classe ' : 'Propriétés ') + t.name, inputs: ins, outputs: outs, wide };
  }
  // Le constructeur, le destructeur : ceux de la classe, sinon ceux de l'ancêtre le plus proche qui en a (0.44).
  if (node.type === 'delete') {
    const dtor = nearestMember(types, members, t.name, 'destructor');
    return { kind: 'delete', cls: t, member: dtor?.m || null, owner: dtor?.cls || null, name: 'Détruire ' + t.name, inputs: [object], outputs: [] };
  }
  if (node.type === 'new' && t.singleton) {
    // Une classe à instance unique (0.47) : son objet, le même à chaque fois, que son constructeur crée à son premier usage.
    const ctor = chosenConstructor(constructorsOf(types, members, t.name), null);
    return { kind: 'new', cls: t, member: ctor?.m || null, owner: ctor?.cls || null, name: 'Instance ' + t.name, inputs: [], outputs: [out], single: true };
  }
  if (node.type === 'new') {
    const ctor = chosenConstructor(constructorsOf(types, members, t.name), node.props?.ctor || null);   // le choix du nœud (0.45)
    return {
      kind: 'new', cls: t, member: ctor?.m || null, owner: ctor?.cls || null, name: 'Instancier ' + t.name,
      inputs: ctor ? pins(memberKeyOf(ctor.cls, ctor.m.name), 'inputs') : [], outputs: [out],
    };
  }
  // La méthode de la classe, ou celle d'un ancêtre ou d'une interface (0.44).
  const found = findClassMember(types, members, t.name, node.props?.method);
  const m = found?.m.role === 'method' ? found.m : null;
  const key = m ? memberKeyOf(found.cls, m.name) : null;
  // Une méthode de classe (0.47) : sans objet, ni à câbler, ni à rendre.
  const wide = !!m?.static;
  return {
    kind: 'invoke', cls: t, member: m, owner: m ? found.cls : null, name: m ? `${t.name} : ${fnOf(m)}` : `Méthode ${t.name}`, wide,
    inputs: [...(wide ? [] : [object]), ...(key ? pins(key, 'inputs') : [])], outputs: [...(wide ? [] : [out]), ...(key ? pins(key, 'outputs') : [])],
  };
}

// Nœuds d'une énumération (0.39) : la constante (« enum » : props.type, le nom de l'énumération, et props.value,
// l'identifiant de l'une de ses valeurs) et « Vers l'énumération » (« toenum » : props.type), vus comme un bloc.
// Mêmes règles que le cœur (analysis.cpp, describeEnum) : « Vers l'énumération » reçoit sur « x » un entier ou
// le nom d'une valeur, sur « à défaut », facultative, ce qu'il rend quand rien ne correspond ; il rend la valeur
// et dit si elle était connue.
export const isEnumNode = (node) => node?.type === 'enum' || node?.type === 'toenum';
export const enumOf = (types, name) => (types || []).find((t) => t.name === name && t.kind === 'enum') || null;

export function enumDef(node, types) {
  const t = isEnumNode(node) ? enumOf(types, node.props?.type) : null;
  if (!t) return null;
  if (node.type === 'enum') {
    return { kind: 'enum', enumeration: t, name: 'Constante ' + t.name, inputs: [], outputs: [{ id: 'out', name: t.name, type: t.name }] };
  }
  return {
    kind: 'toenum', enumeration: t, name: 'Vers ' + t.name,
    inputs: [{ id: 'x', name: 'valeur', type: 'any' }, { id: 'fallback', name: 'à défaut', type: t.name, optional: true }],
    outputs: [{ id: 'out', name: t.name, type: t.name }, { id: 'found', name: 'connue ?', type: 'bool' }],
  };
}

// Un nœud dont les broches sont des éléments choisis (props.items) : les propriétés d'une valeur (0.19),
// les champs d'un cluster (0.38), les attributs d'un objet (0.42), les réglages d'un élément de l'IHM (format 47 : ce
// qu'il offre se lit dans ihmprops.js, par le diagramme).
export const hasItems = (node) => node?.type === 'prop' || isBundle(node) || node?.type === 'objprop' || node?.type === 'ihmprop';

// Ce dont un tel nœud montre des éléments, sous la forme d'une classe : celle de son type de valeur, ou le
// type du projet, ses champs à la place des propriétés : tous ses champs, à toute profondeur (0.40).
// « Assembler » ne montre pas un champ et l'un de ses sous-champs (exclusive).
export function itemsClass(node, blocks, types, owner = null, analysis = null) {
  if (node?.type === 'prop') return classOf(blocks, node.props?.class);
  // « Propriétés » d'un objet (0.42) : ce que la classe offre d'ici, ses lignes se réglant par resizeObjItems.
  if (node?.type === 'objprop') {
    const t = classTypeOf(types, node.props?.type);
    return t ? { type: t.name, name: t.name, objprop: true, choices: objPropChoices(t, owner, analysis, types, !!node.props?.static), properties: [] } : null;
  }
  const t = isBundle(node) ? fieldsTypeOf(types, node.props?.type) : null;
  return t ? { type: t.name, name: t.name, properties: fieldPaths(types, t, owner), exclusive: node.type === 'bundle' } : null;
}

// Le nombre de propriétés d'un nœud, ou de champs : ce que règlent sa poignée, son menu et son compteur.
// « Assembler » peut n'en montrer aucun : il rend alors le cluster à ses valeurs initiales.
export function itemRange(node, blocks, types = null, owner = null, analysis = null) {
  const cls = hasItems(node) ? itemsClass(node, blocks, types, owner, analysis) : null;
  if (!cls) return null;
  if (cls.objprop) {
    // Autant de lignes que d'attributs à lire et à écrire, au moins une.
    const items = node.props.items || [];
    const max = cls.choices.reduce((n, c) => n + (c.read ? 1 : 0) + (c.write ? 1 : 0), 0);
    return {
      count: items.length, min: 1, max: Math.max(max, items.length, 1), fixed: 0, per: 1,
      label: 'Nombre de propriétés', add: 'Ajouter une propriété', remove: 'Retirer la dernière propriété',
    };
  }
  const fields = isBundle(node);
  const items = node.props.items || [];
  return {
    // Un cluster : autant de champs que la poignée peut en ajouter encore, sous-champs compris (0.40). « Assembler » sur
    // un objet (0.41) en montre au moins un : il ne fait rien d'autre.
    count: items.length, min: node.type === 'bundle' && cls.type && !(types || []).some((x) => x.name === cls.type && x.kind === 'class') ? 0 : 1, max: fields ? resizeItems(items, Infinity, cls).length : (cls.properties || []).length, fixed: 0, per: 1,
    label: fields ? 'Nombre de champs' : 'Nombre de propriétés', add: fields ? 'Ajouter un champ' : 'Ajouter une propriété',
    remove: fields ? 'Retirer le dernier champ' : 'Retirer la dernière propriété',
  };
}

// Les propriétés d'un nœud portées à n : les premières d'avant, puis celles de la classe qui n'y sont pas.
// Pour en retirer, partent d'abord celles que la classe n'a plus (un champ retiré de son type, 0.38), puis
// les dernières. Les champs d'un cluster viennent avant ceux de leurs sous-champs (0.40) ; « Assembler »
// (exclusive) n'en prend pas un qui en recouvre un autre.
export function resizeItems(items, n, cls) {
  if (cls?.objprop) return resizeObjItems(items, n, cls.choices);
  const wanted = Math.max(0, n);
  const known = new Set((cls?.properties || []).map((p) => p.id));
  let out = [...(items || [])];
  while (out.length > wanted && out.some((id) => !known.has(id))) out.splice(out.findIndex((id) => !known.has(id)), 1);
  out = out.slice(0, wanted);
  const candidates = [...(cls?.properties || [])].sort((a, b) => (a.depth || 0) - (b.depth || 0));
  for (const p of candidates) {
    if (out.length >= wanted) break;
    if (out.includes(p.id) || (cls.exclusive && out.some((id) => overlaps(id, p.id)))) continue;
    out.push(p.id);
  }
  return out;
}

// Ce que l'on montre à l'utilisateur, et ses bornes. Un bloc qui nomme ses exemplaires (« repeatName » :
// { one: "un indice", many: "indices" }) parle d'eux : « Nombre d'indices », de 1 à 16. Sinon, un bloc
// dont seule la dernière entrée se répète parle de ses entrées : « Nombre d'entrées », de 2 à 17 pour
// Additionner ; un groupe, d'exemplaires. count - fixed est la propriété « repeat » du nœud ; per, le
// nombre d'entrées d'un exemplaire. L'analyse tient la même règle dans son message (analysis.cpp).
export function inputRange(def, props) {
  const r = repeatOf(def);
  if (!r) return null;
  if (r.size === 1 && !r.outs.length && !def.repeatName) {
    const fixed = r.first;
    return {
      count: fixed + repeatCount(def, props), min: fixed + r.min, max: fixed + r.max, fixed, per: 1,
      label: 'Nombre d\'entrées', add: 'Ajouter une entrée', remove: 'Retirer la dernière entrée',
    };
  }
  const name = def.repeatName || {};
  const one = name.one || 'un exemplaire';
  const many = name.many || 'exemplaires';
  return {
    count: repeatCount(def, props), min: r.min, max: r.max, fixed: 0, per: r.size || 1,
    label: 'Nombre ' + (/^[aeiouyéèêh]/i.test(many) ? 'd\'' : 'de ') + many,
    add: 'Ajouter ' + one, remove: 'Retirer ' + one.replace(/^(un|une) /, (m, a) => (a === 'un' ? 'le dernier ' : 'la dernière ')),
  };
}
