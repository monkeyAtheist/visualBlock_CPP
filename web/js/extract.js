// extract.js — faire d'une sélection un sous-VI.
//
// Les blocs sélectionnés partent dans un nouveau VI, et un appel à ce VI prend leur place. Ce qui
// reliait la sélection au reste devient l'interface du nouveau VI :
//
//  - une entrée par source extérieure, même quand elle alimente plusieurs blocs de la sélection ;
//  - une sortie par source de la sélection lue au dehors, même par plusieurs blocs ;
//  - les bornes de la structure qui contient la sélection (i, un tunnel, un registre à décalage)
//    comptent comme l'extérieur : elles sont de l'autre côté du fil.
//
// Les accès aux variables globales partent tels quels : les globales sont au projet. Une variable du
// VI, elle, reste où elle est, et le nouveau VI en reçoit ou en rend la valeur :
//
//  - la sélection la lit : une entrée, alimentée par un accès en lecture laissé devant l'appel ;
//  - elle l'écrit à coup sûr, sans la lire : une sortie, écrite par un accès posé après l'appel ;
//  - elle la lit et l'écrit, ou ne l'écrit pas à coup sûr : les deux. Elle devient une entrée et
//    sortie du nouveau VI, sous le même nom : il la reçoit, la modifie, et la rend à la fin ;
//  - une variable locale dont tous les accès sont dans la sélection part avec elle, sauf dans une
//    boucle, où sa valeur doit survivre d'un tour à l'autre : elle reste alors, comme ci-dessus.
//
// Trois temps, pour que rien ne soit modifié avant que tout soit sûr : planExtraction lit la
// sélection et dit ce qui en sortirait, ou pourquoi ce n'est pas possible ; buildSubVi écrit le
// nouveau VI ; applyExtraction remplace la sélection par l'appel, une fois le VI enregistré.
//
// L'ordre d'exécution. Dans un cadre, un bloc attend ceux dont il reçoit un fil ; parmi les blocs
// prêts, le plus à gauche passe d'abord. Réunir des blocs en un seul peut donc changer l'ordre :
//
//  - un bloc resté dehors qui reçoit une valeur de la sélection et lui en rend une ferait une
//    boucle de câblage : la sélection est refusée ;
//  - l'appel prend la place du bloc de la sélection qui s'exécutait le premier. Si rien d'extérieur
//    ne s'exécutait entre les blocs de la sélection, l'ordre de tout le reste est alors inchangé ;
//  - sinon l'ordre peut changer, ce qui ne compte que pour deux blocs dont l'un écrit ce que
//    l'autre lit ou écrit : une variable, ou « le monde » (la console, l'horloge, une erreur levée).
//    orderChanges compare, pour ces paires, l'ordre d'avant et celui d'après, tels que l'analyse
//    les donne : l'éditeur dit ce qui a changé, plutôt que de le laisser découvrir à l'exécution.
//
// Deux autres choses tiennent à la place des blocs, et sont surveillées de la même façon :
//
//  - les entrées et les sorties d'un VI se rangent de haut en bas, d'après la place de leurs accès
//    sur la feuille. Les accès posés autour de l'appel s'alignent sur ses broches ; si cela change
//    l'ordre des entrées ou des sorties du VI, ils reprennent la hauteur de ceux qu'ils remplacent
//    (interfaceOrder dit l'ordre, applyExtraction choisit) ;
//  - une sortie de sous-VI n'est rendue qu'à la fin de l'appel. Si une erreur interrompt le
//    sous-VI, ce qu'il avait déjà écrit dans une variable du VI ne ressort donc pas, alors que les
//    blocs, eux, l'avaient bel et bien écrit. Cela ne se voit que si le VI attrape l'erreur :
//    le plan dit si la sélection peut lever une erreur (raises) sous une gestion d'erreur (guarded).

import { Doc, aimsIhm } from './doc.js';
import { clone, snap } from './util.js';
import { isLoop, disableState } from './structures.js';
import { isConcrete } from './types.js';
import { describeNode } from './geometry.js';

const keyOf = (end) => end[0] + '\n' + end[1];

// Cadres d'une structure qui s'exécutent à coup sûr, et en entier, chaque fois qu'elle s'exécute :
// une boucle For peut ne faire aucun tour, une condition ne retient qu'un cas, « Essayer » peut
// s'interrompre. C'est la règle des « écritures sûres » de l'analyse (voir docs/architecture.md).
function sureFrames(node) {
  switch (node.type) {
    case 'while':
    case 'timed':
    case 'task':
    case 'exclusive':
      return [0];
    case 'sequence':
      return node.frames.map((_, k) => k);
    case 'disable': {
      const state = disableState(node);
      return state === 'on' ? [0] : state === 'off' ? [1] : [];
    }
    case 'try':
      return [2];
    default:
      return [];
  }
}

// Vrai si une écriture câblée dans la variable s'exécute à coup sûr parmi ces nœuds.
function surelyWrites(diagram, only, id) {
  for (const n of diagram.nodes) {
    if (only && !only.has(n.id)) continue;
    if (n.type === 'var') {
      if (n.props.var === id && n.props.access === 'write' && diagram.wires.some((w) => w.to[0] === n.id)) return true;
      continue;
    }
    if (!n.frames) continue;
    if (sureFrames(n).some((k) => surelyWrites(n.frames[k], null, id))) return true;
  }
  return false;
}

// Ce qu'un nœud lit et écrit en dehors de ses fils : des variables, par leur identifiant, et « le
// monde ». Un bloc de base qui se réduit à une expression ne touche à rien ; un bloc d'un projet,
// un appel de sous-VI ou un bloc inconnu peuvent tout faire, et sont supposés agir.
const WORLD = '*';
const PURE_FAMILIES = new Set(['Numérique', 'Comparaison', 'Booléen', 'Bits', 'Chaîne', 'Tableau', 'Dictionnaire', 'Constantes']);
// Des instructions, pour plusieurs sorties ; des chemins, qui ne sont que du texte ; les dictionnaires (0.56).
const PURE_BLOCKS = new Set(['num.quotrem', 'num.minmax', 'arr.minmax', 'bits.split_bytes', 'str.replace', 'str.to_int', 'path.join', 'path.split', 'path.with_ext',
  'dict.get', 'dict.split', 'dict.set', 'dict.remove']);

function footprint(node, tools) {
  const fp = { reads: new Set(), writes: new Set() };
  const add = (n) => {
    if (n.type === 'comment' || n.type === 'macro') return;   // une valeur de macro (0.25) est une constante
    if (n.type === 'var') {
      (n.props.access === 'write' ? fp.writes : fp.reads).add(n.props.var);
    } else if (n.type === 'subvi') {
      fp.writes.add(WORLD);
      for (const [id, written] of tools.calleeGlobals(n.props.vi)) (written ? fp.writes : fp.reads).add(id);
    } else if (n.frames) {
      if (n.type === 'timed') fp.writes.add(WORLD);   // elle attend
      for (const t of n.tunnels || []) {
        if (t.var) {
          // Registre sur une variable (0.20) : la boucle la lit et l'écrit.
          fp.reads.add(t.var);
          fp.writes.add(t.var);
        }
      }
      for (const frame of n.frames) frame.nodes.forEach(add);
    } else {
      const def = tools.blocks?.byId.get(n.type);
      if (def?.category === 'Temps' && def.expr !== undefined) fp.reads.add(WORLD);   // elle lit l'horloge
      else if (!def || !(PURE_BLOCKS.has(def.id) || (def.expr !== undefined && PURE_FAMILIES.has(def.category)))) fp.writes.add(WORLD);
    }
  };
  add(node);
  return fp;
}

// Vrai si un nœud peut lever une erreur : « Lever une erreur », une saisie au clavier (elle peut
// être terminée), un appel de sous-VI, et tout bloc qui n'est pas de la bibliothèque de base, dont
// le C++ peut lancer une exception.
// « Construire un dictionnaire » (0.56) lève l'erreur −5 pour des tableaux de longueurs différentes.
const RAISES = new Set(['err.raise', 'err.raise_if', 'console.ask_text', 'console.ask_f64', 'console.ask_i32', 'console.ask_bool', 'dict.build']);
const QUIET = new Set(['console.print', 'console.write', 'console.pause', 'sys.exec', 'sys.run', 'sys.args', 'sys.getenv', 'time.wait', 'time.tick', 'time.now', 'file.exists']);

function mayRaise(node, tools) {
  if (node.type === 'comment' || node.type === 'var' || node.type === 'macro') return false;
  if (node.type === 'subvi') return true;
  if (node.frames) return node.frames.some((frame) => frame.nodes.some((n) => mayRaise(n, tools)));
  const def = tools.blocks?.byId.get(node.type);
  if (!def || RAISES.has(def.id)) return true;
  return !(QUIET.has(def.id) || PURE_BLOCKS.has(def.id) || (def.expr !== undefined && PURE_FAMILIES.has(def.category)));
}

// Entrées et sorties d'un VI, dans l'ordre que l'analyse leur donne : d'après leur accès le plus
// haut sur la feuille, puis le plus à gauche ; celles qui n'ont pas d'accès viennent ensuite, dans
// l'ordre de la table. Rend { inputs, outputs } : des listes d'identifiants.
export function interfaceOrder(doc) {
  const place = new Map();
  const seen = (id, at) => {
    const best = place.get(id);
    if (!best || at[0] < best[0] || (at[0] === best[0] && at[1] < best[1])) place.set(id, at);
  };
  for (const e of doc.index().nodes.values()) {
    const o = doc.origin(e.owner);
    if (e.node.type === 'var') seen(e.node.props.var, [o.y + e.node.y, o.x + e.node.x]);
    // Un registre sur une variable (0.20) compte comme un accès, à sa hauteur sur le bord de la boucle.
    for (const t of e.node.tunnels || []) {
      if (t.var) seen(t.var, [o.y + e.node.y + t.y, o.x + e.node.x]);
    }
  }
  const ranked = doc.variables.map((v, k) => ({ v, key: place.has(v.id) ? [0, ...place.get(v.id), k] : [1, 0, 0, k] }));
  ranked.sort((a, b) => a.key.find((x, i) => x !== b.key[i]) - b.key.find((x, i) => x !== a.key[i]) || 0);
  // Une entrée et sortie est des deux côtés.
  const ids = (...scopes) => ranked.filter((e) => scopes.includes(e.v.scope)).map((e) => e.v.id);
  return { inputs: ids('in', 'inout'), outputs: ids('out', 'inout') };
}

const sameOrder = (a, b) => a.inputs.join('\n') === b.inputs.join('\n') && a.outputs.join('\n') === b.outputs.join('\n');

// Ce par quoi deux nœuds dépendent de leur ordre : [{ r, aReads, aWrites, bReads, bWrites }].
function conflicts(a, b) {
  const list = [];
  for (const r of new Set([...a.writes, ...b.writes])) {
    const hit = { r, aReads: a.reads.has(r), aWrites: a.writes.has(r), bReads: b.reads.has(r), bWrites: b.writes.has(r) };
    if ((hit.aWrites && (hit.bReads || hit.bWrites)) || (hit.bWrites && hit.aReads)) list.push(hit);
  }
  return list;
}

// Ce que serait le sous-VI tiré des nœuds « ids » (tous dans le même cadre). Rien n'est modifié.
//
// tools.pin(extrémité, sens) : la broche d'une extrémité de fil du cadre de la sélection, avec son
//   type, son nom et sa place dans ce cadre, ou null ;
// tools.size(nœud) : sa largeur et sa hauteur ;
// tools.varType(id) : le type d'une variable, tel que la dernière vérification l'a établi ;
// tools.rank(id) : le rang d'exécution d'un nœud dans son cadre, ou rien s'il n'est pas connu ;
// tools.title(nœud) : de quoi le nommer dans un message ;
// tools.calleeGlobals(vi) : les globales que touche un VI, Map(identifiant -> il y écrit) ;
// tools.blocks : la bibliothèque de blocs du projet.
//
// Rend { error } quand la sélection ne peut pas devenir un sous-VI, sinon le plan : { scope, ids,
// nodes, wires, box, anchor, inputs, outputs, vars, order }.
export function planExtraction(doc, ids, tools) {
  const chosen = new Set(ids);
  const scope = doc.scopeOf(ids[0]);
  const diagram = doc.diagram(scope);
  const nodes = diagram.nodes.filter((n) => chosen.has(n.id));
  if (!nodes.some((n) => n.type !== 'comment')) return { error: 'Sélectionnez au moins un bloc à mettre dans le sous-VI.' };
  // Les nœuds d'arguments (0.22) lisent et écrivent ce que l'appel donne à ce VI : dans un sous-VI, ils
  // n'auraient plus rien à lire.
  const ARGS = new Set(['argcount', 'argnext', 'argwrite']);
  const hasArgs = (list) => list.some((n) => ARGS.has(n.type) || (n.frames || []).some((f) => hasArgs(f.nodes || [])));
  if (hasArgs(nodes)) {
    return { error: 'La sélection lit les arguments de ce VI (« Argument suivant », « Nombre d\'arguments » ou « Écrire l\'argument suivant ») : ils ne passent pas dans un sous-VI, qui ne recevrait pas ce que l\'appel donne à celui-ci.' };
  }
  // Les deux nœuds de l'appel (0.55) disent d'où ce VI est appelé : dans un sous-VI, ils diraient d'où celui-ci l'est.
  const CALLS = new Set(['callsite', 'argtext']);
  const hasCalls = (list) => list.some((n) => CALLS.has(n.type) || (n.frames || []).some((f) => hasCalls(f.nodes || [])));
  if (hasCalls(nodes)) {
    return { error: 'La sélection lit ce que l\'appel apprend à ce VI (« Lieu de l\'appel » ou « Texte de l\'argument ») : dans un sous-VI, ils diraient d\'où le sous-VI est appelé, et non ce VI.' };
  }
  // Une spécialisation (0.57) choisit son cadre selon le type T de ce VI générique : le sous-VI n'aurait pas ce T.
  const hasSpecialize = (list) => list.some((n) => n.type === 'specialize' || (n.frames || []).some((f) => hasSpecialize(f.nodes || [])));
  if (hasSpecialize(nodes)) {
    return { error: 'La sélection contient une spécialisation : elle choisit son cadre selon le type T de ce VI générique, que le sous-VI n\'aurait pas.' };
  }
  // Une structure d'événements (format 46) écoute une variable de ce VI, ou un geste sur ce qui la montre, sur un décor de sa
  // face-avant (format 51) : dans un sous-VI, elle écouterait les siens, que l'IHM ne montre pas. Une variable globale, un
  // élément de la vue web s'écoutent de partout.
  const listensHere = (list) => list.some((n) => (n.type === 'event' && n.frames.some((f) => (f.values || []).some((e) => e.decor || (e.var && doc.variable(e.var)))))
    || (n.frames || []).some((f) => listensHere(f.nodes || [])));
  if (listensHere(nodes)) {
    return { error: 'La sélection contient une structure d\'événements qui écoute une variable ou un décor de ce VI : dans un sous-VI, elle ne les entendrait plus. Une variable globale, un élément de l\'IHM du projet s\'écoutent de partout.' };
  }
  // Un nœud « Propriétés » ou « Méthode » de l'IHM (formats 47 et 52) qui vise une variable ou un décor de ce VI : dans un
  // sous-VI, il viserait les siens, qu'aucune fenêtre ne montre. Une variable globale, un élément de la vue web, un élément
  // reçu sur un fil (format 54), la fenêtre se visent de partout.
  const aimsHere = (list) => list.reduce((found, n) => found || (aimsIhm(n) && (doc.variable(n.props.var) || n.props.decor) ? n : null)
    || (n.frames || []).reduce((inner, f) => inner || aimsHere(f.nodes || []), null), null);
  const aiming = aimsHere(nodes);
  if (aiming) {
    const [name, lost] = aiming.type === 'ihmcall' ? ['Méthode', 'il n\'agirait plus sur cet élément'] : ['Propriétés', 'il ne réglerait plus cet élément'];
    return {
      error: `La sélection contient un nœud « ${name} » qui vise une variable ou un décor de ce VI : dans un sous-VI, ${lost}. `
        + 'Une variable globale, un élément de l\'IHM du projet, un élément reçu sur un fil se visent de partout.',
    };
  }

  const box = { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity };
  for (const n of nodes) {
    const size = tools.size(n);
    box.x0 = Math.min(box.x0, n.x);
    box.y0 = Math.min(box.y0, n.y);
    box.x1 = Math.max(box.x1, n.x + size.w);
    box.y1 = Math.max(box.y1, n.y + size.h);
  }
  const isOwner = (id) => scope.owner?.id === id;

  // Un bloc resté dehors, alimenté par la sélection et qui l'alimente en retour, directement ou par
  // d'autres : une fois la sélection réduite à un appel, ce serait une boucle de câblage.
  const next = new Map();
  for (const w of diagram.wires) {
    if (isOwner(w.from[0]) || isOwner(w.to[0])) continue;
    if (!next.has(w.from[0])) next.set(w.from[0], []);
    next.get(w.from[0]).push(w.to[0]);
  }
  const queue = [];
  for (const n of nodes) {
    for (const id of next.get(n.id) || []) {
      if (!chosen.has(id)) queue.push([id, id]);
    }
  }
  const seen = new Set();
  while (queue.length) {
    const [id, via] = queue.shift();
    if (chosen.has(id)) {
      const name = tools.title(doc.node(via));
      return { error: `« ${name} » reçoit une valeur de la sélection et lui en renvoie une : il ne peut pas rester en dehors. Ajoutez-le à la sélection, ou retirez-en ce qu'il alimente.` };
    }
    if (seen.has(id)) continue;
    seen.add(id);
    for (const to of next.get(id) || []) queue.push([to, via]);
  }
  const variableAt = (end) => {
    const node = isOwner(end[0]) ? null : doc.node(end[0]);
    return node?.type === 'var' ? doc.resolve(node.props.var) : null;
  };

  // Une entrée par source extérieure. Son nom : celui de la variable qu'elle lit, sinon celui de la
  // première broche qu'elle alimente. Sa place : en face de la plus haute de ces broches.
  const inputs = [];
  const sources = new Map();
  for (const w of diagram.wires) {
    if (chosen.has(w.from[0]) || !chosen.has(w.to[0])) continue;
    let input = sources.get(keyOf(w.from));
    if (!input) {
      input = { from: [...w.from], type: tools.pin(w.from, 'out')?.type, to: [], y: Infinity, name: variableAt(w.from)?.name || '' };
      sources.set(keyOf(w.from), input);
      inputs.push(input);
    }
    const pin = tools.pin(w.to, 'in');
    input.to.push([...w.to]);
    if (pin && pin.y < input.y) input.y = pin.y;
    if (!input.name && pin && !pin.bare && pin.name) input.name = pin.name;
  }
  if (inputs.some((input) => !isConcrete(input.type))) {
    return { error: 'Le type d\'une valeur qui entre dans la sélection n\'est pas encore connu. Corrigez d\'abord les erreurs du diagramme.' };
  }

  // Une sortie par source de la sélection lue au dehors. Son nom : celui de la variable où elle est
  // écrite, sinon celui de sa broche.
  const outputs = [];
  const taps = new Map();
  for (const w of diagram.wires) {
    if (!chosen.has(w.from[0]) || chosen.has(w.to[0])) continue;
    let output = taps.get(keyOf(w.from));
    if (!output) {
      const pin = tools.pin(w.from, 'out');
      output = { from: [...w.from], to: [], y: pin?.y ?? box.y0, name: '', pinName: pin && !pin.bare ? pin.name || '' : '' };
      taps.set(keyOf(w.from), output);
      outputs.push(output);
    }
    output.to.push([...w.to]);
    if (!output.name) output.name = variableAt(w.to)?.name || '';
  }
  for (const output of outputs) output.name = output.name || output.pinName || 'sortie';

  // Variables du VI auxquelles la sélection accède, à toutes les profondeurs.
  // top : hauteur de son accès le plus haut dans la sélection, dans le cadre de la sélection.
  const uses = new Map();
  const note = (id, y, read, write) => {
    const use = uses.get(id) || { count: 0, reads: false, writes: false, top: Infinity };
    use.count++;
    use.reads = use.reads || read;
    use.writes = use.writes || write;
    use.top = Math.min(use.top, y);
    uses.set(id, use);
  };
  const walk = (list, oy) => {
    for (const n of list) {
      if (n.type === 'var' && doc.variable(n.props.var)) note(n.props.var, oy + n.y, n.props.access !== 'write', n.props.access === 'write');
      // Un registre qui travaille sur une variable (0.20) la lit au début de chaque tour, et l'écrit.
      for (const t of n.tunnels || []) {
        if (t.var && doc.variable(t.var)) note(t.var, oy + n.y + t.y, true, true);
      }
      for (const frame of n.frames || []) walk(frame.nodes, oy + n.y);
    }
  };
  walk(nodes, 0);
  const looping = doc.chain(scope).some((s) => isLoop(s.owner));
  const vars = [];
  for (const [id, use] of uses) {
    const v = doc.variable(id);
    if (v.scope === 'local' && !looping && doc.usesOf(id) === use.count) {
      vars.push({ v, mode: 'move', top: use.top });
      continue;
    }
    const kept = use.reads || !surelyWrites(diagram, chosen, id);   // il faut la valeur qu'elle avait
    const mode = !use.writes ? 'in' : kept ? 'inout' : 'out';
    const type = isConcrete(v.type) ? v.type : tools.varType(id);
    if (mode !== 'out' && !isConcrete(type)) {
      return { error: `Le type de la variable « ${v.name} » n'est pas encore connu. Corrigez d'abord les erreurs du diagramme.` };
    }
    vars.push({ v, mode, type: mode === 'out' ? v.type : type, top: use.top });
  }

  // L'appel prendra la place du bloc qui s'exécute le premier : à défaut de rang, le plus à gauche.
  const blocks = nodes.filter((n) => n.type !== 'comment');
  const ranked = blocks.every((n) => tools.rank(n.id));
  const key = (n) => (ranked ? [tools.rank(n.id)] : [n.x, n.y]);
  const lead = blocks.reduce((a, b) => (key(b)[0] < key(a)[0] || (key(b)[0] === key(a)[0] && key(b)[1] < key(a)[1]) ? b : a));
  // De quoi comparer l'ordre d'exécution avant et après (voir orderChanges).
  const facts = (n) => ({ id: n.id, title: tools.title(n), rank: tools.rank(n.id) || 0, fp: footprint(n, tools) });
  const order = {
    inside: blocks.map(facts),
    outside: diagram.nodes.filter((n) => !chosen.has(n.id) && n.type !== 'comment').map(facts),
  };

  inputs.sort((a, b) => a.y - b.y);
  outputs.sort((a, b) => a.y - b.y);
  const wires = diagram.wires.filter((w) => chosen.has(w.from[0]) && chosen.has(w.to[0]));
  return {
    scope, ids: nodes.map((n) => n.id), nodes, wires, box, anchor: { x: lead.x, y: lead.y }, inputs, outputs, vars, order,
    iface: interfaceOrder(doc),
    raises: nodes.some((n) => mayRaise(n, tools)),
    guarded: doc.chain(scope).some((s) => s.owner.type === 'try'),
  };
}

// La largeur d'un accès à une variable du document doc, qui dépend de son nom et de son type : de quoi aligner à droite les
// entrées d'un VI que l'éditeur compose.
export function accessWidth(doc, blocks, access) {
  const ctx = {
    blocks,
    variable: (id) => {
      const v = doc.variable(id);
      return v ? { id, name: v.name, type: isConcrete(v.type) ? v.type : 'unknown', declared: v.type, scope: v.scope, constant: false } : null;
    },
  };
  return (id) => describeNode({ id: '', type: 'var', x: 0, y: 0, props: { var: id, access } }, ctx).w;
}

// Le nouveau VI. Inscrit dans le plan l'identifiant de chaque entrée et de chaque sortie : ce
// seront les broches de l'appel.
export function buildSubVi(doc, plan, name, blocks) {
  const sub = new Doc(doc.project, name, { description: '', variables: [], diagram: { nodes: [], wires: [] } });
  const local = new Map();   // variable du VI d'origine -> variable du sous-VI, pour les accès de la sélection
  const named = (base) => sub.uniqueVariableName(base);

  for (const m of plan.vars) {
    if (m.mode === 'move') local.set(m.v.id, sub.addVariable({ name: m.v.name, type: m.v.type, scope: 'local', default: m.v.default }).id);
  }
  // Une variable lue et écrite devient une entrée et sortie : le sous-VI la reçoit, la modifie et la
  // rend, sous le même nom ; l'appel a une broche de chaque côté.
  for (const m of plan.vars) {
    if (m.mode === 'move') continue;
    const made = sub.addVariable({ name: named(m.v.name), type: m.type, scope: m.mode, default: m.v.default, base: m.v.base });
    local.set(m.v.id, made.id);
    if (m.mode !== 'in') m.outId = made.id;
    if (m.mode !== 'out') m.inId = made.id;
  }
  for (const input of plan.inputs) input.id = sub.addVariable({ name: named(input.name || 'entrée'), type: input.type, scope: 'in' }).id;
  for (const output of plan.outputs) output.id = sub.addVariable({ name: named(output.name), type: 'auto', scope: 'out' }).id;

  // Les entrées à gauche, chacune en face de ce qu'elle alimente ; la sélection ; les sorties à droite.
  const widthOf = accessWidth(sub, blocks, 'read');
  const column = Math.max(0, ...plan.inputs.map((input) => widthOf(input.id)));
  const left = plan.inputs.length ? 40 + column + 60 : 40;
  const dx = left - plan.box.x0;
  const dy = 40 - plan.box.y0;
  const rename = (list) => {
    for (const n of list) {
      if (n.type === 'var' && local.has(n.props.var)) n.props.var = local.get(n.props.var);
      for (const t of n.tunnels || []) {
        if (t.var && local.has(t.var)) t.var = local.get(t.var);   // registre sur une variable (0.20)
      }
      for (const frame of n.frames || []) rename(frame.nodes);
    }
  };
  const moved = clone(plan.nodes);
  rename(moved);
  for (const n of moved) {
    n.x += dx;
    n.y += dy;
  }
  sub.nodes.push(...moved);
  sub.wires.push(...clone(plan.wires));
  sub.touch();

  let floor = -Infinity;
  for (const input of plan.inputs) {
    const y = Math.max(snap(input.y + dy - 10), floor);
    floor = y + 30;
    const access = sub.addNode('var', 40 + column - widthOf(input.id), y, { var: input.id, access: 'read' });
    for (const to of input.to) sub.addWire([access.id, 'out'], to);
  }
  const right = snap(plan.box.x1 + dx) + 60;
  floor = -Infinity;
  for (const output of plan.outputs) {
    const y = Math.max(snap(output.y + dy - 10), floor);
    floor = y + 30;
    const access = sub.addNode('var', right, y, { var: output.id, access: 'write' });
    sub.addWire(output.from, [access.id, 'in']);
  }

  return sub;
}

// Remplace la sélection par un appel au sous-VI, déjà enregistré et vérifié. describe(nœud) rend
// sa géométrie, l'interface du sous-VI étant connue. À appeler dans un doc.change. Rend l'appel.
// L'appel se pose là où était le bloc de la sélection qui s'exécutait le premier (voir l'en-tête).
export function applyExtraction(doc, plan, name, describe) {
  const { scope } = plan;
  doc.removeNodes(plan.ids);
  const call = doc.addNode('subvi', plan.anchor.x, plan.anchor.y, { vi: name }, scope);
  const g = describe(call);
  plan.callId = call.id;
  const rowOf = (list, id) => list.find((p) => p.id === id)?.y ?? g.h / 2;

  for (const input of plan.inputs) doc.addWire(input.from, [call.id, input.id], scope);
  for (const output of plan.outputs) {
    for (const to of output.to) doc.addWire([call.id, output.id], to, scope);
  }
  for (const m of plan.vars) {
    if (m.inId) {
      const access = doc.addNode('var', 0, call.y + rowOf(g.inputs, m.inId) - 10, { var: m.v.id, access: 'read' }, scope);
      access.x = call.x - 40 - describe(access).w;
      doc.addWire([access.id, 'out'], [call.id, m.inId], scope);
      m.readId = access.id;
    }
    if (m.outId) {
      const access = doc.addNode('var', call.x + g.w + 40, call.y + rowOf(g.outputs, m.outId) - 10, { var: m.v.id, access: 'write' }, scope);
      doc.addWire([call.id, m.outId], [access.id, 'in'], scope);
      m.writeId = access.id;
    }
  }

  // Alignés sur les broches, les accès aux entrées et aux sorties du VI ont pu changer de hauteur,
  // et avec elle l'ordre des entrées ou des sorties : ils reprennent alors celle des accès qu'ils
  // remplacent, à 30 de distance au moins les uns des autres. Si l'ordre n'y revient pas (deux accès
  // à la même hauteur, que seule leur abscisse départageait), ils restent alignés : l'éditeur le dira.
  doc.touch();
  if (!sameOrder(interfaceOrder(doc), plan.iface)) {
    const aligned = [];
    for (const side of ['readId', 'writeId']) {
      let floor = -Infinity;
      const moved = plan.vars.filter((m) => m[side] && m.v.scope !== 'local').sort((a, b) => a.top - b.top);
      for (const m of moved) {
        const access = doc.node(m[side]);
        aligned.push([access, access.y]);
        access.y = Math.max(snap(m.top), floor);
        floor = access.y + 30;
      }
    }
    doc.touch();
    if (!sameOrder(interfaceOrder(doc), plan.iface)) {
      for (const [access, y] of aligned) access.y = y;
      doc.touch();
    }
  }
  return call;
}

// Ce qui ne s'exécute plus dans le même ordre, une fois la sélection devenue un appel. Seules
// comptent les paires de blocs dont l'ordre décide de quelque chose (voir conflicts).
//
// inside(id) : rang d'un bloc de la sélection dans le sous-VI ; after(id) : rang d'un nœud dans le
// cadre, l'appel posé. Un rang inconnu (diagramme en erreur) écarte la paire.
// Rend une liste de { where, a, b } : « inside », deux blocs de la sélection ; « outside », deux
// blocs restés dehors ; « around », un bloc resté dehors (a) et un bloc de la sélection (b).
export function orderChanges(plan, inside, after) {
  const changes = [];
  const swapped = (was, now) => was && now && Math.sign(was) !== Math.sign(now);
  const { inside: sel, outside: out } = plan.order;
  const known = (...ranks) => ranks.every(Boolean);

  for (let i = 0; i < sel.length; i++) {
    for (let j = i + 1; j < sel.length; j++) {
      const a = sel[i];
      const b = sel[j];
      if (!conflicts(a.fp, b.fp).length || !known(a.rank, b.rank, inside(a.id), inside(b.id))) continue;
      if (swapped(a.rank - b.rank, inside(a.id) - inside(b.id))) changes.push({ where: 'inside', a: a.title, b: b.title });
    }
  }
  for (let i = 0; i < out.length; i++) {
    for (let j = i + 1; j < out.length; j++) {
      const a = out[i];
      const b = out[j];
      if (!conflicts(a.fp, b.fp).length || !known(a.rank, b.rank, after(a.id), after(b.id))) continue;
      if (swapped(a.rank - b.rank, after(a.id) - after(b.id))) changes.push({ where: 'outside', a: a.title, b: b.title });
    }
  }
  // Ce qu'un bloc de la sélection faisait d'une variable du VI, c'est maintenant la lecture posée
  // devant l'appel ou l'écriture posée derrière qui le fait ; pour tout le reste, c'est l'appel.
  for (const o of out) {
    for (const s of sel) {
      for (const hit of conflicts(o.fp, s.fp)) {
        const m = plan.vars.find((x) => x.v.id === hit.r && x.mode !== 'move');
        const carriers = m ? [hit.bReads && m.readId, hit.bWrites && m.writeId].filter(Boolean) : [plan.callId];
        for (const id of carriers) {
          if (known(o.rank, s.rank, after(o.id), after(id)) && swapped(o.rank - s.rank, after(o.id) - after(id))) {
            changes.push({ where: 'around', a: o.title, b: s.title, before: o.rank < s.rank });
          }
        }
      }
    }
  }
  return changes;
}
