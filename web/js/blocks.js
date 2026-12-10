// blocks.js — ce que l'éditeur sait d'un bloc de bibliothèque au-delà de son dessin : ses entrées
// répétables et leurs exemplaires. Les mêmes règles que le cœur (src/blocks.cpp) : les dernières
// entrées d'un bloc peuvent être répétables, et forment alors un groupe ; un nœud en porte de 1 à N
// exemplaires, autant que le dit sa propriété « repeat ». Le premier exemplaire garde l'identifiant
// des broches, les suivants y ajoutent leur rang (y, y2, y3…), et ils se suivent sur le nœud :
// indice, valeur, indice 2, valeur 2… Une sortie peut se répéter avec le groupe : chaque exemplaire
// a alors la sienne.

export const REPEAT_PROP = 'repeat';
const DEFAULT_MAX = 16;
const MAX = 32;

const repeats = (pin) => pin && pin.repeat !== undefined && pin.repeat !== null && pin.repeat !== false;

// Le groupe répété d'un bloc : { pin, pins, outs, max, initial, size } — sa première entrée (qui en
// porte le nombre d'exemplaires), ses entrées, les sorties qui se répètent avec lui ; null s'il n'en a pas.
export function repeatOf(def) {
  const inputs = def?.inputs || [];
  let first = inputs.length;
  while (first > 0 && repeats(inputs[first - 1])) first--;
  if (first === inputs.length) return null;
  const pin = inputs[first];
  const r = pin.repeat;
  const max = typeof r === 'number' ? r : (typeof r === 'object' && r.max !== undefined ? r.max : DEFAULT_MAX);
  const initial = typeof r === 'object' && r.default !== undefined ? r.default : 1;
  if (!Number.isInteger(max) || max < 2 || max > MAX) return null;
  const outs = (def.outputs || []).filter(repeats);
  const pins = inputs.slice(first);
  return { pin, pins, outs, first, size: pins.length, max, initial: Number.isInteger(initial) && initial >= 1 && initial <= max ? initial : 1 };
}

// Nombre d'exemplaires du groupe pour un nœud aux propriétés données.
export function repeatCount(def, props) {
  const r = repeatOf(def);
  if (!r) return 1;
  const asked = props?.[REPEAT_PROP];
  if (typeof asked !== 'number' || Number.isNaN(asked)) return r.initial;
  if (!(asked >= 1)) return 1;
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
      count: fixed + repeatCount(def, props), min: fixed + 1, max: fixed + r.max, fixed, per: 1,
      label: 'Nombre d\'entrées', add: 'Ajouter une entrée', remove: 'Retirer la dernière entrée',
    };
  }
  const name = def.repeatName || {};
  const one = name.one || 'un exemplaire';
  const many = name.many || 'exemplaires';
  return {
    count: repeatCount(def, props), min: 1, max: r.max, fixed: 0, per: r.size,
    label: 'Nombre ' + (/^[aeiouyéèêh]/i.test(many) ? 'd\'' : 'de ') + many,
    add: 'Ajouter ' + one, remove: 'Retirer ' + one.replace(/^(un|une) /, (m, a) => (a === 'un' ? 'le dernier ' : 'la dernière ')),
  };
}
