// decor.js — les traits, les formes et les cadres d'une IHM : ce qui la décore, sans rien montrer d'une variable.
//
// Un trait (« line ») : couché, debout ou en diagonale ; plein, en tirets, en points, double ; avec ou sans flèche. Une
// forme (« shape ») : un rectangle, une ellipse, un triangle, un losange, un hexagone, une flèche pleine ; son fond, uni ou
// en dégradé, sa bordure, son ombre. Et le relief, qu'un cadre (« frame ») peut prendre aussi : il sort de la fenêtre,
// s'y enfonce, ou y est gravé. Et ce qui fait tourner un décor : un texte et une image aussi.
//
// D'abord les calculs, qui ne touchent pas à la page (tests/editeur.test.mjs les essaie sous Node) ; puis le dessin, en SVG,
// à la taille de sa boîte. Comme elements.js, ce module fait partie de la page d'un programme à IHM. La fenêtre de bureau a
// les mêmes mesures et fait les mêmes calculs (resources/desktop_transport.cpp, « Les traits et les formes ») : qui change
// l'un change l'autre, et tests/test_vue_bureau_decors.py les compare.

import { h, s } from './util.js';
import { colorOf, numberOf } from './scale.js';

// ------------------------------------------------------------------------------------------------------------------
// Les calculs
// ------------------------------------------------------------------------------------------------------------------

// Un entier entre deux bornes, ou ce qu'on prend sans lui.
const whole = (said, lo, hi, other) => {
  const n = numberOf(said);
  const k = n === null ? NaN : Math.round(n);
  return k >= lo && k <= hi ? k : other;
};

// Une flèche reste à plat ; ce qui est en relief est toujours plein.
const ENDS = ['end', 'start', 'both'];
const RELIEFS = ['raised', 'sunken', 'etched'];
export const reliefOf = (props) => (RELIEFS.includes(props.relief) && !ENDS.includes(props.ends) ? props.relief : 'flat');
const DASHES = ['dash', 'dot', 'dashdot', 'double'];
export const dashOf = (props) => (DASHES.includes(props.dash) && reliefOf(props) === 'flat' ? props.dash : 'solid');

// L'épaisseur d'un trait ; celle de la bordure d'une forme, d'un cadre, un pixel d'office. Un relief a deux tons à montrer,
// un trait double un vide entre deux filets : il leur faut deux pixels, et trois.
const leastOf = (props) => (reliefOf(props) !== 'flat' ? 2 : dashOf(props) === 'double' ? 3 : 1);
export const thickOf = (props) => Math.max(leastOf(props), whole(props.thick, 1, 60, 2));
export const rimOf = (props) => {
  const said = whole(props.borderWidth, 0, 20, 1);
  return said && Math.max(leastOf(props), said);
};
// Chacun des deux filets d'un trait double : le tiers de son épaisseur, en pixels entiers.
const thinOf = (thick) => Math.max(1, Math.round(thick / 3));

const FIGURES = ['ellipse', 'triangle', 'diamond', 'hexagon', 'arrow'];
export const figureOf = (props) => (FIGURES.includes(props.figure) ? props.figure : 'rect');
// Une flèche va d'office vers la droite, un triangle pointe vers le haut ; les autres n'ont pas de sens.
const TURNS = ['up', 'right', 'down', 'left'];
export const turnOf = (props) => (TURNS.includes(props.turn) ? props.turn : figureOf(props) === 'arrow' ? 'right' : 'up');
export const turns = (figure) => figure === 'arrow' || figure === 'triangle';

// Les coins d'une forme qui en a, dans une boîte de w sur h, dans le sens des aiguilles d'une montre. Un triangle, une flèche
// sont dessinés pointe en haut, puis tournés : leur boîte garde ses côtés.
export function cornersOf(figure, turn, w, h) {
  if (figure === 'diamond') return [[w / 2, 0], [w, h / 2], [w / 2, h], [0, h / 2]];
  if (figure === 'hexagon') {
    const q = Math.min(w / 4, h / 2);
    return [[q, 0], [w - q, 0], [w, h / 2], [w - q, h], [q, h], [0, h / 2]];
  }
  if (figure !== 'triangle' && figure !== 'arrow') return [[0, 0], [w, 0], [w, h], [0, h]];
  const lying = turn === 'left' || turn === 'right';
  const [a, b] = lying ? [h, w] : [w, h];   // sa largeur et sa hauteur, pointe en haut
  const head = Math.min(a * 0.6, b * 0.6);  // la hauteur de la pointe d'une flèche
  const up = figure === 'triangle' ? [[a / 2, 0], [a, b], [0, b]]
    : [[a / 2, 0], [a, head], [a * 0.74, head], [a * 0.74, b], [a * 0.26, b], [a * 0.26, head], [0, head]];
  if (turn === 'right') return up.map(([x, y]) => [w - y, x]);
  if (turn === 'down') return up.map(([x, y]) => [w - x, h - y]);
  if (turn === 'left') return up.map(([x, y]) => [y, h - x]);
  return up;
}

// Un contour fermé, en points, dans le sens des aiguilles d'une montre, rentré de « inset » : un rectangle aux coins
// arrondis et une ellipse sont suivis d'assez près pour que leurs cordes ne se voient pas.
const ARC = 12;   // les cordes d'un coin arrondi
const ROUND = 96; // celles d'une ellipse
export function outlineOf(figure, turn, w, h, radius = 0, inset = 0) {
  if (figure === 'ellipse') {
    const [a, b] = [Math.max(0, w / 2 - inset), Math.max(0, h / 2 - inset)];
    return Array.from({ length: ROUND }, (_, k) => {
      const t = (k / ROUND) * 2 * Math.PI - Math.PI / 2;
      return [w / 2 + a * Math.cos(t), h / 2 + b * Math.sin(t)];
    });
  }
  if (figure === 'rect') {
    const [x0, y0, x1, y1] = [inset, inset, Math.max(inset, w - inset), Math.max(inset, h - inset)];
    const r = Math.max(0, Math.min(radius, w / 2, h / 2) - inset);
    if (r < 0.5) return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
    const corner = (cx, cy, from) => Array.from({ length: ARC + 1 }, (_, k) => {
      const t = ((from + (k / ARC) * 90) * Math.PI) / 180;
      return [cx + r * Math.cos(t), cy + r * Math.sin(t)];
    });
    return [...corner(x0 + r, y0 + r, 180), ...corner(x1 - r, y0 + r, 270), ...corner(x1 - r, y1 - r, 0), ...corner(x0 + r, y1 - r, 90)];
  }
  return shrink(cornersOf(figure, turn, w, h), inset);
}

// Ce contour rentré de d pixels : chaque côté avance d'autant vers l'intérieur, et deux côtés voisins se rejoignent où ils se
// croisent alors.
export function shrink(points, d) {
  if (!d) return points;
  const n = points.length;
  const side = (k) => {
    const [[x0, y0], [x1, y1]] = [points[k % n], points[(k + 1) % n]];
    const long = Math.hypot(x1 - x0, y1 - y0) || 1;
    const [ux, uy] = [(x1 - x0) / long, (y1 - y0) / long];
    return { x: x0 - uy * d, y: y0 + ux * d, ux, uy };   // l'intérieur est à droite de qui suit le contour
  };
  return points.map((p, k) => {
    const [a, b] = [side(k + n - 1), side(k)];
    const cross = a.ux * b.uy - a.uy * b.ux;
    if (Math.abs(cross) < 1e-6) return [b.x, b.y];
    const t = ((b.x - a.x) * b.uy - (b.y - a.y) * b.ux) / cross;
    return [a.x + a.ux * t, a.y + a.uy * t];
  });
}

// La lumière vient d'en haut à gauche. Ce que reçoit un côté qui va de p à q, dans le sens des aiguilles d'une montre : 1 en
// pleine lumière — un bord du haut ou de gauche —, −1 dans l'ombre — celui du bas ou de droite —, par huitièmes.
export function lightOn(p, q) {
  const [dx, dy] = [q[0] - p[0], q[1] - p[1]];
  const long = Math.hypot(dx, dy) || 1;
  return Math.round(Math.max(-1, Math.min(1, (dx - dy) / long)) * 8) / 8;
}

// Les facettes d'un relief, entre deux contours du même nombre de points : { light, points } — celles que la lumière touche
// de même, et qui se suivent, n'en font qu'une.
export function facetsOf(outer, inner, sunken = false) {
  const n = outer.length;
  const lights = outer.map((p, k) => lightOn(p, outer[(k + 1) % n]) * (sunken ? -1 : 1));
  // On part d'une facette qui ne continue pas la précédente, pour n'en couper aucune en deux.
  const start = lights.findIndex((l, k) => l !== lights[(k + n - 1) % n]);
  if (start < 0) return [{ light: lights[0], points: [...outer, outer[0], inner[0], ...[...inner].reverse()] }];
  const out = [];
  for (let k = 0; k < n;) {
    const first = start + k;
    let last = first;
    while (last + 1 < start + n && lights[(last + 1) % n] === lights[first % n]) last++;
    const ring = Array.from({ length: last - first + 2 }, (_, i) => (first + i) % n);
    out.push({ light: lights[first % n], points: [...ring.map((i) => outer[i]), ...ring.reverse().map((i) => inner[i])] });
    k = last - start + 1;
  }
  return out;
}

// Les morceaux d'un trait de cette longueur : [[du début, à la fin]], en pixels. Des tirets, des points commencent et
// finissent par un morceau entier : c'est l'écart qui s'étire. Un point est un morceau sans longueur, que ses bouts ronds
// dessinent.
export function piecesOf(dash, thick, long) {
  const u = Math.max(2, thick);
  if (dash !== 'dash' && dash !== 'dot' && dash !== 'dashdot') return [[0, long]];
  // Ce qui se répète : ses morceaux, puis l'écart ; et ce qui finit.
  const beat = dash === 'dash' ? [[0, 3 * u]] : dash === 'dot' ? [[0, 0]] : [[0, 3 * u], [4.5 * u, 5.5 * u]];
  const step = dash === 'dash' ? 5 * u : dash === 'dot' ? 2 * u : 7 * u;
  const tail = beat[0][1];
  if (long <= tail) return [[0, long]];
  const n = Math.max(1, Math.round((long - tail) / step));
  const pace = (long - tail) / n;
  const wide = pace / step;     // les écarts, et le court morceau d'un trait mixte, s'étirent ensemble
  const out = [];
  for (let k = 0; k < n; k++) {
    for (const [a, b] of beat) out.push([k * pace + (a ? tail + (a - tail) * wide : 0), k * pace + (a ? tail + (a - tail) * wide + (b - a) : b)]);
  }
  out.push([long - tail, long]);
  return out;
}

// Un trait dans sa boîte de w sur h : { from, to, thick, ux, uy, long }. En diagonale, il va d'un coin à l'autre, en rentrant
// de la moitié de son épaisseur ; couché ou debout, au milieu.
export function lineOf(props, w, h) {
  const thick = thickOf(props);
  const way = ['v', 'down', 'up'].includes(props.way) ? props.way : 'h';
  const m = thick / 2;
  const [from, to] = way === 'h' ? [[0, h / 2], [w, h / 2]] : way === 'v' ? [[w / 2, 0], [w / 2, h]]
    : way === 'down' ? [[m, m], [Math.max(m, w - m), Math.max(m, h - m)]] : [[m, Math.max(m, h - m)], [Math.max(m, w - m), m]];
  const long = Math.hypot(to[0] - from[0], to[1] - from[1]);
  return { way, thick, from, to, long, ux: long ? (to[0] - from[0]) / long : 1, uy: long ? (to[1] - from[1]) / long : 0 };
}

// La pointe d'une flèche, d'après l'épaisseur du trait : sa longueur, et la moitié de sa largeur.
export const headOf = (thick) => { const long = Math.max(9, 4 * thick); return { long, half: 0.45 * long }; };
// Ce que prend une flèche en travers : ses pointes, et autant de pixels que son trait à un nombre pair près, pour qu'il tombe
// au milieu sur des pixels entiers.
const acrossOf = (thick) => {
  const wide = Math.ceil(2 * headOf(thick).half);
  return wide + ((wide - thick) % 2 ? 1 : 0);
};

// La taille d'office d'un trait, d'une forme. En travers, un trait couché ou debout n'a que son épaisseur, ou celle de ses
// pointes, et cela ne se règle pas (« fixed ») : sa boîte s'aligne sur ce qui l'entoure, et la tirer change sa longueur.
export function drawnSize(kind, props) {
  if (kind !== 'line') return { w: 140, h: 90 };
  const { way, thick } = lineOf(props, 0, 0);
  if (way === 'down' || way === 'up') return { w: 160, h: 100 };
  const across = ENDS.includes(props.ends) ? acrossOf(thick) : thick;
  return way === 'v' ? { w: across, h: 200, fixed: 'w' } : { w: 200, h: across, fixed: 'h' };
}

// Ce que devient un trait qu'on tourne : il garde sa longueur ; en diagonale, sa boîte prend de la hauteur, ou de la largeur.
export function turnedLine(props, way) {
  const size = drawnSize('line', props);
  const w = props.w > 0 && size.fixed !== 'w' ? props.w : size.w;
  const tall = props.h > 0 && size.fixed !== 'h' ? props.h : size.h;
  const part = (long) => Math.max(20, Math.round((long * 0.6) / 10) * 10);
  const lying = way !== 'v' && way !== 'down' && way !== 'up';
  const said = lying ? null : way;
  if (lying) return { way: said, w: size.fixed === 'w' ? tall : w, h: null };
  if (way === 'v') return { way: said, w: null, h: size.fixed === 'h' ? w : tall };
  return { way: said, w: size.fixed === 'w' ? part(tall) : w, h: size.fixed === 'h' ? part(w) : tall };
}

// Ce qui se trace d'un trait : { strokes : [[x0, y0, x1, y1]], thick : leur épaisseur, dots : elle l'est par points ronds,
// heads : les pointes, trois points chacune }. Une pointe tient dans la longueur du trait, qui s'arrête un peu avant elle.
export function strokesOf(props, w, h) {
  const line = lineOf(props, w, h);
  const dash = dashOf(props);
  const { long: tip, half } = headOf(line.thick);
  const room = Math.min(tip, line.long / 2);
  const start = props.ends === 'start' || props.ends === 'both';
  const end = props.ends === 'end' || props.ends === 'both';
  const [a, b] = [start ? room * 0.8 : 0, line.long - (end ? room * 0.8 : 0)];
  const at = (t, off = 0) => [line.from[0] + line.ux * t - line.uy * off, line.from[1] + line.uy * t + line.ux * off];
  const head = (t, back) => [at(t), at(t + back, half * (room / tip)), at(t + back, -half * (room / tip))];
  const pieces = piecesOf(dash, line.thick, Math.max(0, b - a)).map(([p, q]) => [a + p, a + q]);
  const thin = thinOf(line.thick);
  const lanes = dash === 'double' ? [-(line.thick - thin) / 2, (line.thick - thin) / 2] : [0];
  return {
    strokes: lanes.flatMap((off) => pieces.map(([p, q]) => [...at(p, off), ...at(q, off)])),
    thick: dash === 'double' ? thin : line.thick,
    dots: dash === 'dot',
    heads: [...(start ? [head(0, room)] : []), ...(end ? [head(line.long, -room)] : [])],
  };
}

// Les mêmes morceaux, le long d'un contour fermé : le pourtour d'une forme ou d'un cadre en tirets ou en points. Rend des
// lignes brisées ; celles de points n'en ont qu'un.
export function rimPieces(points, dash, thick) {
  const n = points.length;
  const at = [0];
  for (let k = 0; k < n; k++) at.push(at[k] + Math.hypot(points[(k + 1) % n][0] - points[k][0], points[(k + 1) % n][1] - points[k][1]));
  const long = at[n];
  if (!(long > 0)) return [];
  const u = Math.max(2, thick);
  const step = dash === 'dash' ? 5 * u : dash === 'dot' ? 2 * u : 7 * u;
  const beat = dash === 'dash' ? [[0, 3 * u]] : dash === 'dot' ? [[0, 0]] : [[0, 3 * u], [4.5 * u, 5.5 * u]];
  const count = Math.max(1, Math.round(long / step));
  const wide = long / count / step;
  const spot = (t) => {
    let k = 0;
    while (k < n - 1 && at[k + 1] < t) k++;
    const part = at[k + 1] > at[k] ? (t - at[k]) / (at[k + 1] - at[k]) : 0;
    const [p, q] = [points[k], points[(k + 1) % n]];
    return [p[0] + (q[0] - p[0]) * part, p[1] + (q[1] - p[1]) * part];
  };
  const out = [];
  for (let k = 0; k < count; k++) {
    for (const [a, b] of beat) {
      const [from, to] = [(k * step + a) * wide, (k * step + b) * wide];
      const between = at.map((t, i) => [t, i]).filter(([t, i]) => i > 0 && i < n && t > from && t < to).map(([, i]) => points[i]);
      out.push(b > a ? [spot(from), ...between, spot(Math.min(to, long))] : [spot(from)]);
    }
  }
  return out;
}

// --- Un décor tourné ---
//
// Un texte, un trait, une forme, une image tournent autour de leur centre (« angle », en degrés, dans le sens des aiguilles d'une
// montre). C'est leur boîte entière qui tourne, avec son fond et sa bordure ; sa place et sa taille restent celles qu'elle a droite.
const TURNED = ['label', 'text', 'line', 'shape', 'image'];
export const canTurn = (it) => TURNED.includes(it?.decor);
// Un angle ramené dans le tour, de −180, exclu, à 180 ; et celui d'un élément. 0 : il est droit.
export function inTurn(n) {
  const at = Math.round((((n % 360) + 360) % 360) * 100) / 100;
  return at > 180 ? Math.round((at - 360) * 100) / 100 : at;
}
export function angleOf(it) {
  const n = canTurn(it) ? numberOf(it.props.angle) : null;
  return n === null ? 0 : inTurn(n);
}
// Tourne sa boîte. Sans largeur réglée, un texte se replie au bord de ce qui le porte ; tourné, ce bord n'est plus au bout de ses lignes.
export function turnTo(box, angle) {
  box.style.transform = angle ? `rotate(${angle}deg)` : '';
  if (angle && !box.style.width) box.style.width = 'max-content';
}
export const turnBox = (box, it) => turnTo(box, angleOf(it));
const turned = (x, y, angle) => {
  const [c, s] = [Math.cos((angle * Math.PI) / 180), Math.sin((angle * Math.PI) / 180)];
  return [x * c - y * s, x * s + y * c];
};
// Le rectangle qui entoure une boîte tournée, en pixels entiers : ce qu'on en voit.
export function boundsOf(r, angle) {
  if (!angle) return r;
  const [a, b] = [turned(r.w / 2, r.h / 2, angle), turned(r.w / 2, -r.h / 2, angle)];
  const [half, tall] = [Math.max(Math.abs(a[0]), Math.abs(b[0])), Math.max(Math.abs(a[1]), Math.abs(b[1]))];
  const [x, y] = [Math.round(r.x + r.w / 2 - half), Math.round(r.y + r.h / 2 - tall)];
  return { ...r, x, y, w: Math.round(r.x + r.w / 2 + half) - x, h: Math.round(r.y + r.h / 2 + tall) - y };
}
// Où va le coin d'une boîte dont on change la taille en tirant son bord droit ou celui du bas : ceux d'en face ne bougent pas à
// l'écran. was : sa boîte d'avant ; now : { w, h }.
export function cornerFor(was, now, angle) {
  if (!angle) return { x: was.x, y: was.y };
  const [dx, dy] = turned((now.w - was.w) / 2, (now.h - was.h) / 2, angle);
  return { x: Math.round(was.x + was.w / 2 + dx - now.w / 2), y: Math.round(was.y + was.h / 2 + dy - now.h / 2) };
}
// Un pas de la souris, vu le long des côtés d'une boîte tournée.
export const stepAlong = (dx, dy, angle) => (angle ? turned(dx, dy, -angle) : [dx, dy]);

// ------------------------------------------------------------------------------------------------------------------
// Le dessin
// ------------------------------------------------------------------------------------------------------------------

// Un cadre est une balise, que la feuille de style borde, et son titre a derrière lui le papier de la feuille. Celui qui a un
// relief, une ombre, un dégradé ou un trait qui n'est pas plein se dessine comme une forme, et son trait s'interrompt sous son
// titre ; de même un cadre titré posé sur une forme (over), que ce papier trouerait.
export const drawnFrame = (props, over = false) => reliefOf(props) !== 'flat' || dashOf(props) !== 'solid' || props.shadow === true || !!colorOf(props.fade)
  || (over && !!props.text);
// Un décor que ce module dessine : un trait, une forme, un cadre de cette sorte.
export const isDrawn = (kind, props, over = false) => kind === 'line' || kind === 'shape' || (kind === 'frame' && drawnFrame(props, over));

const two = (n) => Math.round(n * 100) / 100;
const trace = (points, closed = true) => points.map(([x, y], k) => `${k ? 'L' : 'M'}${two(x)} ${two(y)}`).join('') + (closed ? 'Z' : '');

// Le ton d'une facette : celui de ce qui porte le relief, éclairci ou assombri. Un thème sombre éclaircit moins et assombrit
// davantage (--bevel-light et --bevel-dark, style.css).
const toneOf = (light) => (light === 0 ? 'var(--fd-tone)'
  : light > 0 ? `color-mix(in srgb, #fff calc(var(--bevel-light) * ${light}), var(--fd-tone))` : `color-mix(in srgb, #000 calc(var(--bevel-dark) * ${-light}), var(--fd-tone))`);
const facets = (outer, inner, sunken) => facetsOf(outer, inner, sunken).map(({ light, points }) => s('path', { d: trace(points), style: `fill: ${toneOf(light)}` }));

let names = 0;   // pour que l'identifiant d'un dégradé, d'une découpe soit le seul de sa page

// Une forme, ou le pourtour d'un cadre, dans une boîte de w sur h. Le fond d'un cadre est vide tant qu'on ne le règle pas.
// gap : [du, au], ce que son titre prend du bord du haut, où rien ne se trace.
function figureParts(props, w, h, frame, gap = null) {
  const figure = frame ? 'rect' : figureOf(props);
  const turn = turnOf(props);
  const relief = reliefOf(props);
  const dash = dashOf(props);
  const rim = rimOf(props);
  const radius = whole(props.radius, 0, 100, 0);
  const at = (inset) => outlineOf(figure, turn, w, h, radius, inset);
  const out = [];
  const fill = colorOf(props.fill);
  const fade = colorOf(props.fade);
  const bare = props.hollow === true || (frame && !fill && !fade);
  if (!bare) {
    const inset = relief === 'flat' && dash !== 'solid' ? 0 : rim / 2;
    let face = 'var(--fd-face)';
    if (fade) {
      const id = `fd-fade-${++names}`;
      out.push(s('defs', {}, s('linearGradient', { id, x1: 0, y1: 0, x2: 0, y2: 1 },
        s('stop', { offset: 0, style: 'stop-color: var(--fd-face)' }), s('stop', { offset: 1, style: 'stop-color: var(--fd-fade)' }))));
      face = `url(#${id})`;
    }
    // Sous une bordure pleine, le fond s'arrête à son milieu : il ne la dépasse pas, et ne laisse rien voir entre eux. Où le
    // titre l'interrompt, il va jusqu'au bord.
    out.push(s('path', { class: 'fd-face', d: trace(at(inset)), style: `fill: ${face}` }));
    if (gap && inset) out.push(s('path', { class: 'fd-face', d: `M${gap[0]} 0H${gap[1]}V${Math.ceil(inset)}H${gap[0]}Z`, style: 'fill: var(--fd-face)' }));
  }
  if (!rim) return out;
  const line = (points, thick, more = '') => s('path', { class: 'fd-rim' + more, d: Array.isArray(points) ? trace(points) : points, 'stroke-width': thick });
  const edge = [];
  if (relief !== 'flat') {
    // Le ton de ce qui porte le relief, sous les facettes : la couture de deux voisines ne laisse pas voir le fond.
    edge.push(line(at(rim / 2), rim, ' fd-bed'));
    const half = Math.round(rim / 2);   // un sillon : son bord extérieur descend, l'intérieur remonte
    if (relief === 'etched') edge.push(...facets(at(0), at(half), true), ...facets(at(half), at(rim), false));
    else edge.push(...facets(at(0), at(rim), relief === 'sunken'), line(at(0.5), 1, ' fd-hair'));
  } else if (dash === 'double') {
    const thin = thinOf(rim);
    for (const inset of [thin / 2, rim - thin / 2]) edge.push(line(at(inset), thin));
  } else if (dash !== 'solid') {
    // Un point que le titre couperait en deux n'y est pas.
    const cut = ([[x, y], ...more]) => gap && !more.length && y < rim && x > gap[0] - rim && x < gap[1] + rim;
    edge.push(line(rimPieces(at(rim / 2), dash, rim).filter((p) => !cut(p)).map((p) => trace(p.length > 1 ? p : [p[0], p[0]], false)).join(''), rim, dash === 'dot' ? ' dots' : ''));
  } else edge.push(line(at(rim / 2), rim));
  if (!gap) return [...out, ...edge];
  // Tout sauf le passage du titre, dans l'épaisseur du bord du haut — un pixel de plus : l'anticrénelage n'en laisse rien.
  const id = `fd-gap-${++names}`;
  const clip = s('clipPath', { id }, s('path', { 'clip-rule': 'evenodd', d: `M-9 -9H${w + 9}V${h + 9}H-9ZM${gap[0]} -9H${gap[1]}V${rim + 1}H${gap[0]}Z` }));
  return [...out, s('defs', {}, clip), s('g', { 'clip-path': `url(#${id})` }, ...edge)];
}

// Les deux moitiés d'un trait en relief, en pixels entiers : { off : le milieu de chacune, compté de celui du trait ; thick ; light }.
// Le côté qui regarde la lumière est au-dessus d'un trait couché, à gauche d'un trait debout.
export function halvesOf(props, w, h) {
  const { thick, ux, uy } = lineOf(props, w, h);
  const lit = uy - ux <= 0 ? -1 : 1;
  const up = reliefOf(props) === 'raised' ? 1 : -1;
  const [near, far] = [Math.ceil(thick / 2), Math.floor(thick / 2)];
  return [{ off: (lit * (thick - near)) / 2, thick: near, light: up }, { off: (-lit * (thick - far)) / 2, thick: far, light: -up }];
}

// Un trait. En relief, il a deux moitiés : l'une dans la lumière, l'autre dans l'ombre.
function lineParts(props, w, h) {
  const { strokes, thick, dots, heads } = strokesOf(props, w, h);
  const path = (list, attrs) => s('path', { ...attrs, d: list.map(([x0, y0, x1, y1]) => trace([[x0, y0], [x1, y1]], false)).join('') });
  if (reliefOf(props) !== 'flat') {
    const { ux, uy } = lineOf(props, w, h);
    return halvesOf(props, w, h).map((half) => path(strokes.map(([x0, y0, x1, y1]) => [x0 - uy * half.off, y0 + ux * half.off, x1 - uy * half.off, y1 + ux * half.off]),
      { class: 'fd-stroke', 'stroke-width': half.thick, style: `stroke: ${toneOf(half.light)}` }));
  }
  return [path(strokes, { class: 'fd-stroke' + (dots ? ' dots' : ''), 'stroke-width': two(thick) }),
    ...heads.map((points) => s('path', { class: 'fd-head', d: trace(points) }))];
}

// Le dessin d'un trait, d'une forme, du pourtour d'un cadre, dans une boîte de w sur h.
const partsOf = (kind, props, w, h, gap) => (kind === 'line' ? lineParts(props, w, h) : figureParts(props, w, h, kind === 'frame', gap));
// Sa balise, avec les couleurs que ses réglages disent ; le fond, la bordure d'une forme sont ceux que l'apparence réglée pose
// sur sa boîte (applyLook, elements.js), et la feuille de style dit les autres. bare : on voit au travers, et un relief prend
// alors le ton de ce qui est derrière.
function artOf(kind, props, attrs = {}) {
  const bare = kind === 'line' || props.hollow === true || (kind === 'frame' && !colorOf(props.fill) && !colorOf(props.fade));
  const art = s('svg', { class: 'fd-art' + (bare ? ' fd-bare' : '') + (props.shadow === true ? ' fd-cast' : ''), 'aria-hidden': 'true', ...attrs });
  if (kind === 'line' && colorOf(props.color)) {
    art.style.setProperty('--fd-line', colorOf(props.color));
    art.style.setProperty('--fd-tone', colorOf(props.color));
  }
  if (kind !== 'line' && colorOf(props.fade)) art.style.setProperty('--fd-fade', colorOf(props.fade));
  return art;
}

// Ce dessin à la taille de sa boîte, refait quand elle change. title : la balise du titre d'un cadre, dont il suit la largeur.
export function decorArt(kind, props, title = null) {
  const art = artOf(kind, props);
  let drawn = '';
  const draw = () => {
    const [w, tall] = [art.clientWidth, art.clientHeight];
    const gap = title?.offsetWidth ? [title.offsetLeft, title.offsetLeft + title.offsetWidth] : null;
    if (!w || !tall || drawn === `${w} ${tall} ${gap}`) return;
    drawn = `${w} ${tall} ${gap}`;
    art.replaceChildren(...partsOf(kind, props, w, tall, gap));
  };
  if (typeof ResizeObserver === 'function') {
    const seen = new ResizeObserver(draw);
    seen.observe(art);
    if (title) seen.observe(title);
  }
  return art;
}
// Le même, en petit, à une taille donnée : le signe d'une ligne de la palette, d'un choix de la fiche.
export function decorSign(kind, props, w, h) {
  const art = artOf(kind, props, { width: w, height: h, viewBox: `0 0 ${w} ${h}` });
  art.append(...partsOf(kind, props, w, h));
  return art;
}

// Le corps d'un trait, d'une forme ; celui d'un cadre a son titre à cheval sur le bord du haut.
export function decorBody(kind, props) {
  const title = kind === 'frame' && props.text ? h('span', { class: 'fd-title' }, props.text) : null;
  return h('div', { class: `fd fd-${kind}` + (kind === 'frame' ? ' fd-drawn' : '') }, decorArt(kind, props, title), title);
}
