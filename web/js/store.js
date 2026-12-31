// store.js — état de l'éditeur et actions (ouvrir, enregistrer, vérifier, compiler…).
// Les modules d'interface s'abonnent aux événements émis ici ; ils ne se connaissent pas entre eux.

import { api } from './api.js';
import { clone } from './util.js';
import { toast, askConfirm } from './dialogs.js';
import { on, emit } from './events.js';
import { Doc, GivenIds, aimedAt, writtenAt, setGlobalsProvider, setViewCallbacksProvider, setIdConstantsProvider } from './doc.js';
import { shapeOf } from './plot.js';
import { namesGlobal, screensOf, holdersOf } from './viewsheet.js';
import { callbacksOf } from './structures.js';
import { codeProject, movedConstants, UI_HEADER } from './codeui.js';
import {
  defaultValue, BASE_TYPES, ITEM_TYPES, splitType, isTypeName, hasItem, setNamedTypes, typeAbbr, cppType, isCluster, isGenericType,
} from './types.js';

export { on, emit, Doc };

export const S = {
  info: null,             // réponse de /api/state : workspace, projets, compilateurs, réglages
  projects: new Map(),    // nom -> { blocks, analysis, seq, timer } ; d'un projet textuel qui a une IHM, named, moved et following (followConstants)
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

// Page « Types » d'un projet (0.38) : ses clusters, enregistrés dans types.json à chaque modification.
export class TypesPage {
  constructor(project) {
    this.kind = 'types';
    this.project = project;
    this.name = 'Types';
    this.dirty = false;
  }
}

// Page d'une bibliothèque (0.49) : une DLL du projet, sa définition et son en-tête (dll/<nom>.json, dll/<nom>.h), enregistrés
// à chaque modification.
export class LibraryPage {
  constructor(project, library) {
    this.kind = 'library';
    this.project = project;
    this.library = library;
    this.dirty = false;
  }

  get name() {
    return 'DLL ' + this.library;
  }
}

// Un fichier C ou C++ libre du projet (code/), dans un onglet : il se modifie et s'enregistre comme un VI. text est ce qu'on
// voit, saved ce que contient le fichier, digest son empreinte sur le disque ; view, sa zone de texte (filepage.js) ; goto,
// la ligne à montrer en l'ouvrant.
export class FilePage {
  constructor(project, file) {
    this.kind = 'file';
    this.project = project;
    this.file = file;
    this.dirty = false;
    this.loaded = false;
    this.error = '';
    this.text = '';
    this.saved = '';
    this.digest = '';
    this.view = null;
    this.goto = 0;
  }

  get name() {
    return this.file;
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

// Page « Options du projet » : ce qu'il produit, comment il se compile, ce qu'il exécute (« build » et « run » de project.json),
// enregistrés à chaque modification. rubric : la rubrique montrée ; query : le réglage qu'on y cherche ; goto : celui qu'il faut
// mettre en vue, par sa clé (« run.program »).
export class OptionsPage {
  constructor(project) {
    this.kind = 'options';
    this.project = project;
    this.name = 'Options';
    this.dirty = false;
    this.rubric = '';
    this.query = '';
    this.goto = '';
  }
}

// La vue web d'un projet, dans son éditeur (designer.js) : le modèle de la vue (ihm/<vue>/vue.ihm.json), qui se modifie,
// s'annule et s'enregistre comme un VI. model est ce qu'on voit, saved ce que contient le fichier (en JSON), digest son
// empreinte sur le disque ; dir et files, le dossier de la vue et ses fichiers ; declared, les variables du VI principal
// telles que son fichier les déclare ; sel, les éléments choisis. pane est ce que l'onglet montre : le dessin (« draw »),
// ou un texte du dossier, par son nom (perso.css, perso.js, la page écrite à la main) ; texts garde ces textes une fois
// lus : nom -> { name, text, saved, digest, present, loaded, error }. dirty vaut pour le tout ; unsaved, pour le modèle.
export class ViewPage {
  // Une image de son dossier : son adresse, ou une de plus — elle change de nom si le dossier en a déjà une autre du sien.
  async readFile(name) {
    return URL.createObjectURL(await api.viewFile(this.project, name));
  }

  async addFile(name, bytes) {
    return (await api.addViewFile(this.project, name, bytes)).name;
  }

  constructor(project) {
    this.kind = 'view';
    this.project = project;
    this.name = 'IHM';
    this.dirty = false;
    this.loaded = false;
    this.error = '';
    this.model = null;
    this.saved = '';
    this.digest = '';
    this.dir = '';
    this.files = [];
    this.declared = [];
    this.sel = new Set();
    this.undoStack = [];
    this.redoStack = [];
    this.version = 0;
    this.goto = null;
    this.screen = '';      // l'écran que le canevas montre, pour une vue qui en a plusieurs ; '' : le premier
    this.pages = new Map();   // pour des onglets (leur nom), celui dont le canevas montre le contenu ; rien : le premier
    this.menus = new Map();   // pour une barre de menus (son nom), l'entrée que sa fiche règle (« 1 », « 1.0 ») ; rien : la première
    this.front = '';       // la fenêtre courante du canevas, le nom d'une des siennes ; '' : celle du programme
    this.seen = [0, 0];    // jusqu'où le canevas est défilé, en pixels
    this.unsaved = false;
    this.pane = 'draw';
    this.texts = new Map();
    this.renamed = new Map();     // les éléments qui ont changé d'ID depuis l'enregistrement : celui du fichier → celui du moment
    this.following = null;        // les VI qu'on ouvre pour que leurs nœuds suivent, le temps de les lire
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

// Arguments passés au programme : la ligne de commande que dit le projet (« run.args »), la même dans la console et dans la page
// de ses options. Ce qu'on tape dans la console s'enregistre peu après, et toujours avant un lancement. Jusqu'à la 0.62, le
// navigateur les retenait : ceux qu'il a encore valent tant que le projet n'en dit pas, et passent dans project.json au premier
// lancement ou à la première frappe.
const argsKey = (project) => `filaire.args\n${S.info?.workspace || ''}\n${project}`;
const typedArgs = new Map();   // projet -> { text, timer, saving } : ce que project.json ne dit pas encore

function keptArgs(project) {
  try {
    return (project && localStorage.getItem(argsKey(project))) || '';
  } catch {
    return '';
  }
}

export const runArgs = (project) => typedArgs.get(project)?.text ?? optionOf(project, 'run.args') ?? keptArgs(project);

export function setRunArgs(project, text) {
  if (!project) return;
  clearTimeout(typedArgs.get(project)?.timer);
  typedArgs.set(project, { text, timer: setTimeout(() => saveRunArgs(project).catch(reportError), 700) });
}

export async function saveRunArgs(project) {
  const typed = typedArgs.get(project);
  if (typed?.saving) return typed.saving;   // déjà en route : qui lance le programme aussitôt l'attend
  const text = typed ? typed.text : optionOf(project, 'run.args') === undefined ? keptArgs(project) : '';
  if (!typed && !text) return undefined;
  clearTimeout(typed?.timer);
  const saving = (async () => {
    try {
      if (text.trim() !== (optionOf(project, 'run.args') ?? '')) await changeOptions(project, { 'run.args': text.trim() || null });
      localStorage.removeItem(argsKey(project));
    } finally {
      if (typedArgs.get(project) === typed) typedArgs.delete(project);
    }
  })();
  if (typed) typed.saving = saving;
  return saving;
}

// Les documents tiennent d'ici les variables globales de leur projet.
setGlobalsProvider((project) => projectInfo(project)?.globals ?? null);

// Ce qu'un VI ouvert appelle, modifications comprises : ses sous-VI, et les VI de rappel que nomme sa face-avant (format 50).
export const calledBy = (doc) => ({
  subs: [...doc.index().nodes.values()].filter(({ node }) => node.type === 'subvi' && node.props.vi).map(({ node }) => node.props.vi),
  callbacks: doc.panel.filter((it) => !it.hidden).flatMap((it) => callbacksOf(it).map(({ vi }) => vi)),
});

// Les VI de rappel que donne le modèle d'une vue web (formats 7 et 9) : { element, var, on, key } par VI que nomme un élément
// — var, la variable telle qu'il la nomme ; key, l'événement, s'il n'est pas le changement de celle-ci. Une page écrite à la
// main n'en appelle aucun. Le serveur dit de même (src/server.cpp).
const rungBy = (model) => (model.page ? [] : (model.items || []).flatMap((it) => callbacksOf(it)
  .map(({ key, vi }) => ({ element: it.id, var: it.var || '', on: vi, ...(key === 'on' ? {} : { key }) }))));

// Ceux de la vue web d'un projet : d'après son onglet, s'il est ouvert, modifications comprises ; sinon d'après ce qui est
// enregistré.
export function viewCallbacks(project) {
  const page = S.tabs.find((t) => t.kind === 'view' && t.project === project && t.loaded && t.model);
  return page ? rungBy(page.model) : projectInfo(project)?.viewCallbacks || [];
}

// Et ceux que cette vue donne aux variables d'un VI : elle ne montre que celles du VI principal.
setViewCallbacksProvider((doc) => (projectInfo(doc.project)?.main === doc.name ? viewCallbacks(doc.project) : []));

// Les constantes d'un VI qui sont l'ID d'un élément de l'IHM (format 54), d'après l'analyse. Un décor, une variable du VI
// principal qui change de nom y est suivi : sa face-avant est celle du programme, si la vue web n'a pas d'élément de ce nom.
const idConstants = (project, vi) => new Set(proj(project).analysis?.vis?.[vi]?.ihm?.ids || []);
setIdConstantsProvider((doc, name) => (projectInfo(doc.project)?.main === doc.name && !proj(doc.project).analysis?.ihm?.elements.some((e) => e.id === name)
  ? idConstants(doc.project, doc.name) : new Set()));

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

// D'autres sortes d'onglets, qu'un autre module rouvre : onSession('own', (nom) => …) (ownpage.js). Un tel onglet dit lui-même ce que la
// session en retient (session()) ; rien, pour qu'elle l'oublie.
const reopened = new Map();
export const onSession = (kind, open) => reopened.set(kind, open);

export function saveSession() {
  const kept = S.tabs.filter((d) => !d.session || d.session());
  try {
    localStorage.setItem('filaire.session', JSON.stringify({
      workspace: S.info?.workspace,
      tabs: kept.map((d) => (d.session ? d.session() : isDoc(d) ? (d.face ? [d.project, d.name, 'face'] : [d.project, d.name]) : d.kind === 'library' ? [d.project, null, d.kind, d.library]
        : d.kind === 'file' ? [d.project, null, d.kind, d.file]
        : d.kind === 'options' ? [d.project, null, d.kind, d.rubric]
        : d.vi ? [d.project, null, d.kind, d.vi] : [d.project, null, d.kind])),
      active: Math.max(0, kept.indexOf(S.tabs[S.active])),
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
    if (reopened.has(kind)) {
      reopened.get(kind)(vi);
    } else if (kind === 'globals') {
      if (projectInfo(project)) openGlobals(project, false);
    } else if (kind === 'types') {
      if (projectInfo(project)) openTypes(project, false);
    } else if (kind === 'library') {
      if (projectLibraries(project).some((l) => l.name === vi)) openLibrary(project, vi, false);
    } else if (kind === 'file') {
      if (projectFiles(project).some((f) => f.name === vi)) openFile(project, vi, 0, false);
    } else if (kind === 'options') {
      if (projectInfo(project)) openOptions(project, vi, '', false);
    } else if (kind === 'view') {
      if (projectInfo(project)?.ihm === 'web') openView(project, false);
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
        // Sa face-avant était montrée (0.59) : elle le reste.
        const doc = S.tabs.find((d) => isDoc(d) && d.project === project && d.name === name);
        if (doc && kind === 'face') doc.face = true;
      } catch { /* VI disparu entre-temps */ }
    }
  }
  if (S.tabs.length) {
    setActive(Math.min(Math.max(0, session?.active ?? 0), S.tabs.length - 1));
    return;
  }
  // Première ouverture : le VI principal du projet actif (le fichier où commence un projet textuel), à défaut celui du premier
  // projet qui en a un.
  const first = [projectInfo(activeProject()), ...S.info.projects].find((p) => p?.vis.length || (p?.kind === 'text' && p.files.length));
  if (first) await openMain(first.name);
}

export function openMacros(project, activate = true) {
  let i = S.tabs.findIndex((t) => !isDoc(t) && t.kind === 'macros' && !t.vi && t.project === project);
  if (i < 0) {
    S.tabs.push(new MacrosPage(project));
    i = S.tabs.length - 1;
  }
  if (activate) showTab(i);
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
  if (activate) showTab(i);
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
  if (activate) showTab(i);
}

export function openTypes(project, activate = true) {
  let i = S.tabs.findIndex((t) => !isDoc(t) && t.kind === 'types' && t.project === project);
  if (i < 0) {
    S.tabs.push(new TypesPage(project));
    i = S.tabs.length - 1;
  }
  if (activate) showTab(i);
}

// La page des options d'un projet, à la rubrique donnée, devant le réglage dont c'est la clé (« run.program »).
export function openOptions(project, rubric = '', key = '', activate = true) {
  let i = S.tabs.findIndex((t) => t.kind === 'options' && t.project === project);
  if (i < 0) {
    S.tabs.push(new OptionsPage(project));
    i = S.tabs.length - 1;
  }
  if (rubric) Object.assign(S.tabs[i], { rubric, query: '', goto: key });
  if (activate) showTab(i);
}

// La rubrique que montre la page a changé : la session la retient, comme ses onglets.
export function showRubric(page, rubric) {
  Object.assign(page, { rubric, query: '', goto: '' });
  saveSession();
}

// La page d'une bibliothèque (0.49).
export function openLibrary(project, library, activate = true) {
  let i = S.tabs.findIndex((t) => !isDoc(t) && t.kind === 'library' && t.project === project && t.library === library);
  if (i < 0) {
    S.tabs.push(new LibraryPage(project, library));
    i = S.tabs.length - 1;
  }
  if (activate) showTab(i);
}

// Les bibliothèques d'un projet, d'après son état : [{ name, enabled, broken, headerFound, errors, dllFound }].
export const projectLibraries = (project) => projectInfo(project)?.libraries || [];

// --- Les fichiers C et C++ libres (code/) ---

// Les fichiers d'un projet, d'après son état : [{ name, kind, functions: [{ name, text, line, block, why }] }].
export const projectFiles = (project) => projectInfo(project)?.files || [];
// Ses sous-dossiers : [{ name: « capteurs/usb », excluded }].
export const projectFolders = (project) => projectInfo(project)?.folders || [];
// Un projet purement textuel : ni VI ni bloc, ses sources avec leur propre main.
export const isTextProject = (project) => projectInfo(project)?.kind === 'text';
// L'outil l'écrit, et lui seul : ui.h, d'après l'IHM d'un projet textuel.
export const isGenerated = (project, file) => projectFiles(project).some((f) => f.name === file && f.generated);

// Un en-tête dont les fonctions deviennent des blocs.
const isHeader = (project, name) => !isTextProject(project) && /\.(h|hpp|hxx)$/i.test(name);

export function openFile(project, file, line = 0, activate = true) {
  let i = S.tabs.findIndex((t) => t.kind === 'file' && t.project === project && t.file === file);
  if (i < 0) {
    S.tabs.push(new FilePage(project, file));
    i = S.tabs.length - 1;
  }
  S.tabs[i].goto = line;
  if (activate) showTab(i);
}

// Lit le fichier d'un onglet, ou le relit. quiet : au retour dans la fenêtre, sans rien dire s'il ne se lit plus.
export async function reloadFile(page, quiet = false) {
  const before = page.text;
  try {
    const { text, digest } = await api.code(page.project, page.file);
    if (quiet && (page.dirty || page.text !== before || digest === page.digest)) return;
    Object.assign(page, { text, saved: text, digest, dirty: false, loaded: true, error: '' });
    emit('file-loaded', page);
    emit('tabs');
    if (quiet) await filesChanged(page.project, isHeader(page.project, page.file));
  } catch (err) {
    if (quiet) return;
    if (page.loaded) {
      reportError(err);
      return;
    }
    page.error = err.message;
    emit('file-loaded', page);
  }
}

export const fileText = (page) => {
  page.reading ||= reloadFile(page).finally(() => {
    page.reading = null;
  });
  return page.reading;
};

export function fileEdited(page, text) {
  const was = page.dirty;
  page.text = text;
  page.dirty = text !== page.saved;
  if (was !== page.dirty) emit('tabs');
}

// Enregistre un fichier. S'il a changé sur le disque depuis, il demande avant de l'écraser. Rend vrai s'il est enregistré.
export async function saveFile(page) {
  if (!page?.dirty) return true;
  const { text } = page;
  let res;
  try {
    res = await api.saveCode(page.project, page.file, text, page.digest);
  } catch (err) {
    if (err.status !== 409) throw err;
    const yes = await askConfirm({
      title: 'Écraser le fichier ?',
      message: `${err.message} L'enregistrer d'ici remplacerait cette autre version. Pour la garder, annulez, puis « Relire ».`,
      okLabel: 'Écraser',
      danger: true,
    });
    if (!yes) return false;
    res = await api.saveCode(page.project, page.file, text, '');
  }
  Object.assign(page, { saved: text, digest: res.digest, dirty: page.text !== text });
  // Ce que le compilateur y avait signalé ne vaut plus.
  const p = proj(page.project);
  if (p.compiled) p.compiled.diagnostics = p.compiled.diagnostics.filter((d) => d.file !== page.file);
  emit('tabs');
  await filesChanged(page.project, isHeader(page.project, page.file));
  return true;
}

// Un fichier libre a changé : l'arbre du projet ; pour un en-tête, ses blocs aussi.
async function filesChanged(project, blocks) {
  if (blocks) {
    await libraryChanged(project);
    return;
  }
  await loadState();
  scheduleCheck(project, 0);
}

// --- La vue web d'un projet, dans son éditeur ---

// Ouvre l'onglet de la vue. select : l'élément à y choisir (celui que nomme une erreur). Un onglet déjà ouvert relit
// d'abord ce que le disque a de neuf, si rien n'y est modifié : l'erreur parle peut-être d'un modèle changé ailleurs.
export function openView(project, activate = true, select = null) {
  let page = S.tabs.find((t) => t.kind === 'view' && t.project === project);
  const fresh = page?.loaded ? reloadView(page, true) : null;
  if (!page) {
    page = new ViewPage(project);
    S.tabs.push(page);
  }
  if (select) {
    Promise.resolve(fresh).then(() => {
      page.goto = select;
      if (page.loaded) emit('view', page);
    });
  }
  if (activate) showTab(S.tabs.indexOf(page));
}

// Lit la vue d'un onglet, ou la relit : son modèle, les fichiers de son dossier, et les variables que le fichier du VI
// principal déclare. quiet : au retour dans la fenêtre, sans rien dire si elle ne se lit plus ; un modèle modifié ici
// n'est pas relu.
export async function reloadView(page, quiet = false) {
  if (page.reread) {   // la page d'un élément à soi (ownpage.js)
    await page.reread(quiet);
    return;
  }
  try {
    const main = projectInfo(page.project)?.main;
    const [res, vi] = await Promise.all([api.view(page.project), main ? api.vi(page.project, main).catch(() => null) : null]);
    page.declared = Array.isArray(vi?.variables) ? vi.variables : [];
    page.files = res.files || [];
    page.dir = res.dir || '';
    page.kit = !!res.kit;   // sa page écrite à la main garde les éléments de l'outil
    if (!(quiet && (page.unsaved || res.digest === page.digest))) {
      const text = JSON.stringify(res.model);
      if (page.loaded && text !== JSON.stringify(page.model)) {
        page.undoStack.length = 0;
        page.redoStack.length = 0;
      }
      Object.assign(page, { model: res.model, saved: text, digest: res.digest, unsaved: false, loaded: true, error: '' });
      page.version++;
    }
    viewDirty(page);
    emit('view', page);
    emit('tabs');
    // Ses textes déjà lus, s'ils ont changé sur le disque et pas ici.
    for (const entry of page.texts.values()) if (entry.loaded && entry.text === entry.saved) reloadViewText(page, entry.name, true);
  } catch (err) {
    if (quiet) return;
    if (page.loaded) {
      reportError(err);
      return;
    }
    page.error = err.message;
    emit('view', page);
  }
}

export const viewLoaded = (page) => {
  page.reading ||= reloadView(page).finally(() => {
    page.reading = null;
  });
  return page.reading;
};

// L'onglet a-t-il de quoi enregistrer : son modèle, ou l'un de ses textes ?
function viewDirty(page) {
  page.dirty = page.unsaved || [...page.texts.values()].some((entry) => entry.loaded && entry.text !== entry.saved);
}

// Le modèle a changé : l'onglet le dit, la fiche et le canevas se redessinent, le projet est vérifié avec lui.
function viewTouched(page) {
  page.version++;
  page.unsaved = JSON.stringify(page.model) !== page.saved;
  viewDirty(page);
  emit('view', page);
  emit('tabs');
  scheduleCheck(page.project);
}

// Modifie le modèle de la vue : fn le change en place. Le geste s'annule (Ctrl+Z). Rend vrai s'il a changé quelque chose.
export function changeView(page, fn) {
  if (!page?.loaded) return false;
  const before = JSON.stringify(page.model);
  fn(page.model);
  if (JSON.stringify(page.model) === before) return false;
  followNames(page, renamedItems(JSON.parse(before), page.model));
  page.undoStack.push(before);
  if (page.undoStack.length > 200) page.undoStack.shift();
  page.redoStack.length = 0;
  viewTouched(page);
  return true;
}

export function undoView(page, redo = false) {
  const from = redo ? page.redoStack : page.undoStack;
  if (!page?.loaded || !from.length) return;
  const before = page.model;
  (redo ? page.undoStack : page.redoStack).push(JSON.stringify(page.model));
  page.model = JSON.parse(from.pop());
  followNames(page, renamedItems(before, page.model));
  const ids = new Set((page.model.items || []).map((it) => it.id));
  page.sel = new Set([...page.sel].filter((id) => ids.has(id)));
  // Ce que le geste défait se voit : le canevas passe à l'écran où c'est.
  page.screen = screenTouched(before, page.model) || page.screen;
  viewTouched(page);
}

// Les éléments qui ont changé d'ID d'un modèle à l'autre, l'ancien → le nouveau : à la même place dans la liste, un ID que
// le second n'a plus, et un que le premier n'avait pas. Un geste qui ajoute, retire ou range ne renomme rien.
function renamedItems(before, after) {
  const ids = (m) => (Array.isArray(m?.items) ? m.items : []).map((it) => it?.id);
  const [was, now] = [ids(before), ids(after)];
  const map = new Map();
  was.forEach((id, k) => {
    if (id && now[k] && id !== now[k] && !now.includes(id) && !was.includes(now[k])) map.set(id, now[k]);
  });
  return map;
}

// Ce que deux changements de suite font d'un ID : map s'ajoute à done, l'ancien → le nouveau.
function renamedThen(done, map) {
  for (const [from, to] of map) {
    const first = [...done].find(([, now]) => now === from)?.[0] ?? from;
    if (first === to) done.delete(first);
    else done.set(first, to);
  }
  return done;
}

// Des éléments de la vue ont changé d'ID (map : l'ancien → le nouveau) : ce qui les vise suit — un nœud « Propriétés », un
// geste attendu (aimedAt, doc.js), une constante qui est l'ID d'un élément (writtenAt) —, dans tous les VI du projet. Ceux
// qui sont ouverts, tout de suite ; les autres — l'analyse les nomme, leur fichier le confirme — s'ouvrent derrière l'onglet
// affiché, modifiés : rien ne s'écrit sur le disque avant qu'on enregistre. Deux changements de suite se suivent dans leur
// ordre. back : la vue s'est fermée sans être enregistrée, ils reviennent.
function followNames(page, map, back = false) {
  if (isTextProject(page.project)) {
    const p = proj(page.project);
    p.moved = renamedThen(p.moved || new Map(), map);
    p.moves = (p.moves || 0) + 1;
  }
  if (!map.size) return;
  renamedThen(page.renamed, map);
  const ofProject = () => docs().filter((d) => d.project === page.project);
  const follow = () => {
    const followed = ofProject().filter((d) => d.renameElements(map, idConstants(page.project, d.name))).map((d) => d.name);
    const aimed = (proj(page.project).analysis?.ihm?.elements || []).filter((e) => map.has(e.id)).flatMap((e) => e.aimed || []);
    const closed = [...new Set(aimed)].filter((vi) => !ofProject().some((d) => d.name === vi));
    const tell = () => {
      if (!followed.length) return;
      const [from, to] = [...map][0];
      const said = map.size > 1 ? `${map.size} éléments ${back ? 'reprennent leur' : 'changent d\''} ID` : `« ${from} » ${back ? 'redevient' : 'devient'} « ${to} »`;
      toast(`${said} : ce qui ${map.size > 1 ? 'les' : 'le'} vise dans ${followed.map((vi) => `« ${vi} »`).join(', ')} suit${back ? '' : ', à enregistrer avec la vue'}.`, 'info', 6000);
    };
    if (!closed.length) {
      tell();
      return null;
    }
    return (async () => {
      for (const vi of closed) {
        const nodes = (await api.vi(page.project, vi)).diagram?.nodes;
        const constants = idConstants(page.project, vi);
        if (!aimedAt(nodes, map).length && !writtenAt(nodes, constants, map).length) continue;
        await openVi(page.project, vi, false);
        if (ofProject().find((d) => d.name === vi)?.renameElements(map, constants)) followed.push(vi);
      }
      emit('tabs');
      tell();
    })().catch(reportError);
  };
  const work = page.following ? page.following.then(follow) : follow();
  if (!work) return;
  const mine = work.finally(() => {
    if (page.following === mine) page.following = null;
  });
  page.following = mine;
}

// Un onglet qui vient de se fermer. Une vue fermée sans l'enregistrer rend à ses éléments l'ID qu'ils ont dans son fichier :
// ce qui avait suivi, dans les VI qui restent, revient avec eux.
function namesBack(tab) {
  if (tab.kind !== 'view' || !projectInfo(tab.project)) return;
  if (tab.renamed.size || (tab.unsaved && isTextProject(tab.project))) followNames(tab, new Map([...tab.renamed].map(([was, now]) => [now, was])), true);
}

// Dans un projet textuel, ce sont les sources qui nomment les éléments, par les constantes de ui.h ; l'analyse les donne. Quand un geste du
// designer vient d'en changer (moved : les éléments qui ont changé d'ID depuis l'analyse named), les sources suivent, comme les VI d'un projet
// à diagrammes : filepage.js, qui sait y écrire, donne de quoi (setSourceFollower).
let followSources = null;
export const setSourceFollower = (fn) => {
  followSources = fn;
};
function followConstants(project, ui) {
  const p = proj(project);
  if (!ui) return;
  const pairs = p.moved ? movedConstants(p.named, ui, p.moved) : new Map();
  if (!pairs) return;   // deux noms donnent la même constante : l'analyse le dit, on attend que l'un des deux change
  p.named = ui;
  p.moved = null;
  if (pairs.size && followSources) p.following = Promise.resolve(p.following).then(() => followSources(project, pairs)).catch(reportError);
}

// Avant d'enregistrer et de compiler : ce que le dessin vient de changer aux noms est arrivé dans les sources.
async function namesSettled(project) {
  const p = proj(project);
  if (p.moved) await runCheck(project);
  await p.following;
}

// L'écran où se voit ce qui sépare deux modèles d'une vue qui en a plusieurs : un écran que le premier n'avait pas ; à
// défaut, celui du premier élément qui n'est plus le même, s'il n'est que sur un seul. Rien : cela se voit d'où l'on est.
function screenTouched(before, after) {
  const now = screensOf(after).map((x) => x.id);
  if (!now.length) return '';
  const had = new Set(screensOf(before).map((x) => x.id));
  const fresh = now.find((id) => !had.has(id));
  if (fresh) return fresh;
  const items = (m) => new Map((Array.isArray(m?.items) ? m.items : []).filter((it) => it && typeof it.id === 'string').map((it) => [it.id, it]));
  const [a, b] = [items(before), items(after)];
  // Ce qui est posé dans un panneau ou dans des onglets est sur l'écran de ce qui le contient, tout en haut.
  const where = (m, map, it) => {
    const inside = holdersOf(Array.isArray(m?.items) ? m.items : []);
    let at = it;
    for (let k = inside.get(at.id); k !== undefined && map.has(k); k = inside.get(at.id)) at = map.get(k);
    return now.includes(at.screen) ? at.screen : '';
  };
  for (const [id, it] of b) if (JSON.stringify(a.get(id)) !== JSON.stringify(it)) return where(after, b, it);
  for (const [id, it] of a) if (!b.has(id)) return where(before, a, it);
  return '';
}

// Enregistre la vue : son modèle, puis ceux de ses textes qui ont changé. Ce qui a changé sur le disque depuis n'est
// écrasé qu'après l'avoir demandé ; un refus arrête là. Rend vrai si tout est enregistré.
export async function saveView(page) {
  if (!page?.loaded || !page.dirty) return true;
  if (page.write) return page.write();
  if (page.unsaved) {
    const text = JSON.stringify(page.model);
    let res;
    try {
      res = await api.saveView(page.project, page.model, page.digest);
    } catch (err) {
      if (err.status !== 409) throw err;
      const yes = await askConfirm({
        title: 'Écraser le modèle de la vue ?',
        message: `${err.message} L'enregistrer d'ici remplacerait cette autre version. Pour la garder, annulez, fermez l'onglet sans enregistrer et rouvrez-le.`,
        okLabel: 'Écraser',
        danger: true,
      });
      if (!yes) return false;
      res = await api.saveView(page.project, page.model, '');
    }
    page.saved = text;
    page.digest = res.digest;
    page.unsaved = JSON.stringify(page.model) !== text;
    const info = projectInfo(page.project);
    if (info) info.viewCallbacks = rungBy(JSON.parse(text));   // l'onglet fermé, c'est de là qu'on les tient
    page.renamed = renamedItems(JSON.parse(text), page.model);
    if (isTextProject(page.project)) headerWritten(page.project).catch(reportError);
  }
  let wrote = false;
  try {
    for (const entry of page.texts.values()) {
      if (!entry.loaded || entry.text === entry.saved) continue;
      if (!(await saveViewText(page, entry))) return false;
      wrote = true;
    }
  } finally {
    viewDirty(page);
    emit('view', page);
    emit('tabs');
    scheduleCheck(page.project, 0);
    // Un fichier de plus dans le dossier de la vue (perso.css, écrit pour la première fois) : sa liste.
    if (wrote) reloadView(page, true);
  }
  return true;
}

// ui.h, que l'outil vient de récrire d'après l'IHM d'un projet textuel : son onglet le relit ; l'arbre du projet le montre, s'il est
// neuf ; ce que l'éditeur de code sait des noms du projet en tient compte (« code-texts », filepage.js).
async function headerWritten(project) {
  const tab = S.tabs.find((t) => t.kind === 'file' && t.project === project && t.file === UI_HEADER);
  if (tab?.loaded) await reloadFile(tab, true);
  else if (!projectFiles(project).some((f) => f.name === UI_HEADER)) await loadState();
  emit('code-texts', project);
}

// Ce que déclare l'IHM d'un projet textuel, d'après le modèle qu'on a sous les yeux (codeProject, codeui.js) : { variables, types }. Le
// même objet, tant que rien n'y change.
export function codeOf(page) {
  if (page.coded?.model !== page.model || page.coded.version !== page.version) {
    // Ce calcul demande des types, que le module des types vient lire ici (setNamedTypes) : pendant qu'il se fait, ceux d'avant.
    page.coded = { model: page.model, version: page.version, variables: [], types: page.coded?.types || NO_TYPES };
    page.coded = { ...page.coded, ...codeProject(page.model) };
  }
  return page.coded;
}

// La vue du projet, ouverte et modifiée sans être enregistrée : la vérification se fait avec elle.
const viewOverride = (project) => S.tabs.find((t) => t.kind === 'view' && t.project === project && t.loaded && t.unsaved)?.model;

// --- Les textes d'une vue : sa feuille de style et son script (perso.css, perso.js), sa page écrite à la main ---

// Le texte d'un fichier du dossier de la vue, dans son onglet : lu à la première demande, puis gardé avec ce qu'on y
// change. Un fichier qui n'existe pas encore se lit vide (present : faux) ; l'enregistrer le crée.
export function viewText(page, name) {
  let entry = page.texts.get(name);
  if (!entry) {
    entry = { name, text: '', saved: '', digest: '', present: false, loaded: false, error: '', reading: null };
    page.texts.set(name, entry);
  }
  if (!entry.loaded && !entry.error && !entry.reading) reloadViewText(page, name);
  return entry;
}

// Le lit, ou le relit. quiet : au retour dans la fenêtre, sans rien dire s'il ne se lit plus, et sans toucher à un texte
// modifié ici.
export function reloadViewText(page, name, quiet = false) {
  const entry = page.texts.get(name);
  if (!entry) return null;
  entry.reading ||= (async () => {
    try {
      const before = entry.text;
      const res = await api.viewText(page.project, name);
      if (quiet && (entry.text !== entry.saved || (res.digest === entry.digest && res.present === entry.present))) return;
      // Ce qu'on a écrit pendant la lecture reste : seul ce qu'on sait du disque est mis à jour.
      const text = entry.loaded && entry.text !== before ? entry.text : res.text;
      Object.assign(entry, { text, saved: res.text, digest: res.digest, present: !!res.present, loaded: true, error: '' });
      viewDirty(page);
      emit('view-text', { page, entry });
      emit('tabs');
    } catch (err) {
      if (quiet) return;
      if (entry.loaded) {
        reportError(err);
        return;
      }
      entry.error = err.message;
      emit('view-text', { page, entry });
    }
  })().finally(() => {
    entry.reading = null;
  });
  return entry.reading;
}

// Ce qu'on vient d'y écrire.
export function viewTextEdited(page, entry, text) {
  const was = page.dirty;
  entry.text = text;
  viewDirty(page);
  if (was !== page.dirty) emit('tabs');
  emit('view-text-edited', { page, entry });
}

// Une commande de l'onglet vient d'écrire ce texte dans le dossier de la vue (la page reprise à la main) : l'onglet le
// tient pour lu, et enregistré.
export function viewTextWritten(page, name, text, digest) {
  const entry = viewText(page, name);
  Object.assign(entry, { text, saved: text, digest, present: true, loaded: true, error: '' });
  viewDirty(page);
  emit('view-text', { page, entry });
  emit('tabs');
}

async function saveViewText(page, entry) {
  const { text } = entry;
  let res;
  try {
    res = await api.saveViewText(page.project, entry.name, text, entry.digest);
  } catch (err) {
    if (err.status !== 409) throw err;
    const yes = await askConfirm({
      title: 'Écraser le fichier ?',
      message: `${err.message} L'enregistrer d'ici remplacerait cette autre version. Pour la garder, annulez, puis « Relire ».`,
      okLabel: 'Écraser',
      danger: true,
    });
    if (!yes) return false;
    res = await api.saveViewText(page.project, entry.name, text, entry.digest, true);
  }
  Object.assign(entry, { saved: text, digest: res.digest, present: true });
  return true;
}

// Crée des fichiers : [{ name, text }], text absent pour ceux que l'outil remplit. Un refus n'arrête pas les suivants. Rend
// { created: [nom], failed: [{ name, why }] }.
export async function createFiles(project, files) {
  const created = [];
  const failed = [];
  for (const f of files) {
    try {
      await api.createCode(project, f.name, f.text);
      created.push(f.name);
    } catch (err) {
      failed.push({ name: f.name, why: err.message });
    }
  }
  if (created.length) await filesChanged(project, created.some((name) => isHeader(project, name)));
  return { created, failed };
}

export async function createFolder(project, name) {
  await api.createCodeFolder(project, name);
  await loadState();
}

// Laisse un fichier ou un dossier d'un projet textuel hors du programme, ou l'y remet.
export async function setExcluded(project, name, excluded) {
  await api.excludeCode(project, name, excluded);
  await filesChanged(project, false);
}

// Renomme ou déplace un fichier, ou un dossier (folder) avec ce qu'il contient.
export async function renameFile(project, name, newName, folder = false) {
  await api.renameCode(project, name, newName, folder);
  const moved = (file) => (file === name ? newName : folder && file.startsWith(name + '/') ? newName + file.slice(name.length) : null);
  for (const t of S.tabs) {
    const to = t.kind === 'file' && t.project === project ? moved(t.file) : null;
    if (!to) continue;
    t.file = to;
    if (t.view) {
      t.view.root.remove();
      t.view = null;   // son titre et son modèle suivent son nom ; text garde les modifications en cours
    }
  }
  await filesChanged(project, folder ? !isTextProject(project) : isHeader(project, name) || isHeader(project, newName));
  emit('active');
  saveSession();
}

export async function deleteFile(project, name, folder = false) {
  await api.deleteCode(project, name, folder);
  const wasActive = S.tabs[S.active];
  const gone = (file) => file === name || (folder && file.startsWith(name + '/'));
  S.tabs = S.tabs.filter((t) => !(t.kind === 'file' && t.project === project && gone(t.file)));
  S.active = S.tabs.indexOf(wasActive) >= 0 ? S.tabs.indexOf(wasActive) : Math.min(S.active, S.tabs.length - 1);
  await filesChanged(project, folder ? !isTextProject(project) : isHeader(project, name));
  emit('active');
  saveSession();
}

// Une bibliothèque a changé (0.49) : ses blocs, ses types, l'arbre du projet. Les blocs se relisent, les diagrammes se
// redessinent, le projet se revérifie.
export async function libraryChanged(project) {
  const p = proj(project);
  p.blocks = null;
  await ensureProject(project);
  await loadState();
  emit('active');
  scheduleCheck(project, 0);
}

export async function createLibrary(project, name, file) {
  await api.createLibrary(project, name, file);
  emit('library-forget', { project, name });   // une page restée en mémoire d'une bibliothèque du même nom, supprimée
  await libraryChanged(project);
  openLibrary(project, name);
}

export async function deleteLibrary(project, name) {
  await api.deleteLibrary(project, name);
  emit('library-forget', { project, name });
  const wasActive = S.tabs[S.active];
  S.tabs = S.tabs.filter((t) => !(!isDoc(t) && t.kind === 'library' && t.project === project && t.library === name));
  S.active = Math.max(0, Math.min(S.tabs.indexOf(wasActive) >= 0 ? S.tabs.indexOf(wasActive) : S.active, S.tabs.length - 1));
  await libraryChanged(project);
}

// Un VI se lit une seule fois, même demandé deux fois avant d'être arrivé (un double clic dans l'arborescence) : un
// seul onglet (0.50). Et le dernier affichage demandé l'emporte : chaque demande prend un numéro (`asked`) ; un VI qui
// arrive après une demande plus récente s'ouvre derrière l'onglet affiché, sans prendre sa place.
const loadingVis = new Map();
let asked = 0;

export async function openVi(project, name, activate = true) {
  const turn = activate ? ++asked : 0;
  let doc = S.tabs.find((d) => isDoc(d) && d.project === project && d.name === name);
  if (!doc) {
    const key = JSON.stringify([project, name]);
    let load = loadingVis.get(key);
    if (!load) {
      load = loadVi(project, name).finally(() => loadingVis.delete(key));
      loadingVis.set(key, load);
    }
    doc = await load;
  }
  const i = S.tabs.indexOf(doc);
  if (i < 0 || !activate) return;   // fermé avant d'être affiché ; ou ouvert sans l'être (une session qu'on rouvre)
  if (turn === asked) {
    setActive(i);
  } else {
    emit('tabs');
    saveSession();
  }
}

// Un VI ouvert, relu sous le nom qu'il porte à présent : le serveur vient de récrire son fichier (un VI, un type, un attribut
// renommés). L'onglet montre ce qu'il montrait : l'endroit du diagramme, ou la face-avant, son mode et ce qu'on y a choisi.
async function rereadDoc(d, name) {
  const fresh = new Doc(d.project, name, await api.vi(d.project, name));
  return Object.assign(fresh, { view: d.view, face: d.face, faceMode: d.faceMode, faceSel: d.faceSel, given: d.given });
}

async function loadVi(project, name) {
  await ensureProject(project);
  const data = await api.vi(project, name);
  const doc = new Doc(project, name, data);
  S.tabs.push(doc);
  if (doc.repaired) {
    toast(`« ${name} » : ${doc.repaired === 1 ? 'un fil invalide a été retiré' : doc.repaired + ' fils invalides ont été retirés'}. Enregistrez pour conserver la correction.`, 'error');
  }
  if (doc.strayGlobals) {
    toast(`« ${name} » : sa face-avant montrait ${doc.strayGlobals === 1 ? 'une variable globale que le projet n\'a plus ; son élément a été retiré' : doc.strayGlobals + ' variables globales que le projet n\'a plus ; leurs éléments ont été retirés'}. Enregistrez pour conserver la correction.`, 'error');
  }
  return doc;
}

// Affiche un onglet à la demande : un clic sur l'onglet, une page qu'on ouvre. Un VI encore en route n'y prendra plus la place.
export function showTab(i) {
  asked++;
  setActive(i);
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
  namesBack(d);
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
  closing.forEach(namesBack);
  for (const project of new Set(closing.map((d) => d.project))) scheduleCheck(project, 0);
}

// --- Enregistrement et vérification ------------------------------------------------------------

export async function saveDoc(doc) {
  if (!doc || !doc.dirty) return;
  const version = doc.version;
  const { subs, callbacks } = calledBy(doc);
  await api.saveVi(doc.project, doc.name, doc.toJson());
  if (doc.version === version) doc.dirty = false;
  const info = projectInfo(doc.project);
  if (info) {   // l'onglet fermé, c'est de là que l'arborescence tient ce qu'il appelle
    (info.calls ||= {})[doc.name] = subs;
    (info.callbacks ||= {})[doc.name] = callbacks;
  }
  emit('doc-saved', doc);
}

export async function saveProject(project) {
  for (const d of docs()) {
    if (d.project === project) await saveDoc(d);
  }
  for (const t of S.tabs.filter((x) => x.kind === 'file' && x.project === project)) {
    if (!(await saveFile(t))) throw new Refusal(`« ${t.file} » n'est pas enregistré : rien n'a été lancé.`);
  }
  for (const t of S.tabs.filter((x) => x.kind === 'view' && x.project === project)) {
    if (!(await saveView(t))) throw new Refusal('L\'IHM du projet n\'est pas enregistrée : rien n\'a été lancé.');
  }
}

// La vérification (types, erreurs, interfaces) est faite par le cœur C++ : l'éditeur lui envoie
// les VI modifiés mais pas encore enregistrés et affiche le résultat.
export function scheduleCheck(project, delay = 150) {
  if (!project) return;   // une page qui n'est d'aucun projet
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

// Les sources d'un projet textuel, ouvertes et modifiées sans être enregistrées : { nom : texte }. Son IHM y cherche ses fonctions. Rien
// à en dire : null.
function draftsOf(project) {
  const open = isTextProject(project) && projectInfo(project).ihm === 'web' ? S.tabs.filter((t) => t.kind === 'file' && t.project === project && t.loaded && t.dirty) : [];
  return open.length ? Object.fromEntries(open.map((t) => [t.file, t.text])) : null;
}

// Rend l'analyse reçue, même quand une vérification plus récente est partie entre-temps et qu'elle seule sera gardée :
// qui l'attend (le sous-VI tiré d'une sélection) veut celle de l'état où il l'a demandée (0.57 : sur un outil lent, la
// vérification qu'une modification programme 150 ms plus tard partait avant le retour de celle-ci).
export async function runCheck(project) {
  const p = proj(project);
  const seq = ++p.seq;
  const moves = p.moves;
  try {
    const result = await api.check(project, overridesFor(project), viewOverride(project), draftsOf(project));
    if (seq !== p.seq) return result;   // une vérification plus récente est déjà partie
    // Un diagnostic sur le texte d'un nœud de code dit sa ligne.
    p.checked = (result.diagnostics || []).map((d) => (d.line > 0 ? { ...d, message: `Ligne ${d.line} : ${d.message}` } : d));
    p.analysis = result;
    if (moves === p.moves) followConstants(project, result.ui);   // sinon elle est partie avant qu'un élément change de nom : la suivante le dira
    mergeDiagnostics(project);
    emit('analysis', project);
    return result;
  } catch (err) {
    if (seq === p.seq) reportError(err);
    return null;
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
    diagnostics: diagnostics.map((d) => ({ ...d, message: (d.file ? `code/${d.file}, ligne ${d.line} : ` : d.line > 0 ? `Compilation, ligne ${d.line} : ` : 'Compilation : ') + d.message })),
  } : null;
  mergeDiagnostics(project);
  emit('analysis', project);
}

// --- Compilation et exécution -------------------------------------------------------------------

// Ce qu'on vient de changer à un projet et qui s'écrit encore : options, variables globales, types, macros. Refusé, cela se dit
// ailleurs.
const underWrite = (project) => [optionsQueue, globalsQueue, typesQueue, macrosQueue].map((queue) => queue.get(project)?.catch(() => {}));

// Tout ce que le serveur doit savoir d'un projet avant que son programme parte : ses fichiers ; ce qui s'écrit encore ; et ce
// que d'autres modules envoient (les points d'arrêt que l'on vient de poser, debug.js).
async function readyToRun(project) {
  await namesSettled(project);
  await saveProject(project);
  const waits = underWrite(project);
  emit('before-run', { project, waits });
  await Promise.all(waits);
}

// Un programme se compile ou tourne, ou va partir : d'un lancement demandé à la réponse de l'outil, un second ne compte pas (F10
// pressé deux fois de suite).
let asking = false;
export const launching = () => S.job.running || asking;

// force (0.34.1) : recompiler même si rien n'a changé depuis la dernière compilation. project : le projet actif, ou celui dont
// on regarde les options. pause : le programme, compilé avec « Débogage », s'arrête à son premier bloc.
export async function build(run, force = false, project = activeProject(), pause = false) {
  if (launching()) return;
  if (!project) {
    toast('Ce workspace ne contient aucun projet à compiler.', 'error');
    return;
  }
  asking = true;
  try {
    if (run) await saveRunArgs(project);
    await readyToRun(project);
    emit('console-clear');
    const res = await api.build({
      project,
      run,
      toolchain: S.info.settings.toolchain || '',
      debug: !!S.info.settings.debug,
      force,
      pause,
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
  } finally {
    asking = false;
  }
}

// Exécute un VI seul, depuis sa face-avant (0.59) : son programme est compilé s'il le faut, puis lancé avec les valeurs
// de ses commandes (values, par identifiant de variable ; latched : les boutons armés ; traced : les indicateurs dont il
// garde chaque écriture, pour un graphe déroulant, et combien). Rend vrai s'il est parti.
export async function buildFace(doc, values, latched, traced = {}, force = false) {
  if (launching()) return false;
  const project = doc.project;
  asking = true;
  try {
    await readyToRun(project);
    emit('console-clear');
    const res = await api.faceRun({
      project,
      vi: doc.name,
      values,
      latched,
      traced,
      dialogs: true,   // la face-avant montre les boîtes de dialogue du VI (0.61)
      toolchain: S.info.settings.toolchain || '',
      debug: !!S.info.settings.debug,
      force,
    });
    if (!res.ok) {
      emit('console', { k: 'err', t: res.error });
      emit('build-refused');
      await runCheck(project);
      return false;
    }
    S.job = { running: true, next: 0, phase: 'compile', run: true, project, versions: compiledVersions(project), compiled: false, face: doc.name };
    setCompiled(project, null);
    emit('job');
    pollJob();
    return true;
  } catch (err) {
    emit('console', { k: 'err', t: err.message });
    reportError(err);
    return false;
  } finally {
    asking = false;
  }
}

// Le type « Signal » d'un projet (0.60) : des valeurs (Y), leur origine (t0) et leur pas (dt). Un graphe trace un tel
// cluster avec ses abscisses : t0 + i·dt. Rend le nom du premier cluster du projet qui en a la forme ; s'il n'y en a
// pas, l'ajoute d'abord.
export async function ensureSignalType(project) {
  const fields = (name) => projectType(project, name)?.fields || [];
  const known = projectTypes(project).find((t) => (t.kind || 'cluster') === 'cluster' && shapeOf(t.name, fields)?.kind === 'signal');
  if (known) return known.name;
  let name = 'Signal';
  await changeTypes(project, (types) => {
    const names = new Set(types.map((t) => t.name));
    for (let k = 2; names.has(name); k++) name = `Signal ${k}`;
    return [...types, {
      id: typeIds(project).next(new Set(types.map((t) => t.id))), kind: 'cluster', name,
      description: 'Un signal : ses valeurs, l\'abscisse de la première (t0) et l\'écart entre deux valeurs (dt). Un graphe le trace avec ses abscisses.',
      fields: [{ id: 'f1', name: 'Y', type: 'f64[]' }, { id: 'f2', name: 't0', type: 'f64' }, { id: 'f3', name: 'dt', type: 'f64', default: 1 }],
    }];
  });
  return name;
}

// Bascule un VI entre son diagramme et sa face-avant (0.59) ; on : vrai pour la face-avant, faux pour le diagramme.
export function showFace(doc, on = !doc.face) {
  if (!doc || doc.face === on) return;
  doc.face = on;
  emit('active');
  saveSession();
}

// L'éditeur s'ouvre, et le programme que l'on débogue tourne encore : la page a été rechargée. Sans cela, rien ne permettrait de
// le faire continuer.
export async function resumeJob() {
  const st = await api.job(0);
  if (!st.running || S.job.running) return;
  const { project } = await api.debugState('');
  if (!project || !projectInfo(project) || S.job.running) return;
  S.job = { running: true, next: 0, phase: st.phase, run: true, project, versions: compiledVersions(project), compiled: true };
  emit('job');
  pollJob();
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
    // input : le programme en cours peut recevoir une saisie (voir sendInput) ; inputOver : elle a été déclarée terminée.
    if (S.job.phase !== st.phase || S.job.input !== !!st.input) {
      S.job.phase = st.phase;
      S.job.input = !!st.input;
      S.job.inputOver = !!st.inputOver;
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

// Ouvre le VI principal d'un projet, à défaut son premier VI ; pour un projet textuel, le fichier où le programme commence, à
// défaut l'en-tête d'une bibliothèque, puis le premier.
async function openMain(project) {
  const info = projectInfo(project);
  if (info?.kind === 'text') {
    const kept = info.files.filter((f) => !f.excluded);
    const file = kept.find((f) => f.entry) || kept.find((f) => f.kind === 'header') || kept[0] || info.files[0];
    if (file) openFile(project, file.name);
    return;
  }
  const vi = info?.vis.includes(info.main) ? info.main : info?.vis[0];
  if (vi) await openVi(project, vi);
}

// Un projet qui arrive dans le workspace (créé, pris dans les exemples, importé ou copié) devient
// le projet actif : le serveur s'en charge, et l'éditeur ouvre son VI principal. kind : « cpp » ou « c » pour un projet
// textuel, output ce qu'il produit ; ihm, l'IHM du programme (projectIhm).
export async function createProject(name, { ihm = 'none', kind = '', output = 'exe' } = {}) {
  const drawn = !!kind && ihm === 'web';
  await api.createProject(name, kind, output, drawn);   // un programme textuel naît avec son IHM : son main l'ouvre
  // Celle d'un projet à diagrammes ; rend ce que l'outil en dit (« created » : sa vue web).
  const res = ihm !== 'none' && !kind ? await api.setIhm(name, ihm) : null;
  await loadState();
  await openMain(name);
  if (drawn) openView(name, false);   // à côté de son main : c'est là qu'elle se dessine
  return res;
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
  await saveRunArgs(project);   // la copie se fait sur disque : elle doit contenir ce que l'on voit
  await Promise.all(underWrite(project));
  await saveProject(project);
  await api.duplicateProject(project, newName);
  await loadState();
  await openMain(newName);
}

export async function renameProject(oldName, newName) {
  await saveRunArgs(oldName);   // la ligne de commande qu'on vient de taper suit le projet, dans son project.json
  await Promise.all(underWrite(oldName));
  // Une vérification prévue ou en route porte l'ancien nom : l'outil ne trouverait plus ce projet.
  const p = S.projects.get(oldName);
  if (p) {
    clearTimeout(p.timer);
    p.seq++;
  }
  try {
    await api.renameProject(oldName, newName);
  } catch (err) {
    scheduleCheck(oldName, 0);
    throw err;
  }
  // Les onglets ouverts suivent le projet sous son nouveau nom, modifications en cours comprises.
  for (const tab of S.tabs) {
    if (tab.project === oldName) tab.project = newName;
  }
  if (p) {
    S.projects.delete(oldName);
    p.name = newName;
    S.projects.set(newName, p);
  }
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

// Un membre d'une classe (0.41) : une méthode, son constructeur ou son destructeur, aussitôt ouvert.
export async function createMember(project, cls, name, role = 'method') {
  await api.createVi(project, memberKey(cls, name), role);
  await loadState();
  await openVi(project, memberKey(cls, name));
  scheduleCheck(project, 0);
}

// Le getter ou le setter d'un attribut (0.43), créé d'un clic sur la carte de sa classe ; il ne s'ouvre pas. Rend son nom.
export async function createAccessor(project, cls, field, kind) {
  const res = await api.createAccessor(project, cls, field, kind);
  await loadState();
  scheduleCheck(project, 0);
  return res.name;
}

// Une surcharge du VI ou de la méthode vi, ou un autre constructeur (0.45) : le serveur la crée, copie de vi sous le nom
// de fichier libre « Fonction (2) »… Elle s'ouvre aussitôt : ses entrées restent à changer. Rend sa clé.
export async function createOverload(project, vi) {
  const doc = docs().find((d) => d.project === project && d.name === vi);
  if (doc?.dirty) await saveDoc(doc);   // la copie se fait sur disque
  const res = await api.createOverload(project, vi);
  await loadState();
  scheduleCheck(project, 0);
  await openVi(project, res.name);
  return res.name;
}

// Un opérateur de la classe cls (0.46) : le serveur crée la méthode qui le définit, nommée d'après lui (« Additionner »),
// une entrée « autre » et une sortie « résultat ». Elle s'ouvre aussitôt. Rend sa clé.
export async function createOperator(project, cls, op) {
  const res = await api.createOperator(project, cls, op);
  await loadState();
  scheduleCheck(project, 0);
  await openVi(project, res.name);
  return res.name;
}

// Redéfinit dans la classe cls la méthode « method » dont elle hérite (0.44) : le serveur crée le membre, aux mêmes entrées
// et sorties, qui exécute celle de la base par « Méthode parente ». Il s'ouvre aussitôt.
export async function createOverride(project, cls, method) {
  await api.createOverride(project, cls, method);
  await loadState();
  scheduleCheck(project, 0);
  await openVi(project, memberKey(cls, method));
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
  // Une méthode emmène ses redéfinitions (0.44) : moved, leurs anciennes clés et les nouvelles.
  const res = await api.renameVi(project, oldName, newName);
  const moved = { ...(res?.moved || {}), [oldName]: newName };
  for (let i = 0; i < S.tabs.length; i++) {
    const d = S.tabs[i];
    if (!isDoc(d) && d.kind === 'macros' && d.project === project && moved[d.vi]) d.vi = moved[d.vi];   // la page de ses macros le suit (0.28)
    if (!isDoc(d) || d.project !== project) continue;
    const name = moved[d.name] || d.name;
    S.tabs[i] = await rereadDoc(d, name);
  }
  // La vue web suit le nouveau nom d'un VI de rappel : son onglet relit le modèle, qui vient d'être récrit.
  for (const page of S.tabs) if (page.kind === 'view' && page.project === project && page.loaded) await reloadView(page, true);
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

// Ce que le projet produit : « exe » (un programme), « dll » ou « lib » (une bibliothèque statique).
export async function setOutput(project, type) {
  await api.setOutput(project, type);
  const info = projectInfo(project);
  if (info) info.type = type;
  await loadState();
  scheduleCheck(project, 0);
}

// L'IHM du programme d'un projet : 'none' (aucune : la console), 'panel' (la face-avant du VI principal) ou 'web' (la vue
// web du projet). Hors la vue web, c'est la face-avant du VI principal qui dit si elle est l'IHM : ouvert, ce VI fait foi,
// enregistré ou non.
export function projectIhm(project) {
  const info = projectInfo(project);
  if (!info) return 'none';
  if (info.ihm && info.ihm !== 'panel' && info.ihm !== 'none') return info.ihm;
  const main = docs().find((d) => d.project === project && !d.cls && d.name === info.main);
  return (main ? main.ihm?.on : info.ihm === 'panel') ? 'panel' : 'none';
}

// Choisit l'IHM du programme. « Face avant » et « Aucune » se disent dans le VI principal : ouvert, il est réglé ici (le
// geste s'annule comme un autre) ; fermé, l'outil réécrit son fichier. La vue web s'écrit dans project.json ; choisie pour
// la première fois, son dossier est créé avec une page de départ, et la réponse le dit (« created » : ihm/principale).
export async function setProjectIhm(project, kind) {
  const info = projectInfo(project);
  const main = docs().find((d) => d.project === project && !d.cls && d.name === info?.main);
  if (main && kind !== 'web' && !!main.ihm?.on !== (kind === 'panel')) main.change(() => main.setIhm({ on: kind === 'panel' }));
  await saveProject(project);   // le serveur lit le VI principal sur le disque
  const res = await api.setIhm(project, kind);
  if (info) info.ihm = kind;    // le menu du projet et la face-avant le disent aussitôt
  await loadState();
  scheduleCheck(project, 0);
  return res;
}

// --- Options du projet ---------------------------------------------------------------------------
// « cstandard », « build » et « run » de project.json. Comme les macros : chaque modification s'enregistre aussitôt, une écriture
// après l'autre.

// Une option par sa clé, « build.debug.defines » : sa valeur, ou undefined si le projet n'en dit rien. Un changement compte dès
// qu'on l'a fait, avant que l'outil ne l'ait écrit : l'écran ne remontre pas un instant l'ancienne valeur, et le changement
// suivant part de ce qu'on voit.
const underWay = new Map();   // projet -> les changements qui partent, dans l'ordre

export function optionOf(project, key) {
  let options = projectInfo(project)?.options;
  for (const set of underWay.get(project) || []) options = withChange(options, set);
  return key.split('.').reduce((at, part) => at?.[part], options);
}

function withChange(options, set) {
  const out = structuredClone(options || {});
  for (const [key, value] of Object.entries(set)) {
    const path = key.split('.');
    const last = path.pop();
    const at = path.reduce((obj, part) => (obj[part] ??= {}), out);
    if (value === null || value === '' || (typeof value === 'object' && !Object.keys(value).length)) delete at[last];
    else at[last] = value;
  }
  return out;
}

// Le programme qui charge la bibliothèque d'un projet, et que lance « Exécuter » ; '' s'il n'en nomme pas.
export const targetOf = (project) => ((projectInfo(project)?.type || 'exe') === 'exe' ? '' : optionOf(project, 'run.program') || '');

// change : ce qui change, par clé — { 'build.name': 'pilote', 'run.args': null }, null retirant l'option — ou de quoi le calculer,
// avec une fonction qui lit une option par sa clé.
const optionsQueue = new Map();

export function changeOptions(project, change) {
  const set = typeof change === 'function' ? change((key) => optionOf(project, key)) : change;
  if (!set || !Object.keys(set).length) return Promise.resolve();
  underWay.set(project, [...(underWay.get(project) || []), set]);
  const run = async () => {
    try {
      await api.setOptions(project, set);
      await loadState();
    } finally {
      underWay.set(project, underWay.get(project).filter((s) => s !== set));
    }
    scheduleCheck(project, 0);
  };
  const next = (optionsQueue.get(project) || Promise.resolve()).catch(() => {}).then(run);
  optionsQueue.set(project, next);
  return next;
}

// « Nettoyer » : retire ce que les compilations ont écrit dans build/. Rend { removed, kept } : combien de fichiers, et ceux de
// build/bin qui ne sont pas à elles.
export async function cleanProject(project) {
  const res = await api.cleanProject(project);
  if (proj(project).compiled) setCompiled(project, null);
  emit('cleaned', project);
  return res;
}

// Un VI que la bibliothèque du projet exporte, ou n'exporte plus.
export async function setExported(project, vi, exported) {
  await api.setExported(project, vi, exported);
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
  // Le serveur refuse le retrait d'une globale qu'un VI enregistré utilise ou montre sur sa face-avant, ou que la vue web
  // enregistrée lie ; les VI et la vue ouverts et modifiés, eux, ne sont connus que d'ici.
  const user = docs().find((d) => d.project === project && !d.variable(id) && d.usesOf(id));
  if (user) throw new Refusal(`Cette variable globale est encore utilisée par le VI « ${user.name} ».`);
  const shower = docs().find((d) => d.project === project && !d.variable(id) && d.panelItem('g:' + id));
  if (shower) throw new Refusal(`Cette variable globale est encore posée sur la face-avant du VI « ${shower.name} » : retirez-en d'abord son élément.`);
  const page = S.tabs.find((t) => t.kind === 'view' && t.project === project && t.loaded && t.model);
  const g = (projectInfo(project)?.globals || []).find((x) => x.id === id);
  if (page && g) {
    const main = projectInfo(project)?.main;
    const doc = docs().find((d) => d.project === project && !d.cls && d.name === main);
    if (namesGlobal(page.model, g, doc ? doc.variables : page.declared)) throw new Refusal('Cette variable globale est encore liée par l\'IHM du projet : retirez-en d\'abord ses éléments.');
  }
  await queueGlobals(project, (globals) => globals.filter((g) => g.id !== id));
}

// --- Types du projet (0.38) ----------------------------------------------------------------------
// Ses clusters. Comme les globales : chaque modification part aussitôt vers types.json, une écriture après
// l'autre, la liste entière à chaque fois. Un type qui change de nom entraîne tout ce qui le désigne, dans
// les fichiers du projet : comme pour un VI renommé, tout est d'abord enregistré, puis les VI ouverts sont
// relus.
const typesQueue = new Map();

// Les identifiants qu'ont portés les types d'un projet, ou les champs et les valeurs de l'un d'eux (t), depuis que l'éditeur
// est ouvert : celui de ce qui est retiré ne se redonne pas, un nœud, une vue, un autre type le nomment peut-être encore.
export function typeIds(project, t = null) {
  const given = proj(project).typeIds ||= new Map();
  const key = t ? t.id : '';
  if (!given.has(key)) given.set(key, new GivenIds(!t ? 't' : isEnumType(t) ? 'v' : 'f'));
  return given.get(key);
}

function queueTypes(project, compute) {
  const run = async () => {
    const before = projectInfo(project)?.types || [];
    typeIds(project).note(before);
    for (const t of before) typeIds(project, t).note(t.values || t.fields || []);
    const types = compute(before);
    const renamed = types.some((t) => before.some((o) => o.id === t.id && o.name !== t.name));
    // Une classe retirée (0.41) emporte ses membres : leurs onglets se ferment.
    const gone = before.filter((o) => isClassType(o) && !types.some((t) => t.id === o.id)).map((o) => o.name);
    // Un attribut qui change de nom ou de type (0.43) emmène ses accesseurs : le serveur les réécrit, et renomme les nœuds
    // « Méthode » qui les appellent. Tout doit être sur disque d'abord ; les onglets touchés se rouvrent ensuite.
    const touched = types.some((t) => isClassType(t) && before.some((o) => o.id === t.id && o.name === t.name
      && (t.fields || []).some((f) => (o.fields || []).some((g) => g.id === f.id && (g.name !== f.name || g.type !== f.type)))));
    if (renamed || touched) await saveProject(project);
    const res = await api.setTypes(project, types);
    const info = projectInfo(project);
    if (info) info.types = types;
    if (gone.length) {
      const wasActive = S.tabs[S.active];
      S.tabs = S.tabs.filter((d) => !(isDoc(d) && d.project === project && gone.includes(d.cls)));
      S.active = Math.max(0, Math.min(S.tabs.indexOf(wasActive) >= 0 ? S.tabs.indexOf(wasActive) : S.active, S.tabs.length - 1));
      emit('active');
    }
    if (renamed) {
      // Un membre d'une classe renommée (0.41) change de clé : « Ancien:lire » devient « Nouveau:lire ».
      const moved = new Map();
      for (const t of types) {
        const old = before.find((o) => o.id === t.id && o.name !== t.name && isClassType(o));
        if (old) moved.set(old.name, t.name);
      }
      for (let i = 0; i < S.tabs.length; i++) {
        const d = S.tabs[i];
        if (!isDoc(d) || d.project !== project) continue;
        const name = moved.has(d.cls) ? memberKey(moved.get(d.cls), d.member) : d.name;
        S.tabs[i] = await rereadDoc(d, name);
      }
    }
    // Les accesseurs qui ont suivi leur attribut (0.43) : un renommage touche aussi les VI qui les appellent, tous les
    // onglets du projet se rouvrent ; sinon, ceux des accesseurs réécrits.
    const moved = res?.accessors || {};
    const names = moved.renamed || {};
    const rewritten = new Set([...(moved.changed || []), ...Object.values(names)]);
    const all = Object.keys(names).length > 0;
    if (all || rewritten.size) {
      for (let i = 0; i < S.tabs.length; i++) {
        const d = S.tabs[i];
        if (!isDoc(d) || d.project !== project) continue;
        const name = names[d.name] || d.name;
        if (!all && !rewritten.has(name)) continue;
        S.tabs[i] = await rereadDoc(d, name);
      }
      saveSession();
    }
    if (moved.kept?.length) {
      toast(`${moved.kept.map((n) => `« ${n} »`).join(' et ')} n'a pas suivi le nouveau nom de l'attribut : son nom ne finit pas par l'ancien. `
        + 'Renommez-le vous-même, sans quoi il n\'en est plus l\'accesseur.', 'error');
    }
    await loadState();
    if (renamed || all || rewritten.size) emit('active');
    scheduleCheck(project, 0);
  };
  const next = (typesQueue.get(project) || Promise.resolve()).catch(() => {}).then(run);
  typesQueue.set(project, next);
  return next;
}

// compute reçoit la liste des types et rend la nouvelle.
export function changeTypes(project, compute) {
  return queueTypes(project, compute);
}
// Attend que ce qu'on a déjà changé aux types d'un projet soit écrit, ou refusé.
export const typesWritten = (project) => typesQueue.get(project)?.catch(() => {});

// Les types d'un projet, et celui d'un nom donné.
export const projectTypes = (project) => projectInfo(project)?.types || [];
export const projectType = (project, name) => projectTypes(project).find((t) => t.name === name) || null;
// Une énumération (0.39), ou un cluster : les deux sortes de types d'un projet ; une classe depuis la 0.41.
export const isEnumType = (t) => t?.kind === 'enum';
export const isClassType = (t) => t?.kind === 'class';
// Les membres d'une classe (0.41), d'après l'état du projet : [{ name, role, private, description }], et leur clé de VI.
export const classMembers = (project, cls) => projectInfo(project)?.members?.[cls] || [];
export const memberKey = (cls, member) => `${cls}:${member}`;

// La surcharge (0.45) : plusieurs VI, ou plusieurs méthodes d'une classe, de même nom de fonction, que distinguent leurs
// entrées ; plusieurs constructeurs d'une classe. Le nom de fichier (« Mesure (2) ») reste leur clé ; l'éditeur montre le
// nom de la fonction, et, quand il y en a plusieurs, les noms de leurs entrées : « Mesure (brut, gain) ».
export const memberFunction = (m) => (m?.role === 'method' && m.op ? `opérateur ${m.op}` : m?.role === 'method' && m.overload ? m.overload : m?.name ?? '');
export const viFunction = (project, vi) => projectInfo(project)?.fns?.[vi] || vi;
// « Constructeur (2) » donne « Constructeur ».
export const withoutRank = (name) => String(name).replace(/ \(\d+\)$/, '');
// Les VI de même nom de fonction que vi, le sien compris ; vide s'il est seul.
export function viOverloads(project, vi) {
  const info = projectInfo(project);
  const fn = viFunction(project, vi);
  const list = (info?.vis || []).filter((x) => (info.fns?.[x] || x) === fn);
  return list.length > 1 ? list : [];
}
// Les surcharges d'un membre dans sa classe, lui compris : ses méthodes de même nom de fonction, ou ses constructeurs.
export function memberOverloads(project, cls, m) {
  const list = classMembers(project, cls).filter((x) => (m.role === 'constructor' ? x.role === 'constructor'
    : m.role === 'method' && x.role === 'method' && memberFunction(x) === memberFunction(m)));
  return list.length > 1 ? list : [];
}
// Les entrées du VI key, d'après la dernière vérification : leurs noms, « (brut, gain) » ; leurs types, « ([DBL]) », si une
// autre surcharge de group, la liste des clés de ses surcharges, a les mêmes noms. Vide tant que la vérification ne les
// connaît pas.
export function overloadSig(project, key, group = []) {
  const inputs = (k) => proj(project).analysis?.vis?.[k]?.interface?.inputs || null;
  const ins = inputs(key);
  if (!ins) return '';
  const names = (list) => list.map((p) => p.name).join(', ');
  const clash = group.some((other) => other !== key && inputs(other) && names(inputs(other)) === names(ins));
  return `(${clash ? ins.map((p) => typeAbbr(p.type)).join(', ') : names(ins)})`;
}
// Le nom d'un VI tel que l'éditeur le montre, et ce qui distingue ses surcharges ({ name, sig }) ; son nom de fichier
// tant que la vérification n'a pas dit ses entrées.
export function viShown(project, vi) {
  const group = viOverloads(project, vi);
  if (!group.length) return { name: viFunction(project, vi), sig: '' };
  const sig = overloadSig(project, vi, group);
  return sig ? { name: viFunction(project, vi), sig } : { name: vi, sig: '' };
}
export function memberShown(project, cls, m) {
  const base = m.role === 'constructor' ? withoutRank(m.name) : memberFunction(m);
  const group = memberOverloads(project, cls, m).map((x) => memberKey(cls, x.name));
  if (!group.length) return { name: m.role === 'method' ? base : m.name, sig: '' };
  const sig = overloadSig(project, memberKey(cls, m.name), group);
  return sig ? { name: base, sig } : { name: m.name, sig: '' };
}
export const shownText = (s) => (s.sig ? `${s.name} ${s.sig}` : s.name);
// Les VI qu'un nœud de code appelle par leur nom (0.55) : le nom de leur fonction C++ → { params, generic, what }, d'après la
// dernière vérification ; ni les membres de classe, ni le VI « self » lui-même. Les arguments cachés ont leur valeur : on ne
// les écrit pas.
export function viCalls(project, self) {
  const out = new Map();
  const analysis = proj(project).analysis;
  const idents = Object.fromEntries(Object.entries(analysis?.types || {}).map(([name, t]) => [name, t.ident]));
  for (const [key, vi] of Object.entries(analysis?.vis || {})) {
    if (key.includes(':') || key === self) continue;
    const name = vi.callName || vi.funcName;
    if (!name || out.has(name)) continue;
    const ins = vi.interface?.inputs || [];
    const outs = vi.interface?.outputs || [];
    const generic = !!vi.generic;
    const costly = (t) => isGenericType(t.type) || t.type === 'string' || splitType(t.type).rank > 0 || isCluster(t.type);
    const params = [
      ...ins.map((t) => (t.inout ? `${cppType(t.type, idents)}& ` : costly(t) && !t.written ? `const ${cppType(t.type, idents)}& ` : cppType(t.type, idents) + ' ') + t.ident),
      ...outs.filter((t) => !t.inout).map((t) => `${cppType(t.type, idents)}& ${t.ident}`),
    ];
    const types = (vi.instances || []).map((x) => x.cpp);
    out.set(name, {
      params, generic,
      what: generic ? `VI générique « ${key} » : ${name}<float>(…) en ajoute l'instance float${types.length ? ` ; le projet l'emploie avec ${types.join(', ')}` : ''}.`
        : `VI « ${key} »${vi.overloads?.length ? ', une fonction surchargée' : ''}.`,
    });
  }
  return out;
}
// Ce que le module des types sait des énumérations, il le lit ici : les types du projet que l'on regarde. Un projet textuel n'en a
// pas ; chaque liste déroulante de son IHM en est une.
const NO_TYPES = [];
setNamedTypes(() => {
  const project = shownProject();
  if (!isTextProject(project)) return projectTypes(project);
  const page = S.tabs.find((t) => t.kind === 'view' && t.project === project && t.loaded);
  return page ? codeOf(page).types : NO_TYPES;
});

// Ce que la liste « Type » d'une variable propose en plus des types de base : les types du projet. now : le
// type de la variable, dont le nom reste proposé même si le projet ne l'a plus. kind : « cluster » ou « enum »,
// pour n'en proposer qu'une sorte.
// kind : null, tous ; « enum », les énumérations ; « cluster », les clusters ; « class », les classes (0.41) ; « value »,
// ce qui est une valeur (clusters et énumérations) ; « fields », ce qui a des champs (clusters et classes).
export function namedChoices(project, now = null, kind = null) {
  const sort = (t) => (isEnumType(t) ? 'enum' : isClassType(t) ? 'class' : 'cluster');
  const wanted = { enum: ['enum'], cluster: ['cluster'], class: ['class'], value: ['cluster', 'enum'], fields: ['cluster', 'class'] }[kind] || null;
  const types = projectTypes(project).filter((t) => !wanted || wanted.includes(sort(t)));
  const words = { enum: 'énumération', cluster: 'cluster', class: 'classe' };
  const choices = types.map((t) => [t.name, `${t.name} (${words[sort(t)]})`]);
  if (now && !types.some((t) => t.name === now)) choices.push([now, `${now} (${projectType(project, now) ? 'autre sorte de type' : 'type absent du projet'})`]);
  return choices;
}

// Les listes « Type » et « Éléments » (ou « Valeurs » d'un dictionnaire, 0.56) d'une variable de ce projet : les types de
// base, puis ses types nommés. type : celui de la variable, dont le nom reste proposé même si le projet n'a plus ce type.
export function typeNatures(project, type = null) {
  const { base, item } = splitType(type);
  const element = hasItem(base) || base === 'dict' ? splitType(item).base : null;
  return {
    natures: [...BASE_TYPES, ...namedChoices(project, isTypeName(base) ? base : null)],
    items: [...ITEM_TYPES, ...namedChoices(project, isTypeName(element) ? element : null, 'value')],   // pas de file d'objets (0.41)
  };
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
  // Le réglage vaut tout de suite (0.34.1) : cocher « Débogage » puis lancer aussitôt compile dans ce mode,
  // sans attendre la réponse du serveur. Un refus rend l'ancien réglage.
  const before = S.info.settings;
  S.info.settings = { ...before, ...values };
  try {
    const res = await api.settings(values);
    S.info.settings = res.settings;
  } catch (err) {
    S.info.settings = before;
    emit('state');
    throw err;
  }
  emit('state');
}

export { clone };
