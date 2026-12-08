// blocks.js — ce que l'éditeur sait d'un bloc de bibliothèque au-delà de son dessin : son entrée
// répétable et ses exemplaires. Les mêmes règles que le cœur (src/blocks.cpp) : la dernière entrée
// d'un bloc peut être répétable ; un nœud en porte alors de 1 à N exemplaires, autant que le dit sa
// propriété « repeat » ; le premier garde l'identifiant de la broche, les suivants y ajoutent leur
// rang (y, y2, y3…).

export const REPEAT_PROP = 'repeat';
const DEFAULT_MAX = 16;
const MAX = 32;

// L'entrée répétable d'un bloc : { pin, max, initial } ; null s'il n'en a pas.
export function repeatOf(def) {
  const pin = def?.inputs?.[def.inputs.length - 1];
  const r = pin?.repeat;
  if (!pin || r === undefined || r === null || r === false) return null;
  const max = typeof r === 'number' ? r : (typeof r === 'object' && r.max !== undefined ? r.max : DEFAULT_MAX);
  const initial = typeof r === 'object' && r.default !== undefined ? r.default : 1;
  if (!Number.isInteger(max) || max < 2 || max > MAX) return null;
  return { pin, max, initial: Number.isInteger(initial) && initial >= 1 && initial <= max ? initial : 1 };
}

// Nombre d'exemplaires de l'entrée répétable pour un nœud aux propriétés données.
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

// Entrées d'un nœud : celles du bloc, l'entrée répétable en autant d'exemplaires qu'il en demande.
export function blockInputs(def, props) {
  const inputs = def?.inputs || [];
  const r = repeatOf(def);
  if (!r) return inputs;
  const out = inputs.slice(0, -1);
  const count = repeatCount(def, props);
  for (let k = 1; k <= count; k++) out.push({ ...r.pin, id: repeatedPinId(r.pin.id, k), name: repeatedPinName(r.pin.name, k) });
  return out;
}

// Ce que l'on montre à l'utilisateur : le nombre total d'entrées du bloc, et ses bornes.
export function inputRange(def, props) {
  const r = repeatOf(def);
  if (!r) return null;
  const fixed = def.inputs.length - 1;
  return { count: fixed + repeatCount(def, props), min: fixed + 1, max: fixed + r.max, fixed };
}
