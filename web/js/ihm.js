// ihm.js — la fenêtre d'un programme à IHM (0.61) : la face-avant de son VI principal, hors de l'éditeur.
//
// Le programme compilé sert cette page lui-même, sur 127.0.0.1, et l'ouvre dans une fenêtre d'application. Elle dessine la
// face-avant comme le fait l'éditeur (sheet.js, elements.js, graph.js, dialogbox.js : les mêmes modules), n'en montre que la zone que le
// VI a donnée à sa fenêtre, et la fait vivre : elle lit l'état du programme (/state), lui envoie les réglages des
// commandes (/set), montre ses boîtes de dialogue (/answer), et lui dit quand elle arrive (/hello) et quand elle s'en va
// (/bye) — c'est la fermeture de sa fenêtre qui arrête le programme.
//
// Ce qu'elle sait du VI est dans panel.json, écrit à la compilation : ses variables et leurs types, les éléments posés
// ou réglés, les types du projet, le titre et la zone de la fenêtre.

import { setNamedTypes } from './types.js';
import { newTrail, startTrail } from './plot.js';
import { sheetItems, fillSheet, rectOf, newLive, noteInput, sendInput, flushInputs, applyState, tracedOf, holdTabs, keepKeyboard, liveItem, faceTargets, decorKey, shownOf, obey } from './sheet.js';
import { openBox, programBox } from './dialogbox.js';
import { listenGestures, postsInTurn } from './gestures.js';
import { pictureOf } from './elements.js';

const token = new URLSearchParams(location.search).get('t') || '';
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

const zoneEl = document.getElementById('ihm-zone');
const sheet = document.getElementById('ihm-sheet');
const statusEl = document.getElementById('ihm-status');
let els = new Map();      // les éléments dessinés, que la fenêtre montre
let drawn = new Map();    // tous ceux de la feuille, dans l'ordre du dessin : ceux-là, et ceux qui sont hors de sa zone
let zoneBox = null;       // la zone de la feuille que la fenêtre montre : { x, y, w, h }
let leave = null;         // de quoi quitter ce qui n'est plus montré, ou qu'on grise : il rend ce qu'il tenait (keepKeyboard)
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
// conteneur : sa place se compte de lui, et il est dans la fenêtre s'il y est — coupé à son bord, comme partout.
// keys : les éléments à revoir ; rien : tous. refresh(élément) : rhabille un élément qu'on remet, de ce qu'il a manqué
// tant qu'il n'était pas montré.
function cull(keys = null, refresh = null) {
  if (!zoneBox) return;
  const z = zoneBox;
  const order = [...drawn.keys()];
  for (const key of keys || order) {
    const e = drawn.get(key);
    if (!e || e.box.parentElement?.closest('.face-item')) continue;
    const was = e.box.isConnected;
    if (!was) {
      // Remis à son rang, le temps au moins de le mesurer : devant le premier de ceux qui le suivent et qu'on montre.
      const next = order.slice(order.indexOf(key) + 1).map((k) => drawn.get(k)).find((x) => x.box.parentNode === sheet);
      sheet.insertBefore(e.box, next ? next.box : null);
      for (const x of drawn.values()) {
        if (e.box.contains(x.box)) refresh?.(x);   // lui, et ce qu'il contient
      }
    }
    const r = rectOf(e.box);
    if (r.x < z.x + z.w && r.y < z.y + z.h && r.x + r.w > z.x && r.y + r.h > z.y) continue;
    if (was) leave?.(e.box);
    e.box.remove();
  }
  els = new Map([...drawn].filter(([, e]) => e.box.isConnected));
}

// Ne montre de la feuille que la zone donnée à la fenêtre, et met la fenêtre à sa taille — sauf si elle s'est ouverte
// agrandie ou en plein écran (start), ce que cela déferait.
function showZone(zone, start, fit) {
  const z = zone && zone.w > 0 && zone.h > 0 ? zone : { x: 0, y: 0, w: window.innerWidth, h: window.innerHeight };
  zoneSize = { w: z.w, h: z.h };
  scaled = fit === 'scale';
  document.body.classList.toggle('fit', scaled);
  zoneEl.style.width = z.w + 'px';
  zoneEl.style.height = z.h + 'px';
  Object.assign(sheet.style, { left: -z.x + 'px', top: -z.y + 'px', minWidth: '0', minHeight: '0', width: z.x + z.w + 'px', height: z.y + z.h + 'px' });
  zoneBox = z;
  cull();
  // La fenêtre à la taille de la zone, au pixel près : une fenêtre d'application se laisse redimensionner par sa page ;
  // un onglet ordinaire, non, et rien ne se passe.
  const dw = z.w - window.innerWidth;
  const dh = z.h - window.innerHeight;
  if ((dw || dh) && start !== 'maximized' && start !== 'fullscreen') {
    try {
      window.resizeTo(window.outerWidth + dw, window.outerHeight + dh);
    } catch { /* la fenêtre garde sa taille */ }
  }
  placeZone();
  window.addEventListener('resize', placeZone);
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
  box = programBox(document.body, d, (button, text) => {
    box = null;
    request('/answer', { id: d.id, button, text }).catch(() => { /* le programme n'est plus là */ });
  }, zoneEl);
}

// L'erreur que rien n'a attrapée : le programme s'est arrêté dessus, et sa fenêtre reste pour la dire.
function showError(text) {
  say('Le programme s\'est arrêté sur une erreur', true);
  closeBox();
  box = openBox(document.body, {
    cls: 'prog-error', heading: 'Le programme s\'est arrêté sur une erreur', text,
    buttons: [['Fermer la fenêtre', () => closeWindow('Le programme s\'est arrêté sur une erreur.')], ['Voir la face-avant', closeBox]],
    escape: closeBox,
    behind: zoneEl,
  });
}

// ------------------------------------------------------------------------------------------------------------------
// La vie de la fenêtre
// ------------------------------------------------------------------------------------------------------------------

// Le diagramme a fini : ses indicateurs gardent leurs dernières valeurs, ses commandes ne sont plus lues.
function end(st) {
  ended = true;
  document.body.classList.add('ended');
  document.title = `${title} — terminé`;
  for (const e of drawn.values()) {
    if (e.it.control) e.box.inert = true;
  }
  holdTabs(drawn, false);   // le diagramme ne tient plus les barres d'onglets : on passe de l'un à l'autre pour lire ses résultats
  if (st.error) showError(st.error);
  else if (!st.closing) say(st.code === 0 ? 'Programme terminé' : `Programme terminé (code ${st.code})`, st.code !== 0);
}

async function start() {
  const panel = await (await fetch('/panel.json', { cache: 'no-store' })).json();
  title = panel.title || 'Programme';
  document.title = title;
  const types = Array.isArray(panel.types) ? panel.types : [];
  setNamedTypes(() => types);
  const fields = (name) => types.find((t) => t.name === name)?.fields || [];
  // « globals » : les variables globales du projet posées sur la face-avant, leur type résolu par le programme.
  const items = sheetItems(Array.isArray(panel.variables) ? panel.variables : [], Array.isArray(panel.items) ? panel.items : [], (v) => v.type, fields,
    Array.isArray(panel.globals) ? panel.globals : []);
  const live = newLive();
  // Ce que l'utilisateur fait d'un élément sans rien y régler, un clic, une touche : ce que le programme en attend lui est
  // annoncé, après les réglages qui sont en route.
  const posts = postsInTurn();
  const post = (message) => posts.post(() => request('/set', message));
  const gestures = listenGestures({ zone: () => zoneEl, targetsOf: (key) => faceTargets(key, items), keyOf: decorKey, settled: posts.settled, send: post });
  // dressed : le diagramme vient d'écrire un réglage à ces éléments (le nœud « Propriétés ») ; l'un d'eux a pu entrer
  // dans la zone, ou en sortir. Celui qui y entre n'a rien reçu tant qu'il n'était pas montré : il est rhabillé.
  const ctx = {
    fields, post, els: () => els, drawn: () => drawn, items: () => items,
    dressed: (keys) => cull(keys, (e) => e.redress(liveItem(live, items.find((it) => it.key === e.it.key) || e.it))),
  };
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
    onGesture: (it, event, at) => gestures.tell(event, it.key, at),
    picture: (it, by) => picture(it.v.id, by),
    leave,
  });
  drawn = new Map(els);
  showZone(panel.zone, panel.start, panel.fit);
  // Le diagramme tourne : lui seul change l'onglet de ceux dont la variable est un indicateur.
  holdTabs(drawn, true);

  // Les graphes déroulants : le programme garde chaque écriture de leurs indicateurs, et la page le lui demande en arrivant.
  const traced = tracedOf(items, fields);
  live.faceTraced = traced;
  for (const id of Object.keys(traced)) {
    live.faceTrails.set(id, newTrail());
    startTrail(live.faceTrails.get(id));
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
  let held = [];      // ce que le diagramme fait faire à un élément, et qui attend la fin d'une boîte de dialogue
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
    applyState(live, st.values, st.version, st.trails, ctx, st.calls);
    if (!online) {
      online = true;
      flushInputs(live, ctx);   // ce qu'on a réglé avant sa première réponse
      gestures.hear(st.hears);
    }
    if (!st.error || !ended) showDialog(st.dialog || null);
    held = obey([...held, ...(st.calls || [])], (id) => shownOf(id, items, els), !!box);
    if (st.done && !ended) {
      gestures.hear({});        // le diagramme n'attend plus rien
      end(st);
    }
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
