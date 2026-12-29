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
//
// Deux décors contiennent d'autres éléments : le panneau (« panel »), un rectangle avec son titre, et les onglets
// (« tabs », « pages » : [{ id, title }]), qui montrent un onglet à la fois. Un élément dit ce qui le contient (« in »,
// le nom d'un panneau ou d'onglets) et, dans des onglets, l'onglet où il est (« page » ; sans rien dire, le premier). Sa
// place (« x », « y ») se compte alors depuis le coin de l'intérieur de ce qui le contient ; sa boîte est dans celle de
// son conteneur, qui la coupe à son bord, et il se grise et se cache avec lui. Ce module les dessine ; c'est la page qui
// change d'onglet (vue.js), d'après ce que disent les balises : data-onglet, l'onglet d'un bouton de la barre ;
// data-page, celui d'un contenu.

import { h } from './util.js';
import { createElement, onPanel, stylesFor, styleOf, defaultSize, applyLook, styleLabel } from './elements.js';
import { plotStyles, trailSeries } from './plot.js';
import { historyOf } from './sheet.js';

// Les formes d'un élément lié, et leur nom.
export const FORMS = {
  button: 'Bouton', switch: 'Interrupteur', check: 'Case à cocher', led: 'Voyant', field: 'Champ', slider: 'Glissière', bar: 'Barre',
  select: 'Liste déroulante', text: 'Texte', list: 'Liste', group: 'Groupe', chart: 'Graphe déroulant', graph: 'Graphe', xy: 'Graphe XY',
  rocker: 'Interrupteur à bascule', toggle: 'Interrupteur à levier', lit: 'Bouton lumineux', knob: 'Bouton rotatif',
  gauge: 'Cadran', tank: 'Réservoir', thermo: 'Thermomètre', big: 'Grand afficheur',
};
// Les décors : ce qui ne montre aucune variable. Deux mènent d'un écran à l'autre (« nav », « goto ») ; deux contiennent
// d'autres éléments (« panel », « tabs »).
export const DECORS = {
  label: 'Texte', frame: 'Cadre', image: 'Image', html: 'Bloc HTML', nav: 'Barre d\'écrans', goto: 'Bouton d\'écran', panel: 'Panneau', tabs: 'Onglets',
};
export const isDecor = (kind) => kind in DECORS;
export const movesScreen = (kind) => kind === 'nav' || kind === 'goto';
export const holds = (kind) => kind === 'panel' || kind === 'tabs';

// Les onglets d'un élément « tabs » : ceux qui ont un nom, une fois chacun, dans l'ordre — le premier est celui qu'on
// voit au départ.
export function pagesOf(item) {
  const seen = new Set();
  return (Array.isArray(item?.pages) ? item.pages : []).filter((p) => {
    if (!p || typeof p.id !== 'string' || !p.id || seen.has(p.id)) return false;
    seen.add(p.id);
    return true;
  });
}
// L'onglet où est un élément posé dans des onglets : celui qu'il dit, s'ils l'ont ; sinon le premier. '' : ils n'en ont
// aucun, et tout ce qu'ils contiennent est sur leur seul contenu.
export function pageIn(item, holder) {
  const pages = pagesOf(holder);
  return (pages.find((p) => p.id === item?.page) || pages[0])?.id || '';
}
// Où est la barre d'onglets : en haut (d'office), en bas, à gauche, à droite, ou cachée (« none »).
export const SIDES = ['top', 'bottom', 'left', 'right', 'none'];
export const sideOf = (item) => (SIDES.includes(item?.side) ? item.side : 'top');

// Un conteneur peut en contenir un autre, jusqu'à cette profondeur : un élément a huit conteneurs au plus autour de lui.
export const HOLD_DEPTH = 8;

// Ce qui contient chaque élément : nom de l'élément -> nom de son conteneur. Un élément qui ne dit rien (« in »), qui
// nomme un élément qu'on n'a pas, ou qui n'est ni un panneau ni des onglets, est dans la fenêtre. Deux règles gardent
// un arbre, quoi que dise le modèle, et le cœur a les mêmes (src/view.cpp) : dans l'ordre de la liste, l'élément qui
// fermerait une boucle (a dans b, b dans a) reste dans la fenêtre ; puis, de la fenêtre vers le fond, celui qui aurait
// plus de huit conteneurs autour de lui y revient, avec ce qu'il contient.
export function holdersOf(items) {
  const byId = new Map();
  for (const item of Array.isArray(items) ? items : []) {
    if (item && typeof item === 'object' && typeof item.id === 'string' && item.id && !byId.has(item.id)) byId.set(item.id, item);
  }
  const inside = new Map();
  for (const [id, item] of byId) {
    const to = item.in;
    if (typeof to !== 'string' || !holds(byId.get(to)?.kind)) continue;
    let k = to;
    while (k !== undefined && k !== id) k = inside.get(k);
    if (k === undefined) inside.set(id, to);
  }
  const depth = new Map();
  for (const start of [...inside.keys()]) {
    const chain = [];
    let k = start;
    while (inside.has(k) && !depth.has(k)) {
      chain.push(k);
      k = inside.get(k);
    }
    let d = depth.get(k) || 0;
    for (const id of chain.reverse()) {
      d += 1;
      if (d > HOLD_DEPTH) {
        inside.delete(id);
        d = 0;
      }
      depth.set(id, d);
    }
  }
  return inside;
}
// Les conteneurs d'un élément, du plus proche au plus lointain (inside : ce que rend holdersOf).
export function holdChain(inside, id) {
  const chain = [];
  for (let k = inside.get(id); k !== undefined; k = inside.get(k)) chain.push(k);
  return chain;
}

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
// commande d'arrêt, par l'écran ou l'onglet qu'elle dit ? own : les variables du VI principal, qui l'emportent sur une
// globale de même identifiant ou de même nom (comme le cœur : viewNames, src/view.cpp).
export function namesGlobal(model, g, own = []) {
  const names = (said) => typeof said === 'string' && (said === g.id || said === g.name) && !own.some((v) => v.id === said || v.name === said);
  if (names(model?.window?.stop) || (screensOf(model).length && names(model?.window?.screen))) return true;
  if ((Array.isArray(model?.vars) ? model.vars : []).some((x) => names(x?.var))) return true;
  return (Array.isArray(model?.items) ? model.items : []).some((it) => it && (isDecor(it.kind) ? it.kind === 'tabs' && names(it.var)
    : names(it.var) || (Array.isArray(it.more) && it.more.some(names))));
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
  if (it.decor === 'frame' || it.decor === 'panel') return { w: 240, h: 160 };
  if (it.decor === 'html') return { w: 240, h: 120 };
  if (it.decor === 'tabs') return { w: 320, h: 200 };
  if (it.decor || !it.type) return { w: it.decor ? 0 : 170, h: 0 };
  return defaultSize(it.type, it.control, it.style, it.props);
}

// Le titre d'un panneau, quand il en a un : une barre, en haut.
const panelTitle = (item) => (item.text ? h('div', { class: 'fd-panel-title' }, String(item.text)) : null);
// Ce que porte le bouton d'un onglet : son titre, à défaut son nom.
const pageTitle = (p) => (typeof p.title === 'string' && p.title ? p.title : p.id);

// Le corps d'un décor.
function decorNode(it, o) {
  const item = it.item;
  if (it.decor === 'frame') return h('div', { class: 'fd fd-frame' }, item.text ? h('span', { class: 'fd-title' }, item.text) : null);
  // Un panneau : son titre, puis ce qu'il contient (« fd-hold » : c'est là que se posent les boîtes de ses éléments).
  if (it.decor === 'panel') return h('div', { class: 'fd fd-panel' }, panelTitle(item), h('div', { class: 'fd-hold' }));
  if (it.decor === 'tabs') {
    // Des onglets : la barre, un bouton par onglet (data-onglet), et un contenu par onglet (data-page), dont un seul se
    // voit — celui que dit o.page(nom des onglets), s'ils l'ont ; sinon le premier.
    const pages = pagesOf(item);
    const wanted = o.page ? o.page(it.key) : '';
    const shown = (pages.find((p) => p.id === wanted) || pages[0])?.id || '';
    return h('div', { class: 'fd fd-tabs at-' + sideOf(item) },
      h('div', { class: 'fd-tabs-strip', role: 'tablist' }, pages.length ? pages.map((p) => h('button', {
        type: 'button', class: 'fd-tab' + (p.id === shown ? ' on' : ''), role: 'tab', 'aria-selected': p.id === shown ? 'true' : 'false', dataset: { onglet: p.id },
      }, pageTitle(p))) : h('span', { class: 'fd-tabs-none' }, 'Onglets')),
      h('div', { class: 'fd-tabs-body' }, (pages.length ? pages : [{ id: '' }]).map((p) => h('div', {
        class: 'fd-hold', role: pages.length ? 'tabpanel' : null, hidden: p.id !== shown, dataset: { page: p.id },
      }))));
  }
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
  return styleLabel(h('div', { class: 'fd fd-text' }, item.text || 'Texte'), item);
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

// Donne son rang à tout ce qui prend le clavier dans la boîte d'un élément — ses champs, ses boutons, ses listes ; ce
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
    for (const node of box.querySelectorAll('input, select, textarea, button, a[href], [tabindex]')) {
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

// Où se posent, dans la boîte d'un conteneur, les boîtes de ce qu'il contient : le contenu d'un panneau ; ceux d'onglets,
// un par onglet (data-page), dans l'ordre.
const holdNodes = (box) => [...box.querySelectorAll(':scope > .fd-panel > .fd-hold, :scope > .fd-tabs > .fd-tabs-body > .fd-hold')];
// Celui où va cet élément (member), d'après ce que dit son conteneur (holder, un élément du modèle).
function holdFor(box, holder, member) {
  const nodes = holdNodes(box);
  return (holder.kind === 'tabs' ? nodes.find((n) => n.dataset.page === pageIn(member, holder)) : nodes[0]) || null;
}

// Les boutons de la barre d'onglets d'une boîte, et ses contenus : { tabs, holds }, dans l'ordre des onglets.
export const pageNodes = (box) => ({ tabs: [...box.querySelectorAll(':scope > .fd-tabs > .fd-tabs-strip > .fd-tab')], holds: holdNodes(box) });
// L'onglet que montre la boîte d'onglets ('' : elle n'en a pas).
export const shownPage = (box) => holdNodes(box).find((n) => !n.hidden)?.dataset.page || '';
// Montre un onglet : son contenu se voit, les autres sont cachés, et son bouton est marqué. Rend le contenu qui vient
// d'être caché et celui qui vient d'être montré ({ left, came } ; rien si la boîte n'a pas cet onglet, ou le montre déjà).
export function showPage(box, id) {
  const { tabs, holds: nodes } = pageNodes(box);
  const came = nodes.find((n) => n.dataset.page === id);
  if (!came || !came.hidden) return null;
  const left = nodes.find((n) => !n.hidden) || null;
  for (const n of nodes) n.hidden = n !== came;
  for (const tab of tabs) {
    const here = tab.dataset.onglet === id;
    tab.classList.toggle('on', here);
    tab.setAttribute('aria-selected', here ? 'true' : 'false');
  }
  return { left, came };
}

// Refait ce qu'un conteneur dessine de lui-même — le titre d'un panneau, la barre d'onglets, son état et son apparence —
// sans toucher à ce qu'il contient. box : sa boîte ; item : l'élément du modèle, tel qu'il est à présent ; o : comme pour
// drawView (editing).
export function dressHolder(box, item, o = {}) {
  const body = box.querySelector(':scope > .fd-panel, :scope > .fd-tabs');
  if (body?.classList.contains('fd-panel')) {
    const had = body.querySelector(':scope > .fd-panel-title');
    const title = panelTitle(item);
    if (had && title) had.replaceWith(title);
    else if (title) body.prepend(title);
    else had?.remove();
  } else if (body) {
    for (const side of SIDES) body.classList.toggle('at-' + side, side === sideOf(item));
    const pages = pagesOf(item);
    for (const tab of pageNodes(box).tabs) {
      const p = pages.find((x) => x.id === tab.dataset.onglet);
      if (p) tab.textContent = pageTitle(p);
    }
  }
  applyLook(box, item, { editing: !!o.editing });
}

// Dessine les éléments sur la feuille, chacun à sa place, dans l'ordre du modèle : le dernier est dessus — sauf un cadre,
// qui reste derrière ce qu'il entoure. Ce qui est dans un panneau ou dans des onglets est dessiné avec eux, à leur rang,
// dans l'ordre du modèle entre ce qu'ils contiennent.
// o : { fields, variables, editing (leurs poignées ; rien ne s'y règle), ids (chaque boîte porte le nom de son élément,
// « #e3 », que la feuille de style et le script de l'utilisateur nomment), image(src) (l'adresse d'une image du dossier
// de la vue), html(boîte, texte) (pose un bloc de HTML), value(it) (ce que l'élément montre à présent), onInput(it,
// message) (une commande vient d'être réglée), trailOf(identifiant) (la trace d'une variable), viewOf(clé) (ce que le
// graphe d'un élément garde d'un dessin au suivant), screens et screen (les écrans de la vue, et celui qu'on voit),
// page(nom) (l'onglet que montrent des onglets ; rien : le premier) }.
// Une boîte dit l'écran de son élément (data-ecran) : qui la dessine décide de ce qui se voit. Ce qui est dans un
// conteneur n'en dit pas : il est sur l'écran de son conteneur.
// Rend la table des éléments dessinés : nom -> { it, box, handle, sources }.
export function drawView(sheet, list, o) {
  const els = new Map();
  const made = [];
  const inside = holdersOf(list.map((it) => it.item));
  sheet.replaceChildren();
  for (const it of list) {
    const { node, handle } = bodyOf(it, o);
    const size = sizeOf(it);
    const w = it.item.w > 0 ? it.item.w : size.w;
    const tall = it.item.h > 0 ? it.item.h : size.h;
    const box = h('div', { class: 'face-item vue-item' + (it.decor ? ' decor decor-' + it.decor : '') + (it.loose ? ' loose' : ''), dataset: { key: it.key } }, node);
    boxes.add(box);
    if (o.ids) box.id = it.key;
    if (it.item.screen && !inside.has(it.key)) box.dataset.ecran = String(it.item.screen);
    if (w) box.style.width = w + 'px';
    if (tall) {
      box.style.height = tall + 'px';
      box.classList.add('sized');
    }
    box.style.left = (Number(it.item.x) || 0) + 'px';
    box.style.top = (Number(it.item.y) || 0) + 'px';
    applyLook(box, it.item, { editing: !!o.editing });   // son état et son apparence : grisé, invisible, lettres, fond, bordure
    if (o.editing) {
      box.append(h('span', { class: 'face-grip', dataset: { grip: 'e' }, title: 'Faire glisser pour changer la largeur' }));
      if (size.h || it.decor) box.append(h('span', { class: 'face-grip corner', dataset: { grip: 'se' }, title: 'Faire glisser pour changer la taille' }));
    }
    made.push([it, box]);
    els.set(it.key, { it, box, handle, sources: sourcesOf(it, handle, o) });
  }
  // Chacun à sa place : sur la feuille, ou dans le contenu de ce qui le tient — qu'il soit avant ou après lui dans le modèle.
  for (const [it, box] of made) {
    const holder = els.get(inside.get(it.key));
    ((holder && holdFor(holder.box, holder.it.item, it.item)) || sheet).append(box);
    if (!o.editing) rankBox(box, it.item);
  }
  return els;
}

// Habille des boîtes qui sont déjà dans la page : celles d'une page écrite à la main qui garde les éléments de l'outil
// (« Reprendre la page à la main », ou une page qu'on écrit ainsi). La page les place et les dimensionne elle-même ;
// chacune reçoit le corps de son élément, à la place de ce qu'elle contenait.
// Un panneau, des onglets gardent ce que la page a écrit dans leur boîte — d'autres boîtes, ou ses propres balises — :
// chaque balise va dans leur contenu ; dans des onglets, dans celui de l'onglet qu'elle dit (data-onglet), le premier
// sinon.
// pairs : [boîte, élément prêt à dessiner (viewItems)], dans l'ordre de la page ; o : comme pour drawView. Rend la même table.
export function dressView(pairs, o) {
  const els = new Map();
  for (const [box] of pairs) boxes.add(box);
  for (const [box, it] of pairs) {
    const { node, handle } = bodyOf(it, o);
    // Ce que la page a écrit dans un conteneur : ses balises, telles quelles — ce qu'elles contiennent les suit.
    const kept = holds(it.decor) ? [...box.children] : [];
    box.replaceChildren(node);
    for (const child of kept) holdFor(box, it.item, { page: child.dataset.onglet })?.append(child);
    applyLook(box, it.item);
    rankBox(box, it.item);
    els.set(it.key, { it, box, handle, sources: sourcesOf(it, handle, o) });
  }
  return els;
}
