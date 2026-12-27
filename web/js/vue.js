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

import { setNamedTypes } from './types.js';
import { newTrail, startTrail, feedTrail } from './plot.js';
import { toWire, fromWire, initialOf, historyOf, rectOf } from './sheet.js';
import { viewItems, drawView, dressView, moreOf } from './viewsheet.js';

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

// cull : ce qui est tout entier hors de la zone est retiré (une vue dessinée ; une page écrite à la main garde ses boîtes).
function showZone(vue, els, cull) {
  size = { w: vue.w > 0 ? vue.w : window.innerWidth, h: vue.h > 0 ? vue.h : window.innerHeight };
  scaled = vue.fit === 'scale';
  document.body.classList.toggle('fit', scaled);
  document.documentElement.classList.toggle('filaire-fit', scaled);
  zone.style.width = size.w + 'px';
  zone.style.height = size.h + 'px';
  // Ce qui est tout entier hors de la zone n'est pas montré : la touche Tab n'y va pas non plus.
  for (const [key, e] of cull ? [...els] : []) {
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

async function start() {
  const vue = await gate.vue;
  const types = Array.isArray(vue.types) ? vue.types : [];
  setNamedTypes(() => types);
  const fields = (name) => types.find((t) => t.name === name)?.fields || [];
  const variables = Array.isArray(vue.variables) ? vue.variables : [];
  // La vue est dessinée d'après son modèle ; sinon, c'est la page qui dit ses éléments.
  const drawn = vue.drawn === true;
  if (drawn && !(zone && sheet)) throw new Error('la page du programme n\'a plus sa feuille (#filaire-zone, #filaire-feuille)');
  const boxes = drawn ? [] : placeholders();
  const list = viewItems(drawn ? vue.items : boxes.map(([, said]) => said), variables, fields);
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

  const draw = {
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
  };
  els = drawn ? drawView(sheet, list, draw) : dressView(boxes.flatMap(([box, said]) => {
    const it = list.find((x) => x.key === said.id);
    return it ? [[box, it]] : [];
  }), draw);
  // La zone : celle de la page du programme ; une page écrite à la main peut l'avoir gardée, ou s'en passer.
  if (zone) showZone(vue, els, drawn);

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

if (!gate) {
  console.error('filaire : ce module dessine les éléments d\'une vue, et se charge par la page que le programme sert, après filaire.js (<script src="filaire.js" data-dessin></script>)');
} else {
  // La page se présente au programme une fois dessinée — ou sans l'être, si le dessin échoue : il ne l'attend pas en vain.
  start().catch((err) => {
    console.error(err);
    gate.dire('La vue du programme ne s\'affiche pas : ' + (err && err.message ? err.message : err), true);
  }).finally(() => gate.dessinee());
}
