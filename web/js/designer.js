// designer.js — l'éditeur de la vue web d'un projet (« UI designer ») : sa palette, son canevas, et la fiche de ce qu'on y
// choisit.
//
// L'onglet « Vue web » montre le modèle de la vue (ihm/<vue>/vue.ihm.json) : à gauche, les variables du VI principal,
// les variables globales du projet et les éléments qu'on peut poser ; au milieu, la fenêtre du programme, où ils se posent, se déplacent et se
// redimensionnent ; à droite (inspector.js), la fiche de la fenêtre ou de l'élément choisi. Le canevas est dessiné par le
// code qui dessine la vue dans le programme (viewsheet.js) : ce qu'on voit ici est ce que la fenêtre montrera, aux valeurs
// près. Comme un VI, le modèle se modifie, s'annule (Ctrl+Z) et s'enregistre (Ctrl+S, et avant chaque compilation) ;
// l'onglet « Erreurs » en parle avant même qu'il soit enregistré.
//
// Ce que la page garde d'un onglet à l'autre est dans son objet (store.js, ViewPage) : son modèle, ses éléments choisis,
// son zoom.

import { h, s, put, snap, clamp, clone, scopeGlyph } from './util.js';
import {
  S, on, emit, proj, docs, activePage, projectInfo, projectType, reportError, reveal, viewLoaded, reloadView, changeView, undoView, saveView, closeTabs,
} from './store.js';
import { api } from './api.js';
import { field, textInput, select } from './fields.js';
import { showMenu, toast } from './dialogs.js';
import { helpButton } from './help.js';
import { GRID, rectOf, initialOf } from './sheet.js';
import { ACTIONS, WHENS, isLatch, isPlot, defaultPlot, onPanel, actionOf, actionsFor } from './elements.js';
import { isSignal } from './plot.js';
import { splitType, isIntBase, isFloatBase, isEnum, isCluster, isDict, typeLabel, typeAbbr, typeClass } from './types.js';
import { FORMS, DECORS, isDecor, viewItems, drawView, roleIn, roleChosen, variableOf, formsFor, nameOf, moreChoices, moreOf, sizeOf } from './viewsheet.js';

let root = null;        // #page
let ui = null;          // ce qui est construit une fois : la barre, la palette, le canevas
let shown = null;       // la page montrée
let els = new Map();    // nom de l'élément -> { it, box, handle }
let drawn = '';         // ce qui était dessiné : rien n'est refait si rien n'a changé
let listed = '';        // de même pour la palette
let clip = [];          // ce que Ctrl+C a copié
const images = new Map();   // « projet, fichier, taille » -> l'adresse de l'image, lue par l'API

const DRAG = 'application/x-filaire-vue';
const ZOOMS = [['0.5', '50 %'], ['0.75', '75 %'], ['1', '100 %'], ['1.5', '150 %'], ['2', '200 %']];
// Ce que la palette propose : [forme, rôle] ; un élément posé d'ici n'est lié à rien, et se lie ensuite.
const CONTROLS = [['button', 'control'], ['switch', 'control'], ['check', 'control'], ['field', 'control'], ['slider', 'control'], ['text', 'control']];
const INDICATORS = [['led', 'indicator'], ['field', 'indicator'], ['bar', 'indicator'], ['text', 'indicator'], ['list', 'indicator'], ['chart', 'indicator'],
  ['graph', 'indicator'], ['xy', 'indicator']];
// Le début du nom d'un élément neuf : « bouton1 », « graphe2 »… C'est aussi son identifiant dans la page (« #bouton1 »).
const NAMES = {
  button: 'bouton', switch: 'interrupteur', check: 'case', led: 'voyant', field: 'champ', slider: 'glissiere', bar: 'barre', select: 'choix', text: 'texte',
  list: 'liste', group: 'groupe', chart: 'graphe', graph: 'graphe', xy: 'graphe', label: 'libelle', frame: 'cadre', image: 'image', html: 'bloc',
};
const IMAGES = /\.(png|jpe?g|gif|svg|webp|bmp|ico)$/i;

const mine = () => (activePage()?.kind === 'view' && activePage().loaded ? activePage() : null);
const fieldsOf = (page) => (name) => projectType(page.project, name)?.fields || [];
const zoomOf = (page) => (ZOOMS.some(([z]) => Number(z) === page.zoom) ? page.zoom : 1);
const itemsOf = (page) => (Array.isArray(page.model.items) ? page.model.items : []);
// La page de la vue est écrite à la main : le modèle la nomme, et le canevas n'a rien à dessiner.
const handWritten = (page) => !!page.model.page;
const windowOf = (page) => {
  const w = page.model.window || {};
  return { ...w, w: w.w > 0 ? w.w : 640, h: w.h > 0 ? w.h : 480 };
};

// ------------------------------------------------------------------------------------------------------------------
// Les variables du VI principal, et les variables globales du projet
// ------------------------------------------------------------------------------------------------------------------

// Celles que la vue peut montrer : les entrées, les sorties et les variables locales du VI principal, dans l'ordre où il
// les déclare, puis les variables globales du projet (« scope: 'global' »), dans le leur.
// Le document du VI fait foi s'il est ouvert, enregistré ou non ; sinon, son fichier. Leur type est celui que l'analyse
// a résolu ; leur rôle, celui que la vue leur donne (roleIn). Une globale dont l'identifiant est aussi celui d'une variable
// du VI principal n'y est pas : la fenêtre ne les distinguerait pas, et le cœur refuse de la lier.
function variablesOf(page) {
  const main = projectInfo(page.project)?.main;
  const doc = docs().find((d) => d.project === page.project && !d.cls && d.name === main);
  const analysed = proj(page.project).analysis?.vis?.[main]?.vars || {};
  const declared = doc ? doc.variables : page.declared;
  const list = [];
  for (const v of declared) {
    if (!['in', 'out', 'inout', 'local'].includes(v.scope)) continue;
    const type = analysed[v.id]?.type || v.type;
    if (!onPanel(type)) continue;
    const item = { id: v.id, name: v.name, scope: v.scope, type, default: v.default, base: v.base };
    item.role = roleIn(page.model, item);
    list.push(item);
  }
  for (const g of projectInfo(page.project)?.globals || []) {
    if (!onPanel(g.type) || declared.some((v) => v.id === g.id)) continue;
    const item = { id: g.id, name: g.name, scope: 'global', type: g.type, default: g.default, base: g.base };
    if (g.const) item.const = true;
    item.role = roleIn(page.model, item);
    list.push(item);
  }
  return list;
}

const isGlobal = (v) => v.scope === 'global';
// Le projet a des variables globales : ce que l'éditeur dit d'une variable introuvable parle alors d'elles aussi.
const hasGlobals = (page) => (projectInfo(page.project)?.globals || []).length > 0;
const SCOPES = { in: 'entrée du VI', out: 'sortie du VI', inout: 'entrée et sortie du VI', local: 'variable locale', global: 'variable globale du projet' };
// Ce qu'est une variable, en un mot, dans la liste d'une fiche.
const scopeWord = (v) => (isGlobal(v) ? (v.const ? 'constante du projet' : 'globale') : v.scope === 'local' ? 'locale' : v.scope === 'out' ? 'sortie' : 'entrée');
// Le signe de sa portée, comme dans l'arbre et sur le diagramme ; une variable locale, qui n'en a pas, a un point.
const scopeSign = (scope) => (scope === 'local' ? s('svg', { class: 'glyph', viewBox: '-0.5 -0.5 12 12', width: 11, height: 11, 'aria-hidden': 'true' }, s('path', { d: 'M5.5 3a2.5 2.5 0 1 0 0.01 0z' }))
  : scopeGlyph(scope, 11));
// Celui d'une variable : une constante du projet a le sien.
const signOf = (v) => scopeSign(isGlobal(v) && v.const ? 'const' : v.scope);

// ------------------------------------------------------------------------------------------------------------------
// Modifier le modèle
// ------------------------------------------------------------------------------------------------------------------

function freeName(model, kind, control) {
  const taken = new Set((model.items || []).map((it) => it.id));
  const stem = kind === 'field' && !control ? 'afficheur' : NAMES[kind] || 'element';
  for (let k = 1; ; k++) {
    if (!taken.has(stem + k)) return stem + k;
  }
}

// Ce que le canevas montre de la fenêtre du programme, en pixels du modèle : toute la fenêtre tant qu'il n'est pas à l'écran.
function visiblePart(page) {
  const win = windowOf(page);
  if (!ui || !ui.sheet.isConnected) return { x: 0, y: 0, w: win.w, h: win.h };
  const zoom = zoomOf(page);
  const sheet = ui.sheet.getBoundingClientRect();
  const view = ui.scroll.getBoundingClientRect();
  const x0 = clamp((view.left - sheet.left) / zoom, 0, win.w);
  const y0 = clamp((view.top - sheet.top) / zoom, 0, win.h);
  return { x: x0, y: y0, w: clamp((view.right - sheet.left) / zoom, 0, win.w) - x0, h: clamp((view.bottom - sheet.top) / zoom, 0, win.h) - y0 };
}

// Une place libre dans la fenêtre pour un élément de cette taille, de haut en bas puis de gauche à droite : d'abord dans
// ce que le canevas en montre, pour que l'élément posé se voie ; à défaut ailleurs ; à défaut, en cascade.
function freePlace(page, size) {
  const win = windowOf(page);
  const w = size.w || 150;
  const tall = size.h || 52;
  const taken = [...els.values()].map((e) => rectOf(e.box));
  const free = (x, y) => !taken.some((r) => x < r.x + r.w + GRID && x + w + GRID > r.x && y < r.y + r.h + GRID && y + tall + GRID > r.y);
  const search = (zone) => {
    const up = (v) => Math.max(2 * GRID, Math.ceil(v / GRID) * GRID);
    for (let x = up(zone.x); x + w <= zone.x + zone.w - GRID; x += 2 * GRID) {
      for (let y = up(zone.y); y + tall <= zone.y + zone.h - GRID; y += GRID) {
        if (free(x, y)) return { x, y };
      }
    }
    return null;
  };
  const k = itemsOf(page).length % 12;
  return search(visiblePart(page)) || search({ x: 0, y: 0, w: win.w, h: win.h }) || { x: 2 * GRID + k * GRID, y: 2 * GRID + k * GRID };
}

// Pose un élément : une forme de la palette ({ kind, role }), ou une variable ({ var }), qui arrive sous la forme qui lui
// convient. at : où ; à défaut, à une place libre. L'élément posé est choisi.
function addItem(page, spec, at = null) {
  if (handWritten(page)) return;
  const fields = fieldsOf(page);
  changeView(page, (m) => {
    if (!Array.isArray(m.items)) m.items = [];
    let item;
    let probe;
    if (spec.var) {
      const v = variablesOf(page).find((x) => x.id === spec.var);
      if (!v) return;
      const control = v.role === 'control';
      const kind = formsFor(v.type, control, fields)[0][0];
      item = { id: freeName(m, kind, control), kind, var: v.id };
      if (roleChosen(v) && control) item.role = 'control';
      probe = { type: v.type, control, style: kind, props: item };
    } else {
      if (!(spec.kind in FORMS) && !isDecor(spec.kind)) return;
      const control = spec.role === 'control';
      item = { id: freeName(m, spec.kind, control), kind: spec.kind };
      if (!isDecor(spec.kind)) item.role = control ? 'control' : 'indicator';
      if (spec.kind === 'label') item.text = 'Texte';
      if (spec.kind === 'html') item.html = '<p>Bloc de <b>HTML</b></p>';
      probe = viewItems([{ ...item, x: 0, y: 0 }], [], fields)[0];
    }
    const size = probe ? sizeOf(probe) : { w: 150, h: 0 };
    const place = at ? { x: Math.max(0, snap(at.x - (size.w || 150) / 2, GRID)), y: Math.max(0, snap(at.y - 20, GRID)) } : freePlace(page, size);
    item.x = place.x;
    item.y = place.y;
    m.items.push(item);
    page.goto = item.id;   // choisi, et amené à l'écran s'il n'y est pas
  });
}

// Lie un élément à une variable : il prend, s'il le faut, la forme qui lui convient.
function bindItem(page, key, varId) {
  const fields = fieldsOf(page);
  changeView(page, (m) => {
    const item = (m.items || []).find((x) => x.id === key);
    if (!item || isDecor(item.kind)) return;
    if (!varId) {
      delete item.var;
      return;
    }
    const v = variablesOf(page).find((x) => x.id === varId);
    if (!v) return;
    // Une variable locale, une variable globale que rien ne montre encore prend le rôle de l'élément ; une autre garde le sien.
    const fresh = roleChosen(v) && !(m.items || []).some((x) => x !== item && !isDecor(x.kind) && variableOf([v], x.var))
      && !(m.vars || []).some((x) => variableOf([v], x.var));
    const control = fresh ? item.role === 'control' : v.role === 'control';
    item.var = v.id;
    if (roleChosen(v)) item.role = control ? 'control' : 'indicator';
    else delete item.role;
    const forms = formsFor(v.type, control, fields).map(([id]) => id);
    if (!forms.includes(item.kind)) {
      item.kind = forms[0];
      delete item.w;
      delete item.h;
    }
  });
}

function patchItem(page, key, patch) {
  changeView(page, (m) => {
    const item = (m.items || []).find((x) => x.id === key);
    if (!item) return;
    for (const [k, v] of Object.entries(patch)) {
      if (v === null || v === undefined || v === '') delete item[k];
      else item[k] = v;
    }
  });
}

function removeItems(page, keys) {
  const gone = new Set(keys);
  changeView(page, (m) => {
    m.items = (m.items || []).filter((it) => !gone.has(it.id));
    page.sel = new Set([...page.sel].filter((k) => !gone.has(k)));
  });
}

// Recopie des éléments, décalés, sous des noms libres ; les copies sont choisies.
function pasteItems(page, items, shift = 2 * GRID) {
  if (!items.length || handWritten(page)) return;
  const vars = variablesOf(page);
  changeView(page, (m) => {
    if (!Array.isArray(m.items)) m.items = [];
    const made = [];
    for (const src of items) {
      const item = clone(src);
      // Son nom dit ce qu'il est : un champ qui se règle est un « champ », celui qui se lit un « afficheur ».
      const v = isDecor(item.kind) ? null : variableOf(vars, item.var);
      item.id = freeName(m, item.kind, v ? v.role === 'control' : item.role === 'control');
      item.x = (Number(item.x) || 0) + shift;
      item.y = (Number(item.y) || 0) + shift;
      m.items.push(item);
      made.push(item.id);
    }
    page.sel = new Set(made);
  });
}

const chosenItems = (page) => itemsOf(page).filter((it) => page.sel.has(it.id));

// Devant (au-dessus des autres) ou derrière : le modèle se dessine dans l'ordre, le dernier dessus.
function reorder(page, keys, front) {
  const moved = new Set(keys);
  changeView(page, (m) => {
    const picked = (m.items || []).filter((it) => moved.has(it.id));
    const rest = (m.items || []).filter((it) => !moved.has(it.id));
    m.items = front ? [...rest, ...picked] : [...picked, ...rest];
  });
}

// Les quatre bords où des éléments s'alignent, dans l'ordre des menus.
const SIDES = [['left', 'À gauche'], ['right', 'À droite'], ['top', 'En haut'], ['bottom', 'En bas']];

function align(page, side) {
  const rects = [...page.sel].map((k) => els.get(k)).filter(Boolean).map((e) => ({ key: e.it.key, ...rectOf(e.box) }));
  if (rects.length < 2) return;
  const left = Math.min(...rects.map((r) => r.x));
  const top = Math.min(...rects.map((r) => r.y));
  const right = Math.max(...rects.map((r) => r.x + r.w));
  const bottom = Math.max(...rects.map((r) => r.y + r.h));
  changeView(page, (m) => {
    for (const r of rects) {
      const item = m.items.find((x) => x.id === r.key);
      if (!item) continue;
      if (side === 'left') item.x = left;
      else if (side === 'right') item.x = Math.max(0, right - r.w);
      else if (side === 'top') item.y = top;
      else item.y = Math.max(0, bottom - r.h);
    }
  });
}

// Un élément pour chaque entrée et chaque sortie du VI principal que rien ne montre encore : les commandes à gauche, les
// indicateurs à droite, comme sur une face-avant.
function addAll(page) {
  if (handWritten(page)) return;
  const fields = fieldsOf(page);
  const vars = variablesOf(page);
  const win = windowOf(page);
  changeView(page, (m) => {
    if (!Array.isArray(m.items)) m.items = [];
    const seen = new Set(m.items.filter((it) => !isDecor(it.kind)).map((it) => variableOf(vars, it.var)?.id).filter(Boolean));
    const bottom = (control) => Math.max(0, ...[...els.values()].map((e) => rectOf(e.box)).filter((r) => (r.x < win.w / 2) === control).map((r) => r.y + r.h));
    const next = { true: snap(bottom(true) + 2 * GRID, GRID), false: snap(bottom(false) + 2 * GRID, GRID) };
    const made = [];
    for (const v of vars) {
      if (v.scope === 'local' || isGlobal(v) || seen.has(v.id)) continue;
      const control = v.role === 'control';
      const kind = formsFor(v.type, control, fields)[0][0];
      const item = { id: freeName(m, kind, control), kind, var: v.id };
      const size = sizeOf({ type: v.type, control, style: kind, props: item });
      item.x = control ? 40 : Math.max(40, snap(win.w / 2 + 20, GRID));
      item.y = next[String(control)];
      next[String(control)] = snap(item.y + (size.h || 52) + 2 * GRID, GRID);
      m.items.push(item);
      made.push(item.id);
    }
    if (made.length) page.sel = new Set(made);
    else {
      toast(vars.some((v) => v.scope !== 'local' && !isGlobal(v)) ? 'Chaque entrée et chaque sortie du VI principal a déjà son élément dans la vue.'
        : 'Le VI principal n\'a ni entrée ni sortie : donnez-lui des variables sur son diagramme, elles viendront dans la palette.', 'info', 6000);
    }
  });
}

// Le nom d'un élément, tel que le cœur l'admet (src/view.cpp, isItemName).
const NAME = /^[A-Za-z][A-Za-z0-9_-]{0,39}$/;

function renameItem(page, key, wanted) {
  const name = wanted.trim();
  if (name === key) return;
  const problem = !NAME.test(name) || /^filaire/i.test(name) ? 'Un nom d\'élément : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire ».'
    : itemsOf(page).some((it) => it.id === name) ? `Un autre élément porte déjà le nom « ${name} ».` : '';
  if (problem) {
    toast(problem, 'error');
    emit('selection');   // le champ reprend le nom de l'élément
    return;
  }
  changeView(page, (m) => {
    const item = (m.items || []).find((x) => x.id === key);
    if (!item) return;
    item.id = name;
    page.sel = new Set([...page.sel].map((k) => (k === key ? name : k)));
  });
}

function setWindow(page, patch) {
  changeView(page, (m) => {
    const w = { ...(m.window || {}) };
    for (const [k, v] of Object.entries(patch)) {
      if (v === null || v === undefined || v === '') delete w[k];
      else w[k] = v;
    }
    m.window = w;
  });
}

// ------------------------------------------------------------------------------------------------------------------
// Les fichiers de la vue
// ------------------------------------------------------------------------------------------------------------------

// Un nom de fichier que la vue admet : sans accent ni espace (le programme sert ses fichiers par leur nom exact).
function plainName(name) {
  const dot = name.lastIndexOf('.');
  const clean = (text) => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[^A-Za-z0-9_-]+/g, '-').replace(/^-+|-+$/g, '');
  return (clean(dot > 0 ? name.slice(0, dot) : name) || 'image') + (dot > 0 ? '.' + clean(name.slice(dot + 1)).toLowerCase() : '');
}

// Demande une image, la range dans le dossier de la vue, et rend son nom ; rien si l'on renonce.
function pickImage(page) {
  return new Promise((done) => {
    const input = h('input', { type: 'file', accept: 'image/png,image/jpeg,image/gif,image/svg+xml,image/webp,image/bmp,image/x-icon,.ico', dataset: { key: 'vd-file' }, hidden: true });
    input.addEventListener('change', async () => {
      const file = input.files?.[0];
      input.remove();
      if (!file) {
        done(null);
        return;
      }
      try {
        const res = await api.addViewFile(page.project, plainName(file.name), await file.arrayBuffer());
        await reloadView(page, true);
        done(res.name);
      } catch (err) {
        reportError(err);
        done(null);
      }
    });
    input.addEventListener('cancel', () => {
      input.remove();
      done(null);
    });
    document.body.append(input);
    input.click();
  });
}

async function importImage(page, key = null, at = null) {
  const name = await pickImage(page);
  if (!name) return;
  if (key) {
    patchItem(page, key, { src: name });
    return;
  }
  changeView(page, (m) => {
    if (!Array.isArray(m.items)) m.items = [];
    const item = { id: freeName(m, 'image'), kind: 'image', src: name };
    const place = at ? { x: Math.max(0, snap(at.x, GRID)), y: Math.max(0, snap(at.y, GRID)) } : freePlace(page, { w: 120, h: 80 });
    item.x = place.x;
    item.y = place.y;
    m.items.push(item);
    page.sel = new Set([item.id]);
  });
}

// Les images du canevas : l'API ne se lit qu'avec le jeton de la page, qu'une balise <img> ne sait pas donner. Chacune
// est lue une fois, et gardée tant que son fichier ne change pas de taille.
function loadImages(page) {
  for (const img of ui.sheet.querySelectorAll('img.fd-image[data-file]')) {
    const name = img.dataset.file;
    const size = page.files.find((f) => f.path === name)?.size;
    if (size === undefined) {
      img.alt = `${name} : absent du dossier de la vue`;
      continue;
    }
    const key = JSON.stringify([page.project, name, size]);
    if (!images.has(key)) images.set(key, api.viewFile(page.project, name).then((blob) => URL.createObjectURL(blob)).catch(() => ''));
    images.get(key).then((url) => {
      if (url && img.isConnected) img.src = url;
    });
  }
}

// Un bloc de HTML, sur le canevas : dans un cadre à part, où rien ne s'exécute et d'où rien ne sort. Dans le programme,
// c'est la page elle-même qui le porte. Ses scripts ne tournent ni là-bas (un HTML posé par innerHTML ne les lance pas) ni
// ici (le cadre les interdit), et rien ne s'y charge d'ailleurs — ni image du dossier de la vue, ni feuille de style : le
// cadre le refuserait. Ce qu'il refuserait en est retiré d'abord, pour que le navigateur ne s'en plaigne pas à la console :
// les scripts et les gestionnaires « on… », ce qui charge un autre document, l'adresse d'une image (sa place reste, avec
// son texte de remplacement).
function frameHtml(node, text) {
  const inert = document.createElement('template');
  inert.innerHTML = text;
  for (const gone of inert.content.querySelectorAll('script, link, meta, base, iframe, frame, object, embed')) gone.remove();
  for (const el of inert.content.querySelectorAll('*')) {
    for (const a of [...el.attributes]) {
      if (/^on/i.test(a.name) || (['src', 'srcset', 'poster'].includes(a.name.toLowerCase()) && !/^data:/i.test(a.value.trim()))) el.removeAttribute(a.name);
    }
  }
  const frame = h('iframe', { class: 'vd-html', sandbox: '', tabindex: '-1', title: 'Bloc de HTML' });
  frame.srcdoc = '<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:">'
    + '<style>html,body{margin:0;overflow:hidden;font:13px/1.4 Bahnschrift,"DIN Alternate","Segoe UI",system-ui,sans-serif;color:#18222e}</style>' + inert.innerHTML;
  node.append(frame);
}

// ------------------------------------------------------------------------------------------------------------------
// Le dessin
// ------------------------------------------------------------------------------------------------------------------

export function initDesigner() {
  root = document.getElementById('page');
  for (const evt of ['active', 'analysis', 'state', 'doc']) on(evt, () => render());
  on('view', (page) => {
    if (page !== activePage()) return;
    render();
    emit('selection');   // la fiche suit le modèle
  });
  // Le VI principal vient d'être enregistré : ce que son fichier déclare a pu changer.
  on('doc-saved', (doc) => {
    for (const page of S.tabs) {
      if (page.kind === 'view' && page.loaded && page.project === doc?.project && projectInfo(page.project)?.main === doc.name) reloadView(page, true);
    }
  });
  // Le projet n'a plus de vue web (son IHM a changé) : l'onglet n'a plus rien à modifier.
  on('state', () => {
    const gone = S.tabs.filter((t) => t.kind === 'view' && projectInfo(t.project) && projectInfo(t.project).ihm !== 'web');
    if (gone.length) closeTabs(gone);
  });
  // Un fichier ajouté au dossier de la vue, un modèle changé par un autre programme : relus au retour dans la fenêtre.
  window.addEventListener('focus', () => {
    for (const page of S.tabs) if (page.kind === 'view' && page.loaded) reloadView(page, true);
  });
}

function build() {
  const bar = h('div', { class: 'vd-bar' });
  const side = h('div', { class: 'vd-side scroll' });
  const sheet = h('div', { class: 'face-sheet editing vd-sheet', tabindex: '0' });
  const grip = h('span', { class: 'face-zone-grip se vd-grip', title: 'Faire glisser pour changer la taille de la fenêtre' });
  const tag = h('div', { class: 'vd-tag' });
  const win = h('div', { class: 'vd-window' }, sheet, grip);
  const note = h('div', { class: 'vd-hand' });
  const stage = h('div', { class: 'vd-stage' }, win, tag);
  const scroll = h('div', { class: 'vd-scroll' }, stage, note);
  scroll.addEventListener('pointerdown', onDown);
  scroll.addEventListener('contextmenu', onContext);
  scroll.addEventListener('dragover', (e) => {
    if (shown && !handWritten(shown) && e.dataTransfer.types.includes(DRAG)) {
      e.preventDefault();
      e.dataTransfer.dropEffect = 'copy';
    }
  });
  scroll.addEventListener('drop', onDrop);
  grip.addEventListener('pointerdown', dragWindow);
  return { root: h('div', { class: 'vd' }, bar, side, scroll), bar, side, scroll, stage, win, sheet, tag, note };
}

function render(force = false) {
  const page = activePage();
  const here = page?.kind === 'view';
  root.classList.toggle('view', here);
  if (!here) {
    shown = null;
    drawn = '';
    listed = '';
    return;
  }
  if (!page.loaded) {
    shown = null;
    root.replaceChildren(h('p', { class: 'page-empty' }, page.error || 'Lecture de la vue…'));
    if (!page.error) viewLoaded(page);
    return;
  }
  if (!ui) ui = build();
  if (root.firstChild !== ui.root || root.childNodes.length !== 1) {
    root.replaceChildren(ui.root);
    drawn = '';
    listed = '';
  }
  if (shown !== page) {
    drawn = '';
    listed = '';
  }
  shown = page;
  // L'élément que nomme une erreur : il est choisi, et montré.
  let target = null;
  if (page.goto) {
    if (itemsOf(page).some((it) => it.id === page.goto)) {
      page.sel = new Set([page.goto]);
      target = page.goto;
    }
    page.goto = null;
  }
  renderBar();
  renderPalette();
  renderCanvas(force);
  if (target) {
    els.get(target)?.box.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    emit('selection');
  }
}

function renderBar() {
  const page = shown;
  const hand = handWritten(page);
  const count = page.sel.size;
  const button = (key, label, title, action, off = false) => h('button', { type: 'button', class: 'tb', dataset: { key }, title, disabled: off ? true : null, onclick: action }, label);
  ui.bar.replaceChildren(
    h('strong', { class: 'vd-title' }, 'Vue web'),
    helpButton('vueweb', 'la vue web et son éditeur'),
    button('vd-save', 'Enregistrer', 'Enregistrer le modèle de la vue (Ctrl+S) ; il l\'est aussi avant chaque compilation', () => saveView(page).catch(reportError), !page.dirty),
    h('span', { class: 'vd-sep' }),
    button('vd-all', 'Poser les entrées et les sorties', 'Un élément pour chaque entrée et chaque sortie du VI principal que la vue ne montre pas encore', () => addAll(page), hand),
    button('vd-front', 'Devant', 'Mettre les éléments choisis devant les autres', () => reorder(page, [...page.sel], true), hand || !count),
    button('vd-back', 'Derrière', 'Mettre les éléments choisis derrière les autres', () => reorder(page, [...page.sel], false), hand || !count),
    button('vd-align', 'Aligner…', 'Aligner les éléments choisis (deux au moins)', (e) => alignMenu(page, e.currentTarget), hand || count < 2),
    h('span', { class: 'vd-grow' }),
    h('label', { class: 'tb-field', title: 'L\'échelle du canevas ; celle de la fenêtre du programme n\'en dépend pas' },
      h('span', {}, 'Zoom'),
      select('vd-zoom', String(zoomOf(page)), ZOOMS, (v) => {
        page.zoom = Number(v);
        render(true);
      })),
    button('vd-folder', 'Dossier', `Ouvrir le dossier de la vue, ${page.dir} : ses images, sa feuille de style (perso.css), son script (perso.js)`,
      () => reveal('view', page.project).catch(reportError)));
}

function alignMenu(page, anchor) {
  const r = anchor.getBoundingClientRect();
  showMenu(r.left, r.bottom + 2, SIDES.map(([side, label]) => ({ label, action: () => align(page, side) })));
}

// Une ligne de la palette : un clic pose l'élément à une place libre, le glisser le pose où on le lâche.
function palRow(spec, sym, name, title, cls = '', badge = null) {
  const row = h('div', {
    class: 'pal-item vd-pal ' + cls, tabindex: '0', role: 'button', draggable: 'true', title,
    dataset: spec.var ? { var: spec.var } : { kind: spec.kind, role: spec.role || '' },
    onclick: () => shown && addItem(shown, spec),
    onkeydown: (e) => {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      e.preventDefault();
      if (shown) addItem(shown, spec);
    },
    ondragstart: (e) => {
      e.dataTransfer.setData(DRAG, JSON.stringify(spec));
      e.dataTransfer.effectAllowed = 'copy';
    },
  }, sym, h('span', { class: 'pal-name' }, name), badge);
  return row;
}

function renderPalette() {
  const page = shown;
  const hand = handWritten(page);
  const vars = variablesOf(page);
  const uses = new Map();
  for (const it of itemsOf(page)) {
    const v = isDecor(it.kind) ? null : variableOf(vars, it.var);
    if (v) uses.set(v.id, (uses.get(v.id) || 0) + 1);
  }
  const signature = JSON.stringify([page.project, hand, vars, [...uses]]);
  if (signature === listed) return;
  listed = signature;
  const kindRow = ([kind, role]) => palRow({ kind, role }, h('span', { class: 'pal-sym vd-sym vs-' + kind + (role === 'control' ? ' vd-control' : '') }), nameOf(kind, role === 'control'),
    `${nameOf(kind, role === 'control')} : cliquez pour le poser, ou glissez-le sur la fenêtre ; il se lie ensuite à une variable.`);
  const decorRow = (kind) => palRow({ kind }, h('span', { class: 'pal-sym vd-sym vs-' + kind }), DECORS[kind], {
    label: 'Un texte : un titre, une légende.', frame: 'Un cadre, qui réunit des éléments sous un titre.',
    image: 'Une image du dossier de la vue.', html: 'Un bloc de HTML, écrit à la main, à sa place dans la fenêtre.',
  }[kind]);
  ui.side.classList.toggle('off', hand);
  ui.side.replaceChildren();
  const own = vars.filter((v) => !isGlobal(v));
  const globals = vars.filter(isGlobal);
  const varRow = (v) => palRow({ var: v.id },
    h('span', { class: 'pal-sym vd-var ' + typeClass(v.type), title: typeLabel(v.type) }, signOf(v)),
    v.name,
    `« ${v.name} », ${v.const ? 'constante du projet' : SCOPES[v.scope]} (${typeLabel(v.type)}) : ${v.role === 'control' ? 'une commande' : 'un indicateur'}. Cliquez pour la montrer, ou glissez-la sur la fenêtre — sur un élément sans variable, elle s'y lie.`
    + (isGlobal(v) && !v.const ? ' Tous les VI du projet la lisent et l\'écrivent : la fenêtre la règle ou la montre, selon le rôle choisi dans la fiche.' : ''),
    uses.has(v.id) ? 'vd-used' : '', uses.has(v.id) ? h('span', { class: 'pal-count', title: 'Le nombre d\'éléments qui la montrent' }, String(uses.get(v.id))) : null);
  put(ui.side,
    h('div', { class: 'pal-sub' }, 'Variables du VI principal'),
    own.length ? own.map(varRow)
      : h('p', { class: 'vd-note' }, 'Le VI principal n\'a ni entrée, ni sortie, ni variable locale à montrer : donnez-lui des variables sur son diagramme.'),
    // Les globales du projet : un sous-VI montre une valeur, ou lit un réglage, sans passer par le VI principal.
    h('div', { class: 'pal-sub', dataset: { key: 'vd-globals' } }, 'Variables globales'),
    globals.length ? globals.map(varRow)
      : h('p', { class: 'vd-note', dataset: { key: 'vd-no-globals' } }, 'Le projet n\'a pas de variable globale à montrer : elles se déclarent dans sa page « Variables globales ».'),
    h('div', { class: 'pal-sub' }, 'Commandes'), CONTROLS.map(kindRow),
    h('div', { class: 'pal-sub' }, 'Indicateurs'), INDICATORS.map(kindRow),
    h('div', { class: 'pal-sub' }, 'Décor'), Object.keys(DECORS).map(decorRow));
}

function renderCanvas(force) {
  const page = shown;
  const hand = handWritten(page);
  const win = windowOf(page);
  const zoom = zoomOf(page);
  const vars = variablesOf(page);
  const fields = fieldsOf(page);
  // Ce dont dépend le dessin : les éléments, les variables et leurs types, la fenêtre, les types du projet, les fichiers.
  const signature = JSON.stringify([page.project, hand ? page.model.page : itemsOf(page), win.w, win.h, win.fit, zoom, vars, projectInfo(page.project)?.types, page.files]);
  if (!force && signature === drawn) {
    paintSelection();
    return;
  }
  drawn = signature;
  ui.root.classList.toggle('hand', hand);
  ui.note.hidden = !hand;
  ui.stage.hidden = hand;
  if (hand) {
    els = new Map();
    ui.sheet.replaceChildren();
    ui.note.replaceChildren(
      h('p', {}, h('strong', {}, 'La page de cette vue est écrite à la main.')),
      h('p', {}, `Le programme ouvre ${page.dir}/${page.model.page} dans sa fenêtre ; elle lit et règle les variables par filaire.js. Les réglages de la fenêtre sont dans la fiche, à droite.`),
      h('p', {}, 'Pour dessiner la vue ici, à la place de cette page, choisissez « Dessinée ici » dans la fiche. Le fichier de la page reste dans son dossier.'),
      h('div', { class: 'insp-actions' },
        h('button', { type: 'button', dataset: { key: 'vd-open-folder' }, onclick: () => reveal('view', page.project).catch(reportError) }, 'Ouvrir le dossier de la vue')));
    return;
  }
  Object.assign(ui.stage.style, { width: win.w * zoom + 'px', height: win.h * zoom + 'px' });
  Object.assign(ui.win.style, { width: win.w + 'px', height: win.h + 'px', transform: zoom === 1 ? '' : `scale(${zoom})` });
  ui.tag.textContent = `Fenêtre du programme, ${win.w} × ${win.h}` + (win.fit === 'scale' ? ', à l\'échelle' : '');
  const list = viewItems(itemsOf(page), vars, fields);
  els = drawView(ui.sheet, list, {
    fields, variables: vars, editing: true, ids: false,
    value: (it) => initialOf(it.v, it.type, fields),
    image: () => '',
    html: frameHtml,
  });
  for (const e of els.values()) {
    const it = e.it;
    // Ce que l'onglet « Erreurs » dit de l'élément se voit aussi ici.
    e.box.classList.toggle('missing', !!it.missing);
    e.box.classList.toggle('unfit', !!it.unfit);
    e.box.title = it.decor ? '' : it.missing ? `« ${it.item.var} » : ${hasGlobals(page) ? 'ni le VI principal ni les variables globales du projet n\'ont' : 'le VI principal n\'a pas'} cette variable, ou son type ne se montre pas.`
      : it.loose ? 'Cet élément n\'est lié à aucune variable : glissez-en une dessus, ou choisissez-la dans sa fiche.'
        : it.unfit ? `La forme « ${FORMS[it.item.kind]} » ne convient pas à « ${it.v.name} » : l'élément prend la forme « ${nameOf(it.style, it.control)} ».` : '';
  }
  if (!list.length) {
    const some = vars.some((v) => v.scope !== 'local');
    ui.sheet.append(h('div', { class: 'face-empty vd-empty' },
      h('p', {}, 'La vue est vide.'),
      h('p', {}, 'Cliquez une variable ou un élément de la palette, à gauche, ou glissez-le ici. Un élément se lie à une variable du VI principal : une entrée se règle, une sortie se lit.'
        + (hasGlobals(page) ? ' Ou à une variable globale du projet, que tous ses VI lisent et écrivent : son rôle se choisit dans sa fiche.' : '')),
      some ? h('div', { class: 'insp-actions' }, h('button', { type: 'button', dataset: { key: 'vd-all-empty' }, onclick: () => addAll(page) }, 'Poser les entrées et les sorties du VI principal'))
        : h('p', {}, 'Le VI principal n\'a encore ni entrée ni sortie : donnez-lui des variables sur son diagramme.')));
  }
  loadImages(page);
  paintSelection();
}

function paintSelection() {
  if (!shown) return;
  for (const [key, e] of els) e.box.classList.toggle('selected', shown.sel.has(key));
  // La barre dit ce qui s'applique aux éléments choisis.
  for (const [key, least] of [['vd-front', 1], ['vd-back', 1], ['vd-align', 2]]) {
    const b = ui.bar.querySelector(`[data-key="${key}"]`);
    if (b) b.disabled = handWritten(shown) || shown.sel.size < least;
  }
  const save = ui.bar.querySelector('[data-key="vd-save"]');
  if (save) save.disabled = !shown.dirty;
}

function choose(page, keys) {
  page.sel = new Set(keys);
  paintSelection();
  emit('selection');
}

// ------------------------------------------------------------------------------------------------------------------
// La souris, le clavier
// ------------------------------------------------------------------------------------------------------------------

// Un point de la fenêtre du navigateur, sur la feuille : en pixels du modèle.
function sheetPoint(e) {
  const r = ui.sheet.getBoundingClientRect();
  const zoom = zoomOf(shown);
  return { x: (e.clientX - r.left) / zoom, y: (e.clientY - r.top) / zoom };
}

function onDown(e) {
  const page = shown;
  if (!page || handWritten(page) || e.button !== 0 || e.target.closest('.vd-grip, .vd-empty')) return;
  const zoom = zoomOf(page);
  const box = e.target.closest('.face-item');
  ui.sheet.focus({ preventScroll: true });
  if (!box) {
    // Le fond : un cadre de sélection, qui prend ce qu'il touche ; un simple clic ne choisit plus rien.
    const from = sheetPoint(e);
    const band = h('div', { class: 'vd-band' });
    let drawnBand = false;
    const reach = (ev) => {
      const to = sheetPoint(ev);
      return { x: Math.min(from.x, to.x), y: Math.min(from.y, to.y), w: Math.abs(to.x - from.x), h: Math.abs(to.y - from.y) };
    };
    const move = (ev) => {
      const r = reach(ev);
      if (!drawnBand && r.w < 4 && r.h < 4) return;
      if (!drawnBand) ui.sheet.append(band);
      drawnBand = true;
      Object.assign(band.style, { left: r.x + 'px', top: r.y + 'px', width: r.w + 'px', height: r.h + 'px' });
    };
    const up = (ev) => {
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      band.remove();
      if (!drawnBand) {
        if (page.sel.size) choose(page, []);
        return;
      }
      const r = reach(ev);
      const hit = [...els].filter(([, el]) => {
        const b = rectOf(el.box);
        return b.x < r.x + r.w && b.x + b.w > r.x && b.y < r.y + r.h && b.y + b.h > r.y;
      }).map(([key]) => key);
      choose(page, e.shiftKey ? [...new Set([...page.sel, ...hit])] : hit);
    };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
    e.preventDefault();
    return;
  }
  e.preventDefault();
  const key = box.dataset.key;
  if (e.shiftKey || e.ctrlKey || e.metaKey) {
    const next = new Set(page.sel);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    choose(page, next);
  } else if (!page.sel.has(key)) {
    choose(page, [key]);
  }
  const grip = e.target.closest('.face-grip')?.dataset.grip;
  const moved = [...page.sel].map((k) => els.get(k)).filter(Boolean).map((el) => ({ el, ...rectOf(el.box) }));
  const start = { x: e.clientX, y: e.clientY };
  const own = { ...rectOf(box) };
  let changed = false;
  const move = (ev) => {
    const dx = snap((ev.clientX - start.x) / zoom, GRID);
    const dy = snap((ev.clientY - start.y) / zoom, GRID);
    if (!dx && !dy && !changed) return;
    changed = true;
    if (grip) {
      box.style.width = Math.max(2 * GRID, own.w + dx) + 'px';
      if (grip === 'se') {
        box.style.height = Math.max(2 * GRID, own.h + dy) + 'px';
        box.classList.add('sized');
      }
    } else {
      for (const m of moved) {
        m.el.box.style.left = Math.max(0, m.x + dx) + 'px';
        m.el.box.style.top = Math.max(0, m.y + dy) + 'px';
      }
    }
  };
  const up = () => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    if (!changed) return;
    changeView(page, (m) => {
      const item = (k) => (m.items || []).find((x) => x.id === k);
      if (grip) {
        const r = rectOf(box);
        Object.assign(item(key) || {}, { w: snap(r.w, GRID), ...(grip === 'se' ? { h: snap(r.h, GRID) } : {}) });
      } else {
        for (const m2 of moved) {
          const r = rectOf(m2.el.box);
          Object.assign(item(m2.el.it.key) || {}, { x: snap(r.x, GRID), y: snap(r.y, GRID) });
        }
      }
    });
    drawn = '';   // ce que le geste a laissé sur les boîtes est redessiné d'après le modèle
    render();
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up);
}

// La poignée de la fenêtre : sa taille, au pas de la grille.
function dragWindow(e) {
  const page = shown;
  if (!page || e.button !== 0) return;
  e.preventDefault();
  e.stopPropagation();
  const zoom = zoomOf(page);
  const own = windowOf(page);
  const start = { x: e.clientX, y: e.clientY };
  const size = (ev) => ({
    w: clamp(snap(own.w + (ev.clientX - start.x) / zoom, GRID), 80, 10000),
    h: clamp(snap(own.h + (ev.clientY - start.y) / zoom, GRID), 80, 10000),
  });
  const move = (ev) => {
    const now = size(ev);
    Object.assign(ui.win.style, { width: now.w + 'px', height: now.h + 'px' });
    ui.tag.textContent = `Fenêtre du programme, ${now.w} × ${now.h}`;
  };
  const up = (ev) => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    const now = size(ev);
    if (now.w !== own.w || now.h !== own.h) setWindow(page, now);
    else render(true);
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up);
}

function onDrop(e) {
  const page = shown;
  const raw = e.dataTransfer.getData(DRAG);
  if (!page || !raw || handWritten(page)) return;
  e.preventDefault();
  let spec = null;
  try {
    spec = JSON.parse(raw);
  } catch { /* rien à poser */ }
  if (!spec) return;
  // Une variable lâchée sur un élément qui n'en a pas s'y lie ; ailleurs, elle arrive avec le sien — un élément déjà
  // lié ne change pas de variable sur un geste qui a pu le viser sans le vouloir : sa fiche le fait.
  const box = e.target.closest?.('.face-item');
  const over = box ? els.get(box.dataset.key) : null;
  if (spec.var && over && !over.it.decor && over.it.loose) {
    bindItem(page, over.it.key, spec.var);
    choose(page, [over.it.key]);
    return;
  }
  addItem(page, spec, sheetPoint(e));
}

function onContext(e) {
  const page = shown;
  if (!page || handWritten(page)) return;
  e.preventDefault();
  const at = sheetPoint(e);
  const box = e.target.closest('.face-item');
  if (!box) {
    showMenu(e.clientX, e.clientY, [
      { label: 'Ajouter un texte', action: () => addItem(page, { kind: 'label' }, at) },
      { label: 'Ajouter un cadre', action: () => addItem(page, { kind: 'frame' }, at) },
      { label: 'Ajouter une image…', action: () => importImage(page, null, at) },
      { label: 'Ajouter un bloc de HTML', action: () => addItem(page, { kind: 'html' }, at) },
      '-',
      { label: 'Coller', hint: 'Ctrl+V', disabled: !clip.length, action: () => pasteItems(page, clip) },
      { label: 'Tout choisir', hint: 'Ctrl+A', disabled: !els.size, action: () => choose(page, [...els.keys()]) },
      { label: 'Poser les entrées et les sorties du VI principal', action: () => addAll(page) },
    ]);
    return;
  }
  const el = els.get(box.dataset.key);
  if (!el) return;
  const it = el.it;
  if (!page.sel.has(it.key)) choose(page, [it.key]);
  const keys = [...page.sel];
  const forms = it.decor || it.loose ? [] : formsFor(it.type, it.control, fieldsOf(page));
  showMenu(e.clientX, e.clientY, [
    ...(forms.length > 1 && keys.length === 1 ? [...forms.map(([id, name]) => ({
      label: name, checked: it.style === id, action: () => patchItem(page, it.key, { kind: id, w: null, h: null }),
    })), '-'] : []),
    { label: 'Dupliquer', hint: 'Ctrl+D', action: () => pasteItems(page, chosenItems(page)) },
    { label: 'Copier', hint: 'Ctrl+C', action: () => { clip = clone(chosenItems(page)); } },
    { label: 'Mettre devant', action: () => reorder(page, keys, true) },
    { label: 'Mettre derrière', action: () => reorder(page, keys, false) },
    keys.length > 1 ? {
      label: 'Aligner',
      items: SIDES.map(([side, label]) => ({ label, action: () => align(page, side) })),
    } : null,
    !it.decor && !it.loose && keys.length === 1 ? { label: 'Délier de sa variable', action: () => bindItem(page, it.key, '') } : null,
    '-',
    { label: keys.length > 1 ? `Supprimer ces ${keys.length} éléments` : 'Supprimer', hint: 'Suppr', danger: true, action: () => removeItems(page, keys) },
  ]);
}

// Ce que le menu « Édition » fait d'une vue dessinée, par les gestes du clavier (designerKey) et par les commandes de la
// barre de l'onglet : rien si l'onglet affiché n'est pas le sien, ou si sa page est écrite à la main. « some » : des éléments
// sont choisis, « several » : deux au moins ; « full » : il y a de quoi coller ; « any » : la vue a des éléments.
export function designerEdit() {
  const page = mine();
  if (!page || handWritten(page)) return null;
  return {
    some: page.sel.size > 0,
    several: page.sel.size > 1,
    full: clip.length > 0,
    any: els.size > 0,
    sides: SIDES,
    front: () => reorder(page, [...page.sel], true),
    back: () => reorder(page, [...page.sel], false),
    align: (side) => align(page, side),
    addAll: () => addAll(page),
    copy: () => {
      clip = clone(chosenItems(page));
    },
    cut: () => {
      clip = clone(chosenItems(page));
      if (page.sel.size) removeItems(page, [...page.sel]);
    },
    paste: () => pasteItems(page, clip),
    duplicate: () => pasteItems(page, chosenItems(page)),
    selectAll: () => choose(page, [...els.keys()]),
    remove: () => {
      if (page.sel.size) removeItems(page, [...page.sel]);
    },
  };
}

// Les raccourcis de l'onglet : annuler et rétablir partout ; le reste, quand le clavier n'est pas dans un panneau.
export function designerKey(e) {
  const page = mine();
  if (!page) return false;
  const mod = e.ctrlKey || e.metaKey;
  const key = e.key.toLowerCase();
  if (mod && key === 'z' && !e.shiftKey) {
    undoView(page);
    return true;
  }
  if (mod && (key === 'y' || (key === 'z' && e.shiftKey))) {
    undoView(page, true);
    return true;
  }
  if (e.target.closest?.('#dock, #right, #left') || handWritten(page)) return false;
  const edit = designerEdit();
  if (e.key === 'Delete' || e.key === 'Backspace') {
    edit.remove();
    return true;
  }
  if (e.key === 'Escape') {
    choose(page, []);
    return true;
  }
  if (mod && key === 'a') {
    edit.selectAll();
    return true;
  }
  if (mod && key === 'd') {
    edit.duplicate();
    return true;
  }
  if (mod && (key === 'c' || key === 'x')) {
    if (String(window.getSelection())) return false;   // un texte choisi dans la page se copie comme ailleurs
    if (key === 'x') edit.cut();
    else edit.copy();
    return true;
  }
  if (mod && key === 'v') {
    edit.paste();
    return true;
  }
  if (e.key.startsWith('Arrow') && page.sel.size) {
    // Une flèche : un pas de la grille ; avec Maj, un pixel.
    const step = e.shiftKey ? 1 : GRID;
    const dx = e.key === 'ArrowLeft' ? -step : e.key === 'ArrowRight' ? step : 0;
    const dy = e.key === 'ArrowUp' ? -step : e.key === 'ArrowDown' ? step : 0;
    changeView(page, (m) => {
      for (const item of m.items || []) {
        if (!page.sel.has(item.id)) continue;
        item.x = Math.max(0, (Number(item.x) || 0) + dx);
        item.y = Math.max(0, (Number(item.y) || 0) + dy);
      }
    });
    return true;
  }
  return false;
}

// ------------------------------------------------------------------------------------------------------------------
// La fiche : la vue et sa fenêtre, ou l'élément choisi
// ------------------------------------------------------------------------------------------------------------------

export function renderViewInspector(rootEl, page, titleLine) {
  if (!page.loaded) {
    put(rootEl, h('div', { class: 'insp-empty' }, page.error || 'Lecture de la vue…'));
    return;
  }
  const vars = variablesOf(page);
  const fields = fieldsOf(page);
  const list = handWritten(page) ? [] : viewItems(itemsOf(page), vars, fields);
  const chosen = list.filter((it) => page.sel.has(it.key));
  if (chosen.length === 1) {
    itemSheet(rootEl, page, chosen[0], vars, titleLine);
    return;
  }
  const bound = list.filter((it) => !it.decor && !it.loose).length;
  const loose = list.filter((it) => !it.decor && it.loose).length;
  put(rootEl,
    titleLine('Vue web', 'vueweb', 'la vue web et son éditeur'),
    h('p', { class: 'insp-kind' }, `Vue « ${page.dir.split('/').pop()} » du projet « ${page.project} »`));
  if (chosen.length > 1) {
    put(rootEl,
      h('p', { class: 'insp-hint', 'data-key': 'vw-count' }, `${chosen.length} éléments choisis : les flèches les déplacent (avec Maj, d'un pixel), Suppr les retire.`),
      h('div', { class: 'insp-actions' },
        [['left', 'Aligner à gauche'], ['right', 'À droite'], ['top', 'En haut'], ['bottom', 'En bas']].map(([side, label]) => h('button', { type: 'button', onclick: () => align(page, side) }, label)),
        h('button', { type: 'button', class: 'danger', onclick: () => removeItems(page, [...page.sel]) }, 'Supprimer')));
    return;
  }
  const hand = handWritten(page);
  const win = windowOf(page);
  const side = (k, label, hint) => field(label, textInput('vw-' + k, String(win[k]), (v) => {
    const n = Number(String(v).replace(',', '.'));
    if (v.trim() !== '' && Number.isFinite(n)) setWindow(page, { [k]: clamp(Math.round(n), 80, 10000) });
    else emit('selection');   // pas un nombre : le champ reprend la taille de la fenêtre
  }), hint);
  // La commande d'arrêt : une commande booléenne que la vue lie.
  const stops = vars.filter((v) => v.type === 'bool' && v.role === 'control'
    && (!roleChosen(v) || itemsOf(page).some((it) => !isDecor(it.kind) && variableOf([v], it.var)) || (page.model.vars || []).some((x) => variableOf([v], x.var))));
  const stop = variableOf(stops, page.model.window?.stop);
  const stopChoices = [['', 'Le programme s\'arrête'], ...stops.map((v) => [v.id, `« ${v.name} » passe à vrai`])];
  if (page.model.window?.stop && !stop) stopChoices.push([page.model.window.stop, `« ${page.model.window.stop} » (pas une commande booléenne de la vue)`]);
  const pageName = page.model.page || 'index.html';
  put(rootEl,
    hand ? null : h('p', { class: 'insp-hint', 'data-key': 'vw-count' },
      `${list.length} élément${list.length > 1 ? 's' : ''}` + (list.length ? `, dont ${bound} lié${bound > 1 ? 's' : ''} à une variable` : '') + (loose ? ` et ${loose} à lier` : '') + '.'),
    field('Page', select('vw-mode', hand ? 'hand' : '', [['', 'Dessinée ici'], ['hand', `Écrite à la main (${pageName})`]], (v) => setMode(page, v === 'hand')),
      'Dessinée ici : le programme dessine les éléments posés sur le canevas. Écrite à la main : il ouvre un fichier HTML du dossier de la vue, qui lit et règle les variables par filaire.js.'),
    h('div', { class: 'insp-sub' }, 'Fenêtre du programme'),
    field('Titre de la fenêtre', textInput('vw-title', win.title ?? '', (v) => setWindow(page, { title: v.trim() })), 'Écrit dans sa barre de titre ; vide : le nom du projet.'),
    h('div', { class: 'insp-sides' }, side('w', 'Largeur', 'La largeur de la fenêtre, en pixels : celle du canevas.'), side('h', 'Hauteur', 'Sa hauteur.')),
    field('Au démarrage', select('vw-start', win.start ?? '', [['', 'Fenêtre à cette taille'], ['maximized', 'Fenêtre agrandie'], ['fullscreen', 'Plein écran']],
      (v) => setWindow(page, { start: v })), 'En plein écran, la fenêtre n\'a ni barre de titre ni croix : Alt+F4 la ferme ; prévoyez un bouton « Arrêter ».'),
    hand ? null : field('Contenu de la fenêtre', select('vw-fit', win.fit === 'scale' ? 'scale' : '', [['', 'À sa taille'], ['scale', 'À l\'échelle de la fenêtre']],
      (v) => setWindow(page, { fit: v })), 'À sa taille : les éléments gardent leurs pixels, centrés dans une fenêtre plus grande. À l\'échelle : ils grandissent et rétrécissent avec elle, leurs proportions gardées.'),
    field('À la fin du diagramme', select('vw-end', win.end === 'close' ? 'close' : '', [['', 'La fenêtre reste'], ['close', 'La fenêtre se ferme']],
      (v) => setWindow(page, { end: v })), 'La fenêtre reste sur les résultats jusqu\'à ce qu\'on la ferme, ou se ferme d\'elle-même. Sur une erreur, elle reste toujours.'),
    field('À la fermeture de la fenêtre', select('vw-stop', stop ? stop.id : page.model.window?.stop || '', stopChoices, (v) => setWindow(page, { stop: v })),
      'Fermer la fenêtre arrête le programme sur-le-champ. Ou bien une commande booléenne passe à vrai, comme un bouton « Arrêter » : le diagramme finit alors de lui-même (dix secondes au plus).'),
    h('div', { class: 'insp-sub' }, 'Dossier de la vue'),
    h('p', { class: 'insp-hint', 'data-key': 'vw-files' }, filesText(page)),
    hand ? null : h('p', { class: 'insp-hint' },
      'perso.css et perso.js, rangés dans ce dossier, sont chargés par la page une fois la vue dessinée : chaque élément y porte son nom (« #bouton1 »), et « filaire » y lit et règle les variables.'),
    h('div', { class: 'insp-actions' },
      h('button', { type: 'button', 'data-key': 'vw-folder', onclick: () => reveal('view', page.project).catch(reportError) }, 'Ouvrir le dossier'),
      hand ? null : h('button', { type: 'button', 'data-key': 'vw-image', onclick: () => importImage(page) }, 'Importer une image…')));
}

function filesText(page) {
  const files = page.files.map((f) => f.path);
  if (!files.length) return `${page.dir} ne contient que le modèle de la vue, vue.ihm.json.`;
  return `${page.dir} : vue.ihm.json, ${files.slice(0, 12).join(', ')}${files.length > 12 ? `, et ${files.length - 12} de plus` : ''}.`;
}

// De la vue dessinée à la page écrite à la main, et retour. Le modèle garde ses éléments ; le fichier de la page, créé
// s'il manque, reste dans le dossier.
async function setMode(page, hand) {
  try {
    if (hand) {
      const res = await api.viewPage(page.project);
      await reloadView(page, true);
      changeView(page, (m) => {
        m.page = 'index.html';
      });
      if (res.created) toast(`La page de départ est créée : ${page.dir}/index.html. Elle s'écrit à la main, et montre toutes les variables liées.`, 'info', 8000);
    } else {
      changeView(page, (m) => {
        delete m.page;
        if (!Array.isArray(m.items)) m.items = [];
      });
    }
  } catch (err) {
    reportError(err);
  }
}

// Les réglages d'un graphe : ses axes, son tracé, ses courbes.
function graphSheet(rootEl, page, it, vars, { set, text, number }) {
  const fields = fieldsOf(page);
  const chart = it.style === 'chart';
  const regular = it.style === 'graph' && !isSignal(it.type, fields);
  put(rootEl,
    text('xLabel', 'Nom de l\'axe X', 'Écrit sous l\'axe : temps (s), fréquence (Hz).'),
    text('yLabel', 'Nom de l\'axe Y', 'Écrit le long de l\'axe : tension (V).'),
    number('yMin', 'Y minimum', 'Le bas de l\'axe Y ; vide : automatique.'),
    number('yMax', 'Y maximum', 'Le haut de l\'axe Y ; vide : automatique.'),
    chart ? null : number('xMin', 'X minimum', 'La gauche de l\'axe X ; vide : automatique.'),
    chart ? null : number('xMax', 'X maximum', 'La droite de l\'axe X ; vide : automatique.'),
    regular ? number('x0', 'Origine de X', 'L\'abscisse du premier point du tableau ; vide : 0.') : null,
    regular ? number('dx', 'Pas de X', 'L\'écart entre deux points : 0.001 pour un point par milliseconde ; vide : 1.') : null,
    field('Tracé', select('vi-plot', it.props.plot || defaultPlot(it.type, it.style), [['line', 'Ligne'], ['points', 'Points'], ['both', 'Ligne et points']],
      (v) => set({ plot: v === defaultPlot(it.type, it.style) ? null : v })), 'Des points reliés par une ligne, ou chacun sa marque.'),
    chart ? number('history', 'Historique', 'Le nombre de points que le graphe garde : 1 024 d\'office, 65 536 au plus.') : null,
    chart ? field('Axe X', select('vi-xMode', it.props.xMode === 'time' ? 'time' : 'index', [['index', 'Numéro du point'], ['time', 'Temps écoulé (s)']],
      (v) => set({ xMode: v === 'time' ? 'time' : null })), 'Le rang de chaque écriture, ou l\'instant où le diagramme l\'a faite.') : null,
    it.style === 'xy' ? field('Repère', select('vi-square', it.props.square ? '1' : '', [['', 'Libre'], ['1', 'Orthonormé']], (v) => set({ square: v === '1' ? true : null })),
      'Orthonormé : une unité a la même longueur sur les deux axes ; un cercle reste un cercle.') : null,
    field('Noms des courbes', textInput('vi-names', it.props.names ?? '', (v) => set({ names: v.replace(/\s+$/, '') }), true),
      'Un par ligne, dans l\'ordre des courbes ; une ligne vide garde le nom d\'office.'));
  // Les autres indicateurs du VI principal que ce graphe peut tracer avec le sien.
  const choices = moreChoices(it, vars, fields);
  if (!choices.length) return;
  const now = moreOf(it, vars, fields).map((v) => v.id);
  put(rootEl, h('div', { class: 'insp-field', 'data-key': 'vi-more' },
    h('span', { class: 'insp-label has-tip', title: 'Les indicateurs du VI principal qui se tracent de la même façon : cochés, ce graphe montre aussi leur courbe.' }, 'Tracer aussi'),
    choices.map((v) => h('label', { class: 'insp-check' },
      h('input', {
        type: 'checkbox', 'data-key': 'vi-more-' + v.id, checked: now.includes(v.id) ? true : null,
        onchange: (e) => {
          const next = e.target.checked ? [...now, v.id] : now.filter((id) => id !== v.id);
          set({ more: next.length ? next : null });
        },
      }),
      h('span', {}, v.name)))));
}

// La place et la taille d'un élément, au pixel.
function placeFields(page, it, set) {
  const box = els.get(it.key)?.box;
  const r = box ? rectOf(box) : { x: it.item.x, y: it.item.y, w: it.item.w || 0, h: it.item.h || 0 };
  const whole = (k, label, hint, low, shownValue, empty = false) => field(label, textInput('vi-' + k, shownValue, (v) => {
    const n = Number(String(v).replace(',', '.'));
    if (v.trim() === '' && empty) set({ [k]: null });
    else if (v.trim() !== '' && Number.isFinite(n)) set({ [k]: clamp(Math.round(n), low, k === 'x' || k === 'y' ? 100000 : 10000) });
    else emit('selection');
  }), hint);
  return [
    h('div', { class: 'insp-sides' }, whole('x', 'Gauche', 'Son bord gauche dans la fenêtre, en pixels.', 0, String(it.item.x ?? 0)), whole('y', 'Haut', 'Son bord haut.', 0, String(it.item.y ?? 0))),
    h('div', { class: 'insp-sides' },
      whole('w', 'Largeur', `Vide : sa largeur d'office (${r.w} à présent).`, 10, it.item.w > 0 ? String(it.item.w) : '', true),
      whole('h', 'Hauteur', `Vide : celle de son contenu (${r.h} à présent).`, 10, it.item.h > 0 ? String(it.item.h) : '', true)),
  ];
}

function itemSheet(rootEl, page, it, vars, titleLine) {
  const key = it.key;
  const fields = fieldsOf(page);
  const set = (patch) => patchItem(page, key, patch);
  const text = (k, label, hint, multi = false) => field(label, textInput('vi-' + k, it.props[k] ?? '', (v) => set({ [k]: multi ? v.replace(/\s+$/, '') : v.trim() }), multi), hint);
  const number = (k, label, hint) => field(label, textInput('vi-' + k, it.props[k] ?? '', (v) => {
    const n = Number(String(v).replace(',', '.'));
    if (v.trim() === '') set({ [k]: null });
    else if (Number.isFinite(n)) set({ [k]: n });
    else emit('selection');   // pas un nombre : le champ reprend ce qu'il montrait
  }), hint);
  const name = field('Nom', textInput('vi-id', key, (v) => renameItem(page, key, v)),
    `Son nom dans la vue, et son identifiant dans la page : la feuille de style et le script de la vue le nomment « #${key} ».`);
  const actions = h('div', { class: 'insp-actions' },
    h('button', { type: 'button', 'data-key': 'vi-dup', onclick: () => pasteItems(page, chosenItems(page)) }, 'Dupliquer'),
    h('button', { type: 'button', 'data-key': 'vi-front', onclick: () => reorder(page, [key], true) }, 'Devant'),
    h('button', { type: 'button', 'data-key': 'vi-back', onclick: () => reorder(page, [key], false) }, 'Derrière'),
    h('button', { type: 'button', class: 'danger', 'data-key': 'vi-del', onclick: () => removeItems(page, [key]) }, 'Supprimer'));
  if (it.decor) {
    put(rootEl,
      titleLine(DECORS[it.decor], 'vueweb', 'la vue web et son éditeur'),
      h('p', { class: 'insp-kind' }, 'Décor de la vue'),
      name);
    if (it.decor === 'label') {
      put(rootEl,
        text('text', 'Texte', 'Ce qui est écrit dans la fenêtre.', true),
        number('size', 'Taille', 'La hauteur des lettres, en pixels ; vide : 14.'),
        field('Graisse', select('vi-bold', it.props.bold === false ? '0' : '', [['', 'Gras'], ['0', 'Normal']], (v) => set({ bold: v === '0' ? false : null })), 'Un titre, ou un texte courant.'),
        field('Alignement', select('vi-align', it.props.align || '', [['', 'À gauche'], ['center', 'Centré'], ['right', 'À droite']], (v) => set({ align: v })),
          'Dans sa largeur, quand elle est réglée.'),
        field('Couleur', textInput('vi-color', it.props.color ?? '', (v) => {
          const c = v.trim();
          if (c === '' || /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.test(c)) set({ color: c });
          else {
            toast('Une couleur s\'écrit « #c00000 », ou « #c00 ».', 'error');
            emit('selection');
          }
        }), 'Comme en CSS : #c00000 ; vide : celle du texte de la page.'));
    } else if (it.decor === 'frame') {
      put(rootEl, text('text', 'Titre', 'Écrit sur le bord haut du cadre ; vide : un cadre sans titre.'));
    } else if (it.decor === 'image') {
      const files = page.files.map((f) => f.path).filter((p) => IMAGES.test(p));
      const now = it.props.src || '';
      const choices = [['', '(aucune)'], ...files.map((p) => [p, p])];
      if (now && !files.includes(now)) choices.push([now, `${now} (absent du dossier)`]);
      put(rootEl,
        field('Fichier', select('vi-src', now, choices, (v) => set({ src: v })), `Une image du dossier de la vue, ${page.dir} : elle entre dans le programme à la compilation.`),
        h('div', { class: 'insp-actions' }, h('button', { type: 'button', 'data-key': 'vi-import', onclick: () => importImage(page, key) }, 'Importer une image…')),
        text('alt', 'Texte de remplacement', 'Ce que lit un lecteur d\'écran ; vide pour une image de décor.'));
    } else {
      put(rootEl,
        field('HTML', textInput('vi-html', it.props.html ?? '', (v) => set({ html: v.replace(/\s+$/, '') }), true),
          `Posé tel quel dans la page, dans une boîte nommée « #${key} ». Un script ne s'y exécute pas : écrivez-le dans perso.js, où « filaire » lit et règle les variables.`),
        h('p', { class: 'insp-hint' }, 'Le canevas le montre sans ses images ni la feuille de style de la vue ; la fenêtre du programme le montre entier.'));
    }
    put(rootEl, placeFields(page, it, set), actions);
    return;
  }
  const control = it.control;
  const title = it.loose ? nameOf(it.item.kind, control) : it.v.name;
  const varChoices = [['', '(aucune)'], ...vars.map((v) => [v.id, `${v.name} — ${typeAbbr(v.type)}, ${scopeWord(v)}`])];
  const withGlobals = hasGlobals(page);
  if (it.missing) varChoices.push([it.item.var, `${it.item.var} (absente du VI principal${withGlobals ? ' et des variables globales' : ''})`]);
  const global = !it.loose && isGlobal(it.v);
  put(rootEl,
    titleLine(title, 'vueweb', 'la vue web et son éditeur'),
    h('p', { class: 'insp-kind' }, it.loose ? `${control ? 'Commande' : 'Indicateur'} — sans variable` : `${control ? 'Commande' : 'Indicateur'} — ${typeLabel(it.type)}`),
    it.missing ? h('p', { class: 'insp-hint warn', 'data-key': 'vi-missing' },
      `${withGlobals ? 'Ni le VI principal ni les variables globales du projet n\'ont' : 'Le VI principal n\'a pas'} de variable « ${it.item.var} » à montrer : choisissez-en une autre, ou retirez l'élément.`)
      : it.loose ? h('p', { class: 'insp-hint', 'data-key': 'vi-loose' },
        `Il est dessiné, et ne fait rien : liez-le à une variable du VI principal${withGlobals ? ', ou à une variable globale du projet' : ''}.`) : null,
    global ? h('p', { class: 'insp-hint', 'data-key': 'vi-global' }, it.v.const
      ? 'Une constante du projet : la fenêtre la montre, rien ne la change.'
      : control ? 'Une variable globale du projet : la fenêtre la règle, et tous les VI du projet lisent ce qu\'elle a réglé.'
        : 'Une variable globale du projet : la fenêtre montre ce que les VI du projet y écrivent.') : null,
    name,
    field('Variable', select('vi-var', it.loose ? (it.missing ? it.item.var : '') : it.v.id, varChoices, (v) => bindItem(page, key, v)),
      'La variable qu\'il montre, du VI principal ou parmi les globales du projet : une entrée se règle, une sortie se lit ; une variable locale et une globale ont le rôle choisi plus bas.'));
  // Sa forme : celles qui conviennent à sa variable ; sans variable, celles de la palette.
  const forms = it.loose ? (control ? CONTROLS : INDICATORS).map(([kind]) => [kind, nameOf(kind, control)]) : formsFor(it.type, control, fields);
  const formNow = it.loose ? it.item.kind : it.style;
  if (forms.length > 1 || it.unfit) {
    put(rootEl, field('Forme', select('vi-kind', formNow, forms.some(([id]) => id === formNow) ? forms : [...forms, [formNow, FORMS[formNow]]], (v) => set({ kind: v, w: null, h: null })),
      'Ce que l\'élément est dans la fenêtre.'));
  }
  // La forme du modèle ne convient pas à sa variable : il est dessiné sous la forme d'office, que la liste montre. La garder
  // se dit d'un bouton — on ne choisit pas dans une liste la ligne qui y est déjà.
  if (it.unfit) {
    put(rootEl,
      h('p', { class: 'insp-hint warn', 'data-key': 'vi-unfit' },
        `Le modèle demande la forme « ${FORMS[it.item.kind]} », qui ne convient pas à cette variable : l'élément prend la forme « ${nameOf(it.style, control)} ». `
        + 'Gardez-la, ou choisissez-en une autre ci-dessus.'),
      h('div', { class: 'insp-actions' },
        h('button', { type: 'button', 'data-key': 'vi-keep', onclick: () => set({ kind: it.style }) }, `Garder la forme « ${nameOf(it.style, control)} »`)));
  }
  if (it.loose ? ['field', 'text', 'check'].includes(it.item.kind) : roleChosen(it.v)) {
    put(rootEl, field('Rôle', select('vi-role', control ? 'control' : 'indicator', [['indicator', 'Indicateur'], ['control', 'Commande']], (v) => setRole(page, it, v)),
      global ? 'Un indicateur montre ce que les VI du projet écrivent dans la globale ; une commande se règle dans la fenêtre, et les VI la lisent. Elle a le même rôle dans toute la vue.'
        : 'Un indicateur montre ce que le diagramme écrit ; une commande se règle, et le diagramme la lit. Une variable locale a le même rôle dans toute la vue.'));
  }
  put(rootEl,
    text('label', 'Libellé', 'Le nom montré au-dessus de l\'élément ; vide : celui de la variable.'),
    it.style === 'button' ? null : field('Libellé montré', select('vi-hideLabel', it.props.hideLabel ? '1' : '', [['', 'Oui'], ['1', 'Non']], (v) => set({ hideLabel: v === '1' ? true : null })),
      'Sans son libellé, l\'élément ne montre que sa valeur : un texte posé à côté peut le nommer.'));
  const type = it.type;
  const { base, rank } = type ? splitType(type) : { base: '', rank: 0 };
  const plot = isPlot(it.style);
  const number0 = !!type && rank === 0 && (isIntBase(base) || isFloatBase(base)) && !plot;
  if (type === 'bool' && control) {
    const action = actionOf(it.props, it.style, global);
    put(rootEl,
      field('Action mécanique', select('vi-action', action, actionsFor(global).map(([id, label]) => [id, label]), (v) => set({ action: v })),
        global ? 'Quand la valeur change. Sur une variable globale, un bouton commute et ne s\'arme pas : plusieurs VI la lisent, et le premier le désarmerait pour les autres.'
          : 'Quand la valeur change, et si elle revient d\'elle-même : comme dans LabVIEW.'),
      h('p', { class: 'insp-hint', 'data-key': 'vi-action-hint' }, ACTIONS.find(([id]) => id === action)[2] + (isLatch(action) ? ' À lire dans une boucle.' : '')));
    if (it.style === 'button') put(rootEl, text('text', 'Texte du bouton', 'Ce qui est écrit sur le bouton ; vide : le nom de la variable.'));
  }
  if (type === 'bool' && it.style !== 'button') {
    put(rootEl, text('onText', 'Texte à vrai', 'Écrit à côté de l\'élément quand la valeur est vraie ; vide : « vrai ».'),
      text('offText', 'Texte à faux', 'Écrit quand elle est fausse ; vide : « faux ».'));
    if (it.style === 'led') {
      put(rootEl, field('Couleur', select('vi-color', it.props.color || '', [['', 'Vert'], ['red', 'Rouge'], ['amber', 'Orange'], ['blue', 'Bleu']],
        (v) => set({ color: v })), 'La couleur du voyant allumé.'));
    }
  }
  if (number0) {
    put(rootEl,
      number('min', 'Minimum', control ? 'La plus petite valeur que la commande accepte ; vide : celle du type.' : 'Le bas de la barre.'),
      number('max', 'Maximum', control ? 'La plus grande valeur que la commande accepte ; vide : celle du type.' : 'Le haut de la barre.'),
      control ? number('step', 'Pas', 'Ce qu\'ajoute ou retire une flèche ; vide : 1.') : null,
      text('unit', 'Unité', 'Écrite après la valeur : V, ms, °C.'),
      isFloatBase(base) ? number('digits', 'Décimales', 'Le nombre de chiffres après la virgule ; vide : autant qu\'il en faut.') : null);
  }
  if (plot && !it.loose) graphSheet(rootEl, page, it, vars, { set, text, number });
  if (type === 'string') {
    put(rootEl, field('Hauteur', select('vi-lines', it.props.lines > 1 ? '3' : '1', [['1', 'Une ligne'], ['3', 'Plusieurs lignes']],
      (v) => set({ lines: v === '3' ? 3 : null, h: null })), 'Un champ d\'une ligne, ou de plusieurs.'));
  }
  if (control && type && type !== 'bool' && !(isEnum(type) && rank === 0) && !(isCluster(type) && rank === 0 && !isDict(type))) {
    put(rootEl, field('Prise en compte', select('vi-when', it.props.when || (it.style === 'slider' ? 'input' : 'commit'), WHENS, (v) => set({ when: v })),
      'Quand le programme reçoit la valeur : à chaque frappe ou à chaque pas du glissement, ou à la validation (Entrée, le relâchement).'));
  }
  put(rootEl, placeFields(page, it, set), actions);
}

// Le rôle d'un élément sans variable est le sien ; celui d'une variable locale vaut pour tous les éléments qui la
// montrent, et pour « vars » : le cœur refuse qu'elle soit commande ici et indicateur là.
function setRole(page, it, role) {
  const fields = fieldsOf(page);
  changeView(page, (m) => {
    const same = (said) => !it.loose && (said === it.v.id || said === it.v.name);
    for (const item of m.items || []) {
      if (isDecor(item.kind) || (it.loose ? item.id !== it.key : !same(item.var))) continue;
      item.role = role;
      const forms = it.loose ? (role === 'control' ? CONTROLS : INDICATORS).map(([kind]) => kind) : formsFor(it.type, role === 'control', fields).map(([id]) => id);
      if (!forms.includes(item.kind)) {
        item.kind = forms[0];
        delete item.w;
        delete item.h;
      }
    }
    for (const line of m.vars || []) {
      if (same(line.var)) line.role = role;
    }
  });
}
