// rules.js — « Suit une valeur » : ce qui, dans un élément d'une IHM, dépend de ce que vaut une variable. Le fond d'une vanne est
// vert quand elle est ouverte, son volet tourne avec sa position, un avertissement ne se voit qu'en alarme.
//
// Un élément le dit par ses règles (« rules »), chacune { key, var, map } : le réglage de sa fiche qu'elle écrit, la variable qu'elle
// suit — sans elle, la règle attend —, et ses lignes, [[ce que vaut la variable, ce que vaut alors le réglage], …]. D'un booléen,
// d'un texte, d'une énumération (l'identifiant de sa valeur), c'est la ligne qui dit cette valeur-là. D'un nombre, un réglage qui en
// est un — un angle, une largeur — va tout droit d'une ligne à la suivante, et s'arrête à la première et à la dernière ; un autre —
// une couleur, un texte — est celui de la dernière ligne que le nombre a atteinte, comme les zones d'une barre. Là où une règle ne
// dit rien — pas de ligne pour cette valeur, ou null pour réglage —, l'élément garde celui de sa fiche. Sa place seule se dit d'un
// décalage : « x » et « y », dans une règle, de combien il s'écarte de celle de sa fiche. Qui le déplace n'a rien à y changer.
//
// Le diagramme l'emporte : ce qu'il écrit lui-même (le nœud « Propriétés ») passe devant une règle.
//
// Rien ici ne touche à la page : ce module s'essaie sous Node (tests/regles.test.mjs). Il fait partie de la page d'un programme à
// IHM. La fenêtre de bureau fait le même calcul (resources/desktop_transport.cpp, « Ce qui suit une valeur ») : qui change l'un
// change l'autre, et tests/test_vue_bureau_regles.py les compare.

import { splitType, isRealBase, isEnum } from './types.js';

// Les réglages qui se comptent en entiers — des pixels, des rangs (« int », resources/ihm.elements.json) — : ce qu'une règle calcule
// pour eux s'arrondit au plus proche.
export const WHOLE = new Set(['x', 'y', 'w', 'h', 'tab', 'digits', 'lines', 'ticks', 'places', 'thick', 'size', 'borderWidth', 'radius', 'history']);

// Comment une règle lit une variable de ce type : « exact », la ligne qui dit sa valeur ; « along », un nombre, entre les lignes ; rien :
// elle ne la suit pas.
export function readOf(type) {
  if (!type) return '';
  const { base, rank } = splitType(type);
  if (rank !== 0) return '';
  if (base === 'bool' || base === 'string' || isEnum(type)) return 'exact';
  return isRealBase(base) ? 'along' : '';
}
// Les lignes écrites pour une variable de ce type servent-elles à une autre ? À un nombre, celles d'un autre nombre ; d'une énumération,
// celles de la même.
export const sameLines = (a, b) => readOf(a) !== '' && (a === b || (readOf(a) === 'along' && readOf(b) === 'along'));

const isOne = (rule) => !!rule && typeof rule === 'object' && typeof rule.key === 'string' && Array.isArray(rule.map);
// Les règles d'un élément : celles qui se lisent.
export const rulesOf = (item) => (Array.isArray(item?.rules) ? item.rules.filter(isOne) : []);
// Les variables qu'elles suivent.
export const followed = (item) => rulesOf(item).map((rule) => rule.var).filter(Boolean);

// Ce qu'une règle donne à son réglage quand sa variable, de ce type, vaut cela — un décalage, pour « x » et « y » — ; undefined quand
// elle n'en dit rien.
export function ruled({ key, map }, value, type) {
  const lines = map.filter((line) => Array.isArray(line) && line.length === 2);
  const read = readOf(type);
  if (read === 'exact') return lines.find(([at]) => at === value)?.[1] ?? undefined;
  const x = typeof value === 'string' && value !== '' ? Number(value) : value;   // un entier de 64 bits voyage en texte
  if (read !== 'along' || typeof x !== 'number' || Number.isNaN(x)) return undefined;
  const steps = lines.filter(([at]) => Number.isFinite(at)).sort((a, b) => a[0] - b[0]);
  const next = steps.findIndex(([at]) => at > x);
  const past = next < 0 ? steps[steps.length - 1] : steps[next - 1];   // la dernière ligne atteinte
  if (!steps.length || !steps.every(([, to]) => Number.isFinite(to))) return past?.[1] ?? undefined;
  const [low, high] = [past || steps[0], next < 0 ? past : steps[next]];
  const at = low === high || !past ? low[1] : low[1] + (high[1] - low[1]) * ((x - low[0]) / (high[0] - low[0]));
  return WHOLE.has(key) ? Math.floor(at + 0.5) : at;
}

// Les réglages que donnent à un élément ses règles : { réglage: valeur }. De deux règles d'un même réglage, la dernière qui en dit
// quelque chose. known(variable) : { value, type }, ou rien tant qu'on ne sait pas ce qu'elle vaut.
export function ruledProps(item, known) {
  const out = {};
  for (const rule of rulesOf(item)) {
    const v = known(rule.var);
    const to = v ? ruled(rule, v.value, v.type) : undefined;
    if (to === undefined) continue;
    if (rule.key !== 'x' && rule.key !== 'y') out[rule.key] = to;
    else if (typeof to === 'number') out[rule.key] = to + Math.round(Number(item[rule.key]) || 0);
  }
  return out;
}

// Les images qu'un élément nomme : la sienne, et celles que lui donnent ses règles.
export const picturesOf = (item) => (item?.kind !== 'image' ? [] : [...new Set([item.src, ...rulesOf(item).filter((rule) => rule.key === 'src').flatMap(({ map }) => map.map((line) => line?.[1]))])]
  .filter((name) => typeof name === 'string' && name));
// Le même élément, ses images sous d'autres noms : now(nom) -> le nouveau, ou rien pour une image qu'il n'a plus.
export function pictured(item, now) {
  if (item.kind !== 'image') return item;
  const out = { ...item };
  if (item.src && now(item.src)) out.src = now(item.src);
  else if (item.src) delete out.src;
  if (item.rules) out.rules = rulesOf(item).map((rule) => (rule.key === 'src' ? { ...rule, map: rule.map.map(([at, to]) => [at, to ? now(to) || null : to]) } : rule));
  return out;
}
