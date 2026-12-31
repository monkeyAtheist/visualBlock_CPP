// util.js — petits utilitaires DOM et géométrie.

// Crée un élément HTML. Le texte passe toujours par textContent : aucune donnée utilisateur
// (libellés, noms de VI, sortie de programme) n'est interprétée comme du HTML.
export function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  setAttrs(el, attrs);
  appendAll(el, SENTENCES.has(tag) ? children.flat(Infinity).map((c) => (typeof c === 'string' ? tied(c) : c)) : children);
  return el;
}

// Un paragraphe va à la ligne : un signe double y suit son mot, un guillemet ouvrant reste avec celui qu'il ouvre. Un
// <span class="tied"> ne se coupe pas ; une espace insécable, elle, se copierait avec le texte, jusque dans du C++. D'un
// mot long, le bout seul est tenu : le reste peut encore se couper. Un signe en tête de texte suit ce qui le précède. Un
// texte reste un seul nœud : un paragraphe peut être une rangée (display: flex). Une phrase écrite dans autre chose qu'un
// paragraphe passe elle-même par tied.
const SENTENCES = new Set(['p', 'dt', 'dd']);
const TIED = /((?:^|(?:« )?[^\s«]{1,18})(?: [:;!?»])+|« [^\s«]{1,18})/;

export function tied(text) {
  const parts = text.split(TIED);   // les morceaux à tenir sont aux rangs impairs
  return parts.length === 1 ? text : h('span', {}, parts.map((part, k) => (k % 2 ? h('span', { class: 'tied' }, part) : part || null)));
}

const SVG_NS = 'http://www.w3.org/2000/svg';

// Crée un élément SVG.
export function s(tag, attrs, ...children) {
  const el = document.createElementNS(SVG_NS, tag);
  setAttrs(el, attrs);
  appendAll(el, children);
  return el;
}

function setAttrs(el, attrs) {
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'text') el.textContent = v;
    else if (k === 'class') el.setAttribute('class', v);
    else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
    else if (k === 'dataset') Object.assign(el.dataset, v);
    else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
    else if (k === 'value' && 'value' in el) el.value = v;
    else if (v === true) el.setAttribute(k, '');
    else el.setAttribute(k, String(v));
  }
}

function appendAll(el, children) {
  for (const c of children.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
}

// Ajoute des enfants à un élément existant en ignorant null / false et en aplatissant les tableaux
// (contrairement à Element.append, qui écrirait « null » en toutes lettres).
export function put(parent, ...children) {
  appendAll(parent, children);
  return parent;
}

export const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

// Une rangée d'onglets qui défile de côté sans barre de défilement : la molette verticale y suffit.
export function wheelSideways(el) {
  el.addEventListener('wheel', (e) => {
    if (e.deltaX || el.scrollWidth <= el.clientWidth) return;
    el.scrollLeft += e.deltaY;
    e.preventDefault();
  }, { passive: false });
}
export const snap = (v, grid = 10) => Math.round(v / grid) * grid;
export const clone = (o) => JSON.parse(JSON.stringify(o));

export function debounce(fn, ms) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), ms);
  };
}

// Largeur d'un texte SVG pour une classe CSS donnée. La mesure se fait sur un vrai élément <text>
// portant la même classe que le texte affiché : elle suit donc exactement la police du système.
let measureSvg = null;
const measureCache = new Map();

export function textWidth(text, cls) {
  const str = String(text ?? '');
  if (!str) return 0;
  const key = cls + '\u0000' + str;
  const cached = measureCache.get(key);
  if (cached !== undefined) return cached;
  if (!measureSvg) {
    measureSvg = s('svg', { class: 'measure', width: 1, height: 1, 'aria-hidden': 'true' });
    document.body.append(measureSvg);
  }
  const t = s('text', { class: cls, text: str });
  measureSvg.append(t);
  const w = t.getComputedTextLength();
  t.remove();
  if (measureCache.size > 4000) measureCache.clear();
  measureCache.set(key, w);
  return w;
}

// La police a changé (Paramètres, Apparence) : les largeurs mesurées avec l'ancienne ne valent plus rien.
export function forgetWidths() {
  measureCache.clear();
}

// Classes de la pastille d'un bloc, dans la palette et dans le menu de pose. Un symbole trop large pour
// elle (« asinh », « °→rad ») y est écrit plus petit et plus serré, au lieu d'être rogné.
export function symClass(item) {
  const wide = !item.glyph && textWidth(item.symbol || '', 'nt-symbol small') > 28;
  return (item.tone ? ' t-' + item.tone : '') + (wide ? ' long' : '');
}

// Découpe une ligne d'arguments en tenant compte des guillemets : a "b c" d -> [a, "b c", d].
export function splitArgs(line) {
  const out = [];
  const re = /"([^"]*)"|'([^']*)'|(\S+)/g;
  let m;
  while ((m = re.exec(line)) !== null) out.push(m[1] ?? m[2] ?? m[3]);
  return out;
}

// Signes de portée d'une variable, dessinés plutôt que tirés d'une police : leur rendu ne dépend
// pas du système. Sur 11 × 11 : flèche vers une barre (entrée), partant d'une barre (sortie), qui
// traverse une barre (entrée et sortie), globe (globale), signe égal cerclé (constante).
export const SCOPE_GLYPHS = {
  in: 'M0 5h7M4.5 2l3 3l-3 3M10.5 0v10',
  out: 'M0.5 0v10M3.5 5h7M8 2l3 3l-3 3',
  inout: 'M0 5h10M7.5 2l3 3l-3 3M4 0v10',
  global: 'M5.5 0.5a5 5 0 1 0 0.01 0zM0.5 5.5h10M5.5 0.5v10',
  const: 'M5.5 0.5a5 5 0 1 0 0.01 0zM2.5 4h6M2.5 7h6',
  // Des réglages, comme deux curseurs : le nœud « Propriétés » d'un élément de l'IHM.
  settings: 'M0 2.8h4.6M8.9 2.8h2.1M0 8.2h2.1M6.4 8.2h4.6M6.75 0.9a1.9 1.9 0 1 0 0.01 0zM4.25 6.3a1.9 1.9 0 1 0 0.01 0z',
};

export function scopeGlyph(name, size = 12) {
  return s('svg', { class: 'glyph', viewBox: '-0.5 -0.5 12 12', width: size, height: size, 'aria-hidden': 'true' }, s('path', { d: SCOPE_GLYPHS[name] }));
}
