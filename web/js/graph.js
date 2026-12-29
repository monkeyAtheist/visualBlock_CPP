// graph.js — le dessin d'un graphe (0.60) : ses axes, ses courbes, sa légende, la lecture sous le pointeur, le zoom.
//
// Un graphe ne connaît ni le VI ni les types : on lui donne des courbes (plot.js) et ses réglages, il les dessine dans
// un canevas à sa taille. Sous le pointeur, un trait suit l'abscisse et une étiquette donne la valeur de chaque courbe ;
// un rectangle tiré à la souris agrandit ce qu'il entoure, un double-clic revient à l'échelle automatique. Une entrée de
// la légende cache ou remontre sa courbe.
//
// Réglages (props) : xLabel, yLabel ; xMin, xMax, yMin, yMax (absents : automatiques) ; plot (« line », « points »,
// « both ») ; square (un repère orthonormé, pour un graphe XY).

import { h } from './util.js';
import { colorOf, MARKS, extent, niceRange, ticksOf, tickText, readText, thin, span, xAt, nearestIndex, nearestPoint, tableText } from './plot.js';

// Les couleurs du dessin. Un canevas ne suit pas la feuille de style : elles y sont lues, une fois par thème, sur le
// graphe lui-même — il tient ses variables de la page où il est : celle de l'éditeur, celle d'un programme, ou le
// canevas de l'onglet « Vue web », qui a le thème de sa vue et non celui de l'éditeur. « dark » dit que ce lieu est sombre
// (color-scheme, que pose le thème sombre) : les courbes y prennent leurs couleurs claires. CLAIR est ce qu'elles valent
// dans le thème clair : c'est aussi ce que prend l'image qu'on exporte, faite pour un document, et ce qui vaut sans page
// (les essais sous node). « family » : la police du graphe, lue au même endroit — celle de la page, ou celle qu'on a
// réglée à son élément (« font ») ; rien : celle de la page.
const CLAIR = { ink: '#18222e', ink2: '#33404f', slate: '#566373', grid: '#e6eaee', frame: '#c6cdd6', zero: '#aab3bd', paper: '#ffffff', dark: false, family: '' };
const VARIABLES = { ink: '--ink', ink2: '--ink-2', slate: '--slate', grid: '--plot-grid', frame: '--line', zero: '--plot-zero', paper: '--plot-bg' };
let palettes = new WeakMap();

function colors(el) {
  if (typeof document === 'undefined' || !el?.isConnected) return CLAIR;   // pas encore dans une page : rien n'est gardé
  let palette = palettes.get(el);
  if (palette) return palette;
  palette = { ...CLAIR };
  const style = getComputedStyle(el);
  for (const [key, name] of Object.entries(VARIABLES)) palette[key] = style.getPropertyValue(name).trim() || CLAIR[key];
  palette.dark = style.colorScheme.trim() === 'dark';
  palette.family = style.fontFamily || '';
  palettes.set(el, palette);
  return palette;
}

// Le thème vient de changer (theme.js dans l'éditeur ; la page d'une vue, quand le système passe au sombre ou que sa
// feuille de style est chargée) : les graphes à l'écran se redessinent avec ses couleurs.
if (typeof document !== 'undefined') {
  document.addEventListener('filaire-theme', () => {
    palettes = new WeakMap();
    for (const el of document.querySelectorAll('.fg')) el.dispatchEvent(new Event('fl-theme'));
  });
}

const SCATTER_MAX = 20000;   // au-delà, un nuage de points n'est dessiné qu'en partie

const finite = (v) => typeof v === 'number' && Number.isFinite(v);

// La police du canevas, pour ses graduations : celle du graphe (own : « family », dans ses couleurs), sinon celle de la
// page, lue une fois.
let family = '';
const font = (size, weight = '', own = '') => {
  if (!own && !family) family = (typeof document !== 'undefined' && getComputedStyle(document.body).fontFamily) || 'sans-serif';
  return `${weight ? weight + ' ' : ''}${size}px ${own || family}`;
};

// Une marque de point, centrée, de rayon r.
function mark(ctx, shape, x, y, r) {
  if (r < 1.6) {
    ctx.fillRect(x - r, y - r, 2 * r, 2 * r);
    return;
  }
  ctx.beginPath();
  if (shape === 'square') ctx.rect(x - r * 0.85, y - r * 0.85, r * 1.7, r * 1.7);
  else if (shape === 'triangle') {
    ctx.moveTo(x, y - r * 1.1);
    ctx.lineTo(x + r, y + r * 0.8);
    ctx.lineTo(x - r, y + r * 0.8);
    ctx.closePath();
  } else if (shape === 'down') {
    ctx.moveTo(x, y + r * 1.1);
    ctx.lineTo(x + r, y - r * 0.8);
    ctx.lineTo(x - r, y - r * 0.8);
    ctx.closePath();
  } else if (shape === 'diamond') {
    ctx.moveTo(x, y - r * 1.15);
    ctx.lineTo(x + r * 1.15, y);
    ctx.lineTo(x, y + r * 1.15);
    ctx.lineTo(x - r * 1.15, y);
    ctx.closePath();
  } else if (shape === 'cross' || shape === 'plus') {
    const d = shape === 'cross' ? r * 0.8 : 0;
    const e = shape === 'cross' ? r * 0.8 : r;
    ctx.moveTo(x - e, y - d);
    ctx.lineTo(x + e, y + d);
    ctx.moveTo(x - d, y + e);
    ctx.lineTo(x + d, y - e);
    ctx.lineWidth = Math.max(1.2, r * 0.55);
    ctx.stroke();
    return;
  } else if (shape === 'bar') ctx.rect(x - r * 0.4, y - r, r * 0.8, 2 * r);
  else ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fill();
}

const markSize = (n) => (n <= 40 ? 3.5 : n <= 400 ? 2.6 : n <= 4000 ? 1.8 : 1.2);

// ------------------------------------------------------------------------------------------------------------------
// La géométrie : ce qu'on voit (les bornes des axes) et où (le cadre du tracé).
// ------------------------------------------------------------------------------------------------------------------

function layout(ctx, W, H, data, hidden, zoom, own = '') {
  const { kind, props } = data;
  const shown = data.series.filter((s, k) => !hidden.has(k));
  const ext = extent(shown);
  const top = 8;
  const right = 12;
  const bottom = 20 + (props.xLabel ? 15 : 0);
  const plotH = Math.max(20, H - top - bottom);
  const loose = (a, b, count) => niceRange(a, b, count);
  const yCount = Math.max(2, Math.floor(plotH / 28));
  // L'axe Y : ses bornes réglées, sinon une étendue ronde autour des courbes.
  let [ya, yb] = ext ? loose(ext.yMin, ext.yMax, yCount) : [0, 1];
  if (finite(props.yMin)) ya = props.yMin;
  if (finite(props.yMax)) yb = props.yMax;
  if (!(yb > ya)) [ya, yb] = loose(ya, ya, yCount);
  // L'axe X : celui des courbes, au plus juste ; rond pour un graphe XY.
  let xa = ext ? ext.xMin : 0;
  let xb = ext ? ext.xMax : 1;
  if (kind === 'xy' && ext) [xa, xb] = loose(ext.xMin, ext.xMax, 6);
  if (finite(props.xMin)) xa = props.xMin;
  if (finite(props.xMax)) xb = props.xMax;
  if (!(xb > xa)) {
    xa -= 0.5;
    xb += 0.5;
  }
  if (zoom) ({ xa, xb, ya, yb } = zoom);
  ctx.font = font(11, '', own);
  let yTicks = ticksOf(ya, yb, yCount);
  const widthOf = (ticks) => Math.max(0, ...ticks.ticks.map((v) => ctx.measureText(tickText(v, ticks.step, Math.max(Math.abs(ya), Math.abs(yb)))).width));
  let left = Math.ceil(widthOf(yTicks)) + 10 + (props.yLabel ? 15 : 0);
  let plotW = Math.max(20, W - left - right);
  if (kind === 'xy' && props.square) {
    // Un repère orthonormé : la même longueur pour une unité sur les deux axes ; l'axe le plus serré s'élargit.
    const ux = (xb - xa) / plotW;
    const uy = (yb - ya) / plotH;
    if (ux > uy) {
      const mid = (ya + yb) / 2;
      ya = mid - (ux * plotH) / 2;
      yb = mid + (ux * plotH) / 2;
      yTicks = ticksOf(ya, yb, yCount);
      left = Math.ceil(widthOf(yTicks)) + 10 + (props.yLabel ? 15 : 0);
      plotW = Math.max(20, W - left - right);
    } else {
      const mid = (xa + xb) / 2;
      xa = mid - (uy * plotW) / 2;
      xb = mid + (uy * plotW) / 2;
    }
  }
  // Un repère orthonormé a le même pas sur ses deux axes.
  const xTicks = kind === 'xy' && props.square ? ticksOf(xa, xb, 0, yTicks.step) : ticksOf(xa, xb, Math.max(2, Math.floor(plotW / 72)));
  return { left, top, plotW, plotH, xa, xb, ya, yb, xTicks, yTicks, W, H };
}

// ------------------------------------------------------------------------------------------------------------------
// Le dessin
// ------------------------------------------------------------------------------------------------------------------

function paint(ctx, g, data, hidden, c = CLAIR) {
  const { kind, props } = data;
  const { left, top, plotW, plotH, xa, xb, ya, yb, xTicks, yTicks, W, H } = g;
  const px = (x) => left + ((x - xa) / (xb - xa)) * plotW;
  const py = (y) => top + plotH - ((y - ya) / (yb - ya)) * plotH;
  const crisp = (v) => Math.round(v) + 0.5;
  ctx.clearRect(0, 0, W, H);
  ctx.fillStyle = c.paper;
  ctx.fillRect(left, top, plotW, plotH);
  // Le quadrillage, discret ; le zéro, un peu plus marqué.
  ctx.lineWidth = 1;
  ctx.strokeStyle = c.grid;
  ctx.beginPath();
  for (const v of xTicks.ticks) {
    const x = crisp(px(v));
    ctx.moveTo(x, top);
    ctx.lineTo(x, top + plotH);
  }
  for (const v of yTicks.ticks) {
    const y = crisp(py(v));
    ctx.moveTo(left, y);
    ctx.lineTo(left + plotW, y);
  }
  ctx.stroke();
  ctx.strokeStyle = c.zero;
  ctx.beginPath();
  if (ya < 0 && yb > 0) {
    ctx.moveTo(left, crisp(py(0)));
    ctx.lineTo(left + plotW, crisp(py(0)));
  }
  if (kind === 'xy' && xa < 0 && xb > 0) {
    ctx.moveTo(crisp(px(0)), top);
    ctx.lineTo(crisp(px(0)), top + plotH);
  }
  ctx.stroke();
  ctx.strokeStyle = c.frame;
  ctx.strokeRect(Math.round(left) + 0.5, Math.round(top) + 0.5, Math.round(plotW) - 1, Math.round(plotH) - 1);
  // Les graduations et les noms des axes : de l'encre, jamais la couleur d'une courbe.
  ctx.font = font(11, '', c.family);
  ctx.fillStyle = c.slate;
  ctx.textBaseline = 'middle';
  ctx.textAlign = 'right';
  const yTop = Math.max(Math.abs(ya), Math.abs(yb));
  for (const v of yTicks.ticks) ctx.fillText(tickText(v, yTicks.step, yTop), left - 6, py(v));
  ctx.textBaseline = 'top';
  const xTop = Math.max(Math.abs(xa), Math.abs(xb));
  let lastEnd = -Infinity;
  for (const v of xTicks.ticks) {
    const text = tickText(v, xTicks.step, xTop);
    const w = ctx.measureText(text).width;
    const x = Math.min(W - w / 2 - 1, Math.max(w / 2 + 1, px(v)));
    if (x - w / 2 < lastEnd + 6) continue;   // une graduation qui toucherait la précédente n'est pas écrite
    ctx.textAlign = 'center';
    ctx.fillText(text, x, top + plotH + 5);
    lastEnd = x + w / 2;
  }
  ctx.fillStyle = c.ink2;
  if (props.xLabel) {
    ctx.textAlign = 'center';
    ctx.fillText(String(props.xLabel), left + plotW / 2, top + plotH + 20);
  }
  if (props.yLabel) {
    ctx.save();
    ctx.translate(10, top + plotH / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(String(props.yLabel), 0, 0);
    ctx.restore();
  }
  // Les courbes, dans le cadre.
  ctx.save();
  ctx.beginPath();
  ctx.rect(left, top, plotW, plotH);
  ctx.clip();
  const mode = props.plot === 'points' || props.plot === 'both' || props.plot === 'line' ? props.plot : 'line';
  const withLine = mode !== 'points';
  const withMarks = mode !== 'line';
  let drawn = 0;
  data.series.forEach((s, k) => {
    if (hidden.has(k)) return;
    const color = colorOf(k, c.dark);
    ctx.strokeStyle = color;
    ctx.fillStyle = color;
    ctx.lineJoin = 'round';
    ctx.lineWidth = 1.6;
    const n = s.y.length;
    if (kind === 'xy') {
      const stride = Math.max(1, Math.ceil(n / SCATTER_MAX));
      if (withLine) {
        ctx.beginPath();
        let pen = false;
        for (let i = 0; i < n; i += stride) {
          const x = xAt(s, i);
          const y = s.y[i];
          if (!Number.isFinite(x) || !Number.isFinite(y)) {
            pen = false;
            continue;
          }
          if (pen) ctx.lineTo(px(x), py(y));
          else ctx.moveTo(px(x), py(y));
          pen = true;
        }
        ctx.stroke();
      }
      if (withMarks) {
        const r = markSize(n / stride);
        for (let i = 0; i < n; i += stride) {
          const x = xAt(s, i);
          const y = s.y[i];
          if (Number.isFinite(x) && Number.isFinite(y)) mark(ctx, MARKS[k % MARKS.length], px(x), py(y), r);
        }
      }
      drawn += n;
      return;
    }
    // Des abscisses croissantes : seuls les points du cadre comptent, et une longue courbe est ramenée à une colonne par
    // pixel (son plus bas et son plus haut y restent).
    const [from, to] = span(s, xa, xb);
    drawn += n;
    if (withLine) {
      ctx.beginPath();
      if (to - from > 3 * plotW) {
        const cols = Math.max(1, Math.round(plotW));
        for (const c of thin(s, from, to, xa, xb, cols)) {
          const x = left + ((c.col + 0.5) * plotW) / cols;
          if (c.gap) ctx.moveTo(x, py(c.first));
          else ctx.lineTo(x, py(c.first));
          ctx.lineTo(x, py(c.lo));
          ctx.lineTo(x, py(c.hi));
          ctx.lineTo(x, py(c.last));
        }
      } else {
        let pen = false;
        for (let i = from; i < to; i++) {
          const y = s.y[i];
          const x = xAt(s, i);
          if (!Number.isFinite(y) || !Number.isFinite(x)) {
            pen = false;
            continue;
          }
          if (pen) ctx.lineTo(px(x), py(y));
          else ctx.moveTo(px(x), py(y));
          pen = true;
        }
      }
      ctx.stroke();
    }
    if (withMarks || to - from === 1) {
      const count = to - from;
      const stride = Math.max(1, Math.ceil(count / SCATTER_MAX));
      const r = withMarks ? markSize(count / stride) : 2.6;
      for (let i = from; i < to; i += stride) {
        const y = s.y[i];
        const x = xAt(s, i);
        if (Number.isFinite(y) && Number.isFinite(x)) mark(ctx, MARKS[k % MARKS.length], px(x), py(y), r);
      }
    }
  });
  ctx.restore();
  return { px, py, drawn };
}

// ------------------------------------------------------------------------------------------------------------------
// Le graphe
// ------------------------------------------------------------------------------------------------------------------

// state : ce que le graphe garde quand on le reconstruit (la face-avant se redessine à chaque exécution) — son zoom, ses
// courbes cachées, son genre.
export function createGraph(state = {}) {
  const base = h('canvas', { class: 'fg-base', role: 'img' });
  const over = h('canvas', { class: 'fg-over', 'aria-hidden': 'true' });
  const tip = h('div', { class: 'fg-tip', hidden: true });
  const none = h('div', { class: 'fg-none', hidden: true }, 'aucun point');
  const auto = h('button', { type: 'button', class: 'fg-auto', hidden: true, title: 'Revenir à l\'échelle automatique (ou double-clic sur le graphe)' }, 'Échelle auto');
  const plot = h('div', { class: 'fg-plot' }, base, over, none, tip, auto);
  const legend = h('div', { class: 'fg-legend', hidden: true });
  const root = h('div', { class: 'fg' }, legend, plot);

  let data = { kind: state.kind || 'graph', series: [], props: {} };
  if (!(state.hidden instanceof Set)) state.hidden = new Set();
  let hidden = state.hidden;
  let zoom = state.zoom || null;
  const setZoom = (next) => {
    zoom = next;
    state.zoom = next;
  };
  let hover = null;     // { x, y } : le pointeur, dans le tracé
  let drag = null;      // { x0, y0, x1, y1 } : le rectangle tiré
  let geom = null;
  let scale = null;     // { px, py }
  let pending = 0;
  let legendKey = '';

  const size = () => ({ W: plot.clientWidth, H: plot.clientHeight });

  // L'échelle à laquelle la page montre ce graphe (0.62 : la fenêtre d'un programme met sa zone à l'échelle) : ce qu'il
  // mesure à l'écran, rapporté à ce qu'il mesure sur la feuille. Le canevas se dessine avec autant de pixels qu'il en
  // montre, et le pointeur se lit dans les pixels de la feuille.
  const viewScale = () => {
    const r = plot.getBoundingClientRect();
    const k = plot.offsetWidth > 0 && r.width > 0 ? r.width / plot.offsetWidth : 1;
    return Math.abs(k - 1) < 0.002 ? 1 : k;
  };

  function fit(canvas, W, H) {
    const ratio = (window.devicePixelRatio || 1) * viewScale();
    const w = Math.max(1, Math.round(W * ratio));
    const hgt = Math.max(1, Math.round(H * ratio));
    if (canvas.width !== w || canvas.height !== hgt) {
      canvas.width = w;
      canvas.height = hgt;
    }
    const ctx = canvas.getContext('2d');
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    return ctx;
  }

  function draw() {
    pending = 0;
    const { W, H } = size();
    if (W < 30 || H < 30) return;
    const ctx = fit(base, W, H);
    drawLegend();   // ses couleurs, lues une fois le graphe dans sa page
    const c = colors(root);
    geom = layout(ctx, W, H, data, hidden, zoom, c.family);
    scale = paint(ctx, geom, data, hidden, c);
    const shown = data.series.filter((s, k) => !hidden.has(k));
    const points = shown.reduce((sum, s) => sum + s.y.length, 0);
    none.hidden = points > 0;
    auto.hidden = !zoom;
    root.dataset.kind = data.kind;
    root.dataset.curves = String(shown.length);
    root.dataset.points = String(points);
    root.dataset.view = [geom.xa, geom.xb, geom.ya, geom.yb].map((v) => Number(v.toPrecision(12))).join(',');
    root.dataset.plot = [geom.left, geom.top, geom.plotW, geom.plotH].map((v) => Math.round(v)).join(',');
    root.dataset.zoomed = zoom ? '1' : '';
    base.setAttribute('aria-label', `${data.kind === 'chart' ? 'Graphe déroulant' : data.kind === 'xy' ? 'Graphe XY' : 'Graphe'} : ${shown.length} courbe${shown.length > 1 ? 's' : ''}, ${points} point${points > 1 ? 's' : ''}`);
    drawOver();
  }

  function schedule() {
    if (!pending) pending = requestAnimationFrame(draw);
  }

  // --- La légende : dès deux courbes. Un clic cache ou remontre la sienne. --------------------------------------------
  function drawLegend() {
    const names = data.series.map((s, k) => s.name || `courbe ${k + 1}`);
    const dark = colors(root).dark;
    const key = JSON.stringify([names, [...hidden], data.props.plot, dark]);
    if (key === legendKey) return;
    legendKey = key;
    legend.replaceChildren();
    legend.hidden = data.series.length < 2;
    if (legend.hidden) return;
    const pointsOnly = data.props.plot === 'points';
    names.slice(0, 8).forEach((name, k) => {
      const sample = h('i', { class: 'fg-swatch' + (pointsOnly ? ' dot' : '') });
      sample.style.background = colorOf(k, dark);
      const label = h('span', {});
      label.textContent = name;
      const button = h('button', {
        type: 'button', class: 'fg-key' + (hidden.has(k) ? ' off' : ''), 'aria-pressed': String(!hidden.has(k)),
        title: hidden.has(k) ? 'Montrer cette courbe' : 'Cacher cette courbe',
        onclick: () => {
          if (hidden.has(k)) hidden.delete(k);
          else hidden.add(k);
          drawLegend();
          schedule();
        },
      }, sample, label);
      legend.append(button);
    });
    if (names.length > 8) legend.append(h('span', { class: 'fg-more' }, `+ ${names.length - 8} autre${names.length > 9 ? 's' : ''}, en gris`));
  }

  // --- Sous le pointeur ----------------------------------------------------------------------------------------------
  function drawOver() {
    const { W, H } = size();
    if (W < 30 || H < 30 || !geom) return;
    const ctx = fit(over, W, H);
    ctx.clearRect(0, 0, W, H);
    tip.hidden = true;
    const { left, top, plotW, plotH, xa, xb } = geom;
    const c = colors(root);
    const tint = (k) => colorOf(k, c.dark);
    if (drag) {
      const x = Math.min(drag.x0, drag.x1);
      const y = Math.min(drag.y0, drag.y1);
      ctx.fillStyle = 'rgba(255, 210, 63, 0.22)';
      ctx.strokeStyle = '#b8930f';
      ctx.lineWidth = 1;
      ctx.fillRect(x, y, Math.abs(drag.x1 - drag.x0), Math.abs(drag.y1 - drag.y0));
      ctx.strokeRect(Math.round(x) + 0.5, Math.round(y) + 0.5, Math.abs(drag.x1 - drag.x0), Math.abs(drag.y1 - drag.y0));
      return;
    }
    if (!hover || !scale) return;
    const shown = data.series.map((s, k) => ({ s, k })).filter((e) => !hidden.has(e.k) && e.s.y.length);
    if (!shown.length) return;
    const rows = [];
    let head = '';
    let anchor = hover.x;
    const ring = (x, y, color) => {
      if (x < left - 1 || x > left + plotW + 1 || y < top - 1 || y > top + plotH + 1) return;
      ctx.beginPath();
      ctx.arc(x, y, 4, 0, Math.PI * 2);
      ctx.fillStyle = color;
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = c.paper;
      ctx.stroke();
    };
    if (data.kind === 'xy') {
      const best = nearestPoint(shown.map((e) => e.s), scale.px, scale.py, hover.x, hover.y);
      if (!best || best.d2 > 30 * 30) return;
      const e = shown[best.series];
      const x = xAt(e.s, best.index);
      const y = e.s.y[best.index];
      ring(scale.px(x), scale.py(y), tint(e.k));
      anchor = scale.px(x);
      head = e.s.name || '';
      rows.push({ color: tint(e.k), value: readText(x), name: data.props.xLabel || 'x' }, { color: tint(e.k), value: readText(y), name: data.props.yLabel || 'y' });
    } else {
      // Le trait suit l'abscisse du point le plus proche de la première courbe ; chaque courbe donne sa valeur la plus proche.
      const x = xa + ((hover.x - left) / plotW) * (xb - xa);
      const first = shown[0];
      const at = xAt(first.s, nearestIndex(first.s, x));
      if (!Number.isFinite(at)) return;
      anchor = scale.px(at);
      if (anchor >= left - 1 && anchor <= left + plotW + 1) {
        ctx.strokeStyle = c.slate;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(Math.round(anchor) + 0.5, top);
        ctx.lineTo(Math.round(anchor) + 0.5, top + plotH);
        ctx.stroke();
      }
      head = `${data.props.xLabel || (data.kind === 'chart' ? 'point' : 'x')} = ${readText(at)}`;
      for (const e of shown) {
        const i = nearestIndex(e.s, at);
        const y = e.s.y[i];
        if (Number.isFinite(y)) ring(scale.px(xAt(e.s, i)), scale.py(y), tint(e.k));
        rows.push({ color: tint(e.k), value: readText(y), name: e.s.name || (shown.length > 1 ? `courbe ${e.k + 1}` : data.props.yLabel || '') });
      }
    }
    // L'étiquette : la valeur d'abord, le nom ensuite ; à droite du trait, à gauche s'il n'y a pas la place.
    tip.replaceChildren();
    if (head) {
      const line = h('div', { class: 'fg-tip-head' });
      line.textContent = head;
      tip.append(line);
    }
    for (const r of rows.slice(0, 9)) {
      const key = h('i', {});
      key.style.background = r.color;
      const value = h('b', {});
      value.textContent = r.value;
      const name = h('span', {});
      name.textContent = r.name;
      tip.append(h('div', { class: 'fg-tip-row' }, key, value, name));
    }
    if (rows.length > 9) tip.append(h('div', { class: 'fg-tip-head' }, `et ${rows.length - 9} autres`));
    tip.hidden = false;
    const tw = tip.offsetWidth;
    const th = tip.offsetHeight;
    const tx = anchor + 12 + tw > W ? anchor - 12 - tw : anchor + 12;
    tip.style.left = Math.max(0, tx) + 'px';
    tip.style.top = Math.max(0, Math.min(H - th, hover.y - th / 2)) + 'px';
  }

  const inPlot = (x, y) => geom && x >= geom.left && x <= geom.left + geom.plotW && y >= geom.top && y <= geom.top + geom.plotH;
  const local = (e) => {
    const r = plot.getBoundingClientRect();
    const k = viewScale();
    return { x: (e.clientX - r.left) / k, y: (e.clientY - r.top) / k };
  };

  plot.addEventListener('pointermove', (e) => {
    const p = local(e);
    if (drag) {
      drag.x1 = Math.min(geom.left + geom.plotW, Math.max(geom.left, p.x));
      drag.y1 = Math.min(geom.top + geom.plotH, Math.max(geom.top, p.y));
    } else hover = inPlot(p.x, p.y) ? p : null;
    drawOver();
  });
  plot.addEventListener('pointerleave', () => {
    if (drag) return;
    hover = null;
    drawOver();
  });
  plot.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || e.target === auto) return;
    const p = local(e);
    if (!inPlot(p.x, p.y)) return;
    drag = { x0: p.x, y0: p.y, x1: p.x, y1: p.y };
    plot.setPointerCapture(e.pointerId);
  });
  const release = (e) => {
    if (!drag) return;
    const d = drag;
    drag = null;
    if (plot.hasPointerCapture?.(e.pointerId)) plot.releasePointerCapture(e.pointerId);
    const w = Math.abs(d.x1 - d.x0);
    const hgt = Math.abs(d.y1 - d.y0);
    // Un rectangle agrandit ce qu'il entoure ; un trait presque horizontal, l'axe X seul ; presque vertical, l'axe Y seul.
    if (e.type === 'pointerup' && (w >= 8 || hgt >= 8)) {
      const { left, top, plotW, plotH, xa, xb, ya, yb } = geom;
      const fx = (x) => xa + ((x - left) / plotW) * (xb - xa);
      const fy = (y) => ya + ((top + plotH - y) / plotH) * (yb - ya);
      const next = { xa, xb, ya, yb };
      if (w >= 8) {
        next.xa = fx(Math.min(d.x0, d.x1));
        next.xb = fx(Math.max(d.x0, d.x1));
      }
      if (hgt >= 8) {
        next.ya = fy(Math.max(d.y0, d.y1));
        next.yb = fy(Math.min(d.y0, d.y1));
      }
      if (next.xb > next.xa && next.yb > next.ya) setZoom(next);
      schedule();
    }
    drawOver();
  };
  plot.addEventListener('pointerup', release);
  plot.addEventListener('pointercancel', release);
  const reset = () => {
    if (!zoom) return;
    setZoom(null);
    schedule();
  };
  plot.addEventListener('dblclick', reset);
  auto.addEventListener('click', reset);
  if (typeof ResizeObserver === 'function') new ResizeObserver(schedule).observe(plot);
  root.addEventListener('fl-redraw', schedule);   // la page a changé d'échelle : le canevas reprend ses pixels
  root.addEventListener('fl-theme', () => {       // le thème a changé : le tracé et la légende reprennent ses couleurs
    palettes.delete(root);
    drawLegend();
    schedule();
  });

  return {
    root,
    // De nouvelles courbes, de nouveaux réglages. Le zoom tient tant que le graphe reste du même genre.
    update(next) {
      if (state.kind && next.kind !== state.kind) setZoom(null);
      state.kind = next.kind;
      // Une courbe cachée qui n'existe plus n'est plus cachée : celle qui prendrait son rang se verrait.
      for (const k of [...hidden]) {
        if (k >= next.series.length && next.series.length > 0) hidden.delete(k);
      }
      data = { kind: next.kind, series: next.series, props: next.props || {} };
      drawLegend();
      schedule();
    },
    // Revenir à l'échelle automatique.
    auto: reset,
    zoomed: () => !!zoom,
    // Les valeurs des courbes montrées, en colonnes.
    text: () => tableText(data.series.filter((s, k) => !hidden.has(k)), data.props.xLabel || (data.kind === 'chart' ? 'point' : 'x')),
    // L'image du graphe (PNG), avec sa légende : une adresse « data: ». Toujours aux couleurs du thème clair, sur fond
    // blanc : elle part dans un document.
    image(title = '') {
      const { W, H } = size();
      const names = data.series.map((s, k) => s.name || `courbe ${k + 1}`).filter((n, k) => !hidden.has(k));
      const keys = data.series.map((s, k) => k).filter((k) => !hidden.has(k));
      const headH = (title ? 20 : 0) + (names.length > 1 ? 18 : 0);
      const canvas = document.createElement('canvas');
      const ratio = 2;
      canvas.width = Math.round(W * ratio);
      canvas.height = Math.round((H + headH) * ratio);
      const ctx = canvas.getContext('2d');
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
      ctx.fillStyle = CLAIR.paper;
      ctx.fillRect(0, 0, W, H + headH);
      ctx.textBaseline = 'middle';
      if (title) {
        ctx.font = font(12, '600');
        ctx.fillStyle = CLAIR.ink;
        ctx.fillText(title, 8, 11);
      }
      if (names.length > 1) {
        ctx.font = font(11);
        let x = 8;
        const y = (title ? 20 : 0) + 9;
        names.slice(0, 8).forEach((name, i) => {
          ctx.fillStyle = colorOf(keys[i]);
          ctx.fillRect(x, y - 1.5, 14, 3);
          ctx.fillStyle = CLAIR.ink2;
          ctx.fillText(name, x + 18, y);
          x += 18 + ctx.measureText(name).width + 14;
        });
      }
      ctx.translate(0, headH);
      const g = layout(ctx, W, H, data, hidden, zoom);
      paint(ctx, g, data, hidden, CLAIR);
      return canvas.toDataURL('image/png');
    },
  };
}
