// workspace.js — boîtes de dialogue du workspace : parcourir le disque (ouvrir ou créer un workspace, importer un
// projet) et ajouter un des projets d'exemple.
//
// Le navigateur ne sait pas parcourir les dossiers de la machine : c'est le serveur local qui les lit (/api/fs/…), et
// le navigateur de fichiers (filebrowser.js) qui les montre. « browse » est ce navigateur branché sur ce serveur :
// c'est par lui que tout l'éditeur fait choisir un fichier ou un dossier.

import { h } from './util.js';
import { api } from './api.js';
import { askForm, nameError } from './dialogs.js';
import { plain } from './toolbox.js';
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

// Fait choisir un projet d'exemple et le nom qu'il portera dans le workspace : à gauche les noms, avec une recherche qui lit
// aussi les descriptions ; à droite, ce que fait celui qui est choisi. Le clavier ne quitte pas la recherche : ses flèches
// changent d'exemple, Entrée l'ajoute, comme un double clic. taken : noms des projets du workspace. Renvoie { example, name }
// ou null.
export async function askExample(taken) {
  const { examples } = await api.examples();
  if (!examples.length) return null;
  let chosen = null;
  let edited = false;    // le nom proposé suit l'exemple choisi tant qu'on ne l'a pas retouché
  const name = h('input', {
    type: 'text', class: 'field', spellcheck: 'false', autocomplete: 'off', dataset: { key: 'name' },
    oninput: () => {
      edited = true;
    },
  });
  const about = h('div', { class: 'example-about', 'aria-live': 'polite' });
  const none = h('p', { class: 'empty-note', hidden: true }, 'Aucun exemple ne correspond.');
  const error = h('div', { class: 'field-error', role: 'alert' });
  const rows = examples.map((ex) => {
    const row = { ex, said: plain(`${ex.name} ${ex.description || ''}`) };
    row.radio = h('input', { type: 'radio', name: 'example', value: ex.name, onchange: () => choose(row) });
    row.root = h('label', {
      class: 'example-row', dataset: { example: ex.name }, ondblclick: (e) => e.currentTarget.closest('form').requestSubmit(),
    }, row.radio, h('span', { class: 'example-name' }, ex.name));
    return row;
  });
  const choose = (row) => {
    chosen = row;
    for (const r of rows) r.root.classList.toggle('chosen', r === row);
    if (row) row.radio.checked = true;
    about.replaceChildren(...(row ? [h('h4', {}, row.ex.name), h('p', {}, row.ex.description || 'Sans description.')] : []));
    if (!edited) name.value = row ? freeName(row.ex.name, taken) : '';
    error.textContent = '';
    row?.root.scrollIntoView({ block: 'nearest' });
  };
  const shown = () => rows.filter((r) => !r.root.hidden);
  // Chaque mot compte, où qu'il soit. L'exemple choisi le reste tant que la recherche le montre ; sinon, le premier dont le
  // nom répond, ou à défaut le premier de la liste.
  const filter = () => {
    const words = plain(search.value).split(/\s+/).filter(Boolean);
    for (const r of rows) r.root.hidden = !words.every((w) => r.said.includes(w));
    const left = shown();
    none.hidden = left.length > 0;
    choose(left.includes(chosen) ? chosen : left.find((r) => words.every((w) => plain(r.ex.name).includes(w))) || left[0] || null);
  };
  const search = h('input', {
    type: 'search', class: 'field', placeholder: 'Rechercher un exemple', 'aria-label': 'Rechercher un exemple', spellcheck: 'false', autocomplete: 'off',
    dataset: { key: 'search' }, oninput: filter,
    onkeydown: (e) => {
      if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
      e.preventDefault();
      const left = shown();
      const next = left[left.indexOf(chosen) + (e.key === 'ArrowDown' ? 1 : -1)];
      if (next) choose(next);
    },
  });
  choose(rows[0]);
  return askForm({
    title: 'Ajouter un exemple',
    okLabel: 'Ajouter au workspace',
    wide: true,
    build: () => [
      h('div', { class: 'example-pick' }, search,
        h('div', { class: 'example-list', role: 'radiogroup', 'aria-label': 'Projets d\'exemple' }, rows.map((r) => r.root), none), about),
      h('label', { class: 'dialog-label' }, h('span', {}, 'Nom du projet dans le workspace'), name),
      error,
    ],
    submit: () => {
      const said = name.value.trim();
      error.textContent = !chosen ? 'Choisissez un exemple.'
        : nameError(said) || (taken.some((n) => n.toLowerCase() === said.toLowerCase()) ? 'Un projet porte déjà ce nom.' : '');
      return error.textContent ? undefined : { example: chosen.ex.name, name: said };
    },
  });
}
