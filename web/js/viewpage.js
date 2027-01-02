// viewpage.js — la page d'une vue web, écrite d'après son dessin (« Reprendre la page à la main », designer.js).
//
// Le texte d'un fichier HTML qui montre ce que montrait la vue dessinée, à l'identique : ses décors — un texte, un cadre,
// une image, un bloc de HTML, une barre et un bouton d'écran — y sont écrits tels que la page du programme les dessinait
// (viewsheet.js, decorNode), et chaque élément lié à une variable y est une boîte à sa place, qui dit ce qu'elle montre
// (data-filaire) et que filaire/js/vue.js habille quand le programme sert la page. Dans une vue à plusieurs écrans,
// chaque boîte dit le sien (data-screen), et ce qui mène d'un écran à l'autre dit où (data-goto) : c'est encore
// filaire/js/vue.js qui les montre, les cache et en change. Un panneau, des onglets sont une boîte qui dit ce qu'elle
// est (data-filaire), et les boîtes de ce qu'ils contiennent sont écrites dans la leur : le module dessine le panneau
// ou les onglets autour d'elles, et range chacune dans son contenu — dans des onglets, celui qu'elle dit (data-tab).
// Une barre de menus est aussi une boîte qui dit ce qu'elle est : le module la dessine et la fait vivre. Une fenêtre de plus
// de même, avec ce qu'elle contient ; elle dit aussi sa place et sa taille, que la page ne lui donne pas.
// Une fois écrite, la page est à l'utilisateur.
//
// Ce module n'écrit que du texte : il ne connaît ni la page ni l'éditeur, et s'essaie sous Node (tests/editeur.test.mjs).
// Il ne prend à scale.js, qui ne connaît rien non plus, que la couleur d'un texte et ce que posent l'état et l'apparence
// d'un décor ; à decor.js, de combien il est tourné.

import { colorOf, designClasses, designOf, lookOf } from './scale.js';
import { angleOf } from './decor.js';

// Le module que la page charge pour garder les éléments de l'outil : c'est à son nom que le cœur reconnaît une telle page
// (kKitModule, src/view.cpp), et lui donne ce module, ses feuilles de style, et les types du projet dans vue.json.
export const KIT_MODULE = 'filaire/js/vue.js';

const esc = (text) => String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const attr = (text) => esc(text).replace(/"/g, '&quot;');
// Ce que dit un élément est du JSON, plein de guillemets : son attribut s'écrit entre apostrophes.
const quoted = (text) => '\'' + esc(text).replace(/'/g, '&#39;') + '\'';

// Ce qu'un bouton d'écran porte quand il ne le dit pas, comme gotoText (viewsheet.js) : le titre de l'écran, ou de la fenêtre,
// où il mène.
function gotoText(item, screens, popups) {
  if (item.text) return String(item.text);
  if (item.to === '+1') return 'Suivant';
  if (item.to === '-1') return 'Précédent';
  if (item.to === '!close') return 'Fermer';
  if (typeof item.to === 'string' && item.to.startsWith('#')) return popups.find((x) => x.id === item.to.slice(1))?.text || item.to.slice(1) || 'Fenêtre';
  const target = screens.find((x) => x.id === item.to);
  return target ? target.title || target.id : 'Écran';
}

// Le corps d'un décor, comme decorNode (viewsheet.js) le construit. html : celui d'un bloc de HTML, déjà prêt à écrire ;
// screens : les écrans de la vue, [{ id, title }] ; popups : ses fenêtres, leurs éléments du modèle. Grisé ou invisible, il
// est inerte (« inert »), comme applyLook (elements.js) le rend sur une vue dessinée : ni la souris ni le clavier ne
// l'atteignent.
function decorHtml(decor, item, html, screens, popups) {
  const off = lookOf(item).off ? ' inert' : '';
  const family = designClasses(designOf(item)).map((x) => ' ' + x).join('');
  if (decor === 'frame') return `<div class="fd fd-frame"${off}>${item.text ? `<span class="fd-title">${esc(item.text)}</span>` : ''}</div>`;
  if (decor === 'goto') return `<button type="button" class="fd fd-goto${family}" data-goto="${attr(typeof item.to === 'string' ? item.to : '')}"${off}>${esc(gotoText(item, screens, popups))}</button>`;
  if (decor === 'nav') {
    const tabs = screens.map((x) => `<button type="button" class="fd-nav-tab" data-goto="${attr(x.id)}">${esc(x.title || x.id)}</button>`).join('');
    return `<div class="fd fd-nav${item.dir === 'v' ? ' vertical' : ''}${family}" role="navigation" aria-label="Écrans"${off}>${tabs || '<span class="fd-nav-none">Barre d\'écrans</span>'}</div>`;
  }
  if (decor === 'image') {
    if (!item.src) return `<div class="fd fd-image fd-empty"${off}>Image</div>`;
    return `<img class="fd fd-image" src="${attr(item.src)}" alt="${attr(item.alt || '')}" draggable="false"${off}>`;
  }
  if (decor === 'html') return `<div class="fd fd-html"${off}>${html || ''}</div>`;
  const style = [];
  const size = Math.round(Number(item.size));
  if (size >= 6 && size <= 400) style.push(`font-size: ${size}px`);
  if (item.bold === false) style.push('font-weight: 400');
  if (['left', 'center', 'right'].includes(item.align)) style.push(`text-align: ${item.align}`);
  // Sa couleur : un des noms que chaque thème teint à sa façon, ou un code écrit — comme sur le canevas (decorNode).
  if (colorOf(item.color)) style.push(`color: ${colorOf(item.color)}`);
  return `<div class="fd fd-text"${style.length ? ` style="${style.join('; ')}"` : ''}${off}>${esc(item.text || 'Texte')}</div>`;
}

// Ce qu'un élément du modèle garde pour lui : sa place, son écran, ce qui le contient et son onglet sont écrits dans la
// page, sa variable et son rôle sont dits à part. Et ce qui en fait un élément à soi, ou l'une de ses pièces (ownmodel.js),
// qui ne sert qu'à l'éditeur ; et ses réglages qui suivent une valeur (« rules »), que seule la page du programme applique.
const PLACE = new Set(['id', 'screen', 'in', 'page', 'x', 'y', 'w', 'h', 'var', 'role', 'more', 'rules', 'piece', 'from', 'links', 'images']);
// Une fenêtre, elle, dit sa taille et la place où elle s'ouvre, « at » (sans elle, au milieu) ; « x » et « y » étaient sa place
// sur la planche de l'éditeur.
const seatOf = ({ w, h, at }) => ({ ...(Array.isArray(at) && at.length === 2 ? { x: at[0], y: at[1] } : {}), ...(w > 0 ? { w } : {}), ...(h > 0 ? { h } : {}) });

// Ce que dit la boîte d'un élément : sa forme, sa variable, ses réglages — un élément du modèle sans sa place.
// variable et more : ce par quoi la page nomme sa variable et celles qu'un graphe trace avec elle (leur nom, de
// préférence) ; role : pour un élément que rien ne lie, qui n'a que lui pour savoir s'il se règle.
export function saidOf(item, { variable = '', more = [], role = '' } = {}) {
  const said = { kind: item.kind };
  if (variable) said.var = variable;
  else if (role) said.role = role;
  const popup = item.kind === 'popup';
  for (const [key, value] of Object.entries(item)) {
    if (!PLACE.has(key) && key !== 'kind' && !(popup && key === 'at')) said[key] = value;
  }
  if (popup) Object.assign(said, seatOf(item));
  if (more.length) said.more = more;
  return said;
}

// La boîte d'un élément, sur une ligne. e : { id, decor (la sorte d'un décor, sinon rien), item (l'élément du modèle),
// x, y, w, h (en pixels ; w et h à 0 : ceux de son contenu), loose (rien ne le lie), outside (tout entier hors de la
// fenêtre), over (un cadre devant une forme : paintOrder, viewsheet.js), said (ce que dit un élément lié — ou un panneau, des
// onglets), html (le HTML d'un bloc), screen (son écran ; rien : il est sur tous), page (dans des onglets : le sien), inside
// (ce qu'un panneau, des onglets ou une fenêtre contiennent : ces boîtes-là sont écrites dans la sienne, une par ligne) }.
// screens : les écrans de la vue ; popups : ses fenêtres ; pad : le retrait de la ligne. Une fenêtre n'a pas de place dans la
// page : elle s'affiche devant, une fois ouverte.
function boxHtml(e, screens, popups, pad = '  ') {
  const inside = e.inside?.length ? `\n${e.inside.map((x) => boxHtml(x, screens, popups, pad + '  ')).join('\n')}\n${pad}` : '';
  if (e.decor === 'popup') return `${pad}<div id="${attr(e.id)}" hidden data-filaire=${quoted(JSON.stringify(e.said))}>${inside}</div>`;
  const classes = ['face-item', 'vue-item'];
  if (e.decor) classes.push('decor', 'decor-' + e.decor);
  if (e.loose) classes.push('loose');
  if (e.h > 0) classes.push('sized');
  const style = [`left: ${Number(e.x) || 0}px`, `top: ${Number(e.y) || 0}px`];
  if (e.w > 0) style.push(`width: ${e.w}px`);
  if (e.h > 0) style.push(`height: ${e.h}px`);
  if (e.over) style.push('z-index: 1');
  const angle = angleOf({ decor: e.decor, props: e.item });
  if (angle) style.push(...(e.w > 0 ? [] : ['width: max-content']), `transform: rotate(${angle}deg)`);   // comme turnTo (decor.js)
  // L'état et l'apparence réglés d'un décor, écrits comme applyLook (elements.js) les pose sur une vue dessinée : une
  // classe par réglage (« fl-… »), sa valeur dans une variable (« --fl-… »), que la feuille de style de l'outil lit. La
  // boîte d'un élément lié les dit dans data-filaire : le module les pose en le dessinant — celle d'un panneau ou d'onglets
  // de même.
  if (e.decor && !e.said) {
    const look = lookOf(e.item);
    classes.push(...look.classes);
    for (const [name, value] of Object.entries(look.vars)) style.push(`${name}: ${value}`);
  }
  // Hors de la fenêtre, un élément n'était ni montré ni atteint par la touche Tab : il reste dans la page, caché.
  const open = `${pad}<div id="${attr(e.id)}" class="${classes.join(' ')}" style="${attr(style.join('; '))}"${e.screen ? ` data-screen="${attr(e.screen)}"` : ''}`
    + `${e.page ? ` data-tab="${attr(e.page)}"` : ''}${e.outside ? ' hidden' : ''}`;
  if (e.decor && !e.said) return `${open}>${decorHtml(e.decor, e.item, e.html, screens, popups)}</div>`;
  // Un panneau, des onglets : les boîtes de ce qu'ils contiennent, dans la leur.
  return `${open} data-filaire=${quoted(JSON.stringify(e.said))}>${inside}</div>`;
}

// Ce que l'en-tête de la page dit des panneaux et des onglets, quand la vue en a.
const HOLDERS_NOTE = `
     Un panneau, des onglets sont une boîte qui dit ce qu'elle est (« kind » : « panel », « tabs »), et les boîtes de ce
     qu'ils contiennent sont écrites dans la leur : ${KIT_MODULE} dessine le panneau ou les onglets autour
     d'elles. Leur place se compte du coin de l'intérieur. Dans des onglets, une boîte dit le sien (data-tab : un des
     noms de « pages ») ; sans lui, elle est sur le premier. « var », sur des onglets, nomme la variable qui dit l'onglet
     montré ; l'événement « filaire-tab », sur leur boîte, dit chaque changement.
`;
const holding = (entries) => entries.some((e) => e.decor === 'panel' || e.decor === 'tabs' || (e.inside && holding(e.inside)));

// Ce que l'en-tête de la page dit des barres de menus, quand la vue en a.
const MENUS_NOTE = `
     Une barre de menus est une boîte qui dit ce qu'elle est (« kind » : « menu ») : ses menus (« menus »), leurs
     articles (« items »), le bord vers lequel elle est tournée (« dock »). ${KIT_MODULE} la dessine et déroule ses
     menus. « var » y nomme la variable de texte qui reçoit le nom de l'article choisi ; l'événement « filaire-menu »,
     sur sa boîte, dit chaque choix (detail : { menu, item }).
`;
const menued = (entries) => entries.some((e) => e.decor === 'menu' || (e.inside && menued(e.inside)));

// Ce que l'en-tête de la page dit de ses autres fenêtres, quand la vue en a.
const POPUPS_NOTE = `
     Une autre fenêtre est une boîte qui dit ce qu'elle est (« kind » : « popup »), et les boîtes de ce qu'elle contient
     sont écrites dans la sienne. ${KIT_MODULE} la montre quand on l'ouvre, devant celle dont elle dépend
     (« parent »), à la place (« x », « y ») et à la taille (« w », « h ») qu'elle dit. Une balise l'ouvre d'un clic
     (data-goto : « # » et son nom) ; « !close » ferme celle où est la balise. Depuis un script : filaire.open(name),
     filaire.close(name) ; l'événement « filaire-window », sur le document, dit chaque changement. Dans une page écrite à
     la main, elles s'affichent toutes dans la fenêtre du programme, et le diagramme n'en sait rien.
`;
const popupsOf = (entries) => entries.flatMap((e) => [...(e.decor === 'popup' ? [e.item] : []), ...popupsOf(e.inside || [])]);

// Ce que l'en-tête de la page dit des écrans, quand la vue en a.
const SCREENS_NOTE = `
     Cette vue a plusieurs écrans (« screens », dans vue.ihm.json) : la fenêtre en montre un à la fois, le premier au
     départ. Une balise qui dit son écran (data-screen) n'est montrée que sur lui ; les autres se voient sur tous. Ce qui
     dit où il mène (data-goto : le nom d'un écran, « +1 » le suivant, « -1 » le précédent) y mène d'un clic. La balise
     html dit l'écran montré (data-shown-screen), pour la feuille de style ; filaire.showScreen(name) en change depuis un
     script, et l'événement « filaire-screen », sur le document, dit chaque changement.
`;

// La page. entries : ses éléments, dans l'ordre du dessin — le dernier est dessus —, ceux qu'un panneau ou des onglets
// contiennent rangés sous eux (inside) ; screens : les écrans de la vue, [{ id, title }], si elle en a plusieurs.
export function pageOf(entries, screens = []) {
  const popups = popupsOf(entries);
  return `<!DOCTYPE html>
<html lang="fr" translate="no">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="google" content="notranslate">
<!-- La page de la vue, écrite par Filaire d'après son dessin (« Reprendre la page à la main »). Elle est à vous : Filaire
     ne la récrit plus. Le dessin est gardé dans vue.ihm.json ; « Dessinée ici », dans la fiche de la vue, y revient.

     Un texte, un cadre, une image, un bloc de HTML sont écrits tels quels. Un élément lié à une variable est une boîte,
     à sa place, qui dit ce qu'elle montre dans son attribut data-filaire, en JSON : sa forme (« kind »), sa variable
     (« var », par son nom) et ses réglages, ceux de sa fiche dans l'éditeur. ${KIT_MODULE}, que le programme
     fournit, y dessine l'élément et le fait vivre. Une boîte se déplace, change de taille, se range ailleurs dans la
     page ; on en ajoute de la même façon ; on en remplace une par son propre HTML, que l'on fait vivre par filaire.js
     (filaire.listen, filaire.set). Une variable locale ou globale se montre si la vue la lie : « vars », dans
     vue.ihm.json, où celles du dessin sont déjà.

     La zone (#filaire-zone) prend la taille que la fiche de la vue donne à la fenêtre, et suit son réglage « Contenu de
     la fenêtre ». perso.css et perso.js, s'ils sont dans ce dossier, sont chargés une fois les éléments dessinés, comme
     pour une vue dessinée ; si cette page les charge elle-même, ils ne le sont pas une seconde fois.
${screens.length ? SCREENS_NOTE : ''}${holding(entries) ? HOLDERS_NOTE : ''}${menued(entries) ? MENUS_NOTE : ''}${popups.length ? POPUPS_NOTE : ''}
     Le titre est vide : la fenêtre prend celui que donne la fiche de la vue, ou le nom du projet. -->
<title></title>
<!-- Ce qui est sous « filaire/ », et filaire.js, vient du programme, pas de ce dossier. -->
<link rel="stylesheet" href="filaire/style.css">
<link rel="stylesheet" href="filaire/vue.css">
</head>
<body class="filaire-vue">
<div id="filaire-zone">
<div class="face-sheet" id="filaire-feuille">
${entries.map((e) => boxHtml(e, screens, popups)).join('\n')}
</div>
</div>
<!-- « data-dessin » : filaire.js attend, pour se présenter au programme, que ${KIT_MODULE} ait dessiné les éléments.
     Si vous retirez ce module, retirez aussi « data-dessin » : le programme attendrait la page en vain. -->
<script src="filaire.js" data-dessin></script>
<script type="module" src="${KIT_MODULE}"></script>
</body>
</html>
`;
}
