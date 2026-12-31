// popups.js — les popups d'un diagramme, dans l'éditeur (après la 0.62) : la popup d'un bloc telle que le programme l'ouvrira, sans
// rien compiler.
//
// Un bloc du groupe « Popup » (famille IHM, resources/core.blocks.json) a des réglages et, de ses entrées, ce qu'on en écrit dans sa
// fiche (« edit », blockfields.js). popupOf en fait la demande que le programme fera à sa fenêtre — ce que PopupBox (fl_dialog.h) puis
// dialogJson et notify (panel_transport.cpp) en feront —, et dialogbox.js, le dessin des programmes, la montre par-dessus l'éditeur.
// Ce qui arrive par un fil n'est pas connu d'avance : la valeur d'une constante, si c'en est une, sinon un mot qui tient sa place.

import { h } from './util.js';
import { programBox, newNotices } from './dialogbox.js';
import { toast } from './dialogs.js';

const KINDS = {
  'popup.show': 'popup', 'popup.check': 'check', 'popup.choose': 'choose', 'popup.prompt': 'prompt', 'popup.number': 'number', 'popup.notify': 'notice',
  'dialog.message': 'message', 'dialog.question': 'question', 'dialog.input': 'input',
};

export const isPopup = (node) => Object.hasOwn(KINDS, node?.type || '');

// Le fil qui arrive sur une broche d'un nœud, ou rien.
export function wireInto(doc, node, pin) {
  for (const { wire } of doc.index().wires.values()) if (wire.to[0] === node.id && wire.to[1] === pin) return wire;
  return null;
}

// Ce que vaut une entrée, autant qu'on le sache : ce qu'on y a écrit, ce que porte la constante qui y est câblée ; sinon son nom,
// entre deux chevrons.
function valueInto(doc, node, pin) {
  const wire = wireInto(doc, node, pin.id);
  if (!wire) return node.props[pin.id] ?? pin.default;
  const source = doc.node(wire.from[0]);
  if (source?.type?.startsWith('const.') && source.props.value !== undefined) return source.props.value;
  return { string: `‹${pin.name}›`, 'string[]': [1, 2, 3].map((k) => `‹${pin.name} ${k}›`), 'bool[]': [], image: true }[pin.type] ?? pin.default;
}

const words = (list, usual) => (Array.isArray(list) && list.length ? list : usual).map((x) => String(x ?? ''));
const finite = (x) => (x !== null && x !== undefined && x !== '' && Number.isFinite(Number(x)) ? Number(x) : null);

// Un nombre comme le programme l'écrit dans la saisie (« %.15g », to_string de fl_runtime.h) : 0.3, 1e-05, 1.5e+20.
function printed(x) {
  const [digits, power] = x.toExponential(14).split('e');
  if (power >= -4 && power < 15) return String(Number(x.toPrecision(15)));
  return `${Number(digits)}e${power[0]}${power.slice(1).padStart(2, '0')}`;
}

// La demande du programme, d'après son bloc : { box }, ce que programBox dessine ; ou { notice }, une notification.
export function popupOf(doc, node, def) {
  const kind = KINDS[node.type];
  const read = (id) => {
    const pin = (def.inputs || []).find((p) => p.id === id);
    if (pin) return valueInto(doc, node, pin);
    return node.props[id] ?? (def.params || []).find((p) => p.id === id)?.default;
  };
  const text = (id) => String(read(id) ?? '');
  const box = { id: 1, kind, title: text('title'), text: text('text'), buttons: ['OK'], value: '', check: '', cancel: false };
  if (kind === 'message') return { box };
  if (kind === 'question') return { box: { ...box, buttons: [text('yes') || 'Oui', text('no') || 'Non'] } };
  if (kind === 'input') return { box: { ...box, buttons: ['Valider', 'Annuler'], value: text('value'), cancel: true } };
  const nature = read('nature') === 'neutral' ? '' : text('nature');
  if (kind === 'notice') {
    const seconds = finite(read('seconds')) ?? 0;
    return { notice: { id: 1, nature, title: box.title, text: box.text, corner: text('corner'), ...(seconds > 0 ? { left: seconds * 1000 } : {}) } };
  }
  const items = words(read('items'), []);
  Object.assign(box, { nature, width: finite(read('width')) ?? 0, buttons: [text('a') || 'OK', text('b') || 'Annuler', text('c') || 'Autre'].slice(0, finite(read('count')) ?? 1) });
  const delay = finite(read('delay')) ?? 0;
  if (read('late') !== 'never' && delay > 0) Object.assign(box, { late: { a: 0, b: 1 }[read('late')] ?? -1, left: delay * 1000 });
  box.cancel = !!read('closable') || (!box.buttons.length && !box.left);
  if (read('picture')) box.picture = { id: 'popup', w: 240, h: 135 };
  if (kind === 'check') {
    const on = words(read('on'), []);
    Object.assign(box, { items, on: items.map((_, k) => (on[k] === 'true' ? '1' : '0')).join(''), need: items.length ? { one: 1, all: 2 }[read('rule')] ?? 0 : 0 });
  } else if (kind === 'choose') {
    const first = finite(read('first')) ?? -1;
    const look = items.length ? text('look') : 'list';
    Object.assign(box, { items, look, pick: first < items.length ? first : -1, need: read('needed') && look !== 'buttons' && items.length ? 1 : 0 });
  } else if (kind === 'prompt') {
    Object.assign(box, { value: text('value'), look: text('look'), need: read('needed') ? 1 : 0, hint: text('hint'), most: Math.max(0, finite(read('most')) ?? 0) });
  } else if (kind === 'number') {
    let [low, high] = [finite(read('low')), finite(read('high'))];
    if (low !== null && high !== null && low > high) [low, high] = [high, low];
    // D'un nombre entier, les bornes le sont aussi : de 0,5 à 9,5, de 1 à 9 ; sauf s'il n'y en a aucun entre elles.
    if (read('whole') && !(low !== null && high !== null && Math.ceil(low) > Math.floor(high))) [low, high] = [low === null ? null : Math.ceil(low), high === null ? null : Math.floor(high)];
    const slider = read('look') === 'slider' && low !== null && high !== null && high > low;
    let value = finite(read('value')) ?? 0;
    if (read('whole')) value = Math.sign(value) * Math.round(Math.abs(value));   // −2,5 donne −3, comme std::round
    if (slider) value = Math.min(Math.max(value, low), high);
    Object.assign(box, { look: slider ? 'slider' : 'field', check: read('whole') ? 'i32' : 'f64', value: printed(value), hint: text('unit'), step: Math.max(0, finite(read('step')) ?? 0) });
    if (low !== null) box.low = low;
    if (high !== null) box.high = high;
  }
  return { box };
}

// Une image à la place de celle qu'un fil apportera : un cadre gris et une montagne.
function samplePicture(w, tall) {
  const el = h('canvas', { width: w, height: tall });
  const g = el.getContext('2d');
  g.fillStyle = 'rgba(128, 140, 155, 0.28)';
  g.fillRect(0, 0, w, tall);
  g.fillStyle = 'rgba(128, 140, 155, 0.75)';
  g.beginPath();
  g.arc(w * 0.72, tall * 0.3, tall * 0.09, 0, 2 * Math.PI);
  g.fill();
  g.beginPath();
  g.moveTo(w * 0.18, tall * 0.8);
  g.lineTo(w * 0.42, tall * 0.36);
  g.lineTo(w * 0.57, tall * 0.62);
  g.lineTo(w * 0.66, tall * 0.5);
  g.lineTo(w * 0.84, tall * 0.8);
  g.fill();
  return g.getImageData(0, 0, w, tall);
}

let shown = null;     // l'aperçu ouvert
let notices = null;   // les notifications montrées en aperçu
let count = 0;

// Montre la popup d'un bloc par-dessus l'éditeur. On y répond comme dans le programme, et un mot dit ce que le bloc rendrait ; Échap,
// ou un clic à côté, referme l'aperçu.
export function previewPopup(doc, node, def) {
  shown?.close();
  const { box, notice } = popupOf(doc, node, def);
  if (notice) {
    notices ||= newNotices(document.body, () => {});
    notices.show([{ ...notice, id: ++count }]);
    return;
  }
  const before = document.activeElement;
  const back = () => {
    shown = null;
    document.removeEventListener('keydown', onKey, true);
    if (before?.isConnected) before.focus({ preventScroll: true });
  };
  const outcome = (reply) => {
    const button = { 0: 1, 1: 0 }[reply.button] ?? reply.button;
    if (box.kind === 'message') return 'le diagramme continue.';
    if (box.kind === 'question') return `« oui ? » vaut ${button === 1 ? 'vrai' : 'faux'}.`;
    if (box.kind === 'input') return `« validé ? » vaut ${button === 1 ? 'vrai' : 'faux'}.`;
    return `« bouton » vaut ${button < 0 ? '−1' : button}, « validé ? » ${button === 1 ? 'vrai' : 'faux'}.`;
  };
  shown = programBox(document.body, box, (reply) => {
    back();
    toast(`Dans le programme : ${outcome(reply)}`, 'info', 4000);
  }, { picture: (id, k) => Promise.resolve(samplePicture(Math.round(box.picture.w / k), Math.round(box.picture.h / k))), cls: 'prog-preview' });
  const { el, close } = shown;
  const leave = () => {
    close();
    back();
  };
  // Échap ferme l'aperçu, même d'une popup qui ne se ferme pas ainsi ; un raccourci de l'éditeur (F5, Ctrl+S…) aussi, et il suit son cours.
  function onKey(e) {
    if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      leave();
    } else if (/^F\d+$/.test(e.key) || ((e.ctrlKey || e.metaKey) && e.key.length === 1 && !/^[acvxz]$/i.test(e.key))) leave();
  }
  document.addEventListener('keydown', onKey, true);
  el.addEventListener('pointerdown', (e) => {
    if (e.target === el) leave();
  });
}
