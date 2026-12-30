// libpage.js — la page d'une bibliothèque (0.49) : une DLL du projet, ses fichiers (dll/<nom>.json, dll/<nom>.h).
//
// En haut, le fichier de la DLL sous Windows et sous Linux, et ce que le build en fait ; la convention d'appel par défaut,
// le codage des chaînes char*, les macros définies avant l'en-tête. Puis l'en-tête, celui du fournisseur tel quel ou
// quelques déclarations, que le cœur lit (src/cdecl.cpp) : ce qu'il n'a pas compris s'affiche sous lui, ligne par ligne.
// Enfin ses fonctions : une case pour chacune, qui en fait un bloc de la famille « Bibliothèques », et ses réglages,
// dépliés à la demande, pour ce que la déclaration ne dit pas : ce que porte un pointeur (une valeur, un tableau, une
// adresse ; en entrée, en sortie ou les deux), la taille d'un tampon de sortie, un entier calculé, le codage d'une
// chaîne, et le contrôle de son résultat. Chaque modification s'enregistre aussitôt ; l'en-tête, quand on quitte sa zone.
// Les types que la bibliothèque crée (ses struct, ses enum) se lisent sur la page des types, sans s'y modifier.

import { h } from './util.js';
import { heldIn } from './held.js';
import { on, activePage, reportError, libraryChanged, deleteLibrary, reveal, openTypes } from './store.js';
import { api } from './api.js';
import { textInput, select, rebuild } from './fields.js';
import { codeField } from './editor.js';
import { askConfirm } from './dialogs.js';
import { ask } from './ask.js';
import { helpButton } from './help.js';
import { typeAbbr, splitType, isTypeName } from './types.js';

const cache = new Map();    // « projet\nbibliothèque » → { data, def, header, error, queue }
const unfolded = new Set(); // les fonctions dépliées : « projet\nbibliothèque\nfonction »
const filters = new Map();  // le filtre des fonctions, par page
let pending = 0;

export function initLibraryPage() {
  for (const evt of ['active', 'state']) on(evt, schedule);
  on('library-forget', ({ project, name }) => {
    const key = `${project}\n${name}`;
    cache.delete(key);
    filters.delete(key);
    for (const k of [...unfolded]) if (k.startsWith(key + '\n')) unfolded.delete(k);
  });
}

function schedule() {
  if (pending) return;
  pending = setTimeout(function draw() {
    const root = document.getElementById('page');
    if (heldIn(root, draw)) return;
    pending = 0;
    if (activePage()?.kind !== 'library') return;
    rebuild(root, render);
  }, 0);
}

const keyOf = (page) => `${page.project}\n${page.library}`;

async function load(page) {
  const key = keyOf(page);
  try {
    const data = await api.library(page.project, page.library);
    cache.set(key, { data, def: data.definition, header: data.header, error: null, queue: Promise.resolve() });
  } catch (err) {
    cache.set(key, { data: null, def: null, header: '', error: err?.message || String(err), queue: Promise.resolve() });
  }
  schedule();
}

// Une modification : change(entry) modifie la définition (ou l'en-tête, withHeader), puis tout part vers dll/. Les envois
// d'une même page se suivent, dans l'ordre des modifications.
function save(page, change, withHeader = false) {
  const entry = cache.get(keyOf(page));
  if (!entry?.def) return Promise.resolve();
  change(entry);
  entry.queue = entry.queue.then(async () => {
    try {
      const data = await api.saveLibrary(page.project, page.library, entry.def, withHeader ? entry.header : undefined);
      entry.data = data;
      entry.def = data.definition;
      entry.header = data.header;
      await libraryChanged(page.project);
    } catch (err) {
      reportError(err);
      await load(page);
    }
    schedule();
  });
  schedule();
  return entry.queue;
}

// --- Réglages ----------------------------------------------------------------------------------------------------------

const AS_LABELS = {
  number: 'nombre', bool: 'booléen', value: 'une valeur', array: 'un tableau', address: 'une adresse (u64)', string: 'une chaîne',
  bytes: 'des octets (u8[])',
};
const DIR_LABELS = { in: 'entrée', out: 'sortie', inout: 'entrée et sortie' };
const CHECK_LABELS = {
  '': 'aucun contrôle',
  nonzero: 'non nul : erreur',
  negative: 'négatif : erreur',
  zero: 'nul : erreur (code du système)',
  null: 'adresse nulle : erreur (code du système)',
};
const RESULT_LABELS = { number: 'nombre', bool: 'booléen', string: 'une chaîne', address: 'une adresse (u64)', value: 'un cluster' };

function functionDef(entry, name) {
  return (entry.def.functions || []).find((f) => f.name === name) || null;
}

// Les réglages d'un paramètre, changés par patch ; une valeur vide les retire.
function setParam(page, fname, pname, patch) {
  return save(page, (entry) => {
    const f = functionDef(entry, fname);
    if (!f) return;
    const params = { ...(f.params || {}) };
    const next = { ...(params[pname] || {}), ...patch };
    for (const k of Object.keys(next)) if (next[k] === '' || next[k] === undefined) delete next[k];
    if (Object.keys(next).length) params[pname] = next;
    else delete params[pname];
    f.params = params;
    if (!Object.keys(f.params).length) delete f.params;
  });
}

function setFunction(page, fname, patch) {
  return save(page, (entry) => {
    const f = functionDef(entry, fname);
    if (!f) return;
    Object.assign(f, patch);
    for (const k of Object.keys(f)) if (f[k] === '') delete f[k];
  });
}

function toggleFunction(page, fname, on) {
  return save(page, (entry) => {
    const list = entry.def.functions || [];
    if (on && !list.some((f) => f.name === fname)) list.push({ name: fname });
    if (!on) entry.def.functions = list.filter((f) => f.name !== fname);
    else entry.def.functions = list;
  });
}

// Un type sur la page : l'abréviation d'un type de base (« U32 », « [DBL] »), le nom d'un cluster ou d'une énumération
// (« Point », « [Point] »).
function shownType(type) {
  if (!type) return '';
  const { base, rank } = splitType(type);
  return isTypeName(base) ? '['.repeat(rank) + base + ']'.repeat(rank) : typeAbbr(type);
}

// Ce qu'un paramètre devient sur le bloc : « entrée [DBL] », « sortie U32 », « calculé : longueur de « v » ».
function becomes(p) {
  const t = shownType(p.type);
  switch (p.way) {
    case 'auto': {
      const [kind, ref] = (p.options?.auto || '').split(':');
      return `calculé : ${kind === 'size' ? 'taille' : 'longueur'} de « ${ref} »`;
    }
    case 'value': return p.elem === 'address' ? 'entrée U64 (adresse)' : `entrée ${t}`;
    case 'ptr-in': case 'array-in': case 'string-in': return `entrée ${t}`;
    case 'ptr-out': case 'array-out': case 'string-out': return `sortie ${t}`;
    default: return `entrée et sortie ${t}`;
  }
}

function paramRow(page, f, p, siblings) {
  const id = `${f.name}-${p.name}`;
  const o = p.options || {};
  const settings = [];
  if ((p.asChoices || []).length > 1) {
    settings.push(h('label', { class: 'lib-set' }, h('span', {}, 'Forme'),
      select(`lp-as-${id}`, o.as || p.asChoices[0], p.asChoices.map((v) => [v, AS_LABELS[v] || v]), (v) => setParam(page, f.name, p.name, { as: v, auto: '' }))));
  }
  const pointerWay = ['ptr-in', 'ptr-out', 'ptr-inout', 'array-in', 'array-out', 'array-inout', 'string-in', 'string-out', 'string-inout'].includes(p.way);
  if (pointerWay && (p.dirChoices || []).length > 1) {
    settings.push(h('label', { class: 'lib-set' }, h('span', {}, 'Sens'),
      select(`lp-dir-${id}`, o.dir || p.dirChoices[0], p.dirChoices.map((v) => [v, DIR_LABELS[v] || v]), (v) => setParam(page, f.name, p.name, { dir: v }))));
  }
  if (p.sized && /out$/.test(p.way)) {
    // La taille : un nombre, un paramètre entier, ou la longueur d'une entrée.
    const list = `lp-sizes-${id}`;
    const choices = [...siblings.filter((s) => s.way === 'value' && /^[iu]\d/.test(s.type || '')).map((s) => s.name),
      ...siblings.filter((s) => /^(array|string)-in/.test(s.way)).map((s) => 'len:' + s.name), '64', '256', '1024', '4096'];
    const input = textInput(`lp-size-${id}`, o.size || '', (v) => setParam(page, f.name, p.name, { size: v.trim() }));
    input.setAttribute('list', list);
    input.classList.add('lib-size');
    input.title = 'Le nombre d\'éléments du tampon : un nombre, le nom d\'un paramètre entier (sa valeur), ou « len:p », la longueur de l\'entrée p';
    settings.push(h('label', { class: 'lib-set' }, h('span', {}, 'Taille'), input, h('datalist', { id: list }, choices.map((c) => h('option', { value: c })))));
  }
  if (p.canAuto) {
    const autos = [['', 'une broche'], ...siblings.filter((s) => /^(array|string)-(in|inout)$/.test(s.way)).map((s) => ['len:' + s.name, `longueur de « ${s.name} »`]),
      ...siblings.filter((s) => s.sized && /out$/.test(s.way)).map((s) => ['size:' + s.name, `taille de « ${s.name} »`])];
    if (autos.length > 1 || o.auto) {
      const current = o.auto || '';
      if (current && !autos.some(([v]) => v === current)) autos.push([current, current]);
      settings.push(h('label', { class: 'lib-set' }, h('span', {}, 'Valeur'),
        select(`lp-auto-${id}`, current, autos, (v) => setParam(page, f.name, p.name, { auto: v || 'none' }))));
    }
  }
  if (p.encoded) {
    settings.push(h('label', { class: 'lib-set' }, h('span', {}, 'Codage'),
      select(`lp-enc-${id}`, o.encoding || 'utf8', [['utf8', 'UTF-8'], ['ansi', 'ANSI (Windows)']], (v) => setParam(page, f.name, p.name, { encoding: v }))));
  }
  return h('tr', { 'data-param': p.name },
    h('td', { class: 'lib-pname' }, p.name, p.sal ? h('span', { class: 'lib-sal', title: 'Annotation SAL de l\'en-tête' }, ' ' + p.sal) : null),
    h('td', { class: 'mono lib-ctype' }, p.ctype || ''),
    h('td', { class: 'lib-becomes' }, becomes(p)),
    settingsCell(settings));
}

// Les réglages d'un paramètre ou du résultat, dans la dernière case de sa ligne.
const settingsCell = (settings) => h('td', {}, settings.length ? h('div', { class: 'lib-settings' }, settings) : h('span', { class: 'lib-none' }, '—'));

function functionCard(page, entry, f) {
  const key = `${keyOf(page)}\n${f.name}`;
  const open = unfolded.has(key);
  const status = !f.ok ? h('span', { class: 'lib-status warn', title: f.why }, (f.enabled ? 'cochée, mais ' : '') + 'pas prise en charge : ' + f.why)
    : f.enabled ? h('span', { class: 'lib-status ok' }, 'bloc') : null;
  const box = h('input', { type: 'checkbox', 'data-key': 'lp-fn-' + f.name, 'aria-label': `Faire de « ${f.name} » un bloc` });
  box.checked = !!f.enabled;
  box.addEventListener('change', () => toggleFunction(page, f.name, box.checked));
  const fold = f.ok ? h('button', {
    class: 'btn small lib-fold', 'data-key': 'lp-fold-' + f.name, 'aria-expanded': open ? 'true' : 'false',
    onclick: () => {
      if (open) unfolded.delete(key);
      else unfolded.add(key);
      schedule();
    },
  }, open ? 'Réglages ▴' : 'Réglages ▾') : null;
  const head = h('div', { class: 'lib-fn-head' }, h('label', { class: 'lib-fn-name' }, box, h('strong', {}, f.name)), status, fold);
  const body = [];
  if (open && f.ok) {
    if (f.comment) body.push(h('p', { class: 'lib-comment' }, f.comment));
    body.push(h('pre', { class: 'mono lib-proto' }, f.text || ''));
    const rows = (f.params || []).map((p) => paramRow(page, f, p, f.params));
    if (f.result) {
      const choices = f.result.choices || [];
      const settings = [];
      if (choices.length > 1) {
        settings.push(h('label', { class: 'lib-set' }, h('span', {}, 'Forme'),
          select(`lp-res-${f.name}`, f.result.as, choices.map((v) => [v, RESULT_LABELS[v] || v]), (v) => setFunction(page, f.name, { result: v, check: '' }))));
      }
      if ((f.checkChoices || []).length > 1) {
        settings.push(h('label', { class: 'lib-set', title: 'Quand le résultat dit un échec, le bloc lève une erreur qui porte ce résultat, ou le code d\'erreur du système (GetLastError, errno)' },
          h('span', {}, 'Contrôle'),
          select(`lp-check-${f.name}`, f.check || '', f.checkChoices.map((v) => [v, CHECK_LABELS[v] || v]), (v) => setFunction(page, f.name, { check: v }))));
      }
      rows.push(h('tr', { class: 'lib-result' },
        h('td', { class: 'lib-pname' }, 'résultat'),
        h('td', { class: 'mono lib-ctype' }, f.ctype || ''),
        h('td', { class: 'lib-becomes' }, `sortie ${shownType(f.result.type)}`),
        settingsCell(settings)));
    }
    if (rows.length) {
      body.push(h('table', { class: 'lib-params' },
        h('thead', {}, h('tr', {}, h('th', { scope: 'col' }, 'Paramètre'), h('th', { scope: 'col' }, 'Type C'), h('th', { scope: 'col' }, 'Sur le bloc'),
          h('th', { scope: 'col' }, 'Réglages'))),
        h('tbody', {}, rows)));
    } else {
      body.push(h('p', { class: 'lib-none' }, 'Ni paramètre, ni résultat.'));
    }
    if ((f.notes || []).length) body.push(h('ul', { class: 'lib-notes' }, f.notes.map((n) => h('li', {}, n))));
    if (!f.enabled) body.push(h('p', { class: 'lib-hint' }, 'Réglages gardés une fois la fonction cochée.'));
  }
  return h('section', { class: 'lib-fn' + (f.enabled ? ' enabled' : '') + (f.ok ? '' : ' broken'), 'data-fn': f.name }, head, body);
}

// --- La page ------------------------------------------------------------------------------------------------------------

function filesSection(page, entry) {
  const d = entry.def;
  const file = d.file || {};
  const data = entry.data;
  const setFile = (which) => (v) => save(page, (e) => {
    e.def.file = { ...(e.def.file || {}), [which]: v.trim() };
  });
  const found = data.dllFile ? `Trouvée : ${data.dllFile.split(/[\\/]/).pop()}` : 'Absente du dossier dll/';
  const why = !data.dllFile ? 'Le programme la cherche à côté de lui, puis dans les dossiers de Windows (ou, sous Linux, ceux des bibliothèques).'
    : d.copy !== false ? 'Elle est copiée à côté du programme à chaque compilation.' : '';
  const copy = h('input', { type: 'checkbox', 'data-key': 'lp-copy' });
  copy.checked = d.copy !== false;
  copy.addEventListener('change', () => save(page, (e) => {
    e.def.copy = copy.checked;
  }));
  return h('section', { class: 'lib-section' },
    h('div', { class: 'lib-head' }, h('h2', {}, 'Fichier de la DLL'),
      h('span', { class: 'lib-found' + (data.dllFound ? ' ok' : ''), title: data.dllFile || null }, found), why ? ask(why, { label: found }) : null),
    h('div', { class: 'lib-grid' },
      h('label', { class: 'lib-field' }, h('span', {}, 'Windows'), textInput('lp-file-windows', file.windows || '', setFile('windows'))),
      h('label', { class: 'lib-field' }, h('span', {}, 'Linux'), textInput('lp-file-linux', file.linux || '', setFile('linux'))),
      h('label', { class: 'lib-field', title: 'Celle d\'une fonction que l\'en-tête ne précise pas (WINAPI, __stdcall…). Elle ne compte que dans un programme 32 bits.' },
        h('span', {}, 'Convention d\'appel'),
        select('lp-convention', d.convention || 'c', [['c', 'C (__cdecl)'], ['stdcall', 'stdcall (WINAPI)']], (v) => save(page, (e) => {
          e.def.convention = v;
        }))),
      h('label', { class: 'lib-field', title: 'Le codage que la DLL attend dans une chaîne char* : UTF-8, celui de Filaire, ou la page de codes de Windows. Un paramètre peut avoir le sien.' },
        h('span', {}, 'Chaînes char*'),
        select('lp-encoding', d.encoding || 'utf8', [['utf8', 'UTF-8'], ['ansi', 'ANSI (page de codes de Windows)']], (v) => save(page, (e) => {
          e.def.encoding = v;
        }))),
      h('label', { class: 'lib-field', title: 'Des macros définies avant de lire l\'en-tête, séparées par des virgules : « UNICODE », « NOM=1 »' },
        h('span', {}, 'Macros définies'),
        textInput('lp-defines', (d.defines || []).join(', '), (v) => save(page, (e) => {
          e.def.defines = v.split(',').map((x) => x.trim()).filter(Boolean);
        })))),
    h('label', { class: 'lib-check', title: 'Celle du dossier dll/ du projet, à chaque compilation' }, copy, h('span', {}, 'Copier la DLL à côté du programme')));
}

function headerSection(page, entry) {
  const data = entry.data;
  const importer = h('input', { type: 'file', accept: '.h,.hpp,.hxx,text/plain', hidden: true, 'data-key': 'lp-import-file' });
  importer.addEventListener('change', () => {
    const file = importer.files?.[0];
    if (!file) return;
    file.text().then((text) => save(page, (e) => {
      e.header = String(text || '');
    }, true)).catch(reportError);
  });
  const editor = codeField({
    key: 'lp-header', value: entry.header || '', mode: 'code', multiline: true, rows: 14, label: 'En-tête de la bibliothèque',
    context: () => ({}),
    onCommit: (text) => save(page, (e) => {
      e.header = text;
    }, true),
  });
  editor.classList.add('lib-header');
  const diags = data.diagnostics || [];
  return h('section', { class: 'lib-section' },
    h('div', { class: 'lib-head' },
      h('h2', {}, `En-tête « ${entry.def.header || page.library + '.h'} »`),
      h('button', { class: 'btn', 'data-key': 'lp-import', onclick: () => importer.click(), title: 'Remplace le texte par celui d\'un fichier .h de votre disque, tel quel' },
        'Importer un fichier .h…'),
      importer),
    data.headerFound ? null : h('p', { class: 'lib-found' }, 'Absent du dossier dll/ : collez son texte ci-dessous.'),
    editor,
    diags.length ? h('ul', { class: 'lib-diags' }, diags.slice(0, 40).map((d) => h('li', { class: d.error ? 'error' : 'note' },
      h('span', { class: 'lib-line' }, (d.file ? d.file + ':' : '') + 'ligne ' + d.line), ' ', d.message))) : null);
}

function functionsSection(page, entry) {
  const data = entry.data;
  const fns = data.functions || [];
  const key = keyOf(page);
  const filter = (filters.get(key) || '').toLowerCase();
  const shown = filter ? fns.filter((f) => f.name.toLowerCase().includes(filter)) : fns;
  const enabled = fns.filter((f) => f.enabled).length;
  const search = h('input', { type: 'search', class: 'field lib-filter', 'data-key': 'lp-filter', placeholder: 'Filtrer', value: filters.get(key) || '' });
  search.addEventListener('input', () => {
    filters.set(key, search.value);
    schedule();
  });
  return h('section', { class: 'lib-section' },
    h('div', { class: 'lib-head' },
      h('h2', {}, 'Fonctions'),
      h('span', { class: 'lib-count' }, `${fns.length} dans l'en-tête, ${enabled} cochée${enabled > 1 ? 's' : ''}`),
      fns.length > 8 ? search : null),
    fns.length ? h('div', { class: 'lib-fns' }, shown.map((f) => functionCard(page, entry, f)))
      : h('p', { class: 'page-empty' }, 'Aucune fonction dans l\'en-tête pour l\'instant : collez-y leurs déclarations.'));
}

function typesSection(page, entry) {
  const types = entry.data.types || [];
  if (!types.length) return null;
  return h('section', { class: 'lib-section' },
    h('div', { class: 'lib-head' }, h('h2', {}, 'Types créés'),
      ask('Les struct et les enum que ses fonctions cochées emploient, devenus des clusters et des énumérations du projet. Ils suivent l\'en-tête.', { label: 'Types créés' }),
      h('button', { class: 'btn', 'data-key': 'lp-types', onclick: () => openTypes(page.project) }, 'Page des types')),
    h('ul', { class: 'lib-types' }, types.map((t) => h('li', {}, h('strong', {}, t.name), ' — ',
      t.kind === 'enum' ? `énumération, ${t.values.length} valeur${t.values.length > 1 ? 's' : ''}` : `cluster, ${t.fields.length} champ${t.fields.length > 1 ? 's' : ''}`))));
}

function render(root) {
  const page = activePage();
  if (!page || page.kind !== 'library') return;
  root.replaceChildren();
  const entry = cache.get(keyOf(page));
  const head = h('header', { class: 'page-head' },
    h('div', {},
      h('div', { class: 'page-title-line' }, h('h1', {}, `Bibliothèque « ${page.library} »`), helpButton('bibliotheques', 'les bibliothèques (DLL)')),
      h('p', { class: 'page-sub' }, `Projet « ${page.project} » — dll/${page.library}.json`)),
    h('div', { class: 'page-actions' },
      h('button', { class: 'btn', 'data-key': 'lp-reveal', onclick: () => reveal('dll', page.project).catch(reportError) }, 'Ouvrir le dossier dll'),
      h('button', {
        class: 'btn danger', 'data-key': 'lp-delete',
        onclick: async () => {
          const yes = await askConfirm({
            title: `Supprimer la bibliothèque « ${page.library} » ?`,
            message: 'Sa définition et son en-tête vont dans la corbeille du workspace ; la DLL reste dans le dossier dll/. Les blocs de ses fonctions signaleront une erreur.',
            okLabel: 'Supprimer',
            danger: true,
          });
          if (yes) deleteLibrary(page.project, page.library).catch(reportError);
        },
      }, 'Supprimer…')));
  root.append(head);
  if (!entry) {
    root.append(h('p', { class: 'page-empty' }, 'Lecture de la bibliothèque…'));
    cache.set(keyOf(page), { data: null, def: null, header: '', error: null, loading: true, queue: Promise.resolve() });
    load(page);
    return;
  }
  if (entry.loading && !entry.data) {
    root.append(h('p', { class: 'page-empty' }, 'Lecture de la bibliothèque…'));
    return;
  }
  if (entry.error) {
    root.append(h('p', { class: 'page-empty' }, entry.error));
    return;
  }
  root.append(h('div', { class: 'lib-page' }, filesSection(page, entry), headerSection(page, entry), functionsSection(page, entry), typesSection(page, entry)));
}
