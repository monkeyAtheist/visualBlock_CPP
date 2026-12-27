// viewpage.js — la page d'une vue web, écrite d'après son dessin (« Reprendre la page à la main », designer.js).
//
// Le texte d'un fichier HTML qui montre ce que montrait la vue dessinée, à l'identique : ses décors — un texte, un cadre,
// une image, un bloc de HTML — y sont écrits tels que la page du programme les dessinait (viewsheet.js, decorNode), et
// chaque élément lié à une variable y est une boîte à sa place, qui dit ce qu'elle montre (data-filaire) et que
// filaire/js/vue.js habille quand le programme sert la page. Une fois écrite, la page est à l'utilisateur.
//
// Ce module n'écrit que du texte : il ne connaît ni la page ni l'éditeur, et s'essaie sous Node (tests/editeur.test.mjs).

// Le module que la page charge pour garder les éléments de l'outil : c'est à son nom que le cœur reconnaît une telle page
// (kKitModule, src/view.cpp), et lui donne ce module, ses feuilles de style, et les types du projet dans vue.json.
export const KIT_MODULE = 'filaire/js/vue.js';

const esc = (text) => String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const attr = (text) => esc(text).replace(/"/g, '&quot;');
// Ce que dit un élément est du JSON, plein de guillemets : son attribut s'écrit entre apostrophes.
const quoted = (text) => '\'' + esc(text).replace(/'/g, '&#39;') + '\'';

const COLOR = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i;

// Le corps d'un décor, comme decorNode (viewsheet.js) le construit. html : celui d'un bloc de HTML, déjà prêt à écrire.
function decorHtml(decor, item, html) {
  if (decor === 'frame') return `<div class="fd fd-frame">${item.text ? `<span class="fd-title">${esc(item.text)}</span>` : ''}</div>`;
  if (decor === 'image') {
    if (!item.src) return '<div class="fd fd-image fd-empty">Image</div>';
    return `<img class="fd fd-image" src="${attr(item.src)}" alt="${attr(item.alt || '')}" draggable="false">`;
  }
  if (decor === 'html') return `<div class="fd fd-html">${html || ''}</div>`;
  const style = [];
  const size = Math.round(Number(item.size));
  if (size >= 6 && size <= 400) style.push(`font-size: ${size}px`);
  if (item.bold === false) style.push('font-weight: 400');
  if (['left', 'center', 'right'].includes(item.align)) style.push(`text-align: ${item.align}`);
  if (typeof item.color === 'string' && COLOR.test(item.color)) style.push(`color: ${item.color}`);
  return `<div class="fd fd-text"${style.length ? ` style="${style.join('; ')}"` : ''}>${esc(item.text || 'Texte')}</div>`;
}

// Ce qu'un élément du modèle garde pour lui : sa place est écrite dans la page, sa variable et son rôle sont dits à part.
const PLACE = new Set(['id', 'x', 'y', 'w', 'h', 'var', 'role', 'more']);

// Ce que dit la boîte d'un élément : sa forme, sa variable, ses réglages — un élément du modèle sans sa place.
// variable et more : ce par quoi la page nomme sa variable et celles qu'un graphe trace avec elle (leur nom, de
// préférence) ; role : pour un élément que rien ne lie, qui n'a que lui pour savoir s'il se règle.
export function saidOf(item, { variable = '', more = [], role = '' } = {}) {
  const said = { kind: item.kind };
  if (variable) said.var = variable;
  else if (role) said.role = role;
  for (const [key, value] of Object.entries(item)) {
    if (!PLACE.has(key) && key !== 'kind') said[key] = value;
  }
  if (more.length) said.more = more;
  return said;
}

// La boîte d'un élément, sur une ligne. e : { id, decor (la sorte d'un décor, sinon rien), item (l'élément du modèle),
// x, y, w, h (en pixels ; w et h à 0 : ceux de son contenu), loose (rien ne le lie), outside (tout entier hors de la
// fenêtre), said (ce que dit un élément lié), html (le HTML d'un bloc) }.
function boxHtml(e) {
  const classes = ['face-item', 'vue-item'];
  if (e.decor) classes.push('decor', 'decor-' + e.decor);
  if (e.loose) classes.push('loose');
  if (e.h > 0) classes.push('sized');
  const style = [`left: ${Number(e.x) || 0}px`, `top: ${Number(e.y) || 0}px`];
  if (e.w > 0) style.push(`width: ${e.w}px`);
  if (e.h > 0) style.push(`height: ${e.h}px`);
  // Hors de la fenêtre, un élément n'était ni montré ni atteint par la touche Tab : il reste dans la page, caché.
  const open = `<div id="${attr(e.id)}" class="${classes.join(' ')}" style="${style.join('; ')}"${e.outside ? ' hidden' : ''}`;
  if (e.decor) return `${open}>${decorHtml(e.decor, e.item, e.html)}</div>`;
  return `${open} data-filaire=${quoted(JSON.stringify(e.said))}></div>`;
}

// La page. entries : ses éléments, dans l'ordre du dessin — le dernier est dessus.
export function pageOf(entries) {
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
     (filaire.ecouter, filaire.ecrire). Une variable locale ou globale se montre si la vue la lie : « vars », dans
     vue.ihm.json, où celles du dessin sont déjà.

     La zone (#filaire-zone) prend la taille que la fiche de la vue donne à la fenêtre, et suit son réglage « Contenu de
     la fenêtre ». perso.css et perso.js, s'ils sont dans ce dossier, sont chargés une fois les éléments dessinés, comme
     pour une vue dessinée ; si cette page les charge elle-même, ils ne le sont pas une seconde fois.

     Le titre est vide : la fenêtre prend celui que donne la fiche de la vue, ou le nom du projet. -->
<title></title>
<!-- Ce qui est sous « filaire/ », et filaire.js, vient du programme, pas de ce dossier. -->
<link rel="stylesheet" href="filaire/style.css">
<link rel="stylesheet" href="filaire/vue.css">
</head>
<body class="filaire-vue">
<div id="filaire-zone">
<div class="face-sheet" id="filaire-feuille">
${entries.map((e) => '  ' + boxHtml(e)).join('\n')}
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
