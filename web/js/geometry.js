// geometry.js — forme et broches de chaque nœud, tracé des fils.
// Toutes les cotes sont des multiples de 10 : deux broches alignées donnent un fil droit.

import { textWidth, clamp } from './util.js';
import {
  STRUCT, isStructure, isLoop, isFlat, shownFrame, visibleFrames, frameStart, frameLabel, frameRuns, caseKind, disableState,
  continuesWhileTrue, DISABLE_SHORT, passageSpan, fixedPins, conditionDirective, isParallel, readsOnly, taskName, frameUsers,
} from './structures.js';
import { baseOf, rankOf, isConcrete, formatValue, isEnum, enumValues, enumName, typeAbbr } from './types.js';
import { blockInputs, blockOutputs, repeatOf, subviDef, memberDef, bundleDef, isBundle, enumDef, classDef, isClassNode } from './blocks.js';
import { codePins, CODE_MIN_W, CODE_MIN_H, CODE_HEAD, CODE_LINE, CODE_PAD } from './code.js';
import { FORMAT_NODES, formatDef } from './formats.js';

const ceil10 = (v) => Math.ceil(v / 10) * 10;

// Directive d'une désactivation selon une condition (0.25), sur sa pastille : coupée au-delà de 30 signes.
const clipDirective = (text) => (text.length > 30 ? text.slice(0, 29) + '…' : text);

function truncate(text, cls, maxWidth) {
  if (textWidth(text, cls) <= maxWidth) return text;
  let s = text;
  while (s.length > 1 && textWidth(s + '…', cls) > maxWidth) s = s.slice(0, -1);
  return s + '…';
}

// La place que prend, à gauche de lui, le petit dossier d'une valeur qu'attend un chemin (paths.js) : onze points de
// dessin, et l'écart qui le sépare d'un chevron.
const BROWSE_ROOM = 15;

// Un chemin se reconnaît à sa fin, le nom du fichier : c'est son début qui est coupé (« "…mesures\essai.csv" »).
function truncateHead(text, cls, maxWidth) {
  if (textWidth(text, cls) <= maxWidth) return text;
  const lead = text.startsWith('"') ? '"…' : '…';
  let s = text.slice(lead.length - 1);
  while (s.length > 1 && textWidth(lead + s, cls) > maxWidth) s = s.slice(1);
  return lead + s;
}

// Décrit une structure. Ses broches sont rangées par face :
//   inputs / outputs    face extérieure, vue du diagramme qui contient la structure ;
//   innerOut / innerIn  face intérieure, vue du cadre affiché (sources puis destinations).
// Un tunnel ou un registre a une broche sur chaque face, de part et d'autre du bord. Les broches
// sont « nues » : pas de pastille, c'est la borne dessinée sur le bord (terminals) qui se saisit.
// Un passage d'une séquence n'a que des broches intérieures, propres à un cadre (frame) : une
// destination au bord droit du cadre qui l'écrit, une source au bord gauche de ceux qui le lisent.
function describeStructure(node, ctx) {
  const def = STRUCT[node.type];
  const w = node.w;
  const h = node.h;
  const shown = shownFrame(node);
  const flat = isFlat(node);
  // Un tunnel indexé n'a pas le même type de part et d'autre du bord : un tableau dehors, un élément dedans.
  const outerType = (pin) => ctx.vi?.pins?.[node.id + '.' + pin] || 'unknown';
  const innerType = (pin) => ctx.vi?.pins?.[node.id + ':' + pin] || 'unknown';
  const outerCoerced = (pin) => !!ctx.coerced?.has(node.id + '.' + pin);
  const innerCoerced = (pin) => visibleFrames(node).some((f) => ctx.coerced?.has(node.id + '.' + pin + '@' + f));
  const state = node.type === 'disable' ? disableState(node) : null;
  // Une spécialisation (0.57) : les types T des appels qui gardent le cadre affiché, sur sa pastille. Si le VI a des
  // appels et qu'aucun ne le garde, le cadre n'est pas compilé : hachuré, comme le cadre écarté d'une désactivation.
  const users = node.type === 'specialize' ? frameUsers(node, shown, ctx.vi) : null;
  // Ce que tient une section exclusive (0.34) : sous un verrou lecteurs-écrivain, elle lit ou elle écrit.
  const lockBase = node.type === 'exclusive' ? baseOf(outerType('lock')) : null;
  // Son onglet dit ce qui la distingue : le nom d'une tâche, les tours parallèles d'une boucle For (0.34). Celui d'une
  // structure d'événements (format 46) est court : les événements du cadre affiché le suivent.
  const title = node.type === 'task' && taskName(node) ? truncate(`Tâche ${taskName(node)}`, 'nt-legend', Math.max(60, w - 60))
    : isParallel(node) ? 'Boucle For, tours parallèles'
      : lockBase === 'rwlock' ? (readsOnly(node) ? 'Section de lecture' : 'Section d\'écriture')
        : node.type === 'event' ? 'Événements'
          : def.title;
  // Une structure d'événements : le nom de ce que ses cadres écoutent — une commande, un élément de l'IHM (ctx.nameOf) —,
  // et le type de la valeur dans le cadre affiché, celui de ses commandes quand elles ont toutes le même (l'analyse fait de
  // même : typeEvents).
  const eventType = () => {
    const types = (node.frames[shown]?.values || []).filter((e) => e.event === 'value').map((e) => ctx.variable?.(e.var)?.type || 'unknown');
    const own = types.length && types.every((t) => t === types[0] && isConcrete(t)) ? types[0] : 'unknown';
    return own !== 'unknown' ? own : innerType('value@' + shown);
  };
  const events = node.type === 'event';
  const g = {
    kind: 'structure', sub: node.type, title, w, h, shown, flat, parallel: isParallel(node),
    // Un seul cadre visible à la fois : son nom, entre les flèches qui passent au précédent et au suivant. Une structure
    // d'événements dit toujours ce que traite son cadre, même si elle n'en a qu'un (single : sans flèches alors).
    frameName: (node.frames.length > 1 || events) && !flat ? frameLabel(node, shown, ctx.nameOf, true) : null,
    frameFull: events ? frameLabel(node, shown, ctx.nameOf) : null,
    single: node.frames.length === 1,
    // Séquence à plat : ses bandes, de gauche à droite.
    bands: flat ? node.frames.map((f, k) => ({ x: frameStart(node, k), w: f.w })) : null,
    // Désactivation : son état, et si le cadre affiché est celui qu'elle écarte.
    // Selon une condition (0.25) : la directive elle-même, #ifdef SIMULATION, coupée si elle est longue.
    state: users ? 'types' : state,
    stateText: users ? (users.length ? truncate('T = ' + users.map(typeAbbr).join(', '), 'nt-legend', 150) : 'aucun appel')
      : state === 'macro' ? clipDirective(conditionDirective(node.props?.condition)) : state ? DISABLE_SHORT[state] : null,
    users,
    idle: (!flat && !frameRuns(node, shown, ctx.debug, ctx.vi?.conditions?.[node.id])) || (!!users && !users.length),
    inputs: [], outputs: [], innerOut: [], innerIn: [], terminals: [],
    through: [],   // passages : le trait qui traverse les cadres entre celui qui écrit et celui qui lit
  };
  const pin = (list, id, name, type, x, y, extra) => list.push({ id, name, type, x, y, bare: true, ...extra });

  if (node.type === 'for') {
    const name = 'N : nombre d\'itérations';
    pin(g.inputs, 'n', name, 'i32', -10, 30, { hit: [-6, -10, 16, 20], coerced: outerCoerced('n') });
    pin(g.innerOut, 'n', name, 'i32', 10, 30, { hit: [-10, -10, 16, 20] });
    g.terminals.push({ kind: 'box', pin: 'n', x: 0, y: 30, type: 'i32', text: 'N' });
  }
  if (node.type === 'task') {
    // Le jeton d'arrêt de la tâche (0.33), facultatif : non câblé, elle prend celui de la tâche qui la lance.
    pin(g.inputs, 'token', 'Jeton d\'arrêt : « Demander l\'arrêt » arrête la tâche ; non câblé, elle s\'arrête avec la tâche qui la lance', 'stop_token',
      -10, 30, { hit: [-6, -10, 16, 20], coerced: outerCoerced('token') });
    g.terminals.push({ kind: 'token', pin: 'token', x: 0, y: 30, type: 'stop_token' });
  }
  if (node.type === 'exclusive') {
    // Le verrou de la section (0.33), facultatif : un verrou, un sémaphore, ou un verrou lecteurs-écrivain
    // (0.34) ; non câblé, celui des variables partagées.
    const type = lockBase === 'semaphore' || lockBase === 'rwlock' ? lockBase : 'mutex';
    pin(g.inputs, 'lock', 'Verrou : un verrou, un verrou lecteurs-écrivain, ou un sémaphore dont la section tient une place ; non câblé, celui des variables partagées', type,
      -10, 30, { hit: [-6, -10, 16, 20], coerced: outerCoerced('lock') });
    g.terminals.push({ kind: 'lock', pin: 'lock', x: 0, y: 30, type });
  }
  if (events) {
    // Le délai d'une structure d'événements (format 46), facultatif : non câblé, elle attend sans fin.
    const name = 'Délai, en millisecondes : passé sans événement, le cadre « délai écoulé » s\'exécute ; non câblé, la structure attend sans fin';
    pin(g.inputs, 'timeout', name, 'i32', -10, 30, { hit: [-6, -10, 25, 20], coerced: outerCoerced('timeout') });
    g.terminals.push({ kind: 'box', pin: 'timeout', x: 0, y: 30, type: 'i32', text: 'ms' });
  }
  if (node.type === 'case') {
    // Le sélecteur prend la couleur de ce sur quoi la condition aiguille : une énumération du projet (0.39)
    // par son nom, tant que le projet l'a.
    const kind = caseKind(node);
    const type = kind === 'enum' ? (isEnum(node.props?.type) ? node.props.type : 'unknown') : { bool: 'bool', int: 'i32', string: 'string' }[kind];
    pin(g.inputs, 'sel', 'Sélecteur : choisit le cas exécuté', type, -10, 30, { hit: [-6, -10, 25, 20], coerced: outerCoerced('sel') });
    g.terminals.push({ kind: 'box', pin: 'sel', x: 0, y: 30, type, text: '?' });
  }
  if (isLoop(node)) {
    pin(g.innerOut, 'i', 'i : numéro de l\'itération, à partir de 0', 'i32', 30, h - 30, { hit: [-20, -10, 26, 20] });
    g.terminals.push({ kind: 'box', pin: 'i', x: 20, y: h - 30, type: 'i32', text: 'i' });
  }
  if (node.type === 'while') {
    const again = continuesWhileTrue(node);
    pin(g.innerIn, 'stop', again ? 'Condition : la boucle continue tant qu\'elle est vraie' : 'Condition d\'arrêt : la boucle s\'arrête quand elle est vraie',
      'bool', w - 30, h - 30, { hit: [-6, -10, 26, 20] });
    g.terminals.push({ kind: 'stop', pin: 'stop', x: w - 20, y: h - 30, type: 'bool', again });
  }
  // Boucle cadencée, gestion d'erreur, structure d'événements : leurs autres bornes fixes, en colonne au-dessus des
  // coins du bas. Celles d'une gestion d'erreur n'existent que dans le cadre « En cas d'erreur ». La valeur d'un
  // événement et celle d'avant n'ont pas de type écrit : elles prennent celui des commandes du cadre affiché. Ce qu'apprend
  // un geste ne se montre que dans le cadre qui en attend un (fixedPins).
  const fixed = node.type === 'timed' || node.type === 'try' || events ? fixedPins(node, shown) : null;
  if (fixed && (fixed.frame === undefined || fixed.frame === shown)) {
    fixed.left.forEach(([id, written, text, tip], k) => {
      if (id === 'i') return;   // posée plus haut, comme pour toute boucle
      const type = written || eventType();
      pin(g.innerOut, id, tip, type, 30, h - 30 - 20 * k, { hit: [-20, -10, 26, 20] });
      g.terminals.push({ kind: 'box', pin: id, x: 20, y: h - 30 - 20 * k, type, text });
    });
    fixed.right.forEach(([id, type, text, tip], k) => {
      pin(g.innerIn, id, tip, type, w - 30, h - 30 - 20 * k, { hit: [-6, -10, 26, 20], coerced: innerCoerced(id) });
      g.terminals.push(id === 'stop' ? { kind: 'stop', pin: id, x: w - 20, y: h - 30 - 20 * k, type, again: false }
        : { kind: 'box', pin: id, x: w - 20, y: h - 30 - 20 * k, type, text });
    });
  }

  for (const t of node.tunnels || []) {
    const outer = outerType(t.id);
    const inner = innerType(t.id);
    const type = baseOf(outer) !== 'unknown' ? outer : inner;   // la borne prend la couleur de ce qui la traverse
    const indexed = t.mode === 'index' && t.kind !== 'shift';
    if (t.kind === 'in') {
      const note = indexed ? 'indexé (un élément du tableau par itération)' : '';
      pin(g.inputs, t.id, 'Tunnel d\'entrée', outer, -6, t.y, { note });
      pin(g.innerOut, t.id, 'Tunnel d\'entrée', inner, 6, t.y, { note });
      g.terminals.push({ kind: 'tunnel', pin: t.id, x: 0, y: t.y, type, indexed });
    } else if (t.kind === 'out') {
      const note = indexed ? 'indexé (les valeurs de toutes les itérations, en tableau)' : '';
      pin(g.innerIn, t.id, 'Tunnel de sortie', inner, w - 6, t.y, { note, coerced: innerCoerced(t.id) });
      pin(g.outputs, t.id, 'Tunnel de sortie', outer, w + 6, t.y, { note });
      g.terminals.push({ kind: 'tunnel', pin: t.id, x: w, y: t.y, type, indexed });
    } else if (t.kind === 'pass') {
      if (node.type !== 'sequence') continue;   // n'a de sens que là : l'analyse le signale
      // À plat, le passage se tient sur les traits de séparation, du cadre qui l'écrit au dernier qui
      // le lit. Empilée, la séquence le montre sur le bord droit du cadre qui l'écrit, et sur le bord
      // gauche de tous ceux qui le suivent.
      const span = passageSpan(node, t.id);
      const sinks = new Set([span.from, ...span.writers]);
      const sources = new Set(span.readers);
      for (let k = span.from + 1; k <= (flat ? span.to : node.frames.length - 1); k++) sources.add(k);
      const origin = span.writers.length ? `donnée par le cadre ${span.from + 1}` : 'qu\'aucun cadre ne donne encore';
      const drawn = new Set();
      const mark = (x) => {
        if (drawn.has(x)) return;
        drawn.add(x);
        g.terminals.push({ kind: 'pass', pin: t.id, x, y: t.y, type: inner });
      };
      for (const k of visibleFrames(node)) {
        const x0 = flat ? frameStart(node, k) : 0;
        const x1 = flat ? x0 + node.frames[k].w : w;
        if (sinks.has(k)) {
          pin(g.innerIn, t.id, 'Passage : la valeur câblée ici se lit dans les cadres suivants', inner, x1 - 6, t.y, { frame: k });
          mark(x1);
        }
        if (sources.has(k)) {
          pin(g.innerOut, t.id, `Passage : valeur ${origin}`, inner, x0 + 6, t.y, { frame: k });
          mark(x0);
        }
      }
      if (flat && span.to > span.from + 1) {
        g.through.push({ x1: frameStart(node, span.from + 1), x2: frameStart(node, span.to), y: t.y, type: inner });
      }
    } else if (isLoop(node) && t.var) {
      // Registre sur une variable (0.20) : pas de valeur initiale à câbler, la variable en tient lieu.
      // Son nom se lit à gauche de la boucle, devant le registre.
      const v = ctx.variable?.(t.var) || null;
      const full = v ? (v.name || 'sans nom') : 'variable introuvable';
      const vt = v && isConcrete(v.type) ? v.type : type;
      pin(g.innerOut, t.id, `Registre sur « ${full} » : sa valeur au début du tour`, vt, 7, t.y);
      pin(g.innerIn, t.id, `Registre sur « ${full} » : la valeur à y écrire à la fin du tour`, vt, w - 7, t.y, { coerced: innerCoerced(t.id) });
      pin(g.outputs, t.id, `Registre sur « ${full} » : sa valeur après la boucle`, vt, w + 7, t.y);
      g.terminals.push(
        { kind: 'shift', pin: t.id, x: 0, y: t.y, type: vt, arrow: 'down', bound: true, label: truncate(full, 'nt-var', 140), full, missing: !v, scope: v?.scope || 'local' },
        { kind: 'shift', pin: t.id, x: w, y: t.y, type: vt, arrow: 'up', bound: true });
    } else if (isLoop(node)) {
      pin(g.inputs, t.id, 'Registre à décalage, valeur initiale', type, -7, t.y, { coerced: outerCoerced(t.id) });
      pin(g.innerOut, t.id, 'Registre à décalage, valeur de l\'itération précédente', type, 7, t.y);
      pin(g.innerIn, t.id, 'Registre à décalage, valeur pour l\'itération suivante', type, w - 7, t.y, { coerced: innerCoerced(t.id) });
      pin(g.outputs, t.id, 'Registre à décalage, valeur finale', type, w + 7, t.y);
      g.terminals.push({ kind: 'shift', pin: t.id, x: 0, y: t.y, type, arrow: 'down' }, { kind: 'shift', pin: t.id, x: w, y: t.y, type, arrow: 'up' });
    }
  }
  g.legendW = Math.ceil(textWidth(g.title, 'nt-legend'));
  // Les événements d'un cadre font vite une longue ligne : elle suit la largeur de la structure, et se coupe plutôt que
  // de dépasser de son bord (l'infobulle et les propriétés la disent en entier).
  if (g.frameName) g.frameName = truncate(g.frameName, 'nt-legend', events ? clamp(w - g.legendW - 94, 60, 320) : 180);
  g.frameW = g.frameName ? Math.ceil(textWidth(g.frameName, 'nt-legend')) : 0;
  g.stateW = g.stateText ? Math.ceil(textWidth(g.stateText, 'nt-legend')) + 12 : 0;
  // Largeur de la légende : le titre, le sélecteur de cadre, puis l'état d'une désactivation.
  g.legendFull = g.legendW + 12 + (g.frameName ? g.frameW + 40 : 0) + (g.stateW ? g.stateW + 6 : 0);
  // Ce qu'il lui faut au plus juste : une structure d'événements se resserre jusque-là, son cadre nommé plus court.
  if (events) g.legendMin = g.legendW + 12 + Math.min(g.frameW, 60) + 40;
  return g;
}

// Décrit un nœud : nature, dimensions, textes et position des broches (relative au nœud).
// ctx = { blocks, analysis, vi, coerced, variable } où vi est l'analyse du VI affiché et variable(id)
// renvoie la variable désignée par un accès : { name, type, declared, scope }, type étant résolu.
// Nœuds d'arguments (0.22) : ils agissent sur l'entrée et la sortie répétables du VI où ils sont posés.
export const ARG_NODES = {
  argcount: {
    title: 'Nombre d\'arguments', inputs: [], outputs: [{ id: 'out', name: 'nombre', type: 'i32' }],
    description: 'Le nombre de valeurs que l\'appel donne à l\'entrée répétable du VI, ou, s\'il n\'a qu\'une sortie répétable, le nombre de sorties qu\'il en attend. En C++ : le paramètre du nombre (liste variable du C), sizeof... (modèle variadique), ou la taille du tableau.',
  },
  argnext: {
    title: 'Argument suivant', inputs: [], outputs: [{ id: 'out', name: 'valeur', type: 'unknown' }],
    description: 'La valeur suivante de l\'entrée répétable du VI : la première à sa première exécution, puis les autres dans l\'ordre. Au-delà de leur nombre, la valeur nulle du type. En C++, sous la forme « liste variable du C » : va_arg.',
  },
  argwrite: {
    title: 'Écrire l\'argument suivant', inputs: [{ id: 'in', name: 'valeur', type: 'unknown' }], outputs: [],
    description: 'Écrit la valeur reçue dans la sortie répétable suivante de l\'appel : la première à sa première exécution, puis les autres. Sous la forme « liste variable du C », à l\'adresse que l\'appel a donnée, comme scanf.',
  },
};

// Les deux nœuds de l'appel (0.55) : ce que le VI apprend de l'appel qui l'exécute, que le générateur lui passe en arguments
// cachés. « Texte de l'argument » nomme l'entrée dont il donne le texte (props.var).
export const CALL_NODES = {
  callsite: {
    title: 'Lieu de l\'appel', inputs: [],
    outputs: [{ id: 'lieu', name: 'lieu', type: 'string' }, { id: 'vi', name: 'VI', type: 'string' }, { id: 'bloc', name: 'bloc', type: 'string' },
      { id: 'fichier', name: 'fichier', type: 'string' }, { id: 'ligne', name: 'ligne', type: 'i32' }],
    description: 'Où le VI est appelé : « VI « Main », bloc n7 (vi_Main.cpp, ligne 42) », puis le VI et le bloc appelants, le fichier et la ligne du C++ de l\'appel. '
      + 'Pour une trace ou un message d\'erreur qui dit d\'où il vient, comme __FILE__ et __LINE__ dans une macro. Appelé depuis un nœud de code, le VI n\'en connaît que le fichier et la ligne.',
  },
  argtext: {
    title: 'Texte de l\'argument', inputs: [], outputs: [{ id: 'out', name: 'texte', type: 'string' }],
    description: 'Ce que l\'appel câble sur une entrée du VI, en mots : « constante 2.5 », « variable « tension » », « sortie « résultat » de « Additionner » ». '
      + 'L\'équivalent de #x dans une macro, pour un message qui nomme ce qui est vérifié.',
  },
};

// Nœud de format (0.24) : sa bande du format occupe la rangée sous le titre ; les broches suivent.
export const FORMAT_TOP = 40;

// Portes logiques (0.23) : le corps de chacune, et la bulle de celles qui nient leur résultat.
export const GATES = {
  and: { body: 'and', bubble: false },
  or: { body: 'or', bubble: false },
  xor: { body: 'xor', bubble: false },
  not: { body: 'buffer', bubble: true },
  nand: { body: 'and', bubble: true },
  nor: { body: 'or', bubble: true },
  xnor: { body: 'xor', bubble: true },
};

// Tracé d'une porte de forme g (describeNode) : son corps, la seconde courbe du « ou exclusif », la
// bulle d'une négation, et les traits qui mènent chaque entrée jusqu'à un dos creusé. Formes ANSI.
export function gateOutline(g) {
  const tip = g.w - (g.bubble ? 9 : 0);
  const top = 1;
  const bottom = g.h - 1;
  const mid = g.h / 2;
  const x0 = g.body === 'xor' ? 7 : 1;
  const len = tip - x0;
  const depth = len * 0.16;                                  // creux du dos d'un « ou »
  const back = (x, y) => x + 4 * depth * ((y - top) / (bottom - top)) * (1 - (y - top) / (bottom - top));
  const r = (v) => Math.round(v * 100) / 100;
  let body;
  if (g.body === 'and') {
    const flat = x0 + len * 0.42;
    body = `M${x0} ${top}H${r(flat)}A${r(tip - flat)} ${r(mid - top)} 0 0 1 ${r(flat)} ${bottom}H${x0}Z`;
  } else if (g.body === 'buffer') {
    body = `M${x0} ${top}L${tip} ${mid}L${x0} ${bottom}Z`;
  } else {
    const c = r(x0 + len * 0.62);
    body = `M${x0} ${top}Q${c} ${top} ${tip} ${mid}Q${c} ${bottom} ${x0} ${bottom}Q${r(x0 + 2 * depth)} ${mid} ${x0} ${top}Z`;
  }
  const curved = g.body === 'or' || g.body === 'xor';
  return {
    body,
    back: g.body === 'xor' ? `M1 ${top}Q${r(1 + 2 * depth)} ${mid} 1 ${bottom}` : null,
    bubble: g.bubble ? { cx: g.w - 4.5, cy: mid, r: 4.2 } : null,
    stubs: curved ? g.inputs.map((p) => `M0 ${p.y}H${r(back(x0, p.y))}`) : [],
  };
}

export function describeNode(node, ctx) {
  if (isStructure(node)) return describeStructure(node, ctx);
  const props = node.props || {};
  const resolved = (pin, declared) => {
    const t = ctx.vi?.pins?.[node.id + '.' + pin];
    if (t && t !== 'unknown') return t;
    return isConcrete(declared) ? declared : 'unknown';
  };
  const isCoerced = (pin) => !!ctx.coerced?.has(node.id + '.' + pin);

  // Accès à une variable : son nom dans un cartouche à la couleur de son type. En lecture, la broche
  // est à droite ; en écriture, à gauche. De gauche à droite : le signe de sa portée (rien pour une
  // variable locale), le nom, entre crochets pour un tableau, puis le chevron qui ouvre la liste des
  // variables.
  if (node.type === 'var') {
    const v = ctx.variable?.(props.var) || null;
    const write = props.access === 'write';
    const type = v ? v.type : 'unknown';
    const rank = Math.min(rankOf(type), 2);   // une matrice n'est pas entre crochets : elle n'est pas un tableau
    const full = v ? (v.name || 'sans nom') : 'variable introuvable';
    const name = truncate(full, 'nt-var', 220);
    const scope = v ? v.scope : 'local';
    const nameX = 8 + (scope === 'local' ? 0 : 15) + (rank ? 3 + 3 * rank : 0);
    const nameW = Math.ceil(textWidth(name, 'nt-var'));
    // Lue par une entrée qui attend un chemin (paths.js) : un petit dossier, tout à droite, ouvre le navigateur de
    // fichiers pour choisir sa valeur initiale. Une globale se règle sur la page du projet : elle n'en a pas.
    const browse = !write && v && type === 'string' && scope !== 'global' && ctx.paths ? ctx.paths(node) : null;
    // Le chevron se tient à l'écart de la broche de sortie, dont la zone de saisie déborde sur le bloc.
    const w = Math.max(50, ceil10(nameX + nameW + (rank ? 3 + 3 * rank : 0) + (write ? 19 : 26) + (browse ? BROWSE_ROOM : 0)));
    const g = {
      kind: 'var', sub: write ? 'write' : 'read', type, scope, constant: !!v?.constant, name, full, nameX, nameW, rank, w, h: 20,
      pickX: write ? w - 10 : w - 17 - (browse ? BROWSE_ROOM : 0), browse, browseX: browse ? w - 16.5 : 0, missing: !v, inputs: [], outputs: [],
    };
    if (write) {
      g.inputs.push({
        id: 'in', name: full, type, declared: v && isConcrete(v.declared) ? v.declared : 'unknown', x: 0, y: 10, coerced: isCoerced('in'),
      });
    } else {
      g.outputs.push({ id: 'out', name: full, type, x: w, y: 10 });
    }
    return g;
  }

  // Nœud de code C++ : le bandeau du titre, puis trois colonnes. À gauche le nom des entrées, à
  // droite celui des sorties, au milieu le texte, coupé à ce que le cadre laisse voir.
  if (node.type === 'code') {
    const pin = (p) => ({ id: p.id, name: String(p.name ?? ''), declared: p.type, type: isConcrete(p.type) ? p.type : 'unknown' });
    const ins = codePins(node, 'inputs').map((p) => ({ ...pin(p), coerced: isCoerced(p.id) }));
    const outs = codePins(node, 'outputs').map(pin);
    const title = String(props.title ?? '').trim() || 'Code C++';
    const shownTitle = truncate(title, 'nt-title', 260);
    const gutter = (list) => (list.length ? Math.ceil(Math.max(...list.map((p) => textWidth(p.name || '?', 'nt-code')))) + 18 : 8);
    const gutterL = gutter(ins);
    const gutterR = gutter(outs);
    const rows = Math.max(ins.length, outs.length, 1);
    const minW = ceil10(Math.max(CODE_MIN_W, gutterL + gutterR + 80, textWidth(shownTitle, 'nt-title') + 52));
    const minH = ceil10(Math.max(CODE_MIN_H, CODE_HEAD + rows * 20 + 10));
    const w = Math.max(minW, ceil10(node.w || 280));
    const h = Math.max(minH, ceil10(node.h || 140));
    ins.forEach((p, i) => {
      p.x = 0;
      p.y = 30 + i * 20;
    });
    outs.forEach((p, i) => {
      p.x = w;
      p.y = 30 + i * 20;
    });
    // Le texte : ce qui tient dans la zone, une tabulation valant quatre espaces.
    const all = String(props.text ?? '').replace(/\r/g, '').split('\n');
    while (all.length > 1 && all[all.length - 1] === '') all.pop();
    const areaW = w - gutterL - gutterR;
    const cols = Math.max(4, Math.floor((areaW - 2 * CODE_PAD) / textWidth('0', 'nt-code')));
    const fits = Math.max(1, Math.floor((h - CODE_HEAD - CODE_PAD) / CODE_LINE));
    const lines = all.slice(0, fits).map((line) => {
      const flat = line.replace(/\t/g, '    ');
      return flat.length > cols ? flat.slice(0, cols - 1) + '…' : flat;
    });
    return {
      kind: 'code', title, shownTitle, w, h, minW, minH, gutterL, gutterR, lines, lineCount: all.length, hidden: all.length - lines.length,
      empty: all.every((line) => !line.trim()), inputs: ins, outputs: outs,
    };
  }

  // Valeur d'une macro (0.25) : le nom de la macro, précédé d'un dièse, dans un cartouche de constante à
  // la couleur du type de sa valeur ; le chevron ouvre la liste des macros.
  if (node.type === 'macro') {
    const full = String(props.name ?? '').trim();
    const name = truncate(full || 'macro ?', 'nt-macro', 220);
    const type = resolved('out', 'unknown');
    const w = Math.max(60, ceil10(22 + textWidth(name, 'nt-macro') + 26));
    return {
      kind: 'macro', type, name, full, w, h: 20, pickX: w - 17, missing: !full, inputs: [],
      outputs: [{ id: 'out', name: full || 'valeur', type, x: w, y: 10 }],
    };
  }

  if (ARG_NODES[node.type]) {
    // Nœuds d'arguments (0.22) : de petits blocs, dont le type est celui de l'élément de l'entrée ou de
    // la sortie répétable du VI, que l'analyse donne.
    const a = ARG_NODES[node.type];
    const ins = a.inputs.map((p) => ({ ...p, declared: p.type, type: resolved(p.id, p.type), coerced: isCoerced(p.id) }));
    const outs = a.outputs.map((p) => ({ ...p, type: resolved(p.id, p.type) }));
    const pinW = Math.max(0, ...ins.map((p) => textWidth(p.name, 'nt-pin')), ...outs.map((p) => textWidth(p.name, 'nt-pin')));
    const w = Math.max(80, ceil10(Math.max(textWidth(a.title, 'nt-title') + 18, pinW + 36)));
    ins.forEach((p) => {
      p.x = 0;
      p.y = 30;
    });
    outs.forEach((p) => {
      p.x = w;
      p.y = 30;
    });
    return { kind: 'block', title: a.title, w, h: 40, inputs: ins, outputs: outs };
  }

  if (CALL_NODES[node.type]) {
    // Les deux nœuds de l'appel (0.55) : des blocs sans entrée, une sortie par ce que l'appel apprend au VI. « Texte de
    // l'argument » dit dans son titre l'entrée dont il donne le texte.
    const a = CALL_NODES[node.type];
    const v = node.type === 'argtext' && props.var ? ctx.variable?.(props.var) : null;
    const title = node.type === 'argtext' ? (v ? truncate(`Texte de « ${v.name || 'sans nom'} »`, 'nt-title', 220) : 'Texte de l\'argument ?') : a.title;
    const outs = a.outputs.map((p) => ({ ...p, type: p.type }));
    const pinW = Math.max(0, ...outs.map((p) => textWidth(p.name, 'nt-pin')));
    const w = Math.max(80, ceil10(Math.max(textWidth(title, 'nt-title') + 18, pinW + 36)));
    outs.forEach((p, k) => {
      p.x = w;
      p.y = 30 + 20 * k;
    });
    return { kind: 'block', title, w, h: 20 + 20 * outs.length, inputs: [], outputs: outs, missing: node.type === 'argtext' && !v };
  }

  if (node.type === 'enum') {
    // La constante d'une énumération (0.39) : le nom de l'une de ses valeurs, et un chevron qui en ouvre la liste.
    // Elle se dessine comme une constante ; sans énumération connue, elle le dit.
    const values = enumValues(props.type);
    const type = values ? props.type : 'unknown';
    const full = values ? enumName(type, props.value ?? null) : (props.type ? `${props.type} ?` : 'énumération ?');
    const text = truncate(full, 'nt-value', 220);
    const w = clamp(ceil10(textWidth(text, 'nt-value') + 34), 50, 260);
    return {
      kind: 'const', type, text, full, w, h: 20, inputs: [], choices: (values || []).map((v) => v.id), pickX: w - 17, missing: !values, enumeration: true,
      outputs: [{ id: 'out', name: values ? props.type : 'valeur', type, x: w, y: 10 }],
    };
  }

  if (node.type === 'comment') {
    const lines = String(props.text ?? '').split('\n');
    const w = Math.max(40, ...lines.map((l) => textWidth(l, 'nt-comment'))) + 14;
    return { kind: 'comment', lines, w: Math.ceil(w), h: Math.max(20, lines.length * 16 + 6), inputs: [], outputs: [] };
  }

  let title;
  let style;
  let symbol = '';
  let ins;
  let outs;
  let missing = false;
  let resizable = false;      // bloc dont le nombre d'entrées se règle : une poignée sous le bloc
  let gate = null;            // forme de porte logique du bloc, s'il en a une (« gate » du catalogue)
  let caption = '';           // la légende d'un bloc (0.30) : la propriété que désigne « caption »
  let nature = '';            // la nature d'une popup : son logo, au bout du titre
  let aim = null;             // ce que vise un nœud « Propriétés » de l'IHM : le pictogramme et le type de son onglet

  if (node.type === 'prop' || node.type === 'method') {
    // Nœud de propriétés ou de méthode (0.19) : un bloc fait d'après ce que le type de valeur offre. Un
    // nœud de propriétés s'étire : une propriété de plus par rangée.
    const def = memberDef(node, ctx.blocks);
    title = def ? def.name : node.type === 'prop' ? 'Propriétés' : 'Méthode';
    style = 'member';
    missing = !def;
    ins = (def?.inputs || [{ id: 'o', name: 'valeur', type: 'unknown' }]).map((p) => ({ id: p.id, name: p.name, type: p.type }));
    outs = (def?.outputs || []).map((p) => ({ id: p.id, name: p.name, type: p.type }));
    resizable = node.type === 'prop' && !!def;
  } else if (isBundle(node)) {
    // « Assembler », « Désassembler » (0.38) : un bloc fait d'après un type du projet, une rangée par champ
    // montré. Ils s'étirent comme un nœud de propriétés.
    const def = bundleDef(node, ctx.types);
    title = def ? def.name : node.type === 'bundle' ? 'Assembler' : 'Désassembler';
    style = 'member';
    missing = !def;
    ins = (def?.inputs || [{ id: 'o', name: node.type === 'bundle' ? 'à partir de' : 'cluster', type: 'unknown', optional: node.type === 'bundle' }])
      .map((p) => ({ id: p.id, name: p.name, type: p.type, optional: !!p.optional }));
    outs = (def?.outputs || []).map((p) => ({ id: p.id, name: p.name, type: p.type }));
    resizable = !!def;
  } else if (isClassNode(node)) {
    // Les nœuds d'une classe (0.41) : un bloc fait d'après la classe et le membre qu'il exécute. « Propriétés » (0.42) :
    // une rangée par ligne, qui s'étire comme un nœud de propriétés.
    // « Méthode parente » (0.44) : le membre de la base qu'exécute le membre où il est posé (ctx.here).
    const def = classDef(node, ctx.types, ctx.analysis, ctx.members, ctx.here);
    title = def ? def.name : { self: 'Cet objet', new: 'Instancier', delete: 'Détruire', objprop: 'Propriétés', parent: 'Méthode parente' }[node.type] || 'Méthode';
    style = 'member';
    missing = !def || ((node.type === 'invoke' || node.type === 'parent') && !def.member);
    const object = node.type === 'invoke' || node.type === 'delete' || node.type === 'objprop' ? [{ id: 'o', name: 'objet', type: 'unknown' }] : [];
    ins = (def?.inputs || object).map((p) => ({ id: p.id, name: p.name, type: p.type, inout: !!p.inout, row: p.row }));
    outs = (def?.outputs || (node.type === 'delete' || node.type === 'parent' ? [] : [{ id: 'out', name: 'objet', type: 'unknown' }]))
      .map((p) => ({ id: p.id, name: p.name, type: p.type, inout: !!p.inout, row: p.row }));
    resizable = node.type === 'objprop' && !!def;
  } else if (node.type === 'ihmprop') {
    // « Propriétés » d'un élément de l'IHM (format 47) : un bloc fait d'après sa cible et ses lignes (ihmprops.js), une
    // rangée par réglage lu ou écrit, qui s'étire comme « Propriétés » d'un objet.
    // Son en-tête n'écrit que l'ID de sa cible ; un onglet dit le reste, par sa couleur et son pictogramme.
    const def = ctx.ihm ? ctx.ihm(node) : null;
    title = truncate(def ? def.title : 'à choisir', 'nt-title', 220);
    style = 'ihmprop';
    aim = { sign: def?.sign || 'var', type: def ? def.type : 'unknown', name: def?.name || 'Propriétés' };
    missing = !def || def.missing;
    ins = (def?.inputs || []).map((p) => ({ id: p.id, name: p.name, type: p.type, row: p.row }));
    outs = (def?.outputs || []).map((p) => ({ id: p.id, name: p.name, type: p.type, row: p.row }));
    resizable = !!def && !def.missing;
  } else if (node.type === 'ihmcall') {
    // « Méthode » d'un élément de l'IHM (format 52) : le même onglet et le même en-tête ; la première rangée dit la
    // méthode, les suivantes ses entrées (ihmcalls.js).
    const def = ctx.ihm ? ctx.ihm(node) : null;
    title = truncate(def ? def.title : 'à choisir', 'nt-title', 220);
    style = 'ihmcall';
    aim = { sign: def?.sign || 'var', type: def ? def.type : 'unknown', name: def?.name || 'Méthode', method: def?.method || '' };
    missing = !def || def.missing;
    ins = (def?.inputs || []).map((p) => ({ id: p.id, name: p.name, type: p.type, row: p.row }));
    outs = [];
  } else if (node.type === 'toenum') {
    // « Vers l'énumération » (0.39) : un bloc fait d'après une énumération du projet.
    const def = enumDef(node, ctx.types);
    title = def ? def.name : 'Vers l\'énumération';
    style = 'block';
    missing = !def;
    ins = (def?.inputs || [{ id: 'x', name: 'valeur', type: 'any' }]).map((p) => ({ id: p.id, name: p.name, type: p.type, optional: !!p.optional }));
    outs = (def?.outputs || []).map((p) => ({ id: p.id, name: p.name, type: p.type }));
  } else if (FORMAT_NODES[node.type]) {
    // Nœud de format (0.24) : une broche par conversion de son format, que montre une bande sous le titre.
    const def = formatDef(node);
    title = def.title;
    style = 'format';
    ins = def.inputs.map((p) => ({ ...p }));
    outs = def.outputs.map((p) => ({ ...p }));
  } else if (node.type === 'subvi') {
    const iface = ctx.analysis?.vis?.[props.vi]?.interface;
    title = ctx.analysis?.vis?.[props.vi]?.fn || props.vi || 'Sous-VI';   // une surcharge (0.45) : le nom de sa fonction
    style = 'subvi';
    missing = !iface;
    // Une entrée répétable (0.18) : autant d'entrées que l'appel en demande, et la poignée pour en changer.
    // Une sortie répétable (0.21) : autant de sorties, chacune en face de son entrée s'il y en a.
    const def = subviDef(iface);
    ins = blockInputs(def, props).map((p) => ({ id: p.id, name: p.name, type: p.type, inout: !!p.inout, copy: p.copy }));
    outs = blockOutputs(def, props).map((p) => ({ id: p.id, name: p.name, type: p.type, inout: !!p.inout, copy: p.copy }));
    resizable = !!repeatOf(def);
  } else if (node.type === 'macrocall') {
    // Appeler une macro (0.28) : un bloc fait d'après la macro-fonction (macrolist.js), ses paramètres en
    // entrées, les arguments de « ... » en groupe répété ; son titre, le nom de la macro après un dièse.
    const def = ctx.macroCall ? ctx.macroCall(node) : null;
    title = String(props.name ?? '').trim() || 'macro ?';
    style = 'macrocall';
    missing = !def;
    ins = blockInputs(def, props).map((p) => ({ id: p.id, name: p.name, type: p.type, copy: p.copy }));
    outs = blockOutputs(def, props).map((p) => ({ id: p.id, name: p.name, type: p.type, copy: p.copy }));
    resizable = !!repeatOf(def);
  } else {
    const def = ctx.blocks?.byId.get(node.type);
    if (!def) {
      return {
        kind: 'unknown', title: node.type, w: Math.max(80, ceil10(textWidth(node.type, 'nt-title') + 20)), h: 30,
        inputs: [], outputs: [],
      };
    }
    title = def.name;
    style = def.style || 'block';
    symbol = def.symbol || '';
    // Une liste : le premier qui dit quelque chose ; une entrée câblée ne dit plus ce qu'on en avait écrit.
    caption = [].concat(def.caption || []).filter((id) => !ctx.wired?.(node, id)).map((id) => String(props[id] ?? '').trim()).find(Boolean) || '';
    const draws = (def.params || []).find((p) => p.draw === 'nature');
    nature = draws ? props[draws.id] ?? draws.default : '';
    gate = GATES[def.gate] ? def.gate : null;
    // Le groupe répété, en autant d'exemplaires que le nœud en demande ; une sortie qui se répète avec
    // lui se range en face de la première entrée de son exemplaire.
    // optional (0.36) : une entrée que l'on peut laisser sans fil, la session d'une requête.
    // written : ce qu'on y a écrit dans la fiche (« edit »), que son fil, s'il y en a un, remplace.
    ins = blockInputs(def, props).map((p) => ({
      id: p.id, name: p.name, type: p.type, copy: p.copy, optional: !!p.optional,
      written: p.edit && props[p.id] !== undefined && !ctx.wired?.(node, p.id) ? props[p.id] : undefined,
    }));
    outs = blockOutputs(def, props).map((p) => ({ id: p.id, name: p.name, type: p.type, copy: p.copy }));
    resizable = !!repeatOf(def);

    if (style === 'const') {
      const param = def.params?.[0];
      const type = outs[0]?.type || 'f64';
      const full = formatValue(type, props.value ?? param?.default, props.base);   // un entier, dans sa base d'affichage
      // Câblée sur une entrée qui attend certaines valeurs (choices.js) : un chevron en ouvre la liste,
      // à l'écart de la broche de sortie comme celui d'une variable.
      const choices = ctx.choices ? ctx.choices(node, type) : [];
      // Câblée sur une entrée qui attend un chemin (paths.js) : un petit dossier, tout à droite, ouvre le navigateur
      // de fichiers ; et d'un chemin trop long, c'est la fin qui se lit.
      const browse = type === 'string' && ctx.paths ? ctx.paths(node) : null;
      const text = browse ? truncateHead(full, 'nt-value', 220) : truncate(full, 'nt-value', 220);
      const tw = textWidth(text, 'nt-value');
      // Le dossier seul tient dans la place d'un chevron : la constante s'élargit d'autant, pas plus.
      const room = (choices.length ? 20 : 0) + (browse ? (choices.length ? BROWSE_ROOM : 20) : 0);
      const w = clamp(ceil10(tw + 14 + room), room ? 50 : 30, 240 + ceil10(room));
      return {
        kind: 'const', type, text, full, w, h: 20, inputs: [], choices, pickX: choices.length ? w - 17 - (browse ? BROWSE_ROOM : 0) : 0,
        browse, browseX: browse ? w - 16.5 : 0,
        outputs: [{ id: outs[0]?.id || 'out', name: 'valeur', type, x: w, y: 10 }],
      };
    }
  }

  ins = ins.map((p) => ({ ...p, declared: p.type, type: resolved(p.id, p.type), coerced: isCoerced(p.id) }));
  outs = outs.map((p) => ({ ...p, type: resolved(p.id, p.type) }));

  if (style === 'operator') {
    const rows = Math.max(ins.length, outs.length, 1);
    const h = Math.max(40, rows * 20);
    const place = (list, x) => list.forEach((p, i) => {
      p.x = x;
      p.y = (h - (list.length - 1) * 20) / 2 + i * 20;
    });
    if (gate && ctx.gates) {
      // Dessiné en porte logique (0.23), si le workspace le demande : la forme dit la fonction. Une porte
      // haute, à beaucoup d'entrées, s'allonge un peu ; la bulle d'une négation s'ajoute au bout.
      const { body, bubble } = GATES[gate];
      const w = (body === 'buffer' ? 30 : Math.max(50, ceil10(h * 0.6))) + (bubble ? 10 : 0);
      place(ins, 0);
      place(outs, w);
      return { kind: 'gate', title, gate, body, bubble, w, h, inputs: ins, outputs: outs, resizable };
    }
    const shown = symbol || title;
    const cls = shown.length > 2 ? 'nt-symbol small' : 'nt-symbol';
    const w = Math.max(40, ceil10(textWidth(shown, cls) + 18));
    place(ins, 0);
    place(outs, w);
    return { kind: 'operator', title, symbol: shown, symbolClass: cls, w, h, inputs: ins, outputs: outs, resizable };
  }

  if (style === 'format') {
    // Le titre, la bande du format (double-clic : le modifier), puis une rangée par broche.
    const raw = String(props.format ?? '');
    const shown = truncate(raw, 'nt-format', 300);
    const inW = Math.max(0, ...ins.map((p) => textWidth(p.name, 'nt-pin')));
    const outW = Math.max(0, ...outs.map((p) => textWidth(p.name, 'nt-pin')));
    const w = Math.max(100, ceil10(Math.max(textWidth(title, 'nt-title') + 18, inW + outW + 36, textWidth(shown, 'nt-format') + 24)));
    ins.forEach((p, i) => {
      p.x = 0;
      p.y = FORMAT_TOP + 10 + i * 20;
    });
    outs.forEach((p, i) => {
      p.x = w;
      p.y = FORMAT_TOP + 10 + i * 20;
    });
    const rows = Math.max(ins.length, outs.length, 1);
    return { kind: 'format', title, format: shown, full: raw, w, h: FORMAT_TOP + rows * 20, inputs: ins, outputs: outs };
  }

  // Une entrée et sortie a ses deux broches sur la même ligne : des appels mis à la suite se relient
  // par des fils droits. La sortie d'un exemplaire d'un groupe répété se range en face de la première
  // entrée de cet exemplaire. Les autres sorties prennent, dans l'ordre, les lignes qui restent.
  // Une broche peut dire sa rangée (« Propriétés » d'un objet, 0.42 : une rangée par ligne, son entrée ou sa sortie) ;
  // les autres entrées prennent la leur dans l'ordre. La rangée −1 est l'en-tête : l'entrée « ID » d'un nœud de l'IHM dont
  // l'élément arrive sur un fil (format 54), que le titre nomme.
  ins.forEach((p, i) => {
    if (p.row === undefined) p.row = i;
  });
  const inRow = new Map(ins.map((p) => [p.id, p.row]));
  const copyRow = new Map();
  ins.forEach((p) => {
    if (p.copy && !copyRow.has(p.copy)) copyRow.set(p.copy, p.row);
  });
  const taken = new Set(outs.filter((p) => p.row !== undefined).map((p) => p.row));
  for (const p of outs) {
    if (p.row !== undefined) continue;
    const row = p.inout ? inRow.get(p.id) : p.copy ? copyRow.get(p.copy) : undefined;
    if (row !== undefined && !taken.has(row)) {
      p.row = row;
      taken.add(row);
    }
  }
  let free = 0;
  for (const p of outs) {
    if (p.row !== undefined) continue;
    while (taken.has(free)) free++;
    p.row = free;
    taken.add(free);
  }
  const rows = Math.max(1, ...ins.map((p) => p.row + 1), ...outs.map((p) => p.row + 1));
  const inW = Math.max(0, ...ins.filter((p) => p.row >= 0).map((p) => textWidth(p.name, 'nt-pin')));
  const outW = Math.max(0, ...outs.map((p) => textWidth(p.name, 'nt-pin')));
  const ihm = style === 'ihmprop' || style === 'ihmcall';   // un nœud de l'IHM : son en-tête commence par un onglet
  const titleW = textWidth(title, 'nt-title') + (style === 'subvi' || ihm ? 36 : style === 'member' ? 32 : style === 'macrocall' ? 46 : nature ? 40 : 18);
  // La légende (0.30), dans une bande sous le titre comme le format d'un « Formater » : la commande
  // d'un bloc d'instrument. Les broches descendent d'autant.
  const shownCaption = caption ? truncate(caption.split('\n')[0], 'nt-format', 300) : '';
  const top = shownCaption ? FORMAT_TOP : 20;
  const methodW = style === 'ihmcall' ? textWidth(aim.method, 'nt-call') + 28 : 0;
  const w = Math.max(ihm ? 60 : 80, ceil10(Math.max(titleW, methodW, inW + outW + (ihm && !(inW && outW) ? 22 : 36), shownCaption ? textWidth(shownCaption, 'nt-format') + 24 : 0)));
  ins.forEach((p) => {
    p.x = 0;
    p.y = top + 10 + p.row * 20;
  });
  outs.forEach((p) => {
    p.x = w;
    p.y = top + 10 + p.row * 20;
  });
  if (style === 'macrocall') {
    // Le chevron du titre ouvre la liste des macros-fonctions, comme celui d'une valeur de macro.
    return { kind: 'macrocall', title, full: String(props.name ?? '').trim(), w, h: 20 + rows * 20, inputs: ins, outputs: outs, missing, resizable, pickX: w - 12 };
  }
  if (ihm) {
    return { kind: style, title, name: aim.name, sign: aim.sign, type: aim.type, method: aim.method, w, h: 20 + rows * 20, inputs: ins, outputs: outs, missing, resizable };
  }
  return {
    kind: style === 'subvi' || style === 'member' ? style : 'block', title, w, h: top + rows * 20, inputs: ins, outputs: outs, missing, resizable,
    caption: shownCaption, fullCaption: caption, nature,
  };
}

// ---------------------------------------------------------------------------------------------
// Tracé des fils
// ---------------------------------------------------------------------------------------------
//
// Un fil va de la sortie (x1, y1) à l'entrée (x2, y2) par des segments horizontaux et verticaux en
// alternance : il quitte sa source et atteint sa destination à l'horizontale. Son tracé tient en
// une liste de « cotes » : l'abscisse du premier segment vertical, l'ordonnée du segment horizontal
// qui le suit, l'abscisse du vertical suivant, et ainsi de suite. Une cote suffit au tracé courant
// (horizontal, vertical, horizontal), trois à un fil qui revient en arrière, aucune à un fil droit.
//
// Le segment s (0 pour celui qui part de la source) est horizontal quand s est pair. Un segment
// vertical s est à l'abscisse cotes[s - 1] ; un segment horizontal intérieur, à l'ordonnée
// cotes[s - 1] ; les deux segments des extrémités sont à la hauteur de leur broche.

const ROUTE_MIN = 6;       // un fil s'éloigne au moins d'autant de sa broche avant de tourner
const ROUTE_STUB = 10;     // longueur du bout laissé contre la broche quand on en écarte un segment
export const ROUTE_MAX = 31;   // nombre de cotes qu'un tracé peut porter (comme le cœur : kMaxRoute)

// Cotes du tracé qu'un fil prend seul.
export function autoRoute(x1, y1, x2, y2) {
  if (x2 > x1 && y1 === y2) return [];
  // Le tronçon vertical se cale sur la grille quand la place le permet (bornes très proches : au milieu).
  if (x2 - x1 >= 8) return [x2 - x1 >= 20 ? Math.round((x1 + x2) / 20) * 10 : (x1 + x2) / 2];
  // La cible est à gauche de la source : le fil contourne par le milieu, ou par le dessous.
  const my = Math.abs(y2 - y1) >= 60 ? Math.round((y1 + y2) / 20) * 10 : Math.max(y1, y2) + 40;
  return [x1 + 15, my, x2 - 15];
}

// Sommets d'un tracé, de la source à la destination.
export function routePoints(a, cotes) {
  const pts = [[a.x1, a.y1]];
  let y = a.y1;
  for (let k = 0; k < cotes.length; k += 2) {
    const next = k + 1 < cotes.length ? cotes[k + 1] : a.y2;
    pts.push([cotes[k], y], [cotes[k], next]);
    y = next;
  }
  pts.push([a.x2, a.y2]);
  return pts;
}

const linePath = (pts) => (pts.length === 2 && pts[0][1] === pts[1][1] ? `M${pts[0][0]} ${pts[0][1]}H${pts[1][0]}` : roundedPath(pts, 5));

// Fil orthogonal à coins arrondis, de la sortie (x1, y1) vers l'entrée (x2, y2), tel qu'il se trace seul.
export function wirePath(x1, y1, x2, y2) {
  return linePath(routePoints({ x1, y1, x2, y2 }, autoRoute(x1, y1, x2, y2)));
}

// Un tracé choisi à la main s'enregistre avec le fil, ses cotes comptées depuis les broches : il suit
// ainsi les blocs que l'on déplace, sans que rien n'ait à le recalculer. La première moitié des cotes
// se compte depuis la source, le reste depuis la destination ; ce qui est près d'une broche la suit.
const anchored = (a, n) => (k) => {
  const fromSource = k <= (n - 1) / 2;
  return k % 2 ? (fromSource ? a.y1 : a.y2) : (fromSource ? a.x1 : a.x2);
};

export function encodeRoute(a, cotes) {
  const origin = anchored(a, cotes.length);
  return cotes.map((c, k) => Math.round(c - origin(k)));
}

// Cotes d'un tracé enregistré, pour les broches telles qu'elles sont placées ; null s'il ne peut pas
// s'appliquer (il n'a pas la forme attendue, ou sa seule cote ne tient plus entre les deux broches) :
// le fil se trace alors seul.
export function decodeRoute(a, route) {
  const n = Array.isArray(route) ? route.length : 0;
  if (n < 1 || n % 2 === 0 || n > ROUTE_MAX || !route.every(Number.isFinite)) return null;
  const origin = anchored(a, n);
  const cotes = route.map((v, k) => origin(k) + v);
  if (n === 1 && a.x2 - a.x1 < 2 * ROUTE_MIN) return null;
  // Le fil part vers la droite et arrive par la gauche, où que les blocs aient été déplacés depuis.
  cotes[0] = Math.max(cotes[0], a.x1 + ROUTE_MIN);
  cotes[n - 1] = Math.min(cotes[n - 1], a.x2 - ROUTE_MIN);
  if (n === 1) cotes[0] = Math.max(cotes[0], a.x1 + ROUTE_MIN);
  return cotes;
}

// Tracé après le déplacement du segment s jusqu'à la cote v (une abscisse pour un segment vertical,
// une ordonnée pour un segment horizontal). Un segment qui touche une broche ne peut pas la quitter :
// un petit bout reste contre elle, et le tracé gagne deux coudes.
export function moveSegment(a, cotes, s, v) {
  const n = cotes.length;
  if (s > 0 && s <= n) {
    const out = cotes.slice();
    out[s - 1] = v;
    return clampRoute(a, out);
  }
  if (n + 2 > ROUTE_MAX) return cotes.slice();
  if (n === 0) return [a.x1 + ROUTE_STUB, v, a.x2 - ROUTE_STUB];
  return s === 0 ? [a.x1 + ROUTE_STUB, v, ...cotes] : [...cotes, v, a.x2 - ROUTE_STUB];
}

function clampRoute(a, cotes) {
  const n = cotes.length;
  if (!n) return cotes;
  cotes[0] = Math.max(cotes[0], a.x1 + ROUTE_MIN);
  cotes[n - 1] = Math.min(cotes[n - 1], a.x2 - ROUTE_MIN);
  if (n === 1) cotes[0] = Math.max(cotes[0], Math.min(a.x1 + ROUTE_MIN, a.x2 - ROUTE_MIN));
  return cotes;
}

// Retire d'un tracé les segments de longueur nulle : deux segments parallèles ramenés bout à bout
// n'en font plus qu'un, et le tracé perd deux coudes.
export function simplifyRoute(a, cotes) {
  const c = cotes.slice();
  const same = (u, v) => Math.abs(u - v) < 0.5;
  for (let changed = true; changed;) {
    changed = false;
    const n = c.length;
    for (let k = 0; k < n && !changed; k++) {
      if (k % 2) {
        // Segment horizontal entre deux verticaux de même abscisse.
        if (same(c[k - 1], c[k + 1])) {
          c.splice(k, 2);
          changed = true;
        }
      } else if (same(k ? c[k - 1] : a.y1, k + 1 < n ? c[k + 1] : a.y2)) {
        // Segment vertical entre deux horizontaux de même ordonnée.
        if (k + 1 < n) c.splice(k, 2);
        else if (k > 0) c.splice(k - 1, 2);
        else c.splice(0, 1);
        changed = true;
      }
    }
  }
  return c;
}

// ---------------------------------------------------------------------------------------------
// Fil tiré au clic, et ses points d'ancrage
// ---------------------------------------------------------------------------------------------
//
// Un fil se tire depuis une de ses broches, ou depuis un point d'un autre fil, et passe par les
// points que l'on clique en chemin. Chacun est rejoint par un coude : d'abord dans la direction où
// va le fil, puis à angle droit ; le fil repart de là à angle droit de son arrivée, si bien qu'il
// tourne à chaque point d'ancrage. Depuis une broche, il part à l'horizontale ; depuis un fil,
// perpendiculairement à lui.
//
// Les points se calculent dans le sens où l'on tire le fil ; un fil tiré depuis une entrée est
// retourné avant d'être enregistré, ses cotes allant toujours de la source à la destination.

// Prolonge le tracé (pts, dans le sens où on le tire) jusqu'au point (x, y). dir : direction du
// segment suivant ('h' ou 'v') ; rend celle qui suivra.
export function legTo(pts, dir, x, y) {
  const [px, py] = pts[pts.length - 1];
  if (x === px && y === py) return dir;
  if (dir === 'h') {
    if (x !== px) pts.push([x, py]);
    if (y !== py) pts.push([x, y]);
    return y !== py ? 'h' : 'v';
  }
  if (y !== py) pts.push([px, y]);
  if (x !== px) pts.push([x, y]);
  return x !== px ? 'v' : 'h';
}

// Dernier coude, jusqu'au bout où le fil aboutit : end = { x, y, dir, from }. dir est la direction du
// segment qui y arrive ; from, pour une broche, le côté par lequel on l'aborde ('left' pour une
// entrée, que le fil atteint par la gauche ; 'right' pour une sortie, quand on tire depuis une entrée).
export function finishTo(pts, dir, end) {
  const [px, py] = pts[pts.length - 1];
  const between = (a, b) => (Math.abs(b - a) >= 20 ? Math.round((a + b) / 20) * 10 : (a + b) / 2);
  if (end.dir === 'h') {
    if (dir === 'v') {
      if (py !== end.y) pts.push([px, end.y]);
    } else if (py !== end.y) {
      // Un tronçon vertical entre les deux, assez loin de la broche pour l'aborder du bon côté.
      let xm = between(px, end.x);
      if (end.from === 'left') xm = Math.min(xm, end.x - 10);
      if (end.from === 'right') xm = Math.max(xm, end.x + 10);
      pts.push([xm, py], [xm, end.y]);
    }
  } else if (dir === 'h') {
    if (px !== end.x) pts.push([end.x, py]);
  } else if (px !== end.x) {
    const ym = between(py, end.y);
    pts.push([px, ym], [end.x, ym]);
  }
  pts.push([end.x, end.y]);
  return pts;
}

// Cotes d'un tracé donné par ses sommets, de la source (a.x1, a.y1) à la destination (a.x2, a.y2) :
// les segments de longueur nulle disparaissent, ceux qui se prolongent n'en font qu'un, et le tracé
// commence et finit à l'horizontale. null s'il faudrait plus de cotes qu'un fil n'en porte.
export function pointsToCotes(a, pts) {
  const segs = [];
  for (let i = 0; i + 1 < pts.length; i++) {
    const [x1, y1] = pts[i];
    const [x2, y2] = pts[i + 1];
    if (x1 === x2 && y1 === y2) continue;
    const dir = y1 === y2 ? 'h' : 'v';
    if (segs.length && segs[segs.length - 1].dir === dir) continue;   // il se prolonge
    segs.push({ dir, level: dir === 'h' ? y1 : x1 });
  }
  if (!segs.length || segs[0].dir !== 'h') segs.unshift({ dir: 'h', level: a.y1 });
  if (segs[segs.length - 1].dir !== 'h') segs.push({ dir: 'h', level: a.y2 });
  const cotes = simplifyRoute(a, clampRoute(a, segs.slice(1, -1).map((sg) => sg.level)));
  return cotes.length > ROUTE_MAX ? null : cotes;
}

// Point d'un tracé (ses sommets) le plus proche de (x, y), sur la grille de 5 le long de son segment :
// { x, y, seg, dir } — dir est la direction du segment. null pour un tracé vide.
export function nearestOnPath(pts, x, y) {
  let best = null;
  for (let k = 0; k + 1 < pts.length; k++) {
    const [x1, y1] = pts[k];
    const [x2, y2] = pts[k + 1];
    if (x1 === x2 && y1 === y2) continue;
    const horizontal = y1 === y2;
    const lo = horizontal ? Math.min(x1, x2) : Math.min(y1, y2);
    const hi = horizontal ? Math.max(x1, x2) : Math.max(y1, y2);
    const along = Math.min(hi, Math.max(lo, Math.round((horizontal ? x : y) / 5) * 5));
    const px = horizontal ? along : x1;
    const py = horizontal ? y1 : along;
    const dist = Math.hypot(px - x, py - y);
    if (!best || dist < best.dist) best = { x: px, y: py, seg: k, dir: horizontal ? 'h' : 'v', dist };
  }
  return best;
}

// Tracé SVG d'une suite de sommets, coins arrondis comme ceux des fils.
export function polylinePath(pts) {
  return linePath(pts);
}

// Points où un fil se sépare en deux, à distinguer d'un simple croisement. Les fils d'une même
// sortie partent ensemble puis divergent : il y a dérivation en tout coude d'un tracé d'où le
// faisceau repart dans trois directions au moins. Les deux bouts d'un fil sont des broches, pas des
// coudes : un fil qui longe la broche où un autre s'arrête ne s'y sépare de rien.
// lines : [{ net, pts }].
function junctionsOf(lines) {
  const nets = new Map();
  for (const l of lines) {
    if (!nets.has(l.net)) nets.set(l.net, []);
    nets.get(l.net).push(l.pts);
  }
  const out = [];
  for (const [net, list] of nets) {
    if (list.length < 2) continue;
    const segs = [];
    for (const pts of list) {
      for (let i = 0; i + 1 < pts.length; i++) {
        const [x1, y1] = pts[i];
        const [x2, y2] = pts[i + 1];
        if (x1 !== x2 || y1 !== y2) segs.push([Math.min(x1, x2), Math.min(y1, y2), Math.max(x1, x2), Math.max(y1, y2)]);
      }
    }
    const seen = new Set();
    for (const pts of list) {
      for (const [px, py] of pts.slice(1, -1)) {
        const key = px + ',' + py;
        if (seen.has(key)) continue;
        seen.add(key);
        let left = 0;
        let right = 0;
        let up = 0;
        let down = 0;
        for (const [x1, y1, x2, y2] of segs) {
          if (y1 === y2 && py === y1) {
            if (px > x1 && px <= x2) left = 1;
            if (px >= x1 && px < x2) right = 1;
          } else if (x1 === x2 && px === x1) {
            if (py > y1 && py <= y2) up = 1;
            if (py >= y1 && py < y2) down = 1;
          }
        }
        if (left + right + up + down >= 3) out.push({ net, x: px, y: py });
      }
    }
  }
  return out;
}

// Trace tous les fils d'un diagramme. Les fils issus d'une même sortie partagent leur tronçon
// vertical (ils forment une dérivation) ; ceux de sorties différentes reçoivent des couloirs
// voisins, ordonnés de façon à limiter les croisements, pour ne jamais se superposer. Un fil dont
// le tracé a été choisi à la main (route) le garde, et ne prend part à aucun couloir.
// wires : [{ id, net, x1, y1, x2, y2, route }] où net identifie la sortie d'origine.
// Renvoie { paths: Map(id -> tracé SVG), lines: Map(id -> { cotes, pts, manual }), junctions:
// [{ net, x, y }] }.
export function routeWires(wires) {
  const cotes = new Map();
  const manual = new Set();
  const groups = new Map();   // abscisse du tronçon vertical -> Map(net -> description)
  for (const w of wires) {
    const chosen = w.route ? decodeRoute(w, w.route) : null;
    if (chosen) {
      cotes.set(w.id, chosen);
      manual.add(w.id);
      continue;
    }
    if (w.x2 - w.x1 < 20 || w.y1 === w.y2) {
      cotes.set(w.id, autoRoute(w.x1, w.y1, w.x2, w.y2));
      continue;
    }
    const mx = Math.round((w.x1 + w.x2) / 20) * 10;
    if (!groups.has(mx)) groups.set(mx, new Map());
    const nets = groups.get(mx);
    if (!nets.has(w.net)) nets.set(w.net, { srcY: w.y1, lo: w.y1, hi: w.y1, targets: [], wires: [], left: -Infinity, right: Infinity });
    const net = nets.get(w.net);
    net.lo = Math.min(net.lo, w.y2);
    net.hi = Math.max(net.hi, w.y2);
    net.left = Math.max(net.left, w.x1);
    net.right = Math.min(net.right, w.x2);
    net.targets.push(w.y2);
    net.wires.push(w);
  }

  // Croisements produits si le tronçon de « l » est à gauche de celui de « r ».
  const crossings = (l, r) => (r.srcY > l.lo && r.srcY < l.hi ? 1 : 0) + l.targets.filter((y) => y > r.lo && y < r.hi).length;

  for (const [mx, nets] of groups) {
    const order = [];
    for (const net of [...nets.values()].sort((a, b) => b.srcY - a.srcY)) {
      let at = order.length;
      while (at > 0 && crossings(net, order[at - 1]) < crossings(order[at - 1], net)) at--;
      order.splice(at, 0, net);
    }
    const room = Math.min(...order.map((n) => n.right)) - Math.max(...order.map((n) => n.left)) - 20;
    const spacing = order.length > 1 ? Math.max(4, Math.min(10, room / (order.length - 1))) : 0;
    order.forEach((net, i) => {
      const x = Math.min(net.right - 10, Math.max(net.left + 10, mx + (i - (order.length - 1) / 2) * spacing));
      for (const w of net.wires) cotes.set(w.id, [x]);
    });
  }

  const paths = new Map();
  const lines = new Map();
  for (const w of wires) {
    const pts = routePoints(w, cotes.get(w.id));
    lines.set(w.id, { cotes: cotes.get(w.id), pts, manual: manual.has(w.id) });
    paths.set(w.id, linePath(pts));
  }
  return { paths, lines, junctions: junctionsOf(wires.map((w) => ({ net: w.net, pts: lines.get(w.id).pts }))) };
}

function roundedPath(pts, radius) {
  let d = `M${pts[0][0]} ${pts[0][1]}`;
  for (let i = 1; i < pts.length - 1; i++) {
    const [px, py] = pts[i - 1];
    const [cx, cy] = pts[i];
    const [nx, ny] = pts[i + 1];
    const d1 = Math.hypot(cx - px, cy - py);
    const d2 = Math.hypot(nx - cx, ny - cy);
    const r = Math.min(radius, d1 / 2, d2 / 2);
    if (r < 0.5) {
      d += `L${cx} ${cy}`;
      continue;
    }
    const ax = cx - ((cx - px) / d1) * r;
    const ay = cy - ((cy - py) / d1) * r;
    const bx = cx + ((nx - cx) / d2) * r;
    const by = cy + ((ny - cy) / d2) * r;
    d += `L${ax} ${ay}Q${cx} ${cy} ${bx} ${by}`;
  }
  const last = pts[pts.length - 1];
  return d + `L${last[0]} ${last[1]}`;
}
