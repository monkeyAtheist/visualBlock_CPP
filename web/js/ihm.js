// ihm.js — la fenêtre d'un programme à IHM (0.61) : la face-avant de son VI principal, hors de l'éditeur.
//
// Le programme compilé sert cette page lui-même, sur 127.0.0.1, et l'ouvre dans une fenêtre d'application. Elle dessine la
// face-avant comme le fait l'éditeur (sheet.js, elements.js, graph.js, dialogbox.js : les mêmes modules), n'en montre que la zone que le
// VI a donnée à sa fenêtre, et la fait vivre : elle lit l'état du programme (/state), lui envoie les réglages des
// commandes (/set), montre ses boîtes de dialogue (/answer), et lui dit quand elle arrive (/hello) et quand elle s'en va
// (/bye) — c'est la fermeture de sa fenêtre qui arrête le programme. Quand un élément fait choisir un fichier, c'est lui aussi
// qui lit le disque pour elle (/files, /places, /browse : files.js) et lui donne la page d'un cadre web (/frame : webframe.js).
//
// Une face-avant peut avoir d'autres fenêtres (windows.js). Celle qui ne dépend d'aucune a cette même page, dont l'adresse dit
// laquelle montrer (« w ») : elle ne se présente pas au programme et ne lui demande pas son état, que lui passe la page principale.
//
// Ce qu'elle sait du VI est dans panel.json, écrit à la compilation : ses variables et leurs types, les éléments posés
// ou réglés, les types du projet, le titre et la zone de la fenêtre.

import { setNamedTypes } from './types.js';
import { newTrail, startTrail } from './plot.js';
import {
  sheetItems, fillSheet, rectOf, newLive, noteInput, sendInput, flushInputs, applyState, tracedOf, holdTabs, keepKeyboard, liveItem, knownOf, faceHolders, faceTargets, decorKey, shownOf, obey,
  isPopup, parentsOf, rootOf, windowsOf, popupTitle, propName,
} from './sheet.js';
import { programBox, newNotices } from './dialogbox.js';
import { listenGestures, postsInTurn } from './gestures.js';
import { startWindows, standWindow } from './windows.js';
import { pictureOf } from './elements.js';
import { choosePath, pathOfVariable, programDisk } from './files.js';
import { programFrames } from './webframe.js';
import { angleOf, boundsOf } from './decor.js';

const asked = new URLSearchParams(location.search);
const token = asked.get('t') || '';
// La fenêtre que montre cette page, l'identifiant de son décor ; '' : celle du programme.
const mine = asked.get('w') || '';
// Qui est cette page, pour le programme : il sait ainsi laquelle arrive, laquelle s'en va.
const page = Math.random().toString(36).slice(2, 12) + Date.now().toString(36);
// Elle numérote ce qu'elle lui dit de sa présence (bonjour, demande d'état, au revoir). Chaque message a sa liaison : parti
// avant un autre, il peut arriver après lui. Le rang dit au programme lequel est le dernier — sans quoi une demande d'état
// arrivée après l'au revoir ferait croire que la fenêtre est encore là.
let sent = 0;
// Elle s'en va : elle l'a dit, et ne demande plus rien. Un document qui se décharge vit encore un instant (surtout quand la
// page se recharge) : une demande d'état partie après son au revoir dirait au programme qu'elle est toujours là.
let departed = false;
const withToken = (path) => path + (path.includes('?') ? '&' : '?') + 't=' + encodeURIComponent(token);

async function request(path, body) {
  const res = await fetch(withToken(path), body === undefined ? { cache: 'no-store' } : { method: 'POST', body: JSON.stringify(body), cache: 'no-store' });
  return res.json();
}

// Les pixels d'une image du programme, by fois plus petite.
async function picture(id, by) {
  const res = await fetch(withToken(`/picture?id=${encodeURIComponent(id)}&k=${by}`), { cache: 'no-store' });
  return res.ok ? pictureOf(await res.arrayBuffer()) : null;
}

const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const disk = programDisk(request);
const frames = programFrames(request);

const zoneEl = document.getElementById('ihm-zone');
const sheet = document.getElementById('ihm-sheet');
const statusEl = document.getElementById('ihm-status');
let els = new Map();      // les éléments dessinés, que la fenêtre montre
let drawn = new Map();    // tous ceux de la feuille, dans l'ordre du dessin : ceux-là, et ceux qui sont hors de sa zone
let zoneBox = null;       // la zone de la feuille que la fenêtre montre : { x, y, w, h }
let leave = null;         // de quoi quitter ce qui n'est plus montré, ou qu'on grise : il rend ce qu'il tenait (keepKeyboard)
let windows = null;       // les autres fenêtres de la face-avant, si elle en a (windows.js)
let title = 'Programme';
let ended = false;        // le diagramme a fini
let leaving = false;      // la fenêtre se ferme

// ------------------------------------------------------------------------------------------------------------------
// La zone
// ------------------------------------------------------------------------------------------------------------------

// La zone dans la fenêtre (0.62). À sa taille : centrée quand la fenêtre est plus grande qu'elle (la feuille de style s'en
// charge). À l'échelle : agrandie ou réduite pour tenir dans la fenêtre, ses proportions gardées, et centrée ; les
// graphes se redessinent alors à cette échelle, pour rester nets.
let zoneSize = null;      // { w, h } : la zone, en pixels de la feuille
let scaled = false;       // la zone se met à l'échelle de la fenêtre

function placeZone() {
  if (!zoneSize || !scaled || !(window.innerWidth > 0 && window.innerHeight > 0)) return;
  const k = Math.max(0.05, Math.min(window.innerWidth / zoneSize.w, window.innerHeight / zoneSize.h, 40));
  const dx = Math.max(0, (window.innerWidth - zoneSize.w * k) / 2);
  const dy = Math.max(0, (window.innerHeight - zoneSize.h * k) / 2);
  zoneEl.style.transform = `translate(${dx}px, ${dy}px) scale(${k})`;
  zoneEl.dataset.scale = String(Number(k.toFixed(4)));
  // Les boîtes de dialogue suivent une zone agrandie, sans jamais sortir de la fenêtre (une boîte courte fait dans les
  // trois cents pixels de haut) ; une zone réduite les laisse à leur taille : elles doivent rester lisibles.
  const boxes = k > 1 ? Math.max(1, Math.min(k, (window.innerHeight - 32) / 320)) : 1;
  document.body.style.setProperty('--ihm-boxes', String(Number(boxes.toFixed(4))));
  for (const g of zoneEl.querySelectorAll('.fg')) g.dispatchEvent(new Event('fl-redraw'));
}

// Ce qui est tout entier hors de la zone reste pour le labo : la fenêtre ne le dessine pas, et la touche Tab n'y va pas.
// Un élément que le diagramme déplace ou retaille (le nœud « Propriétés », format 47) peut y entrer, ou en sortir : il
// est alors remis dans la feuille, à son rang, ou retiré. Ce qui est posé dans un panneau, dans des onglets, suit son
// conteneur : sa place se compte de lui, et il est dans la fenêtre s'il y est — coupé à son bord, comme partout. Une autre
// fenêtre n'en est pas (windows.js).
// keys : les éléments à revoir ; rien : tous. refresh(élément) : rhabille un élément qu'on remet, de ce qu'il a manqué
// tant qu'il n'était pas montré.
function cull(keys = null, refresh = null) {
  if (!zoneBox) return;
  const z = zoneBox;
  const order = [...drawn.keys()];
  for (const key of keys || order) {
    const e = drawn.get(key);
    if (!e || isPopup(e.it.decor) || e.box.parentElement?.closest('.face-item')) continue;
    const was = e.box.isConnected;
    if (!was) {
      // Remis à son rang, le temps au moins de le mesurer : devant le premier de ceux qui le suivent et qu'on montre.
      const next = order.slice(order.indexOf(key) + 1).map((k) => drawn.get(k)).find((x) => x.box.parentNode === sheet);
      sheet.insertBefore(e.box, next ? next.box : null);
      for (const x of drawn.values()) {
        if (e.box.contains(x.box)) refresh?.(x);   // lui, et ce qu'il contient
      }
    }
    const r = boundsOf(rectOf(e.box), angleOf(e.it));
    if (r.x < z.x + z.w && r.y < z.y + z.h && r.x + r.w > z.x && r.y + r.h > z.y) continue;
    if (was) leave?.(e.box);
    e.box.remove();
  }
  els = new Map([...drawn].filter(([, e]) => e.box.isConnected));
}

// Ne montre de la feuille que la zone donnée à la fenêtre, et met la fenêtre à sa taille — sauf si elle s'est ouverte
// agrandie ou en plein écran (start), ce que cela déferait. Une autre fenêtre que celle du programme se met d'elle-même à la
// sienne (standWindow).
function setZone(zone) {
  const z = zone && zone.w > 0 && zone.h > 0 ? zone : { x: 0, y: 0, w: window.innerWidth, h: window.innerHeight };
  zoneSize = { w: z.w, h: z.h };
  zoneEl.style.width = z.w + 'px';
  zoneEl.style.height = z.h + 'px';
  const least = mine ? '100%' : '0';   // une autre fenêtre, agrandie, est remplie
  Object.assign(sheet.style, { left: -z.x + 'px', top: -z.y + 'px', minWidth: least, minHeight: least, width: z.x + z.w + 'px', height: z.y + z.h + 'px' });
  zoneBox = z;
  placeZone();
}
function showZone(zone, start, fit) {
  scaled = fit === 'scale';
  document.body.classList.toggle('fit', scaled);
  setZone(zone);
  cull();
  window.addEventListener('resize', placeZone);
  if (mine) return;
  const z = zoneBox;
  // La fenêtre à la taille de la zone, au pixel près : une fenêtre d'application se laisse redimensionner par sa page ;
  // un onglet ordinaire, non, et rien ne se passe.
  const dw = z.w - window.innerWidth;
  const dh = z.h - window.innerHeight;
  if ((dw || dh) && start !== 'maximized' && start !== 'fullscreen') {
    try {
      window.resizeTo(window.outerWidth + dw, window.outerHeight + dh);
    } catch { /* la fenêtre garde sa taille */ }
  }
}

// ------------------------------------------------------------------------------------------------------------------
// Ce que la fenêtre dit du programme
// ------------------------------------------------------------------------------------------------------------------

// Une ligne en bas de la fenêtre ; un clic l'efface.
function say(text, bad = false) {
  statusEl.textContent = text;
  statusEl.classList.toggle('bad', bad);
  statusEl.hidden = !text;
}
statusEl.addEventListener('click', () => say(''));

// Ferme la fenêtre. Un onglet ordinaire ne se laisse pas fermer par sa page : elle dit alors qu'on peut le faire.
function closeWindow(why) {
  if (leaving) return;
  leaving = true;
  windows?.quit();
  window.close();
  setTimeout(() => say(`${why} Vous pouvez fermer cette fenêtre.`), 400);
}

// ------------------------------------------------------------------------------------------------------------------
// Les boîtes de dialogue
// ------------------------------------------------------------------------------------------------------------------

let shownId = 0;       // la boîte montrée, ou la dernière à laquelle on a répondu
let box = null;        // celle qui est ouverte

function closeBox() {
  if (box) box.close();
  box = null;
}

// Montre la boîte que le programme attend qu'on referme, ou retire celle qui n'a plus lieu d'être.
function showDialog(d) {
  if (!d) {
    if (shownId) closeBox();
    shownId = 0;
    return;
  }
  if (d.id === shownId) return;   // déjà montrée, ou déjà répondue : le programme n'a pas encore lu la réponse
  shownId = d.id;
  closeBox();
  box = programBox(document.body, d, (reply) => {
    box = null;
    request('/answer', { id: d.id, ...reply }).catch(() => { /* le programme n'est plus là */ });
  }, { behind: zoneEl, picture });
}

// Ses notifications : fermée par l'utilisateur, le programme n'en parle plus.
const notices = newNotices(document.body, (id) => {
  request('/answer', { notice: id }).catch(() => { /* le programme n'est plus là */ });
});

// L'erreur que rien n'a attrapée : le programme s'est arrêté dessus, et sa fenêtre reste pour la dire.
function showError(text) {
  say('Le programme s\'est arrêté sur une erreur', true);
  closeBox();
  box = programBox(document.body, {
    kind: 'popup', nature: 'error', title: 'Le programme s\'est arrêté sur une erreur', text, buttons: ['Fermer la fenêtre', 'Voir la face-avant'], cancel: true,
  }, ({ button }) => {
    box = null;
    if (button === 0) closeWindow('Le programme s\'est arrêté sur une erreur.');
  }, { behind: zoneEl, cls: 'prog-error' });
}

// ------------------------------------------------------------------------------------------------------------------
// La vie de la fenêtre
// ------------------------------------------------------------------------------------------------------------------

// Le diagramme a fini : ses indicateurs gardent leurs dernières valeurs, ses commandes ne sont plus lues.
function end(st) {
  ended = true;
  document.body.classList.add('ended');
  for (const e of drawn.values()) {
    if (!e.it.control) continue;
    if (windows) windows.freeze(e.box);
    else e.box.inert = true;
  }
  holdTabs(drawn, false);   // le diagramme ne tient plus les barres d'onglets : on passe de l'un à l'autre pour lire ses résultats
  if (mine) return;         // celle du programme le dit
  document.title = `${title} — terminé`;
  windows?.over();
  if (st.error) showError(st.error);
  else if (!st.closing) say(st.code === 0 ? 'Programme terminé' : `Programme terminé (code ${st.code})`, st.code !== 0);
}

async function start() {
  const panel = await (await fetch('/panel.json', { cache: 'no-store' })).json();
  const placed = Array.isArray(panel.items) ? panel.items : [];
  // Ses autres fenêtres, et celle dont dépend chacune ; own : celle que montre cette page, si ce n'est pas celle du programme.
  const parents = parentsOf(placed);
  const own = mine ? placed.find((item) => isPopup(item.kind) && item.id === mine) : null;
  if (mine && !own) throw new Error(`elle n'a pas de fenêtre « ${mine} »`);
  title = own ? popupTitle(own) : panel.title || 'Programme';
  document.title = title;
  const types = Array.isArray(panel.types) ? panel.types : [];
  setNamedTypes(() => types);
  const fields = (name) => types.find((t) => t.name === name)?.fields || [];
  // « globals » : les variables globales du projet posées sur la face-avant, leur type résolu par le programme.
  const every = sheetItems(Array.isArray(panel.variables) ? panel.variables : [], placed, (v) => v.type, fields, Array.isArray(panel.globals) ? panel.globals : []);
  // La page d'une autre fenêtre ne dessine que ce qui est dans elle, et sait le reste : ses onglets peuvent suivre une variable posée
  // ailleurs. Celle du programme les dessine toutes : une fenêtre que le navigateur n'ouvre pas s'affiche dans elle.
  const at = windowsOf(every.map((it) => ({ id: it.key, kind: it.decor })), faceHolders(every));
  const pageOf = (it) => rootOf(parents, isPopup(it.decor) ? it.item.id : (at.get(it.key) || '').slice(2));
  const items = mine ? every.map((it) => (pageOf(it) === mine ? it : { ...it, hidden: true })) : every;
  const live = newLive();
  // Ce que l'utilisateur fait d'un élément sans rien y régler, un clic, une touche : ce que le programme en attend lui est
  // annoncé, après les réglages qui sont en route.
  const posts = postsInTurn();
  const post = (message) => posts.post(() => (mine ? windows.send(message) : request('/set', message)));
  const gestures = listenGestures({
    zone: () => zoneEl, targetsOf: (key) => faceTargets(key, items), keyOf: decorKey, settled: posts.settled, send: post, root: mine ? decorKey(mine) : '',
  });
  // dressed : le diagramme vient d'écrire un réglage à ces éléments (le nœud « Propriétés »), ou l'un d'eux suit une valeur ; il a
  // pu entrer dans la zone, ou en sortir. Celui qui y entre n'a rien reçu tant qu'il n'était pas montré : il est rhabillé.
  const refresh = (e) => e.redress(liveItem(live, items.find((it) => it.key === e.it.key) || e.it, knownOf(live, items, fields)));
  const ctx = {
    fields, post, els: () => els, drawn: () => drawn, items: () => items,
    dressed: (keys) => cull(keys, refresh),
    wrote: (it, key) => {
      if (isPopup(it.decor)) windows.wrote(it.item.id, key);
    },
  };
  let held = [];        // ce que le diagramme fait faire à un élément, et qui attend la fin d'une boîte de dialogue
  let seated = false;   // cette autre fenêtre a pris sa place à l'écran
  if (parents.size) {
    windows = startWindows({
      mine, parents, zone: zoneEl, sheet,
      leave: (node) => leave(node),
      away: gestures.away,
      // Dans la page du programme.
      apart: panel.start !== 'fullscreen',
      full: panel.start === 'maximized',
      address: (id) => withToken('/?w=' + encodeURIComponent(id)),
      send: post,
      shut: (id) => gestures.shut(decorKey(id)),
      lead: (text) => request('/front', { title: text }).catch(() => { /* le programme n'est plus là */ }),
      dialog: showDialog,
      lifted: (node) => {
        for (const e of drawn.values()) if (node.contains(e.box)) refresh(e);
        cull([]);
      },
      // Dans celle d'une autre.
      own: (key, item) => {
        if (key === 'text') document.title = popupTitle(item);
        if (key === 'w' || key === 'h') setZone({ x: 0, y: 0, w: item.w > 0 ? item.w : zoneSize.w, h: item.h > 0 ? item.h : zoneSize.h });
        if (seated && 'xywh'.includes(key)) standWindow(item, { size: 'wh'.includes(key), place: 'xy'.includes(key) });
      },
      stand: (seat) => standWindow(seat || windows?.item(mine) || own),
      take: (st, here) => take(st, here),
    });
  }
  let online = false;   // le programme a répondu : un réglage lui part aussitôt
  // Un onglet qu'on quitte, un élément que le diagramme grise rend le clavier, et Tab repart du début de ce que la
  // fenêtre montre.
  leave = keepKeyboard();
  els = fillSheet(sheet, items, {
    live, fields, editing: false, idle: true,
    onInput: (it, message) => {
      if (ended) return;
      noteInput(live, it, message, ctx);
      if (online) sendInput(live, it, message, ctx);
    },
    onGesture: (it, event, cells) => gestures.tell(event, it.key, cells),
    picture: (it, by) => picture(it.v.id, by),
    pathOf: (it) => pathOfVariable(it.v),
    browse: (it, value, wish) => choosePath(disk, wish, value).catch((err) => {
      say(err.message, true);
      return null;
    }),
    disk,
    frames,
    leave,
    popupIn: (it, table) => windows.popupIn(it, table),
  });
  drawn = new Map(els);
  document.body.classList.toggle('apart', !!mine);
  showZone(own ? { x: 0, y: 0, w: own.w > 0 ? own.w : 320, h: own.h > 0 ? own.h : 240 } : panel.zone, panel.start, panel.fit);
  windows?.begin();
  // Le diagramme tourne : lui seul change l'onglet de ceux dont la variable est un indicateur.
  holdTabs(drawn, true);

  // Les graphes déroulants : le programme garde chaque écriture de leurs indicateurs, et la page le lui demande en arrivant.
  const traced = tracedOf(items, fields);
  live.faceTraced = traced;
  for (const id of Object.keys(traced)) {
    live.faceTrails.set(id, newTrail());
    startTrail(live.faceTrails.get(id));
  }

  // Un état du programme, tout entier. here : c'est dans cette fenêtre que se montre sa boîte de dialogue.
  function take(st, here) {
    applyState(live, st.values, st.version, st.trails, ctx, st.calls);
    if (!online) {
      online = true;
      flushInputs(live, ctx);   // ce qu'on a réglé avant sa première réponse
      gestures.hear(st.hears);
    }
    if (!st.error || !ended) showDialog((here && st.dialog) || null);
    notices.show(windows && !mine ? windows.notices(st.notices) : st.notices);
    // Les fenêtres d'abord : un élément de celle qu'on ouvre peut prendre le clavier.
    if (windows && !mine) {
      for (const [id, wire] of Object.entries(st.values)) {
        const name = propName(id);
        if (name?.key === 'shown' && name.element) windows.say(name.element, wire === true, st.version);
      }
      windows.settle();
      for (const c of st.calls || []) if (c.do === 'front') windows.front(c.id.slice(1));
    }
    held = obey([...held, ...(st.calls || [])], (id) => shownOf(id, items, els), !!box || (!here && !!st.dialog));
    if (st.done && !ended) {
      gestures.hear({});        // le diagramme n'attend plus rien
      end(st);
    }
  }
  if (mine) {
    window.addEventListener('pageshow', (e) => {
      if (e.persisted) location.reload();
    });
    await windows.start(() => request('/state?since=0'));
    seated = true;
    return;
  }

  // L'au revoir se prépare avant le bonjour : une fenêtre fermée à peine ouverte le dit aussi.
  window.addEventListener('pagehide', () => {
    departed = true;
    navigator.sendBeacon(withToken('/bye'), JSON.stringify({ page, n: sent++ }));
  });
  // Remise telle quelle par le navigateur (il l'avait gardée de côté) : elle a dit au revoir, elle repart de zéro.
  window.addEventListener('pageshow', (e) => {
    if (e.persisted) location.reload();
  });
  await request('/hello', { page, n: sent++, traced, dialogs: true });

  let since = 0;
  let missed = 0;
  for (;;) {
    if (departed) return;
    let st = null;
    try {
      st = await request(`/state?since=${since}&page=${page}&n=${sent++}`);
    } catch { /* le programme ne répond pas */ }
    if (departed) return;
    if (!st || !st.values) {
      // Deux demandes sans réponse : le programme n'est plus là, sa fenêtre non plus.
      if (++missed >= 2) {
        closeBox();
        closeWindow(ended ? 'Le programme a fini.' : 'Le programme s\'est arrêté.');
        return;
      }
      await pause(300);
      continue;
    }
    missed = 0;
    since = st.version;
    take(st, !windows || windows.hosts(st.dialog || null));
    windows?.state(st);
    if (st.closing) closeWindow(st.done ? 'Le programme a fini.' : 'Le programme ferme cette fenêtre.');
  }
}

// Le menu du navigateur (Précédent, Actualiser, Inspecter) n'a rien à faire dans la fenêtre d'un programme ; un champ de
// saisie garde le sien, pour copier et coller.
document.addEventListener('contextmenu', (e) => {
  if (!e.target.closest('input, textarea')) e.preventDefault();
});

start().catch((err) => {
  say('La face-avant du programme ne s\'affiche pas : ' + (err && err.message ? err.message : err), true);
});
