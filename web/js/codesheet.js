// codesheet.js — ce que la fiche d'un élément a de propre à l'IHM d'un projet textuel : la valeur qu'il porte, ses choix ou ses
// courbes, les fonctions que ses gestes appellent, et comment le code le nomme.
//
// Dans un projet à diagrammes, un élément se lie à une variable, et ses gestes appellent des VI (callbacks.js). Ici, il porte
// lui-même sa valeur, que le programme lit et écrit par la constante que ui.h lui donne ; et ses gestes appellent des fonctions du
// projet, comme les « callbacks » d'un contrôle de LabWindows/CVI. La fiche les propose parmi celles des sources, y mène, et en écrit le
// début. designer.js met ces champs à la place de ceux d'une variable ; ce qui se calcule est dans codeui.js.

import { h, clamp } from './util.js';
import { icon } from './icons.js';
import { field, select, textInput, valueField, intBaseField, remark, listTools } from './fields.js';
import { barGroup, barButton } from './bar.js';
import { askForm, copyText, toast } from './dialogs.js';
import { proj, projectFiles, openFile, reportError } from './store.js';
import { textsOf, definedIn, reachedHeaders, includeName } from './codeindex.js';
import { writeIn, jump } from './filepage.js';
import { formHas } from './elementfields.js';
import { eventFields, saidEvent } from './callbacks.js';
import { callbacksOf } from './structures.js';
import { isItemName } from './doc.js';
import { branchesOf, branchTitle } from './tree.js';
import { isSourceName, lastPart } from './skeletons.js';
import {
  UI_HEADER, valueTypes, valueType, typeName, startOf, listKey, mostOf, namedTexts, keptTexts, freeCode, codeLines, handlersIn, homeOfHandlers, functionName, functionProblem, withFunction,
} from './codeui.js';

// ------------------------------------------------------------------------------------------------------------------
// Dans le code
// ------------------------------------------------------------------------------------------------------------------

// Ce que l'analyse du projet dit d'un élément : { constant, parts : [{ name, constant }] } — sa constante, et celles de ce qu'il a de
// rangs. Rien, tant qu'elle n'est pas faite.
const inHeader = (project, id) => proj(project).analysis?.ui?.elements?.[id] || null;

// Une ligne de code d'une fiche : un clic la copie.
export const codeLine = (key, label, code, hint = '') => field(label,
  h('button', { type: 'button', class: 'insp-copy', 'data-key': key, title: 'Copier', 'aria-label': `Copier « ${code} »`, onclick: () => copyText(code) }, code), hint);

// Plusieurs, l'une sous l'autre : leur nom y prend moins de place que celui d'un réglage, le code davantage.
const codeRows = (lines) => h('div', { class: 'insp-codes' }, lines);

// La constante d'un rang d'un élément — un onglet, un article —, ou d'un écran (id vide), par son nom : une ligne de la fiche.
export function partLine(project, id, name, key) {
  const parts = id ? inHeader(project, id)?.parts : proj(project).analysis?.ui?.screens;
  const part = (parts || []).find((p) => p.name === name);
  return part?.constant ? codeLine(key, 'Constante', part.constant, `Son nom dans le code, que donne ${UI_HEADER}.`) : null;
}

// Un élément dans le code : sa constante, et les lignes qui le lisent et qui l'écrivent.
export function inCode(project, item, prefix) {
  const it = inHeader(project, item.id);
  return [
    h('div', { class: 'insp-sub' }, 'Dans le code'),
    it?.constant ? codeRows([codeLine(`${prefix}-constant`, 'Constante', it.constant, `Ce qui le désigne dans le code ; elle vient de son ID, et ${UI_HEADER} la donne.`),
      codeLines(item, it.constant, (it.parts || []).map((p) => p.constant)).map(([does, code], k) => codeLine(`${prefix}-code-${k}`, does, code))])
      : remark(`${prefix}-constant`, 'Sa constante n\'est pas encore connue', 'Elle vient de son ID, quand l\'outil a vérifié le projet : l\'onglet « Erreurs » dit ce qui l\'en empêche.'),
  ];
}

// L'IHM entière dans le code, dans la fiche de la fenêtre : l'en-tête, et de quoi l'ouvrir ; ce qui la montre.
export const headerFields = (project, prefix) => [
  h('div', { class: 'insp-sub' }, 'Dans le code'),
  codeRows([field('En-tête', h('div', { class: 'insp-pair' }, h('button', {
    type: 'button', class: 'insp-copy', 'data-key': `${prefix}-include`, title: 'Copier', 'aria-label': `Copier « #include "${UI_HEADER}" »`, onclick: () => copyText(`#include "${UI_HEADER}"`),
  }, `#include "${UI_HEADER}"`), openButton(`${prefix}-header`, `Ouvrir ${UI_HEADER}`, () => openFile(project, UI_HEADER))),
  'L\'outil l\'écrit à chaque enregistrement de l\'IHM, et avant chaque compilation : la constante de chaque élément, les fonctions que l\'IHM appelle, et celles qui la lisent et la règlent.'),
  codeLine(`${prefix}-run`, 'Montrer', 'return ui_run();', 'Ouvre la fenêtre, et appelle vos fonctions jusqu\'à ce que l\'utilisateur la ferme, ou qu\'une d\'elles appelle ui_quit. Un programme qui a sa propre boucle appelle ui_open, puis ui_process.')]),
];

const openButton = (key, label, onclick, name = 'open') => h('button', { type: 'button', class: 'mini', 'data-key': key, title: label, 'aria-label': label, onclick }, icon(name, 13));

// ------------------------------------------------------------------------------------------------------------------
// Sa valeur
// ------------------------------------------------------------------------------------------------------------------

// Ces formes n'ont pas de valeur de départ à régler ici : le programme les remplit, ou un autre réglage la dit.
const NO_START = new Set(['chart', 'graph', 'xy', 'picture', 'web', 'clock', 'tabs', 'menu']);
const WHAT = {
  clock: 'L\'heure du PC, sans que le programme s\'en occupe ; ou l\'instant qu\'il dit, en secondes depuis 1970.',
  list: 'Des textes (ui_set_items, ui_append), ou des nombres (ui_set_array).',
  table: 'Des nombres (ui_get_cell, ui_set_cell), ou des textes (ui_get_cell_text, ui_set_cell_text).',
};

// Ce qu'un élément porte : son type, là où sa forme en admet plusieurs, et sa valeur de départ. set(retouche) le règle ; again()
// redessine la fiche.
export function valueFields(item, { set, prefix, again }) {
  const { kind } = item;
  const types = valueTypes(kind);
  const type = valueType(item);
  const retype = (v) => set({ type: v === types[0] ? null : v, default: startOf({ ...item, type: v }) === undefined ? null : item.default ?? null, base: null });
  return [
    types.length > 1 ? field(kind === 'clock' ? 'Montre' : 'Valeur', select(`${prefix}-type`, type, types.map((t) => [t, typeName(kind, t)]), retype),
      WHAT[kind] || 'Un nombre à virgule (double), ou un entier (int), qui s\'écrit aussi en base 16 ou 2.') : null,
    type === 'i32' && formHas(kind, 'base') ? intBaseField(`${prefix}-base`, item.base, (v) => set({ base: v || null })) : null,
    startField(item, type, { set, key: `${prefix}-default`, again }),
  ];
}

function startField(item, type, { set, key, again }) {
  if (!type || NO_START.has(item.kind)) return null;
  const now = startOf(item);
  const start = (v, none) => set({ default: v === none ? null : v });   // celle d'office ne s'écrit pas
  const named = (control, hint = 'Ce qu\'il vaut quand la fenêtre s\'ouvre ; le programme peut le changer avant (ui_set).') => field('Au départ', control, hint);
  if (type === 'enum') {
    const texts = namedTexts(item.choices);
    return texts.length ? named(select(key, String(now ?? 0), texts.map((c, k) => [String(k), c.title]), (v) => start(Number(v) ? texts[v].id || texts[v].title : null, null))) : null;
  }
  if (item.kind === 'tree') {
    const all = [];
    const read = (list, pad) => list.forEach((b) => {
      all.push([b.id, pad + branchTitle(b)]);
      read(b.items, pad + '\u00a0\u00a0');
    });
    read(branchesOf(item), '');
    if (all.length) {
      if (now && !all.some(([id]) => id === now)) all.push([now, `« ${now} » (pas une de ses branches)`]);
      return named(select(key, now || '', [['', '(aucune)'], ...all], (v) => start(v, '')), 'La branche choisie quand la fenêtre s\'ouvre.');
    }
  }
  if (type === 'string') return named(textInput(key, now ?? '', (v) => start(v, ''), item.lines > 1));
  const none = { bool: false, f64: 0, i32: 0 }[type];
  return named(valueField(key, type, now ?? none ?? [], (v) => start(Array.isArray(v) && !v.length ? null : v, none), again));
}

// ------------------------------------------------------------------------------------------------------------------
// Ses choix, ses courbes
// ------------------------------------------------------------------------------------------------------------------

const WORDS = {
  choices: { title: 'Choix', one: 'Choix', stem: 'Choice', fresh: 'Choix', count: (n) => `${n} choix`, none: 'Aucun choix', add: 'Ajouter un choix', this: 'ce choix', least: 1,
    text: 'Ce que la liste en montre.', what: 'Ce que propose la liste, dans cet ordre. Le programme lit le rang du choix, à partir de 0, par sa constante.' },
  curves: { title: 'Courbes', one: 'Courbe', stem: 'Curve', fresh: 'Courbe', count: (n) => `${n} courbe${n > 1 ? 's' : ''}`, none: 'Sans nom', add: 'Ajouter une courbe', this: 'cette courbe', least: 0,
    text: 'Écrit dans la légende du graphe.', what: 'Les courbes du graphe, dans leur ordre : la légende dit leur nom, et le programme les désigne par leur constante.' },
};
const picked = new Map();   // « projet, élément » -> le rang de l'entrée que sa fiche règle

// Les choix d'une liste déroulante, les courbes d'un graphe : l'entrée qu'on règle, son texte, son nom dans le code ; de quoi en
// ajouter, en déplacer, en retirer. set(retouche, rankOf) : rankOf(rang d'avant) dit celui d'à présent, −1 si l'entrée n'y est plus.
export function partsFields(project, item, { set, prefix, again }) {
  const key = listKey(item.kind);
  if (!key) return [];
  const words = WORDS[key];
  const all = namedTexts(item[key]);
  const at = `${project}\n${item.id}`;
  const k = Math.min(clamp(picked.get(at) ?? 0, 0, Infinity), all.length - 1);   // −1 : aucune
  const one = all[k];
  const p = `${prefix}-${key}`;
  const start = key === 'choices' ? all[startOf(item)] : null;
  // Récrit la liste, et montre l'entrée to ; la valeur de départ suit son choix.
  const write = (list, to = k) => {
    picked.set(at, to);
    const rank = start ? list.indexOf(start) : -1;
    set({ [key]: list.length ? keptTexts(list) : null, ...(key === 'choices' ? { default: rank > 0 ? start.id || start.title : null } : {}) }, (r) => list.indexOf(all[r]));
  };
  const add = () => {
    const id = freeCode(words.stem, all.map((x) => x.id));
    const n = k + 1;
    write([...all.slice(0, n), { id, title: `${words.fresh} ${id.slice(words.stem.length)}` }, ...all.slice(n)], n);
  };
  const move = (by) => {
    const list = all.filter((x) => x !== one);
    list.splice(k + by, 0, one);
    write(list, k + by);
  };
  const rename = (v) => {
    const id = v.trim();
    const problem = id && !isItemName(id) ? 'Un nom dans le code : une lettre, puis des lettres sans accent, des chiffres, « - » et « _ », quarante au plus.'
      : id && all.some((x) => x !== one && x.id === id) ? `${words.one === 'Choix' ? 'Un autre choix' : 'Une autre courbe'} porte déjà le nom « ${id} ».` : '';
    if (problem) {
      toast(problem, 'error');
      again();   // le champ reprend son nom
      return;
    }
    one.id = id;
    write(all);
  };
  const constant = inHeader(project, item.id)?.parts?.[k]?.constant;
  return [
    h('div', { class: 'insp-sub' }, words.title),
    remark(`${p}-count`, all.length ? words.count(all.length) : words.none, words.what),
    all.length > 1 ? field(words.one, select(p, String(k), all.map((x, n) => [String(n), `${n + 1}. ${x.title}`]), (v) => {
      picked.set(at, Number(v));
      again();
    }), 'Celle que règlent les champs qui suivent.') : null,
    one ? field('Texte', textInput(`${p}-title`, one.title, (v) => {
      one.title = v.trim() || one.id;
      write(all);
    }), words.text) : null,
    one ? field('Nom dans le code', textInput(`${p}-id`, one.id, rename), 'Sa constante en vient ; vide, elle vient de son texte.') : null,
    constant ? codeLine(`${p}-constant`, 'Constante', constant) : null,
    listTools(
      barGroup('Ajouter', barButton(`${p}-add`, words.add, { icon: 'add', text: true, off: all.length >= mostOf(item.kind), onclick: add })),
      all.length > 1 ? barGroup('Déplacer',
        barButton(`${p}-first`, 'Vers le début', { icon: 'up', off: k <= 0, title: `${words.this}, d'un rang`, onclick: () => move(-1) }),
        barButton(`${p}-last`, 'Vers la fin', { icon: 'down', off: k === all.length - 1, title: `${words.this}, d'un rang`, onclick: () => move(1) })) : null,
      one ? barGroup('Retirer', barButton(`${p}-del`, 'Supprimer', {
        icon: 'trash', danger: true, off: all.length <= words.least, title: words.this, onclick: () => write(all.filter((x) => x !== one), Math.max(0, k - 1)),
      })) : null),
  ];
}

// ------------------------------------------------------------------------------------------------------------------
// Ses fonctions
// ------------------------------------------------------------------------------------------------------------------

const NEW = '*';   // ce que rend une liste quand on y choisit « Nouvelle fonction… » : aucune fonction ne porte ce nom-là
const read = new Map();   // « projet, fichier » -> { text, list } : ses fonctions, relues quand il a changé

// Les sources du programme, celles qui sont ouvertes telles qu'elles sont écrites : [{ name, text }].
function sourcesOf(project) {
  const left = new Set(projectFiles(project).filter((f) => f.excluded).map((f) => f.name));
  return [...textsOf(project)].filter(([name]) => isSourceName(name) && !left.has(name)).map(([name, text]) => ({ name, text }));
}
// Leurs fonctions qu'un geste peut appeler : [{ name, file, line }].
const handlersOf = (project) => sourcesOf(project).flatMap(({ name: file, text }) => {
  const key = `${project}\n${file}`;
  if (read.get(key)?.text !== text) read.set(key, { text, list: handlersIn(text) });
  return read.get(key).list.map((f) => ({ ...f, file }));
});

// Une fonction, dans une fiche : la liste de celles du projet, « Nouvelle fonction… », de quoi ouvrir celle qui y est, ou écrire
// celle que le projet n'a pas. about : ce que son texte dit d'elle (functionText, codeui.js) ; id, article : d'où vient son nom.
// call(nom) la donne à l'élément, ou la retire (null).
function functionRow({ project, key, name, label, hint, about, id, call }) {
  const handlers = handlersOf(project);
  const there = handlers.find((f) => f.name === name);
  const known = textsOf(project).size > 0;   // les sources sont lues : une fonction qui n'y est pas manque
  const choices = [['', '(aucune)'], ...handlers.map((f) => [f.name, f.name])];
  if (name && !there) choices.push([name, known ? `${name} (absente des sources)` : name]);
  choices.push([NEW, 'Nouvelle fonction…']);
  const list = select(key, name, choices, (v) => {
    if (v !== NEW) {
      call(v || null);
      return;
    }
    list.value = name;   // le nom se demande d'abord ; renoncer ne change rien
    create({ project, about, id, call }).catch(reportError);
  });
  return field(label, h('div', { class: 'insp-pair' }, list,
    there ? openButton(`${key}-open`, `Ouvrir « ${name} », ${lastPart(there.file)}, ligne ${there.line}`, () => jump(project, there))
      : name && known ? openButton(`${key}-write`, `Écrire « ${name} »`, () => create({ project, about, id, call, name }).catch(reportError), 'add') : null), hint);
}

// Les fonctions qu'appelle un élément, ou la fenêtre du programme (kind « window »), dans sa fiche. item : ce qui les nomme ; who :
// rend l'élément tel que l'utilisateur le voit, pour le commentaire de la fonction ; command : il le règle ; le reste comme callbackFields (callbacks.js).
export function functionFields({ project, item, kind, id = '', who = () => '', command, prefix, set, again }) {
  const now = Object.fromEntries(callbacksOf(item).map(({ key, vi }) => [key, vi]));
  return eventFields({
    title: 'Fonctions appelées', now, kind, command, prefix, again,
    row: (key, event) => functionRow({
      project, key: `${prefix}-${key}`, name: now[key] || '', label: event.name, hint: event.hint, id, about: { key, said: who, kind, type: id ? valueType(item) : '' }, call: (name) => set({ [key]: name }),
    }),
  });
}

// Celle qu'appelle un article de menu.
export const articleFunction = ({ project, article, id, who, key, call }) => functionRow({
  project, key, name: typeof article.on === 'string' ? article.on : '', label: 'Appelle', id, call,
  hint: 'La fonction appelée quand on le choisit, avant celle de la barre (« Au changement »).', about: { key: 'on', said: who, kind: 'menu', article: article.title || article.id, name: article.id },
});

// De quoi ouvrir les fonctions d'un élément, dans son menu.
export function functionItems(project, item) {
  const handlers = handlersOf(project);
  const there = callbacksOf(item).map(({ key, vi }) => ({ key, at: handlers.find((f) => f.name === vi) })).filter(({ at }) => at);
  return there.map(({ key, at }) => ({ label: there.length > 1 ? `Ouvrir « ${at.name} », ${saidEvent(key)}` : `Ouvrir sa fonction, « ${at.name} »`, action: () => jump(project, at) }));
}

// Écrit une fonction dans une source du projet, la donne à l'élément, et l'ouvre : il reste à dire ce qu'elle fait. name : celle que
// l'élément nomme déjà, et qui manque ; sinon la boîte en propose un.
async function create({ project, about, id, call, name = '' }) {
  const sources = sourcesOf(project);
  if (!sources.length) throw new Error('Le projet n\'a pas de source où écrire une fonction : ajoutez-lui un fichier .c ou .cpp.');
  const handlers = handlersOf(project);
  const taken = (v) => definedIn(project, v)[0];
  let proposed = name || functionName({ id, key: about.key, article: about.name }, handlers.map((f) => f.name));
  for (let k = 2; !name && taken(proposed); k++) proposed = `${proposed.replace(/\d+$/, '')}${k}`;
  const state = { name: proposed, file: homeOfHandlers(sources) };
  const message = h('div', { class: 'field-error', role: 'alert' });
  const written = () => (document.querySelector('.dialog [data-key="cf-name"]')?.value ?? state.name).trim();
  const made = name && sources.length === 1 ? state : await askForm({
    title: name ? `Écrire « ${name} »` : 'Nouvelle fonction',
    okLabel: 'Écrire la fonction',
    build: () => {
      const input = textInput('cf-name', state.name, (v) => { state.name = v.trim(); });
      input.addEventListener('keydown', (e) => e.key === 'Enter' && input.form?.requestSubmit());
      return [
        name ? null : field('Nom', input, 'En anglais, comme le veut l\'usage. L\'IHM l\'appelle avec ce qui s\'est passé : void OnStart(const UiEvent *event).'),
        sources.length > 1 ? field('Dans', select('cf-file', state.file, sources.map((s) => [s.name, s.name]), (v) => { state.file = v; }), 'La source où l\'écrire, à la fin.') : null,
        message,
      ];
    },
    submit: () => {
      const wanted = name || written();
      const there = handlers.find((f) => f.name === wanted);
      if (there) return { name: wanted, there };
      const other = name ? null : taken(wanted);
      const problem = functionProblem(wanted) || (other ? `« ${wanted} » est déjà défini dans ${other.file}, et n'est pas une fonction que l'IHM peut appeler.` : '');
      message.textContent = problem;
      return problem ? undefined : { name: wanted, file: state.file };
    },
  });
  if (!made) return;
  if (made.name !== name) call(made.name);
  if (made.there) {
    jump(project, made.there);
    return;
  }
  await writeIn(project, made.file, (page) => withFunction(page.view.code.text(), made.name, { ...about, said: about.said() }, { file: made.file, reached: reachedHeaders(page).names, header: includeName(page, UI_HEADER) }));
}
