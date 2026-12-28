// scale.js — l'échelle d'un élément gradué : un cadran, un bouton rotatif, une barre, un réservoir, un thermomètre.
//
// Ses bornes, ses graduations, ses zones de couleur, la place d'une valeur le long d'une barre ou sur l'arc d'un cadran.
// Rien ici ne touche à la page : elements.js dessine d'après ce que ce module calcule, et tests/editeur.test.mjs l'essaie
// sous Node. Comme elements.js, il fait partie de la page d'un programme à IHM : il n'importe rien.

// Un nombre réglé dans une fiche, ou rien : une clé absente ou vide, un texte qui n'en est pas un, un nombre qui n'est
// pas fini.
export function numberOf(v) {
  if (typeof v === 'number') return Number.isFinite(v) ? v : null;
  if (typeof v !== 'string' || v.trim() === '') return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

// Les bornes d'une échelle : celles qu'on a réglées (« min », « max ») ; sans bas, 0 ; sans haut, 100 — ou 100 de plus
// que le bas, quand il est au-dessus. « flat » : le haut n'est pas au-dessus du bas, et rien ne s'y mesure.
export function rangeOf(props = {}) {
  const from = numberOf(props.min) ?? 0;
  const to = numberOf(props.max) ?? (from < 100 ? 100 : from + 100);
  return { from, to, flat: !(to > from) };
}

// La part de l'échelle qu'une valeur atteint, de 0 à 1 ; 0 pour ce qui n'est pas un nombre.
export function partOf(range, value) {
  const n = Number(value);
  if (range.flat || !Number.isFinite(n)) return 0;
  return Math.min(1, Math.max(0, (n - range.from) / (range.to - range.from)));
}

// Une valeur ramenée dans les bornes, et à un pas compté depuis le bas ; entière, pour une variable entière.
export function stepped(range, value, step, integer = false) {
  const bound = (v) => Math.min(range.to, Math.max(range.from, v));
  let v = bound(Number(value) || 0);
  if (step > 0) v = bound(range.from + Math.round((v - range.from) / step) * step);
  return integer ? Math.round(v) : Number(v.toPrecision(12));
}

// --- Les graduations ------------------------------------------------------------------------------------------------

// Un pas « rond » : 1, 2, 2,5 ou 5 fois une puissance de dix.
function isRound(step) {
  if (!(step > 0) || !Number.isFinite(step)) return false;
  let m = step / 10 ** Math.floor(Math.log10(step));
  if (m >= 9.999999) m /= 10;
  else if (m < 1) m *= 10;
  return [1, 2, 2.5, 5].some((x) => Math.abs(m - x) < 1e-9);
}

const isWhole = (x) => Math.abs(x - Math.round(x)) < 1e-9;

// Le nombre de divisions d'une échelle quand on ne le dit pas : parmi 5, 4, 6, 3 et 2, la première qui donne un pas rond
// et des graduations qui en sont des multiples (-50, -25, 0, 25, 50 plutôt que -50, -30, -10…) ; à défaut la première qui
// donne un pas rond ; à défaut 4. integer : les valeurs sont entières, et un pas l'est aussi tant que l'échelle s'y
// prête — de 0 à 3, on lit 0, 1, 2, 3, et non des demis qu'un entier ne prend jamais ; faute de pas rond, une division
// par unité jusqu'à dix unités (de 0 à 7), sinon la première qui tombe sur des entiers (de 0 à 255 : cinq, de 51 en 51).
// Une échelle d'entiers qui ne se partage pas ainsi (de 0 à 23) garde ses quatre divisions.
export function divisionsOf(range, integer = false) {
  const span = range.to - range.from;
  const tries = [5, 4, 6, 3, 2];
  const whole = integer && isWhole(range.from) && isWhole(span);
  const fits = (n) => isRound(span / n) && (!whole || isWhole(span / n));
  const even = () => (span <= 10 ? Math.round(span) : tries.find((n) => isWhole(span / n)));
  return tries.find((n) => fits(n) && isWhole(range.from / (span / n))) ?? tries.find(fits) ?? (whole ? even() : undefined) ?? 4;
}

// En combien de parts de petits traits partagent un pas : 5, 4 ou 2, la première qui donne un pas rond — et entier, pour
// des valeurs entières. À défaut 5 ; aucun petit trait entre des entiers qui se suivent.
function subdivisions(step, integer) {
  const fits = (parts) => isRound(step / parts) && (!integer || isWhole(step / parts));
  return [5, 4, 2].find(fits) ?? (integer ? 1 : 5);
}

// Les graduations d'une échelle. count : le nombre de divisions voulu, de 1 à 50 (0, ou rien : au mieux, divisionsOf) ;
// integer : les valeurs sont entières. Rend { major : les valeurs des grands traits, les deux bouts compris ; minor : celles
// des petits traits ; step : l'écart entre deux grands traits }. Une échelle plate n'en a pas.
export function ticksOf(range, count = 0, integer = false) {
  if (range.flat) return { major: [], minor: [], step: 0 };
  const n = Number.isInteger(count) && count >= 1 && count <= 50 ? count : divisionsOf(range, integer);
  const step = (range.to - range.from) / n;
  const major = [];
  for (let k = 0; k <= n; k++) major.push(k === n ? range.to : range.from + k * step);
  const parts = subdivisions(step, integer);
  const minor = [];
  for (let k = 0; k < n; k++) {
    for (let j = 1; j < parts; j++) minor.push(range.from + (k + j / parts) * step);
  }
  return { major, minor, step };
}

// Une graduation écrite : avec trois chiffres significatifs du pas, sans zéro de trop — 0, 13.8, 27.5, 41.3, 55.
export function tickText(value, step) {
  if (!Number.isFinite(value)) return '';
  const size = Math.abs(step) > 0 && Number.isFinite(step) ? Math.floor(Math.log10(Math.abs(step))) : 0;
  const text = value.toFixed(Math.min(12, Math.max(0, 2 - size)));
  const short = text.includes('.') ? text.replace(/0+$/, '').replace(/\.$/, '') : text;
  return short === '-0' ? '0' : short;
}

// --- Les couleurs ---------------------------------------------------------------------------------------------------

// Les couleurs qu'un réglage peut nommer, et la variable de la feuille de style qui les porte : chacun des deux thèmes a
// les siennes.
export const COLORS = { green: 'var(--t-bool)', red: 'var(--err)', amber: 'var(--led-amber)', blue: 'var(--t-i32)' };
const HEX = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i;

// Une couleur réglée, telle qu'elle s'écrit dans un style : un de ces noms, ou « #c00 », « #c00000 ». Rien pour le reste.
export function colorOf(said) {
  if (typeof said !== 'string') return '';
  if (Object.keys(COLORS).includes(said)) return COLORS[said];
  return HEX.test(said) ? said : '';
}

// Les zones de couleur d'une échelle (« zones » : [{ from, color }]) : chacune commence à « from » et va jusqu'à la
// suivante, la dernière jusqu'en haut ; sous la première, l'élément garde sa couleur. Rend [{ from, to, color }], rangées
// et bornées à l'échelle. Ce qui est mal écrit, vide ou hors de l'échelle est écarté ; de deux zones qui commencent au
// même endroit, la dernière écrite l'emporte.
export function zonesOf(props, range) {
  if (range.flat || !Array.isArray(props?.zones)) return [];
  const list = props.zones
    .map((z) => ({ from: numberOf(z?.from), color: colorOf(z?.color) }))
    .filter((z) => z.from !== null && z.color && z.from < range.to)
    .sort((a, b) => a.from - b.from);
  const out = [];
  list.forEach((z, k) => {
    const from = Math.max(range.from, z.from);
    const to = k + 1 < list.length ? Math.min(range.to, Math.max(from, list[k + 1].from)) : range.to;
    if (to > from) out.push({ from, to, color: z.color });
  });
  return out;
}

// La couleur d'une valeur d'après les zones de son échelle : celle de la zone où elle tombe, ou rien.
export function zoneAt(zones, value) {
  const n = Number(value);
  let color = '';
  if (!Number.isFinite(n)) return color;
  for (const z of zones) {
    if (n >= z.from) color = z.color;
  }
  return color;
}

// --- Un cadran ------------------------------------------------------------------------------------------------------

// L'arc d'un cadran s'ouvre vers le bas : il tourne de 240°, de -120° à +120° autour du haut, dans le sens des aiguilles
// d'une montre.
export const SWEEP = 240;

// L'angle d'une part de l'échelle (de 0 à 1), en degrés : 0 vers le haut.
export const angleOf = (part) => (part - 0.5) * SWEEP;

// Le point d'un cercle à cet angle.
export function pointAt(cx, cy, r, deg) {
  const a = (deg - 90) * Math.PI / 180;
  return [cx + r * Math.cos(a), cy + r * Math.sin(a)];
}

const short = (n) => String(Math.round(n * 100) / 100);

// Le tracé SVG d'un arc de cercle d'un angle à un autre, dans le sens des aiguilles d'une montre.
export function arcPath(cx, cy, r, a0, a1) {
  const [x0, y0] = pointAt(cx, cy, r, a0);
  const [x1, y1] = pointAt(cx, cy, r, a1);
  return `M${short(x0)} ${short(y0)}A${short(r)} ${short(r)} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${short(x1)} ${short(y1)}`;
}

// La part de l'échelle que désigne un point autour du centre d'un cadran : là où l'on clique, là où l'on tire. Dans
// l'ouverture du bas, c'est le bout le plus proche.
export function partAt(cx, cy, x, y) {
  const deg = Math.atan2(x - cx, cy - y) * 180 / Math.PI;   // 0 vers le haut, de -180 à 180
  return Math.min(1, Math.max(0, deg / SWEEP + 0.5));
}
