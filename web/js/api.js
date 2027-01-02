// api.js — appels à l'API locale de Filaire.
// Chaque requête porte le jeton que le serveur a inscrit dans la page au chargement.

const token = document.querySelector('meta[name="filaire-token"]')?.content || '';

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function request(method, path, body) {
  let res;
  try {
    res = await fetch(path, {
      method,
      headers: body === undefined
        ? { 'X-Filaire-Token': token }
        : { 'X-Filaire-Token': token, 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError('Connexion à Filaire perdue. Relancez le programme filaire, puis rechargez cette page.', 0);
  }
  let data = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }
  if (!res.ok) throw new ApiError(data?.error || `Erreur ${res.status}`, res.status);
  return data;
}

const q = (params) => new URLSearchParams(params).toString();

// Une requête dont le corps, ou la réponse, n'est pas du JSON : des octets (un fichier de la vue web).
async function raw(method, path, bytes) {
  let res;
  try {
    res = await fetch(path, {
      method,
      headers: bytes === undefined ? { 'X-Filaire-Token': token } : { 'X-Filaire-Token': token, 'Content-Type': 'application/octet-stream' },
      body: bytes,
    });
  } catch {
    throw new ApiError('Connexion à Filaire perdue. Relancez le programme filaire, puis rechargez cette page.', 0);
  }
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new ApiError(data?.error || `Erreur ${res.status}`, res.status);
  }
  return res;
}

export const api = {
  state: () => request('GET', '/api/state'),
  blocks: (project) => request('GET', '/api/blocks?' + q({ project })),
  elements: () => request('GET', '/api/elements'),   // la table des éléments d'une IHM (resources/ihm.elements.json)
  vi: (project, vi) => request('GET', '/api/vi?' + q({ project, vi })),
  saveVi: (project, vi, data) => request('POST', '/api/vi/save', { project, vi, data }),
  createVi: (project, vi, role = 'method') => request('POST', '/api/vi/create', { project, vi, role }),   // role : celui d'un membre de classe (0.41)
  // Le getter (kind « get ») ou le setter (« set ») d'un attribut d'une classe (0.43) ; la réponse dit son nom.
  createAccessor: (project, cls, field, kind) => request('POST', '/api/class/accessor', { project, cls, field, kind }),
  createOverride: (project, cls, method) => request('POST', '/api/class/override', { project, cls, method }),
  // Une surcharge du VI ou de la méthode, un autre constructeur (0.45) ; la réponse dit sa clé.
  createOverload: (project, vi) => request('POST', '/api/vi/overload', { project, vi }),
  createOperator: (project, cls, op) => request('POST', '/api/class/operator', { project, cls, op }),   // 0.46
  deleteVi: (project, vi) => request('POST', '/api/vi/delete', { project, vi }),
  renameVi: (project, vi, newName) => request('POST', '/api/vi/rename', { project, vi, newName }),
  duplicateVi: (project, vi, newName) => request('POST', '/api/vi/duplicate', { project, vi, newName }),
  // kind : « cpp » ou « c » pour un projet textuel, qui produit ce que dit output ; rien pour un projet à diagrammes.
  createProject: (name, kind = '', output = 'exe', ihm = false) => request('POST', '/api/project/create', kind ? { name, kind, output, ihm } : { name }),
  renameProject: (project, newName) => request('POST', '/api/project/rename', { project, newName }),
  duplicateProject: (project, newName) => request('POST', '/api/project/duplicate', { project, newName }),
  deleteProject: (project) => request('POST', '/api/project/delete', { project }),
  setActiveProject: (project) => request('POST', '/api/project/active', { project }),
  examples: () => request('GET', '/api/examples'),
  addExample: (example, name) => request('POST', '/api/project/example', { example, name }),
  importProject: (path, name) => request('POST', '/api/project/import', { path, name }),
  // Le disque, pour le navigateur de fichiers : le contenu d'un dossier (marks : y reconnaître projets et workspaces ;
  // hidden : montrer aussi ce que le système cache), les emplacements d'où partir, un nouveau dossier.
  listFolder: (path, { marks = false, hidden = false } = {}) => request('GET', '/api/fs/list?' + q({ path: path || '', marks: marks ? '1' : '0', hidden: hidden ? '1' : '0' })),
  places: () => request('GET', '/api/fs/places'),
  makeFolder: (path, name) => request('POST', '/api/fs/mkdir', { path, name }),
  openWorkspace: (path, create) => request('POST', '/api/workspace/open', { path, create: !!create }),
  reveal: (what, project) => request('POST', '/api/reveal', { what, project }),
  setMain: (project, vi) => request('POST', '/api/project/main', { project, vi }),
  setOutput: (project, type) => request('POST', '/api/project/output', { project, type }),   // programme, DLL ou bibliothèque statique
  setExported: (project, vi, exported) => request('POST', '/api/project/export', { project, vi, exported }),
  setStandard: (project, standard) => request('POST', '/api/project/standard', { project, standard }),   // norme du C++ (0.28)
  // L'IHM du programme : « none », « panel » (la face-avant du VI principal) ou « web » (la vue web) ; le dossier de la vue.
  setIhm: (project, kind) => request('POST', '/api/project/ihm', { project, kind }),
  setGlobals: (project, globals) => request('POST', '/api/project/globals', { project, globals }),
  // Instruments (0.30) : la bibliothèque des profils, et la console.
  instruments: () => request('GET', '/api/instruments'),
  saveInstrument: (workspace, profile, replace = false) => request('POST', '/api/instruments/save', { workspace, profile, replace }),
  deleteInstrument: (workspace, id) => request('POST', '/api/instruments/delete', { workspace, id }),
  instrumentConsole: (workspace, action, data = {}) => request('POST', '/api/instruments/console/' + action, { ...data, workspace }),
  setMacros: (project, macros) => request('POST', '/api/project/macros', { project, macros }),   // 0.25
  setTypes: (project, types) => request('POST', '/api/project/types', { project, types }),       // 0.38
  // Les bibliothèques (0.49) : une page chacune, sa définition et son en-tête.
  library: (project, name) => request('GET', '/api/library?' + q({ project, name })),
  checkLibrary: (project, name, definition, header) => request('POST', '/api/library/check', { project, name, definition, header }),
  saveLibrary: (project, name, definition, header) => request('POST', '/api/library/save', header === undefined ? { project, name, definition } : { project, name, definition, header }),
  createLibrary: (project, name, file) => request('POST', '/api/library/create', { project, name, file }),
  deleteLibrary: (project, name) => request('POST', '/api/library/delete', { project, name }),
  // Les fichiers C et C++ libres (code/) : leur texte, et l'empreinte du fichier, à rendre pour l'enregistrer.
  code: (project, name) => request('GET', '/api/code?' + q({ project, name })),
  saveCode: (project, name, text, digest) => request('POST', '/api/code/save', { project, name, text, digest }),
  createCode: (project, name, text) => request('POST', '/api/code/create', { project, name, text }),   // text absent : un modèle
  renameCode: (project, name, newName, folder = false) => request('POST', '/api/code/rename', { project, name, newName, folder }),   // un fichier, ou un dossier
  deleteCode: (project, name, folder = false) => request('POST', '/api/code/delete', { project, name, folder }),
  createCodeFolder: (project, name) => request('POST', '/api/code/folder', { project, name }),
  excludeCode: (project, name, excluded) => request('POST', '/api/code/exclude', { project, name, excluded }),   // hors du programme (projet textuel)
  codeTexts: (project) => request('GET', '/api/code/texts?' + q({ project })),   // tous les textes d'un projet, pour y chercher
  // view : le modèle de la vue web, ouvert et pas encore enregistré.
  check: (project, overrides, view, texts) => request('POST', '/api/check', { project, overrides, ...(view ? { view } : {}), ...(texts ? { texts } : {}) }),
  // La vue web d'un projet, pour son éditeur : son modèle et l'empreinte de son fichier, à rendre pour l'enregistrer ; la
  // page écrite à la main, créée si elle manque ; une image ajoutée à son dossier (ses octets, tels quels) ; un texte de son
  // dossier — sa feuille de style, son script, sa page — et son empreinte (force : l'écrire même s'il a changé depuis).
  view: (project) => request('GET', '/api/view?' + q({ project })),
  saveView: (project, model, digest) => request('POST', '/api/view/save', { project, model, digest }),
  viewPage: (project) => request('POST', '/api/view/page', { project }),
  viewFile: (project, name) => raw('GET', '/api/view/file?' + q({ project, name })).then((res) => res.blob()),
  addViewFile: (project, name, bytes) => raw('POST', '/api/view/file?' + q({ project, name }), bytes).then((res) => res.json()),
  viewText: (project, name) => request('GET', '/api/view/text?' + q({ project, name })),
  saveViewText: (project, name, text, digest, force = false) => request('POST', '/api/view/text', { project, name, text, digest, force }),
  // L'aperçu de la vue : ce que le programme servirait, avec ce qui n'est pas enregistré — les VI (overrides), le modèle
  // (view), les textes de la vue (texts : nom -> texte). Rend l'adresse où l'outil le sert, et ce que la page saura de la vue.
  viewPreview: (project, overrides, view, texts) => request('POST', '/api/view/preview', { project, overrides, view, texts }),
  // « Mes éléments », ceux que l'utilisateur garde dans son workspace (ownelements.js) : tous, leurs images réduites à leurs tailles ;
  // l'un d'eux, entier, et l'empreinte de son fichier, à rendre pour l'enregistrer ; was : le nom de celui qu'il remplace.
  ownElements: () => request('GET', '/api/own'),
  ownElement: (name) => request('GET', '/api/own/element?' + q({ name })),
  saveOwnElement: (element, was = '', digest = '') => request('POST', '/api/own/save', { element, was, digest }),
  deleteOwnElement: (name) => request('POST', '/api/own/delete', { name }),
  // La page d'un cadre web (webframe.js) : { frame, path, stamp }, un fichier ; { frame, text }, du HTML ; preview : la clé de
  // l'aperçu d'une vue, dont elle est un fichier. Rend l'adresse où l'outil la donne.
  frame: (project, wish) => request('POST', '/api/frame', { ...wish, project }),
  // values (0.20) : l'expression C++ de chaque valeur du VI, pour la fiche d'un fil.
  codegen: (project, vi, overrides, values = false) => request('POST', '/api/codegen', { project, vi, overrides, values }),
  codegenGlobals: (project, overrides) => request('POST', '/api/codegen', { project, globals: true, overrides }),
  codegenMacros: (project, overrides) => request('POST', '/api/codegen', { project, macros: true, overrides }),
  codegenTypes: (project, overrides) => request('POST', '/api/codegen', { project, types: true, overrides }),
  build: (params) => request('POST', '/api/build', params),
  // Les options d'un projet : en changer (une valeur par clé, null pour la retirer) ; où il en est (ce qu'il produit, ce
  // qu'« Exécuter » lancerait, ce qui manque à ses options, et les lignes de commande d'un mode si on les demande) ; retirer ce que
  // ses compilations ont écrit.
  setOptions: (project, set) => request('POST', '/api/project/options', { project, set }),
  projectReport: (project, commands = null) => request('GET', '/api/project/options?' + q(commands === null ? { project } : { project, commands: '1', debug: commands ? '1' : '0' })),
  cleanProject: (project) => request('POST', '/api/project/clean', { project }),
  // La face-avant (0.59) : exécuter un VI seul, lire ce qui a changé sur elle, régler une commande.
  faceRun: (params) => request('POST', '/api/face/run', params),
  faceState: (since) => request('GET', '/api/face/state?' + q({ since })),
  faceSet: (message) => request('POST', '/api/face/set', message),
  // Les pixels de l'image que porte une variable du VI exécuté, k fois plus petite : des octets (pictureOf, elements.js).
  facePicture: async (id, k) => (await raw('GET', '/api/face/picture?' + q({ id, k }))).arrayBuffer(),
  faceAnswer: (message) => request('POST', '/api/face/answer', message),
  job: (since) => request('GET', '/api/job?' + q({ since })),
  // Le débogage (docs/debogage.md) : les points d'arrêt et les sondes d'un projet ; où en est le programme (la réponse attend un
  // changement) ; lui dire de continuer, d'attendre, d'avancer ; ce qui est passé dans un fil.
  debugMarks: (project) => request('GET', '/api/debug/marks?' + q({ project })),
  saveDebugMarks: (project, { breaks, probes }) => request('POST', '/api/debug/marks', { project, breaks, probes }),
  debugState: (since) => request('GET', '/api/debug/state?' + q({ since })),
  debugDo: (what, thread) => request('POST', '/api/debug/do', { what, thread }),
  debugValue: (where) => request('POST', '/api/debug/value', where),
  stopJob: () => request('POST', '/api/job/stop', {}),
  jobInput: (text, eof = false) => request('POST', '/api/job/input', { text, eof }),
  settings: (values) => request('POST', '/api/settings', values),
  prefs: (values) => request('POST', '/api/prefs', values),
  // Les extraits de code de l'utilisateur, et ce que retiennent les champs d'un en-tête de fichier : à lui, dans tous ses projets.
  snippets: () => request('GET', '/api/snippets'),
  saveSnippet: (snippet, was = '') => request('POST', '/api/snippets/save', { snippet, was }),   // was : celui qu'il remplace
  deleteSnippet: (name) => request('POST', '/api/snippets/delete', { name }),
  keepValues: (values) => request('POST', '/api/snippets/values', { values }),
  refreshToolchains: () => request('POST', '/api/toolchains/refresh', {}),
};
