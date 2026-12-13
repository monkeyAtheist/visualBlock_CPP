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

export const api = {
  state: () => request('GET', '/api/state'),
  blocks: (project) => request('GET', '/api/blocks?' + q({ project })),
  vi: (project, vi) => request('GET', '/api/vi?' + q({ project, vi })),
  saveVi: (project, vi, data) => request('POST', '/api/vi/save', { project, vi, data }),
  createVi: (project, vi) => request('POST', '/api/vi/create', { project, vi }),
  deleteVi: (project, vi) => request('POST', '/api/vi/delete', { project, vi }),
  renameVi: (project, vi, newName) => request('POST', '/api/vi/rename', { project, vi, newName }),
  duplicateVi: (project, vi, newName) => request('POST', '/api/vi/duplicate', { project, vi, newName }),
  createProject: (name) => request('POST', '/api/project/create', { name }),
  renameProject: (project, newName) => request('POST', '/api/project/rename', { project, newName }),
  duplicateProject: (project, newName) => request('POST', '/api/project/duplicate', { project, newName }),
  deleteProject: (project) => request('POST', '/api/project/delete', { project }),
  setActiveProject: (project) => request('POST', '/api/project/active', { project }),
  examples: () => request('GET', '/api/examples'),
  addExample: (example, name) => request('POST', '/api/project/example', { example, name }),
  importProject: (path, name) => request('POST', '/api/project/import', { path, name }),
  listFolder: (path) => request('GET', '/api/fs/list?' + q({ path: path || '' })),
  openWorkspace: (path, create) => request('POST', '/api/workspace/open', { path, create: !!create }),
  reveal: (what, project) => request('POST', '/api/reveal', { what, project }),
  setMain: (project, vi) => request('POST', '/api/project/main', { project, vi }),
  setStandard: (project, standard) => request('POST', '/api/project/standard', { project, standard }),   // norme du C++ (0.28)
  setGlobals: (project, globals) => request('POST', '/api/project/globals', { project, globals }),
  setMacros: (project, macros) => request('POST', '/api/project/macros', { project, macros }),   // 0.25
  check: (project, overrides) => request('POST', '/api/check', { project, overrides }),
  // values (0.20) : l'expression C++ de chaque valeur du VI, pour la fiche d'un fil.
  codegen: (project, vi, overrides, values = false) => request('POST', '/api/codegen', { project, vi, overrides, values }),
  codegenGlobals: (project, overrides) => request('POST', '/api/codegen', { project, globals: true, overrides }),
  codegenMacros: (project, overrides) => request('POST', '/api/codegen', { project, macros: true, overrides }),
  build: (params) => request('POST', '/api/build', params),
  job: (since) => request('GET', '/api/job?' + q({ since })),
  stopJob: () => request('POST', '/api/job/stop', {}),
  jobInput: (text, eof = false) => request('POST', '/api/job/input', { text, eof }),
  settings: (values) => request('POST', '/api/settings', values),
  refreshToolchains: () => request('POST', '/api/toolchains/refresh', {}),
};
