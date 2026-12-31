// windows.js — les fenêtres d'une IHM en plus de la sienne (format 56 des VI, format 12 des vues).
//
// Une fenêtre (« popup », sheet.js) s'ouvre et se ferme pendant que le programme tourne : par le diagramme — sa propriété
// « Ouverte », les méthodes « Ouvrir la fenêtre » et « Fermer la fenêtre » —, par un bouton ou un article de menu
// (« #Reglages », « !close »), par sa croix. C'est le programme qui sait lesquelles sont ouvertes (« #Reglages.shown »,
// fl_panel.h) : une page qui se recharge les retrouve.
//
// Celle qui dépend d'une autre s'affiche dans elle, devant ce qui y est posé, et se ferme avec elle : c'est une boîte de la
// page, qu'on déplace par sa barre et qu'on retaille par ses bords. Celle qui ne dépend d'aucune est une vraie fenêtre du
// navigateur, à part, sans barre d'adresse : elle a sa page, la même que la fenêtre principale, dont l'adresse dit laquelle
// montrer (« w »). Un navigateur qui ne l'ouvre pas — un onglet ordinaire, l'aperçu de l'éditeur —, un programme en plein
// écran, une page écrite à la main la montrent comme si elle dépendait de la principale.
//
// La page principale tient les autres. Elle seule demande son état au programme, et le leur passe ; ce qu'on règle dans l'une
// part par elle, dans l'ordre où on le règle ; elle ouvre et ferme les vraies fenêtres, et sait quelle modale retient toutes les
// autres. La fermer les ferme, et finit le programme comme d'habitude. Chaque page arrange celles qui s'affichent dans elle :
// leur place, qui est devant, le clavier.

import { h, clamp } from './util.js';
import { POPUP_MAIN, POPUP_CLOSE, popupFrame, rootOf, tabStops } from './sheet.js';

// Où la page principale range de quoi les tenir : les pages des autres fenêtres l'y prennent (window.opener), et l'y gardent pour
// celles qu'elles mettraient devant (pull).
const BOOK = Symbol.for('filaire.fenetres');
// Les étages d'une page, du fond vers l'avant : ses fenêtres ; celles qui restent devant ; le voile d'une modale ; la modale.
const TOP = 100000;
const VEIL = 199999;
// Ce qui reste d'une fenêtre dans celle où elle s'affiche, en pixels : de quoi la reprendre par sa barre.
const GRASP = 48;
// Son contenu, au plus petit.
const LEAST_W = 80;
const LEAST_H = 40;

// Ce qui se fait dans la page d'une autre fenêtre : elle est peut-être en train de se fermer.
function trying(f) {
  try {
    return f();
  } catch (err) {
    console.error(err);
    return undefined;
  }
}

// La zone d'une page (la fenêtre entière, si elle n'en a pas) : à quelle échelle elle est montrée ; et la place qu'elle offre, sa
// taille et le milieu de ce qu'on en voit (cx, cy).
const scaleOf = (zone) => (zone?.offsetWidth ? zone.getBoundingClientRect().width / zone.offsetWidth : 1);
function roomIn(zone) {
  const seen = { w: window.innerWidth, h: window.innerHeight };
  if (!zone) return { ...seen, cx: seen.w / 2, cy: seen.h / 2 };
  const r = zone.getBoundingClientRect();
  const k = scaleOf(zone) || 1;
  const middle = (from, length, all) => ((Math.max(from, 0) + Math.min(from + length, all)) / 2 - from) / k;
  return { w: zone.offsetWidth, h: zone.offsetHeight, cx: middle(r.left, r.width, seen.w), cy: middle(r.top, r.height, seen.h) };
}

// Un peu plus tard. Une fenêtre réduite ou cachée voit ses minuteries ralenties, jusqu'à une par minute : elle s'écrit.
function soon(f) {
  if (!document.hidden) {
    setTimeout(f, 15);
    return;
  }
  const line = new MessageChannel();
  line.port1.onmessage = () => {
    line.port1.close();
    f();
  };
  line.port2.postMessage(0);
}

// Met devant les autres une vraie fenêtre du programme, qui prend le clavier. Un navigateur ne l'accorde qu'à la page où
// l'utilisateur vient d'agir, et, si ce n'est pas elle qui l'a ouverte, par son nom seulement. Chacune en a un.
function pull(handle) {
  if (!handle.closed && handle.name) window.open('', handle.name);
}

// La fenêtre de cette page a le clavier : le système le lui donne, ou on y appuie.
function hasKeyboard(f) {
  window.addEventListener('focus', f);
  window.addEventListener('pointerdown', f, true);
}

// ------------------------------------------------------------------------------------------------------------------
// Dans une page : les fenêtres qui s'y affichent
// ------------------------------------------------------------------------------------------------------------------

// o : comme pour startWindows ; ask(nom, ouvrir, par l'utilisateur) : ouvrir ou fermer une fenêtre ; recall() : amener à ce
// qui retient cette page, une modale, une boîte de dialogue du programme.
function newArranger(o, ask, recall) {
  const { mine, parents } = o;
  const host = o.zone || document.body;
  const layer = h('div', { class: 'face-sheet fw-layer' });
  const entries = new Map();   // fenêtre -> son élément dessiné : { box, it }, dont « it.item » suit ce que le diagramme écrit
  const names = new WeakMap(); // sa boîte -> son nom
  const lifted = new Set();    // les indépendantes qui s'affichent dans la page
  const sizes = new Map();     // la taille de son contenu, que l'utilisateur change par ses bords
  const placed = new Set();    // celles qui ont pris leur place : elles y reviennent quand on les rouvre
  const ranks = new Map();     // la dernière passée devant a le plus grand ; « mine », la page elle-même, en a un aussi
  const last = new Map();      // ce qui avait le clavier dans elle
  const back = new Map();      // ce qui l'avait dans la page quand elle s'est ouverte
  const stilled = new Map();   // ce qu'une modale rend inerte -> l'était-ce déjà
  const veils = [];
  let rank = 0;
  let front = mine;            // celle qui est devant ; « mine » : la fenêtre que montre la page
  let path = new Set();        // la modale, puis celles où elle est
  let known = null;            // celles qu'on voyait à l'état d'avant ; null : le premier n'est pas venu

  const above = (id) => (parents.get(id) && parents.get(id) !== POPUP_MAIN ? parents.get(id) : '');
  const boxOf = (id) => entries.get(id)?.box || null;
  const holdOf = (box) => box.querySelector(':scope > .fd-popup > .fd-hold');
  // Celles que la page montre dans elle : pas la sienne, qui la remplit, ni celles qui sont ailleurs.
  const here = () => [...entries.keys()].filter((id) => id !== mine && boxOf(id).isConnected);
  const windowOf = (node) => names.get(node instanceof Element ? node.closest('.decor-popup') : null) || '';

  // --- Leur place, leur taille ---

  // Celle où elle s'affiche : sa taille, et le milieu de ce qu'on en voit (cx, cy).
  function roomOf(box) {
    if (box.parentElement === layer) return roomIn(o.zone);
    const { clientWidth: w, clientHeight: tall } = box.parentElement;
    return { w, h: tall, cx: w / 2, cy: tall / 2 };
  }
  // Dans elle, et sa barre à portée ; sans place à lui donner, où elle est.
  function moveTo(id, x, y) {
    const { box, it } = entries.get(id);
    const room = roomOf(box);
    const wide = parseFloat(box.style.width) || 0;
    box.style.left = Math.round(clamp(x ?? (parseFloat(box.style.left) || 0), GRASP - wide, Math.max(0, room.w - GRASP))) + 'px';
    box.style.top = Math.round(clamp(y ?? (parseFloat(box.style.top) || 0), 0, Math.max(0, room.h - popupFrame(it.item).title))) + 'px';
  }
  function fit(id) {
    const { box, it } = entries.get(id);
    const frame = popupFrame({ ...it.item, ...sizes.get(id) });
    box.style.width = frame.wide + 'px';
    box.style.height = frame.tall + 'px';
  }
  // La page, une fenêtre ont changé de taille : ce qui s'affiche dans elles y reste.
  const keepIn = () => {
    for (const id of here()) if (placed.has(id) && !boxOf(id).hidden) moveTo(id);
  };
  // Où elle s'ouvre : à la place que disent ses réglages, sinon au milieu ; tout entière dans la page, si elle y tient.
  function place(id) {
    const { box, it } = entries.get(id);
    const room = roomOf(box);
    const spot = (said, middle, size, all) => clamp(Number.isFinite(said) ? said : middle - size / 2, 0, Math.max(0, all - size));
    moveTo(id, spot(it.item.x, room.cx, parseFloat(box.style.width) || 0, room.w), spot(it.item.y, room.cy, parseFloat(box.style.height) || 0, room.h));
  }

  // Suit le pointeur depuis cet appui ; move(dx, dy) en pixels du modèle : la page a pu être mise à l'échelle.
  function follow(e, move) {
    const k = scaleOf(o.zone) || 1;
    const node = e.target;
    const onMove = (m) => move((m.clientX - e.clientX) / k, (m.clientY - e.clientY) / k);
    const stop = () => {
      node.removeEventListener('pointermove', onMove);
      for (const name of ['pointerup', 'pointercancel', 'lostpointercapture']) node.removeEventListener(name, stop);
    };
    try {
      node.setPointerCapture(e.pointerId);
    } catch { /* l'appui est déjà fini */ }
    node.addEventListener('pointermove', onMove);
    for (const name of ['pointerup', 'pointercancel', 'lostpointercapture']) node.addEventListener(name, stop);
  }

  // --- Qui est devant, et ce qu'une modale retient ---

  function paint() {
    for (const id of here()) {
      const { box, it } = entries.get(id);
      const level = path.has(id) ? VEIL + 1 : it.item.top === true ? TOP : 10;
      box.style.zIndex = String(level + (ranks.get(id) || 0));
      box.classList.toggle('fw-back', id !== front);
    }
  }
  // Une fenêtre passe devant avec toutes celles où elle est.
  function raise(id) {
    const chain = [];
    for (let k = id; k && k !== mine; k = above(k)) chain.unshift(k);
    for (const k of chain.length ? chain : [mine]) ranks.set(k, ++rank);
    front = chain.length ? id : mine;
    paint();
  }
  const foremost = () => [mine, ...here().filter((id) => !boxOf(id).hidden)].sort((a, b) => (ranks.get(b) || 0) - (ranks.get(a) || 0))[0];
  // Donne le clavier à une fenêtre : à ce qui l'avait dans elle, sinon au premier de ses éléments qui le prend, sinon à elle.
  // Celle du programme ('') le rend à ce qui l'avait, s'il y est encore.
  function enter(id) {
    const box = boxOf(id);
    if (box ? box.contains(document.activeElement) : id) return;
    const stops = tabStops().filter((n) => (box ? holdOf(box)?.contains(n) : !windowOf(n)));
    (stops.includes(last.get(id)) ? last.get(id) : box && (stops[0] || box.querySelector(':scope > .fd-popup')))?.focus({ preventScroll: true });
  }

  // Une modale retient tout le reste : ce qui est à côté d'elle, à côté de celles où elle est, et leurs barres. Rien n'y prend
  // le clavier, et un voile y prend la souris. Quand c'est dans une autre page qu'on attend l'utilisateur, tout celle-ci.
  function block(view) {
    const want = new Set();
    const still = (all, but) => {
      for (const n of all.children) if (n !== but && !n.matches('.fw-veil, dialog, .prog-back, .prog-notices, .filaire-avis, #filaire-etat, #ihm-status, script')) want.add(n);
    };
    const cover = (all) => {
      const veil = h('div', { class: 'fw-veil' });
      all.append(veil);
      veils.push(veil);
    };
    for (const veil of veils.splice(0)) veil.remove();
    path = new Set();
    if ((view.modal && view.where !== mine) || (view.host !== null && view.host !== mine)) {
      still(host, null);
      cover(host);
    } else if (view.modal && view.modal !== mine) {
      for (let k = view.modal; k && k !== mine; k = above(k)) {
        const box = boxOf(k);
        const inside = box?.parentElement;
        if (!inside) break;
        path.add(k);
        still(inside, box);
        cover(inside);
        if (inside === layer) still(host, layer);
        else {
          still(inside.parentElement, inside);                        // la barre de celle où elle est
          still(inside.parentElement.parentElement, inside.parentElement);   // ses bords
        }
      }
    }
    for (const [node, was] of [...stilled]) {
      if (want.has(node)) continue;
      node.inert = was;
      stilled.delete(node);
    }
    for (const node of want) {
      if (stilled.has(node)) continue;
      stilled.set(node, node.inert);
      node.inert = true;
    }
  }

  // Ce que la page principale dit de toutes : { shown (celles qu'on voit, de la plus ancienne à la dernière ouverte), modal
  // (celle qui retient les autres, ou ''), where (la page où elle est), host (celle où est une boîte de dialogue du programme,
  // ou null), screen (l'écran qu'elle montre : { current, free }) }.
  function arrange(view) {
    const gone = here().filter((id) => !boxOf(id).hidden && !view.shown.includes(id));
    const came = view.shown.filter((id) => id !== mine && boxOf(id)?.isConnected && boxOf(id).hidden);
    const before = document.activeElement;
    // Le clavier de celles qui s'en vont revient à ce qui l'avait quand elles se sont ouvertes ; à défaut, à celle qui est devant.
    let next = before;
    for (const id of gone) {
      const box = boxOf(id);
      if (next && box.contains(next)) next = back.get(id) || null;
      o.leave(box);
      box.hidden = true;
    }
    for (const id of came) {
      const box = boxOf(id);
      box.hidden = false;
      last.delete(id);   // elle commence par son premier élément, qui que ce soit qui l'ait fermée
      if (!placed.has(id)) {
        placed.add(id);
        fit(id);
        place(id);
      }
      if (id === came[0] && before && before !== document.body) back.set(id, before);
      else back.delete(id);
      // Un graphe ne s'est pas dessiné tant qu'il était caché : il reprend ses pixels.
      for (const g of box.querySelectorAll('.fg')) g.dispatchEvent(new Event('fl-redraw'));
    }
    block(view);
    if (gone.includes(front)) front = foremost();
    if (came.length) for (const id of came) raise(id);
    else paint();
    const newest = came[came.length - 1];
    if (newest && (known || view.modal === newest)) enter(newest);   // au départ, le clavier reste à la fenêtre du programme
    else if (next !== before) {
      if (next && tabStops().includes(next)) next.focus({ preventScroll: true });
      else enter(front);
    }
    const had = known || [];
    known = view.shown;
    for (const id of had) if (!known.includes(id)) o.changed?.(id, false);
    for (const id of known) if (!had.includes(id)) o.changed?.(id, true);
  }

  // --- Leurs boîtes ---

  // Une boîte entre dans la page : cachée, elle attend qu'on ouvre sa fenêtre.
  function take(id) {
    const { box, it } = entries.get(id);
    box.querySelector(':scope > .fd-popup')?.setAttribute('tabindex', '-1');   // sans rien d'autre à lui donner, elle prend le clavier
    if (id === mine) {
      box.classList.add('fw-whole');
      return;
    }
    box.hidden = true;
    if (it.item.resizable !== false) box.append(...['e', 's', 'se'].map((side) => h('span', { class: 'fw-grip ' + side, dataset: { side } })));
  }

  host.append(layer);
  if (o.zone) host.style.isolation = 'isolate';   // un voile ne passe pas devant une boîte de dialogue de la page
  host.addEventListener('pointerdown', (e) => {
    const node = e.target instanceof Element ? e.target : null;
    if (!node) return;
    const id = windowOf(node);
    // À côté de la modale : un voile, ou la barre et le bord de celles où elle est, qui ne répondent plus.
    if (node.classList.contains('fw-veil') || (path.has(id) && id !== [...path][0])) {
      e.preventDefault();
      recall();
      return;
    }
    raise(id || mine);
    if (!id || id === mine || e.button !== 0) return;
    const { box, it } = entries.get(id);
    const grip = node.closest('.fw-grip');
    const bar = node.closest('.fd-popup-bar');
    if ((!grip && !bar) || node.closest('.fd-popup-close')) return;
    e.preventDefault();   // le clavier reste où il est dans la fenêtre,
    enter(id);
    const has = windowOf(document.activeElement);
    if (has && has !== front) raise(has);   // … ou dans une qu'elle contient : celle-ci reste devant
    if (grip) {
      const from = popupFrame({ ...it.item, ...sizes.get(id) });
      follow(e, (dx, dy) => {
        const side = grip.dataset.side;
        sizes.set(id, { w: side === 's' ? from.w : Math.max(LEAST_W, Math.round(from.w + dx)), h: side === 'e' ? from.h : Math.max(LEAST_H, Math.round(from.h + dy)) });
        fit(id);
        keepIn();
      });
    } else if (it.item.movable !== false) {
      const from = { x: box.offsetLeft, y: box.offsetTop };
      follow(e, (dx, dy) => moveTo(id, from.x + dx, from.y + dy));
    }
  }, true);
  host.addEventListener('click', (e) => {
    const close = e.target instanceof Element ? e.target.closest('.fd-popup-close') : null;
    if (close) ask(windowOf(close), false, true);
  });
  // Le clavier va dans une fenêtre : elle passe devant.
  host.addEventListener('focusin', (e) => {
    const id = windowOf(e.target) || mine;
    for (let k = id; k; k = above(k)) last.set(k, e.target);
    if (!id) last.set(id, e.target);
    if (id !== front) raise(id);
  });
  // Tab reste dans la fenêtre où est le clavier, comme il reste dans une vraie ; un tableur s'en sert pour lui.
  host.addEventListener('keydown', (e) => {
    if (e.key !== 'Tab' || e.defaultPrevented || e.ctrlKey || e.altKey || e.metaKey || !here().some((id) => !boxOf(id).hidden)) return;
    const id = windowOf(e.target);
    const stops = tabStops().filter((n) => host.contains(n) && windowOf(n) === id);
    const at = stops.indexOf(document.activeElement);
    const next = stops[at < 0 ? (e.shiftKey ? stops.length - 1 : 0) : (at + (e.shiftKey ? -1 : 1) + stops.length) % stops.length];
    e.preventDefault();
    next?.focus();
    if (next?.tagName === 'INPUT') next.select?.();   // comme le fait le navigateur
  });
  window.addEventListener('resize', keepIn);

  return {
    lifted, windowOf, enter, arrange,
    item: (id) => entries.get(id)?.it.item || {},
    shows: (id) => !!known?.includes(id),
    // Le diagramme a fini : cet élément ne se règle plus, même rendu par une modale qui s'en va.
    freeze(node) {
      if (stilled.has(node)) stilled.set(node, true);
      node.inert = true;
    },
    // La boîte d'une fenêtre vient d'être dessinée : où elle va (popupIn, drawView et fillSheet). Rien : elle n'est pas de
    // cette page.
    popupIn(it, els) {
      const id = it.item.id;
      const e = els.get(it.key);
      entries.set(id, e);
      names.set(e.box, id);
      if (id === mine) return o.sheet;
      const up = above(id);
      if (up) return holdOf([...els.values()].find((x) => x.it.item?.id === up && x.it.decor === it.decor)?.box || layer);
      return parents.get(id) === POPUP_MAIN || lifted.has(id) ? layer : null;
    },
    // Toutes sont dessinées, et chacune à sa place dans la page.
    begin() {
      for (const id of entries.keys()) take(id);
    },
    // Une indépendante que le navigateur n'a pas ouverte : elle s'affiche dans la page.
    lift(id) {
      if (lifted.has(id)) return;
      lifted.add(id);
      const box = boxOf(id);
      if (!box || mine) return;
      layer.append(box);
      o.lifted?.(box);
    },
    // Passe devant les autres de la page.
    front(id) {
      raise(id);
      enter(id);
    },
    // Le diagramme vient d'écrire ce réglage à cette fenêtre : sa place, sa taille. Les autres se voient sur sa boîte.
    wrote(id, key) {
      const e = entries.get(id);
      if (!e) return;
      const item = e.it.item;
      if (key === 'w' || key === 'h') sizes.set(id, { ...sizes.get(id), [key]: item[key] });
      if (id === mine) {
        o.own?.(key, item);
        return;
      }
      if (!e.box.isConnected) return;
      fit(id);
      if (placed.has(id)) moveTo(id, key === 'x' && Number.isFinite(item.x) ? item.x : undefined, key === 'y' && Number.isFinite(item.y) ? item.y : undefined);
      keepIn();
    },
  };
}

// ------------------------------------------------------------------------------------------------------------------
// Dans la page principale : toutes les fenêtres
// ------------------------------------------------------------------------------------------------------------------

function newBook(o) {
  const { parents } = o;
  const open = new Set();      // les fenêtres ouvertes, de la plus ancienne à la dernière
  const asked = new Map();     // ce qu'on a demandé au programme pour l'une : { version (où il le sait), late (ce qu'il en a dit avant) }
  const real = new Map();      // les vraies fenêtres : nom -> { handle, page (ce que donne sa page en arrivant), calls (ce qu'elle a manqué) }
  const seats = new Map();     // où l'utilisateur les a laissées : { x, y (à l'écran), w, h (leur contenu), wide, tall (elles, avec leur barre et leurs bords) }
  const wipes = new Map();     // la dernière fois que le diagramme a effacé chaque graphe : une page qui arrive ne le sait pas
  const notes = new Map();     // les notifications du programme : numéro -> la page qui la montre
  let dialog = null;           // la boîte de dialogue que le programme attend qu'on referme
  let where = null;            // la page qui la montre ; null : il n'y en a pas
  let active = '';             // la page qui a le clavier, ou qui l'a eu la dernière
  let screen = null;           // l'écran que montre la fenêtre principale : { current, free }
  let leaving = false;
  let over = false;            // le diagramme a fini : plus aucune modale ne retient les autres
  let told = '';               // ce que les pages savent déjà

  const page = newArranger(o, ask, recall);
  const above = (id) => (parents.get(id) && parents.get(id) !== POPUP_MAIN ? parents.get(id) : '');
  // La voit-on ? Ouverte, comme toutes celles dont elle dépend.
  const seen = (id) => {
    for (let k = id; k; k = above(k)) if (!open.has(k)) return false;
    return true;
  };
  // La page où elle s'affiche : le nom d'une vraie fenêtre ; '' : la principale.
  const pageOf = (id) => {
    const root = rootOf(parents, id);
    return root && !page.lifted.has(root) ? root : '';
  };
  const now = () => {
    const shown = [...open].filter(seen);
    const modal = over ? '' : shown.filter((id) => page.item(id).modal === true).pop() || '';
    return { shown, modal, where: modal ? pageOf(modal) : '', host: where, screen };
  };

  const pages = (f) => {
    for (const r of real.values()) if (r.page) trying(() => f(r.page));
  };
  function settle() {
    for (const id of parents.keys()) {
      if (rootOf(parents, id) !== id || page.lifted.has(id)) continue;
      const r = real.get(id);
      if (open.has(id) && !r) part(id);
      else if (!open.has(id) && r) {
        drop(id);
        trying(() => r.handle.close());
      }
    }
    const view = now();
    const text = JSON.stringify([view, [...page.lifted]]);
    if (text === told) return;
    told = text;
    page.arrange(view);
    pages((p) => p.arrange(view));
  }
  // Ouvre une vraie fenêtre ; sa page se mettra d'elle-même à sa taille et à sa place : la taille que le programme donne à
  // la sienne, en ouvrant le navigateur, vaut pour toutes celles qui s'ouvrent après.
  function part(id) {
    const { x, y, w, h: tall } = { ...page.item(id), ...popupFrame(page.item(id)), ...seats.get(id) };
    let handle = null;
    if (o.apart) {
      try {
        handle = window.open(o.address(id), 'filaire-' + id, `popup,width=${w},height=${tall}` + (Number.isFinite(x) && Number.isFinite(y) ? `,left=${x},top=${y}` : ''));
      } catch { /* pas de vraie fenêtre ici */ }
    }
    if (handle) real.set(id, { handle, page: null, calls: [...wipes.values()] });
    else page.lift(id);
  }
  // Une vraie fenêtre n'est plus là. La boîte de dialogue qu'elle montrait revient à la principale.
  function drop(id) {
    real.delete(id);
    if (active === id) active = '';
    if (where !== id) return;
    where = '';
    o.dialog(dialog);
  }
  // Rend celles que cela change : elle, et celles qui dépendent d'elle, qui se ferment avec elle.
  function put(id, on) {
    if (on === open.has(id)) return [];
    if (on) {
      open.add(id);
      return [id];
    }
    const under = (k) => k === id || (k !== '' && under(above(k)));
    const gone = [...open].filter(under);
    for (const k of gone) open.delete(k);
    return gone;
  }
  function bring(id) {
    if (!id || !seen(id)) return;
    const at = pageOf(id);
    const r = real.get(at);
    if (!r) page.front(id);
    else if (r.page) {       // sinon elle s'ouvre : elle est devant
      lead(at);
      trying(() => r.page.front(id));
    }
  }
  // Ce que l'utilisateur doit refermer d'abord passe devant : une boîte de dialogue du programme, une modale.
  function recall() {
    const { modal, where: at } = now();
    if (where === null) bring(modal);
    if (where !== null || (modal && !at)) lead(where || '');
  }
  // L'utilisateur l'ouvre, ou la ferme (shut : le diagramme l'apprend, par « fenêtre fermée »). Le programme l'apprend après la
  // page, qui le montre aussitôt.
  function ask(id, on, shut = false) {
    if (!parents.has(id)) return;
    const changed = put(id, on);
    settle();
    if (on) bring(id);
    if (on && !pageOf(id)) lead('');   // on l'ouvre d'une autre fenêtre : la principale, où elle est, passe devant
    if (!changed.length) return;
    // Le programme ferme lui aussi celles qui dépendent d'elle : ce qu'il en disait avant ne les rouvre pas.
    const waits = changed.map((k) => [k, { version: Infinity, late: null }]);
    for (const [k, mine] of waits) asked.set(k, mine);
    o.send({ id: `#${id}.shown`, value: on }).then((res) => {
      const version = res && res.ok && Number.isFinite(res.version) ? res.version : 0;
      let news = false;
      for (const [k, mine] of waits) {
        if (asked.get(k) !== mine) continue;
        mine.version = version;
        if (mine.late && mine.late.version >= version && put(k, mine.late.on).length) news = true;
      }
      if (news) settle();
    }).catch(() => { /* le programme n'est plus là */ });
    if (shut) o.shut(id);
  }
  // L'utilisateur a fermé une vraie fenêtre.
  function lost(id) {
    drop(id);
    ask(id, false, true);
  }
  // Elles se ferment avec la principale.
  function quit() {
    leaving = true;
    for (const r of real.values()) trying(() => r.handle.close());
  }

  // Une vraie fenêtre passe devant les autres ('' : la principale). La page où l'utilisateur vient d'agir s'en charge ; sans cela, le
  // navigateur refuse, et c'est le programme qui le fait, là où il le peut (lead). La principale a pour lui sa propre méthode.
  function lead(name) {
    const handle = name ? real.get(name)?.handle : window;
    const at = [[window, pull], ...[...real.values()].filter((r) => r.page).map((r) => [r.handle, r.page.pull])];
    const clicked = ([w]) => w !== handle && trying(() => w.navigator.userActivation?.isActive);
    const by = at.find(clicked)?.[1];
    if (by) trying(() => by(handle));
    if (by && by !== pull && name) trying(() => pull(handle));   // celle qui la met devant en devient l'ouvreuse : elle est à celle-ci
    if (!by && name) o.lead(trying(() => handle.document.title));
  }

  // Celles que montre cette page ('' : la principale), de toutes celles que dit l'état du programme. Chacune va dans la fenêtre qui
  // a le clavier quand elle arrive, comme une boîte de dialogue, et y reste.
  function notices(list, id = '') {
    const all = Array.isArray(list) ? list : [];
    for (const n of all) if (!notes.has(n.id)) notes.set(n.id, real.get(active)?.page ? active : '');
    for (const k of [...notes.keys()]) if (!all.some((n) => n.id === k)) notes.delete(k);
    return all.filter((n) => notes.get(n.id) === id);
  }

  const book = {
    ask,
    send: o.send,
    trace: (lengths) => o.trace(lengths),
    seat: (id) => seats.get(id) || null,
    // La page d'une vraie fenêtre arrive : p dit comment lui parler ({ arrange, state, front, away, pull }). Rend ce qu'elle a
    // manqué depuis qu'on l'ouvre, et où en sont les fenêtres ; rien : elle n'a pas à être là.
    join(id, p) {
      const r = real.get(id);
      if (!r || leaving) return null;
      r.page = p;
      return { calls: r.calls.splice(0), view: now() };
    },
    // Elle s'en va : fermée, ou rechargée. Le navigateur ne le dit qu'un instant après.
    left(id, seat) {
      const r = real.get(id);
      seats.set(id, seat);
      if (!r || leaving) return;
      r.page = null;
      r.calls = [...wipes.values()];
      const until = performance.now() + 600;
      const look = () => {
        if (real.get(id) !== r || r.page) return;
        if (r.handle.closed) lost(id);
        else if (performance.now() < until) soon(look);
      };
      soon(look);
    },
    // Elle a le clavier : les éléments des autres ne l'ont plus.
    active(id) {
      active = id;
      o.away(id !== '');
      for (const [k, r] of real) if (r.page) trying(() => r.page.away(k !== id));
    },
    recall,
    goTo: (to) => o.goTo?.(to),
  };
  window[BOOK] = book;
  window.name = window.name || 'filaire';
  if (o.full && [...parents.values()].includes('')) fillScreen();
  hasKeyboard(() => book.active(''));
  window.addEventListener('pagehide', quit);   // rechargée, elle les rouvrira : le programme sait lesquelles l'étaient

  return {
    ...page,
    ask, quit, notices,
    // Le programme dit si une fenêtre est ouverte ; settle() quand il a tout dit. Tant qu'il n'a pas dit avoir pris ce qu'on
    // vient de lui demander, ce qu'il en dit est plus ancien.
    say(id, on, version) {
      const mine = asked.get(id);
      if (!parents.has(id)) return;
      if (mine && !(version >= mine.version)) mine.late = { on, version };
      else put(id, on);
    },
    settle,
    front: bring,
    // Le diagramme déplace, retaille une fenêtre que l'utilisateur avait laissée ailleurs : c'est là qu'elle se rouvrira.
    wrote(id, key) {
      const seat = seats.get(id);
      if (seat && key in seat && Number.isFinite(page.item(id)[key])) {
        seat[key] = page.item(id)[key];
        delete seat[{ w: 'wide', h: 'tall' }[key]];
      }
      page.wrote(id, key);
    },
    // Un état du programme, que la page vient de s'appliquer : les autres le reçoivent.
    state(st) {
      const calls = Array.isArray(st.calls) ? st.calls : [];
      for (const c of calls) if (c.do === 'clear') wipes.set(c.id, c);
      for (const [id, r] of [...real]) {
        if (r.page) trying(() => r.page.state({ ...st, notices: notices(st.notices, id) }, where === id));
        else if (r.handle.closed) lost(id);
        else r.calls.push(...calls);
      }
    },
    // La boîte de dialogue que le programme attend qu'on referme, ou null : se montre-t-elle dans cette page ? Elle va dans la
    // fenêtre qui a le clavier, ou qui l'a eu la dernière : c'est là qu'on regarde. Les autres attendent.
    hosts(d) {
      const same = (d ? d.id : 0) === (dialog ? dialog.id : 0);
      dialog = d;
      if (!same) {
        where = d ? (real.get(active)?.page ? active : '') : null;
        settle();
      }
      return where === '';
    },
    // L'écran que montre la fenêtre principale vient de changer : { current, free }.
    screen(at) {
      screen = at;
      settle();
    },
    over() {
      over = true;
      settle();
    },
  };
}

// Agrandie, la fenêtre du programme l'est seule : l'option du navigateur agrandirait toutes celles qu'elle ouvre. Le programme
// s'en charge sous Windows (noteWindow, ihm_transport.cpp) ; ailleurs, elle prend d'elle-même toute la place. Le système met
// peut-être sa barre de titre au-dessus d'elle, qu'elle ne compte pas : ce qui passe alors le bas de l'écran se retire.
function fillScreen() {
  if (/Windows/.test(navigator.userAgent)) return;
  const s = window.screen;
  const top = s.availTop || 0;
  const fit = () => {
    const over = window.screenY + window.outerHeight - top - s.availHeight;
    if (over > 0) trying(() => window.resizeTo(window.outerWidth, window.outerHeight - over));
  };
  window.addEventListener('resize', fit);
  setTimeout(() => window.removeEventListener('resize', fit), 1000);
  trying(() => window.moveTo(s.availLeft || 0, top));
  trying(() => window.resizeTo(s.availWidth, s.availHeight));
}

// ------------------------------------------------------------------------------------------------------------------
// Dans la page d'une autre fenêtre
// ------------------------------------------------------------------------------------------------------------------

function joinBook(o) {
  const book = trying(() => window.opener?.[BOOK]) || null;
  window[BOOK] = book;
  const ask = (id, on, shut) => book?.ask(id, on, shut);
  const page = newArranger(o, ask, () => book?.recall());
  const seat = trying(() => book?.seat(o.mine)) || null;
  o.stand(seat);       // au plus tôt : elle s'est peut-être ouverte à la taille de celle du programme
  let early = [];      // les états venus avant que la page ait lu le sien
  let since = 0;       // la version du dernier qu'elle connaît
  let latest = null;   // où en sont les fenêtres
  const arrange = (view) => {
    latest = view;
    if (early) return;
    page.arrange(view);
    if (view.screen) o.screen?.(view.screen);
  };
  // Un état que passe la page principale : [état, montrer ici sa boîte de dialogue].
  const take = (st, here) => {
    if (early) early.push([st, here]);
    else if (st.version > since || st.done || st.error) {
      since = Math.max(since, st.version);
      o.take(st, here);
    }
  };
  hasKeyboard(() => book?.active(o.mine));
  // Où elle est quand elle s'en va. Fermée par la page principale, elle ne le sait plus au dernier moment : elle s'est déjà défaite
  // de sa barre de titre.
  const place = () => {
    const at = { x: window.screenX, y: window.screenY, w: window.innerWidth, h: window.innerHeight, wide: window.outerWidth, tall: window.outerHeight };
    // L'utilisateur n'y a pas touché : ce qu'on lui avait demandé (stood), et non ce qu'elle en dit.
    for (const keys of [['x', 'y'], ['wide', 'tall']])
      if (stood && keys.every((k) => Math.abs(at[k] - stood[k]) <= 3)) for (const k of keys) at[k] = stood[k];
    return at;
  };
  let last = null;
  window.addEventListener('beforeunload', () => {
    last = place();
  });
  window.addEventListener('pagehide', () => trying(() => window.opener?.[BOOK]?.left(o.mine, last || place())));
  return {
    ...page,
    ask,
    send: (message) => (book ? book.send(message) : Promise.reject(new Error('le programme n\'est plus là'))),
    trace: (lengths) => book?.trace(lengths),
    goTo: (to) => book?.goTo(to),
    // La page est dessinée : elle se fait connaître, lit tout ce que le programme sait (read() : son état complet), et suit. Un
    // ordre donné pendant qu'elle s'ouvrait est exécuté : on efface un graphe avant de lui donner ses écritures, puis le reste.
    async start(read) {
      const joined = book?.join(o.mine, { arrange, state: take, front: page.front, away: o.away, pull }) || null;
      if (!joined) {
        window.close();
        throw new Error('cette fenêtre s\'ouvre depuis celle du programme');
      }
      latest = joined.view;
      const st = await read();
      if (!st || !st.values) throw new Error('le programme ne répond pas');
      since = st.version;
      const held = early.filter(([x]) => x.version <= since);
      const next = early.filter(([x]) => x.version > since);
      early = null;
      const calls = [...joined.calls, ...held.flatMap(([x]) => x.calls || [])];
      o.take({ ...st, calls, notices: [] }, false);   // ses notifications sont déjà dans une autre fenêtre
      o.stand(seat);
      arrange(latest);
      page.enter(o.mine);
      if (document.hasFocus()) book.active(o.mine);
      for (const [x, here] of next) take(x, here);
    },
  };
}

// ------------------------------------------------------------------------------------------------------------------

// De quoi faire vivre les fenêtres d'une IHM, dans sa page (vue.js, ihm.js).
//
// o : { mine (la fenêtre que montre cette page ; '' : la principale), parents (parentsOf), zone (ce que la fenêtre montre) et
// sheet (la feuille qui y est), leave(nœud) (de quoi quitter ce qu'on cache : keepKeyboard), away(ailleurs) (une autre fenêtre du
// programme a pris le clavier, ou l'a rendu), changed(nom, ouverte) (on voit cette fenêtre, ou on ne la voit plus : facultatif) } ;
// et, dans la page principale : { apart (de vraies fenêtres sont possibles), full (elle s'ouvre agrandie), address(nom) (celle de
// la page d'une fenêtre), send(message) (un réglage, dans l'ordre : une promesse de sa réponse), shut(nom) (annoncer que
// l'utilisateur l'a fermée), lead(titre) (demander au programme de mettre devant celle qui a ce titre), dialog(d) (montrer cette
// boîte de dialogue), lifted(boîte) (une fenêtre s'affiche dans la page, faute de mieux), et, si les pages des autres s'en servent,
// goTo(écran) et trace({ variable : longueur }) (ce que trace l'une d'elles) } ; dans celle d'une autre fenêtre : { own(réglage,
// élément) (le diagramme vient de l'écrire à cette fenêtre), stand({ x, y, w, h }) (la mettre où l'utilisateur l'avait laissée ;
// rien : où disent ses réglages), take(état, montrer ici sa boîte de dialogue), screen({ current, free }) (l'écran que montre la
// principale ; facultatif) }.
export const startWindows = (o) => (o.mine ? joinBook(o) : newBook(o));

// Un bouton, un article de menu y mène : il ouvre une fenêtre, ou ferme celle où il est. windows : rien, si l'IHM n'a que la
// sienne ; quit() : ferme celle du programme.
export function goWindow(windows, to, node, quit) {
  if (to !== POPUP_CLOSE) {
    windows?.ask(to.slice(1), true);
    return;
  }
  const id = windows?.windowOf(node);
  if (id) windows.ask(id, false, true);
  else quit();
}

// Ce que la vraie fenêtre de cette page a autour de son contenu : sa barre de titre, ses bords. Retaillée, elle dit aussitôt sa
// taille nouvelle, et celle de son contenu un instant plus tard : mesuré entre les deux, il serait faux. Il vaut donc un moment.
let rim = null;
let rimUntil = 0;
// Ce qu'on a demandé la dernière fois pour elle : { x, y, wide, tall }. Sur un écran à 150 %, un navigateur arrondit au-dessus ce
// qu'on lui demande, puis ce qu'il en dit, à deux pixels près : redemandé d'après ce qu'elle dit, elle grandirait un peu chaque fois
// qu'on la rouvre.
let stood = null;
// Met la vraie fenêtre de cette page à la taille (w, h : son contenu) et à la place (x, y) que dit item ; au centre de l'écran,
// sans place. wide, tall : la taille qu'elle avait elle-même quand on l'a laissée, à reprendre telle quelle.
export function standWindow(item, { size = true, place = true } = {}) {
  const frame = popupFrame(item);
  if (!(window.outerWidth > 0)) return;   // à peine née, elle ne le sait pas encore : sa page le redemandera
  try {
    const now = performance.now();
    if (now > rimUntil) rim = { w: window.outerWidth - window.innerWidth, h: window.outerHeight - window.innerHeight };
    const wide = size ? item.wide || frame.w + rim.w : window.outerWidth;
    const tall = size ? item.tall || frame.h + rim.h : window.outerHeight;
    if (size) stood = { ...stood, wide, tall };
    if (wide !== window.outerWidth || tall !== window.outerHeight) {
      rimUntil = now + 1000;
      window.resizeTo(wide, tall);
    }
    if (!place) return;
    const s = window.screen;
    const x = Math.round(Number.isFinite(item.x) ? item.x : (s.availLeft || 0) + Math.max(0, (s.availWidth - wide) / 2));
    const y = Math.round(Number.isFinite(item.y) ? item.y : (s.availTop || 0) + Math.max(0, (s.availHeight - tall) / 2));
    stood = { ...stood, x, y };
    window.moveTo(x, y);
  } catch { /* la fenêtre garde sa taille et sa place */ }
}

