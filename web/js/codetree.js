// codetree.js — les fichiers C et C++ d'un projet (son dossier code/) dans l'arborescence : ses dossiers, ses fichiers, leurs
// menus, et ce qui les crée, les range, les laisse hors du programme.
//
// Un projet textuel n'a qu'eux : ils sont directement sous sa ligne. Dans un projet à diagrammes, ils suivent ses
// bibliothèques, et un en-tête montre ses fonctions, qui se glissent sur un diagramme comme des blocs. Un fichier, un dossier
// se glissent sur un autre dossier, ou sur la ligne du projet, pour y aller.

import { h } from './util.js';
import {
  S, proj, projectFiles, projectFolders, isTextProject, openFile, openView, createFiles, createFolder, renameFile, deleteFile, setExcluded, reveal, reportError,
} from './store.js';
import { showMenu, askText, askConfirm, askForm, dialogField, toast } from './dialogs.js';
import { icon } from './icons.js';
import { ask } from './ask.js';
import { SKELETONS, skeletonFiles, extensionOf, folderOf, lastPart, isHeaderName, isSourceName } from './skeletons.js';
import { entryAt, insertion } from './libcall.js';
import { fileHeader, shortDate } from './snippets.js';
import { keptValues, ownEntries, snippetsRead } from './ownsnippets.js';

const DRAG = 'application/x-filaire-fichier';
const run = (promise) => Promise.resolve(promise).catch(reportError);
const same = (a, b) => a.toLowerCase() === b.toLowerCase();
const join = (folder, name) => (folder ? folder + '/' + name : name);

// Ce qu'un projet textuel prend de plus : ce qui accompagne des sources, et que l'éditeur ouvre.
const TEXTS = ['.hh', '.inl', '.ipp', '.tpp', '.inc', '.txt', '.md', '.json', '.csv', '.tsv', '.ini', '.cfg', '.conf', '.toml', '.yaml', '.yml', '.xml', '.html', '.css', '.js',
  '.py', '.lua', '.sh', '.bat', '.cmake', '.def', '.rc', '.glsl', '.vert', '.frag', '.sql', '.log'];
const CODE = ['.c', '.cc', '.cpp', '.cxx', '.h', '.hpp', '.hxx'];
const known = (project, name) => (isTextProject(project) ? [...CODE, ...TEXTS] : CODE).some((e) => name.toLowerCase().endsWith(e))
  || (isTextProject(project) && /^(makefile|readme|license|lisezmoi|licence)$/i.test(name));

// Ce qui ne va pas dans un nom, avant de le demander à l'outil, qui a le dernier mot. except : le nom qu'il avait.
function pathError(project, path, except = '') {
  if (!path) return 'Saisissez un nom.';
  const parts = path.split('/');
  if (parts.some((p) => !p)) return 'Un dossier a un nom : « capteurs/sonde.cpp ».';
  const text = isTextProject(project);
  if (parts.some((p) => !(text ? /^[A-Za-z0-9_][A-Za-z0-9_.-]*$/ : /^[A-Za-z_][A-Za-z0-9_.-]*$/).test(p)) || path.length > 200) {
    return 'Des lettres sans accent, des chiffres, « _ », « - » ou « . », une lettre d\'abord ; « / » entre un dossier et ce qu\'il contient.';
  }
  const taken = [...projectFiles(project), ...projectFolders(project)].some((f) => f.name !== except && same(f.name, path));
  return taken ? 'Le projet a déjà un fichier ou un dossier de ce nom.' : null;
}

function fileNameError(project, path, except = '') {
  if (path && !known(project, lastPart(path))) return isTextProject(project) ? 'Il faut une extension : .cpp, .c, .h, ou celle d\'un texte (.txt, .md, .csv…).' : 'Il faut une extension : .cpp, .c ou .h.';
  return pathError(project, path, except);
}

// Ce qu'un extrait de l'utilisateur, pris comme modèle, écrit dans un fichier neuf : ses champs à leur valeur d'office.
function snippetText(project, entry, path) {
  const kinds = projectFiles(project).map((f) => f.kind);
  const c = extensionOf(path) === 'c' || (isHeaderName(path) && kinds.includes('c') && !kinds.includes('cpp'));
  const live = entryAt(entry, { file: path, project, c, text: '', at: 0, date: new Date(), kept: keptValues() });
  return insertion('', 0, 0, live)[0].text;
}

// Le fichier, son en-tête au-dessus : au nom que retient la fiche « En-tête de fichier ».
const withHeader = ({ name, text = isHeaderName(name) ? '#pragma once\n\n' : '' }) => ({
  name, text: `${fileHeader({ ...keptValues(), date: shortDate(new Date()), version: '1.0.0', description: 'Création' })}\n${text}`,
});
let headed = false;       // la case, comme on l'a laissée

// Un fichier neuf, d'après un modèle ; un en-tête et sa source peuvent naître ensemble. folder : où il va, d'abord.
export async function newFile(project, folder = '') {
  const text = isTextProject(project);
  await snippetsRead().catch(() => {});      // sans ses extraits, les modèles de l'outil
  const own = ownEntries();
  let model = '';
  const at = folder ? folder + '/' : '';
  const name = h('input', {
    type: 'text', class: 'field', value: at, spellcheck: 'false', autocomplete: 'off', placeholder: text ? 'capteurs/sonde.cpp' : 'outils.cpp', dataset: { key: 'nf-name' },
  });
  const message = h('div', { class: 'field-error', role: 'alert' });
  const result = h('div', { class: 'insp-hint', dataset: { key: 'nf-files' } });
  const made = () => {
    let path = name.value.trim().replace(/\\/g, '/');
    // Un modèle qui écrit une source ou une paire se contente d'un nom : « sonde » donne sonde.h et sonde.cpp.
    if (model && path && !path.endsWith('/') && !extensionOf(path)) path += projectFiles(project).some((f) => f.kind === 'c') && !projectFiles(project).some((f) => f.kind === 'cpp') ? '.c' : '.cpp';
    if (!path) return [];
    const kept = model.startsWith('own:') ? own[Number(model.slice(4))] : null;
    const files = kept ? [{ name: path, text: path.endsWith('/') ? '' : snippetText(project, kept, path) }] : skeletonFiles(model, path);
    return files.map((f) => (headed && CODE.includes('.' + extensionOf(f.name)) ? withHeader(f) : f));
  };
  const show = () => {
    message.textContent = '';
    const files = model && !name.value.trim().endsWith('/') ? made() : [];
    result.textContent = files.length ? 'Écrira ' + files.map((f) => f.name).join(' et ') + '.' : '';
  };
  name.addEventListener('input', show);
  const choice = h('select', {
    class: 'field', dataset: { key: 'nf-model' },
    onchange: (e) => {
      model = e.target.value;
      show();
    },
  }, SKELETONS.filter((k) => text || !/main/.test(k.id)).map((k) => h('option', { value: k.id }, k.label)),
  own.length ? h('optgroup', { label: 'Mes extraits' }, own.map((e, k) => h('option', { value: `own:${k}` }, e.name))) : null);
  const head = h('input', { type: 'checkbox', 'data-key': 'nf-head', onchange: (e) => {
    headed = e.target.checked;
  } });
  head.checked = headed;
  const by = [keptValues().auteur, (keptValues().societe || '').split('\n')[0]].filter(Boolean).join(', ');
  const files = await askForm({
    title: 'Nouveau fichier C/C++',
    okLabel: 'Créer',
    build: () => [
      dialogField('Nom', name, ask(text ? 'Avec son dossier s\'il en a un : « capteurs/sonde.cpp ». Un modèle se passe de l\'extension : « sonde » lui suffit.'
        : '« outils.cpp », « outils.c », ou « outils.h », dont les fonctions deviennent des blocs. Un modèle se passe de l\'extension.', { label: 'Nom', quiet: true })),
      message,
      h('label', { class: 'dialog-label' }, h('span', {}, 'Modèle'), choice, result),
      h('label', { class: 'insp-check' }, head, by ? `Avec l'en-tête de fichier, au nom de ${by}` : 'Avec l\'en-tête de fichier',
        ask('Le cadre qui dit qui a écrit le fichier, et le tableau de ses évolutions. Votre nom et votre société s\'y retiennent quand vous insérez cet en-tête depuis sa fiche : à gauche d\'un fichier de code, « Extraits », « Commentaires ».', { label: 'En-tête de fichier', topic: 'explorateur' })),
    ],
    submit: () => {
      const list = made();
      const first = list[0]?.name || '';
      const why = !first || first.endsWith('/') ? 'Saisissez un nom.' : list.map((f) => fileNameError(project, f.name)).find(Boolean)
        || (SKELETONS.find((k) => k.id === model)?.cpp && list.some((f) => extensionOf(f.name) === 'c') ? 'Une classe s\'écrit en C++ : il lui faut une source .cpp.' : null)
        || (model && !model.startsWith('own:') && !list.some((f) => isSourceName(f.name)) ? 'Ce modèle écrit une source : donnez-lui l\'extension .cpp ou .c.' : null);
      if (!why) return list;
      message.textContent = why;
      name.focus();
      return undefined;
    },
  });
  if (!files) return;
  const { failed } = await createFiles(project, files);
  if (failed.length) toast(failed.map((f) => `${f.name} : ${f.why}`).join(' '), 'error');
  // Une paire s'ouvre sur son en-tête, sa source à côté.
  for (const f of files.filter((x) => !failed.some((y) => y.name === x.name)).reverse()) openFile(project, f.name);
}

export async function newFolder(project, parent = '') {
  const name = await askText({
    title: 'Nouveau dossier',
    label: 'Nom',
    value: parent ? parent + '/' : '',
    why: ask('Dans le dossier code du projet. Avec ceux qui le contiennent : « capteurs/pression ».', { label: 'Nom', quiet: true }),
    okLabel: 'Créer',
    validate: (v) => pathError(project, v),
  });
  if (!name) return;
  closed.delete(project + '\n' + parent);
  await run(createFolder(project, name));
}

// Le texte d'un fichier choisi sur le disque. L'éditeur écrit en UTF-8 : une source plus ancienne, en Windows-1252, est
// convertie dans un projet textuel, et on le dit ; refusée ailleurs.
async function readPicked(project, file, converted) {
  const bytes = await file.arrayBuffer();
  try {
    return new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes);
  } catch {
    if (!isTextProject(project)) throw new Error('ce n\'est pas un texte en UTF-8.');
    const text = new TextDecoder('windows-1252').decode(bytes);
    if (text.includes('\0')) throw new Error('ce n\'est pas un texte.');
    converted.push(file.name);
    return text;
  }
}

// Copie dans code/ des fichiers choisis sur le disque, ou tout un dossier (whole) avec ses sous-dossiers. Ceux qui ne
// conviennent pas sont dits ; les autres sont ajoutés.
export function addFiles(project, folder = '', whole = false) {
  const text = isTextProject(project);
  const input = h('input', {
    type: 'file', multiple: true, accept: whole ? null : (text ? [...CODE, ...TEXTS] : CODE).join(','), hidden: true, webkitdirectory: whole ? true : null,
    'data-key': whole ? 'add-folder' : 'add-files',
  });
  input.addEventListener('cancel', () => input.remove());
  input.addEventListener('change', async () => {
    const files = [];
    const refused = [];
    const converted = [];
    for (const file of input.files) {
      const inside = whole ? file.webkitRelativePath || file.name : file.name;
      // D'un dossier entier, on ne prend que ce qu'un projet garde : ni ce qui est caché, ni ce qu'une compilation a produit.
      if (whole && (!known(project, file.name) || inside.split('/').some((p) => p.startsWith('.') || /^(build|debug|release|out|bin|obj|node_modules)$/i.test(p)))) continue;
      const name = join(folder, inside);
      try {
        const why = fileNameError(project, name);
        if (why) throw new Error(why);
        files.push({ name, text: await readPicked(project, file, converted) });
      } catch (err) {
        refused.push(`${inside} : ${err.message}`);
      }
    }
    input.remove();
    const { created, failed } = await createFiles(project, files);
    refused.push(...failed.map((f) => `${f.name} : ${f.why}`));
    if (created.length) openFile(project, [...created].sort((a, b) => Number(isSourceName(a)) - Number(isSourceName(b)))[0]);
    if (refused.length) toast(`Pas ajouté : ${refused.slice(0, 6).join(' ')}${refused.length > 6 ? ` … et ${refused.length - 6} autres.` : ''}`, 'error');
    else if (!created.length) toast('Rien à ajouter : aucun fichier C, C++ ou texte.', 'error');
    if (created.length && (!refused.length || converted.length)) {
      toast(`${created.length === 1 ? 'Fichier ajouté' : created.length + ' fichiers ajoutés'} dans code/${folder ? folder + '/' : ''}.`
        + (converted.length ? ` ${converted.length === 1 ? 'Un était' : converted.length + ' étaient'} en Windows-1252 : ${converted.length === 1 ? 'converti' : 'convertis'} en UTF-8.` : ''), 'info', converted.length ? 6000 : undefined);
    }
  });
  document.body.append(input);
  input.click();
}

// Renommer ou déplacer : un seul geste, le nouveau nom avec son dossier.
async function renameDialog(project, item, folder) {
  const name = await askText({
    title: `Renommer « ${item.name} »`,
    label: 'Nouveau nom',
    value: item.name,
    why: ask(folder ? 'Avec les dossiers qui le contiennent : en changer le déplace.' : 'Avec son dossier s\'il en a un : en changer le déplace.', { label: 'Nouveau nom', quiet: true }),
    note: 'Les #include qui le citent sont à corriger vous-même.',
    okLabel: 'Renommer',
    validate: (v) => (folder ? pathError : fileNameError)(project, v, item.name)
      || (folder && v.startsWith(item.name + '/') ? 'Un dossier ne se range pas dans lui-même.' : null),
  });
  if (name && name !== item.name) await run(renameFile(project, item.name, name, folder));
}

async function deleteDialog(project, item, folder) {
  const inside = folder ? projectFiles(project).filter((f) => f.name.startsWith(item.name + '/')).length : 0;
  const yes = await askConfirm({
    title: `Supprimer « ${item.name} » ?`,
    message: `${!folder ? 'Le fichier va' : !inside ? 'Le dossier va' : inside === 1 ? 'Le dossier et son fichier vont' : `Le dossier et ses ${inside} fichiers vont`} dans la corbeille du workspace.`
      + (isTextProject(project) ? '' : ' Les blocs de ses fonctions signaleront une erreur.'),
    okLabel: 'Supprimer',
    danger: true,
  });
  if (yes) await run(deleteFile(project, item.name, folder));
}

// « Exclure du programme » : ni compilé, ni cherché par un #include. Ce que porte un dossier exclu l'est avec lui.
function excludeItem(project, item, folder) {
  const parent = projectFolders(project).find((f) => f.excluded && item.name.startsWith(f.name + '/'));
  if (!folder && !isSourceName(item.name) && !item.excluded) return null;
  return {
    label: item.excluded ? 'Remettre dans le programme' : 'Exclure du programme', disabled: !!parent,
    title: parent ? `Son dossier, « ${parent.name} », est exclu.` : undefined, action: () => run(setExcluded(project, item.name, !item.excluded)),
  };
}

export function fileMenu(p, file, x, y) {
  const folder = folderOf(file.name);
  // ui.h : l'outil l'écrit d'après l'IHM du projet, et lui seul.
  if (file.generated) {
    showMenu(x, y, [
      { label: 'Ouvrir', action: () => openFile(p.name, file.name) },
      { label: 'Dessiner l\'IHM', action: () => openView(p.name) },
      { label: 'Ouvrir le dossier code', action: () => run(reveal('code', p.name)) },
    ]);
    return;
  }
  showMenu(x, y, [
    { label: 'Ouvrir', action: () => openFile(p.name, file.name) },
    { label: 'Nouveau fichier C/C++…', action: () => newFile(p.name, folder) },
    { label: 'Ouvrir le dossier code', action: () => run(reveal('code', p.name)) },
    '-',
    isTextProject(p.name) ? excludeItem(p.name, file, false) : null,
    { label: 'Renommer…', action: () => renameDialog(p.name, file, false) },
    { label: 'Supprimer…', danger: true, action: () => deleteDialog(p.name, file, false) },
  ]);
}

function folderMenu(p, folder, x, y) {
  showMenu(x, y, [
    { label: 'Nouveau fichier C/C++…', action: () => newFile(p.name, folder.name) },
    { label: 'Nouveau dossier…', action: () => newFolder(p.name, folder.name) },
    { label: 'Ajouter des fichiers C/C++…', action: () => addFiles(p.name, folder.name) },
    '-',
    isTextProject(p.name) ? excludeItem(p.name, folder, true) : null,
    { label: 'Renommer…', action: () => renameDialog(p.name, folder, true) },
    { label: 'Supprimer…', danger: true, action: () => deleteDialog(p.name, folder, true) },
  ]);
}

// --- Glisser un fichier ou un dossier -------------------------------------------------------------

let carried = null;   // { project, name, folder } : ce que la souris emporte

const landing = (project, to) => carried?.project === project && folderOf(carried.name) !== to && !(carried.folder && (to === carried.name || to.startsWith(carried.name + '/')));

// Ce que reçoit une ligne où l'on dépose : un dossier (to), ou le projet (« »).
export function dropOn(project, to) {
  const off = (e) => e.currentTarget.classList.remove('drop');
  return {
    ondragover: (e) => {
      if (!e.dataTransfer.types.includes(DRAG) || !landing(project, to)) return;
      e.preventDefault();
      e.dataTransfer.dropEffect = 'move';
      e.currentTarget.classList.add('drop');
    },
    ondragleave: off,
    ondrop: (e) => {
      off(e);
      if (!e.dataTransfer.types.includes(DRAG) || !landing(project, to)) return;
      e.preventDefault();
      const { name, folder } = carried;
      const target = join(to, lastPart(name));
      const why = pathError(project, target, name);
      if (why) toast(why, 'error');
      else run(renameFile(project, name, target, folder));
    },
  };
}

const drag = (project, name, folder) => ({
  draggable: 'true',
  ondragstart: (e) => {
    carried = { project, name, folder };
    e.dataTransfer.setData(DRAG, name);
    e.dataTransfer.effectAllowed = 'move';
  },
  ondragend: () => {
    carried = null;
  },
});

// --- Les lignes -----------------------------------------------------------------------------------

const closed = new Set();   // les dossiers repliés : « projet\ndossier »
let closedOf = null;        // le workspace dont ils viennent
const KEY = 'filaire.code-folders';

function keep() {
  try {
    localStorage.setItem(KEY, JSON.stringify({ workspace: S.info.workspace, closed: [...closed] }));
  } catch { /* stockage indisponible : tout reviendra déplié */ }
}

function restore() {
  if (closedOf === S.info.workspace) return;
  closedOf = S.info.workspace;
  closed.clear();
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) || 'null');
    if (saved?.workspace === S.info.workspace) for (const key of saved.closed || []) closed.add(key);
  } catch { /* rien de retenu */ }
}

// Montre un fichier : les dossiers qui le contiennent se déplient.
export function unfoldTo(project, file) {
  for (let f = folderOf(file); f; f = folderOf(f)) closed.delete(project + '\n' + f);
  keep();
}

const GLYPH = { header: 'H', c: 'C', cpp: 'C++', text: 'TXT' };

function fileTitle(file, text) {
  if (file.generated) return `code/${file.name}, que l'outil écrit d'après l'IHM du projet : un nom pour chaque élément, et de quoi la lire et la régler`;
  if (file.excluded) return `code/${file.name}, hors du programme`;
  if (file.entry) return `code/${file.name}, où le programme commence : main, ligne ${file.entry}`;
  if (file.kind === 'text') return `code/${file.name}`;
  if (file.kind === 'header') return `code/${file.name}, un en-tête${text ? '' : ' : ses fonctions se glissent sur un diagramme'}`;
  return `code/${file.name}, compilé avec le projet`;
}

// Écrit les lignes des fichiers d'un projet. tree : ce que l'arborescence prête — page (l'onglet affiché), collapsed et
// refold(clé) pour les fonctions d'un en-tête, more(nom, ouvrir) pour le bouton « ⋯ », redraw().
export function drawCodeTree(root, p, tree) {
  restore();
  const text = isTextProject(p.name);
  const files = projectFiles(p.name);
  const folders = projectFolders(p.name);
  const faulty = new Set((proj(p.name).analysis?.diagnostics || []).filter((d) => d.file && d.severity === 'error').map((d) => d.file));
  const dirty = new Set(S.tabs.filter((t) => t.kind === 'file' && t.project === p.name && t.dirty).map((t) => t.file));
  const pad = (depth) => ({ paddingLeft: 26 + depth * 14 + 'px' });
  const byName = (a, b) => lastPart(a.name).localeCompare(lastPart(b.name), 'fr', { sensitivity: 'base' });

  const drawFile = (file, depth) => {
    const key = [p.name, '#code', file.name].join('\n');
    const fns = text ? [] : (file.functions || []).filter((f) => f.block);
    const open = !tree.collapsed.has(key);
    root.append(h('div', {
      class: 'tree-row vi file-row' + (tree.page?.kind === 'file' && tree.page.project === p.name && tree.page.file === file.name ? ' active' : '') + (file.excluded ? ' excluded' : ''),
      style: pad(depth),
      dataset: { project: p.name, file: file.name },
      title: fileTitle(file, text),
      onclick: () => openFile(p.name, file.name),
      oncontextmenu: (e) => {
        e.preventDefault();
        fileMenu(p, file, e.clientX, e.clientY);
      },
      ...(file.generated ? {} : drag(p.name, file.name, false)),
    },
    h('span', {
      class: 'twisty' + (fns.length ? ' fold' : ''),
      title: fns.length ? (open ? 'Replier ses fonctions' : 'Montrer ses fonctions') : null,
      onclick: fns.length ? (e) => {
        e.stopPropagation();
        tree.refold(key);
      } : null,
    }, fns.length ? (open ? '▾' : '▸') : ''),
    h('span', { class: 'vi-icon file-icon' + (text && file.entry && !file.excluded ? ' main' : '') }, GLYPH[file.kind] || 'TXT'),
    h('span', { class: 'tree-name' }, lastPart(file.name)),
    file.excluded ? h('span', { class: 'tree-tag', title: 'Hors du programme : ni compilé, ni inclus' }, 'exclu') : null,
    file.generated ? h('span', { class: 'tree-kind', title: 'Écrit par l\'outil d\'après l\'IHM' }, 'généré') : null,
    dirty.has(file.name) ? h('span', { class: 'dot-dirty', title: 'Modifications non enregistrées' }) : null,
    faulty.has(file.name) ? h('span', { class: 'dot-error', title: 'Ce fichier contient des erreurs' }) : null,
    tree.more('Actions sur le fichier', (x, y) => fileMenu(p, file, x, y))));
    if (!open) return;
    for (const fn of fns) {
      root.append(h('div', {
        class: 'tree-row vi member-row dll-fn-row code-fn-row',
        style: { paddingLeft: 40 + depth * 14 + 'px' },
        dataset: { project: p.name, codefile: file.name, fn: fn.name },
        draggable: 'true',
        title: `${fn.text}\nGlissez-la sur un diagramme`,
        onclick: () => openFile(p.name, file.name, fn.line),
        ondragstart: (e) => {
          e.dataTransfer.setData('application/x-filaire', JSON.stringify({ type: fn.block, project: p.name }));
          e.dataTransfer.effectAllowed = 'copy';
        },
      },
      h('span', { class: 'twisty' }),
      h('span', { class: 'vi-icon member-icon' }, 'ƒ'),
      h('span', { class: 'tree-name' }, fn.name)));
    }
  };

  const drawFolder = (folder, depth) => {
    const key = p.name + '\n' + folder.name;
    const open = !closed.has(key);
    const inside = folder.name + '/';
    const holds = (set) => !open && [...set].some((name) => name.startsWith(inside));   // replié, il répond de ce qu'il cache
    root.append(h('div', {
      class: 'tree-row vi folder-row' + (folder.excluded ? ' excluded' : ''),
      style: pad(depth),
      dataset: { project: p.name, folder: folder.name },
      title: `code/${folder.name}` + (folder.excluded ? ', hors du programme' : ''),
      onclick: () => {
        if (open) closed.add(key);
        else closed.delete(key);
        keep();
        tree.redraw();
      },
      oncontextmenu: (e) => {
        e.preventDefault();
        folderMenu(p, folder, e.clientX, e.clientY);
      },
      ...drag(p.name, folder.name, true),
      ...dropOn(p.name, folder.name),
    },
    h('span', { class: 'twisty fold' }, open ? '▾' : '▸'),
    h('span', { class: 'vi-icon folder-icon' }, icon('folder', 13)),
    h('span', { class: 'tree-name' }, lastPart(folder.name)),
    folder.excluded ? h('span', { class: 'tree-tag', title: 'Hors du programme, avec ce qu\'il contient' }, 'exclu') : null,
    holds(dirty) ? h('span', { class: 'dot-dirty', title: 'Il contient des modifications non enregistrées' }) : null,
    holds(faulty) ? h('span', { class: 'dot-error', title: 'Il contient des erreurs' }) : null,
    tree.more('Actions sur le dossier', (x, y) => folderMenu(p, folder, x, y))));
    if (open) drawLevel(folder.name, depth + 1);
  };

  const drawLevel = (parent, depth) => {
    for (const f of folders.filter((x) => folderOf(x.name) === parent).sort(byName)) drawFolder(f, depth);
    for (const f of files.filter((x) => folderOf(x.name) === parent).sort(byName)) drawFile(f, depth);
  };
  drawLevel('', 0);
  if (text && !files.length && !p.error) root.append(h('div', { class: 'empty-note' }, 'Aucun fichier dans ce projet.'));
}
