// scale.js — l'échelle d'un élément gradué : un cadran, un bouton rotatif, une barre, un réservoir, un thermomètre.
//
// Ses bornes, ses graduations, ses zones de couleur, la place d'une valeur le long d'une barre ou sur l'arc d'un cadran.
// Et, à la fin, ce que les réglages d'un élément disent de son apparence et de son état (lookOf) : ce qui se pose sur sa
// boîte, que la feuille de style lit.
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

// Ce qui est rempli prend la couleur de la zone où tombe la valeur ; ou bien (« paint ») chaque zone y garde la sienne, à
// sa place sur l'échelle (« zones »), ou elles s'y fondent l'une dans l'autre (« blend »). Rend alors les arrêts d'un dégradé
// tout le long de l'échelle, du bas vers le haut : [{ at : la part de l'échelle, de 0 à 1, color }] — sous la première
// zone, une couleur vide, celle de l'élément. Rien : une seule couleur.
export function stopsOf(props, zones, range) {
  if (!zones.length || !['zones', 'blend'].includes(props?.paint)) return [];
  const stops = partOf(range, zones[0].from) > 0 ? [{ at: 0, color: '' }] : [];
  for (const z of zones) {
    const at = partOf(range, z.from);
    if (props.paint === 'zones' && stops.length) stops.push({ at, color: stops[stops.length - 1].color });
    stops.push({ at, color: z.color });
  }
  stops.push({ at: 1, color: stops[stops.length - 1].color });
  return stops;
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

// --- L'apparence et l'état réglés d'un élément -------------------------------------------------------------------------
//
// Ce que les réglages d'un élément disent de son état (« dimmed », « invisible ») et de son apparence (« font »,
// « size », « bold », « italic », « ink », « labelInk », « fill », « border », « borderWidth », « radius ») se pose sur
// sa boîte : une classe par réglage (« fl-… »), et sa valeur dans une variable (« --fl-… ») que la feuille de style lit
// (style.css, « L'apparence et l'état réglés d'un élément »). La feuille n'écrit toujours aucune couleur : celle d'un
// réglage est un nom de COLORS, que chaque thème teint, ou le code qu'écrit l'utilisateur.

// Les familles de design (« design ») : au trait, « ink », celle d'office ; « soft », Moderne ; « relief » ; « desk », Pupitre ;
// « neon ». Celle d'un élément pose « fk » et « fk-… » sur son corps, sauf la première (style.css, « Les familles de design »).
// NEW_DESIGN : celle d'un élément qu'on pose ; un élément d'avant, qui n'en dit rien, garde son dessin.
export const DESIGNS = ['ink', 'soft', 'relief', 'desk', 'neon'];
export const NEW_DESIGN = 'soft';
export const designOf = (props) => (DESIGNS.includes(props?.design) ? props.design : 'ink');
export const designClasses = (design) => (design === 'ink' ? [] : ['fk', 'fk-' + design]);

// Toutes ces classes et toutes ces variables : qui pose une apparence retire celles qu'elle ne dit plus.
export const LOOK_CLASSES = ['fl-dimmed', 'fl-invisible', 'fl-font', 'fl-size', 'fl-bold', 'fl-regular', 'fl-italic', 'fl-ink', 'fl-label-ink', 'fl-fill', 'fl-on-light', 'fl-on-dark',
  'fl-on-tint', 'fl-edge', 'fl-edge-w', 'fl-round', 'fl-hollow', 'fl-open'];
export const LOOK_VARS = ['--fl-font', '--fl-size', '--fl-ink', '--fl-label-ink', '--fl-fill', '--fl-edge', '--fl-edge-w', '--fl-round'];

// Les trois polices qui ne nomment aucun fichier : celle de la fenêtre, une police à empattements, celle à chasse fixe.
export const FONTS = { sans: 'var(--font)', serif: 'Georgia, "Times New Roman", Times, serif', mono: 'var(--mono)' };
// Les familles que CSS connaît sans guillemets ; le nom d'une police du PC : des lettres, des chiffres, des espaces.
export const FAMILIES = ['serif', 'sans-serif', 'monospace', 'cursive', 'fantasy', 'system-ui'];
const FONT_NAME = /^[\p{L}\p{N}][\p{L}\p{N} ._-]{0,63}$/u;

// Une police réglée, telle qu'elle s'écrit dans un style : « sans », « serif », « mono », ou le nom d'une police du PC
// (plusieurs, séparés par des virgules : la première que le PC a) — suivie de celle de la fenêtre, qui la remplace là où
// elle manque. Rien pour ce qui ne peut pas être un nom : ce qui est écrit ici entre dans une feuille de style.
export function fontOf(said) {
  if (typeof said !== 'string') return '';
  const text = said.trim();
  if (Object.keys(FONTS).includes(text)) return FONTS[text];
  const names = text.split(',').map((x) => x.trim().replace(/^(["'])(.*)\1$/, '$2').trim()).filter(Boolean);
  if (!names.length || !names.every((n) => FONT_NAME.test(n))) return '';
  return names.map((n) => (FAMILIES.includes(n.toLowerCase()) ? n.toLowerCase() : `"${n}"`)).join(', ') + ', var(--font)';
}

// Un entier réglé dans ses bornes, ou rien : une clé absente ou vide, ce qui n'est pas un nombre, ce qui sort des bornes.
function wholeOf(said, lo, hi) {
  const n = numberOf(said);
  if (n === null) return null;
  const whole = Math.round(n);
  return whole >= lo && whole <= hi ? whole : null;
}

// La clarté d'une couleur écrite (« #c00 », « #c00000 »), de 0 (noir) à 1 (blanc) : sa luminance relative.
export function lightOf(hex) {
  const text = hex.length === 4 ? [...hex.slice(1)].map((c) => c + c).join('') : hex.slice(1);
  const part = (k) => {
    const c = parseInt(text.slice(2 * k, 2 * k + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * part(0) + 0.7152 * part(1) + 0.0722 * part(2);
}

// L'encre qui se lit sur un fond réglé, quand on n'a pas réglé la couleur des lettres : la classe qui la donne. Sur une
// couleur écrite, l'encre sombre dès que le fond est assez clair pour qu'elle s'y lise mieux que la claire ; sur une
// couleur nommée, que chaque thème teint, celle qui s'écrit sur les couleurs.
const inkOn = (fill) => (Object.keys(COLORS).includes(fill) ? 'fl-on-tint' : lightOf(fill) > 0.19 ? 'fl-on-light' : 'fl-on-dark');

// Un panneau « sans fond » : celui d'une vue (« kind »), ou d'une face-avant (« decor »).
export const seesThrough = (p) => p?.hollow === true && (p.kind || p.decor) === 'panel';

// L'apparence et l'état d'un élément d'après ses réglages : { classes, vars (nom de la variable : sa valeur), off }.
// « off » : il est grisé ou invisible, et ne se règle pas.
export function lookOf(props) {
  const p = props && typeof props === 'object' ? props : {};
  const classes = [];
  const vars = {};
  const say = (cls, name, value) => {
    classes.push(cls);
    if (name) vars[name] = value;
  };
  if (p.dimmed === true) say('fl-dimmed');
  if (p.invisible === true) say('fl-invisible');
  if (fontOf(p.font)) say('fl-font', '--fl-font', fontOf(p.font));
  const size = wholeOf(p.size, 6, 400);
  if (size !== null) say('fl-size', '--fl-size', size + 'px');
  if (p.bold === true) say('fl-bold');
  else if (p.bold === false) say('fl-regular');
  if (p.italic === true) say('fl-italic');
  if (colorOf(p.ink)) say('fl-ink', '--fl-ink', colorOf(p.ink));
  if (colorOf(p.labelInk)) say('fl-label-ink', '--fl-label-ink', colorOf(p.labelInk));
  if (colorOf(p.fill)) {
    say('fl-fill', '--fl-fill', colorOf(p.fill));
    if (!colorOf(p.ink)) say(inkOn(p.fill));
  }
  if (colorOf(p.border)) say('fl-edge', '--fl-edge', colorOf(p.border));
  const width = wholeOf(p.borderWidth, 0, 20);
  if (width !== null) say('fl-edge-w', '--fl-edge-w', width + 'px');
  const radius = wholeOf(p.radius, 0, 100);
  if (radius !== null) say('fl-round', '--fl-round', radius + 'px');
  // Un panneau sans fond : on voit au travers. Sans bordure non plus, rien ne coupe ce qu'il contient.
  if (seesThrough(p)) {
    say('fl-hollow');
    if (width === 0) say('fl-open');
  }
  return { classes, vars, off: p.dimmed === true || p.invisible === true };
}
