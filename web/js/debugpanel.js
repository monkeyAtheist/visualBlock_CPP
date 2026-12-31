// debugpanel.js — les commandes du débogage : les boutons de la barre d'outils pendant qu'un programme se débogue, l'onglet
// « Débogage » du panneau du bas (les sondes, les appels en cours, les points d'arrêt), les raccourcis et les entrées du menu
// « Exécution ». L'état est dans debug.js, ce que la feuille en montre dans debugsheet.js.

import { h } from './util.js';
import { heldIn } from './held.js';
import { S, on, activeDoc, activeProject, shownProject, isTextProject, targetOf } from './store.js';
import { typeLabel } from './types.js';
import { icon } from './icons.js';
import { barButton } from './bar.js';
import { addDockTab, openDockTab } from './dock.js';
import { helpButton } from './help.js';
import {
  marksOf, muteBreak, dropBreak, dropProbe, clearBreaks, clearProbes, debugged, paused, underway, chooseCall, showPlace, command, canStep, startPaused, staleNote, markThere,
  breakAt, probeAt, wireKey,
} from './debug.js';
import { breakSelection, probeSelection, probeGot, wireType, wireName, fieldsIn, valueBox, passes, blockTitle } from './debugsheet.js';
import { valueLine, valueSize, hasParts } from './debugvalue.js';

let view = null;
let pane = null;              // l'onglet du panneau du bas
let dot = null;               // sur son nom, tant que le programme attend
let greeted = null;           // l'exécution dont le premier arrêt a déjà montré l'onglet
const opened = new Set();     // les sondes dépliées

export function initDebugPanel(diagramView) {
  view = diagramView;
  pane = addDockTab('debug', 'Débogage', (tools) => {
    tools.append(helpButton('debogage', 'Débogage'));
    renderDebug();
  }, (project) => !isTextProject(project) || !!debugged());   // un projet sans diagramme n'a rien à y montrer
  dot = h('span', { id: 'dbg-dot', title: 'Le programme attend', hidden: true });
  document.querySelector('.dock-tabs [data-tab="debug"]').append(dot);
  buildTools();
  on('debug', () => {
    updateTools();
    renderDebug();
    // Le premier arrêt d'une exécution montre l'onglet ; ensuite, on le garde ou non.
    if (!paused()) return;
    if (greeted !== S.job) openDockTab('debug');
    greeted = S.job;
  });
  on('job', () => {
    updateTools();
    renderDebug();
  });
  on('active', () => queueMicrotask(renderDebug));   // une fois la feuille passée à l'autre VI
  updateTools();
}

// --- La barre d'outils ----------------------------------------------------------------------------

const button = (what, name, hint) => barButton('dbg-' + what, name, { id: 'dbg-' + what, icon: 'dbg-' + what, hint, onclick: () => command(what) });
const pause = button('pause', 'Mettre en pause', 'F8');
const resume = button('continue', 'Continuer', 'F8');
const steps = [button('over', 'Bloc suivant', 'F10'), button('into', 'Entrer dans le bloc', 'F11'), button('out', 'Sortir de la structure ou du VI', 'Maj+F11')];

function buildTools() {
  document.getElementById('dbg-tools').append(pause, resume, ...steps);
}

// Il attend, ou il le fera au prochain bloc : on peut le laisser repartir.
const halting = () => ['pausing', 'paused'].includes(debugged()?.state);
const toggleHalt = () => command(halting() ? 'continue' : 'pause');

function updateTools() {
  const run = debugged();
  const shown = !!run && run.state !== 'done';
  document.getElementById('dbg-tools').hidden = !shown;
  document.getElementById('toolbar').classList.toggle('debugging', shown);   // la place des boutons, dans une fenêtre étroite
  pause.hidden = halting();
  resume.hidden = !halting();
  pause.disabled = !underway();
  for (const b of steps) b.disabled = !paused();
}

// Ce que dit la barre d'état d'un programme débogué ; vide quand elle n'a rien de plus à dire.
export function debugStatus() {
  const run = debugged();
  if (!run || !S.job.running) return '';
  if (run.state === 'pausing') return 'Arrêt au prochain bloc…';
  return run.state === 'paused' ? 'En pause' + (WHY[run.why] ? ' : ' + WHY[run.why] : '') : '';
}

const WHY = { break: 'point d\'arrêt', step: 'pas à pas', pause: '' };

// --- Le clavier, le menu --------------------------------------------------------------------------

// F5, F8, F10, F11, Maj+F11 : d'où que l'on soit. F9 : ce qui est choisi sur la feuille. Rend vrai si la touche a servi.
export function debugKey(e, editing) {
  if (e.ctrlKey || e.metaKey || e.altKey) return false;
  if (e.key === 'F5') {
    if (!paused()) return false;
    command('continue');
    return true;
  }
  if (e.key === 'F8') {
    toggleHalt();
    return true;
  }
  if (e.key === 'F10' || e.key === 'F11') {
    if (paused()) command(e.key === 'F10' ? 'over' : e.shiftKey ? 'out' : 'into');
    else if (!e.shiftKey) startPaused();
    return true;
  }
  if (e.key !== 'F9' || editing) return false;
  const doc = activeDoc();
  if (doc && !doc.face) breakSelection(doc);
  return true;
}

export function debugMenu() {
  const doc = activeDoc();
  const sheet = doc && !doc.face ? doc : null;
  const chosen = sheet ? sheet.sel.nodes.size + sheet.sel.wires.size : 0;
  const project = shownProject() || activeProject();
  const { breaks, probes } = marksOf(project);
  const idle = canStep();
  const [wire] = sheet?.sel.wires || [];
  const mark = wire ? { vi: sheet.name, wire: wireKey(sheet, wire) } : null;
  const [node] = sheet?.sel.nodes || [];
  const stop = node ? { vi: sheet.name, node } : mark;
  return [
    { key: 'm-pause', label: halting() ? 'Continuer' : 'Mettre en pause', hint: 'F8', disabled: !underway(), action: toggleHalt },
    { key: 'm-over', label: 'Bloc suivant', hint: 'F10', disabled: !paused() && !idle, action: () => (paused() ? command('over') : startPaused()) },
    { key: 'm-into', label: 'Entrer dans le bloc', hint: 'F11', disabled: !paused() && !idle, action: () => (paused() ? command('into') : startPaused()) },
    { key: 'm-out', label: 'Sortir de la structure ou du VI', hint: 'Maj+F11', disabled: !paused(), action: () => command('out') },
    '-',
    { key: 'm-break', label: 'Point d\'arrêt', hint: 'F9', checked: !!stop && !!breakAt(sheet.project, stop), disabled: !chosen, action: () => breakSelection(sheet) },
    { key: 'm-probe', label: 'Sonde', checked: !!mark && !!probeAt(sheet.project, mark), disabled: !mark, action: () => probeSelection(sheet) },
    { key: 'm-clear-breaks', label: 'Retirer tous les points d\'arrêt', disabled: !breaks.length, action: () => clearBreaks(project) },
    { key: 'm-clear-probes', label: 'Retirer toutes les sondes', disabled: !probes.length, action: () => clearProbes(project) },
  ];
}

// --- L'onglet « Débogage » --------------------------------------------------------------------------

let drawn = '';     // ce que l'onglet montre : il n'est refait que si cela change

function renderDebug() {
  const run = debugged();
  // Le projet que l'on débogue, tant qu'il tourne ; sinon celui que l'on regarde.
  const project = underway() ? run.project : shownProject() || activeProject();
  dot.hidden = !paused();
  if (pane.hidden) return;
  const { breaks, probes } = marksOf(project);
  const mine = run && run.project === project ? run : null;
  const sign = JSON.stringify([project, activeDoc()?.name, view.doc?.name, breaks, probes, probes.map((p) => probeGot(project, p)), mine && [mine.state, mine.why, mine.threads, mine.at, doing(mine)], [...opened]]);
  if (sign === drawn || heldIn(pane, renderDebug)) return;
  drawn = sign;
  pane.replaceChildren(probesPart(project, probes), callsPart(mine), breaksPart(project, breaks));
}

function part(title, count, tools, body) {
  return h('section', { class: 'dbg-part-of' },
    h('header', {}, h('h3', {}, title), count ? h('span', { class: 'dbg-count' }, String(count)) : null, h('span', { class: 'dbg-fill' }), ...tools),
    h('div', { class: 'dbg-list' }, ...body));
}

const removeAll = (list, title, action) => (list.length ? [h('button', { class: 'dbg-ic', title, 'aria-label': title, onclick: action }, icon('trash', 14))] : []);
const cross = (title, action) => h('button', {
  class: 'dbg-ic', title, 'aria-label': title,
  onclick: (e) => {
    e.stopPropagation();
    action();
  },
}, icon('close', 12));

// « Capteur : mesurer », pour un membre d'une classe.
const viName = (vi) => vi.replace(':', ' : ');

// Le titre d'un bloc : celui que porte le diagramme s'il est affiché, sinon celui qu'on y a lu la dernière fois.
const titles = new Map();
function titleOf(project, vi, id) {
  const key = [project, vi, id].join('\n');
  const doc = view.doc;
  if (doc?.project === project && doc.name === vi && doc.node(id)) titles.set(key, blockTitle(doc, id));
  return titles.get(key) || '';
}

// Le nom d'un repère : le même, ou celui du jour où il a été posé.
function markName(project, mark) {
  const doc = view.doc;
  if (mark.node) return titleOf(project, mark.vi, mark.node) || mark.label || 'bloc';
  if (doc?.project !== project || doc.name !== mark.vi || !markThere(doc, mark)) return mark.label || 'fil';
  const e = [...doc.index().wires.values()].find((w) => wireKey(doc, w.wire.id) === mark.wire);
  return wireName(e.wire.id);
}

function probesPart(project, probes) {
  const here = activeDoc()?.name;
  const rows = probes.map((p, k) => {
    const key = p.vi + '\n' + p.wire;
    const doc = view.doc?.project === project && view.doc.name === p.vi ? view.doc : null;
    const type = doc ? wireType(doc, p.wire) : 'any';
    const got = probeGot(project, p);
    const there = got?.n && 'v' in got;
    const fieldsOf = fieldsIn(project);
    const open = there && opened.has(key) && hasParts(type, got.v);
    const name = markName(project, p);
    const toggle = () => {
      if (opened.has(key)) opened.delete(key);
      else opened.add(key);
      renderDebug();
    };
    return h('div', { class: 'dbg-row probe' + (doc && there && staleNote(doc, p.wire, got) ? ' stale' : ''), 'data-wire': p.wire },
      h('span', { class: 'dbg-rank' }, String(k + 1)),
      h('button', { class: 'dbg-go', title: `${name}${type === 'any' ? '' : ' : ' + typeLabel(type)} — le montrer sur son diagramme`, onclick: () => showPlace(p.vi, { wire: p.wire, select: true }, project) },
        h('b', {}, name), p.vi === here ? null : h('small', {}, viName(p.vi))),
      there ? h(hasParts(type, got.v) ? 'button' : 'span', {
        class: 'dbg-got', title: [valueSize(type, got.v), passes(got.n)].filter(Boolean).join(' · '),
        'aria-expanded': hasParts(type, got.v) ? String(!!open) : null, onclick: hasParts(type, got.v) ? toggle : null,
      }, valueLine(type, got.v, { fieldsOf, max: 120 })) : h('span', { class: 'dbg-got none' }, '—'),
      cross('Retirer la sonde', () => dropProbe(project, p)),
      open ? valueBox(type, got.v, { fieldsOf, limit: 1000, max: 200 }) : null);
  });
  return part('Sondes', probes.length, removeAll(probes, 'Retirer toutes les sondes', () => clearProbes(project)),
    rows.length ? rows : [h('p', { class: 'dbg-none' }, 'Clic droit sur un fil : « Poser une sonde ».')]);
}

// Ce qu'un fil d'exécution déroule : « Principal », « Tour i = 3 » d'une boucle parallèle, « Tâche Acquisition », ou « Tâche »,
// sans nom ; un numéro départage celles qui n'en ont pas.
function threadName(threads, t) {
  if (t === threads[0]) return 'Principal';
  if (t.from?.i?.n) return `Tour i = ${t.from.i.v}`;
  if (t.from?.name) return `Tâche ${t.from.name}`;
  const unnamed = threads.slice(1).filter((one) => !one.from?.i?.n && !one.from?.name);
  return unnamed.length > 1 ? `Tâche ${unnamed.indexOf(t) + 1}` : 'Tâche';
}

// Ce que fait un programme qui n'attend pas ; vide : il a fini, ou il attend. Le programme cible d'une bibliothèque peut tourner
// longtemps avant d'en appeler un VI, et de se laisser déboguer.
function doing(run) {
  if (!run || run.state === 'done' || run.state === 'paused') return '';
  if (run.state !== 'starting') return run.state === 'pausing' ? 'Arrêt au prochain bloc…' : 'Le programme tourne.';
  if (S.job.phase !== 'run') return 'Compilation…';
  const target = S.job.face ? '' : targetOf(run.project);
  return target ? `« ${target.split(/[\\/]/).pop()} » n'a encore appelé aucun VI.` : 'Le programme démarre…';
}

function callsPart(run) {
  const body = [];
  const said = doing(run);
  if (run?.state === 'paused') {
    const several = run.threads.length > 1;
    run.threads.forEach((t) => {
      if (several) body.push(h('div', { class: 'dbg-thread' }, threadName(run.threads, t), t.stopped ? '' : h('small', {}, 'dans un bloc')));
      for (let level = t.calls.length - 1; level >= 0; level--) {
        const call = t.calls[level];
        const chosen = run.at?.thread === t.id && run.at.level === level;
        body.push(h('button', {
          class: 'dbg-row call' + (chosen ? ' chosen' : ''), 'aria-current': chosen ? 'true' : null, title: 'Montrer cet appel sur son diagramme', onclick: () => chooseCall(t.id, level),
        }, h('b', {}, viName(call.vi)), h('small', {}, titleOf(run.project, call.vi, call.node))));
      }
    });
  } else if (said) {
    body.push(h('p', { class: 'dbg-none' }, said));
  } else {
    body.push(h('p', { class: 'dbg-none' }, 'F10 : exécuter bloc par bloc.'));
  }
  return part('Appels', 0, run?.state === 'paused' ? [h('span', { class: 'dbg-why' }, { break: 'point d\'arrêt', step: 'pas à pas' }[run.why] || 'en pause')] : [], body);
}

function breaksPart(project, breaks) {
  const here = activeDoc()?.name;
  const rows = breaks.map((b) => {
    const name = markName(project, b);
    return h('div', { class: 'dbg-row break' + (b.off ? ' off' : '') },
      h('input', {
        type: 'checkbox', checked: b.off ? null : true, title: b.off ? 'Réactiver ce point d\'arrêt' : 'Le garder sans s\'y arrêter', 'aria-label': `S'arrêter sur ${name}`,
        onchange: (e) => muteBreak(project, b, !e.target.checked),
      }),
      h('button', { class: 'dbg-go', title: `${name} — le montrer sur son diagramme`, onclick: () => showPlace(b.vi, { node: b.node, wire: b.wire, select: true }, project) },
        h('b', {}, (b.wire ? 'fil ' : '') + name), b.vi === here ? null : h('small', {}, viName(b.vi))),
      cross('Retirer ce point d\'arrêt', () => dropBreak(project, b)));
  });
  return part('Points d\'arrêt', breaks.length, removeAll(breaks, 'Retirer tous les points d\'arrêt', () => clearBreaks(project)),
    rows.length ? rows : [h('p', { class: 'dbg-none' }, 'F9 sur un bloc ou un fil choisi.')]);
}
