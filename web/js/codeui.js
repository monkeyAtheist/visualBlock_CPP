// codeui.js — l'IHM d'un projet textuel, vue de l'éditeur : ce que porte chaque élément, et son nom dans le code.
//
// Dans un projet textuel, un élément n'est lié à aucune variable : il a sa valeur à lui, que le programme lit et écrit par la
// constante que ui.h lui donne (ui_get(UI_SPEED), src/codeui.cpp). Sa fiche en dit le type, quand sa forme en admet plusieurs
// (« type »), et la valeur de départ (« default ») ; les choix d'une liste (« choices »), les courbes d'un graphe (« curves »),
// chacun son texte et son nom dans le code. Les clés d'un geste (« onClick »…) nomment des fonctions du projet.
//
// Le cœur en tire un projet dérivé, où chaque élément a une variable de son nom, que le reste de l'outil traite comme une autre
// (codeUi, src/codeui.cpp). Ce module fait de même pour le canevas et pour l'aperçu, avec les mêmes règles : ce que porte une
// forme est dans la table des éléments (resources/ihm.elements.json, « code »). Les constantes, elles, ne se devinent pas ici :
// c'est l'analyse du projet qui les dit (/api/check, « ui »).
//
// Sans DOM : essayé sous Node (tests/editeur.test.mjs) ; tests/test_ui_ihm_textuelle.py le compare au cœur.

import { stylesFor } from './elements.js';
import { viewItems, isDecor, screensOf, pagesOf } from './viewsheet.js';
import { menusOf } from './sheet.js';
import { isBlock, modelOf, sourceOf, isStale, recastBlock, loosenBlock } from './ownmodel.js';
import { rulesOf, followed, readOf, sameLines } from './rules.js';
import { symbols, reserved } from './outline.js';
import { withIncludes, missingHeaders } from './libcall.js';
import { extensionOf, isSourceName } from './skeletons.js';

export const UI_HEADER = 'ui.h';
// La variable qui dit l'écran montré, dans le projet dérivé (kShownScreen, src/codeui.cpp).
const SHOWN_SCREEN = 'filaire-screen';

// Ce que la table des éléments dit au code : « values », les types qu'une forme admet, celui d'office en premier ; « ids », le
// début du nom d'un élément neuf quand ce n'est pas celui de sa forme (elementfields.js la donne en la lisant).
let code = {};
export function setCodeTable(said) {
  code = said || {};
}

// ------------------------------------------------------------------------------------------------------------------
// Ce qu'un élément porte
// ------------------------------------------------------------------------------------------------------------------

// Les types qu'une forme admet. « » : rien — un décor, ou l'horloge qui montre l'heure du PC.
export const valueTypes = (kind) => (kind === 'tabs' ? ['i32'] : kind === 'menu' ? ['string'] : isDecor(kind) ? [''] : code.values?.[kind] || ['']);
export function valueType(item) {
  const types = valueTypes(item.kind);
  return types.includes(item.type) ? item.type : types[0];
}
// Ce qu'est un de ces types, en deux mots ; d'une horloge, ce qu'elle montre.
const TYPE_NAMES = {
  bool: 'Vrai ou faux', f64: 'Nombre', i32: 'Entier', enum: 'Un choix', string: 'Texte', 'string[]': 'Des textes', 'f64[]': 'Des nombres', 'f64[][]': 'Des nombres',
  'string[][]': 'Des textes', 'c64[][]': 'Des points', image: 'Une image',
};
export const typeName = (kind, type) => (kind === 'clock' ? (type ? 'L\'instant que dit le programme' : 'L\'heure du PC') : TYPE_NAMES[type] || type);

// Ce qui se range dans une liste, à soi : les choix d'une liste déroulante, les courbes d'un graphe ; au-delà de tant, le reste ne sert pas.
const LISTS = { select: ['choices', 1000], chart: ['curves', 16], graph: ['curves', Infinity], xy: ['curves', Infinity] };
export const listKey = (kind) => LISTS[kind]?.[0] || '';
export const mostOf = (kind) => LISTS[kind]?.[1] ?? 0;

// Une telle liste : [{ id, title }] ; id : son nom dans le code ; title : ce qu'on en montre. Un texte seul est les deux : son id est vide.
export function namedTexts(list) {
  const said = (v) => (typeof v === 'string' ? v : typeof v === 'number' ? String(v) : '');
  return (Array.isArray(list) ? list : []).map((one) => {
    const pair = one && typeof one === 'object';
    const id = pair ? said(one.id).trim() : '';
    const title = pair ? (typeof one.title === 'string' ? one.title : '') : said(one);
    return { id, title: title.trim() ? title : id };
  });
}
// … et ce que le modèle en garde : un texte seul, quand il est aussi le nom.
export const keptTexts = (list) => list.map(({ id, title }) => (id && id !== title ? { id, title } : title));

// Les choix ou les courbes d'un élément, tels que sa fenêtre les montre.
export const textsOf = (item) => (listKey(item.kind) ? namedTexts(item[listKey(item.kind)]).slice(0, mostOf(item.kind)) : []);
// Les courbes d'un graphe déroulant : une, que rien ne nomme, tant qu'il n'en dit pas.
export const curvesOf = (item) => (item.kind === 'chart' ? Math.max(1, textsOf(item).length) : textsOf(item).length);

// Sa forme l'admet-elle comme commande, que l'utilisateur règle (control), ou comme indicateur ?
export function canBe(item, control) {
  const type = valueType(item);
  if (!type) return false;
  if (isDecor(item.kind) || type === 'enum') return control;   // des onglets, une barre de menus, une liste déroulante
  return stylesFor(type, control, () => []).some(([id]) => id === item.kind);
}
export const bothRoles = (item) => canBe(item, true) && canBe(item, false);
export const isControl = (item) => canBe(item, true) && (!canBe(item, false) || item.role === 'control');

// Ce que change une autre forme : l'élément garde ce qu'il porte et son rôle, et prend la taille d'office de cette forme.
export function codeForm(item, kind) {
  const type = valueType(item);
  const next = { ...item, kind, type };
  return { kind, type: type === valueTypes(kind)[0] ? null : type, role: isControl(item) && bothRoles(next) ? 'control' : null, w: null, h: null };
}

const isNumber = (v) => typeof v === 'number' && Number.isFinite(v);
const isText = (v) => typeof v === 'string';
const listOf = (each) => (v) => Array.isArray(v) && v.every(each);
const SAME = { string: isText, 'string[]': listOf(isText), 'f64[]': listOf(isNumber), 'f64[][]': listOf(listOf(isNumber)), 'string[][]': listOf(listOf(isText)) };

// Un nombre que l'utilisateur règle part entre ses bornes : de sa valeur de départ, ou de zéro, ramenée à la plus proche.
function betweenBounds(item, said) {
  const from = said ?? 0;
  const at = Math.min(Math.max(from, isNumber(item.min) ? item.min : -Infinity), isNumber(item.max) ? item.max : Infinity);
  return at === from || !isControl(item) ? said : at;
}

// La valeur de départ d'un élément, ramenée à ce qu'il porte : le rang d'un choix, d'un onglet ; undefined s'il n'en dit pas, ou si
// elle ne lui va pas (settledDefault et betweenBounds, src/codeui.cpp).
export function startOf(item) {
  const { default: said, kind } = item;
  const type = valueType(item);
  if (kind === 'chart') return undefined;
  if (kind !== 'tabs' && (type === 'f64' || type === 'i32')) {
    const at = betweenBounds(item, isNumber(said) ? said : undefined);
    if (type === 'f64' || at === undefined) return at;
    return Math.abs(at) <= 2147483647 ? Math.round(at) : undefined;
  }
  if (said === undefined || said === null) return undefined;
  if (type === 'bool') return typeof said === 'boolean' ? said : isNumber(said) ? said !== 0 : undefined;
  if (type === 'enum' || kind === 'tabs') {
    const parts = kind === 'tabs' ? pagesOf(item) : textsOf(item);
    if (isNumber(said)) return said >= 0 && said < parts.length ? Math.trunc(said) : undefined;
    const k = isText(said) ? parts.findIndex((p) => p.id === said || (kind === 'select' && p.title === said)) : -1;
    return k < 0 ? undefined : k;
  }
  return SAME[type]?.(said) ? said : undefined;
}

// ------------------------------------------------------------------------------------------------------------------
// Le projet dérivé
// ------------------------------------------------------------------------------------------------------------------

// Le type d'une liste déroulante : une énumération à elle, dont chaque choix vaut son rang.
export const choiceType = (id) => `Choix ${id}`;

// Un élément tel qu'on le dessine : { shown, variables, types }. shown : une copie, liée à la variable de son nom ; variables : la
// sienne, et celles des courbes de plus d'un graphe déroulant, ou des branches qu'un arbre attend du programme.
function dressed(item) {
  const type = valueType(item);
  const texts = textsOf(item);
  const shown = { ...item };
  for (const key of ['var', 'more', 'role']) delete shown[key];
  if (listKey(item.kind) === 'curves' && texts.length) shown.names = texts.map((c) => c.title).join('\n');
  if (!type) return { shown, variables: [], types: [] };
  const { id } = item;
  const types = type !== 'enum' ? []
    : [{ id: 't-' + id, kind: 'enum', name: choiceType(id), values: texts.map(({ title }, k) => ({ id: 'v' + k, name: title, value: k })) }];
  const start = startOf(item);
  const own = {
    id, name: id, scope: 'local', type: type === 'enum' ? choiceType(id) : type, role: isControl(item) ? 'control' : 'indicator',
    default: type === 'enum' && start !== undefined ? 'v' + start : start,
  };
  const others = [];
  for (let k = 2; item.kind === 'chart' && k <= curvesOf(item); k++) others.push({ id: `${id}~${k}`, name: `${id} ${k}`, scope: 'local', type, role: 'indicator' });
  if (item.kind === 'tree' && !(Array.isArray(item.nodes) && item.nodes.length)) others.push({ id: id + '~branches', name: id + '~branches', scope: 'local', type: 'string[]', role: 'indicator' });
  shown.var = id;
  if (!isDecor(item.kind)) shown.role = own.role;
  if (others.length) shown.more = others.map((v) => v.id);
  return { shown, variables: [own, ...others], types };
}

const itemsIn = (list) => (Array.isArray(list) ? list : []).filter((it) => it && typeof it === 'object' && typeof it.id === 'string');

// Ce que le projet dérivé déclare, d'après le modèle de la vue : ses variables, et les énumérations de ses listes déroulantes.
export function codeProject(model) {
  const all = itemsIn(model?.items).map(dressed);
  const variables = all.flatMap((x) => x.variables);
  if (screensOf(model).length) variables.push({ id: SHOWN_SCREEN, name: 'Écran montré', scope: 'local', type: 'i32', role: 'control' });
  return { variables, types: all.flatMap((x) => x.types) };
}

// Ces éléments, prêts à dessiner, comme les rend viewItems : « item » reste celui du modèle, « props » est la copie dessinée. Une
// forme convient toujours à ce qu'elle porte.
export const codeItems = (items) => itemsIn(items).flatMap((item) => {
  const { shown, variables } = dressed(item);
  return viewItems([shown], variables, () => []).map((it) => (it.decor ? { ...it, item } : { ...it, item, style: item.kind, unfit: false }));
});

// ------------------------------------------------------------------------------------------------------------------
// Des noms, en anglais
// ------------------------------------------------------------------------------------------------------------------

// Le début du nom d'un élément neuf : « Slider », « LitButton ».
export const codeStem = (kind) => code.ids?.[kind] || kind.charAt(0).toUpperCase() + kind.slice(1);
// … et de ce qui s'ajoute à un élément, ou à la vue.
export const CODE_STEMS = { screen: 'Screen', tab: 'Tab', menu: 'Menu', article: 'Item', branch: 'Branch' };
// Les choix d'une liste déroulante qu'on vient de poser : de quoi voir ce qu'elle fait.
export const firstChoices = () => [1, 2, 3].map((k) => ({ id: 'Choice' + k, title: 'Choix ' + k }));
// Le premier nom libre : « Slider1 », « Slider2 »…
export function freeCode(stem, taken) {
  const used = new Set(taken);
  for (let k = 1; ; k++) if (!used.has(stem + k)) return stem + k;
}

// Un nom de fonction, d'après celui d'un élément : « start-button » donne « StartButton ».
const inCamel = (id) => id.split(/[^A-Za-z0-9]+/).filter(Boolean).map((w) => w[0].toUpperCase() + w.slice(1)).join('');
// Ce qui appelle une fonction : la fin de son nom ; ce qu'en dit le commentaire écrit au-dessus d'elle ; ce que l'événement dit de plus.
const CALLS = {
  on: ['', 'a réglé', ''],
  onClick: ['Click', 'a cliqué sur', 'event->x, event->y : où, en pixels'],
  onDouble: ['DoubleClick', 'a fait un double clic sur', 'event->x, event->y : où, en pixels'],
  onKey: ['Key', 'a frappé une touche dans', 'event->key : "A", "Enter", "Ctrl+S"'],
  onFocus: ['Focus', 'amène le clavier à', ''],
  onBlur: ['Blur', 'retire le clavier à', ''],
  onCell: ['Cell', 'a changé une case de', 'event->row, event->col : laquelle ; event->text : ce qu\'elle contient'],
  onPick: ['Pick', 'a choisi une case de', 'event->row, event->col : laquelle'],
  onOpen: ['Open', 'a ouvert une branche de', 'event->name : laquelle'],
  onFold: ['Fold', 'a refermé une branche de', 'event->name : laquelle'],
  onClose: ['Close', 'a fermé', ''],
};
// Ce qu'un changement dit de la valeur, selon la forme de l'élément, sinon selon le type de ce qu'il porte.
const CHANGED = {
  tabs: 'event->item : l\'onglet montré', menu: 'event->item : l\'article choisi', tree: 'event->item : la branche choisie ; event->text : son nom',
  files: 'event->text : le chemin choisi', bool: 'event->value : 1 ou 0', f64: 'event->value : sa nouvelle valeur', i32: 'event->value : sa nouvelle valeur',
  enum: 'event->item : le choix', string: 'event->text : son nouveau texte',
};

// Le nom proposé pour la fonction d'un geste : « OnSpeed », « OnSpeedClick », « OnClose » pour la fenêtre du programme ; d'un article de
// menu, « OnOpen », avec le nom de sa barre s'il est pris. id : l'élément, ou rien, la fenêtre. taken : les fonctions du projet.
export function functionName({ id = '', key = 'on', article = '' }, taken = []) {
  const [end] = CALLS[key] || CALLS.on;
  const name = article ? 'On' + inCamel(article) : id ? 'On' + inCamel(id) + end : key === 'onClose' ? 'OnClose' : 'OnWindow' + end;
  const used = new Set(taken);
  if (!used.has(name)) return name;
  const longer = article && id ? 'On' + inCamel(id) + inCamel(article) : name;
  return used.has(longer) ? freeCode(longer, taken) : longer;
}

// Des éléments copiés d'une IHM d'une autre sorte : celle d'un projet à diagrammes, posés dans celle d'un projet textuel (toCode), ou
// l'inverse. Chacun garde son dessin, et perd ce qui le liait au programme : sa variable et ses VI ; sa valeur et ses fonctions. Ses
// réglages qui suivaient une valeur (« rules ») en attendent une autre. Un groupe n'existe que par sa variable.
export const rehomed = (items, toCode) => items.filter((item) => !toCode || item.kind !== 'group').map((item) => {
  const control = toCode ? item.role === 'control' : isControl(item);
  const out = { ...item };
  for (const key of ['var', 'more', 'role', 'type', 'default', 'choices', 'curves', ...Object.keys(CALLS)]) delete out[key];
  if (toCode ? control && bothRoles(out) : !isDecor(item.kind)) out.role = control ? 'control' : 'indicator';
  if (toCode && item.kind === 'select') out.choices = firstChoices();
  if (item.rules) out.rules = rulesOf(item).map(({ var: _, ...rule }) => rule);
  if (Array.isArray(item.menus)) {
    const mute = ({ on, ...entry }) => (Array.isArray(entry.items) ? { ...entry, items: entry.items.map(mute) } : entry);
    out.menus = item.menus.map(mute);
  }
  return out;
});

// Un élément à soi (ownmodel.js), tel que l'IHM d'un projet textuel le pose : il n'a pas de valeur à lier, chacune de ses pièces porte la
// sienne, du type de celle qu'elle montrait quand sa forme l'admet ; les courbes d'un graphe déroulant ont les noms des leurs. Seules lui
// restent les valeurs que suivent des réglages : chacune dit la pièce qui la porte (« piece »), celle qui la montrait ; sinon une de plus,
// invisible, que le programme règle comme les autres.
export function ownToCode(given) {
  const element = modelOf(given);
  const values = new Map(element.values.map((v) => [v.id, v]));
  const was = new Map(element.items.map((it) => [it.id, it]));
  const items = rehomed(element.items, true).map((it) => {
    const { var: shown, more, rules } = was.get(it.id);
    const type = values.get(shown)?.type;
    if (type !== valueTypes(it.kind)[0] && valueTypes(it.kind).includes(type)) it.type = type;
    if (it.kind === 'chart' && more?.length) it.curves = [shown, ...more].map((id) => values.get(id)?.name || id);
    if (rules) it.rules = rules;
    return it;
  });
  const wanted = element.values.filter((v) => items.some((it) => followed(it).includes(v.id)));
  return {
    ...element, items,
    values: wanted.map((v) => {
      const holds = (it) => was.get(it.id)?.var === v.id && (v.type ? sameLines(valueType(it), v.type) : valueType(it) === 'enum');
      const piece = items.find(holds)?.id || carrier(v, items);
      return { ...v, ...(piece ? { piece } : {}) };
    }),
  };
}
// La pièce de plus qui porte une valeur que l'élément suit sans la montrer : elle rejoint les autres, au coin, et ne se voit pas dans la
// fenêtre. Rend son nom ; rien pour une valeur dont le type est d'un autre projet.
function carrier({ id, name, type }, items) {
  const kind = { exact: type === 'string' ? 'text' : 'led', along: 'field' }[readOf(type)];
  if (!kind) return '';
  const item = { id, kind, x: 0, y: 0, w: kind === 'led' ? 20 : 80, h: 20, label: name, hideLabel: true, invisible: true, ...(type === 'i32' ? { type } : {}) };
  for (let k = 2; items.some((it) => it.id === item.id); k++) item.id = `${id}_${k}`;
  items.push(item);
  return item.id;
}
// Et l'inverse, pour garder comme élément ce qui est posé là : { items, variables }, où chacun montre une variable de son nom.
export function codeToOwn(items) {
  const all = itemsIn(items).map(dressed);
  return {
    items: rehomed(itemsIn(items), false).map((item, k) => {
      for (const key of ['var', 'more', 'names', 'rules']) if (all[k].shown[key]) item[key] = all[k].shown[key];
      return item;
    }),
    variables: all.flatMap((x) => x.variables),
  };
}

// Une liste déroulante a changé de choix : rankOf(rang d'avant) -> celui d'à présent, −1 s'il n'y est plus. Les réglages qui la suivent
// suivent les mêmes choix. Rend ce qui change aux éléments, [[id, { rules }], …].
export function reranked(items, key, rankOf) {
  const line = ([at, to]) => {
    const now = /^v\d+$/.test(at) ? rankOf(Number(at.slice(1))) : -1;
    return now < 0 ? null : ['v' + now, to];
  };
  return itemsIn(items).filter((it) => followed(it).includes(key))
    .map((it) => [it.id, { rules: rulesOf(it).map((rule) => (rule.var === key ? { ...rule, map: rule.map.map(line).filter(Boolean) } : rule)) }]);
}

// Des éléments copiés, collés dans une IHM de l'autre sorte (toCode : celle d'un projet textuel). Un élément à soi y a son modèle, tel que
// cette sorte le pose ; vers un projet à diagrammes, c'est celui de la bibliothèque (elements), s'il n'a pas changé depuis : le bloc de l'IHM
// d'un projet textuel ne sait plus quelles valeurs il attendait. Sinon, ses pièces deviennent des éléments comme les autres.
export function recast(items, toCode, elements = []) {
  const out = rehomed(items, toCode);
  for (const root of out.filter(isBlock)) {
    const source = toCode ? null : sourceOf(root, elements);
    if (toCode) recastBlock(out, root.id, ownToCode(root.from));
    else if (source && !isStale(root, ownToCode(source))) recastBlock(out, root.id, source);
    else loosenBlock(out, root.id);
  }
  return out;
}

// Ce qui ne va pas dans un nom de fonction, ou rien (isUiFunction, src/codeui.cpp, qui connaît aussi les noms du système).
export function functionProblem(name) {
  if (!name) return 'Donnez un nom à cette fonction.';
  if (!/^[A-Za-z_]\w*$/.test(name)) return 'Des lettres sans accent, des chiffres et « _ », sans commencer par un chiffre.';
  if (name === 'main') return 'main est la fonction par laquelle le programme commence.';
  if (/^ui_/i.test(name) || name === 'UiEvent' || name === 'UiFunction') return 'ui.h garde pour lui les noms qui commencent par « ui_ ».';
  if (reserved(name)) return 'C\'est un mot du C ou du C++.';
  return '';
}

// ------------------------------------------------------------------------------------------------------------------
// Les fonctions du projet
// ------------------------------------------------------------------------------------------------------------------

// Celles d'un texte que l'IHM peut appeler, « void OnStart(const UiEvent *event) { … } » : [{ name, line }].
export const handlersIn = (text) => (text.includes('UiEvent') ? symbols(text) : [])
  .filter((s) => s.kind === 'function' && !s.decl && !s.member && s.params?.length === 1 && /\bUiEvent\b/.test(s.params[0]) && !/\bstatic\b/.test(s.text || ''))
  .map((s) => ({ name: s.name, line: s.line }));

// La source où écrire une fonction neuve, parmi celles du projet ([{ name, text }]) : celle qui en a déjà le plus ; à défaut celle qui
// inclut ui.h, celle de main, la première.
export function homeOfHandlers(sources) {
  const list = sources.filter((s) => isSourceName(s.name));
  const rank = (s) => handlersIn(s.text).length * 4 + (/^\s*#\s*include\s+"(?:[^"]*\/)?ui\.h"/m.test(s.text) ? 2 : 0) + (/\bmain\s*\(/.test(s.text) ? 1 : 0);
  return list.reduce((best, s) => (!best || rank(s) > rank(best) ? s : best), null)?.name || '';
}

// Le texte d'une fonction neuve : ce qui l'appelle, ce qu'elle reçoit, son corps à écrire. about : { key, said, kind, type } — said,
// l'élément tel que l'utilisateur le voit ; kind, sa forme ; type, ce qu'il porte ; article : un article de menu. c : une source en C.
export function functionText(name, { key = 'on', said = '', kind = '', type = '', article = '' }, c) {
  const [, does, more] = CALLS[key] || CALLS.on;
  const comment = (text) => (c ? `/* ${text.replace(/\*\//g, '* /')} */` : `// ${text}`);
  const what = article ? `L'utilisateur a choisi « ${article} »${said ? ` dans « ${said} »` : ''}.`
    : `L'utilisateur ${does} ${said ? `« ${said} »` : 'la fenêtre'}.`;
  const gives = article ? '' : more || (key === 'on' ? CHANGED[kind] || CHANGED[type] || '' : '');
  const oneLine = (text) => text.replace(/\s+/g, ' ');
  return `${comment(oneLine(what))}\nvoid ${name}(const UiEvent *event)\n{\n    (void)event;${gives ? '    ' + comment(gives) : ''}\n}\n`;
}

// Les changements qui ajoutent une fonction à la fin d'une source, avec #include "ui.h" s'il lui manque : [{ from, to, text, a, b }], à
// faire dans l'ordre (codeview.js) ; la sélection [a, b[ du dernier est le corps de la fonction. file : la source ; reached : les
// en-têtes qu'elle a déjà par ceux du projet ; header : le nom sous lequel elle inclut ui.h.
export function withFunction(text, name, about, { file, reached = [], header = UI_HEADER }) {
  const body = functionText(name, about, extensionOf(file) === 'c');
  const end = text.trimEnd().length;
  const lead = end ? '\n\n' : '';
  const at = body.indexOf('(void)event;');
  const own = end + lead.length;
  const change = { from: end, to: text.length, text: lead + body, a: own + at, b: own + at + '(void)event;'.length };
  return withIncludes(text, change, missingHeaders(text, [{ name: header, quoted: true }], reached));
}

// ------------------------------------------------------------------------------------------------------------------
// Ce que le programme en écrit
// ------------------------------------------------------------------------------------------------------------------

// Les lignes qui lisent et qui écrivent un élément, pour sa fiche : [[ce qu'elle fait, le code]]. constant : la sienne ; parts : celles de
// ses choix, de ses onglets, de ses courbes, dans leur ordre.
export function codeLines(item, constant, parts = []) {
  const { kind } = item;
  const type = valueType(item);
  const control = isControl(item);
  const first = parts[1] || parts[0] || '0';
  const one = parts[0] || '0';
  switch (kind) {
    case 'popup': return [['Ouvrir', `ui_show(${constant});`], ['Fermer', `ui_hide(${constant});`]];
    case 'label': return [['Écrire', `ui_set_text(${constant}, "Texte");`]];
    case 'menu': return [['Savoir', parts.length ? `event->item == ${one}` : `ui_get_int(${constant})`]];
    case 'button': return [['Nommer', `ui_set_text(${constant}, "Texte");`], ['Griser', `ui_enable(${constant}, 0);`]];
    case 'chart': return curvesOf(item) > 1 ? [['Ajouter', `ui_set_array(${constant}, values, ${curvesOf(item)});`]] : [['Ajouter', `ui_set(${constant}, value);`]];
    case 'graph': return [['Tracer', `ui_set_curve(${constant}, ${one}, y, count);`]];
    case 'xy': return [['Tracer', `ui_set_xy(${constant}, ${one}, x, y, count);`]];
    case 'picture': return [['Lire un fichier', `ui_load_image(${constant}, "photo.png");`], ['Dessiner', `ui_set_image(${constant}, pixels, width, height);`]];
    case 'tree': return parts.length ? [...(control ? [['Lire', `ui_get_int(${constant})`]] : []), ['Choisir', `ui_set(${constant}, ${first});`]]
      : [['Remplir', `ui_set_items(${constant}, paths, count);`], ...(control ? [['Lire', `ui_get_text(${constant})`]] : []), ['Choisir', `ui_set_text(${constant}, "Moteur/Vitesse");`]];
    case 'list': return type === 'f64[]' ? [['Remplir', `ui_set_array(${constant}, values, count);`]] : [['Remplir', `ui_set_items(${constant}, texts, count);`], ['Ajouter', `ui_append(${constant}, "Texte");`]];
    case 'table': return type === 'string[][]' ? [['Lire', `ui_get_cell_text(${constant}, row, col)`], ['Écrire', `ui_set_cell_text(${constant}, row, col, "Texte");`]]
      : [['Lire', `ui_get_cell(${constant}, row, col)`], ['Écrire', `ui_set_cell(${constant}, row, col, 12.5);`]];
    default: break;
  }
  if (type === 'enum' || kind === 'tabs') return [['Lire', `ui_get_int(${constant})`], ['Écrire', `ui_set(${constant}, ${first});`]];
  if (type === 'string') return [...(control ? [['Lire', `ui_get_text(${constant})`]] : []), ['Écrire', `ui_set_text(${constant}, "Texte");`]];
  if (type === 'bool') return [...(control ? [['Lire', `ui_get_int(${constant})`]] : []), ['Écrire', `ui_set(${constant}, 1);`]];
  if (type === 'i32') return [...(control ? [['Lire', `ui_get_int(${constant})`]] : []), ['Écrire', `ui_set(${constant}, 12);`]];
  if (type === 'f64') return [...(control ? [['Lire', `ui_get(${constant})`]] : []), ['Écrire', `ui_set(${constant}, 12.5);`]];
  return [['Montrer', `ui_show(${constant});`], ['Cacher', `ui_hide(${constant});`]];
}

// ------------------------------------------------------------------------------------------------------------------
// Un nom changé dans le dessin, suivi dans les sources
// ------------------------------------------------------------------------------------------------------------------

// Les constantes que des gestes du designer ont changées, d'une analyse du projet à la suivante (/api/check, « ui ») : Map(l'ancienne → la
// nouvelle). moved : les éléments qui ont changé d'ID, l'ancien → le nouveau. Un choix, une courbe, un onglet, une branche, un article, un
// écran se retrouve à son nom, sinon à sa place dans la liste. null tant que deux noms donnent la même constante : on ne sait plus laquelle
// est à qui.
export function movedConstants(before, after, moved = new Map()) {
  const all = (ui) => [...Object.values(ui?.elements || {}), { parts: ui?.screens }].flatMap((e) => [e.constant, ...(e.parts || []).map((p) => p.constant)]).filter(Boolean);
  const [had, has] = [all(before), all(after)];
  if (new Set(has).size < has.length) return null;
  const out = new Map();
  const follow = (was, is) => {
    if (was && is && was !== is && had.indexOf(was) === had.lastIndexOf(was)) out.set(was, is);
  };
  const followParts = (was = [], is = []) => was.forEach((part, k) => {
    const placed = was.length === is.length && !was.some((p) => p.name === is[k].name) ? is[k] : null;
    follow(part.constant, (is.find((p) => p.name === part.name) || placed)?.constant);
  });
  for (const [id, element] of Object.entries(before?.elements || {})) {
    const now = after?.elements?.[moved.get(id) ?? id];
    if (!now) continue;
    follow(element.constant, now.constant);
    followParts(element.parts, now.parts);
  }
  followParts(before?.screens, after?.screens);
  return out;
}

// Une source où ces constantes ont changé de nom : { from, to, text, count, at } — le morceau qui change, ce qu'il devient, combien de places,
// et où va le curseur qui était là —, ou null.
export function withConstants(source, pairs) {
  const found = [...source.matchAll(/\bUI_\w+/g)].filter((m) => pairs.has(m[0]));
  if (!found.length) return null;
  const from = found[0].index;
  let to = from;
  let text = '';
  for (const m of found) {
    text += source.slice(to, m.index) + pairs.get(m[0]);
    to = m.index + m[0].length;
  }
  const at = (caret) => found.reduce((moved, m) => (m.index + m[0].length <= caret ? moved + pairs.get(m[0]).length - m[0].length : moved), caret);
  return { from, to, text, count: found.length, at };
}

// Les articles d'une barre de menus, dans l'ordre de leurs rangs, comme le cœur les compte : [{ id, title, menu }] ; un menu sans
// article en est un.
export const articlesOf = (item) => menusOf(item).flatMap((menu) => {
  const items = (Array.isArray(menu.items) ? menu.items : []).filter((a) => a && !a.sep);
  return Array.isArray(menu.items) && menu.items.length ? items.map((a) => ({ id: a.id, title: a.title || a.id, menu: menu.title || menu.id })) : [{ id: menu.id, title: menu.title || menu.id, menu: '' }];
});
