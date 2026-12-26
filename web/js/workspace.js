// workspace.js — boîtes de dialogue du workspace : parcourir le disque (ouvrir ou créer un workspace, importer un
// projet) et ajouter un des projets d'exemple.
//
// Le navigateur ne sait pas parcourir les dossiers de la machine : c'est le serveur local qui les lit (/api/fs/…), et
// le navigateur de fichiers (filebrowser.js) qui les montre. « browse » est ce navigateur branché sur ce serveur :
// c'est par lui que tout l'éditeur fait choisir un fichier ou un dossier.

import { h } from './util.js';
import { api } from './api.js';
import { askForm, nameError } from './dialogs.js';
import { browseFiles, startOf, baseName } from './filebrowser.js';

export { baseName };

// Premier nom libre parmi « base », « base 2 », « base 3 »… (à la casse près, comme les dossiers).
export function freeName(base, taken) {
  const used = new Set(taken.map((n) => n.toLowerCase()));
  if (!used.has(base.toLowerCase())) return base;
  for (let k = 2; ; k++) {
    if (!used.has(`${base} ${k}`.toLowerCase())) return `${base} ${k}`;
  }
}

const plural = (n, one, many) => (n === 1 ? `1 ${one}` : `${n} ${many}`);

// Le disque, pour le navigateur de fichiers. Un refus du serveur (un chemin qui ne mène nulle part, un nom déjà pris)
// arrive comme une réponse ordinaire, { ok: false, error } : ce n'est pas une erreur de l'éditeur.
const disk = {
  list: (path, opts) => api.listFolder(path, opts),
  places: () => api.places(),
  mkdir: async (path, name) => {
    const made = await api.makeFolder(path, name);
    if (!made.ok) throw new Error(made.error);
    return made;
  },
};

// Le navigateur de fichiers, sur le disque de la machine où tourne Filaire. opts : voir browseFiles (filebrowser.js).
export const browse = (opts) => browseFiles(disk, opts);
// D'où le faire partir pour une valeur déjà écrite, sur ce disque : voir startOf (filebrowser.js).
export const browseStart = (value, base, sep) => startOf(disk, value, base, sep);

// Dans ces trois boîtes, un dossier s'ouvre d'un double-clic ; ce que le bouton prend est le dossier sélectionné s'il
// est ce qu'on cherche (un projet, un workspace), sinon le dossier montré.

// Le dossier d'un projet à importer : { path, name }, ou null si la boîte est refermée.
export async function pickProject() {
  const picked = await browse({
    title: 'Importer un projet',
    okLabel: 'Importer ce projet',
    mode: 'folder',
    purpose: 'import',
    marks: true,
    accepts: (dir) => dir.project,
    note: (c) => (c.info.project
      ? `« ${baseName(c.path)} » est un projet Filaire : il sera copié dans le workspace.`
      : 'Choisissez le dossier du projet à importer : celui qui contient son fichier project.json.'),
    check: (c) => (c.info.project ? null : 'Ce dossier ne contient pas de fichier project.json : ce n\'est pas un projet Filaire.'),
  });
  return picked ? { path: picked.path, name: baseName(picked.path) } : null;
}

// Le dossier à ouvrir comme workspace : { path }, ou null.
export async function pickWorkspace() {
  const picked = await browse({
    title: 'Ouvrir un workspace',
    okLabel: 'Ouvrir ce workspace',
    mode: 'folder',
    marks: true,
    accepts: (dir) => dir.workspace,
    note: (c) => (c.info.project ? 'Ce dossier est celui d\'un projet : le workspace est le dossier qui le contient.'
      : c.info.isWorkspace ? 'C\'est le workspace ouvert en ce moment.'
        : c.name ? `« ${c.name} » est un workspace Filaire.`
          : c.info.projects ? `${plural(c.info.projects, 'projet', 'projets')} dans ce dossier.`
            : 'Aucun projet Filaire dans ce dossier : ce sera un workspace vide.'),
    check: (c) => (c.info.project ? 'Ce dossier est celui d\'un projet : remontez d\'un dossier.' : null),
  });
  return picked ? { path: picked.path } : null;
}

// Le dossier d'un workspace à créer — où, et sous quel nom : { path }, ou null.
export async function pickNewWorkspace() {
  const picked = await browse({
    title: 'Nouveau workspace',
    okLabel: 'Créer le workspace',
    mode: 'folder',
    marks: true,
    create: {
      label: 'Nom du nouveau workspace',
      validate: (name, listing) => nameError(name)
        || ([...listing.dirs, ...listing.files].some((e) => e.name.toLowerCase() === name.toLowerCase()) ? 'Ce nom est déjà pris dans ce dossier.' : null),
    },
    note: (c) => (c.name ? `Le workspace sera créé ici : ${c.path}` : 'Le workspace sera un nouveau dossier, créé dans le dossier montré : donnez-lui son nom.'),
  });
  return picked ? { path: picked.path } : null;
}

// Fait choisir un projet d'exemple et le nom qu'il portera dans le workspace.
// taken : noms des projets du workspace. Renvoie { example, name } ou null.
export async function askExample(taken) {
  const { examples } = await api.examples();
  if (!examples.length) return null;
  let chosen = examples[0].name;
  let name = freeName(chosen, taken);
  let edited = false;    // le nom proposé suit l'exemple choisi tant qu'on ne l'a pas retouché
  let error = '';
  return askForm({
    title: 'Ajouter un exemple',
    okLabel: 'Ajouter au workspace',
    wide: true,
    build: (refresh) => [
      h('div', { class: 'example-list', role: 'radiogroup', 'aria-label': 'Projets d\'exemple' }, examples.map((ex) => h('label', {
        class: 'example-row' + (ex.name === chosen ? ' chosen' : ''), dataset: { example: ex.name },
      },
      h('input', {
        type: 'radio', name: 'example', value: ex.name, checked: ex.name === chosen ? true : null, dataset: { key: 'ex-' + ex.name },
        onchange: () => {
          chosen = ex.name;
          if (!edited) name = freeName(chosen, taken);
          error = '';
          refresh();
        },
      }),
      h('span', { class: 'example-name' }, ex.name),
      h('span', { class: 'example-text' }, ex.description || '')))),
      h('label', { class: 'dialog-label' }, h('span', {}, 'Nom du projet dans le workspace'),
        h('input', {
          type: 'text', class: 'field', value: name, spellcheck: 'false', autocomplete: 'off', dataset: { key: 'name' },
          oninput: (e) => {
            name = e.target.value.trim();
            edited = true;
          },
        })),
      h('div', { class: 'field-error', role: 'alert' }, error),
    ],
    submit: () => {
      error = nameError(name) || (taken.some((n) => n.toLowerCase() === name.toLowerCase()) ? 'Un projet porte déjà ce nom.' : '');
      if (error) {
        document.querySelector('.dialog .field-error').textContent = error;
        return undefined;
      }
      return { example: chosen, name };
    },
  });
}
