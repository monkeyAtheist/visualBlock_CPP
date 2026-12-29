// viewsheet.js — la feuille d'une vue web dessinée : ses éléments, chacun à sa place.
//
// Ce module est ce que l'éditeur de la vue (designer.js) et la page d'un programme dont la vue est dessinée (vue.js) ont
// en commun : le même modèle (vue.ihm.json, ses « items »), dessiné par le même code. Comme sheet.js pour une face-avant,
// il ne connaît ni l'éditeur ni le programme : ce qu'il lui faut du VI principal lui est donné (les variables que la vue
// peut montrer, les types du projet), et ce qui change de l'un à l'autre aussi (d'où vient une image, comment se pose un
// bloc de HTML, où va un réglage).
//
// Un élément du modèle : { id, kind, screen, var, role, x, y, w, h, …ses réglages }. « kind » est la forme d'un élément lié
// — celles des éléments d'une face-avant (elements.js) — ou la sorte d'un décor ; « var », la variable qu'il montre, par
// son identifiant ou par son nom ; ses réglages, ceux d'un élément de face-avant (libellé, unité, bornes, action d'un
// bouton, tracé d'un graphe…).
//
// Une vue peut avoir plusieurs écrans (« screens » : [{ id, title }]) : la fenêtre en montre un à la fois. Un élément dit
// l'écran où il est (« screen ») ; sans rien dire, il est sur tous. Deux décors mènent d'un écran à l'autre : la barre
// d'écrans (« nav »), un onglet par écran, et le bouton d'écran (« goto », « to »). Ce module les dessine ; c'est la page
// qui change d'écran (vue.js), d'après ce que chacun dit sur sa balise : data-ecran, l'écran d'une boîte ; data-vers, où
// mène un onglet ou un bouton.

import { h } from './util.js';
import { createElement, onPanel, stylesFor, styleOf, defaultSize } from './elements.js';
import { plotStyles, trailSeries } from './plot.js';
import { colorOf } from './scale.js';
import { historyOf, settle, refocus } from './sheet.js';

// Les formes d'un élément lié, et leur nom.
export const FORMS = {
  button: 'Bouton', switch: 'Interrupteur', check: 'Case à cocher', led: 'Voyant', field: 'Champ', slider: 'Glissière', bar: 'Barre',
  select: 'Liste déroulante', text: 'Texte', list: 'Liste', group: 'Groupe', chart: 'Graphe déroulant', graph: 'Graphe', xy: 'Graphe XY',
  rocker: 'Interrupteur à bascule', toggle: 'Interrupteur à levier', lit: 'Bouton lumineux', knob: 'Bouton rotatif',
  gauge: 'Cadran', tank: 'Réservoir', thermo: 'Thermomètre', big: 'Grand afficheur',
};
// Les décors : ce qui ne montre aucune variable. Les deux derniers mènent d'un écran à l'autre.
export const DECORS = { label: 'Texte', frame: 'Cadre', image: 'Image', html: 'Bloc HTML', nav: 'Barre d\'écrans', goto: 'Bouton d\'écran' };
export const isDecor = (kind) => kind in DECORS;
export const movesScreen = (kind) => kind === 'nav' || kind === 'goto';

// Les écrans d'un modèle : ceux qui ont un nom, dans l'ordre. Aucun : la vue n'a qu'un écran, qui ne se nomme pas.
export const screensOf = (model) => (Array.isArray(model?.screens) ? model.screens.filter((x) => x && typeof x.id === 'string' && x.id) : []);
// Un élément se voit-il sur cet écran ? Celui qui ne dit pas son écran se voit sur tous ; sans écran donné, tout se voit.
export const onScreen = (item, screen) => !screen || !item.screen || item.screen === screen;
// Où mène un bouton d'écran (« to ») : le nom d'un écran, « +1 » le suivant, « -1 » le précédent, à partir de celui
// qu'on voit. Rend le nom de l'écran, ou rien s'il n'y en a pas.
export function screenTo(screens, current, to) {
  if (to === '+1' || to === '-1') return screens[screens.findIndex((x) => x.id === current) + Number(to)]?.id || '';
  return screens.find((x) => x.id === to)?.id || '';
}
// Ce qu'un bouton d'écran porte, quand il ne le dit pas : le titre de l'écran où il mène.
export function gotoText(item, screens) {
  if (item.text) return String(item.text);
  if (item.to === '+1') return 'Suivant';
  if (item.to === '-1') return 'Précédent';
  const target = screens.find((x) => x.id === item.to);
  return target ? target.title || target.id : 'Écran';
}

// Ce qu'un élément montre tant qu'il n'est lié à aucune variable : [type, commande ?]. Une liste déroulante et un groupe
// n'existent que par leur variable — une énumération, un cluster.
const SAMPLES = {
  button: ['bool', true], switch: ['bool', true], check: ['bool', true], led: ['bool', false],
  field: ['f64', true], slider: ['f64', true], bar: ['f64', false],
  text: ['string', false], list: ['f64[]', false],
  chart: ['f64', false], graph: ['f64[]', false], xy: ['c64[]', false],
  rocker: ['bool', true], toggle: ['bool', true], lit: ['bool', true], knob: ['f64', true],
  gauge: ['f64', false], tank: ['f64', false], thermo: ['f64', false], big: ['f64', false],
};

// La variable qu'un élément nomme : par son identifiant, sinon par son nom ; une variable du VI principal d'abord, sinon
// une variable globale du projet (« scope: 'global' ») — comme le cœur, src/view.cpp.
export function variableOf(variables, said) {
  if (!said) return null;
  const own = variables.filter((v) => v.scope !== 'global');
  const globals = variables.filter((v) => v.scope === 'global');
  return own.find((v) => v.id === said) || own.find((v) => v.name === said) || globals.find((v) => v.id === said) || globals.find((v) => v.name === said) || null;
}

// La vue choisit le rôle d'une variable locale et celui d'une variable globale ; une constante du projet ne se règle pas.
export const roleChosen = (v) => v.scope === 'local' || (v.scope === 'global' && !v.const);

// Le rôle d'une variable dans une vue : une entrée est une commande, une sortie un indicateur ; une variable locale et une
// variable globale ont celui que la vue leur donne — par « vars », sinon par le premier élément qui la montre —, un
// indicateur d'office ; une constante du projet est un indicateur.
export function roleIn(model, v) {
  if (v.scope === 'global' && v.const) return 'indicator';
  if (!roleChosen(v)) return v.scope === 'out' ? 'indicator' : 'control';
  const named = (said) => said === v.id || said === v.name;
  const line = (Array.isArray(model.vars) ? model.vars : []).find((x) => named(x.var));
  if (line) return line.role === 'control' ? 'control' : 'indicator';
  const item = (Array.isArray(model.items) ? model.items : []).find((x) => !isDecor(x.kind) && named(x.var));
  return item?.role === 'control' ? 'control' : 'indicator';
}

// La vue nomme-t-elle cette variable globale — par un élément, par ce qu'un graphe trace en plus, par « vars », par sa
// commande d'arrêt ? own : les variables du VI principal, qui l'emportent sur une globale de même identifiant ou de même
// nom (comme le cœur : viewNames, src/view.cpp).
export function namesGlobal(model, g, own = []) {
  const names = (said) => typeof said === 'string' && (said === g.id || said === g.name) && !own.some((v) => v.id === said || v.name === said);
  if (names(model?.window?.stop) || (screensOf(model).length && names(model?.window?.screen))) return true;
  if ((Array.isArray(model?.vars) ? model.vars : []).some((x) => names(x?.var))) return true;
  return (Array.isArray(model?.items) ? model.items : []).some((it) => it && !isDecor(it.kind) && (names(it.var) || (Array.isArray(it.more) && it.more.some(names))));
}

// Les formes qui conviennent à une variable, celle d'office en premier : [identifiant, nom].
export const formsFor = (type, control, fields) => stylesFor(type, control, fields);

// Les éléments d'une vue, prêts à dessiner. items : ceux du modèle ; variables : celles que la vue peut montrer, chacune
// { id, name, scope, type, role ('control' ou 'indicator'), default, base }, et « const » pour une constante du projet ;
// fields(nom) : les champs d'un cluster du projet.
// Un décor : { key, item, props, decor }. Un élément : { key, item, props, v, type, control, style } — et, s'il n'est lié
// à rien, « loose » : v n'est alors que de quoi le dessiner ; « missing » dit qu'il nomme une variable qu'on n'a pas, ou
// qui ne se montre pas ; « unfit », que sa forme ne convient pas à sa variable : il prend la forme d'office.
export function viewItems(items, variables, fields) {
  const list = [];
  for (const item of Array.isArray(items) ? items : []) {
    if (!item || typeof item !== 'object' || typeof item.id !== 'string') continue;
    if (isDecor(item.kind)) {
      list.push({ key: item.id, item, props: item, decor: item.kind });
      continue;
    }
    if (!(item.kind in FORMS)) continue;
    const v = variableOf(variables, item.var);
    if (v && onPanel(v.type)) {
      const control = v.role === 'control';
      const style = styleOf(v.type, control, item.kind, fields);
      list.push({ key: item.id, item, props: item, v, type: v.type, control, style, unfit: style !== item.kind });
      continue;
    }
    const sample = SAMPLES[item.kind];
    const control = item.role ? item.role === 'control' : !!sample?.[1];
    list.push({
      key: item.id, item, props: item, loose: true, missing: !!item.var, control,
      v: { id: '', name: item.label || nameOf(item.kind, control), scope: 'local' },
      type: sample ? sample[0] : null, style: item.kind,
    });
  }
  return list;
}

// Le nom d'une forme, selon son rôle : un champ est un afficheur quand le diagramme l'écrit.
export function nameOf(kind, control) {
  if (kind === 'field') return control ? 'Champ' : 'Afficheur';
  if (kind === 'text') return control ? 'Champ de texte' : 'Afficheur de texte';
  if (kind === 'check' && !control) return 'Case';
  return FORMS[kind] || DECORS[kind] || kind;
}

// Les indicateurs qu'un graphe peut tracer avec le sien : ceux que la vue peut montrer, et qui se tracent de la même façon.
export const moreChoices = (it, variables, fields) => (it.decor || it.loose ? []
  : variables.filter((v) => v.role !== 'control' && v.id !== it.v.id && onPanel(v.type) && plotStyles(v.type, fields).includes(it.style)));

// Ceux qu'il trace (« more », dans cet ordre).
export function moreOf(it, variables, fields) {
  const choices = moreChoices(it, variables, fields);
  const picked = (Array.isArray(it.props.more) ? it.props.more : []).map((said) => choices.find((v) => v.id === said) || choices.find((v) => v.name === said));
  return picked.filter((v, k) => v && picked.indexOf(v) === k);
}

// Les courbes d'un graphe déroulant, d'après les traces de ses variables (trailOf(identifiant) : sa trace, ou rien).
export function trailsOf(it, variables, fields, trailOf) {
  const mode = it.props.xMode === 'time' ? 'time' : 'index';
  return [it.v, ...moreOf(it, variables, fields)].map((v, k) => trailSeries(trailOf(v.id) || null, k === 0 ? it.props.label || v.name : v.name, mode, historyOf(it)));
}

// La taille d'office d'un élément, en pixels : sa largeur, et sa hauteur quand elle se règle (0 : celle de son contenu).
export function sizeOf(it) {
  if (it.decor === 'frame') return { w: 240, h: 160 };
  if (it.decor === 'html') return { w: 240, h: 120 };
  if (it.decor || !it.type) return { w: it.decor ? 0 : 170, h: 0 };
  return defaultSize(it.type, it.control, it.style, it.props);
}

// Le corps d'un décor.
function decorNode(it, o) {
  const item = it.item;
  if (it.decor === 'frame') return h('div', { class: 'fd fd-frame' }, item.text ? h('span', { class: 'fd-title' }, item.text) : null);
  if (movesScreen(it.decor)) {
    // screens : les écrans de la vue ; screen : celui qu'on voit. Chaque onglet, chaque bouton dit où il mène (data-vers).
    const screens = Array.isArray(o.screens) ? o.screens : [];
    if (it.decor === 'goto') return h('button', { type: 'button', class: 'fd fd-goto', dataset: { vers: typeof item.to === 'string' ? item.to : '' } }, gotoText(item, screens));
    return h('div', { class: 'fd fd-nav' + (item.dir === 'v' ? ' vertical' : ''), role: 'navigation', 'aria-label': 'Écrans' },
      screens.length ? screens.map((x) => h('button', {
        type: 'button', class: 'fd-nav-tab' + (x.id === o.screen ? ' on' : ''), dataset: { vers: x.id }, 'aria-current': x.id === o.screen ? 'page' : null,
      }, x.title || x.id)) : h('span', { class: 'fd-nav-none' }, 'Barre d\'écrans'));
  }
  if (it.decor === 'image') {
    if (!item.src) return h('div', { class: 'fd fd-image fd-empty' }, 'Image');
    // image(src) : l'adresse de ce fichier du dossier de la vue ; rien : qui dessine la donnera à l'image (data-file).
    const src = o.image ? o.image(String(item.src)) : String(item.src);
    return h('img', { class: 'fd fd-image', src: src || null, alt: item.alt || '', draggable: 'false', dataset: { file: String(item.src) } });
  }
  if (it.decor === 'html') {
    const node = h('div', { class: 'fd fd-html' });
    if (o.html) o.html(node, typeof item.html === 'string' ? item.html : '');
    return node;
  }
  // Un texte sans rien garde de quoi le voir et le saisir ; celui que le diagramme a écrit se montre tel quel, même vide.
  const node = h('div', { class: 'fd fd-text' }, item.text || (it.written && 'text' in it.written ? '' : 'Texte'));
  const size = Math.round(Number(item.size));
  if (size >= 6 && size <= 400) node.style.fontSize = size + 'px';
  if (item.bold === false) node.style.fontWeight = '400';
  if (['left', 'center', 'right'].includes(item.align)) node.style.textAlign = item.align;
  if (colorOf(item.color)) node.style.color = colorOf(item.color);
  return node;
}

// Le rang de tabulation d'un élément (« tab », un entier à partir de 1), ou 0 : il n'en a pas. La touche Tab passe d'abord
// par les éléments qui ont un rang, du plus petit au plus grand, puis par les autres, dans l'ordre du dessin.
export function tabRank(item) {
  const rank = Math.round(Number(item?.tab));
  return rank >= 1 && rank <= 32767 ? rank : 0;
}

// Donne son rang à tout ce qui prend le clavier dans la boîte d'un élément — ses champs, ses boutons, ses listes ; ce
// que l'élément redessine ensuite (les champs d'un groupe, les lignes d'un tableau) le reprend. Ce qui refuse le clavier
// (tabindex="-1") le refuse toujours.
function rankBox(box, item) {
  const rank = tabRank(item);
  if (!rank) return;
  const apply = () => {
    for (const node of box.querySelectorAll('input, select, textarea, button, a[href], [tabindex]')) {
      if (node.tabIndex >= 0 && node.tabIndex !== rank) node.tabIndex = rank;
    }
  };
  apply();
  new MutationObserver(apply).observe(box, { childList: true, subtree: true });
}

// Le corps d'un élément — celui d'un décor, ce qui tient la place d'une liste déroulante ou d'un groupe sans leur variable,
// ou un élément de face-avant — et de quoi le régler (handle ; rien pour les deux premiers).
function bodyOf(it, o) {
  if (it.decor) return { node: decorNode(it, o), handle: null };
  // Une liste déroulante, un groupe, sans leur variable : il n'y a rien à dessiner que leur place.
  if (!it.type) return { node: h('div', { class: 'fe fe-loose' }, h('div', { class: 'fe-label' }, it.v.name), h('div', { class: 'fe-note' }, 'À lier à une variable')), handle: null };
  const base = it.v.base && !it.props.base ? { ...it.props, base: it.v.base } : it.props;
  const handle = createElement({ type: it.type, control: it.control, style: it.style, props: base, name: it.v.name, global: it.v.scope === 'global' }, {
    fields: o.fields,
    onInput: (message) => o.onInput?.(it, message),
    more: () => moreOf(it, o.variables, o.fields).map((v) => ({ name: v.name, type: v.type, value: o.value({ v, type: v.type, control: false }) })),
    trails: () => (it.loose ? [] : trailsOf(it, o.variables, o.fields, o.trailOf || (() => null))),
    view: o.viewOf ? o.viewOf(it.key) : {},
  });
  handle.set(o.value(it), false);
  return { node: handle.root, handle };
}

// Ce qu'un élément dessiné suit : un graphe, sa variable et celles qu'il trace avec elle.
const sourcesOf = (it, handle, o) => (handle?.graph && !it.loose ? [it.v.id, ...moreOf(it, o.variables, o.fields).map((v) => v.id)] : null);

// Donne à la boîte d'un élément sa place et sa taille : celles de ses réglages, sinon sa taille d'office, qu'elle rend.
function placeBox(box, it) {
  const size = sizeOf(it);
  const w = it.item.w > 0 ? it.item.w : size.w;
  const tall = it.item.h > 0 ? it.item.h : size.h;
  box.style.width = w ? w + 'px' : '';
  box.style.height = tall ? tall + 'px' : '';
  box.classList.toggle('sized', !!tall);
  box.style.left = (Number(it.item.x) || 0) + 'px';
  box.style.top = (Number(it.item.y) || 0) + 'px';
  return size;
}

// Rhabille un élément déjà dessiné (drawView), d'après d'autres réglages — ceux que le diagramme vient de lui écrire
// (le nœud « Propriétés », format 47 des VI) : son corps est refait par le chemin de sa naissance, et sa boîte, qui
// reste, reprend sa place et sa taille. Ce qu'on y tenait est relâché ; ce qui y avait le clavier le perd, une saisie en
// cours validée, puis le retrouve dans le corps neuf. Son rang de tabulation suit de lui-même (rankBox).
// e : l'élément dessiné, { it, box, handle, sources } ; it : le même, sous ses nouveaux réglages ; o : comme pour drawView.
export function redressView(e, it, o) {
  const old = e.box.firstElementChild;
  const focused = old ? settle(old) : -1;
  const { node, handle } = bodyOf(it, o);
  if (old) old.replaceWith(node);
  else e.box.prepend(node);
  placeBox(e.box, it);
  e.it = it;
  e.handle = handle;
  e.sources = sourcesOf(it, handle, o);
  refocus(node, focused);
}

// Dessine les éléments sur la feuille, chacun à sa place, dans l'ordre du modèle : le dernier est dessus — sauf un cadre,
// qui reste derrière ce qu'il entoure.
// o : { fields, variables, editing (leurs poignées ; rien ne s'y règle), ids (chaque boîte porte le nom de son élément,
// « #e3 », que la feuille de style et le script de l'utilisateur nomment), image(src) (l'adresse d'une image du dossier
// de la vue), html(boîte, texte) (pose un bloc de HTML), value(it) (ce que l'élément montre à présent), onInput(it,
// message) (une commande vient d'être réglée), trailOf(identifiant) (la trace d'une variable), viewOf(clé) (ce que le
// graphe d'un élément garde d'un dessin au suivant), screens et screen (les écrans de la vue, et celui qu'on voit) }.
// Une boîte dit l'écran de son élément (data-ecran) : qui la dessine décide de ce qui se voit.
// Rend la table des éléments dessinés : nom -> { it, box, handle, sources }.
export function drawView(sheet, list, o) {
  const els = new Map();
  sheet.replaceChildren();
  for (const it of list) {
    const { node, handle } = bodyOf(it, o);
    const box = h('div', { class: 'face-item vue-item' + (it.decor ? ' decor decor-' + it.decor : '') + (it.loose ? ' loose' : ''), dataset: { key: it.key } }, node);
    if (o.ids) box.id = it.key;
    if (it.item.screen) box.dataset.ecran = String(it.item.screen);
    const size = placeBox(box, it);
    if (o.editing) {
      box.append(h('span', { class: 'face-grip', dataset: { grip: 'e' }, title: 'Faire glisser pour changer la largeur' }));
      if (size.h || it.decor) box.append(h('span', { class: 'face-grip corner', dataset: { grip: 'se' }, title: 'Faire glisser pour changer la taille' }));
    }
    sheet.append(box);
    if (!o.editing) rankBox(box, it.item);
    els.set(it.key, { it, box, handle, sources: sourcesOf(it, handle, o) });
  }
  return els;
}

// Habille des boîtes qui sont déjà dans la page : celles d'une page écrite à la main qui garde les éléments de l'outil
// (« Reprendre la page à la main », ou une page qu'on écrit ainsi). La page les place et les dimensionne elle-même ;
// chacune reçoit le corps de son élément, à la place de ce qu'elle contenait.
// pairs : [boîte, élément prêt à dessiner (viewItems)] ; o : comme pour drawView. Rend la même table.
export function dressView(pairs, o) {
  const els = new Map();
  for (const [box, it] of pairs) {
    const { node, handle } = bodyOf(it, o);
    box.replaceChildren(node);
    rankBox(box, it.item);
    els.set(it.key, { it, box, handle, sources: sourcesOf(it, handle, o) });
  }
  return els;
}
