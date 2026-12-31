// debugsheet.js — ce que le débogage montre sur la feuille d'un diagramme : les points d'arrêt, les sondes et leur valeur, le
// bloc où le programme attend, et la bulle qui dit ce que porte le fil survolé. L'état du programme est dans debug.js, ce que
// dit une valeur dans debugvalue.js. La feuille elle-même (diagram.js) n'en sait que deux choses : elle appelle « drawn »
// quand elle s'est dessinée, et prend ici les entrées de ses menus.

import { h, s, clamp, textWidth } from './util.js';
import { on, projectTypes } from './store.js';
import { typeLabel, typeClass, splitType } from './types.js';
import { taskName } from './structures.js';
import { toast } from './dialogs.js';
import {
  marksOf, breakAt, probeAt, toggleBreaks, toggleProbe, muteBreak, dropBreak, wireKey, wiresNamed, debugged, underway, moving, callOf, valueOf, staleNote,
} from './debug.js';
import { valueLine, valueRows, valueSize, hasParts } from './debugvalue.js';

let view = null;
let layer = null;     // devant le diagramme, sous ce qu'on y tire
let tip = null;

export function initDebugSheet(diagramView) {
  view = diagramView;
  layer = s('g', { class: 'dbg-layer' });
  view.gDiagram.after(layer);
  view.drawn = draw;
  tip = h('div', { class: 'dbg-tip', role: 'tooltip', hidden: true });
  view.wrap.append(tip);
  on('debug', draw);
  on('debug-place', bring);
  view.svg.addEventListener('pointermove', follow);
  for (const name of ['pointerleave', 'pointerdown', 'wheel', 'contextmenu']) view.svg.addEventListener(name, hideTip, { passive: true });
  document.addEventListener('keydown', hideTip, true);
}

// Les champs d'un cluster du projet, pour écrire une valeur.
export const fieldsIn = (project) => (name) => projectTypes(project).find((t) => t.name === name)?.fields || null;

// Le nom de ce que porte un fil, au plus court : « tension » pour une variable, « v suivant (Pas RC) » pour une sortie.
export function wireName(id) {
  const info = view.wireInfo(id);
  if (!info) return 'fil';
  return (info.data || info.from).replace(/^la variable « (.+) »$/, '$1').replace(/^« (.+) » \((.+)\)$/, '$1 ($2)')
    .replace(/, (à partir de 0|reportée d'un tour à l'autre)$/, '').replace(/^(la|le|les) /, '');
}

// Où l'on peut s'arrêter : partout où il y a du code. Une constante, un commentaire n'en ont pas.
function canStop(node) {
  return !!node && !['const', 'macro', 'comment', 'unknown'].includes(view.measure(node).kind);
}

// Le titre d'un bloc du VI affiché ; d'une tâche qui a un nom, comme la feuille l'écrit : « Tâche Acquisition ».
export const blockTitle = (doc, id) => [view.titleOf(doc.node(id)), taskName(doc.node(id))].filter(Boolean).join(' ');

// Ce que nomme un repère, pour le retrouver dans la liste quand son VI n'est pas ouvert.
const nodeMark = (doc, id) => ({ vi: doc.name, node: id, label: blockTitle(doc, id) });
const wireMark = (doc, id) => ({ vi: doc.name, wire: wireKey(doc, id), label: wireName(id) });

// --- Les menus, le clavier -----------------------------------------------------------------------

export function nodeItems(doc) {
  const ids = [...doc.sel.nodes].filter((id) => canStop(doc.node(id)));
  if (!ids.length) return [];
  return ['-', ...breakItems(doc, ids.map((id) => nodeMark(doc, id)))];
}

export function wireItems(doc, id) {
  const mark = wireMark(doc, id);
  const many = doc.sel.wires.size > 1;
  return ['-',
    many ? null : { label: probeAt(doc.project, mark) ? 'Retirer la sonde' : 'Poser une sonde', key: 'c-probe', action: () => toggleProbe(doc.project, mark) },
    ...breakItems(doc, many ? unique([...doc.sel.wires].map((one) => wireMark(doc, one))) : [mark])];
}

const unique = (list) => list.filter((m, k) => list.findIndex((other) => other.wire === m.wire && other.node === m.node) === k);

function breakItems(doc, list) {
  const known = list.map((mark) => breakAt(doc.project, mark));
  const all = known.every(Boolean);
  const one = list.length === 1 ? known[0] : null;
  return [
    {
      label: all && !known.some((b) => b.off) ? 'Retirer le point d\'arrêt' : all ? 'Réactiver le point d\'arrêt' : 'Poser un point d\'arrêt',
      hint: 'F9', key: 'c-break', action: () => toggleBreaks(doc.project, list),
    },
    one?.off ? { label: 'Retirer le point d\'arrêt', key: 'c-drop', action: () => dropBreak(doc.project, one) }
      : one ? { label: 'Désactiver le point d\'arrêt', key: 'c-mute', action: () => muteBreak(doc.project, one, true) } : null,
  ];
}

// F9 : ce qui est choisi sur la feuille prend un point d'arrêt, ou le perd.
export function breakSelection(doc) {
  const list = unique([
    ...[...doc.sel.nodes].filter((id) => canStop(doc.node(id))).map((id) => nodeMark(doc, id)),
    ...(doc.sel.nodes.size ? [] : [...doc.sel.wires].map((id) => wireMark(doc, id))),
  ]);
  if (list.length) toggleBreaks(doc.project, list);
  else toast(doc.sel.nodes.size ? 'Une constante, un commentaire ne s\'exécutent pas : posez le point d\'arrêt sur le fil.' : 'Choisissez un bloc ou un fil, puis F9.');
}

export function probeSelection(doc) {
  const [id] = doc.sel.wires;
  if (id) toggleProbe(doc.project, wireMark(doc, id));
}

// --- Les repères sur la feuille --------------------------------------------------------------------

function draw() {
  layer.replaceChildren();
  const doc = view.doc;
  if (!doc) return;
  const { breaks, probes } = marksOf(doc.project);
  places(doc);
  for (const b of breaks) if (b.vi === doc.name) layer.append(...(b.node ? nodeDot(b) : wireDots(doc, b)));
  probes.forEach((p, k) => {
    if (p.vi === doc.name) layer.append(...probeTag(doc, p, k + 1));
  });
}

const dot = (x, y, off, sort) => s('circle', { class: 'dbg-break ' + sort + (off ? ' off' : ''), cx: x, cy: y, r: 5 });

// Sur un bloc, une structure : au coin du haut, à gauche. Rien s'il est dans un cadre qu'on ne voit pas.
function nodeDot(mark) {
  const o = view.pos.get(mark.node);
  return o ? [dot(o.x, o.y, mark.off, 'on-node')] : [];
}

// Le point d'un tracé, à d pixels de son départ.
function along(line, d) {
  for (let k = 0; k + 1 < line.pts.length; k++) {
    const [x1, y1] = line.pts[k];
    const [x2, y2] = line.pts[k + 1];
    const size = Math.abs(x2 - x1) + Math.abs(y2 - y1);
    if (d <= size && size) return { x: line.ox + x1 + ((x2 - x1) * d) / size, y: line.oy + y1 + ((y2 - y1) * d) / size };
    d -= size;
  }
  const [x, y] = line.pts[line.pts.length - 1];
  return { x: line.ox + x, y: line.oy + y };
}
const lengthOf = (line) => line.pts.reduce((sum, [x, y], k) => (k ? sum + Math.abs(x - line.pts[k - 1][0]) + Math.abs(y - line.pts[k - 1][1]) : 0), 0);
// Les tracés dessinés des fils qui portent ce nom.
const linesOf = (doc, key) => wiresNamed(doc, key).map((e) => view.lines.get(e.wire.id)).filter((line) => line?.pts?.length > 1);

// Sur un fil : près de son départ, là où tous ceux de la même broche se confondent.
function wireDots(doc, mark) {
  const seen = new Set();
  const out = [];
  for (const line of linesOf(doc, mark.wire)) {
    const { x, y } = along(line, Math.min(12, lengthOf(line) / 2));
    const at = Math.round(x) + ' ' + Math.round(y);
    if (!seen.has(at)) out.push(dot(x, y, mark.off, 'on-wire'));
    seen.add(at);
  }
  return out;
}

// Une sonde : son numéro et la valeur du fil, au-dessus du plus long de ses segments à plat.
function probeTag(doc, mark, rank) {
  let best = null;
  for (const line of linesOf(doc, mark.wire)) {
    line.pts.forEach(([x2, y2], k) => {
      const [x1, y1] = line.pts[k - 1] || [x2, y2];
      if (y1 === y2 && (!best || Math.abs(x2 - x1) > best.size)) best = { size: Math.abs(x2 - x1), x: line.ox + (x1 + x2) / 2, y: line.oy + y1 };
    });
    best ||= { size: 0, ...along(line, lengthOf(line) / 2) };
  }
  if (!best) return [];
  const got = probeGot(doc.project, mark);
  const text = got?.n && 'v' in got ? valueLine(wireType(doc, mark.wire), got.v, { fieldsOf: fieldsIn(doc.project), max: 26, digits: 6 }) : '';
  const num = String(rank);
  const nw = 7 + 6 * num.length;
  const w = nw + (text ? textWidth(text, 'dbg-val') + 10 : 0);
  const x = Math.round(best.x - w / 2);
  const y = Math.round(best.y - 27);
  return [s('g', { class: 'dbg-probe' + (staleNote(doc, mark.wire, got) ? ' stale' : ''), 'data-wire': mark.wire },
    s('path', { class: 'needle', d: `M${best.x} ${y + 16}V${best.y - 3}` }),
    s('circle', { class: 'tip', cx: best.x, cy: best.y, r: 3 }),
    text ? s('rect', { class: 'back', x, y, width: w, height: 16, rx: 3 }) : null,
    s('rect', { class: 'num', x, y, width: nw, height: 16, rx: 3 }),
    s('text', { class: 'dbg-num', x: x + nw / 2, y: y + 12, text: num }),
    text ? s('text', { class: 'dbg-val', x: x + nw + 5, y: y + 12, text }) : null)];
}

// Ce qu'une sonde a vu passer : { n, turn, v }, ou null.
export function probeGot(project, mark) {
  const run = debugged();
  if (!run || run.project !== project) return null;
  if (run.vis) return run.vis[mark.vi]?.[mark.wire] || null;
  return run.probes.find((p) => p.vi === mark.vi && p.wire === mark.wire)?.got || null;
}

// Le type que porte un fil du VI affiché ; d'un autre, on ne le sait pas : la valeur s'écrit d'après sa forme.
export function wireType(doc, key) {
  if (doc !== view.doc) return 'any';
  const [e] = wiresNamed(doc, key);
  return (e && view.wireInfo(e.wire.id)?.type) || 'any';
}

// --- Où le programme attend --------------------------------------------------------------------------

function places(doc) {
  const run = debugged();
  if (!run || run.project !== doc.project) return;
  // Le bloc d'où est partie une erreur que rien n'a rattrapée.
  if (run.error?.vi === doc.name && run.state === 'done') place(doc, run.error, 'failed');
  if (!run.at) return;
  // Les autres fils d'exécution qui sont dans ce VI, plus légers.
  for (const t of run.threads) {
    const last = t.calls[t.calls.length - 1];
    if (t.id !== run.at.thread && last?.vi === doc.name) place(doc, last, 'other');
  }
  const at = callOf(doc.project, doc.name);
  if (at) place(doc, at.call, at.top ? 'now' : 'caller');
}

function place(doc, { node, wire }, sort) {
  if (wire && sort === 'now') {
    for (const line of linesOf(doc, wire)) {
      layer.append(s('path', { class: 'dbg-now-wire', d: 'M' + line.pts.map(([x, y]) => `${line.ox + x} ${line.oy + y}`).join('L') }));
    }
  }
  const o = view.pos.get(node);
  const g = view.geo.get(node);
  if (!o || !g) return;
  // Le cadre passe au large de la légende d'une structure et de ses bornes, à cheval sur son bord ; la flèche se tient au coin
  // du haut, là où aucun fil n'arrive.
  const m = g.kind === 'structure' ? 11 : 4;
  layer.append(s('g', { class: 'dbg-at ' + sort, 'data-node': node },
    s('rect', { x: o.x - m, y: o.y - m, width: g.w + 2 * m, height: g.h + 2 * m, rx: 5 }),
    s('path', { d: `M${o.x - m - 17} ${o.y - 3}h6v-4l8 7l-8 7v-4h-6z` })));
}

// Le programme s'est arrêté là, ou l'on a choisi un appel, un repère dans les listes : le montrer, sans bouger la feuille
// s'il s'y voit déjà.
function bring({ doc, node, wire, select }) {
  if (view.doc !== doc) return;
  const at = wire ? wiresNamed(doc, wire)[0] : null;
  const id = doc.node(node) ? node : at?.wire.from[0];
  if (!id || !doc.node(id)) return;
  let changed = doc.reveal(id);
  // Un fil d'un cadre caché : le cadre qui le contient, pas seulement la structure d'où il part.
  const inside = at?.owner && [at.wire.to[0], at.wire.from[0]].find((end) => end !== at.owner.id);
  if (inside && doc.node(inside)) changed = doc.reveal(inside) || changed;
  if (select) view.select(wire ? [] : [id], wire ? wiresNamed(doc, wire).map((e) => e.wire.id) : []);
  if (changed || select) view.render();
  if (select) view.updateSelectionClasses();
  const o = view.pos.get(id);
  const g = view.geo.get(id);
  if (!o || !g) return;
  const r = view.svg.getBoundingClientRect();
  const v = doc.view;
  // Une structure plus grande que la fenêtre se montre par son coin, où est sa légende.
  const box = { x: v.x + o.x * v.k, y: v.y + o.y * v.k, w: Math.min(g.w * v.k, r.width / 2), h: Math.min(g.h * v.k, r.height / 2) };
  const margin = 28;
  const seen = box.x >= margin && box.y >= margin && box.x + box.w <= r.width - margin && box.y + box.h <= r.height - margin;
  if (seen) return;
  v.x += r.width / 2 - (box.x + box.w / 2);
  v.y += r.height / 2 - (box.y + box.h / 2);
  view.applyView();
}

// --- La bulle -------------------------------------------------------------------------------------

let hover = null;    // le fil sous le pointeur : { id, x, y, timer, shown }

function follow(e) {
  const id = e.buttons || view.drag || view.wiring || view.armed ? null : e.target.closest?.('.wire')?.dataset.id;
  if (!id) {
    hideTip();
    return;
  }
  if (hover?.id === id) {
    if (!hover.shown) Object.assign(hover, { x: e.clientX, y: e.clientY });
    return;
  }
  hideTip();
  hover = { id, x: e.clientX, y: e.clientY, shown: false };
  hover.timer = setTimeout(showTip, 300);
}

function hideTip() {
  if (!hover) return;
  clearTimeout(hover.timer);
  hover = null;
  tip.hidden = true;
}

// La valeur est relue tant que la souris reste sur le fil et que le programme part ou tourne : ouverte avant qu'il réponde, la
// bulle la prend dès qu'il en a une ; s'il s'arrête pendant une lecture, la suivante dit celle de l'arrêt.
async function showTip() {
  const mine = hover;
  const doc = view.doc;
  if (!mine || !doc?.wireEntry(mine.id)) return;
  const key = wireKey(doc, mine.id);
  const again = moving();
  const got = await valueOf(doc.project, doc.name, key).catch(() => null);
  if (hover !== mine || view.doc !== doc) return;
  fillTip(doc, mine.id, key, got);
  tip.hidden = false;
  placeTip(mine);           // sa taille a pu changer : la valeur y est venue
  mine.shown = true;
  clearTimeout(mine.timer);
  if (again) mine.timer = setTimeout(showTip, 250);
}

function placeTip({ x, y }) {
  const box = view.wrap.getBoundingClientRect();
  const left = clamp(x - box.left + 14, 4, Math.max(4, box.width - tip.offsetWidth - 4));
  const below = y - box.top + 18;
  tip.style.left = left + 'px';
  tip.style.top = (below + tip.offsetHeight > box.height - 4 ? Math.max(4, y - box.top - tip.offsetHeight - 14) : below) + 'px';
}

function fillTip(doc, id, key, got) {
  const type = view.wireInfo(id)?.type || 'unknown';
  const parts = [h('div', { class: 'dbg-tip-head' }, h('b', {}, wireName(id)), h('span', { class: typeClass(type).split(' ')[0] }, typeLabel(type)))];
  if (got?.n && 'v' in got) {
    parts.push(valueBox(type, got.v, { fieldsOf: fieldsIn(doc.project), limit: 12 }));
    parts.push(h('div', { class: 'dbg-tip-foot' }, [valueSize(type, got.v), staleNote(doc, key, got), passes(got.n)].filter(Boolean).join(' · ')));
  } else if (got) {
    parts.push(h('div', { class: 'dbg-tip-foot' }, underway() ? 'aucune valeur encore' : 'aucune valeur'));
  }
  tip.replaceChildren(...parts);
}

export const passes = (n) => (n > 1 ? `${String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '\u202f')} passages` : '1 passage');

// Une valeur, écrite dans une boîte : une ligne, ou ses parties l'une sous l'autre.
export function valueBox(type, v, { fieldsOf, limit = 12, max = 60 }) {
  if (!hasParts(type, v)) return h('div', { class: 'dbg-value' }, valueLine(type, v, { fieldsOf, max: 400 }));
  const { rows, more } = valueRows(type, v, { fieldsOf, limit, max });
  const named = rows.some((r) => r.name);
  return h('div', { class: 'dbg-value rows' + (named ? '' : ' text') },
    ...rows.flatMap((r) => [named ? h('span', { class: 'dbg-part', style: r.depth ? `padding-left:${r.depth * 12}px` : null }, r.name) : null, h('span', {}, r.text)]),
    more ? h('span', { class: 'dbg-more' }, splitType(type).rank || type === 'mat' ? `… ${more} de plus` : '…') : null);
}
