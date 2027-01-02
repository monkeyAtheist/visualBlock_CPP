// vue.js — la page d'un programme dont la vue web est dessinée, ou garde les éléments de l'outil.
//
// Le programme sert cette page lui-même (vue.html), avec filaire.js et les modules qui dessinent les éléments d'une
// face-avant. Elle lit le modèle de la vue dans vue.json — ses éléments, les variables liées, les types du projet —, le
// dessine comme le fait l'éditeur (viewsheet.js), et le fait vivre par filaire.js : une variable qui change met à jour
// les éléments qui la montrent, une commande réglée part au programme. Tout le reste est le travail de filaire.js, comme
// pour une page écrite à la main : se présenter au programme, lui dire qu'on s'en va, montrer ses boîtes de dialogue,
// son erreur, sa fin.
//
// Une page écrite à la main peut charger ce module elle aussi (« Reprendre la page à la main » l'écrit ainsi) : la vue
// n'est alors pas dessinée d'après son modèle, c'est la page qui dit où est chaque élément. Une boîte qui porte
// data-filaire — ce que dit un élément du modèle : sa forme, sa variable, ses réglages — reçoit le corps de son
// élément, et vit comme dans une vue dessinée :
//
//     <div id="consigne" data-filaire='{"kind":"slider","var":"consigne","min":0,"max":10}'></div>
//
// La feuille de style et le script de l'utilisateur (perso.css, perso.js), s'ils sont dans le dossier de la vue, sont
// chargés une fois la vue dessinée : chaque élément porte alors son nom (« #e3 »), et « filaire » est là. Une page qui
// les charge elle-même les garde pour elle : ils ne sont pas chargés deux fois.
//
// Une vue peut avoir plusieurs écrans : la fenêtre en montre un à la fois (« Les écrans », plus bas). Elle peut avoir des
// onglets, posés comme un élément, qui montrent un de leurs contenus à la fois (« Les onglets »), et des barres de
// menus, dont chaque article choisi se dit au diagramme (« Les barres de menus »). Elle peut avoir d'autres fenêtres que la
// sienne, qui s'ouvrent et se ferment (windows.js) : une vraie fenêtre a cette même page, qui ne dessine qu'elle.

import { setNamedTypes, splitType, isIntBase, isFloatBase } from './types.js';
import { newTrail, startTrail, feedTrail, wipeTrail } from './plot.js';
import { toWire, fromWire, initialOf, historyOf, rectOf, keepKeyboard, propName, propValue, withProps, sameWritten, settle, wiped, obey } from './sheet.js';
import {
  viewItems, drawView, dressView, redressView, moreOf, screenTo, variableOf, pagesOf, pageNodes, shownPage, showPage, wireMenu,
  holdersOf, isPopup, movesPopup, parentsOf, rootOf, windowsOf, popupTitle, ON_SCREEN, LEADS, screenSaid, leadSaid,
} from './viewsheet.js';
import { listenGestures } from './gestures.js';
import { choosePath, programDisk } from './files.js';
import { programFrames } from './webframe.js';
import { angleOf, boundsOf } from './decor.js';
import { rulesOf, ruledProps } from './rules.js';
import { startWindows, goWindow, standWindow } from './windows.js';

// Ce que filaire.js réserve à cette page : les valeurs telles qu'elles voyagent, les écritures tracées par lots.
const gate = window.filaire?.[Symbol.for('filaire.dessin')];
const zone = document.getElementById('filaire-zone');
const sheet = document.getElementById('filaire-feuille');

// Un changement se dit au script de la vue par un événement — sur la boîte de l'élément, d'où il remonte jusqu'au document, ou
// sur le document — ; et une seconde fois sous son nom d'avant, en français : [nom, detail] pour chacun.
function announce(node, ...events) {
  for (const [name, detail] of events) node.dispatchEvent(new CustomEvent(name, { bubbles: node !== document, detail }));
}
const announceScreen = (id) => announce(document, ['filaire-screen', { screen: id }], ['filaire-ecran', { ecran: id }]);

// ------------------------------------------------------------------------------------------------------------------
// La zone : ce que la fenêtre montre
// ------------------------------------------------------------------------------------------------------------------

// À sa taille : centrée quand la fenêtre est plus grande qu'elle (la feuille de style s'en charge), et la fenêtre défile
// quand elle est plus petite. À l'échelle : agrandie ou réduite pour tenir dans la fenêtre, ses proportions gardées, et
// centrée ; les graphes se redessinent alors à cette échelle, pour rester nets.
let size = null;      // { w, h } : la zone, en pixels du modèle
let scaled = false;

function placeZone() {
  if (!size || !scaled || !(window.innerWidth > 0 && window.innerHeight > 0)) return;
  const k = Math.max(0.05, Math.min(window.innerWidth / size.w, window.innerHeight / size.h, 40));
  const dx = Math.max(0, (window.innerWidth - size.w * k) / 2);
  const dy = Math.max(0, (window.innerHeight - size.h * k) / 2);
  zone.style.transform = `translate(${dx}px, ${dy}px) scale(${k})`;
  zone.dataset.scale = String(Number(k.toFixed(4)));
  for (const g of zone.querySelectorAll('.fg')) g.dispatchEvent(new Event('fl-redraw'));
}

function showZone(vue) {
  scaled = vue.fit === 'scale';
  document.body.classList.toggle('fit', scaled);
  document.documentElement.classList.toggle('filaire-fit', scaled);
  sizeZone(vue.w > 0 ? vue.w : window.innerWidth, vue.h > 0 ? vue.h : window.innerHeight);
  window.addEventListener('resize', placeZone);
}
function sizeZone(w, h) {
  size = { w, h };
  zone.style.width = w + 'px';
  zone.style.height = h + 'px';
  placeZone();
}

// Un élément est-il, au moins en partie, dans la zone ? Celui d'un écran qu'on ne voit pas se mesure comme s'il se voyait.
function inZone({ box, it }) {
  const veiled = box.hidden;
  box.hidden = false;
  const r = boundsOf(rectOf(box), angleOf(it));
  box.hidden = veiled;
  return r.x < size.w && r.y < size.h && r.x + r.w > 0 && r.y + r.h > 0;
}

// ------------------------------------------------------------------------------------------------------------------
// Ce que l'utilisateur ajoute à la vue
// ------------------------------------------------------------------------------------------------------------------

// Charge un fichier de la vue dans la page, et attend qu'il soit lu ; un fichier qui ne se charge pas n'arrête rien.
function load(node, parent, name) {
  return new Promise((done) => {
    node.addEventListener('load', done, { once: true });
    node.addEventListener('error', () => {
      console.warn(`filaire : ${name} ne se charge pas`);
      done();
    }, { once: true });
    parent.append(node);
  });
}

// La page charge-t-elle déjà ce fichier de son dossier, par une balise à elle ?
const linked = (name) => [...document.querySelectorAll('link[rel~="stylesheet"][href], script[src]')].some((node) => {
  try {
    const url = new URL(node.getAttribute(node.localName === 'link' ? 'href' : 'src'), document.baseURI);
    return url.origin === location.origin && url.pathname === new URL(name, document.baseURI).pathname;
  } catch {
    return false;
  }
});

async function loadOwn(own) {
  const files = (Array.isArray(own) ? own : []).filter((name) => !linked(name));
  if (files.includes('perso.css')) {
    await load(Object.assign(document.createElement('link'), { rel: 'stylesheet', href: 'perso.css' }), document.head, 'perso.css');
    // Elle a pu changer les couleurs de la vue (ses variables « --… ») : ce qui les a lues une fois, un graphe, les relit.
    document.dispatchEvent(new Event('filaire-theme'));
  }
  if (files.includes('perso.js')) await load(Object.assign(document.createElement('script'), { src: 'perso.js' }), document.body, 'perso.js');
}

// ------------------------------------------------------------------------------------------------------------------
// Ce qui s'en va : un écran, le contenu d'un onglet
// ------------------------------------------------------------------------------------------------------------------

// Un écran qui s'en va, un onglet qu'on quitte : un bouton qu'on y tenait est relâché, et ce qui y avait le clavier le
// perd — c'est keepKeyboard (sheet.js), que la fenêtre d'une face-avant a aussi pour ses onglets.

// Ce que dit une variable liée à l'écran montré, ou à l'onglet montré : un nombre, le rang dans la liste à partir de 0,
// ou un texte, le nom. ids : les noms, dans l'ordre. Rend { wireOf(nom) : ce qu'elle vaut pour lui, telle qu'elle
// voyage ; idOf(ce qu'elle vaut) : le nom désigné, ou rien }.
function sayer(ids, textual) {
  return {
    wireOf: (id) => (textual ? id : ids.indexOf(id)),
    idOf: (wire) => {
      if (textual) return typeof wire === 'string' && ids.includes(wire) ? wire : '';
      const n = typeof wire === 'string' && wire.trim() !== '' ? Number(wire) : wire;
      return typeof n === 'number' && Number.isInteger(n) ? ids[n] || '' : '';
    },
  };
}

// ------------------------------------------------------------------------------------------------------------------
// Les écrans
// ------------------------------------------------------------------------------------------------------------------

// Une vue peut avoir plusieurs écrans (vue.json, « screens ») : la fenêtre en montre un à la fois, le premier au départ.
// Ce qui dit son écran (data-screen : la boîte d'un élément ; dans une page écrite à la main, n'importe quelle balise)
// n'est montré que sur lui ; le reste se voit sur tous. Rien n'est retiré de la page : un élément caché garde sa valeur
// et continue de la recevoir — un graphe déroulant garde ses points —, et se retrouve tel quel quand son écran revient.
// Ce que la page cache d'elle-même en arrivant (l'attribut hidden, sur une balise qui dit son écran) reste caché.
//
// On change d'écran par ce qui dit où il mène (data-goto : un onglet d'une barre d'écrans, un bouton d'écran, ou une
// balise d'un bloc de HTML) — le nom d'un écran, « +1 » le suivant, « -1 » le précédent —, par filaire.showScreen(nom), ou
// par la variable que la vue lie à l'écran montré (vue.json, « screen ») : un nombre, le rang de l'écran à partir de 0,
// ou un texte, son nom. Une commande : la fenêtre la règle à chaque changement, et suit ce que le diagramme y écrit. Un
// indicateur : seul le diagramme change l'écran, et ce qui y mène ne se clique pas tant qu'il tourne. Une valeur qui ne
// désigne aucun écran — un rang hors de la liste, un nom inconnu — laisse la fenêtre sur l'écran qu'elle montre.
//
// Un écran qui s'en va rend ce qu'il tenait, et le clavier (keepKeyboard).
//
// ended() : le diagramme a-t-il fini ? leave() : de quoi quitter ce qui va être caché (keepKeyboard) ; changed({ current, free }) :
// l'écran montré vient de changer, ou la façon d'en changer. Rend de quoi dire aux écrans que le diagramme a fini (release), et
// d'en changer (go), ou rien si la vue n'en a pas.
const screensOf = (vue) => (Array.isArray(vue.screens) ? vue.screens : []).filter((x) => x && typeof x.id === 'string' && x.id);

// Montre ce qui est sur l'écran current, cache le reste (leave : de quoi quitter ce qu'on cache ; but : ce que la page cache
// d'elle-même), et marque ce qui mène à un écran : ce qui mène à celui-là, et ce qui ne mène nulle part, ou que le diagramme
// tient. Ce qui ouvre ou ferme une fenêtre n'en est pas.
function paintScreen(screens, { current, free }, leave, but = new WeakSet()) {
  for (const node of document.querySelectorAll(ON_SCREEN)) {
    if (but.has(node)) continue;
    const on = screenSaid(node) === current;
    if (node.hidden !== on) continue;   // déjà comme il faut
    if (!on) leave(node);
    node.hidden = !on;
    // Un graphe ne s'est pas dessiné tant qu'il était caché : il reprend ses pixels.
    if (on) for (const g of node.querySelectorAll('.fg')) g.dispatchEvent(new Event('fl-redraw'));
  }
  // Pour la feuille de style de la vue, l'écran montré ; et sous son nom d'avant.
  document.documentElement.dataset.shownScreen = current;
  document.documentElement.dataset.ecranMontre = current;
  for (const node of document.querySelectorAll(LEADS)) {
    const to = leadSaid(node);
    if (movesPopup(to)) continue;
    const target = screenTo(screens, current, to);
    const here = target === current;
    node.classList.toggle('on', here);
    if (here) node.setAttribute('aria-current', 'page');
    else node.removeAttribute('aria-current');
    if ('disabled' in node) node.disabled = !target || (!free && !here);
  }
}

// La balise cliquée qui mène quelque part, si elle est à portée.
function linkOf(e) {
  const node = e.target instanceof Element ? e.target.closest(LEADS) : null;
  return node && !node.disabled ? node : null;
}

function startScreens(vue, variables, ended, leave, changed) {
  const screens = screensOf(vue);
  if (!screens.length) return null;
  const bound = variables.find((v) => v.id === vue.screen) || null;
  const textual = bound?.type === 'string';
  const control = bound?.role === 'control';
  const names = screens.map((x) => x.id).join(', ');
  let current = screens[0].id;
  let free = !bound || control;   // la fenêtre change d'écran d'elle-même ; faux : seul le diagramme le fait
  let told = false;               // la variable a dit une première fois ce qu'elle vaut

  const rankOf = (id) => screens.findIndex((x) => x.id === id);
  // Ce que la variable vaut pour cet écran, telle qu'elle voyage ; et l'écran que désigne ce qu'elle vaut, ou rien.
  const { wireOf, idOf } = sayer(screens.map((x) => x.id), textual);

  // Ce que la page cache d'elle-même, telle qu'elle est écrite (une boîte posée hors de la fenêtre, dans une page reprise
  // à la main), le reste sur tous les écrans.
  const kept = new WeakSet([...document.querySelectorAll(ON_SCREEN)].filter((node) => node.hidden));
  // Montre ce qui est sur l'écran courant, cache le reste, et marque ce qui y mène.
  const paint = () => {
    paintScreen(screens, { current, free }, leave, kept);
    changed({ current, free });
  };
  // tell : la fenêtre le dit au diagramme, par la commande que la vue lie à l'écran montré.
  const show = (id, tell) => {
    if (rankOf(id) < 0) return;
    if (id !== current) {
      current = id;
      paint();
      gate.ecranMontre(id);
      announceScreen(id);
    }
    if (tell && control && !ended()) gate.regler(bound.id, wireOf(id)).catch(() => { /* le programme n'est plus là, ou vient de finir */ });
  };

  // to : ce que dit une balise, un nom d'écran, « +1 », « -1 ».
  const go = (to) => {
    const target = screenTo(screens, current, to);
    if (target && free) show(target, true);
  };
  document.addEventListener('click', (e) => {
    const node = linkOf(e);
    if (!node || movesPopup(leadSaid(node))) return;
    e.preventDefault();
    go(leadSaid(node));
  });
  if (bound) {
    gate.ecouter(bound.id, (wire) => {
      const id = idOf(wire);
      const first = !told;
      told = true;
      if (id) {
        show(id, false);
      } else if (first && control) {
        // Au départ, la commande ne désigne aucun écran (un texte vide) : la fenêtre lui dit celui qu'elle montre.
        show(current, true);
      } else if (!(first && (wire === '' || wire === null || wire === undefined))) {
        console.warn(`filaire : « ${bound.name} » vaut ${JSON.stringify(wire)}, qui ne désigne aucun écran de la vue (${textual ? names : `un rang de 0 à ${screens.length - 1}`}) : la fenêtre reste sur « ${current} »`);
      }
    });
  }
  paint();
  gate.ecrans(screens.map((x) => ({ nom: x.id, titre: x.title || x.id })), (name) => {
    if (rankOf(name) < 0) throw new Error(`filaire : la vue n'a pas d'écran « ${name} » (${names})`);
    if (!free) throw new Error(`filaire : c'est le diagramme qui choisit l'écran, par « ${bound.name} », un indicateur : la page n'en change pas tant qu'il tourne`);
    show(name, true);
  });
  gate.ecranMontre(current);
  return {
    // Le diagramme a fini : il ne choisit plus l'écran, et la fenêtre en change librement.
    release() {
      free = true;
      paint();
    },
    // Un élément vient d'être refait, ou remis dans la page : ce qui dit son écran, ce qui mène à un écran s'y accordent.
    paint,
    go,
  };
}

// Les écrans sont ceux de la fenêtre du programme. La page d'une autre fenêtre en suit l'écran montré (windows.js) : ce qui y dit
// un écran se cache et se montre avec lui, et un bouton d'écran posé là change celui de la fenêtre du programme (go). leave :
// comme plus haut. Rend de quoi suivre, une fonction de { current, free }.
function followScreens(vue, go, leave) {
  const screens = screensOf(vue);
  let shown = '';
  gate.ecrans(screens.map((x) => ({ nom: x.id, titre: x.title || x.id })), go);
  document.addEventListener('click', (e) => {
    const node = linkOf(e);
    if (!node || movesPopup(leadSaid(node))) return;
    e.preventDefault();
    go(leadSaid(node));
  });
  return (at) => {
    paintScreen(screens, at, leave);
    gate.ecranMontre(at.current);
    if (shown && shown !== at.current) announceScreen(at.current);
    shown = at.current;
  };
}

// ------------------------------------------------------------------------------------------------------------------
// Les onglets
// ------------------------------------------------------------------------------------------------------------------

// Des onglets (« tabs ») montrent un de leurs contenus à la fois, le premier au départ. Rien n'est retiré de la page :
// ce qui est sur un onglet caché garde sa valeur et continue de la recevoir, comme ce qui est sur un écran caché, et se
// retrouve tel quel quand on y revient. Un onglet qu'on quitte rend ce qu'il tenait, et le clavier (keepKeyboard).
//
// On change d'onglet par les boutons de leur barre, ou par la variable qu'ils lient à l'onglet montré (« var ») : un
// nombre, le rang de l'onglet à partir de 0, ou un texte, son nom. Les règles sont celles de l'écran montré. Une
// commande : la fenêtre la règle à chaque changement, et suit ce que le diagramme y écrit. Un indicateur : seul le
// diagramme change l'onglet, et la barre ne se clique pas tant qu'il tourne. Une valeur qui ne désigne aucun onglet
// laisse les onglets sur celui qu'ils montrent.
//
// Chaque changement se dit sur la boîte des onglets : l'événement « filaire-tab », { tabs, tab } (leur nom, et celui de
// l'onglet montré), que le script de la vue peut écouter sur le document.
//
// ended() : le diagramme a-t-il fini ? leave() : de quoi quitter ce qui va être caché. Rend de quoi faire vivre des
// onglets (take, une fois par élément : il ne fait rien d'un autre décor), et leur dire que le diagramme a fini (release).
const saysRank = (v) => {
  const { base, rank } = splitType(v.type);
  return rank === 0 && (v.type === 'string' || isIntBase(base) || isFloatBase(base));
};

function startTabs(variables, ended, leave) {
  const all = new Map();   // la boîte des onglets -> ce qui les fait vivre
  const take = (e) => {
    if (e.it.decor !== 'tabs' || all.has(e.box)) return;
    const ids = pagesOf(e.it.item).map((p) => p.id);
    if (!ids.length) return;
    const said = typeof e.it.item.var === 'string' ? e.it.item.var : '';
    const named = said ? variableOf(variables, said) : null;
    const bound = named && saysRank(named) ? named : null;
    const where = `les onglets « ${e.it.key} »`;
    if (said && !named) console.warn(`filaire : ${where} nomment « ${said} », que la vue ne lie pas : ils ne changent qu'au clic`);
    else if (named && !bound) console.warn(`filaire : ${where} : « ${named.name} » ne dit pas un onglet — il faut un nombre, son rang à partir de 0, ou un texte, son nom`);
    const textual = bound?.type === 'string';
    const control = bound?.role === 'control';
    const { wireOf, idOf } = sayer(ids, textual);
    const tabs = {
      current: shownPage(e.box) || ids[0],
      free: !bound || control,   // la fenêtre change d'onglet d'elle-même ; faux : seul le diagramme le fait
      paint() {
        for (const tab of pageNodes(e.box).tabs) tab.disabled = !tabs.free && tab.dataset.onglet !== tabs.current;
      },
      // tell : la fenêtre le dit au diagramme, par la commande que les onglets lient à l'onglet montré.
      show(id, tell) {
        if (!ids.includes(id)) return;
        if (id !== tabs.current) {
          tabs.current = id;
          const moved = showPage(e.box, id);
          if (moved?.left) leave(moved.left);
          // Un graphe ne s'est pas dessiné tant qu'il était caché : il reprend ses pixels.
          for (const g of moved?.came.querySelectorAll('.fg') || []) g.dispatchEvent(new Event('fl-redraw'));
          tabs.paint();
          announce(e.box, ['filaire-tab', { tabs: e.it.key, tab: id }], ['filaire-onglet', { onglets: e.it.key, onglet: id }]);
        }
        if (tell && control && !ended()) gate.regler(bound.id, wireOf(id)).catch(() => { /* le programme n'est plus là, ou vient de finir */ });
      },
    };
    all.set(e.box, tabs);
    if (bound) {
      let told = false;   // la variable a dit une première fois ce qu'elle vaut
      gate.ecouter(bound.id, (wire) => {
        const id = idOf(wire);
        const first = !told;
        told = true;
        if (id) {
          tabs.show(id, false);
        } else if (first && control) {
          // Au départ, la commande ne désigne aucun onglet (un texte vide) : la fenêtre lui dit celui qu'elle montre.
          tabs.show(tabs.current, true);
        } else if (!(first && (wire === '' || wire === null || wire === undefined))) {
          console.warn(`filaire : « ${bound.name} » vaut ${JSON.stringify(wire)}, qui ne désigne aucun onglet de « ${e.it.key} » (${textual ? ids.join(', ') : `un rang de 0 à ${ids.length - 1}`}) : ils restent sur « ${tabs.current} »`);
        }
      });
    }
    tabs.paint();
  };
  document.addEventListener('click', (e) => {
    const tab = e.target instanceof Element ? e.target.closest('.fd-tab[data-onglet]') : null;
    const tabs = tab && !tab.disabled ? all.get(tab.closest('.fd-tabs')?.parentElement) : null;
    if (!tabs) return;
    e.preventDefault();
    if (tabs.free) tabs.show(tab.dataset.onglet, true);
  });
  return {
    take,
    // Le diagramme a fini : il ne choisit plus l'onglet, et la fenêtre en change librement.
    release() {
      for (const tabs of all.values()) {
        tabs.free = true;
        tabs.paint();
      }
    },
  };
}

// ------------------------------------------------------------------------------------------------------------------
// Les barres de menus
// ------------------------------------------------------------------------------------------------------------------

// Une barre de menus (« menu ») déroule ses menus (wireMenu, sheet.js), et dit chaque article choisi. À la variable
// qu'elle lie (« var »), une commande de texte, qui reçoit son nom : chaque choix est un réglage, même celui du même
// article deux fois de suite — le diagramme qui attend ses événements les reçoit tous. Et sur sa boîte, par l'événement
// « filaire-menu », { menu, item } (le nom de la barre, celui de l'article), que le script de la vue peut écouter sur le
// document. Un article qui mène à un écran (data-vers) y mène de plus, par les règles des écrans : comme un bouton
// d'écran, il est grisé quand il ne mène nulle part — le suivant, sur le dernier écran —, ou tant que le diagramme
// choisit seul l'écran. Le diagramme fini, la variable n'est plus réglée ; les menus se déroulent encore, et mènent
// encore aux écrans.
//
// ended() : le diagramme a-t-il fini ? Rend de quoi faire vivre une barre (une fois par élément : elle ne fait rien d'un
// autre décor) ; l'élément la garde (e.menu).
function startMenus(variables, ended) {
  return (e) => {
    if (e.it.decor !== 'menu' || e.menu) return;
    const said = typeof e.it.item.var === 'string' ? e.it.item.var : '';
    const named = said ? variableOf(variables, said) : null;
    const bound = named && named.type === 'string' && named.role === 'control' ? named : null;
    const where = `la barre de menus « ${e.it.key} »`;
    if (said && !named) console.warn(`filaire : ${where} nomme « ${said} », que la vue ne lie pas : ses articles ne règlent rien`);
    else if (named && !bound) console.warn(`filaire : ${where} : « ${named.name} » ne reçoit pas le nom d'un article — il faut une commande de texte`);
    e.menu = wireMenu(e.box, e.it.item, (article) => {
      announce(e.box, ['filaire-menu', { menu: e.it.key, item: article, article }]);   // « article » : son nom d'avant
      if (bound && !ended()) gate.regler(bound.id, article).catch(() => { /* le programme n'est plus là, ou vient de finir */ });
    });
  };
}

// ------------------------------------------------------------------------------------------------------------------
// La vie de la page
// ------------------------------------------------------------------------------------------------------------------

// Les boîtes d'une page écrite à la main qui montrent un élément de l'outil : [boîte, ce qu'elle dit], dans l'ordre de la
// page. Ce qu'elle dit est un élément du modèle sans sa place : { kind, var, …ses réglages } ; son nom est celui de la
// boîte (id), s'il est à elle seule.
function placeholders() {
  const pairs = [];
  const taken = new Set();
  let k = 0;
  for (const box of document.querySelectorAll('[data-filaire]')) {
    k++;
    let said = null;
    try {
      said = JSON.parse(box.dataset.filaire);
    } catch { /* dit ci-dessous */ }
    if (!said || typeof said !== 'object' || Array.isArray(said)) {
      console.warn(`filaire : ${box.id ? `« #${box.id} »` : `l'élément n° ${k} de la page`} : son attribut data-filaire ne se lit pas — un objet JSON est attendu, comme {"kind":"field","var":"tension"}`);
      continue;
    }
    const id = box.id && !taken.has(box.id) ? box.id : `filaire-${k}`;
    taken.add(id);
    pairs.push([box, { ...said, id }]);
  }
  return pairs;
}

// Ce que montre une vraie fenêtre, parmi les éléments d'une vue : elle, celles qui s'affichent dans elle, et ce qu'elles
// contiennent. parents : ce que rend parentsOf.
function itemsOf(items, parents, mine) {
  const at = windowsOf(items, holdersOf(items));
  return items.filter((item) => rootOf(parents, isPopup(item?.kind) ? item.id : at.get(item?.id) || '') === mine);
}

async function start() {
  const vue = await gate.vue;
  const types = Array.isArray(vue.types) ? vue.types : [];
  setNamedTypes(() => types);
  const fields = (name) => types.find((t) => t.name === name)?.fields || [];
  const variables = Array.isArray(vue.variables) ? vue.variables : [];
  // La vue est dessinée d'après son modèle ; sinon, c'est la page qui dit ses éléments.
  const drawn = vue.drawn === true;
  if (drawn && !(zone && sheet)) throw new Error('la page du programme n\'a plus sa feuille (#filaire-zone, #filaire-feuille)');
  document.documentElement.classList.toggle('filaire-fenetre', !!gate.fenetre);
  const boxes = drawn ? [] : placeholders();
  // La fenêtre que montre cette page, quand ce n'est pas celle du programme ; et celle dont dépend chacune.
  const mine = gate.fenetre;
  const every = drawn ? (Array.isArray(vue.items) ? vue.items : []) : boxes.map(([, said]) => said);
  const parents = parentsOf(every);
  const popups = every.filter((item) => parents.has(item?.id) && isPopup(item.kind));
  const list = viewItems(mine ? itemsOf(every, parents, mine) : every, variables, fields);
  if (!drawn) {
    for (const [box, said] of boxes) {
      const it = list.find((x) => x.key === said.id);
      const where = box.id ? `« #${box.id} »` : `un élément de la page (${said.kind})`;
      if (!it) console.warn(`filaire : ${where} : « ${said.kind} » n'est pas une forme d'élément (data-filaire, « kind »)`);
      else if (it.missing) console.warn(`filaire : ${where} nomme « ${said.var} », que la vue ne lie pas : il est dessiné, et ne fait rien`);
    }
  }

  const values = new Map();   // variable -> ce qu'elle vaut, telle que la feuille la garde
  const trails = new Map();   // variable -> la trace de ses écritures, pour les graphes déroulants
  const views = new Map();    // élément -> ce que son graphe garde d'un dessin au suivant
  const valueOf = (it) => (values.has(it.v.id) ? values.get(it.v.id) : initialOf(it.v, it.type, fields));
  let ended = false;          // le diagramme a fini : ses commandes ne sont plus lues
  let els = new Map();        // les éléments dessinés, que la fenêtre montre
  let all = new Map();        // tous ceux de la vue, dans l'ordre du dessin : ceux-là, et ceux qui sont hors de sa zone
  let screens = null;         // les écrans de la vue, si elle en a
  let tabs = null;            // les onglets de la vue, si elle en a
  let windows = null;         // ses autres fenêtres, si elle en a
  let obeyRules = () => {};   // une variable a changé : les éléments dont un réglage la suit (rules.js)

  // Les éléments qui montrent une variable, ou la tracent : chacun la suit.
  const showing = (id) => [...els.values()].filter((e) => e.handle && !e.it.loose && (e.sources ? e.sources.includes(id) : e.it.v.id === id));
  let leaving = null;         // l'élément qui perd le clavier parce que sa variable vient d'être réglée par un autre
  const refresh = (id, but = null) => {
    for (const e of showing(id)) {
      if (e === but) continue;
      // Un champ qui a le clavier garde ce qu'on y tape, quoi que dise le programme. Mais quand sa variable vient d'être
      // réglée par un autre de ses éléments, sa saisie est périmée : il perd le clavier sans la valider — sinon il la
      // validerait en le perdant, juste après, par-dessus le réglage.
      if (but && e.box.contains(document.activeElement)) {
        leaving = e;
        document.activeElement.blur();
        leaving = null;
      }
      e.handle.set(valueOf(e.it), false);
    }
    obeyRules(id);
  };

  // Le disque, que le programme lit pour la page quand un élément fait choisir un fichier (files.js).
  const disk = programDisk(gate.demander);
  const draw = {
    fields, variables, editing: false, ids: true, popups,
    screens: Array.isArray(vue.screens) ? vue.screens : [],
    popupIn: (it, drawnOnes) => windows.popupIn(it, drawnOnes),
    value: valueOf,
    trailOf: (id) => trails.get(id),
    viewOf: (key) => {
      if (!views.has(key)) views.set(key, {});
      return views.get(key);
    },
    html: (node, text) => {
      node.innerHTML = text;
    },
    picture: gate.image,
    browse: (it, value, wish) => choosePath(disk, wish, value).catch((err) => {
      gate.dire(err.message, true);
      return null;
    }),
    disk,
    frames: programFrames(gate.demander),
    onGesture: (it, event, at) => gestures?.tell(event, it.key, at),
    onInput: (it, message) => {
      const e = els.get(it.key);
      if (ended || it.loose || (e && e === leaving)) return;
      let sent;
      if ('value' in message) {
        values.set(it.v.id, message.value);
        refresh(it.v.id, e);   // les autres éléments de la même variable, aussitôt
        sent = gate.regler(it.v.id, toWire(it.type, message.value, fields), { latch: !!message.latch, held: !!message.held });
      } else {
        sent = gate.regler(it.v.id, undefined, { release: true });
      }
      // Un réglage que le programme refuse : la commande le dit, et reprend la valeur qu'il lui garde.
      sent.then(() => '', (err) => (ended ? '' : String(err?.message || err))).then((refusal) => {
        if (!e) return;
        e.box.classList.toggle('refused', !!refusal);
        e.box.title = refusal;
      });
    },
  };
  // Ses autres fenêtres (windows.js). Le programme n'en sait rien quand la page est écrite à la main : elle les montre dans la
  // sienne, et sait seule lesquelles sont ouvertes.
  let seated = false;         // cette fenêtre, une vraie, a pris sa place à l'écran
  let follower = null;        // et suit l'écran que montre celle du programme
  if (popups.length) {
    windows = startWindows({
      mine, parents, zone, sheet,
      leave: (node) => leave(node),
      away: (on) => gestures?.away(on),
      changed: (id, on) => announce(document, ['filaire-window', { window: id, open: on }], ['filaire-fenetre', { fenetre: id, ouverte: on }]),
      // Dans la page principale.
      apart: drawn && vue.start !== 'fullscreen' && window.parent === window,   // dans l'aperçu de l'éditeur, la page est dans un cadre
      full: drawn && vue.start === 'maximized',
      address: gate.adresse,
      send: drawn ? gate.annoncer : async () => ({ ok: true, version: 0 }),
      shut: (id) => gestures?.shut(id),
      lead: gate.devancer,
      dialog: gate.montrerBoite,
      lifted: (box) => wake(box),
      goTo: (to) => screens?.go(to),
      trace: (lengths) => {
        for (const [id, length] of Object.entries(lengths)) gate.tracer(id, length, unread);
      },
      // Dans celle d'une autre.
      own: (key, item) => {
        if (key === 'text') document.title = popupTitle(item);
        if (key === 'w' || key === 'h') sizeZone(item.w > 0 ? item.w : size.w, item.h > 0 ? item.h : size.h);
        if (seated && 'xywh'.includes(key)) standWindow(item, { size: 'wh'.includes(key), place: 'xy'.includes(key) });
      },
      stand: (seat) => standWindow(seat || windows?.item(mine) || popups.find((item) => item.id === mine)),
      take: gate.prendre,
      screen: (at) => follower?.(at),
    });
  }
  els = drawn ? drawView(sheet, list, draw) : dressView(boxes.flatMap(([box, said]) => {
    const it = list.find((x) => x.key === said.id);
    return it ? [[box, it]] : [];
  }), draw);
  all = new Map(els);
  // La zone : celle de la page du programme ; une page écrite à la main peut l'avoir gardée, ou s'en passer.
  if (zone) showZone(vue);

  // Chaque variable montrée : ce que le programme en dit met à jour les éléments qui la montrent. Les graphes déroulants :
  // le programme garde chaque écriture de leurs indicateurs, et la page le lui demande — en arrivant, pour ceux qu'elle
  // montre alors.
  const byId = new Map(variables.map((v) => [v.id, v]));
  const takeMenu = startMenus(variables, () => ended);
  const heard = new Set();    // les variables que la page écoute
  const traced = new Map();   // variable -> sa trace : { trail, length (sa longueur), feed (ce qui la nourrit) }
  const unread = () => {};    // qui trace une variable pour une autre page
  const trace = (e) => {
    if (e.it.decor || e.it.loose || e.it.style !== 'chart') return;
    for (const v of [e.it.v, ...moreOf(e.it, variables, fields)]) {
      const id = v.id;
      if (!traced.has(id)) {
        const t = { trail: newTrail(), length: 0, feed: null };
        t.feed = (at, points) => {
          if (feedTrail(t.trail, at, points, t.length)) refresh(id);
        };
        startTrail(t.trail);
        trails.set(id, t.trail);
        traced.set(id, t);
      }
      // La plus longue de celles que ses graphes demandent ; la même fonction, redite, n'est pas inscrite deux fois.
      const t = traced.get(id);
      if (historyOf(e.it) <= t.length) continue;
      t.length = historyOf(e.it);
      gate.tracer(id, t.length, t.feed);
    }
  };
  const listen = (id) => {
    const v = byId.get(id);
    if (!v || heard.has(id)) return;
    heard.add(id);
    gate.ecouter(id, (wire) => {
      const value = fromWire(v.type, wire, fields);
      values.set(id, value);
      refresh(id);
    });
  };
  const follow = (e) => {
    tabs?.take(e);
    takeMenu(e);
    for (const id of e.sources || (e.handle && !e.it.loose ? [e.it.v.id] : [])) listen(id);
    trace(e);
  };
  const present = () => new Map([...all].filter(([, e]) => e.box.isConnected));
  // Cette boîte entre dans la page : elle suit désormais ce que montrent l'élément et ce qu'il contient.
  const wake = (box) => {
    for (const x of all.values()) {
      if (!box.contains(x.box)) continue;
      follow(x);
      if (x.handle) x.handle.set(valueOf(x.it), false);
    }
    els = present();
  };

  // Ce qui est tout entier hors de la zone n'est pas montré, et la touche Tab n'y va pas (une vue dessinée ; une page
  // écrite à la main garde ses boîtes). Un élément que le diagramme déplace ou retaille (le nœud « Propriétés ») peut y
  // entrer, ou en sortir : il est alors remis dans la page, à son rang, ou retiré. Ce qui est posé dans un panneau, dans
  // des onglets, est dans la fenêtre s'ils y sont : il s'en va avec eux, et revient avec eux. Une autre fenêtre n'en est pas
  // (windows.js). keys : les éléments à revoir.
  const cull = (keys) => {
    if (!drawn || !zone || !size) return;
    const order = [...all.keys()];
    let moved = false;
    for (const key of keys) {
      const e = all.get(key);
      if (!e || isPopup(e.it.decor) || e.box.parentElement?.closest('.vue-item')) continue;
      const was = e.box.isConnected;
      if (!was) {
        // Remis à son rang, le temps au moins de le mesurer : devant le premier de ceux qui le suivent et qu'on montre.
        const next = order.slice(order.indexOf(key) + 1).map((k) => all.get(k)).find((x) => x.box.parentNode === sheet);
        sheet.insertBefore(e.box, next ? next.box : null);
      }
      const inside = inZone(e);
      if (inside && !was) wake(e.box);
      else if (!inside) {
        if (was) (draw.leave || settle)(e.box);
        e.box.remove();
      }
      moved = moved || inside !== was;
    }
    if (moved) els = present();
  };
  cull([...all.keys()]);
  if (windows) {
    windows.begin();
    // Une vraie fenêtre a sa page, qui suit ce qu'elle montre. Mais c'est ici qu'on dit au programme ce que tracent ses graphes : il en
    // garde les écritures dès le départ.
    els = present();
    for (const e of all.values()) if (!e.box.isConnected && e.box.closest('.decor-popup')) trace(e);
  }
  // Les écrans, une fois la zone mesurée : ce qui n'est pas sur le premier est caché. Puis les onglets, les menus (follow).
  // Un écran, un onglet qu'on quitte, un élément que le diagramme grise rend le clavier (leave).
  const paged = [...all.values()].some((e) => e.it.decor === 'tabs');
  const leave = drawn || screensOf(vue).length || paged || windows ? keepKeyboard() : null;
  draw.leave = leave;
  if (!mine) screens = startScreens(vue, variables, () => ended, leave, (at) => windows?.screen(at));
  else if (screensOf(vue).length) follower = followScreens(vue, windows.goTo, leave);
  // Ce qui ouvre ou ferme une fenêtre ; vers une que la vue n'a pas, cela ne se clique pas.
  const dimLost = () => {
    for (const node of document.querySelectorAll(LEADS)) {
      const to = leadSaid(node);
      if (to.startsWith('#') && 'disabled' in node && !parents.has(to.slice(1))) node.disabled = true;
    }
  };
  dimLost();
  document.addEventListener('click', (e) => {
    const node = linkOf(e);
    if (!node || !movesPopup(leadSaid(node))) return;
    e.preventDefault();
    goWindow(windows, leadSaid(node), node, gate.quitter);
  });
  if (paged) tabs = startTabs(variables, () => ended, leave);
  for (const e of els.values()) follow(e);

  // Les réglages que le diagramme écrit (le nœud « Propriétés », format 47 des VI) : « <variable>.<réglage> » pour tous
  // les éléments qui montrent cette variable, « #<nom>.<réglage> » pour l'élément de ce nom ; la valeur du réglage, ou
  // null quand le diagramme l'a retiré — l'élément reprend alors son réglage d'office. La page garde, par élément, ce
  // que le diagramme a écrit, le pose par-dessus les réglages du modèle, et rhabille l'élément — hors de la zone aussi :
  // c'est d'après sa place et sa taille qu'on voit s'il y entre.
  // Par-dessous, ce que lui donnent ses règles (« rules », rules.js), quand un de ses réglages suit une valeur : la page les
  // refait à chaque changement de ces variables, qu'un élément les montre ou non.
  const origin = new Map([...all].map(([key, e]) => [key, e.it]));   // élément -> tel que le modèle le dit
  const written = new Map();                                         // élément -> { réglage : valeur, ou null }
  const ruled = new Map();                                           // élément -> de même, ce que lui donnent ses règles
  const dress = (keys) => {
    for (const key of keys) {
      const it = origin.get(key);
      const said = { ...ruled.get(key), ...written.get(key) };
      const props = withProps(it.item, said);
      redressView(all.get(key), { ...it, item: props, props, written: said }, draw);
    }
    cull(keys);
    // Une barre d'écrans, un bouton d'écran refaits : ce qui mène à l'écran montré le dit. Un élément remis dans la page :
    // il se voit, ou non, selon son écran.
    screens?.paint();
    dimLost();
  };
  const known = (id) => {
    const v = byId.get(id);
    return v ? { value: values.has(id) ? values.get(id) : initialOf(v, v.type, fields), type: v.type } : null;
  };
  const ruling = drawn ? [...origin].filter(([, it]) => rulesOf(it.item).length) : [];
  obeyRules = (id = null) => {
    const changed = ruling.filter(([key, it]) => {
      if (id !== null && !rulesOf(it.item).some((rule) => rule.var === id)) return false;
      const said = ruledProps(it.item, known);
      if (sameWritten(ruled.get(key), said)) return false;
      ruled.set(key, said);
      return true;
    }).map(([key]) => key);
    if (changed.length) dress(changed);
  };
  for (const [, it] of ruling) for (const rule of rulesOf(it.item)) listen(rule.var);
  obeyRules();
  gate.reglages((id, wire, version) => {
    const name = propName(id);
    if (!name || !drawn) return;
    // Une fenêtre ouverte, ou fermée : la page principale le sait, et le dit aux autres.
    if (name.key === 'shown' && parents.has(name.element)) {
      if (!mine) windows.say(name.element, wire === true, version);
      return;
    }
    const value = propValue(wire);
    const aimed = [];
    for (const [key, it] of origin) {
      if (name.element ? key !== name.element : it.decor || it.loose || it.v.id !== name.variable) continue;
      if (!written.has(key)) written.set(key, {});
      const said = written.get(key);
      if (name.key in said && said[name.key] === value) continue;
      said[name.key] = value;
      aimed.push(key);
    }
    if (!aimed.length) return;
    dress(aimed);
    for (const key of aimed) if (isPopup(origin.get(key).decor)) windows.wrote(key, name.key);
  });

  // Ce que l'utilisateur fait d'un élément sans rien y régler, un clic, une touche : ce que le programme en attend lui est
  // annoncé. Un élément d'une vue dessinée s'y nomme de deux façons : par son ID, « #consigne », et par la variable qu'il
  // montre ; des onglets, une barre de menus, par leur ID, avec la variable qu'ils règlent. Une page écrite à la main dit
  // elle-même au programme ce qu'on y fait, par une variable.
  const gestures = drawn ? listenGestures({
    zone: () => zone,
    targetsOf: (key) => {
      const it = all.get(key)?.it;
      if (!it) return null;
      if (!it.decor) return { ids: ['#' + key, ...(it.loose ? [] : [it.v.id])], shown: it.loose ? '' : it.v.id };
      return { ids: ['#' + key], shown: typeof it.item.var === 'string' ? variableOf(variables, it.item.var)?.id : '' };
    },
    keyOf: (id) => id,
    settled: gate.regles,
    send: gate.annoncer,
    root: mine,
  }) : null;
  gate.attendus((said) => gestures?.hear(said));

  // Ce que le diagramme fait faire à un élément (le nœud « Méthode », format 52 des VI) : effacer un graphe, avant les écritures
  // qui suivent ; le reste, une fois les valeurs en place. La cible se nomme comme celle d'un geste.
  const aimed = (id) => [...els.values()].filter((e) => (e.it.decor || e.it.loose ? '#' + e.it.key === id : id === '#' + e.it.key || id === e.it.v.id));
  if (drawn) {
    gate.ordres((calls) => {
      for (const [id, at, t] of wiped(calls)) {
        if (!trails.has(id)) continue;
        wipeTrail(trails.get(id), at, t);
        refresh(id);
      }
    }, (calls, dialog) => {
      // Les fenêtres d'abord : un élément de celle qu'on ouvre peut prendre le clavier.
      if (windows && !mine) {
        windows.settle();
        for (const c of calls) if (c.do === 'front') windows.front(c.id.slice(1));
      }
      return obey(calls, aimed, dialog);
    });
  }

  // Le diagramme a fini : ses indicateurs gardent leurs dernières valeurs, ses commandes ne sont plus lues. Comme une
  // face-avant, la fenêtre le dit — sauf si elle se ferme, ou si filaire.js vient d'y écrire l'erreur du programme.
  window.filaire.finished.then(({ code, error }) => {
    ended = true;
    gestures?.hear({});
    windows?.over?.();
    document.body.classList.add('ended');
    if (!mine) document.title = `${document.title} — terminé`;
    for (const e of all.values()) {
      if (e.it.decor || !e.it.control) continue;
      if (windows) windows.freeze(e.box);
      else e.box.inert = true;
    }
    screens?.release();
    tabs?.release();
    if (!mine && !error && !gate.ferme()) gate.dire(code === 0 ? 'Programme terminé' : `Programme terminé (code ${code})`, code !== 0);
  });

  if (windows) {
    gate.fenetres({
      liste: () => popups.map((item) => ({ nom: item.id, titre: popupTitle({ ...item, ...windows.item(item.id) }), ouverte: windows.shows(item.id) })),
      mener: (name, on) => windows.ask(name, on, !on),
    });
    if (!mine) gate.partager({ boite: windows.hosts, avis: windows.notices, etat: windows.state, fermer: windows.quit });
    if (!drawn) {
      for (const item of popups) windows.say(item.id, item.shown === true, 0);
      windows.settle();
    }
  }
  await loadOwn(vue.own);
  if (!mine) return;
  gate.relayer({ envoyer: windows.send, tracer: windows.trace });
  await windows.start(gate.etat);
  seated = true;
}

if (!gate) {
  console.error('filaire : ce module dessine les éléments d\'une vue, et se charge par la page que le programme sert, après filaire.js (<script src="filaire.js" data-dessin></script>)');
} else {
  // La page se présente au programme une fois dessinée — ou sans l'être, si le dessin échoue : il ne l'attend pas en vain.
  start().catch((err) => {
    console.error(err);
    gate.dire('La vue du programme ne s\'affiche pas : ' + (err && err.message ? err.message : err), true);
  }).finally(() => gate.dessinee());
}
