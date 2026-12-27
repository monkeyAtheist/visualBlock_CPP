// elements.js — les éléments d'une face-avant (0.59) : la commande ou l'indicateur d'une valeur, selon son type.
// Depuis la 0.60, un indicateur peut être un graphe : graphe déroulant, graphe, graphe XY (plot.js, graph.js).
//
// Un élément montre une valeur et, pour une commande, la laisse régler. Il ne connaît ni le VI ni le programme : on
// lui donne une valeur (set), il dit celles qu'on lui règle (env.onInput). Les valeurs sont celles que l'éditeur garde
// (types.js) : un booléen, un nombre, une chaîne, un tableau, l'identifiant d'une valeur d'énumération ; un cluster est
// un objet { identifiant du champ : valeur }. Un flottant qui n'est pas fini est NaN, Infinity ou -Infinity ; des octets
// qui ne sont pas un texte, { hex: "0a1b" }.
//
// Une commande a un trait épais et un fond teinté, un indicateur un trait fin et un fond blanc : comme, sur le
// diagramme, la lecture et l'écriture d'une variable. La couleur est celle du type.

import { h, s } from './util.js';
import { createGraph } from './graph.js';
import { plotStyles, seriesOf } from './plot.js';
import {
  splitType, isIntBase, isFloatBase, isEnum, enumValues, isCluster, isDict, isImage, isSound, isEditable, isMultiline, valueText,
  parseValue, defaultValue, intText, typeClass, isObject, isReference, isSession, isGenericType, isConcrete, valueHint, makeType, complexText,
} from './types.js';

// L'action mécanique d'un bouton, comme dans LabVIEW : quand sa valeur change, et si elle revient d'elle-même.
// Commutation : la valeur bascule, et reste. Armement : elle passe à vrai, et revient à faux quand le diagramme l'a lue.
export const ACTIONS = [
  ['switch-press', 'Commutation à l\'appui', 'Bascule quand on appuie, et reste : un interrupteur.'],
  ['switch-release', 'Commutation au relâchement', 'Bascule quand on relâche, si le pointeur est encore dessus.'],
  ['switch-hold', 'Commutation jusqu\'au relâchement', 'Vraie tant qu\'on appuie, fausse dès qu\'on relâche.'],
  ['latch-press', 'Armement à l\'appui', 'Vraie dès qu\'on appuie ; revient à faux quand le diagramme l\'a lue une fois.'],
  ['latch-release', 'Armement au relâchement', 'Vraie quand on relâche ; revient à faux quand le diagramme l\'a lue une fois.'],
  ['latch-hold', 'Armement jusqu\'au relâchement', 'Vraie dès qu\'on appuie ; revient à faux une fois lue et relâchée.'],
];
export const isLatch = (action) => String(action).startsWith('latch');
// Sur une variable globale du projet, un bouton commute et ne s'arme pas : armé, il reviendrait à faux à la première
// lecture, et une globale est lue par plusieurs VI — le premier le désarmerait pour les autres. global : l'élément est
// celui d'une globale. Les actions qu'on peut lui choisir :
export const actionsFor = (global) => (global ? ACTIONS.filter(([id]) => !isLatch(id)) : ACTIONS);
// L'action d'un bouton : celle qu'on lui a réglée, sinon celle de sa forme — un bouton s'arme au relâchement, les autres
// commutent à l'appui. Sur une globale, un armement devient la commutation du même instant : à l'appui, au relâchement,
// jusqu'au relâchement.
export function actionOf(props, style, global = false) {
  const action = ACTIONS.some(([id]) => id === props?.action) ? props.action : style === 'button' ? 'latch-release' : 'switch-press';
  return global && isLatch(action) ? 'switch' + action.slice(5) : action;
}

// Quand une valeur saisie est prise : à chaque frappe, à chaque pas du glissement ; ou à la validation, au relâchement.
export const WHENS = [['commit', 'À la validation'], ['input', 'Pendant la saisie']];

// Ce qui va sur une face-avant : une valeur d'un type connu. Une référence, un objet, une session n'y ont pas d'élément.
export function onPanel(type) {
  if (!type || type === 'auto' || !isConcrete(type) || isGenericType(type)) return false;
  return !isReference(type) && !isObject(type) && !isSession(type);
}

const isNumber = (type) => {
  const { base, rank } = splitType(type);
  return rank === 0 && (isIntBase(base) || isFloatBase(base));
};
const isBool = (type) => type === 'bool';
const isScalarEnum = (type) => isEnum(type) && splitType(type).rank === 0;
const isScalarCluster = (type) => isCluster(type) && splitType(type).rank === 0 && !isDict(type);

// Les graphes (0.60) : des formes d'indicateur.
export const PLOTS = { chart: 'Graphe déroulant', graph: 'Graphe', xy: 'Graphe XY' };
export const isPlot = (style) => style in PLOTS;

// Les formes qu'un élément peut prendre, la première d'office : [identifiant, nom]. fields (nom d'un type -> ses champs)
// dit ce qu'un cluster donne à tracer : sans lui, un cluster n'a pas de graphe.
export function stylesFor(type, control, fields) {
  const plots = control ? [] : plotStyles(type, fields).map((id) => [id, PLOTS[id]]);
  if (isBool(type)) return control ? [['button', 'Bouton'], ['switch', 'Interrupteur'], ['check', 'Case à cocher']] : [['led', 'Voyant'], ['check', 'Case']];
  if (isNumber(type)) return control ? [['field', 'Champ'], ['slider', 'Glissière']] : [['field', 'Afficheur'], ['bar', 'Barre'], ...plots];
  if (isScalarEnum(type)) return control ? [['select', 'Liste déroulante']] : [['field', 'Afficheur']];
  if (isScalarCluster(type)) return [['group', 'Groupe'], ...plots];
  if (type === 'string') return [['text', control ? 'Champ de texte' : 'Afficheur de texte']];
  if (splitType(type).rank === 1 && !control) return [['list', 'Liste'], ['text', 'Texte'], ...plots];
  return [['text', control ? 'Saisie' : 'Texte'], ...plots];
}

export const styleOf = (type, control, wanted, fields) => {
  const styles = stylesFor(type, control, fields);
  return styles.some(([id]) => id === wanted) ? wanted : styles[0][0];
};

// La taille d'office du corps d'un élément, en pixels : sa largeur, et sa hauteur quand elle se règle (sinon 0 : celle de
// son contenu).
export function defaultSize(type, control, style, props = {}) {
  if (isPlot(style)) return style === 'xy' ? { w: 300, h: 300 } : { w: 380, h: 230 };
  if (isBool(type)) return { w: style === 'button' ? 120 : 150, h: 0 };
  if (isNumber(type)) return { w: style === 'slider' || style === 'bar' ? 200 : 150, h: 0 };
  if (isScalarEnum(type)) return { w: 170, h: 0 };
  if (isScalarCluster(type)) return { w: 230, h: 0 };
  if (type === 'string') return props.lines > 1 ? { w: 240, h: 90 } : { w: 200, h: 0 };
  if (style === 'list') return { w: 170, h: 150 };
  if (isMultiline(type)) return { w: 240, h: 100 };
  return { w: 220, h: 0 };
}

// Une valeur de ce type écrite pour être lue : celle d'un indicateur, d'un champ au repos.
export function shownText(type, value, props = {}) {
  const { base, rank } = splitType(type);
  if (isImage(type)) return value && value.w ? `image ${value.w} × ${value.h}` : 'image vide';
  if (isSound(type)) {
    if (!value || !value.n) return 'son vide';
    const s = value.fe ? value.n / value.fe : 0;
    return `son de ${s.toLocaleString('fr-FR', { maximumFractionDigits: 2 })} s, ${value.fe} Hz, ${value.voies === 1 ? 'mono' : value.voies === 2 ? 'stéréo' : value.voies + ' voies'}`;
  }
  if (rank === 0 && base === 'string' && value && typeof value === 'object') return 'octets : ' + String(value.hex || '').replace(/(..)(?=.)/g, '$1 ').toUpperCase();
  if (rank === 0 && isFloatBase(base)) {
    const n = Number(value);
    if (Number.isNaN(n)) return 'NaN';
    if (!Number.isFinite(n)) return n > 0 ? '+∞' : '−∞';
    return Number.isInteger(props.digits) ? n.toFixed(Math.min(12, Math.max(0, props.digits))) : String(n);
  }
  if (rank === 0 && isIntBase(base)) return intText(value ?? 0, props.base || '', base);
  if (isScalarCluster(type)) return '';
  if (!isEditable(type)) return rank ? `tableau de ${Array.isArray(value) ? value.length : 0} éléments` : '';
  return valueText(type, plain(type, value), props.base || '');
}

// La même valeur, où ce que valueText ne sait pas écrire (un flottant non fini) devient 0.
function plain(type, value) {
  const { base, rank } = splitType(type);
  if (!isFloatBase(base) && base !== 'c64') return value;
  const fix = (v, depth) => (depth > 0 ? (Array.isArray(v) ? v.map((x) => fix(x, depth - 1)) : [])
    : base === 'c64' ? (Array.isArray(v) ? v.map((x) => (Number.isFinite(Number(x)) ? Number(x) : 0)) : v)
      : Number.isFinite(Number(v)) ? v : 0);
  return fix(value, rank);
}

const unitSuffix = (props) => (props.unit ? ' ' + props.unit : '');

// ------------------------------------------------------------------------------------------------------------------
// Un élément. spec : { type, control, style, props, name } ; env : { fields(nomDuType), onInput(message), compact }.
// Une commande dont la valeur est un chemin du disque : spec.path ({ tip }, ce qu'en dit son petit dossier) et
// env.browse(valeur), qui le fait choisir et rend une promesse du chemin choisi, ou de null. Seul l'éditeur les donne.
// Rend { root, set(valeur, périmée), get() }. Un message : { value } ; pour un bouton armé { value: true, latch: true,
// held } puis { release: true }. Un graphe (0.60) rend aussi « graph » (graph.js) ; env lui donne more() — les autres
// indicateurs tracés avec lui, [{ name, type, value }] —, view — où il range son zoom et ses courbes cachées, pour les
// retrouver quand on le reconstruit — et, déroulant, trails() : ses courbes, d'après ce que le programme a gardé de
// chaque écriture.
// ------------------------------------------------------------------------------------------------------------------

export function createElement(spec, env) {
  const { type, control } = spec;
  const props = spec.props || {};
  const style = styleOf(type, control, spec.style, env.fields);
  const root = h('div', {
    class: `fe ${typeClass(type)} ${control ? 'fe-control' : 'fe-indicator'} fs-${style}` + (env.compact ? ' fe-compact' : ''),
    dataset: { style },
  });
  const label = h('div', { class: 'fe-label', title: spec.name }, props.label || spec.name);
  const body = h('div', { class: 'fe-body' });
  if (!props.hideLabel) root.append(label);
  root.append(body);
  const make = isPlot(style) ? graphElement
    : isBool(type) ? boolElement : isNumber(type) ? numberElement : isScalarEnum(type) ? enumElement : isScalarCluster(type) ? clusterElement : textElement;
  const made = make({ ...spec, style, props }, env, body, root);
  return {
    root,
    set(value, stale = false) {
      root.classList.toggle('stale', !!stale);
      made.set(value);
    },
    get: made.get,
    graph: made.graph || null,
  };
}

// --- Graphe (0.60) ---------------------------------------------------------------------------------------------------

// Le tracé d'office d'un graphe : des points pour des complexes sur un graphe XY (une constellation), une ligne sinon.
export const defaultPlot = (type, style) => (style === 'xy' && splitType(type).base === 'c64' ? 'points' : 'line');

// Les noms que l'on a donnés aux courbes, un par ligne ; une ligne vide laisse le sien à la courbe.
const curveNames = (props) => String(props.names || '').split('\n').map((s) => s.trim());

function graphElement(spec, env, body, root) {
  const { type, style, props } = spec;
  root.classList.add('fe-tall');
  const graph = createGraph(env.view || {});
  body.append(graph.root);
  let value = null;
  const draw = () => {
    let series;
    if (style === 'chart') series = env.trails ? env.trails() : [];
    else {
      const opts = { name: props.label || spec.name, x0: props.x0, dx: props.dx };
      series = seriesOf(style, type, value, env.fields, opts);
      for (const m of env.more ? env.more() : []) series.push(...seriesOf(style, m.type, m.value, env.fields, { ...opts, name: m.name }));
    }
    curveNames(props).forEach((name, k) => {
      if (name && series[k]) series[k].name = name;
    });
    graph.update({
      kind: style,
      series,
      props: {
        ...props,
        plot: props.plot || defaultPlot(type, style),
        xLabel: props.xLabel || (style === 'chart' && props.xMode === 'time' ? 'temps (s)' : ''),
        yLabel: props.yLabel || props.unit || '',
      },
    });
  };
  return {
    set(v) {
      value = v;
      draw();
    },
    get: () => value,
    graph,
  };
}

// --- Booléen ---------------------------------------------------------------------------------------------------------

function boolElement(spec, env, body, root) {
  const { control, style, props } = spec;
  const action = actionOf(props, style, spec.global === true);
  let value = false;
  let down = false;      // le bouton est tenu
  let inside = false;    // et le pointeur est encore dessus
  const face = style === 'button' ? h('button', { class: 'fe-key', type: 'button' }, props.text || spec.name)
    : style === 'switch' ? h('button', { class: 'fe-switch', type: 'button', role: 'switch' }, h('span', { class: 'fe-knob' }))
      : style === 'check' ? h('button', { class: 'fe-check', type: 'button', role: 'checkbox' })
        : h('span', { class: 'fe-led ' + (props.color ? 'led-' + props.color : '') });
  const state = style === 'button' || style === 'led' ? null : h('span', { class: 'fe-state' });
  body.append(face);
  if (state) body.append(state);
  if (style === 'button') root.querySelector('.fe-label')?.remove();   // le bouton porte son nom
  if (style === 'led') body.append(h('span', { class: 'fe-state' }));
  const paint = () => {
    root.classList.toggle('on', value);
    root.classList.toggle('down', down && inside);
    face.setAttribute('aria-pressed', String(value));
    if (face.getAttribute('role')) face.setAttribute('aria-checked', String(value));
    const text = body.querySelector('.fe-state');
    if (text) text.textContent = value ? (props.onText || 'vrai') : (props.offText || 'faux');
  };
  const say = (message) => env.onInput?.(message);
  const press = () => {
    down = true;
    inside = true;
    if (action === 'switch-press') {
      value = !value;
      say({ value });
    } else if (action === 'switch-hold') {
      value = true;
      say({ value });
    } else if (action === 'latch-press') {
      value = true;
      say({ value, latch: true });
    } else if (action === 'latch-hold') {
      value = true;
      say({ value, latch: true, held: true });
    }
    paint();
  };
  const release = (over) => {
    if (!down) return;
    down = false;
    if (action === 'switch-release' && over) {
      value = !value;
      say({ value });
    } else if (action === 'switch-hold') {
      value = false;
      say({ value });
    } else if (action === 'latch-release' && over) {
      value = true;
      say({ value, latch: true });
    } else if (action === 'latch-hold') {
      say({ release: true });
    }
    paint();
  };
  if (control) {
    face.addEventListener('pointerdown', (e) => {
      if (e.button !== 0 || face.disabled) return;
      face.setPointerCapture?.(e.pointerId);
      press();
    });
    face.addEventListener('pointerup', (e) => {
      const r = face.getBoundingClientRect();
      release(e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom);
    });
    face.addEventListener('pointermove', (e) => {
      if (!down) return;
      const r = face.getBoundingClientRect();
      inside = e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
      paint();
    });
    face.addEventListener('pointercancel', () => release(false));
    // Au clavier : Espace ou Entrée appuient, leur relâchement relâche.
    face.addEventListener('keydown', (e) => {
      if ((e.key === ' ' || e.key === 'Enter') && !e.repeat && !down) {
        e.preventDefault();
        press();
      }
    });
    face.addEventListener('keyup', (e) => {
      if (e.key === ' ' || e.key === 'Enter') {
        e.preventDefault();
        release(true);
      }
    });
    face.addEventListener('blur', () => release(false));
    face.addEventListener('click', (e) => e.preventDefault());
    face.title = ACTIONS.find(([id]) => id === action)[1];
  } else if (face.tagName === 'BUTTON') {
    face.disabled = true;
  }
  paint();
  return {
    set(v) {
      if (down && (action === 'switch-hold' || action === 'latch-hold')) return;   // tenu : le doigt décide
      value = !!v;
      paint();
    },
    get: () => value,
  };
}

// --- Nombre ----------------------------------------------------------------------------------------------------------

function numberElement(spec, env, body) {
  const { type, control, style, props } = spec;
  const { base } = splitType(type);
  const float = isFloatBase(base);
  let value = 0;
  const lo = Number.isFinite(Number(props.min)) && props.min !== '' && props.min !== null && props.min !== undefined ? Number(props.min) : null;
  const hi = Number.isFinite(Number(props.max)) && props.max !== '' && props.max !== null && props.max !== undefined ? Number(props.max) : null;
  const step = Number(props.step) > 0 ? Number(props.step) : 1;
  const bound = (n) => (typeof n !== 'number' ? n : Math.min(hi ?? Infinity, Math.max(lo ?? -Infinity, n)));
  const say = (v) => {
    value = v;
    env.onInput?.({ value });
  };

  if (style === 'slider' || style === 'bar') {
    const from = lo ?? 0;
    const to = hi ?? (from < 100 ? 100 : from + 100);
    const readout = h('span', { class: 'fe-readout' });
    if (style === 'bar') {
      const fill = h('span', { class: 'fe-fill' });
      body.append(h('div', { class: 'fe-bar' }, fill), readout);
      return {
        set(v) {
          value = v;
          const n = Number(v);
          const part = Number.isFinite(n) && to > from ? Math.min(1, Math.max(0, (n - from) / (to - from))) : 0;
          fill.style.width = (part * 100).toFixed(2) + '%';
          readout.textContent = shownText(type, v, props) + unitSuffix(props);
        },
        get: () => value,
      };
    }
    const range = h('input', { type: 'range', class: 'fe-range', min: String(from), max: String(to), step: String(float && !props.step ? (to - from) / 200 : step) });
    const read = () => (float ? Number(range.value) : Math.round(Number(range.value)));
    const show = (v) => {
      readout.textContent = shownText(type, v, props) + unitSuffix(props);
    };
    // Pendant le glissement, la valeur se lit ; elle n'est prise qu'au relâchement, sauf si on la veut à chaque pas.
    range.addEventListener('input', () => {
      show(read());
      if (props.when !== 'commit') say(read());
    });
    range.addEventListener('change', () => {
      if (props.when === 'commit') say(read());
    });
    body.append(range, readout);
    return {
      set(v) {
        value = v;
        if (document.activeElement !== range || props.when === 'commit') range.value = String(Number(v) || 0);
        show(v);
      },
      get: () => value,
    };
  }

  if (!control) {
    const out = h('output', { class: 'fe-box' });
    body.append(out);
    return {
      set(v) {
        value = v;
        out.textContent = shownText(type, v, props) + unitSuffix(props);
      },
      get: () => value,
    };
  }

  const input = h('input', { class: 'fe-box', type: 'text', inputmode: float ? 'decimal' : 'numeric', spellcheck: 'false', autocomplete: 'off' });
  const text = (v) => (float ? shownText(type, v, { ...props, digits: undefined }) : intText(v ?? 0, props.base || '', base));
  const read = () => {
    const got = parseValue(type, input.value);
    if (!got.ok) return null;
    return bound(got.value);
  };
  const commit = () => {
    const v = read();
    input.classList.toggle('invalid', v === null);
    if (v === null) return;
    if (v !== value) say(v);
    input.value = text(value);
  };
  input.addEventListener('input', () => {
    const v = read();
    input.classList.toggle('invalid', v === null);
    if (props.when === 'input' && v !== null && v !== value) say(v);
  });
  input.addEventListener('change', commit);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      commit();
      input.select();
    } else if (e.key === 'Escape') {
      input.value = text(value);
      input.classList.remove('invalid');
      input.blur();
    } else if ((e.key === 'ArrowUp' || e.key === 'ArrowDown') && typeof value === 'number') {
      e.preventDefault();
      nudge(e.key === 'ArrowUp' ? 1 : -1);
    }
  });
  // Les pas : un clic ajoute ou retire le pas, dans les bornes.
  const nudge = (sign) => {
    const now = read();
    const start = typeof now === 'number' ? now : typeof value === 'number' ? value : 0;
    const moved = bound(float ? Number((start + sign * step).toPrecision(12)) : Math.round(start + sign * step));
    const got = parseValue(type, String(moved));
    if (!got.ok) return;
    input.value = text(got.value);
    input.classList.remove('invalid');
    if (got.value !== value) say(got.value);
  };
  const stepper = (sign) => h('button', {
    class: 'fe-step', type: 'button', tabindex: '-1', title: sign > 0 ? 'Un pas de plus' : 'Un pas de moins',
    onclick: () => nudge(sign),
  }, sign > 0 ? '▲' : '▼');
  body.append(input, h('span', { class: 'fe-steps' }, stepper(1), stepper(-1)));
  if (props.unit) body.append(h('span', { class: 'fe-suffix' }, props.unit));
  return {
    set(v) {
      value = v;
      if (document.activeElement !== input) {
        input.value = text(v);
        input.classList.remove('invalid');
      }
    },
    get: () => value,
  };
}

// --- Énumération -----------------------------------------------------------------------------------------------------

function enumElement(spec, env, body) {
  const { type, control } = spec;
  const values = enumValues(type) || [];
  let value = values[0]?.id ?? null;
  if (!control) {
    const out = h('output', { class: 'fe-box' });
    body.append(out);
    return {
      set(v) {
        value = v;
        out.textContent = values.find((x) => x.id === v)?.name ?? '';
      },
      get: () => value,
    };
  }
  const select = h('select', { class: 'fe-box' }, ...values.map((v) => h('option', { value: v.id }, v.name)));
  select.addEventListener('change', () => {
    value = select.value;
    env.onInput?.({ value });
  });
  body.append(select);
  return {
    set(v) {
      value = v;
      select.value = v ?? '';
    },
    get: () => value,
  };
}

// --- Cluster : un groupe, un élément par champ -----------------------------------------------------------------------

// La valeur de départ d'un cluster : celles de ses champs.
export function clusterDefault(type, fieldsOf) {
  const out = {};
  for (const f of fieldsOf(splitType(type).base) || []) {
    if (!onPanel(f.type)) continue;
    out[f.id] = isScalarCluster(f.type) ? clusterDefault(f.type, fieldsOf) : (f.default ?? defaultValue(f.type));
  }
  return out;
}

function clusterElement(spec, env, body) {
  const { type, control } = spec;
  const fields = (env.fields(splitType(type).base) || []).filter((f) => onPanel(f.type));
  let value = clusterDefault(type, env.fields);
  const parts = new Map();
  for (const f of fields) {
    const part = createElement({ type: f.type, control, name: f.name, props: {} }, {
      fields: env.fields,
      compact: true,
      onInput: (message) => {
        if (!('value' in message)) return;
        value = { ...value, [f.id]: message.value };
        env.onInput?.({ value });
      },
    });
    parts.set(f.id, part);
    body.append(part.root);
  }
  if (!fields.length) body.append(h('div', { class: 'fe-note' }, 'Ce cluster n\'a pas de champ à montrer.'));
  return {
    set(v) {
      value = v && typeof v === 'object' && !Array.isArray(v) ? { ...clusterDefault(type, env.fields), ...v } : clusterDefault(type, env.fields);
      for (const f of fields) parts.get(f.id).set(value[f.id]);
    },
    get: () => value,
  };
}

// Une valeur sur une ligne, pour la liste d'un tableau : un cluster par le nom de ses champs, une énumération par le nom
// de sa valeur, comme le programme les écrit.
function lineText(type, x, fields, props = {}) {
  const { base, rank } = splitType(type);
  if (isDict(type)) return isEditable(type) ? valueText(type, plain(type, x ?? {}), '').replace(/\n/g, ' ; ') : 'dictionnaire';
  if (rank > 0) return '[' + (Array.isArray(x) ? x : []).map((y) => lineText(makeType(base, rank - 1), y, fields, props)).join(', ') + ']';
  if (isScalarCluster(type)) return '{' + (fields?.(base) || []).map((f) => `${f.name}: ${lineText(f.type, x?.[f.id], fields)}`).join(', ') + '}';
  if (isScalarEnum(type)) return (enumValues(type) || []).find((v) => v.id === x)?.name ?? '';
  if (type === 'bool') return x ? 'vrai' : 'faux';
  if (type === 'c64') return complexText(x);
  if (type === 'string') return typeof x === 'string' ? x : shownText(type, x);
  return shownText(type, x, props);
}

// --- Tout le reste : un texte, saisi comme dans les propriétés d'une variable -----------------------------------------

function textElement(spec, env, body, root) {
  const { type, control, style, props } = spec;
  const { rank } = splitType(type);
  let value = defaultValue(type);
  const editable = control && isEditable(type);
  const tall = type === 'string' ? props.lines > 1 : isMultiline(type);
  root.classList.toggle('fe-tall', tall || style === 'list');

  if (!editable) {
    // Une liste : un tableau à une dimension, un élément par ligne, son rang devant.
    if (style === 'list' && rank === 1) {
      const list = h('div', { class: 'fe-list', tabindex: '0' });
      body.append(list);
      return {
        set(v) {
          value = v;
          const items = Array.isArray(v) ? v : [];
          const shown = items.slice(0, 500);
          const item = makeType(splitType(type).base, 0);
          list.replaceChildren(...shown.map((x, k) => h('div', { class: 'fe-row' }, h('span', { class: 'fe-index' }, String(k)),
            h('span', { class: 'fe-cell' }, lineText(item, x, env.fields, props)))));
          if (items.length > shown.length) list.append(h('div', { class: 'fe-note' }, `… ${items.length - shown.length} de plus`));
          if (!items.length) list.append(h('div', { class: 'fe-note' }, 'tableau vide'));
          list.title = `${items.length} élément${items.length > 1 ? 's' : ''}`;
        },
        get: () => value,
      };
    }
    const out = h(tall ? 'pre' : 'output', { class: 'fe-box' + (tall ? ' fe-area' : '') });
    if (control) out.title = valueHint(type) || 'Cette valeur ne se règle pas ici : le diagramme l\'écrit.';
    body.append(out);
    return {
      set(v) {
        value = v;
        const text = type === 'string' && typeof v === 'string' ? v : shownText(type, v, props);
        out.textContent = text.length > 20000 ? text.slice(0, 20000) + '…' : text;
      },
      get: () => value,
    };
  }

  const input = tall ? h('textarea', { class: 'fe-box fe-area', spellcheck: 'false', rows: '3' })
    : h('input', { class: 'fe-box', type: 'text', spellcheck: 'false', autocomplete: 'off' });
  if (valueHint(type)) input.title = valueHint(type);
  const text = (v) => (type === 'string' ? (typeof v === 'string' ? v : '') : valueText(type, plain(type, v), props.base || ''));
  const read = () => parseValue(type, input.value);
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const commit = () => {
    const got = read();
    input.classList.toggle('invalid', !got.ok);
    if (!got.ok) return;
    if (!same(got.value, value)) {
      value = got.value;
      env.onInput?.({ value });
    }
  };
  input.addEventListener('input', () => {
    const got = read();
    input.classList.toggle('invalid', !got.ok);
    if (props.when === 'input' && got.ok && !same(got.value, value)) {
      value = got.value;
      env.onInput?.({ value });
    }
  });
  input.addEventListener('change', commit);
  input.addEventListener('keydown', (e) => {
    // Entrée valide un champ d'une ligne ; dans un champ de plusieurs lignes, Ctrl+Entrée.
    if (e.key === 'Enter' && (!tall || e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      commit();
    } else if (e.key === 'Escape') {
      input.value = text(value);
      input.classList.remove('invalid');
      input.blur();
    }
  });
  body.append(input);
  // Une commande dont la valeur est un chemin : un petit dossier, à droite du champ, le fait choisir sur le disque. Seul
  // l'éditeur sait le parcourir ; la page d'un programme n'a que le champ. D'un chemin plus long que le champ, c'est la
  // fin qui se lit : le nom du fichier.
  const browsed = !tall && type === 'string' && !!spec.path && !!env.browse;
  const showEnd = () => {
    if (browsed && document.activeElement !== input) input.scrollLeft = input.scrollWidth;
  };
  if (browsed) {
    const button = h('button', { class: 'fe-browse', type: 'button', title: spec.path.tip || 'Parcourir…', 'aria-label': 'Parcourir…' },
      s('svg', { viewBox: '0 0 16 16', width: 16, height: 16, 'aria-hidden': 'true' }, s('path', { d: 'M1.5 3.5h4.3l1.5 1.8h7.2v7.2h-13z' })));
    button.addEventListener('click', async () => {
      const picked = await env.browse(value);
      if (typeof picked !== 'string' || picked === value) return;
      value = picked;
      input.value = picked;
      input.classList.remove('invalid');
      showEnd();
      env.onInput?.({ value });
    });
    input.addEventListener('blur', showEnd);
    body.append(button);
  }
  return {
    set(v) {
      value = v;
      if (document.activeElement !== input) {
        input.value = text(v);
        input.classList.remove('invalid');
        if (browsed) queueMicrotask(showEnd);   // une fois le champ sur la feuille : à sa création, il n'y est pas encore
      }
    },
    get: () => value,
  };
}
