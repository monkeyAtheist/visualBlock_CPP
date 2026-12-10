// inspector.js — colonne de droite : propriétés du bloc sélectionné, ou du VI si rien n'est sélectionné.

import { h, put, scopeGlyph } from './util.js';
import { S, on, proj, activeDoc, activePage, projectInfo, openVi, openGlobals, setMain, reportError } from './store.js';
import {
  BASE_TYPES, typeLabel, typeClass, isConcrete, splitType, cppType, valueHint, convertValue, defaultValue, formatValue, isIntegerType,
} from './types.js';
import {
  STRUCT, isStructure, isLoop, isFlat, shownFrame, frameLabel, frameRuns, caseKind, caseValuesText, parseCaseValues,
  disableState, continuesWhileTrue, CASE_KINDS, DISABLE_STATES, passageSpan, FIXED, TRY_CATCH,
} from './structures.js';
import { field, textInput, select, valueField, intBaseField, typeFields, rebuild } from './fields.js';
import { toast } from './dialogs.js';
import { inputRange } from './blocks.js';
import { isInputScope } from './doc.js';
import { codePins } from './code.js';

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
    else put(root, h('div', { class: 'insp-empty' }, 'Les propriétés du bloc sélectionné s\'affichent ici.'));
    return;
  }
  const nodes = [...doc.sel.nodes].map((id) => doc.node(id)).filter(Boolean);
  if (nodes.length === 1 && doc.sel.wires.size === 0) renderNode(root, doc, nodes[0]);
  else if (nodes.length + doc.sel.wires.size > 0) renderSelection(root, doc, nodes.length, doc.sel.wires.size);
  else renderVi(root, doc);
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
    fields.push(field('État', select('state', state, DISABLE_STATES, (v) => view.setDisableState(node, v)),
      state === 'debug' ? `Le cadre Actif s'exécute quand « Débogage » est coché dans la barre d'outils, le cadre Inactif sinon. En ce moment : ${debug ? 'Actif' : 'Inactif'}.`
        : 'Le cadre écarté reste sur le diagramme, hachuré : il est vérifié, mais rien n\'en est généré.'));
    fields.push(field('Cadre affiché', select('shown', String(shown), frames.map(([k, name]) => [k, name + (frameRuns(node, Number(k), debug) ? '' : ' (écarté)')]),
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
    const first = doc.accesses(p.id)[0];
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
  const globals = (info?.globals || []).filter((g) => !doc.variable(g.id) && doc.accesses(g.id).length)
    .map((g) => ({ id: g.id, name: g.name, type: g.type, constant: !!g.const }));
  put(root,
    pinList('Variables globales utilisées', tip(globals), (g) => scopeGlyph(g.constant ? 'const' : 'global', 11), null, focusFirst),
    h('div', { class: 'insp-actions' },
      h('button', { class: 'btn', onclick: () => openGlobals(doc.project) }, 'Ouvrir les variables globales')));

  if (vi) {
    // Ce qui se copie cher passe par référence, sauf une entrée dans laquelle le VI écrit.
    // Une entrée et sortie : la variable de l'appelant, par référence.
    const byReference = (t) => (t.type === 'string' || splitType(t.type).rank > 0) && !t.written;
    const params = [
      ...inputs.map((t) => (t.inout ? `${cppType(t.type)}& ` : byReference(t) ? `const ${cppType(t.type)}& ` : cppType(t.type) + ' ') + t.ident),
      ...outputs.filter((t) => !t.inout).map((t) => cppType(t.type) + '& ' + t.ident),
    ];
    put(root,
      h('div', { class: 'insp-sub' }, 'Fonction C++ générée'),
      h('pre', { class: 'insp-code' }, `void ${vi.funcName}(${params.join(', ')})`));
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

  // Les autres accès : une variable remplace un fil, encore faut-il retrouver ses deux bouts.
  if (accesses.length > 1) {
    const sequence = proj(doc.project).analysis?.vis?.[doc.name]?.sequence || {};
    const rows = accesses.map((n) => {
      const at = doc.entry(n.id);
      const owner = at?.owner;
      // Dans une séquence, c'est le cadre qui dit quand l'accès a lieu.
      const where = !owner ? 'sur la feuille' : owner.type === 'sequence' ? `cadre ${at.frame + 1}` : (IN_STRUCT[owner.type] || 'structure');
      return {
        id: n.id, type: shown, name: (n.props.access === 'write' ? 'Écriture' : 'Lecture') + (n.id === node.id ? ' (ce bloc)' : ''),
        note: where + (sequence[n.id] ? `, n° ${sequence[n.id]}` : ''), write: n.props.access === 'write',
        tip: 'Montrer cet accès sur le diagramme',
      };
    });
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
      });
      toast(`${other.scope === 'global' ? 'La variable globale' : 'Une variable'} « ${other.name} » existait déjà : « ${v.name} » l'a rejointe (Ctrl+Z pour annuler).`, 'info', 6000);
      return;
    }
    change({ name });
  };
  const setScope = (scope) => {
    if (isInputScope(scope) && !isConcrete(v.type)) {
      // Une entrée a un type déclaré : celui que la variable avait jusque-là, si on le connaît.
      const type = isConcrete(shown) ? shown : 'f64';
      change({ scope, type, default: convertValue(v.default, type) });
    } else {
      change({ scope });
    }
  };
  // Un type qui n'est plus entier perd sa base d'affichage.
  const setType = (type) => change({
    ...(isConcrete(type) ? { type, default: convertValue(v.default, type) } : { type }),
    ...(isIntegerType(type) ? {} : { base: undefined }),
  });

  put(root,
    h('div', { class: 'insp-sub' }, accesses.length > 1 ? `Définition, commune à ses ${accesses.length} accès` : 'Définition'),
    field('Nom', textInput('var-name', v.name, rename),
      'Deux variables de même nom n\'en font qu\'une : saisir le nom d\'une autre, c\'est la rejoindre.'),
    field('Portée', select('var-scope', v.scope, SCOPE_CHOICES, setScope),
      SCOPE_HINT[v.scope] + (accesses.length > 1 ? ` Elle vaut pour ses ${accesses.length} accès.` : '')),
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
    isIntegerType(v.type) ? intBaseField('var-base', v.base, (b) => change({ base: b || undefined })) : null);

  accessList(root, doc, node, v, shown, accesses);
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

  if (node.type === 'comment') {
    title = 'Commentaire';
    kind = 'Sans effet sur le code généré';
    fields.push(field('Texte', textInput('text', node.props.text ?? '', (v) => set('text', v), true)));
  } else if (node.type === 'subvi') {
    title = node.props.vi || 'Sous-VI';
    kind = 'Appel d\'un VI du projet';
    description = g?.missing ? 'Ce VI n\'existe plus dans le projet.' : 'Chaque entrée du VI appelé est une broche à gauche, chaque sortie une broche à droite.';
    if (!g?.missing) {
      fields.push(h('div', { class: 'insp-actions' },
        h('button', { class: 'btn', onclick: () => openVi(doc.project, node.props.vi).catch(reportError) }, 'Ouvrir ce VI')));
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
    if (range) {
      const step = (delta, label, title) => h('button', {
        type: 'button', class: 'btn count-step', title, 'aria-label': title, 'data-key': delta < 0 ? 'inputs-less' : 'inputs-more',
        disabled: (delta < 0 ? range.count <= range.min : range.count >= range.max) ? true : null,
        onclick: () => view.setInputCount(node.id, range.count + delta),
      }, label);
      fields.push(h('div', { class: 'insp-field' },
        h('span', { class: 'insp-label' }, range.label),
        h('div', { class: 'insp-count' },
          step(-1, '−', range.remove),
          h('span', { class: 'insp-count-value', 'data-key': 'inputs' }, String(range.count)),
          step(1, '+', range.add)),
        h('span', { class: 'insp-hint' }, `De ${range.min} à ${range.max}. Sur le diagramme : la poignée sous le bloc, ou son menu.`)));
    }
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
