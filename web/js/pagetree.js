// pagetree.js — un arbre à part (shadow DOM), fait comme la page que le programme sert (vue.html) : <html>, <body
// class="filaire-vue">, #filaire-zone, #filaire-feuille.
//
// L'éditeur y dessine les éléments d'une IHM tels que sa fenêtre les montrera : le canevas d'une vue (designer.js), l'élément à soi
// qu'on essaie (trial.js), les vignettes de « Mes éléments » (ownelements.js). L'arbre a les feuilles de style de cette page —
// style.css et vue.css, recopiées de celles que l'éditeur a chargées —, et rien de l'éditeur n'y descend ; son thème est à lui.

import { h } from './util.js';

export const TREE_ROOT = '.filaire-racine';   // la racine de l'arbre : ce que « :root » désigne dans la page du programme
let pageSheets = null;                 // style.css et vue.css, pour l'arbre

// « :root » ne désigne que la racine du document : dans une feuille de l'arbre, c'est la sienne.
function rerooted(sheet) {
  const walk = (rules) => {
    for (const rule of rules) {
      if (typeof rule.selectorText === 'string' && rule.selectorText.includes(':root')) rule.selectorText = rule.selectorText.replaceAll(':root', TREE_ROOT);
      if (rule.cssRules?.length) walk(rule.cssRules);
    }
  };
  walk(sheet.cssRules);
  return sheet;
}

// Les feuilles de la page du programme, d'après celles de l'éditeur : ce sont les mêmes fichiers.
function sheetsOfPage() {
  pageSheets ||= ['style.css', 'vue.css'].map((name) => {
    const from = [...document.styleSheets].find((x) => x.href && new URL(x.href).pathname.endsWith('/' + name));
    const sheet = new CSSStyleSheet();
    sheet.replaceSync(from ? [...from.cssRules].map((rule) => rule.cssText).join('\n') : '');
    return rerooted(sheet);
  });
  return pageSheets;
}

// L'arbre où se dessine cette feuille d'éléments. look : la classe de son hôte ; « vd-still » : ce n'est qu'une image, où rien ne va se
// chercher de la page. Rend { host, ce qui va dans la page de l'éditeur ; top, sa racine, qui porte son thème (data-theme) ; own, une
// feuille de style de plus, vide, qui passe après les deux autres }.
export function pageTree(sheet, look = 'vd-page') {
  const top = h('html', { class: TREE_ROOT.slice(1), lang: 'fr', translate: 'no' }, h('body', { class: 'filaire-vue' }, h('div', { id: 'filaire-zone' }, sheet)));
  const host = h('div', { class: look });
  const tree = host.attachShadow({ mode: look === 'vd-still' ? 'closed' : 'open' });
  const own = new CSSStyleSheet();
  tree.adoptedStyleSheets = [...sheetsOfPage(), own];
  tree.append(top);
  return { host, top, own };
}
