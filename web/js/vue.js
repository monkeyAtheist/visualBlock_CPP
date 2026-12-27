// vue.js — la page d'un programme dont la vue web est dessinée.
//
// Le programme sert cette page lui-même (vue.html), avec filaire.js et les modules qui dessinent les éléments d'une
// face-avant. Elle lit le modèle de la vue dans vue.json — ses éléments, les variables liées, les types du projet —, le
// dessine comme le fait l'éditeur (viewsheet.js), et le fait vivre par filaire.js : une variable qui change met à jour
// les éléments qui la montrent, une commande réglée part au programme. Tout le reste est le travail de filaire.js, comme
// pour une page écrite à la main : se présenter au programme, lui dire qu'on s'en va, montrer ses boîtes de dialogue,
// son erreur, sa fin.
//
// La feuille de style et le script de l'utilisateur (perso.css, perso.js), s'ils sont dans le dossier de la vue, sont
// chargés une fois la vue dessinée : chaque élément porte alors son nom (« #e3 »), et « filaire » est là.

import { setNamedTypes } from './types.js';
import { newTrail, startTrail, feedTrail } from './plot.js';
import { toWire, fromWire, initialOf, historyOf, rectOf } from './sheet.js';
import { viewItems, drawView, moreOf } from './viewsheet.js';

// Ce que filaire.js réserve à cette page : les valeurs telles qu'elles voyagent, les écritures tracées par lots.
const gate = window.filaire?.[Symbol.for('filaire.dessin')];
const zone = document.getElementById('filaire-zone');
const sheet = document.getElementById('filaire-feuille');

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

function showZone(vue, els) {
  size = { w: vue.w > 0 ? vue.w : window.innerWidth, h: vue.h > 0 ? vue.h : window.innerHeight };
  scaled = vue.fit === 'scale';
  document.body.classList.toggle('fit', scaled);
  document.documentElement.classList.toggle('filaire-fit', scaled);
  zone.style.width = size.w + 'px';
  zone.style.height = size.h + 'px';
  // Ce qui est tout entier hors de la zone n'est pas montré : la touche Tab n'y va pas non plus.
  for (const [key, e] of [...els]) {
    const r = rectOf(e.box);
    if (r.x < size.w && r.y < size.h && r.x + r.w > 0 && r.y + r.h > 0) continue;
    e.box.remove();
    els.delete(key);
  }
  placeZone();
  window.addEventListener('resize', placeZone);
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

async function loadOwn(own) {
  const files = Array.isArray(own) ? own : [];
  if (files.includes('perso.css')) {
    await load(Object.assign(document.createElement('link'), { rel: 'stylesheet', href: 'perso.css' }), document.head, 'perso.css');
    // Elle a pu changer les couleurs de la vue (ses variables « --… ») : ce qui les a lues une fois, un graphe, les relit.
    document.dispatchEvent(new Event('filaire-theme'));
  }
  if (files.includes('perso.js')) await load(Object.assign(document.createElement('script'), { src: 'perso.js' }), document.body, 'perso.js');
}

// ------------------------------------------------------------------------------------------------------------------
// La vie de la page
// ------------------------------------------------------------------------------------------------------------------

async function start() {
  const vue = await gate.vue;
  const types = Array.isArray(vue.types) ? vue.types : [];
  setNamedTypes(() => types);
  const fields = (name) => types.find((t) => t.name === name)?.fields || [];
  const variables = Array.isArray(vue.variables) ? vue.variables : [];
  const list = viewItems(vue.items, variables, fields);

  const values = new Map();   // variable -> ce qu'elle vaut, telle que la feuille la garde
  const trails = new Map();   // variable -> la trace de ses écritures, pour les graphes déroulants
  const views = new Map();    // élément -> ce que son graphe garde d'un dessin au suivant
  const valueOf = (it) => (values.has(it.v.id) ? values.get(it.v.id) : initialOf(it.v, it.type, fields));
  let ended = false;          // le diagramme a fini : ses commandes ne sont plus lues
  let els = new Map();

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
  };

  els = drawView(sheet, list, {
    fields, variables, editing: false, ids: true,
    value: valueOf,
    trailOf: (id) => trails.get(id),
    viewOf: (key) => {
      if (!views.has(key)) views.set(key, {});
      return views.get(key);
    },
    html: (node, text) => {
      node.innerHTML = text;
    },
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
  });
  showZone(vue, els);

  // Chaque variable montrée : ce que le programme en dit met à jour les éléments qui la montrent.
  const byId = new Map(variables.map((v) => [v.id, v]));
  const shown = new Set();
  for (const e of els.values()) {
    for (const id of e.sources || (e.handle && !e.it.loose ? [e.it.v.id] : [])) shown.add(id);
  }
  for (const id of shown) {
    const v = byId.get(id);
    if (!v) continue;
    gate.ecouter(id, (wire) => {
      const value = fromWire(v.type, wire, fields);
      values.set(id, value);
      refresh(id);
    });
  }
  // Les graphes déroulants : le programme garde chaque écriture de leurs indicateurs, et la page le lui demande en arrivant.
  const traced = new Map();   // variable -> la longueur de sa trace
  for (const e of els.values()) {
    if (e.it.decor || e.it.loose || e.it.style !== 'chart') continue;
    for (const v of [e.it.v, ...moreOf(e.it, variables, fields)]) traced.set(v.id, Math.max(traced.get(v.id) || 0, historyOf(e.it)));
  }
  for (const [id, length] of traced) {
    const trail = newTrail();
    startTrail(trail);
    trails.set(id, trail);
    gate.tracer(id, length, (at, points) => {
      if (feedTrail(trail, at, points, length)) refresh(id);
    });
  }

  // Le diagramme a fini : ses indicateurs gardent leurs dernières valeurs, ses commandes ne sont plus lues. Comme une
  // face-avant, la fenêtre le dit — sauf si elle se ferme, ou si filaire.js vient d'y écrire l'erreur du programme.
  window.filaire.fini.then(({ code, erreur }) => {
    ended = true;
    document.body.classList.add('ended');
    document.title = `${document.title} — terminé`;
    for (const e of els.values()) {
      if (!e.it.decor && e.it.control) e.box.inert = true;
    }
    if (!erreur && vue.end !== 'close') gate.dire(code === 0 ? 'Programme terminé' : `Programme terminé (code ${code})`, code !== 0);
  });

  await loadOwn(vue.own);
}

if (!gate || !zone || !sheet) {
  console.error('filaire : cette page dessine une vue, et se charge par la page que le programme sert (index.html), après filaire.js');
} else {
  // La page se présente au programme une fois dessinée — ou sans l'être, si le dessin échoue : il ne l'attend pas en vain.
  start().catch((err) => {
    console.error(err);
    gate.dire('La vue du programme ne s\'affiche pas : ' + (err && err.message ? err.message : err), true);
  }).finally(() => gate.dessinee());
}
