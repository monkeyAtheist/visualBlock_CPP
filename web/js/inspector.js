// inspector.js — colonne de droite : propriétés du bloc sélectionné, ou du VI si rien n'est sélectionné.

import { h, put, scopeGlyph } from './util.js';
import {
  S, on, proj, activeDoc, activePage, projectInfo, openVi, openGlobals, openMacros, openViMacros, pageDoc, setMain, setStandard, reportError, overridesFor,
} from './store.js';
import { api } from './api.js';
import {
  BASE_TYPES, typeLabel, typeClass, isConcrete, splitType, makeType, cppType, valueHint, convertValue, defaultValue, formatValue, isIntegerType,
} from './types.js';
import {
  STRUCT, isStructure, isLoop, isFlat, shownFrame, frameLabel, frameRuns, caseKind, caseValuesText, parseCaseValues,
  disableState, continuesWhileTrue, CASE_KINDS, DISABLE_STATES, passageSpan, FIXED, TRY_CATCH, conditionDirective,
} from './structures.js';
import { field, textInput, select, valueField, intBaseField, typeFields, rebuild } from './fields.js';
import { toast } from './dialogs.js';
import { inputRange, subviDef, memberDef, itemRange } from './blocks.js';
import { isInputScope } from './doc.js';
import { codePins } from './code.js';
import { ARG_NODES } from './geometry.js';
import { FORMAT_NODES, formatDef } from './formats.js';
import { visibleMacros, macroResult, signatureOf } from './macrolist.js';

let view = null;
let pending = 0;

const AUTO = ['auto', 'Automatique (ce qu\'on y écrit)'];

// Une variable, dite en toutes lettres selon sa portée.
const SCOPE_NAME = { local: 'variable locale', in: 'entrée du VI', out: 'sortie du VI', inout: 'entrée et sortie du VI', global: 'variable globale du projet' };
// Où se trouve un accès, dans la liste des accès d'une variable : court, la colonne est étroite.
const IN_STRUCT = { while: 'boucle While', for: 'boucle For', case: 'condition', disable: 'désactivation', timed: 'boucle cadencée', try: 'gestion d\'erreur' };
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
  for (const evt of ['active', 'selection', 'analysis', 'doc', 'state']) on(evt, schedule);
}

// Le rendu est différé et regroupé : un champ en cours de saisie garde le focus, son texte et sa
// sélection même si le panneau est reconstruit entre-temps.
function schedule() {
  if (pending) return;
  pending = setTimeout(() => {
    pending = 0;
    rebuild(document.getElementById('inspector'), render);
  }, 0);
}

// --- Rendu ---------------------------------------------------------------------------------------

function render(root) {
  root.replaceChildren();
  const doc = activeDoc();
  if (!doc) {
    if (activePage()?.kind === 'globals') renderGlobalsPage(root, activePage().project);
    else if (activePage()?.kind === 'macros') renderMacrosPage(root, activePage());
    else put(root, h('div', { class: 'insp-empty' }, 'Les propriétés du bloc sélectionné s\'affichent ici.'));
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
    h('h2', { class: 'insp-title' }, 'Fil'),
    h('p', { class: 'insp-kind' }, h('span', { class: 'pin-chip ' + typeClass(type) }, ''), ' ',
      type === 'unknown' ? 'Type pas encore connu' : typeLabel(type).replace(/^./, (c) => c.toUpperCase())),
    h('dl', { class: 'insp-facts' },
      fact('Donnée', info.data || '—', 'wire-data'),
      fact('Part de', info.from, 'wire-from'),
      fact('Arrive à', info.to, 'wire-to'),
      info.coercedTo ? fact('Conversion', `en ${typeLabel(info.coercedTo)}, à l'arrivée`, 'wire-coerced') : null,
      info.others.length ? fact('Va aussi à', info.others.join(' ; '), 'wire-others') : null,
      info.broken ? null : fact('Dans le C++', cppFact(doc, info.key))),
    h('p', { class: 'insp-text', 'data-key': 'wire-route' },
      'Un fil se déplace segment par segment : tirez un tronçon vertical de côté, un tronçon horizontal vers le haut ou le bas. '
      + (wire?.route ? 'Ce fil suit un tracé choisi à la main.' : '')),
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
function pinList(title, pins, glyph, extra, onPick) {
  if (!pins.length) return null;
  return h('div', { class: 'insp-pins' },
    h('div', { class: 'insp-sub' }, title),
    pins.map((p) => [
      h(onPick ? 'button' : 'div', { class: 'insp-pin' + (onPick ? ' pick' : ''), type: onPick ? 'button' : null, title: p.tip || null, onclick: onPick ? () => onPick(p) : null },
        h('span', { class: 'pin-chip ' + typeClass(p.type) }, typeof glyph === 'function' ? glyph(p) : glyph),
        h('span', { class: 'pin-name' }, p.name),
        h('span', { class: 'pin-type' }, (p.note ? p.note : typeLabel(p.type)) + (p.coerced ? ', converti' : ''))),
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
    h('h2', { class: 'insp-title' }, 'Sélection'),
    h('p', { class: 'insp-text' }, parts.join(' et ') + (nodeCount + wireCount > 1 ? ' sélectionnés.' : ' sélectionné.')),
    wireCount && !nodeCount ? h('p', { class: 'insp-text' },
      'Un fil se déplace segment par segment : tirez un tronçon vertical de côté, un tronçon horizontal vers le haut ou le bas. '
      + (chosen.length ? (chosen.length === wireCount && wireCount === 1 ? 'Ce fil suit un tracé choisi à la main.' : `Tracé choisi à la main : ${chosen.length} sur ${wireCount}.`) : '')) : null,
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

  if (node.type === 'case') {
    const kind = caseKind(node);
    fields.push(field('Sélecteur', select('case-kind', kind, CASE_KINDS, (v) => view.setCaseKind(node, v)),
      kind === 'bool' ? 'Câbler un entier ou une chaîne sur le sélecteur change ce réglage tout seul.'
        : kind === 'int' ? 'Un flottant câblé sur le sélecteur est arrondi à l\'entier le plus proche.'
          : 'Les textes se comparent exactement, majuscules et accents compris.'));
    fields.push(field('Cas affiché', select('shown', String(shown), frames, (v) => view.showFrame(node, Number(v))),
      'Chaque cas a son propre diagramme. Un tunnel de sortie doit être câblé dans tous.'));
    if (kind !== 'bool') {
      const frame = node.frames[shown];
      const values = textInput('case-values', caseValuesText(frame), (text) => {
        const parsed = parseCaseValues(text, kind);
        if (!parsed.ok || (!parsed.values.length && !frame.default)) {
          toast(parsed.ok ? 'Il faut au moins une valeur : seul le cas par défaut peut s\'en passer.' : parsed.error, 'error');
          schedule();
          return;
        }
        view.setCaseValues(node, shown, parsed.values);
      });
      const fallback = h('input', { type: 'checkbox', 'data-key': 'case-default' });
      fallback.checked = !!frame.default;
      fallback.disabled = !!frame.default;   // on désigne un autre cas par défaut, on n'en retire pas
      fallback.addEventListener('change', () => doc.change(() => doc.setDefaultCase(node, shown)));
      fields.push(
        field('Valeurs de ce cas', values, kind === 'int' ? 'Des entiers, séparés par des virgules.' : 'Des textes, séparés par des virgules ; entre guillemets s\'ils en contiennent une.'),
        h('label', { class: 'insp-check' }, fallback, 'Cas par défaut : toutes les autres valeurs'),
        h('div', { class: 'insp-actions' },
          h('button', { class: 'btn', 'data-key': 'case-add', onclick: () => view.addFrameTo(node, shown + 1) }, 'Ajouter un cas'),
          h('button', { class: 'btn', onclick: () => view.addFrameTo(node, shown + 1, shown) }, 'Dupliquer'),
          h('button', { class: 'btn danger', disabled: count <= 2 ? true : null, onclick: () => view.removeFrameOf(node, shown) }, 'Supprimer ce cas')));
    }
  }

  if (node.type === 'sequence') {
    fields.push(field('Présentation', select('layout', isFlat(node) ? 'flat' : 'stack',
      [['flat', 'À plat : les cadres côte à côte'], ['stack', 'Empilée : un cadre à la fois']], (v) => view.setLayout(node, v)),
    `${count === 1 ? 'Un cadre' : count + ' cadres'}, exécutés ${isFlat(node) ? 'de gauche à droite' : 'dans l\'ordre de leur numéro'}.`));
    if (!isFlat(node)) fields.push(field('Cadre affiché', select('shown', String(shown), frames, (v) => view.showFrame(node, Number(v)))));
    fields.push(
      h('div', { class: 'insp-actions' },
        h('button', { class: 'btn', 'data-key': 'frame-add', onclick: () => view.addFrameTo(node, isFlat(node) ? count : shown + 1) }, 'Ajouter un cadre')),
      h('p', { class: 'insp-text' }, isFlat(node)
        ? 'Ce fil se tire comme entre deux blocs voisins : son passage, un carré marqué d\'un chevron, se pose sur le trait de séparation. Il ne remonte pas vers un cadre précédent.'
        : 'Pour qu\'une valeur passe aux cadres suivants : clic droit sur la sortie qui la donne, « Passer cette valeur aux cadres suivants ». Elle attend ensuite sur leur bord gauche.'),
      h('p', { class: 'insp-text' }, 'Un clic droit sur le bord d\'un cadre le déplace ou le supprime.'));
  }

  if (node.type === 'disable') {
    const state = disableState(node);
    const debug = !!S.info?.settings?.debug;
    const cond = proj(doc.project).analysis?.vis?.[doc.name]?.conditions?.[node.id];
    fields.push(field('État', select('state', state, DISABLE_STATES, (v) => view.setDisableState(node, v)),
      state === 'debug' ? `Le cadre Actif s'exécute quand « Débogage » est coché dans la barre d'outils, le cadre Inactif sinon. En ce moment : ${debug ? 'Actif' : 'Inactif'}.`
        : state === 'macro' ? 'Le cadre Actif est compilé quand la condition est vraie, le cadre Inactif sinon : les deux sont générés, entre #if et #else.'
          : 'Le cadre écarté reste sur le diagramme, hachuré : il est vérifié, mais rien n\'en est généré.'));
    if (state === 'macro') {
      // La condition (0.25), et ce qu'elle vaut avec les macros du projet et du VI.
      const now = Array.isArray(cond) ? (cond[debug ? 1 : 0] ? 'vraie : le cadre Actif est compilé' : 'fausse : le cadre Inactif est compilé') : null;
      fields.push(field('Condition', textInput('condition', node.props?.condition || '', (v) => {
        if (!v.trim()) return;
        doc.change(() => {
          node.props.condition = v.trim();
        });
      }), h('span', {}, h('code', {}, conditionDirective(node.props?.condition)), now ? ` — en ce moment ${now}.` : '.',
        ' defined(NOM) teste une macro ; !, &&, ||, les comparaisons et les opérations entières se combinent.')));
    }
    fields.push(field('Cadre affiché', select('shown', String(shown), frames.map(([k, name]) => [k, name + (frameRuns(node, Number(k), debug, cond) ? '' : ' (écarté)')]),
      (v) => view.showFrame(node, Number(v)))));
  }

  if (node.type === 'timed') {
    fields.push(
      h('p', { class: 'insp-text' }, 'Le premier tour commence tout de suite ; chacun des suivants à son échéance, comptée depuis le départ : la durée du contenu ne décale pas la cadence. Si un tour dure plus que la période, le suivant commence aussitôt et « en retard » le signale.'),
      fixedList('Bornes de droite, relues à la fin de chaque tour', FIXED.timed.right.slice().reverse()),
      fixedList('Bornes de gauche, données au début de chaque tour', [['i', 'i32', 'i', 'i : numéro du tour, à partir de 0'], ...FIXED.timed.left.slice(1)]),
      h('p', { class: 'insp-text' }, 'Une variable câblée sur N ou sur la période permet de les changer en cours de route : la boucle les relit à chaque tour.'));
  }

  if (node.type === 'try') {
    const handler = node.frames[TRY_CATCH];
    const catches = handler.wires.length > 0 || handler.nodes.some((n) => n.type !== 'comment');
    fields.push(field('Cadre affiché', select('shown', String(shown), frames, (v) => view.showFrame(node, Number(v))),
      shown === 0 ? 'Ce qui peut échouer. Une erreur interrompt ce cadre là où elle est levée, même au fond d\'un sous-VI.'
        : shown === TRY_CATCH ? 'Ce qu\'on fait quand une erreur est levée dans « Essayer ». Ses bornes donnent le code et le message de l\'erreur.'
          : 'Ce qu\'on fait dans tous les cas, erreur ou non : fermer un fichier, couper une alimentation.'));
    fields.push(h('p', { class: 'insp-text' }, catches
      ? 'L\'erreur est attrapée : après « En cas d\'erreur » puis « Dans tous les cas », l\'exécution continue à la suite de la structure. Câblez Vrai sur la borne ↑ pour que l\'erreur reprenne son chemin.'
      : 'Le cadre « En cas d\'erreur » est vide : l\'erreur n\'est pas attrapée. Elle reprend son chemin une fois « Dans tous les cas » exécuté.'));
    fields.push(h('p', { class: 'insp-text' }, 'Un tunnel de sortie se câble dans « Essayer », et dans « En cas d\'erreur » quand ce cadre attrape l\'erreur.'));
    if (shown === TRY_CATCH) {
      fields.push(fixedList('Bornes de ce cadre', [...FIXED.try.left, ...FIXED.try.right]));
    }
  }
  return fields;
}

// Légende des bornes fixes d'une structure : leur signe, puis ce qu'elles sont.
function fixedList(title, list) {
  return h('div', { class: 'insp-pins' },
    h('div', { class: 'insp-sub' }, title),
    list.map(([id, type, text, tip]) => h('div', { class: 'insp-pin fixed' },
      h('span', { class: 'pin-chip ' + (id === 'stop' ? 'stop' : typeClass(type)) }, id === 'stop' ? '■' : text),
      h('span', { class: 'pin-note' }, tip))));
}

// La page « Variables globales » est affichée : ce que sont ces variables, et ce qu'elles deviennent.
function renderGlobalsPage(root, project) {
  const globals = projectInfo(project)?.globals || [];
  const constants = globals.filter((g) => g.const).length;
  const count = !globals.length ? 'Aucune variable pour l\'instant.'
    : `${globals.length === 1 ? '1 variable' : globals.length + ' variables'}${constants ? `, dont ${constants === 1 ? '1 constante' : constants + ' constantes'}` : ''}.`;
  put(root,
    h('h2', { class: 'insp-title' }, 'Variables globales'),
    h('p', { class: 'insp-kind' }, `Projet « ${project} »`),
    h('p', { class: 'insp-text' }, count),
    h('div', { class: 'insp-sub' }, 'Variable globale'),
    h('p', { class: 'insp-text' }, 'Commune à tous les VI du projet : ce qu\'un VI y écrit, les autres le lisent. Elle part de sa valeur initiale au lancement du programme.'),
    h('div', { class: 'insp-sub' }, 'Constante'),
    h('p', { class: 'insp-text' }, 'Une valeur du projet qui porte un nom : les VI la lisent, aucun ne peut la changer. Un seuil, une tolérance, un nombre d\'essais.'),
    h('div', { class: 'insp-sub' }, 'Dans le code C++'),
    h('p', { class: 'insp-text' }, 'Elles sont dans l\'espace de noms ', h('code', {}, 'flg'), ' : l\'onglet « Code C++ » montre ',
      h('code', {}, 'fl_globals.h'), ' et ', h('code', {}, 'fl_globals.cpp'), ' tels qu\'ils seront générés.'));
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
    h('h2', { class: 'insp-title' }, page.vi ? 'Macros du VI' : 'Macros'),
    h('p', { class: 'insp-kind' }, page.vi ? `VI « ${page.vi} » du projet « ${project} »` : `Projet « ${project} »`),
    h('p', { class: 'insp-text' }, !macros.length ? 'Aucune macro pour l\'instant.' : counts.join(' ; ') + '.'));
  if (!page.vi) {
    // La norme du C++ des programmes du projet (0.28) : le C++20 apporte __VA_OPT__ aux macros variadiques.
    const info = projectInfo(project);
    put(root, field('Norme du C++', select('cpp-standard', info?.standard || 'c++17', [['c++17', 'C++17'], ['c++20', 'C++20']],
      (v) => setStandard(project, v).catch(reportError)), 'Celle des programmes du projet. Le C++20 permet __VA_OPT__ dans une macro variadique.'));
  }
  put(root,
    h('div', { class: 'insp-sub' }, 'Compilation conditionnelle'),
    h('p', { class: 'insp-text' }, 'Sur cette page, #ifdef, #ifndef, #if, #elif, #else et #endif entourent les macros qu\'ils choisissent ; la colonne « Compilée » '
      + 'dit lesquelles comptent. Dans un VI, une structure de désactivation « selon une condition » retient son cadre Actif quand la condition est vraie, '
      + 'son cadre Inactif sinon : ', h('code', {}, 'defined(SIMULATION)'), ' devient ', h('code', {}, '#ifdef SIMULATION'), ', ',
      h('code', {}, '!defined(TRACE)'), ' devient ', h('code', {}, '#ifndef TRACE'), '. FL_DEBUG est défini quand « Débogage » est coché.'),
    h('div', { class: 'insp-sub' }, 'Macro-fonction'),
    h('p', { class: 'insp-text' }, 'Ses paramètres, puis son corps : ', h('code', {}, '#x'), ' fait une chaîne du paramètre x, ', h('code', {}, 'a##b'),
      ' colle deux morceaux en un nom. « ... » en dernier paramètre la rend variadique : ', h('code', {}, '__VA_ARGS__'), ' désigne ses arguments en plus, et ',
      h('code', {}, '__VA_OPT__(,)'), ' n\'écrit la virgule que s\'il y en a (C++20). Une instruction s\'écrit do { … } while (0), pour se suivre d\'un point-virgule '
      + 'comme une autre. Elle s\'emploie dans un nœud de code C++, ou s\'appelle par le bloc « Appeler une macro ».'),
    h('div', { class: 'insp-sub' }, 'Valeur d\'une macro'),
    h('p', { class: 'insp-text' }, 'Une macro qui vaut un nombre (8, 2.5), une chaîne ("banc") ou un booléen se lit dans un VI par le bloc « Valeur d\'une macro », '
      + 'de la famille Constantes.'),
    h('div', { class: 'insp-sub' }, 'Dans le code C++'),
    h('p', { class: 'insp-text' }, page.vi
      ? ['L\'onglet « Code C++ » montre le fichier du VI : ses macros sont en tête, après ses inclusions.']
      : ['L\'onglet « Code C++ » montre ', h('code', {}, 'fl_macros.h'), ', que chaque VI du projet inclut. Un VI peut aussi avoir ses propres macros, '
        + 'sur sa page : clic droit sur le VI dans l\'arborescence, « Macros du VI ».']));
}

// Macros du VI (0.25) : des #define écrits en tête de son fichier, que lui seul voit. Depuis la 0.28, elles
// se modifient sur leur page, comme celles du projet ; l'inspecteur en dit le nombre et y mène.
function viMacros(root, doc) {
  const n = doc.macros.length;
  const defines = doc.macros.filter((m) => !m.directive).length;
  const text = !n ? 'Aucune. Une macro du VI n\'est vue que de lui ; celles du projet, de tous ses VI.'
    : [defines ? `${defines === 1 ? '1 macro' : defines + ' macros'}` : null, n - defines ? `${n - defines === 1 ? '1 directive' : (n - defines) + ' directives'}` : null]
      .filter(Boolean).join(', ') + '.';
  put(root,
    h('div', { class: 'insp-sub' }, 'Macros du VI'),
    h('p', { class: 'insp-hint', 'data-key': 'vi-macros' }, text),
    h('div', { class: 'insp-actions' },
      h('button', { class: 'btn', 'data-key': 'vm-open', onclick: () => openViMacros(doc) }, 'Ouvrir les macros du VI'),
      h('button', { class: 'btn', onclick: () => openMacros(doc.project) }, 'Macros du projet')));
}

function renderVi(root, doc) {
  const analysis = proj(doc.project).analysis;
  const vi = analysis?.vis?.[doc.name];
  const info = projectInfo(doc.project);
  const isMain = info?.main === doc.name;

  put(root,
    h('h2', { class: 'insp-title' }, doc.name),
    h('p', { class: 'insp-kind' }, isMain ? `VI principal du projet « ${doc.project} »` : `VI du projet « ${doc.project} »`),
    field('Description', textInput('desc', doc.description, (v) => doc.change(() => {
      doc.description = v;
    }), true), 'Reprise en commentaire dans l\'en-tête C++ généré.'));

  // Entrées et sorties dans l'ordre de l'interface (celui des broches du sous-VI), puis les locales.
  const inputs = vi?.interface.inputs || [];
  const outputs = vi?.interface.outputs || [];
  const locals = doc.variables.filter((v) => v.scope === 'local').map((v) => ({ id: v.id, name: v.name, type: shownType(doc, v) }));
  const focusFirst = (p) => {
    // Un accès, ou à défaut la boucle dont un registre travaille sur la variable (0.20).
    const first = doc.accesses(p.id)[0] || doc.registersOn(p.id)[0]?.node;
    if (first) view.focusNode(first.id);
  };
  const tip = (list) => list.map((p) => ({ ...p, tip: 'Montrer cette variable sur le diagramme' }));
  if (!inputs.length && !outputs.length) {
    put(root, h('p', { class: 'insp-text' },
      'Ce VI n\'a ni entrée ni sortie. Posez une variable « Entrée du VI » ou « Sortie du VI » pour lui en donner : elles deviennent les broches du VI quand un autre l\'appelle.'));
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
    pinList('Variables globales utilisées', tip(globals), (g) => scopeGlyph(g.constant ? 'const' : 'global', 11), null, focusFirst),
    h('div', { class: 'insp-actions' },
      h('button', { class: 'btn', onclick: () => openGlobals(doc.project) }, 'Ouvrir les variables globales')));
  viMacros(root, doc);

  if (vi) {
    // Ce qui se copie cher passe par référence, sauf une entrée dans laquelle le VI écrit.
    // Une entrée et sortie : la variable de l'appelant, par référence. Sous une forme variadique (0.22),
    // ce qui se répète vient le dernier : le nombre et « ... », ou le paquet du modèle.
    const byReference = (t) => (t.type === 'string' || splitType(t.type).rank > 0) && !t.written;
    const form = vi.interface?.form || '';
    const rin = inputs.find((t) => t.repeat);
    const rout = outputs.find((t) => t.repeat);
    const params = [
      ...inputs.filter((t) => !(t.repeat && form))
        .map((t) => (t.inout ? `${cppType(t.type)}& ` : byReference(t) ? `const ${cppType(t.type)}& ` : cppType(t.type) + ' ') + t.ident),
      ...outputs.filter((t) => !t.inout && !(t.repeat && (form === 'c' || (form === 'template' && !rin)))).map((t) => cppType(t.type) + '& ' + t.ident),
    ];
    if (form === 'c') params.push(`int32_t nombre_${(rin || rout).ident}, ...`);
    if (form === 'template') params.push(rin ? `const T&... liste_${rin.ident}` : `T&... liste_${rout.ident}`);
    put(root,
      h('div', { class: 'insp-sub' }, 'Fonction C++ générée'),
      h('pre', { class: 'insp-code', 'data-key': 'vi-signature' }, (form === 'template' ? 'template <typename... T>\n' : '') + `void ${vi.funcName}(${params.join(', ')})`));
  }

  // Réglage d'affichage de la feuille : il n'appartient pas au VI et ne s'enregistre pas.
  const order = h('input', { type: 'checkbox', 'data-key': 'show-order' });
  order.checked = view.showOrder;
  order.addEventListener('change', () => view.setShowOrder(order.checked));
  put(root,
    h('div', { class: 'insp-sub' }, 'Ordre d\'exécution'),
    h('label', { class: 'insp-check', title: 'Touche O' }, order, 'Numéroter tous les blocs'),
    h('p', { class: 'insp-hint' },
      'Dans un cadre, un bloc attend ceux dont il reçoit un fil ; les autres s\'exécutent de gauche à droite, puis de haut en bas. '
      + 'Les accès à une variable dont l\'ordre compte sont toujours numérotés.'));

  if (isMain) {
    put(root, h('p', { class: 'insp-text' },
      'L\'exécutable lance ce VI. Chaque entrée devient une option --nom=valeur (--nom=1,2,3 pour un tableau), chaque sortie est affichée à la fin.'));
  } else {
    put(root, h('div', { class: 'insp-actions' },
      h('button', { class: 'btn', onclick: () => setMain(doc.project, doc.name).catch(reportError) }, 'Définir comme VI principal')));
  }
}

// Fin de la fiche d'un accès : ses diagnostics, les autres accès à la même variable, son repère C++.
function accessList(root, doc, node, v, shown, accesses) {
  for (const d of (proj(doc.project).analysis?.diagnostics || []).filter((x) => x.vi === doc.name && x.node === node.id)) {
    put(root, h('p', { class: 'insp-diag ' + d.severity }, d.message));
  }

  // Les autres accès : une variable remplace un fil, encore faut-il retrouver ses deux bouts. Les
  // registres qui travaillent sur elle (0.20) en sont, portés par leur boucle.
  const registers = v ? doc.registersOn(v.id) : [];
  if (accesses.length + registers.length > 1) {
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
    })));
    put(root, pinList('Accès à cette variable', rows, (r) => (r.write ? '◂' : '▸'), null, (r) => view.focusNode(r.id)),
      h('p', { class: 'insp-hint' }, 'Sans fil entre eux, les blocs d\'un même cadre s\'exécutent de gauche à droite, puis de haut en bas : le numéro donne leur rang.'));
  }
  put(root, h('p', { class: 'insp-ref' }, `Repère dans le code C++ : [${node.id}]`));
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
    h('h2', { class: 'insp-title' }, v ? (v.name || 'Variable sans nom') : 'Variable introuvable'),
    h('p', { class: 'insp-kind' }, v ? (write ? 'Écriture dans une ' : 'Lecture d\'une ') + (v.const ? 'constante du projet' : SCOPE_NAME[v.scope]) : 'Cet accès ne désigne plus aucune variable'),
    h('p', { class: 'insp-text' }, write
      ? 'Ce qui arrive sur sa broche devient la valeur de la variable.'
      : v?.const ? 'Sa broche fournit la valeur de la constante.'
        : 'Sa broche fournit la valeur que la variable a au moment où ce bloc s\'exécute.'));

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
      h('p', { class: 'insp-hint' }, v.const
        ? 'Sa valeur est fixée dans le projet : un VI la lit, aucun ne la change.'
        : 'Commune à tous les VI du projet ; elle part de sa valeur initiale au lancement du programme.'),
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
      doc.change(() => {
        for (const n of doc.accesses(v.id)) n.props.var = other.id;
        for (const r of doc.registersOn(v.id)) r.tunnel.var = other.id;   // registres sur la variable (0.20)
      });
      toast(`${other.scope === 'global' ? 'La variable globale' : 'Une variable'} « ${other.name} » existait déjà : « ${v.name} » l'a rejointe (Ctrl+Z pour annuler).`, 'info', 6000);
      return;
    }
    change({ name });
  };
  const setScope = (scope) => {
    // Seules une entrée et une sortie se répètent : une variable qui devient autre chose perd la case.
    const repeat = scope === 'in' || scope === 'out' ? {} : { repeat: undefined, form: undefined };
    if (isInputScope(scope) && !isConcrete(v.type)) {
      // Une entrée a un type déclaré : celui que la variable avait jusque-là, si on le connaît.
      const type = isConcrete(shown) ? shown : 'f64';
      change({ scope, type, default: convertValue(v.default, type), ...repeat });
    } else {
      change({ scope, ...repeat });
    }
  };
  // Un type qui n'est plus entier perd sa base d'affichage.
  const setType = (type) => change({
    ...(isConcrete(type) ? { type, default: convertValue(v.default, type) } : { type }),
    ...(isIntegerType(type) ? {} : { base: undefined }),
  });

  put(root,
    h('div', { class: 'insp-sub' }, uses > 1 ? `Définition, commune à ses ${uses} accès` : 'Définition'),
    field('Nom', textInput('var-name', v.name, rename),
      'Deux variables de même nom n\'en font qu\'une : saisir le nom d\'une autre, c\'est la rejoindre.'),
    field('Portée', select('var-scope', v.scope, SCOPE_CHOICES, setScope),
      SCOPE_HINT[v.scope] + (uses > 1 ? ` Elle vaut pour ses ${uses} accès.` : '')),
    // Le VI écrit dans son entrée : l'appelant ne le verra pas. C'est souvent une sortie qui était voulue.
    write && v.scope === 'in' ? h('div', { class: 'insp-note' },
      h('p', {}, 'Ce que le VI écrit dans son entrée reste dans ce VI : l\'appelant ne le voit pas. Pour le lui rendre, faites-en une entrée et sortie.'),
      h('button', { class: 'btn', 'data-key': 'make-inout', onclick: () => setScope('inout') }, 'En faire une entrée et sortie')) : null,
    typeFields(v.type, isInputScope(v.scope) ? BASE_TYPES : [AUTO, ...BASE_TYPES], setType),
    !isConcrete(v.type) ? h('p', { class: 'insp-hint' }, isConcrete(shown) ? `Actuellement : ${typeLabel(shown)}.` : 'Pas encore connu : câblez une écriture.') : null,
    isConcrete(shown)
      ? field('Valeur initiale', valueField('var-default', shown, v.default ?? defaultValue(shown), (value) => change({ default: value }), schedule, null, v.base),
        [valueHint(shown), INITIAL_HINT[v.scope]].filter(Boolean).join(' '))
      : null,
    // Un entier déclaré comme tel s'affiche dans la base choisie : ici, et à la fin du programme.
    isIntegerType(v.type) ? intBaseField('var-base', v.base, (b) => change({ base: b || undefined })) : null,
    v.scope === 'in' || v.scope === 'out' ? repeatField(v, shown, change) : null,
    v.repeat && (v.scope === 'in' || v.scope === 'out') ? formField(doc, v, change) : null);

  accessList(root, doc, node, v, shown, accesses);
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
  return field('Appel', h('label', { class: 'insp-check' }, box, h('span', {}, out ? 'Sortie répétable' : 'Entrée répétable')), out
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
    if (input) return h('p', { class: 'insp-hint', 'data-key': 'var-form-input' }, `Elle suit la forme de l'entrée répétable « ${input.name} » : une sortie en face de chaque entrée.`);
  }
  const form = v.form || '';
  return field('Fonction C++', select('var-form', form, FORMS, (f) => change({ form: f || undefined })), FORM_HINT[v.scope][form]);
}

// Compteur du nombre d'entrées d'un bloc, ou des entrées répétées d'un appel : ses deux boutons.
function countField(range, node) {
  const step = (delta, label, title) => h('button', {
    type: 'button', class: 'btn count-step', title, 'aria-label': title, 'data-key': delta < 0 ? 'inputs-less' : 'inputs-more',
    disabled: (delta < 0 ? range.count <= range.min : range.count >= range.max) ? true : null,
    onclick: () => view.setInputCount(node.id, range.count + delta),
  }, label);
  return h('div', { class: 'insp-field' },
    h('span', { class: 'insp-label' }, range.label),
    h('div', { class: 'insp-count' },
      step(-1, '−', range.remove),
      h('span', { class: 'insp-count-value', 'data-key': 'inputs' }, String(range.count)),
      step(1, '+', range.add)),
    h('span', { class: 'insp-hint' }, `De ${range.min} à ${range.max}. Sur le diagramme : la poignée sous le bloc, ou son menu.`));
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
  } else if (node.type === 'comment') {
    title = 'Commentaire';
    kind = 'Sans effet sur le code généré';
    fields.push(field('Texte', textInput('text', node.props.text ?? '', (v) => set('text', v), true)));
  } else if (node.type === 'subvi') {
    title = node.props.vi || 'Sous-VI';
    kind = 'Appel d\'un VI du projet';
    description = g?.missing ? 'Ce VI n\'existe plus dans le projet.' : 'Chaque entrée du VI appelé est une broche à gauche, chaque sortie une broche à droite.';
    if (!g?.missing) {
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
      options.length > (current ? 0 : 1) ? null : 'Aucune macro n\'a de valeur : donnez-en une sur la page des macros du projet, ou dans les propriétés du VI.'));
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
      options.length > (current ? 0 : 1) ? null : 'Aucune macro-fonction : déclarez-en une sur la page des macros du projet, ou sur celle du VI.'));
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
          : `${fd.inputs.length} ${fd.inputs.length > 1 ? 'conversions' : 'conversion'}, chacune par une entrée.`));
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
        fields.push(field(`Propriété ${k + 1}`, select('prop-' + k, id, choices, (v) => view.setMemberItem(node.id, k, v)), about));
      });
      const range = itemRange(node, p.blocks);
      if (range) fields.push(countField(range, node));
    } else if (cls) {
      const methods = (cls.methods || []).map((m) => [m.id, m.name]);
      fields.push(field('Méthode', select('member-method', node.props.method || '', methods, (v) => view.setMemberMethod(node.id, v)), md.method?.description));
    }
  } else if (node.type === 'code') {
    title = 'Nœud de code C++';
    kind = 'Un bloc dont on écrit le corps en C++';
    description = 'Chaque broche est une variable du code : il lit ses entrées, il range ce qu\'il rend dans ses sorties. « return » termine le code du nœud, pas le VI. Une ligne « #include <…> » est remontée en tête du fichier.';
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
    fields.push(h('p', { class: 'insp-text' },
      'Pour faire entrer ou sortir une donnée, tirez un fil à travers le bord : le tunnel est créé au passage.'));
    if (isLoop(node)) {
      fields.push(
        h('p', { class: 'insp-text' },
          'Un tunnel indexé (évidé, entre crochets) parcourt un tableau : en entrée, un élément par itération ; en sortie, les valeurs de toutes les itérations. '
          + (node.type === 'for' ? 'N peut alors rester libre : la boucle s\'arrête au bout du plus court des tableaux.' : 'Passé la fin du tableau, il donne 0, faux ou une chaîne vide.')),
        h('p', { class: 'insp-text' },
          'Un registre à décalage reporte une valeur d\'une itération à la suivante : ce qui est câblé à droite ressort à gauche au tour suivant.'),
        h('div', { class: 'insp-actions' },
          h('button', { class: 'btn', onclick: () => view.addShiftRegister(node) }, 'Ajouter un registre à décalage')));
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
    for (const param of def.params || []) {
      const value = node.props[param.id] ?? param.default;
      fields.push(field(param.name, valueField(param.id, param.type, value, (v) => set(param.id, v), schedule, null, node.props.base), valueHint(param.type)));
      // Une constante entière : sa base d'affichage, sur le diagramme et dans le code généré.
      if (isIntegerType(param.type)) {
        fields.push(intBaseField('int-base', node.props.base, (b) => doc.change(() => {
          if (b) node.props.base = b;
          else delete node.props.base;
        })));
      }
    }
    // Bloc au nombre d'entrées réglable, ou à groupe répété : un compteur, avec ses deux boutons.
    const range = inputRange(def, node.props);
    if (range) fields.push(countField(range, node));
    if (def.library && def.library !== 'core') kind += ` (bibliothèque « ${def.library} »)`;
  } else {
    kind = 'Bloc inconnu';
    description = 'Ce type de bloc n\'existe pas dans les bibliothèques du projet.';
  }

  put(root, h('h2', { class: 'insp-title' }, title), kind ? h('p', { class: 'insp-kind' }, kind) : null,
    description ? h('p', { class: 'insp-text' }, description) : null, fields);

  const diags = (p.analysis?.diagnostics || []).filter((d) => d.vi === doc.name && d.node === node.id);
  for (const d of diags) put(root, h('p', { class: 'insp-diag ' + d.severity }, d.message));

  if (g && isStructure(node)) {
    const option = (pin) => indexingToggle(doc, node, pin);
    put(root, pinList('Bord gauche', g.inputs, '▸', option), pinList('Bord droit', g.outputs, '◂', option),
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
    put(root, h('p', { class: 'insp-ref' }, `Repère dans le code C++ : [${node.id}]`));
  }
}
