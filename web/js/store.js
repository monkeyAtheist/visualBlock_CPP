// store.js — état de l'éditeur et actions (ouvrir, enregistrer, vérifier, compiler…).
// Les modules d'interface s'abonnent aux événements émis ici ; ils ne se connaissent pas entre eux.

import { api } from './api.js';
import { clone, splitArgs } from './util.js';
import { toast, askConfirm } from './dialogs.js';
import { on, emit } from './events.js';
import { Doc, setGlobalsProvider } from './doc.js';
import { defaultValue } from './types.js';

export { on, emit, Doc };

export const S = {
  info: null,             // réponse de /api/state : workspace, projets, compilateurs, réglages
  projects: new Map(),    // nom -> { blocks, analysis, seq, timer }
  tabs: [],               // onglets ouverts : des VI (Doc) et des pages de projet (GlobalsPage)
  active: -1,
  clipboard: null,
  job: { running: false, next: 0, phase: 'idle', run: false },
};

// Les blocs booléens se dessinent en portes logiques (réglage du workspace, 0.23) : par défaut depuis la
// 0.28 ; seul un « gates » à faux, choisi dans un menu, les remet à leur symbole.
export const gatesOn = () => S.info?.settings?.gates !== false;

export function proj(name) {
  let p = S.projects.get(name);
  if (!p) {
    p = { name, blocks: null, analysis: null, seq: 0, timer: null };
    S.projects.set(name, p);
  }
  return p;
}

// Page « Variables globales » d'un projet : un onglet qui n'est pas un VI. Elle n'a rien à
// enregistrer, chaque modification partant aussitôt vers le fichier du projet.
export class GlobalsPage {
  constructor(project) {
    this.kind = 'globals';
    this.project = project;
    this.name = 'Variables globales';
    this.dirty = false;
  }
}

// Page des macros d'un projet (0.25) : ses #define, enregistrés dans macros.json. Page des macros d'un
// VI (0.28) : celles de son document, qui s'enregistrent et s'annulent avec lui (Ctrl+S, Ctrl+Z) ; elle
// suit le VI quand il change de nom, et se ferme avec lui.
export class MacrosPage {
  constructor(project, vi = null) {
    this.kind = 'macros';
    this.project = project;
    this.vi = vi;
    this.dirty = false;
  }

  get name() {
    return this.vi ? 'Macros ' + (/^[aeiouyhàâéèêëîïôûù]/i.test(this.vi) ? 'd\'' : 'de ') + this.vi : 'Macros';
  }
}

// Le document du VI dont une page montre les macros (0.28) ; null pour la page du projet, ou si le VI
// n'est plus ouvert.
export const pageDoc = (page) => (page?.vi ? S.tabs.find((d) => isDoc(d) && d.project === page.project && d.name === page.vi) || null : null);
const viMacrosOf = (t, doc) => !isDoc(t) && t.kind === 'macros' && t.vi && t.project === doc.project && t.vi === doc.name;

export const isDoc = (tab) => tab instanceof Doc;
export const docs = () => S.tabs.filter(isDoc);
export const activeTab = () => S.tabs[S.active] || null;
export const activeDoc = () => (isDoc(activeTab()) ? activeTab() : null);
export const activePage = () => (activeTab() && !isDoc(activeTab()) ? activeTab() : null);
// Le document que modifient Ctrl+S et Ctrl+Z : celui de l'onglet, ou celui du VI dont la page montre les
// macros (0.28).
export const editedDoc = () => activeDoc() || pageDoc(activePage());
// Deux projets comptent à tout moment. Le projet affiché est celui de l'onglet que l'on regarde :
// la liste d'erreurs et le code C++ sont les siens. Le projet actif est celui du workspace que
// compilent et exécutent F5 et Ctrl+B, quel que soit l'onglet affiché ; il se choisit dans
// l'arborescence ou dans la barre d'outils.
export const shownProject = () => activeTab()?.project || null;
export const activeProject = () => S.info?.active || null;
export const projectInfo = (name) => S.info?.projects.find((p) => p.name === name) || null;

// Arguments passés au programme : chaque projet garde les siens, d'une session à l'autre.
const argsKey = (project) => `filaire.args\n${S.info?.workspace || ''}\n${project}`;

export function runArgs(project) {
  try {
    return (project && localStorage.getItem(argsKey(project))) || '';
  } catch {
    return '';
  }
}

export function setRunArgs(project, text) {
  if (!project) return;
  try {
    if (text) localStorage.setItem(argsKey(project), text);
    else localStorage.removeItem(argsKey(project));
  } catch { /* stockage indisponible : les arguments ne seront simplement pas retenus */ }
}

// Les documents tiennent d'ici les variables globales de leur projet.
setGlobalsProvider((project) => projectInfo(project)?.globals || []);

// Refus attendu d'une action (nom déjà pris, variable encore utilisée…) : il s'explique à
// l'utilisateur, sans être une anomalie à consigner.
export class Refusal extends Error {}

export function reportError(err) {
  if (!(err instanceof Refusal)) console.error(err);
  toast(err?.message || String(err), 'error');
}

// --- Chargement --------------------------------------------------------------------------------

export async function loadState() {
  S.info = await api.state();
  emit('state');
  // La flèche d'exécution dit si le projet actif est exécutable, même quand aucun de ses VI n'est affiché.
  if (S.info.active && !proj(S.info.active).analysis) scheduleCheck(S.info.active, 0);
}

export async function ensureProject(name) {
  const p = proj(name);
  if (!p.blocks) {
    const data = await api.blocks(name);
    // reserved : les noms qu'une broche de nœud de code ne peut pas porter (mots du C++, noms pris).
    p.blocks = {
      list: data.blocks, categories: data.categories, byId: new Map(data.blocks.map((b) => [b.id, b])), reserved: new Set(data.reserved || []),
      classes: data.classes || [],   // propriétés et méthodes des types de valeur (0.19)
    };
  }
  return p;
}

function saveSession() {
  try {
    localStorage.setItem('filaire.session', JSON.stringify({
      workspace: S.info?.workspace,
      tabs: S.tabs.map((d) => (isDoc(d) ? [d.project, d.name] : d.vi ? [d.project, null, d.kind, d.vi] : [d.project, null, d.kind])),
      active: S.active,
    }));
  } catch { /* stockage indisponible : la session ne sera simplement pas restaurée */ }
}

export async function restoreSession() {
  let session = null;
  try {
    session = JSON.parse(localStorage.getItem('filaire.session') || 'null');
  } catch { session = null; }
  if (session?.workspace && session.workspace !== S.info.workspace) session = null;   // onglets d'un autre workspace
  for (const [project, name, kind, vi] of session?.tabs || []) {
    if (kind === 'globals') {
      if (projectInfo(project)) openGlobals(project, false);
    } else if (kind === 'macros' && vi) {
      // Les macros d'un VI (0.28) : son document s'ouvre avec elles.
      if (projectInfo(project)?.vis.includes(vi)) {
        try {
          await openVi(project, vi, false);
          openViMacros(pageDoc({ project, vi }), false);
        } catch { /* VI disparu entre-temps */ }
      }
    } else if (kind === 'macros') {
      if (projectInfo(project)) openMacros(project, false);
    } else if (projectInfo(project)?.vis.includes(name)) {
      try {
        await openVi(project, name, false);
      } catch { /* VI disparu entre-temps */ }
    }
  }
  if (S.tabs.length) {
    setActive(Math.min(Math.max(0, session?.active ?? 0), S.tabs.length - 1));
    return;
  }
  // Première ouverture : le VI principal du projet actif, à défaut celui du premier projet qui a un VI.
  const first = [projectInfo(activeProject()), ...S.info.projects].find((p) => p?.vis.length);
  if (first) await openVi(first.name, first.vis.includes(first.main) ? first.main : first.vis[0]);
}

export function openMacros(project, activate = true) {
  let i = S.tabs.findIndex((t) => !isDoc(t) && t.kind === 'macros' && !t.vi && t.project === project);
  if (i < 0) {
    S.tabs.push(new MacrosPage(project));
    i = S.tabs.length - 1;
  }
  if (activate) setActive(i);
}

// Les macros d'un VI ouvert (0.28), dans leur page, à côté de son onglet.
export function openViMacros(doc, activate = true) {
  if (!doc) return;
  let i = S.tabs.findIndex((t) => viMacrosOf(t, doc));
  if (i < 0) {
    S.tabs.splice(S.tabs.indexOf(doc) + 1, 0, new MacrosPage(doc.project, doc.name));
    i = S.tabs.indexOf(doc) + 1;
    if (S.active >= i) S.active++;   // l'onglet affiché reste le même
  }
  if (activate) setActive(i);
  else saveSession();
}

// Les macros d'un VI, ouvert ou non : son document s'ouvre d'abord, sans être affiché.
export async function openViMacrosByName(project, vi) {
  await openVi(project, vi, false);
  openViMacros(pageDoc({ project, vi }));
}

export function openGlobals(project, activate = true) {
  let i = S.tabs.findIndex((t) => !isDoc(t) && t.kind === 'globals' && t.project === project);
  if (i < 0) {
    S.tabs.push(new GlobalsPage(project));
    i = S.tabs.length - 1;
  }
  if (activate) setActive(i);
}

export async function openVi(project, name, activate = true) {
  let i = S.tabs.findIndex((d) => isDoc(d) && d.project === project && d.name === name);
  if (i < 0) {
    await ensureProject(project);
    const data = await api.vi(project, name);
    const doc = new Doc(project, name, data);
    S.tabs.push(doc);
    i = S.tabs.length - 1;
    if (doc.repaired) {
      toast(`« ${name} » : ${doc.repaired === 1 ? 'un fil invalide a été retiré' : doc.repaired + ' fils invalides ont été retirés'}. Enregistrez pour conserver la correction.`, 'error');
    }
  }
  if (activate) setActive(i);
}

export function setActive(i) {
  S.active = i;
  emit('active');
  const d = activeTab();
  if (d) scheduleCheck(d.project, 0);
  saveSession();
}

export async function closeTab(i) {
  const d = S.tabs[i];
  if (!d) return;
  // Un VI se ferme avec la page de ses macros (0.28), qui n'aurait plus rien à modifier.
  if (isDoc(d) && S.tabs.some((t) => viMacrosOf(t, d))) {
    await closeTabs([d]);
    return;
  }
  if (d.dirty) {
    const discard = await askConfirm({
      title: 'Fermer sans enregistrer ?',
      message: `« ${d.name} » contient des modifications non enregistrées. Elles seront perdues.`,
      okLabel: 'Fermer sans enregistrer',
      danger: true,
    });
    if (!discard) return;
  }
  const wasActive = S.tabs[S.active];
  S.tabs.splice(S.tabs.indexOf(d), 1);
  let next = S.tabs.indexOf(wasActive);
  if (next < 0) next = Math.min(i, S.tabs.length - 1);
  setActive(next);
  scheduleCheck(d.project, 0);
}

// Ferme plusieurs onglets d'un coup. Ceux qui sont modifiés demandent une confirmation, une seule pour
// tous : refusée, ils restent ouverts et les autres se ferment quand même.
export async function closeTabs(tabs) {
  tabs = tabs.filter((d) => S.tabs.includes(d));
  const pages = S.tabs.filter((t) => tabs.some((d) => isDoc(d) && viMacrosOf(t, d)) && !tabs.includes(t));
  const dirty = tabs.filter((d) => d.dirty);
  let kept = [];
  if (dirty.length) {
    const names = dirty.map((d) => `« ${d.name} »`).join(', ');
    const discard = await askConfirm({
      title: dirty.length === 1 ? 'Fermer sans enregistrer ?' : `Fermer ${dirty.length} onglets sans enregistrer ?`,
      message: `${names} ${dirty.length === 1 ? 'contient' : 'contiennent'} des modifications non enregistrées. Elles seront perdues.`
        + (tabs.length > dirty.length ? ' Si vous annulez, seuls les onglets sans modification se ferment.' : ''),
      okLabel: 'Fermer sans enregistrer',
      danger: true,
    });
    if (!discard) kept = dirty;
  }
  const closing = tabs.filter((d) => !kept.includes(d) && S.tabs.includes(d));
  // Les pages des macros des VI qui se ferment se ferment avec eux (0.28).
  closing.push(...pages.filter((t) => closing.some((d) => isDoc(d) && viMacrosOf(t, d))));
  if (!closing.length) return;
  const wasActive = S.tabs[S.active];
  const at = S.active;
  // L'onglet affiché reste affiché s'il n'est pas fermé ; sinon c'est son plus proche voisin de gauche.
  const before = S.tabs.slice(0, at).filter((d) => !closing.includes(d)).length;
  S.tabs = S.tabs.filter((d) => !closing.includes(d));
  let next = S.tabs.indexOf(wasActive);
  if (next < 0) next = Math.min(Math.max(0, before - 1), S.tabs.length - 1);
  setActive(next);
  for (const project of new Set(closing.map((d) => d.project))) scheduleCheck(project, 0);
}

// --- Enregistrement et vérification ------------------------------------------------------------

export async function saveDoc(doc) {
  if (!doc || !doc.dirty) return;
  const version = doc.version;
  await api.saveVi(doc.project, doc.name, doc.toJson());
  if (doc.version === version) doc.dirty = false;
  emit('doc-saved', doc);
}

export async function saveProject(project) {
  for (const d of docs()) {
    if (d.project === project) await saveDoc(d);
  }
}

// La vérification (types, erreurs, interfaces) est faite par le cœur C++ : l'éditeur lui envoie
// les VI modifiés mais pas encore enregistrés et affiche le résultat.
export function scheduleCheck(project, delay = 150) {
  const p = proj(project);
  clearTimeout(p.timer);
  p.timer = setTimeout(() => runCheck(project), delay);
}

export function overridesFor(project) {
  const overrides = {};
  for (const d of docs()) {
    if (d.project === project && d.dirty) overrides[d.name] = d.toJson();
  }
  return overrides;
}

export async function runCheck(project) {
  const p = proj(project);
  const seq = ++p.seq;
  try {
    const result = await api.check(project, overridesFor(project));
    if (seq !== p.seq) return;   // une vérification plus récente est déjà partie
    // Un diagnostic sur le texte d'un nœud de code dit sa ligne.
    p.checked = (result.diagnostics || []).map((d) => (d.line > 0 ? { ...d, message: `Ligne ${d.line} : ${d.message}` } : d));
    p.analysis = result;
    mergeDiagnostics(project);
    emit('analysis', project);
  } catch (err) {
    if (seq === p.seq) reportError(err);
  }
}

// --- Erreurs du compilateur -----------------------------------------------------------------------
//
// Le serveur rend au diagramme ce que le compilateur a signalé : chaque message vient avec son VI, son
// bloc et, pour un nœud de code C++, la ligne de son texte. Ces diagnostics se joignent à ceux de la
// vérification : partout où une erreur se montre (liste, bloc, propriétés), ils se montrent aussi.
//
// Ils décrivent le diagramme tel qu'il a été compilé. Ceux d'un VI modifié depuis sont donc écartés,
// plutôt que de laisser une erreur sur un bloc qu'on vient de corriger ; ceux qui n'appartiennent à
// aucun VI (un fichier du dossier « blocs », l'édition de liens) restent jusqu'à la compilation suivante.

function mergeDiagnostics(project) {
  const p = proj(project);
  if (!p.analysis) return;
  const c = p.compiled;
  const fresh = (c?.diagnostics || []).filter((d) => {
    if (!d.vi) return true;
    const doc = docs().find((x) => x.project === project && x.name === d.vi);
    if (!doc) return true;
    if (!(d.vi in c.versions)) c.versions[d.vi] = doc.version;   // ouvert depuis : il est tel qu'il a été compilé
    return doc.version === c.versions[d.vi];
  });
  p.analysis.diagnostics = (p.checked || []).concat(fresh);
}

// Les VI ouverts du projet, tels qu'ils partent à la compilation : c'est à eux que ses erreurs se rapporteront.
function compiledVersions(project) {
  const versions = {};
  for (const d of docs()) {
    if (d.project === project) versions[d.name] = d.version;
  }
  return versions;
}

function setCompiled(project, diagnostics, versions) {
  const p = proj(project);
  p.compiled = diagnostics ? {
    versions,
    diagnostics: diagnostics.map((d) => ({ ...d, message: (d.line > 0 ? `Compilation, ligne ${d.line} : ` : 'Compilation : ') + d.message })),
  } : null;
  mergeDiagnostics(project);
  emit('analysis', project);
}

// --- Compilation et exécution -------------------------------------------------------------------

export async function build(run) {
  const project = activeProject();
  if (S.job.running) return;
  if (!project) {
    toast('Ce workspace ne contient aucun projet à compiler.', 'error');
    return;
  }
  try {
    await saveProject(project);
    emit('console-clear');
    const res = await api.build({
      project,
      run,
      args: run ? splitArgs(runArgs(project)) : [],
      toolchain: S.info.settings.toolchain || '',
      debug: !!S.info.settings.debug,
    });
    if (!res.ok) {
      emit('console', { k: 'err', t: res.error });
      emit('build-refused');
      await runCheck(project);
      return;
    }
    S.job = { running: true, next: 0, phase: 'compile', run, project, versions: compiledVersions(project), compiled: false };
    setCompiled(project, null);   // les erreurs de la compilation précédente ne valent plus
    emit('job');
    pollJob();
  } catch (err) {
    emit('console', { k: 'err', t: err.message });
    reportError(err);
  }
}

async function pollJob() {
  try {
    const st = await api.job(S.job.next);
    for (const entry of st.entries) emit('console', entry);
    S.job.next = st.next;
    // La compilation est finie, réussie ou non : ce que le compilateur a signalé va aux blocs.
    if (st.compiled && !S.job.compiled) {
      S.job.compiled = true;
      setCompiled(S.job.project, st.diagnostics || [], S.job.versions);
    }
    // input : le programme en cours peut recevoir une saisie (voir sendInput).
    if (S.job.phase !== st.phase || S.job.input !== !!st.input) {
      S.job.phase = st.phase;
      S.job.input = !!st.input;
      emit('job');
    }
    if (st.running) {
      setTimeout(pollJob, 120);
    } else {
      S.job.running = false;
      S.job.input = false;
      S.job.ok = st.ok;
      emit('job');
    }
  } catch (err) {
    S.job.running = false;
    S.job.input = false;
    emit('job');
    reportError(err);
  }
}

// Envoie une ligne à l'entrée standard du programme en cours ; eof : déclare la saisie terminée.
// Renvoie false si aucun programme ne l'attendait (il vient de finir, par exemple).
export async function sendInput(text, eof = false) {
  try {
    await api.jobInput(text, eof);
    return true;
  } catch (err) {
    if (err.status !== 409) reportError(err);
    return false;
  }
}

export async function stopJob() {
  try {
    await api.stopJob();
  } catch (err) {
    reportError(err);
  }
}

// --- Projets et VI --------------------------------------------------------------------------------

// Ouvre le VI principal d'un projet, à défaut son premier VI.
async function openMain(project) {
  const info = projectInfo(project);
  const vi = info?.vis.includes(info.main) ? info.main : info?.vis[0];
  if (vi) await openVi(project, vi);
}

// Un projet qui arrive dans le workspace (créé, pris dans les exemples, importé ou copié) devient
// le projet actif : le serveur s'en charge, et l'éditeur ouvre son VI principal.
export async function createProject(name) {
  await api.createProject(name);
  await loadState();
  await openMain(name);
}

export async function addExample(example, name) {
  await api.addExample(example, name);
  await loadState();
  await openMain(name);
}

export async function importProject(path, name) {
  await api.importProject(path, name);
  await loadState();
  await openMain(name);
}

export async function duplicateProject(project, newName) {
  await saveProject(project);   // la copie se fait sur disque : elle doit contenir ce que l'on voit
  await api.duplicateProject(project, newName);
  await loadState();
  await openMain(newName);
}

export async function renameProject(oldName, newName) {
  await api.renameProject(oldName, newName);
  // Les onglets ouverts suivent le projet sous son nouveau nom, modifications en cours comprises.
  for (const tab of S.tabs) {
    if (tab.project === oldName) tab.project = newName;
  }
  const p = S.projects.get(oldName);
  if (p) {
    S.projects.delete(oldName);
    p.name = newName;
    S.projects.set(newName, p);
  }
  setRunArgs(newName, runArgs(oldName));
  setRunArgs(oldName, '');
  await loadState();
  emit('active');
  scheduleCheck(newName, 0);
  saveSession();
}

// Le projet part dans la corbeille du workspace ; ses onglets se ferment sans rien enregistrer.
export async function deleteProject(name) {
  await api.deleteProject(name);
  const shown = S.tabs[S.active];
  S.tabs = S.tabs.filter((tab) => tab.project !== name);
  S.active = S.tabs.indexOf(shown);
  if (S.active < 0) S.active = S.tabs.length - 1;
  clearTimeout(S.projects.get(name)?.timer);
  S.projects.delete(name);
  await loadState();
  emit('active');
  saveSession();
}

export async function setActiveProject(name) {
  if (name === activeProject()) return;
  await api.setActiveProject(name);
  await loadState();
}

// Change de workspace : plus rien de ce qui était ouvert n'existe dans le nouveau.
export async function openWorkspace(path, create = false) {
  const state = await api.openWorkspace(path, create);
  for (const p of S.projects.values()) clearTimeout(p.timer);
  S.projects.clear();
  S.tabs = [];
  S.active = -1;
  S.info = state;
  emit('state');
  emit('active');
  await restoreSession();
  if (S.info.active) scheduleCheck(S.info.active, 0);
}

export async function reveal(what, project) {
  await api.reveal(what, project);
}

export async function duplicateVi(project, vi, newName) {
  const doc = docs().find((d) => d.project === project && d.name === vi);
  if (doc?.dirty) await saveDoc(doc);   // la copie se fait sur disque
  await api.duplicateVi(project, vi, newName);
  await loadState();
  await openVi(project, newName);
}

export async function createVi(project, name) {
  await api.createVi(project, name);
  await loadState();
  await openVi(project, name);
}

// Crée un VI avec son contenu, sans l'ouvrir (sous-VI tiré d'une sélection). Le fichier est écrit
// aussitôt et le projet revérifié : l'interface du VI est connue avant que rien ne l'appelle.
export async function createViWith(project, name, data) {
  await api.createVi(project, name);
  await api.saveVi(project, name, data);
  await loadState();
  await runCheck(project);
}

export async function renameVi(project, oldName, newName) {
  // Le renommage réécrit les appels de sous-VI dans les autres VI : tout doit être sur disque.
  await saveProject(project);
  await api.renameVi(project, oldName, newName);
  for (let i = 0; i < S.tabs.length; i++) {
    const d = S.tabs[i];
    if (!isDoc(d) && d.kind === 'macros' && d.project === project && d.vi === oldName) d.vi = newName;   // la page de ses macros le suit (0.28)
    if (!isDoc(d) || d.project !== project) continue;
    const name = d.name === oldName ? newName : d.name;
    const fresh = new Doc(project, name, await api.vi(project, name));
    fresh.view = d.view;
    S.tabs[i] = fresh;
  }
  await loadState();
  emit('active');
  scheduleCheck(project, 0);
  saveSession();
}

export async function deleteVi(project, name) {
  await api.deleteVi(project, name);
  const gone = (d) => (isDoc(d) ? d.name === name : d.kind === 'macros' && d.vi === name) && d.project === project;   // le VI et ses macros (0.28)
  const i = S.tabs.findIndex(gone);
  if (i >= 0) {
    const wasActive = S.tabs[S.active];
    S.tabs = S.tabs.filter((d) => !gone(d));
    let next = S.tabs.indexOf(wasActive);
    if (next < 0) next = Math.min(i, S.tabs.length - 1);
    S.active = next;
    emit('active');
    saveSession();
  }
  await loadState();
  scheduleCheck(project, 0);
}

// La norme du C++ des programmes d'un projet (0.28) : « c++17 » ou « c++20 ».
export async function setStandard(project, standard) {
  await api.setStandard(project, standard);
  const info = projectInfo(project);
  if (info) info.standard = standard;   // le menu du projet le dit aussitôt, sans attendre l'état relu
  await loadState();
  scheduleCheck(project, 0);
}

export async function setMain(project, name) {
  await api.setMain(project, name);
  await loadState();
  scheduleCheck(project, 0);
}

// --- Variables globales -------------------------------------------------------------------------
// Elles appartiennent au projet, pas à un VI, et se déclarent dans sa page « Variables globales » :
// chaque modification est enregistrée aussitôt dans globals.json, et ne s'annule pas avec Ctrl+Z.

async function storeGlobals(project, globals) {
  await api.setGlobals(project, globals);
  const info = projectInfo(project);
  if (info) info.globals = globals;   // sans attendre le rechargement : les documents s'y réfèrent déjà
  await loadState();
  scheduleCheck(project, 0);
}

// Les écritures d'un projet se suivent une à une, chacune calculée sur l'état laissé par la
// précédente : deux gestes rapprochés (un nom, puis un type) ne s'écrasent pas l'un l'autre.
const globalsQueue = new Map();

function queueGlobals(project, compute) {
  const run = () => storeGlobals(project, compute(projectInfo(project)?.globals || []));
  const next = (globalsQueue.get(project) || Promise.resolve()).catch(() => {}).then(run);
  globalsQueue.set(project, next);
  return next;
}

// Nom déjà porté par une autre variable globale du projet, ou par une variable d'un VI ouvert.
export function globalNameError(project, name, exceptId = null) {
  if (!name) return 'Saisissez un nom.';
  if ((projectInfo(project)?.globals || []).some((g) => g.name === name && g.id !== exceptId)) {
    return 'Une variable globale porte déjà ce nom.';
  }
  const doc = docs().find((d) => d.project === project && d.variables.some((v) => v.name === name));
  return doc ? `Le VI « ${doc.name} » a déjà une variable de ce nom.` : null;
}

export async function addGlobal(project, { name, type, default: def }) {
  let created = null;
  await queueGlobals(project, (globals) => {
    const taken = new Set(globals.map((g) => g.id));
    let k = 1;
    while (taken.has('g' + k)) k++;
    created = { id: 'g' + k, name, type, default: def ?? defaultValue(type) };
    return [...globals, created];
  });
  return created;
}

// patch : les champs à changer, ou une fonction qui les calcule à partir de la variable telle
// qu'elle est au moment de l'écriture.
export function updateGlobal(project, id, patch) {
  return queueGlobals(project, (globals) => globals.map((g) => (g.id === id ? { ...g, ...(typeof patch === 'function' ? patch(g) : patch) } : g)));
}

export async function removeGlobal(project, id) {
  // Le serveur refuse le retrait d'une globale qu'un VI enregistré utilise ; les VI ouverts et
  // modifiés, eux, ne sont connus que d'ici.
  const user = docs().find((d) => d.project === project && !d.variable(id) && d.usesOf(id));
  if (user) throw new Refusal(`Cette variable globale est encore utilisée par le VI « ${user.name} ».`);
  await queueGlobals(project, (globals) => globals.filter((g) => g.id !== id));
}

// --- Macros du projet (0.25) ---------------------------------------------------------------------
// Comme les globales : chaque modification part aussitôt vers macros.json, une écriture après l'autre.
const macrosQueue = new Map();

function queueMacros(project, compute) {
  const run = async () => {
    const macros = compute(projectInfo(project)?.macros || []);
    await api.setMacros(project, macros);
    const info = projectInfo(project);
    if (info) info.macros = macros;
    await loadState();
    scheduleCheck(project, 0);
  };
  const next = (macrosQueue.get(project) || Promise.resolve()).catch(() => {}).then(run);
  macrosQueue.set(project, next);
  return next;
}

// Toute la liste à la fois (0.28) : compute la reçoit et rend la nouvelle (ajouts, déplacements…).
export function changeMacros(project, compute) {
  return queueMacros(project, compute);
}

export function addMacro(project, macro) {
  return queueMacros(project, (macros) => [...macros, macro]);
}

// k : rang de la macro ; patch : les champs à changer.
export function updateMacro(project, k, patch) {
  return queueMacros(project, (macros) => macros.map((m, j) => (j === k ? { ...m, ...patch } : m)));
}

export function removeMacro(project, k) {
  return queueMacros(project, (macros) => macros.filter((m, j) => j !== k));
}

export async function saveSettings(values) {
  const res = await api.settings(values);
  S.info.settings = res.settings;
  emit('state');
}

export { clone };
