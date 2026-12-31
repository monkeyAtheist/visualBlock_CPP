// pathpick.js — choisir sur le disque le chemin qu'attend une entrée (paths.js) : le navigateur de fichiers, réglé pour
// elle. Le petit dossier d'une constante ou d'une variable du diagramme, le bouton « Parcourir… » des propriétés et
// celui d'une commande de la face-avant passent tous par ici.
//
// La valeur écrite est le chemin complet. Un fichier rangé dans le dossier du projet peut s'écrire depuis ce dossier
// (« mesures\essai.csv ») : Filaire exécute le programme dans le dossier du projet, et un chemin relatif part du
// dossier courant. Lancé d'ailleurs, le programme le chercherait ailleurs : la case qui le propose le dit.

import { h } from './util.js';
import { S } from './store.js';
import { api } from './api.js';
import { browse, browseStart } from './workspace.js';
import { joinPath, relativeTo, isAbsolute } from './filebrowser.js';
import { wishText } from './paths.js';
import { kindsOf, WISH_TITLES, WISH_TIPS } from './files.js';
import { pageOf } from './webframe.js';

const STORE = 'filaire.paths';

const TITLES = WISH_TITLES;

// L'entrée d'un menu qui ouvre la boîte.
export const browseLabel = (kind) => (TITLES[kind] || TITLES.any) + '…';

// Ce que dit le petit dossier, selon ce qu'attend l'entrée.
export const BROWSE_TIPS = WISH_TIPS;

function wantsRelative() {
  try {
    return JSON.parse(localStorage.getItem(STORE) || '{}')?.relative === true;
  } catch {
    return false;
  }
}

function keepRelative(on) {
  try {
    localStorage.setItem(STORE, JSON.stringify({ relative: !!on }));
  } catch { /* stockage refusé : rien n'est retenu */ }
}

// Le séparateur des chemins de la machine où tourne Filaire, et le dossier d'un projet : celui de son nom, dans le
// workspace.
export const diskSep = () => (S.info?.platform === 'windows' ? '\\' : '/');
export function projectFolder(project) {
  const root = S.info?.workspace;
  return root && project ? joinPath(root, project, diskSep()) : '';
}

// Le disque du poste, tel que le montre l'explorateur de fichiers d'une face-avant (files.js) : l'outil le lit, comme le ferait
// le programme. Il exécute le VI dans le dossier de son projet : c'est de là que part un chemin relatif.
export function projectDisk(project) {
  const sep = diskSep();
  const here = projectFolder(project);
  return {
    places: async () => ({ places: [], sep, here, box: false }),
    async list(path) {
      const said = String(path ?? '').trim();
      if (!said && sep === '\\') {
        // L'ordinateur : ses lecteurs.
        const { places } = await api.places();
        const drives = places.filter((p) => p.id === 'root').map((p) => ({ name: p.path.replace(/[\\/]$/, ''), mtime: 0 }));
        return { ok: true, path: '', parent: '', top: true, dirs: drives, files: [], truncated: false };
      }
      return api.listFolder(!said ? sep : isAbsolute(said, sep) ? said : said === '.' ? here : joinPath(here, said, sep));
    },
  };
}

// De même les pages que montre un cadre web (webframe.js) : l'outil les donne, d'une adresse à elles.
export const projectFrames = (project) => ({ open: (wish) => api.frame(project, wish) });

// Fait choisir la page d'un cadre web : un fichier, qui remplace ce que dit « value » — une page, une adresse, du HTML. view : le
// dossier de la vue où il est posé, dans celui du projet (« ihm/principale ») ; un fichier de ce dossier s'écrit depuis lui. Un
// chemin relatif s'écrit avec « / » : le même projet s'ouvre sous Windows et ailleurs.
export async function pickPage(project, value = '', view = '') {
  const sep = diskSep();
  const dir = projectFolder(project);
  const home = view && dir ? { name: 'Vue', path: view.split('/').reduce((at, name) => joinPath(at, name, sep), dir) } : null;
  const said = pageOf(value);
  const path = await pickPath(project, { kind: 'open', files: ['Pages|*.html;*.htm;*.svg;*.pdf'] }, said.kind === 'file' ? said.what : '', home);
  return path === null || isAbsolute(path, sep) ? path : path.split(sep).join('/');
}

// Fait choisir le chemin qu'attend « found » ({ kind, files, where }, voir paths.js), pour une valeur du projet
// « project » qui vaut « value ». Rend le texte à écrire dans la valeur, ou null si la boîte est refermée. home : { name, path },
// un dossier d'où ce qu'il contient s'écrit toujours — celui d'une vue, que le programme emporte.
export async function pickPath(project, found, value = '', home = null) {
  const kind = TITLES[found?.kind] ? found.kind : 'any';
  const sep = diskSep();
  const dir = projectFolder(project);
  const from = await browseStart(value, home?.path || dir, sep);
  // Un nom n'est proposé que là où un fichier qui n'existe pas se choisit.
  const name = kind === 'save' || kind === 'any' ? from.name : undefined;

  // Écrire le chemin depuis le dossier du projet : la case garde son réglage d'une fois sur l'autre.
  let redraw = () => {};
  const box = h('input', { type: 'checkbox', 'data-key': 'fb-relative' });
  box.checked = wantsRelative();
  box.addEventListener('change', () => {
    keepRelative(box.checked);
    redraw();
  });
  const relative = dir ? h('label', {
    class: 'fb-check fb-relative',
    title: 'Lancé depuis Filaire, le programme s\'exécute dans le dossier du projet : un chemin relatif s\'y lit. Lancé d\'ailleurs, il part du dossier courant.',
  }, box, h('span', {}, 'Écrire le chemin depuis le dossier du projet')) : null;
  const atHome = (path) => (home ? relativeTo(path, home.path, sep) : null);
  const written = (choice) => {
    const rel = atHome(choice.path) ?? (dir && box.checked ? relativeTo(choice.path, dir, sep) : null);
    return rel === null ? choice.path : rel;
  };

  const picked = await browse({
    title: TITLES[kind],
    subtitle: wishText(found),
    mode: kind,
    filters: (found?.files || []).flatMap((text) => kindsOf(text)),
    start: from.start,
    name,
    purpose: 'path',
    fallback: home?.path || dir,
    places: [home && { id: 'view', ...home }, dir && { id: 'project', name: 'Projet', path: dir }].filter(Boolean),
    note: (choice) => {
      if (atHome(choice.path || choice.dir) !== null) return choice.path ? `Sera écrit : ${written(choice)}. Le programme l'emporte.` : '';
      if (!dir || !box.checked) return '';
      // Tant que rien n'est choisi, c'est le dossier montré qui dit si le chemin partira du projet.
      if (relativeTo(choice.path || choice.dir, dir, sep) === null) return 'Hors du dossier du projet : le chemin complet sera écrit.';
      return choice.path ? `Sera écrit : ${written(choice)}` : 'Dans le projet : le chemin sera écrit depuis son dossier.';
    },
    extra: (again) => {
      redraw = again;
      return relative;
    },
  });
  return picked ? written(picked) : null;
}
