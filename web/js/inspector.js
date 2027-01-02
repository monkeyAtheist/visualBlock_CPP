// inspector.js — colonne de droite : propriétés du bloc sélectionné, ou du VI si rien n'est sélectionné.
// Depuis la 0.44, elle montre les réglages et l'état, pas les explications : le « ? » à côté du titre ouvre l'aide au
// sujet de ce que l'on regarde, l'indication d'un champ se lit au survol de son nom (field), et une longue description
// se replie (about).

import { h, put, scopeGlyph } from './util.js';
import { heldIn } from './held.js';
import {
  S, on, proj, activeDoc, activePage, projectInfo, openVi, openGlobals, openMacros, openViMacros, openOptions, pageDoc, setMain, setStandard, setOutput, setExported, reportError, overridesFor,
  typeNatures, projectTypes, projectType, openTypes, namedChoices, memberKey, saveDoc, loadState, scheduleCheck,
  viFunction, viOverloads, viShown, memberShown, shownText, overloadSig, classMembers, createOverload, openView, projectLibraries,
} from './store.js';
import { api } from './api.js';
import {
  typeLabel, typeClass, typeAbbr, isConcrete, splitType, makeType, cppType, isCluster, valueHint, convertValue, defaultValue, formatValue, isIntegerType,
  isFloatBase, enumValues, isObject, GENERIC_TYPES, isGenericType, KEY_TYPES, DICT_CONSTANT_VALUES, makeDict,
} from './types.js';
import {
  STRUCT, isStructure, isLoop, isFlat, shownFrame, frameLabel, frameRuns, caseKind, caseEnum, caseValuesText, parseCaseValues,
  disableState, continuesWhileTrue, CASE_KINDS, DISABLE_STATES, passageSpan, FIXED, TRY_CATCH, conditionDirective,
  isParallel, parallelWorkers, readsOnly, MAX_WORKERS, SPECIALIZE_KINDS, isSpecializeKind, parseSpecializeTypes, eventKey, eventTag, eventsText, isGesture, gestureTip, GESTURES, WINDOW_EVENTS, fixedPins,
} from './structures.js';
import { field, fieldGroup, remark, textInput, select, valueField, intBaseField, typeFields, rebuild } from './fields.js';
import { inputFields, paramControl } from './blockfields.js';
import { isPopup, previewPopup, wireInto } from './popups.js';
import { barButton } from './bar.js';
import { ask } from './ask.js';
import { toast } from './dialogs.js';
import { helpButton, showHelp } from './help.js';
import {
  inputRange, subviDef, memberDef, itemRange, isBundle, bundleDef, isEnumNode, enumDef, representedType, fieldPaths, overlaps, isClassNode, classDef,
  objPropChoices, objPropItem, objPropText, classMethods, memberAccess, fnOf, constructorsOf, operatorOf,
} from './blocks.js';
import { isInputScope } from './doc.js';
import { codePins } from './code.js';
import { ARG_NODES, CALL_NODES } from './geometry.js';
import { FORMAT_NODES, formatDef } from './formats.js';
import { visibleMacros, macroResult, signatureOf } from './macrolist.js';
import { renderFaceInspector, editElement } from './face.js';
import { renderViewInspector } from './designer.js';
import { foldSheet } from './sections.js';
import { standardsFor } from './options.js';
import { renderFileSheet } from './filesheet.js';
import { wishSentence } from './paths.js';
import { BROWSE_TIPS } from './pathpick.js';
import { AIM_SORTS, ihmKey, ihmPropDef, ihmChoices, ihmItemRange, ihmTargets, awaitedKinds } from './ihmprops.js';
import { CALL_SORTS, ihmCallDef, ihmMethod, ihmMethods, callTargets } from './ihmcalls.js';

// Une propriété marquée « when » ne s'affiche que si les autres propriétés citées ont l'une des valeurs
// données : { transport: ['serial', 'visa'] }.
function appliesTo(def, node, when) {
  return Object.entries(when).every(([id, values]) => {
    const other = (def.params || []).find((p) => p.id === id);
    return values.includes(node.props[id] ?? other?.default);
  });
}

let view = null;
let pending = 0;

// Le titre de la fiche, et le « ? » qui ouvre l'aide au sujet topic (0.44).
const titleLine = (text, topic, label) => h('div', { class: 'insp-title-line' }, h('h2', { class: 'insp-title' }, text), topic ? helpButton(topic, label) : null);

// Où finit la première phrase d'un texte : au premier point, deux-points ou point-virgule qui n'est ni entre guillemets ni
// entre parenthèses (« trouvée ? » n'est pas la fin d'une phrase) ; −1 s'il n'y en a pas.
function sentenceEnd(text) {
  let inside = 0;
  for (let i = 0; i < text.length; i++) {
    if ('«('.includes(text[i])) inside++;
    else if ('»)'.includes(text[i])) inside--;
    else if (inside <= 0 && '.:;!?'.includes(text[i]) && (i + 1 === text.length || /\s/.test(text[i + 1]))) return i;
  }
  return -1;
}

// Une description de plus de deux lignes se replie : sa première phrase, puis « Plus » (0.44). Ce qui a été déplié le reste.
// Coupée à un deux-points ou à un point-virgule, elle finit par un point : ce qui suit ne se lit pas.
const unfolded = new Set();
function about(text) {
  if (!text) return null;
  const full = String(text);
  const cut = sentenceEnd(full);
  if (full.length <= 150 || cut < 0 || cut >= full.length - 2) return h('p', { class: 'insp-text' }, full);
  const open = unfolded.has(full);
  return h('p', { class: 'insp-text insp-about' }, open ? full : full.slice(0, cut).trimEnd() + (':;'.includes(full[cut]) ? '.' : full[cut]) + ' ',
    h('button', {
      type: 'button', class: 'link insp-more', 'data-key': 'about-more', 'aria-expanded': open ? 'true' : 'false',
      onclick: () => {
        if (open) unfolded.delete(full);
        else unfolded.add(full);
        schedule();
      },
    }, open ? 'Moins' : 'Plus'));
}

// Le sujet de l'aide pour un bloc : celui de sa sorte, ou de sa famille.
const FAMILY_TOPIC = {
  Instruments: 'instruments', Liaisons: 'liaisons', Octets: 'liaisons', Web: 'web', Système: 'systeme', Image: 'images', Vidéo: 'video', Son: 'son', Bibliothèques: 'bibliotheques', 'Fichiers C/C++': 'fichiers', Synchronisation: 'synchro', Tableaux: 'tableaux', Algèbre: 'matrices',
  Analyse: 'tableaux', Signal: 'tableaux', Bits: 'nombres', Numérique: 'nombres', Cluster: 'clusters', Énumération: 'enumerations', Classe: 'classes',
  Dictionnaire: 'dictionnaires', 'Wi-Fi': 'wifi', Bluetooth: 'bluetooth', IHM: 'rappels',
};
// Les groupes qui ont leur sujet à eux, dans une famille (0.58) : la connexion GATT, dans la famille Bluetooth.
const GROUP_TOPIC = { 'Connexion GATT': 'gatt', 'Mesures standard': 'gatt', Popup: 'popups' };
function nodeTopic(node, def) {
  if (node.type === 'var') return 'variables';
  if (node.type === 'subvi') return 'sousvi';
  if (node.type === 'code') return 'code';
  if (node.type === 'callsite' || node.type === 'argtext') return 'generique';   // les deux nœuds de l'appel (0.55)
  if (node.type === 'parent') return 'heritage';
  if (isClassNode(node)) return 'classes';
  if (isBundle(node)) return 'clusters';
  if (isEnumNode(node)) return 'enumerations';
  if (node.type === 'prop' || node.type === 'method') return 'matrices';
  if (node.type === 'macro' || node.type === 'macrocall') return 'macros';
  if (node.type === 'task' || isParallel(node)) return 'taches';
  if (node.type === 'exclusive') return 'synchro';
  if (node.type === 'timed' || node.type === 'try') return 'temps';
  if (node.type === 'specialize') return 'specialisation';   // 0.57
  if (node.type === 'event') return 'evenements';   // format 46
  if (node.type === 'ihmprop') return 'proprietesihm';   // format 47
  if (node.type === 'ihmcall') return 'methodesihm';   // format 52
  if (node.type === 'case' || node.type === 'sequence' || node.type === 'disable') return 'ordre';
  if (isStructure(node)) return 'structures';
  return GROUP_TOPIC[def?.group] || FAMILY_TOPIC[def?.category] || 'blocs';
}

const AUTO = ['auto', 'Automatique (ce qu\'on y écrit)'];

// Une variable, dite en toutes lettres selon sa portée.
const SCOPE_NAME = { local: 'variable locale', in: 'entrée du VI', out: 'sortie du VI', inout: 'entrée et sortie du VI', global: 'variable globale du projet' };
// Où se trouve un accès, dans la liste des accès d'une variable : court, la colonne est étroite.
const IN_STRUCT = {
  while: 'boucle While', for: 'boucle For', case: 'condition', disable: 'désactivation', timed: 'boucle cadencée', try: 'gestion d\'erreur', task: 'tâche',
  exclusive: 'section exclusive', specialize: 'spécialisation', event: 'structure d\'événements',
};
// Une globale ne figure pas parmi ces choix : elle se déclare sur la page du projet, pas depuis un VI.
const SCOPE_CHOICES = [['local', 'Locale à ce VI'], ['in', 'Entrée du VI'], ['out', 'Sortie du VI'], ['inout', 'Entrée et sortie du VI']];
// Ce que dit la portée, sous son champ. Elle appartient à la variable : tous ses accès la partagent.
const SCOPE_HINT = {
  local: 'N\'existe que dans ce VI.',
  in: 'Fournie par le VI appelant. Ce que le VI y écrit ne lui revient pas.',
  out: 'Rendue au VI appelant.',
  inout: 'Fournie par le VI appelant, et rendue à la fin, modifiée : l\'appel la reçoit à gauche et la redonne à droite.',
};
const INITIAL_HINT = {
  local: 'Valeur de la variable au début de chaque exécution du VI.',
  in: 'Utilisée quand l\'entrée n\'est pas câblée, ou quand l\'option n\'est pas donnée en ligne de commande.',
  inout: 'Utilisée quand l\'entrée n\'est pas câblée, ou quand l\'option n\'est pas donnée en ligne de commande.',
  out: 'Valeur rendue si rien n\'est écrit dans la sortie.',
};

export function initInspector(diagramView) {
  view = diagramView;
  for (const evt of ['active', 'selection', 'analysis', 'doc', 'state', 'file-symbols', 'library-entry', 'snippets', 'code-read']) on(evt, schedule);
}

// Le rendu est différé et regroupé : un champ en cours de saisie garde le focus, son texte et sa
// sélection même si le panneau est reconstruit entre-temps.
function schedule() {
  if (pending) return;
  pending = setTimeout(function draw() {
    const root = document.getElementById('inspector');
    if (heldIn(root, draw)) return;
    pending = 0;
    rebuild(root, (el) => {
      render(el);
      foldSheet(el);   // ses titres ouvrent des sections, qui se replient
    });
  }, 0);
}

// --- Rendu ---------------------------------------------------------------------------------------

function render(root) {
  root.replaceChildren();
  const doc = activeDoc();
  if (!doc) {
    if (activePage()?.kind === 'globals') renderGlobalsPage(root, activePage().project);
    else if (activePage()?.kind === 'macros') renderMacrosPage(root, activePage());
    else if (activePage()?.kind === 'types') renderTypesPage(root, activePage().project);
    else if (activePage()?.kind === 'library') renderLibraryPage(root, activePage());
    else if (activePage()?.kind === 'options') renderOptionsPage(root, activePage().project);
    else if (activePage()?.kind === 'view') renderViewInspector(root, activePage(), titleLine);
    else if (activePage()?.kind === 'file') renderFileSheet(root, activePage(), titleLine);
    else put(root, h('div', { class: 'insp-empty' }, 'Les propriétés du bloc sélectionné s\'affichent ici.'));
    return;
  }
  // Sa face-avant est montrée (0.59) : la fiche est la sienne, ou celle de l'élément choisi.
  if (doc.face) {
    renderFaceInspector(root, doc, titleLine);
    return;
  }
  const nodes = [...doc.sel.nodes].map((id) => doc.node(id)).filter(Boolean);
  if (nodes.length === 1 && doc.sel.wires.size === 0) renderNode(root, doc, nodes[0]);
  else if (nodes.length === 0 && doc.sel.wires.size === 1) renderWire(root, doc, [...doc.sel.wires][0]);
  else if (nodes.length + doc.sel.wires.size > 0) renderSelection(root, doc, nodes.length, doc.sel.wires.size);
  else renderVi(root, doc);
}

// --- Fiche d'un fil (0.20) -----------------------------------------------------------------------

// Expressions C++ des valeurs du VI affiché, pour la fiche d'un fil : demandées au serveur quand une
// fiche en a besoin, et de nouveau quand le VI ou sa vérification ont changé.
const cpp = { doc: null, version: -1, analysis: null, values: null, error: '', pending: false };

function cppValues(doc) {
  const analysis = proj(doc.project).analysis;
  if (cpp.doc === doc && cpp.version === doc.version && cpp.analysis === analysis) return cpp;
  if (cpp.pending || !analysis) return null;
  cpp.pending = true;
  const asked = { doc, version: doc.version, analysis };
  api.codegen(doc.project, doc.name, overridesFor(doc.project), true)
    .then((res) => Object.assign(cpp, asked, { values: res.ok ? (res.values || {}) : null, error: res.ok ? '' : (res.error || '') }))
    .catch((err) => Object.assign(cpp, asked, { values: null, error: err.message }))
    .finally(() => {
      cpp.pending = false;
      schedule();
    });
  return null;
}

// Ce que le fil devient dans le C++ : le nom de sa variable, ou l'expression écrite là où elle sert.
function cppFact(doc, key) {
  const got = cppValues(doc);
  if (!got) return h('span', { class: 'insp-hint' }, 'Génération du code…');
  if (!got.values) return h('span', { class: 'insp-hint' }, 'Pas de code : le VI contient des erreurs.');
  const expr = got.values[key];
  if (expr === undefined) return h('span', { class: 'insp-hint' }, 'Absent du code : il est dans un cadre qui n\'est pas généré.');
  const name = /^[A-Za-z_][A-Za-z0-9_:]*$/.test(expr);
  const shown = expr.length > 160 ? expr.slice(0, 159) + '…' : expr;
  return [h('code', { class: 'insp-cpp', 'data-key': 'wire-cpp' }, shown),
    h('span', { class: 'insp-hint' }, name ? 'La variable qui porte la valeur.' : 'L\'expression, écrite là où la valeur sert.')];
}

function renderWire(root, doc, id) {
  const info = view.wireInfo(id);
  if (!info) {
    renderSelection(root, doc, 0, 1);
    return;
  }
  const type = isConcrete(info.type) ? info.type : 'unknown';
  const wire = doc.wireEntry(id)?.wire;
  const fact = (label, value, key) => [h('dt', {}, label), h('dd', { 'data-key': key || null }, value)];
  put(root,
    titleLine('Fil', 'diagramme', 'les fils'),
    h('p', { class: 'insp-kind' }, h('span', { class: 'pin-chip ' + typeClass(type) }, ''), ' ',
      type === 'unknown' ? 'Type pas encore connu' : typeLabel(type).replace(/^./, (c) => c.toUpperCase())),
    h('dl', { class: 'insp-facts' },
      fact('Donnée', info.data || '—', 'wire-data'),
      fact('Part de', info.from, 'wire-from'),
      fact('Arrive à', info.to, 'wire-to'),
      info.coercedTo ? fact('Conversion', `en ${typeLabel(info.coercedTo)}, à l'arrivée`, 'wire-coerced') : null,
      info.others.length ? fact('Va aussi à', info.others.join(' ; '), 'wire-others') : null,
      info.broken ? null : fact('Dans le C++', cppFact(doc, info.key))),
    wire?.route ? h('p', { class: 'insp-hint', 'data-key': 'wire-route' }, 'Ce fil suit un tracé choisi à la main.') : null,
    h('div', { class: 'insp-actions' },
      wire?.route ? h('button', {
        class: 'btn',
        'data-key': 'auto-route',
        onclick: () => doc.change(() => {
          delete wire.route;
        }),
      }, 'Tracé automatique') : null,
      h('button', { class: 'btn danger', onclick: () => view.deleteSelection() }, 'Supprimer')));
}

// Liste de broches ou de variables : { name, type, coerced }.
// extra(ligne) : élément ajouté sous une ligne (réglage d'un tunnel) ; onPick(ligne) : la ligne se clique.
function pinList(title, pins, glyph, extra, onPick, tool = null) {
  if (!pins.length) return null;
  return h('div', { class: 'insp-pins' },
    h('div', { class: 'insp-sub' }, title, tool),
    pins.map((p) => [
      h(onPick ? 'button' : 'div', { class: 'insp-pin' + (onPick ? ' pick' : ''), type: onPick ? 'button' : null, title: p.tip || null, onclick: onPick ? () => onPick(p) : null },
        h('span', { class: 'pin-chip ' + typeClass(p.type) }, typeof glyph === 'function' ? glyph(p) : glyph),
        h('span', { class: 'pin-name' }, p.name),
        h('span', { class: 'pin-type' }, (p.note ? p.note : typeLabel(p.type)) + (p.optional ? ', facultative' : '') + (p.coerced ? ', converti' : ''))),
      extra ? extra(p) : null,
    ]));
}

// Passages d'une séquence, pour la liste des propriétés : d'où part chacun, où il est lu, son type.
// Empilée, la séquence n'en montre qu'un bout à la fois ; ici, on les voit en entier.
function passages(doc, node) {
  const types = proj(doc.project).analysis?.vis?.[doc.name]?.pins || {};
  return (node.tunnels || []).filter((t) => t.kind === 'pass').map((t) => {
    const span = passageSpan(node, t.id);
    const readers = span.readers.map((k) => k + 1).join(', ');
    const many = span.readers.length > 1;
    let name = `du cadre ${span.from + 1}, pas encore lu`;
    if (!span.writers.length) name = `lu dans ${many ? 'les cadres' : 'le cadre'} ${readers}, écrit par aucun`;
    else if (span.readers.length) name = `du cadre ${span.from + 1} ${many ? 'aux cadres' : 'au cadre'} ${readers}`;
    return { name, type: types[node.id + ':' + t.id] || 'unknown' };
  });
}

// Case « indexer » d'un tunnel de boucle, sous sa ligne dans la liste des bornes.
function indexingToggle(doc, node, pin) {
  const tunnel = node.tunnels.find((t) => t.id === pin.id);
  if (!tunnel || tunnel.kind === 'shift' || !(isLoop(node) || tunnel.mode === 'index')) return null;
  const box = h('input', { type: 'checkbox', 'data-key': 'index-' + tunnel.id });
  box.checked = tunnel.mode === 'index';
  box.addEventListener('change', () => doc.change(() => doc.setTunnelIndexing(node, tunnel.id, box.checked)));
  return h('label', { class: 'insp-check insp-pin-option' }, box,
    tunnel.kind === 'in' ? 'Indexer le tableau' : 'Réunir les valeurs en tableau');
}

function renderSelection(root, doc, nodeCount, wireCount) {
  const parts = [];
  if (nodeCount) parts.push(nodeCount === 1 ? '1 bloc' : `${nodeCount} blocs`);
  if (wireCount) parts.push(wireCount === 1 ? '1 fil' : `${wireCount} fils`);
  // Fils dont le tracé a été choisi à la main : ils peuvent revenir à celui qu'ils prennent seuls.
  const chosen = [...doc.sel.wires].map((id) => doc.wireEntry(id)?.wire).filter((wire) => wire?.route);
  put(root,
    titleLine('Sélection', 'diagramme', 'la sélection et les fils'),
    h('p', { class: 'insp-text' }, parts.join(' et ') + (nodeCount + wireCount > 1 ? ' sélectionnés.' : ' sélectionné.')),
    chosen.length ? h('p', { class: 'insp-hint' },
      chosen.length === wireCount && wireCount === 1 ? 'Ce fil suit un tracé choisi à la main.' : `Tracé choisi à la main : ${chosen.length} sur ${wireCount}.`) : null,
    h('div', { class: 'insp-actions' },
      nodeCount ? h('button', { class: 'btn', onclick: () => view.duplicate() }, 'Dupliquer') : null,
      chosen.length ? h('button', {
        class: 'btn',
        'data-key': 'auto-route',
        onclick: () => doc.change(() => {
          for (const wire of chosen) delete wire.route;
        }),
      }, 'Tracé automatique') : null,
      h('button', { class: 'btn danger', onclick: () => view.deleteSelection() }, 'Supprimer')));
}

// --- Variables -----------------------------------------------------------------------------------

// Type d'une variable tel qu'il s'affiche : celui qu'elle déclare, ou pour un type automatique celui
// que l'analyse a déterminé.
function shownType(doc, v) {
  if (isConcrete(v.type)) return v.type;
  return proj(doc.project).analysis?.vis?.[doc.name]?.vars?.[v.id]?.type || 'unknown';
}

// Réglages propres à chaque structure : ses cas, ses cadres, son état.
function structureFields(doc, node) {
  const fields = [];
  const count = node.frames.length;
  const shown = shownFrame(node);
  const frames = node.frames.map((_, k) => [String(k), frameLabel(node, k)]);

  if (node.type === 'while') {
    const again = h('input', { type: 'checkbox', 'data-key': 'continue' });
    again.checked = continuesWhileTrue(node);
    again.addEventListener('change', () => doc.change(() => {
      if (again.checked) node.props.condition = 'continue';
      else delete node.props.condition;
    }));
    fields.push(field('Condition', h('span', { class: 'insp-check' }, again, h('span', {}, 'Continuer si vrai')),
      again.checked ? 'La boucle tourne tant que la condition est vraie.' : 'La boucle s\'arrête quand la condition est vraie.'));
  }

  if (node.type === 'for') {
    // Les tours l'un après l'autre, ou en même temps sur plusieurs fils d'exécution (0.34).
    const parallel = isParallel(node);
    const box = h('input', { type: 'checkbox', 'data-key': 'parallel' });
    box.checked = parallel;
    box.addEventListener('change', () => view.setParallel(node, box.checked));
    fields.push(field('Tours', h('span', { class: 'insp-check' }, box, h('span', {}, 'En parallèle')),
      parallel ? 'Les tours s\'exécutent en même temps, dans un ordre qui change d\'une exécution à l\'autre. La boucle finit quand tous ont fini.'
        : 'Les tours s\'exécutent l\'un après l\'autre, de 0 à N − 1.'));
    if (parallel) {
      const workers = parallelWorkers(node);
      const mode = workers === 0 ? 'cores' : workers < 0 ? 'turns' : 'count';
      fields.push(field('Fils d\'exécution', select('workers-mode', mode,
        [['cores', 'Autant que de cœurs du processeur'], ['turns', 'Un par tour'], ['count', 'Un nombre choisi']],
        (v) => view.setParallel(node, true, v === 'cores' ? 0 : v === 'turns' ? -1 : Math.max(2, workers))),
      mode === 'cores' ? 'Pour des calculs : un fil par cœur. Dans un tour d\'une autre boucle parallèle, les tours se suivent.'
        : mode === 'turns' ? `Pour des tours qui attendent (un instrument, une durée) : tous en même temps, ${MAX_WORKERS} au plus à la fois.`
          : null));
      if (mode === 'count') {
        const input = h('input', { type: 'number', min: '1', max: String(MAX_WORKERS), step: '1', value: String(workers), 'data-key': 'workers' });
        input.addEventListener('change', () => {
          const n = Math.min(MAX_WORKERS, Math.max(1, Math.trunc(Number(input.value) || 1)));
          view.setParallel(node, true, n);
        });
        fields.push(field('Nombre de fils', input, `De 1 à ${MAX_WORKERS}. Pas plus de tours à la fois que ce nombre.`));
      }
    }
  }

  if (node.type === 'case') {
    const kind = caseKind(node);
    // Une énumération du projet par ligne de la liste (0.39) ; celle de la condition y reste même si le projet
    // ne l'a plus, ou si elle n'est pas encore choisie.
    const enumType = caseEnum(node);
    const known = enumType ? enumValues(enumType) : null;
    const enumChoices = namedChoices(doc.project, enumType || null, 'enum').map(([name]) => ['enum:' + name,
      projectType(doc.project, name)?.kind === 'enum' ? `Énumération « ${name} »` : `Énumération « ${name} » (absente du projet)`]);
    if (kind === 'enum' && !enumType) enumChoices.unshift(['enum:', 'Énumération à choisir']);
    const setKind = (v) => (v.startsWith('enum:') ? view.setCaseKind(node, 'enum', v.slice(5)) : view.setCaseKind(node, v));
    fields.push(field('Sélecteur', select('case-kind', kind === 'enum' ? 'enum:' + enumType : kind, [...CASE_KINDS, ...enumChoices], setKind),
      kind === 'bool' ? 'Câbler un entier, une chaîne ou une énumération sur le sélecteur change ce réglage tout seul.'
        : kind === 'int' ? 'Un flottant câblé sur le sélecteur est arrondi à l\'entier le plus proche.'
          : kind === 'enum' ? 'Un cas par valeur, ou un cas par défaut pour celles qui n\'ont pas le leur.'
            : 'Les textes se comparent exactement, majuscules et accents compris.'));
    fields.push(field('Cas affiché', select('shown', String(shown), frames, (v) => view.showFrame(node, Number(v))),
      'Chaque cas a son propre diagramme. Un tunnel de sortie doit être câblé dans tous.'));
    if (kind !== 'bool') {
      const frame = node.frames[shown];
      const values = textInput('case-values', caseValuesText(frame, enumType), (text) => {
        const parsed = parseCaseValues(text, kind, enumType);
        if (!parsed.ok || (!parsed.values.length && !frame.default)) {
          toast(parsed.ok ? 'Il faut au moins une valeur : seul le cas par défaut peut s\'en passer.' : parsed.error, 'error');
          schedule();
          return;
        }
        view.setCaseValues(node, shown, parsed.values);
      });
      const fallback = h('input', { type: 'checkbox', 'data-key': 'case-default' });
      fallback.checked = !!frame.default;
      // On désigne un autre cas par défaut, on n'en retire pas ; sauf sur une énumération, où il n'est pas
      // obligé : un cas qui a ses valeurs peut cesser de l'être.
      fallback.disabled = !!frame.default && (kind !== 'enum' || !(frame.values || []).length);
      fallback.addEventListener('change', () => doc.change(() => (fallback.checked ? doc.setDefaultCase(node, shown) : doc.clearDefaultCase(node, shown))));
      const taken = new Set(node.frames.flatMap((other) => other.values || []));
      const free = (known || []).filter((v) => !taken.has(v.id));
      fields.push(
        field('Valeurs du cas', values, kind === 'int' ? 'Des entiers, séparés par des virgules.'
          : kind === 'enum' ? 'Des noms de l\'énumération, séparés par des virgules.'
            : 'Des textes, séparés par des virgules ; entre guillemets s\'ils en contiennent une.'),
        ...(kind === 'enum' ? [remark('case-names', known ? known.map((v) => v.name).join(', ') : 'Le projet n\'a pas cette énumération.')] : []),
        field('Autres valeurs', h('span', { class: 'insp-check' }, fallback, h('span', {}, 'Cas par défaut')),
          kind === 'enum' ? 'Ce cas s\'exécute aussi pour les valeurs de l\'énumération qui n\'ont pas le leur.' : 'Ce cas s\'exécute aussi pour toutes les valeurs qu\'aucun autre ne nomme.'),
        h('div', { class: 'insp-actions' },
          h('button', { class: 'btn', 'data-key': 'case-add', onclick: () => view.addFrameTo(node, shown + 1) }, 'Ajouter un cas'),
          h('button', { class: 'btn', onclick: () => view.addFrameTo(node, shown + 1, shown) }, 'Dupliquer'),
          kind === 'enum' ? h('button', {
            class: 'btn', 'data-key': 'case-all', disabled: free.length ? null : true,
            title: free.length ? `Sans cas pour l'instant : ${free.map((v) => v.name).join(', ')}` : 'Chaque valeur a déjà son cas',
            onclick: () => view.addEnumCases(node),
          }, 'Un cas par valeur') : null,
          h('button', { class: 'btn danger', disabled: count <= 2 ? true : null, onclick: () => view.removeFrameOf(node, shown) }, 'Supprimer ce cas')));
    }
  }

  if (node.type === 'specialize') fields.push(...specializeFields(doc, node));
  if (node.type === 'event') fields.push(...eventFields(doc, node));

  if (node.type === 'sequence') {
    fields.push(field('Présentation', select('layout', isFlat(node) ? 'flat' : 'stack',
      [['flat', 'À plat : les cadres côte à côte'], ['stack', 'Empilée : un cadre à la fois']], (v) => view.setLayout(node, v)),
    `${count === 1 ? 'Un cadre' : count + ' cadres'}, exécutés ${isFlat(node) ? 'de gauche à droite' : 'dans l\'ordre de leur numéro'}.`));
    if (!isFlat(node)) fields.push(field('Cadre affiché', select('shown', String(shown), frames, (v) => view.showFrame(node, Number(v)))));
    fields.push(
      h('div', { class: 'insp-actions' },
        h('button', { class: 'btn', 'data-key': 'frame-add', onclick: () => view.addFrameTo(node, isFlat(node) ? count : shown + 1) }, 'Ajouter un cadre')));
  }

  if (node.type === 'disable') {
    const state = disableState(node);
    const debug = !!S.info?.settings?.debug;
    const cond = proj(doc.project).analysis?.vis?.[doc.name]?.conditions?.[node.id];
    fields.push(field('État', select('state', state, DISABLE_STATES, (v) => view.setDisableState(node, v)),
      state === 'debug' ? `En ce moment : cadre ${debug ? 'Actif' : 'Inactif'}.` : null, true));
    if (state === 'macro') {
      // La condition (0.25), et ce qu'elle vaut avec les macros du projet et du VI.
      const now = Array.isArray(cond) ? (cond[debug ? 1 : 0] ? 'vraie : le cadre Actif est compilé' : 'fausse : le cadre Inactif est compilé') : null;
      fields.push(field('Condition', textInput('condition', node.props?.condition || '', (v) => {
        if (!v.trim()) return;
        doc.change(() => {
          node.props.condition = v.trim();
        });
      }), h('span', { title: 'defined(NOM) teste une macro ; !, &&, ||, les comparaisons et les opérations entières se combinent.' },
        h('code', {}, conditionDirective(node.props?.condition)), now ? ` — en ce moment ${now}.` : '.'), true));
    }
    fields.push(field('Cadre affiché', select('shown', String(shown), frames.map(([k, name]) => [k, name + (frameRuns(node, Number(k), debug, cond) ? '' : ' (écarté)')]),
      (v) => view.showFrame(node, Number(v)))));
  }

  if (node.type === 'timed') {
    fields.push(
      fixedList('Bornes de droite', 'Relues à la fin de chaque tour.', FIXED.timed.right.slice().reverse()),
      fixedList('Bornes de gauche', 'Données au début de chaque tour.', [['i', 'i32', 'i', 'i : numéro du tour, à partir de 0'], ...FIXED.timed.left.slice(1)]));
  }

  if (node.type === 'task') {
    // Son nom (0.34) : sur son onglet, et dans le message d'un interblocage.
    fields.push(field('Nom', textInput('task-name', node.props?.name || '', (v) => doc.change(() => {
      if (v.trim()) node.props.name = v.trim();
      else delete node.props.name;
    })), 'Facultatif. Il se lit sur l\'onglet de la tâche, et la désigne si le programme se bloque : « la tâche « Acquisition » attend… ».'));
    // Tâche (0.29) : quand elle part, quand on l'attend, ce qu'elle partage, son jeton d'arrêt : dans l'aide (0.44).
  }

  if (node.type === 'exclusive') {
    // Section exclusive (0.33) : sous quel verrou, ce qu'elle garde ensemble.
    const wired = doc.diagram(doc.scopeOf(node.id))?.wires.some((w) => w.to[0] === node.id && w.to[1] === 'lock');
    const lock = wired ? proj(doc.project).analysis?.vis?.[doc.name]?.pins?.[node.id + '.lock'] : null;
    if (lock === 'rwlock') {
      // Sous un verrou lecteurs-écrivain (0.34) : pour écrire, seule, ou pour lire, avec d'autres lecteurs.
      fields.push(field('Accès', select('exclusive-access', readsOnly(node) ? 'read' : 'write',
        [['write', 'Pour écrire : seule'], ['read', 'Pour lire : avec d\'autres lecteurs']],
        (v) => doc.change(() => {
          if (v === 'read') node.props.access = 'read';
          else delete node.props.access;
        })),
      readsOnly(node) ? 'Plusieurs sections de lecture s\'exécutent en même temps ; aucune pendant une section d\'écriture. N\'y écrivez pas ce que le verrou protège.'
        : 'Aucune autre section de ce verrou ne s\'exécute en même temps, ni de lecture ni d\'écriture.'));
    }
    // Le verrou qu'elle tient ; ce qu'il change se lit dans l'aide (0.44).
    fields.push(h('p', { class: 'insp-hint', 'data-key': 'exclusive-lock' }, lock === 'semaphore' ? 'Sous le sémaphore câblé sur sa borne.'
      : lock === 'rwlock' ? 'Sous le verrou lecteurs-écrivain câblé sur sa borne.'
        : lock === 'mutex' ? 'Sous le verrou câblé sur sa borne.'
          : 'Sous le verrou des variables partagées : rien n\'est câblé sur sa borne.'));
  }

  if (node.type === 'try') {
    const handler = node.frames[TRY_CATCH];
    const catches = handler.wires.length > 0 || handler.nodes.some((n) => n.type !== 'comment');
    fields.push(field('Cadre affiché', select('shown', String(shown), frames, (v) => view.showFrame(node, Number(v))),
      shown === 0 ? 'Ce qui peut échouer. Une erreur interrompt ce cadre là où elle est levée, même au fond d\'un sous-VI.'
        : shown === TRY_CATCH ? 'Ce qu\'on fait quand une erreur est levée dans « Essayer ». Ses bornes donnent le code et le message de l\'erreur.'
          : 'Ce qu\'on fait dans tous les cas, erreur ou non : fermer un fichier, couper une alimentation.'));
    fields.push(h('p', { class: 'insp-hint' }, catches ? 'L\'erreur est attrapée.' : 'Le cadre « En cas d\'erreur » est vide : l\'erreur n\'est pas attrapée.'));
    if (shown === TRY_CATCH) {
      fields.push(fixedList('Bornes de ce cadre', 'L\'erreur attrapée, et de quoi la relancer.', [...FIXED.try.left, ...FIXED.try.right]));
    }
  }
  return fields;
}

// Une spécialisation (0.57) : le cadre affiché, les types qu'il accepte, son rang, et le cadre que garde chaque appel.
function specializeFields(doc, node) {
  const count = node.frames.length;
  const shown = shownFrame(node);
  const frame = node.frames[shown];
  const values = frame.values || [];
  const vi = proj(doc.project).analysis?.vis?.[doc.name];
  const frames = node.frames.map((_, k) => [String(k), frameLabel(node, k)]);
  const set = (list, fallback = !!frame.default) => view.setSpecializeTypes(node, shown, list, fallback);
  const kinds = h('div', { class: 'insp-kinds', 'data-key': 'specialize-kinds' },
    SPECIALIZE_KINDS.map(([id, label]) => {
      const box = h('input', { type: 'checkbox', 'data-kind': id });
      box.checked = values.includes(id);
      box.addEventListener('change', () => set(box.checked ? [...values, id] : values.filter((v) => v !== id)));
      return h('label', { class: 'insp-check' }, box, h('span', {}, label));
    }));
  const precise = textInput('specialize-types', values.filter((v) => !isSpecializeKind(v)).join(', '), (text) => {
    const parsed = parseSpecializeTypes(text);
    if (!parsed.ok) {
      toast(parsed.error, 'error');
      schedule();
      return;
    }
    // Une sorte de type écrite ici se coche ; « défaut » en fait le cadre par défaut.
    set([...values.filter(isSpecializeKind), ...parsed.values], !!frame.default || parsed.fallback);
  });
  const fallback = h('input', { type: 'checkbox', 'data-key': 'specialize-default' });
  fallback.checked = !!frame.default;
  fallback.addEventListener('change', () => set(values, fallback.checked));
  const fields = [
    field('Cadre affiché', select('shown', String(shown), frames, (v) => view.showFrame(node, Number(v))),
      'Chaque appel garde le premier cadre qui accepte son type T, dans l\'ordre des cadres ; à défaut, le cadre par défaut.'),
    fieldGroup(null, 'Sortes de type', '', kinds),
    field('Types précis', precise, 'Des types du projet, séparés par des virgules : f64, string, u8[], Mesure…'),
    field('Autres types', h('span', { class: 'insp-check' }, fallback, h('span', {}, 'Cadre par défaut')),
      'Ce cadre est aussi celui des types qu\'aucun autre n\'accepte.'),
    h('div', { class: 'insp-actions' },
      h('button', { class: 'btn', 'data-key': 'frame-add', onclick: () => view.addFrameTo(node, shown + 1) }, 'Ajouter un cadre'),
      h('button', { class: 'btn', onclick: () => view.addFrameTo(node, shown + 1, shown) }, 'Dupliquer'),
      h('button', { class: 'btn', 'data-key': 'frame-up', disabled: shown === 0 ? true : null, title: 'Ce cadre sera essayé avant le précédent',
        onclick: () => view.moveFrameOf(node, shown, -1) }, 'Plus tôt'),
      h('button', { class: 'btn', 'data-key': 'frame-down', disabled: shown === count - 1 ? true : null, title: 'Ce cadre sera essayé après le suivant',
        onclick: () => view.moveFrameOf(node, shown, 1) }, 'Plus tard'),
      h('button', { class: 'btn danger', disabled: count <= 1 ? true : null, onclick: () => view.removeFrameOf(node, shown) }, 'Supprimer ce cadre')),
  ];
  // Les appels du projet, et le cadre que chacun garde ; aucun cadre : l'appel est en erreur.
  if (vi?.generic) {
    const live = vi.instances || [];
    fields.push(h('div', { class: 'insp-pins', 'data-key': 'specialize-users' },
      h('div', { class: 'insp-sub' }, live.length ? 'Cadre que garde chaque appel' : 'Aucun appel de ce VI pour l\'instant'),
      live.map((inst) => {
        const k = inst.frames?.[node.id];
        return h('div', { class: 'insp-pin' + (k === shown ? ' current' : '') },
          h('span', { class: 'pin-chip ' + typeClass(inst.type) }, typeAbbr(inst.type)),
          h('span', { class: 'pin-note' }, `T = ${typeLabel(inst.type)} : ${k >= 0 ? `cadre « ${frameLabel(node, k)} »` : 'aucun cadre'}`));
      })));
  }
  return fields;
}

// Une structure d'événements (format 46) : le cadre affiché, les événements qu'il traite, ce qu'il en apprend.
function eventFields(doc, node) {
  const count = node.frames.length;
  const shown = shownFrame(node);
  const values = node.frames[shown].values || [];
  const nameOf = (id, sort) => doc.nameOf(id, sort);
  const frames = node.frames.map((_, k) => [String(k), `${k + 1} : ${frameLabel(node, k, nameOf)}`]);
  const set = (list) => view.setEvents(node, shown, list);
  // Une ligne à cocher par événement. Celui que traite déjà un autre cadre le dit : coché ici, il le quitte.
  const line = (event, label, tip, type = null) => {
    const key = eventKey(event);
    const other = node.frames.findIndex((f, k) => k !== shown && (f.values || []).some((e) => eventKey(e) === key));
    const box = h('input', { type: 'checkbox', 'data-event': eventTag(event) });
    box.checked = values.some((e) => eventKey(e) === key);
    box.addEventListener('change', () => set(box.checked ? [...values, event] : values.filter((e) => eventKey(e) !== key)));
    return h('label', { class: 'insp-check', title: tip }, box,
      type ? h('span', { class: 'pin-chip ' + typeClass(type) }, typeAbbr(type)) : null,
      h('span', {}, label, other >= 0 ? h('span', { class: 'insp-static' }, ` (cadre ${other + 1})`) : null));
  };
  // Sous une commande cochée : ne garder que son dernier changement, pour une glissière que l'on fait courir.
  const lastOnly = (event) => {
    const box = h('input', { type: 'checkbox', 'data-last': event.var });
    box.checked = !!event.last;
    box.addEventListener('change', () => set(values.map((e) => (e !== event ? e : box.checked ? { event: 'value', var: e.var, last: true } : { event: 'value', var: e.var }))));
    return h('label', {
      class: 'insp-check insp-pin-option',
      title: 'Si plusieurs changements de cette commande attendent, le cadre ne reçoit que le dernier : pour une glissière que l\'utilisateur fait courir.',
    }, box, 'Le dernier changement seulement');
  };
  const commands = doc.listenable();
  const rows = [];
  for (const v of commands) {
    const mine = values.find((e) => e.event === 'value' && e.var === v.id);
    rows.push(line({ event: 'value', var: v.id }, v.name || 'sans nom',
      `L'utilisateur change « ${v.name || 'sans nom'} » (${SCOPE_NAME[v.scope] || 'variable'}) dans la fenêtre du programme`, shownType(doc, v)));
    if (mine) rows.push(lastOnly(mine));
  }
  // Ce que le cadre écoute encore et qui n'est plus une commande : de quoi le lui retirer.
  for (const e of values.filter((x) => x.event === 'value' && !commands.some((v) => v.id === x.var))) {
    rows.push(line(e, nameOf(e.var) || 'variable introuvable', 'Cette variable n\'est pas, ou n\'est plus, une commande : décochez-la.'));
  }
  // Les gestes que le cadre attend (formats 51 et 53) ; un menu en donne d'autres, sur un élément de l'IHM ou dans la fenêtre.
  const gestures = values.filter(isGesture).map((e) => line(e, eventsText({ values: [e] }, nameOf), gestureTip(e)));
  // La valeur et celle d'avant ont le type des commandes du cadre, quand elles ont toutes le même.
  const types = values.filter((e) => e.event === 'value').map((e) => {
    const v = doc.resolve(e.var);
    return v ? shownType(doc, v) : 'unknown';
  });
  const typed = types.length > 0 && types.every((t) => t === types[0] && isConcrete(t));
  const pins = fixedPins(node, shown).left.slice().reverse().map(([id, type, text, tip]) => [id, type || (typed ? types[0] : 'unknown'), text, tip]);
  return [
    field('Cadre affiché', select('shown', String(shown), frames, (v) => view.showFrame(node, Number(v))),
      'La structure attend un événement, puis exécute le cadre qui le traite. Un événement n\'est traité que par un cadre.'),
    h('div', { class: 'insp-pins', 'data-key': 'events' },
      h('div', { class: 'insp-sub' }, 'Ce cadre traite la valeur changée de'),
      rows.length ? rows : h('p', { class: 'insp-hint' }, 'Aucune commande pour l\'instant : posez une entrée du VI ou une variable, elle sera proposée ici.'),
      h('div', { class: 'insp-sub' }, 'Un geste de l\'utilisateur'),
      gestures,
      h('div', { class: 'insp-actions' },
        h('button', {
          type: 'button', class: 'btn', 'data-key': 'gesture-add', onclick: (e) => view.pickGesture(node, shown, e.currentTarget),
          title: 'Un clic, un double clic, une touche, le clavier qui vient ou s\'en va, sur un élément de l\'IHM ou dans la fenêtre ; la case d\'un tableur, la branche d\'un arbre',
        }, 'Attendre un geste…')),
      h('div', { class: 'insp-sub' }, 'Et aussi'),
      WINDOW_EVENTS.map(([kind, label, tip]) => line({ event: kind }, label.replace(/^./, (c) => c.toUpperCase()), tip))),
    h('div', { class: 'insp-actions' },
      h('button', { class: 'btn', 'data-key': 'frame-add', onclick: () => view.addFrameTo(node, shown + 1) }, 'Ajouter un cadre'),
      h('button', { class: 'btn', 'data-key': 'frame-copy', onclick: () => view.addFrameTo(node, shown + 1, shown) }, 'Dupliquer'),
      h('button', { class: 'btn danger', 'data-key': 'frame-remove', disabled: count <= 1 ? true : null, onclick: () => view.removeFrameOf(node, shown) }, 'Supprimer ce cadre')),
    fixedList('Bornes de ce cadre', 'Données à chaque événement.', pins),
    typed ? null : h('p', { class: 'insp-hint', 'data-key': 'event-untyped' }, types.length
      ? 'Les commandes de ce cadre n\'ont pas toutes le même type : la valeur et la valeur d\'avant ne s\'y lisent pas. Donnez un cadre à chaque type.'
      : 'Ce cadre ne traite aucune « valeur changée » : la valeur et la valeur d\'avant ne s\'y lisent pas.'),
  ];
}

// Une borne de structure se dit « Nom : explication » (geometry.js, structures.js) : sa ligne n'a que son nom, l'explication se
// lit au survol, et derrière le « ? » de la liste. Un nom qui n'est que le signe de la borne (« i : numéro du tour, à partir
// de 0 ») laisse la place à ce qu'il veut dire.
function pinWords(text) {
  const [, name, why] = /^((?:«[^»]*»|[^«:])*?) : (.*)$/su.exec(text) || [null, text, ''];
  const said = why && name.length === 1 ? why.replace(/[,;].*$/su, '').trim() : name;
  return { name: said.replace(/^./u, (c) => c.toUpperCase()), why: why ? text : '' };
}
const pinsHelp = (title, intro, texts) => ask([intro, ...texts.map((t) => pinWords(t).why)].filter(Boolean).join('\n'), { label: title });

// Légende des bornes fixes d'une structure : leur signe, leur nom, leur type. intro : quand elles se lisent.
function fixedList(title, intro, list) {
  return h('div', { class: 'insp-pins' },
    h('div', { class: 'insp-sub' }, title, pinsHelp(title, intro, list.map(([, , , tip]) => tip))),
    list.map(([id, type, text, tip]) => h('div', { class: 'insp-pin fixed', title: pinWords(tip).why || null },
      h('span', { class: 'pin-chip ' + (id === 'stop' ? 'stop' : typeClass(type)) }, id === 'stop' ? '■' : text),
      h('span', { class: 'pin-name' }, pinWords(tip).name),
      h('span', { class: 'pin-type' }, typeLabel(type)))));
}

// Les bornes d'un bord d'une structure : comme celles d'un bloc, chacune à son nom.
function edgeList(title, pins, glyph, extra) {
  const texts = pins.map((p) => p.name);
  return pinList(title, pins.map((p) => ({ ...p, name: pinWords(p.name).name, tip: pinWords(p.name).why })), glyph, extra, null,
    texts.some((t) => pinWords(t).why) ? pinsHelp(title, '', texts) : null);
}

const many = (n, one, several) => (n === 1 ? `1 ${one}` : `${n} ${several}`);

// Au bas de la fiche d'une page, les sujets de l'aide qui en parlent : [sujet, ce qu'on lit].
const helpLinks = (...topics) => [
  h('div', { class: 'insp-sub' }, 'Dans l\'aide'),
  h('div', { class: 'insp-links' }, topics.map(([topic, label]) => h('button', { type: 'button', class: 'link', 'data-help': topic, onclick: () => showHelp(topic) }, label)))];

// La page « Variables globales » est affichée : ce que sont ces variables, et ce qu'elles deviennent.
function renderGlobalsPage(root, project) {
  const globals = projectInfo(project)?.globals || [];
  const constants = globals.filter((g) => g.const).length;
  const count = !globals.length ? 'Aucune variable pour l\'instant.'
    : `${globals.length === 1 ? '1 variable' : globals.length + ' variables'}${constants ? `, dont ${constants === 1 ? '1 constante' : constants + ' constantes'}` : ''}.`;
  put(root,
    titleLine('Variables globales', 'globales', 'les variables globales'),
    h('p', { class: 'insp-kind' }, `Projet « ${project} »`),
    h('p', { class: 'insp-text' }, count));
}

// Page des types d'un projet (0.38) : ce qu'elle compte, ce qu'est un cluster, où il sert.
function renderTypesPage(root, project) {
  const all = projectInfo(project)?.types || [];
  // Les classes (0.41) se comptent à part : leurs attributs ne sont pas des champs.
  const classes = all.filter((t) => t.kind === 'class');
  const types = all.filter((t) => t.kind !== 'class');
  const fields = types.reduce((n, t) => n + (t.fields || []).length, 0);
  const enums = types.filter((t) => t.kind === 'enum');
  const values = enums.reduce((n, t) => n + (t.values || []).length, 0);
  const listed = `${many(enums.length, 'énumération', 'énumérations')}, ${many(values, 'valeur', 'valeurs')}.`;
  const members = classes.reduce((n, t) => n + (projectInfo(project)?.members?.[t.name] || []).length, 0);
  const classCount = classes.length ? ` ${many(classes.length, 'classe', 'classes')}, ${many(members, 'membre', 'membres')}.` : '';
  const count = (!all.length ? 'Aucun type pour l\'instant.'
    : !types.length ? ''
      : !enums.length ? `${many(types.length, 'type', 'types')}, ${many(fields, 'champ', 'champs')}.`
        : enums.length === types.length ? listed
          : `${many(types.length, 'type', 'types')} : ${many(types.length - enums.length, 'cluster', 'clusters')}, ${many(fields, 'champ', 'champs')} ; ${listed}`) + classCount;
  put(root,
    titleLine('Types', 'types', 'la page des types'),
    h('p', { class: 'insp-kind' }, `Projet « ${project} »`),
    h('p', { class: 'insp-text' }, count),
    helpLinks(['clusters', 'Clusters'], ['enumerations', 'Énumérations'], ['classes', 'Classes'], ['heritage', 'Héritage et interfaces'],
      ['surcharge', 'Surcharge'], ['operateurs', 'Opérateurs'], ['statiques', 'Membres de classe']));
}

// Page d'une bibliothèque (0.49) : ce que le projet en prend, et ce qui l'en empêche, comme sa ligne de l'arbre le dit au survol.
function renderLibraryPage(root, page) {
  const lib = projectLibraries(page.project).find((l) => l.name === page.library);
  put(root,
    titleLine(page.library, 'bibliotheques', 'les bibliothèques (DLL)'),
    h('p', { class: 'insp-kind' }, `Bibliothèque du projet « ${page.project} »`),
    h('p', { class: 'insp-text' }, lib?.enabled ? `${many(lib.enabled, 'fonction cochée', 'fonctions cochées')}.` : 'Aucune fonction cochée pour l\'instant.'),
    lib && !lib.headerFound ? h('div', { class: 'insp-diag warning' }, 'Son en-tête manque.') : null,
    lib?.broken ? h('div', { class: 'insp-diag warning' }, `${many(lib.broken, 'fonction cochée', 'fonctions cochées')} sans bloc.`) : null,
    helpLinks(['bibliotheques', 'Bibliothèques (DLL)'], ['bibliotheque', 'Produire une bibliothèque'], ['clusters', 'Clusters'], ['enumerations', 'Énumérations']));
}

// Page des options d'un projet : ce qu'en dit l'aide.
function renderOptionsPage(root, project) {
  put(root,
    titleLine('Options du projet', 'optionsprojet', 'les options du projet'),
    h('p', { class: 'insp-kind' }, `Projet « ${project} »`),
    helpLinks(['optionsprojet', 'Options du projet'], ['bibliotheque', 'Produire une bibliothèque'], ['fichiers', 'Fichiers C/C++']));
}

// Page des macros d'un projet (0.25), ou d'un VI (0.28) : ce qu'elle compte, à quoi servent ses lignes ;
// pour le projet, la norme du C++, que demande __VA_OPT__.
function renderMacrosPage(root, page) {
  const project = page.project;
  const macros = page.vi ? pageDoc(page)?.macros || [] : projectInfo(project)?.macros || [];
  const defines = macros.filter((m) => !m.directive);
  const functions = defines.filter((m) => Array.isArray(m.params)).length;
  const off = defines.filter((m) => m.active === false).length;
  const directives = macros.length - defines.length;
  const counts = [
    defines.length ? `${defines.length === 1 ? '1 macro' : defines.length + ' macros'}${functions ? `, dont ${functions === 1 ? '1 macro-fonction' : functions + ' macros-fonctions'}` : ''}` : null,
    off ? `${off === 1 ? '1 désactivée' : off + ' désactivées'}` : null,
    directives ? `${directives === 1 ? '1 directive' : directives + ' directives'}` : null,
  ].filter(Boolean);
  put(root,
    titleLine(page.vi ? 'Macros du VI' : 'Macros', 'macros', 'les macros'),
    h('p', { class: 'insp-kind' }, page.vi ? `VI « ${page.vi} » du projet « ${project} »` : `Projet « ${project} »`),
    h('p', { class: 'insp-text' }, !macros.length ? 'Aucune macro pour l\'instant.' : counts.join(' ; ') + '.'));
  if (!page.vi) {
    // La norme du C++ des programmes du projet (0.28) : le C++20 apporte __VA_OPT__ aux macros variadiques.
    const info = projectInfo(project);
    put(root, field('Norme du C++', select('cpp-standard', info?.standard || 'c++17', standardsFor(project),
      (v) => setStandard(project, v).catch(reportError)), 'Celle des programmes du projet. Le C++20 permet __VA_OPT__ dans une macro variadique.'));
  }
}

// Macros du VI (0.25) : des #define écrits en tête de son fichier, que lui seul voit. Depuis la 0.28, elles
// se modifient sur leur page, comme celles du projet ; l'inspecteur en dit le nombre et y mène.
function viMacros(root, doc) {
  const n = doc.macros.length;
  const defines = doc.macros.filter((m) => !m.directive).length;
  const text = !n ? 'Aucune.'
    : [defines ? `${defines === 1 ? '1 macro' : defines + ' macros'}` : null, n - defines ? `${n - defines === 1 ? '1 directive' : (n - defines) + ' directives'}` : null]
      .filter(Boolean).join(', ') + '.';
  put(root,
    h('div', { class: 'insp-sub' }, 'Macros du VI', barButton('vm-open', 'Ouvrir les macros du VI', { icon: 'open', onclick: () => openViMacros(doc) })),
    h('p', { class: 'insp-hint', 'data-key': 'vi-macros' }, text));
}

function renderVi(root, doc) {
  const analysis = proj(doc.project).analysis;
  const vi = analysis?.vis?.[doc.name];
  const info = projectInfo(doc.project);
  const isMain = info?.main === doc.name;

  // Un membre de classe (0.41) : sa classe, son rôle, et, pour une méthode, sa portée.
  const ROLE = { constructor: 'Constructeur', destructor: 'Destructeur', method: 'Méthode' };
  const iface = doc.cls && projectType(doc.project, doc.cls)?.interface;
  put(root,
    titleLine(doc.cls ? doc.member : doc.name, doc.cls ? 'classes' : isMain ? 'programme' : vi?.generic ? 'generique' : 'sousvi',
      doc.cls ? 'les classes' : isMain ? 'le programme' : vi?.generic ? 'les VI génériques' : 'les VI'),
    h('p', { class: 'insp-kind' }, doc.cls ? `${doc.op ? `Opérateur ${doc.op}` : ROLE[doc.role]} de ${iface ? 'l\'interface' : 'la classe'} « ${doc.cls} », projet « ${doc.project} »`
      : isMain ? `VI principal du projet « ${doc.project} »` : `VI du projet « ${doc.project} »`),
    field('Description', textInput('desc', doc.description, (v) => doc.change(() => {
      doc.description = v;
    }), true), 'Reprise en commentaire dans l\'en-tête C++ généré.'));
  // Une surcharge (0.45) : le nom de sa fonction et son fichier ; ses autres surcharges, qu'un clic ouvre ; en ajouter une.
  const stem = doc.cls ? doc.member : doc.name;
  const others = (vi?.overloads || []).filter((k) => k !== doc.name);
  const label = (k) => {
    const colon = k.indexOf(':');
    if (colon < 0) return shownText(viShown(doc.project, k));
    const m = classMembers(doc.project, k.slice(0, colon)).find((x) => x.name === k.slice(colon + 1));
    return (m ? shownText(memberShown(doc.project, k.slice(0, colon), m)) : k.slice(colon + 1)) + (k.slice(0, colon) === doc.cls ? '' : ` (de ${k.slice(0, colon)})`);
  };
  // Le bouton, dans la fiche d'une surcharge seulement : pour un VI qui n'en a pas, le menu de l'arbre, ou ⊕ sur la carte
  // de sa classe, la crée ; la fiche reste légère.
  // Un opérateur (0.46) : le bloc qui l'applique ; son nom de fonction n'est pas celui de son fichier sans être une surcharge.
  if (doc.op && doc.cls) {
    const o = operatorOf(doc.op);
    put(root, h('p', { class: 'insp-hint', 'data-key': 'vi-operator' },
      `« ${o?.name || doc.op} » l'applique à un objet « ${doc.cls} », à gauche (x ${doc.op} y) : x est cet objet, y son entrée.`));
  }
  if (others.length || (vi?.fn && vi.fn !== stem && !doc.op)) {
    put(root,
      h('p', { class: 'insp-hint', 'data-key': 'vi-overload' }, doc.role === 'constructor' ? `L'un des ${others.length + 1} constructeurs de « ${doc.cls} » ; son fichier : « ${stem} ».`
        : `Une surcharge de « ${vi.fn} » ; son fichier : « ${stem} ».`),
      others.length ? h('div', { class: 'insp-sub' }, doc.role === 'constructor' ? 'Les autres constructeurs' : 'Ses autres surcharges') : null,
      others.length ? h('div', { class: 'insp-links' }, others.map((k) => h('button', { type: 'button', class: 'link', onclick: () => openVi(doc.project, k).catch(reportError) },
        label(k)))) : null,
      h('div', { class: 'insp-actions' },
        h('button', { class: 'btn', 'data-key': 'add-overload', title: 'Une copie de ce diagramme, de même nom de fonction : changez ensuite ses entrées',
          onclick: () => createOverload(doc.project, doc.name).catch(reportError) }, doc.role === 'constructor' ? 'Ajouter un constructeur' : 'Ajouter une surcharge')));
  }
  if (doc.cls) {
    // Une méthode : sa portée, publique, protégée ou privée, et sa virtualité (0.44) ; celle d'une interface n'en a pas
    // le choix. Une redéfinition le dit, d'après la vérification du projet.
    const save = () => {
      doc.dirty = true;
      saveDoc(doc).then(() => loadState()).then(() => scheduleCheck(doc.project, 0)).catch(reportError);
    };
    const over = proj(doc.project).analysis?.types?.[doc.cls]?.overrides?.[doc.member];
    if (doc.role === 'method' && !iface && !doc.op) {
      put(root, field('Portée', select('member-access', doc.isPrivate ? 'private' : doc.isProtected ? 'protected' : 'public',
        [['public', 'Publique'], ['protected', 'Protégée'], ['private', 'Privée']], (v) => {
          doc.isPrivate = v === 'private';
          doc.isProtected = v === 'protected';
          save();
        }), 'Publique : partout. Protégée : dans les membres de la classe et des classes qui en dérivent. Privée : dans les seuls membres de la classe.'));
    }
    // Sa sorte (0.47) : de l'objet, constante, de classe ; un opérateur, ou une méthode d'interface, constant ou non.
    if (doc.role === 'method') {
      const kinds = doc.op || iface ? [['object', doc.op ? 'Opérateur de l\'objet' : 'Méthode de l\'objet'], ['const', doc.op ? 'Opérateur constant' : 'Méthode constante']]
        : [['object', 'Méthode de l\'objet'], ['const', 'Méthode constante'], ['static', 'Méthode de classe']];
      put(root, field('Sorte', select('member-kind', doc.isStatic ? 'static' : doc.isConst ? 'const' : 'object', kinds, (v) => {
        doc.isStatic = v === 'static';
        doc.isConst = v === 'const';
        save();
      }), 'Constante : son diagramme ne change pas l\'objet. De classe : elle s\'exécute sans objet, « Méthode » l\'appelle sans rien câbler.'));
    }
    if (doc.role === 'method' && !iface && doc.isStatic) {
      put(root, h('p', { class: 'insp-hint', 'data-key': 'member-static' }, 'Méthode de classe : ni « Cet objet », ni virtuelle ; « Méthode » l\'appelle sans objet.'));
    } else if (doc.role === 'method' && !iface) {
      if (over) {
        put(root, h('p', { class: 'insp-hint', 'data-key': 'member-override' }, `Redéfinit « ${doc.member} » de « ${over.slice(0, over.indexOf(':'))} » : ${doc.op ? 'il est virtuel' : 'elle est virtuelle'}.`));
      } else {
        put(root, field('Virtuelle', select('member-virtual', doc.isPure ? 'pure' : doc.isVirtual ? 'virtual' : 'no',
          [['no', 'Non'], ['virtual', 'Virtuelle'], ['pure', 'Virtuelle pure']], (v) => {
            doc.isPure = v === 'pure';
            doc.isVirtual = v !== 'no';
            save();
          }), 'Virtuelle : une classe dérivée peut la redéfinir. Pure : elle n\'a pas de code, et la classe devient abstraite.'));
      }
    }
    if (iface || doc.isPure) put(root, h('p', { class: 'insp-hint', 'data-key': 'member-pure' }, 'Virtuelle pure : seules ses entrées et ses sorties comptent, son diagramme ne s\'exécute pas.'));
    put(root, h('div', { class: 'insp-actions' },
      h('button', { class: 'btn', 'data-key': 'open-types', onclick: () => openTypes(doc.project) }, 'Ouvrir la page des types')));
  }

  // Entrées et sorties dans l'ordre de l'interface (celui des broches du sous-VI), puis les locales.
  const inputs = vi?.interface.inputs || [];
  const outputs = vi?.interface.outputs || [];
  const locals = doc.variables.filter((v) => v.scope === 'local').map((v) => ({ id: v.id, name: v.name, type: shownType(doc, v) }));
  // Un accès, ou à défaut la boucle dont un registre travaille sur la variable (0.20), la structure d'événements qui
  // l'écoute (format 46), le nœud « Propriétés » qui la vise (format 47). Une commande qui ne sert qu'à appeler son VI de
  // rappel (format 50) n'est que sur la face-avant, ou sur la vue web.
  const focusFirst = (p) => {
    const first = doc.accesses(p.id)[0] || doc.registersOn(p.id)[0]?.node || doc.firstListener(p.id) || doc.propsOn(p.id)[0];
    if (first) view.focusNode(first.id);
    else callbackRows(doc, p.id)[0]?.show();
  };
  const tip = (list) => list.map((p) => ({ ...p, tip: (doc.usesOnDiagram(p.id) ? null : callbackRows(doc, p.id)[0]?.tip) || 'Montrer cette variable sur le diagramme' }));
  if (!inputs.length && !outputs.length) {
    put(root, h('p', { class: 'insp-hint', title: 'Posez une variable « Entrée du VI » ou « Sortie du VI » pour lui en donner : elles deviennent les broches du VI quand un autre l\'appelle.' },
      'Ni entrée ni sortie.'));
  }
  put(root,
    // Une entrée et sortie figure dans les deux listes, sous son propre signe.
    pinList('Entrées', tip(inputs), (p) => (p.inout ? scopeGlyph('inout', 11) : '⇥'), null, focusFirst),
    pinList('Sorties', tip(outputs), (p) => (p.inout ? scopeGlyph('inout', 11) : '↦'), null, focusFirst),
    pinList('Variables locales', tip(locals), 'x', null, focusFirst));

  // Les globales dont ce VI se sert. Elles se déclarent sur la page du projet, pas ici.
  const globals = (info?.globals || []).filter((g) => !doc.variable(g.id) && doc.usesOf(g.id))
    .map((g) => ({ id: g.id, name: g.name, type: g.type, constant: !!g.const }));
  put(root,
    pinList('Variables globales utilisées', tip(globals), (g) => scopeGlyph(g.constant ? 'const' : 'global', 11), null, focusFirst,
      barButton('vg-open', 'Ouvrir les variables globales', { icon: 'open', onclick: () => openGlobals(doc.project) })));
  viMacros(root, doc);

  if (vi) {
    // Ce qui se copie cher passe par référence, sauf une entrée dans laquelle le VI écrit.
    // Une entrée et sortie : la variable de l'appelant, par référence. Sous une forme variadique (0.22),
    // ce qui se répète vient le dernier : le nombre et « ... », ou le paquet du modèle.
    // Un cluster (0.38) de même, sous le nom C++ que l'analyse a donné à sa struct.
    const byReference = (t) => (t.type === 'string' || splitType(t.type).rank > 0 || isCluster(t.type) || isObject(t.type) || isGenericType(t.type)) && !t.written;
    const idents = Object.fromEntries(Object.entries(proj(doc.project).analysis?.types || {}).map(([name, t]) => [name, t.ident]));
    const form = vi.interface?.form || '';
    const rin = inputs.find((t) => t.repeat);
    const rout = outputs.find((t) => t.repeat);
    const params = [
      ...inputs.filter((t) => !(t.repeat && form))
        .map((t) => (t.inout ? `${cppType(t.type, idents)}& ` : byReference(t) ? `const ${cppType(t.type, idents)}& ` : cppType(t.type, idents) + ' ') + t.ident),
      ...outputs.filter((t) => !t.inout && !(t.repeat && (form === 'c' || (form === 'template' && !rin)))).map((t) => cppType(t.type, idents) + '& ' + t.ident),
    ];
    // Les arguments cachés (0.55) : le lieu de l'appel, le texte des entrées que lit « Texte de l'argument ».
    if (vi.interface?.callSite) params.push('const flrt::CallSite& fl_site');
    for (const t of inputs) if (t.texted) params.push(`const char* fl_text_${t.ident}`);
    if (form === 'c') params.push(`int32_t nombre_${(rin || rout).ident}, ...`);
    if (form === 'template') params.push(rin ? `const T&... liste_${rin.ident}` : `T&... liste_${rout.ident}`);
    // Un membre de classe (0.41) : une fonction membre de sa classe, sous le nom que l'analyse lui donne.
    const member = doc.cls ? `flt::${idents[doc.cls] || doc.cls}::${proj(doc.project).analysis?.types?.[doc.cls]?.members?.[doc.member] || doc.member}` : null;
    // Un opérateur (0.46) : sa fonction rend sa sortie, et ne prend que son entrée.
    const result = vi.op ? outputs.find((t) => !t.inout) : null;
    // Une méthode de classe, une méthode constante (0.47) : « static », « const ».
    const signature = vi.op ? `${result ? cppType(result.type, idents) : 'void'} ${member}(${params.slice(0, inputs.filter((t) => !t.inout).length).join(', ')})${vi.const ? ' const' : ''}`
      : (form === 'template' ? 'template <typename... T>\n' : vi.generic ? 'template <typename T>\n' : '') + `${vi.static ? 'static ' : ''}void ${member || vi.callName || vi.funcName}(${params.join(', ')})${vi.const ? ' const' : ''}`;
    put(root,
      h('div', { class: 'insp-sub' }, member ? 'Fonction membre générée' : vi.generic ? 'Modèle de fonction C++ généré' : 'Fonction C++ générée'),
      h('pre', { class: 'insp-code', 'data-key': 'vi-signature' }, signature));
    // Un VI générique (0.55) : les types T que le programme emploie, et d'où.
    if (vi.generic) {
      const list = vi.instances || [];
      put(root, list.length
        ? pinList('Instances', list.map((x) => ({
          name: `T = ${x.cpp}`, type: x.type, tip: (x.callers || []).join(' ; ') || null,
          note: `${typeLabel(x.type)}, ${(x.callers || []).length > 1 ? `${x.callers.length} appels` : (x.callers || [])[0] || 'un appel'}${x.ok ? '' : ', en erreur'}`,
        })), 'T')
        : [h('div', { class: 'insp-sub' }, 'Instances'), h('p', { class: 'insp-hint', 'data-key': 'vi-instances' }, 'Aucune : aucun appel ne lui donne encore de type.')]);
    }
  }

  // Réglage d'affichage de la feuille : il n'appartient pas au VI et ne s'enregistre pas.
  const order = h('input', { type: 'checkbox', 'data-key': 'show-order' });
  order.checked = view.showOrder;
  order.addEventListener('change', () => view.setShowOrder(order.checked));
  put(root,
    h('div', { class: 'insp-sub insp-sub-line' }, 'Ordre d\'exécution', helpButton('ordre', 'l\'ordre d\'exécution')),
    h('label', { class: 'insp-check', title: 'Touche O. Sans fil entre eux, les blocs d\'un cadre s\'exécutent de gauche à droite, puis de haut en bas.' },
      order, 'Numéroter tous les blocs'));

  // Ce que produit le projet, dans la fiche de son VI principal ; et dans celle de chaque VI d'une bibliothèque, son export.
  const library = !!info && (info.type || 'exe') !== 'exe';
  if (!doc.cls && (isMain || library)) {
    put(root,
      h('div', { class: 'insp-sub insp-sub-line' }, 'Sortie du projet', helpButton('bibliotheque', 'la sortie en bibliothèque')),
      field('Produit', select('project-output', info?.type || 'exe',
        [['exe', 'Programme (.exe)'], ['dll', 'Bibliothèque (.dll)'], ['lib', 'Bibliothèque statique (.lib)']],
        (v) => setOutput(doc.project, v).catch(reportError)), 'Une bibliothèque n\'a pas de VI principal : d\'autres programmes appellent les VI qu\'elle exporte.'),
      h('div', { class: 'insp-actions' }, h('button', { type: 'button', 'data-key': 'project-options', onclick: () => openOptions(doc.project) }, 'Options du projet…')));
  }
  if (library && !doc.cls) {
    const known = analysis?.exportable?.[doc.name];
    const on = (info.exports || []).includes(doc.name);
    const box = h('input', { type: 'checkbox', 'data-key': 'vi-export' });
    box.checked = on;
    box.disabled = !on && !!known?.why;
    box.addEventListener('change', () => setExported(doc.project, doc.name, box.checked).catch(reportError));
    put(root,
      h('label', { class: 'insp-check', title: 'Les autres programmes l\'appellent par une fonction C' }, box, 'Exporter ce VI'),
      known ? h('p', { class: known.why ? 'insp-diag ' + (on ? 'error' : 'warning') : 'insp-hint', 'data-key': 'vi-export-name' }, known.why || `Fonction C : ${known.name}`) : null);
  }

  if (!isMain && !doc.cls) {   // un membre de classe n'est pas un VI principal
    put(root, h('div', { class: 'insp-actions insp-end' },
      h('button', { class: 'btn', onclick: () => setMain(doc.project, doc.name).catch(reportError) }, 'Définir comme VI principal')));
  }
}

// Les VI de rappel d'une variable (formats 50 et 51), que nomment son élément sur la face-avant, des onglets ou une barre de
// menus qui la règlent, et les éléments de la vue web : l'IHM les appelle quand l'utilisateur la règle, ou touche à
// l'élément. Une ligne chacun, qui mène à cet élément.
const callbackRows = (doc, id) => {
  const note = (vi, key) => `« ${vi} »` + (key && key !== 'on' ? `, ${GESTURES.find(([, k]) => k === key)[2]}` : '');
  const what = (key) => (key && key !== 'on' ? 'cet élément' : 'cette commande');
  return [
    ...doc.callbacksOn(id).map(({ item, key, vi }) => ({
      name: 'VI de rappel', note: note(vi, key), tip: `Montrer ${what(item.startsWith('d:') ? 'decor' : key)} sur la face-avant`, show: () => editElement(doc, item),
    })),
    ...doc.viewCallbacksOn(id).map((c) => ({
      name: 'VI de rappel', note: `${note(c.on, c.key)}, IHM du projet`, tip: `Montrer ${what(c.key)} sur l'IHM du projet`, show: () => openView(doc.project, true, c.element),
    })),
  ];
};

// Fin de la fiche d'un accès : ses diagnostics, les autres accès à la même variable, son repère C++.
function accessList(root, doc, node, v, shown, accesses) {
  for (const d of (proj(doc.project).analysis?.diagnostics || []).filter((x) => x.vi === doc.name && x.node === node.id)) {
    put(root, h('p', { class: 'insp-diag ' + d.severity }, d.message));
  }

  // Les autres accès : une variable remplace un fil, encore faut-il retrouver ses deux bouts. Les
  // registres qui travaillent sur elle (0.20) en sont, portés par leur boucle.
  const registers = v ? doc.registersOn(v.id) : [];
  // Les structures d'événements qui l'écoutent (format 46) en sont aussi : elles réagissent quand l'utilisateur la règle.
  const listeners = v ? doc.listenersOf(v.id) : [];
  // Les nœuds « Propriétés » qui la visent (format 47) aussi : ils règlent les éléments qui la montrent.
  const aiming = v ? doc.propsOn(v.id) : [];
  const callbacks = v ? callbackRows(doc, v.id) : [];
  if (accesses.length + registers.length + listeners.length + aiming.length + callbacks.length > 1) {
    const sequence = proj(doc.project).analysis?.vis?.[doc.name]?.sequence || {};
    const where = (n) => {
      const at = doc.entry(n.id);
      const owner = at?.owner;
      // Dans une séquence, c'est le cadre qui dit quand l'accès a lieu.
      return (!owner ? 'sur la feuille' : owner.type === 'sequence' ? `cadre ${at.frame + 1}` : (IN_STRUCT[owner.type] || 'structure'))
        + (sequence[n.id] ? `, n° ${sequence[n.id]}` : '');
    };
    const rows = accesses.map((n) => ({
      id: n.id, type: shown, name: (n.props.access === 'write' ? 'Écriture' : 'Lecture') + (n.id === node.id ? ' (ce bloc)' : ''),
      note: where(n), write: n.props.access === 'write',
      tip: 'Montrer cet accès sur le diagramme',
    })).concat(registers.map((r) => ({
      id: r.node.id, type: shown, name: `Registre de la ${IN_STRUCT[r.node.type] || 'boucle'}`,
      note: 'lecture et écriture à chaque tour' + (sequence[r.node.id] ? `, n° ${sequence[r.node.id]}` : ''), write: true,
      tip: 'Montrer cette boucle sur le diagramme',
    }))).concat(listeners.map((l) => ({
      id: l.node.id, type: shown, name: 'Structure d\'événements',
      note: `${GESTURES.find(([kind]) => kind === l.event.event)?.[2] || 'valeur changée'}, cadre ${l.frame + 1}`, write: false, frame: l.frame,
      tip: 'Montrer cette structure sur le diagramme, au cadre qui traite cet événement',
    }))).concat(aiming.map((n) => {
      const writes = (n.props.items || []).some((s) => objPropItem(s).write);
      return {
        id: n.id, type: shown, name: 'Propriétés', note: (writes ? 'réglages de ses éléments' : 'lecture de ses réglages') + ', ' + where(n), write: writes,
        tip: 'Montrer ce nœud sur le diagramme',
      };
    })).concat(callbacks.map((r) => ({ ...r, id: '', type: shown, write: false })));
    put(root, pinList('Accès à cette variable', rows, (r) => (r.write ? '◂' : '▸'), null, (r) => {
      if (r.show) {
        r.show();
        return;
      }
      // Une structure d'événements se montre au cadre qui écoute la variable.
      if (r.frame !== undefined && doc.node(r.id)) view.showFrame(doc.node(r.id), r.frame);
      view.focusNode(r.id);
    }));
  }
  put(root, h('p', { class: 'insp-ref insp-end' }, `Repère dans le code C++ : [${node.id}]`));
}

// Propriétés d'un accès à une variable : l'accès lui-même (quelle variable, lecture ou écriture),
// puis la définition de la variable, commune à tous ses accès.
function renderVariable(root, doc, node) {
  const v = doc.resolve(node.props.var);
  const write = node.props.access === 'write';
  const all = doc.allVariables();
  const accesses = v ? doc.accesses(v.id) : [];
  const uses = v ? doc.usesOf(v.id) : 0;   // accès, et registres qui travaillent sur elle (0.20)

  put(root,
    titleLine(v ? (v.name || 'Variable sans nom') : 'Variable introuvable', v?.scope === 'global' ? 'globales' : 'variables', 'les variables'),
    h('p', { class: 'insp-kind' }, v ? (write ? 'Écriture dans une ' : 'Lecture d\'une ') + (v.const ? 'constante du projet' : SCOPE_NAME[v.scope]) : 'Cet accès ne désigne plus aucune variable'));

  put(root,
    field('Variable', select('var', v ? v.id : '', [
      ...(v ? [] : [['', 'Choisir une variable…']]),
      ...all.map((x) => [x.id, x.scope === 'global' ? `${x.name} (${x.const ? 'constante' : 'globale'})` : x.name]),
    ], (id) => id && doc.change(() => {
      node.props.var = id;
    })), 'Un double-clic sur le bloc ouvre la même liste, et permet de saisir un nouveau nom.'),
    // Une constante ne s'écrit pas : le choix n'est offert que pour revenir d'une écriture fautive.
    field('Accès', select('access', write ? 'write' : 'read',
      [['read', 'Lecture : fournit sa valeur'], ...(v?.const && !write ? [] : [['write', 'Écriture : reçoit une valeur']])],
      (access) => doc.change(() => doc.setAccess(node, access))),
    v?.const ? 'Une constante se lit, elle ne s\'écrit pas.' : null));
  if (!v) return;

  const shown = shownType(doc, v);
  if (v.scope === 'global') {
    // Une globale se déclare et se modifie sur la page du projet : ici, on la consulte.
    put(root,
      h('div', { class: 'insp-sub' }, v.const ? 'Constante du projet' : 'Variable globale du projet'),
      h('dl', { class: 'insp-facts' },
        h('dt', {}, 'Type'), h('dd', {}, typeLabel(v.type)),
        h('dt', {}, v.const ? 'Valeur' : 'Valeur initiale'), h('dd', {}, formatValue(v.type, v.default ?? defaultValue(v.type), v.base)),
        v.description ? [h('dt', {}, 'Description'), h('dd', {}, v.description)] : null),
      h('div', { class: 'insp-actions' },
        h('button', { class: 'btn', onclick: () => openGlobals(doc.project) }, 'Ouvrir les variables globales')));
    accessList(root, doc, node, v, shown, accesses);
    return;
  }
  const change = (patch) => doc.change(() => Object.assign(doc.variable(v.id), patch));
  const rename = (text) => {
    const name = text.trim();
    if (!name || name === v.name) return;
    // Deux variables de même nom n'en font qu'une : prendre le nom d'une autre, c'est la rejoindre,
    // pour tous les accès de celle-ci.
    const other = doc.findVariable(name);
    if (other) {
      let lost = [];
      let unstopped = false;
      doc.change(() => {
        for (const n of doc.accesses(v.id)) n.props.var = other.id;
        for (const r of doc.registersOn(v.id)) r.tunnel.var = other.id;   // registres sur la variable (0.20)
        doc.retargetListeners(v.id, other.id);   // structures d'événements qui l'écoutent (format 46)
        doc.retargetProps(v.id, other.id);   // nœuds « Propriétés » qui la visent (format 47)
        doc.followName(v.name, other.name);   // constantes qui sont l'ID de ses éléments (format 54)
        unstopped = doc.retargetNamed(v.id, other.id);   // ce qu'en dit la face-avant hors de son élément : onglets, menus, courbes, branches, arrêt
        lost = doc.retargetCallbacks(v.id, other.id);   // ses VI de rappel (formats 50 et 51)
      });
      toast(`${other.scope === 'global' ? 'La variable globale' : 'Une variable'} « ${other.name} » existait déjà : « ${v.name} » l'a rejointe`
        + (lost.length ? `, sans ${lost.length > 1 ? 'ses' : 'son'} VI de rappel, ${lost.map((vi) => `« ${vi} »`).join(', ')}` : '') + (doc.variable(v.id) ? ', sauf dans l\'IHM du projet, où elle a un VI de rappel' : '')
        + (unstopped ? ', et l\'IHM n\'a plus de commande d\'arrêt' : '') + ' (Ctrl+Z pour annuler).', 'info', 6000);
      return;
    }
    doc.renameVariable(v.id, name);
  };
  const setScope = (scope) => {
    // Seules une entrée et une sortie se répètent : une variable qui devient autre chose perd la case.
    const repeat = scope === 'in' || scope === 'out' ? {} : { repeat: undefined, form: undefined };
    if (isGenericType(v.type)) {
      // Une variable générique (0.55) le reste, sauf une locale, qui prend le type automatique.
      change(scope === 'local' ? { scope, type: 'auto', default: undefined, ...repeat } : { scope, ...repeat });
    } else if (isInputScope(scope) && !isConcrete(v.type)) {
      // Une entrée a un type déclaré : celui que la variable avait jusque-là, si on le connaît.
      const type = isConcrete(shown) ? shown : 'f64';
      change({ scope, type, default: convertValue(v.default, type), ...repeat });
    } else {
      change({ scope, ...repeat });
    }
  };
  // Un type qui n'est plus entier perd sa base d'affichage. Un type générique (0.55) : un nombre garde une valeur initiale
  // numérique, une valeur quelconque n'en a pas.
  const setType = (type) => change({
    ...(isConcrete(type) ? { type, default: convertValue(v.default, type) }
      : isGenericType(type) ? { type, default: type === 'num' && typeof v.default === 'number' ? v.default : undefined } : { type }),
    ...(isIntegerType(type) ? {} : { base: undefined }),
  });
  const generic = isGenericType(v.type);
  const natures = [...(isInputScope(v.scope) ? [] : [AUTO]), ...typeNatures(doc.project, v.type).natures, ...(v.scope === 'local' ? [] : GENERIC_TYPES)];

  put(root,
    h('div', { class: 'insp-sub' }, uses > 1 ? `Définition, commune à ses ${uses} accès` : 'Définition'),
    field('Nom', textInput('var-name', v.name, rename),
      'Deux variables de même nom n\'en font qu\'une : saisir le nom d\'une autre, c\'est la rejoindre.'),
    field('Portée', select('var-scope', v.scope, SCOPE_CHOICES, setScope),
      SCOPE_HINT[v.scope] + (uses > 1 ? ` Elle vaut pour ses ${uses} accès.` : '')),
    // Partagée entre des tâches (0.29) : ce que l'analyse en a conclu.
    proj(doc.project).analysis?.vis?.[doc.name]?.vars?.[v.id]?.shared
      ? h('p', { class: 'insp-hint', 'data-key': 'var-shared', title: 'Chaque lecture et chaque écriture passe par un verrou, et chaque lecture en prend une copie.' },
        'Partagée entre des tâches : sous verrou.')
      : null,
    // Le VI écrit dans son entrée : l'appelant ne le verra pas. C'est souvent une sortie qui était voulue.
    write && v.scope === 'in' ? h('div', { class: 'insp-note' },
      h('p', {}, 'Ce que le VI écrit dans son entrée reste dans ce VI : l\'appelant ne le voit pas. Pour le lui rendre, faites-en une entrée et sortie.'),
      h('button', { class: 'btn', 'data-key': 'make-inout', onclick: () => setScope('inout') }, 'En faire une entrée et sortie')) : null,
    // Les types de base, puis ceux du projet (0.38) : ses clusters.
    typeFields(v.type, natures, setType, typeNatures(doc.project, v.type).items),
    generic ? h('p', { class: 'insp-hint', 'data-key': 'var-generic' },
      `Générique : T, ${v.type.startsWith('num') ? 'un nombre' : 'une valeur'} que chaque appel déduit de ce qu'il câble${splitType(v.type).rank ? ', ici en tableau' : ''}. Le VI devient un modèle de fonction.`)
      : !isConcrete(v.type) ? h('p', { class: 'insp-hint' }, isConcrete(shown) ? `Actuellement : ${typeLabel(shown)}.` : 'Pas encore connu : câblez une écriture.') : null,
    // Un nombre générique (0.55) peut avoir une valeur initiale : un nombre, converti dans le type T de l'appel.
    v.type === 'num' && v.scope !== 'out'
      ? field('Valeur initiale', valueField('var-default', 'f64', v.default ?? 0, (value) => change({ default: value }), schedule),
        'Un nombre, converti dans le type T de l\'appel : utilisé quand l\'entrée n\'est pas câblée.')
      : null,
    !generic && isConcrete(shown)
      ? field('Valeur initiale', valueField('var-default', shown, v.default ?? defaultValue(shown), (value) => change({ default: value }), schedule, null, v.base),
        [valueHint(shown), INITIAL_HINT[v.scope]].filter(Boolean).join(' '))
      : null,
    // Lue par une entrée qui attend un chemin (paths.js) : sa valeur initiale se choisit sur le disque.
    !generic && shown === 'string' ? browseLine(view.variableTarget(v.id), () => view.browseVariable(v.id)) : null,
    // Un entier déclaré comme tel s'affiche dans la base choisie : ici, et à la fin du programme.
    isIntegerType(v.type) ? intBaseField('var-base', v.base, (b) => change({ base: b || undefined })) : null,
    v.scope === 'in' || v.scope === 'out' ? repeatField(v, shown, change) : null,
    v.repeat && (v.scope === 'in' || v.scope === 'out') ? formField(doc, v, change) : null);

  accessList(root, doc, node, v, shown, accesses);
}

// « Parcourir… », sous une valeur qu'attend un chemin (paths.js) : le navigateur de fichiers, réglé pour les entrées
// que la valeur nourrit. target : ce que la vue du diagramme offre de parcourir, ou null.
function browseLine(target, browse) {
  if (!target) return null;
  return h('div', { class: 'insp-browse' },
    h('button', { class: 'btn', 'data-key': 'browse-path', title: BROWSE_TIPS[target.found.kind], onclick: browse }, 'Parcourir…'),
    h('span', { class: 'insp-hint' }, wishSentence(target.found)));
}

// Entrée répétable d'un VI (0.18) : l'appel a une entrée par valeur, qu'on ajoute comme celles
// d'Additionner ; le VI les reçoit dans un tableau. Sortie répétable (0.21) : l'appel a une sortie par
// élément du tableau que le VI rend, en face de chaque entrée répétable s'il en a une. La cocher fait de
// la variable un tableau ; une sortie au type automatique le reste, si ce qu'on y écrit en est déjà un.
function repeatField(v, shown, change) {
  const out = v.scope === 'out';
  const box = h('input', { type: 'checkbox', 'data-key': 'var-repeat' });
  box.checked = !!v.repeat;
  // Une matrice ne forme pas de tableau (0.19) : elle ne se répète pas.
  if (splitType(isConcrete(v.type) ? v.type : shown).base === 'mat' && !v.repeat) box.disabled = true;
  box.addEventListener('change', () => {
    if (!box.checked) {
      change({ repeat: undefined, form: undefined });
      return;
    }
    if (!isConcrete(v.type) && (!isConcrete(shown) || splitType(shown).rank > 0)) {
      change({ repeat: true });
      return;
    }
    const from = isConcrete(v.type) ? v.type : shown;
    const { base, rank } = splitType(from);
    const type = rank ? from : makeType(base, 1);
    change({ repeat: true, type, default: convertValue(v.default, type) });
  });
  return field('Appel', h('span', { class: 'insp-check' }, box, h('span', {}, out ? 'Sortie répétable' : 'Entrée répétable')), out
    ? 'L\'appel du VI a une sortie par élément de ce tableau, en face de chaque entrée répétable s\'il en a une, comme les éléments d\'« Indexer un tableau ». Au-delà de la taille du tableau, une sortie donne la valeur nulle du type.'
    : 'L\'appel du VI a une entrée par valeur, qu\'on ajoute comme celles d\'Additionner ; le VI les reçoit dans ce tableau.');
}

// Forme de la fonction C++ pour ce qui se répète (0.22) : un tableau, la liste variable du C, ou le modèle
// variadique. Celle de l'entrée répétable vaut pour le VI ; une sortie répétable n'en a une à elle que
// si le VI n'a pas d'entrée répétable.
const FORMS = [['', 'Tableau (std::vector)'], ['c', 'Liste variable du C (...)'], ['template', 'Modèle variadique du C++ (template)']];
const FORM_HINT = {
  in: {
    '': 'Le VI reçoit un std::vector, et l\'appel écrit ses valeurs entre accolades. « Argument suivant » et « Nombre d\'arguments » le parcourent aussi.',
    c: 'La fonction reçoit le nombre de valeurs, puis les valeurs : void f(int32_t nombre, ...). Le VI les lit une à une avec « Argument suivant » (va_arg), et « Nombre d\'arguments » donne leur nombre. Des entiers, des flottants ou des booléens seulement.',
    template: 'La fonction est un modèle, template <typename... T>, défini dans son en-tête : « Nombre d\'arguments » y est sizeof..., et le VI lit la liste dépliée comme un tableau.',
  },
  out: {
    '': 'Le VI rend un std::vector, dont l\'appel montre les premiers éléments : il ne sait pas combien de sorties l\'appel montre.',
    c: 'La fonction reçoit le nombre de sorties, puis leurs adresses, comme scanf : « Écrire l\'argument suivant » écrit chacune, et « Nombre d\'arguments » donne leur nombre.',
    template: 'La fonction reçoit une référence par sortie, T&... : « Nombre d\'arguments » donne leur nombre, et le VI les remplit à la fin de ce que « Écrire l\'argument suivant » a écrit.',
  },
};

function formField(doc, v, change) {
  if (v.scope === 'out') {
    const input = doc.variables.find((x) => x.scope === 'in' && x.repeat);
    if (input) return h('p', { class: 'insp-hint', 'data-key': 'var-form-input' }, `Elle suit la forme de l'entrée répétable « ${input.name} ».`);
  }
  const form = v.form || '';
  return field('Fonction C++', select('var-form', form, FORMS, (f) => change({ form: f || undefined })), FORM_HINT[v.scope][form]);
}

// La fiche de « Propriétés » d'un élément de l'IHM (format 47) : ce que le nœud vise — la sorte de sa cible, puis la
// cible —, une rangée par réglage, lu ou écrit, et leur nombre. Ce que l'analyse en dit (une cible qu'aucune IHM ne
// montre, un réglage que la cible n'a pas) s'écrit dessous, avec les autres messages du nœud.
const IHM_AIMED = {
  var: 'Tous les éléments qui montrent cette variable : sur la face-avant de ce VI, et sur l\'IHM du projet s\'il est le VI principal.',
  global: 'Tous les éléments qui montrent cette variable globale, sur une face-avant comme sur l\'IHM du projet.',
  element: 'L\'élément de l\'IHM du projet qui a cet ID : celui de sa fiche, dans l\'onglet « IHM ».',
  decor: 'Le texte, le cadre, le panneau ou les onglets de la face-avant de ce VI qui ont cet ID : celui de leur fiche.',
};
// Ce que vise un nœud de l'IHM : la sorte de sa cible, puis la cible. key : « ihmprop », « ihmcall » ; sorts : les sortes
// qu'il admet ; targets : ce que chacune offre ici.
function ihmTargetFields(node, { target, found }, key, sorts, targets) {
  const fields = [];
  const offered = sorts.filter(([sort]) => sort === target?.sort || targets[sort].length);
  fields.push(field('Vise', select(key + '-sort', target?.sort || '', target ? offered : [['', 'Choisir…'], ...offered], (v) => {
    if (v && v !== target?.sort && targets[v].length) view.setIhmTarget(node.id, v, targets[v][0][0]);
  }), 'Une variable : tous les éléments qui la montrent. Un élément de l\'IHM du projet, un décor de la face-avant : celui-là seul. Un élément reçu sur un fil : '
    + 'celui dont l\'ID arrive à l\'entrée « ID » du nœud, le même sous-VI servant alors à plusieurs.'
    + (targets.window ? ' La fenêtre : celle du programme, quel que soit le VI d\'où il part.' : '')));
  if (target?.sort === 'wired') {
    const kinds = awaitedKinds();
    if (!kinds.some(([kind]) => kind === target.kind)) kinds.unshift([target.kind, `${target.kind} (inconnue)`]);
    fields.push(field('Sorte', select(key + '-kind', target.kind, kinds, (v) => view.setIhmKind(node.id, v)),
      'L\'entrée « ID » prend l\'ID d\'un élément, ou le nom d\'une variable que l\'IHM montre : ce que donne « source ». La sorte choisie n\'offre que ce qu\'un tel élément a ; '
      + 'sans elle, un élément qui n\'a pas un réglage n\'en change pas.'));
  } else if (target && target.sort !== 'window') {
    const list = [...targets[target.sort]];
    // Une cible perdue : seul l'ID d'un élément de la vue dit quelque chose, les autres identifiants ne se voient nulle part.
    if (!list.some(([id]) => id === target.id)) list.unshift([target.id, found ? target.id : target.sort === 'element' ? `${target.id} (introuvable)` : '(introuvable)']);
    fields.push(field('ID', select(key + '-target', target.id, list, (v) => view.setIhmTarget(node.id, target.sort, v)), IHM_AIMED[target.sort]));
  }
  return fields;
}

function ihmPropSheet(doc, node) {
  const { said } = ihmPropDef(node, doc);
  const { target, found } = said;
  const fields = ihmTargetFields(node, said, 'ihmprop', AIM_SORTS, ihmTargets(doc));
  if (target) {
    // Une rangée par ligne : le réglage, puis le sens. Une ligne déjà présente ne se répète pas ; un réglage qui se lit
    // sans s'écrire (son rang de tabulation) n'offre pas l'écriture.
    const items = node.props.items || [];
    const options = ihmChoices(node, doc);
    items.forEach((s, k) => {
      const { write, id } = objPropItem(s);
      const current = options.find((c) => c.id === id);
      const offered = options.filter((c) => (write ? c.write : c.read) && (objPropText(c.id, write) === s || !items.includes(objPropText(c.id, write))))
        .map((c) => [c.id, c.name]);
      if (!offered.some(([v]) => v === id)) offered.unshift([id, current ? `${current.name} (ne s'écrit pas)` : `${ihmKey(id)?.name || id} (pas un réglage de cette cible)`]);
      const setting = select('ihmprop-' + k, id, offered, (v) => view.setMemberItem(node.id, k, objPropText(v, write)));
      const modes = [['read', 'Lecture'], ['write', 'Écriture']].filter(([m]) => m === (write ? 'write' : 'read')
        || (current && (m === 'write' ? current.write : current.read) && !items.includes(objPropText(id, m === 'write'))));
      const mode = select('ihmprop-mode-' + k, write ? 'write' : 'read', modes, (v) => {
        const text = objPropText(id, v === 'write');
        if (text !== s) view.setObjPropItems(node.id, items.map((x, j) => (j === k ? text : x)));
      });
      fields.push(lineField(`Ligne ${k + 1}`, [setting, mode], node, k, items.length > 1, current?.description || ihmKey(id)?.description || null));
    });
    const range = ihmItemRange(node, doc);
    if (range) fields.push(countField(range, node));
  }
  return {
    title: 'Propriétés',
    kind: !target ? 'Cible à choisir' : !found ? 'Cible introuvable' : target.sort === 'wired' ? 'Un élément reçu sur un fil'
      : `${AIM_SORTS.find(([sort]) => sort === target.sort)[1]} « ${said.title} »`,
    description: 'Règle un élément de l\'IHM pendant que le programme tourne. Une ligne par réglage, lu ou écrit, de haut en bas ; une écriture tient jusqu\'à la fin du '
      + 'programme, et la fiche de l\'élément ne change pas.',
    fields,
  };
}

// La fiche de « Méthode » d'un élément de l'IHM (format 52) : ce que le nœud vise, puis ce qu'il lui fait faire. Les entrées
// de la méthode sont ses broches ; sa fiche dit ce que vaut celle que rien ne câble.
function ihmCallSheet(doc, node) {
  const { said } = ihmCallDef(node, doc);
  const { target, found } = said;
  const fields = ihmTargetFields(node, said, 'ihmcall', CALL_SORTS, callTargets(doc));
  const chosen = ihmMethod(node.props.method);
  if (target) {
    const list = ihmMethods(node, doc).map((m) => [m.id, m.name]);
    const now = node.props.method || '';
    if (!list.some(([id]) => id === now)) list.unshift([now, !now ? 'Choisir…' : chosen ? `${chosen.name} (pas une méthode de cette cible)` : `${now} (inconnue)`]);
    fields.push(field('Fait', select('ihmcall-method', now, list, (v) => v && view.setIhmMethod(node.id, v)), chosen?.description));
    for (const input of chosen?.inputs || []) {
      fields.push(h('p', { class: 'insp-hint', 'data-key': 'ihmcall-' + input.id }, `Entrée « ${input.name} » : ${input.description} Sans fil : ${String(input.default).replace('-', '−')}.`));
    }
  }
  return {
    title: 'Méthode',
    kind: !target ? 'Cible à choisir' : !found ? 'Cible introuvable' : target.sort === 'window' ? 'La fenêtre du programme' : target.sort === 'wired' ? 'Un élément reçu sur un fil'
      : `${CALL_SORTS.find(([sort]) => sort === target.sort)[1]} « ${said.title} »`,
    description: 'Fait faire quelque chose à un élément de l\'IHM, ou à la fenêtre, pendant que le programme tourne. Sans fil entre eux, les nœuds s\'exécutent de gauche à droite.',
    fields,
  };
}

// Une ligne d'un nœud qui en a plusieurs — une propriété, un attribut, un champ, un réglage — : ses listes, puis une croix
// qui retire cette ligne-là, où qu'elle soit ; le compteur, lui, retire la dernière. can : il en restera une. Deux listes ne
// tiennent pas à côté du nom : la ligne prend alors toute la largeur, son nom au-dessus.
function lineField(label, controls, node, k, can, hint) {
  const title = can ? 'Retirer cette ligne' : 'La seule ligne du nœud : elle ne se retire pas';
  return field(label, h('div', { class: 'insp-pair' + (Array.isArray(controls) ? ' broad' : '') }, controls,
    h('button', {
      type: 'button', class: 'mini g-delete', 'data-key': 'item-remove-' + k, title, 'aria-label': `Retirer la ligne ${k + 1}`, disabled: can ? null : true,
      onclick: () => view.removeItem(node.id, k),
    }, '×')), hint);
}

// Compteur du nombre d'entrées d'un bloc, ou des entrées répétées d'un appel : ses deux boutons.
function countField(range, node) {
  const step = (delta, label, title) => h('button', {
    type: 'button', class: 'btn count-step', title, 'aria-label': title, 'data-key': delta < 0 ? 'inputs-less' : 'inputs-more',
    disabled: (delta < 0 ? range.count <= range.min : range.count >= range.max) ? true : null,
    onclick: () => view.setInputCount(node.id, range.count + delta),
  }, label);
  const why = `De ${range.min} à ${range.max}. Sur le diagramme : la poignée sous le bloc, ou son menu.`;
  return h('div', { class: 'insp-field', role: 'group', 'aria-label': range.label },
    h('span', { class: 'insp-name' }, h('span', { class: 'insp-label has-tip', title: why }, range.label), ask(why, { label: range.label, quiet: true })),
    h('div', { class: 'insp-count' },
      step(-1, '−', range.remove),
      h('span', { class: 'insp-count-value', 'data-key': 'inputs' }, String(range.count)),
      step(1, '+', range.add)));
}

function renderNode(root, doc, node) {
  if (node.type === 'var') {
    renderVariable(root, doc, node);
    return;
  }
  const p = proj(doc.project);
  const g = view.geo.get(node.id);
  const def = p.blocks?.byId.get(node.type);
  const set = (key, value) => doc.change(() => {
    node.props[key] = value;
  });

  let title = def?.name || node.type;
  let kind = def ? `Bloc de la catégorie « ${def.category} »` : '';
  let description = def?.description || '';
  const fields = [];

  if (ARG_NODES[node.type]) {
    title = ARG_NODES[node.type].title;
    kind = 'Argument de l\'entrée ou de la sortie répétable du VI';
    description = ARG_NODES[node.type].description;
  } else if (CALL_NODES[node.type]) {
    // Les deux nœuds de l'appel (0.55) : « Texte de l'argument » choisit l'entrée dont il donne le texte.
    title = CALL_NODES[node.type].title;
    kind = 'Ce que le VI apprend de l\'appel qui l\'exécute';
    description = CALL_NODES[node.type].description;
    if (node.type === 'argtext') {
      const inputs = doc.variables.filter((x) => isInputScope(x.scope) && !x.repeat);
      const current = String(node.props.var || '');
      const options = inputs.map((x) => [x.id, x.name || 'sans nom']);
      if (!current || !inputs.some((x) => x.id === current)) options.unshift([current, current ? 'Entrée introuvable' : 'Choisir une entrée…']);
      fields.push(field('Entrée', select('argtext-var', current, options, (v) => v && set('var', v)),
        inputs.length ? 'L\'entrée du VI dont l\'appel donne le texte de ce qu\'il y câble.' : 'Le VI n\'a pas d\'entrée : posez une « Entrée du VI ».'));
    }
  } else if (node.type === 'comment') {
    title = 'Commentaire';
    kind = 'Sans effet sur le code généré';
    fields.push(field('Texte', textInput('text', node.props.text ?? '', (v) => set('text', v), true)));
  } else if (node.type === 'subvi') {
    title = (node.props.vi && viFunction(doc.project, node.props.vi)) || 'Sous-VI';
    kind = 'Appel d\'un VI du projet';
    description = g?.missing ? 'Ce VI n\'existe plus dans le projet.' : 'Chaque entrée du VI appelé est une broche à gauche, chaque sortie une broche à droite.';
    if (!g?.missing) {
      // Une fonction surchargée (0.45) : la surcharge qu'exécute l'appel ; les fils suivent les broches de même nom.
      const group = viOverloads(doc.project, node.props.vi);
      if (group.length) {
        fields.push(field('Surcharge', select('subvi-overload', node.props.vi, group.map((vi) => [vi, shownText(viShown(doc.project, vi))]), (v) => {
          if (v !== node.props.vi) view.switchOverload(node.id, { ...node.props, vi: v });
        }), 'Laquelle des fonctions de ce nom l\'appel exécute : elles diffèrent par leurs entrées.'));
      }
      // Un VI générique (0.55) : le type T de cet appel, que l'analyse a déduit de ce qui est câblé.
      if (p.analysis?.vis?.[node.props.vi]?.generic) {
        const call = p.analysis?.vis?.[doc.name]?.genericCalls?.[node.id];
        fields.push(h('p', { class: 'insp-hint', 'data-key': 'subvi-generic' }, call
          ? `VI générique : ici, T = ${call.cpp} (${typeLabel(call.type)}). Le C++ l'appelle sous ce type, ${p.analysis.vis[node.props.vi].callName || p.analysis.vis[node.props.vi].funcName}<${call.cpp}>(…).`
          : 'VI générique : son type T se déduit de ce qui est câblé sur ses entrées génériques.'));
      }
      // Une entrée répétable : le nombre de ses entrées sur cet appel (0.18).
      const range = inputRange(subviDef(p.analysis?.vis?.[node.props.vi]?.interface), node.props);
      if (range) fields.push(countField(range, node));
      fields.push(h('div', { class: 'insp-actions' },
        h('button', { class: 'btn', onclick: () => openVi(doc.project, node.props.vi).catch(reportError) }, 'Ouvrir ce VI')));
    }
  } else if (node.type === 'macro') {
    // Valeur d'une macro (0.25) : la macro lue, parmi celles du projet et du VI qui ont une valeur.
    title = 'Valeur d\'une macro';
    kind = 'Constante définie par un #define';
    description = 'Lit la valeur d\'une macro : un nombre, une chaîne ou un booléen. Le type de la sortie est celui de la valeur. '
      + 'Changer la macro sur sa page change cette valeur partout où elle est lue, à la compilation.';
    const all = visibleMacros(projectInfo(doc.project)?.macros, doc.macros, false);   // sans les directives ni les macros-fonctions (0.28)
    const options = all.filter((m) => m.name && m.value && m.active !== false).map((m) => [m.name, `${m.name} = ${m.value} (${m.of})`]);
    const current = String(node.props.name || '');
    if (current && !options.some(([v]) => v === current)) options.unshift([current, `${current} (introuvable ou sans valeur)`]);
    if (!current) options.unshift(['', 'Choisir une macro…']);
    fields.push(field('Macro', select('macro-name', current, options, (v) => set('name', v)),
      options.length > (current ? 0 : 1) ? null : 'Aucune macro n\'a de valeur : donnez-en une sur la page des macros du projet, ou dans les propriétés du VI.', true));
    fields.push(h('div', { class: 'insp-actions' },
      h('button', { class: 'btn', onclick: () => openMacros(doc.project) }, 'Macros du projet'),
      h('button', { class: 'btn', onclick: () => openViMacros(doc) }, 'Macros du VI')));
  } else if (node.type === 'macrocall') {
    // Appeler une macro (0.28) : la macro-fonction appelée, ce que son appel rend, et le nombre des
    // arguments de « ... » pour une macro variadique.
    const all = visibleMacros(projectInfo(doc.project)?.macros, doc.macros, true);
    const current = String(node.props.name || '');
    const m = all.find((x) => x.name === current);
    title = 'Appeler une macro';
    kind = 'Macro-fonction définie par un #define';
    description = 'Une entrée par paramètre de la macro, que l\'appel reçoit tel qu\'on le câble ; « ... » en dernier paramètre en donne autant que voulu.';
    const options = all.filter((x) => x.active !== false).map((x) => [x.name, `${signatureOf(x)} (${x.of})`]);
    if (current && !options.some(([v]) => v === current)) options.unshift([current, `${current} (introuvable)`]);
    if (!current) options.unshift(['', 'Choisir une macro…']);
    fields.push(field('Macro', select('macrocall-name', current, options, (v) => view.setMacroName(node.id, v)),
      options.length > (current ? 0 : 1) ? null : 'Aucune macro-fonction : déclarez-en une sur la page des macros du projet, ou sur celle du VI.', true));
    if (m) {
      const result = macroResult(m);
      const body = String(m.value || '').split('\n');
      fields.push(h('pre', { class: 'insp-code', 'data-key': 'macrocall-define' },
        `#define ${signatureOf(m)}${m.statement ? ' do { … } while (0)' : body.length > 1 ? ' …' : body[0] ? ' ' + body[0] : ''}`));
      fields.push(h('p', { class: 'insp-hint', 'data-key': 'macrocall-result' }, result === 'none' ? 'Une instruction : l\'appel ne rend rien, et s\'écrit suivi d\'un point-virgule.'
        : result === 'first' ? 'L\'appel rend une valeur du type de sa première entrée.' : `L'appel rend ${typeLabel(result)}.`));
    }
    const range = view.countRange(node);
    if (range) fields.push(countField(range, node));
    fields.push(h('div', { class: 'insp-actions' },
      h('button', { class: 'btn', onclick: () => openMacros(doc.project) }, 'Macros du projet'),
      h('button', { class: 'btn', onclick: () => openViMacros(doc) }, 'Macros du VI')));
  } else if (FORMAT_NODES[node.type]) {
    // Nœud de format (0.24) : le format, que l'on modifie ici ou d'un double-clic sur sa bande ; ses
    // conversions en font les broches. La description dit lesquelles il connaît.
    const meta = FORMAT_NODES[node.type];
    const fd = formatDef(node);
    title = meta.title;
    kind = meta.kind;
    description = meta.summary;
    fields.push(field('Format', textInput('format', node.props.format ?? '', (v) => view.setFormat(node.id, v)),
      fd.error ? `Ce format n'est pas valable : ${fd.error}.`
        : node.type === 'scan' ? `${fd.outputs.length - 2} ${fd.outputs.length - 2 > 1 ? 'valeurs lues' : 'valeur lue'}, chacune par une sortie.`
          : `${fd.inputs.length} ${fd.inputs.length > 1 ? 'conversions' : 'conversion'}, chacune par une entrée.`, true));
    fields.push(h('dl', { class: 'insp-formats', 'data-key': 'format-help' },
      meta.conversions.flatMap(([spec, what]) => [h('dt', { class: /^[%\\]/.test(spec) ? null : 'word' }, spec), h('dd', {}, what)])));
  } else if (node.type === 'prop' || node.type === 'method') {
    // Nœud de propriétés ou de méthode (0.19) : le type de valeur, puis les propriétés choisies, une par
    // rangée, ou la méthode.
    const md = memberDef(node, p.blocks);
    const cls = md?.cls || null;
    const prop = node.type === 'prop';
    title = prop ? 'Nœud de propriétés' : 'Nœud de méthode';
    kind = cls ? (prop ? `Propriétés ${cls.of}` : `Méthode ${cls.of}`) : 'Type de valeur inconnu';
    description = prop
      ? 'Chaque propriété choisie est une sortie, lue sur la valeur que reçoit l\'entrée. Étirez le nœud pour en lire davantage. Le code généré les écrit comme on les écrirait à la main : m.rows(), z.real().'
      : 'La méthode s\'applique à la valeur que reçoit la première entrée ; ses autres entrées et ses sorties suivent. Le code généré l\'écrit comme on l\'écrirait à la main : m.inverse().';
    const classes = (p.blocks?.classes || []).map((c) => [c.type, c.name]);
    fields.push(field('Type de valeur', select('member-class', node.props.class || '', classes, (t) => view.setMemberClass(node.id, t))));
    if (cls && prop) {
      const items = node.props.items || [];
      items.forEach((id, k) => {
        const others = new Set(items.filter((x, j) => j !== k));
        const choices = (cls.properties || []).filter((m) => !others.has(m.id)).map((m) => [m.id, m.name]);
        const about = (cls.properties || []).find((m) => m.id === id)?.description;
        fields.push(lineField(`Propriété ${k + 1}`, select('prop-' + k, id, choices, (v) => view.setMemberItem(node.id, k, v)), node, k, items.length > 1, about));
      });
      const range = itemRange(node, p.blocks);
      if (range) fields.push(countField(range, node));
    } else if (cls) {
      const methods = (cls.methods || []).map((m) => [m.id, m.name]);
      fields.push(field('Méthode', select('member-method', node.props.method || '', methods, (v) => view.setMemberMethod(node.id, v)), md.method?.description));
    }
  } else if (node.type === 'ihmprop') {
    // « Propriétés » d'un élément de l'IHM (format 47) : ce que le nœud vise, puis une rangée par réglage.
    const sheet = ihmPropSheet(doc, node);
    ({ title, kind, description } = sheet);
    fields.push(...sheet.fields);
  } else if (node.type === 'ihmcall') {
    // « Méthode » d'un élément de l'IHM (format 52) : ce que le nœud vise, puis ce qu'il lui fait faire.
    const sheet = ihmCallSheet(doc, node);
    ({ title, kind, description } = sheet);
    fields.push(...sheet.fields);
  } else if (isClassNode(node)) {
    // Les nœuds d'une classe (0.41) : la classe, puis la méthode de « Méthode », ou les lignes de « Propriétés » (0.42).
    const types = projectTypes(doc.project);
    const members = projectInfo(doc.project)?.members || {};
    const cd = classDef(node, types, p.analysis, members, { cls: doc.cls, member: doc.member, role: doc.role });
    const t = cd?.cls || null;
    title = { new: 'Instancier', invoke: 'Méthode', delete: 'Détruire', self: 'Cet objet', objprop: 'Propriétés', parent: 'Méthode parente' }[node.type];
    // Les membres de classe (0.47) : « Propriétés de la classe », une méthode de classe, l'instance unique.
    const wide = (node.type === 'objprop' && !!node.props.static) || (node.type === 'invoke' && !!cd?.wide);
    if (node.type === 'objprop' && node.props.static) title = 'Propriétés de la classe';
    if (node.type === 'new' && cd?.single) title = 'Instance';
    kind = node.type === 'parent' ? (cd ? `${doc.role === 'constructor' ? 'Constructeur' : 'Méthode'} de « ${cd.owner} »` : 'Rien à exécuter ici')
      : t ? `Classe « ${t.name} »` : !node.props.type ? 'Classe à choisir' : `Classe « ${node.props.type} » absente du projet`;
    description = {
      new: 'Crée un objet de la classe, puis exécute son constructeur : ses entrées sont celles du nœud.',
      invoke: 'Exécute une méthode sur l\'objet câblé, comme le nœud Invoke de LabVIEW ; l\'objet ressort en tête, pour enchaîner les appels.',
      objprop: 'Lit ou écrit des attributs de l\'objet câblé, comme le nœud de propriétés de LabVIEW : une ligne par attribut, dans l\'ordre.',
      delete: 'Exécute les destructeurs de l\'objet, puis le libère : s\'en servir ensuite lève une erreur de code −12.',
      self: 'L\'objet sur lequel s\'exécute ce membre de la classe.',
      parent: 'Exécute ce membre tel que la classe de base le définit, sur cet objet, comme le nœud Call Parent Method de LabVIEW.',
    }[node.type];
    if (wide) description = node.type === 'objprop' ? 'Lit ou écrit les attributs de la classe, et lit ses constantes : une valeur pour toute la classe, sans objet.'
      : 'Exécute une méthode de classe, sans objet : ses entrées et ses sorties seulement.';
    if (node.type === 'new' && cd?.single) description = 'Rend l\'instance unique de la classe : le même objet à chaque fois, que son constructeur crée à son premier usage.';
    const choices = namedChoices(doc.project, node.props.type || null, 'class');
    if (node.type !== 'self' && node.type !== 'parent') {
      if (!choices.length) fields.push(h('p', { class: 'insp-hint' }, 'Ce projet n\'a pas encore de classe : créez-en une dans la page des types.'));
      else fields.push(field('Classe', select('class-type', node.props.type || '', t ? choices : [['', 'Choisir une classe…'], ...choices], (v) => view.retarget(node.id, v)),
        node.type === 'new' ? null : 'Câbler un objet d\'une autre classe la change aussi.'));
    }
    if (t && node.type === 'invoke') {
      // Les siennes, puis celles dont elle hérite (0.44), chacune avec ce qui la distingue. Une par nom de fonction (0.45) :
      // ses surcharges se choisissent ensuite, d'après leurs entrées.
      const methods = classMethods(types, members, t.name, doc.cls || null);
      const note = (x) => [x.m.static ? 'de classe' : null, memberAccess(x.m) !== 'public' ? (x.m.private ? 'privée' : 'protégée') : null,
        x.inherited ? `de ${x.cls}` : null].filter(Boolean);
      const byFn = new Map();
      for (const x of methods) byFn.set(fnOf(x.m), [...(byFn.get(fnOf(x.m)) || []), x]);
      const current = methods.find((m) => m.name === node.props.method) || null;
      const list = [...byFn].map(([fn, xs]) => [fn, fn + (note(xs[0]).length ? ` (${note(xs[0]).join(', ')})` : '')]);
      if (node.props.method && !current) list.unshift([node.props.method, `${node.props.method} (introuvable)`]);
      if (!node.props.method) list.unshift(['', 'Choisir une méthode…']);
      fields.push(field('Méthode', select('class-method', current ? fnOf(current.m) : node.props.method || '', list, (v) => {
        const first = byFn.get(v)?.[0];
        view.setClassProps(node.id, { ...node.props, method: first ? first.name : v });
      }), methods.length ? cd.member?.description : 'Cette classe n\'a pas encore de méthode : ajoutez-en une dans la page des types.', !methods.length));
      const overloads = current ? byFn.get(fnOf(current.m)) : null;
      if (overloads?.length > 1) {
        const keys = overloads.map((x) => memberKey(x.cls, x.name));
        const options = overloads.map((x, k) => [x.name, `${fnOf(x.m)} ${overloadSig(doc.project, keys[k], keys) || `« ${x.name} »`}` + (x.inherited ? ` (de ${x.cls})` : '')]);
        fields.push(field('Surcharge', select('class-overload', node.props.method, options, (v) => {
          if (v !== node.props.method) view.switchOverload(node.id, { ...node.props, method: v });
        }), 'Laquelle des méthodes de ce nom le nœud exécute : elles diffèrent par leurs entrées.'));
      }
    }
    // Plusieurs constructeurs (0.45) : celui qu'exécute « Instancier », ou « Méthode parente » dans un constructeur.
    const ctors = t && node.type === 'new' ? constructorsOf(types, members, t.name)
      : node.type === 'parent' && doc.role === 'constructor' && doc.cls ? constructorsOf(types, members, doc.cls, true) : null;
    if (ctors?.list.length > 1) {
      const options = ctors.list.map((m) => [m.name, shownText(memberShown(doc.project, ctors.cls, m))]);
      if (node.props.ctor && !ctors.list.some((m) => m.name === node.props.ctor)) options.unshift([node.props.ctor, `${node.props.ctor} (introuvable)`]);
      fields.push(field('Constructeur', select('class-ctor', node.props.ctor || ctors.list[0].name, options, (v) => {
        if (v !== (node.props.ctor || ctors.list[0].name)) view.switchOverload(node.id, { ...node.props, ctor: v });
      }), ctors.cls === (t?.name || doc.cls) ? 'Lequel de ses constructeurs le nœud exécute : ils diffèrent par leurs entrées.'
        : `Lequel des constructeurs de « ${ctors.cls} » le nœud exécute : ils diffèrent par leurs entrées.`));
    }
    if (t && node.type === 'objprop') {
      // Sur un objet, ou sur la classe (0.47) : ses attributs et ses constantes de classe, sans objet. Changer de l'un à
      // l'autre garde la première ligne de ce qui est offert.
      const offered = (classWide) => objPropChoices(t, doc.cls || null, p.analysis, types, classWide);
      const hasWide = offered(true).length > 0 || !!node.props.static;
      if (hasWide) {
        fields.push(field('Sur', select('objprop-on', node.props.static ? 'class' : 'object', [['object', 'Un objet'], ['class', 'La classe']], (v) => {
          const classWide = v === 'class';
          if (classWide === !!node.props.static) return;
          const first = offered(classWide).find((c) => c.read) || offered(classWide)[0];
          const props = { ...node.props, items: first ? [first.id] : [] };
          if (classWide) props.static = true;
          else delete props.static;
          view.setClassProps(node.id, props);
        }), 'Un objet : ses attributs, sur l\'objet câblé. La classe : ses attributs et ses constantes de classe, sans objet.'));
      }
      // Une rangée par ligne : l'attribut, puis le sens. Hors de la classe, un attribut privé ne s'offre que dans le sens
      // de ses accesseurs ; une ligne déjà présente ne se répète pas.
      const items = node.props.items || [];
      const options = offered(!!node.props.static);
      items.forEach((s, k) => {
        const { write, id } = objPropItem(s);
        const current = options.find((c) => c.id === id);
        const list = options.filter((c) => (write ? c.write : c.read) && (objPropText(c.id, write) === s || !items.includes(objPropText(c.id, write))))
          .map((c) => [c.id, c.name + ((write ? c.set : c.get) ? ` (par ${write ? c.set : c.get})` : '')]);
        if (!list.some(([v]) => v === id)) list.unshift([id, `${id} (attribut retiré, ou hors de portée sans accesseur)`]);
        const attribute = select('objprop-' + k, id, list, (v) => view.setMemberItem(node.id, k, objPropText(v, write)));
        const modes = [['read', 'Lecture'], ['write', 'Écriture']].filter(([m]) => m === (write ? 'write' : 'read')
          || (current && (m === 'write' ? current.write : current.read) && !items.includes(objPropText(id, m === 'write'))));
        const mode = select('objprop-mode-' + k, write ? 'write' : 'read', modes, (v) => {
          const text = objPropText(id, v === 'write');
          if (text !== s) view.setObjPropItems(node.id, items.map((x, j) => (j === k ? text : x)));
        });
        fields.push(lineField(`Ligne ${k + 1}`, [attribute, mode], node, k, items.length > 1, current?.description || null));
      });
      const range = itemRange(node, p.blocks, projectTypes(doc.project), doc.cls || null, p.analysis);
      if (range) fields.push(countField(range, node));
    }
    if (cd?.member) {
      fields.push(h('div', { class: 'insp-actions' },
        h('button', { class: 'btn', 'data-key': 'open-member', onclick: () => openVi(doc.project, memberKey(cd.owner || t.name, cd.member.name)).catch(reportError) },
          { new: 'Ouvrir le constructeur', invoke: 'Ouvrir la méthode', delete: 'Ouvrir le destructeur', parent: 'Ouvrir le membre de la base' }[node.type])));
    }
    fields.push(h('div', { class: 'insp-actions' },
      h('button', { class: 'btn', 'data-key': 'open-types', onclick: () => openTypes(doc.project) }, 'Ouvrir la page des types')));
  } else if (isBundle(node)) {
    // « Assembler », « Désassembler » (0.38) : le type du projet, puis les champs montrés, un par rangée. Sur un objet
    // (0.41), ses attributs : les privés dans les seuls membres de sa classe.
    const types = projectTypes(doc.project);
    const def = bundleDef(node, types);
    const t = def?.cluster || null;
    const bundle = node.type === 'bundle';
    const object = !!def?.object;
    title = bundle ? 'Assembler' : 'Désassembler';
    kind = t ? (object ? `Objet « ${t.name} »` : `Cluster « ${t.name} »`) : !node.props.type ? 'Type à choisir' : `Type « ${node.props.type} » absent du projet`;
    description = object
      ? (bundle ? 'Change les attributs de l\'objet câblé, dans l\'objet même ; l\'objet ressort, changé.' : 'Lit les attributs de l\'objet câblé ; l\'objet ressort en tête.')
      : bundle
        ? 'Compose un cluster : il part des valeurs initiales du type, ou du cluster câblé sur « à partir de », et y range chaque champ montré.'
        : 'Rend les champs d\'un cluster : chaque champ montré est une sortie.';
    const choices = namedChoices(doc.project, node.props.type || null, 'fields');
    if (!choices.length) {
      fields.push(h('p', { class: 'insp-hint' }, 'Ce projet n\'a pas encore de type : créez-en un dans la page des types.'));
    } else {
      fields.push(field('Type', select('bundle-type', node.props.type || '', t ? choices : [['', 'Choisir un type…'], ...choices], (v) => view.setBundleType(node.id, v))));
    }
    if (t) {
      // Chaque champ montré se choisit parmi ceux du type et ceux de ses sous-champs, à toute profondeur
      // (0.40) : « limites.min ». « Assembler » n'offre pas un champ qui en recouvre un autre déjà montré.
      const items = node.props.items || [];
      const range = itemRange(node, p.blocks, types, doc.cls || null);
      const paths = fieldPaths(types, t, doc.cls || null);
      items.forEach((id, k) => {
        const others = items.filter((x, j) => j !== k);
        const free = (q) => !others.includes(q.id) && !(node.type === 'bundle' && others.some((o) => overlaps(o, q.id)));
        const list = paths.filter(free).map((q) => [q.id, q.name]);
        if (!paths.some((q) => q.id === id)) list.unshift([id, object ? `${id} (attribut retiré, ou hors de portée)` : `${id} (champ retiré du type)`]);
        const about = paths.find((q) => q.id === id)?.description;
        fields.push(lineField(`${object ? 'Attribut' : 'Champ'} ${k + 1}`, select('prop-' + k, id, list, (v) => view.setMemberItem(node.id, k, v)), node, k, items.length > (range?.min ?? 1), about));
      });
      if (range) fields.push(countField(range, node));
    }
    fields.push(h('div', { class: 'insp-actions' },
      h('button', { class: 'btn', 'data-key': 'open-types', onclick: () => openTypes(doc.project) }, 'Ouvrir la page des types')));
  } else if (isEnumNode(node)) {
    // La constante d'une énumération et « Vers l'énumération » (0.39) : l'énumération du projet, puis la valeur.
    const ed = enumDef(node, projectTypes(doc.project));
    const t = ed?.enumeration || null;
    const constant = node.type === 'enum';
    title = constant ? 'Constante d\'énumération' : 'Vers l\'énumération';
    kind = t ? `Énumération « ${t.name} »` : !node.props.type ? 'Énumération à choisir'
      : projectType(doc.project, node.props.type) ? `« ${node.props.type} » est un cluster, pas une énumération` : `Énumération « ${node.props.type} » absente du projet`;
    description = constant
      ? 'L\'une des valeurs d\'une énumération, choisie par son nom.'
      : 'Convertit un entier, ou un nom, en valeur de l\'énumération ; « connue ? » dit s\'il correspond à l\'une d\'elles.';
    const choices = namedChoices(doc.project, node.props.type || null, 'enum');
    if (!choices.length) {
      fields.push(h('p', { class: 'insp-hint' }, 'Ce projet n\'a pas encore d\'énumération : créez-en une dans la page des types.'));
    } else {
      fields.push(field('Énumération', select('enum-type', node.props.type || '', t ? choices : [['', 'Choisir une énumération…'], ...choices], (v) => view.setEnumType(node.id, v))));
    }
    if (t && constant) {
      const about = (t.values || []).find((v) => v.id === (node.props.value ?? t.values?.[0]?.id));
      fields.push(field('Valeur', valueField('value', t.name, node.props.value ?? null, (v) => set('value', v), schedule),
        about ? `Vaut ${about.value}.${about.description ? ' ' + about.description : ''}` : 'L\'énumération n\'a plus cette valeur : choisissez-en une autre.', true));
    } else if (t) {
      fields.push(h('p', { class: 'insp-hint', 'data-key': 'enum-values' }, `Valeurs : ${(t.values || []).map((v) => `${v.name} = ${v.value}`).join(', ')}.`));
    }
    fields.push(h('div', { class: 'insp-actions' },
      h('button', { class: 'btn', 'data-key': 'open-types', onclick: () => openTypes(doc.project) }, 'Ouvrir la page des types')));
  } else if (node.type === 'code') {
    title = 'Nœud de code C++';
    kind = 'Un bloc dont on écrit le corps en C++';
    description = 'Un bloc dont on écrit le corps en C++ : chaque broche est une variable du code.';
    fields.push(
      field('Titre', textInput('code-title', node.props.title ?? '', (v) => view.applyCodeTitle(node, v)), 'Facultatif. Il se lit sur le bandeau du nœud et dans le code généré.'),
      h('div', { class: 'insp-actions' },
        h('button', { class: 'btn', 'data-key': 'code-edit', onclick: () => view.editCode(node) }, 'Modifier le code'),
        h('button', { class: 'btn', 'data-key': 'code-input', onclick: () => view.editCodePin(node, 'inputs').catch(reportError) }, 'Ajouter une entrée'),
        h('button', { class: 'btn', 'data-key': 'code-output', onclick: () => view.editCodePin(node, 'outputs').catch(reportError) }, 'Ajouter une sortie')));
  } else if (isStructure(node)) {
    const info = STRUCT[node.type];
    title = info.title;
    kind = 'Structure';
    description = info.description;
    fields.push(...structureFields(doc, node));
    if (isLoop(node)) {
      fields.push(
        // Des tours parallèles (0.34) ne se passent rien de l'un à l'autre : pas de registre.
        isParallel(node) ? null : h('div', { class: 'insp-actions' },
          h('button', { class: 'btn', title: 'Un registre à décalage reporte une valeur d\'une itération à la suivante : ce qui est câblé à droite ressort à gauche au tour suivant.',
            onclick: () => view.addShiftRegister(node) }, 'Ajouter un registre à décalage')));
      // Chaque registre travaille sur une copie de sa valeur initiale, ou sur une variable (0.20).
      const registers = (node.tunnels || []).filter((t) => t.kind === 'shift').sort((a, b) => a.y - b.y);
      registers.forEach((t, k) => {
        const choices = [['', 'Une copie de sa valeur initiale'],
          ...doc.allVariables().filter((v) => !v.const).map((v) => [v.id, `La variable « ${v.name} »`])];
        if (t.var && !choices.some(([id]) => id === t.var)) choices.push([t.var, 'Une variable qui n\'existe plus']);
        fields.push(field(registers.length > 1 ? `Registre ${k + 1}, travaille sur` : 'Le registre travaille sur',
          select('register-' + t.id, t.var || '', choices, (id) => (id ? view.bindRegister(node, t.id, id) : view.unbindRegister(node, t.id))),
          k === registers.length - 1
            ? 'Sur une variable, la boucle la lit au début de chaque tour et l\'écrit à la fin. Sur une copie, la variable ne change pas pendant la boucle.'
            : null));
      });
    }
  } else if (def) {
    // Une constante dont le type se choisit (0.39) : un entier de 8 à 64 bits, signé ou non ; un flottant double
    // ou simple. Sa valeur se saisit et se montre dans ce type.
    const typed = representedType(def, node.props);
    if (typed && def.represents === 'dict') {
      // La constante dictionnaire (0.56) : sa clé, une chaîne ou un entier ; ses valeurs, des nombres, des booléens ou des
      // chaînes.
      const { key, item } = splitType(typed);
      fields.push(field('Clé', select('const-key', key, KEY_TYPES, (k) => view.setConstantType(node.id, makeDict(k, item))), 'Une chaîne, ou un entier.'));
      fields.push(field('Valeurs', select('const-item', item, DICT_CONSTANT_VALUES, (v) => view.setConstantType(node.id, makeDict(key, v))),
        'Des nombres, des booléens ou des chaînes. Un dictionnaire d\'autres valeurs (de clusters, de tableaux…) se remplit avec « Insérer dans le dictionnaire ».'));
    } else if (typed) {
      const label = (t) => typeLabel(t).replace(/^./, (c) => c.toUpperCase());
      fields.push(field('Type', select('const-type', typed, def.represents.map((t) => [t, label(t)]), (t) => view.setConstantType(node.id, t)),
        isFloatBase(splitType(typed).base) ? 'Double (DBL) : 64 bits, 15 chiffres. Simple (SGL) : 32 bits, 7 chiffres.'
          : 'I : signé, U : sans signe ; puis le nombre de bits. Un calcul qui déborde de son type reboucle : 200 + 100 donne 44 en U8.'));
    }
    // Une popup se voit telle que le programme l'ouvrira (popups.js).
    if (isPopup(node)) {
      fields.push(h('div', { class: 'insp-actions' }, h('button', {
        class: 'btn', 'data-key': 'popup-see', title: 'La popup, telle que le programme l\'ouvrira ; un double-clic sur le bloc la montre aussi.',
        onclick: () => previewPopup(doc, node, def),
      }, node.type === 'popup.notify' ? 'Voir la notification' : 'Voir la popup')));
    }
    // Ce qui s'écrit de ses entrées, tant que rien n'y est câblé ; une valeur d'office ne s'enregistre pas.
    fields.push(...inputFields(def, node.props, {
      wired: (pin) => !!wireInto(doc, node, pin), redraw: schedule,
      set: (id, v) => doc.change(() => {
        if (JSON.stringify(v) === JSON.stringify(def.inputs.find((q) => q.id === id).default)) delete node.props[id];
        else node.props[id] = v;
      }),
    }));
    for (const param of def.params || []) {
      // Une propriété qui ne vaut que pour certains réglages (0.30) : le port TCP, pour une liaison TCP.
      if (param.when && !appliesTo(def, node, param.when)) continue;
      const value = node.props[param.id] ?? param.default;
      const type = typed && param.id === 'value' ? typed : param.type;
      const own = paramControl(param, value, (v) => set(param.id, v));
      if (own) {
        fields.push(field(param.name, own, param.about));
        continue;
      }
      fields.push(field(param.name, valueField(param.id, type, value, (v) => set(param.id, v), schedule, null, node.props.base), param.about || valueHint(type)));
      // Une constante câblée sur une entrée qui attend un chemin (paths.js) : il se choisit sur le disque.
      if (def.style === 'const' && param.id === 'value' && type === 'string') fields.push(browseLine(view.pathTarget(node.id), () => view.browsePath(node.id)));
      // Une constante entière : sa base d'affichage, sur le diagramme et dans le code généré.
      if (def.style === 'const' && isIntegerType(type)) {
        fields.push(intBaseField('int-base', node.props.base, (b) => doc.change(() => {
          if (b) node.props.base = b;
          else delete node.props.base;
        })));
      }
    }
    // Bloc au nombre d'entrées réglable, ou à groupe répété : un compteur, avec ses deux boutons.
    const range = inputRange(def, node.props);
    if (range) fields.push(countField(range, node));
    // Sur des objets (0.46) : l'opérateur de leur classe qu'il applique, d'après la vérification ; un clic l'ouvre.
    const applied = [...new Set(p.analysis?.vis?.[doc.name]?.operators?.[node.id] || [])];
    if (applied.length) {
      const named = applied.map((k) => `« ${k.slice(k.indexOf(':') + 1)} » de « ${k.slice(0, k.indexOf(':'))} »`);
      const op = p.analysis?.vis?.[applied[0]]?.op || '';
      fields.push(h('p', { class: 'insp-hint', 'data-key': 'block-operator' }, `Sur ces objets, il applique l'opérateur ${op} de leur classe : ${named.join(', ')}.`),
        h('div', { class: 'insp-actions' }, applied.map((k) => h('button', { class: 'btn', 'data-key': 'open-operator', onclick: () => openVi(doc.project, k).catch(reportError) },
          applied.length > 1 ? `Ouvrir « ${k.slice(k.indexOf(':') + 1)} »` : 'Ouvrir l\'opérateur'))));
    }
    if (def.library && def.library !== 'core') kind += ` (bibliothèque « ${def.library} »)`;
  } else {
    kind = 'Bloc inconnu';
    description = 'Ce type de bloc n\'existe pas dans les bibliothèques du projet.';
  }

  put(root, titleLine(title, nodeTopic(node, def), 'ce bloc'), kind ? h('p', { class: 'insp-kind' }, kind) : null, about(description), fields);

  const diags = (p.analysis?.diagnostics || []).filter((d) => d.vi === doc.name && d.node === node.id);
  for (const d of diags) put(root, h('p', { class: 'insp-diag ' + d.severity }, d.message));

  if (g && isStructure(node)) {
    const option = (pin) => indexingToggle(doc, node, pin);
    put(root, edgeList('Bord gauche', g.inputs, '▸', option), edgeList('Bord droit', g.outputs, '◂', option),
      node.type === 'sequence' ? pinList('Passages d\'un cadre aux suivants', passages(doc, node), '›') : null);
  } else if (g && node.type === 'code') {
    // Un clic sur une broche ouvre son nom et son type.
    const edit = (side) => (p) => {
      const pin = codePins(node, side).find((x) => x.id === p.id);
      if (pin) view.editCodePin(node, side, pin).catch(reportError);
    };
    const tip = (list) => list.map((p) => ({ ...p, tip: 'Changer le nom ou le type de cette broche' }));
    put(root, pinList('Entrées', tip(g.inputs), '▸', null, edit('inputs')), pinList('Sorties', tip(g.outputs), '◂', null, edit('outputs')));
  } else if (g) {
    put(root, pinList('Entrées', g.inputs, '▸'), pinList('Sorties', g.outputs, '◂'));
  }
  if (node.type !== 'comment') {
    put(root, h('p', { class: 'insp-ref insp-end' }, `Repère dans le code C++ : [${node.id}]`));
  }
}
