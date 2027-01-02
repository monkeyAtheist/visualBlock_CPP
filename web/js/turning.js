// turning.js — un élément tourné (« angle », decor.js) sur le canevas d'une IHM et sur la feuille d'une face-avant : ce qu'on en
// voit, d'après quoi on le choisit et on l'aligne ; sa poignée ronde, qu'on tire pour le tourner ; les autres, qu'on tire dans son
// sens à lui.
//
// Sa place et sa taille sont celles de sa boîte droite, qui tourne autour de son centre. Au bord de la fenêtre, cette boîte peut la
// dépasser quand ce qu'on voit y tient : c'est ce qu'on voit qu'un geste arrête au bord.

import { snap } from './util.js';
import { rectOf } from './sheet.js';
import { angleOf, inTurn, turnTo, boundsOf, cornerFor, stepAlong } from './decor.js';

// Ce qu'on voit d'un élément dont la boîte est en at, { x, y, w, h } : elle, ou le rectangle qui l'entoure s'il est tourné.
export const seenAt = (it, at) => boundsOf(at, angleOf(it));
// Le coin d'où compter sa place quand c'est ce qu'on en voit qu'on range ; from : celui d'où se compte sa boîte.
export function seenFrom(it, at, from) {
  const seen = seenAt(it, at);
  return { x: from.x + seen.x - at.x, y: from.y + seen.y - at.y };
}
// Jusqu'où sa boîte, de cette taille, va vers la gauche et vers le haut : ce qu'on en voit s'arrête au bord de ce qui le tient.
export function leastOf(it, { w, h }) {
  const seen = seenAt(it, { x: 0, y: 0, w, h });
  return { x: 0 - seen.x, y: 0 - seen.y };
}
// Une place, au pixel, qui n'en sort pas. e : l'élément dessiné, { it, box }.
export function withinEdges(e, x, y) {
  const least = e ? leastOf(e.it, rectOf(e.box)) : { x: 0, y: 0 };
  return { x: Math.max(least.x, Math.round(x)), y: Math.max(least.y, Math.round(y)) };
}

// Un pas de la souris qui tire un bord, vu de l'élément.
export const pullStep = (it, dx, dy) => stepAlong(dx, dy, angleOf(it));
// Une boîte tournée dont on vient de changer la taille a changé de centre : elle est remise où le coin qu'on ne tire pas n'a pas bougé à
// l'écran. was : sa boîte d'avant. Rend sa place ; rien, si elle est droite.
export function keepCorner(box, it, was) {
  const angle = angleOf(it);
  if (!angle) return {};
  const place = cornerFor(was, rectOf(box), angle);
  Object.assign(box.style, { left: place.x + 'px', top: place.y + 'px' });
  return place;
}

// Tourne une boîte avec la souris, autour de son centre. at : sa place sur la feuille ; from : d'où part la souris, comptée de même.
// Rend de quoi la suivre : (où elle est, au degré près ?) -> son angle ; sinon, de quinze en quinze degrés.
export function turnFrom(box, it, at, from) {
  const bearing = (p) => (Math.atan2(p.y - at.y - at.h / 2, p.x - at.x - at.w / 2) * 180) / Math.PI;
  const [first, start] = [angleOf(it), bearing(from)];
  return (to, fine) => {
    const angle = inTurn(snap(first + bearing(to) - start, fine ? 1 : 15));
    turnTo(box, angle);
    return angle;
  };
}
