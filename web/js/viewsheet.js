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
// mène un onglet ou un bouton. Une balise qu'écrit l'utilisateur le dit en anglais, data-screen, data-goto (« Ce qu'une balise
// dit d'elle-même », plus bas).
//
// Deux décors contiennent d'autres éléments : le panneau (« panel »), un rectangle avec son titre, et les onglets
// (« tabs », « pages » : [{ id, title }]), qui montrent un onglet à la fois. Un élément dit ce qui le contient (« in »,
// le nom d'un panneau ou d'onglets) et, dans des onglets, l'onglet où il est (« page » ; sans rien dire, le premier). Sa
// place (« x », « y ») se compte alors depuis le coin de l'intérieur de ce qui le contient ; sa boîte est dans celle de
// son conteneur, qui la coupe à son bord, et il se grise et se cache avec lui. Ce module les dessine ; c'est la page qui
// change d'onglet (vue.js), d'après ce que disent les balises : data-onglet, l'onglet d'un bouton de la barre ;
// data-page, celui d'un contenu.
//
// Un décor est une fenêtre de plus (« popup », « parent » : celle dont elle dépend) : elle contient aussi des éléments (« in »),
// et s'ouvre et se ferme pendant que le programme tourne. Ce module dessine sa boîte, avec sa barre de titre ; l'éditeur les
// montre toutes sur sa planche, à leur place (« x », « y ») ; c'est la page qui les ouvre, et dit où elles vont (windows.js).
//
// Un décor est une barre de menus (« menu », « menus » : [{ id, title, items }], « dock » : le bord où elle est collée) :
// ses menus se déroulent, et choisir un article dit son nom à la variable qu'elle lie (« var », une commande de texte).
// Ce module la dessine ; c'est la page qui la fait vivre (vue.js, wireMenu).

import { h } from './util.js';
import { createElement, onPanel, stylesFor, styleOf, defaultSize, takesHeight, applyLook, styleLabel } from './elements.js';
import { plotStyles, trailSeries } from './plot.js';
import { lookOf } from './scale.js';
import { pathOfVariable } from './files.js';
import { isDrawn, drawnSize, decorBody, turnBox } from './decor.js';
import { followed } from './rules.js';
import {
  BRANCHES, historyOf, holds, holdersOf, holderNode, holdFor, dressHolder, menuNode, dockOf, lyingDock, menuThickness, settle, refocus, gripsOf,
  isPopup, opensPopup, popupFrame, popupTitle, POPUP_CLOSE,
} from './sheet.js';

// Les formes d'un élément lié, et leur nom.
export const FORMS = {
  button: 'Bouton', switch: 'Interrupteur', check: 'Case à cocher', led: 'Voyant', field: 'Champ', slider: 'Glissière', bar: 'Barre',
  select: 'Liste déroulante', text: 'Texte', list: 'Liste', group: 'Groupe', chart: 'Graphe déroulant', graph: 'Graphe', xy: 'Graphe XY',
  rocker: 'Interrupteur à bascule', toggle: 'Interrupteur à levier', lit: 'Bouton lumineux', knob: 'Bouton rotatif',
  gauge: 'Cadran', tank: 'Réservoir', thermo: 'Thermomètre', big: 'Grand afficheur', seven: 'Afficheur 7 segments', clock: 'Horloge',
  picture: 'Afficheur d\'image', web: 'Cadre web', table: 'Tableur', tree: 'Arbre', files: 'Explorateur de fichiers',
};
// Les décors : ce qui ne montre aucune variable. Deux mènent d'un écran à l'autre (« nav », « goto ») ; trois contiennent
// d'autres éléments (« panel », « tabs », « popup », une fenêtre) ; un déroule des menus (« menu ») ; deux ne sont que des
// dessins (« line », « shape » : decor.js).
export const DECORS = {
  label: 'Texte', frame: 'Cadre', image: 'Image', html: 'Bloc HTML', nav: 'Barre d\'écrans', goto: 'Bouton d\'écran', panel: 'Panneau', tabs: 'Onglets',
  menu: 'Barre de menus', line: 'Trait', shape: 'Forme', popup: 'Fenêtre',
};
export const isDecor = (kind) => kind in DECORS;
export const movesScreen = (kind) => kind === 'nav' || kind === 'goto';
// Un panneau, des onglets : ce qu'une vue et une face-avant en ont en commun — ce qui contient quoi, leur dessin, l'onglet
// montré — est dans sheet.js ; qui dessine une vue le prend ici.
export { holds, pagesOf, pageIn, SIDES, sideOf, HOLD_DEPTH, holdersOf, holdChain, pageNodes, shownPage, showPage, dressHolder } from './sheet.js';
// Une barre de menus : de même — ses menus, son bord, sa place quand elle y est collée, ce qui la fait vivre.
export { DOCKS, dockOf, lyingDock, MENU_LINES, menusOf, unfolds, menuTitle, menuThickness, dockedRect, isDocked, roomBeside, eachBarRoom, innerBox, innerRoom, wireMenu, unfoldIn } from './sheet.js';
// Les fenêtres : celle dont chacune dépend, ce qui les ouvre et les ferme, leurs mesures.
export { isPopup, POPUP_MAIN, POPUP_CLOSE, opensPopup, movesPopup, parentsOf, rootOf, windowsOf, popupTitle, popupFrame } from './sheet.js';
// Ce qui est d'office sur tous les écrans d'une vue : une barre d'écrans, une barre de menus. Une fenêtre n'est sur aucun.
export const onEveryScreen = (kind) => kind === 'nav' || kind === 'menu' || isPopup(kind);
// Un décor qui lie une variable : des onglets, celle qui dit l'onglet montré ; une barre de menus, celle qui reçoit le
// nom de l'article choisi.
export const decorBinds = (kind) => kind === 'tabs' || kind === 'menu';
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
// Ce qu'un bouton d'écran porte, quand il ne le dit pas : le titre de l'écran, ou de la fenêtre, où il mène. popups : les
// fenêtres de la vue, leurs éléments du modèle.
export function gotoText(item, screens, popups = []) {
  if (item.text) return String(item.text);
  if (item.to === '+1') return 'Suivant';
  if (item.to === '-1') return 'Précédent';
  if (item.to === POPUP_CLOSE) return 'Fermer';
  if (opensPopup(item.to)) return popupTitle(popups.find((x) => x.id === item.to.slice(1)) || { id: item.to.slice(1) });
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
  gauge: ['f64', false], tank: ['f64', false], thermo: ['f64', false], big: ['f64', false], seven: ['f64', false], clock: ['f64', false],
  picture: ['image', false], web: ['string', false], table: ['f64[][]', true], tree: ['string', true], files: ['string', true],
};
// Les formes qui vivent sans variable (« alone », resources/ihm.elements.json) : une horloge montre alors l'heure du PC, un
// cadre web la page que dit sa fiche.
const ALONE = new Set(['clock', 'web']);
// Le type que montre cette forme sans variable : celui de la variable qu'une face-avant lui crée quand on l'y pose (face.js).
export const sampleType = (kind) => SAMPLES[kind]?.[0] || null;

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

// La vue nomme-t-elle cette variable globale — par un élément, par ce qu'un graphe trace en plus, par un réglage qui la suit,
// par « vars », par sa commande d'arrêt, par l'écran ou l'onglet qu'elle dit, par l'article de menu qu'elle reçoit ? own : les
// variables du VI principal, qui l'emportent sur une globale de même identifiant ou de même nom (comme le cœur : viewNames,
// src/view.cpp).
export function namesGlobal(model, g, own = []) {
  const names = (said) => typeof said === 'string' && (said === g.id || said === g.name) && !own.some((v) => v.id === said || v.name === said);
  if (names(model?.window?.stop) || (screensOf(model).length && names(model?.window?.screen))) return true;
  if ((Array.isArray(model?.vars) ? model.vars : []).some((x) => names(x?.var))) return true;
  return (Array.isArray(model?.items) ? model.items : []).some((it) => it && (followed(it).some(names) || (isDecor(it.kind) ? decorBinds(it.kind) && names(it.var)
    : names(it.var) || (Array.isArray(it.more) && it.more.some(names)))));
}

// Les formes qui conviennent à une variable, celle d'office en premier : [identifiant, nom].
export const formsFor = (type, control, fields) => stylesFor(type, control, fields);

// Les éléments d'une vue, prêts à dessiner. items : ceux du modèle ; variables : celles que la vue peut montrer, chacune
// { id, name, scope, type, role ('control' ou 'indicator'), default, base }, « const » pour une constante du projet, « path » et
// « files » quand le diagramme fait de sa valeur un chemin du disque ;
// fields(nom) : les champs d'un cluster du projet.
// Un décor : { key, item, props, decor }. Un élément : { key, item, props, v, type, control, style } — et, s'il n'est lié
// à rien, « loose » : v n'est alors que de quoi le dessiner ; « alone », qu'il n'en attend pas ; « missing » dit qu'il nomme
// une variable qu'on n'a pas, ou qui ne se montre pas ; « unfit », que sa forme ne convient pas à sa variable : il prend la
// forme d'office.
// names : ce que porte celui que rien ne lie, à défaut d'un libellé et à la place du nom de sa forme (nom de l'élément -> texte).
export function viewItems(items, variables, fields, names = null) {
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
      key: item.id, item, props: item, loose: true, alone: ALONE.has(item.kind) && !item.var, missing: !!item.var, control,
      v: { id: '', name: item.label || names?.get(item.id) || nameOf(item.kind, control), scope: 'local' },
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

// Ce qu'un élément peut montrer avec sa variable, parmi celles que la vue peut montrer. Un graphe : les indicateurs qui se
// tracent de la même façon. Un arbre : les tableaux de textes, qui peuvent donner ses branches — une commande aussi.
export const moreChoices = (it, variables, fields) => (it.decor || it.loose ? [] : variables.filter((v) => v.id !== it.v.id
  && (it.style === 'tree' ? v.type === BRANCHES : v.role !== 'control' && onPanel(v.type) && plotStyles(v.type, fields).includes(it.style))));

// Ce qu'il montre avec elle (« more », dans cet ordre) ; un arbre n'en prend qu'un.
export function moreOf(it, variables, fields) {
  const choices = moreChoices(it, variables, fields);
  const picked = (Array.isArray(it.props.more) ? it.props.more : []).map((said) => choices.find((v) => v.id === said) || choices.find((v) => v.name === said));
  const more = picked.filter((v, k) => v && picked.indexOf(v) === k);
  return it.style === 'tree' ? more.slice(0, 1) : more;
}

// Les courbes d'un graphe déroulant, d'après les traces de ses variables (trailOf(identifiant) : sa trace, ou rien).
export function trailsOf(it, variables, fields, trailOf) {
  const mode = it.props.xMode === 'time' ? 'time' : 'index';
  return [it.v, ...moreOf(it, variables, fields)].map((v, k) => trailSeries(trailOf(v.id) || null, k === 0 ? it.props.label || v.name : v.name, mode, historyOf(it)));
}

// La taille d'office d'un élément, en pixels : sa largeur, et sa hauteur quand elle se règle (0 : celle de son contenu). Un trait
// couché impose la sienne, « fixed » le dit ; un trait debout, sa largeur (drawnSize, decor.js).
export function sizeOf(it) {
  if (it.decor === 'frame' || it.decor === 'panel') return { w: 240, h: 160 };
  if (it.decor === 'html') return { w: 240, h: 120 };
  if (isPopup(it.decor)) return { w: 320, h: 240 };
  if (it.decor === 'tabs') return { w: 320, h: 200 };
  if (it.decor === 'line' || it.decor === 'shape') return drawnSize(it.decor, it.item);
  // Une barre de menus : couchée, 320 sur son épaisseur ; debout, son épaisseur sur 240.
  if (it.decor === 'menu') return lyingDock(dockOf(it.item)) ? { w: 320, h: menuThickness(it.item) } : { w: menuThickness(it.item), h: 240 };
  if (it.decor || !it.type) return { w: it.decor ? 0 : 170, h: 0 };
  return defaultSize(it.type, it.control, it.style, it.props);
}

// Celle de sa boîte : ce que ses réglages en disent, sinon sa taille d'office — ou ce que son dessin impose.
export function boxSize(it) {
  const size = sizeOf(it);
  return { w: it.item.w > 0 && size.fixed !== 'w' ? it.item.w : size.w, h: it.item.h > 0 && size.fixed !== 'h' ? it.item.h : size.h };
}

// Ce qu'une balise dit d'elle-même : son écran, où elle mène d'un clic, l'onglet où elle va. Dans une page écrite à la main, dans
// un bloc de HTML, c'est l'utilisateur qui l'écrit : data-screen, data-goto, data-tab. Les noms d'avant, en français (data-ecran,
// data-vers, data-onglet), valent toujours ; ce que Filaire dessine lui-même les porte encore.
export const ON_SCREEN = '[data-screen], [data-ecran]';
export const LEADS = '[data-goto], [data-vers]';
export const screenSaid = (node) => node.dataset.screen ?? node.dataset.ecran;
export const leadSaid = (node) => node.dataset.goto ?? node.dataset.vers;
const tabSaid = (node) => node.dataset.tab ?? node.dataset.onglet;

// Le corps d'un décor.
function decorNode(it, o) {
  const item = it.item;
  if (isDrawn(it.decor, item, it.over)) return decorBody(it.decor, item);
  if (it.decor === 'frame') return h('div', { class: 'fd fd-frame' }, item.text ? h('span', { class: 'fd-title' }, item.text) : null);
  // Un panneau, des onglets : dessinés comme sur une face-avant (sheet.js). D'onglets, un seul contenu se voit — celui que
  // dit o.page(nom des onglets), s'ils l'ont ; sinon le premier.
  if (holds(it.decor)) return holderNode(it.decor, item, o.page ? o.page(it.key) : '');
  if (it.decor === 'menu') return menuNode(item);
  if (movesScreen(it.decor)) {
    // screens : les écrans de la vue ; screen : celui qu'on voit. Chaque onglet, chaque bouton dit où il mène (data-vers).
    const screens = Array.isArray(o.screens) ? o.screens : [];
    if (it.decor === 'goto') return h('button', { type: 'button', class: 'fd fd-goto', dataset: { vers: typeof item.to === 'string' ? item.to : '' } }, gotoText(item, screens, o.popups));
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
  return styleLabel(h('div', { class: 'fd fd-text' }, item.text || (it.written && 'text' in it.written ? '' : 'Texte')), item);
}

// Le rang de tabulation d'un élément (« tab », un entier à partir de 1), ou 0 : il n'en a pas. La touche Tab passe d'abord
// par les éléments qui ont un rang, du plus petit au plus grand, puis par les autres, dans l'ordre du dessin.
export function tabRank(item) {
  const rank = Math.round(Number(item?.tab));
  return rank >= 1 && rank <= 32767 ? rank : 0;
}

// Les boîtes des éléments dessinés : ce qui est dans l'une d'elles est à son élément, pas à celui qui le contient.
const boxes = new WeakSet();
function boxOf(node) {
  for (let n = node; n; n = n.parentElement) {
    if (boxes.has(n)) return n;
  }
  return null;
}

// Donne son rang à tout ce qui prend le clavier dans la boîte d'un élément — ses champs, ses boutons, ses listes, sa page ; ce
// que l'élément redessine ensuite (les champs d'un groupe, les lignes d'un tableau) le reprend. Ce qui refuse le clavier
// (tabindex="-1") le refuse toujours. Le rang d'un panneau ou d'onglets ne vaut que pour eux — les boutons de leur
// barre — : ce qui est posé dedans a le sien.
function rankBox(box, item) {
  const rank = tabRank(item);
  if (!rank) return;
  // Dans le contenu de ce conteneur : à ce qui y est posé, même si la page l'y a écrit sans en faire une boîte.
  const held = (node) => {
    const hold = node.closest('.fd-hold');
    return !!hold && boxOf(hold) === box;
  };
  const apply = () => {
    for (const node of box.querySelectorAll('input, select, textarea, button, a[href], iframe, [tabindex]')) {
      if (node.tabIndex >= 0 && node.tabIndex !== rank && boxOf(node) === box && !held(node)) node.tabIndex = rank;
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
  const handle = createElement({ type: it.type, control: it.control, style: it.style, props: base, name: it.v.name, path: pathOfVariable(it.v), global: it.v.scope === 'global', loose: it.loose }, {
    fields: o.fields,
    onInput: (message) => o.onInput?.(it, message),
    onGesture: (event, at) => o.onGesture?.(it, event, at),
    more: () => moreOf(it, o.variables, o.fields).map((v) => ({ name: v.name, type: v.type, value: o.value({ v, type: v.type, control: v.role === 'control' }) })),
    trails: () => (it.loose ? [] : trailsOf(it, o.variables, o.fields, o.trailOf || (() => null))),
    view: o.viewOf ? o.viewOf(it.key) : {},
    picture: o.picture && !it.loose ? (by) => o.picture(it.v.id, by) : null,
    browse: o.browse ? (value, wish) => o.browse(it, value, wish) : null,
    disk: o.disk || null,
    frames: o.frames || null,
  });
  handle.set(o.value(it), false);
  return { node: handle.root, handle };
}

// Ce qu'un élément dessiné suit : un graphe, un arbre, sa variable et celles qu'il montre avec elle.
const sourcesOf = (it, handle, o) => (handle?.follows && !it.loose ? [it.v.id, ...moreOf(it, o.variables, o.fields).map((v) => v.id)] : null);

// Donne à la boîte d'un élément sa place et sa taille. Celle d'une fenêtre a son bord et sa barre de titre en plus.
export function placeBox(box, it) {
  const frame = isPopup(it.decor) ? popupFrame(it.item) : null;
  const { w, h: tall } = frame ? { w: frame.wide, h: frame.tall } : boxSize(it);
  box.style.width = w ? w + 'px' : '';
  box.style.height = tall ? tall + 'px' : '';
  box.classList.toggle('sized', !!tall);
  box.style.left = (Number(it.item.x) || 0) + 'px';
  box.style.top = (Number(it.item.y) || 0) + 'px';
  turnBox(box, it);
}

// Rhabille un élément déjà dessiné (drawView), d'après d'autres réglages — ceux que le diagramme vient de lui écrire
// (le nœud « Propriétés », format 47 des VI) : son corps est refait par le chemin de sa naissance, et sa boîte, qui
// reste, reprend sa place et sa taille. Ce qu'on y tenait est relâché ; ce qui y avait le clavier le perd, une saisie en
// cours validée, puis le retrouve dans le corps neuf — sauf si l'élément est à présent grisé ou invisible : il ne le
// retrouve pas. Son rang de tabulation suit de lui-même (rankBox).
// Un panneau, des onglets, une barre de menus gardent leur corps : ce qu'ils contiennent y est posé, et leurs boutons
// vivent. Leur titre, leur barre, leur apparence sont refaits autour (dressHolder) ; ce qu'ils contiennent n'en sait
// rien, et y garde le clavier tant qu'ils ne sont ni grisés ni invisibles. Une fenêtre de même, qui garde aussi sa place et
// sa taille : l'utilisateur les a peut-être changées, et c'est windows.js qui les tient.
// Un cadre web prend ses réglages sans que son corps soit refait : la page qu'il montre n'y survivrait pas (webframe.js).
// e : l'élément dessiné, { it, box, handle, sources, menu (pour une barre de menus qui vit : wireMenu) } ; it : le même,
// sous ses nouveaux réglages ; o : comme pour drawView, et leave(nœud) (de quoi quitter ce qu'on grise : keepKeyboard).
export function redressView(e, it, o) {
  const off = lookOf(it.item).off;
  if (off) {
    e.menu?.close();   // un menu déroulé se referme, sans rien choisir
    (o.leave || settle)(e.box);
  }
  e.it = it;
  if (!isPopup(it.decor)) placeBox(e.box, it);
  if (holds(it.decor) || it.decor === 'menu') {
    dressHolder(e.box, it.item, o);
    return;
  }
  if (e.handle?.redress) {
    e.handle.redress(it.props);
    applyLook(e.box, it.item);
    return;
  }
  const old = e.box.firstElementChild;
  const focused = old && !off ? settle(old) : -1;
  const { node, handle } = bodyOf(it, o);
  if (old) old.replaceWith(node);
  else e.box.prepend(node);
  e.handle = handle;
  e.sources = sourcesOf(it, handle, o);
  applyLook(e.box, it.item);
  refocus(node, focused);
}

// L'ordre où des éléments se dessinent, le dernier dessus : celui du modèle, à deux choses près. Un cadre reste derrière ce
// qu'il entoure (.decor-frame, style.css) ; mais devant une forme posée avant lui — une plaque ne cache pas les cadres qu'on y
// met. Celui-là vient donc juste après elle, au même rang que les autres : « over » le dit. La fenêtre de bureau suit la même
// règle (settle, resources/desktop_transport.cpp).
export function paintOrder(list) {
  const inside = holdersOf(list.map((it) => it.item));
  const spots = new Map();   // un conteneur, ou la feuille : ce après quoi un cadre y vient
  const out = [];
  for (const it of list) {
    const level = inside.get(it.key) || '';
    const spot = it.decor === 'frame' ? spots.get(level) : null;
    it.over = !!spot;
    if (spot) out.splice(out.indexOf(spot) + 1, 0, it);
    else out.push(it);
    if (spot || it.decor === 'shape') spots.set(level, it);
  }
  return out;
}

// Dessine les éléments sur la feuille, chacun à sa place, dans l'ordre de paintOrder. Ce qui est dans un panneau ou dans des
// onglets est dessiné avec eux, à leur rang, dans cet ordre entre ce qu'ils contiennent.
// o : { fields, variables, editing (leurs poignées ; rien ne s'y règle), ids (chaque boîte porte le nom de son élément,
// « #e3 », que la feuille de style et le script de l'utilisateur nomment), image(src) (l'adresse d'une image du dossier
// de la vue), html(boîte, texte) (pose un bloc de HTML), value(it) (ce que l'élément montre à présent), onInput(it,
// message) (une commande vient d'être réglée), onGesture(it, événement, cases) (ce qu'un tableur, un arbre dit de lui-même :
// tell, gestures.js), trailOf(identifiant) (la trace d'une variable), viewOf(clé) (ce que le graphe d'un élément garde d'un
// dessin au suivant), screens et screen (les écrans de la vue, et celui qu'on voit), popups (ses fenêtres, leurs éléments du
// modèle), page(nom) (l'onglet que montrent des onglets ; rien : le premier), popupIn(it, table) (où va la boîte d'une fenêtre,
// qui n'est dans aucun élément ; rien : nulle part. Sans elle, sur la feuille : la planche d'un éditeur), browse(it, valeur,
// demande) (en faire choisir le chemin sur le disque) et disk (lire un dossier : files.js), frames (donner la page d'un cadre
// web : webframe.js) }.
// Une boîte dit l'écran de son élément (data-ecran) : qui la dessine décide de ce qui se voit. Ce qui est dans un
// conteneur n'en dit pas : il est sur l'écran de son conteneur.
// Rend la table des éléments dessinés : nom -> { it, box, handle, sources }.
export function drawView(sheet, list, o) {
  const els = new Map();
  const made = [];
  const inside = holdersOf(list.map((it) => it.item));
  sheet.replaceChildren();
  for (const it of paintOrder(list)) {
    const { node, handle } = bodyOf(it, o);
    const box = h('div', { class: 'face-item vue-item' + (it.decor ? ' decor decor-' + it.decor : '') + (it.loose && !it.alone ? ' loose' : ''), dataset: { key: it.key } }, node);
    boxes.add(box);
    if (o.ids) box.id = it.key;
    if (it.item.screen && !inside.has(it.key)) box.dataset.ecran = String(it.item.screen);
    placeBox(box, it);
    if (it.over) box.style.zIndex = 1;
    applyLook(box, it.item, { editing: !!o.editing });   // son état et son apparence : grisé, invisible, lettres, fond, bordure
    if (o.editing) box.append(...gripsOf(it, sizeOf(it).fixed, !!it.decor || (!!it.type && takesHeight(it.style, it.props))));
    made.push([it, box]);
    els.set(it.key, { it, box, handle, sources: sourcesOf(it, handle, o) });
  }
  // Chacun à sa place : sur la feuille, ou dans le contenu de ce qui le tient — qu'il soit avant ou après lui dans le modèle.
  for (const [it, box] of made) {
    const holder = els.get(inside.get(it.key));
    if (isPopup(it.decor) && o.popupIn) o.popupIn(it, els)?.append(box);
    else ((holder && holdFor(holder.box, holder.it.item, it.item)) || sheet).append(box);
    if (!o.editing) rankBox(box, it.item);
  }
  return els;
}

// Habille des boîtes qui sont déjà dans la page : celles d'une page écrite à la main qui garde les éléments de l'outil
// (« Reprendre la page à la main », ou une page qu'on écrit ainsi). La page les place et les dimensionne elle-même ;
// chacune reçoit le corps de son élément, à la place de ce qu'elle contenait.
// Un panneau, des onglets, une fenêtre gardent ce que la page a écrit dans leur boîte — d'autres boîtes, ou ses propres balises — :
// chaque balise va dans leur contenu ; dans des onglets, dans celui de l'onglet qu'elle dit (data-tab), le premier sinon.
// pairs : [boîte, élément prêt à dessiner (viewItems)], dans l'ordre de la page ; o : comme pour drawView. Rend la même table.
export function dressView(pairs, o) {
  const els = new Map();
  for (const [box] of pairs) boxes.add(box);
  for (const [box, it] of pairs) {
    it.over = it.decor === 'frame';   // une page n'en dit que les cadres que le module dessine (takenOver, designer.js)
    const { node, handle } = bodyOf(it, o);
    // Ce que la page a écrit dans un conteneur : ses balises, telles quelles — ce qu'elles contiennent les suit.
    const kept = holds(it.decor) ? [...box.children] : [];
    box.replaceChildren(node);
    for (const child of kept) holdFor(box, it.item, { page: tabSaid(child) })?.append(child);
    applyLook(box, it.item);
    rankBox(box, it.item);
    els.set(it.key, { it, box, handle, sources: sourcesOf(it, handle, o) });
  }
  // Une fenêtre quitte l'endroit de la page où elle est écrite : elle s'affiche devant, où disent ses réglages (windows.js).
  for (const [box, it] of pairs) {
    if (!isPopup(it.decor) || !o.popupIn) continue;
    box.classList.add('face-item', 'vue-item', 'decor', 'decor-popup');
    box.dataset.key = it.key;
    o.popupIn(it, els)?.append(box);
  }
  return els;
}
