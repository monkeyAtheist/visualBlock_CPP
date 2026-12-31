// diagram.js — la feuille du diagramme : dessin SVG des nœuds, des structures et des fils, et
// toutes les interactions (sélection, déplacement, câblage, zoom, menus, édition sur place).
//
// Deux repères coexistent. Les coordonnées d'un nœud sont relatives au cadre qui le contient (le
// diagramme du VI, ou le cadre d'une structure) ; le pointeur, la sélection au lasso et les éléments
// provisoires (fil en cours, fantôme) sont en coordonnées de la feuille. this.pos donne la position
// sur la feuille de chaque nœud dessiné.

import { h, s, clamp, snap, clone, SCOPE_GLYPHS } from './util.js';
import { heldIn } from './held.js';
import {
  S, emit, proj, projectInfo, openVi, openGlobals, openMacros, openViMacros, createViWith, runCheck, reportError, Refusal, saveSettings, gatesOn,
  typeNatures, projectTypes, memberKey, overloadSig, viOverloads, viShown, memberShown, shownText, viCalls,
} from './store.js';
import {
  describeNode, wirePath, routeWires, encodeRoute, moveSegment, simplifyRoute, legTo, finishTo, pointsToCotes, nearestOnPath, polylinePath,
  ARG_NODES, CALL_NODES, GATES, gateOutline,
} from './geometry.js';
import { FORMAT_NODES, formatDef } from './formats.js';
import {
  typeLabel, typeClass, isConcrete, splitType, rankOf, makeType, defaultValue, valueText, parseValue, isEditable, isMultiline, isReference,
  formatValue, lineRank, withBase, isCluster, isEnum, enumValues, enumName, isIntBase, isFloatBase, convertValue, isObject, isImage, isSound,
  isDict, isWritableDict,
} from './types.js';
import {
  STRUCT, STRUCT_MIN_W, FRAME_MIN_W, MAX_FRAMES, isStructure, isLoop, isFlat, shownFrame, visibleFrames, frameStart, frameAt, frameLabel,
  frameWord, caseKind, caseEnum, caseValuesText, parseCaseValues, disableState, continuesWhileTrue, borderSlots, passageSpan, cornerReserve, minHeight, isParallel,
  specializeText, parseSpecializeTypes, eventKey, eventTag, eventsText, isGesture, GESTURES, WINDOW_EVENTS,
} from './structures.js';
import { showMenu, showVariablePicker, showValuePicker, closeMenu, askText, askConfirm, askForm, toast, nameError } from './dialogs.js';
import { expectedAt, constantChoices, fitsType } from './choices.js';
import { pathAt, sourcePath, variablePath } from './paths.js';
import { pickPath, browseLabel, BROWSE_TIPS } from './pathpick.js';
import { field, textInput, typeFields } from './fields.js';
import { isCode, codePins, allCodePins, starterCode, pinNameError, freePinName, CODE_HEAD, CODE_LINE, CODE_PAD } from './code.js';
import { showPose, rememberPosed } from './pose.js';
import { plotStyles } from './plot.js';
import { PLOTS } from './elements.js';
import { bornWith } from './elementfields.js';
import { catalog } from './catalog.js';
import {
  repeatOf, inputRange, subviDef, REPEAT_PROP, memberDef, classOf, itemRange, resizeItems, blockInputs, blockOutputs, hasItems, itemsClass, isBundle, overlaps,
  bundleDef, clusterOf, representedType, fieldsTypeOf, classTypeOf, classDef, isClassNode, objPropChoices, objPropItem, objPropText, objPropAllItems, resizeObjItems,
  classMethods, classField, classFields, reachable, fieldAccess, fieldPaths, fnOf, constructorsOf,
} from './blocks.js';
import { macroCallDef, findMacro, visibleMacros, signatureOf } from './macrolist.js';
import { attachEditor, renderProblems } from './editor.js';
import { coloredLines } from './cpp.js';
import { SCOPES, isInputScope } from './doc.js';
import { planExtraction, buildSubVi, applyExtraction, orderChanges } from './extract.js';
import { AIM_SORTS, IHM_SIGNS, isIhmProp, ihmPropDef, ihmChoices, ihmItemsClass, ihmItemRange, ihmPropsFor, ihmTargets, ihmTarget, eventTargets } from './ihmprops.js';
import { CALL_SORTS, isIhmCall, ihmCallDef, ihmCallFor, ihmMethods, callTargets } from './ihmcalls.js';
import { nodeItems, wireItems } from './debugsheet.js';
import { natureLogo } from './dialogbox.js';
import { isPopup, previewPopup, wireInto } from './popups.js';

// Le bloc qui crée une référence (0.33), proposé sur une broche qui en attend une.
const OBTAIN_BLOCKS = {
  queue: { block: 'sync.queue_obtain', label: 'Obtenir une file d\'attente' },
  notifier: { block: 'sync.notifier_obtain', label: 'Obtenir un notificateur' },
  mutex: { block: 'sync.mutex_obtain', label: 'Obtenir un verrou' },
  semaphore: { block: 'sync.semaphore_obtain', label: 'Obtenir un sémaphore' },
  barrier: { block: 'sync.barrier_obtain', label: 'Obtenir une barrière' },
  rwlock: { block: 'sync.rwlock_obtain', label: 'Obtenir un verrou lecteurs-écrivain' },
  counter: { block: 'sync.counter_obtain', label: 'Obtenir un compteur' },
  stop_token: { block: 'sync.stop_obtain', label: 'Obtenir un jeton d\'arrêt' },
  // Les références de la famille Liaisons (0.35) : plusieurs blocs en ouvrent une.
  link: { block: 'link.serial_open', label: 'Ouvrir un port série', more: ['link.tcp_connect', 'link.pipe_open', 'link.process_start', 'ssh.open'] },
  listener: { block: 'link.tcp_listen', label: 'Écouter un port (TCP)', more: ['link.pipe_listen'] },
  udp: { block: 'link.udp_open', label: 'Ouvrir un socket UDP' },
  ssh: { block: 'ssh.connection', label: 'Connexion SSH' },   // 0.37
  // Celles de la famille Web (0.36).
  web_session: { block: 'web.session', label: 'Session web' },
  web_server: { block: 'web.serve', label: 'Servir (HTTP)' },
  // pin : la sortie à câbler, quand ce n'est pas la première (« Attendre une requête » rend d'abord le serveur).
  web_request: { block: 'web.wait_request', label: 'Attendre une requête', pin: 'request' },
  // Celle de la famille Système (0.48) : une fenêtre se trouve, ou s'attend.
  window: { block: 'system.window_find', label: 'Trouver une fenêtre', more: ['system.window_wait', 'system.window_active'] },
  // Celle de la famille Image (0.50) : une image se lit, se crée ou se capture.
  image: { block: 'image.read', label: 'Lire une image', more: ['image.new', 'image.capture_screen'] },
  // Celles de la famille Vidéo (0.51) : une caméra s'ouvre ; une vidéo se crée, ou s'ouvre pour la lire.
  camera: { block: 'video.camera_open', label: 'Ouvrir une caméra' },
  video: { block: 'video.create', label: 'Créer une vidéo', more: ['video.open'] },
  // Celle de la famille Son (0.52) : un son se lit, se génère ou s'enregistre.
  sound: { block: 'sound.read', label: 'Lire un son', more: ['sound.generate', 'sound.record'] },
  // Celle de la famille Bluetooth (0.58) : un appareil BLE se connecte.
  ble: { block: 'bt.connect', label: 'Connecter un appareil BLE' },
};

// Une structure, pour la nommer dans une phrase : « le tunnel d'entrée de la boucle For » (fiche d'un fil, 0.20).
const STRUCT_OF = {
  while: 'la boucle While', for: 'la boucle For', timed: 'la boucle cadencée', case: 'la condition', sequence: 'la séquence',
  disable: 'la désactivation', try: 'la gestion d\'erreur', task: 'la tâche', exclusive: 'la section exclusive', specialize: 'la spécialisation',
  event: 'la structure d\'événements',
};

const ROOT = { owner: null, frame: 0 };
const ceil10 = (v) => Math.ceil(v / 10) * 10;
const MAX_ANCHORS = 12;     // points d'ancrage d'un fil : son tracé doit tenir dans les cotes d'un fil
const sameEnd = (a, b) => !!a && !!b && a.node === b.node && a.pin === b.pin && (a.side || 'outer') === (b.side || 'outer') && a.dir === b.dir;

// Retirer une structure sans son contenu : le libellé dit ce qui reste sur la feuille.
const UNWRAP = {
  while: 'Retirer la boucle, garder son contenu',
  for: 'Retirer la boucle, garder son contenu',
  timed: 'Retirer la boucle, garder son contenu',
  sequence: 'Retirer la séquence, garder son contenu',
  case: 'Retirer la condition, garder ce cas',
  disable: 'Retirer la désactivation, garder ce cadre',
  try: 'Retirer la gestion d\'erreur, garder ce cadre',
  task: 'Retirer la tâche, garder son contenu',
  exclusive: 'Retirer la section exclusive, garder son contenu',
  specialize: 'Retirer la spécialisation, garder ce cadre',
  event: 'Retirer la structure d\'événements, garder ce cadre',
};


// Une structure qui grandit n'écarte que ce qu'elle viendrait recouvrir (0.23). Un bloc sur son chemin
// glisse juste assez pour garder un pas de grille d'écart (ou l'écart plus petit qu'il avait déjà), et
// pousse de même ce qui se trouve sur son propre chemin ; tout le reste demeure. Jusqu'à la 0.22, tout ce
// qui se trouvait à droite ou au-dessous s'écartait d'autant, même au loin.
const PUSH_GAP = 10;

// Ce dont doit glisser le bloc it, du côté side de la boîte from devenue to, pour ne pas être recouvert :
// 0 s'il n'est pas au-delà de ce côté, ou pas sur le chemin (ni à la hauteur, ni dans la largeur de to).
function pushNeed(it, from, to, side) {
  const across = side === 'right' || side === 'left'
    ? it.y < to.y + to.h && it.y + it.h > to.y
    : it.x < to.x + to.w && it.x + it.w > to.x;
  if (!across) return 0;
  let room;
  let need;
  if (side === 'right') {
    room = it.x - (from.x + from.w);
    need = to.x + to.w - it.x;
  } else if (side === 'left') {
    room = from.x - (it.x + it.w);
    need = it.x + it.w - to.x;
  } else if (side === 'bottom') {
    room = it.y - (from.y + from.h);
    need = to.y + to.h - it.y;
  } else {
    room = from.y - (it.y + it.h);
    need = it.y + it.h - to.y;
  }
  if (room < 0) return 0;
  need += Math.min(PUSH_GAP, room);
  return need > 0 ? ceil10(need) : 0;
}

// items : les voisins relevés avant l'agrandissement ({ n, x, y, w, h }) ; from et to : la boîte de la
// structure avant et après. Un bloc en diagonale, que le coin viendrait toucher, glisse dans le sens qui le
// déplace le moins, et le garde tant que dure le geste (it.axis). Rend le déplacement de chaque bloc écarté.
function pushAside(items, from, to) {
  const moves = new Map();
  const put = (it, dx, dy) => {
    const cur = moves.get(it) || { dx: 0, dy: 0 };
    const next = {
      dx: Math.abs(dx) > Math.abs(cur.dx) ? dx : cur.dx,
      dy: Math.abs(dy) > Math.abs(cur.dy) ? dy : cur.dy,
    };
    if (next.dx === cur.dx && next.dy === cur.dy) return false;
    moves.set(it, next);
    return true;
  };
  for (const it of items) {
    const dx = pushNeed(it, from, to, 'right') || -pushNeed(it, from, to, 'left');
    const dy = pushNeed(it, from, to, 'bottom') || -pushNeed(it, from, to, 'top');
    if (!dx && !dy) {
      it.axis = null;
      continue;
    }
    if (!dx || !dy) it.axis = dx ? 'x' : 'y';
    else if (it.axis !== 'x' && it.axis !== 'y') it.axis = Math.abs(dx) <= Math.abs(dy) ? 'x' : 'y';
    put(it, it.axis === 'x' ? dx : 0, it.axis === 'y' ? dy : 0);
  }
  // De proche en proche : un bloc écarté pousse ce qui se trouve sur son propre chemin.
  let changed = moves.size > 0;
  for (let pass = 0; changed && pass <= items.length; pass++) {
    changed = false;
    for (const [p, m] of [...moves]) {
      const at = { x: p.x + m.dx, y: p.y + m.dy, w: p.w, h: p.h };
      for (const it of items) {
        if (it === p) continue;
        const dx = m.dx > 0 ? pushNeed(it, p, at, 'right') : m.dx < 0 ? -pushNeed(it, p, at, 'left') : 0;
        const dy = m.dy > 0 ? pushNeed(it, p, at, 'bottom') : m.dy < 0 ? -pushNeed(it, p, at, 'top') : 0;
        if ((dx || dy) && put(it, dx, dy)) changed = true;
      }
    }
  }
  return moves;
}
// Pose chaque voisin relevé à sa place d'origine, plus le déplacement que pushAside lui a donné.
function placeAside(items, moves) {
  for (const it of items) {
    const m = moves.get(it);
    it.n.x = it.x + (m ? m.dx : 0);
    it.n.y = it.y + (m ? m.dy : 0);
  }
}

// Les morceaux colorés d'une ligne de code, à la longueur de la ligne affichée (line), tabulations en
// quatre espaces, « … » au bout d'une ligne coupée.
function clipColored(parts, line) {
  const cut = line.endsWith('…') ? line.length - 1 : Infinity;
  const out = [];
  let n = 0;
  for (const p of parts) {
    if (n >= cut) break;
    let text = p.text.replace(/\t/g, '    ');
    if (n + text.length > cut) text = text.slice(0, cut - n);
    n += text.length;
    if (text) out.push({ text, cls: p.cls });
  }
  if (cut !== Infinity) out.push({ text: '…', cls: '' });
  return out.length ? out : [{ text: line, cls: '' }];
}

export class DiagramView {
  constructor(wrap) {
    this.wrap = wrap;
    this.svg = wrap.querySelector('svg');
    this.hint = wrap.querySelector('#empty-hint');
    this.cartouche = wrap.querySelector('#cartouche');
    this.updateChrome = this.updateChrome.bind(this);   // la même fonction à chaque fois, pour held.js
    this.doc = null;
    this.geo = new Map();      // id de nœud -> géométrie (nœuds dessinés)
    this.pos = new Map();      // id de nœud -> position sur la feuille (nœuds dessinés)
    this.lines = new Map();    // id de fil -> son tracé dessiné : { cotes, pts, manual, a, net, ox, oy, diagram }
    this.ctx = null;           // blocs et analyse du VI affiché, le temps d'un dessin
    this.marks = null;         // diagnostics rangés par nœud, broche et fil
    this.drag = null;
    this.wiring = null;        // fil câblé au clic : il suit la souris jusqu'au clic qui le termine
    this.swallowMenu = false;  // le clic droit qui vient d'abandonner un fil n'ouvre pas de menu
    this.dropTarget = null;    // structure qui recevra les blocs en cours de déplacement
    this.armed = null;         // bloc pris dans la palette, en attente d'un clic sur la feuille
    this.mouse = null;         // dernière position du pointeur, en coordonnées de la feuille
    this.spaceDown = false;
    this.lastClick = null;
    this.editor = null;
    this.raf = 0;
    this.showOrder = false;    // afficher le rang d'exécution de tous les nœuds
    this.order = new Map();    // id de nœud -> rang d'exécution à afficher
    // Le nom de ce que concerne un événement d'un cadre (frameLabel, eventsText) ; rien s'il n'existe plus.
    this.nameOf = (id, sort) => this.doc?.nameOf(id, sort) ?? null;

    this.pattern = s('pattern', { id: 'grid', x: -10, y: -10, width: 20, height: 20, patternUnits: 'userSpaceOnUse' },
      s('circle', { class: 'grid-dot', cx: 10, cy: 10, r: 0.9 }));
    this.gDiagram = s('g');
    this.gOver = s('g', { class: 'overlay' });
    this.viewport = s('g', {}, this.gDiagram, this.gOver);
    // Hachures du cadre qu'une structure de désactivation écarte.
    const hatch = s('pattern', { id: 'idle-hatch', width: 9, height: 9, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)' },
      s('line', { class: 'hatch-line', x1: 0, y1: 0, x2: 0, y2: 9 }));
    this.svg.append(s('defs', {}, this.pattern, hatch), s('rect', { class: 'sheet', width: '100%', height: '100%' }), this.viewport);

    this.bind();
  }

  // ------------------------------------------------------------------------------------------
  // Document et contexte
  // ------------------------------------------------------------------------------------------

  // Le même document annoncé de nouveau — une bibliothèque vient d'être enregistrée, un autre onglet fermé — se redessine, et
  // ce qu'on y fait continue : la valeur qu'on tape, le bloc qu'on tire, celui qu'on va poser.
  setDoc(doc) {
    if (doc && doc === this.doc) {
      this.render();
      return;
    }
    this.closeEditor(false);
    this.cancelDrag();
    this.disarm();
    this.dropTarget = null;
    this.doc = doc;
    if (doc?.converted) this.settleConverted();
    if (doc && !doc.view.fitted) {
      this.render();
      this.fit();
      doc.view.fitted = true;
    }
    this.render();
  }

  // VI d'un format antérieur, dont les commandes et indicateurs viennent d'être convertis en
  // variables. Une commande était une petite boîte, son libellé au-dessus ; une lecture porte son nom,
  // elle est plus large. Elle s'étend vers la gauche : sa broche, et les fils qui en partent, restent
  // où ils étaient.
  settleConverted() {
    const doc = this.doc;
    doc.converted = false;
    this.ctx = this.context();
    for (const { node } of doc.index().nodes.values()) {
      if (node.type !== 'var' || node.props.access === 'write') continue;
      const g = describeNode(node, this.ctx);
      node.x -= Math.max(0, g.w - (50 + 10 * lineRank(g.type)));
    }
  }

  context() {
    const doc = this.doc;
    const p = proj(doc.project);
    const vi = p.analysis?.vis?.[doc.name] || null;
    // Variable désignée par un accès, avec son type : celui qu'elle déclare, ou pour un type
    // automatique celui que l'analyse a déterminé.
    const variable = (id) => {
      const v = doc.resolve(id);
      if (!v) return null;
      const resolved = vi?.vars?.[id]?.type;
      const type = isConcrete(v.type) ? v.type : (resolved || 'unknown');
      return { id: v.id, name: v.name, type, declared: v.type, scope: v.scope, constant: !!v.const };
    };
    // debug : le mode Débogage est coché, ce qui décide du cadre d'une désactivation qui le suit.
    // gates : les blocs booléens se dessinent en portes logiques (réglage du workspace, 0.23, par défaut depuis la 0.28).
    const ctx = {
      blocks: p.blocks, analysis: p.analysis, vi, coerced: new Set(vi?.coerced || []), variable,
      types: projectTypes(doc.project),   // les types du projet (0.38) : les broches d'« Assembler » et de « Désassembler »
      members: projectInfo(doc.project)?.members || {},   // les membres des classes (0.41) : les broches de leurs nœuds
      here: { cls: doc.cls, member: doc.member, role: doc.role },   // le membre que l'on regarde : « Méthode parente » (0.44)
      debug: !!S.info?.settings?.debug, gates: gatesOn(),
    };
    // Appeler une macro (0.28) : la macro-fonction appelée, vue comme un bloc.
    ctx.macroCall = (node) => this.macroCallDefOf(node, doc);
    // Valeurs qu'attendent les entrées où une constante est câblée (choices.js).
    ctx.choices = (node, type) => constantChoices(doc, ctx, node, type);
    // Le chemin qu'attendent les entrées où une constante ou la lecture d'une variable est câblée (paths.js).
    ctx.paths = (node) => sourcePath(doc, ctx, node);
    // « Propriétés » d'un élément de l'IHM (format 47) : sa cible et ses lignes, vues comme un bloc (ihmprops.js) ; de même
    // « Méthode » (format 52, ihmcalls.js).
    ctx.ihm = (node) => (isIhmCall(node) ? ihmCallDef(node, doc) : ihmPropDef(node, doc));
    // Un fil arrive-t-il sur cette broche ? Ce qu'on a écrit d'une entrée dans la fiche du bloc ne compte alors plus.
    ctx.wired = (node, pin) => !!wireInto(doc, node, pin);
    // Le nom de ce qu'écoutent les cadres d'une structure d'événements (formats 46 et 51).
    ctx.nameOf = (id, sort) => doc.nameOf(id, sort);
    return ctx;
  }

  // Rang d'exécution à afficher sur les nœuds. Sans fil entre eux, les nœuds d'un cadre s'exécutent
  // de gauche à droite puis de haut en bas : c'est sans importance, sauf quand cet ordre décide de la
  // valeur d'une variable. Sont donc numérotés, dans chaque cadre, les nœuds qui touchent une même
  // variable dès lors que l'un d'eux y écrit : ses accès, les structures qui en contiennent, et pour
  // une globale les appels de sous-VI qui s'en servent. (Tous les nœuds, si showOrder est actif.)
  orderMarks() {
    const marks = new Map();
    const seq = this.ctx.vi?.sequence;
    if (!seq) return marks;
    const globalsOf = this.calleeGlobals();

    const visit = (diagram) => {
      const here = new Map();   // variable -> { nodes, write }
      const note = (id, nodeId, write) => {
        if (!here.has(id)) here.set(id, { nodes: new Set(), write: false });
        const e = here.get(id);
        e.nodes.add(nodeId);
        e.write = e.write || write;
      };
      for (const n of diagram.nodes) {
        if (this.showOrder && seq[n.id]) marks.set(n.id, seq[n.id]);
        if (n.type === 'var') note(n.props.var, n.id, n.props.access === 'write');
        else if (n.type === 'subvi') {
          for (const [id, write] of globalsOf(n.props.vi)) {
            if (!this.doc.variable(id)) note(id, n.id, write);
          }
        }
        for (const t of n.tunnels || []) {
          if (t.var) note(t.var, n.id, true);   // registre sur une variable (0.20) : la boucle la lit et l'écrit
        }
        // « Argument suivant » prend la valeur suivante, « Écrire l'argument suivant » la sortie suivante
        // (0.22) : à plusieurs, leur ordre dit laquelle chacun prend.
        if (n.type === 'argnext') note('\u0000argnext', n.id, true);
        if (n.type === 'argwrite') note('\u0000argwrite', n.id, true);
        for (const frame of n.frames || []) {
          for (const [id, e] of visit(frame)) note(id, n.id, e.write);
        }
      }
      for (const e of here.values()) {
        if (e.nodes.size < 2 || !e.write) continue;
        for (const id of e.nodes) {
          if (seq[id]) marks.set(id, seq[id]);
        }
      }
      return here;
    };
    visit(this.doc);
    return marks;
  }

  // Globales touchées par un VI, directement ou par ses sous-VI, d'après la dernière vérification :
  // rend une fonction nom -> Map(identifiant -> il y écrit).
  calleeGlobals() {
    const analysis = this.ctx.analysis;
    const touched = new Map();
    const globalsOf = (name) => {
      if (touched.has(name)) return touched.get(name);
      const out = new Map();
      touched.set(name, out);   // posé d'avance : une récursion s'arrête là
      const va = analysis?.vis?.[name];
      for (const [id, v] of Object.entries(va?.vars || {})) {
        if (v.scope === 'global' && v.reads + v.writes > 0) out.set(id, v.writes > 0);
      }
      for (const callee of va?.callees || []) {
        for (const [id, write] of globalsOf(callee)) out.set(id, out.get(id) || write);
      }
      return out;
    };
    return globalsOf;
  }

  // De quoi nommer un nœud dans un message.
  titleOf(node) {
    if (!node) return 'un bloc';
    if (node.type === 'var') return `${this.doc.resolve(node.props.var)?.name || 'variable'} (${node.props.access === 'write' ? 'écriture' : 'lecture'})`;
    if (node.type === 'subvi') return proj(this.doc.project).analysis?.vis?.[node.props.vi]?.fn || node.props.vi;
    if (isStructure(node)) return STRUCT[node.type].title;
    if (isCode(node)) return this.measure(node).title;
    const g = this.measure(node);
    if (g.kind === 'member') return g.title;
    if (g.kind === 'ihmprop' || g.kind === 'ihmcall') return g.name;   // « Propriétés de « jauge » » : son en-tête n'en écrit que l'ID (format 47)
    if (g.kind === 'macro') return g.full ? `macro ${g.full}` : 'valeur d\'une macro';   // 0.25
    if (g.kind === 'macrocall') return g.full ? `appel de ${g.full}` : 'appel d\'une macro';   // 0.28
    if (node.type === 'toenum') return g.title;   // « Vers État » (0.39)
    return g.kind === 'const' ? g.text : (this.blockDef(node)?.name || node.type);
  }

  // --- Fiche d'un fil (0.20) ---

  // Une borne de structure, en clair : « tunnel d'entrée de la boucle For ». side : 'inner' ou
  // 'outer' ; dir : 'out' si la borne fournit la valeur au fil, 'in' si elle la reçoit.
  terminalLabel(node, pin, side, dir) {
    const of = STRUCT_OF[node.type] || 'la structure';
    const t = node.tunnels?.find((x) => x.id === pin);
    if (!t) {
      const g = this.measure(node);
      const list = side === 'inner' ? (dir === 'out' ? g.innerOut : g.innerIn) : (dir === 'out' ? g.outputs : g.inputs);
      const p = (list || []).find((x) => x.id === pin);
      return `${(p?.name || pin).split(' :')[0]} de ${of}`;
    }
    const indexed = t.mode === 'index' ? ' indexé' : '';
    if (t.kind === 'in') return `tunnel d'entrée${indexed} de ${of}`;
    if (t.kind === 'out') return `tunnel de sortie${indexed} de ${of}`;
    if (t.kind === 'pass') return `passage de ${of}`;
    const reg = t.var ? `registre sur « ${this.doc.resolve(t.var)?.name || '?'} » de ${of}` : `registre à décalage de ${of}`;
    if (side === 'outer') return dir === 'in' ? `valeur initiale du ${reg}` : `${reg}, après la boucle`;
    if (dir === 'out') return `${reg}, ${t.var ? 'valeur au début du tour' : 'valeur du tour précédent'}`;
    return `${reg}, ${t.var ? 'valeur écrite à la fin du tour' : 'valeur pour le tour suivant'}`;
  }

  // Une extrémité de fil, en clair : le bloc et sa broche, ou la borne de la structure. owner : la
  // structure dont le fil est dans un cadre (sa face intérieure s'y désigne par son identifiant).
  endLabel(end, dir, owner) {
    if (owner && end[0] === owner.id) return this.terminalLabel(owner, end[1], 'inner', dir);
    const node = this.doc.node(end[0]);
    if (!node) return 'un bloc disparu';
    if (isStructure(node)) return this.terminalLabel(node, end[1], 'outer', dir);
    if (node.type === 'var') return `${dir === 'out' ? 'lecture' : 'écriture'} de « ${this.doc.resolve(node.props.var)?.name || '?'} »`;
    const g = this.measure(node);
    if (g.kind === 'const') return `constante ${g.text}`;
    if (g.kind === 'macro') return `macro ${g.full || '?'}`;
    const p = ((dir === 'out' ? g.outputs : g.inputs) || []).find((x) => x.id === end[1]);
    const title = this.titleOf(node);
    return p?.name ? `${title}, ${dir === 'out' ? 'sortie' : 'entrée'} « ${p.name} »` : title;
  }

  // Ce que porte un fil : ce qui produit sa valeur, en remontant les tunnels et les registres.
  dataLabel(end, owner, depth = 0) {
    if (depth > 12) return null;
    const doc = this.doc;
    const variable = (id) => `la variable « ${doc.resolve(id)?.name || '?'} »`;
    if (owner && end[0] === owner.id) {
      const t = owner.tunnels?.find((x) => x.id === end[1]);
      if (!t) {
        // Borne propre à la structure (i, N, temps écoulé…) : ce qu'elle donne, d'après sa bulle d'aide.
        const p = (this.measure(owner).innerOut || []).find((x) => x.id === end[1]);
        const about = (p?.name || '').split(' : ')[1];
        return about || this.terminalLabel(owner, end[1], 'inner', 'out');
      }
      if (t.var) return variable(t.var);
      if (t.kind === 'pass') {
        for (const frame of owner.frames) {
          const w = frame.wires.find((x) => x.to[0] === owner.id && x.to[1] === t.id);
          if (w) return this.dataLabel(w.from, owner, depth + 1);
        }
        return null;
      }
      const at = doc.entry(owner.id);
      const w = at.diagram.wires.find((x) => x.to[0] === owner.id && x.to[1] === t.id);
      const origin = w ? this.dataLabel(w.from, at.owner, depth + 1) : null;
      if (t.kind === 'shift') return origin ? `${origin}, reportée d'un tour à l'autre` : 'la valeur du registre à décalage';
      return origin && t.mode === 'index' ? `un élément de ${origin}` : origin;
    }
    const node = doc.node(end[0]);
    if (!node) return null;
    if (node.type === 'var') return variable(node.props.var);
    if (isStructure(node)) {
      const t = node.tunnels?.find((x) => x.id === end[1]);
      if (t?.var) return variable(t.var);
      for (const frame of node.frames) {
        const w = frame.wires.find((x) => x.to[0] === node.id && x.to[1] === end[1]);
        if (!w) continue;
        const inner = this.dataLabel(w.from, node, depth + 1);
        return inner && t?.mode === 'index' ? `les valeurs réunies de ${inner}` : inner;
      }
      return null;
    }
    const g = this.measure(node);
    if (g.kind === 'const') return `la constante ${g.text}`;
    if (g.kind === 'macro') return `la valeur de la macro ${g.full || '?'}`;
    const p = (g.outputs || []).find((x) => x.id === end[1]);
    return p?.name ? `« ${p.name} » (${this.titleOf(node)})` : this.titleOf(node);
  }

  // Fiche d'un fil : { type, data, from, to, coercedTo, others, key, broken }, ou null. key désigne sa
  // valeur dans le C++ généré (voir l'aperçu du code, « values »).
  wireInfo(id) {
    const doc = this.doc;
    const e = doc?.wireEntry(id);
    if (!e) return null;
    const { wire, owner, frame, diagram } = e;
    const a = this.localPin(wire.from, 'out', owner, frame);
    const b = this.localPin(wire.to, 'in', owner, frame);
    const inner = (end) => !!owner && end[0] === owner.id;
    const g = this.geo.get(wire.to[0]) || (doc.node(wire.to[0]) ? this.measure(doc.node(wire.to[0])) : null);
    const target = g ? this.pinList(g, { node: wire.to[0], pin: wire.to[1], dir: 'in', side: inner(wire.to) ? 'inner' : 'outer', frame })
      .find((q) => q.id === wire.to[1] && (q.frame === undefined || q.frame === frame)) : null;
    return {
      type: a?.type || 'unknown',
      data: this.dataLabel(wire.from, owner),
      from: this.endLabel(wire.from, 'out', owner),
      to: this.endLabel(wire.to, 'in', owner),
      coercedTo: target?.coerced ? target.type : null,
      others: diagram.wires.filter((w) => w.id !== wire.id && w.from[0] === wire.from[0] && w.from[1] === wire.from[1])
        .map((w) => this.endLabel(w.to, 'in', owner)),
      key: inner(wire.from) ? `${owner.id}:${wire.from[1]}` : `${wire.from[0]}.${wire.from[1]}`,
      broken: !!(a?.missing || b?.missing),
    };
  }

  diagnostics() {
    if (!this.doc) return [];
    return (proj(this.doc.project).analysis?.diagnostics || []).filter((d) => d.vi === this.doc.name);
  }

  toWorld(clientX, clientY) {
    const r = this.svg.getBoundingClientRect();
    const v = this.doc.view;
    return { x: (clientX - r.left - v.x) / v.k, y: (clientY - r.top - v.y) / v.k };
  }

  // Géométrie d'un nœud, dessiné ou non (le cas masqué d'une condition ne l'est pas).
  measure(node) {
    return this.geo.get(node.id) || describeNode(node, this.ctx || this.context());
  }

  // Cadre le plus profond qui contient un point de la feuille, avec la position de son origine.
  // exclude : structures à ignorer (celles que l'on déplace ne peuvent pas se recevoir elles-mêmes).
  scopeAt(x, y, exclude) {
    const doc = this.doc;
    let scope = ROOT;
    let ox = 0;
    let oy = 0;
    for (;;) {
      let hit = null;
      for (const n of doc.diagram(scope).nodes) {
        if (!isStructure(n) || exclude?.has(n.id)) continue;
        if (x > ox + n.x && x < ox + n.x + n.w && y > oy + n.y && y < oy + n.y + n.h) hit = n;
      }
      if (!hit) return { owner: scope.owner, frame: scope.frame, ox, oy };
      // Le cadre affiché, ou pour une séquence à plat la bande qui se trouve sous le point.
      scope = { owner: hit, frame: frameAt(hit, x - ox - hit.x) };
      ox += hit.x;
      oy += hit.y;
    }
  }

  // Cadre de la sélection courante (tous les nœuds sélectionnés sont dans le même), ou le VI.
  selectionScope() {
    const first = [...this.doc.sel.nodes][0];
    return (first && this.doc.scopeOf(first)) || ROOT;
  }

  // ------------------------------------------------------------------------------------------
  // Dessin
  // ------------------------------------------------------------------------------------------

  requestRender() {
    if (this.raf) return;
    this.raf = requestAnimationFrame(() => {
      this.raf = 0;
      this.render();
    });
  }

  render() {
    const doc = this.doc;
    this.checkWiring();
    this.gDiagram.replaceChildren();
    this.geo.clear();
    this.pos.clear();
    this.lines.clear();
    this.wrap.classList.toggle('no-doc', !doc);
    if (!doc) {
      this.gOver.replaceChildren();
      this.updateChrome();
      this.drawn?.();
      return;
    }

    this.ctx = this.context();
    const marks = { errors: new Map(), warnings: new Map(), wires: new Map(), pins: new Set(), hidden: new Map(), lines: new Map() };
    for (const d of this.diagnostics()) {
      if (d.wire) marks.wires.set(d.wire, d.message);
      if (!d.node) continue;
      if (d.line > 0) {
        // Ligne du texte d'un nœud de code : la plus grave des marques qu'elle reçoit.
        if (!marks.lines.has(d.node)) marks.lines.set(d.node, new Map());
        const lines = marks.lines.get(d.node);
        if (d.severity === 'error' || !lines.has(d.line)) lines.set(d.line, d.severity);
      }
      const map = d.severity === 'error' ? marks.errors : marks.warnings;
      if (!map.has(d.node)) map.set(d.node, []);
      map.get(d.node).push(d.message);
      if (d.severity !== 'error') continue;
      if (d.pin) marks.pins.add(d.node + '\n' + d.pin);
      // Erreur dans un cas masqué : la condition qui le contient la signale près de son sélecteur de cas.
      for (let e = doc.entry(d.node); e?.owner; e = doc.entry(e.owner.id)) {
        if (!visibleFrames(e.owner).includes(e.frame)) marks.hidden.set(e.owner.id, e.frame);
      }
    }
    this.marks = marks;
    this.order = this.orderMarks();

    this.gDiagram.append(this.renderScope(doc, null, 0, 0));
    this.applyView();
    this.renderOverlay();
    this.updateChrome();
    this.drawn?.();   // les repères du débogage (debugsheet.js)
  }

  // Le fil câblé au clic suppose le VI et la broche d'où il part : un autre VI affiché, ou une
  // annulation qui retire la broche, l'abandonnent.
  checkWiring() {
    const d = this.wiring;
    if (d && (d.doc !== this.doc || !this.doc?.node(d.from.node) || (d.branch && !this.doc.wireEntry(d.branch.wire)))) this.wiring = null;
  }

  // Dessine un diagramme : celui du VI, ou le cadre « frame » de la structure « owner ».
  // (ox, oy) : position de son origine sur la feuille.
  renderScope(diagram, owner, ox, oy, frame = 0) {
    const doc = this.doc;
    const gWires = s('g');
    const gNodes = s('g');
    for (const node of diagram.nodes) {
      this.geo.set(node.id, describeNode(node, this.ctx));
      this.pos.set(node.id, { x: ox + node.x, y: oy + node.y });
    }
    // Les structures d'abord : elles restent sous les blocs de leur diagramme.
    const ordered = [...diagram.nodes].sort((a, b) => Number(isStructure(b)) - Number(isStructure(a)));
    for (const node of ordered) gNodes.append(this.drawNode(node, this.geo.get(node.id), ox, oy));

    const hidden = this.liveWire()?.detached?.id ?? null;
    const routed = [];
    for (const wire of diagram.wires) {
      if (wire.id === hidden) continue;
      const a = this.localPin(wire.from, 'out', owner, frame);
      const b = this.localPin(wire.to, 'in', owner, frame);
      if (a && b) routed.push({ wire, a, b, id: wire.id, net: wire.from[0] + '.' + wire.from[1], x1: a.x, y1: a.y, x2: b.x, y2: b.y, route: wire.route });
    }
    const { paths, lines, junctions } = routeWires(routed);
    const netType = new Map();
    for (const r of routed) {
      netType.set(r.net, r.a.type);
      const line = lines.get(r.id);
      // Gardé pour le déplacement d'un segment : les cotes sont dans le repère du cadre, dont (ox, oy) est l'origine.
      this.lines.set(r.id, { ...line, a: { x1: r.x1, y1: r.y1, x2: r.x2, y2: r.y2 }, net: r.net, ox, oy, diagram });
      gWires.append(this.drawWire(r.wire, r.a, r.b, paths.get(r.id), doc.sel.wires.has(r.id), this.marks.wires.get(r.id), line.pts));
    }
    for (const j of junctions) {
      const type = netType.get(j.net);
      gWires.append(s('circle', { class: 'junction ' + typeClass(type), cx: j.x, cy: j.y, r: 3.2 + Math.min(lineRank(type), 2) }));
    }
    return s('g', {}, gWires, gNodes);
  }

  applyView() {
    if (!this.doc) return;
    const { x, y, k } = this.doc.view;
    const t = `translate(${x} ${y}) scale(${k})`;
    this.viewport.setAttribute('transform', t);
    this.pattern.setAttribute('patternTransform', t);
    this.svg.classList.toggle('far', k < 0.5);
  }

  drawNode(node, g, ox, oy) {
    const st = {
      selected: this.doc.sel.nodes.has(node.id),
      errors: this.marks.errors.get(node.id),
      warnings: this.marks.warnings.get(node.id),
    };
    if (g.kind === 'structure') return this.drawStructure(node, g, st, ox, oy);

    const cls = ['node', 'k-' + g.kind];
    if (g.type) cls.push(typeClass(g.type));
    if (st.selected) cls.push('selected');
    if (st.errors) cls.push('error');
    else if (st.warnings) cls.push('warning');
    if (g.missing) cls.push('missing');
    const el = s('g', { class: cls.join(' '), transform: `translate(${node.x} ${node.y})`, 'data-id': node.id });
    el.append(s('rect', { class: 'halo', x: -4, y: -4, width: g.w + 8, height: g.h + 8, rx: 4 }));

    switch (g.kind) {
      case 'var': {
        // Lecture : trait épais et fond teinté, comme une source. Écriture : trait fin, fond blanc.
        el.classList.add(g.sub, 's-' + g.scope);
        el.append(
          s('rect', { class: 'body', width: g.w, height: g.h, rx: 2 }),
          s('title', { text: `${g.full} : ${typeLabel(g.type)}, ${g.missing ? 'variable introuvable' : (g.constant ? 'constante du projet' : SCOPES[g.scope])} — ${g.sub === 'write' ? 'écriture' : 'lecture'}` }));
        // Portée : la flèche qui entre dans le VI, celle qui en sort, le globe d'une globale, ou le
        // signe égal cerclé d'une constante du projet.
        const glyph = SCOPE_GLYPHS[g.constant ? 'const' : g.scope];
        if (g.constant) el.classList.add('s-const');
        if (glyph) el.append(s('path', { class: 'scope-glyph', transform: 'translate(6 4.5)', d: glyph }));
        // Tableau : le nom entre crochets, doublés à partir de deux dimensions.
        for (let k = 0; k < g.rank; k++) {
          const a = g.nameX - 4 - 3 * k;
          const b = g.nameX + g.nameW + 4 + 3 * k;
          el.append(s('path', { class: 'brackets', d: `M${a + 2.5} 4.5h-2.5v11h2.5M${b - 2.5} 4.5h2.5v11h-2.5` }));
        }
        el.append(
          s('text', { class: 'nt-var', x: g.nameX, y: 14, text: g.name }),
          s('g', { class: 'var-pick', 'data-node': node.id },
            s('title', { text: 'Choisir une autre variable, ou changer son nom' }),
            s('rect', { class: 'hit', x: g.pickX - 7, y: 1, width: 14, height: g.h - 2 }),
            s('path', { d: `M${g.pickX - 3.5} 8l3.5 4l3.5 -4z` })));
        if (g.browse) el.append(this.browseGlyph(node, g));
        break;
      }
      case 'macro':
        // Valeur d'une macro (0.25) : comme une constante, le dièse devant son nom.
        el.append(
          s('rect', { class: 'body', width: g.w, height: g.h, rx: 2 }),
          s('text', { class: 'nt-hash', x: 7, y: 14, text: '#' }),
          s('text', { class: 'nt-macro', x: 18, y: 14, text: g.name }),
          s('title', { text: g.full ? `Valeur de la macro ${g.full}` : 'Valeur d\'une macro : choisissez-la' }),
          s('g', { class: 'var-pick macro-pick', 'data-node': node.id },
            s('title', { text: 'Choisir une autre macro' }),
            s('rect', { class: 'hit', x: g.pickX - 7, y: 1, width: 14, height: g.h - 2 }),
            s('path', { d: `M${g.pickX - 3.5} 8l3.5 4l3.5 -4z` })));
        break;
      case 'macrocall':
        // Appeler une macro (0.28) : un bloc, le dièse devant le nom de la macro ; le chevron du titre en
        // choisit une autre.
        el.append(
          s('rect', { class: 'body', width: g.w, height: g.h, rx: 2 }),
          s('path', { class: 'head', d: `M1 20V3a2 2 0 0 1 2-2H${g.w - 3}a2 2 0 0 1 2 2V20z` }),
          s('text', { class: 'nt-hash', x: 7, y: 14, text: '#' }),
          s('text', { class: 'nt-title nt-macro', x: 18, y: 14, text: g.title }),
          s('title', { text: g.full ? `Appel de la macro ${g.full}` : 'Appeler une macro : choisissez-la' }),
          s('g', { class: 'var-pick macro-pick', 'data-node': node.id },
            s('title', { text: 'Choisir une autre macro' }),
            s('rect', { class: 'hit', x: g.pickX - 7, y: 1, width: 14, height: 18 }),
            s('path', { d: `M${g.pickX - 3.5} 8l3.5 4l3.5 -4z` })));
        for (const p of g.inputs) el.append(s('text', { class: 'nt-pin', x: 9, y: p.y + 4, text: p.name }));
        for (const p of g.outputs) el.append(s('text', { class: 'nt-pin end', x: g.w - 9, y: p.y + 4, text: p.name }));
        break;
      case 'const':
        el.append(
          s('rect', { class: 'body', width: g.w, height: g.h, rx: 2 }),
          s('text', { class: 'nt-value', x: 7, y: 14, text: g.text }),
          s('title', { text: g.full }));
        if (g.pickX) {
          el.append(s('g', { class: 'var-pick value-pick', 'data-node': node.id },
            s('title', { text: g.enumeration ? 'Choisir une autre valeur de l\'énumération' : 'Choisir une des valeurs attendues' }),
            s('rect', { class: 'hit', x: g.pickX - 7, y: 1, width: 14, height: g.h - 2 }),
            s('path', { d: `M${g.pickX - 3.5} 8l3.5 4l3.5 -4z` })));
        }
        if (g.browse) el.append(this.browseGlyph(node, g));
        break;
      case 'operator':
        el.append(
          s('rect', { class: 'body', width: g.w, height: g.h, rx: 3 }),
          s('text', { class: g.symbolClass, x: g.w / 2, y: g.h / 2, text: g.symbol }),
          s('title', { text: g.title }));
        break;
      case 'format':
        // Nœud de format (0.24) : la bande du format sous le titre ; double-clic pour le modifier.
        el.append(
          s('rect', { class: 'body', width: g.w, height: g.h, rx: 2 }),
          s('path', { class: 'head', d: `M1 20V3a2 2 0 0 1 2-2H${g.w - 3}a2 2 0 0 1 2 2V20z` }),
          s('text', { class: 'nt-title', x: 8, y: 14, text: g.title }),
          s('g', { class: 'format-strip', 'data-node': node.id },
            s('title', { text: (g.full ? g.full + '\n' : '') + 'Double-clic : modifier le format' }),
            s('rect', { class: 'strip', x: 4, y: 23, width: g.w - 8, height: 15, rx: 2 }),
            s('text', { class: 'nt-format' + (g.full ? '' : ' empty'), x: 8, y: 34.5, 'xml:space': 'preserve', text: g.full ? g.format : 'format vide' })));
        for (const p of g.inputs) el.append(s('text', { class: 'nt-pin', x: 9, y: p.y + 4, text: p.name }));
        for (const p of g.outputs) el.append(s('text', { class: 'nt-pin end', x: g.w - 9, y: p.y + 4, text: p.name }));
        break;
      case 'gate': {
        // Porte logique (0.23) : les traits d'entrée sous le corps, la bulle d'une négation au bout.
        const o = gateOutline(g);
        for (const d of o.stubs) el.append(s('path', { class: 'gate-stub', d }));
        if (o.back) el.append(s('path', { class: 'gate-back', d: o.back }));
        el.append(s('path', { class: 'body', d: o.body, 'data-gate': g.gate }), s('title', { text: g.title }));
        if (o.bubble) el.append(s('circle', { class: 'body bubble', ...o.bubble }));
        break;
      }
      case 'block':
      case 'subvi':
      case 'member':
        el.append(
          s('rect', { class: 'body', width: g.w, height: g.h, rx: 2 }),
          s('path', { class: 'head', d: `M1 20V3a2 2 0 0 1 2-2H${g.w - 3}a2 2 0 0 1 2 2V20z` }));
        if (g.kind === 'subvi') {
          el.append(
            s('path', { class: 'vi-glyph', d: 'M8 7h4v4h-4zM16 11h4v4h-4zM12 9h2v4h2' }),
            s('text', { class: 'nt-title', x: 26, y: 14, text: g.title }));
        } else if (g.kind === 'member') {
          // Nœud de propriétés (trois traits, une rangée par propriété) ou de méthode (un f) ; « Assembler »
          // et « Désassembler » (0.38) : les accolades d'un cluster, une rangée par champ.
          const cluster = isBundle(node);
          // Les nœuds d'une classe (0.41) : « + » instancie, « ƒ » appelle, « × » détruit, « • » est cet objet ; sur un
          // objet, « Assembler » et « Désassembler » gardent leurs accolades, à la couleur des objets.
          const klass = isClassNode(node);
          const onObject = cluster && !!classTypeOf(projectTypes(this.doc.project), node.props.type);
          const glyph = klass ? { new: '+', invoke: 'ƒ', delete: '×', self: '•', objprop: '≡', parent: '↑' }[node.type] : cluster ? '{}' : node.type === 'prop' ? '≡' : 'ƒ';
          const about = klass ? { new: 'Instancier une classe', invoke: 'Appeler une méthode', delete: 'Détruire un objet', self: 'Cet objet', objprop: 'Propriétés d\'un objet',
            parent: 'Méthode parente : ce membre, tel que la classe de base le définit' }[node.type]
            + (g.missing ? (node.type === 'parent' ? ' : rien à exécuter ici'
              : node.type === 'invoke' && classTypeOf(projectTypes(this.doc.project), node.props.type) ? ' : méthode à choisir' : ' : classe à choisir') : '')
            : onObject ? (node.type === 'bundle' ? 'Changer des attributs d\'un objet' : 'Lire des attributs d\'un objet')
              : cluster ? (node.type === 'bundle' ? 'Assembler un cluster' : 'Désassembler un cluster') + (g.missing ? ' : type à choisir' : '')
                : (node.type === 'prop' ? 'Propriétés' : 'Méthode') + (g.missing ? ' d\'un type de valeur inconnu' : '');
          el.append(
            s('text', { class: 'member-glyph' + (klass || onObject ? ' object-glyph' : cluster ? ' cluster-glyph' : ''), x: cluster ? 6 : 8, y: 14.5, text: glyph }),
            s('text', { class: 'nt-title', x: 22, y: 14, text: g.title }),
            s('title', { text: about }));
        } else {
          el.append(s('text', { class: 'nt-title', x: 8, y: 14, text: g.title }));
        }
        const logo = natureLogo(g.nature);   // la nature d'une popup
        if (logo) {
          for (const [k, v] of Object.entries({ x: g.w - 19, y: 3.5, width: 14, height: 14 })) logo.setAttribute(k, v);
          el.append(logo);
        }
        if (g.caption) {
          // La légende d'un bloc (0.30) : la commande d'un bloc d'instrument, sous son titre.
          el.append(s('g', { class: 'caption-strip' },
            s('title', { text: g.fullCaption }),
            s('rect', { class: 'strip', x: 4, y: 23, width: g.w - 8, height: 15, rx: 2 }),
            s('text', { class: 'nt-format', x: 8, y: 34.5, 'xml:space': 'preserve', text: g.caption })));
        }
        this.drawPinNames(el, g);
        break;
      case 'ihmprop':
      case 'ihmcall':
        // « Propriétés » d'un élément de l'IHM (format 47) : un onglet plein dit ce qu'il vise, par son pictogramme et par
        // sa couleur — celle du type de la variable, le gris d'un décor —, puis l'ID de la cible, seul. Le survol le dit en
        // toutes lettres. « Méthode » (format 52) a le même onglet ; sa première rangée dit ce qu'il fait faire, derrière
        // une flèche.
        if (!g.type) el.classList.add('decor');
        el.append(
          s('rect', { class: 'body', width: g.w, height: g.h, rx: 2 }),
          s('path', { class: 'head', d: `M1 20V3a2 2 0 0 1 2-2H${g.w - 3}a2 2 0 0 1 2 2V20z` }),
          s('path', { class: 'aim-tab', d: 'M0 20V2a2 2 0 0 1 2-2H20V20z' }),
          s('path', { class: 'aim-sign', 'data-sign': g.sign, transform: 'translate(4.5 4.5)', d: IHM_SIGNS[g.sign] }),
          s('text', { class: 'nt-title', x: 27, y: 14, text: g.title }),
          s('title', { text: g.name + (!g.missing ? '' : g.kind === 'ihmcall' ? ' : à compléter dans sa fiche' : ' : cible à choisir') }));
        if (g.kind === 'ihmcall') {
          el.append(s('path', { class: 'call-sign', d: 'M8 26l6 4-6 4z' }), s('text', { class: 'nt-call', x: 18, y: 34, text: g.method }));
        }
        this.drawPinNames(el, g);
        break;
      case 'comment':
        el.append(s('rect', { class: 'body', width: g.w, height: g.h, rx: 2 }));
        g.lines.forEach((line, i) => el.append(s('text', { class: 'nt-comment', x: 7, y: 15 + i * 16, text: line })));
        break;
      case 'code': {
        // Le bandeau du titre ; à gauche et à droite, la marge où se lisent les noms des broches ;
        // au milieu, le texte. Une ligne que le compilateur ou l'analyse a signalée est surlignée.
        const textX = g.gutterL + CODE_PAD;
        const faults = this.marks.lines.get(node.id);
        el.append(
          s('rect', { class: 'body', width: g.w, height: g.h, rx: 2 }),
          s('rect', { class: 'gutter', x: 1, y: CODE_HEAD, width: g.gutterL - 1, height: g.h - CODE_HEAD - 1 }),
          s('rect', { class: 'gutter', x: g.w - g.gutterR, y: CODE_HEAD, width: g.gutterR - 1, height: g.h - CODE_HEAD - 1 }),
          s('path', { class: 'head', d: `M1 20V3a2 2 0 0 1 2-2H${g.w - 3}a2 2 0 0 1 2 2V20z` }),
          s('text', { class: 'nt-title', x: 8, y: 14, text: g.shownTitle }),
          s('text', { class: 'nt-tag', x: g.w - 8, y: 14, text: 'C++' }));
        const text = s('g', { class: 'code-text' }, s('title', { text: 'Double-clic : modifier le code' }));
        // Le texte en couleurs (0.31), coupé comme la géométrie le coupe : tabulations en quatre espaces,
        // une ligne trop longue finie par « … ».
        const all = projectInfo(this.doc.project)?.macros;
        const colored = coloredLines(String(node.props.text ?? '').replace(/\r/g, ''), {
          pins: new Set(allCodePins(node).map((p) => p.name)),
          macros: new Set([...visibleMacros(all, this.doc.macros, false), ...visibleMacros(all, this.doc.macros, true)].map((m) => m.name)),
        });
        g.lines.forEach((line, i) => {
          const fault = faults?.get(i + 1);
          if (fault) {
            text.append(s('rect', {
              class: 'code-fault ' + fault, x: g.gutterL, y: CODE_HEAD + 3 + i * CODE_LINE, width: g.w - g.gutterL - g.gutterR, height: CODE_LINE,
            }));
          }
          if (line) {
            text.append(s('text', { class: 'nt-code', x: textX, y: CODE_HEAD + 15 + i * CODE_LINE, 'xml:space': 'preserve' },
              clipColored(colored[i] || [], line).map((p) => (p.cls ? s('tspan', { class: p.cls, text: p.text }) : p.text))));
          }
        });
        if (g.empty) text.append(s('text', { class: 'nt-code hint', x: textX, y: CODE_HEAD + 15, text: '// double-clic : écrire le code' }));
        if (g.hidden > 0) {
          // Des lignes ne se voient pas : une marque en bas, rouge s'il s'y trouve une erreur.
          const below = [...(faults || [])].some(([line, severity]) => line > g.lines.length && severity === 'error');
          text.append(s('text', { class: 'nt-code more' + (below ? ' error' : ''), x: g.w - g.gutterR - CODE_PAD - 8, y: g.h - 5, text: `+ ${g.hidden} ${g.hidden === 1 ? 'ligne' : 'lignes'}` }));
        }
        el.append(text);
        for (const p of g.inputs) el.append(s('text', { class: 'nt-code pin-name', x: 9, y: p.y + 4, text: p.name || '?' }));
        for (const p of g.outputs) el.append(s('text', { class: 'nt-code pin-name end', x: g.w - 9, y: p.y + 4, text: p.name || '?' }));
        el.append(s('g', { class: 'resize', 'data-node': node.id },
          s('title', { text: 'Tirer pour redimensionner' }),
          s('rect', { class: 'hit', x: g.w - 12, y: g.h - 12, width: 18, height: 18 }),
          s('path', { d: `M${g.w - 9} ${g.h - 3}L${g.w - 3} ${g.h - 3}L${g.w - 3} ${g.h - 9}z` })));
        break;
      }
      default:
        el.append(
          s('rect', { class: 'body', width: g.w, height: g.h, rx: 2 }),
          s('text', { class: 'nt-title', x: 8, y: 19, text: g.title }));
    }

    const messages = st.errors || st.warnings;
    if (messages) {
      el.append(s('title', { text: messages.join('\n') }));
      el.append(s('g', { class: 'badge', transform: `translate(${g.w} 0)` },
        s('circle', { r: 6.5 }), s('text', { y: 3.6, text: '!' })));
    }
    if (this.order.has(node.id)) el.append(this.drawOrder(this.order.get(node.id), 6));
    for (const p of g.inputs) el.append(this.drawPin(node, p, 'in', 'outer'));
    for (const p of g.outputs) el.append(this.drawPin(node, p, 'out', 'outer'));
    if (g.resizable) {
      // Bloc au nombre d'entrées réglable : une poignée au milieu du bord du bas, que l'on tire.
      el.classList.add('countable');
      el.append(s('g', { class: 'count-grip', 'data-node': node.id, transform: `translate(${g.w / 2} ${g.h})` },
        s('title', { text: 'Tirez vers le bas pour ajouter des entrées, vers le haut pour en retirer' }),
        s('rect', { class: 'hit', x: -12, y: -4, width: 24, height: 9 }),
        s('path', { d: 'M-6 -0.5h12M-4 2.5h8' })));
    }
    return el;
  }

  // Les noms des broches d'un bloc, chacun contre la sienne.
  drawPinNames(el, g) {
    // Une entrée dans l'en-tête (l'ID d'un élément de l'IHM, format 54) : le titre la nomme.
    for (const p of g.inputs.filter((one) => !(one.row < 0))) el.append(s('text', { class: 'nt-pin', x: 9, y: p.y + 4, text: p.name }));
    for (const p of g.outputs) el.append(s('text', { class: 'nt-pin end', x: g.w - 9, y: p.y + 4, text: p.name }));
  }

  // Rang d'exécution d'un nœud dans son cadre : un petit onglet pris dans le trait du haut.
  drawOrder(rank, x) {
    const text = String(rank);
    const w = 6 + 6 * text.length;
    return s('g', { class: 'order', transform: `translate(${x} 0)` },
      s('title', { text: `Exécuté en ${rank === 1 ? '1er' : rank + 'e'} dans ce cadre` }),
      s('rect', { x: 0, y: -8, width: w, height: 10, rx: 2 }),
      s('text', { x: w / 2, y: 0, text }));
  }

  // Une structure : un cadre à l'encre, sa légende prise dans le trait du haut, le diagramme du
  // cadre affiché, puis les bornes posées sur les bords. L'intérieur laisse passer le pointeur :
  // la structure se saisit par son bord ou sa légende.
  drawStructure(node, g, st, ox, oy) {
    const cls = ['node', 'k-structure', 's-' + node.type];
    if (st.selected) cls.push('selected');
    if (st.errors) cls.push('error');
    else if (st.warnings) cls.push('warning');
    if (this.dropTarget === node.id) cls.push('drop');
    if (g.idle) cls.push('idle');
    if (g.state) cls.push('state-' + g.state);
    const rx = node.type === 'while' || node.type === 'timed' ? 9 : 2;
    const el = s('g', { class: cls.join(' '), transform: `translate(${node.x} ${node.y})`, 'data-id': node.id });
    const grab = s('rect', { class: 'grab', width: g.w, height: g.h, rx });
    const messages = st.errors || st.warnings;
    if (messages) grab.append(s('title', { text: messages.join('\n') }));
    // Les cadres visibles : un seul, ou toutes les bandes d'une séquence à plat. Tous partagent
    // l'origine de la structure.
    const layers = [
      s('rect', { class: 'halo', width: g.w, height: g.h, rx }),
      // Une boucle For aux tours parallèles (0.34) : deux bords de plus derrière elle, en bas et à droite,
      // comme une pile de feuilles : plusieurs exemplaires du cadre s'exécutent à la fois.
      g.parallel ? s('path', { class: 'parallel-stack', d: `M8 ${g.h + 4}H${g.w + 4}V8M14 ${g.h + 8}H${g.w + 8}V14` }) : null,
      s('rect', { class: 'area', width: g.w, height: g.h, rx }),
      // Passages d'une séquence à plat : le trait qui traverse les cadres placés entre celui qui écrit
      // et celui qui lit. Il passe sous leurs blocs.
      ...g.through.map((line) => {
        const d = `M${line.x1} ${line.y}H${line.x2}`;
        return s('g', { class: 'through ' + typeClass(line.type) }, s('path', { class: 'line', d }), lineRank(line.type) > 1 || isReference(line.type) || isCluster(line.type) || isImage(line.type) || isSound(line.type) || isDict(line.type) ? s('path', { class: 'core', d }) : null);
      }),
      ...visibleFrames(node).map((k) => this.renderScope(node.frames[k], node, ox + node.x, oy + node.y, k)),
    ];
    // Le cadre qu'une désactivation écarte est hachuré, comme du code mis en commentaire.
    if (g.idle) layers.push(s('rect', { class: 'idle-veil', x: 1.2, y: 1.2, width: g.w - 2.4, height: g.h - 2.4 }));
    layers.push(s('rect', { class: 'frame', width: g.w, height: g.h, rx }));
    // Ce qui distingue d'un coup d'œil une boucle cadencée (un filet intérieur, comme un cadran), une
    // gestion d'erreur (un trait épais à gauche, comme un garde-fou) et une tâche (deux traits à gauche,
    // comme deux fils qui avancent ensemble).
    if (node.type === 'timed') layers.push(s('rect', { class: 'timed-rim', x: 4, y: 4, width: g.w - 8, height: g.h - 8, rx: 6 }));
    if (node.type === 'try') layers.push(s('path', { class: 'try-rail', d: `M3.5 1V${g.h - 1}` }));
    if (node.type === 'task') layers.push(s('path', { class: 'task-rail', d: `M4 1V${g.h - 1}M8 1V${g.h - 1}` }));
    // Une section exclusive (0.33) : un double bord, comme une enceinte fermée.
    if (node.type === 'exclusive') layers.push(s('rect', { class: 'exclusive-rim', x: 3.5, y: 3.5, width: g.w - 7, height: g.h - 7, rx: 3 }));
    layers.push(grab);
    el.append(...layers);

    // Séquence à plat : un trait entre deux cadres, qui se tire pour élargir celui de gauche, et le
    // rang de chaque cadre dans son coin.
    for (const [k, band] of (g.bands || []).entries()) {
      if (k > 0) {
        el.append(
          s('path', { class: 'band-sep', d: `M${band.x} 0V${g.h}` }),
          s('rect', { class: 'band-grip', 'data-node': node.id, 'data-band': k - 1, x: band.x - 4, y: 12, width: 8, height: Math.max(0, g.h - 24) },
            s('title', { text: 'Tirer pour élargir ou resserrer le cadre de gauche' })));
      }
      el.append(s('text', { class: 'band-num', x: band.x + band.w - 7, y: 15, text: String(k + 1) }));
    }

    // Légende : « Boucle For », « Condition ◂ Vrai ▸ » dont les flèches passent au cas précédent ou
    // suivant, « Désactivation ◂ Actif ▸ désactivée » dont l'état se bascule d'un clic.
    const legend = s('g', { class: 'legend', transform: 'translate(12 0)' },
      s('rect', { class: 'legend-bg', x: 0, y: -9, width: g.legendFull, height: 18 }),
      s('text', { class: 'nt-legend', x: 6, y: 4, text: g.title }));
    let x = g.legendW + 12;
    if (g.frameName) {
      const hiddenFrame = this.marks.hidden.get(node.id);
      const word = frameWord(node);
      const alert = hiddenFrame !== undefined ? `Le ${word} ${frameLabel(node, hiddenFrame, this.nameOf)} contient des erreurs. ` : '';
      // Une structure d'événements (format 46) : ce que traite son cadre, en entier, la légende pouvant le couper ; et
      // pas de flèches tant qu'elle n'a qu'un cadre.
      const full = g.frameFull ? `Ce cadre traite : ${g.frameFull}. ` : '';
      const arrows = !(g.frameFull && g.single);
      legend.append(s('g', { class: 'frame-switch' + (alert ? ' has-error' : '') + (arrows ? '' : ' single'), 'data-node': node.id, transform: `translate(${x} 0)` },
        s('title', { text: alert + full + (arrows ? `Passer au ${word} précédent ou suivant` : 'Un double-clic sur le titre de la structure choisit ses événements.') }),
        s('rect', { class: 'switch-bg', x: 0, y: -8, width: g.frameW + 34, height: 16, rx: 2 }),
        arrows ? s('rect', { class: 'switch-prev', x: 0, y: -8, width: 15, height: 16 }) : null,
        arrows ? s('path', { class: 'switch-arrow', d: 'M10 -4l-5 4l5 4z' }) : null,
        s('text', { class: 'nt-legend', x: 17, y: 4, text: g.frameName }),
        arrows ? s('path', { class: 'switch-arrow', d: `M${g.frameW + 24} -4l5 4l-5 4z` }) : null,
        alert ? s('circle', { class: 'switch-alert', cx: g.frameW + 34, cy: -8, r: 3.5 }) : null));
      x += g.frameW + 40;
    }
    if (g.stateText) {
      // Celle d'une spécialisation (0.57) ne se clique pas : elle dit quels appels gardent le cadre affiché.
      const users = g.users ? (g.users.length ? `T = ${g.users.map(typeLabel).join(', ')} : ${g.users.length === 1 ? 'cet appel garde' : 'ces appels gardent'} ce cadre.`
        : 'Aucun appel du projet ne garde ce cadre : il n\'est pas compilé.') : null;
      const tip = users || (g.state === 'off' ? 'Désactivée : le cadre Inactif s\'exécute. Cliquer pour activer.'
        : g.state === 'on' ? 'Activée : le cadre Actif s\'exécute. Cliquer pour désactiver.'
          : g.state === 'macro' ? `Le cadre Actif est compilé quand la condition est vraie : ${node.props?.condition || '(pas de condition)'}. Cliquer pour la modifier.`
            : 'Le cadre Actif s\'exécute quand « Débogage » est coché, le cadre Inactif sinon. Cliquer pour désactiver.');
      legend.append(s('g', { class: 'state-chip' + (users ? ' types' : ''), 'data-node': node.id, transform: `translate(${x} 0)` },
        s('title', { text: tip }),
        s('rect', { class: 'chip-bg', x: 0, y: -8, width: g.stateW, height: 16, rx: 8 }),
        s('text', { class: 'nt-legend', x: g.stateW / 2, y: 4, 'text-anchor': 'middle', text: g.stateText })));
    }
    el.append(legend);
    if (this.order.has(node.id)) el.append(this.drawOrder(this.order.get(node.id), 12 + g.legendFull + 4));

    for (const t of g.terminals) el.append(this.drawTerminal(node, t));
    for (const p of g.inputs) el.append(this.drawPin(node, p, 'in', 'outer'));
    for (const p of g.outputs) el.append(this.drawPin(node, p, 'out', 'outer'));
    for (const p of g.innerOut) el.append(this.drawPin(node, p, 'out', 'inner'));
    for (const p of g.innerIn) el.append(this.drawPin(node, p, 'in', 'inner'));

    el.append(s('g', { class: 'resize', 'data-node': node.id },
      s('title', { text: 'Tirer pour redimensionner' }),
      s('rect', { class: 'hit', x: g.w - 12, y: g.h - 12, width: 18, height: 18 }),
      s('path', { d: `M${g.w - 9} ${g.h - 3}L${g.w - 3} ${g.h - 3}L${g.w - 3} ${g.h - 9}z` })));
    if (messages) {
      el.append(s('g', { class: 'badge', transform: `translate(${g.w} 0)` },
        s('circle', { r: 6.5 }), s('text', { y: 3.6, text: '!' })));
    }
    return el;
  }

  // Borne d'une structure : N, i, sélecteur, condition d'arrêt, tunnel, registre à décalage, passage. Sa couleur est celle de
  // son fil : typeClass, qui sait celle d'une énumération, d'un cluster, d'un objet, d'un U8 ; t-<type> n'en dit rien.
  drawTerminal(node, t) {
    const bad = this.marks.pins.has(node.id + '\n' + t.pin);
    const el = s('g', {
      class: `term ${t.kind} ${typeClass(t.type)}` + (t.indexed ? ' indexed' : '') + (bad ? ' bad' : ''),
      transform: `translate(${t.x} ${t.y})`,
    });
    if (t.kind === 'tunnel') {
      // Tunnel plein : la valeur passe telle quelle. Tunnel indexé : évidé, avec les crochets d'un tableau.
      el.append(s('rect', { x: -6, y: -6, width: 12, height: 12 }));
      if (t.indexed) el.append(s('path', { class: 'brackets', d: 'M-1.2 -3.2h-1.8v6.4h1.8M1.2 -3.2h1.8v6.4h-1.8' }));
    } else if (t.kind === 'pass') {
      // Passage d'un cadre aux suivants : un carré évidé, marqué d'un chevron tourné vers la suite.
      el.append(s('rect', { x: -6, y: -6, width: 12, height: 12 }), s('path', { class: 'pass-glyph', d: 'M-1.8 -3L1.8 0L-1.8 3' }));
    } else if (t.kind === 'shift') {
      el.append(
        s('rect', { x: -7, y: -8, width: 14, height: 16, rx: 1.5 }),
        s('path', { d: t.arrow === 'down' ? 'M-3.5 -2.5h7l-3.5 5z' : 'M-3.5 2.5h7l-3.5 -5z' }));
      // Registre sur une variable (0.20) : le nom de la variable, dehors, devant la borne de gauche.
      if (t.bound) el.classList.add('bound');
      if (t.label !== undefined) el.append(s('text', { class: 'shift-var' + (t.missing ? ' missing' : ''), x: -11, y: 4, text: t.label }));
    } else if (t.kind === 'token') {
      // Le jeton d'arrêt d'une tâche (0.33) : le carré plein d'un bouton d'arrêt, de la couleur du jeton.
      el.append(s('rect', { x: -9, y: -9, width: 18, height: 18, rx: 2 }), s('rect', { class: 'token-glyph', x: -4, y: -4, width: 8, height: 8, rx: 1 }));
    } else if (t.kind === 'lock') {
      // Le verrou d'une section exclusive (0.33) : un cadenas.
      el.append(
        s('rect', { x: -9, y: -9, width: 18, height: 18, rx: 2 }),
        s('path', { class: 'lock-shackle', d: 'M-2.9 -0.6V-2.6A2.9 2.9 0 0 1 2.9 -2.6V-0.6' }),
        s('rect', { class: 'lock-body', x: -4.4, y: -0.8, width: 8.8, height: 6.2, rx: 1 }));
    } else if (t.kind === 'stop') {
      // Arrêter si vrai : le carré plein d'un bouton d'arrêt. Continuer si vrai : une flèche qui reboucle.
      el.append(
        s('rect', { x: -9, y: -9, width: 18, height: 18, rx: 2 }),
        t.again ? s('path', { class: 'again-glyph', d: 'M3.9 -2.6A4.6 4.6 0 1 0 4.5 1.2M4.6 -5.6V-2.2H1.2' })
          : s('rect', { class: 'stop-glyph', x: -4, y: -4, width: 8, height: 8, rx: 1 }));
    } else {
      el.append(
        s('rect', { x: -9, y: -9, width: 18, height: 18, rx: 2 }),
        s('text', { y: 4, text: t.text }));
    }
    return el;
  }

  drawPin(node, p, dir, side) {
    // Une entrée facultative (0.36) : la session d'une requête, que l'on peut laisser sans fil.
    const tip = p.name + (p.note ? ' ' + p.note : '') + ` : ${typeLabel(p.type)}` + (p.optional && dir === 'in' ? ' (facultative)' : '') +
      (p.coerced ? ' (conversion automatique)' : '') + (p.written === undefined ? '' : `\n${valueText(p.type, p.written)}`);
    const el = s('g', {
      class: `pin ${dir} ${typeClass(p.type)}` + (p.coerced ? ' coerced' : '') + (p.bare ? ' bare' : ''),
      transform: `translate(${p.x} ${p.y})`,
      'data-node': node.id,
      'data-pin': p.id,
      'data-side': side,
    }, s('title', { text: tip }));
    if (p.frame !== undefined) el.dataset.frame = p.frame;   // broche propre à un cadre : passage d'une séquence
    if (p.bare) {
      const [x, y, width, height] = p.hit || [-6, -9, 12, 18];
      el.append(s('rect', { class: 'hit', x, y, width, height, rx: 2 }));
    } else {
      // La broche d'un tableau est plus haute, à l'image du fil épais qui s'y raccorde.
      const half = lineRank(p.type) ? 5.5 : 3.5;
      el.append(s('circle', { class: 'hit', r: 9 }), s('rect', { class: 'dot', x: -3.5, y: -half, width: 7, height: half * 2 }));
    }
    if (p.coerced) el.append(s('circle', { class: 'coerce', r: 2.6 }));
    return el;
  }

  // Extrémité désignée par une broche dessinée.
  pinOf(el) {
    const ep = { node: el.dataset.node, pin: el.dataset.pin, side: el.dataset.side || 'outer', dir: el.classList.contains('out') ? 'out' : 'in' };
    if (el.dataset.frame !== undefined) ep.frame = Number(el.dataset.frame);
    return ep;
  }

  // Extrémité d'un fil du cadre « scope » : la structure propriétaire y montre sa face intérieure.
  endOf(end, dir, scope) {
    return { node: end[0], pin: end[1], dir, side: scope.owner?.id === end[0] ? 'inner' : 'outer', frame: scope.frame };
  }

  pinList(g, ep) {
    if (ep.side === 'inner') return (ep.dir === 'out' ? g.innerOut : g.innerIn) || [];
    return ep.dir === 'out' ? g.outputs : g.inputs;
  }

  // Position d'une broche relative à son nœud. Si la broche n'existe plus (interface d'un sous-VI
  // modifiée), le fil est accroché au milieu du bord du nœud et marqué comme cassé.
  pinOffset(ep) {
    const g = this.geo.get(ep.node);
    if (!g) return null;
    // Une broche propre à un cadre (passage) ne répond que pour ce cadre.
    const p = this.pinList(g, ep).find((q) => q.id === ep.pin && (q.frame === undefined || q.frame === ep.frame));
    if (p) return { x: p.x, y: p.y, type: p.type, declared: p.declared, name: p.name, bare: !!p.bare };
    const left = (ep.dir === 'in') === (ep.side !== 'inner');   // entrée extérieure ou source intérieure : bord gauche
    return { x: left ? 0 : g.w, y: g.h / 2, type: 'unknown', missing: true };
  }

  // Position d'une extrémité de fil dans le repère de son diagramme (le cadre « frame » de « owner »).
  localPin(end, dir, owner, frame) {
    if (owner && end[0] === owner.id) return this.pinOffset({ node: end[0], pin: end[1], dir, side: 'inner', frame });
    const node = this.doc.node(end[0]);
    const p = this.pinOffset({ node: end[0], pin: end[1], dir, side: 'outer' });
    return node && p ? { ...p, x: node.x + p.x, y: node.y + p.y } : null;
  }

  // Position d'une broche sur la feuille.
  pinAbs(ep) {
    const o = this.pos.get(ep.node);
    const p = this.pinOffset(ep);
    return o && p ? { ...p, x: o.x + p.x, y: o.y + p.y } : null;
  }

  drawWire(wire, a, b, d, selected, error, pts = []) {
    // Un fil de tableau est épais ; à deux dimensions et plus, c'est un trait double. Celui d'une référence
    // (0.33), file d'attente, verrou…, un trait double fin, comme un conduit.
    const cls = ['wire', typeClass(a.type)];
    if (selected) cls.push('selected');
    if (error || a.missing || b.missing) cls.push('broken');
    const el = s('g', { class: cls.join(' '), 'data-id': wire.id },
      s('path', { class: 'hit', d }), s('path', { class: 'sel', d }), s('path', { class: 'line', d }),
      lineRank(a.type) > 1 || isReference(a.type) || isCluster(a.type) || isImage(a.type) || isSound(a.type) || isDict(a.type) ? s('path', { class: 'core', d }) : null);
    // Chaque segment se saisit pour être déplacé en travers de sa direction : le pointeur le dit.
    for (let k = 0; k + 1 < pts.length; k++) {
      const [x1, y1] = pts[k];
      const [x2, y2] = pts[k + 1];
      if (x1 === x2 && y1 === y2) continue;
      el.append(s('path', { class: 'seg ' + (k % 2 ? 'v' : 'h'), 'data-seg': k, d: `M${x1} ${y1}L${x2} ${y2}` }));
    }
    if (error) el.append(s('title', { text: error }));
    return el;
  }

  renderOverlay() {
    this.gOver.replaceChildren();
    const d = this.liveWire();
    if (d) {
      const from = this.pinAbs(d.from);
      if (from) {
        let x = d.x;
        let y = d.y;
        if (d.target) {
          const t = this.pinAbs(d.target);
          x = t.x;
          y = t.y;
        }
        // Bord d'une structure sous le pointeur : y relâcher le fil pose un tunnel à cet endroit.
        const edge = d.edge ? this.pos.get(d.edge.node.id) : null;
        if (edge) {
          x = edge.x + (d.edge.kind === 'in' ? 0 : d.edge.node.w);
          y = clamp(snap(d.y), edge.y + 20, edge.y + d.edge.node.h - 20);
        }
        if (d.wireTarget) {
          x = d.wireTarget.cut.x;
          y = d.wireTarget.cut.y;
        }
        const ok = !!(d.target || edge || d.wireTarget);
        this.gOver.append(s('path', { class: 'rubber ' + typeClass(from.type) + (ok ? ' ok' : ''), d: this.wiringPath(d, from, x, y, !!edge) }));
        if (d.target || d.wireTarget) this.gOver.append(s('circle', { class: 'snap-ring', cx: x, cy: y, r: 8 }));
        // Une source posée sur un fil : à partir du point visé, ce fil et ceux qui le suivent la portent.
        for (const t of d.wireTarget?.mode === 'feed' ? d.wireTarget.taken : []) {
          this.gOver.append(s('path', { class: 'rubber ok ' + typeClass(from.type), d: polylinePath(t.suffix) }));
        }
        if (edge) this.gOver.append(s('rect', { class: 'tunnel-ghost ' + typeClass(from.type), x: x - 6, y: y - 6, width: 12, height: 12 }));
        for (const [ax, ay] of d.anchors) this.gOver.append(s('rect', { class: 'anchor-mark ' + typeClass(from.type), x: ax - 3, y: ay - 3, width: 6, height: 6 }));
        // Structures que le fil traverserait s'il était relâché maintenant : leur bord s'allume, et
        // les deux tunnels se montrent là où ils seraient posés.
        for (const el of this.gDiagram.querySelectorAll('.k-structure.through')) el.classList.remove('through');
        for (const node of this.throughPreview(d, from, { x, y })) {
          const o = this.pos.get(node.id);
          const at = (wanted) => clamp(snap(wanted), o.y + 20, o.y + node.h - 20);
          const [yin, yout] = d.from.dir === 'out' ? [at(from.y), at(d.target ? y : from.y)] : [at(d.target ? y : from.y), at(from.y)];
          this.gDiagram.querySelector(`.node[data-id="${node.id}"]`)?.classList.add('through');
          this.gOver.append(
            s('rect', { class: 'tunnel-ghost ' + typeClass(from.type), x: o.x - 6, y: yin - 6, width: 12, height: 12 }),
            s('rect', { class: 'tunnel-ghost ' + typeClass(from.type), x: o.x + node.w - 6, y: yout - 6, width: 12, height: 12 }));
        }
      }
    } else if (this.drag?.type === 'marquee') {
      const m = this.drag;
      this.gOver.append(s('rect', {
        class: 'marquee', x: Math.min(m.x0, m.x1), y: Math.min(m.y0, m.y1),
        width: Math.abs(m.x1 - m.x0), height: Math.abs(m.y1 - m.y0),
      }));
    }
    if (this.armed && this.mouse) {
      const big = isStructure(this.armed);
      this.gOver.append(s('rect', {
        class: 'ghost', x: snap(this.mouse.x - 20), y: snap(this.mouse.y - 10), width: big ? 240 : 60, height: big ? 160 : 30, rx: 2,
      }));
    }
  }

  // Cartouche (nom, projet, état, échelle) et message d'accueil d'une feuille vide.
  updateChrome() {
    if (heldIn(this.cartouche, this.updateChrome)) return;
    const doc = this.doc;
    this.cartouche.hidden = !doc;
    this.hint.hidden = !!doc && doc.nodes.length > 0;
    this.hint.replaceChildren();
    if (!doc) {
      this.hint.append(h('p', { class: 'hint-title' }, 'Aucun VI ouvert'),
        h('p', {}, 'Choisissez un VI dans la liste des projets, ou créez un projet.'));
      return;
    }
    if (!doc.nodes.length) {
      this.hint.append(h('p', { class: 'hint-title' }, 'Ce diagramme est vide'),
        h('p', {}, 'Faites glisser un bloc depuis la palette, ou cliquez droit sur la feuille pour en chercher un.'));
    }
    const diags = this.diagnostics().filter((d) => d.severity === 'error');
    const analysed = !!proj(doc.project).analysis;
    const state = !analysed ? 'Vérification…' : diags.length === 0 ? 'Exécutable' : diags.length === 1 ? '1 erreur' : `${diags.length} erreurs`;
    const cell = (label, value, cls) => h('div', { class: 'cart-cell ' + (cls || '') },
      h('span', { class: 'cart-key' }, label), h('span', { class: 'cart-val', title: value }, value));
    this.cartouche.replaceChildren(
      h('div', { class: 'cart-title', title: doc.description || '' }, doc.cls ? `${doc.member} (${doc.cls})` : doc.name),   // un membre de classe (0.41)
      cell('Projet', doc.project),
      cell('Blocs', String(doc.nodeCount)),
      cell('Fils', String(doc.wireCount)),
      cell('État', state, diags.length ? 'bad' : analysed ? 'good' : ''),
      h('div', { class: 'cart-cell zoom' },
        h('span', { class: 'cart-key' }, 'Échelle'),
        h('button', { class: 'cart-btn', title: 'Réduire', 'aria-label': 'Réduire', onclick: () => this.zoomStep(1 / 1.25) }, '−'),
        h('button', { class: 'cart-btn wide', title: 'Revenir à 100 %', onclick: () => this.zoomStep(0) }, Math.round(doc.view.k * 100) + ' %'),
        h('button', { class: 'cart-btn', title: 'Agrandir', 'aria-label': 'Agrandir', onclick: () => this.zoomStep(1.25) }, '+'),
        h('button', { class: 'cart-btn wide', title: 'Afficher tout le diagramme (F)', onclick: () => this.fit() }, 'Ajuster')));
  }

  // Numérote, ou non, tous les blocs dans l'ordre où ils s'exécutent. C'est un réglage d'affichage.
  setShowOrder(on) {
    this.showOrder = !!on;
    if (this.doc) this.render();
    emit('selection');   // le panneau des propriétés reflète le réglage
  }

  updateSelectionClasses() {
    const sel = this.doc.sel;
    for (const el of this.gDiagram.querySelectorAll('.node')) el.classList.toggle('selected', sel.nodes.has(el.dataset.id));
    for (const el of this.gDiagram.querySelectorAll('.wire')) el.classList.toggle('selected', sel.wires.has(el.dataset.id));
    emit('selection');
  }

  select(nodes, wires = []) {
    this.doc.sel = { nodes: new Set(nodes), wires: new Set(wires) };
  }

  // ------------------------------------------------------------------------------------------
  // Vue : zoom, cadrage
  // ------------------------------------------------------------------------------------------

  zoomAt(px, py, k) {
    const v = this.doc.view;
    k = clamp(k, 0.25, 3);
    const wx = (px - v.x) / v.k;
    const wy = (py - v.y) / v.k;
    v.k = k;
    v.x = px - wx * k;
    v.y = py - wy * k;
    this.closeEditor(true);
    this.applyView();
    this.updateChrome();
  }

  zoomStep(factor) {
    if (!this.doc) return;
    const r = this.svg.getBoundingClientRect();
    this.zoomAt(r.width / 2, r.height / 2, factor === 0 ? 1 : this.doc.view.k * factor);
  }

  bounds() {
    let x0 = Infinity;
    let y0 = Infinity;
    let x1 = -Infinity;
    let y1 = -Infinity;
    for (const n of this.doc.nodes) {
      const g = this.geo.get(n.id);
      if (!g) continue;
      x0 = Math.min(x0, n.x);
      y0 = Math.min(y0, n.y);
      x1 = Math.max(x1, n.x + g.w);
      y1 = Math.max(y1, n.y + g.h);
    }
    return x0 === Infinity ? null : { x0, y0, x1, y1 };
  }

  fit() {
    if (!this.doc) return;
    const r = this.svg.getBoundingClientRect();
    const b = this.bounds();
    const v = this.doc.view;
    if (!b || !r.width) {
      v.x = 40;
      v.y = 40;
      v.k = 1;
    } else {
      const margin = 60;
      const k = clamp(Math.min((r.width - 2 * margin) / (b.x1 - b.x0), (r.height - 2 * margin - 60) / (b.y1 - b.y0)), 0.25, 1);
      v.k = k;
      v.x = Math.round((r.width - (b.x1 - b.x0) * k) / 2 - b.x0 * k);
      v.y = Math.round((r.height - 60 - (b.y1 - b.y0) * k) / 2 - b.y0 * k);
    }
    this.closeEditor(true);
    this.applyView();
    this.updateChrome();
  }

  // Sélectionne un nœud et l'amène au centre (depuis la liste d'erreurs). S'il se trouve dans le
  // cas masqué d'une condition, ce cas est affiché.
  focusNode(id) {
    const doc = this.doc;
    if (!doc?.node(id)) return;
    doc.reveal(id);
    this.select([id]);
    this.render();
    const o = this.pos.get(id);
    const g = this.geo.get(id) || { w: 40, h: 20 };
    const r = this.svg.getBoundingClientRect();
    const v = doc.view;
    v.x = r.width / 2 - (o.x + g.w / 2) * v.k;
    v.y = r.height / 2 - (o.y + g.h / 2) * v.k;
    this.applyView();
    emit('selection');
  }

  // Affiche un autre cadre d'une condition. C'est un réglage d'affichage : il ne s'annule pas.
  showFrame(node, frame) {
    this.closeEditor(true);
    node.props.shown = frame;
    this.doc.cleanSelection();   // ce qui vient d'être masqué n'est plus sélectionné
    this.render();
    emit('selection');
  }

  // ------------------------------------------------------------------------------------------
  // Taille des structures
  // ------------------------------------------------------------------------------------------

  // Place occupée par le contenu d'une structure, tous cadres confondus, marges comprises : 20 px
  // autour d'un bloc, 30 autour d'une structure (ses tunnels dépassent de son bord). En bas d'une
  // boucle, les bornes i et d'arrêt occupent les deux coins : ce qui se trouve au-dessus d'elles,
  // comme toute structure, s'arrête 50 px avant le bord ; davantage sous les colonnes de bornes
  // d'une boucle cadencée ou d'une gestion d'erreur (cornerReserve). null si la structure est vide.
  contentBox(node) {
    let all = null;
    for (const frame of node.frames) {
      const box = this.frameBox(node, frame);
      if (!box) continue;
      all = all ? { x0: Math.min(all.x0, box.x0), y0: Math.min(all.y0, box.y0), x1: Math.max(all.x1, box.x1), y1: Math.max(all.y1, box.y1) } : box;
    }
    return all;
  }

  // La même chose pour un seul cadre.
  frameBox(node, frame) {
    let x0 = Infinity;
    let y0 = Infinity;
    let x1 = -Infinity;
    let y1 = -Infinity;
    const reserve = cornerReserve(node);
    for (const c of frame.nodes) {
      const g = this.measure(c);
      const m = isStructure(c) ? 30 : 20;
      // Ce qui se trouve au-dessus d'une colonne de bornes s'arrête avant elle ; une structure, où
      // qu'elle soit, s'arrête avant la plus haute des deux.
      const over = Math.max(
        isStructure(c) ? Math.max(reserve.left, reserve.right) : 0,
        c.x < 40 ? reserve.left : 0,
        c.x + g.w > node.w - 40 ? reserve.right : 0);
      x0 = Math.min(x0, c.x - m);
      y0 = Math.min(y0, c.y - m);
      x1 = Math.max(x1, c.x + g.w + m);
      y1 = Math.max(y1, c.y + g.h + Math.max(over, m));
    }
    return x0 === Infinity ? null : { x0, y0, x1, y1 };
  }

  // Séquence à plat : largeur qu'il faut à la bande k pour contenir ses blocs.
  bandMin(node, k) {
    const box = this.frameBox(node, node.frames[k]);
    return Math.max(FRAME_MIN_W, box ? ceil10(box.x1 - frameStart(node, k)) : 0);
  }

  // Séquence à plat : chaque bande s'élargit pour contenir ses blocs, et repousse d'autant celles
  // qui la suivent, avec ce qu'elles contiennent. La largeur de la structure est celle de ses bandes.
  fitBands(node) {
    let oldStart = 0;
    let newStart = 0;
    for (const frame of node.frames) {
      let move = newStart - oldStart;   // repoussée par les bandes qui la précèdent
      let w = frame.w;
      const box = this.frameBox(node, frame);
      if (box) {
        // Un bloc qui dépasse à gauche de sa bande y est ramené.
        const extra = box.x0 + move < newStart ? ceil10(newStart - (box.x0 + move)) : 0;
        move += extra;
        w = Math.max(w, ceil10(box.x1 + move - newStart));
      }
      if (move) for (const c of frame.nodes) c.x += move;
      oldStart += frame.w;
      newStart += w;
      frame.w = w;
    }
    node.w = newStart;
  }

  // Séquence à plat dont la largeur vient d'être fixée d'un bloc : c'est sa dernière bande qui suit.
  syncBands(node) {
    if (!isFlat(node)) return;
    const last = node.frames[node.frames.length - 1];
    const others = node.frames.reduce((sum, frame) => sum + frame.w, 0) - last.w;
    last.w = Math.max(FRAME_MIN_W, node.w - others);
    node.w = others + last.w;
  }

  // Plus petite taille qui contient encore le contenu de tous les cadres et les bornes des bords.
  minSize(node) {
    if (isCode(node)) {
      const g = describeNode(node, this.ctx || this.context());   // et non le dernier dessin : ses broches viennent peut-être de changer
      return { w: g.minW, h: g.minH };
    }
    const box = this.contentBox(node);
    let w = Math.max(STRUCT_MIN_W, this.legendWidth(node) + 30, box ? box.x1 : 0);
    if (isFlat(node)) {
      // Le coin de redimensionnement ne déplace que le bord de la dernière bande.
      const last = node.frames.length - 1;
      w = Math.max(this.legendWidth(node) + 30, frameStart(node, last) + this.bandMin(node, last));
    }
    let hh = Math.max(minHeight(node), box ? box.y1 : 0);
    for (const t of node.tunnels) hh = Math.max(hh, t.y + 20);
    return { w: ceil10(w), h: ceil10(hh) };
  }

  // Largeur de la légende d'une structure : son titre et, pour une condition, le sélecteur de cas. Celle d'une
  // structure d'événements se coupe avant de la tenir large (legendMin, geometry.js).
  legendWidth(node) {
    const g = this.measure(node);
    return g.legendMin ?? g.legendFull;
  }

  // Fait entrer dans une structure les blocs voisins qu'elle recouvre (leur centre est dans son
  // cadre) : ce qui se voit à l'intérieur d'une structure lui appartient toujours. Leurs fils passent
  // par des tunnels, comme si on les y avait glissés un à un.
  absorb(node) {
    const doc = this.doc;
    const e = doc.entry(node.id);
    if (!e) return;
    const ids = [];
    for (const other of e.diagram.nodes) {
      if (other === node) continue;
      const g = this.measure(other);
      const cx = other.x + g.w / 2;
      const cy = other.y + g.h / 2;
      if (cx > node.x && cx < node.x + node.w && cy > node.y && cy < node.y + node.h) ids.push(other.id);
    }
    if (!ids.length) return;
    this.render();   // positions à jour, pour placer les tunnels en face des broches
    // Chaque bloc entre dans le cadre affiché ; pour une séquence à plat, dans la bande où est son centre.
    const byFrame = new Map();
    for (const id of ids) {
      const other = doc.node(id);
      const frame = frameAt(node, other.x + this.measure(other).w / 2 - node.x);
      byFrame.set(frame, [...(byFrame.get(frame) || []), id]);
    }
    for (const [frame, list] of byFrame) doc.reparent(list, { owner: node, frame }, (ep, dir) => this.pinAbs({ ...ep, dir })?.y, this.passHint());
    this.growToFit(node);
  }

  // Agrandit une structure pour qu'elle contienne tout son contenu, en gardant 20 px de marge. Vers
  // la gauche ou le haut, le contenu est décalé d'autant : rien ne bouge sur la feuille.
  growToFit(node) {
    const box = this.contentBox(node);
    if (!box) return;
    const before = { x: node.x, y: node.y, w: node.w, h: node.h };
    const left = box.x0 < 0 ? ceil10(-box.x0) : 0;
    const top = box.y0 < 0 ? ceil10(-box.y0) : 0;
    if (left || top) {
      node.x -= left;
      node.y -= top;
      node.w += left;
      node.h += top;
      for (const frame of node.frames) {
        for (const c of frame.nodes) {
          c.x += left;
          c.y += top;
        }
      }
      for (const t of node.tunnels) t.y += top;
      if (isFlat(node)) node.frames[0].w += left;
    }
    if (isFlat(node)) this.fitBands(node);
    else node.w = Math.max(node.w, ceil10(box.x1 + left));
    node.h = Math.max(node.h, ceil10(box.y1 + top));
    this.pushNeighbors(node, before);
  }

  // Une structure vient de s'agrandir : ses voisins s'écartent d'autant. Ce qui se trouvait au-delà
  // d'un bord reste au-delà de ce bord, sans que rien ne se retrouve recouvert.
  pushNeighbors(node, before) {
    const right = node.x + node.w - (before.x + before.w);
    const bottom = node.y + node.h - (before.y + before.h);
    const left = before.x - node.x;
    const top = before.y - node.y;
    if (right <= 0 && bottom <= 0 && left <= 0 && top <= 0) return;
    // Seul s'écarte ce que la structure agrandie viendrait recouvrir (pushAside).
    const items = this.neighborBoxes(node);
    placeAside(items, pushAside(items, before, node));
  }

  // Les autres blocs du diagramme de node, avec leur place et leur taille du moment.
  neighborBoxes(node) {
    return this.doc.entry(node.id).diagram.nodes.filter((n) => n !== node).map((n) => {
      const g = this.measure(n);
      return { n, x: n.x, y: n.y, w: g.w, h: g.h };
    });
  }

  // Agrandit, de l'intérieur vers l'extérieur, les structures qui contiennent un cadre modifié.
  // Chacune écarte ses voisins, ce qui peut demander à la suivante de s'agrandir à son tour.
  growChain(owner) {
    for (let n = owner; n; n = this.doc.entry(n.id)?.owner) this.growToFit(n);
  }

  // ------------------------------------------------------------------------------------------
  // Pointeur
  // ------------------------------------------------------------------------------------------

  bind() {
    const svg = this.svg;
    // Un clic ailleurs que sur la feuille (palette, barre d'outils…) abandonne le fil câblé au clic.
    document.addEventListener('pointerdown', (e) => {
      if (this.wiring && !svg.contains(e.target)) this.cancelWiring();
    }, true);
    svg.addEventListener('pointerdown', (e) => this.onDown(e));
    svg.addEventListener('pointermove', (e) => this.onMove(e));
    svg.addEventListener('pointerup', (e) => this.onUp(e));
    svg.addEventListener('pointercancel', () => this.cancelDrag());
    svg.addEventListener('pointerleave', () => {
      if (!this.drag) {
        this.mouse = null;
        if (this.armed) this.renderOverlay();
      }
    });
    svg.addEventListener('wheel', (e) => this.onWheel(e), { passive: false });
    svg.addEventListener('contextmenu', (e) => this.onContext(e));
    svg.addEventListener('dragover', (e) => {
      if (this.doc && e.dataTransfer.types.includes('application/x-filaire')) {
        e.preventDefault();
        e.dataTransfer.dropEffect = 'copy';
      }
    });
    svg.addEventListener('drop', (e) => this.onDrop(e));
    new ResizeObserver(() => this.applyView()).observe(svg);
  }

  capture(e) {
    try {
      this.svg.setPointerCapture(e.pointerId);
    } catch { /* pointeur déjà relâché */ }
  }

  cancelDrag() {
    const d = this.drag;
    this.drag = null;
    this.dropTarget = null;
    if (d?.moved && (d.type === 'move' || d.type === 'resize' || d.type === 'band')) {
      // Le geste avait ouvert une étape d'annulation : on revient à l'état qu'elle a mémorisé.
      this.doc.restore(this.doc.undoStack.pop());
    }
    if (d && this.doc) this.render();
  }

  onDown(e) {
    if (!this.doc) return;
    closeMenu();
    this.closeEditor(true);
    const doc = this.doc;
    const w = this.toWorld(e.clientX, e.clientY);
    this.mouse = w;

    if (e.button === 1 || (e.button === 0 && this.spaceDown)) {
      e.preventDefault();
      this.drag = { type: 'pan', cx: e.clientX, cy: e.clientY, vx: doc.view.x, vy: doc.view.y };
      this.svg.classList.add('panning');
      this.capture(e);
      return;
    }
    // Un fil câblé au clic suit la souris : un clic gauche le termine sur une broche, un bord ou un
    // fil, ou y pose un point d'ancrage ; le clic droit l'abandonne, sans ouvrir de menu.
    if (this.wiring) {
      if (e.button === 2) {
        this.cancelWiring();
        this.swallowMenu = true;
      } else if (e.button === 0) {
        e.preventDefault();
        this.wiringClick(e, w);
      }
      return;
    }
    if (e.button !== 0) return;

    // Un double-clic, c'est deux appuis de suite sur le même bloc, au même endroit : tout autre appui
    // sur la feuille entre les deux repart de zéro.
    const last = this.lastClick;
    this.lastClick = null;

    if (this.armed) {
      const item = this.armed;
      if (!e.shiftKey) this.disarm();
      this.addNode(item, w.x - 20, w.y - 10);
      return;
    }

    const switchEl = e.target.closest('.frame-switch');
    const chipEl = e.target.closest('.state-chip:not(.types)');
    const countEl = e.target.closest('.count-grip');
    const gripEl = e.target.closest('.band-grip');
    const resizeEl = e.target.closest('.resize');
    const pickEl = e.target.closest('.var-pick');
    const browseEl = e.target.closest('.path-pick');
    const pinEl = e.target.closest('.pin');
    // Un fil tiré dans une structure est dessiné dans l'élément de celle-ci : c'est lui qui est visé,
    // pas la structure qui l'entoure.
    const wireEl = e.target.closest('.wire');
    const nodeEl = wireEl ? null : e.target.closest('.node');
    const additive = e.shiftKey || e.ctrlKey || e.metaKey;

    if (switchEl) {
      // La flèche de gauche revient au cadre précédent ; le reste du sélecteur passe au suivant.
      const node = doc.node(switchEl.dataset.node);
      const count = node.frames.length;
      const step = e.target.closest('.switch-prev') ? count - 1 : 1;
      this.showFrame(node, (shownFrame(node) + step) % count);
      return;
    }

    if (chipEl) {
      // État d'une désactivation : un clic l'active ou la désactive. Selon une condition (0.25), il
      // ouvre la condition.
      const node = doc.node(chipEl.dataset.node);
      if (disableState(node) === 'macro') this.editCondition(node);
      else this.setDisableState(node, disableState(node) === 'off' ? 'on' : 'off');
      return;
    }

    if (countEl) {
      // Poignée d'un bloc au nombre d'entrées réglable : une entrée de plus ou de moins tous les 20 px
      // (un exemplaire du groupe tous les 20 px par entrée qu'il compte).
      const node = doc.node(countEl.dataset.node);
      const range = this.countRange(node);
      if (!range) return;
      this.select([node.id]);
      this.updateSelectionClasses();
      const had = hasItems(node) ? [...(node.props.items || [])] : node.props[REPEAT_PROP];
      this.drag = { type: 'count', node, sy: w.y, start: range.count, range, had, moved: false };
      this.capture(e);
      return;
    }

    if (gripEl) {
      // Trait de séparation d'une séquence à plat : il déplace le bord droit du cadre de gauche.
      const node = doc.node(gripEl.dataset.node);
      const band = Number(gripEl.dataset.band);
      this.select([node.id]);
      this.updateSelectionClasses();
      const later = node.frames.slice(band + 1).flatMap((frame) => frame.nodes).map((n) => ({ n, x: n.x }));
      const neighbors = this.neighborBoxes(node);
      this.drag = { type: 'band', node, band, sx: w.x, w0: node.frames[band].w, nodeW: node.w, min: this.bandMin(node, band), later, neighbors, moved: false };
      this.capture(e);
      return;
    }

    if (resizeEl) {
      const node = doc.node(resizeEl.dataset.node);
      this.select([node.id]);
      this.updateSelectionClasses();
      const neighbors = this.neighborBoxes(node);
      this.drag = { type: 'resize', node, sx: w.x, sy: w.y, w: node.w, h: node.h, min: this.minSize(node), neighbors, moved: false };
      this.capture(e);
      return;
    }

    if (pinEl) {
      this.startWire(pinEl, w, e);
      return;
    }

    if (browseEl && !additive) {
      // Le petit dossier d'une constante ou d'une variable qu'attend un chemin : le navigateur de fichiers.
      this.select([browseEl.dataset.node]);
      this.updateSelectionClasses();
      this.browsePathSoon(browseEl.dataset.node);
      return;
    }

    if (pickEl && !additive) {
      // Le chevron d'une variable : la liste des variables, sous le bloc ; celui d'une constante : les
      // valeurs qu'attend l'entrée où elle est câblée.
      this.select([pickEl.dataset.node]);
      this.updateSelectionClasses();
      if (pickEl.classList.contains('value-pick')) this.pickValueSoon(pickEl.dataset.node);
      else if (pickEl.classList.contains('macro-pick')) setTimeout(() => this.pickMacro(pickEl.dataset.node), 0);
      else this.pickVariableSoon(pickEl.dataset.node);
      return;
    }

    if (nodeEl) {
      const id = nodeEl.dataset.id;
      const now = performance.now();
      const isDouble = last && last.id === id && now - last.t < 400 && Math.hypot(e.clientX - last.x, e.clientY - last.y) < 6;
      if (isDouble && !additive) {
        // Différé : le clic en cours donne le focus à la feuille, ce qui refermerait aussitôt
        // le champ d'édition ouvert par activateNode.
        setTimeout(() => this.activateNode(id), 0);
        return;
      }
      this.lastClick = { id, t: now, x: e.clientX, y: e.clientY };
      const sel = doc.sel;
      if (additive) {
        if (sel.nodes.has(id)) {
          sel.nodes.delete(id);
        } else {
          // Une sélection tient dans un seul cadre : cliquer ailleurs en commence une autre.
          if (!doc.sameScope(doc.scopeOf(id), this.selectionScope())) this.select([]);
          doc.sel.nodes.add(id);
        }
      } else if (!sel.nodes.has(id)) {
        this.select([id]);
      }
      this.updateSelectionClasses();
      if (doc.sel.nodes.has(id)) {
        const ids = [...doc.sel.nodes];
        this.drag = {
          type: 'move', sx: w.x, sy: w.y, moved: false, id, additive,
          scope: doc.scopeOf(id), exclude: new Set(ids), target: null,
          items: ids.map((nid) => doc.node(nid)).filter(Boolean).map((n) => ({ n, x: n.x, y: n.y })),
        };
        this.capture(e);
      }
      return;
    }

    if (wireEl && (e.ctrlKey || e.metaKey) && !e.shiftKey) {
      // Ctrl+appui sur un fil : un nouveau fil en part, de ce point, avec la même source.
      this.startBranch(wireEl.dataset.id, w, e);
      return;
    }

    if (wireEl) {
      const id = wireEl.dataset.id;
      if (additive) {
        if (doc.sel.wires.has(id)) doc.sel.wires.delete(id);
        else doc.sel.wires.add(id);
      } else {
        this.select([], [id]);
        // Le segment saisi se déplacera si le pointeur bouge avant d'être relâché.
        const seg = e.target.closest('.seg');
        if (seg && this.lines.has(id)) {
          this.drag = { type: 'segment', id, seg: Number(seg.dataset.seg), sx: w.x, sy: w.y, moved: false, group: [] };
          this.capture(e);
        }
      }
      this.updateSelectionClasses();
      return;
    }

    // Fond de la feuille ou intérieur d'un cadre : rectangle de sélection dans ce cadre.
    const scope = this.scopeAt(w.x, w.y);
    const keep = additive && doc.sameScope(scope, this.selectionScope());
    if (!keep && (doc.sel.nodes.size || doc.sel.wires.size)) {
      this.select([]);
      this.updateSelectionClasses();
    }
    this.drag = { type: 'marquee', scope, x0: w.x, y0: w.y, x1: w.x, y1: w.y, base: new Set(doc.sel.nodes), baseWires: new Set(doc.sel.wires) };
    this.capture(e);
  }

  onMove(e) {
    if (!this.doc) return;
    const doc = this.doc;
    const w = this.toWorld(e.clientX, e.clientY);
    this.mouse = w;
    const d = this.drag;
    if (!d) {
      if (this.wiring) this.followWiring(e, w, this.wiring);
      else if (this.armed) this.renderOverlay();
      return;
    }
    switch (d.type) {
      case 'pan':
        doc.view.x = d.vx + (e.clientX - d.cx);
        doc.view.y = d.vy + (e.clientY - d.cy);
        this.applyView();
        break;
      case 'move': {
        const dx = w.x - d.sx;
        const dy = w.y - d.sy;
        if (!d.moved) {
          if (Math.hypot(dx, dy) * doc.view.k < 4) return;
          d.moved = true;
          doc.begin();
        }
        for (const it of d.items) {
          it.n.x = snap(it.x + dx);
          it.n.y = snap(it.y + dy);
        }
        // Le cadre d'arrivée est celui qui contient le centre du bloc saisi.
        const grabbed = doc.node(d.id);
        const g = this.measure(grabbed);
        const o = doc.origin(d.scope.owner);
        d.target = this.scopeAt(o.x + grabbed.x + g.w / 2, o.y + grabbed.y + g.h / 2, d.exclude);
        this.dropTarget = doc.sameScope(d.target, d.scope) ? null : (d.target.owner?.id || null);
        this.requestRender();
        break;
      }
      case 'count': {
        // Pendant le geste, seul le nombre d'exemplaires change : les fils d'une entrée retirée ne
        // tombent qu'au lâcher, si elle l'est toujours (voir onUp).
        const count = clamp(d.start + Math.round((w.y - d.sy) / (20 * d.range.per)), d.range.min, d.range.max);
        if (!d.moved) {
          if (count === d.start) return;
          d.moved = true;
          doc.begin();
        }
        this.applyCount(d.node, count, d.had);
        doc.touch();
        this.requestRender();
        break;
      }
      case 'resize': {
        if (!d.moved) {
          if (Math.hypot(w.x - d.sx, w.y - d.sy) * doc.view.k < 3) return;
          d.moved = true;
          doc.begin();
        }
        d.node.w = Math.max(d.min.w, snap(d.w + w.x - d.sx));
        d.node.h = Math.max(d.min.h, snap(d.h + w.y - d.sy));
        this.syncBands(d.node);
        // Ce que la structure agrandie viendrait recouvrir s'écarte, et revient si l'on réduit (pushAside).
        const from = { x: d.node.x, y: d.node.y, w: d.w, h: d.h };
        placeAside(d.neighbors, pushAside(d.neighbors, from, d.node));
        this.requestRender();
        break;
      }
      case 'band': {
        if (!d.moved) {
          if (Math.abs(w.x - d.sx) * doc.view.k < 3) return;
          d.moved = true;
          doc.begin();
        }
        const width = Math.max(d.min, snap(d.w0 + w.x - d.sx));
        const delta = width - d.w0;
        d.node.frames[d.band].w = width;
        d.node.w = d.nodeW + delta;
        // Les cadres suivants gardent leur contenu : il se déplace avec eux. Les voisins de droite s'écartent.
        for (const it of d.later) it.n.x = it.x + delta;
        const from = { x: d.node.x, y: d.node.y, w: d.nodeW, h: d.node.h };
        placeAside(d.neighbors, pushAside(d.neighbors, from, d.node));
        this.requestRender();
        break;
      }
      case 'marquee': {
        d.x1 = w.x;
        d.y1 = w.y;
        const x0 = Math.min(d.x0, d.x1);
        const y0 = Math.min(d.y0, d.y1);
        const x1 = Math.max(d.x0, d.x1);
        const y1 = Math.max(d.y0, d.y1);
        const diagram = doc.diagram(d.scope);
        const nodes = new Set(d.base);
        for (const n of diagram.nodes) {
          const g = this.geo.get(n.id);
          const o = this.pos.get(n.id);
          if (g && o && o.x < x1 && o.x + g.w > x0 && o.y < y1 && o.y + g.h > y0) nodes.add(n.id);
        }
        const wires = new Set(d.baseWires);
        for (const wire of diagram.wires) {
          if (nodes.has(wire.from[0]) && nodes.has(wire.to[0])) wires.add(wire.id);
        }
        doc.sel = { nodes, wires };
        for (const el of this.gDiagram.querySelectorAll('.node')) el.classList.toggle('selected', nodes.has(el.dataset.id));
        for (const el of this.gDiagram.querySelectorAll('.wire')) el.classList.toggle('selected', wires.has(el.dataset.id));
        this.renderOverlay();
        break;
      }
      case 'segment': {
        // Un segment se déplace en travers de sa direction, par pas de 5 : deux fils voisins se
        // rangent à mi-chemin de la grille des blocs. Glisser le long du segment ne fait rien.
        const delta = d.seg % 2 ? w.x - d.sx : w.y - d.sy;
        if (!d.moved) {
          if (Math.abs(delta) * doc.view.k < 3) return;
          d.moved = true;
          d.group = this.segmentGroup(d.id, d.seg, e.altKey);
          doc.begin();
        }
        for (const m of d.group) {
          const cotes = moveSegment(m.a, m.cotes, m.seg, snap(m.at + delta, 5));
          m.moved = cotes;
          m.wire.route = encodeRoute(m.a, cotes);
        }
        this.requestRender();
        break;
      }
      case 'wire': {
        if (!d.moved && Math.hypot(e.clientX - d.cx, e.clientY - d.cy) >= 4) d.moved = true;
        this.followWiring(e, w, d);
        break;
      }
      default:
    }
  }

  onUp(e) {
    const d = this.drag;
    this.drag = null;
    this.svg.classList.remove('panning');
    try {
      this.svg.releasePointerCapture(e.pointerId);
    } catch { /* rien à relâcher */ }
    if (!d || !this.doc) return;
    const doc = this.doc;
    if (d.type === 'move') {
      this.dropTarget = null;
      if (d.moved) {
        const ids = d.items.map((it) => it.n.id);
        if (d.target && !doc.sameScope(d.target, d.scope)) {
          this.render();   // positions à jour, pour placer les tunnels en face des broches
          this.tellLost(doc.reparent(ids, d.target, (ep, dir) => this.pinAbs({ ...ep, dir })?.y, this.passHint()));
        }
        for (const it of d.items) if (isStructure(it.n)) this.absorb(it.n);
        this.growChain(doc.scopeOf(ids[0]).owner);
        doc.commit();
        emit('selection');
      } else if (!d.additive && (doc.sel.nodes.size > 1 || doc.sel.wires.size)) {
        // Simple clic sur un bloc d'une sélection multiple : il devient la seule sélection.
        this.select([d.id]);
        this.updateSelectionClasses();
      }
    } else if (d.type === 'count') {
      if (d.moved) {
        const range = this.countRange(d.node);
        if (range.count === d.start) {
          // Revenu au nombre de départ : rien n'a changé, rien à enregistrer ni à annuler.
          if (hasItems(d.node)) d.node.props.items = d.had;
          else if (d.had === undefined) delete d.node.props[REPEAT_PROP];
          else d.node.props[REPEAT_PROP] = d.had;
          doc.undoStack.pop();
          doc.touch();
          this.render();
        } else {
          const lost = hasItems(d.node) ? doc.setItems(d.node, d.node.props.items)
            : doc.setRepeat(d.node, this.repeatDef(d.node), range.count - range.fixed);
          this.growChain(doc.entry(d.node.id).owner);
          doc.commit();
          this.tellDropped(lost);
        }
        emit('selection');
      }
    } else if (d.type === 'resize' || d.type === 'band') {
      if (d.moved) {
        this.growChain(doc.entry(d.node.id).owner);
        doc.commit();
      }
    } else if (d.type === 'marquee') {
      this.renderOverlay();
      emit('selection');
    } else if (d.type === 'segment') {
      if (d.moved) {
        // Les coudes devenus inutiles disparaissent ; un tracé ramené à une ligne droite redevient
        // automatique. Un segment reposé là où il était ne change rien : ni tracé choisi, ni
        // modification à enregistrer.
        let changed = false;
        for (const m of d.group) {
          const cotes = simplifyRoute(m.a, m.moved);
          if (cotes.length === m.cotes.length && cotes.every((c, k) => Math.abs(c - m.cotes[k]) < 0.5)) {
            if (m.route) m.wire.route = m.route;
            else delete m.wire.route;
            continue;
          }
          changed = true;
          if (cotes.length) m.wire.route = encodeRoute(m.a, cotes);
          else delete m.wire.route;
        }
        if (changed) {
          doc.commit();
        } else {
          doc.undoStack.pop();
          this.render();
          emit('selection');   // la fiche, si elle s'est dessinée pendant le geste, montrait ce tracé
        }
      }
    } else if (d.type === 'wire') {
      d.alt = e.altKey;
      // Un simple clic sur une broche (ou un Ctrl+clic sur un fil) : le fil suit la souris, et le clic
      // suivant le termine ou y pose un point d'ancrage.
      if (!d.moved && !d.target && !d.edge && !d.wireTarget) {
        this.wiring = d;
        this.renderOverlay();
        return;
      }
      this.finishWire(d);
    }
  }

  // Fils qui se déplacent avec le segment « seg » du fil « id » : lui-même, et ceux de la même
  // sortie qui suivent ce tronçon. Des fils qui partent ensemble puis se séparent sont dessinés les
  // uns sur les autres tant qu'ils vont du même pas : le tronçon commun se déplace d'un bloc.
  // alone (Alt maintenue) : seul le fil saisi se déplace, pour le détacher du tronçon commun.
  // Renvoie [{ wire, a, cotes, route, seg, at }] : le fil, ses broches, son tracé de départ (les cotes
  // dessinées, et ce qui était enregistré), le numéro de son segment et la cote de celui-ci.
  segmentGroup(id, seg, alone = false) {
    const line = this.lines.get(id);
    const [p, q] = [line.pts[seg], line.pts[seg + 1]];
    const vertical = seg % 2 === 1;
    const at = vertical ? p[0] : p[1];
    const lo = vertical ? Math.min(p[1], q[1]) : Math.min(p[0], q[0]);
    const hi = vertical ? Math.max(p[1], q[1]) : Math.max(p[0], q[0]);
    const group = [];
    for (const wire of line.diagram.wires) {
      const other = this.lines.get(wire.id);
      if (!other || other.net !== line.net || other.diagram !== line.diagram) continue;
      let found = wire.id === id ? seg : -1;
      for (let k = seg % 2; !alone && found < 0 && k + 1 < other.pts.length; k += 2) {
        const [u, v] = [other.pts[k], other.pts[k + 1]];
        const level = vertical ? u[0] : u[1];
        const from = vertical ? Math.min(u[1], v[1]) : Math.min(u[0], v[0]);
        const to = vertical ? Math.max(u[1], v[1]) : Math.max(u[0], v[0]);
        if (Math.abs(level - at) < 0.5 && Math.min(to, hi) - Math.max(from, lo) > 0.5) found = k;
      }
      if (found >= 0) group.push({ wire, a: other.a, cotes: other.cotes.slice(), route: wire.route, seg: found, at, moved: other.cotes.slice() });
    }
    return group;
  }

  onWheel(e) {
    if (!this.doc) return;
    e.preventDefault();
    const r = this.svg.getBoundingClientRect();
    const unit = e.deltaMode === 1 ? 0.05 : 0.0016;
    this.zoomAt(e.clientX - r.left, e.clientY - r.top, this.doc.view.k * Math.exp(-e.deltaY * unit));
  }

  // ------------------------------------------------------------------------------------------
  // Câblage
  // ------------------------------------------------------------------------------------------

  // Fil qui arrive sur une destination, dans le cadre où elle se câble. La borne d'une séquence à
  // plat sert tous ses cadres : le fil est dans l'un d'eux, que l'extrémité retient (ep.frame).
  wireInto(ep) {
    const arrives = (x) => x.to[0] === ep.node && x.to[1] === ep.pin;
    const node = this.doc.node(ep.node);
    if (ep.side === 'inner' && ep.frame === undefined && isFlat(node)) {
      for (const [k, frame] of node.frames.entries()) {
        const wire = frame.wires.find(arrives);
        if (wire) {
          ep.frame = k;
          return wire;
        }
      }
      return null;
    }
    return this.doc.diagram(this.doc.endpointScope(ep)).wires.find(arrives) || null;
  }

  // Un fil part d'une broche. Le pointeur enfoncé, il se tire jusqu'à une autre ; relâché sans avoir
  // bougé, il suit la souris jusqu'au clic suivant (voir wiringClick).
  startWire(pinEl, w, e) {
    const origin = this.pinOf(pinEl);
    let from = origin;
    let detached = null;
    let detachedFrom = null;
    if (from.dir === 'in') {
      // Tirer depuis une entrée déjà câblée : on décroche le fil pour le rebrancher ailleurs.
      const existing = this.wireInto(from);
      if (existing) {
        detached = existing;
        detachedFrom = from;
        from = this.endOf(existing.from, 'out', this.doc.endpointScope(from));
      }
    }
    this.drag = this.newWire({ from, origin, detached, detachedFrom }, w, e);
    this.capture(e);
    if (detached) this.render();
    else this.renderOverlay();
  }

  // Un fil part d'un point d'un autre fil, avec la même source : un branchement (Ctrl+clic sur le fil,
  // ou son menu). Son tracé suivra celui de l'autre fil jusqu'à ce point.
  startBranch(wireId, w, e, sticky = false) {
    const doc = this.doc;
    const entry = doc.wireEntry(wireId);
    const line = this.lines.get(wireId);
    if (!entry || !line?.pts) return;
    const pts = line.pts.map(([x, y]) => [x + line.ox, y + line.oy]);
    const near = nearestOnPath(pts, w.x, w.y);
    if (!near) return;
    const from = this.endOf(entry.wire.from, 'out', { owner: entry.owner, frame: entry.frame });
    const cut = { ...near, prefix: pts.slice(0, near.seg + 1) };
    const d = this.newWire({ from, origin: null, branch: { wire: wireId, cut } }, w, e);
    if (sticky) {
      this.wiring = d;
    } else {
      this.drag = d;
      this.capture(e);
    }
    this.renderOverlay();
  }

  newWire(fields, w, e) {
    return {
      type: 'wire', doc: this.doc, detached: null, detachedFrom: null, branch: null, ...fields,
      x: w.x, y: w.y, cx: e?.clientX ?? 0, cy: e?.clientY ?? 0, moved: false,
      target: null, edge: null, apart: null, wireTarget: null, anchors: [], visited: new Set(),
    };
  }

  // Le fil en cours : tiré, pointeur enfoncé, ou câblé au clic.
  liveWire() {
    return this.drag?.type === 'wire' ? this.drag : this.wiring;
  }

  // Le pointeur bouge pendant qu'un fil se câble : ce qu'il vise.
  followWiring(e, w, d) {
    d.x = w.x;
    d.y = w.y;
    d.alt = e.altKey;
    d.target = this.pinUnder(e.clientX, e.clientY, d.from);
    d.apart = d.target ? null : this.apartUnder(e.clientX, e.clientY, d.from);
    d.edge = d.target ? null : this.edgeUnder(e.clientX, e.clientY, d.from);
    d.wireTarget = d.target || d.edge ? null : this.wireUnder(e.clientX, e.clientY, w, d);
    if (!d.anchors.length && !d.branch) this.trackThrough(d, w);
    this.renderOverlay();
  }

  // Clic pendant qu'un fil suit la souris : sur une broche, un bord ou un fil où il peut aboutir, il
  // s'y termine ; sur la broche d'où il part, il est abandonné ; sur une autre broche de même sens,
  // un nouveau fil part d'elle ; ailleurs, le clic pose un point d'ancrage par où le fil passera.
  wiringClick(e, w) {
    const d = this.wiring;
    this.followWiring(e, w, d);
    const pinEl = e.target.closest?.('.pin');
    const ep = pinEl && this.svg.contains(pinEl) ? this.pinOf(pinEl) : null;
    if (ep && d.origin && sameEnd(ep, d.origin)) {
      this.cancelWiring();    // la broche d'où il part (ou, décroché, celle où il était) : rien ne change
      return;
    }
    if (d.target || d.edge || d.wireTarget) {
      d.alt = e.altKey;
      this.wiring = null;
      this.finishWire(d);
      return;
    }
    if (d.apart) {
      this.tellApart(d.apart);
      return;
    }
    if (ep) {
      this.cancelWiring();
      this.startWire(pinEl, w, e);
      return;
    }
    this.addAnchor(d, w);
  }

  // Un point d'ancrage : le fil y passera, en tournant. Sur la grille des blocs, pour qu'un fil
  // ancré à la hauteur d'une broche y arrive droit.
  addAnchor(d, w) {
    const p = [snap(w.x), snap(w.y)];
    const last = d.anchors[d.anchors.length - 1];
    if (last && last[0] === p[0] && last[1] === p[1]) return;    // un double-clic ne pose qu'un point
    if (d.anchors.length >= MAX_ANCHORS) {
      toast(`Un fil passe par ${MAX_ANCHORS} points d'ancrage au plus : cliquez sur une broche pour le terminer.`, 'info', 5000);
      return;
    }
    d.anchors.push(p);
    d.visited.clear();    // un tracé choisi ne traverse pas de structure
    this.renderOverlay();
  }

  // Retour arrière : le dernier point d'ancrage s'en va.
  dropAnchor() {
    const d = this.wiring;
    if (!d) return;
    d.anchors.pop();
    this.renderOverlay();
  }

  // Suppr : un fil décroché d'une entrée est supprimé ; un fil nouveau, abandonné.
  deleteWiring() {
    const d = this.wiring;
    if (!d?.detached || d.doc !== this.doc || !this.doc.wireEntry(d.detached.id)) {
      this.cancelWiring();
      return;
    }
    this.wiring = null;
    this.doc.change(() => this.doc.removeWires([d.detached.id]));
  }

  // Échap, clic droit : le fil en cours est abandonné ; celui qu'on avait décroché reste en place.
  cancelWiring() {
    const d = this.wiring;
    if (!d) return;
    this.wiring = null;
    for (const el of this.gDiagram.querySelectorAll('.k-structure.through')) el.classList.remove('through');
    if (d.detached && this.doc === d.doc) this.render();
    else this.renderOverlay();
  }

  // D'où part le tracé du fil en cours, et dans quelle direction : la broche, à l'horizontale ; ou le
  // point de branchement, perpendiculairement au fil d'où il part.
  wiringStart(d) {
    if (d.branch) {
      const c = d.branch.cut;
      return { x: c.x, y: c.y, dir: c.dir === 'h' ? 'v' : 'h' };
    }
    const p = this.pinAbs(d.from);
    return p ? { x: p.x, y: p.y, dir: 'h' } : null;
  }

  // Bout où le fil en cours aboutirait, pour le dernier coude : la broche visée (abordée du côté où
  // elle se câble), le point d'un fil, le bord d'une structure.
  wiringEnd(d, x, y, onEdge) {
    if (d.wireTarget) {
      const c = d.wireTarget.cut;
      return { x: c.x, y: c.y, dir: c.dir === 'h' ? 'v' : 'h' };
    }
    if (d.target || onEdge) return { x, y, dir: 'h', from: d.from.dir === 'out' ? 'left' : 'right' };
    return null;
  }

  // Tracé SVG du fil en cours, de son départ au point (x, y) : la broche ou le bord visés, ou le
  // pointeur. Sans point d'ancrage, le fil tiré pointeur enfoncé se trace comme il se tracera seul ;
  // le fil câblé au clic montre le coude que le prochain clic poserait.
  wiringPath(d, from, x, y, onEdge) {
    const end = this.wiringEnd(d, x, y, onEdge);
    if (!d.anchors.length && !d.branch && !d.wireTarget && (end || d !== this.wiring)) {
      return d.from.dir === 'out' ? wirePath(from.x, from.y, x, y) : wirePath(x, y, from.x, from.y);
    }
    const start = this.wiringStart(d);
    const pts = [[start.x, start.y]];
    let dir = start.dir;
    for (const [ax, ay] of d.anchors) dir = legTo(pts, dir, ax, ay);
    if (end) finishTo(pts, dir, end);
    else legTo(pts, dir, snap(x), snap(y));
    return polylinePath(pts);
  }

  // Tracé choisi par les points d'ancrage (et le branchement) du fil que l'on vient de terminer, de
  // la source « out » à la destination « inp » : { a, cotes } dans le repère de la feuille, ou null
  // s'il se trace seul, ou si ce tracé ne tient pas dans les cotes d'un fil.
  // a, b : positions de la source et de la destination ; end : celle du bout où le fil a abouti.
  anchoredRoute(d, a, b, end) {
    if (!d.anchors.length && !d.branch && !d.wireTarget) return null;
    const start = this.wiringStart(d);
    if (!a || !b || !start || !end) return null;
    const pts = [[start.x, start.y]];
    let dir = start.dir;
    for (const [x, y] of d.anchors) dir = legTo(pts, dir, x, y);
    finishTo(pts, dir, this.wiringEnd(d, end.x, end.y, true));
    // Tiré depuis une entrée, le tracé est retourné ; un branchement suit l'autre fil depuis la source.
    let full = d.from.dir === 'out' ? pts : pts.reverse();
    const cut = d.branch?.cut || d.wireTarget?.cut;
    if (cut) full = [...cut.prefix, ...full];
    const ends = { x1: a.x, y1: a.y, x2: b.x, y2: b.y };
    const cotes = pointsToCotes(ends, full);
    return cotes ? { a: ends, cotes } : null;
  }

  // Fil sous le pointeur, sur lequel le fil en cours peut aboutir. Tiré depuis une entrée, il prend
  // la source de ce fil et s'en détache au point visé (mode « tap » : { id, mode, source, cut }).
  // Portant une source (tiré depuis une sortie, décroché d'une entrée, ou branché sur un autre fil), il
  // donne cette source au fil visé, à partir du point visé : l'entrée où il arrive la reçoit, et
  // celles des fils de la même sortie qui passent par ce point aussi (mode « feed » : { id, mode,
  // cut, taken }, taken listant ces fils et la fin de leur tracé, du point visé à leur entrée).
  wireUnder(clientX, clientY, w, d) {
    const el = document.elementFromPoint(clientX, clientY)?.closest?.('.wire');
    if (!el || !this.svg.contains(el)) return null;
    const id = el.dataset.id;
    const entry = this.doc.wireEntry(id);
    const line = this.lines.get(id);
    if (!entry || !line?.pts || id === d.detached?.id || id === d.branch?.wire) return null;
    const scope = { owner: entry.owner, frame: entry.frame };
    const source = this.endOf(entry.wire.from, 'out', scope);
    const pts = line.pts.map(([x, y]) => [x + line.ox, y + line.oy]);
    const near = nearestOnPath(pts, w.x, w.y);
    if (!near) return null;
    const cut = { ...near, prefix: pts.slice(0, near.seg + 1) };
    if (d.from.dir === 'in' && !d.detached) {
      return this.doc.route(source, d.from) ? { id, mode: 'tap', source, cut } : null;
    }
    if (d.from.dir !== 'out' || sameEnd(source, d.from)) return null;   // sa propre source : un point d'ancrage
    const taken = this.wiresThrough(entry, near).filter((t) => this.doc.route(d.from, t.inp));
    return taken.length ? { id, mode: 'feed', cut, taken } : null;
  }

  // Fils de la même sortie que le fil « entry » dont le tracé passe par le point p : { wire, inp,
  // suffix }, suffix allant de p à leur entrée. Les fils d'une sortie se suivent jusqu'à ce qu'ils se
  // séparent : ceux qui passent par p sont ceux qui le traversent, en aval.
  wiresThrough(entry, p) {
    const scope = { owner: entry.owner, frame: entry.frame };
    const out = [];
    for (const wire of this.doc.diagram(scope).wires) {
      if (wire.from[0] !== entry.wire.from[0] || wire.from[1] !== entry.wire.from[1]) continue;
      const line = this.lines.get(wire.id);
      if (!line?.pts) continue;
      const pts = line.pts.map(([x, y]) => [x + line.ox, y + line.oy]);
      for (let k = 0; k + 1 < pts.length; k++) {
        const [x1, y1] = pts[k];
        const [x2, y2] = pts[k + 1];
        const on = (y1 === y2 && p.y === y1 && p.x >= Math.min(x1, x2) && p.x <= Math.max(x1, x2))
          || (x1 === x2 && p.x === x1 && p.y >= Math.min(y1, y2) && p.y <= Math.max(y1, y2));
        if (!on) continue;
        out.push({ wire, inp: this.endOf(wire.to, 'in', scope), suffix: [[p.x, p.y], ...pts.slice(k + 1)] });
        break;
      }
    }
    return out;
  }

  // Ce fil ne se pose pas entre ces deux cadres : on dit pourquoi.
  tellApart({ owner, from, to }) {
    toast(owner.type === 'sequence'
      ? `Un fil ne remonte pas vers un cadre précédent : le cadre ${to + 1} s'exécute avant le cadre ${from + 1}.`
      : owner.type === 'case' ? 'Deux cas d\'une condition ne se relient pas par un fil : un seul s\'exécute.'
        : owner.type === 'specialize' ? 'Deux cadres d\'une spécialisation ne se relient pas par un fil : un appel n\'en garde qu\'un.'
        : owner.type === 'event' ? 'Deux cadres d\'une structure d\'événements ne se relient pas par un fil : un seul s\'exécute à chaque événement.'
        : owner.type === 'try' ? 'Les cadres d\'une gestion d\'erreur ne se relient pas par un fil : ce qu\'ils partagent entre par un tunnel, ou passe par une variable.'
          : 'Les deux cadres d\'une désactivation ne se relient pas par un fil : un seul s\'exécute.', 'error');
  }

  // Broche sous le pointeur, si un fil peut la relier à la broche de départ (au besoin en traversant
  // des bords de structures, où des tunnels seront créés).
  pinUnder(clientX, clientY, from) {
    const el = document.elementFromPoint(clientX, clientY)?.closest?.('.pin');
    if (!el || !this.svg.contains(el)) return null;
    const t = this.pinOf(el);
    if (t.dir === from.dir) return null;
    return this.doc.route(from.dir === 'out' ? from : t, from.dir === 'out' ? t : from) ? t : null;
  }

  // Ce qui empêche le fil en cours d'aboutir à la broche survolée, quand elle est dans un autre cadre
  // de la même structure : { owner, from, to } (voir Doc.siblingFrames). Au lâcher, on dit pourquoi.
  apartUnder(clientX, clientY, from) {
    const el = document.elementFromPoint(clientX, clientY)?.closest?.('.pin');
    if (!el || !this.svg.contains(el)) return null;
    const t = this.pinOf(el);
    if (t.dir === from.dir) return null;
    return this.doc.siblingFrames(from.dir === 'out' ? from : t, from.dir === 'out' ? t : from);
  }

  // Bord de structure sous le pointeur, pendant qu'un fil est tiré : { node, kind }. Relâché là, le
  // fil y pose un tunnel : d'entrée pour une source venue du dehors ou une destination placée dedans,
  // de sortie pour une source placée dedans ou une destination restée dehors.
  edgeUnder(clientX, clientY, from) {
    const el = document.elementFromPoint(clientX, clientY)?.closest?.('.grab');
    const id = el && this.svg.contains(el) ? el.closest('.node')?.dataset.id : null;
    const node = id ? this.doc.node(id) : null;
    if (!node || !isStructure(node)) return null;
    // Une structure ne s'alimente pas elle-même par l'extérieur.
    if (from.node === node.id && from.side !== 'inner') return null;
    const inside = from.node === node.id || this.doc.chain(this.doc.endpointScope(from)).some((sc) => sc.owner === node);
    return { node, kind: (from.dir === 'out') === inside ? 'out' : 'in', inside };
  }

  // Pendant qu'un fil est tiré : retient les structures du diagramme de départ dans lesquelles le
  // pointeur est passé. Relâché sur une broche de ce même diagramme, le fil les traversera (voir
  // throughList). Revenir en deçà du bord par lequel on y est entré les oublie.
  trackThrough(d, w) {
    const doc = this.doc;
    const home = doc.chain(doc.endpointScope(d.from));
    const here = doc.chain(this.scopeAt(w.x, w.y));
    const within = home.every((sc, k) => here[k]?.owner === sc.owner && here[k].frame === sc.frame);
    const under = within ? here[home.length]?.owner : null;
    if (under && under.id !== d.from.node) d.visited.add(under.id);
    for (const id of [...d.visited]) {
      const o = this.pos.get(id);
      const node = doc.node(id);
      if (!o || !node || (d.from.dir === 'out' ? w.x < o.x - 6 : w.x > o.x + node.w + 6)) d.visited.delete(id);
    }
  }

  // Structures que traverse un fil tiré d'une source placée en « a » à une destination placée en « b »,
  // dans le cadre « scope » : celles de ce cadre où le pointeur est passé (visited) et qui tiennent
  // entre les deux, la source à gauche de leur bord gauche et la destination à droite de leur bord
  // droit, puisqu'un tunnel entre à gauche et sort à droite. De gauche à droite ; de deux structures
  // qui se recouvrent en largeur, la première reste. skip : les nœuds des deux broches.
  throughList(visited, scope, a, b, skip = []) {
    const doc = this.doc;
    if (!visited?.size || !a || !b) return [];
    const list = [];
    for (const id of visited) {
      const node = doc.node(id);
      const o = this.pos.get(id);
      if (!node || !o || skip.includes(id) || !doc.sameScope(doc.scopeOf(id), scope)) continue;
      if (a.x <= o.x && o.x + node.w <= b.x) list.push({ node, x: o.x });
    }
    list.sort((p, q) => p.x - q.x);
    let edge = -Infinity;
    return list.filter((it) => {
      if (it.x < edge) return false;
      edge = it.x + it.node.w;
      return true;
    }).map((it) => it.node);
  }

  // Ce que le fil en cours traverserait s'il était relâché maintenant : sur la broche visée, ou à
  // défaut là où se trouve le pointeur. Alt maintenue : rien, le fil passe derrière les structures.
  throughPreview(d, from, at) {
    if (d.alt || d.edge || !d.visited.size || d.anchors.length || d.branch || d.wireTarget) return [];
    const doc = this.doc;
    const scope = doc.endpointScope(d.from);
    if (d.target && !doc.sameScope(scope, doc.endpointScope(d.target))) return [];
    const skip = [d.from.node, d.target?.node];
    return d.from.dir === 'out' ? this.throughList(d.visited, scope, from, at, skip) : this.throughList(d.visited, scope, at, from, skip);
  }

  // Le fil a été relâché sur le bord d'une structure : un tunnel s'y pose, à cette hauteur, et le fil
  // s'y arrête. Le tunnel reste même si rien ne le prolonge de l'autre côté du bord : c'est la façon
  // de faire entrer ou sortir une valeur à la main, pour la reprendre ensuite d'un autre fil.
  finishOnEdge(d) {
    const doc = this.doc;
    const { node, kind, inside } = d.edge;
    const a = this.pinAbs(d.from);
    const top = this.pos.get(node.id).y;
    // La face du tunnel où le fil arrive, et le cadre où il se câble si c'est la face intérieure.
    const frame = inside ? (d.from.node === node.id ? d.from.frame : doc.chain(doc.endpointScope(d.from)).find((sc) => sc.owner === node)?.frame)
      : undefined;
    // Sur une boucle For, les choix habituels : une sortie réunit ses valeurs en tableau, sauf celle
    // qui ne fait que traverser la boucle ; une entrée indexe le tableau qu'elle reçoit.
    const fromTunnel = d.from.side === 'inner' && d.from.node === node.id ? node.tunnels.find((t) => t.id === d.from.pin) : null;
    const through = fromTunnel?.kind === 'in' && fromTunnel.mode !== 'index';
    const indexing = node.type === 'for' && d.from.dir === 'out' && (kind === 'out' ? !through : rankOf(a?.type) >= 1);
    doc.begin();
    if (d.detached) doc.removeWires([d.detached.id]);
    const tunnel = doc.addTunnel(node, kind, d.y - top, indexing);
    const end = { node: node.id, pin: tunnel.id, side: inside ? 'inner' : 'outer', frame, dir: d.from.dir === 'out' ? 'in' : 'out' };
    const hint = {
      srcY: d.from.dir === 'out' ? a?.y : top + tunnel.y, dstY: d.from.dir === 'out' ? top + tunnel.y : a?.y,
      srcType: d.from.dir === 'out' ? a?.type : undefined, typeOf: (ep) => this.pinAbs({ ...ep, dir: 'out' })?.type,
      literal: true, plain: true, ...this.passHint(),
    };
    const made = d.from.dir === 'out' ? doc.connect(d.from, end, hint) : doc.connect(end, d.from, hint);
    if (made) {
      // Le tracé choisi mène au tunnel, quand le fil y va tout droit depuis sa broche.
      const t = { x: this.pos.get(node.id).x + (kind === 'in' ? 0 : node.w), y: top + tunnel.y };
      const direct = d.from.dir === 'out' ? made.from[0] === d.from.node && made.from[1] === d.from.pin
        : made.to[0] === d.from.node && made.to[1] === d.from.pin && made.from[0] === node.id && made.from[1] === tunnel.id;
      const route = direct && !inside ? (d.from.dir === 'out' ? this.anchoredRoute(d, a, t, t) : this.anchoredRoute(d, t, a, t)) : null;
      if (route?.cotes.length) made.route = encodeRoute(route.a, route.cotes);
      doc.commit();
      return;
    }
    // Rien n'a pu être posé : le document retrouve l'état d'avant le geste, sans rien à annuler.
    doc.restore(doc.undoStack.pop());
    this.render();
    toast('Ce fil ne peut pas aboutir à ce bord.', 'error');
  }

  finishWire(d) {
    const doc = this.doc;
    if (doc !== d.doc) return;   // le VI affiché a changé entre-temps
    if (!d.target && d.edge) {
      this.finishOnEdge(d);
      return;
    }
    if (!d.target && d.wireTarget?.mode === 'feed') {
      this.finishFeed(d);
      return;
    }
    if (d.target || d.wireTarget) {
      // Branché sur un fil : la destination prend la source de ce fil.
      const other = d.target || d.wireTarget.source;
      const out = d.from.dir === 'out' ? d.from : other;
      const inp = d.from.dir === 'out' ? other : d.from;
      const back = d.detachedFrom;
      if (back && back.node === inp.node && back.pin === inp.pin && back.side === inp.side && !d.anchors.length && sameEnd(out, d.from)) {
        this.render();   // reposé là où il était
        return;
      }
      const a = this.pinAbs(out);
      const b = this.pinAbs(inp);
      const hint = {
        srcY: a?.y, dstY: b?.y, srcType: a?.type, dstType: b?.declared ?? b?.type,
        typeOf: (ep) => this.pinAbs({ ...ep, dir: 'out' })?.type,
        literal: true,
        ...this.passHint(),
      };
      // Le pointeur est passé dans des structures posées entre les deux broches : le fil les traverse.
      // Un tracé choisi (points d'ancrage, branchement) ne traverse rien : il passe où on l'a mené.
      const scope = doc.endpointScope(out);
      const chosen = d.anchors.length || d.branch || d.wireTarget;
      const through = chosen || d.alt || !doc.sameScope(scope, doc.endpointScope(inp)) ? [] : this.throughList(d.visited, scope, a, b, [out.node, inp.node]);
      const reached = d.target ? this.pinAbs(d.target) : d.wireTarget?.cut;
      const route = this.anchoredRoute(d, a, b, reached);
      doc.change(() => {
        if (d.detached) doc.removeWires([d.detached.id]);
        const made = through.length ? doc.thread(out, inp, through, hint) : doc.connect(out, inp, hint);
        // Le tracé choisi vaut pour un fil qui va tout droit de la source à la destination, dans un
        // même cadre ; celui qui franchit des bords se trace seul, tunnel après tunnel.
        if (made && route?.cotes.length && made.from[0] === out.node && made.from[1] === out.pin) made.route = encodeRoute(route.a, route.cotes);
        // Câbler le sélecteur d'une condition lui donne la nature de ce qu'il reçoit, et ses cas
        // suivent, tant que rien de ce qui y a été saisi ne s'y perd. Sinon l'erreur de type le dit,
        // et le réglage se fait dans les propriétés.
        // Une énumération du projet (0.39) : la condition aiguille sur elle, un cas par valeur.
        const target = made && inp.pin === 'sel' && inp.side !== 'inner' ? doc.node(inp.node) : null;
        const base = rankOf(a?.type) === 0 ? splitType(a?.type).base : null;
        const named = base && isEnum(base) ? base : null;
        const kind = named ? 'enum' : base === 'bool' || base === 'string' ? base : isIntBase(base) || isFloatBase(base) ? 'int' : null;
        if (target?.type === 'case' && kind && (kind !== caseKind(target) || (named && target.props.type !== named)) && !doc.caseKindLoses(target, kind, named)) {
          doc.setCaseKind(target, kind, named);
        }
        // Un objet câblé sur « Méthode », « Propriétés » ou « Détruire » (0.42) : le nœud prend sa classe, comme le nœud
        // Invoke de LabVIEW prend celle de sa référence. Sa méthode et ses lignes suivent, par leur nom.
        const fed = made && inp.pin === 'o' && inp.side !== 'inner' ? doc.node(inp.node) : null;
        const fedClass = rankOf(a?.type) === 0 && isObject(a?.type) ? splitType(a.type).base : null;
        if (fed && fedClass && ['invoke', 'objprop', 'delete'].includes(fed.type) && fed.props.type !== fedClass) {
          const props = this.classPropsFor(fed, fedClass);
          const def = classDef({ ...fed, props }, projectTypes(doc.project), proj(doc.project).analysis, projectInfo(doc.project)?.members);
          doc.setMember(fed, props, { ins: new Set((def?.inputs || []).map((p) => p.id)), outs: new Set((def?.outputs || []).map((p) => p.id)) });
        }
      });
    } else if (d.apart) {
      // Ce fil ne se pose pas : on dit pourquoi. Un fil décroché pour l'occasion retrouve sa place.
      this.tellApart(d.apart);
      this.render();
    } else if (d.detached) {
      doc.change(() => doc.removeWires([d.detached.id]));
    } else {
      this.render();
    }
  }

  // Une source posée sur un fil : les entrées des fils qui passent par le point visé la reçoivent,
  // comme si l'on avait câblé jusqu'à chacune (le fil qu'elles avaient s'en va). Chaque nouveau fil
  // suit le tracé choisi jusqu'au point visé, puis celui du fil qu'il remplace.
  finishFeed(d) {
    const doc = this.doc;
    const out = d.from;
    const a = this.pinAbs(out);
    const start = this.wiringStart(d);
    const { cut, taken } = d.wireTarget;
    let head = null;
    if (a && start) {
      head = [[start.x, start.y]];
      let dir = start.dir;
      for (const [x, y] of d.anchors) dir = legTo(head, dir, x, y);
      finishTo(head, dir, this.wiringEnd(d, cut.x, cut.y, true));
      if (d.branch) head = [...d.branch.cut.prefix, ...head];
    }
    doc.change(() => {
      if (d.detached) doc.removeWires([d.detached.id]);
      for (const t of taken) {
        const b = this.pinAbs(t.inp);
        const hint = {
          srcY: a?.y, dstY: b?.y, srcType: a?.type, dstType: b?.declared ?? b?.type,
          typeOf: (ep) => this.pinAbs({ ...ep, dir: 'out' })?.type,
          literal: true,
          ...this.passHint(),
        };
        const made = doc.connect(out, t.inp, hint);
        // Le tracé choisi vaut pour un fil qui va tout droit de la source à l'entrée, dans un même cadre.
        if (!made || !head || !b || made.from[0] !== out.node || made.from[1] !== out.pin) continue;
        const ends = { x1: a.x, y1: a.y, x2: b.x, y2: b.y };
        const cotes = pointsToCotes(ends, [...head, ...t.suffix.slice(1)]);
        if (cotes?.length) made.route = encodeRoute(ends, cotes);
      }
    });
  }

  // Fils qu'un changement de cadre n'a pas permis de refaire (voir Doc.reparent) : on le dit.
  tellLost(lost) {
    if (!lost.length) return;
    const one = lost.length === 1;
    const gone = one ? 'il a été retiré' : 'ils ont été retirés';
    const back = lost.every((l) => l.owner.type === 'sequence');
    const either = lost.every((l) => l.owner.type !== 'sequence');
    const handled = lost.every((l) => l.owner.type === 'try');
    toast(back
      ? `${one ? 'Un fil remontait' : lost.length + ' fils remontaient'} maintenant vers un cadre précédent : ${gone}. Dans une séquence, un fil va d'un cadre à un cadre suivant.`
      : handled ? `${one ? 'Un fil reliait' : lost.length + ' fils reliaient'} maintenant deux cadres d'une gestion d'erreur : ${gone}.`
      : either ? `${one ? 'Un fil reliait' : lost.length + ' fils reliaient'} maintenant deux cadres dont un seul s'exécute : ${gone}.`
        : `${lost.length} fils ne pouvaient pas suivre d'un cadre à l'autre : ${gone}.`, 'info', 6000);
  }

  // Ce que la vue apporte au câblage (voir Doc.connect) : où faire passer un passage de séquence.
  passHint() {
    return { clearY: (seq, step, y, self) => this.clearPassY(seq, step, y, self) };
  }

  // Ordonnée, sur la feuille, où un passage traverse les cadres placés entre celui qui écrit
  // (step.frame) et celui qui lit (step.to) sans passer derrière un de leurs blocs : la plus proche
  // de « y » qui soit libre aussi sur les bords de la séquence. À défaut, « y ».
  // self : le passage lui-même, s'il existe déjà ; sa place actuelle ne le gêne pas.
  clearPassY(seq, step, y, self = null) {
    const top = this.doc.origin(seq).y;
    // Empilée, la séquence ne montre qu'un cadre : le passage n'en traverse aucun.
    const between = isFlat(seq) ? seq.frames.slice(step.frame + 1, step.to).flatMap((frame) => frame.nodes) : [];
    if (!between.length) return y;
    const others = { ...seq, tunnels: seq.tunnels.filter((t) => t !== self) };
    const taken = [...borderSlots(others, 'left'), ...borderSlots(others, 'right')];
    const clear = (v) => v >= 20 && v <= seq.h - 20 && taken.every((t) => Math.abs(t - v) >= 20)
      && between.every((n) => v < n.y - 10 || v > n.y + this.measure(n).h + 10);
    const start = clamp(snap(y - top), 20, seq.h - 20);
    for (let d = 0; d <= seq.h; d += 10) {
      if (clear(start + d)) return top + start + d;
      if (clear(start - d)) return top + start - d;
    }
    return y;
  }

  // Cadre d'une séquence d'où la valeur d'une sortie peut passer aux cadres suivants : le plus proche
  // qui la contient et n'est pas le dernier. null s'il n'y en a pas, ou si elle y passe déjà.
  passTarget(ep) {
    const doc = this.doc;
    const chain = doc.chain(doc.endpointScope(ep));
    for (let j = chain.length - 1; j >= 0; j--) {
      const { owner, frame } = chain[j];
      if (owner.type !== 'sequence' || frame >= owner.frames.length - 1) continue;
      // Ce que la séquence montre elle-même à ses cadres (tunnel d'entrée, passage) s'y lit déjà.
      if (ep.side === 'inner' && ep.node === owner.id) continue;
      const passes = owner.frames[frame].wires.some((w) => w.from[0] === ep.node && w.from[1] === ep.pin && w.to[0] === owner.id
        && owner.tunnels.some((t) => t.id === w.to[1] && t.kind === 'pass'));
      return passes && j === chain.length - 1 ? null : { owner, frame };
    }
    return null;
  }

  // Fait passer la valeur d'une sortie aux cadres qui suivent le sien : un passage est créé sur la
  // séquence, en face de la broche. Les cadres suivants le lisent par un fil.
  passOn(ep, target) {
    const doc = this.doc;
    const at = this.pinAbs(ep);
    const seq = target.owner;
    doc.change(() => {
      const top = doc.origin(seq).y;
      const tunnel = doc.addTunnel(seq, 'pass', (at ? at.y : top + seq.h / 2) - top);
      doc.connect(ep, { node: seq.id, pin: tunnel.id, side: 'inner', frame: target.frame }, { srcY: at?.y, dstY: at?.y, plain: true });
    });
    if (!isFlat(seq)) toast('Cette valeur attend maintenant sur le bord gauche des cadres suivants : tirez un fil à partir de là.', 'info', 6000);
  }

  // ------------------------------------------------------------------------------------------
  // Ajout de nœuds
  // ------------------------------------------------------------------------------------------

  arm(item) {
    if (!this.doc) return;
    this.armed = item;
    this.svg.classList.add('armed');
    this.renderOverlay();
  }

  disarm() {
    if (!this.armed) return;
    this.armed = null;
    this.svg.classList.remove('armed');
    this.renderOverlay();
  }

  buildProps(item) {
    const doc = this.doc;
    const props = clone(item.props || {});
    if (item.type === 'var') {
      const access = props.access === 'write' ? 'write' : 'read';
      // Accès à une variable qui existe déjà, ou à une variable créée pour l'occasion.
      if (props.var && doc.resolve(props.var)) return { var: props.var, access };
      const scope = ['in', 'out', 'inout'].includes(props.scope) ? props.scope : 'local';
      const type = isConcrete(props.dataType) ? props.dataType : (isInputScope(scope) ? 'f64' : 'auto');
      const base = { local: 'Variable', in: 'Entrée', out: 'Sortie', inout: 'Entrée-sortie' }[scope];
      const v = doc.addVariable({
        name: doc.uniqueVariableName(String(props.name || base).trim() || base), type, scope,
        default: isConcrete(type) ? defaultValue(type) : undefined,
      });
      // Un graphe (0.60) : la variable a déjà son indicateur sur la face-avant, sous cette forme.
      if (props.panel && typeof props.panel === 'object') doc.setPanelItem('v:' + v.id, { ...bornWith(props.panel.style), ...props.panel });
      return { var: v.id, access };
    }
    if (item.type === 'comment') return { text: props.text ?? 'Commentaire' };
    if (item.type === 'code') return { ...starterCode(), ...props };
    if (item.type === 'subvi') return { vi: props.vi };
    // #ifdef, #ifndef, #if (0.28) : une désactivation selon une condition, que l'on écrit aussitôt posée.
    if (item.type === 'disable' && props.state === 'macro') return { state: 'macro', condition: String(props.condition || '') };
    if (isStructure(item)) return {};
    if (item.type === 'macrocall') return { name: String(props.name || '') };
    const def = proj(doc.project).blocks?.byId.get(item.type);
    for (const p of def?.params || []) {
      if (!(p.id in props)) props[p.id] = p.default;
    }
    return props;
  }

  // Ajoute un nœud à un endroit de la feuille : il va dans le cadre qui se trouve là. Le nœud créé
  // est sélectionné et renvoyé.
  addNode(item, x, y) {
    const doc = this.doc;
    if (!doc) return null;
    const at = this.scopeAt(x, y);
    let node = null;
    doc.change(() => {
      node = doc.addNode(item.type, snap(x - at.ox), snap(y - at.oy), this.buildProps(item), at);
      if (isStructure(node)) {
        node.w = Math.max(node.w, this.minSize(node).w);
        this.syncBands(node);
        this.absorb(node);
      }
      this.select([node.id]);
      this.growChain(at.owner);
    });
    emit('selection');
    rememberPosed(item);     // le menu de pose le proposera parmi les derniers posés
    // Une variable tout juste créée : son nom reste à donner, ou une variable existante à choisir.
    if (item.type === 'var' && !item.props?.var) this.pickVariableSoon(node.id);
    // Une compilation conditionnelle (0.28) : sa macro, ou sa condition.
    if (item.type === 'disable' && item.props?.ask) setTimeout(() => this.doc?.node(node.id) && this.editCondition(node, item.props.ask), 0);
    return node;
  }

  addAtCenter(item) {
    if (!this.doc) return;
    const r = this.svg.getBoundingClientRect();
    const c = this.toWorld(r.left + r.width / 2, r.top + r.height / 2);
    // Décalage si un nœud occupe déjà la place : les ajouts successifs ne se superposent pas.
    let x = snap(c.x - 30);
    let y = snap(c.y - 20);
    const taken = () => [...this.pos.values()].some((p) => p.x === x && p.y === y);
    while (taken()) {
      x += 20;
      y += 20;
    }
    this.addNode(item, x, y);
  }

  onDrop(e) {
    const raw = e.dataTransfer.getData('application/x-filaire');
    if (!raw || !this.doc) return;
    e.preventDefault();
    let item;
    try {
      item = JSON.parse(raw);
    } catch {
      return;
    }
    if (item.project && item.project !== this.doc.project) {
      reportError(new Refusal(item.type === 'subvi' ? 'Un sous-VI doit appartenir au même projet que le VI qui l\'appelle.'
        : String(item.type).startsWith('dll.') ? 'Une fonction d\'une bibliothèque ne sert que dans son projet.'
          : String(item.type).startsWith('fn.') ? 'Une fonction d\'un fichier ne sert que dans son projet.' : 'Une classe ne sert que dans son projet.'));
      return;
    }
    if (item.type === 'subvi' && item.props?.vi === this.doc.name) {
      reportError(new Refusal('Un VI ne peut pas s\'appeler lui-même.'));
      return;
    }
    const w = this.toWorld(e.clientX, e.clientY);
    this.addNode(item, w.x - 20, w.y - 10);
    this.svg.focus();
  }

  // Entoure la sélection d'une structure : les blocs y entrent, et les fils qui les reliaient au
  // reste du diagramme passent par des tunnels.
  // ask (0.28) : « ifdef », « ifndef » ou « if », une désactivation selon une condition, que l'on écrit
  // aussitôt.
  wrapSelection(type, ask = '') {
    const doc = this.doc;
    const ids = [...doc.sel.nodes];
    if (!ids.length) return;
    let made = null;
    const scope = doc.scopeOf(ids[0]);
    let x0 = Infinity;
    let y0 = Infinity;
    let x1 = -Infinity;
    let y1 = -Infinity;
    for (const id of ids) {
      const n = doc.node(id);
      const g = this.measure(n);
      x0 = Math.min(x0, n.x);
      y0 = Math.min(y0, n.y);
      x1 = Math.max(x1, n.x + g.w);
      y1 = Math.max(y1, n.y + g.h);
    }
    this.render();
    doc.change(() => {
      // Marges : la légende en haut, les bornes i et d'arrêt en bas, les tunnels sur les côtés.
      const box = doc.addNode(type, snap(x0 - 40), snap(y0 - 30), ask ? { state: 'macro', condition: '' } : {}, scope);
      made = box;
      box.w = Math.max(this.minSize(box).w, ceil10(x1 - x0 + 80));
      box.h = Math.max(minHeight(box), ceil10(y1 - y0 + 80));
      if (isFlat(box)) {
        // Séquence : la sélection occupe le premier cadre, un second attend la suite.
        box.frames[0].w = Math.max(FRAME_MIN_W, ceil10(x1 - x0 + 80));
        box.w = box.frames.reduce((sum, frame) => sum + frame.w, 0);
      }
      doc.reparent(ids, { owner: box, frame: 0 }, (ep, dir) => this.pinAbs({ ...ep, dir })?.y, this.passHint());
      this.growToFit(box);   // ses colonnes de bornes peuvent demander plus de place que la marge prévue
      this.select([box.id]);
      this.growChain(scope.owner);
    });
    emit('selection');
    if (ask && made) setTimeout(() => this.doc?.node(made.id) && this.editCondition(made, ask), 0);
  }

  // Fait de la sélection un sous-VI : ses blocs partent dans un nouveau VI du projet, enregistré
  // aussitôt, et un appel prend leur place (voir extract.js). Une seule annulation rend le diagramme ;
  // le VI créé reste, et se supprime comme un autre.
  async extractSubVi() {
    const doc = this.doc;
    const ids = [...doc.sel.nodes];
    if (!ids.length) return;
    this.render();   // les types et les places que lit le plan sont ceux du dernier dessin
    const scope = doc.scopeOf(ids[0]);
    const ranks = this.ctx.vi?.sequence || {};
    const plan = planExtraction(doc, ids, {
      pin: (end, dir) => this.localPin(end, dir, scope.owner, scope.frame),
      size: (node) => this.measure(node),
      varType: (id) => this.ctx.variable(id)?.type || 'unknown',
      rank: (id) => ranks[id],
      title: (node) => this.titleOf(node),
      calleeGlobals: this.calleeGlobals(),
      blocks: this.ctx.blocks,
    });
    if (plan.error) {
      toast(plan.error, 'error');
      return;
    }
    const order = (iface) => ({ inputs: (iface?.inputs || []).map((t) => t.id).join(' '), outputs: (iface?.outputs || []).map((t) => t.id).join(' ') });
    const ifaceBefore = order(this.ctx.vi?.interface);
    const taken = projectInfo(doc.project)?.vis || [];
    const name = await askText({
      title: plan.ids.length > 1 ? `Créer un sous-VI à partir de ${plan.ids.length} blocs` : 'Créer un sous-VI à partir de ce bloc',
      label: 'Nom du sous-VI',
      okLabel: 'Créer le sous-VI',
      validate: (v) => nameError(v) || (taken.some((x) => x.toLowerCase() === v.toLowerCase()) ? 'Un VI porte déjà ce nom dans ce projet.' : null),
    });
    if (!name) return;
    const version = doc.version;
    await createViWith(doc.project, name, buildSubVi(doc, plan, name, this.ctx.blocks).toJson());
    if (this.doc !== doc || doc.version !== version) {
      toast(`Le diagramme a changé entre-temps : le VI « ${name} » est créé, mais la sélection n'a pas été remplacée.`, 'error');
      return;
    }
    this.ctx = this.context();   // l'interface du nouveau VI vient d'arriver avec la vérification
    doc.change(() => {
      const call = applyExtraction(doc, plan, name, (node) => describeNode(node, this.ctx));
      this.select([call.id]);
      this.growChain(scope.owner);
    });
    emit('selection');
    // L'ordre d'exécution, avant et après : ce qui a changé se dit, et se montre. L'analyse est celle de l'état d'après
    // l'extraction, même si une autre vérification est partie depuis.
    const analysis = (await runCheck(doc.project)) || proj(doc.project).analysis;
    const inside = analysis?.vis?.[name]?.sequence || {};
    const after = analysis?.vis?.[doc.name]?.sequence || {};
    const remarks = [];
    const change = orderChanges(plan, (id) => inside[id], (id) => after[id])[0];
    if (change) {
      const what = change.where === 'inside' ? `Dans « ${name} », « ${change.a} » et « ${change.b} » ne s'exécutent plus dans le même ordre qu'ici.`
        : change.where === 'outside' ? `« ${change.a} » et « ${change.b} » ne s'exécutent plus dans le même ordre.`
          : `« ${change.a} » s'exécutait ${change.before ? 'avant' : 'après'} « ${change.b} », qui est maintenant dans « ${name} » : c'est l'inverse à présent.`;
      if (this.doc === doc) this.setShowOrder(true);
      remarks.push(`l'ordre d'exécution a changé. ${what} Les repères d'ordre sont affichés : déplacez les blocs, ou annulez.`);
    }
    // Les entrées et les sorties du VI se rangent d'après la place de leurs accès : elle a pu changer.
    const ifaceAfter = order(analysis?.vis?.[doc.name]?.interface);
    if (analysis?.vis?.[doc.name] && (ifaceAfter.inputs !== ifaceBefore.inputs || ifaceAfter.outputs !== ifaceBefore.outputs)) {
      const which = ifaceAfter.outputs !== ifaceBefore.outputs ? (ifaceAfter.inputs !== ifaceBefore.inputs ? 'entrées et les sorties' : 'sorties') : 'entrées';
      remarks.push(`les ${which} de « ${doc.name} » ne sont plus dans le même ordre : c'est la hauteur de leurs accès sur la feuille qui le décide. Déplacez-les, ou annulez.`);
    }
    // Une sortie de sous-VI n'est rendue qu'à la fin de l'appel : une erreur levée en route l'emporte.
    const lost = plan.vars.filter((m) => m.mode === 'out' || m.mode === 'inout').map((m) => `« ${m.v.name} »`);
    if (plan.raises && plan.guarded && lost.length) {
      remarks.push(`une erreur n'y aura plus le même effet. Si elle est levée dans « ${name} », ce qu'il aura déjà écrit dans ${lost.join(', ')} ne ressortira pas : une sortie de sous-VI n'est rendue qu'à la fin de l'appel.`);
    }
    if (!remarks.length) {
      toast(`Sous-VI « ${name} » créé. Un double-clic sur le bloc l'ouvre.`);
      return;
    }
    // Le message passe ; la console le garde.
    const said = `Sous-VI « ${name} » créé, mais ${remarks[0]}${remarks.slice(1).map((r) => ' De plus, ' + r).join('')}`;
    toast(said, 'warning', 15000 + 10000 * remarks.length);
    emit('console', { k: 'info', t: said });
  }

  // ------------------------------------------------------------------------------------------
  // Édition
  // ------------------------------------------------------------------------------------------

  // Tout sélectionner dans un cadre : celui de la sélection, sinon celui que survole le pointeur.
  selectAll() {
    if (!this.doc) return;
    const scope = this.doc.sel.nodes.size || !this.mouse ? this.selectionScope() : this.scopeAt(this.mouse.x, this.mouse.y);
    const d = this.doc.diagram(scope);
    this.select(d.nodes.map((n) => n.id), d.wires.map((w) => w.id));
    this.updateSelectionClasses();
  }

  deleteSelection() {
    const doc = this.doc;
    if (!doc || (!doc.sel.nodes.size && !doc.sel.wires.size)) return;
    doc.change(() => {
      doc.removeWires([...doc.sel.wires]);
      doc.removeNodes([...doc.sel.nodes]);
    });
    emit('selection');
  }

  copy() {
    const doc = this.doc;
    if (!doc || !doc.sel.nodes.size) return false;
    const ids = doc.sel.nodes;
    const d = doc.diagram(this.selectionScope());
    const nodes = d.nodes.filter((n) => ids.has(n.id));
    S.clipboard = {
      project: doc.project,
      nodes: clone(nodes),
      wires: clone(d.wires.filter((w) => ids.has(w.from[0]) && ids.has(w.to[0]))),
      defs: doc.definitionsFor(nodes),   // les variables voyagent avec leurs accès
    };
    return true;
  }

  cut() {
    if (this.copy()) this.deleteSelection();
  }

  // Colle sous le pointeur, dans le cadre qui s'y trouve ; sinon à côté de la sélection.
  paste(atMouse = true) {
    const doc = this.doc;
    const c = S.clipboard;
    if (!doc || !c || !c.nodes.length) return;
    const minX = Math.min(...c.nodes.map((n) => n.x));
    const minY = Math.min(...c.nodes.map((n) => n.y));
    let scope = this.selectionScope();
    let dx = 20;
    let dy = 20;
    if (atMouse && this.mouse) {
      const at = this.scopeAt(this.mouse.x, this.mouse.y);
      scope = at;
      dx = snap(this.mouse.x - at.ox - minX);
      dy = snap(this.mouse.y - at.oy - minY);
    }
    // Un sous-VI ne se colle ni dans un autre projet, ni dans le VI qu'il appelle.
    const accept = (n) => !(n.type === 'subvi' && (c.project !== doc.project || n.props?.vi === doc.name));
    doc.change(() => {
      this.select(doc.insertCopies(c.nodes, c.wires, scope, dx, dy, accept, c.defs));
      this.growChain(scope.owner);
    });
    emit('selection');
  }

  duplicate() {
    if (this.copy()) this.paste(false);
  }

  nudge(dx, dy) {
    const doc = this.doc;
    if (!doc || !doc.sel.nodes.size) return;
    doc.change(() => {
      for (const id of doc.sel.nodes) {
        const n = doc.node(id);
        n.x += dx;
        n.y += dy;
      }
      this.growChain(this.selectionScope().owner);
    });
  }

  // y : ordonnée souhaitée sur la feuille ; à défaut, le premier emplacement libre en haut du bord.
  addShiftRegister(node, y) {
    const wanted = y === undefined ? 40 : y - this.doc.origin(node).y;
    this.doc.change(() => this.doc.addTunnel(node, 'shift', wanted));
  }

  // --- Registres à décalage : sur un tunnel, sur une variable (0.20) ---

  // Variable que lit, dehors, la source d'un tunnel d'entrée ou d'un registre, si elle peut s'écrire.
  feedVariable(node, id) {
    const feed = this.doc.registerFeed(node, id);
    const v = feed ? this.doc.resolve(feed.props.var) : null;
    return v && !v.const ? v : null;
  }

  // Ce que le menu d'un tunnel ou d'un registre de boucle propose pour les registres.
  registerItems(node, tunnel) {
    if (!isLoop(node) || !tunnel) return [];
    if (tunnel.kind === 'in' || tunnel.kind === 'out') {
      if (tunnel.mode === 'index') return [];
      const v = tunnel.kind === 'in' ? this.feedVariable(node, tunnel.id) : null;
      return [
        { label: 'Remplacer par un registre à décalage', action: () => this.makeRegister(node, tunnel.id, null) },
        v ? { label: `Remplacer par un registre sur « ${v.name} »`, action: () => this.makeRegister(node, tunnel.id, v.id) } : null,
      ];
    }
    if (tunnel.kind !== 'shift') return [];
    if (tunnel.var) {
      const v = this.doc.resolve(tunnel.var);
      return [
        { label: v ? `Travailler sur une copie de « ${v.name} »` : 'Travailler sur une copie', action: () => this.unbindRegister(node, tunnel.id) },
        { label: 'Changer de variable…', action: () => this.pickRegisterVariable(node, tunnel.id) },
      ];
    }
    const v = this.feedVariable(node, tunnel.id);
    return [
      v ? { label: `Travailler sur « ${v.name} » elle-même`, action: () => this.bindRegister(node, tunnel.id, v.id) } : null,
      { label: 'Travailler sur une variable…', action: () => this.pickRegisterVariable(node, tunnel.id) },
    ];
  }

  // Remplace un tunnel par un registre (voir Doc.tunnelToRegister), qui travaille sur la variable varId
  // si elle est donnée.
  makeRegister(node, id, varId) {
    const doc = this.doc;
    const kind = node.tunnels.find((t) => t.id === id)?.kind;
    let made = null;
    let paired = false;
    doc.change(() => {
      const before = node.tunnels.length;
      made = doc.tunnelToRegister(node, id);
      if (!made) return;
      paired = node.tunnels.length < before;
      if (varId) doc.bindRegister(node, made.id, varId);
      this.growChain(doc.entry(node.id).owner);
    });
    if (!made) return;
    const v = varId ? doc.resolve(varId) : null;
    toast(v ? `Le registre travaille sur « ${v.name} » : la boucle la lit au début de chaque tour et l'écrit à la fin.`
      : paired ? 'Le tunnel d\'entrée et le tunnel de sortie qui en dépend forment un registre à décalage : ce qui arrive à droite revient à gauche au tour suivant.'
        : kind === 'in' ? 'Le tunnel est devenu un registre à décalage. Tant que rien d\'autre n\'est câblé à sa droite, il reporte sa valeur telle quelle.'
          : 'Le tunnel est devenu un registre à décalage. Sa valeur initiale se câble à gauche, dehors ; sans elle, il part de 0.', 'info', 6000);
  }

  bindRegister(node, id, varId) {
    const v = this.doc.resolve(varId);
    if (!v || v.const) return;
    this.doc.change(() => this.doc.bindRegister(node, id, varId));
    toast(`Le registre travaille sur « ${v.name} » : la boucle la lit au début de chaque tour et l'écrit à la fin.`, 'info', 6000);
  }

  // Le registre repasse sur une copie, qui part de la valeur de la variable : une lecture posée à gauche
  // de la boucle, en face de lui.
  unbindRegister(node, id) {
    const doc = this.doc;
    const t = node.tunnels.find((x) => x.id === id);
    if (!t?.var) return;
    const v = doc.resolve(t.var);
    const w = v ? describeNode({ id: '', type: 'var', x: 0, y: 0, props: { var: v.id, access: 'read' } }, this.ctx || this.context()).w : 0;
    doc.change(() => doc.unbindRegister(node, id, snap(node.x - w - 40), node.y + t.y - 10));
    toast(v ? `Le registre travaille sur une copie : il part de la valeur de « ${v.name} », que la boucle ne change plus.`
      : 'Le registre travaille sur une copie.', 'info', 6000);
  }

  // Liste des variables, ouverte sous le registre : en choisir une, ou en créer une locale.
  pickRegisterVariable(node, id) {
    const doc = this.doc;
    const t = node.tunnels.find((x) => x.id === id);
    const o = this.pos.get(node.id);
    if (!t || !o) return;
    this.closeEditor(true);
    const current = t.var ? doc.resolve(t.var) : null;
    const r = this.svg.getBoundingClientRect();
    const v = doc.view;
    const type = this.ctx?.vi?.pins?.[node.id + ':' + id];   // type du registre, d'après la dernière vérification
    showVariablePicker(r.left + v.x + o.x * v.k, r.top + v.y + (o.y + t.y + 12) * v.k, {
      current: current ? { id: current.id, name: current.name } : null,
      // Une constante ne s'écrit pas : un registre ne peut pas travailler dessus.
      variables: doc.allVariables().filter((item) => !item.const).map((item) => ({ ...item, type: this.ctx.variable(item.id)?.type || 'unknown' })),
      scopes: { ...SCOPES, const: 'constante' },
      shared: 0,
      fixed: true,
      onManage: () => openGlobals(doc.project),
      onPick: (other) => this.bindRegister(node, id, other),
      onCreate: (name) => {
        doc.change(() => {
          const made = doc.addVariable({ name, type: isConcrete(type) ? type : 'auto', scope: 'local' });
          doc.bindRegister(node, id, made.id);
        });
        toast(`Le registre travaille sur la nouvelle variable « ${name} » : la boucle la lit au début de chaque tour et l'écrit à la fin.`, 'info', 6000);
      },
    });
  }

  // Double-clic : ouvre un sous-VI, bascule un booléen, édite une valeur sur place, ou ouvre la
  // liste des variables.
  activateNode(id) {
    const doc = this.doc;
    const node = doc.node(id);
    const g = this.geo.get(id);
    if (!node || !g) return;
    if (node.type === 'subvi') {
      if (!g.missing) openVi(doc.project, node.props.vi).catch(reportError);
    } else if (this.memberOf(node)) {
      openVi(doc.project, this.memberOf(node)).catch(reportError);   // un nœud d'une classe (0.41) : le membre qu'il exécute
    } else if (g.kind === 'const' && g.type === 'bool') {
      doc.change(() => {
        node.props.value = !node.props.value;
      });
    } else if (g.kind === 'const') {
      if (g.choices?.length) this.pickValue(id);
      else if (isEditable(g.type)) this.editInline(node, g, 'value');
    } else if (g.kind === 'var') {
      this.pickVariable(id);
    } else if (g.kind === 'comment') {
      this.editInline(node, g, 'text');
    } else if (g.kind === 'code') {
      this.editCode(node);
    } else if (g.kind === 'format') {
      this.editFormat(node);
    } else if (g.kind === 'macro' || g.kind === 'macrocall') {
      this.pickMacro(id);
    } else if (node.type === 'case' && caseKind(node) !== 'bool') {
      this.editCaseValues(node, shownFrame(node));
    } else if (node.type === 'specialize') {
      this.editSpecializeTypes(node, shownFrame(node));
    } else if (node.type === 'event') {
      this.pickEvents(id);
    } else if (isPopup(node) && this.blockDef(node)) {
      previewPopup(doc, node, this.blockDef(node));   // la popup, telle que le programme l'ouvrira
    }
  }

  // ------------------------------------------------------------------------------------------
  // Cadres d'une condition, d'une séquence, d'une désactivation
  // ------------------------------------------------------------------------------------------

  // Valeurs qui mènent à un cas d'une condition sur un entier ou une chaîne.
  async editCaseValues(node, k) {
    const kind = caseKind(node);
    const frame = node.frames[k];
    if (kind === 'bool' || !frame) return;
    // Sur une énumération (0.39) : les noms de ses valeurs, que la boîte rappelle.
    const enumType = caseEnum(node);
    const names = enumType ? (enumValues(enumType) || []).map((v) => v.name) : [];
    const text = await askText({
      title: frame.default ? 'Valeurs du cas par défaut' : 'Valeurs de ce cas',
      label: kind === 'int'
        ? 'Entiers qui mènent à ce cas, séparés par des virgules'
        : kind === 'enum' ? `Valeurs de « ${enumType} » qui mènent à ce cas, séparées par des virgules${names.length ? ' : ' + names.join(', ') : ''}`
          : 'Textes qui mènent à ce cas, séparés par des virgules (entre guillemets s\'ils en contiennent une)',
      value: caseValuesText(frame, enumType),
      validate: (v) => {
        const parsed = parseCaseValues(v, kind, enumType);
        if (!parsed.ok) return parsed.error;
        return parsed.values.length || frame.default ? null : 'Il faut au moins une valeur : seul le cas par défaut peut s\'en passer.';
      },
    });
    if (typeof text !== 'string' || !this.doc?.node(node.id)) return;
    const parsed = parseCaseValues(text, kind, enumType);
    if (parsed.ok) this.setCaseValues(node, node.frames.indexOf(frame), parsed.values);
  }

  // Types qu'accepte un cadre d'une spécialisation (0.57) : des sortes de type, des types précis, et « défaut ».
  async editSpecializeTypes(node, k) {
    const frame = node.frames[k];
    if (node.type !== 'specialize' || !frame) return;
    const text = await askText({
      title: 'Types de ce cadre',
      label: 'Sortes de type (entier, flottant, booléen, chaîne, tableau…), types précis (f64, Mesure…) et « défaut », séparés par des virgules',
      value: specializeText(frame),
      validate: (v) => {
        const parsed = parseSpecializeTypes(v);
        if (!parsed.ok) return parsed.error;
        return parsed.values.length || parsed.fallback ? null : 'Donnez au moins un type, ou « défaut ».';
      },
    });
    if (typeof text !== 'string' || !this.doc?.node(node.id)) return;
    const parsed = parseSpecializeTypes(text);
    if (parsed.ok) this.setSpecializeTypes(node, node.frames.indexOf(frame), parsed.values, parsed.fallback);
  }

  // Les types d'un cadre de spécialisation, et s'il est le cadre par défaut.
  setSpecializeTypes(node, k, values, fallback = !!node.frames[k]?.default) {
    if (!node.frames[k]) return;
    this.doc.change(() => {
      this.doc.setSpecializeTypes(node, k, values);
      this.doc.setSpecializeDefault(node, k, fallback);
    });
    emit('selection');
  }

  // Donne ses événements à un cadre d'une structure d'événements (format 46). Un événement n'est traité que par un
  // cadre : pris à un autre, on le dit.
  setEvents(node, k, values) {
    const doc = this.doc;
    if (node.type !== 'event' || !node.frames[k]) return;
    this.closeEditor(true);
    let moved = [];
    doc.change(() => {
      moved = doc.setEvents(node, k, values);
    });
    if (moved.length) {
      const list = moved.map((e) => `« ${eventsText({ values: [e] }, this.nameOf)} »`).join(', ');
      toast(moved.length === 1 ? `${list} était traité par un autre cadre : il l'est maintenant par celui-ci.`
        : `${list} étaient traités par d'autres cadres : ils le sont maintenant par celui-ci.`, 'info', 5000);
    }
    emit('selection');
  }

  // Un événement que peut traiter le cadre k d'une structure d'événements, en entrée de menu à cocher. Celui que traite
  // déjà un autre cadre le dit, à droite : coché ici, il le quitte.
  eventItem(node, k, event, label, title) {
    const values = node.frames[k]?.values || [];
    const key = eventKey(event);
    const has = values.some((e) => eventKey(e) === key);
    const other = node.frames.findIndex((f, j) => j !== k && (f.values || []).some((e) => eventKey(e) === key));
    return {
      label, title, checked: has, hint: other >= 0 ? `cadre ${other + 1}` : null,
      key: 'event-' + eventTag(event),
      action: () => this.setEvents(node, k, has ? values.filter((e) => eventKey(e) !== key) : [...values, event]),
    };
  }

  // Les gestes que peut attendre le cadre (formats 51 et 53), un sous-menu chacun : la fenêtre, s'il s'y dit, puis les éléments
  // de l'IHM, sorte par sorte ; les tableurs seulement, les arbres ou les fenêtres, pour ce qui ne se fait que là.
  gestureItems(node, k) {
    const none = {
      '': 'Aucun élément : posez une variable ou un décor sur l\'IHM',
      table: 'Aucun tableur sur l\'IHM : c\'est une forme des tableaux, dans leur fiche',
      tree: 'Aucun arbre sur l\'IHM : c\'est une forme des textes, dans leur fiche',
      popup: 'Aucune fenêtre sur l\'IHM, en plus de celle du programme',
    };
    return GESTURES.flatMap(([kind, , said, window, form, tip], at) => {
      const sorts = eventTargets(this.doc, form);
      const item = {
        label: said.replace(/^./, (c) => c.toUpperCase()), key: 'gesture-' + kind,
        items: [
          window ? this.eventItem(node, k, { event: kind }, 'La fenêtre', 'Où que ce soit dans la fenêtre du programme') : null,
          ...sorts.flatMap(({ label, list }) => [{ head: label }, ...list.map(([sort, id, name]) => this.eventItem(node, k, { event: kind, [sort]: id }, name, tip))]),
          window || sorts.length ? null : { label: none[form], disabled: true },
        ],
      };
      return form !== (GESTURES[at - 1]?.[4] ?? '') ? ['-', item] : [item];
    });
  }

  // Les événements que peut traiter le cadre, en entrées de menu à cocher : la valeur changée de chaque commande que le VI
  // peut écouter ; les gestes que le cadre attend, puis ceux qu'il pourrait attendre ; la fenêtre du programme fermée et le
  // délai écoulé.
  eventItems(node, k) {
    const doc = this.doc;
    const values = node.frames[k]?.values || [];
    const entry = (event, label, title) => this.eventItem(node, k, event, label, title);
    const commands = doc.listenable();
    // Ce que le cadre écoute encore et qui n'est plus une commande (une variable supprimée, devenue une sortie) : de
    // quoi le lui retirer.
    const gone = values.filter((e) => e.event === 'value' && !commands.some((v) => v.id === e.var));
    return [
      { head: 'Valeur changée' },
      ...commands.map((v) => entry({ event: 'value', var: v.id }, v.name || 'sans nom',
        `L'utilisateur change « ${v.name || 'sans nom'} » (${SCOPES[v.scope] || 'variable'}) dans la fenêtre du programme`)),
      ...gone.map((e) => entry(e, this.nameOf(e.var, 'var') || 'variable introuvable', 'Cette variable n\'est pas, ou n\'est plus, une commande : décochez-la.')),
      commands.length || gone.length ? null
        : { label: 'Aucune commande : posez une entrée du VI ou une variable', disabled: true },
      '-',
      { head: 'Geste' },
      ...values.filter(isGesture).map((e) => entry(e, eventsText({ values: [e] }, this.nameOf))),
      ...this.gestureItems(node, k),
      '-',
      { head: 'Programme' },
      ...WINDOW_EVENTS.map(([kind, label, title]) => entry({ event: kind }, label.replace(/^./, (c) => c.toUpperCase()), title)),
    ];
  }

  // « Attendre un geste… », dans la fiche de la structure : les mêmes sous-menus, sous le bouton.
  pickGesture(node, k, button) {
    const r = button.getBoundingClientRect();
    showMenu(r.left, r.bottom + 2, this.gestureItems(node, k), { className: 'event-menu', anchor: button });
  }

  // Double-clic sur la légende d'une structure d'événements : les événements du cadre affiché, sous elle.
  pickEvents(id) {
    const doc = this.doc;
    const node = doc?.node(id);
    const o = this.pos.get(id);
    if (!node || node.type !== 'event' || !o) return;
    this.closeEditor(true);
    const r = this.svg.getBoundingClientRect();
    const v = doc.view;
    showMenu(r.left + v.x + (o.x + 12) * v.k, r.top + v.y + (o.y + 12) * v.k, this.eventItems(node, shownFrame(node)), { className: 'event-menu' });
  }

  // Donne ses valeurs à un cas. Une valeur ne mène qu'à un cas : prise à un autre, on le dit.
  setCaseValues(node, k, values) {
    if (!node.frames[k]) return;
    let moved = [];
    this.doc.change(() => {
      moved = this.doc.setCaseValues(node, k, values);
    });
    if (moved.length) {
      const enumType = caseEnum(node);
      const list = moved.map((v) => (enumType ? `« ${enumName(enumType, v)} »` : typeof v === 'string' ? JSON.stringify(v) : String(v))).join(', ');
      toast(moved.length === 1 ? `${list} menait à un autre cas : il mène maintenant à celui-ci.` : `${list} menaient à d'autres cas : ils mènent maintenant à celui-ci.`, 'info', 5000);
    }
    emit('selection');
  }

  // Change ce sur quoi une condition aiguille. Vers un booléen, il ne reste que deux cas : on le
  // demande avant d'en supprimer qui contiennent quelque chose.
  // enumType (0.39) : le nom de l'énumération, pour une condition qui aiguille sur elle.
  async setCaseKind(node, kind, enumType = null) {
    const doc = this.doc;
    const extra = kind === 'bool' ? node.frames.slice(2) : [];
    const blocks = extra.reduce((sum, frame) => sum + frame.nodes.length, 0);
    if (blocks) {
      const yes = await askConfirm({
        title: 'Aiguiller sur un booléen ?',
        message: `Il ne restera que deux cas, Vrai et Faux : ${extra.length === 1 ? 'le troisième sera supprimé' : 'les ' + extra.length + ' autres seront supprimés'}, avec ${blocks === 1 ? 'le bloc' : 'les ' + blocks + ' blocs'} qu'${extra.length === 1 ? 'il contient' : 'ils contiennent'}.`,
        okLabel: 'Garder deux cas',
        danger: true,
      });
      if (!yes || this.doc !== doc || !doc.node(node.id)) {
        emit('selection');   // la liste des propriétés revient à ce qui est
        return;
      }
    }
    this.closeEditor(true);
    doc.change(() => doc.setCaseKind(node, kind, enumType));
    emit('selection');
  }

  // Sur une énumération (0.39) : un cas pour chaque valeur qui n'a pas encore le sien.
  addEnumCases(node) {
    const doc = this.doc;
    let added = 0;
    this.closeEditor(true);
    doc.change(() => {
      added = doc.addEnumCases(node);
    });
    if (!added) toast(node.frames.length >= MAX_FRAMES ? `Une condition a ${MAX_FRAMES} cas au plus.` : 'Chaque valeur de l\'énumération a déjà son cas.', 'info');
    emit('selection');
  }

  // Ajoute un cadre à une condition ou à une séquence ; copyOf : indice du cadre à recopier.
  addFrameTo(node, at, copyOf = null) {
    const doc = this.doc;
    if (node.frames.length >= MAX_FRAMES) {
      toast(node.type === 'case' ? `Une condition a ${MAX_FRAMES} cas au plus.`
        : node.type === 'specialize' ? `Une spécialisation a ${MAX_FRAMES} cadres au plus.`
          : node.type === 'event' ? `Une structure d'événements a ${MAX_FRAMES} cadres au plus.` : `Une séquence a ${MAX_FRAMES} cadres au plus.`, 'error');
      return;
    }
    this.closeEditor(true);
    doc.change(() => {
      const before = { x: node.x, y: node.y, w: node.w, h: node.h };
      if (doc.addFrame(node, at, copyOf) < 0) return;
      this.pushNeighbors(node, before);   // une séquence à plat s'est élargie d'une bande
      this.growChain(doc.entry(node.id).owner);
    });
    emit('selection');
  }

  async removeFrameOf(node, k) {
    const frame = node.frames[k];
    if (!frame) return;
    if (frame.nodes.length) {
      const word = frameWord(node);
      const yes = await askConfirm({
        title: `Supprimer ce ${word} ?`,
        message: `Le ${word} et ${frame.nodes.length === 1 ? 'le bloc' : 'les ' + frame.nodes.length + ' blocs'} qu'il contient seront supprimés.`,
        okLabel: `Supprimer le ${word}`,
        danger: true,
      });
      if (!yes || !this.doc?.node(node.id)) return;
    }
    this.doc.change(() => this.doc.removeFrame(node, node.frames.indexOf(frame)));
    emit('selection');
  }

  // Déplace un cadre d'une place (delta : −1 ou +1) : l'ordre où une spécialisation (0.57) essaie ses cadres.
  moveFrameOf(node, k, delta) {
    this.closeEditor(true);
    this.doc.change(() => this.doc.moveFrame(node, k, delta));
    emit('selection');
  }

  // Présentation d'une séquence : à plat, ou empilée (shown : le cadre qui reste alors visible).
  setLayout(node, layout, shown = 0) {
    this.closeEditor(true);
    this.doc.change(() => this.applyLayout(node, layout, shown));
    emit('selection');
  }

  // Le changement lui-même, à faire dans une modification du document.
  applyLayout(node, layout, shown = 0) {
    const doc = this.doc;
    const before = { x: node.x, y: node.y, w: node.w, h: node.h };
    doc.setLayout(node, layout, (frame) => {
      const box = this.frameBox(node, frame);
      return Math.max(160, box ? ceil10(box.x1) : 0);
    }, shown);
    if (isFlat(node)) {
      // À plat, un passage traverse les cadres placés entre celui qui l'écrit et celui qui le lit.
      const top = doc.origin(node).y;
      for (const t of node.tunnels) {
        if (t.kind !== 'pass') continue;
        const span = passageSpan(node, t.id);
        t.y = this.clearPassY(node, { frame: span.from, to: span.to }, top + t.y, t) - top;
      }
    }
    node.w = Math.max(node.w, this.minSize(node).w);
    this.syncBands(node);
    this.pushNeighbors(node, before);
    this.growChain(doc.entry(node.id).owner);
  }

  // Retire une structure en laissant son contenu sur la feuille (voir Doc.unwrap). Une boucle n'a
  // qu'un cadre ; une séquence garde tous les siens (empilée, elle est d'abord mise à plat : ses
  // cadres ne se recouvrent pas) ; une condition, une désactivation et une gestion d'erreur ne
  // gardent que le cadre affiché, et le disent avant d'en supprimer d'autres qui ne sont pas vides.
  async unwrapStructure(id) {
    const doc = this.doc;
    let node = doc?.node(id);
    if (!isStructure(node)) return;
    this.closeEditor(true);
    const all = isLoop(node) || node.type === 'sequence' || node.type === 'task' || node.type === 'exclusive';
    const shown = shownFrame(node);
    if (!all && node.frames.some((frame, k) => k !== shown && frame.nodes.length)) {
      const word = frameWord(node);
      const ok = await askConfirm({
        title: UNWRAP[node.type].replace(/,.*$/, '') + ' ?',
        message: `Seul le ${word} affiché (« ${frameLabel(node, shown, this.nameOf)} ») est conservé : le contenu des autres ${word === 'cas' ? 'cas' : 'cadres'} sera supprimé.`,
        okLabel: 'Retirer',
        danger: true,
      });
      node = doc.node(id);
      if (!ok || this.doc !== doc || !isStructure(node)) return;
    }
    let result = { nodes: [], lost: 0 };
    doc.change(() => {
      if (node.type === 'sequence' && !isFlat(node)) this.applyLayout(node, 'flat');
      result = doc.unwrap(node, all ? node.frames.map((_, k) => k) : [shown]);
      this.select(result.nodes);
    });
    emit('selection');
    if (result.lost) {
      toast(result.lost === 1
        ? 'Un fil relié aux bornes de la structure a été supprimé avec elle.'
        : `${result.lost} fils reliés aux bornes de la structure ont été supprimés avec elle.`);
    }
  }

  setDisableState(node, state) {
    // Selon une condition (0.25) : sans condition encore, on la demande d'abord.
    if (state === 'macro' && !String(node.props?.condition || '').trim()) {
      this.editCondition(node);
      return;
    }
    this.doc.change(() => {
      node.props.state = state;
    });
    emit('selection');
  }

  // Condition d'une désactivation (0.25) : une expression du préprocesseur sur les macros du projet et
  // du VI. La donner met la désactivation dans l'état « selon une condition ».
  // ask (0.28) : « ifdef » ou « ifndef », la seule macro testée se demande, et la condition devient
  // defined(X) ou !defined(X) ; sinon, toute la condition.
  async editCondition(node, ask = '') {
    const doc = this.doc;
    const macros = visibleMacros(projectInfo(doc.project)?.macros, doc.macros, false).concat(visibleMacros(projectInfo(doc.project)?.macros, doc.macros, true))
      .filter((m) => m.active !== false).map((m) => m.name).filter(Boolean);
    if (ask === 'ifdef' || ask === 'ifndef') {
      const was = /^\s*!?\s*defined\s*\(?\s*([A-Za-z_]\w*)\s*\)?\s*$/.exec(node.props?.condition || '');
      const name = await askText({
        title: ask === 'ifdef' ? '#ifdef : la macro testée' : '#ifndef : la macro testée',
        label: (ask === 'ifdef' ? 'Le cadre Actif est compilé si cette macro est définie, le cadre Inactif sinon. '
          : 'Le cadre Actif est compilé si cette macro n\'est pas définie, le cadre Inactif sinon. ')
          + (macros.length ? `Macros du projet et du VI : ${macros.join(', ')} ; et FL_DEBUG, défini en mode Débogage.` : 'FL_DEBUG est défini en mode Débogage.'),
        value: was?.[1] || macros[0] || 'SIMULATION',
        validate: (v) => (/^[A-Za-z_]\w*$/.test(v) ? null : 'Un nom de macro : lettres, chiffres et _, sans chiffre au début.'),
      });
      if (typeof name !== 'string' || !doc.node(node.id)) {
        emit('selection');
        return;
      }
      doc.change(() => {
        node.props.condition = ask === 'ifdef' ? `defined(${name})` : `!defined(${name})`;
        node.props.state = 'macro';
      });
      emit('selection');
      return;
    }
    const text = await askText({
      title: 'Condition de compilation',
      label: 'Le cadre Actif est compilé quand elle est vraie, le cadre Inactif sinon. Par exemple defined(SIMULATION), '
        + '!defined(TRACE), NB_VOIES > 4 && defined(BANC_B)' + (macros.length ? `. Macros définies : ${macros.join(', ')}.` : '. Ce projet n\'a pas encore de macro.'),
      value: node.props?.condition || '',
      validate: (v) => (v ? (/[\n\\]/.test(v) ? 'La condition tient sur une ligne.' : null) : 'Saisissez une condition.'),
    });
    if (typeof text !== 'string' || !doc.node(node.id)) {
      emit('selection');   // abandonnée : les propriétés remontrent l'état d'avant
      return;
    }
    doc.change(() => {
      node.props.condition = text;
      node.props.state = 'macro';
    });
    emit('selection');
  }

  // Boucle For (0.34) : ses tours en même temps, ou l'un après l'autre ; et sur combien de fils d'exécution
  // (0 : autant que de cœurs ; −1 : un par tour).
  setParallel(node, on, workers) {
    this.doc.change(() => {
      if (on) node.props.parallel = true;
      else delete node.props.parallel;
      if (workers !== undefined) {
        if (workers) node.props.workers = workers;
        else delete node.props.workers;
      }
      if (!on) delete node.props.workers;
    });
    emit('selection');
  }

  // Entrées du menu d'une structure, pour le cadre qui se trouve sous le pointeur.
  structureMenu(node, w) {
    const doc = this.doc;
    const k = frameAt(node, w.x - (this.pos.get(node.id)?.x || 0));
    const count = node.frames.length;
    const next = (k + 1) % count;
    const items = [];
    if (node.type === 'while') {
      const again = continuesWhileTrue(node);
      items.push({
        label: again ? 'Arrêter si vrai' : 'Continuer si vrai',
        action: () => doc.change(() => {
          if (again) delete node.props.condition;
          else node.props.condition = 'continue';
        }),
      });
    } else if (node.type === 'for') {
      // Les tours l'un après l'autre, ou en même temps (0.34).
      const parallel = isParallel(node);
      items.push({ label: parallel ? 'Exécuter les tours l\'un après l\'autre' : 'Exécuter les tours en parallèle', action: () => this.setParallel(node, !parallel) });
    } else if (node.type === 'case') {
      if (caseKind(node) === 'bool') {
        // Les énumérations du projet (0.39), tant qu'elles tiennent dans le menu.
        const enums = projectTypes(doc.project).filter((t) => t.kind === 'enum').slice(0, 6);
        items.push(
          { label: `Afficher le cas ${frameLabel(node, next)}`, action: () => this.showFrame(node, next) },
          { label: 'Aiguiller sur un entier', action: () => this.setCaseKind(node, 'int') },
          { label: 'Aiguiller sur une chaîne', action: () => this.setCaseKind(node, 'string') },
          ...enums.map((t) => ({ label: `Aiguiller sur l'énumération ${t.name}`, action: () => this.setCaseKind(node, 'enum', t.name) })));
      } else {
        const onEnum = caseKind(node) === 'enum';
        items.push(
          { label: 'Valeurs de ce cas…', action: () => this.editCaseValues(node, k) },
          { label: 'En faire le cas par défaut', disabled: !!node.frames[k].default, action: () => doc.change(() => doc.setDefaultCase(node, k)) },
          onEnum && node.frames[k].default && (node.frames[k].values || []).length
            ? { label: 'Ne plus en faire le cas par défaut', action: () => doc.change(() => doc.clearDefaultCase(node, k)) } : null,
          onEnum ? { label: 'Ajouter un cas pour chaque valeur', action: () => this.addEnumCases(node) } : null,
          { label: 'Ajouter un cas après', action: () => this.addFrameTo(node, k + 1) },
          { label: 'Dupliquer ce cas', action: () => this.addFrameTo(node, k + 1, k) },
          { label: 'Supprimer ce cas', disabled: count <= 2, danger: true, action: () => this.removeFrameOf(node, k) });
      }
    } else if (node.type === 'sequence') {
      const flat = isFlat(node);
      items.push(
        { label: 'Ajouter un cadre après', action: () => this.addFrameTo(node, k + 1) },
        { label: 'Ajouter un cadre avant', action: () => this.addFrameTo(node, k) },
        { label: flat ? 'Déplacer ce cadre vers la gauche' : 'Exécuter ce cadre plus tôt', disabled: k === 0, action: () => doc.change(() => doc.moveFrame(node, k, -1)) },
        { label: flat ? 'Déplacer ce cadre vers la droite' : 'Exécuter ce cadre plus tard', disabled: k === count - 1, action: () => doc.change(() => doc.moveFrame(node, k, 1)) },
        { label: 'Supprimer ce cadre', disabled: count <= 1, danger: true, action: () => this.removeFrameOf(node, k) },
        { label: flat ? 'Présenter empilée' : 'Présenter à plat', action: () => this.setLayout(node, flat ? 'stack' : 'flat', k) });
    } else if (node.type === 'disable') {
      const state = disableState(node);
      items.push(
        { label: `Afficher le cadre ${frameLabel(node, next)}`, action: () => this.showFrame(node, next) },
        { label: 'Activer', disabled: state === 'on', action: () => this.setDisableState(node, 'on') },
        { label: 'Désactiver', disabled: state === 'off', action: () => this.setDisableState(node, 'off') },
        { label: 'Activer en mode Débogage seulement', disabled: state === 'debug', action: () => this.setDisableState(node, 'debug') },
        { label: state === 'macro' ? 'Modifier la condition (#if)…' : 'Activer selon une condition (#if)…', action: () => this.editCondition(node) });
    } else if (node.type === 'try') {
      for (let f = 0; f < count; f++) {
        if (f !== k) items.push({ label: `Afficher le cadre « ${frameLabel(node, f)} »`, action: () => this.showFrame(node, f) });
      }
    } else if (node.type === 'event') {
      // Structure d'événements (format 46) : les événements du cadre, puis ses cadres. Leur ordre ne compte pas.
      items.push(
        count > 1 ? { label: `Afficher le cadre « ${frameLabel(node, next, this.nameOf)} »`, action: () => this.showFrame(node, next) } : null,
        { label: 'Événements de ce cadre', items: this.eventItems(node, k) },
        { label: 'Ajouter un cadre après', action: () => this.addFrameTo(node, k + 1) },
        { label: 'Dupliquer ce cadre', action: () => this.addFrameTo(node, k + 1, k) },
        { label: 'Supprimer ce cadre', disabled: count <= 1, danger: true, action: () => this.removeFrameOf(node, k) });
    } else if (node.type === 'specialize') {
      // Spécialisation (0.57) : les types du cadre, le cadre par défaut, l'ordre des cadres, qui compte.
      const fallback = !!node.frames[k].default;
      items.push(
        count > 1 ? { label: `Afficher le cadre « ${frameLabel(node, next)} »`, action: () => this.showFrame(node, next) } : null,
        { label: 'Types de ce cadre…', action: () => this.editSpecializeTypes(node, k) },
        { label: fallback ? 'Ne plus en faire le cadre par défaut' : 'En faire le cadre par défaut', action: () => this.setSpecializeTypes(node, k, node.frames[k].values || [], !fallback) },
        { label: 'Ajouter un cadre après', action: () => this.addFrameTo(node, k + 1) },
        { label: 'Dupliquer ce cadre', action: () => this.addFrameTo(node, k + 1, k) },
        { label: 'Essayer ce cadre plus tôt', disabled: k === 0, action: () => this.moveFrameOf(node, k, -1) },
        { label: 'Essayer ce cadre plus tard', disabled: k === count - 1, action: () => this.moveFrameOf(node, k, 1) },
        { label: 'Supprimer ce cadre', disabled: count <= 1, danger: true, action: () => this.removeFrameOf(node, k) });
    }
    return items;
  }

  // Liste des variables, sous un accès : en choisir une autre, renommer la sienne, en créer une.
  pickVariable(id) {
    const doc = this.doc;
    const node = doc?.node(id);
    const o = this.pos.get(id);
    const g = this.geo.get(id);
    if (!node || node.type !== 'var' || !o || !g) return;
    this.closeEditor(true);
    const current = doc.resolve(node.props.var);
    const r = this.svg.getBoundingClientRect();
    const v = doc.view;
    const point = (x, y) => [r.left + v.x + x * v.k, r.top + v.y + y * v.k];
    const [x, y] = point(o.x, o.y + g.h + 3);
    // La nouvelle variable est locale, et reprend le type de celle que l'accès quitte : ce qui y est
    // câblé reste valable.
    const create = (name) => doc.change(() => {
      const made = doc.addVariable({ name, type: current ? current.type : 'auto', scope: 'local', default: current?.default, base: current?.base });
      node.props.var = made.id;
    });
    // Une globale appartient au projet : elle se renomme sur sa page, pas depuis un VI. Un nom
    // nouveau saisi sur un de ses accès ne peut donc que créer une variable locale.
    const global = current?.scope === 'global';
    showVariablePicker(x, y, {
      current: current ? { id: current.id, name: current.name } : null,
      variables: doc.allVariables().map((item) => ({ ...item, type: this.ctx.variable(item.id)?.type || 'unknown' })),
      scopes: { ...SCOPES, const: 'constante' },
      shared: current ? doc.usesOf(current.id) - 1 : 0,
      fixed: global,
      onManage: () => openGlobals(doc.project),
      onPick: (other) => doc.change(() => {
        node.props.var = other;
      }),
      onCreate: create,
      onRename: (name) => doc.renameVariable(current.id, name),
    });
  }

  // Différé : le clic en cours refermerait aussitôt la liste, et le diagramme doit être redessiné.
  pickVariableSoon(id) {
    setTimeout(() => {
      if (this.doc?.node(id)) this.pickVariable(id);
    }, 0);
  }

  // Liste des valeurs qu'attendent les entrées où la constante est câblée, sous la constante : en
  // choisir une, ou en saisir une autre, comme dans son champ.
  pickValue(id) {
    const doc = this.doc;
    const node = doc?.node(id);
    const o = this.pos.get(id);
    const g = this.geo.get(id);
    if (!node || !o || g?.kind !== 'const') return;
    const current = node.props.value ?? defaultValue(g.type);
    // Une chaîne de plusieurs lignes ne tient pas dans le champ de la liste : elle garde son éditeur.
    if (!g.choices?.length || (typeof current === 'string' && current.includes('\n'))) {
      if (isEditable(g.type)) this.editInline(node, g, 'value');
      return;
    }
    this.closeEditor(true);
    const r = this.svg.getBoundingClientRect();
    const v = doc.view;
    const base = node.props.base;
    showValuePicker(r.left + v.x + o.x * v.k, r.top + v.y + (o.y + g.h + 3) * v.k, {
      type: g.type,
      text: valueText(g.type, current, base),
      current,
      values: g.choices.map((value) => ({ value, label: formatValue(g.type, value, base), text: valueText(g.type, value, base) })),
      parse: (text) => parseValue(g.type, text),
      onPick: (value) => {
        if (JSON.stringify(value) === JSON.stringify(node.props.value)) return;
        doc.change(() => {
          node.props.value = value;
        });
      },
    });
  }

  // Liste des macros (0.25), sous un nœud « Valeur d'une macro » : celles du projet, puis celles du VI.
  // Une macro sans valeur ou désactivée s'y voit, grisée : elle ne se lit pas. Sous un appel de macro
  // (0.28), les macros-fonctions ; changer de macro retire les fils des broches qu'elle n'a pas.
  pickMacro(id) {
    const doc = this.doc;
    const node = doc?.node(id);
    const o = this.pos.get(id);
    const g = this.geo.get(id);
    if (!node || !o || (g?.kind !== 'macro' && g?.kind !== 'macrocall')) return;
    const calls = g.kind === 'macrocall';
    const r = this.svg.getBoundingClientRect();
    const v = doc.view;
    const entry = (m) => ({
      label: (m.name === node.props.name ? '✓ ' : '') + (calls ? signatureOf(m) : m.name + (m.value ? ` = ${m.value}` : '')),
      hint: m.active === false ? 'désactivée' : !calls && !m.value ? 'sans valeur' : m.of,
      disabled: m.active === false || (!calls && !m.value) || !m.name,
      action: () => {
        if (m.name !== node.props.name) this.setMacroName(node.id, m.name);
      },
    });
    const all = visibleMacros(projectInfo(doc.project)?.macros, doc.macros, calls);
    const items = all.map(entry);
    if (!items.length) {
      items.push({ label: calls ? 'Aucune macro-fonction : le projet et ce VI n\'en ont pas' : 'Aucune macro : le projet et ce VI n\'en ont pas', disabled: true });
    }
    items.push('-', { label: 'Ouvrir les macros du projet', action: () => openMacros(doc.project) });
    items.push({ label: 'Ouvrir les macros du VI', action: () => openViMacros(doc) });
    showMenu(r.left + v.x + o.x * v.k, r.top + v.y + (o.y + (calls ? 20 : g.h) + 3) * v.k, items);
  }

  // Une autre macro pour un nœud de macro : les fils des broches qui disparaissent tombent (0.28).
  setMacroName(id, name) {
    const doc = this.doc;
    const node = doc?.node(id);
    if (!node) return;
    let lost = 0;
    doc.change(() => {
      const props = { ...node.props, name };
      if (node.type !== 'macrocall') {
        node.props = props;
        return;
      }
      const def = this.macroCallDefOf({ ...node, props }, doc);
      const pins = { ins: new Set(blockInputs(def, props).map((p) => p.id)), outs: new Set(blockOutputs(def, props).map((p) => p.id)) };
      lost = doc.setMember(node, props, pins);
    });
    emit('selection');
    this.tellDropped(lost);
  }

  // La macro-fonction qu'appelle un nœud, vue comme un bloc (macrolist.js) ; null si elle n'existe pas.
  macroCallDefOf(node, doc = this.doc) {
    if (!doc || node?.type !== 'macrocall') return null;
    return macroCallDef(findMacro(projectInfo(doc.project)?.macros, doc.macros, String(node.props?.name || '')));
  }

  pickValueSoon(id) {
    setTimeout(() => {
      if (this.doc?.node(id)) this.pickValue(id);
    }, 0);
  }

  // Le petit dossier d'une valeur qu'attend un chemin (paths.js), à droite d'une constante ou de la lecture d'une
  // variable : il ouvre le navigateur de fichiers.
  browseGlyph(node, g) {
    const x = g.browseX;
    return s('g', { class: 'path-pick', 'data-node': node.id },
      s('title', { text: BROWSE_TIPS[g.browse.kind] + (g.kind === 'var' ? ' : la valeur initiale de la variable' : '') }),
      s('rect', { class: 'hit', x: x - 7.5, y: 1, width: 15, height: g.h - 2 }),
      s('path', { d: `M${x - 5.5} 5.5h3.9l1.3 1.7h5.8v6.8h-11z` }));
  }

  // Ce qu'un nœud offre de parcourir : { found, value, write }, ou null. Une constante chaîne câblée sur une entrée
  // qui attend un chemin : sa valeur. La lecture d'une variable du VI ainsi câblée : la valeur initiale de la variable.
  pathTarget(id) {
    const doc = this.doc;
    const node = doc?.node(id);
    const g = node ? this.measure(node) : null;
    if (!g?.browse) return null;
    if (g.kind === 'var') return this.variableTarget(node.props.var);
    return {
      found: g.browse,
      value: node.props.value ?? '',
      write: (text) => {
        // La broche et son fil restent où ils étaient : la constante s'étend vers la gauche.
        node.props.value = text;
        node.x -= describeNode(node, this.ctx || this.context()).w - g.w;
        this.growChain(doc.entry(id).owner);
      },
      after: () => this.keepInView(id),
    };
  }

  // Une constante qui vient de s'étendre vers la gauche reste à l'écran : la feuille glisse de ce qui en dépasserait.
  keepInView(id) {
    const doc = this.doc;
    const o = this.pos.get(id);
    if (!doc || !o) return;
    const v = doc.view;
    const left = v.x + o.x * v.k;
    if (left >= 20) return;
    v.x = Math.round(v.x + 20 - left);
    this.applyView();
  }

  // La valeur initiale d'une variable du VI que lisent des entrées qui attendent un chemin : elle doit convenir à
  // toutes celles que la variable nourrit.
  variableTarget(varId) {
    const doc = this.doc;
    const v = doc?.variable(varId);
    const found = v ? variablePath(doc, this.ctx || this.context(), v.id) : null;
    if (!found) return null;
    return {
      found,
      value: v.default ?? '',
      write: (text) => {
        v.default = text;
      },
    };
  }

  browsePath(id) {
    this.browseFor(() => this.pathTarget(id));
  }

  browseVariable(varId) {
    this.browseFor(() => this.variableTarget(varId));
  }

  // target() rend ce que l'on parcourt, tel qu'il est au moment de l'appel : le diagramme peut avoir changé pendant
  // que la boîte était ouverte.
  browseFor(target) {
    const doc = this.doc;
    const at = target();
    if (!at) return;
    this.closeEditor(true);
    pickPath(doc.project, at.found, at.value).then((text) => {
      const now = text === null || this.doc !== doc ? null : target();
      if (!now || text === now.value) return;
      doc.change(() => now.write(text));
      now.after?.();
    }).catch(reportError);
  }

  // Différé : le clic en cours rendrait le focus à la feuille, par-dessus la boîte.
  browsePathSoon(id) {
    setTimeout(() => {
      if (this.doc?.node(id)) this.browsePath(id);
    }, 0);
  }

  // Choisir sur le disque le chemin qu'attend une entrée, et poser devant elle la constante qui le porte : assez loin
  // pour que la constante, son petit dossier compris, ne recouvre pas l'entrée.
  attachPath(ep, found) {
    const doc = this.doc;
    pickPath(doc.project, found, '').then((text) => {
      if (text === null || this.doc !== doc || !doc.node(ep.node)) return;
      const props = { value: text };
      const w = describeNode({ id: '', type: 'const.string', props }, this.ctx || this.context()).w;
      this.attach({ type: 'const.string', props }, ep, -(w + 60));
    }).catch(reportError);
  }

  editInline(node, g, field) {
    this.closeEditor(true);
    const doc = this.doc;
    const v = doc.view;
    const o = this.pos.get(node.id);
    // Un tableau se saisit comme il s'affiche : « 1; 2.5; 4 » (une chaîne par ligne pour des chaînes). Un dictionnaire (0.56),
    // une entrée par ligne.
    const lines = field === 'value' && (lineRank(g.type) > 0 || isDict(g.type)) && isMultiline(g.type);
    const multiline = field === 'text' || lines;
    const current = field === 'value' ? valueText(g.type, node.props.value ?? defaultValue(g.type), node.props.base) : String(node.props[field] ?? '');
    const input = h(multiline ? 'textarea' : 'input', {
      class: 'inline-edit' + (g.type ? ' ' + typeClass(g.type) : '') + (lines ? ' values' : ''),
      spellcheck: 'false',
      autocomplete: 'off',
      'aria-label': field === 'text' ? 'Commentaire' : 'Valeur',
      style: {
        left: Math.round(v.x + o.x * v.k - 1) + 'px',
        top: Math.round(v.y + o.y * v.k - 1) + 'px',
        minWidth: Math.max(60, lines ? 150 : 0, g.w * v.k + 2) + 'px',
        height: multiline ? Math.max(lines ? 92 : 40, g.h * v.k + 14) + 'px' : Math.max(22, 20 * v.k + 2) + 'px',
        fontSize: Math.max(11, 12 * v.k) + 'px',
      },
    });
    if (!multiline) input.type = 'text';
    input.value = current;

    const commit = () => {
      const text = input.value;
      let value;
      if (field === 'value') {
        const parsed = parseValue(g.type, text);
        if (!parsed.ok) return;   // saisie invalide : valeur conservée
        value = parsed.value;
      } else {
        value = text;
      }
      if (JSON.stringify(value) === JSON.stringify(node.props[field])) return;
      doc.change(() => {
        node.props[field] = value;
      });
    };

    this.editor = { input, commit };
    input.addEventListener('keydown', (e) => {
      // Enregistrer, compiler, exécuter : la saisie est d'abord validée, puis le raccourci suit son cours.
      if (e.key === 'F5' || ((e.ctrlKey || e.metaKey) && ['s', 'b'].includes(e.key.toLowerCase()))) {
        this.closeEditor(true);
        return;
      }
      e.stopPropagation();
      if (e.key === 'Escape') this.closeEditor(false);
      else if (e.key === 'Enter' && (!multiline || e.ctrlKey || e.metaKey)) this.closeEditor(true);
    });
    input.addEventListener('blur', () => this.closeEditor(true));
    this.wrap.append(input);
    input.focus();
    input.select();
  }

  // Nœud de format (0.24) : le format se modifie sur place, dans un champ posé sur sa bande. Entrée ou
  // un clic ailleurs valide, Échap abandonne.
  editFormat(node) {
    this.closeEditor(true);
    const g = this.geo.get(node.id);
    if (!g) return;
    const v = this.doc.view;
    const o = this.pos.get(node.id);
    const input = h('input', {
      class: 'inline-edit format-edit',
      spellcheck: 'false',
      autocomplete: 'off',
      'aria-label': 'Format',
      style: {
        left: Math.round(v.x + (o.x + 3) * v.k) + 'px',
        top: Math.round(v.y + (o.y + 21) * v.k) + 'px',
        minWidth: Math.max(160, (g.w - 6) * v.k) + 'px',
        height: Math.max(22, 19 * v.k) + 'px',
        fontSize: Math.max(11, 12 * v.k) + 'px',
      },
    });
    input.type = 'text';
    input.value = String(node.props.format ?? '');
    this.editor = { input, commit: () => this.setFormat(node.id, input.value) };
    input.addEventListener('keydown', (e) => {
      if (e.key === 'F5' || ((e.ctrlKey || e.metaKey) && ['s', 'b'].includes(e.key.toLowerCase()))) {
        this.closeEditor(true);
        return;
      }
      e.stopPropagation();
      if (e.key === 'Escape') this.closeEditor(false);
      else if (e.key === 'Enter') this.closeEditor(true);
    });
    input.addEventListener('blur', () => this.closeEditor(true));
    this.wrap.append(input);
    input.focus();
    input.select();
  }

  // Un autre format : les broches suivent ses conversions, chacune à son rang ; les fils des broches
  // qui disparaissent tombent.
  setFormat(id, text) {
    const doc = this.doc;
    const node = doc?.node(id);
    if (!node || !FORMAT_NODES[node.type] || String(node.props.format ?? '') === text) return;
    const props = { ...node.props, format: text };
    const def = formatDef({ ...node, props });
    const pins = { ins: new Set(def.inputs.map((p) => p.id)), outs: new Set(def.outputs.map((p) => p.id)) };
    let lost = 0;
    doc.change(() => {
      lost = doc.setMember(node, props, pins);
      this.growChain(doc.entry(id).owner);
    });
    emit('selection');
    this.tellDropped(lost);
  }

  closeEditor(save) {
    const ed = this.editor;
    if (!ed) return;
    this.editor = null;
    ed.closeComplete?.();   // la liste de complétion d'un nœud de code (0.28)
    if (save) ed.commit();
    ed.input.remove();
    ed.remove?.();          // le calque coloré et la liste des fautes d'un nœud de code (0.31)
  }

  // ------------------------------------------------------------------------------------------
  // Nœud de code C++
  // ------------------------------------------------------------------------------------------

  // Le texte se modifie sur place, dans l'éditeur de code (0.31, editor.js) posé sur sa zone : coloré, ses
  // fautes soulignées et listées sous lui, la complétion qui s'ouvre d'elle-même (ou par Ctrl+Espace),
  // l'aide de signature d'une macro-fonction. Tab indente, Maj+Tab désindente, Entrée garde le retrait
  // de la ligne ; Ctrl+Entrée ou un clic ailleurs valide, Échap abandonne (une liste ouverte se ferme
  // d'abord). line : ligne où placer le curseur (celle d'une erreur) ; à défaut, la fin du texte.
  editCode(node, line = 0) {
    this.closeEditor(true);
    const doc = this.doc;
    const v = doc.view;
    const g = this.geo.get(node.id);
    const o = this.pos.get(node.id);
    if (!g || !o) return;
    const style = {
      left: Math.round(v.x + (o.x + g.gutterL) * v.k) + 'px',
      top: Math.round(v.y + (o.y + CODE_HEAD) * v.k) + 'px',
      width: Math.max(220, Math.round((g.w - g.gutterL - g.gutterR) * v.k)) + 'px',
      height: Math.max(84, Math.round((g.h - CODE_HEAD) * v.k)) + 'px',
      fontSize: Math.max(11, 12 * v.k) + 'px',
      lineHeight: Math.max(15, CODE_LINE * v.k) + 'px',
      padding: `${Math.round(2 * v.k)}px ${Math.round((CODE_PAD - 2) * v.k)}px`,
    };
    const input = h('textarea', {
      class: 'inline-edit cpp', spellcheck: 'false', autocomplete: 'off', autocapitalize: 'off', wrap: 'off', 'aria-label': 'Code C++ du nœud', style,
    });
    const pre = h('pre', { class: 'inline-edit cpp cf-hl', 'aria-hidden': 'true', style });
    const faults = h('ul', { class: 'cf-problems cf-float', hidden: true, style: { left: style.left, top: (parseFloat(style.top) + parseFloat(style.height)) + 'px' } });
    input.value = String(node.props.text ?? '');

    const commit = () => {
      const text = input.value.replace(/\r/g, '');
      if (text === String(node.props.text ?? '')) return;
      doc.change(() => {
        node.props.text = text;
      });
    };
    const context = () => {
      const all = projectInfo(doc.project)?.macros;
      const macros = new Map();
      for (const m of [...visibleMacros(all, doc.macros, false), ...visibleMacros(all, doc.macros, true)]) {
        if (m.active !== false && m.name) macros.set(m.name, m);
      }
      return {
        pins: allCodePins(node).filter((p) => p.name).map((p) => ({ name: p.name, type: p.type })),
        macros, standard: projectInfo(doc.project)?.standard || 'c++17',
        vis: viCalls(doc.project, doc.name),   // les VI qu'il peut appeler par leur nom (0.55)
      };
    };
    const editor = attachEditor(input, pre, {
      mode: 'code', multiline: true, tabIndents: true, context,
      onProblems: (found) => renderProblems(faults, found, input, 3),
      onKeyDown: (e) => {
        const mod = e.ctrlKey || e.metaKey;
        const key = e.key.toLowerCase();
        // Enregistrer, compiler, exécuter : le texte est d'abord validé, puis le raccourci suit son cours.
        if (e.key === 'F5' || (mod && (key === 's' || key === 'b'))) {
          this.closeEditor(true);
          return true;
        }
        e.stopPropagation();
        if (e.key === 'Escape') {
          this.closeEditor(false);
          return true;
        }
        if (e.key === 'Enter' && mod) {
          e.preventDefault();
          this.closeEditor(true);
          return true;
        }
        return false;
      },
    });

    this.editor = {
      input, commit,
      closeComplete: () => editor.close(),
      remove: () => {
        editor.destroy();
        pre.remove();
        faults.remove();
      },
    };
    input.addEventListener('blur', () => {
      // Un clic dans la liste de complétion ne quitte pas l'éditeur : elle garde le focus de la zone.
      this.closeEditor(true);
    });
    this.wrap.append(pre, input, faults);
    input.focus();
    const rows = input.value.split('\n');
    if (line >= 1 && line <= rows.length) {
      const start = rows.slice(0, line - 1).join('\n').length + (line > 1 ? 1 : 0);
      input.setSelectionRange(start, start + rows[line - 1].length);
      input.scrollTop = Math.max(0, (line - 3) * parseFloat(input.style.lineHeight));
    } else {
      input.setSelectionRange(input.value.length, input.value.length);
    }
    editor.paint();
  }

  // Ouvre le texte d'un nœud de code sur une ligne, une fois le nœud dessiné là où la vue vient de l'amener.
  editCodeAt(id, line) {
    this.render();
    const node = this.doc?.node(id);
    if (isCode(node) && this.geo.has(id)) this.editCode(node, line);
  }

  // Ajoute une broche à un nœud de code (pin absent), ou modifie son nom et son type. Le nom est
  // celui de la variable dans le texte : s'il change, le texte suit.
  async editCodePin(node, side, pin = null) {
    const doc = this.doc;
    const reserved = proj(doc.project).blocks?.reserved;
    const others = allCodePins(node).filter((p) => p.id !== pin?.id).map((p) => p.name);
    const entry = side === 'inputs';
    const state = { name: pin?.name ?? freePinName(node, side), type: isConcrete(pin?.type) ? pin.type : 'f64' };
    const message = h('div', { class: 'field-error', role: 'alert' });
    const result = await askForm({
      title: pin ? `Broche « ${pin.name} »` : (entry ? 'Ajouter une entrée au nœud de code' : 'Ajouter une sortie au nœud de code'),
      okLabel: pin ? 'Valider' : 'Ajouter',
      build: (refresh) => [
        field('Nom', textInput('pin-name', state.name, (value) => {
          state.name = value.trim();
        }), entry ? 'La variable C++ par laquelle le code lit cette valeur.' : 'La variable C++ où le code range ce qu\'il rend.'),
        typeFields(state.type, typeNatures(doc.project, state.type).natures, (type) => {
          state.type = type;
          refresh();
        }, typeNatures(doc.project, state.type).items),
        message,
      ],
      submit: () => {
        const name = (document.querySelector('.dialog [data-key="pin-name"]')?.value ?? state.name).trim();
        const error = pinNameError(name, others, reserved);
        if (error) {
          message.textContent = error;
          return undefined;
        }
        return { name, type: state.type };
      },
    });
    if (!result || this.doc !== doc || !doc.node(node.id)) return;
    doc.change(() => {
      if (!pin) {
        doc.addCodePin(node, side, result.name, result.type);
      } else {
        doc.renameCodePin(node, pin.id, result.name);
        doc.setCodePinType(node, pin.id, result.type);
      }
      // Une broche de plus peut demander un cadre plus haut, un nom plus long un cadre plus large.
      const min = this.minSize(node);
      node.w = Math.max(node.w, min.w);
      node.h = Math.max(node.h, min.h);
      this.growChain(doc.entry(node.id).owner);
    });
    emit('selection');
  }

  removeCodePin(node, id) {
    this.doc.change(() => this.doc.removeCodePin(node, id));
    emit('selection');
  }

  async setCodeTitle(node) {
    const doc = this.doc;
    const title = await askText({
      title: 'Titre du nœud de code', label: 'Titre (vide : « Code C++ »)', value: String(node.props.title ?? ''), validate: () => null,
    });
    if (typeof title !== 'string' || this.doc !== doc || !doc.node(node.id)) return;
    this.applyCodeTitle(node, title);
  }

  applyCodeTitle(node, title) {
    const doc = this.doc;
    const wanted = String(title ?? '').trim();
    if (wanted === String(node.props.title ?? '')) return;
    doc.change(() => {
      if (wanted) node.props.title = wanted;
      else delete node.props.title;
      node.w = Math.max(node.w, this.minSize(node).w);
      this.growChain(doc.entry(node.id).owner);
    });
    emit('selection');
  }

  // ------------------------------------------------------------------------------------------
  // Menus contextuels
  // ------------------------------------------------------------------------------------------

  onContext(e) {
    e.preventDefault();
    if (this.swallowMenu || this.wiring) {
      this.swallowMenu = false;
      this.cancelWiring();
      return;
    }
    if (!this.doc) return;
    const doc = this.doc;
    this.disarm();
    const w = this.toWorld(e.clientX, e.clientY);
    const pinEl = e.target.closest('.pin');
    const wireEl = e.target.closest('.wire');
    const nodeEl = wireEl ? null : e.target.closest('.node');   // comme au clic : le fil avant la structure qui l'entoure

    if (pinEl) {
      const ep = this.pinOf(pinEl);
      const pin = this.pinOffset(ep);
      const owner = doc.node(ep.node);
      const tunnel = owner.tunnels?.find((t) => t.id === ep.pin);
      // Type de ce qu'on créerait pour cette broche. Une entrée générique encore libre prend un flottant,
      // ou un tableau de flottants si elle attend un tableau (y compris un tunnel indexé, vu de dehors).
      const expectsArray = tunnel?.mode === 'index' && tunnel.kind === 'in' && ep.side === 'outer';
      // Une file d'attente encore générique (0.33) : une file de flottants, dont l'inspecteur change les éléments.
      // L'entrée des blocs de bits (0.39), qui ne prend que des entiers : un entier (I32).
      // Un dictionnaire encore générique (0.56) : de chaînes vers des flottants ; sa clé, une chaîne.
      const declared = pin.declared ?? pin.type;
      const declaredBase = splitType(declared).base;
      const type = isConcrete(pin.type) ? pin.type
        : isReference(declared) ? withBase(declaredBase, 'f64')
          : declaredBase === 'dict' ? 'dict<string,f64>'
            : declaredBase === 'key' ? makeType('string', rankOf(declared))
              : makeType(declaredBase === 'int' ? 'i32' : 'f64', Math.max(rankOf(declared), expectsArray ? 1 : 0));
      // Une matrice (0.19) : la constante matrice. Une session d'instrument (0.30) : le bloc qui l'ouvre. Une
      // référence (0.33) : le bloc « Obtenir » qui la crée.
      const session = type === 'instrument_session';
      const obtain = OBTAIN_BLOCKS[splitType(type).base];
      // Un nombre (0.39) : la constante entière ou la constante numérique, de ce type ; de même pour un tableau.
      // Une énumération : sa constante.
      const number = splitType(type).base;
      const family = isIntBase(number) ? 'i32' : isFloatBase(number) ? 'f64' : number;
      const named = rankOf(type) === 0 && isEnum(type) ? type : null;
      // Un dictionnaire de nombres, de booléens ou de chaînes (0.56) : la constante dictionnaire.
      const dict = isDict(type);
      const wanted = session ? 'instrument.open' : obtain ? obtain.block : type === 'mat' ? 'alg.matrix' : named ? 'enum'
        : dict ? (isWritableDict(type) ? 'const.dict' : null)
          : rankOf(type) === 0 ? 'const.' + family : rankOf(type) === 1 ? `const.${family}_array` : null;
      // Pas de constante tableau pour tous les types (un tableau de complexes, 0.17) : rien à proposer.
      const constant = named ? 'enum' : wanted && this.blockDef({ type: wanted }) ? wanted : null;
      // Ce que la constante dit de son type : rien pour celui du bloc (I32, DBL), le type sinon ; l'énumération.
      const constantType = named ? { type: named } : dict ? (constant && type !== this.blockDef({ type: constant })?.outputs?.[0]?.type ? { type } : {})
        : family !== number && constant ? { type } : {};
      // Une broche d'un cluster du projet (0.38) : « Assembler » pose de quoi le composer devant une entrée,
      // « Désassembler » de quoi en lire les champs derrière une sortie, avec tous les champs du type.
      const cluster = rankOf(type) === 0 ? clusterOf(projectTypes(doc.project), splitType(type).base) : null;
      const clusterProps = cluster ? { type: cluster.name, items: (cluster.fields || []).map((f) => f.id) } : null;
      // Une broche qui porte un objet (0.41) : ses méthodes, ses attributs, « Détruire » derrière une sortie ; « Instancier »
      // devant une entrée, et « Cet objet » dans un membre de sa classe.
      const objectItems = isObject(type) ? this.objectItems(splitType(type).base, ep) : null;
      const name = pin.bare ? (ep.pin === 'n' ? 'N' : '') : pin.name;   // les bornes d'une structure n'ont pas de nom à reprendre
      // Registres (0.20) : un tunnel devient un registre ; un registre travaille sur une copie ou une variable.
      const registers = this.registerItems(owner, tunnel).filter(Boolean);
      // Tunnel d'une boucle : indexer ou non. (Sur une condition, seul le retrait d'une indexation a un sens.)
      const indexed = tunnel?.mode === 'index';
      const indexing = tunnel && tunnel.kind !== 'shift' && (indexed || isLoop(owner)) ? {
        label: tunnel.kind === 'in'
          ? (indexed ? 'Passer le tableau entier' : 'Indexer le tableau (un élément par itération)')
          : (indexed ? 'Garder la dernière valeur' : 'Réunir les valeurs en tableau'),
        action: () => doc.change(() => doc.setTunnelIndexing(owner, tunnel.id, !indexed)),
      } : null;
      const removeTunnel = tunnel ? {
        label: tunnel.kind === 'shift' ? 'Supprimer le registre à décalage' : tunnel.kind === 'pass' ? 'Supprimer le passage' : 'Supprimer le tunnel',
        danger: true,
        action: () => doc.change(() => doc.removeTunnel(owner, tunnel.id)),
      } : null;
      // Broche d'un nœud de code : elle se renomme, change de type, de rang, ou se retire.
      const side = ep.dir === 'out' ? 'outputs' : 'inputs';
      const mine = isCode(owner) ? codePins(owner, side) : [];
      const rank = mine.findIndex((p) => p.id === ep.pin);
      const codePin = rank < 0 ? [] : [
        '-',
        { label: 'Nom et type de la broche…', action: () => this.editCodePin(owner, side, mine[rank]).catch(reportError) },
        { label: 'Monter', disabled: rank === 0, action: () => doc.change(() => doc.moveCodePin(owner, ep.pin, -1)) },
        { label: 'Descendre', disabled: rank === mine.length - 1, action: () => doc.change(() => doc.moveCodePin(owner, ep.pin, 1)) },
        { label: 'Retirer cette broche', danger: true, action: () => this.removeCodePin(owner, ep.pin) },
      ];
      // Broche d'une ligne : un champ d'« Assembler » ou de « Désassembler » (0.40), une ligne de « Propriétés » (0.42). Sa
      // ligne se change d'ici, et s'en va. La broche porte le texte de la ligne.
      const shownLine = this.lineItems(owner, (owner.props.items || []).indexOf(ep.pin));
      if (ep.dir === 'out') {
        // Dans une séquence : la valeur peut passer aux cadres suivants (c'est la seule façon de le
        // faire quand la séquence est empilée, où un fil ne se tire pas d'un cadre à l'autre).
        const onward = this.passTarget(ep);
        showMenu(e.clientX, e.clientY, [
          ...shownLine,
          indexing,
          ...registers,
          indexing || registers.length ? '-' : null,
          { label: 'Créer une variable', action: () => this.attach({ type: 'var', props: { access: 'write', scope: 'local', name } }, ep, 40) },
          { label: 'Créer une sortie du VI', action: () => this.attach({ type: 'var', props: { access: 'write', scope: 'out', name } }, ep, 40) },
          // Un graphe de cette valeur (0.60) : une variable locale, et son indicateur sur la face-avant.
          ...plotStyles(type, (t) => clusterOf(projectTypes(doc.project), t)?.fields || []).map((style) => ({
            label: `Tracer sur un ${PLOTS[style].toLowerCase().replace('xy', 'XY')}`,
            action: () => {
              this.attach({ type: 'var', props: { access: 'write', scope: 'local', name: name || PLOTS[style].toLowerCase().replace('xy', 'XY'), panel: { style } } }, ep, 40);
              toast('Le graphe est sur la face-avant de ce VI (Ctrl+E).', 'info', 5000);
            },
          })),
          cluster ? { label: `Désassembler ${cluster.name}`, action: () => this.attach({ type: 'unbundle', props: clusterProps, inPin: 'o' }, ep, 60) } : null,
          ...(objectItems?.out || []),
          objectItems?.out.length ? '-' : null,
          onward ? { label: 'Passer cette valeur aux cadres suivants', action: () => this.passOn(ep, onward) } : null,
          removeTunnel ? '-' : null,
          removeTunnel,
          ...codePin,
        ]);
      } else {
        const wired = this.wireInto(ep);
        // Une entrée qui attend certaines valeurs (choices.js) : la constante prend la première, et la
        // liste s'ouvre pour en choisir une autre ou en saisir une.
        const ctx = this.ctx || this.context();
        const expected = ep.side === 'inner' ? [] : expectedAt(doc, ctx, ep.node, ep.pin).filter((v) => fitsType(type, v));
        const constantItem = expected.length ? { type: constant, props: { ...constantType, value: expected[0] }, pickValue: true }
          : { type: constant, props: { ...constantType }, pickValue: !!named, pin: obtain?.block === constant ? obtain.pin : undefined };
        // Assez loin de l'entrée pour qu'aucune des valeurs proposées, chevron compris, ne la recouvre ; ni
        // aucun des noms d'une énumération.
        const offered = named ? (enumValues(named) || []).map((v) => v.id) : expected;
        const constantDx = offered.length
          ? -Math.max(90, ...offered.map((value) => describeNode({ id: '', type: constant, props: { ...constantType, value } }, ctx).w + 40))
          : -90;
        // Une entrée qui attend un chemin (paths.js) : le choisir sur le disque pose la constante qui le porte.
        const wanted = ep.side !== 'inner' && constant === 'const.string' ? pathAt(doc, ctx, ep.node, ep.pin) : null;
        showMenu(e.clientX, e.clientY, [
          ...shownLine,
          indexing,
          ...registers,
          indexing || registers.length ? '-' : null,
          wanted ? { label: browseLabel(wanted.kind), action: () => this.attachPath(ep, wanted) } : null,
          constant ? {
            label: session ? 'Ouvrir un instrument' : obtain ? obtain.label : 'Créer une constante',
            action: () => this.attach(constantItem, ep, session || obtain ? -180 : constantDx),
          } : null,
          // Une liaison s'ouvre de plusieurs façons (0.35) : les autres blocs qui en rendent une.
          ...(constant && obtain?.more ? obtain.more : [])
            .filter((block) => this.blockDef({ type: block }))
            .map((block) => ({ label: this.blockDef({ type: block }).name, action: () => this.attach({ type: block, props: {} }, ep, -180) })),
          // Le cadenas d'une section exclusive prend aussi un verrou lecteurs-écrivain ou un sémaphore (0.34).
          ...(owner.type === 'exclusive' && ep.pin === 'lock' && ep.side !== 'inner' ? ['mutex', 'rwlock', 'semaphore'] : [])
            .filter((base) => OBTAIN_BLOCKS[base].block !== constant)
            .map((base) => ({ label: OBTAIN_BLOCKS[base].label, action: () => this.attach({ type: OBTAIN_BLOCKS[base].block, props: {} }, ep, -180) })),
          cluster ? { label: `Assembler ${cluster.name}`, action: () => this.attach({ type: 'bundle', props: clusterProps }, ep, -240) } : null,
          ...(objectItems?.in || []),
          // Devant une entrée qui attend un chemin, la lecture porte un petit dossier de plus : elle se pose plus loin.
          { label: 'Créer une variable', action: () => this.attach({ type: 'var', props: { access: 'read', scope: 'local', name, dataType: type } }, ep, wanted ? -130 : -110) },
          { label: 'Créer une entrée du VI', action: () => this.attach({ type: 'var', props: { access: 'read', scope: 'in', name, dataType: type } }, ep, wanted ? -130 : -110) },
          wired || removeTunnel ? '-' : null,
          wired ? { label: 'Supprimer le fil', danger: true, action: () => doc.change(() => doc.removeWires([wired.id])) } : null,
          removeTunnel,
          ...codePin,
        ]);
      }
      return;
    }

    if (nodeEl) {
      const id = nodeEl.dataset.id;
      if (!doc.sel.nodes.has(id)) {
        this.select([id]);
        this.updateSelectionClasses();
      }
      const node = doc.node(id);
      const many = doc.sel.nodes.size > 1;
      const variable = node.type === 'var' && !many;
      const write = node.props.access === 'write';
      const target = variable ? doc.resolve(node.props.var) : null;
      // Bloc de bibliothèque ou appel de sous-VI : il se remplace par un autre ; nombre d'entrées réglable.
      const block = !many && (node.type === 'subvi' || !!this.blockDef(node));
      const range = !many ? this.countRange(node) : null;
      const loops = !many && isLoop(node) ? ['while', 'for', 'timed'].filter((t) => t !== node.type) : [];
      const code = !many && isCode(node);
      // Un bloc booléen qui a une forme de porte logique : le réglage du workspace se change d'ici aussi.
      const gate = !many && !!GATES[this.blockDef(node)?.gate];
      const gates = gatesOn();
      // Un nœud à lignes : celle qui est sous le pointeur — un champ d'« Assembler » ou de « Désassembler » (0.40), une ligne
      // de « Propriétés » — se change et se retire d'ici ; celles de « Propriétés » d'un objet (0.42), toutes à la fois aussi.
      // De même « Propriétés » d'un élément de l'IHM (format 47), qui choisit d'abord ce qu'il vise.
      const objprop = !many && (node.type === 'objprop' || isIhmProp(node));
      const shownLine = !many ? this.lineItems(node, this.lineIndexAt(node, w)) : [];
      const aim = !many && (isIhmProp(node) || isIhmCall(node)) ? this.ihmAimItems(node) : null;
      const does = !many && isIhmCall(node) ? this.ihmMethodItems(node) : null;
      // Une constante ou une variable qu'attend un chemin (paths.js) : le navigateur de fichiers, comme par son petit dossier.
      const browsed = !many ? this.measure(node).browse : null;
      showMenu(e.clientX, e.clientY, [
        browsed ? { label: browseLabel(browsed.kind), action: () => this.browsePathSoon(id) } : null,
        browsed ? '-' : null,
        aim,
        does,
        aim ? '-' : null,
        ...shownLine,
        objprop ? { label: 'Tout changer en lecture', action: () => this.objPropAll(node, false) } : null,
        objprop ? { label: 'Tout changer en écriture', action: () => this.objPropAll(node, true) } : null,
        objprop ? '-' : null,
        code ? { label: 'Modifier le code', hint: 'double-clic', action: () => this.editCode(node) } : null,
        code ? { label: 'Ajouter une entrée…', action: () => this.editCodePin(node, 'inputs').catch(reportError) } : null,
        code ? { label: 'Ajouter une sortie…', action: () => this.editCodePin(node, 'outputs').catch(reportError) } : null,
        code ? { label: 'Titre…', action: () => this.setCodeTitle(node).catch(reportError) } : null,
        code ? '-' : null,
        block ? { label: 'Remplacer par…', action: () => this.replaceWith(id, e.clientX, e.clientY) } : null,
        range ? { label: range.add, disabled: range.count >= range.max, action: () => this.setInputCount(id, range.count + 1) } : null,
        range ? { label: range.remove, disabled: range.count <= range.min, action: () => this.setInputCount(id, range.count - 1) } : null,
        gate ? {
          label: gates ? 'Dessiner les blocs booléens avec leur symbole' : 'Dessiner les blocs booléens en portes logiques',
          action: () => saveSettings({ gates: !gates }).catch(reportError),
        } : null,
        block ? '-' : null,
        loops.length ? { label: 'Remplacer par', items: loops.map((t) => ({ label: 'Une ' + STRUCT[t].title.toLowerCase(), action: () => this.changeLoop(id, t) })) } : null,
        variable ? {
          label: write ? 'Passer en lecture' : 'Passer en écriture',
          disabled: !write && !!target?.const,   // une constante ne s'écrit pas
          action: () => doc.change(() => doc.setAccess(node, write ? 'read' : 'write')),
        } : null,
        variable ? { label: 'Choisir une autre variable…', action: () => this.pickVariableSoon(id) } : null,
        target?.scope === 'global' ? { label: 'Ouvrir les variables globales', action: () => openGlobals(doc.project) } : null,
        variable ? '-' : null,
        node.type === 'subvi' && !many ? { label: 'Ouvrir le sous-VI', action: () => openVi(doc.project, node.props.vi).catch(reportError) } : null,
        this.memberOf(node) && !many ? {
          label: { new: 'Ouvrir le constructeur', invoke: 'Ouvrir la méthode', delete: 'Ouvrir le destructeur' }[node.type],
          action: () => openVi(doc.project, this.memberOf(node)).catch(reportError),
        } : null,
        node.type === 'invoke' && !many ? this.methodMenu(node) : null,
        !many ? this.overloadMenu(node) : null,
        isClassNode(node) && !many ? this.classMenu(node) : null,
        isLoop(node) && !many ? { label: 'Ajouter un registre à décalage', action: () => this.addShiftRegister(node, w.y) } : null,
        ...(isStructure(node) && !many ? this.structureMenu(node, w) : []),
        (node.type === 'subvi' || isStructure(node)) && !many ? '-' : null,
        {
          label: 'Placer dans',
          items: [
            { label: 'Une boucle While', action: () => this.wrapSelection('while') },
            { label: 'Une boucle For', action: () => this.wrapSelection('for') },
            { label: 'Une boucle cadencée', action: () => this.wrapSelection('timed') },
            '-',
            { label: 'Une condition', action: () => this.wrapSelection('case') },
            { label: 'Une séquence', action: () => this.wrapSelection('sequence') },
            { label: 'Une gestion d\'erreur', action: () => this.wrapSelection('try') },
            { label: 'Une désactivation', action: () => this.wrapSelection('disable') },
            { label: 'Une tâche', action: () => this.wrapSelection('task') },   // en même temps que le reste (0.29)
            { label: 'Une section exclusive', action: () => this.wrapSelection('exclusive') },   // sous un verrou (0.33)
            '-',
            { label: '#ifdef…', action: () => this.wrapSelection('disable', 'ifdef') },   // compilation conditionnelle (0.28)
            { label: '#ifndef…', action: () => this.wrapSelection('disable', 'ifndef') },
            { label: '#if…', action: () => this.wrapSelection('disable', 'if') },
            { label: 'Une spécialisation', action: () => this.wrapSelection('specialize') },   // un cadre par sorte de type (0.57)
          ],
        },
        { label: 'Désactiver ce code', action: () => this.wrapSelection('disable') },
        { label: many ? 'Créer un sous-VI à partir de la sélection…' : 'Créer un sous-VI à partir de ce bloc…', action: () => this.extractSubVi().catch(reportError) },
        ...nodeItems(doc),
        '-',
        { label: 'Dupliquer', hint: 'Ctrl+D', action: () => this.duplicate() },
        { label: 'Copier', hint: 'Ctrl+C', action: () => this.copy() },
        { label: 'Couper', hint: 'Ctrl+X', action: () => this.cut() },
        '-',
        isStructure(node) && !many ? { label: UNWRAP[node.type], action: () => this.unwrapStructure(id).catch(reportError) } : null,
        { label: many ? 'Supprimer la sélection' : (isStructure(node) ? 'Supprimer avec son contenu' : 'Supprimer'), hint: 'Suppr', danger: true, action: () => this.deleteSelection() },
      ]);
      return;
    }

    if (wireEl) {
      const id = wireEl.dataset.id;
      if (!doc.sel.wires.has(id)) this.select([], [id]);
      this.updateSelectionClasses();
      const chosen = [...doc.sel.wires].map((wid) => doc.wireEntry(wid)?.wire).filter((wire) => wire?.route);
      const many = doc.sel.wires.size > 1;
      // Structures que ce fil croise sans y être câblé : il peut y être passé, par deux tunnels.
      const crossed = many ? [] : this.crossedBy(id);
      const titles = crossed.map((node) => 'la ' + STRUCT[node.type].title.replace(/^./, (c) => c.toLowerCase()));
      showMenu(e.clientX, e.clientY, [
        ...crossed.map((node, k) => ({
          label: 'Faire passer par ' + titles[k] + (titles.filter((t) => t === titles[k]).length > 1 ? ` (n° ${k + 1} depuis la gauche)` : ''),
          action: () => this.threadWire(id, [node]),
        })),
        crossed.length > 1 ? { label: 'Faire passer par toutes ces structures', action: () => this.threadWire(id, crossed) } : null,
        crossed.length ? '-' : null,
        many ? null : { label: 'Brancher un fil ici', hint: 'Ctrl+clic', action: () => this.startBranch(id, w, null, true) },
        {
          label: 'Tracé automatique',
          disabled: !chosen.length,
          action: () => doc.change(() => {
            for (const wire of chosen) delete wire.route;
          }),
        },
        ...wireItems(doc, id),
        '-',
        { label: many ? 'Supprimer les fils' : 'Supprimer le fil', hint: 'Suppr', danger: true, action: () => this.deleteSelection() },
      ]);
      return;
    }

    // Fond : le menu de pose, pour choisir ce qui vient à cet endroit.
    showPose(e.clientX, e.clientY, catalog(doc), (item) => {
      this.addNode(item, w.x, w.y - 10);
      this.svg.focus();
    });
  }

  // Structures de son diagramme qu'un fil croise sans y être câblé, et par lesquelles il pourrait
  // passer : son tracé les coupe, sa source est à gauche de leur bord gauche et sa destination à
  // droite de leur bord droit. De gauche à droite, sans deux structures qui se recouvrent en largeur.
  crossedBy(id) {
    const line = this.lines.get(id);
    const entry = this.doc.wireEntry(id);
    if (!line?.pts || !entry) return [];
    const { wire } = entry;
    const list = [];
    for (const node of line.diagram.nodes) {
      if (!isStructure(node) || node.id === wire.from[0] || node.id === wire.to[0]) continue;
      if (!(line.a.x1 <= node.x && node.x + node.w <= line.a.x2)) continue;
      // Un segment horizontal ou vertical coupe le rectangle si leurs étendues se chevauchent.
      const cuts = line.pts.some(([x1, y1], k) => {
        if (k + 1 >= line.pts.length) return false;
        const [x2, y2] = line.pts[k + 1];
        return Math.max(x1, x2) > node.x && Math.min(x1, x2) < node.x + node.w && Math.max(y1, y2) > node.y && Math.min(y1, y2) < node.y + node.h;
      });
      if (cuts) list.push(node);
    }
    list.sort((p, q) => p.x - q.x);
    let edge = -Infinity;
    return list.filter((node) => {
      if (node.x < edge) return false;
      edge = node.x + node.w;
      return true;
    });
  }

  // Fait passer un fil déjà posé par des structures de son diagramme (voir Doc.thread).
  threadWire(id, through) {
    const doc = this.doc;
    const entry = doc.wireEntry(id);
    if (!entry || !through.length) return;
    const scope = { owner: entry.owner, frame: entry.frame };
    const out = this.endOf(entry.wire.from, 'out', scope);
    const inp = this.endOf(entry.wire.to, 'in', scope);
    const a = this.pinAbs(out);
    const b = this.pinAbs(inp);
    doc.change(() => {
      doc.removeWires([id]);
      doc.thread(out, inp, through, { srcY: a?.y, dstY: b?.y });
    });
  }

  // Définition du bloc de bibliothèque d'un nœud ; rien pour une variable, une structure, un sous-VI.
  blockDef(node) {
    return node && this.doc ? proj(this.doc.project).blocks?.byId.get(node.type) || null : null;
  }

  // Ce qui règle le nombre d'entrées d'un nœud : la définition d'un bloc, ou celle d'un appel de sous-VI
  // dont une entrée se répète (0.18, blocks.js).
  repeatDef(node) {
    if (node?.type === 'subvi' && this.doc) return subviDef(proj(this.doc.project).analysis?.vis?.[node.props.vi]?.interface);
    if (node?.type === 'macrocall') return this.macroCallDefOf(node);   // les arguments de « ... » (0.28)
    return this.blockDef(node);
  }

  // Annonce des fils qu'un changement de bloc a laissés sans broche : rien ne se perd sans le dire.
  // (tellLost, plus haut, dit la même chose des fils qu'un changement de cadre n'a pas pu refaire.)
  tellDropped(lost) {
    if (lost > 0) toast(lost === 1 ? 'Un fil n\'a pas pu suivre : il a été retiré.' : `${lost} fils n'ont pas pu suivre : ils ont été retirés.`, 'info', 5000);
  }

  // Ce que règlent la poignée, le menu et le compteur d'un nœud : les entrées d'un bloc ou d'un appel,
  // les propriétés d'un nœud de propriétés (0.19), les champs d'« Assembler » et de « Désassembler » (0.38).
  countRange(node) {
    if (isIhmProp(node)) return this.doc ? ihmItemRange(node, this.doc) : null;   // les réglages d'un élément de l'IHM (format 47)
    if (hasItems(node)) {
      return this.doc ? itemRange(node, proj(this.doc.project).blocks, projectTypes(this.doc.project), this.doc.cls || null, proj(this.doc.project).analysis) : null;
    }
    return inputRange(this.repeatDef(node), node?.props);
  }

  // Ce dont un nœud montre des éléments : son type de valeur, ou son type du projet (blocks.js, itemsClass). Les
  // attributs privés d'une classe (0.41) ne se montrent que dans ses membres.
  itemsClassOf(node) {
    if (isIhmProp(node)) return this.doc ? ihmItemsClass(node, this.doc) : null;
    return this.doc ? itemsClass(node, proj(this.doc.project).blocks, projectTypes(this.doc.project), this.doc.cls || null, proj(this.doc.project).analysis) : null;
  }

  // Le membre de classe qu'exécute un nœud d'une classe (0.41), sa clé ; null s'il n'en exécute aucun.
  memberOf(node) {
    if (!this.doc || !isClassNode(node) || node.type === 'self') return null;
    const def = classDef(node, projectTypes(this.doc.project), proj(this.doc.project).analysis, projectInfo(this.doc.project)?.members,
      { cls: this.doc.cls, member: this.doc.member, role: this.doc.role });
    return def?.member ? memberKey(def.owner || def.cls.name, def.member.name) : null;
  }

  // Les méthodes qu'un nœud « Méthode » peut exécuter : celles de sa classe, puis celles dont elle hérite (0.44), chacune
  // si elle se nomme d'ici (privée, protégée : blocks.js, reachable).
  methodsOf(cls) {
    return classMethods(projectTypes(this.doc.project), projectInfo(this.doc.project)?.members || {}, cls, this.doc.cls || null);
  }

  // Le libellé d'une méthode dans un menu (0.45) : le nom de sa fonction, et ses entrées quand elle en a plusieurs.
  methodLabel(x, all) {
    const fn = fnOf(x.m);
    const keys = all.filter((y) => fnOf(y.m) === fn).map((y) => memberKey(y.cls, y.name));
    if (keys.length < 2) return fn;
    return `${fn} ${overloadSig(this.doc.project, memberKey(x.cls, x.name), keys) || `« ${x.name} »`}`;
  }

  // Le menu « Méthode » d'un nœud « Méthode » : une autre méthode de la classe. Une autre surcharge de la même fonction
  // (0.45) garde les fils des broches de même nom.
  methodMenu(node) {
    const methods = this.methodsOf(node.props.type);
    if (!methods.length) return null;
    const current = methods.find((m) => m.name === node.props.method);
    return {
      label: 'Méthode',
      items: methods.map((m) => ({
        label: (m.name === node.props.method ? '✓ ' : '') + this.methodLabel(m, methods),
        action: () => (current && m.name !== current.name && fnOf(m.m) === fnOf(current.m) ? this.switchOverload(node.id, { ...node.props, method: m.name })
          : this.setClassProps(node.id, { ...node.props, method: m.name })),
      })),
    };
  }

  // Le menu « Surcharge » d'un appel de sous-VI (0.45) : une autre fonction de même nom ; « Constructeur » d'« Instancier »,
  // ou de « Méthode parente » dans un constructeur : un autre constructeur. Les fils suivent les broches de même nom.
  overloadMenu(node) {
    const doc = this.doc;
    if (node.type === 'subvi') {
      const group = viOverloads(doc.project, node.props.vi);
      if (!group.length) return null;
      return {
        label: 'Surcharge',
        items: group.map((vi) => ({
          label: (vi === node.props.vi ? '✓ ' : '') + shownText(viShown(doc.project, vi)),
          action: () => vi !== node.props.vi && this.switchOverload(node.id, { ...node.props, vi }),
        })),
      };
    }
    const members = projectInfo(doc.project)?.members || {};
    const found = node.type === 'new' ? constructorsOf(projectTypes(doc.project), members, node.props.type)
      : node.type === 'parent' && doc.role === 'constructor' && doc.cls ? constructorsOf(projectTypes(doc.project), members, doc.cls, true) : null;
    if (!found || found.list.length < 2) return null;
    const current = node.props.ctor || found.list[0].name;
    return {
      label: 'Constructeur',
      items: found.list.map((m) => ({
        label: (m.name === current ? '✓ ' : '') + shownText(memberShown(doc.project, found.cls, m)),
        action: () => m.name !== current && this.switchOverload(node.id, { ...node.props, ctor: m.name }),
      })),
    };
  }

  // Le menu « Classe » d'un nœud d'une classe (0.42) : une autre classe du projet.
  classMenu(node) {
    const classes = projectTypes(this.doc.project).filter((t) => t.kind === 'class');
    if (!classes.length || node.type === 'self' || node.type === 'parent') return null;
    // « Instancier » (0.44) : une interface ne s'instancie pas, une classe abstraite non plus.
    const abstract = (t) => t.interface || !!proj(this.doc.project).analysis?.types?.[t.name]?.abstract;
    return {
      label: 'Classe',
      items: classes.map((t) => ({
        label: (t.name === node.props.type ? '✓ ' : '') + t.name,
        disabled: node.type === 'new' && abstract(t) && t.name !== node.props.type,
        hint: node.type === 'new' && abstract(t) ? (t.interface ? 'interface' : 'abstraite') : undefined,
        action: () => this.retarget(node.id, t.name),
      })),
    };
  }

  // Ce que deviennent les réglages d'un nœud d'une classe qui passe à la classe cls (0.42) : « Méthode » garde sa méthode
  // si cls en a une du même nom, et prend sinon sa première ; « Propriétés » garde ses lignes dont l'attribut se retrouve
  // dans cls, par son nom, dans le même sens, ou prend sinon une ligne.
  classPropsFor(node, cls) {
    const types = projectTypes(this.doc.project);
    const props = { ...node.props, type: cls };
    if (node.type === 'invoke') {
      const methods = this.methodsOf(cls);
      props.method = methods.some((m) => m.name === node.props.method) ? node.props.method : methods[0]?.name || '';
    }
    // « Instancier » (0.45) : le constructeur choisi, s'il est de la nouvelle classe aussi ; sinon son premier.
    if (node.type === 'new' && node.props.ctor) {
      const found = constructorsOf(types, projectInfo(this.doc.project)?.members || {}, cls);
      if (!found?.list.some((m) => m.name === node.props.ctor)) delete props.ctor;
    }
    if (node.type === 'objprop') {
      const before = classTypeOf(types, node.props.type);
      const choices = objPropChoices(classTypeOf(types, cls), this.doc.cls || null, proj(this.doc.project).analysis, types);
      const kept = [];
      for (const s of node.props.items || []) {
        const { write, id } = objPropItem(s);
        const name = before ? classField(types, before, id)?.field.name : undefined;   // un attribut hérité aussi (0.44)
        const c = choices.find((x) => x.name === name && (write ? x.write : x.read));
        const text = c ? objPropText(c.id, write) : null;
        if (text && !kept.includes(text)) kept.push(text);
      }
      props.items = kept.length ? kept : resizeObjItems([], 1, choices);
    }
    return props;
  }

  retarget(id, cls) {
    const node = this.doc.node(id);
    if (!node || node.props.type === cls) return;
    this.setClassProps(id, this.classPropsFor(node, cls));
  }

  // « Propriétés » d'un objet (0.42) : ce que sa classe offre d'ici (blocks.js, objPropChoices). « Propriétés » d'un élément
  // de l'IHM (format 47) : les réglages de ce qu'il vise (ihmprops.js, ihmChoices), sous la même forme.
  objPropChoicesOf(node) {
    if (isIhmProp(node)) return ihmChoices(node, this.doc);
    const types = projectTypes(this.doc.project);
    return objPropChoices(classTypeOf(types, node.props.type), this.doc.cls || null, proj(this.doc.project).analysis, types);
  }

  // Le rang de la ligne d'un nœud à lignes à la hauteur de ce point (w : coordonnées du diagramme) ; -1 ailleurs.
  lineIndexAt(node, w) {
    if (!hasItems(node)) return -1;
    const y = w.y - this.doc.origin(node).y;
    const g = describeNode(node, this.ctx || this.context());
    const p = [...g.inputs, ...g.outputs].find((q) => q.id !== 'o' && q.id !== 'out' && Math.abs(q.y - y) <= 10);
    return p ? (node.props.items || []).indexOf(p.id) : -1;
  }

  // Ce qu'offre le menu de la k-ième ligne d'un nœud à lignes : la changer, puis la retirer.
  lineItems(node, k) {
    if (!hasItems(node) || k < 0 || k >= (node.props.items || []).length) return [];
    const change = node.type === 'objprop' || isIhmProp(node) ? this.objPropLineItems(node, k) : [this.fieldMenu(node, k)];
    const range = this.countRange(node);
    return [...change, { label: 'Retirer cette ligne', disabled: !range || range.count <= range.min, action: () => this.removeItem(node.id, k) }, '-'];
  }

  // Le menu de la k-ième ligne de « Propriétés » (0.42) : un autre attribut, dans le même sens ; passer en lecture ou en
  // écriture. Hors de sa classe, un attribut privé ne se lit que par son getter, ne s'écrit que par son setter. Pour un
  // élément de l'IHM (format 47) : un autre réglage ; quelques-uns se lisent sans s'écrire.
  objPropLineItems(node, k) {
    const items = node.props.items || [];
    if (k < 0 || k >= items.length) return [];
    const { write, id } = objPropItem(items[k]);
    const ihm = isIhmProp(node);
    const choices = this.objPropChoicesOf(node);
    const current = choices.find((c) => c.id === id);
    const pick = {
      label: ihm ? 'Choisir le réglage' : 'Choisir l\'attribut',
      items: choices.filter((c) => (write ? c.write : c.read)).map((c) => {
        const text = objPropText(c.id, write);
        const taken = text !== items[k] && items.includes(text);
        const via = write ? c.set : c.get;
        return {
          label: (c.id === id ? '✓ ' : '') + c.name + (via ? ` (par ${via})` : ''),
          disabled: taken,
          hint: taken ? 'déjà montré' : undefined,
          action: () => {
            if (text !== items[k]) this.setMemberItem(node.id, k, text);
          },
        };
      }),
    };
    const other = objPropText(id, !write);
    const possible = current && (write ? current.read : current.write);
    const toggle = {
      label: write ? 'Changer en lecture' : 'Changer en écriture',
      disabled: !possible || items.includes(other),
      hint: items.includes(other) ? 'déjà sur le nœud' : current && !possible ? (ihm ? 'ne s\'écrit pas' : write ? 'pas de getter' : 'pas de setter') : undefined,
      action: () => this.setObjPropItems(node.id, items.map((s, j) => (j === k ? other : s))),
    };
    return [pick.items.length ? pick : null, toggle];
  }

  // La k-ième ligne d'un nœud à lignes s'en va : une propriété, un attribut, un champ, un réglage. Les autres gardent leurs
  // fils ; celui de sa broche tombe.
  removeItem(id, k) {
    const doc = this.doc;
    const node = doc.node(id);
    const range = node ? this.countRange(node) : null;
    const items = node?.props.items || [];
    if (!hasItems(node) || !range || items.length <= range.min || k < 0 || k >= items.length) return;
    let lost = 0;
    doc.change(() => {
      lost = doc.setItems(node, items.filter((x, j) => j !== k));
    });
    this.tellDropped(lost);
  }

  // Toutes les lignes de « Propriétés » en écriture (write), ou en lecture : celles qui le peuvent (objPropAllItems).
  objPropAll(node, write) {
    this.setObjPropItems(node.id, objPropAllItems(node.props.items || [], this.objPropChoicesOf(node), write));
  }

  // Les lignes de « Propriétés » (0.42) changent de sens : les fils des broches qui disparaissent tombent.
  setObjPropItems(id, items) {
    const doc = this.doc;
    const node = doc.node(id);
    if (!node || (node.type !== 'objprop' && !isIhmProp(node)) || JSON.stringify(items) === JSON.stringify(node.props.items || [])) return;
    let lost = 0;
    doc.change(() => {
      lost = doc.setItems(node, items);
      this.growChain(doc.entry(id).owner);
    });
    emit('selection');
    this.tellDropped(lost);
  }

  // Le menu « Viser » de « Propriétés » et de « Méthode » d'un élément de l'IHM (formats 47 et 52) : ce que le nœud peut
  // viser, sorte par sorte ; l'élément qui arrive sur un fil (format 54), la fenêtre, d'un seul geste.
  ihmAimItems(node) {
    const call = isIhmCall(node);
    const targets = call ? callTargets(this.doc) : ihmTargets(this.doc);
    const now = ihmTarget(node);
    const item = (sort, [id, name]) => ({
      label: (now?.sort === sort && now.id === id ? '✓ ' : '') + name,
      action: () => this.setIhmTarget(node.id, sort, id),
    });
    const sorts = (call ? CALL_SORTS : AIM_SORTS).filter(([sort]) => targets[sort].length)
      .map(([sort, label]) => (sort === 'window' || sort === 'wired' ? item(sort, targets[sort][0]) : { label, items: targets[sort].map((one) => item(sort, one)) }));
    return { label: 'Viser', items: sorts };
  }

  // Le menu « Faire » de « Méthode » (format 52) : les méthodes de ce que le nœud vise.
  ihmMethodItems(node) {
    const offered = ihmMethods(node, this.doc);
    return {
      label: 'Faire',
      items: offered.length
        ? offered.map((m) => ({ label: (m.id === node.props.method ? '✓ ' : '') + m.name, action: () => this.setIhmMethod(node.id, m.id) }))
        : [{ label: ihmTarget(node) ? 'Rien à faire faire à cette cible' : 'Choisissez d\'abord ce qu\'il vise', disabled: true }],
    };
  }

  // « Propriétés » d'un élément de l'IHM vise autre chose : ses lignes que la nouvelle cible offre aussi restent, avec
  // leurs fils ; les fils des broches qui disparaissent tombent. De même « Méthode », et sa méthode.
  setIhmTarget(id, sort, target) {
    const node = this.doc.node(id);
    const now = ihmTarget(node);
    if (!node || !(isIhmProp(node) || isIhmCall(node)) || (now && now.sort === sort && now.id === target)) return;
    this.setIhmProps(node, (isIhmCall(node) ? ihmCallFor : ihmPropsFor)(node, sort, target, this.doc));
  }

  // La sorte d'élément qu'un nœud attend sur son fil (format 54), ou rien : ce qu'il offre, et ses lignes qu'elle n'a pas s'en
  // vont.
  setIhmKind(id, kind) {
    const node = this.doc.node(id);
    if (ihmTarget(node)?.sort !== 'wired' || (node.props.kind || '') === kind) return;
    this.setIhmProps(node, (isIhmCall(node) ? ihmCallFor : ihmPropsFor)(node, 'wired', kind, this.doc));
  }

  // « Méthode » fait faire autre chose à ce qu'il vise (format 52) : les fils des entrées que la nouvelle méthode a aussi
  // restent.
  setIhmMethod(id, method) {
    const node = this.doc.node(id);
    if (isIhmCall(node) && node.props.method !== method) this.setIhmProps(node, { ...node.props, method });
  }

  setIhmProps(node, props) {
    const doc = this.doc;
    const { id } = node;
    const def = (this.ctx || this.context()).ihm({ ...node, props });
    const pins = { ins: new Set(def.inputs.map((p) => p.id)), outs: new Set(def.outputs.map((p) => p.id)) };
    let lost = 0;
    doc.change(() => {
      lost = doc.setMember(node, props, pins);
      this.growChain(doc.entry(id).owner);
    });
    emit('selection');
    this.tellDropped(lost);
  }

  // Ce qu'offre une broche qui porte un objet de la classe cls (0.41) : derrière une sortie, ses méthodes, « Propriétés »
  // pour lire ou écrire ses attributs (0.42), « Détruire » ; devant une entrée, « Instancier », et « Cet objet » dans un
  // membre.
  objectItems(cls, ep) {
    const t = classTypeOf(projectTypes(this.doc.project), cls);
    if (!t) return null;
    const own = this.doc.cls === cls;
    const choices = objPropChoices(t, this.doc.cls || null, proj(this.doc.project).analysis, projectTypes(this.doc.project));
    const readable = choices.find((c) => c.read);
    const writable = choices.find((c) => c.write);
    const methods = this.methodsOf(cls);
    return {
      out: [
        methods.length ? {
          label: 'Appeler une méthode',
          items: methods.map((m) => ({ label: this.methodLabel(m, methods), action: () => this.attach({ type: 'invoke', props: { type: cls, method: m.name }, inPin: 'o' }, ep, 60) })),
        } : null,
        readable ? { label: 'Lire une propriété', action: () => this.attach({ type: 'objprop', props: { type: cls, items: [readable.id] }, inPin: 'o' }, ep, 60) } : null,
        writable ? { label: 'Écrire une propriété', action: () => this.attach({ type: 'objprop', props: { type: cls, items: ['=' + writable.id] }, inPin: 'o' }, ep, 60) } : null,
        { label: 'Détruire l\'objet', action: () => this.attach({ type: 'delete', props: { type: cls }, inPin: 'o' }, ep, 60) },
      ].filter(Boolean),
      in: [
        { label: `Instancier ${cls}`, action: () => this.attach({ type: 'new', props: { type: cls } }, ep, -180) },
        own ? { label: 'Cet objet', action: () => this.attach({ type: 'self', props: { type: cls } }, ep, -110) } : null,
      ].filter(Boolean),
    };
  }

  // Une autre surcharge (0.45) du VI, de la méthode ou du constructeur qu'exécute le nœud : props, ses nouvelles propriétés.
  // Chaque fil suit sa broche : vers celle du même nom, puis, dans l'ordre, vers celles qui restent ; les autres tombent.
  switchOverload(id, props) {
    const doc = this.doc;
    const node = doc.node(id);
    if (!node) return;
    const before = this.measure(node);
    const after = describeNode({ ...node, props }, this.ctx || this.context());
    const mapPins = (from, to) => {
      const map = {};
      const used = new Set();
      const claim = (p, q) => {
        map[p.id] = q ? q.id : null;
        if (q) used.add(q.id);
      };
      for (const p of from) claim(p, to.find((q) => !used.has(q.id) && q.name === p.name && q.id === p.id) || null);
      for (const p of from) if (!map[p.id]) claim(p, to.find((q) => !used.has(q.id) && q.name === p.name) || null);
      for (const p of from) if (!map[p.id]) claim(p, to.find((q) => !used.has(q.id)) || null);
      return map;
    };
    let lost = 0;
    doc.change(() => {
      lost = doc.replaceNode(node, node.type, props, { ins: mapPins(before.inputs, after.inputs), outs: mapPins(before.outputs, after.outputs) });
      this.growChain(doc.entry(id).owner);
    });
    emit('selection');
    this.tellDropped(lost);
  }

  // Un nœud d'une classe (0.41) change de classe ou de méthode : les fils des broches qui disparaissent tombent.
  setClassProps(id, props) {
    const doc = this.doc;
    const node = doc.node(id);
    if (!node || !isClassNode(node)) return;
    const def = classDef({ ...node, props }, projectTypes(doc.project), proj(doc.project).analysis, projectInfo(doc.project)?.members);
    const pins = { ins: new Set((def?.inputs || []).map((p) => p.id)), outs: new Set((def?.outputs || []).map((p) => p.id)) };
    let lost = 0;
    doc.change(() => {
      lost = doc.setMember(node, props, pins);
      this.growChain(doc.entry(id).owner);
    });
    emit('selection');
    this.tellDropped(lost);
  }

  // Pendant le geste de la poignée : le nombre d'entrées, ou de propriétés (had : celles du départ).
  applyCount(node, count, had) {
    if (hasItems(node)) {
      node.props.items = resizeItems(had, count, this.itemsClassOf(node));
      return;
    }
    node.props[REPEAT_PROP] = count - this.countRange(node).fixed;
  }

  // Règle le nombre total d'entrées d'un bloc dont la dernière entrée est répétable, ou le nombre de
  // propriétés d'un nœud de propriétés.
  setInputCount(id, count) {
    const doc = this.doc;
    const node = doc.node(id);
    const def = this.repeatDef(node);
    const range = this.countRange(node);
    if (!range) return;
    const wanted = clamp(Math.round(count), range.min, range.max);
    if (wanted === range.count) return;
    let lost = 0;
    doc.change(() => {
      if (hasItems(node)) lost = doc.setItems(node, resizeItems(node.props.items, wanted, this.itemsClassOf(node)));
      else lost = doc.setRepeat(node, def, wanted - range.fixed);
      this.growChain(doc.entry(id).owner);
    });
    emit('selection');
    this.tellDropped(lost);
  }

  // Le menu d'un champ montré par « Assembler » ou « Désassembler » (0.40) : les champs du type ; un champ qui est
  // un cluster ouvre un sous-menu, le cluster entier en tête, puis ses propres champs, à toute profondeur. Un champ
  // déjà montré ailleurs sur le nœud ne se choisit pas, ni, pour « Assembler », un champ qui en recouvre un autre.
  fieldMenu(node, k) {
    const types = projectTypes(this.doc.project);
    const t = isBundle(node) ? fieldsTypeOf(types, node.props.type) : null;
    const items = node.props.items || [];
    if (!t || k < 0 || k >= items.length) return null;
    const current = items[k];
    const others = items.filter((x, j) => j !== k);
    const taken = (path) => path !== current && (others.includes(path) || (node.type === 'bundle' && others.some((o) => overlaps(o, path))));
    const pick = (path, label) => ({
      label: (path === current ? '✓ ' : '') + label,
      disabled: taken(path),
      hint: taken(path) ? 'déjà montré' : undefined,
      action: () => {
        if (path !== current) this.setMemberItem(node.id, k, path);
      },
    });
    // Les attributs d'une classe (0.41) : ceux qui se nomment d'ici, les hérités compris (0.44, « t1/f2 »).
    const top = (type) => (type.kind === 'class'
      ? classFields(types, type).filter((c) => reachable(types, c.owner.name, fieldAccess(c.field), this.doc.cls || null, type.name)).map((c) => ({ ...c.field, item: c.item }))
      : type.fields || []);
    const level = (type, prefix, seen) => (prefix ? type.fields || [] : top(type)).map((f) => {
      const path = prefix ? `${prefix}.${f.id}` : f.item || f.id;
      const inner = clusterOf(types, f.type);
      if (!inner || seen.has(inner.name)) return pick(path, f.name);
      return {
        label: (current.startsWith(path + '.') ? '✓ ' : '') + f.name,
        items: [pick(path, `${f.name} : le cluster entier`), '-', ...level(inner, path, new Set(seen).add(inner.name))],
      };
    });
    return { label: 'Choisir le champ', items: level(t, '', new Set([t.name])) };
  }

  // Nœud de propriétés (0.19) : la k-ième propriété en devient une autre ; ses fils la suivent. De même le
  // k-ième champ d'« Assembler » ou de « Désassembler » (0.38), sous-champs compris (0.40).
  setMemberItem(id, k, propId) {
    const doc = this.doc;
    const node = doc.node(id);
    if (!node || !hasItems(node)) return;
    doc.change(() => {
      doc.setItem(node, k, propId);
      this.growChain(doc.entry(id).owner);
    });
    emit('selection');
  }

  // Nœud de méthode : une autre méthode ; nœud de propriétés ou de méthode : un autre type de valeur.
  // Les fils des broches qui disparaissent tombent.
  setMemberProps(id, props) {
    const doc = this.doc;
    const node = doc.node(id);
    if (!node || (node.type !== 'prop' && node.type !== 'method')) return;
    const def = memberDef({ ...node, props }, proj(doc.project).blocks);
    const pins = { ins: new Set((def?.inputs || []).map((p) => p.id)), outs: new Set((def?.outputs || []).map((p) => p.id)) };
    let lost = 0;
    doc.change(() => {
      lost = doc.setMember(node, props, pins);
      this.growChain(doc.entry(id).owner);
    });
    emit('selection');
    this.tellDropped(lost);
  }

  // « Assembler », « Désassembler » (0.38) : un autre type du projet. Le nœud montre alors tous ses champs,
  // ou autant qu'avant s'il en montrait moins ; les fils des broches qui disparaissent tombent, celui du
  // cluster lui-même reste.
  setBundleType(id, name) {
    const doc = this.doc;
    const node = doc.node(id);
    const t = node && isBundle(node) ? fieldsTypeOf(projectTypes(doc.project), name) : null;
    if (!t || node.props.type === name) return;
    const had = (node.props.items || []).length;
    // Une classe (0.41) : ses attributs que ce VI peut voir, les hérités compris (0.44).
    const fields = t.kind === 'class' ? fieldPaths(projectTypes(doc.project), t, doc.cls || null).filter((p) => p.depth === 0) : t.fields;
    const props = { ...node.props, type: name, items: resizeItems([], had && node.props.type ? Math.min(had, fields.length) : fields.length, { properties: fields }) };
    const def = bundleDef({ ...node, props }, projectTypes(doc.project));
    const pins = { ins: new Set(def.inputs.map((p) => p.id)), outs: new Set(def.outputs.map((p) => p.id)) };
    let lost = 0;
    doc.change(() => {
      lost = doc.setMember(node, props, pins);
      this.growChain(doc.entry(id).owner);
    });
    emit('selection');
    this.tellDropped(lost);
  }

  // Une constante dont le type se choisit (0.39) : un autre type d'entier, de flottant. Sa valeur le suit, ramenée
  // dans ses bornes ; le nœud ne dit son type que s'il n'est pas celui du bloc.
  setConstantType(id, type) {
    const doc = this.doc;
    const node = doc?.node(id);
    const def = this.blockDef(node);
    // La constante dictionnaire (0.56) : une autre clé, d'autres valeurs ; ses entrées les suivent, celles qui conviennent.
    const dict = def?.represents === 'dict';
    if (!node || !representedType(def, node.props) || !(dict ? isWritableDict(type) : def.represents.includes(type))) return;
    doc.change(() => {
      const value = node.props.value ?? def.params?.find((p) => p.id === 'value')?.default;
      if (type === (dict ? def.outputs?.[0]?.type : def.represents[0])) delete node.props.type;
      else node.props.type = type;
      node.props.value = convertValue(value, type);
    });
    emit('selection');
  }

  // La constante d'une énumération, « Vers l'énumération » (0.39) : une autre énumération du projet. La constante
  // prend sa première valeur.
  setEnumType(id, name) {
    const doc = this.doc;
    const node = doc?.node(id);
    const values = enumValues(name);
    if (!node || (node.type !== 'enum' && node.type !== 'toenum') || !values || node.props.type === name) return;
    doc.change(() => {
      node.props.type = name;
      if (node.type === 'enum') node.props.value = values[0]?.id;
    });
    emit('selection');
  }

  setMemberMethod(id, method) {
    const node = this.doc?.node(id);
    if (node) this.setMemberProps(id, { ...node.props, method });
  }

  setMemberClass(id, type) {
    const node = this.doc?.node(id);
    const cls = node ? classOf(proj(this.doc.project).blocks, type) : null;
    if (!cls || node.props.class === type) return;
    if (node.type === 'prop') {
      const n = clamp((node.props.items || []).length, 1, (cls.properties || []).length);
      this.setMemberProps(id, { class: type, items: resizeItems([], n, cls) });
    } else {
      this.setMemberProps(id, { class: type, method: cls.methods?.[0]?.id });
    }
  }

  // « Remplacer par… » : le menu de pose, ouvert sur la famille du bloc, où ne figure que ce qui peut
  // prendre sa place (un bloc, un appel de sous-VI).
  replaceWith(id, x, y) {
    const doc = this.doc;
    const node = doc.node(id);
    if (!node) return;
    const all = catalog(doc);
    const own = all.find((it) => it.type === node.type && (node.type !== 'subvi' || it.props?.vi === node.props.vi));
    const items = all.filter((it) => it !== own && it.type !== 'var' && it.type !== 'comment' && it.type !== 'code' && !isStructure(it)
      && it.type !== 'prop' && it.type !== 'method' && it.type !== 'bundle' && it.type !== 'unbundle' && it.type !== 'enum' && it.type !== 'toenum' && !ARG_NODES[it.type] && !CALL_NODES[it.type]);
    const name = node.type === 'subvi' ? node.props.vi : this.blockDef(node)?.name || node.type;
    showPose(x, y, items, (item) => {
      this.replaceNode(id, item);
      this.svg.focus();
    }, { title: `Remplacer « ${name} » par`, family: items.some((it) => it.family === own?.family) ? own.family : null });
  }

  // Met un autre bloc à la place d'un bloc. Une broche garde ses fils si le nouveau bloc a une broche
  // du même nom ; les autres passent, dans l'ordre, aux broches qui restent. Un bloc au nombre
  // d'entrées réglable en prend autant qu'il en faut pour toutes les recevoir.
  replaceNode(id, item) {
    const doc = this.doc;
    const node = doc.node(id);
    if (!node) return;
    const before = this.measure(node);
    const def = proj(doc.project).blocks?.byId.get(item.type);
    const props = item.type === 'subvi' ? { vi: item.props.vi } : {};
    for (const p of def?.params || []) props[p.id] = node.props[p.id] !== undefined && this.blockDef(node)?.params?.some((q) => q.id === p.id && q.type === p.type) ? node.props[p.id] : p.default;
    // De même ce qu'on a écrit de ses entrées : le titre et le texte d'une popup passent à celle qui la remplace.
    for (const p of def?.inputs || []) if (p.edit && node.props[p.id] !== undefined && this.blockDef(node)?.inputs?.some((q) => q.edit && q.id === p.id && q.type === p.type)) props[p.id] = node.props[p.id];
    // Autant d'exemplaires qu'il en faut pour recevoir toutes les entrées et toutes les sorties d'avant.
    const r = repeatOf(def);
    if (r) {
      const fixedOuts = (def.outputs || []).length - r.outs.length;
      const forIns = r.size ? Math.ceil((before.inputs.length - r.first) / r.size) : 1;
      const forOuts = r.outs.length ? Math.ceil((before.outputs.length - fixedOuts) / r.outs.length) : 1;
      const wanted = clamp(Math.max(forIns, forOuts), 1, r.max);
      if (Math.max(wanted, r.initial) !== r.initial) props[REPEAT_PROP] = wanted;
    }
    const after = describeNode({ ...node, type: item.type, props }, this.ctx || this.context());
    const mapPins = (from, to) => {
      const map = {};
      const same = new Set(to.filter((q) => from.some((p) => p.id === q.id)).map((q) => q.id));
      const free = to.filter((q) => !same.has(q.id)).map((q) => q.id);
      for (const p of from) map[p.id] = same.has(p.id) ? p.id : (free.shift() || null);
      return map;
    };
    let lost = 0;
    doc.change(() => {
      lost = doc.replaceNode(node, item.type, props, { ins: mapPins(before.inputs, after.inputs), outs: mapPins(before.outputs, after.outputs) });
      this.select([id]);
      this.growChain(doc.entry(id).owner);
    });
    emit('selection');
    this.tellDropped(lost);
  }

  // Fait d'une boucle une boucle d'une autre nature. Tunnels, registres et contenu restent ; les fils
  // des bornes que la nouvelle boucle n'a pas (N, la condition d'arrêt, la période…) tombent.
  changeLoop(id, type) {
    const doc = this.doc;
    const node = doc.node(id);
    if (!isLoop(node) || node.type === type) return;
    const pinsOf = (g) => new Set([...g.inputs, ...g.outputs, ...g.innerOut, ...g.innerIn].map((p) => p.id));
    const before = pinsOf(this.measure(node));
    let lost = 0;
    doc.change(() => {
      node.type = type;
      delete node.props.condition;
      // Les tours parallèles sont ceux d'une boucle For (0.34) : une autre boucle n'en garde rien.
      delete node.props.parallel;
      delete node.props.workers;
      const after = pinsOf(describeNode(node, this.ctx || this.context()));
      const gone = [...before].filter((pin) => !after.has(pin));
      const touches = (w) => (w.from[0] === id && gone.includes(w.from[1])) || (w.to[0] === id && gone.includes(w.to[1]));
      const prune = (diagram) => {
        const n = diagram.wires.length;
        diagram.wires = diagram.wires.filter((w) => !touches(w));
        lost += n - diagram.wires.length;
      };
      prune(doc.entry(id).diagram);
      for (const frame of node.frames) prune(frame);
      doc.touch();
      const min = this.minSize(node);
      node.w = Math.max(node.w, min.w);
      node.h = Math.max(node.h, min.h);
      this.select([id]);
      this.growChain(doc.entry(id).owner);
    });
    emit('selection');
    this.tellDropped(lost);
  }

  // Décale un nœud tout juste créé, vers le bas ou vers le haut, s'il chevauche un voisin.
  settle(node, diagram) {
    const g = this.measure(node);
    const y = node.y;
    const clash = () => diagram.nodes.some((other) => {
      if (other === node) return false;
      const og = this.measure(other);
      return node.x < other.x + og.w + 10 && node.x + g.w + 10 > other.x && node.y < other.y + og.h + 10 && node.y + g.h + 10 > other.y;
    });
    for (const dy of [0, 30, -30, 60, -60, 90, -90, 120, -120]) {
      node.y = y + dy;
      if (!clash()) return;
    }
    node.y = y;
  }

  // Crée un nœud relié d'un seul geste à une broche (constante ou variable), dans le cadre où cette
  // broche se câble. dx : décalage horizontal par rapport à la broche.
  attach(item, ep, dx) {
    const doc = this.doc;
    const at = this.pinAbs(ep);
    const owner = doc.node(ep.node);
    if (ep.side === 'inner' && ep.frame === undefined && isFlat(owner)) {
      // Borne d'une séquence à plat, qui sert tous ses cadres : le nœud va dans celui qu'elle touche,
      // le premier pour un tunnel d'entrée, le dernier pour un tunnel de sortie.
      ep = { ...ep, frame: ep.dir === 'out' ? 0 : owner.frames.length - 1 };
    }
    const scope = doc.endpointScope(ep);
    const o = doc.origin(scope.owner);
    let created = null;
    doc.change(() => {
      const node = doc.addNode(item.type, snap(at.x - o.x + dx), snap(at.y - o.y - 10), this.buildProps(item), scope);
      this.settle(node, doc.diagram(scope));
      // item.pin : la sortie du bloc posé qui se câble, quand ce n'est pas « out » ; item.inPin : son entrée,
      // quand ce n'est pas « in » (« Désassembler », 0.38).
      const other = { node: node.id, pin: ep.dir === 'out' ? (item.inPin || 'in') : (item.pin || 'out'), side: 'outer' };
      if (ep.dir === 'out') doc.connect(ep, other);
      else doc.connect(other, ep);
      this.select([node.id]);
      this.growChain(scope.owner);
      created = node;
    });
    emit('selection');
    if (item.type === 'var') this.pickVariableSoon(created.id);
    else if (item.pickValue) this.pickValueSoon(created.id);
  }
}
