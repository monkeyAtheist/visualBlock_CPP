// debug.js — déboguer un programme sur ses diagrammes : les points d'arrêt et les sondes de chaque projet, ce que dit le
// programme en cours, et ce qu'on lui demande. Rien ne se dessine ici : la feuille est l'affaire de debugsheet.js, l'onglet
// « Débogage » et la barre d'outils celle de debugpanel.js. Tous écoutent l'événement « debug ». Voir docs/debogage.md.
//
// Un fil se nomme par la broche d'où il part : « n4.out », ou « n5:i » pour une borne d'une structure, vue de dedans. Les fils
// qui partent d'une même broche portent la même valeur : ils partagent leur point d'arrêt et leur sonde.

import { api } from './api.js';
import { toast } from './dialogs.js';
import { S, on, emit, isDoc, build, openVi, showFace, saveSettings, activeProject, projectInfo, isTextProject, reportError } from './store.js';
import { isParallel } from './structures.js';

// --- Les points d'arrêt et les sondes ------------------------------------------------------------

// projet -> { breaks, probes }. Un repère : { vi, node } ou { vi, wire } ; « label », le nom de ce bloc ou de ce fil le jour où
// il a été posé ; « off », pour un point d'arrêt muet.
const marks = new Map();
const reading = new Map();   // projet -> la lecture en cours
const NONE = { breaks: [], probes: [] };

const same = (a, b) => a.vi === b.vi && a.node === b.node && a.wire === b.wire;

// Lit ceux d'un projet, une fois à la fois. Changés ici pendant la lecture, ceux d'ici l'emportent.
function readMarks(project) {
  if (!reading.has(project)) {
    const before = marks.get(project);
    reading.set(project, api.debugMarks(project).then((found) => {
      if (marks.get(project) === before) marks.set(project, found);
      emit('debug');
    }).finally(() => reading.delete(project)));
  }
  return reading.get(project);
}

// Ceux d'un projet. Pas encore lus : aucun, et « debug » dira qu'ils sont là. Un projet qui vient de disparaître, dont un
// onglet se dessine encore, n'en a pas.
export function marksOf(project) {
  if (!marks.has(project) && projectInfo(project)) readMarks(project).catch(() => marks.set(project, NONE));
  return marks.get(project) || NONE;
}

// Change ceux d'un projet, et le dit au serveur, qui les garde et les donne au programme en cours.
const sending = new Map();   // projet -> l'envoi en cours
function setMarks(project, next) {
  marks.set(project, next);
  emit('debug');
  if (!sending.has(project)) sending.set(project, send(project));
}

// Un envoi à la fois, et chacun porte tout : un dernier, s'ils ont changé pendant le précédent.
async function send(project) {
  let sent = null;
  while (marks.has(project) && marks.get(project) !== sent) {
    sent = marks.get(project);
    await api.saveDebugMarks(project, sent).catch(reportError);
  }
  sending.delete(project);
}

// Un programme part avec ceux que l'on vient de poser : F9, puis F5 aussitôt.
on('before-run', ({ project, waits }) => waits.push(sending.get(project)));

async function known(project) {
  if (!marks.has(project)) await readMarks(project);
  return marks.get(project);
}

export const breakAt = (project, mark) => marksOf(project).breaks.find((b) => same(b, mark)) || null;
// Le numéro d'une sonde, à partir de 1 ; 0 si le fil n'en a pas.
export const probeAt = (project, mark) => marksOf(project).probes.findIndex((p) => same(p, mark)) + 1;

// Pose ou retire des points d'arrêt : si tous y sont, les retire ; sinon, pose ceux qui manquent, et réveille les muets.
export async function toggleBreaks(project, list) {
  if (!list.length) return;
  const now = await known(project).catch(reportError);
  if (!now) return;
  const there = (mark) => now.breaks.find((b) => same(b, mark));
  if (list.every((mark) => there(mark) && !there(mark).off)) {
    setMarks(project, { ...now, breaks: now.breaks.filter((b) => !list.some((mark) => same(b, mark))) });
    return;
  }
  const kept = now.breaks.map((b) => (list.some((mark) => same(b, mark)) ? { ...b, off: undefined } : b));
  setMarks(project, { ...now, breaks: [...kept, ...list.filter((mark) => !there(mark))] });
  await needDebug('le programme s\'arrêtera là');
}

export async function toggleProbe(project, mark) {
  const now = await known(project).catch(reportError);
  if (!now) return;
  if (now.probes.some((p) => same(p, mark))) {
    setMarks(project, { ...now, probes: now.probes.filter((p) => !same(p, mark)) });
    return;
  }
  setMarks(project, { ...now, probes: [...now.probes, mark] });
  await needDebug('la sonde montrera la valeur du fil');
}

// Un point d'arrêt muet reste à sa place sans arrêter le programme.
export function muteBreak(project, mark, off) {
  const now = marksOf(project);
  setMarks(project, { ...now, breaks: now.breaks.map((b) => (same(b, mark) ? { ...b, off: off || undefined } : b)) });
}

// Retire un point d'arrêt, actif ou muet ; une sonde ; tous.
export function dropBreak(project, mark) {
  const now = marksOf(project);
  setMarks(project, { ...now, breaks: now.breaks.filter((b) => !same(b, mark)) });
}
export function dropProbe(project, mark) {
  const now = marksOf(project);
  setMarks(project, { ...now, probes: now.probes.filter((p) => !same(p, mark)) });
}
export const clearBreaks = (project) => setMarks(project, { ...marksOf(project), breaks: [] });
export const clearProbes = (project) => setMarks(project, { ...marksOf(project), probes: [] });

// Un point d'arrêt, une sonde ne valent que pour un programme compilé avec « Débogage » : la case se coche, et c'est dit.
async function needDebug(what) {
  const running = S.job.running && S.job.run && !run;
  if (!S.info?.settings?.debug) {
    await saveSettings({ debug: true }).catch(reportError);
    toast(`« Débogage » est activé : ${what} dès la prochaine exécution.`);
  } else if (running) {
    toast(`Le programme en cours a été compilé sans « Débogage » : ${what} à la prochaine exécution.`);
  }
}

// Le nom d'un fil du VI, et les fils qui portent ce nom.
export function wireKey(doc, id) {
  const e = doc.wireEntry(id);
  if (!e) return null;
  const [node, pin] = e.wire.from;
  return e.owner?.id === node ? `${node}:${pin}` : `${node}.${pin}`;
}
export function wiresNamed(doc, key) {
  const m = /^(.+?)([.:])(.*)$/.exec(key);
  if (!m) return [];
  const [, node, sort, pin] = m;
  return [...doc.index().wires.values()].filter((e) => e.wire.from[0] === node && e.wire.from[1] === pin && (e.owner?.id === node) === (sort === ':'));
}

// Ce qui porte un repère est-il encore dans le VI ?
export const markThere = (doc, mark) => (mark.node ? !!doc.node(mark.node) : wiresNamed(doc, mark.wire).length > 0);

// Un VI enregistré sans un bloc ou un fil qui portait un repère : le repère part avec lui. Jusque-là, annuler le rend.
on('doc-saved', (doc) => {
  const now = doc && isDoc(doc) ? marks.get(doc.project) : null;
  if (!now) return;
  const stays = (mark) => mark.vi !== doc.name || markThere(doc, mark);
  if (now.breaks.every(stays) && now.probes.every(stays)) return;
  setMarks(doc.project, { breaks: now.breaks.filter(stays), probes: now.probes.filter(stays) });
});

// Un VI renommé, un projet importé de nouveau, un autre workspace : les repères se relisent. Un projet disparu n'en a plus.
on('state', () => {
  for (const project of [...marks.keys()]) {
    if (!projectInfo(project)) marks.delete(project);
    else if (!sending.has(project)) readMarks(project).catch(() => {});
  }
  emit('debug');
});

// --- Le programme ----------------------------------------------------------------------------------

// Celui que l'on débogue, ou que l'on vient de déboguer ; null : aucun.
//   project   son projet
//   state     'starting' (il se compile, ou n'a pas encore commencé un VI), 'running', 'pausing', 'paused', 'done'
//   why       pourquoi il attend : 'break', 'pause', 'step'
//   threads   [{ id, stopped, from, calls: [{ vi, node, wire, turns }] }], quand il attend ; from : { vi, node, i, name }, la
//             structure qui l'a lancé : le « i » de son tour quand c'est une boucle, le nom d'une tâche qui en a un
//   at        { thread, level } : l'appel que l'éditeur montre, dans l'un d'eux
//   probes    [{ vi, wire, got }] ; error, { vi, node } : le bloc d'où part une erreur que rien n'a rattrapée
//   vis       quand il a fini : { vi: { fil: got } }, les dernières valeurs de ses fils
let run = null;
let watched = null;         // la tâche dont on suit le programme
let leaving = 0;            // il vient de repartir : on montre encore où il était, le temps d'un pas

export const debugged = () => run;
export const paused = () => run?.state === 'paused';
// Il tourne ou il attend : ce qu'on lui demande a un sens.
export const underway = () => !!run && ['running', 'pausing', 'paused'].includes(run.state);
// Il part ou il tourne : une valeur qu'on vient de lire peut déjà être une autre.
export const moving = () => !!run && !['paused', 'done'].includes(run.state);

on('job', () => {
  if (!S.job.running || !S.job.run || S.job === watched) return;
  watched = S.job;
  follow(S.job);
});

async function follow(job) {
  run = { project: job.project, state: 'starting', why: '', threads: [], at: null, probes: [], error: null, vis: null };
  emit('debug');
  let seen = '';
  while (S.job === job) {
    let st;
    try {
      st = await api.debugState(seen);
    } catch {
      st = { none: true };    // l'outil ne répond plus : la page le dit ailleurs
    }
    if (S.job !== job) return;
    if (st.none) {            // compilé sans « Débogage »
      run = null;
      emit('debug');
      return;
    }
    if (st.waiting) continue;
    seen = st.seen || seen;
    take(st);
    if (st.over) return;
  }
}

const threadOf = (r, id) => r?.threads.find((t) => t.id === id);
// Où il s'est arrêté, en un texte : deux arrêts au même endroit d'une boucle ne sont pas le même arrêt. Un autre fil
// d'exécution qui finit son bloc, puis attend à son tour, n'en fait pas un nouveau.
const placeOf = (r) => (r?.state === 'paused' ? JSON.stringify([r.thread, threadOf(r, r.thread)?.calls]) : '');

function take(st) {
  const before = run;
  clearTimeout(leaving);
  const next = {
    project: before.project, state: st.state, why: st.why || '', thread: st.thread ?? null, threads: st.threads || [], at: null,
    probes: st.probes || [], error: st.error || null, vis: st.vis || null,
  };
  if (st.over && !st.vis) {   // rien ne s'est exécuté (la compilation a échoué), ou le programme n'a rien laissé
    run = null;
    emit('debug');
    return;
  }
  if (next.state === 'paused') {
    const known = placeOf(before) === placeOf(next);
    const thread = threadOf(next, next.thread) || next.threads.find((t) => t.stopped);
    const kept = known && before.at && threadOf(next, before.at.thread)?.calls[before.at.level];
    next.at = kept ? before.at : thread ? { thread: thread.id, level: thread.calls.length - 1 } : null;
    run = next;
    emit('debug');
    if (kept) readProbes();
    if (!known) showCall();
    return;
  }
  // Un pas dure souvent moins d'un clin d'œil : ce qu'on montre ne s'éteint que si le programme n'est pas déjà arrêté plus loin.
  if (before.state === 'paused' && next.state !== 'done') {
    run = { ...before, state: next.state, probes: next.probes };
    leaving = setTimeout(() => {
      run = { ...run, threads: next.threads, at: null };
      emit('debug');
    }, 150);
    emit('debug', 'leaving');
    return;
  }
  run = next;
  emit('debug');
  if (run.error && run.state === 'done') showPlace(run.error.vi, run.error);
}

// L'appel montré : celui qu'on a choisi dans la pile, ou le plus profond du fil d'exécution arrêté.
export function shownCall() {
  return (run?.at && threadOf(run, run.at.thread)?.calls[run.at.level]) || null;
}

// Celui de ce VI : l'appel montré si c'est le sien, sinon le plus profond des siens dans le même fil d'exécution.
export function callOf(project, vi) {
  if (!run?.at || run.project !== project) return null;
  const thread = threadOf(run, run.at.thread);
  if (!thread) return null;
  const shown = thread.calls[run.at.level];
  const level = shown?.vi === vi ? run.at.level : thread.calls.map((c) => c.vi).lastIndexOf(vi);
  return level < 0 ? null : { thread: thread.id, level, call: thread.calls[level], top: level === thread.calls.length - 1 };
}

export function chooseCall(thread, level) {
  if (!threadOf(run, thread)) return;
  run = { ...run, at: { thread, level } };
  emit('debug');
  readProbes();
  showCall();
}

// L'état donne les sondes vues du fil d'exécution arrêté ; on les montre vues de l'appel choisi, comme la valeur au survol.
async function readProbes() {
  const { at, project, probes } = run;
  const seen = await Promise.all(probes.map((p) => valueOf(project, p.vi, p.wire).catch(() => null)));
  if (run?.at !== at || run.probes !== probes) return;
  run = { ...run, probes: probes.map((p, k) => ({ ...p, got: seen[k] || p.got })) };
  emit('debug');
}

function showCall() {
  const call = shownCall();
  if (call) showPlace(call.vi, call);
}

// Ouvre un VI du programme sur son diagramme, là où est ce bloc ou ce fil ; « select » : et le choisit.
export async function showPlace(vi, { node = '', wire = '', select = false } = {}, project = run?.project) {
  try {
    await openVi(project, vi);
    const doc = S.tabs.find((d) => isDoc(d) && d.project === project && d.name === vi);
    if (!doc) return;
    if (doc.face) showFace(doc, false);
    emit('debug-place', { doc, node, wire, select });
  } catch (err) {
    reportError(err);
  }
}

// continue, pause, into (entrer), over (bloc suivant), out (sortir).
export async function command(what) {
  if (!underway()) return;
  try {
    const res = await api.debugDo(what, what === 'pause' ? undefined : run.at?.thread);
    if (!res.ok && !res.idle) toast(res.error, 'error');
  } catch (err) {
    reportError(err);
  }
}

// Peut-on lancer le projet actif bloc par bloc ? Un projet sans diagramme n'a pas de blocs.
export const canStep = () => !S.job.running && !!activeProject() && !isTextProject(activeProject());

// Lance le programme du projet actif, qui s'arrête à son premier bloc.
export async function startPaused() {
  if (!canStep()) return;
  const project = activeProject();
  if (!S.info?.settings?.debug) await saveSettings({ debug: true }).catch(reportError);
  await build(true, false, project, true);
}

// --- Les valeurs -----------------------------------------------------------------------------------

// Ce qui est passé dans un fil : { n, turn, v } — combien de fois, à quel tour, la dernière valeur. n vaut 0 : rien encore.
// null : rien à en dire (aucun programme débogué, ou il a été compilé avant ce fil).
export async function valueOf(project, vi, wire) {
  if (!run || run.project !== project || run.state === 'starting') return null;
  if (run.vis) return run.vis[vi]?.[wire] || (run.vis[vi] ? null : { n: 0 });
  const at = callOf(project, vi);
  const res = await api.debugValue({ vi, wire, ...(at ? { thread: at.thread, level: at.level } : {}) });
  return res.ok ? res.got : null;
}

// Ce qui se dit d'une valeur d'avant : le programme attend dans un tour d'une boucle, une tâche ou un appel où ce fil n'a encore
// rien reçu. Vide : elle est d'ici.
export function staleNote(doc, wire, got) {
  const at = callOf(doc.project, doc.name);
  if (!at?.call.turns || !got?.n) return '';
  // Le tour en cours, dans la plus intérieure des boucles ou des tâches qui entourent le fil et où l'appel se trouve.
  let scope = wiresNamed(doc, wire)[0]?.owner;
  while (scope && !(scope.id in at.call.turns)) scope = doc.entry(scope.id)?.owner;
  if (got.turn >= at.call.turns[scope?.id || '']) return '';
  if (got.turn < at.call.turns['']) return 'valeur d\'un appel précédent';
  return isParallel(scope) ? 'valeur d\'un autre tour' : 'valeur d\'un tour précédent';
}
