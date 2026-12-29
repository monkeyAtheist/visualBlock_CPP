// La feuille d'une face-avant : ses éléments, leur place, leurs valeurs pendant que le programme tourne.
//
// Ce module est ce que l'éditeur (face.js) et la page d'un programme à IHM (ihm.js, 0.61) ont en commun : la même feuille,
// dessinée et tenue à jour par le même code. Il ne connaît ni l'éditeur ni le programme : ce qu'il lui faut du VI lui est
// donné (ses variables, ses éléments posés, les types du projet), et ce qui change d'une face-avant à l'autre aussi (où
// envoyer un réglage, quelle feuille est montrée).
//
// « live » : ce qu'une face-avant retient pendant qu'elle vit — dans l'éditeur, le document du VI lui-même ; dans la
// page d'un programme, un objet fait par newLive(). Ses champs : faceNow (commande -> valeur réglée), faceSeen
// (indicateur -> valeur lue), faceFresh (indicateurs écrits par cette exécution), faceLatched (boutons armés), faceMine
// (commande réglée -> version de l'état du programme qui la connaît ; Infinity : pas encore), faceSeq (commande -> rang de
// son dernier réglage envoyé), faceLate (commande -> dernier état écarté en attendant la réponse à son réglage),
// faceTrails (indicateur -> sa trace), faceTraced (indicateur -> longueur de sa trace), faceViews (élément -> ce que son
// graphe garde d'un dessin au suivant), faceProps (élément -> les réglages que le diagramme lui a écrits, format 47).

import { h, snap } from './util.js';
import { createElement, onPanel, styleOf, defaultSize, clusterDefault } from './elements.js';
import { plotStyles, newTrail, feedTrail, trailSeries } from './plot.js';
import { splitType, isEnum, enumValues, isCluster, isDict, isFloatBase, defaultValue, isImage, isSound, isIntBase, makeType } from './types.js';

export const GRID = 10;
export const LEFT = 40;       // la colonne des commandes
export const RIGHT = 340;     // celle des indicateurs
export const TOP = 30;
export const GAP = 18;

export function newLive() {
  return {
    faceNow: new Map(), faceSeen: new Map(), faceFresh: new Set(), faceLatched: new Set(), faceMine: new Map(), faceSeq: new Map(), faceLate: new Map(),
    faceTrails: new Map(), faceTraced: {}, faceViews: new Map(), faceProps: new Map(),
  };
}

// ------------------------------------------------------------------------------------------------------------------
// Types et valeurs
// ------------------------------------------------------------------------------------------------------------------

export const isScalarCluster = (type) => isCluster(type) && splitType(type).rank === 0 && !isDict(type);

// Une valeur de la feuille telle que le programme l'attend.
export function toWire(type, value, fields) {
  const { base, rank, item } = splitType(type);
  if (isDict(type)) {
    const out = {};
    for (const [k, v] of Object.entries(value && typeof value === 'object' ? value : {})) out[k] = toWire(item, v, fields);
    return out;
  }
  if (rank > 0) return (Array.isArray(value) ? value : []).map((x) => toWire(makeType(base, rank - 1), x, fields));
  if (base === 'mat') return (Array.isArray(value) ? value : []).map((row) => (Array.isArray(row) ? row : []).map((x) => toWire('f64', x)));
  if (isEnum(type)) {
    const values = enumValues(type) || [];
    return (values.find((x) => x.id === value) || values[0])?.value ?? 0;
  }
  if (isCluster(type)) {
    const out = {};
    const now = value && typeof value === 'object' ? value : {};
    for (const f of fields(base)) {
      if (!onPanel(f.type) || isImage(f.type) || isSound(f.type)) continue;
      out[f.id] = toWire(f.type, f.id in now ? now[f.id] : (isScalarCluster(f.type) ? clusterDefault(f.type, fields) : f.default ?? defaultValue(f.type)), fields);
    }
    return out;
  }
  if (isFloatBase(base)) {
    const n = Number(value);
    return Number.isNaN(n) ? 'NaN' : n === Infinity ? 'Infinity' : n === -Infinity ? '-Infinity' : n;
  }
  if (base === 'c64') return (Array.isArray(value) ? value : [value, 0]).slice(0, 2).map((x) => toWire('f64', x));
  if (base === 'bool') return !!value;
  if (base === 'string') return value && typeof value === 'object' ? value : String(value ?? '');
  if (isIntBase(base)) return typeof value === 'string' && /^-?\d+$/.test(value) ? value : Math.round(Number(value) || 0);
  return value ?? null;
}

// Une valeur lue du programme telle que la feuille la garde.
export function fromWire(type, wire, fields) {
  const { base, rank, item } = splitType(type);
  if (isDict(type)) {
    const out = {};
    for (const [k, v] of Object.entries(wire && typeof wire === 'object' ? wire : {})) out[k] = fromWire(item, v, fields);
    return out;
  }
  if (rank > 0) return (Array.isArray(wire) ? wire : []).map((x) => fromWire(makeType(base, rank - 1), x, fields));
  if (base === 'mat') return (Array.isArray(wire) ? wire : []).map((row) => (Array.isArray(row) ? row : []).map((x) => fromWire('f64', x)));
  if (isEnum(type)) return (enumValues(type) || []).find((x) => x.value === wire)?.id ?? null;
  if (isCluster(type)) {
    const out = {};
    for (const f of fields(base)) {
      if (wire && typeof wire === 'object' && f.id in wire) out[f.id] = fromWire(f.type, wire[f.id], fields);
    }
    return out;
  }
  if (isFloatBase(base)) return wire === 'NaN' ? NaN : wire === 'Infinity' ? Infinity : wire === '-Infinity' ? -Infinity : Number(wire);
  if (base === 'c64') return (Array.isArray(wire) ? wire : [wire, 0]).map((x) => fromWire('f64', x));
  return wire;
}

// La valeur de départ d'une variable sur la face-avant : sa valeur initiale.
export function initialOf(v, type, fields) {
  if (isScalarCluster(type)) return clusterDefault(type, fields);
  return v.default ?? defaultValue(type);
}

// La valeur du moment d'un élément : celle qu'on a réglée ou lue, sinon sa valeur initiale.
export function currentOf(live, it, fields) {
  const store = it.control ? live.faceNow : live.faceSeen;
  return store.has(it.v.id) ? store.get(it.v.id) : initialOf(it.v, it.type, fields);
}

// ------------------------------------------------------------------------------------------------------------------
// Les éléments d'une face-avant
// ------------------------------------------------------------------------------------------------------------------

// La clé d'un élément posé : « v:<variable> », « g:<variable globale> », « d:<décor> » (comme panelKey, dans doc.js).
export const itemKey = (item) => (item.var ? 'v:' + item.var : item.global ? 'g:' + item.global : 'd:' + item.id);

// Les éléments d'un VI : ceux de ses entrées et de ses sorties, ceux des variables locales et des variables globales du
// projet qu'on y a posées, et ses décors.
// variables : celles du VI ; panel : ses éléments posés ou réglés ; typeOf(v) : le type d'une variable, tel que l'analyse
// l'a résolu ; fields(nom) : les champs d'un cluster du projet ; globals : les variables globales du projet.
// Chacun : { key, v, type, control, item (ce qui en est enregistré, ou null), style, props, hidden }. Celui d'une globale
// porte la globale dans « v », avec « scope: 'global' ».
export function sheetItems(variables, panel, typeOf, fields, globals = []) {
  const list = [];
  for (const v of variables) {
    const type = typeOf(v);
    const item = panel.find((it) => itemKey(it) === 'v:' + v.id) || null;
    if (v.scope === 'local' && !item) continue;
    if (!onPanel(type)) continue;
    const control = v.scope === 'local' ? item.role === 'control' : v.scope !== 'out';
    list.push({ key: 'v:' + v.id, v, type, control, item, style: styleOf(type, control, item?.style, fields), props: item || {}, hidden: !!item?.hidden });
  }
  // Une globale n'y vient que si on l'y pose : en commande ou en indicateur, une constante toujours en indicateur. Comme le
  // cœur, la feuille ignore celle qui n'existe plus, et celle dont l'identifiant est aussi celui d'une variable du VI.
  for (const item of panel) {
    if (item.var || !item.global) continue;
    const g = globals.find((x) => x.id === item.global);
    if (!g || variables.some((v) => v.id === g.id)) continue;
    const v = { ...g, scope: 'global' };
    const type = typeOf(v);
    if (!onPanel(type)) continue;
    const control = item.role === 'control' && !g.const;
    list.push({ key: 'g:' + g.id, v, type, control, item, style: styleOf(type, control, item.style, fields), props: item, hidden: !!item.hidden });
  }
  for (const item of panel) {
    if (!item.var && !item.global) list.push({ key: itemKey(item), decor: item.kind, item, props: item });
  }
  return list;
}

// --- Graphes (0.60) ---

// La longueur de l'historique d'un graphe déroulant : celle qu'on lui a réglée, 1 024 points d'office.
export const historyOf = (it) => Math.min(65536, Math.max(16, Math.round(Number(it.props.history)) || 1024));

// Les indicateurs qu'un graphe peut tracer avec le sien : ceux de la face-avant qui se tracent de la même façon.
export const moreChoices = (it, items, fields) => items.filter((o) => !o.decor && !o.control && o.v.id !== it.v.id && plotStyles(o.type, fields).includes(it.style));

// Ceux qu'il trace (« more », dans cet ordre).
export function moreOf(it, items, fields) {
  const choices = moreChoices(it, items, fields);
  return (Array.isArray(it.props.more) ? it.props.more : []).map((id) => choices.find((o) => o.v.id === id)).filter(Boolean);
}

// Les courbes d'un graphe déroulant : sa trace, et celles des indicateurs tracés avec lui.
export function trailsOf(live, it, items, fields) {
  const mode = it.props.xMode === 'time' ? 'time' : 'index';
  return [it, ...moreOf(it, items, fields)].map((o) => trailSeries(live.faceTrails.get(o.v.id), o.props.label || o.v.name, mode, historyOf(it)));
}

// Les indicateurs dont le programme garde chaque écriture, et combien : { identifiant : longueur }.
export function tracedOf(items, fields) {
  const traced = {};
  for (const it of items) {
    if (it.decor || it.control || it.hidden || it.style !== 'chart') continue;
    for (const o of [it, ...moreOf(it, items, fields)]) traced[o.v.id] = Math.max(traced[o.v.id] || 0, historyOf(it));
  }
  return traced;
}

// Ce que le graphe d'un élément garde d'un dessin au suivant.
export function viewOf(live, key) {
  if (!live.faceViews.has(key)) live.faceViews.set(key, {});
  return live.faceViews.get(key);
}

// ------------------------------------------------------------------------------------------------------------------
// La feuille
// ------------------------------------------------------------------------------------------------------------------

export const rectOf = (box) => ({ x: box.offsetLeft, y: box.offsetTop, w: box.offsetWidth, h: box.offsetHeight });

// --- Les réglages que le diagramme écrit (format 47 des VI) ---
//
// Le nœud « Propriétés » lit et écrit, pendant que le programme tourne, les réglages de la fiche d'un élément : son
// libellé, ses bornes, sa couleur, sa place. Une propriété voyage avec l'état du programme, parmi ses valeurs, sous le
// nom « <variable>.<réglage> » — elle vise l'élément qui montre cette variable — ou « #<décor>.<réglage> ». Elle vaut le
// réglage, ou null quand le diagramme l'a retiré : l'élément reprend alors son réglage d'office. La feuille garde ce que
// le diagramme a écrit (live.faceProps : clé de l'élément -> { réglage : valeur, ou null }), le pose par-dessus les
// réglages de la fiche, et rhabille l'élément par le chemin de sa naissance. Rien n'en est enregistré.

// Ce que le programme dit d'un réglage, tel que la feuille le garde : sa valeur, ou null pour un réglage absent — le
// texte vide en est un, et des octets qui ne sont pas un texte ne règlent rien.
export const propValue = (wire) => (typeof wire === 'boolean' || (typeof wire === 'number' && Number.isFinite(wire)) || (typeof wire === 'string' && wire !== '') ? wire : null);

// Ce que le nom d'une propriété désigne : { variable, key } pour « v2.max », { element, key } pour « #d1.text ». Rien si
// ce n'en est pas un.
export function propName(id) {
  const dot = typeof id === 'string' ? id.lastIndexOf('.') : -1;
  if (dot < 1 || dot === id.length - 1) return null;
  const key = id.slice(dot + 1);
  if (id[0] !== '#') return { variable: id.slice(0, dot), key };
  return dot > 1 ? { element: id.slice(1, dot), key } : null;
}

// Des réglages, ceux que le diagramme a écrits (written : { réglage : valeur, ou null s'il l'a retiré }) posés
// par-dessus ceux de la fiche.
export function withProps(props, written) {
  const out = { ...props };
  for (const [key, value] of Object.entries(written)) {
    if (value === null) delete out[key];
    else out[key] = value;
  }
  return out;
}

// L'élément tel que l'exécution le montre : celui de la fiche, sous les réglages que le diagramme lui a écrits.
export function liveItem(live, it) {
  const written = live.faceProps?.get(it.key);
  if (!written) return it;
  const props = withProps(it.props, written);
  return { ...it, item: props, props, written };
}

// Ce qui prend le clavier dans le corps d'un élément, dans l'ordre.
const focusStops = (node) => [...node.querySelectorAll('input, select, textarea, button, [tabindex]')];

// Avant de refaire ou de retirer le corps d'un élément : ce qu'on y tenait est relâché, et ce qui y avait le clavier le
// perd — une saisie en cours est validée, comme chaque fois qu'un champ perd le clavier. Rend le rang, parmi ce qui y
// prend le clavier, de ce qui l'avait ; −1 si rien ne l'avait.
export function settle(node) {
  for (const button of node.querySelectorAll('button')) button.dispatchEvent(new Event('pointercancel'));
  const focused = node.contains(document.activeElement) ? focusStops(node).indexOf(document.activeElement) : -1;
  if (node.contains(document.activeElement)) document.activeElement.blur();
  return focused;
}

// Rend le clavier à ce qui, dans un corps refait, est à la place de ce qui l'avait (settle).
export function refocus(node, rank) {
  if (rank >= 0) focusStops(node)[rank]?.focus({ preventScroll: true });
}

// Le corps d'un élément — celui d'un décor, ou un élément de face-avant — et de quoi le régler (handle ; rien pour un
// décor). list : les éléments de la feuille, tels qu'elle les montre.
function bodyOf(it, list, o) {
  if (it.decor) {
    // Un texte sans rien garde de quoi le voir et le saisir ; celui que le diagramme a écrit se montre tel quel, même vide.
    const text = it.item.text || (it.decor === 'frame' || (it.written && 'text' in it.written) ? '' : 'Texte');
    return { node: h('div', { class: 'fd fd-' + it.decor }, it.decor === 'frame' ? h('span', { class: 'fd-title' }, text) : text), handle: null };
  }
  const base = it.v.base && !it.props.base ? { ...it.props, base: it.v.base } : it.props;
  const handle = createElement({ type: it.type, control: it.control, style: it.style, props: base, name: it.v.name, path: o.pathOf?.(it) || null, global: it.v.scope === 'global' }, {
    fields: o.fields,
    onInput: (message) => o.onInput(it, message),
    browse: o.browse ? (value) => o.browse(it, value) : null,
    more: () => moreOf(it, list, o.fields).map((x) => ({ name: x.props.label || x.v.name, type: x.type, value: currentOf(o.live, x, o.fields) })),
    trails: () => trailsOf(o.live, it, list, o.fields),
    view: viewOf(o.live, it.key),
  });
  handle.set(currentOf(o.live, it, o.fields), !it.control && !o.live.faceFresh.has(it.v.id) && !o.idle);
  return { node: handle.root, handle };
}

// Un graphe suit sa variable et celles qu'il trace avec elle.
const sourcesOf = (it, handle, list, o) => (handle?.graph ? [it.v.id, ...moreOf(it, list, o.fields).map((x) => x.v.id)] : null);

// Donne à la boîte d'un élément sa taille : celle de ses réglages, sinon sa taille d'office, qu'elle rend.
function sizeBox(box, it) {
  const size = it.decor ? { w: it.decor === 'frame' ? 240 : 0, h: it.decor === 'frame' ? 160 : 0 } : defaultSize(it.type, it.control, it.style, it.props);
  const w = it.item?.w > 0 ? it.item.w : size.w;
  const tall = it.item?.h > 0 ? it.item.h : size.h;
  box.style.width = w ? w + 'px' : '';
  box.style.height = tall ? tall + 'px' : '';
  box.classList.toggle('sized', !!tall);
  return size;
}

// Et sa place, pour ce que ses réglages en disent.
function placeBox(box, it) {
  if (Number.isFinite(it.item?.x)) box.style.left = it.item.x + 'px';
  if (Number.isFinite(it.item?.y)) box.style.top = it.item.y + 'px';
}

// Rhabille un élément déjà dessiné, d'après d'autres réglages — ceux que le diagramme vient de lui écrire : son corps
// est refait par le chemin de sa naissance, et sa boîte, qui reste, reprend sa taille, et sa place si elle est réglée.
// Ce qui tient à la boîte — ses poignées, le choix qu'on en a fait, sa place d'office — n'en sait rien.
function redress(e, it, list, o) {
  const at = list.indexOf(e.it);
  if (at >= 0) list[at] = it;
  const old = e.box.firstElementChild;
  const focused = old ? settle(old) : -1;
  const { node, handle } = bodyOf(it, list, o);
  if (old) old.replaceWith(node);
  else e.box.prepend(node);
  sizeBox(e.box, it);
  placeBox(e.box, it);
  e.it = it;
  e.handle = handle;
  e.sources = sourcesOf(it, handle, list, o);
  refocus(node, focused);
}

// Dessine les éléments sur la feuille, et les place. o : { live, fields, editing (leurs poignées), idle (rien ne tourne :
// un indicateur n'est pas estompé), onInput(it, message) (une commande vient d'être réglée) } ; et, dans l'éditeur
// seulement, pathOf(it) (ce qu'une commande attend d'un chemin du disque, ou rien) et browse(it, valeur) (le faire choisir).
// Une feuille qu'on dispose montre les réglages de la fiche ; sinon, par-dessus, ceux que le diagramme a écrits.
// Rend la table des éléments dessinés : clé -> { handle, it, box, sources, redress(élément) (le rhabille) }.
export function fillSheet(sheet, items, o) {
  const els = new Map();
  sheet.replaceChildren();
  const list = o.editing ? [...items] : items.map((it) => liveItem(o.live, it));
  const autos = { true: [], false: [] };
  for (const it of list) {
    if (it.hidden) continue;
    const { node, handle } = bodyOf(it, list, o);
    const box = h('div', { class: 'face-item' + (it.decor ? ' decor decor-' + it.decor : ''), dataset: { key: it.key } }, node);
    const size = sizeBox(box, it);
    if (o.editing) {
      box.append(h('span', { class: 'face-grip', dataset: { grip: 'e' }, title: 'Faire glisser pour changer la largeur' }));
      if (size.h || it.decor === 'frame') box.append(h('span', { class: 'face-grip corner', dataset: { grip: 'se' }, title: 'Faire glisser pour changer la taille' }));
    }
    sheet.append(box);
    const e = { handle, it, box, sources: sourcesOf(it, handle, list, o) };
    e.redress = (next) => redress(e, next, list, o);
    els.set(it.key, e);
    const placed = it.item && Number.isFinite(it.item.x) && Number.isFinite(it.item.y);
    if (placed) placeBox(box, it);
    else autos[String(!!it.control)].push(box);
  }
  // Les éléments sans place : en colonne, les commandes à gauche et les indicateurs à droite, sous ceux qui y sont déjà.
  const taken = [...els.values()].filter((e) => e.box.style.left).map((e) => rectOf(e.box));
  for (const control of [true, false]) {
    let y = TOP;
    const x = control ? LEFT : RIGHT;
    for (const box of autos[String(control)]) {
      box.style.left = x + 'px';
      const height = box.offsetHeight;
      const width = box.offsetWidth;
      const free = (top) => !taken.some((r) => x < r.x + r.w && x + width > r.x && top < r.y + r.h + 4 && top + height + 4 > r.y);
      while (!free(y)) y += GRID;
      box.style.top = y + 'px';
      box.classList.add('auto');
      taken.push({ x, y, w: width, h: height });
      y = snap(y + height + GAP, GRID);
    }
  }
  // Un élément sans place à qui le diagramme n'en a écrit qu'une moitié la prend, et garde l'autre d'office.
  for (const e of els.values()) {
    if (e.box.classList.contains('auto')) placeBox(e.box, e.it);
  }
  // La feuille couvre ses éléments, et un peu plus.
  const reach = extentOf(els);
  sheet.style.minWidth = `max(100%, ${reach.right + 80}px)`;
  sheet.style.minHeight = `max(100%, ${reach.bottom + 80}px)`;
  return els;
}

// Ce que les éléments dessinés occupent de la feuille : { left, top, right, bottom } ; des zéros s'il n'y en a pas.
export function extentOf(els) {
  let left = Infinity;
  let top = Infinity;
  let right = 0;
  let bottom = 0;
  for (const e of els.values()) {
    const r = rectOf(e.box);
    left = Math.min(left, r.x);
    top = Math.min(top, r.y);
    right = Math.max(right, r.x + r.w);
    bottom = Math.max(bottom, r.y + r.h);
  }
  return { left: Number.isFinite(left) ? left : 0, top: Number.isFinite(top) ? top : 0, right, bottom };
}

// ------------------------------------------------------------------------------------------------------------------
// Pendant que le programme tourne
// ------------------------------------------------------------------------------------------------------------------
//
// ctx : ce qui dépend de qui montre la feuille — { fields, post(demande) (envoie un réglage au programme, et rend une
// promesse de sa réponse : { ok, version, error, idle }), els() (la table des éléments si cette feuille est montrée, sinon
// null), items() (les éléments du VI) } ; et, pour les réglages que le diagramme écrit, editing() (on dispose la feuille :
// elle garde les réglages de la fiche) et dressed(clés) (le diagramme vient d'écrire un réglage à ces éléments : ceux
// qui sont montrés sont rhabillés), si qui la montre en a.

// Une commande vient d'être réglée sur la feuille. Tant que le programme n'a pas dit avoir pris ce réglage, ce qu'il rend
// de cette commande est plus ancien que lui : la feuille garde le sien (applyState).
export function noteInput(live, it, message) {
  const id = it.v.id;
  if ('value' in message) {
    live.faceNow.set(id, message.value);
    if (message.latch) live.faceLatched.add(id);
    else live.faceLatched.delete(id);
  }
  live.faceMine.set(id, Infinity);
}

// Envoie un réglage au programme qui tourne ; sa réponse dit depuis quelle version de son état il le connaît.
export function sendInput(live, it, message, ctx) {
  const id = it.v.id;
  const turn = (live.faceSeq.get(id) || 0) + 1;
  live.faceSeq.set(id, turn);
  const wire = 'value' in message ? { id, value: toWire(it.type, message.value, ctx.fields), latch: !!message.latch, held: !!message.held } : { id, release: true };
  ctx.post(wire).then((res) => {
    // Seule la réponse au dernier réglage compte : un plus ancien est déjà recouvert.
    if (live.faceSeq.get(id) === turn && res.ok && Number.isFinite(res.version)) {
      live.faceMine.set(id, res.version);
      // Un état qui connaissait déjà ce réglage est arrivé avant cette réponse (un bouton armé, lu aussitôt) : il vaut.
      const late = live.faceLate.get(id);
      live.faceLate.delete(id);
      if (late && late.version >= res.version) applyState(live, { [id]: late.wire }, late.version, null, ctx);
    }
    const e = ctx.els()?.get(it.key);
    if (!e) return;
    e.box.classList.toggle('refused', !res.ok && !res.idle);
    e.box.title = !res.ok && !res.idle ? res.error || '' : '';
  }).catch(() => { /* le programme vient de finir : la valeur servira à la prochaine exécution */ });
}

// Les réglages que le programme n'a pas encore reçus : faits avant qu'il réponde, ils lui partent quand il répond.
export function flushInputs(live, ctx) {
  const byId = new Map(ctx.items().filter((it) => !it.decor && it.control).map((it) => [it.v.id, it]));
  for (const [id, version] of live.faceMine) {
    const it = byId.get(id);
    if (version !== Infinity || !it || !live.faceNow.has(id)) continue;
    sendInput(live, it, { value: live.faceNow.get(id), latch: live.faceLatched.has(id) }, ctx);
  }
}

// Ce que l'état du programme (à sa version) dit de la face-avant. Une commande réglée depuis garde la valeur de la feuille.
// trails : ce qu'il a gardé des écritures des indicateurs tracés depuis son état précédent. Rend les variables qui ont changé.
export function applyState(live, values, version, trails, ctx) {
  const items = ctx.items();
  const byId = new Map(items.filter((it) => !it.decor).map((it) => [it.v.id, it]));
  const shown = ctx.els();
  const changed = new Set();
  const dressed = new Set();
  for (const [id, wire] of Object.entries(values)) {
    const it = byId.get(id);
    if (!it) {
      // Ce qui n'est pas une variable de la face-avant : peut-être le réglage d'un élément, que le diagramme vient d'écrire.
      const key = noteProp(live, id, wire, items, ctx);
      if (key) dressed.add(key);
      continue;
    }
    if (it.control && live.faceMine.has(id) && !(version >= live.faceMine.get(id))) {
      live.faceLate.set(id, { version, wire });   // peut-être plus récent que le réglage, dont la réponse n'est pas encore là
      continue;
    }
    const value = fromWire(it.type, wire, ctx.fields);
    if (it.control) {
      live.faceNow.set(id, value);
      if (it.type === 'bool' && !value) live.faceLatched.delete(id);   // un bouton armé, lu, revient à faux
    } else {
      live.faceSeen.set(id, value);
      live.faceFresh.add(id);
    }
    changed.add(id);
    const e = shown ? shown.get(it.key) : null;
    if (e?.handle && !e.sources) e.handle.set(value, false);
  }
  if (dressed.size) ctx.dressed?.([...dressed]);
  for (const [id, part] of Object.entries(trails && typeof trails === 'object' ? trails : {})) {
    if (!part || !Array.isArray(part.p)) continue;
    if (!live.faceTrails.has(id)) live.faceTrails.set(id, newTrail());
    if (feedTrail(live.faceTrails.get(id), Number(part.at) || 0, part.p, live.faceTraced[id] || 1024)) changed.add(id);
  }
  // Un graphe se redessine quand sa variable, ou l'une de celles qu'il trace avec elle, a changé.
  if (!shown || !changed.size) return changed;
  for (const e of shown.values()) {
    if (e.sources && e.sources.some((id) => changed.has(id))) e.handle.set(currentOf(live, e.it, ctx.fields), false);
  }
  return changed;
}

// Le programme dit ce que vaut une propriété (« v2.max », « #d1.text ») : la feuille le garde, et l'élément visé est
// rhabillé s'il est montré. Rend la clé de cet élément ; rien si ce n'est pas le réglage d'un élément de cette
// face-avant, s'il n'a pas changé, ou si on dispose la feuille.
function noteProp(live, id, wire, items, ctx) {
  const name = propName(id);
  if (!name || !live.faceProps) return '';
  const it = items.find((x) => (name.element ? x.decor && x.item.id === name.element : !x.decor && x.v.id === name.variable));
  if (!it) return '';
  const value = propValue(wire);
  if (!live.faceProps.has(it.key)) live.faceProps.set(it.key, {});
  const written = live.faceProps.get(it.key);
  if (name.key in written && written[name.key] === value) return '';
  written[name.key] = value;
  if (ctx.editing?.()) return '';
  ctx.els()?.get(it.key)?.redress(liveItem(live, it));
  return it.key;
}
