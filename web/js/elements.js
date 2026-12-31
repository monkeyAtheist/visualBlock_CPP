// elements.js — les éléments d'une face-avant (0.59) : la commande ou l'indicateur d'une valeur, selon son type.
// Depuis la 0.60, un indicateur peut être un graphe : graphe déroulant, graphe, graphe XY (plot.js, graph.js).
// Un nombre peut aussi se lire sur un cadran, une barre, un réservoir, un thermomètre, un grand afficheur, et se régler
// d'un bouton rotatif ; un booléen, d'un interrupteur à bascule, à levier, d'un bouton lumineux (scale.js en calcule les
// échelles : graduations, zones de couleur, angle d'une aiguille). Un nombre encore, en chiffres à sept segments, ou, si
// c'est un instant, sur une horloge (shapes.js). Une image se montre (picture). Un tableau, un dictionnaire, d'un tableur :
// une valeur par case (table.js) ; un texte, d'un arbre, dont il nomme la branche choisie (tree.js), ou, s'il est le chemin
// d'un fichier, d'un explorateur du disque ; dans un champ, un petit dossier fait choisir ce chemin (files.js). Un texte
// encore, s'il est une adresse, un fichier ou du HTML, d'un cadre web : la page elle-même, dans un encadré (webframe.js).
//
// Un élément montre une valeur et, pour une commande, la laisse régler. Il ne connaît ni le VI ni le programme : on
// lui donne une valeur (set), il dit celles qu'on lui règle (env.onInput). Les valeurs sont celles que l'éditeur garde
// (types.js) : un booléen, un nombre, une chaîne, un tableau, l'identifiant d'une valeur d'énumération ; un cluster est
// un objet { identifiant du champ : valeur }. Un flottant qui n'est pas fini est NaN, Infinity ou -Infinity ; des octets
// qui ne sont pas un texte, { hex: "0a1b" }.
//
// Une commande a un trait épais et un fond teinté, un indicateur un trait fin et un fond blanc : comme, sur le
// diagramme, la lecture et l'écriture d'une variable. La couleur est celle du type.

import { h, s, put } from './util.js';
import { createGraph } from './graph.js';
import { plotStyles, seriesOf } from './plot.js';
import { numberOf, rangeOf, partOf, stepped, ticksOf, tickText, colorOf, zonesOf, zoneAt, stopsOf, angleOf, pointAt, arcPath, partAt, lookOf, DESIGNS, designOf, designClasses, LOOK_CLASSES, LOOK_VARS } from './scale.js';
import {
  splitType, isIntBase, isFloatBase, isEnum, enumValues, isCluster, isDict, isImage, isSound, isEditable, isMultiline, valueText,
  parseValue, defaultValue, intText, typeClass, valueHint, makeType, complexText, onPanel, clusterDefault,
} from './types.js';
import { SEGMENTS, CELL, UNIT, cellsOf, cellsWidth, unitRoom, DIAL_FACE, clockFrame, clockOf } from './shapes.js';
import { createTable, tableKind } from './table.js';
import { createTree } from './tree.js';
import { createFiles, wishOf, WISH_TIPS } from './files.js';
import { createWebFrame } from './webframe.js';

// Ce qui va sur une face-avant, et la valeur de départ d'un cluster : dits par types.js, demandés d'ici.
export { onPanel, clusterDefault };

// L'action mécanique d'un bouton, comme dans LabVIEW : quand sa valeur change, et si elle revient d'elle-même.
// Commutation : la valeur bascule, et reste. Armement : elle passe à vrai, et revient à faux quand le diagramme l'a lue.
export const ACTIONS = [
  ['switch-press', 'Commutation à l\'appui', 'Bascule quand on appuie, et reste : un interrupteur.'],
  ['switch-release', 'Commutation au relâchement', 'Bascule quand on relâche, si le pointeur est encore dessus.'],
  ['switch-hold', 'Commutation jusqu\'au relâchement', 'Vraie tant qu\'on appuie, fausse dès qu\'on relâche.'],
  ['latch-press', 'Armement à l\'appui', 'Vraie dès qu\'on appuie ; revient à faux quand le diagramme l\'a lue une fois.'],
  ['latch-release', 'Armement au relâchement', 'Vraie quand on relâche ; revient à faux quand le diagramme l\'a lue une fois.'],
  ['latch-hold', 'Armement jusqu\'au relâchement', 'Vraie dès qu\'on appuie ; revient à faux une fois lue et relâchée.'],
];
export const isLatch = (action) => String(action).startsWith('latch');
// Sur une variable globale du projet, un bouton commute et ne s'arme pas : armé, il reviendrait à faux à la première
// lecture, et une globale est lue par plusieurs VI — le premier le désarmerait pour les autres. global : l'élément est
// celui d'une globale. Les actions qu'on peut lui choisir :
export const actionsFor = (global) => (global ? ACTIONS.filter(([id]) => !isLatch(id)) : ACTIONS);
// L'action d'un bouton : celle qu'on lui a réglée, sinon celle de sa forme — un bouton s'arme au relâchement, les autres
// commutent à l'appui. Sur une globale, un armement devient la commutation du même instant : à l'appui, au relâchement,
// jusqu'au relâchement.
export function actionOf(props, style, global = false) {
  const action = ACTIONS.some(([id]) => id === props?.action) ? props.action : style === 'button' ? 'latch-release' : 'switch-press';
  return global && isLatch(action) ? 'switch' + action.slice(5) : action;
}

// Ce que dit le « ? » de ce réglage : ce que fait l'action choisie, puis la règle. called : l'élément a son VI de rappel, qui
// lit la valeur d'un bouton armé à la place du diagramme. coded : c'est celui d'un projet textuel, que lit le programme, et ses
// gestes appellent des fonctions.
export const actionHelp = (action, { global = false, called = false, coded = false } = {}) => ACTIONS.find(([id]) => id === action)[2].replace('le diagramme', coded ? 'le programme' : 'le diagramme')
  + (!isLatch(action) ? '' : coded ? ' La fonction de « Au changement » la voit vraie ; à la fin de cette fonction, elle revient à faux.'
    : called ? ' Avec son VI de rappel : à la fin de ce VI.' : ' À lire dans une boucle.')
  + (global ? '\nSur une variable globale, un bouton commute et ne s\'arme pas : plusieurs VI la lisent, et le premier le désarmerait pour les autres.'
    : '\nComme dans LabVIEW : l\'action dit quand la valeur change, et si elle revient d\'elle-même.');

// Quand une valeur saisie est prise : à chaque frappe, à chaque pas du glissement ; ou à la validation, au relâchement.
export const WHENS = [['commit', 'À la validation'], ['input', 'Pendant la saisie']];

const isNumber = (type) => {
  const { base, rank } = splitType(type);
  return rank === 0 && (isIntBase(base) || isFloatBase(base));
};
const isBool = (type) => type === 'bool';
const isScalarEnum = (type) => isEnum(type) && splitType(type).rank === 0;
const isScalarCluster = (type) => isCluster(type) && splitType(type).rank === 0 && !isDict(type);

// Les graphes (0.60) : des formes d'indicateur.
export const PLOTS = { chart: 'Graphe déroulant', graph: 'Graphe', xy: 'Graphe XY' };
export const isPlot = (style) => style in PLOTS;

// Les formes qu'un élément peut prendre, la première d'office : [identifiant, nom]. fields (nom d'un type -> ses champs)
// dit ce qu'un cluster donne à tracer : sans lui, un cluster n'a pas de graphe.
export function stylesFor(type, control, fields) {
  const plots = control ? [] : plotStyles(type, fields).map((id) => [id, PLOTS[id]]);
  if (isBool(type)) {
    return control ? [['button', 'Bouton'], ['switch', 'Interrupteur'], ['check', 'Case à cocher'], ['rocker', 'Interrupteur à bascule'], ['toggle', 'Interrupteur à levier'], ['lit', 'Bouton lumineux']]
      : [['led', 'Voyant'], ['check', 'Case']];
  }
  if (isNumber(type)) {
    return control ? [['field', 'Champ'], ['slider', 'Glissière'], ['knob', 'Bouton rotatif']]
      : [['field', 'Afficheur'], ['bar', 'Barre'], ['gauge', 'Cadran'], ['tank', 'Réservoir'], ['thermo', 'Thermomètre'], ['big', 'Grand afficheur'],
        ['seven', 'Afficheur 7 segments'], ['clock', 'Horloge'], ...plots];
  }
  if (isScalarEnum(type)) return control ? [['select', 'Liste déroulante']] : [['field', 'Afficheur']];
  if (isScalarCluster(type)) return [['group', 'Groupe'], ...plots];
  if (type === 'string') return [['text', control ? 'Champ de texte' : 'Afficheur de texte'], ['tree', 'Arbre'], control ? ['files', 'Explorateur de fichiers'] : ['web', 'Cadre web']];
  if (isImage(type)) return control ? [['text', 'Saisie']] : [['picture', 'Afficheur d\'image'], ['text', 'Texte']];
  const table = tableKind(type) ? [['table', 'Tableur']] : [];
  if (splitType(type).rank === 1 && !control) return [['list', 'Liste'], ['text', 'Texte'], ...table, ...plots];
  return [['text', control ? 'Saisie' : 'Texte'], ...table, ...plots];
}

// Celle qu'il prend : celle qu'on lui demande, si elle lui convient ; sinon la première. Une image dont on ne demande rien
// se lit en toutes lettres, « image 640 × 480 » : le champ d'un groupe, et ce qu'une face-avant montrait d'elle avant de
// savoir la montrer.
export const styleOf = (type, control, wanted, fields) => {
  const styles = stylesFor(type, control, fields);
  return styles.some(([id]) => id === wanted) ? wanted : !wanted && isImage(type) ? 'text' : styles[0][0];
};

// Un bouton porte son nom : il n'a pas de libellé au-dessus de lui.
export const isKey = (style) => style === 'button' || style === 'lit';
// Une barre, une glissière sont couchées, ou debout (« dir » : « v ») ; un réservoir, un thermomètre sont toujours debout.
export const isUpright = (style, props) => style === 'tank' || style === 'thermo' || ((style === 'bar' || style === 'slider') && props?.dir === 'v');
// Les formes qui ont une échelle : des bornes, et de quoi les graduer.
export const hasScale = (style) => ['bar', 'gauge', 'tank', 'thermo', 'knob'].includes(style);
// Leur échelle est graduée d'office (« scale »), sauf celle d'une barre, qui ne l'est que si on le demande.
export const scaleShown = (style, props) => hasScale(style) && (typeof props?.scale === 'boolean' ? props.scale : style !== 'bar');
// Les formes qui prennent la couleur qu'on leur règle (« color ») à la place de celle de leur type.
export const isTinted = (style) => ['bar', 'gauge', 'tank', 'thermo', 'knob', 'big', 'seven'].includes(style);
// La hauteur qu'on règle à un élément est celle de ce qu'il dessine : la barre s'épaissit, le bouton, la case d'un champ, le
// voyant grandissent (style.css, « La hauteur réglée »). Une glissière couchée est la seule à garder la sienne : c'est le
// navigateur qui la dessine.
export const takesHeight = (style, props) => style !== 'slider' || isUpright(style, props);

// La taille d'office du corps d'un élément, en pixels : sa largeur, et sa hauteur quand elle se règle (sinon 0 : celle de
// son contenu).
export function defaultSize(type, control, style, props = {}) {
  if (isPlot(style)) return style === 'xy' ? { w: 300, h: 300 } : { w: 380, h: 230 };
  if (style === 'table') return { w: 320, h: 180 };
  if (style === 'tree') return { w: 220, h: 200 };
  if (style === 'files') return { w: 320, h: 240 };
  if (style === 'web') return { w: 360, h: 260 };
  if (isBool(type)) return { w: style === 'button' ? 120 : 150, h: 0 };
  if (isNumber(type)) {
    if (style === 'gauge') return { w: 200, h: 172 };
    if (style === 'knob') return { w: 150, h: 150 };
    if (style === 'tank') return { w: 110, h: 190 };
    if (style === 'thermo') return { w: 90, h: 200 };
    if (style === 'big' || style === 'seven') return { w: 180, h: 0 };
    // Une horloge à aiguilles est aussi haute que large, son nom au-dessus ; celle qui écrit l'heure tient sur une ligne.
    if (style === 'clock') return ['digits', 'seven'].includes(props.dial) ? { w: 180, h: 0 } : { w: 130, h: 150 };
    if (isUpright(style, props)) return { w: 80, h: 180 };
    return { w: style === 'slider' || style === 'bar' ? 200 : 150, h: 0 };
  }
  if (isScalarEnum(type)) return { w: 170, h: 0 };
  if (isScalarCluster(type)) return { w: 230, h: 0 };
  if (type === 'string') return props.lines > 1 ? { w: 240, h: 90 } : { w: 200, h: 0 };
  if (style === 'picture') return { w: 240, h: 190 };
  if (style === 'list') return { w: 170, h: 150 };
  if (isMultiline(type)) return { w: 240, h: 100 };
  return { w: 220, h: 0 };
}

// Une valeur de ce type écrite pour être lue : celle d'un indicateur, d'un champ au repos.
export function shownText(type, value, props = {}) {
  const { base, rank } = splitType(type);
  if (isImage(type)) return value && value.w ? `image ${value.w} × ${value.h}` : 'image vide';
  if (isSound(type)) {
    if (!value || !value.n) return 'son vide';
    const s = value.fe ? value.n / value.fe : 0;
    return `son de ${s.toLocaleString('fr-FR', { maximumFractionDigits: 2 })} s, ${value.fe} Hz, ${value.voies === 1 ? 'mono' : value.voies === 2 ? 'stéréo' : value.voies + ' voies'}`;
  }
  if (rank === 0 && base === 'string' && value && typeof value === 'object') return 'octets : ' + String(value.hex || '').replace(/(..)(?=.)/g, '$1 ').toUpperCase();
  if (rank === 0 && isFloatBase(base)) {
    const n = Number(value);
    if (Number.isNaN(n)) return 'NaN';
    if (!Number.isFinite(n)) return n > 0 ? '+∞' : '−∞';
    return Number.isInteger(props.digits) ? n.toFixed(Math.min(12, Math.max(0, props.digits))) : String(n);
  }
  if (rank === 0 && isIntBase(base)) return intText(value ?? 0, props.base || '', base);
  if (isScalarCluster(type)) return '';
  if (!isEditable(type)) {
    const count = Array.isArray(value) ? value.length : 0;
    return rank ? `tableau de ${count} élément${count > 1 ? 's' : ''}` : '';
  }
  return valueText(type, plain(type, value), props.base || '');
}

// La même valeur, où ce que valueText ne sait pas écrire (un flottant non fini) devient 0.
function plain(type, value) {
  const { base, rank } = splitType(type);
  if (!isFloatBase(base) && base !== 'c64') return value;
  const fix = (v, depth) => (depth > 0 ? (Array.isArray(v) ? v.map((x) => fix(x, depth - 1)) : [])
    : base === 'c64' ? (Array.isArray(v) ? v.map((x) => (Number.isFinite(Number(x)) ? Number(x) : 0)) : v)
      : Number.isFinite(Number(v)) ? v : 0);
  return fix(value, rank);
}

const unitSuffix = (props) => (props.unit ? ' ' + props.unit : '');

// ------------------------------------------------------------------------------------------------------------------
// Un élément. spec : { type, control, style, props, name } ; env : { fields(nomDuType), onInput(message), compact }. Un
// tableur, un arbre disent aussi ce qu'on fait de leurs cases, de leurs branches : env.onGesture(événement, cases).
// Une image demande ses pixels, quand elle change, à env.picture(k) : une promesse d'un ImageData, k fois plus petit que
// l'image, ou de rien. Une horloge sans variable (spec.loose) montre l'heure du poste.
// Les fichiers du disque (files.js) : spec.path, ce que le diagramme attend du texte d'une commande quand il en fait un
// chemin ({ kind, files }) ; env.browse(valeur, demande), qui en fait choisir un et rend une promesse du chemin choisi, ou de
// null ; env.disk, de quoi lire un dossier. Sans browse, un champ n'a pas de petit dossier. La page d'un cadre web (webframe.js) :
// env.frames, de quoi la donner ; sans lui, le cadre dit seulement ce qu'il montrera.
// Rend { root, set(valeur, périmée), get() }. Un message : { value } ; pour un bouton armé { value: true, latch: true,
// held } puis { release: true }. Un graphe (0.60) rend aussi « graph » (graph.js) ; env lui donne more() — les autres
// indicateurs tracés avec lui, [{ name, type, value }] —, view — où il range son zoom et ses courbes cachées, pour les
// retrouver quand on le reconstruit — et, déroulant, trails() : ses courbes, d'après ce que le programme a gardé de
// chaque écriture. Un arbre prend de more() le tableau de textes qui donne ses branches, s'il en a un ; un tableur et un
// arbre rangent dans view ce qu'on y voit. « follows » : il montre d'autres variables que la sienne (more), et se
// redessine quand l'une d'elles change. « mark(id) », d'un tableur et d'un arbre : sur la feuille d'un éditeur, cerne la
// colonne, la branche que règle sa fiche. « line(rang) », de ce qui a des lignes : fait défiler jusqu'à l'une d'elles.
// « redress(réglages) », d'un cadre web : il prend ces réglages sans que son corps soit refait, et sa page y reste.
// ------------------------------------------------------------------------------------------------------------------

export function createElement(spec, env) {
  const { type, control } = spec;
  const props = spec.props || {};
  const style = styleOf(type, control, spec.style, env.fields);
  const root = h('div', {
    class: `fe ${typeClass(type)} ${control ? 'fe-control' : 'fe-indicator'} fs-${style}` + (env.compact ? ' fe-compact' : '') + designClasses(designOf(props)).map((x) => ' ' + x).join(''),
    dataset: { style },
  });
  const label = h('div', { class: 'fe-label', title: spec.name }, props.label || spec.name);
  const body = h('div', { class: 'fe-body' });
  if (!props.hideLabel) root.append(label);
  root.append(body);
  if (isNumber(type) && isUpright(style, props)) root.classList.add('fe-upright', 'fe-tall');
  // Sa couleur, quand on la lui règle : elle remplace celle de son type, pour tout ce qu'il dessine.
  // « --own » dit à une famille de design qu'elle est réglée : les chiffres d'un afficheur ont sinon l'encre de cette famille.
  if (isNumber(type) && isTinted(style) && colorOf(props.color)) {
    root.style.setProperty('--tc', colorOf(props.color));
    root.style.setProperty('--own', colorOf(props.color));
  }
  const make = isPlot(style) ? graphElement : style === 'table' ? tableElement : style === 'tree' ? createTree : style === 'files' ? createFiles : style === 'web' ? createWebFrame
    : isBool(type) ? boolElement : isNumber(type) ? numberElement : isScalarEnum(type) ? enumElement : isScalarCluster(type) ? clusterElement
      : style === 'picture' ? pictureElement : textElement;
  const made = make({ ...spec, style, props }, env, body, root);
  return {
    root,
    set(value, stale = false) {
      root.classList.toggle('stale', !!stale);
      made.set(value);
    },
    get: made.get,
    graph: made.graph || null,
    follows: !!(made.graph || made.follows),
    mark: made.mark || null,
    line: made.line || null,
    redress: made.redress ? (next) => {
      label.textContent = next.label || spec.name;
      if (next.hideLabel) label.remove();
      else root.prepend(label);
      made.redress(next);
    } : null,
  };
}

// --- L'apparence et l'état réglés d'un élément --------------------------------------------------------------------------

// Pose sur la boîte d'un élément — « .face-item », ou celle d'une page écrite à la main — ce que ses réglages disent de
// son état (« dimmed », « invisible ») et de son apparence (police, lettres, fond, bordure : lookOf, scale.js), et en
// retire ce qu'ils ne disent plus. On l'appelle à la naissance de l'élément (fillSheet, drawView, dressView), puis autant
// qu'on veut, avec ses réglages du moment : quand le diagramme en change un, quand on a redessiné son corps.
// editing : la feuille est celle d'un éditeur — un élément grisé ou invisible y reste à portée, pour qu'on le règle, et
// la feuille de style y montre l'invisible, pâli.
// Grisé ou invisible, c'est le corps de l'élément (« .fe », « .fd ») qui devient inerte — ni souris, ni clavier — et non
// sa boîte : celle-ci, la page la rend inerte de son côté quand le diagramme a fini (vue.js). Sa valeur reste tenue à jour.
// Et l'on ne rend la main qu'à un corps qu'on a rendu inerte ici : le bloc de HTML d'un canevas l'est d'office
// (designer.js), et le reste quoi qu'on règle.
const looks = new WeakMap();   // boîte -> ce qu'on y a posé, pour dire à un graphe que ses couleurs ont changé
const stilled = new WeakSet(); // les corps rendus inertes ici

export function applyLook(box, props, { editing = false } = {}) {
  const look = lookOf(props);
  for (const cls of LOOK_CLASSES) box.classList.toggle(cls, look.classes.includes(cls));
  for (const name of LOOK_VARS) {
    if (name in look.vars) box.style.setProperty(name, look.vars[name]);
    else box.style.removeProperty(name);
  }
  const body = [...box.children].find((node) => node.classList.contains('fe') || node.classList.contains('fd'));
  if (body && look.off && !editing) {
    if (!body.inert) stilled.add(body);
    body.inert = true;
  } else if (body && stilled.delete(body)) body.inert = false;
  // La famille d'un décor. Celle d'un élément tient à son dessin : son corps naît avec (createElement).
  if (body?.classList.contains('fd')) {
    for (const design of DESIGNS) for (const cls of designClasses(design)) body.classList.remove(cls);
    body.classList.add(...designClasses(designOf(props)));
  }
  // Un graphe lit ses couleurs et sa police une fois, sur lui-même : il les relit quand elles changent. Le HTML d'un cadre web de
  // même.
  const said = JSON.stringify(look.vars);
  if (looks.has(box) && looks.get(box) !== said) {
    for (const node of box.querySelectorAll('.fg, .fe-web')) node.dispatchEvent(new Event('fl-theme'));
  }
  looks.set(box, said);
  return look;
}

// Ce qu'un texte de décor règle sur ses lettres mêmes — leur taille, leur graisse, leur alignement, leur couleur
// (« size », « bold », « align », « color ») —, sur une face-avant comme dans une vue.
export function styleLabel(node, item) {
  const size = Math.round(Number(item.size));
  if (size >= 6 && size <= 400) node.style.fontSize = size + 'px';
  if (item.bold === false) node.style.fontWeight = '400';
  if (['left', 'center', 'right'].includes(item.align)) node.style.textAlign = item.align;
  // Sa couleur : un des noms que chaque thème teint à sa façon, ou un code écrit.
  if (colorOf(item.color)) node.style.color = colorOf(item.color);
  return node;
}

// --- Graphe (0.60) ---------------------------------------------------------------------------------------------------

// Le tracé d'office d'un graphe : des points pour des complexes sur un graphe XY (une constellation), une ligne sinon.
export const defaultPlot = (type, style) => (style === 'xy' && splitType(type).base === 'c64' ? 'points' : 'line');

// Les noms que l'on a donnés aux courbes, un par ligne ; une ligne vide laisse le sien à la courbe.
const curveNames = (props) => String(props.names || '').split('\n').map((s) => s.trim());

function graphElement(spec, env, body, root) {
  const { type, style, props } = spec;
  root.classList.add('fe-tall');
  const graph = createGraph(env.view || {});
  body.append(graph.root);
  let value = null;
  const draw = () => {
    let series;
    if (style === 'chart') series = env.trails ? env.trails() : [];
    else {
      const opts = { name: props.label || spec.name, x0: props.x0, dx: props.dx };
      series = seriesOf(style, type, value, env.fields, opts);
      for (const m of env.more ? env.more() : []) series.push(...seriesOf(style, m.type, m.value, env.fields, { ...opts, name: m.name }));
    }
    curveNames(props).forEach((name, k) => {
      if (name && series[k]) series[k].name = name;
    });
    graph.update({
      kind: style,
      series,
      props: {
        ...props,
        plot: props.plot || defaultPlot(type, style),
        xLabel: props.xLabel || (style === 'chart' && props.xMode === 'time' ? 'temps (s)' : ''),
        yLabel: props.yLabel || props.unit || '',
      },
    });
  };
  return {
    set(v) {
      value = v;
      draw();
    },
    get: () => value,
    graph,
  };
}

// --- Booléen ---------------------------------------------------------------------------------------------------------

function boolElement(spec, env, body, root) {
  const { control, style, props } = spec;
  const action = actionOf(props, style, spec.global === true);
  let value = false;
  let down = false;      // le bouton est tenu
  let inside = false;    // et le pointeur est encore dessus
  // Ce qui s'allume : un voyant, la lampe d'un bouton lumineux. Sa couleur est une de celles qui ont un nom, ou celle
  // qu'on écrit (« #c00000 ») ; un voyant est rond, ou carré (« shape »).
  const lit = (node) => {
    if (['red', 'amber', 'blue'].includes(props.color)) node.classList.add('led-' + props.color);
    else if (colorOf(props.color)) node.style.setProperty('--led', colorOf(props.color));
    return node;
  };
  const lamp = (cls) => {
    const node = lit(h('span', { class: cls }));
    if (props.shape === 'square') node.classList.add('led-square');
    return node;
  };
  const face = style === 'button' ? h('button', { class: 'fe-key', type: 'button' }, props.text || spec.name)
    : style === 'lit' ? lit(h('button', { class: 'fe-key fe-lit', type: 'button' }, lamp('fe-lamp'), h('span', { class: 'fe-key-text' }, props.text || spec.name)))
      : style === 'switch' ? h('button', { class: 'fe-switch', type: 'button', role: 'switch' }, h('span', { class: 'fe-knob' }))
        : style === 'rocker' ? h('button', { class: 'fe-rocker', type: 'button', role: 'switch' }, h('span', { class: 'fe-rock fe-rock-off' }, 'O'), h('span', { class: 'fe-rock fe-rock-on' }, 'I'))
          : style === 'toggle' ? h('button', { class: 'fe-toggle', type: 'button', role: 'switch' }, h('span', { class: 'fe-lever' }))
            : style === 'check' ? h('button', { class: 'fe-check', type: 'button', role: 'checkbox' })
              : lamp('fe-led');
  // Son état en toutes lettres, à côté : « vrai », « faux », ou les textes qu'on lui donne — sauf si on le cache (« hideText »).
  const state = isKey(style) || props.hideText ? null : h('span', { class: 'fe-state' });
  put(body, face, state);
  if (isKey(style)) root.querySelector('.fe-label')?.remove();   // le bouton porte son nom
  // La place de ce texte, d'après son nombre de lettres : le dessin qu'on agrandit la lui laisse (style.css, « La hauteur réglée »).
  const letters = !state ? 0 : Math.max(...[props.onText || 'vrai', props.offText || 'faux'].map((t) => [...String(t).trim()].length));
  const size = Math.round(Number(props.size));
  if (letters) body.style.setProperty('--room', `${letters * 6.5 * (size >= 6 && size <= 400 ? size / 12.5 : 1) + 6}px`);
  const paint = () => {
    root.classList.toggle('on', value);
    root.classList.toggle('down', down && inside);
    face.setAttribute('aria-pressed', String(value));
    if (face.getAttribute('role')) face.setAttribute('aria-checked', String(value));
    if (state) state.textContent = value ? (props.onText || 'vrai') : (props.offText || 'faux');
  };
  const say = (message) => env.onInput?.(message);
  const press = () => {
    down = true;
    inside = true;
    if (action === 'switch-press') {
      value = !value;
      say({ value });
    } else if (action === 'switch-hold') {
      value = true;
      say({ value });
    } else if (action === 'latch-press') {
      value = true;
      say({ value, latch: true });
    } else if (action === 'latch-hold') {
      value = true;
      say({ value, latch: true, held: true });
    }
    paint();
  };
  const release = (over) => {
    if (!down) return;
    down = false;
    if (action === 'switch-release' && over) {
      value = !value;
      say({ value });
    } else if (action === 'switch-hold') {
      value = false;
      say({ value });
    } else if (action === 'latch-release' && over) {
      value = true;
      say({ value, latch: true });
    } else if (action === 'latch-hold') {
      say({ release: true });
    }
    paint();
  };
  if (control) {
    face.addEventListener('pointerdown', (e) => {
      if (e.button !== 0 || face.disabled) return;
      face.setPointerCapture?.(e.pointerId);
      press();
    });
    face.addEventListener('pointerup', (e) => {
      const r = face.getBoundingClientRect();
      release(e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom);
    });
    face.addEventListener('pointermove', (e) => {
      if (!down) return;
      const r = face.getBoundingClientRect();
      inside = e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
      paint();
    });
    face.addEventListener('pointercancel', () => release(false));
    // Au clavier : Espace ou Entrée appuient, leur relâchement relâche.
    face.addEventListener('keydown', (e) => {
      if ((e.key === ' ' || e.key === 'Enter') && !e.repeat && !down) {
        e.preventDefault();
        press();
      }
    });
    face.addEventListener('keyup', (e) => {
      if (e.key === ' ' || e.key === 'Enter') {
        e.preventDefault();
        release(true);
      }
    });
    face.addEventListener('blur', () => release(false));
    face.addEventListener('click', (e) => e.preventDefault());
    face.title = ACTIONS.find(([id]) => id === action)[1];
  } else if (face.tagName === 'BUTTON') {
    face.disabled = true;
  }
  paint();
  return {
    set(v) {
      if (down && (action === 'switch-hold' || action === 'latch-hold')) return;   // tenu : le doigt décide
      value = !!v;
      paint();
    },
    get: () => value,
  };
}

// --- Nombre ----------------------------------------------------------------------------------------------------------

function numberElement(spec, env, body, root) {
  const { type, control, style, props } = spec;
  const { base } = splitType(type);
  const float = isFloatBase(base);
  let value = 0;
  if (style === 'gauge') return gaugeElement(spec, body, root);
  if (style === 'knob') return knobElement(spec, env, body, root);
  if (style === 'big') return bigElement(spec, body);
  if (style === 'seven') return sevenElement(spec, body);
  if (style === 'clock') return clockElement(spec, body, root);
  if (style === 'bar' || style === 'tank' || style === 'thermo') return levelElement(spec, body);
  const lo = Number.isFinite(Number(props.min)) && props.min !== '' && props.min !== null && props.min !== undefined ? Number(props.min) : null;
  const hi = Number.isFinite(Number(props.max)) && props.max !== '' && props.max !== null && props.max !== undefined ? Number(props.max) : null;
  const step = Number(props.step) > 0 ? Number(props.step) : 1;
  const bound = (n) => (typeof n !== 'number' ? n : Math.min(hi ?? Infinity, Math.max(lo ?? -Infinity, n)));
  const say = (v) => {
    value = v;
    env.onInput?.({ value });
  };

  if (style === 'slider') {
    const from = lo ?? 0;
    const to = hi ?? (from < 100 ? 100 : from + 100);
    const readout = h('span', { class: 'fe-readout' });
    // Debout (« dir » : « v »), la glissière monte : son bas est le minimum.
    const range = h('input', {
      type: 'range', class: 'fe-range', min: String(from), max: String(to), step: String(float && !props.step ? (to - from) / 200 : step),
      orient: isUpright(style, props) ? 'vertical' : null,
    });
    const read = () => (float ? Number(range.value) : Math.round(Number(range.value)));
    const show = (v) => {
      readout.textContent = shownText(type, v, props) + unitSuffix(props);
      range.style.setProperty('--part', String(Math.round(partOf({ from, to }, v) * 1e4) / 1e4));   // ce qu'une famille de design colore
    };
    // Pendant le glissement, la valeur se lit ; elle n'est prise qu'au relâchement, sauf si on la veut à chaque pas.
    let held = false;     // on la tient : ce que le diagramme y écrit ne la fait pas sauter sous la main, et se montre après
    const put = () => {
      range.value = String(Number(value) || 0);
      show(value);
    };
    // Lâchée : le navigateur dit le relâchement, puis ce qu'il a réglé (« change »). C'est cela qu'elle montre alors.
    const drop = () => {
      if (held) setTimeout(() => { held = false; put(); }, 0);
    };
    for (const end of ['change', 'pointerup', 'pointercancel', 'blur']) range.addEventListener(end, drop);
    range.addEventListener('input', () => {
      held = true;
      show(read());
      if (props.when !== 'commit') say(read());
    });
    range.addEventListener('change', () => {
      if (props.when === 'commit') say(read());
    });
    body.append(range, readout);
    return {
      set(v) {
        value = v;
        if (!held) put();
      },
      get: () => value,
    };
  }

  if (!control) {
    const out = h('output', { class: 'fe-box' });
    body.append(out);
    return {
      set(v) {
        value = v;
        out.textContent = shownText(type, v, props) + unitSuffix(props);
      },
      get: () => value,
    };
  }

  const input = h('input', { class: 'fe-box', type: 'text', inputmode: float ? 'decimal' : 'numeric', spellcheck: 'false', autocomplete: 'off' });
  const text = (v) => (float ? shownText(type, v, { ...props, digits: undefined }) : intText(v ?? 0, props.base || '', base));
  const read = () => {
    const got = parseValue(type, input.value);
    if (!got.ok) return null;
    return bound(got.value);
  };
  const typed = typedIn(input, () => text(value));
  const commit = () => {
    const v = read();
    input.classList.toggle('invalid', v === null);
    if (v === null) return;
    typed.taken();
    if (v !== value) say(v);
    input.value = text(value);
  };
  input.addEventListener('input', () => {
    const v = read();
    input.classList.toggle('invalid', v === null);
    if (props.when !== 'input' || v === null) return;
    typed.taken();
    if (v !== value) say(v);
  });
  input.addEventListener('change', commit);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      commit();
      input.select();
    } else if (e.key === 'Escape') {
      typed.taken();
      input.value = text(value);
      input.classList.remove('invalid');
      input.blur();
    } else if ((e.key === 'ArrowUp' || e.key === 'ArrowDown') && typeof value === 'number') {
      e.preventDefault();
      nudge(e.key === 'ArrowUp' ? 1 : -1);
    }
  });
  // Les pas : un clic ajoute ou retire le pas, dans les bornes.
  const nudge = (sign) => {
    const now = read();
    const start = typeof now === 'number' ? now : typeof value === 'number' ? value : 0;
    const moved = bound(float ? Number((start + sign * step).toPrecision(12)) : Math.round(start + sign * step));
    const got = parseValue(type, String(moved));
    if (!got.ok) return;
    typed.taken();
    input.value = text(got.value);
    input.classList.remove('invalid');
    if (got.value !== value) say(got.value);
  };
  const stepper = (sign) => h('button', {
    class: 'fe-step', type: 'button', tabindex: '-1', title: sign > 0 ? 'Un pas de plus' : 'Un pas de moins',
    onclick: () => nudge(sign),
  }, sign > 0 ? '▲' : '▼');
  body.append(input, h('span', { class: 'fe-steps' }, stepper(1), stepper(-1)));
  if (props.unit) body.append(h('span', { class: 'fe-suffix' }, props.unit));
  return {
    set(v) {
      const news = v !== value;
      value = v;
      typed.told(news);
    },
    get: () => value,
  };
}

// Un champ où l'on écrit garde ce qu'on y tape jusqu'à ce que ce soit pris, qu'on y renonce ou qu'on le quitte. Le reste du
// temps, qu'il ait le clavier ou non, il montre la valeur du programme : celle que le diagramme vient d'écrire, ou de remettre
// à sa valeur initiale. said() : ce qu'il montre de la valeur du moment. Rend taken(), à appeler quand ce qu'on a tapé est pris
// ou oublié, et told(nouvelle), quand le programme donne une valeur.
function typedIn(input, said) {
  let typing = false;
  let missed = false;    // une valeur est venue pendant la frappe : elle se montre quand on quitte le champ
  const show = () => {
    missed = false;
    input.classList.remove('invalid');
    const words = said();
    if (input.value === words) return;
    // Tout son texte était choisi, la frappe allait le remplacer : le nouveau l'est aussi.
    const whole = document.activeElement === input && input.selectionStart === 0 && input.selectionEnd === input.value.length;
    input.value = words;
    if (whole) input.select();
  };
  input.addEventListener('input', () => { typing = true; });
  input.addEventListener('blur', () => {
    typing = false;
    if (missed) show();
  });
  return {
    taken() {
      typing = false;
      missed = false;
    },
    told(news) {
      if (typing) missed = missed || news;
      else if (news || document.activeElement !== input) show();   // la même, et le clavier ici : ce qu'on y lit est ce qu'on vient d'y taper
    },
  };
}

// --- Une barre, un réservoir, un thermomètre : une valeur le long d'une échelle ----------------------------------------

// Les graduations d'une barre, à côté d'elle : un trait par division, et sa valeur ; debout, de plus petits traits entre
// deux. Tout se place en pourcentage de la barre : l'échelle suit la taille qu'on donne à l'élément.
function levelScale(range, props, integer, upright) {
  const ticks = ticksOf(range, Math.round(Number(props.ticks)) || 0, integer);
  const texts = ticks.major.map((v) => tickText(v, ticks.step));
  const scale = h('div', { class: 'fe-scale', 'aria-hidden': 'true' });
  const place = (v) => {
    const at = (partOf(range, v) * 100).toFixed(2) + '%';
    return upright ? { bottom: at } : { left: at };
  };
  for (const v of upright ? ticks.minor : []) scale.append(h('span', { class: 'fe-tick minor', style: place(v) }));
  ticks.major.forEach((v, k) => {
    const end = k === 0 ? ' first' : k === ticks.major.length - 1 ? ' last' : '';
    scale.append(h('span', { class: 'fe-tick', style: place(v) }), h('span', { class: 'fe-tick-text' + end, style: place(v) }, texts[k]));
  });
  // Debout, l'échelle a la largeur de sa plus longue graduation.
  if (upright) scale.style.width = (Math.max(1, ...texts.map((t) => t.length)) + 1.5) + 'ch';
  thinLabels(scale, upright);
  return scale;
}

// De deux graduations écrites qui se chevaucheraient, la seconde s'efface — sauf la première et la dernière de l'échelle,
// qui restent toujours. La place dépend de la taille qu'on donne à l'élément : on la mesure chaque fois qu'elle change.
function thinLabels(scale, upright) {
  const labels = [...scale.querySelectorAll('.fe-tick-text')];
  if (labels.length < 3 || typeof ResizeObserver !== 'function') return;
  const span = (node) => {
    const r = node.getBoundingClientRect();
    return upright ? [r.top, r.bottom] : [r.left, r.right];
  };
  const apart = (a, b) => a[1] + 3 <= b[0] || b[1] + 3 <= a[0];
  new ResizeObserver(() => {
    for (const node of labels) node.style.visibility = '';
    const last = span(labels[labels.length - 1]);
    let kept = span(labels[0]);
    for (const node of labels.slice(1, -1)) {
      const now = span(node);
      if (apart(kept, now) && apart(now, last)) kept = now;
      else node.style.visibility = 'hidden';
    }
  }).observe(scale);
}

function levelElement(spec, body) {
  const { type, style, props } = spec;
  const range = rangeOf(props);
  const upright = isUpright(style, props);
  const zones = zonesOf(props, range);
  let value = 0;
  const fill = h('span', { class: 'fe-fill' });
  const bar = h('div', { class: 'fe-bar' }, fill);
  // Le repère (« mark ») : un trait en travers de la barre, à une valeur de l'échelle — un seuil, une consigne.
  const mark = numberOf(props.mark);
  if (mark !== null && !range.flat && mark >= range.from && mark <= range.to) {
    const at = (partOf(range, mark) * 100).toFixed(2) + '%';
    bar.append(h('span', { class: 'fe-mark', style: upright ? { bottom: at } : { left: at }, title: 'Repère : ' + shownText(type, mark, props) + unitSuffix(props) }));
  }
  const bulb = style === 'thermo' ? h('span', { class: 'fe-bulb' }) : null;
  // Le couvercle d'un réservoir (« lid ») : une plaque et sa poignée, ou un dôme. Il se pose au-dessus de la cuve, dont le
  // haut reste celui de l'échelle.
  const lid = style === 'tank' && ['flat', 'dome'].includes(props.lid) ? props.lid : '';
  const readout = props.readout === false ? null : h('span', { class: 'fe-readout' });
  const scale = scaleShown(style, props) && !range.flat ? levelScale(range, props, !isFloatBase(splitType(type).base), upright) : null;
  // Ce qui est rempli, quand il n'est pas d'une seule couleur (« paint ») : un dégradé tout le long de la barre, dont la part
  // remplie découvre le début (style.css, « .fe-painted »).
  const stops = stopsOf(props, zones, range);
  const glows = designOf(props) === 'neon';
  if (stops.length) {
    fill.classList.add('fe-painted');
    fill.style.setProperty('--paint-0', stops[0].color || 'var(--tc)');
    fill.style.setProperty('--paint', `linear-gradient(to ${upright ? 'top' : 'right'}, ${stops.map((x) => `${x.color || 'var(--tc)'} ${(x.at * 100).toFixed(2)}%`).join(', ')})`);
    if (bulb) bulb.style.background = stops[0].color;
    if (bulb && glows) bulb.style.setProperty('--k-spill', stops[0].color);
  }
  // Une barre couchée sans graduation reste ce qu'elle a toujours été : la barre, puis sa valeur. Sinon la barre et son
  // échelle vont ensemble, dans une piste.
  if (!upright && !scale) put(body, bar, readout);
  else {
    put(body, h('div', { class: 'fe-track' + (scale ? ' scaled' : '') + (lid ? ' lid-' + lid : '') },
      upright ? [scale, h('div', { class: 'fe-column' }, lid ? h('span', { class: 'fe-lid' }) : null, bar, bulb)] : [bar, scale]), readout);
  }
  return {
    set(v) {
      value = v;
      const part = (partOf(range, v) * 100).toFixed(2) + '%';
      if (upright) fill.style.height = part;
      else fill.style.width = part;
      bar.style.setProperty('--at', part);
      const tint = zoneAt(zones, v);
      if (stops.length) fill.style.setProperty('--part', String(Math.max(0.0001, partOf(range, v))));
      else {
        // Dans une zone de couleur, ce qui est rempli prend la sienne.
        fill.style.background = tint;
        if (bulb) bulb.style.background = tint;
      }
      // … et en Néon, ce qui luit autour.
      if (glows) fill.style.setProperty('--k-spill', tint);
      if (glows && bulb && !stops.length) bulb.style.setProperty('--k-spill', tint);
      if (readout) readout.textContent = shownText(type, v, props) + unitSuffix(props);
    },
    get: () => value,
  };
}

// --- Un grand afficheur : la valeur en grands chiffres, son unité à côté ----------------------------------------------

function bigElement(spec, body) {
  const { type, props } = spec;
  let value = 0;
  const digits = h('span', { class: 'fe-big-value' });
  const out = h('output', { class: 'fe-big' }, digits, props.unit ? h('span', { class: 'fe-big-unit' }, props.unit) : null);
  // Sept chiffres et son unité, comptés en hauteurs de lettre : ce qui doit tenir dans la largeur qu'on lui donne.
  if (props.unit) out.style.setProperty('--wide', String(4.25 + 0.18 + 0.22 * [...String(props.unit).trim()].length));
  const size = Math.round(Number(props.size));
  if (size >= 6 && size <= 400) out.style.fontSize = size + 'px';
  body.append(out);
  return {
    set(v) {
      value = v;
      digits.textContent = shownText(type, v, props);
    },
    get: () => value,
  };
}

// --- Le boîtier d'un cadran, d'une horloge -----------------------------------------------------------------------------
//
// En Relief, en Pupitre et en Néon, un cadran est un disque entier dans son cerclage, et ce qu'il montre s'y dessine un peu plus
// petit. Pour chacun : l'épaisseur du cerclage et l'échelle du dedans, d'un cadran (« gauge ») et d'une horloge (« clock »).
const CASES = { relief: { gauge: [8, 0.95], clock: [6.5, 0.9] }, desk: { gauge: [9, 0.94], clock: [7, 0.88] }, neon: { gauge: [2, 0.97], clock: [1.5, 0.98] } };
// L'épaisseur de l'arc d'un cadran, d'un bouton rotatif, quand ce n'est pas celle d'office (DIAL, KNOB).
const BANDS = { soft: { gauge: 11, knob: 6 }, desk: { gauge: 6 }, neon: { gauge: 5 } };

// Un dégradé d'un dessin, du haut vers le bas, ou depuis un point qui prend la lumière (« lit ») : ses trois couleurs sont celles
// que la feuille de style donne à ses arrêts (« cls-0 » à « cls-2 »).
let dyes = 0;
function dye(cls, lit = false) {
  const id = `fk-dye-${++dyes}`;
  const stops = [0, 0.5, 1].map((at, k) => s('stop', { offset: at, class: `${cls}-${k}` }));
  return { paint: `url(#${id})`, node: lit ? s('radialGradient', { id, cx: 0.38, cy: 0.3, r: 0.8 }, stops) : s('linearGradient', { id, x1: 0, y1: 0, x2: 0, y2: 1 }, stops) };
}

// Le cerclage et la face d'un disque de rayon « r », centré en (cx, cy).
function caseOf(design, kind, cx, cy, r) {
  const [rim] = CASES[design][kind];
  const [ring, face] = [dye('fe-case'), dye('fe-face')];
  return [s('defs', {}, ring.node, face.node), s('circle', { class: 'fe-face', cx, cy, r: r - rim + 0.5, fill: face.paint }),
    s('circle', { class: 'fe-case', cx, cy, r: r - rim / 2, 'stroke-width': rim, stroke: ring.paint, fill: 'none' })];
}

// --- Un afficheur 7 segments, une horloge (shapes.js) -------------------------------------------------------------------

const short = (n) => String(Math.round(n * 100) / 100);

// Des cases à sept segments, d'un bord gauche et d'une ligne haute donnés, dans les mesures de leur dessin ; penchées. ghost :
// les segments éteints se voient, pâles.
function cellNodes(cells, left, top, ghost) {
  const nodes = [];
  let x = left + CELL.high * CELL.lean;
  const at = ([px, py]) => [x + px - CELL.lean * py, top + py];
  const point = (p, r, on) => {
    const [cx, cy] = at(p);
    nodes.push(s('circle', { class: 'fe-seg' + (on ? ' on' : ''), cx: short(cx), cy: short(cy), r }));
  };
  for (const cell of cells) {
    if (cell.colon) {
      for (const p of CELL.colons) point(p, CELL.colonR, true);
      x += CELL.colon;
      continue;
    }
    for (const [name, corners] of Object.entries(SEGMENTS)) {
      const on = cell.lit.includes(name);
      if (on || ghost) nodes.push(s('polygon', { class: 'fe-seg' + (on ? ' on' : ''), points: corners.map((c) => at(c).map(short).join(',')).join(' ') }));
    }
    if (cell.dot || ghost) point(CELL.dot, CELL.dotR, cell.dot);
    x += CELL.step;
  }
  return nodes;
}

function sevenElement(spec, body) {
  const { type, props } = spec;
  const places = Math.round(Number(props.places)) || 0;
  const ghost = props.ghost !== false;
  const unit = String(props.unit || '').trim();
  let value = 0;
  let drawn = null;
  const svg = s('svg', { class: 'fe-seven', role: 'img' });
  body.append(svg);
  return {
    set(v) {
      value = v;
      const text = shownText(type, v, props);
      if (text === drawn) return;
      drawn = text;
      const cells = cellsOf(text, places, props.zeros === true);
      const wide = cellsWidth(cells);
      svg.setAttribute('viewBox', `0 0 ${short(wide + unitRoom(unit))} ${CELL.high}`);
      svg.setAttribute('aria-label', text + unitSuffix(props));
      svg.replaceChildren(...cellNodes(cells, 0, 0, ghost), ...(unit ? [s('text', { class: 'fe-seven-unit', x: short(wide + UNIT.gap), y: CELL.high, 'font-size': UNIT.size }, unit)] : []));
    },
    get: () => value,
  };
}

// Une horloge : l'instant qu'on lui donne, en secondes depuis 1970 (« Horodatage ») — sans variable (spec.loose), l'heure du
// poste, qu'elle suit d'elle-même. Des aiguilles, ou l'heure écrite, en chiffres ou en 7 segments (« dial ») ; les secondes,
// la date, les chiffres du cadran se choisissent.
function clockElement(spec, body, root) {
  const { props } = spec;
  const dial = ['digits', 'seven'].includes(props.dial) ? props.dial : 'hands';
  const seconds = props.seconds !== false;
  const frame = clockFrame(dial, seconds, props.date === true);
  const middle = short(frame.w / 2);
  let value = 0;
  let drawn = null;
  if (colorOf(props.color)) root.style.setProperty('--hand', colorOf(props.color));
  const date = props.date === true ? s('text', { class: 'fe-clock-date', x: middle, y: frame.dateY, 'font-size': frame.dateSize }) : null;
  const svg = s('svg', { class: `fe-clock fe-clock-${dial}`, viewBox: `0 0 ${short(frame.w)} ${frame.h}`, role: 'img' });
  let show;   // montre une heure (clockOf), ou qu'on n'en a pas (null)
  if (dial === 'hands') {
    root.classList.add('fe-tall');
    const F = DIAL_FACE;
    const line = (cls, o, deg) => s('line', { class: cls, x1: 0, y1: -o.from, x2: 0, y2: -o.to, 'stroke-width': o.wide, transform: deg ? `rotate(${deg})` : null });
    const numbered = props.numerals === true;
    const ticks = Array.from({ length: 12 }, (_, k) => line('fe-clock-tick', k % 3 ? (numbered ? F.slim : F.tick) : numbered ? F.slimQuarter : F.quarter, k * 30));
    const numerals = numbered ? Array.from({ length: 12 }, (_, k) => {
      const [x, y] = pointAt(0, 0, F.numeral, (k + 1) * 30);
      return s('text', { class: 'fe-clock-numeral', x: short(x), y: short(y), 'font-size': F.letters }, String(k + 1));
    }) : null;
    const hands = { hour: line('fe-clock-hand', F.hour), minute: line('fe-clock-hand', F.minute), second: seconds ? line('fe-clock-second', F.second) : null };
    const moving = s('g', {}, hands.hour, hands.minute, hands.second, s('circle', { class: 'fe-clock-hub', r: F.hub }));
    const design = designOf(props);
    const cased = CASES[design];
    if (cased) svg.append(...caseOf(design, 'clock', frame.cx, frame.cy, 49));
    svg.append(s('g', { class: 'fe-clock-dial', transform: `translate(${frame.cx} ${frame.cy})` + (cased ? ` scale(${cased.clock[1]})` : '') },
      cased ? null : s('circle', { class: 'fe-clock-face', r: F.r }), ticks, numerals, moving));
    show = (now) => {
      moving.style.display = now ? '' : 'none';
      for (const [name, node] of Object.entries(hands)) {
        if (now && node) node.setAttribute('transform', `rotate(${short(now[name])})`);
      }
    };
  } else {
    const blank = seconds ? '--:--:--' : '--:--';
    const time = dial === 'digits' ? s('text', { class: 'fe-clock-time', x: middle, y: frame.timeY, 'font-size': frame.timeSize }) : s('g', {});
    svg.append(time);
    show = (now) => {
      const text = now ? now.time : blank;
      if (dial === 'digits') {
        time.textContent = text;
        return;
      }
      const cells = cellsOf(text);
      time.replaceChildren(...cellNodes(cells, (frame.w - cellsWidth(cells)) / 2, 0, props.ghost !== false));
    };
  }
  if (date) svg.append(date);
  body.append(svg);
  const paint = (at) => {
    const now = clockOf(at, seconds);
    const said = now ? `${now.date}, ${now.time}` : 'pas d\'heure';
    if (said === drawn) return;
    drawn = said;
    show(now);
    if (date) date.textContent = now ? now.date : '';
    svg.setAttribute('aria-label', said);
  };
  // L'heure du poste : à chaque seconde qui commence, tant que l'horloge est dans la page. Retirée, elle s'arrête ; remise,
  // on lui redit sa valeur, et elle repart.
  let timer = 0;
  let seen = false;
  const tick = () => {
    timer = 0;
    if (root.isConnected) seen = true;
    else if (seen) return;
    const now = Date.now();
    paint(now / 1000);
    timer = setTimeout(tick, 1005 - (now % 1000));
  };
  return {
    set(v) {
      value = v;
      if (!spec.loose) paint(v);
      else if (!timer) tick();
    },
    get: () => value,
  };
}

// --- Un cadran, un bouton rotatif : une valeur sur un arc --------------------------------------------------------------

// Les mesures d'un cadran et d'un bouton rotatif dans leur dessin, un SVG qui prend la taille de l'élément : sa largeur
// et sa hauteur, son centre, le rayon de son arc et l'épaisseur de son trait.
const DIAL = { w: 200, h: 152, cx: 100, cy: 96, r: 86, band: 9 };
const KNOB = { w: 150, h: 132, cx: 75, cy: 70, r: 46, band: 3.5 };

// Un trait le long d'un rayon, d'une distance du centre à une autre, là où tombe cette part de l'échelle.
function spoke(geo, part, r0, r1, cls) {
  const [x1, y1] = pointAt(geo.cx, geo.cy, r0, angleOf(part));
  const [x2, y2] = pointAt(geo.cx, geo.cy, r1, angleOf(part));
  return s('line', { class: cls, x1: x1.toFixed(2), y1: y1.toFixed(2), x2: x2.toFixed(2), y2: y2.toFixed(2) });
}

// L'arc d'une échelle et ses zones de couleur : l'arc entier d'abord, puis chaque zone par-dessus. Une zone qui touche
// un bout de l'arc lui donne sa couleur, arrondi compris.
function bandOf(geo, range, zones) {
  const nodes = [s('path', { class: 'fe-band', 'stroke-width': geo.band, d: arcPath(geo.cx, geo.cy, geo.r, angleOf(0), angleOf(1)) })];
  for (const z of zones) {
    const ends = [partOf(range, z.from), partOf(range, z.to)];
    const zone = s('path', { class: 'fe-zone', 'stroke-width': geo.band, d: arcPath(geo.cx, geo.cy, geo.r, angleOf(ends[0]), angleOf(ends[1])) });
    zone.style.stroke = z.color;
    nodes.push(zone);
    for (const end of ends.filter((p) => p <= 0 || p >= 1)) {
      const [x, y] = pointAt(geo.cx, geo.cy, geo.r, angleOf(end));
      const cap = s('circle', { class: 'fe-zone-cap', cx: x.toFixed(2), cy: y.toFixed(2), r: geo.band / 2 });
      cap.style.fill = z.color;
      nodes.push(cap);
    }
  }
  return nodes;
}

// Les graduations d'un arc. o : { major: [de, à], minor: [de, à] ou rien, text, outside } — entre quelles distances du
// centre vont les grands et les petits traits, à quelle distance s'écrivent les valeurs, et si c'est hors de l'arc.
function dialTicks(geo, range, props, integer, o) {
  const ticks = ticksOf(range, Math.round(Number(props.ticks)) || 0, integer);
  const nodes = [];
  for (const v of o.minor ? ticks.minor : []) nodes.push(spoke(geo, partOf(range, v), o.minor[0], o.minor[1], 'fe-dial-tick minor'));
  for (const v of ticks.major) {
    const deg = angleOf(partOf(range, v));
    const [x, y] = pointAt(geo.cx, geo.cy, o.text, deg);
    // Hors de l'arc, un nombre s'écarte de lui : il s'écrit vers la gauche à gauche, vers la droite à droite.
    const lean = Math.sin(deg * Math.PI / 180);
    const cls = !o.outside || Math.abs(lean) < 0.3 ? 'fe-dial-text' : lean < 0 ? 'fe-dial-text before' : 'fe-dial-text after';
    nodes.push(spoke(geo, partOf(range, v), o.major[0], o.major[1], 'fe-dial-tick'), s('text', { class: cls, x: x.toFixed(2), y: y.toFixed(2) }, tickText(v, ticks.step)));
  }
  return nodes;
}

// Le repère d'une échelle (« mark ») sur un arc : un trait en travers.
function dialMark(geo, range, props) {
  const mark = numberOf(props.mark);
  if (mark === null || range.flat || mark < range.from || mark > range.to) return null;
  return spoke(geo, partOf(range, mark), geo.r - geo.band / 2 - 3, geo.r + geo.band / 2 + 3, 'fe-dial-mark');
}

const turned = (geo, part) => `translate(${geo.cx} ${geo.cy}) rotate(${angleOf(part).toFixed(2)})`;

function gaugeElement(spec, body, root) {
  const { type, props } = spec;
  const geo = { ...DIAL, band: BANDS[designOf(props)]?.gauge ?? DIAL.band };
  const range = rangeOf(props);
  let value = 0;
  root.classList.add('fe-tall');
  const needle = s('g', { class: 'fe-needle' }, s('path', { d: `M-3.4 0L0 ${-(geo.r - 36)}L3.4 0Z` }));
  const digits = props.readout === false ? null : s('text', { class: 'fe-dial-value', x: geo.cx, y: geo.cy + 36 });
  const design = designOf(props);
  const cased = CASES[design];
  const dial = [
    bandOf(geo, range, zonesOf(props, range)),
    scaleShown('gauge', props) ? dialTicks(geo, range, props, !isFloatBase(splitType(type).base), { major: [geo.r - 9, geo.r - 18], minor: [geo.r - 9, geo.r - 13], text: geo.r - 30 }) : null,
    dialMark(geo, range, props),
    needle,
    s('circle', { class: 'fe-hub', cx: geo.cx, cy: geo.cy, r: 6.5 }),
    digits,
    digits && props.unit ? s('text', { class: 'fe-dial-unit', x: geo.cx, y: geo.cy + 51 }, props.unit) : null,
  ];
  // Dans un boîtier, le dessin est carré, et le cadran y tient, centré, un peu plus petit.
  const svg = s('svg', { class: 'fe-gauge', viewBox: cased ? '0 0 200 200' : `0 0 ${geo.w} ${geo.h}`, role: 'img' },
    cased ? [...caseOf(design, 'gauge', 100, 100, 99), s('g', { transform: `translate(100 100) scale(${cased.gauge[1]}) translate(${-geo.cx} ${-geo.cy})` }, dial)] : dial);
  body.append(svg);
  return {
    set(v) {
      value = v;
      needle.setAttribute('transform', turned(geo, partOf(range, v)));
      const text = shownText(type, v, props);
      if (digits) digits.textContent = text;
      svg.setAttribute('aria-label', text + unitSuffix(props));
    },
    get: () => value,
  };
}

// On le tourne en tirant autour de son centre, ou d'un clic sur son échelle ; au clavier, les flèches ajoutent ou retirent
// un pas, Page précédente et Page suivante dix, Origine et Fin vont aux bornes.
function knobElement(spec, env, body, root) {
  const { type, props } = spec;
  const geo = { ...KNOB, band: BANDS[designOf(props)]?.knob ?? KNOB.band };
  const float = isFloatBase(splitType(type).base);
  const range = rangeOf(props);
  const fine = Number(props.step) > 0 ? Number(props.step) : float ? (range.to - range.from) / 200 : 1;
  let value = 0;
  let held = false;    // on le tourne : c'est la main qui décide, pas le programme
  let late = null;     // … et ce qu'il y écrit pendant ce temps ({ value }) se montre une fois le bouton lâché
  let before = 0;      // sa valeur quand on l'a pris
  root.classList.add('fe-tall');
  const reach = s('path', { class: 'fe-reach', 'stroke-width': geo.band });
  const pointer = s('g', { class: 'fe-pointer' }, s('line', { x1: 0, y1: -15, x2: 0, y2: -28 }));
  const metal = CASES[designOf(props)] ? dye('fe-turned', true) : null;   // le corps d'une famille qui a des matières
  const digits = props.readout === false ? null : s('text', { class: 'fe-dial-value', x: geo.cx, y: geo.cy + 51 });
  const svg = s('svg', {
    class: 'fe-rotary', viewBox: `0 0 ${geo.w} ${geo.h}`, role: 'slider', tabindex: '0',
    'aria-label': props.label || spec.name, 'aria-valuemin': range.from, 'aria-valuemax': range.to,
  },
  bandOf(geo, range, zonesOf(props, range)),
  reach,
  scaleShown('knob', props) ? dialTicks(geo, range, props, !float, { major: [geo.r + 3, geo.r + 7], text: geo.r + 14, outside: true }) : null,
  dialMark(geo, range, props),
  metal ? [s('defs', {}, metal.node), s('circle', { class: 'fe-rotary-seat', cx: geo.cx, cy: geo.cy, r: 33, pathLength: 360 })] : null,
  s('circle', { class: 'fe-rotary-body', cx: geo.cx, cy: geo.cy, r: metal ? 31 : 35, style: metal ? { fill: metal.paint } : null }),
  pointer,
  digits);
  body.append(svg);
  const paint = () => {
    const part = partOf(range, value);
    pointer.setAttribute('transform', turned(geo, part));
    if (part > 0) reach.setAttribute('d', arcPath(geo.cx, geo.cy, geo.r, angleOf(0), angleOf(part)));
    else reach.removeAttribute('d');
    const text = shownText(type, value, props) + unitSuffix(props);
    if (digits) digits.textContent = text;
    svg.setAttribute('aria-valuenow', String(Number(value) || 0));
    svg.setAttribute('aria-valuetext', text);
  };
  const say = () => env.onInput?.({ value });
  // Pendant qu'on tourne, la valeur se lit ; elle est prise à chaque pas, sauf si on ne la veut qu'au relâchement.
  const turn = (wanted, typed = false) => {
    const next = stepped(range, wanted, fine, !float);
    if (next === value) return;
    value = next;
    paint();
    if (!typed && props.when === 'commit') return;
    late = null;
    say();
  };
  const drop = () => {
    if (!held) return;
    held = false;
    root.classList.remove('down');
    if (props.when === 'commit' && value !== before) say();
    else if (late) {
      value = late.value;
      paint();
    }
    late = null;
  };
  // Où est le pointeur autour du centre du bouton, dans les mesures du dessin : la part de l'échelle qu'il désigne, sa
  // distance au centre, et son angle (0 vers le haut).
  const pointed = (e) => {
    const r = svg.getBoundingClientRect();
    const k = Math.min(r.width / geo.w, r.height / geo.h) || 1;
    const x = r.left + r.width / 2 + (geo.cx - geo.w / 2) * k;
    const y = r.top + r.height / 2 + (geo.cy - geo.h / 2) * k;
    return { part: partAt(x, y, e.clientX, e.clientY), far: Math.hypot(e.clientX - x, e.clientY - y) / k, deg: Math.atan2(e.clientX - x, y - e.clientY) * 180 / Math.PI };
  };
  svg.addEventListener('pointerdown', (e) => {
    const p = pointed(e);
    // Trop près du centre, l'angle ne dit rien ; hors du cadran ou dans son ouverture, on ne le prend pas.
    if (e.button !== 0 || p.far < 5 || p.far > geo.r + 24 || Math.abs(p.deg) > 140) return;
    svg.setPointerCapture?.(e.pointerId);
    held = true;
    before = value;
    root.classList.add('down');
    turn(range.from + p.part * (range.to - range.from));
  });
  svg.addEventListener('pointermove', (e) => {
    if (!held) return;
    const p = pointed(e);
    // Par l'ouverture du bas, on ne saute pas d'un bout de l'échelle à l'autre.
    if (p.far < 5 || Math.abs(p.part - partOf(range, value)) > 0.5) return;
    turn(range.from + p.part * (range.to - range.from));
  });
  svg.addEventListener('pointerup', drop);
  svg.addEventListener('pointercancel', drop);
  svg.addEventListener('keydown', (e) => {
    const steps = { ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1, PageUp: 10, PageDown: -10 }[e.key];
    if (!steps && e.key !== 'Home' && e.key !== 'End') return;
    e.preventDefault();
    turn(e.key === 'Home' ? range.from : e.key === 'End' ? range.to : (Number(value) || 0) + steps * fine, true);
  });
  paint();
  return {
    set(v) {
      if (held) {
        late = { value: v };
        return;
      }
      value = v;
      paint();
    },
    get: () => value,
  };
}

// --- Énumération -----------------------------------------------------------------------------------------------------

function enumElement(spec, env, body) {
  const { type, control } = spec;
  const values = enumValues(type) || [];
  let value = values[0]?.id ?? null;
  if (!control) {
    const out = h('output', { class: 'fe-box' });
    body.append(out);
    return {
      set(v) {
        value = v;
        out.textContent = values.find((x) => x.id === v)?.name ?? '';
      },
      get: () => value,
    };
  }
  const select = h('select', { class: 'fe-box' }, ...values.map((v) => h('option', { value: v.id }, v.name)));
  select.addEventListener('change', () => {
    value = select.value;
    env.onInput?.({ value });
  });
  body.append(select);
  return {
    set(v) {
      value = v;
      select.value = v ?? '';
    },
    get: () => value,
  };
}

// --- Cluster : un groupe, un élément par champ -----------------------------------------------------------------------

function clusterElement(spec, env, body) {
  const { type, control, props: said } = spec;
  const fields = (env.fields(splitType(type).base) || []).filter((f) => onPanel(f.type));
  const props = designOf(said) === 'ink' ? {} : { design: said.design };   // ses champs sont de sa famille
  let value = clusterDefault(type, env.fields);
  const parts = new Map();
  for (const f of fields) {
    // Un champ d'un groupe tient sur une ligne : une image y reste dite par un texte.
    const part = createElement({ type: f.type, control, name: f.name, props, style: f.type === 'image' ? 'text' : undefined }, {
      fields: env.fields,
      compact: true,
      onInput: (message) => {
        if (!('value' in message)) return;
        value = { ...value, [f.id]: message.value };
        env.onInput?.({ value });
      },
    });
    parts.set(f.id, part);
    body.append(part.root);
  }
  if (!fields.length) body.append(h('div', { class: 'fe-note' }, 'Ce cluster n\'a pas de champ à montrer.'));
  return {
    set(v) {
      value = v && typeof v === 'object' && !Array.isArray(v) ? { ...clusterDefault(type, env.fields), ...v } : clusterDefault(type, env.fields);
      for (const f of fields) parts.get(f.id).set(value[f.id]);
    },
    get: () => value,
  };
}

// Une valeur sur une ligne, pour la liste d'un tableau : un cluster par le nom de ses champs, une énumération par le nom
// de sa valeur, comme le programme les écrit.
function lineText(type, x, fields, props = {}) {
  const { base, rank } = splitType(type);
  if (isDict(type)) return isEditable(type) ? valueText(type, plain(type, x ?? {}), '').replace(/\n/g, ' ; ') : 'dictionnaire';
  if (rank > 0) return '[' + (Array.isArray(x) ? x : []).map((y) => lineText(makeType(base, rank - 1), y, fields, props)).join(', ') + ']';
  if (isScalarCluster(type)) return '{' + (fields?.(base) || []).map((f) => `${f.name}: ${lineText(f.type, x?.[f.id], fields)}`).join(', ') + '}';
  if (isScalarEnum(type)) return (enumValues(type) || []).find((v) => v.id === x)?.name ?? '';
  if (type === 'bool') return x ? 'vrai' : 'faux';
  if (type === 'c64') return complexText(x);
  if (type === 'string') return typeof x === 'string' ? x : shownText(type, x);
  return shownText(type, x, props);
}

// --- Image ------------------------------------------------------------------------------------------------------------------

// Une image telle que le programme la donne (/picture, resources/panel_transport.h) : sa largeur, sa hauteur, puis quatre
// octets par pixel. Rend un ImageData, ou rien si elle est vide.
export function pictureOf(buffer) {
  if (!(buffer?.byteLength > 8)) return null;
  const head = new DataView(buffer);
  const [w, h] = [head.getUint32(0, true), head.getUint32(4, true)];
  return w > 0 && h > 0 && buffer.byteLength === 8 + 4 * w * h ? new ImageData(new Uint8ClampedArray(buffer, 8), w, h) : null;
}

// Une image du programme. Sa valeur ne dit que sa taille et son numéro ({ w, h, v }) : ses pixels, plus lourds que tout le
// reste, se demandent à part — env.picture(k), une promesse d'un ImageData, ou de rien —, k fois plus petite quand le cadre
// n'en montre pas tant. Une demande à la fois, et seulement si l'image se voit : celle qui a changé pendant qu'on lisait la
// précédente, celle d'un écran qu'on ne montre pas, est demandée ensuite. Qui n'a pas de pixels à donner — le canevas d'un
// éditeur — laisse voir la place de l'image.
function pictureElement(spec, env, body, root) {
  const { type, props } = spec;
  const fit = ['cover', 'stretch', 'real'].includes(props.fit) ? props.fit : 'whole';
  let value = null;
  let turn = 0;         // le rang de la dernière valeur reçue
  let shown = -1;       // … celui de l'image qu'on voit, et de combien elle est réduite
  let shownBy = 1;
  let asking = false;
  root.classList.add('fe-tall');
  const canvas = h('canvas', { class: 'fe-picture-image', hidden: true });
  const none = s('svg', { class: 'fe-picture-none', viewBox: '0 0 32 24', width: 32, height: 24, 'aria-hidden': 'true' },
    s('path', { d: 'M1.5 1.5h29v21h-29z' }), s('path', { d: 'M1.5 18.5l8-8 6 6 5-4 10 8' }), s('circle', { cx: 22, cy: 7.5, r: 2.5 }));
  const box = h('div', { class: `fe-picture fit-${fit}` + (props.sharp === true ? ' sharp' : ''), role: 'img' }, canvas, none);
  body.append(box);
  const show = (picture) => {
    canvas.hidden = !picture;
    none.style.display = picture ? 'none' : '';
    if (!picture) return;
    canvas.width = picture.width;
    canvas.height = picture.height;
    canvas.getContext('2d').putImageData(picture, 0, 0);
  };
  // De combien le programme peut réduire l'image sans que cela se voie : le cadre n'en montre que tant de pixels d'écran. Zéro :
  // elle ne se voit pas.
  const enough = () => {
    const r = canvas.hidden ? box.getBoundingClientRect() : canvas.getBoundingClientRect();
    if (!(r.width > 0 && r.height > 0)) return 0;
    if (fit === 'real') return 1;
    const by = [value.w / (r.width * devicePixelRatio), value.h / (r.height * devicePixelRatio)];
    return Math.max(1, Math.floor(fit === 'whole' ? Math.max(...by) : Math.min(...by)));
  };
  const ask = async () => {
    if (asking) return;
    asking = true;
    for (;;) {
      const seen = value?.w > 0;
      const by = seen ? enough() : 1;
      if (!by || (shown === turn && shownBy <= by)) break;
      const rank = turn;
      try {
        show(seen ? (await env.picture?.(by)) || null : null);
      } catch {
        // Le programme n'est plus là, ou ne la donne pas : la place vide. Ce qu'on voyait déjà de la même image reste.
        if (shown !== rank) show(null);
      }
      [shown, shownBy] = [rank, by];
    }
    asking = false;
  };
  // Dès que l'image a un cadre à l'écran, et à chaque fois qu'il change de taille.
  new ResizeObserver(ask).observe(box);
  return {
    set(v) {
      value = v;
      turn++;
      const text = shownText(type, v, props);
      box.setAttribute('aria-label', text);
      box.title = text;
      ask();
    },
    get: () => value,
  };
}

// --- Tableur : une valeur par case (table.js) ---------------------------------------------------------------------------

const tableElement = (spec, env, body, root) => createTable(spec, env, body, root, { lineText });

// --- Tout le reste : un texte, saisi comme dans les propriétés d'une variable -----------------------------------------

// Fait défiler un bloc jusqu'où dit top(). Caché — sur un autre écran, un autre onglet —, il ne défile pas : dès qu'il se montre,
// alors ; la dernière demande l'emporte.
const unseen = new WeakMap();
function scrollWhenSeen(box, top) {
  unseen.get(box)?.disconnect();
  unseen.delete(box);
  if (box.clientHeight) {
    box.scrollTop = top();
    return;
  }
  const watch = new ResizeObserver(() => { if (box.clientHeight) scrollWhenSeen(box, top); });
  unseen.set(box, watch);
  watch.observe(box);
}

// … un texte de plusieurs lignes, jusqu'à l'une d'elles, en haut de sa zone ; négative, ou au-delà : la dernière. Ses lignes ne
// se replient pas, et ont toutes la même hauteur.
function showLine(area, k) {
  scrollWhenSeen(area, () => {
    const count = (area.value ?? area.textContent).split('\n').length;
    return k < 0 || k >= count ? area.scrollHeight : k * parseFloat(getComputedStyle(area).lineHeight);
  });
}

function textElement(spec, env, body, root) {
  const { type, control, style, props } = spec;
  const { rank } = splitType(type);
  let value = defaultValue(type);
  const editable = control && isEditable(type);
  const tall = type === 'string' ? props.lines > 1 : isMultiline(type);
  root.classList.toggle('fe-tall', tall || style === 'list');

  if (!editable) {
    // Une liste : un tableau à une dimension, un élément par ligne, son rang devant.
    if (style === 'list' && rank === 1) {
      const list = h('div', { class: 'fe-list', tabindex: '0' });
      body.append(list);
      return {
        set(v) {
          value = v;
          const items = Array.isArray(v) ? v : [];
          const shown = items.slice(0, 500);
          const item = makeType(splitType(type).base, 0);
          list.replaceChildren(...shown.map((x, k) => h('div', { class: 'fe-row' }, h('span', { class: 'fe-index' }, String(k)),
            h('span', { class: 'fe-cell' }, lineText(item, x, env.fields, props)))));
          if (items.length > shown.length) list.append(h('div', { class: 'fe-note' }, `… ${items.length - shown.length} de plus`));
          if (!items.length) list.append(h('div', { class: 'fe-note' }, 'tableau vide'));
          list.title = `${items.length} élément${items.length > 1 ? 's' : ''}`;
        },
        get: () => value,
        line(k) {
          scrollWhenSeen(list, () => (list.children[k] ? list.children[k].offsetTop - list.children[0].offsetTop : list.scrollHeight));
        },
      };
    }
    const out = h(tall ? 'pre' : 'output', { class: 'fe-box' + (tall ? ' fe-area' : '') });
    if (control) out.title = valueHint(type) || 'Cette valeur ne se règle pas ici : le diagramme l\'écrit.';
    body.append(out);
    return {
      set(v) {
        value = v;
        const text = type === 'string' && typeof v === 'string' ? v : shownText(type, v, props);
        out.textContent = text.length > 20000 ? text.slice(0, 20000) + '…' : text;
      },
      get: () => value,
      line: tall ? (k) => showLine(out, k) : null,
    };
  }

  const input = tall ? h('textarea', { class: 'fe-box fe-area', spellcheck: 'false', rows: '3' })
    : h('input', { class: 'fe-box', type: 'text', spellcheck: 'false', autocomplete: 'off' });
  if (valueHint(type)) input.title = valueHint(type);
  const text = (v) => (type === 'string' ? (typeof v === 'string' ? v : '') : valueText(type, plain(type, v), props.base || ''));
  const read = () => parseValue(type, input.value);
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const typed = typedIn(input, () => text(value));
  const commit = () => {
    const got = read();
    input.classList.toggle('invalid', !got.ok);
    if (!got.ok) return;
    typed.taken();
    if (!same(got.value, value)) {
      value = got.value;
      env.onInput?.({ value });
    }
  };
  input.addEventListener('input', () => {
    const got = read();
    input.classList.toggle('invalid', !got.ok);
    if (props.when !== 'input' || !got.ok) return;
    typed.taken();
    if (!same(got.value, value)) {
      value = got.value;
      env.onInput?.({ value });
    }
  });
  input.addEventListener('change', commit);
  input.addEventListener('keydown', (e) => {
    // Entrée valide un champ d'une ligne ; dans un champ de plusieurs lignes, Ctrl+Entrée.
    if (e.key === 'Enter' && (!tall || e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      commit();
    } else if (e.key === 'Escape') {
      typed.taken();
      input.value = text(value);
      input.classList.remove('invalid');
      input.blur();
    }
  });
  body.append(input);
  // Une commande dont la valeur est un chemin — le diagramme en attend un, ou sa fiche le demande — : un petit dossier, à
  // droite du champ, le fait choisir sur le disque. D'un chemin plus long que le champ, c'est la fin qui se lit : le nom du
  // fichier.
  const wish = type === 'string' && env.browse ? wishOf(props, spec.path) : null;
  const browsed = !tall && !!wish;
  const showEnd = () => {
    if (browsed && document.activeElement !== input) input.scrollLeft = input.scrollWidth;
  };
  if (browsed) {
    const button = h('button', { class: 'fe-browse', type: 'button', title: WISH_TIPS[wish.kind], 'aria-label': 'Parcourir…' },
      s('svg', { viewBox: '0 0 16 16', width: 16, height: 16, 'aria-hidden': 'true' }, s('path', { d: 'M1.5 3.5h4.3l1.5 1.8h7.2v7.2h-13z' })));
    button.addEventListener('click', async () => {
      const picked = await env.browse(value, wish);
      if (typeof picked !== 'string' || picked === value) return;
      typed.taken();
      value = picked;
      input.value = picked;
      showEnd();
      env.onInput?.({ value });
    });
    input.addEventListener('blur', () => setTimeout(showEnd));   // le navigateur, ensuite, remet le champ à son début
    new ResizeObserver(showEnd).observe(input);                  // à sa création, dans une fenêtre fermée, sous un onglet, il n'a pas encore de place
    body.append(button);
  }
  return {
    set(v) {
      const news = !same(v, value);
      value = v;
      typed.told(news);
      showEnd();
    },
    get: () => value,
    line: tall ? (k) => showLine(input, k) : null,
  };
}
