// doc.js — un VI ouvert dans un onglet : l'arbre de ses diagrammes, ses identifiants, l'annulation,
// et les opérations qui dépendent des cadres (tunnels créés au passage d'un bord, changement de cadre).
//
// Le document est lui-même le diagramme du VI : { nodes, wires }. Chaque structure porte un
// diagramme de même forme par cadre ; un cadre peut porter en plus sa largeur (w, séquence à plat),
// les valeurs de son cas (values) et la marque du cas par défaut (default). Un « cadre » se désigne par { owner, frame } : la structure
// propriétaire et le numéro de son cadre ; owner est nul pour le diagramme du VI.
//
// Une extrémité de fil se désigne par { node, pin, side } : side vaut 'inner' pour la face intérieure
// d'une structure (ce que voient ses cadres), 'outer' pour tout le reste. Sur la face intérieure,
// frame dit dans quel cadre l'extrémité se câble ; à défaut, c'est le cadre affiché.
//
// Un tunnel porte sa nature (kind) : 'in', 'out', 'shift' (registre à décalage d'une boucle), ou
// 'pass' pour le passage d'une séquence : un cadre y câble une valeur, les cadres suivants la lisent.
// Un registre peut travailler sur une variable (var : son identifiant, 0.20) au lieu d'une copie : il
// la lit au début de chaque tour et y écrit à la fin. Il compte alors parmi les usages de la variable
// (voir registersOn), sans être un accès : ce n'est pas un nœud « var ».
//
// Les variables du VI sont dans doc.variables : { id, name, type, scope, default }. Un nœud « var » est
// un accès à l'une d'elles, ou à une variable globale du projet : props.var donne son identifiant,
// props.access vaut 'read' ou 'write'. Une variable du VI n'existe que tant que quelque chose s'en sert (voir usesOf).

import { emit } from './events.js';
import { clamp, snap, clone } from './util.js';
import {
  STRUCT, STRUCT_MIN_W, minHeight, FRAME_MIN_W, MAX_FRAMES, isStructure, isLoop, isFlat, shownFrame, visibleFrames, frameStart,
  caseKind, borderSlots, passageSpan, throughFrames, freeSpecializeKind, orderSpecializeTypes, normalizeEvents, eventKey, callbacksOf,
} from './structures.js';
import { splitType, isConcrete, isIntegerType, isUnarrayable, MAX_RANK, enumValues, isGenericType, isKnownValueType } from './types.js';
import { ROUTE_MAX } from './geometry.js';
import { REPEAT_PROP, repeatOf, repeatedPinId } from './blocks.js';
import { CODE_MIN_W, CODE_MIN_H, codePins, freePinId, renameInCode } from './code.js';
import { DIRECTIVES } from './macrolist.js';
import { holdersOf, parentsOf, dockOf, MENU_LINES } from './sheet.js';
import { onPanel } from './elements.js';
import { NEW_DESIGN } from './scale.js';
import { rulesOf, followed } from './rules.js';

// Variables globales d'un projet : [{ id, name, type, default, const, description }]. Fournies par l'état de l'éditeur
// (voir store.js), qui les tient du serveur ; null tant que le projet n'est pas connu.
let globalsOf = () => null;
export function setGlobalsProvider(fn) {
  globalsOf = fn;
}
// Les mêmes, ou null si l'on ne sait pas ce que le projet déclare : rien ne se retire d'un VI sur cette ignorance.
function knownGlobalsOf(project) {
  const list = globalsOf(project);
  return Array.isArray(list) ? list : null;
}
// Les VI de rappel que la vue web du projet donne à ses éléments (formats 7 et 9 des vues) : [{ element, var, on, key }], key
// disant l'événement s'il n'est pas le changement de la variable. Fournis de même ; rien, pour un VI qui n'est pas le VI
// principal.
let viewCallbacksOf = () => [];
export function setViewCallbacksProvider(fn) {
  viewCallbacksOf = fn;
}

// Les constantes du VI doc qui sont l'ID de l'élément name de sa face-avant (format 54) : les identifiants de leurs nœuds.
// Fournies de même.
let idConstantsOf = () => new Set();
export function setIdConstantsProvider(fn) {
  idConstantsOf = fn;
}

export const SCOPES = { local: 'locale', in: 'entrée du VI', out: 'sortie du VI', inout: 'entrée et sortie du VI', global: 'globale' };

// Portées qu'une variable du VI peut avoir. Une entrée (in, inout) a toujours un type déclaré.
const VI_SCOPES = new Set(['local', 'in', 'out', 'inout']);
export const isInputScope = (scope) => scope === 'in' || scope === 'inout';

function normalizeVariable(v) {
  const scope = VI_SCOPES.has(v.scope) ? v.scope : 'local';
  // Une entrée ou une sortie générique (0.55) garde son type : « num », « any », « any[] »…
  const generic = scope !== 'local' && isGenericType(v.type);
  const type = isConcrete(v.type) || generic ? v.type : (isInputScope(scope) ? 'f64' : 'auto');
  const out = { id: String(v.id), name: String(v.name ?? '').trim(), type, scope };
  if (v.default !== undefined && v.default !== null) out.default = v.default;
  // Un entier affiché en hexadécimal ou en binaire garde sa base d'un enregistrement à l'autre.
  if ((v.base === 'hex' || v.base === 'bin') && isIntegerType(type)) out.base = v.base;
  // Une entrée ou une sortie répétable (0.18, 0.21) le reste, avec sa forme variadique (0.22). Jusqu'à
  // la 0.21, la case se perdait à la réouverture du VI, et l'enregistrer la retirait.
  if (v.repeat === true && (scope === 'in' || scope === 'out')) {
    out.repeat = true;
    if (v.form === 'c' || v.form === 'template') out.form = v.form;
  }
  return out;
}

// Un fil : { id, from, to }, et route quand son tracé a été choisi à la main (voir geometry.js).
// Un élément de la face-avant (0.59) : la commande ou l'indicateur d'une variable (« var »), celui d'une variable globale
// du projet (« global », format 45), ou un décor (« id », « kind » : « text », « frame » ; « panel », « tabs », format
// 48 ; « menu », format 49 ; « line », « shape », et « clock », l'heure du PC, format 55 ; « popup », une autre fenêtre,
// format 56 ; « web », la page que dit sa fiche, format 57 ; « name », l'ID que l'utilisateur voit et règle). Sa place, sa
// taille et ses réglages s'écrivent tels quels ; ce qui n'est rien de cela est écarté. « var » l'emporte sur « global », comme
// dans le cœur (model.cpp).
const PANEL_DECORS = ['text', 'frame', 'panel', 'tabs', 'menu', 'line', 'shape', 'clock', 'web', 'popup'];
const PAGES_MAX = 100;                                  // des onglets en ont cent au plus
const BAR_SIDES = ['bottom', 'left', 'right', 'none'];  // la barre d'onglets ; en haut, d'office, ne s'écrit pas

// Les menus d'une barre de menus sur une face-avant (format 49), comme le cœur les lit (panelMenus, model.cpp) : un
// menu dit son nom, son titre, s'il est grisé, et ses articles, qui disent de même les leurs, ou { sep: true }. Un nom
// qui ne convient pas ou qui sert déjà dans la barre, une ligne de trop sont écartés.
function settledMenus(said) {
  const names = new Set();
  let lines = 0;
  const entry = (x) => {
    const id = x && typeof x.id === 'string' ? x.id : '';
    if (lines >= MENU_LINES || !isItemName(id) || names.has(id)) return null;
    names.add(id);
    lines++;
    return { id, ...(typeof x.title === 'string' && x.title ? { title: x.title } : {}), ...(x.dimmed === true ? { dimmed: true } : {}) };
  };
  const menus = [];
  for (const m of Array.isArray(said) ? said : []) {
    const menu = entry(m);
    if (!menu) continue;
    const rows = [];
    for (const a of Array.isArray(m.items) ? m.items : []) {
      if (a?.sep === true) {
        if (lines >= MENU_LINES) break;
        lines++;
        rows.push({ sep: true });
      } else {
        const article = entry(a);
        if (article) rows.push(article);
      }
    }
    menus.push(rows.length ? { ...menu, items: rows } : menu);
  }
  return menus;
}

// Les fenêtres d'une IHM en plus de la sienne (format 56 des VI, format 12 des vues), comme le cœur les lit (settlePopups,
// model.cpp) : l'une n'est dans rien, et se voit quel que soit l'écran ; un réglage à sa valeur d'office ne s'écrit pas ; sa
// place à l'ouverture (« at ») est faite de deux nombres ; celle dont elle dépend (« parent ») en est une autre de la liste, ou
// celle du programme.
const POPUP_PLACE = 100000;
export function settlePopups(popups) {
  const parents = parentsOf(popups);
  for (const item of popups) {
    for (const k of ['in', 'page', 'screen', 'tab', 'invisible']) delete item[k];
    for (const k of ['shown', 'modal', 'top']) if (item[k] !== true) delete item[k];
    for (const k of ['closable', 'movable', 'resizable']) if (item[k] !== false) delete item[k];
    if (Array.isArray(item.at) && item.at.length === 2 && item.at.every(Number.isFinite)) item.at = item.at.map((v) => Math.round(clamp(v, 0, POPUP_PLACE)));
    else delete item.at;
    if (parents.get(item.id)) item.parent = parents.get(item.id);
    else delete item.parent;
  }
}

// Un panneau, des onglets sur une face-avant (format 48), comme le cœur les lit (model.cpp). Des onglets : leurs
// « pages » — chacune un nom qui convient, une fois, cent au plus —, le côté de leur barre (« side »), la variable de
// l'onglet montré (« pageVar »). Un élément : ce qui le contient (« in », l'identifiant d'un panneau ou d'onglets de
// cette face-avant — ni lui-même, ni une boucle, ni plus de huit l'un dans l'autre : holdersOf) et, dans des onglets,
// son onglet (« page », un des leurs). Ce qui ne tient pas est écarté.
// Et une barre de menus (format 49) : ses « menus », le bord où elle se colle (« dock » ; en haut, d'office, ne s'écrit
// pas), la variable qui reçoit le nom de l'article choisi (« menuVar »).
function settleHolders(items) {
  settlePopups(items.filter((it) => !it.var && !it.global && it.kind === 'popup'));
  for (const item of items) {
    if (!item.var && !item.global && item.kind === 'menu') {
      const menus = settledMenus(item.menus);
      if (menus.length) item.menus = menus;
      else delete item.menus;
      if (dockOf(item) === 'top') delete item.dock;
      if (typeof item.menuVar !== 'string' || !item.menuVar) delete item.menuVar;
    }
    if (item.var || item.global || item.kind !== 'tabs') continue;
    const seen = new Set();
    const pages = [];
    for (const p of Array.isArray(item.pages) ? item.pages : []) {
      const id = p && typeof p.id === 'string' ? p.id : '';
      if (pages.length >= PAGES_MAX || !isItemName(id) || seen.has(id)) continue;
      seen.add(id);
      pages.push(typeof p.title === 'string' && p.title ? { id, title: p.title } : { id });
    }
    if (pages.length) item.pages = pages;
    else delete item.pages;
    if (!BAR_SIDES.includes(item.side)) delete item.side;
    if (typeof item.pageVar !== 'string' || !item.pageVar) delete item.pageVar;
  }
  const inside = holdersOf(items.map((it) => ({ id: panelKey(it), kind: it.var || it.global ? '' : it.kind, in: typeof it.in === 'string' && it.in ? 'd:' + it.in : undefined })));
  const byKey = new Map(items.map((it) => [panelKey(it), it]));
  for (const item of items) {
    const holder = byKey.get(inside.get(panelKey(item)));
    if (!holder && 'in' in item) delete item.in;
    if ('page' in item && (holder?.kind !== 'tabs' || !(holder.pages || []).some((p) => p.id === item.page))) delete item.page;
  }
}

function normalizePanel(panel) {
  const seen = new Set();
  const out = [];
  for (const it of Array.isArray(panel?.items) ? panel.items : []) {
    if (!it || typeof it !== 'object') continue;
    const key = typeof it.var === 'string' && it.var ? 'v:' + it.var
      : typeof it.global === 'string' && it.global ? 'g:' + it.global
        : typeof it.id === 'string' && it.id && PANEL_DECORS.includes(it.kind) ? 'd:' + it.id : null;
    if (!key || seen.has(key)) continue;
    seen.add(key);
    const item = { ...it };
    if (key.startsWith('v:')) delete item.global;
    for (const k of ['x', 'y', 'w', 'h']) {
      if (k in item) item[k] = Math.round(Number(item[k]) || 0);
    }
    out.push(item);
  }
  settleHolders(out);
  return out;
}

export const panelKey = (item) => (item.var ? 'v:' + item.var : item.global ? 'g:' + item.global : 'd:' + item.id);
// La clé sous laquelle un décor nomme la variable qu'il règle quand on s'en sert : celle de l'onglet montré, celle de
// l'article choisi ; rien pour un autre élément.
const tellerOf = (item) => (item.var || item.global ? undefined : { tabs: 'pageVar', menu: 'menuVar' }[item.kind]);

// Ce qu'un graphe, un arbre de la face-avant montre avec sa variable (« more ») : chacune une fois, et jamais la sienne. Quand
// il n'en reste aucune, la clé s'en va.
function setMore(item, ids) {
  const more = [...new Set(ids)].filter((id) => id !== (item.var || item.global));
  if (more.length) item.more = more;
  else delete item.more;
}

// Les réglages d'un élément de la face-avant qui suivent une variable (« rules », rules.js, format 58). now(variable) : celle qu'ils
// suivent désormais, ou rien si elle n'est plus là : la règle s'en va, et la clé avec la dernière.
function setFollowed(item, now) {
  if (!item.rules) return;
  const rules = rulesOf(item).filter((rule) => now(rule.var)).map((rule) => ({ ...rule, var: now(rule.var) }));
  if (rules.length) item.rules = rules;
  else delete item.rules;
}

// Un nœud qui vise un élément de l'IHM : « Propriétés » (format 47), « Méthode » (format 52).
export const aimsIhm = (node) => node?.type === 'ihmprop' || node?.type === 'ihmcall';

// Ce qui vise par son ID un élément de la vue web parmi ids, dans un diagramme, structures comprises : les réglages d'un nœud
// « Propriétés » (format 47) ou « Méthode » (format 52), un geste qu'attend un cadre d'une structure d'événements (format 51).
// Chacun a « element ».
export function aimedAt(nodes, ids) {
  return (nodes || []).flatMap((node) => [
    ...(aimsIhm(node) && ids.has(node.props?.element) ? [node.props] : []),
    ...(node.frames || []).flatMap((f) => [...(node.type === 'event' ? f.values || [] : []).filter((e) => ids.has(e.element)), ...aimedAt(f.nodes, ids)]),
  ]);
}

// De même les constantes de texte qui sont l'ID d'un élément (format 54) : celles, parmi « constants » — les nœuds que
// l'analyse a vus mener à l'entrée « ID » d'un nœud de l'IHM —, qui valent l'un de ces ID. Chacune a « value ».
export function writtenAt(nodes, constants, ids) {
  return (nodes || []).flatMap((node) => [
    ...(constants.has(node.id) && node.type === 'const.string' && ids.has(node.props?.value) ? [node.props] : []),
    ...(node.frames || []).flatMap((f) => writtenAt(f.nodes, constants, ids)),
  ]);
}

// Par quoi commence l'ID d'office d'un décor de face-avant, par sa sorte : « Texte1 », « Cadre2 ». Les mêmes que le cœur, qui
// en donne un aux décors d'un fichier d'avant (decorStem, src/model.cpp).
export const DECOR_STEMS = { text: 'Texte', frame: 'Cadre', panel: 'Panneau', tabs: 'Onglets', menu: 'Menu', line: 'Trait', shape: 'Forme', clock: 'Horloge', web: 'Page', popup: 'Fenetre' };

// Ce qui nomme un élément de l'IHM, un écran, un onglet, une entrée de menu : la règle du cœur (isItemName, src/view.cpp).
export const isItemName = (name) => /^[A-Za-z][A-Za-z0-9_-]{0,39}$/.test(name) && !/^filaire/i.test(name);

// Ce qui empêche un élément de l'IHM — d'une vue web, ou un décor d'une face-avant — de prendre l'ID id ; '' si rien. taken :
// ceux des autres.
export function idProblem(id, taken) {
  if (!id) return 'Un élément a toujours un ID.';
  if (!isItemName(id)) {
    return 'Un ID : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus, sans commencer par « filaire ».';
  }
  return taken.includes(id) ? `Un autre élément a déjà l'ID « ${id} ».` : '';
}

// L'IHM du programme (0.61, « ihm » de la face-avant) : quand ce VI est le VI principal du projet, sa face-avant est l'IHM
// du programme construit. « on » : en service ; « title » : le titre de la fenêtre (vide : le nom du projet) ; « zone » :
// la partie de la feuille que la fenêtre montre ; « end » : « close » si la fenêtre se ferme quand le diagramme a fini ;
// « stop » : la commande booléenne que la fermeture de la fenêtre met à vrai. Depuis la 0.62, « start » : la fenêtre au
// démarrage, « maximized » (agrandie) ou « fullscreen » (en plein écran), absente : à la taille de la zone ; « fit » :
// « scale » si la zone se met à l'échelle de la fenêtre, absente : elle garde sa taille. null : ce VI n'en dit rien.
export const IHM_ZONE = { x: 0, y: 0, w: 640, h: 480 };
export const IHM_MIN = 80;        // les côtés d'une zone : pas moins
export const IHM_MAX = 10000;     // ni plus
const whole = (v, low, high, def) => (v === null || v === undefined || v === '' || !Number.isFinite(Number(v)) ? def : Math.min(high, Math.max(low, Math.round(Number(v)))));
export function normalizeIhm(ihm) {
  if (!ihm || typeof ihm !== 'object' || Array.isArray(ihm)) return null;
  const z = ihm.zone && typeof ihm.zone === 'object' ? ihm.zone : {};
  const out = {
    on: ihm.on === true,
    zone: { x: whole(z.x, 0, 100000, IHM_ZONE.x), y: whole(z.y, 0, 100000, IHM_ZONE.y), w: whole(z.w, IHM_MIN, IHM_MAX, IHM_ZONE.w), h: whole(z.h, IHM_MIN, IHM_MAX, IHM_ZONE.h) },
  };
  if (typeof ihm.title === 'string' && ihm.title.trim()) out.title = ihm.title.trim().slice(0, 100);
  if (ihm.end === 'close') out.end = 'close';
  if (typeof ihm.stop === 'string' && ihm.stop) out.stop = ihm.stop;
  if (ihm.start === 'maximized' || ihm.start === 'fullscreen') out.start = ihm.start;
  if (ihm.fit === 'scale') out.fit = 'scale';
  return out;
}

function normalizeWire(w) {
  const wire = { id: w.id, from: [...w.from], to: [...w.to] };
  if (Array.isArray(w.route) && w.route.length % 2 === 1 && w.route.length <= ROUTE_MAX && w.route.every(Number.isFinite)) wire.route = [...w.route];
  return wire;
}

function normalizeDiagram(d) {
  return {
    nodes: (d?.nodes || []).map(normalizeNode),
    wires: (d?.wires || []).filter((w) => Array.isArray(w.from) && Array.isArray(w.to)).map(normalizeWire),
  };
}

function normalizeNode(n) {
  const node = { id: n.id, type: n.type, x: n.x || 0, y: n.y || 0, props: n.props || {} };
  if (node.type === 'format' || node.type === 'printf' || node.type === 'scan') node.props.format = String(node.props.format ?? '');   // 0.24
  if (node.type === 'code') {
    // Nœud de code C++ : ses dimensions, et des listes de broches qui en soient (voir code.js).
    node.w = Math.max(CODE_MIN_W, n.w || 280);
    node.h = Math.max(CODE_MIN_H, n.h || 140);
    node.props.text = String(node.props.text ?? '');
    for (const side of ['inputs', 'outputs']) {
      node.props[side] = codePins(node, side).map((p) => ({ id: p.id, name: String(p.name ?? ''), type: String(p.type ?? '') }));
    }
  }
  if (isStructure(node)) {
    node.w = Math.max(STRUCT_MIN_W, n.w || 240);
    node.h = Math.max(minHeight(node), n.h || 160);
    node.tunnels = (n.tunnels || []).map((t) => {
      const tunnel = { id: t.id, kind: t.kind, y: t.y || 0 };
      if (t.mode === 'index' && t.kind !== 'shift') tunnel.mode = 'index';
      if (t.kind === 'shift' && typeof t.var === 'string' && t.var) tunnel.var = t.var;
      return tunnel;
    });
    // Un cadre pour une boucle, deux pour une désactivation ; une condition en a au moins deux, une
    // séquence et une spécialisation (0.57) au moins un.
    const given = Array.isArray(n.frames) ? n.frames.slice(0, MAX_FRAMES) : [];
    const fixed = !STRUCT[node.type].many;
    const least = fewestFrames(node);
    const count = fixed ? STRUCT[node.type].frames : Math.max(least, given.length);
    node.frames = Array.from({ length: count }, (_, k) => normalizeFrame(given[k]));
    if (isFlat(node)) {
      // Séquence à plat : chaque cadre a sa largeur, et celle de la structure en est la somme.
      const share = Math.max(FRAME_MIN_W, Math.round(node.w / count / 10) * 10);
      for (const frame of node.frames) frame.w = Math.max(FRAME_MIN_W, frame.w || share);
      node.w = node.frames.reduce((sum, frame) => sum + frame.w, 0);
    } else {
      for (const frame of node.frames) delete frame.w;
    }
    if (node.type === 'event') {
      // Une structure d'événements (format 46) : chaque cadre dit ses événements, des objets que normalizeFrame ne
      // connaît pas. Les garder ici, comme le cœur le fait, sans quoi l'enregistrement les effacerait.
      node.frames.forEach((frame, k) => {
        frame.values = normalizeEvents(given[k]?.values);
        delete frame.default;
      });
      node.h = Math.max(minHeight(node), node.h);   // un geste (format 51) donne des bornes de plus à son cadre
    }
    if (node.type === 'case') {
      // Ce sur quoi la condition aiguille est écrit une fois pour toutes : cela ne dépend plus des
      // valeurs saisies ensuite. Sur un booléen, ses cas n'ont ni valeurs ni cas par défaut.
      const kind = caseKind(node);
      // Le nom de l'énumération (0.39) n'a de sens que pour une condition qui aiguille sur elle.
      if (kind === 'enum') node.props.type = String(node.props.type || '');
      else delete node.props.type;
      if (kind === 'bool') {
        delete node.props.selector;
        for (const frame of node.frames) {
          delete frame.values;
          delete frame.default;
        }
      } else {
        node.props.selector = kind;
        for (const frame of node.frames) frame.values = frame.values || [];
      }
    }
  }
  return node;
}

// Cadre d'une structure : un diagramme, et ce qui lui est propre.
function normalizeFrame(f) {
  const frame = normalizeDiagram(f);
  if (f?.w > 0) frame.w = f.w;
  if (Array.isArray(f?.values)) frame.values = f.values.filter((v) => typeof v === 'string' || Number.isFinite(v));
  if (f?.default) frame.default = true;
  return frame;
}

// La variable que nomme un nœud « Propriétés » (format 47) ou « Méthode » (format 52) d'un élément de l'IHM, comme un accès
// nomme la sienne : celle du VI qu'il vise (« var »), ou la globale (« global »). Rien pour un autre nœud, ni pour celui qui
// vise un élément de la vue web, un décor de la face-avant, la fenêtre. Le serveur rend un VI tel que le cœur l'a lu
// (normalizeIhmProp et normalizeIhmCall, src/model.cpp) : le nœud arrive ici avec une seule cible.
const aimedBy = (node) => (aimsIhm(node) ? node.props.var || node.props.global || '' : '');
// Ce nœud vise la variable « id » de ce VI, là où elle est : celle du VI s'il la déclare, la globale sinon.
function aimAt(doc, node, id) {
  delete node.props.var;
  delete node.props.global;
  node.props[doc.variable(id) ? 'var' : 'global'] = id;
}

const emptyFrame = () => ({ nodes: [], wires: [] });

// Les événements des cadres d'une structure d'événements (format 46) qui nomment une variable (« var »), comme un accès
// nomme la sienne : la valeur changée de sa commande, un geste sur l'élément qui la montre (format 51). Rien pour un autre nœud.
const listenedBy = (node) => (node.type === 'event' ? (node.frames || []).flatMap((frame) => (frame.values || []).filter((e) => e.var)) : []);

// Ce qui, dans un nœud, nomme un décor de la face-avant (« decor ») : un nœud « Propriétés » ou « Méthode », un geste qu'attend
// un cadre.
const decorAims = (node) => [...(aimsIhm(node) ? [node.props] : []), ...(node.type === 'event' ? (node.frames || []).flatMap((f) => f.values || []) : [])].filter((x) => x.decor);

// Le moins de cadres qu'une structure garde : un pour une séquence, une spécialisation (0.57) ou une structure
// d'événements (format 46), sinon ceux qu'elle a en naissant.
const fewestFrames = (node) => (node.type === 'sequence' || node.type === 'specialize' || node.type === 'event' ? 1 : STRUCT[node.type].frames);

// Valeur d'un cas, réécrite pour un sélecteur d'une autre nature ; null si elle n'a pas d'équivalent.
function convertCaseValue(v, kind) {
  if (kind === 'string') return String(v);
  if (typeof v === 'number') return v;
  if (!/^\s*[+-]?\d+\s*$/.test(v)) return null;
  const n = Number(v);
  return n >= -2147483648 && n <= 2147483647 ? n : null;
}

// La même, quand une énumération est en jeu (0.39) : la condition node passe à la nature kind (enumType : le nom
// de l'énumération, si c'en est une). La valeur d'une énumération devient son entier ou son nom ; un entier
// ou un nom devient la valeur de l'énumération qui vaut cet entier ou porte ce nom ; d'une énumération à une
// autre, les valeurs de même nom se retrouvent.
function caseValueConverter(node, kind, enumType) {
  const from = caseKind(node);
  const before = from === 'enum' ? enumValues(node.props.type) || [] : null;
  const after = kind === 'enum' ? enumValues(enumType) || [] : null;
  return (v) => {
    let plain = v;
    if (before) {
      const value = before.find((x) => x.id === v);
      if (!value) return null;
      plain = kind === 'int' ? value.value : value.name;
    }
    if (!after) return convertCaseValue(plain, kind);
    const found = after.find((x) => (typeof plain === 'number' ? x.value === plain : x.name === plain));
    return found ? found.id : null;
  };
}

// La première valeur d'une énumération qui ne mène encore à aucun cas de la condition ; null s'il n'y en a plus.
function freeEnumValue(node) {
  const taken = new Set(node.frames.flatMap((frame) => frame.values || []));
  return (enumValues(node.props.type) || []).find((v) => !taken.has(v.id)) || null;
}

// Retire les fils qui ne relient pas deux broches de leur propre diagramme (fichier modifié à la
// main) : l'éditeur ne saurait ni les dessiner ni les supprimer. Renvoie le nombre de fils retirés.
function dropStrayWires(diagram, ownerId) {
  const ids = new Set(diagram.nodes.map((n) => n.id));
  if (ownerId) ids.add(ownerId);
  const before = diagram.wires.length;
  diagram.wires = diagram.wires.filter((w) => ids.has(w.from[0]) && ids.has(w.to[0]));
  let dropped = before - diagram.wires.length;
  for (const n of diagram.nodes) {
    for (const frame of n.frames || []) dropped += dropStrayWires(frame, n.id);
  }
  return dropped;
}

const tunnelKind = (node, id) => node.tunnels?.find((t) => t.id === id)?.kind || null;
const sameEnd = (a, b) => a[0] === b[0] && a[1] === b[1];

// Nombre de dimensions de ce que fournit une source, ou null s'il n'est pas connu.
function sourceRank(type) {
  const { base, rank } = splitType(type);
  if (base === 'unknown' || (base === 'any' && rank === 0)) return null;
  return rank;
}

// Ce qu'une destination accepte : { rank, exact } (exactement ce nombre de dimensions, ou au moins
// autant pour une entrée générique), ou null si elle prend ce qu'on lui donne.
function rankNeeded(type) {
  const { base, rank } = splitType(type);
  if (base === 'unknown') return null;
  return { rank, exact: base !== 'any' };
}

// Macro d'un VI (0.25) : { name, value, description, active }. Le nom et la valeur se vérifient à
// l'analyse ; une macro en cours de saisie, au nom vide, reste dans la liste.
// Une ligne d'une liste de macros sous sa forme enregistrée, sans ses champs vides : une macro (0.25), une
// macro-fonction ou une directive (0.28), dans l'ordre des clés qu'écrit le cœur.
export function normalizeMacro(m) {
  if (m.directive) {
    const out = { directive: String(m.directive) };
    const key = DIRECTIVES[m.directive]?.text;
    if (key) out[key] = String(m[key] ?? '');
    if (m.description) out.description = String(m.description);
    if (m.active === false && DIRECTIVES[m.directive]?.switchable) out.active = false;
    return out;
  }
  const out = { name: String(m.name || '') };
  const fn = Array.isArray(m.params);
  if (fn) out.params = m.params.map(String);
  if (m.value) out.value = String(m.value);
  if (fn && m.statement) out.statement = true;
  if (fn && m.result) out.result = String(m.result);
  if (m.description) out.description = String(m.description);
  if (m.active === false) out.active = false;
  return out;
}

// Les identifiants qu'une liste a donnés — les variables d'un VI (« v »), les décors de sa face-avant (« d »), les types d'un
// projet (« t »), les champs d'un cluster (« f »), les valeurs d'une énumération (« v ») —, chacun avec le dernier nom de ce qu'il
// désignait, les plus récents à la fin. Celui de ce qui a quitté la liste ne se redonne pas à autre chose : ce qui le nomme encore
// prendrait la nouvelle venue pour la disparue.
export class GivenIds {
  constructor(prefix) {
    this.prefix = prefix;
    this.names = new Map();
  }

  // Retient ce que la liste porte à présent.
  note(list) {
    for (const { id, name } of list) {
      this.names.delete(id);
      this.names.set(id, name);
    }
  }

  // L'identifiant qu'a laissé le dernier de ce nom à partir ; rien s'il n'y en a pas. here : ceux d'à présent.
  left(name, here) {
    return [...this.names].filter(([id, said]) => said === name && !here.has(id)).pop()?.[0] || null;
  }

  // Un identifiant qui n'a pas servi.
  next(here) {
    const rank = (id) => (id?.[0] === this.prefix && /^\d+$/.test(id.slice(1)) ? Number(id.slice(1)) : 0);
    return this.prefix + (1 + Math.max(0, ...[...here, ...this.names.keys()].map(rank)));
  }
}

export class Doc {
  constructor(project, name, data) {
    this.project = project;
    this.name = name;
    this.description = data?.description || '';
    // Un membre d'une classe (0.41), sous la clé « Classe:membre » : son rôle et sa portée.
    this.role = data?.role === 'constructor' || data?.role === 'destructor' ? data.role : 'method';
    this.isPrivate = data?.access === 'private';
    // Depuis la 0.44 : protégée, virtuelle, virtuelle pure (qui est aussi virtuelle).
    this.isProtected = data?.access === 'protected';
    this.isPure = !!data?.pure;
    this.isVirtual = this.isPure || !!data?.virtual;
    // Une surcharge (0.45) : le nom de la fonction dont ce VI, ou cette méthode, en est une ; vide : son nom de fichier.
    this.overload = typeof data?.overload === 'string' ? data.overload : '';
    // Un opérateur de la classe (0.46) : son symbole, « + »… ; vide pour une méthode ordinaire.
    this.op = typeof data?.operator === 'string' ? data.operator : '';
    // Une méthode de classe, une méthode constante (0.47).
    this.isStatic = !!data?.static;
    this.isConst = !!data?.const;
    const root = normalizeDiagram(data?.diagram);
    this.nodes = root.nodes;
    this.wires = root.wires;
    this.variables = (data?.variables || []).filter((v) => v && v.id).map(normalizeVariable);
    this.macros = (Array.isArray(data?.macros) ? data.macros : []).filter((m) => m && typeof m === 'object').map(normalizeMacro);
    // Sa face-avant (0.59) : les éléments posés ou réglés ; les autres entrées et sorties s'y placent d'office (face.js).
    this.panel = normalizePanel(data?.panel);
    // Les identifiants que ce VI a portés depuis qu'il est ouvert (ownId) : « v », ses variables ; « d », les décors de sa
    // face-avant. Et ce que le dernier geste a créé : « v:v3 », « d:d2 ».
    this.given = { v: new GivenIds('v'), d: new GivenIds('d') };
    this.fresh = null;
    this.noteIds();
    // L'élément d'une globale que le projet n'a plus (un VI venu d'un autre projet, un fichier retouché à la main) en est
    // retiré : le VI est alors à enregistrer, comme après la réparation d'un fil.
    const globals = knownGlobalsOf(project);
    const placed = this.panel.length;
    if (globals) this.panel = this.panel.filter((it) => !it.global || globals.some((g) => g.id === it.global));
    this.strayGlobals = placed - this.panel.length;
    // L'IHM du programme (0.61) : ses réglages, s'il en a.
    this.ihm = normalizeIhm(data?.panel?.ihm);
    // Sa commande d'arrêt : une variable du VI, ou une globale posée sur la face-avant.
    if (this.ihm?.stop && !this.variables.some((v) => v.id === this.ihm.stop) && !this.panel.some((it) => it.global === this.ihm.stop)) delete this.ihm.stop;
    // De même les variables que ses autres éléments nomment en plus de la leur.
    this.dropStrays((id) => this.variables.some((v) => v.id === id));
    // Ce que la vue en garde, et qui ne s'enregistre pas : la face montrée (le diagramme, ou la face-avant), le mode
    // (« use » : on s'en sert ; « edit » : on la dispose), les éléments choisis, les valeurs réglées et les valeurs lues.
    this.face = false;
    this.faceMode = 'use';
    this.faceSel = new Set();
    this.faceFront = '';          // la fenêtre courante de la feuille : le nom de son décor (face.js, « Les fenêtres »)
    this.faceScroll = null;       // jusqu'où la feuille a défilé : [gauche, haut]
    this.faceNow = new Map();
    this.faceSeen = new Map();
    this.faceFresh = new Set();
    this.faceLatched = new Set();
    this.faceLoop = false;
    this.faceWait = false;   // en continu : il attend que la tâche d'avant ait fini pour repartir
    this.faceMine = new Map();   // commande réglée pendant l'exécution -> version de l'état du programme qui la connaît (Infinity : pas encore)
    this.faceSeq = new Map();    // commande -> rang de son dernier réglage envoyé
    this.faceLate = new Map();   // commande -> dernier état écarté en attendant la réponse à son réglage
    // Graphes déroulants (0.60) : ce que chaque indicateur tracé a reçu, écriture après écriture (plot.js), et la
    // longueur demandée au programme pour chacun.
    this.faceTrails = new Map();
    this.faceTraced = {};
    this.facePictures = new Map();   // indicateur -> la dernière image qu'on en a vue (face.js, pictureFor)
    this.faceViews = new Map();   // élément -> ce que son graphe garde d'un dessin au suivant : son zoom, ses courbes cachées
    this.facePages = new Map();   // des onglets -> l'onglet qu'ils montrent, sur la feuille qu'on dispose comme sur celle qui sert
    // Format 47 : élément -> les réglages que le diagramme lui a écrits pendant la dernière exécution (le nœud « Propriétés »)
    this.faceProps = new Map();
    this.faceMenus = new Map();   // une barre de menus -> l'entrée que sa fiche règle, sur la feuille qu'on dispose (menuedit.js)
    this.faceRun = { state: 'idle' };
    this.faceDialog = null;      // la boîte de dialogue que le VI exécuté attend qu'on referme (0.61)
    this.faceAnswered = 0;       // la dernière à laquelle on a répondu
    this.faceNoticed = 0;        // la dernière de ses notifications qu'on a montrée
    this.converted = !!data?.converted;   // lu dans un format antérieur : voir DiagramView.settleConverted
    this.repaired = dropStrayWires(this, null);
    this.dirty = this.repaired > 0 || this.strayGlobals > 0;
    this.version = 0;
    this.undoStack = [];
    this.redoStack = [];
    this.view = { x: 0, y: 0, k: 1, fitted: false };
    this.sel = { nodes: new Set(), wires: new Set() };
    this.cache = null;
    this.faceWas = null;   // ce qu'était la face-avant au début du geste en cours (begin)
  }

  toJson() {
    // Le cœur réécrit le numéro de format d'après le contenu (voir Vi::format) : celui qui est donné
    // ici dit seulement qu'il n'y a rien à convertir.
    const out = { format: 6, description: this.description, variables: this.variables, diagram: { nodes: this.nodes, wires: this.wires } };
    if (this.macros.length) out.macros = this.macros;   // 0.25
    if (this.panel.length || this.ihm) out.panel = { ...(this.panel.length ? { items: this.panel } : {}), ...(this.ihm ? { ihm: this.ihm } : {}) };   // 0.59, 0.61
    if (this.role !== 'method') out.role = this.role;   // un membre de classe (0.41)
    if (this.isPrivate) out.access = 'private';
    else if (this.isProtected) out.access = 'protected';   // 0.44
    if (this.isPure) out.pure = true;
    else if (this.isVirtual) out.virtual = true;
    if (this.overload) out.overload = this.overload;   // 0.45
    if (this.op) out.operator = this.op;   // 0.46
    if (this.isStatic) out.static = true;   // 0.47
    if (this.isConst) out.const = true;
    return out;
  }

  // Un membre de classe (0.41) : sa classe, son nom de membre ; vides pour un VI.
  get cls() {
    const colon = this.name.indexOf(':');
    return colon < 0 ? '' : this.name.slice(0, colon);
  }

  get member() {
    const colon = this.name.indexOf(':');
    return colon < 0 ? '' : this.name.slice(colon + 1);
  }

  // ------------------------------------------------------------------------------------------
  // Annulation
  // ------------------------------------------------------------------------------------------

  snapshot() {
    return JSON.stringify([this.description, this.nodes, this.wires, this.variables, this.macros, this.panel, this.ihm]);
  }

  restore(text) {
    const [description, nodes, wires, variables, macros, panel, ihm] = JSON.parse(text);
    this.description = description;
    this.nodes = nodes;
    this.wires = wires;
    this.variables = variables || [];
    this.macros = macros || [];
    this.panel = panel || [];
    this.ihm = ihm || null;
    this.touch();
    this.cleanSelection();
  }

  // Toute modification passe par begin() ... commit() (ou change()) : c'est ce qui alimente l'annulation.
  begin() {
    this.fresh = null;
    this.faceWas = this.faceState();
    this.undoStack.push(this.snapshot());
    if (this.undoStack.length > 200) this.undoStack.shift();
    this.redoStack.length = 0;
  }

  commit() {
    this.prune();
    if (this.faceWas) this.settleDesigns(this.faceWas);   // annuler, rétablir rendent ce qui était écrit
    this.faceWas = null;
    this.cleanSelection();
    this.dirty = true;
    this.version++;
    emit('doc', this);
  }

  change(fn) {
    this.begin();
    fn(this);
    this.commit();
  }

  undo() {
    if (!this.undoStack.length) return;
    this.redoStack.push(this.snapshot());
    this.restore(this.undoStack.pop());
    this.commit();
  }

  redo() {
    if (!this.redoStack.length) return;
    this.undoStack.push(this.snapshot());
    this.restore(this.redoStack.pop());
    this.commit();
  }

  // Des éléments de la vue web ont changé d'ID (map : l'ancien → le nouveau) : les nœuds « Propriétés » qui les visent par
  // cet ID suivent, ici et dans ce que rendraient Ctrl+Z et Ctrl+Y. Ce geste est celui de la vue : il ne s'annule pas
  // d'ici, il se défait en annulant le sien. Rend vrai si quelque chose de ce VI a suivi.
  renameElements(map, constants = new Set()) {
    const follow = (nodes) => {
      const found = aimedAt(nodes, map);
      for (const aim of found) aim.element = map.get(aim.element);
      const written = writtenAt(nodes, constants, map);
      for (const props of written) props.value = map.get(props.value);
      return found.length + written.length > 0;
    };
    const past = (text) => {
      if (![...map.keys()].some((id) => text.includes(JSON.stringify(id)))) return text;
      const state = JSON.parse(text);
      return follow(state[1]) ? JSON.stringify(state) : text;
    };
    this.undoStack = this.undoStack.map(past);
    this.redoStack = this.redoStack.map(past);
    if (!follow(this.nodes)) return false;
    this.commit();
    return true;
  }

  // ------------------------------------------------------------------------------------------
  // Arbre des diagrammes
  // ------------------------------------------------------------------------------------------

  // Tous les nœuds et tous les fils, à toutes les profondeurs, avec le diagramme qui les contient.
  // À invalider (touch) après toute modification de la structure du document.
  index() {
    if (this.cache) return this.cache;
    const nodes = new Map();
    const wires = new Map();
    const walk = (diagram, owner, frame) => {
      for (const node of diagram.nodes) {
        nodes.set(node.id, { node, diagram, owner, frame });
        (node.frames || []).forEach((f, k) => walk(f, node, k));
      }
      for (const wire of diagram.wires) wires.set(wire.id, { wire, diagram, owner, frame });
    };
    walk(this, null, 0);
    this.cache = { nodes, wires };
    return this.cache;
  }

  touch() {
    this.cache = null;
  }

  entry(id) {
    return this.index().nodes.get(id) || null;
  }

  node(id) {
    return this.entry(id)?.node;
  }

  wireEntry(id) {
    return this.index().wires.get(id) || null;
  }

  get nodeCount() {
    return this.index().nodes.size;
  }

  get wireCount() {
    return this.index().wires.size;
  }

  // La sélection ne garde que ce qui existe encore et se voit : rien ne doit pouvoir être supprimé
  // ou déplacé dans le cas masqué d'une condition.
  cleanSelection() {
    const idx = this.index();
    for (const id of [...this.sel.nodes]) {
      if (!idx.nodes.has(id) || !this.isVisible(id)) this.sel.nodes.delete(id);
    }
    for (const id of [...this.sel.wires]) {
      const e = idx.wires.get(id);
      const hidden = e?.owner && (shownFrame(e.owner) !== e.frame || !this.isVisible(e.owner.id));
      if (!e || hidden) this.sel.wires.delete(id);
    }
  }

  diagram(scope) {
    return scope?.owner ? scope.owner.frames[scope.frame] : this;
  }

  // Cadre qui contient un nœud.
  scopeOf(id) {
    const e = this.entry(id);
    return e ? { owner: e.owner, frame: e.frame } : null;
  }

  sameScope(a, b) {
    return (a?.owner || null) === (b?.owner || null) && (!a?.owner || a.frame === b.frame);
  }

  // Cadre où se câble une extrémité : le cadre affiché pour la face intérieure d'une structure
  // (sauf mention contraire), sinon le diagramme qui contient le nœud.
  endpointScope(ep) {
    if (ep.side === 'inner') {
      const node = this.node(ep.node);
      return { owner: node, frame: ep.frame ?? shownFrame(node) };
    }
    return this.scopeOf(ep.node);
  }

  // Cadres emboîtés, du plus extérieur jusqu'à « scope » (le diagramme du VI n'y figure pas).
  chain(scope) {
    const list = [];
    for (let s = scope; s?.owner; s = this.scopeOf(s.owner.id)) list.unshift(s);
    return list;
  }

  // Position sur la feuille de l'origine d'un cadre (le coin haut gauche de sa structure).
  origin(owner) {
    let x = 0;
    let y = 0;
    for (let n = owner; n; n = this.entry(n.id).owner) {
      x += n.x;
      y += n.y;
    }
    return { x, y };
  }

  // Un nœud est visible si tous les cadres qui le contiennent sont affichés.
  isVisible(id) {
    for (let e = this.entry(id); e?.owner; e = this.entry(e.owner.id)) {
      if (!visibleFrames(e.owner).includes(e.frame)) return false;
    }
    return true;
  }

  // Affiche les cadres qui contiennent un nœud (cas d'une condition). Renvoie vrai si l'affichage change.
  reveal(id) {
    let changed = false;
    for (let e = this.entry(id); e?.owner; e = this.entry(e.owner.id)) {
      if (!visibleFrames(e.owner).includes(e.frame)) {
        e.owner.props.shown = e.frame;
        changed = true;
      }
    }
    return changed;
  }

  // ------------------------------------------------------------------------------------------
  // Nœuds et fils
  // ------------------------------------------------------------------------------------------

  // Identifiant inédit dans tout le VI : 'n' pour un nœud, 'w' pour un fil.
  nextId(prefix) {
    const idx = this.index();
    let max = 0;
    for (const id of (prefix === 'w' ? idx.wires : idx.nodes).keys()) {
      const m = /(\d+)$/.exec(id);
      if (m) max = Math.max(max, Number(m[1]));
    }
    return prefix + (max + 1);
  }

  addNode(type, x, y, props = {}, scope = null) {
    const node = { id: this.nextId('n'), type, x, y, props };
    if (type === 'code') {
      node.w = 280;
      node.h = 140;
    }
    if (isStructure(node)) {
      node.w = 240;
      node.h = Math.max(160, minHeight(node) + 20);
      node.tunnels = [];
      node.frames = Array.from({ length: STRUCT[type].frames }, emptyFrame);
      if (type === 'sequence') {
        // À plat par défaut : deux bandes côte à côte.
        node.props = { layout: 'flat', ...node.props };
        if (isFlat(node)) {
          for (const frame of node.frames) frame.w = 160;
          node.w = 320;
        }
      }
      if (type === 'disable') node.props = { state: 'off', ...node.props };   // entourer du code le désactive
      if (type === 'specialize') {
        // Une spécialisation (0.57) naît avec un cadre pour les entiers et un cadre par défaut.
        node.frames[0].values = ['int'];
        node.frames[1].default = true;
      }
      // Une structure d'événements (format 46) naît avec un cadre « fenêtre fermée » : de quoi finir sa boucle, et rien
      // qui manque encore.
      if (type === 'event') {
        node.frames[0].values = [{ event: 'closed' }];
        node.w = 320;   // sa légende nomme les événements du cadre affiché : de quoi en lire deux ou trois
      }
    }
    this.diagram(scope).nodes.push(node);
    this.touch();
    return node;
  }

  // Ajoute un fil dans un cadre. Une destination n'accepte qu'un fil : le nouveau remplace l'ancien.
  addWire(from, to, scope = null) {
    const d = this.diagram(scope);
    d.wires = d.wires.filter((w) => !sameEnd(w.to, to));
    const wire = { id: this.nextId('w'), from: [...from], to: [...to] };
    d.wires.push(wire);
    this.touch();
    return wire;
  }

  removeNodes(ids) {
    for (const id of ids) {
      const e = this.entry(id);
      if (!e) continue;   // déjà parti avec la structure qui le contenait
      e.diagram.nodes = e.diagram.nodes.filter((n) => n.id !== id);
      e.diagram.wires = e.diagram.wires.filter((w) => w.from[0] !== id && w.to[0] !== id);
      this.touch();
    }
    this.cleanSelection();
  }

  removeWires(ids) {
    for (const id of ids) {
      const e = this.wireEntry(id);
      if (!e) continue;
      e.diagram.wires = e.diagram.wires.filter((w) => w.id !== id);
      this.touch();
    }
    this.cleanSelection();
  }

  // Insère une copie de nœuds, et des fils qui les relient, dans un cadre. Tous les identifiants
  // sont renouvelés, à toutes les profondeurs. accept(nœud) permet d'écarter certains nœuds.
  // defs : définition des variables auxquelles ces nœuds accèdent, prise là d'où ils viennent
  // (voir adoptVariable). Renvoie les identifiants des nœuds créés dans le cadre.
  // fixed : nœuds qui ne sont pas copiés mais auxquels les fils copiés restent reliés (la structure
  // dont on duplique un cadre).
  insertCopies(nodes, wires, scope, dx, dy, accept = () => true, defs = {}, fixed = []) {
    let nextNode = Number(this.nextId('n').slice(1));
    let nextWire = Number(this.nextId('w').slice(1));
    const ids = new Map(fixed.map((id) => [id, id]));
    const adopted = new Map();   // variable d'origine -> variable de ce VI

    const adopt = (id) => {
      if (!adopted.has(id)) adopted.set(id, this.adoptVariable(defs[id], id));
      return adopted.get(id);
    };
    // Un décor est « d1 » dans le fichier de son VI, un autre l'est dans celui d'un autre VI : venu d'ailleurs, un nœud vise
    // le décor qui a ici le même ID. S'il n'y en a pas, il garde cet ID pour cible, que l'analyse dit absente.
    const decorHere = (id) => {
      const from = defs['d:' + id];
      if (!from?.name || from.of === this) return id;
      return this.panel.find((it) => !it.var && !it.global && it.name === from.name)?.id || from.name;
    };
    const keep = (list) => list.filter((n) => {
      if (!accept(n)) return false;
      ids.set(n.id, 'n' + nextNode++);
      if (n.type === 'var') n.props.var = adopt(n.props.var);
      for (const t of n.tunnels || []) {
        if (t.var) t.var = adopt(t.var);   // registre sur une variable (0.20)
      }
      for (const e of listenedBy(n)) e.var = adopt(e.var);   // ce qu'écoute une structure d'événements (formats 46 et 51)
      if (aimedBy(n)) aimAt(this, n, adopt(aimedBy(n)));       // variable que vise un nœud « Propriétés » de l'IHM (format 47)
      for (const x of decorAims(n)) x.decor = decorHere(x.decor);
      for (const frame of n.frames || []) frame.nodes = keep(frame.nodes);
      return true;
    });
    const renew = (d) => {
      d.wires = d.wires
        .filter((w) => ids.has(w.from[0]) && ids.has(w.to[0]))
        .map((w) => {
          const copy = { id: 'w' + nextWire++, from: [ids.get(w.from[0]), w.from[1]], to: [ids.get(w.to[0]), w.to[1]] };
          if (w.route) copy.route = [...w.route];   // compté depuis les broches du fil : la copie le garde tel quel
          return copy;
        });
      for (const n of d.nodes) {
        for (const frame of n.frames || []) renew(frame);
        n.id = ids.get(n.id);
      }
    };

    const copy = { nodes: keep(clone(nodes)), wires: clone(wires) };
    renew(copy);
    const target = this.diagram(scope);
    for (const n of copy.nodes) {
      n.x += dx;
      n.y += dy;
      target.nodes.push(n);
    }
    target.wires.push(...copy.wires);
    this.touch();
    return copy.nodes.map((n) => n.id);
  }

  // ------------------------------------------------------------------------------------------
  // Variables
  // ------------------------------------------------------------------------------------------

  globals() {
    return globalsOf(this.project) || [];
  }

  // Variable du VI (et non une globale) portant cet identifiant.
  variable(id) {
    return this.variables.find((v) => v.id === id) || null;
  }

  // Variable désignée par un accès : une variable du VI d'abord, sinon une globale du projet.
  // Renvoie { id, name, type, scope, default } (scope vaut 'global' pour une globale), ou null.
  resolve(id) {
    const own = this.variable(id);
    if (own) return own;
    const g = this.globals().find((x) => x.id === id);
    return g ? { ...g, scope: 'global' } : null;
  }

  // Toutes les variables qu'un accès peut désigner : celles du VI, puis les globales du projet.
  allVariables() {
    const own = new Set(this.variables.map((v) => v.id));
    return [...this.variables, ...this.globals().filter((g) => !own.has(g.id)).map((g) => ({ ...g, scope: 'global' }))];
  }

  // Un nom, une variable : celle qui porte ce nom, s'il y en a une.
  findVariable(name) {
    const wanted = String(name ?? '').trim();
    return (wanted && this.allVariables().find((v) => v.name === wanted)) || null;
  }

  // Nom inédit : « Variable », « Variable 2 »…
  uniqueVariableName(base) {
    const used = new Set(this.allVariables().map((v) => v.name));
    if (!used.has(base)) return base;
    const stem = base.replace(/ \d+$/, '');
    for (let k = 2; ; k++) {
      if (!used.has(`${stem} ${k}`)) return `${stem} ${k}`;
    }
  }

  // Une variable de plus, d'identifiant id s'il est libre (ownId).
  addVariable({ id, name, type, scope, default: def, base }) {
    const v = normalizeVariable({ id: this.ownId('v', name, id), name, type, scope, default: def, base });
    this.variables.push(v);
    this.fresh = 'v:' + v.id;
    return v;
  }

  // L'identifiant de ce que l'on ajoute au VI sous ce nom : une variable (« v »), un décor de la face-avant (« d ») ; wanted,
  // s'il est libre. Celui de ce qui a quitté le VI n'est pas redonné à autre chose : la vue web, un VI qui appelle celui-ci, un
  // nœud le nomment encore, et prendraient la nouvelle venue pour la disparue. Ce qui revient sous le même nom le retrouve.
  ownId(kind, name, wanted) {
    const left = this.leftBy(kind, name);
    if (left) return left;
    const here = this.idsHere(kind);
    const given = this.given[kind];
    if (wanted && !here.has(wanted) && (given.names.get(wanted) ?? name) === name) return wanted;
    return given.next(here);
  }

  // L'identifiant qu'a laissé la dernière variable, le dernier décor de ce nom à quitter le VI ; rien s'il n'y en a pas.
  leftBy(kind, name) {
    return this.given[kind].left(name, this.idsHere(kind));
  }

  idsHere(kind) {
    return new Set((kind === 'd' ? this.panel : [...this.variables, ...this.globals()]).map((x) => x.id));
  }

  // Retient les identifiants que le VI porte à présent, avec leur nom.
  noteIds() {
    this.given.v.note(this.variables);
    this.given.d.note(this.panel.filter((it) => it.id));
  }

  // Nœuds qui accèdent à une variable, à toutes les profondeurs.
  accesses(id) {
    const list = [];
    for (const e of this.index().nodes.values()) {
      if (e.node.type === 'var' && e.node.props.var === id) list.push(e.node);
    }
    return list;
  }

  // Registres à décalage qui travaillent sur une variable (0.20) : [{ node, tunnel }], node étant la boucle.
  registersOn(id) {
    const list = [];
    for (const e of this.index().nodes.values()) {
      for (const t of e.node.tunnels || []) {
        if (t.kind === 'shift' && t.var === id) list.push({ node: e.node, tunnel: t });
      }
    }
    return list;
  }

  // Les événements des structures d'événements (format 46) qui nomment une variable — sa valeur changée, un geste sur
  // l'élément qui la montre (format 51) : [{ node, frame, event }], frame étant le rang du cadre.
  listenersOf(id) {
    const list = [];
    for (const e of this.index().nodes.values()) {
      if (e.node.type !== 'event') continue;
      e.node.frames.forEach((frame, k) => {
        for (const event of frame.values || []) {
          if (event.var === id) list.push({ node: e.node, frame: k, event });
        }
      });
    }
    return list;
  }

  // La première structure d'événements qui écoute la variable, mise au cadre qui traite cet événement : c'est elle
  // qu'on montre quand la variable n'a pas d'accès sur le diagramme. Rien si aucune ne l'écoute.
  firstListener(id) {
    const first = this.listenersOf(id)[0];
    if (!first) return null;
    first.node.props.shown = first.frame;   // un réglage d'affichage, qui ne s'annule pas (showFrame, diagram.js)
    return first.node;
  }

  // Les commandes qu'une structure d'événements peut écouter : les entrées du VI, ses variables locales et les
  // variables globales du projet, d'un type qui se montre sur une IHM. Ni une sortie, qui y est un indicateur, ni une
  // constante, que rien ne règle. L'analyse dit de même (checkEvents, src/analysis.cpp).
  listenable() {
    return this.allVariables().filter((v) => v.scope !== 'out' && !v.const && (!isConcrete(v.type) || isKnownValueType(v.type)));
  }

  // Le nom de ce que concerne un événement d'un cadre (eventTarget, structures.js), pour le dire (eventsText) : une
  // variable, un élément de la vue web, qui n'a que son ID, un décor de la face-avant. Rien s'il n'existe plus.
  nameOf(id, sort = 'var') {
    if (sort === 'element') return id;
    const v = sort === 'decor' ? this.panel.find((it) => !it.var && !it.global && it.id === id) : this.resolve(id);
    return v ? (v.name || (sort === 'decor' ? id : 'sans nom')) : null;
  }

  // Les structures d'événements qui écoutaient la variable « from » écoutent « to » (deux variables n'en font plus
  // qu'une). Un cadre qui écoutait déjà « to » ne l'écoute pas deux fois, et un seul cadre la garde.
  retargetListeners(from, to) {
    const touched = new Set();
    for (const l of this.listenersOf(from)) {
      l.event.var = to;
      touched.add(l.node);
    }
    for (const node of touched) {
      const seen = new Set();
      for (const frame of node.frames) {
        frame.values = normalizeEvents(frame.values).filter((e) => !seen.has(eventKey(e)));
        for (const e of frame.values) seen.add(eventKey(e));
      }
    }
  }

  // Les nœuds « Propriétés » de l'IHM (format 47) qui visent une variable — celle du VI, ou une globale —, à toutes les
  // profondeurs : ils règlent l'élément qui la montre.
  propsOn(id) {
    const list = [];
    for (const e of this.index().nodes.values()) {
      if (aimedBy(e.node) === id) list.push(e.node);
    }
    return list;
  }

  // Ceux qui visaient la variable « from » visent « to » (deux variables n'en font plus qu'une).
  retargetProps(from, to) {
    for (const node of this.propsOn(from)) aimAt(this, node, to);
  }

  // Les VI de rappel d'une variable de ce VI (formats 50 et 51), [{ item, key, vi }] : ceux que nomme son élément, sur la
  // face-avant, et ceux des onglets et des barres de menus qui la règlent. L'IHM les appelle quand l'utilisateur la règle, ou
  // touche à l'élément : la variable sert au VI sans qu'aucun nœud y accède. Rien d'un élément qui n'est pas montré.
  callbacksOn(id) {
    if (!this.variable(id)) return [];
    return this.panel.filter((it) => !it.hidden && (it.var || it[tellerOf(it)]) === id).flatMap((it) => callbacksOf(it).map(({ key, vi }) => ({ item: panelKey(it), key, vi })));
  }

  // Ceux que lui donne la vue web du projet, quand ce VI en est le principal : [{ element, var, on, key }]. Un élément nomme
  // sa variable par son identifiant, ou par son nom si aucune n'a cet identifiant.
  viewCallbacksOn(id) {
    const v = this.variable(id);
    return v ? viewCallbacksOf(this).filter((c) => c.var === id || (c.var === v.name && !this.variable(c.var))) : [];
  }

  // Ceux de l'élément de « from » passent à « to » (deux variables n'en font plus qu'une), si la face-avant la montre et n'en
  // a pas déjà un pour le même événement ; celui de son changement, si c'est une commande. Rend ceux qui se perdent.
  retargetCallbacks(from, to) {
    const own = this.panelItem('v:' + from);
    const given = own && !own.hidden ? callbacksOf(own) : [];
    for (const { key } of given) delete own[key];
    const { key: at, item, always, control } = this.onFace(to);
    const kept = given.filter(({ key, vi }) => (always || item) && !item?.hidden && (key !== 'on' || control) && (item?.[key] || vi) === vi);
    if (kept.length) this.setPanelItem(at, Object.fromEntries(kept.map(({ key, vi }) => [key, vi])));
    return given.filter((c) => !kept.includes(c)).map(({ vi }) => vi);
  }

  // Ce que la face-avant dit de « from » ailleurs que sur son élément se dit de « to » (deux variables n'en font plus qu'une) :
  // des onglets, une barre de menus la règlent ; un graphe la trace avec la sienne, un arbre en tient ses branches ; un réglage
  // la suit ; la fermeture de la fenêtre du programme la met à vrai. Une variable locale, une globale que la face-avant n'avait pas y vient
  // alors sans se montrer. Rend vrai si la commande d'arrêt se perd, « to » n'étant pas une commande de cette face-avant.
  retargetNamed(from, to) {
    const tellers = this.panel.filter((it) => it[tellerOf(it)] === from);
    const shows = this.panel.filter((it) => Array.isArray(it.more) && it.more.includes(from));
    const follows = this.panel.filter((it) => followed(it).includes(from));
    const stops = this.ihm?.stop === from;
    if (!tellers.length && !shows.length && !follows.length && !stops) return false;
    for (const it of tellers) it[tellerOf(it)] = to;
    for (const it of shows) setMore(it, it.more.map((id) => (id === from ? to : id)));
    for (const it of follows) setFollowed(it, (id) => (id === from ? to : id));
    const { key, item, always } = this.onFace(to);
    const control = (tellers.length > 0 || stops) && this.onFace(from).control && !this.resolve(to)?.const;
    if (!item && !always && (tellers.length || shows.length || follows.length || control)) this.setPanelItem(key, { role: control ? 'control' : null, hidden: true, design: NEW_DESIGN });
    if (!stops) return false;
    if (this.onFace(to).control) this.ihm.stop = to;
    else delete this.ihm.stop;
    return !this.ihm.stop;
  }

  // Une variable du VI, ou une globale du projet, sur la face-avant : la clé de son élément, l'élément s'il est posé ou
  // réglé, si l'utilisateur la règle, et si elle y a toujours sa place (une entrée, une sortie).
  onFace(id) {
    const v = this.variable(id);
    const key = (v ? 'v:' : 'g:') + id;
    const item = this.panelItem(key);
    const always = !!v && v.scope !== 'local';
    return { key, item, always, control: always ? v.scope !== 'out' : item?.role === 'control' };
  }

  // Combien de fois le diagramme se sert de la variable : les nœuds qui y accèdent, les registres qui travaillent sur elle,
  // les cadres qui l'écoutent, les nœuds « Propriétés » qui visent son élément. Le demander ne change rien à l'affichage,
  // à la différence de firstListener.
  usesOnDiagram(id) {
    return this.accesses(id).length + this.registersOn(id).length + this.listenersOf(id).length + this.propsOn(id).length;
  }

  // Une variable sert tant que le diagramme s'en sert, ou que son élément a un VI de rappel, sur la face-avant ou sur la
  // vue web.
  usesOf(id) {
    return this.usesOnDiagram(id) + this.callbacksOn(id).length + this.viewCallbacksOn(id).length;
  }

  // Variable de ce VI à laquelle doit accéder un nœud venu d'ailleurs (collé, dupliqué), d'après la
  // définition qu'il avait là-bas. Même identifiant et même nom : c'est la même. Sinon, un nom, une
  // variable : celle qui porte déjà ce nom ici ; à défaut, elle est créée à l'identique.
  adoptVariable(def, id) {
    if (!def) return id;   // définition inconnue : l'accès reste tel quel, et sera signalé s'il ne désigne rien
    const same = this.resolve(def.id);
    if (same && same.name === def.name && (same.scope === 'global') === (def.scope === 'global')) return same.id;
    const named = this.findVariable(def.name);
    if (named) return named.id;
    // Une globale d'un autre projet n'existe pas ici : elle devient une variable locale.
    const scope = def.scope === 'global' ? 'local' : def.scope;
    return this.addVariable({ id: def.id, name: def.name, type: def.type, scope, default: def.default, base: def.base }).id;
  }

  // Définitions des variables auxquelles accèdent des nœuds (cadres imbriqués compris), pour les
  // emporter avec eux dans le presse-papiers ; et l'ID des décors qu'ils visent, sous leur clé (« d:d1 »).
  definitionsFor(nodes) {
    const defs = {};
    const take = (id) => {
      if (defs[id]) return;
      const v = this.resolve(id);
      if (v) defs[v.id] = clone(v);
    };
    const walk = (list) => {
      for (const n of list) {
        if (n.type === 'var') take(n.props.var);
        for (const t of n.tunnels || []) {
          if (t.var) take(t.var);   // registre sur une variable (0.20)
        }
        for (const e of listenedBy(n)) take(e.var);   // commandes d'une structure d'événements (format 46)
        if (aimedBy(n)) take(aimedBy(n));              // variable que vise un nœud « Propriétés » de l'IHM (format 47)
        for (const { decor } of decorAims(n)) defs['d:' + decor] = { name: this.panelItem('d:' + decor)?.name, of: this };
        for (const frame of n.frames || []) walk(frame.nodes);
      }
    };
    walk(nodes);
    return defs;
  }

  // Fait d'un nœud un accès en lecture ou en écriture. La broche change de côté : ses fils tombent.
  setAccess(node, access) {
    if (node.props.access === access) return;
    if (access === 'write' && this.resolve(node.props.var)?.const) return;   // une constante ne s'écrit pas
    node.props.access = access;
    const e = this.entry(node.id);
    e.diagram.wires = e.diagram.wires.filter((w) => w.from[0] !== node.id && w.to[0] !== node.id);
    this.touch();
  }

  // Règle le nombre d'exemplaires du groupe répété d'un bloc (def : sa définition). Les fils qui
  // arrivaient sur un exemplaire retiré, ou en partaient, tombent ; renvoie leur nombre, pour que
  // l'éditeur l'annonce.
  setRepeat(node, def, count) {
    const r = repeatOf(def);
    if (!r) return 0;
    const wanted = clamp(Math.round(count), r.min, r.max);
    if (wanted === r.initial) delete node.props[REPEAT_PROP];     // la valeur d'origine ne s'écrit pas
    else node.props[REPEAT_PROP] = wanted;
    const ins = new Set();
    const outs = new Set();
    for (let k = wanted + 1; k <= r.max; k++) {
      for (const p of r.pins) ins.add(repeatedPinId(p.id, k));
      for (const p of r.outs) outs.add(repeatedPinId(p.id, k));
    }
    const e = this.entry(node.id);
    const before = e.diagram.wires.length;
    e.diagram.wires = e.diagram.wires.filter((w) => !(w.to[0] === node.id && ins.has(w.to[1])) && !(w.from[0] === node.id && outs.has(w.from[1])));
    this.touch();
    this.cleanSelection();
    return before - e.diagram.wires.length;
  }

  // Nœud de propriétés (0.19) : ses propriétés, dans l'ordre. Les fils d'une propriété retirée tombent ;
  // renvoie leur nombre.
  setItems(node, items) {
    node.props.items = items;
    // Les éléments sont des sorties (propriétés, champs de « Désassembler ») ou des entrées (champs
    // d'« Assembler », 0.38) ; « o » et « out », la valeur elle-même, restent.
    const keep = new Set([...items, 'o', 'out']);
    const e = this.entry(node.id);
    const before = e.diagram.wires.length;
    e.diagram.wires = e.diagram.wires.filter((w) => !(w.from[0] === node.id && !keep.has(w.from[1])) && !(w.to[0] === node.id && !keep.has(w.to[1])));
    this.touch();
    this.cleanSelection();
    return before - e.diagram.wires.length;
  }

  // Une propriété en remplace une autre, à sa place : ses fils la suivent.
  setItem(node, k, id) {
    const items = [...(node.props.items || [])];
    const old = items[k];
    if (old === undefined || old === id || items.includes(id)) return;
    items[k] = id;
    node.props.items = items;
    for (const w of this.entry(node.id).diagram.wires) {
      if (w.from[0] === node.id && w.from[1] === old) w.from = [node.id, id];
      if (w.to[0] === node.id && w.to[1] === old) w.to = [node.id, id];   // un champ d'« Assembler » (0.38)
    }
    this.touch();
  }

  // Nœud de propriétés ou de méthode : d'autres propriétés (props), d'autres broches (pins : les
  // identifiants des entrées et des sorties qui restent). Les fils des autres tombent ; renvoie leur nombre.
  setMember(node, props, pins) {
    node.props = props;
    const e = this.entry(node.id);
    const before = e.diagram.wires.length;
    e.diagram.wires = e.diagram.wires.filter((w) => !(w.to[0] === node.id && !pins.ins.has(w.to[1])) && !(w.from[0] === node.id && !pins.outs.has(w.from[1])));
    this.touch();
    this.cleanSelection();
    return before - e.diagram.wires.length;
  }

  // Fait d'un bloc un autre bloc (ou un appel de sous-VI), à la même place. pins dit ce que devient
  // chaque broche : { ins: { ancienne: nouvelle | null }, outs: { … } }. Les fils suivent leur broche ;
  // ceux dont la broche n'a pas d'équivalent tombent, et la fonction renvoie leur nombre. Un fil au
  // tracé choisi à la main le garde.
  replaceNode(node, type, props, pins) {
    const e = this.entry(node.id);
    const kept = [];
    let lost = 0;
    for (const w of e.diagram.wires) {
      const into = w.to[0] === node.id;
      const from = w.from[0] === node.id;
      if (!into && !from) {
        kept.push(w);
        continue;
      }
      const next = into ? pins.ins[w.to[1]] : pins.outs[w.from[1]];
      if (!next) {
        lost++;
        continue;
      }
      if (into) w.to = [node.id, next];
      else w.from = [node.id, next];
      kept.push(w);
    }
    e.diagram.wires = kept;
    node.type = type;
    node.props = props;
    this.touch();
    this.cleanSelection();
    return lost;
  }

  // ------------------------------------------------------------------------------------------
  // Nœud de code C++ : ses broches (voir code.js)
  // ------------------------------------------------------------------------------------------

  // Ajoute une broche : side vaut 'inputs' ou 'outputs'. Rend la broche.
  addCodePin(node, side, name, type) {
    const pin = { id: freePinId(node), name, type };
    node.props[side] = [...codePins(node, side), pin];
    this.touch();
    return pin;
  }

  // Retire une broche et les fils qui y tenaient ; renvoie leur nombre.
  removeCodePin(node, id) {
    for (const side of ['inputs', 'outputs']) node.props[side] = codePins(node, side).filter((p) => p.id !== id);
    const e = this.entry(node.id);
    const before = e.diagram.wires.length;
    e.diagram.wires = e.diagram.wires.filter((w) => !(w.to[0] === node.id && w.to[1] === id) && !(w.from[0] === node.id && w.from[1] === id));
    this.touch();
    this.cleanSelection();
    return before - e.diagram.wires.length;
  }

  // Renomme une broche. Le nom est celui de la variable dans le texte : le texte suit.
  renameCodePin(node, id, name) {
    for (const side of ['inputs', 'outputs']) {
      const pin = codePins(node, side).find((p) => p.id === id);
      if (!pin || pin.name === name) continue;
      node.props.text = renameInCode(node.props.text, pin.name, name);
      pin.name = name;
    }
    this.touch();
  }

  // Change le type d'une broche. Les fils restent : l'analyse dira ceux qui ne conviennent plus.
  setCodePinType(node, id, type) {
    for (const side of ['inputs', 'outputs']) {
      const pin = codePins(node, side).find((p) => p.id === id);
      if (pin) pin.type = type;
    }
    this.touch();
  }

  // Déplace une broche d'un rang vers le haut (-1) ou vers le bas (+1) sur son bord.
  moveCodePin(node, id, delta) {
    for (const side of ['inputs', 'outputs']) {
      const list = codePins(node, side);
      const k = list.findIndex((p) => p.id === id);
      const to = k + delta;
      if (k < 0 || to < 0 || to >= list.length) continue;
      [list[k], list[to]] = [list[to], list[k]];
      node.props[side] = list;
    }
    this.touch();
  }

  // Retire les variables du VI dont plus rien ne se sert.
  pruneVariables() {
    this.noteIds();
    const used = new Set();
    for (const { node } of this.index().nodes.values()) {
      if (node.type === 'var') used.add(node.props.var);
      for (const t of node.tunnels || []) {
        if (t.var) used.add(t.var);   // registre sur une variable (0.20)
      }
      for (const e of listenedBy(node)) used.add(e.var);   // une commande qu'une structure d'événements écoute (format 46)
      if (aimedBy(node)) used.add(aimedBy(node));          // une variable que vise un nœud « Propriétés » de l'IHM (format 47)
    }
    for (const { id } of this.variables) if (this.callbacksOn(id).length || this.viewCallbacksOn(id).length) used.add(id);   // dont l'élément a un VI de rappel (format 50)
    this.variables = this.variables.filter((v) => used.has(v.id));
    // Sur la face-avant (0.59), l'élément d'une variable part avec elle. Celui d'une globale part avec la globale, quand
    // le projet l'a retirée : il ne tient pas à un accès du diagramme. Tant que le projet n'est pas connu, il reste.
    const globals = knownGlobalsOf(this.project);
    const kept = (it) => (it.var ? used.has(it.var) : !it.global || !globals || globals.some((g) => g.id === it.global));
    if (this.panel.length) this.panel = this.panel.filter(kept);
    // La commande d'arrêt de l'IHM (0.61) aussi.
    if (this.ihm?.stop && !used.has(this.ihm.stop) && !this.panel.some((it) => it.global === this.ihm.stop)) delete this.ihm.stop;
    // Et celles que ses autres éléments nomment.
    this.dropStrays((id) => used.has(id));
  }

  // Les éléments de la face-avant oublient les variables qu'ils nomment en plus de la leur quand elles ne sont plus là : ni du
  // VI (has(identifiant)), ni une globale posée sur la face-avant. Celle de l'onglet montré, celle de l'article choisi
  // (formats 48 et 49), celles qu'un graphe trace avec la sienne, celle qui donne ses branches à un arbre, celles que suivent ses
  // réglages (format 58).
  dropStrays(has) {
    const there = (id) => has(id) || this.panel.some((x) => x.global === id);
    for (const it of this.panel) {
      const key = tellerOf(it);
      if (it[key] && !there(it[key])) delete it[key];
      if (Array.isArray(it.more)) setMore(it, it.more.filter(there));
      setFollowed(it, (id) => (there(id) ? id : ''));
    }
  }

  // ------------------------------------------------------------------------------------------
  // Face-avant (0.59)
  // ------------------------------------------------------------------------------------------

  // L'élément posé ou réglé d'une variable, celui d'une variable globale, ou un décor, par sa clé (« v:<variable> »,
  // « g:<variable globale> », « d:<décor> ») ; null sinon.
  panelItem(key) {
    return this.panel.find((it) => panelKey(it) === key) || null;
  }

  // Change un élément, en le créant s'il n'était que placé d'office. À appeler dans change().
  setPanelItem(key, patch) {
    let item = this.panelItem(key);
    if (!item) {
      item = key.startsWith('v:') ? { var: key.slice(2) } : key.startsWith('g:') ? { global: key.slice(2) } : { id: key.slice(2), kind: patch.kind || 'text' };
      this.panel.push(item);
    }
    for (const [k, v] of Object.entries(patch)) {
      if (v === undefined || v === null || v === '') delete item[k];
      else item[k] = v;
    }
    return item;
  }

  // --- Les familles de design (« design », scale.js) ---
  //
  // Un élément neuf a celle des éléments neufs ; un élément d'avant garde le sien, au trait, et n'en dit rien. Une entrée, une
  // sortie se montre d'elle-même, sans rien d'écrit : sur une face-avant où l'on n'a rien posé ni réglé (bareFace), toutes ont
  // la famille des neufs. Ce qu'un geste y écrit ne redessine pas les autres : chacune garde la famille qu'elle montrait, et
  // celle qui arrive a celle des neufs. Une face-avant qui ne dirait plus que cela n'en garde rien : elle est comme neuve.
  get bareFace() {
    return !this.panel.length && !this.ihm;
  }

  // Les entrées et les sorties que la face-avant montre, ou montrera : le type de certaines n'est pas encore connu.
  faceState() {
    return { bare: this.bareFace, shown: new Set(this.variables.filter((v) => v.scope !== 'local' && (onPanel(v.type) || !isConcrete(v.type))).map((v) => v.id)) };
  }

  settleDesigns(was) {
    const { bare, shown } = this.faceState();
    const settle = (ids, design) => {
      for (const id of ids) if (!this.panelItem('v:' + id)?.design) this.setPanelItem('v:' + id, { design });
    };
    if (bare !== was.bare) settle([...shown].filter((id) => was.shown.has(id)), was.bare ? NEW_DESIGN : 'ink');
    if (this.bareFace) return;
    settle([...shown].filter((id) => !was.shown.has(id) && !this.panelItem('v:' + id)), NEW_DESIGN);
    const plain = (id) => {
      const item = this.panelItem('v:' + id);
      return item?.design === NEW_DESIGN && Object.keys(item).length === 2;
    };
    if (!this.ihm && this.panel.length === shown.size && [...shown].every(plain)) this.panel = [];
  }

  // Met des éléments au bout de la face-avant, ou à son début, dans l'ordre où ils y étaient : le dernier décor se dessine devant.
  reorderPanel(keys, last) {
    const moved = new Set(keys.map((key) => this.panelItem(key)));
    const [picked, rest] = [true, false].map((yes) => this.panel.filter((it) => moved.has(it) === yes));
    this.panel.splice(0, this.panel.length, ...(last ? [...rest, ...picked] : [...picked, ...rest]));
  }

  // Un décor de plus : un texte, un cadre, un trait, un panneau, une barre de menus… « id », que rien ne montre, est ce
  // que visent les nœuds ; « name » est l'ID que l'utilisateur voit, le nom de sa sorte et le premier numéro libre.
  addPanelDecor(kind, patch) {
    const stem = DECOR_STEMS[kind] || 'Decor';
    let k = 1;
    while (this.panel.some((it) => it.name === stem + k)) k++;
    const item = { id: this.ownId('d', stem + k), kind, name: stem + k, ...Object.fromEntries(Object.entries(patch).filter(([, v]) => v !== null && v !== undefined)) };
    this.fresh = 'd:' + item.id;
    // Un conteneur arrive derrière ce qui est déjà là : il ne cache rien, et on y dépose ensuite ce qu'il doit contenir.
    if (kind === 'panel' || kind === 'tabs') this.panel.unshift(item);
    else this.panel.push(item);
    return item;
  }

  // Un décor prend un autre ID. Rend ce qui l'empêche, ou ''. Les nœuds qui le visent n'ont pas à suivre : ils le désignent
  // par son « id ». Celui qu'on vient d'ajouter reprend, comme une variable, l'« id » qu'a laissé le dernier de cet ID.
  renameDecor(key, name) {
    const item = this.panelItem(key);
    const problem = idProblem(name, this.panel.filter((it) => it !== item).map((it) => it.name));
    if (problem || !item || item.name === name) return problem;
    const back = this.fresh === key ? this.leftBy('d', name) : null;
    this.change(() => {
      this.followName(item.name, name);
      item.name = name;
      if (!back) return;
      item.id = back;
      if (this.faceSel.delete(key)) this.faceSel.add('d:' + back);
    });
    return problem;
  }

  // Une variable du VI prend un autre nom, qui est l'ID de ce qui la montre. Celle qu'on vient de créer, et que l'on nomme,
  // reprend l'identifiant qu'a laissé la dernière de ce nom (ownId) : rien d'autre que ses accès et la face-avant ne la nomme
  // encore.
  renameVariable(id, name) {
    const back = this.fresh === 'v:' + id && this.usesOf(id) === this.accesses(id).length ? this.leftBy('v', name) : null;
    this.change(() => {
      const v = this.variable(id);
      this.followName(v.name, name);
      v.name = name;
      if (!back) return;
      for (const n of this.accesses(id)) n.props.var = back;
      for (const it of this.panel) {
        if (it.var === id) it.var = back;
        if (it[tellerOf(it)] === id) it[tellerOf(it)] = back;   // la barre de menus posée avec elle
        setFollowed(it, (at) => (at === id ? back : at));
      }
      if (this.faceSel.delete('v:' + id)) this.faceSel.add('v:' + back);
      v.id = back;
    });
  }

  // Un élément de la face-avant change d'ID : les constantes de ce VI qui sont cet ID (format 54) suivent, du même geste.
  followName(from, to) {
    for (const props of writtenAt(this.nodes, idConstantsOf(this, from), new Set([from]))) props.value = to;
  }

  // Oublie ce qu'on a posé ou réglé d'un élément : une entrée, une sortie reprend sa place d'office ; un décor disparaît.
  dropPanelItem(key) {
    this.panel = this.panel.filter((it) => panelKey(it) !== key);
  }

  // Règle l'IHM du programme (0.61), en la créant au besoin. Une valeur vide retire son réglage ; « zone » se règle côté
  // par côté. À appeler dans change().
  setIhm(patch) {
    const now = this.ihm || { on: false, zone: { ...IHM_ZONE } };
    const next = { ...now, zone: { ...now.zone, ...(patch.zone || {}) } };
    for (const [k, v] of Object.entries(patch)) {
      if (k === 'zone') continue;
      if (v === undefined || v === null || v === '') delete next[k];
      else next[k] = v;
    }
    this.ihm = normalizeIhm(next);
    return this.ihm;
  }

  // ------------------------------------------------------------------------------------------
  // Tunnels et registres à décalage
  // ------------------------------------------------------------------------------------------

  // Ordonnée libre la plus proche de « wanted » sur un bord : 'left', 'right', ou 'both' pour un
  // registre. S'il n'y a plus de place, la structure s'agrandit vers le bas.
  freeSlot(node, side, wanted) {
    const taken = side === 'both' ? [...borderSlots(node, 'left'), ...borderSlots(node, 'right')] : borderSlots(node, side);
    const free = (y) => y >= 20 && y <= node.h - 20 && taken.every((t) => Math.abs(t - y) >= 20);
    const start = clamp(snap(wanted), 20, node.h - 20);
    for (let d = 0; d <= node.h; d += 10) {
      if (free(start + d)) return start + d;
      if (free(start - d)) return start - d;
    }
    node.h += 20;
    return this.freeSlot(node, side, node.h - 20);
  }

  // kind : 'in', 'out', 'shift' ou 'pass'. wanted : ordonnée souhaitée, relative à la structure.
  // indexing : le tunnel d'une boucle indexe (un élément par itération en entrée, un tableau en sortie).
  addTunnel(node, kind, wanted, indexing = false) {
    const used = new Set(node.tunnels.map((t) => t.id));
    let k = 1;
    while (used.has('t' + k)) k++;
    const side = kind === 'shift' || kind === 'pass' ? 'both' : (kind === 'in' ? 'left' : 'right');
    const tunnel = { id: 't' + k, kind, y: this.freeSlot(node, side, wanted) };
    if (indexing && kind !== 'shift' && isLoop(node)) tunnel.mode = 'index';
    node.tunnels.push(tunnel);
    return tunnel;
  }

  // Active ou désactive l'indexation d'un tunnel.
  setTunnelIndexing(node, id, indexing) {
    const tunnel = node.tunnels?.find((t) => t.id === id);
    if (!tunnel || tunnel.kind === 'shift') return;
    if (indexing) tunnel.mode = 'index';
    else delete tunnel.mode;
  }

  // --- Registres à décalage (0.20) ---

  // Bornes intérieures d'une boucle dont dépend ce qui arrive sur sa destination intérieure « pin » :
  // on remonte les fils de son cadre, à travers les blocs qu'ils relient.
  innerSources(node, pin) {
    const frame = node.frames[0];
    const found = new Set();
    const seen = new Set();
    const pending = frame.wires.filter((w) => w.to[0] === node.id && w.to[1] === pin).map((w) => w.from);
    while (pending.length) {
      const [src, srcPin] = pending.pop();
      if (src === node.id) {
        found.add(srcPin);
        continue;
      }
      if (seen.has(src)) continue;
      seen.add(src);
      for (const w of frame.wires) {
        if (w.to[0] === src) pending.push(w.from);
      }
    }
    return found;
  }

  // Tunnel qui forme un registre avec « tunnel » : pour un tunnel d'entrée, le seul tunnel de sortie
  // dont la valeur en dépend ; pour un tunnel de sortie, le seul tunnel d'entrée dont il dépend. Les
  // tunnels indexés n'en sont pas. null s'il n'y en a aucun, ou plusieurs.
  registerPartner(node, tunnel) {
    const plain = (kind) => node.tunnels.filter((t) => t.kind === kind && t.mode !== 'index');
    if (tunnel.kind === 'in') {
      const outs = plain('out').filter((t) => this.innerSources(node, t.id).has(tunnel.id));
      return outs.length === 1 ? outs[0] : null;
    }
    const ins = new Set(plain('in').map((t) => t.id));
    const deps = [...this.innerSources(node, tunnel.id)].filter((id) => ins.has(id));
    return deps.length === 1 ? node.tunnels.find((t) => t.id === deps[0]) : null;
  }

  // Remplace un tunnel de boucle, ni indexé ni registre, par un registre à décalage, en gardant les
  // fils : ce qui entrait par un tunnel d'entrée devient la valeur initiale du registre, ce que donnait
  // un tunnel de sortie, sa valeur finale. Un tunnel d'entrée et le tunnel de sortie qui en dépend ne
  // font qu'un registre, à la hauteur du premier. Sans rien à sa droite, le registre reçoit sa propre
  // valeur : il la reporte telle quelle. Rend le registre, ou null.
  tunnelToRegister(node, id) {
    const tunnel = node.tunnels?.find((t) => t.id === id);
    if (!tunnel || !isLoop(node) || tunnel.mode === 'index' || (tunnel.kind !== 'in' && tunnel.kind !== 'out')) return null;
    const partner = this.registerPartner(node, tunnel);
    const input = tunnel.kind === 'in' ? tunnel : partner;
    const output = tunnel.kind === 'out' ? tunnel : partner;
    const kept = input || output;
    const frame = node.frames[0];
    const outside = this.entry(node.id).diagram;
    if (input && output) {
      // Le registre prend l'identifiant du tunnel d'entrée : ce qui touchait le tunnel de sortie passe à lui.
      for (const w of frame.wires) {
        if (w.to[0] === node.id && w.to[1] === output.id) {
          w.to = [node.id, input.id];
          delete w.route;
        }
      }
      for (const w of outside.wires) {
        if (w.from[0] === node.id && w.from[1] === output.id) {
          w.from = [node.id, input.id];
          delete w.route;
        }
      }
    }
    node.tunnels = node.tunnels.filter((t) => t !== input && t !== output);
    const register = { id: kept.id, kind: 'shift', y: this.freeSlot(node, 'both', kept.y) };
    node.tunnels.push(register);
    if (!frame.wires.some((w) => w.to[0] === node.id && w.to[1] === register.id)) {
      frame.wires.push({ id: this.nextId('w'), from: [node.id, register.id], to: [node.id, register.id] });
    }
    this.touch();
    return register;
  }

  // Lecture de variable qui alimente, dehors, la valeur initiale du registre « id » : le nœud, ou null.
  registerFeed(node, id) {
    const outside = this.entry(node.id)?.diagram;
    const w = outside?.wires.find((x) => x.to[0] === node.id && x.to[1] === id);
    const src = w && outside.nodes.find((n) => n.id === w.from[0]);
    return src?.type === 'var' && src.props.access !== 'write' ? src : null;
  }

  // Fait travailler un registre sur une variable : il n'a plus de valeur initiale à câbler. La lecture
  // de cette variable qui l'alimentait s'en va si elle ne servait qu'à cela.
  bindRegister(node, id, varId) {
    const t = node.tunnels?.find((x) => x.id === id && x.kind === 'shift');
    if (!t || !isLoop(node) || !varId || this.resolve(varId)?.const) return false;
    const outside = this.entry(node.id).diagram;
    const feed = this.registerFeed(node, id);
    outside.wires = outside.wires.filter((w) => !(w.to[0] === node.id && w.to[1] === id));
    if (feed && feed.props.var === varId && !outside.wires.some((w) => w.from[0] === feed.id)) {
      outside.nodes = outside.nodes.filter((n) => n !== feed);
    }
    t.var = varId;
    this.touch();
    return true;
  }

  // Fait travailler un registre sur une copie. Pour qu'il parte de la même valeur, sa valeur initiale
  // devient une lecture de la variable, posée en (x, y) dans le cadre de la boucle. Rend ce nœud.
  unbindRegister(node, id, x, y) {
    const t = node.tunnels?.find((v) => v.id === id && v.kind === 'shift');
    if (!t?.var) return null;
    const varId = t.var;
    delete t.var;
    this.touch();
    if (!this.resolve(varId)) return null;   // variable disparue : rien à lire
    const scope = this.scopeOf(node.id);
    const read = this.addNode('var', x, y, { var: varId, access: 'read' }, scope);
    this.addWire([read.id, 'out'], [node.id, id], scope);
    return read;
  }

  // Remplace chaque registre qui travaille sur une variable par les accès qu'il résume : une lecture au
  // début de la boucle, une écriture à la fin, et une lecture après elle pour ce qu'il donnait dehors.
  // Sert avant de retirer la boucle ou d'en faire un sous-VI : ce sont des opérations sur des nœuds.
  expandRegisters(node) {
    const scope = this.scopeOf(node.id);
    const outside = this.entry(node.id).diagram;
    const frame = node.frames?.[0];
    for (const t of [...(node.tunnels || [])]) {
      if (t.kind !== 'shift' || !t.var) continue;
      const inner = { owner: node, frame: 0 };
      const read = this.addNode('var', 10, t.y - 10, { var: t.var, access: 'read' }, inner);
      const write = this.addNode('var', Math.max(80, node.w - 100), t.y - 10, { var: t.var, access: 'write' }, inner);
      for (const w of frame.wires) {
        if (w.from[0] === node.id && w.from[1] === t.id) w.from = [read.id, 'out'];
        if (w.to[0] === node.id && w.to[1] === t.id) w.to = [write.id, 'in'];
      }
      // Relié à lui-même, le registre n'écrivait rien : l'écriture d'une valeur lue juste avant non plus.
      frame.wires = frame.wires.filter((w) => !(w.from[0] === read.id && w.to[0] === write.id));
      if (!frame.wires.some((w) => w.to[0] === write.id)) frame.nodes = frame.nodes.filter((n) => n !== write);
      if (!frame.wires.some((w) => w.from[0] === read.id)) frame.nodes = frame.nodes.filter((n) => n !== read);
      const after = outside.wires.filter((w) => w.from[0] === node.id && w.from[1] === t.id);
      if (after.length) {
        const late = this.addNode('var', node.x + node.w + 20, node.y + t.y - 10, { var: t.var, access: 'read' }, scope);
        for (const w of after) w.from = [late.id, 'out'];
      }
      outside.wires = outside.wires.filter((w) => !(w.to[0] === node.id && w.to[1] === t.id));
      node.tunnels = node.tunnels.filter((x) => x !== t);
    }
    this.touch();
  }

  // Retire un tunnel ou un registre, avec les fils qui y arrivent des deux côtés du bord.
  removeTunnel(node, id) {
    const touches = (w) => (w.from[0] === node.id && w.from[1] === id) || (w.to[0] === node.id && w.to[1] === id);
    node.tunnels = node.tunnels.filter((t) => t.id !== id);
    const outside = this.entry(node.id).diagram;
    outside.wires = outside.wires.filter((w) => !touches(w));
    for (const frame of node.frames) frame.wires = frame.wires.filter((w) => !touches(w));
    this.touch();
    this.cleanSelection();
  }

  // Retire les tunnels qui ne portent plus aucun fil, d'un côté comme de l'autre, et les variables
  // auxquelles plus rien n'accède.
  prune() {
    this.touch();
    const idx = this.index();
    const used = new Set();
    for (const { wire } of idx.wires.values()) {
      used.add(wire.from[0] + '\n' + wire.from[1]);
      used.add(wire.to[0] + '\n' + wire.to[1]);
    }
    for (const { node } of idx.nodes.values()) {
      if (node.tunnels) node.tunnels = node.tunnels.filter((t) => t.kind === 'shift' || used.has(node.id + '\n' + t.id));
    }
    this.pruneVariables();
  }

  // ------------------------------------------------------------------------------------------
  // Câblage à travers les bords
  // ------------------------------------------------------------------------------------------

  // Bords à franchir pour mener une source à une destination : d'abord les structures dont on sort,
  // puis celles où l'on entre. Liste vide si les deux broches sont dans le même cadre ; null si la
  // liaison est impossible.
  //
  // Entre deux cadres d'une même séquence, du premier vers un suivant, la valeur emprunte un passage :
  // l'étape { kind: 'pass', owner, frame, to } mène du cadre « frame » au cadre « to ». Dans l'autre
  // sens, comme entre deux cas d'une condition, il n'y a pas de chemin (voir siblingFrames).
  route(src, dst) {
    src = this.alignInner(src, dst, true);
    dst = this.alignInner(dst, src, false);
    const a = this.chain(this.endpointScope(src));
    const b = this.chain(this.endpointScope(dst));
    let k = 0;
    while (k < a.length && k < b.length && a[k].owner === b[k].owner && a[k].frame === b[k].frame) k++;
    const steps = [];
    let split = k;   // profondeur à partir de laquelle on sort de structures, puis on entre dans d'autres
    let across = null;
    if (k < a.length && k < b.length && a[k].owner === b[k].owner) {
      if (a[k].owner.type !== 'sequence' || a[k].frame > b[k].frame) return null;
      across = { kind: 'pass', owner: a[k].owner, frame: a[k].frame, to: b[k].frame };
      split = k + 1;
    }
    for (let j = a.length - 1; j >= split; j--) steps.push({ kind: 'out', owner: a[j].owner, frame: a[j].frame });
    if (across) steps.push(across);
    for (let j = split; j < b.length; j++) steps.push({ kind: 'in', owner: b[j].owner, frame: b[j].frame });
    // Ni un bloc ni une structure ne peuvent s'alimenter eux-mêmes par l'extérieur.
    for (const step of steps) {
      if (step.kind === 'in' && src.side !== 'inner' && src.node === step.owner.id) return null;
      if (step.kind === 'out' && dst.side !== 'inner' && dst.node === step.owner.id) return null;
    }
    if (!steps.length && src.node === dst.node && src.side !== 'inner') return null;
    return steps;
  }

  // Les tunnels d'une séquence à plat servent tous ses cadres : pour une extrémité prise sur sa face
  // intérieure, c'est l'autre bout du fil qui dit dans quel cadre il se câble.
  //
  // Un passage, lui, a une broche par cadre. Sa destination reste dans le cadre où elle se trouve.
  // Sa source se lit de tous les cadres qui suivent celui qui l'écrit : prise dans l'un, elle se câble
  // dans le cadre de l'autre bout du fil, pourvu que ce cadre vienne après.
  alignInner(ep, other, isSource) {
    if (ep.side !== 'inner') return ep;
    const node = this.node(ep.node);
    const pass = tunnelKind(node, ep.pin) === 'pass';
    if (pass ? !isSource : !isFlat(node)) return ep;
    // L'autre bout ne dit rien s'il est lui-même une borne de cette structure, sans cadre attitré.
    if (other.side === 'inner' && other.node === ep.node && other.frame === undefined) return ep;
    const hit = this.chain(this.endpointScope(other)).find((s) => s.owner === node);
    if (!hit || hit.frame === ep.frame) return ep;
    if (pass && hit.frame <= passageSpan(node, ep.pin).from) return ep;
    return { ...ep, frame: hit.frame };
  }

  // Deux broches qu'un fil ne peut pas relier parce qu'elles sont dans deux cadres d'une même
  // structure : deux cas d'une condition ou les deux cadres d'une désactivation (un seul s'exécute),
  // ou, dans une séquence, une source placée après sa destination (un fil ne remonte pas vers un
  // cadre précédent). Renvoie { owner, from, to } : la structure et les deux cadres ; sinon null.
  siblingFrames(src, dst) {
    src = this.alignInner(src, dst, true);
    dst = this.alignInner(dst, src, false);
    const a = this.chain(this.endpointScope(src));
    const b = this.chain(this.endpointScope(dst));
    let k = 0;
    while (k < a.length && k < b.length && a[k].owner === b[k].owner && a[k].frame === b[k].frame) k++;
    if (k >= a.length || k >= b.length || a[k].owner !== b[k].owner) return null;
    if (a[k].owner.type === 'sequence' && a[k].frame < b[k].frame) return null;   // vers un cadre suivant : un passage y mène
    return { owner: a[k].owner, from: a[k].frame, to: b[k].frame };
  }

  // ------------------------------------------------------------------------------------------
  // Cadres d'une condition ou d'une séquence
  // ------------------------------------------------------------------------------------------

  // Insère un cadre vide à l'indice « at » ; copyOf : indice d'un cadre dont le contenu est recopié.
  // Renvoie l'indice du nouveau cadre, ou -1 si la structure n'en accepte pas davantage.
  addFrame(node, at, copyOf = null) {
    if (!STRUCT[node.type]?.many || node.frames.length >= MAX_FRAMES) return -1;
    const index = clamp(at, 0, node.frames.length);
    const source = copyOf === null ? null : node.frames[copyOf];
    const frame = emptyFrame();
    if (isFlat(node)) frame.w = source?.w || 160;
    if (node.type === 'case' && caseKind(node) !== 'bool') frame.values = [];
    // Un cadre de structure d'événements (format 46) naît sans événement, même s'il en recopie un : un événement n'est
    // traité que par un cadre.
    if (node.type === 'event') frame.values = [];
    // Un cadre de spécialisation (0.57) prend la première sorte de type qu'aucun autre n'accepte, même s'il en
    // recopie un : il ne servirait jamais, avec les mêmes types que lui.
    if (node.type === 'specialize') {
      const free = freeSpecializeKind(node);
      frame.values = free ? [free] : [];
    }
    // Sur une énumération (0.39), le nouveau cas prend la première valeur qui n'a pas encore le sien.
    if (node.type === 'case' && caseKind(node) === 'enum') {
      const free = freeEnumValue(node);
      if (free) frame.values = [free.id];
    }
    node.frames.splice(index, 0, frame);
    if (isFlat(node)) {
      // Les bandes qui suivent sont repoussées de sa largeur.
      for (const later of node.frames.slice(index + 1)) for (const c of later.nodes) c.x += frame.w;
      node.w += frame.w;
    }
    this.touch();
    if (source) {
      const dx = isFlat(node) ? frameStart(node, index) - frameStart(node, node.frames.indexOf(source)) : 0;
      this.insertCopies(source.nodes, source.wires, { owner: node, frame: index }, dx, 0, () => true, this.definitionsFor(source.nodes), [node.id]);
    }
    if (isFlat(node)) delete node.props.shown;   // tous ses cadres se voient
    else node.props.shown = index;
    this.touch();
    return index;
  }

  // Retire un cadre et tout ce qu'il contient. Refusé s'il n'en resterait pas assez.
  removeFrame(node, k) {
    const least = fewestFrames(node);
    if (!STRUCT[node.type]?.many || node.frames.length <= least || !node.frames[k]) return false;
    const [gone] = node.frames.splice(k, 1);
    if (isFlat(node)) {
      for (const later of node.frames.slice(k)) for (const c of later.nodes) c.x -= gone.w;
      node.w -= gone.w;
    }
    // Une condition à valeurs garde un cas par défaut ; sur une énumération (0.39), il n'est pas obligé.
    if (node.type === 'case' && caseKind(node) !== 'bool' && caseKind(node) !== 'enum' && !node.frames.some((f) => f.default)) node.frames[node.frames.length - 1].default = true;
    if (isFlat(node)) delete node.props.shown;
    else node.props.shown = clamp(shownFrame(node) > k ? shownFrame(node) - 1 : shownFrame(node), 0, node.frames.length - 1);
    this.touch();
    this.cleanSelection();
    return true;
  }

  // Échange un cadre avec son voisin (delta : -1 ou +1). L'ordre des cadres d'une séquence est
  // celui de leur exécution.
  moveFrame(node, k, delta) {
    const j = k + delta;
    if (!node.frames[k] || !node.frames[j]) return false;
    const a = Math.min(k, j);
    const first = node.frames[a];
    const second = node.frames[a + 1];
    if (isFlat(node)) {
      for (const c of first.nodes) c.x += second.w;
      for (const c of second.nodes) c.x -= first.w;
    }
    node.frames[a] = second;
    node.frames[a + 1] = first;
    if (!isFlat(node)) {
      // Le cadre que l'on regardait reste celui que l'on regarde.
      if (shownFrame(node) === k) node.props.shown = j;
      else if (shownFrame(node) === j) node.props.shown = k;
    }
    this.touch();
    return true;
  }

  // Présentation d'une séquence : 'flat' (ses cadres côte à côte) ou 'stack' (un seul visible, celui
  // d'indice « shown »). minWidth(cadre) : largeur qu'il faut au contenu d'un cadre.
  setLayout(node, layout, minWidth = () => 160, shown = 0) {
    if (node.type !== 'sequence' || isFlat(node) === (layout !== 'stack')) return;
    if (layout === 'stack') {
      node.props.shown = clamp(shown, 0, node.frames.length - 1);
      // Chaque cadre revient à l'origine de la structure, qui prend la largeur du plus large.
      let start = 0;
      let widest = STRUCT_MIN_W;
      for (const frame of node.frames) {
        for (const c of frame.nodes) c.x -= start;
        start += frame.w;
        widest = Math.max(widest, frame.w);
        delete frame.w;
      }
      node.w = widest;
      node.props.layout = 'stack';
    } else {
      node.props.layout = 'flat';
      delete node.props.shown;
      let start = 0;
      for (const frame of node.frames) {
        frame.w = Math.max(FRAME_MIN_W, minWidth(frame));
        for (const c of frame.nodes) c.x += start;
        start += frame.w;
      }
      node.w = start;
    }
    this.touch();
  }

  // Nature du sélecteur d'une condition : 'bool', 'int' ou 'string'. Les cas sont convertis comme le
  // fait LabVIEW quand on change le type câblé : Vrai devient 1 ou "Vrai", Faux devient 0 ou "Faux"
  // et le cas par défaut. Vers un booléen, il ne reste que les deux premiers cas.
  // 'enum' (0.39) : une énumération du projet, de nom enumType. D'un booléen, le premier cas prend sa première
  // valeur, le second la deuxième, et devient le cas par défaut s'il en reste d'autres ; d'un entier ou d'une
  // chaîne, les valeurs qui valent l'entier ou portent le nom se retrouvent.
  setCaseKind(node, kind, enumType = null) {
    if (node.type !== 'case') return;
    const from = caseKind(node);
    if (from === kind && (kind !== 'enum' || node.props.type === enumType)) return;
    const convert = caseValueConverter(node, kind, enumType);
    if (kind === 'bool') {
      node.frames.length = 2;
      for (const frame of node.frames) {
        delete frame.values;
        delete frame.default;
      }
      delete node.props.selector;
      node.props.shown = Math.min(shownFrame(node), 1);
    } else if (from === 'bool' && kind === 'enum') {
      const values = enumValues(enumType) || [];
      node.props.selector = kind;
      node.frames[0].values = values[0] ? [values[0].id] : [];
      node.frames[1].values = values[1] ? [values[1].id] : [];
      if (values.length !== 2) node.frames[values.length ? 1 : 0].default = true;
    } else if (from === 'bool') {
      node.props.selector = kind;
      node.frames[0].values = [kind === 'int' ? 1 : 'Vrai'];
      node.frames[1].values = [kind === 'int' ? 0 : 'Faux'];
      node.frames[1].default = true;
    } else {
      // D'un entier à une chaîne, ou l'inverse : une valeur garde son écriture quand elle le peut, et
      // ne mène toujours qu'à un cas.
      node.props.selector = kind;
      const seen = new Set();
      for (const frame of node.frames) {
        frame.values = (frame.values || []).map(convert).filter((v) => {
          if (v === null || seen.has(v)) return false;
          seen.add(v);
          return true;
        });
      }
      // Un cas resté sans valeur devient le cas par défaut, s'il n'y en a pas : le dernier d'entre eux. Un
      // entier, une chaîne en veulent un de toute façon.
      if (!node.frames.some((frame) => frame.default)) {
        const empty = node.frames.filter((frame) => !frame.values.length);
        if (empty.length) empty[empty.length - 1].default = true;
        else if (kind !== 'enum') node.frames[node.frames.length - 1].default = true;
      }
    }
    if (kind === 'enum') node.props.type = String(enumType || '');
    else delete node.props.type;
    this.touch();
    this.cleanSelection();
  }

  // Sur une énumération (0.39) : un cas pour chaque valeur qui n'a pas encore le sien, après les autres.
  // Renvoie le nombre de cas ajoutés.
  addEnumCases(node) {
    if (node.type !== 'case' || caseKind(node) !== 'enum') return 0;
    let added = 0;
    while (freeEnumValue(node) && node.frames.length < MAX_FRAMES) {
      if (this.addFrame(node, node.frames.length) < 0) break;
      added++;
    }
    return added;
  }

  // Le cas par défaut d'une condition sur une énumération n'est pas obligé : celui-ci ne l'est plus.
  clearDefaultCase(node, k) {
    if (node.type !== 'case' || caseKind(node) !== 'enum' || !node.frames[k]) return;
    delete node.frames[k].default;
  }

  // Changer la nature du sélecteur ferait-il perdre quelque chose ? Vers un booléen : des cas au-delà
  // de deux, ou des valeurs autres que celles d'un booléen converti ; vers un entier : des textes qui
  // n'en sont pas.
  caseKindLoses(node, kind, enumType = null) {
    const from = caseKind(node);
    if ((from === kind && (kind !== 'enum' || node.props.type === enumType)) || from === 'bool') return false;
    if (kind === 'bool') {
      const [yes, no] = node.frames;
      const only = (frame, ...allowed) => (frame.values || []).every((v) => allowed.includes(v));
      return node.frames.length !== 2 || !no.default || !!yes.default || !only(yes, 1, 'Vrai') || !only(no, 0, 'Faux');
    }
    const convert = caseValueConverter(node, kind, enumType);
    return node.frames.some((frame) => (frame.values || []).some((v) => convert(v) === null));
  }

  // Donne ses valeurs au cas k. Une valeur ne mène qu'à un cas : elle quitte les autres. Renvoie
  // celles qui ont ainsi changé de cas.
  setCaseValues(node, k, values) {
    const frame = node.frames[k];
    if (!frame || node.type !== 'case') return [];
    frame.values = [...values];
    const moved = [];
    node.frames.forEach((other) => {
      if (other === frame || !other.values) return;
      moved.push(...other.values.filter((v) => frame.values.includes(v)));
      other.values = other.values.filter((v) => !frame.values.includes(v));
    });
    return moved;
  }

  // Donne ses événements au cadre k d'une structure d'événements (format 46). Un événement n'est traité que par un
  // cadre : il quitte les autres. Renvoie ceux qui ont ainsi changé de cadre.
  setEvents(node, k, values) {
    const frame = node.frames[k];
    if (!frame || node.type !== 'event') return [];
    frame.values = normalizeEvents(values);
    const mine = new Set(frame.values.map(eventKey));
    const moved = [];
    for (const other of node.frames) {
      if (other === frame) continue;
      moved.push(...(other.values || []).filter((e) => mine.has(eventKey(e))));
      other.values = (other.values || []).filter((e) => !mine.has(eventKey(e)));
    }
    node.h = Math.max(minHeight(node), node.h);   // un geste (format 51) donne des bornes de plus à son cadre
    return moved;
  }

  // Les types qu'accepte le cadre k d'une spécialisation (0.57) : des sortes de type (« int ») ou des types précis
  // (« f64 »), rangés comme ils se lisent. Un même type peut revenir dans un cadre suivant : le premier cadre qui
  // l'accepte le garde.
  setSpecializeTypes(node, k, values) {
    const frame = node.frames[k];
    if (!frame || node.type !== 'specialize') return;
    frame.values = orderSpecializeTypes(values);
  }

  // Le cadre par défaut d'une spécialisation (0.57) : un seul, ou aucun ; sans lui, un type qu'aucun cadre
  // n'accepte est une erreur de l'appel.
  setSpecializeDefault(node, k, on) {
    if (node.type !== 'specialize' || !node.frames[k]) return;
    node.frames.forEach((frame, j) => {
      if (j === k && on) frame.default = true;
      else if (j === k || on) delete frame.default;
    });
  }

  setDefaultCase(node, k) {
    if (node.type !== 'case' || !node.frames[k]) return;
    node.frames.forEach((frame, j) => {
      if (j === k) frame.default = true;
      else delete frame.default;
    });
  }

  // Relie une source à une destination, où qu'elles soient : un tunnel est créé (ou réutilisé) à
  // chaque bord franchi, un passage d'un cadre d'une séquence à un cadre suivant. Renvoie le dernier
  // fil créé, ou null si la liaison est impossible.
  //
  // hint = { srcY, dstY, srcType, dstType, typeOf, plain, clearY } : ordonnées des deux broches sur la
  // feuille, pour placer les tunnels en face ; leurs types, pour décider si les tunnels créés sur des
  // boucles indexent (typeOf(extrémité) donne celui d'une autre source) ; plain : aucun tunnel créé
  // n'indexe (fil refait après un déplacement) ; clearY(séquence, étape, y, passage) : ordonnée proche
  // de y où un passage traverse les cadres intermédiaires sans passer derrière un bloc (le dernier
  // argument est le passage lui-même, quand il existe déjà et ne fait que s'allonger).
  //
  // Indexation d'un tunnel créé, comme dans LabVIEW : une boucle For indexe ses sorties, et ses
  // entrées quand elles reçoivent un tableau ; une boucle While n'indexe rien. Mais si les types des
  // deux bouts sont connus et que ce choix ne mène pas au bon nombre de dimensions, c'est la
  // combinaison la plus proche qui y mène qui est retenue : un tableau câblé sur une entrée qui
  // attend un nombre est indexé, une valeur câblée vers une entrée qui attend un nombre n'est pas
  // réunie en tableau.
  //
  // hint.literal : le fil est posé tel qu'il a été tiré. Parti de la face intérieure d'un tunnel
  // d'entrée vers l'extérieur de la structure, il en ressort par un tunnel de sortie : la valeur
  // traverse la structure, et ce qui la reçoit dehors attend que la structure ait fini. Sans cela
  // (fils refaits par un changement de cadre), on repart de ce qui alimente le tunnel dehors.
  connect(src, dst, hint = {}) {
    // Une borne qui sert plusieurs cadres se câble dans celui de l'autre bout du fil.
    src = this.alignInner(src, dst, true);
    dst = this.alignInner(dst, src, false);
    // La source est un passage, lu dans un cadre où il n'allait pas encore.
    if (src.side === 'inner' && tunnelKind(this.node(src.node), src.pin) === 'pass') {
      this.stretchPassage(this.node(src.node), src.pin, this.endpointScope(src).frame, hint);
    }
    let steps = this.route(src, dst);
    // La source est un tunnel d'entrée de la structure que l'on quitte : on repart de ce qui
    // l'alimente dehors, au lieu de faire ressortir la valeur par un second tunnel. (Pas pour un
    // tunnel indexé : dedans il donne un élément, dehors c'est le tableau entier.)
    let srcType = hint.srcType;
    const passesThrough = (node, pin) => {
      const tunnel = node.tunnels?.find((t) => t.id === pin);
      return tunnel?.kind === 'in' && tunnel.mode !== 'index';
    };
    while (!hint.literal && steps?.length && steps[0].kind === 'out' && src.side === 'inner' && src.node === steps[0].owner.id
      && passesThrough(steps[0].owner, src.pin)) {
      const outside = this.scopeOf(src.node);
      const feed = this.diagram(outside).wires.find((w) => w.to[0] === src.node && w.to[1] === src.pin);
      if (!feed) return null;
      src = { node: feed.from[0], pin: feed.from[1], side: outside.owner?.id === feed.from[0] ? 'inner' : 'outer', frame: outside.frame };
      srcType = hint.typeOf?.(src);   // la source a changé : son type aussi
      steps = this.route(src, dst);
    }
    if (!steps) return null;

    const borders = steps.map((step) => {
      const inside = { owner: step.owner, frame: step.frame };
      // Un passage mène d'un cadre de la séquence à un autre, sans en sortir.
      if (step.kind === 'pass') return { step, where: inside, next: { owner: step.owner, frame: step.to } };
      const outside = this.scopeOf(step.owner.id);
      // where : cadre où se trouve la source avant ce bord ; next : cadre où elle se trouve après.
      return { step, where: step.kind === 'out' ? inside : outside, next: step.kind === 'out' ? outside : inside };
    });
    const need = hint.plain ? null : rankNeeded(hint.dstType);
    const solid = isUnarrayable(splitType(srcType).base);
    const fits = (rank) => !need || rank === null || (need.exact ? rank === need.rank : rank >= need.rank);

    // Toutes les façons de franchir les bords : réemprunter un tunnel où la même source passe déjà,
    // ou en créer un, indexé ou non. La meilleure mène au bon nombre de dimensions, réemploie le plus
    // de tunnels, puis s'écarte le moins des choix habituels.
    let best = null;
    const walk = (k, from, rank, picks, reused, flips) => {
      if (k === borders.length) {
        const ok = fits(rank);
        const better = !best || (ok && !best.ok)
          || (ok === best.ok && (reused > best.reused || (reused === best.reused && flips < best.flips)));
        if (better) best = { picks, ok, reused, flips };
        return;
      }
      const { step, where } = borders[k];
      const s = step.owner;
      const after = (on) => (rank === null || !on ? rank : rank + (step.kind === 'out' ? 1 : -1));
      if (from) {
        for (const w of this.diagram(where).wires) {
          if (!sameEnd(w.from, from) || w.to[0] !== s.id) continue;
          const tunnel = s.tunnels.find((t) => t.id === w.to[1]);
          if (!tunnel || tunnel.kind !== step.kind) continue;
          const on = tunnel.mode === 'index';
          walk(k + 1, [s.id, tunnel.id], after(on), [...picks, { tunnel, on }], reused + 1, flips);
        }
      }
      // Ce tunnel peut-il indexer ? Pas ce qui ne forme pas de tableau : une matrice, une session
      // d'instrument, une file d'attente ou un verrou (0.33) traversent la boucle tels quels.
      const free = isLoop(s) && !hint.plain && !solid;
      // Une valeur qui ne fait que traverser la boucle (elle vient tout droit d'un de ses tunnels
      // d'entrée) est la même à chaque tour : la réunir en tableau n'est pas le choix habituel.
      const same = k === 0 && step.kind === 'out' && src.side === 'inner' && src.node === s.id && passesThrough(s, src.pin);
      const usual = free && s.type === 'for' && !same && (step.kind === 'out' || (rank !== null && rank >= 1));
      for (const on of free ? [usual, !usual] : [false]) {
        const r = after(on);
        if (r !== null && (r < 0 || r > MAX_RANK)) continue;
        walk(k + 1, null, r, [...picks, { tunnel: null, on }], reused, flips + (on === usual ? 0 : 1));
        if (rank === null || !need) break;   // rien à satisfaire : le choix habituel suffit
      }
    };
    walk(0, [src.node, src.pin], hint.plain ? null : sourceRank(srcType), [], 0, 0);
    if (!best) return null;

    let from = [src.node, src.pin];
    let scope = this.endpointScope(src);
    best.picks.forEach((pick, k) => {
      const { step, where, next } = borders[k];
      const s = step.owner;
      let id = pick.tunnel?.id;
      if (!id) {
        const top = this.origin(s).y;
        // Un tunnel d'entrée se place en face de la destination ; un tunnel de sortie et un passage,
        // en face de la source.
        let y = (step.kind === 'in' ? hint.dstY : hint.srcY) ?? top + s.h / 2;
        if (step.kind === 'pass' && hint.clearY) y = hint.clearY(s, step, y);
        id = this.addTunnel(s, step.kind, y - top, pick.on).id;
        this.addWire(from, [s.id, id], where);
      } else if (step.kind === 'pass') {
        this.stretchPassage(s, id, step.to, hint);
      }
      from = [s.id, id];
      scope = next;
    });
    return this.addWire(from, [dst.node, dst.pin], scope);
  }

  // Relie « src » à « dst », deux extrémités d'un même diagramme, en faisant passer le fil par les
  // structures « through » de ce diagramme, prises de gauche à droite : sur chacune, un tunnel
  // d'entrée et un tunnel de sortie, reliés tout droit dans chaque cadre qui doit donner sa valeur à
  // la sortie (voir throughFrames). La valeur n'y change pas : seul l'ordre d'exécution en dépend,
  // ce qui reçoit le fil attendant que chaque structure traversée ait fini.
  // hint = { srcY, dstY } : ordonnées des deux broches sur la feuille, pour placer les tunnels en face.
  // Renvoie le dernier fil créé.
  thread(src, dst, through, hint = {}) {
    const scope = this.endpointScope(src);
    let from = [src.node, src.pin];
    let y = hint.srcY;
    through.forEach((node, k) => {
      const top = this.origin(node).y;
      const tin = this.addTunnel(node, 'in', (y ?? top + node.h / 2) - top);
      const last = k === through.length - 1;
      const tout = this.addTunnel(node, 'out', last && hint.dstY !== undefined ? hint.dstY - top : tin.y);
      this.addWire(from, [node.id, tin.id], scope);
      for (const f of throughFrames(node)) this.addWire([node.id, tin.id], [node.id, tout.id], { owner: node, frame: f });
      from = [node.id, tout.id];
      y = top + tout.y;
    });
    return this.addWire(from, [dst.node, dst.pin], scope);
  }

  // Un passage va être lu dans le cadre « to ». S'il n'allait pas jusque-là, il traverse maintenant
  // d'autres cadres : il se déplace, au besoin, pour ne pas passer derrière leurs blocs (hint.clearY).
  stretchPassage(node, id, to, hint) {
    const tunnel = node.tunnels.find((t) => t.id === id);
    const span = passageSpan(node, id);
    if (!tunnel || !hint.clearY || to <= span.to) return;
    const top = this.origin(node).y;
    tunnel.y = hint.clearY(node, { frame: span.from, to }, top + tunnel.y, tunnel) - top;
  }

  // Change des nœuds de cadre ; ils gardent leur place sur la feuille. Les fils qui les reliaient au
  // reste sont refaits à travers les bords (tunnels) ; ceux qui ne peuvent pas l'être disparaissent.
  // Un fil refait garde son type : les tunnels créés au passage n'indexent pas.
  // pinY(extrémité, 'out' | 'in') donne l'ordonnée d'une broche sur la feuille, avant le changement.
  // more : ce que la vue ajoute aux indications de câblage (clearY, voir connect).
  reparent(ids, target, pinY = () => undefined, more = {}) {
    const from = this.scopeOf(ids[0]);
    const source = this.diagram(from);
    const dest = this.diagram(target);
    if (source === dest) return;
    const moved = new Set(ids);
    const endpoint = (end) => ({ node: end[0], pin: end[1], side: from.owner?.id === end[0] ? 'inner' : 'outer', frame: from.frame });

    const kept = [];
    const inside = [];
    const crossing = [];
    for (const w of source.wires) {
      const a = moved.has(w.from[0]);
      const b = moved.has(w.to[0]);
      if (a && b) inside.push(w);
      else if (!a && !b) kept.push(w);
      else {
        const src = endpoint(w.from);
        const dst = endpoint(w.to);
        crossing.push({ src, dst, hint: { ...more, srcY: pinY(src, 'out'), dstY: pinY(dst, 'in'), plain: true } });
      }
    }

    const o0 = this.origin(from.owner);
    const o1 = this.origin(target.owner);
    const nodes = source.nodes.filter((n) => moved.has(n.id));
    source.nodes = source.nodes.filter((n) => !moved.has(n.id));
    source.wires = kept;
    for (const n of nodes) {
      n.x += o0.x - o1.x;
      n.y += o0.y - o1.y;
      dest.nodes.push(n);
    }
    dest.wires.push(...inside);
    this.touch();

    const touched = [];   // tunnels des structures restées en place dont un fil vient d'être défait
    const lost = [];      // fils qui ne se refont pas : voir siblingFrames
    for (const c of crossing) {
      for (const ep of [c.src, c.dst]) {
        const n = this.node(ep.node);
        if (!moved.has(ep.node) && n?.tunnels && tunnelKind(n, ep.pin)) touched.push([n, ep.pin]);
      }
      lost.push(...this.reconnect(c.src, c.dst, c.hint));
    }
    for (const [node, id] of touched) this.dropIdleTunnel(node, id);
    return lost;
  }

  // Refait un fil après un changement de cadre. Quand l'autre bout du fil est un tunnel de la
  // structure où le bloc vient d'entrer, ou qu'il vient de quitter, le bloc se relie directement à
  // ce qui se trouve de l'autre côté de ce tunnel : la donnée ne fait pas de détour par le bord.
  // Renvoie ce qui n'a pas pu être refait : une liste de { owner, from, to } (voir siblingFrames).
  reconnect(src, dst, hint) {
    const end = (e, owner, frame) => ({ node: e[0], pin: e[1], side: owner?.id === e[0] ? 'inner' : 'outer', frame });
    const within = (ep, node) => this.chain(this.endpointScope(ep)).find((sc) => sc.owner === node);
    // Relie, ou dit pourquoi ce n'est pas possible.
    const link = (a, b) => {
      const refused = this.siblingFrames(a, b);
      this.connect(a, b, hint);
      return refused ? [refused] : [];
    };

    const into = this.node(dst.node);
    const kindIn = into?.tunnels ? tunnelKind(into, dst.pin) : null;
    if (dst.side !== 'inner' && kindIn === 'in') {
      // Le bloc alimentait un tunnel d'entrée et se retrouve dans la structure : il alimente
      // directement, dans son cadre, ce que lisait ce tunnel.
      const at = within(src, into);
      if (at) {
        const frame = into.frames[at.frame];
        const readers = frame.wires.filter((w) => w.from[0] === into.id && w.from[1] === dst.pin);
        frame.wires = frame.wires.filter((w) => !readers.includes(w));
        this.touch();
        return readers.flatMap((w) => link(src, end(w.to, into, at.frame)));
      }
    }
    if (dst.side === 'inner' && kindIn === 'pass' && within(src, into)?.frame !== dst.frame) {
      // Le bloc donnait sa valeur à un passage et a quitté le cadre : il alimente directement, d'où
      // il se trouve maintenant, ce que les cadres suivants lisaient par ce passage.
      const lost = [];
      into.frames.forEach((frame, k) => {
        const readers = frame.wires.filter((w) => w.from[0] === into.id && w.from[1] === dst.pin);
        frame.wires = frame.wires.filter((w) => !readers.includes(w));
        this.touch();
        for (const w of readers) lost.push(...link(src, end(w.to, into, k)));
      });
      return lost;
    }
    if (dst.side === 'inner' && kindIn === 'out' && isLoop(into) && !within(src, into)) {
      // Le bloc alimentait un tunnel de sortie et se retrouve hors de la boucle : il alimente
      // directement ce que ce tunnel alimentait dehors. (Pour une condition, la valeur doit encore
      // passer par le cas : le chemin ordinaire, par un tunnel d'entrée, s'en charge.)
      const outside = this.scopeOf(into.id);
      const d = this.diagram(outside);
      const readers = d.wires.filter((w) => w.from[0] === into.id && w.from[1] === dst.pin);
      d.wires = d.wires.filter((w) => !readers.includes(w));
      this.touch();
      return readers.flatMap((w) => link(src, end(w.to, outside.owner, outside.frame)));
    }
    const from = this.node(src.node);
    if (src.side !== 'inner' && from?.tunnels && tunnelKind(from, src.pin) === 'out') {
      // Le bloc lisait un tunnel de sortie et se retrouve dans la structure : il lit directement,
      // dans son cadre, ce qui alimentait ce tunnel. Dans une séquence, ce peut être un autre cadre
      // qui l'alimentait : la valeur en vient par un passage, s'il précède celui du bloc.
      const at = within(dst, from);
      if (at) {
        const feeds = (frame) => frame.wires.find((w) => w.to[0] === from.id && w.to[1] === src.pin);
        let k = at.frame;
        if (!feeds(from.frames[k]) && from.type === 'sequence') k = from.frames.findIndex((frame) => feeds(frame));
        const feed = k >= 0 ? feeds(from.frames[k]) : null;
        return feed ? link(end(feed.from, from, k), dst) : [];
      }
    }
    if (src.side === 'inner' && from?.tunnels && tunnelKind(from, src.pin) === 'pass') {
      // Le bloc lisait un passage et se retrouve dans le cadre qui l'écrit : il lit directement ce
      // que ce cadre y câblait.
      const writer = passageSpan(from, src.pin).from;
      if (within(dst, from)?.frame === writer) {
        const feed = from.frames[writer].wires.find((w) => w.to[0] === from.id && w.to[1] === src.pin);
        if (feed) return link(end(feed.from, from, writer), dst);
      }
    }
    return link(src, dst);
  }

  // Un tunnel d'entrée ou un passage que plus rien ne lit, ou un tunnel de sortie que plus rien
  // n'utilise dehors, perd ses derniers fils ; il sera retiré avec eux à la validation (voir prune).
  dropIdleTunnel(node, id) {
    const e = this.entry(node.id);
    if (!e) return;
    const kind = tunnelKind(node, id);
    const leaves = (w) => w.from[0] === node.id && w.from[1] === id;
    const arrives = (w) => w.to[0] === node.id && w.to[1] === id;
    if (kind === 'in' && !node.frames.some((f) => f.wires.some(leaves))) {
      e.diagram.wires = e.diagram.wires.filter((w) => !arrives(w));
    } else if ((kind === 'out' && !e.diagram.wires.some(leaves)) || (kind === 'pass' && !node.frames.some((f) => f.wires.some(leaves)))) {
      for (const f of node.frames) f.wires = f.wires.filter((w) => !arrives(w));
    }
    this.touch();
  }

  // Retire une structure en laissant, dans le diagramme qui la contenait, le contenu de ses cadres
  // « frames » ; les blocs gardent leur place sur la feuille. Les fils qui passaient par ses tunnels
  // sont refaits en direct : ce qu'un tunnel d'entrée, un registre à décalage ou un passage donnait à
  // lire vient désormais de ce qui l'alimentait, et ce que l'extérieur lisait d'un tunnel de sortie
  // ou d'un registre vient de ce qui y était câblé à l'intérieur (un registre que rien n'écrit rend
  // sa valeur de départ). Un tunnel indexé reliait un tableau à un élément : le fil est gardé, et
  // c'est la vérification du projet qui dira si les types s'accordent encore.
  // Les fils reliés aux bornes propres à la structure (i, N, condition d'arrêt, sélecteur…) n'ont
  // plus d'objet. Renvoie { nodes : identifiants des blocs gardés, lost : nombre de fils perdus }.
  unwrap(node, frames) {
    const e = this.entry(node.id);
    if (!e || !node.frames) return { nodes: [], lost: 0 };
    if (node.tunnels?.some((t) => t.var)) this.expandRegisters(node);   // ses accès restent, eux (0.20)
    const parent = e.diagram;
    const kept = frames.map((k) => node.frames[k]).filter(Boolean);
    const ours = (end) => end[0] === node.id;
    const outerFeed = (pin) => parent.wires.find((w) => ours(w.to) && w.to[1] === pin);
    const innerFeed = (pin) => {
      for (const frame of kept) {
        const w = frame.wires.find((x) => ours(x.to) && x.to[1] === pin);
        if (w) return w;
      }
      return null;
    };
    // Source réelle de ce qu'une extrémité donne à lire : elle-même, ou ce qui alimente la borne de
    // la structure d'où elle part. depth borne la remontée de passage en passage.
    const source = (end, depth = 0) => (ours(end) ? readInside(end[1], depth + 1) : end);
    const readInside = (pin, depth = 0) => {
      if (depth > node.frames.length + 2) return null;
      const kind = tunnelKind(node, pin);
      if (kind === 'in' || kind === 'shift') return outerFeed(pin)?.from || null;
      if (kind === 'pass') {
        const w = innerFeed(pin);
        return w ? source(w.from, depth) : null;
      }
      return null;   // borne propre à la structure : i, temps écoulé, code d'erreur…
    };
    const readOutside = (pin) => {
      const kind = tunnelKind(node, pin);
      if (kind !== 'out' && kind !== 'shift') return null;
      const w = innerFeed(pin);
      if (w) return source(w.from);
      return kind === 'shift' ? readInside(pin) : null;
    };

    let lost = 0;
    const wires = [];
    for (const w of parent.wires) {
      if (ours(w.to)) {
        if (!tunnelKind(node, w.to[1])) lost++;   // N d'une boucle For, sélecteur d'une condition
        continue;
      }
      if (!ours(w.from)) {
        wires.push(w);
        continue;
      }
      const from = readOutside(w.from[1]);
      if (from) wires.push({ id: w.id, from: [...from], to: w.to });   // autre source : son tracé choisi ne vaut plus
      else lost++;
    }
    const nodes = [];
    for (const frame of kept) {
      for (const w of frame.wires) {
        if (ours(w.to)) {
          if (!tunnelKind(node, w.to[1])) lost++;   // condition d'arrêt, période, relance d'une erreur…
          continue;
        }
        if (!ours(w.from)) {
          wires.push(w);
          continue;
        }
        const from = readInside(w.from[1]);
        if (from) wires.push({ id: w.id, from: [...from], to: w.to });
        else lost++;
      }
      for (const n of frame.nodes) {
        n.x += node.x;
        n.y += node.y;
        nodes.push(n);
      }
    }
    parent.nodes = parent.nodes.filter((n) => n !== node).concat(nodes);
    parent.wires = wires;
    this.touch();
    return { nodes: nodes.map((n) => n.id), lost };
  }
}
