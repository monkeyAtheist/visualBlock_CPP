// workspace.js — boîtes de dialogue du workspace : choisir un dossier du disque (ouvrir ou créer un
// workspace, importer un projet) et ajouter un des projets d'exemple.
//
// Le navigateur ne sait pas parcourir les dossiers de la machine : c'est le serveur local qui les
// liste (/api/fs/list), et la boîte ci-dessous qui les montre.

import { h } from './util.js';
import { api } from './api.js';
import { askForm, nameError } from './dialogs.js';

// Premier nom libre parmi « base », « base 2 », « base 3 »… (à la casse près, comme les dossiers).
export function freeName(base, taken) {
  const used = new Set(taken.map((n) => n.toLowerCase()));
  if (!used.has(base.toLowerCase())) return base;
  for (let k = 2; ; k++) {
    if (!used.has(`${base} ${k}`.toLowerCase())) return `${base} ${k}`;
  }
}

// Dernier élément d'un chemin, et chemin d'un sous-dossier : le séparateur est celui du chemin reçu.
const sepOf = (path) => (path.includes('\\') ? '\\' : '/');
export const baseName = (path) => path.split(/[\\/]/).filter(Boolean).pop() || path;
const child = (path, name) => (path.endsWith(sepOf(path)) ? path + name : path + sepOf(path) + name);

const plural = (n, one, many) => (n === 1 ? `1 ${one}` : `${n} ${many}`);

// Fait choisir un dossier en le parcourant. Le dossier affiché est le dossier choisi.
//   mode 'workspace' : le dossier à ouvrir comme workspace              -> { path }
//   mode 'create'    : le dossier où créer un workspace, et son nom     -> { path } (le nouveau dossier)
//   mode 'project'   : le dossier d'un projet à importer                -> { path, name }
// Renvoie null si la boîte est refermée sans choix.
export async function pickFolder({ title, okLabel, mode, start = '' }) {
  let listing = null;
  let error = '';
  let name = '';
  let typed = null;      // chemin en cours de saisie, tant qu'il n'est pas validé
  listing = await api.listFolder(start);
  if (!listing.ok) listing = await api.listFolder('');   // le dossier de départ n'existe plus : celui qui contient le workspace

  return askForm({
    title,
    okLabel,
    wide: true,
    build: (refresh) => {
      const go = async (path) => {
        try {
          const next = await api.listFolder(path);
          if (next.ok) {
            listing = next;
            typed = null;
          }
          error = next.ok ? '' : next.error;
        } catch (err) {
          error = err.message;
        }
        refresh();
      };
      const pathInput = h('input', {
        type: 'text', class: 'field', value: typed ?? listing.path, spellcheck: 'false', autocomplete: 'off',
        dataset: { key: 'path' }, 'aria-label': 'Chemin du dossier',
        oninput: (e) => {
          typed = e.target.value;
        },
        onkeydown: (e) => {
          if (e.key !== 'Enter') return;
          e.preventDefault();   // Entrée ouvre le chemin saisi : elle ne valide pas la boîte
          go(e.target.value);
        },
      });
      const shortcut = (label, path, tip) => h('button', {
        type: 'button', class: 'mini', title: tip, disabled: path ? null : true, onclick: () => go(path),
      }, label);
      const rows = listing.dirs.map((d) => h('button', {
        type: 'button', class: 'folder-row' + (d.project || d.workspace ? ' is-known' : ''), dataset: { name: d.name },
        title: d.project ? 'Dossier d\'un projet Filaire' : d.workspace ? 'Workspace Filaire' : 'Ouvrir ce dossier',
        onclick: () => go(child(listing.path, d.name)),
      },
      h('span', { class: 'folder-mark', 'aria-hidden': 'true' }, d.project ? '▣' : '▸'),
      h('span', { class: 'folder-name' }, d.name),
      d.project ? h('span', { class: 'folder-tag' }, 'projet') : d.workspace ? h('span', { class: 'folder-tag' }, 'workspace') : null));

      let note;
      if (mode === 'workspace') {
        note = listing.isProject
          ? 'Ce dossier est celui d\'un projet : le workspace est le dossier qui le contient.'
          : listing.isWorkspace ? 'C\'est le workspace ouvert en ce moment.'
            : listing.projects ? `${plural(listing.projects, 'projet', 'projets')} dans ce dossier.`
              : 'Aucun projet Filaire dans ce dossier : ce sera un workspace vide.';
      } else if (mode === 'project') {
        note = listing.isProject
          ? `« ${baseName(listing.path)} » est un projet Filaire : il sera copié dans le workspace.`
          : 'Entrez dans le dossier du projet à importer : celui qui contient son fichier project.json.';
      } else {
        note = name ? `Le workspace sera créé ici : ${child(listing.path, name)}` : 'Le workspace sera créé dans le dossier affiché.';
      }

      return [
        h('div', { class: 'folder-path' }, pathInput,
          h('button', { type: 'button', class: 'mini', title: 'Ouvrir le chemin saisi', onclick: () => go(pathInput.value) }, 'Aller')),
        h('div', { class: 'folder-jumps' },
          shortcut('Dossier parent', listing.parent, 'Remonter d\'un dossier'),
          shortcut('Dossier personnel', listing.home, listing.home),
          listing.roots.length > 1 || listing.roots[0] !== '/' ? listing.roots.map((r) => shortcut(r.replace(/\\$/, ''), r, 'Lecteur ' + r)) : null),
        h('div', { class: 'folder-list scroll', role: 'list' },
          rows.length ? rows : h('div', { class: 'empty-note' }, 'Ce dossier ne contient aucun sous-dossier.'),
          listing.truncated ? h('div', { class: 'empty-note' }, 'Liste tronquée : saisissez le chemin ci-dessus pour aller plus loin.') : null),
        mode === 'create' ? h('label', { class: 'dialog-label folder-new' }, h('span', {}, 'Nom du nouveau workspace (ce sera le nom de son dossier)'),
          h('input', {
            type: 'text', class: 'field', value: name, spellcheck: 'false', autocomplete: 'off', dataset: { key: 'name' },
            oninput: (e) => {
              name = e.target.value.trim();
            },
            onchange: () => refresh(),
          })) : null,
        h('p', { class: 'dialog-text folder-note' }, note),
        h('div', { class: 'field-error', role: 'alert' }, error),
      ];
    },
    submit: () => {
      const fail = (message) => {
        error = message;
        document.querySelector('.dialog .field-error').textContent = message;
        return undefined;
      };
      if (mode === 'workspace') {
        if (listing.isProject) return fail('Ce dossier est celui d\'un projet : remontez d\'un dossier.');
        return { path: listing.path };
      }
      if (mode === 'project') {
        if (!listing.isProject) return fail('Ce dossier ne contient pas de fichier project.json : ce n\'est pas un projet Filaire.');
        return { path: listing.path, name: baseName(listing.path) };
      }
      const problem = nameError(name);
      if (problem) return fail(problem);
      if (listing.dirs.some((d) => d.name.toLowerCase() === name.toLowerCase())) return fail('Un dossier porte déjà ce nom ici.');
      return { path: child(listing.path, name) };
    },
  });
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
