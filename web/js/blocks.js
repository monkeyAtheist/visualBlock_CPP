// blocks.js — ce que l'éditeur sait d'un bloc de bibliothèque au-delà de son dessin : ses entrées
// répétables et leurs exemplaires. Les mêmes règles que le cœur (src/blocks.cpp) : les dernières
// entrées d'un bloc peuvent être répétables, et forment alors un groupe ; un nœud en porte de 1 à N
// exemplaires, autant que le dit sa propriété « repeat ». Le premier exemplaire garde l'identifiant
// des broches, les suivants y ajoutent leur rang (y, y2, y3…), et ils se suivent sur le nœud :
// indice, valeur, indice 2, valeur 2… Une sortie peut se répéter avec le groupe : chaque exemplaire
// a alors la sienne. L'appel d'un VI à sortie répétable sans entrée répétable (0.21) a un groupe sans
// entrées : ses exemplaires ne sont que des sorties, et la première porte leur nombre.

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

// Sorties d'un nœud : celles qui se répètent avec le groupe, en autant d'exemplaires.
export function blockOutputs(def, props) {
  const outputs = def?.outputs || [];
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

// Le nombre de propriétés d'un nœud : ce que règlent sa poignée, son menu et son compteur.
export function itemRange(node, blocks) {
  const cls = node?.type === 'prop' ? classOf(blocks, node.props?.class) : null;
  if (!cls) return null;
  return {
    count: (node.props.items || []).length, min: 1, max: (cls.properties || []).length, fixed: 0, per: 1,
    label: 'Nombre de propriétés', add: 'Ajouter une propriété', remove: 'Retirer la dernière propriété',
  };
}

// Les propriétés d'un nœud portées à n : les premières d'avant, puis celles de la classe qui n'y sont pas.
export function resizeItems(items, n, cls) {
  const out = (items || []).slice(0, Math.max(0, n));
  for (const p of cls?.properties || []) {
    if (out.length >= n) break;
    if (!out.includes(p.id)) out.push(p.id);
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
